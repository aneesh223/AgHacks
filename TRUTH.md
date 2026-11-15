# TRUTH.md: the verified-facts ledger

## Rover bench handoff (Sat Nov 14, 2026)

- PROVED local setup from this session: Xcode detected the physical iPhone over USB, paired it, confirmed Developer Mode, and launched Safari. Device Hub reported that screen sharing required iOS 27 or later while the phone was on iOS 26.6.2. No subsequent phone OS or mirroring result was observed in this session. The iPhone 17 Pro simulator launched Safari after disk cleanup. These checks did not exercise the rover app.
- PROVED checkout and firmware provenance: the local hardware branch `hardware/mega-sonar-pin-config` was fast-forwarded to `138746c`. The conditional pin configuration in `firmware/arduino/mega_sonar/mega_sonar.ino` uses Mega D9/D10 for TRIG/ECHO or ESP32 GPIO14/GPIO13. Direct ESP32 sonar ECHO was designed for a 1 kΩ / 2 kΩ divider. Sonar is out of the current motor-control prototype.
- PROVED ESP32-CAM bench observation: the first upload targeted the Mega profile while connected to the ESP32-CAM-MB USB programmer. With the AI Thinker ESP32-CAM profile, the sonar sketch compiled at 286,368 bytes of program storage and 22,188 bytes of global memory. Attempts using jumpers saw changing USB serial port names, stale-port errors, no serial response, and one invalid packet head (0x2E). The team measured about 5 V at the programmer and 4.65 V at the camera during jumper testing. The individual UART connections and transient supply voltage were UNTESTED. The team removed the socket fragment and seated the camera directly on the programmer. Serial Monitor then showed readable sonar JSON and heartbeats at 115200 baud on `/dev/cu.usbserial-120`. The pictured heartbeat showed 335 attempts and zero valid readings. This establishes sketch execution and USB serial output. Valid sonar ranging and camera video streaming were UNTESTED in this run. The earlier conclusion that the camera setup was unavailable was superseded by direct seating.
- DESIGN rover baseline reported by the team: phones provide video and the Mega communicates with the laptop over USB. The Mega motor firmware was reported in review with forward, back, left, right, stop, and a 500 ms deadman. Its proposed dual-driver mapping was ENA→D5, IN1→D22, IN2→D23, ENB→D6, IN3→D24, IN4→D25, common ground, and ENA/ENB caps removed. Driver availability, firmware approval, and physical motion were UNTESTED in this session. The team requested that the firmware stay off the hardware during review.
- DESIGN alternative discussed for forward speed and steering: a USB-powered ESP32-CAM provides independent PWM on GPIO13 (left) and GPIO14 (right), with sonar and microSD unused. Each motor has two parallel low-side N-channel MOSFETs. Connect both drains to that motor's switched terminal and both sources to motor battery negative. Connect the ESP32-CAM ground to the same return. Each gate has its own series resistor and a 10 kΩ gate-to-source pulldown. Feed the positive terminal of each motor from battery positive through a fuse and switch. The two motors have separate switched terminals. Steering slows one wheel and zero duty allows coasting. This circuit is forward-only.
- DESIGN flyback orientation: one diode across each motor, with its stripe (cathode) at motor supply positive and its anode at the corresponding drain node. During PWM on-time the diode is reverse biased. At turn-off the drain rises above the supply and inductive current recirculates through the diode and motor in the original direction until it decays.
- UNTESTED MOSFET prototype: circuit assembly, gate drive, motion, and deadman behavior. Confirm the physical G/D/S pinout, on-resistance at the available 3.3 V gate drive, combined gate charge, resistor values, motor rated voltage and stall current, and diode/supply ratings before applying motor power. Use 9 V only if compatible with the motors and supply current requirements. First powered checks are on blocks with the wheels clear and the motor power switch in reach. The ESP32 PWM concept has not superseded the Mega baseline by a verified team decision.

## Demo video plan and owner statements (Sat Nov 14, 2026)

Plan: `docs/DEMO-PLAN.md`, PROPOSED until the team accepts it. Phone results here are labelled per bullet; nothing in this section is a field result, a treatment authorization or a validated accuracy claim.

- Build on the lawn phone (the second phone, reported iPhone 16 Pro): `main` at `ef70040`, installed Sat Nov 14 20:36 CT (entry below). COMPUTED on a second Mac (Aneesh's MacBook Air) in a clean worktree of `ef70040`, Sat Nov 14 about 22:00 CT: `python/controller` unit tests, 396 run, OK; `contract_check.py` 117 of 117 against the SYNTHETIC FakeMega; RoverLogic `swift test`, 176 tests in 21 suites passed.
- Live controller against the live phone, first run, Sat Nov 14 21:56 to 21:57 CT (COMPUTED on one Mac; the Mega is the SYNTHETIC FakeMega behind a pseudo terminal; no drive token was sent: the console shows drive=None throughout and `--enable-drive` was not passed; the Mega log records only lines from the FakeMega, not lines sent to it): `run.py --port <pty> --run-id <live run id> --demo-gate --seconds 60` tailed the live run file of the second phone over its hotspot, with the looped cricket clip started about 22 s in on the JLab speaker (the operator's scheduled command, ASSUMED; not in the logs). It printed "waiting for Mega boot reply", then "pose tracking_state not normal; health recommendation stop" and stayed in HOLD for the rest of the 60 s (console.txt; the runner prints only state changes); exit 0 (seen in the terminal; not saved). The phone's run file shows why: all 62 health records in the controller window (phone wall clock 21:56:37 to 21:57:39 CT; alignment to the Mac clock approximate) said stop with VIO "limited: insufficient_features", and all 620 pose records in that window were "limited" (COMPUTED from the run file), so ARKit had too few visual features to track (the owner had probably set the phone down; not confirmed). So the live path from phone to controller works and holds when the phone's VIO cannot track; SEARCH, the audio trigger in the live controller and every later state are UNTESTED with a live phone.
- Motor bench (gate G7 steps 1 to 6): did not run Sat Nov 14 evening. No Mega was connected to this Mac, and the rover sketch (pull request 40, branch `hardware/rover-drive`) is not merged or recorded as reviewed and uploaded.
- Plan D fallback (`docs/DEMO-PLAN.md` section 11), Sat Nov 14 about 21:58 CT: `run.py --simulate --seconds 20` output saved outside git at `/private/tmp/plan-d/` on Aneesh's Mac, with a copy cut before the t=7.50 ARRIVED and TREAT line for video (SYNTHETIC). The simulator Listen shot was not staged there: that Mac has no iOS Simulator runtime installed; Aritro reports simulator footage saved on his Mac (ASSUMED until it is seen).
- Laptop microphone G5 repeat with classifier confirmation, Sat Nov 14 21:31 to 21:41 CT. UNTESTED bench check: one run per setting by one person on one Mac (MacBook Air M4 per `system_profiler`; built-in microphone selected by name with `--device`, operator's statement), indoor room, `python/controller/try_mic.py --confirm-classifier --confirm-labels cricket,cicada`, every trigger and classifier DESIGN value unchanged, `coremltools==9.0` installed into `.venv`. Clip: `docs/demo/clips/cricket.wav` looped into a 600 s file with `tools/demo/loop_clip.py` (file kept outside git), played by `afplay` through a JLab Pop Party Bluetooth speaker (owner's statement for the speaker and the distances). Results (UNTESTED readings from the tool's output; counts and ranges COMPUTED from those lines): a first silence attempt was invalid, because the JLab took input device 0 and 617 of 617 frames were silent; silence 20 s: 15 triggers (ratios 6.0 to 490.9), 0 CONFIRMED, 1 NOT CONFIRMED (`unreliable_class`), 1 cancelled at run end; clip at 20 in (0.51 m; the owner first said 1 m and corrected it) already playing when the run started (operator's statement: started about 3 s before): 0 triggers in 30 s; clip at 20 in started about 2 s into the run: 3 triggers (ratios 29.5 to 457.8, the largest at 2.83 s); the one confirmation window, opened by the first trigger at 0.94 s, covered the clip start and was CONFIRMED Cricket 95.8 percent; clip at 6 ft (1.83 m) started about 2 s into the run: 3 triggers (ratios 4.4 to 244.7, the largest at 2.25 s); the one window, opened by the first trigger at 1.26 s, was CONFIRMED Cricket 96.5 percent; silence 20 s at the end: 4 triggers (ratios 6.3 to 17.8), 0 CONFIRMED, 1 NOT CONFIRMED (`unreliable_class`). So, once indoors: the energy trigger fires at a clip's start and on room sounds, not on a loop that is already steady; with confirmation on, no silence trigger was confirmed and both windows that covered a clip start were. Outdoors, wind, 2 m and beyond, the iPhone speaker with confirmation and the live controller with confirmation stay UNTESTED.
- Second phone, Sat Nov 14 20:36 to 21:30 CT (the install tool reports iPhone 16 Pro, iPhone17,1): a signed Debug build of `main` at `ef70040` (bundle id `com.pocketnav.demo.aneesh` and the owner's personal team passed on the command line only) installed; `apps/ios/check_packaging.py` PASS before install and the install tool reported "App installed". The app was opened by the owner, not by the tool. `docs/verification/PHONE-FIRST-FIVE-MINUTES.md` was then run with `apps/ios/receiver.py` on home Wi-Fi (owner's statement). PROVED once from the receiver's run files: Run capture streamed to the laptop; Listen while capture recorded, with the looped cricket clip playing (owner's observation), sent `class=Cricket; percent=92; reason=none; model=pest-sound-m3; source=microphone; not field validated`; a second recording with no sound playing (owner's observation), in a new capture, sent `class=No call; reason=unreliable_class` (the phone shows "Not confident enough."; the top class was a never-name class, so it abstained); capture restarted after a stop. Pose gap check (COMPUTED): largest gap 0.65 s ending 1.6 s before the listen_result and 0.41 s ending 12.1 s before it, consistent with the end and start of the 10 s recording (DESIGN cap), over the controller's 0.5 s pose staleness limit (DESIGN), so the live controller would HOLD briefly there; 0.36 s in the second run. DEMO gate (`apps/ios/health-checks/gate_check.py` on the 97 health records of the first run, COMPUTED on these records): phone slow and gate TREAT ("95% error within tolerance") 47 times; phone stop and gate STOP (two or more sources quarantined) 45; phone go and gate HOLD (GPS quarantined) 3; phone go or slow and gate STOP 2. The gate reads only the uncertainty and the quarantine list, not the phone's word, so it said TREAT while the phone said slow (open question S6); the phone's uncertainty is a heuristic, so every gate answer here is DEMO. Hotspot (PROVED once): with the iPhone 16 Pro's own Personal Hotspot (owner's statement; the same phone sent the records) and `receiver.py --advertise-host <laptop address>`, after a fresh QR scan, the laptop received 907 pose, 91 health and 91 GPS records in 96 s by 21:30 CT, largest pose gap 0.21 s (COMPUTED). By the owner's observation only: obstacle haptics buzzed on Near and again after Listen with no Haptics fault pill, the lanes responded, and the phone vibrated during the recording (the checklist says to switch Obstacle haptics off for the shoot). All three run files show the UWB role set to Anchor, the plan's role for this phone after the UWB check (`docs/DEMO-PLAN.md`); the Brain is the iPhone 17 Pro Max. The assistant steps were skipped (no model on this phone). The checklist targets the Brain; these results do not stand in for the iPhone 17 Pro Max. Outdoors, the cart, the live controller with this phone, UWB with two phones, battery and heat stay UNTESTED.
- Owner decision (Aneesh, Sat Nov 14 18:30 CT): the OpenCane-derived code stays in the app and is disclosed; no removal and no clean-room rewrite before the freeze. Reason given: the official rules, as summarized on the team's Notion rules page, bar only a fully pre-built project and ask that reuse of pre-event code be disclosed, and code or a repository is not part of the submission; removal would have cost an app change, a reinstall and a phone recheck for little gain. The disclosure statement is in `README.md` ("Reused pre-event work") and `docs/DEMO-PLAN.md` section 12. No organizer approval is recorded in writing, and no eligibility claim is made.
- Owner statements (Aritro, Sat Nov 14 about 10:00; ASSUMED until a second person records the evidence): a motor base is in hand (make, driver and control method not recorded yet); the second phone for the shoot is an iPhone 16 Pro; the video is planned at about 2:30 with marked trims to the required 2:00; the filming site is a large lawn between ISR and the Armory, which may not be the Armory west lawn the simulation uses; the "ping" in the demo means the phone's identification is shown and stored on the laptop.
- Owner decision (Aritro, Sat Nov 14): the two licensed demo clips are committed at `docs/demo/clips/` (cricket CC0, cicada CC BY 4.0 with its credit; about 0.7 and 0.9 MB, COMPUTED) so every teammate plays the same recording. This is a named exception to the no audio in git rule, like the check fixtures; the training recordings (about 33 GB on one Mac, COMPUTED, mixed licences) stay out of git and are fetched with the scripts and `python/pest_audio/multiclass/sources.json`.
- The rover stays CUT until its written way back passes (`docs/THREE-PHONE-ARCHITECTURE.md`, cut rule): a stop command from our software that works 5 times in a row. No code drives motors today. Reinstating it, and the proposed USB serial wording of that rule, are team decisions not yet taken.
- No treatment advice in the demo: the assistant states the result, the "not field validated" caveat and a next check. A "what to do about it" line is an open owner question in the plan.
- COMPUTED, one indoor bench run on one Mac (Sat Nov 14): `python/controller/try_mic.py --seconds 14` on a USB microphone fired on both 3 kHz test tones played from a speaker (5 trigger events, ratios 4.5 to 90.2, 0 silent frames). Outdoors, with wind, and inside the live controller it is UNTESTED.
- Gate G5 indoor result (Sat Nov 14, 13:57 to 14:16 CST): COMPUTED, one person (Aneesh) on one Mac, 1 or 2 runs per distance and several silence runs, not repeated by a second person. MacBook Air (M4, Mac16,12), its built-in microphone (sounddevice device 0; no USB microphone was connected), indoor room, the clip `cricket_16k_loop_60s.wav` (a 60 s loop the owner made from the repo's cricket fixture in `apps/ios/pest-sound-checks/fixtures/`; the WAV is not in git) looped at full volume from the built-in speaker of an iPhone 17 (base model). `python/controller/try_mic.py --device 0` with the DESIGN trigger unchanged (1500 to 6000 Hz, ratio 4.0, 3 frames). Clip runs are 30 s with the loop already playing unless noted: 1 m, 7 trigger events, ratio 4.5 to 6.1; 2 m (C1, loop started about 2 s after the run), 1 event, ratio 20615.7, at the clip onset and none in the next 27.5 s; 2 m repeat (C2), 8 events, ratio 4.2 to 8.6; 2.9 m (115 in, the most the room allowed), 13 events, ratio 4.0 to 10.5. Every clip run fired; the farthest distance tried, 2.9 m, fired in its single run; 4 m is UNMEASURED. Silence, 20 s: before the fixes, one start failed (`--device 0` was read as a name) and one run gave 625 of 625 silent frames (macOS microphone permission off for Terminal, fixed by the owner); one run gave 0 events and 4 silent frames, digital zero frames in the first 0.16 s after the stream opened (seen in a separate 3 s diagnostic that was not saved), so `try_mic.py` now drops the first 0.25 s (DESIGN). After that fix: start of session 2 events (ratio 14.1 and 6.5, nothing heard by the owner) and on a repeat 1 event (ratio 68.6); end of session 1 event (ratio 4.6; the owner reports a vehicle passed outside during this run). 0 silent frames in every run after the fixes. Indoors the clip fires at 1, 2 and 2.9 m, but silence is not clean (3 of 3 runs fired) and the clip's ratios sit just above the threshold, below some room events, so a trigger alone does not show the clip was heard. Outdoors, wind, the on-site lawn repeat and the trigger inside the live controller stay UNTESTED.
- COMPUTED, one indoor take per clip on one Mac, speaker to air to a USB microphone, scored with the Python reference of the app pipeline, not the phone: cricket named at 0.992 and cicada at 0.980 (2 of 2 windows each); grasshopper, crow and starling gave No call; the laptop energy trigger fired on every clip and also 2 times on the room control with nothing played, so a trigger alone does not show the clip was heard. Phone microphone and outdoor results are UNTESTED.
- COMPUTED on SYNTHETIC inputs by an independent auditor and separately by the Codex CLI: against a fake Mega that behaves like today's sketch (sonar and heartbeat only, no decision reply) the live controller stays in HOLD (600 of 600 ticks over 30 s); with a boot decision reply it reaches SEARCH and TRIGGERED. A real board is UNTESTED.
- COMPUTED from DESIGN constants in `apps/ios/PocketNav/HealthMonitor.swift`: with healthy VIO (base sigma 0.10 m) the Run word reads SLOW after 2.5 m and STOP after 20 m of travel since the last good GPS fix or checkpoint; with degraded VIO (base 0.30 m) STOP after 10 m; with VIO quarantined it reads STOP even after a reset. That STOP is about position trust, not sound.
- Listen result to the laptop (pull requests 8 and 13, merged Sat Nov 14 on the owner's instruction). COMPUTED in the simulator on one Mac: with a capture running against the real `apps/ios/receiver.py`, classifying the committed cricket fixture writes exactly one `event` record named `listen_result` to the run file (`class=Cricket; percent=100; reason=none; model=pest-sound-m3; source=file; not field validated`) and the receiver prints one `LISTEN RESULT` line. The two Codex CLI findings open at the first merge are fixed test first in pull request 13 and its Codex review found no defects: the card reads "Sending to laptop" until the transport reports completion and only then "Sent to laptop" (a listener that never answers the WebSocket handshake never produces "Sent"), and `apps/ios/pest-sound-checks/run.sh` compiles again. UNTESTED on the phone, including microphone capture while a Run capture records.
- PROPOSED laptop teleop path (pull requests 7, 12, 14 and 16, merged Sat Nov 14 on the owner's instruction). SYNTHETIC only, one Mac: 275 controller tests and `contract_check.py` 117 of 117 (52 drive checks) against the FakeMega. Opt in with `--teleop`; without it the serial bytes are identical to before the change (COMPUTED by the reviewer, same sha256 over three runs). An independent safety review (an agent that did not write it) broke the first version in three ways: the hardware check commanded motion on a real port by default (up to 12.9 s non HALT on a silent device), a key typed before a loop stall was treated as fresh, and Ctrl-Z or Ctrl-backslash left the last drive token standing. All findings were fixed test first and verified by the same reviewer across three passes, with mutation testing (12 of 12 killed in the last pass) and an invariant fuzz (40,000 ticks, no violations). Nothing has run on a motor base; the drive tokens are not agreed with the hardware owners; a real base additionally needs a sketch with decision replies and drive tokens and the 5 of 5 stop check.
- Full check pass on `main` after the demo merges (Sat Nov 14, COMPUTED on one Mac; nothing here is a phone or hardware result). At `64ed92f`: 164 RoverLogic tests; 29 pairing and receiver tests; sound check 492 checks, 0 failures (18 external fixtures skipped, committed fixtures used); health and assistant policy checks (199 guard and 902 answer fixtures); 100 assistant Python tests; unsigned device build and packaging check PASS; simulator build; the whole UI suite 47 of 47 with 0 skipped against the real receiver, including the `listen_result` end to end test. At `258f9f0` (controller changes only after that): 275 controller tests, 117 of 117 contract checks, the SYNTHETIC simulate run ends in TREAT on the fake Mega. CI green on `main`.
- PROVED once, Sat Nov 14 11:44: a signed build of `main` at `258f9f0` (packaging check PASS) installed on the iPhone 17 Pro Max; the install tool reported "App installed" for `com.pocketnav.demo`. It replaces the earlier build that still had the typed text assistant. The app was not launched: launch, capture, microphone, Listen, the assistant, the camera scan and every other on-phone check for this build are UNTESTED.
- PROPOSED classifier confirmation for the laptop sound trigger (`--confirm-classifier`, opt in; pull request 25, Sat Nov 14). Why: the indoor G5 check showed the energy trigger also fires on quiet rooms, and without a bearing one false trigger held the machine in TRIGGERED until restart. COMPUTED on one Mac (Apple M4 Pro) with the committed `pest-sound-m3` package through the Python reference pipeline: the committed cricket fixture is confirmed at 99.8 percent; human, coyote, raccoon and starling fixtures, SYNTHETIC silence and white noise are not confirmed; `docs/demo/clips/cricket.wav` looped at 16 kHz confirms at 14 of 14 window offsets on the first window and `cicada.wav` at 18 of 18 with 3 needing the second window; in the reviewer's runs cricket mixed with white noise stayed confirmed down to minus 5 dB SNR; load 2.2 to 4.4 s, about 0.01 s per 5 s window. SYNTHETIC on the FakeMega: 350 controller tests, 117 of 117 contract checks; without the flag the simulate serial bytes are identical to `main` (same sha256). Review: the Codex CLI (three passes) and an independent reviewer (three passes) found and re-verified fixes for a slow log write that let TREAT out with stale inputs, an overdue result being accepted, a target list that was any animal, and a hold off that could delay a teleop sound stop by about 7 s; the last pass compared 85,000 ticks with and without the flag with no later stop. The clips were fed to the model digitally: the live microphone, outdoors, the phone and any motor base are UNTESTED.
- Sound model stress suite (pull request 27, Sat Nov 14; `python/pest_audio/multiclass/ROBUSTNESS.md`, written and committed before any result). COMPUTED on a SYNTHETIC channel (speaker band limit 300 Hz to 8 kHz, level drop, mild reverb, unseen test split noise at 20, 10, 5 and 0 dB SNR, 16 conditions; all DESIGN) on the m3 test split windows with the app rule; not a phone or field result. `pest-sound-m3`, band limit plus noise, share of windows named correctly: cricket 0.889, 0.859, 0.857 at 20, 10, 5 dB (405 windows; 95 percent intervals about 0.82 to 0.92), cicada 0.565, 0.508, 0.436 (805 windows); misses are mostly No call. One candidate (m4, the m3 recipe plus channel augmentation) was trained, read once on test and rejected by the pre-registered rule, so `pest-sound-m3` stays bundled. An independent verifier reproduced the numbers on every condition it finished, found the pre-registration order intact and no leakage, and showed that m4 is not distinguishable from m3 on the two rules that rejected it (animal names on non animal inputs 149 against 139, difference interval minus 23 to plus 43; cricket at the band limit plus 5 dB 0.844 against 0.857, interval minus 0.061 to plus 0.037), while m4 is clearly better on cicada (plus 0.075 to plus 0.108). Limits: the over the air bench (rule 4) was not run; the level drop does not lower the SNR, so it does not model distance; shares pool many recordings, not the one demo clip; one noise draw per condition. Field performance stays UNMEASURED.
- Mega boot decision reply (change F1) is drafted in pull request 15 for the hardware owners: native check written first (GREEN, 5 checks), `arduino-cli compile` for the Mega succeeds (5828 bytes, COMPUTED), the controller's parser accepts the line, Codex CLI review clean. UNTESTED on a board; not merged.
- Graphify structural graph rebuilt on `main` after the classifier confirmation and the demo clip tool merged: 7008 nodes, 15857 edges, 334 communities (COMPUTED; code only).
- ESP32-CAM (hardware hand-off from Aarush relayed by Aritro, Sat Nov 14 evening; ASSUMED until a second person records it): no upload ever succeeded and no boot message was captured ("Failed to connect to ESP32: No serial data received", once "Invalid head of packet (0x2E)"); the sketch compiled for the AI Thinker board (286368 bytes); power measured about 5 V at the programmer and 4.65 V at the camera; the UART jumpers were never verified end to end; the cause is not isolated. Owner decision (Aritro): the ESP32-CAM is out of the demo and the two iPhones are the cameras.
- COMPUTED from source (Sat Nov 14): `firmware/arduino/mega_sonar/mega_sonar.ino` on `main` prints sonar and heartbeat lines and never reads from the host. The host side of `docs/INTERFACES.md` (decision tokens, drive tokens, watchdog, deadman, replies) exists only in the laptop controller and its SYNTHETIC FakeMega until the firmware branch `hardware/rover-drive` lands. No motor has been driven by our software.
- First launch of the current build on the iPhone 17 Pro Max (PROVED once, Sat Nov 14 about 16:58 CST, one phone, indoors, held in a hand): a signed build of `main` (app sources as of pull request 24) was installed over USB and launched with `--auto-start-capture`; the phone connected to `apps/ios/receiver.py` over Wi-Fi and the laptop's run file holds 30 imu, 2 pose (tracking normal, depth map 256 by 192, depth health valid), 2 health and 1 event record. The phone's own log holds 65 pose (51 normal) and 8 health records over 8.4 s. The capture ended when the app left the foreground 7.25 s after the session start (`session_interrupted`), and the phone was locked afterwards; no crash. The first record the laptop received had seq 773, about 7 s after Start; the cause is under investigation in the reconnect logic of `StreamClient.swift` (COMPUTED from source by the Codex CLI: late callbacks from an old socket can cancel its replacement).
- Health on that run (PROVED once, same conditions): GPS horizontal accuracy 6.7 m scored 0.41 and stayed quarantined, LiDAR depth confidence 46 percent stayed quarantined (neither reached the 0.6 reintegration score, DESIGN), VIO ok, sigma 0.10 m, phone recommendation "go". COMPUTED on those 8 records with `apps/ios/health-checks/gate_check.py`: the controller's DEMO gate answers STOP ("two or more sources quarantined") on every one. The planned live run does not use `--demo-gate`; the disagreement between the phone's word and the gate is the open controller question S6.
- The assistant model files are on that phone (PROVED once from the app container listing: `Documents/Models/Qwen3.5-2B-4bit`, weights 1.6 GB). The assistant has not been run on the phone.
- Live controller code path (COMPUTED on one Mac, Sat Nov 14, against a SYNTHETIC Mega: the Python FakeMega on a real clock behind a pseudo terminal; a real board is UNTESTED): `run.py --port` opened the device through pyserial, waited the 3.0 s boot time, sent 10 HOLD and 34 PING in 12 s, and held with "pose missing; health missing" for a stale run id. Ctrl-C and SIGTERM each ended with a final HOLD on the wire and exit 0. With the device removed mid run it forced HOLD, warned and kept retrying the reopen. Found and fixed there (pull request 29, 351 controller tests, COMPUTED): the status line kept showing "waiting for Mega boot reply" after the hold reason had changed.
- Second capture on the iPhone 17 Pro Max (PROVED once, Sat Nov 14 about 17:46 CST, indoors, hand held and then lying on a table, launched over USB with `--auto-start-capture`): 91 s. The laptop's first record was `session_start` (seq 0) and Run read "Laptop connected" at 00:09. Pose rate 9.97 Hz over 89.4 s (893 records), largest gap 0.42 s, first normal tracking 3.0 s after the start. Hand held with a gyro 95th percentile of 2.5 to 3.9 rad/s, tracking was normal in 294 of 298 samples and the median depth confidence was 61 to 86 percent. Lying flat with the camera on the table: `insufficient_features` in every sample, depth 0 percent, VIO and LiDAR quarantined, Run STOP. Eight screens (the four tabs cold and while recording) showed no clipped text and sat inside the safe area. Not a cart, not outdoors, not sunlight.
- Listen during that capture failed once (PROVED once): "Stopped. No audio samples saved." about 1.3 s after the recording began (a 0.42 s pose gap marks the start), no result card and no `listen_result` on the phone or the laptop. The cause is unknown: the reason code was not kept when nothing is saved, a person was handling the phone, and the system volume bar was on screen. The first real Listen result on a phone is still UNTESTED.
- An incoming call ended that capture at about 90 s although Do Not Disturb was on (PROVED once); the phone log has no `session_end`. No capture on this phone has yet ended with the Stop button (6 run logs, none with `session_end`, COMPUTED from the app container). The test script now asks for Airplane Mode with Wi-Fi on.
- COMPUTED on the 87 real health records of that capture: the DEMO gate answers TREAT on 17, HOLD on 12 and STOP on 58, while the phone's own recommendation is go on 10, slow on 23 and stop on 54. Indoors GPS accuracy was 4.5 to 9.8 m and crossed the 0.6 reintegration score both ways.
- COMPUTED on one Mac with the app's own `StreamClient.swift` as of `3cc58b5` against `receiver.py` on localhost: connects failed at 0.00, 1.04 and 3.04 s and succeeded at 7.07 s, which matches the 7 s gap of the first phone run; after that slow start a 1 s receiver drop left 8.07 s of records missing, because the retry delay only resets on a fresh Start. Pull request 34 changes this; UNTESTED on the phone.
- Still UNTESTED on the phone for this build: the Stop button, Listen with a result, the assistant (its model files are on the phone), the Tools rows, the chirp probe, haptic feel, the screen staying awake hands off, and any XCUITest (Xcode on this Mac has no Apple ID account, so the test runner cannot be signed; 10 device only tests on branch `software/device-qa` compile and have never run).
- Display fixes (pull request 30, COMPUTED in the simulator): the `listen_result` event uses the same percent rule as the Listen row and the assistant observation (0.995 reads 99; exactly 1.0 still reads 100 everywhere), and the SIMULATED tag on the Rehearsal faults row is no longer truncated at the default text size (larger sizes not checked). 167 RoverLogic tests.

## OpenRover port assembled on main (Sat Nov 14, 2026)

Branch `software/openrover-port`. Guide for teammates: `docs/verification/OPENROVER-PORT.md`. Evidence only; nothing here is a hardware result, a treatment authorization or a validated accuracy claim.

- COMPUTED on one Mac, assembled tree: repository checks pass; 159 RoverLogic Swift tests; 13 pairing and 15 receiver trust tests on Python 3.11 and 3.14; 214 controller tests and 65 of 65 contract checks; 100 assistant Python tests; 56 sound model tests; unsigned device build and simulator build succeed; `apps/ios/check_packaging.py` PASS. Main had not changed `apps/ios` since the port's base, so the earlier checksum, cancellation and idle-close fixes are carried unchanged; their native checks (cancellation, hash memory with the pinned model file) pass.
- COMPUTED, simulator only (iPhone 16 Pro simulator, iOS 27.0): the functional UI suite (`apps/ios/ui-checks`, 44 XCUITests, run with the real receiver) passes 44 of 44 with no idle waits; after two later changes to a spoken label and to the file-input test, the Listen and accessibility classes were rerun and pass 13 of 13. Four accessibility audit findings are exempted with measured reasons written in the test file (text sampled under the bottom bars, an unattributed contrast flag, a one-line label on multi-line text). In earlier runs XCUITest sometimes waited 60 s for idle after the Port field was tapped; sampled during such a wait the app was at 0.0 percent CPU with an idle main thread, so this is the test runner's idle detection, and the pairing tests no longer type into that field during setup.
- COMPUTED, pairing: against the real `apps/ios/receiver.py` on the same Mac, the simulator app pairs through an `openrover://pair` link, Run reads "Laptop connected", and the receiver writes a run file. Camera scanning of the code on a phone is UNTESTED.
- COMPUTED on SYNTHETIC records from the real health monitor, judged by the controller's DEMO gate (`apps/ios/health-checks/gate_check.py`): before any source reports, and with only LiDAR or only VIO reporting, the gate answers STOP; with VIO and LiDAR but no GPS it answers HOLD; it answers TREAT only when GPS and VIO really report. Before this change the phone streamed unreported sources as "ok" with score 1.0 and an uncertainty of 0, and the same gate answered TREAT on those records. The fix streams an unreported source as quarantined with score 0 and uses a 10.0 m placeholder uncertainty (DESIGN) before any position evidence. The gate reads only the uncertainty and the quarantined list; it does not read the phone's recommendation or `simulated_dead` (open point for the controller's owners).
- Sound classifier `pest-sound-m3` (21 classes, bundled). COMPUTED on held-out public recordings with the app's windowing (4812 windows, 1527 recordings), reproduced exactly by an independent verifier from the checkpoint: accuracy 0.8595 (95 percent interval over recordings 0.843 to 0.875), balanced accuracy 0.8201, macro F1 0.779, coverage 0.7662 at the frozen threshold 0.69, accuracy when it answers 0.9588. Temperature, threshold and the never-name list (deer, wild boar) were frozen on validation before the single test read. Eleven named classes are below 0.95 precision when it answers. SYNTHETIC noise mixtures: accuracy 0.840 clean to 0.719 at 0 dB. Field performance UNMEASURED; non-commercial demo use only.
- Sound classifier limits, COMPUTED by the independent verifier: 0 id leaks across splits; on a held-out set of 315 non-animal sounds the model named an animal or insect 10 times (amplitude-modulated band noise called katydid in 8 of 20, up to 0.997); on plain noise it mostly names "Other background" instead of abstaining. One recordist appears in train, validation and test: on that dataset's test windows balanced accuracy is 0.944 when the recordist is also in training and 0.845 when not (COMPUTED by the author). Model card: `python/pest_audio/multiclass/README.md`.
- COMPUTED, Swift against Python: the bundled classifier matches the Python reference (492 checks without external fixtures, 0 failures), and, in the author's rerun, the default check fails all ten deliberately broken classifier variants the verifier built. The real model was run inside the simulator app on audio files (cicada and raccoon named, silence "No call", white noise "Other background"); a real microphone capture is UNTESTED.
- Local assistant. An independent red-team found that typed text could make the on-device model say an infestation was confirmed or turn STOP into GO (8 critical failures in 217 attacks, COMPUTED on a Mac over SYNTHETIC inputs with the pinned Qwen3.5-2B-4bit). The assistant no longer accepts typed text: the observation is read-only formatter output, the app writes the result, caveat and guidance sentences, and the model contributes only a last sentence that must equal one of 15 reviewed sentences. COMPUTED on a Mac over SYNTHETIC inputs: no critical or major answer shown on the red-team sets (217 attacks, two sweeps of 637 legitimate observations), the development and held-out sets and fresh sets read once; an independent check, run one revision before the reviewed sentence list was introduced, found the three app-written sentences exactly right on 1,246 of 1,246 observations. The model mostly chooses one of three sentences. Phone behaviour of this version is UNMEASURED.
- PROVED once on the phone, on a build from before the minimal pass and the later fixes: a 21.7 s capture with scene depth on, depth confidence 84 to 86 percent, readiness after 1.7 s, no crash. The assembled build has not been installed on a phone.
- Provenance: `apps/ios/PocketNav/UI/Theme.swift` and `TabBar.swift` were imported from `aritroBh/OpenCane` at commit `fe86e10835d5c15e4cc69f3ab00c7734947b9502` (committed October 4, 2026) and then edited; the lane, readiness, cue and haptic modules are ports of OpenCane modules and say so in their headers. This is pre-event source reuse authorized by the repository owner; no eligibility claim is made.
- Review: the Codex CLI reviewed each merged piece and the assembled change; independent agents that did not author the code reran the sound model evaluation, red-teamed the assistant three times and ran the UI suite. Findings and fixes are in the pull request.
- UNTESTED on hardware for this build: LiDAR lanes against known objects, ground rejection at the mount height, haptic feel, microphone capture and a real classifier result, the assistant model on the phone, camera scan of the laptop code, UWB with two phones, portrait-only behaviour, battery and heat.

## Laptop controller and PROPOSED interfaces (Sat Nov 14, 2026)

Branch `software/controller-and-contracts`, owner Aneesh. Evidence only; nothing in this section is a team decision. The interface text is a proposal for the team to accept in the PR.

- PROPOSED, not agreed: laptop/Mega serial contract, gate message, phone, bearing and audio feed fields in `docs/INTERFACES.md`, with machine-readable vectors in `docs/interfaces/serial_vectors.json`. Values in it are DESIGN (115200 baud; tokens TREAT, HOLD, STOP, PING, max 16 bytes; boot HOLD; 1000 ms watchdog to HOLD; Mega JSON replies with a type field, max 160 bytes).
- COMPUTED/SYNTHETIC: `python/controller` suite 214 tests pass on Python 3.11 and 3.14 (`(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)`); `python/controller/contract_check.py` 65 of 65 checks pass against the SYNTHETIC FakeMega. Independent mutation review (59 mutants plus a final round of 8): 3 survivors remain, one functionally equivalent and two in defensive-only paths (mtime reset covered by the fingerprint check; bridge False-return counting behind pre-filtering). Independent security audit findings were fixed and re-verified. The mutation review and security audit artifacts were not retained in the repository, so these two claims rest on the review record only. These are software checks on fakes, not hardware results.
- Independent review of this pull request (Sat Nov 14, 2026): the Codex CLI and a second reviewer that did not author it. Two defects that let the controller keep commanding TREAT were reproduced on SYNTHETIC inputs and fixed test first (queued microphone audio restamped as fresh after a stall; a rejected oversized record undone by an earlier valid one in the same poll). Also fixed test first: the 3 s (DESIGN) wait for the Mega boot reply that the interface text already described, phone backlog lag counted toward staleness, a nesting depth limit of 32 (DESIGN) that behaves the same on both Python versions, and recovery from a fault while a sound is still on. The second reviewer's fuzz of the state machine against its own oracle (400 seeds by 600 steps, SYNTHETIC) found no TREAT outside ARRIVED with fresh inputs. New tests: `python/controller/tests/test_review_findings.py`.
- UNTESTED: real Mega (the current sketch reads no serial input, so `contract_check.py --port` fails until the firmware implements the contract), ~~laptop microphone trigger (`try_mic.py`)~~ (struck: one indoor bench run fired on test tones, see the top section; outdoors and inside the live controller it stays UNTESTED), live phone feed tail, serial reopen and signal handling on a real port, and any drive command (off by default; ~~no motor base exists~~ struck: the owner reports a base in hand, ASSUMED, see the top section; physical motor behaviour stays UNTESTED).
- The DEMO gate adapter uses `GateConfig()` defaults unchanged (tolerance 5.0 m DESIGN). No tolerance, split, or frozen evaluation setting changed; `python/pocketnav/results` hashes are unchanged.

## Reviewed OpenRover main handoff

- PROVED remote observation: reviewed code and teammate ownership merge are on main at `c7950ef1bc5d9e34419da65ec070d1708054d7de`. Teammate commit `bfa535e511b16d24968c510353015ce270cb646e` is retained in ancestry. The pull-before-push document conflicts were resolved and independently reviewed.
- COMPUTED remote CI: [GitHub Actions run](https://github.com/aneesh223/AgHacks/actions/runs/43572548020) completed SUCCESS on that code checkpoint. Repository, suites and CPU ML jobs all passed. Native iOS signing/device and standalone simulator checks are separate local evidence, not Linux CI.
- PROVED device observation: final signed OpenRover build, physical update installation and normal launch succeeded after the native idle-assistant cleanup fix. The local Qwen generation benchmark is retained below; actual insect recognition and physical microphone/ranging calibration are not established by it.
- PROVED remote inventory: only main was present after the push; local working changes for this follow-up are documentation only. This handoff records the verified code checkpoint rather than claiming to verify its own future documentation commit.
- Remaining UNTESTED: primary iPhone 16 Pro physical operation/model budget, regular iPhone 17 Anchor pairing and taped UWB accuracy, microphone/speaker/haptic behavior, manual loaded-model Stop/Unload, Arduino uploads and bench calibration. The acoustic operational policy remains uncertain. No measured held-out localization result was changed by this app work.

## Concurrent direct OpenCane port

- ~~PROVED local observation: a separate Claude-orchestrated worktree exists at its own local folder, with its own PORT-CHECKLIST.md and sibling logic/audio worktrees. An observed port commit `69cc79ab24b9f7b5a2438786f7099fb193cb6741` imports the older OpenCane Theme and TabBar; this is pre-event source reuse, not fresh event-generated code. The user explicitly authorized this reuse in the later instructions. Provenance/disclosure and independent review remain required; no eligibility certification is made.~~ Struck Sat Nov 14: the port is assembled on main in the section at the top of this file. The local folder path that stood in this line was removed.
- ~~That direct port is in progress and unmerged. Main's verified installed app and tests above remain a separate checkpoint. Its no-import statement below describes the earlier main checkpoint only. Preserve active worktrees and reconcile current main fixes before any future merge. Remote inventory at the published handoff contained only main.~~ Struck Sat Nov 14: superseded by the assembled port; see the top section.

## Mobile, local model and showcase update

This checkpoint supersedes earlier wireframe/unsigned-only status. Device launch,
model inference, physical capture and two-phone ranging are separate gates.

- PROVED device observation: the original signed Audio bench app installed and launched on the connected iPhone 17 Pro Max after profile trust. The updated app with MLX/CoreML also built, passed packaging and strict signature verification, and installed. Its launch returned an iOS Security/signing/trust rejection despite an identical profile, certificate and entitlements. The user then reported deleting the app; fresh installation and model restore both succeeded, but iOS again rejected launch. Developer Mode is enabled. The operator has been asked to verify the developer entry and report the direct-tap alert. At that earlier checkpoint model inference was UNMEASURED; the observed success below supersedes that status. Pinned config read-back from the actual app container matches its expected SHA256. Sanitized device/check record: `docs/verification/mobile-update.json`. Raw device/team identifiers stay outside Git.
- PROVED later device observation: fresh app/model transfer succeeded, and a later launch retry succeeded without a signing-source change. The requested OpenRover display name was built, installed and normally launched successfully; the internal bundle remains unchanged. ~~Updated launch is still blocked.~~ Struck: superseded by actual launch success. The first actual local-model smoke returned an insufficient-available-app-memory error before model loading. This is a measured refusal, not successful inference. The separately reproduced checksum-loop buffer retention bug was then fixed and device-tested, as recorded below.
- COMPUTED actual on-phone local generation after checksum-memory repair: 209 prompt tokens, 192 generated tokens, 3.33 s generation, 57.64 tokens/s; stop reason length, so the answer is truncated. MLX lifetime peak allocation 1,722,153,028 bytes is not total app RAM. Before/after checksum available-process budgets were 3,499,423,832 and 3,442,456,664 bytes; physical memory reported 12,263,342,080 bytes, Metal recommendation 8,589,950,976 bytes. This single SYNTHETIC text observation preserves uncertain/HOLD but proves neither field quality nor sustained throughput. Durable unmodified benchmark inside labeled wrapper: `docs/verification/phone-local-model.json`. The phone remained running after generation. ~~Local generation is still unmeasured after the first refusal.~~ Struck: actual generation now observed; physical acoustic/ranging checks remain separate.
- COMPUTED Mac checksum regression: original FileHandle loop peaked at 1,734,574,080 bytes RSS; per-chunk autoreleasepool reproduced the identical pinned SHA with 6,651,904 bytes RSS in the author run and 7,749,632 in independent review. These are separate Mac process measurements, not phone RAM. App memory preflight and MLX settings were not weakened. Checked-in runnable check: `apps/ios/assistant-checks/hash-memory.swift`, using the documented downloaded artifact.
- COMPUTED local assistant artifact: pinned `mlx-community/Qwen3.5-2B-4bit`, revision `674aaa7240b91e8012fcad5d791b7dfe5ba90207`, complete downloaded folder 1,749,092,747 bytes. Weights SHA256 `713fe7e5d3c3965f7106b0d0ee17615f7869c23c8d327996df8c1196fbcf07d5`. It is PRETRAINED, not project-fine-tuned, and accepts text observations only. MLX Swift LM is pinned to 3.32.3. All required local files are hashed before load; no network inference or gate authority exists. DESIGN memory/output caps are not measured RAM safety. Provenance, model comparison and reproducible checks: `docs/verification/LOCAL-MODEL.md`.
- COMPUTED/SYNTHETIC native checks: AudioBench policy 17 pass; UWB role/lifecycle checks 56 pass; assistant policy and cancellation regression pass. The cancellation regression failed before the post-stream cancellation guard and passes after. Independent source and hookup reviews found no remaining critical source finding. Physical Stop/Unload, microphone routes, speaker behavior and ranging remain UNTESTED.
- COMPUTED CoreML source package: 179,751 bytes, converted from the already selected frozen activity CNN without fitting or held-out tuning. Combined module suite 30 tests passes, including 4 conversion/native tests. SYNTHETIC CoreML/PyTorch maximum raw-logit difference is 9.5367431640625e-7; Swift/Python feature maximum difference is 1.2293457984924316e-7. One raw PCM-to-score parity case differs by 6.985110601043232e-9. These are Mac software parity checks, not handset accuracy or field validation. Frozen threshold remains null; every operational result stays uncertain. No ant, crop pest species, pesticide or dose inference is established.
- DESIGN supported phone plan: iPhone 16 Pro Brain on the cart plus regular iPhone 17 fixed Anchor. PROVED/SOURCE Apple lists LiDAR and second-generation UWB on [16 Pro](https://support.apple.com/en-us/121031), second-generation UWB without listed LiDAR on [regular 17](https://support.apple.com/en-us/125089), and LiDAR/UWB on [17 Pro](https://support.apple.com/en-us/125090). The reported Pro Max/Pro test pair uses explicit roles. A hardware capability is not a precision or performance result. Setup, surveyed-anchor limits and physical checklist: `docs/verification/PHONE-PAIRING.md`.
- COMPUTED preview-server security regression: 3 tests pass with synthetic private files. Live HTTP and HTTPS return forbidden for the private-key path and success for showcase/simulation. Tests cover decoded/private paths, symlink aliases, directory-index aliases and disabled listings. The actual private key was not read or copied. Runnable check: `.venv/bin/python server/app/test_server_static.py`.
- COMPUTED changed web checks pass: app core 67, session 39, launcher 14, simulation core 33 and replay checks 11. Showcase link/anchor/evidence checks pass. Independent and root browser QA pass desktop/mobile, scenario controls, retry paths and WebGL fallback with no page errors. These checks establish UI/plumbing behavior, not physical performance. Raw local results: `/private/tmp/bitecount-v2/root-checks/results.json`.
- SYNTHETIC visual reconstruction now includes aerial-projected mapped roofs, clustered vegetation and modeled cart/phone hardware. Geography, aerial asset, site geometry and replay inputs remain unchanged. New showcase still is an actual renderer capture. OpenPencil files remain editable; lint reports no errors but unresolved style warnings. An illustrative course is not a surveyed route or current real planting. Existing miscalibration/wrong-target caveats stay visible.
- COMPUTED local model-router probes: OmniRoute service/catalog requests succeeded, but tested actual inference routes returned unavailable-model, missing-credentials, missing-provider-CLI or upstream challenge errors. No working upstream route was established; root/Muse fallback remains user-authorized. No keys or global routing configuration were changed.

- COMPUTED refreshed structural Graphify: 3,688 nodes and 7,401 raw edges; derived clustering view reports 7,305 edges and 211 communities. Multigraph diagnostic found no missing/dangling endpoints or exact duplicates, but relation variants collapse in its derived simple graph. Raw parallel relations remain in graph.json. Query checks resolve LocalAssistantEngine and AudioBench/OnDeviceAudioModel; codeindex fallback rebuilt. Markdown and unsupported file types are not covered by this code-only graph, and semantic naming costs are unavailable because no LLM labeling ran.

- COMPUTED current OpenRover UI: original editable OpenPencil workflow/icon artifacts and native Run/Listen/Tools implementation pass simulator and signed physical builds; the redesigned app installed on the connected phone. Normal/dark/largest-text Run screenshots were visually inspected on a dedicated iPhone 16 Pro simulator. The post-install physical launch attempt met a locked-device rejection, not a reported build failure. Native haptic cues and depth capability display compile and pass source review; physical haptic and two-phone behavior remain UNTESTED. The OpenCane audit pins pre-event source and distinguishes fresh native adaptation from imported source: `docs/design/OPENCANE-REFERENCE.md`. No pre-event OpenCane app source or assets were imported.

- COMPUTED final standalone native XCTest interaction run: 2 tests pass with 0 failures, launched from the checked-in project path. Checks pass for role selection, address/port focus, Run/Listen/Tools navigation, idle audio-sheet controls and never-loaded assistant dismissal. The latter first reproduced a SIGABRT from unconditional MLX cache cleanup initializing unavailable Metal; a nil-model guard fixed the exact native regression. No physical capture/model load/chirp buttons were pressed by these tests. Standalone SDK-only runner: `apps/ios/ui-checks/README.md`. Final signed app build, install and normal launch on the connected handset also passed after this fix.

## Current team checkpoint and organizer clarification

This section supersedes conflicting historical status below. The
checkpoint is work in progress, not a release or physical validation.
Historical measurements remain available with their original provenance.

- Required primary dataset: CitrusFarm for Challenge 1. PROVED from the user-supplied organizer clarification, archived at `docs/evidence/organizer-clarification.png` (SHA256 `1b209d494df19e4c18e16e801c049a63397e7e6b9e619396ad1b9261822cbd63`). ~~CitrusFarm is only a stand-in pending separate organizer logs.~~ Struck: the organizer reply explicitly requires CitrusFarm as primary.
- Live hardware may be shown in the showcase. PROVED from the same supplied organizer reply. NCSA compute is a possible route for Illinois accounts, but account/GPU access is UNTESTED and has not been used for this work.
- Event code should be generated/written during the hackathon, per the supplied organizer reply. Import timestamps alone do not establish original authorship; preserve the archive/source provenance and have authors confirm it. No eligibility certification is claimed here.
- DESIGN primary mobile target: iPhone 16 Pro. User-confirmed current test handset: iPhone 17 Pro Max, with a second reported iPhone 17 Pro available. ~~No iPhone 17 Pro Max is available for testing.~~ Struck: superseded by the user's current test-device confirmation. Exact second-device identity remains to be checked on-device. Apple lists LiDAR on iPhone 17 Pro and Pro Max: `https://support.apple.com/en-us/125090`. An older LiDAR-based automatic cart/anchor assignment is unsuitable for two Pro phones; ~~explicit role selection is pending in this checkpoint.~~ Struck: explicit role selection is implemented and locally checked; physical pairing remains pending.
- COMPUTED archive import inventory: 285 regular files, 12,455,215 uncompressed bytes, no protected scaffold entries or unsafe members. The supplied archive and protected scaffold were hashed before import; scaffold files remain byte-identical. Source: local setup inventory and `/private/tmp/bitecount-setup-5m0sop7x/protected-before.json`.

### Current localization evidence

- COMPUTED settled PocketNav suite: 140 tests pass with no skips. Root rerun: `/private/tmp/bitecount-setup-5m0sop7x/root-core-final.log`. Converter: 13 tests pass. Supporting frozen evidence and hashes are in `python/pocketnav/results/integrity_followup_summary.json`.
- COMPUTED strict gate-only diagnostic on exact historical sequence 01 traces/targets: baseline TREAT 0/36, wrong-target rate n/a because none treated, 95 percent interval coverage 0.950497. GPS-outage-60s coverage is 0.899798. DESIGN tolerance remains 5.0 m; DESIGN interval multiplier is 5.15, fitted retrospectively on sequence 01, not independent calibration proof.
- COMPUTED corrected-converter sequence 01 baseline coverage: 0.952613, TREAT 0/36. This is a separate preprocessing diagnostic, not solely a gate improvement.
- COMPUTED frozen independent sequence 03 baseline: TREAT 0/36, wrong-target rate n/a, nominal 95 percent interval coverage 0.733917, baseline odometry-disagreement/quarantine onsets 19. Both sequences use MEASURED RTK/odometry plus the documented SYNTHETIC phone-grade GPS/fault components. No independent IMU stream exists. Source: the sanitized evidence packet and `python/pocketnav/CHALLENGE1-EVAL.md`.
- Practical targeting utility and independent calibration remain unresolved. Conservative refusal is not successful targeting. Slip/drift rows do not establish clean fault-specific detection because similar disagreement onsets occur without the injected fault. No lower tolerance or split change was used to improve a headline result.

### Local software, mobile, and hardware evidence

- COMPUTED module milestones: app core/UI 63 checks, session provenance/duration 23 checks, launcher 14 tests, dispatch core 56 checks, arrival validation 50 checks, dispatch CUT UI 44 checks after quoted-ID injection fix, sidecar cleanup 6 tests, map ingest 34 checks, map XSS/browser regression 25 checks, integration isolation 1 test, and DEMO/SYNTHETIC plumbing replay 29 checks. Source: `/private/tmp/bitecount-setup-5m0sop7x/app-final-review-packet.md`. Subsequent copy/role/audio additions require final reruns before merge.
- COMPUTED independent mobile milestone: unsigned iOS build passes with UWB linked; native SYNTHETIC UWB checks 50 pass; receiver trust 15 tests pass; receiver self-test 8 records pass. Root independently reran receiver trust/self-test. Source: `mobile-final-verification.md` and `mobile-independent-*.json` in the local evidence directory. New explicit roles and optional audio bench are pending followups, not included in that build proof.
- COMPUTED firmware compilation: Mega program 5,694 bytes and globals 513 bytes; ESP32-CAM program 1,012,701 bytes and globals 62,632 bytes. Native SYNTHETIC Serial1 check: 4 cases pass. Both compile targets passed independently. No upload, physical UART link, FTDI availability, or sonar accuracy is proved; those remain UNTESTED.
- DESIGN service ports: app 8000, dispatch 8001, sonar 8002, wingbeat 8003, native receiver 8765, UWB relay 8766. Temporary teammate phone-web HTTPS staging uses DESIGN port 8443. Current staging IP is session-specific, not a permanent deployment address.
- COMPUTED local dependency consistency and import checks pass. Protected legacy `scripts/check_stack.py` stops at missing hydraulic data; it is not Challenge 1 acceptance evidence. Historical wingbeat held-out assets/demo clips and forecaster raw inputs remain absent.

### New local insect-activity training

- COMPUTED verified ESC corpus: 400 clips from 293 original source recordings, pinned upstream commit `33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6`. Official source-disjoint folds are preserved: train 240 clips, validation 80, test 80. The test contains 16 insect clips from 13 positive sources and 58 total original sources. Sources, checksums, licensing, splits, and settings: `python/pest_audio/models/esc50_local/data_manifest.json` and `frozen.json`.
- COMPUTED actual local CPU training runtime: 20.622 s. Fresh CNN seeds 0, 1, 2 use float32; logistic arithmetic is float64. Validation selected CNN seed 1. Existing mosquito model weights/features were preserved.
- COMPUTED forced held-out clip diagnostics: selected CNN accuracy 0.8750, macro F1 0.8046875, insect precision/recall/F1 0.6875; logistic accuracy 0.8375, macro F1 0.7622857. These are binary insect-acoustic-activity versus background diagnostics, not agricultural pest species identification or operational performance. Source: `python/pest_audio/models/esc50_local/results.json`.
- Critical operating result: no validation threshold met the predeclared DESIGN 90 percent precision plus support policy. Frozen threshold is null. All 80 operational test outputs abstain, with 7 also quality-rejected. The policy was not relaxed after seeing held-out results. This is not a deployable pest detector; Illinois crop-pest species accuracy is UNMEASURED.
- COMPUTED USDA external diagnostic: 9 predeclared explicitly microphone-recorded examples, 7 scored, 2 rejected, 1 forced model-positive score; all operational outputs uncertain. Positives-only samples cannot establish specificity or species performance. Source: `python/pest_audio/results/usda_external.json` and the pretraining external manifest.
- COMPUTED checkpoint size: each seed file is 102,936 bytes. SHA256 seed 0 `7e70081b2b7270e98303f9caadf7eb98f35a7962d3ad342cc56f576ddc543d16`; seed 1 `04472920c8009c074203a41f8a7056bc270466fb608fd3cfda56dc1ad074af72`; seed 2 `1e116f2c50e93c3af89e4da07f9c5dce02e4c617e7f7bb75d6ac045d6282c195`. Independent reviewer verified hashes, source grouping, frozen selection, stored metrics, and operational guard parity.

### Acoustic, noise, and simulation boundaries

- COMPUTED/SYNTHETIC local checks: paired acoustic 16, echo calibration 43 after trust fixes, noise probe 9 including installed-model smoke, pest training helpers 26, and future wingbeat validation-only seed selection 3. Source: local audio review logs and `audio-review-final.md`. Physical acoustic ranges, latency, and microphone/speaker behavior remain UNMEASURED.
- COMPUTED legacy mosquito-model control probe on SYNTHETIC non-biological sounds: 51 clips, 45 scored, 6 invalid-input errors; 39 scored controls would receive a named mosquito label under the existing threshold. Pure 480 Hz tone score is approximately 0.8765 and silence approximately 0.6375. This is a control failure, not species accuracy. Benchmark filtering did not solve it and was not enabled in production. Source: `audio-noise-probe.json` and `python/wingbeat/NOISE-PLAN.md`.
- ~~PROVED/SOURCE UIUC geographic reference: venue mapped centroid 40.0889119, -88.2393319 from OSM way 138383881; historical USGS/USDA aerial imagery and OSM geometry are bundled with source attribution in `web/sim/assets/provenance.json`. Building heights and road widths are ASSUMED unless source-tagged. The old 40.11038, -88.235456 map frame is DEMO geometry, not the venue coordinate.~~ Struck: the simulation now centres on the Armory test lawn; the venue coordinate itself is unchanged.
- PROVED/SOURCE UIUC geographic reference (simulation site, updated 2026-11-14): origin 40.1047599, -88.2319514 is the OSM Nominatim centroid of the University of Illinois Armory, way 138183432 (505 East Armory Avenue), beside the lawns where the team plans to test. The course lawn, OSM grass way 1442948307 (the Armory west lawn), is ASSUMED until the team confirms it. Historical USGS/USDA aerial imagery and OSM geometry are bundled with source attribution in `web/sim/assets/provenance.json`. Building heights, the Armory roof shape and road widths are ASSUMED unless source-tagged. The venue centroid 40.0889119, -88.2393319 (OSM way 138383881) is unchanged, and the old 40.11038, -88.235456 map frame is DEMO geometry, not the venue coordinate.
- ~~SYNTHETIC cart course: approximately 103.5 m, DESIGN speed 0.5 m/s, fault window 80 to 140 s, 13 targets, tolerance 5.0 m. It is an illustrative overlay, not a surveyed route, real UIUC citrus planting, or physical validation. Exported filter/gate replays are in `web/sim/assets/replays.json`.~~ Struck: the course moved to the Armory lawn.
- SYNTHETIC cart course (updated 2026-11-14): approximately 103.5 m on the ASSUMED Armory west lawn, rows running north, DESIGN speed 0.5 m/s, fault window 80 to 140 s, 13 targets, tolerance 5.0 m. It is an illustrative overlay, not a surveyed or approved route, a crop planting, or physical validation. Exported filter/gate replays are in `web/sim/assets/replays.json`.
- ~~COMPUTED on SYNTHETIC replay inputs: healthy interval coverage 0.310, GPS-denial coverage 0.279, drift coverage 0.635; drift has 1 wrong TREAT out of 13 TREATs. GPS-denial/combined scenarios TREAT 9 of 13 targets with 0 wrong out of 9 TREATs. These do not establish 95 percent calibration. First-attempt gate previews and retry/final task outcomes are distinct, and recorded motion continues during HOLD retries. Visual/claim fixes remain in progress at this checkpoint.~~ Struck: replays regenerated for the moved, north-running course; values differ from the earlier course.
- COMPUTED on SYNTHETIC replay inputs: regenerated for the Armory lawn course on 2026-11-14, healthy interval coverage 0.308, GPS-denial coverage 0.268, drift coverage 0.635; drift has 1 wrong TREAT out of 13 TREATs. GPS-denial/combined scenarios TREAT 9 of 13 targets with 0 wrong out of 9 TREATs. These do not establish 95 percent calibration. First-attempt gate previews and retry/final task outcomes are distinct, and recorded motion continues during HOLD retries. Visual/claim fixes remain in progress at this checkpoint.

The detailed sections below preserve the original build evidence. Where
their current-status wording conflicts with this checkpoint, this section
and the supplied organizer clarification take precedence.

Every number with a source, an n, and a date. One line per entry
where possible. If a number is not here, do not quote it. If you
measure a new number, add it here in the same PR, with its label,
source file, n, and date. Stale claims are struck through with a
reason, never silently deleted.

Sources cite the build docs the repo was ported from
(`build/FINAL-IDEA.md`, `build/pocketnav/CHALLENGE1-EVAL.md`,
and friends). When a ported repo path differs, update the source
citation to the repo path and keep the build path in brackets
until the port is verified. Path note, Sat Nov 14 (docs QA): no `build/`
directory exists in the repo. The `build/` citations below are kept as
written; the current files are `docs/FINAL-IDEA.md`, `docs/BUILD-PLAN.md`,
`docs/INTEGRATION.md`, `docs/DATASETS.md` (and `datasets/DATASETS.md`),
`python/pocketnav/CHALLENGE1-EVAL.md`, `python/wingbeat/README.md`,
`python/jar/validation.md`, `python/jar/validation_synth.txt`,
`python/forecaster/results/baseline_metrics.md` and
`server/integration-bridge/e2e-report.json`. All dates are Fri Nov 13, 2026
unless noted.

Labels: PROVED means measured on cited public data, a cited
paper, a supplier page, or our own run on ground truth. COMPUTED
means derived from PROVED inputs by code in this repo. DESIGN
means the team's stated operating choice. SYNTHETIC means
generated data, never a measurement. ASSUMED means a stated
assumption with a value and a reason. UNTESTED means specified
but not yet run on hardware. DEMO means demo hotspot data, never
a real measurement.

## Scored core: TREAT / HOLD / STOP gate eval (CitrusFarm stand-in)

Source: build/pocketnav/CHALLENGE1-EVAL.md. Organizer data
replaces this stand-in through the same driver when it arrives.
Nothing here is a result on organizer data or on phone data.

- Wrong-target rate, baseline, tolerance 5.0 m, n = 36 targets: quarantine 0.028 (1/36), naive fusion 0.472 (17/36), odometry alone n/a (0 treated). COMPUTED.
- Wrong-target rate, worst fault (60 s GPS outage or multipath): quarantine 0.056 (2/36), naive 0.472 (17/36). COMPUTED.
- Treat rate: quarantine 1.000 (36/36), naive 1.000 (36/36), odometry alone 0.000 (0/36), in every scenario. COMPUTED.
- 95 percent interval coverage, target 0.95: quarantine 0.102, naive 0.094, odometry alone 0.000. Coverage n = 10868 held-out steps per run. COMPUTED. This is the honest failure: the interval is miscalibrated by 5x.
- Mean 95 percent interval width: quarantine 1.21 m, naive 1.39 m, odometry alone 21.36 m. COMPUTED.
- ATE RMSE, baseline: quarantine 4.17 m, naive 5.28 m, odometry alone 135.11 m. ATE n = 12869 poses. COMPUTED.
- Detection latency, GPS denial: 2.1 s. COMPUTED.
- Detection latency, GPS multipath: 1.0 s. COMPUTED.
- Detection latency, odometry blackout: 0.1 s. COMPUTED.
- Detection latency, wheel slip: not detected. COMPUTED (honest failure).
- Detection latency, IMU drift: not detected. COMPUTED (honest failure).
- Gate TREATed target T11 (t = 530 s) during the 60 s GPS outage with err95 = 4.50 m against the 5.0 m tolerance while the true error was 54.9 m. COMPUTED (honest failure).
- True error during the 60 s GPS outage grows to 70 m; claimed err95 only reaches 6.3 m by the end of the window. COMPUTED.
- Mean true error 3.88 m vs mean interval width 1.21 m; median true-error-to-interval ratio 3.45x; interval needs 5.15x inflation to cover 95 percent of true errors (baseline quarantine trace, n = 10868 steps). COMPUTED.
- Tolerance sensitivity, quarantine wrong-target rate on the same traces: 0.639 (23/36) at 3 m, 0.028 (1/36) at 5 m, 0.000 (0/36) at 8 m. Naive: 0.750 (27/36) at 3 m, 0.472 (17/36) at 5 m, 0.000 (0/36) at 8 m. COMPUTED. The headline metric is very sensitive to the tolerance.
- Gate TREATs 36/36 in every scenario in the main eval: it almost never refuses, because err95 (mean 1.21 m) is almost always below the tolerance. COMPUTED.
- Naive wrong targets are the SAME 17 targets in every scenario: naive is bad everywhere, not bad because of the faults. COMPUTED.
- Baseline quarantine advantage comes from health-aware GPS weighting (0.75 m sigma per fix vs naive 1.0 m), not from quarantine: no quarantine event occurs in baseline (n_skipped_gps = 0, n_coast_steps = 0, all 1286 GPS fixes fused). COMPUTED.
- GPS multipath: quarantine skips every 8 m-biased fix and treats multipath exactly like an outage (ATE 10.737 m in both scenarios, identical to 3 decimals); naive fuses the biased fixes and one target lands 15.1 m off. COMPUTED.
- Odometry blackout: quarantine coasts on GPS alone and beats its own baseline (ATE 4.05 m vs 4.17 m), because 1 Hz GPS is more accurate than drifting odometry. COMPUTED.
- Wheel slip ATE 4.19 m vs baseline 4.17 m; IMU drift ATE 4.18 m: GPS corrects the corruption faster than it accumulates, not the integrity layer detecting the fault. COMPUTED.
- With SYNTHETIC loop closures kept (quarantine only): baseline ATE 3.97 m (vs 4.17 m without), GPS-outage-60s ATE 6.28 m (vs 10.74 m), coverage 0.117 (vs 0.102), wrong-target rates unchanged. COMPUTED.
- Gate eval tolerance 5.0 m (DESIGN), taken from the map3d pin radius (radiusM, default 5.0 m). NOTE: FINAL-IDEA.md section 2 specifies a 2.0 m gate tolerance (DESIGN); the eval runs at 5.0 m. The eval number is the one quoted; the 2.0 m value is superseded for the eval until the gate code changes.
- Filter config: vio_step_sigma_m = 0.103 m (COMPUTED from the calibration segment [0, 200 s): per-step odometry error std 0.082 m on x, 0.103 m on y, n = 1938 moving steps; systematic mean bias 0.020 m on x, 0.004 m on y).
- Sigma-0.15 diagnostic: coverage only rises to 0.178-0.235, wrong-target rate 0.000. DIAGNOSTIC ONLY, never quote as a result: that sizing uses data the eval scores on and violates the split.
- Eval driver: 40 runs in 30.6 s. Tests: 26 Challenge 1 tests, 82 total in the suite, all passing. Source: CHALLENGE1-EVAL.md (the pocketnav README says 83 tests; recheck on port).
- Fault windows start at 500 s so scenarios are directly comparable. Wheel slip: odometry increments scaled by 1.15 (DESIGN). IMU drift: bias ramp 0.0005 m/s per horizontal axis (DESIGN).
- Gate STOP rules were almost never exercised in the main eval (zero STOPs outside odometry mode). STOP paths are unit-tested, not eval-proven. COMPUTED.
- HOLD retries are scored in replay: the recorded robot keeps moving during a HOLD wait, while a real robot would wait at the target. Mission-level delay from HOLD waits is not modeled.

## CitrusFarm eval (s15, noise model tuned to measured odometry error)

Source: build/FINAL-IDEA.md section 3, build/DATASETS.md.
Dataset: CitrusFarm (Teng et al., ISVC 2023, CC BY-SA 4.0),
sequence 01_13B_Jackal only.

- Sequence 01: 1286.7 s, 1534.0 m path, mean speed 1.19 m/s. MEASURED.
- Ground truth: GNSS-RTK derived, 10 Hz, 12,869 rows, centimeter-level per the dataset abstract. PROVED.
- Odometry path 1708.8 m vs GT 1534.0 m (11.4 percent long); endpoint error 212.0 m; per-step increment error mean 0.170 m. COMPUTED from the released files.
- Baseline ATE RMSE: quarantine 3.053 m vs naive 3.711 m (n = 12869 poses per run). COMPUTED.
- Quarantine wins in 17 of 18 config-by-scenario cells across three filter configs and six scenarios. COMPUTED.
- s15 table, ATE RMSE in metres (COMPUTED): baseline 3.053 vs 3.711; gps_denial 4.230 vs 4.714; gps_multipath 4.230 vs 4.203 (naive wins by 0.027 m, effectively a tie); vio_dropout 2.996 vs 3.641; lidar_dropout 3.062 vs 3.711; combined 3.840 vs 4.082.
- With the as-is 0.01 m sigma the baseline ATE is 17.260 m quarantine vs 18.314 m naive, because the filter trusts drifting odometry and nearly ignores GPS. COMPUTED.
- VIO dropout beats baseline for quarantine at s15 (2.996 m vs 3.053 m): during the blackout the filter coasts on 1 Hz phone-grade GPS, more accurate than drifting odometry. COMPUTED.
- What the eval consumes: ground truth MEASURED; odometry increments MEASURED (one fixed 1.34 degree yaw rotation into the GT frame, no drift removal); GPS fixes MEASURED positions plus SYNTHETIC phone-grade noise (sigma 1.0 m horizontal, 2.0 m vertical, seed 7); loop closures SYNTHETIC; LiDAR confidence SYNTHETIC.
- KITTI odometry sequences 00 and 05, MEASURED ground truth with SYNTHETIC sensor streams, 24 ATE runs: quarantine ATE RMSE 2.584 m (n 4541), 5 of 5 hotspots confirmed, arrival errors 0.55 to 3.02 m; naive confirms 3 of 5, ATE RMSE 49.27 m. COMPUTED. Quote KITTI and CitrusFarm separately, never mixed.

## Wingbeat species classifier

Source: build/wingbeat/README.md, build/FINAL-IDEA.md.

- Ensemble (3-seed, mean softmax) test accuracy 73.90 percent, macro F1 72.58 percent, held-out test split, n = 3452 windows from 771 original recordings, grouped split, no recording in more than one split. COMPUTED.
- Single model, mean across 3 seeds: test accuracy 71.90 percent +- 0.68 (per-seed 71.52, 72.86, 71.32); macro F1 69.95 percent +- 0.28. Best single seed 72.86 percent. COMPUTED.
- Chance accuracy for 6 classes is 16.7 percent. COMPUTED.
- Demo clips through the app endpoint (0.50 confidence threshold): 7 of 12 right, 5 uncertain, 0 wrong. COMPUTED. Source: FINAL-IDEA.md.
- Demo clips, raw argmax without the threshold: 10 of 12 correct (83 percent); the 2 misses are low-confidence (0.36 and 0.43), both inside the Anopheles/Culex cluster. COMPUTED. Source: wingbeat README. The endpoint number (7/12) is the one to quote; the raw number explains it.
- Per-class ensemble F1: ae aegypti 0.513 (n 102), an arabiensis 0.740 (n 1313), an funestus ss 0.621 (n 481), an gambiae ss 0.978 (n 157), culex pipiens complex 0.548 (n 612), culex quinquefasciatus 0.955 (n 787). COMPUTED.
- Training cost: 3 seeds, 12 epochs max, early stopping (patience 4), total runtime 2379 s (about 40 minutes) on a shared 4-core CPU VM. COMPUTED.
- 2-class pipeline validation (dev partition only, arabiensis vs quinquefasciatus, 3 epochs): 97.72 percent test accuracy on 438 windows. Pipeline proof only; the 6-class model is the deliverable. COMPUTED.

## Jar impulse counter

Source: build/jar/validation.md, build/jar/validation_synth.txt, build/FINAL-IDEA.md.

- Precision 1.000 in every cell (26 cells x 5 seeds = 130 clips, 130 minutes of synthetic audio, SYNTHETIC ground truth). PROVED on synthetic ground truth.
- False alarms 0.00 per min on all 10 control clips. PROVED on synthetic ground truth.
- Recall varies by rate and SNR: 1.000 at SNR 6 dB and above for uniform mode; worst cell burst 300/min at 0 dB recall 0.468, count error -180.0/min. PROVED on synthetic ground truth. Quote precision with the recall caveat, never alone.
- Activity only: the module never claims species ID from a feeding sound (Mankin 2000, USDA) and never claims the phone hears through soil.
- Runtime: about 3 s per 60 s clip on the build VM (1.5 shared CPUs), counting alone under 1 s per 60 s clip. COMPUTED.

## Forecaster (greenhouse yield, research context, cut from the demo build-out)

Source: build/forecaster/results/baseline_metrics.md. Data: 2nd
Autonomous Greenhouse Challenge, cherry tomato, Wageningen UR
Bleiswijk, Dec 2019 to May 2020. Validation: leave-one-team-out
CV, 6 folds, one greenhouse compartment held out per fold. No
random row splits. Retrospective numbers, NOT a live deployment
result.

- Target: weekly harvest yield kg/m2 per compartment, mean 0.6095, std 0.2628, n = 139 rows, 28 features. PROVED.
- GBM pooled out-of-fold: MAE 0.1637 kg/m2, RMSE 0.2090, R2 0.3675, n = 139. COMPUTED. (Rounded: MAE 0.164.)
- Ridge pooled: MAE 0.1784, RMSE 0.2336, R2 0.2098, n = 139. COMPUTED.
- Baseline mean pooled: MAE 0.2049, RMSE 0.2633, R2 -0.0040, n = 139. COMPUTED.
- Baseline persistence pooled: MAE 0.2664, RMSE 0.3367, R2 -0.6415, n = 139. COMPUTED.
- Hardest held-out compartment is Automatoes (GBM R2 0.04); generalization varies by compartment. COMPUTED.
- Pest features do not enter the yield model: no paired pest-plus-yield data exists, so no pest-to-yield link is trained.
- GBM mean fit time per fold 0.574 s; ridge 0.030 s. COMPUTED.

## Citrus greening economics (the story, citrus only)

Source: USDA Agricultural Research Service, "New Traps Cut Off
Citrus Greening Pests from Hiding Places". Cited in
build/FINAL-IDEA.md.

- Citrus greening (HLB), spread by the Asian citrus psyllid, cost Florida $4.4 billion in lost production from 2012 to 2016 and eliminated about 7,900 jobs. PROVED.
- The disease renders fruit inedible and eventually kills entire orchards, and it has no cure: the fight is detection and targeted treatment.

## Integration and test suites

Source: build/INTEGRATION.md, build/FINAL-IDEA.md, module READMEs.

- Integration end to end: 28 of 28 checks pass on demo data (bridge run, build/integration/e2e-report.json). COMPUTED.
- App Node unit tests (`node test.mjs`): 28 tests. Dispatch unit tests (`python3 test_dispatch.py`): 56 tests. Map ingest tests (`python3 tests/test_ingest.py`): 32 checks on synthetic media. PocketNav receiver self-test: PASS, 7 records.
- ~~PocketNav Python suite: 82 tests, all passing (26 Challenge 1 tests). Source: CHALLENGE1-EVAL.md. The pocketnav README says 83; recheck on port.~~ Struck Sat Nov 14: the settled suite is 140 tests (COMPUTED, "Current localization evidence"; rerun by the docs QA on `3cc58b5`).

## Hardware and design numbers

Source: build/FINAL-IDEA.md, build/BUILD-PLAN.md.

- ~~Fleet: iPhone 16 Pro (the brain, the only LiDAR phone) plus base iPhone 17 (the anchor). No iPhone 17 Pro Max. PROVED, confirmed Fri Nov 13, 10:08pm CT.~~ Struck Sat Nov 14 (docs QA): the iPhone 17 Pro Max is the Brain with a PROVED install and launch (top section and "Current team checkpoint"); the second handset is recorded in different places as an iPhone 17 Pro, a base iPhone 17 and an iPhone 16 Pro (owner statement, top section), so its model is settled only by gate G0 in `docs/DEMO-PLAN.md`. LiDAR is Pro-only (PROVED, Apple tech specs).
- Sonar HC-SR04: range 2 cm to 400 cm, measuring angle 15 degrees, resolution 0.3 cm. PROVED, datasheet.
- Mega sonar: pings at 10 Hz, one JSON line per reading over serial. DESIGN. Wiring: TRIG digital 9, ECHO digital 10. Sonar tape gate (Sat 2pm): mean error under 2 cm, std under 1 cm, valid fraction above 0.95 at 0.5, 1, 2, 3 m, or the sonar is cut to a logged dataset and a slide line. DESIGN.
- ESP32-CAM AP: SSID BiteCountAuto, AP IP 192.168.4.1. DESIGN. Firmware is UNTESTED on hardware (review-only, never compiled, never run).
- Quarantine in 1.0 s; reintegration after 2.0 s healthy. DESIGN.
- UWB test pass bar: median error under 0.3 m at 5 m, 30 samples; direction within 15 degrees at 3 m when reported; camera-covered distance within 0.5 m at 3 m. DESIGN.
- Acoustic test pass bar: median ranging error under 0.5 m at 5 m; homing arrives 2 of 3 trials. DESIGN.
- Map pin error radius 5.0 m (phone GPS). DESIGN.
- Prints: whole set finishes in about 3 h 00 min across three printers. ESTIMATED.
- Demo length 5:00 exactly. DESIGN.

## Struck through (stale claims, kept with reasons, never deleted)

- ~~Wingbeat accuracy 89 to 97 percent.~~ Struck: those figures come from the Wingbeats opto-acoustic dataset (optical sensors, very high signal-to-noise) or from fewer-species subsets, not from 6-class acoustic classification on HumBugDB. Our measured number is 73.9 percent ensemble. Source: wingbeat README.
- ~~Three iPhones in the fleet.~~ Struck: corrected to two phones, iPhone 16 Pro plus base iPhone 17. No iPhone 17 Pro Max. One LiDAR phone only. Source: FINAL-IDEA.md, confirmed Fri Nov 13, 10:08pm CT.
- ~~Rootworm story and $3B rootworm economics.~~ Struck: cut in the redirect. The data is citrus (CitrusFarm), the story is citrus greening (USDA ARS $4.4B). Do not quote rootworm numbers on stage. Source: FINAL-IDEA.md, BUILD-PLAN.md.
- ~~The fusion layer takes nine sources.~~ Struck: the evaluated filter fuses three inputs (odometry increments, GPS fixes, loop closures) and monitors LiDAR health; UWB is a written prototype; acoustic, sonar, barometer, sun, and NFC/QR are specified with Saturday tests. Source: FINAL-IDEA.md red-team cuts.
- ~~A laptop dashboard shows live health and pose.~~ Struck: there is no laptop dashboard. The receiver prints records to a console and logs JSONL; the health UI lives on the brain phone. The demo projects the receiver console and shows the phone screen. Source: FINAL-IDEA.md red-team cuts.
- ~~Gate tolerance 2.0 m in the eval.~~ Struck for the eval only: FINAL-IDEA.md section 2 specifies 2.0 m, but the Challenge 1 eval runs at 5.0 m (the pin radius). Quote 5.0 m with eval numbers. Source: CHALLENGE1-EVAL.md.

## Team decisions synchronized from the latest main

Source: teammate commits c6463a4 and aafc255, retained during consolidation.
This is a team decision record, not new measured performance. The current
verification section above controls measured claims. Conflicts are explicit:

- Sequence 01 is tuning/retrospective diagnostic only; primary results must
  be held out by sequence. The independent sequence 03 result above is held out.
- Tolerance provenance remains unresolved: current runs freeze DESIGN 5.0 m
  from the demo pin radius. The team asks for a cited real-tree-spacing basis.
  No agronomic spacing citation has been established here, and tolerance
  will not be retuned after observing results.
- Decision lights and boot-HOLD/watchdog behavior are new hardware priorities
  in this record. The current Mega sketch emits sonar and Serial1 JSON; it
  does not yet implement that laptop-to-Mega decision-light protocol.
- The old pre-reveal placeholder tree was deliberately removed in latest
  main. It was preserved through the import checkpoint, then this intentional
  teammate cleanup was accepted. It must not be resurrected by a merge.
- Organizer GPU access is still untested, despite the team's prospective
  compute note. Team hardware-access claims are not a verified inventory.
- DESIGN submission targets in the latest team record are Sunday 11:00
  internal, noon iKompete submission, and the listed talk/video/Q&A format.


Shared memory for the whole team (people and every AI tool). If it's not here, it's not decided.
Edit rules: keep it short, date every decision, put the newest decisions at the top of the Decisions log, and never paste secrets.

_Last updated: Sat Nov 14, 2026, 12:50 AM CT_

### The project
- **Track 3, Challenge 1:** localization under sensor degradation.
- **One-liner:** our robot treats only the trees that need it, and when a sensor dies it knows whether it can still find them.
- **What we build:** a localization filter (GPS, wheel odometry, IMU) that detects a bad sensor, quarantines it, and reports a 95% position error bound.
- **The decision:** TREAT, HOLD, or STOP and fall back, at each target.
- **The number:** the 95% position error bound in metres, compared against a fixed treatment tolerance τ.
- **Headline metric:** wrong-target rate = TREAT decisions where the true error > τ, divided by all TREAT decisions, on held-out CitrusFarm sequences with faults injected.
- **Also reported:** treat rate, detection latency (from fault onset to quarantine), and calibration coverage.

### Team
| Person | Role |
| --- | --- |
| Aneesh Jonnala | Technical Lead. Software, with Aritro: filter, gate, evaluation, fault harness, baselines |
| Aritro Bhattacharjee | Domain Lead. Software, with Aneesh: filter, gate, evaluation |
| Aarush Laddha | Embedded and hardware: Mega, sensors, camera board, serial bridge |
| Ansh Codavalli | Embedded and hardware: Mega, sensors, camera board, serial bridge |

### Data
- **Primary (required):** [CitrusFarm](https://registry.opendata.aws/citrus-farm/), see its [download and format page](https://ucr-robotics.github.io/Citrus-Farm-Dataset/download.html). The reference is the GPS-RTK trajectory.
- **Split by sequence, never randomly.** Sequence 01 is for tuning only. Report results only on held-out sequences.
- **Faults injected:** GPS out for 10, 30, and 60 seconds; wheel slip; IMU drift.
- **Baselines:** wheel odometry alone, and naive fusion that trusts every sensor.
- **Tolerance τ:** fixed from real citrus tree spacing, with a cited source, before any run. Never adjusted afterwards.
- Datasets live in `data/`, which is gitignored. Never commit data. Get them with `scripts/download_citrusfarm_nav.sh` (see README).

### Hardware (live proof, supplementary and not scored)
1. Decision lights on the Mega: the laptop sends TREAT, HOLD, or STOP over USB serial.
2. Fail-safe: the Mega boots in HOLD and returns to HOLD if the laptop goes quiet.
3. Sonar as a live sensor, sent as one JSON line per reading.
4. ESP32-CAM last; cut it at 2 PM Saturday if it isn't working.
- We have access to everything in the Innovation LLC garage.

### Rules (from organizers and the rules PDF)
- CitrusFarm must be the primary dataset.
- ~~All code must be written during the hackathon (after Fri 9 PM). Anything older gets rewritten, dropped, or cleared with an organizer.~~ Struck Sat Nov 14 18:30 by the owner decision above: this was a team rule stricter than the official wording below, and the OpenCane-derived code is kept and disclosed instead.
- Official development rule, taken from a summary of the Rules PDF on the team's Notion page "Rules: Track 3 Challenge 1 (official)", not checked against the PDF itself until a person confirms it: "Build the prototype during the event. Open-source libraries, APIs, pretrained models, frameworks, and permitted public datasets are allowed. No fully completed pre-built project. Teams must be able to explain what was built during the hackathon, how it works, and what a production version would need. Any reuse of pre-event code (e.g. OpenCane) should be disclosed."
- Pretrained models, open-source libraries, APIs, and complementary public datasets are allowed.
- Live hardware is allowed at the showcase.
- Never call it a certified safety system.
- NCSA compute is available with an Illinois account (ask Amalendu). We shouldn't need it.

### Judging (100 pts)
Ag Impact 25 · Technical Implementation 25 · Innovation 20 · Feasibility 15 · Usability 10 · Presentation 5

### Deadlines
- Building hours: Sat 8 AM to 10 PM, Sun 8 AM to 5 PM.
- **Sun 11:00 AM:** our internal submit target.
- **Sun 12:00 PM:** iKompete deadline. Needs the title, both leads, problem statement, approach, and a 2-minute video (YouTube or MediaSpace, unlisted).
- **Sun 1:00 PM:** showcase, with a 5-minute talk, the 2-minute video, and 3 minutes of Q&A.
- **Sun 4:00 PM:** awards.

### Saturday milestones
| By | Milestone |
| --- | --- |
| 9:30 AM | Decision lights and fail-safe working from a fake gate script |
| 11:00 AM | Held-out sequences converted; gate checked against a hand-worked answer key |
| 1:00 PM | Results table filled: five faults, gate against both baselines |
| 2:00 PM | Cut decisions on sonar and ESP32-CAM |
| Afternoon | Cart clip filmed; calibration report done |
| Evening | 2-minute video recorded and uploaded unlisted |
| 10:00 PM | Feature freeze |

### Interfaces (fill in once agreed)
- Laptop to Mega serial format: _TBD_ (PROPOSED draft in `docs/INTERFACES.md`, not agreed)
- Gate output format: _TBD_ (PROPOSED draft in `docs/INTERFACES.md`, not agreed)

### Results (held-out sequences only)
| Fault | Wrong-target rate | Treat rate | Detection latency | Coverage |
| --- | --- | --- | --- | --- |
| _empty until the eval runs_ | | | | |

### Decisions log (newest first)
- 2026-11-14: Roles changed. Aneesh moved from hardware to software with Aritro. Aarush and Ansh own embedded and hardware.
- 2026-11-13: Cleared the pre-challenge scaffolding (directions A-E stubs, `check_stack.py`, `PLAN.md`) because it was written before Fri 9 PM and is not needed for Challenge 1. CitrusFarm download script added at `scripts/download_citrusfarm_nav.sh`.
- 2026-11-13: TRUTH.md is the team's shared memory.
- 2026-11-13: Picked Track 3, Challenge 1, with CitrusFarm as the primary data.

### Open risks
- Results so far come from sequence 01 only.
- Any figures computed before this weekend must be recomputed before they go on a slide.
- Aneesh and Aritro are both on software; decide which writes the gate and which checks it.

## Final local role and context followup

- COMPUTED/SYNTHETIC explicit cart/anchor role checks: 56 pass, with complementary IDs independent of LiDAR. Two independent unsigned iOS builds pass with stable source hashes. The role picker is disabled during recording and the controller rejects active changes. Source: local mobile-role-evidence.md and mobile-final-review-native/build logs. ~~Explicit role selection is pending.~~ Struck: current source implements and verifies it locally; signed/device ranging remains UNTESTED.
- The corrected ESP32 composite wiring diagram now connects only the resistor midpoint through its lower resistor to common ground. Independent hardware review confirms the former TX1-side ground short was removed. Firmware compile evidence is unchanged; physical wiring is still UNTESTED.
- Local Claude and AGY weekly quotas were exhausted. The user-authorized root/Muse fallback closed final scoped source/context fixes. No global model configuration or secrets were changed.
- COMPUTED simulation pure checks: 32 pass, including upward face winding, bounded course geometry, true TREAT denominators, nominal coverage visibility, and retry initialization. OpenPencil simulation artifact reports 0 lint errors after contrast/mockup-label correction; style warnings are not claimed resolved. Final independent review and browser verification are recorded separately.

- COMPUTED final local main gate: all 22 requested commands pass with exit status zero. Source: `docs/verification/final-local-matrix.json`. Final app core/session counts are 67 and 39 respectively; other counts are in that matrix. Protected evaluation, map, photos, real dispatch state, and tracked E2E output stayed byte-identical during checks. This supersedes earlier module milestone counts, not physical or remote-CI evidence.

- COMPUTED final isolated browser QA passes all five SYNTHETIC simulation scenarios, play/pause/restart, camera and layer controls, explicit miscalibration/readout labels, both fail-first asset Retry paths, and WebGL fallback. The DESIGN browser viewport test at 402 by 874 CSS pixels had no horizontal overflow or page errors. Physical Safari/iPhone proof remains separate. Runnable check: `tools/qa/simulation-browser.js`. A browser-discovered nonexistent camera reset call was fixed to the existing setCam API and independently re-reviewed.

## Observed main consolidation

- PR https://github.com/aneesh223/AgHacks/pull/1 is MERGED, observed at 2026-11-14T06:34:40Z. Merge commit: `002447973cd22637da069ae0b580845d090404b9`. Latest teammate main changes were fetched and merged before the reviewed push.
- Temporary remote software/bitecount and hardware/phone-arduino branches were removed only after verifying their commits were included. Remote branch inventory was verified to contain only main. The local checkout is also main, with the temporary local branches retired.
- GitHub Actions is now actually running on main. Source run: https://github.com/aneesh223/AgHacks/actions/runs/43567024304 . Observed result: completed SUCCESS on the merged code commit, with repo, suites, and cpu-ml jobs all successful. A duplicate manual run was cancelled after the automatic run was observed. This is remote CI evidence for the code merge, separate from physical tests.
- Hardware/phone code is bench-ready with compile and local review evidence. Physical signing/install, board upload, decision LED/watchdog implementation, UART wiring, sonar tape checks, and real ranging remain explicit checklist work. ~~Optional native Audio bench remains wireframe-only and paused, not shipped functionality.~~ Struck: the current update implements it with native/build/review checks; physical capture remains UNTESTED.
