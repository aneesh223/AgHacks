// DepthLanes.swift
// OpenRover
//
// ARKit scene depth in, RoverLogic obstacle lanes out. Adapted from OpenCane
// ios/CaneKit/Depth/DepthFrameProcessor.swift (repo aritroBh/OpenCane, commit fe86e10, author
// Aritro Bhattacharjee; that repository predates this hackathon): distances from the smoothed
// map (raw when there is none) with the larger of the smoothed and raw blind share per lane,
// the same LaneGeometry construction from intrinsics and the camera transform, and
// the same portrait mapping (LaneConfig defaults rotateForPortrait = true, mirrorLeftRight = false,
// which is how OpenCane read lanes on an upright phone with the back camera facing forward).
// Changed: depth and confidence are copied out of the frame in the callback and the lane math
// runs on a serial queue (OpenCane read the buffers in place on its delegate queue); rotation rate
// comes from consecutive camera transforms instead of the gyro; readiness, advisory and cue
// rendering are driven from here.
//
// Threading: every method and published property is main thread only. ARSessionManager's
// delegate runs on the main queue (no delegateQueue is set), so `ingest` is called on main.
// The copy holds no ARKit object; the ARFrame is never retained past the delegate callback.
//
// Honesty: lanes are an operator advisory. Thresholds are DESIGN, the camera height default is
// ASSUMED, and nothing here has run on the cart. It gates nothing.

import ARKit
import Foundation
import RoverLogic
import simd

/// Publishes the latest lane report, depth readiness, advisory and Depth card numbers.
/// Owned by `ARSessionManager` (`depthLanes`).
final class DepthLanes: ObservableObject {

    /// Numbers for the Sense "Depth" card, from the last depth frame.
    struct Stats: Equatable {
        /// COMPUTED. Share of confidence pixels at medium or high (0 to 1); nil without a map.
        var confidentFraction: Float?
        /// Depth map size in pixels (expected 256 x 192).
        var width: Int
        var height: Int
        /// True when the temporally smoothed map was used.
        var smoothed: Bool
    }

    // MARK: Constants

    /// DESIGN. Lane publish rate (Hz). The cart moves under 1 m/s.
    static let publishRateHz: Double = 10
    /// DESIGN. Readiness poll period (s), so stale and timed out appear without frames.
    static let pollPeriodS: TimeInterval = 0.1
    /// ASSUMED. Camera height above the ground until the operator sets the measured value.
    static let defaultCameraHeightCm = 95
    /// DESIGN. Stepper range and step for the camera height (cm).
    static let cameraHeightRangeCm = 40...160
    static let cameraHeightStepCm = 5
    static let cameraHeightKey = "openrover.cameraHeightCm"

    // MARK: Published (main)

    @Published private(set) var report: LaneReport?
    @Published private(set) var readiness: DepthReadinessState
    @Published private(set) var advisory: ObstacleAdvisory
    @Published private(set) var stats: Stats?
    /// Simulator fixture only (`--simulated-lanes`); always false on a device.
    @Published private(set) var isSimulated = false
    /// Camera height above the ground (cm), persisted. Used by the lane math's ground rejection.
    @Published var cameraHeightCm: Int {
        didSet {
            guard cameraHeightCm != oldValue else { return }
            UserDefaults.standard.set(cameraHeightCm, forKey: Self.cameraHeightKey)
            cameraHeightIsDefault = false
        }
    }
    /// True until the operator changes the camera height (the value is the ASSUMED default).
    @Published private(set) var cameraHeightIsDefault: Bool

    /// Obstacle cues follow this publisher's reports and readiness.
    let haptics = ORHaptics()
    /// Event hook (name, message) into the existing event log path.
    var onEvent: ((String, String) -> Void)?

    // MARK: Private (main)

    private var machine: DepthReadiness
    private var gate = PublishGate(maxRate: DepthLanes.publishRateHz)
    private var pollTimer: Timer?
    /// Bumped on start and stop so a result computed for an earlier run is dropped.
    private var generation = 0
    private var busy = false
    private var lastPose: (rotation: simd_quatf, time: TimeInterval)?
    private var lastLoggedLevel: String?
    /// Level waiting to be logged and when it first appeared (report clock).
    private var pendingLevel: (key: String, message: String, since: TimeInterval)?
    /// DESIGN. A nearest-lane level must hold this long (s) before it is logged.
    static let levelLogHoldS: TimeInterval = 0.5

    // MARK: Private (queue only)

    private let queue = DispatchQueue(label: "openrover.depth.lanes", qos: .userInitiated)
    private var nearHold = NearHold()

    init(sceneDepthSupported: Bool = ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth),
         arguments: [String] = ProcessInfo.processInfo.arguments) {
        let saved = UserDefaults.standard.object(forKey: Self.cameraHeightKey) as? Int
        cameraHeightCm = saved ?? Self.defaultCameraHeightCm
        cameraHeightIsDefault = saved == nil
        machine = DepthReadiness(sceneDepthSupported: sceneDepthSupported)
        readiness = machine.state
        advisory = ObstacleAdvisory.evaluate(report: nil, readiness: machine.state)
        #if targetEnvironment(simulator)
        if arguments.contains("--simulated-lanes") { loadSimulatedFixture() }
        #endif
    }

    // MARK: Lifecycle (main, from ARSessionManager)

    /// Capture started and the session is about to run.
    func start() {
        guard !isSimulated, readiness != .unsupported else { return }
        generation += 1
        gate = PublishGate(maxRate: Self.publishRateHz)
        lastPose = nil
        busy = false
        report = nil
        stats = nil
        lastLoggedLevel = nil
        pendingLevel = nil
        queue.async { self.nearHold.reset() }
        setReadiness(machine.start(at: ProcessInfo.processInfo.systemUptime))
        pollTimer?.invalidate()
        let timer = Timer(timeInterval: Self.pollPeriodS, repeats: true) { [weak self] _ in
            guard let self else { return }
            self.setReadiness(self.machine.poll(at: ProcessInfo.processInfo.systemUptime))
        }
        // `.common` so stale and timed out still appear while the page is being scrolled.
        RunLoop.main.add(timer, forMode: .common)
        pollTimer = timer
    }

    /// Capture stopped. Cues stop at once.
    func stop() {
        guard !isSimulated else { return }
        generation += 1
        pollTimer?.invalidate()
        pollTimer = nil
        report = nil
        stats = nil
        setReadiness(machine.stop())
    }

    func sessionInterrupted() {
        guard !isSimulated else { return }
        setReadiness(machine.interrupt())
    }

    func sessionResumed() {
        guard !isSimulated else { return }
        setReadiness(machine.resume(at: ProcessInfo.processInfo.systemUptime))
    }

    // MARK: Frames (main, from the delegate callback)

    /// Called for every ARFrame. Throttled to `publishRateHz`; copies the depth buffers and
    /// returns, so the frame is not retained.
    func ingest(_ frame: ARFrame) {
        guard !isSimulated, pollTimer != nil, !busy else { return }
        guard gate.shouldPublish(at: frame.timestamp) else { return }

        let camera = frame.camera
        let tracking: Bool = { if case .normal = camera.trackingState { return true }; return false }()
        let trusted = LaneReport.isTrusted(rotationRate: rotationRate(camera.transform, at: frame.timestamp, tracking: tracking))
        let smoothed = frame.smoothedSceneDepth != nil
        guard let depth = frame.smoothedSceneDepth ?? frame.sceneDepth,
              let copy = DepthCopy(depth: depth.depthMap, confidence: depth.confidenceMap) else {
            publish(.noDepth(at: frame.timestamp, isTrusted: trusted, trackingNormal: tracking),
                    stats: nil, generation: generation)
            return
        }
        // OpenCane: when the smoothed map is used, also read the raw map (a different buffer) for
        // the blind share, because smoothing holds stale values while a surface arrives.
        let rawCopy: DepthCopy? = {
            guard smoothed, let raw = frame.sceneDepth, raw.depthMap !== depth.depthMap else { return nil }
            return DepthCopy(depth: raw.depthMap, confidence: raw.confidenceMap)
        }()
        let geometry = Self.geometry(camera, depthWidth: copy.width, depthHeight: copy.height)
        var config = LaneConfig()
        config.cameraHeightCm = Float(cameraHeightCm)
        let timestamp = frame.timestamp
        let gen = generation
        busy = true
        queue.async { [weak self] in
            guard let self else { return }
            var grid = LaneMath.computeLanes(depth: copy.depth, confidence: copy.confidence,
                                             width: copy.width, height: copy.height,
                                             config: config, geometry: geometry)
            if let rawCopy, rawCopy.width == copy.width, rawCopy.height == copy.height {
                let rawGrid = LaneMath.computeLanes(depth: rawCopy.depth, confidence: rawCopy.confidence,
                                                    width: rawCopy.width, height: rawCopy.height,
                                                    config: config, geometry: geometry)
                grid = grid.mergingBlindShare(from: rawGrid)
            }
            grid = self.nearHold.apply(grid, trusted: trusted)
            let report = LaneReport(grid: grid, timestamp: timestamp, depthAvailable: true,
                                    isTrusted: trusted, trackingNormal: tracking)
            let stats = Stats(confidentFraction: copy.confidentFraction, width: copy.width,
                              height: copy.height, smoothed: smoothed)
            DispatchQueue.main.async {
                self.busy = false
                self.publish(report, stats: stats, generation: gen)
            }
        }
    }

    // MARK: Private

    private func publish(_ new: LaneReport, stats newStats: Stats?, generation gen: Int) {
        guard gen == generation, pollTimer != nil else { return }
        report = new
        stats = newStats
        setReadiness(machine.frame(new), force: true)
        logNearestLevelChange()
    }

    /// Publishes readiness and, on a change or a new report, the advisory and the cues.
    private func setReadiness(_ state: DepthReadinessState, force: Bool = false) {
        let changed = state != readiness
        if changed { readiness = state }
        guard changed || force else { return }
        advisory = ObstacleAdvisory.evaluate(report: report, readiness: state)
        haptics.follow(report: report, readiness: state)
    }

    /// Mean rotation rate (rad/s) since the previous published frame, from the camera
    /// orientation. 0 (trusted) without a usable previous pose, as OpenCane did before the first
    /// gyro sample. DESIGN: not compared against the gyro on the cart.
    private func rotationRate(_ transform: simd_float4x4, at time: TimeInterval, tracking: Bool) -> Float {
        let rotation = simd_quatf(transform)
        defer { lastPose = tracking ? (rotation, time) : nil }
        guard let last = lastPose else { return 0 }
        let dt = Float(time - last.time)
        guard dt > 0.001, dt < 0.5 else { return 0 }
        var angle = (rotation * last.rotation.inverse).angle
        if angle > .pi { angle = 2 * .pi - angle }
        return angle / dt
    }

    /// LaneGeometry from the intrinsics scaled to the depth map and the gravity-aligned camera
    /// transform (API.md); nil while tracking is not available (identity pose), which puts the
    /// lane math in rows mode.
    private static func geometry(_ camera: ARCamera, depthWidth w: Int, depthHeight h: Int) -> LaneGeometry? {
        if case .notAvailable = camera.trackingState { return nil }
        let res = camera.imageResolution
        guard res.width > 0, res.height > 0 else { return nil }
        let sx = Float(w) / Float(res.width), sy = Float(h) / Float(res.height)
        let K = camera.intrinsics, T = camera.transform
        return LaneGeometry(fx: K[0][0] * sx, fy: K[1][1] * sy, cx: K[2][0] * sx, cy: K[2][1] * sy,
                            upX: T.columns.0.y, upY: T.columns.1.y, upZ: T.columns.2.y)
    }

    /// One event line when the nearest lane's tile level changes and holds for `levelLogHoldS`,
    /// from trusted, tracking-normal reports while ready only.
    private func logNearestLevelChange() {
        guard readiness == .ready, let report, report.isTrusted, report.trackingNormal else {
            pendingLevel = nil
            return
        }
        let key: String, message: String
        if let lane = report.nearestLane {
            let reading = report.grid[lane]
            let word = TileLevel.level(for: reading).word
            key = "\(lane.name) \(word)"
            message = "Nearest lane \(lane.name): \(word), \(reading.displayDistance) (DESIGN thresholds)"
        } else if report.lanesWithData == 0 {
            key = "no data"
            message = "No lane has depth data"
        } else {
            let missing = Lane.allCases.count - report.lanesWithData
            key = "none seen \(missing)"
            message = missing == 0 ? "No obstacle seen in the lanes"
                : "No obstacle seen; \(missing) lane(s) without data"
        }
        guard key != lastLoggedLevel else {
            pendingLevel = nil
            return
        }
        if pendingLevel?.key != key {
            pendingLevel = (key, message, report.timestamp)
            return
        }
        guard let pending = pendingLevel, report.timestamp - pending.since >= Self.levelLogHoldS else { return }
        lastLoggedLevel = key
        pendingLevel = nil
        onEvent?("lane_level", message)
    }

    #if targetEnvironment(simulator)
    /// SIMULATED fixture for screenshots: left 2.4 m, center 1.1 m, right no data, ready.
    private func loadSimulatedFixture() {
        isSimulated = true
        let grid = LaneGrid(left: LaneReading(distance: 2.4), center: LaneReading(distance: 1.1), right: .noData)
        let fixture = LaneReport(grid: grid, timestamp: 0, depthAvailable: true)
        report = fixture
        readiness = .ready
        advisory = ObstacleAdvisory.evaluate(report: fixture, readiness: .ready)
    }
    #endif
}

/// Depth and confidence copied out of the ARFrame's pixel buffers (tight rows), so the frame is
/// released when the delegate callback returns. About 245 KB per copy at 256 x 192.
private struct DepthCopy: Sendable {
    let depth: [Float]
    let confidence: [UInt8]?
    let width: Int
    let height: Int

    /// COMPUTED share of confidence pixels at medium or high (ARConfidenceLevel 1 or 2).
    var confidentFraction: Float? {
        guard let confidence, !confidence.isEmpty else { return nil }
        return Float(confidence.reduce(0) { $0 + ($1 >= 1 ? 1 : 0) }) / Float(confidence.count)
    }

    init?(depth map: CVPixelBuffer, confidence conf: CVPixelBuffer?) {
        guard CVPixelBufferGetPixelFormatType(map) == kCVPixelFormatType_DepthFloat32 else { return nil }
        let w = CVPixelBufferGetWidth(map), h = CVPixelBufferGetHeight(map)
        guard w > 0, h > 0 else { return nil }
        CVPixelBufferLockBaseAddress(map, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(map, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddress(map) else { return nil }
        let stride = CVPixelBufferGetBytesPerRow(map)
        var d = [Float](repeating: 0, count: w * h)
        d.withUnsafeMutableBytes { dst in
            for row in 0..<h {
                dst.baseAddress!.advanced(by: row * w * MemoryLayout<Float>.stride)
                    .copyMemory(from: base.advanced(by: row * stride), byteCount: w * MemoryLayout<Float>.stride)
            }
        }
        var c: [UInt8]?
        if let conf, CVPixelBufferGetWidth(conf) == w, CVPixelBufferGetHeight(conf) == h {
            CVPixelBufferLockBaseAddress(conf, .readOnly)
            defer { CVPixelBufferUnlockBaseAddress(conf, .readOnly) }
            if let cBase = CVPixelBufferGetBaseAddress(conf) {
                let cStride = CVPixelBufferGetBytesPerRow(conf)
                var bytes = [UInt8](repeating: 0, count: w * h)
                bytes.withUnsafeMutableBytes { dst in
                    for row in 0..<h {
                        dst.baseAddress!.advanced(by: row * w).copyMemory(from: cBase.advanced(by: row * cStride), byteCount: w)
                    }
                }
                c = bytes
            }
        }
        depth = d
        confidence = c
        width = w
        height = h
    }
}
