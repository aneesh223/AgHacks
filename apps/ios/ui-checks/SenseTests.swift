import XCTest

/// Sense without LiDAR (the simulator) and with the SIMULATED lane fixture.
final class SenseTests: QACase {
    private var stepperValueElement: XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Camera height' AND elementType != 9")).firstMatch
    }
    private var increment: XCUIElement { app.buttons["Increment"] }
    private var decrement: XCUIElement { app.buttons["Decrement"] }
    private var hapticsToggle: XCUIElement { app.switches["Obstacle haptics"] }
    private func stepperValue() -> String { increment.value as? String ?? "" }

    func testOneNavigationBar() {
        launch(["--initial-tab", "sense"])
        XCTAssertTrue(navTitle("Sense").waitForExistence(timeout: 5))
        XCTAssertEqual(app.navigationBars.count, 1, "one navigation bar")
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        XCTAssertEqual(app.navigationBars.count, 1, "one navigation bar with the lane fixture")
    }

    func testNoLidarState() {
        launch(["--initial-tab", "sense"])
        XCTAssertTrue(app.otherElements["No LiDAR"].waitForExistence(timeout: 5), "No LiDAR card")
        let uwb = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'UWB: '")).firstMatch
        XCTAssertTrue(uwb.exists, "UWB row"); print("QA_SENSE_NOLIDAR \(uwb.label)")
        XCTAssertFalse(app.descendants(matching: .any)["Obstacle lanes"].exists, "no lane grid without LiDAR")
        XCTAssertFalse(app.descendants(matching: .any)["Nearest obstacle"].exists, "no hero without LiDAR")
        XCTAssertFalse(startButton.exists, "no Start capture on Sense")
        shot("sense-nolidar")
    }

    private func assertFixture(recording: Bool) {
        // The hero element and the name drawn inside it carry the same label; the element comes first.
        let hero = app.descendants(matching: .any)["Nearest obstacle"].firstMatch
        XCTAssertTrue(hero.waitForExistence(timeout: 5), "Nearest hero")
        XCTAssertEqual(hero.value as? String, "1.1 meters, center lane, simulated")
        XCTAssertTrue(app.staticTexts["Nearest obstacle"].exists, "hero name in full")
        XCTAssertFalse(app.staticTexts["Nearest"].exists, "no one word hero name")
        XCTAssertTrue(app.staticTexts["Obstacle near. Slow down."].exists, "the instruction names its reason")
        for (lane, expect) in [("Left", "far, 2.4 meters"), ("Center", "near, 1.1 meters"), ("Right", "no data")] {
            let tile = app.descendants(matching: .any)["\(lane) lane"]
            XCTAssertTrue(tile.exists, "\(lane) tile")
            XCTAssertEqual(tile.value as? String, expect, "\(lane) tile value")
        }
        XCTAssertTrue(app.staticTexts["FAR"].exists && app.staticTexts["NEAR"].exists && app.staticTexts["NO DATA"].exists, "tile words")
        XCTAssertTrue(app.descendants(matching: .any)["Simulated"].exists, "SIMULATED tag")
        XCTAssertEqual(stopButton.exists, recording, "Stop capture iff recording")
    }

    func testSimulatedLanesEveryCard() {
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        assertFixture(recording: false)
        shot("sense-lanes-0")
        XCTAssertTrue(app.descendants(matching: .any)["No haptics"].exists, "NO HAPTICS without a Taptic Engine")
        let details = app.buttons["Details"]
        XCTAssertTrue(scrollTo(details), "Setup Details row")
        shot("sense-lanes-1-setup")
        details.tap()
        for name in ["Test near haptic", "Test stop haptic", "Test clear haptic"] {
            let b = app.buttons[name]
            XCTAssertTrue(b.waitForExistence(timeout: 3), "\(name) inside Details")
            print("QA_HAPTIC_BUTTON \(name) enabled=\(b.isEnabled) frame=\(b.frame)")
            scrollTo(b)
            b.tap()
            XCTAssertEqual(app.state, .runningForeground, "\(name) does not crash")
        }
        for row in ["Confident depth", "Depth map", "Scene depth"] {
            let el = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH %@", row + ":")).firstMatch
            XCTAssertTrue(el.exists, "Details row \(row)"); print("QA_SENSE_DEPTH \(el.label)")
        }
        for _ in 0..<4 { scrollDown() }
        shot("sense-lanes-2-details")
    }

    func testSimulatedLanesRecording() {
        launch(["--initial-tab", "sense", "--simulated-lanes", "--auto-start-capture"])
        XCTAssertTrue(stopButton.waitForExistence(timeout: 8))
        sleep(2)
        assertFixture(recording: true)
        XCTAssertTrue(stopButton.isHittable)
        shot("sense-lanes-recording")
        // One size per role on both tabs: the state word and the tile name (17 pt, DESIGN bound).
        let senseWord = app.staticTexts["NO DATA"].frame.height, senseName = app.staticTexts["Right"].frame.height
        selectTab("Run")
        let runWord = app.staticTexts["NO DATA"].firstMatch.frame.height, runName = app.staticTexts["GPS"].frame.height
        selectTab("Sense")
        print("QA_TILE_TEXT sense word=\(senseWord) name=\(senseName) run word=\(runWord) name=\(runName)")
        XCTAssertLessThan(abs(senseWord - runWord), 1, "NO DATA is one size on Sense and Run")
        XCTAssertLessThan(abs(senseName - runName), 1, "tile names are one size on Sense and Run")
        XCTAssertGreaterThanOrEqual(senseName, 17, "tile name readable")
        stopCapture()
    }

    func testCameraHeightStepperPersists() {
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        XCTAssertTrue(scrollTo(increment), "Camera height stepper reachable")
        let start = stepperValue()
        print("QA_STEPPER start=\(start) label=\(stepperValueElement.label)")
        XCTAssertTrue(start.hasPrefix("95 centimeters"), "default 95 cm (fresh simulator state): \(start)")
        increment.tap()
        XCTAssertTrue(waitFor(increment, "value BEGINSWITH '100 centimeters'", 2), "step +5: \(stepperValue())")
        shot("sense-stepper-100")
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        scrollTo(increment)
        XCTAssertTrue(stepperValue().hasPrefix("100 centimeters"), "survives relaunch: \(stepperValue())")
        for _ in 0..<15 { increment.tap() }
        XCTAssertTrue(stepperValue().hasPrefix("160 centimeters"), "max 160: \(stepperValue())")
        XCTAssertFalse(increment.isEnabled, "Increment disabled at max")
        for _ in 0..<26 { decrement.tap() }
        XCTAssertTrue(stepperValue().hasPrefix("40 centimeters"), "min 40: \(stepperValue())")
        XCTAssertFalse(decrement.isEnabled, "Decrement disabled at min")
        shot("sense-stepper-40")
        for _ in 0..<11 { increment.tap() }
        XCTAssertTrue(stepperValue().hasPrefix("95 centimeters"), "restored 95: \(stepperValue())")
        print("QA_STEPPER restored=\(stepperValue())")
    }

    func testHapticsTogglePersists() {
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        XCTAssertTrue(scrollTo(hapticsToggle))
        let original = hapticsToggle.value as? String ?? "1"
        let flipped = original == "1" ? "0" : "1"
        flip(hapticsToggle)
        XCTAssertTrue(waitFor(hapticsToggle, "value == '\(flipped)'", 2), "toggle flips")
        launch(["--initial-tab", "sense", "--simulated-lanes"])
        scrollTo(hapticsToggle)
        XCTAssertEqual(hapticsToggle.value as? String, flipped, "haptics toggle survives relaunch")
        shot("sense-haptics-flipped")
        flip(hapticsToggle)
        XCTAssertTrue(waitFor(hapticsToggle, "value == '\(original)'", 2), "restore haptics toggle")
    }
}
