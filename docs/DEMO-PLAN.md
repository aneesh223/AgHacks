# OpenRover demo video plan: campus lawn shoot

Status: PROPOSED until the team accepts it. Written Sat Nov 14, 2026, about
10:00 Central, with the owner's first answers folded in. For Aritro, Aneesh,
Aarush and Ansh.

Every number in this file is DESIGN unless it carries another label. Labels
follow TRUTH.md: PROVED, COMPUTED, DESIGN, SYNTHETIC, ASSUMED, UNTESTED, DEMO.
Deadlines (DESIGN, AGENTS.md): feature freeze Sat 22:00; internal submit Sun
11:00; iKompete Sun 12:00 with a 2-minute unlisted video; showcase Sun 13:00
(5-minute talk, 2-minute video, 3-minute QA). The owner wants about 2:30, so
this plan cuts 2:30 with marked trims down to 2:00 (open question Q1).

## 1. The demo in three sentences

A cart with an iPhone (OpenRover, role Brain) and a laptop moves up and down
coned rows on a campus lawn, driven by our software if the motor gate passes
today and pushed by hand if not, while the phone tracks its position and sees
the row markers with LiDAR. A teammate plays a recorded public cricket call
from a speaker; the laptop microphone hears energy in the insect band and
holds, the cart stops, and the phone records 10 s and names the sound with a
calibrated confidence, or says "No call". At the sound, the phone's assistant
card states the result, the "not field validated" caveat and a next check, and
the recording goes to the laptop next to the run log.

The one sentence a judge should remember: "It heard something, stopped, told
us what it thinks it is and how sure it is, and kept the record, and it said
so every time it was not sure."

## 2. Read this first: what the system cannot do today

- Motor base: the owner reports a base is now in hand (ASSUMED until it is
  recorded in TRUTH.md). The repo records the rover as CUT
  (`docs/THREE-PHONE-ARCHITECTURE.md` lines 564 to 566 and 617 to 622;
  `firmware/arduino/README.md` line 24, "No motors. No wheels."). No code
  drives motors: `python/controller/run.py` line 29 prints "NO MOTOR BASE
  EXISTS", and drive commands are only printed with `--enable-drive`
  (`python/controller/README.md` line 27). The Mega sketch reads no serial
  input (`docs/INTERFACES.md` line 113). Section 4 is the gate.
- Even with motors, the state machine drives only in APPROACH, which needs a
  bearing. In SEARCH it outputs drive "stop" (`state_machine.py` line 294).
  Nothing in the repo produces a bearing (`python/controller/README.md` line
  108). So no software drives the rows or steers to a sound.
- The Listen class name stays on the phone. It is not streamed to the laptop
  and not in any saved file: `diagnostic.json` holds the older binary score
  (`apps/ios/PocketNav/AudioBench.swift` line 304) and there is no Listen
  record type (`apps/ios/PocketNav/Models.swift` lines 71 to 80).
- The assembled build has not been installed on any phone (TRUTH.md line 15).
  Microphone capture, a real classifier result, the assistant on the phone,
  camera scan of the laptop code and LiDAR lanes against real objects are
  UNTESTED (TRUTH.md line 18).
- No pesticide advice. The assistant was red-teamed so it never confirms an
  infestation or turns STOP into GO (TRUTH.md line 14); the app writes its
  sentences and the model may only pick one of 15 reviewed recording checks
  (`python/slm/next_check_sentences.txt`). This plan does not ask for
  treatment advice (Q4).
- AGENTS.md line 35: "No model/feature expansion while the current install and
  verification gates remain open." Every build in sections 3 and 4 needs the
  owner's explicit go, recorded in TRUTH.md.

## 3. Capability table

| Beat | What exists today | How to trigger | Evidence | Gap | Honest way to film it now |
|---|---|---|---|---|---|
| Move up and down rows | Run tab (uncertainty, go/slow/stop word), Sense tab (LiDAR lanes), pose and health streamed to `apps/ios/receiver.py` | Pair, choose Brain, Start capture; push or drive the cart | COMPUTED in simulator; one older-build phone capture PROVED (TRUTH.md line 15) | No motor code (section 2). Lanes UNTESTED | Pushed: "Pushed by hand." Driven only after gate G7: "Driven by a teammate from the laptop." |
| Hear a noise | (a) Laptop mic energy trigger, 1.5 to 6 kHz, in `run.py`; bench tool `try_mic.py`. (b) Listen "Record ambient", classifier `pest-sound-m3` | (a) `state=TRIGGERED` line. (b) Tap Record ambient (10 s) | (a) One indoor bench run Sat Nov 14 on a USB microphone: fired on both 3 kHz tones from a speaker, 5 trigger events, ratios 4.5 to 90.2, 0 silent frames (COMPUTED, orchestrator). Outdoors with wind UNTESTED. Live controller UNTESTED. (b) COMPUTED on public recordings; real mic UNTESTED | Listen is a manual tap. The trigger is energy only | Film both. Label the trigger "energy, not a species". Shorten the 10 s capture and say so |
| Stop | State machine SEARCH to TRIGGERED, drive output "stop", Mega command HOLD | Automatic on trigger | SYNTHETIC: `run.py --simulate --seconds 20` goes HOLD, SEARCH, TRIGGERED, APPROACH (bearing 25.0), ARRIVED (COMPUTED Sat Nov 14 on fakes); `contract_check.py` 65 of 65 on FakeMega (COMPUTED). Serial side UNTESTED: no Mega was plugged in | Nothing physical obeys the stop until gate G7 | Pushed: laptop line flips, the pusher stops, caption says so. Driven: the base stops on our HALT, only if G7 passed |
| Go to the noise | Nothing | None | Not implemented | No bearing source, no steering code | A person pushes or teleoperates to the speaker. "No direction finding yet." |
| Identify the culprit | Listen card: up to 3 classes with calibrated probability and an "Experimental" pill, or "No call". Assistant card: app-written result sentence, the caveat "Sound classifier trained on public recordings, not field validated.", a guidance sentence, and one next check from 15 reviewed sentences | Stop capture (the assistant is blocked while recording, `ListenResultBody.swift` line 19), then "Explain with assistant" | Classifier COMPUTED on public recordings; assistant COMPUTED on a Mac over SYNTHETIC inputs; phone behavior of this version UNMEASURED (TRUTH.md line 14) | No "how to get rid of it" (by rule). The class names the animal; it never says pest presence, product or dose | Film the cards as they are. Caption "Not a pest diagnosis." |
| Record stored on the laptop | Receiver writes `<run_id>.jsonl`; controller writes `controller-*.jsonl`; Listen "Share audio" sends `capture.wav`, `capture.json`, `diagnostic.json` | AirDrop from Share audio to the laptop | Receiver run file COMPUTED in simulator (TRUTH.md line 9); Share path UNTESTED on the phone | The class name is not in the laptop record (see B1) | "The recording and its metadata go to the laptop, next to the run log." Never "it sent the detection" |

### Smallest software build (needs the owner's go)

| Build | Owner | Deadline | Exit check |
|---|---|---|---|
| B1. Listen result as an `event` record named `listen_result` (class names and probabilities, or the abstain reason), so the laptop console prints it and the run file keeps it | Aritro | Authorized by 10:30, passing by 12:30, else dropped | Test first: a new UI test drives `--classify-file` on a committed fixture with the real receiver and finds the record in the run file; the 44 UI tests still pass (`apps/ios/ui-checks/README.md`); signed install; gate G3 |

## 4. Motor base gate (top gap)

The rover is CUT with a written way back: "the phone must drive the motors
over BLE with a stop command that works 5 times in a row by Saturday noon, or
the rover stays cut" (`docs/THREE-PHONE-ARCHITECTURE.md` lines 617 to 622).
Noon is two hours away and there is no BLE module or phone motor code. So:

1. Team decision, written into TRUTH.md by Aneesh: reinstate the rover track,
   and amend the rule to "our software stops the base over USB serial from the
   laptop, 5 times in a row", with the new deadline below. Until then this is
   PROPOSED and the shoot plans for the pushed track.
2. Proposed deadline: G7 at 13:30 today (owner confirms, Q2).
3. If G7 fails, the cart is pushed (or driven by its own remote, if it has
   one) and captioned as such. Both tracks are in the shot list.

Proposed minimal contract (PROPOSED, extends `docs/INTERFACES.md` section 1):

| Item | Rule |
|---|---|
| New host tokens | `FWD`, `LEFT`, `RIGHT`, `HALT`, one per line, same grammar and 16 byte cap. Separate from the gate tokens, so `STOP` keeps its gate meaning |
| Boot | Motors off (HALT) before the first token |
| Deadman | No valid drive token for 500 ms means HALT. The laptop repeats the held token every 100 ms |
| Bad line | HALT at once |
| Speed | One fixed low speed, set in the sketch (value chosen on the bench, ASSUMED walking pace or less) |
| Laptop side | Teleop keys send FWD, LEFT, RIGHT only while SEARCH holds and a key is down. TRIGGERED or any HOLD reason sends HALT and ignores keys until the operator presses a resume key |
| Physical stop | A power switch on the base within reach of a person walking beside it, every run |

Owners: Aarush (sketch, motor driver wiring), Ansh (base power, kill switch,
mounting, blocks for wheels-up tests), Aneesh (laptop teleop and HALT path,
vectors, tests). Aneesh writes the vectors first, test first.

Exit check, in order:

```bash
(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)
.venv/bin/python python/controller/contract_check.py
.venv/bin/python python/controller/contract_check.py --port /dev/cu.usbmodem1101
```

The two SYNTHETIC lines must pass with the new drive vectors. The `--port`
line must pass at least the drive checks on the real Mega (the decision checks
pass only if the decision-light item also lands). Then, observed and filmed:
wheels on blocks, HALT stops them 5 of 5; USB pulled, deadman stops them 5 of
5; on grass, the clip fires the trigger and the base stops 5 of 5. Any miss
means G7 fails and the base stays cut for this video.

## 5. Shot list: 2:30 cut, trims to 2:00

Sources: BR = Brain screen recording (Control Center, microphone off). LP =
laptop screen recording. A = tripod wide camera, B = handheld close camera
(teammates' own phones). Narration is voiceover recorded after the shoot;
nobody talks on set, because speech can fire the trigger.

Order note: the assistant needs capture stopped, and stopping capture makes
the laptop hold (stale pose). So the identify shot comes at the sound, after
the approach.

| # | Time | On screen | Caption | Voiceover | Source | Label | Trim to 2:00 |
|---|---|---|---|---|---|---|---|
| 1 | 0:00 to 0:08 | Wide of the lawn, cones, cart | "BiteCount Auto: OpenRover. UIUC campus lawn. Filmed Sat Nov 14, 2026." | "This is OpenRover: an iPhone on a cart, listening between rows." | A | "Prototype." Pushed track: "Cart pushed by hand." | keep |
| 2 | 0:08 to 0:16 | Laptop QR, phone scans, Run "Laptop connected" | "The phone pairs with the laptop by scanning a code." | "It pairs with the laptop, which keeps the record of every run." | BR, LP | "Set up before the run" | T1: cut (minus 8 s) |
| 3 | 0:16 to 0:46 | Aisle 1, turn, aisle 2; Sense lanes on cones; Run uncertainty | "Apple ARKit and GPS track the phone. LiDAR sees the cones." | "It moves up and down the rows, tracks where it is, says how unsure it is, and sees the row markers." | A, BR | Pushed: "Pushed by hand." Driven: "Driven by a teammate from the laptop." Both: "Uncertainty is the phone's estimate, not a measured error." | T2: 20 s (minus 10 s) |
| 4 | 0:46 to 0:56 | Hand covers the camera; Run guidance changes; laptop HOLD | "We cover the camera on purpose." | "When we blind a sensor, the phone stops trusting it and the laptop holds." | B, BR, LP | "Deliberate fault." Gated by G4; if dropped, its time goes to shot 3 | keep |
| 5 | 0:56 to 1:04 | Teammate presses play at the speaker | "A recorded cricket call, public CC0 recording, from a speaker." | "A teammate plays a recorded cricket call at the end of the row." | B | "RECORDED CLIP" | keep |
| 6 | 1:04 to 1:16 | Laptop line flips to `state=TRIGGERED`; the cart stops | Pushed: "The laptop hears insect-band energy and holds. A person stops the cart." Driven: "The laptop hears insect-band energy and sends HALT. The base stops." | "It hears something in the insect band and stops." | LP, A | "Energy trigger, not a species call. UNTESTED prototype." | keep |
| 7 | 1:16 to 1:36 | Listen, Record ambient, result card | "The phone records 10 s and classifies it on the device." | Confident: "The phone says cricket, and how sure it is." No call: "It is not sure, so it names nothing. That is the designed answer." | BR | "Edited: 10 s capture shortened." "Tested on public recordings only. Field performance UNMEASURED." | T3: 16 s (minus 4 s) |
| 8 | 1:36 to 1:50 | Cart goes to the speaker; laptop still TRIGGERED | "No direction finding yet. A person brings the cart to the sound." | "It cannot find the direction yet, so we bring it there." | A, LP | "Pushed by hand" or "Teleoperated by a teammate" | T4: 10 s (minus 4 s) |
| 9 | 1:50 to 2:10 | Stop capture; Explain with assistant; card with result, caveat, guidance, next check | "The assistant card: what it heard, how sure, and what to check next." | "Here it says what it heard, that the model is not field validated, and what to check next. It never decides a treatment." | BR | "Not a pest diagnosis. Not a treatment decision." | T5: 16 s (minus 4 s) |
| 10 | 2:10 to 2:22 | Share audio, AirDrop to the laptop; Finder shows the files beside the run folder | "The recording and its metadata land on the laptop, next to the run log." | "The recording lands on the laptop, beside the log of the whole run." | BR, LP | none beyond the caption | keep |
| 11 | 2:22 to 2:30 | End card, team, repo link | "Prototype. Public-data classifier. Not a pest diagnosis or a treatment decision." | "Hear it, stop, check it, log it. Thank you." | edit | the caption is the label | keep |

Trims T1 to T5 remove 30 s and give the 2:00 cut. Never trim a label.

Optional extras, only after the 2:00 cut is uploaded:

| Length | Shot | Label |
|---|---|---|
| 15 s | `web/sim` replay of the Armory west lawn with the gate ledger | "SYNTHETIC replay, a different lawn, illustrative course" |
| 10 s | `run.py --simulate` reaching APPROACH and ARRIVED | "SYNTHETIC run on fake devices. Planned logic. No treatment exists." |
| 10 s | Another take's Listen result | "Another take, same setup" |
| 15 s | Frozen held-out CitrusFarm sequence 03: TREAT 0/36, coverage 0.734 (COMPUTED) | "Recorded dataset replay, COMPUTED" |

## 6. Site plan

The owner says the site is a large lawn on the way from ISR to the Armory,
"not exactly the Armory". That is likely the Main Quad or the South Quad
(ASSUMED, unconfirmed, Q3). The simulation is centred on the Armory west lawn,
OSM way 1442948307 (ASSUMED, TRUTH.md line 109). So:

- Captions say "UIUC campus lawn" until the owner names it.
- Never caption the footage as the simulated site, and never cut the sim and
  the footage together as one place, unless the owner confirms they are the
  same lawn. The sim course (4 rows of 20 m, 5 m apart) also differs from ours.
- Permission to use the lawn is unconfirmed; Ansh asks before setup.

Layout (DESIGN, measured with the tape on the day):

```
        north
 L1   L2   L3          cone lines 12 m long, cones every 3 m (5 per line)
 o    o    o           aisles 2.5 m wide
 o    o    o           cart runs north in aisle 1 (L1 to L2),
 o    o    o           turns, runs south in aisle 2 (L2 to L3)
 o    o    o
 o    o    o
            S          sound station: 3 m past the south end of L3, 2 m east
 A                     camera A: tripod 4 m south of L1, about 1.5 m high, facing north
```

- Cones or flags on grass; tape only on pavement.
- Speaker at S, about 0.5 m up, aimed up aisle 2. The 16 Pro on a tripod at S.
- At least 5 m from paths and roads (noise, bystanders); avoid tree canopy.

## 7. The sound source (our choice)

- Class: cricket. Precision when the app answers 0.979 on held-out public
  recordings, 377 windows answered (COMPUTED, model card). Backup: cicada,
  0.976, 678 windows (COMPUTED). Never katydid (0.921, COMPUTED): modulated
  band noise is often called katydid.
- Clip: the CC0 iNaturalist cricket observation 310379520 listed in
  `apps/ios/pest-sound-checks/fixtures/NOTICE.md`. Aneesh downloads the
  original from that page and loops it. It is a held-out test recording, so a
  right answer on playback is a demo, not a new measurement. Credit it in the
  video description.
- Check the clip fires `try_mic.py` (band 1.5 to 6 kHz). The bench run fired
  on 3 kHz tones, not yet on this clip.
- Bluetooth speaker driven by a teammate's own phone, never paired to the
  Brain: Listen refuses external audio (`AudioBench.swift` line 93).
- Always introduced as "a recorded clip played from a speaker".

"No call" on camera: the card says "No call" and a reason, such as "Not
confident enough." or "Too quiet. Try again." The model names a class only
above its frozen threshold 0.69 and, even on clean public recordings, answers
on 0.766 of windows (both COMPUTED). A speaker in open air is farther from its
training audio. Refusing to guess is the designed safe answer, so we keep the
take and caption it. A wrong class is also kept and captioned as said.

Take log (Ansh): per take, the time, phone to speaker distance and what Listen
said. The description states "Listen named cricket in N of M takes".

## 8. Equipment and setup

| Item | Role and notes | Charge or bring |
|---|---|---|
| iPhone 17 Pro Max | Brain on the cart, portrait. Only handset with a signed OpenRover install on record. The printed mount fits the 16 Pro size (`hardware/prints/phone_mount.scad` line 15), so use a clamp | 100 percent, power bank |
| iPhone 16 Pro | Tripod at S; backup AirDrop target; Anchor only if the app installs and UWB passes its own check | 100 percent |
| MacBook on the cart | Receiver, controller, Mega USB, USB microphone for the trigger, run logs, AirDrop target | 100 percent, charger |
| USB microphone | The bench trigger run used one | cable |
| Mega 2560 plus HC-SR04 | Needed by the controller's `--port`; drive tokens only after G7 | long USB-B cable |
| Motor base (if G7) | Kill switch in reach, blocks for wheels-up tests | its own battery, charged |
| Speaker plus a teammate's phone | Plays the clip | charged |
| Hotspot phone (a teammate's own) | Network for both iPhones and the laptop | charged, on a power bank |
| Two filming phones, two tripods, clamp, 15 cones, tape measure, zip ties | Cameras and course | free storage |

Laptop, from the repo root (commands from the repo docs):

```bash
.venv/bin/python -m pip install sounddevice        # done on the orchestrator Mac; repeat on the shoot laptop
.venv/bin/python python/controller/try_mic.py --seconds 20
ipconfig getifaddr en0                              # laptop address on the hotspot
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765 --advertise-host <laptop address>)
```

Start the receiver from `apps/ios` so `./pocketnav-runs` matches the
controller's default folder. On a hotspot the auto address may be unreachable;
`--advertise-host` fixes the QR code. Campus Wi-Fi likely isolates clients
(ASSUMED); use the hotspot.

Pairing: Brain, Tools, "Scan laptop code", confirm (refused while recording,
so pair first). Choose Brain on Run, Start capture, copy the run id from the
receiver console.

Mega and controller (Aarush uploads, Aneesh runs):

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli upload -p /dev/cu.usbserial-XXXX --fqbn arduino:avr:mega firmware/arduino/mega_sonar
.venv/bin/python python/controller/run.py --port /dev/cu.usbmodem1101 --run-id <brain run id>
```

Use the port `board list` shows. No `--demo-gate` and no `--bearing-file`, so
the controller never reaches ARRIVED and never sends TREAT. Every live line
starts with UNTESTED. Each Start tap makes a new run id: restart the
controller. Grant the terminal microphone permission, or the input is silence
and it holds forever. Close the Arduino Serial Monitor first.

Optional UWB relay: `(cd python/push && ../../.venv/bin/python uwb/token_relay.py --port 8766)`.

Screen recordings: Brain via Control Center, microphone off; laptop via macOS
screen recording, terminal font large.

## 9. Roles (one owner per task)

| Person | Owns |
|---|---|
| Aritro (software) | Signed install and phone gates G1 to G4, the Brain during takes, B1 if authorized, the edit, captions and voiceover |
| Aneesh (software) | Laptop: receiver, controller, `try_mic.py` on the clip (G5), drive vectors, teleop and HALT path, the TRUTH.md decision entry, clip download, upload and the iKompete form |
| Aarush (hardware) | Mega sketch for drive tokens, motor driver wiring, G6 and G7 on the Mega side; moves the cart on camera |
| Ansh (hardware) | Base power, kill switch and safety, lawn scouting and permission, course layout, speaker station, take log, cameras A and B |

## 10. Schedule, Sat 10:00 to Sun 13:00

Clock times DESIGN. Sunset about 16:40 (ASSUMED, check a weather app); usable
light ends near 16:15.

| When | What | Owner | Gate |
|---|---|---|---|
| 10:00 to 10:30 | Owner answers Q1 to Q10; rover decision into TRUTH.md | Aneesh | |
| 10:00 to 12:00 | G1: build, `python3 apps/ios/check_packaging.py /absolute/path/PocketNav.app`, signed install, launch | Aritro | |
| 10:00 to 12:00 | G5: `try_mic.py` on the cricket clip at 1, 2 and 4 m; does talking fire it? | Aneesh | |
| 10:30 to 13:30 | Drive vectors and laptop side (test first); sketch and wiring; wheels-up tests | Aneesh, Aarush, Ansh | |
| 12:00 to 12:30 | G2 to G4 on the phone | Aritro | |
| 12:30 | GATE 1: G1 to G3 pass, dry run; else Plan D and keep trying the install | Aritro | go or no-go |
| 12:30 to 13:30 | Indoor dry run of the whole shot list, pushed track, filmed (this is Plan C) | Aritro, Ansh | |
| 13:30 | GATE 2 (G7): 5 of 5 stops, driven track; else pushed. G6 passes, Plan A; else Plan B | Aneesh | go or no-go |
| 13:45 to 14:15 | Travel, course layout, network check | Ansh | |
| 14:15 to 16:15 | Shoot at least 3 full takes, then pickups | all | |
| 16:30 | GATE 3: one usable take of every shot? Else Sunday 08:00 to 09:30 reshoot | Aritro | go or no-go |
| 17:00 to 20:00 | Edit 2:30 and 2:00 versions | Aritro | |
| 20:00 | GATE 4: every caption checked against section 12 and TRUTH.md by Aneesh | Aneesh | blocks upload |
| 20:30 to 21:00 | Upload unlisted, test the link logged out | Aneesh | |
| 22:00 | Feature freeze: no app, firmware or controller builds after this | all | |
| Sun 08:00 to 10:30 | Reshoot and re-edit only if GATE 3 failed | Aritro | |
| Sun 11:00 | Internal submit | Aneesh | |
| Sun 12:00 | iKompete deadline | Aneesh | |
| Sun 12:00 to 13:00 | Buffer, stage setup | all | |

Phone checks, all UNTESTED today:

- G1. The assembled build installs and launches on the Brain.
- G2. Camera scan pairs; Run shows "Laptop connected"; a run file appears.
- G3. Record ambient with the speaker at 2 m gives a card (class or No call);
  Explain with assistant loads and shows its card after Stop capture; Share
  audio reaches the laptop by AirDrop. Also try Record ambient while capture
  is on; if that fails, Listen moves after Stop capture and shot 8 is pushed.
- G4. Sense lanes show a cone at a taped 1 m and 2 m; covering the camera
  changes the Run guidance (shot 4 only).
- G6. Controller live with the Mega: SEARCH, then TRIGGERED on the clip.
- G7. Section 4 exit check.

## 11. Fallback ladder

| Plan | What is live | Video must carry |
|---|---|---|
| A | Outdoors: Brain, receiver, controller with the Mega, laptop trigger, Listen, assistant, AirDrop; base driven by our software only if G7 passed | "UNTESTED prototype." "Recorded clip." Driven shots: "Driven by a teammate from the laptop." |
| B | Outdoors: cart pushed; Brain and receiver live; `try_mic.py` lines instead of the controller (no Mega) | "Pushed by hand." "Laptop trigger shown with the bench tool." |
| C | Indoors (the dry run footage), same pieces as A or B | "Indoor rehearsal, not the lawn." |
| D | `web/sim` replay, `run.py --simulate`, Listen in the iOS simulator on a file (`--classify-file`) | "SYNTHETIC replay." "SYNTHETIC run on fake devices." "FILE input in the simulator, not a microphone." |

D commands: `.venv/bin/python python/controller/run.py --simulate --seconds 20`;
`(cd server/app && ../../.venv/bin/python server.py --https --port 8000)` and
open `/sim/` (the static site links there; check it loads first). Simulator
launch arguments: `docs/verification/OPENROVER-PORT.md`. A replay is a replay;
a clip is introduced as recorded.

## 12. What we say and what we never say

| Say | Never say |
|---|---|
| "pushed by hand" or "driven by a teammate from the laptop" | "autonomous", "self-driving", "it drove itself to the pest" |
| "the base stopped on our software's HALT" (only after G7) | "it stops safely", "safe" |
| "the laptop heard energy in the insect band" | any species from the trigger |
| "a recorded cricket call from a speaker" | "a real cricket", "in the field" |
| "the phone thinks it is a cricket, at this confidence" or "No call" | "detected an infestation", "confirmed a pest" |
| "tested on public recordings; field performance UNMEASURED" | any accuracy number without its label and n |
| "the recording lands on the laptop beside the run log" | "it sent the detection", "it alerted the farmer" |
| "we bring it to the sound; direction finding is not built" | "it located the sound" |
| "a treatment decision stays with a licensed person" | any pesticide, product, dose, "TREAT" or "spray" on live footage |

If an accuracy number is needed, only: "On held-out public recordings, when
it names a class it is right 0.959 of the time (COMPUTED, 4812 windows). Field
performance is UNMEASURED." Cuts stay cut: no PocketGuard or person tracking,
no one-tap ordering, no rootworm story.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Build will not install or launch | G1 at 10:00; Plan C or D at 12:30 |
| Assistant fails to load on the phone (UNMEASURED) | Film the Listen card alone; shot 9 becomes the card plus caption |
| Listen and AR capture conflict | G3 tests both orders |
| No call or a wrong class | Keep, caption, log; state the take count |
| Base runs away or does not stop | Wheels-up tests first, deadman, kill switch in reach, low speed; any miss fails G7 |
| Drive work eats the phone and edit time | Hard stop at 13:30; the pushed track needs none of it |
| Trigger fires on talk, traffic or wind (outdoors UNTESTED) | Silent set, voiceover later, 5 m from paths, wind cover on the USB mic |
| Trigger misses at the station distance | G5 sets the distance; move S closer |
| Mega or controller fails | Plan B |
| Hotspot or pairing fails | Pair before the run, `--advertise-host` |
| Rain, cold, no permission | Plan C footage; Sunday window |
| Glare | Screen recordings for every screen |
| Battery or heat (UNMEASURED) | Full charge, power bank and shade between takes |
| Overclaim in the edit | GATE 4 by someone who did not edit |
| Bystanders | Frame out or blur |
| Length rule | Upload the 2:00 version unless Q1 allows 2:30 |

## 14. Open questions for the owner (default in brackets)

1. Allowed length: TRUTH.md says a 2-minute video. Is 2:30 allowed? [Submit the 2:00 trim; keep 2:30 for the showcase only if allowed.]
2. Motor base: reinstate the rover track with the amended USB rule and G7 at 13:30? [Yes, written into TRUTH.md; pushed track if G7 fails.]
3. Which lawn exactly (Main Quad, South Quad, other)? Is it the sim's Armory west lawn? [A different lawn; captions say "UIUC campus lawn".]
4. "How to get rid of it": the model will not say it. The only rule-safe form is a fixed, human-written, cited reference line in the edit, labelled DEMO, for example "Treatment decisions stay with a licensed applicator; see [cited extension source]." Cost: Aritro finds and checks the citation (about 30 min), both leads approve it as a team decision in TRUTH.md, it lives in the video caption only. Putting it in the app would change the reviewed assistant sentences and need a new red team, not possible before freeze. [No line.]
5. Authorize B1 (class name to the laptop record)? [No; AirDrop the recording instead.]
6. Keep the camera-cover shot? [Yes, if G4 passes.]
7. Shoot Saturday 14:15 to 16:15, Sunday only as reshoot? [Yes.]
8. Brain: 17 Pro Max with a clamp, or 16 Pro in the printed mount? [17 Pro Max.]
9. Voiceover, and who narrates? [Voiceover; Aritro.]
10. YouTube or MediaSpace? [YouTube unlisted.]

## 15. Pre-flight checklist

- [ ] Phones, laptop, USB mic, speaker, hotspot phone, base battery charged
- [ ] No Bluetooth audio paired to the Brain
- [ ] Hotspot on; both iPhones and the laptop joined
- [ ] Receiver started from `apps/ios` with `--advertise-host`
- [ ] Brain paired by QR, role Brain, "Laptop connected"
- [ ] Mega on; Serial Monitor closed; controller started with the new run id; prints SEARCH
- [ ] Terminal microphone permission granted
- [ ] Driven track only: kill switch tested, HALT tested once on site
- [ ] Course measured; station S placed; speaker test fires `try_mic.py`
- [ ] Screen recordings on (Brain microphone off; laptop)
- [ ] Cameras rolling; take number on a slate card, not by voice
- [ ] Take log ready; silent set

## 16. How this relates to `docs/DEMO-SCRIPT.md`

`docs/DEMO-SCRIPT.md` is the older 5-minute indoor stage script. This plan
replaces it for the video only. Superseded or cut from it: the PocketGuard
spray inhibit and person tracking (cut, AGENTS.md rule 9), the one-tap order
screen (cut), the cart that "drives" to a hotspot, the jar and map pin blocks,
and its phone and team list. Kept: introduce every clip as recorded, say limits
out loud, a backup clip for every live element. The 5-minute talk needs its
own refresh and can play this video as its 2-minute segment.
