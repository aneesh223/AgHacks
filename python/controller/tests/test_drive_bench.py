"""SYNTHETIC checks for the PROPOSED manual drive bench (drive_bench.py). All timings are DESIGN.

The bench is keys to drive tokens and nothing else: no phone, no microphone, no state machine.
These checks pin what still stops the base there: arming, space, key release, a stalled loop,
a keyboard or serial fault, quitting, and the Mega's own deadman.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import drive_bench
from controller import protocol
from controller.clock import FakeClock
from controller.fakes import FakeMega
from controller.serial_link import FakeTransport, MegaLink


class Keys:
    def __init__(self):
        self.text = ""
        self.error = None

    def poll(self):
        if self.error:
            raise self.error
        text, self.text = self.text, ""
        return text


class OldSketch(FakeMega):
    """Behaves like the sketch before the host parser existed: sonar and heartbeat only."""

    def _boot(self):
        self.state, self.motor_state, self.last_drive = "HOLD", "HALT", None

    def receive(self, data):
        self.tick()


class BenchCase(unittest.TestCase):
    mega_cls = FakeMega

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = FakeClock()
        self.mega = self.mega_cls(self.clock)
        self.transport = FakeTransport(self.mega)
        self.link = MegaLink(self.transport, self.clock, self.tmp.name, source="SYNTHETIC")
        self.keys = Keys()
        self.lines = []
        self.bench = drive_bench.Bench(self.clock, self.link, self.keys, out=self.lines.append)

    def step(self, text="", dt=.02):
        self.keys.text = text
        self.clock.advance(dt)
        with redirect_stderr(io.StringIO()):
            return self.bench.tick()

    def hold(self, key, seconds):
        end = self.clock.now() + seconds
        while self.clock.now() < end - 1e-9:
            self.assertTrue(self.step(key))

    def written(self):
        return b"".join(self.transport.written)

    def arm(self):
        self.step()            # first poll reads the boot reply
        self.assertTrue(self.step("r"))


class TestBenchDrives(BenchCase):
    def test_unarmed_keys_send_no_motion(self):
        self.step()
        self.hold("w", .5)
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertNotIn(b"FWD\n", self.written())

    def test_arm_then_each_key_drives_and_the_mega_confirms(self):
        self.arm()
        for key, token in (("w", "FWD"), ("a", "LEFT"), ("d", "RIGHT")):
            self.step(key)
            self.assertEqual(self.mega.motor_state, token)
        if "BACK" in protocol.DRIVE_TOKENS:
            self.step("s")
            self.assertEqual(self.mega.motor_state, "BACK")
        self.step(" ")
        self.assertEqual(self.mega.motor_state, "HALT")

    def test_holding_a_key_keeps_the_deadman_fed(self):
        self.arm()
        self.hold("w", 2.0)
        self.assertEqual(self.mega.motor_state, "FWD")
        self.assertNotIn(b'"cause":"deadman"', b"".join(self.mega.sent_lines))

    def test_release_halts_within_the_key_timeout_and_stays_armed(self):
        self.arm()
        self.step("w")
        self.hold("", .32)   # DESIGN .3 s key freshness
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertIn(b"HALT\n", self.written().split(b"FWD\n")[-1])
        self.step("w")
        self.assertEqual(self.mega.motor_state, "FWD")

    def test_space_halts_and_needs_arming_again(self):
        self.arm()
        self.step("w")
        self.step(" w")       # space wins the batch
        self.assertEqual(self.mega.motor_state, "HALT")
        self.hold("w", .3)
        self.assertEqual(self.mega.motor_state, "HALT")
        self.step("r")
        self.step("w")
        self.assertEqual(self.mega.motor_state, "FWD")

    def test_a_stalled_loop_discards_the_keys_it_wakes_up_with(self):
        for batch in ("w", "r", "rw"):
            with self.subTest(batch=batch):
                self.setUp()
                self.arm()
                self.step("w")
                start = len(self.transport.written)
                self.step(batch, dt=2.0)   # SYNTHETIC stall, longer than the poll bound
                self.assertNotIn(b"FWD\n", b"".join(self.transport.written[start:]))
                self.step("w")
                self.assertNotEqual(self.mega.motor_state, "FWD")   # latched: needs r again

    def test_only_drive_tokens_ever_reach_the_mega(self):
        self.arm()
        self.hold("w", .5)
        self.hold("a", .3)
        self.step(" ")
        allowed = {t.encode("ascii") for t in protocol.DRIVE_TOKENS}
        sent = set(self.written().split(b"\n")) - {b""}
        self.assertTrue(sent)
        self.assertLessEqual(sent, allowed)   # never TREAT, HOLD, STOP or PING

    def test_unknown_keys_halt(self):
        self.arm()
        self.step("w")
        self.step("x" if "BACK" not in protocol.DRIVE_TOKENS else "z")
        self.assertEqual(self.mega.motor_state, "HALT")


class TestBenchFaults(BenchCase):
    def test_keyboard_fault_halts_and_ends_the_run(self):
        self.arm()
        self.step("w")
        self.keys.error = OSError("terminal gone")
        self.clock.advance(.02)
        with redirect_stderr(io.StringIO()) as err:
            self.assertFalse(self.bench.tick())
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertIn("keyboard", err.getvalue())

    def test_serial_write_fault_ends_the_run(self):
        self.arm()
        self.step("w")

        def broken(data):
            raise OSError("write failed")
        self.transport.write = broken
        self.clock.advance(.12)   # the next repeat is due
        self.keys.text = "w"
        with redirect_stderr(io.StringIO()) as err:
            self.assertFalse(self.bench.tick())
        self.assertIn("serial", err.getvalue())

    def test_serial_read_fault_ends_the_run_with_a_halt(self):
        self.arm()
        self.step("w")

        def broken():
            raise OSError("read failed")
        self.transport.read = broken
        self.clock.advance(.02)
        self.keys.text = "w"
        with redirect_stderr(io.StringIO()):
            self.assertFalse(self.bench.tick())
        self.assertEqual(self.mega.motor_state, "HALT")

    def test_quit_key_halts_and_ends_the_run(self):
        self.arm()
        self.step("w")
        self.assertFalse(self.step("q"))
        self.assertEqual(self.mega.motor_state, "HALT")

    def test_close_always_sends_a_final_halt(self):
        self.arm()
        self.step("w")
        with redirect_stderr(io.StringIO()):
            self.bench.close()
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertTrue(self.written().endswith(b"HALT\n"))


class TestBenchReviewFindings(BenchCase):
    """Codex CLI review of the first version (Sat Nov 14)."""

    def test_a_slow_serial_poll_discards_the_keys_read_before_it(self):
        self.arm()
        real = self.link.poll

        def slow():
            self.clock.advance(.2)   # SYNTHETIC: the sonar log write blocks on a slow disk
            return real()
        self.link.poll = slow
        start = len(self.transport.written)
        self.keys.text = "w"
        self.clock.advance(.02)
        with redirect_stderr(io.StringIO()):
            self.bench.tick()
        self.assertNotIn(b"FWD\n", b"".join(self.transport.written[start:]))
        self.link.poll = real
        self.step("w")
        self.assertNotEqual(self.mega.motor_state, "FWD")   # latched: needs r again

    def test_a_cut_cable_is_reported_even_after_an_earlier_confirmation(self):
        self.arm()
        self.hold("w", .3)
        self.assertNotIn("has not confirmed", "\n".join(self.lines))
        self.transport.cut = True   # SYNTHETIC pulled cable: no reply can arrive
        self.hold("w", .8)
        text = "\n".join(self.lines)
        self.assertIn("has not confirmed", text)
        self.assertIn("no reply", self.lines[-1])

    def test_an_old_sketch_is_called_out_before_any_motion(self):
        mega = OldSketch(self.clock)
        self.transport.peer = mega
        self.hold("", 3.8)   # boot wait, then HALT repeats that nothing confirms
        self.assertIn("has not confirmed HALT", "\n".join(self.lines))

    def test_quit_survives_a_stalled_batch(self):
        self.arm()
        self.step("w")
        self.assertFalse(self.step("q", dt=2.0))
        self.assertEqual(self.mega.motor_state, "HALT")


class TestBenchBootAndOldFirmware(BenchCase):
    mega_cls = OldSketch

    def test_nothing_is_sent_while_waiting_for_the_boot_reply(self):
        end = self.clock.now() + 2.9      # DESIGN boot wait 3.0 s, as in the controller
        while self.clock.now() < end:
            self.step("r")
            self.step("w")
        self.assertEqual(self.transport.written, [])
        self.hold("", .2)
        self.step("r")
        self.step("w")
        self.assertIn(b"FWD\n", self.written())

    def test_a_board_that_does_not_confirm_is_called_out(self):
        self.hold("", 3.1)
        self.step("r")
        self.hold("w", .8)
        text = "\n".join(self.lines)
        self.assertIn("has not confirmed", text)
        self.assertIn("FWD", text)


class TestBenchOutput(BenchCase):
    def test_every_line_is_labelled_and_reports_what_the_mega_says(self):
        self.arm()
        self.hold("w", .3)
        self.step(" ")
        self.assertTrue(self.lines)
        self.assertTrue(all(line.startswith("UNTESTED") for line in self.lines), self.lines)
        text = "\n".join(self.lines)
        self.assertIn("keys=FWD", text)
        self.assertIn("mega=FWD", text)
        self.assertIn("mega=HALT", text)
        self.assertNotIn("has not confirmed", text)

    def test_status_lines_are_printed_on_change_not_every_tick(self):
        self.arm()
        self.hold("w", 2.0)
        self.assertLess(len(self.lines), 8)


class TestBenchCli(unittest.TestCase):
    def call(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = drive_bench.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_needs_a_port(self):
        code, _, err = self.call([])
        self.assertEqual(code, 2)
        self.assertIn("--port", err)

    def test_needs_a_terminal(self):
        from unittest import mock
        with mock.patch("sys.stdin", io.StringIO()):   # never a terminal, wherever the suite runs
            code, _, err = self.call(["--port", "/dev/null-x"])
        self.assertEqual(code, 2)
        self.assertIn("terminal", err)


if __name__ == "__main__":
    unittest.main()
