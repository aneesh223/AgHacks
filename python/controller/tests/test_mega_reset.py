"""SYNTHETIC checks: a Mega that resets in the middle of a run. All timings are DESIGN.

Everything here runs on a FakeClock against FakeMega or a subclass of it. Nothing has run on
a board, a motor driver or a motor (UNTESTED on hardware).
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr

import drive_bench
from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.serial_link import FakeTransport, MegaLink
from controller.state_machine import HOLD, SEARCH
from controller.teleop import Teleop
from test_teleop import Keys

# The stock Mega 2560 bootloader (arduino:avr 1.8.8, bootloaders/stk500v2/stk500boot.c).
BOOT_WINDOW_S = 1.0    # it waits this long for a first byte: source comment "about 1 second",
#                        UNMEASURED
BYTE_TIMEOUT_S = 9.0   # after one byte it starts the sketch only after this long with no byte:
#                        COMPUTED by two reviewers from the shipped hex (8000001 passes of an
#                        18 cycle loop at 16 MHz); every byte restarts the count (source, lines
#                        494 to 520)
SETUP_DELAY_S = 0.5    # DESIGN, the sketch's delay(500) before its boot replies


class BootloaderMega(FakeMega):
    """FakeMega plus a hard reset into that bootloader. A SYNTHETIC model of a board that is
    ASSUMED to carry the stock bootloader; UNTESTED on hardware."""

    def __init__(self, clock, **kw):
        self.in_boot = False
        self.app_starts = 0
        self.eaten = 0
        super().__init__(clock, **kw)

    def _boot(self):
        self.app_starts += 1
        super()._boot()

    def hard_reset(self):
        """The reset button, a brownout, or the DTR pulse when a laptop opens the port."""
        self.in_boot, self.trapped = True, False
        self.reset_t, self.last_byte = self.clock.now(), None
        self.motor_state = "HALT"   # no sketch is running; the real pins float
        self._out = bytearray()

    def _start_app(self, t):
        self.in_boot = False
        self.boot_t = t - SETUP_DELAY_S   # t_ms is 500 at the boot replies
        self.alive, self.last_valid = False, None
        self.sonar_k = int(round(SETUP_DELAY_S / self.sonar_period)) + 1
        self.hb_k = 1
        self.readings = self.valid_readings = 0
        self._boot()

    def _boot_tick(self):
        now = self.clock.now()
        since, wait = ((self.last_byte, BYTE_TIMEOUT_S) if self.trapped
                       else (self.reset_t, BOOT_WINDOW_S))
        if now - since >= wait + SETUP_DELAY_S - 1e-9:
            self._start_app(now)

    def receive(self, data):
        if self.in_boot:
            self._boot_tick()
        if not self.in_boot:
            return super().receive(data)
        now = self.clock.now()
        if self.trapped or now - self.reset_t < BOOT_WINDOW_S - 1e-9:
            self.trapped, self.last_byte = True, now   # the bootloader took it as its own
        self.eaten += len(bytes(data))   # in the window or during setup(): never a host line

    def tick(self):
        if self.in_boot:
            self._boot_tick()
        if not self.in_boot:
            super().tick()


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


class TestBootloaderModel(unittest.TestCase):
    """The model itself: what makes the board in the next two classes hard to bring back."""

    def setUp(self):
        self.clock = FakeClock()
        self.mega = BootloaderMega(self.clock)

    def test_a_quiet_host_gets_the_sketch_back_after_the_window_and_setup(self):
        self.mega.hard_reset()
        self.clock.advance(BOOT_WINDOW_S + SETUP_DELAY_S - .01)
        self.mega.tick()
        self.assertTrue(self.mega.in_boot)
        self.clock.advance(.01)
        self.mega.tick()
        self.assertFalse(self.mega.in_boot)
        self.assertIn(b'"cause":"boot"', self.mega.drain())

    def test_host_bytes_hold_the_bootloader_for_as_long_as_they_keep_coming(self):
        self.mega.hard_reset()
        for _ in range(240):              # 60 s of PING every 250 ms (DESIGN), as the Runner sends
            self.clock.advance(.25)
            self.mega.receive(b"PING\n")
        self.assertTrue(self.mega.in_boot)
        self.assertEqual(self.mega.drain(), b"")
        self.clock.advance(BYTE_TIMEOUT_S + SETUP_DELAY_S)
        self.mega.tick()
        self.assertFalse(self.mega.in_boot)


class TestRunnerBringsBackAMegaHeldInItsBootloader(unittest.TestCase):
    """Adversarial review, Sat Nov 14 (P1): a Mega that reset in the middle of a run never ran
    its sketch again, because the Runner's own PING every 250 ms (DESIGN) held the bootloader.
    The Runner now reopens the port when the Mega has gone silent, which resets the board
    (the DTR line, ASSUMED) and keeps the laptop silent for the 3.0 s (DESIGN) boot wait."""

    def world(self, teleop):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = SimWorld(tmp.name, enable_drive=True, mega_cls=BootloaderMega, tick_s=.02)
        self.keys = Keys()
        if teleop:
            w.runner.teleop = Teleop(w.clock)
            w.runner.keyboard = self.keys
        self.reopens = []
        self.writes = []
        inner = w.transport.write

        def write(data):
            self.writes.append((w.clock.now(), bytes(data)))
            inner(data)
        w.transport.write = write

        def reopen():
            self.reopens.append(w.clock.now())
            w.mega.hard_reset()      # opening the port resets the Mega (DTR)
            return w.transport
        w.runner.reopen = reopen
        return w

    def run_until(self, w, t, key=""):
        self.err = getattr(self, "err", "")
        err = io.StringIO()
        with redirect_stderr(err):
            while w.clock.now() < t - 1e-9:
                self.keys.text = key
                w.step()
        self.err += err.getvalue()

    def check_recovery(self, teleop):
        w = self.world(teleop)
        self.run_until(w, 5.)
        self.assertEqual(w.history[-1][1].state, SEARCH)
        if teleop:
            self.run_until(w, 5.04, "r")
            self.run_until(w, 5.5, "s")
            self.assertEqual(w.mega.motor_state, "BACK")
        w.mega.hard_reset()               # brownout or reset button, USB still up
        t0 = w.clock.now()
        self.run_until(w, t0 + 10., "s")  # the operator keeps holding s
        self.assertFalse(w.mega.in_boot, "the sketch never came back: %d host bytes eaten by "
                         "the bootloader" % w.mega.eaten)
        self.assertEqual(w.mega.app_starts, 2)
        self.assertEqual(len(self.reopens), 1, self.reopens)
        self.assertLessEqual(self.reopens[0] - t0, 2.5)   # DESIGN stale limit 2.0 s plus slack
        # The model boots 1.5 s after the reset; the laptop must stay silent until then.
        quiet = [d for t, d in self.writes if self.reopens[0] <= t < self.reopens[0] + 1.4]
        self.assertEqual(quiet, [], "the laptop wrote while the Mega was booting")
        self.assertEqual(w.history[-1][1].state, SEARCH)
        self.assertEqual(w.mega.motor_state, "HALT")      # s is still held, no r pressed
        self.assertIn("reopening the port", self.err)
        if teleop:
            self.assertTrue(w.runner.teleop.latched)
            self.run_until(w, w.clock.now() + .04, "r")
            self.run_until(w, w.clock.now() + .2, "s")
            self.assertEqual(w.mega.motor_state, "BACK")
        return w

    def test_without_teleop(self):
        self.check_recovery(teleop=False)

    def test_with_teleop_and_a_held_key(self):
        self.check_recovery(teleop=True)

    def test_the_port_is_never_reopened_while_the_mega_keeps_talking(self):
        w = self.world(teleop=True)
        self.run_until(w, 30.)
        self.assertEqual(self.reopens, [])
        self.assertEqual(w.mega.app_starts, 1)

    def test_a_mega_that_stays_silent_is_retried_once_per_boot_wait_and_never_written_to(self):
        w = self.world(teleop=True)
        self.run_until(w, 5.)
        w.transport.cut = True            # no line arrives any more, whatever the laptop does
        self.run_until(w, 20.)
        gaps = [b - a for a, b in zip(self.reopens, self.reopens[1:])]
        self.assertGreaterEqual(len(self.reopens), 3)
        self.assertTrue(all(g >= 3.0 - 1e-9 for g in gaps), gaps)   # DESIGN boot wait
        after = [d for t, d in self.writes if t >= self.reopens[0]]
        self.assertEqual(after, [], "host bytes would hold the bootloader again")
        self.assertEqual(w.history[-1][1].state, HOLD)

    def test_a_port_that_never_carried_a_line_is_left_alone(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = SimWorld(tmp.name, cut_mega_at=0.)
        opened = []
        w.runner.reopen = lambda: opened.append(w.clock.now()) or w.transport
        with redirect_stderr(io.StringIO()):
            w.run_until(12.)
        self.assertEqual(opened, [])
        self.assertEqual(w.history[-1][1].state, HOLD)


class TestBenchBringsBackAMegaHeldInItsBootloader(unittest.TestCase):
    """The same reset under drive_bench.py, which sends a drive token every 100 ms (DESIGN),
    HALT included, and so held the bootloader too."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = FakeClock()
        self.mega = BootloaderMega(self.clock)
        self.transport = FakeTransport(self.mega)
        self.link = MegaLink(self.transport, self.clock, self.tmp.name, source="SYNTHETIC")
        self.keys = Keys()
        self.lines = []
        self.reopens = []
        self.writes = []
        inner = self.transport.write

        def write(data):
            self.writes.append((self.clock.now(), bytes(data)))
            inner(data)
        self.transport.write = write

    def reopen(self):
        self.reopens.append(self.clock.now())
        self.mega.hard_reset()           # opening the port resets the Mega (DTR)
        return self.transport

    def bench(self, reopen):
        self.b = drive_bench.Bench(self.clock, self.link, self.keys, out=self.lines.append,
                                   wall=self.clock.now, reopen=reopen)

    def step(self, text="", dt=.02):
        self.keys.text = text
        self.clock.advance(dt)
        with redirect_stderr(io.StringIO()):
            return self.b.tick()

    def hold(self, key, seconds):
        end = self.clock.now() + seconds
        while self.clock.now() < end - 1e-9:
            self.assertTrue(self.step(key))

    def drive_then_reset(self):
        self.step()
        self.step("r")
        self.hold("w", 1.)
        self.assertEqual(self.mega.motor_state, "FWD")
        self.mega.hard_reset()           # brownout or reset button, USB still up
        return self.clock.now()

    def test_the_bench_reopens_the_port_and_the_sketch_comes_back(self):
        self.bench(self.reopen)
        t0 = self.drive_then_reset()
        self.hold("w", 8.)               # the operator keeps holding w
        self.assertFalse(self.mega.in_boot, "the sketch never came back: %d host bytes eaten "
                         "by the bootloader" % self.mega.eaten)
        self.assertEqual(self.mega.app_starts, 2)
        self.assertEqual(len(self.reopens), 1, self.reopens)
        self.assertLessEqual(self.reopens[0] - t0, 1.5)   # DESIGN 1.0 s of silence plus slack
        self.assertEqual(self.mega.motor_state, "HALT")   # w is still held, no r pressed
        self.assertTrue(self.b.teleop.latched)
        text = "\n".join(self.lines)
        self.assertIn("no line from the Mega", text)
        self.assertIn("reopening the port", text)
        self.step("r")
        self.step("w")
        self.assertEqual(self.mega.motor_state, "FWD")

    def test_nothing_is_written_while_the_reopened_mega_boots(self):
        self.bench(self.reopen)
        self.drive_then_reset()
        self.hold("w", 4.)
        self.assertEqual(len(self.reopens), 1)
        # The model boots 1.5 s after the reset; the bench must stay silent until then.
        quiet = [d for t, d in self.writes if self.reopens[0] <= t < self.reopens[0] + 1.4]
        self.assertEqual(quiet, [])

    def test_a_mega_that_stays_silent_is_retried_once_per_boot_wait_and_never_written_to(self):
        self.bench(self.reopen)
        self.step()
        self.step("r")
        self.hold("w", 1.)
        self.transport.cut = True        # no line arrives any more, whatever the bench does
        self.hold("w", 12.)
        gaps = [b - a for a, b in zip(self.reopens, self.reopens[1:])]
        self.assertGreaterEqual(len(self.reopens), 3)
        self.assertTrue(all(g >= drive_bench.BOOT_WAIT_S - 1e-9 for g in gaps), gaps)
        after = [d for t, d in self.writes if t >= self.reopens[0]]
        self.assertEqual(after, [], "host bytes would hold the bootloader again")
        self.assertEqual("\n".join(self.lines).count("no line from the Mega"), 1)

    def test_a_port_that_cannot_be_reopened_ends_the_run_as_a_fault(self):
        def gone():
            raise OSError("SYNTHETIC: device not configured")
        self.bench(gone)
        self.drive_then_reset()
        alive = True
        for _ in range(100):
            alive = self.step("w")
            if not alive:
                break
        self.assertFalse(alive)
        self.assertTrue(self.b.fault)

    def test_a_port_that_never_carried_a_line_is_left_alone(self):
        self.transport.cut = True        # a wrong port: nothing ever arrives
        self.bench(self.reopen)
        self.hold("w", 12.)
        self.assertEqual(self.reopens, [])
        self.assertIn("start this program again", "\n".join(self.lines))

    def test_without_a_reopen_the_operator_is_told_to_start_the_bench_again(self):
        self.bench(None)
        self.drive_then_reset()
        self.hold("w", 1.5)
        text = "\n".join(self.lines)
        self.assertIn("no line from the Mega", text)
        self.assertIn("start this program again", text)


if __name__ == "__main__":
    unittest.main()
