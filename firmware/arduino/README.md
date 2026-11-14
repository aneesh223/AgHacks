# Mega sonar ranging node

BiteCount Auto, Automation Challenge 1: robot localization under
sensor degradation. Precision and Digital Agriculture Hackathon,
UIUC, Nov 13 to 15 2026. Finals Sun Nov 15, 1pm CT.

UNTESTED ON HARDWARE: no code in this folder has run on the real
Mega yet. The bridge HTTP server, log writer, and simulate mode
are tested on the build machine. The sketch and the serial reader
paths are tested for the first time on Saturday. Do not present
any number from this module as measured until TEST.md has a
filled-in table.

One line: the robot navigates by sound in two bands. It hears
pests in the audible band and ranges the world in the ultrasonic
band.

## Confirmed inventory

- Elegoo Mega 2560 R3, bare board (PROVED, in hand).
- Wires (PROVED, in hand).
- One HC-SR04 ultrasonic sensor, from teammate Sagar (PROVED,
  in hand).
- No Bluetooth module. No motors. No wheels. The cart is pushed
  by hand and the phones are the brains. The Arduino rover plan
  is cut; this module is what the Mega actually does this
  weekend: it is a sonar ranging node and a sensor hub.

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

## Files

- `mega_sonar/mega_sonar.ino`: the Arduino sketch. Trigger, echo,
  distance, one JSON line per reading at 10 Hz, 1 Hz heartbeat, each
  line on USB Serial and Serial1.
- `tests/serial1_mirror_check.cpp`: native check, stub serial ports,
  that USB and Serial1 carry identical lines. Run from the repo root:
  `c++ -std=c++11 -o /private/tmp/serial1_mirror_check firmware/arduino/tests/serial1_mirror_check.cpp && /private/tmp/serial1_mirror_check`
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

## Quick start

1. Wire the sensor per the diagram above.
2. Open `mega_sonar/mega_sonar.ino` in the Arduino IDE (or compile
   with `arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar`
   from the repo root). Select board
   "Arduino Mega or Mega 2560" and the right serial port.
   Upload. Open the Serial Monitor at 115200 baud and confirm
   JSON lines appear, one per 100 ms, plus a heartbeat line
   every second.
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
- Reading rate 10 Hz, heartbeat 1 Hz, serial 115200 baud, HTTP
  port 8002, history 100 readings: DESIGN.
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
