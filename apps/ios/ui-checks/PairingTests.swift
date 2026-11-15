import XCTest

/// Laptop pairing links (`openrover://pair?host=<host>&port=<port>`), delivered with
/// `XCUIApplication.open(_:)`. The end-to-end test runs only when the host started receiver.py and
/// passed its URL as `TEST_RUNNER_QA_RECEIVER_URL`.
final class PairingTests: QACase {
    private var host: XCUIElement { app.textFields["laptopAddress"] }
    private var port: XCUIElement { app.textFields["laptopPort"] }
    private var use: XCUIElement { app.buttons["usePairedLaptop"] }

    /// The port placeholder is "8765", the same as the default value, so only the address maps
    /// its placeholder to blank.
    private func fieldText(_ field: XCUIElement) -> String {
        let v = field.value as? String ?? ""
        return (field.identifier == "laptopAddress" && v == field.placeholderValue) ? "" : v
    }

    /// Reads (host, port) from Tools, then returns to `back`.
    private func laptop(returnTo back: String? = nil) -> (String, String) {
        selectTab("Tools")
        scrollTo(host)
        let pair = (fieldText(host), fieldText(port))
        if let back { selectTab(back) }
        return pair
    }

    private func open(_ link: String) {
        app.open(URL(string: link)!)
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 5))
    }

    override func tearDown() {
        if let app, app.state == .runningForeground {
            if app.buttons["Cancel"].exists { app.buttons["Cancel"].tap() }
            if app.buttons["Close"].exists { app.buttons["Close"].tap() }
            if stopButton.exists { stopButton.tap() }
            // Leave a blank laptop for the next class, without typing into the number pad (in some
            // runs XCUITest never sees the app go idle after that field is tapped, although the
            // app itself is idle; see apps/ios/ui-checks/README.md).
            _ = launch(["--reset-laptop"], waitForTabs: false)
        }
        super.tearDown()
    }

    func testValidLinkCancelConfirmPersistsNoTabChange() {
        launch(["--initial-tab", "listen", "--reset-laptop"])
        selectTab("Listen")
        open("openrover://pair?host=10.1.2.3&port=8799")
        XCTAssertTrue(use.waitForExistence(timeout: 5), "confirmation sheet")
        XCTAssertTrue(app.staticTexts["10.1.2.3, port 8799"].exists, "exact confirmation text")
        XCTAssertTrue(app.buttons["Cancel"].exists, "Cancel")
        XCTAssertEqual(use.label, "Use this laptop")
        shot("pair-confirm")
        app.buttons["Cancel"].tap()
        XCTAssertTrue(waitGone(use, 3), "Cancel closes the sheet")
        XCTAssertTrue(tabButton("Listen").isSelected, "no tab change on cancel")
        let afterCancel = laptop(returnTo: "Listen")
        XCTAssertEqual(afterCancel.0, "", "Cancel applies nothing (host)")
        XCTAssertEqual(afterCancel.1, "8765", "Cancel applies nothing (port)")

        open("openrover://pair?host=10.1.2.3&port=8799")
        XCTAssertTrue(use.waitForExistence(timeout: 5))
        use.tap()
        XCTAssertTrue(waitGone(use, 3))
        XCTAssertTrue(tabButton("Listen").isSelected, "no tab change on confirm")
        XCTAssertTrue(navTitle("Listen").exists)
        let applied = laptop()
        XCTAssertEqual(applied.0, "10.1.2.3"); XCTAssertEqual(applied.1, "8799")
        shot("pair-applied-tools")
        launch(["--initial-tab", "tools"])
        let relaunched = laptop()
        XCTAssertEqual(relaunched.0, "10.1.2.3", "host survives relaunch")
        XCTAssertEqual(relaunched.1, "8799", "port survives relaunch")
        XCTAssertTrue(app.otherElements["Laptop"].descendants(matching: .any)["Laptop set"].exists,
                      "Tools reads SET right after pairing, as the Run pill does")
        selectTab("Run")
        let pill = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Laptop'")).firstMatch
        XCTAssertTrue(pill.exists, "Run laptop pill shows a set laptop: \(pill.label)")
    }

    func testInvalidLinksApplyNothing() {
        launch(["--initial-tab", "tools", "--reset-laptop"])
        let bad = ["openrover://unpair?host=10.1.2.3&port=8799",
                   "openrover://pair?host=10.1.2.3&port=0",
                   "openrover://pair?host=10.1.2.3/evil&port=8799",
                   "openrover://pair?host=10.1.2.3",
                   "openrover://pair?host=10.1.2.3&port=8799&host=10.9.9.9",
                   "openrover://pair?host=999.1.2.3&port=8799"]
        for (i, link) in bad.enumerated() {
            open(link)
            let sentence = app.buttons["Close"]
            XCTAssertTrue(sentence.waitForExistence(timeout: 5), "invalid sheet (Close) for \(link)")
            if i == 0 { print("QA_INVALID_TEXTS \(app.staticTexts.allElementsBoundByIndex.map(\.label))") }
            XCTAssertFalse(use.exists, "no Use this laptop for \(link)")
            if i == 0 { shot("pair-invalid") }
            app.buttons["Close"].tap()
            XCTAssertTrue(waitGone(sentence, 3), "Close dismisses (\(link))")
            let now = laptop()
            XCTAssertEqual(now.0, "", "nothing applied by \(link)")
            XCTAssertEqual(now.1, "8765", "nothing applied by \(link)")
        }
    }

    func testRecordingBlocksPairingThenWorksAfterStop() {
        launch(["--reset-laptop"])
        selectTab("Run")
        startCapture()
        open("openrover://pair?host=10.1.2.3&port=8799")
        let notice = app.buttons["Cancel"]
        XCTAssertTrue(notice.waitForExistence(timeout: 5), "confirmation sheet while recording")
        print("QA_PAIR_RECORDING_TEXTS \(app.staticTexts.allElementsBoundByIndex.map(\.label))")
        XCTAssertFalse(use.exists, "no Use this laptop while recording")
        shot("pair-while-recording")
        app.buttons["Cancel"].tap()
        XCTAssertTrue(waitGone(notice, 3))
        XCTAssertTrue(stopButton.exists, "still recording")
        stopCapture()
        let unchanged = laptop(returnTo: "Run")
        XCTAssertEqual(unchanged.0, ""); XCTAssertEqual(unchanged.1, "8765")
        open("openrover://pair?host=10.1.2.3&port=8799")
        XCTAssertTrue(use.waitForExistence(timeout: 5), "same link works after stop")
        use.tap()
        let applied = laptop()
        XCTAssertEqual(applied.0, "10.1.2.3"); XCTAssertEqual(applied.1, "8799")
    }

    func testScannerSheetNotAvailableInSimulator() {
        launch(["--initial-tab", "tools"])
        let scan = app.buttons["scanLaptopCode"]
        XCTAssertTrue(scrollTo(scan))
        XCTAssertEqual(scan.label, "Scan laptop code")
        scan.tap()
        let notice = app.buttons["Cancel"]
        XCTAssertTrue(notice.waitForExistence(timeout: 5), "scanner sheet")
        let texts = app.staticTexts.allElementsBoundByIndex.map(\.label)
        print("QA_SCANNER_TEXTS \(texts)")
        XCTAssertTrue(texts.contains { $0.lowercased().contains("scanner") || $0.lowercased().contains("scanning") }, "not-available notice")
        shot("pair-scanner-sim")
        app.buttons["Cancel"].tap()
        XCTAssertTrue(waitGone(notice, 3), "scanner closes")
        XCTAssertTrue(navTitle("Tools").exists)
    }

    func testEndToEndWithRealReceiver() throws {
        guard let link = ProcessInfo.processInfo.environment["QA_RECEIVER_URL"], !link.isEmpty else {
            throw XCTSkip("set TEST_RUNNER_QA_RECEIVER_URL to the receiver's Pairing URL")
        }
        launch(["--reset-laptop"])
        selectTab("Run")
        open(link)
        XCTAssertTrue(use.waitForExistence(timeout: 5), "confirmation for \(link)")
        shot("e2e-confirm")
        use.tap()
        XCTAssertTrue(waitGone(use, 3))
        startCapture()
        // A local network permission prompt would come from springboard.
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let allow = springboard.buttons["Allow"]
        if allow.waitForExistence(timeout: 3) { print("QA_E2E local network prompt shown; tapping Allow"); allow.tap() }
        let connected = anyElement(label: "Laptop connected")
        let ok = connected.waitForExistence(timeout: 15)
        let pill = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Laptop'")).firstMatch
        print("QA_E2E pill=\(pill.exists ? pill.label : "none") connected=\(ok)")
        shot("e2e-run-recording")
        sleep(5)
        selectTab("Tools")
        let diag = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Diagnostics'")).firstMatch
        scrollTo(diag); diag.tap()
        let sent = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Messages sent'")).firstMatch
        scrollTo(sent)
        print("QA_E2E \(sent.label)")
        scrollToTop()
        let errors = app.otherElements["Laptop"].descendants(matching: .any).allElementsBoundByIndex.map(\.label).filter { !$0.isEmpty }
        print("QA_E2E laptop card texts=\(errors)")
        shot("e2e-tools")
        selectTab("Run")
        let counts = captureCounts()
        print("QA_E2E counts=\(String(describing: counts))")
        stopCapture()
        XCTAssertTrue(ok, "Run pill must read LAPTOP CONNECTED with the real receiver")
    }
}
