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
.venv/bin/python web/sim/generate_replays.py site      # network: 1 Overpass + 4 USGS calls
# add --overpass-json PATH --reuse-aerial to rebuild site.json offline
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
| Building heights, road widths, facades | ASSUMED | Heights come from the OSM `height` tag when present. Otherwise they are `building:levels` x 3.5 m, or a 6 m default. Road widths are set by highway class. Each building's `height_source` says which. Facades are drawn textures (windows, stone base course, parapet), not photographs of the buildings: brick where OSM tags `building:material=brick`, otherwise a limestone, tan brick or concrete style picked per building from a fixed seed. |
| Armory form | ASSUMED, after public photographs | OSM gives the footprint and 4 levels, no roof. Dimensions are estimated by eye from Wikimedia Commons photographs (CC BY-SA 4.0, 2013) with a door of about 2.5 m as scale, not surveyed: an 8.5 m dark red brick wing with round arched windows and a stone cornice, a segmental barrel vault springing 6 m in from each long wall to a 26 m crown, 11.5 m corner pavilions, pale concrete arch frames with glazed lunettes at both ends, arched doors at the middle of the west and south walls, deep concrete arch frames standing about 0.9 m proud of the end glazing, a flagpole on the west lawn, and a SYNTHETIC paved walk in front of the west door that also covers a dark leaning-roof artefact in the aerial. The vault is a drawn pale grey standing seam texture, not the aerial. |
| Trees | OSM positions or SYNTHETIC | Points with a `node/` id are OSM `natural=tree` (418 in the query area). Points with a `synthetic/` id (134) come from a 5 m grid on open ground within 260 m of the origin where the 2019 aerial reads as leaf canopy (green, not bright, textured), at least 7.5 m apart and away from OSM trees. OSM maps few of the trees the aerial shows. OSM `natural=tree_row` ways would be drawn every 8 m; none are mapped here. Every tree's size (crowns about 8 to 12 m across), form and colour is SYNTHETIC, in late summer leaf to match the aerial; trunks stay 1.8 m off every recorded path, crowns may overhang it. The aerial shows the west lawn largely under canopy; only part of it is modelled, and the course label says so on screen. |
| Grass, paths, light | SYNTHETIC | A drawn turf texture with 1.6 m mowing stripes over mapped grass (OSM `landuse=grass`) and crisper path and road ribbons from OSM, both fading out between about 25 and 160 m from the camera so the aerial shows at range. Sun from the south south east at 50 degrees, matched by eye to the shadows in the aerial; sky, haze and the blurred ground beyond the imagery are SYNTHETIC. |
| `aerial.jpg` | Public domain imagery | USDA NAIP frame m_4008863_nw_16_060_20190919 (acquired 2019-09-19, 0.6 m), exported from the USGS The National Map USGSNAIPImagery image service, EPSG:4326, 600 m square about the origin, extent as returned by the service. `provenance.json` lists the frames. Historical imagery, not current lawn, tree or building condition; tall roofs lean (not a true ortho). |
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
