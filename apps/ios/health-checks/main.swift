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
tracked.updateVIO(trackingState: "normal", reason: nil, tMono: 1.0 + HealthMonitor.reintegrateAfterGoodSeconds)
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

// Optional: write the records the phone would send, for the controller gate check.
if let out = ProcessInfo.processInfo.environment["HEALTH_RECORDS_OUT"] {
    func record(_ m: HealthMonitor, _ label: String) -> String {
        let enc = JSONEncoder(); enc.outputFormatting = .sortedKeys
        let json = String(decoding: try! enc.encode(m.snapshot(t: 0, tMono: 0, seq: 0, runID: label)), as: UTF8.self)
        return json
    }
    let later2 = t0 + HealthMonitor.reintegrateAfterGoodSeconds
    let vioOnly = HealthMonitor(); vioOnly.reset()
    for t in [t0, later2] { vioOnly.updateVIO(trackingState: "normal", reason: nil, tMono: t) }
    let vioLidar = HealthMonitor(); vioLidar.reset()
    for t in [t0, later2] {
        vioLidar.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        vioLidar.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    let all = HealthMonitor(); all.reset()
    for t in [t0, later2] {
        all.updateGPS(hAccM: 1.5, tMono: t)
        all.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        all.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    let allFirstSample = HealthMonitor(); allFirstSample.reset()
    allFirstSample.updateGPS(hAccM: 1.5, tMono: t0)
    allFirstSample.updateVIO(trackingState: "normal", reason: nil, tMono: t0)
    allFirstSample.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t0)
    let forcedGPSAll = HealthMonitor(); forcedGPSAll.reset()
    for t in [t0, later2] {
        forcedGPSAll.updateGPS(hAccM: 1.5, tMono: t)
        forcedGPSAll.updateVIO(trackingState: "normal", reason: nil, tMono: t)
        forcedGPSAll.updateLiDAR(fractionMedHigh: 0.9, valid: true, tMono: t)
    }
    forcedGPSAll.simulatedDead = [.gps]
    let forcedLidarAll = HealthMonitor(); forcedLidarAll.reset()
    for t in [t0, later2] {
        forcedLidarAll.updateGPS(hAccM: 1.5, tMono: t)
        forcedLidarAll.updateVIO(trackingState: "normal", reason: nil, tMono: t)
    }
    forcedLidarAll.simulatedDead = [.lidar]
    let lines = [
        record(preData, "pre_data"), record(forcedOnly, "forced_gps_no_data"),
        record(lidarOnly, "lidar_only"), record(vioOnly, "vio_only"), record(vioLidar, "vio_and_lidar"),
        record(allFirstSample, "all_first_sample"), record(forcedGPSAll, "forced_gps_all_reporting"),
        record(forcedLidarAll, "control_forced_lidar_real_gps_vio"), record(all, "control_all_reporting"),
    ]
    try! (lines.joined(separator: "\n") + "\n").write(toFile: out, atomically: true, encoding: .utf8)
}

print("COMPUTED: health guidance self-check passed on SYNTHETIC inputs")
