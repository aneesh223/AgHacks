// ChirpHoming.swift
// BiteCount Auto push module: acoustic two-way ranging and homing.
//
// SKETCH. UNTESTED ON DEVICE. This file is a structural sketch of
// the audio path, not a finished app component. It has never been
// compiled (no Xcode on the build VM) and has never run on a phone.
// The Python simulation in acoustic_ranging.py is what was verified:
// two-way ranging with a 19 to 21 kHz chirp gives median errors of
// 4 to 7 mm at 1 to 8 m (SYNTHETIC, matched filter, 20 trials per
// distance, zero misses at 10 dB SNR). This sketch is the on-device
// path that the Saturday test (ACOUSTIC-TEST.md) must validate.
//
// The method is BeepBeep (Peng et al., SenSys 2007, PROVED):
// - Each phone emits a short chirp and records itself.
// - Each phone counts samples between its own beep and the peer's
//   beep, all inside one input stream, so no clock sync is needed.
// - The two intervals are averaged: ToF = (I_A + I_B) / 2. The
//   emission offset cancels exactly, and the sim confirms it
//   (0.10, 0.20, and 0.50 s offsets all give the same median error).
// - The protocol REQUIRES a deliberate emission offset (100 ms).
//   At offset 0 the beeps overlap and the exchange fails safe
//   (no detection, no range). The laptop coordinates the offset:
//   it tells A to emit now and B 100 ms later over the WebSocket.
//
// Design notes:
// - AVAudioSession category .playAndRecord, mode .measurement.
//   Measurement mode disables voice processing and echo
//   cancellation, which would otherwise delete the chirp from the
//   recording. Voice Isolation mode must never be used here.
// - Preferred sample rate 48 kHz. The actual rate is read back at
//   runtime; if the device gives 44.1 kHz, the chirp is resampled
//   to match (Nyquist 22.05 kHz still covers the 21 kHz top).
// - The chirp is 19 to 21 kHz, 50 ms, Hann windowed, matching the
//   Python simulation. Adults cannot hear it; dogs can. Mention
//   that on stage if a judge asks.
// - Detection is a matched filter (cross-correlation with the
//   template). The sketch uses a direct correlation for clarity;
//   the shipping version should use vDSP (vDSP_conv) for speed.
// - The homing controller lives on the laptop, not the phone: the
//   phone reports intervals, the laptop computes range, and the
//   robot steers by range rate (range falling means the heading is
//   right). See homing_trial in acoustic_ranging.py.
// - Interference with the jar counter: the jar counter listens in
//   the 1.5 to 6 kHz band, so the 19 to 21 kHz chirp does not
//   overlap it. ACOUSTIC-TEST.md still checks this on device.

import AVFoundation
import Foundation

// MARK: - Chirp synthesis

/// Linear 19 to 21 kHz chirp, 50 ms, Hann windowed. Matches the
/// Python simulation in acoustic_ranging.py exactly (same band,
/// same duration, same window).
struct Chirp {
    static let fLow: Double = 19_000
    static let fHigh: Double = 21_000
    static let durationS: Double = 0.050

    static func samples(sampleRate: Double) -> [Float] {
        let n = Int(sampleRate * durationS)
        var out = [Float](repeating: 0, count: n)
        for i in 0..<n {
            let t = Double(i) / sampleRate
            let phase = 2.0 * .pi * (fLow * t
                + (fHigh - fLow) * t * t / (2.0 * durationS))
            let window = 0.5 * (1.0 - cos(2.0 * .pi * Double(i) / Double(n - 1)))
            out[i] = Float(sin(phase) * window)
        }
        return out
    }
}

// MARK: - Matched filter

/// Cross-correlates a recording with the chirp template and returns
/// the sample indices of peaks above the threshold. Mirrors
/// detect_beeps in acoustic_ranging.py: peak height threshold 0.05
/// of the maximum, minimum peak separation half a chirp length.
/// SKETCH: direct correlation is O(n*m) and fine for a 50 ms
/// template on a 1 s window, but vDSP is the right call in the
/// shipping version.
func detectBeeps(
    recording: [Float], template: [Float]
) -> [(sample: Int, value: Float)] {
    guard recording.count > template.count else { return [] }
    let m = template.count
    var corr = [Float](repeating: 0, count: recording.count - m + 1)
    for i in 0..<corr.count {
        var sum: Float = 0
        for j in 0..<m {
            sum += recording[i + j] * template[j]
        }
        corr[i] = sum
    }
    guard let peak = corr.max(), peak > 0 else { return [] }
    let threshold = peak * 0.05
    let minSep = m / 2
    var hits: [(Int, Float)] = []
    var i = 1
    while i < corr.count - 1 {
        if corr[i] > threshold && corr[i] >= corr[i - 1]
            && corr[i] >= corr[i + 1] {
            if let last = hits.last, i - last.0 < minSep {
                if corr[i] > last.1 { hits[hits.count - 1] = (i, corr[i]) }
            } else {
                hits.append((i, corr[i]))
            }
        }
        i += 1
    }
    return hits
}

// MARK: - Ranging session

/// One phone's side of a two-way acoustic ranging exchange.
/// The laptop drives the protocol over the WebSocket:
///   1. Laptop sends "chirp:emit" to phone A and, 100 ms later,
///      "chirp:emit" to phone B.
///   2. Each phone emits its chirp and records for 1 s.
///   3. Each phone reports its interval (samples between own beep
///      and peer beep) to the laptop.
///   4. The laptop computes ToF = (I_A + I_B) / 2 and range = c * ToF.
final class ChirpRanging {
    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private var template: [Float] = []
    private var sampleRate: Double = 48_000
    private var recording: [Float] = []
    private var isRecording = false

    /// Interval in samples between the own beep and the peer beep,
    /// or nil when either beep was not detected. The caller sends
    /// this to the laptop.
    var onInterval: ((Int?) -> Void)?

    /// Sets up the audio session and engine. Returns false with a
    /// reason when the session cannot be configured.
    func start() -> (ok: Bool, reason: String) {
        let session = AVAudioSession.sharedInstance()
        do {
            try session.setCategory(
                .playAndRecord, mode: .measurement,
                options: [.defaultToSpeaker, .allowBluetoothA2DP])
            try session.setPreferredSampleRate(48_000)
            try session.setPreferredIOBufferDuration(0.005)
            try session.setActive(true)
        } catch {
            return (false, "Audio session failed: \(error)")
        }
        sampleRate = session.sampleRate
        // The chirp top (21 kHz) must stay under Nyquist.
        guard sampleRate / 2.0 > 21_500 else {
            return (false, "Sample rate \(sampleRate) too low for 21 kHz chirp.")
        }
        template = Chirp.samples(sampleRate: sampleRate)
        engine.attach(player)
        let format = AVAudioFormat(
            standardFormatWithSampleRate: sampleRate, channels: 1)
        guard let format else {
            return (false, "Could not build audio format.")
        }
        engine.connect(player, to: engine.mainMixerNode, format: format)
        let input = engine.inputNode
        let inputFormat = input.inputFormat(forBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: inputFormat) {
            [weak self] buffer, _ in
            self?.tap(buffer: buffer)
        }
        do {
            try engine.start()
        } catch {
            return (false, "Engine failed to start: \(error)")
        }
        return (true, "Chirp ranging ready at \(Int(sampleRate)) Hz.")
    }

    func stop() {
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
        player.stop()
    }

    /// Emits the chirp once and records the next 1 s of audio.
    /// Call this when the laptop sends the emit command.
    func emit() {
        guard let format = AVAudioFormat(
            standardFormatWithSampleRate: sampleRate, channels: 1)
        else { return }
        let frameCount = AVAudioFrameCount(template.count)
        guard let buffer = AVAudioPCMBuffer(
            pcmFormat: format, frameCapacity: frameCount)
        else { return }
        buffer.frameLength = frameCount
        template.withUnsafeBufferPointer { src in
            buffer.floatChannelData?.pointee.assign(
                from: src.baseAddress!, count: template.count)
        }
        recording.removeAll()
        isRecording = true
        player.scheduleBuffer(buffer, at: nil, options: [])
        player.play()
        // Stop the recording window 1 s after the emit.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) { [weak self] in
            self?.finishWindow()
        }
    }

    private func tap(buffer: AVAudioPCMBuffer) {
        guard isRecording,
              let data = buffer.floatChannelData?.pointee
        else { return }
        let n = Int(buffer.frameLength)
        recording.append(contentsOf: UnsafeBufferPointer(
            start: data, count: n))
    }

    private func finishWindow() {
        isRecording = false
        let hits = detectBeeps(recording: recording, template: template)
        // The own beep is the loudest and earliest; the peer beep
        // is the next distinct peak. With a 100 ms offset the two
        // peaks are at least 4800 samples apart at 48 kHz.
        guard hits.count >= 2 else {
            onInterval?(nil)
            return
        }
        let sorted = hits.sorted { $0.sample < $1.sample }
        // The own beep should be the first peak (it was emitted by
        // this phone and arrives through the mic immediately).
        // VERIFY ON DEVICE: confirm the own beep is first and
        // loudest; if the speaker-to-mic coupling is weak, the
        // ordering rule needs the amplitude check instead.
        let interval = sorted[1].sample - sorted[0].sample
        onInterval?(interval)
    }
}

// MARK: - Range from intervals (laptop side, mirrors the sim)

/// Computes the range from the two phones' intervals.
/// soundSpeed defaults to 343 m/s at 20 C. At 10 C it is 337 m/s
/// and at 30 C it is 349 m/s, a 1.7% swing; the laptop should use
/// the venue temperature. The sim uses 343 m/s.
func rangeFromIntervals(
    intervalA: Int, intervalB: Int, sampleRate: Double,
    soundSpeed: Double = 343.0
) -> Double {
    let tof = (Double(intervalA) + Double(intervalB)) / 2.0 / sampleRate
    return tof * soundSpeed
}
