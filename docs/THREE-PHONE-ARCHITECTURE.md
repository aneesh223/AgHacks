# BiteCount Auto: three-phone distributed architecture

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation track, Challenge 1: robot localization under sensor
degradation. Challenge 1 CONFIRMED Fri Nov 13, 10:09pm CT.
Finals Sun Nov 15, 1pm CT.

## UPDATE, Fri Nov 13, 10:06pm to 10:09pm CT: the fleet changed, read this first

The iPhone 17 Pro Max is GONE. The phone fleet is CONFIRMED
Fri Nov 13, 10:08pm CT as iPhone 16 Pro plus base iPhone 17
only. One LiDAR phone only, the 16 Pro. The fleet is now two
phones plus an ESP32-CAM plus the Mega sonar node, not three
phones. Challenge 1 is CONFIRMED Fri Nov 13, 10:09pm CT.

Everything below the new sections in this file is the old
three-phone text. It is SUPERSEDED but kept for history, with
its headings marked. Do not build from the old sections. Do
not pitch from the old sections. The current architecture is
the new sections directly below this banner, plus
docs/FINAL-IDEA.md, which is the single pitch document.

New inventory, all confirmed Fri Nov 13, 10:06pm CT unless
noted: iPhone 16 Pro (LiDAR) plus base iPhone 17 (no LiDAR),
CONFIRMED 10:08pm CT; ESP32-CAM board (OV2640 camera, Wi-Fi
plus BLE, microSD, no USB port, programming needs an FTDI
adapter), photo-confirmed; Elegoo Mega 2560 R3 bare board plus
wires plus one HC-SR04 sonar sensor; no Bluetooth module, no
motors, no wheels; access to three 3D printers, designs in
hardware/prints/.

One line, current: two phones, one radio camera, one sonar node,
one robot. The brain navigates, the anchor ranges, the radio
connects and sees, the sonar ranges. Each node runs small
on-device models and sends only decisions and measurements to
the laptop, never raw video, except the ESP32-CAM local stream.

No em dashes in this file, by team rule. Labels: PROVED means
measured on cited public data, a cited paper, a supplier page, or
our own run on ground truth. COMPUTED means derived from PROVED
inputs by code in this repo. DESIGN means the team's stated operating
choice. ASSUMED means a stated assumption with a value and a reason.
SYNTHETIC means generated data, never a measurement.

## The fleet NOW (confirmed): two phones, one radio camera, one sonar node

| Node | Role | Why this node | What runs on it |
|---|---|---|---|
| iPhone 16 Pro | THE BRAIN, on the cart | The only LiDAR phone left; navigation fuses LiDAR depth with VIO and GPS, so the brain must be the LiDAR phone | PocketNav iOS app (ARKit VIO, LiDAR depth, GPS, health monitor, fusion); BiteCount web app mic for the jar moment, before the mission |
| iPhone 17 (base, no LiDAR) | THE ANCHOR, on a tripod | UWB is radio and the chirp is sound, so the anchor needs no LiDAR; the anchor is load-bearing for the Challenge 1 story (the brain ranges to it), while the watcher role was cut in the redirect | UWB session (NearbyInteraction, prototype in ios/uwb/) plus chirp emitter (prototype in python/push/acoustic/), static viewpoint camera |
| ESP32-CAM | THE RADIO AND SECOND EYE, on the cart | Own Wi-Fi AP, own camera, sonar bridge; removes the venue Wi-Fi single point of failure | Firmware in firmware/esp32cam/ (UNTESTED on hardware): Wi-Fi AP, MJPEG stream, sonar bridge |
| Elegoo Mega 2560 R3 plus HC-SR04 | THE SONAR NODE, on the cart | One independent forward range in the ultrasonic band | Sketch in firmware/arduino/ (UNTESTED on hardware): 10 Hz JSON range lines over UART and USB serial |

## The LiDAR fact that decides the new split

LiDAR is Pro-only on iPhone. The iPhone 16 Pro has a LiDAR
scanner. The base iPhone 17 does not (PROVED, Apple tech
specs, confirmed against six independent model lists, Nov 13
2026). Phone LiDAR range is 5 m (PROVED, Apple official).

Consequence with one LiDAR phone: the brain must be the 16
Pro, because navigation fuses LiDAR depth with VIO and GPS.
The anchor needs no LiDAR at all: UWB ranging is radio, the
chirp is sound, and the camera is a viewpoint, not a depth
sensor. The watcher role (PocketGuard person tracking) was
CUT from the entry in the Fri Nov 13, 10:20pm CT redirect:
safety is one line (spray is inhibited if a person is near),
enforced by the operator's kill switch plus the decision gate,
and the tracker code stays in build/pocketguard/ but is not
pitched. The sun compass is demoted to the stretch layer: the
ESP32-CAM images the gnomon shadow and the laptop runs the
shadow math, with a recorded outdoor clip in the repo and no
clip in the 5:00. Full decision, tradeoffs, and the rejected
alternative are in docs/FINAL-IDEA.md.

## The ESP32-CAM node (specified, UNTESTED on hardware)

Board (PROVED, photo-confirmed Fri Nov 13, 10:06pm CT):
ESP32-CAM with OV2640 camera, Wi-Fi plus BLE, microSD slot,
no USB port. Programming needs an FTDI adapter, 3.3V, GPIO0
to GND to enter download mode. Whether the team has an FTDI
adapter in hand is an open question; see the status note in
docs/FINAL-IDEA.md. Firmware is built in firmware/esp32cam/,
review-only, UNTESTED on hardware.

What the node does (DESIGN):

- Wi-Fi access point, SSID BiteCountAuto, password kept in the
  local `wifi_secrets.h` and not in the repo, AP IP 192.168.4.1. The phones and the laptop
  join the robot's own network. No venue Wi-Fi, no hotspot
  juggling, no router to die mid-demo. Client count is small
  by design: two phones plus one laptop.
- Live MJPEG camera stream at http://192.168.4.1/stream.
  The second eye: a cart-mounted camera view the laptop
  displays beside the map, a second viewpoint on the course,
  and the camera that images the gnomon shadow for the sun
  compass (shadow math runs on the laptop).
- Sonar bridge: Mega sonar JSON over UART to
  http://192.168.4.1/api/sonar. This replaces the MacBook USB
  bridge (port 8002) as the primary sonar path. The Mac
  bridge stays as the fallback if the ESP32-CAM firmware is
  not ready: same JSON shape, same readings, different port.

LEVEL-SHIFT WARNING, do not skip this: the Mega is 5V logic
and the ESP32-CAM is 3.3V logic. The Mega TX line at 5V into
the ESP32-CAM RX pin will damage the pin; it needs a voltage
divider or a level shifter. The ESP32-CAM TX line at 3.3V
into the Mega RX pin is acceptable: the Mega reads 3.3V as
high. Wire the divider before powering either board. This is
the single most likely way to kill the ESP32-CAM on Saturday.

Power: the ESP32-CAM needs a stable 5V supply with enough
current for Wi-Fi transmit bursts; a weak supply browns out
exactly when the stream starts. Use the USB power bank, not
a thin cable from the laptop.

Cut rule: if by Saturday 2pm the AP is not up with the stream
and the sonar API both answering, the ESP32-CAM is cut to a
logged dataset and a slide line, and the entry falls back to
venue Wi-Fi or a phone hotspot with the MacBook bridging the
sonar on port 8002. The entry does not depend on the
ESP32-CAM; it is the network and the second eye, and a radio
that cannot prove itself on Saturday is not a radio the demo
can trust. The sun compass clip is recorded Saturday outdoors
regardless, with the ESP32-CAM if it works and with a phone
camera if it does not.

## How the nodes talk NOW

Everything joins the ESP32-CAM access point BiteCountAuto
(192.168.4.1). Each phone sends decisions and small
measurements, never raw video; the ESP32-CAM MJPEG stream is
a local viewing feed, not a cloud upload.

| Link | Transport | Payload | Rate |
|---|---|---|---|
| Phone 1 (16 Pro) to laptop | WebSocket, PocketNav receiver | Pose, per-source health, quarantine events, arrival confirmations | 10 Hz, plus events |
| Phone 2 (17) to Phone 1 | UWB ranging, acoustic chirp | Distance and direction to the anchor, chirp time-of-flight | UWB on demand, chirp every 2 s |
| Laptop gate | Python, pocketnav harness | TREAT / HOLD / STOP decisions from filter uncertainty, written to the ledger | Per target arrival |
| ESP32-CAM to laptop | HTTP GET | MJPEG stream, sonar JSON | Stream continuous, sonar 10 Hz |
| Mega to ESP32-CAM | UART, JSON lines | Sonar range, heartbeat | 10 Hz, heartbeat 1 Hz |
| Laptop dashboard | Browser, ports 8000 and 8001 | Map, queue, ledger, health console, sonar | On load |

Fallbacks, in order: if the ESP32-CAM AP is not ready, venue
Wi-Fi or a phone hotspot with the MacBook bridging the sonar
on port 8002. If Wi-Fi dies entirely, MultipeerConnectivity
keeps the phones talking peer to peer with no router.

## The Mega sonar node NOW (confirmed inventory, Fri 10pm)

Unchanged from the old section below, except the primary
bridge path: Mega UART to the ESP32-CAM (see above) is now
primary, and Mega USB to the MacBook bridge (port 8002) is
the fallback. Wiring, sketch, bridge, fusion note, and test
protocol are all in firmware/arduino/. The rover stays CUT:
no motors, no Bluetooth, no rover. The cut rule stays
Saturday 2pm on the tape check at all four distances.

## Build order NOW, Saturday, in priority order

1. First iOS build for Phone 1 (16 Pro, PocketNav), plus the
   anchor prototypes (UWB session and chirp emitter) running
   on Phone 2 (17), if Friday night did not finish them.
   Nothing else matters until the brain app runs on the real
   phone.
2. The scored core, Python, pocketnav harness: the TREAT /
   HOLD / STOP gate (needs an uncertainty accessor on the
   filter first), the four metrics (wrong-target rate, treat
   rate, detection latency, coverage), the fault-injection
   extension (GPS out 10/30/60 s, wheel slip, IMU drift as
   VIO degradation), and the wheel-odometry-alone baseline.
   No wrong-target rate exists until this runs.
3. ESP32-CAM firmware: AP up, stream answering, sonar API
   answering. Needs the FTDI adapter; confirm it exists before
   starting. Level-shift the Mega TX line before powering
   anything. Cut rule is Saturday 2pm.
4. Mega sonar node: wire the HC-SR04, upload the sketch, run
   the bridge (ESP32-CAM path first, Mac bridge fallback),
   tape-measure test (see firmware/arduino/TEST.md). Cut rule
   is Saturday 2pm. Never before steps 1 to 3.
5. UWB range test and acoustic chirp test (PHONE-SENSORS.md
   items 10 and 2). These decide whether judge-picks-the-kill
   cards 5 and 6 (UWB BLOCK, THE GAUNTLET) get printed.
6. Outdoor test and recording: GPS kill under open sky, cart
   drive outside, sun compass stretch test with the ESP32-CAM
   imaging the gnomon (phone camera fallback). Record every
   clip the Sunday script needs.
7. 3D prints, in parallel on the three printers from the
   morning: see hardware/prints/PRINT-LIST.md (two phone mounts,
   Mega plate, sonar bracket, ESP32-CAM mount, ArUco holders,
   gnomon; about 3 h makespan).
8. Local small-model work (Gemma 2B or Qwen, fine-tune on the
   Mac with MLX, inference on the phone), stretch only, likely
   offline place recognition. Cut first.

CUT from the build order in the redirect: the sim trajectory
export (the South Farms sim is cut from the demo; the
CitrusFarm table carries the evidence) and the PocketGuard
watcher build (the watcher role is cut).

## Failure modes NOW, and the fallback

- Phone 1 (16 Pro, brain) fails: the mission becomes the
  bridge replay plus the KITTI and CitrusFarm tables. The jars
  still work on Phone 2 (its mic is fine).
- Phone 2 (17, anchor) fails: UWB ranging and the chirp are
  lost. The kills still work on VIO, LiDAR, and GPS, and the
  gate still decides. Cards 5 and 6 are not printed.
- Gate metrics not computed by Sunday rehearsal: the demo
  shows the gate rule and the ATE table, and the presenter
  says the metrics are pending. Do not quote a number that
  does not exist.
- ESP32-CAM fails: fall back to venue Wi-Fi or a phone
  hotspot, MacBook bridging the sonar on port 8002. The second
  eye is lost. The sun compass test uses a phone camera
  instead.
- Mega sonar fails its tape check: cut to a logged dataset
  and a slide line. The entry runs on the phones alone.
- Sun compass test fails: the stretch item is cut. Nothing in
  the 5:00 changes, because no sun clip is in the demo.
- UWB fails Saturday: cards 5 and 6 are not printed. The
  gauntlet is cut. The remaining four kill cards still make
  the format work.
- Borrowed wheeled base (the Lily ask, see FINAL-IDEA.md)
  fails its Saturday 6pm check: cut it, push the cart. The
  entry is built and rehearsed as a push cart; the base is an
  upgrade, not a dependency.
- Both phones fail: the pitch becomes the one-pager plus the
  printed honesty slide plus the laptop-only bridge run. Keep
  a printed copy of PITCH.md and the honesty slide in the bag.

---

## SUPERSEDED HISTORY BELOW (kept for the record, do not build from this)

Everything from here down is the old three-phone text, written
when the fleet was iPhone 17 Pro Max plus iPhone 16 Pro plus
iPhone 17. It is SUPERSEDED by the sections above and by
docs/FINAL-IDEA.md. It is kept because the reasoning, the
sun compass design, the Mega sonar detail, and the cut rules
are still useful history, not because any of it is current.
Where the old text and the new text disagree, the new text
wins.

## The fleet (SUPERSEDED)

| Phone | Role | Why this phone | What runs on it |
|---|---|---|---|
| iPhone 17 Pro Max | THE BRAIN, on the cart | Newest chip (A19 Pro, PROVED, Apple specs), LiDAR, best battery, best mic array | PocketNav iOS app (ARKit VIO, LiDAR depth, GPS, health monitor, fusion); BiteCount web app mic for the jar moment, before the mission |
| iPhone 16 Pro | THE WATCHER, on a tripod | LiDAR, which the safety layer needs for metric depth | PocketGuard iOS app (ARKit body tracking, Vision pose, YOLO slot, LiDAR depth, 3D Kalman tracker, SSM governor, spray inhibit) |
| iPhone 17 | THE COMPASS, on the cart, second mount | No LiDAR needed for its job; magnetometer, IMU, GPS, barometer, camera all present | Sun compass module (new, small Swift app), magnetometer plus IMU dead reckoning, survey mic and camera for the Friday walk |

## The LiDAR fact that decides the split

LiDAR is Pro-only on iPhone. The iPhone 17 Pro Max and the iPhone
16 Pro have a LiDAR scanner. The base iPhone 17 does not (PROVED,
Apple tech specs, confirmed against six independent model lists,
Nov 13 2026). Phone LiDAR range is 5 m (PROVED, Apple official).

Consequence: only the two Pro phones can do metric depth. The
safety watcher must be a Pro phone, because the spray zones are
metric distances and the tracker needs depth per detection. The
brain must be a Pro phone, because the navigation layer fuses LiDAR
depth with VIO and GPS. The compass phone needs no depth at all:
its sensors are a camera, a magnetometer, an IMU, GPS, and a
barometer, all present on the base iPhone 17. The split respects
the hardware instead of fighting it.

## Phone 1, THE BRAIN, iPhone 17 Pro Max (SUPERSEDED; the brain is now the 16 Pro)

Job: drive the robot to the hotspot and keep its position when
sensors die.

What it runs: the PocketNav iOS app, already built in
`ios/` (9 Swift files, ARKit world tracking with
scene depth and LiDAR confidence health, CoreMotion at 100 Hz,
CoreLocation GPS with accuracy radius, health monitor with 1.0 s
quarantine and 2.0 s reintegration, ArUco checkpoint detection via
image anchors, WebSocket streaming with auto-reconnect, local JSONL
backup logging). It streams poses to the laptop receiver
(`ios/receiver.py`).

Two phases, one phone, sequential, because one phone cannot run
two foreground apps at once:

- Phase 1, survey and stage jars: the BiteCount web app, mic live,
  impulse counter, spectrogram. This is the Friday night survey
  walk and the Sunday jar moment.
- Phase 2, mission: the PocketNav app, on the cart. The web app is
  closed. Listening is done; driving starts.

On-device models on Phone 1: the in-browser impulse detector (signal
processing, no ML model), and the wingbeat classifier when it lands
(a small spectrogram CNN, converted to CoreML for on-device
inference; until it lands, the endpoint stays a stub that never
guesses a species). No cloud call is in the core loop. The phone
decides locally and sends decisions to the laptop.

What Phone 1 never does: it never claims ARKit is our SLAM system.
ARKit is Apple's VIO. Our contribution is the fusion layer, the
health monitor, the route ordering, and the evaluation harness.
Phone accuracy does not transfer to a farm robot; phone rows and
organizer rows are reported separately, never mixed.

## Phone 2, THE WATCHER, iPhone 16 Pro (SUPERSEDED; the watcher role was cut in the redirect, the 17 is now the anchor)

Job: see every person near the robot and stop the spray when one
gets too close.

What it runs: the PocketGuard iOS app, already built in
`build/pocketguard/ios/` (22 Swift files, ARKit body tracking,
Vision pose, YOLO slot, LiDAR depth sampling, 3D Kalman tracker
with Hungarian matching and 30-frame occlusion hold, SSM governor
with quadratic inversion, spray inhibit per the contract, bird's-eye
map with computed zone rings and a dashed 5 m LiDAR ring, STOP
banner plus 880 Hz buzzer, kill-switch panel).

Placement: on a tripod at the edge of the demo course, aimed at the
spray zone, 2 to 3 m from the cart path (DESIGN). One phone covers
one viewpoint; occlusion behind a panel is handled by the track
coast and the lost-track latch (inhibit holds 5.1 s after deletion,
SYNTHETIC spray scenario, contract timeout 5 s). Multi-phone world
map sharing is a stretch goal in the PocketGuard module; for this
weekend the watcher is a single viewpoint and the demo says so.

Inhibit path: the watcher POSTs to dispatch `POST /api/safety/
inhibit` on every inhibit transition, and at 10 Hz while inhibited
(INTEGRATION.md decision D6, gap G3). The dispatch layer owns the
staleness check: no fresh message within 500 ms while spraying
means stop spraying (contract rule; dispatch does not implement the
check yet, gap G3, Saturday fix). Until then the operator holds the
kill switch and the inhibit path stays on one laptop, one Wi-Fi.

What Phone 2 never does: it never claims safety certification, ISO
compliance, or collision prevention. It implements the ISO/TS 15066
formula as a prototype interlock. It does not cover spray drift,
and it does not see people beyond the 5 m LiDAR range.

## Phone 3, THE COMPASS, iPhone 17 (SUPERSEDED; no third phone, sun compass is now ESP32-CAM plus laptop)

Job: give the robot an absolute heading that cannot be corrupted by
the robot itself.

What it runs: a new small Swift app, the sun compass module, plus
CoreMotion and CoreLocation. Build order is in the Saturday plan
below. The module has three heading sources and a health vote:

1. Magnetometer heading. Always available, always suspect near a
   robot. Motors, power electronics, and metal shift it. It is the
   source that gets quarantined.
2. Sun compass heading. Outdoor, direct sun only. Described below.
3. Gyro-integrated heading. IMU at 100 Hz (PROVED, CoreMotion
   maximum sample rate on iPhone). Accurate over seconds, drifts
   over minutes. It bridges short gaps between the other two fixes.

The integrity layer treats heading like any other sensor: each
source gets a health score, sources that disagree with the other
two get quarantined, and the fused heading comes from the healthy
sources. This is the same health monitor design as the PocketNav
fusion layer, applied to heading. It is the Challenge 1 story in
miniature: one sensing source degrades, the system notices, the
system keeps going.

Dead reckoning, honestly: IMU double integration drifts to metres
within seconds without correction, because accelerometer bias
integrates twice. Phone 3 does NOT claim to navigate by dead
reckoning alone. Dead reckoning bridges seconds between heading
fixes and GPS fixes. The honest sentence on stage is: "The IMU
carries us for seconds, not minutes. The sun and the GPS carry us
for minutes." Any slide that says otherwise is wrong.

Barometer: the iPhone barometer gives relative altitude to about
0.1 m under stable weather (ASSUMED from the sensor's published
resolution; not measured on this phone). It is a flat-field
sanity check, not a navigation source. It is logged, not fused,
this weekend.

### The sun compass, how it works

A shadow points away from the sun. If you know where the sun is in
the sky and you measure which way a shadow points, you know which
way you face. That is the whole idea, and it is old: it is how
sailors and desert navigators found north before compasses.

Three ingredients, all real:

1. The sun's position. Given latitude, longitude, date, and time,
   the sun's azimuth and elevation are computable to well under
   1 degree (PROVED, NOAA solar position algorithm). The phone
   knows its location from GPS and its time from the clock. No
   sensor measures the sun; astronomy computes it.
2. The shadow. A vertical pin 5 cm tall on a white card 20 cm by
   20 cm, taped flat on the cart. This is a gnomon. Phone 3 is
   mounted above the card, camera pointing down. The app finds the
   shadow line from the pin base in the camera frame. The shadow
   direction in the robot frame is the sun's direction plus 180
   degrees.
3. The heading. Heading equals the true solar azimuth minus the
   sun's bearing in the robot frame (COMPUTED). The mount is fixed
   to the cart, so one calibration photo with a known robot heading
   aligns the camera frame to the robot frame.

Accuracy target: sun heading within 5 degrees of true heading in
direct sun (DESIGN target, UNMEASURED until the Saturday outdoor
test). The error budget is dominated by shadow edge detection, not
by the astronomy. If the Saturday test shows worse than 10 degrees
(ASSUMED failure threshold), the sun compass is cut to a slide and
a logged dataset, not a live feed. See the cut rule below.

### The sun compass, honest evaluation: what is real and what is not

Real:

- Shadow plus time plus location gives absolute heading. The
  physics is exact and the computation is sub-degree. This is not
  a hack; it is a compass that needs no magnetism.
- The value is independence. A magnetometer on a robot is corrupted
  by the robot's own motors and metal. A sun compass cannot be
  corrupted by anything on the robot. It is the only heading source
  on the cart that the cart cannot jam.
- The failure modes are visible. No sun, no shadow, no heading.
  The module reports "no sun" instead of a number. A sensor that
  says when it is blind is a sensor the integrity layer can trust.

Not real, cut or reframed:

- Heat-based navigation is CUT. The phone has no thermal sensor
  and no thermal camera. It cannot sense temperature direction, and
  it cannot navigate by heat. The user's phrase "use the sun and
  the heat" is reframed to sun position only. No slide, no script
  line, and no code comment may say the phone senses heat.
- The sun compass does not work indoors, at night, or under cloud.
  Finals are indoors. The sun compass stage moment is therefore a
  recorded outdoor clip from Saturday, labeled as recorded, plus
  the logged heading comparison on the laptop. A live indoor sun
  demo is impossible and must not be attempted.
- The sun compass does not replace GPS or VIO. It is one heading
  source among three. It answers "which way do I face", not "where
  am I". The position still comes from GPS, VIO, and LiDAR.
- The sun compass does not work under a crop canopy. The demo
  claims open-field use only, and the honesty slide says so.

### The sun compass kill test, Saturday outdoors

Setup: Phone 3 on the cart, gnomon card in direct sun, magnetometer
and sun compass logging side by side on the laptop.

1. Baseline, 30 seconds: both headings agree within the target
   band. Log the disagreement.
2. Hold a small neodymium magnet near Phone 3 for 10 seconds. The
   magnetometer heading swings. The sun compass heading stays
   steady. The health monitor quarantines the magnetometer.
3. Remove the magnet. The magnetometer recovers after the 2.0 s
   sustained-healthy reintegration window (DESIGN, same as the
   PocketNav health monitor). The fusion returns to two sources.

Record the whole test on video. The 15 second clip from step 2 is
the Sunday stage moment. The log file is the evidence behind the
clip. If step 2 does not show a visible magnetometer swing, try a
stronger magnet or a closer hold; if it still does not swing, the
clip is cut and the sun compass is presented as a logged dataset
only.

## How the phones talk

All three phones plus the laptop on the same Wi-Fi network (venue
Wi-Fi, or a phone hotspot as the fallback). No raw video leaves a
phone. Each phone sends decisions and small measurements.

| Link | Transport | Payload | Rate |
|---|---|---|---|
| Phone 1 to laptop | WebSocket, PocketNav receiver | Pose, per-source health, quarantine events, arrival confirmations | 10 Hz, plus events |
| Phone 2 to laptop | HTTP POST to dispatch | Inhibit boolean, zone, nearest person distance and ID, max safe speed | On transition, plus 10 Hz while inhibited |
| Phone 3 to laptop | HTTP POST to the receiver | Heading per source, health votes, sun availability flag | 5 Hz (DESIGN) |
| Laptop to Phone 1 | Outbox file read, or WebSocket | Next waypoint, mission state | On dispatch |
| Laptop dashboard | Browser, ports 8000 and 8001 | Map, queue, ledger, orders, sim | On load |

Multi-phone sync is software timestamps only, tens of milliseconds
of error (PROVED as a stated limit in the PocketGuard module; no
hardware sync claim). Heading and pose streams are timestamped at
the sender and aligned at the laptop within that error. The fusion
treats the timestamp error as part of the measurement noise; it
does not pretend the phones share a clock.

Live vs logged, honestly: Phone 1 poses and Phone 2 inhibit are
live in the mission loop this weekend. Phone 3 heading is logged
and displayed live on the dashboard, and fused in the Python
offline integrity layer immediately. Full live fusion of the sun
heading into the Phone 1 iOS app is a stretch goal; if the
WebSocket relay does not land by Saturday night, the sun heading
stays a displayed cross-check and an offline fusion input, and the
script says so. The demo does not claim a fusion that is not
wired.

## On-device ML, small local models

Each phone runs small models locally. Nothing in the core loop
needs the cloud.

- Phone 1: impulse detector (signal processing, no ML model),
  wingbeat classifier when it lands (small spectrogram CNN,
  CoreML, on-device inference).
- Phone 2: YOLO object detection (CoreML), Vision pose estimation
  (on-device), ARKit body tracking (on-device).
- Phone 3: shadow line detection (classical image processing, no
  ML model), solar position (astronomy, no ML model).

VLM note, stretch only: a vision language model may annotate the
hotspot photo on the map ("visible leaf damage, lower leaves") as
an ASSISTED annotation. It must never name a species from a photo
alone, never override the impulse counter, and never appear in a
number the decision uses. The annotation is labeled with the model
name and the word ASSISTED. If the VLM call is not wired by
Saturday night, cut it. It is garnish, not load-bearing.

## Battery and thermal

Heavy sensing with continuous LiDAR plus camera plus Neural Engine
realistically gives 2 to 4 hours of battery (ASSUMED from prior
phone estimates, not measured on these phones). The finals slot is
5 minutes, but rehearsal plus setup is hours. Rules: all three
phones charge overnight Saturday, all three start Sunday at 100
percent, one power bank per phone on the table, Phone 1 (the
hardest worker) gets the largest bank. If a phone shows a thermal
warning in rehearsal, cut its heaviest feature first (LiDAR depth
rate on Phone 2, camera frame rate on Phone 3) and re-test. A hot
phone that throttles mid-demo is a silent failure; watch for it.

## The Mega sonar node (confirmed inventory, Fri 10pm)

Inventory confirmed Fri 10pm: one Elegoo Mega 2560 R3 bare board,
wires, and one HC-SR04 ultrasonic sensor from teammate Sagar. No
Bluetooth module, no motors, no wheels. The rover plan below is
therefore CUT: without motors there is no rover, and without a
Bluetooth module there is no phone link to one. The cart stays
pushed by hand and the phones stay the brains.

What the Mega does instead: it is a sonar ranging node and a
sensor hub. It pings the HC-SR04 at 10 Hz and prints one JSON
line per reading over USB Serial. The MacBook bridge reads those
lines, logs them, and serves them over Wi-Fi so the phones can
read the range. Full module in `firmware/arduino/`: the sketch
(`mega_sonar.ino`), the bridge (`bridge.py`, HTTP on port 8002),
the fusion note (`FUSION.md`), the test protocol (`TEST.md`),
and the README with the wiring diagram.

The Mega is a sensor hub, not a rover brain. It adds one more
independent sensing source to a robot whose whole point is
surviving a dead sensor: a forward range in the ultrasonic band,
to go with the pest listening in the audible band. The story
line: the robot navigates by sound in two bands.

### What is built, and what is stretch

- Built now: sketch, bridge, JSONL log, HTTP API, live console
  readout, SIMULATED mode for testing without hardware. The
  range is logged, displayed, and served. See FUSION.md.
- Stretch, three steps in order: (1) health monitoring for the
  sonar in the PocketNav integrity layer, (2) sonar as a VIO
  corroborator against a surveyed wall, (3) a one-dimensional
  range fix against a known landmark. Each step has its own
  Saturday test. The sonar never replaces LiDAR, never gives
  bearing, and never ranges past 4 m (PROVED, datasheet).
- The rover stays cut unless motors and a BLE module appear in
  hand. If they do, the old rover plan below applies, with the
  HC-05 trap still in force.

### The trap: HC-05 does not work with iPhone (moot this weekend)

The HC-05 Bluetooth module uses classic Bluetooth SPP. iOS does
not support SPP without an MFi license, so an HC-05 will pair to
nothing on an iPhone. This weekend the point is moot: there is no
Bluetooth module at all, so there is no phone link to a rover and
no trap to fall into. The trap stays on record because it decides
any future rover build: only BLE modules (HM-10, or built-in BLE
on a Nano 33 IoT / Nano 33 BLE) work with iPhone. If a module
appears in hand, check it before anything else.

### Check first, Saturday, 30 minutes

The sonar checks, in order. Full protocol in
`firmware/arduino/TEST.md`.

1. Wiring: HC-SR04 VCC to Mega 5V, GND to GND, TRIG to digital
   9, ECHO to digital 10. Both boards are 5V logic, no level
   shifting. Confirm the sensor faces forward with a clear line
   of sight, not into the cart.
2. Sketch uploaded: board "Arduino Mega or Mega 2560" in the
   IDE, Serial Monitor at 115200 baud shows one JSON line per
   100 ms plus a heartbeat every second.
3. Bridge running: `python3 bridge.py` in `firmware/arduino/`,
   status page at `http://<macbook-ip>:8002/` shows readings
   at about 10 Hz with a valid fraction above 0.95 against a
   plain wall at 1 m. If macOS does not see the board, the
   Elegoo USB chip usually needs the CH340 driver; install it
   from the manufacturer, and use a data cable, not a
   charge-only cable.
4. Tape check: sensor face to wall at 1 m, bridge reading agrees
   within 2 cm. If it does not, re-measure from the sensor face
   and check the wiring before touching the code.
5. Phone reads the API: a phone on the same Wi-Fi opens
   `http://<macbook-ip>:8002/api/sonar` and sees the live reading.
   If the phone cannot reach it, the MacBook and the phone are
   not on the same network; the fallback is a phone hotspot
   with the MacBook joined to it.

### Cut rule

The rover is already cut: no motors, no Bluetooth, no rover. The
cut rule now governs the sonar node. If by Saturday 2pm the tape
check (TEST.md test 1) does not pass at all four distances, the
sonar is cut to a logged dataset and a slide line, and the entry
runs on the phones alone. The entry does not depend on the sonar;
the sonar is one more independent source, and a source that cannot
prove its own accuracy on a tape measure is not a source the
integrity layer can trust. If the tape check passes, the sonar
stays as a logged, displayed, served measurement, and fusion step
1 (health monitoring) is the only fusion step attempted this
weekend unless steps 1 and 2 both pass their tests with time to
spare. If motors and a BLE module appear in hand, the rover cut
rule from the original plan applies unchanged: the phone must
drive the motors over BLE with a stop command that works 5 times
in a row by Saturday noon, or the rover stays cut.

## Build order, Saturday, in priority order (SUPERSEDED, kept for history; current order is in the new sections above)

1. First iOS builds for Phone 1 and Phone 2, if Friday night did
   not finish them. Nothing else matters until both apps run on
   real phones.
2. Phone 3 sun compass module: solar position function, shadow
   detection on the gnomon card, heading computation, HTTP POST to
   the laptop. Target: a stable heading outdoors by Saturday 2pm.
3. Outdoor test and recording: sun compass kill test, GPS kill
   under open sky, cart drive outside. Record every clip the
   Sunday script needs.
4. Sim trajectory export from the Python navigation run, and the
   sim page wired to it. See WORLD-SIM-PLAN.md.
5. Mega sonar node, only if steps 1 to 3 are done. Wire the
   HC-SR04, upload the sketch, run the bridge, tape-measure
   test (see `firmware/arduino/TEST.md`). Cut rule is Saturday
   2pm. Never before steps 1 to 3.
6. VLM annotation, only if everything above is done. Cut first.

## Failure modes per phone, and the fallback (SUPERSEDED, kept for history; current failure modes are in the new sections above)

- Phone 1 fails: the mission becomes the bridge replay plus the
  KITTI table. The jars still work on Phone 3 (its mic is fine).
- Phone 2 fails: the inhibit moment becomes the dispatch demo
  button, fired by hand, and the script says so out loud. The
  Python spray scenario results carry the tracking story.
- Phone 3 fails: the drive block runs on Phone 1 alone. The sun
  compass becomes a slide line. The mission does not depend on
  Phone 3.
- All three phones fail: the pitch becomes the one-pager plus the
  printed honesty slide plus the laptop-only bridge run. Keep a
  printed copy of PITCH.md and the honesty slide in the bag.
