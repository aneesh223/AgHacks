"""Channel pieces of the robustness suite. Run from this directory with unittest."""
import unittest

import numpy as np

import robustness as rb


class ChannelTest(unittest.TestCase):
    def test_band_limit_keeps_speaker_band(self):
        t = np.arange(32000) / 32000
        x = sum(np.sin(2 * np.pi * f * t) for f in (100, 1000, 12000))
        spec = np.abs(np.fft.rfft(rb.band_limit(x)))
        self.assertLess(spec[100], 1e-2 * spec[1000])
        self.assertLess(spec[12000], 1e-2 * spec[1000])

    def test_reverb_wet_level(self):
        h = rb.impulse_response()
        self.assertEqual(h[0], 1.0)
        self.assertAlmostEqual(10 * np.log10(np.sum(h[1:] ** 2)), rb.WET_DB, places=6)
        self.assertEqual(len(h), int(rb.RT60 * rb.SR))

    def test_sixteen_conditions(self):
        names = [n for n, _ in rb.conditions()]
        self.assertEqual(len(names), 16)
        self.assertIn('B+N5', names)



class NamedMaskTest(unittest.TestCase):
    def test_threshold_none_means_nothing_is_named(self):
        p = np.array([[0.9, 0.1], [0.2, 0.8]])
        self.assertEqual(rb.named_mask(p, None, {1}).tolist(), [False, False])

    def test_threshold_and_never_name_rule(self):
        p = np.array([[0.9, 0.1], [0.2, 0.8], [0.6, 0.4]])
        self.assertEqual(rb.named_mask(p, 0.69, {1}).tolist(), [True, False, False])
        self.assertEqual(rb.named_mask(p, 0.69, set()).tolist(), [True, True, False])


if __name__ == '__main__':
    unittest.main()
