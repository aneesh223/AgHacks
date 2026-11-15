# AGENTS.md: start manual for AgHacks (BiteCount Auto)

Read this before you write code, run an eval, or open a PR. It is
the only agent manual; `CLAUDE.md` and `.cursor/rules/bitecount.mdc`
only point here. TRUTH.md is the only place numbers live.

## Read order

1. `TRUTH.md`: current team decisions, evidence, limits, and deadlines.
2. This file: scope, rules, module ownership, and exact commands.
3. `WORKING_TODO.md`: checked status and the next authorized action.
4. `docs/verification/SETUP-STATUS.md`: local execution and remote CI
   evidence, kept separate from physical validation.
5. `PLAN.md`: execution plan. `FULL-CONTEXT.md` is dated historical
   context only; it cannot override current decisions or evidence.
6. `docs/DEMO-PLAN.md`: the PROPOSED plan for the Sunday demo video
   (beats, what is implemented for each, shot list, roles, schedule,
   fallbacks). It quotes TRUTH.md; it never overrides it.

## Current scope and exit check

Current handoff: the reviewed consolidation is on `main`; its CI passed.
The user authorized native audio capture, local model support, judge showcase
and detailed UIUC rendering. These additions require their own review/checks.
The user additionally authorized a native OpenRover workflow redesign using
OpenPencil and OpenCane as a visual reference. The user subsequently explicitly
authorized OpenCane UI and phone-module reuse. Record every imported file's
pinned pre-event provenance and event-rule disclosure; never relabel it as
written at this event or certify eligibility. Keep existing validated actions
and review imported assumptions before integration. Scope/QA is on the checklist.
The direct port is assembled in the change that carries this sentence: it was
rebuilt on top of main, builds, and passed independent review and checks.
`docs/verification/OPENROVER-PORT.md` records what changed, how to run it,
what is verified in the simulator and what remains UNTESTED on hardware.
Root owns signing, device installation, shared context and Git. Hardware
teammates own Arduino changes. Follow WORKING_TODO.md, preserve teammate
changes and the intentional pre-event scaffold deletion. Work only on an
owned checklist item with a runnable exit check. No model/feature expansion
while the current install and verification gates remain open.
Exit check: updated app installs and launches on the identified handset,
local model loading/generation is measured separately, changed modules pass
independent review, and reviewed work reaches remote main. A fresh install
does not prove microphone capture, ranging, thermal stability or field use.

## What we intend vs what is implemented

Team intent (the pitch, docs/FINAL-IDEA.md): a push cart with a
LiDAR phone fuses GPS plus wheel odometry plus IMU, quarantines bad
sensors, and gates every target TREAT / HOLD / STOP on the 95
percent position error vs a frozen 5.0 m diagnostic tolerance (DESIGN).
CitrusFarm is REQUIRED PRIMARY. Sequence 01 is tuning only; report held-out
sequences. A cited tree-spacing tolerance for a future run is pending;
never retune held-out results or relabel the existing diagnostic.

Implemented replay (python/pocketnav): GPS fixes plus odometry
propagation increments, with optional SYNTHETIC loop closures.
There is no independent IMU stream in the current replay; the
`imu_drift` fault injects a bias into the propagation increments.
Do not describe the replay as a validated GPS plus wheel plus IMU
filter. Keep the two descriptions separate in every doc and slide.

Deadlines (DESIGN, Central time): feature freeze Sat 22:00; internal
submission Sun 11:00; iKompete deadline Sun 12:00 with the title, both
leads, problem, approach, and a 2-minute unlisted video. Showcase Sun
13:00: 5-minute talk, 2-minute video, 3-minute QA. Current TRUTH decisions
supersede older schedule and done-at-noon wording.

## Repo map

| Path | Owns |
|---|---|
| `apps/ios/` | Canonical iOS path. PocketNav Xcode project, display name OpenRover (UWB Swift sources are linked into the target), `receiver.py` (pose receiver) plus `test_receiver_trust.py`, `pairing_qr.py` plus `test_pairing_qr.py` (laptop pairing code), `Logic/` (RoverLogic Swift package: lane math, readiness, cues, pairing link), `Models/` (bundled Core ML packages), `uwb/`, `acoustic/` Swift, and the macOS-only checks `health-checks/`, `assistant-checks/`, `audio-checks/`, `pest-sound-checks/`, `pairing-checks/`, `ui-checks/`. Start with `docs/verification/OPENROVER-PORT.md`. |
| `firmware/arduino/mega_sonar/mega_sonar.ino` | Canonical Mega sonar sketch. `firmware/arduino/bridge.py` is the Mac USB bridge. |
| `firmware/esp32cam/esp32cam/esp32cam.ino` | ESP32-CAM sketch: Wi-Fi AP, MJPEG, sonar API. |
| `python/pocketnav/` | Package `pocketnav/`: `fusion` (filter), `health` (quarantine), `gate` (TREAT/HOLD/STOP), `faults`, `challenge1` (scored eval), `organizer` (CSV loader), `navigation`. Drivers: `run_challenge1.py`, `run.py`, `run_nav.py`. |
| `python/controller/` | Laptop controller (PROPOSED contract in `docs/INTERFACES.md`): Mega serial link, phone file tail, bearing and audio trigger inputs, state machine, SYNTHETIC FakeMega, `contract_check.py`. UNTESTED on hardware. |
| `python/jar/` | Jar impulse counter. Feeding activity only, never species. |
| `python/wingbeat/` | Wingbeat classifier, `sidecar.py`, 3-seed ensemble in `out/`. |
| `python/push/` | `fusion/` range fusion, `acoustic/`, `vlm/` (stretch), `uwb/token_relay.py`. |
| `python/forecaster/` | Research context, cut from the demo. |
| `server/app/` | BiteCount web app (Listen, Map, Decide), Node `core.js` tests. |
| `server/dispatch/` | Task queue, state machine, treatment ledger. |
| `server/integration-bridge/` | E2E runner, being rewired off the cut PocketGuard. |
| `web/map3d/` | Canonical 3D map, `ingest.py`, hotspot contract. |
| `web/sim/` | UIUC simulation (SYNTHETIC replays), separate from the measured score. See "Simulation" below. |
| `web/showcase/` | Judge website, actual renderer still, evidence excerpts checked against TRUTH.md. Served canonically through `server/app/showcase`. |
| `datasets/` | Fetch and convert scripts only. No raw data in git. |
| `docs/design/` | OpenPencil designs (`bitecount.fig` plus PNG and SVG exports; `simulation.fig` in progress). Editable designs, not implemented UI. |
| `tools/codeindex/` | Stdlib code index, the search fallback. |
| `hardware/prints/`, `docs/` | Print files; plans, story, research. |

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

Local author status: Claude Code and AGY both returned verified quota
exhaustion during this checkpoint. Root/Muse fallback is authorized; do
not keep retrying blocked model calls. Earlier AGY command capability was
verified with session-scoped permissions; no global config was changed.
OpenCode has no configured model. No plan may assume a paid API or
remaining quota from an installed CLI/model name.
OmniRoute's local service answered health/catalog requests, but actual
inference probes failed across the tested routes. Service health is not
usable model access. Do not expose keys or bypass provider challenges.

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

Swift unqualified method names can resolve to unrelated receiver types. Treat
INFERRED call edges as search hints and verify their source locations before
using them as architectural evidence.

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

A fresh clone has no `.codeindex/`; the build command above creates
`.codeindex/index.json`. Rebuild it before use.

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

`pip check` plus the import line are the setup evidence. The teammate
intentionally deleted the pre-event scaffold, including `check_stack.py`;
do not restore it. `scripts/download_citrusfarm_nav.sh` is the current
teammate download entrypoint; see README for its options.

## Test matrix

Every command runs from the repo root as pasted. Subshells keep
`cd` from compounding. Python uses the root `.venv`.

Unit and plumbing checks (also in CI). These run on generated
SYNTHETIC fixtures plus one public fixture; none is a real-data
eval and none is a gate result:

```bash
(cd python/pocketnav && ../../.venv/bin/python -m unittest discover -s tests -v)
(cd server/dispatch && ../../.venv/bin/python test_dispatch.py)
(cd server/dispatch && ../../.venv/bin/python test_arrival_bounds.py)
(cd server/app && node test.mjs)
(cd server/app && node test_session.mjs)
(cd python/push && ../../.venv/bin/python fusion/test_range_fusion.py)
(cd python/push && ../../.venv/bin/python acoustic/test_acoustic.py)
(cd python/push && ../../.venv/bin/python acoustic/test_echo.py)
(cd python/push && ../../.venv/bin/python vlm/test_vlm_place.py)
(cd python/push && ../../.venv/bin/python uwb/token_relay.py --selftest)
.venv/bin/python tools/codeindex/test_codeindex.py
(cd web/map3d && ../../.venv/bin/python tests/test_ingest.py)
(cd server/app && ../../.venv/bin/python test_launch.py)
.venv/bin/python server/app/test_server_static.py
node web/showcase/test.mjs
(cd apps/ios && ../../.venv/bin/python -m unittest test_receiver_trust -v)
(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)
(cd datasets/citrusfarm && ../../.venv/bin/python -m unittest test_convert_citrusfarm -v)
(cd server/integration-bridge && ../../.venv/bin/python test_run_e2e.py)
(cd web/sim && node test.mjs)
.venv/bin/python web/sim/test_replays.py
c++ -std=c++11 -o /tmp/bitecount-serial1-check firmware/arduino/tests/serial1_mirror_check.cpp && /tmp/bitecount-serial1-check
bash firmware/arduino/tests/run_native_checks.sh
bash firmware/arduino/tests/run_host_contract.sh
(cd apps/ios && ../../.venv/bin/python -m unittest test_pairing_qr -v)
(cd python/slm && ../../.venv/bin/python -m unittest test_scorer test_observation test_build_eval test_invariants test_guard test_pipeline test_composed test_fixtures_current)
.venv/bin/python tools/web/test_build_static.py
```

`run_host_contract.sh` builds the Mega sketch for this computer, puts it
behind a pseudo terminal and runs `contract_check.py --port` against it in
real time (needs pyserial). It is SYNTHETIC evidence about the sketch logic,
not a hardware result; see `firmware/arduino/TEST.md`.

CPU ML unit checks (separate CI job, with CPU PyTorch, numpy, scipy,
soundfile, librosa, resampy, scikit-learn, and ffmpeg):

```bash
(cd python/wingbeat && ../../.venv/bin/python test_sidecar_cleanup.py)
(cd python/wingbeat && ../../.venv/bin/python test_noise_check.py)
(cd python/wingbeat && ../../.venv/bin/python test_train_selection.py)
(cd python/pest_audio && ../../.venv/bin/python test_audio_screen.py)
```

These use SYNTHETIC fixtures and installed-model smoke, including tiny
SYNTHETIC training in temporary directories. They run no real-data fitting
or evaluation and establish no field or physical performance.

The PocketNav suite is not data-independent: four tests in
`tests/test_pocketnav.py` read KITTI sequence 04 poses from
`python/pocketnav/data/dataset/poses/` (gitignored). CI downloads
`https://s3.eu-central-1.amazonaws.com/avg-kitti/data_odometry_poses.zip`,
checks 1309620 bytes and SHA256
`a969190799bb3fc4a15f5f0675b1ee6b7067292599b3269bdafc1e5ba883b9e1`,
and extracts only `dataset/poses/` members into that directory (see
the "Fetch KITTI pose fixture" step in
`.github/workflows/checks.yml`). Locally, copy the Python between
`.venv/bin/python - <<'EOF'` and `EOF` in that step and run it from the
repo root; it needs network. Missing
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
(cd server/dispatch && ../../.venv/bin/python test_dispatch_ui.py)
(cd web/map3d && node tests/test_map_xss.mjs)
.venv/bin/python -m unittest firmware/arduino/tests/test_host_mega.py
python3 tools/demo/test_loop_clip.py
```

The browser checks need local Chrome; the map check also needs the
documented PLAYWRIGHT_CORE override or installed local playwright-core.
They are not silently represented as Linux CI checks.

Data-dependent evals (require documented inputs; frozen completed runs
are recorded in TRUTH.md). Back up results first; drivers overwrite
tracked files:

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
running for the wingbeat endpoint check. CitrusFarm remains required
primary; absent separate organizer logs are not a blocker to that replay.
The primary localization pipeline trains nothing.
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

Native UI regressions use the SDK-only standalone runner under
`apps/ios/ui-checks/` (47 XCUITests, COMPUTED count, simulator only). Follow its README to install the app on a
dedicated simulator first. It starts and stops captures in the simulator, where
there is no LiDAR, microphone, GPS or UWB, and it never loads the language
model. It is a local macOS check, not Linux CI or physical sensor validation.
After adding or removing a Swift file or a bundled model, run
`tools/ios/sync_sources.sh` and commit the synced `project.pbxproj` with the
change; never write a signing team into the project.

Local model and acoustic checks are documented in
`docs/verification/LOCAL-MODEL.md`; phone pair setup and physical checks are
in `docs/verification/PHONE-PAIRING.md`. Native conversion uses optional
`coremltools==9.0` on macOS and is not part of Linux CI. The older bundled
binary acoustic model's operational output is always uncertain. The 21 class
sound classifier on Listen (`pest-sound-m3`) names a class only above its frozen
threshold, is trained and tested on public recordings only, and its field
performance is UNMEASURED; read its model card in
`python/pest_audio/multiclass/README.md` before quoting any number. The
separately installed Qwen model never sees typed text: the app composes the
answer from its own formatted observation and the model supplies only a final
sentence drawn from a reviewed list. It has no treatment authority.
Keep downloaded weights outside Git. Check a built bundle with
`python3 apps/ios/check_packaging.py /absolute/path/PocketNav.app` before
installing. Installed development profiles, app launch and actual model
inference must each be observed; compilation cannot establish them.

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

- `main` is the sole permanent shared branch. Use a temporary feature
  branch and reviewed PR for changes; no direct pushes, force pushes, or
  automatic merges. Retire temporary checkpoints only after verifying all
  teammate commits are preserved.
- Commit subject: `module: imperative summary`. Body: test command
  and result, or eval file and numbers.
- A PR that changes a number updates TRUTH.md in the same PR.
- `.github/workflows/checks.yml` runs the unit and plumbing matrix
  above (with the checksummed KITTI pose fixture) plus repository
  checks (required files including
  `docs/verification/SETUP-STATUS.md`, the exact reviewed wingbeat and pest
  checkpoint whitelist, dash scan, Markdown links, file size). A separate
  CPU ML job runs the synthetic policy/cleanup/selection checks above. The dash scan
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
silently changing the coordinate contract. The sim scene is centred
on the planned test site instead, the Armory (way 138183432,
`40.1047599,-88.2319514`); its lawn choice is ASSUMED until confirmed
(`SITE` and `COURSE_LAWN_WAY` in `web/sim/generate_replays.py`).

## Immediate team handoffs and authoritative update

Read HARDWARE-HANDOFF.md and SOFTWARE-HANDOFF.md for module ownership and
main quickstarts. CitrusFarm is REQUIRED PRIMARY per
`docs/evidence/organizer-clarification.png`; earlier stand-in wording is
superseded. Live hardware is allowed; NCSA access remains unverified and
unused. Event-code provenance needs author confirmation, not an eligibility
certification. Aneesh (Technical Lead) and Aritro (Domain Lead) own software/filter/gate;
Aarush and Ansh own embedded and hardware (changed 2026-11-14).
Use the newest team table in TRUTH.md.

DESIGN primary target: iPhone 16 Pro. Current user test handset: iPhone 17
Pro Max; second reported handset: an iPhone 17 Pro here, an iPhone 16 Pro in the
owner's Sat Nov 14 statement (TRUTH.md top section); gate G0 in
`docs/DEMO-PLAN.md` settles it. Select
Brain for the cart and Anchor for the fixed phone explicitly, with runtime
capability checks; do not infer roles from LiDAR. The role fix has passed
independent native and build review. The signed app is installed and launched
under the requested display name OpenRover; the internal project/bundle ID is
unchanged. A real model smoke initially refused memory preflight; the verified hash-buffer
retention fix then passed actual on-phone loading/generation. The exact
SYNTHETIC benchmark and its truncation/measurement limits are in
`docs/verification/phone-local-model.json`. Follow TRUTH.md for the latest observed device result. Two-phone
operation and physical audio behavior remain UNTESTED. Training runs on the
Mac; phones capture and test. Audio bench is implemented, not paused at wireframe.

Hardware priority remains pending: laptop-driven decision LEDs, boot HOLD,
and watchdog return to HOLD. Agree the serial contract and verify the real
hardware before marking this complete. Follow WORKING_TODO.md and preserve
teammate changes.
