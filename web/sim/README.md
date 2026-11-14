# web/sim: UIUC geographic reference and SYNTHETIC replays

The scene opens on the illustrative course. Course, Follow, Overhead,
and Site provide close cart inspection and wider geographic context.
The recorded filter and gate output is unchanged by camera or layer controls.

## Commands (repo root)

```bash
.venv/bin/python web/sim/generate_replays.py replays   # offline, under 1 s
.venv/bin/python web/sim/test_replays.py               # 11 checks
.venv/bin/python web/sim/generate_replays.py site      # network: 1 Overpass + 2 USGS calls
```

Rebuild `replays` after any `python/pocketnav` edit. The
deterministic-export test hashes every pocketnav module it loads and
fails until the replays are regenerated. Rerun `site` only on
purpose, because it replaces the cached geometry and imagery.
`--overpass-json PATH` reuses a saved Overpass response.

## What each piece is

| Piece | Status | Source |
|---|---|---|
| Origin 40.0889119, -88.2393319 (WGS84) | Public source | OSM Nominatim centroid of way/138383881, Info Tech Center (Z3), 2021 South First St. This is the John Deere Technology Innovation Center venue. It is not the old handoff map origin. |
| Buildings, roads, landuse in `site.json` | OSM geometry, ODbL | One Overpass query. Coordinates are local east/north metres (x = east, z = -north in the scene). |
| Building heights, road widths | ASSUMED | Heights come from the OSM `height` tag when present. Otherwise they are `building:levels` x 3.5 m, or a 6 m default. Road widths are set by highway class. Each building's `height_source` says which. |
| `aerial.jpg` | Public domain imagery | USGS The National Map USGSImageryOnly export (NAIP), EPSG:4326, extent as returned by the service. This is historical imagery (2017 to 2021 sources), not current crop condition. |
| Push-cart course | SYNTHETIC, DESIGN geometry | 4 rows of 20 m, 5 m apart, about 103.5 m at 0.5 m/s. It sits inside OSM farmland way/230397137. It is illustrative only: not a surveyed or approved route, and not a citrus planting at UIUC. |
| Sensor streams and faults | SYNTHETIC | Built with pocketnav `synthesize_sensors` (core defaults, seed 7) with loop closures dropped. Faults come from `inject_degradation` with the `faults.py` DESIGN values. |
| Estimates, err95, quarantines, decisions | Real engine output on SYNTHETIC inputs | Unmodified pocketnav: `run_trace` (quarantine and naive modes), `apply_gate` per target, and `decide_gate` per sample. The interval multiplier is 5.15 (DESIGN), applied once inside `run_trace`. |
| Physical validation | None | Nothing here ran on a cart, a phone, or a UIUC field. |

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

## Reconstruction limits and official geographic context

The renderer projects historical aerial pixels onto OSM roof footprints
within the imagery extent. It extrudes the same mapped footprints using
the source-tagged or ASSUMED heights described above. Facade patterns are
ASSUMED, terrain is flat, and no surveyed roof geometry or photogrammetry
is present. Added vegetation uses instanced cutout foliage and branches;
its locations and structure are SYNTHETIC. The cart and sensor mounts are
DESIGN geometry, not a scan of tested hardware.

The [official Illinois Research Park map](https://researchpark.illinois.edu/wp-content/uploads/2019/08/ResearchParkUpdatedMap2.0.pdf)
identifies the John Deere venue. [Illinois Crop Sciences](https://cropsci.illinois.edu/research/research-centers-programs)
and [Illinois Extension](https://extension.illinois.edu/csrec) identify South
Farms as agricultural research south of campus. Those sources support
the regional context, not approval of the exact illustrative parcel.
Field access, current crop conditions, and a safe taped course require
confirmation on site. The drawn tree rows are not an actual UIUC citrus
planting. The Site camera shows the separation between the mapped venue
and the illustrative agricultural overlay without claiming a transit route.

The roof UV regression is included in `node web/sim/test.mjs`; it checks
the local east/north bounds and image orientation. Existing replay tests
also verify unchanged source hashes, imagery checksums, and gate isolation.
