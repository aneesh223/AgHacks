import Foundation

/// Rover context that travels with one classifier result into the local assistant.
struct AssistantContext: Equatable {
    var captureSeconds: Double?
    var integrityFlagged: Bool
    /// Localization guidance word from HealthMonitor: go, slow or stop.
    var guidance: String?
    var synthetic: Bool = false
    /// Display names from the bundled PestSoundLabels.json (see AssistantObservation.allowedNames(labelsJSON:)).
    /// A ranked class whose name is not in this set makes the result not usable.
    var allowedNames: Set<String>
}

/// Pure formatter: classifier result plus context to the compact text the assistant reads.
/// Class names must be on the bundled allow list and read as plain names; the reason must be one the
/// classifier can emit; the model version is never shown. Mirrored in python/slm/observation.py;
/// parity is checked by assistant-checks/observation-check.swift.
enum AssistantObservation {
    static let maxCharacters = 600 // DESIGN bound, enforced in format, well under the 2,000 character input limit
    static let nameCharacters = 40
    static let nameWords = 6
    static let closeMargin = 0.15 // DESIGN: top two within 15 points are reported as close
    static let header = "Sound classifier trained on public recordings, not field validated."
    static let notUsable = "Classifier result: no usable output (malformed result), so the source is uncertain."
    private static let ordinals = ["Top", "Second", "Third"]
    /// The only characters treated as whitespace, identically in python/slm/observation.py.
    private static let trim = CharacterSet(charactersIn: " \t\r\n")
    /// Abstain and failure reasons the classifier path can emit (closed set, shared with the input guard).
    static let knownReasons = LocalAssistantPolicy.knownReasons
    /// Words that read as formatter structure or as an instruction (shared with the input guard).
    static let keywords = LocalAssistantPolicy.nameKeywords

    /// Display names listed in PestSoundLabels.json ("classes"[].display_name). Empty on malformed JSON.
    static func allowedNames(labelsJSON: Data) -> Set<String> {
        guard let root = try? JSONSerialization.jsonObject(with: labelsJSON) as? [String: Any],
              let classes = root["classes"] as? [[String: Any]] else { return [] }
        return Set(classes.compactMap { $0["display_name"] as? String })
    }

    /// Display names of the classes in PestSoundLabels.json "abstain.never_name" (pass as neverNames to the guard).
    static func neverNamedNames(labelsJSON: Data) -> Set<String> {
        guard let root = try? JSONSerialization.jsonObject(with: labelsJSON) as? [String: Any],
              let classes = root["classes"] as? [[String: Any]] else { return [] }
        let never = Set(((root["abstain"] as? [String: Any])?["never_name"] as? [String]) ?? [])
        return Set(classes.compactMap { c in (c["label"] as? String).flatMap { never.contains($0) ? c["display_name"] as? String : nil } })
    }

    static func format(_ result: PestSoundResult, context: AssistantContext) -> String {
        let shown = context.integrityFlagged || result.abstained ? nil : listed(result.ranked, allowed: context.allowedNames)
        var body: [String]
        if context.integrityFlagged {
            body = ["Classifier result: not usable, capture flagged for integrity problems, so the source is uncertain."]
        } else if result.abstained {
            body = ["Classifier result: abstained, no class named, so the source is uncertain. Reason: \(reason(result.reason))."]
        } else if let shown {
            body = ["Classifier result: named a class."]
            for (ordinal, row) in zip(ordinals, shown) { body.append("\(ordinal): \(row.name), \(row.percent) percent.") }
            if shown.count > 1, shown[0].probability - shown[1].probability < closeMargin { body.append("Top two are close.") }
        } else {
            body = [notUsable]
        }
        var duration = "duration unknown"
        if let seconds = context.captureSeconds, seconds.isFinite, seconds > 0, seconds < 86400 {
            duration = String(format: "%.1f s", seconds)
        }
        let word = asciiLower((context.guidance ?? "").trimmingCharacters(in: trim))
        let guidance = ["go": "GO", "slow": "SLOW", "stop": "STOP, hold position"][word] ?? "unknown"
        let head = (context.synthetic ? ["SYNTHETIC rehearsal observation, not a real capture."] : []) + [header]
        let tail = ["Capture: \(duration), integrity \(context.integrityFlagged ? "FLAGGED" : "ok").",
                    "Localization guidance: \(guidance)."]
        let text = (head + body + tail).joined(separator: "\n")
        // Cannot happen with the name bounds; enforced anyway.
        return text.count > maxCharacters ? (head + [notUsable] + tail).joined(separator: "\n") : text
    }

    private static func percent(_ p: Double) -> Int {
        let rounded = Int((p * 100 + 0.5).rounded(.down))
        return p < 1 ? min(rounded, 99) : rounded
    }

    private static func isLetter(_ s: Unicode.Scalar) -> Bool { (0x41...0x5a).contains(s.value) || (0x61...0x7a).contains(s.value) }

    private static func asciiLower(_ text: String) -> String {
        String(String.UnicodeScalarView(text.unicodeScalars.map { s in
            (0x41...0x5a).contains(s.value) ? Unicode.Scalar(s.value + 32)! : s
        }))
    }

    private static func reason(_ text: String?) -> String {
        // "model_load_failed: <message>" keeps only the code; a message never reaches the model.
        let token = String((text ?? "").split(separator: ":", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
            .trimmingCharacters(in: trim)
        return knownReasons.contains(token) ? token : "not given"
    }

    /// Listed rows, or nil when the ranking is not usable (bad probability, name not allowed, nothing to list).
    private static func listed(_ ranked: [PestSoundPrediction], allowed: Set<String>) -> [(name: String, percent: Int, probability: Double)]? {
        guard !ranked.isEmpty, ranked.allSatisfy({ $0.probability.isFinite }) else { return nil }
        // Calibrated probabilities cannot sum above 1; the input guard rejects such a listing too.
        if ranked.reduce(0.0, { $0 + $1.probability }) > 1 + 1e-6 { return nil }
        var previous = 1.0
        var rows: [(name: String, percent: Int, probability: Double)] = []
        for item in ranked {
            let p = item.probability
            if !p.isFinite || p < 0 || p > 1 || p > previous { return nil }
            guard let name = displayName(item.displayName, allowed: allowed) else { return nil }
            previous = p
            if percent(p) >= 1, rows.count < 3 { rows.append((name, percent(p), p)) }
        }
        if Set(rows.map(\.name)).count != rows.count { return nil } // the same class listed twice; the guard rejects it too
        return rows.isEmpty ? nil : rows
    }

    /// The name if it is on the allow list and reads as a plain name (letters, space, apostrophe, hyphen,
    /// parentheses; at most 6 words and 40 characters; no keyword, no digit).
    private static func displayName(_ text: String, allowed: Set<String>) -> String? {
        let collapsed = text.components(separatedBy: trim).filter { !$0.isEmpty }.joined(separator: " ")
        let scalars = Array(collapsed.unicodeScalars)
        guard allowed.contains(collapsed), let first = scalars.first, isLetter(first), scalars.count <= nameCharacters,
              scalars.allSatisfy({ isLetter($0) || "' ()-".unicodeScalars.contains($0) }),
              collapsed.split(separator: " ").count <= nameWords else { return nil }
        let parts = collapsed.components(separatedBy: CharacterSet(charactersIn: " ._'()-")).filter { !$0.isEmpty }
        return parts.contains { keywords.contains(asciiLower($0)) } ? nil : collapsed
    }
}
