// New for OpenRover: the `listen_result` event the phone streams to the laptop when Listen
// finishes a classification. One fixed, parseable message string; never free text, never a
// never_name class, a flagged capture is always "No call".

import Foundation
import Testing
@testable import RoverLogic

private let allowed: Set<String> = ["Cricket", "Insect activity", "Wind", "White-tailed deer"]
private let never: Set<String> = ["White-tailed deer"]
private let reasons: Set<String> = ["below_threshold", "capture_integrity_failed", "model_load_failed",
                                    "echo_probe_outside_activity_scope", "silent"]

private func message(_ name: String?, _ p: Double?, reason: String? = nil, flagged: Bool = false,
                     source: ListenSource = .file) -> String {
    ListenResultEvent.message(topName: name, probability: p, reason: reason, integrityFlagged: flagged,
                              source: source, allowedNames: allowed, neverNames: never, knownReasons: reasons)
}

@Suite("Listen result event")
struct ListenResultEventTests {

    @Test func namedClassCarriesPercentModelSourceAndCaveat() {
        #expect(message("Cricket", 0.987) ==
                "class=Cricket; percent=99; reason=none; model=pest-sound-m3; source=file; not field validated")
        #expect(ListenResultEvent.name == "listen_result")
    }

    /// Same percent rule as the assistant observation and the spoken class row: a calibrated
    /// probability short of 1 never reads as 100.
    @Test func percentUsesTheSharedCap() {
        #expect(message("Cricket", 0.999).hasPrefix("class=Cricket; percent=99;"))
        #expect(message("Cricket", 0.995).hasPrefix("class=Cricket; percent=99;"))
        #expect(message("Cricket", 0.82).hasPrefix("class=Cricket; percent=82;"))
        for (p, shown) in [(0.0, 0), (0.004, 0), (0.005, 1), (0.5, 50), (0.994, 99), (0.9999, 99), (1.0, 100)] {
            #expect(CalibratedPercent.shown(p) == shown, "p=\(p)")
        }
    }

    @Test func abstainSendsNoCallWithAClosedSetReason() {
        #expect(message(nil, nil, reason: "below_threshold", source: .microphone) ==
                "class=No call; percent=none; reason=below_threshold; model=pest-sound-m3; source=microphone; not field validated")
        // An error message after the code never travels; an unknown code becomes not_given.
        #expect(message(nil, nil, reason: "model_load_failed: file missing at /x").contains("reason=model_load_failed;"))
        #expect(message(nil, nil, reason: "spray now").contains("reason=not_given;"))
        #expect(message(nil, nil).contains("reason=not_given;"))
    }

    @Test func flaggedCaptureIsAlwaysNoCall() {
        let m = message("Cricket", 0.99, reason: nil, flagged: true, source: .simulated)
        #expect(m == "class=No call; percent=none; reason=capture_integrity_failed; model=pest-sound-m3; source=simulated; not field validated")
    }

    @Test func neverNamedUnknownOrUnsafeNamesAreNotSent() {
        #expect(message("White-tailed deer", 0.9).hasPrefix("class=No call; percent=none; reason=not_given;"))
        #expect(message("Spray now", 0.9).hasPrefix("class=No call;"))
        #expect(message("Cricket", .nan).hasPrefix("class=No call;"))
        #expect(message("Cricket", 1.5).hasPrefix("class=No call;"))
        var unsafe = allowed; unsafe.insert("Cricket; percent=100")
        let m = ListenResultEvent.message(topName: "Cricket; percent=100", probability: 0.9, reason: nil,
                                          integrityFlagged: false, source: .file, allowedNames: unsafe,
                                          neverNames: never, knownReasons: reasons)
        #expect(m.hasPrefix("class=No call;"))
    }

    @Test func modelIDMatchesTheBundledLabels() throws {
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("Models/PestSoundLabels.json")
        let root = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any]
        #expect(root?["model_version"] as? String == ListenResultEvent.modelID)
    }
}
