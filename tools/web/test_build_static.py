"""Offline packaging checks. All generated files and source mutations are temporary."""

from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urljoin, urlsplit
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/web/build_static.py"
ALLOWED = {".html", ".css", ".js", ".mjs", ".json", ".png", ".jpg",
           ".jpeg", ".svg", ".webp", ".md", ".txt", ".ico"}


class References(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.urls = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if value and name in {"href", "src", "poster", "action"}:
                self.urls.append(value)
            if value and name == "srcset":
                self.urls.extend(item.strip().split()[0] for item in value.split(","))

    handle_startendtag = handle_starttag


class StaticBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.out = self.base / "site"

    def sources(self):
        root = self.base / "repo"
        for name in ("showcase", "sim", "map3d"):
            shutil.copytree(ROOT / "web" / name, root / "web" / name, symlinks=True)
        return root

    def test_repository_build(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--out", str(self.out)],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({p.name for p in self.out.iterdir()},
                         {"index.html", "app", "showcase", "sim", "map3d"})
        for path in ("showcase/index.html", "sim/index.html", "app/index.html",
                     "map3d/vendor/three.min.js", "map3d/vendor/OrbitControls.js",
                     "sim/assets/replays.json", "sim/assets/site.json", "sim/assets/aerial.jpg"):
            self.assertTrue((self.out / path).is_file(), path)
        total = 0
        for path in self.out.rglob("*"):
            self.assertFalse(path.is_symlink(), path)
            relative = path.relative_to(self.out)
            for part in relative.parts:
                self.assertFalse(part.startswith("."), path)
                self.assertFalse(re.search(r"(^|[._-])(tests?|specs?|cache|__pycache__|secrets?|private|keys?|certificates?|cert|env)([._-]|$)", part, re.I), path)
            if path.is_file():
                self.assertIn(path.suffix.lower(), ALLOWED)
                self.assertLessEqual(path.stat().st_size, 10 * 1024 * 1024)  # DESIGN bytes
                total += path.stat().st_size
        self.assertLessEqual(total, 50 * 1024 * 1024)  # DESIGN bytes
        for page in self.out.rglob("*.html"):
            for reference in References(page.read_text()).urls:
                url = urlsplit(reference)
                if url.scheme or url.netloc or reference.startswith("#"):
                    continue
                resolved = urlsplit(urljoin("/" + str(page.relative_to(self.out)), reference))
                self.assertNotEqual(unquote(resolved.path), "/", (page, reference))
                target = (self.out / unquote(resolved.path).lstrip("/")).resolve()
                self.assertTrue(target.is_relative_to(self.out), (page, reference))
                if target.is_dir():
                    target /= "index.html"
                self.assertTrue(target.is_file(), (page, reference))
        self.assertIn('url=/showcase/', (self.out / "index.html").read_text())
        self.assertIn('href="/app/"', (self.out / "showcase/index.html").read_text())
        notice = (self.out / "app/index.html").read_text()
        self.assertIn("laptop server during the live demo", notice)
        self.assertIn("not hosted here", notice)
        self.assertIn('href="/showcase/"', notice)
        self.assertIn('href="/showcase/styles.css"', notice)
        self.assertIn('href="/sim/"', notice)
        again = subprocess.run([sys.executable, str(SCRIPT), "--out", str(self.out)],
                               cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(again.returncode, 0, again.stderr)

    def test_private_files_abort_even_in_excluded_directories(self):
        from build_static import build
        root = self.sources()
        for name in ("secret.pem", "client.key", "site.crt", "bundle.p12", ".env",
                     "key.json", "credentials.txt", "cert.pem.bak", "tests/private.txt"):
            with self.subTest(name=name):
                planted = root / "web/showcase" / name
                planted.parent.mkdir(parents=True, exist_ok=True)
                planted.write_text("SYNTHETIC private fixture")
                with self.assertRaisesRegex(ValueError, "[Pp]rivate"):
                    build(root, self.out)
                self.assertFalse(self.out.exists())
                planted.unlink()

    def test_private_key_contents_abort(self):
        from build_static import build
        root = self.sources()
        (root / "web/sim/note.txt").write_text("-----BEGIN PRIVATE KEY-----\nSYNTHETIC")
        with self.assertRaisesRegex(ValueError, "[Pp]rivate"):
            build(root, self.out)

    def test_symlink_escape_aborts(self):
        from build_static import build
        root = self.sources()
        outside = self.base / "outside.txt"
        outside.write_text("SYNTHETIC outside source")
        (root / "web/sim/escape.txt").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "[Ss]ymlink"):
            build(root, self.out)
        self.assertFalse(self.out.exists())

    def test_unreadable_source_aborts_instead_of_skipping_scan(self):
        from build_static import build
        root = self.sources()
        # SYNTHETIC OS permission failure, independent of runner privileges.
        with patch("build_static.os.scandir", side_effect=PermissionError("SYNTHETIC unreadable source")):
            with self.assertRaises(PermissionError):
                build(root, self.out)
        self.assertFalse(self.out.exists())

    def test_excluded_files_and_stale_output_are_not_published(self):
        from build_static import build
        root = self.sources()
        for name in ("test_extra.js", "extra.test.mjs", "extra.spec.js", "tests/fixture.json",
                     "__pycache__/fixture.json", ".hidden.json", "notes.py", "asset.bin"):
            path = root / "web/showcase" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("SYNTHETIC excluded fixture")
        build(root, self.out)
        (self.out / "showcase/stale.txt").write_text("SYNTHETIC old output")
        build(root, self.out)
        for name in ("test_extra.js", "extra.test.mjs", "extra.spec.js", "tests/fixture.json",
                     "__pycache__/fixture.json", ".hidden.json", "notes.py", "asset.bin", "stale.txt"):
            self.assertFalse((self.out / "showcase" / name).exists(), name)

    def test_root_links_are_rewritten_in_all_html_without_source_edits(self):
        from build_static import build
        root = self.sources()
        page = root / "web/sim/extra.html"
        text = ('<a href="/">phone</a><a HREF=\'/\'>phone</a><a href=/>phone</a>'
                '<a href="/?mode=demo#run">phone</a><a href="/sim/">sim</a>'
                '<a data-href="/" title=\'href="/"\' href="&#47;">phone</a>'
                '<a href="../">phone</a><a href="/sim/../">phone</a>')
        page.write_text(text)
        build(root, self.out)
        self.assertEqual(page.read_text(), text)
        built = (self.out / "sim/extra.html").read_text()
        self.assertEqual(References(built).urls,
                         ["/app/", "/app/", "/app/", "/app/?mode=demo#run", "/sim/", "/app/", "/app/", "/app/"])
        self.assertIn('data-href="/" title=\'href="/"\'', built)

    def test_map_page_and_runtime_assets_are_included_only_when_linked(self):
        from build_static import build
        root = self.sources()
        for name in ("showcase", "sim"):
            for page in (root / "web" / name).rglob("*.html"):
                page.write_text('<a href="/showcase/">Showcase</a>')
        build(root, self.out)
        self.assertFalse((self.out / "map3d/map.html").exists())
        (root / "web/sim/map-link.html").write_text('<a href="../map3d/map.html">Map</a>')
        build(root, self.out)
        for name in ("map.html", "map.js", "styles.css", "hotspots.json", "photos/demo-HS-001.jpg"):
            self.assertTrue((self.out / "map3d" / name).is_file(), name)
        self.assertFalse((self.out / "map3d/README.md").exists())

    def test_size_limits_abort_before_output_changes(self):
        from build_static import build
        root = self.sources()
        build(root, self.out)
        marker = self.out / "showcase/preserve.txt"
        marker.write_text("SYNTHETIC last successful build")
        large = root / "web/sim/large.txt"
        with large.open("wb") as stream:
            stream.truncate(10 * 1024 * 1024 + 1)  # DESIGN per-file ceiling plus overflow
        with self.assertRaisesRegex(ValueError, "[Pp]er-file size limit"):
            build(root, self.out)
        large.unlink()
        for letter in "abcdef":
            with (root / f"web/sim/{letter}.txt").open("wb") as stream:
                stream.truncate(9 * 1024 * 1024)  # SYNTHETIC bytes, individually below ceiling
        with self.assertRaisesRegex(ValueError, "[Tt]otal size limit"):
            build(root, self.out)
        self.assertEqual(marker.read_text(), "SYNTHETIC last successful build")

    def test_unsafe_output_does_not_overwrite_sources_or_unrelated_files(self):
        from build_static import build
        root = self.sources()
        for destination in (root, root / "web/sim", root / "server", root / "tools"):
            with self.subTest(destination=destination):
                destination.mkdir(parents=True, exist_ok=True)
                sentinel = destination / "keep.txt"
                sentinel.write_text("SYNTHETIC existing work")
                with self.assertRaises(ValueError):
                    build(root, destination)
                self.assertEqual(sentinel.read_text(), "SYNTHETIC existing work")


if __name__ == "__main__":
    unittest.main(verbosity=2)
