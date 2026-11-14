# BiteCount Auto demo script, Automation Challenge 1, 4.5 minutes

Precision and Digital Agriculture Hackathon, finals Sun Nov 15, 1pm CT. Unified entry: LISTEN (phone hears pests) then LOCATE (hotspots pinned on a 3D map) then DISPATCH (this module: the robot navigates to each hotspot) then SPRAY ONLY THE SPOT then ORDER (treatment ordering). This script covers the DISPATCH module on stage, with the full pipeline visible in the first 30 seconds. Follows the organizer rubric in order: Ask, Data, Model, Insight, Decision, Deployment. Every live moment has a pre-recorded backup. Nothing on stage is faked: simulated data is labeled SIMULATED, synthetic data is labeled SYNTHETIC, and the phone is never presented as a robot. There is no chemical, no sprayer, and no spraying on stage: the spray moment is a logged handoff event, and the demo says so out loud.

## Cast and props

- Person A: drives the cart, performs the kills, narrates the live moments.
- Person B: runs the laptop, advances the dashboard, calls out numbers.
- Props: rolling cart or wheeled office chair, phone rigidly taped to it; tape-marked course on the floor (rows 0.75 m apart, like corn rows); three hotspot markers on the course, labeled by priority (1, 2, 3) with their evidence cards (what was heard at each spot); printed ArUco markers at checkpoints; a tape measure; a table draped with a cloth (the canopy); a blank white board (the texture-poor wall); a second phone, charged, as a hot spare; a charging cable.

## Friday night setup checklist (before hacking ends)

- [ ] Inspect organizer robot logs first. Lock the schema: what sensors, what rates, what ground truth exists, what calibration files exist. If there is no ground truth, ATE is measured against the marked course only, and the slide says so.
- [ ] Run the Python integrity layer on organizer logs. Record ATE with and without quarantine under each injected degradation. These numbers go on the slide.
- [ ] Check for web/map3d/hotspots.json. If the map module has not written it yet, use the sample hotspot file and label it SAMPLE on every slide and on the dashboard.
- [ ] Run the end-to-end navigation test: load hotspots, order the route, drive the stand-in trajectory, inject one degradation mid-route, confirm every hotspot arrival. Record per-hotspot arrival errors.
- [ ] Test the exact demo phone for drift: walk a 10 m loop, revisit the start marker, measure the return error. If the phone shows the reported iOS 26.4 drift regression, note it and use the hot spare.
- [ ] Verify the phone streams to the laptop over Wi-Fi. Verify the laptop receiver logs in the integrity layer format.
- [ ] Print ArUco markers, tape the course, place the three hotspot markers, measure every checkpoint and hotspot distance with the tape measure. Write the ground truth distances on the course map.
- [ ] Test the GPS kill: put the phone under the draped table and confirm the accuracy radius balloons. If the venue GPS is too strong through the roof, the fallback is the software GPS toggle, labeled SIMULATED, plus the honest line that the venue roof is not a canopy.
- [ ] Charge both phones fully. Cool the demo phone before the run.

## The script

### Ask, 0:00 to 0:30

The pipeline on one slide: LISTEN, LOCATE, DISPATCH, SPRAY ONLY THE SPOT, ORDER. Person A: "Farmers spray entire fields because they do not know where the pests are. We listen for them, we pin them on a map, and then the robot drives to each spot and treats only that spot. But a robot that cannot find the spot is a robot that sprays the wrong acre. Under a corn canopy, a seven thousand dollar GPS antenna is wrong by over 0.4 meters, and the robot is 0.31 meters wide. The error is wider than the robot. Our module is the part that gets the robot to the right spot, and keeps it localized when a sensor dies on the way." Name the contribution on slide one: "We did not build a SLAM system. Apple built the VIO. We built the fusion layer, the health monitor, the route ordering, and the evaluation harness."

### Data, 0:30 to 1:00

Three data sources on screen. Person B: "First, the hotspot list from the map module: three spots, each with what was heard there, an activity level, and a pin uncertainty radius." (Show the list with evidence strings.) "Second, the organizer robot logs, run through our fusion code offline. Here is the ATE table." (Show the table: ATE with and without quarantine, per degradation, n stated.) "Third, the live phone stream: pose, depth, GPS, IMU, all visible as live numbers." Name the Vicon validation: ARKit ATE 9 to 15 cm over 40 to 107 m, MobileEgo 2026. Name the counter-evidence in one line: "ARKit drifts in texture-poor scenes, and the depth API does not fix it. That is why the health monitor exists."

### Model, 1:00 to 2:00

The fusion diagram plus the route. Person A: "Three sources. GPS is a coarse global anchor, never row following. ARKit VIO is centimeter-level local and drifts. LiDAR mesh corrects drift at revisits. The health monitor scores every source every frame, inflates the covariance of a degraded source, and quarantines a dead one. Reintegration needs two seconds of good evidence, never one good sample. On top of that sits the route: priority one first, nearest next within a priority, greedy, and we say so. The robot confirms arrival when its pose enters the pin uncertainty radius and stays there for two seconds. Then it fires a spray handoff event to the dispatch layer." Then the cart starts the route live. Trajectory draws on the laptop map in real time, with the uncertainty ellipse visible and the three hotspots marked. Person B calls out the first arrival: "Hotspot one reached. Arrival confirmed. Spray event logged."

### Insight, 2:00 to 3:15, the kill tests mid-route

The whole demo. The kills happen between hotspots, so the audience watches the robot lose a sensor and still arrive. Person A performs each kill, Person B narrates the dashboard.

Kill 1, GPS denial, the canopy, on the leg to hotspot two. Slide the cart under the cloth-draped table. Expected: GPS accuracy radius balloons, the health monitor quarantines GPS within seconds, VIO carries the pose, trajectory holds, the dashboard shows GPS QUARANTINED and the global anchor lost. Person B: "GPS is dead. The robot does not care. VIO is carrying it, and the system knows its global anchor is gone." The cart still arrives at hotspot two and the arrival confirms. If the venue GPS stays strong under the table: use the software toggle, say "the venue roof is not a canopy, so this kill is simulated," and show the organizer-log run where the same kill is real data.

Kill 2, camera blackout, the dust storm, on the leg to hotspot three. Person A covers the lens with a hand for five seconds. Expected: ARKit tracking state drops, VIO covariance inflates, the uncertainty ellipse widens visibly, IMU plus LiDAR mesh carry the pose briefly. Person B: "The camera is blind. Watch the ellipse. The system is not pretending it knows where it is. That widening is the honest answer." If VIO survives the hand cover because ARKit holds tracking on IMU alone, say so: "ARKit held on IMU for three seconds. Here is where it would have failed, and here is the ellipse if it had." The cart still arrives at hotspot three.

Kill 3, LiDAR dropout, the texture-poor row, after the last arrival. Point the phone at the blank white board. Expected: depth confidence collapses to low across most pixels, the LiDAR health bar drops from computed data, fusion leans on VIO plus GPS. Person B: "Blank wall, no texture, no depth. The health bar is computed from the live confidence map, not staged." After each kill, the ATE table and the arrival log update against the marked course.

### Decision, 3:15 to 4:00

The integrity dashboard plus the spray handoff log. Person B: "The output is a machine action, not a chart." Show the live uncertainty ellipse, the go, slow, or stop recommendation driven by uncertainty, and the three spray handoff events, one per hotspot, each with its timestamp, pose, and uncertainty. "Each event says: the robot is here, the spot is here, the uncertainty is this big. And every event says safety clear is false, because navigation never decides a zone is safe to spray. Only the dispatch layer clears a zone, after the safety interlock confirms no person is in it. Arriving at a spot is not permission to spray it." Show the quarantine log: every quarantine and reintegration with a timestamp and a reason. Show the route summary: three hotspots, three arrivals, total distance, total time.

### Deployment, 4:00 to 4:30

The cost ladder and the full pipeline. Person A: "Tier one: the phone the farmer already owns, zero dollars, and it already heard the pests. Tier two: the phone rigidly mounted on any existing robot, zero dollars plus a clamp. Tier three: the phone as the calibration layer for a purpose-built sensor suite. And the pipeline compounds: every phone that walks a field adds listening posts and hotspot evidence, and every robot run adds a degradation map of where GPS dies and where vision fails. The second robot in a field starts smarter than the first." Close with the ask: "Test it on TerraSentia at the Illinois Autonomous Farm. One field, one season." Final line: "Listen for the pests. Drive to the spot. Spray only the spot."

## The ATE and navigation table (fill in Saturday, from real runs)

| Run | Configuration | ATE RMSE | ATE max | Hotspots reached | n (poses) |
|---|---|---|---|---|---|
| Organizer logs, nominal | All sources | | | | |
| Organizer logs, GPS denied | No quarantine | | | | |
| Organizer logs, GPS denied | With quarantine | | | | |
| Organizer logs, VIO dropout | No quarantine | | | | |
| Organizer logs, VIO dropout | With quarantine | | | | |
| Organizer logs, LiDAR dropout | No quarantine | | | | |
| Organizer logs, LiDAR dropout | With quarantine | | | | |
| Phone cart, nominal | All sources | | | 3 of 3 | |
| Phone cart, GPS kill mid-route | With quarantine | | | | |
| Phone cart, camera kill mid-route | With quarantine | | | | |
| Phone cart, LiDAR kill | With quarantine | | | | |

Rules: every cell carries n. No cell is filled from a run that did not happen. If a run fails, the cell says FAILED with the reason. The phone rows and the organizer rows are never mixed or averaged together. Hotspot arrival errors are reported per hotspot with the ground truth tape measurement.

## Pre-recorded backup plan (mandatory, record Saturday)

Record each of these as a separate clip, with the dashboard visible and the narrator audible. If a live moment fails on stage, Person B plays the clip and says "this is the recorded run from Saturday, same code, same course."

1. Full clean cart run: all three hotspots, arrivals confirmed, spray events logged.
2. GPS kill under the table mid-route, dashboard showing quarantine, arrival still confirmed.
3. Camera blackout mid-route, ellipse widening, arrival still confirmed.
4. LiDAR dropout at the blank wall, health bar dropping.
5. Organizer-log offline run with the ATE table, screen recording.

Backup playback rules: the clip is introduced as recorded, never passed off as live. The laptop has the clips on local disk, not streaming from the cloud. A phone hotspot is the fallback if venue Wi-Fi fails.

## Failure plan: what can go wrong and the response

- Phone overheats or throttles mid-demo: switch to the hot spare, which has the app installed and the course map loaded. Keep both phones cool before the run and run in short bursts.
- Wi-Fi drops: the phone logs everything to a local file. Person B loads the log file and replays the trajectory from the file, labeled as a replay.
- GPS kill fails because venue GPS is strong: use the software toggle, label it SIMULATED, show the organizer-log GPS kill instead.
- ARKit loses tracking entirely: restart the session, re-localize at the start marker, resume from the nearest hotspot. The script has a natural restart point at each hotspot.
- A hotspot is unreachable (uncertainty larger than the radius): the robot logs it UNREACHABLE with the reason and moves on. On stage, say so and show the log entry. Never silently skip a hotspot.
- The map module has no hotspots.json yet: use the sample file, label it SAMPLE on every slide and on the dashboard, and say the map module is still building.
- Organizer data has no ground truth: ATE is reported only against the marked course, and the slide says the organizer run reports behavior (quarantine timing, uncertainty growth, arrivals) rather than accuracy.
- Organizer data has no calibration files: the fusion runs on the streams as given, and the slide states the calibration gap as a limitation and a next step.
- A judge asks a question the team cannot answer: say "we do not know, here is how we would find out," and point to the validation plan. Never bluff.

## Slide outline (10 slides)

1. Title: BiteCount Auto. Listen for the pests. Drive to the spot. Spray only the spot. Pipeline diagram, five stages. Contribution stated: fusion, health monitor, route ordering, evaluation harness.
2. Ask: 0.4 m RTK error, 0.31 m robot, Higuti 2019, CropNav. The robot must reach the right spot, and GPS cannot be trusted to get it there.
3. Data: hotspot list with evidence, organizer logs, live phone stream, Vicon validation. What each source contributes.
4. Model: the fusion diagram plus the route ordering, one sentence per layer, health monitor rules, arrival confirmation rule.
5. Insight: the kill tests mid-route, three panels, what each kill looks like in the data.
6. ATE and navigation table: organizer rows and phone rows, separate, n stated, quarantine on vs off, hotspots reached.
7. Decision: the integrity dashboard, go/slow/stop, the three spray handoff events, the safety rule (navigation never clears a zone).
8. Deployment: the cost ladder, the fleet map, the full pipeline compounding, the TerraSentia ask.
9. Honesty slide: what the phone cannot do (5 m LiDAR, meter-class GPS, no direct sun, ARKit is Apple's VIO, indoor numbers do not prove field performance), what we do not claim, no real spraying on stage.
10. Validation plan: one field, one season, TerraSentia, paired phone and robot logs, the numbers we would report.

## Honesty lines to say on stage, verbatim

- "We did not build a SLAM system. Apple built the VIO. We built the fusion, the health monitor, the route ordering, and the harness."
- "Phone LiDAR sees five meters. That is a near-field sensor for a slow robot, never a navigation LiDAR for a fast tractor."
- "Phone GPS is a coarse anchor. It is a hundred times worse than the RTK antenna that already fails under canopy, and we never use it for row following."
- "There is no spraying on this stage. No chemical, no sprayer. The spray moment is a logged handoff event, and we say so."
- "Navigation never clears a zone to spray. Every spray event says safety clear is false until the dispatch layer confirms no person is in the zone."
- "These indoor numbers prove the architecture. They do not prove field performance. The field test is the next step, and we say so."
- "This kill is simulated" (whenever a software toggle is used instead of a physical kill).
- "These hotspots are samples" (whenever the sample hotspot file is in use because the map module has not delivered yet).
