<!-- This weekend execution plan replaces the deleted pre-reveal placeholder PLAN, not the teammate cleanup. Latest team deadlines in TRUTH.md take precedence. -->
# PLAN.md: BiteCount Auto weekend plan (condensed)

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026.
Automation track, Challenge 1 (localization). Finals Sun Nov 15,
1:00pm CT. Done-o-clock Sun Nov 15, 12:00pm CT: everything finished
by noon, the last hour is buffer only. Feature freeze Sat Nov 14,
10:00pm. No code changes, no new evals, no feature adds after
done-o-clock.

This is the condensed plan. The full plan, with per-person
checklists, the stress test, and the revised 5:00 demo flow, lives
in docs/BUILD-PLAN.md. The idea lives in docs/FINAL-IDEA.md.

One-liner: our robot treats only the trees that need it, and when a
sensor dies it knows whether it can still find them.

No em dashes or en dashes anywhere in this repo, by team rule.

## Current status

Current owner: root, consolidating existing reviewed work into main.
Next action and exit check: finish affected QA and independent review,
verify the remote main commit and actual CI outcome, then account for all
teammate commits before retiring checkpoint branches. No new features.

CitrusFarm is REQUIRED PRIMARY. Sequence 01 is tuning only; the frozen
independent replay is recorded in TRUTH.md and refuses all targets.
Wrong-target rate is n/a with no treatments. The existing diagnostic
5.0 m tolerance (DESIGN) stays frozen; a prospective cited tree-spacing
tolerance remains unresolved, with no held-out retuning.

Latest deadlines (DESIGN): Sunday 11:00am internal submission, 12:00pm
iKompete including the 2-minute unlisted video, 1:00pm showcase with a
5-minute talk, 2-minute video, and 3-minute QA. These supersede the older
schedule below. Aneesh is Technical Lead for hardware/software integration;
Aritro is Domain Lead for software/filter/gate; other assignments are open.
Mega decision LEDs, boot HOLD, watchdog HOLD, and the serial contract remain
pending hardware priorities. The explicit Brain/Anchor role fix has passed
native and unsigned-build review; physical install/ranging is UNTESTED.
Audio operating outputs abstain, echo proof is SYNTHETIC, and final sim QA
is open. Training runs on the Mac. See WORKING_TODO.md for active work.

## Historical Friday setup notes (superseded)

The notes and detailed schedule below are historical planning context,
not current blocker or pass evidence. Current TRUTH.md takes precedence.

Setup is in progress on the Mac checkout in parallel lanes: scored
gate fixes (no TREAT while GPS is quarantined, interval inflation,
GPS innovation check), iOS and firmware layout plus builds, app
integration and ports, onboarding plus search, and the simulation. What has actually
run here, with exit status, is recorded in
`docs/verification/SETUP-STATUS.md`; nothing below is a pass claim.

Known blockers, each with its unblocking input:

- Real-data evals: `datasets/citrusfarm/organizer_csv/` and
  `organizer_csv_03/` (convert per `datasets/DATASETS.md`), the
  wingbeat held-out data, and the forecaster raw data are absent.
  Organizer robot logs replace CitrusFarm when they arrive.
- ~~Map ingest test: needs the jar synth WAV fixtures in
  `python/jar/data/`.~~ Struck Fri Nov 13: the test now generates its
  own SYNTHETIC audio and runs in CI (needs `ffmpeg`).
- ~~Mega compile: install the AVR core.~~ Struck Fri Nov 13: the AVR
  core is reported installed; the Mega compile of
  `firmware/arduino/mega_sonar/` is recorded in SETUP-STATUS.md. No
  hardware result yet.
- ESP32-CAM upload: needs a 3.3 V FTDI adapter in hand.
- iOS install and on-phone ranging: need Xcode signing and both
  phones; the unsigned build of `apps/ios/` (UWB now linked) is a
  compile check only.
- ~~Integration E2E: needs the bridge rewire off the cut
  PocketGuard.~~ Struck Fri Nov 13: the runner is rewired and its
  isolation check runs in CI. It is DEMO and SYNTHETIC plumbing, not
  a gate result.
- Branch protection: needs the repo owner (team account has push,
  not admin). No rule is known to be applied.

New request, Fri Nov 13: a UIUC simulation in `web/sim/` (design
`docs/design/simulation.fig`), explicitly SYNTHETIC and separate from
the measured score. It does not displace the scored core and does
not move feature freeze.

## Roles (four people)

| Role | Person | Owns |
|---|---|---|
| DOMAIN LEAD | Aritro | Software, filter, gate, evaluation |
| TECHNICAL LEAD | Aneesh | Hardware/software link, Mega, sensors, camera board, serial bridge |
| UNASSIGNED | Aarush | Assignment pending |
| UNASSIGNED | Ansh | Assignment pending |

The full plan was written for three people; with four, the fourth
person owns the sim and the backup clips (BUILD-PLAN.md section 9,
item 8). If the team is two instead, HARDWARE merges into ARDUINO
after the 2:00pm Saturday gates.

## The scored core (read this first)

The entry is judged on the filter eval, not on breadth:

1. TREAT/HOLD/STOP gate on 95 percent error vs tolerance.
2. Wrong-target rate, the headline metric: fraction of TREAT
   decisions where the robot was actually off by more than the
   tolerance. Supporting metrics: treat rate, detection latency.
3. Fault injection on real runs: GPS out 10, 30, 60 s; wheel slip;
   IMU drift. CitrusFarm is required primary; sequence 01 is tuning only.
   Report held-out sequences against RTK ground truth.
4. Uncertainty calibration: coverage of the reported 95 percent
   interval against actual error.
5. Baselines: odometry alone, and naive fusion (trusts every
   sensor, no health monitor, no gate).

CUT, do not build: PocketGuard as a module (safety is one line);
one-tap ordering (the ledger is the output); the forecaster swap;
the rootworm story (the story is citrus). Local small models (Gemma
2B or Qwen) are stretch only, never on the critical path: train on
the Mac with MLX LoRA, inference only on the phone.

## Friday Nov 13, 10:30pm to 12:00am (venue closes midnight)

- 10:30-11:00: SOFTWARE starts the PocketNav first build on the
  Mac (apps/ios/PocketNav.xcodeproj), notes every error. ARDUINO copies
  organizer data to the repo (robot logs to
  python/pocketnav/data/organizer/; people data is NOT analyzed,
  PocketGuard is cut), answers the FTDI question in writing, does
  the parts check. HARDWARE gathers print hardware; starts
  printers 1 and 3 if on site; prints 6 ArUco markers.
- 11:00-11:15: SOFTWARE reads the organizer robot logs, writes
  NOTES.md (streams, schema, ground truth yes/no, calibration
  yes/no). ARDUINO texts Lily the borrow ask list (wheeled base,
  Pi 5, depth camera or 2D LiDAR, drivers plus battery plus
  cables), in that order, in-hand deadline Sat 2:00pm.
- 11:15-11:30: Gate code check (landed or not, in writing); smoke
  test on CitrusFarm if landed. Campus media ingest if photos or
  video exist (drop into web/map3d/incoming/, run ingest.py).
- 11:30-12:00: Charge both phones, laptop, power bank. If the
  PocketNav build is not green by 11:30pm, STOP, write down the
  exact error, continue Sat 8:30am. Sleep 12:00am to 7:30am.

## Saturday Nov 14, 8:00am to 10:00pm

- 8:00-8:30: Setup. Servers up (app 8000, dispatch 8001).
  Printers started (pre-print checklist each, first-layer watch).
  Organizer Sunday opening time confirmed with an organizer.
- 8:30-9:00: PocketNav build finished, installed on the 16 Pro,
  poses streaming to the laptop (receiver.py --selftest PASS).
  Mega plus HC-SR04 wired and pinging (JSON lines at 115200).
  Mealworm errand if needed (PetSmart, 2017 N Prospect).
- 9:00-10:00: UWB integration (apps/ios/uwb/UWBRanging.swift into the
  app on both phones; token relay on port 8766 reachable).
  ESP32-CAM flash (FTDI; no FTDI means the ESP32-CAM is CUT now,
  fall back to the Mac bridge on port 8002). Cart assembly.
- 10:00-10:45: UWB test per apps/ios/uwb/UWB-TEST.md. Pass or fail by
  the numbers. Kill cards 5 and 6 print only if it passed.
- 10:45-11:30: Acoustic test per apps/ios/acoustic/ACOUSTIC-TEST.md.
  Pass or fail by the numbers.
- 11:30-12:00: Gate code check. Eval inputs prepped (organizer
  CSVs first, CitrusFarm ready). ESP32-CAM AP join (SSID
  BiteCountAuto) on both phones and the laptop.
- 12:00-1:00: Outdoor block. Sun compass kill test in direct sun,
  GPS kill under open sky, outdoor cart drive clip. Lunch during
  this block. Mega patch (mirror sonar JSON to Serial1).
- 1:00-1:30: Small-model decision point: MLX LoRA launched in the
  background only if data plus script are ready on the Mac;
  otherwise CUT, no discussion. UART link wired (Mega TX1 through
  the divider to ESP32-CAM GPIO13); /api/sonar live.
- 1:30-3:30: EVAL BLOCK, protected, do not interrupt. Gate
  verification, fault injection runs, baselines, calibration
  report, results table written to a file. Filter sigma note: use
  vio_step_sigma_m 0.15 m for wheel odometry on CitrusFarm. Sonar
  tape test and ESP32-CAM bring-up tests run in parallel.
- 2:00pm: CUT DECISIONS (sonar tape check, ESP32-CAM AP, borrowed
  base in hand). See the cut rules below.
- 3:30-5:00: Live rehearsal block, all roles. Cart drive to the
  worst pin, three full runs. Judge-picks-the-kill rehearsal
  (each kill card). Listening demo end to end on the real phones.
- 5:00-6:00: Backup clips, each under 60 s, each tested playing:
  jar count, map orbit, cart drive with kill, UWB moment (if
  passed), eval screen recording. SIM/CLIPS owns this block.
- 6:00pm: CUT DECISIONS (sim, borrowed base drive check, acoustic
  homing, VLM, small-model export). See the cut rules below.
- 6:00-7:00: Dinner. No work.
- 7:00-8:30: Slides plus demo script rewrite from the revised
  5:00 flow. Eval numbers on the slides. Honesty slide updated.
  PITCH.md updated to the new one-liner.
- 8:30-10:00: Timed rehearsals, full 5 minutes, two runs minimum,
  three if clean. Fix only what breaks; no new features.
- 10:00pm: FEATURE FREEZE. Charge everything. Sleep by 11:00pm.

## Sunday Nov 15, 8:00am to 12:00pm (done-o-clock noon, finals 1:00pm)

- 8:00-9:00: Fresh ingest (re-run ingest.py; the Friday file is
  over 24 hours old and the loader will refuse it). E2E green.
  Frame origin match confirmed. Dispatch queue correct. Gate
  quick re-verification (smoke test only). Hardware check.
- 9:00-10:30: Three timed rehearsals of the 5-minute script, with
  the kill tests and the UWB moment, on the real phones.
- 10:30-11:30: Fix only what broke. Re-record a corrupt clip only.
  Slides final: no number changes after 11:30am. Print the
  honesty slide and PITCH.md.
- 11:30-12:00: DONE-O-CLOCK CHECKLIST, line by line, all green,
  in writing. Bag pack check. Phones at 100 percent.
- 12:00-1:00: BUFFER HOUR. Eat, rest, walk the course, test every
  clip plays on the presenting laptop, run the setup block from
  DEMO-SCRIPT.md, arrive early. NO code changes, NO new evals,
  NO feature adds.

## Cut rules with times

When the time hits, the decision is announced to the whole team
and there is no debate after. A cut item is not a failure; it is
a scope decision made on time.

| Time | Item | Rule | Fallback |
|---|---|---|---|
| Fri 11:30pm | PocketNav build | If not green, stop, write down the exact error, continue Sat 8:30am | Python-only demo path (bridge replay, eval tables, clips) |
| Fri 11:00pm | FTDI adapter | If no adapter in hand, the ESP32-CAM is cut tonight | Mac bridge (port 8002) plus phone hotspot |
| Sat 10:00am | PocketNav build, final | If still not green, the live cart drive is cut | Bridge replay plus eval tables plus recorded drive clip |
| Sat 12:00pm | Sun compass | Worse than 10 degrees, or no sun, or no magnet swing | Slide line plus logged dataset |
| Sat 1:30pm | Small model | MLX LoRA data plus script not ready on the Mac | Nothing; the demo loses nothing |
| Sat 2:00pm | Sonar | Tape check passes at all four distances or cut | Logged dataset and a slide line |
| Sat 2:00pm | ESP32-CAM | AP up with stream and sonar API both answering, or cut | Mac bridge plus phone hotspot |
| Sat 2:00pm | Borrowed base, in hand | Not in hand by 2:00pm, cut | Push cart, rehearsed as primary |
| Sat 6:00pm | Sim | Animating a real trajectory file by 6:00pm or cut | One static slide of the map with pins, 15 s |
| Sat 6:00pm | Borrowed base, drive check | Drives forward, stops, turns, five times in a row, or cut | Push cart; nobody mentions a borrowed base on stage |
| Sat 6:00pm | Acoustic homing | Joins only if ranging passed AND homing arrived 2 of 3 trials | Ranging only, no homing claim |
| Sat 6:00pm | VLM place recognition | Cut unless everything above is done | Nothing; the pitch does not mention it |
| Sat 6:00pm | Small model, export | CoreML export only if the fine-tune finished AND the demo does not need the time | Stays on the Mac as a follow-up |
| Sat 10:00pm | Feature freeze | Nothing new after this line | N/A |
| Sun 10:30am | Any live moment | Failed twice in rehearsal, it becomes a clip | A clean clip beats a flaky live demo |

## Done by noon Sunday: the definition

Eval (the scored core):

- [ ] Gate verified on organizer data (or CitrusFarm if organizer
      data lacks ground truth): TREAT/HOLD/STOP decisions checked
      against ground truth.
- [ ] Fault injection table complete: GPS out 10, 30, 60 s; wheel
      slip; IMU drift; wrong-target rate, treat rate, and
      detection latency per fault per baseline; on held-out
      sequences, scored vs RTK ground truth.
- [ ] Baselines run: odometry alone, naive fusion, same faults,
      same metric.
- [ ] Calibration reported: coverage of the reported uncertainty
      against actual error.
- [ ] Results table exists as a file; the numbers on the slides
      match the file exactly.

Live demo:

- [ ] Jars count live (infested counting, control zero) OR the
      backup clip is ready and tested.
- [ ] Map pins real (fresh ingest, badge reads REAL DATA, pins
      render, tap opens the detail panel with a photo) OR the
      demo file is honestly labeled DEMO DATA.
- [ ] Cart drives to the worst pin and arrives inside the 5 m pin
      circle, three rehearsals done.
- [ ] Judge-picks-the-kill works: at least one kill card rehearsed
      live, health monitor quarantines the dead source on screen.
- [ ] UWB moment works (if UWB passed Saturday) OR cards 5 and 6
      are not printed and UWB is not mentioned.
- [ ] Backup clips all recorded and tested playing: jar, map
      orbit, cart drive with kill, UWB moment (if passed), eval
      screen recording.

Systems:

- [ ] Fresh hotspots: ingest re-run Sunday morning, generatedAt
      fresh, e2e run 28 pass 0 fail.
- [ ] Frame origin matches: pocketnav origin equals the
      hotspots.json origin; one waypoint copied and accepted.
- [ ] Dispatch queue shows the fresh tasks in the right order.
- [ ] Servers start clean from cold: app on port 8000, dispatch
      on port 8001, wingbeat sidecar on port 8003, pose receiver
      on port 8765, token relay on port 8766 (if UWB is in),
      ESP32-CAM AP up (if in) or Mac bridge on port 8002.
- [ ] Slides final, frozen at 11:30am. No number changes after.
- [ ] Printed honesty slide and PITCH.md in the bag.

Hardware and power:

- [ ] Both phones at 100 percent. Laptop charged. Power bank
      charged. All chargers and cables in the bag.
- [ ] Cart complete: mounts secure, wires strain-relieved, boards
      powered, sonar reading live (if in).
- [ ] Props in the bag: tripod, cloth, tape measure, foil,
      cardboard, magnet, gnomon, jars, printed markers, kill
      cards.

## Critical path (for the wall)

1. Fri night: PocketNav build started. Organizer data inspected.
   FTDI answer written down.
2. Sat 8:30am: PocketNav build finished. Printers running.
   Mega pinging.
3. Sat 10:00am: UWB test decided. Acoustic test decided.
4. Sat 12:00pm: outdoor clips recorded. Gate code status known.
5. Sat 2:00pm: sonar and ESP32-CAM cut decisions made.
6. Sat 3:30pm: eval results table exists as a file.
7. Sat 6:00pm: sim, base, homing, VLM, small-model decisions made.
8. Sat 10:00pm: feature freeze. Slides drafted. Rehearsals done.
9. Sun 12:00pm: done-o-clock checklist all green.
10. Sun 1:00pm: finals.
