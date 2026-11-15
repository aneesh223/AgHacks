"""Outdoor robustness suite, as pre-registered in ROBUSTNESS.md (SYNTHETIC channel simulation).

python robustness.py --name m3   writes results/robustness_<name>.json
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from scipy.signal import fftconvolve

import augment
import evaluate as ev
import evaluate_app as ea
import frontend as fe
import model as mdl
import paths
import taxonomy
import train as tr

HERE = Path(__file__).parent
SR = fe.SR
SNRS = [20, 10, 5, 0]
NOISE_SEED, REVERB_SEED = 4100, 4200  # DESIGN
BAND = (300.0, 8000.0)  # DESIGN
LEVEL_DB, FULL_LEVEL_DB = -20.0, -12.0  # DESIGN
RT60, WET_DB = 0.4, -6.0  # DESIGN
NOISE_TYPES = {
    'wind': lambda r: r['dataset'] == 'esc50' and r.get('esc50_category') == 'wind',
    'engine_traffic': lambda r: r['dataset'] == 'esc50' and r.get('esc50_category') in ('engine', 'train', 'airplane', 'helicopter'),
    'babble': lambda r: r['dataset'] == 'librispeech',
    'footsteps': lambda r: r['dataset'] == 'esc50' and r.get('esc50_category') == 'footsteps',
}


def named_mask(p, thr, never):
    """Windows the app rule answers: top probability at or over the threshold and not a
    never-name class. A threshold of None (calibration could not reach the precision target)
    means always abstain, so nothing is named."""
    return ea.answered_mask(p, thr, sorted(never))


def conditions():
    out = [('clean', {}), ('B', {'band': True}), ('L', {'level': LEVEL_DB}), ('R', {'reverb': True})]
    out += [(f'N{s}', {'snr': s}) for s in SNRS]
    out += [(f'B+N{s}', {'band': True, 'snr': s}) for s in SNRS]
    out += [(f'full{s}', {'band': True, 'reverb': True, 'level': FULL_LEVEL_DB, 'snr': s}) for s in SNRS]
    return out


def impulse_response():
    rng = np.random.default_rng(REVERB_SEED)
    n = int(RT60 * SR)
    t = np.arange(n) / SR
    tail = rng.standard_normal(n) * np.exp(-6.91 * t / RT60)
    tail[0] = 0.0
    tail *= np.sqrt(10 ** (WET_DB / 10) / np.sum(tail ** 2))
    h = tail
    h[0] = 1.0
    return h


def band_limit(x):
    return augment.band_limit(torch.tensor(x[None], dtype=torch.float32), SR, torch.tensor([BAND[0]]),
                              torch.tensor([BAND[1]]))[0].numpy()


class NoisePools:
    def __init__(self, test_rows):
        self.pools = {k: tr.Pool([r for r in test_rows if f(r)]) for k, f in NOISE_TYPES.items()}

    def crop(self, kind, rng, exclude):
        pool = self.pools[kind]
        choices = [i for i, r in enumerate(pool.rows) if r['source_id'] != exclude]
        if kind == 'babble':
            parts, used = [], set()
            while len(parts) < 4:
                i = choices[rng.integers(len(choices))]
                spk = pool.rows[i]['group_ids'][0]
                if spk in used:
                    continue
                used.add(spk)
                p = pool.random_crop(i, rng)
                parts.append(p / max(1e-6, float(np.sqrt(np.mean(p * p)))))
            return np.sum(parts, 0).astype(np.float32)
        return pool.random_crop(choices[rng.integers(len(choices))], rng)


def make_mix(cond, test_pool, noise, h, idx_counter):
    rng = np.random.default_rng(NOISE_SEED + idx_counter)
    kinds = list(NOISE_TYPES)
    state = {'k': 0}

    def mix(i, ws):
        out = []
        sid = test_pool.rows[i]['source_id']
        for w in ws:
            x = np.asarray(w, np.float64)
            if cond.get('band'):
                x = band_limit(x)
            if cond.get('reverb'):
                x = fftconvolve(x, h)[:len(x)]
            if 'level' in cond:
                x = x * 10 ** (cond['level'] / 20)
            if 'snr' in cond:
                kind = kinds[state['k'] % len(kinds)]
                state['k'] += 1
                nz = noise.crop(kind, rng, sid)
                m, _ = augment.mix_without_clipping(torch.tensor(x[None], dtype=torch.float32),
                                                    torch.tensor(nz[None]), torch.tensor([float(cond['snr'])]))
                x = m[0].numpy()
            else:
                peak = np.abs(x).max()
                if peak > 0.999:
                    x = x * 0.999 / peak
            out.append(x.astype(np.float32))
        return out
    return mix


def shares(y, named, pred, mask):
    n = int(mask.sum())
    if n == 0:
        return None
    correct = named & (pred == y) & mask
    wrong = named & (pred != y) & mask
    return {'n_windows': n, 'correct': round(float(correct.sum() / n), 4),
            'wrong': round(float(wrong.sum() / n), 4), 'no_call': round(float((mask & ~named).sum() / n), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='m3')
    ap.add_argument('--stage', default='m3')
    ap.add_argument('--only', default='', help='comma separated condition names (default: all 16)')
    ap.add_argument('--out', default=None, help='results file name (default robustness_<name>.json)')
    args = ap.parse_args()
    only = set(filter(None, args.only.split(',')))
    saved = {}
    torch.set_num_threads(4)
    run = paths.runs_dir() / args.name
    ck = torch.load(run / 'best.pt', map_location='cpu')
    cal = json.loads((run / 'calibration.json').read_text())
    classes = ck['classes']
    rows = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())['rows']
    test_rows = [r for r in rows if r['split'] == 'test']
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    net = mdl.build(len(classes), pretrained=False)
    net.load_state_dict(ck['state_dict'])
    net.to(device).eval()
    front = fe.TorchFrontend(device)
    test = tr.Pool(test_rows)
    noise = NoisePools(test_rows)
    h = impulse_response()
    T, thr = cal['temperature'], cal['abstain_threshold']
    never = {classes.index(c) for c in cal['never_name']}
    fg = {i for i, c in enumerate(classes) if c not in taxonomy.BACKGROUND}
    named_classes = fg - never
    res = {'label': 'SYNTHETIC channel simulation on the M3 test split, scored with the frozen app rule; '
                    'COMPUTED on a Mac; not a phone or field result',
           'model': args.name, 'temperature': T, 'threshold': thr, 'never_name': cal['never_name'],
           'noise_files': {k: len(p.rows) for k, p in noise.pools.items()}, 'conditions': {}}
    for ci, (name, cond) in enumerate(conditions()):
        if only and name not in only:
            continue  # the condition index ci still seeds the noise, so draws match a full run
        mix = make_mix(cond, test, noise, h, ci) if cond else None
        lg, ws, y, ids = ea.app_logits(net, front, device, test, classes, mix=mix)
        sid_w = np.asarray(ids)[ws]
        p = ev.softmax(lg / T)
        yw, pred = y[ws], p.argmax(1)
        named = named_mask(p, thr, never)
        out = {}
        for c in ('cricket', 'cicada'):
            out[c] = shares(yw, named, pred, yw == classes.index(c))
        out['all_named_classes'] = shares(yw, named, pred, np.isin(yw, list(named_classes)))
        bg = ~np.isin(yw, list(fg))
        animal = named & np.isin(pred, list(fg)) & bg
        out['non_animal'] = {'n_windows': int(bg.sum()), 'named_as_animal': round(float(animal.sum() / bg.sum()), 4),
                             'named_as_animal_count': int(animal.sum()),
                             'as': dict(Counter(classes[k] for k in pred[animal]))}
        res['conditions'][name] = out
        saved[name] = {'y': yw, 'named': named, 'pred': pred, 'source': np.asarray(sid_w)}
        print(name, {k: (v['correct'] if 'correct' in (v or {}) else v.get('named_as_animal')) for k, v in out.items()},
              flush=True)
    (HERE / 'results' / (args.out or f'robustness_{args.name}.json')).write_text(json.dumps(res, indent=1) + '\n')
    np.savez(run / f"robust_windows_{args.out or args.name}.npz", classes=np.array(classes),
             **{f'{k}__{f}': v[f] for k, v in saved.items() for f in v})


if __name__ == '__main__':
    main()
