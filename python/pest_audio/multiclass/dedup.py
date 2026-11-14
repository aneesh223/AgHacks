"""Audio-content duplicate search over every manifest source.

Two signals, both on the decoded 32 kHz cache:
  exact        SHA1 of the decoded PCM (identical audio under two ids)
  secondary    same duration (within 0.05 s) and mean log band spectrum correlation at least
               0.995, confirmed by frame-wise aligned correlation at least 0.99 near lag 0 and at
               least 3 shared subfingerprints
  fingerprint  32-bit band-energy-difference subfingerprints (Haitsma and Kalker style:
               16 kHz, 4096-point frames, 25 ms hop, 33 log bands 300 to 7000 Hz) with
               time-offset voting; a pair sharing at least MIN_VOTES subfingerprints at one
               offset is confirmed when the aligned frame-wise log band energies correlate
               at least CONFIRM_CORR over at least MIN_OVERLAP_S seconds.
All thresholds are DESIGN. python dedup.py --stage m2 writes $OPENROVER_ML_DIR/runs/dedup.json.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import data
import paths

SR, N, HOP = 16000, 4096, 400
MIN_VOTES = 6  # DESIGN (merging only ever moves rows to a more held-out split)
CONFIRM_CORR = 0.97  # DESIGN
MIN_OVERLAP_S = 0.7  # DESIGN: below the 0.75 s of frames a 1 s recording yields (manifest minimum 1 s)
MAX_POSTINGS = 64  # DESIGN: subfingerprint values seen more often than this are uninformative
_EDGES = np.geomspace(300, 7000, 34)


def band_matrix():
    f = np.fft.rfftfreq(N, 1 / SR)
    b = np.digitize(f, _EDGES) - 1
    m = np.zeros((33, len(f)), np.float32)
    for i in range(33):
        m[i, b == i] = 1.0
    return m


def band_energy(x16):
    """(frames, 33) band energies of a 16 kHz float signal."""
    x = np.asarray(x16, np.float32)
    if len(x) < N + HOP:
        x = np.pad(x, (0, N + HOP - len(x)))
    win, B = np.hanning(N).astype(np.float32), band_matrix()
    nfr = 1 + (len(x) - N) // HOP
    out = []
    for s in range(0, nfr, 1024):
        idx = (np.arange(s, min(nfr, s + 1024)) * HOP)[:, None] + np.arange(N)[None]
        out.append((np.abs(np.fft.rfft(x[idx] * win, axis=1)) ** 2) @ B.T)
    return np.concatenate(out)


def subfingerprints(E):
    """32-bit subfingerprint per frame (from frame 1) and a usable-frame mask."""
    d = (E[1:, :-1] - E[1:, 1:]) - (E[:-1, :-1] - E[:-1, 1:])
    bits = (d > 0).astype(np.uint64)
    fp = (bits << np.arange(32, dtype=np.uint64)[None]).sum(1).astype(np.uint32)
    ok = (E[1:].sum(1) > 1e-7) & (fp != 0) & (fp != 0xFFFFFFFF)
    return fp, ok


def to16k(x_int16):
    x = x_int16.astype(np.float32) / 32768.0
    return x[: len(x) // 2 * 2].reshape(-1, 2).mean(1)


def aligned_corr(Ea, Eb, lag):
    """Correlation of log band energies with b shifted by lag frames; returns (corr, overlap s)."""
    a0, b0 = max(0, lag), max(0, -lag)
    n = min(len(Ea) - a0, len(Eb) - b0)
    if n <= 0:
        return 0.0, 0.0
    a = np.log(Ea[a0:a0 + n] + 1e-10).ravel()
    b = np.log(Eb[b0:b0 + n] + 1e-10).ravel()
    if a.std() == 0 or b.std() == 0:
        return 0.0, n * HOP / SR
    return float(np.corrcoef(a, b)[0, 1]), n * HOP / SR


def confirmed(corr, overlap_s):
    return corr >= CONFIRM_CORR and overlap_s >= MIN_OVERLAP_S


def frame_overlap_s(seconds):
    """Seconds of band-energy frames a recording of this length yields (as band_energy pads)."""
    n = max(int(seconds * SR), N + HOP)
    return (1 + (n - N) // HOP) * HOP / SR


def vote_pairs(fps, ids, idx, max_postings=MAX_POSTINGS):
    """Offset votes for pairs of different sources sharing subfingerprint values."""
    order = np.argsort(fps, kind='stable')
    fps, ids, idx = fps[order], ids[order], idx[order]
    cuts = np.flatnonzero(np.diff(fps)) + 1
    votes = Counter()
    for g_ids, g_idx in zip(np.split(ids, cuts), np.split(idx, cuts)):
        if len(g_ids) < 2 or len(g_ids) > max_postings or len(set(g_ids.tolist())) < 2:
            continue
        for i in range(len(g_ids)):
            for j in range(i + 1, len(g_ids)):
                a, b = int(g_ids[i]), int(g_ids[j])
                if a == b:
                    continue
                if a > b:
                    a, b, lag = b, a, int(g_idx[j] - g_idx[i])
                else:
                    lag = int(g_idx[i] - g_idx[j])
                votes[(a, b, lag // 4)] += 1  # 100 ms offset bins
    return votes


def _features(path):
    x = data.load(path)
    E = band_energy(to16k(x))
    fp, ok = subfingerprints(E)
    return hashlib.sha1(x.tobytes()).hexdigest(), E.astype(np.float32), fp[ok], np.flatnonzero(ok).astype(np.int32)


def secondary_pairs(rows, feats, votes):
    dur = np.array([len(f[1]) for f in feats])
    mean = np.stack([np.log(f[1].mean(0) + 1e-10) for f in feats])
    mean = (mean - mean.mean(1, keepdims=True)) / (mean.std(1, keepdims=True) + 1e-12)
    pair_votes = Counter()
    for (a, b, _), v in votes.items():
        pair_votes[(a, b)] += v
    out, seen = [], set()
    for d in np.unique(dur):
        ids = np.flatnonzero(np.abs(dur - d) <= 2)  # 2 frames = 0.05 s
        ids = ids[dur[ids] >= d]
        if len(ids) < 2:
            continue
        c = mean[ids] @ mean[ids].T / mean.shape[1]
        for i, j in zip(*np.nonzero(np.triu(c >= 0.995, 1))):
            a, b = int(ids[i]), int(ids[j])
            a, b = min(a, b), max(a, b)
            if (a, b) in seen or rows[a]['source_id'] == rows[b]['source_id'] or pair_votes[(a, b)] < 3:
                continue
            seen.add((a, b))
            corr, overlap = max((aligned_corr(feats[a][1], feats[b][1], k) for k in range(-20, 21)),
                                key=lambda t: t[0])
            if corr >= 0.99:
                out.append({'a': rows[a]['source_id'], 'b': rows[b]['source_id'],
                            'votes': pair_votes[(a, b)], 'corr': round(corr, 4), 'overlap_s': round(overlap, 1)})
    return out


def find(rows, workers=6):
    with ProcessPoolExecutor(workers) as ex:
        feats = list(ex.map(_features, [r['path'] for r in rows], chunksize=16))
    exact = defaultdict(list)
    for i, f in enumerate(feats):
        exact[f[0]].append(i)
    exact_groups = [v for v in exact.values() if len(v) > 1]
    fps = np.concatenate([f[2] for f in feats])
    ids = np.concatenate([np.full(len(f[2]), i, np.int32) for i, f in enumerate(feats)])
    idx = np.concatenate([f[3] for f in feats])
    votes = vote_pairs(fps, ids, idx)
    best = {}
    for (a, b, lagbin), v in votes.items():
        if v >= MIN_VOTES and v > best.get((a, b), (0, 0))[0]:
            best[(a, b)] = (v, lagbin)
    pairs = []
    for (a, b), (v, lagbin) in best.items():
        corr, overlap = max((aligned_corr(feats[a][1], feats[b][1], lagbin * 4 + d) for d in range(-4, 5)),
                            key=lambda t: t[0])
        if confirmed(corr, overlap):
            pairs.append({'a': rows[a]['source_id'], 'b': rows[b]['source_id'], 'votes': v,
                              'lag_s': round(lagbin * 4 * HOP / SR, 2), 'corr': round(corr, 4),
                              'overlap_s': round(overlap, 1)})
    secondary = secondary_pairs(rows, feats, votes)
    return {'secondary_pairs': secondary, 'exact_groups': [[rows[i]['source_id'] for i in g] for g in exact_groups],
            'exact_group_rows': [[rows[i]['path'] for i in g] for g in exact_groups],
            'fingerprint_pairs': pairs, 'candidates_over_min_votes': len(best),
            'design': {'MIN_VOTES': MIN_VOTES, 'CONFIRM_CORR': CONFIRM_CORR,
                       'MIN_OVERLAP_S': MIN_OVERLAP_S, 'MAX_POSTINGS': MAX_POSTINGS}}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='m2')
    ap.add_argument('--out', default='dedup.json')
    args = ap.parse_args()
    rows = json.loads((paths.runs_dir() / f'manifest_{args.stage}.json').read_text())['rows']
    out = find(rows)
    (paths.runs_dir() / args.out).write_text(json.dumps(out, indent=1))
    print('exact groups', len(out['exact_groups']), 'fingerprint candidates', out['candidates_over_min_votes'],
          'confirmed pairs', len(out['fingerprint_pairs']), 'secondary pairs', len(out['secondary_pairs']))
