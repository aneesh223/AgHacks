# web/sim: UIUC geographic reference and SYNTHETIC replays

The scene is the University of Illinois Armory (505 East Armory Avenue,
Champaign) and the lawns beside it, where the team plans to test. It
opens on the illustrative course on the Armory west lawn. Course, Follow, Overhead,
and Site provide close cart inspection and wider geographic context.
The recorded filter and gate output is unchanged by camera or layer controls.

## Commands (repo root)

```bash
.venv/bin/python web/sim/generate_replays.py replays   # offline, under 1 s
.venv/bin/python web/sim/test_replays.py               # 13 checks
.venv/bin/python web/sim/generate_replays.py site      # network: 1 Overpass + 3 USGS calls
```

Rebuild `replays` after any `python/pocketnav` edit. The
deterministic-export test hashes every pocketnav module it loads and
fails until the replays are regenerated. Rerun `site` only on
purpose, because it replaces the cached geometry and imagery.
`--overpass-json PATH` reuses a saved Overpass response.

To move the scene, edit `SITE` (origin and site building way) at the top
of `generate_replays.py`; every extent is in metres about it. The course
lawn is `COURSE_LAWN_WAY` and the course start is `COURSE_START`;
`test_course_inside_chosen_lawn_and_about_100m` fails until the course
fits inside that lawn again.

## What each piece is

| Piece | Status | Source |
|---|---|---|
| Origin 40.1047599, -88.2319514 (WGS84) | Public source | OSM Nominatim centroid of way/138183432, the Armory, 505 East Armory Avenue. The event venue (John Deere Technology Innovation Center, way/138383881) is a different place and is not in this scene. |
| Buildings, roads, landuse in `site.json` | OSM geometry, ODbL | One Overpass query over about 900 m square. Coordinates are local east/north metres (x = east, z = -north in the scene). |
| Building heights, road widths | ASSUMED | Heights come from the OSM `height` tag when present. Otherwise they are `building:levels` x 3.5 m, or a 6 m default. Road widths are set by highway class. Each building's `height_source` says which. Walls tagged `building:material=brick` in OSM are tinted brick. |
| Armory roof | ASSUMED | OSM tags the Armory with 4 levels (14 m walls, ASSUMED storey height) and no roof shape or height. The scene adds a segmental barrel vault along the long side with an ASSUMED 9 m rise; the historical aerial shows arched trusses, not the rise. |
| Trees | OSM positions or SYNTHETIC | Points with a `node/` id are OSM `natural=tree` (418 in the query area). Points with a `synthetic/` id (46) sit on an 8 m grid on mapped grass within 230 m of the origin, where the historical aerial reads as leaf canopy (a colour heuristic). OSM maps few of the trees the aerial shows around the Armory. OSM `natural=tree_row` ways would be drawn every 8 m; none are mapped here. Every tree's size and form is SYNTHETIC; trees within 4 m of the course path are not drawn. |
| Grass detail | SYNTHETIC | A tiling grass texture over mapped grass (OSM `landuse=grass`) and instanced grass tufts (about 0.06 to 0.2 m tall) within 16 m of the course. |
| `aerial.jpg` | Public domain imagery | USGS The National Map USGSImageryOnly export (NAIP), EPSG:4326, 600 m square about the origin, extent as returned by the service. This is historical imagery (2017 to 2021 sources), not current lawn or tree condition. |
| Test lawn | ASSUMED | OSM `landuse=grass` way/1442948307, the Armory west lawn on Fourth Street, about 2190 m2: the largest mapped grass polygon directly beside the Armory. The owner has not said which lawn; confirm before relying on it. |
| Push-cart course | SYNTHETIC, DESIGN geometry | 4 rows of 20 m, 5 m apart, about 103.5 m at 0.5 m/s, rows running north because the lawn is long north/south and at most about 34 m wide. Every 10 Hz point lies inside the test lawn polygon. It is illustrative only: not a surveyed or approved route. |
| Sensor streams and faults | SYNTHETIC | Built with pocketnav `synthesize_sensors` (core defaults, seed 7) with loop closures dropped. Faults come from `inject_degradation` with the `faults.py` DESIGN values. |
| Estimates, err95, quarantines, decisions | Real engine output on SYNTHETIC inputs | Unmodified pocketnav: `run_trace` (quarantine and naive modes), `apply_gate` per target, and `decide_gate` per sample. The interval multiplier is 5.15 (DESIGN), applied once inside `run_trace`. |
| Physical validation | None | Nothing here ran on a cart, a phone, or a UIUC field or lawn. |

There is no independent IMU stream. The `imu_drift` scenario adds a
drift ramp to the propagation increments, standing in for IMU drift.
Wheel slip and IMU drift are silent to the self-reported health
signals, and the replay's `detection` block records whether the
engine flagged each one. A null latency means the fault was not
detected.

Ground truth is used for only three things:
1. Sizing the propagation sigma on the 60 s healthy lead-in, the
   same way `run_challenge1.py` does.
2. Display (`true`, `true_error_m`).
3. Scoring wrong targets.

No decision reads it, and `test_decisions_ignore_ground_truth`
checks that.

Numbers belong in TRUTH.md (root). This folder only stores them as
SYNTHETIC engine outputs.

## Reconstruction limits

The renderer projects historical aerial pixels onto OSM roof footprints
within the imagery extent, including the ASSUMED Armory vault. It extrudes
the same mapped footprints using the source-tagged or ASSUMED heights
described above. Facade patterns are ASSUMED, terrain is flat, and no
surveyed roof geometry or photogrammetry is present. Trees use instanced
cutout foliage and branches; their structure is SYNTHETIC. The cart and
sensor mounts are DESIGN geometry, not a scan of tested hardware.

Permission to use the lawn, which lawn, and a safe taped course need
confirmation on site. The aerial shows tree canopy over parts of the west
lawn; the illustrative course does not avoid real trees it cannot see.

The roof UV regression is included in `node web/sim/test.mjs`; it checks
the local east/north bounds and image orientation. Existing replay tests
also verify unchanged source hashes, imagery checksums, and gate isolation.
`test_origin_is_the_configured_site` checks that the provenance origin is
`SITE`, and `test_course_inside_chosen_lawn_and_about_100m` checks every
course point and target against the chosen lawn polygon.
