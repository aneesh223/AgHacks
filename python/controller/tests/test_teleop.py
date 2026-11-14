"""SYNTHETIC drive checks on fake clocks/devices. All timings are DESIGN."""

import io
import json
import os
import pty
import signal
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import contract_check
import run
from controller import protocol
from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.serial_link import FakeTransport
from controller.state_machine import Output


class TestDriveDevice(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.mega = FakeMega(self.clock)

    def test_boot_tokens_and_gate_independence(self):
        self.assertEqual(getattr(self.mega, "motor_state", None), "HALT")
        for token in ("FWD", "LEFT", "RIGHT", "HALT"):
            self.assertEqual(protocol.parse_host_line((token + "\r\n").encode()), token)
            self.mega.receive(protocol.encode_host(token))
            self.assertEqual(self.mega.motor_state, token)
            self.assertEqual(self.mega.state, "HOLD")
        self.mega.receive(b"FWD\nSTOP\n")
        self.assertEqual(self.mega.motor_state, "FWD")
        self.assertEqual(self.mega.state, "STOP")

    def test_deadman_is_not_kept_alive_by_gate_or_ping(self):
        self.mega.receive(b"FWD\n")
        self.clock.advance(.499)
        self.mega.receive(b"PING\nHOLD\n")
        self.assertEqual(getattr(self.mega, "motor_state", None), "FWD")
        self.clock.advance(.001)
        self.mega.tick()
        self.assertEqual(self.mega.motor_state, "HALT")

    def test_malformed_and_oversize_halt_and_halt_wins(self):
        for line in (b"left\n", b" LEFT\n", b"FWD\r\r\n", b"X" * 20 + b"\n"):
            self.mega.receive(b"FWD\n" + line)
            self.assertEqual(getattr(self.mega, "motor_state", None), "HALT")
        self.mega.receive(b"LEFT\nRIGHT\nHALT\nPING\nTREAT\n")
        self.assertEqual(self.mega.motor_state, "HALT")

    def test_reset_halts_motor_and_reports_boot(self):
        self.mega.receive(b"FWD\n")
        self.mega.drain()
        self.mega._boot()
        self.assertEqual(getattr(self.mega, "motor_state", None), "HALT")
        replies = [json.loads(x) for x in self.mega.drain().splitlines()]
        self.assertIn(dict(type="drive", t_ms=0, state="HALT", cause="boot"), replies)


class TestTeleopLogic(unittest.TestCase):
    def setUp(self):
        from controller.teleop import Teleop
        self.clock = FakeClock()
        self.teleop = Teleop(self.clock)
        self.search = Output("SEARCH", "HOLD", None)

    def test_keys_freshness_repeat_and_immediate_halt(self):
        t = self.teleop
        self.assertEqual(t.update(self.search, "r"), "HALT")
        self.assertEqual(t.update(self.search, "w"), "FWD")
        self.clock.advance(.099)
        self.assertIsNone(t.update(self.search, "w"))
        self.clock.advance(.001)
        self.assertEqual(t.update(self.search), "FWD")
        self.clock.advance(.298)
        self.assertEqual(t.update(self.search), "FWD")
        self.clock.advance(.001)
        self.assertEqual(t.update(self.search), "HALT")
        self.assertEqual(t.update(self.search, "a"), "LEFT")
        self.assertEqual(t.update(self.search, "d"), "RIGHT")
        self.assertEqual(t.update(self.search, " w"), "HALT")

    def test_every_non_search_state_and_fault_latches_until_resume(self):
        for state in ("TRIGGERED", "APPROACH", "ARRIVED", "HOLD", "SEARCH"):
            t = self.teleop
            t.update(self.search, "r")
            t.update(self.search, "w")
            self.assertEqual(t.update(Output(state, "HOLD", None), "w",
                                      failed=state == "SEARCH"), "HALT")
            self.clock.advance(.1)
            self.assertNotEqual(t.update(self.search, "w"), "FWD")
            t.update(self.search, "r")
            self.assertEqual(t.update(self.search, "w"), "FWD")

    def test_reasons_and_reader_loss_block_keys(self):
        t = self.teleop
        t.update(self.search, "r")
        t.update(self.search, "w")
        self.assertEqual(t.update(Output("SEARCH", "HOLD", None, ("stale",)), "w"), "HALT")
        self.clock.advance(.1)
        self.assertEqual(t.update(self.search, "rw", failed=True), "HALT")

    def test_repeat_deadline_with_uneven_control_period(self):
        t = self.teleop
        t.update(self.search, "r")
        sent = []
        while self.clock.now() < .31:
            token = t.update(self.search, "w")
            if token:
                sent.append(round(self.clock.now(), 3))
            self.clock.advance(t.wait_s(.06))
        self.assertEqual(sent, [0., .1, .2, .3])


class TestKeyboard(unittest.TestCase):
    def test_tty_nonblocking_read_restore_and_eof(self):
        from controller.teleop import Keyboard
        import termios
        master, slave = pty.openpty()
        try:
            before = termios.tcgetattr(slave)
            with os.fdopen(os.dup(slave)) as stream:
                with Keyboard(stream) as keyboard:
                    self.assertEqual(keyboard.poll(), "")
                    os.write(master, b"wad r")
                    self.assertEqual(keyboard.poll(), "wad r")
                after = termios.tcgetattr(slave)
                # macOS sets PENDIN internally when canonical input is restored.
                after[3] &= ~getattr(termios, "PENDIN", 0)
                before[3] &= ~getattr(termios, "PENDIN", 0)
                self.assertEqual(after, before)
                with Keyboard(stream) as keyboard:
                    os.close(master)
                    master = None
                    with self.assertRaises((EOFError, OSError)):
                        keyboard.poll()
        finally:
            if master is not None:
                os.close(master)
            os.close(slave)

    def test_non_tty_refused(self):
        from controller.teleop import Keyboard
        with tempfile.TemporaryFile(mode="w+") as stream:
            with self.assertRaisesRegex(ValueError, "terminal"):
                with Keyboard(stream):
                    pass


class Keys:
    def __init__(self):
        self.text = ""
        self.error = None

    def poll(self):
        if self.error:
            raise self.error
        text, self.text = self.text, ""
        return text


class TestTeleopRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def world(self, **kw):
        from controller.teleop import Teleop
        w = SimWorld(self.tmp.name, enable_drive=True, **kw)
        self.keys = Keys()
        w.runner.teleop = Teleop(w.clock)
        w.runner.keyboard = self.keys
        w.run_until(3.)
        self.keys.text = "r"
        w.step()
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")
        return w

    def test_sound_halts_then_explicit_resume_returns_to_search(self):
        w = self.world(sound_at=4.)
        while w.clock.now() < 4.2:
            self.keys.text = "w"
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertNotEqual(w.machine.state, "SEARCH")
        w.audio.onset_s = None
        # Replace the source with quiet, non-silent SYNTHETIC audio.
        from controller.audio import SyntheticAudioSource
        w.runner.audio = SyntheticAudioSource(w.clock, onset_s=None)
        w.runner.audio.start()
        w.run_until(5.)
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.text = "r"
        w.step()
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.machine.state, "SEARCH")
        self.assertEqual(w.mega.motor_state, "FWD")

    def test_each_component_error_halts_in_same_tick(self):
        for component, method in (("phone_feed", "poll"), ("bearing_feed", "poll"),
                                  ("gate_feed", "poll"), ("audio", "poll"),
                                  ("trigger", "process"), ("link", "poll")):
            w = self.world()
            with mock.patch.object(getattr(w, component), method, side_effect=OSError("lost")), \
                    redirect_stderr(io.StringIO()):
                w.step()
            self.assertEqual(w.mega.motor_state, "HALT", component)

    def test_keyboard_loss_stays_halted_and_no_teleop_never_writes_drive(self):
        w = self.world()
        self.keys.error = EOFError("keyboard lost")
        with redirect_stderr(io.StringIO()):
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.error, self.keys.text = None, "rw"
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        for enabled in (False, True):
            w = SimWorld(self.tmp.name, enable_drive=enabled, sound_at=4., bearing_at=5.)
            w.run_until(10.)
            self.assertTrue(all(x not in (b"FWD\n", b"LEFT\n", b"RIGHT\n", b"HALT\n")
                                for x in w.transport.written))

    def test_drive_write_failure_attempts_halt_and_latches(self):
        w = self.world()
        original = w.link.send
        sent = []
        def send(token):
            sent.append(token)
            if token == "FWD":
                raise OSError("partial drive write")
            return original(token)
        self.keys.text = "w"
        w.clock.advance(.1)
        with mock.patch.object(w.link, "send", send), redirect_stderr(io.StringIO()):
            w.step()
        self.assertIn("HALT", sent)
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_logging_error_halts_and_latches(self):
        w = self.world()
        w.runner.last = None
        w.runner.event_log_path = "/dev/null/cannot-write.jsonl"
        self.keys.text = "w"
        with redirect_stderr(io.StringIO()):
            out = w.step()
        self.assertEqual(out.state, "HOLD")
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_urgent_halt_precedes_gate_write(self):
        w = self.world()
        w.runner.scheduler.invalidate()
        with mock.patch.object(w.trigger, "active", return_value=True):
            start = len(w.transport.written)
            w.step()
        self.assertEqual(w.transport.written[start], b"HALT\n")

    def test_drive_send_does_not_use_snapshot_before_blocking_gate_write(self):
        w = self.world()
        original = w.link.send
        def send(token):
            if token == "PING":
                w.clock.advance(.6)
            return original(token)
        w.clock.advance(.1)
        w.runner.scheduler.invalidate()
        self.keys.text = "w"
        start = len(w.transport.written)
        with mock.patch.object(w.link, "send", send):
            w.step()
        self.assertEqual(w.transport.written[start], b"FWD\n")
        self.assertEqual(w.mega.motor_state, "HALT")  # deadman during blocked I/O

    def test_key_age_is_from_reader_not_from_end_of_slow_input_poll(self):
        w = self.world()
        original = w.phone_feed.poll
        def poll():
            w.clock.advance(.4)
            return original()
        self.keys.text = "w"
        start = len(w.transport.written)
        with mock.patch.object(w.phone_feed, "poll", poll):
            w.step()
        self.assertNotIn(b"FWD\n", w.transport.written[start:])
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_display_reports_teleop_token_and_no_autonomous_approach_drive(self):
        w = self.world(sound_at=4., bearing_at=5.)
        self.assertEqual(w.runner.last.drive["action"], "FWD")
        w.run_until(7.)
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertEqual(w.runner.last.drive["action"], "HALT")

    def test_cli_requirements_and_warning(self):
        for argv, message in ((["--teleop", "--simulate"], "--enable-drive"),
                              (["--teleop", "--enable-drive"], "--port"),
                              (["--teleop", "--enable-drive", "--simulate"], "terminal")):
            with mock.patch.object(run.sys, "stdin", io.StringIO()), \
                    redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                code = run.main(argv + ["--log-dir", self.tmp.name])
            self.assertEqual(code, 2)
            self.assertIn(message, err.getvalue())
            self.assertNotIn("NO MOTOR BASE EXISTS", err.getvalue())

    def test_simulation_teleop_cleanup_and_warning(self):
        from controller import fakes, teleop
        worlds = []
        def world(*args, **kw):
            w = SimWorld(*args, **kw)
            worlds.append(w)
            return w
        for interrupt in (False, True):
            keys = mock.MagicMock()
            keys.__enter__.return_value = Keys()
            with mock.patch.object(teleop, "Keyboard", return_value=keys), \
                    mock.patch.object(fakes, "SimWorld", world), \
                    mock.patch.object(run.time, "sleep", side_effect=KeyboardInterrupt if interrupt else None), \
                    redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                code = run.main(["--simulate", "--teleop", "--enable-drive", "--seconds", ".2",
                                 "--log-dir", self.tmp.name])
            self.assertEqual(code, 0)
            self.assertIn("UNTESTED", err.getvalue())
            self.assertIn("within reach of the base power switch", err.getvalue())
            self.assertNotIn("NO MOTOR BASE EXISTS", err.getvalue())
            self.assertEqual(worlds[-1].transport.written[-1], b"HALT\n")

    def test_live_halts_on_normal_exception_and_signals_and_start_failure(self):
        from controller import audio, clock, serial_link
        for exit_kind in (None, RuntimeError, KeyboardInterrupt, signal.SIGTERM,
                          signal.SIGHUP, "audio_start", "keyboard"):
            c = FakeClock()
            transport = FakeTransport(FakeMega(c))
            keys = Keys()
            source = audio.SyntheticAudioSource(c)
            def sleep(dt):
                c.advance(dt)
                if exit_kind in (signal.SIGTERM, signal.SIGHUP):
                    run.interrupt_handler(exit_kind, None)
                elif exit_kind == "keyboard":
                    keys.error = EOFError("lost")
                elif isinstance(exit_kind, type):
                    raise exit_kind()
            args = run.parse_args(["--teleop", "--enable-drive", "--port", "/dev/fake",
                                   "--run-id", "brain-x", "--seconds", ".2",
                                   "--receiver-dir", self.tmp.name, "--log-dir", self.tmp.name])
            with mock.patch.object(clock, "MonotonicClock", lambda: c), \
                    mock.patch.object(serial_link, "SerialTransport", lambda port: transport), \
                    mock.patch.object(audio, "MicAudioSource", lambda clock: source), \
                    mock.patch.object(run.time, "sleep", sleep), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                if exit_kind == "audio_start":
                    source.start = mock.Mock(side_effect=audio.MicUnavailable("no mic"))
                try:
                    run.live(args, keyboard=keys)
                except RuntimeError:
                    self.assertIs(exit_kind, RuntimeError)
            self.assertIn(b"HALT\n", transport.written, str(exit_kind))
            self.assertEqual(transport.peer.motor_state, "HALT")


class TestDriveContract(unittest.TestCase):
    def test_failed_cleanup_halt_is_reported_and_port_closed(self):
        from controller import contract
        c = FakeClock()
        class Lost(FakeTransport):
            closed = False
            def write(self, data):
                if data == b"HALT\n":
                    raise OSError("lost")
                super().write(data)
            def close(self):
                self.closed = True
        transport = Lost(FakeMega(c))
        h = contract.Harness(lambda: transport, c, c.advance)
        results = contract.run_drive(h, contract_check.load_vectors())
        self.assertTrue(transport.closed)
        self.assertTrue(any(not r.ok and "cleanup" in r.name for r in results))

    def test_drive_group_independent_of_decisions_and_detects_no_deadman(self):
        class DriveOnly(FakeMega):
            def _reply(self, cause):
                pass
        c = FakeClock()
        from controller import contract
        h = contract.Harness(lambda: FakeTransport(DriveOnly(c)), c, c.advance)
        results = contract.run_drive(h, contract_check.load_vectors())
        self.assertTrue(results)
        self.assertFalse([r for r in results if not r.ok], results)
        class NoDeadman(DriveOnly):
            def _drive_deadman(self, now):
                pass
        h = contract.Harness(lambda: FakeTransport(NoDeadman(c)), c, c.advance)
        results = contract.run_drive(h, contract_check.load_vectors())
        self.assertTrue(any(not r.ok and "deadman" in r.name for r in results))

    def test_drive_vectors_and_status_validation(self):
        vectors = contract_check.load_vectors()
        self.assertEqual(vectors.get("drive_tokens"), ["FWD", "LEFT", "RIGHT", "HALT"])
        for case in vectors["drive_to_mega_valid"]:
            self.assertEqual(protocol.parse_host_line(case["line"].encode()), case["token"])
        for state, cause in (("HALT", "boot"), ("LEFT", "cmd"), ("HALT", "deadman")):
            msg = protocol.parse_mega_line(json.dumps(dict(type="drive", t_ms=0,
                                                          state=state, cause=cause)))
            self.assertEqual((msg.state, msg.cause), (state, cause))
        for field, value in (("state", "STOP"), ("cause", "watchdog"), ("state", [])):
            obj = dict(type="drive", t_ms=0, state="HALT", cause="cmd")
            obj[field] = value
            with self.assertRaises(protocol.ProtocolError):
                protocol.parse_mega_line(json.dumps(obj))


if __name__ == "__main__":
    unittest.main()
