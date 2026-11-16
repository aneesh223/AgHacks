# BiteCount Auto: full implementation plan

CURRENT STATUS: read current TRUTH.md, AGENTS.md, and WORKING_TODO.md
first. The older fleet, stand-in dataset, schedule, and performance claims
below are historical where they conflict with that current evidence.
CitrusFarm is REQUIRED PRIMARY; sequence 01 is tuning only. Existing
5.0 m diagnostic settings (DESIGN) remain frozen; a prospective cited
tree-spacing tolerance is pending, with no held-out retuning. The measured
replay refuses all targets and the activity operating policy abstains.
DESIGN phone target is iPhone 16 Pro; current user handset is iPhone 17 Pro
Max with a reported second 17 Pro to verify. Explicit Brain/cart and
Anchor/fixed roles passed native and unsigned-build review; physical
operation is UNTESTED. Training is on the Mac. Current deadlines, owners,
LED/boot-HOLD/watchdog priorities, provenance limits, and remote main/CI
proof belong in TRUTH.md. No new features until consolidation completes.

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation, Robotics and Intelligent Machines track, Challenge 1
(localization) CONFIRMED Fri Nov 13, 10:09pm CT.
Finals Sun Nov 15, 1:00pm CT. Done-o-clock Sun Nov 15, 12:00pm CT:
everything finished by noon, the last hour is buffer only.

One-liner (current, adopted Fri Nov 13, 10:20pm CT): our robot treats
only the trees that need it, and when a sensor dies it knows whether
it can still find them.

No em dashes in this file, by team rule. Labels: PROVED means
measured on cited public data, a cited paper, a supplier page, or
our own run on ground truth. COMPUTED means derived from PROVED
inputs by code in this repo. DESIGN means the team's stated
operating choice. ASSUMED means a stated assumption with a value
and a reason. SYNTHETIC means generated data, never a measurement.
UNTESTED means specified but not yet run on hardware.

## The scored core (read this first, it changed Friday night)

A friend's stress test, adopted by the user Fri Nov 13, 10:20pm CT,
moved the scored core. The entry is now judged on the filter eval,
not on the breadth of the system. Everything in this plan serves
the eval first and the live demo second.

The scored work, in order:

1. TREAT/HOLD/STOP gate, on 95% error vs tolerance. The filter
   (GPS plus odometry plus IMU, with quarantine) reports a pose
   and a 95% error bound. The gate compares that bound against
   the treatment tolerance: TREAT when the bound is inside
   tolerance, HOLD when uncertain (wait, re-localize, do not
   treat), STOP and fall back when lost (do not treat at all;
   fall back to a safe behavior). The gate is what turns a
   localization number into a farm decision.
2. Wrong-target rate metric, the headline. Definition: a TREAT
   decision counts as wrong-target when the robot's actual
   position is off by more than the tolerance (settled Nov 13,
   10:24pm CT). The rate is the fraction of TREAT decisions that
   are wrong-target, measured against ground truth. Supporting
   metrics: treat rate (fraction of targets treated) and
   detection latency (time from fault onset to quarantine).
   Verify all three against ground truth before quoting them
   anywhere; the exact tolerance value comes from the gate plus
   metrics code.
3. Fault injection harness. GPS out for 10, 30, and 60 s; wheel
   slip; IMU drift. Run on organizer data FIRST: it is the
   primary eval data. CitrusFarm seq 01 (MEASURED RTK ground
   truth) is the stand-in and cross-check, and becomes primary
   only if the organizer data has no ground truth. Faults are
   injected on real runs and scored vs RTK ground truth on
   held-out sequences (never the sequences used for tuning). The
   harness is the Challenge 1 prompt turned into a test suite:
   one sensing source degrades, what does the gate do.
4. Uncertainty calibration reporting. Does the reported
   uncertainty match the actual error? Report coverage: what
   fraction of true positions fall inside the reported interval.
   A filter that says it is confident and is wrong is worse than
   a filter that says it is unsure.
5. Baselines. Odometry alone, and naive fusion (trusts every
   sensor, no health monitor, no gate). The gate must beat both
   on wrong-target rate under faults, or the eval says so
   honestly.

What is CUT by this restructure (do not build these):

- PocketGuard as a build module. No PocketGuard iOS build, no
  tracker work on organizer people data, no SSM measurements, no
  caution ring fix, no inhibit rehearsal, no occlusion rehearsal.
  Safety is one line on the honesty slide (see the demo flow
  below). The spray was always a logged handoff with no liquid;
  nothing about the safety story changes except that the live
  inhibit moment is gone.
- One-tap ordering build-out. The dispatch queue and the ledger
  stay (the mission needs a queue and a receipt). The order
  cards, the savings tab, and the order moment in the demo are
  cut. Do not show the savings tab; with zero treat tasks it
  reports 100 percent saved, which is an artifact, not a result.
- Forecaster swap. It was already optional research context. It
  is now cut outright.
- Rootworm story. The pitch no longer leads with corn rootworm
  economics. The story is citrus trees and the eval data is a
  citrus farm robot. Do not quote the $3B rootworm numbers on
  stage; they belong to a cut story.

What is KEPT:

- Live cart with UWB and live kills as live proof, not just a
  clip. Judge-picks-the-kill stays. The cart drive stays live.
- Phone listening as the target-list generator. Jars, map, queue:
  the ear decides which trees need treatment.
- iPhone apps for the live demo. PocketNav on the 16 Pro (the
  brain). The 17 is the UWB anchor and acoustic partner on the
  tripod.
- The CitrusFarm and AGHRI evidence stays on slides where it
  supports the eval story. AGHRI is now background only (it was
  the PocketGuard eval); do not spend Saturday on it.

Local small models (Gemma 2B or Qwen): stretch only, never on the
critical path. The honest facts: training happens on the Mac with
MLX LoRA, NOT on the phone. iOS has no training frameworks and the
phone does not have the RAM to train a 2B model. The phone runs
inference only, via a CoreML export, and even that is a stretch:
a 2B model needs quantization and a latency check on the real
phone before anyone claims it runs on device. If the fine-tune
does not land, the demo loses nothing. Likely job: offline place
recognition (settled Nov 13, 10:24pm CT as the likely job, not
yet confirmed). Do not let it eat a minute of eval time.

Rules note: the filter was written this weekend in the repo
during the hackathon, so the pre-built-projects rule is satisfied
and no rewrite is needed (settled Nov 13, 10:24pm CT).

## Venue hours and sleep (PROVED from the official agenda, plus one assumption)

- Friday: facility closes midnight. The team leaves by 12:00am.
- Saturday: 8:00am to 10:00pm at the venue.
- Sunday: finals 1:00pm. Venue opening time Sunday is ASSUMED
  8:00am; verify with an organizer on Saturday.
- Sleep Friday: 12:00am to 7:30am (7.5 hours). Sleep Saturday:
  11:00pm to 7:00am (8 hours). Sleep is in the plan, not a
  suggestion. A tired team ships bugs at 1am and debugs them at
  8am; a rested team ships once.

## Roles

| Role | Person | Owns |
|---|---|---|
| SOFTWARE | Aritro | Apps, servers, integration, gate verification, eval runs, slides, demo, rehearsal |
| ARDUINO | Friend | Mega, sonar, ESP32-CAM, the phone-to-Arduino link, UWB and acoustic test support |
| HARDWARE | Friend | Cart build, mounts, brackets, wiring, tape course, 3D prints, props, jars |

If the team is two people instead of three, HARDWARE merges into
ARDUINO after the Arduino critical path clears (ESP32-CAM and
sonar gates at 2:00pm Saturday). The print queue still runs; it
is mostly unattended once started.

## 1. Hour-by-hour schedule, Friday 10:30pm to Sunday 12:00pm

DONE means the evidence exists (a file, a log, a passing test, a
number written down), not that someone tried.

### Friday Nov 13, 10:30pm to 12:00am (90 minutes, venue closes midnight)

| Time | SOFTWARE (Aritro) | ARDUINO | HARDWARE | DONE looks like |
|---|---|---|---|---|
| 10:30-11:00 | PocketNav first build on the Mac. Open `ios/PocketNav.xcodeproj`, build, note every error. `BUILD.md` flags the 7 least-certain API names with fallbacks. | Copy organizer data to the repo (robot logs to `python/pocketnav/data/organizer/`, people data to `build/pocketguard/python/data/organizer/`). Do not work on the only copy. FTDI check: is there an FTDI adapter in hand, yes or no, in writing. Parts check: divider resistors (1.8k/3.3k or 1k/2k), 470 uF cap, 5V supply 1A or better, data USB cable (not charge-only), CH340 driver installed on the Mac. | Gather print hardware per PRINT-LIST (M3/M4 screws, nuts, washers, zip ties small x20 and large x6, 2 mm metal pin for the gnomon, foam tape, tools). If the printers are on site, start Printer 1 (phone mount) and Printer 3 (gnomon) after the pre-print checklist, and watch the first two layers. Print ArUco markers from `ios/markers/markers.html`, 6 markers, cut them out. | Build errors listed or build green. Organizer data copied. FTDI answer written down. Printers running or hardware gathered. |
| 11:00-11:15 | Read the organizer robot logs. Write `python/pocketnav/data/organizer/NOTES.md`: what streams exist, what is the schema, is there ground truth, is there calibration. Decide in writing: ground truth yes or no, calibration yes or no.
   Organizer data is the primary eval data; if it has no ground
   truth, CitrusFarm becomes primary and the slides say so. | Text Lily with the ask list (wheeled base, Pi 5, depth camera or 2D LiDAR, drivers plus battery plus cables), in that order. In-hand deadline Saturday 2:00pm. | Continue prints or prep. | NOTES.md written, GT decision in writing. Lily texted. |
| 11:15-11:30 | Gate code check: has the gate plus metrics agent delivered? If yes, smoke test: does it run on CitrusFarm? If no, note it for Saturday 11:30am. Campus media ingest if Aritro's photos/videos/audio exist: drop into `web/map3d/incoming/`, run `python3 ingest.py`, read the report. If no media exists yet, defer to Saturday. | Help ingest or prep the Mega wiring (no power yet, just lay out wires per the mega-sonar README diagram). | Pack the bag for Saturday (tripod, cart parts, jars, cloth, tape measure, markers, laptop, phones, chargers). | Gate status known. Ingest done or deferred in writing. Bag packed. |
| 11:30-12:00 | Charge both phones and the laptop. If the PocketNav build is not green by 11:30pm, STOP, write down the exact error, continue Saturday 8:30am. Do not debug past 11:30pm. | Charge the power bank. | Charge the spare battery if there is one. | Everything on chargers. Venue exit by midnight. Sleep. |

### Saturday Nov 14, 8:00am to 10:00pm (14 hours)

| Time | SOFTWARE (Aritro) | ARDUINO | HARDWARE | DONE looks like |
|---|---|---|---|---|
| 8:00-8:30 | Setup: start app server (port 8000, HTTPS) and dispatch server (port 8001). Re-run `bash server/integration-bridge/run_e2e.sh` (expect 28 pass, 0 fail). Confirm the venue opening time Sunday with an organizer. | Setup: lay out the Mega, ESP32-CAM, sonar, wires, resistors, FTDI adapter. | Start all three printers (pre-print checklist each: bed level, PLA loaded, nozzle clean, bed clean, first-layer watch on each printer before walking away). Print queue per PRINT-LIST. | Servers up, e2e green, printers running. |
| 8:30-9:00 | Finish the PocketNav build. Install on the 16 Pro. Run `python3 receiver.py --selftest` (expect PASS, 7 records), then the live app, confirm poses stream to the laptop. | Wire Mega plus HC-SR04 (TRIG digital 9, ECHO digital 10, 5V, GND). Upload `mega_sonar.ino`. Serial Monitor at 115200 shows one JSON line per 100 ms plus a 1 Hz heartbeat. | Mealworm errand: PetSmart (2017 N Prospect) if mealworms were not bought Friday. Skip if already in hand. Buy or prep two grain jars and a towel-lined quiet box. | PocketNav running on the phone, streaming. Mega pinging, JSON lines visible. |
| 9:00-10:00 | UWB app on both phones: integrate `ios/uwb/UWBRanging.swift` into the PocketNav app on the 16 Pro, and get a UWB peer session running on the 17 (standalone harness or the same app; see the open question below). Start the token relay (`python3 token_relay.py`, port 8766) and confirm both phones reach it. If the phones cannot reach the laptop, stop: the relay is the token exchange channel and nothing ranges without it. | ESP32-CAM flash: FTDI wiring per README, GPIO0 jumper to GND, reset, upload `esp32cam/esp32cam.ino`, REMOVE the GPIO0 jumper, reset again. Confirm boot messages at 115200 and the single flash-LED blink. If there is no FTDI adapter, the ESP32-CAM is CUT now; fall back to the Mac bridge (port 8002) and say so to the team. | Cart assembly: phone mount 1 (when it finishes printing) onto the cart, Mega plate bolted down, tape the course, place ArUco markers, measure ground truth distances with the tape measure and write them on paper. | UWB sessions up on both phones, relay reachable. ESP32-CAM flashed and booting, or cut with fallback named. Cart taking shape. |
| 10:00-10:45 | UWB test, 45 min, per `ios/uwb/UWB-TEST.md`. Tape-measure distance at 1, 2, 3, 5, 8 m; direction at 8 headings; camera-covered distance check. Keep the run log files. | Second pair of hands for the UWB test (holds the tape, moves the anchor phone). | Continue cart and course. | UWB pass or fail decided by the numbers (pass: median error under 0.3 m at 5 m, 30 samples; direction within 15 degrees at 3 m when reported; camera-covered distance within 0.5 m at 3 m). Cards 5 and 6 print only if it passed. |
| 10:45-11:30 | Acoustic test, 45 min, per `ios/acoustic/ACOUSTIC-TEST.md`. Chirp detection and ranging at 1, 3, 5 m; homing trial if ranging passes. | Second pair of hands for the acoustic test. | Continue cart and course. Jars ready: infested jar and control jar side by side. | Acoustic pass or fail decided by the numbers (pass: median ranging error under 0.5 m at 5 m; homing arrives 2 of 3 trials). |
| 11:30-12:00 | Gate code check: if it has landed, run the verification (see the eval block below for the steps). If it has not landed, prep the eval inputs so the runs start the moment it does: organizer CSVs converted first (primary eval data, if the logs have ground truth), CitrusFarm CSVs ready in `python/pocketnav/results/citrusfarm/` as the cross-check, baseline scripts ready. | ESP32-CAM bring-up continued: AP join (SSID BiteCountAuto, password from the local `wifi_secrets.h`) on both phones and the laptop; status page loads on all three; stream opens at `/stream`. | Outdoor prep: gnomon card ready, magnet ready, cart ready to roll outside. | Gate status known. Eval inputs ready. AP up or fallback named. |
| 12:00-1:00 | Outdoor block, part 1 (with HARDWARE): sun compass kill test in direct sun (ESP32-CAM images the gnomon shadow; phone camera is the fallback). Baseline 30 s, magnet near the phone 10 s, magnet removed. Record the whole test on video. GPS kill under open sky (cloth canopy, accuracy radius balloons). Outdoor cart drive clip. Lunch during this block; eat while the sun is up. | Mega patch: mirror sonar JSON to Serial1 per the esp32cam README (one line in setup, one helper, two rewritten print functions). Upload to the Mega. Verify BOTH outputs: USB Serial Monitor still shows JSON lines AND `/api/sonar` shows the same readings. | Outdoor block with Aritro (holds the gnomon, holds the magnet, pushes the cart). | Sun compass clip recorded (or cut if no sun or no magnet swing). GPS kill clip recorded. Outdoor drive clip recorded. |
| 1:00-1:30 | Small-model decision point: is the MLX LoRA data plus script ready on the Mac? If yes, launch the fine-tune as a background job and walk away; it must not take Aritro's attention during the eval block. If no, the small-model work is CUT for the weekend, no discussion. | UART link: Mega TX1 through the 1.8k/3.3k divider to ESP32-CAM GPIO13, Mega RX1 to GPIO15, common ground. Power both boards. Confirm `/api/sonar` shows readings with `link_ok` true and `last_line_age_ms` under 200 ms. | Lunch finishes. Cart finishing: sonar bracket and ESP32-CAM mount installed when prints finish. | Small-model job launched or cut, in writing. Sonar link live over the ESP32-CAM or the Mac bridge. |
| 1:30-3:30 | EVAL BLOCK, protected, do not interrupt. (1) Gate verification: run the gate on organizer data first (or CitrusFarm seq 01 if organizer data lacks ground truth), check TREAT/HOLD/STOP-and-fall-back decisions against ground truth, confirm the wrong-target rate, treat rate, and detection latency are computed the way the code claims. (2) Fault injection runs: GPS out 10, 30, 60 s; wheel slip; IMU drift; on organizer data first (primary) and CitrusFarm as the cross-check; on held-out sequences, scored vs RTK ground truth. (3) Baselines: odometry alone, naive fusion, same faults, same metric. (4) Calibration report: coverage of the reported uncertainty against actual error. (5) Results table written to a file, numbers copied to the slides draft. Filter sigma note: use vio_step_sigma_m 0.15 m for wheel odometry on CitrusFarm (PROVED, matches the MEASURED per-step error std of about 0.15 m); the as-is 0.01 m value is wrong for odometry and inflates ATE to about 17 m. | Sonar tape test, TEST.md Test 1: static tape check at 0.5, 1, 2, 3 m, 20 s of readings each, fill the record table (mean error, std, valid fraction per distance). Then ESP32-CAM bring-up tests 5 to 8 (tape check through `/api/sonar`, moving cart, 15 min endurance, Mac bridge fallback check). Fill both results tables. | Cart finishing and course final: all mounts installed, wires strain-relieved, ArUco markers placed, hotspot marker at the worst pin. Jars on the table, lids off, phones on airplane mode, Wide Spectrum audio (never Voice Isolation). | Eval results table exists as a file. Sonar and ESP32-CAM tables filled. Cart complete. |
| 2:00 | CUT DECISIONS, announced to the whole team, no debate after: (1) Sonar: tape check passes at all four distances (mean error under 2 cm, std under 1 cm, valid fraction above 0.95 at every distance) or the sonar is cut to a logged dataset and a slide line. (2) ESP32-CAM: AP up with stream and sonar API both answering, or cut to the Mac bridge plus phone hotspot fallback. | | | Both decisions written down. The demo plan adjusts to them immediately. |
| 3:30-5:00 | Live rehearsal block, all three roles. Cart drive to the worst pin, three full runs. Judge-picks-the-kill rehearsal: apply each kill card (camera blackout, GPS denial, LiDAR dropout, magnet corruption; UWB block and gauntlet only if UWB passed). Confirm the health monitor quarantines the dead source live and the pose stays on route. Listening demo: jars to map to queue, end to end, on the real phones. Arrival confirmations inside the 5 m pin circle. | Kill applier (tape, foil, magnet) and cart pusher. | Cart pusher, course reset between runs, jars. | Three drive runs done, kills rehearsed, arrivals confirmed. Anything that failed twice is marked for clip replacement (see the cut rules). |
| 5:00-6:00 | Backup clips, recorded on the laptop local disk, each under 60 s, each tested playing: (1) jar count, infested counting and control zero; (2) map orbit with a tap on the worst pin; (3) cart drive with the camera blackout kill; (4) UWB moment (distance holding with the camera covered), only if UWB passed; (5) eval screen recording (the fault injection table and the gate decisions on screen). | Assist clips (holds jars, pushes cart, applies kills). | Assist clips. | Five clips on disk, all tested playing. A clip is introduced as recorded, never passed off as live. |
| 6:00 | CUT DECISIONS, announced to the whole team: (1) Sim: animating a real trajectory file by 6:00pm or it becomes one static slide of the South Farms map with pins, 15 s, and the time goes back to the live drive. (2) Borrowed base: in hand AND drives forward, stops, and turns, five times in a row, by 6:00pm, or the push cart stands and nobody on stage mentions a borrowed base. (3) Acoustic homing: joins only if ranging passed AND homing arrived 2 of 3 trials. (4) VLM place recognition: cut unless everything above is done; it is garnish. (5) Small model: check the background job; CoreML export only if the fine-tune finished AND the demo does not need the time. | | | All five decisions written down. |
| 6:00-7:00 | Dinner. No work. | Dinner. | Dinner. | Fed. |
| 7:00-8:30 | Slides plus demo script rewrite (from the revised flow in section 8 of this plan). Eval numbers on the slides: gate decisions, wrong-target rate vs baselines, fault injection table, calibration coverage. Honesty slide updated (PocketGuard cut line, one safety line, wingbeat 73.9 percent, sun clip recorded, push cart, ESP32-CAM and sonar status as measured). PITCH.md updated to the new one-liner and the eval numbers. | Charge check: both phones, power bank, laptop. Props final: printed PITCH.md and honesty slide in the bag. | Charge check, props final, course packed for the night if the venue requires it. | Slides final draft, script rewritten, props packed. |
| 8:30-10:00 | Timed rehearsals, full 5 minutes, on the real phones: two runs minimum, three if the first two are clean. Time each one. Fix only what breaks; no new features. | Kill applier and cart pusher for rehearsals. | Course reset, jars, timing. | Two or three timed runs done, times recorded. |
| 10:00-11:00 | FEATURE FREEZE at 10:00pm. Nothing new after this line. Charge both phones, the laptop, and the power bank. Pack the bag. Sleep by 11:00pm. | Charge and pack. | Charge and pack. | Everything on chargers. Venue exit by 10:00pm. Sleep. |

### Sunday Nov 15, 8:00am to 12:00pm (done-o-clock noon, finals 1:00pm)

| Time | SOFTWARE (Aritro) | ARDUINO | HARDWARE | DONE looks like |
|---|---|---|---|---|
| 8:00-9:00 | Fresh ingest: re-run `python3 ingest.py` on the final media set (the Friday file is over 24 hours old by finals and the pocketnav loader will refuse it; fresh `generatedAt` is the fix). Read the report: zero unlocated is the goal. Re-run `bash server/integration-bridge/run_e2e.sh` (expect 28 pass, 0 fail on the fresh hotspots). Confirm the pocketnav origin matches the `hotspots.json` origin. Copy one waypoint and confirm PocketNav accepts it. Confirm the dispatch queue shows the fresh tasks in the right order. Quick gate re-verification on the fresh data (smoke test only, no new evals). | Hardware check: all boards powered, AP up (if in), sonar reading live, mounts secure, wires strain-relieved. | Course set up at the venue, markers placed, jars ready, tripod up. | Fresh hotspots, e2e green, origin match confirmed, queue correct, hardware live. |
| 9:00-10:30 | Three timed rehearsals of the 5-minute script, with the kill tests and the UWB moment, on the real phones. Time each one. | Kill applier and cart pusher. | Course reset, jars, timing. | Three timed runs done, times recorded. |
| 10:30-11:30 | Fix only what broke in rehearsal. Re-record any backup clip that is corrupt or stale. Slides final: no number changes after 11:30am. Print the honesty slide and PITCH.md. | Fix hardware only. | Fix course and props only. | No open fixes. Slides frozen. Printouts in the bag. |
| 11:30-12:00 | DONE-O-CLOCK CHECKLIST (section 7): run it line by line, all green, in writing. Bag pack check. Phones at 100 percent. | Bag pack check. | Bag pack check. | Checklist all green. Everything done by noon. |
| 12:00-1:00 | BUFFER HOUR (section 7): eat, rest, walk the course, test that every clip plays, confirm phones at 100 percent, run the setup block from DEMO-SCRIPT.md, arrive early. NO code changes, NO new evals, NO feature adds. | Buffer. | Buffer. | Calm, charged, ready. Finals 1:00pm. |

## 2. Per-person checklists, in dependency order

Check an item only when its evidence exists (a file, a log, a
passing test, a number written down), not when it was attempted.

### SOFTWARE (Aritro): apps, servers, gate, eval, slides, demo

Friday night:
- [ ] PocketNav first build on the Mac. Note every error. If not
      green by 11:30pm, stop, write down the exact error, continue
      Saturday 8:30am.
- [ ] Organizer robot logs inspected; NOTES.md written; ground
      truth yes/no and calibration yes/no decided in writing.
- [ ] Gate code check: landed or not, in writing. If landed,
      smoke test on organizer data (or CitrusFarm if organizer
      data lacks ground truth).
- [ ] Campus media ingest if media exists (else Saturday).
- [ ] Lily texted with the ask list (base, Pi 5, depth camera or
      2D LiDAR, drivers plus battery plus cables). In-hand
      deadline Saturday 2:00pm.
- [ ] Phones and laptop on chargers.

Saturday:
- [ ] PocketNav build finished, installed on the 16 Pro.
      `receiver.py --selftest` PASS, then live poses streaming to
      the laptop.
- [ ] UWB sessions running on both phones; token relay up on port
      8766 and reachable from both phones.
- [ ] UWB test done, log files kept, pass or fail decided by the
      numbers. Kill cards 5 and 6 print only if it passed.
- [ ] Acoustic test done, log files kept, pass or fail decided by
      the numbers.
- [ ] Gate verification done: gate run on organizer data first
      (CitrusFarm if organizer data lacks ground truth);
      TREAT/HOLD/STOP-and-fall-back decisions checked against
      ground truth; wrong-target rate, treat rate, and detection
      latency confirmed as computed.
- [ ] Fault injection runs done: GPS out 10, 30, 60 s; wheel slip;
      IMU drift; on organizer data and CitrusFarm.
- [ ] Baselines run: odometry alone, naive fusion, same faults,
      same metric.
- [ ] Calibration report done: coverage of the reported
      uncertainty against actual error.
- [ ] Results table written to a file; numbers copied to the
      slides draft.
- [ ] G2 fix applied (dispatch goal tolerance from the hotspot
      `radius_m`, not the hardcoded 0.5 m); e2e re-run green.
- [ ] Velocity state in the Python filter, only if the eval block
      finished early (BUILD per PUSH.md; quote Python numbers
      only, never as iOS numbers).
- [ ] Sim: build only if the eval block finished by 3:30pm. 6:00pm
      gate: animating a real trajectory file or static slide.
- [ ] Small-model decision at 1:30pm: MLX LoRA launched in the
      background only if data plus script are ready; otherwise cut.
- [ ] Demo script rewritten from the revised flow in section 8.
      Slides done with the eval numbers. Honesty slide updated.
      PITCH.md updated to the new one-liner.
- [ ] Backup clips recorded and tested playing (jar, map orbit,
      cart drive with kill, UWB moment if passed, eval screen
      recording).
- [ ] Kill-test rehearsal x3 done. Timed full rehearsals done.
- [ ] Everything on chargers. Sleep by 11:00pm.

Sunday:
- [ ] Fresh ingest done, e2e green, origin match confirmed, queue
      correct, gate quick re-verification done.
- [ ] Three timed rehearsals done.
- [ ] Slides frozen at 11:30am. Printouts in the bag.
- [ ] Done-o-clock checklist all green by 12:00pm.

### ARDUINO (friend): Mega, sonar, ESP32-CAM, phone link

Friday night:
- [ ] FTDI adapter in hand, yes or no, in writing. This gates the
      ESP32-CAM. If no, the ESP32-CAM is cut and the fallback is
      the Mac bridge plus phone hotspot.
- [ ] Parts check done: divider resistors (1.8k/3.3k or 1k/2k),
      470 uF cap, 5V supply 1A or better, data USB cable (not
      charge-only), CH340 driver installed on the Mac.
- [ ] Organizer data copied to the repo (both robot logs and
      people data; copy only, no analysis on people data).
- [ ] Mega wiring laid out per the mega-sonar README diagram (no
      power yet).

Saturday:
- [ ] Mega plus HC-SR04 wired (TRIG digital 9, ECHO digital 10,
      5V, GND). Sketch uploaded. Serial Monitor at 115200 shows
      one JSON line per 100 ms plus a 1 Hz heartbeat.
- [ ] Mega patch applied (mirror sonar JSON to Serial1), uploaded.
      BOTH outputs verified: USB Serial Monitor shows JSON lines
      AND `/api/sonar` shows the same readings.
- [ ] ESP32-CAM flashed (FTDI, GPIO0 jumper to GND, reset,
      upload, REMOVE the GPIO0 jumper, reset again). Boot
      messages at 115200, single flash-LED blink at boot.
- [ ] AP up: SSID BiteCountAuto, status page loads on both phones
      and the laptop. Stream opens at `/stream`.
- [ ] UART link wired: Mega TX1 through the divider to GPIO13,
      Mega RX1 to GPIO15, common ground. `/api/sonar` shows
      readings with `link_ok` true and `last_line_age_ms` under
      200 ms.
- [ ] Sonar tape test done (TEST.md Test 1): 0.5, 1, 2, 3 m, 20 s
      each, record table filled. 2:00pm gate applied.
- [ ] ESP32-CAM bring-up tests 1 to 8 done (TEST.md), results
      table filled. 2:00pm gate applied.
- [ ] Mac bridge fallback checked (port 8002) if the ESP32-CAM
      was cut.
- [ ] Sonar fusion step 1 (health monitoring) ONLY if the tape
      test passed and time remains.
- [ ] UWB and acoustic tests supported (second pair of hands).
- [ ] Kill applier and cart pusher for rehearsals.
- [ ] Everything on chargers. Sleep by 11:00pm.

Sunday:
- [ ] Hardware check: all boards powered, AP up (if in), sonar
      reading live, mounts secure, wires strain-relieved.
- [ ] Kill applier and cart pusher for rehearsals and finals.

### HARDWARE (friend): cart, prints, course, props, jars

Friday night:
- [ ] Print hardware gathered per PRINT-LIST (M3/M4 screws, nuts,
      washers, zip ties small x20 and large x6, 2 mm metal pin
      for the gnomon, foam tape, tools).
- [ ] If the printers are on site: Printer 1 (phone mount) and
      Printer 3 (gnomon) started after the pre-print checklist,
      first two layers watched.
- [ ] ArUco markers printed (6 markers), cut out.

Saturday:
- [ ] All three printers started by 8:30am (pre-print checklist
      each, first-layer watch on each). Queue per PRINT-LIST:
      Printer 1 (phone mount 1, Mega plate, HC-SR04 bracket,
      ESP32-CAM mount, 2 h 45 min total); Printer 2 (phone mount
      2, ArUco pairs 1 and 2, 3 h 00 min total); Printer 3
      (gnomon, ArUco pair 3, 2 h 45 min total). Whole set finishes
      in about 3 h 00 min across three printers (ESTIMATED).
- [ ] Mealworm errand done (PetSmart, 2017 N Prospect) if
      mealworms were not bought Friday. Two grain jars and a
      towel-lined quiet box prepared.
- [ ] Cart assembled: phone mount 1 rigid on the cart, Mega plate
      bolted down, sonar bracket front-facing with a clear line
      of sight, ESP32-CAM mount with the lens forward and the
      antenna clear of metal.
- [ ] Course taped, ArUco markers placed, hotspot marker at the
      worst pin. Ground truth distances measured with the tape
      measure and written on paper.
- [ ] Props packed: tripod, cloth, tape measure, foil, cardboard,
      magnet, gnomon, jars, printed PITCH.md and honesty slide.
- [ ] Outdoor clips assisted (gnomon setup, magnet, cart push).
- [ ] Course reset between rehearsal runs. Jars ready for the
      demo (lids off, phones on airplane mode, Wide Spectrum
      audio, never Voice Isolation).
- [ ] Everything on chargers. Sleep by 11:00pm.

Sunday:
- [ ] Course set up at the venue, markers placed, jars ready,
      tripod up.
- [ ] Course reset between rehearsals. Cart pusher for finals.

## 3. Critical path and dependencies

The critical path (the longest chain that decides done-o-clock):

Gate code lands (separate agent) -> Aritro verifies the gate
against ground truth -> fault injection runs plus baselines plus
calibration -> results table -> slides -> rehearsal -> done.

What blocks what:

- The eval block (Saturday 1:30-3:30pm) blocks the slides (the
  slides carry the eval numbers) and blocks nothing else. If the
  gate code lands late, the eval block slides right and the
  slides compress; the live rehearsal block does NOT slide,
  because the cart work is independent.
- The PocketNav iOS build blocks the UWB test, the acoustic test,
  the live drive rehearsal, and every live moment. It is the
  second critical path. Start it Friday night; finish it
  Saturday 8:30am.
- The FTDI adapter blocks the ESP32-CAM entirely. Checked Friday
  night so the fallback decision is made before Saturday starts.
- The Mega sketch blocks the sonar tape test, which blocks the
  2:00pm sonar gate. The Mega patch blocks the ESP32-CAM sonar
  bridge.
- The 3D prints block cart assembly, which blocks the drive
  rehearsal. Prints start at 8:00am Saturday and finish in about
  3 hours (ESTIMATED); the cart is assembled from parts as they
  finish, not after all of them finish.
- The organizer data inspection (Friday night) blocks the eval
  dataset decision: organizer primary or CitrusFarm primary.
- The fresh ingest (Sunday 8:00am) blocks the final e2e run, the
  queue check, and the rehearsals. It is 15 minutes; do it first.

What runs in parallel (three roles, three tracks):

- SOFTWARE track: iOS build, UWB/acoustic tests, gate verification,
  eval runs, slides, rehearsal.
- ARDUINO track: Mega/sonar wiring and tests, ESP32-CAM bring-up,
  UART link, fallback checks.
- HARDWARE track: prints, cart, course, jars, props, errands.

The tracks meet at: the UWB/acoustic tests (SOFTWARE plus ARDUINO),
the outdoor block (SOFTWARE plus HARDWARE), the live rehearsal
block (all three), the cut decisions (all three, announced
together), and the buffer hour (all three, doing nothing).

## 4. Cut rules with times

A cut rule is a decision with a time and a fallback. When the time
hits, the decision is announced to the whole team and there is no
debate after. A cut item is not a failure; it is a scope decision
made on time instead of at 12:30am.

| Time | Item | Rule | Fallback |
|---|---|---|---|
| Fri 11:30pm | PocketNav build | If not green, stop, write down the exact error, continue Sat 8:30am. | Python-only demo path (bridge replay plus eval tables plus clips); jars and map still live via the web app. |
| Fri 11:00pm | FTDI adapter | If no adapter in hand, the ESP32-CAM is cut tonight. | Mac bridge (port 8002) plus phone hotspot. The entry does not depend on the ESP32-CAM. |
| Sat 10:00am | PocketNav build, final | If still not green after the Saturday morning hour, the live cart drive is cut. | Bridge replay plus the eval tables plus the recorded drive clip. The scored core (the eval) is unaffected. |
| Sat 12:00pm | Sun compass | If the outdoor test shows worse than 10 degrees (ASSUMED failure threshold), or there is no sun, or the magnet does not swing the magnetometer, the sun compass is cut. | Slide line plus logged dataset. The 15 s clip is dropped from the demo. |
| Sat 1:30pm | Small model (Gemma 2B/Qwen) | If the MLX LoRA data plus script are not ready on the Mac, the small-model work is cut for the weekend. | Nothing. The demo loses nothing; no demo element depends on it. |
| Sat 2:00pm | Sonar | Tape check passes at all four distances (mean error under 2 cm, std under 1 cm, valid fraction above 0.95 at every distance) or cut. | Logged dataset and a slide line. The entry runs on the phones alone. |
| Sat 2:00pm | ESP32-CAM | AP up with the stream and the sonar API both answering, or cut. | Mac bridge (port 8002) plus phone hotspot. The second eye is lost; the loss is the stream view and the AP. (The inhibit moment is cut anyway.) |
| Sat 2:00pm | Borrowed base, in hand | If the base is not in hand by 2:00pm, it cannot be wired, interfaced, and rehearsed by 6:00pm. Cut. | Push cart, rehearsed as primary. |
| Sat 6:00pm | Sim | Animating a real trajectory file by 6:00pm or it becomes one static slide of the South Farms map with pins, 15 s, and the time goes back to the live drive. | Static slide. The sim is a visualizer, never a measurement. |
| Sat 6:00pm | Borrowed base, drive check | The phone or laptop drives it forward, stops it, and turns it, five times in a row, by 6:00pm, or cut. | Push cart. Nobody on stage mentions a borrowed base. |
| Sat 6:00pm | Acoustic homing | Joins only if ranging passed AND homing arrived 2 of 3 trials. | Ranging only, no homing claim. |
| Sat 6:00pm | VLM place recognition | Cut unless everything above is done. It is garnish. | Nothing. The pitch does not mention it. |
| Sat 6:00pm | Small model, export | CoreML export only if the fine-tune finished AND the demo does not need the time. | The fine-tuned model stays on the Mac as a follow-up, or is cut entirely. |
| Sat 10:00pm | Feature freeze | Nothing new after this line. Sunday is rehearsal plus fixes only. | N/A. |
| Sun 10:30am | Any live moment | If it failed twice in rehearsal, it becomes a clip in the script and the live version is dropped. | A clean clip beats a flaky live demo. The clip is introduced as recorded. |

## 5. Stress test: top 10 risks

Each risk has a likelihood, an impact, the mitigation already
baked into the schedule, and the backup if it happens anyway.
The fixes are in the schedule above, not just listed here.

1. The gate plus metrics code lands late or does not run.
   Likelihood MEDIUM. Impact CRITICAL: it is the scored core.
   Mitigation in the plan: gate status checked Friday 11:30pm
   and Saturday 11:30am; eval inputs prepped in advance
   (organizer CSVs, CitrusFarm CSVs, baseline scripts) so the
   runs start the moment the code lands; the eval block is
   protected time. Backup if it happens anyway: Aritro runs the
   existing pocketnav eval (ATE tables already computed on
   CitrusFarm and KITTI) as the fallback evidence, and the gate
   is presented as the decision layer with its design and
   partial results, honestly labeled. The live kills and UWB
   carry the demo; the eval table shows what exists, not what
   was hoped for.

2. The eval numbers are weak: wrong-target rate high, or
   calibration poor (the filter claims confidence it does not
   have). Likelihood MEDIUM. Impact HIGH. Mitigation in the
   plan: the eval block runs the full fault matrix plus
   baselines, so a weak number is a measured weak number with
   context, not a surprise on stage; the gate's HOLD and STOP
   decisions are the story (it refuses to treat when lost),
   and a gate that holds is a result even when the raw accuracy
   is modest. Backup: report the numbers honestly, lead with
   the failure modes the gate caught, and let the live kills
   show the mechanism working. A bad number reported beats a
   good number hidden.

3. The PocketNav iOS build fails (API errors, signing, Xcode
   version). Likelihood MEDIUM-HIGH: neither app has ever been
   built. Impact HIGH: it blocks every live moment. Mitigation
   in the plan: first build starts Friday night (not Saturday);
   BUILD.md flags the 7 least-certain API names with fallbacks;
   45-minute fix windows with a hard stop; the Saturday 10:00am
   final decision. Backup: Python-only demo path (bridge replay
   plus eval tables plus recorded drive clip); jars and map
   still live via the web app. The scored core (the eval) is
   unaffected because it runs in Python.

4. The UWB test fails (no ranging, direction nil, error over
   the pass bar). Likelihood MEDIUM. Impact MEDIUM. Mitigation
   in the plan: the test runs first on Saturday (10:00am), so
   the decision is early; the token relay is checked before the
   test starts; the pass bar is the measured number, not a
   wish. Backup: kill cards 5 and 6 (UWB block, gauntlet) are
   not printed; the four remaining kill cards still make the
   format work; UWB is not mentioned in the pitch. The live
   kills still prove the integrity layer.

5. No FTDI adapter in hand. Likelihood MEDIUM. Impact MEDIUM:
   the ESP32-CAM cannot be programmed at all. Mitigation in
   the plan: checked Friday night, before Saturday starts, so
   the fallback decision is made early and no Saturday time is
   burned hunting for one. Backup: Mac bridge (port 8002) plus
   phone hotspot; the ESP32-CAM becomes a slide line. The
   entry does not depend on it.

6. Organizer data has no ground truth (or no usable logs).
   Likelihood MEDIUM. Impact MEDIUM: the primary eval dataset
   disappears. Mitigation in the plan: inspected Friday night
   with the decision in writing, so Saturday is not spent
   discovering it; CitrusFarm is prepped as the stand-in from
   the start. Backup: CitrusFarm becomes primary (MEASURED RTK
   ground truth, 1286.7 s, 1534.0 m, n = 12869 poses per run);
   organizer data is reported as behavior (quarantine timing,
   uncertainty growth, arrivals) with the gap stated on the
   slide.

7. Venue Wi-Fi blocks phone-to-laptop traffic (client
   isolation) or dies mid-demo. Likelihood MEDIUM. Impact HIGH:
   the phones cannot reach the laptop servers. Mitigation in
   the plan: the ESP32-CAM AP is the primary network (the
   robot's own network, no venue dependency); the phone hotspot
   is the fallback; MultipeerConnectivity is the no-router
   fallback. Backup: laptop-local demo (bridge replay plus eval
   tables) plus the recorded clips; the pitch becomes the
   one-pager plus the printed honesty slide.

8. The UWB app is not on both phones (integration question:
   UWBRanging.swift lives in ios/uwb/, not in either
   Xcode project). Likelihood MEDIUM. Impact MEDIUM. Mitigation
   in the plan: Saturday 8:30-10:00am is an explicit integration
   task owned by Aritro, before the UWB test, with the token
   relay check as the gate. Backup: the UWB moment becomes the
   recorded clip from the Saturday test (if the test ran at
   all); the kills still run live on the brain phone. If the
   UWB code cannot be integrated in the morning hour, the UWB
   test is cut and the decision is made by 10:00am, not at
   noon.

9. Team exhaustion and time overrun. Likelihood HIGH: it is a
   hackathon and the team is tired by Saturday night. Impact
   HIGH: tired teams ship bugs and cut rehearsals. Mitigation
   in the plan: sleep blocks are scheduled (7.5 hours Friday
   night, 8 hours Saturday night); cut rules have times so
   scope shrinks on schedule instead of at 1am; feature freeze
   Saturday 10:00pm; rehearsal count is capped (two runs
   minimum, three if clean; sleep wins ties). Backup: clips
   replace live moments; the static slide replaces the sim;
   the demo gets shorter and cleaner, not longer and flakier.

10. Mealworms not bought (the listening demo needs live
    mealworms in grain; the jar moment is the target-list
    generator). Likelihood LOW-MEDIUM. Impact MEDIUM: no live
    jar count on stage. Mitigation in the plan: the PetSmart
    errand is scheduled Saturday 9:00am with an explicit owner
    (HARDWARE) and a skip condition (already bought Friday).
    Backup: BugByte audio played through the app upload path,
    labeled as file playback, plus the offline counter on
    recorded audio. The map still demos with the recorded
    sessions; the live jar moment becomes a clip.

## 6. Critical path, restated for the wall

Write this on a whiteboard or a sheet of paper and tape it to
the table. Everything else is parallel work.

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

## 7. Done by noon Sunday: the definition and the buffer hour

### The done-o-clock checklist (all green at 12:00pm, in writing)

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
- [ ] Fresh hotspots: ingest re-run Sunday morning, `generatedAt`
      fresh, e2e run 28 pass 0 fail.
- [ ] Frame origin matches: pocketnav origin equals the
      `hotspots.json` origin; one waypoint copied and accepted.
- [ ] Dispatch queue shows the fresh tasks in the right order.
- [ ] Servers start clean from cold: app on port 8000, dispatch
      on port 8001, token relay on port 8766 (if UWB is in),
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

### The buffer hour, 12:00-1:00pm: what to do

- Eat something. Drink water. Rest for 10 minutes.
- Walk the course once. Check the markers are placed and the
  jars are ready.
- Test that every backup clip plays, on the laptop that will
  present. Not on a different laptop.
- Confirm both phones are at 100 percent and the laptop is
  charged.
- Run the setup block from DEMO-SCRIPT.md (servers up, map
  loads, dispatch loads, cert trusted, mic works).
- Arrive early. Breathe.

### The buffer hour: what NOT to touch

- Do not change code. Do not re-run evals. Do not add features.
- Do not re-record clips unless one is corrupt (it will not
  play at all). A good-enough clip beats a re-recorded one.
- Do not change the slides. The numbers are frozen.
- Do not touch the servers' config, the network, or the wiring.
- Do not debug anything that worked in the last rehearsal. If it
  worked at 10:30am, it works at 1:00pm.

## 8. Revised demo flow (5:00, two phones plus ESP32-CAM plus Mega sonar)

DEMO-SCRIPT.md is now stale (it has the inhibit moment, the
order moment, and the rootworm story, all cut). Rewrite it from
this flow Saturday evening. Timing is 5:00 with cut marks. If
the slot is 4:30, cut in this order: the sun compass clip
(0:15), the sim block to 0:25, the receipt line (0:15). Never
cut the impact opening, the eval block, the live drive, or the
honesty slide.

### 0:00 to 0:25, ASK, Aritro

"Our robot treats only the trees that need it. A citrus grower
sprays the whole block because they cannot tell which trees have
the pest, or where the robot is when a sensor dies. So they spray
everything, everywhere. We built a robot that listens for the
pest, finds the tree that needs it, and knows whether it can
still find that tree when a sensor dies. And when it cannot, it
says so, and it does not spray the wrong tree."

One line on screen: "Treat only the trees that need it. Know
when you cannot find them."

### 0:25 to 1:00, DATA, the jars live, 16 Pro

Teammate puts the 16 Pro next to the infested jar. The app counts
live impulses on screen. Then the control jar: the counter reads
zero.

Aritro: "This jar has mealworms in grain. This jar is empty. The
phone hears the chewing and counts it. It does not guess the
species from a crunch. Feeding sounds count activity only. That
is a published result, Mankin 2000, and we do not pretend
otherwise. The listening is the target list: these counts decide
which trees need a visit."

Backup: pre-recorded clip of the same two jars, introduced as
recorded.

### 1:00 to 1:35, MODEL, the 3D map and the gate, laptop

The map orbits slowly (auto rotate on). Pins around the venue,
from Friday night's real survey. Aritro taps the worst pin.
Detail panel opens: feeding rate with interval, impulse count,
session length, photo, pairing gap, error radius 5.0 m.

Aritro: "Every pin is a listening session with a photo. The ring
is the honest part: the pin is only as accurate as phone GPS,
about 5 metres, so the pin is a circle, not a point. The robot
treats the circle. And before it treats anything, the gate
decides: TREAT when the 95 percent error bound is inside the
tolerance, HOLD when it is unsure, STOP and fall back when it is
lost. The gate is the difference between a robot that treats the
right tree and a robot that guesses."

Backup: pre-recorded map orbit with the same tap, introduced as
recorded.

### 1:35 to 2:30, EVAL, the scored core, laptop

One slide, the fault injection table. Columns: fault (GPS out
10 s, 30 s, 60 s, wheel slip, IMU drift), wrong-target rate for
the gate, for odometry alone, for naive fusion. Plus the
calibration line (coverage of the reported uncertainty) and the
dataset line (organizer data primary, CitrusFarm cross-check, or
the reverse, as decided Friday night).

Aritro: "This is the scored work. We injected five faults into
the filter and measured the wrong-target rate: how often the
robot would treat the wrong tree. The gate holds the rate down
by refusing to treat when it is lost. Odometry alone and naive
fusion keep treating, and they treat wrong. The calibration
line says whether the filter's confidence matches its actual
error. Every number here is from the runs we did yesterday, on
[organizer data / CitrusFarm, as decided]. The table is in the
repo."

If a number is weak, say so: "The 60-second GPS outage is the
hardest fault. The gate holds there, and the hold rate is the
honest result."

Backup: the eval screen recording, introduced as recorded.

### 2:30 to 3:30, LIVE PROOF, the cart drive and judge picks the kill

Dispatch UI, Queue tab. Tasks in pressure order, highest first.
Monitor zones get no task.

Aritro: "Three hotspots need a robot. Three do not. The monitor
zones get no task, because the honest output for a yellow pin is
to keep listening, not to send a robot."

Aritro dispatches task 1. The cart drives to the hotspot marker.
The laptop shows the robot position moving, the fused pose
uncertainty, and the sonar range from the Mega node (if in).

Judge picks the kill, per docs/push/KILL-TEST-DEMO.md: the
presenter hands a judge the cards. "Pick one. Any one. Kill it."
The team applies the kill in under 15 seconds. The screen shows
the health monitor quarantining the dead source live while the
pose stays on route. If the judge picks the gauntlet (only
printed if UWB passed): "You picked the hard one. Camera, GPS,
and LiDAR are all dead. What is left is a radio and a sound. The
radio is UWB ranging to the anchor phone. The sound is the
chirp. Watch." The watcher phone is never a kill target; the
safety interlock is not a demo prop, and the one safety line on
the honesty slide says so.

Sun compass clip, 15 seconds, recorded Saturday outdoors (first
cut if time is short): a magnet is held near the phone. The
magnetometer heading swings wildly. The sun compass heading,
computed from the gnomon shadow imaged by the ESP32-CAM plus the
sun's position from time and location, stays steady. Aritro,
over the clip: "This was recorded outside yesterday, because the
sun compass needs the sun and this room has a roof."

Arrival: the cart stops inside the 5 m ring around the marker.
The dispatch UI shows "arrived", pose uncertainty, activity
started. Aritro: "Arrived means inside the pin circle, not at
the center, because the pin is only that accurate. The spray
event is logged with safety clear false, because arriving is not
permission to spray."

Backup: the pocketnav replay video plus the bridge replay log,
introduced as recorded.

### 3:30 to 4:00, SCALE, the South Farms sim or static slide, laptop

If the sim is animating a real trajectory file: a mission plays
at 10x speed on the 3D model of the real South Farms plots. Two
robots drive the same route. Mid-route the camera dies. The red
ghost, naive fusion, drifts off the row and never arrives. The
green robot, our integrity layer, quarantines the dead camera
and arrives.

Aritro: "We cannot drive a robot across 1,600 acres on stage, so
here is the same navigation core running a mission on a 3D model
of the real South Farms plots. The red ghost is what happens when
you trust a dead sensor. The green robot is what happens when
you quarantine it. The sim is a visualizer for the eval run, not
a measurement. The live cart you just saw is the measurement."

If the sim was cut at the 6:00pm Saturday gate: one static slide
of the South Farms map with pins, 15 seconds, same line, and the
time goes back to the live drive.

### 4:00 to 4:30, RECEIPT, teammate on the laptop

The ledger, downloaded as CSV, every event timestamped.

Aritro: "This is the receipt. Every listen, every drive, every
gate decision, every pause. A farmer can audit the whole morning
from this file. The queue shows which trees got a visit and which
got a hold, and the gate log shows why."

No order cards, no savings tab. Ordering is cut.

### 4:30 to 4:55, DEPLOYMENT and the honesty slide

One slide, read aloud:

- The phone hears feeding and counts it. It does not name a
  species from a crunch, and it does not hear through soil.
- The pin is a 5 metre circle, not a point. The robot treats
  the circle.
- The wingbeat model is 73.9 percent accurate on its test set,
  not the 89 to 97 percent from published lab data.
- The sun compass works outdoors in direct sun only. Its stage
  moment is a recorded outdoor clip, and the slide says so.
- Safety, one line: there is no chemical and no sprayer on
  stage, the spray is a logged handoff, and a production system
  would gate that handoff on person detection. This prototype
  does not claim a safety function.
- The robot is a phone on a push cart. There are no motors, no
  wheels driven by the robot, no self-driving. Phone accuracy
  does not transfer to a farm robot, and ARKit is Apple's VIO,
  not our SLAM system.
- The ESP32-CAM firmware and the Mega sonar code were untested
  on hardware until Saturday. The numbers from them are labeled
  as measured only where their Saturday tests passed.
- The eval numbers are from [organizer data / CitrusFarm, as
  decided Friday night]. The other dataset is the cross-check,
  and the slide says which is which.

Aritro: "Everything on this slide is a limit we chose to say out
loud, because a demo that hides its limits is a demo you cannot
trust."

### 4:55 to 5:00, CLOSE

"Treat only the trees that need it. Know when you cannot find
them. Thank you."

## 9. Open questions (unresolved from the docs, need a human)

1. Gate plus metrics code: where does it live, and when does it
   land? A separate agent is building it now. This plan schedules
   verification and eval runs, not the coding. If it has not
   landed by Saturday 11:30am, escalate: the eval block cannot
   start without it, and the fallback (existing ATE tables plus
   the gate design) must be activated.
2. Wrong-target rate definition: RESOLVED Nov 13, 10:24pm CT
   (a TREAT decision counts as wrong-target when the robot's
   actual position is off by more than the tolerance; supporting
   metrics are treat rate and detection latency). The exact
   tolerance value still comes from the gate agent's code.
   Verify all three metrics against ground truth before quoting.
3. UWB app on both phones: UWBRanging.swift lives in
   ios/uwb/, not in either Xcode project. How it gets
   onto the 17 (standalone harness or the same app) is
   unresolved. Aritro owns the Saturday 8:30am integration task;
   if it cannot be integrated in the morning hour, the UWB test
   is cut and the decision is made by 10:00am.
4. Small model purpose: likely offline place recognition
   (settled Nov 13, 10:24pm CT as the likely job, not yet
   confirmed). The stretch scheduling in this plan (1:30pm
   decision, background MLX LoRA job, CoreML export only if
   done) stands either way, but the pitch cannot mention the
   model until its job is confirmed.
5. FTDI adapter: in hand or not. Checked Friday night; gates the
   ESP32-CAM.
6. Mealworms: bought Friday or not. If not, the Saturday 9:00am
   PetSmart errand covers it.
7. Sunday venue opening time: ASSUMED 8:00am. Verify with an
   organizer on Saturday.
8. Team size: this plan assumes three people (Aritro plus two
   friends). If it is two, HARDWARE merges into ARDUINO after
   the 2:00pm Saturday gates. If it is four, the fourth person
   owns the sim build (Saturday afternoon, 6:00pm gate) and
   the backup clips.
9. Organizer data: does it exist yet, does it have ground truth,
   does it have calibration. Decided Friday night in writing.
10. Borrowed base from Lily: unconfirmed. The plan never depends
    on it. In-hand deadline Saturday 2:00pm, drive check
    Saturday 6:00pm, or it does not exist for this demo.

## 10. Where the numbers live (for the slides)

- Integration record and the 28 of 28 run: docs/INTEGRATION.md,
  server/integration-bridge/e2e-report.json.
- CitrusFarm eval and sensitivity: datasets/DATASETS.md,
  python/pocketnav/results/citrusfarm/. Headline with the
  tuned sigma (0.15 m): baseline ATE RMSE 3.053 m quarantine vs
  3.711 m naive (COMPUTED, n = 12869 poses per run); quarantine
  wins 17 of 18 config-by-scenario cells.
- KITTI arrival run: quarantine ATE RMSE 2.584 m (n 4541), 5 of
  5 hotspots confirmed, arrival errors 0.55 to 3.02 m; naive
  confirms 3 of 5, ATE RMSE 49.27 m (COMPUTED).
- Jar counter: precision 1.000 in every cell, false alarms
  0.00/min on all 10 control clips (PROVED on synthetic ground
  truth, 130 clips, 130 min). Limits: at 0 dB SNR recall falls
  to 0.47 to 0.75; burst mode at 300/min undercounts about 13%.
- Wingbeat: 73.9 percent ensemble accuracy, macro F1 72.58
  percent (PROVED, HumBugDB test set, n = 3452 windows).
  Never 89 to 97 percent.
- AGHRI tracker eval (background only, PocketGuard is cut):
  overall MOTA 0.730, IDF1 0.825, recall 0.980, ID switches 7,
  all 8 tracks mostly tracked (COMPUTED, detections SYNTHETIC).
  Do not spend Saturday on it.
- UWB, acoustic, sonar, ESP32-CAM numbers: whatever Saturday's
  tests measure, with the log files as evidence. A number with
  no log file does not go on a slide.
