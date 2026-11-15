import Foundation

// Guidance self-check for HealthMonitor on SYNTHETIC inputs. Build and run:
//   xcrun swiftc apps/ios/PocketNav/HealthMonitor.swift apps/ios/PocketNav/Models.swift \
//     apps/ios/health-checks/main.swift -o /private/tmp/openrover-health-check
//   /private/tmp/openrover-health-check
// With HEALTH_RECORDS_OUT=<file> it also writes the records the phone would stream for the
// controller gate check in gate_check.py (see its header).

func require(_ value: @autoclosure () -> Bool, _ message: String) {
    precondition(value(), message)
}

// A run with no measurement at all has no evidence, so it must not say go.
let silent = HealthMonitor()
silent.tick(tMono: 1.0)
require(silent.recommendation == "stop", "No measurement yet must recommend stop")
require(silent.sigmaM >= HealthMonitor.slowBelowSigmaM, "No measurement yet must not report a tight sigma")

// GPS alone, VIO silent: a VIO that never reported must not supply the base sigma.
// A source that starts reporting earns ok through the 2.0 s good-evidence wait.
let gpsOnly = HealthMonitor()
gpsOnly.updateGPS(hAccM: 3.0, tMono: 1.0)
gpsOnly.updateGPS(hAccM: 3.0, tMono: 1.0 + HealthMonitor.reintegrateAfterGoodSeconds)
require(gpsOnly.recommendation == "stop", "Silent VIO must not turn a 3 m GPS fix into go")
require(abs(gpsOnly.sigmaM - 3.0) < 1e-9, "GPS accuracy is the base sigma when VIO is silent")

// LiDAR alone does not position the cart.
let lidarOnly = HealthMonitor()
lidarOnly.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: 1.0)
require(lidarOnly.recommendation == "stop", "Depth confidence alone must not recommend go")

// Existing behaviour kept: VIO tracking normally gives the healthy base sigma and go.
let tracked = HealthMonitor()
tracked.updateVIO(trackingState: "normal", reason: nil, tMono: 1.0)
require(tracked.vio.state == .quarantined && tracked.recommendation == "stop",
        "First VIO sample waits for sustained evidence")
// Samples every 0.1 s, as the app feeds them: two samples 2.0 s apart are a stale gap, not evidence.
for i in 1...20 { tracked.updateVIO(trackingState: "normal", reason: nil, tMono: 1.0 + Double(i) * 0.1) }
require(tracked.recommendation == "go", "Normal VIO tracking for 2.0 s recommends go")
require(abs(tracked.sigmaM - HealthMonitor.baseSigmaVIOOkM) < 1e-9, "Healthy VIO base sigma")

// Rehearsal toggles re-score every source; that must not count as a measurement.
let toggled = HealthMonitor()
toggled.simulatedDead = [.gps]
toggled.simulatedDead = []
toggled.tick(tMono: 1.0)
require(toggled.recommendation == "stop", "Toggling a SIMULATED fault is not a measurement")

// A new run starts with no evidence again.
tracked.reset()
tracked.tick(tMono: 2.0)
require(tracked.recommendation == "stop", "Reset clears the evidence")

// MARK: Rehearsal faults (SIMULATED) must never create evidence or a number.
// Clock: the monitor re-scores toggles on ProcessInfo.systemUptime, the app's t_mono clock,
// so these checks use offsets from it.
let t0 = ProcessInfo.processInfo.systemUptime

func recordJSON(_ m: HealthMonitor) -> String {
    let r = m.snapshot(t: 0, tMono: 0, seq: 0, runID: "check")
    let encoder = JSONEncoder()
    encoder.outputFormatting = .sortedKeys
    let data = try! encoder.encode(SourcesOnly(gps: r.gps, vio: r.vio, lidar: r.lidar,
                                                     quarantined: r.quarantined, simulatedDead: r.simulatedDead,
                                                     sigmaM: r.sigmaM, recommendation: r.recommendation))
    return String(decoding: data, as: UTF8.self)
}
struct SourcesOnly: Encodable {
    let gps: SourceHealth, vio: SourceHealth, lidar: SourceHealth
    let quarantined: [String], simulatedDead: [String]
    let sigmaM: Double, recommendation: String
}
let fresh: String = { let m = HealthMonitor(); m.reset(); m.tick(tMono: t0); return recordJSON(m) }()

// 1. Forced fault with no real data: no position evidence, so no number, and still stop.
let forcedOnly = HealthMonitor()
forcedOnly.reset()
forcedOnly.simulatedDead = [.gps]
forcedOnly.tick(tMono: t0 + 1)
require(!forcedOnly.hasPositionEvidence, "A forced fault is not position evidence")
require(forcedOnly.recommendation == "stop", "Forced fault with no data recommends stop")
require(forcedOnly.gps.state == .quarantined, "Forced GPS reads quarantined (UNUSED)")
forcedOnly.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t0 + 1.5)
require(!forcedOnly.hasPositionEvidence, "LiDAR data does not position the cart")

// A forced source's own real data is not evidence either; another real source is.
let forcedWithData = HealthMonitor()
forcedWithData.simulatedDead = [.gps, .vio]
forcedWithData.updateGPS(hAccM: 1.0, tMono: t0 + 1)
forcedWithData.updateVIO(trackingState: "normal", reason: nil, tMono: t0 + 1)
require(!forcedWithData.hasPositionEvidence, "Data from forced-dead sources is not evidence")
forcedWithData.simulatedDead = [.gps]
require(forcedWithData.hasPositionEvidence, "Real VIO with only GPS forced is evidence")

// 2. A fault set before capture survives reset and applies from the first sample.
let preset = HealthMonitor()
preset.simulatedDead = [.gps]
preset.reset()
require(preset.gps.state == .quarantined && preset.gps.detail.contains("SIMULATED"),
        "Fault set before capture is applied at reset, before any sample")
require(preset.snapshot(t: 0, tMono: 0, seq: 0, runID: "c").simulatedDead == ["gps"], "Record names the forced fault")
require(preset.quarantined.contains(.gps), "Forced GPS is in the quarantined list (unreported sources are too)")
preset.updateGPS(hAccM: 1.0, tMono: t0 + 1)
require(preset.gps.state == .quarantined && preset.gps.score == 0, "First real sample stays pinned")

// A fault left on across stop and a new start carries into the new run.
preset.reset()
require(preset.gps.state == .quarantined && preset.simulatedDead == [.gps], "Fault carries across stop and start")

// Two faults together, both before capture.
let both = HealthMonitor()
both.simulatedDead = [.gps, .vio]
both.reset()
require(both.gps.detail.contains("SIMULATED") && both.vio.detail.contains("SIMULATED"), "Two faults set before capture are both applied")
both.tick(tMono: t0 + 1)
require(!both.hasPositionEvidence && both.recommendation == "stop", "Two faults: no evidence, stop")

// Fault on then off before capture: exactly the unforced start.
let onOff = HealthMonitor()
onOff.simulatedDead = [.lidar]
onOff.simulatedDead = []
onOff.reset()
onOff.tick(tMono: t0)
require(recordJSON(onOff) == fresh, "On then off before capture is exactly unforced: \(recordJSON(onOff)) vs \(fresh)")

// Fault on then off during capture, source never reported: exactly unforced again.
let during = HealthMonitor()
during.reset()
during.simulatedDead = [.gps, .lidar]
during.simulatedDead = []
during.tick(tMono: t0)
require(recordJSON(during) == fresh, "Every fault off returns to the unforced record: \(recordJSON(during))")

// Fault during capture on a source with real data: off re-enters through the hysteresis
// (2.0 s of good evidence), then matches a never-forced monitor.
let live = HealthMonitor(), control = HealthMonitor()
for m in [live, control] { m.reset(); m.updateGPS(hAccM: 1.0, tMono: t0) }
live.simulatedDead = [.gps]
require(live.gps.state == .quarantined, "Fault during capture quarantines at once")
live.simulatedDead = []
require(live.gps.state == .quarantined, "Real source re-enters only after sustained good evidence")
let later = ProcessInfo.processInfo.systemUptime + HealthMonitor.reintegrateAfterGoodSeconds
for m in [live, control] { m.updateGPS(hAccM: 1.0, tMono: later) }
require(live.gps.state == .ok, "After 2.0 s of good fixes the source is back")
require(live.recommendation == control.recommendation && live.sigmaM == control.sigmaM,
        "After reintegration the guidance matches the never-forced run")

// MARK: The stream before evidence (the contract with the laptop controller).
// An unreported source is never streamed as ok, and sigma_m is never 0 or a passing value.
let preData = HealthMonitor()
preData.reset()
let preRecord = preData.snapshot(t: 0, tMono: 0, seq: 0, runID: "check")
for (name, src) in [("gps", preRecord.gps), ("vio", preRecord.vio), ("lidar", preRecord.lidar)] {
    require(src.state == "quarantined" && src.score == 0 && src.detail == "no data yet",
            "Unreported \(name) streams as quarantined, score 0, no data yet")
}
require(preRecord.quarantined == ["gps", "vio", "lidar"], "Unreported sources are in the quarantined list")
require(preRecord.sigmaM == HealthMonitor.noEvidenceSigmaM && preRecord.sigmaM > 0, "No-evidence sigma after reset")
require(HealthMonitor.noEvidenceSigmaM == HealthMonitor.gpsBadAccM, "Placeholder is the zero-score GPS accuracy")
require(2.447746830680816 * HealthMonitor.noEvidenceSigmaM > 5.0, "Placeholder alone fails the 5.0 m DEMO tolerance")
require(HealthMonitor().sigmaM == HealthMonitor.noEvidenceSigmaM, "A new monitor starts at the placeholder")
preData.tick(tMono: t0)
require(preData.sigmaM == HealthMonitor.noEvidenceSigmaM && preData.recommendation == "stop", "Tick keeps the placeholder")
// Forced faults with no data, and LiDAR alone, also carry the placeholder.
require(forcedOnly.sigmaM == HealthMonitor.noEvidenceSigmaM, "Forced fault with no data carries the placeholder")
require(lidarOnly.sigmaM == HealthMonitor.noEvidenceSigmaM, "LiDAR alone carries the placeholder")

// The UI still tells NO DATA (unreported) from UNUSED (reported and quarantined) by detail.
let badGPS = HealthMonitor()
badGPS.updateGPS(hAccM: 30, tMono: t0)
require(badGPS.gps.state == .quarantined && badGPS.gps.detail != "no data yet", "Reported bad GPS is UNUSED, not NO DATA")
require(preData.vio.detail == "no data yet", "Unreported VIO keeps no data yet")

// MARK: The ARKit feed stops (stall, interruption or failure): VIO and LiDAR must expire.
// The app feeds VIO and LiDAR once per emitted frame sample, every 0.1 s (DESIGN,
// ARSessionManager.samplePeriodS), and ticks once a second. All times below are SYNTHETIC.
let framePeriod = 0.1
/// One emitted frame sample, fed the way DemoController.handleFrameSample feeds it.
func frame(_ m: HealthMonitor, at t: Double) {
    m.updateVIO(trackingState: "normal", reason: nil, tMono: t)
    m.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
}
/// 3.0 s of frames from `start`, ticking once a second; returns the last frame time.
func warmUp(_ m: HealthMonitor, from start: Double) -> Double {
    for i in 0...30 {
        frame(m, at: start + Double(i) * framePeriod)
        if i % 10 == 0 { m.tick(tMono: start + Double(i) * framePeriod) }
    }
    require(m.vio.state == .ok && m.lidar.state == .ok && m.recommendation == "go",
            "3.0 s of normal frames is healthy and go")
    return start + 3.0
}
/// The streamed record lists VIO and LiDAR as quarantined (and, unless frames resumed, at score 0).
func arQuarantined(_ m: HealthMonitor, scoreZero: Bool = true) -> Bool {
    let r = m.snapshot(t: 0, tMono: 0, seq: 0, runID: "check")
    return r.quarantined.contains("vio") && r.quarantined.contains("lidar")
        && r.vio.state == "quarantined" && r.lidar.state == "quarantined"
        && (!scoreZero || (r.vio.score == 0 && r.lidar.score == 0))
}
/// Frames resume at `start`: nothing comes back before 2.0 s of good evidence. With `tickPhase`
/// the 1 Hz tick also runs, first at `start + tickPhase`, so it falls between frames.
func resumeAndCheck(_ m: HealthMonitor, from start: Double, _ what: String, tickPhase: Double? = nil) {
    for i in 0..<20 {
        if let tickPhase, i > 0, i % 10 == Int((tickPhase / framePeriod).rounded()) % 10 {
            m.tick(tMono: start + Double(i / 10) + tickPhase)
        }
        frame(m, at: start + Double(i) * framePeriod)
        require(arQuarantined(m, scoreZero: false) && m.recommendation == "stop",
                "\(what): still quarantined and stop \(Double(i) * framePeriod) s after frames resume")
    }
    require(m.arFeedProblem == nil, "\(what): no capture problem once frames arrive again")
    frame(m, at: start + HealthMonitor.reintegrateAfterGoodSeconds)
    require(m.vio.state == .ok && m.lidar.state == .ok && m.recommendation == "go",
            "\(what): back to ok and go after 2.0 s of good frames")
}

// (a) Frames stop while the tick keeps running (a stalled capture).
let stalled = HealthMonitor()
let stallLast = warmUp(stalled, from: 1000.0)
require(stalled.arFeedProblem == nil, "No capture problem while frames arrive")
stalled.tick(tMono: stallLast + HealthMonitor.vioStaleSeconds)
require(stalled.vio.state == .ok && stalled.lidar.state == .ok && stalled.recommendation == "go",
        "A gap of exactly the stale limit is not stale yet")
stalled.tick(tMono: stallLast + HealthMonitor.vioStaleSeconds + 0.01)
require(stalled.vio.state != .ok, "VIO leaves ok when no frame arrived for longer than the stale limit")
require(stalled.lidar.state != .ok, "LiDAR leaves ok when no frame arrived for longer than the stale limit")
require(stalled.recommendation != "go", "A stalled capture must not recommend go")
require(stalled.arFeedProblem == .stalled, "A stalled capture is named for the Run page")
// The 1.0 s bad time counts from the last frame, so this first stale record already lists both
// (waiting a further second would stream one record with a healthy looking sigma).
require(arQuarantined(stalled) && stalled.recommendation == "stop",
        "The first stale record lists VIO and LiDAR as quarantined and says stop")
require(stalled.vio.detail == "no frame for 1 s" && stalled.lidar.detail == "no frame for 1 s",
        "Stale detail says how long: \(stalled.vio.detail) / \(stalled.lidar.detail)")
stalled.tick(tMono: stallLast + HealthMonitor.vioStaleSeconds + HealthMonitor.quarantineAfterBadSeconds)
require(arQuarantined(stalled) && stalled.recommendation == "stop",
        "Stale limit plus the 1.0 s bad time: quarantined in the record, stop")
for s in stride(from: 3.0, through: 60.0, by: 1.0) {
    stalled.tick(tMono: stallLast + s)
    require(arQuarantined(stalled) && stalled.recommendation == "stop", "Still quarantined \(s) s into the stall")
}
// (c) Frames resume after a stall.
resumeAndCheck(stalled, from: 1100.0, "After a stall")

// (b) An interruption or session failure invalidates both at once, with no bad-time wait.
let interrupted = HealthMonitor()
interrupted.updateGPS(hAccM: 1.0, tMono: 2000.0)
interrupted.updateGPS(hAccM: 1.0, tMono: 2002.0)
let interruptLast = warmUp(interrupted, from: 2000.0)
let gpsBefore = interrupted.gps
interrupted.arSessionInterrupted(tMono: interruptLast + 0.05)
require(arQuarantined(interrupted), "Interruption quarantines VIO and LiDAR at once")
require(interrupted.recommendation == "stop", "Interruption recommends stop at once")
require(interrupted.vio.detail == HealthMonitor.arInterruptedDetail
        && interrupted.lidar.detail == HealthMonitor.arInterruptedDetail, "Interruption is named in the detail")
require(interrupted.arFeedProblem == .interrupted, "An interrupted capture is named for the Run page")
require(interrupted.gps.state == .ok && interrupted.gps.score == gpsBefore.score
        && interrupted.gps.detail == gpsBefore.detail, "Interruption leaves GPS alone")
for s in [0.5, 1.5, 30.0] {
    interrupted.updateGPS(hAccM: 1.0, tMono: interruptLast + s)
    interrupted.tick(tMono: interruptLast + s)
    require(arQuarantined(interrupted) && interrupted.recommendation == "stop"
            && interrupted.vio.detail == HealthMonitor.arInterruptedDetail
            && interrupted.arFeedProblem == .interrupted, "Interruption holds \(s) s later")
}
// (c) Frames resume after the interruption ends.
resumeAndCheck(interrupted, from: 2100.0, "After an interruption")

// An interruption before the first frame (the simulator: the session fails at start) changes
// nothing: the sources keep "no data yet", which the UI shows as NO DATA.
let early = HealthMonitor()
early.reset()
early.arSessionInterrupted(tMono: t0)
early.tick(tMono: t0)
require(recordJSON(early) == fresh, "Interruption before any frame keeps the unreported record: \(recordJSON(early))")
require(early.arFeedProblem == nil, "No capture problem is named before the first frame")

// A rehearsal fault lifted during an interruption must not bring back the old good score.
let forcedDuring = HealthMonitor()
_ = warmUp(forcedDuring, from: t0 - 10)
forcedDuring.simulatedDead = [.vio]
forcedDuring.arSessionInterrupted(tMono: ProcessInfo.processInfo.systemUptime)
forcedDuring.simulatedDead = []
require(forcedDuring.vio.state == .quarantined && forcedDuring.vio.score == 0
        && forcedDuring.vio.detail == HealthMonitor.arInterruptedDetail && forcedDuring.recommendation == "stop",
        "Lifting a SIMULATED fault keeps the interruption: \(forcedDuring.vio.detail) \(forcedDuring.vio.score)")

// (d) A healthy capture never trips the timer. Frames every 0.1 s for 60 s with a tick every
// 0.01 s (every tick phase the 1 Hz timer can have), and one late frame just under the limit.
let healthy = HealthMonitor()
let lateGapSteps = Int((HealthMonitor.vioStaleSeconds / 0.01).rounded()) - 1   // 0.99 s at the 1.0 s limit
var nextFrameStep = 0
for step in 0...6000 {
    let t = 3000.0 + Double(step) * 0.01
    if step == nextFrameStep {
        frame(healthy, at: t)
        nextFrameStep += step == 3000 ? lateGapSteps : 10
    }
    healthy.tick(tMono: t)
    if step >= 200 {
        require(healthy.vio.state == .ok && healthy.lidar.state == .ok && healthy.recommendation == "go"
                && healthy.arFeedProblem == nil,
                "Healthy capture stays ok and go at \(Double(step) * 0.01) s: \(healthy.vio.detail)")
    }
}
require(HealthMonitor.vioStaleSeconds == 1.0 && HealthMonitor.lidarStaleSeconds == 1.0, "Stale limits are 1.0 s (DESIGN)")
require(HealthMonitor.vioStaleSeconds >= 5 * framePeriod, "Stale limit leaves at least five frame periods of margin")

// (e) GPS staleness is unchanged: 5.0 s without a fix scores zero, quarantine 1.0 s after that tick.
let gpsStale = HealthMonitor()
gpsStale.updateGPS(hAccM: 1.0, tMono: 4000.0)
gpsStale.updateGPS(hAccM: 1.0, tMono: 4002.0)
require(gpsStale.gps.state == .ok, "GPS ok after 2.0 s of good fixes")
gpsStale.tick(tMono: 4002.0 + HealthMonitor.gpsStaleSeconds)
require(gpsStale.gps.state == .ok && gpsStale.gps.score == 1.0, "GPS not stale at exactly 5.0 s")
gpsStale.tick(tMono: 4007.01)
require(gpsStale.gps.state == .degraded && gpsStale.gps.score == 0 && gpsStale.gps.detail == "no fix for 5 s",
        "GPS degraded after 5.0 s without a fix: \(gpsStale.gps.state) \(gpsStale.gps.detail)")
gpsStale.tick(tMono: 4008.0)
require(gpsStale.gps.state == .degraded, "GPS not quarantined before 1.0 s of bad time")
gpsStale.tick(tMono: 4008.02)
require(gpsStale.gps.state == .quarantined, "GPS quarantined 1.0 s after it went stale")
require(HealthMonitor.gpsStaleSeconds == 5.0, "GPS stale limit unchanged")
// A stalled AR feed does not change GPS, and GPS alone never says go.
let gpsDuringStall = HealthMonitor()
gpsDuringStall.updateGPS(hAccM: 1.0, tMono: 5000.0)
let gpsStallLast = warmUp(gpsDuringStall, from: 5000.0)
gpsDuringStall.updateGPS(hAccM: 1.0, tMono: gpsStallLast)
gpsDuringStall.tick(tMono: gpsStallLast + 1.5)
require(gpsDuringStall.gps.state == .ok && gpsDuringStall.gps.detail == "h_acc 1.0 m", "AR stall leaves GPS ok")
require(arQuarantined(gpsDuringStall) && gpsDuringStall.recommendation == "stop", "GPS alone after an AR stall says stop")

// MARK: A gap that ends between two ticks (review finding on f1a9f70). The 1 Hz tick can miss a
// whole gap, so the update itself must see that the previous sample is older than the limit.
// A 1.5 s gap with ticks 0.9 s and 1.9 s after the last frame: no tick ever sees a stale gap.
let gapBetweenTicks = HealthMonitor()
let gapLast = warmUp(gapBetweenTicks, from: 7000.0)
gapBetweenTicks.tick(tMono: gapLast + 0.9)
require(gapBetweenTicks.vio.state == .ok && gapBetweenTicks.recommendation == "go", "0.9 s after the last frame is not stale")
frame(gapBetweenTicks, at: gapLast + 1.5)
require(arQuarantined(gapBetweenTicks, scoreZero: false) && gapBetweenTicks.recommendation == "stop",
        "A frame after a 1.5 s gap does not hide the gap: quarantined and stop")
resumeAndCheck(gapBetweenTicks, from: gapLast + 1.5, "After a 1.5 s gap between ticks", tickPhase: 0.4)

// Recovery after an interruption: one frame at 3.1 s, then nothing until 4.6 s, ticks at 4.0 s
// and 5.0 s. The frame at 3.1 s must not count toward the 2.0 s of good evidence.
let recoveryGap = HealthMonitor()
_ = warmUp(recoveryGap, from: 8000.0)
recoveryGap.arSessionInterrupted(tMono: 8003.0)
frame(recoveryGap, at: 8003.1)
recoveryGap.tick(tMono: 8004.0)
resumeAndCheck(recoveryGap, from: 8004.6, "After an interruption and a 1.5 s gap between ticks", tickPhase: 0.4)

// A gap just under the limit between ticks is still one continuous run of evidence.
let shortGap = HealthMonitor()
let shortGapLast = warmUp(shortGap, from: 8100.0)
frame(shortGap, at: shortGapLast + HealthMonitor.vioStaleSeconds - 0.01)
require(shortGap.vio.state == .ok && shortGap.lidar.state == .ok && shortGap.recommendation == "go",
        "A 0.99 s gap is under the limit and stays ok")

// The same for GPS: two good fixes further apart than the 5.0 s stale limit, with no tick in the
// stale window, are not 2.0 s of continuous good evidence.
let gpsGap = HealthMonitor()
gpsGap.updateGPS(hAccM: 30, tMono: 9000.0)
gpsGap.updateGPS(hAccM: 1.0, tMono: 9010.0)
for s in [0.9, 1.9, 2.9, 3.9, 4.9] { gpsGap.tick(tMono: 9010.0 + s) }
require(gpsGap.gps.state == .quarantined && gpsGap.gps.score == 1.0, "One good fix does not reintegrate GPS")
gpsGap.updateGPS(hAccM: 1.0, tMono: 9015.5)
require(gpsGap.gps.state == .quarantined, "Two good fixes 5.5 s apart do not reintegrate GPS")
gpsGap.tick(tMono: 9015.9)
gpsGap.updateGPS(hAccM: 1.0, tMono: 9016.5)
require(gpsGap.gps.state == .quarantined, "1.0 s of fixes after the gap is not enough")
gpsGap.updateGPS(hAccM: 1.0, tMono: 9017.5)
require(gpsGap.gps.state == .ok, "GPS is back after 2.0 s of fixes")
// Unchanged: an ok GPS is ok again on the first fix after such a gap, and fixes inside the limit
// still count as continuous.
let gpsOkGap = HealthMonitor()
gpsOkGap.updateGPS(hAccM: 1.0, tMono: 9100.0)
gpsOkGap.updateGPS(hAccM: 1.0, tMono: 9102.0)
for s in [0.9, 1.9, 2.9, 3.9, 4.9] { gpsOkGap.tick(tMono: 9102.0 + s) }
gpsOkGap.updateGPS(hAccM: 1.0, tMono: 9107.5)
require(gpsOkGap.gps.state == .ok && gpsOkGap.gps.score == 1.0 && gpsOkGap.gps.detail == "h_acc 1.0 m",
        "An ok GPS is ok on the first fix after a 5.5 s gap")
let gpsSlow = HealthMonitor()
gpsSlow.updateGPS(hAccM: 1.0, tMono: 9200.0)
gpsSlow.updateGPS(hAccM: 1.0, tMono: 9204.9)
require(gpsSlow.gps.state == .ok, "Fixes 4.9 s apart are inside the limit and reintegrate GPS")

// Optional: write the records the phone would send, for the controller gate check.
if let out = ProcessInfo.processInfo.environment["HEALTH_RECORDS_OUT"] {
    func record(_ m: HealthMonitor, _ label: String) -> String {
        let enc = JSONEncoder(); enc.outputFormatting = .sortedKeys
        let json = String(decoding: try! enc.encode(m.snapshot(t: 0, tMono: 0, seq: 0, runID: label)), as: UTF8.self)
        return json
    }
    // 2.1 s of samples every 0.1 s, as the app feeds them (sparser VIO or LiDAR samples go stale).
    let goodTimes = (0...21).map { t0 + Double($0) * 0.1 }
    let vioOnly = HealthMonitor(); vioOnly.reset()
    for t in goodTimes { vioOnly.updateVIO(trackingState: "normal", reason: nil, tMono: t) }
    let vioLidar = HealthMonitor(); vioLidar.reset()
    for t in goodTimes {
        vioLidar.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        vioLidar.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    let all = HealthMonitor(); all.reset()
    for t in goodTimes {
        all.updateGPS(hAccM: 1.5, tMono: t)
        all.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        all.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    let allFirstSample = HealthMonitor(); allFirstSample.reset()
    allFirstSample.updateGPS(hAccM: 1.5, tMono: t0)
    allFirstSample.updateVIO(trackingState: "normal", reason: nil, tMono: t0)
    allFirstSample.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t0)
    let forcedGPSAll = HealthMonitor(); forcedGPSAll.reset()
    for t in goodTimes {
        forcedGPSAll.updateGPS(hAccM: 1.5, tMono: t)
        forcedGPSAll.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        forcedGPSAll.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    forcedGPSAll.simulatedDead = [.gps]
    let forcedLidarAll = HealthMonitor(); forcedLidarAll.reset()
    for t in goodTimes {
        forcedLidarAll.updateGPS(hAccM: 1.5, tMono: t)
        forcedLidarAll.updateVIO(trackingState: "normal", reason: nil, tMono: t)
    }
    forcedLidarAll.simulatedDead = [.lidar]
    // The AR feed stops with GPS still healthy: stalled, interrupted, and frames back for 1.9 s.
    func allHealthy(from start: Double) -> HealthMonitor {
        let m = HealthMonitor(); m.reset()
        for i in 0...20 { let t = start + Double(i) * framePeriod; m.updateGPS(hAccM: 1.5, tMono: t); frame(m, at: t) }
        return m
    }
    let arStalled = allHealthy(from: 6000.0)
    arStalled.updateGPS(hAccM: 1.5, tMono: 6003.0)
    arStalled.tick(tMono: 6003.5)
    let arInterrupted = allHealthy(from: 6000.0)
    arInterrupted.arSessionInterrupted(tMono: 6002.05)
    let arResuming = allHealthy(from: 6000.0)
    arResuming.arSessionInterrupted(tMono: 6002.05)
    for i in 0..<20 { frame(arResuming, at: 6003.0 + Double(i) * framePeriod) }
    arResuming.updateGPS(hAccM: 1.5, tMono: 6004.9)
    // Gaps that end between two ticks: a 1.5 s frame gap, the same during recovery from an
    // interruption (0.6 s of frames after the gap), and GPS fixes 5.5 s apart.
    let arGap = allHealthy(from: 6000.0)
    arGap.tick(tMono: 6002.9)
    arGap.updateGPS(hAccM: 1.5, tMono: 6003.0)
    for i in 0...6 { frame(arGap, at: 6003.5 + Double(i) * framePeriod) }
    arGap.tick(tMono: 6003.9)
    let arRecoveryGap = allHealthy(from: 6000.0)
    arRecoveryGap.arSessionInterrupted(tMono: 6003.0)
    frame(arRecoveryGap, at: 6003.1)
    arRecoveryGap.updateGPS(hAccM: 1.5, tMono: 6004.0); arRecoveryGap.tick(tMono: 6004.0)
    for i in 0...6 {
        if i == 4 { arRecoveryGap.updateGPS(hAccM: 1.5, tMono: 6005.0); arRecoveryGap.tick(tMono: 6005.0) }
        frame(arRecoveryGap, at: 6004.6 + Double(i) * framePeriod)
    }
    let gpsFixGap = HealthMonitor(); gpsFixGap.reset()
    for i in 0...160 {
        let t = 6000.0 + Double(i) * framePeriod
        if i == 0 { gpsFixGap.updateGPS(hAccM: 30, tMono: t) }
        if i == 100 || i == 155 { gpsFixGap.updateGPS(hAccM: 1.5, tMono: t) }
        frame(gpsFixGap, at: t)
        if i % 10 == 9 { gpsFixGap.tick(tMono: t) }
    }
    let lines = [
        record(preData, "pre_data"), record(forcedOnly, "forced_gps_no_data"),
        record(lidarOnly, "lidar_only"), record(vioOnly, "vio_only"), record(vioLidar, "vio_and_lidar"),
        record(allFirstSample, "all_first_sample"), record(forcedGPSAll, "forced_gps_all_reporting"),
        record(arStalled, "ar_stalled_gps_healthy"), record(arInterrupted, "ar_interrupted_gps_healthy"),
        record(arResuming, "ar_resumed_under_2_s"),
        record(arGap, "ar_gap_between_ticks"), record(arRecoveryGap, "ar_recovery_gap_between_ticks"),
        record(gpsFixGap, "gps_fixes_over_stale_limit"),
        record(forcedLidarAll, "control_forced_lidar_real_gps_vio"), record(all, "control_all_reporting"),
    ]
    try! (lines.joined(separator: "\n") + "\n").write(toFile: out, atomically: true, encoding: .utf8)
}

print("COMPUTED: health guidance self-check passed on SYNTHETIC inputs")
