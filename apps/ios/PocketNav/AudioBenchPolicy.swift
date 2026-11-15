import Foundation

// DESIGN values, matching Python EchoConfig. Physical response is UNTESTED.
enum AudioBenchPolicy {
    static let amplitude = 0.05

    /// What a route-change notification does to a running capture: nil keeps recording when the
    /// route is the one recorded at its start (the bench's own session setup and same-port category
    /// changes also post the notification); a different route, or no recorded route (fail safe),
    /// stops it with "route_changed". The end-of-capture route check is separate and unchanged.
    static func routeChangeStop(recorded: String?, current: String) -> String? {
        guard let recorded, recorded == current else { return "route_changed" }
        return nil
    }
    /// What Listen says when a recording ended before its first sample. Nothing is saved in that
    /// case, so without this the reason is lost (first real phone run, Sat Nov 14: this state
    /// appeared about 1.3 s after Record during a capture and nobody could tell why). An unknown
    /// reason code is shown as is rather than hidden.
    static func emptyStopStatus(reason: String?) -> String {
        let why: String
        switch reason {
        case nil, "operator_stop": return "Stopped. No audio samples saved."
        case "route_changed": why = "the audio route changed"
        case "app_inactive": why = "the app lost focus (an alert, Control Center or a side button)"
        case "audio_interrupted": why = "a call or another app took the microphone"
        case "audio_services_reset": why = "iOS reset its audio services"
        case "capture_timeout": why = "the microphone delivered nothing"
        case let other?: why = other
        }
        return "Stopped: \(why). No audio samples saved. Tap Record again."
    }
    /// What the Listen page shows of the bench status: nothing for routine progress words, the
    /// status itself when something went wrong. A recording that ended before its first sample is
    /// a problem whatever its reason, so both forms of `emptyStopStatus` are shown.
    static func problemText(status: String) -> String? {
        if status.hasPrefix("Stopped. No audio") || status.hasPrefix("Stopped: ") { return status }
        let routine = ["Idle", "Saved.", "Saving", "Discarded", "Recording", "Requesting", "Stopped"]
        return routine.contains(where: status.hasPrefix) ? nil : status
    }
    static func supportsChirp(rate: Double) -> Bool {
        rate.isFinite && rate >= 22_000 * 2 / 0.95 && rate <= 192_000
    }
    static func chirp(rate: Double) -> [Float] {
        guard supportsChirp(rate: rate) else { return [] }
        let n = Int(rate * 0.005)
        return (0..<n).map { i in
            let t = Double(i) / rate
            return Float(amplitude * cos(2 * .pi * (18_000 * t + 4_000 * t * t / 0.01))
                         * 0.5 * (1 - cos(2 * .pi * Double(i) / Double(n - 1))))
        }
    }
}

// ponytail: one bounded mono buffer, at most DESIGN 10 s; stream to disk if extended.
final class AudioBenchSamples {
    struct Snapshot {
        var samples: [Float] = []
        var firstSampleTime: Int64?
        var firstHostTime: UInt64?
        var reasons: [String] = []
    }
    private let lock = NSLock()
    private let id: UUID
    private let limit: Int
    private var open = true
    private var expected: Int64?
    private var value = Snapshot()

    init(id: UUID, limit: Int) {
        self.id = id
        self.limit = max(0, limit)
        value.samples.reserveCapacity(self.limit)
    }

    @discardableResult
    func append(_ samples: [Float], at time: Int64?, hostTime: UInt64?, id: UUID) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard open, self.id == id, value.samples.count < limit else { return false }
        if value.samples.isEmpty {
            value.firstSampleTime = time
            value.firstHostTime = hostTime
        }
        if time == nil || (expected != nil && time != expected) {
            if !value.reasons.contains("input_sample_gap") { value.reasons.append("input_sample_gap") }
        }
        expected = time.map { $0 + Int64(samples.count) }
        let remaining = max(0, limit - value.samples.count)
        value.samples.append(contentsOf: samples.prefix(remaining))
        return true
    }

    func close(id: UUID) -> Snapshot {
        lock.lock(); defer { lock.unlock() }
        guard open, self.id == id else { return Snapshot() }
        open = false
        let result = value
        value = Snapshot()
        return result
    }
}
