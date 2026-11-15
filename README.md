# AgHacks

Current workflow: read TRUTH.md, AGENTS.md, then WORKING_TODO.md. Main is
the sole permanent shared branch; use the branch quickstart below.

Preserve uncommitted work. Remote main and CI status require actual proof
in TRUTH.md; local checks and unsigned builds do not prove phone operation.

AgHack, Nov 13-15, 2026, Track 3, Challenge 1: localization under sensor degradation.

**Team:** Aneesh Jonnala (Technical Lead), Aritro Bhattacharjee (Domain Lead), Aarush Laddha, Ansh Codavalli

> Our robot treats only the trees that need it, and when a sensor dies it knows whether it can still find them.

**Read [`TRUTH.md`](TRUTH.md) first.** It is the team's shared source of truth for decisions, rules, deadlines, and results.

## Reused pre-event work

The app's visual styling and its obstacle-lane (Sense) tab with haptics reuse
a teammate's pre-event project, OpenCane by Aritro Bhattacharjee
(`aritroBh/OpenCane` at commit `fe86e10`, committed October 4, 2026), adapted
and edited here. The Challenge 1 localization filter, the TREAT / HOLD / STOP
gate, the CitrusFarm evaluation, the laptop controller, the laptop receiver
and the firmware were built at the event. The sound classifier was trained at
the event from public pretrained weights (EfficientAT), and the on-device
assistant is a pretrained Qwen model with no project fine tune; both are third
party starting points, not our pre-event work. We disclose this reuse and make
no eligibility claim.

Reused files, each with its source named in its header:

- Visual styling: `apps/ios/PocketNav/UI/Theme.swift`,
  `apps/ios/PocketNav/UI/TabBar.swift`,
  `apps/ios/PocketNav/UI/Components/ORLayout.swift`,
  `apps/ios/PocketNav/UI/Components/ORLaneGrid.swift`,
  `apps/ios/PocketNav/UI/Components/ORLaneTile.swift`,
  `apps/ios/PocketNav/UI/Components/ORSourceTile.swift`; the root screen
  `apps/ios/PocketNav/ContentView.swift` is new code composed the way
  OpenCane's root screen is.
- Sense tab lanes and haptics:
  `apps/ios/Logic/Sources/RoverLogic/LaneMath.swift`, `LaneReport.swift`,
  `DepthReadiness.swift`, `NearHold.swift`, `BlindShare.swift`,
  `CueDecider.swift`, `CuePatterns.swift`;
  `apps/ios/PocketNav/Depth/DepthLanes.swift`;
  `apps/ios/PocketNav/Haptics/ORHaptics.swift`.
- Their tests in `apps/ios/Logic/Tests/RoverLogicTests/`: `LaneMathTests.swift`,
  `LaneGeometryTests.swift`, `LaneReportTests.swift`,
  `DepthReadinessTests.swift`, `NearHoldTests.swift`, `CueDeciderTests.swift`,
  `CuePatternTests.swift`, `BlindShareTests.swift`; `ObstacleAdvisoryTests.swift`
  also exercises the OpenCane threshold preset.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Publishing

Build the static judge site offline with `python3 tools/web/build_static.py`.
The output is `dist/site`; use `--out /path/to/site` to choose another directory.
Vercel serves this static copy using the root `vercel.json`, with no framework
or dependency install. DESIGN size limits are binary MB: 50 total and 10 per
file. DESIGN cache lifetimes: vendor scripts 31536000 seconds (rename the
file when it changes), images 3600 seconds, because the rehearsal still and
the aerial image keep their names when the scene is regenerated.

The phone web app runs from the laptop Python server during the live demo
and is not hosted in this copy; its links open a short explanation instead.
Hardware operation and hardware claims are not part of the static publication.
Run `python3 tools/web/test_build_static.py` for offline packaging checks.

## Data (in `data/`, gitignored, never committed)

[CitrusFarm](https://registry.opendata.aws/citrus-farm/) (CC BY-SA 4.0) is stored as ROS1 bags and read with `rosbags`, so no ROS install is needed.

```bash
ONLY_SMALL=1 bash scripts/download_citrusfarm_nav.sh   # wheel odometry and RTK ground truth, all 7 sequences (~250 MB)
bash scripts/download_citrusfarm_nav.sh 06 02          # full navigation bags for chosen sequences
```

| File | Contents |
| --- | --- |
| `base_*.bag` | IMU `/microstrain/imu/data`, raw RTK `/piksi/navsatfix_best_fix`, LiDAR `/velodyne_points` |
| `odom_*.bag` | wheel odometry `/jackal_velocity_controller/odom` |
| `gt.csv` / `gt.bag` | RTK reference trajectory `timestamp,tx,ty,tz,qx,qy,qz,qw` |

Navigation subset sizes: 06 2.3 GB, 02 3.3 GB, 05 6.0 GB, 04 6.0 GB, 07 7.9 GB, 01 9.6 GB, 03 12.6 GB.
Split by sequence: tune on 01, and report only on held-out sequences.

## Mobile and hardware quickstart

The primary application target is iPhone 16 Pro. Aritro is currently
testing on iPhone 17 Pro Max, with a second reported 17 Pro available.
Physical target-phone behavior remains to be tested.

- Native project: `apps/ios/PocketNav.xcodeproj`. Connect by USB, select
  your signing team and device in Xcode, then Run.
- Hardware setup and current limits: [HARDWARE-HANDOFF.md](HARDWARE-HANDOFF.md).
- Software setup and module ownership: [SOFTWARE-HANDOFF.md](SOFTWARE-HANDOFF.md).
- Agent working rules and exact checks: [AGENTS.md](AGENTS.md).
- Checked execution list: [WORKING_TODO.md](WORKING_TODO.md).
- Verification and known failures: [SETUP-STATUS.md](docs/verification/SETUP-STATUS.md).

Branch quickstart (main is the sole permanent central branch):

```bash
git fetch origin
git switch main
git pull --ff-only
```

Fetch the reviewed consolidation after its PR lands; check TRUTH.md for
observed remote main and CI proof. Historical `hardware/phone-arduino` and
`software/bitecount` are temporary checkpoints until root confirms
retirement. Preserve uncommitted work; no reset or force-push.

## Current modules

| Path | Purpose |
|---|---|
| `apps/ios/` | PocketNav, UWB, phone logs and receiver |
| `firmware/arduino/` | Mega sonar, Serial1 mirror and Mac bridge |
| `firmware/esp32cam/` | Camera/AP and sonar UART receiver |
| `python/pocketnav/` | Localization, integrity gate and frozen evaluation |
| `python/pest_audio/` | New local insect-activity/background experiment |
| `python/wingbeat/` | Existing experimental mosquito model and sidecar |
| `python/jar/` | Feeding-activity counter, not species identification |
| `python/push/` | Ranging prototypes and tests |
| `server/` | App, dispatch queue/ledger and plumbing replay |
| `web/map3d/` | Canonical hotspot map and ingest |
| `web/sim/` | Geographic UIUC context and SYNTHETIC replay |
| `hardware/prints/` | Print sources and rendered fixtures |
| `docs/design/` | Editable OpenPencil designs and previews |

Training runs on the Mac. Phones capture inputs and test the app. The
current insect-activity model has no validated operating threshold and
abstains; diagnostic scores are not deployable crop-pest identification.
The measured replay gate currently refuses all targets, so practical
targeting and calibration remain unresolved. Read TRUTH before pitching.

Graphify has a local structural graph and `tools/codeindex/` is the
lightweight fallback. Refresh after source changes. No raw dataset/audio
files belong in Git. The old pre-reveal scaffold was removed intentionally
by the team's latest main commit; current setup does not run its deleted
`check_stack.py`.
