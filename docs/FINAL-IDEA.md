# BiteCount Auto: the final idea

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

Precision and Digital Agriculture Hackathon, UIUC, Nov 13-15 2026.
Automation, Robotics and Intelligent Machines track, Challenge 1
(localization) CONFIRMED Fri Nov 13, 10:09pm CT. Finals Sun Nov 15,
1pm CT.

FLEET CONFIRMED Fri Nov 13, 10:08pm CT: iPhone 16 Pro plus base
iPhone 17. No iPhone 17 Pro Max. One LiDAR phone only, the 16 Pro.
Plus ESP32-CAM, Elegoo Mega 2560 R3, one HC-SR04 sonar sensor, and
access to three 3D printers (all confirmed Fri Nov 13, 10:06pm CT).

No em dashes in this file, by team rule. Labels: PROVED means
measured on cited public data, a cited paper, a supplier page, or
our own run on ground truth. COMPUTED means derived from PROVED
inputs by code in this repo. DESIGN means the team's stated
operating choice. ASSUMED means a stated assumption with a value
and a reason. UNTESTED means specified but not yet run on hardware.
SYNTHETIC means generated data, never a measurement. DEMO means
demo hotspot data, never a real measurement.

## FINAL-IDEA-STATUS (coordinator, Fri Nov 13, 10:22pm CT; do not pitch from this section)

Built and verified: the full BiteCount Auto pipeline runs end to
end, 28 of 28 integration checks (docs/INTEGRATION.md). The
wingbeat classifier is trained (73.9 percent ensemble, HumBugDB,
n = 3452) and wired into the app endpoint, 7 of 12 demo clips
right, 5 honest uncertain, 0 wrong. CitrusFarm and AGHRI evals
are done with real farm data (datasets/DATASETS.md). The ESP32-CAM
firmware is written in firmware/esp32cam/ (sketch, README, TEST.md),
review-only, never compiled, never run on hardware. The 3D
prints are designed and rendered to STL in hardware/prints/stl/
(all six parts, geometry-verified). The UWB and acoustic Swift
prototypes exist in ios/uwb/ and python/push/acoustic/.

REDIRECT, Fri Nov 13, 10:20pm CT (friend's stress test, adopted
as the scored core): this doc is restructured around the scored
core: a filter fusing GPS plus odometry plus IMU with
per-sensor health checks that quarantine bad sensors; a
TREAT / HOLD / STOP-and-fall-back decision at every target
based on the 95 percent position error vs a set tolerance;
headline metric wrong-target rate, plus treat rate and
detection latency; fault injection on real runs (GPS out
10/30/60 s, wheel slip, IMU drift) scored vs RTK ground truth
on held-out sequences; baselines wheel-odometry-alone and
naive fusion; organizer data primary, CitrusFarm stand-in.
Kept: phone listening as the mission layer that generates the
target list; the live cart with UWB and live sensor kills as
the live proof; UWB, acoustic ranging, barometer, NFC
checkpoints, sonar as extra modalities in the stretch layer;
the treatment ledger as the output.

Cuts from the redirect: PocketGuard as a module (one safety
line only: spray inhibited if a person is near; the tracker
code stays in build/pocketguard/ but is not part of the
entry); one-tap ordering (the ledger is the output, not order
cards); the rootworm story (the data is citrus; the story is
citrus greening, USDA ARS $4.4B, see section 6); the South
Farms sim from the demo (corn plots do not fit the citrus
story; the CitrusFarm table carries the evidence); the sun
compass clip from the 5:00 (demoted to the stretch layer, the
recorded clip stays in the repo). The iPhone 17 is now THE
ANCHOR (UWB anchor plus chirp emitter), not the watcher.

Untested on hardware: ESP32-CAM firmware (first compile on the
MacBook, first run Saturday); Mega sonar sketch and bridge
(first run Saturday, tape check is the 2pm cut gate); both iOS
apps (never compiled, no Xcode on the build VM, Saturday
critical path); UWB range test; acoustic chirp test; sun
compass outdoor test and the shadow-detection code (no code
exists yet, Saturday build job, Python on the laptop); the
full judge-picks-the-kill rehearsal (three runs Saturday
evening per KILL-TEST-DEMO.md).

Not built yet (Saturday code jobs): the TREAT / HOLD / STOP
gate (no code exists; the filter tracks variance but exposes
no uncertainty accessor, so the gate needs a small addition
to python/pocketnav/pocketnav/fusion.py plus a new
gate module); the wrong-target rate, treat rate, detection
latency, and coverage metrics (no code exists; new eval code
in the pocketnav harness); the fault-injection extension
(timed GPS outages, wheel slip, IMU drift as VIO degradation);
the wheel-odometry-alone baseline (naive fusion already
exists). NO NUMBER for any of these metrics exists yet. The
doc shows the method and the table template, never a number.

Open question 1, phones: ANSWERED. Fleet confirmed Fri Nov 13,
10:08pm CT as iPhone 16 Pro plus base iPhone 17. No 17 Pro Max.
One LiDAR phone only, the 16 Pro.
Open question 2, FTDI adapter: OPEN. The ESP32-CAM has no USB
port and needs an FTDI adapter (3.3V logic) to program. Does
the team have one in hand? If not, the ESP32-CAM cannot be
programmed at all, and the fallback is venue Wi-Fi or a phone
hotspot with the MacBook bridging the sonar on port 8002.
Open question 3, ESP32-CAM firmware: LANDED, review-only. The
sketch exists and passed a careful review (one real bug found
and fixed, a frame-buffer use-after-free). First compile and
first run are Saturday jobs.
Open question 4, Lily borrow: UNCONFIRMED. The SIGRobotics /
LeKiwi identification of "Sega Robotics" is unconfirmed, and
no borrow is in hand. Confirm with Lily before naming the
group on a slide. The push-cart fallback stands no matter what.

Cuts and fixes from the red-team passes (coordinator as judge,
farmer, robotics engineer, feasibility skeptic; the merged
version was attacked, not the old one):
- CUT the claim that the fusion layer takes nine sources. The
  evaluated filter fuses three inputs (odometry increments,
  GPS fixes, loop closures) and monitors LiDAR health; UWB is
  a written prototype; acoustic, sonar, barometer, sun, and
  NFC/QR are specified with Saturday tests. The doc says so in
  tiers.
- CUT the claim that a laptop dashboard shows live health and
  pose. There is no laptop dashboard: the receiver prints
  records to a console and logs JSONL, and the health UI lives
  on the brain phone. The demo projects the receiver console
  and shows the phone screen.
- CUT the stem contact sensor from the mission loop. It is a
  documented design with no piezo disc in hand, not part of
  the Sunday demo.
- CUT the friend's shorthand "GPS plus odometry plus IMU" as
  a flat claim. The IMU contributes through the VIO pipeline
  on the phone; the CitrusFarm IMU stream is not consumed by
  the current filter. The doc states the IMU's real role.
- FIXED the demo timings twice; the current flow adds up to
  exactly 5:00 (see the demo section).
- FIXED "the cart drives" to push-cart language everywhere in
  the demo script. The cart is pushed by hand.
- FIXED the honesty slide's stale species line: the wingbeat
  endpoint is live, so species fields show a species above
  0.50 confidence and "uncertain" below it, not empty.
- FIXED the UWB anchor direction: the anchor phone is static
  on its tripod; the brain ranges to it.
- SOFTENED the ESP32-CAM second-view claim: a cart-mounted
  camera confirms a person or obstacle in front of the cart;
  it does not cover the tripod's occlusions.
- RECONCILED the print section with hardware/prints/PRINT-LIST.md:
  two phone mounts, the three-printer schedule, the 3-hour
  makespan, the drop order, and the measure-first caveats.
- KEPT the friend's one-liner after attack: every word is
  defended in the doc against the evidence, and the treatment
  is labeled a logged handoff, not a liquid.

## The one-liner (debate-ready, hand this to a friend)

Our robot treats only the trees that need it, and when a sensor
dies it knows whether it can still find them.

Why this wording is defensible, word by word: "treats only the
trees that need it" is the listening mission plus the decision
gate: the phone hears pests and generates the target list, and
the gate treats a target only when the 95 percent position
error is inside tolerance, so the robot never treats a tree it
cannot confidently find. "When a sensor dies it knows whether
it can still find them" is the integrity layer plus the gate:
health checks quarantine the dead sensor, the filter's
uncertainty grows honestly, and the gate turns that
uncertainty into a decision (TREAT, HOLD, or STOP). The
treatment on stage is a logged handoff, not a liquid, and the
doc says so. Nothing in the one-liner claims species ID from a
crunch, hearing through soil, self-driving, or safety
certification. "Trees" is the citrus framing: the eval data is
a real citrus grove robot (CitrusFarm), and the demo course
uses hotspot pins standing in for trees, which the script
says out loud.

### Debate-ready context (the 30-second version)

What it is: a Challenge 1 localization entry with a pest
mission on top, scored like an experiment. The robot is a push
cart carrying one LiDAR phone, a second phone as a radio
anchor on a tripod, an ESP32-CAM radio and camera, and a Mega
sonar node. It hears pests, turns the listening sessions into
a target list, navigates to each target through failing
sensors, and at every target decides TREAT, HOLD, or STOP
based on whether it actually knows where it is.

How it works: a filter fuses odometry, GPS, and loop closures
with per-source health checks that quarantine a bad sensor in
1.0 s (DESIGN). The filter tracks its own uncertainty. At each
target the gate compares the 95 percent position error to a
5.0 m tolerance (DESIGN, the map3d pin radius): inside tolerance, TREAT; outside
but still tracking, HOLD; lost, STOP and fall back. Every
decision goes in the treatment ledger.

Why it wins: it answers the Challenge 1 prompt in the prompt's
own words, with a scored core (wrong-target rate on held-out
sequences vs RTK ground truth, against two baselines), with
modalities no other team has (UWB radio ranging, acoustic
chirp homing, sonar, sun compass), and with a live test the
judges control (they pick which sensor dies). Then the pest
mission makes the localization useful, which is the prompt's
own word for what localization must stay.

Honest risks: the cart is pushed by hand, not self-driving.
The gate and its metrics do not exist yet; they are Saturday
code jobs, and no wrong-target rate number exists until the
Saturday eval runs. The ESP32-CAM and Mega code are UNTESTED
on hardware. The wingbeat species accuracy is 73.9 percent,
not the 89 to 97 percent from published lab data. The safety
interlock in this version is one line plus the operator's kill
switch, not an automated tracker. All of these are stated on
the honesty slide, not hidden.

## The 60-second pitch

Citrus greening has cost Florida $4.4 billion in lost
production in five years, and it is spread by an insect the
size of an aphid. Growers spray whole groves on a schedule
because they cannot tell which trees have the pest, and they
cannot tell whether the robot they sent is even at the right
tree.

So we built a robot that listens and knows where it is. The
phone hears the pests and makes the target list: these trees,
not the whole grove. The robot navigates to each target, and
when a sensor dies mid-route the integrity layer quarantines
it and keeps going on the rest. At every target the robot
asks one question: do I know where I am well enough to treat
this tree? If yes, it treats. If no, it holds. If it is lost,
it stops and says so. Every decision goes in a ledger the
farmer can audit.

The whole loop works, live, on hardware the farmer already
owns, plus a camera board and a sonar sensor that cost less
than lunch.

## Why this wins Challenge 1 specifically

The Challenge 1 prompt asks how multimodal navigation and
perception data can estimate a robot trajectory and maintain
useful localization when one sensing source becomes degraded
or unavailable. Every element of this entry maps to the
prompt's exact words:

- "Multimodal navigation and perception data": the evaluated
  filter fuses three inputs (odometry increments, GPS fixes,
  ArUco loop closures) and health-monitors a fourth (LiDAR
  confidence), and the design extends to ten sources across
  four physical channels (vision, radio, sound, inertial): a
  written UWB range-update prototype, plus acoustic chirp
  ranging, sonar range, barometer altitude, sun-compass
  heading, and NFC/QR checkpoints, each specified with a
  Saturday test that can kill it. The honest shape of the
  claim is three fused and measured, one monitored, one
  prototyped, five specified, all inside the same
  integrity-layer design, not the camera plus depth plus
  LiDAR every other team fuses. See the stretch section below.
- "Estimate a robot trajectory": the output is a trajectory
  with an uncertainty attached, evaluated as ATE RMSE against
  RTK-derived ground truth on a real farm robot (CitrusFarm
  seq 01, 1286.7 s, 1534.0 m path, n = 12869 poses per run,
  MEASURED). Not a pose snapshot. A trajectory over 21
  minutes of driving.
- "Maintain useful localization": useful means the robot still
  makes the right treatment decision. The CitrusFarm eval
  shows quarantine beating naive fusion in 17 of 18
  config-by-scenario cells (COMPUTED), and the KITTI run shows
  quarantine confirming 5 of 5 hotspots against 3 of 5 for
  naive fusion (COMPUTED). The scored core goes one step
  further: the TREAT / HOLD / STOP gate turns localization
  quality into a decision, and the headline metric is the
  wrong-target rate, the fraction of TREAT decisions where
  the robot was actually off by more than tolerance. Useful
  is measured in correct decisions, not just in metres.
- "When one sensing source becomes degraded or unavailable":
  the integrity layer is built for exactly this sentence.
  Each source gets a health score, a source that disagrees
  gets quarantined in 1.0 s, and a source that stays healthy
  for 2.0 s is reintegrated (DESIGN). The eval covers
  degradation scenarios plus timed fault injection (GPS out
  10/30/60 s, wheel slip, IMU drift). The live demo lets a
  judge pick the dead source, which is the prompt's sentence
  turned into a test.

The pest mission is what makes the localization useful rather
than ornamental. A trajectory number on a slide is a result; a
robot that navigates to the tree it heard, treats only that tree,
and stops when it cannot find it is a decision. The prompt
says "useful localization", and usefulness is decided by what
the robot does with the position, not by the position alone.
That is why the listening is in the entry at all, and why it
sits second, not first: localization is the entry, listening
is the reason the localization matters.

## 1. The localization core: the integrity layer (the hero)

The product is not a sensor. It is the layer that watches the
sensors. Every other team in the room will fuse camera, depth,
and LiDAR and hope nothing breaks. This entry assumes
something breaks, notices it, and keeps going.

How it works: each sensing source streams measurements with a
health score. The health monitor compares sources against each
other and against their own recent history. A source that goes
stale, jumps, or disagrees with the rest is quarantined in 1.0 s
(DESIGN): its measurements stop entering the fusion, and the
pose keeps going on the survivors. A source that stays healthy
for 2.0 s is reintegrated (DESIGN). The fused pose carries an
uncertainty that grows when sources die and shrinks when they
recover, so the robot always knows how much it knows. The
audience watches the failure being handled on two screens: the
brain phone's own health UI, and the laptop receiver console,
which prints each health and quarantine event as it arrives and
is projected during the demo. There is no separate laptop
health dashboard; the console plus the phone screen are the
display, and the Saturday rehearsal confirms the quarantine
event appears within 2 seconds of the kill.

What the filter fuses, honestly: the evaluated Python filter
propagates on odometry increments (wheel odometry on the farm
robot in the CitrusFarm eval, VIO increments on the phone
cart), corrects on GPS fixes and ArUco loop closures, and its
health monitor watches GPS, VIO/odometry, and LiDAR (SOURCES
= gps, vio, lidar, in
python/pocketnav/pocketnav/health.py). The iOS app's
health monitor watches the same three. The IMU contributes
through the VIO pipeline on the phone: ARKit fuses the camera
and the IMU into the VIO increments the filter consumes. The
CitrusFarm IMU stream exists in the dataset but is not
consumed by the current filter as an independent input, and
the doc does not claim it is. IMU drift is injected in the
fault harness as VIO degradation (see section 3). UWB has a
written range-update prototype in python/push/fusion/ that is
not yet wired into the filter. Acoustic chirp ranging, sonar
range, barometer altitude, sun-compass heading, and NFC/QR
checkpoints are specified with Saturday tests; they join the
filter only after their tests pass. The doc never claims a
fusion that is not wired.

What the layer never does: it never claims ARKit is our SLAM
system. ARKit is Apple's VIO, one input among many. It never
treats a GPS fix as truth; the accuracy radius is the
measurement variance. It never silently trusts a dead sensor,
which is the naive failure mode the eval measures.

Why this is the direct answer to the prompt: the prompt asks
what happens when one sensing source degrades. The integrity
layer is the mechanism that answers, the CitrusFarm eval is
the measurement that proves it, the decision gate is the
reason the answer matters, and judge-picks-the-kill is the
live demonstration that the mechanism works on hardware the
team did not pre-script. Four layers of the same answer:
mechanism, measurement, decision, live test.

## 2. The decision gate: TREAT / HOLD / STOP (the scored core)

Localization that drives no decision is a number on a slide.
The gate is the decision. At every target the robot asks one
question: do I know where I am well enough to treat this
tree? The answer is a rule, not a feeling, and the rule is
scored.

### The rule

The filter tracks its own uncertainty as a per-axis variance.
The gate turns that variance into a 95 percent position error:
2 times the square root of the largest horizontal variance,
in metres (DESIGN). At each target the gate compares the 95
percent error to a tolerance of 5.0 m (DESIGN, the map3d pin
radius; the team can tighten or loosen it on stage and show
how the decision changes):

- TREAT: 95 percent error at or under 5.0 m. The robot is
  confident enough to treat this target. The decision is
  logged with the error, the tolerance, and the timestamp.
- HOLD: 95 percent error over 5.0 m, but the filter is still
  tracking (at least one healthy source, error bounded). The
  robot holds position, keeps listening, waits for a better
  fix. It does not treat. The decision is logged.
- STOP and fall back: the filter is lost (no healthy source,
  error unbounded or the pose has coasted past a sanity
  bound). The robot stops, falls back to the last known good
  position, and reports the failure. It does not treat. The
  decision is logged.

The gate is the honest version of "useful localization". A
filter that reports a position with no uncertainty can only
be trusted or distrusted wholesale. A filter that reports its
uncertainty lets the robot decide per target, and lets the
farmer audit every decision from the ledger.

### The metrics (all computed on held-out sequences vs RTK ground truth)

- Wrong-target rate (HEADLINE): the fraction of TREAT
  decisions where the true position at decision time was off
  by more than the tolerance. A TREAT on the wrong tree is
  the failure that costs the farmer money twice: product
  wasted on a healthy tree, pest left untreated on the sick
  one. Lower is better. Target: under 5 percent on held-out
  data (DESIGN target, UNMEASURED).
- Treat rate: the fraction of targets that get a TREAT
  decision. A gate that HOLDs everything has a perfect
  wrong-target rate and treats nothing; the treat rate keeps
  it honest. Higher is better, at a fixed wrong-target rate.
- Detection latency: the median time from fault onset to the
  quarantine flag. Faster quarantine means fewer bad
  measurements enter the fusion. Lower is better.
- Uncertainty calibration (coverage): the fraction of
  held-out estimates where the true error falls inside the
  filter's 95 percent bound. A well-calibrated filter covers
  about 95 percent. If coverage is 60 percent, the filter is
  overconfident and the gate trusts TREATs it should not; if
  coverage is 99 percent, the filter is underconfident and
  the gate HOLDs too often. The gate is only as good as its
  uncertainty estimate, so coverage is reported alongside
  the headline metric, and if coverage is bad the doc says so.

### Status: the gate and the metrics do not exist yet

No gate code exists in the repo (verified by grep: no TREAT,
HOLD, tolerance, or coverage code in python/pocketnav/). The
filter tracks variance but exposes no uncertainty accessor,
so the gate needs a small addition to
python/pocketnav/pocketnav/fusion.py (expose the
variance, or a 95 percent error method) plus a new gate
module (planned path
python/pocketnav/pocketnav/gate.py) and new eval code
for the four metrics. All of this is a Saturday build job,
and NO NUMBER for wrong-target rate, treat rate, detection
latency, or coverage exists until the Saturday eval runs.
The doc shows the method and the table template, never a
number. If the Saturday eval is not done by Sunday
rehearsal, the demo shows the gate rule and the ATE table
and the presenter says the metrics are pending. Do not quote
a number that does not exist.

## 3. The evidence: the CitrusFarm eval (real farm robot, real ground truth)

Dataset: CitrusFarm (Teng et al., ISVC 2023, CC BY-SA 4.0), a
multimodal agricultural robotics dataset from a wheeled Jackal
robot at the UC Riverside Agricultural Experimental Station.
Sequence 01_13B_Jackal only: 1286.7 s, 1534.0 m path, mean speed
1.19 m/s (MEASURED). Ground truth is GNSS-RTK derived, which the
dataset abstract calls centimeter-level positioning ground truth
(PROVED, dataset page and abstract). Full provenance, labels,
and caveats are in datasets/DATASETS.md.

Organizer data is primary. When the organizer logs arrive, the
eval runs on them first through the existing swap path
(python/pocketnav/pocketnav/organizer.py). CitrusFarm is
the stand-in until then. The gate, the metrics, and the
baselines are data-agnostic: same code, different loader. If
the organizer logs never arrive, the CitrusFarm numbers are
the evidence, labeled as a stand-in, and the slide says so.

What the eval consumes, honestly labeled: ground truth MEASURED
(RTK-derived, 10 Hz, 12,869 rows); propagation increments
MEASURED (Jackal wheel odometry, one fixed 1.34 degree yaw
rotation into the GT frame, no drift removal, so the remaining
disagreement is the real odometry error); GPS fixes MEASURED
positions plus SYNTHETIC phone-grade noise (sigma 1.0 m
horizontal, 2.0 m vertical, seed 7); loop closures SYNTHETIC;
LiDAR confidence SYNTHETIC. The raw odometry error is large and
real: odometry path 1708.8 m vs GT 1534.0 m (11.4 percent long),
endpoint error 212.0 m, per-step increment error mean 0.170 m
(COMPUTED from the released files). That is the error the
integrity layer must handle, and it is much larger than the
0.2 percent scale bias in the earlier KITTI synthesis.

Headline result, noise model tuned to the measured odometry
error (vio_step_sigma_m 0.15 m, matching the MEASURED per-step
error std of about 0.15 m): baseline ATE RMSE 3.053 m quarantine
vs 3.711 m naive (COMPUTED, n = 12869 poses per run). Quarantine
wins in 17 of 18 config-by-scenario cells across three filter
configs and six scenarios (COMPUTED). The one exception is s15
GPS multipath, where naive wins by 0.027 m, a 2.7 cm difference,
effectively a tie, and the doc says so instead of hiding it.

Full s15 table (ATE RMSE, metres, COMPUTED):

| scenario | quarantine | naive | quarantine wins by |
|---|---|---|---|
| baseline | 3.053 | 3.711 | 0.658 |
| gps_denial | 4.230 | 4.714 | 0.484 |
| gps_multipath | 4.230 | 4.203 | -0.027 (tie) |
| vio_dropout | 2.996 | 3.641 | 0.645 |
| lidar_dropout | 3.062 | 3.711 | 0.649 |
| combined | 3.840 | 4.082 | 0.242 |

Two results worth naming on stage. First, the noise model
matters as much as the architecture: with the as-is 0.01 m sigma
the baseline ATE is 17.260 m quarantine vs 18.314 m naive,
because the filter trusts drifting odometry and nearly ignores
GPS. Resizing the sigma to the measured error drops baseline ATE
to 3.053 m. The team found this by measuring, not by tuning to
win: the sigma matches the measured per-step error. Second, at
s15 the VIO dropout run beats baseline for quarantine (2.996 m
vs 3.053 m): during the blackout the filter coasts on 1 Hz
phone-grade GPS, which is more accurate than the drifting
odometry. Losing a bad sensor can help, which is the integrity
layer working as designed.

Supporting evidence: KITTI odometry sequences 00 and 05 as
MEASURED ground truth with SYNTHETIC sensor streams, 24 ATE
runs: quarantine ATE RMSE 2.584 m (n 4541), 5 of 5 hotspots
confirmed, arrival errors 0.55 to 3.02 m; naive confirms 3 of 5
and misses the last two, ATE RMSE 49.27 m (COMPUTED). The KITTI
run is the arrival story; the CitrusFarm run is the real farm
robot story. Quote them separately, never mixed.

### Fault injection (Saturday extension of the existing harness)

The existing harness in python/pocketnav/pocketnav/
degradation.py covers GPS denial, GPS multipath, VIO dropout,
LiDAR dropout, and combined failure. The scored core extends
it with timed, repeatable fault injection on real runs:

- GPS outage for 10 s, 30 s, and 60 s: GPS fixes dropped for a
  timed window mid-run, then restored. Tests whether the
  filter coasts honestly (uncertainty grows, gate HOLDs) and
  recovers on reintegration.
- Wheel slip: odometry increments scaled by 1.2x to 1.5x
  (DESIGN range) during a window, simulating a wheel spinning
  on wet soil. Tests whether the health monitor catches a
  drifting odometry source that still reports data.
- IMU drift: injected as VIO degradation (inflated VIO noise
  and a slow bias on the increments during a window), because
  the IMU contributes through the VIO pipeline. Tests whether
  a slowly corrupting source is caught before it drags the
  pose off the row.

Each fault run is scored vs RTK ground truth on held-out
sequences: wrong-target rate, treat rate, detection latency,
and coverage. Held-out means sequences the sigma was not tuned
on. Only sequence 01 is downloaded today; the Saturday plan is
to fetch one more CitrusFarm sequence for a true held-out
test, and if that fails, to use a held-out time split of
sequence 01 and say so on the slide. A time split is weaker
than a held-out sequence, and the doc does not pretend
otherwise.

### Baselines (same metrics, same data, no excuses)

- Wheel odometry alone: dead reckoning on odometry increments
  only, no GPS, no health checks, no gate (treats every
  target). This is what a robot without a fusion layer does.
  NEW baseline, Saturday job.
- Naive fusion: the same filter with health checks disabled,
  trusting every sensor. This is what a fusion layer without
  an integrity layer does. Already exists in the eval.

Both baselines are scored on wrong-target rate, treat rate,
and ATE, on the same held-out sequences as the quarantine
filter. The comparison is the argument: the integrity layer
plus the gate must beat both baselines on wrong-target rate,
or the entry has no claim.

What the eval does not show: these metres are not phone metres
and not organizer-data metres. This is one CitrusFarm sequence
with a real farm robot moving near 1.2 m/s. The organizer logs
replace this stand-in when they arrive, through the existing
swap paths. The GPS noise, loop closures, and LiDAR confidence
are SYNTHETIC with stated models. The gate metrics do not exist
yet. The slide says all of this.

## 4. The stretch layer: phone-only modalities no other team has

The scored core is the filter, the gate, and the eval. This
section is the stretch layer: extra modalities that survive the
failures camera, depth, and LiDAR share (dust, darkness,
occlusion, GPS denial), and that make the entry wider than any
single-modality team. All are verified against Apple developer
docs in docs/push/PHONE-SENSORS.md; each entry below carries
its verdict (BUILD, STRETCH, CUT) and its Saturday test.
Nothing here is pitched without a test that can kill it. BUILD
in this section means the Saturday job is to wire it in; it
does not mean it is fused today. Only odometry, GPS, and loop
closures are fused in the evaluated filter, with LiDAR health
monitored. Everything below is a prototype or a specified
extension, and the demo says which is which.

- UWB radio ranging (BUILD, top new sensor). NearbyInteraction
  gives distance plus direction to a peer phone by two-way
  time-of-flight radio ranging. It works in dust, darkness, and
  with no GPS, no light, and no visual features, because it is
  radio, not vision. When GPS is denied, the camera is blind,
  and LiDAR is dropped, the robot still knows its distance to
  the anchor phone on its tripod at a known position. Honest
  claim: one anchor constrains the radial direction, not full
  position. Say "the robot still knows its distance to base
  when everything else dies", never "UWB replaces GPS". All
  fleet phones carry second-generation UWB chips (PROVED).
  Swift prototype in ios/uwb/, range-update prototype
  in python/push/fusion/. Saturday test: tape-measured range
  at 1, 2, 3, 5 m, pass is mean error under 20 cm at 3 m line
  of sight.
- Acoustic chirp ranging (STRETCH). The anchor phone emits a
  19 kHz, 100 ms chirp every 2 s; the brain phone records it
  and derives time-of-flight distance. Pitch chirp homing
  between phones only, never sonar mapping: the speaker is weak
  and the open field has nothing to echo off. Swift prototype
  in python/push/acoustic/. Saturday test: pass is 9 of 10
  chirps detected at 3 m with distance error under 0.5 m.
- Sonar range (BUILD, Mega plus HC-SR04). A forward ultrasonic
  range, 2 cm to 400 cm (PROVED, datasheet), independent of
  light and of the phones. The robot navigates by sound in two
  bands: it hears pests in the audible band and ranges the
  world in the ultrasonic band. See the Mega node section below.
- Barometer altitude (BUILD). Relative altitude as a Z-axis
  constraint, the axis GPS is worst at. One API, no
  calibration, already logged. Fused with a slowly growing
  variance for weather drift.
- NFC ground checkpoints (STRETCH). A tag read is a discrete
  absolute position fix, no calibration, no power, no drift.
  Tags at row ends bound VIO drift twice per row. Read range is
  a few centimetres, so the phone must pass nearly over the
  tag. Saturday test: 4 of 5 drive-over reads at walking speed.
- Vision optical flow plus QR checkpoints (BUILD). Optical flow
  is a VIO-independent motion cue from an API already in the
  app. A printed QR code is a checkpoint the camera reads from
  metres away, unlike NFC. Both on-device, both offline.
- Sun compass heading (STRETCH, demoted from the demo). A
  shadow plus time plus location gives absolute heading with
  no magnetism, so it cannot be corrupted by the robot's own
  motors and metal. The ESP32-CAM images the gnomon shadow and
  the laptop runs the shadow math. No shadow-detection code
  exists yet; writing it is a Saturday build job, Python on
  the laptop from the ESP32-CAM stream frames, with a phone
  camera as the fallback imager if the ESP32-CAM is down.
  Outdoor, direct sun only; its stage moment was a recorded
  outdoor clip, cut from the 5:00 in the redirect. The clip
  stays in the repo and the outdoor test still runs Saturday.
- MultipeerConnectivity fallback transport (BUILD). If venue
  Wi-Fi dies, the phones keep talking peer to peer with no
  router. It is also the channel that exchanges UWB discovery
  tokens. Small code, large robustness win.

CUT, and the doc says so: heat-based navigation (no thermal
sensor on any iPhone), Wi-Fi RTT ranging (not exposed on iOS),
magnetic fingerprinting outdoors (the field is uniform and the
robot corrupts it), BLE beacons for metric distance (Apple docs
say ranging does not offer a precise distance), Object Capture
for field mapping (object-scale only). A pitch that names its
cuts is a pitch the judges can trust on the rest.

## 5. Live proof: judge picks the kill

Format from docs/push/KILL-TEST-DEMO.md, a 90-second block
inside the drive section. The presenter hands a judge six
printed cards and says: "Pick one. Any one. Kill it." The team
applies the kill in under 15 seconds, the cart rolls to the
next target, and the projected console prints the quarantine
event live while the pose stays on route. At the target the
presenter reads the gate decision out loud: the 95 percent
error, the tolerance, TREAT or HOLD or STOP. The kill is the
live proof of the exact thing the prompt asks, and the gate
call is the live proof that the localization is useful.

The six cards: (1) CAMERA BLACKOUT, tape over the back camera,
kills VIO, LiDAR plus GPS hold, plus UWB if the Saturday UWB
test passed. (2) GPS DENIAL, foil pouch over the phone, VIO
plus LiDAR plus UWB hold; if the foil does not block GPS in
the venue, the laptop kill switch marks GPS unhealthy and is
labeled SIMULATED on screen, never called a real kill.
(3) LIDAR DROPOUT, tape over the LiDAR sensor, VIO plus GPS
plus UWB hold. (4) MAGNET CORRUPTION, a magnet near the phone
corrupts the magnetometer heading, everything else holds.
(5) UWB BLOCK, foil on the anchor phone or the anchor walked
out of range, only printed if the UWB test passed Saturday.
(6) THE GAUNTLET, camera plus GPS plus LiDAR all at once, only
printed if UWB passed Saturday; what holds is UWB distance and
direction plus acoustic ranging. It is the headline moment of
the demo.

Rules that do not bend: the anchor phone is never a kill
target except through card 5, which kills its UWB link, not
the phone. One card per demo, a second only if time allows.
If a kill does not actually kill the sensor, the presenter
says so out loud and uses the labeled software kill switch. If
the robot loses localization, the presenter says so out loud
and the fallback is the recorded outdoor clip or the sim
replay. A demo that admits a failure and shows the recovery is
stronger than a demo that hides one. Safety rule, one line:
spray is inhibited if a person is near; the operator holds the
kill switch, and a person near the cart means HOLD.

Why this format wins: every team can script a sensor failure. A
scripted failure proves the team rehearsed. A judge-chosen
failure proves the system handles failures the team did not
pick. The prompt asks what happens "when one sensing source
becomes degraded or unavailable"; letting the judge choose the
source is the most direct possible answer to that prompt, and
it turns the demo from a presentation into a test. Judges
remember tests.

## 6. The mission that makes localization useful: pest listening

Localization that drives no decision is a number on a slide.
The pest mission is the decision, and the listening is where
the targets come from. The loop, end to end, 28 of 28
integration checks passing (COMPUTED, bridge run on demo data,
server/integration-bridge/e2e-report.json):

1. LISTEN. The phone hears pests: wingbeat ID for flying
   insects (73.9 percent accuracy, PROVED on HumBugDB test set,
   n = 3452 windows; macro F1 72.58 percent), impulse counting
   for feeding in grain (precision 1.000 in every cell, false
   alarms 0.00 per min on all 10 control clips, PROVED on
   synthetic ground truth, 130 clips, 130 min). Each listening
   session becomes a target: a tree (or a hotspot pin standing
   in for a tree on the demo course) that needs a visit.
2. MAP. Every listening session is pinned on a 3D map of the
   real field, colored by activity level, with a ground ring
   for the position error radius (5.0 m, phone GPS). The pin is
   a circle, not a point, and the robot treats the circle.
3. DRIVE. The robot navigates to each target through failing
   sensors, per sections 1 to 5 above.
4. DECIDE. At each target the gate decides TREAT, HOLD, or
   STOP from the 95 percent error vs the 5.0 m tolerance.
   Monitor zones get no task at all: the honest output for a
   yellow pin is to keep listening, not to send a robot.
5. TREAT ONLY THE TREES THAT NEED IT. Treatment goes to the
   target circle and nowhere else. No species was identified
   means no species-matched treatment: the honest output is
   an inspect task, and the robot does not treat blind.
6. LEDGER. Every decision goes in the treatment ledger with a
   timestamp, a position, an uncertainty, and a tolerance:
   TREAT, HOLD, or STOP, per target, auditable. The ledger is
   the output. There are no order cards in this entry; the
   one-tap ordering flow was cut in the redirect.

Why farmers care, in dollars, citrus only: citrus greening
(HLB), spread by the Asian citrus psyllid, cost Florida $4.4
billion in lost production from 2012 to 2016 and eliminated
about 7,900 jobs (PROVED, USDA Agricultural Research Service).
The disease renders fruit inedible and eventually kills entire
orchards, and it has no cure: the fight is detection and
targeted treatment. A robot that hears the pest, finds the
right tree, treats only that tree, and refuses to treat when
it cannot find it is the machine that fight needs. The
listening half of this system runs tomorrow on a phone the
farmer already owns, with no robot at all, and still produces
the target list.

Safety, one line: spray is inhibited if a person is near. In
this build the inhibit is the operator's kill switch plus the
decision gate (a person near the cart means HOLD). The
automated person tracker (PocketGuard, built in
build/pocketguard/, evaluated on AGHRI) is cut from the entry
to keep the scored core clean; the code stays in the repo and
the doc does not pitch it.

## The full system

Two phones, one radio camera, one sonar node, one laptop, one
push cart. Every node sends decisions and small measurements,
never raw video, except the ESP32-CAM MJPEG stream, which is a
local viewing feed, not a cloud upload. Internal done-o-clock
is Sunday noon, finals 1pm. Roles: Aritro is software lead;
one friend owns Arduino plus phone control; the other friends
own hardware plus prints.

### iPhone 16 Pro, THE BRAIN, on the cart (the only LiDAR phone)

Job: hear the pests, drive the robot to the target, and keep
its position when sensors die.

What runs on it: the PocketNav iOS app (ARKit VIO plus LiDAR
depth plus GPS plus the fusion layer and health monitor, in
ios/), plus the BiteCount web app mic for the
jar moment before the mission. Two phases, sequential, because
one phone cannot run two foreground apps at once: phase 1,
survey and stage jars, mic live; phase 2, mission, PocketNav
on the cart, listening done, driving starts.

Why the 16 Pro is the brain: it is the only phone left with
LiDAR (PROVED, Apple tech specs; LiDAR is Pro-only, base
iPhone 17 has none). Navigation fuses LiDAR depth with VIO and
GPS, so the brain must be the LiDAR phone. There is no other
candidate. The 16 Pro also ranges by UWB to the anchor phone
(the UWB range update is a written prototype, not yet wired
into the filter); logs the barometer as a Z constraint
(logged, not yet fused); and is the acoustic chirp receiver
(STRETCH, Saturday test decides).

### iPhone 17 (base, no LiDAR), THE ANCHOR, on a tripod

Job: be the fixed reference the brain ranges to. The anchor
phone sits on a tripod at a known position at the edge of the
demo course, 2 to 3 m from the cart path (DESIGN), and does
three jobs: UWB ranging anchor (the brain measures its
distance to the anchor by radio), acoustic chirp emitter (a
19 kHz chirp every 2 s the brain homes on), and second camera
(a static viewpoint on the course).

What runs on it: the UWB session (NearbyInteraction,
prototype in ios/uwb/UWBRanging.swift) and the chirp
emitter (prototype in ios/acoustic/ChirpHoming.swift).
Both are prototypes, not finished apps: the Saturday job is
to run them on the real phone and pass the range tests in
ios/uwb/UWB-TEST.md and
ios/acoustic/ACOUSTIC-TEST.md. The anchor needs no
LiDAR: UWB is radio, the chirp is sound, and the camera is a
viewpoint, not a depth sensor. That is why the base iPhone 17
fits the anchor role and the LiDAR phone must be the brain.

What the anchor is not: it is not a safety watcher. There is
no person tracking on this phone in this entry. The safety
rule is one line (spray is inhibited if a person is near),
enforced by the operator's kill switch plus the decision gate.
See the decision section below for why the watcher role was
cut.

### ESP32-CAM, THE RADIO AND SECOND EYE, on the cart

Job: give the robot its own network, its own second camera, and
a wireless bridge for the sonar. The ESP32-CAM is the node that
removes the venue Wi-Fi single point of failure.

What it is (PROVED, photo-confirmed Fri Nov 13, 10:06pm CT):
ESP32-CAM board with OV2640 camera, Wi-Fi plus BLE, microSD
slot, no USB port. Programming needs an FTDI adapter, which is
open question 2 in the status section above.

What it runs (DESIGN, firmware built in firmware/esp32cam/,
review-only, UNTESTED on hardware):

- Wi-Fi access point, SSID BiteCountAuto, password kept in the
  local `wifi_secrets.h` and not in the repo, AP IP 192.168.4.1 (DESIGN). The phones and the
  laptop join the robot's own network. No venue Wi-Fi, no
  hotspot juggling, no router to die mid-demo. Client count is
  small by design: two phones plus one laptop.
- Live MJPEG camera stream at http://192.168.4.1/stream
  (DESIGN). The second eye: a cart-mounted camera view the
  laptop displays beside the map, a second viewpoint that can
  confirm an obstacle or a person in front of the cart, and
  the camera that images the gnomon shadow for the sun compass
  (shadow math runs on the laptop).
- Sonar bridge: Mega sonar JSON over UART to
  http://192.168.4.1/api/sonar (DESIGN). This replaces the
  MacBook USB bridge (port 8002) as the primary sonar path. The
  Mac bridge stays as the fallback if the ESP32-CAM firmware is
  not ready: same JSON shape, same readings, different port.

Level-shift warning (do not skip this): the Mega is 5V logic
and the ESP32-CAM is 3.3V logic. The Mega TX line at 5V into
the ESP32-CAM RX pin will damage the pin; it needs a voltage
divider or a level shifter (DESIGN, standard practice). The
ESP32-CAM TX line at 3.3V into the Mega RX pin is acceptable:
the Mega reads 3.3V as high. Wire the divider before powering
either board. This is the single most likely way to kill the
ESP32-CAM on Saturday.

Power: the ESP32-CAM needs a stable 5V supply with enough
current for Wi-Fi transmit bursts; a weak supply browns out
exactly when the stream starts. Use the USB power bank, not a
thin cable from the laptop.

### Elegoo Mega 2560 R3 plus HC-SR04, THE SONAR NODE, on the cart

Job: one independent forward range in the ultrasonic band, to
go with pest listening in the audible band. The robot navigates
by sound in two bands.

What it is (PROVED, in hand Fri Nov 13, 10pm CT): Elegoo Mega
2560 R3 bare board (Arduino Mega clone, 54 digital I/O, 16
analog inputs, 4 UARTs, 16 MHz, 5V logic), wires, one HC-SR04
ultrasonic sensor from teammate Sagar. No Bluetooth module, no
motors, no wheels. The rover plan is CUT: without motors there
is no rover, and the cart stays pushed by hand.

What it does: the Mega pings the HC-SR04 at 10 Hz and prints
one JSON line per reading over serial (DESIGN). Range 2 cm to
400 cm, measuring angle 15 degrees, resolution 0.3 cm (PROVED,
datasheet). Wiring: HC-SR04 VCC to Mega 5V, GND to GND, TRIG to
digital 9, ECHO to digital 10. Both boards are 5V logic, so no
level shifting on the sensor side (PROVED, datasheet plus Mega
specs). Full module in firmware/arduino/: the sketch, the
bridge, the fusion note, the test protocol.

Two serial paths, one primary: primary is Mega UART to the
ESP32-CAM bridge (see above). Fallback is Mega USB to the
MacBook bridge (bridge.py, HTTP on port 8002, DESIGN), which
serves the same readings over Wi-Fi. If macOS does not see the
board, the Elegoo USB chip usually needs the CH340 driver, and
the cable must be a data cable, not a charge-only cable.

What the sonar never does: it never replaces LiDAR (one beam is
not a depth image), never gives bearing, never ranges past 4 m,
never sees soft crops (foliage absorbs the ping; it sees walls
and hard obstacles). Fusion into the navigation filter is a
three-step stretch in firmware/arduino/FUSION.md; step 1
(health monitoring) is the only step attempted this weekend
unless steps 1 and 2 both pass with time to spare. Cut rule:
if by Saturday 2pm the tape check does not pass at all four
distances (0.5, 1, 2, 3 m), the sonar is cut to a logged
dataset and a slide line, and the entry runs on the phones
alone.

### Laptop, THE DASHBOARD

App plus map server on port 8000, dispatch server on port 8001,
sonar bridge fallback on port 8002, the ESP32-CAM stream view,
the receiver console, and the backup clips on local disk. The
laptop joins the BiteCountAuto AP. The dashboard shows the map,
the queue, the ledger, the health console, and the sonar range,
all live. The gate runs on the laptop (Python, in the
pocketnav harness): it reads the filter uncertainty, applies
the TREAT / HOLD / STOP rule, and writes every decision to the
ledger.

### The network, in one paragraph

Everything joins the ESP32-CAM access point BiteCountAuto
(192.168.4.1). The brain streams poses to the laptop receiver,
the anchor ranges to the brain by UWB and chirp, the laptop
serves the dashboard and runs the gate, and the ESP32-CAM
serves its camera stream and the sonar API. If the ESP32-CAM
firmware is not ready, the fallback is venue Wi-Fi or a phone
hotspot with the MacBook bridging the sonar on port 8002. If
Wi-Fi dies entirely, MultipeerConnectivity keeps the phones
talking peer to peer with no router. No raw video leaves a
phone except the ESP32-CAM local stream; each phone sends
decisions and small measurements.

## The phone-role decision: iPhone 17 is THE ANCHOR

Decision: with one LiDAR phone only, the 16 Pro is the brain
and the base iPhone 17 is the anchor. The watcher role
(PocketGuard person tracking) is CUT from the entry in the
redirect, and the sun compass is demoted to the stretch layer.
This section states the reasoning, the tradeoffs, and the
rejected alternative, so the team can argue with it.

Why the 16 Pro must be the brain: navigation fuses LiDAR depth
with VIO and GPS. Only the 16 Pro has LiDAR. There is no
decision here; the hardware decides it.

Why the 17 is the anchor, not the watcher:

- The scored core needs an anchor. UWB ranging, the top new
  modality, needs a static peer at a known position to range
  to. Without the anchor phone there is no UWB fix, no gauntlet
  card, and no radio fallback when vision dies. The anchor is
  load-bearing for the Challenge 1 story; the watcher was
  load-bearing for a safety story the entry no longer tells.
- The anchor needs no LiDAR. UWB is radio, the chirp is sound,
  and the camera is a viewpoint. The base iPhone 17 has all
  three. The role fits the hardware instead of fighting it.
- The watcher role cost a module. PocketGuard is a real,
  finished tracker (built, evaluated on AGHRI), but it is a
  second entry inside the first one: its own app, its own
  eval, its own demo minute. The redirect cut it to keep the
  scored core clean and the 5:00 focused on localization plus
  the gate. The code stays in the repo; the doc does not
  pitch it.
- The safety story survives as one line. Spray is inhibited
  if a person is near, enforced by the operator's kill switch
  plus the decision gate. A one-line safety rule plus an
  honest statement that the automated tracker is cut is
  stronger than a safety module that eats a minute of a
  localization demo.

Tradeoffs, stated honestly:

- The entry loses its automated person tracking and the
  inhibit showstopper moment. The new showstopper is the gate
  decision at the target (TREAT, HOLD, or STOP, read out loud
  with the numbers), which is the Challenge 1 story, not the
  safety story. If a judge asks about people near the sprayer,
  the answer is the one safety line plus the kill switch, and
  the honesty slide says the automated tracker was cut.
- The anchor role is prototype-grade. The UWB session and the
  chirp emitter are Swift prototypes in docs/push/, not
  finished apps. The Saturday job is to run them on the real
  phone and pass the range tests. If UWB fails Saturday, cards
  5 and 6 are not printed, the gauntlet is cut, and the
  remaining four kill cards still make the format work.

Rejected alternative: 17 as watcher, anchor role dropped or
handed to the ESP32-CAM. Rejected because the ESP32-CAM has
no UWB chip and no NearbyInteraction, so it cannot be a UWB
anchor, and dropping the anchor kills the top new modality.
The watcher is the role that survives being cut to one line;
the anchor is not.

## Borrow from the lab: the ask list for Lily

The user's friend Lily worked for "Sega Robotics" at UIUC, as
the user said it. Best identification is SIGRobotics UIUC, the
student robotics group that built LeKiwi, a low-cost
open-source mobile manipulator with a three-omni-wheel
holonomic base, a Raspberry Pi 5, and two RGB cameras. That
identification is UNCONFIRMED: confirm with Lily before
pitching it to anyone or naming the group on a slide. The ask
list below stands either way, because it asks for parts, not
for a group name.

Priority order, ask in this order, take what lands:

1. Wheeled base first. A rolling base with motors turns the
   push cart into a self-driving robot, which is the single
   biggest upgrade available this weekend. It converts the
   drive block from a pushed cart into a robot that drives
   itself to the target, which is the demo the entry is
   selling. A three-omni-wheel holonomic base (the LeKiwi
   style) is ideal because it strafes and turns in place on a
   taped course, but any working wheeled base with a drive
   interface the team can command from a phone or laptop
   counts.
2. Raspberry Pi 5 as onboard brain. An onboard computer on
   the cart runs the receiver, the bridge, and the dashboard
   relay without the laptop in the loop, and it talks to motor
   drivers over GPIO or USB. It also takes the ESP32-CAM
   stream and the sonar feed without a MacBook on the table.
3. A spare depth camera or 2D LiDAR. A second metric depth
   source gives the brain a depth cross-check that is not a
   phone. A 2D LiDAR is the better ask for the cart: it scans
   the course plane and feeds the integrity layer a source no
   phone provides.
4. Motor drivers plus battery plus cables. The parts that make
   a base move: drivers matched to the base motors, a battery
   that lasts the finals slot plus rehearsal, and the cables
   and connectors to wire them. Ask for these with the base,
   not after: a base without drivers is a cart with extra
   steps.

Honest note: a borrowed base is a real integration risk on
this timeline. A base that arrives Saturday afternoon needs
wiring, a drive interface, a stop command that works, and a
rehearsed drive, all before Sunday 1pm. The push-cart fallback
stays no matter what: the entry is built and rehearsed as a
push cart, and the base is an upgrade, not a dependency. If
the base lands and passes its check (the phone or laptop
drives it forward, stops it, and turns it, five times in a
row, by Saturday 6pm), the drive block becomes self-driving
and nothing else in the demo changes. If it does not land, or
does not pass, the cart is pushed and nobody on stage mentions
a borrowed base. Do not let a maybe-base eat the Saturday that
the phones, the ESP32-CAM, and the sonar need.

## Training status: no model in the scored core needs training this weekend

No model in the scored core needs training this weekend. Say
it plainly, because it is a strength: the entry is built on
finished models and classical algorithms, not on a training
run that might not converge by Sunday.

- The wingbeat classifier is already trained: 73.9 percent
  ensemble accuracy on HumBugDB, n = 3452 test windows, macro
  F1 72.58 percent (PROVED). It is wired into the app
  endpoint. There is no training job left for it.
- Everything else in the scored core is classical algorithms
  that do not train: the jar impulse counter (signal
  processing), the fusion layer and health monitor (filtering
  plus rules), the decision gate (a rule on the filter
  variance), and the forecaster GBM, which is already fit
  (research context, not part of the Automation entry).
- The only remaining model job in the entry is converting the
  wingbeat model to CoreML for on-device iPhone inference.
  That is a conversion, not training: same weights, new
  format, plus a latency check on the real phone (target p95
  under 100 ms per inference). If the conversion does not
  land, the classifier runs server-side, and the demo runs on
  feeding activity plus the server-side classifier, which is
  the honest product anyway.
- Separately, the team plans local small-model work (Gemma 2B
  or Qwen): fine-tune on the Mac with MLX, inference on the
  phone. On-phone training is not feasible, so training stays
  on the Mac. This is stretch only, not part of the scored
  core and not load-bearing for the demo; its likely job is
  offline place recognition. If it does not land, nothing in
  the 5:00 changes.

## The rules, answered

The Development Rules (photographed Fri Nov 13) allow
open-source libraries, APIs, pretrained models, and
complementary public datasets, and bar pre-built projects.
This entry complies, and the doc states why instead of hoping
nobody asks.

- The filter, the health monitor, the fusion layer, the jar
  counter, the app, the dispatch server, the map, and the
  ESP32-CAM and Mega firmware were all written this weekend,
  in this repo, during the hackathon (Nov 13-15 2026). The
  decision gate is being written this weekend too. No
  pre-built project is submitted, and no rewrite is needed.
- The wingbeat classifier was trained this weekend on public
  HumBugDB data, in this repo. It is not a pre-built model
  imported from elsewhere.
- The datasets (CitrusFarm, AGHRI, HumBugDB, the Autonomous
  Greenhouse Challenge data) are public and complementary,
  explicitly allowed. The organizer data, when it arrives, is
  the primary eval data.
- The libraries are open-source (numpy, scipy, Three.js,
  PyTorch, scikit-learn), explicitly allowed.

## 3D printer build list (priority order)

Three printers available (PROVED, Fri Nov 13, 10:06pm CT).
Designs are built in hardware/prints/ as OpenSCAD scripts, with
STLs rendered and geometry-verified in hardware/prints/stl/. The
full list lives in hardware/prints/PRINT-LIST.md. This section
names each part and why it matters, in print priority order.
Print the top three first; everything below them is useful but
not load-bearing.

1. Phone mount 1, brain on the cart. Holds the 16 Pro rigidly
   on the cart, camera forward, LiDAR unobstructed, charging
   cable routed. Why first: VIO and LiDAR both degrade if the
   phone wobbles, and the judge-picks-the-kill tape and foil
   need a phone that does not move when touched. A rigid mount
   is a localization part, not a convenience part. Same file
   fits both phones (pocket covers 7.95 to 8.25 mm thick), so
   mount 2 below is a second print of this file, not a second
   design.
2. Mega plate, on the cart. A flat plate the Mega bolts to,
   with standoffs, cable slots, and a USB notch. Why second:
   a bare board loose on a cart shorts against metal, pulls
   its wires out, and dies silently. The plate turns a bare
   board into a node. Measure the physical Elegoo board's hole
   pattern before printing: the standoff slots absorb about
   plus or minus 2 mm, and genuine Megas have one offset hole.
3. HC-SR04 bracket, front of the cart. Holds the sonar sensor
   facing forward with a clear line of sight, at a fixed
   height, not into the cart. Why third: the sonar tape check
   is the Saturday 2pm cut gate, and a sensor that points at
   the cart leg fails it. The bracket is what makes the range
   a forward range. Check the transducer spacing (26 mm) and
   cylinder size (16 mm) against the physical sensor.
4. ESP32-CAM mount, on the cart. Tray plus screw-on front
   frame, with a 12 mm lens window (no plastic over the lens),
   vent slots, and pin-header clearance. Why fourth: the
   ESP32-CAM is the robot's network and second eye; if it
   slides off the cart mid-demo, the AP, the stream, and the
   sonar bridge all die at once. A mount is cheaper than a
   mid-demo failure. Check the lens position (9 mm from the
   top edge, centered) against the physical board; the frame
   alone can be reprinted if it differs.
5. ArUco marker holders, around the course. Slotted feet that
   hold the printed 20 cm markers flat, upright, and at a
   consistent height. Why fifth: ArUco checkpoints are
   absolute position fixes for the brain, and a curled or
   fallen marker is a fix that never fires. Holders are cheap
   insurance for the relocalization story. Three pairs total;
   two is enough for a demo, three is better.
6. Phone mount 2, anchor on the tripod. Second print of the
   phone mount file, for the base iPhone 17 on the tripod.
   Why sixth: the cart can be tested with one phone first, and
   the anchor can sit on the tripod shelf for a demo if this
   print is cut. The 1/4-20 tripod hole is in the design.
7. Sun-compass gnomon, for the outdoor test. A white card base
   200 mm by 200 mm with a 2.2 mm center hole and collar for
   a 2 mm metal pin 60 mm long. Why last: the sun compass
   needs a straight shadow from a vertical pin, and a pin that
   leans is a heading error. This part only matters for the
   Saturday outdoor test and the recorded clip, so it prints
   last. It is the longest single print (2 hours), so it
   starts first on its own printer. It needs a 220 mm or
   larger bed, or a 95 percent slicer scale (190 mm).

Three-printer schedule (from PRINT-LIST.md, ESTIMATES, slicer
time is the truth): Printer 1 takes phone mount 1, Mega plate,
HC-SR04 bracket, ESP32-CAM mount (2 h 45 min). Printer 2 takes
phone mount 2 plus ArUco pairs 1 and 2 (3 h 00 min). Printer 3
takes the gnomon plus ArUco pair 3 (2 h 45 min). Whole set:
8 h 30 min single-printer, about 3 h 00 min makespan across
three printers, about 250 g PLA. Drop order if time runs
short: ArUco pair 3, then the gnomon, then phone mount 2.
Never drop phone mount 1 or the Mega plate.

Hardware to gather before printing starts: M3 screws, nuts,
and washers (jaw locks and board mounts, washers at least 9 mm
for the jaw slot); M4 bolts or large zip ties for the Mega
plate; small and large zip ties; a 2 mm metal pin 60 mm long
for the gnomon plus a 2 mm drill bit; foam or double-sided
tape; ArUco markers printed 20 by 20 cm on paper or card. Full
list with counts is in PRINT-LIST.md.

## Demo flow, minute by minute (5:00, two phones plus ESP32-CAM plus Mega sonar)

Timing is 5:00 and the blocks add up: ASK 20 s, jars 30 s, map
20 s, gate 55 s, drive plus judge-picks-the-kill 110 s, ledger
25 s, honesty 35 s, close 5 s. If the slot is 4:30, cut in this
order: the gate block to 40 s (drop the baselines detail, keep
the rule and the headline table), the ledger block to 15 s,
the honesty slide to 30 s. Never cut the impact opening, the
working system, the gate decision, or the honesty slide.
Choreography: two people, two phones, one cart. The anchor is
autonomous once started, so the second phone adds no operator
load.

### 0:00 to 0:20, ASK, Aritro

"Citrus greening has cost Florida $4.4 billion in five years,
and it is spread by an insect the size of an aphid. Growers
spray whole groves because they cannot tell which trees have
the pest, and they cannot tell whether the robot they sent is
even at the right tree. We built the machine that hears the
pest, finds the tree, and knows whether it can still find it
when a sensor dies."

One line on screen: "Treat only the trees that need it."

### 0:20 to 0:50, DATA, the jars live, Phone 1 (16 Pro)

Teammate puts the 16 Pro next to the infested jar. The app
counts live impulses on screen. Then the control jar: the
counter reads zero.

Aritro: "This jar has mealworms in grain. This jar is empty.
The phone hears the chewing and counts it. It does not guess
the species from a crunch. Feeding sounds count activity only.
That is a published result, Mankin 2000, and we do not pretend
otherwise. Every count like this becomes a target: a tree that
needs a visit, not a grove that needs a spraying."

Numbers on screen: infested jar rate with its 95 percent
interval, control jar zero. The counter's own validation,
PROVED on synthetic ground truth, 130 clips, 130 min: precision
1.000 in every cell, false alarms 0.00 per min on all 10
control clips. If the live count is noisy, say so: "The room
is louder than the box, so the count is lower than in the lab.
The control still reads zero, and that is the comparison that
matters."

Backup: pre-recorded clip of the same two jars, introduced as
recorded.

### 0:50 to 1:10, MODEL, the 3D map, laptop

The map orbits slowly (auto rotate on). Pins around the venue,
from Friday night's real survey. If the Friday survey media has
not arrived, the map shows the labeled DEMO DATA pins from the
Friday build, and the presenter says so out loud. Aritro taps
the worst pin. Detail panel opens: feeding rate with interval,
impulse count, session length, photo, pairing gap, error radius
5.0 m.

Aritro: "Every pin is a listening session with a photo, and
every pin is a target on the robot's list. The ring is the
honest part: the pin is only as accurate as phone GPS, about
5 metres, so the pin is a circle, not a point. The robot treats
the circle. On the demo course these pins stand in for trees;
the grove data behind the navigation is CitrusFarm, a real
citrus robot."

The ESP32-CAM stream view is open in a second laptop tab; the
presenter flashes it once here ("the robot's second eye is
already streaming") and returns to the map. Backup:
pre-recorded map orbit with the same tap, introduced as
recorded.

### 1:10 to 2:05, THE SCORED CORE, the gate and the eval, laptop

The screen shows the decision rule, one slide, three lines:
"TREAT if the 95 percent error is under 5.0 m. HOLD if it is
over but the filter is still tracking. STOP if the filter is
lost."

Aritro: "This is the whole entry in one rule. The filter knows
how uncertain it is, and the gate turns that uncertainty into
a decision. A robot that treats a tree it cannot find wastes
product and misses the pest. A robot that holds when it is
unsure wastes nothing."

Then the eval table: the CitrusFarm s15 ATE table (3.053 m vs
3.711 m baseline, quarantine wins 17 of 18 cells) plus the
metric table with the Saturday numbers: wrong-target rate,
treat rate, detection latency, coverage, for the quarantine
filter and both baselines. Aritro reads the headline number
out loud. If the Saturday eval is not done, the metric table
shows the method and the template with the numbers blank, and
the presenter says: "The gate metrics are pending; the ATE
table is the measured result." Do not quote a number that does
not exist.

Then one line on calibration: "The gate is only as good as its
uncertainty estimate. Coverage tells us whether the 95 percent
interval means what it says. Here is what we measured." Then
the coverage number, or the honest statement that it is
pending.

### 2:05 to 3:55, INSIGHT and DECISION, the queue, the drive, and judge picks the kill

110 seconds: queue and dispatch 10 s, judge picks the kill
90 s (which includes the drive and the arrival), live gate
callout 10 s.

Dispatch UI, Queue tab. Tasks in pressure order, highest first.
Monitor zones get no task.

Aritro: "Three targets need a robot. Three do not. The monitor
zones get no task, because the honest output for a yellow pin
is to keep listening, not to send a robot. Every task here is
an inspect task, because the ear heard feeding but named no
species, and we do not treat blind." (Counts are from the demo
data; read the real queue on stage if the survey data landed.)

Aritro dispatches task 1. The team pushes the cart toward the
target marker: the cart is pushed by hand, there are no
motors, and the script never says otherwise. The projected
receiver console prints the incoming poses and health events
as they arrive, the brain phone's health UI shows the same
live, and a browser tab shows the sonar range from the Mega
node.

Judge picks the kill, 90 seconds, per docs/push/
KILL-TEST-DEMO.md: the presenter hands a judge the six cards.
"Pick one. Any one. Kill it." The team applies the kill in
under 15 seconds. The projected console prints the quarantine
event live while the pose stays on route, and the phone screen
shows the dead source going red. If the judge picks the
gauntlet, the presenter says: "You picked the hard one.
Camera, GPS, and LiDAR are all dead. What is left is a radio
and a sound. The radio is UWB ranging to the anchor phone. The
sound is the chirp. Watch." Cards 5 and 6 are only printed if
the UWB test passed Saturday.

Arrival and the live gate callout, inside the kill block: the
cart stops inside the 5 m ring around the marker. The dispatch
UI shows "arrived", pose uncertainty, activity started. The
presenter reads the gate decision out loud: "95 percent error
1.2 metres, tolerance 5.0 metres, TREAT." Or, if the kill
degraded the pose past tolerance: "95 percent error 6.2
metres, tolerance 5.0 metres, HOLD. The robot will not treat
a tree it cannot find." Either answer is a win: a TREAT proves
the filter held, a HOLD proves the gate works. Aritro: "Arrived
means inside the pin circle, not at the center, because the
pin is only that accurate. And arriving is not permission to
treat: the gate decides that."

Safety line, one sentence, spoken once during the drive:
"Spray is inhibited if a person is near; I hold the kill
switch." No more time is spent on safety than that.

Backup: the pocketnav replay video plus the bridge replay log,
introduced as recorded.

### 3:55 to 4:20, THE RECEIPT, the treatment ledger, teammate on the laptop

The ledger, one screen: every decision timestamped, per
target, with position, uncertainty, and tolerance. TREAT,
HOLD, or STOP, one line each.

Aritro: "This is the receipt. Every listen, every drive, every
decision. A farmer can audit the whole morning from this file:
which trees got treated, which ones the robot held on, and why.
The gate is not a black box; the ledger is the evidence. And
the impact is on the receipt too: on the demo greenhouse,
treating only the targets costs $2.35 against $36.71 to blanket
spray, because the robot skipped the clean zones. That is what
treating only the trees that need it looks like when you add
it up."

Do not show the savings tab with the outdoor demo data. It
reports 100 percent saved because there are no treat tasks, and
that number is an artifact, not a result. If a judge asks about
savings, say: "With no species identified, the honest saving is
the traps-first path, not a percentage. On the greenhouse
example with whitefly treat tasks, targeted cost is $2.35
against a $36.71 blanket cost."

### 4:20 to 4:55, DEPLOYMENT and the honesty slide

One slide, nine lines, read aloud:

- The phone hears feeding and counts it. It does not name a
  species from a crunch, and it does not hear through soil.
- The pin is a 5 metre circle, not a point. The robot treats
  the circle.
- The wingbeat model is 73.9 percent accurate on its test set,
  not the 89 to 97 percent from published lab data. It names a
  species only above 0.50 confidence; below that it says
  uncertain instead of guessing.
- The gate metrics are Saturday numbers. Until the eval runs,
  the doc shows the method, not a wrong-target rate.
- The sun compass works outdoors in direct sun only. Its clip
  is recorded, and it is a stretch item, not the core.
- Safety is one line plus a kill switch: spray is inhibited
  if a person is near. The automated person tracker was cut
  from this entry.
- There is no chemical and no sprayer on stage. The treatment
  is a logged handoff, and the ledger is the evidence.
- The robot is a phone on a push cart. There are no motors, no
  wheels driven by the robot, no self-driving. Phone accuracy
  does not transfer to a farm robot, and ARKit is Apple's VIO,
  not our SLAM system.
- The ESP32-CAM firmware and the Mega sonar code are untested
  on hardware until Saturday. The numbers in this demo that
  come from them are labeled as such.

Aritro: "Everything on this slide is a limit we chose to say
out loud, because a demo that hides its limits is a demo you
cannot trust."

### 4:55 to 5:00, CLOSE

"Treat only the trees that need it. And when a sensor dies,
know whether you can still find them. Thank you."

## Rubric mapping: what wins each bucket

Official judging criteria, photographed from the reveal slides,
100 points total.

| Criterion | Points | What wins it |
|---|---|---|
| Agricultural Impact | 25 | Lead with farmer dollars, not the gadget: citrus greening cost Florida $4.4B in five years (USDA ARS), and the fight is detection plus targeted treatment. The gate prevents treating the wrong tree, which wastes product twice. The listening half runs tomorrow on a phone the farmer already owns, with no robot, and still produces the target list. |
| Technical Implementation | 25 | The working system with measured numbers: 28 of 28 integration checks, the CitrusFarm eval (3.053 m vs 3.711 m baseline ATE, 17 of 18 cells), the KITTI arrival run (5 of 5 vs 3 of 5), the jar counter validation (precision 1.000, zero false alarms on controls), and the scored core (gate, fault injection, two baselines, calibration coverage) with every failure mode stated on its slide. |
| Innovation and Creativity | 20 | Nobody else in the room is listening to pests, turning localization quality into a treatment decision, ranging by radio and chirp, or running a whole robot stack on two phones plus a radio camera the team already owns. The gate is the idea: localization that decides, not just a number. The ear gives the robot a job worth doing; the judge-picked kill turns the demo into a test. |
| Feasibility and Practicality | 15 | Hardware the farmer already owns, zero marginal hardware cost in the core loop, plus a camera board and a sonar sensor that cost less than lunch. No robot purchase, no lab equipment, no subscription. The survey is a walk with a phone; the mission is a cart with a phone. The robot's own Wi-Fi AP means no venue network dependency. |
| Usability and Accessibility | 10 | One app, three tabs: Listen, Map, Decide. The decision is one word per target in plain language: TREAT, HOLD, or STOP, with the error and the tolerance shown. The ledger is a file a farmer can audit. The map pin carries its own error circle, so the farmer sees what the system knows and what it does not. |
| Presentation and Demo | 5 | Five points. Polish serves the story; it is not the story. The demo is live where it can be live (jars, map, gate, drive, judge-picks-the-kill, ledger) and recorded where it must be recorded (outdoor clips), with every clip labeled as recorded. |

Half the points, 50 of 100, are Agricultural Impact plus
Technical Implementation. The demo itself is 5 points. If time
gets short, polish is cut first and the impact story plus the
working system are never cut.

## Honest limits (the full list, not just the slide)

- The gate, the wrong-target rate, the treat rate, the
  detection latency, and the coverage do NOT exist yet. They
  are Saturday code jobs in the pocketnav harness. The doc
  shows the method and the table template, never a number.
  Do not quote any of these metrics before the Saturday eval
  produces them.
- The IMU contributes through the VIO pipeline on the phone;
  the CitrusFarm IMU stream is not consumed by the current
  filter as an independent input. IMU drift is injected as
  VIO degradation in the fault harness.
- Push cart, not self-driving. No motors, no wheels, no
  drivetrain. The cart is pushed by hand. The navigation core
  is the product; the cart is the stand-in. Never say the robot
  drives itself.
- Wingbeat accuracy 73.9 percent (PROVED on HumBugDB test set,
  n = 3452 windows; macro F1 72.58 percent). NOT 89 to 97
  percent: that range is published lab opto-acoustic data, not
  ours. Quote 73.9 percent or do not quote a number.
- Sun compass is a stretch item, demoted from the demo. Its
  clip is recorded outdoors; it works in direct sun only. It
  does not work under a crop canopy, at night, or under cloud.
- No species ID from crunching sounds. Feeding sounds count
  activity only (Mankin 2000). No hearing through soil: the
  stem sensor hears vibration traveling up the plant. The stem
  contact sensor itself is a documented design
  (docs/research/piezo/), not built this weekend: no piezo disc is in
  hand. It is not part of the Sunday demo.
- Safety is one line plus a kill switch, not an automated
  tracker. The PocketGuard person tracker is built and
  evaluated in the repo but cut from the entry. No ISO
  compliance claim, no collision prevention claim, no drift
  coverage.
- ESP32-CAM firmware and Mega sonar code are UNTESTED on
  hardware. No number from either module is presented as
  measured until its Saturday test passes. The ESP32-CAM needs
  an FTDI adapter to program (open question 2 above), and the
  Mega-to-ESP32 UART link needs a level shift on the 5V TX
  line.
- The CitrusFarm metres are not phone metres. One sequence,
  one real farm robot, mixed MEASURED and SYNTHETIC streams
  with stated models. The organizer logs replace this stand-in
  when they arrive. Held-out means a second sequence if one
  is fetched Saturday, else a held-out time split of sequence
  01, and the slide says which.
- The iOS apps are uncompiled as of the integration record
  (INTEGRATION.md gap G9): no Xcode on the build VM. First
  xcodebuild on the Mac is the Saturday critical path.
- The savings tab reports 100 percent saved with zero treat
  tasks. That number is an artifact, not a result. Never show
  it with the outdoor demo data.
- Phone accuracy does not transfer to a farm robot. The phone
  is the proof of concept; the integrity layer is the product.
  ARKit is Apple's VIO, not our SLAM system.

## What we never claim

- Never species ID from a crunching sound. Activity yes,
  species no.
- Never hearing through soil. The stem sensor hears vibration
  traveling up the plant.
- Never safety certification, ISO compliance, or collision
  prevention. The safety rule is one line plus a kill switch.
- Never that ARKit is our SLAM system. It is one sensor input
  to our own integrity layer.
- Never that phone accuracy transfers to a farm robot. The
  phone is the proof of concept; the integrity layer is the
  product.
- Never that the phone senses heat. It has no thermal sensor.
- Never Wi-Fi ranging, never the 89 to 97 percent wingbeat
  range as ours, never a UWB accuracy number the team has not
  measured on these phones.
- Never a wrong-target rate, treat rate, detection latency,
  or coverage number before the Saturday eval produces it.
- Never that the filter fuses IMU as an independent input.
  The IMU contributes through VIO.
- Never that the gate is measured before Saturday. The gate
  is a rule plus a Saturday eval.

## Where the numbers live

- Integration record and the 28 of 28 run:
  docs/INTEGRATION.md, server/integration-bridge/e2e-report.json.
- CitrusFarm eval and sensitivity: datasets/DATASETS.md,
  python/pocketnav/results/citrusfarm/.
- Filter, health monitor, degradation harness:
  python/pocketnav/pocketnav/.
- Decision gate (Saturday build, planned path):
  python/pocketnav/pocketnav/gate.py.
- Phone sensor inventory: docs/push/PHONE-SENSORS.md.
- UWB and acoustic prototypes: ios/uwb/,
  python/push/acoustic/, python/push/fusion/.
- Judge-picks-the-kill format: docs/push/KILL-TEST-DEMO.md.
- Phone roles and the superseded history:
  docs/THREE-PHONE-ARCHITECTURE.md.
- ESP32-CAM firmware (built, review-only, UNTESTED on
  hardware): firmware/esp32cam/.
- Mega sonar module: firmware/arduino/.
- 3D prints (built, STLs rendered): hardware/prints/PRINT-LIST.md,
  hardware/prints/stl/.
- Person tracker (built, evaluated, CUT from the entry):
  build/pocketguard/.
- Citrus greening economics: USDA Agricultural Research
  Service, "New Traps Cut Off Citrus Greening Pests from
  Hiding Places" (Florida 2012-2016, $4.4 billion, about
  7,900 jobs).
- Original story and vision (pre-update, for the pitch
  wording): docs/STORY.md, docs/VISION.md.
- Demo script (pre-update): docs/DEMO-SCRIPT.md. This file
  supersedes it for the final demo flow.
