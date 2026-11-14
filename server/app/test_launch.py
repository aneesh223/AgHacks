#!/usr/bin/env python3
"""Regression checks for the app launcher, port defaults, and the
wingbeat end to end BLOCKED path. Stdlib unittest only.

The launcher checks copy run_with_models.sh into a throwaway tree that
mirrors the repo layout (server/app, python/wingbeat, .venv/bin/python)
with tiny fake sidecar and app server scripts, so no model loads and no
real service is touched. Each fake writes its pid to a state dir so the
test can prove which processes the launcher owned and stopped.

Run: ../../.venv/bin/python test_launch.py
"""

import http.server
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
LAUNCHER = HERE / "run_with_models.sh"

FAKE_SIDECAR = r'''
import os, sys, json, time
from http.server import BaseHTTPRequestHandler, HTTPServer
state = os.environ["FAKE_STATE_DIR"]
with open(os.path.join(state, "sidecar.json"), "w") as f:
    json.dump({"pid": os.getpid(), "argv": sys.argv, "cwd": os.getcwd()}, f)
if os.environ.get("FAKE_SIDECAR_MODE") == "fail":
    sys.exit(3)
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"ok": True, "modelLoaded": True}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
'''

FAKE_APP = r'''
import os, sys, json, time
state = os.environ["FAKE_STATE_DIR"]
with open(os.path.join(state, "app.json"), "w") as f:
    json.dump({"pid": os.getpid(), "argv": sys.argv, "cwd": os.getcwd(),
               "url": os.environ.get("WINGBEAT_SIDECAR_URL")}, f)
mode = os.environ.get("FAKE_APP_MODE", "exit0")
if mode == "exit0":
    sys.exit(0)
if mode == "exit1":
    sys.exit(1)
time.sleep(60)
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers kill 0; check ps for a real process.
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                         capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


def wait_for(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.1)
    return pred()


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bitecount-launch-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        app = self.tmp / "server" / "app"
        wb = self.tmp / "python" / "wingbeat"
        venv_bin = self.tmp / ".venv" / "bin"
        for d in (app, wb / "out", venv_bin):
            d.mkdir(parents=True)
        shutil.copy(LAUNCHER, app / "run_with_models.sh")
        (app / "server.py").write_text(FAKE_APP)
        (wb / "sidecar.py").write_text(FAKE_SIDECAR)
        py = venv_bin / "python"
        py.write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable)
        py.chmod(0o755)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.port = free_port()
        self.env = dict(os.environ)
        self.env.pop("WINGBEAT_SIDECAR_URL", None)
        self.env.update({"FAKE_STATE_DIR": str(self.state),
                         "WINGBEAT_SIDECAR_PORT": str(self.port)})
        self.script = app / "run_with_models.sh"
        self.pids = []
        self.addCleanup(self._kill_leftovers)

    def _kill_leftovers(self):
        for name in ("sidecar.json", "app.json"):
            p = self.state / name
            if p.exists():
                pid = json.loads(p.read_text())["pid"]
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def info(self, name):
        p = self.state / name
        return json.loads(p.read_text()) if p.exists() else None

    def run_launcher(self, extra_env=None, timeout=30):
        env = dict(self.env, **(extra_env or {}))
        return subprocess.run(["bash", str(self.script), "--port", "1"],
                              cwd="/", env=env, capture_output=True,
                              text=True, timeout=timeout)

    def test_paths_resolve_from_script_not_cwd(self):
        res = self.run_launcher()
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        side = self.info("sidecar.json")
        app = self.info("app.json")
        self.assertIsNotNone(side, res.stdout + res.stderr)
        wb = (self.tmp / "python" / "wingbeat").resolve()
        self.assertEqual(Path(side["argv"][0]).resolve(), wb / "sidecar.py")
        ens = side["argv"][side["argv"].index("--ensemble") + 1]
        self.assertEqual(Path(ens).resolve(), wb / "out")
        self.assertEqual(Path(app["argv"][0]).name, "server.py")
        self.assertEqual(app["argv"][1:], ["--port", "1"])
        self.assertEqual(app["url"], "http://127.0.0.1:%d" % self.port)

    def test_normal_app_exit_stops_sidecar(self):
        res = self.run_launcher()
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        pid = self.info("sidecar.json")["pid"]
        self.assertTrue(wait_for(lambda: not alive(pid)),
                        "sidecar left running after normal exit")

    def test_app_failure_stops_sidecar_and_propagates(self):
        res = self.run_launcher({"FAKE_APP_MODE": "exit1"})
        self.assertNotEqual(res.returncode, 0)
        pid = self.info("sidecar.json")["pid"]
        self.assertTrue(wait_for(lambda: not alive(pid)))

    def test_sidecar_startup_failure_fails_fast(self):
        started = time.monotonic()
        res = self.run_launcher({"FAKE_SIDECAR_MODE": "fail"})
        self.assertNotEqual(res.returncode, 0)
        self.assertLess(time.monotonic() - started, 15,
                        "launcher waited for a dead sidecar")
        self.assertIsNone(self.info("app.json"),
                          "app server started after sidecar failure")

    def test_interrupt_stops_owned_children(self):
        env = dict(self.env, FAKE_APP_MODE="sleep")
        proc = subprocess.Popen(["bash", str(self.script)], cwd="/", env=env,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        try:
            self.assertTrue(wait_for(lambda: self.info("app.json"), 20),
                            "app never started")
            side = self.info("sidecar.json")["pid"]
            app = self.info("app.json")["pid"]
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=15)
            self.assertNotEqual(proc.returncode, 0)
            self.assertTrue(wait_for(lambda: not alive(side)), "sidecar orphaned")
            self.assertTrue(wait_for(lambda: not alive(app)), "app orphaned")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()

    def test_refuses_port_held_by_unrelated_service(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *a):
                pass

        srv = http.server.HTTPServer(("127.0.0.1", self.port), H)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        res = self.run_launcher()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("already in use", res.stdout + res.stderr)
        self.assertIsNone(self.info("sidecar.json"))
        self.assertIsNone(self.info("app.json"))
        with socket.create_connection(("127.0.0.1", self.port), timeout=2):
            pass  # the unrelated service is still up

    def test_conflicting_url_override_is_refused(self):
        res = self.run_launcher(
            {"WINGBEAT_SIDECAR_URL": "http://127.0.0.1:%d" % (self.port + 1)})
        self.assertNotEqual(res.returncode, 0)
        self.assertIsNone(self.info("sidecar.json"))


class PortDefaultTests(unittest.TestCase):
    def load_server(self, env):
        code = ("import json, server; print(json.dumps("
                "[server.WINGBEAT_SIDECAR_URL, server.SIDECAR_HINT]))")
        out = subprocess.run([sys.executable, "-c", code], cwd=HERE,
                             env=env, capture_output=True, text=True,
                             check=True).stdout
        return json.loads(out)

    def clean_env(self):
        env = dict(os.environ)
        env.pop("WINGBEAT_SIDECAR_URL", None)
        env.pop("WINGBEAT_SIDECAR_PORT", None)
        return env

    def test_default_sidecar_url_is_8003(self):
        url, hint = self.load_server(self.clean_env())
        self.assertEqual(url, "http://127.0.0.1:8003")
        self.assertIn("--port 8003", hint)
        self.assertIn("python/wingbeat/sidecar.py", hint)
        self.assertNotIn("../wingbeat", hint)

    def test_port_override_flows_into_url_and_hint(self):
        env = dict(self.clean_env(), WINGBEAT_SIDECAR_PORT="9123")
        url, hint = self.load_server(env)
        self.assertEqual(url, "http://127.0.0.1:9123")
        self.assertIn("--port 9123", hint)

    def test_launcher_default_port(self):
        text = LAUNCHER.read_text()
        self.assertIn("WINGBEAT_SIDECAR_PORT:-8003", text)
        self.assertNotIn("wingbeat/venv", text)


class Map3dServedTests(unittest.TestCase):
    def test_map3d_is_repo_relative_symlink(self):
        link = HERE / "map3d"
        self.assertTrue(link.is_symlink(), "server/app/map3d is a copy")
        self.assertEqual(os.readlink(link), "../../web/map3d")
        self.assertEqual(link.resolve(), (REPO / "web" / "map3d").resolve())

    def test_app_serves_map_and_relative_assets(self):
        import re
        import urllib.request
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, str(HERE / "server.py"), "--host", "127.0.0.1",
             "--port", str(port)], cwd="/", stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.terminate)
        base = "http://127.0.0.1:%d/" % port

        def get(path):
            with urllib.request.urlopen(base + path, timeout=5) as r:
                return r.status, r.read()

        self.assertTrue(wait_for(lambda: _up(base)), "app server never came up")
        status, html = get("map3d/map.html")
        self.assertEqual(status, 200)
        refs = re.findall(r'(?:src|href)="([^"#:]+)"', html.decode())
        refs = [r for r in refs if not r.startswith("/")]
        self.assertTrue(refs, "map.html has no relative assets")
        for ref in refs:
            self.assertEqual(get("map3d/" + ref)[0], 200, ref)
        status, data = get("map3d/hotspots.json")
        self.assertEqual(status, 200)
        self.assertIn("hotspots", json.loads(data))


def _up(base):
    import urllib.request
    try:
        with urllib.request.urlopen(base, timeout=1):
            return True
    except Exception:  # noqa: BLE001
        return False


class WingbeatE2EBlockedTests(unittest.TestCase):
    def test_default_clip_dir_is_repo_python_wingbeat(self):
        out = subprocess.run(
            [sys.executable, "-c",
             "import test_wingbeat_e2e as t; print(t.CLIPS_DIR)"],
            cwd=HERE, capture_output=True, text=True, check=True).stdout
        self.assertEqual(Path(out.strip()),
                         REPO / "python" / "wingbeat" / "demo_clips_10s")

    def test_missing_clips_is_blocked_nonzero(self):
        with tempfile.TemporaryDirectory() as empty:
            res = subprocess.run(
                [sys.executable, str(HERE / "test_wingbeat_e2e.py"),
                 "--base", "http://127.0.0.1:%d" % free_port(),
                 "--clips-dir", empty],
                capture_output=True, text=True, timeout=30)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("BLOCKED", res.stdout)
        self.assertNotIn("SUMMARY", res.stdout)
        self.assertNotIn("PASS", res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
