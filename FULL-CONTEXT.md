# BiteCount Auto: full context to get everything started

Written Fri Nov 13, 2026, 10:45pm CT. Paste this into any agent (Claude
Code, OpenCode, Cursor, agy) or hand it to a teammate. It is the whole
project in one file. The repo itself has the full docs (see Repo map).

## The event

Precision and Digital Agriculture Hackathon, UIUC, Fri Nov 13 to Sun
Nov 15, 2026. Venue: John Deere Technology Innovation Center, 2021 S
1st St, Champaign. Organizer: Center for Digital Agriculture.
Finals: Sun 1:00pm. Awards 4:00pm. Internal done-o-clock: Sun noon.
Nothing gets touched after noon except the rehearsal. Feature freeze:
Sat 10:00pm.

Judging, 100 points: Agricultural Impact 25, Innovation and
Creativity 20, Technical Implementation 25, Feasibility and
Practicality 15, Usability and Accessibility 10, Presentation and
Demo 5. Half the points are impact plus technical. The demo itself
is only 5 points.

Rules: open-source libraries allowed, APIs allowed, pretrained
models allowed, public datasets allowed. Pre-built projects NOT
allowed. Prototype and workflow is the minimum requirement. Note:
our filter was written this weekend in this repo during the
hackathon, so the pre-built rule is satisfied.

## The track and challenge

Automation, Robotics and Intelligent Machines, Challenge 1
(localization): "How can multimodal navigation and perception data
be used to estimate an agricultural robot's trajectory and maintain
useful localization when one sensing source becomes degraded or
unavailable?" Organizer data is PRIMARY for the scored eval when it
arrives. CitrusFarm (below) is the stand-in until then.

## The final idea

One-liner: "Our robot treats only the trees that need it, and when
a sensor dies it knows whether it can still find them."

Scored core (this is what the judges score):
1. A filter fusing GPS plus wheel odometry plus IMU, with
   per-sensor health checks that quarantine bad sensors.
2. At every target a TREAT / HOLD / STOP-and-fall-back decision
   from the 95 percent position error vs a 5.0 m tolerance
   (DESIGN, the map3d pin radius).
3. Headline metric: wrong-target rate (TREAT decisions where the
   true position was off by more than tolerance), plus treat rate,
   detection latency, and uncertainty calibration coverage.
4. Fault injection on real runs: GPS out 10/30/60 s, wheel slip,
   IMU drift, scored vs RTK ground truth on held-out sequences
   (grouped splits only).
5. Baselines: wheel odometry alone, and naive fusion trusting
   all sensors.
6. Organizer data primary; CitrusFarm is the stand-in.

Kept from the original idea, in their proper place: phone listening
as the mission layer that GENERATES the target list; the live cart
with UWB and live sensor kills (judge picks the kill) as live
proof; UWB, acoustic ranging, barometer, NFC checkpoints, sonar as
stretch modalities; the treatment ledger as the output.

Cut for real: PocketGuard people-tracking as a module (one safety
line only: spray inhibited if a person is near); one-tap ordering;
the rootworm story (data is citrus); the South Farms sim from the
demo flow; the sun compass clip from the 5:00 demo; the stem
contact sensor; the nine-source fusion claim (the filter fuses
three); the laptop health dashboard claim.

Story framing: citrus greening (HLB). $4.4B Florida losses
2012-2016, USDA ARS verified. Never rootworm.

## The team (4 people)

Aneesh Jonnala (repo owner, https://github.com/aneesh223/AgHacks),
Aritro Bhattacharjee (software lead), Aarush Laddha, Ansh Codavalli.
Roles: Aritro owns apps, servers, integration, demo. One friend
owns Arduino plus phone control (Mega, sonar, ESP32-CAM). Other
friend(s) own hardware plus prints (cart, mounts, brackets, wiring,
tape course). Fourth person owns the sim and backup clips.

## Hardware (confirmed)

- Phones: iPhone 17 plus iPhone 16 Pro ONLY. No 17 Pro Max. One
  LiDAR phone (16 Pro is THE BRAIN on the cart). iPhone 17 is THE
  ANCHOR (UWB anchor, chirp emitter, second camera, no LiDAR).
  Both phones have second-gen UWB chips.
- Elegoo Mega 2560 R3 (Arduino Mega clone, bare board, USB-B).
- ESP32-CAM (Sagar's): ESP32-S plus OV2640 camera, Wi-Fi plus BLE,
  microSD, NO USB port. Programming needs a USB-to-serial / FTDI
  adapter. OPEN QUESTION: does the team have one? If not, the
  ESP32-CAM is dead and the fallback is the MacBook bridging the
  sonar on port 8002.
- HC-SR04 ultrasonic sensor (Sagar's). Wires available.
- NO Bluetooth module, NO motors or wheels. Push-cart unless a
  borrowed wheeled base arrives.
- Three 3D printers. Six print designs ready (phone mount,
  sonar bracket, ESP32-CAM mount, Mega plate, ArUco holders,
  gnomon). About 3 h print time, 250 g PLA.
- Lily: Aritro's friend who worked for a robotics group at UIUC
  (likely SIGRobotics, UNCONFIRMED, do not name on a slide until
  confirmed). Borrow ask in order: wheeled base, Raspberry Pi 5,
  depth camera or 2D LiDAR, motor drivers plus battery plus cables.

## The repo

GitHub: https://github.com/aneesh223/AgHacks (private, Aneesh's).
Local clone on Aritro's Mac: ~/Downloads/Agriculture hackathon
(cloned Fri 10:37pm CT). Aneesh's scaffold is pre-reveal (five
directions, Uptime copilot marked likely pick; src/uptime and
src/vision are empty placeholders; scripts/check_stack.py is real).
Our Challenge 1 work merges into the scaffold, it does not replace
it. Muse's GitHub App is NOT installed on the repo, so Muse cannot
push directly; Aneesh must install the app, or the team pushes from
the Mac.

Repo map (after the merge):
- AGENTS.md, TRUTH.md (the verified-facts ledger), README.md,
  PLAN.md, requirements.txt (Aneesh's torch stack plus our
  additions: scipy, librosa, soundfile, pillow, pyserial)
- apps/ios/ : PocketNav Xcode project, UWB plus acoustic Swift
- firmware/arduino/ : Mega sonar sketch, bridge, fusion note, test
- firmware/esp32cam/ : ESP32-CAM sketch (own Wi-Fi AP
  "BiteCountAuto", password in the local `wifi_secrets.h` and not in
  the repo, 192.168.4.1), MJPEG
  stream, sonar API
- server/ : app server (port 8000), dispatch server (port 8001),
  integration bridge
- web/map3d/ : 3D pest map, hotspot ingest, hotspot contract
- python/pocketnav/ : filter, health monitor, TREAT/HOLD/STOP
  gate, fault injection, Challenge 1 eval
- python/jar/ : grain jar impulse counter
- python/forecaster/ : greenhouse yield forecaster (research
  context, cut from the demo)
- python/wingbeat/ : wingbeat classifier plus sidecar
- python/push/ : UWB ranging, acoustic chirp, range fusion, VLM
  place recognition, kill-test demo
- hardware/prints/ : OpenSCAD plus STLs
- datasets/ : fetch scripts plus DATASETS.md (no raw data in repo)
- docs/ : FINAL-IDEA, BUILD-PLAN, VISION, STORY, INTEGRATION,
  DATASETS, PUSH, PHONE-SENSORS, research, sponsors
- .github/ : PR template plus review checklist
- tools/codeindex/ : codebase query CLI (the Graphiti fallback;
  full Zep Graphiti was judged too heavy for this weekend)

Setup: python3.11 -m venv .venv, source .venv/bin/activate,
pip install -r requirements.txt, python scripts/check_stack.py.
Full per-module test commands are in AGENTS.md.

## What is built and verified (numbers with labels)

- Web app (server/app): mobile-first, Listen/Map/Decide tabs,
  live mic 48 kHz, FFT 2048, live spectrogram, real impulse
  counter with 95 percent Poisson intervals. 28/28 Node unit
  tests pass. iPhone getUserMedia needs HTTPS on LAN (server.py
  --https auto-generates a self-signed cert).
- Jar counter (python/jar): bandpass 1500-6000 Hz, Hilbert
  envelope, rolling threshold. PROVED synthetic validation (130
  clips, 130 min): precision 1.000, 0.00 false alarms/min on
  controls, recall 0.999-1.000 at SNR >= 6 dB. Still owed: real
  mealworm jar recordings per the protocol.
- Wingbeat classifier (python/wingbeat): 6 mosquito species,
  24,137 params, HumBugDB. 3-seed ensemble: test accuracy 73.90
  percent, macro F1 72.58 percent (n = 3,452 windows). NEVER
  quote 89-97 percent, that is a different dataset. Wired into
  the app via a sidecar on port 8002: 7 correct, 5 uncertain,
  0 wrong on 12 held-out clips. CoreML conversion in progress.
- Forecaster (python/forecaster): 2nd Autonomous Greenhouse
  Challenge data, 139 team-harvest rows, leave-one-team-out CV:
  GBM MAE 0.164, R2 0.37.
- Dispatch (server/dispatch): hotspot to robot task queue,
  state machine, treatment ledger. 56/56 tests pass. Ordering
  is CUT from the pitch; queue and ledger only.
- 3D map (web/map3d): Three.js, pins by activity, ingest pairs
  audio to photos by timestamp. 32/32 checks pass. GPS caveat:
  chat apps strip GPS from photos, AirDrop keeps it.
- PocketNav (python/pocketnav): integrity layer plus navigation
  core plus iOS app (9 Swift files, UNCOMPILED, no Xcode on the
  Linux VM). KITTI replay: quarantine wins ATE RMSE in all 12
  rows. CitrusFarm (seq 01, MEASURED RTK ground truth): baseline
  3.053 m quarantine vs 3.711 m naive at 0.15 m sigma, quarantine
  wins 17 of 18 cells.
- Challenge 1 eval (python/pocketnav, tolerance 5.0 m, n = 36
  targets): wrong-target rate 0.028 quarantine vs 0.472 naive
  (baseline); treat rate 1.000; 95 percent interval coverage
  0.102 vs 0.95 target (MISCALIBRATED 5x); detection latency
  GPS denial 2.1 s, multipath 1.0 s, blackout 0.1 s, slip and
  drift NOT detected. The gate TREATed a target 55 m off during
  a GPS outage. Fixes in progress: no TREAT while GPS is
  quarantined, 5.15x interval inflation, GPS-innovation
  consistency check. Second CitrusFarm sequence (03_13B_Jackal,
  1707.7 s, 2035.2 m) fetched and converted; eval command:
  python3 run_challenge1.py --organizer-dir
  ../../datasets/citrusfarm/organizer_csv_03 (back up
  results/challenge1 first, it overwrites).
- Mega sonar (firmware/arduino): HC-SR04 on pins 9/10, JSON
  lines at 10 Hz, bridge on port 8002. Verified in simulate
  mode (10.03 Hz). UNTESTED ON HARDWARE. Cut rule: if the tape
  check does not pass at 0.5/1/2/3 m by Sat 2pm, the sonar
  becomes a logged dataset and a slide line.
- UWB ranging: BUILD (sim: 1.08 m final error with range plus
  direction vs 25.05 m coast). Acoustic ranging: BUILD, demo
  gated on the Saturday test. VLM place recognition: STRETCH.
  Magnetic fingerprinting: CUT. Terrain vibration: CUT.
- Pitch deck: build/deck/index.html, 10 slides, speaker notes,
  all numbers sourced.
- World sim: in progress (Three.js scenario player, South Farms).

## Rules that do not bend

1. No em dashes, ever, in any file or output. No en dashes.
2. Every number carries a label: PROVED, COMPUTED, DESIGN,
   SYNTHETIC, ASSUMED, UNTESTED, DEMO. If the eval has not run,
   the number does not exist: write UNMEASURED, never a guess.
3. Grouped splits only, never random rows.
4. TDD: tests first, suite green before any PR.
5. Every PR gets an adversarial review pass by a second agent
   plus a QA suite run. Critical findings block merge.
6. Never claim: species ID from crunching; hearing through
   soil; phone measuring NIR/FTIR/thermal/gas; phone LiDAR
   mapping fields; safety certification or ISO compliance;
   multi-phone sync is hardware-synced; iPhone IMU at 800 Hz;
   UWB replaces GPS; the filter fuses nine sources (it fuses
   three); a purchase happened from a QUOTE; SIGRobotics until
   confirmed.
7. Cuts stay cut: PocketGuard module, one-tap ordering,
   rootworm story. Do not rebuild them.
8. The 5-minute demo flow adds to exactly 300 s (see
   docs/FINAL-IDEA.md). The scored eval is the centerpiece, not
   the hardware.

## What is still running (Fri 10:45pm CT)

- Repo setup coordinator (staging tree, 261 files, 12 MB, being
  transferred to the Mac clone now).
- Gate fixes (no TREAT while GPS quarantined, 5.15x inflation,
  innovation check, re-run eval).
- CoreML wingbeat conversion.
- World sim build.
- Adversarial review swarm (4 reviewers: pocketnav, app stack,
  ML/audio, iOS Swift).
- Done already tonight: pitch deck, second CitrusFarm sequence,
  repo clone on the Mac, tolerance fix (FINAL-IDEA.md now 5.0 m
  everywhere).

## Saturday plan (from docs/BUILD-PLAN.md)

- 8:30am: UWB Swift integration (10:00am cut decision).
- First PocketNav iOS build, final decision Sat 10:00am (if it
  fails, Python-only demo: bridge replay plus eval tables plus
  clips; the scored eval is unaffected).
- 2:00pm: sonar tape test and ESP32-CAM gates (cut rules apply).
- 1:30-3:30pm: protected eval block (full fault matrix plus
  baselines, re-run with fixes, second sequence).
- UWB test 45 min, acoustic test 45 min, VLM eval 20 min.
- 6:00pm: sim / borrowed base / homing / VLM / small-model cuts.
- Evening: kill-test rehearsal (3 runs). Backup recording for
  every live demo moment.
- 10:00pm: feature freeze.
- Small local models (Gemma 2B or Qwen): fine-tune on the Mac
  with MLX, inference on the phone; stretch only, never on the
  critical path. On-phone training is not feasible.

## Open questions needing Aritro

1. FTDI adapter: does the team have one for the ESP32-CAM?
2. Lily: confirm her robotics group and ask the borrow list.
3. Campus media: Aritro's photos/videos/audio from the UIUC walk
   (3-5 spots, 30 s audio, one slow video pan, one photo, place
   name per spot). Drop into web/map3d/incoming/, run ingest.py.
4. Organizer robot data: not yet inspected. Swap procedures are
   in the module READMEs; organizer data is PRIMARY when it
   arrives.
5. GitHub App: Aneesh must install the Muse GitHub App on the
   repo for Muse to push directly. Until then, pushes happen
   from the Mac.
6. What job should the local small model do (likely offline
   place recognition)?
