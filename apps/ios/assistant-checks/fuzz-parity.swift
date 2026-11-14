import Foundation

// Formats fuzz cases with the Swift formatter for python/slm/fuzz_parity.py to compare.
// Allowed names per case: the bundled labels plus every raw display name in the case, so name
// validation is exercised on hostile strings too. Usage: fuzz-parity CASES.json OUT.json
@main struct FuzzParity {
    static func number(_ v: Any?) -> Double? {
        if let t = v as? String { return ["NaN": Double.nan, "Infinity": .infinity, "-Infinity": -.infinity][t] }
        return (v as? NSNumber)?.doubleValue
    }
    static func main() throws {
        let args = CommandLine.arguments
        let cases = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: args[1]))) as! [[String: Any]]
        let bundled = AssistantObservation.allowedNames(labelsJSON: try Data(contentsOf: URL(fileURLWithPath: "apps/ios/Models/PestSoundLabels.json")))
        var out: [[String: Any]] = []
        for item in cases where item["result"] != nil {
            let r = item["result"] as? [String: Any] ?? [:]
            let c = item["context"] as? [String: Any] ?? [:]
            let raw = r["ranked"] as? [[String: Any]] ?? []
            let ranked = raw.map { PestSoundPrediction(label: $0["label"] as? String ?? "", displayName: $0["displayName"] as? String ?? "",
                                                       probability: number($0["probability"]) ?? .nan) }
            let allowed = bundled.union(ranked.map(\.displayName))
            let result = PestSoundResult(ranked: ranked, abstained: r["abstained"] as? Bool ?? false,
                                         reason: r["reason"] as? String, modelVersion: r["modelVersion"] as? String ?? "")
            let context = AssistantContext(captureSeconds: number(c["captureSeconds"]), integrityFlagged: c["integrityFlagged"] as? Bool ?? false,
                                           guidance: c["guidance"] as? String, synthetic: c["synthetic"] as? Bool ?? false, allowedNames: allowed)
            let text = AssistantObservation.format(result, context: context)
            out.append(["id": item["id"] as? String ?? "?", "text": text, "inputError": LocalAssistantPolicy.inputError(text) ?? NSNull()])
        }
        try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys]).write(to: URL(fileURLWithPath: args[2]))
        print("Swift formatted \(out.count) fuzz cases")
    }
}
