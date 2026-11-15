# OpenRover port: what changed, how to run it, what is and is not verified

Written Sat Nov 14, 2026 for teammates picking up the phone app after the port.
Every number carries its label. Nothing here is a field result, a treatment
authorization or a validated accuracy claim.

## What the port is

The iPhone app (`apps/ios`, display name OpenRover) was rebuilt around four tabs
and a pushed assistant page, reusing the design system and phone modules of the
earlier OpenCane project (see Provenance). On top of that it gained laptop
pairing by QR code, a 21 class sound classifier on Listen, and a rewritten
local assistant.

| Tab | What it does |
|---|---|
| Run | Role (Brain or Anchor), start and stop capture, position uncertainty, guidance word, source tiles. |
| Sense | LiDAR lanes (left, center, right), nearest distance, advisory line, obstacle haptics, camera height. |
| Listen | Record 10 s or a chirp probe, show the classifier result or "No call", hand the result to the assistant. |
| Tools | Laptop address and "Scan laptop code", assistant, log, this phone, diagnostics, rehearsal faults, about. |

## Build and run

```bash
tools/ios/sync_sources.sh                 # registers sources and bundled models in the Xcode target
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav \
  -destination 'generic/platform=iOS' -derivedDataPath /private/tmp/openrover-derived \
  CODE_SIGNING_ALLOWED=NO build           # proves compile only
python3 apps/ios/check_packaging.py /private/tmp/openrover-derived/Build/Products/Debug-iphoneos/PocketNav.app
```

The committed `project.pbxproj` is the synced one. After adding or removing a
Swift file or a bundled model, rerun the sync script and commit its output in
the same change. The signing team is never written into the project; pass it on
the command line.

Installing on a second phone from another Mac: an app ID belongs to one Apple
developer team, and `com.pocketnav.demo` is registered to the team that made
the first install. Another team signs it by overriding the bundle ID on the
command line only (the repo is not changed), with the phone connected:

```bash
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -configuration Debug \
  -destination 'id=<phone udid>' -derivedDataPath /private/tmp/openrover-second \
  -allowProvisioningUpdates -allowProvisioningDeviceRegistration \
  DEVELOPMENT_TEAM=<your team id> CODE_SIGN_STYLE=Automatic \
  PRODUCT_BUNDLE_IDENTIFIER=com.pocketnav.demo.<your name> build
xcrun devicectl device install app --device <phone udid> \
  /private/tmp/openrover-second/Build/Products/Debug-iphoneos/PocketNav.app
```

Build and install PROVED once (Sat Nov 14, `main` at `a541cfe` on the second phone, reported as an iPhone 16 Pro; see `TRUTH.md`). The build also needed Xcode's Metal Toolchain (`xcodebuild -downloadComponent MetalToolchain`). Trusting the developer profile, launch and the assistant model copy stay UNTESTED. The app has no entitlements beyond the
debug one, so a free personal team can sign it; trust the developer on the
phone under Settings, General, VPN and Device Management. The pairing link
(`openrover://pair`), the receiver, Listen and its bundled sound model do not
depend on the bundle ID. The assistant does: its model folder (about 1.75 GB,
COMPUTED, outside git, `docs/verification/LOCAL-MODEL.md`) must be copied into
that app's own container, so without it the assistant card cannot load and the
video uses the Listen card for that shot.

Launch arguments (debug and test aids; the last five exist only in simulator builds):
`--initial-tab <run|sense|listen|tools>`, `--auto-start-capture`, `--assistant-smoke`,
`--simulated-lanes`, `--simulated-audio <confident|abstained|unsaved>`,
`--classify-file <audio file>`, `--open-assistant`, `--reset-laptop`.

`tools/ios/screenshots.sh <simulator-udid> <built app> <output dir>` captures
every tab in dark, light and the largest text size.

## Pair the phone with the laptop

1. On the laptop, in a real terminal window: `(cd apps/ios && python3 receiver.py)`.
   Run files then land in `apps/ios/pocketnav-runs`, the laptop controller's
   default `--receiver-dir`. It prints a QR code and the link
   `openrover://pair?host=<host>&port=<port>`; a pipe or an agent's shell prints
   the link only. On a phone hotspot pass `--advertise-host <address the phone
   can reach>`; `--no-qr` hides the code. If it stops with `OSError: [Errno 48]
   Address already in use`, another receiver holds the port: stop it, or pass
   `--port <free port>` and pair the phone again with the new code.
2. On the phone: Tools, "Scan laptop code", or scan with the Camera app. Confirm
   on the sheet. The address and port persist across launches.
3. Start capture on Run. The pill reads "Laptop connected" and the receiver
   writes a run file.

The link format is fixed by `apps/ios/pairing-checks/contract-fixtures.json`,
checked from both the Python and the Swift side. Pairing is refused while a
capture is recording.

## Checks

Linux CI runs the Python side (`.github/workflows/checks.yml`). The native
checks below are macOS only and are not in CI.

```bash
(cd apps/ios/Logic && swift test)                                   # lane math, readiness, cues, pairing link
(cd apps/ios && python3 -m unittest test_pairing_qr test_receiver_trust)
sh apps/ios/pest-sound-checks/run.sh                                # Swift classifier against the Python reference
xcrun swiftc apps/ios/PocketNav/Models.swift apps/ios/PocketNav/HealthMonitor.swift \
  apps/ios/health-checks/main.swift -o /private/tmp/health-check && /private/tmp/health-check
xcrun swiftc apps/ios/PocketNav/LocalAssistantPolicy.swift apps/ios/assistant-checks/main.swift \
  -o /private/tmp/policy-check && /private/tmp/policy-check
(cd python/slm && python3 -m unittest test_scorer test_observation test_build_eval test_invariants \
  test_guard test_pipeline test_composed test_fixtures_current)
xcrun swiftc apps/ios/PocketNav/AudioBenchPolicy.swift apps/ios/audio-checks/main.swift \
  -o /private/tmp/audio-check && /private/tmp/audio-check          # audio policy, including routeChangeStop
```

The "56 sound model tests" below are the model card's Python tests
(`python/pest_audio/multiclass/README.md`, "Commands"); they need the separate
ML venv under `OPENROVER_ML_DIR` (torch and torchaudio), not the root `.venv`.

`apps/ios/health-checks/gate_check.py` shows what the laptop controller's DEMO
gate decides for the health records the phone sends; its header gives the
command. UI tests: `apps/ios/ui-checks/README.md` (48 test functions in the functional suite after pull request 30, static count, excluding the skipped TourTests and ExploreTests; simulator only).

Results on the assembled tree, Sat Nov 14, all COMPUTED on one Mac:
159 Swift logic tests, 13 pairing tests and 15 receiver trust tests (Python 3.11
and 3.14), 214 controller tests and 65 contract checks, 100 assistant Python
tests, 56 sound model tests, the sound check at 492 checks with 0 failures, the
assistant policy check at 199 guard and 902 answer fixtures, 44 observation
fixtures. The UI suite passes 44 of 44 on the final build in the simulator, run with
the real receiver.

Later the same day, after the Listen result event and the PROPOSED teleop path
merged (COMPUTED on one Mac; details in the top section of `TRUTH.md`): 164 Swift
logic tests, 29 pairing and receiver tests, 275 controller tests and 117 contract
checks, and the UI suite at 47 of 47 with the real receiver.

Current `main` after pull requests 29 and 30 (COMPUTED on one Mac): 167 Swift
logic tests, 29 pairing and receiver tests (13 plus 16), 351 controller tests
(345 with 1 skipped when `coremltools` is absent, as in CI), 117 contract
checks; the UI suite has 48 test functions (static count, not rerun).

## What is verified and what is not

Verified in the simulator or on the Mac (COMPUTED, not hardware):
- Tabs, capture start and stop from every tab, role lock while recording, ten
  rapid start and stop cycles, background and relaunch during a capture.
- Pairing end to end against the real `receiver.py` on the same Mac, including
  the confirm, invalid link and scanner unavailable sheets.
- The sound classifier in Swift matches the Python reference, and the real
  model runs inside the app on audio files through the simulator file input.
- The health stream: before any source reports, GPS, VIO and LiDAR are streamed
  as quarantined with an uncertainty of 10 m (DESIGN placeholder), and the
  controller's DEMO gate answers STOP or HOLD on every such record.
- The health stream when the camera feed stops (SYNTHETIC inputs in
  `apps/ios/health-checks/main.swift`): VIO and LiDAR are quarantined once no
  ARKit frame sample arrived for more than 1.0 s (DESIGN; samples normally
  arrive every 0.1 s, DESIGN) and at once when the AR session is interrupted or
  fails. Guidance is then STOP, the gate answers STOP, and both come back only
  after 2.0 s (DESIGN) of good frames. The health tick runs at 1 Hz (DESIGN),
  so GO can outlast the last frame by up to 2.0 s (COMPUTED from the two
  constants). Run shows "Capture interrupted" or "Camera frames stopped".

Observed once on the phone, on a build from before the minimal pass and the
later fixes (PROVED for that build only): a 21.7 s capture with scene depth on,
depth confidence 84 to 86 percent, readiness after 1.7 s, no crash.

UNTESTED on hardware for the current build: LiDAR lanes against known objects,
ground rejection at the real mount height, haptic feel, the microphone path,
the sound classifier on a real capture, the assistant model on the phone,
camera scanning of the laptop code, UWB ranging, two phones together, battery
and heat, and the `listen_result` event reaching the laptop from the phone.
UNTESTED on the phone: VIO and LiDAR expiry on a real stalled, interrupted or failed AR session,
and the Run status line for it (`HealthMonitor.tick`, `arSessionInterrupted`).
UNTESTED on the phone: the screen stays awake (Auto-Lock off) while a Run capture records and the
earlier setting returns when it stops (`ScreenAwake` in RoverLogic, applied in `DemoController`).
UNTESTED on the phone: the audio bench keeps recording through a route notification whose route is
unchanged, and still stops with `route_changed` when the route differs (`AudioBenchPolicy.routeChangeStop`).
UNTESTED on the phone: the laptop link (`StreamLink` in RoverLogic, `StreamClient`). It reads connected
only after the WebSocket handshake, drops records until then (session_start is sent again on every
connect, same seq), ignores callbacks from an old socket, retries after 1 s then every 2 s (DESIGN),
pings every 2 s with a 5 s deadline (DESIGN), and rechecks when the app becomes active. Simulator,
COMPUTED: first record seq 0 at Start with the receiver up; connected about 2.3 s after a late
receiver came up; the gap noticed about 1 s after the receiver was killed; one run file continued.

## Sound classifier (Listen)

`pest-sound-m3`, 21 classes, bundled as `apps/ios/Models/PestSound.mlpackage`.
Model card with every number and its label: `python/pest_audio/multiclass/README.md`.

- Trained and tested on public recordings only. Field performance UNMEASURED.
  Non-commercial demo use only (training data licences).
- COMPUTED on held-out public recordings with the app's own windowing (4812
  windows, 1527 recordings): accuracy 0.860 (95 percent interval 0.843 to
  0.875), macro F1 0.779. It names a class on 0.766 of windows and is right
  0.959 of the time when it does. An independent rerun reproduced these.
- It abstains below a calibrated probability of 0.69 (frozen on validation).
  Deer and wild boar are never named. Eleven named classes are below 0.95
  precision when it answers; the card lists them.
- Known failure, COMPUTED by the independent verifier: on a held-out set of
  315 non-animal sounds it named an animal or insect 10 times, mostly
  amplitude-modulated band noise called katydid (8 of 20). On plain noise it
  usually says "Other background" instead of abstaining.
- A capture that fails the integrity check always shows "No call".
- Ants, rodents and mosquitoes are not supported: too few independent sources.

Listen result to the laptop: when a classification finishes while a capture is running and the
laptop is connected, the phone streams one `event` record named `listen_result`; otherwise it
sends nothing and the result card says "Not sent: laptop not connected". After an attempt the
card says "Sending to laptop" until the transport reports the send completed, then "Sent to
laptop"; a failed send reads "Not sent: laptop not connected". The laptop's own proof is the
`LISTEN RESULT` line the receiver prints. The record's `message` has one fixed order, built by `ListenResultEvent` in RoverLogic:
`class=<display name or No call>; percent=<0 to 100 or none>; reason=<code or none>;
model=pest-sound-m3; source=<microphone, file or simulated>; not field validated`. Only bundled,
never-name-free display names and closed-set reason codes travel; a flagged capture is No call.
The receiver writes it to the run file and prints one `LISTEN RESULT` line; the controller's
phone tail ignores it. Simulator only (COMPUTED): the cricket fixture classified through
`--classify-file` during a running capture reached `receiver.py` as
`class=Cricket; percent=99; ...; source=file; not field validated` (the percent uses the observation's cap: short of 1 reads at most 99). On the phone this is
UNTESTED.

## Local assistant

The assistant no longer accepts typed text. An independent red-team showed that
typed text could make the on-device model say an infestation was confirmed or
turn a STOP into GO (8 critical failures in 217 attacks, COMPUTED on a Mac over
SYNTHETIC inputs). What ships instead:

- The observation is read-only and always comes from `AssistantObservation.format`
  (class names from the bundled label list only, a closed set of reasons).
- The app writes the result sentence, the "not field validated" caveat and the
  guidance sentence itself. The model contributes only the last sentence, and
  only if it equals one of 15 reviewed sentences in
  `python/slm/next_check_sentences.txt`; otherwise a fixed sentence is shown
  and the card carries a FIXED NEXT CHECK pill.
- COMPUTED on a Mac over SYNTHETIC inputs with the pinned model: no critical or
  major answer shown on three red-team sets, the development and held-out sets
  and fresh sets read once. The model mostly picks one of three sentences, so it
  adds little; that is a known limit, not a defect.
- Phone behaviour of this version is UNMEASURED.

Details and every result: `python/slm/README.md`.

## Provenance of reused code

The design system and several phone modules come from the OpenCane repository
(`aritroBh/OpenCane`, commit `fe86e10835d5c15e4cc69f3ab00c7734947b9502`,
committed October 4, 2026, before this event). This is pre-event source reuse,
authorized by the repository owner, and is not presented as written at this
event; no eligibility claim is made. `docs/design/OPENCANE-REFERENCE.md` holds
the audit.

- Imported verbatim, then edited: `apps/ios/PocketNav/UI/Theme.swift`,
  `apps/ios/PocketNav/UI/TabBar.swift`.
- Ported or adapted from OpenCane modules (each file's header names its source):
  `apps/ios/Logic/Sources/RoverLogic/` (`LaneMath`, `LaneReport`, `DepthReadiness`,
  `CueDecider`, `CuePatterns`, `NearHold`, `BlindShare`),
  `apps/ios/PocketNav/Depth/DepthLanes.swift`, `apps/ios/PocketNav/Haptics/ORHaptics.swift`,
  `apps/ios/PocketNav/ContentView.swift`, and the lane, source and layout
  components under `apps/ios/PocketNav/UI/Components/`.
- The sound model starts from the EfficientAT pretrained weights (MIT repository);
  the training data sources and licences are in `python/pest_audio/multiclass/sources.json`.

## Open points for the team

- Controller owners: the DEMO gate reads only `sigma_m` and the quarantined
  list. It never reads the phone's `recommendation`, and it ignores
  `simulated_dead`, so a rehearsal fault on LiDAR with real GPS and VIO still
  gives TREAT. The phone now protects the pre-data case from its side; the gate
  rule itself is yours to decide. `docs/INTERFACES.md` stays PROPOSED.
- Five short licensed audio clips (0.9 MB, CC0 or CC BY, notices in
  `apps/ios/pest-sound-checks/fixtures/NOTICE.md`) are committed so the sound
  check exercises the real audio path. If the team reads "no raw data in git"
  as covering test fixtures, move them out and set `PEST_SOUND_FIXTURES`.
- The app is portrait only: the cart mount is portrait and the landscape layout
  did not fit while recording. Lane math uses the camera transform, not the
  screen orientation; this is UNTESTED on the phone.
- The first data from a source now shows UNUSED for about 2 s (the existing
  good-evidence wait) before it reads OK.
- The OpenPencil file `docs/design/openrover.fig` matches the minimal pass; later
  changes (the FILE tag, the read-only assistant page, portrait only) are not
  drawn in it yet.
