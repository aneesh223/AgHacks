# iPhone sensor and API inventory for the Challenge 1 robot

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation track, Challenge 1: robot localization when one sensing
source becomes degraded or unavailable. Finals Sun Nov 15, 1pm CT.

Fleet: iPhone 17 Pro Max (THE BRAIN, on the cart), iPhone 16 Pro
(THE WATCHER, on a tripod), iPhone 17 (THE COMPASS, on the cart).
Role split is defined in docs/THREE-PHONE-ARCHITECTURE.md. This
file is the verified inventory of every niche capability the phones
offer, so the team never pitches a sensor it cannot use and never
misses one it can.

Relationship to the push agent's work: the push agent owns
prototypes in docs/push/ (uwb, acoustic, fusion, vlm). This file
owns the verified facts underneath them: which API, whether Apple
exposes it to third-party apps, what it can and cannot measure,
and the exact on-device test that proves it. PUSH.md did not exist
when this file was written; read both together.

No em dashes in this file, by team rule.

Labels: PROVED means verified against Apple developer docs, Apple
tech specs, or a cited paper, with the link given. COMPUTED means
derived from PROVED inputs by arithmetic stated in the file.
UNTESTED means the API is real but no measurement exists on these
phones yet; the on-device test is the thing that converts it to
PROVED or kills it. EXPERIMENTAL means the idea is unproven in
principle, not just unmeasured; it needs a Saturday test on known
surfaces before it appears in any pitch. NOT EXPOSED means Apple
gives third-party apps no API for it; never pitch it.

Verdicts: BUILD means wire it in this weekend. STRETCH means
prototype Saturday and cut on the stated rule if it fails.
CUT means do not spend time on it, with the reason given.

## Summary table

| # | Capability | Framework | Exposed to apps | Verdict |
|---|---|---|---|---|
| 1 | Microphone, measurement mode | AVFoundation | PROVED | BUILD, in use, extend to ranging |
| 2 | Speaker as chirp source, active sonar | AVFoundation | PROVED | STRETCH |
| 3 | LiDAR, scene depth, scene reconstruction | ARKit | PROVED, Pro only | BUILD, core |
| 4 | Cameras, 240fps slo-mo, macro | AVFoundation | PROVED | BUILD cameras; STRETCH vibrometry; CUT macro for localization |
| 5 | GPS | CoreLocation | PROVED | BUILD, core, honest accuracy |
| 6 | IMU 100 Hz, terrain vibration | CoreMotion | PROVED | BUILD IMU; STRETCH terrain classifier |
| 7 | Haptics, active vibration probing | CoreHaptics | PROVED | STRETCH, EXPERIMENTAL |
| 8 | Magnetometer, magnetic fingerprinting | CoreMotion | PROVED | BUILD compass; CUT fingerprinting outdoors |
| 9 | Barometer, relative altitude | CoreMotion | PROVED | BUILD, fuse it |
| 10 | UWB ranging | NearbyInteraction | PROVED | BUILD, top new sensor |
| 11 | NFC ground checkpoints | CoreNFC | PROVED | STRETCH |
| 12 | BLE beacons as landmarks | CoreLocation | PROVED | CUT for metric localization |
| 13 | Neural Engine, on-device inference | CoreML | PROVED | BUILD, core |
| 14 | Sound classification | SoundAnalysis | PROVED | STRETCH |
| 15 | Vision ML, optical flow, QR, OCR | Vision | PROVED | BUILD the additions |
| 16 | Object Capture photogrammetry | RealityKit | PROVED, iOS 17+, LiDAR only | CUT for mapping; STRETCH garnish |
| 17 | WeatherKit sun data | WeatherKit | PROVED | CUT for core; STRETCH gate |
| 18 | Phone-to-phone mesh, no router | MultipeerConnectivity | PROVED | BUILD fallback transport |

## External hardware note, confirmed Nov 13, 10pm CT

This inventory covers iPhone sensors only, but two confirmed
hardware facts change how two sections read.

- The cart is a push cart, not a driven rover. The team has an
  Elegoo Mega 2560 R3 bare board (Arduino Mega clone, 4 UARTs)
  and wires, but no motors, wheels, chassis, or Bluetooth module.
  Sagar has an HC-SR04 ultrasonic sensor. The buildable hardware
  is Mega plus wires plus HC-SR04, phones as brains, push cart.
  The Mega streams sonar ranges over USB serial and a Mac bridges
  them to WiFi. Consequence for this inventory: the IMU terrain
  test (item 6) and the haptic probing test (item 7) run on a
  pushed cart, which is fine, both measure the ground under a
  moving cart regardless of what pushes it. No section in this
  file assumes a motorized drivetrain.
- The HC-SR04 is the real sonar. The phone-speaker sonar idea
  (item 2) is a stretch experiment; the HC-SR04 is a proven
  2 cm to 400 cm ultrasonic rangefinder and the team's actual
  obstacle and ground-clearance sensor. Its data reaches the
  laptop over the Mac WiFi bridge, not the phone, so it is a
  laptop-fusion input, not a phone input. Do not pitch phone
  sonar as the robot's range sensor when the HC-SR04 is on the
  cart. Pitch the HC-SR04 as the range sensor and the phone
  chirp as the phone-to-phone homing signal, two different jobs.

## 1. Microphone plus AVAudioSession modes

Framework: AVFoundation. APIs: AVAudioSession, AVAudioEngine,
AVAudioApplication (record permission, iOS 17+).

What it measures: four microphones, 48 kHz recording, usable band
roughly 100 Hz to 8 kHz, digital bandwidth to 24 kHz by Nyquist
(PROVED, prior phone sensor scout). The session mode decides what
processing iOS applies before your app sees the samples.

Exposure: PROVED. AVAudioSession.setCategory with mode .measurement
minimizes system signal processing for the rawest input; mode
.voiceChat applies voice processing (echo cancellation, gain).
Docs: https://developer.apple.com/documentation/avfaudio/avaudiosession/mode/1616608-measurement
and https://developer.apple.com/documentation/avfaudio/avaudiosession/1771734-setcategory

Rules that matter: use .measurement for every ML or measurement
use, never .voiceChat. Voice Isolation (Control Center mic mode)
applies noise suppression and gating that distorts ML features;
Wide Spectrum preserves ambient sound. Wide Spectrum is a user
Control Center setting, not an app API; the app cannot force it,
so the demo checklist must tell the operator to set it. Multichannel
input up to maximumInputNumberOfChannels is available after
category, mode, and activation, which matters for two-mic TDOA on
one phone.

Challenge 1 relevance: the mic is a localization sensor, not just
a pest sensor. Two phones hearing the same chirp give a
time-difference-of-arrival bearing. One phone hearing its own
speaker's echo gives a rough range to a wall. The clap at session
start aligns phone clocks to sub-millisecond accuracy for
multi-phone fusion.

Verdict: BUILD. Already in use for listening (jar counter,
wingbeat). Extend to acoustic ranging in item 2.

On-device test: two phones 3 m apart, one clap. Cross-correlate
the recordings, compute the arrival-time difference, convert to
distance at 343 m/s, compare to a tape measure. Pass is within
34 cm, which is 1 ms of timing error.

## 2. Speaker as active sonar and chirp source

Framework: AVFoundation. APIs: AVAudioSession category
.playAndRecord with .defaultToSpeaker, AVAudioEngine output or
AVAudioPlayerNode for a synthesized chirp.

What it does: the built-in speaker can emit near-ultrasound chirps
at 18 to 24 kHz (PROVED, prior phone sensor scout). The mic hears
the chirp directly (for ranging between phones) or as an echo off
a surface (for sonar).

Exposure: PROVED. Audio output is a standard API; no special
entitlement. The speaker is not a calibrated acoustic source, so
output level and frequency response are UNTESTED on these phones
until the Saturday test measures them.

Challenge 1 relevance: this is the acoustic homing path the push
agent is prototyping in python/push/acoustic/. A phone that cannot
see (camera blind) and cannot hear GPS can still drive toward a
chirping phone. It is the cheapest redundant modality on the cart:
no hardware, no permission beyond the mic, no network.

Honest limits: the speaker is weak and directional; range beyond
a few metres in a noisy field is UNTESTED. Echo-based sonar needs
a hard reflective surface and a quiet room; in an open field there
is nothing to echo off. Do not pitch sonar mapping. Pitch chirp
homing between phones only, and only after the range test passes.

Verdict: STRETCH. Prototype Saturday morning; cut if the chirp is
not detectable at 3 m in the venue.

On-device test: watcher phone emits a 19 kHz, 100 ms chirp every
2 s. Brain phone records in .measurement mode. Measure detection
rate and time-of-flight distance error at 1, 3, and 5 m, indoors
and outdoors. Pass is 9 of 10 chirps detected at 3 m with distance
error under 0.5 m.

## 3. LiDAR plus ARKit scene depth and scene reconstruction

Framework: ARKit. APIs: ARWorldTrackingConfiguration with
frameSemantics .sceneDepth and .smoothedSceneDepth, ARFrame
sceneDepth and smoothedSceneDepth (ARDepthData with depthMap and
confidenceMap), configuration.sceneReconstruction .mesh and
.meshWithClassification, ARMeshAnchor, ARMeshGeometry.

What it measures: direct time-of-flight depth at 940 nm, 256x192
depth map at 60 Hz, official range up to 5 m (PROVED, Apple).
Scene reconstruction aggregates depth across frames into a
triangle mesh delivered as ARMeshAnchors. Classification labels
faces wall, floor, ceiling, table, seat, window, door, or none.

Exposure: PROVED, Pro phones only. The base iPhone 17 has no
LiDAR. Docs: https://apple-docs.everest.mt/docs/wwdc/wwdc2020-10611/
and https://apple-docs.everest.mt/docs/sample-code/arkit/visualizing-and-interacting-with-a-reconstructed-scene/
and https://developer.apple.com/documentation/arkit/arworldtrackingconfiguration/scenereconstruction

Rules that matter: call supportsFrameSemantics before enabling
depth. Confidence is qualitative only (low, medium, high); Apple
attaches no centimeter error to any level, and the fused mesh has
no confidence channel. Natural light lowers depth confidence on
reflective and absorptive surfaces. Classification is
indoor-oriented: outdoor ground, crops, and sky have no class and
come back .none, which means unclassified, not missing. The mesh
is not intended to reflect physical scene changes in real time.

Challenge 1 relevance: core. LiDAR depth is one of the three
fused modalities in PocketNav and the metric depth source in
PocketGuard. The mesh is the map the robot localizes against when
GPS dies.

Verdict: BUILD. Already core. Add two things Saturday: filter
depth by the confidence map (drop low-confidence pixels before
fusion), and export the mesh from the Friday survey as the
relocalization map.

On-device test: scan a 3 m by 3 m floor patch in sunlight and in
shade. Count the fraction of depth pixels at high confidence in
each. Then place a tape-measured target at 1, 3, and 5 m and log
the depth error at each distance. Pass is mean error under 5 cm
at 3 m in shade.

## 4. Cameras including 240fps slow motion and macro

Framework: AVFoundation. APIs: AVCaptureDevice, AVCaptureSession,
AVCaptureVideoDataOutput. Camera app specs from Apple; app-level
frame-rate access through device format selection.

What it measures: 48 MP main, ultra wide, and telephoto on the
17 Pro Max; 1080p slo-mo up to 240 fps and 4K Dolby Vision up to
120 fps (PROVED, Apple tech specs:
https://support.apple.com/en-us/125091).
48 MP macro photography with 2 cm minimum focus distance via the
ultra wide (PROVED, prior phone sensor scout). ProRAW available
for unprocessed sensor data.

Exposure: PROVED. High frame rate formats are selected through
AVCaptureDevice.formats; confirm the 240 fps format exists at
runtime on each phone, since format availability varies by device
and iOS version.

Challenge 1 relevance, split three ways:

- Cameras generally: core. ARKit VIO runs on the camera. Already
  in use. BUILD.
- 240fps slow motion for visual vibrometry: at 240 fps the
  Nyquist limit is 120 Hz (COMPUTED, 240 divided by 2), so the
  camera can resolve vibrations up to 120 Hz by tracking pixel
  motion frame to frame. Uses: measure a motor's vibration
  frequency, watch a leaf or stem oscillate, confirm the haptic
  probe in item 7 actually moved the surface. Honest limits:
  optical image stabilization fights the measurement by design,
  rolling shutter distorts fast motion, and the phone must be
  rigidly mounted. This is a measurement instrument, not a
  navigation sensor. STRETCH.
- Macro: no localization value. It photographs pests and damage
  at close range, which is evidence for the mission layer, not
  for the robot's position. CUT for Challenge 1; keep for the
  pest story only.

Verdict: BUILD the cameras as the VIO source (already done);
STRETCH the 240fps vibrometry as a Saturday measurement;
CUT macro from the localization pitch.

On-device test (vibrometry): rigidly mount the phone, film a
ruler edge taped to a speaker playing a 60 Hz tone at 240 fps,
track the edge pixel position across frames, extract the dominant
frequency by FFT. Pass is a peak within 5 Hz of 60 Hz.

Bonus note, UNTESTED: AVCaptureDevice torchMode turns the flash
LED into a signaling beacon. The watcher phone can track a
blinking torch on the cart as a fiducial at dusk. Cheap to test,
never load-bearing.

## 5. GPS plus CoreLocation

Framework: CoreLocation. APIs: CLLocationManager,
desiredAccuracy, CLLocation with horizontalAccuracy and
verticalAccuracy, CLLocationManagerDelegate.

What it measures: latitude, longitude, altitude, course, speed,
with an accuracy radius per fix. Phone GPS is far worse than
RTK (PROVED, prior work): expect metre-scale horizontal error
in open sky, worse under canopy or near buildings, and vertical
error roughly 1.5 to 2 times the horizontal error.

Exposure: PROVED. Docs:
https://developer.apple.com/documentation/corelocation
Needs location permission and a usage description string.

Challenge 1 relevance: GPS is the absolute position anchor and
the first sensor the demo kills. Its failure mode is the reason
the integrity layer exists. The fusion must use the accuracy
radius as the measurement variance, never treat a GPS fix as
truth.

Verdict: BUILD. Already core in PocketNav. One addition: log
verticalAccuracy separately and fuse the barometer (item 9) for
the Z axis instead of trusting GPS altitude.

On-device test: stand on a surveyed point (a map3d origin marker)
for 60 s outdoors, log every fix and its horizontalAccuracy.
Report the mean error and the 95th percentile error. Pass is a
reported accuracy radius that actually contains the true error
at least 90 percent of the time; if the radius lies, widen the
fusion variance.

## 6. IMU via CoreMotion at 100 Hz, passive terrain classification

Framework: CoreMotion. APIs: CMMotionManager
(startAccelerometerUpdates, startGyroUpdates,
startDeviceMotionUpdates), CMAccelerometerData, CMDeviceMotion
(attitude, gravity, userAcceleration, rotationRate).

What it measures: accelerometer (g, gravity included), gyroscope
(rad/s), magnetometer (microtesla), fused into device motion
(attitude quaternion, gravity separated from user acceleration,
bias-corrected rotation). Maximum update rate is hardware
dependent but usually at least 100 Hz (PROVED, Apple docs:
"maximum frequency at which you can request updates is
hardware-dependent but is usually at least 100 Hz").
Docs: https://apple-docs.everest.mt/docs/coremotion/getting-raw-accelerometer-events/
and https://apple-docs.everest.mt/docs/coremotion/getting-processed-device-motion-data/

Rules that matter: 100 Hz gives a 50 Hz Nyquist limit
(COMPUTED), so the IMU sees gait, posture, roll vibration, and
low-frequency shaking, not bearing-fault vibration or any
kilohertz signal. The 800 Hz accelerometer exists only on Apple
Watch during a HealthKit workout via CMBatchedSensorManager;
iPhone availability is UNVERIFIED and it is treated as NOT
available on iPhone for this weekend. Run the handler on a
background queue, never .main, at 100 Hz. One CMMotionManager
per app.

Challenge 1 relevance, split two ways:

- IMU generally: core. Gyro bridging between fixes, attitude for
  the sun compass mount, dead reckoning over seconds. Already in
  use. BUILD.
- Passive terrain classification from roll vibration: as the cart
  rolls, the accelerometer spectrum depends on the surface.
  Concrete, gravel, grass, and wet soil shake the cart
  differently. A tiny classifier on spectral features can label
  the surface under the wheels, which is a coarse position cue
  when the map knows which surfaces live where ("we are on
  gravel, so we are on the path, not the plot"). This is
  published robotics practice, but UNTESTED on this cart, this
  phone, and these surfaces. STRETCH.

Verdict: BUILD the IMU as a core fusion input (already done);
STRETCH the terrain classifier with a Saturday labeled dataset.

On-device test (terrain): roll the cart 10 m on concrete,
gravel, and grass, three runs each, logging accelerometer at
100 Hz. Compute the power spectrum per run. Pass is visible
separation between surfaces in at least one spectral band; if
the spectra overlap, cut the classifier and keep the IMU for
motion only.

## 7. CoreHaptics plus Taptic Engine ACTIVE vibration probing

Framework: CoreHaptics. APIs: CHHapticEngine,
CHHapticPattern, CHHapticEvent (transient and continuous),
CHHapticEventParameter (hapticIntensity, hapticSharpness).
Readback via CoreMotion accelerometer at 100 Hz (item 6).

What it does: the Taptic Engine is a linear resonant actuator
that can play a programmed impulse with controlled intensity and
sharpness. The probing idea: rest the phone on the ground, or
mount it rigidly to the cart so the cart frame couples to the
ground, fire a known transient impulse, and read the response
on the accelerometer. A hard surface (concrete) should return a
short, sharp ring; a soft surface (wet soil) should return a
damped, low-amplitude response; dry loose soil should sit
between them.

Exposure: PROVED. CHHapticEngine is available on iOS 13 and
later; check CHHapticEngine.capabilitiesForHardware()
.supportsHaptics before use. Docs:
https://developer.apple.com/documentation/corehaptics/chhapticengine
and https://apple-docs.everest.mt/docs/corehaptics/preparing-your-app-to-play-haptics/

Honest limits, stated at full strength, because this is the
least proven idea in the inventory:

- The Taptic Engine is designed to vibrate the phone for a human
  hand, not to drive vibration into the ground. Coupling through
  a cart mount is poor and UNTESTED.
- The accelerometer mostly reads the phone's own vibration. The
  ground's response is a small modulation on top of a large
  self-signal. Separating the two needs a baseline: fire the
  same impulse with the phone held in free air, then on each
  surface, and compare.
- The 100 Hz IMU gives a 50 Hz Nyquist limit, so only the
  low-frequency part of the response is visible.
- The haptic engine stops when the app backgrounds, and the OS
  can override haptic requests with system haptics. The probing
  app must be foreground and must silence notifications.
- Wet vs dry vs concrete discrimination is a hypothesis, not a
  result. No paper was found verifying it on a phone. Do not
  pitch it as a soil moisture sensor. Pitch it, if it works, as
  surface classification: hard vs soft ground under the wheels.

Challenge 1 relevance: if it works, it is a ground-truth surface
label at the robot's current position, which constrains where the
robot can be on a map that knows surface types. It is also the
most original sensor story in the room: the robot feels the
ground. If it fails, nothing is lost, because no other module
depends on it.

Verdict: STRETCH, EXPERIMENTAL. Time-boxed to one hour Saturday.
Cut rule is absolute: if the three surfaces do not separate in
the test below, cut it from the pitch entirely and keep it as a
single honest line in the research notes.

On-device test: phone flat on concrete, dry soil, and wet soil,
five impulses each, accelerometer logging at 100 Hz, plus five
impulses held in free air as the baseline. For each recording
compute peak amplitude, decay time to half amplitude, and
spectral centroid. Pass is non-overlapping ranges across the
three surfaces on at least one metric. If the free-air baseline
and the concrete response are indistinguishable, the phone is
measuring itself, not the ground, and the idea is dead.

## 8. Magnetometer compass plus magnetic fingerprinting

Framework: CoreMotion. APIs: CMMotionManager
startMagnetometerUpdates, CMMagnetometerData (microtesla, x/y/z),
CMDeviceMotion attitude with reference frame
CMAttitudeReferenceFrame.xMagneticNorth or .xTrueNorth.

What it measures: the local magnetic field vector. The compass
heading comes from fusing it with gravity. The magnetometer is
also available uncalibrated; device motion gives the calibrated
field.

Exposure: PROVED. Same CoreMotion docs as item 6:
https://apple-docs.everest.mt/docs/coremotion/getting-processed-device-motion-data/

Challenge 1 relevance, split two ways:

- Compass: core for Phone 3. Always available, always suspect
  near a robot, because motors, power electronics, and metal
  shift it. That is why the integrity layer quarantines it and
  why the sun compass exists. BUILD, already in the
  architecture.
- Magnetic fingerprinting: record the magnetic field vector along
  a path, then match a live reading to the recorded map to
  estimate position. It works indoors, where steel structures
  make the field lumpy and distinctive. Outdoors on a farm the
  field is nearly uniform, so fingerprints are weak, and the
  robot's own motors corrupt the reading anyway. CUT for
  outdoor field use. It stays a legitimate technique for the
  indoor venue, but building a venue fingerprint map is a
  rabbit hole with no time left.

Verdict: BUILD the compass as one heading source among three
(already in the architecture); CUT magnetic fingerprinting for
this weekend.

On-device test (compass): log magnetometer heading next to the
sun compass heading outdoors for 60 s, then hold a magnet near
the phone for 10 s and confirm the heading swings while the sun
heading holds steady. This is the sun compass kill test in
THREE-PHONE-ARCHITECTURE.md; run it once and record it.

## 9. Barometer via CMAltimeter for altitude

Framework: CoreMotion. APIs: CMAltimeter,
isRelativeAltitudeAvailable, startRelativeAltitudeUpdates,
CMAltitudeData (relativeAltitude in metres, pressure in kPa).

What it measures: barometric pressure and relative altitude
change since the first sample, which always reads zero. Absolute
altitude is also available on newer iOS via
startAbsoluteAltitudeUpdates. Update cadence is about 1.3 s
after a first sample at about 2.6 s (PROVED, WWDC 2015 session
705). Weather changes over long durations drift the reading, so
Apple advises against using it over long durations.

Exposure: PROVED. Docs:
https://developer-apple-comproxy.boingomedia.com/tutorials/data/documentation/coremotion/cmaltimeter.md
and https://apple-docs.everest.mt/docs/wwdc/wwdc2015-705/
Needs the NSMotionUsageDescription key in Info.plist.

Challenge 1 relevance: altitude is the axis GPS is worst at.
On a flat field the barometer is a nearly free Z-axis constraint:
if the barometer says the robot has not changed height, the
fusion should not let the Z estimate wander. It also detects
ramps, ditches, and the cart tipping onto a slope. It is the
cheapest sensor fusion win in this inventory: one API, no
calibration, no extra hardware, already logged by Phone 3.

Verdict: BUILD. Fuse relative altitude as a Z constraint with a
slowly growing variance (weather drift), and log pressure
alongside every pose. Do not use it as an absolute altitude
source.

On-device test: carry the phone up and down a known 3-step
staircase three times, logging relative altitude. Then leave the
phone stationary for 30 minutes and log the drift. Pass is step
changes visible above the noise floor and 30-minute drift under
1 m.

## 10. UWB via NearbyInteraction

Framework: NearbyInteraction. APIs: NISession, NISessionDelegate,
NINearbyPeerConfiguration (peerToken:), NINearbyObject (distance,
direction as a simd_float3, horizontalAngle), NIDeviceCapability,
NISession.deviceCapabilities.

What it measures: distance and direction to a peer device with a
UWB chip, using two-way time-of-flight radio ranging. All three
fleet phones carry second-generation UWB chips (iPhone 15 and
later except the e models), which support extended distance
measurement (EDM) at significantly farther range than the
first-generation chip. iOS gives distance plus direction; watchOS
gives distance only.

Exposure: PROVED. Docs:
https://developer.apple.com/documentation/nearbyinteraction/
and https://apple-docs.everest.mt/docs/nearbyinteraction/initiating-and-maintaining-a-session/
Requires the NSNearbyInteractionUsageDescription key and a user
permission prompt on first run. Discovery tokens must be
exchanged over a channel the app provides: Multipeer
Connectivity, Core Bluetooth, or a server. The framework does
not discover peers by itself. Check
NISession.deviceCapabilities.supportsDirectionMeasurement and
.supportsExtendedDistanceMeasurement at runtime.

Challenge 1 relevance: this is the single best new idea in this
inventory (see the verdict section at the end). UWB is the
last-resort modality: it works in dust, in darkness, and with no
GPS, no light, and no visual features, because it is radio
ranging, not vision. When GPS is denied, the camera is blind,
and LiDAR is dropped, the robot can still range to the watcher
phone on its tripod at a known position. One anchor constrains
the radial direction well and the tangential direction poorly;
the push agent's fusion/range_fusion.py already implements the
linearized range update and measures that tradeoff. Two anchors
(two static phones) would constrain both axes, but the fleet
has only one static phone, so the honest claim is radial
constraint plus a health signal, not full positioning.

Honest limits: UWB needs line of sight for best accuracy; a
body or a metal panel between the phones degrades it. The
framework times out a peer that leaves range or closes the app.
Only one extended-distance session per device at a time. Range
claims vary by chip generation and environment; Apple publishes
no single number, so the Saturday test measures it. Never claim
a centimetre number the team has not measured.

Verdict: BUILD. Top priority new sensor. Wire the ranging into
the PocketNav health monitor as a fourth modality with its own
health score, following the push agent's fusion module.

On-device test: two phones, one static on a tripod, one moving.
Measure reported distance against a tape measure at 1, 2, 3,
and 5 m, ten samples each, indoors and outdoors. Then put a
cardboard panel between them and repeat at 2 m. Pass is mean
error under 20 cm at 3 m line of sight, and a visible
degradation (larger spread, not silent wrong numbers) through
the panel.

## 11. NFC ground checkpoints via CoreNFC

Framework: CoreNFC. APIs: NFCNDEFReaderSession,
NFCNDEFReaderSessionDelegate, NFCTagReaderSession,
NFCNDEFTag, NFCReaderUsageDescription.

What it measures: nothing continuous. An NFC tag read is a
discrete event: the phone passed within a few centimetres of a
tag whose ID maps to a known surveyed position. It is an
absolute position fix, not a measurement with noise.

Exposure: PROVED. Docs:
https://apple-docs.everest.mt/docs/corenfc/
and https://apple-docs.everest.mt/docs/corenfc/building-an-nfc-tag-reader-app/
Requires the Near Field Communication Tag Reading capability
(entitlement com.apple.developer.nfc.readersession.formats) and
the NFCReaderUsageDescription string. Reader sessions require
the app to be foreground; each session is time-limited (60 s in
the original design, restart as needed). Background tag reading
exists on iPhone XS and later but is a system feature, not an
app API; the app-level path is a foreground session. Tags cost
under a dollar each in bulk.

Challenge 1 relevance: cheap absolute checkpoints. A tag buried
at each end of a row gives the robot a ground-truth position fix
twice per row, which bounds VIO drift for free. It is the
lowest-tech sensor in the inventory and the most reliable: no
calibration, no power, no drift, no weather dependence.

Honest limits: read range is a few centimetres. The phone must
pass nearly over the tag, which means the tag goes on the ground
and the phone rides low on the cart, or the checkpoint is a
deliberate tap moment rather than a drive-over. A tag the robot
never gets near is a tag that never fires. Do not pitch NFC as
continuous localization; pitch it as drift-bounding checkpoints.

Verdict: STRETCH. Buy or borrow five tags Friday night, survey
their positions, test the drive-over read rate Saturday. If the
cart mount height kills reads, either lower the phone or cut to
a tap moment at the start and end of the course.

On-device test: one tag taped to the floor, phone in the cart
mount, drive over it five times at walking speed. Log reads.
Pass is 4 of 5 reads. Repeat with the phone held at 10 cm and
at 30 cm above the tag to find the working height.

## 12. BLE beacons as landmarks

Framework: CoreLocation for seeing beacons; CoreBluetooth plus
CoreLocation for being one. APIs: CLBeaconRegion,
CLBeaconIdentityConstraint, startMonitoring(for:),
startRangingBeacons(in:), CLBeacon (proximity, accuracy, rssi),
CLBeaconRegion.peripheralData for advertising as a beacon via
CBPeripheralManager.

What it measures: zone-level proximity, not distance. Ranging
reports immediate, near, far, or unknown, plus an accuracy
estimate in metres. Apple docs state explicitly that ranging
"does not offer a precise distance, nor should you rely on the
strength of a beacon's signal to compute that information
yourself." Range is tens of metres; bodies, water, and metal
attenuate 2.4 GHz heavily. Monitoring is capped at 20 regions
per app. Ranging is a foreground activity. An iPhone can act as
a beacon, but only while the app is frontmost, the screen is on,
and the phone is unlocked.

Exposure: PROVED. Docs:
https://apple-docs.everest.mt/docs/corelocation/determining-the-proximity-to-an-ibeacon-device/
Note: iBeacon advertisements cannot be read via CoreBluetooth;
iOS routes them through Core Location only.

Challenge 1 relevance: weak. A beacon tells the robot which
zone it is in, not where it is. That is a useful cross-check
("we should be near the barn beacon") but it cannot feed a
metric fusion filter without violating Apple's own guidance.
UWB (item 10) does the same job with real distance, and NFC
(item 11) does the checkpoint job with real position. Beacons
lose to both.

Verdict: CUT for metric localization. Keep as a one-line
fallback in the research notes only: if UWB and NFC both fail
Saturday, a beacon zone check is better than nothing, and the
watcher phone can advertise as the beacon at zero hardware
cost.

On-device test (only if revived): one beacon at a known point,
walk the phone away in 1 m steps to 10 m, log proximity and
accuracy at each step. Expect noisy, non-monotonic accuracy;
that result is the reason for the CUT verdict, so record it.

## 13. Neural Engine plus CoreML on-device inference

Framework: CoreML. APIs: MLModel, MLModelConfiguration
(computeUnits .all, .cpuAndNeuralEngine, .cpuOnly),
MLMultiArray, MLFeatureProvider. Conversion from PyTorch via
the open-source coremltools package.

What it does: runs trained models on the phone's CPU, GPU, and
Neural Engine, with no network connection, keeping data on the
device. Core ML dispatches work across compute units to
minimize latency, memory, and power. Models can be bundled in
the app or downloaded and compiled at runtime. On-device
retraining and fine-tuning are supported for updatable models.

Exposure: PROVED. Docs: https://developer.apple.com/documentation/coreml
Apple publishes no official TOPS figure for the A19 Pro;
third-party estimates range from about 35 to about 50 TOPS
INT8 and must be treated as estimates, never quoted as Apple
numbers.

Challenge 1 relevance: every on-device model in the entry runs
here: the YOLO detector in PocketGuard, the wingbeat classifier
when it lands, the terrain classifier in item 6, the sound
classifier in item 14. Edge compute is what makes the
three-phone architecture possible: each phone decides locally
and sends decisions, never raw video, to the laptop.

Rules that matter: create one model instance and reuse it;
loading compiles the model and warms the Neural Engine, and
reloading per prediction is the most common cause of jank.
Leave computeUnits at .all unless profiling shows a reason to
pin it. Do not assume Neural Engine execution; Core ML falls
back to GPU or CPU per layer. Watch thermals: sustained Neural
Engine load plus LiDAR plus camera is the hottest combination
on the phone, and a throttling phone fails silently.

Verdict: BUILD. Already core. Saturday job is measuring
inference latency on the real phones for each model, not adding
new models.

On-device test: run the wingbeat classifier and the YOLO model
each 100 times on Phone 1 and Phone 2, log per-inference
latency and the 95th percentile. Pass is p95 under 100 ms for
the wingbeat model and under 200 ms for YOLO at the demo frame
rate. If either misses, shrink the model or the input size.

## 14. SoundAnalysis on-device sound classification

Framework: SoundAnalysis. APIs: SNAudioStreamAnalyzer,
SNAudioFileAnalyzer, SNClassifySoundRequest (built-in
classifierIdentifier .version1, or a custom Core ML model),
SNResultsObserving.

What it does: classifies audio in real time from a mic stream
or from a file, entirely on device. The built-in version 1
classifier recognizes over 300 sound categories (speech, music,
appliances, environmental sounds). A custom Core ML sound
classifier can be loaded instead.

Exposure: PROVED. Docs:
https://developer.apple.com/documentation/soundanalysis
and https://apple-docs.everest.mt/docs/soundanalysis/classifying-sounds-in-an-audio-stream/
Stream analyzers need PCM audio; feed them from an
AVAudioEngine tap on a dedicated queue so classification never
blocks the audio engine.

Challenge 1 relevance: indirect but real. SoundAnalysis is the
streaming pipeline the wingbeat classifier wants: it handles
windowing, overlap, and result delivery, and the team would
only supply the model. Two honest limits: the built-in 300
labels include no insect or pest categories, so the built-in
classifier cannot name a pest; and a custom model must be a
Core ML sound classifier, while the team's wingbeat CNN is a
spectrogram CNN with a log-mel input, so wrapping it for
SNClassifySoundRequest needs a model-format check. Running the
wingbeat CNN directly through Core ML is simpler and already
planned. SoundAnalysis adds the most value as a second opinion
stream: run the built-in classifier alongside the wingbeat CNN
and log when it hears machinery, speech, or wind, which are
noise conditions the integrity layer should know about.

Verdict: STRETCH. Do not rewire the wingbeat path onto
SoundAnalysis this weekend. Do add a built-in-classifier noise
log if the Saturday build has slack: it turns "the mic heard
something" into "the mic heard a tractor," which is a context
signal the fusion can use.

On-device test: play a recorded jar clip and a recorded
wingbeat clip through the built-in classifier. Confirm it does
not label either as an insect (expected: it will not), and
record what it does label them as. That negative result is the
evidence for keeping the custom CNN as the classifier.

## 15. Vision framework on-device ML

Framework: Vision. APIs: VNImageRequestHandler,
VNSequenceRequestHandler, VNDetectHumanBodyPoseRequest (19
joints), VNDetectHumanBodyPose3DRequest (3D joints, uses
AVDepthData when available, does not require LiDAR),
VNGenerateOpticalFlowRequest, VNDetectBarcodesRequest,
VNRecognizeTextRequest, VNTrackObjectRequest, VNCoreMLRequest,
VNClassifyImageRequest. A newer Swift-only async API exists
from iOS 18; the VN-prefixed API works from iOS 11.

What it does: more than two dozen on-device computer vision
operations, running on the Neural Engine when available, GPU
otherwise, CPU as a last resort, in milliseconds per request,
with no network and no per-call cost.

Exposure: PROVED. Docs:
https://developer.apple.com/documentation/vision
and https://apple-docs.everest.mt/docs/wwdc/wwdc2020-10653/

Challenge 1 relevance: Vision is already in use for body pose
in PocketGuard. Three additions matter for localization:

- VNGenerateOpticalFlowRequest: pixel motion between frames,
  independent of ARKit. It is a second opinion on motion: if
  ARKit says the robot moved forward and optical flow agrees,
  trust it; if they disagree, the health monitor notices. This
  is a VIO-independent motion cue from an API the team already
  uses. BUILD.
- VNDetectBarcodesRequest: reads QR codes. A printed QR code is
  a checkpoint the camera reads from metres away, unlike NFC
  (item 11), which needs centimetres. QR checkpoints complement
  the ArUco markers already in PocketNav and are easier to
  print and debug. BUILD.
- VNRecognizeTextRequest: reads text in the scene. Row signs,
  plot markers, and building labels become semantic position
  fixes ("Row 12, north end") with no cloud call. This is the
  on-device version of the VLM place recognition idea in the
  push agent's scope, and it works offline. BUILD as a
  stretch-to-build: wire it Saturday if the QR work lands early.

Verdict: BUILD the three additions in the order above: optical
flow cross-check, QR checkpoints, text recognition. All three
are small code on an API already in the app.

On-device test: drive the cart 5 m in a straight line while
logging ARKit motion and Vision optical flow; compute the
correlation between the two motion signals. Separately, hold a
printed QR code at 1, 2, and 3 m and log read success. Pass is
flow direction agreeing with ARKit on 9 of 10 frames and QR
reads at 2 m.

## 16. Object Capture and photogrammetry on iOS

Framework: RealityKit. APIs: ObjectCaptureSession,
ObjectCaptureView, PhotogrammetrySession, PhotogrammetrySession
Configuration and Request detail levels.

What it does: turns 48 to 64 photos of an object, taken from
angles around it, into a textured 3D USDZ model. On-device
reconstruction on iOS supports only the reduced detail level;
full detail needs a Mac. Available on iPhone 12 Pro and later
LiDAR devices, iOS 17 and later. The capture session can save
LiDAR depth with the images for better Mac reconstruction.

Exposure: PROVED. Docs:
https://apple-docs.everest.mt/docs/wwdc/wwdc2023-10191/
Note the scope: Object Capture is object-scale. It reconstructs
a thing you can walk around, not a field you drive across.

Challenge 1 relevance: almost none for localization. It does
not map fields, it does not produce a relocalization map, and
its output (USDZ) is not a format the navigation filter reads.
Its honest use is garnish: scan a pest trap, a plant, or a soil
sample as a 3D object and show it on the map as the hotspot's
evidence. That is a nice stage visual, not a localization
result.

Verdict: CUT for mapping and localization. STRETCH as a demo
garnish only if Saturday has slack after the core build: one
Object Capture scan of a trap, shown on the map pin.

On-device test (only if attempted): scan a shoebox-sized object
with 50 photos on the 17 Pro Max, confirm a USDZ is produced
on device, and time it. If it takes more than 10 minutes, cut
it; the demo cannot wait.

## 17. WeatherKit sun position data for the sun compass

Framework: WeatherKit. APIs: WeatherService.shared,
weather(for:including:), DayWeather.sun (sunrise, sunset,
solarNoon, solarMidnight, civil and nautical twilight times),
CurrentWeather (cloudCover, daylight flag).

What it does: hyperlocal weather from Apple's weather service,
including sunrise and sunset times and cloud cover fraction.

Exposure: PROVED. Docs:
https://apple-docs.everest.mt/docs/wwdc/wwdc2022-10003/
Requires the WeatherKit capability and entitlement, a network
connection, and visible attribution wherever the data is shown.
Free tier is 500,000 calls per month per developer account.

Challenge 1 relevance: smaller than it looks. WeatherKit gives
sunrise and sunset TIMES. It does not give the sun's current
azimuth or elevation, which is what the sun compass needs. The
sun compass computes azimuth locally from latitude, longitude,
date, and time with the NOAA solar position algorithm, offline,
to well under 1 degree. WeatherKit cannot replace that
computation. What WeatherKit can do is gate it: cloud cover
above a threshold means no usable shadow, so the sun compass
reports "no sun" before it even looks. That is a health signal,
not a heading source.

Verdict: CUT for the core sun compass; the NOAA computation
stays local and offline. STRETCH as a cloud-cover gate if the
Saturday build has slack and the entitlement is already set up.
Do not spend Friday night on WeatherKit setup; the entitlement
and attribution are real work for a marginal gain.

On-device test (only if attempted): fetch the daily forecast
for the venue, compare the reported cloud cover to the visible
sky, and confirm the sun compass agrees with the gate (sun
visible means gate open). One fetch, one look up, done.

## 18. MultipeerConnectivity phone-to-phone mesh without a router

Framework: MultipeerConnectivity. APIs: MCPeerID, MCSession,
MCNearbyServiceAdvertiser, MCNearbyServiceBrowser,
MCSessionDelegate, send(_:toPeers:with:) for data,
sendResource for files.

What it does: discovers nearby Apple devices and exchanges
data, streams, and files over peer-to-peer Wi-Fi and Bluetooth,
with no router, no internet, and no accounts. Sessions support
up to 8 peers including the local peer. The framework picks the
transport; the app sees one session.

Exposure: PROVED. Docs:
https://developer.apple.com/documentation/multipeerconnectivity
and https://apple-docs.everest.mt/docs/multipeerconnectivity/mcsession/
Note: recent Apple technotes point developers toward the
Network framework for new peer-to-peer work, and at least one
2026 reference marks MultipeerConnectivity deprecated. It
remains functional and is the fastest path this weekend; the
team should confirm it compiles without a deprecation error in
the current Xcode and treat the Network framework as the
successor for any post-hackathon work.

Challenge 1 relevance: two jobs. First, fallback transport:
if venue Wi-Fi dies, the three phones keep talking to each
other and to the laptop over peer-to-peer Wi-Fi. The current
architecture assumes one Wi-Fi network; this removes that
single point of failure. Second, UWB discovery: Nearby
Interaction needs a channel to exchange discovery tokens, and
Multipeer Connectivity is Apple's own recommended channel for
it. Without it, the UWB session in item 10 has no handshake.

Verdict: BUILD as the fallback transport and the UWB token
channel. Small code, large robustness win. It does not replace
the Wi-Fi dashboard; it keeps the mission alive when Wi-Fi
does not.

On-device test: three phones, Wi-Fi router off, all in
airplane mode with Wi-Fi and Bluetooth re-enabled. Connect a
session, send a 1 KB pose packet 100 times from each phone,
measure delivery rate and round-trip time. Pass is 95 percent
delivery with median round trip under 100 ms.

## What is NOT available to apps

Never pitch these. Each one has been checked and is either
absent from the hardware or locked behind a private API.

- Ambient light sensor: NOT EXPOSED. No public API reads lux.
  The sensor exists for automatic brightness only. Workaround:
  estimate brightness from the camera exposure values, which
  AVCaptureDevice does expose; label it an estimate, never a
  light reading.
- Raw thermal data: no thermal sensor exists on any iPhone, and
  no thermal API exists. A FLIR One attachment is external
  hardware, not the phone. Never claim the phone senses heat.
- Wi-Fi RTT (802.11mc) ranging: NOT EXPOSED on iOS. It is an
  Android-only API (WifiRttManager). iOS apps cannot range to
  access points.
- Wi-Fi SSID scanning and signal strength: no public API.
  NEHotspotHelper can scan only with a special Apple-approved
  entitlement and only while the user is in Wi-Fi Settings.
- Wi-Fi Aware (NAN): not implemented on iPhone. No API.
- Wi-Fi Direct: no public API. Apple uses it internally for
  AirDrop and AirPlay; third-party apps cannot open a Wi-Fi
  Direct link.
- Proximity sensor distance: binary only. UIDevice
  proximityState reports near or far, never a distance in
  centimetres. It is a face detector, not a rangefinder.
- NFC peer-to-peer and card emulation: NOT EXPOSED to
  third-party apps. Core NFC supports reader and writer mode
  only.
- Raw GPS (pseudorange, satellite count, carrier phase): NOT
  EXPOSED. Apps get a processed CLLocation with an accuracy
  radius, nothing lower level.
- iBeacon advertisements via CoreBluetooth: intentionally
  blocked. iBeacon packets are routed through Core Location
  only; CoreBluetooth never sees them.
- 800 Hz accelerometer on iPhone: CMBatchedSensorManager
  delivers 800 Hz accel on Apple Watch during a HealthKit
  workout. iPhone availability is UNVERIFIED and it is treated
  as NOT available on iPhone for this weekend. The iPhone IMU
  ceiling is 100 Hz.
- ARKit VIO internals: no raw visual-inertial odometry output,
  no covariance, no API to disable the LiDAR contribution.
  ARKit is a black box; the fusion layer works with its pose
  output, never its internals.
- Battery temperature, battery health, hardware MAC address:
  not exposed to apps. Shown in Settings only.

## Top 5 capabilities the team is not already using

Ranked by Challenge 1 value divided by Saturday build cost.

1. UWB ranging (item 10). The last-resort modality. Works when
   GPS, camera, and LiDAR all die. All three phones have
   second-generation UWB. The fusion code already exists in
   python/push/fusion/. Cost is one Swift session plus the
   Saturday range test.
2. NFC ground checkpoints (item 11). Absolute position fixes
   for under a dollar a tag. No calibration, no power, no
   drift. Bounds VIO drift twice per row. Cost is five tags and
   one drive-over test.
3. Barometer fusion (item 9). The Z axis GPS is worst at,
   nearly free. One API, already logging on Phone 3. Cost is a
   few lines in the fusion filter.
4. Vision optical flow plus QR checkpoints (item 15). A
   VIO-independent motion cue and camera-readable absolute
   fixes, both on-device, both on an API already in the app.
   Cost is small code on a framework the team already ships.
5. Haptic active probing (item 7). The highest-novelty
   experiment in the inventory: the robot feels the ground.
   Ranked fifth because it is EXPERIMENTAL and may fail the
   Saturday test. If it passes, it is the most original sensor
   story in the room. If it fails, it costs one hour and is cut
   cleanly.

## The single best new idea

UWB ranging between the phones as the last-resort localization
modality.

Why: it answers the Challenge 1 prompt in its own language.
The prompt asks how the robot maintains useful localization
when one sensing source becomes degraded or unavailable. Every
team will answer with camera, depth, and LiDAR fusion. UWB is
a fourth modality no other team has, and it is the only one
that survives the total failure case: GPS denied, camera
blind, LiDAR dropped, and the robot still knows its distance
to a known anchor, to centimetres, by radio. It turns the
three-phone fleet into a positioning network instead of three
separate sensors. The demo moment writes itself: kill every
sensor on stage, watch the UWB range hold, watch the robot
keep its position. The framework is public and documented, all
three phones carry the chip, the fusion code is already
written, and the Saturday test takes 30 minutes. That is the
highest wow per hour in this inventory.

The honest version of the claim: one anchor constrains the
radial direction, not full position. Say "the robot still knows
its distance to base when everything else dies," never "UWB
replaces GPS."

## Saturday test schedule, in order

Run these in order. Each has a pass rule in its section. Stop
a test at its time box and cut the capability if it fails.

1. UWB range test, 30 min (item 10). Two phones, tape measure,
   1 to 5 m, cardboard panel.
2. NFC drive-over test, 20 min (item 11). Five tags, five
   passes, working height check.
3. Barometer staircase and drift test, 35 min (item 9). Three
   stair runs, 30 min stationary drift log running in the
   background during other tests.
4. Acoustic chirp test, 30 min (item 2). 19 kHz chirp,
   detection rate and distance error at 1, 3, 5 m.
5. Terrain roll test, 30 min (item 6). Concrete, gravel,
   grass, three runs each, spectra compared.
6. Haptic probing test, 60 min hard cap (item 7). Concrete,
   dry soil, wet soil, free-air baseline, five impulses each.
7. Vision QR and optical flow test, 30 min (item 15). QR reads
   at 1 to 3 m, flow vs ARKit correlation on a straight drive.
8. Multipeer no-router test, 20 min (item 18). Router off, 100
   packets per phone, delivery rate and latency.
9. 240fps vibrometry test, 30 min (item 4). Speaker tone at
   60 Hz, edge tracking, FFT peak check.
10. Sun compass kill test, already scheduled in
    THREE-PHONE-ARCHITECTURE.md. Run it outdoors in direct sun.

## Do-not-pitch lines

- Never claim the phone senses heat. It has no thermal sensor.
- Never claim Wi-Fi ranging. iOS exposes no Wi-Fi RTT API.
- Never claim the ambient light sensor. No public API reads it.
- Never claim the proximity sensor measures distance. It is a
  binary near/far flag.
- Never claim BLE beacons give metric distance. Apple docs say
  ranging does not offer a precise distance.
- Never claim the 800 Hz accelerometer on iPhone. That is an
  Apple Watch HealthKit workout feature.
- Never claim NFC reads at a distance. Range is a few
  centimetres.
- Never claim magnetic fingerprinting works outdoors on a farm.
  The field is uniform there and the robot corrupts it.
- Never claim WeatherKit gives the sun's current position. It
  gives sunrise and sunset times; azimuth is computed locally.
- Never claim Object Capture maps a field. It reconstructs
  small objects, not terrain.
- Never claim the haptic probe measures soil moisture. At best
  it classifies hard vs soft ground, and only if the Saturday
  test passes.
- Never claim a UWB accuracy number the team has not measured
  on these phones.
