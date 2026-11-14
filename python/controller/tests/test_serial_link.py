"""Serial line reader, Mega link, and transports (no hardware, no pyserial)."""

import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

from controller import protocol
from controller.clock import FakeClock
from controller.serial_link import (LineReader, MegaLink, SerialTransport,
                                    SerialUnavailable)


class ScriptedTransport:
    def __init__(self):
        self.chunks = []
        self.written = []

    def write(self, data):
        self.written.append(bytes(data))

    def read(self):
        return self.chunks.pop(0) if self.chunks else b""

    def close(self):
        pass


class TestLineReader(unittest.TestCase):
    def test_splits_and_keeps_partial(self):
        r = LineReader(160)
        self.assertEqual(r.feed(b"ab"), [])
        self.assertEqual(r.feed(b"c\r\nde\n"), [(b"abc\r", True), (b"de", True)])

    def test_cap_counts_terminator(self):
        r = LineReader(10)
        self.assertEqual(r.feed(b"123456789\n"), [(b"123456789", True)])
        self.assertEqual(r.feed(b"1234567890\n"), [(b"", False)])

    def test_overflow_discards_through_newline(self):
        r = LineReader(10)
        self.assertEqual(r.feed(b"x" * 25), [])
        self.assertEqual(r.feed(b"y" * 25), [])
        self.assertEqual(r.feed(b"zz\nok\n"), [(b"", False), (b"ok", True)])
        self.assertLessEqual(len(r._buf), 10)


class TestMegaLink(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-link-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.clock = FakeClock(50.0)
        self.t = ScriptedTransport()
        self.link = MegaLink(self.t, self.clock, self.dir, source="SYNTHETIC")

    def test_sonar_goes_through_bridge_and_log(self):
        self.t.chunks.append(protocol.encode_sonar(100, 42.5))
        self.clock.advance(0.1)
        msgs = self.link.poll()
        self.assertEqual([m.type for m in msgs], ["sonar"])
        self.assertEqual(self.link.sonar.rx, 50.1)
        self.assertEqual(self.link.sonar.value.distance_cm, 42.5)
        self.assertTrue(self.link.sonar.value.valid)
        self.assertEqual(self.link.last_rx, 50.1)
        self.assertEqual(self.link.sonar_state.latest["distance_cm"], 42.5)
        self.assertTrue(self.link.log_path.endswith(".jsonl"))
        with open(self.link.log_path) as f:
            self.assertIn('"distance_cm": 42.5', f.read())

    def test_heartbeat_and_decision(self):
        self.t.chunks.append(protocol.encode_heartbeat(1000, 1, 10, 9)
                             + protocol.encode_decision_reply(1001, "HOLD", "boot"))
        self.link.poll()
        self.assertEqual(self.link.reply.value, "HOLD")
        self.assertEqual(self.link.reply_cause, "boot")
        self.assertEqual(self.link.lines_ok, 2)
        self.assertEqual(self.link.replies[-1].cause, "boot")

    def test_bad_lines_never_crash_and_never_refresh(self):
        for raw in (b"[1]\r\n", b"5\n", b"null\n", b'"x"\n', b"\xff\xfe\n",
                    b'{"type":"sonar","t_ms":1,"distance_cm":NaN,"valid":true}\n',
                    b"x" * 500 + b"\n", b'{"type":"what"}\n', b"\n"):
            self.t.chunks.append(raw)
            self.link.poll()
        self.assertIsNone(self.link.last_rx)
        self.assertEqual(self.link.lines_ok, 0)
        self.assertEqual(self.link.lines_bad, 9)

    def test_bridge_exception_counts_bad(self):
        with mock.patch.object(self.link.bridge, "handle_line",
                               side_effect=RuntimeError("boom")):
            self.t.chunks.append(protocol.encode_sonar(100, 42.5))
            self.link.poll()
        self.assertIsNone(self.link.sonar)
        self.assertEqual(self.link.lines_bad, 1)
        self.assertEqual(self.link.bridge_errors, 1)

    def test_send(self):
        self.link.send("TREAT")
        self.link.send("PING")
        self.assertEqual(self.t.written, [b"TREAT\n", b"PING\n"])
        self.assertEqual(self.link.last_sent, "PING")
        with self.assertRaises(protocol.ProtocolError):
            self.link.send("treat")
        self.assertEqual(len(self.t.written), 2)


class FakeSerialModule(types.ModuleType):
    def __init__(self):
        super().__init__("serial")
        self.calls = []
        mod = self

        class Serial:
            def __init__(self, **kw):
                mod.calls.append(kw)
                self.in_waiting = 0

            def read(self, n):
                return b""

            def write(self, data):
                return len(data)

            def close(self):
                pass

        self.Serial = Serial


class TestSerialTransport(unittest.TestCase):
    def test_missing_pyserial_is_clear(self):
        with mock.patch.dict(sys.modules, {"serial": None}):
            with self.assertRaises(SerialUnavailable) as cm:
                SerialTransport("/dev/null-test")
        self.assertIn("pip install pyserial", str(cm.exception))

    def test_opens_exclusive_115200_8n1(self):
        fake = FakeSerialModule()
        with mock.patch.dict(sys.modules, {"serial": fake}):
            tr = SerialTransport("/dev/tty.fake")
            self.assertEqual(tr.read(), b"")
            tr.write(b"PING\n")
            tr.close()
        kw = fake.calls[0]
        self.assertEqual(kw["port"], "/dev/tty.fake")
        self.assertEqual(kw["baudrate"], 115200)
        self.assertTrue(kw["exclusive"])
        self.assertEqual((kw["bytesize"], kw["parity"], kw["stopbits"]), (8, "N", 1))
        self.assertEqual(kw["timeout"], 0)


class TestBridgeImport(unittest.TestCase):
    def test_bridge_is_the_repo_file(self):
        from controller.paths import REPO_ROOT, load_bridge
        b = load_bridge()
        self.assertEqual(os.path.realpath(b.__file__),
                         os.path.realpath(os.path.join(
                             REPO_ROOT, "firmware", "arduino", "bridge.py")))
        self.assertEqual(b.DEFAULT_BAUD, 115200)


if __name__ == "__main__":
    unittest.main()
