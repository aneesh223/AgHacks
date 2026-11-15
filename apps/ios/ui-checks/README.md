# Headless native UI checks

An SDK-only XCTest UI suite that drives the separately installed OpenRover simulator app
(`com.pocketnav.demo`). No external automation package, no Simulator GUI input, no physical
device. Everything here is COMPUTED simulator UI evidence; none of it validates microphone,
LiDAR, UWB, haptics, camera, GPS or model behaviour on hardware.

| File | Covers |
|---|---|
| `QASupport.swift` | Launch, tab, scroll, toggle and capture helpers; screenshot naming |
| `ShellTests.swift` | Four tabs, titles, `--initial-tab`, Start on Run only, one Stop on every tab, timer and record count |
| `RunTests.swift` | Role choice and persistence, locked role while recording, no position number and STOP before any sensor report, laptop pill opens Tools |
| `SenseTests.swift` | One navigation bar, no-LiDAR state, `--simulated-lanes` fixture idle and recording, camera height stepper bounds and persistence, haptics toggle persistence, haptic test buttons |
| `ListenTests.swift` | Idle, `--simulated-audio confident/abstained/unsaved`, discard dialog, assistant guard and push |
| `ToolsTests.swift` | Disclosure rows, laptop fields and keyboard Done, lock while recording, rehearsal faults on Run, assistant push, `--assistant-smoke` |
| `PairingTests.swift` | `openrover://pair` links: confirm, cancel, persistence, invalid links, recording guard, scanner sheet, optional end to end run against `receiver.py` |
| `AccessibilityTests.swift` | Labels, duplicate labels, 44 pt targets, Xcode accessibility audit per screen |
| `RobustnessTests.swift` | Background and foreground, relaunch while recording, rotation, rapid tabs, ten start and stop cycles |
| `TourTests.swift` | Screenshot tour of every state plus the pairing sheets, with clipped-text audit, for the appearance matrix |
| `ExploreTests.swift` | Prints the element tree of each state (debugging aid) |

Pairing tests start and end with the simulator-only `--reset-laptop` launch argument instead of
typing into the laptop fields: in some runs XCUITest never sees the app go idle after the Port
field is tapped and waits 60 s per action, while the app itself sits at 0 percent CPU with an
idle main thread (sampled during such a wait). One Tools test still types into both fields.

Tests restore what they change: role, laptop address (blank) and port (8765), fault toggles,
haptics toggle, camera height (95 cm; `run_matrix.sh` also deletes the stored value).
Assertions use accessibility identifiers and state where they exist; captions change often.

## Run from the repository root

Use a dedicated simulator; never run two test drivers against one simulator.

```sh
tools/ios/sync_sources.sh
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination "id=$SIM" -derivedDataPath /private/tmp/or-app CODE_SIGNING_ALLOWED=NO build
xcrun simctl install "$SIM" /private/tmp/or-app/Build/Products/Debug-iphonesimulator/PocketNav.app
xcrun simctl privacy "$SIM" grant all com.pocketnav.demo
xcodebuild test -project apps/ios/ui-checks/NativeQA.xcodeproj -scheme NativeQA -destination "id=$SIM" -derivedDataPath /private/tmp/or-tests -resultBundlePath /private/tmp/or-result-1.xcresult -parallel-testing-enabled NO -skip-testing:NativeQATests/TourTests -skip-testing:NativeQATests/ExploreTests
mkdir -p /private/tmp/or-shots && xcrun xcresulttool export attachments --path /private/tmp/or-result-1.xcresult --output-path /private/tmp/or-shots
```

At head `sync_sources.sh` changes nothing (the committed project is already synced, COMPUTED by
the docs QA run); commit its output only after adding or removing a Swift file or a bundled model.
It needs the Ruby `xcodeproj` gem, and the first `xcodebuild` on a new derived data path fetches two
GitHub packages, so build on a network. Use a fresh result bundle path per run.

End to end pairing: start the receiver first, then pass its pairing URL to the test runner.

```sh
python3 apps/ios/receiver.py --port 8791 --advertise-host 127.0.0.1 --outdir /private/tmp/or-receiver > /private/tmp/or-receiver.log 2>&1 &
TEST_RUNNER_QA_RECEIVER_URL='openrover://pair?host=127.0.0.1&port=8791' xcodebuild test ... -only-testing:NativeQATests/PairingTests
```

Without that variable the end to end test is skipped.

File input (the real classifier on audio files, simulator only): write the inputs once with
`python3 apps/ios/ui-checks/make_audio_inputs.py /private/tmp/or-audio` and pass
`TEST_RUNNER_QA_AUDIO_INPUTS=/private/tmp/or-audio`. Without it `testClassifyAnimalNoiseSilence`
is skipped. Links go through
`XCUIApplication.open(_:)`; `simctl openurl` raises a system prompt.

## Appearance matrix

`apps/ios/ui-checks/run_matrix.sh <simulator-udid> <output-dir>` runs the functional suite in
dark mode, then the tour in dark and light at default and the largest accessibility size, and
with Increase Contrast; it restores light, large text, contrast off and the default camera
height. `TEST_RUNNER_QA_VARIANT` names each variant in the screenshot names. XCTest and the
audit are not a VoiceOver review; look at the screenshots.
