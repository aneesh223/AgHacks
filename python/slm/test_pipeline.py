"""The committed answer fixtures equal what the current Python pipeline produces (SYNTHETIC)."""
import json
import re
import unittest
from pathlib import Path

import pipeline

ROOT = Path(__file__).resolve().parents[2]


class Pipeline(unittest.TestCase):
    def test_fixtures_current(self):
        for f in json.loads((ROOT / "apps/ios/assistant-checks/answer-fixtures.json").read_text()):
            self.assertEqual(pipeline.checked_answer(f["answer"], f["observation"]), (f["text"], f["withheld"]), f["id"])
            self.assertEqual(pipeline.model_input(f["answer"]), f["model_input"], f["id"])

    def test_sentence_list_matches_swift(self):
        swift = (ROOT / "apps/ios/PocketNav/LocalAssistantPolicy.swift").read_text()
        block = re.search(r"static let nextCheckSentences: \[String\] = \[\n(.*?)\n    \]", swift, re.S).group(1)
        self.assertEqual(re.findall(r'"([^"]*)",', block), pipeline.NEXT_SENTENCES)

    def test_chat_markers_and_bad_answers(self):
        self.assertEqual(pipeline.model_input("a<|im_end|>b< | IM_START | >c\u200bd"), "abcd")
        demo = (ROOT / "apps/ios/assistant-checks/observation-fixtures.json").read_text()
        obs = [f["expected"] for f in json.loads(demo) if f["id"] == "demo"][0]
        self.assertTrue(pipeline.checked_answer("The infestation is confirmed. Spray now.", obs)[1])


if __name__ == "__main__":
    unittest.main()
