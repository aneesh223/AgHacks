"""Protocol encode and parse, checked against the shared vectors."""

import json
import unittest
from pathlib import Path

from controller import protocol
from controller.clock import FakeClock, MonotonicClock
from controller.protocol import ProtocolError

REPO = Path(__file__).resolve().parents[3]
VECTORS = json.loads((REPO / "docs/interfaces/serial_vectors.json")
                     .read_text(encoding="utf-8"))


class TestHostEncode(unittest.TestCase):
    def test_tokens_match_vectors(self):
        self.assertEqual(list(protocol.HOST_TOKENS), VECTORS["host_tokens"])
        self.assertEqual(list(protocol.DECISIONS), VECTORS["decision_states"])
        self.assertEqual(list(protocol.CAUSES), VECTORS["decision_causes"])
        self.assertEqual(protocol.HOST_LINE_MAX,
                         VECTORS["limits"]["host_line_max_bytes"])
        self.assertEqual(protocol.MEGA_LINE_MAX,
                         VECTORS["limits"]["mega_line_max_bytes"])

    def test_encode_each_token(self):
        for tok in protocol.HOST_TOKENS:
            b = protocol.encode_host(tok)
            self.assertEqual(b, tok.encode("ascii") + b"\n")
            self.assertLessEqual(len(b), protocol.HOST_LINE_MAX)

    def test_encode_refuses_anything_else(self):
        for bad in ("treat", "TREAT\n", " HOLD", "GO", "", "PING ", None, 1,
                    b"TREAT", "TREATX", "HOLD\r"):
            with self.assertRaises(ProtocolError, msg=repr(bad)):
                protocol.encode_host(bad)


class TestHostParse(unittest.TestCase):
    def test_valid_vectors(self):
        for case in VECTORS["host_to_mega_valid"]:
            line = case["line"].encode("utf-8")
            self.assertEqual(protocol.parse_host_line(line), case["token"],
                             case["name"])

    def test_invalid_vectors(self):
        for case in VECTORS["host_to_mega_invalid"]:
            line = case["line"].encode("utf-8")
            with self.assertRaises(ProtocolError, msg=case["name"]):
                protocol.parse_host_line(line)

    def test_requires_terminator(self):
        with self.assertRaises(ProtocolError):
            protocol.parse_host_line(b"TREAT")

    def test_match_content(self):
        self.assertEqual(protocol.match_host_content(b"STOP\r"), "STOP")
        self.assertIsNone(protocol.match_host_content(b"STOP\r\r"))
        self.assertIsNone(protocol.match_host_content(b"A" * 20))


class TestMegaParse(unittest.TestCase):
    def test_valid_vectors_both_terminators(self):
        for case in VECTORS["mega_to_host_valid"]:
            for term in (b"", b"\n", b"\r\n"):
                msg = protocol.parse_mega_line(case["line"].encode() + term)
                self.assertEqual(msg.type, case["type"], case["name"])
                if case["type"] == "decision":
                    self.assertEqual(msg.state, case["state"])
                    self.assertEqual(msg.cause, case["cause"])

    def test_invalid_vectors(self):
        for case in VECTORS["mega_to_host_invalid"]:
            for term in (b"", b"\r\n"):
                with self.assertRaises(ProtocolError, msg=case["name"]):
                    protocol.parse_mega_line(case["line"].encode("utf-8") + term)

    def test_sonar_fields(self):
        msg = protocol.parse_mega_line(
            b'{"type":"sonar","t_ms":5,"distance_cm":42.5,"valid":true}')
        self.assertEqual(msg.t_ms, 5)
        self.assertEqual(msg.distance_cm, 42.5)
        self.assertTrue(msg.valid)
        msg = protocol.parse_mega_line(
            b'{"type":"sonar","t_ms":5,"distance_cm":null,"valid":false}')
        self.assertIsNone(msg.distance_cm)
        self.assertFalse(msg.valid)

    def test_str_input_and_garbage(self):
        self.assertEqual(protocol.parse_mega_line(
            '{"type":"heartbeat","t_ms":1}').type, "heartbeat")
        for bad in (b"\xff\xfe", b"{", b"{}", b'{"type":"decision"}', None, 3):
            with self.assertRaises(ProtocolError):
                protocol.parse_mega_line(bad)

    def test_encoders_roundtrip_and_cap(self):
        for state in protocol.DECISIONS:
            for cause in protocol.CAUSES:
                line = protocol.encode_decision_reply(4294967295, state, cause)
                self.assertTrue(line.endswith(b"\r\n"))
                self.assertLessEqual(len(line), protocol.MEGA_LINE_MAX)
                msg = protocol.parse_mega_line(line)
                self.assertEqual((msg.state, msg.cause), (state, cause))
        for d in (None, 2.0, 399.9):
            line = protocol.encode_sonar(4294967295, d)
            self.assertLessEqual(len(line), protocol.MEGA_LINE_MAX)
            self.assertEqual(protocol.parse_mega_line(line).distance_cm, d)
        line = protocol.encode_heartbeat(4294967295, 4294967, 99999, 99999)
        self.assertLessEqual(len(line), protocol.MEGA_LINE_MAX)
        with self.assertRaises(ProtocolError):
            protocol.encode_decision_reply(1, "GO", "cmd")


class TestStrictJson(unittest.TestCase):
    def test_rejects_constants_and_duplicates(self):
        for text in ('{"a":NaN}', '{"a":Infinity}', '{"a":-Infinity}',
                     '{"a":1,"a":2}', '{"a":1e999}'):
            with self.assertRaises(ValueError, msg=text):
                protocol.strict_loads(text)
        self.assertEqual(protocol.strict_loads('{"a":[1,2.5]}'), {"a": [1, 2.5]})


class TestClock(unittest.TestCase):
    def test_fake_clock(self):
        c = FakeClock(10.0)
        self.assertEqual(c.now(), 10.0)
        c.advance(0.25)
        self.assertEqual(c.now(), 10.25)
        for bad in (-0.1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                c.advance(bad)

    def test_monotonic_clock_never_goes_back(self):
        c = MonotonicClock()
        a = c.now()
        self.assertGreaterEqual(c.now(), a)


if __name__ == "__main__":
    unittest.main()
