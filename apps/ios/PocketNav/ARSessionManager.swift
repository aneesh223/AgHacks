// ARSessionManager.swift
// PocketNav iOS demo app
//
// ARKit world tracking: 6DoF camera pose, tracking state, LiDAR depth
// map plus confidence map (256x192), optional mesh reconstruction, and
// ArUco-style checkpoint detection via ARKit image anchors.
//
// READ THIS BEFORE DEMOING: ARKit is Apple's VIO. This file configures
// Apple's tracker and reads its output; it does not implement SLAM.
// The team's contribution is the fusion layer, the health monitor, and
// the evaluation harness. Say so on slide one.
//
// Sensor limits, stated here because the demo must state them too:
// - Phone LiDAR range is 5 m. Beyond 5 m there is no valid depth.
//   Phone LiDAR also degrades in direct sunlight.
// - Phone GPS is 0.5-1.8 m in open sky and far worse than RTK.
// - Phone accuracy does not transfer to a robot. ATE is reported on
//   organizer robot logs; the phone shows behavior, live, on stage.
//
// Depth health: per emitted frame, the fraction of confidence-map
// pixels at medium or high confidence (ARConfidenceLevel 1 or 2).
// COMPUTED, not proved: it is a live measurement of LiDAR return
// quality, and it collapses against a blank wall or in sun glare.
//
// Checkpoints: printed markers are loaded as ARReferenceImage objects
// with a 0.20 m physical width (see generate_markers.py and
// MARKERS.md). ARKit reports an ARImageAnchor when a marker is in
// view; no OpenCV and no ArUco decoder runs in this app. True ArUco
// ID decoding is a stretch goal; image anchors are the fallback and
// the default.

import ARKit
import Foundation
import UIKit
import simd

/// One throttled frame sample: everything the controller needs to build
/// a PoseRecord, update the health monitor, log, and stream.
/// Emitted at most every 0.1 s (10 Hz) even though ARKit delivers
/// frames at 60 Hz; the cart moves under 1 m/s, so 10 Hz loses nothing
/// and keeps Wi-Fi and CPU load low.
struct FrameSample {
    let frameTimestamp: Double   // ARFrame.timestamp, seconds since boot
    let pos: SIMD3<Float>        // camera position, meters, world frame
    let quat: simd_quatf         // camera orientation
    let euler: SIMD3<Float>      // [roll, pitch, yaw] radians
    let trackingState: String    // normal | limited | not_available
    let trackingReason: String?  // ARKit limited reason, or nil
    let depthHealth: DepthHealth
    let meshAnchorCount: Int
    let trajLenM: Double         // COMPUTED accumulated path length
    let stepM: Double            // distance moved since the last sample
}

/// One checkpoint detection: an ARImageAnchor appeared for a marker.
struct CheckpointDetection {
    let checkpointID: String     // e.g. "checkpoint-1"
    let pos: SIMD3<Float>        // anchor position, meters, world frame
    let quat: simd_quatf         // anchor orientation
    let firstSeen: Bool
    let count: Int
}

final class ARSessionManager: NSObject, ObservableObject, ARSessionDelegate {

    // MARK: Published state (for the UI)

    @Published private(set) var isRunning = false
    @Published private(set) var trackingStateText: String = "not started"
    @Published private(set) var trackingReasonText: String = ""
    @Published private(set) var depthHealth: DepthHealth = .unavailable
    @Published private(set) var meshAnchorCount: Int = 0
    @Published private(set) var trajectoryLengthM: Double = 0
    @Published private(set) var checkpointsDetected: [String: Int] = [:]
    @Published private(set) var statusMessage: String = "Idle"
    @Published private(set) var sceneDepthEnabled = false
    @Published private(set) var meshEnabled = false
    @Published private(set) var markerNames: [String] = []

    /// OpenRover: obstacle lanes, depth readiness and cues from the scene depth map
    /// (Depth/DepthLanes.swift). Main thread only; fed from the delegate callbacks below.
    let depthLanes = DepthLanes()

    // MARK: Callbacks (all invoked on the main queue)

    /// Emitted at most every 0.1 s while running.
    var onFrameSample: ((FrameSample) -> Void)?
    /// Emitted when an ARImageAnchor is added for a known marker.
    var onCheckpoint: ((CheckpointDetection) -> Void)?
    /// Emitted for session events: interruptions, errors, jump rejects.
    var onEvent: ((String, String) -> Void)?
    /// Emitted when the session is interrupted or fails; ARKit delivers no frames after either.
    var onSessionInterrupted: (() -> Void)?

    // MARK: Session

    let session = ARSession()

    /// Printed marker physical width in meters. Must match the printed
    /// markers exactly: generate_markers.py lays them out at 20 cm.
    static let markerPhysicalWidthM: CGFloat = 0.20
    /// Number of printed markers in the set (marker-1.png .. marker-6.png).
    static let markerCount: Int = 6
    /// Pose stream period in seconds (0.1 s = 10 Hz).
    static let samplePeriodS: Double = 0.1
    /// A step larger than this between 10 Hz samples is a tracking
    /// jump or relocalization, not cart motion (the cart moves under
    /// 1 m/s, so a real 0.1 s step is under 0.1 m). Rejected steps do
    /// not count toward trajectory length.
    static let maxPlausibleStepM: Float = 0.5

    private var lastEmittedFrameTime: Double = -1
    private var lastPosition: SIMD3<Float>?
    private var trajectoryLength: Double = 0
    private var meshAnchorIDs = Set<UUID>()
    private var checkpointCounts: [String: Int] = [:]
    private var referenceImages: Set<ARReferenceImage> = []

    override init() {
        super.init()
        session.delegate = self
        depthLanes.onEvent = { [weak self] name, message in self?.emitEvent(name, message) }
    }

    // MARK: Start / stop

    /// Device capabilities checked without starting a session, so the
    /// session_start record reports real values (scene depth, mesh,
    /// marker names) instead of defaults.
    struct Capabilities {
        let sceneDepth: Bool
        let mesh: Bool
        let markerNames: [String]
    }

    static func preflight() -> Capabilities {
        let images = loadReferenceImages()
        return Capabilities(
            sceneDepth: ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth),
            mesh: ARWorldTrackingConfiguration.supportsSceneReconstruction(.mesh),
            markerNames: images.compactMap { $0.name }.sorted()
        )
    }

    func start() {
        referenceImages = Self.loadReferenceImages()
        let names = referenceImages.compactMap { $0.name }.sorted()
        DispatchQueue.main.async {
            self.markerNames = names
            self.statusMessage = names.isEmpty
                ? "Running without markers (none found in bundle)"
                : "Running, \(names.count) markers loaded"
        }
        if referenceImages.isEmpty {
            emitEvent("marker_missing",
                      "No marker PNGs in the app bundle and no AR resource group; checkpoints disabled. See MARKERS.md.")
        }

        let config = ARWorldTrackingConfiguration()
        config.worldAlignment = .gravity

        // Scene depth (LiDAR depth map plus confidence map, 256x192).
        // Enabled through frame semantics; guarded by the support check
        // so a non-LiDAR phone runs VIO-only instead of crashing.
        // NOTE: verify this API on the first Xcode build, see BUILD.md.
        if ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth) {
            config.frameSemantics.insert(.sceneDepth)
            sceneDepthEnabled = true
            // OpenRover: the lanes prefer the temporally smoothed map (less flicker); depth
            // health above keeps reading the raw `sceneDepth`.
            if ARWorldTrackingConfiguration.supportsFrameSemantics(.smoothedSceneDepth) {
                config.frameSemantics.insert(.smoothedSceneDepth)
            }
        } else {
            sceneDepthEnabled = false
            emitEvent("scene_depth_unsupported",
                      "This device does not support sceneDepth; LiDAR health will read zero.")
        }

        // Mesh reconstruction is optional: it adds ARMeshAnchor tracking
        // as a second LiDAR signal, but the demo works without it.
        if ARWorldTrackingConfiguration.supportsSceneReconstruction(.mesh) {
            config.sceneReconstruction = .mesh
            meshEnabled = true
        } else {
            meshEnabled = false
        }

        if !referenceImages.isEmpty {
            config.detectionImages = referenceImages
            config.maximumNumberOfTrackedImages = referenceImages.count
        }

        lastEmittedFrameTime = -1
        lastPosition = nil
        trajectoryLength = 0
        meshAnchorIDs.removeAll()
        checkpointCounts.removeAll()
        DispatchQueue.main.async {
            self.trajectoryLengthM = 0
            self.checkpointsDetected = [:]
            self.meshAnchorCount = 0
            self.depthHealth = .unavailable
            self.isRunning = true
        }
        depthLanes.start()
        session.run(config, options: [.resetTracking, .removeExistingAnchors])
    }

    func pause() {
        session.pause()
        depthLanes.stop()
        DispatchQueue.main.async {
            self.isRunning = false
            self.statusMessage = "Paused"
        }
    }

    func stop() {
        session.pause()
        depthLanes.stop()
        DispatchQueue.main.async {
            self.isRunning = false
            self.statusMessage = "Stopped"
        }
    }

    // MARK: Reference images

    /// Load the printed markers as ARReferenceImage objects.
    /// First tries marker-1.png .. marker-6.png in the app bundle
    /// (copied there from the markers/ folder, see BUILD.md). Falls
    /// back to an AR resource group named "AR Markers" in the asset
    /// catalog if the bundle PNGs are missing.
    private static func loadReferenceImages() -> Set<ARReferenceImage> {
        var images = Set<ARReferenceImage>()
        for i in 1...Self.markerCount {
            let fileName = "marker-\(i)"
            guard let uiImage = UIImage(named: fileName),
                  let cgImage = uiImage.cgImage else { continue }
            let ref = ARReferenceImage(
                cgImage,
                orientation: .up,
                physicalWidth: Self.markerPhysicalWidthM
            )
            ref.name = "checkpoint-\(i)"
            images.insert(ref)
        }
        if !images.isEmpty { return images }
        if let grouped = ARReferenceImage.referenceImages(inGroupNamed: "AR Markers", bundle: nil) {
            return grouped
        }
        return images
    }

    // MARK: ARSessionDelegate

    func session(_ session: ARSession, didUpdate frame: ARFrame) {
        // OpenRover lanes: own 10 Hz gate; copies the depth buffers and returns at once.
        depthLanes.ingest(frame)
        // Throttle to 10 Hz by ARKit frame timestamp.
        if lastEmittedFrameTime >= 0 && frame.timestamp - lastEmittedFrameTime < Self.samplePeriodS {
            return
        }
        lastEmittedFrameTime = frame.timestamp

        let camera = frame.camera
        let transform = camera.transform
        let pos = transform.translation
        let quat = simd_quatf(transform)
        // ARKit eulerAngles order is (pitch, yaw, roll) as (x, y, z).
        // Reorder to [roll, pitch, yaw] for the JSON schema.
        let e = camera.eulerAngles
        let euler = SIMD3<Float>(e.z, e.x, e.y)

        let (stateString, reasonString) = trackingStrings(camera.trackingState)
        let health = depthHealth(from: frame)
        let meshCount = meshAnchorIDs.count

        // Trajectory with a jump guard. A rejected step still updates
        // lastPosition (the new pose is the truth after a relocalize),
        // it just does not count as distance traveled.
        var step: Double = 0
        if let last = lastPosition {
            let d = distance(pos, last)
            if d <= Self.maxPlausibleStepM {
                step = Double(d)
                trajectoryLength += step
            } else {
                emitEvent("jump_rejected",
                          String(format: "Rejected %.2f m step as a tracking jump", d))
            }
        }
        lastPosition = pos
        let traj = trajectoryLength

        DispatchQueue.main.async {
            self.trackingStateText = stateString
            self.trackingReasonText = reasonString ?? ""
            self.depthHealth = health
            self.meshAnchorCount = meshCount
            self.trajectoryLengthM = traj
        }

        let sample = FrameSample(
            frameTimestamp: frame.timestamp,
            pos: pos, quat: quat, euler: euler,
            trackingState: stateString, trackingReason: reasonString,
            depthHealth: health, meshAnchorCount: meshCount,
            trajLenM: traj, stepM: step
        )
        DispatchQueue.main.async { self.onFrameSample?(sample) }
    }

    func session(_ session: ARSession, didAdd anchors: [ARAnchor]) {
        for anchor in anchors {
            if let meshAnchor = anchor as? ARMeshAnchor {
                meshAnchorIDs.insert(meshAnchor.identifier)
                DispatchQueue.main.async { self.meshAnchorCount = self.meshAnchorIDs.count }
            }
            if let imageAnchor = anchor as? ARImageAnchor,
               let name = imageAnchor.referenceImage.name {
                let count = (checkpointCounts[name] ?? 0) + 1
                checkpointCounts[name] = count
                DispatchQueue.main.async { self.checkpointsDetected[name] = count }
                let detection = CheckpointDetection(
                    checkpointID: name,
                    pos: imageAnchor.transform.translation,
                    quat: simd_quatf(imageAnchor.transform),
                    firstSeen: count == 1,
                    count: count
                )
                DispatchQueue.main.async { self.onCheckpoint?(detection) }
            }
        }
    }

    func session(_ session: ARSession, didRemove anchors: [ARAnchor]) {
        for anchor in anchors {
            if anchor is ARMeshAnchor {
                meshAnchorIDs.remove(anchor.identifier)
            }
        }
        DispatchQueue.main.async { self.meshAnchorCount = self.meshAnchorIDs.count }
    }

    func session(_ session: ARSession, didFailWithError error: Error) {
        DispatchQueue.main.async { self.statusMessage = "Session error: \(error.localizedDescription)" }
        DispatchQueue.main.async { self.onSessionInterrupted?() }
        emitEvent("session_error", error.localizedDescription)
    }

    func sessionWasInterrupted(_ session: ARSession) {
        DispatchQueue.main.async { self.statusMessage = "Session interrupted" }
        DispatchQueue.main.async { self.depthLanes.sessionInterrupted() }
        DispatchQueue.main.async { self.onSessionInterrupted?() }
        emitEvent("session_interrupted", "ARKit session interrupted (call, alert, or app switch).")
    }

    func sessionInterruptionEnded(_ session: ARSession) {
        DispatchQueue.main.async { self.statusMessage = "Running" }
        DispatchQueue.main.async { self.depthLanes.sessionResumed() }
        emitEvent("session_interruption_ended", "ARKit session resumed after interruption.")
    }

    func session(_ session: ARSession, cameraDidChangeTrackingState camera: ARCamera) {
        let (stateString, reasonString) = trackingStrings(camera.trackingState)
        DispatchQueue.main.async {
            self.trackingStateText = stateString
            self.trackingReasonText = reasonString ?? ""
        }
    }

    // MARK: - Private

    private func trackingStrings(_ state: ARCamera.TrackingState) -> (String, String?) {
        switch state {
        case .normal:
            return ("normal", nil)
        case .notAvailable:
            return ("not_available", nil)
        case .limited(let reason):
            switch reason {
            case .initializing: return ("limited", "initializing")
            case .excessiveMotion: return ("limited", "excessive_motion")
            case .insufficientFeatures: return ("limited", "insufficient_features")
            case .relocalizing: return ("limited", "relocalizing")
            @unknown default: return ("limited", "unknown")
            }
        }
    }

    /// COMPUTED depth health from the LiDAR confidence map.
    /// The confidence map is one byte per pixel with values matching
    /// ARConfidenceLevel raw values: 0 low, 1 medium, 2 high.
    /// Expected size is 256x192. The depth map itself is Float32
    /// meters; this function reads only the confidence map, which is
    /// all the health monitor needs, so no depth pixels are streamed.
    private func depthHealth(from frame: ARFrame) -> DepthHealth {
        guard let depthData = frame.sceneDepth,
              let confidenceMap = depthData.confidenceMap else {
            return .unavailable
        }
        let width = CVPixelBufferGetWidth(confidenceMap)
        let height = CVPixelBufferGetHeight(confidenceMap)
        guard width > 0, height > 0 else { return .unavailable }
        CVPixelBufferLockBaseAddress(confidenceMap, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(confidenceMap, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddress(confidenceMap) else {
            return .unavailable
        }
        let bytesPerRow = CVPixelBufferGetBytesPerRow(confidenceMap)
        let ptr = base.assumingMemoryBound(to: UInt8.self)
        var medHigh = 0
        var high = 0
        let total = width * height
        // Row-by-row walk: bytesPerRow can exceed width (padding).
        for row in 0..<height {
            let rowPtr = ptr.advanced(by: row * bytesPerRow)
            for col in 0..<width {
                let v = rowPtr[col]
                if v >= 1 { medHigh += 1 }
                if v >= 2 { high += 1 }
            }
        }
        return DepthHealth(
            fractionMedHigh: Double(medHigh) / Double(total),
            fractionHigh: Double(high) / Double(total),
            valid: true, width: width, height: height
        )
    }

    private func emitEvent(_ name: String, _ message: String) {
        DispatchQueue.main.async { self.onEvent?(name, message) }
    }
}
