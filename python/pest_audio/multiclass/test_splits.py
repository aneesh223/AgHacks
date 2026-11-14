"""Run from this directory: ../../../../openrover-ml/venv/bin/python -m unittest test_splits"""
import json
import unittest

import numpy as np
from pathlib import Path

import splits
import taxonomy

HERE = Path(__file__).parent
MANIFEST = HERE / 'results' / 'split_manifest.json'
DUPS = HERE / 'results' / 'dedup_summary.json'


class TaxonomyTest(unittest.TestCase):
    def test_insect_families(self):
        self.assertEqual(taxonomy.insect_class('Grylluscampestris'), 'cricket')
        self.assertEqual(taxonomy.insect_class('Pseudochorthippusparallelus'), 'grasshopper')
        self.assertEqual(taxonomy.insect_class('Chorthippusbiguttulus'), 'grasshopper')
        self.assertEqual(taxonomy.insect_class('Eupholidopteraschmidti'), 'katydid')
        self.assertEqual(taxonomy.insect_class('Pholidopteragriseoaptera'), 'katydid')
        self.assertEqual(taxonomy.insect_class('Platypleurasp10'), 'cicada')
        self.assertEqual(taxonomy.insect_class('Platycleisalbopunctata'), 'katydid')
        self.assertEqual(taxonomy.insect_class('Gomphocerippusrufus'), 'grasshopper')

    def test_unknown_fails_loudly(self):
        with self.assertRaises(KeyError):
            taxonomy.insect_class('Formicarufa')
        with self.assertRaises(KeyError):
            taxonomy.esc50_class('not_a_category')

    def test_esc50_mapping_covers_all_50(self):
        cats = set(taxonomy.ESC50_MAP) | set(taxonomy.ESC50_OTHER)
        self.assertEqual(len(cats), 50)
        self.assertFalse(set(taxonomy.ESC50_MAP) & set(taxonomy.ESC50_OTHER))
        self.assertEqual(taxonomy.esc50_class('crickets'), 'cricket')
        self.assertEqual(taxonomy.esc50_class('hen'), 'livestock')

    def test_every_class_has_display_name(self):
        classes = {c for c in taxonomy.INSECT_GENERA} | set(taxonomy.ESC50_MAP.values()) \
            | set(taxonomy.INAT_MAP.values()) | {'other_background'}
        self.assertFalse(classes - set(taxonomy.DISPLAY))

    def test_no_ant_class(self):
        self.assertNotIn('ant', taxonomy.DISPLAY)


def row(source, split, label='cricket', groups=(), observer=None):
    r = {'source_id': source, 'split': split, 'label': label, 'group_ids': list(groups)}
    if observer:
        r['observer'] = observer
    return r


class SplitTest(unittest.TestCase):
    def test_detects_source_in_two_splits(self):
        rows = [row('a', 'train'), row('a', 'test'), row('b', 'validation')]
        self.assertIn('a', splits.leaks(rows))
        with self.assertRaises(AssertionError):
            splits.assert_disjoint(rows)

    def test_detects_group_in_two_splits(self):
        rows = [row('a', 'train', groups=['obs:1']), row('b', 'test', groups=['obs:1'])]
        with self.assertRaises(AssertionError):
            splits.assert_disjoint(rows)

    def test_clips_of_one_file_share_split(self):
        rows = [row('a', 'train'), row('a', 'train')]
        splits.assert_disjoint(rows)

    def test_observer_assignment_never_spans(self):
        rows = []
        for i in range(200):
            label = 'raccoon' if i % 2 else 'coyote'
            obs = f'user{i % 37}'
            rows.append(row(f'inat:{i}', None, label, [f'observer:{obs}'], obs))
        splits.assign_observer_splits(rows, seed=0)
        splits.assert_disjoint(rows)
        per = {}
        for r in rows:
            per.setdefault(r['observer'], set()).add(r['split'])
        self.assertTrue(all(len(v) == 1 for v in per.values()))
        counts = splits.source_counts(rows)
        for label in ('raccoon', 'coyote'):
            self.assertTrue(all(counts[label][s] > 0 for s in splits.SPLITS))

    def test_insectset_link_leak_is_repaired(self):
        import csv
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'a.csv'
            with open(p, 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['file_name', 'species', 'subset', 'unique_file', 'link', 'contributor'])
                w.writerow(['x1.wav', 'Grylluscampestris', 'train', 'x1', 'L1', 'c'])
                w.writerow(['x2.wav', 'Grylluscampestris', 'test', 'x2', 'L1', 'c'])
                w.writerow(['y.wav', 'Grylluscampestris', 'train', 'y', 'L2', 'c'])
            rows = splits.insectset66_rows(p, d)
        splits.assert_disjoint(rows)
        self.assertEqual([r['split'] for r in rows], ['test', 'test', 'train'])

    def test_esc50_cross_fold_source_is_repaired(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'esc50.csv'
            p.write_text('filename,fold,target,category,esc10,src_file,take\n'
                         '4-1-A-6.wav,4,6,hen,False,1,A\n5-1-A-1.wav,5,1,rooster,True,1,A\n'
                         '1-2-A-0.wav,1,0,dog,True,2,A\n')
            rows = splits.esc50_rows(p, d)
        splits.assert_disjoint(rows)
        self.assertEqual([r['split'] for r in rows], ['test', 'test', 'train'])

    def test_supported_classes(self):
        rows = [row(f's{i}', s, 'cricket') for i, s in enumerate(['train'] * 10 + ['validation'] * 3 + ['test'] * 3)]
        rows += [row('r1', 'train', 'rodent'), row('r2', 'test', 'rodent')]
        self.assertEqual(splits.supported_classes(rows), ['cricket'])


class ComponentMergeTest(unittest.TestCase):
    def test_chain_of_keys_lands_in_most_held_out_split(self):
        rows = [row('a', 'train', groups=['obs:1']), row('b', 'validation', groups=['obs:1', 'dup:7']),
                row('c', 'test', groups=['dup:7']), row('d', 'train')]
        moved = splits.merge_components(rows)
        self.assertEqual([r['split'] for r in rows], ['test', 'test', 'test', 'train'])
        self.assertEqual(moved, 2)
        splits.assert_disjoint(rows)

    def test_exact_duplicates_dropped_within_split(self):
        rows = [row('a', 'train', groups=['exact:1']), row('b', 'train', groups=['exact:1']),
                row('c', 'train')]
        kept, dropped = splits.drop_exact_duplicates(rows)
        self.assertEqual([r['source_id'] for r in kept], ['a', 'c'])
        self.assertEqual(dropped, ['b'])


class ContentDuplicateTest(unittest.TestCase):
    """The cheap fingerprint finds a shifted, re-levelled copy and ignores unrelated audio."""

    def setUp(self):
        import dedup
        self.dedup = dedup
        rng = np.random.default_rng(11)
        t = np.arange(16000 * 8) / 16000
        self.x = (0.3 * np.sin(2 * np.pi * (500 + 300 * np.sin(2 * np.pi * 0.7 * t)) * t)
                  * (rng.random(len(t)) > 0.3) + 0.05 * rng.standard_normal(len(t))).astype(np.float32)
        self.y = (0.2 * rng.standard_normal(len(t))).astype(np.float32)

    def feats(self, sig):
        E = self.dedup.band_energy(sig)
        fp, ok = self.dedup.subfingerprints(E)
        return E, fp[ok], np.flatnonzero(ok).astype(np.int32)

    def test_shifted_copy_found_unrelated_not(self):
        shift = 16000  # 1 s
        copy = 0.5 * self.x[shift:]
        fa, fb, fc = self.feats(self.x), self.feats(copy), self.feats(self.y)
        fps = np.concatenate([fa[1], fb[1], fc[1]])
        ids = np.concatenate([np.full(len(fa[1]), 0), np.full(len(fb[1]), 1), np.full(len(fc[1]), 2)]).astype(np.int32)
        idx = np.concatenate([fa[2], fb[2], fc[2]])
        votes = self.dedup.vote_pairs(fps, ids, idx)
        pair = max((v for k, v in votes.items() if k[:2] == (0, 1)), default=0)
        noise = max((v for k, v in votes.items() if 2 in k[:2]), default=0)
        self.assertGreaterEqual(pair, self.dedup.MIN_VOTES)
        self.assertLess(noise, self.dedup.MIN_VOTES)
        lag = int(round(shift / self.dedup.HOP))
        corr, overlap = self.dedup.aligned_corr(fa[0], fb[0], lag)
        self.assertGreater(corr, self.dedup.CONFIRM_CORR)
        self.assertGreater(overlap, 5)


class ShortExcerptTest(ContentDuplicateTest):
    """Codex P2: a rescaled 2 s excerpt of an 8 s recording must be confirmed as a duplicate,
    because the manifest accepts recordings from 1 s."""

    def test_two_second_excerpt_confirmed(self):
        start, n = 3 * 16000, 2 * 16000
        excerpt = 0.3 * self.x[start:start + n]
        fa, fb = self.feats(self.x), self.feats(excerpt)
        fps = np.concatenate([fa[1], fb[1]])
        ids = np.concatenate([np.zeros(len(fa[1]), np.int32), np.ones(len(fb[1]), np.int32)])
        votes = self.dedup.vote_pairs(fps, ids, np.concatenate([fa[2], fb[2]]))
        (a, b, lagbin), v = max(votes.items(), key=lambda kv: kv[1])
        self.assertGreaterEqual(v, self.dedup.MIN_VOTES)
        corr, overlap = max((self.dedup.aligned_corr(fa[0], fb[0], lagbin * 4 + d) for d in range(-4, 5)),
                            key=lambda t: t[0])
        self.assertTrue(self.dedup.confirmed(corr, overlap), (corr, overlap))

    def test_min_overlap_covers_shortest_accepted_recording(self):
        import build_manifest
        self.assertLessEqual(self.dedup.MIN_OVERLAP_S, self.dedup.frame_overlap_s(build_manifest.MIN_SECONDS))


class BootstrapGroupingTest(unittest.TestCase):
    """Codex P2: edits of one recording must be resampled together."""

    def test_groups_follow_source_ids(self):
        import evaluate_app as ea
        files = np.array(['s:a', 's:a', 's:b', 's:c'])
        g = ea.source_groups(files, np.array([0, 1, 1, 2, 3]))
        self.assertEqual(len(set(g)), 3)
        self.assertEqual(g[0], g[1])
        self.assertEqual(g[1], g[2])

    def test_bootstrap_resamples_whole_groups(self):
        import evaluate_app as ea
        y = np.array([0, 0, 1, 1])
        p = np.array([[0.9, 0.1], [0.8, 0.2], [0.3, 0.7], [0.6, 0.4]])
        seen = []
        real = ea.full_metrics

        def spy(yy, pp, classes, thr, never):
            seen.append([int(round(v * 10)) for v in pp[:, 0]])
            return real(yy, pp, classes, thr, never)
        ea.full_metrics = spy
        try:
            ea.bootstrap(y, p, ['x', 'y'], 0.5, [], n=50, groups=np.array([0, 0, 1, 1]))
        finally:
            ea.full_metrics = real
        for draw in seen:
            self.assertEqual(draw.count(9), draw.count(8))  # rows of group 0 always together
            self.assertEqual(draw.count(3), draw.count(6))


class ComparisonPoolTest(unittest.TestCase):
    def test_duplicate_of_m2_training_audio_is_excluded(self):
        import compare_val
        rows = [row('esc50:14262', 'train', 'other_background', ['dup:3']),
                row('esc50:198841', 'validation', 'other_background', ['dup:3']),
                row('esc50:5', 'validation', 'other_background', ['dup:9']),
                row('inat:7', 'validation', 'crow', [])]
        for r in rows:
            r['dataset'] = 'esc50'
        pool = compare_val.excluded_pool(rows, {'esc50:14262'}, [('inat:7', 'esc50:14262')])
        self.assertEqual([r['source_id'] for r in pool], ['esc50:5'])


class CommittedManifestTest(unittest.TestCase):
    """Fails if the committed split manifest has any source id or group in two splits."""

    @unittest.skipUnless(MANIFEST.exists(), 'split manifest not built yet')
    def test_committed_manifest_is_leak_free(self):
        rows = json.loads(MANIFEST.read_text())['rows']
        self.assertGreater(len(rows), 0)
        splits.assert_disjoint(rows)

    @unittest.skipUnless(MANIFEST.exists(), 'split manifest not built yet')
    def test_recordist_overlap_is_reported_not_hidden(self):
        """Disjointness above covers source ids, observation links, iNaturalist observers,
        LibriSpeech speakers, content duplicates and the people found in two datasets. It does
        NOT cover recordists inside InsectSet66's predefined subsets. This test keeps that gap
        visible: the manifest and the model card must state how many recordists span splits."""
        import build_manifest
        man = json.loads(MANIFEST.read_text())
        spans = build_manifest.recordist_spans(man['rows'])
        self.assertEqual(man['known_limits']['recordists_spanning_splits'], len(spans))
        card = (HERE / 'README.md').read_text()
        self.assertIn(f"{len(spans)} recordists", card)

    @unittest.skipUnless(MANIFEST.exists() and DUPS.exists(), 'dedup summary not built yet')
    def test_content_duplicates_never_span_splits(self):
        split_of = {r['source_id']: r['split'] for r in json.loads(MANIFEST.read_text())['rows']}
        dups = json.loads(DUPS.read_text())
        groups = dups['exact_groups'] + [[p['a'], p['b']] for p in dups['fingerprint_pairs']]
        self.assertGreater(len(groups), 0)
        for g in groups:
            present = {split_of[s] for s in g if s in split_of}
            self.assertLessEqual(len(present), 1, g)
        for g in dups['exact_groups']:
            self.assertLessEqual(sum(s in split_of for s in g), 1, g)


if __name__ == '__main__':
    unittest.main()
