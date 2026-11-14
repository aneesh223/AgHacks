# BiteCount Auto working checklist

Current scope: OpenRover phone installation/model verification, the four tab native app ported from OpenCane with laptop pairing, sound classification and the local assistant, judge showcase and detailed UIUC rehearsal.
Root owns signing/device installation, cross-track QA, context and Git.
Phone worker owns apps/ios; website worker owns web/showcase; reconstruction
worker owns web/sim. Arduino work belongs to the hardware teammates.
No new feature beyond these tracks without recording a scope and exit check.
Read TRUTH.md and AGENTS.md first; FULL-CONTEXT.md is historical.

## Active parallel wave

- [x] Verify prior main and CI before starting this wave.
- [x] Rename the installed mobile app OpenRover; signed build/install/normal launch pass.
- [x] Find the user's OpenCane GitHub reference. Earlier main checkpoint used design inspiration; the later directly authorized module port is tracked separately below.
- [x] Create editable OpenPencil OpenRover Run/Listen/Tools design and original icon.
- [x] Implement simpler native task navigation while preserving capture/role/permission controls; signed build and physical update install pass.
- [x] Independently review native source and actual target-simulator normal/dark/largest-text layouts.
- [x] Verify native roles, connection-field focus, tabs and idle sheets through SDK-only XCTest.
- [x] Reproduce and fix never-loaded assistant dismissal crash; native regression passes.
- [x] Run the final relocatable native UI harness from its checked-in path; both tests pass.
- [x] Check OmniRoute service and real inference; service is healthy but no working upstream route is verified.
- [x] Implement native ambient/chirp capture bench; unsigned build and independent policy checks pass.
- [x] Sign, install and launch the original audio-bench build on the connected phone.
- [x] Build/sign/package the local-model update and install it on the phone.
- [x] Complete fresh installation after user deletion and restore the local model files.
- [x] Resolve updated app launch: a later retry succeeded; OpenRover rename build/install/normal launch also succeeded. Earlier rejection cause is undetermined.
- [x] Fix verified hash-buffer retention without weakening memory guards; signed phone model load/generation succeeds and independent benchmark review passes.
- [x] Measure actual on-phone model loading/generation with a SYNTHETIC observation and save durable benchmark.
- [ ] Check physical manual Stop/Unload, microphone capture and two-phone ranging separately.
- [x] Verify Apple capabilities and document the Brain/Anchor pair and physical QA protocol.
- [x] Implement editable OpenPencil showcase design and judge website; independent website review passes.
- [x] Close confirmed preview-server private-file exposure; synthetic regressions and live HTTP/HTTPS denial checks pass.
- [x] Finish high-detail UIUC visual reconstruction and full browser QA.
- [x] Cross-review settled phone/reconstruction/server changes and run affected checks; fix canceled-stream completion bug.
- [x] Refresh TRUTH, checklist and Graphify, pull/merge teammate updates with independent conflict review, then push reviewed main.
- [x] Observe the new code checkpoint's successful remote CI result and record the handoff; physical checks stay separate.

This is the execution checklist. Detailed commands and evidence go in
docs/verification/SETUP-STATUS.md; measured claims go in TRUTH.md.
Checked means the stated check was observed, not that hardware or production
has passed. Unchecked work remains active or explicitly blocked.

## Direct OpenCane port handoff

- [x] Verify current main, phone installation/model generation and native UI fixes before the wider port.
- [x] Locate Claude's active isolated port and preserve its source worktrees.
- [x] Port: OpenCane UI and module imports with source provenance, role-aware depth and haptics, laptop pairing by QR code, the 21 class sound classifier, the composed local assistant, 44 simulator UI tests, independent review. Details and evidence: `docs/verification/OPENROVER-PORT.md`.
- [x] Reconcile the port with current main: main had not changed `apps/ios` since the port's base, so the checksum, cancellation and idle-close fixes carry over; the native checks were rerun on the assembled tree (see TRUTH.md).
- [ ] Install the assembled build on the phone and repeat the physical checks: lanes against known objects, ground rejection at the mount height, haptic feel, microphone capture and a real classifier result, the assistant model, camera scan of the laptop code, UWB with two phones.
- [ ] Controller owners: decide whether the DEMO gate should read the phone's recommendation and treat rehearsal faults as blocking (see the open points in `docs/verification/OPENROVER-PORT.md`).
- [ ] Bring `docs/design/openrover.fig` up to the final app (FILE tag, read-only assistant page, portrait only).

Simulator and Mac checks are COMPUTED evidence only; nothing above is a
hardware result until the physical checks are observed.

## Setup and collaboration

- [x] Inspect supplied handoff, clone, archive, and local tools.
- [x] Import on setup/bitecount-environment and verify protected scaffold hashes.
- [x] Preserve existing handoff files and merge ignore rules.
- [x] Install root Python environment and pass dependency consistency/import checks.
- [x] Attempt the original suite matrix before behavior changes; preserve artifacts.
- [x] Fetch minimal documented public replay inputs and reproduce the original core failure.
- [x] Route implementation through local Claude Code with disjoint file ownership.
- [x] Initialize agent onboarding and thin tool-specific instructions.
- [x] Build an initial actual Graphify structural graph and run queries/diagnostics.
- [x] Refresh codeindex and Graphify after source changes; verify role and audio inference queries. Parser/parallel-edge limits remain documented.
- [x] Finalize reproducible CI checks and verify added commands, YAML, shell syntax, and repository checks locally.
- [x] Observe successful remote CI on the prior main checkpoint; new work needs its own run.
- [x] Consolidate through a reviewed PR into main, preserve teammate commits, and verify branch retirement.
- [x] Complete independent whole-change review, merge the reviewed PR into main, and retire the temporary branches.

## Localization core

- [x] Capture historical unsafe GPS-quarantine treatment before the fix.
- [x] Add and run regression checks for GPS quarantine and shared uncertainty scaling.
- [x] Implement causal motion-consistency checks with tests and stated limitations.
- [x] Fix evaluation identity, seed comparability, schedule validation, and output safety.
- [x] Validate parameterized CitrusFarm conversion and preserve historical preprocessing separately.
- [x] Measure the strict gate-only tradeoff: calibrated refusal must not be sold as useful targeting.
- [x] Complete independent core module review and settled full suite; whole-change review remains below.
- [x] Run corrected sequence comparisons with immutable provenance and frozen settings.
- [x] Run the frozen independent sequence evaluation and update TRUTH.md and the evaluation report; practical targeting remains unresolved.
- [ ] Cite real tree spacing and predeclare any future tolerance before new runs; preserve historical diagnostic settings and held-out integrity.

## Mobile and hardware

- [x] Establish unsigned baseline iOS compilation and receiver self-test.
- [x] Move the canonical project to apps/ios without duplicate source trees.
- [x] Link UWB and obtain an unsigned build with native regression checks.
- [x] Add the local-network privacy purpose and phone setup guidance.
- [x] Install required Arduino core, fix sketch layout, and compile both boards independently.
- [x] Check Serial1 mirroring with a runnable native SYNTHETIC check.
- [x] Finish local-author receiver input-boundary and UWB restart/token lifecycle fixes and independent module checks.
- [x] Notify Aritro that phone staging is ready and start owned receiver/relay services.
- [x] Add explicit Brain/cart and Anchor/fixed roles with runtime capability checks; independent native and unsigned-build review passed.
- [x] Observe signed baseline phone installation and launch. Updated build launch is a separate active gate above.
- [ ] Actual UWB/acoustic checks, sonar tape test, and FTDI confirmation. Hardware remains UNTESTED until observed.
- [ ] Agree laptop/Mega decision serial contract and implement decision LEDs, boot HOLD, and watchdog HOLD; verify on real hardware.
  - Laptop side, owner Aneesh: PROPOSED contract in docs/INTERFACES.md plus docs/interfaces/serial_vectors.json, controller and SYNTHETIC FakeMega in python/controller/. Sketch side and the hardware check remain with Aarush and Ansh. Exit check: `(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)` and `.venv/bin/python python/controller/contract_check.py` (SYNTHETIC); hardware: `contract_check.py --port DEVICE` plus observed LEDs.
- [x] Implement optional raw audio bench and separate always-uncertain CoreML diagnostic; native/build/review checks pass. Physical operation remains unchecked above.

## App pipeline and QA

- [x] Fix launcher paths, port separation, owned-child cleanup, and missing-data reporting with regressions.
- [x] Fix request-owned audio temporary-file cleanup with regressions.
- [x] Replace copied map with a canonical served map source and self-contained ingest fixtures.
- [x] Remove cut integration dependencies and isolate demo plumbing state.
- [x] Use native Chrome computer QA to find and verify truthful backend/failure copy.
- [x] Verify microphone-denial feedback and synthetic audio measurement in the browser.
- [x] Create and inspect actual editable OpenPencil mobile-flow artifacts.
- [x] Complete emitted-goal tolerance, hotspot keyboard access, and legacy frame-label followups with module regression checks.
- [ ] Re-run app/map/dispatch browser workflows and verify cleanup and ledger semantics.
- [x] Complete independent app-stack and ML/audio module adversarial review.
- [ ] Finish affected-suite and browser rechecks after settled source before consolidation.

## User-requested UIUC simulation

- [x] Record explicit authorization for a high-quality simulation beyond the earlier pitch cut.
- [x] Verify the venue address and mapped location; identify the old frame-label error.
- [x] Launch additional local geographic/replay and scene/design specialists.
- [x] Obtain attributed aerial imagery and actual mapped geometry with provenance.
- [x] Export deterministic SYNTHETIC scenarios using the actual Python filter and gate.
- [ ] Build the realistic cart, course, camera views, timeline, sensor-failure controls, and accessible status display.
- [x] Create the editable OpenPencil simulation layout; visual/contrast QA remains open.
- [ ] Independent technical, visual, mobile-width, and offline/failure QA.
- [ ] Connect the reviewed simulation to the app and update search/context.

## User-requested audio and echolocation

- [x] Review existing classifier, recording/training scripts, acoustic Python, and iOS chirp implementation before adding code.
- [x] Confirm target sound classes and available labeled recordings; no broad species claim from the existing mosquito model.
- [x] Add bounded noise robustness/abstention checks and a grouped recording/evaluation workflow.
- [x] Test calibrated speaker/microphone ranging on SYNTHETIC signals, including latency, interference, and missing echoes.
- [ ] Stage the physical phone calibration/recording procedure; measured range remains UNMEASURED until run.
- [x] Train or re-evaluate only with identified licensed inputs and frozen grouped holdouts; report actual settings and results.

## Final evidence

- [x] Consolidate TRUTH.md, stale-claim reasons, source links, and current limitations.
- [ ] Report local checks, replay metrics, unsigned builds, device proof, and remote CI separately.
- [x] Preserve teammate work, inspect the merged diff, and keep raw datasets, secrets, and scratch files untracked.

Current handoff: main is merged and is the sole remote branch. The hardware owner can start the bench now. The automatic merged-code CI run completed successfully; physical checks remain open.
