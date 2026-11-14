"""The real --confirm-classifier: committed pest-sound-m3 through the app pipeline.

Loads apps/ios/Models/PestSound.mlpackage with coremltools (optional, macOS
only, not in requirements.txt) and scores audio with the Python reference of
the app pipeline, python/pest_audio/multiclass/reference.py (imported read
only): check_input, windows_32k (resample to 32 kHz, one 5 s window, a clip of
at most 5 s centre padded), frontend.logmel_ref, then score_logmels
(temperature, mean, the frozen abstain rule, never_name hidden). The one
difference from reference.classify: the mel basis is read from
PestSoundLabels.json input.mel_bands, as the Swift app does, so torchaudio is
not needed.

A Verdict names a class exactly when the model's own rule names it (never a
never-name class). Whether that class confirms a trigger is the Confirmer's
allowlist (confirm.DEFAULT_TARGETS or --confirm-labels, checked here by
parse_targets); anything else is not_a_target:<label> there. Non-finite or
wrong-sized model output raises, which the Confirmer reports as a classifier
error. Every malformed labels file is ClassifierUnavailable, checked before
coremltools is imported.

UNTESTED on a live microphone, outdoors, and on the phone. Field performance
of the model is UNMEASURED; see python/pest_audio/multiclass/README.md.
"""

import json
import os
import time

import numpy as np

from .confirm import NEVER_NAME, Verdict
from .paths import REPO_ROOT

PKG = os.path.join(REPO_ROOT, "apps", "ios", "Models", "PestSound.mlpackage")
LABELS = os.path.join(REPO_ROOT, "apps", "ios", "Models", "PestSoundLabels.json")
MULTICLASS_DIR = os.path.join(REPO_ROOT, "python", "pest_audio", "multiclass")
# DESIGN sanity bounds for the frozen abstain threshold (0.69 today): below
# 0.5 two classes could both pass; above 0.99 the model would almost never answer.
THRESHOLD_BOUNDS = (0.5, 0.99)
INSTALL_HINT = ("coremltools is not installed. It is optional and macOS only; install "
                "it into the repo venv: .venv/bin/python -m pip install coremltools==9.0")


class ClassifierUnavailable(RuntimeError):
    pass


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v)


def validate_labels(labels):
    """Raise ClassifierUnavailable unless labels has every field this module,
    reference.score_logmels and the Core ML call read, well typed."""
    def bad(why):
        raise ClassifierUnavailable("labels file malformed: %s" % why)
    if not isinstance(labels, dict):
        bad("not a JSON object")
    cls = labels.get("classes")
    if not isinstance(cls, list) or not cls:
        bad("classes missing or empty")
    for c in cls:
        if not (isinstance(c, dict) and all(isinstance(c.get(k), str) and c.get(k)
                                            for k in ("label", "display_name", "kind"))):
            bad("class entry needs label, display_name and kind strings")
    names = [c["label"] for c in cls]
    if len(set(names)) != len(names):
        bad("duplicate class labels")
    cal = labels.get("calibration")
    if not isinstance(cal, dict) or not _num(cal.get("temperature")) or cal["temperature"] <= 0:
        bad("calibration.temperature")
    ab = labels.get("abstain")
    # The key must exist (explicit null means always abstain): the reference indexes it.
    if not isinstance(ab, dict) or "threshold" not in ab or not (
            ab["threshold"] is None or _num(ab["threshold"])):
        bad("abstain.threshold")
    thr = ab.get("threshold")
    if thr is not None and not THRESHOLD_BOUNDS[0] <= thr <= THRESHOLD_BOUNDS[1]:
        bad("abstain.threshold %r outside %r (DESIGN)" % (thr, THRESHOLD_BOUNDS))
    nn = ab.get("never_name", [])
    if not isinstance(nn, list) or not all(isinstance(x, str) for x in nn):
        bad("abstain.never_name")
    if not set(NEVER_NAME) <= set(nn):
        bad("abstain.never_name lacks %r" % (NEVER_NAME,))
    co = labels.get("coreml")
    if not isinstance(co, dict) or not all(isinstance(co.get(k), str) for k in ("input", "output")):
        bad("coreml.input and coreml.output")
    inp = labels.get("input")
    if not isinstance(inp, dict) or inp.get("n_fft") != 1024 or inp.get("n_mels") != 128 \
            or inp.get("n_frames") != 500:
        bad("input n_fft, n_mels, n_frames")
    bands = inp.get("mel_bands")
    if not isinstance(bands, list) or len(bands) != 128:
        bad("input.mel_bands")
    for b in bands:
        w = b.get("weights") if isinstance(b, dict) else None
        st = b.get("start") if isinstance(b, dict) else None
        if not (isinstance(st, int) and not isinstance(st, bool) and isinstance(w, list)
                and 0 <= st and st + len(w) <= 513 and all(_num(x) for x in w)):
            bad("input.mel_bands entry")
    return labels


def load_labels(path=LABELS):
    try:
        with open(path, encoding="utf-8") as f:
            labels = json.load(f)
    except (OSError, ValueError) as e:
        raise ClassifierUnavailable("labels file unreadable: %s (%r)" % (path, e))
    return validate_labels(labels)


def parse_targets(text, labels):
    """--confirm-labels: comma separated labels from the labels file, never a
    never-name class. Returns a tuple or raises ClassifierUnavailable."""
    items = [t.strip() for t in str(text).split(",") if t.strip()]
    if not items:
        raise ClassifierUnavailable("--confirm-labels is empty")
    known = [c["label"] for c in labels["classes"]]
    kind = {c["label"]: c["kind"] for c in labels["classes"]}
    never = set(labels["abstain"].get("never_name", [])) | set(NEVER_NAME)
    for t in items:
        if t in never:
            raise ClassifierUnavailable("--confirm-labels: %s is a never-name class" % t)
        if t not in known:
            raise ClassifierUnavailable("--confirm-labels: %s is not a class in %s (classes: %s)"
                                        % (t, os.path.basename(LABELS), ", ".join(known)))
        if kind[t] != "animal":
            raise ClassifierUnavailable("--confirm-labels: %s is not an animal class (kind %s)"
                                        % (t, kind[t]))
    return tuple(dict.fromkeys(items))


def resolve_targets(text):
    """The allowlist for a CLI: DEFAULT_TARGETS, or --confirm-labels checked
    against the labels file. Raises ClassifierUnavailable."""
    from .confirm import DEFAULT_TARGETS
    labels = load_labels()
    if text is None:
        return parse_targets(",".join(DEFAULT_TARGETS), labels)
    return parse_targets(text, labels)


def load_reference():
    """Import reference.py and its frontend from python/pest_audio/multiclass."""
    import sys
    if MULTICLASS_DIR not in sys.path:
        sys.path.append(MULTICLASS_DIR)  # appended: never shadows other modules
    import reference  # noqa: E402
    root = os.path.realpath(MULTICLASS_DIR) + os.sep
    for mod in (reference, reference.fe):
        if not os.path.realpath(mod.__file__).startswith(root):
            raise ImportError("imported %s is not from %s: %s"
                              % (mod.__name__, MULTICLASS_DIR, mod.__file__))
    return reference


def mel_basis_from_labels(labels):
    """(128, 513) mel weights from labels input.mel_bands, as the Swift app reads them."""
    bands = labels["input"]["mel_bands"]
    b = np.zeros((len(bands), labels["input"]["n_fft"] // 2 + 1))
    for i, band in enumerate(bands):
        w = band["weights"]
        b[i, band["start"]:band["start"] + len(w)] = w
    return b


class PestClassifier:
    """Callable (samples, sample_rate) -> Verdict. logits_fn maps a (128, 500)
    float32 log-mel to the model's (K,) logits."""

    def __init__(self, logits_fn, labels, model=None):
        self.ref = load_reference()
        self.logits_fn = logits_fn
        self.labels = labels
        self.model = model or labels.get("model_version", "pest-sound-m3")
        self.basis = mel_basis_from_labels(labels)
        self.k = len(labels["classes"])
        self.display = {c["label"]: c["display_name"] for c in labels["classes"]}
        self.never = set(labels["abstain"].get("never_name", []))
        self.load_s = None

    def logits(self, mel):
        z = np.asarray(self.logits_fn(mel), np.float64).reshape(-1)
        if z.shape != (self.k,):
            raise ValueError("model output has %d values, expected %d" % (z.size, self.k))
        if not np.all(np.isfinite(z)):
            raise ValueError("nonfinite model output")
        return z

    def __call__(self, samples, sample_rate):
        ref = self.ref
        why = ref.check_input(samples, sample_rate)
        if why:
            return Verdict(None, None, None, why)
        mels = [ref.fe.logmel_ref(w, self.basis).astype(np.float32)
                for w in ref.windows_32k(samples, sample_rate)]
        r = ref.score_logmels(mels, self.logits, self.labels)
        if r["abstained"]:
            return Verdict(None, None, None, r["reason"])
        label = r["ranked"][0]["label"]
        if label in self.never:  # score_logmels already abstains; kept as a guard
            return Verdict(None, None, None, "unreliable_class")
        return Verdict(label, self.display[label], float(r["ranked"][0]["probability"]), None)


def load(pkg=PKG, labels_path=LABELS):
    """Load the committed package, or raise ClassifierUnavailable with a clear
    message. Runs one warm-up prediction so a model that cannot predict on this
    machine fails here, before any serial port is opened. load_s is wall seconds
    including the coremltools import."""
    t0 = time.perf_counter()
    labels = load_labels(labels_path)  # before coremltools: a bad file fails fast
    if not os.path.isdir(pkg):
        raise ClassifierUnavailable("Core ML package missing: %s" % pkg)
    try:
        import coremltools as ct
    except ImportError as e:
        raise ClassifierUnavailable(INSTALL_HINT) from e
    try:
        ml = ct.models.MLModel(pkg, compute_units=ct.ComputeUnit.ALL)
    except Exception as e:
        raise ClassifierUnavailable("could not load %s: %r" % (pkg, e))
    meta = dict(getattr(ml, "user_defined_metadata", {}) or {})
    want = [c["label"] for c in labels["classes"]]
    try:
        meta_classes = json.loads(meta.get("classes", "null"))
    except (TypeError, ValueError):
        meta_classes = None
    if meta.get("model_version") != labels.get("model_version") or meta_classes != want:
        raise ClassifierUnavailable("package metadata does not match %s" % labels_path)
    io = labels["coreml"]
    inp, out = io["input"], io["output"]

    def logits_fn(mel):
        x = np.asarray(mel, np.float32)[None, None]
        return np.asarray(ml.predict({inp: x})[out]).reshape(-1)

    try:
        clf = PestClassifier(logits_fn, labels)
        clf.logits(np.zeros((labels["input"]["n_mels"], labels["input"]["n_frames"]),
                            np.float32))
    except Exception as e:
        raise ClassifierUnavailable("Core ML prediction failed on this machine: %r" % (e,))
    clf.load_s = time.perf_counter() - t0
    return clf
