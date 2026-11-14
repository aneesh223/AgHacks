"""PocketNav navigation tests (BiteCount Auto hotspot contract).

Run: python3 -m unittest discover -s tests -v
"""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pocketnav.datasets import (  # noqa: E402
    SynthesisConfig,
    synthesize_sensors,
    synthetic_trajectory,
)
from pocketnav.degradation import DegradationWindow, Scenario, inject_degradation  # noqa: E402
from pocketnav.evaluate import run_filter  # noqa: E402
from pocketnav.navigation import (  # noqa: E402
    DEFAULT_REAL_HOTSPOTS,
    DEFAULT_SAMPLE_HOTSPOTS,
    DEFAULT_SPRAY_EVENTS,
    SAMPLE_FRAME_ORIGIN,
    Hotspot,
    HotspotError,
    Navigator,
    enu_to_latlon,
    latlon_to_enu,
    load_hotspot_list,
    load_hotspots_with_fallback,
    load_map3d_hotspots,
    order_route,
    write_spray_events,
)

NOW = datetime.now(timezone.utc)


def _hotspot(hid, x, y, z=0.0, priority=1, radius=5.0):
    return Hotspot(
        hotspot_id=hid,
        position=np.array([x, y, z], dtype=float),
        position_raw={"x": x, "y": y, "z": z},
        priority=priority,
        radius_m=radius,
        source="map3d",
        evidence="test evidence",
    )


def _write_list(tmpdir, hotspots, frame="local", generated_at=None,
                frame_origin=SAMPLE_FRAME_ORIGIN, extra=None):
    doc = {
        "generated_at": (generated_at or NOW).isoformat(),
        "frame": frame,
        "frame_origin": frame_origin,
        "hotspots": hotspots,
    }
    if extra:
        doc.update(extra)
    path = Path(tmpdir) / "hotspots.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _hs_dict(hid, pos, priority=1, radius=5.0):
    return {
        "hotspot_id": hid,
        "position": pos,
        "priority": priority,
        "radius_m": radius,
        "source": "map3d",
        "evidence": "feeding impulses 82/min, test session",
    }


class TestLoader(unittest.TestCase):
    def test_sample_file_loads(self):
        lst = load_hotspot_list(
            DEFAULT_SAMPLE_HOTSPOTS,
            expected_frame_origin=SAMPLE_FRAME_ORIGIN,
            allow_stale=True,
        )
        self.assertEqual(len(lst.hotspots), 5)
        self.assertEqual(lst.frame, "local")
        self.assertEqual(lst.hotspots[0].hotspot_id, "hs-001")

    def test_fallback_uses_sample_when_real_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope" / "hotspots.json"
            lst, used_sample = load_hotspots_with_fallback(
                real_path=missing,
                expected_frame_origin=SAMPLE_FRAME_ORIGIN,
            )
            self.assertTrue(used_sample)
            self.assertTrue(lst.is_sample)
            self.assertEqual(len(lst.hotspots), 5)

    def test_missing_evidence_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = _hs_dict("hs-1", {"x": 0, "y": 0, "z": 0})
            del bad["evidence"]
            path = _write_list(tmp, [bad])
            with self.assertRaises(HotspotError):
                load_hotspot_list(path, expected_frame_origin=SAMPLE_FRAME_ORIGIN)

    def test_duplicate_id_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_list(tmp, [
                _hs_dict("hs-1", {"x": 0, "y": 0, "z": 0}),
                _hs_dict("hs-1", {"x": 1, "y": 1, "z": 0}),
            ])
            with self.assertRaises(HotspotError):
                load_hotspot_list(path, expected_frame_origin=SAMPLE_FRAME_ORIGIN)

    def test_stale_list_refused_without_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = NOW - timedelta(hours=25)
            path = _write_list(
                tmp, [_hs_dict("hs-1", {"x": 0, "y": 0, "z": 0})],
                generated_at=old,
            )
            with self.assertRaises(HotspotError):
                load_hotspot_list(path, expected_frame_origin=SAMPLE_FRAME_ORIGIN)
            lst = load_hotspot_list(
                path, expected_frame_origin=SAMPLE_FRAME_ORIGIN,
                allow_stale=True,
            )
            self.assertEqual(len(lst.hotspots), 1)

    def test_frame_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_list(
                tmp, [_hs_dict("hs-1", {"x": 0, "y": 0, "z": 0})],
                frame_origin="some other frame",
            )
            with self.assertRaises(HotspotError):
                load_hotspot_list(path, expected_frame_origin=SAMPLE_FRAME_ORIGIN)

    def test_geo_without_origin_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_list(
                tmp, [_hs_dict("hs-1", {"lat": 40.11, "lon": -88.22})],
                frame="geo",
            )
            with self.assertRaises(HotspotError):
                load_hotspot_list(path, expected_frame_origin=SAMPLE_FRAME_ORIGIN)

    def test_geo_with_origin_converts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_list(
                tmp, [_hs_dict("hs-1", {"lat": 40.111, "lon": -88.22})],
                frame="geo",
            )
            lst = load_hotspot_list(
                path, geo_origin=(40.11, -88.22),
            )
            # 0.001 deg latitude is about 111.19 m north.
            self.assertAlmostEqual(lst.hotspots[0].position[1], 111.19, delta=1.0)
            self.assertAlmostEqual(lst.hotspots[0].position[0], 0.0, delta=1.0)

    def test_enu_roundtrip(self):
        p = latlon_to_enu(40.111, -88.221, 40.11, -88.22)
        lat, lon = enu_to_latlon(p[0], p[1], 40.11, -88.22)
        self.assertAlmostEqual(lat, 40.111, places=6)
        self.assertAlmostEqual(lon, -88.221, places=6)


def _map3d_doc(hotspots, version=1, source="demo"):
    return {
        "version": version,
        "generatedAt": NOW.isoformat(),
        "source": source,
        "origin": {"lat": 40.11038, "lon": -88.235456,
                   "label": "John Deere Technology Innovation Center"},
        "frame": "ENU",
        "hotspots": hotspots,
        "surveyed": [],
        "unlocated": [],
    }


def _map3d_hs(hid, x, y, level, ipm=34.2):
    return {
        "id": hid,
        "label": f"test {hid}",
        "lat": 40.11038,
        "lon": -88.235456,
        "local": {"x": x, "y": y, "z": 0.0},
        "radiusM": 5.0,
        "locationSource": "photo_exif_gps",
        "activity": {
            "impulsesPerMin": ipm, "ciLow": 27.0, "ciHigh": 41.4,
            "nImpulses": 86, "durationS": 151.0, "level": level,
            "source": "jar_counter", "modelVersion": "jar-v1",
        },
        "species": None,
        "timestamp": "2026-11-13T19:05:10-06:00",
        "dataLabel": "DEMO",
    }


class TestMap3dAdapter(unittest.TestCase):
    def _write(self, tmpdir, doc):
        path = Path(tmpdir) / "hotspots.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def test_adapter_maps_levels_to_priorities(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, _map3d_doc([
                _map3d_hs("HS-001", -25.0, 44.0, "severe"),
                _map3d_hs("HS-002", 42.0, 11.0, "treat"),
                _map3d_hs("HS-003", 17.0, -55.0, "monitor"),
            ]))
            lst = load_map3d_hotspots(path)
            self.assertEqual(lst.schema, "map3d-native")
            self.assertTrue(lst.is_demo)
            pri = {h.hotspot_id: h.priority for h in lst.hotspots}
            self.assertEqual(pri, {"HS-001": 1, "HS-002": 2, "HS-003": 3})
            self.assertEqual(lst.hotspots[0].source, "map3d")
            self.assertIn("feeding impulses 34.2/min",
                          lst.hotspots[0].evidence)
            self.assertIn("level severe", lst.hotspots[0].evidence)
            np.testing.assert_allclose(lst.hotspots[0].position,
                                       [-25.0, 44.0, 0.0])

    def test_clear_level_skipped_with_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, _map3d_doc([
                _map3d_hs("HS-001", 0.0, 0.0, "severe"),
                _map3d_hs("HS-004", 10.0, 10.0, "clear", ipm=2.0),
            ]))
            lst = load_map3d_hotspots(path)
            self.assertEqual([h.hotspot_id for h in lst.hotspots], ["HS-001"])
            self.assertEqual(len(lst.skipped), 1)
            self.assertEqual(lst.skipped[0][0], "HS-004")
            self.assertIn("no action", lst.skipped[0][1])

    def test_wrong_version_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, _map3d_doc(
                [_map3d_hs("HS-001", 0.0, 0.0, "severe")], version=2))
            with self.assertRaises(HotspotError):
                load_map3d_hotspots(path)

    def test_adapter_frame_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, _map3d_doc(
                [_map3d_hs("HS-001", 0.0, 0.0, "severe")]))
            with self.assertRaises(HotspotError):
                load_map3d_hotspots(path, expected_frame_origin="wrong frame")

    def test_fallback_auto_detects_map3d_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, _map3d_doc(
                [_map3d_hs("HS-001", 0.0, 0.0, "severe")]))
            lst, used_sample = load_hotspots_with_fallback(
                real_path=path, expected_frame_origin=None,
            )
            self.assertFalse(used_sample)
            self.assertEqual(lst.schema, "map3d-native")

    def test_default_paths_are_canonical(self):
        repo = Path(__file__).resolve().parents[3]
        self.assertEqual(DEFAULT_REAL_HOTSPOTS,
                         repo / "web" / "map3d" / "hotspots.json")
        self.assertEqual(DEFAULT_SPRAY_EVENTS,
                         repo / "python" / "pocketnav" / "spray_events.jsonl")

    def test_real_map3d_file_loads(self):
        # Smoke test against the file the map module actually wrote.
        # Asserts only properties the map contract guarantees, so a
        # regeneration with different demo hotspots does not break it.
        if not DEFAULT_REAL_HOTSPOTS.exists():
            self.skipTest("real map3d file not present yet")
        lst, used_sample = load_hotspots_with_fallback(
            expected_frame_origin=None,
        )
        self.assertFalse(used_sample)
        self.assertEqual(lst.schema, "map3d-native")
        self.assertGreaterEqual(len(lst.hotspots), 1)
        for h in lst.hotspots:
            self.assertIn(h.priority, (1, 2, 3))
            self.assertTrue(h.evidence)
            self.assertGreater(h.radius_m, 0)


class TestRouteOrdering(unittest.TestCase):
    def test_priority_first(self):
        hs = [
            _hotspot("late-low", 100.0, 0.0, priority=3),
            _hotspot("near-high", 10.0, 0.0, priority=1),
            _hotspot("mid", 50.0, 0.0, priority=2),
        ]
        ordered = order_route(hs, np.zeros(3))
        self.assertEqual([h.hotspot_id for h in ordered],
                         ["near-high", "mid", "late-low"])

    def test_greedy_nearest_within_equal_priority(self):
        hs = [
            _hotspot("far", 100.0, 0.0, priority=1),
            _hotspot("near", 10.0, 0.0, priority=1),
            _hotspot("mid", 40.0, 0.0, priority=1),
        ]
        ordered = order_route(hs, np.zeros(3))
        self.assertEqual([h.hotspot_id for h in ordered],
                         ["near", "mid", "far"])

    def test_greedy_chains_from_each_stop(self):
        # From origin, A(9,0) is nearest; from A, C(11,0) beats B(0,10).
        hs = [
            _hotspot("b", 0.0, 10.0, priority=1),
            _hotspot("c", 11.0, 0.0, priority=1),
            _hotspot("a", 9.0, 0.0, priority=1),
        ]
        ordered = order_route(hs, np.zeros(3))
        self.assertEqual([h.hotspot_id for h in ordered], ["a", "c", "b"])


class TestNavigator(unittest.TestCase):
    def _drive(self, nav, poses, sigma=0.1, dt=0.5):
        events = []
        for i, pose in enumerate(poses):
            p = tuple(pose) + (0.0,) * (3 - len(pose))
            events += nav.step(i * dt, np.array(p, dtype=float), sigma)
        return events

    def test_dwell_required(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=5.0)], dwell_s=2.0)
        # Enter the radius for 1.0 s only, then leave: no confirmation.
        events = self._drive(nav, [(10.0, 0.0), (10.0, 0.0), (10.0, 0.0),
                                   (30.0, 0.0), (30.0, 0.0)])
        self.assertEqual(events, [])
        self.assertEqual(nav.report()[0].status, "pending")
        # Re-enter and stay 2.0 s: confirms.
        events = self._drive(nav, [(10.0, 0.0)] * 6)
        self.assertEqual(len(events), 1)
        self.assertEqual(nav.report()[0].status, "confirmed")

    def test_spray_event_schema_and_safety_clear_false(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=5.0)],
                        dwell_s=1.0, base_time=NOW)
        events = self._drive(nav, [(10.0, 0.0)] * 5)
        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev["event_type"], "spray_here")
        self.assertEqual(ev["hotspot_id"], "hs-1")
        self.assertEqual(ev["radius_m"], 5.0)
        self.assertEqual(ev["priority"], 1)
        self.assertIn("timestamp", ev)
        self.assertIn("robot_pose", ev)
        self.assertIn("hotspot_position", ev)
        self.assertIn("pose_uncertainty_m", ev)
        self.assertIs(ev["safety_clear"], False)

    def test_high_uncertainty_marks_unreachable_not_spray(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=1.0)], dwell_s=1.0)
        events = self._drive(nav, [(10.0, 0.0)] * 5, sigma=2.5)
        self.assertEqual(events, [])
        status = nav.report()[0]
        self.assertEqual(status.status, "unreachable")
        self.assertIn("uncertainty", status.reason)

    def test_all_sources_dead_marks_unreachable(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=5.0)],
                        dwell_s=1.0, unreachable_all_quarantined_s=2.0)
        dead = {"gps", "vio", "lidar"}
        for i in range(6):
            nav.step(i * 0.5, np.array([0.0, 0.0, 0.0]), 0.1, dead)
        self.assertEqual(nav.report()[0].status, "unreachable")
        self.assertIn("all sources quarantined", nav.report()[0].reason)

    def test_finish_marks_pending_unreachable(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=5.0)])
        nav.finish(100.0)
        self.assertEqual(nav.report()[0].status, "unreachable")
        self.assertIn("run ended", nav.report()[0].reason)

    def test_only_active_hotspot_can_confirm(self):
        nav = Navigator([
            _hotspot("first", 10.0, 0.0, priority=1, radius=5.0),
            _hotspot("second", 20.0, 0.0, priority=2, radius=5.0),
        ], dwell_s=1.0)
        # Drive straight to the second hotspot first: no confirmation,
        # because the route order says first comes first.
        events = self._drive(nav, [(20.0, 0.0)] * 5)
        self.assertEqual(events, [])
        events = self._drive(nav, [(10.0, 0.0)] * 5)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["hotspot_id"], "first")

    def test_write_spray_events_jsonl(self):
        nav = Navigator([_hotspot("hs-1", 10.0, 0.0, radius=5.0)],
                        dwell_s=1.0, base_time=NOW)
        self._drive(nav, [(10.0, 0.0)] * 5)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spray_events.jsonl"
            write_spray_events(nav.events, path)
            lines = path.read_text(encoding="utf-8").strip().split("\n")
            self.assertEqual(len(lines), 1)
            ev = json.loads(lines[0])
            self.assertEqual(ev["event_type"], "spray_here")
            self.assertIs(ev["safety_clear"], False)


class TestNavigationEndToEnd(unittest.TestCase):
    """Replay the synthetic lawnmower trajectory (1 m/s) through the
    filter with a VIO blackout mid-route and confirm every hotspot."""

    def _run(self, use_quarantine):
        times, pos = synthetic_trajectory(n_steps=1500)
        base = synthesize_sensors(times, pos, SynthesisConfig(seed=7),
                                  sequence="synthetic")
        # Hotspots on the path at t=30, 70, 110 s. Radius 5 m at 1 m/s
        # gives a 10 s dwell window for the 2 s dwell. Rows are 6 m
        # apart, so the radius never spans rows. Arrival uses 3D
        # distance, so GPS vertical noise (sigma 2 m) counts against
        # the radius; 5 m leaves room for it.
        hotspots = []
        for hid, t_s, pri in [("hs-1", 30.0, 1), ("hs-2", 70.0, 2),
                              ("hs-3", 110.0, 2)]:
            idx = int(round(t_s * 10.0))
            p = pos[idx]
            hotspots.append(_hotspot(hid, p[0], p[1], p[2],
                                     priority=pri, radius=5.0))
        ordered = order_route(hotspots, base.gps_positions[0])
        scen = Scenario("v", "v", [DegradationWindow(
            "vio", 60.0, 80.0, "vio_dropout")])
        streams, _ = inject_degradation(
            base, scen, np.random.default_rng(0))
        nav = Navigator(ordered, dwell_s=2.0, base_time=NOW)
        est, _, _ = run_filter(
            streams, use_quarantine,
            step_callback=lambda t, p, s, q: nav.step(t, p, s, q),
        )
        nav.finish(float(times[-1]))
        return nav, est, streams

    def test_quarantine_confirms_all_hotspots_through_blackout(self):
        nav, _, _ = self._run(use_quarantine=True)
        statuses = {s.hotspot_id: s.status for s in nav.report()}
        self.assertEqual(
            statuses, {"hs-1": "confirmed", "hs-2": "confirmed",
                       "hs-3": "confirmed"})
        self.assertEqual(len(nav.events), 3)
        self.assertTrue(all(e["safety_clear"] is False for e in nav.events))

    def test_naive_misses_hotspot_inside_blackout(self):
        nav, _, _ = self._run(use_quarantine=False)
        statuses = {s.hotspot_id: s.status for s in nav.report()}
        self.assertEqual(statuses["hs-1"], "confirmed")
        # hs-2 sits inside the blackout; naive fuses zero VIO deltas,
        # believes the robot is stationary, and never arrives.
        self.assertEqual(statuses["hs-2"], "unreachable")


if __name__ == "__main__":
    unittest.main()
