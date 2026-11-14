"""Export contract tests: labels JSON, Core ML package, parity report, reference pipeline.
Run from this directory with unittest. Package tests skip until the export has run."""
import json
import unittest
from pathlib import Path

import numpy as np

import frontend as fe
import reference

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
LABELS = ROOT / 'apps/ios/Models/PestSoundLabels.json'
PKG = ROOT / 'apps/ios/Models/PestSound.mlpackage'
REF = ROOT / 'apps/ios/pest-sound-checks/reference.json'


def fake_labels(k=3, thr=0.5, T=1.0):
    return {'classes': [{'label': f'c{i}'} for i in range(k)],
            'calibration': {'temperature': T}, 'abstain': {'threshold': thr}}


class ReferencePipelineTest(unittest.TestCase):
    def test_input_checks(self):
        self.assertEqual(reference.check_input(np.zeros(100), 16000), 'too_short')
        self.assertEqual(reference.check_input(np.zeros(16000), 16000), 'silent')
        self.assertEqual(reference.check_input(np.ones(16000) * 0.1, 44100), 'unsupported_sample_rate')
        self.assertEqual(reference.check_input(np.ones(16000 * 31) * 0.1, 16000), 'too_long')
        x = np.ones(16000) * 0.1
        x[5] = np.nan
        self.assertEqual(reference.check_input(x, 16000), 'nonfinite_samples')
        self.assertIsNone(reference.check_input(np.ones(16000) * 0.1, 16000))

    def test_windows(self):
        self.assertEqual(len(reference.windows_32k(np.ones(48000 * 2) * 0.1, 48000)), 1)
        self.assertEqual(len(reference.windows_32k(np.ones(48000 * 12) * 0.1, 48000)), 2)
        self.assertEqual(len(reference.windows_32k(np.ones(16000 * 30) * 0.1, 16000)), 6)
        for w in reference.windows_32k(np.ones(16000 * 7) * 0.1, 16000):
            self.assertEqual(w.shape, (fe.N_SAMPLES,))

    def test_abstain_rule(self):
        x = np.sin(np.arange(32000) * 0.3) * 0.1
        sure = reference.classify(x, 32000, lambda m: np.array([10.0, 0, 0]), fake_labels())
        self.assertFalse(sure['abstained'])
        self.assertEqual(sure['ranked'][0]['label'], 'c0')
        unsure = reference.classify(x, 32000, lambda m: np.array([0.1, 0, 0]), fake_labels())
        self.assertTrue(unsure['abstained'])
        self.assertEqual(unsure['reason'], 'below_threshold')
        lab = fake_labels()
        lab['abstain']['never_name'] = ['c0']
        bad = reference.classify(x, 32000, lambda m: np.array([10.0, 0, 0]), lab)
        self.assertEqual((bad['abstained'], bad['reason']), (True, 'unreliable_class'))
        self.assertNotIn('c0', [r['label'] for r in bad['ranked']])
        lab['abstain']['never_name'] = ['c1']
        second = reference.classify(x, 32000, lambda m: np.array([10.0, 5.0, 0]), lab)
        self.assertFalse(second['abstained'])
        self.assertEqual([r['label'] for r in second['ranked']], ['c0', 'c2'])
        none = reference.classify(x, 32000, lambda m: np.array([10.0, 0, 0]), fake_labels(thr=None))
        self.assertEqual(none['reason'], 'no_validated_threshold')
        self.assertAlmostEqual(sum(p['probability'] for p in sure['ranked']), 1.0)

    def test_synthetic_fixture_is_deterministic(self):
        from export_coreml import synthetic_signal
        a = synthetic_signal('lcg_noise', 16000, 0.01)
        self.assertTrue(np.array_equal(a, synthetic_signal('lcg_noise', 16000, 0.01)))
        self.assertAlmostEqual(float(a[0]), ((1103515245 * 12345 + 12345) % 2147483648 / 2147483648 - 0.5) * 0.2, 6)


@unittest.skipUnless(LABELS.exists() and PKG.exists(), 'export not run yet')
class ExportedArtifactsTest(unittest.TestCase):
    def setUp(self):
        self.labels = json.loads(LABELS.read_text())

    def test_labels_contract(self):
        L = self.labels
        self.assertEqual(L['schema'], 'openrover.pest_sound_labels/v1')
        man = json.loads((HERE / 'results/split_manifest.json').read_text())
        self.assertEqual([c['label'] for c in L['classes']], man['classes'])
        self.assertTrue(all(c['display_name'] for c in L['classes']))
        self.assertGreater(L['calibration']['temperature'], 0)
        t = L['abstain']['threshold']
        self.assertTrue(t is None or 0 <= t < 1)
        self.assertEqual(L['coreml']['input_shape'], [1, 1, 128, 500])
        self.assertEqual(len(L['input']['mel_bands']), 128)
        self.assertNotIn('ant', [c['label'] for c in L['classes']])
        self.assertIn('never displayed', L['abstain']['rule'])

    def test_package_small_and_parity_recorded(self):
        size = sum(f.stat().st_size for f in PKG.rglob('*') if f.is_file())
        self.assertLess(size, 25 * 1024 * 1024)
        rep = json.loads((HERE / f"results/{self.labels['model_version'].split('-')[-1]}_coreml.json").read_text())
        self.assertEqual(rep['model_version'], self.labels['model_version'])
        self.assertLess(rep['parity']['max_abs_calibrated_prob_diff'], 0.01)
        self.assertEqual(rep['parity']['top1_agreement'], 1.0)

    def test_never_name_class_is_never_ranked(self):
        hidden = set(self.labels['abstain'].get('never_name', []))
        for f in json.loads(REF.read_text())['fixtures']:
            self.assertFalse(hidden & {r['label'] for r in f['result']['ranked']}, f.get('file'))

    def test_committed_fixtures_carry_licence_links_and_notice(self):
        ref = json.loads(REF.read_text())
        notice = (REF.parent / 'fixtures' / 'NOTICE.md').read_text()
        items = ref['logmel_fixtures'] + ref['pcm_fixtures'] + ref['pcm_abstain_fixtures']
        for it in items:
            self.assertTrue(it['license_url'].startswith('https://creativecommons.org/'), it['file'])
            self.assertTrue(it['attribution'], it['file'])
            self.assertIn(it['file'], notice)
            self.assertIn(it['license_url'], notice)
            self.assertTrue((REF.parent / 'fixtures' / it['file']).exists(), it['file'])

    def test_pcm_positive_cases_cover_both_phone_rates(self):
        pcm = json.loads(REF.read_text())['pcm_fixtures']
        self.assertGreaterEqual(len(pcm), 2)
        self.assertEqual({16000, 48000} & {p['sample_rate'] for p in pcm}, {16000, 48000})
        for p in pcm:
            self.assertFalse(p['result']['abstained'])
            self.assertEqual(p['result']['ranked'][0]['label'], p['true_label'])
            self.assertLessEqual(p['samples'] / p['sample_rate'], 5.0)

    def test_below_threshold_cases_for_both_phone_rates(self):
        neg = json.loads(REF.read_text())['pcm_abstain_fixtures']
        self.assertEqual({16000, 48000}, {p['sample_rate'] for p in neg})
        thr = self.labels['abstain']['threshold']
        for p in neg:
            self.assertEqual(p['result']['reason'], 'below_threshold')
            self.assertLess(p['result']['ranked'][0]['probability'], thr)

    def test_reference_fixtures_match_version(self):
        ref = json.loads(REF.read_text())
        self.assertEqual(ref['model_version'], self.labels['model_version'])
        self.assertGreaterEqual(len(ref['fixtures']), 4)

    def test_no_dashes_in_shipped_json(self):
        for p in (LABELS, REF):
            text = p.read_text(encoding='utf-8')
            self.assertNotIn(chr(0x2013), text)
            self.assertNotIn(chr(0x2014), text)


if __name__ == '__main__':
    unittest.main()
