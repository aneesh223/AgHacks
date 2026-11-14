import XCTest

/// Writes the accessibility tree of each main state to the log (debugging aid, always passes).
final class ExploreTests: QACase {
    private func dump(_ name: String) {
        // Compact: one line per element with type, label, identifier, value.
        let all = app.descendants(matching: .any).allElementsBoundByIndex
        var lines: [String] = []
        for e in all where e.exists {
            let l = e.label, i = e.identifier, v = (e.value as? String) ?? ""
            if l.isEmpty && i.isEmpty && v.isEmpty { continue }
            lines.append("\(e.elementType.rawValue)|\(l)|\(i)|\(v)|\(Int(e.frame.minY))h\(Int(e.frame.height))w\(Int(e.frame.width))")
        }
        print("QA_TREE_BEGIN \(name)\n" + lines.joined(separator: "\n") + "\nQA_TREE_END")
        shot("explore-\(name)")
    }

    func testDumpTree() {
        launch(); dump("run-idle")
        startCapture(); sleep(1); dump("run-recording")
        tabButton("Tools").tap(); sleep(1); dump("tools-recording")
        stopCapture()
        launch(["--initial-tab", "sense"]); dump("sense-nolidar")
        launch(["--initial-tab", "sense", "--simulated-lanes"]); dump("sense-lanes")
        launch(["--initial-tab", "listen"]); dump("listen-idle")
        launch(["--initial-tab", "listen", "--simulated-audio", "confident"]); dump("listen-confident")
        launch(["--initial-tab", "listen", "--simulated-audio", "abstained"]); dump("listen-abstained")
        launch(["--initial-tab", "listen", "--simulated-audio", "unsaved"]); dump("listen-unsaved")
        launch(["--initial-tab", "tools"]); dump("tools-idle")
        for row in ["This phone", "Diagnostics", "Rehearsal faults", "About"] {
            let b = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", row)).firstMatch
            if b.exists { scrollTo(b); b.tap() }
        }
        dump("tools-expanded")
    }
}
