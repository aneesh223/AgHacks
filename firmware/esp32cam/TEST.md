# ESP32-CAM bring-up protocol (Saturday)

BiteCount Auto, Automation Challenge 1 (localization). Precision and
Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026. Finals Sun
Nov 15, 1pm CT.

UNTESTED ON HARDWARE: nothing in this module has run on the real
ESP32-CAM or the real Mega yet. This file is the protocol that
changes that. Fill in the table as you go; a test is done only when
its row has a number in it.

## Order of tests

Do them in order. Each step assumes the one before it passed. If a
step fails, stop and fix it; later steps will not pass on top of a
failed earlier step.

### 1. Flash the ESP32-CAM

Wire the FTDI adapter per README.md, GPIO0 jumper to GND, reset,
upload `esp32cam/esp32cam.ino`. Remove the GPIO0 jumper, reset
again. Open the Serial Monitor at 115200 baud.

Pass: boot messages appear (UART2 line, camera status, AP address
192.168.4.1) and the flash LED blinks once at boot.

### 2. AP join

From each phone and the laptop, join SSID `BiteCountAuto` with
the password from your local `wifi_secrets.h`. Expect the no-internet warning; stay
connected. Open `http://192.168.4.1/` in a browser.

Pass: the status page loads on all three devices and shows the
client count going up as each joins.

### 3. Camera stream

Open `http://192.168.4.1/stream` on one phone. Point the camera at
something with detail and move it slowly.

Pass: a live MJPEG image, roughly 10 fps, no long freezes. Note the
actual frame size shown on the status page (SVGA or QVGA).

### 4. Mega Serial1 mirror and sonar link

Upload `firmware/arduino/mega_sonar` (it already mirrors to Serial1)
to the Mega, wire Mega TX1 through the divider to GPIO13,
Mega RX1 to GPIO15, common ground. Power both boards.

Pass: USB Serial Monitor still shows JSON lines AND
`http://192.168.4.1/api/sonar` shows the same readings with
`link_ok` true and `last_line_age_ms` under 200 ms.

### 5. Sonar vs tape measure

Point the cart sensor at a flat wall. Measure the true distance
with a tape measure. Compare with the `distance_cm` from
`/api/sonar` and from the status page. Repeat at 0.5, 1, 2, and
3 m. Log every reading.

Pass: readings within 2 cm of the tape at 0.5 to 2 m, within 5 cm
at 3 m. If a reading is off, check the sensor angle (straight at
the wall) and the surface (hard and flat).

### 6. Moving cart

Push the cart slowly toward the wall from 3 m to 0.5 m while
watching `/api/sonar` on a phone.

Pass: readings track the approach smoothly, no long stale gaps,
`valid` stays true until the wall is closer than 2 cm.

### 7. Endurance

Leave the AP, stream, and sonar running for 15 minutes with both
phones connected. Watch for brownout reboots on the serial console
and for the AP dropping clients.

Pass: no reboot, no AP drop, `link_ok` stays true, uptime on the
status page keeps counting.

### 8. Fallback check

With the ESP32-CAM still running, confirm the Mac bridge still
works: Mac joins `BiteCountAuto`, `bridge.py` serves port 8002,
phone opens the Mac API. This proves the fallback is real before
it is needed.

Pass: both APIs answer at once (ESP32-CAM port 80, Mac port 8002).

## Results table

| Test | Result | Notes (numbers, not vibes) |
|---|---|---|
| 1. Flash + boot messages | | |
| 2. AP join, 3 devices | | Client count shown: |
| 3. Stream, fps + frame size | | Frame size: , fps (by eye): |
| 4. Sonar link, link_ok | | last_line_age_ms: |
| 5. Tape 0.5 m | | Tape: , sonar: |
| 5. Tape 1 m | | Tape: , sonar: |
| 5. Tape 2 m | | Tape: , sonar: |
| 5. Tape 3 m | | Tape: , sonar: |
| 6. Moving cart | | |
| 7. Endurance 15 min | | Reboots: , drops: |
| 8. Mac bridge fallback | | Mac AP address: |

## If the ESP32-CAM fails completely

Fall back to the Mac bridge and do not burn Saturday on the camera
board. The entry does not need the ESP32-CAM to demo: the Mac
bridge serves the same sonar API, and the phones carry the cameras.
Revisit the ESP32-CAM only after the core demo is safe.
