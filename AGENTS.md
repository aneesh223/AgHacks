# AGENTS.md: start manual for AgHacks (BiteCount Auto)

Read this before you write code, run an eval, or open a PR. It is
the only agent manual; `CLAUDE.md` and `.cursor/rules/bitecount.mdc`
only point here. TRUTH.md is the only place numbers live.

## Read order

1. `FULL-CONTEXT.md`: the Friday night handoff. HISTORICAL context:
   its counts and pass claims describe the old build workspace, not
   this checkout.
2. This file: rules, map, commands.
3. `TRUTH.md`: the evidence ledger. If a number is not there, do
   not quote it.
4. `PLAN.md`: current status and the weekend schedule.
5. `docs/verification/SETUP-STATUS.md` (root writes it): what was
   actually run in this checkout, with exit status. Historical suite
   counts below are not current pass evidence; that file is.

## What we intend vs what is implemented

Team intent (the pitch, docs/FINAL-IDEA.md): a push cart with a
LiDAR phone fuses GPS plus wheel odometry plus IMU, quarantines bad
sensors, and gates every target TREAT / HOLD / STOP on the 95
percent position error vs a 5.0 m tolerance (DESIGN). Organizer
data is primary; CitrusFarm is the stand-in.

Implemented replay (python/pocketnav): GPS fixes plus odometry
propagation increments, with optional SYNTHETIC loop closures.
There is no independent IMU stream in the current replay; the
`imu_drift` fault injects a bias into the propagation increments.
Do not describe the replay as a validated GPS plus wheel plus IMU
filter. Keep the two descriptions separate in every doc and slide.

Deadlines (DESIGN, Central time): iOS cut Sat 10:00, hardware cut
Sat 14:00, feature freeze Sat 22:00, done Sun 12:00, finals Sun
13:00. Nothing changes after done-o-clock.

## Repo map

| Path | Owns |
|---|---|
| `apps/ios/` | Canonical iOS path. PocketNav Xcode project (UWB Swift sources are linked into the target), `receiver.py` (pose receiver) plus `test_receiver_trust.py`, `uwb/`, `acoustic/` Swift. |
| `firmware/arduino/mega_sonar/mega_sonar.ino` | Canonical Mega sonar sketch. `firmware/arduino/bridge.py` is the Mac USB bridge. |
| `firmware/esp32cam/esp32cam/esp32cam.ino` | ESP32-CAM sketch: Wi-Fi AP, MJPEG, sonar API. |
| `python/pocketnav/` | Package `pocketnav/`: `fusion` (filter), `health` (quarantine), `gate` (TREAT/HOLD/STOP), `faults`, `challenge1` (scored eval), `organizer` (CSV loader), `navigation`. Drivers: `run_challenge1.py`, `run.py`, `run_nav.py`. |
| `python/jar/` | Jar impulse counter. Feeding activity only, never species. |
| `python/wingbeat/` | Wingbeat classifier, `sidecar.py`, 3-seed ensemble in `out/`. |
| `python/push/` | `fusion/` range fusion, `acoustic/`, `vlm/` (stretch), `uwb/token_relay.py`. |
| `python/forecaster/` | Research context, cut from the demo. |
| `server/app/` | BiteCount web app (Listen, Map, Decide), Node `core.js` tests. |
| `server/dispatch/` | Task queue, state machine, treatment ledger. |
| `server/integration-bridge/` | E2E runner, being rewired off the cut PocketGuard. |
| `web/map3d/` | Canonical 3D map, `ingest.py`, hotspot contract. |
| `web/sim/` | UIUC simulation (SYNTHETIC replays), separate from the measured score. See "Simulation" below. |
| `datasets/` | Fetch and convert scripts only. No raw data in git. |
| `docs/design/` | OpenPencil designs (`bitecount.fig` plus PNG and SVG exports; `simulation.fig` in progress). Editable designs, not implemented UI. |
| `tools/codeindex/` | Stdlib code index, the search fallback. |
| `hardware/prints/`, `docs/` | Print files; plans, story, research. |
| `src/`, `app/`, `scripts/`, `models/` | Aneesh's pre-reveal scaffold. Preserve as is; dormant. |

## Rules

A PR that breaks one does not merge.

1. No em dashes or en dashes in any authored file or output.
2. Every number carries a label: PROVED, COMPUTED, DESIGN,
   SYNTHETIC, ASSUMED, UNTESTED, or DEMO (definitions in
   README.md). Not run means UNMEASURED, never a guess; targets are
   DESIGN targets.
3. Grouped splits only (recording, team, sequence, time segment).
4. TDD: failing test first, then code, then the module suite green.
5. Every PR gets an adversarial review by an agent that did not
   author it, plus a rerun of the affected suites. Critical
   findings block merge.
6. A replay is a replay; a clip is introduced as recorded.
   Simulated and real data are never mixed in one number. In the
   CitrusFarm eval, GPS noise, loop closures, and LiDAR confidence
   are SYNTHETIC; ground truth and odometry are MEASURED.
7. The wrong-target rate is always quoted with its n, tolerance,
   and calibration coverage.
8. Stale claims are struck through in TRUTH.md with a reason.
9. Cuts stay cut: PocketGuard module, one-tap ordering, rootworm
   story. Do not rebuild or pitch them.
10. The repo is the shared ground truth, never a DM'd zip.

## Local tools and review

Verified on the Mac (Fri Nov 13): Claude Code responds locally and
authors source. `agy` lists models, but its headless command
permission needs a scope grant before it can run commands. OpenCode
is installed but has no configured models. The user can use Cursor
interactively. No plan may assume a paid API. An installed CLI or a
model name is not evidence of free access or quota; confirm with a
real call before planning on it.

- Implement with a local tool that actually responds.
- Review with a different agent than the author.
- Fall back to root or Muse only when local tools are demonstrably
  unavailable.
- No global installs, global hooks, or global config edits from
  this repo. Details: `docs/local-tools.md`.

## Search: Graphify first, codeindex fallback

Query the graph before reading files broadly:

```bash
graphify query "where does the gate decide TREAT"
graphify path "run_challenge1" "GateConfig"
graphify explain "decide_gate"
```

Rebuild after source edits (local AST, no API key):

```bash
graphify extract . --code-only --no-cluster
graphify cluster-only . --no-label --no-viz
graphify diagnose multigraph
```

Limits: `--code-only` skips Markdown, so docs are not in the
structural graph. A docs semantic graph needs a separate, labeled
build; it does not exist yet. Swift and Arduino coverage depends on
Graphify's parsers; check `graphify-out/GRAPH_REPORT.md` before
trusting a missing edge. Freshness: the graph is only as new as its
last rebuild; if `git log` is newer than the report, rebuild or
verify by reading the file. `.graphifyignore` lists the excluded
paths. Do not pass `--force` to shrink a graph without checking why.

Fallback, stdlib only:

```bash
bash tools/codeindex/build_index.sh .
.venv/bin/python tools/codeindex/query.py def decide_gate
.venv/bin/python tools/codeindex/query.py callers decide_gate
```

The supplied `.codeindex/index.json` came from the build VM; rebuild
it before use.

## Setup

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c "import numpy, scipy, pandas, sklearn, torch, librosa, resampy, soundfile, PIL, pillow_heif, serial, joblib, rosbags"
```

`rosbags` is needed by `datasets/citrusfarm/convert_citrusfarm.py`
for real bag conversion; its unit tests stub it. The map ingest
check also needs `ffmpeg` on PATH (m4a decode).

`pip check` plus the import line are the setup evidence.
`scripts/check_stack.py` is protected legacy scaffold: it imports
the stack, then needs absent hydraulic and sesame data and uses a
pre-reveal random split. It is NOT Challenge 1 verification and NOT
a dependency doctor; do not cite it as either.

## Test matrix

Every command runs from the repo root as pasted. Subshells keep
`cd` from compounding. Python uses the root `.venv`.

Unit and plumbing checks (also in CI). These run on generated
SYNTHETIC fixtures plus one public fixture; none is a real-data
eval and none is a gate result:

```bash
(cd python/pocketnav && ../../.venv/bin/python -m unittest discover -s tests -v)
(cd server/dispatch && ../../.venv/bin/python test_dispatch.py)
(cd server/app && node test.mjs)
(cd python/push && ../../.venv/bin/python fusion/test_range_fusion.py)
(cd python/push && ../../.venv/bin/python acoustic/test_acoustic.py)
(cd python/push && ../../.venv/bin/python vlm/test_vlm_place.py)
(cd python/push && ../../.venv/bin/python uwb/token_relay.py --selftest)
.venv/bin/python tools/codeindex/test_codeindex.py
(cd web/map3d && ../../.venv/bin/python tests/test_ingest.py)
(cd server/app && ../../.venv/bin/python test_launch.py)
(cd apps/ios && ../../.venv/bin/python -m unittest test_receiver_trust -v)
(cd datasets/citrusfarm && ../../.venv/bin/python -m unittest test_convert_citrusfarm -v)
(cd server/integration-bridge && ../../.venv/bin/python test_run_e2e.py)
(cd web/sim && node test.mjs)
.venv/bin/python web/sim/test_replays.py
```

The PocketNav suite is not data-independent: four tests in
`tests/test_pocketnav.py` read KITTI sequence 04 poses from
`python/pocketnav/data/dataset/poses/` (gitignored). CI downloads
`https://s3.eu-central-1.amazonaws.com/avg-kitti/data_odometry_poses.zip`,
checks 1309620 bytes and SHA256
`a969190799bb3fc4a15f5f0675b1ee6b7067292599b3269bdafc1e5ba883b9e1`,
and extracts only `dataset/poses/` members into that directory (see
the "Fetch KITTI pose fixture" step in
`.github/workflows/checks.yml`). Locally, run the same step. Missing
poses fail the tests; they are never skipped to get a green run.

The map ingest check generates its own SYNTHETIC jar audio with
`python/jar/jar_counter.py` `synth_signal` and needs numpy, scipy,
pillow, soundfile, and `ffmpeg` (m4a path). The integration runner
check proves plumbing isolation on DEMO hotspots and SYNTHETIC
poses only (it leaves real dispatch state untouched); it is not a
gate or localization result.

Local only (not in CI):

```bash
(cd apps/ios && ../../.venv/bin/python receiver.py --selftest)
(cd python/jar && ../../.venv/bin/python jar_counter.py validate)
```

Data-dependent evals (BLOCKED until inputs exist; back up results
first, the drivers overwrite tracked files):

```bash
cp -R python/pocketnav/results/challenge1 "/private/tmp/challenge1-$(date +%s)"
(cd python/pocketnav && ../../.venv/bin/python run_challenge1.py)
(cd python/pocketnav && ../../.venv/bin/python run_challenge1.py --organizer-dir ../../datasets/citrusfarm/organizer_csv_03)
(cd python/pocketnav && ../../.venv/bin/python run.py)
(cd python/pocketnav && ../../.venv/bin/python run_nav.py)
(cd python/wingbeat && ../../.venv/bin/python eval_ensemble.py)
(cd python/forecaster && ../../.venv/bin/python run_baseline.py)
(cd server/app && ../../.venv/bin/python test_wingbeat_e2e.py)
```

Needs: `datasets/citrusfarm/organizer_csv/` and `organizer_csv_03/`
(convert per `datasets/DATASETS.md`); wingbeat held-out data under
`python/wingbeat/data/`; forecaster raw data; app plus sidecar
running for the wingbeat endpoint check. Organizer data replaces
CitrusFarm when it arrives. The primary pipeline trains nothing.
The optional wingbeat sidecar and its full held-out evaluation stay
out of CI because they need torch and held-out data; root reports
them as local checks.

Integration runner: `bash server/integration-bridge/run_e2e.sh`.
~~BROKEN until the rewire lands (hardcoded build paths, cut
PocketGuard import).~~ Struck Fri Nov 13: it now runs from the
canonical repo in a scratch dir; `test_run_e2e.py`
checks that. It is a DEMO and SYNTHETIC replay of the plumbing, not
a gate claim. Current results: `docs/verification/SETUP-STATUS.md`.

## Platform gates (never in CI)

iOS, unsigned build (proves compile only):

```bash
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination 'generic/platform=iOS' -derivedDataPath /private/tmp/bitecount-ios-derived CODE_SIGNING_ALLOWED=NO build
```

Signing, install, and on-phone ranging are separate gates that need
a signed build and a physical phone. The UWB sources are now linked
into the target; the unsigned build result is summarized by root in
`docs/verification/SETUP-STATUS.md`.

Arduino. Reported runtime prerequisites on the Mac (Fri Nov 13):
`arduino:avr` 1.8.8 and `esp32:esp32` 3.3.11 are installed (from
`arduino-cli core list`). The Mega sketch path is
`firmware/arduino/mega_sonar/mega_sonar.ino`; its compile result is
recorded in `docs/verification/SETUP-STATUS.md`, not here. A compile
is not a hardware result.

```bash
arduino-cli core update-index
arduino-cli core install arduino:avr
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli compile --fqbn esp32:esp32:esp32cam firmware/esp32cam/esp32cam
arduino-cli board list
```

Upload only to a board identified by `board list`. Hardware stays
UNTESTED until a physical check is observed.

## Services and ports (DESIGN)

| Service | Port | Start from root |
|---|---|---|
| App server | 8000 | `(cd server/app && ../../.venv/bin/python server.py --https --port 8000)` |
| Dispatch | 8001 | `(cd server/dispatch && ../../.venv/bin/python dispatch_server.py --demo --port 8001)` |
| Sonar bridge | 8002 | `.venv/bin/python firmware/arduino/bridge.py --http-port 8002 --simulate` |
| Wingbeat sidecar | 8003 | `.venv/bin/python python/wingbeat/sidecar.py --port 8003 --ensemble python/wingbeat/out` |
| Pose receiver | 8765 | `(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765)` |
| UWB token relay | 8766 | `(cd python/push && ../../.venv/bin/python uwb/token_relay.py --port 8766)` |

The bridge's `--port` is the serial device, not HTTP; use
`--http-port`. App plus sidecar together: `bash server/app/run_with_models.sh --https`.
The iPhone mic needs HTTPS: the app generates a self-signed cert and
each phone must trust it once (see `server/app/README.md`). Phone
mic capture is not yet verified on a handset.

## Branches, PRs, CI

- No direct pushes to `main`, no force pushes, no automatic merges.
  Work on a feature branch; land through a PR with review.
- Commit subject: `module: imperative summary`. Body: test command
  and result, or eval file and numbers.
- A PR that changes a number updates TRUTH.md in the same PR.
- `.github/workflows/checks.yml` runs the unit and plumbing matrix
  above (with the checksummed KITTI pose fixture) plus repository
  checks (required files including
  `docs/verification/SETUP-STATUS.md`, the exact wingbeat checkpoint
  whitelist, dash scan, Markdown links, file size). The dash scan
  excludes generated `graphify-out/`; authored source stays strict.
  Real-data scores, Xcode signing, and hardware are separate explicit
  gates. The team GitHub account has push but not admin. No branch
  protection is known to be applied; until the repo owner enables a
  required check, it is convention, not enforcement.

## Simulation (SYNTHETIC, separate from the score)

`web/sim/` is a UIUC simulation the user requested on Fri Nov 13
(design: `docs/design/simulation.fig`, in progress). Everything it
shows is SYNTHETIC and is never mixed into a measured number. The
scored core, its priority, and the feature freeze are unchanged; the
sim does not move any deadline.

Geography: the old map frame origin `40.11038,-88.235456` in
`web/map3d/ingest.py` is an arbitrary demo frame. Do not call that
coordinate the venue. The verified OSM address centroid is
`40.0889119,-88.2393319` (Nominatim, way 138383881); the sim handles
real geography. The map lane relabels the old frame without
silently changing the coordinate contract.

## Immediate team handoffs and authoritative update

Read HARDWARE-HANDOFF.md for hardware/phone-arduino and SOFTWARE-HANDOFF.md for software/bitecount. These are WIP checkpoints, not releases. CitrusFarm is the REQUIRED PRIMARY Challenge dataset per docs/evidence/organizer-clarification.png; earlier stand-in wording is superseded. Live hardware is allowed; NCSA access is unconfirmed. Primary target is iPhone 16 Pro, current test device iPhone 17 Pro Max, and a second reported 17 Pro is available. Two Pro phones require explicit complementary roles; do not infer role from LiDAR. Follow WORKING_TODO.md for pending role/audio/simulation fixes and preserve teammates changes.
