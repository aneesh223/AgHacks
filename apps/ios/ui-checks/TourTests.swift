import XCTest

/// One pass over every screen and state, for the appearance matrix. The host script sets the
/// simulator appearance, text size and contrast (`run_matrix.sh`) and names the variant with
/// `TEST_RUNNER_QA_VARIANT`. At each screen this checks geometry (nothing off the sides, tab
/// captions inside their tabs, main controls reachable) and runs the clipped-text audit.
final class TourTests: QACase {
    func checkGeometry(_ name: String) {
        let width = app.windows.firstMatch.frame.width
        for q in [app.staticTexts, app.buttons] {
            for i in 0..<q.count {
                let e = q.element(boundBy: i)
                guard e.exists else { continue }
                let f = e.frame
                if f.width == 0 { continue }
                if f.minX < -0.5 || f.maxX > width + 0.5 {
                    XCTFail("\(name): '\(e.label.prefix(60))' runs off the side: \(f)")
                }
            }
        }
        if tabBar().exists {
            for tab in Self.tabs {
                let b = tabButton(tab), caption = b.staticTexts[tab]
                if caption.exists, !b.frame.insetBy(dx: -0.5, dy: -0.5).contains(caption.frame) {
                    XCTFail("\(name): tab caption \(tab) \(caption.frame) outside its tab \(b.frame)")
                }
            }
        }
    }

    func clipAudit(_ name: String) {
        var issues: [String] = []
        do {
            try app.performAccessibilityAudit(for: [.textClipped, .dynamicType]) { issue in
                let el = issue.element.map { "'\($0.label.prefix(80))' \($0.frame)" } ?? "no element"
                issues.append("\(issue.compactDescription): \(el)")
                return true
            }
        } catch { issues.append("audit threw: \(error)") }
        for i in issues { print("QA_CLIP \(variant) \(name) \(i)") }
        XCTAssertTrue(issues.isEmpty, "\(name) [\(variant)]: \(issues.count) clipped or dynamic type issue(s)")
    }

    /// Screenshots the page top, then every scroll step to the bottom.
    private func capturePage(_ name: String, maxSteps: Int = 10) {
        scrollToTop()
        checkGeometry(name)
        clipAudit(name)
        shot("\(name)-0")
        var previous = app.scrollViews.firstMatch.descendants(matching: .staticText).firstMatch.frame
        for step in 1...maxSteps {
            scrollDown()
            let now = app.scrollViews.firstMatch.descendants(matching: .staticText).firstMatch.frame
            if abs(now.minY - previous.minY) < 2 { break }
            previous = now
            checkGeometry("\(name)-\(step)")
            clipAudit("\(name)-\(step)")
            shot("\(name)-\(step)")
        }
    }

    func testTour() {
        launch()
        capturePage("tour-run-idle")
        startCapture()
        capturePage("tour-run-recording")
        XCTAssertTrue(stopButton.isHittable, "Stop hittable")
        for tab in ["Sense", "Listen", "Tools"] {
            selectTab(tab)
            XCTAssertTrue(stopButton.isHittable, "Stop hittable on \(tab)")
            capturePage("tour-\(tab.lowercased())-recording")
        }
        stopCapture()
        selectTab("Sense"); capturePage("tour-sense-nolidar")
        selectTab("Listen"); capturePage("tour-listen-idle")
        selectTab("Tools")
        for row in ["This phone", "Diagnostics", "Rehearsal faults", "About"] {
            let b = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", row)).firstMatch
            if scrollTo(b) { b.tap() }
        }
        capturePage("tour-tools-expanded", maxSteps: 20)
        XCTAssertTrue(scrollTo(app.switches["Fail LiDAR"]), "faults reachable")

        launch(["--initial-tab", "sense", "--simulated-lanes"])
        let details = app.buttons["Details"]
        if scrollTo(details) { details.tap() }
        capturePage("tour-sense-lanes")
        XCTAssertTrue(scrollTo(app.buttons["Increment"]), "camera height stepper reachable")
        launch(["--initial-tab", "sense", "--simulated-lanes", "--auto-start-capture"])
        XCTAssertTrue(stopButton.waitForExistence(timeout: 8))
        capturePage("tour-sense-lanes-recording")
        stopCapture()

        launch(["--initial-tab", "listen", "--simulated-audio", "confident"])
        capturePage("tour-listen-confident")
        XCTAssertTrue(scrollTo(app.buttons["Explain with assistant"]), "Explain reachable")
        launch(["--initial-tab", "listen", "--simulated-audio", "unsaved"])
        capturePage("tour-listen-unsaved")
        app.buttons["discardRecording"].tap()
        if app.buttons.matching(identifier: "confirmDiscardRecording").firstMatch.waitForExistence(timeout: 3) {
            clipAudit("tour-listen-discard-dialog"); shot("tour-listen-discard-dialog")
        }
        launch(["--initial-tab", "listen", "--simulated-audio", "abstained"])
        capturePage("tour-listen-abstained")
        XCTAssertTrue(scrollTo(app.buttons["Explain with assistant"]), "Explain reachable")
        app.buttons["Explain with assistant"].tap()
        XCTAssertTrue(app.navigationBars["Local assistant"].waitForExistence(timeout: 5))
        capturePage("tour-assistant")
        XCTAssertTrue(scrollTo(app.buttons["Load model"]), "Load model reachable")
    }

    /// The three pairing sheets, which nobody had seen on screen.
    func testPairingSheets() {
        launch(["--initial-tab", "tools"])
        app.open(URL(string: "openrover://pair?host=192.168.1.20&port=8765")!)
        XCTAssertTrue(app.buttons["usePairedLaptop"].waitForExistence(timeout: 5), "confirm sheet")
        checkGeometry("pair-confirm"); clipAudit("pair-confirm"); shot("tour-pair-confirm")
        XCTAssertTrue(app.buttons["usePairedLaptop"].isHittable && app.buttons["Cancel"].isHittable, "sheet buttons reachable")
        app.buttons["Cancel"].tap()
        app.open(URL(string: "openrover://pair?host=192.168.1.20")!)
        XCTAssertTrue(app.buttons["Close"].waitForExistence(timeout: 5), "invalid sheet")
        checkGeometry("pair-invalid"); clipAudit("pair-invalid"); shot("tour-pair-invalid")
        app.buttons["Close"].tap()
        let scan = app.buttons["scanLaptopCode"]
        XCTAssertTrue(scrollTo(scan))
        scan.tap()
        XCTAssertTrue(app.buttons["Cancel"].waitForExistence(timeout: 5), "scanner sheet")
        checkGeometry("pair-scanner"); clipAudit("pair-scanner"); shot("tour-pair-scanner")
        app.buttons["Cancel"].tap()
        startCapture_fromTools()
    }

    /// Recording variant of the confirm sheet.
    private func startCapture_fromTools() {
        selectTab("Run")
        startCapture()
        app.open(URL(string: "openrover://pair?host=192.168.1.20&port=8765")!)
        XCTAssertTrue(app.buttons["Cancel"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["usePairedLaptop"].exists, "no Use this laptop while recording")
        checkGeometry("pair-recording"); clipAudit("pair-recording"); shot("tour-pair-recording")
        app.buttons["Cancel"].tap()
        stopCapture()
    }
}
