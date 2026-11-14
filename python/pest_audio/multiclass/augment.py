"""Waveform augmentation on batched torch tensors (B, N) at 32 kHz.

DESIGN ranges (recorded in the training config):
  background mix at SNR uniform in [-5, 30] dB, gain uniform in [-20, 10] dB,
  circular time shift up to the full window, simulated phone bandwidth
  (8 kHz lowpass as a 16 kHz recording, random 4 to 12 kHz lowpass, 80 to 300 Hz highpass).
All noise used in training comes from training-split noise sources only.
"""
import torch


def power(x):
    return (x * x).mean(dim=-1, keepdim=True)


def mix_at_snr(signal, noise, snr_db):
    """signal, noise: (B, N); snr_db: (B,) tensor. Returns signal + scaled noise with
    10 log10(P_signal / P_noise_scaled) == snr_db (signals with zero power get no noise)."""
    snr_db = torch.as_tensor(snr_db, dtype=signal.dtype, device=signal.device).reshape(-1, 1)
    ps, pn = power(signal), power(noise).clamp_min(1e-12)
    scale = torch.sqrt(ps / (pn * 10 ** (snr_db / 10)))
    return signal + noise * scale


def gain_db(x, db):
    db = torch.as_tensor(db, dtype=x.dtype, device=x.device).reshape(-1, 1)
    return x * 10 ** (db / 20)


def time_shift(x, shifts):
    return torch.stack([torch.roll(row, int(s)) for row, s in zip(x, shifts)])


def band_limit(x, sr, low_hz=None, high_hz=None):
    """Brick-wall FFT band limit per row. low_hz/high_hz: (B,) tensors or None; use 0
    or values >= sr/2 to disable per row."""
    spec = torch.fft.rfft(x, dim=-1)
    freqs = torch.fft.rfftfreq(x.shape[-1], 1.0 / sr).to(x.device)[None]
    keep = torch.ones_like(spec.real, dtype=torch.bool)
    if high_hz is not None:
        keep &= freqs <= torch.as_tensor(high_hz, device=x.device, dtype=freqs.dtype).reshape(-1, 1)
    if low_hz is not None:
        keep &= freqs >= torch.as_tensor(low_hz, device=x.device, dtype=freqs.dtype).reshape(-1, 1)
    return torch.fft.irfft(spec * keep, n=x.shape[-1], dim=-1)


def phone_bandwidth(x, sr, gen):
    """Random phone channel: p 0.3 lowpass 8 kHz (16 kHz capture), p 0.2 lowpass
    uniform 4 to 12 kHz, else none; p 0.5 highpass uniform 80 to 300 Hz."""
    b = x.shape[0]
    u = torch.rand(b, generator=gen)
    high = torch.full((b,), float(sr))
    high[u < 0.3] = 8000.0
    mid = (u >= 0.3) & (u < 0.5)
    high[mid] = 4000.0 + 8000.0 * torch.rand(int(mid.sum()), generator=gen)
    low = torch.where(torch.rand(b, generator=gen) < 0.5,
                      80.0 + 220.0 * torch.rand(b, generator=gen), torch.zeros(b))
    return band_limit(x, sr, low.to(x.device), high.to(x.device))


def synthetic_wind(b, n, sr, gen):
    """SYNTHETIC wind-like noise: integrated white noise (brown), lowpassed at a random
    150 to 800 Hz, with slow random gusts. Shape (b, n), unit RMS per row."""
    white = torch.randn(b, n, generator=gen)
    brown = torch.cumsum(white, dim=-1)
    brown = brown - brown.mean(dim=-1, keepdim=True)
    cut = 150.0 + 650.0 * torch.rand(b, generator=gen)
    x = band_limit(brown, sr, torch.full((b,), 20.0), cut)
    t = torch.arange(n) / sr
    rate = 0.2 + 0.8 * torch.rand(b, 1, generator=gen)
    phase = 6.283 * torch.rand(b, 1, generator=gen)
    gust = 1.0 + 0.6 * torch.sin(6.283 * rate * t[None] + phase)
    x = x * gust
    return x / power(x).sqrt().clamp_min(1e-9)


def mix_without_clipping(signal, noise, snr_db, peak=0.999):
    """Evaluation mix: mix_at_snr, then scale each whole mixture down (never clip) so its
    peak is at most `peak`. Signal and noise share the gain, so the SNR the model hears
    equals snr_db. Returns (mixture, gain) with gain (B,) in (0, 1]."""
    out = mix_at_snr(signal, noise, snr_db)
    top = out.abs().amax(dim=-1)
    gain = torch.where(top > peak, peak / top.clamp_min(1e-12), torch.ones_like(top))
    return out * gain[:, None], gain


def speaker_band(x, sr, gen):
    """Small loudspeaker channel: highpass uniform 200 to 450 Hz, lowpass uniform 6 to 10 kHz."""
    b = x.shape[0]
    low = 200.0 + 250.0 * torch.rand(b, generator=gen)
    high = 6000.0 + 4000.0 * torch.rand(b, generator=gen)
    return band_limit(x, sr, low.to(x.device), high.to(x.device))


def random_reverb(x, sr, gen):
    """Mild reverb: per row a seeded exponentially decaying noise tail, RT60 uniform 0.2 to
    0.7 s, wet energy uniform -12 to -3 dB relative to the kept direct path."""
    b, n = x.shape
    out = []
    for i in range(b):
        rt = 0.2 + 0.5 * float(torch.rand(1, generator=gen))
        m = int(rt * sr)
        t = torch.arange(m) / sr
        tail = torch.randn(m, generator=gen) * torch.exp(-6.91 * t / rt)
        tail[0] = 0.0
        wet = -12.0 + 9.0 * float(torch.rand(1, generator=gen))
        tail = tail * torch.sqrt(10 ** (torch.tensor(wet) / 10) / (tail * tail).sum())
        tail[0] = 1.0
        L = n + m
        y = torch.fft.irfft(torch.fft.rfft(x[i].cpu(), L) * torch.fft.rfft(tail, L), L)[:n]
        out.append(y)
    return torch.stack(out).to(x.device)
