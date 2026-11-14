#!/usr/bin/env python3
"""UWB discovery-token relay for the NearbyInteraction sessions.

NearbyInteraction needs each phone to hold the peer's NIDiscoveryToken
before a ranging session can start. Apple leaves the exchange channel
up to the app: MultipeerConnectivity, Core Bluetooth, or a custom
server. This relay is the custom-server path, chosen because both
phones already talk to the laptop over Wi-Fi and event Wi-Fi client
isolation breaks MultipeerConnectivity peer discovery silently.

Protocol (all JSON, stdlib http.server, default port 8766):
  POST /uwb/token  {"device_id": "brain", "token_b64": "..."}
    Stores the phone's archived NIDiscoveryToken (NSKeyedArchiver
    output, base64). Returns {"ok": true}.
  GET /uwb/token?peer=brain
    Returns {"device_id": "brain", "token_b64": "..."} or 404.
  GET /uwb/peers
    Returns {"peers": ["brain", "watcher"]}.

The phones poll for the peer token once per second until it appears,
then start the NISession. Tokens rotate about every 15 minutes
(Apple rotates the underlying identifiers), so the phones re-post
their token whenever NISession hands them a new one, and the relay
just overwrites the old entry.

Security note: a discovery token lets its holder range to the phone
that issued it. This relay runs on the local demo network only, holds
tokens in memory, and logs only device ids and timestamps, never
token contents. Never point it at a public server.

Usage:
  python3 token_relay.py [--port 8766] [--outdir ./uwb-runs]
  python3 token_relay.py --selftest

No em dashes in this file, by team rule.
"""

import argparse
import base64
import binascii
import json
import os
import socketserver
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

# Request limits. DESIGN: an archived NIDiscoveryToken is a few hundred
# bytes, so these leave wide headroom while bounding memory per request.
MAX_BODY_BYTES = 16384  # DESIGN
MAX_DEVICE_ID_LEN = 64  # DESIGN
MAX_TOKEN_B64_LEN = 8192  # DESIGN
REQUEST_TIMEOUT_S = 10  # DESIGN: a stalled client cannot hold a thread


def validate_token_post(payload):
    """Return (device_id, token_b64) or raise ValueError. No side effects."""
    if not isinstance(payload, dict):
        raise ValueError("body must be a JSON object")
    device_id = payload.get("device_id")
    token_b64 = payload.get("token_b64")
    if not isinstance(device_id, str) or not (
        0 < len(device_id) <= MAX_DEVICE_ID_LEN
    ):
        raise ValueError("device_id must be a string of 1 to 64 chars")
    if not isinstance(token_b64, str) or not (
        0 < len(token_b64) <= MAX_TOKEN_B64_LEN
    ):
        raise ValueError("token_b64 must be a string of 1 to 8192 chars")
    try:
        base64.b64decode(token_b64, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("token_b64 is not valid base64") from None
    return device_id, token_b64


def lan_ip():
    try:
        import socket

        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return "127.0.0.1"


class TokenStore:
    """Thread-safe in-memory token table plus a JSONL audit log."""

    def __init__(self, outdir):
        self._lock = threading.Lock()
        self._tokens = {}
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.log_path = os.path.join(outdir, f"token-relay-{stamp}.jsonl")

    def _log(self, event, device_id):
        rec = {
            "t": time.time(),
            "event": event,
            "device_id": device_id,
        }
        with open(self.log_path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")

    def put(self, device_id, token_b64):
        with self._lock:
            self._tokens[device_id] = {
                "token_b64": token_b64,
                "t": time.time(),
            }
        self._log("put", device_id)

    def get(self, device_id):
        with self._lock:
            entry = self._tokens.get(device_id)
            if entry is None:
                return None
            return entry["token_b64"]

    def peers(self):
        with self._lock:
            return sorted(self._tokens.keys())


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = REQUEST_TIMEOUT_S

        def log_message(self, fmt, *args):
            sys.stderr.write(
                "%s [%s] %s\n"
                % (
                    self.client_address[0],
                    datetime.now(timezone.utc).isoformat(),
                    fmt % args,
                )
            )

        def _send_json(self, code, payload, close=False):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if close:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(body)

        def _reject(self, code, error):
            # Close so an unread or partial body is never parsed as a
            # second request on this connection.
            self._send_json(code, {"error": error}, close=True)

        def do_POST(self):
            if urlparse(self.path).path != "/uwb/token":
                self._reject(404, "unknown path")
                return
            if self.headers.get("Transfer-Encoding") is not None:
                self._reject(501, "Transfer-Encoding not supported")
                return
            lengths = self.headers.get_all("Content-Length") or []
            if not lengths:
                self._reject(411, "Content-Length required")
                return
            raw = lengths[0].strip()
            if len(lengths) != 1 or not (raw.isascii() and raw.isdigit()):
                self._reject(400, "bad Content-Length")
                return
            # Bound the digit count before int(): Python refuses to
            # convert strings over 4300 digits. Leading zeros are valid.
            digits = raw.lstrip("0") or "0"
            if (len(digits) > len(str(MAX_BODY_BYTES))
                    or int(digits) > MAX_BODY_BYTES):
                self._reject(413, "body too large")
                return
            length = int(digits)
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except ValueError:  # includes UnicodeDecodeError
                self._reject(400, "bad JSON")
                return
            try:
                device_id, token_b64 = validate_token_post(payload)
            except ValueError as e:  # messages never echo token contents
                self._reject(400, str(e))
                return
            store.put(device_id, token_b64)
            self._send_json(200, {"ok": True, "device_id": device_id})

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/uwb/peers":
                self._send_json(200, {"peers": store.peers()})
                return
            if parsed.path == "/uwb/token":
                qs = parse_qs(parsed.query)
                peer = (qs.get("peer") or [None])[0]
                if not peer:
                    self._send_json(400, {"error": "peer query required"})
                    return
                token = store.get(peer)
                if token is None:
                    self._send_json(404, {"error": "no token for peer"})
                    return
                self._send_json(
                    200, {"device_id": peer, "token_b64": token}
                )
                return
            self._send_json(404, {"error": "unknown path"})

    return Handler


class ThreadingServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True


def run_server(port, outdir):
    store = TokenStore(outdir)
    server = ThreadingServer(("0.0.0.0", port), make_handler(store))
    print(f"UWB token relay on http://{lan_ip()}:{port}")
    print("Phones: POST /uwb/token, then GET /uwb/token?peer=<id>.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nRelay stopped.")
    return 0


def selftest() -> int:
    """Start the relay on a scratch port, exercise every endpoint
    with urllib, and report PASS or FAIL. No phone needed."""
    import socket
    import tempfile

    tmpdir = tempfile.TemporaryDirectory(prefix="uwb-relay-test-")
    store = TokenStore(tmpdir.name)
    server = ThreadingServer(("127.0.0.1", 0), make_handler(store))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    checks = []

    def post(path, payload):
        req = urllib.request.Request(
            base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def get(path):
        try:
            with urllib.request.urlopen(base + path, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))
        except OSError:
            return None, {}

    pipelined = b"GET /uwb/peers HTTP/1.1\r\nHost: t\r\n\r\n"

    def raw_post(body, headers=None):
        """Send one raw POST plus a pipelined GET. Return the status
        codes received before the server closed the connection, or
        None if it kept the connection open (timeout)."""
        if headers is None:
            headers = [f"Content-Length: {len(body)}"]
        head = "POST /uwb/token HTTP/1.1\r\nHost: t\r\n"
        head += "".join(h + "\r\n" for h in headers) + "\r\n"
        buf = b""
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.sendall(head.encode("latin-1") + body + pipelined)
                while True:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
        except OSError:
            return None
        return [int(line.split()[1]) for line in buf.split(b"\r\n")
                if line.startswith(b"HTTP/1.1 ")]

    def obj(device_id, token_b64):
        return json.dumps(
            {"device_id": device_id, "token_b64": token_b64}
        ).encode("utf-8")

    rejects = [
        ("json array", b"[]", None, 400),
        ("json null", b"null", None, 400),
        ("json string", b'"brain"', None, 400),
        ("malformed utf-8", b"\xff\xfe", None, 400),
        ("malformed json", b"{", None, 400),
        ("device_id not string", obj(7, "AAAA"), None, 400),
        ("token_b64 not string", obj("brain", ["AAAA"]), None, 400),
        ("empty device_id", obj("", "AAAA"), None, 400),
        ("malformed base64 chars", obj("brain", "not base64!"), None, 400),
        ("malformed base64 padding", obj("brain", "AAA"), None, 400),
        ("oversized device_id", obj("x" * 65, "AAAA"), None, 400),
        ("oversized token", obj("brain", "A" * 8196), None, 400),
        ("missing Content-Length", b"{}", [], 411),
        ("non-numeric Content-Length", b"{}", ["Content-Length: abc"], 400),
        ("negative Content-Length", b"{}", ["Content-Length: -1"], 400),
        ("oversized Content-Length", b"{}",
         ["Content-Length: 99999999"], 413),
        ("huge digit Content-Length", b"{}",
         ["Content-Length: " + "9" * 5000], 413),
        # Leading zeros are valid 1*DIGIT: parses as 2, reads "{}",
        # then fails body validation.
        ("huge leading-zero Content-Length", b"{}",
         ["Content-Length: " + "0" * 5000 + "2"], 400),
        ("chunked Transfer-Encoding", b"2\r\n{}\r\n0\r\n\r\n",
         ["Transfer-Encoding: chunked"], 501),
    ]

    try:
        status, body = post(
            "/uwb/token", {"device_id": "brain", "token_b64": "AAAABBBB"}
        )
        checks.append(("post brain token", status == 200 and body["ok"]))
        status, body = post(
            "/uwb/token", {"device_id": "watcher", "token_b64": "CCCCDDDD"}
        )
        checks.append(("post watcher token", status == 200))
        status, body = get("/uwb/token?peer=brain")
        checks.append(
            ("get brain token",
             status == 200 and body["token_b64"] == "AAAABBBB")
        )
        status, body = get("/uwb/peers")
        checks.append(
            ("list peers", status == 200 and body["peers"] == ["brain", "watcher"])
        )
        status, _ = get("/uwb/token?peer=ghost")
        checks.append(("missing peer 404", status == 404))
        status, _ = post("/uwb/token", {"device_id": "x"})
        checks.append(("bad post 400", status == 400))
        # Overwrite: a rotated token replaces the old one.
        post("/uwb/token", {"device_id": "brain", "token_b64": "EEEEFFFF"})
        status, body = get("/uwb/token?peer=brain")
        checks.append(
            ("token rotation overwrite",
             status == 200 and body["token_b64"] == "EEEEFFFF")
        )
        # Each rejected request gets exactly one error response and a
        # closed connection, so its unread body or the pipelined GET
        # is never parsed as a second request.
        for name, body, headers, want in rejects:
            got = raw_post(body, headers)
            checks.append((f"reject {name} {want} and close", got == [want]))
        status, body = get("/uwb/peers")
        peers_ok = status == 200 and body.get("peers") == ["brain", "watcher"]
        status, body = get("/uwb/token?peer=brain")
        checks.append(
            ("rejected requests leave tokens unchanged",
             peers_ok and status == 200
             and body.get("token_b64") == "EEEEFFFF")
        )
        with open(store.log_path) as fh:
            log_text = fh.read()
        checks.append(
            ("audit log holds no token contents",
             "AAAABBBB" not in log_text and "EEEEFFFF" not in log_text)
        )
    finally:
        server.shutdown()
        server.server_close()
        tmpdir.cleanup()

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if failed:
        print(f"SELFTEST FAIL: {len(failed)} of {len(checks)} checks failed")
        return 1
    print(f"SELFTEST PASS: {len(checks)} of {len(checks)} checks passed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="UWB token relay")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--outdir", default="./uwb-runs")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    return run_server(args.port, args.outdir)


if __name__ == "__main__":
    raise SystemExit(main())
