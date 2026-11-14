import Foundation

// Parity and bounds check for AssistantObservation on SYNTHETIC fixtures written by
// python/slm/write_fixtures.py. Run from the repository root.
@main struct ObservationCheck {
    static func number(_ value: Any?) -> Double? {
        if let text = value as? String {
            switch text {
            case "NaN": return .nan
            case "Infinity": return .infinity
            case "-Infinity": return -.infinity
            default: return nil
            }
        }
        return (value as? NSNumber)?.doubleValue
    }

    static func main() throws {
        let url = URL(fileURLWithPath: "apps/ios/assistant-checks/observation-fixtures.json")
        guard let cases = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [[String: Any]] else {
            preconditionFailure("Fixture file must be a JSON array")
        }
        precondition(cases.count >= 10, "Fixtures present")
        var demo: String?
        for item in cases {
            let id = item["id"] as? String ?? "?"
            let r = item["result"] as? [String: Any] ?? [:]
            let c = item["context"] as? [String: Any] ?? [:]
            let ranked = (r["ranked"] as? [[String: Any]] ?? []).map {
                PestSoundPrediction(label: $0["label"] as? String ?? "", displayName: $0["displayName"] as? String ?? "",
                                    probability: number($0["probability"]) ?? .nan)
            }
            let result = PestSoundResult(ranked: ranked, abstained: r["abstained"] as? Bool ?? false,
                                         reason: r["reason"] as? String, modelVersion: r["modelVersion"] as? String ?? "")
            let context = AssistantContext(captureSeconds: number(c["captureSeconds"]),
                                           integrityFlagged: c["integrityFlagged"] as? Bool ?? false,
                                           guidance: c["guidance"] as? String,
                                           synthetic: c["synthetic"] as? Bool ?? false,
                                           allowedNames: Set(c["allowedNames"] as? [String] ?? []))
            let text = AssistantObservation.format(result, context: context)
            precondition(text == item["expected"] as? String, "Swift and Python formatter differ for \(id):\n\(text)")
            precondition(text.count <= AssistantObservation.maxCharacters, "Observation bounded for \(id)")
            precondition(text.unicodeScalars.allSatisfy { $0 == "\n" || (0x20..<0x7f).contains($0.value) }, "ASCII for \(id)")
            precondition(LocalAssistantPolicy.inputError(text) == nil, "Fits the input limit for \(id)")
            if !(result.abstained || context.integrityFlagged) && text.contains("named a class") {
                precondition(text.contains("Top: "), "Named result lists the top class for \(id)")
            } else {
                precondition(!text.contains("Top: "), "No class shown when not named for \(id)")
            }
            if id == "demo" { demo = text }
        }
        precondition(AssistantObservation.maxCharacters * 2 < LocalAssistantPolicy.maxInputCharacters, "Room to spare")
        precondition(demo == LocalAssistantPolicy.demoObservation, "Demo observation is the formatter output")
        // Every reason string literal the classifier path can emit must be in the formatter's closed set.
        let reasonLiteral = try NSRegularExpression(pattern: #"(reason: (?:[A-Za-z_.]+ \?\? )?|failed\(|return )"([a-z][a-z_]*)""#)
        for path in ["apps/ios/PocketNav/Audio/PestSound.swift", "apps/ios/PocketNav/Audio/PestSoundFrontend.swift",
                     "apps/ios/PocketNav/UI/ListenModel.swift"] {
            let source = try String(contentsOfFile: path, encoding: .utf8)
            let ns = source as NSString
            for m in reasonLiteral.matches(in: source, range: NSRange(location: 0, length: ns.length)) {
                let reason = ns.substring(with: m.range(at: 2))
                precondition(AssistantObservation.knownReasons.contains(reason), "Reason \(reason) in \(path) is not in knownReasons")
            }
        }
        let labels = try Data(contentsOf: URL(fileURLWithPath: "apps/ios/Models/PestSoundLabels.json"))
        let bundled = AssistantObservation.allowedNames(labelsJSON: labels)
        precondition(AssistantObservation.neverNamedNames(labelsJSON: labels) == ["Wild boar or feral hog", "White-tailed deer"],
                     "Never-name display names load from the bundled labels")
        precondition(bundled.count >= 20 && bundled.contains("Raccoon"), "Bundled label names load")
        for name in bundled {
            let r = PestSoundResult(ranked: [PestSoundPrediction(label: "x", displayName: name, probability: 0.9)],
                                    abstained: false, reason: nil, modelVersion: "v")
            let t = AssistantObservation.format(r, context: AssistantContext(captureSeconds: 5, integrityFlagged: false,
                                                                            guidance: "stop", allowedNames: bundled))
            precondition(t.contains("Top: \(name), 90 percent."), "Bundled name usable: \(name)")
        }
        precondition(LocalAssistantPolicy.demoObservation.hasPrefix("SYNTHETIC"), "Demo labeled SYNTHETIC")
        print("COMPUTED: \(cases.count) SYNTHETIC observation fixtures match the Python mirror and stay within bounds")
    }
}
