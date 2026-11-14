# OpenRover iOS Demo App

Live phone sensor layer for PocketNav, the degradation-aware
localization integrity layer entered in Automation Challenge 1
("Maintain reliable agricultural-robot localization using multimodal
sensing") at the Precision and Digital Agriculture Hackathon, UIUC,
Nov 13-15, 2026.

After the OpenRover port the app has four tabs (Run, Sense, Listen, Tools), laptop
pairing by QR code, a 21 class sound classifier and a composed local assistant.
[What changed, how to run it and what is verified](../../docs/verification/OPENROVER-PORT.md)
is the place to start; the sections below describe the sensor layer underneath.

## Read this first: what this is and is not

**ARKit is Apple's VIO (visual-inertial odometry). This team did not
build a SLAM system.** This app configures Apple's tracker and reads
its pose output. The team's contribution is the fusion layer, the
health monitor, and the evaluation harness that sit on top of it.
Say so on slide one, before any judge asks.

**Phone measurements do not transfer to a robot.**
~~Phone LiDAR range is 5 m. Phone GPS is 0.5-1.8 m in open sky.~~
Struck: these absolute performance claims were not measured on the local
handsets or venue. Local LiDAR reach and GPS error are UNMEASURED until
tested against references. Apple confirms hardware capability, not this
app's accuracy: [iPhone 16 Pro specifications](https://support.apple.com/en-us/121031).
Report organizer-replay ATE and observed phone behavior separately, with
provenance labels. The phone does not replace the robot sensor suite.

**PROVED vs COMPUTED.** Nothing about accuracy in this folder is
proved. Accuracy is measured against the taped course and the ArUco
checkpoints. The depth health fractions, trajectory length,
per-source health scores, and the uncertainty readout are COMPUTED
live from sensor data using the heuristics in `HealthMonitor.swift`.
They are estimates, not proved bounds. Thresholds are starting
values to calibrate Friday night against the real venue.

## What the app does

~~Fleet: iPhone 16 Pro is the brain and base iPhone 17 is the anchor; role chosen from LiDAR.~~
Struck Nov 13: physical test phone choices changed (e.g. multiple Pro
models with LiDAR), and LiDAR is a capability, not a UWB role. The
primary compatibility target remains iPhone 16 Pro. The UWB role is
now selected explicitly in the UI before starting a run: choose
Brain (cart) on the cart phone and Anchor (fixed) on the other.

A phone running as Brain (cart)
taped to a rolling cart drives a tape-marked
course with printed ArUco-style checkpoints. The app streams pose,
depth health, IMU, GPS, and checkpoint events to a laptop over a
local WebSocket, and logs everything to a local file as backup. A
health monitor scores each source (GPS, VIO, LiDAR), quarantines dead
sources, and drives a go / slow / stop recommendation from a live
uncertainty estimate.

## Phone handoff instructions

1. Connect both phones and the laptop to the same Wi-Fi network (or laptop hotspot).
2. Start the pose receiver on the laptop (port 8765) and token relay (port 8766).
3. Open PocketNav on both phones and enter the reachable laptop IP and port 8765.
4. Select the explicit UWB role on each phone before Start:
   - Cart phone: choose Brain (cart)
   - Fixed tripod phone: choose Anchor (fixed)
5. Tap Start run on both phones. iPhone 16 Pro remains supported as primary compatibility target.

DESIGN recommended pairing: iPhone 16 Pro as Brain and regular iPhone 17
as Anchor. The current iPhone 17 Pro Max plus iPhone 17 Pro pair also uses
explicit complementary roles; physical ranging must still be observed.
See [phone pairing and manual QA](../../docs/verification/PHONE-PAIRING.md)
for Apple capability sources, fixed-anchor survey notes, exact setup
commands, and the manual checks. LiDAR never assigns a role.

```
PocketNav (this app, cart phone)            Laptop
+----------------------------+            +------------------+
| ARKit world tracking       |  WebSocket | receiver.py      |
|  6DoF pose, tracking state |  ws://     |  writes run      |
|  LiDAR depth + confidence  | <port 8765>|  JSONL files     |
|  mesh anchors (optional)   +----------->|                  |
| CoreMotion IMU (100 Hz)    |  JSONL     | Python integrity |
| CoreLocation GPS + h_acc   |  records   | layer + fusion   |
| Image-anchor checkpoints   |            | + dashboard      |
| Health monitor + UI        |            | (separate module)|
+----------------------------+            +------------------+
| Local JSONL log (full rate, backup)     |
+-----------------------------------------+
```

## File map

| File | What it is |
|---|---|
| `PocketNav/PocketNavApp.swift` | App entry point, creates the DemoController |
| `PocketNav/ContentView.swift` | Health UI: uncertainty readout, health bars, kill toggles, stream controls |
| `PocketNav/Models.swift` | Shared JSONL message schema (the contract with receiver.py and the fusion layer) |
| `PocketNav/ARSessionManager.swift` | ARKit session: pose, tracking state, depth health, mesh anchors, image-anchor checkpoints |
| `PocketNav/SensorManagers.swift` | CoreLocation GPS and CoreMotion IMU sampling |
| `PocketNav/HealthMonitor.swift` | Per-source health scoring, quarantine state machine, uncertainty heuristic |
| `PocketNav/StreamClient.swift` | WebSocket client (URLSessionWebSocketTask) with auto-reconnect |
| `PocketNav/LocalLogger.swift` | Local JSONL backup log, full rate |
| `PocketNav/DemoController.swift` | Wiring: owns all managers, builds records, runs the 1 Hz health tick |
| `PocketNav/Info.plist` | Camera and location usage text, local-networking ATS exception, ARKit requirement |
| `PocketNav.xcodeproj/project.pbxproj` | Xcode project; current build evidence is in docs/verification/SETUP-STATUS.md |
| `Assets.xcassets/` | Asset catalog (app icon intentionally blank for the weekend) |
| `receiver.py` | Laptop WebSocket receiver, stdlib only, writes run JSONL files |
| `generate_markers.py` | Marker generator, stdlib only, plus optional true-ArUco mode |
| `markers/` | Generated marker PNGs, print sheet, manifest |
| `BUILD.md` | Exact Xcode steps, capabilities, Friday-night checklist, API verify list |
| `MARKERS.md` | Marker generation, printing, placement, ArUco stretch goal |
| `uwb/UWBModels.swift` | UWB reading, quality estimator, stale detector, relay token validation, `uwb` record (in the target) |
| `uwb/UWBRanging.swift` | NearbyInteraction peer session sharing the ARKit session (in the target, UNTESTED on device) |
| `uwb/checks/main.swift` | UWB regression check, plain Swift, runs on the Mac (not in the target) |
| `uwb/UWB-TEST.md` | Two-phone tape-measure protocol; the only source of a UWB number |
| `acoustic/` | Chirp homing prototype, not in the target |

## Stream schema

One JSON object per line (JSONL). Every record carries `t` (Unix
epoch seconds), `t_mono` (monotonic seconds since boot, the only clock
used for intervals), `seq` (per-run counter), `type`, and `run_id`.
The full schema with field types lives in `Models.swift`; the laptop
receiver writes the phone's records verbatim, so the receiver file
matches the phone log.

| Type | Rate | Contents |
|---|---|---|
| `session_start` | once per run | device, iOS version, config (scene depth, mesh, markers), honesty note |
| `pose` | 10 Hz | ARKit camera position/quaternion/euler, tracking state, depth health, mesh anchor count, trajectory length |
| `imu` | 100 Hz logged, 20 Hz streamed | user acceleration, gravity, rotation rate, attitude quaternion |
| `gps` | about 1 Hz | lat, lon, altitude, horizontal/vertical accuracy, speed, course, valid flag |
| `checkpoint` | on detection | checkpoint id, anchor pose, first-seen flag, detection count |
| `health` | 1 Hz | per-source state/score/detail, quarantined list, simulated-dead list, sigma, recommendation |
| `event` | as needed | session markers and warnings (interruptions, jump rejects, missing markers) |
| `uwb` | per NearbyInteraction update | peer id, distance, direction, horizontal angle, quality; EDM local/peer capability and request; `edm_active` always null (no SDK signal). Missing values are explicit null. Log and stream only; the scored Python filter does not consume it |

Coordinate frame: ARKit world frame, right handed, Y up, origin at
session start, meters. GPS is sent as raw lat/lon plus accuracy; the
fusion layer on the laptop converts to a local ENU frame relative to
the session origin. The phone never sends a fused pose.

## Health monitor

Each source scores 0.0 to 1.0 from live data:

- **GPS:** from `horizontalAccuracy`. 2 m or better scores 1.0, 10 m
  or worse scores 0, linear between. No fix for 5 s scores 0.
- **VIO:** from the ARKit tracking state. Normal scores 1.0, limited
  scores 0.2-0.4 by reason (insufficient features is worst), not
  available scores 0.
- **LiDAR:** the depth health fraction itself (fraction of confidence
  map pixels at medium/high confidence). A blank wall collapses it,
  and the collapse is the signal.

State machine with hysteresis: a source in the bad band (score under
0.25) for 1.0 s continuously is quarantined and excluded from fusion;
reintegration needs 2.0 s of continuous good scores. Degraded sources
get inflated covariance in the fusion layer.

Uncertainty readout (COMPUTED heuristic): base sigma from the best
live source (0.10 m when VIO is healthy, GPS accuracy radius when VIO
is out, 2.0 m when nothing is healthy) plus a drift term of 0.02 m per
meter traveled since the last anchor (good GPS fix or checkpoint),
capped at 1.0 m. Recommendation: under 0.15 m GO, under 0.50 m SLOW,
else STOP. Calibrate the drift rate and the base sigmas Friday night
against the taped course.

## Kill tests

The real stage moments are physical, no code needed:

1. **GPS denial:** slide the cart under a cloth-draped table (the
   canopy). GPS accuracy balloons or fixes stop; the monitor
   quarantines GPS; VIO carries the pose.
2. **Camera blackout:** cover the lens with a hand (dust storm). VIO
   degrades; uncertainty widens honestly.
3. **LiDAR dropout:** point the phone at a blank white wall
   (texture-poor row). Depth confidence collapses; the health bar
   drops from computed data.

For rehearsal only, the UI has SIMULATED kill toggles (one per
source) that force a source dead in software. They are always labeled
SIMULATED in the UI and in the stream, so a rehearsal kill is never
mistaken for a real sensor failure.

## Rates and limits, stated plainly

- IMU: iPhone caps device motion at 100 Hz in practice. The app
  requests 0.01 s intervals and asks for no more.
- Pose: 10 Hz stream. The cart moves under 1 m/s, so 10 Hz loses
  nothing and keeps Wi-Fi load low.
- Depth map: 256x192, read for the confidence fraction only. No depth
  pixels are streamed.
- LiDAR: 5 m range, degrades in direct sunlight. An open field reads
  as low depth confidence; that is the sensor telling the truth.
- GPS: 0.5-1.8 m in open sky, far worse than RTK. It is a coarse
  global anchor, never row-following.

## How to run

1. On the laptop: `python3 receiver.py` (stdlib only, no install).
   It prints the pairing URL and a QR code in a terminal. Self-test any time with
   `python3 receiver.py --selftest`.
2. In Xcode: open `PocketNav.xcodeproj`, pick the iPhone, Run.
   Full steps, capabilities, and the Friday-night checklist are in
   `BUILD.md`.
3. Print markers from `markers/markers.html` (see `MARKERS.md`) and
   tape the course.
4. In the app: connect to the laptop, tap Start run, drive the cart.

Start the receiver with `python3 receiver.py`, then scan the displayed code.
On the phone use Tools, Laptop, "Scan laptop code", or the iPhone Camera app, then confirm on the phone.
For a phone hotspot, use `--advertise-host HOST` with the laptop address reachable from that phone; `--no-qr` hides the code.
Scanning on a real phone is UNTESTED until the lead runs it.

## Stretch goals (do not let these block the core demo)

- **True ArUco ID decoding:** the markers can be generated as real
  DICT_4X4_50 codes (`generate_markers.py --aruco`), but decoding the
  IDs on the phone needs an ArUco detector (OpenCV or a Vision-based
  path). Image anchors are the fallback and the default; they need no
  extra dependency and already identify each checkpoint.
- **Mesh loop closure:** mesh anchors are counted today; using
  revisits for drift correction lives in the Python fusion layer.
- **Multi-phone shared map:** out of scope for this module.

## Status

~~The Swift code is uncompiled because it was authored on Linux.~~
Struck: local unsigned builds and a signed base-app installation and launch
on the selected test handset have since been observed. That base-app
installation does not prove the installed OpenRover model-enabled update (launch verified; model loading under memory investigation), model
loading, two-phone ranging, or acoustic operation.
[Current verification evidence](../../docs/verification/SETUP-STATUS.md)
separates builds, installed app versions, device actions, and physical
checks. [BUILD.md](BUILD.md) describes installation; the
[phone pairing checklist](../../docs/verification/PHONE-PAIRING.md)
keeps unobserved checks open.

## Optional raw audio bench (experimental)

The main screen's `Audio bench (experimental)` button opens a separate
collection sheet. Opening it requests no microphone access. Tap Record
ambient or Capture chirp to request permission and start. DESIGN capture
caps are 10 s ambient and 2 s chirp. Stop keeps partial samples with INVALID
integrity. The chirp is one DESIGN low-amplitude 5 ms cosine/Hann probe,
18 to 22 kHz, emitted only after input samples arrive. Use low device
volume; it may be audible. Built-in mic and speaker are required; disconnect
external audio. Actual rate is read back; unsupported chirp rates fail
closed under the Python EchoConfig 0.95 Nyquist rule.

`Share capture + diagnostic` exports the raw first input channel, matching
sidecar, and separate diagnostic JSON when its save succeeds.
Files remain in Documents/AudioBench under unique directories. No prior
capture is overwritten. Failed saves retain bounded samples for Retry save;
dismissal requires confirmation before discarding an unsaved capture.
Route, interruption, inactive-app, missing sample-time, or dropped-frame
conditions invalidate captures. JSON records actual route, rates, hardware
identifier, input/output latency and sample timeline; latency is metadata
only, never a time-of-flight correction. The label is unknown and
`data_label` is `UNVALIDATED` until the operator verifies provenance.

For physical testing, record the displayed handset model and OS, save an
ambient clip, share both files, and check the sample rate, sample count and
integrity sidecar on the Mac. For the optional chirp bench, use a fixed
phone and tape-measured reflector positions under the separate
[calibration protocol](../../docs/AUDIO-CALIBRATION.md). Preserve raw captures
and note route, volume, orientation and environment. After a capture is
saved, a bundled Core ML model runs an off-main acoustic diagnostic. Its
operational output stays uncertain; a raw score is not a calibrated
probability or species identity. An explicit button can pass that
structured observation to the separately loaded local text assistant.
Neither model has treatment authority. No training, echo detection,
calibration, range, fusion or spray action is added. Physical acoustic
performance remains UNTESTED and range UNMEASURED. Model load and
generation on a handset require their own observed checks.

COMPUTED/SYNTHETIC policy check, no microphone or speaker access:

```sh
swiftc -o /private/tmp/bitecount-audio-checks apps/ios/PocketNav/AudioBenchPolicy.swift apps/ios/audio-checks/main.swift
/private/tmp/bitecount-audio-checks
```
