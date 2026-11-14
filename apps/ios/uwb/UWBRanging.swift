// UWBRanging.swift
// BiteCount Auto push module: UWB ranging between iPhones.
//
// UNTESTED ON DEVICE. ~~This file has never been compiled (no Xcode on
// the build VM).~~ Struck Nov 13: it now compiles inside the PocketNav
// target (unsigned xcodebuild, iOS 27.0 SDK); compile proof is not
// phone proof. It has never run on a phone. Every claim about what
// it measures is a design statement, not a result. The on-device test
// in UWB-TEST.md is what turns it into a result. Do not quote a
// ranging accuracy from this file; quote the tape-measure test.
//
// What it does: runs a NearbyInteraction peer session between the
// brain phone (Phone 1, on the cart) and the anchor phone (Phone 2,
// on a tripod at a known position). ~~base iPhone 17 as anchor phone~~
// Struck Nov 13: physical test phone choices changed, and LiDAR is
// a capability, not a UWB role. The role (Brain or Anchor) is selected
// explicitly in the UI on each device before Start.
// The brain gets distance (time of flight, robust) and direction
// (angle of arrival plus camera assist, fragile) to the anchor.
// Distance plus direction from one known anchor is a full position
// fix that needs no GPS, no light, and no camera. Distance alone is
// a range measurement for the fusion layer (see range_fusion.py);
// it constrains the radial direction only and does NOT localize a
// moving robot by itself. The simulation in range_fusion.py proves
// both halves of that sentence.
//
// Scope: UWB does not replace GPS here. UWB records go to the local
// log and the laptop stream only. The scored Python filter in
// python/pocketnav does not consume them.
//
// Verified facts this file relies on (PROVED, Apple docs, Nov 2026):
// - Second-generation UWB chips exist on iPhone 15 and later (except 16e/17e,
//   Apple Support), so devices support Extended Distance Measurement (EDM)
//   in iOS 17+. iPhone 16 Pro remains supported as a primary target.
//   ~~Fleet update Nov 13, 10:06pm CT: 16 Pro (brain, has LiDAR) and 17 (anchor, no LiDAR).~~
//   Struck Nov 13: physical test phone choices changed, and LiDAR is a
//   capability, not a UWB role. Both Brain and Anchor roles are chosen
//   explicitly in UI controls regardless of phone model or LiDAR presence.
// - ~~EDM is negotiated automatically when both peers have second-gen
//   chips; there is no explicit enable flag in NINearbyPeerConfiguration.~~
//   Struck Nov 13, checked against the installed iOS 27.0 SDK headers:
//   NINearbyPeerConfiguration has isExtendedDistanceMeasurementEnabled
//   (iOS 17), and NIDiscoveryToken.deviceCapabilities reports the
//   peer's support. This manager requests EDM only when both sides
//   report support. No SDK API reports EDM as actually active, so the
//   stream carries edm_active null. Capability is not activation.
//   One EDM session per device at a time (NIError
//   activeExtendedDistanceSessionsLimitExceeded).
// - Legacy NearbyInteraction works best within 9 m, portrait, facing
//   each other with the back camera. EDM extends the range; Apple's
//   own sample quality estimator uses a 50 m max distance and a 10 m
//   close distance. Treat 50 m as the quality-gated ceiling, not a
//   promised operating range.
// - Direction is nil when the peer is behind the phone or outside
//   the line-of-sight cone. On iPhone 14 and later, direction uses
//   camera assistance (sensor fusion with ARKit), so direction needs
//   the camera to have swept enough and degrades when the camera is
//   covered. Distance (time of flight) does NOT need the camera.
// - Discovery tokens are exchanged over a channel of the app's
//   choice. This file uses the laptop token relay (token_relay.py,
//   port 8766), because event Wi-Fi client isolation breaks
//   MultipeerConnectivity discovery silently.
// - NIDiscoveryToken conforms to NSSecureCoding and is archived with
//   NSKeyedArchiver. ~~Tokens rotate about every 15 minutes; the
//   manager re-posts whenever NISession hands it a new token.~~ Struck
//   Nov 13: no re-post code ever existed, and the rotation interval is
//   unverified. If ranging stops, Stop and Start the run.
// - The relay keeps the last token per device across runs. So the
//   manager polls once per second for as long as it runs and
//   reconfigures whenever the peer's valid token bytes change (the
//   peer restarted); an unchanged token is ignored. Re-running an
//   existing NISession with a new peer configuration is UNTESTED on
//   device.
//
// Xcode setup (done Nov 13; this file and UWBModels.swift are in the
// PocketNav target):
// 1. ~~Add the Nearby Interaction capability to the app target.~~
//    Struck: no capability or entitlement was added. Whether a peer
//    session needs one is UNTESTED until the first phone run.
// 2. NSNearbyInteractionUsageDescription is in PocketNav/Info.plist.
// 3. Deployment target iOS 17 or later for EDM. Base ranging works
//    on iOS 14+, direction on iOS 14+, camera assist on iOS 16+.
// 4. Both phones must run the app in the foreground. Nearby
//    Interaction sessions do not range from the background.
// 5. UWB is off in some countries by regulation; in the US it works.
//    Check Settings if the session reports unsupported.

import ARKit
import Foundation
import NearbyInteraction
import simd

// MARK: - Ranging manager

/// Runs one NearbyInteraction peer session. One instance per phone.
/// The brain posts its token as "brain" and reads the "anchor" token;
/// the anchor does the reverse. Both use the laptop token relay.
///
/// Threading: every method and callback runs on the main queue. The
/// NISession delegate queue is main, timers are on the main run loop,
/// and URL callbacks hop to main and drop themselves if stop() or a
/// newer start() happened since they were issued. At most one peer
/// token fetch is in flight, so responses cannot arrive out of order
/// and roll the session back to an older token. Each start() owns a
/// fresh URLSession and stop() invalidates it, so stopping one
/// generation can never cancel a later generation's requests.
final class UWBRangingManager: NSObject, ObservableObject {

    @Published private(set) var state: String = "idle"
    @Published private(set) var latest: UWBMeasurement?

    /// Called on every reading, including the one unavailable reading
    /// emitted after 2 s without a distance. Main queue.
    var onMeasurement: ((UWBMeasurement) -> Void)?

    /// Token relay port (python/push/uwb/token_relay.py).
    static let relayPort = 8766
    /// DESIGN: request camera assistance when the device supports it,
    /// sharing PocketNav's running ARSession. If the first phone run
    /// invalidates with NIError invalidARConfiguration, set this to
    /// false and rebuild: distance does not need the camera.
    static let requestCameraAssistance = true

    let deviceId: String
    let peerId: String
    private var relayBaseURL: URL?
    private var session: NISession?
    private var estimator = UWBQualityEstimator()
    private var stale = UWBStaleDetector()
    private var edm = UWBEDMStatus(localSupported: false, peerSupported: nil, requested: false)
    private var pollTimer: Timer?
    private var staleTimer: Timer?
    private var generation = 0
    /// Archived peer token bytes this run configured with; nil until the
    /// first valid token and after stop().
    private var lastPeerToken: Data?
    private var fetchInFlight = false
    private var urlSession: URLSession?

    init(deviceId: String, peerId: String) {
        precondition(deviceId != peerId, "UWB device and peer ids must differ")
        self.deviceId = deviceId
        self.peerId = peerId
    }

    // MARK: - Capability check

    /// Local device capabilities only. Capability is not activation:
    /// nothing here says a session is ranging or that EDM is running.
    static func capabilityText() -> String {
        let caps = NISession.deviceCapabilities
        guard caps.supportsPreciseDistanceMeasurement else {
            return "no UWB ranging on this phone"
        }
        let dir = caps.supportsDirectionMeasurement ? "direction capable" : "distance only"
        let cam = caps.supportsCameraAssistance ? ", camera assist capable" : ""
        let edm = caps.supportsExtendedDistanceMeasurement ? ", EDM capable" : ", no EDM"
        return "UWB capable: \(dir)\(cam)\(edm)"
    }

    // MARK: - Start / stop

    /// Start ranging via the relay on `relayHost`. Pass the running
    /// ARSession to share it for camera assistance; NearbyInteraction
    /// then does not create a competing camera session.
    func start(relayHost: String, arSession: ARSession?) {
        stop()
        let host = relayHost.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !host.isEmpty, let url = URL(string: "http://\(host):\(Self.relayPort)") else {
            state = "no relay host"
            return
        }
        let caps = NISession.deviceCapabilities
        guard caps.supportsPreciseDistanceMeasurement else {
            state = "unsupported: no UWB ranging"
            return
        }
        relayBaseURL = url
        urlSession = URLSession(configuration: .ephemeral)
        generation += 1
        let session = NISession()
        session.delegate = self
        session.delegateQueue = .main
        let useCamera = Self.requestCameraAssistance && caps.supportsCameraAssistance
        if useCamera, let arSession {
            session.setARSession(arSession)
        }
        self.session = session
        edm = UWBEDMStatus(localSupported: caps.supportsExtendedDistanceMeasurement,
                           peerSupported: nil, requested: false)
        state = "posting token"
        let gen = generation
        postOwnToken { [weak self] ok in
            guard let self, gen == self.generation else { return }
            if !ok {
                self.state = "relay unreachable"
                return
            }
            self.state = "waiting for peer token"
            self.pollForPeerToken()
        }
    }

    /// Stop ranging. Cancels timers and this generation's in-flight relay
    /// requests and invalidates the session. Safe to call when idle.
    func stop() {
        generation += 1
        pollTimer?.invalidate()
        pollTimer = nil
        staleTimer?.invalidate()
        staleTimer = nil
        urlSession?.invalidateAndCancel()
        urlSession = nil
        session?.invalidate()
        session = nil
        lastPeerToken = nil
        fetchInFlight = false
        estimator.reset()
        stale.disarm()
        if state != "idle" { state = "stopped" }
    }

    // MARK: - Token exchange over the laptop relay

    private func postOwnToken(completion: @escaping (Bool) -> Void) {
        guard let base = relayBaseURL,
              let urlSession,
              let token = session?.discoveryToken,
              let data = try? NSKeyedArchiver.archivedData(
                withRootObject: token, requiringSecureCoding: true)
        else {
            completion(false)
            return
        }
        var req = URLRequest(url: base.appendingPathComponent("uwb/token"))
        req.httpMethod = "POST"
        req.timeoutInterval = 5
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let body: [String: String] = [
            "device_id": deviceId,
            "token_b64": data.base64EncodedString(),
        ]
        req.httpBody = try? JSONSerialization.data(withJSONObject: body)
        urlSession.dataTask(with: req) { _, resp, _ in
            let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
            DispatchQueue.main.async { completion(code == 200) }
        }.resume()
    }

    private func pollForPeerToken() {
        pollTimer?.invalidate()
        pollTimer = Timer.scheduledTimer(withTimeInterval: 1.0, repeats: true) {
            [weak self] _ in
            self?.fetchPeerToken()
        }
        fetchPeerToken()
    }

    private func fetchPeerToken() {
        guard !fetchInFlight,
              let base = relayBaseURL,
              let urlSession,
              var comps = URLComponents(
                url: base.appendingPathComponent("uwb/token"),
                resolvingAgainstBaseURL: false) else { return }
        comps.queryItems = [URLQueryItem(name: "peer", value: peerId)]
        guard let url = comps.url else { return }
        let gen = generation
        let expected = peerId
        var req = URLRequest(url: url)
        req.timeoutInterval = 5
        fetchInFlight = true
        urlSession.dataTask(with: req) { [weak self] data, resp, _ in
            let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
            DispatchQueue.main.async {
                guard let self, gen == self.generation else { return }
                self.fetchInFlight = false
                // Trust boundary: validate the relay JSON, skip a token
                // already configured, then unarchive with secure coding
                // restricted to NIDiscoveryToken.
                guard let data,
                      let tokenData = UWBRelay.tokenToConfigure(
                        from: data, statusCode: code, expectedPeer: expected,
                        lastAccepted: self.lastPeerToken),
                      let token = try? NSKeyedUnarchiver.unarchivedObject(
                        ofClass: NIDiscoveryToken.self, from: tokenData)
                else { return }
                self.lastPeerToken = tokenData
                self.configureSession(peerToken: token)
            }
        }.resume()
    }

    /// Runs on the first valid peer token and again when it changes.
    /// Polling continues, so a restarted peer is picked up.
    private func configureSession(peerToken: NIDiscoveryToken) {
        guard let session else { return }
        let config = NINearbyPeerConfiguration(peerToken: peerToken)
        let caps = NISession.deviceCapabilities
        // Camera assistance sharpens direction; it uses the ARSession
        // shared in start(). Distance does not need the camera.
        // VERIFY ON DEVICE (UWB-TEST.md step 5).
        config.isCameraAssistanceEnabled =
            Self.requestCameraAssistance && caps.supportsCameraAssistance
        let peerEDM = peerToken.deviceCapabilities.supportsExtendedDistanceMeasurement
        let requestEDM = edm.localSupported && peerEDM
        config.isExtendedDistanceMeasurementEnabled = requestEDM
        edm = UWBEDMStatus(localSupported: edm.localSupported,
                           peerSupported: peerEDM, requested: requestEDM)
        session.run(config)
        state = "session running, waiting for distance"
        estimator.reset()
        stale.arm(at: ProcessInfo.processInfo.systemUptime)
        startStaleTimer()
    }

    private func startStaleTimer() {
        staleTimer?.invalidate()
        staleTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) {
            [weak self] _ in
            guard let self else { return }
            let now = ProcessInfo.processInfo.systemUptime
            if self.stale.shouldEmitUnavailable(now: now) {
                self.publish(UWBMeasurement.reading(
                    tMono: now, peerId: self.peerId, distanceM: nil,
                    direction: nil, horizontalAngle: nil,
                    estimatorQuality: .unavailable, edm: self.edm))
            }
        }
    }

    private func publish(_ m: UWBMeasurement) {
        latest = m
        onMeasurement?(m)
    }
}

// MARK: - NISessionDelegate (main queue, see delegateQueue in start)

extension UWBRangingManager: NISessionDelegate {

    func session(
        _ session: NISession, didUpdate nearbyObjects: [NINearbyObject]
    ) {
        guard session === self.session, let object = nearbyObjects.first else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if let d = object.distance, d.isFinite, d >= 0 {
            estimator.add(tMono: now, distance: d)
            stale.noteDistance(at: now)
            state = "ranging"
        }
        publish(UWBMeasurement.reading(
            tMono: now, peerId: peerId, distanceM: object.distance,
            direction: object.direction, horizontalAngle: object.horizontalAngle,
            estimatorQuality: estimator.estimate(now: now), edm: edm))
    }

    func session(
        _ session: NISession, didRemove nearbyObjects: [NINearbyObject],
        reason: NINearbyObject.RemovalReason
    ) {
        guard session === self.session else { return }
        // The stale timer reports unavailable after 2 s. On timeout the
        // session may re-acquire; on peerEnded the peer has stopped.
        state = reason == .peerEnded ? "peer ended session" : "peer lost (timeout), waiting"
    }

    func sessionWasSuspended(_ session: NISession) {
        guard session === self.session else { return }
        state = "suspended"
    }

    func sessionSuspensionEnded(_ session: NISession) {
        guard session === self.session else { return }
        // A suspended session must be run again with its configuration.
        if let config = session.configuration {
            session.run(config)
            state = "resumed, waiting for distance"
        }
    }

    func session(_ session: NISession, didInvalidateWith error: Error) {
        guard session === self.session else { return }
        pollTimer?.invalidate()
        pollTimer = nil
        state = "invalidated: \(error.localizedDescription)"
        // The stale timer stays on so one unavailable reading is logged.
    }
}
