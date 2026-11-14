"""Decode sources to 32 kHz int16 once, then serve crops and evaluation windows.

DESIGN window selection: candidate 5 s windows on a 1 s hop; a window is "active"
when its RMS is at least -20 dB relative to the loudest window of that source.
Training crops start at a random active position; evaluation uses up to
EVAL_WINDOWS_PER_SOURCE non-overlapping active windows, loudest first.
"""
import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import frontend as fe
import paths

EVAL_WINDOWS_PER_SOURCE = 8  # DESIGN
ACTIVE_DB = -20.0  # DESIGN
HOP = fe.SR  # 1 s candidate hop


def cache_path(path):
    """Cache name from the path relative to OPENROVER_ML_DIR (portable across machines)."""
    key = str(paths.relative(path))
    return paths.data_dir() / 'cache32k' / (hashlib.sha1(key.encode()).hexdigest()[:20] + '.npy')


def decode(path):
    out = cache_path(path)
    if out.exists():
        return out
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(paths.resolve(path)), '-ac', '1',
                          '-ar', str(fe.SR), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.tmp.npy')
    np.save(tmp, x)
    tmp.rename(out)
    return out


def decode_all(paths, workers=6):
    def one(p):
        try:
            return decode(p)
        except subprocess.CalledProcessError:
            return None
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, paths))


def load(path):
    return np.load(cache_path(path))


def window_rms(x, n=fe.N_SAMPLES, hop=HOP):
    x = x.astype(np.float32) / 32768.0
    if len(x) <= n:
        return np.array([0]), np.array([np.sqrt(np.mean(x * x)) if len(x) else 0.0])
    starts = np.arange(0, len(x) - n + 1, hop)
    c = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    rms = np.sqrt((c[starts + n] - c[starts]) / n)
    return starts, rms


def active_starts(x):
    starts, rms = window_rms(x)
    if rms.max() <= 0:
        return starts[:0]
    return starts[rms >= rms.max() * 10 ** (ACTIVE_DB / 20)]


def eval_windows(x, k=EVAL_WINDOWS_PER_SOURCE):
    """Non-overlapping active window starts, loudest first, at most k."""
    starts, rms = window_rms(x)
    if rms.max() <= 0:
        return []
    order = np.argsort(-rms, kind='stable')
    chosen = []
    for i in order:
        if rms[i] < rms.max() * 10 ** (ACTIVE_DB / 20) or len(chosen) >= k:
            break
        s = int(starts[i])
        if all(abs(s - c) >= fe.N_SAMPLES for c in chosen):
            chosen.append(s)
    return sorted(chosen)


def crop(x, start):
    """5 s float32 window starting at start; shorter sources are centre padded."""
    x = x.astype(np.float32) / 32768.0
    if len(x) <= fe.N_SAMPLES:
        return fe.center_window(x)
    return x[start:start + fe.N_SAMPLES]
