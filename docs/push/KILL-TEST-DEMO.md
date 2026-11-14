# Judge-picks-the-kill demo

Replaces the fixed kill sequence in VISION.md (2:20 to 3:20) with
a 90-second block where a judge chooses which sensor dies live.
Zero new hardware. The health monitor already quarantines dead
sources (1.0 s quarantine, 2.0 s reintegration); this demo just
lets the judge pick the victim.

## Why this format

Every team can script a sensor failure. A scripted failure proves
the team rehearsed. A judge-chosen failure proves the system
handles failures the team did not pick. The prompt asks what
happens "when one sensing source becomes degraded or unavailable";
letting the judge choose the source is the most direct possible
answer to that prompt. It also turns the demo from a presentation
into a test, and judges remember tests.

## The kill menu (print six cards)

Print each card large enough to read from the judges' table. Hand
the six cards to a judge at 2:20.

1. CAMERA BLACKOUT. Tape over the back camera. Kills VIO. What
   holds: UWB distance, LiDAR, GPS. This is the strongest card:
   the camera blackout kills the vision pipeline and the UWB
   distance survives it (UWB-TEST.md step 5 proves this on
   Saturday, or the card is pulled).
2. GPS DENIAL. Foil pouch over the phone. Blocks the GPS signal
   for real. What holds: VIO, LiDAR, UWB. Backup if the foil does
   not block GPS in the venue: the laptop kill switch marks GPS
   unhealthy in the fusion layer. The backup is labeled SIMULATED
   on screen and in the script; the presenter never calls a
   simulated kill a real one.
3. LIDAR DROPOUT. Tape over the LiDAR sensor next to the camera.
   What holds: VIO, GPS, UWB. If taping the sensor does not
   actually stop the depth stream, use the kill switch instead
   and label it SIMULATED.
4. MAGNET CORRUPTION. Hold a strong magnet near the phone.
   Corrupts the magnetometer heading. What holds: everything
   except the compass. This card is the most fun to watch and
   the least dangerous to the demo, because the compass is a
   weak input to the filter.
5. UWB BLOCK. Foil wrap on the watcher phone, or walk the anchor
   out of range. Kills the UWB fix. What holds: VIO, LiDAR, GPS.
   This card only exists if the UWB test passed Saturday. If
   UWB is not in the demo, this card is not printed.
6. THE GAUNTLET. Camera blackout plus GPS denial plus LiDAR
   dropout, all at once. What holds: UWB distance and direction,
   acoustic ranging. This card only exists if the UWB test passed
   Saturday. It is the headline moment of the demo.

## Rules

- The watcher phone (Phone 2, PocketGuard) and the spray inhibit
  path are NEVER kill targets. Safety is not a demo prop. If a
  judge asks to kill the watcher, the presenter says: "That one
  is the safety interlock. We do not kill safety on stage."
- One card per demo. The judge picks one; the team applies it;
  the robot drives to the next hotspot. If time allows, the
  presenter can offer a second card.
- The kill is applied in under 15 seconds. The tape, foil, and
  magnet are on the table, pre-cut, before the demo starts.
- The screen shows the health monitor live: the dead source goes
  red, the quarantine flag appears, the pose error stays bounded.
  The audience must SEE the failure being handled, not just hear
  about it.

## Timing (90 seconds)

- 0:00 to 0:10. Presenter hands the cards to a judge. "Pick one.
  Any one. Kill it."
- 0:10 to 0:25. Team applies the kill. Presenter narrates what is
  being killed and what should hold.
- 0:25 to 1:10. The robot drives to the next hotspot. The screen
  shows the health monitor quarantining the dead source and the
  pose staying on track. Presenter stays quiet; let the screen
  do the work.
- 1:10 to 1:30. Reveal. "That sensor is dead. The robot is still
  on its route. That is the whole point."

## Verbatim script lines

Opening: "Every team here will show you a sensor failing. We are
going to let you pick which one. These are the six ways our robot
can go blind. Pick a card."

After the kill is applied: "[Sensor] is dead. The health monitor
just quarantined it. Watch the pose: it should stay on the route
because [the surviving sources] are still voting."

After arrival: "The robot arrived at the hotspot with [sensor]
dead. The spray decision is still safe because the interlock never
touches the localization stack."

If the gauntlet is picked: "You picked the hard one. Camera, GPS,
and LiDAR are all dead. What is left is a radio and a sound. The
radio is UWB ranging to the anchor phone. The sound is the chirp.
Watch."

## Failure plan

- If a kill does not actually kill the sensor (foil does not block
  GPS, tape does not stop the depth stream): the presenter says
  so out loud. "That foil did not block the GPS. We are using the
  software kill switch instead, and it is labeled simulated on
  screen." Honesty about a failed kill is worth more than a
  faked one.
- If the robot loses localization during the kill: the presenter
  says so. "It lost the route. That is a real failure and it is
  on the honesty slide." Then the fallback is the recorded
  outdoor clip or the sim replay. A demo that admits a failure
  and shows the recovery is stronger than a demo that hides one.
- If UWB failed Saturday: cards 5 and 6 are not printed. The
  gauntlet is cut. The remaining four cards still make the
  format work.
- If the judge picks a card and the team cannot apply it in 15
  seconds: the presenter applies the software kill switch and
  labels it SIMULATED. The demo continues.

## Rehearsal

Rehearse the kill block three times Saturday evening, once per
card family (camera, GPS, gauntlet). Time the application step.
Confirm the health monitor display updates within 2 seconds of
the kill. Confirm the tape does not leave residue on the lens
(use masking tape, not duct tape). Confirm the magnet is strong
enough to move the compass reading (test with the compass app
before the demo).
