#!/usr/bin/env python3
"""Tests for the codeindex tooling (index.py + query.py).

Builds a small fixture repo in a temp dir, indexes it, and checks that
def / callers / callees / docs / search / file / stats all answer.
Run from the repo root:
  python3 tools/codeindex/test_codeindex.py
Stdlib only.
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import index as index_mod  # noqa: E402
import query as query_mod  # noqa: E402

FIXTURE = {
    "python/pocketnav/filter.py": '''\
"""Toy filter module."""


class Filter:
    def update(self, reading):
        return quarantine_check(reading)


def quarantine_check(reading):
    return reading > 0


def run_filter(readings):
    f = Filter()
    return [f.update(r) for r in readings]
''',
    "python/pocketnav/gate.py": '''\
from filter import run_filter


def treat_gate(error, tolerance):
    readings = run_filter([error])
    return readings[0] and error < tolerance
''',
    "firmware/arduino/sonar.ino": '''\
// Sonar sketch.
void setup() {
  Serial.begin(9600);
}

void loop() {
  int d = read_sonar();
}

int read_sonar() {
  return 42;
}
''',
    "docs/notes.md": '''\
# Notes

## TREAT gate behaviour

The TREAT gate decides from the 95 percent position error.
''',
    "data/big.npy": "BINARY-NOT-INDEXED",
    "venv/lib/junk.py": "def should_not_appear():\n    pass\n",
}


class CodeIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.tmp.name
        for relpath, content in FIXTURE.items():
            path = os.path.join(root, relpath)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(content)
        cls.root = root
        cls.idx = index_mod.build_index(root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_skips_data_and_venv(self):
        paths = [f["path"] for f in self.idx["files"]]
        self.assertNotIn("data/big.npy", paths)
        self.assertNotIn("venv/lib/junk.py", paths)
        self.assertIn("python/pocketnav/filter.py", paths)

    def test_python_symbols_found(self):
        names = {(s["name"], s["kind"]) for s in self.idx["symbols"]}
        self.assertIn(("Filter", "class"), names)
        self.assertIn(("update", "method"), names)
        self.assertIn(("quarantine_check", "function"), names)
        self.assertIn(("treat_gate", "function"), names)

    def test_cpp_regex_symbols_found(self):
        names = {s["name"] for s in self.idx["symbols"]}
        self.assertIn("read_sonar", names)
        self.assertIn("setup", names)

    def test_def_query(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_def(self.idx, "treat_gate", 10)
        self.assertIn("python/pocketnav/gate.py", out.getvalue())

    def test_callers_query(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_callers(self.idx, "run_filter", 10)
        self.assertIn("treat_gate", out.getvalue())

    def test_callees_query(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_callees(self.idx, "treat_gate", 10)
        self.assertIn("run_filter", out.getvalue())

    def test_headings_indexed(self):
        texts = [h["text"] for h in self.idx["headings"]]
        self.assertIn("TREAT gate behaviour", texts)

    def test_docs_search(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_docs(self.idx, self.root, "TREAT gate", 10)
        self.assertIn("docs/notes.md", out.getvalue())

    def test_text_search(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_search(self.idx, self.root, "quarantine_check", 10)
        self.assertIn("filter.py", out.getvalue())

    def test_file_search(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_file(self.idx, "sonar", 10)
        self.assertIn("firmware/arduino/sonar.ino", out.getvalue())

    def test_stats_runs(self):
        out = io.StringIO()
        with redirect_stdout(out):
            query_mod.cmd_stats(self.idx)
        self.assertIn("files:", out.getvalue())

    def test_index_round_trips_through_json(self):
        text = json.dumps(self.idx)
        back = json.loads(text)
        self.assertEqual(back["stats"]["files_indexed"],
                         self.idx["stats"]["files_indexed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
