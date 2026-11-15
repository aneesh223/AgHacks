"""m5 acceptance helpers. Run from this directory with unittest."""
import unittest

import numpy as np

import accept_m5 as am


class PairedGainTest(unittest.TestCase):
    def test_identical_models_give_zero_gain(self):
        a = np.array([1, 0, 1, 1, 0, 1], float)
        src = np.array(['r1|B+N5', 'r1|B+N5', 'r2|B+N5', 'r2|B+N10', 'r3|B+N5', 'r3|B+N20'])
        g = am.paired_gain(a, a.copy(), src, n=200)
        self.assertEqual(g['difference'], 0.0)
        self.assertEqual(g['interval_95'], [0.0, 0.0])
        self.assertEqual(g['recordings'], 3)

    def test_uniform_gain_has_interval_above_zero(self):
        a = np.zeros(40)
        b = np.ones(40)
        src = np.array([f'r{i % 10}|B+N5' for i in range(40)])
        g = am.paired_gain(a, b, src, n=200)
        self.assertGreater(g['interval_95'][0], 0)


if __name__ == '__main__':
    unittest.main()
