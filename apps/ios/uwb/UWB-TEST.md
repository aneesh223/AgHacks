# UWB on-device test

Timebox: 45 minutes Saturday. Two phones, one laptop, one tape
measure, one roll of masking tape, one sheet of aluminium foil, one
cardboard box. Run the token relay on the laptop first
(`python3 token_relay.py`, port 8766) and confirm both phones can
reach it on the event Wi-Fi. If the phones cannot reach the laptop,
stop: the relay is the token exchange channel and nothing ranges
without it.

Pass criteria (the numbers the pitch will quote, if they hold):
- Distance: median error under 0.3 m at 5 m, 30 samples.
- Direction: within 15 degrees of the tape-measure heading at 3 m,
  whenever a direction is reported at all.
- Camera-covered: distance still available and within 0.5 m at 3 m.
  This is the kill-test fact the demo depends on.

Record everything. The app logs UWBRecord JSONL to the laptop; keep
the run files. A number with no log file does not go on a slide.

App wiring: PocketNav provides explicit UWB role selection near laptop/run controls.
~~PocketNav picks its UWB role from LiDAR support (DESIGN): the iPhone 16 Pro posts as brain and reads anchor; base iPhone 17 posts as anchor and reads brain.~~
Struck Nov 13: physical test phone choices changed, and LiDAR is a
capability, not a UWB role. Brain (cart) posts as `brain` and reads `anchor`;
Anchor (fixed) posts as `anchor` and reads `brain`. Choose Brain (cart) on
the cart phone and Anchor (fixed) on the other phone before tapping Start.
Type the laptop IP into both phones; the relay must run on that laptop, port 8766.
iPhone 16 Pro remains supported as primary compatibility target.
The `uwb` record has explicit nulls for anything not measured.
`edm_local_supported`, `edm_peer_supported`, and `edm_requested` are
capability and request only; `edm_active` is always null because no
SDK API reports EDM as running. Do not read EDM as active from them.
Regression check before the session (Mac, repo root):
`swiftc -o /private/tmp/uwb-checks apps/ios/PocketNav/Models.swift apps/ios/uwb/UWBModels.swift apps/ios/uwb/checks/main.swift && /private/tmp/uwb-checks`

## Step 1: capability check (5 min)

Open the app on both test phones (iPhone 16 Pro supported as primary target).
Explicitly set the UWB role: Brain (cart) on the cart phone and Anchor (fixed)
on the other phone before Start.
Tap Start run and read the `uwb_capability` event in the receiver
console (and the UWB row in Run stats). It reports local capability
only, for example "UWB capable: direction capable, camera assist
capable, EDM capable". ~~Read the checkSupport output. Expected: "UWB
ready: direction available, EDM supported" on both.~~ Struck Nov 13:
checkSupport was replaced by capabilityText, and capability is not
evidence that ranging or EDM is running. Ranging is observed only
when `uwb` records carry a non-null distance_m.

If a phone reports no EDM: that phone is still usable for ranging
within 9 m, but it is not the anchor phone. Note which phone it is.

If a phone reports no UWB at all: check Settings, Privacy and
Security, Nearby Interactions, and confirm the app has permission.
Check that the Nearby Interaction capability is in the Xcode target
and NSNearbyInteractionUsageDescription is in Info.plist. A missing
Info.plist key invalidates the session with an error, not a crash.

## Step 2: tape-measure distance (15 min)

Two phones flat on the floor, back cameras facing each other, clear
line of sight. Brain phone fixed at 0. Anchor phone (~~watcher~~,
role renamed) at 1, 2, 3, 5,
and 8 m on the tape. At each distance, record 30 seconds of
measurements (about 5 Hz, so about 150 samples).

For each distance, compute from the log: median distance, median
error, standard deviation, and the fraction of samples with no
distance (nil). Expect about 10 cm accuracy at short range
(Estimote, PROVED) and worse at 8 m. If the median error at 5 m is
over 0.3 m, the pitch says the measured number, not 0.3 m.

Do one distance twice with the phones rotated 90 degrees (back
camera still facing the peer, phone body turned). UWB antennas are
directional; a rotation-dependent bias is a frame note, not a
sensor failure.

## Step 3: direction at 8 headings (10 min)

Anchor phone fixed at 3 m. Brain phone on a turntable or a marked
circle, rotated to 0, 45, 90, 135, 180, 225, 270, and 315 degrees.
At each heading, record 10 seconds and note: is a direction
reported at all, and what is the angular error versus the
tape-measure heading.

Expected (PROVED, Apple docs): direction is nil when the peer is
behind the phone, so some headings will report no direction. That
is correct behavior, not a bug. Direction needs camera assistance
on iPhone 14 and later, so sweep the phone slowly left and right
for a few seconds at each heading before recording; a direction
that appears after the sweep and not before is the camera assist
converging.

If a direction is reported at every heading including 180 degrees
behind the phone, the direction frame assumption in
uwbDirectionToWorld is wrong. Fix the rotation, do not fudge the
measurement.

## Step 4: obstruction (5 min)

At 3 m, put in turn between the phones: a person standing in the
line of sight, a cardboard box, a sheet of aluminium foil. Record
10 seconds each. Expect: cardboard has little effect, a body
degrades direction before distance, foil kills both (UWB is 6.5 to
8 GHz and does not pass metal). The foil result is the UWB kill
for the judge-picks-the-kill demo.

## Step 5: camera covered (5 min)

Tape masking tape over the back camera of the brain phone (cover
the lenses, not the whole phone). At 3 m, record 10 seconds.
Expected: distance still available and accurate (time of flight
does not need the camera); direction nil or degraded (camera
assist has no image). This is the single most important test in
this document: it proves UWB distance survives the camera blackout
kill that kills VIO. If distance also dies with the camera covered,
the camera assist is coupled to ranging in a way Apple does not
document, and the kill-test script changes.

## Step 6: EDM range outdoors (5 min, if time)

On the quad, anchor phone fixed, brain phone walked to 15, 25,
and 40 m. Record whether distance is available at each range and
the median error at 15 m. Do not expect 40 m to work reliably;
Apple's sample quality estimator caps at 50 m, but that is a
quality ceiling, not a promised operating range. Any range beyond
9 m that works is a bonus, not a requirement.

## Failure modes and fixes

- Session invalidated immediately: the UWB row shows
  "invalidated: ...". The Info.plist key is present. If the error is
  an invalid AR configuration, set
  `UWBRangingManager.requestCameraAssistance = false`, rebuild, and
  rerun: distance does not need the camera. If it names a missing
  capability or entitlement, report it to the lead.
- Relay unreachable: check the laptop IP (the relay prints it),
  check both phones are on the same Wi-Fi, check port 8766 is not
  blocked. Event Wi-Fi client isolation breaks phone-to-phone
  traffic; phone-to-laptop usually still works. If it does not,
  the Mac can host a hotspot and the phones join it, or the
  robot's own Wi-Fi AP (ESP32-CAM, confirmed Nov 13, 10:06pm CT)
  can host the relay network if the ESP32-CAM is programmed and
  running.
- Peer token never appears: the other phone has not posted. Check
  its app state; both phones must be in the foreground.
- No direction ever, even after sweeping: the app shares PocketNav's
  running ARSession with NearbyInteraction for camera assistance
  (set in UWBRanging.swift). If direction still never appears, the
  demo uses distance only and the direction fix is cut.
- Distance jumps by metres between samples: multipath in a metal
  rich room. Move to a clearer space and re-run step 2.
- Ranging stops mid-session: ~~tokens rotate about every 15 minutes
  and the manager re-posts on rotation~~ (struck Nov 13: no re-post
  code exists and the interval is unverified). Tap Stop, then Start
  run on both phones.
- Repeated runs: the relay keeps each phone's last token, so a phone
  that starts first may configure against the other phone's old
  token. DESIGN: each phone keeps polling the relay once per second
  while its run is active and reconfigures when the peer's token
  changes, so restarting the phones in either order needs no relay
  restart. UNTESTED on device: if the UWB row stays at "waiting for
  distance" more than 10 s after both phones started, tap Stop, then
  Start run on both phones; if that fails, restart the relay and
  record it as a failure of this step.

## What the numbers go to

- Median distance error at 5 m goes on the pitch slide, with n.
- The camera-covered result goes in the kill-test script.
- The direction availability table (which headings give a
  direction) goes in PUSH.md as the direction verdict.
- If any pass criterion fails, the pitch uses the measured number
  and the kill-test script is adjusted. No number is rounded to
  the pass criterion.
