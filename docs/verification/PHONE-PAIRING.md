# Phone pairing and manual QA

Owner: phone operator with the hardware/software lead. Exit check: record
both handset identities, complementary roles, a successful token exchange,
non-null UWB distances, reference comparisons and saved run logs. Installation
or a capability flag alone does not complete this checklist. Root owns
signing, installation and device actions; this document performs none.

## Pairing choice and verified hardware capability

DESIGN preferred pair: iPhone 16 Pro on the cart as Brain, regular iPhone 17
fixed as Anchor. PROVED/SOURCE: Apple lists LiDAR and a second-generation
Ultra Wideband chip on [iPhone 16 Pro](https://support.apple.com/en-us/121031).
Apple lists a second-generation Ultra Wideband chip on the
[regular iPhone 17](https://support.apple.com/en-us/125089); its published
sensor list has no LiDAR. This supports the hardware pairing choice. It
establishes no app precision, operating range or field performance.

Current reported test pair: iPhone 17 Pro Max as Brain and iPhone 17 Pro as
Anchor. Explicit roles support this pairing even though both have LiDAR.
PROVED/SOURCE: Apple lists LiDAR and second-generation Ultra Wideband on
[iPhone 17 Pro](https://support.apple.com/en-us/125090) and
[iPhone 17 Pro Max](https://support.apple.com/en-us/125091). Confirm the actual
models on the handsets. Both phones must pass the app's runtime capability
checks; physical ranging remains UNTESTED until observed. Apple notes
Ultra Wideband availability varies by region.

Select Brain (cart) and Anchor (fixed) explicitly before Start. The role
picker is locked during a run. Brain posts `brain` and reads `anchor`;
Anchor posts `anchor` and reads `brain`. LiDAR availability never assigns a
role. A regular Anchor need not supply scene depth. Missing direction or
EDM capability must be recorded, never treated as an automatic role change.

## Fixed-anchor meaning and boundaries

Mount Anchor rigidly at a marked position for the run. Survey that position
in the course's reference frame and record the survey method, uncertainty,
mounting height, orientation and phone reference point. A phone GPS fix is
not a surveyed coordinate. If the anchor moves, stop and re-establish its
reference before comparing results. The current native UI has no surveyed
anchor-coordinate input; record the survey separately with the run.

A distance to a fixed phone alone does not establish an absolute cart
position. The native app logs and streams UWB; the scored Python filter
does not consume those UWB records. The laptop relay exchanges discovery
tokens, not a surveyed position or treatment decision. UWB requires no
manual application-level phone clock synchronization: NearbyInteraction
provides its ranging result. Each phone's `t_mono` is its own monotonic
clock; do not subtract timestamps from different phones as time of flight.
Any cross-phone log alignment is a separate analysis problem.

Unsigned compilation, signed installation, app launch, local model load,
text generation, two-phone ranging and acoustic calibration are separate
checks. No phone pairing authorizes treatment, changes the deterministic
gate, or establishes autonomous driving. Model RAM headroom, thermal
behavior, battery cost, precision and calibration remain UNMEASURED until
measured on the actual handset and app version.

## Start from the repository root

DESIGN service ports: receiver 8765, token relay 8766. Run each foreground
service in its own terminal; keep existing root-owned services if already
running rather than starting duplicates.

```sh
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765)
```

```sh
.venv/bin/python python/push/uwb/token_relay.py --port 8766
```

Connect both phones and laptop to the same reachable network. Enter the
laptop's current LAN IP and receiver port on both phones. The app constructs
the relay address from that host and the relay's DESIGN port. A previous
session's LAN address is not permanent. Event Wi-Fi isolation can prevent
token exchange; verify both phones can reach the laptop, or use an agreed
hotspot. Keep both apps in the foreground. Choose the complementary roles,
then tap Start run on both phones.

## Manual phone QA checklist

These checks derive from [BUILD.md](../../apps/ios/BUILD.md),
[the native role/session source](../../apps/ios/PocketNav/DemoController.swift),
and [the UWB test protocol](../../apps/ios/uwb/UWB-TEST.md). All distances,
times and acceptance bars below are DESIGN protocol values, never results.
Earlier protocol predictions about obstructions or camera behavior are
hypotheses to check; record what actually happens.

- [ ] Record Settings > General > About model name and model number, OS
  version, selected Brain/Anchor role, app bundle/build, source revision,
  install/launch outcome, operator, date, network and run IDs for each phone.
  The generic `iPhone` device string in a run log does not establish model.
- [ ] Install the reviewed signed app on both phones. Handle Trust and
  Developer Mode prompts. Allow the app's local network, camera, location
  while using the app, and Nearby Interaction permissions. Record denial
  or unavailable capability. Microphone permission is requested only when
  the operator explicitly starts the optional Audio bench.
- [ ] Choose complementary roles before Start. Verify both receive the
  `uwb_capability` event and the Run stats UWB row. Capability is not ranging;
  require `uwb` records with a non-null `distance_m`. Keep missing values
  null. `edm_local_supported`, `edm_peer_supported` and `edm_requested` do not
  prove activation; `edm_active` remains null because the SDK provides no
  active-state signal.
- [ ] Walk the Brain phone along a taped DESIGN 10 m out-and-back course.
  Record the actual traveled distance, trajectory length and return error.
  This measures the exact handset/OS behavior; no literature drift number
  substitutes for it.
- [ ] Run a DESIGN 30 s streaming session. Stop and share the local log.
  Verify receiver output, unique run IDs, sequence continuity and the
  expected session/pose/IMU/GPS/health/event records, plus checkpoint/UWB
  records when those events occur. Preserve both phone-local and laptop
  logs; full-rate IMU and decimated streaming need not have equal counts.
- [ ] Tape-distance test: use DESIGN reference distances 1, 2, 3, 5 and 8 m,
  clear line of sight and a fixed orientation. Record DESIGN 30 s at each.
  Keep Anchor fixed and place Brain at each marked position, recording the
  exact reference points used. Compute median distance error, standard
  deviation, valid count and missing-distance fraction from the saved logs.
  Repeat a distance with DESIGN 90 degree phone rotation and record bias.
- [ ] Direction test: Anchor at DESIGN 3 m; rotate Brain through DESIGN
  headings 0, 45, 90, 135, 180, 225, 270 and 315 degrees. Record DESIGN 10 s
  per heading after a slow camera sweep. Report direction availability and
  angular error when available; no direction is not a zero-angle reading.
- [ ] Obstruction test at DESIGN 3 m: person, cardboard and foil in turn,
  DESIGN 10 s each. Record distance/direction availability and error rather
  than assuming a material will produce the desired failure.
- [ ] Cover the Brain camera at DESIGN 3 m for DESIGN 10 s. Compare UWB
  distance and direction with the uncovered reference and observe VIO
  behavior. Distance survival is a test hypothesis, not an asserted result.
  Also test the actual venue's canopy/GPS and blank-wall/depth behaviors.
- [ ] Stop and restart both phones in either order. The source keeps polling
  tokens and accepts a changed peer token. Confirm old-token reuse does not
  leave the pair stuck. If still waiting after DESIGN 10 s, stop/start both;
  if a relay restart is needed, record the failure and recovery explicitly.
- [ ] Optional outdoor extension only after the baseline: DESIGN 15, 25 and
  40 m reference positions. Record availability and errors without promising
  extended range. EDM capability or a request flag is not active-EDM proof.
- [ ] Keep the acceptance bars predeclared: DESIGN median error below 0.3 m
  at 5 m with 30 samples; direction within 15 degrees at 3 m when reported;
  camera-covered distance within 0.5 m at 3 m. Report actual n, reference
  method and missingness. Failure changes the demo claim, not the bar.
- [ ] Stop sensor capture before manually loading the local assistant.
  Check successful load, generation, Stop, Unload and reopening separately;
  the SYNTHETIC sample remains labeled. Record actual latency, memory,
  thermal state and failures only when observed. Generated commentary has
  no gate or treatment authority. A smoke launch must not start a microphone.
- [ ] Optional Audio bench: explicitly start ambient capture, stop or wait
  for its DESIGN bound, share raw WAV/sidecar and separate diagnostic, and
  inspect actual route/rate/sample count/integrity. Operational classification
  stays uncertain. A chirp needs a separate explicit tap, low volume and
  [the acoustic protocol](../AUDIO-CALIBRATION.md); range stays UNMEASURED
  until physical calibration. Never start recording or emission merely to
  open the screen or load the text model.

Write observed outcomes and evidence paths into the shared verification
ledger through root. Keep unchecked items open and preserve raw logs. The
current session's successful base-app installation/launch does not establish
that a later model-enabled update or the other phone has passed.
