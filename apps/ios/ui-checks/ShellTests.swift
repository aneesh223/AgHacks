import XCTest

/// Chrome: four tabs, one navigation title per tab, Start on Run only when idle, Stop on every tab
/// while recording, elapsed time and record count advance.
final class ShellTests: QACase {
    func testFourTabsTitlesAndSwitching() {
        launch()
        let buttons = tabBarButtons()
        XCTAssertEqual(buttons.count, 4, "tab bar must have exactly four buttons")
        let ordered = (0..<buttons.count).map { buttons.element(boundBy: $0) }.sorted { $0.frame.minX < $1.frame.minX }
        XCTAssertEqual(ordered.map(\.label), Self.tabs, "tab order left to right")
        for tab in Self.tabs {
            selectTab(tab)
            XCTAssertTrue(tabButton(tab).isSelected, "\(tab) must carry the selected trait")
            for other in Self.tabs where other != tab {
                XCTAssertFalse(tabButton(other).isSelected, "\(other) must not be selected while on \(tab)")
            }
            XCTAssertTrue(tabButton(tab).staticTexts[tab].exists, "caption \(tab) missing")
            XCTAssertEqual(startButton.exists, tab == "Run", "Start capture shows on Run idle only (\(tab))")
            XCTAssertFalse(stopButton.exists, "Stop capture must not show when idle (\(tab))")
            shot("shell-idle-\(tab.lowercased())")
        }
        selectTab("Run"); XCTAssertTrue(app.buttons["Brain"].exists, "Run page content")
        selectTab("Listen"); XCTAssertTrue(app.buttons["Record ambient"].exists, "Listen page content")
        selectTab("Tools"); XCTAssertTrue(app.buttons["scanLaptopCode"].exists, "Tools page content")
    }

    func testInitialTabLaunchArgument() {
        for tab in Self.tabs {
            launch(["--initial-tab", tab.lowercased()])
            XCTAssertTrue(navTitle(Self.titles[tab]!).waitForExistence(timeout: 5), "--initial-tab \(tab.lowercased())")
            XCTAssertTrue(tabButton(tab).isSelected)
        }
        launch(["--initial-tab", "bogus"])
        XCTAssertTrue(navTitle("OpenRover").waitForExistence(timeout: 5), "unknown tab falls back to Run")
    }

    func testStopOnEveryTabWhileRecordingAndCountersAdvance() {
        launch()
        startCapture()
        XCTAssertFalse(startButton.exists, "Start capture must be gone while recording")
        let first = captureCounts()
        XCTAssertNotNil(first, "capture bar counts element missing")
        for tab in Self.tabs {
            selectTab(tab)
            XCTAssertEqual(app.buttons.matching(identifier: "stopCapture").count, 1, "exactly one stopCapture on \(tab)")
            XCTAssertEqual(app.buttons.matching(identifier: "startCapture").count, 0, "no startCapture on \(tab)")
            XCTAssertTrue(stopButton.isHittable, "Stop capture hittable on \(tab)")
            XCTAssertTrue(app.otherElements["Capture"].descendants(matching: .any)["Recording"].exists, "RECORDING pill on \(tab)")
            shot("shell-recording-\(tab.lowercased())")
        }
        sleep(4)
        if let a = first, let b = captureCounts() {
            XCTAssertGreaterThanOrEqual(b.seconds - a.seconds, 3, "elapsed time must advance (\(a) -> \(b))")
            XCTAssertGreaterThan(b.records, a.records, "record count must advance (\(a) -> \(b))")
            print("QA_COUNTS first=\(a) later=\(b)")
        }
        XCTAssertTrue(app.otherElements["Capture"].staticTexts
            .matching(NSPredicate(format: "label MATCHES '[0-9]{2}:[0-9]{2}'")).firstMatch.exists, "visible mm:ss clock")
        stopCapture()
        XCTAssertFalse(startButton.exists, "Start capture must not appear on Tools after stop")
        selectTab("Run")
        XCTAssertTrue(startButton.waitForExistence(timeout: 3) && startButton.isHittable, "Start capture back on Run")
        shot("shell-after-stop-run")
    }

    func testStartOnRunStopOnSense() {
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        XCTAssertFalse(startButton.exists, "no Start on Sense")
        selectTab("Run")
        startCapture()
        selectTab("Sense")
        XCTAssertTrue(stopButton.isHittable, "Stop on Sense")
        shot("shell-recording-sense-lanes")
        stopCapture()
        XCTAssertFalse(startButton.exists, "Start stays on Run only")
        selectTab("Run")
        XCTAssertTrue(startButton.waitForExistence(timeout: 3))
    }
}
