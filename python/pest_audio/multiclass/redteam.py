"""Red team: fresh-seed SYNTHETIC non-animal probes through the full app pipeline.

Seed 7199 (synth.SEEDS['redteam']), never used for training or rule selection. For each
kind in synth.KINDS, PER_CELL probes at each peak level in LEVELS_DB (DESIGN), 5 s at
32 kHz, classified with reference.classify and the frozen rule of the run. A probe is a
false name when the app answers (does not abstain); a false animal name when the answered
class is not a background class.

python redteam.py --name m3   writes results/<name>_redteam.json
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch

import model as mdl
import paths
import reference
import synth
import taxonomy

HERE = Path(__file__).parent
LEVELS_DB = [-40.0, -20.0, -6.0]  # DESIGN
PER_CELL = 40  # DESIGN


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='m3')
    ap.add_argument('--tag', default=None)
    args = ap.parse_args()
    tag = args.tag or args.name
    torch.set_num_threads(4)
    run = paths.runs_dir() / args.name
    ck = torch.load(run / 'best.pt', map_location='cpu')
    cal = json.loads((run / 'calibration.json').read_text())
    classes = ck['classes']
    net = mdl.LogitsOnly(mdl.build(len(classes), pretrained=False))
    net.net.load_state_dict(ck['state_dict'])
    net.eval()
    labels = {'classes': [{'label': c} for c in classes], 'calibration': {'temperature': cal['temperature']},
              'abstain': {'threshold': cal['abstain_threshold'], 'never_name': cal.get('never_name', [])}}

    def logits(m):
        with torch.no_grad():
            return net(torch.tensor(m)[None, None]).numpy()[0]

    rng = np.random.default_rng(synth.SEEDS['redteam'])
    table, worst = [], []
    for kind in synth.KINDS:
        for level in LEVELS_DB:
            named, animal, tops = 0, 0, Counter()
            peak_named = 0.0
            for _ in range(PER_CELL):
                x = synth.clip(kind, rng).astype(np.float64)
                x = x / max(1e-12, np.abs(x).max()) * 10 ** (level / 20)
                res = reference.classify(x.astype(np.float32), 32000, logits, labels)
                if not res['abstained']:
                    named += 1
                    top = res['ranked'][0]
                    tops[top['label']] += 1
                    peak_named = max(peak_named, top['probability'])
                    if top['label'] not in taxonomy.BACKGROUND:
                        animal += 1
                        worst.append({'kind': kind, 'level_db': level, 'label': top['label'],
                                      'probability': round(top['probability'], 3)})
            table.append({'kind': kind, 'peak_dbfs': level, 'n': PER_CELL, 'named': named,
                          'named_animal': animal, 'max_named_probability': round(peak_named, 3),
                          'named_as': dict(tops)})
            print(table[-1], flush=True)
    total = len(table) * PER_CELL
    out = {'label': 'SYNTHETIC probes, fresh seed 7199, scored with the frozen rule; COMPUTED rates',
           'run': args.name, 'design': {'levels_db': LEVELS_DB, 'per_cell': PER_CELL, 'kinds': synth.KINDS},
           'totals': {'probes': total, 'named': sum(t['named'] for t in table),
                      'named_animal': sum(t['named_animal'] for t in table)},
           'table': table, 'worst_animal_names': sorted(worst, key=lambda w: -w['probability'])[:20]}
    (HERE / f'results/{tag}_redteam.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['totals']))


if __name__ == '__main__':
    main()
