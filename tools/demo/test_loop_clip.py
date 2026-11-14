"""loop_clip: whole repeats, same format, clear errors. Run: python3 tools/demo/test_loop_clip.py"""
import os
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loop_clip


def write(path, nframes, rate=8000):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((bytes(range(256)) * (nframes * 2 // 256 + 1))[: nframes * 2])


class TestLoopClip(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.dir.name, "in.wav")
        self.dst = os.path.join(self.dir.name, "out.wav")

    def tearDown(self):
        self.dir.cleanup()

    def test_whole_repeats_cover_the_requested_time(self):
        write(self.src, 8000 * 3)  # 3 s
        length = loop_clip.loop(self.src, 10, self.dst)
        self.assertEqual(length, 12.0)  # 4 whole repeats, never a cut call
        with wave.open(self.dst, "rb") as w, wave.open(self.src, "rb") as s:
            self.assertEqual(w.getnframes(), 4 * s.getnframes())
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()),
                             (s.getnchannels(), s.getsampwidth(), s.getframerate()))
            self.assertEqual(w.readframes(s.getnframes()), s.readframes(s.getnframes()))

    def test_shorter_request_still_writes_one_repeat(self):
        write(self.src, 8000 * 3)
        self.assertEqual(loop_clip.loop(self.src, 1, self.dst), 3.0)

    def test_bad_input_exits_1_and_bad_usage_exits_2(self):
        self.assertEqual(loop_clip.main(["loop_clip.py", "missing.wav", "5", self.dst]), 1)
        write(self.src, 8000)
        self.assertEqual(loop_clip.main(["loop_clip.py", self.src, "0", self.dst]), 1)
        self.assertEqual(loop_clip.main(["loop_clip.py", self.src]), 2)

    def test_committed_clips_are_16_bit_mono_48k(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "demo", "clips")
        for name in ("cricket.wav", "cicada.wav"):
            with wave.open(os.path.join(root, name), "rb") as w:
                self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, 48000), name)
                self.assertGreater(w.getnframes() / w.getframerate(), 5.0, name)


if __name__ == "__main__":
    unittest.main()
