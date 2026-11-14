"""Calibrate on validation, freeze an abstain rule on validation, then score the
untouched test split once: clean (COMPUTED) and at fixed SNRs (SYNTHETIC mixtures
with held-out test-split noise sources).

python evaluate.py --stage m1 --name m1
Writes results/<name>_eval.json and runs/<name>/calibration.json.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from scipy.optimize import minimize_scalar

import augment
import frontend as fe
import model as mdl
import paths
import splits
import taxonomy
import train as tr

HERE = Path(__file__).parent
SNRS = [20, 10, 5, 0]  # DESIGN
TARGET_PRECISION = 0.95  # DESIGN (raised from 0.90 after M1 met 0.90 at full coverage): selective accuracy the abstain rule must reach on validation
EVAL_SEED = 777  # DESIGN


def softmax(z):
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def fit_temperature(logits, y):
    def nll(logt):
        p = softmax(logits / np.exp(logt))
        return -np.mean(np.log(p[np.arange(len(y)), y] + 1e-12))
    r = minimize_scalar(nll, bounds=(-3, 3), method='bounded')
    return float(np.exp(r.x)), float(nll(0.0)), float(r.fun)


def ece(probs, y, bins=15):
    conf, pred = probs.max(1), probs.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(np.mean(pred[m] == y[m]) - conf[m].mean())
    return float(e)


def choose_threshold(probs, y, target=TARGET_PRECISION, never=()):
    """Smallest top-probability threshold whose selective accuracy on validation reaches
    target. Returns None when no threshold does (the app then always abstains)."""
    conf, ok = probs.max(1), probs.argmax(1) == y
    allowed = ~np.isin(probs.argmax(1), list(never))
    for t in np.round(np.arange(0.0, 1.0, 0.01), 2):
        keep = (conf >= t) & allowed
        if keep.sum() >= 20 and ok[keep].mean() >= target:
            return float(t)
    return None


MIN_VAL_F1 = 0.5  # DESIGN: a class below this validation F1 is never named (abstain instead)


def selective(probs, y, t, never=()):
    conf, ok = probs.max(1), probs.argmax(1) == y
    keep = conf >= t if t is not None else np.zeros(len(y), bool)
    if len(never):
        keep &= ~np.isin(probs.argmax(1), list(never))
    return {'coverage': float(keep.mean()),
            'selective_accuracy': float(ok[keep].mean()) if keep.any() else None,
            'n_answered': int(keep.sum()), 'n': int(len(y))}


def metrics(y, pred, classes):
    k = len(classes)
    cm = np.zeros((k, k), int)
    for a, b in zip(y, pred):
        cm[a, b] += 1
    per = {}
    for i, c in enumerate(classes):
        tp = cm[i, i]
        p = tp / cm[:, i].sum() if cm[:, i].sum() else 0.0
        r = tp / cm[i].sum() if cm[i].sum() else None
        f = 0.0 if not tp else 2 * p * r / (p + r)
        per[c] = {'precision': round(float(p), 4), 'recall': None if r is None else round(float(r), 4),
                  'f1': round(float(f), 4), 'windows': int(cm[i].sum())}
    present = [c for c in classes if per[c]['windows'] > 0]
    return {'accuracy': round(float(np.mean(y == pred)), 4),
            'macro_f1': round(float(np.mean([per[c]['f1'] for c in present])), 4),
            'macro_f1_classes': len(present), 'n_windows': int(len(y)),
            'per_class': per, 'confusion_matrix': cm.tolist()}


def source_level(probs, y, srcs):
    agg = {}
    for p, t, s in zip(probs, y, srcs):
        agg.setdefault(s, [t, []])[1].append(p)
    ys = np.array([v[0] for v in agg.values()])
    ps = np.stack([np.mean(v[1], 0) for v in agg.values()])
    return ys, ps


def mixed(waves, ys, noise_pool, snr, seed, fg_idx):
    """Mix every foreground test window with a seeded held-out noise crop at snr dB."""
    rng = np.random.default_rng(seed)
    keep = np.array([y in fg_idx for y in ys])
    w = waves[keep]
    pick = [int(rng.integers(len(noise_pool.rows))) for _ in w]
    nz = np.stack([noise_pool.random_crop(i, rng) for i in pick])
    kinds = np.array([noise_kind(noise_pool.rows[i]) for i in pick])
    # Scale, never clip, so the stated SNR is what the model hears (review fix; M2 clamped).
    out, _ = augment.mix_without_clipping(torch.tensor(w), torch.tensor(nz), torch.full((len(w),), float(snr)))
    return out.numpy().astype(np.float32), ys[keep], kinds


def noise_kind(r):
    if r['dataset'] == 'librispeech':
        return 'speech'
    return r.get('esc50_category') if r['label'] != 'other_background' else 'other_background'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m1')
    ap.add_argument('--name', default='m1')
    args = ap.parse_args()
    torch.set_num_threads(4)
    run = paths.runs_dir() / args.name
    ck = torch.load(run / 'best.pt', map_location='cpu')
    classes = ck['classes']
    man = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())
    rows = man['rows']
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    net = mdl.build(len(classes), pretrained=False)
    net.load_state_dict(ck['state_dict'])
    net.to(device).eval()
    front = fe.TorchFrontend(device)
    val = tr.Pool([r for r in rows if r['split'] == 'validation'])
    test = tr.Pool([r for r in rows if r['split'] == 'test'])
    vx, vy, vs = tr.eval_set(val, classes)
    vl = tr.logits_for(net, front, vx, device)
    # Calibration and abstain rule: validation only, frozen before test is read.
    T, nll_before, nll_after = fit_temperature(vl, vy)
    vp = softmax(vl / T)
    val_per = metrics(vy, vp.argmax(1), classes)['per_class']
    never_names = [c for c in classes if val_per[c]['f1'] < MIN_VAL_F1]
    never = [classes.index(c) for c in never_names]
    thr = choose_threshold(vp, vy, never=never)
    cal = {'temperature': T, 'abstain_threshold': thr, 'target_precision': TARGET_PRECISION,
           'rule': 'abstain when calibrated top probability < threshold, or when the top class is in '
                   'never_name (validation F1 below min_val_f1); threshold null: always abstain; '
                   'never_name classes are never displayed, even as secondary predictions',
           'never_name': never_names, 'min_val_f1': MIN_VAL_F1,
           'val_per_class_f1': {c: val_per[c]['f1'] for c in classes},
           'val_nll_T1': nll_before, 'val_nll_T': nll_after, 'val_ece_T1': ece(softmax(vl), vy),
           'val_ece_T': ece(vp, vy), 'val_selective': selective(vp, vy, thr, never),
           'label': 'COMPUTED on validation split only'}
    (run / 'calibration.json').write_text(json.dumps(cal, indent=1))
    # Untouched test.
    tx, ty, ts = tr.eval_set(test, classes)
    tl = tr.logits_for(net, front, tx, device)
    tp = softmax(tl / T)
    src_y, src_p = source_level(tp, ty, ts)
    fg = [i for i, c in enumerate(classes) if c not in taxonomy.BACKGROUND]
    noise = tr.Pool(tr.noise_rows(rows, 'test'))
    res = {
        'label': 'COMPUTED on the untouched test split of public recordings; field performance UNMEASURED',
        'stage': args.stage, 'run': args.name, 'checkpoint_epoch': ck['epoch'], 'classes': classes,
        'train_config': ck['config'], 'seeds': {'train': ck['config']['seed'], 'eval_mix': EVAL_SEED},
        'source_counts': splits.source_counts(rows),
        'window_rule': 'DESIGN: 5 s windows, up to 8 non-overlapping active windows per source',
        'calibration': cal,
        'test_clean': dict(metrics(ty, tp.argmax(1), classes),
                           calibrated_ece=ece(tp, ty), uncalibrated_ece=ece(softmax(tl), ty),
                           abstain=selective(tp, ty, thr, never)),
        'test_clean_source_level': dict(metrics(src_y, src_p.argmax(1), classes),
                                        note='mean calibrated probability over a source windows',
                                        abstain=selective(src_p, src_y, thr, never)),
        'test_noisy': {},
        'noise_sources': {'test_noise_sources': len(noise.rows),
                          'labels': sorted({r['label'] for r in noise.rows}),
                          'note': 'test split noise only, never seen in training or validation'},
    }
    clean_fg = np.isin(ty, fg)
    res['test_clean_foreground'] = dict(metrics(ty[clean_fg], tp[clean_fg].argmax(1), classes),
                                        abstain=selective(tp[clean_fg], ty[clean_fg], thr, never))
    for snr in SNRS:
        mx, my, kinds = mixed(tx, ty, noise, snr, EVAL_SEED + snr, fg)
        p = softmax(tr.logits_for(net, front, mx, device) / T)
        by_kind = {k: {'accuracy': round(float(np.mean(p[kinds == k].argmax(1) == my[kinds == k])), 4),
                       'windows': int((kinds == k).sum())} for k in sorted(set(kinds))}
        res['test_noisy'][f'{snr}dB'] = dict(
            metrics(my, p.argmax(1), classes), abstain=selective(p, my, thr, never), by_noise_kind=by_kind,
            label='SYNTHETIC mixture: foreground test windows plus held-out test noise at fixed SNR; '
                  'mixture scaled to peak 0.999 (no clipping), so the SNR holds in the waveform the model hears')
    (HERE / 'results').mkdir(exist_ok=True)
    (HERE / f'results/{args.name}_eval.json').write_text(json.dumps(res, indent=1) + '\n')
    np.savez(run / 'test_outputs.npz', logits=tl, y=ty, srcs=np.array(ts))
    s = res['test_clean']
    print(json.dumps({'T': T, 'thr': thr, 'clean_acc': s['accuracy'], 'clean_macro_f1': s['macro_f1'],
                      'clean_abstain': s['abstain'],
                      'noisy': {k: (v['accuracy'], v['macro_f1'], v['abstain']['coverage'],
                                    v['abstain']['selective_accuracy'])
                                for k, v in res['test_noisy'].items()}}, indent=1))


if __name__ == '__main__':
    main()
