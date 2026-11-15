"""Apply the m5 acceptance rule pre-registered in the ROBUSTNESS.md addendum.

python accept_m5.py --probes <probes315 json>   writes results/acceptance_m5.json
Paired stress gain: per-window outcomes saved by robustness.py for m3 (--only B+N20,B+N10,B+N5)
and m5 (full suite) on identical windows and noise draws, bootstrapped over recordings.
"""
import argparse
import json
from pathlib import Path

import numpy as np

import paths

HERE = Path(__file__).parent
STRESS = ('B+N20', 'B+N10', 'B+N5')
M3 = {'selective_accuracy': 0.9588, 'coverage': 0.7662, 'macro_f1': 0.7790}  # COMPUTED, results/m3_eval.json
MARGIN = {'selective_accuracy': 0.01, 'coverage': 0.03, 'macro_f1': 0.02}  # DESIGN
M3_PROBE_ANIMAL = 10  # COMPUTED by the independent verifier (315 probes)
SUITE_NONANIMAL_MAX = 160  # DESIGN: m3 139 plus 15 percent
NEVER = {'deer', 'wild_boar'}
BOOT, SEED = 1000, 31  # DESIGN


def window_outcomes(npz, cls):
    """Pooled over the stress conditions: correct flag and recording id per window of cls."""
    classes = list(npz['classes'])
    c = classes.index(cls)
    correct, src = [], []
    for cond in STRESS:
        y, named, pred, s = (npz[f'{cond}__{k}'] for k in ('y', 'named', 'pred', 'source'))
        m = y == c
        correct.append(named[m] & (pred[m] == c))
        src.append(np.char.add(s[m].astype(str), '|' + cond))
    return np.concatenate(correct).astype(float), np.concatenate(src)


def paired_gain(a_correct, b_correct, src, seed=SEED, n=BOOT):
    """Mean(b) minus mean(a) over the same windows, with a bootstrap over recordings (the part
    of the id before the condition tag), percentile 95 percent interval."""
    rec = np.array([s.split('|')[0] for s in src])
    keys, inv = np.unique(rec, return_inverse=True)
    da = np.bincount(inv, a_correct, len(keys))
    db = np.bincount(inv, b_correct, len(keys))
    cnt = np.bincount(inv, None, len(keys))
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n):
        k = rng.integers(0, len(keys), len(keys))
        diffs.append((db[k].sum() - da[k].sum()) / cnt[k].sum())
    return {'m3': round(float(a_correct.mean()), 4), 'candidate': round(float(b_correct.mean()), 4),
            'difference': round(float(b_correct.mean() - a_correct.mean()), 4),
            'interval_95': [round(float(np.percentile(diffs, 2.5)), 4), round(float(np.percentile(diffs, 97.5)), 4)],
            'recordings': int(len(keys)), 'windows': int(len(src))}


def decide(cand_eval, cand_rob, probes_animal, m3_npz, cand_npz, checks_green=None):
    h = cand_eval['test_app_headline']
    rules = {}
    for k in ('selective_accuracy', 'coverage', 'macro_f1'):
        need = round(M3[k] - MARGIN[k], 4)
        rules[f'1_clean_{k}'] = {'candidate': h[k], 'needs_at_least': need, 'pass': h[k] >= need}
    rules['2_probe_animal_names'] = {'candidate': probes_animal, 'm3': M3_PROBE_ANIMAL,
                                     'pass': probes_animal is not None and probes_animal <= M3_PROBE_ANIMAL}
    suite = sum(v['non_animal']['named_as_animal_count'] for v in cand_rob['conditions'].values())
    rules['2_suite_non_animal_names'] = {'candidate': suite, 'at_most': SUITE_NONANIMAL_MAX,
                                         'pass': suite <= SUITE_NONANIMAL_MAX}
    for cls, bound in (('cicada', 0.0), ('cricket', -0.03)):
        a, sa = window_outcomes(m3_npz, cls)
        b, sb = window_outcomes(cand_npz, cls)
        assert (sa == sb).all(), 'windows must be paired'
        g = paired_gain(a, b, sa)
        rules[f'3_{cls}_paired_gain'] = dict(g, lower_bound_must_exceed=bound, pass_=None)
        rules[f'3_{cls}_paired_gain']['pass'] = g['interval_95'][0] > bound
        del rules[f'3_{cls}_paired_gain']['pass_']
    never = set(cand_eval['calibration']['never_name'])
    rules['4_never_name_unchanged'] = {'candidate': sorted(never), 'pass': never == NEVER}
    rules['5_handoff_checks'] = {'pass': checks_green, 'note': 'set after export and checks'}
    if any(r['pass'] is False for r in rules.values()):
        decision = 'reject: m3 stays'
    elif any(r['pass'] is None for r in rules.values()):
        decision = 'rules 1 to 4 pass; hand-off checks pending'
    else:
        decision = 'accept'
    return {'label': 'COMPUTED; rule pre-registered in the ROBUSTNESS.md m5 addendum', 'rules': rules,
            'decision': decision}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidate', default='m5')
    ap.add_argument('--probes', required=True)
    ap.add_argument('--checks-green', action='store_true')
    args = ap.parse_args()
    r = HERE / 'results'
    probes = json.loads(Path(args.probes).read_text())['totals'].get(args.candidate, {}).get('named_animal')
    runs = paths.runs_dir()
    out = decide(json.loads((r / f'{args.candidate}_eval.json').read_text()),
                 json.loads((r / f'robustness_{args.candidate}.json').read_text()), probes,
                 np.load(runs / 'm3' / 'robust_windows_robustness_m3_bn.json.npz', allow_pickle=False),
                 np.load(runs / args.candidate / f'robust_windows_{args.candidate}.npz', allow_pickle=False),
                 True if args.checks_green else None)
    (r / f'acceptance_{args.candidate}.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
