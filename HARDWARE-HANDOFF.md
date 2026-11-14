# Hardware and phone handoff

Branch: `hardware/phone-arduino`. This is a shared work-in-progress
checkpoint, not a release or proof of physical performance.
Software work continues on `software/bitecount`.

## Start here

```sh
git fetch origin
git switch --track origin/hardware/phone-arduino
```

If the local branch already exists, switch to it and use `git pull --ff-only`.
Preserve your own uncommitted work. Do not reset or force-push shared branches.
Own phone, firmware, wiring, and print changes on this branch. Coordinate
shared protocol changes with the software owner before editing contracts.

Read AGENTS.md, TRUTH.md, WORKING_TODO.md, then the module README you need.
The required primary evaluation dataset is CitrusFarm, as clarified in
[the supplied organizer reply](docs/evidence/organizer-clarification.png).
Live hardware may be shown. NCSA/GPU access has not been established.

## Phones

Open `apps/ios/PocketNav.xcodeproj` in Xcode. Connect the phone with a
data USB cable, unlock it, handle Trust/Developer Mode prompts, select
your own signing team and the physical device, then Run.

- DESIGN primary target: iPhone 16 Pro. Actual current testing uses
  Aritro's iPhone 17 Pro Max. Passing on that device is not proof of
  physical behavior on the target phone.
- The second phone is reported as iPhone 17 Pro. Apple lists LiDAR on
  the Pro models; base iPhone 17 lacks it. Verify the model on-device.
- At this checkpoint the previously compiled app chooses the UWB role
  from LiDAR capability. Two Pro phones can both choose `brain`.
  An explicit cart/anchor role picker is the immediate pending fix.
  Pull the follow-up before the two-Pro UWB test; one-phone logging and
  receiver checks can be exercised now.
- Existing receiver staging is `ws://10.195.87.213:8765` and UWB relay
  `http://10.195.87.213:8766` on Aritro's current LAN. These addresses
  are session-specific. Both phones must actually reach the laptop.
- The web app is staged at `https://10.195.87.213:8443/`. Handle the
  development certificate trust prompt on the phone yourself. Phone
  microphone access remains unverified until tested.

DESIGN service ports: receiver 8765, relay 8766, sonar bridge 8002.
The optional phone audio bench is still being added; no phone training
or uncalibrated acoustic range is claimed. Training runs on the Mac.

## Arduino and ESP32-CAM

```sh
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli compile --fqbn esp32:esp32:esp32cam firmware/esp32cam/esp32cam
```

Both targets compile on this Mac. Serial1 mirroring has a native
SYNTHETIC check in `firmware/arduino/tests/serial1_mirror_check.cpp`.
This does not prove the real UART link or sensor accuracy.

Follow `firmware/arduino/README.md` and `TEST.md` for wiring and the
tape test. Mega TX is a different logic voltage from the ESP32-CAM RX;
use the documented level shifting. Confirm the FTDI adapter before
planning an ESP32-CAM upload. No board has been uploaded by this agent.

Mac fallback, explicitly simulated until a serial device is selected:

```sh
.venv/bin/python firmware/arduino/bridge.py --simulate --http-port 8002
```

The bridge's `--port` means serial device; `--http-port` means HTTP.
Current staged sonar readings are SYNTHETIC, not real hardware.

## Report back

Record actual device/model and OS, app commit, phone roles, signing/install
result, receiver records, missing permissions, UWB behavior, sonar tape
measurements, and adapter/wiring status. Put measured claims in TRUTH.md
with evidence and labels. Keep raw recordings/logs out of Git.

Do not merge while a required check is red or a critical finding remains.
