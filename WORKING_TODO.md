# BiteCount Auto working checklist

Current scope: OpenRover phone installation/model verification, the four tab native app ported from OpenCane with laptop pairing, sound classification and the local assistant, judge showcase and detailed UIUC rehearsal.
Root owns signing/device installation, cross-track QA, context and Git.
Phone worker owns apps/ios; website worker owns web/showcase; reconstruction
worker owns web/sim. Arduino work belongs to the hardware teammates.
No new feature beyond these tracks without recording a scope and exit check.
Read TRUTH.md and AGENTS.md first; FULL-CONTEXT.md is historical.

## Demo video hand-off, split by track (Sat Nov 14, start here)

Plan: `docs/DEMO-PLAN.md` (PROPOSED). Evidence and owner statements: the top section of `TRUTH.md`. Any agent picking this up: read `docs/DEMO-PLAN.md` section 2 first, then take only items in your track. Times are DESIGN targets from the plan. Nothing below has run on the phone or on a motor base unless it says so.

### Saturday evening update: ESP32-CAM out, rover drive in progress (read before H1 to H7)

- Owner decision (Aritro, Sat Nov 14 evening): the ESP32-CAM is out of the demo. It never took an upload or printed a boot message (Aarush's hand-off; cause not isolated between the camera module, the programmer and the jumpers). The two iPhones are the cameras and sensors and reach the laptop over Wi-Fi; the Mega reaches the laptop over USB. Nothing talks to the ESP32-CAM.
- Finding (COMPUTED from source): the sketch on `main` only prints sonar and heartbeat lines and never reads a byte from the laptop, so no decision or drive token can have any effect on a real board yet.
- [ ] H1 and H3 are being written now on the owner's order by Aritro's agents: branch `hardware/rover-drive` (not pushed yet, UNTESTED on hardware). It implements the whole host side of `docs/INTERFACES.md` in `firmware/arduino/mega_sonar/mega_sonar.ino` (decision tokens with the watchdog, drive tokens with the 500 ms deadman, boot replies), adds a drive token `BACK`, and drives an L298N style dual H bridge. Hardware owners: do not write a second drive sketch; review this one and upload it. Draft pull request 15 (boot reply only) is folded into it.
- [ ] H2 is now the blocker: which motor driver board and which Mega pins. The sketch ASSUMES an L298N style board (a TB6612 takes the same six signals but also needs its STBY pin held high and its own logic supply; an L293D shield is different and needs a code change): left PWM (ENA) pin 5, IN1 22, IN2 23; right PWM (ENB) pin 6, IN3 24, IN4 25; grounds joined; ENA and ENB jumpers removed. All pins sit in one config block at the top of the sketch (DESIGN, UNTESTED). Sonar stays on TRIG 9 and ECHO 10.
- [ ] H8, Aarush: unplug the ESP32-CAM and its programmer from the Mega and the breadboard power; leave Serial1 (pin 18) unconnected.
- [ ] H9, both, once the branch is up: upload, wheels on blocks, then gate G7 with `BACK` included (H5). The first power on is with the wheels off the ground and a hand on the battery switch.
- [x] S8, Aritro: first launch of the current build on the iPhone 17 Pro Max (PROVED once, see `TRUTH.md`). The ten step phone test is in progress; it needs the phone unlocked and awake.
- [ ] S9: the phone's laptop link took about 7 s to deliver its first record on the real phone (PROVED once); a fix for the reconnect logic is in progress on `software/stream-connect-truth`.
- [ ] S10: the phone keeps VIO and LiDAR healthy when ARKit stops delivering frames (COMPUTED from source); a fix is in progress on `software/health-expiry`.
- [x] The live controller now prints a new status line when the hold reason changes (pull request 29). Display fixes for the Listen percent and the SIMULATED tag are merged (pull request 30).

### Hardware track (Aarush, Ansh)

Start now; none of this waits on the software track.

- [ ] H1, Aarush: firmware change F1. Print the contract's boot reply `{"type":"decision","t_ms":<millis>,"state":"HOLD","cause":"boot"}` once in `setup()` of `firmware/arduino/mega_sonar/mega_sonar.ino` (`docs/INTERFACES.md` section 1). Why: without a decision reply the laptop controller never leaves HOLD (COMPUTED on SYNTHETIC inputs, 600 of 600 ticks). Exit check: a reviewer who did not write it reads the change; then with the Brain phone recording, `.venv/bin/python python/controller/run.py --port <port from arduino-cli board list> --run-id <brain run id>` prints SEARCH within 5 s and TRIGGERED when the cricket clip plays (gate G6). Fails: the shoot uses `try_mic.py` for the laptop line (Plan B). A draft of this change is in pull request 15 (native check written first, compiles for the Mega, Codex CLI review clean, UNTESTED on a board): review it, flash it, and accept or change it; it will not be merged without the hardware owners.
- [ ] H2, Aarush and Ansh: tell the software track what the motor base is (motor driver board, supply voltage, how it is commanded, whether it has its own remote). The laptop side cannot be finished without this. Write it into `TRUTH.md` with a photo or part number.
- [ ] H3, Aarush: drive sketch for the PROPOSED tokens `FWD`, `LEFT`, `RIGHT`, `HALT` (one per line), motors off at boot, halt after 500 ms (DESIGN) without a valid drive token, halt on a malformed line, one fixed low speed. The laptop side and the SYNTHETIC vectors are in `docs/interfaces/serial_vectors.json` and `python/controller` (PROPOSED teleop path, opt in with `--teleop`). Exit check: `.venv/bin/python python/controller/contract_check.py --group drive --port <port>` passes, run only with the wheels on blocks and a person at the base power switch, because this group commands motion (on a real port the default is the decision checks only; `--group drive` and `--group all` both command motion). UPDATE Sat evening: superseded. The drive sketch is being written on `hardware/rover-drive` with a fifth token `BACK` (see the update block above); review and upload that one.
- [ ] H4, Ansh: a power switch on the base within reach of a person walking beside it, and blocks for wheels-up tests. No run without both.
- [ ] H5, both: the rover gate G7 (`docs/DEMO-PLAN.md` section 4). Wheels on blocks, HALT stops them 5 of 5; USB pulled, the deadman stops them 5 of 5; on grass, the clip fires the trigger and the base stops 5 of 5. Film it. Any miss: the rover stays CUT and the cart is pushed and captioned as pushed. Passing it also needs the team to record the decision in `TRUTH.md`. UPDATE Sat evening: G7 is now the nine step ladder in `docs/DEMO-PLAN.md` section 4 (blocks first with `drive_bench.py`, then the ground, then the sound stop in `run.py --teleop`), with `BACK` included.
- [ ] H6, Ansh: course kit. Markers at least 50 cm tall (DESIGN; the LiDAR floor cutoff hides short cones), two printed checkpoint markers, tape measure, speaker with the clips from the software track, tripods, power bank. Scout and photograph the lawn in daylight and ask about access for a Sunday 07:00 to 09:00 shoot (DESIGN). UPDATE Sat evening: the Sunday times moved because the board must pass the blocks steps first: bench 07:00 to 08:00, driven or pushed decided at 08:00, takes 08:45 to 09:45 (DESIGN, `docs/DEMO-PLAN.md` section 10).
- [ ] H7, Aarush: cart build, phone clamp for the Brain phone in portrait, measure the camera height (it is entered on the Sense tab), Mega and sonar mounting, a USB cable that reaches the laptop.
- [ ] Still open from before: sonar tape test, FTDI confirmation, decision LEDs with watchdog HOLD. Pull request 3 (sonar pins) is yours; nobody else has touched it.

### Software track (Aritro, Aneesh)

- [ ] S1, Aritro, needs the Brain phone, no cable unless a reinstall is needed (that phone has `258f9f0`; `main` has since gained two capture fixes, pull request 24, which a phone gets only with a fresh install): signed install of `main` and launch (gate G1), then G2 to G4 in `docs/DEMO-PLAN.md` section 10: camera scan of the laptop code, Listen on the real microphone beside the speaker, the assistant card, camera height and lanes against the real markers. Signed build and install of `main` for `com.pocketnav.demo`: SIGNED BUILD COMMAND PENDING (coordinator fills Sat night). The older port build in `/private/tmp` predates the Listen result event (0 hits for `listen_result`, COMPUTED by the docs QA string search): never install it. Latest safe time (DESIGN): G1 by Sat 20:30 Central, G2 and G3 by 21:00, G4 by 21:30, so a failed launch can still be reinstalled before the 22:00 freeze. Update Sat Nov 14 11:44: the signed build of `main` at `258f9f0` is installed on the iPhone 17 Pro Max (PROVED once; the install tool reported "App installed"); it was not launched. Remaining for G1: observe a normal launch. Then G2 to G4. The kept build at `/Users/aritro/Downloads/openrover-build/main-signed/Build/Products/Debug-iphoneos/PocketNav.app` has the Listen result event but predates pull request 24 (COMPUTED by string search). The exact taps for G1 to G3, what to look for and what each failure means are in `docs/verification/PHONE-FIRST-FIVE-MINUTES.md`; run it tonight. G4 (camera height, lanes against the real markers) runs on the lawn, as in the plan.
- [ ] S2, Aneesh: laptop bootstrap from the main clone (`AGENTS.md` setup, on a network), `.venv/bin/python -m pip install sounddevice`, list inputs with `.venv/bin/python -m sounddevice`, then gate G5: `.venv/bin/python python/controller/try_mic.py --seconds 900 --device <part of the microphone name>` fires on the looped cricket clip at the planned distance and stays quiet for 20 s with nothing playing. One indoor bench run already fired on test tones and also fired on room noise (COMPUTED, `TRUTH.md`): keep the set quiet. Indoor G5 result Sat Nov 14 (COMPUTED, one person, one Mac, MacBook Air built-in microphone, `--device 0` on that Mac (device numbers differ per Mac), iPhone 17 speaker at full volume): the clip fired at 1, 2 and 2.9 m (2.9 m is the farthest the room allowed; 4 m UNMEASURED), but silence fired in 3 of 3 runs (ratios 4.6 to 68.6), so the indoor silence half of G5 fails. Still open: the on-site lawn repeat at the planned stop distance plus 20 s of on-site silence, with `docs/demo/clips/cricket.wav` looped by `tools/demo/loop_clip.py` from the shoot speaker (the indoor run used a 16 kHz fixture loop). Outcome rule: the plan's G5 row. New on `main` (pull request 25, PROPOSED, opt in): `--confirm-classifier` makes the laptop check each trigger with its own copy of the sound model and release a trigger that is not a target insect, so a false trigger no longer ends the take. Try it in the lawn repeat: `.venv/bin/python python/controller/try_mic.py --seconds 900 --confirm-classifier --confirm-labels cricket,cicada` (needs `.venv/bin/python -m pip install coremltools==9.0`, which prints two version warnings; macOS only; install before travel). Pass: the looped clip is CONFIRMED at the stop distance and 20 s of quiet gives no CONFIRMED line. It was tested with the clips fed in digitally (COMPUTED) and never on a live microphone (UNTESTED); if it does not confirm on the lawn, drop the flag and use the energy line as planned.
- [ ] S3, Aneesh: stage and save the offline fallback (Plan D) before anyone travels: the commands are in `docs/DEMO-PLAN.md` section 11. The simulator launch line was run once and shows Cricket on a file input (COMPUTED).
- [ ] S4, Aritro: the phone sends each Listen result to the laptop as an `event` named `listen_result` (pull requests 8 and 13, merged). The two review findings are closed: the card reads "Sending to laptop" until the transport confirms the send and only then "Sent to laptop", and `sh apps/ios/pest-sound-checks/run.sh` compiles again (492 checks, 0 failures, COMPUTED). The laptop's own proof is the `LISTEN RESULT` line the receiver prints. Simulator evidence only: on the phone it is UNTESTED, including microphone capture while a Run capture records; it reaches the phone with the G1 install of `main`.
- [ ] S5, Aneesh (controller owner): accept, change or reject the PROPOSED teleop path (`--teleop`, tokens `FWD`, `LEFT`, `RIGHT`, `HALT` in `docs/INTERFACES.md`; pull requests 7, 12, 14 and 16, merged on the owner's instruction). It is opt in; without `--teleop` the serial bytes are identical to before (COMPUTED by the reviewer, same sha256). An independent safety review broke the first version in three ways; every finding is fixed and was verified by the same reviewer on SYNTHETIC evidence (275 controller tests at the time, 351 on `main` now with 345 and 1 skipped when `coremltools` is absent; 117 of 117 contract checks; the full report is on pull requests 7, 14 and 16). Nothing has run on a motor base. Before it can move one: a sketch that implements both the decision replies and the drive tokens (H1, H3), the hardware gate H5, and the team's decision recorded in `TRUTH.md`. On a real port `contract_check.py` defaults to the decision checks; `--group drive` and `--group all` both command motion. UPDATE Sat evening: two additions to accept or reject, both PROPOSED: the `BACK` token and key `s` (branch `hardware/rover-drive`), and `python/controller/drive_bench.py` (pull request 32), keys to drive tokens with no sound stop, for the first power on and as the fallback when the teleop chain will not arm.
- [ ] S6, Aneesh: the open gate questions in `docs/verification/OPENROVER-PORT.md` (should the DEMO gate read the phone's recommendation and rehearsal faults).
- [ ] S7, Aritro: edit, captions and voiceover; Aneesh checks every caption against `docs/DEMO-PLAN.md` section 12 before upload, including the pre-event reuse disclosure.
- [ ] S11, Aneesh (PROPOSED; Aritro is remote, see the update block in `docs/DEMO-PLAN.md` section 9): create the shared footage folder and prove it tonight with one real clip from the second phone that Aritro can open; ask an organizer whether a remote teammate may join the Sunday showcase; record both answers, and where the iPhone 17 Pro Max is, in `TRUTH.md`.
- [x] Demo sound: cricket first, cicada second. The two clips are in the repo at `docs/demo/clips/cricket.wav` and `docs/demo/clips/cicada.wav` with their licences and credit lines in `docs/demo/clips/NOTICE.md` (owner decision, Sat Nov 14; the cicada clip is CC BY and needs its credit). Loop one for a test or a take with `python3 tools/demo/loop_clip.py docs/demo/clips/cricket.wav 60 /private/tmp/cricket_60s.wav`. The training recordings stay out of git.

### Context for any agent picking this up

- What is proven and what is not lives in the top section of `TRUTH.md`; the plan is `docs/DEMO-PLAN.md`; the phone app guide is `docs/verification/OPENROVER-PORT.md`; the laptop controller guide is `python/controller/README.md`.
- Merged on Sat Nov 14: the OpenRover port (pull request 5), the Armory simulation and static site (4), the demo plan (6), the Listen result event (8, fixed in 13), this hand-off (9, 10), the PROPOSED teleop path (7, with safety fixes 12, 14, 16), Graphify rebuilds (11 and 17), the phone install record (18), the G5 microphone check (19), the demo clip tool (21), the plan update (22), the phone test script (23), capture robustness (24), the classifier confirmation (25, 26), the sound model stress suite (27), live hold reasons (29), display fixes (30) and the first phone run record (31). Open: pull request 15 (Mega boot reply draft, folded into `hardware/rover-drive`), pull request 3 (Aarush's, stays open at his request), pull request 20 (waits for the owner) and pull request 32 (`drive_bench.py`).
- Reviews are in the pull request comments. The Codex CLI reviewed 4, 5, 6 and 8; an independent capability audit and two Codex passes shaped the plan.
- Rules that bite most often: no em or en dashes; every number carries its label; never claim treatment advice, validated accuracy or field performance; a recorded clip is introduced as recorded; the rover stays CUT until H5 passes and the team records it in `TRUTH.md`.
- Before changing the phone app run the checks listed in `docs/verification/OPENROVER-PORT.md`; before changing the controller, with the venv from `AGENTS.md` "Setup", run `(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)` (351 tests on `main`; 345 with 1 skipped without `coremltools`) and `.venv/bin/python python/controller/contract_check.py`.
- Search the code with Graphify first (`graphify query "..."`); the graph is code only and is rebuilt with the three commands in `AGENTS.md`.

### Waiting on the owner (Aritro)

- [ ] Tonight (Sat Nov 14), the two that matter most: launch OpenRover on the phone and run G1 to G3 (no cable needed), and say who edits the video on which machine. The other decisions for tonight are in `docs/DEMO-PLAN.md` section 10 (D1 to D7, PROPOSED; renumbered Sat evening). D4 needs your yes: the reviewed firmware is frozen at 22:00, and uploading that exact build to the board on Sunday morning, with no edits, is treated as allowed.
- [ ] Aneesh's pull request 20 (CitrusFarm held-out sequences, `python/pocketnav` docs and results) waits for the owner's sign-off; an independent review found the numbers consistent and one docs fix.
- [ ] What the motor base is and how it is commanded (H2).
- [ ] Which lawn exactly. The simulation is centred on the Armory west lawn (ASSUMED); the filming lawn may differ, so captions say "UIUC campus lawn".
- [ ] A "what to do about it" line. The plan has none: the assistant never gives treatment advice. The only form that keeps the rules is a fixed, human-written, cited caption labelled DEMO that leaves the treatment decision to a licensed person.
- [ ] Video length: the plan cuts 2:30 with marked trims to the required 2:00.
- [ ] The Sun 13:00 5-minute talk and QA have no item, owner or time: name an owner and an exit check (a timed run-through that plays the 2:00 video), since `docs/DEMO-SCRIPT.md` is superseded.
- [ ] The planned stop distance, the accepted Sunday start time ~~and the organizer's answer on pre-event code~~: see `docs/DEMO-PLAN.md` section 14, questions 9 ~~to 11~~ and 10 (struck Sat Nov 14 18:30: question 11 is closed by the owner decision below).
- [x] Pre-event code (question 11): decided Sat Nov 14 18:30 by Aneesh (TRUTH.md): keep the OpenCane-derived code and disclose it with the statement in `README.md` ("Reused pre-event work") and `docs/DEMO-PLAN.md` section 12; no removal or rewrite. No organizer answer is recorded in writing. Still open: Aneesh checks the disclosure is pasted into the iKompete description (S7, GATE 4).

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
- [x] Build the realistic cart, course, camera views, timeline, sensor-failure controls, and accessible status display. Done for the Armory scene (pull request 4); see the simulation entries above.
- [x] Create the editable OpenPencil simulation layout; visual/contrast QA remains open.
- [x] Independent technical, visual, mobile-width, and offline/failure QA. Done for the Armory scene by an independent visual critic and the Codex CLI; headless browser check at desktop and phone widths (COMPUTED, one Mac).
- [x] Connect the reviewed simulation to the app and update search/context. `/sim/` is served by `server/app/server.py` (200, COMPUTED Sat Nov 14) and by the static site; the Graphify graph is rebuilt on `main`.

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

Earlier handoff, kept for the record and superseded by the start-here section at the top of this file: main is merged and is the sole remote branch. The hardware owner can start the bench now. The automatic merged-code CI run completed successfully; physical checks remain open.
