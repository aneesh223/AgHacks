# BiteCount web app

The phone front end for the BiteCount hackathon entry: listen to pests,
count feeding activity, identify wingbeats, map the greenhouse, and
output a spray decision. Mobile-first single-page app, built for iPhone
Safari. No build step, no dependencies.

## Files

- `index.html` - the app shell: Listen, Map, Decide tabs
- `styles.css` - product styling, mobile first
- `app.js` - UI, mic capture, spectrogram, sessions, map, decision card
- `core.js` - pure logic (impulse detector, rates, decisions). Unit tested.
- `api.js` - model client. Tries `/api/*` endpoints, falls back to honest stubs.
- `demo.js` - synthesized demo audio and demo map data (all labeled DEMO)
- `server.py` - backend: static files, live `/api/wingbeat` (forwards to
  the wingbeat sidecar), stub `/api/jar` and `/api/forecast`
- `run_with_models.sh` - starts the wingbeat sidecar plus the app server
- `test_wingbeat_e2e.py` - end-to-end wingbeat test through the HTTP path
- `test.mjs` - Node unit tests for `core.js` (28 tests)
- `MODEL-INTEGRATION.md` - model contracts; wingbeat is LIVE, jar and
  forecaster are still stubs

## Model status (Nov 13, 10pm CT)

Wingbeat species ID is LIVE. The app server forwards
`POST /api/wingbeat` to the inference sidecar at
`python/wingbeat/sidecar.py`, which runs the trained 3-seed ensemble
(6 mosquito species, COMPUTED held-out accuracy 73.90 percent,
n = 3452 test windows). End-to-end test on the 12 held-out demo
clips, through the HTTP path: 7 identified correctly, 5 uncertain
(null, no guess), 0 wrong species. Median latency 1577 ms, max
3010 ms. Top confidence below 0.50 returns null species, never a
guess. Jar and forecaster endpoints are still stubs.

## Run it

### Option A: app plus wingbeat model (recommended)

```bash
bash server/app/run_with_models.sh --https --port 8000   # any working dir
```

This starts the wingbeat sidecar (`python/wingbeat/sidecar.py`,
repo root `.venv`, DESIGN port 8003; 8002 is the sonar bridge)
first (model load plus warmup takes about 24 s), waits until it
answers, then starts the app server. Ctrl-C, a normal app exit, or
a startup failure stops both; only the processes the script started
are stopped. If the sidecar port is already in use the script
refuses instead of reusing whatever is there. Move it with
`WINGBEAT_SIDECAR_PORT`; `server.py` reads the same variable, and
`WINGBEAT_SIDECAR_URL` (if set) must match it. Then open `https://<laptop-LAN-IP>:8000`
on the iPhone. Find the LAN IP with `ipconfig getifaddr en0` on a
Mac or `hostname -I` on Linux.

The sidecar needs ffmpeg for browser audio (webm from Chrome,
mp4 from iPhone Safari). Install it on the demo laptop first
(`brew install ffmpeg` on a Mac). Wav clips work without ffmpeg.

### Option B: app server only (wingbeat falls back to stub)

```bash
cd server/app
../../.venv/bin/python server.py --https --port 8000
```

The app works, but `/api/wingbeat` returns the labeled stub until
the sidecar is running. `/api/health` reports which is live.

### Option B: static only (no model endpoints, stubs only)

```bash
cd server/app
python3 -m http.server 8000
```

The app still fully works: live mic on the laptop, demo mode, file
playback, impulse counting, map, and decision card. Model slots show
STUB until a backend is running.

## iPhone mic: the HTTPS gotcha (read this first)

Browsers only give microphone access on secure contexts. An iPhone
opening `http://192.168.x.x:8000` is NOT a secure context, and mic access
fails silently. You must use HTTPS. `server.py --https` generates a
self-signed cert covering localhost and the laptop's LAN IP.

On the iPhone, first visit:
1. Open `https://<LAN-IP>:8000`. Safari shows a cert warning.
2. Tap Show Details, then "visit this website".
3. Go to Settings, General, About, Certificate Trust Settings, and
   enable full trust for the cert. Reload the page.
4. Tap Start mic and allow microphone access.

If HTTPS fights back, the demo still works: demo mode and file playback
need no mic permission and run over plain HTTP.

## Using the app

Listen tab:
- Start mic: live listening with spectrogram, impulse counter, rate
  with a 95% interval, dominant tone, and activity level. Mic audio is
  requested unprocessed (no echo cancellation, no noise suppression,
  no auto gain): the web equivalent of Wide Spectrum mode. Never use
  Voice Isolation for this app; it distorts the sounds the models need.
- Demo mode: synthesized wingbeat tone, feeding bursts, or a quiet
  control. The audio is labeled SIMULATED; every number shown is a
  real measurement of that audio by the live pipeline.
- Choose audio file: play a real recording through the same pipeline.
- Identify wingbeat: records 2 s and calls `/api/wingbeat`. The live
  model names the species with a confidence, or reports "uncertain,
  re-record" when the top confidence is below 0.50. It never guesses
  a species. If the sidecar is down it shows STUB and reports only
  the measured dominant tone.
- Analyze 10 s clip: calls `/api/jar` for a refined count. Until the
  jar model is connected it shows the in-browser detector count,
  labeled as such.
- Session summary: after Stop, save the measurement to a zone.

Map tab: 8 greenhouse zones. Tap a zone for detail and last-sprayed
date. Load demo map fills example data, labeled DEMO DATA on every
zone. Real measurements say LIVE MEASUREMENT.

Decide tab: per-zone verdict (treat, monitor, low, clear), the product
on hand (you enter it; the audio says where, not what), savings from
skipping clear zones with the formula shown, and the forecast line
when the forecaster is connected.

## Honesty rules enforced by the UI

- Every screen shows a source badge: LIVE MIC, SIMULATED AUDIO,
  RECORDED FILE, or IDLE.
- Demo data is labeled DEMO DATA wherever it appears.
- Rates always show a 95% Poisson interval, never a bare point.
- Species ID shows "awaiting wingbeat model" only when no model is
  connected. With the model live, a low-confidence clip shows
  "uncertain, re-record". Feeding sounds count activity only; they
  cannot name a species (Mankin 2000), and the app never claims
  otherwise.
- Savings are computed from user-entered cost inputs, with the
  formula displayed next to the result.

## Tests

```bash
node test.mjs   # 28 unit tests for the detector, rates, decisions
../../.venv/bin/python test_launch.py   # launcher paths, ports, cleanup, map symlink
../../.venv/bin/python test_wingbeat_e2e.py   # 12 held-out demo clips through /api/wingbeat;
                               # needs the stack running (run_with_models.sh)
```

`test_wingbeat_e2e.py` reads the clips from
`python/wingbeat/demo_clips_10s/`. If any of the 12 is missing it
prints BLOCKED and exits 2 before posting anything: a blocked run is
not an evaluation and reports no accuracy.

`map3d/` here is a repo-relative symlink to `../../web/map3d`, not a
copy. It works on macOS and Linux checkouts; on Windows without Git
`core.symlinks=true` it becomes a text file and `/map3d/map.html`
returns 404.

No headless browser is available in this environment, so the UI itself
was verified by serving the app and checking every asset and endpoint
returns 200, plus the unit tests above. Before the finals, run the
stage checklist below on the actual iPhone.

## Stage checklist (Sunday morning)

1. Charge the phone. Heavy sensing drains fast; bring a charger.
2. Start the stack with `bash server/app/run_with_models.sh --https` on the
   laptop, same Wi-Fi as the phone. Wait for "Wingbeat sidecar
   live" (about 24 s for model load plus warmup). Confirm
   `/api/health` says "wingbeat (model, live)".
3. Open the app on the phone, confirm the LIVE MIC badge appears and
   the spectrogram scrolls when you tap the table.
4. Run each demo scenario once and confirm the counter ticks on the
   feeding demo and stays at zero on the control.
5. Record backup clips: a 30 s jar recording and a wingbeat recording,
   playable from the file picker if the live insects go quiet.
6. If the mic fails on stage, fall back to demo mode or a recorded
   file. Both are labeled honestly and the pipeline is identical.
