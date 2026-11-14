"""Acceptance rule logic. Run from this directory with unittest."""
import unittest

import accept


def rob(cricket, cicada, animal, b5=(0.9, 0.9)):
    conds = {'clean': None, 'B+N5': None, 'N5': None}
    out = {}
    for k in conds:
        c = b5 if k == 'B+N5' else (cricket, cicada)
        out[k] = {'cricket': {'correct': c[0]}, 'cicada': {'correct': c[1]},
                  'non_animal': {'named_as_animal_count': animal}}
    return {'conditions': out}


def ev(sel, cov):
    return {'test_app_headline': {'selective_accuracy': sel, 'coverage': cov}}


class AcceptTest(unittest.TestCase):
    def test_pending_when_bench_not_run(self):
        d = accept.decide(ev(0.955, 0.75), rob(0.9, 0.8, 1), rob(0.8, 0.5, 2, (0.85, 0.4)))
        self.assertEqual(d['decision'], 'passes rules 1 to 3, rule 4 pending')
        self.assertEqual(d['rules']['4_over_the_air_bench']['status'], 'NOT RUN')

    def test_reject_on_any_failure(self):
        worse_clean = accept.decide(ev(0.94, 0.75), rob(0.9, 0.8, 1), rob(0.8, 0.5, 2, (0.85, 0.4)))
        self.assertEqual(worse_clean['decision'], 'reject')
        more_names = accept.decide(ev(0.955, 0.75), rob(0.9, 0.8, 2), rob(0.8, 0.5, 2, (0.85, 0.4)))
        self.assertEqual(more_names['decision'], 'reject')
        b5_drop = accept.decide(ev(0.955, 0.75), rob(0.9, 0.8, 1, (0.84, 0.9)), rob(0.8, 0.5, 2, (0.85, 0.4)))
        self.assertEqual(b5_drop['decision'], 'reject')


class AllAbstainTest(unittest.TestCase):
    def test_always_abstaining_candidate_is_rejected_not_a_crash(self):
        # A calibration that cannot reach the precision target gives threshold None: the
        # candidate answers nothing, so selective accuracy is undefined (null) and coverage 0.
        d = accept.decide(ev(None, 0.0), rob(0.0, 0.0, 0, (0.0, 0.0)), rob(0.8, 0.5, 2, (0.85, 0.4)))
        self.assertEqual(d['decision'], 'reject')
        self.assertFalse(d['rules']['1_clean_selective_accuracy']['pass'])


def bench(cricket=('cricket', False), cicada=('cicada', False)):
    clips = {}
    for k, (top, abst) in (('cricket', cricket), ('cicada', cicada)):
        clips[k] = {'expected': k, 'abstained': abst, 'top_label': top, 'probability': 0.9}
    return {'schema': accept.BENCH_SCHEMA, 'clips': clips}


class BenchRuleTest(unittest.TestCase):
    """Codex P2: rule 4 must require each clip to be named as its own class."""

    def args(self, b):
        return ev(0.955, 0.75), rob(0.9, 0.8, 1), rob(0.8, 0.5, 2, (0.85, 0.4)), b

    def test_correct_names_accept(self):
        self.assertEqual(accept.decide(*self.args(bench()))['decision'], 'accept')

    def test_wrong_class_or_abstention_rejects(self):
        for b in (bench(cricket=('katydid', False), cicada=('katydid', False)),
                  bench(cicada=('cicada', True)), bench(cricket=(None, True))):
            d = accept.decide(*self.args(b))
            self.assertIs(d['rules']['4_over_the_air_bench']['pass'], False)
            self.assertEqual(d['decision'], 'reject')

    def test_malformed_or_missing_bench_is_not_run(self):
        bad = [{}, {'schema': 'other', 'clips': bench()['clips']},
               {'schema': accept.BENCH_SCHEMA, 'clips': {'cricket': bench()['clips']['cricket']}},
               {'schema': accept.BENCH_SCHEMA, 'clips': {'cricket': {'expected': 'cicada', 'abstained': False,
                                                                     'top_label': 'cicada', 'probability': 0.9},
                                                         'cicada': bench()['clips']['cicada']}},
               {'schema': accept.BENCH_SCHEMA, 'clips': {k: dict(v, abstained='no') for k, v in bench()['clips'].items()}}]
        for b in bad:
            d = accept.decide(*self.args(b))
            self.assertIsNone(d['rules']['4_over_the_air_bench']['pass'], b)
            self.assertEqual(d['rules']['4_over_the_air_bench']['status'], 'NOT RUN')
            self.assertEqual(d['decision'], 'passes rules 1 to 3, rule 4 pending')
        self.assertIsNone(accept.load_bench('/nonexistent/bench.json')[0])


if __name__ == '__main__':
    unittest.main()
