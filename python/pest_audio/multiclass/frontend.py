"""Audio front end shared by training, export, and the Swift wrapper.

DESIGN (matches EfficientAT AugmentMelSTFT in eval mode, so the AudioSet
pretrained weights see the input they were trained on):
  32 kHz mono, 5 s window (160000 samples), preemphasis y[n] = x[n+1] - 0.97 x[n],
  STFT n_fft 1024, symmetric Hann 800 centred in 1024, hop 320, centre reflect pad 512,
  power spectrum, 128 Kaldi mel bands 0 to 15000 Hz, log(mel + 1e-5), then (v + 4.5) / 5.
Output shape (128, 500).
The numpy float64 path is the reference the Swift code mirrors line by line.
"""
import numpy as np

SR = 32000
WINDOW_SECONDS = 5.0
N_SAMPLES = 160000
N_FFT = 1024
WIN = 800
HOP = 320
N_MELS = 128
FMIN, FMAX = 0.0, 15000.0
N_FRAMES = 1 + (N_SAMPLES - 1) // HOP  # 500
PREEMPH = 0.97
RESAMPLE = {16000: (2, 1), 48000: (2, 3), 44100: (320, 441), 32000: (1, 1)}


def resample_taps(up, down):
    """scipy.signal.resample_poly default filter: Kaiser beta 5, half_len 10*max."""
    from scipy.signal import firwin
    max_rate = max(up, down)
    half_len = 10 * max_rate
    return firwin(2 * half_len + 1, 1.0 / max_rate, window=('kaiser', 5.0)) * up, half_len


def resample_direct(x, up, down):
    """Direct form of resample_poly: y[i] = sum_k h[k] * xu[i*down + half_len - k],
    xu the zero-stuffed signal. This is the loop the Swift code runs."""
    x = np.asarray(x, np.float64)
    if (up, down) == (1, 1):
        return x.copy()
    h, half = resample_taps(up, down)
    n_out = -(-len(x) * up // down)
    y = np.zeros(n_out)
    for i in range(n_out):
        j0 = i * down + half
        k = np.arange(len(h))
        j = j0 - k
        ok = (j >= 0) & (j % up == 0) & (j // up < len(x))
        y[i] = np.dot(h[ok], x[j[ok] // up])
    return y


def to_32k(x, sr):
    from scipy.signal import resample_poly
    up, down = RESAMPLE[int(sr)]
    x = np.asarray(x, np.float64)
    return x if up == down else resample_poly(x, up, down)


def mel_basis():
    import torch
    import torchaudio
    m, _ = torchaudio.compliance.kaldi.get_mel_banks(N_MELS, N_FFT, SR, FMIN, FMAX,
                                                     vtln_low=100.0, vtln_high=-500.0,
                                                     vtln_warp_factor=1.0)
    m = torch.nn.functional.pad(m, (0, 1), mode='constant', value=0)
    return m.double().numpy()  # (128, 513)


def hann_symmetric(n=WIN):
    return 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / (n - 1))


def center_window(x, n=N_SAMPLES):
    """Centre crop or centre zero-pad to exactly n samples."""
    x = np.asarray(x)
    out = np.zeros(n, x.dtype)
    if len(x) >= n:
        s = (len(x) - n) // 2
        return x[s:s + n].copy()
    s = (n - len(x)) // 2
    out[s:s + len(x)] = x
    return out


def logmel_ref(x, basis=None):
    """float64 reference log-mel for one 160000-sample 32 kHz window."""
    x = np.asarray(x, np.float64)
    assert x.shape == (N_SAMPLES,)
    basis = mel_basis() if basis is None else basis
    pre = x[1:] - PREEMPH * x[:-1]
    padded = np.pad(pre, N_FFT // 2, mode='reflect')
    win = np.zeros(N_FFT)
    off = (N_FFT - WIN) // 2
    win[off:off + WIN] = hann_symmetric()
    idx = np.arange(N_FRAMES)[:, None] * HOP + np.arange(N_FFT)[None]
    frames = padded[idx] * win
    spec = np.fft.rfft(frames, axis=1)
    power = spec.real ** 2 + spec.imag ** 2  # (500, 513)
    mel = basis @ power.T  # (128, 500)
    return (np.log(mel + 1e-5) + 4.5) / 5.0


class TorchFrontend:
    """Batched float32 front end for training on any torch device."""

    def __init__(self, device):
        import torch
        self.torch = torch
        self.basis = torch.tensor(mel_basis(), dtype=torch.float32, device=device)
        win = np.zeros(N_FFT)
        off = (N_FFT - WIN) // 2
        win[off:off + WIN] = hann_symmetric()
        self.window = torch.tensor(win, dtype=torch.float32, device=device)

    def __call__(self, x):
        torch = self.torch
        pre = x[:, 1:] - PREEMPH * x[:, :-1]
        padded = torch.nn.functional.pad(pre[:, None], (N_FFT // 2, N_FFT // 2), mode='reflect')[:, 0]
        frames = padded.unfold(1, N_FFT, HOP) * self.window  # (B, 500, 1024)
        spec = torch.fft.rfft(frames, dim=-1)
        power = spec.real ** 2 + spec.imag ** 2
        mel = torch.matmul(power, self.basis.T).transpose(1, 2)  # (B, 128, 500)
        return (torch.log(mel + 1e-5) + 4.5) / 5.0


def swift_params():
    """Everything the Swift front end needs, small enough for the labels JSON."""
    basis = mel_basis()
    bands = []
    for row in basis:
        nz = np.nonzero(row)[0]
        start, end = (int(nz[0]), int(nz[-1]) + 1) if len(nz) else (0, 0)
        bands.append({'start': start, 'weights': [float(v) for v in row[start:end]]})
    taps = {}
    for sr in (16000, 48000):
        up, down = RESAMPLE[sr]
        h, half = resample_taps(up, down)
        taps[str(sr)] = {'up': up, 'down': down, 'half_len': half, 'taps': [float(v) for v in h]}
    return {'sample_rate': SR, 'window_samples': N_SAMPLES, 'n_fft': N_FFT, 'win_length': WIN,
            'hop': HOP, 'n_mels': N_MELS, 'n_frames': N_FRAMES, 'preemphasis': PREEMPH,
            'log_offset': 1e-5, 'norm_add': 4.5, 'norm_div': 5.0,
            'window': 'symmetric hann 800 centred in 1024', 'pad': 'reflect 512 both ends',
            'mel_bands': bands, 'resample': taps}
