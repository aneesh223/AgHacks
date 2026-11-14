#!/usr/bin/env python3
"""
BiteCount jar impulse counter.

Counts feeding-activity impulses per minute from a phone recording of a
grain jar, against a control jar. Activity only. This module NEVER claims
species identification from a feeding sound: Mankin 2000 (USDA) showed
that insects of similarly sized species cannot be distinguished easily
from each other by feeding sound. A crunch is a broadband impulse with no
harmonic signature to classify.

Pipeline (identical in spirit to the live browser version jar_live.html):
  1. Load WAV, resample to 48 kHz (the phone recording rate).
  2. Reflection-pad 1 s on each side, so the Hilbert transform sees no
     start/end discontinuity (the edge artifact this removes is measured
     and reported in validation.md).
  3. Butterworth bandpass 1500 to 6000 Hz, 4th order, zero phase offline.
  4. Hilbert envelope, 5 ms smoothing, binned to 10 ms (max per bin).
  5. Rolling threshold over a 1 s window: median + K * MAD, plus an
     absolute floor so digital silence never counts as activity.
  6. Peak detection with a 30 ms refractory period, so one bite is never
     counted twice. A 0.25 s safety margin is trimmed from each clip end.

Labels used in every report this script writes:
  PROVED: measured on data with known ground truth (synthetic impulses).
  COMPUTED: measured on real recordings with no per-impulse ground truth
    (BugByte files, team jar recordings). Counts are reported, accuracy
    is NOT claimed for these.

Usage:
  python3 jar_counter.py count <wav> [wav ...]   count impulses per file
  python3 jar_counter.py validate                synthetic ground-truth test
  python3 jar_counter.py bugbyte <dir>           per-file report on BugByte
  python3 jar_counter.py spectrogram <wav> <png> spectrogram with peaks

No em dashes anywhere in this file, by team rule.
"""

import argparse
import glob
import json
import os
import sys
from fractions import Fraction

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert, find_peaks, resample_poly
from scipy.ndimage import median_filter

# ---------------------------------------------------------------- parameters
# Every number below is recorded in validation.md with its justification.
TARGET_SR = 48000          # phone recording rate (Hz)
BAND_LO = 1500.0           # bandpass low edge (Hz)
BAND_HI = 6000.0           # bandpass high edge (Hz)
FILTER_ORDER = 4           # Butterworth order
SMOOTH_MS = 5.0            # envelope smoothing window (ms)
BIN_MS = 10.0              # envelope bin width for detection (ms)
WINDOW_S = 1.0             # rolling threshold window (s)
K_MAD = 8.0                # threshold = median + K_MAD * MAD
ABS_FLOOR = 0.005          # absolute envelope floor (full scale = 1.0)
REFRACTORY_MS = 30.0       # minimum gap between counted impulses (ms)
MATCH_TOL_MS = 25.0        # validation only: detected vs true match (ms)
PAD_S = 1.0                # reflection padding on each side before filtering.
                           # PROVED necessary: the Hilbert transform treats the
                           # clip as periodic, so the start/end discontinuity
                           # creates an edge artifact whose envelope stays
                           # elevated for about 0.6 s at each end. Reflection
                           # padding makes the signal continuous at the
                           # boundary and removes the artifact at its source.
EDGE_TRIM_S = 0.25         # safety margin trimmed from each clip end after
                           # padding, before detection. The per-minute rate is
                           # computed over the trimmed duration.
BG_RMS = 0.02              # synthetic background RMS (full scale units)

# ------------------------------------------------------------------- loading

def load_wav(path):
    """Load a WAV file, return (sample_rate, float64 mono in [-1, 1])."""
    sr, x = wavfile.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    if x.dtype == np.int16:
        x = x.astype(np.float64) / 32768.0
    elif x.dtype == np.int32:
        x = x.astype(np.float64) / 2147483648.0
    elif x.dtype == np.uint8:
        x = (x.astype(np.float64) - 128.0) / 128.0
    else:
        x = x.astype(np.float64)
    return sr, x


def resample_to_48k(x, sr):
    """Resample to TARGET_SR. Returns (x48k, 48000)."""
    if sr == TARGET_SR:
        return x, sr
    frac = Fraction(TARGET_SR, sr).limit_denominator(1000)
    return resample_poly(x, frac.numerator, frac.denominator), TARGET_SR

# ------------------------------------------------------------------ detector

def bandpass(x, sr, lo=BAND_LO, hi=BAND_HI, order=FILTER_ORDER):
    """Zero-phase Butterworth bandpass. hi is clipped below Nyquist."""
    hi = min(hi, 0.95 * sr / 2.0)
    sos = butter(order, [lo, hi], btype="band", fs=sr, output="sos")
    return sosfiltfilt(sos, x)


def binned_envelope(y, sr):
    """Hilbert envelope, smoothed, binned to BIN_MS by max per bin.

    Returns (env_bins, bin_times_s). Binning to 10 ms matches the live
    browser version and makes the rolling threshold cheap.
    """
    env = np.abs(hilbert(y))
    w = max(1, int(SMOOTH_MS * sr / 1000.0))
    env = np.convolve(env, np.ones(w) / w, mode="same")
    bin_n = max(1, int(BIN_MS * sr / 1000.0))
    n_bins = len(env) // bin_n
    env = env[: n_bins * bin_n].reshape(n_bins, bin_n).max(axis=1)
    times = (np.arange(n_bins) + 0.5) * BIN_MS / 1000.0
    return env, times


def rolling_threshold(env, k=K_MAD, window_s=WINDOW_S):
    """Rolling median + k*MAD threshold, one value per envelope bin."""
    win_bins = max(3, int(round(window_s * 1000.0 / BIN_MS)))
    if win_bins % 2 == 0:
        win_bins += 1
    med = median_filter(env, size=win_bins, mode="nearest")
    mad = median_filter(np.abs(env - med), size=win_bins, mode="nearest")
    thr = med + k * mad
    thr = np.maximum(thr, ABS_FLOOR)
    return thr, med


def detect(env, thr, med):
    """Peak detection on binned envelope. Returns peak bin indices."""
    dist_bins = max(1, int(round(REFRACTORY_MS / BIN_MS)))
    # Prominence floor: half the local threshold rise above the median.
    prom = np.maximum((thr - med) * 0.5, 1e-6)
    peaks, _ = find_peaks(env, height=thr, distance=dist_bins,
                          prominence=prom)
    return peaks


def analyze(x, sr, k=K_MAD):
    """Full pipeline on a raw signal. Returns everything the figure and
    the counter need: peaks, envelope, times, threshold, bandpassed
    signal (trimmed to the analysis window), and durations."""
    x, sr = resample_to_48k(x, sr)
    duration_s = len(x) / sr
    pad_n = int(PAD_S * sr)
    x_pad = np.pad(x, pad_n, mode="reflect")
    y_pad = bandpass(x_pad, sr)
    env_full, times_pad = binned_envelope(y_pad, sr)
    # Compute the rolling threshold on the FULL padded envelope, BEFORE
    # trimming. PROVED necessary: median_filter with mode="nearest"
    # shrinks the MAD near an array edge (repeated edge values), which
    # depresses the threshold and manufactures false alarms just inside
    # the trim boundary. Computing the threshold first gives every bin
    # in the analysis window a full 1 s of real context on both sides.
    thr_full, med_full = rolling_threshold(env_full, k=k)
    # Original clip spans [PAD_S, PAD_S + duration_s] in padded time.
    # Keep the analysis window, then shift back to the clip time base.
    keep = ((times_pad >= PAD_S + EDGE_TRIM_S)
            & (times_pad <= PAD_S + duration_s - EDGE_TRIM_S))
    env = env_full[keep]
    times = times_pad[keep] - PAD_S
    thr = thr_full[keep]
    med = med_full[keep]
    analysis_s = float(times[-1] - times[0]) if len(times) > 1 else 0.0
    peaks = detect(env, thr, med)
    # Bandpassed signal over the analysis window, for the spectrogram.
    i0 = int((PAD_S + EDGE_TRIM_S) * sr)
    i1 = int((PAD_S + duration_s - EDGE_TRIM_S) * sr)
    y = y_pad[i0:i1]
    return {
        "peaks": peaks,
        "peak_times_s": times[peaks] if len(peaks) else np.array([]),
        "peak_amps": env[peaks] if len(peaks) else np.array([]),
        "env": env,
        "times": times,
        "thr": thr,
        "y": y,
        "sr": int(sr),
        "duration_s": float(duration_s),
        "analysis_duration_s": float(analysis_s),
    }


def count_impulses(x, sr, k=K_MAD):
    """Full pipeline on a raw signal. Returns a result dict."""
    a = analyze(x, sr, k=k)
    n = int(len(a["peaks"]))
    analysis_s = a["analysis_duration_s"]
    return {
        "n_impulses": n,
        "duration_s": a["duration_s"],
        "analysis_duration_s": float(analysis_s),
        "impulses_per_min": float(60.0 * n / analysis_s) if analysis_s > 0 else 0.0,
        "peak_times_s": [round(float(t), 3) for t in a["peak_times_s"]],
        "peak_amps": [round(float(v), 4) for v in a["peak_amps"]],
        "median_env": float(np.median(a["env"])),
        "threshold_median": float(np.median(a["thr"])),
        "sr": a["sr"],
    }


def count_file(path, k=K_MAD):
    """Run the pipeline on one WAV file. Returns result dict with name."""
    sr, x = load_wav(path)
    res = count_impulses(x, sr, k=k)
    res["file"] = os.path.basename(path)
    res["input_sr"] = int(sr)
    return res

# ------------------------------------------------------------- synthetic data

def pink_noise(n, rng):
    """Rough 1/f noise via FFT shaping of white noise."""
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n)
    freqs[0] = freqs[1]
    spec = spec / np.sqrt(freqs)
    out = np.fft.irfft(spec, n)
    out = out / (np.sqrt(np.mean(out ** 2)) + 1e-12)
    return out


def make_background(duration_s, sr, seed, rms=BG_RMS):
    """Quiet-room-like background: pink plus white noise at fixed RMS."""
    rng = np.random.default_rng(seed)
    n = int(duration_s * sr)
    bg = 0.5 * pink_noise(n, rng) + 0.5 * rng.standard_normal(n)
    bg = bg / (np.sqrt(np.mean(bg ** 2)) + 1e-12) * rms
    return bg


def impulse_burst(freq_hz, tau_ms, dur_ms, peak_amp, sr):
    """One feeding impulse: damped sinusoid burst."""
    n = int(dur_ms * sr / 1000.0)
    t = np.arange(n) / sr
    env = np.exp(-t / (tau_ms / 1000.0))
    return peak_amp * env * np.sin(2.0 * np.pi * freq_hz * t)


def synth_signal(duration_s=60.0, rate_per_min=60.0, snr_db=12.0,
                 seed=0, sr=TARGET_SR, burst_mode=False):
    """Synthetic jar audio with known impulse times (ground truth).

    SNR definition (recorded in validation.md): 20*log10 of the impulse
    peak amplitude divided by the background RMS, measured on the raw
    signal before filtering. rate_per_min is the true impulse rate.
    In burst_mode, impulses arrive in feeding bouts of 3 to 8 impulses
    spaced 60 to 200 ms apart, which is how real insects feed.
    Returns (signal, true_times_s).
    """
    rng = np.random.default_rng(seed)
    x = make_background(duration_s, sr, seed)
    peak_amp = BG_RMS * 10.0 ** (snr_db / 20.0)
    true_times = []
    if rate_per_min > 0:
        if burst_mode:
            mean_bout = 5.0
            n_bouts = int(round(rate_per_min * duration_s / 60.0 / mean_bout))
            starts = np.sort(rng.uniform(0.5, duration_s - 1.5, size=n_bouts))
            for s in starts:
                n_in = int(rng.integers(3, 9))
                gaps = rng.uniform(0.06, 0.20, size=n_in - 1)
                ts = s + np.concatenate([[0.0], np.cumsum(gaps)])
                true_times.extend([t for t in ts if t < duration_s - 0.1])
        else:
            lam = rate_per_min * duration_s / 60.0
            n = rng.poisson(lam)
            ts = np.sort(rng.uniform(0.1, duration_s - 0.1, size=n))
            # Enforce a 50 ms minimum gap so ground truth is resolvable
            # given the 30 ms refractory period. Gaps below that merge
            # into one count in reality too, and we say so in validation.md.
            keep = []
            last = -1.0
            for t in ts:
                if t - last >= 0.05:
                    keep.append(t)
                    last = t
            true_times = keep
    for t in true_times:
        freq = float(rng.uniform(2000.0, 4500.0))
        tau = float(rng.uniform(3.0, 10.0))
        amp = peak_amp * float(rng.uniform(0.7, 1.3))
        burst = impulse_burst(freq, tau, 40.0, amp, sr)
        i0 = int(t * sr)
        i1 = min(len(x), i0 + len(burst))
        x[i0:i1] += burst[: i1 - i0]
    return x, np.array(true_times)


def evaluate(detected_times, true_times, tol_s=MATCH_TOL_MS / 1000.0):
    """Greedy one-to-one matching of detected to true impulses.

    Returns (precision, recall, n_detected, n_true, n_matched).
    """
    det = sorted(detected_times)
    tru = sorted(true_times)
    used = set()
    matched = 0
    for d in det:
        best, best_dt = None, tol_s
        for j, t in enumerate(tru):
            if j in used:
                continue
            dt = abs(d - t)
            if dt < best_dt:
                best, best_dt = j, dt
        if best is not None:
            used.add(best)
            matched += 1
    prec = matched / len(det) if det else (1.0 if not tru else 0.0)
    rec = matched / len(tru) if tru else 1.0
    return prec, rec, len(det), len(tru), matched

# ---------------------------------------------------------------- validation

def run_validation(seeds=(0, 1, 2, 3, 4), k=K_MAD):
    """Synthetic ground-truth validation. Prints a table, returns rows."""
    print("PROVED validation: synthetic impulses with known ground truth")
    print("SNR = 20*log10(impulse peak / background RMS), raw signal.")
    print("Threshold k = %s (median + k * MAD). Each cell: 60 s clip, mean over %d seeds." % (k, len(seeds)))
    print()
    header = f"{'mode':10s} {'rate/min':>8s} {'SNR dB':>7s} {'prec':>7s} {'rec':>7s} {'count err/min':>13s} {'false/min':>9s}"
    print(header)
    print("-" * len(header))
    rows = []
    for mode in ("uniform", "burst"):
        for rate in (0, 30, 120, 300):
            for snr in ((12,) if rate == 0 else (0, 6, 12, 20)):
                precs, recs, errs, falses = [], [], [], []
                for seed in seeds:
                    x, tru = synth_signal(60.0, rate, snr, seed,
                                          burst_mode=(mode == "burst"))
                    # Ground truth is restricted to the detector's operating
                    # window (edges trimmed), so the comparison is fair.
                    tru = tru[(tru >= EDGE_TRIM_S) & (tru <= 60.0 - EDGE_TRIM_S)]
                    res = count_impulses(x, TARGET_SR, k=k)
                    prec, rec, n_det, n_tru, n_match = evaluate(
                        res["peak_times_s"], list(tru))
                    precs.append(prec)
                    recs.append(rec)
                    errs.append(n_det - n_tru)
                    falses.append(n_det - n_match)
                row = {
                    "mode": mode,
                    "true_rate_per_min": rate,
                    "snr_db": snr,
                    "k_mad": k,
                    "n_seeds": len(seeds),
                    "precision_mean": round(float(np.mean(precs)), 3),
                    "precision_std": round(float(np.std(precs)), 3),
                    "recall_mean": round(float(np.mean(recs)), 3),
                    "recall_std": round(float(np.std(recs)), 3),
                    "count_err_per_min_mean": round(float(np.mean(errs)), 1),
                    "count_err_per_min_std": round(float(np.std(errs)), 1),
                    "false_alarms_per_min_mean": round(float(np.mean(falses)), 2),
                }
                rows.append(row)
                print(f"{mode:10s} {rate:8d} {snr:7d} "
                      f"{row['precision_mean']:7.3f} {row['recall_mean']:7.3f} "
                      f"{row['count_err_per_min_mean']:+13.1f} "
                      f"{row['false_alarms_per_min_mean']:9.2f}")
    return rows

# ------------------------------------------------------------------ figures

def spectrogram_png(path, out_png, title=None):
    """Spectrogram of the bandpassed signal with detected peaks marked."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.signal import spectrogram as spgram

    sr, x = load_wav(path)
    a = analyze(x, sr)
    res = count_impulses(x, sr)
    y = a["y"]
    sr = a["sr"]
    t0 = EDGE_TRIM_S
    f, t, Sxx = spgram(y, sr, nperseg=1024, noverlap=768,
                       scaling="spectrum")
    t = t + t0
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True,
                             gridspec_kw={"height_ratios": [3, 1]})
    Sxx_db = 10 * np.log10(Sxx + 1e-12)
    axes[0].pcolormesh(t, f / 1000.0, Sxx_db, shading="gouraud",
                       cmap="magma", vmin=np.percentile(Sxx_db, 5),
                       vmax=np.percentile(Sxx_db, 99))
    axes[0].set_ylim(0, 8)
    axes[0].set_ylabel("Frequency (kHz)")
    axes[0].set_title(title or os.path.basename(path))
    for pt in res["peak_times_s"]:
        axes[0].axvline(pt, color="cyan", linewidth=0.6, alpha=0.7)
    axes[1].plot(a["times"], a["env"], color="black", linewidth=0.8,
                 label="envelope")
    axes[1].plot(a["times"], a["thr"], color="red", linewidth=0.8,
                 label="threshold")
    axes[1].scatter(res["peak_times_s"], res["peak_amps"], color="cyan",
                    edgecolor="black", s=18, zorder=5, label="impulses")
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Envelope")
    axes[1].legend(loc="upper right", fontsize=8)
    axes[1].set_xlim(t0, a["duration_s"] - EDGE_TRIM_S)
    fig.tight_layout()
    fig.savefig(out_png, dpi=120)
    plt.close(fig)
    return res

# ------------------------------------------------------------------------ CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description="BiteCount jar impulse counter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_count = sub.add_parser("count", help="count impulses in WAV files")
    p_count.add_argument("wavs", nargs="+")
    p_count.add_argument("--json", default=None, help="write JSON report")
    p_count.add_argument("--k", type=float, default=K_MAD,
                         help="threshold in MADs (default %(default)s)")

    p_val = sub.add_parser("validate", help="synthetic ground-truth test")
    p_val.add_argument("--json", default=None, help="write JSON report")
    p_val.add_argument("--k", type=float, default=K_MAD,
                       help="threshold in MADs (default %(default)s)")

    p_bb = sub.add_parser("bugbyte", help="per-file report on a directory")
    p_bb.add_argument("dir")
    p_bb.add_argument("--json", default=None, help="write JSON report")
    p_bb.add_argument("--k", type=float, default=K_MAD,
                      help="threshold in MADs (default %(default)s)")

    p_spec = sub.add_parser("spectrogram", help="spectrogram PNG with peaks")
    p_spec.add_argument("wav")
    p_spec.add_argument("png")

    args = ap.parse_args(argv)

    if args.cmd == "count":
        results = []
        print(f"{'file':34s} {'dur s':>6s} {'n':>5s} {'per min':>8s} {'thr':>7s}")
        for w in args.wavs:
            r = count_file(w, k=args.k)
            results.append(r)
            print(f"{r['file']:34s} {r['duration_s']:6.1f} {r['n_impulses']:5d} "
                  f"{r['impulses_per_min']:8.1f} {r['threshold_median']:7.4f}")
        if args.json:
            json.dump(results, open(args.json, "w"), indent=2)
        return 0

    if args.cmd == "validate":
        rows = run_validation(k=args.k)
        if args.json:
            json.dump(rows, open(args.json, "w"), indent=2)
        return 0

    if args.cmd == "bugbyte":
        files = sorted(glob.glob(os.path.join(args.dir, "*.wav")))
        results = []
        print("COMPUTED counts on BugByte Category A (infested recordings).")
        print("No per-impulse ground truth exists for these files, so no")
        print("accuracy is claimed here. Counts only, per file, per sensor.")
        print(f"{'file':30s} {'sensor':>12s} {'dur':>5s} {'n':>4s} {'per min':>8s}")
        sensor = {
            "accelrw.wav": "accelerometer", "dfaccs11.wav": "accelerometer",
            "piezimm1.wav": "piezo disk", "piezorw1.wav": "piezo disk",
            "pvdfrw1.wav": "PVDF film", "w30khzrw1.wav": "30 kHz ultra",
            "w40khzrw1.wav": "40 kHz ultra", "sz-lm3r1_f3-0s.wav": "microphone",
            "sza-mar1f5-0s.wav": "microphone", "ptr-l-m4r2f4-2s.wav": "microphone",
            "ptr_adu1-72s.wav": "microphone", "roachmoves_m54524.wav": "microphone",
        }
        for f in files:
            r = count_file(f, k=args.k)
            r["sensor"] = sensor.get(r["file"], "unknown")
            results.append(r)
            print(f"{r['file']:30s} {r['sensor']:>12s} {r['duration_s']:5.1f} "
                  f"{r['n_impulses']:4d} {r['impulses_per_min']:8.1f}")
        if args.json:
            json.dump(results, open(args.json, "w"), indent=2)
        return 0

    if args.cmd == "spectrogram":
        res = spectrogram_png(args.wav, args.png)
        print(f"wrote {args.png}: {res['n_impulses']} impulses, "
              f"{res['impulses_per_min']:.1f} per min")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
