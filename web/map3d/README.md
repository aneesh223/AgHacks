# BiteCount Auto 3D pest map (LOCATE module)

The second stage of the BiteCount Auto pipeline: LISTEN (phone hears
pests, in `server/app` and `python/jar`) then LOCATE (this module) then
DISPATCH (`python/pocketnav`, robot navigation) then SPRAY
(`build/pocketguard`, safety interlock) then ORDER (`server/dispatch`,
treatment ordering).

This module pins pest activity on a 3D render of the surveyed area.
Aritro walks the site with his phone, takes photos and videos, and
records audio sessions. This module turns that media into hotspots on
a 3D map, each with a real measured feeding rate, a position error
radius, and a waypoint the robot can drive to.

## Files

- `map.html`, `map.js`, `styles.css` - the 3D map. Three.js, vendored
  in `vendor/`, no build step, no npm, no API keys.
- `ingest.py` - turns media in `incoming/` into `hotspots.json`.
- `HOTSPOT-CONTRACT.md` - the hotspot JSON contract shared with
  pocketnav, pocketguard, and dispatch. Read it before changing the
  schema.
- `hotspots.json` - the live hotspot file the map reads. Currently the
  demo dataset; `ingest.py` overwrites it with real data.
- `demo/generate_demo.py` - regenerates the demo dataset, 6 hotspots
  ~~around the venue~~, all labeled DEMO. Struck Fri Nov 13: the demo
  pins sit around an arbitrary DEMO ENU frame origin
  (40.11038, -88.235456), not venue coordinates.
- `demo/hotspots-demo.json` - the pristine demo copy.
- `incoming/` - drop photos, videos, and audio sessions here.
- `photos/` - web sized JPEG copies for the map. Made by ingest.py
  and the demo generator. Never hand edit; regenerate instead.
- `tests/test_ingest.py` - end to end ingest test on synthetic media.
- `ingest-report.json` - the last ingest run: counts and warnings.

## Run the map

The map runs from the existing app server. `server/app/map3d` is a
repo-relative symlink (`../../web/map3d`) to this directory, so one
server process serves both the app and the map:

```bash
cd ../../server/app
../../.venv/bin/python server.py --https --port 8000
```

Portability caveat: the symlink works on macOS and Linux checkouts.
On Windows, Git only creates it with `core.symlinks=true` and
symlink permission; otherwise `server/app/map3d` is a small text
file and `/map3d/map.html` returns 404. Serve `web/map3d` directly
in that case.

Then open `https://<laptop-LAN-IP>:8000/map3d/map.html` on the phone (same
cert trust steps as the app README). On the laptop,
`http://localhost:8000/map3d/map.html` works over plain HTTP.

The map loads `hotspots.json` on every page load (no cache), so after
re-running ingest.py just reload the page.

## Drop in new media

1. Copy photos (JPEG, PNG, HEIC), videos (MOV, MP4), and audio
   sessions (WAV, M4A, MP3) into `incoming/`.
2. Run the ingest:

```bash
cd web/map3d
python3 ingest.py
```

3. Read the printed report. Fix what it flags, re-run if needed.
4. Reload the map.

What ingest.py does with each file:

- Photo: reads GPS and time from EXIF. HEIC works (pillow-heif is
  installed on this machine). A web sized JPEG copy lands in
  `photos/`; the original is never modified.
- Video: reads GPS and creation time from the file metadata, and
  extracts a poster frame into `photos/`. If a video has no GPS,
  it pairs to the nearest photo by time like an audio session.
- Audio: converts to WAV and runs the jar impulse counter
  (`python/jar/jar_counter.py`) for a real impulses per minute
  measurement with a 95 percent interval. Then pairs to the nearest
  photo or video by timestamp, within 600 s by default. The photo
  GPS becomes the hotspot location, and the pairing gap is recorded
  in the output so a judge can audit it.
- Photo or video with no audio nearby becomes a surveyed point: a
  grey dot on the map, never a hotspot, never a spray target.
- Audio with no photo nearby, or audio the counter cannot run on,
  goes in `unlocated` with a reason. It is listed in the sidebar so
  the team sees it, but it gets no pin and no invented location.

Options:

```bash
python3 ingest.py --pair-window 900     # pairing window in seconds
python3 ingest.py --no-count            # skip the counter, sidecar values only
python3 ingest.py --origin 40.11038,-88.235456
python3 ingest.py --incoming DIR --out hotspots.json
```

The `--origin` value shown is the default configured frame origin,
an arbitrary DEMO frame, not the venue or any surveyed point. For a
real origin label, pass `--origin LAT,LON --origin-label TEXT` only
after the point is verified by site survey.

## Tips for the survey (read before walking out)

- Take a photo at every listening spot, within a few minutes of the
  audio session. The photo is the location. No photo, no pin.
- Keep Location Services on for the Camera app. Photos shared over
  AirDrop keep GPS; photos sent through some chat apps lose it.
  Transfer with AirDrop or a cable, and check one photo has GPS
  before walking the whole site.
- Record audio with Voice Memos (M4A works) or the BiteCount app.
  Voice Memos files carry a creation time; that is what pairing uses.
- Say the spot name out loud at the start of each recording, or drop
  a sidecar JSON next to the audio file with a label (see below).
  Labels make the stage demo much easier to narrate.
- If a session lands unlocated, check the pairing gap in
  `ingest-report.json` and in the map sidebar. Either the photo is
  missing, its GPS was stripped, or the phone clock is wrong.

## Sidecar JSON (optional)

A file named `<audio-stem>.json` next to an audio file can supply
extra facts ingest.py cannot measure:

```json
{
  "label": "North edge, near the fence",
  "notes": "Heard chewing clearly, jar was warm",
  "species": {
    "scientific": "Aedes aegypti",
    "common": "yellow fever mosquito",
    "confidence": 0.91,
    "model": "wingbeat-v1"
  },
  "activity": {
    "impulsesPerMin": 22.4,
    "ciLow": 17.6,
    "ciHigh": 27.2,
    "nImpulses": 42,
    "durationS": 112.5
  },
  "radiusM": 3.0,
  "lat": 40.11062,
  "lon": -88.23521
}
```

Rules: `species` is allowed only when a wingbeat classifier or a
human produced it. Never put a species in a sidecar for a feeding
sound; feeding sounds count activity only. `lat`/`lon` in a sidecar
is a manual location and is labeled `locationSource: sidecar`.
`activity` in a sidecar overrides the counter and is labeled
`source: sidecar`. Every sidecar value is labeled as such in the
output, so a judge can tell measured from hand entered.

## Using the map

- Drag to orbit, scroll or pinch to zoom. Tap a pin (or a row in the
  list) for detail: rate with interval, impulse count, species if
  identified, confidence, timestamp, photo, lat/lon, local ENU
  coordinates, error radius, and the audio to photo pairing gap.
- Pin height scales with feeding rate. Pin color is the activity
  level (green clear, yellow monitor, orange treat, red severe).
  The ring on the ground is the position error radius, not a spray
  radius.
- The white ORIGIN pole marks the local frame origin. PocketNav must
  use the same origin or the robot drives to the wrong spot. This is
  the single most likely integration bug; check it Sunday morning.
- Copy waypoint JSON sends the selected hotspot to PocketNav as a
  target: ENU coordinates, frame, origin, and tolerance (the error
  radius). ~~The robot has arrived when it is within tolerance of the
  target, because the pin itself is only that accurate.~~ Struck
  Fri Nov 13: the error radius is pin metadata. Dispatch arrival uses
  its emitted goal `tolerance_m` (0.5 m, DESIGN); the localization
  gate (95 percent error against 5.0 m, DESIGN) is separate and
  evaluated in pocketnav. An accepted arrival is not TREAT
  authorization. See `HOTSPOT-CONTRACT.md`.
- Satellite ground loads OpenStreetMap tiles for the surveyed area
  when the network allows it, and falls back to a flat green ground
  otherwise. Toggle it off if the venue Wi-Fi is slow; the pins are
  unaffected.
- Auto rotate is for the stage demo: one slow orbit while the team
  talks.

## Alignment limits, honestly

- Phone GPS outdoors is typically 3 to 5 m accurate, worse near
  buildings and under trees. Every pin carries `radiusM`, its
  estimated error. A pin is a "within this circle" statement, not a
  point. Never claim sub-metre placement from phone GPS.
- Each phone ARKit world is its own coordinate frame. Two phones
  recording the same spot produce two unrelated local frames. This
  module aligns sessions ONLY by GPS plus shared visual anchors
  (the same photographed landmark in two sessions). It does not
  merge ARKit point clouds and does not claim sub-metre alignment
  between phones. If two sessions disagree by more than their
  combined error radii, both pins stay on the map and the
  disagreement is visible. ingest.py never silently averages them.
- Photo EXIF times are local time with no zone. ingest.py assumes
  America/Chicago. If a phone clock is wrong, pairing breaks, and
  the pairing gap in the output is the audit trail.
- The ENU conversion is an equirectangular approximation, accurate
  to centimetres under 1 km. Do not use it for areas over a few km
  without replacing it with a proper geodesic conversion and bumping
  the contract version.
- The demo dataset is invented numbers for a working map. Every demo
  hotspot is labeled DEMO in the file, in the list, and on the detail
  panel, and the header badge reads DEMO DATA until a real ingest
  run replaces the file.

## Tests

```bash
../../.venv/bin/python tests/test_ingest.py   # 34 checks on SYNTHETIC media
node --check map.js            # map syntax
node tests/test_map_xss.mjs    # hotspot text stays text, video href http/https only
```

The XSS check loads `map.html` in local Chrome through the already
installed playwright-core (set `PLAYWRIGHT_CORE` if it lives
elsewhere) with a SYNTHETIC test-owned hotspot fixture; it writes
nothing and opens no port.

The ingest test builds fake photos with GPS EXIF, generates
SYNTHETIC jar audio with `python/jar/jar_counter.py` `synth_signal`
in a temp dir, runs it through the counter, and checks that ingest
finds `python/jar` itself, that web photo copies land in the test's
temp `photos/` (never this directory), pairing, ENU maths, the
species null rule, and the contract schema. No headless browser is
available in this environment, so the 3D view itself was verified by
serving the page and checking every asset returns 200, plus the
syntax check above. Before the finals, open the map on the actual
phone and confirm the pins render and tap to open detail.

## Stage checklist (Sunday morning)

1. Run ingest.py on the final media set and read the report. Zero
   unlocated sessions is the goal; every unlocated session is a
   story the team has to explain.
2. Reload the map on the phone. Confirm the badge reads REAL DATA,
   the pins render, and tapping one opens the detail panel with a
   photo.
3. Confirm the PocketNav origin matches `hotspots.json` origin.
4. Copy one waypoint and confirm PocketNav accepts it.
5. Keep `demo/hotspots-demo.json` as the fallback: if the real
   ingest fails on stage, copy it over `hotspots.json` and the map
   still demos, honestly labeled DEMO DATA.
