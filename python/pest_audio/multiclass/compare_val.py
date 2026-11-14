"""Pre-registered M3 versus M2 decision on validation only (DESIGN, fixed before M3 finished).

Units: M3 validation app windows from real sources (no SYNTHETIC negatives) sharing no source
id, duplicate group or person group with M2's training split (Codex fix: identical ids alone
let a duplicate of M2 training audio into the pool). Metric: macro F1 of the argmax. M3 replaces M2 unless its macro
F1 is lower by more than 0.02 and the source-bootstrap 95 percent intervals do not overlap.
python compare_val.py   writes results/m3_vs_m2_validation.json
"""
import json
from pathlib import Path

import numpy as np
import torch

import evaluate_app as ea
import frontend as fe
import model as mdl
import paths
import train as tr

HERE = Path(__file__).parent
MARGIN = 0.02  # DESIGN


def later_pairs():
    """Duplicate pairs from the post-training scan (dedup_v2.json), when present."""
    p = paths.runs_dir() / 'dedup_v2.json'
    if not p.exists():
        return []
    d = json.loads(p.read_text())
    return [(x['a'], x['b']) for x in d['fingerprint_pairs'] + d['secondary_pairs']] + \
        [(g[i], g[j]) for g in d['exact_groups'] for i in range(len(g)) for j in range(i + 1, len(g))]


def excluded_pool(rows, m2_train, pairs=()):
    """Validation rows (real audio) sharing no source id, duplicate group, exact group or person
    group with any M2 training source, and no later-found duplicate pair with one."""
    tainted = set()
    for r in rows:
        if r['source_id'] in m2_train:
            tainted.update(g for g in r.get('group_ids', ()) if g.split(':')[0] in ('dup', 'exact', 'person'))
    near = {a for a, b in pairs if b in m2_train} | {b for a, b in pairs if a in m2_train}
    return [r for r in rows if r['split'] == 'validation' and r['dataset'] != 'synthetic'
            and r['source_id'] not in m2_train and r['source_id'] not in near
            and not tainted & set(r.get('group_ids', ()))]


def run(name, pool, device):
    ck = torch.load(paths.runs_dir() / name / 'best.pt', map_location='cpu')
    net = mdl.build(len(ck['classes']), pretrained=False)
    net.load_state_dict(ck['state_dict'])
    net.to(device).eval()
    lg, ws, y, _ = ea.app_logits(net, fe.TorchFrontend(device), device, pool, ck['classes'])
    return ck['classes'], lg, ws, y


def main():
    torch.set_num_threads(4)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    m2_train = {r['source_id'] for r in json.loads((paths.runs_dir() / 'manifest_m2.json').read_text())['rows']
                if r['split'] == 'train'}
    rows = excluded_pool(json.loads((paths.runs_dir() / 'manifest_m3.json').read_text())['rows'], m2_train,
                         later_pairs())
    pool = tr.Pool(rows)
    out = {'label': 'COMPUTED on M3 validation app windows, real sources not in M2 training; validation only',
           'n_sources': len(rows), 'margin': MARGIN}
    for name in ('m2', 'm3'):
        classes, lg, ws, y = run(name, pool, device)
        pred = lg.argmax(1)
        m = ea.full_metrics(y[ws], np.eye(len(classes))[pred], classes, None, [])
        ci = ea.bootstrap(y[ws], np.eye(len(classes))[pred], classes, None, [],
                          groups=ea.source_groups([r['source_id'] for r in rows], ws))
        out[name] = {'macro_f1': m['macro_f1'], 'accuracy': m['accuracy'],
                     'balanced_accuracy': m['balanced_accuracy'], 'macro_f1_95': ci['macro_f1'],
                     'n_windows': int(len(ws))}
    a, b = out['m3'], out['m2']
    worse = a['macro_f1'] < b['macro_f1'] - MARGIN and a['macro_f1_95'][1] < b['macro_f1_95'][0]
    out['decision'] = 'keep M2' if worse else 'ship M3'
    (HERE / 'results/m3_vs_m2_validation.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
