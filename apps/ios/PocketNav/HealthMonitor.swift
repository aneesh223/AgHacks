// HealthMonitor.swift
// PocketNav iOS demo app
//
// Per-source health scoring and quarantine. This is the integrity layer
// on the phone side: the same thresholds and state machine run in the
// Python fusion layer on organizer robot logs, so behavior matches
// across both sensor suites. The code is the contribution; ARKit pose
// output and CoreLocation fixes are inputs, not team-built estimators.
//
// PROVED vs COMPUTED: every number here is COMPUTED from live sensor
// data using the heuristics below. Nothing here is a proved bound.
// Thresholds are starting values to calibrate Friday night against the
// real venue (see BUILD.md checklist). If a threshold is wrong, the
// failure mode is a wrong go/slow/stop call, so calibrate them.
//
// State machine per source: ok -> degraded -> quarantined, with
// hysteresis so a single bad frame does not quarantine a source and a
// single good frame does not reintegrate one.
// - Quarantine: score in the bad band continuously for 1.0 s.
// - Reintegrate: score in the good band continuously for 2.0 s.
// - No frames: VIO and LiDAR score zero once no ARKit frame sample arrived for 1.0 s (DESIGN),
//   with the bad time counted from the last frame; an interrupted or failed AR session
//   quarantines both at once.
// Degraded sources get inflated covariance in the fusion layer;
// quarantined sources are excluded entirely until reintegrated.

import Foundation

enum SourceKind: String, CaseIterable {
    case gps
    case vio
    case lidar
}

enum HealthState: String {
    case ok
    case degraded
    case quarantined
}

struct SourceStatus {
    // A source that has not reported real data this run is not usable: it streams as
    // quarantined with score 0 (a state the laptop controller accepts) and keeps the detail
    // "no data yet", which the phone UI shows as NO DATA. Its first real data enters through
    // the normal reintegration wait (2.0 s of good evidence), like any quarantined source.
    var state: HealthState = .quarantined
    var score: Double = 0.0   // 0.0 to 1.0, 1.0 is perfect
    var detail: String = "no data yet"
    var badSince: Double?     // t_mono when the bad band started, nil if not bad
    var goodSince: Double?    // t_mono when the good band started, nil if not good
    // Last real measurement, kept while a source is simulated dead so
    // removing the toggle re-scores from real data, not from the
    // forced zero. Not part of the streamed record.
    var lastRealScore: Double = 0.0
    var lastRealDetail: String = "no data yet"

    var asRecord: SourceHealth {
        SourceHealth(state: state.rawValue, score: score, detail: detail)
    }
}

final class HealthMonitor: ObservableObject {

    // MARK: Tunable thresholds (calibrate Friday night)

    /// Seconds of continuous bad score before quarantine.
    static let quarantineAfterBadSeconds: Double = 1.0
    /// Seconds of continuous good score before reintegration.
    static let reintegrateAfterGoodSeconds: Double = 2.0
    /// Score at or above this is the good band.
    static let goodThreshold: Double = 0.6
    /// Score below this is the bad band; between bad and good is degraded.
    static let badThreshold: Double = 0.25

    /// GPS horizontal accuracy (m) that maps to a perfect score.
    static let gpsGoodAccM: Double = 2.0
    /// GPS horizontal accuracy (m) that maps to a zero score.
    static let gpsBadAccM: Double = 10.0
    /// Seconds without a GPS fix before GPS scores zero (stale fix).
    static let gpsStaleSeconds: Double = 5.0
    /// Seconds without an ARKit frame sample before VIO scores zero (DESIGN). The app feeds VIO
    /// and LiDAR once per emitted frame sample, every 0.1 s (DESIGN, ARSessionManager.samplePeriodS),
    /// so 1.0 s is ten missed samples in a row. A longer limit only keeps a stopped camera
    /// reading healthy for longer; a much shorter one could trip on a single late frame.
    static let vioStaleSeconds: Double = 1.0
    /// Seconds without an ARKit frame sample before LiDAR scores zero (DESIGN). Depth arrives on
    /// the same frame samples as VIO, so the limit and its reasoning are the same.
    static let lidarStaleSeconds: Double = 1.0
    /// Detail of a VIO or LiDAR source after the AR session was interrupted or failed.
    static let arInterruptedDetail = "AR session interrupted"

    /// Drift model for the uncertainty readout: meters of added 1-sigma
    /// uncertainty per meter traveled since the last anchor (a good GPS
    /// fix or a checkpoint crossing). 0.02 = 2 percent. PLACEHOLDER:
    /// measure the real drift Friday night and update this number.
    static let driftPerMeter: Double = 0.02
    /// Cap on the drift term so sigma stays bounded on a long run.
    static let maxDriftM: Double = 1.0
    /// Base 1-sigma (m) when VIO is healthy. Placeholder from the
    /// MobileEgo Vicon range (9-15 cm ATE); measure on the taped course.
    static let baseSigmaVIOOkM: Double = 0.10
    /// Base 1-sigma (m) when VIO is degraded but not quarantined.
    static let baseSigmaVIODegradedM: Double = 0.30
    /// Base 1-sigma (m) when VIO is quarantined and GPS is the anchor.
    /// Uses the live GPS accuracy radius instead when GPS is healthy.
    static let baseSigmaNoVIOM: Double = 2.0

    /// Streamed sigma_m (m) while there is no position evidence (no real, unforced GPS or VIO
    /// data): DESIGN placeholder, not a measurement. Equal to `gpsBadAccM`, the accuracy that
    /// already scores zero; with the DEMO gate's 2.45 radial factor it is about 24.5 m err95,
    /// far outside the 5.0 m tolerance, so no consumer can read it as a usable fix even
    /// without the quarantine list. Never 0, which would read as certainty.
    static let noEvidenceSigmaM: Double = gpsBadAccM

    /// Sigma below this recommends GO.
    static let goBelowSigmaM: Double = 0.15
    /// Sigma below this recommends SLOW; at or above, STOP.
    static let slowBelowSigmaM: Double = 0.50

    // MARK: Published state (for the UI)

    @Published private(set) var gps = SourceStatus()
    @Published private(set) var vio = SourceStatus()
    @Published private(set) var lidar = SourceStatus()
    @Published private(set) var sigmaM: Double = HealthMonitor.noEvidenceSigmaM
    @Published private(set) var recommendation: String = "stop"
    /// Why VIO and LiDAR have no fresh frame, for the Run page. Nil while frames arrive, and nil
    /// before the first frame of a run (those sources read NO DATA instead).
    enum ARFeedProblem { case interrupted, stalled }
    @Published private(set) var arFeedProblem: ARFeedProblem?
    /// Sources forced dead by the rehearsal toggles. The UI always
    /// labels these SIMULATED. Physical kills need no toggle: they show
    /// up as real degradation in the scores above. Changing the set
    /// re-scores immediately so a toggle takes effect at once instead
    /// of waiting for the next measurement.
    @Published var simulatedDead: Set<SourceKind> = [] {
        didSet {
            rescoreAll()
            if simulatedDead != oldValue { onSimulatedDeadChange?(simulatedDead) }
        }
    }
    /// Called after the forced set changes, so the run log can record it (DemoController).
    var onSimulatedDeadChange: ((Set<SourceKind>) -> Void)?

    var quarantined: [SourceKind] {
        SourceKind.allCases.filter { status(for: $0).state == .quarantined }
    }

    // MARK: Inputs (call on every new measurement)

    /// Distance in meters since the last anchor. Maintained by
    /// ARSessionManager: reset to zero on a good GPS fix or a
    /// checkpoint crossing, incremented by trajectory steps otherwise.
    var distanceSinceAnchorM: Double = 0

    /// Last GPS fix time (t_mono) and accuracy, for staleness scoring.
    private var lastGPSMono: Double?
    private var lastGPSAccM: Double?
    /// Time (t_mono) of the last frame sample that fed VIO and LiDAR, for staleness scoring. This
    /// is the last frame, not the last change: both are fed on every emitted sample.
    private var lastVIOMono: Double?
    private var lastLiDARMono: Double?

    /// Sources that have delivered at least one real measurement this
    /// run. A source that never reported is not evidence, so it cannot
    /// supply the base sigma (its default status is ok with score 1.0).
    private var reported: Set<SourceKind> = []

    /// True once GPS or VIO has delivered a real measurement this run and is not forced dead by
    /// a rehearsal toggle. Without it there is no position estimate: the UI shows "--" and the
    /// sigma is a placeholder, never a number to show (a forced fault cannot create evidence).
    var hasPositionEvidence: Bool {
        [SourceKind.gps, .vio].contains { reported.contains($0) && !simulatedDead.contains($0) }
    }

    func status(for kind: SourceKind) -> SourceStatus {
        switch kind {
        case .gps: return gps
        case .vio: return vio
        case .lidar: return lidar
        }
    }

    /// GPS update. hAccM is CoreLocation horizontalAccuracy in meters.
    /// Negative accuracy means an invalid fix and scores zero.
    func updateGPS(hAccM: Double, tMono: Double) {
        reported.insert(.gps)
        // A stale gap can end between two ticks: score it before this fix replaces the fix time,
        // so two good fixes further apart than the limit are not one run of good evidence.
        expireGPSIfStale(tMono: tMono)
        lastGPSMono = tMono
        lastGPSAccM = hAccM
        let score: Double
        let detail: String
        if hAccM < 0 {
            score = 0
            detail = "invalid fix"
        } else if hAccM <= Self.gpsGoodAccM {
            score = 1.0
            detail = String(format: "h_acc %.1f m", hAccM)
        } else if hAccM >= Self.gpsBadAccM {
            score = 0
            detail = String(format: "h_acc %.1f m", hAccM)
        } else {
            // Linear interpolation between the good and bad anchors.
            score = 1.0 - (hAccM - Self.gpsGoodAccM) / (Self.gpsBadAccM - Self.gpsGoodAccM)
            detail = String(format: "h_acc %.1f m", hAccM)
        }
        applyScore(.gps, score: score, detail: detail, tMono: tMono)
        refreshUncertainty(tMono: tMono)
    }

    /// VIO update from the ARKit camera tracking state.
    /// - trackingState: "normal", "limited", or "not_available".
    /// - reason: the ARKit limited reason string, or nil.
    func updateVIO(trackingState: String, reason: String?, tMono: Double) {
        reported.insert(.vio)
        // A gap can end between two ticks: score it before this sample replaces the frame time.
        expireIfStale(.vio, last: lastVIOMono, limit: Self.vioStaleSeconds, tMono: tMono)
        lastVIOMono = tMono
        if arFeedProblem != nil { arFeedProblem = nil }
        let score: Double
        let detail: String
        switch trackingState {
        case "normal":
            score = 1.0
            detail = "tracking normal"
        case "limited":
            // insufficient_features is the worst limited reason for a
            // texture-poor row; relocalizing usually recovers fast.
            if reason == "insufficient_features" {
                score = 0.2
            } else if reason == "relocalizing" {
                score = 0.35
            } else {
                score = 0.4
            }
            detail = "limited: \(reason ?? "unknown")"
        default:
            score = 0
            detail = "tracking unavailable"
        }
        applyScore(.vio, score: score, detail: detail, tMono: tMono)
        refreshUncertainty(tMono: tMono)
    }

    /// LiDAR update from the per-frame depth health fraction.
    /// The score is the fraction itself: a blank wall or sun glare
    /// collapses it, and the collapse is the signal.
    func updateLiDAR(fractionMedHigh: Double, valid: Bool, tMono: Double) {
        reported.insert(.lidar)
        expireIfStale(.lidar, last: lastLiDARMono, limit: Self.lidarStaleSeconds, tMono: tMono)
        lastLiDARMono = tMono
        if arFeedProblem != nil { arFeedProblem = nil }
        let score = valid ? fractionMedHigh : 0
        let detail = valid
            ? String(format: "depth conf %.0f%% med/high", fractionMedHigh * 100)
            : "no depth map"
        applyScore(.lidar, score: score, detail: detail, tMono: tMono)
        refreshUncertainty(tMono: tMono)
    }

    /// Called on a timer (1 Hz) so GPS staleness is scored even when no
    /// new fix arrives. A GPS that goes silent under the cloth canopy
    /// must degrade without waiting for a bad fix to arrive.
    /// VIO and LiDAR expire the same way when ARKit stops delivering frames: a stalled capture
    /// sends no bad frame, so nothing else would ever lower their score.
    func tick(tMono: Double) {
        expireGPSIfStale(tMono: tMono)
        expireIfStale(.vio, last: lastVIOMono, limit: Self.vioStaleSeconds, tMono: tMono)
        expireIfStale(.lidar, last: lastLiDARMono, limit: Self.lidarStaleSeconds, tMono: tMono)
        refreshUncertainty(tMono: tMono)
    }

    /// The AR session was interrupted or failed, so ARKit delivers no frames: VIO and LiDAR are
    /// quarantined at once, without the 1.0 s bad wait, and come back only through the normal
    /// 2.0 s of good evidence once frames resume. A source that has not reported this run keeps
    /// "no data yet". GPS is not touched.
    func arSessionInterrupted(tMono: Double) {
        for kind in [SourceKind.vio, .lidar] where reported.contains(kind) {
            var s = status(for: kind)
            s.state = .quarantined
            setStatus(kind, s)
            invalidate(kind, detail: Self.arInterruptedDetail, tMono: tMono)
            arFeedProblem = .interrupted
        }
        // No frame time is left to go stale, so the tick does not relabel the interruption.
        lastVIOMono = nil
        lastLiDARMono = nil
        refreshUncertainty(tMono: tMono)
    }

    /// Reset all state for a new run. Rehearsal faults are kept (they belong to the operator, not
    /// the run) and re-applied at once, so a fault set before capture holds from the first sample.
    func reset() {
        gps = SourceStatus()
        vio = SourceStatus()
        lidar = SourceStatus()
        sigmaM = Self.noEvidenceSigmaM
        recommendation = "stop"
        distanceSinceAnchorM = 0
        lastGPSMono = nil
        lastGPSAccM = nil
        lastVIOMono = nil
        lastLiDARMono = nil
        arFeedProblem = nil
        reported = []
        let now = ProcessInfo.processInfo.systemUptime
        for kind in SourceKind.allCases where simulatedDead.contains(kind) {
            applyScore(kind, score: 0, detail: "", tMono: now)
        }
    }

    // MARK: Snapshot for the stream

    func snapshot(t: Double, tMono: Double, seq: Int, runID: String) -> HealthRecord {
        HealthRecord(
            t: t, tMono: tMono, seq: seq, type: MessageType.health, runID: runID,
            gps: gps.asRecord, vio: vio.asRecord, lidar: lidar.asRecord,
            quarantined: quarantined.map { $0.rawValue },
            simulatedDead: simulatedDead.map { $0.rawValue }.sorted(),
            sigmaM: sigmaM, recommendation: recommendation
        )
    }

    // MARK: - Private

    /// Re-apply the current stored scores, used when the simulated-dead
    /// set changes so toggles take effect immediately. A source that
    /// was simulated dead and is now live re-enters through the normal
    /// hysteresis: it stays quarantined until 2.0 s of good evidence. A source that has not
    /// reported this run goes back to its fresh status, exactly as if it had never been forced.
    private func rescoreAll() {
        let now = ProcessInfo.processInfo.systemUptime
        for kind in SourceKind.allCases {
            if !simulatedDead.contains(kind) && !reported.contains(kind) {
                setStatus(kind, SourceStatus())
                continue
            }
            let s = status(for: kind)
            applyScore(kind, score: s.lastRealScore, detail: s.lastRealDetail, tMono: now)
        }
        refreshUncertainty(tMono: now)
    }

    /// No GPS fix for longer than the stale limit: GPS scores zero, with the bad time counted
    /// from this call as before. Called from the tick and from the next fix.
    private func expireGPSIfStale(tMono: Double) {
        if let last = lastGPSMono, tMono - last > Self.gpsStaleSeconds {
            applyScore(.gps, score: 0, detail: "no fix for \(Int(tMono - last)) s", tMono: tMono)
        }
    }

    /// No frame sample for longer than `limit`: the source scores zero. Its bad time counts from
    /// the last frame, where the evidence stopped, not from the tick that noticed. With the 1.0 s
    /// limits the first stale tick therefore quarantines; counting from the tick would stream one
    /// record with VIO only degraded and a sigma the laptop gate could still pass.
    /// Called from the tick and, because a gap can start and end between two ticks, from the
    /// update before it stores the new frame time. The stale score also ends any good run, so the
    /// 2.0 s of good evidence starts again at the frame after the gap.
    private func expireIfStale(_ kind: SourceKind, last: Double?, limit: Double, tMono: Double) {
        guard let last, tMono - last > limit else { return }
        var s = status(for: kind)
        s.badSince = min(s.badSince ?? last, last)
        setStatus(kind, s)
        invalidate(kind, detail: "no frame for \(Int(tMono - last)) s", tMono: tMono)
        arFeedProblem = .stalled
    }

    /// Score zero for a source whose feed stopped. The stored real score is zeroed too, so lifting
    /// a rehearsal fault cannot bring back the score from before the feed stopped.
    private func invalidate(_ kind: SourceKind, detail: String, tMono: Double) {
        var s = status(for: kind)
        s.lastRealScore = 0
        s.lastRealDetail = detail
        setStatus(kind, s)
        applyScore(kind, score: 0, detail: detail, tMono: tMono)
    }

    private func setStatus(_ kind: SourceKind, _ status: SourceStatus) {
        switch kind {
        case .gps: gps = status
        case .vio: vio = status
        case .lidar: lidar = status
        }
    }

    /// Apply a new score with the quarantine/reintegration hysteresis.
    /// A simulated-dead source is pinned to score 0 and quarantined;
    /// the SIMULATED label on the UI is what keeps this honest.
    private func applyScore(_ kind: SourceKind, score: Double, detail: String, tMono: Double) {
        var s = status(for: kind)
        if simulatedDead.contains(kind) {
            // Keep the last real score stored so toggle-off re-scores
            // from real data; the reported score is forced to zero.
            s.score = 0
            s.detail = "SIMULATED dead (rehearsal toggle)"
            s.state = .quarantined
            s.badSince = s.badSince ?? tMono
            s.goodSince = nil
            setStatus(kind, s)
            return
        }
        s.lastRealScore = score
        s.lastRealDetail = detail
        s.score = score
        s.detail = detail
        if score < Self.badThreshold {
            // Bad band: start or continue the bad timer.
            if s.badSince == nil { s.badSince = tMono }
            s.goodSince = nil
            if let badSince = s.badSince, tMono - badSince >= Self.quarantineAfterBadSeconds {
                s.state = .quarantined
            } else if s.state != .quarantined {
                s.state = .degraded
            }
        } else if score >= Self.goodThreshold {
            // Good band: start or continue the good timer.
            if s.goodSince == nil { s.goodSince = tMono }
            s.badSince = nil
            if s.state == .quarantined {
                // Reintegration needs sustained good evidence.
                if let goodSince = s.goodSince,
                   tMono - goodSince >= Self.reintegrateAfterGoodSeconds {
                    s.state = .ok
                }
            } else {
                s.state = .ok
            }
        } else {
            // Middle band: degraded, and neither timer runs.
            s.badSince = nil
            s.goodSince = nil
            if s.state != .quarantined {
                s.state = .degraded
            }
        }
        setStatus(kind, s)
    }

    /// Recompute the uncertainty readout and the go/slow/stop call.
    /// COMPUTED heuristic, not a proved bound. Base sigma comes from
    /// the best live source; the drift term grows with distance since
    /// the last anchor and is reset by a good GPS fix or checkpoint.
    /// With no real, unforced measurement from VIO or GPS the sigma is the no-evidence
    /// placeholder and the call is stop.
    private func refreshUncertainty(tMono: Double) {
        guard hasPositionEvidence else {
            sigmaM = Self.noEvidenceSigmaM
            recommendation = "stop"
            return
        }
        let drift = min(Self.driftPerMeter * distanceSinceAnchorM, Self.maxDriftM)
        let vioReported = reported.contains(.vio)
        let base: Double
        if vioReported, vio.state == .ok {
            base = Self.baseSigmaVIOOkM
        } else if vioReported, vio.state == .degraded {
            base = Self.baseSigmaVIODegradedM
        } else if gps.state == .ok, let acc = lastGPSAccM, acc >= 0 {
            base = max(acc, 0.5)
        } else {
            base = Self.baseSigmaNoVIOM
        }
        sigmaM = base + drift
        if sigmaM < Self.goBelowSigmaM {
            recommendation = "go"
        } else if sigmaM < Self.slowBelowSigmaM {
            recommendation = "slow"
        } else {
            recommendation = "stop"
        }
    }
}
