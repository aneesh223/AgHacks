import XCTest

/// Spec 4.5: Listen is a page; idle, SIMULATED confident and abstained fixtures, assistant guard.
/// Never taps Record ambient, Capture chirp or Load model (no microphone or model in the simulator).
final class ListenTests: QACase {
    private var explain: XCUIElement { app.buttons["Explain with assistant"] }

    func testIdle() {
        launch(["--initial-tab", "listen"])
        XCTAssertTrue(navTitle("Listen").waitForExistence(timeout: 5))
        XCTAssertEqual(app.sheets.count, 0, "Listen is a page, not a sheet")
        let ambient = app.buttons["Record ambient"], chirp = app.buttons["Capture chirp"]
        XCTAssertTrue(ambient.exists && ambient.isEnabled, "Record ambient present and enabled")
        XCTAssertTrue(chirp.exists && chirp.isEnabled, "Capture chirp present and enabled")
        XCTAssertFalse(explain.exists, "no Explain before any result")
        XCTAssertFalse(app.buttons["retrySave"].exists, "no Retry save without unsaved audio")
        XCTAssertFalse(startButton.exists, "no Start capture on Listen")
        shot("listen-idle")
    }

    func testConfidentFixture() {
        launch(["--initial-tab", "listen", "--simulated-audio", "confident"])
        XCTAssertTrue(explain.waitForExistence(timeout: 5), "Explain with assistant")
        XCTAssertTrue(anyElement(label: "Simulated").exists, "SIMULATED tag on fixture")
        // Rows in rank order; the score is spoken as a percent, never printed (design decision:
        // a printed number reads as a field-validated probability).
        for row in ["Insect activity, 82 percent, not field validated", "Wind, 11 percent, not field validated",
                    "Bird, 4 percent, not field validated"] {
            XCTAssertTrue(anyElement(label: row).exists, "ranked row '\(row)'")
        }
        let printed = app.staticTexts.matching(NSPredicate(
            format: "label MATCHES %@", "^\\s*[0-9]+([.,][0-9]+)?\\s*%?\\s*$")).allElementsBoundByIndex.map(\.label)
        XCTAssertTrue(printed.isEmpty, "no static text prints a score: \(printed)")
        for score in ["0.82", "0.11", "0.04", "82%", "11%", "4%"] {
            XCTAssertFalse(app.staticTexts.matching(NSPredicate(format: "label == %@", score)).firstMatch.exists,
                           "score \(score) not printed")
        }
        // The result is the largest text on the page (30 pt, DESIGN bound) and larger than a button label.
        let top = app.staticTexts["Insect activity"].frame.height
        let button = app.buttons["Record ambient"].staticTexts["Record ambient"].frame.height
        print("QA_LISTEN_TOP class=\(top) button=\(button)")
        XCTAssertGreaterThanOrEqual(top, 30, "top class name is the tab's verdict")
        XCTAssertGreaterThan(top, button, "top class name larger than a button label")
        XCTAssertTrue(explain.isEnabled, "Explain enabled when idle")
        scrollTo(explain)
        shot("listen-confident")
    }

    func testAbstainedFixture() {
        launch(["--initial-tab", "listen", "--simulated-audio", "abstained"])
        XCTAssertTrue(explain.waitForExistence(timeout: 5))
        XCTAssertTrue(anyElement(label: "Simulated").exists, "SIMULATED tag on fixture")
        XCTAssertFalse(app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Rank '")).firstMatch.exists,
                       "no ranked rows when the model abstained")
        let texts = app.otherElements["Result"].staticTexts.allElementsBoundByIndex.map(\.label)
        print("QA_ABSTAIN_TEXTS \(texts)")
        XCTAssertGreaterThanOrEqual(app.staticTexts["No call"].frame.height, 30, "No call carries the weight of a named class")
        XCTAssertTrue(explain.isEnabled)
        shot("listen-abstained")
    }

    func testUnsavedDiscardCancelAndConfirm() {
        launch(["--initial-tab", "listen", "--simulated-audio", "unsaved"])
        let retry = app.buttons["retrySave"], discard = app.buttons["discardRecording"]
        XCTAssertTrue(retry.waitForExistence(timeout: 5), "Retry save")
        XCTAssertTrue(discard.exists, "Discard recording")
        XCTAssertTrue(anyElement(label: "Simulated").exists, "SIMULATED tag on the unsaved fixture")
        let ambient = app.buttons["Record ambient"]
        XCTAssertFalse(ambient.exists && ambient.isEnabled, "recording blocked while audio is unsaved")
        shot("listen-unsaved")
        discard.tap()
        let confirm = app.buttons.matching(identifier: "confirmDiscardRecording").firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 3), "confirmation dialog")
        let cancel = app.buttons.matching(NSPredicate(format: "label == 'Cancel'")).firstMatch
        print("QA_DISCARD confirm=\(app.buttons.matching(identifier: "confirmDiscardRecording").count) cancel=\(cancel.exists) label=\(confirm.label)")
        shot("listen-unsaved-dialog")
        XCTAssertTrue(cancel.exists, "the dialog must offer a visible Cancel")
        if cancel.exists { cancel.tap() } else { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.12)).tap() }
        XCTAssertTrue(waitGone(confirm, 3), "dialog closes without discarding")
        XCTAssertTrue(retry.exists && discard.exists, "cancel keeps the unsaved state")
        discard.tap()
        XCTAssertTrue(confirm.waitForExistence(timeout: 3))
        confirm.tap()
        XCTAssertTrue(waitGone(retry, 3), "Retry save gone after discard")
        XCTAssertFalse(discard.exists, "Discard gone after discard")
        XCTAssertTrue(ambient.waitForExistence(timeout: 3) && ambient.isEnabled, "Record ambient back and enabled")
        XCTAssertTrue(app.buttons["Capture chirp"].isEnabled, "Capture chirp enabled")
        shot("listen-unsaved-discarded")
    }

    func testExplainDisabledWhileRecordingAndPushWhenIdle() {
        launch(["--initial-tab", "listen", "--simulated-audio", "confident", "--auto-start-capture"])
        XCTAssertTrue(stopButton.waitForExistence(timeout: 8), "auto start capture")
        // The line the operator waits for sits under the result, above the capture bar, unscrolled.
        let note = app.descendants(matching: .any)["listenLaptopNote"]
        XCTAssertTrue(note.waitForExistence(timeout: 5), "laptop note on the result card")
        XCTAssertTrue(fullyVisible(note), "laptop note visible without scrolling: \(note.frame)")
        XCTAssertLessThanOrEqual(note.frame.maxY, explain.frame.minY, "laptop note reads above Explain")
        XCTAssertTrue(scrollTo(explain))
        XCTAssertFalse(explain.isEnabled, "Explain disabled while recording")
        let after = app.staticTexts["Available after the capture stops."]
        XCTAssertTrue(after.exists, "the note under a disabled Explain says when, not an order")
        explain.tap()
        XCTAssertFalse(app.navigationBars["Local assistant"].waitForExistence(timeout: 2), "disabled Explain must not push")
        print("QA_LISTEN_REC_WHILE_CAPTURE ambient=\(app.buttons["Record ambient"].isEnabled) chirp=\(app.buttons["Capture chirp"].isEnabled)")
        shot("listen-confident-while-recording")
        stopCapture()
        XCTAssertTrue(waitFor(explain, "enabled == true", 3), "Explain re-enabled after stop")
        XCTAssertFalse(after.exists, "note gone once the capture stopped")
        explain.tap()
        let bar = app.navigationBars["Local assistant"]
        XCTAssertTrue(bar.waitForExistence(timeout: 5), "assistant pushed")
        XCTAssertFalse(tabBar().exists, "pushed page draws no tab bar")
        let back = bar.buttons.firstMatch
        XCTAssertTrue(back.exists && back.isHittable, "back button")
        XCTAssertTrue(app.buttons["Load model"].exists && app.buttons["Load model"].isEnabled, "Load model present, enabled")
        let observation = app.descendants(matching: .any)["assistantObservation"]
        print("QA_LISTEN_OBSERVATION \((observation.label).prefix(200))")
        shot("listen-assistant-pushed")
        back.tap()
        XCTAssertTrue(navTitle("Listen").waitForExistence(timeout: 5), "back returns to Listen")
        XCTAssertTrue(tabBar().exists && tabButton("Listen").isSelected)
        XCTAssertTrue(explain.exists, "result still shown after back")
    }

    // MARK: --classify-file (simulator only, real classifier on a real file)

    /// Folder written by `apps/ios/ui-checks/make_audio_inputs.py`, passed to the runner as
    /// `TEST_RUNNER_QA_AUDIO_INPUTS`. Without it the file-input test is skipped.
    static var inputs: String? {
        guard let dir = ProcessInfo.processInfo.environment["QA_AUDIO_INPUTS"], !dir.isEmpty else { return nil }
        return dir.hasSuffix("/") ? dir : dir + "/"
    }

    /// Runs the classifier on one file and returns the result card's texts.
    @discardableResult
    private func classify(_ file: String, extra: [String] = []) -> [String] {
        launch(["--initial-tab", "listen", "--classify-file", (Self.inputs ?? "") + file] + extra)
        let fileTag = app.descendants(matching: .any)["From an audio file in the simulator, not the microphone"]
        XCTAssertTrue(fileTag.waitForExistence(timeout: 60), "FILE tag for \(file)")
        // A class row is spoken as "<name>, <N> percent, not field validated".
        let rows = app.descendants(matching: .any)
            .matching(NSPredicate(format: "label ENDSWITH ' percent, not field validated'"))
            .allElementsBoundByIndex.map(\.label)
        let texts = app.otherElements["Result"].descendants(matching: .any).allElementsBoundByIndex
            .map(\.label).filter { !$0.isEmpty }
        print("QA_CLASSIFY \(file) rows=\(rows) texts=\(texts)")
        for r in rows {
            XCTAssertFalse(r.lowercased().contains("deer") || r.lowercased().contains("boar"), "never-named class shown: \(r)")
        }
        shot("listen-classify-\(file.replacingOccurrences(of: ".wav", with: ""))")
        return rows
    }

    func testClassifyAnimalNoiseSilence() throws {
        guard Self.inputs != nil else {
            throw XCTSkip("run make_audio_inputs.py and set TEST_RUNNER_QA_AUDIO_INPUTS to its folder")
        }
        let cricket = classify("cricket_16k.wav")
        XCTAssertTrue(cricket.first?.lowercased().hasPrefix("cricket") == true, "cricket clip names cricket first: \(cricket)")
        let explainButton = explain
        XCTAssertTrue(explainButton.waitForExistence(timeout: 5) && explainButton.isEnabled, "Explain after a file result")
        explainButton.tap()
        XCTAssertTrue(app.navigationBars["Local assistant"].waitForExistence(timeout: 5), "assistant pushed")
        let observation = app.descendants(matching: .any)["assistantObservation"]
        XCTAssertTrue(observation.waitForExistence(timeout: 3), "handed observation")
        print("QA_CLASSIFY_OBSERVATION \(observation.label.prefix(400))")
        XCTAssertFalse(observation.label.isEmpty, "observation not empty")
        shot("listen-classify-cricket-assistant")
        app.navigationBars["Local assistant"].buttons.firstMatch.tap()
        let noise = classify("white_noise_48k.wav")
        let silence = classify("silence_48k.wav")
        print("QA_CLASSIFY_SUMMARY noise_rows=\(noise.count) silence_rows=\(silence.count)")
        XCTAssertTrue(silence.isEmpty, "silence must not produce a ranked class: \(silence)")
    }

    /// Without a running capture and a connected laptop nothing is sent, and the card says so.
    func testListenResultNotSentWithoutLaptop() {
        launch(["--initial-tab", "listen", "--simulated-audio", "confident"])
        let note = app.descendants(matching: .any)["listenLaptopNote"]
        XCTAssertTrue(note.waitForExistence(timeout: 5), "laptop caption on the result card")
        XCTAssertEqual(note.label, "Not sent: laptop not connected")
        shot("listen-not-sent")
    }

    /// The caption must be true. A listener that accepts TCP but never answers the WebSocket
    /// handshake makes the link read "connected" while nothing can be delivered, so the queued
    /// event never completes: the card may say "Sending to laptop" or "Not sent", never "Sent".
    func testListenResultUndeliveredIsNotReportedSent() throws {
        guard let inputs = Self.inputs else {
            throw XCTSkip("run make_audio_inputs.py and set TEST_RUNNER_QA_AUDIO_INPUTS to its folder")
        }
        let (fd, port) = try silentListener()
        defer { close(fd) }
        launch(["--initial-tab", "listen", "--auto-start-capture", "--classify-file", inputs + "cricket_16k.wav",
                "-pocketnav.server_host", "127.0.0.1", "-pocketnav.server_port", String(port)])
        let note = app.descendants(matching: .any)["listenLaptopNote"]
        XCTAssertTrue(note.waitForExistence(timeout: 60), "laptop caption on the result card")
        // Watch it for 10 s (DESIGN): it must never claim delivery.
        let end = Date().addingTimeInterval(10)
        var seen = Set<String>()
        while Date() < end {
            if note.exists { seen.insert(note.label) }
            usleep(250_000)
        }
        print("QA_UNDELIVERED captions=\(seen)")
        XCTAssertFalse(seen.contains("Sent to laptop"), "an undelivered event must not read as sent: \(seen)")
        XCTAssertTrue(seen.isSubset(of: ["Sending to laptop", "Not sent: laptop not connected"]), "\(seen)")
        shot("listen-send-undelivered")
        stopCapture()
    }

    /// A TCP listener on 127.0.0.1 that never accepts: the kernel completes the TCP handshake from
    /// the backlog, the WebSocket upgrade is never answered.
    private func silentListener() throws -> (Int32, UInt16) {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { throw XCTSkip("no socket") }
        var addr = sockaddr_in()
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_addr.s_addr = inet_addr("127.0.0.1")
        addr.sin_port = 0
        var len = socklen_t(MemoryLayout<sockaddr_in>.size)
        let bound = withUnsafePointer(to: &addr) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, len) } }
        guard bound == 0, listen(fd, 8) == 0 else { close(fd); throw XCTSkip("could not listen") }
        _ = withUnsafeMutablePointer(to: &addr) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { getsockname(fd, $0, &len) } }
        return (fd, UInt16(bigEndian: addr.sin_port))
    }

    /// End to end against the real receiver: a capture runs, the committed cricket fixture is
    /// classified through --classify-file, and the receiver's run file holds exactly one
    /// listen_result event naming the class. Needs TEST_RUNNER_QA_RECEIVER_PORT (receiver.py
    /// listening on this Mac), TEST_RUNNER_QA_RECEIVER_DIR (its --out folder) and the audio inputs.
    func testListenResultReachesLaptop() throws {
        let env = ProcessInfo.processInfo.environment
        guard let port = env["QA_RECEIVER_PORT"], !port.isEmpty, let dir = env["QA_RECEIVER_DIR"], !dir.isEmpty,
              let inputs = Self.inputs else {
            throw XCTSkip("set TEST_RUNNER_QA_RECEIVER_PORT, TEST_RUNNER_QA_RECEIVER_DIR and TEST_RUNNER_QA_AUDIO_INPUTS")
        }
        let before = Set((try? FileManager.default.contentsOfDirectory(atPath: dir)) ?? [])
        // Argument-domain defaults point the app at the receiver without typing into the fields.
        launch(["--initial-tab", "listen", "--auto-start-capture", "--classify-file", inputs + "cricket_16k.wav",
                "-pocketnav.server_host", "127.0.0.1", "-pocketnav.server_port", port])
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        if springboard.buttons["Allow"].waitForExistence(timeout: 3) { springboard.buttons["Allow"].tap() }
        let note = app.descendants(matching: .any)["listenLaptopNote"]
        XCTAssertTrue(note.waitForExistence(timeout: 60), "laptop caption on the result card")
        XCTAssertEqual(note.label, "Sent to laptop")
        shot("listen-sent")
        stopCapture()
        // The receiver writes one JSONL file per run; find this run's file and its listen_result lines.
        let files = ((try? FileManager.default.contentsOfDirectory(atPath: dir)) ?? [])
            .filter { $0.hasSuffix(".jsonl") && !before.contains($0) }
        XCTAssertEqual(files.count, 1, "one new run file: \(files)")
        let text = files.first.flatMap { try? String(contentsOfFile: (dir as NSString).appendingPathComponent($0), encoding: .utf8) } ?? ""
        let events = text.split(separator: "\n").filter { $0.contains("\"name\":\"listen_result\"") }
        print("QA_LISTEN_EVENT \(events)")
        XCTAssertEqual(events.count, 1, "exactly one listen_result event")
        let line = String(events.first ?? "")
        XCTAssertTrue(line.lowercased().contains("class=cricket"), "names the cricket class: \(line)")
        XCTAssertFalse(line.contains("percent=100"), "calibrated percent capped at 99: \(line)")
        XCTAssertTrue(line.contains("model=pest-sound-m3; source=file; not field validated"), "model, source and caveat: \(line)")
    }

    func testOpenAssistantArgument() throws {
        guard let inputs = Self.inputs else {
            throw XCTSkip("run make_audio_inputs.py and set TEST_RUNNER_QA_AUDIO_INPUTS to its folder")
        }
        launch(["--initial-tab", "listen", "--classify-file", inputs + "cricket_16k.wav", "--open-assistant"], waitForTabs: false)
        let bar = app.navigationBars["Local assistant"]
        XCTAssertTrue(bar.waitForExistence(timeout: 60), "--open-assistant pushes the assistant once a result exists")
        print("QA_OPEN_ASSISTANT \(app.descendants(matching: .any)["assistantObservation"].label.prefix(300))")
        shot("listen-open-assistant")
        bar.buttons.firstMatch.tap()
        XCTAssertTrue(navTitle("Listen").waitForExistence(timeout: 5), "back to Listen")
        sleep(1)
        XCTAssertFalse(bar.exists, "assistant pushed once")
    }
}
