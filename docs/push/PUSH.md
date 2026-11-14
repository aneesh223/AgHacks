# Challenge 1 push: decisions and verdicts

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15
2026. Automation track, Challenge 1: maintain useful localization
when one sensing source becomes degraded or unavailable. Finals
Sun Nov 15, 1pm CT.

The key insight: the prompt does not say the modalities must be
the organizer's. Every team will fuse camera, depth, and LiDAR.
We fuse those PLUS phone-only modalities nobody else has. This
file records what was evaluated, what was prototyped, what the
team must test on device Saturday, and the exact honest lines
for the pitch.

No em dashes in this file, by team rule.

Labels: PROVED means verified against Apple docs, a cited paper,
or a measured test in this repo. COMPUTED means derived from
PROVED inputs by arithmetic stated in the file. SYNTHETIC means
produced by a simulation in this repo, with the sim conditions
stated. DESIGN means the team's stated operating choice.
UNTESTED ON DEVICE means the code has never run on a phone.
MOCK means a canned response, never a live model call.

Fleet update, Nov 13, 10:06pm CT (MEMORY.md): the team does NOT
have the iPhone 17 Pro Max. Confirmed phones are the iPhone 16
Pro and the iPhone 17, with a third phone unconfirmed. This
changes the three-phone architecture but it does NOT change the
UWB verdict: UWB needs exactly two phones, and both confirmed
phones have second-generation UWB. What changes:
- The brain role moves to the iPhone 16 Pro (it has LiDAR and
  2nd-gen UWB). The iPhone 17 (no LiDAR, 2nd-gen UWB) is the
  watcher and the UWB anchor on the tripod.
- The separate compass phone (Phone 3) is gone unless a third
  phone appears. The sun compass and the second-anchor option
  both depend on that third phone.
- The two-anchor UWB path is BLOCKED with two phones. The
  single-anchor path (range plus direction) is the only UWB
  geometry available, which makes the direction measurement
  even more important. See the fusion section.
- ESP32-CAM confirmed (Nov 13, 10:06pm CT): Wi-Fi plus BLE
  plus OV2640 camera, Mega UART bridge, robot's own Wi-Fi AP.
  If event Wi-Fi client isolation blocks phone-to-laptop
  traffic, the robot's own AP is the fallback network for the
  UWB token relay. The ESP32-CAM has no USB port and needs an
  FTDI adapter to program; if no adapter is available, the Mac
  hotspot is the fallback instead. The ESP32-CAM itself is the
  hardware agent's territory, not this push's.

## Verdicts

| Idea | Verdict | One line |
|---|---|---|
| UWB ranging between iPhones | BUILD | Strongest addition. Last-resort modality, works when GPS, camera, and LiDAR all die. |
| Acoustic two-way ranging | BUILD | Prototype done, sim verified. Demo inclusion gated on the Saturday on-device test. |
| Acoustic homing steering | STRETCH | Joins the demo only if the ranging test passes. |
| VLM semantic place recognition | STRETCH | Recovery fix only. Needs venue Wi-Fi and an API key. |
| Judge-picks-the-kill demo | BUILD | Script change only, zero new hardware, highest demo wow per hour. |
| Velocity state in the fusion filter | BUILD | Highest-value Saturday fusion change, independent of UWB. |
| Magnetic fingerprinting | CUT | Needs a pre-built survey map; outdoor fields have no magnetic structure. |
| Terrain vibration as localization | CUT | Classifies surface type, not position. See the coordination note. |

## The single strongest addition: UWB

UWB ranging between the phones is the single strongest addition.
It answers the Challenge 1 prompt in its own language: when one
sensing source becomes degraded or unavailable, the robot still
knows its distance to a known anchor, by radio, to about 10 cm,
with no GPS, no light, and no visual features. It turns the
two-phone fleet into a positioning network instead of two
separate sensors. The sensor inventory (PHONE-SENSORS.md) reached
the same conclusion independently: UWB is its single best new
idea too.

Verified facts (PROVED, Apple docs and Apple Support, Nov 2026):
- Both confirmed phones have second-generation UWB chips
  (iPhone 15 and later except the 16e and 17e). The iPhone 16
  Pro and the iPhone 17 both qualify, so both support Extended
  Distance Measurement (EDM) in iOS 17+.
- EDM is negotiated automatically when both peers have
  second-generation chips. There is no explicit enable flag.
  One EDM session per device at a time.
- Distance accuracy is about 10 cm by time of flight
  (Estimote: "down to few inches (10cm) precision").
- Legacy NearbyInteraction works best within 9 m, portrait,
  facing each other with the back camera, clear line of sight.
  Apple's sample quality estimator uses a 50 m max distance;
  treat 50 m as the quality-gated ceiling, not a promised
  operating range.
- Direction is a unit vector from angle of arrival, available
  only when the peer is in the narrow forward cone. Direction
  is nil when the peer is behind the phone. On iPhone 14 and
  later, direction uses camera assistance (sensor fusion with
  ARKit), so direction degrades when the camera is covered.
  Distance (time of flight) does NOT need the camera. This is
  the fact the kill-test demo depends on.
- Discovery tokens are exchanged over a channel of the app's
  choice. This push uses the laptop token relay (port 8766),
  because event Wi-Fi client isolation breaks
  MultipeerConnectivity discovery silently.
- The app needs NSNearbyInteractionUsageDescription in
  Info.plist and the Nearby Interaction capability in Xcode.
  No special Apple approval is needed for peer ranging. NI
  sessions need the app in the foreground.

What was prototyped:
- `uwb/UWBRanging.swift`: NISession plus NINearbyPeerConfiguration,
  capability checks including supportsExtendedDistanceMeasurement,
  token exchange via the laptop relay with NSKeyedArchiver,
  Apple-pattern quality estimator (8+ samples in 2 s, within
  50 m), UWBRecord following the PocketNav Models.swift envelope.
  UNTESTED ON DEVICE.
- `uwb/token_relay.py`: stdlib HTTP server on port 8766, POST and
  GET discovery tokens, peer listing, token rotation overwrite.
  Self-test passes 7 of 7 checks.
- `fusion/range_fusion.py`: linearized range update for the
  existing ComplementaryFilter, direction fix via the loop-closure
  update, UWB health score mirroring Apple's sample quality rule.
  18 tests passing, including a regression guard for the sign bug
  found during development (the gradient of predicted range wrt
  position is -u, so the update is p -= K * residual; the plus
  sign caused positive feedback and errors near 1e83).
- `uwb/UWB-TEST.md`: 45-minute Saturday test plan with pass
  criteria (distance median error under 0.3 m at 5 m; direction
  within 15 degrees at 3 m when available; distance still
  available with the camera covered).

What the simulation proved (SYNTHETIC, dead-drive sim, 5 seeds
each, robot drives +x at 0.5 m/s, VIO and GPS killed at t=10 s,
anchor at (15,-5,0), 5 Hz ranges):
- Coast only, no range: final error mean 25.05 m, RMS 14.50 m.
- UWB range only (sigma 0.10 m): final error mean 28.92 m, RMS
  14.39 m. Single range to one anchor does NOT bound the error
  of the position-only filter. It constrains radial error but
  tangential error grows unbounded and the coast model pins the
  estimate on the near side of the range circle.
- UWB range plus direction (10 degree sigma): final error mean
  1.08 m, RMS 0.74 m. Direction is what makes single-anchor UWB
  a position fix.
- Acoustic range only (sigma 0.20 m): final error mean 29.52 m.
  Same observability limit.

The honest pitch line: "When GPS, camera, and LiDAR all die,
the robot still knows its distance to base by radio, to about
10 centimetres." Never say "UWB replaces GPS." One anchor
constrains the radial direction, not full position, unless
direction is available.

## Velocity state in the fusion filter: BUILD

The constant-velocity sim (`fusion/cv_range_sim.py`, standalone
6-state filter, SYNTHETIC, 5 seeds) shows the velocity state is
worth more than any single sensor:
- CV coast only: final error mean 7.46 m, RMS 4.60 m. The
  velocity state alone is worth about 3x vs position-only coast
  (25.05 m).
- CV plus one anchor: final error mean 5.40 m, RMS 3.16 m.
  Modest help; tangential error still weakly observable.
- CV plus two anchors at (15,-5) and (25,6): final error mean
  1.58 m, RMS 1.01 m. Two anchors plus a velocity state bounds
  range-only error.
- CV plus one anchor, acoustic sigma 0.20 m: final error mean
  5.33 m, essentially the same as UWB sigma 0.10 m, because the
  limit is geometry and observability, not range noise.

Design implications:
- Adding a velocity state to the PocketNav filter is the
  highest-value Saturday fusion change, independent of UWB.
  The current filter is position-only with no velocity state
  and no orientation estimate.
- Direction is the critical UWB measurement. Range-only UWB
  needs two anchors to bound error; range plus direction
  bounds it with one.
- Two anchors is the range-only path: Phone 3 as a second
  ground anchor trades the sun compass. BLOCKED as of Nov 13,
  10:06pm CT: the team has two confirmed phones, not three.
  The two-anchor path returns only if a third phone appears.
- Caveat: the sim is straight-line constant-speed driving.
  Turns degrade the constant-velocity model.

## Acoustic two-way ranging: BUILD (gated on Saturday test)

The method is BeepBeep (Peng et al., SenSys 2007, PROVED):
each phone emits a chirp and records itself; each phone counts
samples between its own beep and the peer's beep in one input
stream, so no clock sync is needed; the two intervals are
averaged and the emission offset cancels exactly. Mind the Gap
(arXiv 2008.13564, 2020, PROVED) achieved median absolute error
8.5 cm with near-ultrasound plus BLE, decentralized, no sync,
tested on 20+ phone models including iOS.

What was prototyped:
- `acoustic/acoustic_ranging.py`: BeepBeep-style two-way ranging
  sim plus homing controller sim. Chirp 19 to 21 kHz, 50 ms,
  48 kHz sampling, Hann windowed. Two bugs found and fixed
  during development: the detection minimum peak separation was
  one full chirp length, which merged beeps closer than that
  (fixed to half a chirp, justified because the chirp
  autocorrelation main lobe is about 24 samples); the detection
  height threshold 0.15 of max deleted the peer beep at 8 m
  (fixed to 0.05, justified because Hann-windowed chirp
  sidelobes sit near -30 dB, 0.03). Default emission offset
  changed from 0.05 s to 0.10 s.
- `acoustic/test_acoustic.py`: 10 tests passing (chirp band,
  detection, ranging accuracy, offset cancellation, zero-offset
  fail-safe, multipath, homing).
- `acoustic/ChirpHoming.swift`: AVAudioEngine sketch, 48 kHz,
  measurement mode, self-recording plus sample counting.
  UNTESTED ON DEVICE.
- `acoustic/ACOUSTIC-TEST.md`: Saturday test plan (spectrum
  check, tape-measure ranging at 1/3/5 m, multipath indoors vs
  outdoors, homing trial, interference check vs the jar
  counter). Pass criteria: median ranging error under 0.5 m at
  5 m, homing arrives 2 of 3 trials.

Sim results (SYNTHETIC, 20 trials per cell):
- Ranging median error: -0.007 m at 1 m, -0.006 m at 3 m,
  -0.005 m at 5 m, -0.004 m at 8 m. Zero misses at SNR 10 and
  20 dB. The small consistent negative bias is about 1 sample
  (7.1 mm) of peak-index quantization.
- Offset cancellation: offsets 0.10, 0.20, and 0.50 s all give
  median error -0.005 m. Offset 0.00 s gives zero detections
  (beeps overlap, expected failure). The protocol REQUIRES a
  deliberate emission offset coordinated over Wi-Fi.
- Multipath (one wall echo 5 ms late, 0.3 amplitude): median
  error -0.005 m, zero misses.
- Homing (beacon at (12,4), robot starts (0,0), range-rate
  steering): 10 of 10 success, mean 30 s to arrive (min 24,
  max 37), mean path 15.2 m vs 12.65 m straight line (1.2x).
  SYNTHETIC, stationary beacon, no obstacles, perfect heading
  control.

The honest pitch line: "The robot can also find its way home
by sound. One phone chirps above hearing, the other drives
toward it. In simulation the range error is under a
centimetre; the Saturday test will tell us the real number."

Note on the inventory label: PHONE-SENSORS.md rates the
speaker chirp STRETCH ("prototype Saturday morning; cut if the
chirp is not detectable at 3 m"). This push rates acoustic
ranging BUILD because the prototype and simulation are done.
The action is the same either way: demo inclusion is gated on
the Saturday on-device test. If the chirp is not detectable at
3 m in the venue, acoustic ranging is cut from the demo and
the pitch does not mention it.

## Acoustic homing steering: STRETCH

The homing controller sim works (10 of 10, SYNTHETIC), but it
assumes a stationary beacon, no obstacles, and perfect heading
control. The real trial has a human pusher and real steering
lag. Homing joins the demo only if the ranging test passes AND
the homing trial arrives 2 of 3 times. If it fails twice, cut
it and keep ranging only.

## VLM semantic place recognition: STRETCH

When metric localization fails, a vision language model names
the location from the camera image as a coarse position fix.
The prototype is done and tested in mock mode, but it needs
venue Wi-Fi and an API key, and farm rows look identical, so
it only ever answers "which field am I in", never "which row
am I in".

What was prototyped:
- `vlm/vlm_place.py`: GPT-4o, detail low, JSON mode, landmark
  list with real coordinates for John Deere TIC
  (40.11038/-88.235456) and South Farms (40.05894/-88.233207),
  mock mode, OPENAI_API_KEY from env only, gating (only when
  pose sigma over 10 m, max once per 30 s), cost accounting.
  11 tests passing.
- `vlm/VLM-EVAL.md`: Saturday eval protocol (connectivity,
  10-photo accuracy test, latency, rows test).

Key facts (PROVED, Sep 2026 sources):
- GPT-4o detail low is a flat 85 tokens per image. GPT-4o
  input is $2.50 per 1M tokens. One call is about $0.001 to
  $0.002. Cost is not the constraint.
- GPT-4o-mini trap: 25,522 input tokens for one 1024x768 image
  at default settings, 32x more than GPT-4o's 786, making the
  "cheap" model about 95% more expensive per image. If the
  team switches to mini, detail low is mandatory.
- GPT-4o latency p50 0.7 to 1.2 s for a paragraph on a 900x600
  JPEG (n4n.ai measured). Fine for a recovery fix gated to
  once per 30 s, useless for real-time navigation.
- The fix sigma is always 15 m (DESIGN), no matter how
  confident the model sounds. Confidence gates whether the fix
  is used at all (below 0.6, no fix); it never shrinks the
  sigma. A landmark name outside the fixed list produces NO
  fix, never an invented coordinate.

The honest pitch line (if the eval passes): "We added a
last-resort fix: when every metric sensor is dead, the robot
can look at a photo and ask a vision model which landmark it
is seeing. It is a 15-metre fix, not a 15-centimetre fix, and
it only fires when the robot is already lost."

## Judge-picks-the-kill demo: BUILD

`KILL-TEST-DEMO.md` replaces the fixed kill sequence in
VISION.md (2:20 to 3:20) with a 90-second block where a judge
chooses which sensor dies live. Six printed cards: camera
blackout, GPS denial, LiDAR dropout, magnetometer corruption,
UWB block, and the gauntlet (all at once). Rules: the watcher
phone and the spray inhibit path are never kill targets. The
health monitor already quarantines dead sources, so this is a
script change only, zero new hardware.

Cards 5 and 6 (UWB block, gauntlet) only exist if the UWB
test passed Saturday. If a kill does not actually kill the
sensor, the presenter says so out loud and uses the software
kill switch labeled SIMULATED. Honesty about a failed kill is
worth more than a faked one.

## Magnetic fingerprinting: CUT

Needs a pre-built survey map (labor-intensive walking survey,
multiple passes). The signal comes from ferromagnetic building
structure distorting Earth's field, so outdoor fields have no
magnetic structure to fingerprint. Typical accuracy is 1 to
3 m indoors (RTLS Alliance), worse than UWB anyway. Robot
motors corrupt the magnetometer. PHONE-SENSORS.md agrees:
CUT fingerprinting outdoors, BUILD the compass. No conflict.

## Terrain vibration as localization: CUT

Proprioceptive terrain classification is real (Brooks and
Iagnemma vibration power spectral density; JPL Turmon et al.
150 Hz IMU clustering; GRIP project fusing IMU plus mic). It
classifies surface type (gravel vs grass vs flat), not
position. GRIP found asphalt vs polished tile
indistinguishable. The phone IMU caps at 100 Hz (50 Hz
Nyquist). The demo cart is hand-pushed, so the vibration
signal is confounded by the pusher.

Coordination note: PHONE-SENSORS.md rates the IMU terrain
classifier STRETCH, not CUT. There is no conflict. The
inventory's STRETCH is for surface classification ("what am I
rolling on"), which is a real and testable capability. This
push's CUT is specifically for terrain vibration as a
LOCALIZATION source ("where am I"), which it cannot answer.
The haptic active probing work (Taptic Engine tapping the
ground, accelerometer reading the response, wet vs dry vs
concrete) is owned by the sensor inventory agent in
PHONE-SENSORS.md section 7. This push does not duplicate it.

## Coordination with PHONE-SENSORS.md

The sensor inventory agent delivered `PHONE-SENSORS.md`
(1,052 lines, 18 capabilities) in parallel. Overlaps and
agreements:
- UWB: both files independently name it the single strongest
  addition. The inventory's UWB section references this push's
  fusion module. Pass criteria differ slightly (inventory:
  mean error under 20 cm at 3 m line of sight; this push:
  median error under 0.3 m at 5 m). Both apply; the stricter
  one is the headline.
- Acoustic chirp: inventory STRETCH, this push BUILD for the
  prototype with demo inclusion gated on the Saturday test.
  Same action, different label. The inventory's cut rule
  applies: cut if the chirp is not detectable at 3 m.
- Magnetic fingerprinting: both CUT outdoors. Agreed.
- Terrain vibration: inventory STRETCH as a classifier, this
  push CUT as a localization source. No conflict; different
  questions.
- Haptic active probing: owned by the inventory (section 7,
  STRETCH, EXPERIMENTAL). This push defers to it and does not
  duplicate it.

The inventory also adds three capabilities this push did not
evaluate, and the team should consider them Saturday:
- NFC ground checkpoints (STRETCH): absolute position fixes
  for under a dollar a tag, no calibration, no power, no
  drift. Complements UWB: NFC bounds VIO drift at known
  points, UWB holds during total failure.
- Barometer fusion (BUILD): the Z axis GPS is worst at,
  nearly free. One API, already logging on Phone 3.
- Vision optical flow plus QR checkpoints (BUILD): a
  VIO-independent motion cue and camera-readable absolute
  fixes, both on-device.

Hardware note (confirmed Nov 13, 10pm CT, MEMORY.md): Sagar
has an HC-SR04 ultrasonic sensor. The buildable hardware is
the Mega plus wires plus HC-SR04, phones as brains, push-cart
(no drivetrain). The HC-SR04 measures distance to the nearest
obstacle in front of it, not distance to a known anchor, so
it is an obstacle sensor, not a localization source. It is
the inventory agent's territory, not this push's.

## Saturday test schedule (merged)

Follow the inventory's schedule in PHONE-SENSORS.md, with this
push's tests slotted in:
1. UWB range test, 45 min (this push, UWB-TEST.md). First,
   because everything else depends on whether UWB works.
2. NFC drive-over test, 20 min (inventory item 11).
3. Barometer test, 35 min (inventory item 9).
4. Acoustic chirp test, 45 min (this push, ACOUSTIC-TEST.md).
5. Terrain roll test, 30 min (inventory item 6).
6. Haptic probing test, 60 min hard cap (inventory item 7).
7. Vision QR and optical flow test, 30 min (inventory item 15).
8. Multipeer no-router test, 20 min (inventory item 18).
9. 240fps vibrometry test, 30 min (inventory item 4).
10. VLM eval, 20 min (this push, VLM-EVAL.md). Needs venue
    Wi-Fi and an API key; run it whenever the laptop is idle.
11. Kill-test rehearsal, 3 runs (this push,
    KILL-TEST-DEMO.md). Saturday evening.

## Files in this push

- `PUSH.md` (this file): decisions and verdicts.
- `README.md`: index of the push directory.
- `KILL-TEST-DEMO.md`: judge-picks-the-kill demo format.
- `PHONE-SENSORS.md`: sensor inventory (parallel agent).
- `uwb/UWBRanging.swift`: NearbyInteraction session manager.
  UNTESTED ON DEVICE.
- `uwb/token_relay.py`: laptop token relay, port 8766.
  Self-test 7 of 7 passing.
- `uwb/UWB-TEST.md`: Saturday UWB test plan.
- `fusion/range_fusion.py`: range update, direction fix, UWB
  health score. 18 tests passing.
- `fusion/cv_range_sim.py`: constant-velocity range sim.
- `fusion/test_range_fusion.py`: 18 tests, all passing.
- `acoustic/acoustic_ranging.py`: BeepBeep ranging sim plus
  homing controller sim.
- `acoustic/test_acoustic.py`: 10 tests, all passing.
- `acoustic/ChirpHoming.swift`: AVAudioEngine chirp sketch.
  UNTESTED ON DEVICE.
- `acoustic/ACOUSTIC-TEST.md`: Saturday acoustic test plan.
- `vlm/vlm_place.py`: GPT-4o place recognition with mock mode.
  11 tests passing.
- `vlm/test_vlm_place.py`: 11 tests, all passing.
- `vlm/VLM-EVAL.md`: Saturday VLM eval protocol.

Total verified checks: 46 (18 fusion, 10 acoustic, 11 VLM,
7 relay). All passing as of Fri Nov 13, 2026, 10:06pm CT.
