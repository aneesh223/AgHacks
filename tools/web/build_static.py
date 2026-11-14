"""Assemble the judge site offline, without reading the laptop server tree."""

import argparse
from html import escape, unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[2]
ALLOWED = {".html", ".css", ".js", ".mjs", ".json", ".png", ".jpg",
           ".jpeg", ".svg", ".webp", ".md", ".txt", ".ico"}
MAX_TOTAL = 50 * 1024 * 1024  # DESIGN total bytes, binary MB
MAX_FILE = 10 * 1024 * 1024  # DESIGN per-file bytes, binary MB
PRIVATE_NAME = re.compile(
    r"(^|[._-])(secrets?|private|keys?|certificates?|cert|credentials?|env|pem|crt|p12|pfx|id_rsa|id_ed25519)([._-]|$)", re.I)
EXCLUDED_NAME = re.compile(r"(^|[._-])(tests?|specs?|cache|__pycache__|node_modules)([._-]|$)", re.I)
PRIVATE_CONTENT = re.compile(rb"-----BEGIN (?:[A-Z ]*PRIVATE KEY|CERTIFICATE)-----")
ATTRIBUTE = re.compile(r'''(\s+)([^\s=/>]+)(\s*=\s*)(?:"([^"]*)"|'([^']*)'|([^\s>]+))''')
REDIRECT = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>OpenRover showcase</title><link rel="icon" href="data:,"><meta http-equiv="refresh" content="0; url=/showcase/">
<p><a href="/showcase/">Continue to the showcase</a></p></html>
'''
NOTICE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#183e32"><title>Phone web app | BiteCount Auto</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cpath d='M16 29V12M16 20C2 20 2 6 2 6s14 0 14 14M16 15C16 2 30 2 30 2s0 13-14 13' fill='none' stroke='%23183e32' stroke-width='3'/%3E%3C/svg%3E">
<link rel="stylesheet" href="/showcase/styles.css"></head><body>
<header class="masthead wrap"><a class="brand" href="/showcase/" aria-label="BiteCount Auto showcase">BITECOUNT <span>AUTO</span></a></header>
<main class="intro wrap"><p class="eyebrow">Phone web app</p>
<h1 style="font-size:clamp(2.65rem,4.5vw,4.7rem);margin-block:28px 23px">It runs from the laptop.</h1>
<p>The phone web app runs from the laptop server during the live demo, so it is not hosted here.
The field rehearsal runs anywhere.</p>
<div class="actions" style="margin-top:38px"><a class="button" href="/sim/">Open the rehearsal <span aria-hidden="true">&#8599;</span></a>
<a class="text-link" href="/showcase/">Back to the showcase</a></div></main></body></html>
'''


class PublishedHTML(HTMLParser):
    """Keep source markup intact except for links to the laptop-only root."""

    def __init__(self, text, page):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.page = "/" + page.as_posix()
        self.refs = []
        self.edits = []
        self.lines = text.splitlines(keepends=True)
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if value and name in {"href", "src"}:
                url = urlsplit(value)
                if not url.scheme and not url.netloc and url.path:
                    self.refs.append(unquote(urlsplit(urljoin(self.page, value)).path))
        raw = self.get_starttag_text()

        def rewrite(match):
            if match[2].lower() != "href":
                return match[0]
            value = unescape(next(v for v in match.groups()[3:] if v is not None))
            url = urlsplit(value)
            resolved = urlsplit(urljoin(self.page, value))
            if not url.scheme and not url.netloc and unquote(resolved.path) == "/":
                target = urlunsplit(("", "", "/app/", url.query, url.fragment))
                return match[1] + match[2] + match[3] + '"' + escape(target, quote=True) + '"'
            return match[0]

        changed = ATTRIBUTE.sub(rewrite, raw)
        if raw != changed:
            line, column = self.getpos()
            start = sum(map(len, self.lines[:line - 1])) + column
            self.edits.append((start, start + len(raw), changed))

    handle_startendtag = handle_starttag

    def rendered(self):
        text = self.text
        for start, end, changed in reversed(self.edits):
            text = text[:start] + changed + text[end:]
        return text


def public_files(folder):
    """Scan everything for private names before excluding non-public files."""
    if folder.is_symlink():
        raise ValueError(f"Symlink source folder refused: {folder}")
    if not folder.is_dir():
        raise ValueError(f"Missing source folder: {folder}")
    def unreadable(error):
        raise error

    files = {}
    for current, directories, names in os.walk(folder, followlinks=False, onerror=unreadable):
        for name in sorted(directories + names):
            path = Path(current) / name
            if PRIVATE_NAME.search(name):
                raise ValueError(f"Private-looking source path refused: {path}")
            if path.is_symlink():
                raise ValueError(f"Symlink source path refused: {path}")
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError(f"Non-regular source file refused: {path}")
            # Inspect bounded chunks even for excluded files; do not print contents.
            with path.open("rb") as stream:
                tail = b""
                while chunk := stream.read(65536):  # DESIGN bounded scan buffer bytes
                    if PRIVATE_CONTENT.search(tail + chunk):
                        raise ValueError(f"Private-looking source contents refused: {path}")
                    tail = chunk[-128:]  # DESIGN overlap bytes for split PEM markers
            relative = path.relative_to(folder)
            if (path.suffix.lower() in ALLOWED and
                    not any(p.startswith(".") or EXCLUDED_NAME.search(p) for p in relative.parts)):
                files[relative] = path
    return files


def build(root, out):
    root, out = Path(root).resolve(), Path(out).absolute()
    # Refuse source overlap and output symlinks before creating or replacing anything.
    if out.is_symlink():
        raise ValueError(f"Symlink output path refused: {out}")
    out = out.resolve()
    web = root / "web"
    if web.is_symlink():
        raise ValueError(f"Symlink source folder refused: {web}")
    if out == root or root.is_relative_to(out) or out.is_relative_to(web) or out.is_relative_to(root / "server"):
        raise ValueError(f"Output overlaps protected sources: {out}")
    if out.exists() and (not out.is_dir() or
                         (any(out.iterdir()) and
                          (not (out / "index.html").is_file() or
                           (out / "index.html").read_text() != REDIRECT))):
        raise ValueError(f"Output is not an existing static build or empty directory: {out}")
    sources = {name: public_files(web / name) for name in ("showcase", "sim", "map3d")}
    selected = {Path(name) / rel: path for name in ("showcase", "sim")
                for rel, path in sources[name].items()}
    for rel, source in selected.items():
        if source.stat().st_size > MAX_FILE:
            raise ValueError(f"Per-file size limit exceeded: {rel} (DESIGN bytes: {MAX_FILE})")
    pages = {rel: PublishedHTML(path.read_text(encoding="utf-8"), rel)
             for rel, path in selected.items() if rel.suffix.lower() == ".html"}
    map_refs = {ref for page in pages.values() for ref in page.refs
                if ref.startswith("/map3d/") and not ref.startswith("/map3d/vendor/")}
    # ponytail: fixed map entrypoints match its current runtime; extend on asset changes.
    map_paths = {rel for rel in sources["map3d"] if rel.parts[0] == "vendor" and rel.suffix in {".js", ".mjs"}}
    if map_refs:
        map_paths.update(map(Path, ("map.html", "map.js", "styles.css", "hotspots.json")))
        hotspots = web / "map3d/hotspots.json"
        if hotspots.stat().st_size > MAX_FILE:
            raise ValueError(f"Per-file size limit exceeded: map3d/hotspots.json (DESIGN bytes: {MAX_FILE})")
        data = json.loads(hotspots.read_text())
        for item in data.get("hotspots", []) + data.get("surveyed", []):
            if item.get("photo"):
                map_paths.add(Path(item["photo"]))
    for rel in map_paths:
        if rel not in sources["map3d"]:
            raise ValueError(f"Missing or excluded map asset: {rel}")
        selected[Path("map3d") / rel] = sources["map3d"][rel]
    if "/map3d/" in map_refs or "/map3d/index.html" in map_refs:
        selected[Path("map3d/index.html")] = sources["map3d"][Path("map.html")]
    generated = {Path("index.html"): REDIRECT, Path("app/index.html"): NOTICE}
    total = 0
    for rel, source in selected.items():
        size = source.stat().st_size
        if size > MAX_FILE:
            raise ValueError(f"Per-file size limit exceeded: {rel} (DESIGN bytes: {MAX_FILE})")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="static-site-", dir=out.parent) as temp:
        stage = Path(temp) / "site"
        stage.mkdir()
        for rel, source in sorted(selected.items()):
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel.suffix.lower() == ".html":
                page = pages.get(rel) or PublishedHTML(source.read_text(encoding="utf-8"), rel)
                target.write_text(page.rendered(), encoding="utf-8")
            else:
                shutil.copyfile(source, target)
        for rel, text in generated.items():
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        for path in stage.rglob("*"):
            if path.is_file():
                size = path.stat().st_size
                if size > MAX_FILE:
                    raise ValueError(f"Per-file size limit exceeded: {path.relative_to(stage)} (DESIGN bytes: {MAX_FILE})")
                total += size
                if total > MAX_TOTAL:
                    raise ValueError(f"Total size limit exceeded (DESIGN bytes: {MAX_TOTAL})")
        if out.exists():
            shutil.rmtree(out)
        stage.rename(out)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/site")
    args = parser.parse_args()
    try:
        total = build(ROOT, args.out)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Static build failed: {error}\n")
    print(f"COMPUTED static output: {args.out}, {total:,} bytes")


if __name__ == "__main__":
    main()
