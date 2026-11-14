# BiteCount Auto: the end-goal vision, finals Sun Nov 15, 1pm CT

Precision and Digital Agriculture Hackathon, UIUC. Automation track,
Challenge 1: robot localization under sensor degradation.

One line: three phones, one robot, one field. The ear hears the pest,
the map pins it, the robot drives to that spot through failing
sensors, and the receipt proves every step.

No em dashes in this file, by team rule. Labels: PROVED means
measured on cited public data, a cited paper, a supplier page, or
our own run on ground truth. COMPUTED means derived from PROVED
inputs by code in this repo. DESIGN means the team's stated operating
choice. ASSUMED means a stated assumption with a value and a reason.
SYNTHETIC means generated data, never a measurement. DEMO means demo
hotspot data, never a real measurement.

## The rubric, and what it means for this demo

Official judging criteria, photographed from the reveal slides,
100 points total:

| Criterion | Points | What it means for the demo |
|---|---|---|
| Agricultural Impact | 25 | Lead with farmer dollars and the scale of the problem, not with the gadget |
| Technical Implementation | 25 | Show the working system, the numbers, the tests, the failure modes |
| Innovation and Creativity | 20 | The three-phone fleet, the sun compass, the ear that gives the robot a job |
| Feasibility and Practicality | 15 | Hardware the farmer already owns, zero marginal hardware cost, works this season |
| Usability and Accessibility | 10 | One app, plain language, a decision card a farmer reads in 10 seconds |
| Presentation and Demo | 5 | Five points. Polish serves the story; it is not the story |

Half the points, 50 of 100, are Agricultural Impact plus Technical
Implementation. The demo itself is 5 points. This vision is
weighted accordingly: the ASK block opens with impact numbers, the
MODEL and INSIGHT blocks show the working system with its measured
numbers, and the sim and the clips are supporting evidence, not the
lead. If time gets short, polish is cut first and the impact story
plus the working system are never cut.

## Why this wins on the rubric

- Agricultural Impact, 25 points. Corn rootworm alone costs US
  farmers about 2 billion dollars a year in lost yield plus about
  1 billion dollars a year in control (PROVED, Tabashnik and
  Carriere, PNAS 2025, 122(38), 998 data values from 12 field
  studies). Pests cause 15 to 30 percent of potential yield losses
  in protected vegetable production (PROVED, Horticulturae 2026,
  12, 415). Scouting programs that spray only where the pest is cut
  insecticide applications by 25 to 40 percent with no loss in
  marketable yield, and cut total pest control spend by roughly 30
  to 40 percent (PROVED, UC Statewide IPM Program). This entry is
  the machine that does that scouting: it hears the pest, pins it,
  and treats only the spot. On the demo greenhouse the computed
  saving is $34.36 on a $36.71 blanket cost, 93.6 percent
  (COMPUTED, 500 m2 demo greenhouse, whitefly treat tasks).
- Technical Implementation, 25 points. The full pipeline runs end
  to end, 28 checks, 28 pass (COMPUTED, bridge run on demo data).
  Six modules, two servers, one hotspot file, all test suites green:
  app 28 of 28, dispatch 56 of 56, map3d 32 checks, pocketnav 57
  tests, pocketguard 27 groups. The navigation core confirms 5 of
  5 hotspots with the vision feed killed mid-route, against 3 of 5
  for naive fusion (COMPUTED on KITTI ground truth with SYNTHETIC
  sensor streams). The jar counter holds precision 1.000 with zero
  false alarms on controls (PROVED on synthetic ground truth, 130
  clips). Every module reports its own failure modes on the slide.
- Innovation and Creativity, 20 points. Nobody else in the room is
  listening to pests, navigating by the sun, or running a whole
  robot stack on three phones the team already owns. The ear gives
  the robot a job worth doing; the sun compass is a heading source
  the robot cannot jam; the safety interlock turns a sprayer into a
  machine that refuses to spray a person.
- Feasibility and Practicality, 15 points. The hardware is phones
  the farmer already owns. Marginal hardware cost beyond a phone
  already owned is zero. No robot purchase, no lab equipment, no
  subscription in the core loop. The survey is a walk with a phone;
  the mission is a cart with a phone. A farmer can run the listening
  half of this system tomorrow, with no robot at all, and get the
  pest map.
- Usability and Accessibility, 10 points. One app, three tabs:
  Listen, Map, Decide. The decision card is one verdict per zone in
  plain language, with the cost math shown and the product choice
  left to the farmer and the agronomist. The map pin carries its own
  error circle, so the farmer sees what the system knows and what
  it does not.
- Presentation and Demo, 5 points. The demo is live where it can be
  live (jars, map, drive, inhibit) and recorded where it must be
  recorded (outdoor sun test, outdoor drive), with every clip
  labeled as recorded. Five points buys honesty, not theater.

## What the judges see in 30 seconds

A phone next to a jar hears bugs chewing and counts them. An empty
jar reads zero. Those counts become red pins on a 3D map of a real
field. A robot, a phone on a cart, drives to the worst pin while we
kill its camera and block its GPS live, and it still arrives. A
second phone watches the spray zone and stops the work the second a
person walks in. A third phone navigates by the sun when the compass
is corrupted. On the laptop, a 3D simulation runs the same mission
across the real South Farms plots at UIUC. The demo ends with a
receipt: a ledger of every event, an order quote with real prices,
and an honesty slide that says what the system cannot do.

## The system at 1pm Sunday, the end state

- Phone 1, iPhone 17 Pro Max, THE BRAIN, on the cart. PocketNav:
  ARKit VIO plus LiDAR depth plus GPS plus the fusion layer and
  health monitor. Also the stage jar microphone before the mission.
- Phone 2, iPhone 16 Pro, THE WATCHER, on a tripod. PocketGuard:
  body tracking plus Vision pose plus LiDAR depth, 3D Kalman
  tracker, speed and separation governor, spray inhibit signal.
- Phone 3, iPhone 17, THE COMPASS, on the cart, second mount. Sun
  compass plus magnetometer plus IMU dead reckoning. Feeds an
  independent heading to the brain. Also the Friday survey phone.
- Laptop: app plus map server on port 8000, dispatch server on
  port 8001, the South Farms sim tab, and the backup clips on local
  disk.
- Cart with printed ArUco markers, a taped course, two grain jars
  (infested and control), a cloth canopy, a tape measure, a small
  magnet, and a gnomon card for the sun compass.
- Recorded outdoor clips from Saturday: the cart driving outside,
  the sun compass test, the GPS kill under open sky.

Full role detail is in THREE-PHONE-ARCHITECTURE.md. Full sim detail
is in WORLD-SIM-PLAN.md. This file is the show.

## Minute by minute, 5:00, organizer rubric as the spine

Timing is 5:00 with cut marks. If the slot is 4:30, cut in this
order: the sun compass clip (0:15), the sim block to 0:25, the
forecaster line (0:30). The cut order follows the rubric:
presentation and demo is 5 points, so polish gets cut first. Never
cut the impact opening, the working system, the inhibit moment, or
the honesty slide.

### 0:00 to 0:25, ASK, Aritro

"Corn rootworm alone costs US farmers about 2 billion dollars a
year in lost yield, plus about 1 billion dollars a year in control.
And farmers still spray on a schedule, because they do not know
which pest is actually in the field, or where. Scouting programs
that spray only where the pest is cut insecticide use by 25 to 40
percent with no loss in marketable yield. We built the machine
that does that scouting: it hears the pest, pins it on a 3D map,
sends a robot to that spot, and treats only that spot. And it never
sprays a person."

One line on screen: "Hear the pest. Pin it. Treat only that spot."

### 0:25 to 1:05, DATA, the jars live, Phone 1

Teammate puts Phone 1 next to the infested jar. The app counts live
impulses on screen. Then the control jar: the counter reads zero.

Aritro: "This jar has mealworms in grain. This jar is empty. The
phone hears the chewing and counts it. It does not guess the species
from a crunch. Feeding sounds count activity only. That is a
published result, Mankin 2000, and we do not pretend otherwise."

Numbers on screen: infested jar rate with its 95 percent interval,
control jar zero. The counter's own validation, PROVED on synthetic
ground truth, 130 clips, 130 min: precision 1.000 in every cell,
false alarms 0.00 per min on all 10 control clips. If the live count
is noisy, say so: "The room is louder than the box, so the count is
lower than in the lab. The control still reads zero, and that is the
comparison that matters."

Backup: pre-recorded clip of the same two jars, introduced as
recorded.

### 1:05 to 1:40, MODEL, the 3D map, laptop

The map orbits slowly (auto rotate on). Pins around the venue, from
Friday night's real survey. Aritro taps the worst pin. Detail panel
opens: feeding rate with interval, impulse count, session length,
photo, pairing gap, error radius 5.0 m.

Aritro: "Every pin is a listening session with a photo. The ring is
the honest part: the pin is only as accurate as phone GPS, about
5 metres, so the pin is a circle, not a point. The robot treats the
circle. The pairing gap is on the panel so you can audit it."

Backup: pre-recorded map orbit with the same tap, introduced as
recorded.

### 1:40 to 2:20, MODEL at scale, the South Farms sim, laptop

The screen switches to the sim tab: a 3D model of the real South
Farms plots, Crop Sciences Research and Education Center, 4202 S.
First Street, about 1,600 acres of research fields (PROVED, UIUC
Crop Sciences). The sim covers one 200 m by 200 m hero block
(DESIGN), not the whole farm, and the slide says so.

A mission plays at 10x speed. Two robots drive the same route to
the same hotspot. Mid-route the camera dies. The red ghost, naive
fusion, drifts off the row and never arrives. The green robot, our
integrity layer, quarantines the dead camera and arrives.

Aritro: "We cannot drive a robot across 1,600 acres on stage, so
here is the same navigation core running a mission on a 3D model
of the real South Farms plots, with the camera killed mid-route.
The red ghost is what happens when you trust a dead sensor. The
green robot is what happens when you quarantine it. These are the
same numbers as the offline run: quarantine confirms 5 of 5
hotspots, naive confirms 3 of 5 (COMPUTED on KITTI ground truth
with SYNTHETIC sensor streams). The sim is a visualizer for that
run, not a measurement. The live cart in a minute is the
measurement."

Cut rule: if the sim is not animating a real trajectory file by
Saturday 6pm, this block becomes one static slide of the South
Farms map with pins, 15 seconds, and the time goes back to the live
drive.

### 2:20 to 3:20, INSIGHT and DECISION, the queue and the drive

Dispatch UI, Queue tab. Tasks in pressure order, highest first.
Monitor zones get no task.

Aritro: "Three hotspots need a robot. Three do not. The monitor
zones get no task, because the honest output for a yellow pin is to
keep listening, not to send a robot. Every task here is an inspect
task, because the ear heard feeding but named no species, and we do
not spray blind."

Aritro dispatches task 1. The cart drives to the hotspot marker.
The laptop shows the robot position moving and the fused pose
uncertainty.

Kill test 1, live, camera blackout: Aritro covers the cart camera
with his hand for 3 seconds. The health monitor quarantines the
camera, the fusion keeps going on LiDAR plus GPS, the robot keeps
driving. The dashboard shows the quarantine event. "One sensor
died. The robot kept its position, because the layer that watches
the sensors quarantined the dead one instead of trusting it."

Kill test 2, live if it rehearses, GPS denial: the cloth canopy
over the cart. The accuracy radius balloons on screen, the robot
keeps going on VIO plus LiDAR. If the canopy test is flaky in
rehearsal, cut it and keep the camera blackout only. GPS is already
weak indoors, so this kill is less dramatic on stage than outside;
the outdoor clip covers it.

Kill test 3, recorded clip, 15 seconds, the sun compass: Saturday
outdoor footage. A magnet is held near Phone 3. The magnetometer
heading swings wildly. The sun compass heading, computed from the
shadow of a small pin on a white card plus the sun's position from
time and location, stays steady. The integrity layer quarantines
the magnetometer and trusts the sun.

Aritro, over the clip: "This was recorded outside yesterday, because
the sun compass needs the sun and this room has a roof. The motors
and the magnet corrupt the compass. The sun cannot be jammed by the
robot itself. That is why the third phone carries a compass that
does not depend on magnetism."

Arrival: the cart stops inside the 5 m ring around the marker. The
dispatch UI shows "arrived", pose uncertainty, activity started.
Aritro: "Arrived means inside the pin circle, not at the center,
because the pin is only that accurate. The spray event is logged
with safety clear false, because arriving is not permission to
spray."

Backup: the pocketnav replay video plus the bridge replay log,
introduced as recorded.

### 3:20 to 4:00, DECISION, the spray inhibit moment, the showstopper

The activity is running. The dispatch UI shows the clock ticking
and the area covered growing.

Teammate walks toward the cart. Phone 2 tracks them. At 1.70 m the
zone goes caution, the buzzer sounds, the dispatch banner goes red:
SPRAY INHIBITED, person in zone, track 1, distance on screen. The
activity clock stops. The area covered freezes.

Aritro: "A person walked into the spray zone. The robot stopped
work. It did not slow down and hope. It stopped. The clock stopped
too, so no product is counted as used while a person is near."

Teammate steps back past 2.00 m. The zone goes safe, the banner
clears, the activity resumes from where it stopped. The ledger
shows every transition with a timestamp: inhibit on, activity
paused, inhibit off, activity resumed.

Aritro: "This is a prototype interlock, not a certified safety
function. It does not cover spray drift, and it does not see people
beyond the 5 metre LiDAR range. We say that on the slide, because
a safety claim you cannot back up is worse than no safety claim."

Zone numbers, COMPUTED from the ISO/TS 15066 formula with stated
assumptions (latency 0.25 s ASSUMED, deceleration 2.0 m/s^2
ASSUMED, intrusion 0.15 m ASSUMED): stop 0.70 m, caution 1.70 m,
warning 2.00 m. Friday night measurements replace the assumptions
where the team measured them; quote the recomputed numbers if they
changed.

Backup: the pre-recorded inhibit clip, introduced as recorded. If
the live tracker fails entirely, the dispatch demo button fires the
same endpoint, and the script says so out loud.

### 4:00 to 4:25, ORDER and the receipt, teammate on the laptop

Orders tab. Cards with real supplier prices, each a QUOTE: sticky
traps 1 pack $45.99, BotaniGard option 1 pack $89.95 (PROVED prices
retrieved Nov 13). No species was identified, so there is no species
product.

Aritro: "No species was identified, so there is no species product
here. The order is traps to identify the pest, plus a
broad-spectrum option flagged for the agronomist. The prices are
real supplier prices, and the card is a quote, not a purchase. One
tap opens the supplier checkout. We never complete a purchase and
never claim one happened."

Then the receipt, one screen: the ledger, downloaded as CSV, every
event timestamped. "This is the receipt. Every listen, every drive,
every pause, every quote. A farmer can audit the whole morning from
this file. And the impact is on the receipt too: on the demo
greenhouse, treating only the hotspots costs $2.35 against $36.71
to blanket spray, because the robot skipped the clean zones. That
is what 25 to 40 percent fewer sprays looks like when you add it
up."

Do not show the savings tab with the outdoor demo data. It reports
100 percent saved because there are no treat tasks, and that number
is an artifact, not a result. If a judge asks about savings, say:
"With no species identified, the honest saving is the traps-first
path, not a percentage. On the greenhouse example with whitefly
treat tasks, targeted cost is $2.35 against a $36.71 blanket cost."

### 4:25 to 4:55, DEPLOYMENT and the honesty slide

One slide, seven lines, read aloud:

- The phone hears feeding and counts it. It does not name a species
  from a crunch, and it does not hear through soil.
- The pin is a 5 metre circle, not a point. The robot treats the
  circle.
- The wingbeat model is still training. Until it is verified, every
  species field stays empty.
- The sun compass works outdoors in direct sun only. Its stage
  moment is a recorded outdoor clip, and the slide says so.
- The safety interlock is a prototype. No certification, no
  collision prevention claim, no drift coverage, 5 metre range.
- There is no chemical and no sprayer on stage. The spray is a
  logged handoff, and the ledger is the evidence.
- The robot is a phone on a cart. Phone accuracy does not transfer
  to a farm robot, and ARKit is Apple's VIO, not our SLAM system.

Aritro: "Everything on this slide is a limit we chose to say out
loud, because a demo that hides its limits is a demo you cannot
trust."

### 4:55 to 5:00, CLOSE

"Hear the pest. Pin it. Treat only that spot. And never spray a
person. Thank you."

## Three-phone choreography, who does what when

Two people, three phones. Phone 2 and Phone 3 are autonomous once
started, so the third phone adds no operator load.

| Time | Aritro | Teammate | Phone 1 Brain | Phone 2 Watcher | Phone 3 Compass | Laptop |
|---|---|---|---|---|---|---|
| 0:00 | Narrates | Stands by | Idle | Idle | Idle | Title slide |
| 0:25 | Narrates | Holds jars | Mic live, jar count | Idle | Idle | App mirror |
| 1:05 | Drives map | Stands by | Idle | Idle | Idle | 3D map |
| 1:40 | Narrates sim | Stands by | Idle | Idle | Idle | Sim tab |
| 2:20 | Dispatches, drives cart | Watches course | Nav live, streaming | Tracking on | Heading live | Dispatch UI |
| 3:20 | Narrates | Walks into zone | Nav live | Inhibit fires | Heading live | Dispatch UI |
| 4:00 | Narrates | Drives laptop | Idle | Tracking on | Idle | Orders, ledger |
| 4:25 | Reads honesty slide | Stands by | Idle | Idle | Idle | Honesty slide |

## What changed vs DEMO-SCRIPT.md

- Three named phones with roles, replacing two phones plus a spare.
  Phone 3, the sun compass, is new.
- The sim block is new, 40 seconds, inside the Model section. It
  takes time from the map block and the drive block.
- The sun compass kill test is new, as a 15 second recorded outdoor
  clip inside the drive block, because finals are indoors.
- The receipt moment is new: the ledger CSV on screen as the
  closing proof, not just the order cards.
- The honesty slide gains the sun compass line.
- The Arduino rover, if it lands, replaces the pushed cart with a
  self-driving cart in the drive block. Nothing else in the script
  changes. If it does not land, the cart is pushed and nobody on
  stage mentions Arduino.

## Props, additions to the DEMO-SCRIPT.md list

- Phone 3, iPhone 17, charged, with the compass app installed.
- Second phone mount on the cart for Phone 3, angled down at the
  gnomon card.
- Gnomon card: white card 20 cm by 20 cm, one vertical pin 5 cm
  tall at the center, taped flat on the cart.
- One small neodymium magnet, for the Saturday outdoor sun compass
  test only. It does not go near Phone 1 or Phone 2 on stage.
- Sim tab open on the laptop before the slot starts, with the
  trajectory file loaded. No loading screens during the demo.
- Power bank and cables for three phones. Heavy sensing with
  continuous LiDAR plus camera plus Neural Engine realistically
  gives 2 to 4 hours of battery (ASSUMED from prior phone
  estimates, not measured on these phones).

## Failure plan, deltas from DEMO-SCRIPT.md

- Sun compass clip fails to play: drop the clip, keep one line.
  "The third phone carries a sun compass for when the magnetometer
  is corrupted. The outdoor test is in the repo." Do not improvise
  a live sun demo indoors; there is no sun.
- Sim tab fails to load: skip to the live drive. The sim is a
  scale story, not a load-bearing proof. One line: "The sim is down,
  so here is the live version of the same mission."
- Phone 3 fails to start: the drive block runs on Phone 1 alone.
  The sun compass becomes a slide line, not a clip. The mission
  does not depend on Phone 3.
- Arduino rover fails its Saturday noon check: cut it, push the
  cart. See the cut rule in THREE-PHONE-ARCHITECTURE.md.

## The line they remember

"We hear the pest, we pin it, the robot drives there through
failing sensors, and the receipt proves every step. Three phones
did that. No farm, no barn, no robot, no budget. Just the phones
in our pockets."
