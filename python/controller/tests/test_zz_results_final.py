"""Runs last (discover sorts modules by name): the pocketnav results tree
is byte-identical to the baseline test_frozen took before the suite ran."""

import unittest

import test_frozen


class TestResultsFinal(unittest.TestCase):
    def test_results_unchanged_after_whole_suite(self):
        self.assertTrue(test_frozen.BASELINE)
        self.assertEqual(test_frozen.hash_tree(test_frozen.RESULTS),
                         test_frozen.BASELINE)


if __name__ == "__main__":
    unittest.main()
