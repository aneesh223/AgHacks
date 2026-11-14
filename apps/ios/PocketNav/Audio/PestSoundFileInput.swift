// Simulator only: `--classify-file <path to audio file>` runs the real classifier on a real
// file so Listen can be checked end to end without a microphone. Not compiled for devices.
#if targetEnvironment(simulator)
import AVFoundation
import SwiftUI

enum PestSoundFileInput {
    static func path(arguments: [String] = ProcessInfo.processInfo.arguments) -> String? {
        guard let i = arguments.firstIndex(of: "--classify-file"), arguments.indices.contains(i + 1) else {
            return nil
        }
        return arguments[i + 1]
    }

    /// DESIGN: read at most this many seconds. The classifier accepts up to 30 s, so a longer file
    /// still reaches it (and is rejected as too_long) without loading the whole file.
    static let maxReadSeconds = 31.0

    /// Frames to read: bounded before any allocation or integer conversion.
    static func framesToRead(length: Int64, sampleRate: Double) -> AVAudioFrameCount? {
        guard length > 0, sampleRate.isFinite, sampleRate > 0, sampleRate <= 384_000 else { return nil }
        return AVAudioFrameCount(min(length, Int64(maxReadSeconds * sampleRate)))
    }

    /// Mono Float32 samples at the file's own rate (channels averaged). The classifier decides
    /// whether that rate is supported, exactly as for a microphone capture.
    static func load(_ url: URL) throws -> (samples: [Float], sampleRate: Double) {
        let file = try AVAudioFile(forReading: url, commonFormat: .pcmFormatFloat32, interleaved: false)
        let format = file.processingFormat
        guard let frames = framesToRead(length: file.length, sampleRate: format.sampleRate),
              let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: frames) else {
            throw PestSoundError(reason: "file_buffer_failed")
        }
        try file.read(into: buffer, frameCount: frames)
        guard let data = buffer.floatChannelData else { throw PestSoundError(reason: "file_not_float") }
        let n = Int(buffer.frameLength), channels = Int(format.channelCount)
        var mono = [Float](repeating: 0, count: n)
        for c in 0..<channels {
            for i in 0..<n { mono[i] += data[c][i] / Float(channels) }
        }
        return (mono, format.sampleRate)
    }
}

/// The FILE mark on a Listen result that came from `--classify-file`, never a microphone.
struct PestSoundFileTag: View {
    var body: some View {
        CKStatusPill(text: "FILE", tone: .neutral, systemImage: "doc.fill",
                     spoken: "From an audio file in the simulator, not the microphone")
    }
}
#endif
