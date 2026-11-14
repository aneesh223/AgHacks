# Mega test protocol: sonar, then rover drive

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

## Rover drive bench test (UNTESTED until the table is filled in)

Nothing below has been run. The native checks prove the sketch logic
on the build machine and nothing about a board, a driver or a motor.
Every limit quoted here is DESIGN; the latency figures are COMPUTED
from the code. Read "Safety notes" in README.md first.

Before the battery goes on:

1. Native checks, from the repo root. Expect four GREEN lines and
   `ALL GREEN: 4 native builds`:
   `bash firmware/arduino/tests/run_native_checks.sh`
2. Motor battery disconnected. Wheels off the ground, base on
   blocks. Wire the driver per the table in README.md. Join the
   grounds. Remove the ENA and ENB jumpers.
3. Upload, from the repo root:
   `arduino-cli board list`
   `arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar`
   `arduino-cli upload -p PORT --fqbn arduino:avr:mega firmware/arduino/mega_sonar`
4. Serial Monitor at 115200 baud, line ending set to Newline. After a
   reset the first two lines must be
   `{"type":"decision","t_ms":N,"state":"HOLD","cause":"boot"}` and
   `{"type":"drive","t_ms":N,"state":"HALT","cause":"boot"}`.
   Close the Serial Monitor before any laptop tool opens the port.
5. Decision group against the board, no motion commanded:
   `.venv/bin/python python/controller/contract_check.py --port PORT`

With the battery on, wheels still off the ground, one person at the
battery switch:

6. Type `FWD` and press Enter once. Both sides must turn forward and
   stop by themselves after about half a second (deadman, 500 ms
   DESIGN), with a `HALT` reply, cause `deadman`. If a side turns
   backward, set `LEFT_INVERT` or `RIGHT_INVERT` to true in the config
   block and upload again.
7. `BACK`: both sides reverse, then the deadman stop.
8. `LEFT`: left side reverse, right side forward (spin in place),
   then the deadman stop. `RIGHT`: the mirror.
9. Keep the wheels turning by sending `FWD` again and again, then
   send `HALT`: the wheels must stop at once. Start them again and
   send `fwd` (lowercase): the wheels must stop and two `bad_line`
   replies must appear.
10. Drive group against the board (it commands motion; wheels off the
    ground, person at the switch):
    `.venv/bin/python python/controller/contract_check.py --group drive --port PORT`
11. Only then put the base on the floor, in a clear space, with the
    person at the switch walking beside it.

Record table (fill in from what a person saw; leave blank if not run):

| step | what was seen | who | when | pass |
|---|---|---|---|---|
| 4 boot replies | | | | |
| 5 decision group | | | | |
| 6 FWD and deadman stop | | | | |
| 7 BACK | | | | |
| 8 LEFT and RIGHT | | | | |
| 9 HALT and bad line stop | | | | |
| 10 drive group | | | | |
| 11 on the floor | | | | |

Known limit for step 10 (COMPUTED, UNTESTED): the drive group expects
the deadman reply between 475 and 525 ms after it sends `FWD`. A
sonar ping with no echo (open space, or no sensor wired) blocks the
loop for up to 30 ms, which can push that reply past 525 ms and fail
`drive:deadman_halts` by a few tens of milliseconds. If that is the
only failure, point the sonar at a wall under 1 m away (a short
echo, a short block) and run the group again before suspecting the
sketch.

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
| A token gets two `bad_line` replies | Serial Monitor line ending is not Newline, or the token is lowercase or has a space | Set the line ending to Newline, type the token in capitals |
| Reply says `FWD` but no wheel turns | Battery switch off, ENA or ENB jumper wiring, grounds not joined, or a different driver board | Check the switch, the wiring table in README.md, and the joined grounds |
| One side runs backward on `FWD` | That motor is wired the other way round | Set `LEFT_INVERT` or `RIGHT_INVERT` to true and upload again, or swap that motor's two wires |
| Wheels twitch when the laptop opens the port | The Mega resets on port open and its pins float until `setup()` runs | Add the pulldown resistors in README.md safety note 8 |
| Motors run at full speed whatever the duty | ENA or ENB jumper still fitted | Remove both jumpers so pins 5 and 6 set the speed |

## What to bring to the pitch

After the tests, the pitch can quote the measured numbers from
Test 1 (mean error and sigma at each distance, with n stated)
and the valid fractions from Tests 2 to 5. Do not quote the
datasheet 0.3 cm resolution as our accuracy; our accuracy is
whatever Test 1 measured. The fusion sigma comes from Test 1,
not from the datasheet.
