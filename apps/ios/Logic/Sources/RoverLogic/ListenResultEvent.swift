// New for OpenRover: the text of the `listen_result` event the phone streams to the laptop when
// Listen finishes a classification, so the laptop stores what the phone heard.
//
// The stream's EventRecord carries a fixed `name` and one `message` string, and the receiver writes
// records verbatim, so everything goes in `message` in one fixed, parseable order:
//   class=<display name | No call>; percent=<0..100 | none>; reason=<code | none>;
//   model=<model id>; source=<microphone | file | simulated>; not field validated
// Nothing typed by a person and no error text ever travels: a name is sent only when it is a
// bundled display name, not never_name, made of safe characters, with a finite probability; a
// reason is a code from the closed set, else `not_given`. A flagged capture is always No call.

import Foundation

/// Where the classified samples came from.
public enum ListenSource: String, Sendable {
    case microphone, file, simulated
}

/// The whole percent shown for a calibrated probability, the rule the assistant observation
/// (`AssistantObservation.percent`, and `_pct` in python/slm/observation.py) and the spoken class row
/// use: round half up, and anything short of 1 is at most 99, because a calibrated probability is
/// not certainty. Exactly 1 reads 100, as in the observation.
public enum CalibratedPercent {
    public static func shown(_ p: Double) -> Int {
        let rounded = Int((p * 100 + 0.5).rounded(.down))
        return p < 1 ? min(rounded, 99) : rounded
    }
}

public enum ListenResultEvent {
    /// The event name on the stream.
    public static let name = "listen_result"
    /// The bundled classifier's version (`model_version` in PestSoundLabels.json; a test checks it).
    public static let modelID = "pest-sound-m3"
    /// The reason code used when the classifier gave none, or one outside the closed set.
    public static let unknownReason = "not_given"

    /// Letters, space and ' ( ) -, at most 40 characters: no separator of the message format.
    private static let safeName = #"^[A-Za-z][A-Za-z' ()\-]{0,39}$"#

    /// The event message for one finished classification.
    /// - Parameters:
    ///   - topName: the top class's display name, nil when the classifier abstained.
    ///   - probability: its calibrated probability (0 to 1).
    ///   - reason: the classifier's reason ("code" or "code: message"); only the code is used.
    ///   - integrityFlagged: the capture failed its integrity check.
    public static func message(topName: String?, probability: Double?, reason: String?, integrityFlagged: Bool,
                               source: ListenSource, allowedNames: Set<String>, neverNames: Set<String>,
                               knownReasons: Set<String>) -> String {
        let tail = "model=\(modelID); source=\(source.rawValue); not field validated"
        if !integrityFlagged, let name = topName, let p = probability, p.isFinite, p >= 0, p <= 1,
           allowedNames.contains(name), !neverNames.contains(name),
           name.range(of: safeName, options: .regularExpression) != nil {
            return "class=\(name); percent=\(CalibratedPercent.shown(p)); reason=none; \(tail)"
        }
        let code: String
        if integrityFlagged {
            code = "capture_integrity_failed"
        } else {
            let token = String((reason ?? "").split(separator: ":", maxSplits: 1).first ?? "")
                .trimmingCharacters(in: .whitespaces)
            code = knownReasons.contains(token) ? token : unknownReason
        }
        return "class=No call; percent=none; reason=\(code); \(tail)"
    }
}
