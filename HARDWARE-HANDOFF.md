# Hardware and phone handoff

Branch: `main`, the sole shared branch. Earlier handoff branches were retired
after their commits were verified in main. Root owns reviewed integration and
QA; remote commit and CI observations are in TRUTH.md.

Software: Aneesh Jonnala (Technical Lead) and Aritro Bhattacharjee
(Domain Lead), filter/gate/eval. Embedded and hardware: Aarush Laddha
and Ansh Codavalli (changed 2026-11-14).
Coordinate shared serial and phone/laptop contracts before editing.
The newest team decisions are in TRUTH.md.

New deadlines (DESIGN): Sunday 11:00am internal submit, Sunday 12:00pm
iKompete (title, leads, problem, approach, plus 2-minute unlisted
video), Sunday 1:00pm showcase (5-minute talk, 2-minute video, 3-minute
QA). The original done-at-noon schedule is superseded.

## Start here

```sh
git fetch origin
git switch main
git pull --ff-only
```

The reviewed consolidation has landed. Check TRUTH.md for
the observed remote main and CI status. Preserve your own uncommitted work. Do not reset or
force-push. Keep module ownership: own phone, firmware, wiring, and
print changes on hardware; coordinate shared protocol changes with the
software owner before editing contracts.

Read TRUTH.md, AGENTS.md, WORKING_TODO.md, then the module README you need.
The required primary evaluation dataset is CitrusFarm, as clarified in
[the supplied organizer reply](docs/evidence/organizer-clarification.png).
Live hardware is allowed. NCSA access is possible but unverified and
unused. All code event provenance must be verified; no eligibility
certification is claimed.

## Phones

Open `apps/ios/PocketNav.xcodeproj` in Xcode. Connect the phone with a
data USB cable, unlock it, handle Trust/Developer Mode prompts, select
your own signing team and the physical device, then Run.

- DESIGN primary target: iPhone 16 Pro. Actual current testing uses
  Aritro's iPhone 17 Pro Max. Passing on that device is not proof of
  physical behavior on the target phone.
- The second phone is reported as iPhone 17 Pro; verify identity and model
  on-device. Both devices can have LiDAR, so explicit complementary roles
  (cart brain vs fixed anchor) are required. Do not infer role from LiDAR.
- Select Brain on the cart phone and Anchor on the fixed phone. Explicit
  role selection and runtime capability checks passed independent native
  checks and build review. OpenRover is signed/installed on the current test
  phone, and local text generation has actual device evidence. Two-phone
  UWB operation remains UNTESTED.
- Training runs on the Mac; phones capture inputs and test the app.
- Existing receiver staging is `ws://10.195.87.213:8765` and UWB relay
  `http://10.195.87.213:8766` on Aritro's current LAN. These addresses
  are session-specific physical connections and remain unverified. Both
  phones must actually reach the laptop.
- The web app is staged at `https://10.195.87.213:8443/`. Handle the
  development certificate trust prompt on the phone yourself. Phone
  microphone access remains unverified until tested.

DESIGN service ports: receiver 8765, relay 8766, sonar bridge 8002.
OpenRover now includes the optional raw audio bench and separate acoustic
diagnostic. Physical capture/range are UNTESTED; its classifier always abstains.
The local text model generated a SYNTHETIC response on the current handset.
DESIGN pair: iPhone 16 Pro Brain plus regular iPhone 17 Anchor. Follow
[phone pairing](docs/verification/PHONE-PAIRING.md) and
[model handoff](docs/verification/LOCAL-MODEL.md). No on-phone training is claimed.

## Arduino and ESP32-CAM

Hardware immediate priority: Mega decision LEDs driven from laptop
(TREAT / HOLD / STOP), boot HOLD and watchdog HOLD fail-safe. Serial
contract and live verification are PENDING and not yet implemented.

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
