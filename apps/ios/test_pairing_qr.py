"""SYNTHETIC pairing fixtures and COMPUTED software checks, no phone proof.

DESIGN constants below are the fixed pairing contract and QR specification.
"""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pairing_qr
import receiver


class PairingQRTest(unittest.TestCase):
    def test_pairing_url_valid(self):
        for host, port, expected in (
            ("192.168.1.2", 8765, "openrover://pair?host=192.168.1.2&port=8765"),
            ("Laptop-7.local", "65535", "openrover://pair?host=Laptop-7.local&port=65535"),
            ("localhost", 1, "openrover://pair?host=localhost&port=1"),
        ):
            with self.subTest(host=host, port=port):
                self.assertEqual(pairing_qr.pairing_url(host, port), expected)
        host = ".".join(["a" * 63] * 3 + ["b" * 61])
        self.assertEqual(pairing_qr.pairing_url(host, 80),
                         "openrover://pair?host=" + host + "&port=80")

    def test_pairing_url_rejects_bad_hosts(self):
        for host in ("", "a b", "a/b", "a@b", "::1", "[::1]", "a?x=y",
                     "a&x=y", "a#b", "a\nb", "caf\u00e9.local", "a" * 254,
                     "256.1.2.3", None, 123):
            with self.subTest(host=host), self.assertRaises(ValueError):
                pairing_qr.pairing_url(host, 8765)

    def test_pairing_url_rejects_bad_ports(self):
        for port in (0, 65536, -1, "", "abc", "1.5", " 80", "+80", "80\n",
                     "80&x=y", "\u0661", 80.5, True, None):
            with self.subTest(port=port), self.assertRaises(ValueError):
                pairing_qr.pairing_url("laptop.local", port)

    def test_versions_and_finder_patterns(self):
        # DESIGN byte-mode M capacities, including segment overhead.
        for version, capacity in enumerate((14, 26, 42, 62, 84, 106), 1):
            with self.subTest(version=version):
                matrix = pairing_qr.qr_matrix(b"x" * capacity)
                size = 17 + 4 * version
                self.assertEqual(len(matrix), size)
                self.assertTrue(all(len(row) == size for row in matrix))
                self.assertTrue(all(type(cell) is bool for row in matrix for cell in row))
                finder = ["1111111", "1000001", "1011101", "1011101",
                          "1011101", "1000001", "1111111"]
                for left, top in ((0, 0), (size - 7, 0), (0, size - 7)):
                    self.assertEqual(["".join("1" if v else "0" for v in row[left:left + 7])
                                      for row in matrix[top:top + 7]], finder)
                if capacity < 106:
                    self.assertEqual(len(pairing_qr.qr_matrix(b"x" * (capacity + 1))), size + 4)
        self.assertEqual(len(pairing_qr.qr_matrix(b"")), 21)

    def test_oversized_data_rejected(self):
        with self.assertRaises(ValueError):
            pairing_qr.qr_matrix(b"x" * 107)

    def test_terminal_quiet_zone_and_colours(self):
        matrix = pairing_qr.qr_matrix(b"test")
        rendered = pairing_qr.render_terminal(matrix)
        self.assertIn("\x1b[30;47m", rendered)
        self.assertTrue(rendered.endswith("\x1b[0m"))
        plain = re.sub(r"\x1b\[[0-9;]*m", "", rendered)
        rows = plain.splitlines()
        width = len(matrix) + 8
        self.assertEqual(len(rows), (width + 1) // 2)
        self.assertTrue(all(len(row) == width for row in rows))
        self.assertTrue(all(row == " " * width for row in rows[:2] + rows[-2:]))
        self.assertTrue(all(row.startswith(" " * 4) and row.endswith(" " * 4) for row in rows))
        cells = {" ": (False, False), "\u2580": (True, False),
                 "\u2584": (False, True), "\u2588": (True, True)}
        expanded = []
        for row in rows:
            expanded.extend([[cells[c][half] for c in row] for half in (0, 1)])
        self.assertEqual([row[4:-4] for row in expanded[4:4 + len(matrix)]], matrix)

    def test_contract_fixtures_shared_with_the_phone(self):
        path = Path(__file__).parent / "pairing-checks" / "contract-fixtures.json"
        fixtures = json.loads(path.read_text(encoding="utf-8"))
        for entry in fixtures["accept"]:
            with self.subTest(url=entry["url"]):
                self.assertEqual(pairing_qr.pairing_url(entry["host"], entry["port"]), entry["url"])
        for host in fixtures["reject_hosts"]:
            with self.subTest(host=host), self.assertRaises(ValueError):
                pairing_qr.pairing_url(host, 8765)
        for port in fixtures["reject_ports"]:
            with self.subTest(port=port), self.assertRaises(ValueError):
                pairing_qr.pairing_url("10.0.0.5", port)

    def test_golden_matrix_for_fixed_url(self):
        # Pins the encoder on machines with no decoder (Linux CI). COMPUTED on a Mac
        # where test_vision_decodes_png passed for the same encoder.
        url = pairing_qr.pairing_url("192.168.1.20", 8765)
        matrix = pairing_qr.qr_matrix(url.encode("ascii"))
        rows = "\n".join("".join("1" if cell else "0" for cell in row) for row in matrix)
        self.assertEqual(len(matrix), 33)
        self.assertEqual(hashlib.sha256(rows.encode()).hexdigest(),
                         "6a969a6f90133236cfc7a2ce0ed4c9c2eb43e3b04dac629cefe1cf2428940ab6")

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("xcrun"),
                         "macOS Vision decode requires macOS and xcrun")
    def test_vision_decodes_png(self):
        # SYNTHETIC near-capacity hostname and boundary port, plus every QR size.
        urls = [pairing_qr.pairing_url("192.168.1.2", 8765),
                pairing_qr.pairing_url("a" * 60 + "." + "b" * 13, 8765),
                pairing_qr.pairing_url("laptop.local", 65535)]
        payloads = urls + ["x" * n for n in (14, 26, 42, 62, 84, 106)]
        decoder = Path(__file__).parent / "pairing-checks" / "decode_qr.swift"
        with tempfile.TemporaryDirectory(prefix="pairing-vision-") as tmp:
            paths = []
            for i, payload in enumerate(payloads):
                path = Path(tmp) / (str(i) + ".png")
                pairing_qr.write_png(pairing_qr.qr_matrix(payload.encode("ascii")), path)
                paths.append(str(path))
            result = subprocess.run(
                ["xcrun", "swift", "-module-cache-path", tmp + "/swift-cache",
                 str(decoder), *paths], capture_output=True, text=True, timeout=120,
                env={**os.environ, "CLANG_MODULE_CACHE_PATH": tmp + "/clang-cache"})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), payloads, result.stderr)


class ReceiverPairingTest(unittest.TestCase):
    def startup(self, tty, *options):
        output = io.StringIO()
        output.isatty = lambda: tty
        with tempfile.TemporaryDirectory(prefix="pairing-receiver-") as tmp, \
                contextlib.redirect_stdout(output), \
                patch.object(receiver, "lan_ip", return_value="192.168.1.2"), \
                patch.object(receiver, "status_loop"), \
                patch.object(receiver, "PocketNavServer") as server:
            # Isolate startup display from the socket boundary checked separately.
            server.return_value.server_address = ("127.0.0.1", 8765)
            server.return_value.serve_forever.side_effect = KeyboardInterrupt
            receiver.main(["--host", "127.0.0.1", "--port", "0", "--outdir", tmp, *options])
        return output.getvalue()

    def test_redirected_startup_prints_url_without_qr(self):
        output = self.startup(False)
        self.assertRegex(output, r"openrover://pair\?host=192\.168\.1\.2&port=[1-9][0-9]*")
        self.assertNotIn("\x1b[", output)

    def test_tty_startup_prints_qr_and_override(self):
        output = self.startup(True, "--advertise-host", "hotspot.local")
        self.assertRegex(output, r"openrover://pair\?host=hotspot\.local&port=[1-9][0-9]*")
        self.assertIn("\x1b[30;47m", output)

    def test_no_qr_still_prints_url(self):
        output = self.startup(True, "--no-qr")
        self.assertIn("openrover://pair?host=192.168.1.2&port=", output)
        self.assertNotIn("\x1b[", output)

    def test_long_valid_host_keeps_text_and_server(self):
        host = ".".join(["a" * 63] * 3 + ["b" * 61])
        output = self.startup(True, "--advertise-host", host)
        self.assertIn("openrover://pair?host=" + host, output)
        self.assertIn("QR unavailable", output)
        self.assertNotIn("\x1b[", output)


if __name__ == "__main__":
    unittest.main()
