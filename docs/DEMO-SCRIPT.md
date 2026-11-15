# BiteCount Auto demo script, 5 minutes, finals Sun Nov 15, 1pm

**SUPERSEDED by `docs/DEMO-PLAN.md`. This script contains cut features
(PocketGuard, the spray inhibit, the one-tap order, the laptop dashboard) and
numbers that are not in `TRUTH.md`. Do not use it; it is kept for history.**

Precision and Digital Agriculture Hackathon, UIUC. Automation track.
Team: Aritro plus teammate. Hardware on stage: two iPhones (iPhone 17
Pro Max as Phone 1, teammate phone as Phone 2), one tripod, one
rolling cart as the robot stand-in, a laptop for the dashboard, two
grain jars (one infested with live mealworms, one empty control), a
printed ArUco marker set, a cloth, a tape measure, a buzzer sound on
the laptop, a phone hotspot as the Wi-Fi fallback.

Roles: Aritro narrates and runs Phone 1 and the cart. Teammate runs
the jars, walks into the spray zone, and drives the laptop dashboard.
If one person must do it alone, cut the second phone and the
teammate walk-in; the inhibit moment becomes the demo button, and
the script says so.

Timing is 5:00 with the cut marks. If the slot is 4:30, cut the block
marked CUT FIRST (the forecaster line in Model, 30 seconds).

No em dashes in this file, by team rule.

## Setup, 30 minutes before

1. Laptop: start the app server (`server/app/server.py --https
   --port 8000`) and the dispatch server (`server/dispatch/
   dispatch_server.py --port 8001`). Open the map on the laptop and
   the dispatch UI in a second tab. Confirm both load.
2. Phone 1: trust the self-signed cert (Safari warning, then
   Settings, General, About, Certificate Trust Settings). Open the
   app, confirm the mic works and the spectrogram moves. Confirm
   the map loads and pins render.
3. Phone 2 (tripod): open PocketGuard, confirm body tracking sees a
   person at 3 m and the bird's-eye map draws the rings.
4. Cart: tape the ArUco markers on the course, place the hotspot
   marker at the HS-001 spot, measure the course with the tape
   measure. Confirm the cart phone streams poses to the laptop
   receiver.
5. Jars: infested jar and control jar side by side on the table,
   lids off, phones on airplane mode, Wide Spectrum audio (never
   Voice Isolation).
6. Backup clips on the laptop local disk, not streaming: jar count,
   map orbit, cart drive, inhibit moment, order screen. Test each
   one plays. Phone hotspot on, as the Wi-Fi fallback.
7. Charge both phones. Hot spare phone on the table, charged.
8. Run the checklist in `FRIDAY-NIGHT-CHECKLIST.md` Sunday section:
   fresh ingest, fresh hotspots.json, origins match, one waypoint
   copied and accepted, one full timed rehearsal.

## The script

### 0:00 to 0:25, ASK, Aritro

"Farmers spray pesticides on a schedule because they do not know
which pest is actually in the field, or where. So they spray
everything, everywhere, whether it needs it or not. We built a
system that hears the pest, pins it on a 3D map, sends a robot to
that spot, and treats only that spot. And it never sprays a person."

One line on screen: "Hear the pest. Pin it. Treat only that spot."

### 0:25 to 1:10, DATA, the jars live, teammate holds the jars

Teammate puts Phone 1 next to the infested jar. The app counts live
impulses on screen. Then the control jar: the counter reads zero.

Aritro: "This jar has mealworms in grain. This jar is empty. The
phone hears the chewing and counts it. It does not guess the species
from a crunch. Feeding sounds count activity only. That is a
published result, Mankin 2000, and we do not pretend otherwise."

Numbers on screen: infested jar rate with its 95 percent interval,
control jar zero. If the live count is noisy, say so: "The room is
louder than the box, so the count is lower than in the lab. The
control still reads zero, and that is the comparison that matters."

Kill test 1, optional if time allows: teammate taps the table next
to the jars. The counter should not jump, because the band is 1.5
to 6 kHz and the threshold is a rolling median plus 8 times MAD.
If it jumps, say so: "That tap leaked in. The box is the quiet
version; the room is the honest version."

Backup: pre-recorded clip of the same two jars, introduced as
recorded: "This is the same test recorded this morning, because the
room noise tonight is fighting us."

### 1:10 to 1:50, MODEL, the 3D map, Aritro on the laptop

The map orbits slowly (auto rotate on). Six pins around the venue.
Aritro taps HS-001, the red severe pin. Detail panel opens: 34.2
impulses per minute, 95 percent interval 27.0 to 41.4, 86 impulses,
151 second session, photo, pairing gap 37 seconds, error radius
5.0 m.

Aritro: "Every pin is a listening session with a photo. The ring is
the honest part: the pin is only as accurate as phone GPS, about
5 metres, so the pin is a circle, not a point. The robot treats the
circle. The pairing gap is on the panel so you can audit it: the
photo was taken 37 seconds after the audio."

CUT FIRST, 30 seconds, forecaster line: "The decision layer prices
the loss. A severe hotspot on tomato at the published loss band is
worth treating now; a monitor hotspot is worth watching. The
thresholds are our design choice, not a dose response curve, and
the card says so."

Backup: pre-recorded map orbit with the same tap, introduced as
recorded.

### 1:50 to 2:50, INSIGHT and DECISION, the queue and the drive

Dispatch UI, Queue tab. Three tasks, pressure order: HS-001 TREAT
NOW first, then HS-002 and HS-005 TREAT SOON. Three more hotspots
with no task: two monitor, one clear.

Aritro: "Three hotspots need a robot. Three do not. The monitor
zones get no task, because the honest output for a yellow pin is to
keep listening, not to send a robot. Every task here is an inspect
task, because the ear heard feeding but named no species, and we do
not spray blind."

Aritro dispatches task 1. The cart drives to the hotspot marker.
The laptop shows the robot position moving and the fused pose
uncertainty.

Kill test 2, mid-drive: Aritro covers the cart camera with his hand
for 3 seconds. The health monitor quarantines the camera, the
fusion keeps going on LiDAR plus GPS, the robot keeps driving. The
dashboard shows the quarantine event. "One sensor died. The robot
kept its position, because the layer that watches the sensors
quarantined the dead one instead of trusting it."

Kill test 3, if the course allows: the cloth canopy over the cart
for GPS denial. The accuracy radius balloons on screen, the robot
keeps going on VIO plus LiDAR. If the canopy test is flaky in
rehearsal, cut it and keep the camera blackout only.

Arrival: the cart stops inside the 5 m ring around the marker. The
dispatch UI shows "arrived", pose uncertainty 0.12 m, activity
started. Aritro: "Arrived means inside the pin circle, not at the
center, because the pin is only that accurate. The spray event is
logged with safety clear false, because arriving is not permission
to spray."

Backup: the pocketnav replay video (KITTI stand-in, quarantine
5 of 5 confirmed, naive 3 of 5) plus the bridge replay log,
introduced as recorded: "This is the same navigation core on
recorded robot data. The live cart is the same code on a phone."

### 2:50 to 3:50, DECISION, the spray inhibit moment, the showstopper

The activity is running. The dispatch UI shows the clock ticking
and the area covered growing.

Teammate walks toward the cart. Phone 2 tracks them. At 1.7 m the
zone goes caution, the buzzer sounds, the dispatch banner goes red:
SPRAY INHIBITED, person in zone, track 1, 1.4 m. The activity clock
stops. The area covered freezes.

Aritro: "A person walked into the spray zone. The robot stopped
work. It did not slow down and hope. It stopped. The clock stopped
too, so no product is counted as used while a person is near."

Teammate steps back past 2.0 m. The zone goes safe, the banner
clears, the activity resumes from where it stopped. The ledger
shows every transition with a timestamp: inhibit on, activity
paused, inhibit off, activity resumed.

Aritro: "This is a prototype interlock, not a certified safety
function. It does not cover spray drift, and it does not see people
beyond the 5 metre LiDAR range. We say that on the slide, because
a safety claim you cannot back up is worse than no safety claim."

Kill test 4, if time allows: teammate steps behind a panel for 2
seconds (occlusion). The track coasts, the uncertainty grows, the
zones widen, the speed limit drops, and the inhibit holds. "The
person disappeared behind the panel. The robot did not assume they
left. It held the inhibit until the track came back."

Backup: the pre-recorded inhibit clip, introduced as recorded. If
the live tracker fails entirely, the dispatch demo button fires the
same endpoint, and the script says so: "The tracker is down, so I
am firing the same inhibit signal by hand. The pause and resume
you are seeing are the real dispatch behavior."

### 3:50 to 4:20, ORDER, one tap, teammate on the laptop

Orders tab. Two cards: sticky traps, 1 pack, $45.99, QUOTE;
BotaniGard option, 1 pack, $89.95, QUOTE, flagged as an option only,
not a recommendation.

Aritro: "No species was identified, so there is no species product
here. The order is traps to identify the pest, plus a
broad-spectrum option flagged for the agronomist. The prices are
real supplier prices from yesterday, and the card is a quote, not
a purchase. One tap opens the supplier checkout. We never complete
a purchase and never claim one happened."

Do not show the savings tab with this dataset. It reports 100
percent saved because there are no treat tasks, and that number is
an artifact, not a result. If a judge asks about savings, say:
"With no species identified, the honest saving is the traps-first
path, not a percentage. On the greenhouse example with whitefly
treat tasks, targeted cost is $2.35 against a $36.71 blanket cost."

### 4:20 to 4:50, DEPLOYMENT and the honesty slide

One slide, six lines, read aloud:

- The phone hears feeding and counts it. It does not name a species
  from a crunch, and it does not hear through soil.
- The pin is a 5 metre circle, not a point. The robot treats the
  circle.
- The wingbeat model is still training. Until it is verified, every
  species field stays empty.
- The safety interlock is a prototype. No certification, no
  collision prevention claim, no drift coverage, 5 metre range.
- There is no chemical and no sprayer on stage. The spray is a
  logged handoff, and the ledger is the evidence.
- The robot is a phone on a cart. Phone accuracy does not transfer
  to a farm robot, and ARKit is Apple's VIO, not our SLAM.

Aritro: "Everything on this slide is a limit we chose to say out
loud, because a demo that hides its limits is a demo you cannot
trust."

### 4:50 to 5:00, CLOSE

"Hear the pest. Pin it. Treat only that spot. And never spray a
person. Thank you."

## Backup clips, record Saturday

One clip per live element, on the laptop local disk, each under 60
seconds, each introduced as recorded if played:

1. Jar count: infested jar counting, control jar zero, same phones.
2. Map orbit: auto rotate, tap HS-001, detail panel open.
3. Cart drive: full drive with the camera blackout kill test.
4. Inhibit moment: person walks in, banner fires, clock stops,
   person leaves, clock resumes.
5. Order screen: both cards, supplier link opening.
6. Full run: the bridge end to end run, 28 checks, for the Q and A
   if a judge wants the pipeline proof.

Rule: a clip is introduced as recorded, never passed off as live.
If a live element fails twice in rehearsal, it becomes a clip in
the script and the live version is dropped. A clean clip beats a
flaky live demo.

## Failure plan

- App mic fails on the phone: use the pre-recorded jar audio file
  played through the app upload path, same pipeline, labeled as a
  file playback.
- Map does not load: fall back to the dispatch queue screenshot
  plus the printed hotspot list. The pins are a visual; the queue
  is the decision.
- Cart drive fails: play the replay clip, then dispatch the task
  and show the arrival from the bridge replay log. The navigation
  numbers are the KITTI table, not the cart.
- Tracker fails: use the dispatch demo button for the inhibit
  moment, say so out loud, and show the Python spray scenario
  results (inhibit latency 0 frames at 10 Hz, budget 500 ms).
- Wi-Fi fails: phone hotspot, both servers on the laptop, phones
  on the hotspot network. The map satellite tiles fall back to the
  flat green ground; the pins are unaffected.
- Laptop dies: Phone 1 runs the app standalone (demo mode works
  without the server for the jar count), and the pitch becomes the
  one-pager plus the printed honesty slide. Keep a printed copy of
  PITCH.md and the honesty slide in the bag.

## Slide outline

1. Title: BiteCount Auto. One line. Team names.
2. Ask: calendar spraying wastes product; the pest is the signal.
3. Data: the two jars, the survey photos, the map.
4. Model: jar counter validation table (precision 1.000, false
   alarms 0.00/min on controls, the two measured limits).
5. Insight: the queue, the route, the KITTI ATE table (quarantine
   2.58 m vs naive 49.27 m on VIO dropout).
6. Decision: the inhibit moment, the SSM numbers (stop 0.70 m,
   caution 1.70 m, warning 2.00 m), the ledger.
7. Deployment: the order cards, the honest limits slide.
8. Close: the one-liner.
