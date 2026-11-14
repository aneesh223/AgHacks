"""Front end parity and augmentation shape tests. Run from this directory with unittest."""
import unittest

import numpy as np
import torch

import augment
import frontend as fe


def tone(n, sr, f=1000.0, amp=0.1):
    return amp * np.sin(2 * np.pi * f * np.arange(n) / sr)


class FrontendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.basis = fe.mel_basis()
        rng = np.random.default_rng(7)
        cls.x = (tone(fe.N_SAMPLES, fe.SR, 3000) + 0.01 * rng.standard_normal(fe.N_SAMPLES))

    def test_shape(self):
        m = fe.logmel_ref(self.x, self.basis)
        self.assertEqual(m.shape, (128, 500))
        self.assertTrue(np.isfinite(m).all())

    def test_matches_efficientat_eval_mode(self):
        from efficientat.preprocess import AugmentMelSTFT
        ref = AugmentMelSTFT(n_mels=128, sr=32000, win_length=800, hopsize=320, n_fft=1024,
                             freqm=0, timem=0, fmin=0.0, fmax=None, fmax_aug_range=2000).eval()
        with torch.no_grad():
            want = ref(torch.tensor(self.x, dtype=torch.float32)[None])[0].double().numpy()
        got = fe.logmel_ref(self.x, self.basis)
        self.assertLess(np.abs(got - want).max(), 2e-3)

    def test_torch_frontend_matches_reference(self):
        t = fe.TorchFrontend('cpu')
        got = t(torch.tensor(self.x, dtype=torch.float32)[None])[0].double().numpy()
        self.assertLess(np.abs(got - fe.logmel_ref(self.x, self.basis)).max(), 1e-3)

    def test_direct_resample_matches_scipy(self):
        from scipy.signal import resample_poly
        rng = np.random.default_rng(3)
        for sr in (16000, 48000):
            up, down = fe.RESAMPLE[sr]
            x = rng.standard_normal(997)
            want = resample_poly(x, up, down)
            got = fe.resample_direct(x, up, down)
            self.assertEqual(got.shape, want.shape)
            self.assertLess(np.abs(got - want).max(), 1e-12)

    def test_center_window(self):
        self.assertEqual(fe.center_window(np.ones(10), 4).tolist(), [1, 1, 1, 1])
        self.assertEqual(fe.center_window(np.ones(2), 4).tolist(), [0, 1, 1, 0])

    def test_swift_params_sparse_bands_rebuild_basis(self):
        p = fe.swift_params()
        rebuilt = np.zeros_like(self.basis)
        for i, b in enumerate(p['mel_bands']):
            rebuilt[i, b['start']:b['start'] + len(b['weights'])] = b['weights']
        self.assertLess(np.abs(rebuilt - self.basis).max(), 1e-12)
        self.assertEqual(p['n_frames'], 500)


class AugmentTest(unittest.TestCase):
    def setUp(self):
        self.gen = torch.Generator().manual_seed(0)
        self.s = torch.randn(4, 32000, generator=self.gen)
        self.n = torch.randn(4, 32000, generator=self.gen) * 3

    def test_mix_hits_requested_snr(self):
        snr = torch.tensor([20.0, 10.0, 5.0, 0.0])
        out = augment.mix_at_snr(self.s, self.n, snr)
        self.assertEqual(out.shape, self.s.shape)
        noise = out - self.s
        got = 10 * torch.log10(augment.power(self.s) / augment.power(noise)).flatten()
        self.assertTrue(torch.allclose(got, snr, atol=1e-3))

    def test_eval_mix_holds_snr_in_final_waveform(self):
        # SYNTHETIC probe from review: two 0.8-amplitude tones at a requested 0 dB.
        n = 32000
        s = torch.tensor(tone(n, 32000, 1000, 0.8), dtype=torch.float32)[None]
        z = torch.tensor(tone(n, 32000, 2500, 0.8), dtype=torch.float32)[None]
        out, gain = augment.mix_without_clipping(s, z, torch.tensor([0.0]))
        self.assertLessEqual(out.abs().max().item(), 0.999 + 1e-6)
        heard_signal = s * gain[:, None]
        heard_noise = out - heard_signal
        snr = 10 * torch.log10(augment.power(heard_signal) / augment.power(heard_noise)).item()
        self.assertAlmostEqual(snr, 0.0, places=3)
        quiet, g = augment.mix_without_clipping(s * 0.01, z * 0.01, torch.tensor([10.0]))
        self.assertEqual(g.item(), 1.0)

    def test_gain_and_shift_shapes(self):
        g = augment.gain_db(self.s, torch.tensor([0.0, 6.0, -6.0, 20.0]))
        self.assertEqual(g.shape, self.s.shape)
        self.assertTrue(torch.allclose(g[0], self.s[0]))
        self.assertTrue(torch.allclose(g[3], self.s[3] * 10))
        sh = augment.time_shift(self.s, [0, 5, 100, 31999])
        self.assertEqual(sh.shape, self.s.shape)
        self.assertTrue(torch.equal(sh[1, 5:], self.s[1, :-5]))

    def test_lowpass_removes_high_band(self):
        x = torch.tensor(tone(32000, 32000, 1000) + tone(32000, 32000, 12000), dtype=torch.float32)[None]
        y = augment.band_limit(x, 32000, None, torch.tensor([8000.0]))
        spec = torch.fft.rfft(y[0]).abs()
        self.assertLess(spec[12000].item(), 1e-2)
        self.assertGreater(spec[1000].item(), 1000)

    def test_synthetic_wind(self):
        w = augment.synthetic_wind(3, 32000, 32000, self.gen)
        self.assertEqual(w.shape, (3, 32000))
        self.assertTrue(torch.allclose(augment.power(w).flatten(), torch.ones(3), atol=1e-3))
        spec = torch.fft.rfft(w[0]).abs()
        self.assertLess((spec[2000:] ** 2).sum().item(), 1e-3 * (spec ** 2).sum().item())  # energy above 2 kHz

    def test_speaker_channel_shapes_and_band(self):
        x = torch.tensor(tone(32000, 32000, 100) + tone(32000, 32000, 1000), dtype=torch.float32)[None].repeat(3, 1)
        y = augment.speaker_band(x, 32000, self.gen)
        self.assertEqual(y.shape, x.shape)
        spec = torch.fft.rfft(y[0]).abs()
        self.assertLess(spec[100].item(), 1e-2 * spec[1000].item())
        r = augment.random_reverb(x, 32000, self.gen)
        self.assertEqual(r.shape, x.shape)
        self.assertTrue(torch.isfinite(r).all())

    def test_phone_bandwidth_shape(self):
        y = augment.phone_bandwidth(self.s, 32000, self.gen)
        self.assertEqual(y.shape, self.s.shape)
        self.assertTrue(torch.isfinite(y).all())


class SynthTest(unittest.TestCase):
    def test_deterministic_levels_and_kinds(self):
        import synth
        a = list(synth.generate('validation', count=12))
        b = list(synth.generate('validation', count=12))
        self.assertTrue(all(np.array_equal(x[2], y[2]) for x, y in zip(a, b)))
        self.assertEqual({k for k, _, _ in a}, set(synth.KINDS))
        for kind, _, x in a:
            self.assertEqual(x.shape, (synth.N,))
            peak_db = 20 * np.log10(np.abs(x).max())
            self.assertTrue(-40.01 <= peak_db <= -0.99, (kind, peak_db))
        self.assertEqual(len(set(synth.SEEDS.values())), 3)
        t = list(synth.generate('train', count=6))
        self.assertFalse(np.array_equal(t[0][2], a[0][2]))


class SeedCompatibilityTest(unittest.TestCase):
    """Codex P2: with p_speaker and p_reverb at 0 the shared generator must advance exactly as
    on origin/main (which had no channel step), so the m3 command reproduces its augmentation."""

    def batches(self, use_channel, n=4):
        import train
        gen = torch.Generator().manual_seed(20261114)
        cfg = dict(train.DEFAULTS)
        out = []
        for b in range(n):
            x = torch.randn(6, 32000, generator=torch.Generator().manual_seed(b))
            if use_channel:
                x = train.speaker_room_channel(x, cfg, gen)
            x = augment.phone_bandwidth(x, 32000, gen)
            out.append(x)
        return out

    def test_disabled_channel_draws_nothing(self):
        for a, b in zip(self.batches(True), self.batches(False)):
            self.assertTrue(torch.equal(a, b))

    def test_enabled_channel_changes_signal(self):
        import train
        cfg = dict(train.DEFAULTS, p_speaker=1.0, p_reverb=1.0)
        x = torch.randn(2, 32000, generator=torch.Generator().manual_seed(1))
        y = train.speaker_room_channel(x.clone(), cfg, torch.Generator().manual_seed(2))
        self.assertFalse(torch.equal(x, y))


if __name__ == '__main__':
    unittest.main()
