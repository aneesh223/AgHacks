"""Repeat a WAV clip until it is at least N seconds long (stdlib only).

Usage: python3 tools/demo/loop_clip.py IN.wav SECONDS OUT.wav
The output keeps the input's sample rate, channels and sample width and ends
on a whole number of repeats, so there is no cut in the middle of a call.
"""
import math
import sys
import wave


def loop(src, seconds, dst):
    if not seconds > 0:
        raise ValueError("SECONDS must be positive")
    with wave.open(src, "rb") as w:
        params = w.getparams()
        frames = w.readframes(params.nframes)
    if params.nframes == 0:
        raise ValueError("input has no audio")
    repeats = max(1, math.ceil(seconds * params.framerate / params.nframes))
    with wave.open(dst, "wb") as out:
        out.setparams(params)
        for _ in range(repeats):
            out.writeframes(frames)
    return repeats * params.nframes / params.framerate


def main(argv):
    if len(argv) != 4:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        length = loop(argv[1], float(argv[2]), argv[3])
    except (OSError, ValueError, wave.Error) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    print("wrote %s: %.1f s" % (argv[3], length))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
