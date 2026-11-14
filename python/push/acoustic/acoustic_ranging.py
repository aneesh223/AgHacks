#!/usr/bin/env python3
"""Acoustic two-way ranging and acoustic homing, prototype.

Two-way ranging follows BeepBeep (Peng et al., SenSys 2007, PROVED:
1 to 2 cm accuracy over 10+ m on commodity phones). Each phone emits
a near-ultrasound chirp and records continuously. Each recording holds
two beeps: its own (loud, speaker next to mic) and the peer's
(quieter, traveled the air gap). Each phone counts samples between
its own beep and the peer's beep. The emission offset cancels when
the two intervals are averaged:

  I_A = offset + ToF, I_B = -offset + ToF, ToF = (I_A + I_B) / 2.

No clock sync is needed, because each phone measures in its own
sample clock, and software output/input latencies cancel because
both beeps pass through the same recording pipeline on each phone.
The phones exchange their intervals over the existing Wi-Fi link.

The chirp sits at 19 to 21 kHz, above the jar listening band
(1.5 to 6 kHz), so ranging does not disturb the pest ear, and the
pest ear does not false-trigger the chirp detector. The phone
speaker can emit near-ultrasound chirps at 18 to 24 kHz and the mic
records to 24 kHz Nyquist at 48 kHz sampling (PROVED, prior phone
sensor scout). Most adults cannot hear 19 kHz; the on-device test
checks audibility with the team and moves the band up if anyone
hears it.

Acoustic homing is the degraded-mode behavior when position is lost
but the beacon phone sits at or near the hotspot: the robot steers
by the range rate, turning when the range grows. It is slow and
wiggly by design; it is a fallback, not the primary navigation.

Labels: SYNTHETIC means generated data, never a measurement. PROVED
means measured in a cited paper. No em dashes in this file, by team
rule.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.signal import chirp, correlate, find_peaks

SR = 48000
SPEED_OF_SOUND = 343.0
CHIRP_F0 = 19000.0
CHIRP_F1 = 21000.0
CHIRP_DUR_S = 0.05
# DESIGN: a non-own peak counts as the peer's first arrival if it
# reaches this fraction of the strongest non-own peak.
FIRST_ARRIVAL_FRAC = 0.5


def make_chirp(
    sr: int = SR,
    f0: float = CHIRP_F0,
    f1: float = CHIRP_F1,
    dur_s: float = CHIRP_DUR_S,
) -> np.ndarray:
    """Linear up-chirp, Hann windowed so the speaker does not click.

    Raises ValueError on a non-positive rate or duration, a band that
    is not 0 < f0 < f1 < Nyquist, or a chirp shorter than 2 samples.
    """
    vals = (sr, f0, f1, dur_s)
    if not all(math.isfinite(float(v)) for v in vals):
        raise ValueError("chirp parameters must be finite")
    if sr <= 0 or dur_s <= 0:
        raise ValueError("sample rate and duration must be positive")
    if not (0.0 < f0 < f1 < sr / 2.0):
        raise ValueError(
            f"chirp band {f0} to {f1} Hz must satisfy 0 < f0 < f1 < "
            f"Nyquist {sr / 2.0} Hz"
        )
    n = int(sr * dur_s)
    if n < 2:
        raise ValueError("chirp must be at least 2 samples long")
    t = np.arange(n) / sr
    sig = chirp(t, f0=f0, f1=f1, t1=dur_s, method="linear")
    window = np.hanning(n)
    return (sig * window).astype(np.float64)


def detect_beeps(
    recording: np.ndarray, template: np.ndarray, sr: int = SR
) -> list[tuple[int, float]]:
    """Matched-filter detection. Returns (sample_index, peak_value)
    for each detected beep, sorted by sample index. The own beep is
    the loud one; the peer beep is quieter. Detection uses the
    correlation envelope with a minimum separation of one chirp
    length, so one beep is never counted twice.

    A recording shorter than the template holds no complete beep and
    returns []: SciPy 'valid' mode would otherwise swap the inputs and
    report a bogus peak. Non-finite samples raise ValueError, because
    one NaN turns the whole FFT correlation into NaN and would hide
    real beeps without any signal to the caller.
    """
    recording = np.asarray(recording, dtype=np.float64)
    template = np.asarray(template, dtype=np.float64)
    if recording.ndim != 1 or template.ndim != 1 or template.size == 0:
        raise ValueError("recording and template must be non-empty 1-D")
    if not (np.all(np.isfinite(recording)) and np.all(np.isfinite(template))):
        raise ValueError("recording or template has non-finite samples")
    if recording.size < template.size:
        return []
    corr = correlate(recording, template, mode="valid", method="fft")
    env = np.abs(corr)
    if env.size == 0 or env.max() <= 0:
        return []
    # Minimum separation is half a chirp length, not a full one: at
    # short range with a small emission offset the two beeps can sit
    # closer than one chirp length apart (at 1 m with a 0.05 s offset
    # the peaks are 2260 samples apart, less than the 2400-sample
    # chirp). The chirp autocorrelation main lobe is about 1/bandwidth
    # (0.5 ms, 24 samples), so half a chirp of separation still keeps
    # one beep from counting twice.
    # Height threshold is 0.05 of the loudest peak, not 0.15: at 8 m
    # the peer beep arrives at about 0.11 of the own beep's amplitude
    # (spherical spreading), so a 0.15 threshold deletes it. The
    # Hann-windowed chirp keeps autocorrelation sidelobes near -30 dB
    # (0.03), below the 0.05 threshold, so sidelobes do not pass.
    min_dist = max(1, len(template) // 2)
    peaks, props = find_peaks(
        env, height=0.05 * env.max(), distance=min_dist
    )
    return [(int(p), float(env[p])) for p in peaks]


def simulate_two_way_ranging(
    distance_m: float,
    offset_s: float = 0.10,
    snr_db: float = 10.0,
    multipath: bool = False,
    sr: int = SR,
    seed: int = 0,
    reflection_gain: float = 0.3,
) -> dict:
    """Simulate one BeepBeep-style ranging exchange. Returns the
    estimated range and the error. SYNTHETIC throughout.

    The emission offset defaults to 0.10 s and must stay above about
    0.06 s: with offset 0 the two beeps overlap in each recording
    (at 5 m they sit 700 samples apart, inside one chirp length) and
    cannot be separated. The laptop coordinates the offset over
    Wi-Fi: it tells A to emit now and B to emit 100 ms later.

    reflection_gain scales the multipath wall echo relative to the
    direct peer beep (default 0.3, the original fixed value). Raises
    ValueError for a non-finite or negative distance or when either
    beep would fall outside the 1 s recording.
    """
    if not (math.isfinite(distance_m) and math.isfinite(offset_s)):
        raise ValueError("distance and offset must be finite")
    if distance_m < 0.0:
        raise ValueError("distance must be non-negative")
    rng = np.random.default_rng(seed)
    template = make_chirp(sr=sr)
    n_chirp = len(template)
    n_total = sr  # 1 second of audio per device
    tof = distance_m / SPEED_OF_SOUND
    own_at = int(0.2 * sr)
    starts = (own_at, own_at + int((offset_s + tof) * sr),
              own_at + int(offset_s * sr), own_at + int(tof * sr))
    if min(starts) < 0 or max(starts) + n_chirp > n_total:
        raise ValueError(
            "geometry puts a beep outside the 1 s simulated recording"
        )
    peer_amp = max(0.05, 1.0 / (1.0 + distance_m))

    def build_recording(own_sample: int, peer_sample: int) -> np.ndarray:
        rec = np.zeros(n_total)
        rec[own_sample : own_sample + n_chirp] += template * 1.0
        rec[peer_sample : peer_sample + n_chirp] += template * peer_amp
        if multipath:
            # One wall echo of the peer beep, 5 ms late, reflection_gain
            # times the direct peer amplitude (0.3 by default).
            echo_at = peer_sample + int(0.005 * sr)
            if echo_at + n_chirp < n_total:
                rec[echo_at : echo_at + n_chirp] += (
                    template * peer_amp * reflection_gain
                )
        noise_power = 10.0 ** (-snr_db / 10.0) * (peer_amp**2)
        rec = rec + rng.normal(0.0, math.sqrt(noise_power), size=n_total)
        return rec

    # A emits at 0.2 s. B emits offset_s later. A hears its own beep
    # at 0.2 s and B's beep at 0.2 + offset + ToF. B hears its own
    # beep at 0.2 + offset and A's beep at 0.2 + ToF.
    rec_a = build_recording(own_at, own_at + int((offset_s + tof) * sr))
    rec_b = build_recording(
        own_at + int(offset_s * sr), own_at + int(tof * sr)
    )

    def interval(rec: np.ndarray) -> float | None:
        peaks = detect_beeps(rec, template, sr)
        if len(peaks) < 2:
            return None
        # Own beep is the loudest peak. The peer beep is the FIRST
        # arrival among the other peaks that reaches FIRST_ARRIVAL_FRAC
        # of the strongest other peak: a wall echo always arrives after
        # the direct path, and can be louder when the direct path is
        # blocked. If the direct path is weaker than that fraction of
        # the echo, the echo is still picked (stated limitation).
        ranked = sorted(peaks, key=lambda p: p[1], reverse=True)
        own_idx = ranked[0][0]
        others = ranked[1:]
        floor = FIRST_ARRIVAL_FRAC * others[0][1]
        peer_idx = min(p[0] for p in others if p[1] >= floor)
        # detect_beeps suppresses peaks within half a chirp of a
        # stronger one, so a direct arrival a few ms before a louder
        # echo never reaches the list above. Look back over that
        # suppressed span on the envelope, skipping the main lobe
        # (about 2 / bandwidth) and the own beep.
        env = np.abs(correlate(rec, template, mode="valid", method="fft"))
        half = max(1, n_chirp // 2)
        lobe = max(1, int(2 * sr / (CHIRP_F1 - CHIRP_F0)))
        lo = max(0, peer_idx - half)
        if lo <= own_idx < peer_idx:
            lo = own_idx + lobe
        hi = peer_idx - lobe
        if hi > lo:
            hits = np.nonzero(
                env[lo:hi] >= FIRST_ARRIVAL_FRAC * env[peer_idx]
            )[0]
            if hits.size:
                start = lo + int(hits[0])
                peer_idx = start + int(np.argmax(env[start : start + lobe]))
        return (peer_idx - own_idx) / sr

    i_a = interval(rec_a)
    i_b = interval(rec_b)
    if i_a is None or i_b is None:
        return {"estimated_m": None, "error_m": None, "detected": False}
    tof_est = (i_a + i_b) / 2.0
    est = tof_est * SPEED_OF_SOUND
    return {
        "estimated_m": float(est),
        "error_m": float(est - distance_m),
        "detected": True,
    }


def homing_trial(
    beacon: tuple[float, float] = (12.0, 4.0),
    start: tuple[float, float] = (0.0, 0.0),
    start_heading_deg: float = 0.0,
    speed_mps: float = 0.5,
    range_sigma_m: float = 0.15,
    range_hz: float = 2.0,
    arrive_within_m: float = 2.0,
    timeout_s: float = 240.0,
    turn_deg: float = 40.0,
    dt: float = 0.1,
    seed: int = 0,
) -> dict:
    """One acoustic homing run. The robot steers by the range rate:
    every range sample, fit a slope over the last 3 ranges; if the
    range is growing faster than 0.05 m/s, turn left by turn_deg.
    Returns success, time, and path length. SYNTHETIC.
    """
    rng = np.random.default_rng(seed)
    bx, by = beacon
    x, y = start
    heading = math.radians(start_heading_deg)
    range_every = max(1, int(round(1.0 / (range_hz * dt))))
    ranges: list[tuple[float, float]] = []
    path_len = 0.0
    t = 0.0
    steps = int(timeout_s / dt)
    for step in range(steps):
        t = step * dt
        true_range = math.hypot(bx - x, by - y)
        if true_range <= arrive_within_m:
            return {
                "success": True,
                "time_s": float(t),
                "path_len_m": float(path_len),
                "final_range_m": float(true_range),
            }
        if step % range_every == 0:
            measured = true_range + rng.normal(0.0, range_sigma_m)
            ranges.append((t, measured))
            if len(ranges) >= 3:
                ts = np.array([r[0] for r in ranges[-3:]])
                rs = np.array([r[1] for r in ranges[-3:]])
                slope = float(np.polyfit(ts, rs, 1)[0])
                if slope > 0.05:
                    heading += math.radians(turn_deg)
        dx = speed_mps * dt * math.cos(heading)
        dy = speed_mps * dt * math.sin(heading)
        x += dx
        y += dy
        path_len += math.hypot(dx, dy)
    return {
        "success": False,
        "time_s": float(timeout_s),
        "path_len_m": float(path_len),
        "final_range_m": float(math.hypot(bx - x, by - y)),
    }


def main() -> int:
    print("Two-way acoustic ranging, BeepBeep style (SYNTHETIC).")
    print("Chirp 19 to 21 kHz, 50 ms, 48 kHz sampling.")
    print()
    for distance in (1.0, 3.0, 5.0, 8.0):
        for snr in (20.0, 10.0):
            errs = []
            missed = 0
            for seed in range(20):
                r = simulate_two_way_ranging(
                    distance, snr_db=snr, seed=seed
                )
                if not r["detected"]:
                    missed += 1
                else:
                    errs.append(r["error_m"])
            errs = np.array(errs)
            if len(errs) == 0:
                print(f"  {distance:.0f} m, SNR {snr:.0f} dB: "
                      f"no detections in 20 trials")
                continue
            print(
                f"  {distance:.0f} m, SNR {snr:.0f} dB: "
                f"n={len(errs)}, missed={missed}, "
                f"median err {np.median(errs):+.3f} m, "
                f"mean abs err {np.mean(np.abs(errs)):.3f} m, "
                f"max abs err {np.max(np.abs(errs)):.3f} m"
            )
    print()
    print("Offset cancellation check (5 m, SNR 10 dB):")
    for offset in (0.0, 0.10, 0.20, 0.50):
        errs = []
        for seed in range(20):
            r = simulate_two_way_ranging(
                5.0, offset_s=offset, snr_db=10.0, seed=seed
            )
            if r["detected"]:
                errs.append(r["error_m"])
        if len(errs) == 0:
            print(f"  offset {offset:.2f} s: no detections (beeps overlap, "
                  f"expected failure, protocol requires offset)")
            continue
        print(
            f"  offset {offset:.2f} s: median err "
            f"{np.median(np.array(errs)):+.3f} m over {len(errs)} detections"
        )
    print()
    print("Multipath check (5 m, SNR 10 dB, one wall echo):")
    errs = []
    missed = 0
    for seed in range(20):
        r = simulate_two_way_ranging(
            5.0, snr_db=10.0, multipath=True, seed=seed
        )
        if not r["detected"]:
            missed += 1
        else:
            errs.append(r["error_m"])
    print(
        f"  n={len(errs)}, missed={missed}, median err "
        f"{np.median(np.array(errs)):+.3f} m, "
        f"mean abs err {np.mean(np.abs(np.array(errs))):.3f} m"
    )
    print()
    print("Acoustic homing, beacon at (12, 4), robot starts at (0, 0).")
    print("Straight-line distance 12.65 m. Arrive within 2 m.")
    results = [homing_trial(seed=s) for s in range(10)]
    n_ok = sum(1 for r in results if r["success"])
    print(f"  success {n_ok}/10")
    ok_times = [r["time_s"] for r in results if r["success"]]
    ok_paths = [r["path_len_m"] for r in results if r["success"]]
    if ok_times:
        print(
            f"  time to arrive: mean {np.mean(ok_times):.0f} s, "
            f"min {np.min(ok_times):.0f} s, max {np.max(ok_times):.0f} s"
        )
        print(
            f"  path length: mean {np.mean(ok_paths):.1f} m "
            f"(straight line 12.65 m)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
