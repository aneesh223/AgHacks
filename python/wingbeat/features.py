"""Shared audio feature extraction for the BiteCount wingbeat classifier.

Single source of truth for every spectrogram parameter, so training and
inference can never silently disagree.

Design notes (all values recorded, nothing hidden):
  SR = 8000 Hz. Mosquito wingbeat fundamentals sit at roughly 200 to 1000 Hz
  with harmonics to about 2 to 3 kHz, so 8 kHz sampling (4 kHz Nyquist) keeps
  the fundamental plus the first few harmonics. This matches the published
  HumBugDB baseline sample rate. Phone audio arrives at 48 kHz and is
  downsampled to 8 kHz on input.
  WIN_SEC = 2.0 s. Long enough to contain many wingbeat cycles and a stable
  tonal estimate, short enough for a live demo to feel instant.
  Log-mel, 64 bins, n_fft 512, hop 256, fmin 50, fmax 4000.
  Output shape per window: (64 mel bins, 63 frames), float32.
  Hop 256 (32 ms per frame) instead of 128: the wingbeat tone is
  quasi-stationary over 2 s, so fine time resolution adds nothing, and the
  halved frame count doubles training speed on the shared CPU. Frequency
  resolution is unchanged (n_fft 512, 64 mel bins), which is what separates
  species.
"""

import numpy as np
import librosa

SR = 8000
WIN_SEC = 2.0
WIN_SAMPLES = int(SR * WIN_SEC)
N_MELS = 64
N_FFT = 512
HOP = 256
FMIN = 50
FMAX = 4000


def load_wav_mono(path, sr=SR):
    """Load any wav as mono float32 at the target sample rate.

    res_type kaiser_fast: the 44.1 kHz HumBugDB files are downsampled to
    8 kHz. Kaiser-fast resampling is far quicker than soxr_hq and preserves
    the 50 to 4000 Hz band we use; the wingbeat tone is unaffected.
    """
    y, _ = librosa.load(path, sr=sr, mono=True, res_type="kaiser_fast")
    return y.astype(np.float32)


def logmel_window(y):
    """Log-mel spectrogram of one exactly WIN_SEC window.

    y: float32 array of length WIN_SAMPLES. Returns float32 (N_MELS, 63).
    """
    assert len(y) == WIN_SAMPLES, f"window must be {WIN_SAMPLES} samples, got {len(y)}"
    S = librosa.feature.melspectrogram(
        y=y, sr=SR, n_fft=N_FFT, hop_length=HOP,
        n_mels=N_MELS, fmin=FMIN, fmax=FMAX, power=2.0,
    )
    logS = librosa.power_to_db(S, ref=np.max, top_db=80.0)
    # Normalize to [0, 1] so the CNN sees a stable input range.
    logS = (logS + 80.0) / 80.0
    return logS.astype(np.float32)


def windows_from_audio(y, hop_sec=1.0, pad_short=True):
    """Split audio into 2.0 s windows.

    Returns a list of float32 arrays, each WIN_SAMPLES long.
    hop_sec 1.0 gives 50 percent overlap (training augmentation).
    hop_sec 2.0 gives non-overlapping windows (evaluation).
    If the audio is shorter than one window and pad_short is True, the audio
    is zero-padded to one window instead of being dropped.
    """
    hop = int(hop_sec * SR)
    out = []
    if len(y) < WIN_SAMPLES:
        if pad_short:
            padded = np.zeros(WIN_SAMPLES, dtype=np.float32)
            padded[: len(y)] = y
            out.append(padded)
        return out
    start = 0
    while start + WIN_SAMPLES <= len(y):
        out.append(y[start : start + WIN_SAMPLES].astype(np.float32))
        start += hop
    return out


def mel_batch(windows):
    """Compute log-mel for a list of windows. Returns (N, 1, 64, 63) float32."""
    feats = np.stack([logmel_window(w) for w in windows]).astype(np.float32)
    return feats[:, None, :, :]
