# ESP32-CAM MOSFET rover: bench checklist

For Aarush and Ansh at the bench tonight. This checklist covers the ESP32-CAM
forward only low side MOSFET rover (branch `hardware/esp32-drive`, sketch
`firmware/arduino/mega_sonar/mega_sonar.ino`, its `ARDUINO_ARCH_ESP32` block).
It is UNTESTED on hardware. This rig is a bench prototype, not a safety system:
the battery switch under a person's hand is what stops it.
Uploading the sketch needs the owner's explicit OK. Nothing is sent to a real
port until the owner says so. Do the steps in order. On any FAIL: stop, battery
off, write down what happened, do not continue. Record every value you read.

Firmware facts used below (DESIGN, from the sketch): left gate GPIO13, right
gate GPIO14. `FWD` drives both gates at DRIVE_PWM 150 of 255. `LEFT` drives the
right gate only at TURN_PWM 140 (pivot on the left wheel); `RIGHT` drives the
left gate only. `BACK` is refused: reply `drive` `HALT` `cmd`, nothing moves.
Gates are driven LOW before `Serial.begin`. No sonar. Heartbeat every 250 ms. Deadman
500 ms, watchdog 1000 ms (DESIGN, `docs/INTERFACES.md`).

## 1. Wiring

The bench note maps gates to breadboard points f2 = IO14, e16 = IO0,
e4 = IO13, f14 = IO12. IO13 and IO14 are fine.
- IO12 is a strapping pin that must be LOW at boot. Its 10 kOhm gate pulldown
  holds it low (ASSUMED, UNTESTED); nothing may pull it high at reset.
- IO0 is the flash mode pin and the camera XCLK. A pulldown on it is expected
  to hold the board in download mode at reset, so the sketch never runs
  (ASSUMED from ESP32 boot strapping, UNTESTED). That wire must move.
- Preferred wiring (matches the hardware team's schematic and the firmware):
  both left motor gates to GPIO13, both right motor gates to GPIO14. Each gate
  has its own small series resistor (about 100 to 220 Ohm, DESIGN; write down
  the value used) and its own 10 kOhm pulldown from gate to source, on the
  MOSFET side of the resistor, so the gate stays low if the ESP32 wire comes
  off. That gate side pulldown and the series resistor form a divider: with
  100 to 220 Ohm the gate sees about 3.27 to 3.23 V from a 3.3 V pin, but a
  1 kOhm series resistor would leave about 3.0 V, marginal at 3.3 V
  (COMPUTED), which is why the resistor stays small. All grounds tied: ESP32
  GND, every MOSFET source, motor battery negative.
- Write down which two MOSFETs drive the left motor and which two the right.
  The pairing is not recorded anywhere yet.
- The firmware drives only GPIO13 and GPIO14. If four separate gate pins are
  kept instead, the firmware must change first: do not upload.
- Note: `firmware/esp32cam/esp32cam.ino` uses GPIO13 as a UART RX from the
  Mega. That sketch and its Mega link are not part of this rover.

PASS: no wire on IO0 or IO12; left gates on IO13, right gates on IO14; series
resistor value, pulldowns and left/right pairing written down.

## 2. Meter checks, all power off

Everything unplugged.
- Continuity mode: no neighbouring pads on the ESP32-CAM header bridged,
  especially around IO12, IO13, IO14, IO15, IO2, IO0. ESP32 GND to battery
  negative beeps (grounds tied).
- Resistance (ohms) mode, with the ESP32-CAM unplugged from the breadboard
  (in circuit its own pulls change the reading, ASSUMED): each gate net to
  GND reads about the pulldown value (10 kOhm DESIGN; two pulldowns in
  parallel on one net read about 5 kOhm, COMPUTED).

PASS: no bridge; each gate to GND near its expected value; grounds tied.

## 3. Parts

- MOSFET part number: ______. From its datasheet it must be fully on at a
  3.3 V gate (DESIGN): Rds(on) specified at Vgs 2.5 V or lower is the safe sign. A part
  specified only at 10 V (an IRF540N, for example) is not; stop.
- Flyback diode part number ______, current rating ______, one across each
  motor (stripe to battery positive side): yes / no.
- Motor stall current: ______ (UNMEASURED if not known).

PASS: logic level MOSFET confirmed from the datasheet; a diode across each motor.

## 4. Boot check, motor battery switch OFF

Power the ESP32-CAM through the programmer board. Open a serial monitor at
115200 (Arduino Serial Monitor, or
`.venv/bin/python -m serial.tools.miniterm <port> 115200`). Press reset.
Expect, in order:
```
{"type":"decision","t_ms":N,"state":"HOLD","cause":"boot"}
{"type":"drive","t_ms":N,"state":"HALT","cause":"boot"}
```
then a `heartbeat` line about 4 times a second (every 250 ms, DESIGN). Measure both gates to GND: 0 V.

PASS: both boot lines, heartbeats, both gates below about 0.1 V (DESIGN).
If no boot reply: the board is in download mode or the sketch is not
uploaded; check IO0 first.

4b. Reset pulse check, motor battery switch still OFF. GPIO14 has a weak
pullup at reset and may be driven by the boot ROM before the sketch runs,
which a pulldown cannot hold (UNTESTED); GPIO13 is expected to stay low
(ASSUMED). Use a scope on both gate nets (two channels, or one gate at a
time), triggered on a rising edge at about 1 V (DESIGN). An LED is not
enough for a PASS: it can miss a pulse of a few ms and it loads the gate net;
if one is used for a first look, remove it before the powered checks. Press
reset 5 times, then close and open the serial port 5 times (opening the port
can reset the board through the programmer's DTR and RTS lines, ASSUMED).

PASS: the scope shows no pulse on either gate in all 10 resets. Any pulse: stop,
battery stays off, write down which gate; moving that gate to a pin that is
held low at reset is a wiring and firmware change for the team (one option to
discuss is GPIO12, whose pulldown holds it at its required boot level,
ASSUMED).

## 5. Wheels on blocks, motor switch within reach of a person

G7 steps 1 to 6 (`docs/DEMO-PLAN.md` section 4), adapted to this board.
Close the serial monitor first: one program owns the port.
`.venv/bin/python python/controller/drive_bench.py --port <port>`. Keys:
`r` arm, `w` FWD, `a` LEFT, `d` RIGHT, `s` sends BACK, space HALT, `q` quit.

Opening the port may reset the board (ASSUMED): wait for the boot replies
before arming. The bench tool sends HALT every 0.1 s (DESIGN) even while
disarmed, and each gets a drive reply, so the line stays busy without sonar.
1. Battery on. Bench connects; wheels stay still.
1b. Reset with the battery on: press reset once, then quit and restart the
   bench tool once. PASS: no wheel moves at either reset (step 4b passed
   first).
2. `w`: both wheels forward. `a`: only the right wheel turns. `d`: only the
   left wheel turns. A wrong wheel means the pairing is swapped: battery off,
   fix the wiring, repeat.
3. `s` (BACK): reply `drive` `HALT` `cmd`, nothing moves. Holding `s` for
   0.5 s or more prints "has not confirmed BACK" (the reply is HALT): that
   warning is expected and counts as a PASS.
4. Space (HALT) while driving stops both wheels 5 of 5.
5. Key release stops them 5 of 5. Ctrl-C stops them 5 of 5.
6. Deadman, the primary test: quit the bench tool, open miniterm
   (`.venv/bin/python -m serial.tools.miniterm <port> 115200`), wait for the
   boot replies, type `FWD` and Enter once, then nothing. PASS: the wheels
   start, then stop with one `drive` `HALT` `deadman` line within about 0.55 s
   (DESIGN: the 500 ms deadman in the sketch plus the 50 ms tolerance in
   `docs/INTERFACES.md`), 5 of 5. Quitting the bench tool with `q` or Ctrl-C
   sends HALT, and pulling the USB cuts the board's power, so neither tests
   the deadman.
7. Watchdog: in miniterm type `HOLD` and Enter, then send nothing for 1000 ms.
   PASS: one `decision` `HOLD` `watchdog` line. (The bench tool sends only
   drive tokens, so it never arms the watchdog.)

PASS: every item above. Any miss: battery off, the rover stays CUT, write
down what happened.

## Results (copy into TRUTH.md afterwards)

| Step | Check | Result | Observed |
|---|---|---|---|
| 1 | Wiring: IO0 and IO12 free, gates on IO13/IO14, values and pairing recorded | | |
| 2 | Meter: no bridges, gate net to GND values, grounds tied | | |
| 3 | Parts: MOSFET logic level, diodes, stall current | | |
| 4 | Boot lines, heartbeat, gates below 0.1 V | | |
| 4b | No gate pulse on the scope (both gates) in 5 resets and 5 port opens | | |
| 5.1 | Bench connects, wheels still | | |
| 5.1b | No wheel motion at reset with the battery on | | |
| 5.2 | FWD, LEFT, RIGHT turn the right wheels | | |
| 5.3 | BACK replies HALT, no motion | | |
| 5.4 | HALT 5 of 5 | | |
| 5.5 | Key release 5 of 5, Ctrl-C 5 of 5 | | |
| 5.6 | Deadman (single FWD in miniterm) stop within about 0.55 s, 5 of 5 | | |
| 5.7 | Watchdog reply after 1000 ms | | |
