# BiteCount Auto Friday night checklist

Fri Nov 13, 2026, hacking began 9pm. Finals Sun Nov 15, 1pm CT.
Work in order. Check an item only when its evidence exists, not
when it was attempted. No em dashes in this file, by team rule.

RESTRUCTURE Fri Nov 13, 10:20pm CT: the scored core is now the
filter eval (TREAT/HOLD/STOP gate, wrong-target rate, fault
injection, calibration, baselines). PocketGuard is CUT as a build
module (one safety line only). One-tap ordering is CUT. The
rootworm story is CUT (citrus data is the story now). Items below
marked CUT are dead; do not do them. The full plan is in
BUILD-PLAN.md, which supersedes this file where they disagree.

## Tonight, 9pm to midnight

### 1. Organizer data lands, 9pm, both people, 30 min

- [ ] Copy the organizer robot logs to
      `python/pocketnav/data/organizer/`. Copy the organizer
      people data to `build/pocketguard/python/data/organizer/`.
      Do not work on the only copy.
- [ ] PocketNav: inspect the logs. What streams exist (GPS, VIO,
      LiDAR, loop closure)? What is the schema? Is there ground
      truth? Is there a calibration file? Write the answers in
      `python/pocketnav/data/organizer/NOTES.md`.
- [ ] CUT, do not do this (Fri 10:20pm restructure: PocketGuard
      is cut as a build module, so people-data inspection is
      dead). The organizer people data is copied for the record
      only.
- [ ] Decide, together, in writing: does the organizer data have
      ground truth, yes or no? Does it have calibration, yes or
      no? These two answers decide what the slides may claim.

### 2. Run each module swap, 9:30pm, split up, 60 min

- [ ] PocketNav: `python3 run.py --organizer-dir data/organizer`
      with CSVs in the documented schema (examples in
      `python/examples/organizer_format/`). Fill the ATE table if
      ground truth exists. If it does not, report behavior
      (quarantine timing, uncertainty growth, arrivals) and say so.
- [ ] PocketNav: `python3 run_nav.py --hotspot-source auto
      --frame-origin "ENU about lat 40.11038, lon -88.235456 (John
      Deere Technology Innovation Center)"` against the real
      hotspots file, once the frame is confirmed. If the frames do
      not match, stop and fix the frame; do not force the run.
- [ ] CUT, do not do this (Fri 10:20pm restructure: PocketGuard
      is cut; no tracker work, no MOTA/IDF1, no hand-labeling).
- [ ] Map3d: drop tonight's survey photos, videos, and audio
      sessions into `web/map3d/incoming/` and run
      `python3 ingest.py`. Read the printed report. Zero unlocated
      sessions is the goal; every unlocated session is a story the
      team has to explain. Check one photo has GPS before walking
      the whole site again.
- [ ] Dispatch: after the fresh ingest, re-run the adapter and the
      end to end check: `bash server/integration-bridge/run_e2e.sh`.
      Expect 28 checks, 28 pass. If a check fails, fix it tonight;
      do not ship a failing check as a pass.
- [ ] CUT, do not do this (Fri 10:20pm restructure: the
      forecaster swap is cut outright).

### 3. CUT: Measure the four SSM inputs (do not do this section)

CUT Fri 10:20pm: PocketGuard is cut as a build module, so the SSM
measurements have no consumer. Skip this whole section. The
bullets below are kept for the record only.

- [ ] End-to-end latency T_r: hand in front of the lens to buzzer,
      stopwatch test, 5 repeats, record the mean.
- [ ] Braking deceleration: roll the cart at a known speed, cut
      power, measure the stopping distance, compute
      a equals v squared over 2 times distance.
- [ ] Perception uncertainty Z_d: tape measure check, person at
      known distances, record the track error.
- [ ] Robot uncertainty Z_r: cart pose error against the tape
      measure, 5 repeats.
- [ ] Plug the SAME measured values into `SHARED_PARAMS.md`,
      `ssm.py`, and the iOS `SafetyParameters`. Re-run
      `python3 tests.py` and the iOS zone check. The zones
      recompute from the formula; quote the recomputed numbers,
      not the assumed 1.70 m, if they change.

### 4. First iOS builds, 10pm, Mac owner, 45 min

Neither Xcode project has been built. There is no Xcode on the
build VM, so this happens on the Mac tonight, not Saturday.

- [ ] PocketNav: open `ios/PocketNav.xcodeproj`,
      build, run on Phone 1. `BUILD.md` flags the 7 least-certain
      API names with fallbacks. Fix what breaks; note what you
      changed.
- [ ] CUT, do not do this (Fri 10:20pm restructure: PocketGuard
      is cut; the PocketGuard Xcode project is not built).
- [ ] Confirm the cart phone streams poses to the laptop receiver:
      `python3 receiver.py --selftest` (expect PASS, 7 records
      round-tripped), then `python3 receiver.py` and the live app.
- [ ] CUT, do not do this (Fri 10:20pm restructure: PocketGuard
      is cut; no watcher app check).
- [ ] If the build fails and cannot be fixed in 45 minutes, cut to
      the Python-only demo path: the bridge replay plus the
      Governor scenario, both already verified. Decide tonight,
      not Saturday.

### 5. Phone tests, 10:30pm, both phones, 30 min

- [ ] App server HTTPS: start `server/app/server.py --https --port
      8000` on the laptop. Open the app on Phone 1 over the LAN
      IP. Trust the self-signed cert (Safari warning, then
      Settings, General, About, Certificate Trust Settings).
      Confirm the mic works and the spectrogram moves. Confirm the
      map loads at `/map3d/map.html` and pins render.
- [ ] Jar live page: open `python/jar/jar_live.html` on Phone 1,
      confirm the mic works with all processing OFF (Wide Spectrum
      mode, never Voice Isolation), and the counter increments on
      a test impulse.
- [ ] Dispatch UI: open `http://<laptop-IP>:8001/dispatch.html`
      on the laptop and on Phone 1. Confirm the queue and the
      ledger load. (Ordering is cut from the demo; do not show
      the orders tab or the savings tab. The demo inhibit button
      is moot now that PocketGuard is cut; skip that check.)
- [ ] Record one real mealworm jar session per
      `python/jar/recording_protocol.md` (10 min infested, 10 min
      control, interleaved, towel-lined quiet box, phone 5 cm from
      the jar). Run `jar_counter.py` on both. The infested vs
      control comparison is the result that goes on stage.
- [ ] Wingbeat: training is DONE (73.9 percent ensemble accuracy,
      macro F1 72.58 percent, n = 3452 test windows; wired into
      the app endpoint via the sidecar). Verify the sidecar runs:
      `bash server/app/run_with_models.sh --https --port 8000`
      and confirm `POST /api/wingbeat` answers with the model,
      not the stub.

### 6. Print markers and tape the course, 11pm, 20 min

- [ ] Print the ArUco markers: `ios/markers/
      markers.html`, 6 markers. Cut them out.
- [ ] Tape the course on the floor where the demo will run. Place
      the hotspot marker at the HS-001 spot. Measure the course
      with the tape measure and write the ground truth distances
      on paper; the ATE table needs them.
- [ ] Test the GPS kill: drape the cloth canopy over the cart,
      confirm the accuracy radius balloons on screen.
- [ ] Test the camera blackout: hand over the lens for 3 seconds,
      confirm the health monitor quarantines the camera and the
      fusion keeps going.

### 7. Charge and pack, 11:30pm, 10 min

- [ ] Charge both phones. Charge the hot spare phone. Charge the
      laptop. Bring all chargers and cables Sunday.
- [ ] Pack: tripod, cart, jars (mealworms plus control), cloth,
      tape measure, printed markers, printed PITCH.md and honesty
      slide, laptop, phones, chargers.
- [ ] Set the Saturday alarm. Sleep matters more than a third
      rehearsal.

## Saturday

- [ ] Morning: CUT the tracker work (PocketGuard is cut). Person
      A: gate verification and eval prep. Person B: wire the
      dispatch outbox consumer and the dashboard. (The inhibit
      sender is cut with PocketGuard.)
- [ ] CUT, do not do this (Fri 10:20pm restructure: the iOS
      caution ring fix is PocketGuard work; PocketGuard is cut).
- [ ] Apply the dispatch goal tolerance fix (gap G2): goal
      tolerance from the hotspot `radius_m`, not the hardcoded
      0.5 m. Re-run `bash server/integration-bridge/run_e2e.sh`.
- [ ] CUT, do not do this (Fri 10:20pm restructure: ordering is
      cut; do not show the savings tab at all).
- [ ] CUT, do not do this (Fri 10:20pm restructure: the
      stationary-person policy is PocketGuard work; PocketGuard
      is cut).
- [ ] Afternoon: kill-test rehearsal (3 runs), live drive
      rehearsal, eval runs. (Occlusion and spray inhibit
      rehearsals are CUT with PocketGuard. Hero sequence metrics
      are CUT; the eval metrics are the fault injection table.)
- [ ] Record the backup clips, one per live element, on the laptop
      local disk: jar count, map orbit, cart drive with the camera
      blackout, UWB moment (if UWB passed), eval screen recording,
      full bridge run. (Inhibit moment and order screen are CUT.)
      Each under 60 seconds. Test each one plays.
- [ ] Night: slides, honesty slide, failure plan. Cut anything not
      in the script. Charge both phones. Prepare the hot spare.
- [ ] Three timed rehearsals before bed, or two rehearsals and
      sleep. Sleep wins ties.

## Sunday morning, finals 1pm

- [ ] Re-run `ingest.py` on the final media set. The Friday file
      is over 24 hours old by finals and the pocketnav loader will
      refuse it. Fresh `generatedAt` is the fix. Read the report:
      zero unlocated is the goal.
- [ ] Re-run `bash server/integration-bridge/run_e2e.sh`. Expect 28 pass,
      0 fail, on the fresh hotspots.
- [ ] Reload the map on the phone. Confirm the badge reads REAL
      DATA, the pins render, and tapping one opens the detail
      panel with a photo.
- [ ] Confirm the PocketNav origin matches the `hotspots.json`
      origin. Copy one waypoint and confirm PocketNav accepts it.
- [ ] Confirm the dispatch queue shows the fresh tasks in the
      right order.
- [ ] Three timed rehearsals of the 5-minute script, with the
      kill tests and the UWB moment, on the real phones.
- [ ] Keep `demo/hotspots-demo.json` as the fallback: if the real
      ingest fails on stage, regenerate the demo file with
      `demo/generate_demo.py` so the timestamp is fresh, copy it
      over `hotspots.json`, and the map still demos, honestly
      labeled DEMO DATA.
- [ ] Arrive early. Run the setup block in DEMO-SCRIPT.md. Breathe.
