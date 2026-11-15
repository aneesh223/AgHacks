"""SYNTHETIC checks: a Mega that resets in the middle of a run. All timings are DESIGN.

Everything here runs on a FakeClock against FakeMega or a subclass of it. Nothing has run on
a board, a motor driver or a motor (UNTESTED on hardware).
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr

from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.teleop import Teleop
from test_teleop import Keys


class TestFakeMegaRestart(unittest.TestCase):
    """The sketch drops every host byte that arrived before its boot replies (setup() in
    mega_sonar.ino, native check "boot: a BACK sent before the boot replies"). FakeMega has no
    setup window; the part it can show is a line cut in two by the restart."""

    def test_half_a_line_from_before_a_restart_is_not_completed_after_it(self):
        mega = FakeMega(FakeClock())
        mega.receive(b"FW")      # half a token, then the board restarts
        mega._boot()
        mega.receive(b"D\n")     # the rest of it: not FWD any more
        self.assertEqual(mega.motor_state, "HALT")

    def test_an_oversize_line_from_before_a_restart_is_forgotten(self):
        mega = FakeMega(FakeClock())
        mega.receive(b"X" * 20)  # inside an oversize line, then the board restarts
        mega._boot()
        mega.receive(b"FWD\n")
        self.assertEqual(mega.motor_state, "FWD")


class TestMegaRestartWhileDriving(unittest.TestCase):
    """Adversarial review, Sat Nov 14: run.py --teleop kept sending BACK through a Mega
    restart, so the base moved again by itself as soon as setup() had ended."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = SimWorld(self.tmp.name, enable_drive=True)
        self.keys = Keys()
        self.w.runner.teleop = Teleop(self.w.clock)
        self.w.runner.keyboard = self.keys
        self.w.run_until(3.)

    def step(self, text):
        self.keys.text = text
        err = io.StringIO()
        with redirect_stderr(err):
            out = self.w.step()
        return out, err.getvalue()

    def test_a_mega_restart_latches_teleop_until_the_operator_resumes(self):
        w = self.w
        self.step("r")
        self.step("s")
        self.assertEqual(w.mega.motor_state, "BACK")
        w.mega._boot()   # the board restarts (brownout, reset button): motors off, boot replies
        self.assertEqual(w.mega.motor_state, "HALT")
        seen, text = [], ""
        t0 = w.clock.now()
        while w.clock.now() < t0 + 1.0:   # the operator still holds s and presses no r
            out, err = self.step("s")
            text += err
            seen.append((round(w.clock.now() - t0, 2), w.mega.motor_state, out.drive["action"],
                         w.runner.teleop.latched))
        self.assertTrue(all(motor == "HALT" for _, motor, _, _ in seen),
                        "the base reversed again after a Mega restart with no resume key: %r"
                        % (seen[:3],))
        self.assertTrue(all(latched for _, _, _, latched in seen), seen[:3])
        self.assertEqual(text.count("the Mega restarted"), 1, text)   # said once, not per tick
        self.step("r")                    # an explicit resume drives again
        self.step("s")
        self.assertEqual(w.mega.motor_state, "BACK")

    def test_the_first_boot_reply_prints_no_restart_warning(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = SimWorld(tmp.name, enable_drive=True)
        w.runner.teleop = Teleop(w.clock)
        w.runner.keyboard = Keys()
        err = io.StringIO()
        with redirect_stderr(err):
            w.run_until(3.)
        self.assertNotIn("restarted", err.getvalue())


if __name__ == "__main__":
    unittest.main()
