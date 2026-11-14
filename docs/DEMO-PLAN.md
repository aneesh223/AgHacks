# OpenRover demo video plan: Armory lawn

Status: PROPOSED until the team accepts it. Written Sat Nov 14, 2026, about
09:55 Central. For Aritro, Aneesh, Aarush and Ansh, and for the owner who
asked for it.

Every number in this file is DESIGN unless it carries another label. Labels
follow TRUTH.md: PROVED, COMPUTED, DESIGN, SYNTHETIC, ASSUMED, UNTESTED, DEMO.
Deadlines (DESIGN, from AGENTS.md): feature freeze Sat 22:00; internal submit
Sun 11:00; iKompete Sun 12:00 with a 2-minute unlisted video; showcase Sun
13:00 (5-minute talk, 2-minute video, 3-minute QA).

## 1. The demo in three sentences

We push a cart with an iPhone (OpenRover, role Brain) and a laptop up and down
coned rows on the Armory lawn while the phone tracks its position and sees the
row markers with LiDAR. A teammate plays a recorded public cricket call from a
speaker; the laptop microphone hears energy in the insect band and holds, we
stop, the phone records 10 s and its on-device classifier names the sound or
says "No call". We walk the cart to the sound and send the saved recording to
the second phone by AirDrop, while the laptop keeps the run log.

The one sentence a judge should remember: "It heard something, stopped,
checked it on the phone, and kept a record, and it told us every time it was
not sure."

## 2. Read this first: what the system cannot do today

- Nothing drives motors. No motor base exists; the cart is pushed by hand.
  The controller prints drive commands only with `--enable-drive`.
- Nothing finds the direction of a sound. Nothing in the repo produces a
  bearing feed, so the controller can reach TRIGGERED but never APPROACH.
- The Mega sketch reads no serial input, so no decision lights exist.
- The Listen result (the class name) is shown on the phone only. It is not
  streamed to the laptop and not written to any saved file.
- The assembled OpenRover build has not been installed on any phone. The
  microphone path, a real classifier result, camera scan of the laptop code,
  LiDAR lanes against real objects and two phones together are all UNTESTED.
- AGENTS.md: "No model/feature expansion while the current install and
  verification gates remain open." Any build in section 3 needs the owner's
  explicit go.

So the owner's "the robot drives itself to the noise" cannot be filmed
truthfully this weekend. This plan films what is real and labels the rest.

## 3. Capability table

| Beat | What exists today | How to trigger | Evidence | Gap | Honest way to film it now |
|---|---|---|---|---|---|
| Drive up and down rows | Run tab (uncertainty, go/slow/stop word), Sense tab (left, center, right LiDAR lanes), pose and health streamed to `apps/ios/receiver.py` | Pair, choose Brain, Start capture on Run; push the cart | COMPUTED in simulator only; one older-build capture PROVED on the phone (TRUTH.md line 15) | No motors (`firmware/arduino/README.md` line 24, `python/controller/README.md` line 27). Lanes and ground rejection UNTESTED | A person pushes. Caption "Pushed by hand. No motors." Show the Sense and Run screen recordings |
| Hear a noise | (a) Laptop mic energy trigger in the 1.5 to 6 kHz band inside `python/controller/run.py`; bench tool `try_mic.py`. (b) Listen tab "Record ambient", 21 class classifier `pest-sound-m3` | (a) Controller live run prints `state=TRIGGERED`. (b) Tap Record ambient (10 s) | (a) UNTESTED (TRUTH.md line 27). (b) Classifier COMPUTED on public recordings; real mic capture UNTESTED (TRUTH.md line 13) | Listen is a manual tap, not automatic. The trigger is energy only, never a species | Film both. Label the trigger "energy, not a species". Shorten the 10 s capture in the edit and say so on screen |
| Stop | Controller state machine: SEARCH to TRIGGERED, Mega command stays HOLD | Automatic on trigger | SYNTHETIC tests pass; live UNTESTED | No motors to stop; the Mega ignores the token (`docs/INTERFACES.md` line 113). LEDs would show HOLD in SEARCH too, so they add no stop cue | The laptop line flips to TRIGGERED; the pusher stops. Caption says a person stopped it |
| Go to the noise | Nothing | None | Not implemented | No bearing source (`python/controller/README.md` line 108, `docs/INTERFACES.md` line 238); no motors | A person walks the cart to the speaker. Caption "No direction finding yet." The laptop stays TRIGGERED and says why |
| Notify the other phone or the laptop | Listen "Share audio" (iOS share sheet) sends `capture.wav`, `capture.json`, `diagnostic.json`. Laptop writes `<run_id>.jsonl` (receiver) and `controller-*.jsonl` (controller) | Tap Share audio, AirDrop to the 16 Pro | Share path UNTESTED on the phone. Receiver writing a run file COMPUTED in simulator (TRUTH.md line 9) | The class name is in no shared file: `diagnostic.json` holds the older binary score (`AudioBench.swift` line 304); no Listen record type exists (`Models.swift` lines 71 to 80) | Caption "The recording and its metadata go to the second phone by AirDrop. The laptop keeps the run log." Never say "the detection was sent" |

### Smallest builds that would make a beat real

| Build | Owner | Make it real before freeze? | Exit check |
|---|---|---|---|
| B1. Listen result streamed to the laptop as an `event` record named `listen_result` | Aritro | Only if the owner authorizes it by 10:30 and the exit check passes by 12:30; otherwise drop it | A new UI test drives `--classify-file` on a committed fixture with the real receiver and finds an `event` record named `listen_result` in the run file; the 44 UI tests still pass (`apps/ios/ui-checks/README.md`); signed install; gate G3 below |
| B2. Mega decision lights, boot HOLD, watchdog | Aarush | Already a WORKING_TODO item; does not add a stop cue to this video | `.venv/bin/python python/controller/contract_check.py --port DEVICE` passes and a person sees the LEDs |
| B3. Bearing source or motor base | none | No. Not buildable and testable by 22:00. The wheeled-base borrow is UNCONFIRMED (`docs/FINAL-IDEA.md` line 113) | n/a |

## 4. Shot list, 2:00 cut (the deliverable)

Sources: BR = Brain phone screen recording (Control Center, microphone off).
LP = laptop screen recording. A = tripod wide camera (a teammate's own phone).
B = handheld close camera (a teammate's own phone). Narration is voiceover
recorded after the shoot, so nobody talks on set (speech can fire the trigger).

| Time | On screen | Caption | Spoken line (voiceover) | Source | Label that must appear |
|---|---|---|---|---|---|
| 0:00 to 0:06 | Wide of the lawn, cones, cart at row start | "BiteCount Auto: OpenRover. Armory west lawn, UIUC. Filmed Sat Nov 14, 2026." | "This is OpenRover: an iPhone on a pushed cart, listening between rows." | A | "Prototype. Cart pushed by hand." |
| 0:06 to 0:14 | Laptop QR, phone scans it, Run pill "Laptop connected" | "The phone pairs with the laptop by scanning a code." | "It pairs with the laptop, which keeps the record of every run." | BR, LP | "Set up before the run" |
| 0:14 to 0:40 | Pusher walks aisle 1, turns, walks aisle 2; cut to Sense lanes seeing cones and Run uncertainty | "Apple ARKit and GPS track the phone. LiDAR sees the cones." | "We push it up and down the rows. It tracks where it is, says how unsure it is, and sees the row markers." | A, BR | "Pushed by hand. No motors." and "Uncertainty is the phone's estimate, not a measured error." |
| 0:40 to 0:48 | Hand covers the phone camera; Run shows the fault and the guidance word; laptop line shows HOLD | "We cover the camera on purpose." | "When we blind a sensor, the phone stops trusting it and the laptop holds." | B, BR, LP | "Deliberate fault." Gated: if it fails the dry run, give these 8 s to the row shot |
| 0:48 to 0:56 | Teammate presses play; speaker at the station | "A recorded cricket call, public CC0 recording, from a speaker." | "A teammate plays a recorded cricket call at the end of the row." | B | "RECORDED CLIP" |
| 0:56 to 1:06 | Laptop line flips to `state=TRIGGERED mega=HOLD`; pusher stops | "The laptop mic hears energy in the insect band and holds. A person stops the cart." | "The laptop hears something in the insect band and holds. We stop." | LP, A | "Energy trigger, not a species call. UNTESTED prototype." |
| 1:06 to 1:26 | Listen tab, Record ambient, result card (class with "Experimental" pill, or "No call") | "The phone records 10 s and classifies it on the device." | Confident: "On the phone, the classifier says cricket." No call: "It is not confident, so it names nothing. That is the designed answer." | BR | "Edited: 10 s capture shortened." and "Classifier tested on public recordings only. Field performance UNMEASURED." |
| 1:26 to 1:42 | Pusher walks the cart to the speaker; laptop still TRIGGERED | "No direction finding yet. A person walks the cart to the sound." | "It cannot find the direction yet, so we walk it there. The laptop stays triggered and does not invent one." | A, LP | "Pushed by hand." |
| 1:42 to 1:54 | Share audio, AirDrop to the 16 Pro at the station; the 16 Pro shows the files; laptop shows the run folder | "The recording goes to the second phone. The laptop keeps the run log." | "The recording goes to the second phone, and the laptop keeps the log." | BR, B, LP | none beyond the caption |
| 1:54 to 2:00 | End card, team names, repo link | "Prototype. Not a pest diagnosis. Not a treatment decision." | "Hear it, stop, check it, log it. Thank you." | edit | the caption is the label |

Hard cap 2:00. If over, trim the row shot, never a label.

### Optional extra shots for a longer cut (up to 3:00, only if the 2:00 cut is uploaded first)

| Length | Shot | Source | Label |
|---|---|---|---|
| 15 s | The same lawn in the simulation with the recorded gate ledger | `web/sim` screen recording | "SYNTHETIC replay, illustrative course, not a field result" |
| 10 s | Controller `--simulate` run reaching APPROACH and ARRIVED on fake devices | LP | "SYNTHETIC run on fake devices. Shows planned logic. No treatment exists." |
| 10 s | A second take's Listen result (for example the No call take) | BR | "Another take, same setup" |
| 10 s | Stop capture, then "Explain with assistant" | BR | "Assistant on the phone UNMEASURED. It writes text only." |
| 15 s | Frozen held-out sequence 03 line from TRUTH.md: TREAT 0/36, coverage 0.734 (COMPUTED) | slide | "CitrusFarm replay, held out, COMPUTED" |

## 5. Site plan: Armory west lawn

The lawn is ASSUMED until the owner confirms it: OSM grass way 1442948307,
the Armory west lawn on Fourth Street (TRUTH.md line 109). Permission to use
it is unconfirmed (`web/sim/README.md`). The simulation's course is 4 rows of
20 m, 5 m apart; our filmed course is smaller, so never show them as the same.

Layout (all DESIGN, measured with the tape measure on the day):

```
        north
 L1   L2   L3          cone lines, 12 m long, cones every 3 m (5 per line)
 o    o    o           aisle width 2.5 m between lines
 o    o    o           cart runs north in aisle 1 (L1 to L2),
 o    o    o           turns at the north end, runs south in aisle 2 (L2 to L3)
 o    o    o
 o    o    o
            S          sound station S: 3 m past the south end of L3, 2 m east
 A                     camera A: tripod 4 m south of L1, about 1.5 m high, facing north
```

- On grass use cones or flags, not tape. Tape only on pavement.
- Speaker at S on the ground or a stool, about 0.5 m up, pointing at aisle 2.
- The 16 Pro stands on a tripod at S (Anchor role only if it has the app).
- Camera B walks behind the pusher and frames hands, phone and laptop.
- Keep at least 5 m from Fourth Street and the sidewalk (traffic noise and
  bystanders). Check tree canopy over the course: the aerial shows canopy on
  parts of this lawn, and GPS under trees is worse.

## 6. The sound source

- Recorded playback from a Bluetooth speaker driven by a teammate's own phone.
  Never pair the speaker to the Brain phone: Listen refuses any external audio
  route (`AudioBench.swift` line 93).
- First choice: cricket. Precision when the app answers 0.979 on held-out
  public recordings, 377 windows answered (COMPUTED, model card). Its energy
  should sit inside the laptop trigger band of 1.5 to 6 kHz (ASSUMED for field
  crickets; confirm with `try_mic.py` at the bench).
- Backup: cicada, precision when answering 0.976, 678 windows answered
  (COMPUTED). Do not use katydid (0.921, COMPUTED) or any class marked below
  0.95 precision: modulated band noise is often called katydid.
- Clip: the CC0 iNaturalist cricket observation 310379520 listed in
  `apps/ios/pest-sound-checks/fixtures/NOTICE.md`. Download the original from
  that page and loop it. It is a held-out test recording, so a correct name on
  playback is a demo, not a new measurement.
- On screen and in the description it is always "a recorded clip played from a
  speaker". Credit the source in the description.

What "No call" looks like: the card says "No call" and one reason line, for
example "Not confident enough.", "Too quiet. Try again." or "Capture not clean.
Try again." Why that is fine on camera: the model names a class only above its
frozen threshold 0.69 (COMPUTED on validation), and even on clean held-out
public recordings it answers on 0.766 of windows (COMPUTED). A speaker in open
air is farther from its training audio. Refusing to guess is the designed safe
behavior, so we keep the take and caption it. If it names a wrong class, we
also keep it and say what it said.

Take log (Ansh keeps it): for every take, the time, the distance from phone
to speaker, and what Listen said. The video description states the count, for
example "Listen named cricket in N of M takes", so we never cherry-pick
silently.

## 7. Equipment and setup

| Item | Role and notes | Charge or bring |
|---|---|---|
| iPhone 17 Pro Max | Brain, on the cart, portrait. Default because it is the only handset with a signed OpenRover install and launch on record. The printed mount is sized for the 16 Pro (`hardware/prints/phone_mount.scad` line 15), so use a clamp | 100 percent, power bank |
| iPhone 16 Pro | Station phone on a tripod at S: AirDrop receiver. Anchor role and UWB only if the app installs on it and UWB passes its own check | 100 percent |
| MacBook on the cart | Receiver, controller, Mega USB, microphone trigger, run logs | 100 percent, charger in the bag |
| Mega 2560 plus HC-SR04 | Required by the controller's `--port`; current sketch only streams sonar and heartbeat | USB-B cable long enough to reach the laptop |
| Bluetooth speaker plus a teammate's phone | Plays the clip | charged |
| Hotspot phone (a teammate's own) | Network for both iPhones and the laptop | charged, plugged into a power bank |
| Two filming phones, two tripods, phone clamp | Cameras A and B | charged, free storage |
| Cones or flags (15), tape measure, zip ties, gaffer tape | Course and cable management | |

Laptop setup, from the repo root (commands from the repo docs):

```bash
.venv/bin/python -m pip install sounddevice        # into the repo venv only
ipconfig getifaddr en0                              # laptop address on the hotspot
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765 --advertise-host <laptop address>)
```

Start the receiver from `apps/ios` so its `./pocketnav-runs` matches the
controller's default receiver folder. On a phone hotspot the receiver may print
an address the phone cannot reach; `--advertise-host` fixes the QR code.
Campus Wi-Fi likely isolates clients (ASSUMED), so use the hotspot.

Pairing: on the Brain, Tools, "Scan laptop code", confirm. Pairing is refused
while recording, so pair first. Choose Brain on Run, then Start capture. The
receiver prints the run id; copy it.

Mega and controller (Aarush uploads, Aneesh runs):

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli upload -p /dev/cu.usbserial-XXXX --fqbn arduino:avr:mega firmware/arduino/mega_sonar
.venv/bin/python python/controller/run.py --port /dev/cu.usbmodem1101 --run-id <brain run id>
```

Use the port name that `board list` shows. No `--demo-gate`, no
`--bearing-file`, no `--enable-drive`: the controller can then never reach
ARRIVED and never sends TREAT. Every live line it prints starts with UNTESTED.
Each Start tap makes a new run id, so restart the controller after it. Grant
the terminal microphone permission in System Settings, or the input is silence
and the controller holds forever. Close the Arduino Serial Monitor first.

Bench tool without the Mega: `.venv/bin/python python/controller/try_mic.py --seconds 20`.

Optional UWB relay, only if the 16 Pro runs the app as Anchor:
`(cd python/push && ../../.venv/bin/python uwb/token_relay.py --port 8766)`.

Screen recordings: Brain via Control Center with the microphone off; laptop
via macOS screen recording; terminal font large enough to read on video.

## 8. Roles (one owner per task)

| Person | Owns |
|---|---|
| Aritro (software) | Signed install on the Brain, on-phone gates G1 to G4, pairing, the Brain during takes, the edit and captions, the voiceover, B1 if authorized |
| Aneesh (software) | Laptop: sounddevice, receiver, controller, `try_mic.py` bench (G5), clip download and speaker test, laptop screen recording, fallback D footage, upload and the iKompete form |
| Aarush (hardware) | Mega upload and live controller check (G6), cart build, phone clamp, Mega and sensor mounting, cable runs, power; pushes the cart on camera |
| Ansh (hardware) | Lawn scouting and permission, course layout and measuring, speaker station, the take log, camera A and B |

## 9. Schedule, Sat 09:55 to Sun 13:00

Clock times are DESIGN. Sunset in Champaign is about 16:40 (ASSUMED; check a
weather app), so outdoor light ends near 16:15.

| When | What | Owner | Gate |
|---|---|---|---|
| 09:55 to 10:30 | Owner answers the open questions (section 13) | Aritro | |
| 10:00 to 12:00 | G1: build, `python3 apps/ios/check_packaging.py /absolute/path/PocketNav.app`, signed install, launch on the Brain | Aritro | |
| 10:00 to 12:00 | G5: `try_mic.py` with the speaker at 1, 2 and 4 m; note where it fires and whether talking fires it | Aneesh | |
| 10:00 to 12:00 | G6: Mega upload; controller live run reaches SEARCH, then TRIGGERED on the clip | Aarush | |
| 10:00 to 12:00 | Scout the lawn, ask permission, pack the kit, charge everything | Ansh | |
| 12:00 to 12:30 | G2 to G4 on the phone (below) | Aritro | |
| 12:30 | GATE 1: G1 to G3 pass, go to the dry run; G1 fails, Plan D only and keep trying the install | all | go or no-go |
| 12:30 to 13:30 | Indoor dry run of the whole shot list, filmed. This footage is Plan C | all | |
| 13:30 | GATE 2: G6 passes, Plan A; else Plan B. Rain or no permission, Plan C | Aritro | go or no-go |
| 13:45 to 14:15 | Travel, lay out the course, network check | Ansh | |
| 14:15 to 16:15 | Shoot: at least 3 full takes, then pickups for each shot | all | |
| 16:30 | GATE 3: one usable take of every shot? If not, Sunday 08:00 to 09:30 reshoot | Aritro | go or no-go |
| 17:00 to 20:00 | Edit the 2:00 cut, captions, voiceover | Aritro | |
| 20:00 | GATE 4: Aneesh checks every caption against section 11 and TRUTH.md | Aneesh | blocks upload |
| 20:30 to 21:00 | Upload unlisted; test the link logged out | Aneesh | |
| 22:00 | Feature freeze: no app or firmware builds after this | all | |
| Sun 08:00 to 10:30 | Reshoot and re-edit only if GATE 3 failed; optional longer cut | Aritro | |
| Sun 11:00 | Internal submit with the video link | Aneesh | |
| Sun 12:00 | iKompete deadline | Aneesh | |
| Sun 12:00 to 13:00 | Buffer, stage setup | all | |

On-phone checks, all UNTESTED today:

- G1. The assembled build installs and launches on the Brain.
- G2. The camera scan of the laptop code pairs; Run shows "Laptop connected";
  the receiver writes a run file.
- G3. Record ambient with the speaker at 2 m gives a result card (a class or
  No call), and Share audio reaches the 16 Pro by AirDrop. Also try Record
  ambient while Run capture is on; if it fails, the shoot order becomes Stop
  capture, then Listen, and the laptop line will show HOLD for stale pose.
- G4. Sense lanes show a cone at a taped 1 m and 2 m; covering the camera
  changes the Run guidance (needed for the 0:40 shot only).

## 10. Fallback ladder

The owner's top rung, the cart driving itself, is not available (section 2).
Every rung below is pushed by hand.

| Plan | What is live | Video must carry |
|---|---|---|
| A | Outdoors at the Armory: Brain live, receiver, controller with the Mega, laptop trigger, Listen, AirDrop | "Pushed by hand. No motors." "Recorded clip." "UNTESTED prototype." |
| B | Outdoors: Brain live, receiver, `try_mic.py` lines instead of the controller (no Mega). No HOLD line, so the stop caption says "the laptop heard a trigger; a person stops" | Same as A, plus "Laptop trigger shown with the bench tool" |
| C | Indoors (the dry run footage or a hallway), same pieces as A or B | "Indoor rehearsal, not the Armory." GPS indoors is poor; say so if it shows |
| D | `web/sim` Armory replay, `run.py --simulate`, and Listen in the iOS simulator on a file (`--classify-file`) | "SYNTHETIC replay." "SYNTHETIC run on fake devices." "FILE input in the simulator, not a microphone." |

D commands: `.venv/bin/python python/controller/run.py --simulate --seconds 20`;
`(cd server/app && ../../.venv/bin/python server.py --https --port 8000)` and
open `/sim/` (the static site links there; check it loads before relying on it).
Simulator launch arguments are in `docs/verification/OPENROVER-PORT.md`.

Never mix rungs inside one shot without its label. A replay is a replay; a
clip is introduced as recorded.

## 11. What we say and what we never say

| Say | Never say |
|---|---|
| "a cart we push by hand" | "autonomous", "self-driving", "the robot drove to the pest" |
| "the laptop heard energy in the insect band" | "the robot heard a pest" or any species from the trigger |
| "a recorded cricket call from a speaker" | "a real cricket", "in the field" |
| "the phone's classifier said cricket" or "said No call" | "detected an infestation", "confirmed a pest" |
| "tested on public recordings; field performance UNMEASURED" | any accuracy number without its label and n |
| "the recording goes to the second phone; the laptop keeps the log" | "it sent the detection", "it alerted the farmer" |
| "we walk it to the sound; direction finding is not built" | "it located the sound", "it navigated to the sound" |
| "prototype; it holds when unsure" | "safe", "certified", "ready for farms" |
| "position uncertainty is the phone's estimate" | "accurate to N cm" |
| nothing about treatment | "TREAT", "spray", "authorized to treat" on live footage |

If an accuracy number is needed, use only: "On held-out public recordings,
when it names a class it is right 0.959 of the time (COMPUTED, 4812 windows).
Field performance is UNMEASURED." Cut features stay cut: no PocketGuard or
person tracking, no one-tap ordering, no rootworm story.

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| The build will not install or launch (a launch rejection happened before) | Start G1 at 10:00; Plan C or D if still blocked at 12:30 |
| Listen and the AR capture conflict on the phone | G3 tests both orders; fall back to Stop capture, then Listen, captioned |
| Listen says No call or a wrong class | Keep it, caption it, log it; never retake only to get "cricket" without stating the count |
| Trigger fires on talking, traffic or wind | Silent set, voiceover later, 5 m from the road, wind screen on the laptop mic; G5 finds the distance |
| Trigger never fires at the station distance | Move S closer or raise the volume below clipping; G5 sets the distance |
| Mega or controller fails live | Plan B with `try_mic.py` |
| Hotspot or pairing fails | Pair before the run, `--advertise-host`, keep the hotspot phone charged |
| Rain, cold, or no lawn permission | Plan C footage from the 12:30 dry run; Sunday 08:00 window |
| Glare makes screens unreadable | Use screen recordings for every screen, cameras only for context |
| Battery or heat on the Brain (UNMEASURED) | Full charge, power bank between takes, shade between takes |
| An overclaim slips into the edit | GATE 4 check against section 11 by someone who did not edit |
| Bystanders in frame | Frame them out or blur; ask before filming anyone |
| Upload processing is slow | Upload by 21:00 Saturday, test the unlisted link logged out |

## 13. Open questions for the owner (default assumed in brackets)

1. Which lawn, and do we need permission? [Armory west lawn, OSM way 1442948307; Ansh asks on site.]
2. Does "all the hardware" include a motor base? [No. The repo says no motors and the borrow is UNCONFIRMED.]
3. Brain phone: 17 Pro Max with a clamp, or 16 Pro in the printed mount? [17 Pro Max, because it has the only install on record.]
4. Authorize B1 (Listen result to the laptop) as a scope addition? [No; film AirDrop instead.]
5. Keep the 8 s camera-cover shot in the 2:00 cut? [Yes, if G4 passes.]
6. Shoot Saturday 14:15 to 16:15, Sunday morning only as a reshoot? [Yes.]
7. Voiceover after the shoot, and who narrates? [Voiceover; Aritro.]
8. YouTube or MediaSpace for the unlisted link? [YouTube.]
9. Make the longer cut? [Only after the 2:00 cut is uploaded.]
10. Sound class? [Cricket, cicada as backup.]
11. Run the 16 Pro as Anchor with UWB? [No; AirDrop receiver only unless UWB passes its own check.]

## 14. Pre-flight checklist (tick at the lawn)

- [ ] All phones, laptop, speaker and hotspot phone charged; power bank packed
- [ ] No Bluetooth audio paired to the Brain
- [ ] Hotspot on; both iPhones and the laptop joined
- [ ] Receiver started from `apps/ios` with `--advertise-host`
- [ ] Brain paired by QR; Run shows "Laptop connected"; role Brain
- [ ] Mega connected; Serial Monitor closed; controller started with the new run id
- [ ] Terminal microphone permission granted; controller prints SEARCH
- [ ] Course measured: lines 12 m, aisles 2.5 m, station S placed
- [ ] Speaker test at S: `try_mic.py` fires, then silence
- [ ] Screen recordings on (Brain, microphone off; laptop)
- [ ] Cameras A and B rolling; take number said by slate card, not voice
- [ ] Take log ready
- [ ] Silent set during takes

## 15. How this relates to `docs/DEMO-SCRIPT.md`

`docs/DEMO-SCRIPT.md` is the older 5-minute indoor stage script. This plan
replaces it for the 2-minute video only. Superseded or cut from it: the
PocketGuard spray inhibit and person tracking (cut, TRUTH.md rule 9), the
one-tap order screen (cut), the cart that "drives" to a hotspot (no motors),
the jar and map pin blocks (not in this video), and its phone and team list.
Kept from it: introduce every clip as recorded, say limits out loud, and keep
a backup clip for every live element. The 5-minute talk needs its own refresh;
it can play this video as its 2-minute segment.
