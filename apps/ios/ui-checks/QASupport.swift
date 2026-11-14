import XCTest

/// Shared helpers for the OpenRover headless UI checks. The app under test is the separately
/// installed simulator build (`com.pocketnav.demo`); these tests never touch the app sources.
class QACase: XCTestCase {
    static let bundleID = "com.pocketnav.demo"
    static let tabs = ["Run", "Sense", "Listen", "Tools"]
    static let titles = ["Run": "OpenRover", "Sense": "Sense", "Listen": "Listen", "Tools": "Tools"]

    var app: XCUIApplication!

    /// Suffix for screenshot names, set from the host with `TEST_RUNNER_QA_VARIANT=dark-ax5`.
    var variant: String { ProcessInfo.processInfo.environment["QA_VARIANT"] ?? "default" }

    override func setUp() {
        super.setUp()
        continueAfterFailure = true
        app = XCUIApplication(bundleIdentifier: Self.bundleID)
    }

    override func tearDown() {
        // Never leave a capture running for the next test.
        if let app, app.state == .runningForeground, app.buttons["stopCapture"].exists,
           app.buttons["stopCapture"].isHittable {
            app.buttons["stopCapture"].tap()
        }
        super.tearDown()
    }

    @discardableResult
    func launch(_ arguments: [String] = [], waitForTabs: Bool = true) -> XCUIApplication {
        app.terminate()
        app.launchArguments = arguments
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 20), "app did not reach foreground")
        if waitForTabs {
            XCTAssertTrue(tabButton("Run").waitForExistence(timeout: 20), "tab bar never appeared")
        }
        return app
    }

    func shot(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = "\(name)__\(variant)"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    func tabButton(_ title: String) -> XCUIElement {
        tabBarButtons()[title]
    }

    /// The custom tab bar is a container labelled "OpenRover tabs".
    func tabBar() -> XCUIElement {
        app.otherElements["OpenRover tabs"]
    }

    func tabBarButtons() -> XCUIElementQuery {
        tabBar().buttons
    }

    func selectTab(_ title: String, file: StaticString = #filePath, line: UInt = #line) {
        let button = tabBarButtons()[title]
        XCTAssertTrue(button.waitForExistence(timeout: 5), "tab \(title) missing", file: file, line: line)
        button.tap()
        XCTAssertTrue(navTitle(Self.titles[title]!).waitForExistence(timeout: 5),
                      "title for \(title) never appeared", file: file, line: line)
    }

    /// The shell draws its title as a principal toolbar Text hidden from VoiceOver, but the
    /// navigation bar still carries `navigationTitle` as its identifier.
    func navTitle(_ title: String) -> XCUIElement {
        app.navigationBars[title]
    }

    var startButton: XCUIElement { app.buttons["startCapture"] }
    var stopButton: XCUIElement { app.buttons["stopCapture"] }

    func startCapture(file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(startButton.waitForExistence(timeout: 5), "Start capture missing", file: file, line: line)
        startButton.tap()
        XCTAssertTrue(stopButton.waitForExistence(timeout: 5), "Stop capture never appeared", file: file, line: line)
    }

    func stopCapture(file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(stopButton.waitForExistence(timeout: 5), "Stop capture missing", file: file, line: line)
        stopButton.tap()
        XCTAssertTrue(waitGone(stopButton, 5), "Stop capture still present after stop", file: file, line: line)
    }

    /// Taps a SwiftUI Toggle row on its switch (trailing edge). XCUI's centre tap lands on the
    /// row's text, which does not toggle.
    func flip(_ toggle: XCUIElement) {
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
    }

    /// Parses the capture bar's spoken counts, "Recording, 1 minutes 4 seconds, 12 records".
    func captureCounts() -> (seconds: Int, records: Int)? {
        let el = app.otherElements["Capture"].descendants(matching: .any)
            .matching(NSPredicate(format: "label BEGINSWITH 'Recording,'")).firstMatch
        guard el.waitForExistence(timeout: 3) else { return nil }
        let label = el.label
        func number(before word: String) -> Int? {
            guard let r = label.range(of: " \(word)") else { return nil }
            let head = label[..<r.lowerBound]
            return Int(head.split(whereSeparator: { !$0.isNumber }).last ?? "")
        }
        let total = (number(before: "minutes") ?? 0) * 60 + (number(before: "seconds") ?? 0)
        return (total, number(before: "records") ?? -1)
    }

    /// Value of the single "Sources" element on Run while recording.
    func sourcesValue() -> String {
        let q = app.descendants(matching: .any).matching(NSPredicate(format: "label == 'Sources'"))
        for i in 0..<q.count {
            if let v = q.element(boundBy: i).value as? String, !v.isEmpty { return v }
        }
        return ""
    }

    @discardableResult
    func waitGone(_ element: XCUIElement, _ timeout: TimeInterval) -> Bool {
        let gone = expectation(for: NSPredicate(format: "exists == false"), evaluatedWith: element)
        return XCTWaiter().wait(for: [gone], timeout: timeout) == .completed
    }

    @discardableResult
    func waitFor(_ element: XCUIElement, _ predicate: String, _ timeout: TimeInterval) -> Bool {
        let e = expectation(for: NSPredicate(format: predicate), evaluatedWith: element)
        return XCTWaiter().wait(for: [e], timeout: timeout) == .completed
    }

    /// Any element (static text, button, other) whose label equals or contains `text`.
    func anyElement(label text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", text)).firstMatch
    }

    func anyElement(containing text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }

    /// The area between the navigation bar and the bottom bars, for drags that never start on a
    /// control in the chrome.
    private func drag(fromY: CGFloat, toY: CGFloat) {
        let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.08, dy: fromY))
        let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.08, dy: toY))
        start.press(forDuration: 0.05, thenDragTo: end, withVelocity: .slow, thenHoldForDuration: 0.1)
    }

    func scrollDown() { drag(fromY: 0.62, toY: 0.32) }
    func scrollUp() { drag(fromY: 0.32, toY: 0.62) }

    func scrollToTop() {
        for _ in 0..<12 { scrollUp() }
    }

    /// True when the element's frame lies fully inside the visible page area (below the navigation
    /// bar and above the capture bar / tab bar).
    func fullyVisible(_ element: XCUIElement) -> Bool {
        guard element.exists else { return false }
        let f = element.frame
        return f.minY >= pageTop() - 1 && f.maxY <= pageBottom() + 1 && f.height > 0
    }

    func pageTop() -> CGFloat {
        let bar = app.navigationBars.firstMatch
        return bar.exists ? bar.frame.maxY : 0
    }

    func pageBottom() -> CGFloat {
        var bottom = app.windows.firstMatch.frame.maxY
        let capture = app.otherElements["Capture"]
        if capture.exists { bottom = min(bottom, capture.frame.minY) }
        let tabs = tabBar()
        if tabs.exists { bottom = min(bottom, tabs.frame.minY) }
        let keyboard = app.keyboards.firstMatch
        if keyboard.exists { bottom = min(bottom, keyboard.frame.minY - 50) }
        return bottom
    }

    /// Scrolls down (at most `limit` drags) until the element is fully visible and hittable.
    @discardableResult
    func scrollTo(_ element: XCUIElement, limit: Int = 14, file: StaticString = #filePath, line: UInt = #line) -> Bool {
        for _ in 0..<limit {
            if element.exists && fullyVisible(element) && element.isHittable { return true }
            if element.exists && element.frame.minY < pageTop() { scrollUp() } else { scrollDown() }
        }
        let ok = element.exists && element.isHittable
        XCTAssertTrue(ok, "could not scroll to \(element)", file: file, line: line)
        return ok
    }
}
