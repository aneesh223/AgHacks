#!/usr/bin/env python3
"""Build a searchable code index for the AgHacks repo.

Stdlib only, no services, no API keys. Walks a repo root and writes a JSON
index with:

  files    - path, language, lines, size
  symbols  - functions, classes, methods, module constants, with file:line
  calls    - caller -> callee edges (Python via ast; other languages via
             identifier mentions, see docs/graphiti.md)
  headings - markdown headings with file:line
  mentions - symbol name -> files/lines where the identifier appears

Usage:
  python3 tools/codeindex/index.py --root <repo-root> [--index <out.json>]

Default index path is <repo-root>/.codeindex/index.json. The .codeindex dir
is self-ignoring via its own .gitignore. Binary files, data dirs, venvs,
__pycache__, and files over 512 KiB are skipped.
"""

import argparse
import ast
import json
import os
import re
import sys
import time

MAX_FILE_BYTES = 512 * 1024

SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env",
    "node_modules", ".mypy_cache", ".pytest_cache", ".tox", ".eggs",
    "dist", "build", "out", "data", "datasets", ".codeindex",
    "demo_clips", "demo_clips_10s", "dev_run",
}

SKIP_EXTS = {
    ".pyc", ".pyo", ".so", ".dylib", ".dll", ".o", ".a", ".npy", ".npz",
    ".wav", ".mp3", ".mp4", ".mov", ".jpg", ".jpeg", ".png", ".gif",
    ".webp", ".pdf", ".zip", ".gz", ".tar", ".mat", ".csv", ".parquet",
    ".ico", ".ttf", ".otf", ".woff", ".woff2", ".bin", ".hex", ".elf",
    ".stl", ".gcode", ".3mf", ".step", ".stl",
}

TEXT_EXTS = {
    ".py": "python", ".pyi": "python", ".md": "markdown", ".markdown": "markdown",
    ".txt": "text", ".rst": "text", ".ino": "cpp", ".cpp": "cpp", ".cc": "cpp",
    ".cxx": "cpp", ".h": "cpp", ".hpp": "cpp", ".c": "cpp", ".swift": "swift",
    ".js": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".jsx": "javascript", ".json": "json", ".yaml": "yaml", ".yml": "yaml",
    ".toml": "toml", ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".html": "html", ".css": "css", ".scss": "css", ".xml": "xml",
    ".plist": "xml", ".pbxproj": "text", ".entitlements": "xml",
    ".cfg": "text", ".ini": "text", ".conf": "text", ".gradle": "text",
    ".cmake": "text", ".mk": "text", ".dockerfile": "text",
}

# Regex-based symbol extractors for non-Python languages.
# Each pattern captures the symbol name in group 1.
REGEX_SYMBOLS = {
    "cpp": [
        (r"^\s*(?:[\w:<>*&]+\s+)+(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?(?:noexcept\s*)?\{", "function"),
        (r"^\s*(?:class|struct|enum)\s+(\w+)", "class"),
        (r"^\s*#define\s+(\w+)", "constant"),
    ],
    "swift": [
        (r"^\s*(?:public\s+|private\s+|internal\s+|open\s+|fileprivate\s+)*"
         r"(?:static\s+|class\s+)?func\s+(\w+)", "function"),
        (r"^\s*(?:public\s+|private\s+|internal\s+|open\s+)?"
         r"(?:class|struct|enum|protocol|actor)\s+(\w+)", "class"),
    ],
    "javascript": [
        (r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)", "function"),
        (r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(",
         "function"),
        (r"^\s*(?:export\s+)?class\s+(\w+)", "class"),
    ],
    "typescript": [
        (r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)", "function"),
        (r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(",
         "function"),
        (r"^\s*(?:export\s+)?(?:class|interface|enum|type)\s+(\w+)", "class"),
    ],
    "shell": [
        (r"^(\w+)\s*\(\)\s*\{", "function"),
    ],
}

IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def is_skipped_dir(name):
    return name in SKIP_DIRS or name.startswith(".") and name != ".github"


def collect_files(root):
    """Yield (relpath, abspath) for indexable text files under root."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not is_skipped_dir(d)]
        for fname in sorted(filenames):
            ext = os.path.splitext(fname)[1].lower()
            if ext in SKIP_EXTS:
                continue
            if ext not in TEXT_EXTS and fname not in (
                    "Dockerfile", "Makefile", "Gemfile", "Podfile"):
                continue
            abspath = os.path.join(dirpath, fname)
            try:
                if os.path.getsize(abspath) > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            relpath = os.path.relpath(abspath, root)
            yield relpath, abspath


def python_symbols_and_calls(source, relpath):
    """Parse Python with ast. Returns (symbols, calls).

    symbols: list of dicts {name, qualified, kind, file, line}
    calls: list of (caller_qualified, callee_name, line)
    """
    symbols, calls = [], []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return symbols, calls

    def visit(node, scope):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                qual = f"{scope}.{child.name}" if scope else child.name
                symbols.append({"name": child.name, "qualified": qual,
                                "kind": "class", "file": relpath,
                                "line": child.lineno})
                visit(child, qual)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = f"{scope}.{child.name}" if scope else child.name
                kind = "method" if scope else "function"
                symbols.append({"name": child.name, "qualified": qual,
                                "kind": kind, "file": relpath,
                                "line": child.lineno})
                for sub in ast.walk(child):
                    if isinstance(sub, ast.Call):
                        callee = None
                        func = sub.func
                        if isinstance(func, ast.Name):
                            callee = func.id
                        elif isinstance(func, ast.Attribute):
                            callee = func.attr
                        if callee:
                            calls.append((qual, callee, sub.lineno))
                visit(child, qual)
            elif isinstance(child, ast.Assign) and not scope:
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        symbols.append({"name": target.id,
                                        "qualified": target.id,
                                        "kind": "constant", "file": relpath,
                                        "line": child.lineno})
            else:
                visit(child, scope)

    visit(tree, "")
    return symbols, calls


def regex_symbols(source, language, relpath):
    symbols = []
    patterns = REGEX_SYMBOLS.get(language, [])
    if not patterns:
        return symbols
    compiled = [(re.compile(p), kind) for p, kind in patterns]
    for lineno, line in enumerate(source.splitlines(), 1):
        for pattern, kind in compiled:
            m = pattern.search(line)
            if m:
                symbols.append({"name": m.group(1), "qualified": m.group(1),
                                "kind": kind, "file": relpath, "line": lineno})
                break
    return symbols


def build_index(root):
    t0 = time.time()
    index = {
        "root": os.path.abspath(root),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": [],
        "symbols": [],
        "calls": [],
        "headings": [],
        "mentions": {},
        "stats": {"skipped_files": 0},
    }
    symbol_names = set()
    file_texts = {}

    for relpath, abspath in collect_files(root):
        ext = os.path.splitext(relpath)[1].lower()
        language = TEXT_EXTS.get(ext, "text")
        try:
            with open(abspath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except OSError:
            index["stats"]["skipped_files"] += 1
            continue
        lines = source.splitlines()
        index["files"].append({
            "path": relpath, "language": language,
            "lines": len(lines), "bytes": len(source.encode("utf-8")),
        })
        file_texts[relpath] = lines
        if language == "python":
            syms, calls = python_symbols_and_calls(source, relpath)
            index["symbols"].extend(syms)
            for caller, callee, lineno in calls:
                index["calls"].append({
                    "caller": caller, "callee": callee,
                    "file": relpath, "line": lineno,
                })
        else:
            index["symbols"].extend(regex_symbols(source, language, relpath))
        if language == "markdown":
            for lineno, line in enumerate(lines, 1):
                m = HEADING_RE.match(line)
                if m:
                    index["headings"].append({
                        "level": len(m.group(1)), "text": m.group(2),
                        "file": relpath, "line": lineno,
                    })

    for sym in index["symbols"]:
        symbol_names.add(sym["name"])

    # Mentions: for every known symbol name, record files/lines where the
    # identifier appears outside its own definition line. This backs
    # "callers" for non-Python languages and "where is X used".
    def_lines = {}
    for sym in index["symbols"]:
        def_lines.setdefault(sym["name"], set()).add((sym["file"], sym["line"]))
    mentions = {name: [] for name in symbol_names}
    for relpath, lines in file_texts.items():
        for lineno, line in enumerate(lines, 1):
            for ident in set(IDENT_RE.findall(line)):
                if ident in mentions and (relpath, lineno) not in def_lines.get(ident, set()):
                    mentions[ident].append({"file": relpath, "line": lineno})
    index["mentions"] = {k: v for k, v in mentions.items() if v}

    index["stats"]["build_seconds"] = round(time.time() - t0, 2)
    index["stats"]["files_indexed"] = len(index["files"])
    index["stats"]["symbols"] = len(index["symbols"])
    index["stats"]["call_edges"] = len(index["calls"])
    index["stats"]["headings"] = len(index["headings"])
    return index


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the AgHacks code index.")
    parser.add_argument("--root", default=".",
                        help="repo root to index (default: current dir)")
    parser.add_argument("--index", default=None,
                        help="output JSON path (default: <root>/.codeindex/index.json)")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    out = args.index or os.path.join(root, ".codeindex", "index.json")
    out_dir = os.path.dirname(out)
    os.makedirs(out_dir, exist_ok=True)
    # Self-ignoring: keep the index out of git without touching the repo
    # root .gitignore (owned by another workstream).
    gitignore = os.path.join(out_dir, ".gitignore")
    if not os.path.exists(gitignore):
        with open(gitignore, "w") as f:
            f.write("*\n")

    index = build_index(root)
    with open(out, "w") as f:
        json.dump(index, f, indent=1)
    s = index["stats"]
    print(f"indexed {s['files_indexed']} files, {s['symbols']} symbols, "
          f"{s['call_edges']} call edges, {s['headings']} headings "
          f"in {s['build_seconds']}s -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
