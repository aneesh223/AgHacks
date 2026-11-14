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


if __name__ == '__main__':
    unittest.main()
