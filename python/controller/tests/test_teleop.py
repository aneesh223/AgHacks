"""SYNTHETIC drive checks on fake clocks/devices. All timings are DESIGN."""

import io
import hashlib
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
        for token in ("FWD", "BACK", "LEFT", "RIGHT", "HALT"):
            self.assertEqual(protocol.parse_host_line((token + "\r\n").encode()), token)
            self.mega.receive((token + "\n").encode("ascii"))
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

    def test_fresh_teleop_starts_latched(self):
        self.assertEqual(self.teleop.update(self.search, "w"), "HALT")

    def test_resume_batch_cannot_also_drive(self):
        self.assertEqual(self.teleop.update(self.search, "rw"), "HALT")
        self.assertEqual(self.teleop.update(self.search, "w"), "FWD")

    def test_space_latches_until_resume(self):
        t = self.teleop
        t.update(self.search, "r")
        t.update(self.search, "w")
        self.assertEqual(t.update(self.search, " "), "HALT")
        self.clock.advance(.1)
        self.assertEqual(t.update(self.search, "w"), "HALT")

    def test_unknown_key_halts(self):
        t = self.teleop
        t.update(self.search, "r")
        t.update(self.search, "w")
        self.assertEqual(t.update(self.search, "x"), "HALT")

    def test_resume_in_hold_cannot_unlatch_for_next_search(self):
        self.teleop.update(Output("HOLD", "HOLD", None), "r")
        self.clock.advance(.1)  # DESIGN repeat deadline
        self.assertEqual(self.teleop.update(self.search, "w"), "HALT")

    def test_stale_read_resume_cannot_unlatch(self):
        self.clock.advance(.4)  # SYNTHETIC delayed update, beyond DESIGN freshness
        self.teleop.update(self.search, "r", key_rx=0.)
        self.clock.advance(.1)  # DESIGN repeat deadline
        self.assertEqual(self.teleop.update(self.search, "w"), "HALT")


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
        w.run_until(5.4)  # DESIGN: a full quiet second before resume
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.text = "r"
        w.step()
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.machine.state, "SEARCH")
        self.assertEqual(w.mega.motor_state, "FWD")

    def test_poll_stall_discards_motion_and_resume_batches(self):
        for batch in ("w", "r", "rw"):
            with self.subTest(batch=batch):
                w = self.world()
                if batch == "w":
                    w.run_until(w.clock.now() + .35)  # DESIGN release timeout, still unlatched
                else:
                    self.keys.text = " "
                    w.step()
                self.assertEqual(w.mega.motor_state, "HALT")
                self.keys.text = batch
                w.clock.advance(2.)  # SYNTHETIC loop stall
                start = len(w.transport.written)
                with redirect_stderr(io.StringIO()):
                    w.step()
                self.assertNotIn(b"FWD\n", w.transport.written[start:])
                self.keys.text = "w"
                w.step()
                self.assertEqual(w.mega.motor_state, "HALT")

    def test_poll_gap_halts_a_previously_fresh_motion(self):
        w = self.world()
        w.clock.advance(.151)  # DESIGN poll bound exceeded, key still fresh
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_empty_late_poll_halts_without_latching(self):
        w = self.world()
        w.clock.advance(.11)  # SYNTHETIC lateness plus DESIGN tick exceeds poll bound
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertFalse(w.runner.teleop.latched)
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")

    def test_discarded_motion_batch_prints_rate_limited_reason(self):
        w = self.world()
        for attempt in range(2):  # SYNTHETIC repeated delayed batches
            self.keys.text = "w"
            w.clock.advance(.11)
            with redirect_stderr(io.StringIO()) as err:
                w.step()
            self.assertTrue(w.runner.teleop.latched)
            self.assertEqual(w.mega.motor_state, "HALT")
            if attempt == 0:
                self.assertIn("discarded", err.getvalue())
                self.assertIn("poll gap", err.getvalue())
                self.assertEqual(len(err.getvalue().splitlines()), 1)
            else:
                self.assertEqual(err.getvalue(), "")

    def test_teleop_tick_period_capped_at_design_limit(self):
        from controller import teleop
        for period in ("50.001", "100", "nan", "inf", "0", "-1"):
            with self.subTest(period=period), \
                    mock.patch.object(teleop, "Keyboard") as keyboard, \
                    mock.patch.object(run, "simulate", return_value=0), \
                    redirect_stderr(io.StringIO()) as err:
                code = run.main(["--simulate", "--teleop", "--enable-drive",
                                 "--tick-ms", period, "--log-dir", self.tmp.name])
                self.assertEqual(code, 2)
                self.assertIn("at most 50 (DESIGN)", err.getvalue())
                keyboard.assert_not_called()

    def test_stale_poll_resume_prints_rate_limited_reason(self):
        w = self.world()
        for attempt in range(2):  # SYNTHETIC repeated stale polls
            self.keys.text = "r"
            w.clock.advance(.2)
            with redirect_stderr(io.StringIO()) as err:
                w.step()
            if attempt == 0:
                self.assertIn("resume refused", err.getvalue())
                self.assertIn("poll gap", err.getvalue())
            else:
                self.assertEqual(err.getvalue(), "")

    def test_resume_waits_for_quiet_across_sound_gaps(self):
        w = self.world(sound_at=4.)
        attempted = 0
        while w.clock.now() < 6.:
            if w.clock.now() >= 4.4 and not w.trigger.active(w.clock.now()):
                self.keys.text = "r"
                attempted += 1
            with redirect_stderr(io.StringIO()):
                w.step()
            if w.clock.now() >= 4.4:
                self.assertTrue(w.runner.teleop.latched)
        self.assertGreater(attempted, 0)

    def test_persistent_above_ratio_frames_restart_resume_quiet_time(self):
        import numpy as np
        w = self.world()
        self.keys.text = " "
        w.step()
        tone = .1 * np.sin(2 * np.pi * 3000 * np.arange(w.audio.frame) / w.audio.sr)
        for _ in range(w.trigger.persist):
            w.trigger.process(tone, w.clock.now())  # SYNTHETIC persistent sound
        self.assertTrue(w.trigger.active(w.clock.now()))
        self.keys.text = "r"
        with redirect_stderr(io.StringIO()):
            w.step()
        self.assertTrue(w.runner.teleop.latched)
        w.run_until(w.clock.now() + 1.)  # DESIGN quiet period
        self.keys.text = "r"
        w.step()
        self.assertFalse(w.runner.teleop.latched)

    def test_isolated_above_ratio_frames_do_not_block_resume(self):
        import numpy as np
        w = self.world()
        tone = .1 * np.sin(2 * np.pi * 3000 * np.arange(w.audio.frame) / w.audio.sr)
        attempts = 0
        events = w.trigger.events
        end = w.clock.now() + 20.  # SYNTHETIC isolated spikes for this duration
        while w.clock.now() < end:
            if attempts % 10 == 0:  # SYNTHETIC spike cadence: .5 s
                w.trigger.process(tone, w.clock.now())
            self.keys.text = "r"
            with redirect_stderr(io.StringIO()):
                w.step()
            self.assertEqual(w.machine.state, "SEARCH")
            self.assertFalse(w.runner.teleop.latched)
            attempts += 1
        self.assertEqual(w.trigger.events, events)

    def test_resume_in_hold_does_not_carry_into_search(self):
        w = self.world()
        w.machine.force_hold(w.clock.now(), ["SYNTHETIC fault"])
        self.keys.text = "r"
        with redirect_stderr(io.StringIO()):
            w.step()
        w.run_until(w.clock.now() + 2.2)
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.machine.state, "SEARCH")
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_resume_on_hold_exit_tick_is_refused_with_rate_limited_reason(self):
        w = self.world()
        w.machine.force_hold(w.clock.now(), ["SYNTHETIC fault"])
        w.run_until(w.clock.now() + 2.05)
        self.keys.text = "r"
        with redirect_stderr(io.StringIO()) as err:
            w.step()
        self.assertEqual(w.machine.state, "SEARCH")
        self.assertTrue(w.runner.teleop.latched)
        self.assertIn("resume refused", err.getvalue())
        w.machine.force_hold(w.clock.now(), ["SYNTHETIC fault"])
        self.keys.text = "r"
        with redirect_stderr(io.StringIO()) as repeated:
            w.step()
        self.assertEqual(repeated.getvalue(), "")

    def test_keyboard_loss_still_blocks_separate_resume_and_motion(self):
        w = self.world()
        self.keys.error = EOFError("lost")
        with redirect_stderr(io.StringIO()):
            w.step()
        self.keys.error = None
        w.run_until(w.clock.now() + 2.2)
        for key in ("r", "w"):
            self.keys.text = key
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_boot_wait_writes_nothing_even_when_inputs_fail(self):
        from controller.teleop import Teleop
        for broken in (False, True):
            w = SimWorld(self.tmp.name)
            w.runner.teleop, w.runner.keyboard = Teleop(w.clock), Keys()
            w.mega.drain()  # SYNTHETIC missing boot reply
            if broken:
                w.runner.keyboard.error = EOFError("lost")
            with redirect_stderr(io.StringIO()):
                w.run_until(1.5)
            self.assertEqual(w.transport.written, [])

    def test_failed_halt_write_retries_on_next_tick(self):
        w = self.world()
        original = w.transport.write
        def write(data):
            if data == b"HALT\n":
                raise OSError("SYNTHETIC disconnected")
            return original(data)
        self.keys.text = " "
        with mock.patch.object(w.transport, "write", write), redirect_stderr(io.StringIO()):
            w.step()
        start = len(w.transport.written)
        w.step()
        self.assertIn(b"HALT\n", w.transport.written[start:])

    def test_failed_drive_writes_wait_one_tick_and_retry_before_repeat(self):
        w = self.world()
        self.keys.text = " "
        with mock.patch.object(w.link, "send_drive", side_effect=OSError("SYNTHETIC lost")) as send, \
                redirect_stderr(io.StringIO()):
            for _ in range(10):  # SYNTHETIC repeated write failures
                w.step()
                self.assertEqual(w.runner.teleop.wait_s(w.tick_s), w.tick_s)
                before = send.call_count
                w.step()  # next DESIGN tick is before the token repeat deadline
                self.assertGreater(send.call_count, before)

    def test_legacy_decision_bytes_unchanged(self):
        for enabled in (False, True):
            w = SimWorld(self.tmp.name, enable_drive=enabled, sound_at=4., bearing_at=5.)
            w.run_until(20.)
            self.assertEqual(hashlib.sha256(b"".join(w.transport.written)).hexdigest(),
                             "603542416f4f693ff790c0b1e1056de0bbca5b2a11d3d7f4338abd7d250f2df6")

    def test_nonteleop_mic_unavailable_writes_nothing(self):
        from controller import audio, clock, serial_link
        c = FakeClock()
        transport = FakeTransport(FakeMega(c))
        source = audio.SyntheticAudioSource(c)
        source.start = mock.Mock(side_effect=audio.MicUnavailable("no mic"))
        args = run.parse_args(["--port", "/dev/fake", "--run-id", "brain-x",
                               "--receiver-dir", self.tmp.name, "--log-dir", self.tmp.name])
        with mock.patch.object(clock, "MonotonicClock", lambda: c), \
                mock.patch.object(serial_link, "SerialTransport", lambda port: transport), \
                mock.patch.object(audio, "MicAudioSource", lambda clock: source), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(run.live(args), 2)
        self.assertEqual(transport.written, [])

    def test_teleop_mic_unavailable_respects_boot_wait(self):
        from controller import audio, clock, serial_link
        for delay in (0., 3.):  # SYNTHETIC failure before/at DESIGN boot deadline
            with self.subTest(delay=delay):
                c = FakeClock()
                transport = FakeTransport(FakeMega(c))
                source = audio.SyntheticAudioSource(c)
                def start():
                    c.advance(delay)
                    raise audio.MicUnavailable("SYNTHETIC no mic")
                source.start = start
                args = run.parse_args(["--teleop", "--enable-drive", "--port", "/dev/fake",
                                       "--run-id", "brain-x", "--receiver-dir", self.tmp.name,
                                       "--log-dir", self.tmp.name])
                with mock.patch.object(clock, "MonotonicClock", lambda: c), \
                        mock.patch.object(serial_link, "SerialTransport", lambda port: transport), \
                        mock.patch.object(audio, "MicAudioSource", lambda clock: source), \
                        mock.patch.object(transport, "close", wraps=transport.close) as close, \
                        mock.patch.object(source, "stop", wraps=source.stop) as stop, \
                        redirect_stderr(io.StringIO()):
                    self.assertEqual(run.live(args, keyboard=Keys()), 2)
                    close.assert_called_once()
                    stop.assert_called_once()
                self.assertEqual(transport.written, [] if delay < 3. else [b"HALT\n", b"HOLD\n"])

    def test_host_encoder_rejects_drive_tokens(self):
        for token in protocol.DRIVE_TOKENS:
            with self.assertRaises(protocol.ProtocolError):
                protocol.encode_host(token)

    def test_drive_encoder_rejects_gate_and_malformed_tokens(self):
        encode = getattr(protocol, "encode_drive", None)
        self.assertIsNotNone(encode)
        for token in ("TREAT", "HOLD", "STOP", "PING", "w", "FWD\n", None, [], b"FWD"):
            with self.assertRaises(protocol.ProtocolError):
                encode(token)

    def test_teleop_installs_and_ignores_suspend_and_quit_handlers(self):
        # SYNTHETIC handler table, no job control parent needed.
        from controller import teleop
        keyboard = mock.MagicMock()
        keyboard.__enter__.return_value = Keys()
        with mock.patch.object(signal, "signal", return_value=signal.SIG_DFL) as handler, \
                mock.patch.object(teleop, "Keyboard", return_value=keyboard), \
                mock.patch.object(run.time, "sleep"), redirect_stderr(io.StringIO()), \
                redirect_stdout(io.StringIO()):
            run.main(["--simulate", "--teleop", "--enable-drive", "--seconds", ".1",
                      "--log-dir", self.tmp.name])
            installed = {args[0] for args, _ in handler.call_args_list
                         if args[1] is run.interrupt_handler}
            for sig in (signal.SIGTSTP, signal.SIGQUIT):
                self.assertIn(sig, installed)
            ignored = {args[0] for args, _ in handler.call_args_list
                       if args[1] is signal.SIG_IGN}
            for sig in (signal.SIGTSTP, signal.SIGQUIT):
                self.assertIn(sig, ignored)

    def test_suspend_and_quit_signal_path_halts_and_restores_terminal(self):
        from controller import fakes
        import termios
        for sig in (signal.SIGTSTP, signal.SIGQUIT):
            worlds = []
            master, slave = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, slave)
            before = termios.tcgetattr(slave)
            previous_handler = signal.getsignal(sig)
            def world(*args, **kw):
                w = SimWorld(*args, **kw)
                worlds.append(w)
                return w
            def sleep(dt):
                w = worlds[-1]
                if w.mega.motor_state == "FWD":
                    signal.getsignal(sig)(sig, None)
                os.write(master, b"r" if w.clock.now() < 3.1 else b"w")
            with os.fdopen(os.dup(slave)) as stream, \
                    mock.patch.object(run.sys, "stdin", stream), \
                    mock.patch.object(fakes, "SimWorld", world), \
                    mock.patch.object(run.time, "sleep", sleep), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(run.main(["--simulate", "--teleop", "--enable-drive",
                                           "--seconds", "4", "--log-dir", self.tmp.name]), 0)
            self.assertIn(b"FWD\n", worlds[-1].transport.written)
            self.assertEqual(worlds[-1].transport.written[-1], b"HALT\n")
            after = termios.tcgetattr(slave)
            for attrs in (before, after):
                attrs[3] &= ~getattr(termios, "PENDIN", 0)
            self.assertEqual(after, before)
            self.assertEqual(signal.getsignal(sig), previous_handler)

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
            self.assertTrue(all(x not in (b"FWD\n", b"BACK\n", b"LEFT\n", b"RIGHT\n", b"HALT\n")
                                for x in w.transport.written))

    def test_drive_write_failure_attempts_halt_and_latches(self):
        w = self.world()
        original = w.link.send_drive
        sent = []
        def send(token):
            sent.append(token)
            if token == "FWD":
                raise OSError("partial drive write")
            return original(token)
        self.keys.text = "w"
        w.clock.advance(.1)
        with mock.patch.object(w.link, "send_drive", send), redirect_stderr(io.StringIO()):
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

    def test_key_read_time_survives_slow_input_poll_until_release(self):
        w = self.world()
        original_keys, original_phone = self.keys.poll, w.phone_feed.poll
        read_times = []
        def keys():
            w.clock.advance(.02)  # SYNTHETIC keyboard read latency
            batch = original_keys()
            read_times.append(w.clock.now())
            return batch
        def phone():
            w.clock.advance(.1)  # SYNTHETIC input latency below DESIGN key freshness
            return original_phone()
        self.keys.text = "w"
        with mock.patch.object(self.keys, "poll", keys), \
                mock.patch.object(w.phone_feed, "poll", phone):
            w.step()
        self.assertEqual(w.runner.teleop.key_t, read_times[0])
        self.assertEqual(w.mega.motor_state, "FWD")
        w.run_until(read_times[0] + .25)  # DESIGN key still fresh despite slow input
        self.assertEqual(w.mega.motor_state, "FWD")
        w.step()  # DESIGN release at read time plus .3 s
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

    def test_simulation_rehearsal_sound_ends_and_can_resume(self):
        from controller import fakes
        worlds = []
        keys = Keys()
        def world(*args, **kw):
            w = SimWorld(*args, **kw)
            worlds.append(w)
            return w
        def sleep(dt):
            now = worlds[-1].clock.now()
            keys.text = "r" if now < 3.1 or 7.2 <= now < 7.25 else "w"
        args = run.parse_args(["--simulate", "--teleop", "--enable-drive", "--seconds", "8",
                               "--log-dir", self.tmp.name])
        with mock.patch.object(fakes, "SimWorld", world), \
                mock.patch.object(run.time, "sleep", sleep), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            run.simulate(args, keys)
        w = worlds[-1]
        self.assertTrue(any(out.state == "SEARCH" and out.drive["action"] == "FWD"
                            for t, out in w.history if t >= 7.3))

    def test_live_halts_on_normal_exception_and_signals_and_start_failure(self):
        from controller import audio, clock, serial_link
        for exit_kind in (None, RuntimeError, KeyboardInterrupt, signal.SIGTERM,
                          signal.SIGHUP, signal.SIGTSTP, signal.SIGQUIT, "audio_start", "keyboard"):
            c = FakeClock()
            transport = FakeTransport(FakeMega(c))
            keys = Keys()
            source = audio.SyntheticAudioSource(c)
            def sleep(dt):
                c.advance(dt)
                if exit_kind in (signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP, signal.SIGQUIT):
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
                    def start():
                        c.advance(3.)  # SYNTHETIC failure after DESIGN boot wait
                        raise audio.MicUnavailable("no mic")
                    source.start = start
                try:
                    run.live(args, keyboard=keys)
                except RuntimeError:
                    self.assertIs(exit_kind, RuntimeError)
            self.assertIn(b"HALT\n", transport.written, str(exit_kind))
            self.assertEqual(transport.peer.motor_state, "HALT")


class TestDriveContract(unittest.TestCase):
    def test_first_failed_drive_expectation_halts_and_marks_rest_not_run(self):
        from controller import contract
        for missing_boot in (False, True):
            c = FakeClock()
            class MissingReply(FakeMega):
                def _drive_reply(self, cause):
                    if cause == "boot" and not missing_boot:
                        super()._drive_reply(cause)
            transport = FakeTransport(MissingReply(c))
            h = contract.Harness(lambda: transport, c, c.advance)
            results = contract.run_drive(h, contract_check.load_vectors())
            self.assertEqual(transport.written,
                             [b"HALT\n"] if missing_boot else [b"FWD\n", b"HALT\n"])
            self.assertTrue(any("NOT RUN" in str(r) for r in results))
            self.assertEqual(sum(r.ok is False for r in results), 1)

    def test_deadman_window_accepts_latency_and_rejects_late_device(self):
        from controller import contract
        from collections import deque
        for latency in (0., .002, .005, .016):  # SYNTHETIC reply delay
            for deadman in (.4, .5, .6):  # SYNTHETIC early, DESIGN correct, SYNTHETIC late
                with self.subTest(latency=latency, deadman=deadman):
                    c = FakeClock()
                    class Device(FakeMega):
                        def _drive_deadman(self, now):
                            if (self.motor_state != "HALT" and self.last_drive is not None
                                    and now - self.last_drive >= deadman - 1e-9):
                                self.motor_state = "HALT"
                                self._drive_reply("deadman")
                    class Delayed(FakeTransport):
                        def __init__(self, peer):
                            super().__init__(peer)
                            self.queue = deque()
                        def read(self):
                            data = super().read()
                            if data:
                                self.queue.append((c.now() + latency, data))
                            out = b""
                            while self.queue and self.queue[0][0] <= c.now() + 1e-9:
                                out += self.queue.popleft()[1]
                            return out
                    h = contract.Harness(lambda: Delayed(Device(c)), c, c.advance)
                    results = contract.run_drive(h, contract_check.load_vectors())
                    self.assertEqual(all(r.ok for r in results), deadman == .5, results)

    def test_deadman_window_allows_one_blocked_ping_and_rejects_a_slow_board(self):
        # The real sketch reads a motion token up to one sonar ping with no echo
        # late (30 ms DESIGN pulseIn timeout) and counts its deadman from that
        # read, so its HALT/deadman can reach the laptop 500 + 30 ms plus the
        # reply delay after the send. That board passes; a later one fails.
        from controller import contract
        from collections import deque
        for read_late, reply_late, deadman, ok in (
                (.03, 0., .5, True),     # SYNTHETIC: token read one blocked ping late
                (.03, .01, .5, True),    # SYNTHETIC: and a 10 ms reply delay, 540 ms
                (.03, 0., .53, False),   # SYNTHETIC: 560 ms after the send
                (0., 0., .56, False)):   # SYNTHETIC: a deadman 12 percent late
            with self.subTest(read_late=read_late, reply_late=reply_late, deadman=deadman):
                c = FakeClock()
                class Device(FakeMega):
                    def _drive_deadman(self, now):
                        if (self.motor_state != "HALT" and self.last_drive is not None
                                and now - self.last_drive >= deadman - 1e-9):
                            self.motor_state = "HALT"
                            self._drive_reply("deadman")
                class Laggy(FakeTransport):
                    def __init__(self, peer):
                        super().__init__(peer)
                        self.to_peer, self.to_host = deque(), deque()
                    def deliver(self):
                        while self.to_peer and self.to_peer[0][0] <= c.now() + 1e-9:
                            self.peer.receive(self.to_peer.popleft()[1])
                    def write(self, data):
                        self.written.append(bytes(data))
                        self.to_peer.append((c.now() + read_late, bytes(data)))
                        self.deliver()
                    def read(self):
                        self.deliver()
                        data = super().read()
                        if data:
                            self.to_host.append((c.now() + reply_late, data))
                        out = b""
                        while self.to_host and self.to_host[0][0] <= c.now() + 1e-9:
                            out += self.to_host.popleft()[1]
                        return out
                h = contract.Harness(lambda: Laggy(Device(c)), c, c.advance)
                results = contract.run_drive(h, contract_check.load_vectors())
                failed = [r.name for r in results if r.ok is False]
                self.assertEqual(failed, [] if ok else ["drive:back_deadman_halts"])

    def test_fake_and_contract_read_json_deadman_limit(self):
        from controller import contract, fakes
        vectors = contract_check.load_vectors()
        vectors["drive_limits"]["deadman_ms"] = 700  # SYNTHETIC alternate contract
        c = FakeClock()
        with mock.patch.object(fakes, "open", mock.mock_open(read_data=json.dumps(vectors)),
                               create=True):
            device = FakeMega(c)
            device.receive(b"FWD\n")
            c.advance(.5)
            device.tick()
            self.assertEqual(device.motor_state, "FWD")
            c.advance(.2)
            device.tick()
            self.assertEqual(device.motor_state, "HALT")
            h = contract.Harness(lambda: FakeTransport(FakeMega(c)), c, c.advance)
            results = contract.run_drive(h, vectors)
            self.assertTrue(all(r.ok for r in results), results)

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
        self.assertEqual(vectors.get("drive_tokens"), ["FWD", "BACK", "LEFT", "RIGHT", "HALT"])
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
