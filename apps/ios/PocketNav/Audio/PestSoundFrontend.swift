import Foundation
import Accelerate

struct PestSoundError: Error {
    let reason: String
}

// Mirrors python/pest_audio/multiclass/frontend.py (float64 reference) line by line.
struct PestSoundInputSpec: Decodable {
    struct Band: Decodable { let start: Int; let weights: [Double] }
    struct Resample: Decodable { let up: Int; let down: Int; let half_len: Int; let taps: [Double] }
    let sample_rate: Int
    let window_samples: Int
    let n_fft: Int
    let win_length: Int
    let hop: Int
    let n_mels: Int
    let n_frames: Int
    let preemphasis: Double
    let log_offset: Double
    let norm_add: Double
    let norm_div: Double
    let mel_bands: [Band]
    let resample: [String: Resample]
    let accepted_sample_rates: [Int]
    let min_seconds: Double
    let max_seconds: Double
    let max_windows: Int
    let silence_peak: Double
}

final class PestSoundFrontend {
    let spec: PestSoundInputSpec
    private let window: [Double]

    init(spec: PestSoundInputSpec) throws {
        guard spec.sample_rate == 32_000, spec.window_samples == 160_000, spec.n_fft == 1024,
              spec.win_length == 800, spec.hop == 320, spec.n_mels == 128, spec.n_frames == 500,
              spec.mel_bands.count == 128,
              spec.mel_bands.allSatisfy({ $0.start >= 0 && $0.start + $0.weights.count <= 513 }) else {
            throw PestSoundError(reason: "invalid_input_spec")
        }
        self.spec = spec
        // Symmetric Hann of win_length, centred in n_fft.
        var w = [Double](repeating: 0, count: spec.n_fft)
        let offset = (spec.n_fft - spec.win_length) / 2
        for i in 0..<spec.win_length {
            w[offset + i] = 0.5 - 0.5 * cos(2 * Double.pi * Double(i) / Double(spec.win_length - 1))
        }
        window = w
    }

    /// Input checks; returns a machine reason or nil.
    func inputProblem(samples: [Float], sampleRate: Double) -> String? {
        guard sampleRate.isFinite, sampleRate == sampleRate.rounded(),
              spec.accepted_sample_rates.contains(Int(sampleRate)) else { return "unsupported_sample_rate" }
        guard !samples.isEmpty else { return "empty" }
        guard samples.allSatisfy({ $0.isFinite }) else { return "nonfinite_samples" }
        let seconds = Double(samples.count) / sampleRate
        if seconds < spec.min_seconds { return "too_short" }
        if seconds > spec.max_seconds { return "too_long" }
        guard samples.contains(where: { Double(abs($0)) >= spec.silence_peak }) else { return "silent" }
        return nil
    }

    /// scipy resample_poly direct form: y[i] = sum_k h[k] * xu[i*down + half - k].
    func to32k(_ samples: [Float], sampleRate: Int) throws -> [Double] {
        if sampleRate == spec.sample_rate { return samples.map { Double($0) } }
        guard let r = spec.resample[String(sampleRate)] else { throw PestSoundError(reason: "unsupported_sample_rate") }
        let n = samples.count
        let outCount = (n * r.up + r.down - 1) / r.down
        var y = [Double](repeating: 0, count: outCount)
        let taps = r.taps
        samples.withUnsafeBufferPointer { x in
            for i in 0..<outCount {
                let j0 = i * r.down + r.half_len
                var k = j0 % r.up
                var sum = 0.0
                while k < taps.count {
                    let j = j0 - k
                    if j < 0 { break }
                    let idx = j / r.up
                    if idx < n { sum += taps[k] * Double(x[idx]) }
                    k += r.up
                }
                y[i] = sum
            }
        }
        return y
    }

    /// Non-overlapping 5 s windows; a clip of at most 5 s is centre zero-padded.
    func windows(_ y: [Double]) -> [[Double]] {
        let n = spec.window_samples
        if y.count <= n {
            var w = [Double](repeating: 0, count: n)
            let start = (n - y.count) / 2
            w.replaceSubrange(start..<(start + y.count), with: y)
            return [w]
        }
        let count = min(spec.max_windows, y.count / n)
        return (0..<count).map { Array(y[($0 * n)..<(($0 + 1) * n)]) }
    }

    /// Log-mel [n_mels * n_frames] row-major (mel band major), as Float for Core ML.
    func logmel(_ x: [Double]) throws -> [Float] {
        let n = spec.window_samples, nfft = spec.n_fft, half = nfft / 2, bins = half + 1
        guard x.count == n else { throw PestSoundError(reason: "bad_window_length") }
        let preCount = n - 1
        var pre = [Double](repeating: 0, count: preCount)
        for i in 0..<preCount { pre[i] = x[i + 1] - spec.preemphasis * x[i] }
        // Reflect pad n_fft/2 on both ends (numpy and torch "reflect").
        let padded = (0..<(preCount + nfft)).map { j -> Double in
            var idx = j - half
            if idx < 0 { idx = -idx }
            if idx >= preCount { idx = 2 * (preCount - 1) - idx }
            return pre[idx]
        }
        guard let fft = vDSP_DFT_zop_CreateSetupD(nil, vDSP_Length(nfft), .FORWARD) else {
            throw PestSoundError(reason: "fft_setup_failed")
        }
        defer { vDSP_DFT_DestroySetupD(fft) }
        var real = [Double](repeating: 0, count: nfft)
        let imaginary = [Double](repeating: 0, count: nfft)
        var outReal = real, outImaginary = real
        var power = [Double](repeating: 0, count: bins)
        let frames = spec.n_frames
        var out = [Float](repeating: 0, count: spec.n_mels * frames)
        for t in 0..<frames {
            let start = t * spec.hop
            for k in 0..<nfft { real[k] = padded[start + k] * window[k] }
            vDSP_DFT_ExecuteD(fft, real, imaginary, &outReal, &outImaginary)
            for k in 0..<bins { power[k] = outReal[k] * outReal[k] + outImaginary[k] * outImaginary[k] }
            for (b, band) in spec.mel_bands.enumerated() {
                var v = 0.0
                for (i, wgt) in band.weights.enumerated() { v += wgt * power[band.start + i] }
                out[b * frames + t] = Float((log(v + spec.log_offset) + spec.norm_add) / spec.norm_div)
            }
        }
        guard out.allSatisfy({ $0.isFinite }) else { throw PestSoundError(reason: "feature_extraction_failed") }
        return out
    }
}
