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
adds the "not field validated" caveat and a next check, and the result is
stored on the laptop next to the run log.

The one sentence a judge should remember: "It heard something, stopped, told
us what it thinks it is and how sure it is, and kept the record, and it said
so every time it was not sure."

## 2. Read this first: what the system cannot do today

- Motor base: the owner reports one is in hand (ASSUMED until recorded in
  TRUTH.md). The repo records the rover as CUT
  (`docs/THREE-PHONE-ARCHITECTURE.md` lines 564 to 566 and 617 to 622;
  `firmware/arduino/README.md` line 24). No code drives motors
  (`python/controller/run.py` line 29). Section 4 is the gate.
- Even with motors, the state machine drives only in APPROACH, which needs a
  bearing; in SEARCH its drive word is "stop" (`state_machine.py` line 294).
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
  SLOW after 2.5 m and STOP after 20 m (COMPUTED) unless a GPS fix of 2.0 m
  accuracy or better or a printed checkpoint marker resets it
  (`DemoController.swift` lines 282 and 320 to 322). A phone "stop" also holds
  the controller (`state_machine.py` lines 140 to 141). That STOP is never the
  sound stop.
- The Listen class name stays on the phone today: `diagnostic.json` holds the
  older binary score (`AudioBench.swift` line 304) and there is no Listen
  record (`Models.swift` lines 71 to 80). B1 (section 3) is being built.
- UWB ranges phone to phone, never to a sound, and on LiDAR phones the metres
  are not on screen, only a "UWB ranging" pill (`SensePage.swift` lines 38 to
  39 and 374 to 378). It stays out of the main cut.
- The assembled build has not been installed on any phone (TRUTH.md line 15).
  Microphone capture, a real classifier result, the assistant on the phone,
  camera scan of the laptop code and LiDAR lanes are UNTESTED (TRUTH.md line 18).
- No pesticide advice. The assistant was red-teamed so it never confirms an
  infestation or turns STOP into GO (TRUTH.md line 14); the model may only
  pick one of 15 reviewed recording checks (`python/slm/next_check_sentences.txt`).
- AGENTS.md: "No model/feature expansion while the current install and
  verification gates remain open." Every build here needs the owner's go,
  recorded in TRUTH.md.

## 3. Capability table

| Beat | What exists today | How to trigger | Evidence | Gap | Honest way to film it now |
|---|---|---|---|---|---|
| Move up and down rows | Run tab (uncertainty, go/slow/stop), Sense tab (LiDAR lanes), pose and health to `apps/ios/receiver.py` | Pair, choose Brain, Start capture; push or drive | COMPUTED in simulator; one older-build capture PROVED (TRUTH.md line 15) | No motor code; drift STOP after 20 m (COMPUTED) | Pushed: "Pushed by hand." Driven only after G7: "Driven by a teammate from the laptop." |
| Hear a noise | (a) Laptop mic energy trigger, 1.5 to 6 kHz, in `try_mic.py` and `run.py`. (b) Listen "Record ambient", `pest-sound-m3` | (a) A printed trigger line. (b) Tap Record ambient (10 s) | (a) Indoor bench, USB microphone: fired on 3 kHz tones and on the cricket clip, and also 2 times on the room with nothing played (COMPUTED, one take each). Outdoors UNTESTED. (b) Over-the-air bench on a Mac, Python reference of the app pipeline: cricket 0.992, 2 of 2 windows (COMPUTED); phone mic UNTESTED | Trigger is energy only and fires on room sound. Listen is a manual tap | Quiet set. Caption the trigger "energy in the insect band". Shorten the 10 s capture and say so |
| Stop | State machine SEARCH to TRIGGERED, drive word stop, Mega token HOLD | Automatic on trigger | `run.py --simulate --seconds 20`: HOLD, SEARCH, TRIGGERED, APPROACH, ARRIVED (SYNTHETIC); `contract_check.py` 65 of 65 on FakeMega (COMPUTED). Live UNTESTED | Live controller stuck in HOLD until F1; nothing physical obeys it until G7 | Plan B: `try_mic.py` line, a person stops the cart. Plan A (after F1): `state=TRIGGERED` line. Driven: the base stops on HALT, only after G7 |
| Go to the noise | Nothing | None | Not implemented | No bearing, no steering | A person pushes or teleoperates to the speaker: "No direction finding yet." |
| Identify the culprit | Listen card: up to 3 classes with calibrated probability and an "Experimental" pill, or "No call". Assistant card: app-written result, the caveat "Sound classifier trained on public recordings, not field validated.", guidance, one reviewed next check | Record ambient at the speaker; Stop capture (assistant is blocked while recording, `ListenResultBody.swift` line 19); Explain with assistant | Classifier COMPUTED on public recordings; assistant COMPUTED on a Mac over SYNTHETIC inputs; phone UNMEASURED (TRUTH.md line 14) | No "how to get rid of it" by rule (Q4) | Film the cards as they are: "Not a pest diagnosis." |
| Result stored on the laptop | Receiver `<run_id>.jsonl`; controller `controller-*.jsonl`; Listen "Share audio" (`capture.wav`, `capture.json`, `diagnostic.json`) | With B1: automatic `listen_result` event. Without: AirDrop from Share audio | Receiver run file COMPUTED in simulator (TRUTH.md line 9); Share and B1 UNTESTED on a phone | B1 in progress | B1: console line and run file. Fallback: AirDrop to the laptop. "Stored on the laptop", never "alert" |

### B1: the Listen result as an `event` record

In progress on branch `software/listen-event`, owner Aritro, at the owner's
request of Sat Nov 14 (the "ping" is the identification reaching the laptop
where the record is stored); to be recorded in TRUTH.md. The event is dropped
when no run is recording, so Run capture must be on when Listen finishes.
Exit check, all before G1 starts (else G1 installs main without B1 and shot
10 uses AirDrop): test first, a UI test drives `--classify-file` on a
committed fixture with the real receiver and finds an `event` named
`listen_result` in the run file; the 44 UI tests, `(cd apps/ios/Logic && swift test)`
and the receiver trust tests pass; an independent reviewer that did not write
it signs off; the reviewed PR reaches main with CI green; then the updated
build is the one installed at G1 and passes G3.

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
then TRIGGERED when the clip plays (gate G6).

Proposed drive contract (PROPOSED, extends `docs/INTERFACES.md` section 1). A
laptop draft of it is on branch `software/teleop-drive` for the controller
owner to accept: UNTESTED on hardware, not merged.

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
.venv/bin/python python/controller/contract_check.py --port /dev/cu.usbmodem1101
```

The SYNTHETIC lines must pass with the new drive vectors; the `--port` line
must pass at least the drive checks on the real Mega. Then, observed and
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
with the new run id, see SEARCH on the laptop, then roll.

| # | Time | On screen | Caption | Voiceover | Source | Label | Trim |
|---|---|---|---|---|---|---|---|
| 1 | 0:00 to 0:08 | Wide of lawn, cones, cart | "BiteCount Auto: OpenRover. UIUC campus lawn. Filmed Sat Nov 14, 2026." | "This is OpenRover: an iPhone on a cart, listening between rows." | A | "Prototype." Pushed: "Cart pushed by hand." | keep |
| 2 | 0:08 to 0:16 | Laptop QR, phone scans, "Laptop connected" | "The phone pairs with the laptop by scanning a code." | "It pairs with the laptop, which keeps the record of every run." | BR, LP | "Set up before the run" | T1: cut (minus 8 s) |
| 3 | 0:16 to 0:46 | Aisle 1, turn past a marker, aisle 2; Sense lanes on cones; Run uncertainty | "Apple ARKit and GPS track the phone. LiDAR sees the cones." | "It moves up and down the rows, tracks where it is, says how unsure it is, and sees the row markers." | A, BR | Pushed or driven label. "Uncertainty is the phone's estimate, not a measured error." If SLOW shows: "SLOW: its position estimate is growing." The LiDAR caption only if G4 saw the real cones | T2: 20 s (minus 10 s) |
| 4 | 0:46 to 0:56 | Hand covers the camera; Run guidance changes | "We cover the camera on purpose." | "When we blind a sensor, the phone stops trusting it." | B, BR | "Deliberate fault." Gated by G4; else its time goes to shot 3 | keep |
| 5 | 0:56 to 1:04 | Teammate presses play at the speaker | Cricket: "A recorded cricket call, public CC0 recording, from a speaker." Cicada: "A recorded cicada call, public CC BY recording (credit at the end), from a speaker." | "A teammate plays a recorded [cricket or cicada] call at the end of the row." | B | "RECORDED CLIP" | keep |
| 6 | 1:04 to 1:16 | Laptop trigger line; the cart stops | Pushed: "The laptop hears energy in the insect band. A person stops the cart." Driven: "The laptop hears energy in the insect band and sends HALT. The base stops." | "It hears something in the insect band and stops." | LP, A | "Energy in the band, not a species call. UNTESTED prototype." | keep |
| 7 | 1:16 to 1:30 | Cart goes to the speaker | "No direction finding yet. A person brings the cart to the sound." | "It cannot find the direction yet, so we bring it there." | A | "Pushed by hand" or "Teleoperated by a teammate" | T3: 10 s (minus 4 s) |
| 8 | 1:30 to 1:50 | Listen, Record ambient next to the speaker, result card | "The phone records 10 s and classifies it on the device." | Read what the card shows. A class: "The phone says [class], and how sure it is." "No call, Not confident enough.": "It is not sure, so it names nothing. That is the designed answer." Any other reason ("Too quiet", "Capture not clean", "Model did not load", "Classifier could not run"): not a confidence answer; log it and retake | BR | "Edited: 10 s capture shortened." "Tested on public recordings only. Field performance UNMEASURED." | T4: 16 s (minus 4 s) |
| 9 | 1:50 to 2:10 | Stop capture (laptop line turns HOLD, stale pose); Explain with assistant; card | "We stop the capture to open the assistant, so the laptop holds. The card: what it heard, how sure, what to check next." | "We stop the capture, so the laptop holds. The card says what it heard, that the model is not field validated, and what to check next. It never decides a treatment." | BR, LP | "Not a pest diagnosis. Not a treatment decision." | T5: 16 s (minus 4 s) |
| 10 | 2:10 to 2:22 | With B1: receiver console prints the `listen_result` event; the run file holds it. Fallback: Share audio, AirDrop to the laptop, Finder shows the files beside the run folder | B1: "The phone's result is stored on the laptop, in the run log." Fallback: "The recording and its metadata are stored on the laptop, beside the run log." | "The result is stored on the laptop with the log of the whole run." | LP, BR | none beyond the caption | keep |
| 11 | 2:22 to 2:30 | End card, team, repo link, clip credit, reuse note | "Prototype. Public-data classifier. Not a pest diagnosis or a treatment decision. Reuses our pre-event OpenCane code (see description)." | "Hear it, stop, check it, log it. Thank you." | edit | the caption is the label | keep |

Trims T1 to T5 remove 30 s and give the 2:00 cut. Never trim a label. Never
film the drift STOP as the sound stop; if it happens it can be shown only as
"it stops trusting its position after 20 m without a fix".

Optional extras, only after the 2:00 cut is uploaded:

| Length | Shot | Label |
|---|---|---|
| 15 s | `web/sim` replay of the Armory west lawn with the gate ledger | "SYNTHETIC replay, a different lawn, illustrative course" |
| 10 s | `run.py --simulate` reaching APPROACH and ARRIVED | "SYNTHETIC run on fake devices. Planned logic. No treatment exists." |
| 10 s | UWB pill, only if a two-phone bench passes | "Radio range to the second phone, not to the sound" |
| 15 s | Frozen held-out CitrusFarm sequence 03: TREAT 0/36, coverage 0.734 (COMPUTED) | "Recorded dataset replay, COMPUTED" |

## 6. Site plan

The owner says a large lawn on the way from ISR to the Armory, "not exactly
the Armory": likely the Main Quad or the South Quad (ASSUMED, Q3). The
simulation is centred on the Armory west lawn, OSM way 1442948307 (ASSUMED,
TRUTH.md line 109). So captions say "UIUC campus lawn" until the owner names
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

Drift: aisle 1 plus the turn plus aisle 2 is about 28 m, about 16 m from M1 to
the end of aisle 2, and the approach to S about 5 m (COMPUTED from the layout).
Without a reset the phone reads STOP after 20 m (COMPUTED), so print checkpoint
markers per `apps/ios/MARKERS.md` and tape M1 at the north turn and M2 at S,
facing the phone's camera. Marker detection on this build is UNTESTED (G4). A
good GPS fix also resets it; watch the GPS tile.

- Cones or flags on grass; tape only on pavement.
- Speaker at S about 0.5 m up; the 16 Pro on a tripod at S as a B-camera.
- At least 5 m from paths and roads; avoid tree canopy (worse GPS).

## 7. The sound source

- Clips (outside git, recorded public playback):
  `/Users/aritro/Downloads/openrover-ml/demo-clips/cricket.wav` (first choice)
  and `cicada.wav` (backup), cut from the held-out recordings behind the
  committed check fixtures.
- Bench (COMPUTED, one indoor take each, a USB speaker and a USB webcam
  microphone on a Mac, Python reference of the app pipeline, not the phone):
  cricket named at 0.992 with 2 of 2 windows and the trigger fired; cicada
  0.980, 2 of 2; grasshopper, crow and starling gave No call. Model card:
  precision when answering 0.979 cricket, 0.976 cicada (COMPUTED). Avoid
  katydid: noise is often called katydid.
- Credits for the description. Cricket: "Cricket recording: iNaturalist
  observation 310379520, CC0 1.0." Cicada (required if used): "Cicada
  recording: (c) Mary, some rights reserved (CC BY), iNaturalist observation
  388337544, licensed under CC BY 4.0; excerpted and resampled."
- These are held-out test recordings, so a right answer on playback is a demo,
  not a new measurement. Always introduced as "a recorded clip played from a
  speaker".
- Play at least 10 s continuously and start it before Record ambient. Keep the
  speaker close to the phone for Listen (well under 1 m, ASSUMED from the bench).
- Bluetooth speaker driven by a teammate's own phone, never paired to the
  Brain: Listen refuses external audio (`AudioBench.swift` line 93).
- The trigger fired 2 times on the bench room with nothing played (COMPUTED).
  A trigger alone does not prove the clip was heard: keep the set quiet, and
  the laptop line is only "energy in the band".

"No call" on camera: the card says "No call" and a reason such as "Not
confident enough." The model names a class only above its frozen threshold
0.69 and answers on 0.766 of clean public windows (both COMPUTED). Refusing to
guess is the designed safe answer, so we keep the take and caption it; a wrong
class is kept and captioned as said. On No call, move the speaker closer and
record again; do not switch clips mid-shoot.

Take log (Ansh): per take, time, phone to speaker distance, whether the
trigger fired before the clip started, and what Listen said. The description
states "Listen named cricket in N of M takes".

## 8. Equipment and setup

| Item | Role and notes | Charge or bring |
|---|---|---|
| iPhone 17 Pro Max | Brain on the cart, portrait. Only handset with a signed OpenRover install on record. The printed mount fits the 16 Pro size (`phone_mount.scad` line 15): use a clamp | 100 percent, power bank |
| iPhone 16 Pro | B-camera at S; backup AirDrop target. Anchor and UWB only after a two-phone bench | 100 percent |
| MacBook on the cart | Receiver, controller or `try_mic.py`, Mega USB, USB mic, run logs | 100 percent, charger |
| USB microphone, wind cover | The bench trigger used one | cable |
| Mega 2560 plus HC-SR04 | Needed by the live controller; F1 first | long USB-B cable |
| Motor base (if G7) | Kill switch in reach, blocks for wheels-up tests | its battery |
| Speaker plus a teammate's phone | Plays the clip | charged |
| Hotspot phone (a teammate's own) | Network for the iPhone and the laptop | charged, power bank |
| Two filming phones, two tripods, clamp, 15 cones, 2 printed markers, tape measure | Cameras and course | free storage |

Laptop, from the repo root (commands from the repo docs):

```bash
.venv/bin/python -m pip install sounddevice        # done on the orchestrator Mac; repeat on the shoot laptop
.venv/bin/python python/controller/try_mic.py --seconds 20
ipconfig getifaddr en0                              # laptop address on the hotspot
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765 --advertise-host <laptop address>)
```

Start the receiver from `apps/ios` so `./pocketnav-runs` matches the
controller's default folder. On a hotspot `--advertise-host` fixes the QR
code. Campus Wi-Fi likely isolates clients (ASSUMED); use the hotspot.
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

Clock times DESIGN. Sunset about 16:40 (ASSUMED); usable light ends near
16:15. The owner has the Brain phone this morning: G1 to G4 start when the
phone is back. The 12:00 slot below assumes it is back by 11:00; every hour
later moves G1 to G4, GATE 1 and the dry run by the same hour. If GATE 1
moves past 13:30, the dry run is cut short and the shoot starts no later than
14:30; if the phone is not back by 13:00, plan for Plan C footage plus a
Sunday 08:00 shoot.

| When | What | Owner | Gate |
|---|---|---|---|
| 10:00 to 10:30 | Owner answers Q1 to Q9; rover and B1 decisions into TRUTH.md | Aneesh | |
| 10:00 to 12:00 | B1 build and review, simulator exit check | Aritro | |
| 10:00 to 12:00 | G5: `try_mic.py` on the cricket clip at 1, 2 and 4 m, and on silence | Aneesh | |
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
| 20:00 | GATE 4: every caption checked against section 12 and TRUTH.md | Aneesh | blocks upload |
| 20:30 to 21:00 | Upload unlisted, test the link logged out | Aneesh | |
| 22:00 | Feature freeze: no builds after this | all | |
| Sun 08:00 to 10:30 | Reshoot and re-edit only if GATE 3 failed | Aritro | |
| Sun 11:00, 12:00 | Internal submit; iKompete deadline | Aneesh | |
| Sun 12:00 to 13:00 | Buffer, stage setup | all | |

Gates, all UNTESTED today:

- G1. The assembled build (with B1 if merged) installs and launches on the Brain.
- G2. Camera scan pairs; "Laptop connected"; a run file appears.
- G3. With Run capture on, Record ambient next to the speaker gives a card
  (class or No call); with B1, the receiver prints the `listen_result` event;
  after Stop capture the assistant card loads; Share audio reaches the laptop.
- G4. Sense lanes show a cone at a taped 1 m and 2 m; covering the camera
  changes the Run word; walking 25 m past M1 shows the drift reset (Run word
  stays below STOP).
- G5. `try_mic.py` fires on the clip at the planned stop distance and does not
  fire in 20 s of on-site silence.
- G6. After F1: live controller prints SEARCH, then TRIGGERED on the clip.
- G7. Section 4 exit check.

## 11. Fallback ladder

| Plan | What is live | Video must carry |
|---|---|---|
| A | Outdoors: Brain, receiver, live controller with the Mega after F1, Listen, assistant, B1 or AirDrop; base driven only if G7 passed | "UNTESTED prototype." "Recorded clip." Driven: "Driven by a teammate from the laptop." |
| B | Outdoors: cart pushed; Brain and receiver live; `try_mic.py` lines instead of the controller | "Pushed by hand." "Laptop trigger shown with the bench tool." |
| C | Indoors (the dry run footage), same pieces as A or B | "Indoor rehearsal, not the lawn." |
| D | `web/sim` replay, `run.py --simulate`, Listen in the iOS simulator on a file (`--classify-file`) | "SYNTHETIC replay." "SYNTHETIC run on fake devices." "FILE input in the simulator, not a microphone." |

D commands: `.venv/bin/python python/controller/run.py --simulate --seconds 20`;
`(cd server/app && ../../.venv/bin/python server.py --https --port 8000)` and
open `/sim/` (check it loads first). Simulator launch arguments:
`docs/verification/OPENROVER-PORT.md`. A replay is a replay; a clip is
introduced as recorded.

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

If an accuracy number is needed, only: "On held-out public recordings, when
it names a class it is right 0.959 of the time (COMPUTED, 4812 windows). Field
performance is UNMEASURED." Cuts stay cut: no PocketGuard or person tracking,
no one-tap ordering, no rootworm story.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Phone back late | Schedule slips as in section 10; Plan C plus Sunday shoot if not back by 13:00 |
| Build will not install or launch | Start G1 the moment the phone is back; Plan C or D |
| B1 not merged in time | AirDrop version of shot 10 |
| Live controller stuck in HOLD | F1 first; else Plan B with `try_mic.py` |
| Drift STOP mid-course (after 20 m, COMPUTED) holds the controller and halts a driven base | Markers M1 and M2, watch the GPS tile, G4 check; never caption it as the sound stop |
| Trigger fires on room sound, talk, traffic or wind (outdoors UNTESTED) | Silent set, voiceover later, wind cover, G5 silence check, take log notes early fires |
| Assistant fails to load on the phone (UNMEASURED) | Shot 9 becomes the Listen card plus caption |
| Listen and AR capture conflict | G3; if it fails, Listen after Stop capture and B1 cannot log it, use AirDrop |
| No call or a wrong class | Keep, caption, log; state the take count |
| Base runs away or does not stop | Wheels-up tests, deadman, kill switch, low speed; any miss fails G7 |
| Drive work eats phone and edit time | Hard stop at 13:30; the pushed track needs none of it |
| Hotspot or pairing fails | Pair before the run, `--advertise-host` |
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
7. Brain: 17 Pro Max with a clamp, or 16 Pro in the printed mount? [17 Pro Max.]
8. Voiceover, and who narrates? [Voiceover; Aritro.]
9. YouTube or MediaSpace? [YouTube unlisted.]

## 15. Pre-flight checklist

- [ ] Phones, laptop, USB mic, speaker, hotspot phone, base battery charged
- [ ] No Bluetooth audio paired to the Brain
- [ ] Hotspot on; Brain and laptop joined
- [ ] Receiver started from `apps/ios` with `--advertise-host`
- [ ] Brain paired by QR, role Brain, "Laptop connected"
- [ ] Plan A: Mega with F1, Serial Monitor closed, controller on the new run id prints SEARCH
- [ ] Plan B: `try_mic.py` running; 20 s silence check passed on site
- [ ] Terminal microphone permission granted
- [ ] Markers M1 and M2 taped and facing the camera's path
- [ ] Driven track only: kill switch and HALT tested once on site
- [ ] Course measured; speaker at S; clip plays at least 10 s
- [ ] Screen recordings on (Brain microphone off; laptop)
- [ ] Cameras rolling; take number on a slate card, not by voice
- [ ] Take log ready, including "trigger before clip?"; silent set

## 16. How this relates to `docs/DEMO-SCRIPT.md`

`docs/DEMO-SCRIPT.md` is the older 5-minute indoor stage script. This plan
replaces it for the video only. Superseded or cut from it: the PocketGuard
spray inhibit and person tracking (cut, AGENTS.md rule 9), the one-tap order
screen (cut), the cart that "drives" to a hotspot, the jar and map pin blocks,
and its phone and team list. Kept: introduce every clip as recorded, say limits
out loud, a backup clip for every live element. The 5-minute talk needs its
own refresh and can play this video as its 2-minute segment.
