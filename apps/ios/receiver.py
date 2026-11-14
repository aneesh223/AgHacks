#!/usr/bin/env python3
"""PocketNav laptop receiver.

Receives the live WebSocket stream from the PocketNav iOS app and writes
it to JSONL files in exactly the same timestamped format the iOS app
logs locally and the Python integrity layer consumes: one JSON object
per line, with the common fields t, t_mono, seq, type, and run_id.

Stdlib only: no pip install needed. The WebSocket server (RFC 6455
handshake plus frame decoding) is implemented here with the socket
module, about 150 lines, so the laptop works on event Wi-Fi with
nothing to install.

Usage:
    python3 receiver.py
    python3 receiver.py --port 8765 --outdir ./pocketnav-runs

At startup the receiver prints a pairing URL and, on a terminal, its QR
code. Scan it with the phone and confirm the laptop connection.

Output:
    <outdir>/<run_id>.jsonl   one file per run, named by the run_id
                              the phone sends in its session_start
    <outdir>/run-<stamp>.jsonl fallback if records arrive before any
                              session_start (should not happen)

Self-test (no phone needed):
    python3 receiver.py --selftest
Spins up the server on localhost, connects a minimal client, sends
one record of each type, and checks the output file. Exit 0 on PASS.

Honesty note: this receiver records what the phone sends. It does not
improve accuracy, and nothing it writes proves anything about robot
performance. ARKit is Apple's VIO; phone LiDAR range is 5 m; phone
GPS is 0.5-1.8 m in open sky, far worse than RTK.
"""

import argparse
import base64
import hashlib
import json
import math
import os
import re
import socket
import socketserver
import sys
import threading
import time
from datetime import datetime, timezone

from pairing_qr import pairing_url, qr_matrix, render_terminal

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

# Record types printed in full as they arrive. Pose, IMU, and GPS are
# high rate, so they are counted and summarized every 5 seconds instead.
VERBOSE_TYPES = {"session_start", "checkpoint", "health", "event"}

# Trust boundary (the receiver binds to the demo LAN). Record types the
# phone sends (MessageType in PocketNav/Models.swift); anything else is
# dropped.
KNOWN_TYPES = {"session_start", "pose", "imu", "gps", "checkpoint",
               "health", "event", "uwb"}
# run_id becomes a file name. The phone sends
# "pocketnav-<UTC stamp>-<UUID>" (RunIdentity.makeRunID); the fallback is "run-<stamp>". Allow only a
# bounded plain name: no separators, no leading dot, so no absolute or
# traversal path can be formed.
RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
# Largest accepted WebSocket message, one frame or a fragmented total.
# Phone records are well under 4 KB.
MAX_MESSAGE_BYTES = 1024 * 1024


# DESIGN. Deepest bracket nesting accepted in one message. The app's
# records nest at most 3 deep. Checked by a linear scan because whether
# json.loads raises on deep nesting depends on the Python version (it
# does on 3.11, it does not on 3.14).
MAX_JSON_DEPTH = 32


def json_nests_deeper_than(text, limit):
    """True when brackets outside JSON strings nest deeper than limit."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            if depth > limit:
                return True
        elif ch in "]}":
            depth -= 1
    return False


def valid_run_id(run_id):
    return isinstance(run_id, str) and RUN_ID_RE.fullmatch(run_id) is not None


def lan_ip():
    """Best-effort LAN IP for the phone to connect to. Opens a UDP
    socket and reads the local address; no packets are sent."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


class RunWriter:
    """Thread-safe append writer, one JSONL file per run_id."""

    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.lock = threading.Lock()
        self.handles = {}  # run_id -> open file handle
        self.counts = {}   # run_id -> {type -> count}
        self.fallback_id = None

    def _open(self, run_id):
        # File-write boundary: refuse any name that could leave outdir.
        if not valid_run_id(run_id):
            raise ValueError("unsafe run_id %r" % (run_id,))
        path = os.path.join(self.outdir, run_id + ".jsonl")
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(self.outdir):
            raise ValueError("run_id %r escapes the output directory" % (run_id,))
        fh = open(path, "a", encoding="utf-8")
        self.handles[run_id] = fh
        self.counts.setdefault(run_id, {})
        print("[receiver] opened %s" % path, flush=True)
        return fh

    def append(self, run_id, line):
        with self.lock:
            fh = self.handles.get(run_id)
            if fh is None:
                fh = self._open(run_id)
            fh.write(line + "\n")
            fh.flush()

    def count(self, run_id, msg_type):
        with self.lock:
            bucket = self.counts.setdefault(run_id, {})
            bucket[msg_type] = bucket.get(msg_type, 0) + 1

    def snapshot_counts(self):
        with self.lock:
            return {k: dict(v) for k, v in self.counts.items()}

    def fallback_run_id(self):
        if self.fallback_id is None:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            self.fallback_id = "run-" + stamp
        return self.fallback_id

    def close_all(self):
        with self.lock:
            for fh in self.handles.values():
                try:
                    fh.close()
                except OSError:
                    pass
            self.handles.clear()


def summarize(record):
    """One-line human summary for verbose record types."""
    t = record.get("type")
    if t == "session_start":
        return ("session_start run=%s device=%s scene_depth=%s mesh=%s markers=%s"
                % (record.get("run_id"), record.get("device"),
                   record.get("scene_depth_enabled"), record.get("mesh_enabled"),
                   ",".join(record.get("marker_names") or [])))
    if t == "checkpoint":
        pos = record.get("pos") or [0, 0, 0]
        return ("checkpoint %s pos=(%.2f, %.2f, %.2f) count=%d first=%s"
                % (record.get("checkpoint_id"), pos[0], pos[1], pos[2],
                   record.get("count"), record.get("first_seen")))
    if t == "health":
        return ("health gps=%s(%.2f) vio=%s(%.2f) lidar=%s(%.2f) "
                "quarantined=%s sigma=%.2f m rec=%s"
                % (record.get("gps", {}).get("state"), record.get("gps", {}).get("score", 0),
                   record.get("vio", {}).get("state"), record.get("vio", {}).get("score", 0),
                   record.get("lidar", {}).get("state"), record.get("lidar", {}).get("score", 0),
                   ",".join(record.get("quarantined") or []) or "none",
                   record.get("sigma_m", 0), record.get("recommendation")))
    if t == "event":
        # What the phone heard on Listen, on its own easy-to-spot line. The phone builds the
        # message in a fixed order (ListenResultEvent in RoverLogic); it is printed as sent.
        if record.get("name") == "listen_result":
            return "LISTEN RESULT %s" % record.get("message")
        return "event %s: %s" % (record.get("name"), record.get("message"))
    return json.dumps(record)


UWB_QUALITIES = {"high", "degraded", "unavailable"}


def _is_num(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:  # an int past float range
        return False


def _is_opt_bool(v):
    # Not `v in (None, True, False)`: that accepts 0, 1, and 1.0.
    return v is None or isinstance(v, bool)


def uwb_problem(r):
    """Return why a uwb record is invalid, or None if it is valid.
    Mirrors UWBRecord in uwb/UWBModels.swift: null means not measured,
    and the record may never claim more than it measured."""
    if not (_is_num(r.get("t")) and _is_num(r.get("t_mono"))
            and isinstance(r.get("seq"), int) and not isinstance(r.get("seq"), bool)
            and isinstance(r.get("run_id"), str) and r["run_id"]):
        return "envelope fields t, t_mono, seq, run_id missing or invalid"
    if not isinstance(r.get("peer_id"), str) or not r["peer_id"]:
        return "peer_id missing"
    d = r.get("distance_m")
    if d is not None and not (_is_num(d) and d >= 0):
        return "distance_m must be null or a finite number >= 0"
    direction = r.get("direction")
    if direction is not None and not (isinstance(direction, list) and len(direction) == 3
                                      and all(_is_num(x) for x in direction)):
        return "direction must be null or [x, y, z]"
    a = r.get("horizontal_angle")
    if a is not None and not _is_num(a):
        return "horizontal_angle must be null or a finite number"
    if not isinstance(r.get("quality"), str) or r["quality"] not in UWB_QUALITIES:
        return "quality must be one of high, degraded, unavailable"
    if d is None and r["quality"] != "unavailable":
        return "quality claimed with no distance"
    for key in ("edm_local_supported", "edm_requested"):
        if not isinstance(r.get(key), bool):
            return "%s must be a bool" % key
    if not _is_opt_bool(r.get("edm_peer_supported")):
        return "edm_peer_supported must be null or a bool"
    active = r.get("edm_active")
    if not _is_opt_bool(active):
        return "edm_active must be null or a bool"
    if active is True and not (r["edm_requested"] and r["edm_local_supported"]
                               and r.get("edm_peer_supported") is True):
        return "edm_active claimed without local and peer support and a request"
    return None


class PocketNavHandler(socketserver.StreamRequestHandler):
    """One WebSocket connection from one phone. Handles the HTTP
    upgrade handshake, then decodes frames until the client closes."""

    def handle(self):
        try:
            if not self._handshake():
                return
        except (OSError, ValueError) as exc:
            print("[receiver] handshake failed from %s: %s" % (self.client_address, exc), flush=True)
            return
        print("[receiver] phone connected from %s" % (self.client_address[0],), flush=True)
        try:
            self._frame_loop()
        except (OSError, ValueError) as exc:
            print("[receiver] connection error from %s: %s" % (self.client_address, exc), flush=True)
        print("[receiver] phone disconnected (%s)" % (self.client_address[0],), flush=True)

    # -- handshake --

    def _read_headers(self):
        """Read the HTTP request head. Returns (request_line, headers)."""
        request_line = self.rfile.readline(65536).decode("latin-1").strip()
        if not request_line:
            raise ValueError("empty request")
        headers = {}
        while True:
            line = self.rfile.readline(65536).decode("latin-1")
            if line in ("\r\n", "\n", ""):
                break
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()
        return request_line, headers

    def _handshake(self):
        _, headers = self._read_headers()
        key = headers.get("sec-websocket-key")
        upgrade = headers.get("upgrade", "").lower()
        if not key or upgrade != "websocket":
            body = b"PocketNav receiver: WebSocket upgrade required.\n"
            self.wfile.write(b"HTTP/1.1 400 Bad Request\r\nContent-Type: text/plain\r\n"
                             b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
            return False
        accept = base64.b64encode(
            hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")
        response = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Accept: %s\r\n\r\n" % accept
        )
        self.wfile.write(response.encode("ascii"))
        self.wfile.flush()
        return True

    # -- frames --

    def _read_exact(self, n):
        data = self.rfile.read(n)
        if data is None or len(data) < n:
            raise OSError("connection closed mid-frame")
        return data

    def _send_frame(self, opcode, payload):
        header = bytes([0x80 | opcode])
        n = len(payload)
        if n < 126:
            header += bytes([n])
        elif n < 65536:
            header += bytes([126]) + n.to_bytes(2, "big")
        else:
            header += bytes([127]) + n.to_bytes(8, "big")
        self.wfile.write(header + payload)
        self.wfile.flush()

    def _frame_loop(self):
        fragments = bytearray()  # reassembly buffer for fragmented messages
        frag_opcode = None
        while True:
            head = self._read_exact(2)
            b0, b1 = head[0], head[1]
            fin = bool(b0 & 0x80)
            opcode = b0 & 0x0F
            masked = bool(b1 & 0x80)
            length = b1 & 0x7F
            if length == 126:
                length = int.from_bytes(self._read_exact(2), "big")
            elif length == 127:
                length = int.from_bytes(self._read_exact(8), "big")
            if length > MAX_MESSAGE_BYTES:
                raise ValueError("frame length %d over limit" % length)
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length) if length else b""
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))

            if opcode == 0x9:  # ping -> pong with the same payload
                self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:  # pong: ignore
                continue
            if opcode == 0x8:  # close: echo and end
                try:
                    self._send_frame(0x8, payload)
                except OSError:
                    pass
                return
            if opcode == 0x0:  # continuation frame
                if frag_opcode is None:
                    raise ValueError("continuation with no open message")
                fragments += payload
                if len(fragments) > MAX_MESSAGE_BYTES:
                    raise ValueError("fragmented message over limit")
                if fin:
                    self._on_message(bytes(fragments), frag_opcode)
                    fragments, frag_opcode = bytearray(), None
                continue
            if opcode in (0x1, 0x2):  # text or binary
                if fin:
                    self._on_message(payload, opcode)
                else:
                    fragments, frag_opcode = bytearray(payload), opcode
                continue
            raise ValueError("unknown opcode %d" % opcode)

    def _on_message(self, payload, opcode):
        try:
            text = payload.decode("utf-8")
            if json_nests_deeper_than(text, MAX_JSON_DEPTH):
                raise ValueError("nesting over limit")
            record = json.loads(text)
        except (UnicodeDecodeError, ValueError, RecursionError):
            # ValueError covers JSONDecodeError, nesting over the limit and
            # an int past Python's digit limit; RecursionError is kept for
            # interpreters that still raise it.
            print("[receiver] WARNING: dropped a non-JSON message (%d bytes)" % len(payload), flush=True)
            return
        rtype = record.get("type") if isinstance(record, dict) else None
        if not isinstance(rtype, str) or rtype not in KNOWN_TYPES:
            print("[receiver] WARNING: dropped a message with no known type", flush=True)
            return
        run_id = record.get("run_id")
        if run_id is None:
            run_id = self.server.writer.fallback_run_id()
        elif not valid_run_id(run_id):
            print("[receiver] WARNING: dropped a message with an invalid run_id", flush=True)
            return
        if record["type"] == "uwb":
            problem = uwb_problem(record)
            if problem:
                print("[receiver] WARNING: dropped a uwb record: %s" % problem, flush=True)
                return
        # Write the phone's own bytes verbatim (normalized to one line),
        # so the receiver file matches the phone log byte for byte.
        self.server.writer.append(run_id, json.dumps(record, separators=(",", ":")))
        self.server.writer.count(run_id, record["type"])
        if record["type"] in VERBOSE_TYPES and not self.server.quiet:
            try:
                print("[%s] %s" % (run_id, summarize(record)), flush=True)
            except (TypeError, ValueError, AttributeError, IndexError, KeyError):
                print("[%s] %s (malformed fields, not summarized)" % (run_id, record["type"]),
                      flush=True)


class PocketNavServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, writer, quiet):
        self.writer = writer
        self.quiet = quiet
        super().__init__(addr, PocketNavHandler)


def status_loop(server, interval=5.0):
    """Print a counts summary every few seconds while serving."""
    while True:
        time.sleep(interval)
        counts = server.writer.snapshot_counts()
        for run_id, bucket in counts.items():
            parts = ["%s=%d" % (k, v) for k, v in sorted(bucket.items())]
            print("[receiver] %s: %s" % (run_id, " ".join(parts)), flush=True)


def run_server(host, port, outdir, quiet=False, no_qr=False, advertise_host=None):
    writer = RunWriter(outdir)
    server = PocketNavServer((host, port), writer, quiet)
    try:
        actual_port = server.server_address[1]
        ip = lan_ip() if advertise_host is None else advertise_host
        url = pairing_url(ip, actual_port)
        print("PocketNav receiver listening on %s:%d" % (host, actual_port), flush=True)
        print("In the iOS app, set Laptop IP to: %s   Port: %d" % (ip, actual_port), flush=True)
        print("Full URL: ws://%s:%d" % (ip, actual_port), flush=True)
        print("Writing runs to: %s" % os.path.abspath(outdir), flush=True)
        print("Press Ctrl-C to stop.", flush=True)
        print("Pairing URL: %s" % url, flush=True)
        if not no_qr and sys.stdout.isatty():
            try:
                print(render_terminal(qr_matrix(url.encode("ascii"))), flush=True)
            except ValueError as exc:
                print("QR unavailable: %s. Use the pairing URL above." % exc, flush=True)
        threading.Thread(target=status_loop, args=(server,), daemon=True).start()
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[receiver] stopping", flush=True)
    finally:
        writer.close_all()
        server.server_close()


# -- self-test: minimal WebSocket client, stdlib only --

def _client_frame(payload, opcode=0x1, mask=b"\x01\x02\x03\x04"):
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    header = bytes([0x80 | opcode])
    n = len(payload)
    if n < 126:
        header += bytes([0x80 | n])
    elif n < 65536:
        header += bytes([0x80 | 126]) + n.to_bytes(2, "big")
    else:
        header += bytes([0x80 | 127]) + n.to_bytes(8, "big")
    return header + mask + masked


def selftest():
    import tempfile
    outdir = tempfile.mkdtemp(prefix="pocketnav-selftest-")
    writer = RunWriter(outdir)
    server = PocketNavServer(("127.0.0.1", 0), writer, quiet=True)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    run_id = "pocketnav-selftest"
    base = {"t": 1793000000.0, "t_mono": 12345.0, "run_id": run_id}
    messages = [
        dict(base, seq=0, type="session_start", device="selftest",
             ios_version="26.0", app_version="1.0", scene_depth_enabled=True,
             mesh_enabled=True, marker_names=["checkpoint-1"],
             imu_hz=100.0, pose_stream_hz=10.0, note="selftest"),
        dict(base, seq=1, type="pose", pos=[0.1, 0.0, 0.2], quat=[0, 0, 0, 1],
             euler=[0, 0, 0], tracking_state="normal", tracking_reason=None,
             depth_health={"fraction_med_high": 0.82, "fraction_high": 0.5,
                           "valid": True, "width": 256, "height": 192},
             mesh_anchors=3, traj_len_m=0.22),
        dict(base, seq=2, type="imu", accel=[0, 0, 0], gravity=[0, -9.81, 0],
             gyro=[0, 0, 0], quat=[0, 0, 0, 1]),
        dict(base, seq=3, type="gps", lat=40.1, lon=-88.2, alt_m=220.0,
             h_acc_m=1.2, v_acc_m=2.0, speed_mps=None, course_deg=None, valid=True),
        dict(base, seq=4, type="checkpoint", checkpoint_id="checkpoint-1",
             pos=[1.0, 0.0, 0.0], quat=[0, 0, 0, 1], first_seen=True, count=1),
        dict(base, seq=5, type="health",
             gps={"state": "ok", "score": 1.0, "detail": "h_acc 1.2 m"},
             vio={"state": "ok", "score": 1.0, "detail": "tracking normal"},
             lidar={"state": "ok", "score": 0.82, "detail": "depth conf 82% med/high"},
             quarantined=[], simulated_dead=[], sigma_m=0.10, recommendation="go"),
        dict(base, seq=6, type="uwb", peer_id="anchor", distance_m=None,
             direction=None, horizontal_angle=None, quality="unavailable",
             edm_local_supported=True, edm_peer_supported=None,
             edm_requested=False, edm_active=None),
        dict(base, seq=7, type="event", name="session_end", message="selftest done"),
    ]
    # Malformed uwb records: each must be dropped, never written.
    uwb_ok = dict(messages[6], seq=100)
    rejected = [
        dict(uwb_ok, quality="high"),                    # no distance, claims quality
        dict(uwb_ok, distance_m=-1.0, quality="high"),   # negative distance
        dict(uwb_ok, direction=[0.0, 1.0]),              # direction not [x, y, z]
        dict(uwb_ok, quality="great"),                   # unknown quality
        dict(uwb_ok, edm_active=True),                   # activation claimed, not requested
        dict(uwb_ok, peer_id=""),                        # no peer
        {k: v for k, v in uwb_ok.items() if k != "t_mono"},  # envelope field missing
    ]

    failures = []
    try:
        sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        key = base64.b64encode(b"selftest-key-1234").decode()
        handshake = (
            "GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n" % key
        )
        sock.sendall(handshake.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = sock.recv(4096)
            if not chunk:
                break
            resp += chunk
        if b"101" not in resp:
            failures.append("handshake did not return 101: %r" % resp[:200])
        else:
            for msg in messages[:6] + rejected + messages[6:]:
                sock.sendall(_client_frame(json.dumps(msg).encode()))
            # Ping must be answered with a pong; then a clean close.
            sock.sendall(_client_frame(b"ping", opcode=0x9))
            sock.settimeout(2)
            try:
                pong = sock.recv(64)
                if not pong or (pong[0] & 0x0F) != 0xA:
                    failures.append("ping was not answered with a pong")
            except socket.timeout:
                failures.append("no pong received within 2 s")
            sock.sendall(_client_frame(b"", opcode=0x8))
        sock.close()
    except OSError as exc:
        failures.append("client socket error: %s" % exc)

    time.sleep(0.5)
    path = os.path.join(outdir, run_id + ".jsonl")
    if not os.path.exists(path):
        failures.append("no output file written to %s" % path)
    else:
        with open(path, encoding="utf-8") as fh:
            lines = [json.loads(line) for line in fh if line.strip()]
        got = [r["type"] for r in lines]
        want = [m["type"] for m in messages]
        if got != want:
            failures.append("record types mismatch: got %s want %s" % (got, want))
        if lines and lines[1].get("depth_health", {}).get("fraction_med_high") != 0.82:
            failures.append("pose record content corrupted in transit")
        if lines and lines[5].get("sigma_m") != 0.10:
            failures.append("health record content corrupted in transit")
        if len(lines) > 6 and (lines[6].get("distance_m", "missing") is not None
                               or lines[6].get("edm_active", "missing") is not None):
            failures.append("uwb record nulls not preserved in transit")

    server.shutdown()
    server.server_close()
    writer.close_all()
    if failures:
        print("SELFTEST FAIL")
        for f in failures:
            print("  - " + f)
        return 1
    print("SELFTEST PASS: %d records round-tripped through %s" % (len(messages), path))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="PocketNav laptop receiver (stdlib only).")
    parser.add_argument("--host", default="0.0.0.0", help="bind address (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8765, help="port (default 8765)")
    parser.add_argument("--outdir", default="./pocketnav-runs",
                        help="output directory for run JSONL files")
    parser.add_argument("--quiet", action="store_true", help="suppress per-record lines")
    parser.add_argument("--no-qr", action="store_true", help="hide the terminal pairing QR code")
    parser.add_argument("--advertise-host", metavar="HOST",
                        help="pairing host instead of detected LAN IP (for phone hotspots)")
    parser.add_argument("--selftest", action="store_true",
                        help="run the built-in round-trip test and exit")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        run_server(args.host, args.port, args.outdir, quiet=args.quiet,
                   no_qr=args.no_qr, advertise_host=args.advertise_host)
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
