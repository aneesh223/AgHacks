"""contract_check.py CLI: SYNTHETIC without a port; clear exit 2 when a
port is given but pyserial is missing; UNTESTED labels for hardware."""

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import contract_check
from controller import contract
from controller.clock import FakeClock
from controller.fakes import FakeMega
from controller.serial_link import FakeTransport


def call(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = contract_check.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestContractCheck(unittest.TestCase):
    def test_no_port_runs_fake_and_passes(self):
        code, out, _ = call([])
        self.assertEqual(code, 0, out)
        lines = out.strip().splitlines()
        self.assertGreater(len(lines), 40)
        self.assertTrue(all(l.startswith("SYNTHETIC ") for l in lines), lines)
        self.assertIn("SYNTHETIC PASS scenario:watchdog_trip", out)
        self.assertIn("SYNTHETIC summary:", lines[-1])

    def test_port_without_pyserial_exits_2(self):
        with mock.patch.dict(sys.modules, {"serial": None}):
            code, out, err = call(["--port", "/dev/does-not-exist"])
        self.assertEqual(code, 2)
        self.assertIn("pip install pyserial", err)
        self.assertEqual(out, "")

    def test_failures_exit_1_and_hardware_label(self):
        class NoWatchdog(FakeMega):
            def _watchdog(self, now):
                return

        clock = FakeClock(0.0)
        h = contract.Harness(lambda: FakeTransport(NoWatchdog(clock)), clock,
                             clock.advance)
        out = io.StringIO()
        with redirect_stdout(out):
            code = contract_check.run_check(h, "UNTESTED")
        self.assertEqual(code, 1)
        text = out.getvalue()
        self.assertIn("UNTESTED FAIL scenario:watchdog_trip", text)
        self.assertTrue(all(l.startswith("UNTESTED ") for l in text.strip().splitlines()))


if __name__ == "__main__":
    unittest.main()
