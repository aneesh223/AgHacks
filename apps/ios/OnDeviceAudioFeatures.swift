import Foundation
import Accelerate

struct OnDeviceAudioError: Error {
    let reason: String
}

// DESIGN preprocessing matches the frozen Python screen; no learned frontend.
final class OnDeviceAudioFeatures {
    private struct Parameters: Decodable {
        let schema: String
        let decimation_taps: [Double]
        let mel_weights: [Double]
    }
    private let parameters: Parameters

    init(parameters data: Data) throws {
        let decoded = try JSONDecoder().decode(Parameters.self, from: data)
        guard decoded.schema == "bitecount.audio_frontend/v1",
              decoded.decimation_taps.count == 61,
              decoded.mel_weights.count == 64 * 257,
              decoded.decimation_taps.allSatisfy({ $0.isFinite }),
              decoded.mel_weights.allSatisfy({ $0.isFinite && $0 >= 0 }) else {
            throw OnDeviceAudioError(reason: "invalid_frontend_parameters")
        }
        parameters = decoded
    }

    func logmel(samples: [Float], sampleRate: Double) throws -> [Float] {
        guard !samples.isEmpty else { throw OnDeviceAudioError(reason: "empty") }
        // ponytail: exact native frontend for these DESIGN rates; extend with parity proof for other rates.
        guard sampleRate == 16_000 || sampleRate == 48_000 else {
            throw OnDeviceAudioError(reason: "unsupported_sample_rate")
        }
        guard samples.allSatisfy({ $0.isFinite }) else {
            throw OnDeviceAudioError(reason: "nonfinite_samples")
        }
        let duration = Double(samples.count) / sampleRate
        guard duration >= 1 else { throw OnDeviceAudioError(reason: "too_short") }
        guard duration <= 30 else { throw OnDeviceAudioError(reason: "too_long") }
        guard samples.contains(where: { abs($0) >= 0.0001 }) else {
            throw OnDeviceAudioError(reason: "silent")
        }
        let clipped = samples.reduce(0) { $0 + (abs($1) >= 0.999 ? 1 : 0) }
        guard Double(clipped) / Double(samples.count) <= 0.001 else {
            throw OnDeviceAudioError(reason: "clipped")
        }
        let resampled: [Float]
        if sampleRate == 48_000 {
            // scipy resample_poly up=1 down=3: Kaiser DESIGN beta=5, half_len=30, zero boundaries.
            let taps = parameters.decimation_taps
            resampled = (0..<((samples.count + 2) / 3)).map { i in
                var sum = 0.0
                for k in 0..<61 {
                    let index = i * 3 + 30 - k
                    if index >= 0 && index < samples.count {
                        sum += Double(samples[index]) * taps[k]
                    }
                }
                return Float(sum)
            }
        } else {
            resampled = samples
        }
        var segment = [Float](repeating: 0, count: 80_000)
        if resampled.count >= segment.count {
            let start = (resampled.count - segment.count) / 2
            segment = Array(resampled[start..<(start + segment.count)])
        } else {
            let start = (segment.count - resampled.count) / 2
            segment.replaceSubrange(start..<(start + resampled.count), with: resampled)
        }
        guard segment.allSatisfy({ $0.isFinite }) else {
            throw OnDeviceAudioError(reason: "prepared_segment_nonfinite")
        }
        guard segment.contains(where: { abs($0) >= 0.0001 }) else {
            throw OnDeviceAudioError(reason: "prepared_segment_silent")
        }
        guard let fft = vDSP_DFT_zop_CreateSetupD(nil, 512, .FORWARD) else {
            throw OnDeviceAudioError(reason: "fft_setup_failed")
        }
        defer { vDSP_DFT_DestroySetupD(fft) }
        // librosa's default periodic Hann, centered with constant zero padding.
        let window = (0..<512).map { 0.5 - 0.5 * cos(2 * .pi * Double($0) / 512) }
        var real = [Double](repeating: 0, count: 512)
        let imaginary = [Double](repeating: 0, count: 512)
        var outReal = real, outImaginary = real
        var mel = [Float](repeating: 0, count: 64 * 157)
        for frame in 0..<157 {
            for k in 0..<512 {
                let index = frame * 512 + k - 256
                // Python STFT multiplies its Float32 waveform by the window before FFT.
                real[k] = index >= 0 && index < segment.count
                    ? Double(segment[index]) * window[k] : 0
            }
            vDSP_DFT_ExecuteD(fft, real, imaginary, &outReal, &outImaginary)
            let power = (0..<257).map { outReal[$0] * outReal[$0] + outImaginary[$0] * outImaginary[$0] }
            for band in 0..<64 {
                var value = 0.0
                for k in 0..<257 { value += power[k] * parameters.mel_weights[band * 257 + k] }
                mel[band * 157 + frame] = Float(value)
            }
        }
        guard let peak = mel.max(), peak.isFinite, peak > 0,
              mel.allSatisfy({ $0.isFinite }) else {
            throw OnDeviceAudioError(reason: "feature_extraction_failed")
        }
        // librosa power_to_db DESIGN amin=1e-10, ref=max, top_db=80.
        let reference = 10 * log10(max(1e-10, Double(peak)))
        return mel.map { value in
            let db = 10 * log10(max(1e-10, Double(value))) - reference
            return Float(min(1, max(0, (max(-80, db) + 80) / 80)))
        }
    }
}
