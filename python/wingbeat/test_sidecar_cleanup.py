#!/usr/bin/env python3
"""Regression checks for sidecar.py: request temp cleanup and port default.

Each classify() call must remove the temp files it created, on success,
on decode failure, and when inference raises. The WAV handed to
predict_wav must stay byte-identical to the request body. predict_wav
is replaced by a recorder here, so no model loads and no accuracy is
measured. Temp files are confined to a test-owned tempfile.tempdir.

Run: ../../.venv/bin/python test_sidecar_cleanup.py
"""

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sidecar  # noqa: E402


def tone_wav(sr=44100, seconds=2.0):
    t = np.arange(int(sr * seconds)) / sr
    pcm = (0.5 * np.sin(2 * np.pi * 480 * t) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="wingbeat-cleanup-test-")
        self.addCleanup(shutil.rmtree, self.root, True)
        patcher = mock.patch.object(tempfile, "tempdir", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.seen = []

    def leftovers(self):
        return os.listdir(self.root)

    def fake_predict(self, models, classes, wav_path, hop_sec=1.0):
        self.seen.append(Path(wav_path).read_bytes())
        return {"prediction": "ae aegypti", "confidence": 0.9,
                "n_windows": 1, "duration_sec": 2.0,
                "probabilities": {"ae aegypti": 0.9}}

    def test_success_removes_temp_and_passes_wav_bit_identical(self):
        body = tone_wav()
        with mock.patch.object(sidecar, "predict_wav", self.fake_predict):
            out = sidecar.classify(body, "audio/wav")
        self.assertEqual(out["species"], "Aedes aegypti")
        self.assertEqual(self.seen, [body])
        self.assertEqual(self.leftovers(), [])

    def test_invalid_audio_removes_temp(self):
        out = sidecar.classify(b"this is not audio at all" * 100, "audio/wav")
        self.assertIsNone(out["species"])
        self.assertEqual(self.leftovers(), [])

    def test_ffmpeg_decode_failure_removes_temp(self):
        out = sidecar.classify(b"not webm either" * 50, "audio/webm")
        self.assertIsNone(out["species"])
        self.assertEqual(self.leftovers(), [])

    def test_inference_exception_removes_temp(self):
        def boom(*a, **k):
            raise RuntimeError("inference blew up")
        with mock.patch.object(sidecar, "predict_wav", boom):
            with self.assertRaises(RuntimeError):
                sidecar.classify(tone_wav(), "audio/wav")
        self.assertEqual(self.leftovers(), [])

    def test_other_temp_paths_untouched(self):
        keep = Path(self.root) / "wingbeat-not-mine"
        keep.mkdir()
        (keep / "input.wav").write_bytes(b"x")
        with mock.patch.object(sidecar, "predict_wav", self.fake_predict):
            sidecar.classify(tone_wav(), "audio/wav")
        self.assertEqual(self.leftovers(), ["wingbeat-not-mine"])
        self.assertTrue((keep / "input.wav").exists())


class PortDefaultTests(unittest.TestCase):
    def parsed_port(self, env):
        code = ("import sys; sys.argv=['sidecar.py']; import sidecar; "
                "print(sidecar.build_parser().parse_args().port)")
        out = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env,
                             capture_output=True, text=True, check=True)
        return int(out.stdout.strip())

    def test_default_port_8003_and_env_override(self):
        env = dict(os.environ)
        env.pop("WINGBEAT_SIDECAR_PORT", None)
        self.assertEqual(self.parsed_port(env), 8003)
        env["WINGBEAT_SIDECAR_PORT"] = "9124"
        self.assertEqual(self.parsed_port(env), 9124)


if __name__ == "__main__":
    unittest.main(verbosity=2)
