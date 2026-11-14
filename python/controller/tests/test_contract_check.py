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

    def _groups(self, argv):
        seen = []
        with mock.patch.object(contract_check, "serial_harness", lambda port: object()), \
             mock.patch.object(contract_check, "fake_harness", lambda: object()), \
             mock.patch.object(contract_check, "run_check",
                               lambda h, label, group="all": seen.append((label, group)) or 0):
            code, out, _ = call(argv)
        self.assertEqual(code, 0)
        return seen, out

    def test_real_port_never_sends_drive_tokens_unless_asked(self):
        # A real port may have a motor driver behind it: the drive group, which
        # commands motion, must be an explicit choice, never the default.
        seen, out = self._groups(["--port", "/dev/x"])
        self.assertEqual(seen, [("UNTESTED", "decision")])
        self.assertNotIn("can move the base", out)
        seen, out = self._groups(["--port", "/dev/x", "--group", "drive"])
        self.assertEqual(seen, [("UNTESTED", "drive")])
        self.assertIn("can move the base", out)
        seen, _ = self._groups(["--port", "/dev/x", "--group", "all"])
        self.assertEqual(seen, [("UNTESTED", "all")])

    def test_fake_default_still_runs_every_group(self):
        seen, _ = self._groups([])
        self.assertEqual(seen, [("SYNTHETIC", "all")])


if __name__ == "__main__":
    unittest.main()
