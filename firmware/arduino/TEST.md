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

## Host harness: the sketch against the serial contract, no board

This is not one of the Saturday tests above and it produces no
hardware number. It runs the real `mega_sonar/mega_sonar.ino` source
on the MacBook, in real time, behind a pseudo terminal, so
`python/controller/contract_check.py --port` and the laptop
controller can talk to the sketch logic before a board is flashed.
Local macOS check only; it is not in CI.

Needs: `arduino-cli` with the `arduino:avr` core (it adds the
function prototypes to the .ino, nothing is uploaded), a C++
compiler, and the repo `.venv` with pyserial.

Run from the repo root:

```bash
bash firmware/arduino/tests/run_host_contract.sh
```

It builds the sketch for the host into a temp directory, starts the
bridge, runs `contract_check.py --port <pty> --group all`, prints
every check and then one line starting `host contract: GREEN` or
`host contract: RED` with the summary counts, and stops everything.
Exit status 0 means every check passed, 1 means a check failed, 2
means the build, the bridge or the port failed. Until the sketch
reads the host and prints decision and drive replies, RED is the
correct result.

Other ways to use it:

```bash
# a sketch somewhere else (another worktree, a draft)
bash firmware/arduino/tests/run_host_contract.sh /path/to/mega_sonar
# one group only, keep the build and the logs
GROUP=decision KEEP=1 bash firmware/arduino/tests/run_host_contract.sh
# the harness's own checks, under 30 s (DESIGN limit)
.venv/bin/python -m unittest firmware/arduino/tests/test_host_mega.py -v
# by hand: build, start the bridge, then open the printed device
bash firmware/arduino/tests/build_host_mega.sh /private/tmp/host-mega
.venv/bin/python firmware/arduino/tests/host_mega_pty.py -- /private/tmp/host-mega/host_mega
.venv/bin/python python/controller/contract_check.py --port /dev/ttysNNN --group all
```

Settings, all environment variables read by the host binary:

| Variable | Effect |
|---|---|
| `HOST_MEGA_DISTANCE_CM` | Distance the fake echo reports. Default 300 (DESIGN). 0 means no echo. |
| `HOST_MEGA_PIN_LOG` | File that gets one JSON line per `pinMode`, `digitalWrite` and `analogWrite` call, with `t_ms` on the sketch clock. |
| `HOST_MEGA_SERIAL1_LOG` | File that gets what the sketch prints to Serial1. Unset: discarded. |
| `HOST_MEGA_PULSE_BLOCK` | Set to 1 to make `pulseIn` sleep for the echo time, or for its timeout when there is no echo, the way a real ping stalls `loop()`. Unset: it returns at once. |

Pieces, all in `firmware/arduino/tests/`: `host_mega.cpp` (Arduino
stubs, then the real sketch, then `main`), `build_host_mega.sh`,
`host_mega_pty.py` (the pseudo terminal bridge; its header explains
how it stands in for the reset a real Mega does when the port opens,
and where that stand in differs), `run_host_contract.sh`,
`test_host_mega.py`, and `host_api_probe/` (a fixture sketch for the
stubs, never uploaded).

What a GREEN run proves: the sketch source, compiled for the host
and run on the host clock, parses the host lines and prints the
replies, the watchdog trip and the deadman halt that the contract
vectors ask for, inside the contract's time windows. That is
SYNTHETIC evidence about the sketch logic.

What it does not prove, whatever the colour:

- Pins and motors. Pin writes only go to a log file. No voltage, no
  driver, no wheel is involved. Which way a motor turns is UNTESTED.
- Timing on the AVR. The host is far faster, `loop()` runs once per
  200 microseconds (DESIGN) here, and by default the fake `pulseIn`
  returns at once where a real ping blocks `loop()` for up to the
  30000 microsecond timeout (DESIGN, the sketch's `PULSE_TIMEOUT_US`).
  A deadman or watchdog that is on time here can be late on the board.
- Integer sizes. `int` is 16 bit on the AVR and 32 bit here;
  `unsigned long` is 32 bit there and 64 bit here (PROVED, compiler
  type sizes). An overflow bug can hide on the host.
- The real serial port. No USB, no baud rate, no 64 byte receive
  buffer (PROVED, arduino:avr 1.8.8 `HardwareSerial.h`) that drops
  bytes when `loop()` stalls, no DTR reset and no bootloader. The bridge restarts the program when pyserial opens the
  pseudo terminal, with a 1000 ms (DESIGN) stand in for the
  bootloader wait; the real wait is UNMEASURED.
- The sonar. The echo time is a number from an environment variable.
- Serial1 on the wire, the ESP32-CAM, the LEDs.

The board stays UNTESTED on hardware until a person runs the checks
on the real Mega and watches the pins, as the rest of this file and
`python/controller/README.md` describe.
