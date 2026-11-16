# ESP32-CAM radio and second eye

BiteCount Auto, Automation Challenge 1 (localization). Precision and
Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026. Finals Sun
Nov 15, 1pm CT.

UNTESTED ON HARDWARE: no code in this folder has run on the real
ESP32-CAM or the real Mega yet. Do not present any number from this
module as measured until TEST.md has a filled-in table.

One line: the ESP32-CAM is the robot's radio and second eye for
localization. The sonar bridge feeds a range input into the
navigation integrity layer, and the camera stream is a second
perception source when the phone camera degrades. Challenge 1
(localization) is CONFIRMED (Fri Nov 13, 10:09pm CT). Phone fleet is
~~Previously confirmed as iPhone 17 plus iPhone 16 Pro, no Pro Max.~~
Struck: the primary target remains iPhone 16 Pro, but current testing
uses iPhone 17 Pro Max and a second reported iPhone 17 Pro. Both Pro
models have LiDAR; phone roles must be selected explicitly, not inferred
from LiDAR. Verify the second device model on-device.

## What this module is

The ESP32-CAM does three jobs at once:

1. Wi-Fi access point. It runs its own network, SSID `BiteCountAuto`,
   so the robot never depends on venue Wi-Fi. The two iPhones and the
   laptop join this AP.
2. Live camera. It serves the OV2640 as an MJPEG stream at
   `GET /stream`, a second eye the team can watch while the phone
   camera is the primary eye.
3. Sonar bridge. It reads the Mega sonar JSON over UART and serves
   the latest reading at `GET /api/sonar`, in the same JSON shape as
   the Mac bridge, so the phone app switches by changing only the
   base URL.

When this module works, it replaces the Mac bridge (Mega USB to
MacBook, `bridge.py` on port 8002). The Mac bridge stays as the
fallback: if the ESP32-CAM fails on Saturday, the team falls back to
it with no app change except the base URL. Both can even run at once
on the same AP: the Mac joins `BiteCountAuto` and serves port 8002
from its AP address while the ESP32-CAM serves port 80.

## Files

- `esp32cam/esp32cam.ino`: the Arduino sketch. The inner folder name
  must match the sketch name; that is an Arduino IDE rule. Open the
  `.ino` inside the inner folder, not a copy elsewhere.
- `esp32cam/wifi_config.h`: reads the AP password from
  `wifi_secrets.h` and stops the build if it is missing or outside
  8 to 63 characters.
- `esp32cam/wifi_secrets.example.h`: template for `wifi_secrets.h`.
  The real `wifi_secrets.h` is ignored by git and never committed.
- `test_wifi_secret.py`: host check that the password stays out of
  the repo and that the build guard works.
- `README.md`: this file. Wiring, level shift, power, FTDI steps,
  AP join instructions, and the Mega side Serial1 mirror.
- `TEST.md`: the Saturday bring-up protocol. Fill in the table.

## Confirmed inventory

- ESP32-CAM board, AI-Thinker style, OV2640 camera, Wi-Fi + BLE,
  microSD slot (PROVED, in hand, photo Nov 13, 10:06pm CT).
- NO USB port on the board (PROVED). Programming needs an FTDI or
  USB-to-serial adapter, which the team must confirm in person.
- Elegoo Mega 2560 R3 bare board (PROVED, in hand).
- One HC-SR04 ultrasonic sensor, TRIG digital 9, ECHO digital 10
  (PROVED, in hand, from Sagar).
- Wires (PROVED, in hand).
- No motors, no wheels. The cart is pushed by hand and the phones
  are the brains.

Still to confirm in person (see the checklist at the end of this
file): an FTDI adapter, a stable 5V supply for the ESP32-CAM, and
the divider resistors (1.8k and 3.3k, or 1k and 2k).

## Wiring: Mega to ESP32-CAM

```
Mega 2560 R3                     ESP32-CAM (AI-Thinker)
+--------------+                 +----------------------+
| TX1 pin 18 o--+-- 1.8k --+---->o GPIO13 (UART2 RX)    |
|                           |    |                      |
|                          3.3k  |                      |
|                           |    |                      |
| GND o---------------------+---->o GND                  |
| RX1 pin 19 o------------------->o GPIO15 (UART2 TX)   |
|              |                 |                      |
| 5V pin       | (see power note below, do NOT assume   |
|              |  the Mega 5V pin can feed the camera)  |
+--------------+                 +----------------------+

Divider detail (Mega TX1 to ESP32-CAM GPIO13):
  Mega TX1 (5V) -- 1.8k resistor --+-- ESP32-CAM GPIO13
                                   |
                              3.3k resistor
                                   |
                                  GND (common)
```

Pinout table:

| Mega pin | ESP32-CAM pin | Notes |
|---|---|---|
| TX1, pin 18 | GPIO13 (UART2 RX) | Through the 1.8k/3.3k divider, REQUIRED, see below |
| RX1, pin 19 | GPIO15 (UART2 TX) | Direct wire, no divider, see below |
| GND | GND | Common ground, REQUIRED, both boards and the supply |
| 5V | 5V | Only if the power budget allows, see Power notes |

The Mega TX and RX cross over: Mega TX1 goes to ESP32-CAM RX,
Mega RX1 goes to ESP32-CAM TX. TX to TX is the classic wiring
mistake; check it twice.

The Mega RX1 line is wired but unused by the current firmware: the
Mega sketch never reads Serial1, the link is one way today (Mega to
ESP32-CAM). The wire is there so a future two-way command channel
needs no rewiring, and a wired RX idles safely instead of floating.

## UART pin choice

Chosen: ESP32-CAM UART2, RX on GPIO13, TX on GPIO15, 115200 baud,
8N1 (DESIGN). Mega side is Serial1, TX1 pin 18, RX1 pin 19 (PROVED,
Mega specs: Serial1 is pins 18/19).

Why GPIO13 for RX:

- Not a strapping pin, so the Mega TX idling high at boot cannot
  change the boot mode.
- Not a camera pin, not the flash LED, not PSRAM.
- Its only other role is microSD data (D3), and this sketch never
  mounts the SD card, so the pin is free.

Why GPIO15 for TX:

- Its only other role is microSD command (CMD), unused here.
- It IS a strapping pin (MTDO), but its safe boot state is high,
  and a UART TX line idles high, so the TX output matches the safe
  state. No conflict.
- Not a camera pin, not the flash LED, not PSRAM.

Why the other candidates are rejected:

| Pin | Rejected because |
|---|---|
| GPIO12 | Strapping pin for flash voltage, must be LOW at boot. Mega TX idles HIGH, so GPIO12 as RX risks a boot failure. This is the trap in the "12/13" suggestion: never use GPIO12 for RX. |
| GPIO0 | Camera XCLK and the flash-mode pin. Never use for UART. |
| GPIO1, GPIO3 | UART0, the FTDI programming port and debug console. Using them for the Mega link would fight the FTDI adapter. |
| GPIO2 | Strapping pin and microSD D0. Avoid. |
| GPIO4 | Flash LED. Avoid. |
| GPIO14 | Free when SD is unused, kept as the SPARE RX if GPIO13 has trouble. Swap one wire and one `#define`. |
| GPIO16, GPIO17 | PSRAM bus on this board. Never use. |
| GPIO33 | Not broken out on the AI-Thinker header. Not usable. |

## POWER AND LEVEL-SHIFT WARNING

Read this section before wiring anything. Getting it wrong can
damage the ESP32-CAM or make the link silently fail.

### The 5V to 3.3V problem

The Mega is 5V logic and the ESP32-CAM is 3.3V logic (PROVED,
board specs). The ESP32-CAM pins tolerate about 3.6V maximum. A
5V Mega TX line wired straight into GPIO13 is out of spec and can
damage the pin or the chip. A level shift on the Mega TX line is
REQUIRED, not optional.

### The divider (Mega TX1 to ESP32-CAM RX)

Use a resistive voltage divider: 1.8k from Mega TX1 to the node,
3.3k from the node to ground, node to GPIO13.

- Output voltage: 5V x 3.3k / (1.8k + 3.3k) = 3.24V, about 3.2V
  (COMPUTED). Inside the 3.3V logic range with margin below 3.6V.
- Divider current: 5V / 5.1k = 0.98 mA (COMPUTED). Negligible load
  on the Mega pin.
- Edge speed: the divider resistance seen by the pin capacitance is
  about 1.16k (1.8k in parallel with 3.3k, COMPUTED). With roughly
  10 pF of input capacitance the time constant is about 12 ns
  (COMPUTED), against a bit time of 8.7 us at 115200 baud (COMPUTED,
  1 / 115200). The divider does not distort the signal at this baud.

If the team lacks 1.8k and 3.3k, any pair with the same ratio works:
1k and 2k gives 3.33V (COMPUTED, 5 x 2 / 3). Keep the total between
2k and 10k: below 1k wastes current, above 20k gets noise sensitive.
A proper bidirectional level shifter board is also fine and is the
better choice if one is on hand, but the divider is enough for a
115200 baud one-way line.

### The reverse direction (ESP32-CAM TX to Mega RX1)

Direct wire, no divider. The Mega input-high threshold is 0.6 x 5V
= 3.0V (PROVED, ATmega2560 datasheet). The ESP32-CAM TX high is
about 3.3V, which clears 3.0V with 0.3V of margin (COMPUTED). This
is the standard accepted practice for 3.3V TX into 5V AVR RX. The
margin is thin: if the link is flaky in one direction only, suspect
this margin first and try a proper level shifter.

### Common ground

Both boards and the power supply must share one ground. Without a
common ground the UART voltages have no reference and the link
reads garbage. This is the second most common wiring mistake after
TX to TX.

## Power notes

The ESP32-CAM is hungry and brownout prone. A weak supply is the
most common reason these boards boot-loop or drop Wi-Fi.

- Budget 500 mA peak for the ESP32-CAM while streaming (DESIGN
  planning figure). Typical streaming draw is lower, roughly 160 to
  260 mA, but Wi-Fi transmit bursts spike higher, and the supply
  must cover the spikes, not the average.
- Preferred route: power the ESP32-CAM through its 5V pin from a
  separate stable 5V USB supply (a phone charger or power bank,
  1A or better). The board has an onboard 3.3V regulator (AMS1117,
  dropout about 1V, PROVED, regulator datasheet), so 5V in gives a
  clean 3.3V out. Keep the grounds common with the Mega.
- Do NOT power the board from the FTDI adapter 3.3V pin for normal
  running. A typical FTDI 3.3V rail supplies only about 50 mA
  (PROVED, FT232R datasheet, 3.3V output 50 mA max), far below the
  Wi-Fi peaks. The board may flash fine and then brown out the
  moment Wi-Fi starts. Flashing with FTDI power is usually OK
  because Wi-Fi is off during flashing, but run the demo on the
  separate 5V supply.
- Do NOT assume the Mega 5V pin can feed the camera. The Mega on
  USB has 500 mA total to share between the Mega itself (about
  70 mA), the HC-SR04 (about 15 mA, PROVED, datasheet), and the
  ESP32-CAM peaks. That leaves about 400 mA against a 500 mA peak
  budget (COMPUTED), which is tight. Use the separate supply.
- Brownout fix: put a 470 uF electrolytic capacitor across 5V and
  GND as close to the ESP32-CAM as possible (DESIGN, standard
  practice). Mind the polarity: the stripe is the negative leg.
  This steadies the rail through Wi-Fi transmit bursts.
- If the board boot-loops with brownout messages on the serial
  console, the supply is the first suspect, not the code.

## FTDI programming steps

The ESP32-CAM has no USB port. Flashing needs an FTDI or
USB-to-serial adapter and a GPIO0 jumper wire.

FTDI wiring (flashing only, remove or leave after upload):

```
FTDI adapter                   ESP32-CAM (AI-Thinker)
+--------------+               +----------------------+
| TX o----------------------->o U0R (GPIO3)           |
| RX o<-----------------------o U0T (GPIO1)           |
| GND o----------------------->o GND                  |
|                              | 5V o-- separate 5V --|
+--------------+               +----------------------+

GPIO0 o-- jumper wire --o GND   (flash mode only, remove after upload)
```

Steps:

1. Set the FTDI adapter to 3.3V logic if it has a voltage switch.
   A 5V-logic FTDI TX into the ESP32-CAM RX is out of spec, same
   5V to 3.3V problem as the Mega link. Power the board from the
   separate 5V supply, not from the FTDI pin, with grounds common.
2. Wire FTDI TX to ESP32-CAM U0R (GPIO3), FTDI RX to U0T (GPIO1),
   GND to GND. TX and RX cross over, as always.
3. Connect GPIO0 to GND with a jumper wire. This is flash mode.
4. Press the RESET button (or power cycle the board). The board is
   now in download mode.
5. In the Arduino IDE, select board "AI Thinker ESP32-CAM" and the
   FTDI serial port. Upload the sketch.
6. When the upload finishes, REMOVE the GPIO0 jumper, then press
   RESET again. This step is easy to forget and it matters: GPIO0
   is the camera clock (XCLK) during normal running, and a GPIO0 to
   GND jumper left in place holds the board in download mode and
   stops the camera. If the board will not boot or the camera fails
   after a good upload, check this jumper first.
7. Open the Serial Monitor at 115200 baud and confirm the boot
   messages: UART2 line, camera status, AP address 192.168.4.1.
   Also watch for the single flash-LED blink at boot, which means
   the sketch runs even with no serial monitor attached.

If the upload fails with a sync error ("Failed to connect to
ESP32"), check: GPIO0 jumper really to GND, RESET pressed after
the jumper went on, TX/RX not swapped, correct serial port, and
the board powered. Some FTDI adapters need the jumper on before
power is applied, not after.

## Arduino IDE setup (MacBook)

1. Install the ESP32 board package: Arduino IDE, Settings, add
   this Board Manager URL:
   `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
   Then Boards Manager, install "esp32" by Espressif.
2. Select board "AI Thinker ESP32-CAM".
3. Partition Scheme: "Huge APP (3MB No OTA/1MB SPIFFS)" (DESIGN
   recommendation). The sketch needs no OTA and no SPIFFS, and the
   large app partition leaves headroom for the camera + Wi-Fi code.
4. Upload Speed: 115200.
5. Set the AP password once (see "Setting the AP password" below).
   The build stops without it.
6. Open `esp32cam/esp32cam.ino` (the inner folder) and upload per
   the FTDI steps above.

No extra libraries are needed. The sketch uses only the ESP32 core
and its bundled esp_camera driver.

## Setting the AP password

The password is not in the repo. Each checkout sets its own:

```
cd firmware/esp32cam/esp32cam
cp wifi_secrets.example.h wifi_secrets.h
```

Open `wifi_secrets.h` and put a password of 8 to 63 characters
(PROVED, WPA2 passphrase length) between the quotes. Use a random
one: nothing built from the project name, the tagline, or a
teammate's name. Git ignores that file. Share the password with the
team in person, never in a commit, a PR, an issue, or a doc. Do not
commit a compiled sketch either: the binary holds the password in
plain text.

The password that was in this repo before Sun Nov 15, 2026 is
retired. It is still in git history, so treat it as public and never
use it again. A board flashed with `esp32cam.ino` from any commit or
branch that still has it (PR #45 head `778ded5` included) accepts
that password until it is flashed again with a new one.

Host check, no board, run from the repo root:

```
python firmware/esp32cam/test_wifi_secret.py
```

## Joining the AP

The phones and the laptop join the robot network, not venue Wi-Fi.

- SSID: `BiteCountAuto`
- Password: the one in your local `esp32cam/wifi_secrets.h` (WPA2,
  length as set there). It is not in the repo; see "Setting the AP
  password" above.
- AP address: `http://192.168.4.1/` (PROVED, ESP32 softAP default,
  pinned explicitly in the sketch)
- Phones get addresses automatically by DHCP (192.168.4.2 and up).

Expect a "no internet" warning. The AP has no internet behind it,
so iOS shows "No Internet Connection" and Android shows
"Connected, no internet". That is normal. Tap to stay connected:
on iOS choose the stay connected option when prompted, on Android
tap "Stay connected" or "Keep Wi-Fi connection". If a phone keeps
dropping the AP for cellular, turn off Wi-Fi Assist (iOS:
Settings, Cellular, Wi-Fi Assist off) or turn off cellular data
temporarily during the demo. While on the AP the phones have no
internet, so the phone app must use local addresses only.

Capacity: the AP allows 8 clients (DESIGN). The fleet is 2 iPhones
+ 1 laptop, so there is headroom for a judge phone or a second
laptop.

## Endpoints

All on port 80, all on `http://192.168.4.1/`.

| Endpoint | What it returns |
|---|---|
| `GET /` | Status page: AP name, uptime, connected clients, camera status, last sonar reading, links. Refreshes every 2 s. |
| `GET /stream` | Live MJPEG stream, 10 fps, SVGA 800x600 with PSRAM (QVGA 320x240 without). Max 2 simultaneous viewers (DESIGN); a third gets 503. Open it in a browser or an `<img>` tag. |
| `GET /api/sonar` | Latest sonar reading, last 20 readings, last heartbeat, stats. Same shape as the Mac bridge, CORS open. |

`GET /api/sonar` response shape:

```json
{"latest": {"type": "sonar", "t_ms": 123450, "distance_cm": 132.5, "valid": true},
 "history": [ ... up to 20 readings, oldest to newest ... ],
 "heartbeat": {"type": "heartbeat", "t_ms": 123000, "uptime_s": 123, "readings": 1230, "valid_readings": 1180},
 "stats": {"lines": 1353, "sonar_lines": 1230, "heartbeats": 123, "uart_overflows": 0, "last_line_age_ms": 45, "heartbeat_age_ms": 210, "link_ok": true},
 "camera_ok": true, "frames_served": 421, "uptime_s": 123, "ap_clients": 3}
```

Rules, same as the Mac bridge: `distance_cm` is null when `valid`
is false, never zero and never stale. `link_ok` is false when no
sonar line has arrived for 2 s (DESIGN). A heartbeat older than
2 s means the Mega link is down even if the HTTP server answers.

## Mega side: Serial1 mirror (built in)

The Mega sketch `../arduino/mega_sonar/mega_sonar.ino` already
mirrors every sonar line and heartbeat to Serial1 (TX1 pin 18) at
115200 baud, in addition to USB Serial. No patch is needed; upload
that sketch as is:

```bash
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli board list
arduino-cli upload -p <port from board list> --fqbn arduino:avr:mega firmware/arduino/mega_sonar
```

The native check
`firmware/arduino/tests/serial1_mirror_check.cpp` confirms USB and
Serial1 carry identical lines with stub serial ports. It proves
nothing about the wire: the link is UNTESTED on hardware.

What NOT to do: do not switch output to Serial1 only (deleting the
USB prints). That kills the Serial Monitor and the Mac bridge
fallback in one move. Mirror to both.

After uploading, verify BOTH outputs: the USB Serial
Monitor at 115200 still shows JSON lines, AND `GET /api/sonar`
shows the same readings. If only USB works, check the Mega TX1
wiring, the divider, and the common ground. If only the ESP32-CAM
works, the USB cable or port is the suspect.

## Numbers and labels

- AP IP 192.168.4.1: PROVED, ESP32 softAP default, pinned by code.
- AP SSID, password, channel 1, max 8 clients: DESIGN.
- UART 115200 baud, 8N1, Mega Serial1 pins 18/19: DESIGN for the
  baud, PROVED for the pins (Mega specs).
- ESP32-CAM UART2 RX GPIO13, TX GPIO15: DESIGN, see pin table.
- Camera pins (PWDN 32, XCLK 0, SIOD 26, SIOC 27, data 5/18/19/
  21/36/39/34/35, VSYNC 25, HREF 23, PCLK 22): PROVED,
  esp32-camera AI-Thinker board config.
- Flash LED GPIO4: PROVED, AI-Thinker board.
- Mega logic 5V, ESP32-CAM logic 3.3V, ESP32-CAM pin max about
  3.6V: PROVED, board specs.
- Divider 1.8k/3.3k to 3.24V, divider current 0.98 mA, bit time
  8.7 us, divider time constant about 12 ns: COMPUTED, see above.
- Mega input-high threshold 3.0V (0.6 x 5V): PROVED, ATmega2560
  datasheet. ESP32-CAM TX high 3.3V clears it by 0.3V: COMPUTED.
- FTDI 3.3V rail about 50 mA max: PROVED, FT232R datasheet.
- AMS1117 dropout about 1V: PROVED, regulator datasheet.
- ESP32-CAM peak budget 500 mA, typical streaming 160 to 260 mA:
  DESIGN planning figure.
- Stream 10 fps, max 2 viewers, SVGA with PSRAM else QVGA, JPEG
  quality 10/12: DESIGN.
- Sonar history 20 readings, line buffer 160 chars, RX buffer
  1024 bytes, link timeout 2 s: DESIGN.
- HC-SR04 range, angle, resolution, distance formula: PROVED,
  datasheet, see `../arduino/README.md`.

## Troubleshooting

| Symptom | First checks |
|---|---|
| Board boot-loops, brownout messages | Power supply. Use the separate 5V supply, add the 470 uF cap, check the USB cable. |
| Upload fails, sync error | GPIO0 jumper to GND before reset, TX/RX crossed, right port, board powered. |
| Board will not boot after a good upload | GPIO0 jumper still on. Remove it and reset. |
| No AP visible | Board powered? Sketch uploaded? Check the serial console at 115200. |
| AP up, `/api/sonar` shows no lines | Current `mega_sonar` sketch uploaded? Mega TX1 to GPIO13 through the divider, common ground, Mega powered and pinging (check USB Serial Monitor). |
| Sonar lines garbled | Baud mismatch (both must be 115200), divider values, loose ground wire. |
| Stream works but sonar stops | A stalled stream client can delay the loop; the UART buffer covers about 1.4 s. Close extra viewers (max 2). |
| Camera FAILED on the status page | GPIO0 jumper left on is the prime suspect. Then check the camera ribbon seating and try a lower frame size. The sonar API still works. |
| Phone keeps leaving the AP | Normal no-internet behavior. Stay connected when prompted, turn off Wi-Fi Assist or cellular data during the demo. |
| Image upside down | Uncomment the `set_vflip` lines in `initCamera()` and re-upload. |

## What this module never claims

- Never that the sonar is fused into navigation. It is logged,
  displayed, and served. Fusion is a stretch, see
  `../arduino/FUSION.md`.
- Never that the camera stream replaces the phone camera. It is a
  second eye, for when the phone camera degrades.
- Never that the AP reaches far. It is a short-range demo network
  for the cart, the phones, and the laptop.
- Never a measurement that has not been logged. The log is the
  evidence; the console line is not.
- Never that any of this has run on hardware. It has not, until
  TEST.md says so.

## In-person checklist (Saturday)

- [ ] FTDI or USB-to-serial adapter in hand, 3.3V logic setting.
- [ ] GPIO0 jumper wire.
- [ ] Separate stable 5V supply for the ESP32-CAM (charger or
      power bank, 1A or better) plus a USB cable for it.
- [ ] Divider resistors: 1.8k and 3.3k (or 1k and 2k).
- [ ] 470 uF electrolytic capacitor for the 5V rail (recommended).
- [ ] `firmware/arduino/mega_sonar` (Serial1 mirror built in) uploaded.
- [ ] Both phones join `BiteCountAuto` and stay connected.
- [ ] TEST.md filled in: AP, stream, sonar vs tape measure.
