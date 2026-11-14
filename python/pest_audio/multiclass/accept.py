"""Apply the acceptance rule pre-registered in ROBUSTNESS.md to a candidate versus m3.

python accept.py --candidate m4 [--bench results/bench_overair.json]
writes results/acceptance_<candidate>.json
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
M3_SELECTIVE, M3_COVERAGE = 0.9588, 0.7662  # COMPUTED, results/m3_eval.json


BENCH_SCHEMA = 'openrover.overair_bench/v1'
BENCH_CLASSES = ('cricket', 'cicada')
NOT_RUN_REASON = ('the Jabra speaker and Anker microphone are disconnected (laptop undocked) and the '
                  'owner muted the built-in speakers on purpose; unmuting needs his consent')


def validate_bench(b):
    """Bench schema: {"schema": BENCH_SCHEMA, "clips": {cls: {"expected": cls, "abstained": bool,
    "top_label": str or null, "probability": number}}} for cricket and cicada. Returns an error
    string, or None when valid."""
    if not isinstance(b, dict) or b.get('schema') != BENCH_SCHEMA or not isinstance(b.get('clips'), dict):
        return 'bench file does not carry schema ' + BENCH_SCHEMA
    for cls in BENCH_CLASSES:
        c = b['clips'].get(cls)
        if not isinstance(c, dict):
            return f'bench clip {cls} missing'
        if c.get('expected') != cls:
            return f'bench clip {cls} has expected {c.get("expected")!r}'
        if not isinstance(c.get('abstained'), bool):
            return f'bench clip {cls} abstained is not a boolean'
        if not (c.get('top_label') is None or isinstance(c.get('top_label'), str)):
            return f'bench clip {cls} top_label is not a string or null'
        if not isinstance(c.get('probability'), (int, float)) or isinstance(c.get('probability'), bool):
            return f'bench clip {cls} probability is not a number'
    return None


def load_bench(path):
    """(bench, reason): a missing or unreadable file is never a pass."""
    try:
        return json.loads(Path(path).read_text()), None
    except (OSError, ValueError) as e:
        return None, f'bench file unreadable: {e}'


def correct_sum(d, cls):
    return sum(v[cls]['correct'] for k, v in d['conditions'].items() if k != 'clean')


def animal_names(d):
    return sum(v['non_animal']['named_as_animal_count'] for v in d['conditions'].values())


def decide(cand_eval, cand_rob, m3_rob, bench=None, bench_reason=None):
    h = cand_eval['test_app_headline']
    rules = {
        '1_clean_selective_accuracy': {'candidate': h['selective_accuracy'], 'needs_at_least': round(M3_SELECTIVE - 0.01, 4)},
        '1_clean_coverage': {'candidate': h['coverage'], 'needs_at_least': round(M3_COVERAGE - 0.03, 4)},
        '2_non_animal_animal_names': {'candidate': animal_names(cand_rob), 'm3': animal_names(m3_rob)},
    }
    # Undefined selective accuracy (an always abstaining candidate) fails the rule.
    rules['1_clean_selective_accuracy']['pass'] = (h['selective_accuracy'] is not None
                                                   and h['selective_accuracy'] >= M3_SELECTIVE - 0.01)
    rules['1_clean_coverage']['pass'] = h['coverage'] >= M3_COVERAGE - 0.03
    rules['2_non_animal_animal_names']['pass'] = animal_names(cand_rob) < animal_names(m3_rob)
    for cls in ('cricket', 'cicada'):
        c, m = correct_sum(cand_rob, cls), correct_sum(m3_rob, cls)
        b5c, b5m = cand_rob['conditions']['B+N5'][cls]['correct'], m3_rob['conditions']['B+N5'][cls]['correct']
        rules[f'3_{cls}_stress'] = {'candidate_sum_correct': round(c, 4), 'm3_sum_correct': round(m, 4),
                                    'candidate_B+N5': b5c, 'm3_B+N5': b5m, 'pass': c > m and b5c >= b5m}
    error = validate_bench(bench) if bench is not None else (bench_reason or NOT_RUN_REASON)
    if error is None:
        named = {cls: (not c['abstained']) and c['top_label'] == cls for cls, c in bench['clips'].items()
                 if cls in BENCH_CLASSES}
        rules['4_over_the_air_bench'] = {'status': 'RUN', 'named_as_expected': named, 'detail': bench,
                                         'pass': all(named.values())}
    else:
        rules['4_over_the_air_bench'] = {'pass': None, 'status': 'NOT RUN', 'reason': error}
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
    bench = load_bench(args.bench) if args.bench else (None, None)
    out = decide(json.loads((r / f'{args.candidate}_eval.json').read_text()),
                 json.loads((r / f'robustness_{args.candidate}.json').read_text()),
                 json.loads((r / 'robustness_m3.json').read_text()), *bench)
    (r / f'acceptance_{args.candidate}.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
