#!/usr/bin/env python3
"""BiteCount dev server: static files plus stub model endpoints.

Usage:
  python3 server.py                 # plain HTTP on port 8000 (mic will NOT work on iPhone)
  python3 server.py --https         # HTTPS with a self-signed cert (mic works on iPhone
                                    # after trusting the cert, see README)

Why HTTPS matters: browsers only give microphone access on secure
contexts. http://localhost works on the laptop itself, but an iPhone
opening http://<laptop-ip>:8000 is NOT a secure context and getUserMedia
fails. HTTPS with a self-signed cert fixes that; the phone shows a
warning once, and after trusting the cert the mic works.

Endpoints:
  GET  /api/health    -> { ok: true, endpoints: [...] }
  POST /api/wingbeat  -> LIVE: forwards to the wingbeat inference sidecar
                         (python/wingbeat/sidecar.py, 3-seed ensemble, 73.90%
                         held-out accuracy). Falls back to the stub, labeled
                         as such, when the sidecar is not running.
  POST /api/jar       -> stub: no model, explains the browser detector is the count
  POST /api/forecast  -> stub: no forecast, decisions use measured activity only

The wingbeat sidecar runs under the repo root .venv (it needs torch) and
listens on localhost:8003 by default (DESIGN; 8002 is the sonar bridge).
Start both from the repo root with bash server/app/run_with_models.sh,
or start the sidecar by hand first, from the repo root:
  .venv/bin/python python/wingbeat/sidecar.py --port 8003 --ensemble python/wingbeat/out
Set WINGBEAT_SIDECAR_PORT to move the local sidecar port, or
WINGBEAT_SIDECAR_URL to point the app server at a different sidecar.

To plug in another real model, replace the stub handler bodies in this
file. The request and response contracts are in MODEL-INTEGRATION.md.
Only the standard library is used, so there is nothing to install.
"""

import argparse
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
CERT_FILE = os.path.join(HERE, "cert.pem")
KEY_FILE = os.path.join(HERE, "key.pem")

# Wingbeat inference sidecar (python/wingbeat/sidecar.py). The sidecar owns
# the torch model; this server only forwards audio and returns its JSON.
SIDECAR_PORT = os.environ.get("WINGBEAT_SIDECAR_PORT", "8003")
WINGBEAT_SIDECAR_URL = os.environ.get(
    "WINGBEAT_SIDECAR_URL", "http://127.0.0.1:" + SIDECAR_PORT)
SIDECAR_HINT = (
    "Start it from the repo root with bash server/app/run_with_models.sh or "
    ".venv/bin/python python/wingbeat/sidecar.py --port %s "
    "--ensemble python/wingbeat/out." % SIDECAR_PORT)
SIDECAR_TIMEOUT_S = 12.0  # under the client's 15 s abort, leaves headroom


def sidecar_alive():
    """True when the wingbeat sidecar answers /health with a loaded model."""
    try:
        req = urllib.request.Request(WINGBEAT_SIDECAR_URL + "/health")
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            return bool(json.loads(resp.read()).get("modelLoaded"))
    except Exception:  # noqa: BLE001 - any failure means the sidecar is down
        return False


def local_lan_ip():
    """Best guess at this machine's LAN IP, for the cert SAN."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def make_self_signed_cert():
    """Generate a self-signed cert with openssl if one does not exist.

    The cert covers localhost, 127.0.0.1, and this machine's LAN IP,
    so an iPhone opening https://<LAN-IP>:8000 sees a matching cert
    and can trust it in Settings. Delete cert.pem/key.pem to regenerate
    (do this if the laptop joins a different Wi-Fi network).
    """
    if os.path.exists(CERT_FILE) and os.path.exists(KEY_FILE):
        return
    san = "DNS:bitecount.local,DNS:localhost,IP:127.0.0.1"
    lan_ip = local_lan_ip()
    if lan_ip:
        san += ",IP:" + lan_ip
    print("Generating self-signed cert (cert.pem, key.pem)...")
    print("Cert covers: " + san)
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048",
            "-keyout", KEY_FILE, "-out", CERT_FILE,
            "-days", "3", "-nodes",
            "-subj", "/CN=bitecount.local",
            "-addext", "subjectAltName=" + san,
        ],
        check=True,
    )


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def send_head(self):
        # Shared GET/HEAD boundary. Check symlink targets as well as decoded URLs.
        decoded = unquote(urlparse(self.path).path)
        if "\x00" in decoded:
            self.send_error(403, "Invalid file path")
            return None
        target = self.translate_path(self.path)
        if os.path.isdir(target):
            for index in ("index.html", "index.htm"):
                candidate = os.path.join(target, index)
                if os.path.isfile(candidate):
                    target = candidate
                    break
        paths = (decoded, os.path.realpath(target))
        if any(part.startswith(".") or os.path.splitext(part)[1].lower()
               in {".pem", ".key", ".p12", ".pfx"}
               for path in paths for part in path.replace("\\", "/").split("/") if part):
            self.send_error(403, "Private file access denied")
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(403, "Directory listing disabled")
        return None

    def log_message(self, fmt, *args):
        sys.stderr.write("[bitecount] %s\n" % (fmt % args))

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def do_GET(self):
        if urlparse(self.path).path == "/api/health":
            wingbeat_live = sidecar_alive()
            self._send_json({
                "ok": True,
                "endpoints": [
                    "wingbeat (model, live)" if wingbeat_live
                    else "wingbeat (stub, sidecar down)",
                    "jar (stub)",
                    "forecast (stub)",
                ],
                "wingbeatModel": (
                    "wingbeat-v1-ensemble, 73.90% held-out accuracy (n=3452 windows)"
                    if wingbeat_live else None
                ),
                "note": (
                    "Wingbeat model live via the sidecar."
                    if wingbeat_live else
                    "Wingbeat sidecar not running; /api/wingbeat returns the "
                    "labeled stub. " + SIDECAR_HINT
                ),
            })
            return
        super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._read_body()
        if path == "/api/wingbeat":
            started = time.monotonic()
            try:
                req = urllib.request.Request(
                    WINGBEAT_SIDECAR_URL + "/predict",
                    data=body, method="POST",
                    headers={"Content-Type":
                             self.headers.get("Content-Type") or "audio/wav"},
                )
                with urllib.request.urlopen(req, timeout=SIDECAR_TIMEOUT_S) as resp:
                    payload = json.loads(resp.read())
                if not isinstance(payload, dict) or "species" not in payload:
                    raise ValueError("sidecar returned unexpected JSON")
                elapsed_ms = int((time.monotonic() - started) * 1000)
                sys.stderr.write(
                    "[bitecount] wingbeat model bytes=%d species=%s conf=%s "
                    "hz=%s end_to_end_ms=%d\n" % (
                        len(body), payload.get("species"),
                        payload.get("confidence"),
                        payload.get("dominantFrequencyHz"), elapsed_ms))
                self._send_json(payload)
            except Exception as exc:  # noqa: BLE001 - sidecar down, fall back
                # FALLBACK STUB, labeled as such: the sidecar is not
                # reachable, so no species is ever invented. The client
                # falls back to its own stub and shows the browser tone.
                sys.stderr.write(
                    "[bitecount] wingbeat sidecar unreachable (%s); "
                    "returning labeled stub\n" % exc)
                self._send_json({
                    "source": "stub",
                    "species": None,
                    "speciesCommon": None,
                    "confidence": None,
                    "dominantFrequencyHz": None,
                    "modelVersion": "none connected",
                    "message": (
                        "Wingbeat sidecar not reachable (fallback stub). "
                        f"Received {len(body)} bytes of audio. "
                        + SIDECAR_HINT
                    ),
                })
            return
        if path == "/api/jar":
            self._send_json({
                "source": "stub",
                "impulses": None,
                "impulsesPerMinute": None,
                "ciLow": None,
                "ciHigh": None,
                "modelVersion": "none connected",
                "message": (
                    "Jar model not connected (server stub). Received "
                    f"{len(body)} bytes of audio. The app falls back to the "
                    "in-browser energy detector count."
                ),
            })
            return
        if path == "/api/forecast":
            self._send_json({
                "source": "stub",
                "yieldImpactPct": None,
                "ciLow": None,
                "ciHigh": None,
                "modelVersion": "none connected",
                "message": "Forecast model not connected (server stub).",
            })
            return
        self._send_json({"error": "unknown endpoint: " + path}, status=404)


def main():
    parser = argparse.ArgumentParser(description="BiteCount dev server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--https", action="store_true",
                        help="serve HTTPS with a self-signed cert (needed for iPhone mic)")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    scheme = "http"
    if args.https:
        make_self_signed_cert()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT_FILE, KEY_FILE)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    print(f"BiteCount running at {scheme}://{args.host}:{args.port}/")
    if args.https:
        print("On the iPhone: open the URL, tap through the cert warning,")
        print("then Settings > General > About > Certificate Trust Settings")
        print("to trust the cert, and reload. Mic permission will then work.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")


if __name__ == "__main__":
    main()
