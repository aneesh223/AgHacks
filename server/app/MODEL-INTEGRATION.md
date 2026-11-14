# Model integration checklist

What the BiteCount app needs from the wingbeat, jar, and forecaster
agents, and exactly how to plug each model in. The app works today
without any of them (in-browser detector plus honest STUB states).
Each endpoint below turns a STUB slot into a live model result.

Status Nov 13, 10pm CT: the WINGBEAT endpoint is LIVE via the
inference sidecar (see section 1). Jar and forecaster are still
stubs. No app code changes are needed to add them: implement the
endpoint, restart the server, reload the page.

## How the app calls the models

The client (`api.js`) POSTs audio blobs to same-origin endpoints and
expects JSON back. `server.py` already serves the stubs; replace the
stub handler bodies with real model calls. Keep the response shape
below, including `"source": "model"`, or the UI keeps showing STUB.

Timeouts: the client aborts after 15 s. Keep inference under that,
or precompute and cache.

Audio the app sends: `MediaRecorder` output, mime type
`audio/webm` (Chrome/Android) or `audio/mp4` (Safari/iPhone).
Decode with ffmpeg, torchaudio, or librosa on the server side.
Sample rate is whatever the browser captured, usually 48000 Hz.
Resample to the model's expected rate in the handler.

## 1. Wingbeat model (wingbeat agent) - LIVE

Endpoint: `POST /api/wingbeat`
Request: audio blob, 2 second clip of a flying insect.
Response JSON (real response, COMPUTED from a held-out clip):

```json
{
  "source": "model",
  "species": "Anopheles gambiae",
  "speciesCommon": "African malaria mosquito",
  "confidence": 0.9122,
  "dominantFrequencyHz": 236,
  "modelVersion": "wingbeat-v1-ensemble",
  "latencyMs": 593,
  "heldOutAccuracy": 0.739,
  "heldOutN": 3452
}
```

Wiring (done Nov 13, 10pm CT): the app server is stdlib-only, so it
cannot import torch. `server.py` forwards each request to the
inference sidecar at `python/wingbeat/sidecar.py` (localhost:8003,
DESIGN; 8002 is the sonar bridge), which runs under the repo root
`.venv`, loads the 3-seed ensemble once
at startup, and answers `POST /predict`. Shelling out to infer.py
per request was measured and rejected: one run takes about 28 s
wall clock, past the client's 15 s timeout. Start both with
`bash server/app/run_with_models.sh` (sidecar first, app server second). If
the sidecar is down, `/api/wingbeat` returns the labeled stub and
`/api/health` reports "wingbeat (stub, sidecar down)".

Model: 6-class mosquito CNN, trained on real HumBugDB data
(Kiskin et al., NeurIPS 2021), grouped split by recording.
COMPUTED held-out accuracy: 73.90 percent ensemble (macro F1
72.58 percent), n = 3452 test windows. Never claim above 73.90
percent. Label set: Aedes aegypti, Anopheles arabiensis,
Anopheles funestus, Anopheles gambiae, Culex pipiens complex,
Culex quinquefasciatus. Mosquitoes only; the model does not
identify crop pests.

Rules:
- `species` must be a scientific name the model actually predicts.
  Do not report a species outside the trained label set.
- `confidence` is the model's softmax probability, 0 to 1. It is
  NOT a calibrated probability.
- If the top confidence is below 0.50, the endpoint returns
  `species: null` with a message, never a guess. The UI shows
  "Species: uncertain, re-record". The UI handles null cleanly.
- `dominantFrequencyHz` is the measured fundamental (median
  per-window FFT peak, 200 to 1000 Hz, stability-checked), or
  null when no stable tone exists.

End-to-end test (COMPUTED, `python3 test_wingbeat_e2e.py`, through
the HTTP path on all 12 held-out demo clips in
`python/wingbeat/demo_clips_10s/`): 7 identified correctly,
5 uncertain (null, no guess), 0 wrong species. Median end-to-end
latency 1577 ms, max 3010 ms, client timeout 15000 ms. Webm
browser audio, empty body, and garbage bytes all return honest
nulls. Sidecar startup is about 24 s including a warmup inference
(the first cold inference took 16.3 s before warmup was added).

Checklist:
- [x] Train or load the wingbeat classifier (Wingbeats / HumbugDB data in `python/wingbeat/data/`)
- [x] Report held-out accuracy per species, and the label set, in the response or a model card
- [x] Implement the `/api/wingbeat` handler in `server.py`
- [x] Test with a real 2 s mosquito clip from the phone, end to end (tested with 10 s held-out clips plus webm browser audio through the HTTP path; a live phone recording still needs a stage check)
- [x] Confirm latency under 15 s (median 1577 ms, max 3010 ms)

## 2. Jar model (jar agent)

Endpoint: `POST /api/jar`
Request: audio blob, 10 second clip from a grain jar.
Response JSON:

```json
{
  "source": "model",
  "impulses": 42,
  "impulsesPerMinute": 25.2,
  "ciLow": 17.6,
  "ciHigh": 32.8,
  "modelVersion": "jar-v1",
  "latencyMs": 410
}
```

Rules:
- This endpoint refines the count; it does NOT name a species.
  Feeding sounds count activity only (Mankin 2000). Never add a
  species field to this response.
- `ciLow` and `ciHigh` are the 95% interval for the rate. If the
  model cannot produce one, return null for both and the UI shows
  the rate without an interval.
- The app already counts impulses in the browser with an energy
  detector; the jar model should beat it on precision/recall against
  labeled jar recordings, and say so with numbers.

Checklist:
- [ ] Collect labeled jar recordings (infested jar vs control jar)
- [ ] Report precision/recall of the impulse count vs hand labels
- [ ] Recommend tuned monitor/treat thresholds (app defaults: 5 and 15 per min)
- [ ] Implement the `/api/jar` handler in `server.py`
- [ ] Test with a real 10 s jar clip from the phone, end to end
- [ ] Confirm latency under 15 s

## 3. Forecaster (forecaster agent, optional)

Endpoint: `POST /api/forecast`
Request JSON: `{ "zones": [{ "id": "A3", "ratePerMin": 22.4 }] }`
Response JSON:

```json
{
  "source": "model",
  "yieldImpactPct": -4.2,
  "ciLow": -6.1,
  "ciHigh": -2.3,
  "note": "Pest pressure in A3 and B2 drives the estimate.",
  "modelVersion": "forecast-v1"
}
```

Rules:
- `yieldImpactPct` is the estimated percent change in greenhouse
  yield attributable to measured pest pressure. If the model cannot
  attribute yield to pest pressure honestly, return null and the UI
  shows the "forecast not connected" line. A null is better than a
  made-up number.
- The decision card works without this endpoint. It is the lowest
  priority of the three.

Checklist:
- [ ] Decide whether pest pressure can be an honest input to the Plant 2 forecaster
- [ ] If yes, implement `/api/forecast` in `server.py` with intervals
- [ ] If no, leave the stub; the app already handles it

## Shared notes

- All three handlers live in `server.py`. Keep them in that file so
  the team runs one process on stage.
- Never return `"source": "model"` for a canned or hard-coded result.
  If the model is not running, return the stub shape with
  `"source": "stub"`.
- Log each request (bytes in, latency, result) to stderr so the team
  can debug on stage from the server console.
- The app sends one request per button press; no streaming, no
  websockets, no polling. Keep it that way for the weekend.
