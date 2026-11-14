# Mega sonar test protocol, Saturday

BiteCount Auto, Automation Challenge 1. Every test below produces
a log file and a number. A test with no log did not happen. No em
dashes in this file, by team rule.

Labels: PROVED means measured on cited public data, a cited paper,
a supplier page, a product label, or our own run on ground truth.
DESIGN means the team's stated operating choice, including every
pass threshold below. The thresholds are our choices, not
datasheet claims, and the report must say so.

## Setup

You need: the Mega with `mega_sonar/mega_sonar.ino` uploaded, the HC-SR04
wired per README.md, a USB cable to the MacBook, `bridge.py`
running, a tape measure, a flat indoor wall, a sheet of cardboard,
a towel, and the demo cart.

Before any test: open the bridge status page at
`http://<macbook-ip>:8002/` and confirm readings arrive at about
10 Hz with a valid fraction above 0.95 against a plain wall at
1 m. If the rate is wrong, the sketch is not running right; if
the valid fraction is low against a plain wall, the wiring is
wrong. Fix those before testing anything else.

Log discipline: start the bridge fresh for each test so each
`sonar.jsonl` holds one test, and rename the file right after
(`sonar-test1-static.jsonl`, and so on). Note the test name, the
time, and the tape reading in the run notes.

## Test 1: static tape check (the calibration)

Goal: measure the sonar error against a tape measure at four
distances. This test produces the measurement sigma the fusion
step 3 needs, so do it carefully.

Procedure:

1. Point the sensor at a flat wall, perpendicular, cart still.
2. Measure the distance from the sensor face to the wall with
   the tape measure. Record it as ground truth.
3. Log 20 seconds of readings at each distance: 0.5 m, 1 m,
   2 m, 3 m.
4. For each distance, compute from the log: mean error (sonar
   mean minus tape), standard deviation of the readings, and
   valid fraction.

Pass (DESIGN thresholds): mean error under 2 cm at every
distance, standard deviation under 1 cm at every distance,
valid fraction above 0.95 at every distance.

Record table (fill in from the logs):

| tape (cm) | sonar mean (cm) | mean error (cm) | std (cm) | valid fraction | pass |
|---|---|---|---|---|---|
| 50 | | | | | |
| 100 | | | | | |
| 200 | | | | | |
| 300 | | | | | |

If the mean error grows with distance, suspect temperature: the
speed of sound rises about 0.6 m/s per degree C (PROVED,
physics), so a warm room reads slightly long. Note the room
temperature in the run notes. A constant offset at all distances
means the sensor face is not where you think it is; re-measure
from the sensor face, not the cart edge.

## Test 2: moving cart

Goal: prove the range tracks smoothly while the cart moves, with
no long dropouts.

Procedure:

1. Start 3 m from the wall. Push the cart toward the wall at a
   steady walking pace, about 0.5 m/s (DESIGN pace; count
   seconds, do not rush).
2. Stop at 0.5 m from the wall.
3. Repeat twice more. Log all three runs.

Pass (DESIGN): the range decreases smoothly with no gap in valid
readings longer than 0.5 s, and the final reading at the stop
agrees with the tape within 3 cm. Plot range against time from
the log; a smooth ramp is a pass, a staircase or a dropout is a
fail to investigate.

## Test 3: angle limits

Goal: find the angle where the sensor stops seeing the wall.

Procedure:

1. At 1 m from the wall, rotate the sensor to 0, 15, and 30
   degrees off perpendicular. Hold still, log 10 seconds each.
2. Record the valid fraction at each angle.

Expectation (PROVED, datasheet measuring angle 15 degrees):
valid at 0 and near 15 degrees, degraded or invalid at 30
degrees. Pass (DESIGN): valid fraction above 0.9 at 0 degrees
and above 0.5 at 15 degrees. The 30 degree result is
information, not a pass or fail; record it honestly.

## Test 4: surface types

Goal: learn which surfaces the ping can and cannot see.

Procedure: at 1 m, hold still, log 10 seconds each against a
flat wall, a cardboard sheet, a folded towel, and a leafy plant
or bush if one is handy.

Expectation: wall and cardboard read clean. Towel and foliage
absorb the 40 kHz ping and read long, noisy, or invalid. That is
correct sensor behavior, not a bug. Pass (DESIGN): wall and
cardboard valid fraction above 0.9. Record the towel and foliage
numbers as the honest limit for the pitch: the sonar sees walls
and hard obstacles, not soft crops.

## Test 5: max range

Goal: confirm the sensor reports invalid, not a wrong number,
when nothing is in range.

Procedure: point the sensor at open space (down a hallway longer
than 4 m, or outdoors). Log 10 seconds.

Pass (DESIGN): readings are invalid (distance null) for at least
95 percent of the log, and no reading claims a distance above
400 cm. A sensor that invents a far wall is worse than a sensor
that admits it sees nothing.

## Failure modes, causes, and fixes

| Symptom | Likely cause | Fix |
|---|---|---|
| No lines in the Serial Monitor | Sketch not uploaded, or wrong baud (must be 115200), or wrong board selected in the IDE | Re-upload, check baud, check board is Mega 2560 |
| All readings invalid against a wall | TRIG and ECHO swapped, or a loose wire | Check pins 9 and 10, reseat wires |
| Readings stuck at one value | Echo pin shorted, or the sensor is facing the cart itself | Check wiring, confirm a clear line of sight |
| Jitter of several cm at rest | Echoes off nearby objects, or a second ultrasonic source nearby | Move away from clutter, keep 60 ms or more between pings (the sketch already does 100 ms) |
| Reads long in a warm room | Speed of sound rises with temperature | Note the temperature; a 5 C rise adds about 1 percent to the reading |
| Valid fraction drops on foliage or cloth | Soft surfaces absorb the ping | Expected behavior; record it, do not tune it away |
| Bridge finds no serial port | macOS needs the CH340 USB driver for most Elegoo boards, or the cable is charge-only | Install the CH340 driver from the manufacturer, try a data cable |
| Bridge HTTP works but readings are stale | The Mega stopped sending; check the heartbeat age in /api/sonar | Reset the Mega, check the USB cable |

## What to bring to the pitch

After the tests, the pitch can quote the measured numbers from
Test 1 (mean error and sigma at each distance, with n stated)
and the valid fractions from Tests 2 to 5. Do not quote the
datasheet 0.3 cm resolution as our accuracy; our accuracy is
whatever Test 1 measured. The fusion sigma comes from Test 1,
not from the datasheet.
