"""Final pass: close before reopen, shutdown HOLD under signals, and
forced HOLD from bearing/gate poll errors. SYNTHETIC; no real signals."""

import errno
import io
import shutil
import signal
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.serial_link import FakeTransport
from controller.state_machine import HOLD, SEARCH, TRIGGERED


class Exclusive:
    """Fake exclusive port: opening fails while another instance is open
    (like flock EAGAIN with pyserial exclusive=True)."""

    open_count = 0

    def __init__(self, inner, fail=False):
        if Exclusive.open_count:
            raise OSError(errno.EAGAIN, "port busy (exclusive)")
        Exclusive.open_count += 1
        self.inner, self.fail, self.closed = inner, fail, False

    def read(self):
        if self.fail:
            raise OSError(errno.EIO, "device gone")
        return self.inner.read()

    def write(self, data):
        if self.fail:
            raise OSError(errno.EIO, "device gone")
        self.inner.write(data)

    def close(self):
        if not self.closed:
            self.closed = True
            Exclusive.open_count -= 1


class TempDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-final-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        Exclusive.open_count = 0


class TestCloseBeforeReopen(TempDir):
    def test_reopen_closes_old_exclusive_port_first(self):
        w = SimWorld(self.dir)
        w.run_until(3.0)
        good = w.transport
        old = Exclusive(good, fail=True)
        w.link.transport = old
        w.link.reader._buf = b'{"type":"son'  # partial line from the dead port
        opened = []

        def reopen():
            good.peer._boot()  # opening the port resets the Mega (DTR)
            t = Exclusive(good)
            opened.append(t)
            return t

        w.runner.reopen = reopen
        with redirect_stderr(io.StringIO()):
            self.assertEqual(w.step().state, HOLD)
        self.assertTrue(old.closed)
        self.assertEqual(len(opened), 1)
        self.assertIs(w.link.transport, opened[0])
        self.assertEqual(w.link.reader._buf, b"")
        self.assertEqual(w.runner.errors.get("reopen", 0), 0)
        w.run_until(w.clock.now() + 3.0)
        self.assertEqual(w.history[-1][1].state, SEARCH)


def raiser(*a, **k):
    raise RuntimeError("injected")


class TestPollErrorRestartsHoldTimer(TempDir):
    def check(self, state, attr, after=SEARCH, **kw):
        w = SimWorld(self.dir, **kw)
        w.run_until(5.0)
        self.assertEqual(w.history[-1][1].state, state)
        feed = getattr(w, attr)
        feed.poll = raiser
        with redirect_stderr(io.StringIO()):
            out = w.step()
        del feed.poll
        self.assertEqual((out.state, out.mega_cmd), (HOLD, "HOLD"), (state, attr))
        t_fault = w.clock.now()
        w.run_until(t_fault + 1.9)
        self.assertEqual(w.history[-1][1].state, HOLD, (state, attr))
        w.run_until(t_fault + 2.2)
        self.assertEqual(w.history[-1][1].state, after, (state, attr))

    def test_search(self):
        for attr in ("bearing_feed", "gate_feed"):
            self.check(SEARCH, attr)

    def test_triggered(self):
        for attr in ("bearing_feed", "gate_feed"):
            # The burst is still on, so SEARCH picks it up again at once.
            self.check(TRIGGERED, attr, after=TRIGGERED, sound_at=3.0)


class LiveHarness(TempDir):
    """Runs run.py live() with every device faked and signal.signal patched."""

    def run_live(self, hold_raises=False):
        import run
        from controller import audio as audio_mod
        from controller import clock as clock_mod
        from controller import serial_link

        clock = FakeClock(0.0)
        events = []
        state = {"stopping": False, "n": 0}

        class Recording(FakeTransport):
            def write(self, data):
                events.append(("write", bytes(data)))
                if hold_raises and state["stopping"] and data == b"HOLD\n":
                    raise KeyboardInterrupt  # a second signal mid-HOLD
                super().write(data)

            def close(self):
                events.append(("close", "link"))

        def fake_serial(port, baud=115200):
            return Recording(FakeMega(clock))

        class Audio(audio_mod.SyntheticAudioSource):
            def stop(self):
                events.append(("close", "audio"))

        def fake_sleep(dt):
            clock.advance(dt)
            state["n"] += 1
            if state["n"] == 5:
                state["stopping"] = True
                raise KeyboardInterrupt

        def fake_signal(sig, handler):
            events.append(("signal", sig, handler))
            return signal.SIG_DFL

        with mock.patch.object(serial_link, "SerialTransport", fake_serial), \
                mock.patch.object(audio_mod, "MicAudioSource",
                                  lambda c, **kw: Audio(clock)), \
                mock.patch.object(clock_mod, "MonotonicClock", lambda: clock), \
                mock.patch.object(run.time, "sleep", fake_sleep), \
                mock.patch.object(run.signal, "signal", fake_signal), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = run.main(["--port", "/dev/fake", "--run-id", "brain-x",
                             "--receiver-dir", self.dir, "--log-dir", self.dir])
        return code, events, run


class TestLiveSignals(LiveHarness):
    def test_installs_term_and_hup_handlers(self):
        code, events, run = self.run_live()
        self.assertEqual(code, 0)
        installs = [e for e in events if e[0] == "signal" and e[2] is run.interrupt_handler]
        self.assertIn(signal.SIGTERM, [e[1] for e in installs])
        if hasattr(signal, "SIGHUP"):
            self.assertIn(signal.SIGHUP, [e[1] for e in installs])
        first_write = next(i for i, e in enumerate(events) if e[0] == "write")
        first_install = next(i for i, e in enumerate(events)
                             if e[0] == "signal" and e[2] is run.interrupt_handler)
        self.assertLess(first_install, first_write)

    def test_shutdown_ignores_signals_then_holds_then_restores(self):
        code, events, run = self.run_live()
        self.assertEqual(code, 0)
        ignores = [i for i, e in enumerate(events) if e[0] == "signal" and e[2] is signal.SIG_IGN]
        ignored = {events[i][1] for i in ignores}
        self.assertTrue({signal.SIGINT, signal.SIGTERM} <= ignored)
        if hasattr(signal, "SIGHUP"):
            self.assertIn(signal.SIGHUP, ignored)
        hold = max(i for i, e in enumerate(events) if e == ("write", b"HOLD\n"))
        closes = [i for i, e in enumerate(events) if e[0] == "close"]
        restores = [i for i, e in enumerate(events) if e[0] == "signal"
                    and e[2] is not signal.SIG_IGN and i > max(ignores)]
        self.assertLess(max(ignores), hold)
        self.assertTrue(closes and min(closes) > hold)
        self.assertTrue(restores and min(restores) > max(closes))
        self.assertEqual({e[1] for e in events if e[0] == "close"}, {"link", "audio"})

    def test_interrupt_during_final_hold_is_contained(self):
        code, events, run = self.run_live(hold_raises=True)
        self.assertEqual(code, 0)
        self.assertIn(("close", "link"), events)
        self.assertIn(("close", "audio"), events)


if __name__ == "__main__":
    unittest.main()
