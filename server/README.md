# server/

Demo laptop servers. All three run on the laptop; the phones join
the same network (the ESP32-CAM access point BiteCountAuto when it
is up, otherwise venue Wi-Fi or a phone hotspot).

## Layout

- `app/`: BiteCount mobile web app server (port 8000, HTTPS,
  self-signed cert; see `app/README.md` for the iPhone cert trust
  steps). Serves the Listen, Map, and Decide tabs plus the 3D map.
  `app/map3d` is a repo-relative symlink to `../../web/map3d`,
  preserving the layout the app server expects (macOS and Linux
  checkouts; on Windows Git needs `core.symlinks=true`, otherwise
  the link is a text file and the map 404s).
- `dispatch/`: dispatch server (port 8001, plain HTTP). Turns
  hotspots into robot tasks ordered by pest pressure, runs the task
  state machine, logs every event to a ledger. See
  `dispatch/DISPATCH-CONTRACT.md` for the API.
- `integration-bridge/`: the bridge that adapts map3d hotspots to
  the dispatch schema, drives the pocketnav Navigator replay from
  dispatch outbox tasks, and runs the end to end verification
  (`run_e2e.sh`, 25 checks on DEMO hotspots with SYNTHETIC poses and
  SYNTHETIC inhibit input; a software replay, not a live filter or
  hardware result). `e2e-report.json` is the old 28 check run record
  from the build workspace, kept as history; the runner no longer
  writes there.

## CUT from the entry: dispatch Orders and Savings UI

The dispatch Orders cards and Savings tab are CUT from the entry.
The queue and the treatment ledger are the output, not order cards.
The frontend for them is removed: `dispatch/dispatch.html` shows only
Queue, Activity (SIMULATED mission status plus a manual SYNTHETIC
inhibit), and a read-only Ledger of `/api/ledger`, with no purchase,
quote, price, or savings controls. The legacy backend is retained
unchanged: `dispatch_server.py` still serves the orders, savings,
and products endpoints and still carries product fields on tasks,
because the queue and the ledger share the server; nothing in the
UI calls or shows them. The UI states that dispatch and arrival do
not authorize treatment; a separate localization gate is required.
Regression check: `../../.venv/bin/python test_dispatch_ui.py` from
`dispatch/` (scratch copy, free port, throwaway headless Chrome
profile). See `docs/BUILD-PLAN.md` (cut list) and
`docs/INTEGRATION.md` (gap G4).

## Integration bridge: rewired to this repo

`integration-bridge/bridge.py` and `run_e2e.sh` resolve paths from
their own location (`web/map3d/`, `server/dispatch/`,
`python/pocketnav/`) and run from any working directory with the
repo root `.venv` (or a caller-set `PYTHON`). The cut pocketguard
`Governor` is no longer imported: the inhibit leg posts SYNTHETIC
on/off input straight to the dispatch `/api/safety/inhibit` API.
The run covers the queue, arrival, inhibit pause and resume,
completion, and the treatment ledger. Orders and savings are CUT
and no longer asserted.

`run_e2e.sh` copies `server/dispatch` into a fresh `mktemp -d`
scratch dir, runs that copy on a free local port, and removes only
that scratch dir on exit, interrupt, or failure, so the real
dispatch `state.json`, `ledger.jsonl`, and outbox are untouched.
Outputs go to the scratch dir unless `E2E_OUT_DIR` is set.
Regression check: `../../.venv/bin/python test_run_e2e.py` from
`integration-bridge/`.

## Ports

| Service | Port | Notes |
|---|---|---|
| app server | 8000 | HTTPS, self-signed cert |
| dispatch server | 8001 | plain HTTP |
| sonar bridge fallback (Mac) | 8002 | `firmware/arduino/bridge.py` |
| wingbeat inference sidecar | 8003 | DESIGN; `python/wingbeat/sidecar.py`, localhost only, `WINGBEAT_SIDECAR_PORT` overrides |
| UWB token relay | 8766 | `python/push/uwb/token_relay.py` |
