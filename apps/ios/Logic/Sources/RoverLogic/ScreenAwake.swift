// New for OpenRover: whether the phone's idle timer (Auto-Lock) is off. An untouched phone on the
// cart would lock at the Auto-Lock setting and interrupt ARKit and the recording (risk R9), so the
// screen stays awake while a Run capture records; when it stops, the setting from before the
// capture comes back. The app applies this in one place, from its recording state.

public enum ScreenAwake {
    /// - Parameters:
    ///   - recording: a Run capture is recording.
    ///   - before: `isIdleTimerDisabled` as it was when the capture started.
    public static func idleTimerDisabled(recording: Bool, before: Bool) -> Bool {
        recording || before
    }
}
