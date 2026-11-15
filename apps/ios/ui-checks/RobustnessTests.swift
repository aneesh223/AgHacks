import XCTest

/// Lifecycle and stress: background and foreground, relaunch while recording, rotation, rapid tab
/// switching, ten rapid start and stop cycles. A crash shows as the app leaving the foreground.
final class RobustnessTests: QACase {
    private func assertAlive(_ context: String, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertEqual(app.state, .runningForeground, "app not in foreground after \(context)", file: file, line: line)
    }

    /// The Run pill tells the truth about the laptop link (needs link_schedule.py running on the Mac
    /// with the same port, TEST_RUNNER_QA_LINK_PORT). Receiver down for 10 s after Start: never
    /// "Laptop connected". Receiver up: connected within about 3 s. Receiver killed for 10 s:
    /// not connected during the gap, connected again after it.
    func testLaptopLinkTellsTheTruth() throws {
        guard let port = ProcessInfo.processInfo.environment["QA_LINK_PORT"], !port.isEmpty else {
            throw XCTSkip("start link_schedule.py and set TEST_RUNNER_QA_LINK_PORT")
        }
        launch(["--initial-tab", "run", "--auto-start-capture",
                "-pocketnav.server_host", "127.0.0.1", "-pocketnav.server_port", port])
        XCTAssertTrue(stopButton.waitForExistence(timeout: 10), "capture started")
        // Align with the schedule: the capture's own elapsed time (capture bar), not the test's
        // clock, which starts a few seconds late.
        let t0 = Date().addingTimeInterval(-Double(captureCounts()?.seconds ?? 0))
        let pill = app.buttons["laptopPill"]
        func label() -> String { pill.exists ? pill.label : "none" }
        func elapsed() -> Double { Date().timeIntervalSince(t0) }
        func waitFor(_ want: Bool, until limit: Double) -> Double? {
            while elapsed() < limit {
                if (label() == "Laptop connected") == want { return elapsed() }
                usleep(200_000)
            }
            return nil
        }
        // 1. Receiver down until about 10 s: sample to 9 s, never connected.
        var early = Set<String>()
        while elapsed() < 9 { early.insert(label()); usleep(200_000) }
        XCTAssertFalse(early.isEmpty, "the pill was sampled while the receiver was down")
        XCTAssertFalse(early.contains("Laptop connected"), "receiver down must not read connected: \(early)")
        // 2. Receiver up at about 10 s: connected by about 13 s (3 s, DESIGN) plus slack.
        let up = waitFor(true, until: 14)
        // 3. Killed at about 20 s: not connected during the gap (by 27 s at the latest).
        _ = waitFor(true, until: 20)
        let gap = waitFor(false, until: 28)
        // 4. Restarted at about 30 s: connected again by about 34 s.
        let back = waitFor(true, until: 35)
        print("QA_LINK early=\(early) connected_at=\(String(describing: up)) gap_at=\(String(describing: gap)) back_at=\(String(describing: back))")
        shot("run-link-after-restart")
        XCTAssertNotNil(up, "connected after the receiver came up")
        XCTAssertNotNil(gap, "not connected while the receiver was down")
        XCTAssertNotNil(back, "connected again after the restart")
        while elapsed() < 38 { usleep(200_000) }
        stopCapture()
    }

    func testBackgroundAndForegroundWhileRecording() {
        launch()
        startCapture()
        let before = captureCounts()
        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 5) || app.state == .runningBackgroundSuspended,
                      "app went to background")
        sleep(3)
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 5))
        XCTAssertTrue(stopButton.waitForExistence(timeout: 3), "still recording after foreground")
        let after = captureCounts()
        print("QA_BG before=\(String(describing: before)) after=\(String(describing: after))")
        if let a = before, let b = after {
            XCTAssertGreaterThanOrEqual(b.seconds - a.seconds, 3, "wall clock elapsed survives background")
        }
        shot("robust-after-foreground")
        stopCapture()
        assertAlive("background cycle")
    }

    func testRelaunchDuringRecording() {
        launch()
        startCapture()
        sleep(2)
        app.terminate()
        XCTAssertTrue(app.wait(for: .notRunning, timeout: 5))
        launch()
        XCTAssertTrue(startButton.waitForExistence(timeout: 5), "fresh launch is idle with Start capture")
        XCTAssertFalse(stopButton.exists, "no stale Stop capture after relaunch")
        XCTAssertTrue(app.buttons["Brain"].isEnabled, "role unlocked after relaunch")
        shot("robust-relaunch-idle")
        // A new capture works after the interrupted one.
        startCapture()
        stopCapture()
        assertAlive("relaunch")
    }

    func testRotation() {
        launch()
        let portrait = app.windows.firstMatch.frame
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(2)
        let landscape = app.windows.firstMatch.frame
        print("QA_ROTATE portrait=\(portrait) landscape=\(landscape)")
        let rotated = landscape.width > landscape.height
        shot("robust-landscape-run-idle")
        if rotated {
            XCTAssertTrue(startButton.exists, "Start capture exists in landscape")
            XCTAssertTrue(startButton.isHittable, "Start capture hittable in landscape")
            XCTAssertTrue(tabBar().exists && tabButton("Tools").isHittable, "tab bar usable in landscape")
            startCapture()
            for tab in Self.tabs {
                tabButton(tab).tap()
                XCTAssertTrue(stopButton.isHittable, "Stop capture hittable in landscape on \(tab)")
                shot("robust-landscape-recording-\(tab.lowercased())")
            }
            // Any part of the page reachable? Measure visible page height.
            print("QA_ROTATE page area top=\(pageTop()) bottom=\(pageBottom())")
            stopCapture()
            selectTab("Tools")
            scrollTo(app.textFields["Laptop address, optional"])
            shot("robust-landscape-tools")
        }
        XCUIDevice.shared.orientation = .portrait
        sleep(1)
        assertAlive("rotation")
        XCTAssertTrue(app.windows.firstMatch.frame.height > app.windows.firstMatch.frame.width, "back to portrait")
    }

    func testRapidTabSwitching() {
        launch()
        let sequence = (0..<40).map { Self.tabs[($0 * 3 + $0 / 4) % 4] }
        for tab in sequence { tabButton(tab).tap() }
        assertAlive("rapid tab switching")
        let last = sequence.last!
        XCTAssertTrue(navTitle(Self.titles[last]!).waitForExistence(timeout: 3), "settles on \(last)")
        XCTAssertTrue(tabButton(last).isSelected)
        shot("robust-rapid-tabs")
        // Same while recording.
        selectTab("Run")
        startCapture()
        for tab in sequence { tabButton(tab).tap() }
        assertAlive("rapid tab switching while recording")
        XCTAssertEqual(app.buttons.matching(identifier: "stopCapture").count, 1)
        XCTAssertTrue(stopButton.isHittable)
        stopCapture()
    }

    func testTenRapidStartStopCycles() {
        launch()
        for cycle in 1...10 {
            XCTAssertTrue(startButton.waitForExistence(timeout: 3), "Start before cycle \(cycle)")
            startButton.tap()
            XCTAssertTrue(stopButton.waitForExistence(timeout: 3), "Stop in cycle \(cycle)")
            stopButton.tap()
            assertAlive("cycle \(cycle)")
        }
        XCTAssertTrue(startButton.waitForExistence(timeout: 3), "idle after ten cycles")
        XCTAssertFalse(stopButton.exists)
        selectTab("Tools")
        shot("robust-after-ten-cycles-tools")
        let file = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'File: '")).firstMatch
        print("QA_CYCLES log=\(file.exists ? file.label : "none")")
        assertAlive("ten cycles")
    }
}
