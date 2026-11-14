"""Fine-tune mn10_as on the grouped manifest with noise and channel augmentation.

python train.py --stage m1 --name m1 --epochs 12
Checkpoints and logs go to $OPENROVER_ML_DIR/runs/<name>/ (never git).
Model selection uses validation macro F1 on clean validation windows only.
"""
import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import torch

import augment
import data
import frontend as fe
import model as mdl
import paths
import taxonomy

DEFAULTS = dict(seed=20261114, batch=32, epochs=12, steps_per_epoch=250, lr_backbone=1e-4,
                lr_head=1e-3, weight_decay=1e-3, warmup_steps=200, p_noise=0.7, p_babble=0.15, p_wind=0.15, p_speaker=0.0, p_reverb=0.0, snr_low=-5.0,
                snr_high=30.0, gain_low=-20.0, gain_high=10.0, p_shift=0.5, freq_masks=2,
                freq_mask_max=16, time_masks=2, time_mask_max=50, threads=4)


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


class Pool:
    """In-memory sources for one split with active crop positions."""

    def __init__(self, rows):
        self.rows = rows
        self.audio = [data.load(r['path']) for r in rows]
        self.starts = [data.active_starts(x) for x in self.audio]
        self.by_label = {}
        for i, r in enumerate(rows):
            self.by_label.setdefault(r['label'], []).append(i)

    def random_crop(self, i, rng):
        x, st = self.audio[i], self.starts[i]
        if len(x) <= fe.N_SAMPLES or len(st) == 0:
            return data.crop(x, 0)
        s = int(st[rng.integers(len(st))]) + int(rng.integers(0, data.HOP))
        s = min(s, len(x) - fe.N_SAMPLES)
        return data.crop(x, s)


def noise_rows(rows, split):
    return [r for r in rows if r['split'] == split and r['label'] in taxonomy.BACKGROUND
            and r.get('noise_ok', True)]


def noise_crop(noise, babble_idx, rng, cfg):
    """One training noise crop: a background clip, or SYNTHETIC babble (sum of 3 to 6
    human or speech crops, a crowd stand-in) with probability p_babble."""
    if babble_idx and rng.random() < cfg['p_babble']:
        parts = [noise.random_crop(babble_idx[rng.integers(len(babble_idx))], rng)
                 for _ in range(int(rng.integers(3, 7)))]
        return np.sum([p / max(1e-6, float(np.sqrt(np.mean(p * p)))) for p in parts], 0).astype(np.float32)
    return noise.random_crop(int(rng.integers(len(noise.rows))), rng)


def speaker_room_channel(x, cfg, gen):
    """Training-only speaker band and reverb (candidate m4). No generator draw happens when a
    probability is 0, so the m3 command keeps its seeded augmentation sequence; with both
    probabilities above 0 the draws are the same as in the m4 run."""
    if cfg['p_speaker'] > 0:
        spk = torch.rand(len(x), generator=gen) < cfg['p_speaker']
        if spk.any():
            x[spk] = augment.speaker_band(x[spk], fe.SR, gen)
    if cfg['p_reverb'] > 0:
        rev = torch.rand(len(x), generator=gen) < cfg['p_reverb']
        if rev.any():
            x[rev] = augment.random_reverb(x[rev], fe.SR, gen)
    return x


def spec_augment(m, cfg, gen):
    b, f, t = m.shape
    for _ in range(cfg['freq_masks']):
        w = torch.randint(0, cfg['freq_mask_max'] + 1, (b, 1), generator=gen)
        s = (torch.rand(b, 1, generator=gen) * (f - w)).long()
        ar = torch.arange(f)[None]
        mask = ((ar >= s) & (ar < s + w)).to(m.device)
        m = m.masked_fill(mask[:, :, None], 0.0)
    for _ in range(cfg['time_masks']):
        w = torch.randint(0, cfg['time_mask_max'] + 1, (b, 1), generator=gen)
        s = (torch.rand(b, 1, generator=gen) * (t - w)).long()
        ar = torch.arange(t)[None]
        mask = ((ar >= s) & (ar < s + w)).to(m.device)
        m = m.masked_fill(mask[:, None, :], 0.0)
    return m


def eval_set(pool, classes):
    xs, ys, srcs = [], [], []
    for i, r in enumerate(pool.rows):
        x = pool.audio[i]
        starts = data.eval_windows(x) if len(x) > fe.N_SAMPLES else [0]
        for s in starts:
            xs.append(data.crop(x, s))
            ys.append(classes.index(r['label']))
            srcs.append(r['source_id'])
    return np.stack(xs), np.array(ys), srcs


@torch.no_grad()
def logits_for(net, front, waves, device, batch=64):
    net.eval()
    out = []
    for i in range(0, len(waves), batch):
        w = torch.tensor(waves[i:i + batch], device=device)
        out.append(net(front(w)[:, None])[0].reshape(len(w), -1).float().cpu())
    return torch.cat(out).numpy()


def macro_f1(y, pred, k):
    f = []
    for c in range(k):
        tp = np.sum((pred == c) & (y == c))
        p = tp / max(1, np.sum(pred == c))
        r = tp / max(1, np.sum(y == c))
        f.append(0 if tp == 0 else 2 * p * r / (p + r))
    return float(np.mean(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m1')
    ap.add_argument('--name', default='m1')
    for k, v in DEFAULTS.items():
        ap.add_argument(f'--{k}', type=type(v), default=v)
    args = ap.parse_args()
    cfg = {k: getattr(args, k) for k in DEFAULTS}
    set_seed(cfg['seed'])
    torch.set_num_threads(cfg['threads'])
    out = paths.runs_dir() / args.name
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())
    classes = man['classes']
    rows = man['rows']
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    train = Pool([r for r in rows if r['split'] == 'train'])
    val = Pool([r for r in rows if r['split'] == 'validation'])
    noise = Pool(noise_rows(rows, 'train'))
    vx, vy, _ = eval_set(val, classes)
    print(f'train sources {len(train.rows)} val windows {len(vx)} noise sources {len(noise.rows)}', flush=True)
    net = mdl.build(len(classes)).to(device)
    front = fe.TorchFrontend(device)
    head = [p for n, p in net.named_parameters() if n.startswith('classifier')]
    body = [p for n, p in net.named_parameters() if not n.startswith('classifier')]
    opt = torch.optim.AdamW([{'params': body, 'lr': cfg['lr_backbone']},
                             {'params': head, 'lr': cfg['lr_head']}], weight_decay=cfg['weight_decay'])
    total = cfg['epochs'] * cfg['steps_per_epoch']
    base = [g['lr'] for g in opt.param_groups]
    rng = np.random.default_rng(cfg['seed'])
    gen = torch.Generator().manual_seed(cfg['seed'])
    fg_labels = [c for c in classes if c not in taxonomy.BACKGROUND]
    babble_idx = noise.by_label.get('human', [])
    best, step, log = -1.0, 0, []
    labels_present = sorted(train.by_label)
    for epoch in range(cfg['epochs']):
        net.train()
        t0, losses = time.time(), []
        for _ in range(cfg['steps_per_epoch']):
            lab = [labels_present[i] for i in rng.integers(len(labels_present), size=cfg['batch'])]
            idx = [train.by_label[l][rng.integers(len(train.by_label[l]))] for l in lab]
            x = torch.tensor(np.stack([train.random_crop(i, rng) for i in idx]))
            y = torch.tensor([classes.index(l) for l in lab])
            # speaker and room channel on the signal before ambient noise (off unless configured)
            x = speaker_room_channel(x, cfg, gen)
            # noise mixing only for foreground classes, noise from training split only
            nz = torch.tensor(np.stack([noise_crop(noise, babble_idx, rng, cfg) for _ in idx]))
            wind = rng.random(len(idx)) < cfg['p_wind']
            if wind.any():
                nz[torch.tensor(wind)] = augment.synthetic_wind(int(wind.sum()), fe.N_SAMPLES, fe.SR, gen)
            use = torch.tensor([(l in fg_labels) and (rng.random() < cfg['p_noise']) for l in lab])
            snr = torch.tensor(rng.uniform(cfg['snr_low'], cfg['snr_high'], len(idx)), dtype=torch.float32)
            x, nz = x.to(device), nz.to(device)
            mixed = augment.mix_at_snr(x, nz, snr.to(device))
            x = torch.where(use.to(device)[:, None], mixed, x)
            shifts = [int(rng.integers(fe.N_SAMPLES)) if rng.random() < cfg['p_shift'] else 0 for _ in idx]
            x = augment.time_shift(x, shifts)
            x = augment.phone_bandwidth(x, fe.SR, gen)
            x = augment.gain_db(x, torch.tensor(rng.uniform(cfg['gain_low'], cfg['gain_high'], len(idx)),
                                                dtype=torch.float32, device=device))
            x = x.clamp(-1, 1)
            m = spec_augment(front(x), cfg, gen)
            logits = net(m[:, None])[0]
            loss = torch.nn.functional.cross_entropy(logits, y.to(device))
            frac = min(1.0, (step + 1) / cfg['warmup_steps'])
            cos = 0.5 * (1 + np.cos(np.pi * min(1.0, step / total)))
            for g, b in zip(opt.param_groups, base):
                g['lr'] = b * frac * cos
            opt.zero_grad()
            loss.backward()
            opt.step()
            losses.append(loss.item())
            step += 1
        vl = logits_for(net, front, vx, device)
        f1 = macro_f1(vy, vl.argmax(1), len(classes))
        acc = float(np.mean(vl.argmax(1) == vy))
        rec = {'epoch': epoch, 'loss': float(np.mean(losses)), 'val_macro_f1': f1, 'val_acc': acc,
               'seconds': round(time.time() - t0, 1)}
        log.append(rec)
        print(json.dumps(rec), flush=True)
        if f1 > best:
            best = f1
            torch.save({'state_dict': net.state_dict(), 'classes': classes, 'config': cfg,
                        'epoch': epoch, 'stage': args.stage}, out / 'best.pt')
    (out / 'train_log.json').write_text(json.dumps({'config': cfg, 'classes': classes, 'log': log,
                                                    'best_val_macro_f1': best}, indent=1))


if __name__ == '__main__':
    main()
