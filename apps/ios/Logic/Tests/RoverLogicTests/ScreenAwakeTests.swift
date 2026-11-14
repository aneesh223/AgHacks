// New for OpenRover: the screen stays awake while a Run capture records, so Auto-Lock cannot end
// the capture (risk R9), and the earlier setting comes back when it stops.

import Testing
@testable import RoverLogic

@Suite("Screen awake while recording")
struct ScreenAwakeTests {
    @Test func recordingKeepsTheScreenAwake() {
        #expect(ScreenAwake.idleTimerDisabled(recording: true, before: false))
        #expect(ScreenAwake.idleTimerDisabled(recording: true, before: true))
    }

    @Test func stoppingRestoresTheEarlierSetting() {
        #expect(!ScreenAwake.idleTimerDisabled(recording: false, before: false))
        #expect(ScreenAwake.idleTimerDisabled(recording: false, before: true))
    }
}
