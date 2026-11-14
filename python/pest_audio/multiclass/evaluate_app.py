"""Pre-registered M3 evaluation, scored the way the app runs (headline).

App-style windows: each source is cut like PestSoundClassifier cuts a clip: non-overlapping
5 s windows from the start (at most 6, so the first 30 s), a clip of at most 5 s centre padded.
Headline unit (DESIGN): one app window, scored alone, as one short Listen capture would be.
Secondary: the mean of a source's window probabilities (the app on a whole 30 s clip).

Rules, all fixed on validation before the test split is read (DESIGN, written to
runs/<name>/calibration.json first):
  1. temperature: minimise NLL of validation app-style window logits
  2. never_name: classes whose validation app-window F1 < 0.50 (strict); margins reported
  3. threshold: smallest 0.01 step whose validation app-window selective accuracy >= 0.95 with
     at least 20 answered, never_name top predictions abstaining
Validation includes the SYNTHETIC negatives (train and validation only); test never does.
Then one test read: clean app-style (COMPUTED), loudest-8-windows (secondary), SYNTHETIC SNR
mixtures app-style, bootstrap intervals resampling source ids (edits of one recording together).

python evaluate_app.py --stage m3 --name m3
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

import augment
import data
import evaluate as ev
import frontend as fe
import model as mdl
import paths
import splits
import taxonomy
import train as tr

HERE = Path(__file__).parent
MAX_WINDOWS = 6
NEVER_NAME_F1 = 0.50  # DESIGN, strict less-than
BOOTSTRAP = 1000  # DESIGN
BOOT_SEED = 31  # DESIGN
SNRS = ev.SNRS
EVAL_SEED = ev.EVAL_SEED


def app_windows(x_int16):
    x = x_int16.astype(np.float32) / 32768.0
    if len(x) <= fe.N_SAMPLES:
        return [fe.center_window(x)]
    n = min(MAX_WINDOWS, len(x) // fe.N_SAMPLES)
    return [x[i * fe.N_SAMPLES:(i + 1) * fe.N_SAMPLES] for i in range(n)]


@torch.no_grad()
def app_logits(net, front, device, pool, classes, mix=None, batch=48):
    """Per-window logits for every source in pool. mix(source_index, windows) may return
    mixed windows (or None to skip the source). Returns (logits, window_source, y, ids)."""
    out, win_src, ys, ids, buf, buf_src = [], [], [], [], [], []

    def flush():
        if buf:
            w = torch.tensor(np.stack(buf), device=device)
            out.append(net(front(w)[:, None])[0].reshape(len(buf), -1).float().cpu().numpy())
            win_src.extend(buf_src)
            buf.clear(); buf_src.clear()

    for i, r in enumerate(pool.rows):
        ws = app_windows(pool.audio[i])
        if mix is not None:
            ws = mix(i, ws)
            if ws is None:
                continue
        k = len(ys)
        ys.append(classes.index(r['label']))
        ids.append(r['source_id'])
        for w in ws:
            buf.append(np.asarray(w, np.float32)); buf_src.append(k)
            if len(buf) >= batch:
                flush()
    flush()
    net.eval()
    return np.concatenate(out), np.array(win_src), np.array(ys), ids


def per_source(probs, win_src, n):
    acc = np.zeros((n, probs.shape[1]))
    cnt = np.zeros(n)
    np.add.at(acc, win_src, probs)
    np.add.at(cnt, win_src, 1)
    return acc / cnt[:, None]


def answered_mask(p, thr, never):
    keep = p.max(1) >= thr if thr is not None else np.zeros(len(p), bool)
    if never:
        keep &= ~np.isin(p.argmax(1), never)
    return keep


def full_metrics(y, p, classes, thr, never):
    pred = p.argmax(1)
    m = ev.metrics(y, pred, classes)
    present = [i for i, c in enumerate(classes) if (y == i).any()]
    m['balanced_accuracy'] = round(float(np.mean([np.mean(pred[y == i] == i) for i in present])), 4)
    keep = answered_mask(p, thr, never)
    m['coverage'] = round(float(keep.mean()), 4)
    m['selective_accuracy'] = round(float(np.mean(pred[keep] == y[keep])), 4) if keep.any() else None
    m['n_answered'] = int(keep.sum())
    for i, c in enumerate(classes):
        named = keep & (pred == i)
        m['per_class'][c]['answered_as_this'] = int(named.sum())
        m['per_class'][c]['precision_when_answering'] = (round(float(np.mean(y[named] == i)), 4)
                                                          if named.any() else None)
        mine = keep & (y == i)
        m['per_class'][c]['answered_of_true'] = int(mine.sum())
    return m


def source_groups(file_ids, index=None):
    """Integer group per row from source ids, so edits of one recording resample together."""
    ids = np.asarray(file_ids) if index is None else np.asarray(file_ids)[np.asarray(index)]
    return np.unique(ids, return_inverse=True)[1]


def bootstrap(y, p, classes, thr, never, seed=BOOT_SEED, n=BOOTSTRAP, groups=None):
    """Percentile intervals resampling whole groups (groups[i] = source id code of row i)."""
    rng = np.random.default_rng(seed)
    groups = np.arange(len(y)) if groups is None else np.asarray(groups)
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    keys = ['accuracy', 'balanced_accuracy', 'macro_f1', 'coverage', 'selective_accuracy']
    vals = defaultdict(list)
    for _ in range(n):
        idx = np.concatenate([members[k] for k in rng.integers(0, len(members), len(members))])
        m = full_metrics(y[idx], p[idx], classes, thr, never)
        for k in keys:
            if m[k] is not None:
                vals[k].append(m[k])
    return {k: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
            for k, v in vals.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m3')
    ap.add_argument('--name', default='m3')
    ap.add_argument('--tag', default=None, help='output tag (default: name)')
    ap.add_argument('--shipped-rules', action='store_true',
                    help='score with the already frozen runs/<name>/calibration.json (before/after only)')
    args = ap.parse_args()
    tag = args.tag or args.name
    torch.set_num_threads(4)
    run = paths.runs_dir() / args.name
    ck = torch.load(run / 'best.pt', map_location='cpu')
    classes = ck['classes']
    rows = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())['rows']
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    net = mdl.build(len(classes), pretrained=False)
    net.load_state_dict(ck['state_dict'])
    net.to(device).eval()
    front = fe.TorchFrontend(device)

    # ---- validation only: fix every rule ----
    val = tr.Pool([r for r in rows if r['split'] == 'validation'])
    vl, vws, vy, _ = app_logits(net, front, device, val, classes)
    T, nll1, nllT = ev.fit_temperature(vl, vy[vws])
    if args.shipped_rules:
        frozen = json.loads((run / 'calibration.json').read_text())
        T = frozen['temperature']
    vp = ev.softmax(vl / T)  # per app window
    vyw = vy[vws]
    vm = ev.metrics(vyw, vp.argmax(1), classes)
    margins = {c: round(vm['per_class'][c]['f1'] - NEVER_NAME_F1, 4) for c in classes}
    never_names = [c for c in classes if vm['per_class'][c]['f1'] < NEVER_NAME_F1]
    if args.shipped_rules:
        never_names = frozen.get('never_name', [])
    never = [classes.index(c) for c in never_names]
    thr = frozen['abstain_threshold'] if args.shipped_rules else ev.choose_threshold(vp, vyw, never=never)
    cal = {'label': 'COMPUTED on validation only (app-style windows); fixed before the test read',
           'temperature': T, 'abstain_threshold': thr, 'target_precision': ev.TARGET_PRECISION,
           'never_name': never_names, 'min_val_f1': NEVER_NAME_F1,
           'never_name_rule': 'validation app-window F1 strictly below 0.50',
           'val_f1_margin_to_cutoff': margins, 'val_nll_T1': nll1, 'val_nll_T': nllT,
           'val_window_ece_T1': ev.ece(ev.softmax(vl), vy[vws]), 'val_window_ece_T': ev.ece(ev.softmax(vl / T), vy[vws]),
           'val_window_metrics': {k: v for k, v in full_metrics(vyw, vp, classes, thr, never).items()
                                  if k not in ('per_class', 'confusion_matrix')},
           'rule': 'abstain when calibrated top probability < threshold, or when the top class is in '
                   'never_name; never_name classes are never displayed, even as secondary predictions'}
    if args.shipped_rules:
        cal['label'] = 'shipped rules re-used unchanged; validation numbers recomputed app-style'
    else:
        (run / 'calibration.json').write_text(json.dumps(cal, indent=1))
    print('RULES FROZEN', json.dumps({k: cal[k] for k in ('temperature', 'abstain_threshold', 'never_name')}), flush=True)

    # ---- single test read ----
    test = tr.Pool([r for r in rows if r['split'] == 'test'])
    tl, tws, ty, tids = app_logits(net, front, device, test, classes)
    tw, tyw = ev.softmax(tl / T), ty[tws]
    tp = per_source(tw, tws, len(ty))
    tp1 = per_source(ev.softmax(tl), tws, len(ty))
    head = full_metrics(tyw, tw, classes, thr, never)
    src = full_metrics(ty, tp, classes, thr, never)
    src.update(source_ece_calibrated=round(ev.ece(tp, ty), 4), source_ece_uncalibrated=round(ev.ece(tp1, ty), 4),
               bootstrap_95=bootstrap(ty, tp, classes, thr, never, groups=source_groups(tids)))
    head.update(window_ece_calibrated=round(ev.ece(ev.softmax(tl / T), ty[tws]), 4),
                window_ece_uncalibrated=round(ev.ece(ev.softmax(tl), ty[tws]), 4),
                bootstrap_95=bootstrap(tyw, tw, classes, thr, never, groups=source_groups(tids, tws)),
                n_sources=int(len(ty)), n_windows=int(len(tws)))
    fg = [i for i, c in enumerate(classes) if c not in taxonomy.BACKGROUND]
    # Secondary: loudest 8 windows per source, window level (the M1 and M2 protocol).
    lx, ly, _ = tr.eval_set(test, classes)
    ll = tr.logits_for(net, front, lx, device)
    lp = ev.softmax(ll / T)
    loud = full_metrics(ly, lp, classes, thr, never)
    del lx
    # SYNTHETIC noise, app-style, foreground sources only, held-out test noise, no clipping.
    noise = tr.Pool(tr.noise_rows(rows, 'test'))
    noisy = {}
    for snr in SNRS:
        rng = np.random.default_rng(EVAL_SEED + snr)

        def mix(i, ws, snr=snr, rng=rng):
            if classes.index(test.rows[i]['label']) not in fg:
                return None
            nz = np.stack([noise.random_crop(int(rng.integers(len(noise.rows))), rng) for _ in ws])
            out, _ = augment.mix_without_clipping(torch.tensor(np.stack(ws)), torch.tensor(nz),
                                                  torch.full((len(ws),), float(snr)))
            return list(out.numpy())
        nl, nws, ny, _ = app_logits(net, front, device, test, classes, mix=mix)
        m = full_metrics(ny[nws], ev.softmax(nl / T), classes, thr, never)
        noisy[f'{snr}dB'] = {k: m[k] for k in ('accuracy', 'balanced_accuracy', 'macro_f1', 'coverage',
                                                'selective_accuracy', 'n_answered')}
        noisy[f'{snr}dB']['n_sources'] = int(len(ny))
        noisy[f'{snr}dB']['n_windows'] = int(len(nws))
    clean_fg = np.isin(tyw, fg)
    mfg = full_metrics(tyw[clean_fg], tw[clean_fg], classes, thr, never)
    noisy['clean_foreground'] = {k: mfg[k] for k in ('accuracy', 'balanced_accuracy', 'macro_f1', 'coverage',
                                                     'selective_accuracy', 'n_answered')}
    noisy['clean_foreground']['n_windows'] = int(clean_fg.sum())
    counts = splits.source_counts(rows)
    composition = defaultdict(Counter)
    for r in rows:
        if r['split'] == 'test':
            composition[r['label']][r['dataset']] += 1
    never_test = {}
    for c in never_names:
        i = classes.index(c)
        mine = tyw == i
        named = answered_mask(tw, thr, never) & mine
        never_test[c] = {'test_windows': int(mine.sum()), 'test_sources': int((ty == i).sum()),
                         'windows_confidently_named_as_another_class': int(named.sum()),
                         'as': dict(Counter(classes[k] for k in tw[named].argmax(1)))}
    res = {'label': 'COMPUTED on the untouched test split of public recordings, read once after the rules '
                    'were frozen; field performance UNMEASURED',
           'stage': args.stage, 'run': args.name, 'checkpoint_epoch': ck['epoch'], 'classes': classes,
           'train_config': ck['config'], 'seeds': {'train': ck['config']['seed'], 'eval_mix': EVAL_SEED,
                                                    'bootstrap': BOOT_SEED},
           'source_counts': counts, 'small_test_classes': sorted(c for c in classes if counts[c]['test'] < 10),
           'test_dataset_composition': {c: dict(v) for c, v in composition.items()},
           'calibration': cal, 'test_app_headline': head, 'test_app_source_mean_secondary': src,
           'test_loudest8_windows_secondary': loud, 'test_noisy_app': noisy,
           'noise_label': 'SYNTHETIC mixtures of foreground test sources with held-out test noise, scaled to '
                          'peak 0.999 (no clipping)',
           'never_name_on_test': never_test}
    (HERE / f'results/{tag}_eval.json').write_text(json.dumps(res, indent=1) + '\n')
    np.savez(run / f'test_app_outputs_{tag}.npz', logits=tl, win_src=tws, y=ty, ids=np.array(tids))
    print(json.dumps({'headline': {k: head[k] for k in ('accuracy', 'balanced_accuracy', 'macro_f1', 'coverage',
                                                        'selective_accuracy', 'bootstrap_95')},
                      'noisy': noisy, 'never': never_test}, indent=1))


if __name__ == '__main__':
    main()
