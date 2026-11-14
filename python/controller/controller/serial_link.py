"""Mega serial link: transports, the capped line reader, and MegaLink.

The controller owns the Mega port. Every line the Mega sends comes
through MegaLink.poll():
- decision replies are parsed by controller.protocol;
- sonar and heartbeat lines are first checked by controller.protocol
  (length cap, strict JSON, object with a known type), then handed to
  firmware/arduino/bridge.py handle_line with a bridge.SonarState, which
  logs them to the --log-dir. Every handle_line call is guarded: an
  exception or a False return counts as a bad line.
Separately, MegaLink stamps each good line with the controller's own
receive time on the injected clock; only that time is used for staleness.

SerialTransport imports pyserial lazily and opens the port with
exclusive=True at 115200 8N1 (DESIGN). FakeTransport connects to a
SYNTHETIC peer such as controller.fakes.FakeMega.
"""

import os
import threading
import time
from collections import deque

from .paths import load_bridge
from .protocol import MEGA_LINE_MAX, ProtocolError, encode_drive, encode_host, parse_mega_line
from .state_machine import SonarReading, Stamped
from .warn import RateLimitedWarn

BAUD = 115200  # DESIGN, matches mega_sonar.ino and bridge.DEFAULT_BAUD
PYSERIAL_HINT = ("pyserial is not installed. Install it into the repo venv: "
                 ".venv/bin/python -m pip install pyserial")


class SerialUnavailable(RuntimeError):
    pass


class FakeTransport:
    """In-memory transport to a SYNTHETIC peer with receive(bytes),
    tick(), and drain() -> bytes. Set cut = True to simulate a pulled
    cable: writes are lost and anything the peer sends is dropped."""

    def __init__(self, peer):
        self.peer = peer
        self.cut = False
        self.written = []

    def write(self, data):
        data = bytes(data)
        self.written.append(data)
        if not self.cut:
            self.peer.receive(data)

    def read(self):
        self.peer.tick()
        out = self.peer.drain()
        return b"" if self.cut else out

    def close(self):
        pass


class SerialTransport:
    """pyserial transport, non-blocking reads. UNTESTED on hardware."""

    def __init__(self, port, baud=BAUD):
        try:
            import serial  # noqa: F401  (lazy: tests run without pyserial)
        except ImportError:
            raise SerialUnavailable(PYSERIAL_HINT)
        if serial is None:
            raise SerialUnavailable(PYSERIAL_HINT)
        self.port = port
        self.ser = serial.Serial(port=port, baudrate=baud, bytesize=8,
                                 parity="N", stopbits=1, timeout=0,
                                 write_timeout=0.5, exclusive=True)
        # Opening resets the Mega; bytes queued before the reset are stale.
        reset = getattr(self.ser, "reset_input_buffer", None)
        if reset is not None:
            reset()

    def write(self, data):
        self.ser.write(bytes(data))

    def read(self):
        n = getattr(self.ser, "in_waiting", 0) or 0
        if n <= 0:
            return b""
        return self.ser.read(min(n, 4096))

    def close(self):
        self.ser.close()


class LineReader:
    """Splits a byte stream into lines of at most max_bytes including
    the LF. A longer line is discarded through the next LF and reported
    once as (b"", False). The internal buffer never exceeds max_bytes."""

    def __init__(self, max_bytes=MEGA_LINE_MAX):
        self.max = int(max_bytes)
        self._buf = b""
        self._discarding = False

    def feed(self, data):
        out = []
        if not data:
            return out
        parts = bytes(data).split(b"\n")
        for part in parts[:-1]:
            full = self._buf + part
            self._buf = b""
            if self._discarding or len(full) + 1 > self.max:
                out.append((b"", False))
            else:
                out.append((full, True))
            self._discarding = False
        tail = parts[-1]
        if not self._discarding and tail:
            self._buf += tail
            if len(self._buf) + 1 > self.max:
                self._buf = b""
                self._discarding = True
        return out


class MegaLink:
    def __init__(self, transport, clock, log_dir, source="USB", port=None,
                 verbose=False, max_replies=256):
        self.transport = transport
        self.clock = clock
        self.bridge = load_bridge()
        self.sonar_state = self.bridge.SonarState(source, port)
        os.makedirs(log_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S")
        self.log_path = os.path.join(
            os.path.abspath(log_dir), "mega-%s-%d.jsonl" % (stamp, os.getpid()))
        self.log_lock = threading.Lock()
        self.verbose = verbose
        self.reader = LineReader(MEGA_LINE_MAX)
        self.lines_ok = 0
        self.lines_bad = 0
        self.bridge_errors = 0
        self.last_rx = None      # controller time of the last good line
        self.sonar = None        # Stamped(SonarReading)
        self.reply = None        # Stamped(state) of the last decision reply
        self.reply_cause = None
        self.replies = deque(maxlen=max_replies)  # MegaMessage, with .rx
        self.last_sent = None
        self.sent = 0
        self.warner = RateLimitedWarn(clock)

    def reset_reader(self):
        """Forget any partial line (used when the transport is replaced)."""
        self.reader = LineReader(MEGA_LINE_MAX)

    def send(self, token):
        data = encode_host(token)  # raises before anything is written
        self.transport.write(data)
        self.last_sent = token
        self.sent += 1

    def send_drive(self, token):
        """Only the explicit teleop path may write motor commands."""
        self.transport.write(encode_drive(token))
        self.last_sent = token
        self.sent += 1

    def _bridge(self, msg):
        try:
            ok = self.bridge.handle_line(msg.line, self.sonar_state,
                                         self.log_path, self.log_lock,
                                         self.verbose)
        except Exception as e:  # guarded: the bridge must never crash the loop
            self.bridge_errors += 1
            self.warner.warn("bridge", "bridge.handle_line or its log write failed "
                             "(%d so far): %r" % (self.bridge_errors, e))
            return False
        if ok is not True:
            self.bridge_errors += 1
            self.warner.warn("bridge", "bridge.handle_line rejected a checked line "
                             "(%d so far)" % self.bridge_errors)
            return False
        return True

    def poll(self):
        """Read what is available and process complete lines. A transport
        error propagates to the caller (Runner.tick guards it)."""
        data = self.transport.read()
        msgs = []
        for line, ok in self.reader.feed(data):
            now = self.clock.now()
            if not ok:
                self.lines_bad += 1
                continue
            try:
                msg = parse_mega_line(line)
            except ProtocolError:
                self.lines_bad += 1
                continue
            if msg.type in ("sonar", "heartbeat") and not self._bridge(msg):
                self.lines_bad += 1
                continue
            msg.rx = now
            self.lines_ok += 1
            self.last_rx = now
            if msg.type == "sonar":
                self.sonar = Stamped(SonarReading(msg.distance_cm, msg.valid), now)
            elif msg.type == "decision":
                self.reply = Stamped(msg.state, now)
                self.reply_cause = msg.cause
                self.replies.append(msg)
            msgs.append(msg)
        return msgs

    def close(self):
        self.transport.close()
