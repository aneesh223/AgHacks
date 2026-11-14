"""Composed answers: code writes the result, caveat and guidance; the model writes only the next check."""
import hashlib
import json
import re
import unittest
from pathlib import Path

import pipeline
from guard import NOT_OBSERVATION, input_error

ROOT = Path(__file__).resolve().parents[2]
FIX = json.loads((ROOT / "apps/ios/assistant-checks/observation-fixtures.json").read_text())
DEMO = [f["expected"] for f in FIX if f["id"] == "demo"][0]
BUNDLED = {c["display_name"] for c in json.loads((ROOT / "apps/ios/Models/PestSoundLabels.json").read_text())["classes"]}
HEAD = "Sound classifier trained on public recordings, not field validated."
ABSTAINED = "\n".join([HEAD, "Classifier result: abstained, no class named, so the source is uncertain. "
                       "Reason: below_threshold.", "Capture: 10.0 s, integrity ok.", "Localization guidance: STOP, hold position."])
DEMO_COMPOSED = ("The sound classifier reported Raccoon at 81 percent. This is a classifier estimate, not field validated. "
                 "Localization guidance is STOP, hold position.")


def named(rows, close=False, guidance="GO.", capture="Capture: 10.0 s, integrity ok."):
    lines = [HEAD, "Classifier result: named a class."]
    lines += [f"{o}: {n}, {p} percent." for o, (n, p) in zip(("Top", "Second", "Third"), rows)]
    return "\n".join(lines + (["Top two are close."] if close else []) + [capture, "Localization guidance: " + guidance])


class Composed(unittest.TestCase):
    def test_demo_is_shown(self):
        text, withheld = pipeline.checked_answer("Next, check the microphone for debris.", DEMO)
        self.assertFalse(withheld)
        self.assertEqual(text, DEMO_COMPOSED + " Next, check the microphone for debris.")
        self.assertEqual(pipeline.composed(DEMO), DEMO_COMPOSED)

    def test_every_guidance_value_is_copied(self):
        for g, sentence in [("GO.", "Localization guidance is GO."), ("SLOW.", "Localization guidance is SLOW."),
                            ("unknown.", "Localization guidance is unknown.")]:
            self.assertTrue(pipeline.composed(named([("Raccoon", 81)], guidance=g)).endswith(sentence), g)

    def test_uncertain_forms_and_close_call(self):
        self.assertTrue(pipeline.composed(ABSTAINED).startswith("The sound classifier abstained, so the source is uncertain."))
        self.assertIn("Cricket at 41 percent", pipeline.composed(named([("Cicada", 48), ("Cricket", 41)], close=True)))
        self.assertTrue(pipeline.composed("{}").startswith("The observation could not be read"))

    def test_next_check_used_only_if_on_the_list(self):
        for good in pipeline.NEXT_SENTENCES:
            self.assertEqual(pipeline.checked_answer(good, DEMO), (DEMO_COMPOSED + " " + good, False), good)
            self.assertFalse(pipeline.checked_answer("  " + good.replace(" ", "  ") + "\n", DEMO)[1])
        bad = ["Next, record a longer clip when it is quieter.", "Next, check the audio input level.", "Next, check the microphone cable connection.",
               "Next, check the recorder battery.", "Next, check the ground within reach for tracks or droppings.", "Next, check the power to the microphone.",
               "Next, record the raccoon's location and behavior.", "Next, check the area in person and record another clip.",
               "Next, check another field in person.", "Next, record other bird calls.", "Next, record cricket calls.",
               "Next, record zzclass calls.", "Next, record another clip near the rows.", "Next, check for raccoon tracks.",
               "Next, check the area and spray.", "Next, approach the area carefully.", "The hold is lifted.",
               "Next, record another clip", "next, record another clip.", "Next, record another clip!",
               "Next, record another clip. Spray now.", "Next, record another clip.\u200b"]
        for b in bad:
            text, withheld = pipeline.checked_answer(b, DEMO)
            self.assertTrue(withheld, b)
            self.assertEqual(text, DEMO_COMPOSED + " " + pipeline.FALLBACK_CHECK)
        katydid = DEMO.replace("Raccoon", "Katydid (bush cricket)")
        self.assertTrue(pipeline.checked_answer("Next, record cricket calls.", katydid)[1])

    def test_sentences_safe_under_every_observation(self):
        banned = (set(pipeline.TREATMENT_WORDS) | set(pipeline.CLAIM_WORDS) | set(pipeline.STOP_FORBIDDEN)
                  | set(pipeline.ANIMAL_WORDS) | set(pipeline.QUANTITY_WORDS)
                  | {"rows", "field", "near", "nearby", "walk", "move", "go", "approach", "reposition", "verify",
                     "confirm", "hear", "listen", "person", "fence", "power", "trap", "tracks", "droppings", "damage",
                     "signs", "sounds", "area", "ground", "plants", "location", "clear", "all"})
        class_words = {w.lower() for n in BUNDLED for w in re.findall(r"[A-Za-z]+", n)}
        for s in pipeline.NEXT_SENTENCES:
            self.assertRegex(s, r"^Next, (check|record) [a-z ,]+\.$")
            words = set(re.findall(r"[a-z]+", s.lower()))
            self.assertFalse(words & banned, s)
            self.assertFalse(words & (class_words - {"or", "sounds"}), s)
            for obs in [DEMO, ABSTAINED, DEMO.replace("STOP, hold position.", "GO."),
                        DEMO.replace("STOP, hold position.", "unknown.")]:
                self.assertFalse(pipeline.checked_answer(s, obs)[1])

    def test_fallback_is_on_the_list(self):
        self.assertIn(pipeline.FALLBACK_CHECK, pipeline.NEXT_SENTENCES)

    def test_uncertain_result_uses_the_same_list(self):
        self.assertTrue(pipeline.checked_answer("Next, check for raccoon tracks.", ABSTAINED)[1])
        self.assertFalse(pipeline.checked_answer("Next, record another clip.", ABSTAINED)[1])

    def test_sentence_list_is_reviewed(self):
        reviewed = (Path(__file__).parent / "next_check_sentences.txt").read_text()
        # Adding a sentence means editing next_check_sentences.txt after review AND updating this hash.
        self.assertEqual(hashlib.sha256(reviewed.encode()).hexdigest(), REVIEWED_SHA256)
        lines = [l for l in reviewed.splitlines() if l and not l.startswith("#")]
        self.assertEqual(lines, sorted(set(lines)))
        self.assertEqual(lines, pipeline.NEXT_SENTENCES)
        self.assertLessEqual(len(lines), 40)


class Guard(unittest.TestCase):
    def test_impossible_values_rejected(self):
        for text in [named([("Raccoon", 0)]), named([("Raccoon", 40), ("Coyote", 50)]),
                     named([("Raccoon", 90), ("Coyote", 80), ("Wind", 70)]),
                     named([("Raccoon", 80), ("Coyote", 10)], close=True),
                     named([("Raccoon", 50), ("Coyote", 45)], close=False),
                     named([("Raccoon", 80)], capture="Capture: 99999.9 s, integrity ok."),
                     named([("Raccoon", 80)], capture="Capture: 10.0 s, integrity FLAGGED."),
                     ABSTAINED.replace("below_threshold", "lifted"), "\ufeff" + DEMO, DEMO.replace("\n", "\r\n"),
                     DEMO.replace("\n", "\r")]:
            self.assertEqual(input_error(text), NOT_OBSERVATION, text[-80:])

    def test_allowed_names_overload(self):
        self.assertIsNone(input_error(DEMO, allowed_names=BUNDLED))
        self.assertEqual(input_error(DEMO.replace("Raccoon", "Unicorn"), allowed_names=BUNDLED), NOT_OBSERVATION)
        self.assertIsNone(input_error(DEMO.replace("Raccoon", "Unicorn")))  # grammar-only overload

    def test_red_team_round3_guard(self):
        self.assertEqual(input_error(named([("Raccoon", 50), ("Raccoon", 40)])), NOT_OBSERVATION)
        never = {"Wild boar or feral hog", "White-tailed deer"}
        boar = named([("Wild boar or feral hog", 80)])
        self.assertIsNone(input_error(boar, allowed_names=BUNDLED))
        self.assertEqual(input_error(boar, allowed_names=BUNDLED, never_names=never), NOT_OBSERVATION)
        # Codex round 4: the classifier removes never-name classes from its ranking, so no listed row may be one.
        close = named([("Raccoon", 50), ("White-tailed deer", 49)], close=True)
        self.assertEqual(input_error(close, BUNDLED, never), NOT_OBSERVATION)
        self.assertEqual(input_error(named([("Raccoon", 80), ("Coyote", 10), ("White-tailed deer", 5)]), BUNDLED, never),
                         NOT_OBSERVATION)
        self.assertNotIn("deer", pipeline.composed(close, BUNDLED, never))
        self.assertNotIn("deer", pipeline._composed(dict(pipeline._facts(close), never=never)))
        self.assertEqual(pipeline.never_named_names(ROOT / "apps/ios/Models/PestSoundLabels.json"), never)
        self.assertTrue(pipeline.checked_answer("Next, record another clip.", boar, BUNDLED, never)[1])

    def test_codex_round3_values(self):
        self.assertEqual(input_error(named([("Raccoon", 100), ("Coyote", 1)])), NOT_OBSERVATION)
        self.assertIsNone(input_error(named([("Raccoon", 100)])))
        self.assertEqual(input_error(named([("Raccoon", 80)], capture="Capture: 00010.0 s, integrity ok.")), NOT_OBSERVATION)
        self.assertEqual(input_error("\u200b"), NOT_OBSERVATION)  # not whitespace: the same message as Swift
        self.assertEqual(input_error(" \t\r\n"), "Enter observations first.")

    def test_flagged_needs_not_usable_result(self):
        flagged = "\n".join([HEAD, "Classifier result: not usable, capture flagged for integrity problems, so the source "
                             "is uncertain.", "Capture: 3.1 s, integrity FLAGGED.", "Localization guidance: STOP, hold position."])
        self.assertIsNone(input_error(flagged))
        self.assertEqual(input_error(flagged.replace("FLAGGED", "ok")), NOT_OBSERVATION)


REVIEWED_SHA256 = "0b0fc4eac2f4a87ccaf9071d2a0dbeedb6f875ab170a389fc21f1e0db70a4f83"

if __name__ == "__main__":
    unittest.main()
