"""Seeded property checks (stdlib random, no hypothesis). SYNTHETIC.

1. 500 random timelines on the pure state machine: TREAT is never the
   Mega command while any input is stale, missing, or bad, judged by an
   oracle that reads the thresholds from the shared vector file, not
   from Config.
2. Random SimWorld runs: every host line written is in the grammar and
   at most 16 bytes, and the same never-TREAT-while-stale oracle holds.
3. Fuzz: random bytes into the Mega line parser, MegaLink (with the
   bridge integration), and FakeMega never crash, and the bridge only
   ever sees capped JSON objects.
"""

import json
import math
import random
import shutil
import tempfile
import unittest
from pathlib import Path

from controller import protocol
from controller.clock import FakeClock
from controller.fakes import FakeMega, SimWorld
from controller.protocol import DECISIONS, ProtocolError
from controller.runner import HostScheduler
from controller.serial_link import MegaLink
from controller.state_machine import (ARRIVED, STATES, Config, Inputs,
                                      SonarReading, Stamped, StateMachine)

import helpers

REPO = Path(__file__).resolve().parents[3]
V = json.loads((REPO / "docs/interfaces/serial_vectors.json").read_text())
ST = V["staleness_s"]
EPS = 1e-6


def fresh(rx, now, limit):
    return (rx is not None and isinstance(rx, (int, float)) and math.isfinite(rx)
            and -EPS <= now - rx <= limit + EPS)


def oracle_treat_allowed(inp, now):
    """Independent statement of when TREAT may be emitted."""
    def st_ok(st, limit):
        return isinstance(st, Stamped) and fresh(st.rx, now, limit)
    if not (st_ok(inp.pose, ST["pose"]) and st_ok(inp.health, ST["health"])
            and fresh(inp.mega_rx, now, ST["mega_any_line"])
            and fresh(inp.audio_rx, now, ST["audio"])
            and st_ok(inp.sonar, ST["sonar"]) and st_ok(inp.bearing, ST["bearing"])
            and st_ok(inp.gate, ST["gate"])):
        return False
    p, h = inp.pose.value, inp.health.value
    if not isinstance(p, dict) or p.get("tracking_state") != "normal":
        return False
    for key, n in (("pos", 3), ("quat", 4), ("euler", 3)):
        v = p.get(key)
        if not (isinstance(v, list) and len(v) == n
                and all(isinstance(x, float) and math.isfinite(x) for x in v)):
            return False
    if not isinstance(h, dict) or h.get("recommendation") == "stop":
        return False
    s = inp.sonar.value
    if not (s.valid and isinstance(s.distance_cm, float)
            and math.isfinite(s.distance_cm) and s.distance_cm <= 50.0):
        return False
    b = inp.bearing.value
    if not (isinstance(b, dict) and isinstance(b.get("confidence"), float)
            and b["confidence"] >= 0.6):
        return False
    return isinstance(inp.gate.value, dict) and inp.gate.value.get("decision") == "TREAT"


class Timeline:
    """Random outages per input; mostly healthy so TREAT is reachable."""

    INPUTS = ("pose", "health", "mega", "audio", "sonar", "bearing", "gate")

    def __init__(self, rng, steps):
        self.rng = rng
        self.out = {k: [] for k in self.INPUTS}
        for k in self.INPUTS:
            for _ in range(rng.randint(0, 3)):
                a = rng.randint(0, steps)
                self.out[k].append((a, a + rng.randint(1, 30)))
        self.last_rx = {k: None for k in self.INPUTS}

    def down(self, k, i):
        return any(a <= i < b for a, b in self.out[k])

    def rx(self, k, i, now):
        if not self.down(k, i):
            self.last_rx[k] = now - self.rng.choice((0.0, 0.0, 0.01, 0.05))
        return self.last_rx[k]


def corrupt(rng, value, p_bad):
    roll = rng.random()
    if roll < p_bad:
        return rng.choice([float("nan"), float("inf"), None])
    return value


def random_inputs(rng, tl, i, now, dist, reply, p_bad):
    def stamp(k, value):
        rx = tl.rx(k, i, now)
        if rx is None:
            return None
        if rng.random() < p_bad / 2:
            rx = now + 1.0  # from the future
        return Stamped(value, rx)

    def bad(p=p_bad):
        return rng.random() < p

    p = helpers.pose(i + 1, float(i + 1),
                     tracking=rng.choice(["limited", "not_available"]) if bad() else "normal")
    p["pos"][0] = corrupt(rng, 0.0, p_bad)
    h = helpers.health(i + 1, float(i + 1),
                       recommendation=rng.choice(["slow", "stop"]) if bad() else "go")
    d = corrupt(rng, dist, p_bad)
    sonar = SonarReading(None, False) if bad() else SonarReading(d, d is not None)
    b = helpers.bearing(corrupt(rng, rng.uniform(-90, 90), p_bad),
                        rng.choice([0.3, 0.6, 0.59, None]) if bad() else 0.9, now)
    g = helpers.gate(rng.choice(["HOLD", "STOP", "treat", None]) if bad(3 * p_bad)
                     else "TREAT", now)
    mega_rx = tl.rx("mega", i, now)
    audio_rx = tl.rx("audio", i, now)
    return Inputs(
        pose=stamp("pose", p), health=stamp("health", h),
        mega_rx=corrupt(rng, mega_rx, p_bad) if mega_rx is not None else None,
        mega_reply=Stamped(reply, now) if reply is not None else None,
        audio_rx=audio_rx, trigger=rng.random() < 0.1,
        sonar=stamp("sonar", sonar), bearing=stamp("bearing", b),
        gate=stamp("gate", g))


class TestStateMachineProperties(unittest.TestCase):
    def test_never_treat_while_stale_500_timelines(self):
        treats = arrived = 0
        for seed in range(500):
            rng = random.Random(seed)
            steps = 150
            tl = Timeline(rng, steps)
            drive_on = rng.random() < 0.5
            p_bad = rng.choice([0.0, 0.002, 0.01, 0.05])
            sm = StateMachine(Config(enable_drive=drive_on))
            now, dist, reply = 0.0, 300.0, "HOLD"
            for i in range(steps):
                r = rng.random()
                now += 0.1 if r < 0.9 else (rng.uniform(0, 0.6) if r < 0.99 else -0.2)
                if sm.state in ("APPROACH", "ARRIVED"):
                    dist = max(20.0, dist - rng.uniform(0, 40))
                inp = random_inputs(rng, tl, i, now, dist, reply, p_bad)
                out = sm.step(inp, now)
                self.assertIn(out.state, STATES)
                self.assertIn(out.mega_cmd, DECISIONS)
                if not drive_on:
                    self.assertIsNone(out.drive)
                if out.mega_cmd == "TREAT":
                    treats += 1
                    self.assertEqual(out.state, ARRIVED, (seed, i))
                    self.assertTrue(oracle_treat_allowed(inp, now), (seed, i, inp))
                if out.state == ARRIVED:
                    arrived += 1
                # The fake Mega echoes the command a step later, mostly.
                reply = out.mega_cmd if rng.random() < 0.95 else rng.choice(
                    [None, "HOLD", "STOP", "TREAT"])
        # Not vacuous: TREAT was actually reached in many timelines.
        self.assertGreater(treats, 100)
        self.assertGreater(arrived, treats)


class TestWorldProperties(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-prop-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_random_worlds_grammar_and_never_treat_stale(self):
        treats = 0
        for seed in range(40):
            rng = random.Random(1000 + seed)

            def maybe(p_none, value):
                return None if rng.random() < p_none else value

            w = SimWorld(
                self.dir, seed=seed, enable_drive=rng.random() < 0.5,
                sound_at=maybe(0.2, rng.uniform(2.5, 6.0)),
                bearing_at=maybe(0.2, rng.uniform(3.0, 7.0)),
                bearing_deg=rng.uniform(-90, 90),
                bearing_conf=rng.choice([0.9, 0.9, 0.9, 0.5]),
                gate_decision=rng.choice(["TREAT", "TREAT", "TREAT", "STOP", None]),
                pose_die_at=maybe(0.7, rng.uniform(4.0, 12.0)),
                cut_mega_at=maybe(0.7, rng.uniform(5.0, 12.0)),
                audio_stop_at=maybe(0.7, rng.uniform(5.0, 12.0)))
            while w.clock.now() < 14.0:
                out = w.step()
                inp = w.runner.inputs(False)
                if out.mega_cmd == "TREAT":
                    treats += 1
                    self.assertTrue(oracle_treat_allowed(inp, w.clock.now()), seed)
            for data in w.transport.written:
                self.assertLessEqual(len(data), protocol.HOST_LINE_MAX)
                self.assertIn(protocol.parse_host_line(data), protocol.HOST_TOKENS)
            self.assertEqual(w.link.lines_bad, 0, seed)
        self.assertGreater(treats, 0)

    def test_scheduler_only_emits_grammar(self):
        rng = random.Random(5)
        s = HostScheduler()
        t = 0.0
        for _ in range(5000):
            t += rng.uniform(0, 0.4)
            for tok in s.due(t, rng.choice(DECISIONS)):
                self.assertLessEqual(len(protocol.encode_host(tok)), 16)


class RandomTransport:
    def __init__(self, rng, valid_lines):
        self.rng, self.valid = rng, valid_lines
        self.written = []

    def write(self, data):
        self.written.append(data)

    def read(self):
        r = self.rng.random()
        if r < 0.3:
            return bytes(self.rng.randrange(256) for _ in range(self.rng.randint(0, 300)))
        if r < 0.6:
            line = bytearray(self.rng.choice(self.valid))
            for _ in range(self.rng.randint(0, 4)):
                if line:
                    line[self.rng.randrange(len(line))] = self.rng.randrange(256)
            return bytes(line) + self.rng.choice([b"\n", b"\r\n", b""])
        if r < 0.8:
            return self.rng.choice(self.valid) + b"\r\n"
        return self.rng.choice([b"[1]\n", b"5\n", b"null\n", b"{}\n", b"\n" * 5,
                                b"x" * 1000, b'{"type":"sonar"}\n'])

    def close(self):
        pass


class TestFuzz(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-fuzz-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.valid = [c["line"].encode() for c in V["mega_to_host_valid"]]

    def test_parser_random_bytes_never_crash(self):
        rng = random.Random(11)
        for _ in range(5000):
            raw = bytes(rng.randrange(256) for _ in range(rng.randint(0, 200)))
            try:
                msg = protocol.parse_mega_line(raw)
                self.assertIn(msg.type, protocol.MEGA_TYPES)
            except ProtocolError:
                pass
        for _ in range(5000):
            line = bytearray(rng.choice(self.valid))
            for _ in range(rng.randint(1, 3)):
                line[rng.randrange(len(line))] = rng.randrange(256)
            try:
                protocol.parse_mega_line(bytes(line))
            except ProtocolError:
                pass

    def test_link_and_bridge_never_crash(self):
        rng = random.Random(12)
        clock = FakeClock(0.0)
        link = MegaLink(RandomTransport(rng, self.valid), clock, self.dir,
                        source="SYNTHETIC")
        real = link.bridge.handle_line
        seen = []

        def checked(line, *a, **k):
            obj = json.loads(line)
            assert isinstance(obj, dict), line
            assert len(line.encode()) <= protocol.MEGA_CONTENT_MAX, line
            seen.append(obj.get("type"))
            return real(line, *a, **k)

        link.bridge.handle_line = checked
        try:
            for _ in range(3000):
                clock.advance(0.01)
                link.poll()
        finally:
            link.bridge.handle_line = real
        self.assertGreater(link.lines_ok, 100)
        self.assertGreater(link.lines_bad, 100)
        self.assertTrue(set(seen) <= {"sonar", "heartbeat"})
        self.assertLessEqual(len(link.reader._buf), protocol.MEGA_LINE_MAX)

    def test_fake_mega_random_input_never_crash(self):
        rng = random.Random(13)
        clock = FakeClock(0.0)
        mega = FakeMega(clock)
        tokens = [b"TREAT\n", b"HOLD\n", b"STOP\n", b"PING\n"]
        for _ in range(3000):
            clock.advance(rng.uniform(0, 0.05))
            if rng.random() < 0.5:
                data = bytes(rng.randrange(256) for _ in range(rng.randint(0, 40)))
            else:
                data = rng.choice(tokens)
            mega.receive(data)
            self.assertLessEqual(len(mega._buf), protocol.HOST_LINE_MAX - 1)
            self.assertIn(mega.state, DECISIONS)
            for line in mega.drain().split(b"\r\n"):
                if line:
                    self.assertLessEqual(len(line) + 2, protocol.MEGA_LINE_MAX)
                    protocol.parse_mega_line(line)


if __name__ == "__main__":
    unittest.main()
