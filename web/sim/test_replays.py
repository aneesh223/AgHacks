"""Checks for web/sim/assets (site.json, aerial.jpg, provenance.json,
replays.json) and the generator that writes them.

Run from the repo root:
    .venv/bin/python web/sim/test_replays.py
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import generate_replays as gen  # noqa: E402

ASSETS = HERE / "assets"
IDS = ["healthy", "gps_denial", "wheel_slip", "imu_drift", "combined"]
DASHES = (chr(0x2013), chr(0x2014))


def load(name):
    return json.loads((ASSETS / name).read_text())


def finite_numbers(obj, path="$"):
    """Yield the path of every non-finite number in a JSON tree."""
    if isinstance(obj, float) and not math.isfinite(obj):
        yield path
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from finite_numbers(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from finite_numbers(v, f"{path}[{i}]")


def point_in_polygon(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.site = load("site.json")
        self.prov = load("provenance.json")

    def test_shape(self):
        for key in ("origin", "buildings", "roads", "landuse", "imagery",
                    "landmarks", "provenance"):
            self.assertIn(key, self.site)
        self.assertEqual(self.site["origin"], gen.ORIGIN)
        self.assertGreater(len(self.site["buildings"]), 10)
        for b in self.site["buildings"]:
            self.assertGreaterEqual(len(b["polygon"]), 3)
            self.assertGreater(b["height_m"], 0)
            self.assertTrue("ASSUMED" in b["height_source"]
                            or b["height_source"] == "OSM height tag")
        for r in self.site["roads"]:
            self.assertGreaterEqual(len(r["points"]), 2)
            self.assertGreater(r["width_m"], 0)
        self.assertEqual(list(finite_numbers(self.site)), [])

    def test_armory_building_is_real_osm_way(self):
        ids = {b["id"]: b for b in self.site["buildings"]}
        self.assertIn(f"way/{gen.SITE_WAY}", ids)
        armory = ids[f"way/{gen.SITE_WAY}"]
        self.assertEqual(armory["name"], "Armory")
        # The drill hall roof is an ASSUMED barrel vault, labelled as such.
        self.assertEqual(armory["roof"]["shape"], "barrel")
        self.assertIn("ASSUMED", armory["roof"]["source"])
        roof = armory["roof"]
        # Wing height replaces the OSM-levels guess; crown = wing + rise.
        self.assertEqual(armory["height_m"], roof["wing_m"])
        self.assertIn("ASSUMED", armory["height_source"])
        self.assertAlmostEqual(roof["wing_m"] + roof["rise_m"], roof["crown_m"])
        self.assertGreater(roof["pavilion_m"], roof["wing_m"])
        site = [m for m in self.site["landmarks"] if m["name"].startswith("Armory")]
        self.assertEqual(len(site), 1)
        # Vertex mean of the footprint vs the Nominatim centroid origin.
        self.assertLess(math.hypot(site[0]["east"], site[0]["north"]), 15.0)

    def test_origin_is_the_configured_site(self):
        self.assertEqual({k: self.prov["origin"][k] for k in ("lat", "lon")},
                         gen.ORIGIN)
        self.assertIn(f"way/{gen.SITE_WAY}", self.prov["origin"]["source"])
        lawn = self.prov["test_lawn"]
        self.assertEqual(lawn["label"], "ASSUMED")
        self.assertEqual(lawn["osm_id"], f"way/{gen.COURSE_LAWN_WAY}")

    def test_osm_trees_are_outside_buildings(self):
        trees = self.site["trees"]
        self.assertGreater(sum(t["id"].startswith("node/") for t in trees), 10)
        polys = [b["polygon"] for b in self.site["buildings"]]
        for t in trees:
            if t["id"].startswith("node/"):
                self.assertEqual(t["source"], "OSM natural=tree")
            else:
                self.assertTrue(t["source"].startswith("SYNTHETIC"), t)
            self.assertFalse(any(point_in_polygon(t["east"], t["north"], p)
                                 for p in polys), t)

    def test_imagery_matches_file(self):
        im = self.site["imagery"]
        self.assertEqual(im["file"], "assets/aerial.jpg")
        self.assertLess(im["west"], im["east"])
        self.assertLess(im["south"], im["north"])
        p = ASSETS / "aerial.jpg"
        data = p.read_bytes()
        self.assertEqual(data[:3], b"\xff\xd8\xff")
        self.assertLess(len(data), 10 * 1024 * 1024)
        aer = self.prov["imagery"]
        self.assertEqual(aer["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(aer["license"], "public domain")
        self.assertTrue(aer["source_frames"], "imagery frames must be recorded")
        for f in aer["source_frames"]:
            self.assertEqual(f["agency"], "USDA")
            self.assertTrue(f["acquired_utc_date"])
        from PIL import Image
        with Image.open(p) as img:
            self.assertEqual([img.width, img.height], aer["size_px"])

    def test_no_dashes(self):
        for name in ("site.json", "provenance.json", "replays.json"):
            text = (ASSETS / name).read_text()
            for d in DASHES:
                self.assertNotIn(d, text, name)


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = load("replays.json")
        cls.site = load("site.json")

    def test_top_level(self):
        self.assertEqual(self.rep["label"], "SYNTHETIC")
        self.assertEqual(self.rep["origin"], self.site["origin"])
        self.assertEqual(self.rep["tolerance_m"], 5.0)
        self.assertIn("engine", self.rep["provenance"])
        self.assertEqual([s["id"] for s in self.rep["scenarios"]], IDS)
        self.assertEqual(list(finite_numbers(self.rep)), [])

    def test_samples(self):
        for s in self.rep["scenarios"]:
            self.assertIn("sensor", s["fault"])
            ts = [x["t"] for x in s["samples"]]
            self.assertGreater(len(ts), 50)
            self.assertTrue(all(b > a for a, b in zip(ts, ts[1:])), s["id"])
            for x in s["samples"]:
                for k in ("true", "estimate", "naive"):
                    self.assertEqual(len(x[k]), 2)
                self.assertIn(x["decision"], ("TREAT", "HOLD", "STOP"))
                self.assertTrue(x["reason"])
                self.assertGreaterEqual(x["err95_m"], 0)
                if "gps" in x["quarantined"]:
                    self.assertNotEqual(x["decision"], "TREAT", (s["id"], x))
            self.assertTrue(s["targets"])
            self.assertEqual(s["metrics"]["label"], "SYNTHETIC")

    def test_fault_windows_leave_lead_in_and_recovery(self):
        for s in self.rep["scenarios"]:
            if s["id"] == "healthy":
                self.assertEqual(s["fault"]["sensor"], "none")
                continue
            t_end = s["samples"][-1]["t"]
            self.assertGreaterEqual(s["fault"]["start_s"], gen.CALIB_END_S)
            self.assertLess(s["fault"]["end_s"], t_end - 30.0)

    def test_course_inside_chosen_lawn_and_about_100m(self):
        healthy = self.rep["scenarios"][0]["samples"]
        pts = [x["true"] for x in healthy]
        length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        self.assertTrue(90.0 <= length <= 115.0, length)
        lawn = [l for l in self.site["landuse"]
                if l["id"] == f"way/{gen.COURSE_LAWN_WAY}"]
        self.assertEqual(len(lawn), 1, "chosen lawn polygon missing")
        self.assertEqual(lawn[0]["kind"], "grass")
        _t, full = gen.course_positions()  # every 10 Hz point, not just 1 Hz
        for e, n in list(full[:, :2]) + pts:
            self.assertTrue(point_in_polygon(e, n, lawn[0]["polygon"]),
                            (e, n))
        for g in self.rep["scenarios"][0]["targets"]:
            self.assertTrue(point_in_polygon(g["east"], g["north"],
                                             lawn[0]["polygon"]), g)

    def test_deterministic_export(self):
        a = gen.dumps(gen.build_replays())
        b = gen.dumps(gen.build_replays())
        self.assertEqual(a, b)
        self.assertEqual(a, (ASSETS / "replays.json").read_text())


class GroundTruthIsolationTests(unittest.TestCase):
    def test_sample_gate_signature_has_no_ground_truth(self):
        params = set(inspect.signature(gen.gate_samples).parameters)
        self.assertEqual(params, {"err95", "quarantined", "cfg"})

    def test_decisions_ignore_ground_truth(self):
        from pocketnav.gate import GateConfig
        cfg = GateConfig()
        trace, targets = gen.engine_trace("combined")
        base = gen.target_decisions(trace, targets, cfg)
        blind = trace.__class__(**{**trace.__dict__,
                                  "true_err": trace.true_err * 0 + 1e6})
        moved = gen.target_decisions(blind, targets, cfg)
        self.assertEqual([(d.decision, d.reason) for d in base],
                         [(d.decision, d.reason) for d in moved])
        samples = gen.gate_samples(trace.err95, trace.quarantined, cfg)
        self.assertEqual(len(samples), len(trace.times))


if __name__ == "__main__":
    unittest.main(verbosity=2)
