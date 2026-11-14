# Local tools: running AgHacks on a Mac

How to run BiteCount Auto on the team Mac. AGENTS.md holds the rules
and the full test matrix; this file holds the Mac specifics. Every
command runs from the repo root as pasted. No em dashes in this
file, by team rule.

## Where work lives

The repo is the shared ground truth, never a DM'd zip. The Mac
checkout is `~/Downloads/Agriculture hackathon` (the path has a
space: quote it in scripts). Pull before a session, work on a
feature branch, open a PR. No direct pushes to `main`.

## Setup

```bash
bash setup.sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

`setup.sh` reports missing system tools (Xcode command line tools,
Arduino CLI, Python, node, ffmpeg, git). One root `.venv` serves
every Python module, including wingbeat (torch, librosa, resampy)
and the CitrusFarm converter (rosbags). On Fri Nov 13 the root
`.venv` had rosbags 0.11.9 and resampy 0.4.3 installed and
`pip check` reported no broken requirements. `ffmpeg` must be on
PATH for the map ingest check (m4a decode).
Do not create per-module venvs. Do not use `scripts/check_stack.py`
as a dependency check; see AGENTS.md.

## Local coding tools

Status checked on the Mac, Fri Nov 13 (DESIGN for planning, not a
guarantee):

| Tool | Status | Use |
|---|---|---|
| Claude Code | Responds locally; authors source | Implementation in bounded lanes |
| agy | Model listing works; headless command permission needs a scope grant | Interactive use only until the scope is granted |
| OpenCode | Installed; no configured models | Not usable until a provider is configured and responds |
| Cursor | Installed; the user can use it | Interactive editing (Swift, sketches, front end) |
| OmniRoute | Routing layer, if configured | Changes which model answers, not the rules |

No plan may assume a paid API. An installed CLI or a listed model
name is not evidence of free access or quota. Confirm with a real
call first. Workflow: implement
with a local tool that responds, review with a different agent,
fall back to root or Muse only when local tools are demonstrably
unavailable. Never paste credentials into a model chat. Do not add
global installs, global hooks, or global config from this repo;
`CLAUDE.md` and `.cursor/rules/bitecount.mdc` are thin pointers to
AGENTS.md.

## iOS (Mac only)

The canonical project is `apps/ios/PocketNav.xcodeproj`; the UWB
Swift sources are linked into the target. Root records the build
result in `docs/verification/SETUP-STATUS.md`. Unsigned compile
check:

```bash
xcodebuild -project apps/ios/PocketNav.xcodeproj -scheme PocketNav -destination 'generic/platform=iOS' -derivedDataPath /private/tmp/bitecount-ios-derived CODE_SIGNING_ALLOWED=NO build
```

An unsigned build proves compilation only. Installing on the iPhone
16 Pro needs signing in Xcode with a team account; on-phone UWB and
acoustic ranging need both phones. Those are separate gates. Read
the first compiler error only, fix it, rebuild; `apps/ios/BUILD.md`
lists the least certain API names.

Pose receiver self-test, trust-boundary tests, and live receiver
(port 8765):

```bash
(cd apps/ios && ../../.venv/bin/python receiver.py --selftest)
(cd apps/ios && ../../.venv/bin/python -m unittest test_receiver_trust -v)
(cd apps/ios && ../../.venv/bin/python receiver.py --port 8765)
```

UWB token relay (port 8766), which both phones must reach before
the UWB test:

```bash
(cd python/push && ../../.venv/bin/python uwb/token_relay.py --selftest)
(cd python/push && ../../.venv/bin/python uwb/token_relay.py --port 8766)
```

The receiver and the relay are different services on different
ports; do not point a phone at one expecting the other.

## Arduino CLI (Mac only)

```bash
arduino-cli core update-index
arduino-cli core install arduino:avr
arduino-cli core install esp32:esp32
arduino-cli compile --fqbn arduino:avr:mega firmware/arduino/mega_sonar
arduino-cli compile --fqbn esp32:esp32:esp32cam firmware/esp32cam/esp32cam
arduino-cli board list
```

~~On Fri Nov 13 the esp32 core was installed and the AVR core was
not.~~ Struck Fri Nov 13: `arduino-cli core list` now reports
`arduino:avr` 1.8.8 and `esp32:esp32` 3.3.11. These are runtime
prerequisites only. `firmware/arduino/mega_sonar/mega_sonar.ino` is
the canonical sketch path; the Mega compile result is recorded in
`docs/verification/SETUP-STATUS.md`. Neither is a hardware result.
Upload only to the port `board list` shows, for example:

```bash
arduino-cli upload -p /dev/cu.usbserial-XXXX --fqbn arduino:avr:mega firmware/arduino/mega_sonar
```

`XXXX` is a placeholder; copy the real port. Serial Monitor at
115200 should show one JSON line per 100 ms plus a heartbeat. No
board listed: CH340 driver, data cable, another USB port.

ESP32-CAM upload needs a 3.3 V FTDI adapter: GPIO0 to GND, reset,
upload, remove the jumper, reset. No adapter means the ESP32-CAM is
cut and the Mac sonar bridge (port 8002) is the fallback. The Mega
is 5 V logic and the ESP32-CAM is 3.3 V: put a divider or level
shifter on Mega TX before powering either board. Hardware stays
UNTESTED until a physical check is observed.

## Servers (DESIGN ports)

Each in its own terminal, from the repo root:

```bash
(cd server/app && ../../.venv/bin/python server.py --https --port 8000)
(cd server/dispatch && ../../.venv/bin/python dispatch_server.py --demo --port 8001)
.venv/bin/python firmware/arduino/bridge.py --http-port 8002 --simulate
.venv/bin/python python/wingbeat/sidecar.py --port 8003 --ensemble python/wingbeat/out
bash server/app/run_with_models.sh --https
```

The last line starts the app plus the wingbeat sidecar together.
For the sonar bridge, `--port` is the serial device and
`--http-port` is HTTP; drop `--simulate` and pass `--port` with the
real device when the Mega is attached.

iPhone mic: Safari only allows `getUserMedia` over HTTPS. `--https`
generates a self-signed cert for localhost and the LAN IP; each
phone must open `https://<LAN-IP>:8000`, accept the warning, and
enable full trust for the cert (steps in `server/app/README.md`).
Handset mic capture is not yet verified. Venue Wi-Fi may isolate
clients; fall back to the ESP32-CAM AP or a phone hotspot.

## Map ingest

```bash
(cd web/map3d && ../../.venv/bin/python ingest.py)
```

Drop survey media into `web/map3d/incoming/` first (never
committed). Options: `--pair-window 900`, `--no-count`,
`--origin 40.11038,-88.235456`, `--incoming DIR --out hotspots.json`.
That default origin is an arbitrary demo frame, not the venue; do
not describe it as the venue. The verified OSM address centroid is
`40.0889119,-88.2393319` (Nominatim, way 138383881), used by the
SYNTHETIC simulation in `web/sim/`. Changing the map origin is a
coordinate contract change for the map lane, not a doc edit.

Self-contained check (generates SYNTHETIC jar audio, needs
`ffmpeg`):

```bash
(cd web/map3d && ../../.venv/bin/python tests/test_ingest.py)
```
Re-run Sunday morning: the pocketnav loader refuses a
`hotspots.json` older than 24 hours. Chat apps strip photo GPS;
AirDrop keeps it.

## 3D prints

OpenSCAD sources and STLs live in `hardware/prints/`; slice and
print per `hardware/prints/PRINT-LIST.md`. No code drives the
printers.

## Troubleshooting

- A Python suite fails after a pull: run it with the root `.venv`
  exactly as AGENTS.md shows, then rerun `pip install -r
  requirements.txt` and `pip check`.
- ESP32-CAM will not boot after upload: the GPIO0 jumper is still
  on.
- Port already in use: find the owner with `lsof -nP -iTCP:8000
  -sTCP:LISTEN` (change the port) and stop only a process you
  started.
