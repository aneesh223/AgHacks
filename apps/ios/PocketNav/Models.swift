// Models.swift
// PocketNav iOS demo app
//
// Shared message schema for the PocketNav stream. The iOS app, the local
// JSONL log file, receiver.py on the laptop, and the Python integrity layer
// all speak this one schema. Every record is one JSON object per line
// (JSONL) with the common fields t, t_mono, seq, type, and run_id.
//
// HONESTY NOTE (read before demoing):
// ARKit is Apple's VIO (visual-inertial odometry). This team did not build
// a SLAM system. The team's contribution is the fusion layer, the health
// monitor, and the evaluation harness that sit on top of ARKit pose output.
// Phone numbers do not transfer to a robot: phone LiDAR range is 5 m and
// phone GPS is 0.5-1.8 m in open sky, far worse than RTK. Report ATE on
// organizer robot logs and behavior on the phone separately, both labeled.
//
// PROVED vs COMPUTED:
// - PROVED: nothing about accuracy in this file. Accuracy is measured
//   against the taped course and ArUco checkpoints, never asserted here.
// - COMPUTED: depth health fractions, trajectory length, per-source health
//   scores, and the uncertainty readout are computed live from sensor data
//   using the heuristics in HealthMonitor.swift. They are estimates, not
//   proved bounds.

import Foundation
import simd

// MARK: - Run identity

/// One recording run. A new run starts every time the user taps Start.
/// The run_id ties the iOS log file, the streamed records, and the laptop
/// receiver file together.
struct RunIdentity {
    static func makeRunID() -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withDashSeparatorInDate, .withColonSeparatorInTime]
        let stamp = formatter.string(from: Date())
            .replacingOccurrences(of: ":", with: "")
            .replacingOccurrences(of: "-", with: "")
        // The UUID keeps two phones, or a quick Stop and Start, in the
        // same second from sharing a run id and log file name.
        return "pocketnav-\(stamp)-\(UUID().uuidString)"
    }
}

// MARK: - Common envelope fields

/// Every streamed/logged record carries these fields.
/// - t: Unix epoch time in seconds (Date().timeIntervalSince1970).
/// - t_mono: monotonic time in seconds since boot (ProcessInfo.systemUptime).
///   Use t_mono, never t, for intervals and rates: the wall clock can jump.
/// - seq: per-run sequence number, starting at 0, incremented per record.
/// - type: record type string, see MessageType.
/// - run_id: run identifier from RunIdentity.
struct Envelope: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq
        case type
        case runID = "run_id"
    }
}

enum MessageType {
    static let sessionStart = "session_start"
    static let pose = "pose"
    static let imu = "imu"
    static let gps = "gps"
    static let checkpoint = "checkpoint"
    static let health = "health"
    static let event = "event"
    static let uwb = "uwb"  // UWBRecord, see uwb/UWBModels.swift
}

// MARK: - Session start

struct SessionStartRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let device: String
    let iosVersion: String
    let appVersion: String
    let sceneDepthEnabled: Bool
    let meshEnabled: Bool
    let markerNames: [String]
    let imuHz: Double
    let poseStreamHz: Double
    let note: String

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case device
        case iosVersion = "ios_version"
        case appVersion = "app_version"
        case sceneDepthEnabled = "scene_depth_enabled"
        case meshEnabled = "mesh_enabled"
        case markerNames = "marker_names"
        case imuHz = "imu_hz"
        case poseStreamHz = "pose_stream_hz"
        case note
    }
}

// MARK: - Pose (ARKit VIO output plus depth health)

// Coordinate frame: ARKit world frame, right handed, Y up, origin at the
// session start position, units in meters. Position is the camera position.
// Quaternion is the camera orientation as [x, y, z, w].
// The fusion layer on the laptop converts GPS to a local ENU frame relative
// to the session origin; the phone sends raw lat/lon, never a fused pose.
struct PoseRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let pos: [Double]          // [x, y, z] meters, ARKit world frame
    let quat: [Double]         // [x, y, z, w]
    let euler: [Double]        // [roll, pitch, yaw] radians
    let trackingState: String  // normal | limited | not_available
    let trackingReason: String? // initializing | excessive_motion |
                               // insufficient_features | relocalizing | nil
    let depthHealth: DepthHealth
    let meshAnchors: Int
    let trajLenM: Double       // COMPUTED: accumulated path length, meters

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case pos, quat, euler
        case trackingState = "tracking_state"
        case trackingReason = "tracking_reason"
        case depthHealth = "depth_health"
        case meshAnchors = "mesh_anchors"
        case trajLenM = "traj_len_m"
    }
}

/// COMPUTED per frame from the ARKit LiDAR confidence map (256x192).
/// fractionMedHigh is the fraction of depth pixels whose confidence is
/// medium or high (ARConfidenceLevel raw values 1 or 2). A blank wall or
/// strong sunlight collapses this number; that collapse is the LiDAR
/// dropout signal, not a bug. Phone LiDAR range is 5 m: anything beyond
/// 5 m has no valid depth, so an open field reads as low confidence.
struct DepthHealth: Codable {
    let fractionMedHigh: Double  // 0.0 to 1.0
    let fractionHigh: Double     // 0.0 to 1.0
    let valid: Bool              // false when no depth/confidence map arrived
    let width: Int               // expected 256
    let height: Int              // expected 192

    enum CodingKeys: String, CodingKey {
        case fractionMedHigh = "fraction_med_high"
        case fractionHigh = "fraction_high"
        case valid, width, height
    }

    static let unavailable = DepthHealth(
        fractionMedHigh: 0, fractionHigh: 0, valid: false, width: 0, height: 0)
}

// MARK: - IMU (CoreMotion device motion)

/// Raw CoreMotion device motion. Units: acceleration m/s^2, rotation
/// rad/s. userAcceleration excludes gravity; gravity is reported
/// separately so the fusion layer can use either convention.
/// Local log records every sample (100 Hz); the stream is decimated to
/// 20 Hz by StreamClient to keep Wi-Fi load low. The decimation is
/// documented, not hidden: the local file is the full-rate record.
struct IMURecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let accel: [Double]   // userAcceleration [x, y, z] m/s^2
    let gravity: [Double] // [x, y, z] m/s^2
    let gyro: [Double]    // rotationRate [x, y, z] rad/s
    let quat: [Double]    // attitude quaternion [x, y, z, w]

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case accel, gravity, gyro, quat
    }
}

// MARK: - GPS (CoreLocation)

/// Raw CoreLocation fix. horizontalAccuracy is the 1-sigma-ish radius in
/// meters reported by iOS; the fusion layer uses it directly as the GPS
/// measurement uncertainty. Phone GPS is 0.5-1.8 m in open sky and far
/// worse than RTK, and it degrades under cover like any GNSS receiver.
/// A negative horizontalAccuracy means the fix is invalid; such fixes
/// are logged with valid=false and never streamed as measurements.
struct GPSRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let lat: Double
    let lon: Double
    let altM: Double
    let hAccM: Double   // horizontalAccuracy, meters; <0 means invalid
    let vAccM: Double   // verticalAccuracy, meters
    let speedMps: Double?
    let courseDeg: Double?
    let valid: Bool

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case lat, lon
        case altM = "alt_m"
        case hAccM = "h_acc_m"
        case vAccM = "v_acc_m"
        case speedMps = "speed_mps"
        case courseDeg = "course_deg"
        case valid
    }
}

// MARK: - Checkpoint (ARImageAnchor on a printed marker)

// Checkpoints are detected with ARKit image anchors (ARReferenceImage),
// not with an ArUco decoder. The printed markers are distinctive
// high-contrast images; ARKit reports an ARImageAnchor when one is in
// view, and this record logs the crossing with timestamp and pose.
// True ArUco ID decoding (Vision or OpenCV) is a stretch goal; the
// image-anchor path is the fallback and the default, and it needs no
// extra dependency.
struct CheckpointRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let checkpointID: String  // e.g. "checkpoint-1"
    let pos: [Double]         // anchor position [x, y, z] meters, world frame
    let quat: [Double]        // anchor orientation [x, y, z, w]
    let firstSeen: Bool       // true on the first detection in this run
    let count: Int            // detection count for this checkpoint in run

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case checkpointID = "checkpoint_id"
        case pos, quat
        case firstSeen = "first_seen"
        case count
    }
}

// MARK: - Health snapshot (the integrity layer's output)

/// COMPUTED by HealthMonitor. States are ok, degraded, or quarantined.
/// Scores are 0.0 to 1.0. sigma_m is the current 1-sigma horizontal
/// uncertainty estimate in meters (heuristic, see HealthMonitor).
/// recommendation is go, slow, or stop, driven by sigma_m.
/// simulated_dead lists sources forced dead by the rehearsal toggles;
// the UI always labels those SIMULATED so a rehearsal kill is never
// mistaken for a real sensor failure on stage.
struct HealthRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let gps: SourceHealth
    let vio: SourceHealth
    let lidar: SourceHealth
    let quarantined: [String]
    let simulatedDead: [String]
    let sigmaM: Double
    let recommendation: String  // go | slow | stop

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case gps, vio, lidar, quarantined
        case simulatedDead = "simulated_dead"
        case sigmaM = "sigma_m"
        case recommendation
    }
}

struct SourceHealth: Codable {
    let state: String  // ok | degraded | quarantined
    let score: Double  // 0.0 to 1.0
    let detail: String // human-readable reason, e.g. "h_acc 1.2 m"

    enum CodingKeys: String, CodingKey {
        case state, score, detail
    }
}

// MARK: - Event (session markers and warnings)

struct EventRecord: Codable {
    let t: Double
    let tMono: Double
    let seq: Int
    let type: String
    let runID: String
    let name: String    // e.g. session_start, jump_rejected, marker_missing
    let message: String

    enum CodingKeys: String, CodingKey {
        case t
        case tMono = "t_mono"
        case seq, type
        case runID = "run_id"
        case name, message
    }
}

// MARK: - Small helpers

extension simd_float4x4 {
    var translation: SIMD3<Float> {
        SIMD3<Float>(columns.3.x, columns.3.y, columns.3.z)
    }
}

extension simd_quatf {
    /// [x, y, z, w] as Doubles for JSON.
    var jsonArray: [Double] {
        [Double(vector.x), Double(vector.y), Double(vector.z), Double(vector.w)]
    }
}
