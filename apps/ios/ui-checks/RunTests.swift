import XCTest

/// Run: role choice and persistence, role locked while recording, honest hero and sources before
/// any sensor report, laptop pill opens Tools.
final class RunTests: QACase {
    private var brain: XCUIElement { app.buttons["Brain"] }
    private var anchor: XCUIElement { app.buttons["Anchor"] }
    private func selected(_ el: XCUIElement) -> Bool { (el.value as? String) == "selected" && el.isSelected }
    private func element(_ format: String, _ arg: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: format, arg)).firstMatch
    }

    func testRoleChoicePersistsAcrossRelaunch() {
        launch()
        XCTAssertTrue(brain.waitForExistence(timeout: 5) && anchor.exists, "Brain and Anchor tiles")
        let originalAnchor = selected(anchor)
        XCTAssertNotEqual(selected(brain), selected(anchor), "exactly one role selected")
        anchor.tap()
        XCTAssertTrue(waitFor(anchor, "value == 'selected'", 3), "Anchor selects on tap")
        XCTAssertFalse(selected(brain))
        shot("run-role-anchor")
        launch()
        XCTAssertTrue(waitFor(anchor, "value == 'selected'", 5), "Anchor persists across relaunch")
        brain.tap()
        XCTAssertTrue(waitFor(brain, "value == 'selected'", 3), "Brain selects on tap")
        launch()
        XCTAssertTrue(waitFor(brain, "value == 'selected'", 5), "Brain persists across relaunch")
        shot("run-role-brain")
        if originalAnchor { anchor.tap() }
    }

    func testIdleLaptopPillOpensTools() {
        launch()
        let gps = element("label BEGINSWITH %@", "GPS")
        XCTAssertTrue(gps.exists, "GPS readiness pill"); print("QA_GPS_PILL \(gps.label)")
        // Location runs only during a capture, so the idle pill never claims a search or a number.
        XCTAssertEqual(gps.label, "GPS idle", "idle GPS pill says what is true")
        let laptop = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Local log' OR label BEGINSWITH 'Laptop'")).firstMatch
        XCTAssertTrue(laptop.exists, "laptop pill is a button"); print("QA_LAPTOP_PILL \(laptop.label) \(laptop.frame)")
        shot("run-idle")
        laptop.tap()
        XCTAssertTrue(navTitle("Tools").waitForExistence(timeout: 3), "laptop pill selects Tools")
        XCTAssertTrue(tabButton("Tools").isSelected)
    }

    func testRecordingLocksRoleAndShowsNoFakePosition() {
        // A laptop address that nothing answers. 127.0.0.2, never 127.0.0.1, where another relay
        // may listen on this Mac: no peer phone answers, so Run must show no UWB pill.
        launch(["-pocketnav.server_host", "127.0.0.2", "-pocketnav.server_port", "8853"])
        XCTAssertTrue(waitFor(brain, "value == 'selected'", 5) || selected(anchor))
        let roleBefore = selected(brain) ? "Brain" : "Anchor"
        startCapture()
        let hero = element("label == %@", "Position uncertainty")
        XCTAssertTrue(hero.waitForExistence(timeout: 5), "hero element")
        let badge = element("label BEGINSWITH %@", "Source guidance:")
        XCTAssertTrue(badge.exists, "guidance badge")
        // The number is named in full, on one line (under 30 pt, DESIGN bound).
        let name = app.staticTexts["Position uncertainty"]
        XCTAssertTrue(name.exists, "hero name in full")
        XCTAssertFalse(app.staticTexts["Uncertainty"].exists, "no one word hero name")
        XCTAssertLessThan(name.frame.height, 30, "hero name on one line: \(name.frame)")
        shot("run-recording")
        for i in 0..<6 {
            let v = hero.value as? String ?? ""
            XCTAssertTrue(v.hasPrefix("no data"), "hero must carry no number before data (sample \(i)): \(v)")
            XCTAssertEqual(badge.label, "Source guidance: stop", "guidance STOP before data (\(i))")
            XCTAssertFalse(app.staticTexts["GO"].exists, "GO never before data (\(i))")
            XCTAssertEqual(sourcesValue(), "GPS no data. VIO no data. LiDAR no data.", "source row (\(i))")
            XCTAssertFalse(element("label BEGINSWITH %@", "UWB").exists, "no UWB pill before a peer phone answers (\(i))")
            sleep(1)
        }
        XCTAssertTrue(app.staticTexts["--"].exists, "hero number reads two hyphens")
        XCTAssertGreaterThanOrEqual(app.staticTexts.matching(NSPredicate(format: "label == 'NO DATA'")).count, 3, "three NO DATA tiles")
        XCTAssertTrue(app.staticTexts["STOP"].exists, "STOP word on the badge")
        // Role collapses into a locked pill; the tiles are gone while recording.
        let lockedRole = element("label BEGINSWITH %@", "Role \(roleBefore)")
        XCTAssertTrue(lockedRole.exists, "locked role pill"); print("QA_ROLE_PILL \(lockedRole.label)")
        XCTAssertFalse(brain.exists && brain.isEnabled, "Brain not selectable while recording")
        XCTAssertFalse(anchor.exists && anchor.isEnabled, "Anchor not selectable while recording")
        stopCapture()
        XCTAssertTrue(brain.waitForExistence(timeout: 3) && brain.isEnabled && anchor.isEnabled, "tiles back after stop")
        XCTAssertTrue(selected(app.buttons[roleBefore]), "role unchanged by the capture")
    }
}
