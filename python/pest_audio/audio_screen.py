"""Broad insect acoustic presence vs background screen (ESC-50 subset).

Scope: answers one question about a short clip: does it sound like
insects (ESC-50 categories insects, crickets) or like one of eight
predeclared background categories? It is NOT species ID, NOT crop pest
ID (Illinois or otherwise), and NOT pesticide or treatment advice.
Scores are raw model scores, not calibrated probabilities.

Commands (run from the repo root):
  .venv/bin/python python/pest_audio/audio_screen.py fetch --data-dir python/pest_audio/data
  .venv/bin/python python/pest_audio/audio_screen.py train --data-dir python/pest_audio/data \
      --out-dir python/pest_audio/models/esc50_local
  .venv/bin/python python/pest_audio/audio_screen.py infer \
      --model-dir python/pest_audio/models/esc50_local --audio clip.wav

Splits are the official ESC-50 folds: 1, 2, 3 train, 4 validation,
5 test. Whole clips only, never random windows. See README.md.
"""

import argparse
import concurrent.futures
import csv
import hashlib
import importlib.util
import inspect
import io
import json
import os
import platform
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from math import gcd
from pathlib import Path

import numpy as np

MODULE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = MODULE_DIR / "data"
WINGBEAT_TRAIN = MODULE_DIR.parent / "wingbeat" / "train.py"

# ---------------------------------------------------------------- source
REPO = "karolpiczak/ESC-50"
API_COMMIT_URL = f"https://api.github.com/repos/{REPO}/commits/master"
API_TREE_URL = "https://api.github.com/repos/" + REPO + "/git/trees/{sha}?recursive=1"
RAW_BASE = f"https://raw.githubusercontent.com/{REPO}"
ALLOWED_HOSTS = {"api.github.com", "raw.githubusercontent.com"}
META_FILES = {"esc50.csv": "meta/esc50.csv", "LICENSE": "LICENSE", "README.md": "README.md"}
CSV_HEADER = ["filename", "fold", "target", "category", "esc10", "src_file", "take"]
USER_AGENT = "pest-audio-fetch/1"

# ------------------------------------------------- task definition (DESIGN)
POSITIVE_CATEGORIES = ("insects", "crickets")
NEGATIVE_CATEGORIES = ("rain", "wind", "engine", "chainsaw", "footsteps",
                       "hand_saw", "pouring_water", "thunderstorm")
CATEGORY_TARGETS = {"insects": 7, "crickets": 13, "rain": 10, "wind": 16,
                    "engine": 44, "chainsaw": 41, "footsteps": 25,
                    "hand_saw": 49, "pouring_water": 17, "thunderstorm": 19}
CLASS_NAMES = ["background", "insect_sound_present"]
TRAIN_FOLDS, VAL_FOLDS, TEST_FOLDS = (1, 2, 3), (4,), (5,)
SCOPE = ("Broad insect acoustic presence vs background screen trained on an "
         "ESC-50 subset. Not species ID, not crop pest ID, not pesticide or "
         "treatment advice.")
SCORE_KIND = "raw model score in [0, 1]; NOT a calibrated probability"

# --------------------------------------------------- features (DESIGN)
SR = 16000
CLIP_SEC = 5.0
TARGET_SAMPLES = int(SR * CLIP_SEC)
MIN_SEC, MAX_SEC = 1.0, 30.0
MIN_INPUT_SR = 16000
N_MELS, N_FFT, HOP = 64, 512, 512
FMIN, FMAX, TOP_DB = 50.0, 8000.0, 80.0
N_FRAMES = 1 + TARGET_SAMPLES // HOP
SILENT_PEAK = 1e-4
CLIP_LEVEL = 0.999
CLIP_FRACTION_MAX = 0.001
FEATURE_SPEC = {
    "sample_rate": SR, "mono": "channel mean", "resample": "scipy.signal.resample_poly up/down by gcd",
    "segment_sec": CLIP_SEC, "segment_rule": "one center segment; inputs of 1 to 5 s zero padded symmetrically",
    "min_input_sec": MIN_SEC, "max_input_sec": MAX_SEC, "min_input_sample_rate": MIN_INPUT_SR,
    "n_mels": N_MELS, "n_fft": N_FFT, "hop_length": HOP, "fmin": FMIN, "fmax": FMAX,
    "power": 2.0, "center": True, "pad_mode": "constant",
    "db": "librosa.power_to_db ref=np.max top_db=80", "scale": "(db + 80) / 80 clipped to [0, 1]",
    "shape": [N_MELS, N_FRAMES], "silent_peak_below": SILENT_PEAK,
    "clipped_if_fraction_at_or_above_0.999_exceeds": CLIP_FRACTION_MAX,
}
# metadata only, describes existing dtypes; there is no single global precision
NUMERIC_PRECISION = {
    "cnn_precision": "float32",
    "logistic_precision": "float64",
    "logmel_cache_precision": "float32",
    "precision_scope": ("CNN training and scoring in float32; logistic summary features, scaler and "
                        "LogisticRegression arithmetic in float64; log-mel features and cache stored float32"),
}

# ------------------------------------------------ policy (DESIGN)
BACKGROUND_CUTOFF = 0.10
TARGET_PRECISION = 0.90
MIN_PREDICTED_POSITIVES = 3
FORCED_CUTOFF = 0.5
SEEDS = (0, 1, 2)
EPOCHS, PATIENCE, BATCH, LR, WEIGHT_DECAY, THREADS = 25, 5, 16, 1e-3, 1e-4, 4
SNRS_DB = (-5, 0, 5, 10)

CARD_SCHEMA = "bitecount.pest_audio.inference/v1"
LOGISTIC_SCHEMA = "bitecount.pest_audio.logistic/v1"
MANIFEST_SCHEMA = "bitecount.pest_audio.data_manifest/v1"
CACHE_SCHEMA = "bitecount.pest_audio.feature_cache/v1"
N_SUMMARY = 2 * N_MELS

FILENAME_RE = re.compile(r"([1-5])-([0-9]+)-([A-Z])-([0-9]{1,2})\.wav")
URL_RE = re.compile(r"https://raw\.githubusercontent\.com/karolpiczak/ESC-50/([0-9a-f]{40})/audio/([^/]+)")
LICENSE_LINE_RE = re.compile(r"^- \[([1-5]-[0-9]+-[A-Z]\.ogg)\]: (.+?)\s*$")
SAFE_NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
HEX64, HEX40 = re.compile(r"[0-9a-f]{64}"), re.compile(r"[0-9a-f]{40}")
REQUIRED_ROW_KEYS = ("filename", "url", "sha256", "git_blob_sha1", "bytes", "src_file",
                     "take", "target", "category", "fold", "label",
                     "attribution_key", "attribution")


# ================================================================ helpers
def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def atomic_write_bytes(path, data):
    """Write via an owned temp file in the same dir, then rename. Temp is always cleaned."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".part-{path.name}-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path, obj):
    atomic_write_bytes(path, (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=True,
                                         allow_nan=False) + "\n").encode())


def _strict_json_load(path):
    def bad_constant(name):
        raise ValueError(f"non-finite JSON constant {name} in {Path(path).name}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f, parse_constant=bad_constant)


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _require_under(path, root):
    p, r = Path(path).resolve(), Path(root).resolve()
    if p != r and r not in p.parents:
        raise ValueError(f"{p} must be {r} or inside it")


# ================================================================ manifest
def attribution_key(filename):
    """ESC-50 LICENSE keys omit the target and use .ogg: 1-100032-A-0.wav -> 1-100032-A.ogg."""
    m = FILENAME_RE.fullmatch(filename)
    if not m:
        raise ValueError(f"not an ESC-50 clip filename: {filename!r}")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}.ogg"


def parse_license_attributions(text):
    """Map '<fold>-<src>-<take>.ogg' to {'text', 'license'} from the ESC-50 LICENSE."""
    out = {}
    for line in text.splitlines():
        m = LICENSE_LINE_RE.match(line)
        if not m:
            continue
        key, body = m.group(1), m.group(2)
        if key in out:
            raise ValueError(f"duplicate attribution key {key}")
        lic = re.search(r"\[([^\]]+)\]$", body)
        out[key] = {"text": body, "license": lic.group(1) if lic else None}
    return out


def validate_manifest(rows, check_files=False, data_dir=None):
    """Strict checks on manifest rows. Raises ValueError on the first problem.

    Returns a COMPUTED summary of counts per fold, label, category, source.
    """
    if not rows:
        raise ValueError("manifest has no rows")
    seen_fn, seen_sha, src_folds, src_labels, commits = set(), set(), {}, {}, set()
    for r in rows:
        missing = [k for k in REQUIRED_ROW_KEYS if k not in r]
        if missing:
            raise ValueError(f"row missing keys {missing}: {r.get('filename')!r}")
        fn = r["filename"]
        if not isinstance(fn, str) or os.path.basename(fn) != fn or "/" in fn or "\\" in fn:
            raise ValueError(f"filename is not a safe basename: {fn!r}")
        m = FILENAME_RE.fullmatch(fn)
        if not m:
            raise ValueError(f"filename is not an exact ESC-50 clip name: {fn!r}")
        if not _is_int(r["fold"]) or r["fold"] not in (1, 2, 3, 4, 5):
            raise ValueError(f"fold must be an int in 1..5: {fn}")
        if r["fold"] != int(m.group(1)):
            raise ValueError(f"fold disagrees with filename: {fn}")
        if r["src_file"] != m.group(2) or r["take"] != m.group(3):
            raise ValueError(f"src_file/take disagree with filename: {fn}")
        cat = r["category"]
        if cat not in CATEGORY_TARGETS:
            raise ValueError(f"category not predeclared: {cat!r} ({fn})")
        if not _is_int(r["target"]) or r["target"] != CATEGORY_TARGETS[cat] or r["target"] != int(m.group(4)):
            raise ValueError(f"target disagrees with category or filename: {fn}")
        want = 1 if cat in POSITIVE_CATEGORIES else 0
        if not _is_int(r["label"]) or r["label"] != want:
            raise ValueError(f"label disagrees with category: {fn}")
        um = URL_RE.fullmatch(r["url"]) if isinstance(r["url"], str) else None
        if not um or um.group(2) != fn:
            raise ValueError(f"url is not a pinned commit URL for this file: {fn}")
        commits.add(um.group(1))
        if not isinstance(r["sha256"], str) or not HEX64.fullmatch(r["sha256"]):
            raise ValueError(f"bad sha256: {fn}")
        if not isinstance(r["git_blob_sha1"], str) or not HEX40.fullmatch(r["git_blob_sha1"]):
            raise ValueError(f"bad git_blob_sha1: {fn}")
        if not _is_int(r["bytes"]) or r["bytes"] <= 0:
            raise ValueError(f"bad bytes: {fn}")
        if r["attribution_key"] != attribution_key(fn):
            raise ValueError(f"attribution_key must omit target and use .ogg: {fn}")
        if not isinstance(r["attribution"], str) or not r["attribution"].strip():
            raise ValueError(f"missing attribution: {fn}")
        if fn in seen_fn:
            raise ValueError(f"duplicate filename: {fn}")
        if r["sha256"] in seen_sha:
            raise ValueError(f"duplicate audio content (sha256): {fn}")
        seen_fn.add(fn)
        seen_sha.add(r["sha256"])
        src_folds.setdefault(r["src_file"], set()).add(r["fold"])
        src_labels.setdefault(r["src_file"], set()).add(r["label"])
    if len(commits) != 1:
        raise ValueError(f"rows must come from exactly one pinned commit, got {sorted(commits)}")
    leaks = sorted(s for s, f in src_folds.items() if len(f) > 1)
    if leaks:
        raise ValueError(f"src_file appears in more than one fold (source leak): {leaks[:10]}")
    mixed = sorted(s for s, lab in src_labels.items() if len(lab) > 1)
    if mixed:
        raise ValueError(f"src_file has both labels: {mixed[:10]}")
    folds = {}
    for fold in (1, 2, 3, 4, 5):
        fr = [r for r in rows if r["fold"] == fold]
        pos = [r for r in fr if r["label"] == 1]
        neg = [r for r in fr if r["label"] == 0]
        if not pos or not neg:
            raise ValueError(f"fold {fold} lacks positive or negative support")
        folds[str(fold)] = {
            "clips_positive": len(pos), "clips_negative": len(neg),
            "sources_positive": len({r["src_file"] for r in pos}),
            "sources_negative": len({r["src_file"] for r in neg}),
        }
    if check_files:
        if data_dir is None:
            raise ValueError("check_files needs data_dir")
        audio = Path(data_dir) / "audio"
        for r in rows:
            p = audio / r["filename"]
            if p.is_symlink() or not p.is_file():
                raise ValueError(f"missing or non-regular audio file: {r['filename']}")
            data = p.read_bytes()
            if len(data) != r["bytes"]:
                raise ValueError(f"bytes mismatch: {r['filename']}")
            if sha256_bytes(data) != r["sha256"]:
                raise ValueError(f"sha256 mismatch: {r['filename']}")
            if git_blob_sha1(data) != r["git_blob_sha1"]:
                raise ValueError(f"git blob sha1 mismatch: {r['filename']}")
    cats = {}
    for r in rows:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    return {"n_clips": len(rows), "n_sources": len(src_folds), "commit": commits.pop(),
            "per_fold": folds, "per_category": dict(sorted(cats.items())),
            "files_checked": bool(check_files)}


def split_rows(rows):
    """Official ESC-50 grouped folds: 1,2,3 train, 4 val, 5 test. No random split."""
    out = {"train": [], "val": [], "test": []}
    for r in sorted(rows, key=lambda x: x["filename"]):
        key = "train" if r["fold"] in TRAIN_FOLDS else "val" if r["fold"] in VAL_FOLDS else "test"
        out[key].append(r)
    return out


def manifest_rows_sha256(rows):
    return sha256_bytes(canonical_json(rows).encode())


# ================================================================ fetch
def _check_url(url):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"refusing URL outside allowed hosts: {url}")


def http_get(url, max_bytes, attempts=4, timeout=60):
    _check_url(url)
    headers = {"User-Agent": USER_AGENT}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as resp:
                _check_url(resp.geturl())
                data = resp.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError(f"response larger than {max_bytes} bytes: {url}")
            return data
        except ValueError:
            raise
        except Exception as e:  # network errors: retry with backoff
            last = e
            if i + 1 < attempts:
                time.sleep(2 ** i)
    raise RuntimeError(f"GET failed after {attempts} attempts: {url}: {last}")


def resolve_commit():
    sha = json.loads(http_get(API_COMMIT_URL, 2_000_000))["sha"]
    if not isinstance(sha, str) or not HEX40.fullmatch(sha):
        raise ValueError(f"unexpected commit sha from GitHub API: {sha!r}")
    return sha


def fetch_tree(sha):
    tree = json.loads(http_get(API_TREE_URL.format(sha=sha), 20_000_000))
    if tree.get("truncated"):
        raise ValueError("GitHub tree listing truncated; cannot verify every file")
    return {e["path"]: (e["sha"], int(e["size"])) for e in tree["tree"] if e.get("type") == "blob"}


def store_verified(path, url, blob_sha, size, max_bytes):
    """Return verified bytes. Existing file: keep only if its git blob sha matches; never overwrite."""
    path = Path(path)
    if path.is_symlink():
        raise ValueError(f"refusing symlink: {path}")
    if path.exists():
        data = path.read_bytes()
        if git_blob_sha1(data) != blob_sha or len(data) != size:
            raise ValueError(f"existing file differs from pinned commit, refusing to overwrite: {path}")
        return data, "resumed_verified"
    data = http_get(url, max_bytes)
    if len(data) != size or git_blob_sha1(data) != blob_sha:
        raise ValueError(f"download does not match pinned git blob: {url}")
    if path.exists():
        raise ValueError(f"file appeared during download, refusing to overwrite: {path}")
    atomic_write_bytes(path, data)
    return data, "downloaded_verified"


def fetch(data_dir, workers=4, commit=None):
    data_dir = Path(data_dir)
    meta_dir, audio_dir = data_dir / "meta", data_dir / "audio"
    meta_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = data_dir / "manifest.json"
    prior = _strict_json_load(manifest_path) if manifest_path.exists() else None
    prior_commit = prior["source"]["commit_sha"] if prior else None
    sha = commit or prior_commit or resolve_commit()
    if not HEX40.fullmatch(sha):
        raise ValueError(f"commit must be a 40 hex sha: {sha!r}")
    if prior_commit and sha != prior_commit:
        raise ValueError(f"data dir is pinned to {prior_commit}; refusing to mix commit {sha}")
    tree = fetch_tree(sha)
    meta, meta_bytes = {}, {}
    for name, rel in META_FILES.items():
        if rel not in tree:
            raise ValueError(f"{rel} not in commit {sha}")
        url = f"{RAW_BASE}/{sha}/{rel}"
        data, how = store_verified(meta_dir / name, url, tree[rel][0], tree[rel][1], 5_000_000)
        meta_bytes[name] = data
        meta[name] = {"url": url, "sha256": sha256_bytes(data), "bytes": len(data),
                      "git_blob_sha1": tree[rel][0], "status": how}
    reader = csv.DictReader(io.StringIO(meta_bytes["esc50.csv"].decode("utf-8")))
    if reader.fieldnames != CSV_HEADER:
        raise ValueError(f"unexpected esc50.csv header: {reader.fieldnames}")
    csv_rows = list(reader)
    for c in csv_rows:
        if c["category"] in CATEGORY_TARGETS and int(c["target"]) != CATEGORY_TARGETS[c["category"]]:
            raise ValueError(f"target for {c['category']} is {c['target']}, expected {CATEGORY_TARGETS[c['category']]}")
    attributions = parse_license_attributions(meta_bytes["LICENSE"].decode("utf-8"))
    selected = sorted((c for c in csv_rows if c["category"] in CATEGORY_TARGETS), key=lambda c: c["filename"])

    def job(c):
        fn = c["filename"]
        if not FILENAME_RE.fullmatch(fn):
            raise ValueError(f"unsafe or unexpected filename in esc50.csv: {fn!r}")
        rel = f"audio/{fn}"
        if rel not in tree:
            raise ValueError(f"{rel} not in commit {sha}")
        url = f"{RAW_BASE}/{sha}/{rel}"
        data, how = store_verified(audio_dir / fn, url, tree[rel][0], tree[rel][1], 5_000_000)
        if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
            raise ValueError(f"not a RIFF/WAVE file: {fn}")
        return c, url, data, tree[rel][0], how

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(job, selected))
    rows, status_counts = [], {}
    for c, url, data, blob, how in results:
        key = attribution_key(c["filename"])
        if key not in attributions:
            raise ValueError(f"no LICENSE attribution for {key}")
        status_counts[how] = status_counts.get(how, 0) + 1
        rows.append({
            "filename": c["filename"], "url": url, "sha256": sha256_bytes(data),
            "git_blob_sha1": blob, "bytes": len(data), "src_file": c["src_file"],
            "take": c["take"], "target": int(c["target"]), "category": c["category"],
            "fold": int(c["fold"]), "label": 1 if c["category"] in POSITIVE_CATEGORIES else 0,
            "esc10": c["esc10"], "attribution_key": key,
            "attribution": attributions[key]["text"],
            "attribution_license": attributions[key]["license"],
        })
    summary = validate_manifest(rows, check_files=True, data_dir=data_dir)
    if prior is not None:
        if prior["rows"] != rows or {k: v["sha256"] for k, v in prior["meta_files"].items()} != \
                {k: v["sha256"] for k, v in meta.items()}:
            raise ValueError("existing manifest.json disagrees with verified files; inspect by hand")
        print(json.dumps({"status": "already complete and verified", "commit": sha, **status_counts}))
        return prior
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "source": {"repo": REPO, "commit_sha": sha, "commit_api_url": API_COMMIT_URL if not commit else None,
                   "tree_api_url": API_TREE_URL.format(sha=sha), "raw_base": f"{RAW_BASE}/{sha}/",
                   "fetched_utc": utc_now(), "dataset_license": "CC BY-NC 3.0 (ESC-10 subset CC BY 3.0); per clip below"},
        "positive_categories": list(POSITIVE_CATEGORIES),
        "negative_categories": list(NEGATIVE_CATEGORIES),
        "meta_files": meta, "summary_COMPUTED": summary, "rows": rows,
    }
    write_json(manifest_path, manifest)
    print(json.dumps({"status": "fetched", "commit": sha, "n_clips": len(rows), **status_counts}))
    return manifest


def load_data_manifest(data_dir):
    data_dir = Path(data_dir)
    man = _strict_json_load(data_dir / "manifest.json")
    if man.get("schema") != MANIFEST_SCHEMA:
        raise ValueError("unknown data manifest schema")
    if tuple(man["positive_categories"]) != POSITIVE_CATEGORIES or \
            tuple(man["negative_categories"]) != NEGATIVE_CATEGORIES:
        raise ValueError("manifest categories differ from the predeclared sets")
    for name, rec in man["meta_files"].items():
        if name not in META_FILES:
            raise ValueError(f"unexpected meta file {name}")
        p = data_dir / "meta" / name
        if p.is_symlink() or sha256_file(p) != rec["sha256"]:
            raise ValueError(f"meta file hash mismatch: {name}")
    summary = validate_manifest(man["rows"], check_files=True, data_dir=data_dir)
    if summary["commit"] != man["source"]["commit_sha"]:
        raise ValueError("row URLs disagree with the pinned commit")
    return man, summary


# ================================================================ audio
def to_mono(y):
    y = np.asarray(y)
    return y.mean(axis=1) if y.ndim == 2 else y


def validate_waveform(y, sr, allow_clipped=False):
    """Check raw input. Returns {'ok', 'reason', ...}; invalid input must map to 'uncertain'."""
    y = np.asarray(y)
    info = {"ok": False, "reason": None, "duration_sec": None, "peak": None, "clipped_fraction": None}
    if y.size == 0:
        info["reason"] = "empty"
        return info
    if int(sr) < MIN_INPUT_SR:
        info["reason"] = f"sample_rate_below_{MIN_INPUT_SR}"
        return info
    if not np.all(np.isfinite(y)):
        info["reason"] = "nonfinite_samples"
        return info
    dur = y.shape[0] / float(sr)
    info["duration_sec"] = dur
    if dur < MIN_SEC:
        info["reason"] = "too_short"
        return info
    if dur > MAX_SEC:
        info["reason"] = "too_long"
        return info
    a = np.abs(y)
    info["peak"] = float(a.max())
    info["clipped_fraction"] = float(np.mean(a >= CLIP_LEVEL))
    if info["peak"] < SILENT_PEAK:
        info["reason"] = "silent"
        return info
    if info["clipped_fraction"] > CLIP_FRACTION_MAX and not allow_clipped:
        info["reason"] = "clipped"
        return info
    info["ok"] = True
    return info


def prepare_waveform(y, sr):
    """Mono, resample to 16 kHz, then exactly one deterministic center 5 s segment."""
    from scipy.signal import resample_poly
    y = to_mono(y)
    sr = int(sr)
    if sr != SR:
        g = gcd(SR, sr)
        y = resample_poly(y.astype(np.float64), SR // g, sr // g)
    y = np.asarray(y, dtype=np.float32)
    n = y.size
    if n >= TARGET_SAMPLES:
        start = (n - TARGET_SAMPLES) // 2
        return y[start:start + TARGET_SAMPLES].copy()
    left = (TARGET_SAMPLES - n) // 2
    return np.pad(y, (left, TARGET_SAMPLES - n - left)).astype(np.float32)


def logmel(y16):
    import librosa
    S = librosa.feature.melspectrogram(
        y=np.asarray(y16, dtype=np.float32), sr=SR, n_fft=N_FFT, hop_length=HOP,
        n_mels=N_MELS, fmin=FMIN, fmax=FMAX, power=2.0, center=True, pad_mode="constant")
    if not np.all(np.isfinite(S)) or S.max() <= 0:
        raise ValueError("mel spectrogram is empty or nonfinite")
    db = librosa.power_to_db(S, ref=np.max, top_db=TOP_DB)
    out = np.clip((db + TOP_DB) / TOP_DB, 0.0, 1.0).astype(np.float32)
    if out.shape != (N_MELS, N_FRAMES):
        raise ValueError(f"unexpected feature shape {out.shape}")
    return out


def waveform_features(y, sr):
    return logmel(prepare_waveform(y, sr))


def prepared_features(y, sr):
    """Prepare once, gate the selected mono segment, then log-mel. Returns (features, None) or
    (None, reason). Clipping is judged on the raw input only, so resampler overshoot is not clipping."""
    y16 = prepare_waveform(y, sr)
    if not np.all(np.isfinite(y16)):
        return None, "prepared_segment_nonfinite"
    if float(np.abs(y16).max()) < SILENT_PEAK:
        return None, "prepared_segment_silent"
    try:
        return logmel(y16), None
    except ValueError as e:
        return None, f"feature_extraction_failed ({e})"


def read_audio(path):
    import soundfile as sf
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return data, int(sr)


def feature_code_sha256():
    # source text only; features_for_rows is defined later and resolved at call time, never executed here
    src = "".join(inspect.getsource(f) for f in
                  (to_mono, validate_waveform, prepare_waveform, logmel, waveform_features, read_audio,
                   prepared_features, features_for_rows))
    return sha256_bytes((src + canonical_json(FEATURE_SPEC)).encode())


# ================================================================ cache
def _versions():
    import librosa, scipy, soundfile, sklearn, torch
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "librosa": librosa.__version__, "soundfile": soundfile.__version__,
            "sklearn": sklearn.__version__, "torch": torch.__version__,
            "platform": platform.platform()}


def cache_provenance(rows):
    v = _versions()
    return {"schema": CACHE_SCHEMA,
            "rows_sha256": sha256_bytes(canonical_json([[r["filename"], r["sha256"]] for r in rows]).encode()),
            "feature_spec": FEATURE_SPEC, "feature_code_sha256": feature_code_sha256(),
            "versions": {k: v[k] for k in ("numpy", "scipy", "librosa", "soundfile")}}


def _cache_path(cache_dir, prov):
    return Path(cache_dir) / f"features_{sha256_bytes(canonical_json(prov).encode())[:16]}.npz"


def write_feature_cache(cache_dir, rows, X, clipped_fraction):
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    prov = cache_provenance(rows)
    path = _cache_path(cache_dir, prov)
    buf = io.BytesIO()
    np.savez(buf, X=np.asarray(X, np.float32), clipped_fraction=np.asarray(clipped_fraction, np.float64),
             filenames=np.array([r["filename"] for r in rows]), provenance=np.array(canonical_json(prov)))
    atomic_write_bytes(path, buf.getvalue())
    return path


def load_feature_cache(cache_dir, rows):
    """Return (X, clipped_fraction) only if provenance, order, shape and range all match; else None."""
    prov = cache_provenance(rows)
    path = _cache_path(cache_dir, prov)
    if not path.is_file() or path.is_symlink():
        return None
    try:
        with np.load(path, allow_pickle=False) as z:
            if set(z.files) != {"X", "clipped_fraction", "filenames", "provenance"}:
                return None
            if str(z["provenance"][()]) != canonical_json(prov):
                return None
            if [str(s) for s in z["filenames"]] != [r["filename"] for r in rows]:
                return None
            X, cf = z["X"], z["clipped_fraction"]
    except Exception:
        return None
    if X.dtype != np.float32 or X.shape != (len(rows), N_MELS, N_FRAMES) or cf.shape != (len(rows),):
        return None
    if not np.all(np.isfinite(X)) or X.min() < 0 or X.max() > 1 or not np.all(np.isfinite(cf)):
        return None
    return X, cf


def features_for_rows(data_dir, rows):
    """Features for every row. Any invalid clip (silent, empty, nonfinite, wrong length) stops training."""
    cache_dir = Path(data_dir) / "cache"
    hit = load_feature_cache(cache_dir, rows)
    if hit is not None:
        return hit[0], hit[1], "cache_verified"
    X, cf, bad = [], [], []
    for r in rows:
        y, sr = read_audio(Path(data_dir) / "audio" / r["filename"])
        v = validate_waveform(y, sr, allow_clipped=True)
        if not v["ok"]:
            bad.append((r["filename"], v["reason"]))
            continue
        if y.shape[0] != int(round(CLIP_SEC * sr)):
            bad.append((r["filename"], f"not exactly {CLIP_SEC} s"))
            continue
        feats, reason = prepared_features(y, sr)
        if reason is not None:
            bad.append((r["filename"], reason))
            continue
        X.append(feats)
        cf.append(v["clipped_fraction"])
    if bad:
        raise RuntimeError(f"invalid ESC-50 clips; stopping, not dropping them from any split: {bad}")
    X, cf = np.stack(X).astype(np.float32), np.asarray(cf, np.float64)
    write_feature_cache(cache_dir, rows, X, cf)
    return X, cf, "computed"


# ================================================================ models
def summary_features(X):
    X = np.asarray(X, np.float64)
    return np.concatenate([X.mean(axis=2), X.std(axis=2)], axis=1)


def write_logistic_json(path, scaler_mean, scaler_scale, coef, intercept):
    write_json_obj = {
        "schema": LOGISTIC_SCHEMA, "n_features": N_SUMMARY, "classes": CLASS_NAMES,
        "feature": "per-mel mean then per-mel std over time of the scaled log-mel",
        "scaler_mean": [float(v) for v in scaler_mean], "scaler_scale": [float(v) for v in scaler_scale],
        "coef": [float(v) for v in coef], "intercept": float(intercept),
    }
    # allow_nan=True so a corrupted model can be written by tests and must be rejected on read
    atomic_write_bytes(path, (json.dumps(write_json_obj, indent=1, sort_keys=True) + "\n").encode())


def read_logistic_json(path):
    d = _strict_json_load(path)
    if d.get("schema") != LOGISTIC_SCHEMA or d.get("n_features") != N_SUMMARY or d.get("classes") != CLASS_NAMES:
        raise ValueError("logistic JSON schema/class metadata mismatch")
    out = {}
    for k in ("scaler_mean", "scaler_scale", "coef"):
        v = d.get(k)
        if not isinstance(v, list) or len(v) != N_SUMMARY or not all(
                isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            raise ValueError(f"logistic {k} must be {N_SUMMARY} numbers")
        out[k] = np.asarray(v, np.float64)
        if not np.all(np.isfinite(out[k])):
            raise ValueError(f"logistic {k} not finite")
    if not np.all(out["scaler_scale"] > 0):
        raise ValueError("logistic scaler_scale must be positive")
    b = d.get("intercept")
    if not isinstance(b, (int, float)) or isinstance(b, bool) or not np.isfinite(b):
        raise ValueError("logistic intercept must be a finite number")
    out["intercept"] = float(b)
    return out


def logistic_scores(lr, X_summary):
    from scipy.special import expit
    z = ((np.asarray(X_summary, np.float64) - lr["scaler_mean"]) / lr["scaler_scale"]) @ lr["coef"] + lr["intercept"]
    return expit(z)


def load_wingbeat_cnn_class(path=WINGBEAT_TRAIN):
    """Import WingbeatCNN from python/wingbeat/train.py under a unique name, restoring sys.path/modules."""
    import torch.nn as nn
    saved_path, missing = list(sys.path), object()
    saved_features = sys.modules.get("features", missing)
    spec = importlib.util.spec_from_file_location("_bitecount_pest_audio_wingbeat_train_ref", str(path))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = saved_path
        if saved_features is missing:
            sys.modules.pop("features", None)
        else:
            sys.modules["features"] = saved_features
    cls = mod.WingbeatCNN
    m = cls(2)
    convs = [x for x in m.modules() if isinstance(x, nn.Conv2d)]
    if len(convs) != 3 or convs[0].in_channels != 1 or not isinstance(m.head, nn.Linear) or m.head.out_features != 2:
        raise ValueError("WingbeatCNN architecture is not the expected 3 conv blocks plus 2 way head")
    return cls


def wingbeat_source_hashes():
    import ast
    text = WINGBEAT_TRAIN.read_text(encoding="utf-8")
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == "WingbeatCNN")
    return {"wingbeat_train_py_sha256": sha256_file(WINGBEAT_TRAIN),
            "wingbeat_cnn_class_source_sha256": sha256_bytes(ast.get_source_segment(text, node).encode())}


def cnn_scores(model, X):
    import torch
    model.eval()
    with torch.no_grad():
        logits = model(torch.from_numpy(np.asarray(X, np.float32)[:, None]))
        return torch.softmax(logits, dim=1)[:, 1].double().numpy()


def write_inference_card(model_dir, model_type, model_file, threshold):
    model_dir = Path(model_dir)
    card = {
        "schema": CARD_SCHEMA, "model_type": model_type, "model_file": model_file,
        "model_sha256": sha256_file(model_dir / model_file), "classes": CLASS_NAMES,
        "feature_spec": FEATURE_SPEC, "threshold": threshold,
        "background_cutoff": BACKGROUND_CUTOFF, "score_kind": SCORE_KIND, "scope": SCOPE,
        "architecture": "WingbeatCNN(n_classes=2) from python/wingbeat/train.py" if model_type == "cnn" else
                        "StandardScaler + LogisticRegression on per-mel mean and std",
    }
    write_json(model_dir / "inference.json", card)
    return card


def load_model(model_dir):
    """Validate the card, file hash, and numeric content before use. Raises ValueError."""
    model_dir = Path(model_dir)
    card = _strict_json_load(model_dir / "inference.json")
    if card.get("schema") != CARD_SCHEMA or card.get("classes") != CLASS_NAMES:
        raise ValueError("inference card schema or classes mismatch")
    if card.get("feature_spec") != FEATURE_SPEC or card.get("background_cutoff") != BACKGROUND_CUTOFF:
        raise ValueError("inference card feature spec or background cutoff mismatch")
    t = card.get("threshold")
    if t is not None and (not isinstance(t, (int, float)) or isinstance(t, bool) or not np.isfinite(t)
                          or not (BACKGROUND_CUTOFF < t <= 1.0)):
        raise ValueError("threshold must be null or a finite number in (0.10, 1]")
    mtype, mfile = card.get("model_type"), card.get("model_file")
    if mtype not in ("logistic", "cnn") or not isinstance(mfile, str) or not SAFE_NAME_RE.fullmatch(mfile):
        raise ValueError("bad model_type or unsafe model_file")
    p = model_dir / mfile
    if p.is_symlink() or not p.is_file():
        raise ValueError("model file missing or not a regular file")
    if sha256_file(p) != card.get("model_sha256"):
        raise ValueError("model file sha256 mismatch with inference card")
    if mtype == "logistic":
        return {"type": "logistic", "card": card, "logistic": read_logistic_json(p)}
    import torch
    cls = load_wingbeat_cnn_class()
    try:
        sd = torch.load(p, weights_only=True, map_location="cpu")
    except Exception as e:
        raise ValueError(f"checkpoint rejected by weights_only load: {type(e).__name__}") from None
    expected = cls(2).state_dict()
    if not isinstance(sd, dict) or set(sd) != set(expected):
        raise ValueError("checkpoint is not a WingbeatCNN(2) state_dict")
    for k, v in sd.items():
        if not torch.is_tensor(v) or v.shape != expected[k].shape or v.dtype != expected[k].dtype:
            raise ValueError(f"checkpoint tensor mismatch: {k}")
        if v.is_floating_point() and not bool(torch.isfinite(v).all()):
            raise ValueError(f"checkpoint tensor not finite: {k}")
    model = cls(2)
    model.load_state_dict(sd, strict=True)
    model.eval()
    return {"type": "cnn", "card": card, "cnn": model}


def model_scores(model, X):
    if model["type"] == "logistic":
        return logistic_scores(model["logistic"], summary_features(X))
    return cnn_scores(model["cnn"], X)


# ================================================================ policy
def decide(score, threshold):
    if threshold is None or score is None or not np.isfinite(score):
        return "uncertain"
    if score >= threshold:
        return "insect_sound_present"
    if score <= BACKGROUND_CUTOFF:
        return "background"
    return "uncertain"


def clip_quality_reason(clipped_fraction):
    """Same raw clipping rule validate_waveform applies in infer_file. None means accepted."""
    return "clipped" if clipped_fraction > CLIP_FRACTION_MAX else None


def guarded_decision(score, threshold, quality_reason=None):
    """Operational (status, reason). A quality rejection abstains before the score is used."""
    if quality_reason is not None:
        return "uncertain", quality_reason
    status = decide(score, threshold)
    if status != "uncertain":
        return status, None
    if threshold is None:
        return status, "no validated threshold"
    if score is None or not np.isfinite(score):
        return status, "no accepted score"
    return status, "score between cutoffs"


def _reasons(quality_reasons, n):
    return [None] * n if quality_reasons is None else list(quality_reasons)


def decision_counts(scores, threshold, quality_reasons=None):
    d = [guarded_decision(s, threshold, q) for s, q in zip(scores, _reasons(quality_reasons, len(scores)))]
    out = {x: sum(st == x for st, _ in d) for x in ("insect_sound_present", "uncertain", "background")}
    out["quality_abstentions"] = sum(q is not None for q in _reasons(quality_reasons, len(scores)))
    return out


def choose_threshold(scores, labels, quality_reasons=None):
    """Validation only: guarded precision >= 0.90 with >= 3 predicted positives; max recall,
    then max precision, then highest threshold. Candidates must exceed the 0.10 background cutoff.
    Quality rejected recordings abstain (never predicted positive) but every true positive stays
    in the recall denominator."""
    scores, labels = np.asarray(scores, np.float64), np.asarray(labels, int)
    reasons = _reasons(quality_reasons, len(scores))
    ok = np.array([q is None for q in reasons], bool)
    n_true = max(1, int((labels == 1).sum()))
    best = None
    for t in np.unique(scores[ok]):
        if t <= BACKGROUND_CUTOFF:
            continue
        pred = ok & (scores >= t)
        n = int(pred.sum())
        if n < MIN_PREDICTED_POSITIVES:
            continue
        tp = int((pred & (labels == 1)).sum())
        prec, rec = tp / n, tp / n_true
        if prec >= TARGET_PRECISION:
            key = (rec, prec, float(t))
            if best is None or key > best[0]:
                best = (key, n)
    policy = {"target_precision": TARGET_PRECISION, "min_predicted_positives": MIN_PREDICTED_POSITIVES,
              "tie_break": "max recall, then max precision, then highest threshold",
              "background_cutoff": BACKGROUND_CUTOFF, "chosen_on": "validation fold 4 only",
              "quality_guard": ("raw clipped recordings abstain as in infer; precision over accepted "
                                "positive calls, recall over all true positives")}
    n_q = int((~ok).sum())
    if best is None:
        return {"threshold": None, "precision": None, "recall": None, "n_predicted_positive": 0,
                "n_quality_abstained": n_q, "policy": policy,
                "note": "no threshold met the policy; operational output is always uncertain"}
    (rec, prec, t), n = best
    return {"threshold": t, "precision": prec, "recall": rec, "n_predicted_positive": n,
            "n_quality_abstained": n_q, "policy": policy}


def forced_metrics(scores, labels):
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
    labels = np.asarray(labels, int)
    pred = (np.asarray(scores) > FORCED_CUTOFF).astype(int)
    p, r, f, s = precision_recall_fscore_support(labels, pred, labels=[0, 1], zero_division=0)
    return {"n": int(labels.size), "forced_cutoff": FORCED_CUTOFF,
            "confusion_matrix_rows_true_cols_pred": confusion_matrix(labels, pred, labels=[0, 1]).tolist(),
            "accuracy": float(accuracy_score(labels, pred)),
            "per_class": {CLASS_NAMES[i]: {"precision": float(p[i]), "recall": float(r[i]),
                                           "f1": float(f[i]), "support": int(s[i])} for i in (0, 1)},
            "macro_f1": float(f1_score(labels, pred, average="macro", labels=[0, 1], zero_division=0))}


def operational_metrics(scores, labels, threshold, quality_reasons=None):
    """Guarded pipeline metrics. Quality rejected rows abstain and stay in every denominator."""
    labels = np.asarray(labels, int)
    reasons = _reasons(quality_reasons, labels.size)
    d = [guarded_decision(None if s is None else float(s), threshold, q)[0] for s, q in zip(scores, reasons)]
    pos = [i for i, x in enumerate(d) if x == "insect_sound_present"]
    bg = [i for i, x in enumerate(d) if x == "background"]
    tp = sum(labels[i] == 1 for i in pos)
    tn = sum(labels[i] == 0 for i in bg)
    n_pos_true = int((labels == 1).sum())
    n_q = sum(q is not None for q in reasons)
    return {"n": int(labels.size), "n_true_positive": n_pos_true, "threshold": threshold,
            "background_cutoff": BACKGROUND_CUTOFF,
            "quality_guard": "raw clipped recordings abstain exactly as infer does",
            "n_quality_accepted": int(labels.size) - n_q, "quality_abstentions": n_q,
            "positive_calls": len(pos), "background_calls": len(bg),
            "uncertain_abstentions": len(d) - len(pos) - len(bg),
            "positive_call_precision": (tp / len(pos)) if pos else None,
            "positive_recall_over_all_true_positives": (tp / n_pos_true) if n_pos_true else None,
            "background_call_precision": (tn / len(bg)) if bg else None,
            "note": ("abstentions (quality and score) are not scored as correct; uncertain_abstentions "
                     "includes quality_abstentions; no operational accuracy is reported")}


def aggregate_by_source(rows, scores, quality_reasons=None):
    """Mean score per src_file over accepted clips. A source with no accepted clip has score None
    and quality reason 'no_accepted_clips'; every source is kept. No reasons means all clips."""
    reasons = _reasons(quality_reasons, len(rows))
    srcs = sorted({r["src_file"] for r in rows})
    out = {"src_files": srcs, "scores": [], "labels": [], "quality_reasons": [],
           "n_clips": [], "n_accepted_clips": []}
    for src in srcs:
        idx = [i for i, r in enumerate(rows) if r["src_file"] == src]
        acc = [i for i in idx if reasons[i] is None]
        out["scores"].append(float(np.mean([scores[i] for i in acc])) if acc else None)
        out["labels"].append(rows[idx[0]]["label"])
        out["quality_reasons"].append(None if acc else "no_accepted_clips")
        out["n_clips"].append(len(idx))
        out["n_accepted_clips"].append(len(acc))
    return out


def clip_prediction_rows(te_rows, test_scores, sel_scores, threshold, clipped_fraction):
    out = []
    for i, r in enumerate(te_rows):
        q = clip_quality_reason(clipped_fraction[i])
        status, reason = guarded_decision(float(sel_scores[i]), threshold, q)
        out.append({"filename": r["filename"], "src_file": r["src_file"], "category": r["category"],
                    "label": int(r["label"]), **{f"score_{k}": float(s[i]) for k, s in test_scores.items()},
                    "clipped_fraction": float(clipped_fraction[i]),
                    "quality_status": "accepted" if q is None else "rejected", "quality_reason": q,
                    "selected_decision": status, "selected_reason": reason})
    return out


# ================================================================ synthetic
def mixture_plan(test_rows):
    """Deterministic pairs: test positives by filename with test backgrounds round robin across categories."""
    pos = sorted((r for r in test_rows if r["label"] == 1), key=lambda r: r["filename"])
    by_cat = {c: sorted((r for r in test_rows if r["category"] == c), key=lambda r: r["filename"])
              for c in NEGATIVE_CATEGORIES}
    rr = [by_cat[c][i] for i in range(max(len(v) for v in by_cat.values()))
          for c in NEGATIVE_CATEGORIES if i < len(by_cat[c])]
    pairs = []
    for k, p in enumerate(pos):
        b = rr[k % len(rr)]
        if p["fold"] not in TEST_FOLDS or b["fold"] not in TEST_FOLDS:
            raise ValueError("mixture source outside the test fold")
        pairs.append({"positive": {x: p[x] for x in ("filename", "src_file", "category", "fold")},
                      "background": {x: b[x] for x in ("filename", "src_file", "category", "fold")}})
    return pairs


def mix_at_snr(sig, noise, snr_db):
    rs, rn = float(np.sqrt(np.mean(sig.astype(np.float64) ** 2))), float(np.sqrt(np.mean(noise.astype(np.float64) ** 2)))
    m = sig.astype(np.float64) + noise.astype(np.float64) * (rs / (rn * 10 ** (snr_db / 20.0)))
    peak = float(np.max(np.abs(m)))
    if peak > 0.99:
        m *= 0.99 / peak
    return m.astype(np.float32)


# ================================================================ train
def create_new_out_dir(path):
    """Refuse any preexisting out dir so a run never overwrites results."""
    Path(path).mkdir(parents=True, exist_ok=False)
    return Path(path)


def class_weights(y):
    y = np.asarray(y, int)
    return np.array([y.size / (2.0 * max(1, int((y == c).sum()))) for c in (0, 1)], np.float32)


def train_cnn_seed(cls, seed, Xtr, ytr, Xva, yva):
    import torch
    import torch.nn as nn
    from sklearn.metrics import f1_score
    from torch.utils.data import DataLoader, TensorDataset
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = cls(2).float()
    ds = TensorDataset(torch.from_numpy(Xtr[:, None].astype(np.float32)), torch.from_numpy(ytr.astype(np.int64)))
    dl = DataLoader(ds, batch_size=BATCH, shuffle=True, num_workers=0,
                    generator=torch.Generator().manual_seed(seed))
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    crit = nn.CrossEntropyLoss(weight=torch.from_numpy(class_weights(ytr)))
    best_f1, best_state, best_epoch, bad, history = -1.0, None, 0, 0, []
    t0 = time.time()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        for xb, yb in dl:
            opt.zero_grad()
            loss = crit(model(xb), yb)
            loss.backward()
            opt.step()
        f1 = float(f1_score(yva, (cnn_scores(model, Xva) > FORCED_CUTOFF).astype(int),
                            average="macro", labels=[0, 1], zero_division=0))
        history.append({"epoch": epoch, "val_macro_f1": f1, "last_batch_loss": float(loss.item())})
        if f1 > best_f1:
            best_f1, best_epoch, bad = f1, epoch, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    model.load_state_dict(best_state)
    return model, best_state, {"seed": seed, "best_epoch": best_epoch, "epochs_run": len(history),
                               "best_val_macro_f1": best_f1, "history": history,
                               "runtime_sec": time.time() - t0}


def train(data_dir, out_dir):
    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    t_start, started = time.time(), utc_now()
    out = create_new_out_dir(out_dir)
    torch.set_num_threads(THREADS)
    torch.use_deterministic_algorithms(True)
    man, summary = load_data_manifest(data_dir)
    rows = sorted(man["rows"], key=lambda r: r["filename"])
    X, clipped, cache_status = features_for_rows(data_dir, rows)
    idx = {r["filename"]: i for i, r in enumerate(rows)}
    split = split_rows(rows)
    sel = {k: np.array([idx[r["filename"]] for r in v]) for k, v in split.items()}
    y = np.array([r["label"] for r in rows])
    Xtr, ytr, Xva, yva = X[sel["train"]], y[sel["train"]], X[sel["val"]], y[sel["val"]]

    # logistic baseline: scaler fit on train only
    sc = StandardScaler().fit(summary_features(Xtr))
    clf = LogisticRegression(C=1.0, class_weight="balanced", random_state=0, max_iter=5000)
    clf.fit(sc.transform(summary_features(Xtr)), ytr)
    write_logistic_json(out / "logistic.json", sc.mean_, sc.scale_, clf.coef_[0], clf.intercept_[0])
    lr = read_logistic_json(out / "logistic.json")
    candidates = {"logistic": {"file": "logistic.json", "type": "logistic",
                               "val_scores": logistic_scores(lr, summary_features(Xva))}}
    candidates["logistic"]["val_forced"] = forced_metrics(candidates["logistic"]["val_scores"], yva)

    cls = load_wingbeat_cnn_class()
    seed_logs, cnn_models = [], {}
    for seed in SEEDS:
        model, state, log = train_cnn_seed(cls, seed, Xtr, ytr, Xva, yva)
        fname = f"cnn_seed{seed}.pt"
        torch.save(state, out / fname)
        seed_logs.append(log)
        cnn_models[seed] = model
        name = f"cnn_seed{seed}"
        candidates[name] = {"file": fname, "type": "cnn", "val_scores": cnn_scores(model, Xva)}
        candidates[name]["val_forced"] = forced_metrics(candidates[name]["val_scores"], yva)

    # selection on validation macro F1 only; ties go to the baseline, then the lowest seed
    order = ["logistic"] + [f"cnn_seed{s}" for s in SEEDS]
    selected = max(order, key=lambda k: (candidates[k]["val_forced"]["macro_f1"], -order.index(k)))
    cnn_order = order[1:]
    best_cnn = max(cnn_order, key=lambda k: (candidates[k]["val_forced"]["macro_f1"], -cnn_order.index(k)))
    # selection above is forced and model only (all clips); the threshold is guarded like infer
    val_q = [clip_quality_reason(c) for c in clipped[sel["val"]]]
    thr = choose_threshold(candidates[selected]["val_scores"], yva, val_q)
    card = write_inference_card(out, candidates[selected]["type"], candidates[selected]["file"], thr["threshold"])
    plan = mixture_plan(split["test"])
    lic_text = (Path(data_dir) / "meta" / "LICENSE").read_text(encoding="utf-8")
    model_hashes = {p.name: sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()}

    frozen = {
        "label": "frozen before any test prediction",
        "frozen_utc": utc_now(), "scope": SCOPE, "score_kind": SCORE_KIND,
        "data": {"label": "COMPUTED", "manifest_rows_sha256": manifest_rows_sha256(man["rows"]),
                 "manifest_file_sha256": sha256_file(Path(data_dir) / "manifest.json"),
                 "source": man["source"], "meta_files": man["meta_files"], "summary": summary,
                 "feature_cache": cache_status, "clipped_clip_count": int((clipped > CLIP_FRACTION_MAX).sum()),
                 "clipped_clips": [rows[i]["filename"] for i in np.where(clipped > CLIP_FRACTION_MAX)[0]]},
        "code": {"audio_screen_py_sha256": sha256_file(Path(__file__)), **wingbeat_source_hashes(),
                 "feature_code_sha256": feature_code_sha256()},
        "design": {"label": "DESIGN", "positive_categories": list(POSITIVE_CATEGORIES),
                   "negative_categories": list(NEGATIVE_CATEGORIES), "folds": {"train": TRAIN_FOLDS,
                   "val": VAL_FOLDS, "test": TEST_FOLDS}, "feature_spec": FEATURE_SPEC,
                   "logistic": "StandardScaler (train only) + LogisticRegression C=1 class_weight=balanced random_state=0",
                   "cnn": {"architecture": "WingbeatCNN(2) imported from python/wingbeat/train.py, trained from scratch",
                           "seeds": SEEDS, "optimizer": "AdamW", "lr": LR, "weight_decay": WEIGHT_DECAY,
                           "loss": "class weighted cross entropy (balanced)", "batch": BATCH, "max_epochs": EPOCHS,
                           "early_stop": f"patience {PATIENCE} on validation macro F1", "augmentation": None,
                           "device": "cpu", "cnn_precision": "float32", "threads": THREADS,
                           "deterministic_algorithms": True},
                   "numeric_precision": NUMERIC_PRECISION,
                   "selection": "validation forced macro F1 over all clips (model only, no quality guard), "
                                "ties to baseline; no ensemble",
                   "operational_quality_guard": ("raw clipped clips (fraction at or above 0.999 over "
                                                 f"{CLIP_FRACTION_MAX}) abstain as uncertain in threshold "
                                                 "precision and every operational test number, as infer does; "
                                                 "forced metrics keep all clips"),
                   "forced_cutoff": FORCED_CUTOFF},
        "validation_COMPUTED": {k: v["val_forced"] for k, v in candidates.items()},
        "cnn_training_COMPUTED": seed_logs,
        "selected_model": selected, "best_cnn_for_comparison": best_cnn,
        "threshold_COMPUTED_on_validation": thr, "inference_card": card,
        "model_file_sha256": model_hashes,
        "synthetic_mixture_schema": {"label": "SYNTHETIC", "snr_db": SNRS_DB,
                                     "rule": "test positive i paired with test background i mod n, backgrounds round robin across categories; "
                                             "SNR from full 5 s RMS at 16 kHz; peak scaled to 0.99 if above",
                                     "noise_only_controls": "each paired background alone, raw clip, quality guarded",
                                     "operational_on_mixtures": "guard recomputed on the peak scaled mixture waveform",
                                     "pairs": plan},
        "attribution": {"esc50_license_full_text": lic_text,
                        "selected_clips": [{k: r.get(k) for k in ("filename", "attribution_key", "attribution",
                                                                  "attribution_license")} for r in rows]},
    }
    write_json(out / "frozen.json", frozen)
    frozen_sha = sha256_file(out / "frozen.json")

    # ---------------- test: evaluated once, after the freeze
    if sha256_file(out / "frozen.json") != frozen_sha:
        raise RuntimeError("frozen.json changed before test")
    Xte, yte, te_rows = X[sel["test"]], y[sel["test"]], split["test"]
    final = load_model(out)
    test_scores = {"logistic": logistic_scores(lr, summary_features(Xte)),
                   best_cnn: cnn_scores(cnn_models[int(best_cnn[-1])], Xte)}
    sel_scores = model_scores(final, Xte)
    if not np.allclose(sel_scores, test_scores[selected]):
        raise RuntimeError("reloaded selected model disagrees with trained model")
    t = thr["threshold"]
    cf_te = clipped[sel["test"]]
    te_q = [clip_quality_reason(c) for c in cf_te]
    srcs = sorted({r["src_file"] for r in te_rows})

    # forced source level: model only over every released clip; operational: accepted clips only
    per_source = {}
    for k, s in test_scores.items():
        agg = aggregate_by_source(te_rows, s)
        per_source[k] = {"forced": forced_metrics(agg["scores"], agg["labels"])}
    agg = aggregate_by_source(te_rows, sel_scores, te_q)
    per_source[selected]["operational"] = operational_metrics(agg["scores"], agg["labels"], t,
                                                              agg["quality_reasons"])
    per_source["clips_per_source"] = dict(zip(agg["src_files"], agg["n_clips"]))
    per_source["accepted_clips_per_source"] = dict(zip(agg["src_files"], agg["n_accepted_clips"]))

    # ---------------- synthetic diagnostic (separate, SYNTHETIC n)
    def wave(fn):
        p = Path(data_dir) / "audio" / fn
        if sha256_file(p) != next(r["sha256"] for r in rows if r["filename"] == fn):
            raise RuntimeError(f"audio changed since validation: {fn}")
        yv, srv = read_audio(p)
        return prepare_waveform(yv, srv)

    def src_q(fn):
        return clip_quality_reason(clipped[idx[fn]])

    synth, mix_records = {}, []
    for snr in SNRS_DB:
        scores, mq = [], []
        for pair in plan:
            mix = mix_at_snr(wave(pair["positive"]["filename"]), wave(pair["background"]["filename"]), snr)
            v = validate_waveform(mix, SR)
            q = None if v["ok"] else v["reason"]
            sc_ = float(model_scores(final, logmel(mix)[None])[0])
            scores.append(sc_)
            mq.append(q)
            status, reason = guarded_decision(sc_, t, q)
            mix_records.append({"snr_db": snr, **pair, "score": sc_,
                                "positive_source_quality_reason": src_q(pair["positive"]["filename"]),
                                "background_source_quality_reason": src_q(pair["background"]["filename"]),
                                "mixture_quality_reason": q,
                                "decision_guarded_on_mixture_waveform": status, "decision_reason": reason})
        synth[str(snr)] = {"n_synthetic_mixtures": len(scores),
                           "n_unique_positive_sources": len({p["positive"]["src_file"] for p in plan}),
                           "n_unique_background_sources": len({p["background"]["src_file"] for p in plan}),
                           "model_only": {"mean_score": float(np.mean(scores)),
                                          "forced_positive_rate": float(np.mean(np.array(scores) > FORCED_CUTOFF))},
                           "operational_guarded_on_mixture_waveform": decision_counts(scores, t, mq)}
    bgs = sorted({p["background"]["filename"] for p in plan})
    ctrl = [float(model_scores(final, logmel(wave(fn))[None])[0]) for fn in bgs]
    noise_only = {"n_noise_only_controls": len(ctrl),
                  "model_only_unguarded": {"forced_positive_count": int(sum(s > FORCED_CUTOFF for s in ctrl))},
                  "operational_guarded": decision_counts(ctrl, t, [src_q(fn) for fn in bgs])}

    results = {
        "scope": SCOPE, "score_kind": SCORE_KIND, "frozen_json_sha256": frozen_sha,
        "started_utc": started, "finished_utc": utc_now(), "runtime_sec": time.time() - t_start,
        "dependency_versions": _versions(),
        "settings": {"label": "DESIGN", "seeds": SEEDS, "device": "cpu", **NUMERIC_PRECISION,
                     "threads": THREADS, "deterministic_algorithms": True},
        "selected_model": selected, "best_cnn_for_comparison": best_cnn,
        "threshold": t, "model_file_sha256": model_hashes,
        "test_counts_COMPUTED": {"label": "COMPUTED", "n_original_test_clips": int(len(te_rows)),
                                 "n_original_test_sources": len(srcs),
                                 "clips_positive": int((yte == 1).sum()), "clips_negative": int((yte == 0).sum()),
                                 "sources_positive": len({r["src_file"] for r in te_rows if r["label"] == 1}),
                                 "sources_negative": len({r["src_file"] for r in te_rows if r["label"] == 0})},
        "test_forced_binary_clip_level": {"label": "COMPUTED",
                                          "note": "baseline vs best CNN on test is descriptive only; selection used validation",
                                          **{k: forced_metrics(s, yte) for k, s in test_scores.items()}},
        "test_operational_selected_clip_level": {"label": "COMPUTED", "model": selected,
                                                 **operational_metrics(sel_scores, yte, t, te_q)},
        "test_original_recording_level": {"label": "COMPUTED",
                                          "aggregation": ("forced: mean score per src_file over all clips "
                                                          "(model only); operational: mean over accepted "
                                                          "clips, sources with none abstain"),
                                          **per_source},
        "test_clip_predictions": {"label": "COMPUTED",
                                  "rows": clip_prediction_rows(te_rows, test_scores, sel_scores, t, cf_te)},
        "synthetic_diagnostic": {"label": "SYNTHETIC",
                                 "note": ("mixtures of held out test clips only; synthetic n is not measured n; "
                                          "a handful of sources cannot show species or noise robustness; "
                                          "mixtures are peak scaled so their model_only block is separate "
                                          "from the guarded counts and from every measured number"),
                                 "per_snr_db": synth, "noise_only_controls": noise_only,
                                 "mixtures": mix_records},
        "data_attribution": {"license_sha256": man["meta_files"]["LICENSE"]["sha256"],
                             "full_license_text": "see frozen.json attribution.esc50_license_full_text",
                             "selected_clips": frozen["attribution"]["selected_clips"]},
    }
    write_json(out / "results.json", results)
    print(json.dumps({"out_dir": str(out), "selected_model": selected, "threshold": t,
                      "runtime_sec": round(results["runtime_sec"], 1)}))
    return results


# ================================================================ infer
def infer_file(model, audio_path):
    base = {"score_kind": SCORE_KIND, "scope": SCOPE, "threshold": model["card"]["threshold"],
            "background_cutoff": BACKGROUND_CUTOFF,
            "segment": "one deterministic center 5 s segment; 1 to 5 s inputs zero padded; up to 30 s accepted"}
    try:
        y, sr = read_audio(audio_path)
    except Exception as e:
        return {**base, "status": "uncertain", "score": None, "reason": f"unreadable_audio ({type(e).__name__})"}
    v = validate_waveform(y, sr)
    if not v["ok"]:
        return {**base, "status": "uncertain", "score": None, "reason": v["reason"]}
    feats, reason = prepared_features(y, sr)
    if reason is not None:
        return {**base, "status": "uncertain", "score": None, "reason": reason}
    score = float(model_scores(model, feats[None])[0])
    if not np.isfinite(score):
        return {**base, "status": "uncertain", "score": None, "reason": "nonfinite_model_score"}
    status, reason = guarded_decision(score, model["card"]["threshold"])
    return {**base, "status": status, "score": score, "reason": reason}


# ================================================================ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    f.add_argument("--workers", type=int, default=4)
    f.add_argument("--commit", default=None, help="pin an explicit 40 hex commit instead of the API head")
    t = sub.add_parser("train")
    t.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    t.add_argument("--out-dir", required=True)
    i = sub.add_parser("infer")
    i.add_argument("--model-dir", required=True)
    i.add_argument("--audio", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        _require_under(a.data_dir, DEFAULT_DATA_DIR)
        if not 1 <= a.workers <= 8:
            ap.error("--workers must be 1..8")
        fetch(Path(a.data_dir), workers=a.workers, commit=a.commit)
    elif a.cmd == "train":
        _require_under(a.data_dir, DEFAULT_DATA_DIR)
        train(Path(a.data_dir), Path(a.out_dir))
    else:
        try:
            model = load_model(a.model_dir)
        except (ValueError, OSError) as e:
            print(json.dumps({"status": "error", "reason": f"model rejected: {e}"}))
            return 2
        print(json.dumps(infer_file(model, a.audio), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
