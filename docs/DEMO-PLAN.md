# OpenRover demo video plan: campus lawn shoot

Status: PROPOSED until the team accepts it. Written Sat Nov 14, 2026, about
10:00 Central, revised the same morning after a capability audit and a
speaker bench. For Aritro, Aneesh, Aarush and Ansh.

Every number in this file is DESIGN unless it carries another label. Labels
follow TRUTH.md: PROVED, COMPUTED, DESIGN, SYNTHETIC, ASSUMED, UNTESTED, DEMO.
Deadlines (DESIGN, AGENTS.md): feature freeze Sat 22:00; internal submit Sun
11:00; iKompete Sun 12:00 with a 2-minute unlisted video; showcase Sun 13:00
(5-minute talk, 2-minute video, 3-minute QA). The owner wants about 2:30, so
this plan cuts 2:30 with marked trims down to 2:00 (Q1).

## 1. The demo in three sentences

A cart with an iPhone (OpenRover, role Brain) and a laptop moves up and down
coned rows on a campus lawn, driven from our laptop if the motor gate passes
today and pushed by hand if not, while the phone tracks its position and sees
the row markers with LiDAR. A teammate plays a recorded public cricket call
from a speaker; the laptop microphone hears energy in the insect band, the
cart stops, and we bring it to the sound. There the phone records 10 s, names
the sound with a calibrated confidence or says "No call", its assistant card
adds the "not field validated" caveat and a next check. With build B1 the
result itself is stored on the laptop next to the run log; without B1 only the
recording and its metadata reach the laptop, and we say exactly that.

The one sentence a judge should remember: "It heard something, stopped, told
us what it thinks it is and how sure it is, and kept the record, and it said
so every time it was not sure."

## 2. Read this first: what the system cannot do today

- Motor base: the owner reports one is in hand (ASSUMED until recorded in
  TRUTH.md). The repo records the rover as CUT
  (`docs/THREE-PHONE-ARCHITECTURE.md` lines 564 to 566 and 617 to 622;
  `firmware/arduino/README.md` line 24). No code drives motors by itself
  (`python/controller/run.py` line 29). An opt in, PROPOSED teleop path
  (`--teleop`, a teammate at the laptop keyboard) is on `main`, SYNTHETIC
  evidence only, waiting on a sketch and the hardware gate. Section 4 is the gate.
- Even with motors, the automatic path drives only in APPROACH, which needs a
  bearing; in SEARCH its drive word is "stop" (`state_machine.py` line 294).
  Teleop drives only in healthy SEARCH, from keys.
  Nothing produces a bearing (`python/controller/README.md` line 108).
- The live controller cannot leave HOLD against today's Mega sketch. It needs
  a Mega decision reply that agrees with its last command (`state_machine.py`
  lines 207 to 215), and the sketch never sends one (`docs/INTERFACES.md`
  line 113). A fake of the current sketch stayed in HOLD for 600 of 600 ticks;
  with only the contract's boot reply printed once in `setup()` (about 3
  lines, ASSUMED) it reached SEARCH at 2.05 s and TRIGGERED at 6.10 s (both
  SYNTHETIC, capability audit). Plan A needs firmware change F1 (section 4)
  reviewed and seen working on the real Mega; until then the laptop trigger
  line comes from `try_mic.py` (Plan B).
- Once TRIGGERED, the controller stays there (no bearing), so a speaker test
  uses up the trigger: restart it with a fresh run before every take. Stop
  capture on the phone makes the controller HOLD (stale pose).
- The phone's own drift rule changes the Run word with distance. Sigma is
  0.10 m plus 0.02 per metre travelled since the last anchor; SLOW from
  0.15 m, STOP from 0.50 m (DESIGN, `HealthMonitor.swift` lines 78 to 105). So
  with healthy VIO (base 0.10 m) SLOW after 2.5 m and STOP after 20 m
  (COMPUTED); degraded VIO (base 0.30 m) STOP after 10 m (COMPUTED); quarantined
  VIO reads STOP even after a reset. The drift resets on a GPS fix of 2.0 m
  accuracy or better or a printed checkpoint marker resets it
  (`DemoController.swift` lines 282 and 320 to 322). A phone "stop" also holds
  the controller (`state_machine.py` lines 140 to 141). That STOP is never the
  sound stop.
- The Listen class name stays on the phone today: `diagnostic.json` holds the
  older binary score (`AudioBench.swift` line 304) and there is no Listen
  record (`Models.swift` lines 71 to 80). B1 (section 3) changes this during a running capture: merged on `main` on
  Sat Nov 14, simulator evidence only, UNTESTED on the phone.
- UWB ranges phone to phone, never to a sound, and on LiDAR phones the metres
  are not on screen, only a "UWB ranging" pill (`SensePage.swift` lines 38 to
  39 and 374 to 378). It stays out of the main cut.
- A signed build of `main` at `258f9f0` is installed on the iPhone 17 Pro Max (PROVED once, Sat 11:44) and has never been launched, so the gates need no cable unless a reinstall is needed. `main` has since gained two capture fixes (pull request 24: screen awake while recording, stop only on a real route change); a phone gets them only with a fresh install. The second phone (reported as an iPhone 16 Pro) has a never launched signed build of `a541cfe`, bundle ID `com.pocketnav.demo.aneesh` (PROVED once, Sat 16:37), without those fixes and without the assistant model.
  Microphone capture, a real classifier result, the assistant on the phone,
  camera scan of the laptop code and LiDAR lanes are UNTESTED (TRUTH.md, same section).
- No pesticide advice. The assistant was red-teamed so it never confirms an
  infestation or turns STOP into GO (TRUTH.md, "OpenRover port assembled on main"); the model may only
  pick one of 15 reviewed recording checks (`python/slm/next_check_sentences.txt`).
- AGENTS.md: "No model/feature expansion while the current install and
  verification gates remain open." Every build here needs the owner's go,
  recorded in TRUTH.md.

## 3. Capability table

| Beat | What exists today | How to trigger | Evidence | Gap | Honest way to film it now |
|---|---|---|---|---|---|
| Move up and down rows | Run tab (uncertainty, go/slow/stop), Sense tab (LiDAR lanes), pose and health to `apps/ios/receiver.py` | Pair, choose Brain, Start capture; push or drive | COMPUTED in simulator; one older-build capture PROVED (TRUTH.md, "OpenRover port assembled on main") | No automatic motor code (teleop is PROPOSED, UNTESTED on a base); drift STOP after 20 m (COMPUTED) | Pushed: "Pushed by hand." Driven only after G7: "Driven by a teammate from the laptop." |
| Hear a noise | (a) Laptop mic energy trigger, 1.5 to 6 kHz, in `try_mic.py` and `run.py`. (b) Listen "Record ambient", `pest-sound-m3` | (a) A printed trigger line. (b) Tap Record ambient (10 s) | (a) Indoor bench, USB microphone: fired on 3 kHz tones and on the cricket clip, and also 2 times on the room with nothing played (COMPUTED, one take each). Indoor G5 on a MacBook Air microphone: the clip fired at 1, 2 and 2.9 m and silence fired in 3 of 3 runs (COMPUTED). Outdoors UNTESTED. (b) Over-the-air bench on a Mac, Python reference of the app pipeline: cricket 0.992, 2 of 2 windows (COMPUTED); phone mic UNTESTED | Trigger is energy only and fires on room sound. Listen is a manual tap | Quiet set. Caption the trigger "energy in the insect band". Shorten the 10 s capture and say so |
| Stop | State machine SEARCH to TRIGGERED, drive word stop, Mega token HOLD | Automatic on trigger | `run.py --simulate --seconds 20`: HOLD, SEARCH, TRIGGERED, APPROACH, ARRIVED (SYNTHETIC); `contract_check.py` 65 of 65 on FakeMega (COMPUTED). Live UNTESTED | Live controller stuck in HOLD until F1; nothing physical obeys it until G7 | Plan B: `try_mic.py` line, a person stops the cart. Plan A (after F1): `state=TRIGGERED` line. Driven: the base stops on HALT, only after G7 |
| Go to the noise | Nothing | None | Not implemented | No bearing, no steering | A person pushes or teleoperates to the speaker: "No direction finding yet." |
| Identify the culprit | Listen card: up to 3 classes with calibrated probability and an "Experimental" pill, or "No call". Assistant card: app-written result, the caveat "Sound classifier trained on public recordings, not field validated.", guidance, one reviewed next check | Record ambient at the speaker; Stop capture (assistant is blocked while recording, `ListenResultBody.swift` line 19); Explain with assistant | Classifier COMPUTED on public recordings; assistant COMPUTED on a Mac over SYNTHETIC inputs; phone UNMEASURED (TRUTH.md, "OpenRover port assembled on main") | No "how to get rid of it" by rule (Q4) | Film the cards as they are: "Not a pest diagnosis." |
| Result stored on the laptop | Receiver `<run_id>.jsonl`; controller `controller-*.jsonl`; Listen "Share audio" (`capture.wav`, `capture.json`, `diagnostic.json`) | With B1: automatic `listen_result` event. Without: AirDrop from Share audio | Receiver run file COMPUTED in simulator (TRUTH.md, "OpenRover port assembled on main"); Share and B1 UNTESTED on a phone | B1 merged on `main`, simulator evidence only; on the phone it waits for G1 and G3 | B1: console line and run file. Fallback: AirDrop to the laptop. "Stored on the laptop", never "alert" |

### B1: the Listen result as an `event` record

The owner asked for it on Sat Nov 14 (the "ping" is the identification reaching
the laptop; recorded in TRUTH.md as an owner statement). Because AGENTS.md bars
feature expansion while install gates are open, B1 (owner Aritro) was built in
the simulator only and merged on Sat Nov 14 on the owner's instruction (pull
requests 8 and 13); it reaches the phone with the G1 install of `main`. If G1
fails, B1 is not on the phone and
shot 10 uses AirDrop. The event is dropped when no run is recording, so Run
capture must be on when Listen finishes. Done on the software side (COMPUTED,
simulator, one Mac): written test first; a UI test drives `--classify-file` on a
committed fixture with the real receiver and finds an `event` named
`listen_result` in the run file; the UI suite (47 of 47), `(cd apps/ios/Logic && swift test)`
and the receiver trust tests pass; the Codex CLI reviewed it and its two
findings are fixed; it is on main with CI green. Still to do: the updated
build is installed as a second install after G1 and passes G3.

## 4. Motor base gate (top gap)

The rover is CUT with a written way back: the phone must drive the motors
over BLE "with a stop command that works 5 times in a row by Saturday noon, or
the rover stays cut" (`docs/THREE-PHONE-ARCHITECTURE.md` lines 617 to 622).
There is no BLE module or phone motor code, and noon is too close. So:

1. Team decision, written into TRUTH.md by Aneesh: reinstate the rover track
   with the rule amended to "our software stops the base over USB serial from
   the laptop, 5 times in a row", deadline G7 at 13:30 (owner confirms, Q2).
2. If G7 fails, the cart is pushed (or driven by its own remote) and captioned
   so. Both tracks are in the shot list; the shoot never waits on G7.

F1, prerequisite for Plan A and G7 (owner Aarush): print the contract's boot
reply `{"type":"decision","t_ms":<millis>,"state":"HOLD","cause":"boot"}`
once in `setup()` of `mega_sonar.ino` (`docs/INTERFACES.md` section 1). If
opening the port does not reset the board, press reset after the controller
starts. Exit check: independent review of the sketch change, then on the real
Mega the live controller prints SEARCH within 5 s with the Brain recording,
then TRIGGERED when the clip plays (gate G6). A draft of this change is in
pull request 15 (native check written first, compiles for the Mega, UNTESTED
on a board) for the hardware owners to review, flash and accept.

Proposed drive contract (PROPOSED, extends `docs/INTERFACES.md` section 1). A
laptop side is on `main` as an opt in, PROPOSED path (`--teleop`; pull requests
7, 12, 14 and 16, with an independent safety review whose findings are all
closed on SYNTHETIC evidence): UNTESTED on hardware, and the drive tokens are
not yet agreed with the hardware owners.

| Item | Rule |
|---|---|
| New host tokens | `FWD`, `LEFT`, `RIGHT`, `HALT`, one per line, 16 byte cap; `STOP` keeps its gate meaning |
| Boot | Motors off before the first token; boot decision reply as in F1 |
| Deadman | No valid drive token for 500 ms means HALT; the laptop repeats a held key every 100 ms |
| Bad line | HALT at once |
| Speed | One fixed low speed set in the sketch (walking pace or less, ASSUMED) |
| Laptop side | Keys send FWD, LEFT, RIGHT only while SEARCH holds (needs F1). TRIGGERED or any HOLD reason, including the phone's drift STOP, sends HALT and ignores keys until a resume key |
| Physical stop | A power switch on the base within reach of a walker, every run |

Owners: Aarush (sketch, motor driver wiring), Ansh (base power, kill switch,
blocks for wheels-up tests), Aneesh (laptop side, vectors, tests first).

Exit check, in order:

```bash
(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)
.venv/bin/python python/controller/contract_check.py
.venv/bin/python python/controller/contract_check.py --group drive --port /dev/cu.usbmodem1101
```

The SYNTHETIC lines must pass with the new drive vectors; the `--group drive`
line must pass on the real Mega. It commands motion: wheels on blocks and a
person at the base power switch. On a real port the default is the decision
checks only; `--group drive` and `--group all` both command motion. Then, observed and
filmed: wheels on blocks, HALT stops them 5 of 5; USB pulled, the deadman stops
them 5 of 5; on grass, the clip fires the trigger and the base stops 5 of 5.
Any miss fails G7.

## 5. Shot list: 2:30 cut, trims to 2:00

Sources: BR = Brain screen recording (Control Center, microphone off). LP =
laptop screen recording. A = tripod wide camera, B = handheld close camera
(teammates' own phones). Voiceover recorded after the shoot; nobody talks on
set, because speech can fire the trigger.

Order: Listen happens at the speaker (the bench needed the speaker close), with
Run capture still on so B1 can log it; then Stop capture for the assistant,
which turns the laptop's TRIGGERED into HOLD; shot 9 says so. Before every
take: start a fresh Run capture, restart the controller (or `try_mic.py`)
with the new run id; Plan A: see SEARCH; Plan B: `try_mic.py` warmed up and silent (no trigger) for 20 s; then roll. After shot 4, wait for tracking to recover (and SEARCH in Plan A) before playback.

| # | Time | On screen | Caption | Voiceover | Source | Label | Trim |
|---|---|---|---|---|---|---|---|
| 1 | 0:00 to 0:08 | Wide of lawn, cones, cart | "BiteCount Auto: OpenRover. UIUC campus lawn. Filmed <the date of the take>." | "This is OpenRover: an iPhone on a cart, listening between rows." | A | "Prototype." Pushed: "Cart pushed by hand." | keep |
| 2 | 0:08 to 0:16 | Laptop QR, phone scans, "Laptop connected" | "The phone pairs with the laptop by scanning a code." | "It pairs with the laptop, which keeps the record of every run." | BR, LP | "Set up before the run" | T1: cut (minus 8 s) |
| 3 | 0:16 to 0:46 | Aisle 1, turn past a marker, aisle 2; Sense lanes on cones; Run uncertainty | "Apple ARKit and GPS track the phone. LiDAR sees the cones." | "It moves up and down the rows, tracks where it is, says how unsure it is, and sees the row markers." | A, BR | "Pushed by hand." (the driven label only if G7 passed). Drop "and GPS" from the caption unless the GPS tile shows a fix in the take. "Uncertainty is the phone's estimate, not a measured error." If SLOW shows: "SLOW: its position estimate is growing." The LiDAR caption only if G4 saw the real cones | T2: 20 s (minus 10 s) |
| 4 | 0:46 to 0:56 | Hand covers the camera; Run guidance changes | "We cover the camera on purpose." | "When we blind a sensor, the phone stops trusting it." | B, BR | "Deliberate fault." Gated by G4; else its time goes to shot 3 | keep |
| 5 | 0:56 to 1:04 | Teammate presses play at the speaker | Cricket: "A recorded cricket call, public CC0 recording, from a speaker." Cicada: "A recorded cicada call, public CC BY recording (credit at the end), from a speaker." | "A teammate plays a recorded [cricket or cicada] call at the end of the row." | B | "RECORDED CLIP" | keep |
| 6 | 1:04 to 1:16 | Laptop trigger line; the cart stops | Pushed: "The laptop's bench tool hears energy in the insect band. A person stops the cart." Driven, only if G7 passed: "The laptop hears energy in the insect band and sends HALT. The base stops." | Pushed: "The laptop hears energy in the insect band, and we stop the cart." Driven, only if G7 passed: "It hears something in the insect band and stops." | LP, A | "Energy in the band, not a species call. It also fired in 3 of 3 quiet indoor runs (COMPUTED). UNTESTED prototype." | keep |
| 7 | 1:16 to 1:30 | Cart goes to the speaker | "No direction finding yet. A person brings the cart to the sound." | "It cannot find the direction yet, so we bring it there." | A | "Pushed by hand" or "Teleoperated by a teammate" | T3: 10 s (minus 4 s) |
| 8 | 1:30 to 1:50 | Listen, Record ambient next to the speaker, result card | "The phone records 10 s and classifies it on the device." | Read what the card shows. A class: "The phone says [class], and how sure it is." "No call, Not confident enough.": "It is not sure, so it names nothing. That is the designed answer." Any other reason ("Too quiet", "Capture not clean", "Model did not load", "Classifier could not run"): not a confidence answer; log it and retake | BR | "Edited: 10 s capture shortened." "Tested on public recordings only. Field performance UNMEASURED. The clip is in the model's held-out test set: a demo, not a measurement." Indoor take: add "Indoor take." | T4: 16 s (minus 4 s) |
| 9 | 1:50 to 2:10 | Stop capture (laptop line turns HOLD, stale pose); Explain with assistant; card | "We stop the capture to open the assistant, so the laptop holds. The card: what it heard, how sure, what to check next." | "We stop the capture, so the laptop holds. The card says what it heard, that the model is not field validated, and what to check next. It gives no treatment advice." | BR, LP | "Not a pest diagnosis. Not a treatment decision." | T5: 16 s (minus 4 s) |
| 10 | 2:10 to 2:22 | With B1: receiver console prints the `listen_result` event; the run file holds it. Fallback: Share audio, AirDrop to the laptop, Finder shows the files beside the run folder | B1: "The phone's result is stored on the laptop, in the run log." Fallback: "The recording and its metadata are stored on the laptop, beside the run log." | B1: "The result is stored on the laptop with the log of the whole run." Fallback: "The recording is stored on the laptop beside the log. The result itself stays on the phone." | LP, BR | none beyond the caption | keep |
| 11 | 2:22 to 2:30 | End card, team, repo link, clip credit, reuse note | "Prototype. Public-data classifier. Not a pest diagnosis or a treatment decision. Reuses our pre-event OpenCane code (see description)." | "Hear it, stop, check it, log it. Thank you." | edit | the caption is the label | keep |

Trims T1 to T5 remove 30 s and give the 2:00 cut. Never trim a label. Never
film the drift STOP as the sound stop; if it happens it can be shown only as
"it stops trusting its position after 20 m without a fix".

## 6. Site plan

The owner says a large lawn on the way from ISR to the Armory, "not exactly
the Armory": likely the Main Quad or the South Quad (ASSUMED, Q3). The
simulation is centred on the Armory west lawn, OSM way 1442948307 (ASSUMED,
TRUTH.md, "Current team checkpoint"). So captions say "UIUC campus lawn" until the owner names
it, and the footage is never captioned or cut together as the simulated site
unless the owner confirms they are the same. The sim course (4 rows of 20 m,
5 m apart) also differs. Permission is unconfirmed; Ansh asks before setup.

Layout (DESIGN, measured with the tape on the day):

```
        north
 L1 M1 L2   L3         cone lines 12 m long, cones every 3 m (5 per line)
 o    o    o           aisles 2.5 m wide
 o    o    o           cart runs north in aisle 1, turns past marker M1,
 o    o    o           runs south in aisle 2
 o    o    o
 o    o    o
          M2 S         sound station S 3 m past the south end of L3, 2 m east;
 A                     marker M2 at S. Camera A: tripod 4 m south of L1, 1.5 m high
```

Drift: aisle 1, turn and aisle 2 are about 28 m; from M1 at the turn to S is
about 18 m (COMPUTED from the layout), under the 20 m STOP limit with little
margin. Print checkpoint markers per `apps/ios/MARKERS.md`, tape M1 at the
north turn and M2 at S facing the camera's path. Detection on this build is
UNTESTED (G4). A good GPS fix also resets the drift; watch the GPS tile.

- Row markers must stand clear of the lane floor cutoff: samples under 25 cm
  above the ground are dropped as ground (DESIGN, `LaneMath.swift` line 159).
  Use cones or staked flags 50 cm or taller, and enter the measured camera
  height on Sense (the app starts at an ASSUMED 95 cm, `DepthLanes.swift`
  line 49). G4 checks the real markers at the mounted height.
- Cones or flags on grass; tape only on pavement.
- Speaker at S about 0.5 m up; the second phone on a tripod at S.
- At least 5 m from paths and roads; avoid tree canopy (worse GPS).

## 7. The sound source

- Clips (in the repo, recorded public playback): `docs/demo/clips/cricket.wav`
  (first choice) and `docs/demo/clips/cicada.wav` (backup), cut from the
  held-out recordings behind the committed check fixtures; licences and credit
  lines in `docs/demo/clips/NOTICE.md`. Loop one with
  `python3 tools/demo/loop_clip.py docs/demo/clips/cricket.wav 60 /private/tmp/cricket_60s.wav`.
- Bench (COMPUTED, one indoor take each, Mac, USB speaker and microphone,
  Python reference of the app pipeline, not the phone): cricket 0.992 and
  cicada 0.980, 2 of 2 windows each; grasshopper, crow, starling No call.
  Model card precision when answering: 0.979 cricket on 377 answered windows, 0.976 cicada on 678 (COMPUTED, window level).
- Stress suite (`python/pest_audio/multiclass/ROBUSTNESS.md`, pre-registered; COMPUTED on a SYNTHETIC small speaker channel with unseen noise, test split windows, app rule; not a phone or field result): cricket is named correctly on 0.889, 0.859 and 0.857 of windows at 20, 10 and 5 dB SNR (95 percent intervals about 0.82 to 0.92), cicada on only 0.565, 0.508 and 0.436; misses are mostly "No call". Use cricket. Play cicada only if cricket cannot be used, and expect "No call" on about half the windows. Nothing has been measured through a real speaker outdoors.
- Both clips are staged on the speaker phone before travel, each with its own
  shot 5 caption and credit. Cricket: "Cricket recording: iNaturalist
  observation 310379520, CC0 1.0." Cicada (credit required, on the end card
  and in the description): "Cicada recording: (c) Mary, some rights reserved
  (CC BY), iNaturalist observation 388337544, licensed under CC BY 4.0;
  excerpted and resampled." Pick one per take and log which.
- These are held-out test recordings, so a right answer on playback is a demo,
  not a new measurement. Always introduced as "a recorded clip played from a
  speaker".
- The clips are shorter than the playback needed (cricket about 7.3 s, cicada 9.0 s, COMPUTED from the files): loop playback continuously from shot 5 through the approach and the 10 s recording, starting before Record ambient. Keep the
  speaker close to the phone for Listen (well under 1 m, ASSUMED from the bench).
- Bluetooth speaker driven by a teammate's own phone, never paired to the
  Brain: Listen refuses external audio (`AudioBench.swift` line 93).
- The trigger fired 2 times on the bench room with nothing played, and in 3 of 3 quiet indoor G5 runs (COMPUTED). Start the clip only after 20 s of quiet with no event, and use a take only if its first event is at the clip start.
  A trigger alone does not prove the clip was heard: keep the set quiet, and
  the laptop line is only "energy in the band".

"No call" on camera: the model names a class only above its frozen threshold
0.69 and answers on 0.766 of clean public windows (both COMPUTED); refusing to
guess is the designed safe answer, so that take is kept and captioned, and a
wrong class is kept and captioned as said. "No call" also covers a missing
model, a load failure, an unclean capture and an inference failure
(`ListenModel.swift` lines 32 to 46): narrate the reason shown, and say "not
confident" only for "Not confident enough.". Then move the speaker closer and
record again; do not switch clips mid-shoot.

Take log (Ansh): per take, time, phone to speaker distance, whether the
trigger fired before the clip started, and what Listen said. The description
states "Listen named cricket in N of M takes".

## 8. Equipment and setup

| Item | Role and notes | Charge or bring |
|---|---|---|
| iPhone 17 Pro Max | Brain on the cart, portrait. Signed OpenRover install on record (the second phone also has one, see section 2). The printed mount fits the 16 Pro size (`phone_mount.scad` line 15): use a clamp | 100 percent, power bank |
| Second iPhone | Reported as a 16 Pro by the owner; TRUTH.md "Current team checkpoint" says the second handset's identity is unverified. G0: read Settings, General, About and record it. B-camera at S; backup AirDrop target; Anchor only after the UWB check | 100 percent |
| MacBook on the cart, USB microphone with wind cover | Receiver, controller or `try_mic.py`, Mega USB, run logs; the bench trigger used a USB mic | 100 percent, charger |
| Mega 2560 plus HC-SR04 | Needed by the live controller; F1 first | long USB-B cable |
| Motor base (if G7) | Kill switch in reach, blocks for wheels-up tests | its battery |
| Speaker plus a teammate's phone | Plays the clip | charged |
| Hotspot phone (a teammate's own) | Network for the iPhone and the laptop | charged, power bank |
| Two filming phones, two tripods, clamp, 15 cones, 2 printed markers, tape measure | Cameras and course | free storage |

Laptop, from the repo root of the checkout used on the cart. A fresh worktree
has no `.venv`; bootstrap it (AGENTS.md "Setup"), add the two packages the
live tools need, and check both import before G5 and G6:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install sounddevice        # not in requirements.txt; pyserial is
.venv/bin/python -c "import serial, sounddevice"
.venv/bin/python python/controller/try_mic.py --seconds 900   # covers setup plus one take; restart per take
ipconfig getifaddr en0                              # laptop address on the hotspot
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765 --advertise-host <laptop address>)
```

Start the receiver from `apps/ios` so `./pocketnav-runs` matches the
controller's default folder. On a hotspot `--advertise-host` fixes the
address in the QR code only; it does not make the laptop reachable, so G2 on
the shoot network is the real check. Campus Wi-Fi likely isolates clients
(ASSUMED); use the hotspot.
Pairing: Brain, Tools, "Scan laptop code", confirm (refused while recording).
Choose Brain on Run, Start capture, copy the run id from the receiver console.

Mega and controller (Plan A, after F1; Aarush uploads, Aneesh runs):

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli upload -p /dev/cu.usbserial-XXXX --fqbn arduino:avr:mega firmware/arduino/mega_sonar
.venv/bin/python python/controller/run.py --port /dev/cu.usbmodem1101 --run-id <brain run id>
```

Use the port `board list` shows. No `--demo-gate` and no `--bearing-file`, so
it never reaches ARRIVED and never sends TREAT; every live line starts with
UNTESTED. Each Start tap makes a new run id: restart the controller. Grant
the terminal microphone permission. Close the Arduino Serial Monitor first.

UWB stays out unless this passes: follow `docs/verification/PHONE-PAIRING.md`
end to end (relay on 8766, both phones on the laptop host, complementary
roles, both apps in the foreground with runs started) and see `uwb` records
with non-null `distance_m` in the run file. It is radio range to the second
phone, never a sound bearing.

Screen recordings: Brain via Control Center with the microphone off; laptop
via macOS screen recording with a large terminal font.

## 9. Roles (one owner per task)

| Person | Owns |
|---|---|
| Aritro (software) | B1, signed install and phone gates G1 to G4, the Brain during takes, the edit, captions, voiceover |
| Aneesh (software) | Laptop: receiver, `try_mic.py` (G5), controller (G6), drive laptop side and vectors, the TRUTH.md decision entries, upload and the iKompete form |
| Aarush (hardware) | F1, drive sketch and motor wiring, the Mega side of G6 and G7; moves the cart on camera |
| Ansh (hardware) | Base power and kill switch, lawn and permission, course and markers, speaker station, take log, cameras |

## 10. Schedule, Sat 10:00 to Sun 13:00

Update Sat Nov 14, 15:30 Central (PROPOSED by an independent review of this
plan; each line needs the owner's or the team's yes before it is a decision).
The Saturday lawn shoot did not happen, so the table below is history. All
times DESIGN, Central.

| Decide tonight | Recommended |
|---|---|
| D1. Length | Cut straight to 2:00; the 2:30 version only if time is left |
| D2. Rover | Stays CUT for this video unless H2 (what the base is) is recorded by Sat 18:00; the cart is pushed, captioned as pushed |
| D3. Laptop line | Plan B (`try_mic.py`) unless F1 is flashed and G6 passes before the freeze |
| D4. Phone | Aritro launches the app tonight and runs G1 to G3: no cable needed, the build is already installed. A failed launch can only be fixed before the 22:00 freeze |
| D5. Edit | Name who edits and on which machine tonight; a 2:00 rough cut with placeholders for the lawn shots by Sat 22:00 |
| D6. Sunday | Lawn at 07:00, re-pair and G5 on site at 07:15, takes 07:30 to 09:00 (hard stop), drop the takes into the rough cut 09:00 to 10:00, caption check 10:00 to 10:30, upload by 11:00 |

Tonight, indoors, labelled "Indoor take": pairing by QR (shot 2), Listen beside
the speaker (shot 8), the assistant card (shot 9) and the `LISTEN RESULT` line
with the run file (shot 10), if G1 to G3 pass. Simulator fallback footage (Plan
D) is being saved on Aritro's Mac. Do not film the laptop trigger line indoors
for shot 6; record it on the lawn. Sunday then needs only shots 1, 3, 5, 6, 7
and, ideally, an outdoor shot 8. If there is no usable lawn take by 09:00, the
night cut ships with its labels.

Clock times DESIGN. Sunset about 16:40 (ASSUMED); light ends near 16:15. The
owner has the Brain phone this morning, so G1 to G4 start when it is back
(target 11:00). Latest return that still fits: gates 2 h, dry run 45 min,
travel 45 min and a 75 min shoot before 16:15 means back by 11:30; skipping the
dry run, 12:15 (COMPUTED from these DESIGN durations). Later than 12:15: Sunday
08:00 shoot. Until a phone rehearsal exists, the saved Plan D footage is the
fallback.

| When | What | Owner | Gate |
|---|---|---|---|
| 10:00 to 10:30 | Owner answers Q1 to Q9; rover and B1 decisions into TRUTH.md | Aneesh | |
| done | B1 build, review and merge (simulator evidence only) | Aritro | |
| 10:00 to 13:00 | Venv bootstrap and import check; G5 on the clip at 1, 2 and 4 m and on silence; then stage and save Plan D (section 11) before travel | Aneesh | |
| 10:00 to 11:30 | F1 on the Mega, then G6 | Aarush | |
| 10:30 to 13:30 | Drive sketch, wiring, laptop side, wheels-up tests | Aarush, Ansh, Aneesh | |
| 10:00 to 12:00 | Print markers, pack kit, charge, scout lawn | Ansh | |
| Phone back, about 2 h (target 11:00 to 13:00) | G1, then G2 to G4 | Aritro | slips with the phone |
| After G4 (target 13:00) | GATE 1: G1 to G3 pass, dry run; else Plan D and keep trying | Aritro | slips with the phone |
| Next 45 min (target 13:00 to 13:45) | Indoor dry run, pushed track, filmed (this is Plan C) | Aritro, Ansh | slips with the phone |
| 13:30 | GATE 2: G7 passes, driven track; else pushed. G6 passes, Plan A; else Plan B | Aneesh | go or no-go |
| 13:45 to 14:30 | Travel, course, markers, network check | Ansh | |
| 14:30 to 16:15 | Shoot: at least 3 full takes, then pickups | all | |
| 16:30 | GATE 3: one usable take of every shot? Else Sunday 08:00 to 09:30 | Aritro | go or no-go |
| 17:00 to 20:00 | Edit 2:30 and 2:00 versions | Aritro | |
| 20:00 | GATE 4: every caption and the description checked against section 12 (including the disclosure) and TRUTH.md | Aneesh | blocks upload |
| 20:30 to 21:00 | Upload unlisted, test the link logged out | Aneesh | |
| 22:00 | Feature freeze: no builds after this | all | |
| Sun 08:00 to 10:30 | Reshoot and re-edit only if GATE 3 failed | Aritro | |
| Sun 11:00, 12:00 | Internal submit; iKompete deadline | Aneesh | |
| Sun 12:00 to 13:00 | Buffer, stage setup | all | |

Gates, all UNTESTED today, each with its fallback:

| Gate | Check | If it fails |
|---|---|---|
| G0 | Second handset model read on the device and recorded | Captions and kit name only "second phone" |
| G1 | The assembled build from main installs and launches on the Brain | The older build was overwritten at 11:44 and the freeze bars a reinstall after Sat 22:00, so G1 runs tonight. If it fails: no Listen, assistant or B1 shots from a phone. Shots 8 to 10 come from Plan D ("FILE input in the simulator"); shots 3 and 4 may use the older build, captioned "earlier app build" |
| G2 | Camera scan pairs on the shoot network; "Laptop connected"; a run file appears | Type the address in Tools. Still failing: the controller gets no phone input and shows no states, so the laptop line is `try_mic.py` only (Plan B); cut shot 2; shot 10 by AirDrop; narrate "the phone works alone; the laptop only listens" |
| G3 | Capture on, Record ambient beside the speaker gives a clean card (a class or "Not confident enough."); with B1 the receiver prints `listen_result`; after Stop capture, Load model, then Explain, shows a visible response; Share audio reaches the laptop; looped playback stays continuous through the 10 s recording | Listen after Stop capture (B1 cannot log, AirDrop instead); assistant fails: shot 9 is the Listen card, narrated "the assistant is not shown; this is the phone's own result card"; Listen fails: Plan D for shots 8 to 10 |
| G4 | Camera height entered; lanes show the real markers at a taped 1 m and 2 m; covering the camera changes the Run word; passing M1 resets the drift (the Run word drops back from SLOW) | No LiDAR caption; drop shot 4; shorten the course to stay under 20 m (COMPUTED limit) between resets |
| G5 | `try_mic.py` fires on the looped clip at the planned stop distance and not in 20 s of on-site silence | Indoor silence already failed 3 of 3 (COMPUTED). Keep the laptop line only in takes whose first event is at the clip start (take log), captioned "also fires on other sounds"; otherwise drop it; on the pushed track the stop is always captioned as a person's |
| G6 | After F1: live controller prints SEARCH, then TRIGGERED on the clip | Plan B |
| G7 | Section 4 exit check | Pushed track |

## 11. Fallback ladder

| Plan | What is live | Video must carry |
|---|---|---|
| A | Outdoors: Brain, receiver, live controller with the Mega after F1, Listen, assistant, B1 or AirDrop; base driven only if G7 passed | "UNTESTED prototype." "Recorded clip." Driven: "Driven by a teammate from the laptop." |
| B | Outdoors: cart pushed; Brain and receiver live; `try_mic.py` lines instead of the controller | "Pushed by hand." "Laptop trigger shown with the bench tool." |
| B with confirmation | As B, with `try_mic.py --confirm-classifier` (PROPOSED, UNTESTED on a live microphone): the laptop's own copy of the sound model checks each trigger. Use it only if the lawn G5 repeat confirms the looped clip at the stop distance and stays unconfirmed through 20 s of quiet | As B, and shot 6 may then read "The laptop's copy of the classifier named Cricket (the percent on screen). Recorded clip from a speaker. Tested on public recordings only." Never "detected a pest" |
| C | Indoors (the dry run footage), same pieces as A or B | "Indoor rehearsal, not the lawn." |
| D | `web/sim` replay, `run.py --simulate`, Listen in the iOS simulator on a file (`--classify-file`) | "SYNTHETIC replay." "SYNTHETIC run on fake devices." "FILE input in the simulator, not a microphone." |

Plan D is staged and saved before anyone leaves the building (owner Aneesh),
with the simulator steps from `apps/ios/ui-checks/README.md`: `tools/ios/sync_sources.sh`
(do not commit the pbxproj it touches), the simulator `xcodebuild ... build`,
`xcrun simctl install`, and `python3 apps/ios/ui-checks/make_audio_inputs.py /private/tmp/or-audio`;
then `xcrun simctl launch <simulator udid> com.pocketnav.demo --initial-tab listen --classify-file /private/tmp/or-audio/cricket_16k.wav`
and screen-record the result (COMPUTED Sat Nov 14 on one simulator: the card shows FILE, EXPERIMENTAL and Cricket). Also record `.venv/bin/python python/controller/run.py --simulate --seconds 20`
and the `web/sim` page (`(cd server/app && ../../.venv/bin/python server.py --https --port 8000)`,
open `/sim/`). Keep the clips on the laptop disk. A replay is a replay; a
clip is introduced as recorded.

## 12. What we say and what we never say

| Say | Never say |
|---|---|
| "pushed by hand" or "driven by a teammate from the laptop" | "autonomous", "self-driving", "it drove itself to the pest" |
| "the base stopped on our software's HALT" (only after G7) | "it stops safely", "safe" |
| "the laptop heard energy in the insect band" | any species from the trigger |
| "a recorded cricket call from a speaker" | "a real cricket", "in the field" |
| "the phone thinks it is a cricket, at this confidence" or "No call" | "detected an infestation", "confirmed a pest" |
| "tested on public recordings; field performance UNMEASURED" | any accuracy number without its label and n |
| "the phone's result is stored on the laptop" | "alert", "it alerted the farmer", "it sent the detection" (without B1) |
| "we bring it to the sound; direction finding is not built" | "it located the sound"; UWB as "distance to the sound" |
| "a treatment decision stays with a licensed person" | any pesticide, product, dose, "TREAT" or "spray" on live footage |

If an accuracy number is needed, only: "On held-out public recordings, scored
one 5 s window at a time, it named a class on 3687 of 4812 windows (coverage
0.7662) and was right on 0.9588 of those it named (COMPUTED). The app averages
its windows, and outdoor capture is UNMEASURED." Cuts stay cut: no PocketGuard
or person tracking, no one-tap ordering, no rootworm story.

Disclosure, in the submission description and on GATE 4's checklist: "The
app's design system and several phone modules reuse the team's pre-event
OpenCane project (aritroBh/OpenCane, commit fe86e10, committed October 4,
2026), edited here; the organizers ask that event code be written during the
hackathon, so we disclose this reuse and make no eligibility claim." (TRUTH.md, "OpenRover port
assembled on main" and "Current team checkpoint".) Add the clip credit and "classifier for non-commercial demo
use only".

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Any gate fails | The fallback in its row of the section 10 gate table |
| Phone gates still open Sat night | G1 to G3 indoors by 21:00 without a cable; otherwise Plan D footage carries shots 8 to 10 |
| Drift STOP mid-course (after 20 m, COMPUTED) holds the controller and halts a driven base | Markers M1 and M2, watch the GPS tile, G4 check; never caption it as the sound stop |
| Trigger fires on room sound, talk, traffic or wind (outdoors UNTESTED) | Silent set, voiceover later, wind cover, G5 silence check, take log notes early fires |
| No call or a wrong class | Keep, caption, log; state the take count |
| Base runs away or does not stop | Wheels-up tests, deadman, kill switch, low speed; any miss fails G7 |
| Drive work eats phone and edit time | Hard stop at 13:30; the pushed track needs none of it |
| Rain, cold, no permission | Plan C footage; Sunday window |
| Glare; battery or heat (UNMEASURED) | Screen recordings for every screen; full charge, shade between takes |
| Overclaim in the edit | GATE 4 by someone who did not edit |
| Length rule | Upload the 2:00 version unless Q1 allows 2:30 |

## 14. Open questions for the owner (default in brackets)

1. Allowed length: TRUTH.md says a 2-minute video. Is 2:30 allowed? [Submit the 2:00 trim.]
2. Reinstate the rover track with the amended USB rule and G7 at 13:30? [Yes, written into TRUTH.md; pushed if G7 fails.]
3. Which lawn exactly? Is it the sim's Armory west lawn? [A different lawn; "UIUC campus lawn" in captions.]
4. "How to get rid of it": the model will not say it. The only rule-safe form is a fixed, human-written, cited reference line in the edit, labelled DEMO, for example "Treatment decisions stay with a licensed applicator; see [cited extension source]." Cost: Aritro finds and checks the citation (about 30 min), both leads approve it as a team decision in TRUTH.md, and it lives in the video caption only. In the app it would change the reviewed assistant sentences and need a new red team, not possible before freeze. [No line.]
5. When is the Brain phone back? [By 11:00.]
6. Keep the camera-cover shot? [Yes, if G4 passes.]
7. Brain: 17 Pro Max with a clamp, or the second phone (reported 16 Pro, G0) in the printed mount? [17 Pro Max.]
8. Voiceover, and who narrates? [Voiceover; Aritro.]
9. YouTube or MediaSpace? [YouTube unlisted.]

## 15. Pre-flight checklist

- [ ] Brain phone: Auto-Lock Never, Do Not Disturb on, every permission prompt already cleared (`docs/verification/PHONE-FIRST-FIVE-MINUTES.md`)
- [ ] Obstacle haptics off on Sense unless the phone test passed step 6
- [ ] Listen only with the cart parked; Stop capture only after "Sent to laptop"
- [ ] Phones, laptop, USB mic, speaker, hotspot phone, base battery charged
- [ ] No Bluetooth audio paired to the Brain
- [ ] Hotspot on; Brain and laptop joined
- [ ] Receiver started from `apps/ios` with `--advertise-host`
- [ ] Brain paired by QR, role Brain, "Laptop connected"
- [ ] Speaker check done first, with `try_mic.py` only (it uses up a controller trigger)
- [ ] Before every take: fresh Run capture, controller (Plan A, Mega with F1, Serial Monitor closed) or `try_mic.py --seconds 900` (Plan B) restarted; Plan A shows SEARCH, Plan B shows 20 s warmed up with no trigger; then roll
- [ ] 20 s on-site silence check passed (no trigger)
- [ ] Terminal microphone permission granted
- [ ] Markers M1 and M2 taped and facing the camera's path
- [ ] Driven track only: kill switch and HALT tested once on site
- [ ] Course measured; markers 50 cm or taller; camera height entered on Sense
- [ ] Speaker at S; both clips staged with their credits; clip plays at least 10 s
- [ ] Plan D footage saved on the laptop disk
- [ ] Screen recordings on (Brain microphone off; laptop)
- [ ] Cameras rolling; take number on a slate card, not by voice
- [ ] Take log ready, including "trigger before clip?"; silent set

## 16. How this relates to `docs/DEMO-SCRIPT.md`

That older 5-minute stage script is superseded for the video. Cut from it:
the PocketGuard inhibit and person tracking and the one-tap order screen (cuts
stay cut), the "driving" cart, the jar and map blocks, its phone and team list.
Kept: clips introduced as recorded, limits said out loud, a backup per live
element. The 5-minute talk needs its own refresh and can play this video.
