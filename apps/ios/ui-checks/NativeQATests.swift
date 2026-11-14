import XCTest
final class NativeQATests: XCTestCase {
    private func attach(_ app: XCUIApplication, _ name: String) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = name; shot.lifetime = .keepAlways; add(shot)
    }
    func testFieldsRolesAndTabs() {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "com.pocketnav.demo")
        app.launchArguments = []; app.launch()
        XCTAssertTrue(app.buttons["startCapture"].waitForExistence(timeout: 15))
        let role = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "UWB Role,")).firstMatch
        role.tap(); app.buttons["Anchor (fixed)"].tap()
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "UWB Role, Anchor (fixed)")).firstMatch.exists)
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "UWB Role,")).firstMatch.tap()
        app.buttons["Brain (cart)"].tap()
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Laptop connection (optional)")).firstMatch.tap()
        let host = app.textFields["Laptop address, optional"]
        for _ in 0..<3 { if host.isHittable { break }; app.swipeUp() }
        XCTAssertTrue(host.exists)
        host.tap(); host.typeText("10.0.0.1")
        XCTAssertEqual(host.value as? String, "10.0.0.1", "Host text must stay in host field")
        let port = app.textFields["Receiver port"]
        port.tap(); port.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 4) + "9876")
        XCTAssertEqual(port.value as? String, "9876", "Port text must stay in port field")
        XCTAssertEqual(host.value as? String, "10.0.0.1", "Port focus must preserve host")
        attach(app, "Run-connection-keyboard")
        port.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 4) + "8765")
        host.tap(); host.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8))
        app.buttons["Done"].tap()
        XCTAssertFalse(app.keyboards.firstMatch.exists)
        XCTAssertTrue(app.buttons["startCapture"].exists)
        attach(app, "Run-idle")
        app.tabBars.buttons["Listen"].tap()
        XCTAssertTrue(app.buttons["Open audio bench"].waitForExistence(timeout: 5))
        attach(app, "Listen")
        app.buttons["Open audio bench"].tap()
        XCTAssertTrue(app.navigationBars["Audio bench"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["Stop"].isEnabled)
        XCTAssertEqual(app.alerts.count, 0)
        attach(app, "Audio-bench-idle-no-capture")
        app.buttons["Done"].tap()
        app.tabBars.buttons["Tools"].tap()
        XCTAssertTrue(app.buttons["Open local assistant"].waitForExistence(timeout: 5))
        attach(app, "Tools")
        XCTAssertFalse(app.buttons["stopCapture"].exists)
        print("OPENROVER_NATIVE_FIELDS_ROLES_TABS_PASS")
    }
    func testNeverLoadedAssistantDismissalDoesNotCrash() {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "com.pocketnav.demo")
        app.launchArguments = []; app.launch()
        XCTAssertTrue(app.tabBars.buttons["Tools"].waitForExistence(timeout: 15))
        app.tabBars.buttons["Tools"].tap()
        app.buttons["Open local assistant"].tap()
        XCTAssertTrue(app.navigationBars["Local assistant"].waitForExistence(timeout: 5))
        app.buttons["Done"].tap()
        let dismissed = expectation(for: NSPredicate(format: "exists == false"), evaluatedWith: app.navigationBars["Local assistant"])
        wait(for: [dismissed], timeout: 5)
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 5))
        app.tabBars.buttons["Run"].tap()
        XCTAssertTrue(app.buttons["startCapture"].waitForExistence(timeout: 5))
        attach(app, "Assistant-dismissed-app-still-running")
        print("OPENROVER_IDLE_ASSISTANT_DISMISSAL_PASS")
    }
}
