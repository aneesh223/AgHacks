#!/usr/bin/env python3
"""Writes the audio files the simulator file-input tests classify.

Usage: python3 apps/ios/ui-checks/make_audio_inputs.py <output-dir>

cricket_16k.wav wraps the committed 16 kHz cricket fixture (licence and attribution in
apps/ios/pest-sound-checks/fixtures/NOTICE.md). white_noise_48k.wav and silence_48k.wav are
SYNTHETIC (seeded noise at about -20 dBFS, and digital silence). Standard library only.
"""
import pathlib
import random
import struct
import sys
import wave

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE.parent / "pest-sound-checks" / "fixtures"


def write(path, rate, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    write(out / "cricket_16k.wav", 16000, (FIXTURES / "cricket_16k.s16").read_bytes())
    rng = random.Random(20261114)  # SYNTHETIC, fixed seed
    noise = struct.pack("<%dh" % (48000 * 10), *(int(rng.gauss(0, 3277)) for _ in range(48000 * 10)))
    write(out / "white_noise_48k.wav", 48000, noise)
    write(out / "silence_48k.wav", 48000, bytes(2 * 48000 * 10))
    print("wrote 3 files to", out)


if __name__ == "__main__":
    main()
