#!/usr/bin/env python3
"""Tests for vlm_place.py. Mock mode only: no network, no API key.

Run: python3 test_vlm_place.py
No em dashes in this file, by team rule.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from vlm_place import (  # noqa: E402
    FIX_SIGMA_M,
    cost_usd,
    parse_fix,
    place_from_image,
    should_call_vlm,
)


class TestGate(unittest.TestCase):
    def test_closed_when_not_lost(self):
        self.assertFalse(should_call_vlm(5.0, 0.0, now_epoch=1000.0))

    def test_closed_inside_interval(self):
        self.assertFalse(
            should_call_vlm(20.0, 990.0, now_epoch=1000.0)
        )

    def test_open_when_lost_and_interval_passed(self):
        self.assertTrue(
            should_call_vlm(20.0, 900.0, now_epoch=1000.0)
        )


class TestParseFix(unittest.TestCase):
    def test_known_landmark_returns_fix(self):
        fix = parse_fix(
            {"landmark_id": "john-deere-tic", "confidence": 0.9,
             "reason": "signage"},
            "VLM",
        )
        self.assertIsNotNone(fix)
        assert fix is not None
        self.assertEqual(fix["landmark_id"], "john-deere-tic")
        self.assertEqual(fix["sigma_m"], FIX_SIGMA_M)
        self.assertAlmostEqual(fix["lat"], 40.11038)

    def test_sigma_never_shrinks_with_confidence(self):
        # Even a 0.99 confidence answer keeps the 15 m sigma. The
        # model names a landmark; it does not measure a position.
        fix = parse_fix(
            {"landmark_id": "south-farms-hero-block",
             "confidence": 0.99, "reason": "plots"},
            "VLM",
        )
        assert fix is not None
        self.assertEqual(fix["sigma_m"], FIX_SIGMA_M)

    def test_unknown_landmark_returns_none(self):
        fix = parse_fix(
            {"landmark_id": "mystery-barn", "confidence": 0.95,
             "reason": "looks like a barn"},
            "VLM",
        )
        self.assertIsNone(fix)

    def test_null_landmark_returns_none(self):
        fix = parse_fix(
            {"landmark_id": None, "confidence": 0.0,
             "reason": "nothing recognizable"},
            "VLM",
        )
        self.assertIsNone(fix)

    def test_low_confidence_returns_none(self):
        fix = parse_fix(
            {"landmark_id": "john-deere-tic", "confidence": 0.4,
             "reason": "maybe"},
            "VLM",
        )
        self.assertIsNone(fix)


class TestCost(unittest.TestCase):
    def test_cost_math(self):
        # 85 input tokens (detail low) + 100 output tokens.
        usd = cost_usd({"prompt_tokens": 85, "completion_tokens": 100})
        expected = 85 * 2.50 / 1e6 + 100 * 10.00 / 1e6
        self.assertAlmostEqual(usd, expected, places=6)
        self.assertLess(usd, 0.01)


class TestMockPath(unittest.TestCase):
    def test_mock_returns_fix_without_network(self):
        result = place_from_image("does-not-exist.jpg", mock=True)
        self.assertTrue(result["mock"])
        self.assertEqual(result["cost_usd"], 0.0)
        self.assertIsNotNone(result["fix"])
        assert result["fix"] is not None
        self.assertEqual(result["fix"]["source"], "MOCK")

    def test_real_mode_without_key_raises(self):
        old = os.environ.pop("OPENAI_API_KEY", None)
        try:
            with self.assertRaises(RuntimeError):
                place_from_image("does-not-exist.jpg", mock=False)
        finally:
            if old is not None:
                os.environ["OPENAI_API_KEY"] = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
