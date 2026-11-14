// UWBModels.swift
// BiteCount Auto push module: UWB measurement model, quality
// estimator, and stream record. Foundation and simd only, so the
// regression check in uwb/checks/ compiles on the Mac without
// NearbyInteraction. The NISession manager lives in UWBRanging.swift.

import Foundation
import simd

// MARK: - UWB Role

/// Explicit role for UWB ranging between two phones.
/// Brain posts device_id "brain" and reads "anchor".
/// Anchor posts device_id "anchor" and reads "brain".
/// Role is an explicit choice, not inferred from LiDAR or phone model.
enum UWBRole: String, CaseIterable {
    case brain = "brain"
    case anchor = "anchor"

    var title: String {
        switch self {
        case .brain: return "Brain (cart)"
        case .anchor: return "Anchor (fixed)"
        }
    }

    var deviceId: String {
        return rawValue
    }

    var peerId: String {
        switch self {
        case .brain: return "anchor"
        case .anchor: return "brain"
        }
    }
}

// MARK: - Measurement model

/// One UWB reading. distanceM is nil when no range is available.
/// direction is nil when no direction is available (peer behind the
/// phone, camera assist not converged, or direction unsupported).
/// A nil value is reported as nil, never replaced with a guess.
/// Build readings with `reading(...)`, which enforces that rule.
struct UWBMeasurement {
    let tMono: Double       // ProcessInfo.systemUptime at reception
    let peerId: String
    let distanceM: Float?   // metres, time of flight
    let direction: SIMD3<Float>?  // unit vector, device frame
    let horizontalAngle: Float?   // radians, when camera assist runs
    let quality: UWBQuality
    let edm: UWBEDMStatus

    /// The only constructor the manager uses. Non-finite or negative
    /// distances and non-finite angles or directions become nil. With
    /// no distance the quality is unavailable, whatever the estimator
    /// says about earlier samples.
    static func reading(
        tMono: Double, peerId: String, distanceM: Float?,
        direction: SIMD3<Float>?, horizontalAngle: Float?,
        estimatorQuality: UWBQuality, edm: UWBEDMStatus
    ) -> UWBMeasurement {
        let d = distanceM.flatMap { $0.isFinite && $0 >= 0 ? $0 : nil }
        let dir = direction.flatMap {
            $0.x.isFinite && $0.y.isFinite && $0.z.isFinite ? $0 : nil
        }
        let angle = horizontalAngle.flatMap { $0.isFinite ? $0 : nil }
        return UWBMeasurement(
            tMono: tMono, peerId: peerId, distanceM: d, direction: dir,
            horizontalAngle: angle,
            quality: d == nil ? .unavailable : estimatorQuality, edm: edm)
    }
}

/// Extended Distance Measurement (EDM) status. Capability and request
/// are known; activation is not. The iOS 27 SDK exposes
/// `supportsExtendedDistanceMeasurement` (local device and peer token)
/// and `isExtendedDistanceMeasurementEnabled` (a request on the
/// configuration), but no API that reports EDM actually running. So
/// the stream carries `edm_active: null`, never a guessed true.
struct UWBEDMStatus {
    let localSupported: Bool
    let peerSupported: Bool?   // nil until the peer token is read
    let requested: Bool
}

enum UWBQuality: String {
    case high       // 8+ distinct measurements in the last 2 s
    case degraded   // measurements arriving but sparse
    case unavailable // no fresh distance in the last 2 s
}

// MARK: - Quality estimator (Apple sample pattern)

/// Mirrors the MeasurementQualityEstimator in Apple's "Finding
/// devices with precision" sample: high quality means 8 or more
/// distinct measurements in the last 2 seconds and a distance within
/// the extended range. The fusion layer uses this to score the UWB
/// source the same way it scores GPS, VIO, and LiDAR.
final class UWBQualityEstimator {
    private let minSamples = 8
    private let windowS: Double = 2.0
    private let maxDistance: Float = 50
    private var samples: [(t: Double, distance: Float)] = []

    func add(tMono: Double, distance: Float) {
        samples.append((tMono, distance))
        samples.removeAll { tMono - $0.t > windowS }
    }

    /// Quality as of `now`: samples older than the window do not
    /// count, so a stalled stream reads unavailable, not high.
    func estimate(now: Double) -> UWBQuality {
        let recent = samples.filter { now - $0.t <= windowS }
        guard let last = recent.last else { return .unavailable }
        guard last.distance <= maxDistance else { return .unavailable }
        if recent.count >= minSamples { return .high }
        if recent.count >= 3 { return .degraded }
        return .unavailable
    }

    func reset() {
        samples.removeAll()
    }
}

// MARK: - Stale detector

/// Decides when to emit one unavailable reading: armed when ranging
/// is configured, fires once after 2 s with no distance (including a
/// session that never produced one), re-arms on the next distance.
struct UWBStaleDetector {
    static let staleAfterS: Double = 2.0
    private var lastDistanceAt: Double?
    private var fired = false

    mutating func arm(at now: Double) {
        lastDistanceAt = now
        fired = false
    }

    mutating func noteDistance(at now: Double) {
        lastDistanceAt = now
        fired = false
    }

    mutating func disarm() {
        lastDistanceAt = nil
        fired = false
    }

    mutating func shouldEmitUnavailable(now: Double) -> Bool {
        guard let last = lastDistanceAt, !fired,
              now - last > Self.staleAfterS else { return false }
        fired = true
        return true
    }
}

// MARK: - Relay trust boundary

/// Validates the token relay response before any bytes reach
/// NSKeyedUnarchiver. Accepts only HTTP 200, a JSON object whose
/// device_id is the expected peer, and a base64 token of 1 to
/// maxTokenBytes bytes. The manager then unarchives with secure coding
/// restricted to NIDiscoveryToken.
enum UWBRelay {
    static let maxTokenBytes = 4096

    static func peerTokenData(from data: Data, statusCode: Int,
                              expectedPeer: String) -> Data? {
        guard statusCode == 200,
              let obj = try? JSONSerialization.jsonObject(with: data),
              let json = obj as? [String: Any],
              let device = json["device_id"] as? String,
              device == expectedPeer,
              let b64 = json["token_b64"] as? String,
              b64.utf8.count <= (maxTokenBytes / 3 + 1) * 4,
              let token = Data(base64Encoded: b64),
              !token.isEmpty, token.count <= maxTokenBytes
        else { return nil }
        return token
    }

    /// One poll step of the manager. Returns the peer token bytes to
    /// configure with, or nil when the response is invalid or carries
    /// the token already accepted this run (so an unchanged token never
    /// resets ranging). A peer that restarted posts a new token, which
    /// differs and reconfigures. Pass lastAccepted nil at run start.
    static func tokenToConfigure(from data: Data, statusCode: Int,
                                 expectedPeer: String, lastAccepted: Data?) -> Data? {
        guard let token = peerTokenData(from: data, statusCode: statusCode,
                                        expectedPeer: expectedPeer),
              token != lastAccepted else { return nil }
        return token
    }
}

// MARK: - Direction to world frame

/// Rotates a NearbyInteraction direction vector from the device frame
/// into the world frame using the ARKit camera orientation.
///
/// ASSUMPTION, VERIFY ON DEVICE: the NI direction vector is expressed
/// in the device coordinate frame with the vector pointing from the
/// device toward the peer. The rotation applied here is the camera
/// orientation quaternion from ARKit. If the on-device direction test
/// (UWB-TEST.md step 3) shows a fixed angular offset, the offset is a
/// frame convention error, not a sensor error: fix the rotation, do
/// not fudge the measurement.
func uwbDirectionToWorld(
    direction deviceDirection: SIMD3<Float>,
    cameraOrientation: simd_quatf
) -> SIMD3<Float> {
    return cameraOrientation.act(deviceDirection)
}

// MARK: - Stream record

/// JSONL record for the laptop stream. Follows the PocketNav envelope
/// (t, t_mono, seq, type, run_id) with type `MessageType.uwb`.
/// Optional fields encode as explicit JSON null (not omitted), so a
/// missing distance, direction, angle, peer capability, or EDM
/// activation is visible in the log as null, never as a number.
/// receiver.py validates these records at the laptop.
struct UWBRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let peerId: String
    let distanceM: Float?
    let direction: [Float]?      // [x, y, z] device frame, or nil
    let horizontalAngle: Float?  // radians, or nil
    let quality: String          // high | degraded | unavailable
    let edmLocalSupported: Bool
    let edmPeerSupported: Bool?  // nil until the peer token is read
    let edmRequested: Bool
    let edmActive: Bool?         // always nil: no SDK signal, see UWBEDMStatus

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case peerId = "peer_id"
        case distanceM = "distance_m"
        case direction
        case horizontalAngle = "horizontal_angle"
        case quality
        case edmLocalSupported = "edm_local_supported"
        case edmPeerSupported = "edm_peer_supported"
        case edmRequested = "edm_requested"
        case edmActive = "edm_active"
    }

    init(measurement m: UWBMeasurement, t: Double, seq: Int, runID: String) {
        self.t = t
        self.tMono = m.tMono
        self.seq = seq
        self.type = MessageType.uwb
        self.runID = runID
        self.peerId = m.peerId
        self.distanceM = m.distanceM
        self.direction = m.direction.map { [$0.x, $0.y, $0.z] }
        self.horizontalAngle = m.horizontalAngle
        self.quality = m.quality.rawValue
        self.edmLocalSupported = m.edm.localSupported
        self.edmPeerSupported = m.edm.peerSupported
        self.edmRequested = m.edm.requested
        self.edmActive = nil
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(t, forKey: .t)
        try c.encode(tMono, forKey: .tMono)
        try c.encode(seq, forKey: .seq)
        try c.encode(type, forKey: .type)
        try c.encode(runID, forKey: .runID)
        try c.encode(peerId, forKey: .peerId)
        try c.encode(distanceM, forKey: .distanceM)
        try c.encode(direction, forKey: .direction)
        try c.encode(horizontalAngle, forKey: .horizontalAngle)
        try c.encode(quality, forKey: .quality)
        try c.encode(edmLocalSupported, forKey: .edmLocalSupported)
        try c.encode(edmPeerSupported, forKey: .edmPeerSupported)
        try c.encode(edmRequested, forKey: .edmRequested)
        try c.encode(edmActive, forKey: .edmActive)
    }
}
