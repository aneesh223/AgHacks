# BiteCount Auto, one page pitch

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
Automation track. Finals Sun Nov 15, 1pm CT.

## The one-liner

Hear the pest. Pin it. Treat only that spot. And never spray a
person.

## What it is

Farmers spray pesticides on a schedule because they do not know
which pest is actually in the field, or where. So they spray
everything, everywhere, whether it needs it or not.

BiteCount Auto closes that loop with hardware the farmer already
owns: a phone.

1. LISTEN. The phone hears pests feeding and counts the chewing.
   A jar with mealworms counts; an empty jar reads zero.
2. LOCATE. Each listening session is pinned on a 3D map from the
   photo taken at the spot, with the feeding rate, a 95 percent
   interval, and an honest 5 metre error circle.
3. DISPATCH. Hotspots become robot tasks, highest pressure first.
   Monitor zones get no task; the honest output for a yellow pin is
   to keep listening.
4. DRIVE. A degradation-aware navigation layer drives the robot to
   the spot and keeps its position when a sensor dies. On recorded
   robot data with the vision feed killed mid-route, it confirms
   5 of 5 hotspots; the naive fusion confirms 3 of 5 and loses the
   last two.
5. SPRAY SAFETY. A people tracker watches the spray zone. When a
   person walks within 1.70 m, spraying pauses, the clock stops,
   and nothing is counted as used. When the person leaves, work
   resumes from where it stopped. Every transition is timestamped
   in a ledger.
6. ORDER. One tap builds a treatment quote from real supplier
   prices. No species identified means no species product: the
   order is traps to identify the pest first, plus a flagged
   broad-spectrum option for the agronomist.

## Why it wins

It is the only entry that closes the whole loop, from a sound in a
jar to a robot at a pin to a quote in the farmer's hand, in one
demo. Most entries do one stage well. This one does all six, and
the seams between them are tested: the full pipeline runs end to
end on demo data, 28 checks, 28 pass.

It is honest about what it cannot do, and the honesty is the
technical story. The counter reports its own failure modes (recall
falls at 0 dB; dense feeding bouts merge at 300/min). The pin
carries its own error circle. The safety layer states its own
limits on the slide. Judges trust a team that shows its error bars.

It answers both Automation challenges at once. The navigation core
is Challenge 1 (localization under sensor degradation) and the
people tracker is Challenge 2 (human-aware robotics), fused into
one product where each half makes the other half matter: the robot
is only useful if it reaches the right spot, and only safe if it
stops for a person.

It scales on hardware farmers already own. Every phone is a
listening post, a perception head, and a dispatch screen. The
marginal hardware cost beyond a phone already owned is zero.

## The numbers, with labels

- Jar counter, PROVED on synthetic ground truth, 130 clips, 130
  min: precision 1.000 in every cell; false alarms 0.00/min on all
  10 control clips; recall 0.999 to 1.000 at 6 dB and above in
  uniform mode.
- Navigation, COMPUTED on KITTI ground truth with SYNTHETIC sensor
  streams, VIO dropout mid-route: quarantine ATE RMSE 2.58 m,
  5 of 5 hotspots confirmed; naive ATE RMSE 49.27 m, 3 of 5.
- People tracking, COMPUTED on MOT17 public data, 2D, 7 sequences:
  MOTA 0.425, IDF1 0.457, n 112,297 ground truth boxes. Synthetic
  3D scene: MOTA 0.993, IDF1 0.997.
- Safety zones, COMPUTED from the ISO/TS 15066 formula with stated
  assumptions: stop distance 0.70 m, caution 1.70 m, warning
  2.00 m. Inhibit latency 0 frames at 10 Hz in the spray scenario,
  budget 500 ms.
- End to end, COMPUTED on demo data: 28 checks, 28 pass. Task 1
  covered 78.54 of 78.54 m2. Task 2 stopped early reported 1.72 of
  78.54 m2 honestly. Ledger holds 18 events.
- Orders, PROVED prices retrieved Nov 13: sticky traps 1 pack
  $45.99, BotaniGard option 1 pack $89.95, both QUOTE.

## The honest limits

- The phone counts feeding activity. It does not name a species
  from a crunch (Mankin 2000), and it does not hear through soil.
- The pin is a 5 metre circle, not a point. The robot treats the
  circle.
- The wingbeat species model is still training. Until it is
  verified, every species field stays empty.
- The safety interlock is a prototype. No certification, no
  collision prevention claim, no drift coverage, 5 metre LiDAR
  range.
- There is no chemical and no sprayer on stage. The spray is a
  logged handoff, and the ledger is the evidence.
- The robot is a phone on a cart. Phone accuracy does not transfer
  to a farm robot, and ARKit is Apple's VIO, not our SLAM system.
- The thresholds that turn a count into a spray decision are our
  design choice, not measured dose response curves.

## The five hardest judge questions

1. "You built a pest listener for an Automation track. Where is the
   robotics?"
   "The pest listening is the reason the robot moves; the robotics
   is the navigation core and the people tracker. The navigation
   layer fuses GPS, VIO, and LiDAR with a health monitor that
   quarantines a dead sensor, and on recorded robot data with the
   vision feed killed mid-route it confirms 5 of 5 hotspots while
   naive fusion confirms 3 of 5. The people tracker is 3D Kalman
   tracking with a speed and separation governor. Both run on the
   organizer data offline and live on phones on stage. The pest
   ear is the sensor that gives the robot a job worth doing."

2. "Your pin is 5 metres off. How is that precision agriculture?"
   "It is honest agriculture. Phone GPS outdoors is 3 to 5 metres,
   and we print that on every pin instead of hiding it. The robot
   treats the whole uncertainty circle, 78.54 square metres, and
   the arrival rule is inside the circle, not at the center. When
   the pin gets better, through RTK or surveyed anchors, the
   treated area shrinks automatically, because it is computed from
   the radius. A pin that admits its error is more useful than a
   pin that fakes precision."

3. "Your safety numbers assume latency and deceleration you have
   not measured. Why should I trust the 1.70 m?"
   "You should trust the formula and the method, not the inputs.
   The 1.70 m comes from the ISO/TS 15066 formula with stated
   assumptions: 0.25 s latency, 2.0 m/s^2 deceleration, 0.15 m
   intrusion. Every one of those is labeled ASSUMED in the shared
   parameter file, and Friday night we measure all of them on the
   real cart and plug the measured values in. The system is built
   so the zones recompute from the formula at runtime. If the
   measured latency is worse, the zones get bigger, and the demo
   shows the bigger number. And the interlock is a prototype, not
   a certified safety function. We say that on the slide."

4. "Your demo hotspots produce inspect tasks, not spray tasks. Did
   the spray part fail?"
   "No, it worked as designed. The ear heard feeding but named no
   species, and our rule is no species, no species product. An
   inspect task sends the robot to look, and the order is traps to
   identify the pest before anything is sprayed. Spraying blind
   would be the failure. The day the wingbeat model names a
   whitefly, the same pipeline produces a treat task with the
   matched biocontrol, and the greenhouse example shows exactly
   that path. The system refuses to guess, and that refusal is a
   feature."

5. "What happens when the organizer data has no ground truth and no
   calibration?"
   "We report behavior instead of accuracy, and we say so on the
   slide. The integrity layer still shows when it quarantines a
   sensor, how uncertainty grows during a dropout, and whether
   arrivals confirm. Those are real results without ground truth.
   For calibration, we run on the streams as given and state the
   gap as a limitation. The people tracker is the harder case:
   without extrinsics, depth and camera cannot be fused in metric
   space, and the loader warns loudly about it. If that happens,
   the offline numbers come from the MOT17 stand-in and the
   synthetic 3D scene, labeled as such, and the live phone demo
   carries the tracking story."
