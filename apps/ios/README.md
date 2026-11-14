# PocketNav iOS Demo App

Live phone sensor layer for PocketNav, the degradation-aware
localization integrity layer entered in Automation Challenge 1
("Maintain reliable agricultural-robot localization using multimodal
sensing") at the Precision and Digital Agriculture Hackathon, UIUC,
Nov 13-15, 2026.

## Read this first: what this is and is not

**ARKit is Apple's VIO (visual-inertial odometry). This team did not
build a SLAM system.** This app configures Apple's tracker and reads
its pose output. The team's contribution is the fusion layer, the
health monitor, and the evaluation harness that sit on top of it.
Say so on slide one, before any judge asks.

**Phone numbers do not transfer to a robot.** Phone LiDAR range is
5 m. Phone GPS is 0.5-1.8 m in open sky and far worse than RTK, and
it degrades under cover like any GNSS receiver. Report ATE on
organizer robot logs and behavior on the phone separately, with both
labeled. The phone is the deployment and calibration tier, never a
replacement for the robot sensor suite.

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
| `PocketNav.xcodeproj/project.pbxproj` | Xcode project (hand-written on Linux, uncompiled: see BUILD.md) |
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
   It prints the laptop LAN IP. Self-test any time with
   `python3 receiver.py --selftest`.
2. In Xcode: open `PocketNav.xcodeproj`, pick the iPhone, Run.
   Full steps, capabilities, and the Friday-night checklist are in
   `BUILD.md`.
3. Print markers from `markers/markers.html` (see `MARKERS.md`) and
   tape the course.
4. In the app: type the laptop IP, tap Start run, drive the cart.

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

Written on a Linux VM with no Xcode, so the Swift code is complete
but uncompiled. Every API name was checked against ARKit,
CoreMotion, and CoreLocation as known; the names the author is least
sure about are flagged in BUILD.md with what to do if Xcode
disagrees. The Python side is verified: `receiver.py --selftest`
passes and `generate_markers.py` output was checked on this VM.
