#!/usr/bin/env python3
"""SYNTHETIC temporary static fixtures only; never read actual server keys."""
import http.client
import importlib.util
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

spec = importlib.util.spec_from_file_location("bitecount_static_server", Path(__file__).with_name("server.py"))
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class StaticBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="bitecount-static-")
        cls.base = Path(cls.tmp.name)
        cls.public = cls.base / "public"
        cls.public.mkdir()
        (cls.public / "index.html").write_text("public home")
        (cls.public / "key.pem").write_text("SYNTHETIC DUMMY KEY")
        (cls.public / "bundle.P12").write_text("SYNTHETIC DUMMY BUNDLE")
        (cls.public / "device.key").write_text("SYNTHETIC DUMMY KEY")
        (cls.public / "device.pfx").write_text("SYNTHETIC DUMMY BUNDLE")
        (cls.public / ".env").write_text("SYNTHETIC DUMMY ENV")
        (cls.public / ".private").mkdir()
        (cls.public / ".private" / "inside.txt").write_text("SYNTHETIC PRIVATE")
        (cls.public / "empty").mkdir()
        (cls.public / "private-index").mkdir()
        (cls.public / "private-index" / "index.html").symlink_to(cls.public / "key.pem")
        asset = cls.base / "canonical-showcase"
        asset.mkdir()
        (asset / "index.html").write_text("public linked showcase")
        (asset / "evidence.md").write_text("public evidence")
        (cls.public / "showcase").symlink_to(asset, target_is_directory=True)
        (cls.public / "alias.txt").symlink_to(cls.public / "key.pem")
        (cls.public / "hidden-alias").symlink_to(cls.public / ".private", target_is_directory=True)
        cls.here = patch.object(server, "HERE", str(cls.public))
        cls.here.start()
        class QuietHandler(server.Handler):
            def log_message(self, *args):
                pass
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.here.stop()
        cls.tmp.cleanup()

    def request(self, method, path):
        connection = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=3)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_private_paths_denied_for_get_and_head(self):
        paths = ["/key.pem", "/%6bey%2Epem?download=1", "/device.key", "/device.pfx",
                 "/bundle.P12", "/.env", "/%2eenv?x=1", "/.private/inside.txt",
                 "/%2eprivate%2finside.txt", "/alias.txt", "/hidden-alias/inside.txt",
                 "/showcase/%2e%2e/key.pem", "/empty/", "/private-index/", "/%00"]
        for method in ("GET", "HEAD"):
            for path in paths:
                with self.subTest(method=method, path=path):
                    status, body = self.request(method, path)
                    self.assertEqual(status, 403)
                    self.assertNotIn(b"SYNTHETIC DUMMY", body)
                    if method == "HEAD":
                        self.assertEqual(body, b"")

    def test_public_assets_and_canonical_symlink_are_preserved(self):
        for method in ("GET", "HEAD"):
            for path in ("/", "/index.html?view=1", "/showcase/", "/showcase/evidence.md?download=1"):
                with self.subTest(method=method, path=path):
                    status, body = self.request(method, path)
                    self.assertEqual(status, 200)
                    self.assertEqual(bool(body), method == "GET")

    def test_health_api_remains_available(self):
        with patch.object(server, "sidecar_alive", return_value=False):
            status, body = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)


if __name__ == "__main__":
    unittest.main()
