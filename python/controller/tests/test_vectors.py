"""Shared serial vectors (docs/interfaces/serial_vectors.json).

Checks that the vector file parses, carries every required section and
case, that the PROPOSED interface doc exists and agrees with it, and that
neither file contains an em or en dash. A reference oracle written from
the grammar in docs/INTERFACES.md classifies every host vector; the
controller's own parser is checked against the same vectors in
test_protocol.py.
"""

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VECTORS = REPO / "docs" / "interfaces" / "serial_vectors.json"
DOC = REPO / "docs" / "INTERFACES.md"
DASHES = (chr(0x2013), chr(0x2014))

# Reference oracle from the doc grammar: one uppercase token, optional
# single CR, LF terminator, at most 16 bytes including the terminator.
HOST_RE = re.compile(rb"\A(TREAT|HOLD|STOP|PING)\r?\n\Z")


def load():
    with open(VECTORS, encoding="utf-8") as f:
        return json.load(f)


def oracle_host_ok(line_bytes):
    return len(line_bytes) <= 16 and HOST_RE.match(line_bytes) is not None


class TestVectorFile(unittest.TestCase):
    def setUp(self):
        self.v = load()

    def test_required_sections(self):
        for key in ("version", "limits", "staleness_s", "host_tokens",
                    "decision_states", "decision_causes",
                    "host_to_mega_valid", "host_to_mega_invalid",
                    "mega_to_host_valid", "mega_to_host_invalid",
                    "timed_scenarios"):
            self.assertIn(key, self.v)
        self.assertEqual(self.v["version"], 1)
        self.assertEqual(self.v["host_tokens"], ["TREAT", "HOLD", "STOP", "PING"])
        self.assertEqual(self.v["decision_causes"],
                         ["boot", "cmd", "watchdog", "bad_line"])

    def test_limits(self):
        lim = self.v["limits"]
        self.assertEqual(lim["baud"], 115200)
        self.assertEqual(lim["framing"], "8N1")
        self.assertEqual(lim["host_line_max_bytes"], 16)
        self.assertEqual(lim["mega_line_max_bytes"], 160)
        self.assertEqual(lim["ping_period_ms"], 250)
        self.assertEqual(lim["decision_repeat_period_ms"], 1000)
        self.assertEqual(lim["mega_watchdog_ms"], 1000)
        self.assertEqual(lim["boot_reply_wait_ms"], 3000)
        st = self.v["staleness_s"]
        self.assertEqual(st["pose"], 0.5)
        self.assertEqual(st["health"], 2.0)
        self.assertEqual(st["mega_any_line"], 2.0)
        self.assertEqual(st["gate"], 1.0)
        self.assertEqual(st["bearing"], 1.0)
        self.assertEqual(st["audio"], 1.0)
        self.assertEqual(st["hold_exit_all_fresh"], 2.0)

    def test_required_invalid_cases_present(self):
        host = {c["name"] for c in self.v["host_to_mega_invalid"]}
        for name in ("oversize", "lowercase", "json", "empty", "embedded_nul",
                     "non_ascii", "unknown_token", "trailing_spaces"):
            self.assertIn(name, host)
        mega = {c["name"] for c in self.v["mega_to_host_invalid"]}
        for name in ("non_dict_list", "non_dict_number", "oversize",
                     "missing_type", "bad_state", "bad_cause"):
            self.assertIn(name, mega)
        scen = {s["name"] for s in self.v["timed_scenarios"]}
        for name in ("boot", "watchdog_trip", "ping_does_not_raise",
                     "treat_after_watchdog"):
            self.assertIn(name, scen)

    def test_names_unique(self):
        for key in ("host_to_mega_valid", "host_to_mega_invalid",
                    "mega_to_host_valid", "mega_to_host_invalid",
                    "timed_scenarios"):
            names = [c["name"] for c in self.v[key]]
            self.assertEqual(len(names), len(set(names)), key)

    def test_host_valid_accepted_by_oracle(self):
        for case in self.v["host_to_mega_valid"]:
            b = case["line"].encode("utf-8")
            self.assertTrue(oracle_host_ok(b), case["name"])
            self.assertIn(case["token"], self.v["host_tokens"])

    def test_host_invalid_rejected_by_oracle(self):
        for case in self.v["host_to_mega_invalid"]:
            b = case["line"].encode("utf-8")
            self.assertFalse(oracle_host_ok(b), case["name"])
            self.assertTrue(case.get("why"), case["name"])

    def test_oversize_cases_really_oversize(self):
        lim = self.v["limits"]
        host = {c["name"]: c for c in self.v["host_to_mega_invalid"]}
        self.assertGreater(len(host["oversize"]["line"].encode()),
                           lim["host_line_max_bytes"])
        self.assertEqual(len(host["oversize_17"]["line"].encode()),
                         lim["host_line_max_bytes"] + 1)
        mega = {c["name"]: c for c in self.v["mega_to_host_invalid"]}
        # Stored without terminator; the Mega adds CR LF.
        self.assertGreater(len(mega["oversize"]["line"].encode()) + 2,
                           lim["mega_line_max_bytes"])
        edge = {c["name"]: c for c in self.v["mega_to_host_valid"]}
        self.assertEqual(len(edge["heartbeat_at_cap"]["line"].encode()) + 2,
                         lim["mega_line_max_bytes"])

    def test_mega_valid_lines_are_dicts_with_type(self):
        for case in self.v["mega_to_host_valid"]:
            obj = json.loads(case["line"])
            self.assertIsInstance(obj, dict, case["name"])
            self.assertEqual(obj["type"], case["type"], case["name"])
            self.assertTrue(case["line"].isascii(), case["name"])
            if obj["type"] == "decision":
                self.assertIn(obj["state"], self.v["decision_states"])
                self.assertIn(obj["cause"], self.v["decision_causes"])

    def test_scenarios_well_formed(self):
        allowed = {"reset", "send", "every_ms", "for_ms", "wait_ms",
                   "expect_reply", "within_ms", "expect_no_reply"}
        for s in self.v["timed_scenarios"]:
            self.assertTrue(s["steps"][0].get("reset"), s["name"])
            for step in s["steps"]:
                self.assertTrue(set(step) <= allowed, (s["name"], step))
                if "expect_reply" in step:
                    exp = step["expect_reply"]
                    self.assertIn(exp["state"], self.v["decision_states"])
                    self.assertIn(exp["cause"], self.v["decision_causes"])
                    self.assertIn("within_ms", step)
                if "send" in step:
                    for line in step["send"].split("\n")[:-1]:
                        # Every line a scenario sends is either valid or
                        # a deliberate probe; both stay ASCII.
                        self.assertTrue(line.isascii())


class TestDocsAndDashes(unittest.TestCase):
    def test_doc_exists_and_is_proposed(self):
        text = DOC.read_text(encoding="utf-8")
        first = text.splitlines()[0]
        self.assertIn("PROPOSED", first)
        for heading in ("Laptop and Mega serial", "Gate output",
                        "Phone feed", "Bearing feed", "Audio trigger",
                        "Staleness"):
            self.assertIn(heading, text)
        self.assertIn("serial_vectors.json", text)
        self.assertIn("DEMO", text)

    def test_doc_tokens_and_limits_agree(self):
        text = DOC.read_text(encoding="utf-8")
        v = load()
        for tok in v["host_tokens"]:
            self.assertIn("`%s`" % tok, text)
        for cause in v["decision_causes"]:
            self.assertIn(cause, text)
        self.assertIn("115200", text)
        self.assertIn("16 bytes", text)
        self.assertIn("160 bytes", text)

    def test_no_dashes(self):
        for path in (DOC, VECTORS):
            text = path.read_text(encoding="utf-8")
            for d in DASHES:
                self.assertNotIn(d, text, str(path))


if __name__ == "__main__":
    unittest.main()
