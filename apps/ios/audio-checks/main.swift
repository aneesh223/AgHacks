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
print("COMPUTED SYNTHETIC audio policy checks pass: \(checks)")
