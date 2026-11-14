#!/usr/bin/env python3
"""Query the AgHacks code index built by index.py.

Usage (run from the repo root, or pass --root):
  python3 tools/codeindex/query.py def <name>       # where is X defined?
  python3 tools/codeindex/query.py callers <name>   # what calls X?
  python3 tools/codeindex/query.py callees <name>   # what does X call?
  python3 tools/codeindex/query.py docs <term>      # which docs mention term?
  python3 tools/codeindex/query.py search <term>    # text search across code+docs
  python3 tools/codeindex/query.py file <pattern>   # files matching a substring
  python3 tools/codeindex/query.py stats            # index summary

Options:
  --root <dir>    repo root (default: current dir)
  --index <path>  index JSON (default: <root>/.codeindex/index.json)
  --limit <n>     max results per query (default 30)

`def`, `callers`, and `callees` read the JSON index. `docs` and `search`
scan the indexed text files live (fast on a repo this size) so results are
never stale between index rebuilds. Rebuild the index after big refactors:
  bash tools/codeindex/build_index.sh
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from index import collect_files  # noqa: E402  (reuse the same file walk)


def load_index(root, index_path):
    path = index_path or os.path.join(root, ".codeindex", "index.json")
    if not os.path.exists(path):
        print(f"no index at {path}; run: bash tools/codeindex/build_index.sh",
              file=sys.stderr)
        sys.exit(1)
    with open(path) as f:
        return json.load(f)


def fmt_loc(file, line):
    return f"{file}:{line}"


def cmd_def(idx, name, limit):
    hits = [s for s in idx["symbols"]
            if s["name"] == name or s["qualified"] == name
            or s["qualified"].endswith("." + name)]
    if not hits:
        print(f"no definition found for {name!r}")
        return 0
    for s in hits[:limit]:
        print(f"{s['kind']:9} {s['qualified']:40} {fmt_loc(s['file'], s['line'])}")
    return 0


def cmd_callers(idx, name, limit):
    # Python call edges first (exact), then identifier mentions (all langs).
    edges = [c for c in idx["calls"] if c["callee"] == name]
    seen = set()
    for c in edges[:limit]:
        key = (c["caller"], c["file"], c["line"])
        if key in seen:
            continue
        seen.add(key)
        print(f"call  {c['caller']:40} {fmt_loc(c['file'], c['line'])}")
    remaining = limit - len(seen)
    if remaining > 0:
        for m in idx.get("mentions", {}).get(name, [])[:remaining]:
            print(f"use   {'(mention)':40} {fmt_loc(m['file'], m['line'])}")
    if not edges and name not in idx.get("mentions", {}):
        print(f"nothing calls or mentions {name!r}")
    return 0


def cmd_callees(idx, name, limit):
    edges = [c for c in idx["calls"]
             if c["caller"] == name or c["caller"].endswith("." + name)]
    if not edges:
        print(f"no recorded calls from {name!r} "
              f"(call edges exist for Python only)")
        return 0
    # Prefer definitions in the same language as the caller file, so a
    # Python call to `append` does not resolve to a Swift method of the
    # same name. Name-based resolution can still collide; the file:line
    # shown is the best match, not a proof.
    lang_of = {f["path"]: f["language"] for f in idx["files"]}
    caller_lang = lang_of.get(edges[0]["file"])
    seen = set()
    for c in edges[:limit]:
        if c["callee"] in seen:
            continue
        seen.add(c["callee"])
        defs = [s for s in idx["symbols"] if s["name"] == c["callee"]]
        same_lang = [s for s in defs if lang_of.get(s["file"]) == caller_lang]
        pick = (same_lang or defs or [None])[0]
        loc = fmt_loc(pick["file"], pick["line"]) if pick else "(no def found)"
        print(f"{c['callee']:40} defined at {loc}")
    return 0


def live_text_search(root, term, limit, docs_only=False):
    """Scan indexed text files for term (case-insensitive substring)."""
    pattern = re.compile(re.escape(term), re.IGNORECASE)
    hits = []
    for relpath, abspath in collect_files(root):
        if docs_only and not relpath.endswith((".md", ".markdown", ".rst", ".txt")):
            continue
        try:
            with open(abspath, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            if pattern.search(line):
                hits.append((relpath, lineno, line.strip()[:160]))
                if len(hits) >= limit:
                    return hits
    return hits


def cmd_docs(idx, root, term, limit):
    hits = live_text_search(root, term, limit, docs_only=True)
    if not hits:
        print(f"no docs mention {term!r}")
        return 0
    for path, lineno, line in hits:
        print(f"{fmt_loc(path, lineno)}: {line}")
    return 0


def cmd_search(idx, root, term, limit):
    hits = live_text_search(root, term, limit)
    if not hits:
        print(f"no matches for {term!r}")
        return 0
    for path, lineno, line in hits:
        print(f"{fmt_loc(path, lineno)}: {line}")
    return 0


def cmd_file(idx, pattern, limit):
    hits = [f["path"] for f in idx["files"] if pattern in f["path"]]
    if not hits:
        print(f"no files match {pattern!r}")
        return 0
    for path in hits[:limit]:
        print(path)
    return 0


def cmd_stats(idx):
    s = idx["stats"]
    print(f"root: {idx['root']}")
    print(f"built: {idx['built_at']}")
    print(f"files: {s['files_indexed']}  symbols: {s['symbols']}  "
          f"call edges: {s['call_edges']}  headings: {s['headings']}  "
          f"build: {s['build_seconds']}s")
    langs = {}
    for f in idx["files"]:
        langs[f["language"]] = langs.get(f["language"], 0) + 1
    print("by language: " + ", ".join(
        f"{lang} {n}" for lang, n in sorted(langs.items(), key=lambda kv: -kv[1])))
    return 0


COMMANDS = ("def", "callers", "callees", "docs", "search", "file", "stats")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Query the AgHacks code index.")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("arg", nargs="?", default=None)
    parser.add_argument("--root", default=".")
    parser.add_argument("--index", default=None)
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args(argv)

    if args.command != "stats" and args.arg is None:
        parser.error(f"{args.command} needs an argument")
    root = os.path.abspath(args.root)
    idx = load_index(root, args.index)

    if args.command == "def":
        return cmd_def(idx, args.arg, args.limit)
    if args.command == "callers":
        return cmd_callers(idx, args.arg, args.limit)
    if args.command == "callees":
        return cmd_callees(idx, args.arg, args.limit)
    if args.command == "docs":
        return cmd_docs(idx, root, args.arg, args.limit)
    if args.command == "search":
        return cmd_search(idx, root, args.arg, args.limit)
    if args.command == "file":
        return cmd_file(idx, args.arg, args.limit)
    if args.command == "stats":
        return cmd_stats(idx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
