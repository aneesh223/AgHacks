#!/usr/bin/env python3
"""Single-device echo timing prototype. SYNTHETIC-tested only.

What this is NOT: acoustic_ranging.py is BeepBeep two-phone ranging.
Each phone hears the OTHER phone's beep directly through the air; no
wall echo is involved. This module is different: ONE device emits a
chirp and records it; the recording holds the direct speaker-to-mic
sound (bleed) and later a reflection off a surface. Neither is the
HC-SR04 sonar, which is a dedicated 40 kHz transducer with its own
timing hardware.

Timing model. Both arrivals sit in the same recording, so the delay
is a sample count on one clock. When the OS actually started the
playback does not matter, because it shifts both arrivals equally.
What remains is a constant offset: the echo path is not exactly
twice the distance (speaker and mic sit apart, the reference point
on the phone is arbitrary) and any part of the chain that treats
the two arrivals differently. This module does NOT treat Apple
reported input or output latency as a time of flight; the offset is
FITTED from recordings at tape-measured distances (calibrate). With
no valid calibration for the same sample rate, route, and chirp,
estimate_range returns range_m None with a reason.

Model (SYNTHETIC tests): delay_s = 2 * d / c + offset_s, c = 343 m/s
ASSUMED (about 20 C air). Matched filter on the raw samples; no
bandpass, denoiser, or neural enhancement touches the timing path.

DESIGN choices for the echo experiment, not measurements:
- Chirp 18 to 22 kHz, 5 ms, Hann window. The 50 ms ranging chirp is
  too long: its own direct bleed covers echoes inside 8.6 m round
  trip, and detect_beeps suppresses peaks within half a chirp.
  4 kHz bandwidth gives a compressed main lobe of about 2 / B = 0.5
  ms. 22 kHz needs a 48 kHz route; 44.1 kHz is rejected.
- Blind guard 1.5 ms after the direct peak (about 0.26 m one way):
  echoes closer than that are not searched.
- Range window up to 3.0 m one way.
- An echo must exceed 6x the median envelope (noise) and 4x the
  chirp's own correlation sidelobe level times the direct peak.
- Ambiguous if a second reflection reaches 0.7 of the strongest.
- Clipped if two or more samples reach 0.99 full scale.

No autonomous stopping, obstacle avoidance, or fusion input uses
this output. Physical accuracy is UNMEASURED; see
docs/AUDIO-CALIBRATION.md. No em dashes in this file, by team rule.
"""

from __future__ import annotations

import argparse
import json
import math
import numbers
import os
import sys
from dataclasses import asdict, dataclass, replace

import numpy as np
from scipy.signal import correlate, find_peaks, hilbert

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acoustic_ranging import SPEED_OF_SOUND, make_chirp  # noqa: E402

MAX_DUR_S = 0.02  # DESIGN ceiling for an echo chirp
MIN_REFERENCES = 3
MAX_RESIDUAL_M = 0.02  # DESIGN calibration consistency tolerance
CAL_KIND = "bitecount-echo-calibration"
CAL_VERSION = 1


def _real(x) -> bool:
    """A finite real number that is not a bool."""
    return (isinstance(x, numbers.Real) and not isinstance(x, (bool, np.bool_))
            and math.isfinite(x))


def _count(x) -> bool:
    """A positive integer that is not a bool."""
    return (isinstance(x, numbers.Integral)
            and not isinstance(x, (bool, np.bool_)) and x > 0)


@dataclass(frozen=True)
class EchoConfig:
    sr: int = 48000
    f0: float = 18000.0
    f1: float = 22000.0
    dur_s: float = 0.005
    guard_s: float = 0.0015
    max_range_m: float = 3.0
    noise_k: float = 6.0
    sidelobe_margin: float = 4.0
    direct_snr_min: float = 20.0
    ambiguity_ratio: float = 0.7
    clip_level: float = 0.99
    period_s: float = 0.25

    def validate(self) -> "EchoConfig":
        vals = asdict(self).values()
        if not all(math.isfinite(float(v)) for v in vals):
            raise ValueError("config values must be finite")
        if self.sr <= 0:
            raise ValueError("sample rate must be positive")
        if not (0.0 < self.f0 < self.f1 <= 0.95 * self.sr / 2.0):
            raise ValueError("band must satisfy 0 < f0 < f1 <= 0.95 Nyquist")
        if not (0.0 < self.dur_s <= MAX_DUR_S):
            raise ValueError(f"duration must be in (0, {MAX_DUR_S}] s")
        if self.guard_s <= 0.0:
            raise ValueError("guard must be positive")
        if self.max_range_m <= self.guard_s * SPEED_OF_SOUND / 2.0:
            raise ValueError("max range must lie beyond the blind guard")
        if self.period_s <= self.max_delay_s() + 2 * self.dur_s:
            raise ValueError("period too short for the range window")
        return self

    def max_delay_s(self) -> float:
        return 2.0 * self.max_range_m / SPEED_OF_SOUND + self.guard_s


def make_echo_chirp(cfg: EchoConfig) -> np.ndarray:
    cfg.validate()
    return make_chirp(sr=cfg.sr, f0=cfg.f0, f1=cfg.f1, dur_s=cfg.dur_s)


def _envelope(rec: np.ndarray, template: np.ndarray) -> np.ndarray:
    return np.abs(hilbert(correlate(rec, template, mode="valid", method="fft")))


def _sidelobe_level(template: np.ndarray, guard: int) -> float:
    env = _envelope(np.concatenate([np.zeros(len(template)), template,
                                    np.zeros(2 * len(template))]), template)
    c = int(np.argmax(env))
    tail = env[c + guard:]
    return float(tail.max() / env[c]) if tail.size else 0.0


def _result(status: str, **kw) -> dict:
    out = {"status": status, "direct_index": None, "echo_index": None,
           "delay_samples": None, "candidates": []}
    out.update(kw)
    return out


def measure_echo_delay(recording, cfg: EchoConfig) -> dict:
    """Direct-to-echo delay in samples for ONE chirp event.

    Status is 'ok' or a rejection reason: nonfinite, too_short,
    clipped, no_direct, window_truncated, no_echo, ambiguous. The
    input array is never modified.
    """
    cfg.validate()
    rec = np.asarray(recording, dtype=np.float64)
    template = make_echo_chirp(cfg)
    n = len(template)
    if rec.ndim != 1 or rec.size < n:
        return _result("too_short")
    if not np.all(np.isfinite(rec)):
        return _result("nonfinite")
    if int(np.count_nonzero(np.abs(rec) >= cfg.clip_level)) >= 2:
        return _result("clipped")
    env = _envelope(rec, template)
    direct = int(np.argmax(env))
    peak = float(env[direct])
    guard = max(1, int(round(cfg.guard_s * cfg.sr)))
    hi = direct + int(math.ceil(cfg.max_delay_s() * cfg.sr))
    outside = np.concatenate([env[: max(0, direct - n)], env[hi + n:]])
    floor = float(np.median(outside if outside.size >= n else env))
    if peak <= 0.0 or peak < cfg.direct_snr_min * floor:
        return _result("no_direct", noise_floor=floor)
    if hi >= env.size:
        return _result("window_truncated", direct_index=direct)
    threshold = max(cfg.noise_k * floor,
                    cfg.sidelobe_margin * _sidelobe_level(template, guard)
                    * peak)
    lobe = max(1, int(2 * cfg.sr / (cfg.f1 - cfg.f0)))
    seg = env[direct + guard: hi + 1]
    idx, _ = find_peaks(seg, height=threshold, distance=lobe)
    cands = sorted(((direct + guard + int(i), float(seg[i])) for i in idx),
                   key=lambda p: p[1], reverse=True)
    info = {"direct_index": direct, "noise_floor": floor,
            "threshold": threshold, "candidates": cands[:5]}
    if not cands:
        return _result("no_echo", **info)
    best = cands[0]
    if any(v >= cfg.ambiguity_ratio * best[1] and abs(i - best[0]) > lobe
           for i, v in cands[1:]):
        return _result("ambiguous", **info)
    info.update(echo_index=best[0], delay_samples=best[0] - direct)
    return _result("ok", **info)


def measure_events(recording, cfg: EchoConfig) -> list[dict]:
    """Split a probe recording into chirp events (direct peaks at least
    half a period apart) and measure each. One event per recording is
    the common synthetic case."""
    whole = measure_echo_delay(recording, cfg)
    if whole["status"] in ("nonfinite", "too_short", "clipped", "no_direct"):
        return [whole]
    rec = np.asarray(recording, dtype=np.float64)
    env = _envelope(rec, make_echo_chirp(cfg))
    half = int(cfg.period_s * cfg.sr / 2)
    directs, _ = find_peaks(env, height=0.5 * env.max(), distance=half)
    if len(directs) <= 1:
        return [whole]
    return [measure_echo_delay(rec[max(0, p - half): p + half], cfg)
            for p in directs]


def calibrate(references, cfg: EchoConfig, route: str,
              data_label: str = "UNVALIDATED") -> dict:
    """Fit offset_s from (tape_distance_m, recording) pairs.

    Needs a non-empty route string, tape distances that are finite,
    strictly positive real numbers (bool rejected), at least 3
    references at 2 or more distinct distances, every reference
    measuring 'ok', and every residual within MAX_RESIDUAL_M. Returns
    metadata with valid False and a reason otherwise.
    """
    cfg.validate()
    references = list(references)
    meta = {
        "kind": CAL_KIND, "version": CAL_VERSION,
        "data_label": data_label, "sample_rate_hz": cfg.sr, "route": route,
        "config": asdict(cfg), "speed_of_sound_mps": SPEED_OF_SOUND,
        "speed_of_sound_label": "ASSUMED",
        "note": ("offset_s is fitted from tape-measured references; it is "
                 "not a reported OS latency and not a time of flight."),
        "valid": False, "reason": None, "offset_s": None, "references": [],
        "residuals_m": [],
    }
    if not isinstance(route, str) or not route:
        meta["reason"] = "invalid_route"
        return meta
    for i, (d, _) in enumerate(references):
        if not (_real(d) and d > 0):
            meta["reason"] = f"invalid_distance:{i}"
            return meta
    for i, (d, rec) in enumerate(references):
        r = _event_delay(measure_events(rec, cfg))
        meta["references"].append(
            {"distance_m": float(d), "delay_samples": r[0], "status": r[1]})
        if r[0] is None:
            meta["reason"] = f"reference_failed:{i}:{r[1]}"
            return meta
    dists = np.array([r["distance_m"] for r in meta["references"]])
    if len(dists) < MIN_REFERENCES:
        meta["reason"] = "need_three_references"
        return meta
    if len(set(np.round(dists, 3))) < 2:
        meta["reason"] = "need_two_distinct_distances"
        return meta
    offset, resid = _fit(dists, [r["delay_samples"] for r in meta["references"]],
                         cfg.sr)
    if not (math.isfinite(offset) and np.all(np.isfinite(resid))):
        meta["reason"] = "nonfinite_fit"
        return meta
    meta.update(offset_s=offset, residuals_m=[float(x) for x in resid],
                max_abs_residual_m=float(np.max(np.abs(resid))))
    if np.max(np.abs(resid)) > MAX_RESIDUAL_M:
        meta["reason"] = "residual_too_large"
        return meta
    meta["valid"] = True
    return meta


def _fit(dists, delay_samples, sr) -> tuple:
    """Least-squares constant offset (s) and per-reference residuals (m)."""
    dists = np.asarray(dists, dtype=np.float64)
    delays = np.asarray(delay_samples, dtype=np.float64) / sr
    offset = float(np.mean(delays - 2.0 * dists / SPEED_OF_SOUND))
    return offset, SPEED_OF_SOUND * (delays - offset) / 2.0 - dists


def _calibration_problem(cal, sr: int, route: str, cfg: EchoConfig,
                         data_label: str):
    """Reason the calibration must not be trusted for this recording, or
    None. Malformed metadata is 'calibration_invalid'; a well formed
    calibration for a different setup keeps its specific mismatch reason.
    The offset is never guessed or repaired, only checked against the
    references it claims to come from."""
    bad = "calibration_invalid"
    if not isinstance(cal, dict):
        return bad
    if "kind" in cal and cal["kind"] != CAL_KIND:
        return bad
    if "version" in cal and not (_count(cal["version"])
                                 and cal["version"] == CAL_VERSION):
        return bad
    if cal.get("valid") is not True:
        return bad
    csr, croute = cal.get("sample_rate_hz"), cal.get("route")
    if not _count(csr) or not isinstance(croute, str) or not croute:
        return bad
    if not isinstance(cal.get("config"), dict):
        return bad
    if not isinstance(cal.get("data_label"), str):
        return bad
    if not (_real(cal.get("speed_of_sound_mps"))
            and cal["speed_of_sound_mps"] == SPEED_OF_SOUND):
        return bad
    off, refs, res = cal.get("offset_s"), cal.get("references"), cal.get(
        "residuals_m")
    if not _real(off) or not isinstance(refs, list) or not isinstance(res, list):
        return bad
    if len(refs) < MIN_REFERENCES or len(res) != len(refs):
        return bad
    if not all(_real(x) and abs(x) <= MAX_RESIDUAL_M for x in res):
        return bad
    dists, delays = [], []
    for r in refs:
        if not isinstance(r, dict) or r.get("status") != "ok":
            return bad
        d, k = r.get("distance_m"), r.get("delay_samples")
        if not (_real(d) and d > 0) or not _count(k):
            return bad
        dists.append(float(d))
        delays.append(int(k))
    if len(set(np.round(dists, 3))) < 2:
        return bad
    fit, resid = _fit(dists, delays, csr)
    if (abs(fit - off) > 0.5 / csr
            or float(np.max(np.abs(resid))) > MAX_RESIDUAL_M):
        return bad
    if csr != sr:
        return "sample_rate_mismatch"
    if croute != route:
        return "route_mismatch"
    if cal["config"] != asdict(cfg):
        return "config_mismatch"
    if cal["data_label"] != data_label:
        return "data_label_mismatch"
    return None


def _event_delay(events: list[dict]) -> tuple:
    """(median delay or None, status) across events. At least half the
    events must be ok and the ok delays must agree within a lobe."""
    ok = [e["delay_samples"] for e in events if e["status"] == "ok"]
    if not ok:
        statuses = [e["status"] for e in events]
        return None, max(set(statuses), key=statuses.count)
    if len(ok) * 2 < len(events):
        return None, "insufficient_valid_events"
    if max(ok) - min(ok) > 24:
        return None, "inconsistent_events"
    return int(round(float(np.median(ok)))), "ok"


def estimate_range(recording, sr: int, route: str, calibration,
                   cfg: EchoConfig, data_label: str = "UNVALIDATED") -> dict:
    """One-way range to the dominant reflector, or range_m None with a
    reason. The delay is reported even when no range is allowed."""
    out = {"range_m": None, "reason": None, "delay_samples": None,
           "status": None, "data_label": data_label, "route": route,
           "sample_rate_hz": sr, "n_events": 0,
           "use": "experiment only; not a safety or fusion input"}
    if sr != cfg.sr:
        out["reason"] = "sample_rate_mismatch"
        return out
    events = measure_events(recording, cfg)
    delay, status = _event_delay(events)
    out.update(delay_samples=delay, status=status, n_events=len(events))
    if calibration is None:
        reason = "uncalibrated"
    else:
        reason = _calibration_problem(calibration, sr, route, cfg, data_label)
    if reason is None and delay is None:
        reason = status
    if reason is None:
        rng = SPEED_OF_SOUND * (delay / sr - calibration["offset_s"]) / 2.0
        if not (math.isfinite(rng)
                and cfg.guard_s * SPEED_OF_SOUND / 2.0 <= rng <= cfg.max_range_m):
            reason = "out_of_range_window"
        else:
            out["range_m"] = float(rng)
    out["reason"] = reason
    return out


def simulate_echo_recording(distance_m, cfg: EchoConfig, *, lead_s=0.02,
                            bias_s=0.0, direct_gain=0.5, echo_gain=0.05,
                            extra_reflections=(), noise_rms=1e-3, pink=False,
                            hum_rms=0.0, duration_s=0.12, seed=0):
    """SYNTHETIC recording: direct chirp at lead_s (the unknown OS
    scheduling delay), echo 2 d / c + bias_s later, optional extra
    reflections (distance_m, gain), noise, and 60 Hz hum."""
    template = make_echo_chirp(cfg)
    rng = np.random.default_rng(seed)
    n_total = int(duration_s * cfg.sr)
    rec = np.zeros(n_total)
    d0 = int(round(lead_s * cfg.sr))
    paths = [(d0, direct_gain)]
    for d, g in ((distance_m, echo_gain),) + tuple(extra_reflections):
        if g:
            at = d0 + int(round((2.0 * d / SPEED_OF_SOUND + bias_s) * cfg.sr))
            paths.append((at, g))
    for at, g in paths:
        if at < 0 or at + len(template) > n_total:
            raise ValueError("path falls outside the simulated recording")
        rec[at: at + len(template)] += g * template
    noise = rng.normal(0.0, 1.0, n_total)
    if pink:
        spec = np.fft.rfft(noise)
        f = np.fft.rfftfreq(n_total, 1.0 / cfg.sr)
        spec[1:] /= np.sqrt(f[1:])
        spec[0] = 0.0
        noise = np.fft.irfft(spec, n_total)
    if noise_rms > 0:
        rec += noise * (noise_rms / np.sqrt(np.mean(noise ** 2)))
    if hum_rms > 0:
        t = np.arange(n_total) / cfg.sr
        rec += hum_rms * math.sqrt(2) * np.sin(2 * np.pi * 60.0 * t)
    return rec


def _read_wav(path):
    import soundfile as sf

    data, sr = sf.read(path, dtype="float64", always_2d=True)
    label = "UNVALIDATED"
    side = os.path.splitext(path)[0] + ".json"
    if os.path.exists(side):
        with open(side) as f:
            label = json.load(f).get("data_label", label)
    return data[:, 0], int(sr), label


def main(argv=None) -> int:
    import soundfile as sf

    ap = argparse.ArgumentParser(description=(
        "Echo probe files and analysis. Writes and reads WAV only; it "
        "never plays audio or opens a microphone."))
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("emit", help="write the probe chirp train WAV")
    e.add_argument("--out", required=True)
    e.add_argument("--repeats", type=int, default=10)
    e.add_argument("--amplitude", type=float, default=0.1)
    s = sub.add_parser("synth", help="write a SYNTHETIC recording")
    s.add_argument("--distance", type=float, required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--bias-s", type=float, default=0.00042)
    s.add_argument("--seed", type=int, default=0)
    c = sub.add_parser("calibrate", help="fit offset from tape references")
    c.add_argument("--ref", action="append", required=True,
                   help="recording.wav:tape_distance_m, repeatable")
    c.add_argument("--route", required=True)
    c.add_argument("--out", required=True)
    a = sub.add_parser("analyze", help="delay and gated range for one WAV")
    a.add_argument("--wav", required=True)
    a.add_argument("--route", required=True)
    a.add_argument("--calibration")
    a.add_argument("--json-out")
    args = ap.parse_args(argv)
    cfg = EchoConfig()

    if args.cmd == "emit":
        if not (0.0 < args.amplitude <= 0.5) or args.repeats < 1:
            ap.error("amplitude must be in (0, 0.5] and repeats >= 1")
        lead = int(0.5 * cfg.sr)
        period = int(cfg.period_s * cfg.sr)
        tmpl = make_echo_chirp(cfg) * args.amplitude
        sig = np.zeros(2 * lead + period * args.repeats)
        for k in range(args.repeats):
            sig[lead + k * period: lead + k * period + len(tmpl)] += tmpl
        sf.write(args.out, sig, cfg.sr, subtype="PCM_24")
        meta = {"kind": "bitecount-echo-probe", "played": False,
                "sample_rate_hz": cfg.sr, "config": asdict(cfg),
                "repeats": args.repeats, "amplitude_fs": args.amplitude,
                "first_chirp_sample": lead, "period_samples": period,
                "label": "DESIGN probe signal; start at low volume"}
        with open(os.path.splitext(args.out)[0] + ".json", "w") as f:
            json.dump(meta, f, indent=2)
        print(json.dumps(meta))
        return 0

    if args.cmd == "synth":
        rec = simulate_echo_recording(args.distance, cfg, bias_s=args.bias_s,
                                      seed=args.seed)
        sf.write(args.out, rec, cfg.sr, subtype="FLOAT")
        with open(os.path.splitext(args.out)[0] + ".json", "w") as f:
            json.dump({"data_label": "SYNTHETIC", "distance_m": args.distance,
                       "bias_s": args.bias_s, "seed": args.seed}, f, indent=2)
        return 0

    if args.cmd == "calibrate":
        refs, labels, srs = [], set(), set()
        for item in args.ref:
            try:
                path, dist = item.rsplit(":", 1)
                dist = float(dist)
            except ValueError:
                print(f"bad --ref {item!r}: need recording.wav:tape_distance_m",
                      file=sys.stderr)
                return 1
            rec, sr, label = _read_wav(path)
            refs.append((dist, rec))
            labels.add(label)
            srs.add(sr)
        if len(labels) != 1 or len(srs) != 1:
            print("references mix data labels or sample rates", file=sys.stderr)
            return 1
        try:
            ccfg = replace(cfg, sr=srs.pop()).validate()
        except ValueError as exc:
            print(f"invalid sample rate for the echo chirp: {exc}",
                  file=sys.stderr)
            return 1
        meta = calibrate(refs, ccfg, route=args.route, data_label=labels.pop())
        with open(args.out, "w") as f:
            json.dump(meta, f, indent=2)
        print(json.dumps({k: meta[k] for k in ("valid", "reason", "offset_s")}))
        return 0 if meta["valid"] else 1

    rec, sr, label = _read_wav(args.wav)
    cal = None
    if args.calibration:
        with open(args.calibration) as f:
            try:
                cal = json.load(f)
            except ValueError:
                cal = "unparseable"  # not a mapping: calibration_invalid
    try:
        acfg = replace(cfg, sr=sr).validate()
    except ValueError:
        acfg = cfg
    res = estimate_range(rec, sr, args.route, cal, acfg, data_label=label)
    text = json.dumps(res, indent=2)
    print(text)
    if args.json_out:
        with open(args.json_out, "w") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
