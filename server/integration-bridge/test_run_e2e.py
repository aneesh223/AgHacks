#!/usr/bin/env python3
"""Regression check for run_e2e.sh: it runs from the canonical repo,
passes, and leaves real dispatch state, the ledger, the outbox, and
the tracked e2e-report.json untouched. The scratch dir it creates is
removed afterwards. Outputs go to a test-owned E2E_OUT_DIR, removed by
the test, so each arrival event is checked against the dispatch
emitted goal tolerance. Stdlib unittest only.

Run: ../../.venv/bin/python test_run_e2e.py
"""

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DISPATCH = REPO / "server" / "dispatch"
WATCH = [DISPATCH / "state.json", DISPATCH / "ledger.jsonl",
         DISPATCH / "outbox", HERE / "e2e-report.json",
         HERE / "hotspots-dispatch.json", HERE / "spray_events_e2e.jsonl",
         REPO / "web" / "map3d" / "hotspots.json"]


def fingerprint(path):
    if not path.exists():
        return None
    if path.is_dir():
        return sorted((p.relative_to(path).as_posix(), fingerprint(p))
                      for p in path.iterdir())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emitted_goals(out_dir):
    """Goals dispatch emits for the adapted hotspots, rebuilt offline by
    the real dispatch_core.build_tasks (the code the server runs before
    write_outbox), keyed by hotspot id."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(DISPATCH))
    import dispatch_core
    with open(out_dir / "hotspots-dispatch.json", encoding="utf-8") as f:
        hotspots = json.load(f)["hotspots"]
    products, _ = dispatch_core.load_products()
    return {t["hotspot_id"]: t for t in
            dispatch_core.build_tasks(hotspots, products)}


class RunE2ETests(unittest.TestCase):
    def test_run_from_other_cwd_is_isolated_and_cleans_up(self):
        out_dir = Path(tempfile.mkdtemp(prefix="bitecount-e2e-test-out."))
        self.addCleanup(shutil.rmtree, out_dir, True)
        before = {str(p): fingerprint(p) for p in WATCH}
        env = dict(os.environ, E2E_OUT_DIR=str(out_dir))
        res = subprocess.run(["bash", str(HERE / "run_e2e.sh")], cwd="/",
                             capture_output=True, text=True, timeout=180,
                             env=env)
        out = res.stdout + res.stderr
        after = {str(p): fingerprint(p) for p in WATCH}
        self.assertEqual(before, after, "real files were modified")
        m = re.search(r"scratch dir: (\S+)", out)
        self.assertIsNotNone(m, out)
        self.assertFalse(os.path.exists(m.group(1)), "scratch dir left behind")

        # Every arrival must sit inside the dispatch arrival tolerance
        # the outbox goal emitted (0.5 m DESIGN), not the 5.0 m map3d
        # pin radius: distance to the goal plus the reported pose
        # uncertainty must not exceed goal.tolerance_m.
        goals = emitted_goals(out_dir)
        with open(out_dir / "spray_events_e2e.jsonl", encoding="utf-8") as f:
            events = [json.loads(line) for line in f if line.strip()]
        self.assertEqual([e["hotspot_id"] for e in events],
                         ["HS-001", "HS-002"], out)
        for ev in events:
            goal = goals[ev["hotspot_id"]]["goal"]
            err = math.hypot(ev["robot_pose"]["x"] - goal["x_m"],
                             ev["robot_pose"]["y"] - goal["y_m"])
            self.assertLessEqual(
                err + ev["pose_uncertainty_m"], goal["tolerance_m"],
                "%s arrival %.3f m + uncertainty %.3f m exceeds emitted "
                "tolerance %.3f m (map pin radius %.1f m)"
                % (ev["hotspot_id"], err, ev["pose_uncertainty_m"],
                   goal["tolerance_m"], ev["radius_m"]))

        # The bridge consumed the actual outbox file for both tasks.
        for hid in ("HS-001", "HS-002"):
            task_id = goals[hid]["task_id"]
            consumed = out_dir / "outbox" / ("task_%s.json" % task_id)
            self.assertTrue(consumed.exists(), "%s not consumed" % consumed)
            with open(consumed, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["goal"], goals[hid]["goal"])

        self.assertEqual(res.returncode, 0, out)
        self.assertNotIn("FAIL ", out)
        self.assertNotIn("pocketguard", out.lower())
        self.assertIn("SYNTHETIC", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
