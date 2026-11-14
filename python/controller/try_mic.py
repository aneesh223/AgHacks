#!/usr/bin/env python3
"""Try the mono insect band trigger on the laptop microphone.

    .venv/bin/python python/controller/try_mic.py --seconds 20

Prints one line per trigger event and a summary. Every line is labelled
UNTESTED: this is a person's bench check, not a measured result. Needs
sounddevice (not in requirements.txt):

    .venv/bin/python -m pip install sounddevice

--synthetic runs the same trigger on SYNTHETIC audio on a FakeClock
(no microphone) and labels its lines SYNTHETIC.
"""

import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from controller.audio import (EnergyTrigger, MicAudioSource,  # noqa: E402
                              MicUnavailable, SyntheticAudioSource)
from controller.clock import FakeClock, MonotonicClock  # noqa: E402

# DESIGN: frames captured in the first WARMUP_S after the stream opens are
# dropped before the trigger sees them. On Sat Nov 14 the MacBook Air built-in
# microphone gave 4 digital zero frames about 0.03 to 0.16 s after opening
# (COMPUTED, one 3 s diagnostic, not saved).
WARMUP_S = 0.25


def _device(arg):
    """A number selects a sounddevice index; other text is a name match."""
    if arg is None:
        return None
    return int(arg) if arg.strip().isdecimal() else arg


def _warmup(arg):
    v = float(arg)
    if not v >= 0.0:
        raise argparse.ArgumentTypeError("warm-up must be 0 or more seconds")
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError("warm-up must be finite")
    return v


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--device", default=None,
                   help="sounddevice input device: index number or name")
    p.add_argument("--warmup", type=_warmup, default=WARMUP_S,
                   help="seconds of frames to drop after the stream opens "
                        "(DESIGN default %.2f)" % WARMUP_S)
    p.add_argument("--synthetic", action="store_true",
                   help="SYNTHETIC audio on a FakeClock, no microphone")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    if args.warmup >= args.seconds:
        # Dropping every frame would print "0 silent frames" for a dead mic.
        p.error("--warmup must be shorter than --seconds")

    if args.synthetic:
        label, clock = "SYNTHETIC", FakeClock(0.0)
        src = SyntheticAudioSource(clock, seed=0, onset_s=min(2.0, args.seconds / 2))
    else:
        label, clock = "UNTESTED", MonotonicClock()
        src = MicAudioSource(clock, device=_device(args.device))
    try:
        src.start()
    except MicUnavailable as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    trig = EnergyTrigger(src.sr, src.frame)
    print("%s listening %.1f s: band %.0f to %.0f Hz, ratio %.1f, %d frames, "
          "floor RMS %.0e (DESIGN values), warm-up %.2f s (%s)" % (
              label, args.seconds, trig.band_lo, trig.band_hi, trig.ratio,
              trig.persist, trig.rms_floor, args.warmup,
              "DESIGN" if args.warmup == WARMUP_S else "set by --warmup"),
          flush=True)
    t0 = clock.now()
    discarded = processed = 0
    try:
        while clock.now() - t0 < args.seconds:
            if args.synthetic:
                clock.advance(0.05)
            else:
                time.sleep(0.05)
            for rx, frame in src.poll():
                if rx - t0 < args.warmup:
                    discarded += 1
                    continue
                processed += 1
                ev = trig.process(frame, rx)
                if ev:
                    print("%s trigger t=%.2f s ratio=%.1f" % (label, ev.t - t0, ev.ratio),
                          flush=True)
            if not trig.fresh(clock.now()) and clock.now() - t0 > trig.stale_s:
                print("%s audio stale: no frame for over %.1f s" % (label, trig.stale_s),
                      flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        src.stop()
    print("%s done: %d events, %d silent frames, %d bad frames, "
          "%d warm-up frames discarded, %d frames processed" % (
              label, trig.events, trig.silent_frames, trig.bad_frames,
              discarded, processed), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
