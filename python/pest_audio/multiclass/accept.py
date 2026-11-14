"""Apply the acceptance rule pre-registered in ROBUSTNESS.md to a candidate versus m3.

python accept.py --candidate m4 [--bench results/bench_overair.json]
writes results/acceptance_<candidate>.json
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
M3_SELECTIVE, M3_COVERAGE = 0.9588, 0.7662  # COMPUTED, results/m3_eval.json


def correct_sum(d, cls):
    return sum(v[cls]['correct'] for k, v in d['conditions'].items() if k != 'clean')


def animal_names(d):
    return sum(v['non_animal']['named_as_animal_count'] for v in d['conditions'].values())


def decide(cand_eval, cand_rob, m3_rob, bench=None):
    h = cand_eval['test_app_headline']
    rules = {
        '1_clean_selective_accuracy': {'candidate': h['selective_accuracy'], 'needs_at_least': round(M3_SELECTIVE - 0.01, 4)},
        '1_clean_coverage': {'candidate': h['coverage'], 'needs_at_least': round(M3_COVERAGE - 0.03, 4)},
        '2_non_animal_animal_names': {'candidate': animal_names(cand_rob), 'm3': animal_names(m3_rob)},
    }
    rules['1_clean_selective_accuracy']['pass'] = h['selective_accuracy'] >= M3_SELECTIVE - 0.01
    rules['1_clean_coverage']['pass'] = h['coverage'] >= M3_COVERAGE - 0.03
    rules['2_non_animal_animal_names']['pass'] = animal_names(cand_rob) < animal_names(m3_rob)
    for cls in ('cricket', 'cicada'):
        c, m = correct_sum(cand_rob, cls), correct_sum(m3_rob, cls)
        b5c, b5m = cand_rob['conditions']['B+N5'][cls]['correct'], m3_rob['conditions']['B+N5'][cls]['correct']
        rules[f'3_{cls}_stress'] = {'candidate_sum_correct': round(c, 4), 'm3_sum_correct': round(m, 4),
                                    'candidate_B+N5': b5c, 'm3_B+N5': b5m, 'pass': c > m and b5c >= b5m}
    if bench is not None:
        ok = all(bench[m]['candidate']['named'] for m in ('cricket', 'cicada'))
        rules['4_over_the_air_bench'] = {'detail': bench, 'pass': ok}
    else:
        rules['4_over_the_air_bench'] = {
            'pass': None, 'status': 'NOT RUN',
            'reason': 'the Jabra speaker and Anker microphone are disconnected (laptop undocked) and the '
                      'owner muted the built-in speakers on purpose; unmuting needs his consent'}
    if any(r['pass'] is False for r in rules.values()):
        decision = 'reject'
    elif rules['4_over_the_air_bench']['pass'] is None:
        decision = 'passes rules 1 to 3, rule 4 pending'
    else:
        decision = 'accept'
    return {'label': 'COMPUTED; rule pre-registered in ROBUSTNESS.md', 'rules': rules, 'decision': decision}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidate', default='m4')
    ap.add_argument('--bench', default=None)
    args = ap.parse_args()
    r = HERE / 'results'
    out = decide(json.loads((r / f'{args.candidate}_eval.json').read_text()),
                 json.loads((r / f'robustness_{args.candidate}.json').read_text()),
                 json.loads((r / 'robustness_m3.json').read_text()),
                 json.loads(Path(args.bench).read_text()) if args.bench else None)
    (r / f'acceptance_{args.candidate}.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
