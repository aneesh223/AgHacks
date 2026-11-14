# BiteCount Auto Setup and Verification Plan

> For agentic workers: use superpowers:subagent-driven-development or superpowers:executing-plans task by task. Local coding tools author implementation changes; separate agents review them.

**Goal:** Make the shared Mac checkout reproducible, searchable, organized, and honestly verified, then fix the scored gate and unblock platform and demo builds.

**Architecture:** Preserve Aneesh's scaffold. Import the supplied tree once, use module boundaries already present, and keep root AGENTS.md as the routing manual and TRUTH.md as the evidence ledger. Use existing Python, Node, Xcode, Arduino CLI, and Graphify tooling.

**Tech stack:** Python, Node, Swift and Xcode, Arduino CLI, Graphify, OpenPencil, local Claude Code and agy; OpenCode and OmniRoute when configured.

**Spec:** FULL-CONTEXT.md and the user's build-lead instructions. The handoff is historical context, not local verification evidence.

## Constraints

- Preserve src/, app/, scripts/, models/, BEST-PROMPT.md, and FULL-CONTEXT.md.
- No direct main pushes, force pushes, resets, or automatic merges.
- No em or en dashes in authored content. No speculative dependencies or services.
- Tests before behavioral edits. Independent adversarial review and affected-suite rerun before PR readiness.
- Numbers retain labels, source, sample size, settings, date, and limitations in TRUTH.md. Unknown results stay UNMEASURED.
- Keep grouped splits and DESIGN tolerance 5.0 m unchanged. Preserve prior artifacts before reruns.
- Organizer data is primary. Missing real-data evaluation inputs block real-data claims, not independent unit work.
- Cuts remain cut. No PocketGuard module, ordering feature, rootworm story, or small-model training on the critical path.
- DESIGN deadlines: iOS cut Saturday morning at 10:00 CT; hardware cut Saturday at 14:00 CT; feature freeze Saturday at 22:00 CT; done Sunday at noon CT.

## Planning evidence

- [x] Inspect clone, archive, installed CLIs, remote permissions, and SDK availability without changing product code.
- [x] Independent core, app/audio, and iOS/firmware planning audits.
- COMPUTED archive inventory: 285 regular files, no unsafe members or protected scaffold entries. The handoff's file count is stale.
- Existing collisions: README.md, PLAN.md, requirements.txt, .gitignore. Reconcile ignore rules rather than discarding scaffold exclusions.
- Archive iOS is ios/, not apps/ios/. UWB is ios/uwb/UWBRanging.swift.
- No Graphify graph, editable OpenPencil design, or CI workflow is supplied.
- GitHub access verified: branch push allowed, repository administration unavailable.
- CLI presence is verified, but provider availability and quota require a real local-tool call. OpenCode's model listing returned no models.
- Required CitrusFarm CSVs, wingbeat held-out assets, and forecaster raw data are absent from the archive.

## Task: Import and baseline

Files: supplied archive tree, .gitignore, TRUTH.md, docs/local-tools.md.

- [ ] Fetch origin, inspect changes, and create setup/bitecount-environment from the current shared base without losing untracked work.
- [ ] Record archive checksum and protected-file hashes. Extract only validated members, preserving protected roots. Retain original ignore rules while adding archive rules.
- [ ] Create root .venv using python3.11, install requirements, run scripts/check_stack.py and dependency consistency check.
- [ ] Before behavioral edits, attempt every AGENTS.md suite. Record command, cwd, interpreter, exit status, missing assets, and artifact location. Separate PASS, FAIL, BLOCKED, and NOT RUN.
- [ ] Preserve result/model files before commands that write into tracked directories. Never treat imported reports as fresh results.
- [ ] Verify protected hashes and git status. Commit only reviewed setup scope after a clean applicable suite.

## Task: Agent onboarding, layout, and GitHub

Files: AGENTS.md, README.md, PLAN.md, TRUTH.md, docs/local-tools.md, docs/ui-wireframes.md, .github/, module READMEs.

- [ ] Keep a concise root manual: read order, actual module map, scope cuts, local tool roles, exact test commands, evidence rules, branch policy, and escalation/fallback behavior.
- [ ] Move ios/ once to apps/ios/. Move Mega sketch into firmware/arduino/mega_sonar/mega_sonar.ino. Correct callers and docs; retain no duplicate source trees.
- [ ] Make web/map3d canonical instead of the copied server/app/map3d tree. Verify actual HTTP assets after correction.
- [ ] Use thin tool-specific pointers to AGENTS.md where needed, rather than copied manuals. Preserve existing user/global configuration.
- [ ] Add minimal CI for data-independent checks and PR evidence requirements. Report owner-only branch-protection work as blocked, without claiming enforcement.
- [ ] Update TRUTH.md sources to repo paths and label imported results as historical until reproduced. Keep stale claims struck through with reasons.

## Task: Search

Files: graphify-out/, .graphifyignore if needed, AGENTS.md, tools/codeindex/, .codeindex/.

- [ ] Rebuild and test the supplied codeindex fallback.
- [ ] Build actual Graphify structural graph locally, then add semantic context through available local tools. Exclude venvs, caches, raw data, private media, secrets, vendor bundles, checkpoints, and generated reports from recursive indexing.
- [ ] Verify supported-language coverage, including Swift and firmware limitations; label missing coverage honestly.
- [ ] Run graphify diagnose multigraph and query/path/explain checks tracing gate decisions, HTTP pipeline, and iOS/firmware entry points.
- [ ] Document exact rebuild/query commands and configure project-scoped tool access. Snapshot before incremental refresh; never bypass shrink protection blindly.

## Task: Scored gate and evaluation integrity

Files: python/pocketnav/pocketnav/{gate,challenge1,health,evaluate}.py, run_challenge1.py, tests/, CHALLENGE1-EVAL.md, TRUTH.md.

- [ ] Add failing regression cases for GPS-quarantined low-uncertainty TREAT, retry exhaustion, recovery, and multiple quarantines. Make the shared gate enforce HOLD or STOP for quarantined GPS.
- [ ] Apply DESIGN uncertainty multiplier 5.15 exactly once to both gating and coverage. Record provenance. It was fitted to scored sequence 01, so that sequence is retrospective diagnostic evidence, not independent calibration validation.
- [ ] Add causal GPS-innovation consistency checks using fresh healthy GPS. Test normal noise, persistent disagreement, stale/bad GPS, and recovery. Do not claim disagreement identifies the faulty modality.
- [ ] Fix sequence identity, output isolation, shared per-scenario random inputs across baselines, short-run/fault-window validation, target selection after calibration, diagnostic row identity, and latency attribution.
- [ ] Run unit suites before and after edits. Compare immutable pre/post artifacts with unchanged tolerance/splits and per-scenario denominators, coverage, false quarantine, treat rate, and latency.
- [ ] Locate or fetch cited datasets through documented procedures. Freeze settings before sequence 03; use organizer data first if supplied. Missing assets remain BLOCKED, never substitute synthetic results as measured.
- [ ] Keep explicit that this replay has no independent IMU stream: injected drift affects propagation increments. Do not upgrade that into a validated GPS plus wheel plus IMU claim.

## Task: iOS and firmware

Files: apps/ios/PocketNav.xcodeproj, apps/ios/PocketNav/, apps/ios/uwb/, firmware/, module build/test docs.

- [ ] Run receiver self-test and unsigned baseline build before UWB changes. Fix baseline compiler failures with local tools.
- [ ] Integrate UWB project membership, lifecycle, privacy descriptions, logs, and receiver schema. Use installed SDK APIs, share the existing ARSession, and distinguish capability from active measurement state.
- [ ] Regression-check unavailable/nil/stale measurements and restart behavior. Rebuild unsigned; signing and physical phone ranging remain separate gates.
- [ ] Install missing AVR core and compile Mega and ESP32 independently using actual sketch paths.
- [ ] Reproduce and fix missing Mega Serial1 output for the ESP32 connection, retaining USB bridge behavior. Review parser bounds, startup, and stale sonar handling.
- [ ] Upload only to an identified attached board with correct wiring and adapter availability. Hardware remains UNTESTED without observed physical checks.

Unsigned build command:

```sh
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination 'generic/platform=iOS' -derivedDataPath /private/tmp/bitecount-ios-derived CODE_SIGNING_ALLOWED=NO build
```

Compile commands:

```sh
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli compile --fqbn esp32:esp32:esp32cam firmware/esp32cam/esp32cam
```

## Task: Demo integration and OpenPencil

Files: server/app/{server.py,run_with_models.sh,test_wingbeat_e2e.py}, server/integration-bridge/, python/wingbeat/sidecar.py, web/map3d/, docs/ui-wireframes.md, docs/design/bitecount.fig.

- [ ] Add failing checks for repo-relative model paths, unavailable model/assets, service port separation, canonical map assets, and process cleanup.
- [ ] DESIGN ports: app 8000, dispatch 8001, sonar 8002, wingbeat 8003, UWB token relay 8766. Update defaults, launch scripts, consumers, and docs together.
- [ ] Rewire integration to existing dispatch, PocketNav, and map contracts. Remove cut PocketGuard dependency and ordering checks; retain an explicitly SYNTHETIC inhibit input.
- [ ] Use owned temporary directories/processes and preserve shared scratch state. Verify teardown and port release.
- [ ] Create an editable OpenPencil design of the existing Listen, Map, Decide, and sensor-failure states. Use the real CLI/editor; lint and export a preview before bounded UI edits.
- [ ] Verify real model-source responses, malformed input behavior, hotspot-to-queue-to-decision-to-ledger flow, map asset delivery, microphone errors, keyboard access, and narrow mobile layout.
- [ ] Actual handset HTTPS/mic, signed deployment, sonar tape test, and UWB range checks require physical evidence; simulated pipeline success does not clear them.

## Execution and review

- Local agy and Claude Code implement bounded tasks. OpenCode/OmniRoute are alternatives only after a provider responds; installed does not mean free or quota-ready. Cursor is available for interactive editing. Muse/root implementation is last fallback after local tools are demonstrably unavailable.
- Parallel lanes after baseline: scored core, iOS/firmware, and app integration. Root coordinates onboarding/search and shared files to prevent concurrent edits.
- Separate read-only reviews cover PocketNav, app stack, ML/audio, and iOS Swift; schedule reviewers within available concurrency. Reviewer never authors the change under review.
- Each author runs the new failing check, applies the smallest fix, and runs the affected suite. Reviewer attacks claims and boundary behavior. Fix P0/P1 findings, rerun checks, and update the ledger in the same change.
- Root owns cross-module contracts, TRUTH.md consolidation, final graph refresh, and branch/PR status. No merge while a required suite is red or a critical finding remains.
- Final report distinguishes local unit checks, real-data evaluation, unsigned builds, physical device/hardware evidence, remote CI, and actual published state. List blockers with exact unblocking inputs.

## User-requested addition: UIUC simulation

The user explicitly requested a higher-quality UIUC agricultural test-area simulation during execution. This authorizes simulation work beyond the earlier cut from the pitch. It remains separate from scored dataset and hardware evidence.

- [ ] Geographic specialist: verify venue/site coordinates against primary mapped data and Illinois sources; obtain attributed public aerial imagery and OpenStreetMap geometry. Mark building heights and any planted test course as ASSUMED or SYNTHETIC, never surveyed geometry.
- [ ] Simulation specialist: create web/sim/ using the already-vendored Three.js. Provide a cinematic overhead and close cart-follow view, real geographic context, keyboard-accessible scenario controls, a scrubber, ground-truth and estimated paths, uncertainty, sensor health, and gate decisions.
- [ ] Replay specialist: export deterministic SYNTHETIC sensor-fault traces through the actual Python localization/gate implementation. The browser must display those outputs and distinguish them from measured field results. No invented accuracy or savings metrics.
- [ ] Use independent file ownership: geographic/replay data and generator separate from scene HTML/CSS/JavaScript. Preserve existing map and target contracts. Add entry links after both are reviewed.
- [ ] Independent visual and technical QA: desktop and narrow viewport, camera modes, every fault scenario, pause/seek/replay, missing assets/offline behavior, reduced motion, and semantic controls. Fix critical issues before sharing.
