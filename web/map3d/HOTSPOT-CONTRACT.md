# Hotspot JSON contract, BiteCount Auto

Version 1. This file is the interface between the four BiteCount Auto
modules. LISTEN (app, jar) produces audio sessions. LOCATE (this
module, map3d) turns them into hotspots. DISPATCH (pocketnav) reads
hotspot coordinates and drives the robot to them. SPRAY (pocketguard)
reads the hotspot radius and the safety interlock state. ORDER
(dispatch) reads hotspot id, level, and species to build a treatment
order. If you change this file, tell the other three modules.

No em dashes anywhere in this repo, by team rule.

## File

`web/map3d/hotspots.json`, produced by `ingest.py` from media in
`web/map3d/incoming/`, or by `demo/generate_demo.py` for the demo
dataset. The 3D map (`map.html`) loads it with a plain fetch. The
pocketnav dispatcher reads the same file. One file, one source of
truth. Never hand-edit the coordinates in two places.

## Top level

```json
{
  "version": 1,
  "generatedAt": "2026-11-14T02:30:00Z",
  "source": "ingest",
  "origin": { "lat": 40.11038, "lon": -88.235456, "label": "Configured ENU frame origin, unverified: confirm by site survey" },
  "frame": "ENU",
  "hotspots": [ ],
  "surveyed": [ ],
  "unlocated": [ ]
}
```

- `version`: integer, currently 1. Readers must reject versions they
  do not understand rather than guessing.
- `generatedAt`: ISO 8601 UTC, when ingest.py wrote the file.
- `source`: `"ingest"` for real media, `"demo"` for generated demo
  data. The map shows a DEMO DATA badge whenever source is demo, and
  every demo hotspot also carries `"dataLabel": "DEMO"`. Never ship a
  file that mixes real and demo hotspots without labeling each one.
- `origin`: the local frame origin, WGS84 decimal degrees. Every
  `local` coordinate in this file is measured from this point.
  ~~The default origin is the John Deere Technology Innovation Center,
  2021 S 1st St, Champaign, the hackathon venue.~~ Struck: root
  verified the venue is elsewhere; 40.11038, -88.235456 is only a
  configured frame origin, not venue coordinates. The default ingest
  label says so and needs survey verification; the demo file labels
  it "DEMO arbitrary ENU frame, not venue coordinates". Pass
  `--origin-label` with a real survey origin. ingest.py accepts
  `--origin LAT,LON` to move it, for example to the centroid of a
  survey. If you move the origin, regenerate the whole file.
- `frame`: always `"ENU"`. See the frame section below.
- `hotspots`: located audio sessions with a pest activity measurement.
  These are the only entries pocketnav navigates to.
- `surveyed`: photos or videos with GPS but no audio session nearby.
  Shown on the map as small grey dots, "surveyed, no audio". Never
  navigated to, never sprayed.
- `unlocated`: audio sessions with no photo or video nearby to pin
  them to. They have activity numbers but no coordinates, so they get
  no pin. Listed in the map sidebar so the team knows they exist.

## One hotspot

```json
{
  "id": "HS-001",
  "label": "North edge, near the fence",
  "lat": 40.11062,
  "lon": -88.23521,
  "local": { "x": 20.9, "y": 26.5, "z": 0.0 },
  "radiusM": 5.0,
  "locationSource": "photo_exif_gps",
  "activity": {
    "impulsesPerMin": 22.4,
    "ciLow": 17.6,
    "ciHigh": 27.2,
    "nImpulses": 42,
    "durationS": 112.5,
    "level": "treat",
    "source": "jar_counter",
    "modelVersion": "jar-v1"
  },
  "species": null,
  "timestamp": "2026-11-13T19:42:10-06:00",
  "photo": "photos/IMG_2601.jpg",
  "photoTimestamp": "2026-11-13T19:41:33-06:00",
  "pairing": { "audioFile": "incoming/VoiceMemo-003.m4a", "photoFile": "incoming/IMG_2601.jpg", "timeGapS": 37 },
  "dataLabel": "REAL"
}
```

### Required fields

- `id`: `"HS-"` plus a zero padded number, assigned in timestamp
  order. Stable across regenerations only if the input set is
  unchanged. Pocketnav and dispatch should key on `id` within one
  run, not across runs.
- `lat`, `lon`: WGS84 decimal degrees, from photo or video GPS.
  Never invented, never interpolated from a neighboring photo.
- `local`: metres in the ENU frame (see below). `z` is height above
  the origin ground plane, 0.0 for ground level sessions. This is the
  field pocketnav consumes. It is computed from lat/lon by ingest.py,
  never typed by hand.
- `radiusM`: estimated position error radius in metres. This is the
  honest uncertainty of the pin, not a spray radius. Default 5.0 m
  for phone GPS outdoors. EXIF GPS DOP, when present, scales it.
  Pocketguard uses this radius plus the robot stop distance to size
  the no-spray safety buffer.
- `locationSource`: one of `"photo_exif_gps"`, `"video_gps"`,
  `"sidecar"`, `"manual"`. Anything else is a bug.
- `activity`: the pest measurement. `impulsesPerMin` is feeding
  impulses per minute from the jar counter, with a 95 percent Poisson
  interval (`ciLow`, `ciHigh`), the raw impulse count, and the
  analyzed duration. `level` is one of `"clear"`, `"monitor"`,
  `"treat"`, `"severe"`, `"unknown"` (see thresholds below).
  `source` is `"jar_counter"` for a real count, `"sidecar"` for a
  value from a sidecar JSON, `"manual"` for a hand entered value.
  `activity` may be null only for a surveyed point, never for a
  hotspot. A hotspot with no count is not a hotspot.
- `species`: null, or an object. Null means not identified, which is
  the normal case for feeding sounds. Feeding sounds count activity
  only and can never name a species (Mankin 2000). A species object
  is allowed only when a wingbeat classifier or a human ID produced
  it, and must carry its source:

  ```json
  "species": { "scientific": "Aedes aegypti", "common": "yellow fever mosquito", "confidence": 0.91, "model": "wingbeat-v1" }
  ```

  `confidence` is the model probability, 0 to 1. A human ID uses
  `"model": "human"` and no confidence number, because a person did
  not produce one.
- `timestamp`: ISO 8601 with offset, the audio session time. Photo
  EXIF times are local time with no zone; ingest.py assumes
  America/Chicago and attaches the offset.
- `photo`: path relative to `web/map3d/`, pointing at the web
  sized copy in `photos/`, or null if the pairing used a video
  (then `video` holds the path instead) or no image exists.
- `pairing`: how the audio session got its location. `timeGapS` is
  the absolute seconds between the audio session and the photo.
  ingest.py pairs within 600 s by default. A gap over 600 s is
  rejected and the session lands in `unlocated`. Report the gap on
  the detail panel so a judge can see it.
- `dataLabel`: `"REAL"` or `"DEMO"`. The map badges every pin with
  it. Demo hotspots must never be presented as real measurements.

### Optional fields

- `label`: short human label, from a sidecar JSON or empty.
- `video`: path relative to `web/map3d/` for a paired video file.
- `notes`: free text, from a sidecar JSON.

## Activity levels and thresholds

Shared with the app decision card (see `server/app/MODEL-INTEGRATION.md`,
defaults monitor 5/min, treat 15/min):

| level   | impulses per minute | map color | meaning                    |
|---------|---------------------|-----------|----------------------------|
| clear   | under 5             | green     | no action                  |
| monitor | 5 to under 15       | yellow    | watch, recheck next visit  |
| treat   | 15 to under 30      | orange    | treat this spot            |
| severe  | 30 and over         | red       | treat now, priority        |
| unknown | no count available  | grey      | surveyed only, no audio    |

Thresholds are DESIGN values, chosen by the team for the demo, not
measured dose response curves. Say so on stage if asked. The jar
counter is validated on synthetic ground truth and BugByte counts
(see `python/jar/validation.md`); the thresholds that turn a count
into a spray decision are a separate choice and are labeled as such.

## Coordinate frame: ENU

All `local` coordinates are East North Up, in metres, relative to
`origin`:

- `local.x`: metres east of the origin. Positive east.
- `local.y`: metres north of the origin. Positive north.
- `local.z`: metres above the origin ground plane. 0.0 for ground.

Conversion uses the equirectangular approximation around the origin,
which is accurate to centimetres over a campus sized area (under
1 km). The formula is in `ingest.py` (`latlon_to_enu`). For areas
larger than a few kilometres, replace it with a proper geodesic
conversion; the contract version must bump when that happens.

Consumers:

- **PocketNav (DISPATCH):** reads `local.x`, `local.y`, `local.z`
  as the target waypoint in metres, in the same fixed world frame
  pocketnav uses for its organizer CSVs (`x, y, z` in metres, one
  fixed world frame, see `python/pocketnav/pocketnav/organizer.py`).
  The robot frame origin MUST be the same point as `hotspots.json`
  `origin`, or a transform must be applied before navigating. If the
  origins differ and nobody transforms, the robot drives to the wrong
  spot. This is the single most likely integration bug; check it
  first on Sunday morning. ~~Waypoint tolerance should be at least
  `radiusM`: the robot has arrived when it is within `radiusM` of
  the target, because the pin itself is only that accurate.~~
  Struck Fri Nov 13: `radiusM` is the geographic pin error, carried
  as metadata only. Dispatch arrival is judged against the goal
  `tolerance_m` it actually emits (0.5 m, DESIGN; see
  `server/dispatch/DISPATCH-CONTRACT.md`). The scored localization
  gate (95 percent position error against 5.0 m, DESIGN) is a
  separate quantity evaluated in pocketnav, not here and not by
  dispatch. An accepted arrival is not TREAT authorization. The
  `radiusM` values in this file are unchanged.
- **PocketGuard (SPRAY):** reads `local` plus `radiusM` to define
  the spray zone. The interlock must confirm no person is inside
  the spray zone plus the robot stop distance before the spray
  command is allowed. The map does not decide safety; it only
  supplies the zone.
- **Three.js map:** Three.js uses a right handed frame with Y up.
  The map converts ENU to Three.js as `three.x = local.x` (east),
  `three.y = local.z` (up), `three.z = -local.y` (north becomes
  negative Z). This conversion lives in `map.js` and nowhere else.
- **ORDER (dispatch):** reads `id`, `level`, `species`, `radiusM`,
  and `timestamp`. It does not need coordinates except to print
  them on the order. It must never order a species specific product
  when `species` is null; the order is "inspect first" in that case.

## Alignment limits (read before claiming precision)

- Phone GPS outdoors is typically 3 to 5 m accurate, worse near
  buildings and under trees. `radiusM` says this out loud. A pin is
  a "within this circle" statement, not a point.
- Each phone ARKit world is its own coordinate frame. Two phones
  recording the same spot produce two unrelated local frames. This
  module aligns sessions ONLY by GPS plus shared visual anchors
  (the same photographed landmark in two sessions). It does not
  merge ARKit point clouds, and it does not claim sub-metre
  alignment between phones. If two sessions disagree by more than
  their combined `radiusM`, both pins stay on the map and the
  disagreement is visible; ingest.py never silently averages them.
- Photo EXIF timestamps are local time with no zone. ingest.py
  assumes America/Chicago. If a phone clock is wrong, pairing
  breaks; the `timeGapS` field is the audit trail.
- Video GPS on iPhone is stored in the file metadata (`location`
  tag). Some share methods strip it. If a video has no location,
  ingest.py falls back to pairing the video to the nearest photo
  by time, exactly like an audio session, and records that in
  `locationSource` as `"photo_exif_gps"` with the pairing shown.
- HEIC photos are supported (pillow-heif). The map serves a JPEG
  copy from `photos/` because most desktop browsers cannot display
  HEIC. The original stays in `incoming/` untouched.

## What this contract forbids

- Never invent a species from a feeding sound. `species` stays null
  unless a wingbeat classifier or a human produced it.
- Never invent coordinates. No GPS, no pin; the session goes in
  `unlocated`.
- Never display a number the model did not produce. Demo numbers
  are labeled DEMO. Real numbers carry their source and interval.
- Never silently average conflicting pins, and never hide the
  pairing gap. The audit trail is part of the product.
