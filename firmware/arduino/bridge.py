#!/usr/bin/env python3
"""Mega sonar bridge for BiteCount Auto.

Reads JSON lines from the Elegoo Mega 2560 over USB Serial, logs every
reading to sonar.jsonl, and serves the latest reading plus a short
history over HTTP so the phones can read it over Wi-Fi.

Run on the MacBook with the Mega plugged in by USB:

    python3 bridge.py
    python3 bridge.py --port /dev/tty.usbmodem1101 --http-port 8002

Then open http://<macbook-ip>:8002/api/sonar from a phone on the same Wi-Fi.

Serial backends, in order:
  1. pyserial, if installed (pip install pyserial). Preferred.
  2. stdlib fallback on macOS/Linux: configure the port with stty,
     then read the device file directly. No extra install needed.
  3. --simulate: no hardware. Generates a labeled SIMULATED sine-wave
     range so the HTTP endpoint and the log can be tested without
     the Mega. Simulated readings carry "source": "SIMULATED" and
     must never be presented as measurements.

UNTESTED ON HARDWARE: the serial reader paths have not yet run
against the real Mega. The HTTP server, the log writer, and the
simulate mode are tested on this machine (see README.md).

No em dashes in this file, by team rule.
"""

import argparse
import glob
import json
import math
import os
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_BAUD = 115200          # DESIGN, matches mega_sonar.ino
DEFAULT_HTTP_PORT = 8002       # DESIGN, app is 8000, dispatch is 8001
HISTORY_MAX = 100              # DESIGN, readings kept in memory
HISTORY_DEFAULT = 20           # DESIGN, readings served per request
LOG_NAME = "sonar.jsonl"

# Candidate serial devices, in preference order. macOS Arduinos show
# up as /dev/tty.usbmodem*; Linux as /dev/ttyACM* or /dev/ttyUSB*.
PORT_PATTERNS = [
    "/dev/tty.usbmodem*",
    "/dev/cu.usbmodem*",
    "/dev/ttyACM*",
    "/dev/ttyUSB*",
]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def find_serial_port():
    """Return the first matching serial device, or None."""
    for pattern in PORT_PATTERNS:
        matches = sorted(glob.glob(pattern))
        if matches:
            return matches[0]
    return None


class SonarState:
    """Thread-safe store for the latest reading, history, and stats."""

    def __init__(self, source, port):
        self.lock = threading.Lock()
        self.source = source
        self.port = port
        self.started_at = now_iso()
        self.started_mono = time.monotonic()
        self.latest = None
        self.history = deque(maxlen=HISTORY_MAX)
        self.last_heartbeat = None
        self.total = 0
        self.valid = 0

    def add_reading(self, reading):
        with self.lock:
            self.total += 1
            if reading.get("valid"):
                self.valid += 1
            reading["source"] = self.source
            reading["received_at"] = now_iso()
            self.latest = reading
            self.history.append(reading)

    def add_heartbeat(self, heartbeat):
        with self.lock:
            heartbeat["source"] = self.source
            heartbeat["received_at"] = now_iso()
            self.last_heartbeat = heartbeat

    def snapshot(self, n=HISTORY_DEFAULT):
        with self.lock:
            uptime = time.monotonic() - self.started_mono
            return {
                "latest": self.latest,
                "history": list(self.history)[-n:],
                "last_heartbeat": self.last_heartbeat,
                "stats": {
                    "total_readings": self.total,
                    "valid_readings": self.valid,
                    "valid_fraction": (self.valid / self.total
                                       if self.total else None),
                    "uptime_s": round(uptime, 1),
                    "rate_hz": round(self.total / uptime, 2)
                    if uptime > 0 else None,
                    "source": self.source,
                    "port": self.port,
                    "started_at": self.started_at,
                },
            }


def append_log(log_path, obj, log_lock):
    line = json.dumps(obj)
    with log_lock:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def handle_line(line, state, log_path, log_lock, verbose):
    """Parse one serial line. Returns True if it was a known message."""
    line = line.strip()
    if not line:
        return False
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        print("[bridge] unparsable line: %r" % line[:120], flush=True)
        return False
    msg_type = obj.get("type")
    if msg_type == "sonar":
        state.add_reading(obj)
        append_log(log_path, obj, log_lock)
        if verbose:
            d = obj.get("distance_cm")
            print("[sonar] t=%s ms  distance=%s cm  valid=%s"
                  % (obj.get("t_ms"), d, obj.get("valid")), flush=True)
        return True
    if msg_type == "heartbeat":
        state.add_heartbeat(obj)
        append_log(log_path, obj, log_lock)
        return True
    print("[bridge] unknown message type: %r" % msg_type, flush=True)
    return False


def read_pyserial(port, baud, state, log_path, log_lock, verbose, stop):
    """Serial reader using pyserial. Raises ImportError if missing."""
    import serial  # noqa: F401  (checked at import time by caller)
    ser = serial.Serial(port, baud, timeout=1)
    print("[bridge] serial open via pyserial: %s @ %d baud"
          % (port, baud), flush=True)
    try:
        while not stop.is_set():
            raw = ser.readline()
            if raw:
                handle_line(raw.decode("utf-8", "replace"),
                            state, log_path, log_lock, verbose)
    finally:
        ser.close()


def read_stty_fallback(port, baud, state, log_path, log_lock, verbose,
                       stop):
    """Serial reader with no dependencies: stty configures the port,
    then the device file is read directly. macOS and Linux only."""
    if sys.platform == "darwin":
        stty_cmd = ["stty", "-f", port, str(baud), "raw", "-echo"]
    else:
        stty_cmd = ["stty", "-F", port, str(baud), "raw", "-echo"]
    result = subprocess.run(stty_cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("stty failed: %s" % result.stderr.strip())
    print("[bridge] serial open via stty fallback: %s @ %d baud"
          % (port, baud), flush=True)
    # Unbuffered binary read; lines are split manually so a partial
    # line at startup does not block the reader.
    with open(port, "rb", buffering=0) as f:
        buf = b""
        while not stop.is_set():
            chunk = os.read(f.fileno(), 256)
            if not chunk:
                time.sleep(0.05)
                continue
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                handle_line(line.decode("utf-8", "replace"),
                            state, log_path, log_lock, verbose)


def read_simulated(state, log_path, log_lock, verbose, stop):
    """SIMULATED readings for testing without hardware. A sine wave
    between 50 and 300 cm at 10 Hz, with one invalid reading in 50.
    Every record carries source SIMULATED. Never a measurement."""
    print("[bridge] SIMULATED mode: no hardware, sine-wave range",
          flush=True)
    t0 = time.monotonic()
    count = 0
    while not stop.is_set():
        count += 1
        elapsed = time.monotonic() - t0
        distance = 175.0 + 125.0 * math.sin(elapsed * 0.5)
        valid = (count % 50) != 0
        reading = {
            "type": "sonar",
            "t_ms": int(elapsed * 1000),
            "distance_cm": round(distance, 1) if valid else None,
            "valid": valid,
        }
        state.add_reading(reading)
        append_log(log_path, reading, log_lock)
        if verbose:
            print("[sonar SIMULATED] distance=%s cm  valid=%s"
                  % (reading["distance_cm"], valid), flush=True)
        if count % 10 == 0:
            state.add_heartbeat({
                "type": "heartbeat",
                "t_ms": int(elapsed * 1000),
                "uptime_s": int(elapsed),
                "readings": count,
                "valid_readings": state.valid,
            })
        time.sleep(0.1)


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # keep the console for sonar output, not HTTP noise

        def _send_json(self, obj, status=200):
            body = json.dumps(obj, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/" or self.path == "/index.html":
                self._send_status_page()
            elif self.path.startswith("/api/sonar"):
                n = HISTORY_DEFAULT
                if "n=" in self.path:
                    try:
                        n = max(1, min(HISTORY_MAX, int(
                            self.path.split("n=", 1)[1].split("&")[0])))
                    except ValueError:
                        pass
                self._send_json(state.snapshot(n))
            else:
                self._send_json({"error": "not found",
                                 "hint": "try /api/sonar"}, 404)

        def _send_status_page(self):
            snap = state.snapshot(5)
            latest = snap["latest"] or {}
            stats = snap["stats"]
            dist = latest.get("distance_cm")
            dist_text = ("%s cm" % dist) if dist is not None else "no reading"
            html = """<!doctype html>
<html><head><meta charset="utf-8">
<meta http-equiv="refresh" content="1">
<title>Mega sonar bridge</title></head>
<body style="font-family: sans-serif; max-width: 600px; margin: 2em auto;">
<h1>Mega sonar bridge</h1>
<p>Latest range: <strong>%s</strong> (valid: %s)</p>
<p>Source: %s on %s</p>
<p>Readings: %d total, %d valid, %.1f Hz, uptime %.0f s</p>
<p><a href="/api/sonar">JSON API: /api/sonar</a></p>
</body></html>
""" % (dist_text, latest.get("valid"), stats["source"],
       stats["port"], stats["total_readings"], stats["valid_readings"],
       stats["rate_hz"] or 0.0, stats["uptime_s"])
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def print_summary_loop(state, stop):
    """One console summary line per second: latest range, valid rate."""
    while not stop.is_set():
        time.sleep(1.0)
        snap = state.snapshot(1)
        latest = snap["latest"] or {}
        stats = snap["stats"]
        dist = latest.get("distance_cm")
        dist_text = ("%6.1f cm" % dist) if dist is not None else "  no echo"
        frac = stats["valid_fraction"]
        frac_text = ("%.0f%% valid" % (frac * 100)) if frac is not None \
            else "no data yet"
        print("[bridge] %s  %s  %d readings  %s"
              % (dist_text, frac_text, stats["total_readings"],
                 now_iso()[11:19]), flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Mega sonar bridge: Mega USB Serial to HTTP.")
    parser.add_argument("--port", default=None,
                        help="serial device (default: auto-detect)")
    parser.add_argument("--baud", type=int, default=DEFAULT_BAUD,
                        help="serial baud rate (default 115200)")
    parser.add_argument("--http-port", type=int,
                        default=DEFAULT_HTTP_PORT,
                        help="HTTP port (default 8002)")
    parser.add_argument("--host", default="0.0.0.0",
                        help="HTTP bind address (default all interfaces, "
                             "so phones on the Wi-Fi can reach it)")
    parser.add_argument("--log", default=LOG_NAME,
                        help="JSONL log file (default sonar.jsonl)")
    parser.add_argument("--simulate", action="store_true",
                        help="SIMULATED readings, no hardware needed")
    parser.add_argument("--verbose", action="store_true",
                        help="print every reading, not just the 1 Hz "
                             "summary")
    args = parser.parse_args()

    log_lock = threading.Lock()
    stop = threading.Event()

    if args.simulate:
        state = SonarState("SIMULATED", "none")
        reader = lambda: read_simulated(state, args.log, log_lock,
                                        args.verbose, stop)
    else:
        port = args.port or find_serial_port()
        if not port:
            print("[bridge] no serial device found.", flush=True)
            print("Plug in the Mega by USB, then re-run. To pick a "
                  "port by hand, use --port /dev/tty.usbmodemXXXX.",
                  flush=True)
            print("To test without hardware: python3 bridge.py "
                  "--simulate", flush=True)
            return 2
        state = SonarState("mega", port)
        try:
            import serial  # noqa: F401
            reader = lambda: read_pyserial(port, args.baud, state,
                                           args.log, log_lock,
                                           args.verbose, stop)
        except ImportError:
            print("[bridge] pyserial not installed; using the stty "
                  "fallback. For the preferred path: "
                  "pip install pyserial", flush=True)
            reader = lambda: read_stty_fallback(port, args.baud, state,
                                                args.log, log_lock,
                                                args.verbose, stop)

    server = ThreadingHTTPServer((args.host, args.http_port),
                                 make_handler(state))
    print("[bridge] HTTP on http://%s:%d/api/sonar"
          % (args.host, args.http_port), flush=True)
    print("[bridge] logging to %s" % args.log, flush=True)

    reader_thread = threading.Thread(target=reader, daemon=True)
    reader_thread.start()
    summary_thread = threading.Thread(
        target=print_summary_loop, args=(state, stop), daemon=True)
    summary_thread.start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[bridge] stopping.", flush=True)
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
