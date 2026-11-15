import Foundation

var checks = 0
func check(_ value: @autoclosure () -> Bool, _ message: String) {
    checks += 1
    guard value() else { fatalError(message) }
}
check(AudioBenchPolicy.supportsChirp(rate: 48_000), "48 kHz accepted")
check(!AudioBenchPolicy.supportsChirp(rate: 44_100), "44.1 kHz rejected by 0.95 Nyquist")
check(!AudioBenchPolicy.supportsChirp(rate: .nan), "invalid rate rejected")
let chirp = AudioBenchPolicy.chirp(rate: 48_000)
check(chirp.count == 240, "DESIGN 5 ms at 48 kHz")
check(chirp.first == 0 && abs(chirp.last!) < 1e-8, "Hann endpoints")
check(chirp.allSatisfy { abs($0) <= 0.05 }, "DESIGN low amplitude")
let i = 17, t = Double(i) / 48_000
let expected = 0.05 * cos(2 * Double.pi * (18_000 * t + 4_000 * t * t / 0.01))
    * 0.5 * (1 - cos(2 * Double.pi * Double(i) / 239))
check(abs(Double(chirp[i]) - expected) < 1e-7, "cosine chirp matches Python phase and Hann")
let id = UUID(), stale = UUID()
let capture = AudioBenchSamples(id: id, limit: 5)
check(!capture.append([1], at: 0, hostTime: 5, id: stale), "stale callback ignored")
check(capture.append([0.1, 0.2], at: 10, hostTime: 100, id: id), "first callback")
check(capture.append([0.3, 0.4], at: 12, hostTime: 102, id: id), "continuous callback")
check(capture.append([0.5, 0.6], at: 15, hostTime: 105, id: id), "bounded final callback")
check(!capture.append([0.7], at: 17, hostTime: 107, id: id), "full buffer rejects work before close")
let saved = capture.close(id: id)
check(saved.samples.count == 5, "bounded allocation and truncation")
check(saved.firstSampleTime == 10 && saved.firstHostTime == 100, "preserve raw timeline origin")
check(saved.reasons.contains("input_sample_gap"), "dropped frames invalidate integrity")
check(!capture.append([1], at: 17, hostTime: 107, id: id), "closed capture rejects late callback")
check(capture.close(id: id).samples.isEmpty, "close consumes once")
// A route notification only stops the capture when the route really changed (R1).
let builtIn = "in=MicrophoneBuiltIn:iPhone Microphone;out=Speaker:Speaker"
check(AudioBenchPolicy.routeChangeStop(recorded: builtIn, current: builtIn) == nil, "same route keeps recording")
check(AudioBenchPolicy.routeChangeStop(recorded: builtIn, current: "in=BluetoothHFP:AirPods;out=BluetoothHFP:AirPods")
      == "route_changed", "different route stops with route_changed")
check(AudioBenchPolicy.routeChangeStop(recorded: nil, current: builtIn) == "route_changed", "missing recorded route stops (fail safe)")
// A recording that ended before its first sample must say why. On the first real phone run during
// a capture (Sat Nov 14) Listen showed only "Stopped. No audio samples saved." within about 1.3 s
// and the reason was lost, because nothing is saved in that case.
let emptyDefault = "Stopped. No audio samples saved."
check(AudioBenchPolicy.emptyStopStatus(reason: nil) == emptyDefault, "no reason keeps the plain line")
check(AudioBenchPolicy.emptyStopStatus(reason: "operator_stop") == emptyDefault, "operator stop keeps the plain line")
for reason in ["route_changed", "app_inactive", "audio_interrupted", "audio_services_reset", "capture_timeout"] {
    let text = AudioBenchPolicy.emptyStopStatus(reason: reason)
    check(text != emptyDefault && text.hasPrefix("Stopped: "), "\(reason) is named")
    check(text.contains("No audio samples saved."), "\(reason) still says nothing was saved")
    check(text.hasSuffix("Tap Record again."), "\(reason) says what to do")
}
check(Set(["route_changed", "app_inactive", "audio_interrupted", "audio_services_reset", "capture_timeout"]
    .map { AudioBenchPolicy.emptyStopStatus(reason: $0) }).count == 5, "each reason reads differently")
check(AudioBenchPolicy.emptyStopStatus(reason: "route_changed").contains("route"), "route change is called a route change")
check(AudioBenchPolicy.emptyStopStatus(reason: "app_inactive").contains("focus"), "inactive is explained as lost focus")
check(AudioBenchPolicy.emptyStopStatus(reason: "some_new_code").contains("some_new_code"), "an unknown reason is shown, not hidden")
check(!["route_changed", "app_inactive", "audio_interrupted", "audio_services_reset", "capture_timeout", "x"]
    .map { AudioBenchPolicy.emptyStopStatus(reason: $0) }.joined().unicodeScalars
    .contains { $0.value == 0x2013 || $0.value == 0x2014 }, "no dashes in operator text")
// What Listen shows of the status. Codex review: the page hid every status that began with
// "Stopped" except the old no samples line, so the new reason lines were never displayed.
for routine in ["Idle", "Saved.", "Saving", "Discarded unsaved audio samples.", "Recording ambient. DESIGN cap 10 s.",
                "Requesting microphone", "Stopped"] {
    check(AudioBenchPolicy.problemText(status: routine) == nil, "routine status stays off the page: \(routine)")
}
check(AudioBenchPolicy.problemText(status: emptyDefault) == emptyDefault, "the plain no samples line is shown")
for reason in ["route_changed", "app_inactive", "audio_interrupted", "audio_services_reset", "capture_timeout", "new_code"] {
    let text = AudioBenchPolicy.emptyStopStatus(reason: reason)
    check(AudioBenchPolicy.problemText(status: text) == text, "the \(reason) line is shown on the page")
}
check(AudioBenchPolicy.problemText(status: "Error: x") == "Error: x", "errors are shown")
check(AudioBenchPolicy.problemText(status: "Saved, INVALID: route_changed") != nil, "an invalid save is shown")
check(AudioBenchPolicy.problemText(status: "Microphone denied. Enable in Settings to record.") != nil, "a denied microphone is shown")
print("COMPUTED SYNTHETIC audio policy checks pass: \(checks)")
