"""Build the UIUC simulation assets in web/sim/assets.

Two steps, run from the repo root:

    # One-time network fetch (OSM Overpass + USGS NAIP export).
    .venv/bin/python web/sim/generate_replays.py site [--overpass-json PATH]
    # Offline: run the real pocketnav engine, write replays.json.
    .venv/bin/python web/sim/generate_replays.py replays

Frame: local east/north metres about ORIGIN (the University of
Illinois Armory, 505 East Armory Avenue, Champaign), using
pocketnav.navigation.latlon_to_enu. Heights are ASSUMED unless OSM
carries a height tag. The push-cart course is SYNTHETIC and
illustrative: not a surveyed or approved route. Its lawn is an
ASSUMED choice until the owner confirms the test area.
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import json
import math
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ASSETS = HERE / "assets"
sys.path.insert(0, str(REPO / "python" / "pocketnav"))

from pocketnav.challenge1 import (  # noqa: E402
    HORIZ_AXES,
    calibrate_sigma,
    calibration_coverage,
    detection_latency,
    drop_loop_closures,
    false_quarantines,
    onset_cause,
    quarantine_onsets,
    run_trace,
    score_decisions,
)
from pocketnav.consistency import ConsistencyConfig, calibrate_consistency  # noqa: E402
from pocketnav.datasets import KITTI_HZ, SynthesisConfig, synthesize_sensors  # noqa: E402
from pocketnav.degradation import DegradationWindow, Scenario, inject_degradation  # noqa: E402
from pocketnav.faults import DRIFT_RATE_M_PER_S, FAULT_SOURCE, SLIP_SCALE  # noqa: E402
from pocketnav.fusion import FilterConfig  # noqa: E402
from pocketnav.gate import INTERVAL_MULTIPLIER, GateConfig, apply_gate, decide_gate  # noqa: E402
from pocketnav.navigation import enu_to_latlon, latlon_to_enu  # noqa: E402

# THE SITE SETTING. Move the scene by editing SITE: the origin is the
# OSM Nominatim centroid of the site building's way, and every extent
# below is in local metres about it. Field test area (owner request):
# the lawns next to the University of Illinois Armory, 505 East Armory
# Avenue, Champaign.
SITE = {"name": "Armory", "way": 138183432,
        "lat": 40.1047599, "lon": -88.2319514,
        "address": "505 East Armory Avenue, Champaign, Illinois"}
ORIGIN = {"lat": SITE["lat"], "lon": SITE["lon"]}
SITE_WAY = SITE["way"]
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_HALF_M = 450.0  # DESIGN: OSM context reaches past the imagery
# USGS The National Map NAIP image service: USDA NAIP orthoimagery,
# public domain. At this site it serves the 2019-09-19 NAIP frame at
# 0.6 m, sharper than the 1 m basemap cache used before.
USGS_IMAGE = ("https://imagery.nationalmap.gov/arcgis/rest/services/"
              "USGSNAIPImagery/ImageServer")
USGS_EXPORT = USGS_IMAGE + "/exportImage"
# Aerial footprint, local metres (DESIGN): the Armory, its lawns and
# the neighbouring blocks. 2048 px over 600 m is about 0.3 m per
# pixel north/south; the service resamples its own source.
AERIAL_ENU = {"west": -300.0, "east": 300.0, "south": -300.0, "north": 300.0}
AERIAL_HEIGHT_PX = 2048

# Road widths by OSM highway class (ASSUMED, not surveyed).
ROAD_WIDTH_M = {
    "primary": 12.0, "secondary": 10.0, "tertiary": 8.0,
    "residential": 7.0, "unclassified": 6.0, "service": 4.0,
    "track": 3.0, "cycleway": 2.5, "footway": 1.5, "path": 1.5,
}
LEVEL_HEIGHT_M = 3.5  # ASSUMED storey height
DEFAULT_HEIGHT_M = 6.0  # ASSUMED when OSM has no height or levels
# The Armory is a long-span arched drill hall: a single tall storey of
# brick round its edge, a barrel vault over the hall inside it, and
# taller corner pavilions. OSM tags only building:levels 4 and has no
# roof tags, so every dimension here is ASSUMED, estimated by eye from
# public photographs (Wikimedia Commons, CC BY-SA 4.0, 2013, from the
# west, north and north west) with a door of about 2.5 m as the scale.
# None of it is surveyed. wing_m replaces the OSM-levels wall height.
BARREL_ROOFS = {
    138183432: {"shape": "barrel", "axis": "east", "wing_m": 8.5,
                "crown_m": 26.0, "rise_m": 17.5, "inset_m": 6.0,
                "pavilion_m": 11.5, "pavilion_len_m": 19.0,
                "pavilion_depth_m": 14.0,
                "source": "ASSUMED from public photographs by eye (door "
                          "about 2.5 m as scale): brick wing 8.5 m, vault "
                          "crown 26 m springing from the wing top 6 m in "
                          "from each long wall, corner pavilions 11.5 m; "
                          "OSM has building:levels 4 and no roof tags"},
}
LANDMARK_WAYS = {
    138183432: "Armory (University of Illinois, 505 E Armory Ave)",
    137367434: "Huff Hall",
    138183417: "Ice Arena",
    1112153050: "Business Instructional Facility",
}

# The test lawn: ASSUMED until the owner confirms it. OSM landuse=grass
# way 1442948307 is the largest mapped grass polygon directly beside
# the Armory (its west lawn on Fourth Street, about 2190 m2, split from
# the other lawn pieces by two diagonal footpaths).
COURSE_LAWN_WAY = 1442948307
# SYNTHETIC course (DESIGN geometry, illustrative only): 4 rows of
# 20 m, 5 m apart, joined by semicircle turns. About 103.6 m. The rows
# run north (COURSE_AXIS) because the west lawn is long north/south and
# about 34 m wide at most; the row rules are unchanged.
COURSE_START = (-110.5, -6.0)
COURSE_AXIS = "north"
ROW_M, ROW_SPACING_M, N_ROWS = 20.0, 5.0, 4
SPEED_M_S = 0.5  # DESIGN push-cart walking pace
CALIB_END_S = 60.0  # healthy lead-in that sizes the filter, never scored
FAULT_START_S, FAULT_END_S = 80.0, 140.0
TARGET_EVERY_S = 10.0
SAMPLE_EVERY = int(KITTI_HZ)  # export one sample per second
SYNTH_SEED = 7

SCENARIOS = [
    ("healthy", "Healthy run",
     "No injected fault. Baseline trace.", "none", []),
    ("gps_denial", "GPS denial",
     "GPS fixes dropped for 60 s. The health monitor sees the gap.",
     "gps", [DegradationWindow("gps", FAULT_START_S, FAULT_END_S,
                               "gps_denial")]),
    ("wheel_slip", "Wheel slip",
     f"Odometry increments scaled by {SLIP_SCALE} for 60 s. Silent to "
     "the self-reported health signals; the engine may or may not flag "
     "it, see metrics.", "odometry",
     [DegradationWindow("vio", FAULT_START_S, FAULT_END_S, "wheel_slip",
                        slip_scale=SLIP_SCALE)]),
    ("imu_drift", "IMU drift (propagation drift perturbation)",
     "There is no independent IMU stream in this replay. This is a "
     f"bias ramp of {DRIFT_RATE_M_PER_S} m/s per horizontal axis added "
     "to the propagation increments for 60 s, standing in for IMU drift. "
     "Silent to the self-reported health signals.", "propagation",
     [DegradationWindow("vio", FAULT_START_S, FAULT_END_S, "imu_drift",
                        drift_rate_m_per_s=DRIFT_RATE_M_PER_S)]),
    ("combined", "GPS denial plus wheel slip",
     "GPS fixes dropped and odometry increments scaled by "
     f"{SLIP_SCALE}, same 60 s window.", "gps+odometry",
     [DegradationWindow("gps", FAULT_START_S, FAULT_END_S, "gps_denial"),
      DegradationWindow("vio", FAULT_START_S, FAULT_END_S, "wheel_slip",
                        slip_scale=SLIP_SCALE)]),
]
SCENARIO_IDS = [s[0] for s in SCENARIOS]


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, allow_nan=False) + "\n"


def enu(lat, lon):
    e, n, _ = latlon_to_enu(lat, lon, ORIGIN["lat"], ORIGIN["lon"])
    return [round(float(e), 1), round(float(n), 1)]


# ---------------------------------------------------------------- site


def overpass_bbox() -> tuple[float, float, float, float]:
    """S, W, N, E about ORIGIN, rounded to 1e-4 degrees."""
    s, w = enu_to_latlon(-OVERPASS_HALF_M, -OVERPASS_HALF_M,
                         ORIGIN["lat"], ORIGIN["lon"])
    n, e = enu_to_latlon(OVERPASS_HALF_M, OVERPASS_HALF_M,
                         ORIGIN["lat"], ORIGIN["lon"])
    return tuple(round(float(v), 4) for v in (s, w, n, e))


def fetch_overpass() -> dict:
    s, w, n, e = overpass_bbox()
    box = f"({s},{w},{n},{e})"
    q = ("[out:json][timeout:60];(way[\"building\"]" + box +
         ";way[\"highway\"~\"^(" + "|".join(ROAD_WIDTH_M) + ")$\"]" + box +
         ";way[\"landuse\"]" + box + ";way[\"natural\"]" + box +
         ";node[\"natural\"=\"tree\"]" + box + ";);out geom;")
    req = urllib.request.Request(
        OVERPASS_URL, data=urllib.parse.urlencode({"data": q}).encode(),
        headers={"User-Agent": "bitecount-sim/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def building_height(tags):
    h = tags.get("height", "")
    try:
        return float(h.split()[0].rstrip("m")), "OSM height tag"
    except (ValueError, IndexError):
        pass
    try:
        lv = float(tags["building:levels"])
        return lv * LEVEL_HEIGHT_M, (
            f"ASSUMED: OSM building:levels {lv:g} x {LEVEL_HEIGHT_M} m")
    except (KeyError, ValueError):
        return DEFAULT_HEIGHT_M, "ASSUMED: default, no OSM height or levels"


def point_in_polygon(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def site_geometry(osm: dict) -> dict:
    buildings, roads, landuse, landmarks = [], [], [], []
    trees, tree_rows = [], []
    for el in osm["elements"]:
        tags, geom = el.get("tags", {}), el.get("geometry") or []
        if el["type"] == "node":
            if tags.get("natural") == "tree":
                trees.append({"id": f"node/{el['id']}",
                              **dict(zip(("east", "north"),
                                         enu(el["lat"], el["lon"]))),
                              "source": "OSM natural=tree"})
            continue
        pts = [enu(p["lat"], p["lon"]) for p in geom]
        closed = len(pts) >= 4 and geom[0] == geom[-1]
        if "building" in tags and closed:
            h, src = building_height(tags)
            b = {"id": f"way/{el['id']}", "name": tags.get("name", ""),
                 "polygon": pts[:-1], "height_m": round(h, 1),
                 "height_source": src}
            if tags.get("building:material"):
                b["material"] = tags["building:material"]  # OSM tag
            if el["id"] in BARREL_ROOFS:
                b["roof"] = dict(BARREL_ROOFS[el["id"]])
                b["height_m"] = b["roof"]["wing_m"]
                b["height_source"] = ("ASSUMED: brick wing height from public "
                                      "photographs; OSM levels not used")
            buildings.append(b)
        elif tags.get("highway") in ROAD_WIDTH_M and len(pts) >= 2:
            roads.append({"name": tags.get("name", ""),
                          "class": tags["highway"], "points": pts,
                          "width_m": ROAD_WIDTH_M[tags["highway"]]})
        elif tags.get("natural") == "tree_row" and len(pts) >= 2:
            tree_rows.append({"id": f"way/{el['id']}", "points": pts})
        elif ("landuse" in tags or "natural" in tags) and closed:
            landuse.append({"kind": tags.get("landuse") or tags["natural"],
                            "id": f"way/{el['id']}", "polygon": pts[:-1]})
        if el["id"] in LANDMARK_WAYS and pts:
            c = np.mean(np.array(pts[:-1] if closed else pts), axis=0)
            landmarks.append({"name": LANDMARK_WAYS[el["id"]],
                              "east": round(float(c[0]), 1),
                              "north": round(float(c[1]), 1),
                              "source": f"OSM way/{el['id']} vertex mean"})
    landmarks.sort(key=lambda m: m["name"])
    landmarks.append({"name": "SYNTHETIC test course start (illustrative, "
                              "not an approved route)",
                      "east": COURSE_START[0], "north": COURSE_START[1],
                      "source": "DESIGN"})
    # A mapped tree point inside a mapped footprint is a mapping slip
    # (or a courtyard tree we cannot place); never draw it in a roof.
    polys = [b["polygon"] for b in buildings]
    trees = [t for t in trees if not any(
        point_in_polygon(t["east"], t["north"], p) for p in polys)]
    return {"buildings": buildings, "roads": roads, "landuse": landuse,
            "trees": trees, "tree_rows": tree_rows, "landmarks": landmarks}


# SYNTHETIC trees (DESIGN rule): OSM maps few of the trees the aerial
# shows round the Armory. Within CANOPY_RADIUS_M of the origin, test a
# CANOPY_STEP_M grid on open ground (not in a mapped footprint); a point
# is canopy where the 3 m mean aerial colour is green and not bright and
# the pixels are textured like foliage rather than flat like lawn. Darkest
# first, keep points at least CANOPY_SPACING_M apart and away from OSM
# trees. A heuristic on historical imagery: positions are not surveyed
# and are not individual trees.
CANOPY_RADIUS_M = 260.0
CANOPY_STEP_M = 5.0
CANOPY_SPACING_M = 7.5


def canopy_trees(geo: dict, imagery: dict, rgb: np.ndarray) -> list[dict]:
    h, w, _ = rgb.shape
    mpp = (imagery["east"] - imagery["west"]) / w
    k = max(1, int(1.5 / mpp))
    polys = [b["polygon"] for b in geo["buildings"]]
    osm = [(t["east"], t["north"]) for t in geo["trees"]]
    cand = []
    r = CANOPY_RADIUS_M
    for e in np.arange(-r, r, CANOPY_STEP_M):
        for n in np.arange(-r, r, CANOPY_STEP_M):
            e, n = round(float(e), 1), round(float(n), 1)
            if math.hypot(e, n) > r:
                continue
            x = int((e - imagery["west"]) / (imagery["east"] - imagery["west"]) * w)
            y = int((imagery["north"] - n) / (imagery["north"] - imagery["south"]) * h)
            if not (k <= x < w - k and k <= y < h - k):
                continue
            blk = rgb[y - k:y + k + 1, x - k:x + k + 1].reshape(-1, 3)
            red, grn, blu = blk.mean(0)
            lum = (red + grn + blu) / 3
            if not (grn > red + 6 and grn > blu + 6 and lum < 120
                    and blk.mean(1).std() > 7):
                continue
            if any(point_in_polygon(e, n, b) for b in polys):
                continue
            cand.append((lum, e, n))
    out = []
    for _lum, e, n in sorted(cand):
        if any((e - a) ** 2 + (n - b) ** 2 < CANOPY_SPACING_M ** 2
               for a, b in osm + [(t["east"], t["north"]) for t in out]):
            continue
        out.append({"id": f"synthetic/{len(out)}", "east": e, "north": n,
                    "source": "SYNTHETIC: aerial canopy heuristic"})
    return out


def fetch_aerial() -> tuple[bytes, dict]:
    s, w = enu_to_latlon(AERIAL_ENU["west"], AERIAL_ENU["south"],
                         ORIGIN["lat"], ORIGIN["lon"])
    n, e = enu_to_latlon(AERIAL_ENU["east"], AERIAL_ENU["north"],
                         ORIGIN["lat"], ORIGIN["lon"])
    width = round(AERIAL_HEIGHT_PX * (e - w) / (n - s))  # square degree pixels
    params = {"bbox": f"{w:.7f},{s:.7f},{e:.7f},{n:.7f}", "bboxSR": 4326,
              "imageSR": 4326, "size": f"{width},{AERIAL_HEIGHT_PX}",
              "format": "jpg", "compressionQuality": 90,
              "interpolation": "RSP_BilinearInterpolation",
              "f": "json"}
    url = USGS_EXPORT + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=120) as r:
        meta = json.loads(r.read())
    if "href" not in meta:
        raise RuntimeError(f"USGS export failed: {meta}")
    with urllib.request.urlopen(meta["href"], timeout=120) as r:
        data = r.read()
    ext = meta["extent"]
    if ext.get("spatialReference", {}).get("wkid") != 4326:
        raise RuntimeError(f"unexpected extent CRS: {ext}")
    if [meta["width"], meta["height"]] != [width, AERIAL_HEIGHT_PX]:
        raise RuntimeError(f"service changed image size: {meta}")
    # Which source frames cover the extent (one catalog query).
    q = {"geometry": params["bbox"], "geometryType": "esriGeometryEnvelope",
         "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
         "where": "Category = 1", "returnGeometry": "false", "f": "json",
         "outFields": "Name,Year,State,acquisition_date,resolution_value,"
                      "resolution_units,agency"}
    with urllib.request.urlopen(USGS_IMAGE + "/query?" +
                                urllib.parse.urlencode(q), timeout=120) as r:
        frames = []
        for f in json.loads(r.read()).get("features", []):
            a = f["attributes"]
            day = (datetime.fromtimestamp(a["acquisition_date"] / 1000,
                                          timezone.utc).strftime("%Y-%m-%d")
                   if a.get("acquisition_date") else None)
            frames.append({"name": a.get("Name"), "year": a.get("Year"),
                           "acquired_utc_date": day,
                           "resolution_m": a.get("resolution_value"),
                           "agency": a.get("agency")})
    return data, {"request_url": url, "requested_bbox_wgs84": params["bbox"],
                  "source_frames": sorted(frames, key=lambda f: f["name"] or ""),
                  "returned_extent_wgs84": {k: ext[k] for k in
                                            ("xmin", "ymin", "xmax", "ymax")},
                  "size_px": [meta["width"], meta["height"]]}


def build_site(osm: dict, osm_fetched_utc: str, reuse_aerial: bool = False) -> None:
    from PIL import Image

    ASSETS.mkdir(parents=True, exist_ok=True)
    geo = site_geometry(osm)
    if reuse_aerial:  # offline: keep the bundled image and its provenance
        old = json.loads((ASSETS / "provenance.json").read_text())["imagery"]
        data = (ASSETS / "aerial.jpg").read_bytes()
        if hashlib.sha256(data).hexdigest() != old["sha256"]:
            raise RuntimeError("aerial.jpg does not match provenance.json")
        aer = {k: old[k] for k in ("request_url", "requested_bbox_wgs84",
                                   "source_frames", "returned_extent_wgs84",
                                   "size_px")}
        fetched = old["fetched_utc"]
        service = {"copyrightText": old["attribution"]}
    else:
        service = json.loads(urllib.request.urlopen(
            USGS_IMAGE + "?f=json", timeout=60).read())
        data, aer = fetch_aerial()
        fetched = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (ASSETS / "aerial.jpg").write_bytes(data)
    with Image.open(ASSETS / "aerial.jpg") as img:
        img.verify()
    ext = aer["returned_extent_wgs84"]
    sw = enu(ext["ymin"], ext["xmin"])
    ne = enu(ext["ymax"], ext["xmax"])
    attribution = service.get("copyrightText", "USDA, USGS The National Map")
    imagery = {"file": "assets/aerial.jpg", "west": sw[0], "east": ne[0],
               "south": sw[1], "north": ne[1],
               "attribution": attribution + " (public domain)",
               "source": "USGS The National Map USGSNAIPImagery ImageServer "
                         "exportImage (USDA NAIP)"}
    with Image.open(ASSETS / "aerial.jpg") as img:
        rgb = np.asarray(img.convert("RGB"), dtype=float)
    geo["trees"] += canopy_trees(geo, imagery, rgb)
    osm_prov = {
        "source": OVERPASS_URL, "license": "ODbL 1.0",
        "attribution": "(c) OpenStreetMap contributors, ODbL",
        "bbox_s_w_n_e": list(overpass_bbox()), "fetched_utc": osm_fetched_utc,
        "osm_base_timestamp": osm.get("osm3s", {}).get("timestamp_osm_base"),
        "n_buildings": len(geo["buildings"]), "n_roads": len(geo["roads"]),
        "n_landuse": len(geo["landuse"]),
        "n_trees_osm": sum(t["id"].startswith("node/") for t in geo["trees"]),
        "n_tree_rows": len(geo["tree_rows"]),
        "derivation": "closed ways to polygons, others to polylines, "
                      "projected with pocketnav latlon_to_enu, 0.1 m rounding",
    }
    prov = {
        "origin": {**ORIGIN, "crs": "WGS84",
                   "source": f"OSM Nominatim centroid of way/{SITE_WAY} "
                             f"({SITE['name']}, {SITE['address']}), "
                             "looked up 2026-11-14"},
        "test_lawn": {
            "label": "ASSUMED",
            "osm_id": f"way/{COURSE_LAWN_WAY}",
            "kind": "landuse=grass",
            "choice": "Largest mapped grass polygon directly beside the "
                      "Armory: the west lawn on Fourth Street, split by two "
                      "diagonal footpaths into this piece and smaller ones "
                      "(way/1442948306, way/1442948309, way/1442948318, "
                      "way/1442948322). The owner asked for the grassy area "
                      "near the Armory but has not said which lawn; this is "
                      "ASSUMED until the owner confirms it.",
            "other_adjacent_grass": "OSM maps the Armory surroundings as "
                                    "many small landuse=grass strips, "
                                    "way/1442948306 to way/1442948334.",
        },
        "frame": "local east/north metres, spherical ENU about origin "
                 "(pocketnav.navigation.latlon_to_enu, R 6371000 m)",
        "osm": osm_prov,
        "imagery": {**aer, "crs": "EPSG:4326 (bboxSR and imageSR)",
                    "fetched_utc": fetched, "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "format": "JPEG as returned by the service, not re-encoded",
                    "attribution": attribution, "license": "public domain",
                    "caveat": "Historical USDA NAIP orthoimagery; source_frames "
                              "lists the frames and acquisition dates (leaves "
                              "on, late summer). Geographic reference only, "
                              "not current lawn, tree or building condition. "
                              "Tall roofs lean away from the image centre "
                              "(no true ortho)."},
        "heights": "ASSUMED unless height_source is OSM height tag",
        "roofs": "Flat unless a building carries roof; the Armory barrel "
                 "vault rise is ASSUMED (OSM has no roof tags)",
        "trees": "Trees with a node id are OSM natural=tree positions "
                 "(ODbL); trees with a synthetic id are SYNTHETIC, placed "
                 f"on a {CANOPY_STEP_M:g} m grid on open ground where the "
                 "historical aerial reads as canopy, at least "
                 f"{CANOPY_SPACING_M:g} m apart. Every tree's size and "
                 "structure is SYNTHETIC",
        "road_widths": "ASSUMED by OSM highway class",
        "course": "SYNTHETIC illustrative overlay on an ASSUMED lawn, not "
                  "a surveyed or approved route, not a citrus planting at "
                  "UIUC",
        "rendering": "Historical aerial projected onto mapped roof caps; "
                     "heights and drawn facade textures ASSUMED unless "
                     "source tagged; the Armory form (brick wing, vault, "
                     "pavilions, end lunettes, doors, flagpole) ASSUMED "
                     "after public photographs, its vault a drawn standing "
                     "seam texture; flat terrain; no photogrammetry or "
                     "survey. Turf on mapped grass, the size, form and "
                     "summer colour of every tree, sky, haze, sun direction "
                     "(matched by eye to the aerial's shadows) and the "
                     "ground beyond the imagery are SYNTHETIC. Cart "
                     "geometry DESIGN.",
    }
    site = {"origin": dict(ORIGIN), **geo, "imagery": imagery,
            "provenance": {"osm": osm_prov, "imagery_sha256":
                           prov["imagery"]["sha256"],
                           "heights": prov["heights"],
                           "road_widths": prov["road_widths"],
                           "roofs": prov["roofs"], "trees": prov["trees"],
                           "test_lawn": prov["test_lawn"],
                           "course": prov["course"]}}
    (ASSETS / "site.json").write_text(json.dumps(site, separators=(",", ":"),
                                                 allow_nan=False) + "\n")
    (ASSETS / "provenance.json").write_text(dumps(prov))


# ------------------------------------------------------------- replays


def course_positions() -> tuple[np.ndarray, np.ndarray]:
    """SYNTHETIC lawnmower ground truth at 10 Hz, (n, 3) east/north/up."""
    r = ROW_SPACING_M / 2.0
    turn = math.pi * r
    length = N_ROWS * ROW_M + (N_ROWS - 1) * turn
    times = np.arange(0.0, length / SPEED_M_S, 1.0 / KITTI_HZ)
    pos = np.zeros((len(times), 3))
    for i, t in enumerate(times):
        s = t * SPEED_M_S
        k = min(int(s // (ROW_M + turn)), N_ROWS - 1)
        u = s - k * (ROW_M + turn)
        fwd = k % 2 == 0
        y0 = k * ROW_SPACING_M
        if u <= ROW_M or k == N_ROWS - 1:
            x, y = (u if fwd else ROW_M - u), y0
        else:
            a = (u - ROW_M) / r  # 0..pi through the turn
            x = (ROW_M + r * math.sin(a)) if fwd else -r * math.sin(a)
            y = y0 + r - r * math.cos(a)
        if COURSE_AXIS == "north":  # rows along north, offsets along east
            x, y = y, x
        pos[i, 0] = COURSE_START[0] + x
        pos[i, 1] = COURSE_START[1] + y
    return times, pos


@functools.lru_cache(maxsize=None)
def engine_setup():
    times, gt = course_positions()
    # GPS axis 1 is "vertical" in the KITTI layout synthesize_sensors
    # assumes; here axes 0 and 1 are both horizontal, so both get the
    # horizontal sigma.
    synth = SynthesisConfig(seed=SYNTH_SEED, gps_sigma_vertical_m=
                            SynthesisConfig.gps_sigma_horizontal_m)
    base = drop_loop_closures(synthesize_sensors(
        times, gt, synth, gt_label="SYNTHETIC course",
        sequence="uiuc_synthetic_course"))
    # Same sizing as run_challenge1.py, on the healthy lead-in only.
    calib = calibrate_sigma(base, CALIB_END_S)
    filter_cfg = FilterConfig(vio_step_sigma_m=calib["recommended_sigma_m"])
    cons_cal = calibrate_consistency(
        base, ConsistencyConfig(horiz_axes=HORIZ_AXES), calib_end_s=CALIB_END_S)
    cons_cfg = ConsistencyConfig(horiz_axes=HORIZ_AXES,
                                 threshold_m=cons_cal["threshold_m"])
    t_last = times[-1] - GateConfig().max_holds * GateConfig().relocalize_wait_s
    targets = []
    for k, tt in enumerate(np.arange(CALIB_END_S, t_last, TARGET_EVERY_S)):
        idx = int(np.searchsorted(times, tt - 1e-9))
        targets.append((f"T{k:02d}", float(times[idx]), gt[idx, :2].copy()))
    return base, filter_cfg, cons_cfg, calib, cons_cal, synth, targets


def engine_run(scenario_id: str):
    base, filter_cfg, cons_cfg, *_rest, targets = engine_setup()
    k = SCENARIO_IDS.index(scenario_id)
    windows = SCENARIOS[k][4]
    scen = Scenario(scenario_id, SCENARIOS[k][2], list(windows))
    injected, log = inject_degradation(base, scen, np.random.default_rng(2000 + 10 * k))
    q = run_trace(injected, "quarantine", filter_cfg,
                  interval_multiplier=INTERVAL_MULTIPLIER,
                  consistency_cfg=cons_cfg)
    naive = run_trace(injected, "naive", filter_cfg,
                      interval_multiplier=INTERVAL_MULTIPLIER)
    return q, naive, injected, log, targets, windows


def engine_trace(scenario_id: str):
    q, _n, _i, _l, targets, _w = engine_run(scenario_id)
    return q, targets


def gate_samples(err95, quarantined, cfg):
    """Per-sample gate state: the real decide_gate on a first
    attempt at this instant, from the filter's own err95 and
    quarantine set. Takes no ground truth."""
    return [decide_gate(float(e), len(q), 0, None, cfg,
                        gps_quarantined="gps" in q)
            for e, q in zip(err95, quarantined)]


def target_decisions(trace, targets, cfg):
    """Real apply_gate over the trace. true_err is only stored for
    scoring wrong targets; the decision path never reads it."""
    return apply_gate(list(trace.times), list(trace.err95),
                      list(trace.true_err),
                      [len(q) for q in trace.quarantined],
                      [set(q) for q in trace.quarantined],
                      [(tid, t) for tid, t, _p in targets], cfg)


def r3(x):
    return None if x is None else round(float(x), 3)


def mode_metrics(trace, decisions, gt):
    sc = score_decisions(decisions)
    cov = calibration_coverage(trace, CALIB_END_S)
    err = trace.true_err[trace.times >= CALIB_END_S]
    return {
        **{k: (r3(v) if isinstance(v, float) else v) for k, v in sc.items()},
        "horizontal_rmse_m": r3(np.sqrt(np.mean(err ** 2))),
        "max_true_error_m": r3(err.max()),
        "coverage_95": r3(cov["coverage"]),
        "mean_err95_m": r3(cov["mean_err95_m"]),
        "n_steps_scored": cov["n_steps"],
    }


def scenario_record(k: int, cfg: GateConfig) -> dict:
    sid, title, desc, sensor, _w = SCENARIOS[k]
    q, naive, injected, log, targets, windows = engine_run(sid)
    gt = injected.gt_positions
    dq = target_decisions(q, targets, cfg)
    dn = target_decisions(naive, targets, cfg)
    gates = gate_samples(q.err95, q.quarantined, cfg)
    samples = []
    for i in range(0, len(q.times), SAMPLE_EVERY):
        dec, why = gates[i]
        samples.append({
            "t": round(float(q.times[i]), 1),
            "true": [round(float(v), 2) for v in gt[i, :2]],
            "estimate": [round(float(v), 2) for v in q.est[i, :2]],
            "naive": [round(float(v), 2) for v in naive.est[i, :2]],
            "err95_m": round(float(q.err95[i]), 3),
            "naive_err95_m": round(float(naive.err95[i]), 3),
            "true_error_m": round(float(q.true_err[i]), 3),
            "quarantined": sorted(q.quarantined[i]),
            "decision": dec, "reason": why,
        })
    tgt = []
    for (tid, t, p), a, b in zip(targets, dq, dn):
        tgt.append({"id": tid, "east": round(float(p[0]), 2),
                    "north": round(float(p[1]), 2), "t_s": round(t, 1),
                    "decision": a.decision, "reason": a.reason,
                    "decision_t_s": round(a.decision_t_s, 1),
                    "n_holds": a.n_holds, "err95_m": r3(a.err95_m),
                    "true_error_m": r3(a.true_error_m),
                    "quarantined": sorted(a.quarantined_sources),
                    "naive_decision": b.decision,
                    "naive_true_error_m": r3(b.true_error_m)})
    detection = {}
    for w in windows:
        src = FAULT_SOURCE[w.kind]
        lat = detection_latency(q, w.start_s, w.end_s, src)
        on = None if lat is None else w.start_s + lat
        detection[w.kind] = {
            "source": src, "detected": lat is not None,
            "latency_s": r3(lat),
            "cause": None if on is None else onset_cause(q, on, src)}
    fq = false_quarantines(q, windows)
    starts = [w.start_s for w in windows]
    ends = [w.end_s for w in windows]
    return {
        "id": sid, "title": title, "description": desc,
        "fault": {"sensor": sensor,
                  "start_s": min(starts) if starts else None,
                  "end_s": max(ends) if ends else None,
                  "kinds": [w.kind for w in windows],
                  "injection_log": log},
        "samples": samples, "targets": tgt,
        "metrics": {
            "label": "SYNTHETIC",
            "note": "Engine output on SYNTHETIC inputs. true_error_m is "
                    "eval-only and never feeds a decision. A null "
                    "latency means the engine did not detect the fault.",
            "quarantine": mode_metrics(q, dq, gt),
            "naive_baseline": mode_metrics(naive, dn, gt),
            "detection": detection,
            "n_false_quarantines": len(fq),
            "false_quarantines": [{**f, "t_s": r3(f["t_s"])} for f in fq],
            "quarantine_onsets": [[r3(t), s] for t, s in quarantine_onsets(q)],
        },
    }


def source_digest() -> dict:
    """Hash of every loaded pocketnav module, so a core edit makes
    the deterministic-export test fail until replays are rebuilt."""
    mods = sorted(m for m in sys.modules if m.startswith("pocketnav"))
    return {m: hashlib.sha256(Path(sys.modules[m].__file__).read_bytes())
            .hexdigest()[:16] for m in mods}


def build_replays() -> dict:
    cfg = GateConfig()
    _b, filter_cfg, cons_cfg, calib, cons_cal, synth, targets = engine_setup()
    times, gt = course_positions()
    length = float(np.sum(np.linalg.norm(np.diff(gt[:, :2], axis=0), axis=1)))
    return {
        "label": "SYNTHETIC",
        "origin": dict(ORIGIN),
        "tolerance_m": cfg.tolerance_m,
        "provenance": {
            "engine": "python/pocketnav: synthesize_sensors, "
                      "drop_loop_closures, inject_degradation, run_trace "
                      "(run_filter, quarantine and naive modes), apply_gate, "
                      "decide_gate. Unmodified core, imported read-only.",
            "engine_source_sha256_16": source_digest(),
            "generator": "web/sim/generate_replays.py replays",
            "inputs": "SYNTHETIC: ground-truth course, GPS fixes, odometry "
                      "increments and every fault. No recorded sensor data.",
            "imu": "No independent IMU stream exists in the replay. "
                   "imu_drift is a drift perturbation on the propagation "
                   "increments.",
            "course": {"label": "SYNTHETIC", "start_east_north_m":
                       list(COURSE_START), "rows": N_ROWS, "row_m": ROW_M,
                       "row_spacing_m": ROW_SPACING_M,
                       "row_axis": COURSE_AXIS,
                       "length_m": round(length, 1), "speed_m_s": SPEED_M_S,
                       "duration_s": round(float(times[-1]), 1),
                       "note": "Illustrative overlay inside OSM grass "
                               f"way/{COURSE_LAWN_WAY} beside the Armory "
                               "(lawn choice ASSUMED until the owner "
                               "confirms). Not a surveyed or approved route, "
                               "not a citrus planting at UIUC."},
            "design": {"tolerance_m": cfg.tolerance_m,
                       "interval_multiplier": INTERVAL_MULTIPLIER,
                       "relocalize_wait_s": cfg.relocalize_wait_s,
                       "max_holds": cfg.max_holds,
                       "lead_in_s": CALIB_END_S,
                       "fault_window_s": [FAULT_START_S, FAULT_END_S],
                       "target_every_s": TARGET_EVERY_S,
                       "slip_scale": SLIP_SCALE,
                       "drift_rate_m_per_s": DRIFT_RATE_M_PER_S},
            "synthesis_config": dataclasses.asdict(synth),
            "filter_config": dataclasses.asdict(filter_cfg),
            "lead_in_sizing": {
                "note": "As in run_challenge1.py: the propagation sigma "
                        "is sized from SYNTHETIC ground truth on the "
                        "lead-in only (a config parameter, never a "
                        "decision input); the consistency threshold reads "
                        "GPS and odometry only.",
                "sigma": {k: r3(v) if isinstance(v, float) else v
                          for k, v in calib.items()},
                "consistency": {k: r3(v) if isinstance(v, float) else v
                                for k, v in cons_cal.items()}},
            "consistency_threshold_m": r3(cons_cfg.threshold_m),
            "sample_gate": "decide_gate per exported sample as a first "
                           "attempt (holds_used 0), from filter err95 and "
                           "quarantine set only.",
            "target_gate": "apply_gate with HOLD retries; targets are the "
                           "SYNTHETIC course position every "
                           f"{TARGET_EVERY_S:g} s after the lead-in.",
            "validation": "No physical validation. Not run on a cart, "
                          "phone, or UIUC field or lawn.",
        },
        "scenarios": [scenario_record(k, cfg) for k in range(len(SCENARIOS))],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("site")
    s.add_argument("--overpass-json", help="reuse a saved Overpass response")
    s.add_argument("--overpass-fetched-utc", default=None)
    s.add_argument("--reuse-aerial", action="store_true",
                   help="keep the bundled aerial.jpg (no USGS calls)")
    sub.add_parser("replays")
    args = ap.parse_args()
    if args.cmd == "site":
        if args.overpass_json:
            osm = json.loads(Path(args.overpass_json).read_text())
            when = args.overpass_fetched_utc or "unknown"
        else:
            osm = fetch_overpass()
            when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        build_site(osm, when, args.reuse_aerial)
        print(f"wrote site.json, aerial.jpg, provenance.json to {ASSETS}")
    else:
        ASSETS.mkdir(parents=True, exist_ok=True)
        (ASSETS / "replays.json").write_text(dumps(build_replays()))
        print(f"wrote {ASSETS / 'replays.json'}")


if __name__ == "__main__":
    main()
