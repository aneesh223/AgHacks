"""FakeMega follows the PROPOSED contract exactly (SYNTHETIC)."""

import random
import unittest

from controller import protocol
from controller.clock import FakeClock
from controller.fakes import FakeMega, SyntheticPhone
from controller.feeds import ScriptedPhoneFeed

import helpers


def lines(mega):
    out = mega.drain()
    return [protocol.parse_mega_line(x) for x in out.split(b"\r\n") if x]


def decisions(msgs):
    return [(m.state, m.cause) for m in msgs if m.type == "decision"]


class TestFakeMega(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(0.0)
        self.mega = FakeMega(self.clock)

    def run_for(self, s, dt=0.01):
        out = []
        for _ in range(int(round(s / dt))):
            self.clock.advance(dt)
            self.mega.tick()
            out += lines(self.mega)
        return out

    def test_boot_reply_hold(self):
        msgs = lines(self.mega)
        self.assertEqual(decisions(msgs), [("HOLD", "boot")])
        self.assertEqual(self.mega.state, "HOLD")

    def test_sonar_10hz_heartbeat_1hz_and_cap(self):
        self.mega = FakeMega(self.clock, distance_cm=lambda t: 42.0)
        lines(self.mega)
        raw = b""
        for _ in range(200):
            self.clock.advance(0.01)
            self.mega.tick()
            raw += self.mega.drain()
        parts = [x for x in raw.split(b"\r\n") if x]
        for p in parts:
            self.assertLessEqual(len(p) + 2, protocol.MEGA_LINE_MAX)
        msgs = [protocol.parse_mega_line(p) for p in parts]
        sonar = [m for m in msgs if m.type == "sonar"]
        self.assertEqual(len(sonar), 20)
        self.assertTrue(all(m.distance_cm == 42.0 and m.valid for m in sonar))
        self.assertEqual(len([m for m in msgs if m.type == "heartbeat"]), 2)
        self.assertEqual(sorted(m.t_ms for m in sonar), [m.t_ms for m in sonar])

    def test_no_echo_reading(self):
        self.mega = FakeMega(self.clock, distance_cm=None)
        lines(self.mega)
        sonar = [m for m in self.run_for(0.2) if m.type == "sonar"]
        self.assertTrue(sonar and all(not m.valid for m in sonar))

    def test_commands_and_ping(self):
        lines(self.mega)
        for tok in ("TREAT", "STOP", "HOLD"):
            self.mega.receive(protocol.encode_host(tok))
            self.assertEqual(decisions(lines(self.mega)), [(tok, "cmd")])
        self.mega.receive(b"PING\n")
        self.assertEqual(decisions(lines(self.mega)), [])
        self.mega.receive(b"TREAT\r\n")
        self.assertEqual(decisions(lines(self.mega)), [("TREAT", "cmd")])

    def test_bad_lines(self):
        lines(self.mega)
        self.mega.receive(b"TREAT\n")
        lines(self.mega)
        for raw in (b"treat\n", b"\n", b"GO\n", b"TREAT \n", b"TRE\x00AT\n",
                    b"TR\xc3\x89AT\n", b"HOLD\r\r\n"):
            self.mega.receive(raw)
            self.assertEqual(decisions(lines(self.mega)), [("TREAT", "bad_line")], raw)
        self.assertEqual(self.mega.state, "TREAT")

    def test_oversize_discarded_through_newline(self):
        lines(self.mega)
        self.mega.receive(b"HOLDHOLDHOLDHOLD\n")  # 17 bytes
        self.assertEqual(decisions(lines(self.mega)), [("HOLD", "bad_line")])
        self.mega.receive(b"AAAAAAAAAAAAAAA\n")  # 16 bytes: not oversize, unknown
        self.assertEqual(decisions(lines(self.mega)), [("HOLD", "bad_line")])
        self.mega.receive(b"X" * 40)
        self.mega.receive(b"Y" * 40)
        self.assertEqual(decisions(lines(self.mega)), [])
        self.mega.receive(b"TREAT\nSTOP\n")
        self.assertEqual(decisions(lines(self.mega)),
                         [("HOLD", "bad_line"), ("STOP", "cmd")])
        self.assertLessEqual(len(self.mega._buf), protocol.HOST_LINE_MAX)

    def test_byte_by_byte_equals_chunked(self):
        rng = random.Random(7)
        pool = [b"TREAT\n", b"HOLD\r\n", b"STOP\n", b"PING\n", b"junk\n",
                b"TREATTREATTREATTREAT\n", b"\n", b"\x00\xff\n", b"XXXX"]
        stream = b"".join(rng.choice(pool) for _ in range(300))
        a, b = FakeMega(FakeClock(0.0)), FakeMega(FakeClock(0.0))
        a.receive(stream)
        for i in range(len(stream)):
            b.receive(stream[i:i + 1])
        self.assertEqual(a.drain(), b.drain())
        self.assertEqual(a.state, b.state)

    def test_watchdog_not_armed_at_boot(self):
        lines(self.mega)
        self.assertEqual(decisions(self.run_for(5.0)), [])

    def test_watchdog_trip_once_at_1000ms(self):
        lines(self.mega)
        self.mega.receive(b"TREAT\n")
        lines(self.mega)
        self.assertEqual(decisions(self.run_for(0.99)), [])
        self.assertEqual(self.mega.state, "TREAT")
        self.assertEqual(decisions(self.run_for(0.02)), [("HOLD", "watchdog")])
        self.assertEqual(decisions(self.run_for(3.0)), [])

    def test_ping_keeps_alive_but_does_not_raise(self):
        lines(self.mega)
        self.mega.receive(b"TREAT\n")
        lines(self.mega)
        for _ in range(12):
            self.run_for(0.25)
            self.mega.receive(b"PING\n")
        self.assertEqual(self.mega.state, "TREAT")
        self.assertEqual(decisions(self.run_for(1.1)), [("HOLD", "watchdog")])
        self.mega.receive(b"PING\n")
        self.assertEqual(self.mega.state, "HOLD")
        self.mega.receive(b"TREAT\n")
        self.assertEqual(self.mega.state, "TREAT")

    def test_late_line_sees_watchdog_first(self):
        lines(self.mega)
        self.mega.receive(b"TREAT\n")
        lines(self.mega)
        self.clock.advance(1.5)  # no tick in between
        self.mega.receive(b"STOP\n")
        self.assertEqual(decisions(lines(self.mega)),
                         [("HOLD", "watchdog"), ("STOP", "cmd")])

    def test_bad_lines_do_not_feed_watchdog(self):
        lines(self.mega)
        self.mega.receive(b"TREAT\n")
        for _ in range(5):
            self.run_for(0.25)
            self.mega.receive(b"junk\n")
        self.assertEqual(self.mega.state, "HOLD")


class TestSyntheticPhone(unittest.TestCase):
    def test_rates_and_death(self):
        clock = FakeClock(0.0)
        feed = ScriptedPhoneFeed(clock, helpers.RUN_ID)
        phone = SyntheticPhone(clock, feed, die_at=1.0)
        poses = 0
        for _ in range(200):
            clock.advance(0.01)
            before = feed.pose
            phone.tick()
            if feed.pose is not before and feed.pose is not None:
                poses += 1
        self.assertEqual(poses, 10)
        self.assertLess(feed.pose.rx, 1.01)
        self.assertLess(feed.health.rx, 1.01)


if __name__ == "__main__":
    unittest.main()
