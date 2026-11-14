#!/usr/bin/env python3
"""Run the shared serial vectors and timed scenarios against a Mega.

    .venv/bin/python python/controller/contract_check.py
        FakeMega on a FakeClock. Every result line is SYNTHETIC.

    .venv/bin/python python/controller/contract_check.py --port /dev/cu.usbmodem1101
        The real Mega over pyserial (exclusive, 115200 8N1) on the laptop's
        monotonic clock. Opening the port resets the Mega, so each check
        waits up to 3 s (DESIGN) for the boot reply. Results are UNTESTED
        until a person also observes the LEDs follow the commands.

Vectors: docs/interfaces/serial_vectors.json (PROPOSED contract).
Exit 0 when every check passes, 1 on any failure, 2 when pyserial is
missing or the port cannot be opened.
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from controller import contract  # noqa: E402
from controller.paths import REPO_ROOT  # noqa: E402

VECTORS_PATH = os.path.join(REPO_ROOT, "docs", "interfaces", "serial_vectors.json")


def load_vectors():
    with open(VECTORS_PATH, encoding="utf-8") as f:
        return json.load(f)


def run_check(harness, label, group="all"):
    vectors = load_vectors()
    results = []
    for name, check in (("decision", contract.run_all), ("drive", contract.run_drive)):
        if group not in ("all", name):
            continue
        part = check(harness, vectors)
        results += part
        for r in part:
            print("%s %s" % (label, r), flush=True)
        print("%s %s group: %d checks, %d failed, %d not run" % (
            label, name, len(part), sum(r.ok is False for r in part),
            sum(r.ok is None for r in part)), flush=True)
    failed = [r for r in results if r.ok is False]
    print("%s summary: %d checks, %d passed, %d failed, %d not run" % (
        label, len(results), sum(r.ok is True for r in results), len(failed),
        sum(r.ok is None for r in results)), flush=True)
    return 1 if failed else 0


def fake_harness():
    from controller.clock import FakeClock
    from controller.fakes import FakeMega
    from controller.serial_link import FakeTransport
    clock = FakeClock(0.0)
    return contract.Harness(lambda: FakeTransport(FakeMega(clock, distance_cm=120.0)),
                            clock, clock.advance)


def serial_harness(port):
    from controller.clock import MonotonicClock
    from controller.serial_link import SerialTransport
    # Fail fast (pyserial missing, port busy or absent) before any output.
    SerialTransport(port).close()
    return contract.Harness(lambda: SerialTransport(port), MonotonicClock(), time.sleep)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="real Mega serial device; omit for FakeMega")
    p.add_argument("--group", choices=("all", "decision", "drive"), default=None,
                   help="independent PROPOSED contract group. Default: all on the "
                        "FakeMega; decision on a real port, because the drive group "
                        "commands motion and must be asked for by name")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    if not args.port:
        return run_check(fake_harness(), "SYNTHETIC", args.group or "all")
    args.group = args.group or "decision"
    from controller.serial_link import SerialUnavailable
    try:
        harness = serial_harness(args.port)
    except SerialUnavailable as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    except Exception as e:  # serial.SerialException and OSError
        print("error: cannot open %s: %s" % (args.port, e), file=sys.stderr)
        return 2
    print("UNTESTED hardware run on %s: a PASS here is not a hardware result until "
          "a person observes the LEDs follow TREAT, HOLD, STOP." % args.port, flush=True)
    if args.group != "decision":
        print("UNTESTED drive check can move the base; a person must stay within "
              "reach of the base power switch.", flush=True)
    return run_check(harness, "UNTESTED", args.group)


if __name__ == "__main__":
    sys.exit(main())
