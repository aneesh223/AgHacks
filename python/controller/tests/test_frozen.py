"""Frozen settings stay frozen while the controller runs.

- GateConfig() defaults are (5.0, 10.0, 2) and the adapter uses them.
- The sha256 of every file under python/pocketnav/results/ is identical
  before and after a representative controller workload (DEMO gate
  calls, SYNTHETIC SimWorld runs, the FakeMega contract run, and the
  run.py simulate CLI), all executed in this process.
- The controller never imports pyserial or sounddevice at import time.
"""

import dataclasses
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RESULTS = REPO / "python" / "pocketnav" / "results"


def hash_tree(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            p = Path(dirpath) / name
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


BASELINE = hash_tree(RESULTS)  # taken at import, before any test runs


class TestFrozen(unittest.TestCase):
    def test_gate_config_defaults(self):
        from controller import gate_adapter
        from pocketnav.gate import GateConfig
        cfg = GateConfig()
        self.assertEqual((cfg.tolerance_m, cfg.relocalize_wait_s, cfg.max_holds),
                         (5.0, 10.0, 2))
        self.assertEqual(dataclasses.astuple(gate_adapter.GATE_CONFIG), (5.0, 10.0, 2))

    def test_results_unchanged_across_workload(self):
        self.assertTrue(BASELINE, "python/pocketnav/results/ is empty or missing")
        import helpers
        import run
        from controller import contract, gate_adapter
        from controller.clock import FakeClock
        from controller.fakes import FakeMega, SimWorld
        from controller.serial_link import FakeTransport

        tmp = tempfile.mkdtemp(prefix="controller-frozen-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        for sigma in (0.1, 1.0, 3.0, float("nan")):
            for q in ((), ("gps",), ("gps", "vio")):
                gate_adapter.demo_gate_message(
                    helpers.health(1, 1.0, sigma=sigma, quarantined=q), "T", 1.0)
        w = SimWorld(tmp, sound_at=4.0, bearing_at=5.0)
        w.run_until(10.0)
        clock = FakeClock(0.0)
        vectors = json.loads((REPO / "docs/interfaces/serial_vectors.json").read_text())
        h = contract.Harness(lambda: FakeTransport(FakeMega(clock)), clock, clock.advance)
        self.assertTrue(all(r.ok for r in contract.run_all(h, vectors)))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(run.main(["--simulate", "--seconds", "8",
                                       "--log-dir", tmp]), 0)
        self.assertEqual(hash_tree(RESULTS), BASELINE)

    def test_results_unchanged_since_import(self):
        # unittest discover imports every module before running any test,
        # so BASELINE predates the whole suite. test_zz_results_final.py
        # repeats this comparison after every other module has run.
        self.assertEqual(hash_tree(RESULTS), BASELINE)

    def test_lazy_optional_imports(self):
        code = ("import sys; sys.path.insert(0, %r); "
                "import controller.audio, controller.serial_link, controller.fakes, "
                "controller.contract, controller.runner, controller.gate_adapter, "
                "controller.feeds; "
                "print(int('serial' in sys.modules), int('sounddevice' in sys.modules))"
                % str(REPO / "python" / "controller"))
        out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                             text=True, check=True).stdout.split()
        self.assertEqual(out, ["0", "0"])


if __name__ == "__main__":
    unittest.main()
