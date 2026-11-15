# OpenRover demo video plan: campus lawn shoot

Status: PROPOSED until the team accepts it. Written Sat Nov 14, 2026, about
10:00 Central; revised Saturday evening for the owner's decisions (ESP32-CAM
out, rover driven from the laptop) and the first phone launch. For Aritro,
Aneesh, Aarush and Ansh.

Every number in this file is DESIGN unless it carries another label. Labels
follow TRUTH.md: PROVED, COMPUTED, DESIGN, SYNTHETIC, ASSUMED, UNTESTED, DEMO.
Deadlines (DESIGN, AGENTS.md): feature freeze Sat 22:00; internal submit Sun
11:00; iKompete Sun 12:00 with a 2-minute unlisted video; showcase Sun 13:00
(5-minute talk, 2-minute video, 3-minute QA). The plan cuts 2:30 with marked
trims to the required 2:00 (D1).

## 1. The demo in three sentences

A rover with an iPhone (OpenRover, role Brain) moves up and down coned rows
on a campus lawn, driven by a teammate from the laptop keyboard if the motor
gate passes and pushed by hand if not; the laptop travels with it on a USB
cable to the Mega, and the phone tracks its position and sees the row markers
with LiDAR. A teammate plays a recorded public cricket call from a speaker;
the laptop microphone hears energy in the insect band and the base halts (or,
pushed, a person stops it), and we bring it to the sound. There the phone
records 10 s, names the sound with a calibrated confidence or says "No call",
its assistant card adds the "not field validated" caveat and a next check, and
the result is stored on the laptop in the run log (B1).

The one sentence a judge should remember: "It heard something, stopped, told
us what it thinks it is and how sure it is, and kept the record, and it said
so every time it was not sure."

## 2. Read this first: what the system cannot do today

- No motor has turned under our software. The sketch on `main` prints sonar
  and heartbeat and never reads a byte from the laptop (COMPUTED from source,
  TRUTH.md top section), so no decision or drive token can act on a real board.
  The firmware that reads them is on branch `hardware/rover-drive`, not
  merged, UNTESTED on a board (section 4).
- The rover is CUT with a written way back (`docs/THREE-PHONE-ARCHITECTURE.md`,
  cut rule): a stop command from our software that works 5 times in a row.
  Reinstating it is a team decision recorded in TRUTH.md (D2). The motor base
  is an owner statement (ASSUMED); its driver board is not recorded (H2).
- The laptop is tethered: the Mega reaches it only over a USB cable, so the
  laptop is carried beside the rover or rides on it (ASSUMED; cable length is
  an open hardware question, Q2). The ESP32-CAM is out of the demo (owner
  decision, Sat evening); nothing talks to it.
- No software steers to a sound. Nothing produces a bearing
  (`python/controller/README.md`: "Nothing in the repository produces a bearing feed"); the automatic path drives only in
  APPROACH, which needs one. Driving is a person at the keyboard.
- Without a Mega decision reply the live controller never leaves HOLD
  (`state_machine.py`, the "mega reply ... disagrees" check; 600 of 600 ticks on a fake of today's
  sketch, SYNTHETIC). So every live controller line, mode (a) driving and the
  driven sound stop need the new firmware on the board. Until then the laptop
  line comes from `try_mic.py` (Plan B).
- Once TRIGGERED, the controller stays there (no bearing), and in mode (a) a
  trigger halts and latches the drive until a resume, which needs 1.0 s of
  quiet (DESIGN). A speaker test uses up the trigger: restart with a fresh
  capture before every take. Stop capture makes the controller HOLD (stale pose).
- The phone's drift rule: with healthy VIO (base sigma 0.10 m) the Run word
  reads SLOW after 2.5 m and STOP after 20 m of travel since the last good GPS
  fix or checkpoint; degraded VIO (0.30 m) STOP after 10 m; quarantined VIO
  reads STOP even after a reset (COMPUTED from DESIGN constants in
  `HealthMonitor.swift`). A phone "stop" is a HOLD for the controller, so in
  mode (a) the base refuses to drive. Indoors today GPS was quarantined at
  6.7 m accuracy (PROVED once), so only a checkpoint marker or a fresh capture
  resets it. That STOP is never the sound stop.
- Phone, PROVED once today on the iPhone 17 Pro Max (TRUTH.md top section):
  the current build launched; real pose, depth and health records reached the
  laptop; about 7 s from Start to the first record (a fix is in progress); the
  capture ended when the app left the foreground; the assistant model files
  are on the phone. Every gate that needs a tap is still open: Listen on the
  real microphone, the assistant, the camera scan, lanes against real markers.
- The controller's DEMO gate answered STOP on the real indoor health records
  while the phone said go (COMPUTED). The live run does not use `--demo-gate`;
  never film its output.
- B1 (the Listen result as a `listen_result` event) is merged on `main`,
  simulator evidence only, UNTESTED on the phone.
- UWB ranges phone to phone, never to a sound; it stays out of the main cut.
- No pesticide advice. The assistant was red-teamed so it never confirms an
  infestation or turns STOP into GO; the model may only pick one of 15 reviewed
  recording checks (`python/slm/next_check_sentences.txt`).

## 3. Capability table

| Beat | What exists today | How to trigger | Evidence | Gap | Honest way to film it now |
|---|---|---|---|---|---|
| Move up and down rows | Mode (a) `run.py --teleop` and mode (b) `drive_bench.py` (section 4); Run tab (uncertainty, go/slow/stop), Sense tab (LiDAR lanes; out of the video since Sat 18:30, TRUTH.md), pose and health to `apps/ios/receiver.py` | Keys on the laptop; Start capture on the phone | Mode (a) COMPUTED against a SYNTHETIC Mega: with no phone data it sends only HALT. Firmware on a board: EVIDENCE PENDING (coordinator fills Sat night). Phone records to laptop PROVED once indoors | No motor has turned under our software; drift STOP after 20 m (COMPUTED) | Driven, only after G7: "Driven from the laptop keyboard." Else "Pushed by hand." |
| Hear a noise | (a) Laptop mic energy trigger, 1.5 to 6 kHz, in `try_mic.py` and `run.py`. (b) Listen "Record ambient", `pest-sound-m3` | (a) A printed trigger line. (b) Tap Record ambient (10 s) | (a) Indoor G5 on a MacBook Air microphone: the clip fired at 1, 2 and 2.9 m and silence fired in 3 of 3 runs (COMPUTED). Outdoors UNTESTED. (b) Over-the-air bench, Python reference: cricket 0.992, 2 of 2 windows (COMPUTED); phone mic UNTESTED | Trigger is energy only and fires on room sound. Listen is a manual tap | Quiet set. Caption "energy in the insect band". Shorten the 10 s capture and say so |
| Stop | State machine SEARCH to TRIGGERED; in mode (a) a trigger sends HALT and latches | Automatic on trigger | SYNTHETIC tests and contract checks pass on the FakeMega; live UNTESTED | Needs the new firmware and G7 step 9 | Driven: "The laptop hears energy in the insect band and halts the base." Pushed: a person stops it, captioned so |
| Go to the noise | Nothing automatic | Mode (b) keys, or push | Not implemented | No bearing, no steering | "No direction finding yet. Driven by keyboard" or "pushed by hand" |
| Identify the culprit | Listen card (up to 3 classes with calibrated probability and an "Experimental" pill, or "No call"); assistant card (app-written result, the caveat "Sound classifier trained on public recordings, not field validated.", guidance, one reviewed next check) | Record ambient at the speaker; Stop capture; Load model; Explain | Classifier COMPUTED on public recordings; assistant COMPUTED on a Mac over SYNTHETIC inputs; on the phone UNTESTED | No "how to get rid of it" by rule (Q4) | Film the cards as they are: "Not a pest diagnosis." |
| Result stored on the laptop | B1 `listen_result` event in `<run_id>.jsonl`, receiver prints `LISTEN RESULT`; card reads "Sent to laptop" after the send | Automatic while a Run capture records | COMPUTED in the simulator against the real receiver; phone UNTESTED | On the phone it waits for G3 | B1: console line and run file. Fallback: AirDrop of the recording, captioned "the result itself stays on the phone". Never "alert" |

## 4. Motor base and the G7 ladder

Wiring (ASSUMED until the hardware owners answer H2): Mega to an L298N style
dual H bridge, left PWM ENA pin 5, IN1 22, IN2 23; right PWM ENB pin 6, IN3
24, IN4 25; grounds joined; ENA and ENB jumpers removed. Sonar stays TRIG 9,
ECHO 10. Pins sit in one config block at the top of the sketch (DESIGN,
UNTESTED). A TB6612 also needs STBY held high and its own logic supply; an
L293D shield needs a code change. The ESP32-CAM and its programmer are
unplugged and Serial1 (pin 18) stays unconnected (H8).

Firmware (branch `hardware/rover-drive`, being written tonight on the owner's
order, not merged, UNTESTED on a board): the whole host side of
`docs/INTERFACES.md` in `firmware/arduino/mega_sonar/mega_sonar.ino`: decision
tokens with the 1.0 s watchdog, drive tokens `FWD`, `BACK`, `LEFT`, `RIGHT`,
`HALT` with the 500 ms deadman, boot replies (pull request 15 is folded in),
halt on a bad line, motors off at boot, motor outputs. `BACK` is new (key `s`
in teleop, PROPOSED). A harness runs the real sketch on a Mac against
`contract_check.py`. Evidence: EVIDENCE PENDING (coordinator fills Sat night).
Hardware owners review and upload this sketch; they do not write a second one.

Two ways to drive, both PROPOSED, UNTESTED on hardware:

| Mode | Command | What it does | Use it for |
|---|---|---|---|
| (a) teleop | `.venv/bin/python python/controller/run.py --teleop --enable-drive --port <port from board list> --run-id BRAIN_RUN_ID` | Keys `w` forward, `a` left, `d` right, `s` back (PROPOSED), space halt, `r` resume. Drives only in a healthy SEARCH after `r`: phone pose and health fresh, the phone's word not stop, laptop microphone alive, Mega replying. Halts and latches on every sound trigger | The hero shot: drives, hears the recorded cricket, stops |
| (b) bench | `.venv/bin/python python/controller/drive_bench.py --port <port from board list>` (pull request 32, open) | Keys to drive tokens and nothing else, pyserial only; no sound stop, no phone check. Stops on space, key release (0.3 s), loop stall, keyboard or serial fault, `q`, Ctrl-C, and the Mega deadman | First power on, wiring and direction checks, positioning between takes, fallback when (a) will not arm. Footage captioned "Driven by keyboard", never shown as the sound stop |

Both own the Mega port: quit one before starting the other. Mode (a) needs
macOS Key Repeat fastest and Delay Until Repeat shortest (README).

G7, a ladder (owners Aarush and Ansh, with Aneesh at the keyboard). Wheels on
blocks and a hand on the battery switch for steps 1 to 6. Any miss keeps the
rover CUT and the cart is pushed and captioned as pushed.

1. Upload the reviewed sketch; the bench tool connects and the wheels stay still.
2. Each key in mode (b) turns the wheels the right way (fix with the invert
   flags on the branch, then repeat).
3. HALT (space) stops them 5 of 5.
4. Key release stops them 5 of 5.
5. USB pulled while driving: they stop 5 of 5 (by the deadman if the Mega has
   its own power, by loss of power if it is fed only by USB: firmware README
   safety note 9).
6. Ctrl-C stops them 5 of 5.
7. On the ground, mode (b): forward, turn, back, halt at walking pace or less.
8. Mode (a) arms: SEARCH, `r`, keys drive.
9. Mode (a) with the looped clip: the sound halts the base 5 of 5. Film it.

Then the team records the decision in TRUTH.md. The drive-group contract check
also commands motion and runs only on blocks:
`.venv/bin/python python/controller/contract_check.py --group drive --port <port from board list>`.

## 5. Shot list: 2:30 cut, trims to 2:00

Sources: BR = Brain screen recording, LP = laptop screen recording, A = tripod
wide camera, B = handheld close camera (teammates' own phones). Start the
Brain's screen recording before Start capture: the capture ends when the app
leaves the foreground (PROVED once). Voiceover after the shoot; nobody talks
on set, because speech can fire the trigger.

Before every take: fresh Run capture, wait for "Laptop connected" and the first
records (about 7 s, PROVED once), restart the controller with the new run id
(mode (a) shows SEARCH and arms with `r`); in Plan B `try_mic.py` takes no run
id and only needs a restart, then 20 s warmed up with no trigger. Then roll. Keep each driven take under the drift
limit (section 6).

| # | Time | On screen | Caption | Voiceover | Source | Drive mode and label | Trim |
|---|---|---|---|---|---|---|---|
| 1 | 0:00 to 0:08 | Wide of lawn, cones, rover | "BiteCount Auto: OpenRover. UIUC campus lawn. Filmed <date of take>." | "This is OpenRover: an iPhone on a rover, listening between rows." | A | Parked (positioned with (b) beforehand). "Prototype." | keep |
| 2 | 0:08 to 0:16 | Laptop QR, phone scans, "Laptop connected" | "The phone pairs with the laptop by scanning a code." | "It pairs with the laptop, which keeps the record of every run." | BR, LP | none. "Set up before the run" | T1: cut (minus 8 s) |
| ~~3~~ | ~~0:16 to 0:46~~ | ~~Aisle 1, turn past M1, aisle 2; Sense lanes; Run uncertainty~~ | ~~"A teammate drives it from the laptop keyboard. The phone tracks itself; LiDAR sees the cones."~~ | ~~"We drive it up and down the rows. The phone tracks where it is, says how unsure it is, and sees the row markers."~~ | ~~A, BR, LP~~ | ~~(a) after G7: "Driven from the laptop keyboard." Else pushed: "Pushed by hand." "Uncertainty is the phone's estimate, not a measured error." LiDAR caption only if G4 passed~~ Struck Sat Nov 14 18:30 (owner decision, TRUTH.md): Sense lanes and the LiDAR caption leave the video; replaced by shots 3 and 3b below (PROPOSED) | ~~T2: 20 s (minus 10 s)~~ |
| 3 | 0:16 to 0:34 | Aisle 1, turn past M1, aisle 2; Run tab: the uncertainty, the go/slow/stop word and the three source tiles | "A teammate drives it from the laptop keyboard. The phone tracks itself and says how unsure it is." | "We drive it up and down the rows. The phone tracks where it is, says how unsure it is, and shows which sensors it trusts." | A, BR, LP | PROPOSED. (a) after G7: "Driven from the laptop keyboard." Else pushed: "Pushed by hand." "Uncertainty is the phone's estimate, not a measured error." The Run word can read go, slow or stop in a take (indoors on Sat Nov 14 it read all three, PROVED once, TRUTH.md): the caption and voiceover hold for any of them, so never narrate it as go. In mode (a) a stop word is a HOLD, so the base does not drive during it | T2: 10 s (minus 8 s) |
| 3b | 0:34 to 0:46 | LP: the CitrusFarm held-out result card (`python/pocketnav/CHALLENGE1-EVAL.md`, sequence 03) | "On an unseen run the gate treated 0 of 36 targets at a 5 m tolerance: it refuses rather than guesses." Second line: "Ground truth: CitrusFarm RTK-derived positions (MEASURED); GPS noise and fault injection SYNTHETIC. The evaluator picks the first sample at or after each scheduled time." | "On a public citrus-farm run it had never seen, the gate refused every target rather than guess." | edit | PROPOSED. Caption 1 of pull request 20 (not merged). "CitrusFarm local replay, SYNTHETIC GPS noise and faults, COMPUTED." 5 m tolerance DESIGN; 0 of 36 COMPUTED. Both caption lines restate `CHALLENGE1-EVAL.md`, "Current headline": the data labels (ground truth MEASURED, CitrusFarm RTK-derived positions; GPS noise and fault injection SYNTHETIC) and the timing rule "picks the first sample at or after each scheduled time" | T6: 10 s (minus 2 s) |
| 4 | 0:46 to 0:56 | Hand covers the camera; Run word changes | "We cover the camera on purpose." | "When we blind a sensor, the phone stops trusting it." | B, BR | Parked. "Deliberate fault." Gated by G4; then fresh capture before shot 5 | keep |
| 5 | 0:56 to 1:04 | Teammate starts the looped clip | Cricket: "A recorded cricket call, public CC0 recording, from a speaker." Cicada: "A recorded cicada call, public CC BY recording (credit at the end), from a speaker." | "A teammate plays a recorded [cricket or cicada] call at the end of the row." | B | "RECORDED CLIP" | keep |
| 6 | 1:04 to 1:16 | Laptop trigger and HALT lines; the base stops | Driven: "The laptop hears energy in the insect band and halts the base." Pushed: "The laptop's bench tool hears energy in the insect band. A person stops the cart." | "It hears something in the insect band and stops." | LP, A | Hero shot, mode (a) only, after G7 step 9. "Energy in the band, not a species call. It also fired in 3 of 3 quiet indoor runs (COMPUTED). UNTESTED prototype." | keep |
| 7 | 1:16 to 1:30 | Rover goes to the speaker | "No direction finding yet. A teammate drives it to the sound by keyboard." | "It cannot find the direction yet, so we bring it there." | A | (b) (mode (a) cannot resume while the clip plays): "Driven by keyboard, no sound check." Or "Pushed by hand." | T3: 10 s (minus 4 s) |
| 8 | 1:30 to 1:50 | Listen, Record ambient next to the speaker, result card | "The phone records 10 s and classifies it on the device." | Read the card. A class: "The phone says [class], and how sure it is." "No call, Not confident enough.": "It is not sure, so it names nothing. That is the designed answer." Any other reason: log it and retake | BR | Parked. "Edited: 10 s capture shortened." "Tested on public recordings only. Field performance UNMEASURED. The clip is in the model's held-out test set: a demo, not a measurement." | T4: 16 s (minus 4 s) |
| 9 | 1:50 to 2:10 | Stop capture; Load model; Explain; card. Mode (a): the laptop line turns HOLD (stale pose) | Mode (a): "We stop the capture to open the assistant, so the laptop holds. The card: what it heard, how sure, what to check next." Plan B: "We stop the capture to open the assistant. The card: what it heard, how sure, what to check next." | "The card says what it heard, that the model is not field validated, and what to check next. It gives no treatment advice." | BR, LP | Parked. "Not a pest diagnosis. Not a treatment decision." | T5: 16 s (minus 4 s) |
| 10 | 2:10 to 2:22 | Receiver prints `LISTEN RESULT`; the run file holds it. Fallback: AirDrop of the recording | B1: "The phone's result is stored on the laptop, in the run log." Fallback: "The recording is stored on the laptop. The result itself stays on the phone." | "The result is stored on the laptop with the log of the whole run." | LP, BR | none | keep |
| 11 | 2:22 to 2:30 | End card, team, repo link, clip credit, reuse note | "Prototype. Public-data classifier. Not a pest diagnosis or a treatment decision. Reuses our pre-event OpenCane code (see description)." | "Hear it, stop, check it, log it. Thank you." | edit | the caption is the label | keep |

Trims T1 to T6 remove 30 s and give the 2:00 cut. Never trim a label. A halt
caused by the drift STOP, a spurious trigger or the deadman is never shown as
the sound stop. Mode (b) footage is never cut into shot 6.

## 6. Site plan

The owner says a large lawn on the way from ISR to the Armory, likely the Main
Quad or the South Quad (ASSUMED, Q3). The simulation is centred on the Armory
west lawn (ASSUMED). Captions say "UIUC campus lawn", and the footage is never
captioned or cut together as the simulated site unless the owner confirms it.
Permission is unconfirmed; Ansh asks before setup.

Layout (DESIGN, shortened for the drift limit, measured on the day):

```
        north
 L1 M1 L2   L3         cone lines 8 m long, cones every 2 m (5 per line)
 o    o    o           aisles 2.5 m wide
 o    o    o           rover runs north in aisle 1, turns past marker M1,
 o    o    o           runs south in aisle 2
 o    o    o
          M2 S         sound station S 3 m past the south end of L3, 2 m east;
 A                     marker M2 at S. Camera A: tripod 4 m south of L1, 1.5 m high
```

Drift: start to M1 about 10 m, M1 to S about 14 m (COMPUTED from the layout),
both under the 20 m healthy VIO limit; with degraded VIO (10 m) the first leg
is at the limit, so after shot 4 start a fresh capture. Print checkpoint markers
per `apps/ios/MARKERS.md`, M1 at the north turn and M2 at S facing the
camera's path; detection on this build is UNTESTED (G4).

- ~~Row markers 50 cm or taller: lane samples under 25 cm are dropped as ground
  (DESIGN, `floorMaxHeightCm` in `LaneMath.swift`). Enter the measured camera height on
  Sense (the app starts at an ASSUMED 95 cm).~~ Struck Sat Nov 14 18:30: the Sense
  lanes are out of the video (owner decision, TRUTH.md); markers only need to be
  visible to the camera (PROPOSED).
- Cones or flags on grass. At least 5 m from paths and roads; avoid canopy.
- Speaker at S about 0.5 m up; the second phone on a tripod at S.
- The USB cable and the laptop move with the rover: the laptop carrier walks
  on the side away from the cones and never ahead of or behind the rover
  (`s` drives it backward).

## 7. The sound source

- Clips in the repo: `docs/demo/clips/cricket.wav` (first choice) and
  `docs/demo/clips/cicada.wav` (backup), licences and credits in
  `docs/demo/clips/NOTICE.md`. They are short (cricket about 7.3 s, cicada
  9.0 s, COMPUTED), so loop playback continuously from shot 5 through the 10 s
  recording: `python3 tools/demo/loop_clip.py docs/demo/clips/cricket.wav 60 /private/tmp/cricket_60s.wav`
  (a 60 s request gives 65.5 s, whole repeats, COMPUTED). AirDrop the looped
  file to the speaker phone and keep a copy outside `/private/tmp`, which a
  reboot empties.
- Bench (COMPUTED, one indoor take each, Python reference of the app pipeline,
  not the phone): cricket 0.992 and cicada 0.980, 2 of 2 windows each. Model
  card precision when answering: 0.979 cricket on 377 answered windows, 0.976
  cicada on 678 (COMPUTED, window level). Stress suite (SYNTHETIC channel,
  `python/pest_audio/multiclass/ROBUSTNESS.md`): cricket named on 0.889, 0.859
  and 0.857 of windows at 20, 10 and 5 dB SNR, cicada on 0.565, 0.508 and 0.436
  (COMPUTED). Use cricket.
- Credits. Cricket: "Cricket recording: iNaturalist observation 310379520, CC0
  1.0." Cicada (required, on the end card and in the description): "Cicada
  recording: (c) Mary, some rights reserved (CC BY), iNaturalist observation
  388337544, licensed under CC BY 4.0; excerpted and resampled."
- Held-out test recordings: a right answer on playback is a demo, not a new
  measurement. Always "a recorded clip played from a speaker".
- Speaker close to the phone for Listen (well under 1 m, ASSUMED from the
  bench); a Bluetooth speaker driven by a teammate's own phone, never paired
  to the Brain (`AudioBench.swift`: "Built-in microphone and speaker required").
- The trigger fired in 3 of 3 quiet indoor runs (COMPUTED). Start the clip only
  after 20 s of quiet with no event, and use a take only if its first event is
  at the clip start. In mode (a) a spurious trigger halts the base: resume and
  retake, never caption it as the sound stop.

"No call": the model names a class only above its frozen threshold 0.69 and
answers on 0.766 of clean public windows (both COMPUTED); refusing to guess is
the designed answer, so that take is kept and captioned. "No call" also covers
a missing model, a load failure, an unclean capture and an inference failure
(`reasonWords` in `ListenModel.swift`): narrate the reason shown. Then move the
speaker closer and record again.

Take log (Ansh): per take, time, drive mode, phone to speaker distance,
whether the trigger fired before the clip, what halted the base, and what
Listen said. The description states "Listen named cricket in N of M takes".

## 8. Equipment and setup

| Item | Role and notes | Charge or bring |
|---|---|---|
| iPhone 17 Pro Max | Brain on the rover, portrait, clamp (the printed mount fits the 16 Pro size). Auto-Lock off, unlocked | 100 percent, power bank |
| iPhone 16 Pro (Aneesh's, bundle `com.pocketnav.demo.aneesh`; signed build of `be2d16e` installed Sat 17:20 and run through the phone test: capture streamed to the laptop and Listen results reached it, PROVED once, TRUTH.md; that build predates pull requests 33, 34 and 36 and the phone has no assistant model) | Second phone: B-camera at S, AirDrop fallback target; Anchor only after the UWB check | 100 percent |
| MacBook, carried beside or riding on the rover | Receiver, controller (mode (a)) or bench tool (mode (b)), `try_mic.py` in Plan B, run logs | 100 percent, charger |
| USB cable Mega to laptop | Long enough for the carrier to walk beside the rover (length ASSUMED, Q2) | spare cable |
| Mega 2560, HC-SR04, dual H bridge, motor base | Reviewed sketch from `hardware/rover-drive`; ESP32-CAM out | motor battery charged |
| Battery switch and blocks | Switch within reach of the carrier; blocks for steps 1 to 6 | |
| Speaker plus a teammate's phone | Plays the looped clip | charged |
| Hotspot phone (a teammate's own) | Network for both iPhones and the laptop | power bank |
| Two filming phones, two tripods, 15 cones, 2 printed markers, tape measure | Cameras and course | free storage |

Laptop, from the repo root. A fresh checkout has no `.venv`: run AGENTS.md
"Setup" first, on a network, before travel (it pulls torch and more; the shoot
tools themselves need numpy, pyserial and sounddevice, plus scipy and
coremltools 9.0 for the unit suite and `--confirm-classifier`):

```bash
.venv/bin/python -m pip install sounddevice        # pyserial is in requirements.txt
.venv/bin/python -m pip install coremltools==9.0   # only for --confirm-classifier; prints two version warnings
.venv/bin/python -c "import serial, sounddevice"
.venv/bin/python -m sounddevice                    # list inputs; pass --device <part of the USB mic name> to try_mic.py
ipconfig getifaddr en0                              # laptop address on the hotspot
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765 --advertise-host <laptop address>)
```

Start the receiver from `apps/ios` so its run folder matches the controller's
default. `--advertise-host` fixes only the address in the QR code; G2 on the
shoot network is the real check. Pair: Brain, Tools, "Scan laptop code" (refused
while recording); choose Brain on Run; Start capture; copy the run id.

Mega upload (Aarush), from the `hardware/rover-drive` checkout:

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli upload -p <port from board list> --fqbn arduino:avr:mega firmware/arduino/mega_sonar
```

Use the port `board list` shows, close the Arduino Serial Monitor, then run
mode (a) or (b) from section 4 with that port. Without `--demo-gate` and
`--bearing-file` the controller never reaches ARRIVED and never sends TREAT;
every live line starts with UNTESTED. Grant the terminal microphone permission.

## 9. Roles (one owner per task)

| Person | Owns |
|---|---|
| Aritro (owner, software) | Decisions D1 to D7, phone gates G1 to G4 (taps), the Brain during takes, the edit, captions, voiceover |
| Aneesh (software) | Receiver, controller and the keyboard in mode (a), `try_mic.py` (G5), review of `drive_bench.py` (pull request 32), Plan D footage, the TRUTH.md decision entries, upload and the iKompete form |
| Aarush (hardware) | H2 answer, review and upload of the `hardware/rover-drive` sketch, wiring, G7 steps 1 to 7, laptop and cable carrier on camera |
| Ansh (hardware) | Battery switch and blocks, hand on the switch in G7, course and markers, speaker station, take log, cameras |

The firmware branch is written by Aritro's agents tonight on the owner's
order; the hardware owners review and flash it.

Update Sat Nov 14, 19:40 Central (PROPOSED by Aneesh; each line needs the
team's yes before it is a decision). Owner statement (Aneesh, Sat Nov 14 about
16:00 Central; ASSUMED until Aritro confirms it in TRUTH.md): Aritro is not on
site for the rest of the event and helps remotely. Aneesh, Aarush and Ansh are
on the lawn on Sunday (ASSUMED).

| Was Aritro's, on site | PROPOSED now |
|---|---|
| The Brain during takes, and gate G4 on the lawn | Aneesh, on the second phone (reported iPhone 16 Pro). Its signed install and first phone test are recorded in pull request 28, not merged yet. The assistant model is not on that phone, so shot 9 comes from an indoor take on the iPhone 17 Pro Max or from Plan D |
| D7, Sun 08:00, driven or pushed | Aneesh decides on site from the bench result and records it in TRUTH.md |
| The edit, captions, voiceover | Unchanged: Aritro, remote |
| Indoor shots 2, 8, 9 and 10 | Unchanged if the iPhone 17 Pro Max is where Aritro is; record where each phone is |

Footage hand-off (DESIGN): one shared folder, proven tonight with one real
clip from the second phone that Aritro can open. On Sunday the lawn takes
reach the editor only through that folder, so takes stop at 09:30 (DESIGN,
15 min earlier than the table in section 10), the upload runs 09:30 to 09:45
(DESIGN), and the cut and GATE 4 keep their 09:45 to 10:30 slot.

Open, to be recorded in TRUTH.md: whether the organizers accept a remote
teammate at the 13:00 showcase; who presents the citrus story in the talk;
where the iPhone 17 Pro Max is.

## 10. Schedule and gates, Sat evening to Sun 13:00

All times DESIGN, Central. The Saturday lawn shoot did not happen. Sunrise
about 06:50 (ASSUMED).

| When | What | Owner | Gate |
|---|---|---|---|
| Sat now to 20:00 | H2: driver board, supply and photo into TRUTH.md; unplug the ESP32-CAM (H8) | Aarush, Ansh | |
| Sat now to 21:00 | Firmware branch and harness evidence; independent review | coordinator, Aarush | EVIDENCE PENDING (coordinator fills Sat night) |
| Sat now to 21:00 | Phone taps indoors: G2 and G3 (`docs/verification/PHONE-FIRST-FIVE-MINUTES.md`); G4 runs on the lawn at 08:15; indoor shots 2, 8, 9, 10 labelled "Indoor take" | Aritro | |
| Sat 21:00 to 21:45 | If the sketch is reviewed: upload, G7 steps 1 to 6 on blocks | Aarush, Ansh, Aneesh | |
| Sat 22:00 | Feature freeze: no firmware, app or controller changes after this | all | |
| Sat 22:00 to 23:00 | 2:00 rough cut with placeholders for the lawn shots; Plan D footage saved | Aritro, Aneesh | |
| Sun 07:00 to 08:00 | Bench before the lawn: upload the reviewed sketch if not on the board; G7 steps 1 to 6 | Aarush, Ansh, Aneesh | |
| Sun 08:00 | D7: reviewed firmware on the board and steps 1 to 6 passed? Else Plan B, pushed, for the whole shoot | Aritro | go or no-go |
| Sun 08:15 to 08:45 | Lawn: course, markers, re-pair, G5 on site, G7 steps 7 to 9 | all | |
| Sun 08:45 to 09:45 | Takes (hard stop 09:45) | all | |
| Sun 09:45 to 10:30 | Drop takes into the cut; GATE 4 caption check (section 12) | Aritro, Aneesh | blocks upload |
| Sun 10:30 to 11:00 | Upload unlisted, test the link logged out; internal submit | Aneesh | |
| Sun 12:00 | iKompete deadline | Aneesh | |
| Sun 12:00 to 13:00 | Buffer, stage setup | all | |

Decisions for the owner tonight (PROPOSED):

| Decide | Recommended |
|---|---|
| D1. Length | Submit the 2:00 trim; 2:30 only if allowed |
| D2. Rover | Reinstate only if G7 passes in full; record the decision and the amended USB rule in TRUTH.md |
| D3. Laptop line | Mode (a) if the firmware is on the board and G6 passes; else Plan B (`try_mic.py`) |
| D4. Firmware after freeze | The reviewed sketch is frozen at 22:00; uploading that exact build to the board on Sunday morning is allowed, no edits |
| D5. Edit | Name the editor and machine tonight |
| D6. Laptop carriage | Carried beside the rover (default) or riding on it |
| D7. Sun 08:00 | Driven or pushed, from the bench result |

Gates, each with its fallback:

| Gate | Check | If it fails |
|---|---|---|
| G0 | Second phone model read on the device | Captions say only "second phone" |
| G1 | Current build launches on the Brain (PROVED once today) | Done; a reinstall is barred after 22:00 |
| G2 | Camera scan pairs on the shoot network; "Laptop connected"; records arrive | Type the address. Still failing: no controller states and no mode (a); Plan B line from `try_mic.py`, mode (b) or pushed; shot 10 by AirDrop |
| G3 | Capture on, Record ambient beside the speaker gives a clean card; the receiver prints `LISTEN RESULT`; after Stop capture, Load model and Explain give a visible response | Assistant fails: shot 9 is the Listen card, narrated "the assistant is not shown". Listen fails: Plan D for shots 8 to 10 |
| G4 | ~~Camera height entered; lanes show the real markers at 1 m and 2 m;~~ covering the camera changes the Run word; passing M1 resets the drift (lane parts struck Sat Nov 14 18:30: Sense lanes are out of the video, owner decision in TRUTH.md; PROPOSED) | ~~No LiDAR caption;~~ Drop shot 4 |
| G5 | `try_mic.py` fires on the looped clip at the stop distance and not in 20 s of on-site silence | Keep the laptop line only in takes whose first event is at the clip start, captioned "also fires on other sounds" |
| G6 | With the new firmware: the live controller prints SEARCH, then TRIGGERED on the clip | Plan B |
| G7 | The section 4 ladder | Pushed track, rover stays CUT |

## 11. Fallback ladder

| Plan | What is live | Video must carry |
|---|---|---|
| A | Outdoors: Brain, receiver, mode (a) on the new firmware after G7, Listen, assistant, B1 | "Driven from the laptop keyboard." "Recorded clip." "UNTESTED prototype." |
| A minus | As A, but mode (a) will not arm: positioning and approach in mode (b), no driven sound stop; shot 6 pushed | "Driven by keyboard, no sound check." Shot 6: "Pushed by hand." |
| B | Firmware not on the board and steps 1 to 6 not passed by Sun 08:00 (D7), or G6 fails: cart pushed; `try_mic.py` line | "Pushed by hand." "Laptop trigger shown with the bench tool." |
| C | Indoor footage from tonight | "Indoor take, not the lawn." |
| D | Simulator: `xcrun simctl launch <simulator udid> com.pocketnav.demo --initial-tab listen --classify-file /private/tmp/or-audio/cricket_16k.wav` (shows FILE, EXPERIMENTAL and Cricket, COMPUTED once), `run.py --simulate --seconds 20`, the `web/sim` page | "FILE input in the simulator, not a microphone." "SYNTHETIC run on fake devices." "SYNTHETIC replay." |

Plan D setup steps are in `apps/ios/ui-checks/README.md`. Build it tonight on
a network: the first `xcodebuild` on a new derived data path fetches two GitHub
packages, and `tools/ios/sync_sources.sh` needs the Ruby `xcodeproj` gem. Use
one dedicated simulator (its UDID is in Xcode, Window, Devices and Simulators)
and record it with macOS screen recording. In the
`run.py --simulate` clip, stop the recording before the `state=ARRIVED
mega=TREAT` line at t=7.50 (SYNTHETIC): "TREAT" stays off the video. A replay is a
replay; a clip is introduced as recorded.

## 12. What we say and what we never say

| Say | Never say |
|---|---|
| "driven from the laptop keyboard" or "pushed by hand" | "autonomous", "autonomous navigation", "self-driving", "it drove itself to the pest" |
| "the laptop drives the motors through the Mega" | "the phone drives the rover" |
| "the base stopped on our software's HALT" (only after G7 step 9) | "it stops safely", "safe" |
| "the laptop heard energy in the insect band" | any species from the trigger |
| "a recorded cricket call from a speaker" | "a real cricket", "in the field" |
| "the phone thinks it is a cricket, at this confidence" or "No call" | "detected an infestation", "confirmed a pest" |
| "tested on public recordings; field performance UNMEASURED" | any accuracy number without its label and n |
| "the phone's result is stored on the laptop" | "alert", "it alerted the farmer" |
| "we bring it to the sound; direction finding is not built" | "it located the sound"; UWB as "distance to the sound" |
| "a treatment decision stays with a licensed person" | any pesticide, product, dose, "TREAT" or "spray" on live footage |

If an accuracy number is needed, only: "On held-out public recordings, scored
one 5 s window at a time, it named a class on 3687 of 4812 windows (coverage
0.7662) and was right on 0.9588 of those it named (COMPUTED). The app averages
its windows, and outdoor capture is UNMEASURED." Cuts stay cut: no PocketGuard
or person tracking, no one-tap ordering, no rootworm story.

~~Disclosure, in the submission description and on GATE 4's checklist: "The
app's design system and several phone modules reuse the team's pre-event
OpenCane project (aritroBh/OpenCane, commit fe86e10, committed October 4,
2026), edited here; the organizers ask that event code be written during the
hackathon, so we disclose this reuse and make no eligibility claim."~~ Struck Sat Nov 14 18:30: replaced by the owner decision's statement below (TRUTH.md).

Disclosure, in the submission description and on GATE 4's checklist (same text as `README.md`, "Reused pre-event work"):

> The app's visual styling and its obstacle-lane (Sense) tab with haptics reuse
> a teammate's pre-event project, OpenCane by Aritro Bhattacharjee
> (`aritroBh/OpenCane` at commit `fe86e10`, committed October 4, 2026), adapted
> and edited here. The Challenge 1 localization filter, the TREAT / HOLD / STOP
> gate, the CitrusFarm evaluation, the laptop controller, the laptop receiver
> and the firmware were built at the event. The sound classifier was trained at
> the event from public pretrained weights (EfficientAT), and the on-device
> assistant is a pretrained Qwen model with no project fine tune; both are third
> party starting points, not our pre-event work. We disclose this reuse and make
> no eligibility claim.
>
> Reused files, each with its source named in its header:
>
> - Visual styling: `apps/ios/PocketNav/UI/Theme.swift`,
>   `apps/ios/PocketNav/UI/TabBar.swift`,
>   `apps/ios/PocketNav/UI/Components/ORLayout.swift`,
>   `apps/ios/PocketNav/UI/Components/ORLaneGrid.swift`,
>   `apps/ios/PocketNav/UI/Components/ORLaneTile.swift`,
>   `apps/ios/PocketNav/UI/Components/ORSourceTile.swift`; the root screen
>   `apps/ios/PocketNav/ContentView.swift` is new code composed the way
>   OpenCane's root screen is.
> - Sense tab lanes and haptics:
>   `apps/ios/Logic/Sources/RoverLogic/LaneMath.swift`, `LaneReport.swift`,
>   `DepthReadiness.swift`, `NearHold.swift`, `BlindShare.swift`,
>   `CueDecider.swift`, `CuePatterns.swift`;
>   `apps/ios/PocketNav/Depth/DepthLanes.swift`;
>   `apps/ios/PocketNav/Haptics/ORHaptics.swift`.
> - Their tests in `apps/ios/Logic/Tests/RoverLogicTests/`: `LaneMathTests.swift`,
>   `LaneGeometryTests.swift`, `LaneReportTests.swift`,
>   `DepthReadinessTests.swift`, `NearHoldTests.swift`, `CueDeciderTests.swift`,
>   `CuePatternTests.swift`, `BlindShareTests.swift`; `ObstacleAdvisoryTests.swift`
>   also exercises the OpenCane threshold preset.

Add the
clip credit and "classifier for non-commercial demo use only".

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Any gate fails | The fallback in its row of the section 10 gate table |
| Firmware not reviewed or not on the board in time | D4 and D7; Plan B at Sun 08:00 |
| Base runs away or does not stop | Blocks first, deadman, battery switch in reach, low speed; any miss in G7 keeps the rover CUT |
| Motor turns the wrong way | G7 step 2, invert flags, repeat |
| USB cable pulled or snagged while driving | The deadman halts, or a Mega fed only by USB loses power (G7 step 5); carrier walks beside, cable slack on the far side |
| Mode (a) will not arm (phone word stop, stale pose, mic silent, no Mega reply) | Fresh capture, wait for records; else Plan A minus |
| Drift STOP mid-take (20 m healthy, 10 m degraded, COMPUTED) | Short course, M1 and M2, fresh capture per take; never caption it as the sound stop |
| Spurious trigger halts the base (3 of 3 quiet indoor runs fired, COMPUTED) | Silent set, wind cover, 20 s quiet check, take log; resume and retake |
| App leaves the foreground and the capture ends (PROVED once) | Screen recording started before Start capture; no app switching; Auto-Lock off |
| No call or a wrong class | Keep, caption, log; state the take count |
| Rain, cold, no permission | Plan C indoor footage |
| Glare; battery or heat (UNMEASURED) | Screen recordings for every screen; full charge |
| Overclaim in the edit | GATE 4 by someone who did not edit |

## 14. Open questions for the owner (default in brackets)

1. Allowed length: is 2:30 allowed? [Submit the 2:00 trim.]
2. USB cable length, and does the laptop ride on the rover? [Carried beside it on a long cable.]
3. Which lawn exactly? [A different lawn from the sim's; "UIUC campus lawn" in captions.]
4. "How to get rid of it": the model will not say it. The only rule-safe form is a fixed, human-written, cited caption labelled DEMO, for example "Treatment decisions stay with a licensed applicator; see [cited extension source]." Cost: about 30 min for the citation, both leads approve it in TRUTH.md, caption only. [No line.]
5. H2: which motor driver board? [L298N style, ASSUMED; the sketch changes if not.]
6. Keep the camera-cover shot? [Yes, if G4 (now without lanes) passes, with the base parked.]
7. Voiceover, and who narrates? [Voiceover; Aritro.]
8. YouTube or MediaSpace? [YouTube unlisted.]
9. Sunday start: the schedule in section 10 (bench 07:00, lawn 08:15) is PROPOSED; record the accepted time in TRUTH.md. [As in section 10.]
10. The planned stop distance from the speaker is not measured: indoors the trigger fired up to 2.9 m and 4 m is UNMEASURED (COMPUTED). Measure it in the lawn G5 repeat and write it into section 6 and the G5 row. [Stop within 2.9 m.]
11. ~~Pre-event code: TRUTH.md's rules say older code is rewritten, dropped or cleared with an organizer; the plan discloses the OpenCane reuse instead. Record the organizer's answer, or that none was sought. [Disclose in the description; ask an organizer before Sun 11:00.]~~ Closed Sat Nov 14 18:30 by the owner decision in TRUTH.md: keep the OpenCane-derived code and disclose it with the section 12 statement; no removal or rewrite; no organizer answer is recorded in writing and no eligibility claim is made.

## 15. Pre-flight checklist

- [ ] Brain: Auto-Lock off, unlocked, Airplane Mode on with Wi-Fi back on (a call got through Do Not Disturb and ended a capture, PROVED once), opened from the Home Screen, permission prompts cleared (`docs/verification/PHONE-FIRST-FIVE-MINUTES.md`)
- [ ] Phones, laptop, speaker, hotspot phone and motor battery charged
- [ ] No Bluetooth audio paired to the Brain
- [ ] Hotspot on; both iPhones and the laptop joined; receiver started from `apps/ios` with `--advertise-host`
- [ ] ESP32-CAM unplugged; Serial1 unconnected
- [ ] Sketch from `hardware/rover-drive` uploaded (`arduino-cli board list`, `compile`, `upload` in section 8); Serial Monitor closed
- [ ] Blocks: G7 steps 1 to 6 passed today, with a hand on the battery switch
- [ ] Ground: step 7 in mode (b): `.venv/bin/python python/controller/drive_bench.py --port <port from board list>`; quit it
- [ ] Course measured; ~~markers 50 cm or taller;~~ M1 and M2 taped; ~~camera height entered on Sense~~ (lane parts struck Sat Nov 14 18:30, owner decision, PROPOSED)
- [ ] Speaker at S; looped clip staged with its credit; 20 s on-site silence check passed
- [ ] Brain screen recording on (microphone off), then Start capture, wait for records
- [ ] Mode (a): `.venv/bin/python python/controller/run.py --teleop --enable-drive --port <port from board list> --run-id BRAIN_RUN_ID`, SEARCH shown, `r` arms; step 9 passed 5 of 5 before the hero take
- [ ] Plan B: `.venv/bin/python python/controller/try_mic.py --seconds 900 --device <USB mic name>`, warmed up, no trigger for 20 s
- [ ] Laptop screen recording on; cameras rolling; slate card; take log ready; silent set
- [ ] Plan D footage saved on the laptop disk

## 16. How this relates to `docs/DEMO-SCRIPT.md`

That older 5-minute stage script is superseded for the video. Cut from it:
the PocketGuard inhibit and person tracking and the one-tap order screen (cuts
stay cut), the jar and map blocks, its phone and team list. Kept: clips
introduced as recorded, limits said out loud, a backup per live element. The
5-minute talk needs its own refresh and can play this video.
