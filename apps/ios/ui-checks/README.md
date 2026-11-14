# Headless native UI checks

A small SDK-only XCTest UI runner exercises the separately installed
OpenRover simulator app. The canonical app project is unchanged. No external
automation package or Simulator GUI is required. Use a dedicated simulator;
tests change its app's role and connection fields, then restore Brain,
blank host and the DESIGN default receiver port. No physical device is used.

The checks tap Run, Listen and Tools; choose complementary roles; type and
verify address/port focus; dismiss the keyboard; open the idle audio sheet;
and open/dismiss the never-loaded assistant. They never tap Start capture,
Record ambient, Capture chirp, Load model or Explain. No microphone, speaker,
model inference, UWB or physical performance is validated. The assistant
regression requires the idle-unload guard that avoids initializing MLX on
simulator dismissal.

## Run from the repository root

Use the project's installed Xcode, an installed iOS simulator runtime, and
the app's existing resolved dependencies and Metal build component. This
harness installs no tools or global configuration. List available runtimes
and create a dedicated device using an installed runtime identifier:

```sh
xcrun simctl list runtimes
xcrun simctl list devicetypes
QA_DEVICE_ID="$(xcrun simctl create 'OpenRover UI QA' com.apple.CoreSimulator.SimDeviceType.iPhone-16-Pro com.apple.CoreSimulator.SimRuntime.iOS-27-0)"
xcrun simctl boot "$QA_DEVICE_ID"
xcrun simctl bootstatus "$QA_DEVICE_ID" -b
```

The shown runtime is the one used for the current local check; select an
installed runtime instead if it differs. Keep the returned device identifier
in this shell. If reusing an existing dedicated device, assign its identifier
to `QA_DEVICE_ID` and omit create/boot when it is already booted.

```sh
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination "platform=iOS Simulator,id=$QA_DEVICE_ID" -derivedDataPath /private/tmp/openrover-ui-app CODE_SIGNING_ALLOWED=NO build
xcrun simctl install "$QA_DEVICE_ID" /private/tmp/openrover-ui-app/Build/Products/Debug-iphonesimulator/PocketNav.app
xcodebuild test -project apps/ios/ui-checks/NativeQA.xcodeproj -scheme NativeQA -destination "platform=iOS Simulator,id=$QA_DEVICE_ID" -derivedDataPath /private/tmp/openrover-ui-tests -resultBundlePath /private/tmp/openrover-ui-tests-result.xcresult -parallel-testing-enabled NO
```

Choose a fresh result-bundle path on every run; Xcode refuses to overwrite an
existing result bundle. Do not run multiple test drivers against the same
simulator concurrently. Default bundle identifier under test is
`com.pocketnav.demo`, which remains unchanged by the OpenRover display name.

Successful test screenshots are retained as XCTest attachments. Export them:

```sh
xcrun xcresulttool export attachments --path /private/tmp/openrover-ui-tests-result.xcresult --output-path /private/tmp/openrover-ui-attachments
```

## Appearance checks

Use the same dedicated simulator for dark and large-type visual review,
then restore it. These are simulator appearance settings, not phone changes:

```sh
xcrun simctl ui "$QA_DEVICE_ID" appearance dark
xcrun simctl ui "$QA_DEVICE_ID" content_size accessibility-extra-extra-extra-large
xcrun simctl launch "$QA_DEVICE_ID" com.pocketnav.demo
xcrun simctl io "$QA_DEVICE_ID" screenshot /private/tmp/openrover-dark-large.png
xcrun simctl ui "$QA_DEVICE_ID" appearance light
xcrun simctl ui "$QA_DEVICE_ID" content_size large
```

Inspect clipping, tab reachability and control labels at the large setting.
XCTest interaction success is not a complete VoiceOver or contrast audit.
Keep results labeled as COMPUTED simulator UI evidence and record physical
capture/ranging/model checks separately in the shared verification ledger.
