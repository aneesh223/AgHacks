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

A Verdict names a class only when the model's own rule names it and its kind
is "animal" in the labels file. A named background class (human, wind, rain,
machinery, other background) is No call with reason background_class:<label>,
because it does not confirm a pest sound. Non-finite or wrong-sized model
output raises, which the Confirmer reports as a classifier error.

UNTESTED on a live microphone, outdoors, and on the phone. Field performance
of the model is UNMEASURED; see python/pest_audio/multiclass/README.md.
"""

import json
import os
import time

import numpy as np

from .confirm import Verdict
from .paths import REPO_ROOT

PKG = os.path.join(REPO_ROOT, "apps", "ios", "Models", "PestSound.mlpackage")
LABELS = os.path.join(REPO_ROOT, "apps", "ios", "Models", "PestSoundLabels.json")
MULTICLASS_DIR = os.path.join(REPO_ROOT, "python", "pest_audio", "multiclass")
TARGET_KIND = "animal"
INSTALL_HINT = ("coremltools is not installed. It is optional and macOS only; install "
                "it into the repo venv: .venv/bin/python -m pip install coremltools==9.0")


class ClassifierUnavailable(RuntimeError):
    pass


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
        self.kind = {c["label"]: c["kind"] for c in labels["classes"]}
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
        if self.kind.get(label) != TARGET_KIND:
            return Verdict(None, None, None, "background_class:" + label)
        return Verdict(label, self.display[label], float(r["ranked"][0]["probability"]), None)


def load(pkg=PKG, labels_path=LABELS):
    """Load the committed package, or raise ClassifierUnavailable with a clear
    message. Runs one warm-up prediction so a model that cannot predict on this
    machine fails here, before any serial port is opened. load_s is wall seconds
    including the coremltools import."""
    t0 = time.perf_counter()
    try:
        import coremltools as ct
    except ImportError as e:
        raise ClassifierUnavailable(INSTALL_HINT) from e
    if not os.path.isdir(pkg):
        raise ClassifierUnavailable("Core ML package missing: %s" % pkg)
    try:
        with open(labels_path, encoding="utf-8") as f:
            labels = json.load(f)
    except (OSError, ValueError) as e:
        raise ClassifierUnavailable("labels file unreadable: %s (%r)" % (labels_path, e))
    try:
        ml = ct.models.MLModel(pkg, compute_units=ct.ComputeUnit.ALL)
    except Exception as e:
        raise ClassifierUnavailable("could not load %s: %r" % (pkg, e))
    meta = dict(getattr(ml, "user_defined_metadata", {}) or {})
    want = [c["label"] for c in labels["classes"]]
    if meta.get("model_version") != labels.get("model_version") or \
            json.loads(meta.get("classes", "null")) != want:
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
