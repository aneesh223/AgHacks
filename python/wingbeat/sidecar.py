#!/usr/bin/env python3
"""Wingbeat inference sidecar for the BiteCount app.

The app server (server/app/server.py) is stdlib-only, so it cannot import
torch. This sidecar runs under the wingbeat venv, loads the trained
3-seed ensemble ONCE at startup, and answers inference requests over
localhost HTTP. The app server forwards POST /api/wingbeat here.

Why a sidecar instead of shelling out to infer.py per request: measured
on this machine, one infer.py run takes about 28 seconds wall clock
(torch plus librosa import plus 3 model loads), which blows past the
app client's 15 second timeout. The sidecar pays that cost once at
startup and then answers each request in about a second.

Usage (from the repo root; normally started by server/app/run_with_models.sh):
  .venv/bin/python python/wingbeat/sidecar.py --port 8003 --ensemble python/wingbeat/out

Port: DESIGN 8003 (8002 is the sonar bridge). WINGBEAT_SIDECAR_PORT
overrides the default; --port overrides both.

Endpoints:
  GET  /health   -> { ok, modelLoaded, modelVersion, classes, heldOutAccuracy, heldOutN }
  POST /predict  -> body: raw audio bytes (wav, webm, mp4, m4a). Returns the
                    /api/wingbeat contract JSON (see server/app/MODEL-INTEGRATION.md).

Honesty rules, enforced here, not in the client:
  - Top confidence below 0.50 returns species null, never a guess.
  - Confidence is a softmax probability, not a calibrated probability.
  - The model names mosquito species only. It never identifies crop pests.
  - Accuracy is never claimed above the measured ensemble number:
    73.90 percent on the held-out test set (n = 3452 windows).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from features import load_wav_mono, windows_from_audio, SR, WIN_SAMPLES
from infer import load_ensemble, predict_wav

MODEL_VERSION = "wingbeat-v1-ensemble"
HELD_OUT_ACCURACY = 0.7390  # COMPUTED: 3-seed ensemble, held-out test set
HELD_OUT_N = 3452           # COMPUTED: test windows, grouped split
CONFIDENCE_THRESHOLD = 0.50

# Model label -> (full scientific name, common name)
SPECIES_NAMES = {
    "ae aegypti": ("Aedes aegypti", "yellow fever mosquito"),
    "an arabiensis": ("Anopheles arabiensis", "malaria mosquito"),
    "an funestus ss": ("Anopheles funestus", "malaria mosquito"),
    "an gambiae ss": ("Anopheles gambiae", "African malaria mosquito"),
    "culex pipiens complex": ("Culex pipiens complex", "northern house mosquito"),
    "culex quinquefasciatus": ("Culex quinquefasciatus", "southern house mosquito"),
}

MODELS = None
CLASSES = None
INFER_LOCK = threading.Lock()


def log(msg):
    sys.stderr.write("[wingbeat-sidecar] %s\n" % msg)
    sys.stderr.flush()


def decode_to_wav(audio_bytes, content_type, tmpdir):
    """Decode raw audio bytes to a wav file in tmpdir for predict_wav.

    tmpdir is owned by the caller's request and removed by the caller.
    Returns a Path to a wav, or None if the audio cannot be decoded.
    Wav input is passed through untouched, so the inference path is
    bit-identical to running infer.py on the same file (an earlier
    version re-encoded to 8 kHz PCM_16 here and shifted confidences
    by up to 0.17 on 44.1 kHz clips). Anything else (webm from Chrome,
    mp4/m4a from iPhone Safari) is decoded with ffmpeg to 8 kHz mono
    wav, which must be installed for browser clips to work.
    """
    tmpdir = Path(tmpdir)
    raw_path = tmpdir / "input.bin"
    raw_path.write_bytes(audio_bytes)
    wav_path = tmpdir / "input.wav"
    is_wav = audio_bytes[:4] == b"RIFF" or "wav" in (content_type or "")
    try:
        if is_wav:
            wav_path.write_bytes(audio_bytes)
            y = load_wav_mono(wav_path, sr=SR)
        else:
            proc = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(raw_path),
                 "-ac", "1", "-ar", str(SR), str(wav_path)],
                capture_output=True, timeout=30,
            )
            if proc.returncode != 0:
                log("ffmpeg decode failed: %s" % proc.stderr.decode()[:200])
                return None
            y = load_wav_mono(wav_path, sr=SR)
    except Exception as exc:  # noqa: BLE001 - any decode failure is a null result
        log("decode failed: %s" % exc)
        return None
    if len(y) == 0:
        log("decode produced zero samples")
        return None
    return wav_path


def dominant_frequency(wav_path, lo_hz=200, hi_hz=1000):
    """Measured dominant tone: median per-window FFT peak, stability-checked.

    Wingbeat fundamentals sit at roughly 200 to 1000 Hz (README), so the
    search band is 200 to 1000 Hz: this also excludes 50/60 Hz mains hum
    and its harmonics, which an earlier 100 to 1200 Hz version returned
    as the "tone" on quiet clips. Per 2 s window, the peak must stand
    out (at least 5x that window's band median) to count as a tone.
    The reported value is the median peak across tone windows, and at
    least 60 percent of tone windows must agree within 15 percent of
    it. Otherwise there is no stable tone and the answer is None.
    """
    try:
        y = load_wav_mono(wav_path, sr=SR)
    except Exception:  # noqa: BLE001
        return None
    windows = windows_from_audio(y, hop_sec=2.0, pad_short=True)
    if not windows:
        return None
    freqs = np.fft.rfftfreq(WIN_SAMPLES, 1.0 / SR)
    band = (freqs >= lo_hz) & (freqs <= hi_hz)
    if not band.any():
        return None
    peaks = []
    for w in windows:
        mag = np.abs(np.fft.rfft(w * np.hanning(len(w))))
        band_mag = mag[band]
        band_freqs = freqs[band]
        idx = int(np.argmax(band_mag))
        peak = float(band_mag[idx])
        median = float(np.median(band_mag))
        if peak >= 5.0 * max(median, 1e-9):
            peaks.append(float(band_freqs[idx]))
    if len(peaks) < max(1, len(windows) // 2):
        return None
    med = float(np.median(peaks))
    agree = sum(1 for p in peaks if abs(p - med) <= 0.15 * med)
    if agree < max(1, int(np.ceil(0.6 * len(peaks)))):
        return None
    return int(round(med))


def classify(audio_bytes, content_type):
    """Full pipeline: decode, measure tone, run the ensemble.

    Returns the /api/wingbeat contract JSON. Never guesses: top
    confidence below 0.50 returns species null.
    """
    started = time.monotonic()
    # Request-owned temp dir: removed on return and on any exception.
    with tempfile.TemporaryDirectory(prefix="wingbeat-") as tmpdir:
        return _classify_in(audio_bytes, content_type, tmpdir, started)


def _classify_in(audio_bytes, content_type, tmpdir, started):
    wav_path = decode_to_wav(audio_bytes, content_type, tmpdir)
    if wav_path is None:
        return {
            "source": "model",
            "species": None,
            "speciesCommon": None,
            "confidence": None,
            "dominantFrequencyHz": None,
            "modelVersion": MODEL_VERSION,
            "latencyMs": int((time.monotonic() - started) * 1000),
            "message": "Could not decode the audio clip. Re-record and try again.",
        }
    hz = dominant_frequency(wav_path)
    with INFER_LOCK:
        result = predict_wav(MODELS, CLASSES, wav_path, hop_sec=1.0)
    latency_ms = int((time.monotonic() - started) * 1000)
    if result is None:
        return {
            "source": "model",
            "species": None,
            "speciesCommon": None,
            "confidence": None,
            "dominantFrequencyHz": hz,
            "modelVersion": MODEL_VERSION,
            "latencyMs": latency_ms,
            "message": "No usable audio windows in this clip. Re-record closer to the insect.",
        }
    top_label = result["prediction"]
    top_conf = result["confidence"]
    base = {
        "source": "model",
        "dominantFrequencyHz": hz,
        "modelVersion": MODEL_VERSION,
        "latencyMs": latency_ms,
        "heldOutAccuracy": HELD_OUT_ACCURACY,
        "heldOutN": HELD_OUT_N,
        "nWindows": result["n_windows"],
        "durationSec": result["duration_sec"],
        "probabilities": result["probabilities"],
    }
    if top_conf < CONFIDENCE_THRESHOLD:
        base.update({
            "species": None,
            "speciesCommon": None,
            "confidence": top_conf,
            "message": (
                "Uncertain: top confidence %.0f%% is below the 50%% threshold, "
                "so no species is reported. Re-record closer to the insect."
                % (top_conf * 100)
            ),
        })
        return base
    sci, common = SPECIES_NAMES.get(top_label, (top_label, None))
    base.update({
        "species": sci,
        "speciesCommon": common,
        "confidence": top_conf,
        "message": None,
    })
    return base


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        log("%s" % (fmt % args))

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Client went away (e.g. a timeout upstream). The inference
            # already ran; there is nothing left to do for this request.
            pass

    def do_GET(self):
        if self.path == "/health":
            self._send_json({
                "ok": MODELS is not None,
                "modelLoaded": MODELS is not None,
                "modelVersion": MODEL_VERSION,
                "classes": CLASSES,
                "heldOutAccuracy": HELD_OUT_ACCURACY,
                "heldOutN": HELD_OUT_N,
                "confidenceThreshold": CONFIDENCE_THRESHOLD,
            })
            return
        self._send_json({"error": "unknown endpoint: " + self.path}, status=404)

    def do_POST(self):
        if self.path != "/predict":
            self._send_json({"error": "unknown endpoint: " + self.path}, status=404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        content_type = self.headers.get("Content-Type") or ""
        if MODELS is None:
            self._send_json({
                "source": "model",
                "species": None,
                "speciesCommon": None,
                "confidence": None,
                "dominantFrequencyHz": None,
                "modelVersion": MODEL_VERSION,
                "message": "Model not loaded.",
            }, status=503)
            return
        started = time.monotonic()
        try:
            payload = classify(body, content_type)
        except Exception as exc:  # noqa: BLE001 - never crash on a bad clip
            log("classify failed: %s" % exc)
            self._send_json({
                "source": "model",
                "species": None,
                "speciesCommon": None,
                "confidence": None,
                "dominantFrequencyHz": None,
                "modelVersion": MODEL_VERSION,
                "message": "Inference failed on this clip: %s" % exc,
            }, status=500)
            return
        elapsed_ms = int((time.monotonic() - started) * 1000)
        log("predict bytes=%d species=%s conf=%s hz=%s total_ms=%d" % (
            len(body), payload.get("species"), payload.get("confidence"),
            payload.get("dominantFrequencyHz"), elapsed_ms))
        self._send_json(payload)


def build_parser():
    ap = argparse.ArgumentParser(description="Wingbeat inference sidecar")
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get("WINGBEAT_SIDECAR_PORT", "8003")))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ensemble", default="out",
                    help="Directory with seed_0.pt, seed_1.pt, seed_2.pt")
    return ap


def main():
    global MODELS, CLASSES
    args = build_parser().parse_args()

    started = time.monotonic()
    log("loading ensemble from %s ..." % args.ensemble)
    MODELS, CLASSES = load_ensemble(args.ensemble)
    log("ensemble loaded (%d models, %d classes) in %.1f s" % (
        len(MODELS), len(CLASSES), time.monotonic() - started))
    log("classes: %s" % ", ".join(CLASSES))

    # Warmup: the first real inference is slow (measured 16.3 s cold:
    # mel filterbank build, resample filters, first torch forward),
    # which would blow the app client's 15 s timeout on stage. Run one
    # full classify on a synthesized 44.1 kHz tone now, so the first
    # real request is fast. The warmup result is discarded.
    warm_started = time.monotonic()
    import io
    import wave
    tone_sr = 44100
    tone = (0.5 * np.sin(2 * np.pi * 480 *
                         np.arange(2 * tone_sr) / tone_sr)).astype(np.float32)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(tone_sr)
        wf.writeframes((tone * 32767).astype("<i2").tobytes())
    warm = classify(buf.getvalue(), "audio/wav")
    log("warmup inference done in %.1f s (result discarded, "
        "species=%s conf=%s)" % (
            time.monotonic() - warm_started, warm.get("species"),
            warm.get("confidence")))

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    log("listening on http://%s:%d (POST /predict, GET /health)" % (args.host, args.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")


if __name__ == "__main__":
    main()
