# BUILD.md: PocketNav iOS demo app

How to open, build, run, and check this app. Written on a Linux VM
with no Xcode: the Swift code is complete but uncompiled, and this
file flags every API name the author is unsure about instead of
guessing silently.

## Prerequisites

- A Mac with Xcode 15 or later (Xcode 16 preferred for iOS 26 SDK).
- ~~The brain is the iPhone 16 Pro with LiDAR, running iOS 17 or later; the anchor is a base iPhone 17 (no LiDAR).~~
  Struck Nov 13: physical test phone choices changed, and LiDAR is a
  capability, not a UWB role. Role selection is explicit in the app
  (Brain or Anchor). The primary compatibility target remains iPhone 16 Pro.
  ARKit world tracking with scene depth needs a LiDAR iPhone; a non-LiDAR phone
  runs VIO-only and LiDAR health reads zero.
- A USB cable (first install) and the laptop and phone on the same
  Wi-Fi network (streaming). If event Wi-Fi has client isolation, use
  the laptop as a hotspot or a phone hotspot instead: the WebSocket
  needs the phone to reach the laptop directly.
- An Apple ID signed into Xcode for signing (free personal team is
  fine for a weekend demo).

## Open in Xcode (exact steps)

1. Copy this whole `apps/ios/` folder to the Mac (AirDrop, USB drive, or
   git). Keep the folder structure intact: the project file refers
   to `PocketNav/`, `markers/`, and `Assets.xcassets/` by relative
   path.
2. Double-click `PocketNav.xcodeproj`. Xcode opens with one target,
   `PocketNav`, iPhone only, deployment target iOS 17.0.
3. Select the target, Signing and Capabilities tab. Tick
   "Automatically manage signing", pick your Team. If the bundle id
   `com.pocketnav.demo` is taken (unlikely), change the last part.
4. Connect the iPhone by cable. Trust the computer on the phone.
   Pick the iPhone as the run destination (top bar, next to the Run
   button). Do not run on a simulator: ARKit world tracking and
   LiDAR need real hardware.
5. Product > Run (Cmd-R). On first launch the phone asks for local
   network, camera, location, and Nearby Interaction access: allow
   all four, location "While Using the App". If a permission was
   denied earlier, fix it in Settings > Privacy and Security (local
   network is under Settings > Privacy and Security > Local Network),
   not in the app.
6. The app opens on the health UI. Type the laptop IP (printed by
   `receiver.py`, see below), tap Start run, and walk the phone
   around. Pose, health bars, and trajectory length should move.
   For the two-phone run, see "Connect both phones" below.

## Required capabilities

No Xcode capabilities or entitlements are needed (no background
modes, no App Groups). What the app does need is already in
`PocketNav/Info.plist`:

- `NSCameraUsageDescription`: camera for ARKit tracking and
  checkpoint detection.
- `NSLocationWhenInUseUsageDescription`: GPS as a localization
  source. Foreground only; no "Always" location.
- `NSAppTransportSecurity` with `NSAllowsLocalNetworking`: allows
  the cleartext `ws://` WebSocket to the laptop on the local network.
  Remote cleartext stays blocked. Without this key the stream fails
  silently on iOS 14 and later.
- `NSNearbyInteractionUsageDescription`: UWB ranging to the other
  team phone (uwb/UWBRanging.swift, in the target since Nov 13).
  No NearbyInteraction capability or entitlement was added; whether
  a peer session needs one is UNTESTED until the first phone run.
- `UIRequiredDeviceCapabilities` includes `arkit`, so the App Store
  (irrelevant here) would block non-AR devices.

Frameworks linked (already in the project): ARKit, CoreMotion,
CoreLocation. SwiftUI and UIKit come from the SDK.

## Start the laptop receiver

On the laptop, in this folder:

```sh
python3 receiver.py
```

It prints the laptop LAN IP and the full `ws://` URL. Type the IP
into the app. Runs are written to `./pocketnav-runs/<run_id>.jsonl`.
No pip install needed (stdlib only). Sanity-check the receiver any
time without a phone:

```sh
python3 receiver.py --selftest
```

## Connect both phones

1. Put the laptop and both test phones on one network where each phone
   can reach the laptop directly. If event Wi-Fi isolates clients, use a hotspot.
2. On the laptop, start the pose receiver (port 8765, the app
   default) and the UWB token relay from `python/push/`
   (`python3 uwb/token_relay.py`, port 8766, fixed in
   `uwb/UWBRanging.swift`).
3. In Xcode, pick your own signing team and install on each phone
   (steps 3 to 5 above). Allow local network, camera, location, and
   Nearby Interaction access on both. Primary compatibility target
   remains iPhone 16 Pro.
4. In the app on each phone, enter the laptop LAN IP and receiver
   port 8765.
5. Choose UWB role explicitly before starting:
   - Cart phone: choose Brain (cart)
   - Other phone: choose Anchor (fixed)
6. Tap Start run on both phones.

An unsigned `xcodebuild` (`CODE_SIGNING_ALLOWED=NO`) proves the code
compiles, nothing more. Signed install, on-device permissions, and
real UWB ranging are separate gates and stay UNTESTED until someone
performs them on the phones.

## If the project file fails to open

The `.xcodeproj` was hand-written on Linux and validated for ID
consistency and balanced syntax, but it has never been opened in
Xcode. If Xcode rejects it, the 5-minute fallback is:

1. In Xcode: File > New > Project > iOS App. Name it `PocketNav`,
   interface SwiftUI, language Swift, no Core Data, no tests.
2. Delete the generated `PocketNavApp.swift` and `ContentView.swift`.
3. Drag the 9 Swift files from `PocketNav/` (all except `Info.plist`)
   into the project group. Tick the app target.
4. Drag `markers/marker-1.png` through `marker-6.png` into the
   project. Tick the app target (they must be in the bundle or
   checkpoint detection is disabled).
5. In the target Info tab, add the three keys from
   `PocketNav/Info.plist` (camera text, location text,
   NSAllowsLocalNetworking). Or replace the generated Info.plist
   with this file and set `INFOPLIST_FILE` to its path.
6. In Signing and Capabilities, pick your team. Run on the phone.

## API names to verify on the first Xcode build

These were checked against the author's knowledge of ARKit,
CoreMotion, and CoreLocation, but they are the names most likely to
need a fix if memory is wrong. Check them in this order if the build
fails.

1. **Scene depth via frame semantics** (`ARSessionManager.swift`):
   `ARWorldTrackingConfiguration.supportsFrameSemantics(.sceneDepth)`
   and `config.frameSemantics.insert(.sceneDepth)`. If Xcode rejects
   `.sceneDepth` as a frame semantic on this SDK, the older form is
   the `sceneDepth` property on `ARWorldTrackingConfiguration` (set
   to `.enabled`). One of the two exists on every iOS 14+ SDK; use
   whichever compiles, and keep the support check.
2. **`ARDepthData.confidenceMap` is Optional** (`ARSessionManager.swift`,
   `depthHealth(from:)`). If Xcode says conditional binding on a
   non-optional, drop the `if let` / `guard let` around it and use
   the map directly.
3. **`simd_quatf(transform)` from a `simd_float4x4`**
   (`ARSessionManager.swift`, `Models.swift`). If the initializer
   does not exist on this SDK, build the rotation matrix first:
   `simd_quatf(simd_float3x3(...))` from the three basis columns.
4. **`ARSCNView.session` assignment** (`ContentView.swift`,
   `ARPreviewView`). Assigning an externally run session to an
   ARSCNView is supported, but if the preview stays black while
   tracking works, delete the preview view and the demo loses
   nothing: the numbers are the demo, the preview is aiming help.
5. **100 Hz IMU cap** (`SensorManagers.swift`). iPhone device motion
   tops out at 100 Hz in practice; `deviceMotionUpdateInterval =
   0.01` requests that. If the observed rate is lower on this device,
   the log still records every sample with timestamps, so the fusion
   layer is unaffected. Do not raise the request above 100 Hz.
6. **`NSAllowsLocalNetworking`** (`Info.plist`). Correct key for
   local cleartext WebSocket on iOS 14+. If the stream never
   connects while the receiver self-test passes, this key is the
   first suspect, then event Wi-Fi client isolation.
7. **`locationManager.authorizationStatus`** (instance property,
   iOS 14+). If the SDK prefers the static
   `CLLocationManager.authorizationStatus()`, swap it; behavior is
   identical.

## Friday-night checklist

Do these in order. Nothing on Saturday works if Friday night is
skipped.

- [ ] **Test the exact demo device for drift.** Walk the phone 10 m
      down a straight line and back. Trajectory length should read
      about 20 m and the end position should be near the start.
      Write down the return error: that is the real drift number for
      the pitch, not a literature value. Check the reported iOS 26.4
      drift issue on this exact phone and iOS version.
- [ ] **Verify streaming to the laptop.** Run `receiver.py`, start a
      run, walk 30 seconds, stop. The receiver must print pose
      counts and write a JSONL file with all 7 record types. Then
      pull the phone log off with the Share button and confirm the
      local file has more IMU records than the stream (100 Hz vs
      20 Hz decimation).
- [ ] **Test every kill on the real venue.** GPS denial: does the
      cloth canopy actually degrade GPS indoors, or does the venue
      have strong GPS through the roof? If the canopy does not kill
      GPS, the fallback is the SIMULATED toggle plus an honest line
      about it, or a stairwell / basement walk. Camera blackout:
      hand over the lens must push VIO to limited within a second.
      Blank wall: depth confidence must collapse visibly.
- [ ] **Print markers.** From `markers/markers.html` at 100 percent
      scale, matte paper. Check the 20 cm scale bar with a ruler.
      Print two sets: one for the course, one spare. See MARKERS.md.
- [ ] **Tape the course.** Straight rows 0.75 m apart like corn
      rows, measured with a tape measure, not by eye. The ATE ground
      truth is only as good as the tape job. Place markers facing
      the cart path (see MARKERS.md).
- [ ] **Calibrate the health thresholds.** In `HealthMonitor.swift`:
      `driftPerMeter` (default 0.02), `baseSigmaVIOOkM` (0.10),
      `goBelowSigmaM` (0.15), `slowBelowSigmaM` (0.50). Replace the
      defaults with Friday-night measurements where you have them,
      and say on stage which numbers are measured and which are
      placeholders.
- [ ] **Record a backup video of every live moment.** Kill tests,
      checkpoint crossings, the full cart run. If anything fails
      live on Sunday, the video is the demo.
- [ ] **Charge both phones, prepare a hot spare.** ARKit plus LiDAR
      plus streaming runs hot: short bursts, cooled phone between
      runs, second phone with the app installed and ready. Do not
      run the demo on a hot phone.
- [ ] **Test the cart.** Phone rigidly taped (not hand-held), lens
      unobstructed, cart rolls straight. A wobbling phone is a
      wobbling trajectory.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Build error on `frameSemantics` | SDK API difference | See verify list item 1 above |
| Camera permission prompt missing | Key missing from Info.plist | Check the Info.plist in the target, not just the file |
| Stream never connects | ATS key, wrong IP, or client isolation | Check `NSAllowsLocalNetworking`; re-check the IP from `receiver.py`; try a hotspot |
| Stream connects then drops | Event Wi-Fi flakiness | The local log keeps everything; the client auto-reconnects with backoff |
| GPS never gets a fix | Indoors, no sky view | Expected indoors. The demo leans on VIO; GPS is the coarse anchor when it has a fix |
| Depth health always 0 | Non-LiDAR phone, or scene depth unsupported | Check `sceneDepthEnabled` in run stats; run on the LiDAR iPhone |
| No checkpoint detections | Markers not in bundle, glare, too far | Check the app status message at start; matte paper, flat, within 2 m, good light |
| Trajectory jumps | Tracking loss and relocalize | The jump guard rejects steps over 0.5 m; relocalize in a textured area and re-run |
| Phone hot, frame rate drops | Sustained ARKit load | Short runs, cool the phone, use the spare |

## What is intentionally not in this build

- No app icon (blank asset catalog entry). Cosmetic; add one Sunday
  if time remains.
- No background modes. The app records in the foreground only; a
  lock or app switch interrupts the AR session and logs an event.
- No OpenCV, no ArUco decoder. Image anchors are the checkpoint
  mechanism. See MARKERS.md for the stretch goal.
- No unit tests. The verified pieces are the Python side
  (`receiver.py --selftest`, marker generation). The Swift side is
  verified by the Friday-night checklist, not by tests.
