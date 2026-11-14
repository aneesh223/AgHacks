# AgHacks: BiteCount Auto

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026.
Track 3, Automation, Robotics and Intelligent Machines. Challenge 1
(localization). Finals Sun Nov 15, 1:00pm CT.

Team: Aneesh Jonnala, Aritro Bhattacharjee, Aarush Laddha,
Ansh Codavalli.

Agents and new teammates: start with `AGENTS.md` (read order, rules,
exact commands). This README merges Aneesh's pre-reveal scaffold
README (team line, setup, layout) with the Challenge 1 direction.

## Decided direction: Challenge 1, BiteCount Auto

Our robot treats only the trees that need it, and when a sensor dies
it knows whether it can still find them.

BiteCount Auto is a Challenge 1 localization entry with a pest mission
on top. A phone hears pests and turns listening sessions into a target
list. A push cart carrying a LiDAR phone navigates to each target
through failing sensors: a filter fuses odometry, GPS, and loop
closures with per-sensor health checks that quarantine bad sensors.
At every target a gate decides TREAT, HOLD, or STOP and fall back,
from the 95 percent position error against a set tolerance. Every
decision goes in a treatment ledger. The scored core is the
wrong-target rate on held-out sequences against RTK ground truth,
versus wheel-odometry-alone and naive-fusion baselines.

Pre-reveal, the team listed five directions: A. Spray-decision
auditor, B. Uptime copilot (marked likely pick), C. Row-follow
guardian, D. Exception inbox, E. Scout-to-work-order. The challenge
reveal settled it: the entry is Challenge 1, BiteCount Auto, and the
pre-reveal directions are not the entry. `src/uptime/` and
`src/vision/` are dormant placeholders for directions the team did
not pick; their files are 0-byte placeholders except the stack check
(see Layout). Do not build on them this weekend.

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

~~`check_stack.py` verifies the stack.~~ Struck Fri Nov 13:
`scripts/check_stack.py` is the preserved pre-reveal scaffold check.
It needs the absent hydraulic and sesame data and uses a random
split, so it is not Challenge 1 verification and not a dependency
check. Setup evidence is `pip check` plus the import check in
AGENTS.md.

Challenge 1 quickstart, after setup, from the repo root:

```bash
# Scored core eval (needs datasets/citrusfarm/organizer_csv/, see datasets/DATASETS.md)
(cd python/pocketnav && ../../.venv/bin/python run_challenge1.py)

# App server (port 8000) and dispatch server (port 8001)
(cd server/app && ../../.venv/bin/python server.py --https --port 8000)
(cd server/dispatch && ../../.venv/bin/python dispatch_server.py --demo --port 8001)

# 3D map: open map3d/map.html through the app server.
```

Full test matrix, ports, and platform gates: `AGENTS.md`. What was
actually run in this checkout: `docs/verification/SETUP-STATUS.md`.

Per-module setup lives in each module README. Start with
`docs/FINAL-IDEA.md` for the full idea, `PLAN.md` for the condensed
weekend plan (`docs/BUILD-PLAN.md` is the full plan), and
`docs/INTEGRATION.md` for how the modules fit together.

## Layout

Scaffold (pre-reveal, preserved as is):

| Path | What it is |
|---|---|
| `src/uptime/` | DORMANT placeholder: uptime copilot direction (features.py, train.py, replay.py), 0-byte files, not picked |
| `src/vision/` | DORMANT placeholder: vision direction (detect.py, cam.py), 0-byte files, not picked |
| `app/dashboard.py` | DORMANT placeholder: Streamlit dashboard for the pre-reveal directions, 0-byte file |
| `scripts/check_stack.py` | REAL file, legacy: pre-reveal stack check that needs absent scaffold data; not Challenge 1 verification |
| `models/` | Model weights, gitignored |
| `data/` | Raw datasets, gitignored |

Challenge 1 (BiteCount Auto):

| Path | What it is |
|---|---|
| `apps/ios/` | PocketNav Xcode project (iPhone 16 Pro, the brain), pose receiver, plus UWB and acoustic Swift prototypes (untested on device) |
| `firmware/arduino/` | Elegoo Mega 2560 sonar sketch (`mega_sonar/mega_sonar.ino`) plus the Mac USB bridge |
| `firmware/esp32cam/` | ESP32-CAM firmware: Wi-Fi AP, MJPEG stream, sonar bridge |
| `server/app/` | BiteCount mobile web app server (port 8000) |
| `server/dispatch/` | Dispatch server: tasks, ledger, queue UI (port 8001) |
| `server/integration-bridge/` | Map to dispatch adapter plus the end to end test runner |
| `web/map3d/` | 3D hotspot map, ingest script, demo data (its default origin is an arbitrary demo frame, not the venue) |
| `web/sim/` | UIUC simulation of SYNTHETIC replays, separate from the measured score |
| `python/pocketnav/` | Localization integrity layer, gate, fault injection, Challenge 1 eval |
| `python/jar/` | Offline jar impulse counter (feeding activity) |
| `python/forecaster/` | Yield forecaster (research context, not the Automation entry) |
| `python/wingbeat/` | Wingbeat species classifier (HumBugDB) |
| `python/push/` | UWB range fusion, acoustic ranging, VLM place recognition (Python side) |
| `hardware/prints/` | 3D print files: phone mounts, Mega plate, sonar bracket, ESP32-CAM mount, gnomon, ArUco holders |
| `datasets/` | Dataset fetch and convert scripts only (no raw data in this repo) |
| `docs/` | Final idea, build plan, pitch, demo script, integration record, research notes, OpenPencil designs in `docs/design/` |
| `tools/` | Code index (search fallback to Graphify) |
| `.github/` | Pull request template, review checklist, and the `checks` workflow |

## Datasets

Pre-reveal scaffold datasets: UCI Hydraulic, CRDLD v3.0, Sesame
(Kaggle). Challenge 1 datasets: CitrusFarm (farm robot eval,
stand-in until organizer logs arrive), AGHRI (background only),
HumBugDB (wingbeat), KITTI odometry (arrival story), AGC2
(forecaster context). No raw data lives in this repo; fetch
scripts live in `datasets/` and provenance is in
`datasets/DATASETS.md`.

## Status and honesty labels

Labels used across the docs: PROVED means measured on cited public
data, a cited paper, a supplier page, or our own run on ground
truth. COMPUTED means derived from PROVED inputs by code in this
repo. DESIGN means the team's stated operating choice. ASSUMED
means a stated assumption with a value and a reason. UNTESTED means
specified but not yet run on hardware. SYNTHETIC means generated
data, never a measurement. DEMO means demo hotspot data, never a
real measurement.

Known status, Fri Nov 13 night: ~~neither iOS app has ever been
compiled (no Xcode on the build VM)~~ struck Fri Nov 13: that
described the build VM; the canonical iOS project is now
`apps/ios/` on the Mac with the UWB sources linked into the target,
and root records the unsigned build result in
`docs/verification/SETUP-STATUS.md`. A compile is not a device
test. The ESP32-CAM firmware and the Mega sonar sketch are UNTESTED
on hardware; the gate and its metrics landed Fri night and are under
active fix (see `python/pocketnav/CHALLENGE1-EVAL.md`). PocketGuard (people
tracking) was cut from the entry and is not in this repo. The
dispatch Orders and Savings UI is cut from the entry; the ledger is
the output. See `server/README.md`.

No em dashes or en dashes anywhere in this repo, by team rule.

## Provenance

The Challenge 1 tree was ported from the Friday night build
workspace into this repo layout. `PORT-MANIFEST.md` at the repo root
lists every ported file with its source path, size, and source
mtime, plus everything deliberately left out (raw datasets, venvs,
oversized files, the cut PocketGuard module) and why.
