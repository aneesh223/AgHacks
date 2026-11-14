// New for OpenRover: the Listen result model, plain-words reason mapping and simulator-only fixtures.
import Foundation
import RoverLogic

/// What Listen shows for the last completed capture. Built from the classifier seam
/// (`PestSoundResult`) plus the existing binary diagnostic's raw score.
struct ORAudioResult: Equatable {
    /// Highest first. Empty when the model abstained.
    var classes: [PestSoundPrediction]
    var abstained: Bool
    /// Machine reason code when abstained.
    var reason: String?
    /// Raw score from the existing binary diagnostic, when it produced one. Never a call.
    var rawInsectScore: Double?
    /// True only for the simulator fixtures; drawn with the SIMULATED tag.
    var simulated: Bool
    /// Classifier model version, when a classifier ran.
    var modelVersion: String? = nil
    /// Seconds of audio behind this result, when known.
    var captureSeconds: Double? = nil
    /// The capture's own integrity verdict (sample gaps, overruns); never inferred from a reason.
    var integrityFlagged: Bool = false
#if targetEnvironment(simulator)
    /// Simulator `--classify-file` only: the file the samples came from. Drawn with the FILE tag;
    /// such a result is never a microphone capture or a field measurement.
    var fileSource: String? = nil
#endif

    /// A confident result names classes; anything else is the designed "No call" state.
    var isConfident: Bool { !abstained && !classes.isEmpty }

    /// Spec 4.5.4 reason words, plus honest copy for the placeholder classifier.
    var reasonWords: String {
        let code = reason ?? ""
        if code.hasPrefix("echo_probe_outside_activity_scope") { return "Chirps are not classified." }
        if code.hasPrefix("model_load_failed") { return "Model did not load." }
        if code.hasPrefix("model_not_bundled") { return "Classifier not installed." }
        if code.hasPrefix("bundled_model_missing") { return "Model not in this build." }
        if code.hasPrefix("capture_integrity_failed") { return "Capture not clean. Try again." }
        switch code {
        case "silent": return "Too quiet. Try again."
        case "empty", "too_short", "too_long": return "Capture not clean. Try again."
        case "below_threshold", "unreliable_class", "no_validated_threshold", "": return "Not confident enough."
        // Anything else is the classifier failing to run, not a judgement about the sound.
        default: return "Classifier could not run."
        }
    }

    /// Combine the classifier result with the capture's integrity verdict. A chirp is never
    /// classified, and a capture that failed its integrity check is never classified either:
    /// the verdict travels as its own value from the capture, so no later failure (for example
    /// the binary diagnostic not loading) can overwrite it.
    static func make(classifier: PestSoundResult?, classifierFailure: String?, integrityReasons: [String],
                     rawInsectScore: Double?, chirp: Bool, captureSeconds: Double? = nil) -> ORAudioResult {
        var out: ORAudioResult
        if chirp {
            out = ORAudioResult(classes: [], abstained: true, reason: "echo_probe_outside_activity_scope",
                                rawInsectScore: rawInsectScore, simulated: false)
        } else if !integrityReasons.isEmpty {
            out = ORAudioResult(classes: [], abstained: true,
                                reason: "capture_integrity_failed: " + integrityReasons.joined(separator: ", "),
                                rawInsectScore: rawInsectScore, simulated: false)
        } else if let classifier {
            out = ORAudioResult(classes: classifier.abstained ? [] : classifier.ranked,
                                abstained: classifier.abstained || classifier.ranked.isEmpty, reason: classifier.reason,
                                rawInsectScore: rawInsectScore, simulated: false)
        } else {
            out = ORAudioResult(classes: [], abstained: true, reason: classifierFailure ?? "model_load_failed",
                                rawInsectScore: rawInsectScore, simulated: false)
        }
        out.integrityFlagged = !integrityReasons.isEmpty
        out.modelVersion = classifier?.modelVersion
        out.captureSeconds = captureSeconds
        return out
    }

    /// Where the samples came from, for the laptop event.
    var source: ListenSource {
        if simulated { return .simulated }
#if targetEnvironment(simulator)
        if fileSource != nil { return .file }
#endif
        return .microphone
    }

    /// The `listen_result` event message (RoverLogic `ListenResultEvent`): the top shown class or
    /// No call, with only bundled, never-name-free names and closed-set reasons.
    func laptopEventMessage(allowedNames: Set<String>, neverNames: Set<String>) -> String {
        let top = isConfident ? displayedClasses.first : nil
        return ListenResultEvent.message(topName: top?.displayName, probability: top?.probability, reason: reason,
                                         integrityFlagged: integrityFlagged, source: source,
                                         allowedNames: allowedNames, neverNames: neverNames,
                                         knownReasons: LocalAssistantPolicy.knownReasons)
    }

    /// Display names of the never_name classes in the bundled labels.
    static func neverNames(bundle: Bundle = .main) -> Set<String> {
        guard let url = bundle.url(forResource: "PestSoundLabels", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return [] }
        return AssistantObservation.neverNamedNames(labelsJSON: data)
    }

    /// DESIGN display rule shared with AssistantObservation: at most 3 rows, each rounding to at
    /// least 1 percent (the formatter drops the same rows), so the card and the assistant always
    /// list the same classes. A confident result may show a single row.
    static let displayRows = 3
    var displayedClasses: [PestSoundPrediction] {
        Array(classes.filter { Int(($0.probability * 100 + 0.5).rounded(.down)) >= 1 }.prefix(Self.displayRows))
    }


    /// Display names the formatter accepts: the bundled labels' display names. Empty when the
    /// resource is missing or malformed, which makes every named result "not usable".
    static func allowedNames(bundle: Bundle = .main) -> Set<String> {
        guard let url = bundle.url(forResource: "PestSoundLabels", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return [] }
        return AssistantObservation.allowedNames(labelsJSON: data)
    }

    /// The text "Explain with assistant" hands over: the formatter applied to exactly the classes
    /// this card shows (never_name classes were already removed by the classifier), so the card and
    /// the assistant cannot disagree. Abstained, chirp, failed and flagged results name no class.
    func assistantObservation(guidance: String?, allowedNames: Set<String>) -> String {
        let named = isConfident && !integrityFlagged
        // Machine reason only: "model_load_failed: <message>" keeps just its code for the formatter.
        let code = reason.map { String($0.split(separator: ":", maxSplits: 1).first ?? "") }
        let result = PestSoundResult(ranked: named ? classes : [], abstained: !named, reason: code,
                                     modelVersion: modelVersion ?? "unknown")
        var context = AssistantContext(captureSeconds: captureSeconds, integrityFlagged: integrityFlagged,
                                       guidance: guidance, synthetic: simulated, allowedNames: allowedNames)
#if targetEnvironment(simulator)
        // A file is not a real capture: it gets the formatter's SYNTHETIC first line (the card says FILE).
        if fileSource != nil { context.synthetic = true }
#endif
        return AssistantObservation.format(result, context: context)
    }

#if targetEnvironment(simulator)
    /// `--simulated-audio confident|abstained`. Compiled only for the simulator, so a physical
    /// phone cannot reach it.
    static func simulatedFixture(arguments: [String] = ProcessInfo.processInfo.arguments) -> ORAudioResult? {
        guard let index = arguments.firstIndex(of: "--simulated-audio"),
              arguments.indices.contains(index + 1) else { return nil }
        switch arguments[index + 1] {
        case "confident":
            return ORAudioResult(
                classes: [PestSoundPrediction(label: "insect_activity", displayName: "Insect activity", probability: 0.82),
                          PestSoundPrediction(label: "wind", displayName: "Wind", probability: 0.11),
                          PestSoundPrediction(label: "bird", displayName: "Bird", probability: 0.04)],
                abstained: false, reason: nil, rawInsectScore: nil, simulated: true)
        case "abstained":
            return ORAudioResult(classes: [], abstained: true, reason: "model_not_bundled",
                                 rawInsectScore: 0.37, simulated: true)
        default: return nil
        }
    }
#endif
}
