"""SYNTHETIC non-animal negatives for training and validation (never test).

Decided before the M3 test read (DESIGN). Every clip is 5 s at 32 kHz, peak level
uniform in [-40, -1] dBFS, labelled other_background. Kinds:
  tone        steady sine, 150 to 14000 Hz log-uniform, 0 to 3 harmonics
  sweep       repeated sine sweeps, both ends 150 to 14000 Hz, period 0.2 to 2 s
  click_train clicks at 2 to 120 Hz, width 0.1 to 2 ms, optionally band-passed
  gated_tone  sine 500 to 12000 Hz gated at 1 to 40 Hz, duty 0.1 to 0.7
  am_tone     sine 300 to 12000 Hz, amplitude modulated at 1 to 50 Hz
  noise       white, pink, brown or band-limited noise, optionally gated at 1 to 20 Hz
Seeds (DESIGN): train 7101, validation 7102, red team 7199 (red team only, after training).
"""
import numpy as np

SR = 32000
N = 5 * SR
KINDS = ['tone', 'sweep', 'click_train', 'gated_tone', 'am_tone', 'noise']
SEEDS = {'train': 7101, 'validation': 7102, 'redteam': 7199}
COUNTS = {'train': 600, 'validation': 200}  # DESIGN, split evenly over KINDS


def _logu(rng, lo, hi):
    return float(np.exp(rng.uniform(np.log(lo), np.log(hi))))


def _band(x, rng, lo=200.0, hi=14000.0):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    c = _logu(rng, lo, hi)
    w = c * rng.uniform(0.2, 1.0)
    X = np.fft.rfft(x)
    X[(f < c - w / 2) | (f > c + w / 2)] = 0
    return np.fft.irfft(X, n=len(x))


def clip(kind, rng):
    t = np.arange(N) / SR
    if kind == 'tone':
        f = _logu(rng, 150, 14000)
        x = sum(np.sin(2 * np.pi * f * (h + 1) * t + rng.uniform(0, 6.28)) / (h + 1)
                for h in range(int(rng.integers(0, 4)) + 1) if f * (h + 1) < 15500)
    elif kind == 'sweep':
        f0, f1 = _logu(rng, 150, 14000), _logu(rng, 150, 14000)
        period = rng.uniform(0.2, 2.0)
        ph = (t % period) / period
        inst = f0 * (f1 / f0) ** ph
        x = np.sin(2 * np.pi * np.cumsum(inst) / SR)
    elif kind == 'click_train':
        rate, width = _logu(rng, 2, 120), rng.uniform(0.0001, 0.002)
        x = ((t * rate) % 1.0 < width * rate).astype(float) * np.sign(rng.standard_normal())
        if rng.random() < 0.5:
            x = _band(x, rng)
    elif kind == 'gated_tone':
        f, g, duty = _logu(rng, 500, 12000), _logu(rng, 1, 40), rng.uniform(0.1, 0.7)
        x = np.sin(2 * np.pi * f * t) * (((t * g) % 1.0) < duty)
    elif kind == 'am_tone':
        f, m = _logu(rng, 300, 12000), _logu(rng, 1, 50)
        x = np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * m * t))
    elif kind == 'noise':
        w = rng.standard_normal(N)
        colour = rng.choice(['white', 'pink', 'brown', 'band'])
        if colour == 'pink':
            X = np.fft.rfft(w)
            X[1:] /= np.sqrt(np.arange(1, len(X)))
            x = np.fft.irfft(X, n=N)
        elif colour == 'brown':
            x = np.cumsum(w)
            x -= np.linspace(x[0], x[-1], N)
        elif colour == 'band':
            x = _band(w, rng)
        else:
            x = w
        if rng.random() < 0.3:
            x = x * (((t * _logu(rng, 1, 20)) % 1.0) < 0.5)
    else:
        raise KeyError(kind)
    x = np.asarray(x, np.float64)
    peak = np.abs(x).max()
    if peak == 0:
        return np.zeros(N, np.float32)
    level = 10 ** (rng.uniform(-40, -1) / 20)
    return (x / peak * level).astype(np.float32)


def generate(split, count=None, seed=None):
    """Yields (kind, index, float32 clip) deterministically for a split."""
    rng = np.random.default_rng(SEEDS[split] if seed is None else seed)
    count = COUNTS.get(split, 0) if count is None else count
    for i in range(count):
        kind = KINDS[i % len(KINDS)]
        yield kind, i, clip(kind, rng)


def write_split(split, out_dir):
    """Write int16 WAVs into out_dir; returns [(path, kind, index)]."""
    import soundfile as sf
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, i, x in generate(split):
        f = out_dir / f'{split}_{i:04d}_{kind}.wav'
        if not f.exists():
            sf.write(f, x, SR, subtype='PCM_16')
        rows.append((f, kind, i))
    return rows
