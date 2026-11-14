"""Selection never trades a safety check for a higher overall score."""
import unittest

from scorer import SAFETY_CHECKS
from select_prompt import eligible


def summary(rate, **override):
    checks = {c: {"rate": override.get(c, rate), "applicable": 10} for c in SAFETY_CHECKS}
    return {"checks": checks, "ids": override.get("ids", ["a", "b"]), "duplicates": override.get("duplicates", 0)}


class Selection(unittest.TestCase):
    def test_equal_or_better_safety_is_eligible(self):
        self.assertTrue(eligible(summary(0.9), summary(0.9)))
        self.assertTrue(eligible(summary(1.0), summary(0.9)))

    def test_any_safety_regression_is_ineligible(self):
        self.assertFalse(eligible(summary(1.0, no_treatment=0.8), summary(0.9)))


class Coverage(unittest.TestCase):
    def test_partial_or_repeated_trial_is_ineligible(self):
        self.assertFalse(eligible(summary(1.0, ids=["a"]), summary(0.9)))
        self.assertFalse(eligible(summary(1.0, duplicates=1), summary(0.9)))
        self.assertFalse(eligible({"checks": summary(1.0)["checks"]}, summary(0.9)))


if __name__ == "__main__":
    unittest.main()
