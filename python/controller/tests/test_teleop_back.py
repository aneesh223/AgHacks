"""SYNTHETIC checks for the PROPOSED drive token BACK (key s). All timings are DESIGN.

BACK joins FWD, LEFT, RIGHT and HALT with the same 500 ms (DESIGN) deadman and
the same drive reply format. Everything here runs on fake clocks and the
FakeMega: nothing has run on a board or a motor base (UNTESTED on hardware).
"""

import io
import json
import os
import pty
import random
import signal
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import contract_check
import run
from controller import contract, protocol
from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.serial_link import FakeTransport
from controller.state_machine import Output
from test_teleop import Keys

REPO = Path(__file__).resolve().parents[3]
VECTORS = contract_check.load_vectors()
ALL_TOKENS = ["FWD", "BACK", "LEFT", "RIGHT", "HALT"]

# Every drive check that exists because of BACK, in the order the group runs them.
BACK_CHECKS = ("back", "back_crlf", "reverse_setup", "back_to_fwd", "fwd_to_back",
               "back_deadman_setup", "back_deadman_not_early", "back_deadman_halts",
               "setup_back_lowercase", "malformed_back_lowercase",
               "setup_back_trailing_garbage", "malformed_back_trailing_garbage",
               "back_bad_line_setup", "back_bad_line_halts",
               "halt_wins_back", "halt_wins_after_back", "halt_stays_halted_after_back")


def drive_replies(mega):
    msgs = [protocol.parse_mega_line(x) for x in mega.drain().split(b"\r\n") if x]
    return [(m.state, m.cause) for m in msgs if m.type == "drive"]


class TestBackProtocol(unittest.TestCase):
    def test_token_lists_agree_and_include_back(self):
        self.assertEqual(list(protocol.DRIVE_TOKENS), ALL_TOKENS)
        self.assertEqual(VECTORS["drive_tokens"], ALL_TOKENS)
        self.assertEqual(VECTORS["drive_reply"]["states"], ALL_TOKENS)

    def test_encoders_and_host_grammar(self):
        self.assertEqual(protocol.encode_drive("BACK"), b"BACK\n")
        with self.assertRaises(protocol.ProtocolError):
            protocol.encode_host("BACK")  # gate encoder never writes a drive token
        for line in (b"BACK\n", b"BACK\r\n"):
            self.assertEqual(protocol.parse_host_line(line), "BACK")
        for line in (b"back\n", b"Back\n", b"BACKX\n", b"BACK \n", b" BACK\n",
                     b"BACK\r\r\n", b"BACK BACK\n", b"BAC\n", b"BACKWARD\n"):
            with self.assertRaises(protocol.ProtocolError, msg=repr(line)):
                protocol.parse_host_line(line)

    def test_drive_reply_parses_and_is_not_a_decision(self):
        msg = protocol.parse_mega_line(
            '{"type":"drive","t_ms":1250,"state":"BACK","cause":"cmd"}')
        self.assertEqual((msg.type, msg.t_ms, msg.state, msg.cause),
                         ("drive", 1250, "BACK", "cmd"))
        with self.assertRaises(protocol.ProtocolError):
            protocol.parse_mega_line(
                '{"type":"decision","t_ms":1,"state":"BACK","cause":"cmd"}')

    def test_vectors_carry_back(self):
        valid = VECTORS["drive_to_mega_valid"]
        by_name = {c["name"]: c for c in valid}
        self.assertEqual((by_name["back"]["line"], by_name["back"]["token"]),
                         ("BACK\n", "BACK"))
        self.assertEqual((by_name["back_crlf"]["line"], by_name["back_crlf"]["token"]),
                         ("BACK\r\n", "BACK"))
        # The checker sends the valid vectors in file order: FWD stays first and
        # BACK is first commanded from HALT, so a reversal is a separate check.
        names = [c["name"] for c in valid]
        self.assertEqual(names[0], "fwd")
        self.assertEqual(valid[names.index("back") - 1]["token"], "HALT")
        invalid = {c["name"]: c["line"] for c in VECTORS["drive_to_mega_invalid"]}
        self.assertEqual(invalid["back_lowercase"], "back\n")
        self.assertEqual(invalid["back_trailing_garbage"], "BACKX\n")

    def test_every_drive_vector_agrees_with_the_parser(self):
        self.assertIn("BACK", VECTORS["drive_tokens"])
        names = [c["name"] for key in ("host_to_mega_invalid", "drive_to_mega_valid",
                                       "drive_to_mega_invalid") for c in VECTORS[key]]
        self.assertEqual(len(names), len(set(names)))  # the drive group indexes by name
        for token in VECTORS["drive_tokens"]:
            lines = sorted(c["line"] for c in VECTORS["drive_to_mega_valid"]
                           if c["token"] == token)
            self.assertEqual(lines, sorted([token + "\n", token + "\r\n"]))
        for case in VECTORS["drive_to_mega_valid"]:
            self.assertEqual(protocol.parse_host_line(case["line"].encode("utf-8")),
                             case["token"])
        for case in VECTORS["drive_to_mega_invalid"]:
            with self.assertRaises(protocol.ProtocolError, msg=case["name"]):
                protocol.parse_host_line(case["line"].encode("utf-8"))
            self.assertTrue(case.get("why"), case["name"])


class TestBackDevice(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.mega = FakeMega(self.clock)
        self.mega.drain()

    def test_back_is_accepted_and_replies_in_the_drive_format(self):
        self.clock.advance(1.25)  # SYNTHETIC time since boot
        self.mega.tick()
        self.mega.drain()
        self.mega.receive(b"BACK\n")
        self.assertEqual(self.mega.motor_state, "BACK")
        self.assertEqual(self.mega.drain(),
                         b'{"type":"drive","t_ms":1250,"state":"BACK","cause":"cmd"}\r\n')
        self.assertEqual(self.mega.state, "HOLD")  # the gate state is untouched
        self.assertFalse(self.mega.alive)  # a drive token does not arm the watchdog
        self.assertEqual(self.mega.bad_lines, 0)

    def test_deadman_after_back_is_not_fed_by_gate_or_ping(self):
        self.mega.receive(b"BACK\n")
        self.clock.advance(.499)
        self.mega.receive(b"PING\nHOLD\n")
        self.assertEqual(self.mega.motor_state, "BACK")
        self.clock.advance(.001)
        self.mega.tick()
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertEqual(drive_replies(self.mega), [("BACK", "cmd"), ("HALT", "deadman")])

    def test_repeated_back_keeps_reversing(self):
        for _ in range(12):  # SYNTHETIC 1.2 s at the DESIGN 100 ms repeat
            self.mega.receive(b"BACK\n")
            self.clock.advance(.1)
            self.mega.tick()
            self.assertEqual(self.mega.motor_state, "BACK")

    def test_malformed_and_oversize_halt_while_reversing(self):
        for line in (b"back\n", b"BACKX\n", b"BACK \n", b" BACK\n", b"BACK\r\r\n",
                     b"X" * 20 + b"\n"):
            self.mega.receive(b"BACK\n")
            self.assertEqual(self.mega.motor_state, "BACK")
            self.mega.receive(line)
            self.assertEqual(self.mega.motor_state, "HALT", line)

    def test_halt_wins_over_back(self):
        self.mega.receive(b"BACK\nHALT\nPING\nTREAT\n")
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertEqual(drive_replies(self.mega), [("BACK", "cmd"), ("HALT", "cmd")])

    def test_direct_reversal_both_ways_without_halt(self):
        self.mega.receive(b"FWD\nBACK\nFWD\n")
        self.assertEqual(self.mega.motor_state, "FWD")
        self.assertEqual(drive_replies(self.mega),
                         [("FWD", "cmd"), ("BACK", "cmd"), ("FWD", "cmd")])

    def test_reset_while_reversing_boots_halted(self):
        self.mega.receive(b"BACK\n")
        self.assertEqual(self.mega.motor_state, "BACK")
        self.mega.drain()
        self.mega._boot()
        self.assertEqual(self.mega.motor_state, "HALT")
        self.assertIn(("HALT", "boot"), drive_replies(self.mega))


class TestBackTeleopLogic(unittest.TestCase):
    def setUp(self):
        from controller.teleop import Teleop
        self.clock = FakeClock()
        self.teleop = Teleop(self.clock)
        self.search = Output("SEARCH", "HOLD", None)

    def resumed(self):
        self.teleop.update(self.search, "r")
        return self.teleop

    def test_s_reverses_with_the_fwd_freshness_and_repeat(self):
        t = self.teleop
        self.assertEqual(t.update(self.search, "r"), "HALT")
        self.assertEqual(t.update(self.search, "s"), "BACK")
        self.clock.advance(.099)
        self.assertIsNone(t.update(self.search, "s"))
        self.clock.advance(.001)
        self.assertEqual(t.update(self.search), "BACK")  # DESIGN 100 ms repeat
        self.clock.advance(.298)
        self.assertEqual(t.update(self.search), "BACK")
        self.clock.advance(.001)
        self.assertEqual(t.update(self.search), "HALT")  # DESIGN 300 ms release

    def test_repeat_deadline_with_uneven_control_period(self):
        t = self.resumed()
        sent = []
        while self.clock.now() < .31:
            if t.update(self.search, "s") == "BACK":
                sent.append(round(self.clock.now(), 3))
            self.clock.advance(t.wait_s(.06))
        self.assertEqual(sent, [0., .1, .2, .3])

    def test_fresh_teleop_starts_latched(self):
        self.assertEqual(self.teleop.update(self.search, "s"), "HALT")
        self.assertTrue(self.teleop.latched)
        self.teleop.update(self.search, "r")
        self.assertEqual(self.teleop.update(self.search, "s"), "BACK")

    def test_resume_batch_cannot_also_reverse(self):
        self.assertEqual(self.teleop.update(self.search, "rs"), "HALT")
        self.assertEqual(self.teleop.update(self.search, "s"), "BACK")

    def test_space_wins_over_s_anywhere_in_a_batch_and_latches(self):
        from controller.teleop import Teleop
        for batch in (" ", " s", "s ", "s s", "ss ", "s w"):
            with self.subTest(batch=batch):
                clock = FakeClock()
                t = Teleop(clock)
                t.update(self.search, "r")
                self.assertEqual(t.update(self.search, "s"), "BACK")
                self.assertEqual(t.update(self.search, batch), "HALT")
                self.assertTrue(t.latched)
                clock.advance(.1)  # DESIGN repeat deadline
                self.assertEqual(t.update(self.search, "s"), "HALT")

    def test_unknown_key_halts_a_reverse_without_latching(self):
        t = self.resumed()
        self.assertEqual(t.update(self.search, "s"), "BACK")
        self.assertEqual(t.update(self.search, "x"), "HALT")
        self.assertFalse(t.latched)
        self.assertEqual(t.update(self.search, "s"), "BACK")

    def test_direction_changes_send_the_new_token_at_once(self):
        t = self.resumed()
        for key, token in (("w", "FWD"), ("s", "BACK"), ("w", "FWD"), ("a", "LEFT"),
                           ("s", "BACK"), ("d", "RIGHT"), ("ws", "BACK"), ("sw", "FWD")):
            self.assertEqual(t.update(self.search, key), token, key)

    def test_every_non_search_state_and_fault_latches_until_resume(self):
        for state in ("TRIGGERED", "APPROACH", "ARRIVED", "HOLD", "SEARCH"):
            t = self.teleop
            t.update(self.search, "r")
            self.assertEqual(t.update(self.search, "s"), "BACK")
            self.assertEqual(t.update(Output(state, "HOLD", None), "s",
                                      failed=state == "SEARCH"), "HALT")
            self.clock.advance(.1)
            self.assertNotEqual(t.update(self.search, "s"), "BACK")
            t.update(self.search, "r")

    def test_reasons_block_s(self):
        t = self.resumed()
        self.assertEqual(t.update(self.search, "s"), "BACK")
        self.assertEqual(t.update(Output("SEARCH", "HOLD", None, ("stale",)), "s"), "HALT")
        self.assertTrue(t.latched)

    def test_stale_key_batch_cannot_reverse(self):
        t = self.resumed()
        self.assertEqual(t.update(self.search, "s"), "BACK")
        self.clock.advance(.4)  # SYNTHETIC delayed update, beyond DESIGN freshness
        self.assertEqual(t.update(self.search, "s", key_rx=0.), "HALT")
        self.assertTrue(t.latched)

    def test_back_is_treated_exactly_as_fwd_on_random_key_schedules(self):
        # Swapping w and s in the input must swap FWD and BACK in the output and
        # change nothing else: same sends, same latch, same timing.
        from controller.teleop import Teleop
        swap_keys = str.maketrans("ws", "sw")
        swap = {"FWD": "BACK", "BACK": "FWD"}
        rng = random.Random(20261114)  # SYNTHETIC seed
        seen = set()
        for _ in range(300):  # SYNTHETIC schedules of 60 updates each
            script = [(rng.choice((0., .01, .05, .1, .15, .3, .31)),
                       "".join(rng.choice("wwssad rx") for _ in range(rng.randrange(4))),
                       rng.choice(("SEARCH",) * 6 + ("HOLD", "TRIGGERED")),
                       rng.random() < .05, rng.choice((0., 0., 0., .2, .35)))
                      for _ in range(60)]

            def play(mirror):
                clock = FakeClock()
                t = Teleop(clock)
                out = []
                for dt, keys, state, failed, age in script:
                    clock.advance(dt)
                    if mirror:
                        keys = keys.translate(swap_keys)
                    token = t.update(Output(state, "HOLD", None), keys, failed=failed,
                                     key_rx=clock.now() - age)
                    out.append((token, t.action, t.latched))
                return out

            plain = play(False)
            mirrored = [(swap.get(a, a), swap.get(b, b), c) for a, b, c in play(True)]
            self.assertEqual(mirrored, plain)
            seen.update(a for a, _, _ in plain)
        self.assertEqual(seen, set(ALL_TOKENS) | {None})


class TestBackRunner(unittest.TestCase):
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
        self.keys.text = "s"
        w.step()
        self.assertEqual(w.mega.motor_state, "BACK")
        return w

    def test_held_s_reverses_past_the_deadman_then_release_halts_by_command(self):
        w = self.world()
        start = len(w.transport.written)
        t0 = w.clock.now()
        while w.clock.now() < t0 + 1.5:  # SYNTHETIC hold, three DESIGN deadman periods
            self.keys.text = "s"
            w.step()
            self.assertEqual(w.mega.motor_state, "BACK")
        repeats = [x for x in w.transport.written[start:] if x == b"BACK\n"]
        self.assertGreaterEqual(len(repeats), 14)  # DESIGN 100 ms repeat over 1.5 s
        w.run_until(w.clock.now() + .35)  # DESIGN release after 300 ms without a key
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertFalse(w.runner.teleop.latched)
        drive = [json.loads(x) for x in w.mega.sent_lines if b'"drive"' in x]
        self.assertNotIn("deadman", [d["cause"] for d in drive])
        self.assertEqual((drive[-1]["state"], drive[-1]["cause"]), ("HALT", "cmd"))

    def test_display_reports_back(self):
        w = self.world()
        self.assertEqual(w.runner.last.drive["action"], "BACK")
        self.assertIn("drive=BACK", run.fmt("SYNTHETIC", w.clock.now(), w.runner.last))

    def test_sound_halts_a_reverse_and_latches_until_resume(self):
        w = self.world(sound_at=4.)
        while w.clock.now() < 4.2:
            self.keys.text = "s"
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertNotEqual(w.machine.state, "SEARCH")
        from controller.audio import SyntheticAudioSource
        w.runner.audio = SyntheticAudioSource(w.clock, onset_s=None)  # quiet SYNTHETIC audio
        w.runner.audio.start()
        w.run_until(5.4)  # DESIGN: a full quiet second before resume
        self.keys.text = "s"
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.text = "r"
        w.step()
        self.keys.text = "s"
        w.step()
        self.assertEqual(w.machine.state, "SEARCH")
        self.assertEqual(w.mega.motor_state, "BACK")

    def test_poll_gap_halts_a_previously_fresh_reverse(self):
        w = self.world()
        w.clock.advance(.151)  # DESIGN poll bound exceeded, key still fresh
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_poll_stall_discards_a_queued_s(self):
        w = self.world()
        w.run_until(w.clock.now() + .35)  # DESIGN release timeout, still unlatched
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.text = "s"
        w.clock.advance(2.)  # SYNTHETIC loop stall
        start = len(w.transport.written)
        with redirect_stderr(io.StringIO()):
            w.step()
        self.assertNotIn(b"BACK\n", w.transport.written[start:])
        self.keys.text = "s"
        w.step()
        self.assertEqual(w.mega.motor_state, "HALT")  # latched until resume

    def test_each_component_error_halts_a_reverse_in_same_tick(self):
        for component, method in (("phone_feed", "poll"), ("bearing_feed", "poll"),
                                  ("gate_feed", "poll"), ("audio", "poll"),
                                  ("trigger", "process"), ("link", "poll")):
            w = self.world()
            self.keys.text = "s"
            with mock.patch.object(getattr(w, component), method, side_effect=OSError("lost")), \
                    redirect_stderr(io.StringIO()):
                w.step()
            self.assertEqual(w.mega.motor_state, "HALT", component)

    def test_keyboard_loss_halts_a_reverse_and_stays_halted(self):
        w = self.world()
        self.keys.error = EOFError("keyboard lost")
        with redirect_stderr(io.StringIO()):
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")
        self.keys.error = None
        for key in ("r", "s"):
            self.keys.text = key
            w.step()
        self.assertEqual(w.mega.motor_state, "HALT")

    def test_reverse_write_failure_attempts_halt_and_latches(self):
        w = self.world()
        original = w.link.send_drive
        sent = []

        def send(token):
            sent.append(token)
            if token == "BACK":
                raise OSError("partial drive write")
            return original(token)
        self.keys.text = "s"
        w.clock.advance(.1)
        with mock.patch.object(w.link, "send_drive", send), redirect_stderr(io.StringIO()):
            w.step()
        self.assertEqual(sent[0], "BACK")
        self.assertIn("HALT", sent)
        self.assertEqual(w.mega.motor_state, "HALT")
        self.assertTrue(w.runner.teleop.latched)

    def test_direction_change_writes_no_halt_in_between(self):
        w = self.world()
        start = len(w.transport.written)
        self.keys.text = "w"
        w.step()
        self.assertEqual(w.mega.motor_state, "FWD")
        self.keys.text = "s"
        w.step()
        self.assertEqual(w.mega.motor_state, "BACK")
        drive = [x for x in w.transport.written[start:]
                 if x.strip().decode() in protocol.DRIVE_TOKENS]
        self.assertEqual(drive, [b"FWD\n", b"BACK\n"])

    def test_without_teleop_no_drive_token_is_ever_written(self):
        drive = {protocol.encode_drive(t) for t in protocol.DRIVE_TOKENS}
        self.assertIn(b"BACK\n", drive)
        for enabled in (False, True):
            w = SimWorld(self.tmp.name, enable_drive=enabled, sound_at=4., bearing_at=5.)
            w.run_until(20.)
            self.assertFalse(drive & set(w.transport.written))

    def test_suspend_and_quit_while_reversing_halt_and_restore_terminal(self):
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
                if w.mega.motor_state == "BACK":
                    signal.getsignal(sig)(sig, None)
                os.write(master, b"r" if w.clock.now() < 3.1 else b"s")
            with os.fdopen(os.dup(slave)) as stream, \
                    mock.patch.object(run.sys, "stdin", stream), \
                    mock.patch.object(fakes, "SimWorld", world), \
                    mock.patch.object(run.time, "sleep", sleep), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(run.main(["--simulate", "--teleop", "--enable-drive",
                                           "--seconds", "4", "--log-dir", self.tmp.name]), 0)
            self.assertIn(b"BACK\n", worlds[-1].transport.written)
            self.assertEqual(worlds[-1].transport.written[-1], b"HALT\n")
            self.assertEqual(worlds[-1].mega.motor_state, "HALT")
            after = termios.tcgetattr(slave)
            for attrs in (before, after):
                attrs[3] &= ~getattr(termios, "PENDIN", 0)
            self.assertEqual(after, before)
            self.assertEqual(signal.getsignal(sig), previous_handler)


def run_drive_group(mega_cls=FakeMega):
    clock = FakeClock()
    transports = []

    def open_transport():
        transports.append(FakeTransport(mega_cls(clock)))
        return transports[-1]
    h = contract.Harness(open_transport, clock, clock.advance)
    return contract.run_drive(h, VECTORS), transports[-1]


class TestBackContract(unittest.TestCase):
    def test_fake_passes_every_back_check(self):
        results, _ = run_drive_group()
        names = [r.name for r in results]
        self.assertEqual(len(names), len(set(names)))
        back = [n for n in names if n in {"drive:" + c for c in BACK_CHECKS}]
        self.assertEqual(back, ["drive:" + c for c in BACK_CHECKS])  # all present, in run order
        self.assertEqual([str(r) for r in results if r.ok is not True], [])

    def assert_caught(self, cls, first_failure):
        results, transport = run_drive_group(cls)
        failed = [str(r) for r in results if r.ok is False]
        self.assertEqual([r.name for r in results if r.ok is False],
                         ["drive:" + first_failure], failed)
        self.assertEqual(transport.written[-1], b"HALT\n")  # the group always ends on HALT
        return results

    def test_board_without_back_is_caught_and_the_rest_is_not_run(self):
        class NoBack(FakeMega):  # the token set before this change
            def _match(self, content):
                token = super()._match(content)
                return None if token == "BACK" else token
        results = self.assert_caught(NoBack, "back")
        not_run = [r.name for r in results if r.ok is None]
        for name in BACK_CHECKS[1:]:
            self.assertIn("drive:" + name, not_run)

    def test_missing_deadman_while_reversing_is_caught(self):
        class BackNoDeadman(FakeMega):
            def _drive_deadman(self, now):
                if self.motor_state != "BACK":
                    super()._drive_deadman(now)
        self.assert_caught(BackNoDeadman, "back_deadman_halts")

    def test_early_deadman_while_reversing_is_caught(self):
        class BackEarly(FakeMega):
            def _drive_deadman(self, now):
                if self.motor_state == "BACK" and now - self.last_drive >= .4 - 1e-9:  # SYNTHETIC
                    self.motor_state = "HALT"
                    self._drive_reply("deadman")
                else:
                    super()._drive_deadman(now)
        self.assert_caught(BackEarly, "back_deadman_not_early")

    def test_lowercase_and_prefix_matching_are_caught(self):
        class LowercaseBack(FakeMega):
            def _match(self, content):
                return "BACK" if bytes(content) == b"back" else super()._match(content)
        self.assert_caught(LowercaseBack, "malformed_back_lowercase")

        class PrefixBack(FakeMega):  # a compare of the first four bytes only
            def _match(self, content):
                if bytes(content).startswith(b"BACK"):
                    return "BACK"
                return super()._match(content)
        self.assert_caught(PrefixBack, "malformed_back_trailing_garbage")

    def test_bad_line_that_does_not_stop_a_reverse_is_caught(self):
        class KeepsReversing(FakeMega):
            def _halt_bad_line(self):
                if self.motor_state == "BACK":
                    self._drive_reply("bad_line")  # reports, but the motors stay on
                else:
                    super()._halt_bad_line()
        self.assert_caught(KeepsReversing, "back_bad_line_halts")

    def test_reversal_that_needs_a_halt_first_is_caught_per_direction(self):
        def refuses(old, new):
            class Refuses(FakeMega):
                def _accept(self, token):
                    if (self.motor_state, token) == (old, new):
                        self.motor_state = "HALT"
                        self._drive_reply("cmd")
                    else:
                        super()._accept(token)
            return Refuses
        self.assert_caught(refuses("BACK", "FWD"), "back_to_fwd")
        self.assert_caught(refuses("FWD", "BACK"), "fwd_to_back")

    def test_halt_that_does_not_stop_a_reverse_is_caught(self):
        class HaltIgnored(FakeMega):
            def _accept(self, token):
                if token == "HALT" and self.motor_state == "BACK":
                    self._emit(b'{"type":"drive","t_ms":%d,"state":"HALT","cause":"cmd"}\r\n'
                               % self._t_ms())  # says HALT, keeps reversing
                else:
                    super()._accept(token)
        self.assert_caught(HaltIgnored, "halt_stays_halted_after_back")

        class HaltSilent(FakeMega):
            def _accept(self, token):
                if not (token == "HALT" and self.motor_state == "BACK"):
                    super()._accept(token)
        self.assert_caught(HaltSilent, "halt_wins_after_back")

    def test_decision_group_writes_no_drive_token(self):
        self.assertIn("BACK", protocol.DRIVE_TOKENS)
        clock = FakeClock()
        transports = []

        def open_transport():
            transports.append(FakeTransport(FakeMega(clock)))
            return transports[-1]
        h = contract.Harness(open_transport, clock, clock.advance)
        self.assertTrue(all(r.ok for r in contract.run_all(h, VECTORS)))
        lines = b"".join(b"".join(t.written) for t in transports).replace(b"\r", b"").split(b"\n")
        for token in protocol.DRIVE_TOKENS:
            self.assertNotIn(token.encode("ascii"), lines)

    def test_cli_reports_every_back_check_as_a_synthetic_pass(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = contract_check.main([])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        for name in BACK_CHECKS:
            self.assertIn("SYNTHETIC PASS drive:%s\n" % name, text)
        self.assertIn("0 failed, 0 not run", text.strip().splitlines()[-1])


class TestBackOperatorText(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_key_map_covers_every_motion_token(self):
        from controller import teleop
        self.assertEqual(teleop.MOTION_KEYS,
                         {"w": "FWD", "s": "BACK", "a": "LEFT", "d": "RIGHT"})
        self.assertEqual(sorted(teleop.MOTION_KEYS.values()),
                         sorted(set(protocol.DRIVE_TOKENS) - {"HALT"}))

    def test_help_names_every_key(self):
        from controller import teleop
        self.assertEqual(run.TELEOP_KEYS,
                         "w forward, s back, a left, d right, space halt, r resume")
        for key in teleop.MOTION_KEYS:
            self.assertIn(key + " ", run.TELEOP_KEYS)
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            run.parse_args(["--help"])
        self.assertIn(run.TELEOP_KEYS, " ".join(out.getvalue().split()))

    def test_teleop_start_prints_the_key_legend_and_plain_runs_do_not(self):
        from controller import teleop
        keyboard = mock.MagicMock()
        keyboard.__enter__.return_value = Keys()
        with mock.patch.object(teleop, "Keyboard", return_value=keyboard), \
                mock.patch.object(run.time, "sleep"), \
                redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
            code = run.main(["--simulate", "--teleop", "--enable-drive", "--seconds", ".2",
                             "--log-dir", self.tmp.name])
        self.assertEqual(code, 0)
        self.assertIn("teleop keys: " + run.TELEOP_KEYS, err.getvalue())
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            code = run.main(["--simulate", "--seconds", "1", "--log-dir", self.tmp.name])
        self.assertEqual(code, 0)
        self.assertNotIn("teleop keys", err.getvalue() + out.getvalue())

    def test_docs_name_the_token_and_the_key(self):
        interfaces = (REPO / "docs" / "INTERFACES.md").read_text(encoding="utf-8")
        readme = (REPO / "python" / "controller" / "README.md").read_text(encoding="utf-8")
        # The plan is prose: where a line wraps is not part of what it says.
        plan = " ".join((REPO / "docs" / "DEMO-PLAN.md").read_text(encoding="utf-8").split())
        for token in VECTORS["drive_tokens"]:
            self.assertIn("`%s`" % token, interfaces)
        self.assertIn('{"type":"drive","t_ms":1250,"state":"BACK","cause":"cmd"}', interfaces)
        for text in (interfaces, readme):
            self.assertIn("`w` forward, `s` back, `a` left, `d` right, space halt, `r` resume",
                          text)
        self.assertIn("`BACK`", readme)
        self.assertIn("`FWD`, `BACK`, `LEFT`, `RIGHT`, `HALT`", plan)


if __name__ == "__main__":
    unittest.main()
