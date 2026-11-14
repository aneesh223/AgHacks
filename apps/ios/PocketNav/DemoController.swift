// DemoController.swift
// PocketNav iOS demo app
//
// Central wiring: owns the AR session, GPS, IMU, health monitor,
// streamer, and local logger, and connects them. One Start button
// starts one run across all of them; one Stop button ends it.
//
// Data flow per record type:
// - Pose (10 Hz): ARSessionManager -> PoseRecord -> log + stream,
//   plus health monitor VIO and LiDAR updates.
// - IMU (100 Hz in, 20 Hz out): every sample is logged locally,
//   every 5th sample is streamed. The local file is the full-rate
//   record; the decimation is documented, not hidden.
// - GPS (about 1 Hz): every fix is logged; only valid fixes
//   (horizontalAccuracy >= 0) are streamed as measurements.
// - Checkpoint: on every ARImageAnchor add, logged and streamed,
//   and it resets the distance-since-anchor drift term.
// - Health (1 Hz): snapshot logged and streamed on a timer tick.
// - Event: session markers and warnings, logged and streamed.
// - UWB: every UWBRangingManager reading, logged and streamed as a
//   uwb record. Log and stream only; the scored Python filter does
//   not consume it, and UWB does not replace GPS.
//
// All timestamps use the envelope in Models.swift. t_mono is the
// monotonic clock and is the only clock used for intervals.

import Combine
import CoreLocation
import CoreMotion
import Foundation
import RoverLogic
import UIKit

final class DemoController: ObservableObject {

    // MARK: Owned components (created once, wired in init)

    let arManager = ARSessionManager()
    let locationManager = LocationManager()
    let motionManager = MotionManager()
    let health = HealthMonitor()
    let stream = StreamClient()
    /// This run's session_start record. The link drops records until its handshake completes, so
    /// the record is sent again each time the link connects (same seq), and the laptop's run file
    /// always opens with it and marks every reconnect.
    private var sessionStartRecord: SessionStartRecord?
    private var streamStateSink: AnyCancellable?
    let logger = LocalLogger()

    private static let roleDefaultsKey = "pocketnav.uwb_role"

    /// Explicit UWB role for ranging between phones.
    /// Brain posts "brain" and reads "anchor".
    /// Anchor posts "anchor" and reads "brain".
    /// Guarded while recording; persisted in UserDefaults.
    @Published var role: UWBRole = {
        let saved = UserDefaults.standard.string(forKey: "pocketnav.uwb_role")
        return saved.flatMap { UWBRole(rawValue: $0) } ?? .brain
    }() {
        didSet {
            guard role != oldValue else { return }
            guard !isRecording else {
                role = oldValue
                return
            }
            UserDefaults.standard.set(role.rawValue, forKey: Self.roleDefaultsKey)
            rebuildUWBManager()
        }
    }

    /// ~~DESIGN role rule: LiDAR phone is brain, non-LiDAR is anchor.~~
    /// Struck Nov 13: physical test phone choices changed (e.g. two Pro
    /// models with LiDAR), and LiDAR is a capability, not a UWB role.
    /// Role is now chosen explicitly by the user (Brain or Anchor).
    @Published private(set) var uwb: UWBRangingManager = {
        let saved = UserDefaults.standard.string(forKey: "pocketnav.uwb_role")
        let role = saved.flatMap { UWBRole(rawValue: $0) } ?? .brain
        return UWBRangingManager(deviceId: role.deviceId, peerId: role.peerId)
    }()

    // MARK: Published state (for the UI)

    @Published private(set) var isRecording = false {
        // The one place the screen-awake flag follows the recording state (RoverLogic ScreenAwake),
        // so every stop path that ends recording restores Auto-Lock.
        didSet {
            guard isRecording != oldValue else { return }
            if isRecording { idleTimerBefore = UIApplication.shared.isIdleTimerDisabled }
            UIApplication.shared.isIdleTimerDisabled =
                ScreenAwake.idleTimerDisabled(recording: isRecording, before: idleTimerBefore)
        }
    }
    /// `isIdleTimerDisabled` as it was when the current capture started.
    private var idleTimerBefore = false
    @Published private(set) var runID: String = ""
    @Published private(set) var recordsWritten: Int = 0
    /// Wall-clock start of the current run, for the capture bar's elapsed time; nil when idle.
    @Published private(set) var runStartedAt: Date?
    @Published private(set) var logFileName: String = "No run yet"
    /// Laptop address and port; persisted in UserDefaults so a pairing survives relaunch.
    @Published var serverHost: String = UserDefaults.standard.string(forKey: "pocketnav.server_host") ?? "" {
        didSet { UserDefaults.standard.set(serverHost, forKey: "pocketnav.server_host") }
    }
    @Published var serverPort: String = UserDefaults.standard.string(forKey: "pocketnav.server_port") ?? "8765" {
        didSet { UserDefaults.standard.set(serverPort, forKey: "pocketnav.server_port") }
    }

    /// URL of the current run log file, for the Share button.
    var logFileURL: URL? { logger.fileURL }

    /// Stream every Nth IMU sample: 100 Hz in, 20 Hz out.
    static let imuStreamDecimation: Int = 5
    /// GPS accuracy (m) at or below which a fix resets the drift term.
    static let anchorGPSAccM: Double = 2.0

    private var imuCounter: Int = 0
    private var healthTimer: Timer?

    init() {
        streamStateSink = stream.$state.removeDuplicates().sink { [weak self] state in
            guard state == .connected, let self, self.isRecording, let record = self.sessionStartRecord else { return }
            self.stream.send(record)
        }
        // ARKit pose samples (10 Hz, main queue).
        arManager.onFrameSample = { [weak self] sample in
            self?.handleFrameSample(sample)
        }
        arManager.onCheckpoint = { [weak self] detection in
            self?.handleCheckpoint(detection)
        }
        arManager.onEvent = { [weak self] name, message in
            self?.handleEvent(name: name, message: message)
        }
        // GPS fixes (about 1 Hz).
        locationManager.onFix = { [weak self] fix in
            self?.handleGPSFix(fix)
        }
        // IMU samples (up to 100 Hz, motion queue, never main).
        // This handler only logs and streams; it touches no UI state.
        motionManager.onSample = { [weak self] motion in
            self?.handleIMUSample(motion)
        }
        // UWB readings (main queue), including one unavailable reading
        // after 2 s without a distance.
        uwb.onMeasurement = { [weak self] m in
            self?.handleUWB(m)
        }
        // Rehearsal faults changed mid-run: say so in the log (the 1 Hz health records also
        // carry simulated_dead), so a rehearsal log is never mistaken for a real run.
        health.onSimulatedDeadChange = { [weak self] forced in
            self?.handleEvent(name: "rehearsal_faults", message: Self.faultsMessage(forced))
        }
    }

    /// "SIMULATED rehearsal faults forced: gps, vio." or "No rehearsal faults forced."
    private static func faultsMessage(_ forced: Set<SourceKind>) -> String {
        let names = SourceKind.allCases.filter { forced.contains($0) }.map(\.rawValue)
        return names.isEmpty ? "No rehearsal faults forced."
            : "SIMULATED rehearsal faults forced: \(names.joined(separator: ", "))."
    }

    // MARK: Run control

    /// Start a run: new log file, stream connect, sensors on.
    /// Safe to call when already recording (no-op).
    func startRun() {
        guard !isRecording else { return }
        guard let runID = logger.startRun() else {
            handleEvent(name: "log_start_failed",
                        message: "Could not create the log file in Documents.")
            return
        }
        self.runID = runID
        logFileName = "\(runID).jsonl"
        imuCounter = 0
        health.reset()
        runStartedAt = Date()
        isRecording = true

        // Stream first: the session_start record goes over the wire too.
        let port = Int(serverPort) ?? 8765
        if !serverHost.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            stream.connect(host: serverHost, port: port)
        }
        // Preflight capabilities before the session starts, so the
        // session_start record reports real values, not defaults.
        let caps = ARSessionManager.preflight()
        let startRecord = SessionStartRecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.sessionStart,
            runID: runID,
            device: UIDevice.current.model + " " + UIDevice.current.systemVersion,
            iosVersion: UIDevice.current.systemVersion,
            appVersion: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0",
            sceneDepthEnabled: caps.sceneDepth,
            meshEnabled: caps.mesh,
            markerNames: caps.markerNames,
            imuHz: MotionManager.requestedHz,
            poseStreamHz: 1.0 / ARSessionManager.samplePeriodS,
            note: (health.simulatedDead.isEmpty ? "" : Self.faultsMessage(health.simulatedDead) + " ")
                + "ARKit is Apple's VIO. Team contribution is the fusion layer, health monitor, and evaluation harness. Phone accuracy, useful depth range and calibration are UNMEASURED for this run. Phone results do not establish robot accuracy or treatment authorization."
        )
        sessionStartRecord = startRecord
        emit(startRecord)
        if !health.simulatedDead.isEmpty {
            handleEvent(name: "rehearsal_faults", message: Self.faultsMessage(health.simulatedDead))
        }

        locationManager.requestPermission()
        locationManager.start()
        motionManager.start()
        arManager.start()

        // UWB after ARKit, so camera assistance shares the running
        // ARSession. The token relay runs on the same laptop as the
        // receiver. Capability is logged, never claimed as ranging.
        handleEvent(name: "uwb_capability",
                    message: "\(uwb.deviceId): \(UWBRangingManager.capabilityText())")
        if !serverHost.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            uwb.start(relayHost: serverHost, arSession: arManager.session)
        }

        // 1 Hz health tick: GPS staleness scoring plus a health
        // snapshot on the stream and in the log.
        healthTimer?.invalidate()
        healthTimer = Timer.scheduledTimer(withTimeInterval: 1.0, repeats: true) { [weak self] _ in
            self?.healthTick()
        }
    }

    /// Stop a run: sensors off, stream closed, log file flushed.
    func stopRun() {
        guard isRecording else { return }
        healthTimer?.invalidate()
        healthTimer = nil
        handleEvent(name: "session_end", message: "Run stopped by the user.")
        uwb.stop()
        arManager.stop()
        locationManager.stop()
        motionManager.stop()
        stream.disconnect()
        logger.endRun()
        runStartedAt = nil
        isRecording = false
    }

    func requestLocationPermission() {
        locationManager.requestPermission()
    }

    /// Explicitly change the UWB role when idle.
    /// Guarded while recording: active runs cannot switch roles.
    func setRole(_ newRole: UWBRole) {
        guard !isRecording else { return }
        role = newRole
    }

    private func rebuildUWBManager() {
        uwb.stop()
        uwb.onMeasurement = nil
        let manager = UWBRangingManager(deviceId: role.deviceId, peerId: role.peerId)
        manager.onMeasurement = { [weak self] m in
            self?.handleUWB(m)
        }
        self.uwb = manager
    }

    // MARK: - Handlers

    private func handleFrameSample(_ sample: FrameSample) {
        guard isRecording else { return }
        // Drift term: grows with distance traveled, reset by anchors.
        health.distanceSinceAnchorM += sample.stepM
        health.updateVIO(trackingState: sample.trackingState,
                         reason: sample.trackingReason,
                         tMono: LocalLogger.nowMono())
        health.updateLiDAR(fractionMedHigh: sample.depthHealth.fractionMedHigh,
                           valid: sample.depthHealth.valid,
                           tMono: LocalLogger.nowMono())
        let record = PoseRecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.pose,
            runID: runID,
            pos: [Double(sample.pos.x), Double(sample.pos.y), Double(sample.pos.z)],
            quat: sample.quat.jsonArray,
            euler: [Double(sample.euler.x), Double(sample.euler.y), Double(sample.euler.z)],
            trackingState: sample.trackingState,
            trackingReason: sample.trackingReason,
            depthHealth: sample.depthHealth,
            meshAnchors: sample.meshAnchorCount,
            trajLenM: sample.trajLenM
        )
        emit(record)
    }

    private func handleCheckpoint(_ detection: CheckpointDetection) {
        guard isRecording else { return }
        // A checkpoint crossing is a position anchor: it resets the
        // drift term, the same way a loop closure would in the fusion
        // layer. The anchor pose is the marker pose in the world frame.
        health.distanceSinceAnchorM = 0
        let record = CheckpointRecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.checkpoint,
            runID: runID,
            checkpointID: detection.checkpointID,
            pos: [Double(detection.pos.x), Double(detection.pos.y), Double(detection.pos.z)],
            quat: detection.quat.jsonArray,
            firstSeen: detection.firstSeen,
            count: detection.count
        )
        emit(record)
    }

    private func handleGPSFix(_ fix: CLLocation) {
        guard isRecording else { return }
        let valid = fix.horizontalAccuracy >= 0
        let record = GPSRecord(
            t: fix.timestamp.timeIntervalSince1970,
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.gps,
            runID: runID,
            lat: fix.coordinate.latitude,
            lon: fix.coordinate.longitude,
            altM: fix.altitude,
            hAccM: fix.horizontalAccuracy,
            vAccM: fix.verticalAccuracy,
            speedMps: fix.speed >= 0 ? fix.speed : nil,
            courseDeg: fix.course >= 0 ? fix.course : nil,
            valid: valid
        )
        // Log every fix, stream only valid ones.
        logger.append(record)
        if valid { stream.send(record) }
        health.updateGPS(hAccM: fix.horizontalAccuracy, tMono: LocalLogger.nowMono())
        if valid && fix.horizontalAccuracy <= Self.anchorGPSAccM {
            health.distanceSinceAnchorM = 0
        }
    }

    private func handleIMUSample(_ motion: CMDeviceMotion) {
        guard isRecording else { return }
        let record = IMURecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.imu,
            runID: runID,
            accel: [motion.userAcceleration.x, motion.userAcceleration.y, motion.userAcceleration.z],
            gravity: [motion.gravity.x, motion.gravity.y, motion.gravity.z],
            gyro: [motion.rotationRate.x, motion.rotationRate.y, motion.rotationRate.z],
            quat: [motion.attitude.quaternion.x, motion.attitude.quaternion.y,
                   motion.attitude.quaternion.z, motion.attitude.quaternion.w]
        )
        // Full rate to the local log, decimated to the stream.
        logger.append(record)
        imuCounter += 1
        if imuCounter % Self.imuStreamDecimation == 0 {
            stream.send(record)
        }
    }

    /// Streams one event to the laptop only while a capture runs and the link reads connected.
    /// Returns false when nothing was attempted. Otherwise the event goes to the local log and the
    /// stream, and `delivered` (main queue) reports whether the transport completed the send: the
    /// link reads connected before the WebSocket handshake finishes, so queued is not delivered.
    /// Used for Listen results (`listen_result`).
    @discardableResult
    func sendEventToLaptop(name: String, message: String, delivered: @escaping (Bool) -> Void) -> Bool {
        guard isRecording, stream.state == .connected else { return false }
        let record = EventRecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.event,
            runID: runID,
            name: name,
            message: message
        )
        logger.append(record)
        stream.send(record, completion: delivered)
        return true
    }

    /// The app became active: while recording, the laptop link reconnects now if it was waiting to
    /// retry, or checks a connected socket is still alive.
    func appBecameActive() {
        guard isRecording else { return }
        stream.appBecameActive()
    }

    private func handleEvent(name: String, message: String) {
        guard isRecording else { return }
        let record = EventRecord(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            type: MessageType.event,
            runID: runID,
            name: name,
            message: message
        )
        emit(record)
    }

    private func handleUWB(_ m: UWBMeasurement) {
        guard isRecording else { return }
        emit(UWBRecord(measurement: m, t: LocalLogger.nowEpoch(),
                       seq: logger.nextSeq(), runID: runID))
    }

    private func healthTick() {
        guard isRecording else { return }
        health.tick(tMono: LocalLogger.nowMono())
        let snapshot = health.snapshot(
            t: LocalLogger.nowEpoch(),
            tMono: LocalLogger.nowMono(),
            seq: logger.nextSeq(),
            runID: runID
        )
        emit(snapshot)
        recordsWritten = logger.recordsWritten
    }

    /// Log and stream one record.
    private func emit<T: Encodable>(_ record: T) {
        logger.append(record)
        stream.send(record)
    }
}
