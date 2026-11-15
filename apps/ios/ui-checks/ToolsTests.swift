import XCTest

/// Tools: laptop fields and keyboard, lock while recording, disclosure rows, rehearsal faults
/// reflected on Run, the assistant push and `--assistant-smoke`.
final class ToolsTests: QACase {
    static let rows = ["This phone", "Diagnostics", "Rehearsal faults", "About"]
    private var host: XCUIElement { app.textFields["laptopAddress"] }
    private var port: XCUIElement { app.textFields["laptopPort"] }
    private func row(_ title: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", title)).firstMatch
    }
    private func open(_ title: String) {
        let r = row(title)
        XCTAssertTrue(scrollTo(r), "row \(title)")
        r.tap()
    }

    func testEveryRowOpens() {
        launch(["--initial-tab", "tools"])
        shot("tools-top")
        // Blank address: Tools says the same about the laptop as the Run pill.
        let laptop = app.otherElements["Laptop"].descendants(matching: .any)
        XCTAssertTrue(laptop["Local log only, no laptop set"].exists, "Laptop card reads LOCAL LOG with no address")
        XCTAssertFalse(laptop["Laptop off"].exists, "no OFF without an address")
        XCTAssertTrue(app.buttons["Open assistant"].exists, "Open assistant")
        for (i, title) in Self.rows.enumerated() {
            open(title)
            shot("tools-row-\(i + 1)-\(title.lowercased().replacingOccurrences(of: " ", with: "-"))")
            scrollDown()
            shot("tools-row-\(i + 1)-\(title.lowercased().replacingOccurrences(of: " ", with: "-"))-lower")
        }
        for cap in ["LiDAR depth", "Scene mesh", "UWB", "Haptics", "Suggested role", "Tracking", "Path length",
                    "Messages sent", "Checkpoints", "AR status"] {
            let el = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH %@", cap + ":")).firstMatch
            XCTAssertTrue(el.exists, "row \(cap)"); print("QA_TOOLS_ROW \(el.label)")
        }
        for f in ["Fail GPS", "Fail VIO", "Fail LiDAR"] { XCTAssertTrue(app.switches[f].exists, f) }
        for _ in 0..<8 { scrollDown() }
        shot("tools-bottom")
        let aboutTexts = app.staticTexts.allElementsBoundByIndex.filter { $0.frame.minY > row("About").frame.maxY }.map(\.label)
        print("QA_ABOUT \(aboutTexts)")
        XCTAssertFalse(aboutTexts.isEmpty, "About expands to text")
    }

    func testLaptopFieldsKeyboardDoneAndRunSummary() {
        launch(["--initial-tab", "tools"])
        scrollTo(host)
        host.tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5), "keyboard for address")
        XCTAssertFalse(tabBar().exists, "tab bar collapses while typing")
        host.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 30) + "10.0.0.1")
        XCTAssertEqual(host.value as? String, "10.0.0.1")
        shot("tools-laptop-keyboard-address")
        if !scrollTo(port) {
            print("QA_KEYBOARD port not reachable above keyboard; port=\(port.frame) keyboard=\(app.keyboards.firstMatch.frame)")
            shot("tools-laptop-port-under-keyboard")
            app.buttons["Done"].tap(); waitGone(app.keyboards.firstMatch, 3); scrollTo(port)
        }
        port.tap()
        port.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 6) + "9876")
        XCTAssertEqual(port.value as? String, "9876", "port text stays in port")
        XCTAssertEqual(host.value as? String, "10.0.0.1", "host preserved")
        let done = app.buttons["Done"]
        XCTAssertTrue(done.exists && done.isHittable, "keyboard Done button")
        shot("tools-laptop-keyboard")
        done.tap()
        XCTAssertTrue(waitGone(app.keyboards.firstMatch, 3), "Done dismisses the keyboard")
        XCTAssertTrue(tabBar().waitForExistence(timeout: 3), "tab bar returns")
        selectTab("Run")
        let pill = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Laptop'")).firstMatch
        print("QA_RUN_LAPTOP_PILL \(pill.exists ? pill.label : "none")")
        XCTAssertTrue(pill.exists, "Run laptop pill reflects a set host")
        shot("run-idle-laptop-set")
        selectTab("Tools")
        setLaptopBlank()
    }

    private func setLaptopBlank() {
        scrollTo(host); host.tap()
        host.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 30))
        app.buttons["Done"].tap(); waitGone(app.keyboards.firstMatch, 3)
        scrollTo(port); port.tap()
        port.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 6) + "8765")
        app.buttons["Done"].tap(); waitGone(app.keyboards.firstMatch, 3)
        XCTAssertEqual(port.value as? String, "8765")
    }

    func testFieldsAndAssistantLockWhileRecording() {
        launch()
        startCapture()
        selectTab("Tools")
        scrollTo(host)
        XCTAssertTrue(app.otherElements["Laptop"].descendants(matching: .any)["Locked"].exists, "LOCKED on Laptop card")
        XCTAssertFalse(host.isEnabled, "address locked"); XCTAssertFalse(port.isEnabled, "port locked")
        XCTAssertFalse(app.buttons["scanLaptopCode"].isEnabled, "scan disabled while recording")
        host.tap()
        XCTAssertFalse(app.keyboards.firstMatch.waitForExistence(timeout: 2), "locked field raises no keyboard")
        let open = app.buttons["Open assistant"]
        scrollTo(open)
        XCTAssertFalse(open.isEnabled, "Open assistant disabled while recording")
        let after = app.staticTexts["Available after the capture stops."]
        XCTAssertTrue(after.exists, "the note under a disabled Open assistant says when, not an order")
        XCTAssertTrue(app.buttons["Share log"].exists, "Share log while recording")
        shot("tools-recording-locked")
        stopCapture()
        XCTAssertFalse(after.exists, "note gone once the capture stopped")
        scrollTo(host)
        XCTAssertTrue(host.isEnabled && port.isEnabled, "fields unlock after stop")
    }

    private func flipFault(_ source: String) {
        selectTab("Tools")
        let toggle = app.switches["Fail \(source)"]
        if !toggle.exists { open("Rehearsal faults") }
        XCTAssertTrue(scrollTo(toggle), "Fail \(source) reachable")
        XCTAssertEqual(toggle.value as? String, "0", "Fail \(source) starts off")
        flip(toggle)
        XCTAssertTrue(waitFor(toggle, "value == '1'", 2), "Fail \(source) turns on")
        shot("tools-fault-\(source.lowercased())-on")
        selectTab("Run")
        let sources = sourcesValue()
        print("QA_FAULT \(source) sources=\(sources)")
        XCTAssertTrue(sources.contains("\(source) ") && sources.contains("simulated"), "Run shows \(source) simulated: \(sources)")
        XCTAssertTrue(app.staticTexts["SIMULATED"].exists, "SIMULATED tag on the tile")
        let hero = app.descendants(matching: .any)["Position uncertainty"].firstMatch
        let badge = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Source guidance:'")).firstMatch
        print("QA_FAULT \(source) hero=\(hero.value as? String ?? "") badge=\(badge.label)")
        XCTAssertEqual(badge.label, "Source guidance: stop", "guidance stays STOP")
        XCTAssertTrue((hero.value as? String ?? "").hasPrefix("no data"), "hero shows no number while no real source reported")
        shot("run-fault-\(source.lowercased())")
        selectTab("Tools")
        // Disclosure rows reset when the page is rebuilt on a tab change.
        if !toggle.exists { open("Rehearsal faults") }
        scrollTo(toggle)
        flip(toggle)
        XCTAssertTrue(waitFor(toggle, "value == '0'", 2), "Fail \(source) restored")
        selectTab("Run")
        XCTAssertFalse(sourcesValue().contains("simulated"), "SIMULATED gone after restore")
    }

    func testRehearsalFaultsReflectOnRun() {
        launch()
        startCapture()
        for source in ["GPS", "VIO", "LiDAR"] { flipFault(source) }
        stopCapture()
    }

    func testFaultSetBeforeCaptureCarriesIntoRun() {
        launch(["--initial-tab", "tools"])
        open("Rehearsal faults")
        let toggle = app.switches["Fail GPS"]
        scrollTo(toggle)
        flip(toggle)
        XCTAssertTrue(waitFor(toggle, "value == '1'", 2))
        let rowLabel = row("Rehearsal faults").label
        print("QA_FAULT_ROW \(rowLabel)")
        selectTab("Run")
        startCapture()
        sleep(2)
        let sources = sourcesValue()
        print("QA_FAULT_PRESET sources=\(sources)")
        shot("run-fault-gps-preset")
        XCTAssertTrue(sources.contains("GPS ") && !sources.hasPrefix("GPS no data"),
                      "Fail GPS set before capture must show on Run: \(sources)")
        stopCapture()
    }

    func testAssistantFromToolsAndBack() {
        launch(["--initial-tab", "tools"])
        let open = app.buttons["Open assistant"]
        scrollTo(open)
        open.tap()
        let bar = app.navigationBars["Local assistant"]
        XCTAssertTrue(bar.waitForExistence(timeout: 5), "assistant pushed")
        XCTAssertTrue(app.buttons["Load model"].exists && app.buttons["Load model"].isEnabled, "Load model before load")
        shot("tools-assistant")
        bar.buttons.firstMatch.tap()
        XCTAssertTrue(navTitle("Tools").waitForExistence(timeout: 5), "back to Tools")
        XCTAssertEqual(app.state, .runningForeground)
    }

    /// The observation is read-only static text and the Tools entry shows the SIMULATED sample.
    func testAssistantObservationIsReadOnly() {
        launch(["--initial-tab", "tools"])
        let open = app.buttons["Open assistant"]
        scrollTo(open)
        open.tap()
        XCTAssertTrue(app.navigationBars["Local assistant"].waitForExistence(timeout: 5), "assistant pushed")
        let observation = app.descendants(matching: .any)["assistantObservation"]
        XCTAssertTrue(observation.waitForExistence(timeout: 3), "assistantObservation exists")
        let before = observation.label + "|" + ((observation.value as? String) ?? "")
        print("QA_OBSERVATION type=\(observation.elementType.rawValue) text=\(before.prefix(200))")
        XCTAssertEqual(app.textViews.count, 0, "no text view on the assistant page")
        XCTAssertEqual(app.textFields.count, 0, "no text field on the assistant page")
        XCTAssertFalse(app.buttons["Restore sample"].exists, "Restore sample removed")
        XCTAssertTrue(app.descendants(matching: .any)["Simulated"].exists, "SIMULATED tag on the sample observation")
        observation.tap()
        XCTAssertFalse(app.keyboards.firstMatch.waitForExistence(timeout: 2), "tapping the observation raises no keyboard")
        let after = observation.label + "|" + ((observation.value as? String) ?? "")
        XCTAssertEqual(before, after, "observation unchanged")
        shot("assistant-observation-readonly")
        app.navigationBars["Local assistant"].buttons.firstMatch.tap()
    }

    func testAssistantSmokeLandsOnToolsWithOnePush() {
        launch(["--assistant-smoke"], waitForTabs: false)
        let bar = app.navigationBars["Local assistant"]
        XCTAssertTrue(bar.waitForExistence(timeout: 8), "--assistant-smoke pushes the assistant")
        sleep(5)
        XCTAssertEqual(app.state, .runningForeground, "app survives the smoke load attempt")
        let status = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'model'"))
        for i in 0..<min(status.count, 6) { print("QA_SMOKE_STATUS \(status.element(boundBy: i).label)") }
        shot("assistant-smoke")
        bar.buttons.firstMatch.tap()
        XCTAssertTrue(navTitle("Tools").waitForExistence(timeout: 5), "one back lands on Tools root")
        sleep(1)
        XCTAssertFalse(app.navigationBars["Local assistant"].exists, "exactly one assistant was pushed")
        XCTAssertTrue(tabButton("Tools").isSelected)
    }
}
