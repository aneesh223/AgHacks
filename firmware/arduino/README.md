# Mega rover base and sonar ranging node

BiteCount Auto, Automation Challenge 1: robot localization under
sensor degradation. Precision and Digital Agriculture Hackathon,
UIUC, Nov 13 to 15 2026. Finals Sun Nov 15, 1pm CT.

UNTESTED ON HARDWARE: no code in this folder has run on the real
Mega yet. The bridge HTTP server, log writer, and simulate mode
are tested on the build machine. The sketch and the serial reader
paths are tested for the first time on Saturday. Do not present
any number from this module as measured until TEST.md has a
filled-in table. The host protocol and the motor outputs added on
Sat Nov 14 pass native checks on the build machine only: they have
never met a real Mega, a real motor driver, or a real motor.

One line: the robot navigates by sound in two bands. It hears
pests in the audible band and ranges the world in the ultrasonic
band.

## Confirmed inventory

- Elegoo Mega 2560 R3, bare board (PROVED, in hand).
- Wires (PROVED, in hand).
- One HC-SR04 ultrasonic sensor, from teammate Sagar (PROVED,
  in hand).
- No Bluetooth module.
- Update Sat Nov 14 evening, owner order: the rover drives forward,
  back, left and right from the laptop. A motor base is reported in
  hand; this module has not seen it, and the motor driver board is
  ASSUMED to be an L298N style dual H bridge. The earlier line here
  (no motors, no wheels, cart pushed by hand, rover plan cut) is
  superseded by that order.
- The ESP32-CAM is out of the demo. The Serial1 mirror stays in the
  sketch; leave pin 18 unconnected.

## What this module is

The Mega pings the HC-SR04 at 10 Hz and prints one JSON line per
reading over USB Serial, and mirrors the same line to Serial1
(TX1 pin 18) for the ESP32-CAM. The MacBook bridge reads the USB lines,
logs them, and serves them over Wi-Fi so the phones can read the
range. The range is a measurement with a timestamp and a valid
flag. It is logged, displayed, and served through an API. It is
not fused into the navigation filter yet; FUSION.md states the
three steps that would fuse it, and which of them are realistic
this weekend.

The Mega is also the rover base. The laptop controller
(`python/controller/`) sends one token per line over the same USB
Serial link; the sketch keeps the gate decision, drives the two motor
sides, and stops them by itself when the laptop goes quiet. See
"Rover drive" below. The contract is `docs/INTERFACES.md` section 1.

## Files

- `mega_sonar/mega_sonar.ino`: the Arduino sketch. Trigger, echo,
  distance, one JSON line per reading at 10 Hz, 1 Hz heartbeat (Mega build; the
  ESP32-CAM build every 250 ms, DESIGN), each
  line on USB Serial and Serial1. Host protocol on USB Serial:
  decision tokens with a watchdog, drive tokens with a deadman, motor
  outputs, replies on USB only.
- `tests/serial1_mirror_check.cpp`: native check, stub serial ports,
  that the boot replies go to USB only and that USB and Serial1 carry
  identical sonar and heartbeat lines. Run from the repo root:
  `c++ -std=c++11 -o /private/tmp/serial1_mirror_check firmware/arduino/tests/serial1_mirror_check.cpp && /private/tmp/serial1_mirror_check`
- `tests/drive_contract_check.cpp`: native check of the host protocol
  and the motor pins against the real sketch, with a fake clock, a
  fillable receive buffer and a log of every motor pin write. It runs
  every stop (deadman, `HALT`, a bad line, the 16th byte of an
  oversize line) from each of `FWD`, `BACK`, `LEFT` and `RIGHT` and
  looks at the pins, not only at the reply.
- `tests/run_native_checks.sh`: builds and runs both checks, the drive
  check four times (the sketch as it is, left side inverted, right
  side inverted, and a copy of the sketch with both invert flags set
  to true in its config block). Run from the repo root:
  `bash firmware/arduino/tests/run_native_checks.sh`
- `tests/run_host_contract.sh` and the files it uses (`host_mega.cpp`,
  `build_host_mega.sh`, `ino_prototypes.py`, `host_mega_pty.py`): the
  sketch built for this computer, behind a pseudo terminal, checked in
  real time by the laptop's `contract_check.py --port`. SYNTHETIC
  evidence about the sketch logic; see the last section of TEST.md.
  `bash firmware/arduino/tests/run_host_contract.sh`
- `bridge.py`: the MacBook bridge. Serial reader (pyserial, or a
  stdlib stty fallback), JSONL log, HTTP API on port 8002,
  live console readout, SIMULATED mode for testing without
  hardware.
- `FUSION.md`: how the sonar range feeds the PocketNav integrity
  layer, what is implemented now vs stretch, and what the sonar
  can never do.
- `TEST.md`: the Saturday test protocol. Tape check at 0.5, 1, 2,
  3 m, moving cart, angle limits, surface types, max range.
- `sonar.jsonl`: created by the bridge at run time. One JSON
  object per line, every reading and heartbeat. Not in the repo
  until the first run.

## Wiring

```
Elegoo Mega 2560 R3              HC-SR04
+------------------+             +---------+
|               5V o------------>o VCC     |
|              GND o------------>o GND     |
|   Digital 9 (TRIG) o---------->o TRIG   |
|  Digital 10 (ECHO) o---------->o ECHO   |
|                  |             +---------+
|   USB-B o--------> MacBook USB (bridge.py)|
+------------------+
```

Pinout table:

| HC-SR04 pin | Mega pin | Notes |
|---|---|---|
| VCC | 5V | Sensor needs 5V, draws about 15 mA working (PROVED, datasheet) |
| GND | GND | Any ground pin |
| TRIG | Digital 9 | 10 us trigger pulse, driven by the sketch |
| ECHO | Digital 10 | 5V echo pulse, read by pulseIn |

Both boards are 5V logic, so no level shifting is needed
(PROVED, HC-SR04 datasheet operating voltage 5V DC, Mega 2560
logic level 5V). Do not power the sensor from 3.3V.

That applies to the sensor only. The Serial1 line to the ESP32-CAM
is different: Mega TX1 is 5V and the ESP32-CAM RX is 3.3V, so the
1.8k/3.3k divider in `../esp32cam/README.md` is REQUIRED on that
line. Never wire Mega TX1 straight into the ESP32-CAM.

## Rover drive (UNTESTED on hardware)

Nothing in this section has run on a board, and every value in it is
DESIGN unless it says otherwise. A reply on the serial line is a
status report from the sketch; it is not evidence that a wheel turned
or stopped.

### Motor driver wiring

ASSUMED driver: an L298N style dual H bridge. A TB6612 takes the same
six signals but also needs its STBY pin held high and its own logic
supply. An L293D shield is different and needs a code change.

| Driver pin | Mega pin | Sketch name | Notes |
|---|---|---|---|
| ENA | Digital 5 (PWM) | `LEFT_PWM_PIN` | Left side speed. Remove the ENA jumper. |
| IN1 | Digital 22 | `LEFT_IN1_PIN` | High with IN2 low runs the left side forward. |
| IN2 | Digital 23 | `LEFT_IN2_PIN` | |
| ENB | Digital 6 (PWM) | `RIGHT_PWM_PIN` | Right side speed. Remove the ENB jumper. |
| IN3 | Digital 24 | `RIGHT_IN3_PIN` | High with IN4 low runs the right side forward. |
| IN4 | Digital 25 | `RIGHT_IN4_PIN` | |
| GND | GND | | Battery negative, driver GND and Mega GND must be joined. |
| OUT1, OUT2 | | | Left motor or motors. |
| OUT3, OUT4 | | | Right motor or motors. |
| Motor supply terminal | | | Motor battery positive, through the battery switch. Never from the Mega 5V pin. |
| ENA, ENB pulldowns | GND | | Required before motor power: a 10 k (DESIGN) resistor from ENA to GND and another from ENB to GND (see safety note 8). Fit them with the battery disconnected. |
| Driver logic supply | | | OPEN ITEM for the hardware owner, UNTESTED. The module is not identified (ASSUMED L298N style), so how its logic is powered is undecided. Before the first power on, read the module's own markings and record: the regulator jumper (often labelled 5V-EN) and whether it must be fitted or removed, the highest battery voltage the module's regulator accepts, and whether its 5V terminal is then an input or an output. Never join a regulator output to the Mega 5V pin or to another supply. This jumper is not the ENA or ENB jumper; the ENA and ENB jumpers stay removed. |

Pins 5 and 6 are PWM outputs on timers 3 and 4 of the Mega (PROVED,
Arduino AVR core `pins_arduino.h` for the Mega), so they do not touch
the timer behind `millis()`. Sonar stays on TRIG 9 and ECHO 10.

### MOSFET low side variant (UNTESTED on hardware)

Use this only if the rover has one N channel low side MOSFET per motor
instead of an H bridge (see the Rover bench handoff section of TRUTH.md).
Set `const bool LOWSIDE_MOSFET = true;` in the config block and upload.
Default is `false` (the H bridge), so nothing changes unless you flip it.

- Left gate to Mega pin 5, right gate to pin 6, each through a series
  resistor (100 to 220 ohm, DESIGN), with a 10 k (DESIGN) gate to source
  pulldown on each. Pins 22 to 25 stay OUTPUT LOW and are not wired.
- A flyback diode across each motor, stripe (cathode) to motor positive.
- Common ground: battery negative, MOSFET sources and Mega GND joined.
- A logic level MOSFET is needed: the gate gets 5 V from the Mega.
- Forward only. `FWD` runs both motors at `DRIVE_PWM`; `LEFT` runs the
  right motor only at `TURN_PWM` (pivot on the left wheel); `RIGHT` runs the
  left motor only. `BACK` is refused: the pins go to `HALT` and the reply
  is `{"state":"HALT","cause":"cmd"}`, so the reply stays well formed. The
  `s` key (`BACK`) therefore does nothing but stop.
- `LEFT_INVERT` and `RIGHT_INVERT` are ignored in this mode.
- Deadman, watchdog, boot and bad line behavior are unchanged. The host
  `contract_check.py` drive group expects `BACK` to reply `BACK`, so its
  `BACK` checks fail on this variant by design.

### The config block

All of the wiring above sits in one block at the top of
`mega_sonar/mega_sonar.ino`, between the two `MOTOR DRIVER CONFIG`
lines. Edit only there.

| Name | Default (DESIGN, UNTESTED) | Meaning |
|---|---|---|
| `LEFT_PWM_PIN`, `LEFT_IN1_PIN`, `LEFT_IN2_PIN` | 5, 22, 23 | Left side enable and direction pins. |
| `RIGHT_PWM_PIN`, `RIGHT_IN3_PIN`, `RIGHT_IN4_PIN` | 6, 24, 25 | Right side enable and direction pins. |
| `LEFT_INVERT`, `RIGHT_INVERT` | false, false | Set true for a side that runs backward on `FWD`, then, with the motor battery disconnected, upload again. Swapping that motor's two wires does the same. |
| `DRIVE_PWM` | 150 of 255 | Duty for `FWD` and `BACK`. |
| `TURN_PWM` | 140 of 255 | Duty for `LEFT` and `RIGHT`. |

If you change a pin or a duty, change the wiring table above and the
expected map at the top of `tests/drive_contract_check.cpp` in the
same commit; the native check fails until the three agree. The invert
flags need no such edit: the check reads them from the sketch, so it
stays GREEN when you set one to true for a side that ran backward.

### What each token does

| Token | Left side | Right side | Duty |
|---|---|---|---|
| `FWD` | forward | forward | `DRIVE_PWM` |
| `BACK` | reverse | reverse | `DRIVE_PWM` |
| `LEFT` | reverse | forward | `TURN_PWM`, spin in place |
| `RIGHT` | forward | reverse | `TURN_PWM`, spin in place |
| `HALT` | off | off | 0, all four direction pins low |

Every change goes through one function (`setDrive`): both enables to
zero, then the four direction pins, then both enables up. A repeat of
the token the motors already hold only feeds the deadman.

Tokens are uppercase ASCII, one per line, LF terminated (one CR before
the LF is tolerated), at most 16 bytes with the LF (DESIGN). Decision
tokens `TREAT`, `HOLD`, `STOP` and `PING` do not move the motors.
Replies, one JSON line each, on USB Serial only:

```
{"type":"decision","t_ms":500,"state":"HOLD","cause":"boot"}
{"type":"drive","t_ms":500,"state":"HALT","cause":"boot"}
{"type":"drive","t_ms":8120,"state":"FWD","cause":"cmd"}
{"type":"drive","t_ms":8620,"state":"HALT","cause":"deadman"}
```

The sketch does not drive an LED for the decision yet; the decision is
a reported state only.

### Safety notes: read before the battery goes on

1. First power on with the wheels off the ground (base on blocks).
   Keep them off the ground until every token has been watched once.
2. A person stays within reach of the battery switch the whole time
   the motor battery is connected. The switch, not the software, is
   the stop of last resort.
3. Upload this sketch before the motor battery is connected for the
   first time. An older sketch leaves the six motor pins as inputs.
   Motor power stays off for every upload, every invert flag change
   and every rewiring: an upload resets the Mega (note 8).
4. Deadman: 500 ms (DESIGN). A moving base that gets no drive token
   for 500 ms halts by itself and replies `HALT` with cause
   `deadman`. The laptop repeats its drive token every 100 ms
   (DESIGN). Only drive tokens feed it.
5. Watchdog: 1000 ms (DESIGN). No `TREAT`, `HOLD`, `STOP` or `PING`
   for 1000 ms puts the decision back to `HOLD`. The watchdog does
   not stop the motors; the deadman does.
6. Any line the sketch does not know (wrong case, extra space,
   unknown word, empty line, over 16 bytes) halts the motors.
7. Latency (COMPUTED from the code and the AVR core, UNTESTED on
   hardware): a sonar ping blocks the loop for up to 30 ms when no
   echo comes back (open space, or no sensor wired). The sketch reads
   the host at the top of every loop pass and again right after each
   ping, so a token acts at most about 31 ms after its last byte
   arrives, plus about 6 ms for each reply that has to print ahead of
   it in the same read. With no ping in progress the heartbeat can still print first: the
   sketch reads the host between its two outputs, so a HALT waits for
   at most one heartbeat line, about 9.5 ms on the wire (COMPUTED from
   a 109 byte line at 115200 baud; pin latency UNMEASURED).
   The deadman and the watchdog are checked at the same two points
   and before every line, and no ping starts within 40 ms (DESIGN)
   before one of their limits, so a ping never makes them late: each
   acts at most about 13 ms after its limit (up to two reply prints
   ahead of it). The ping that was held back runs right after the
   limit, so one sonar reading can be up to 40 ms late per limit. The
   deadman counts from when a drive token is read: the motors stop at
   most about 0.55 s after the last drive token arrives.
8. Motors are forced off as the first statement of `setup()`, before
   any delay, and `setup()` throws away every host byte that arrived
   before its boot replies, so a line sent while the board was
   starting cannot move the motors. Before `setup()` runs (reset, the bootloader, a laptop
   opening the port, which resets the Mega) the Mega pins are
   floating inputs (PROVED, ATmega2560 datasheet: I/O pins are
   tri-stated during reset). What the driver does with floating
   inputs is UNTESTED. A 10 k (DESIGN) pulldown resistor from ENA to
   GND and from ENB to GND is REQUIRED before the motor battery is
   connected, and checked with a meter (each enable pin reads near
   0 V with the Mega unpowered and the driver's own jumpers removed).
   Without them the enables float whenever the Mega resets or loses
   power, and the software deadman cannot act in that window. The
   effect of the pulldowns is UNTESTED here. The window is about
   1.5 s after a port open (COMPUTED estimate: about 1 s of bootloader
   by its source comment plus the 500 ms (DESIGN) in `setup()`,
   UNMEASURED). It
   is much longer when the Mega resets while a laptop tool is running
   (reset button, a brownout when the motors start): the bootloader
   takes the tool's next byte as its own and then starts the sketch
   only after 9.0 s without any byte (COMPUTED from the bootloader
   shipped with arduino:avr 1.8.8, ASSUMED to be on this board,
   UNTESTED). `run.py` and `drive_bench.py` therefore reopen the port,
   which resets the Mega again, and stay silent once the Mega has
   been quiet for 2.0 s and 1.0 s (DESIGN); any other program that
   keeps writing holds the board in its bootloader, pins floating,
   for as long as it writes. If a wheel twitches in any of these
   windows, stop and recheck the pulldowns; they are not optional.
9. If the Mega is powered only by USB, pulling the cable removes its
   power and the pins float again (same note as 8). If it is powered
   from the battery, pulling the cable leaves the deadman running
   and the motors halt within the deadman time (COMPUTED from the
   code, UNTESTED).
10. `FWD` straight to `BACK` reverses at once, with no ramp and no
    pause. The current spike on the driver is UNTESTED; send `HALT`
    first if the driver or the battery complains.

### Upload

From the repo root, with the motor battery off:

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli upload -p PORT --fqbn arduino:avr:mega firmware/arduino/mega_sonar
```

`PORT` is the device that `board list` prints for the Mega, for
example `/dev/cu.usbmodem1101`. Upload only to a board that `board
list` identifies. The compile result on the build machine (COMPUTED,
arduino:avr 1.8.8): 7734 bytes of flash (3 percent of 253952) and 697
bytes of RAM (8 percent of 8192). A compile is not a hardware result.
Then follow "Rover drive bench test" in TEST.md.

## Quick start

1. Wire the sensor per the diagram above.
2. Open `mega_sonar/mega_sonar.ino` in the Arduino IDE (or compile
   with `arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar`
   from the repo root). Select board
   "Arduino Mega or Mega 2560" and the right serial port.
   Upload. Open the Serial Monitor at 115200 baud and confirm
   JSON lines appear, one per 100 ms, plus a heartbeat line
   every second. The first two lines after a reset are the boot
   replies (decision `HOLD`, drive `HALT`).
3. On the MacBook, in this folder: `python3 bridge.py`
   (install pyserial first for the preferred path:
   `pip install pyserial`). The bridge auto-detects the port,
   prints a 1 Hz console summary, and serves the API.
4. From a phone on the same Wi-Fi, open
   `http://<macbook-ip>:8002/api/sonar` and confirm the latest
   reading matches the tape measure.
5. Run the Saturday tests in TEST.md and fill in the table.

## The Mac as bridge path

The Mega has no Wi-Fi and no Bluetooth, and the phones cannot
read USB Serial. The MacBook is the bridge: Mega USB to MacBook,
bridge serves HTTP over the MacBook Wi-Fi, phones read the API.
All three phones plus the MacBook are on the same network, the
same network the app server (port 8000) and dispatch server
(port 8001) already use. The sonar bridge is port 8002 (DESIGN),
so nothing collides.

If the venue Wi-Fi is unreliable, the fallback is a phone
hotspot: the MacBook joins the hotspot and serves the same
ports. The bridge binds all interfaces by default for exactly
this reason.

## API

`GET http://<macbook-ip>:8002/api/sonar` returns the latest reading,
the last 20 readings, the last heartbeat, and stats. Add `?n=50`
for more history (max 100). `GET /` returns a small status page
that refreshes every second. CORS is open so the phone web app
can fetch the API directly.

Reading shape (the Mega prints this; the bridge adds `source`
and `received_at`):

```json
{"type": "sonar", "t_ms": 123450, "distance_cm": 132.5, "valid": true}
```

Rules: `distance_cm` is null when `valid` is false, never zero
and never stale. `t_ms` is Mega uptime; `received_at` is the
bridge wall clock. A heartbeat older than 2 s means the link is
down even if the HTTP server still answers.

## Numbers and labels

- HC-SR04 range 2 cm to 400 cm: PROVED, datasheet.
- HC-SR04 measuring angle 15 degrees: PROVED, datasheet.
- HC-SR04 resolution 0.3 cm: PROVED, datasheet.
- Distance formula, echo microseconds / 58.0: PROVED, datasheet.
- Speed of sound 343 m/s at 20 C: PROVED, physics.
- Mega 2560: 54 digital I/O, 16 analog inputs, 4 UARTs, 16 MHz,
  5V logic: PROVED, Arduino Mega 2560 specs.
- Reading rate 10 Hz, heartbeat 1 Hz (Mega build; the ESP32-CAM build every
  250 ms, DESIGN), serial 115200 baud, HTTP
  port 8002, history 100 readings: DESIGN.
- Watchdog 1000 ms, deadman 500 ms, host line cap 16 bytes, drive
  duty 150 of 255, turn duty 140 of 255, motor pins 5, 22, 23, 6, 24,
  25: DESIGN, UNTESTED on hardware.
- Command latency at most about 31 ms plus about 6 ms for each reply
  printed ahead of it, watchdog and deadman at most about 13 ms after
  their limits, motors stopped at most about 0.55 s after the last
  drive token: COMPUTED from the code, UNTESTED on hardware. No ping
  within 40 ms before a watchdog or deadman limit: DESIGN.
- Everything the module measures on Saturday gets its number
  from TEST.md, never from the datasheet.

## The story line for the pitch

The robot navigates by sound in two bands. It hears pests in the
audible band and ranges the world in the ultrasonic band. One
sense tells it where to go; the other tells it how far away the
world is. Both run on hardware the farmer already owns, plus a
sensor that costs less than a lunch.

## What this module never claims

- Never that the sonar is fused into navigation. It is logged,
  displayed, and served. Fusion is a stretch with three steps
  in FUSION.md.
- Never that the sonar replaces LiDAR. One beam is not a depth
  image.
- Never that the sonar sees soft crops. It sees walls and hard
  obstacles; foliage absorbs the ping.
- Never a range past 4 m or closer than 2 cm. Out of range is
  invalid, not a number.
- Never a measurement that has not been logged. The log is the
  evidence; the console line is not.
- Never that the rover drove, turned or stopped because a serial
  reply said so. Motion is claimed only after a person watched the
  wheels, and it is written into TEST.md with a name and a time.
