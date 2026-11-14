"""Python reference of the on-phone pipeline that PestSound.swift implements.

classify(samples, sample_rate) -> dict with ranked calibrated probabilities.
DESIGN: mono float input at 16 or 48 kHz (32 kHz also accepted), 1 to 30 s,
resample_poly to 32 kHz, non-overlapping 5 s windows from the start (a clip of at
most 5 s is centre zero-padded, a trailing partial window is dropped), log-mel,
Core ML or torch logits, softmax(logits / T), mean over windows, then the frozen
abstain rule.
"""
import numpy as np

import frontend as fe

MAX_WINDOWS = 6


def windows_32k(samples, sample_rate):
    x = np.asarray(samples, np.float64)
    y = fe.to_32k(x, sample_rate)  # equals resample_direct (test_frontend_augment)
    if len(y) <= fe.N_SAMPLES:
        return [fe.center_window(y)]
    n = min(MAX_WINDOWS, len(y) // fe.N_SAMPLES)
    return [y[i * fe.N_SAMPLES:(i + 1) * fe.N_SAMPLES] for i in range(n)]


def check_input(samples, sample_rate):
    x = np.asarray(samples, np.float64)
    if int(sample_rate) not in (16000, 32000, 48000) or sample_rate != int(sample_rate):
        return 'unsupported_sample_rate'
    if len(x) == 0:
        return 'empty'
    if not np.isfinite(x).all():
        return 'nonfinite_samples'
    if len(x) / sample_rate < 1.0:
        return 'too_short'
    if len(x) / sample_rate > 30.0:
        return 'too_long'
    if np.max(np.abs(x)) < 1e-4:
        return 'silent'
    return None


def classify(samples, sample_rate, logits_fn, labels):
    """logits_fn maps a (128, 500) float32 log-mel to a (K,) logit vector."""
    reason = check_input(samples, sample_rate)
    if reason:
        return {'ranked': [], 'abstained': True, 'reason': reason}
    basis = fe.mel_basis()
    mels = [fe.logmel_ref(w, basis).astype(np.float32) for w in windows_32k(samples, sample_rate)]
    return score_logmels(mels, logits_fn, labels)


def score_logmels(mels, logits_fn, labels):
    """Mirror of PestSoundClassifier.score(logmelWindows:). never_name classes are removed
    from ranked everywhere (never displayed); if one was the top class the result abstains
    with unreliable_class. Remaining probabilities stay as calibrated."""
    T = labels['calibration']['temperature']
    probs = []
    for m in mels:
        z = np.asarray(logits_fn(m), np.float64) / T
        e = np.exp(z - z.max())
        probs.append(e / e.sum())
    p = np.mean(probs, 0)
    order = np.argsort(-p, kind='stable')
    hidden = set(labels['abstain'].get('never_name', []))
    names = [labels['classes'][i]['label'] for i in range(len(p))]
    ranked = [{'label': names[i], 'probability': float(p[i])} for i in order if names[i] not in hidden]
    thr = labels['abstain']['threshold']
    if thr is None:
        return {'ranked': ranked, 'abstained': True, 'reason': 'no_validated_threshold'}
    if names[order[0]] in hidden:
        return {'ranked': ranked, 'abstained': True, 'reason': 'unreliable_class'}
    if p[order[0]] < thr:
        return {'ranked': ranked, 'abstained': True, 'reason': 'below_threshold'}
    return {'ranked': ranked, 'abstained': False, 'reason': None}
