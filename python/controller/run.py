#!/usr/bin/env python3
"""Laptop controller CLI.

Live (UNTESTED on hardware):
    .venv/bin/python python/controller/run.py --port /dev/cu.usbmodem1101 \\
        --run-id <brain run id> [--bearing-file F] [--gate-file F | --demo-gate]

SYNTHETIC (no hardware, FakeClock, finishes immediately):
    .venv/bin/python python/controller/run.py --simulate --seconds 20

The controller binds no socket. It owns the Mega serial port, tails the
pose receiver's file for --run-id, and reads the microphone. Without
--port it refuses to run live. --enable-drive prints drive commands unless --teleop explicitly enables
the PROPOSED keyboard serial drive path (UNTESTED on hardware).
--confirm-classifier (PROPOSED, opt in) confirms each audio trigger with the
committed pest-sound-m3 model before the machine may approach (live
UNTESTED; --simulate uses a SYNTHETIC fake classifier instead).
"""

import argparse
import os
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from controller.paths import DEFAULT_LOG_DIR, DEFAULT_RECEIVER_DIR  # noqa: E402

DRIVE_WARNING = ("WARNING: --enable-drive is on, but NO MOTOR BASE EXISTS. Drive "
                 "commands are only printed and logged (UNTESTED).")
# The --teleop key legend; the key map itself is controller.teleop.MOTION_KEYS.
TELEOP_KEYS = "w forward, s back, a left, d right, space halt, r resume"


def interrupt_handler(signum, frame):
    """Handled signals become KeyboardInterrupt, so the live loop's
    finally block sends HOLD (also HALT in teleop) before the port closes."""
    raise KeyboardInterrupt("signal %d" % signum)


def install_signal_handlers(teleop=False):
    old = {}
    for name in ("SIGTERM", "SIGHUP") + (("SIGTSTP", "SIGQUIT") if teleop else ()):
        sig = getattr(signal, name, None)
        if sig is not None:
            old[sig] = signal.signal(sig, interrupt_handler)
    return old


def ignore_signals(teleop=False):
    """Ignore shutdown signals until cleanup finishes; return old handlers."""
    old = {}
    for name in ("SIGINT", "SIGTERM", "SIGHUP") + (("SIGTSTP", "SIGQUIT") if teleop else ()):
        sig = getattr(signal, name, None)
        if sig is not None:
            old[sig] = signal.signal(sig, signal.SIG_IGN)
    return old


def restore_signal_handlers(old):
    for sig, handler in old.items():
        signal.signal(sig, handler)


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="Mega serial device (required for a live run)")
    p.add_argument("--simulate", action="store_true",
                   help="run a SYNTHETIC scenario on fakes and a FakeClock")
    p.add_argument("--run-id", help="the Brain phone's run id (live)")
    p.add_argument("--receiver-dir", default=DEFAULT_RECEIVER_DIR,
                   help="pose receiver output dir (default %(default)s)")
    p.add_argument("--bearing-file", help="JSONL bearing feed to tail (live)")
    p.add_argument("--gate-file", help="JSONL gate messages to tail (live)")
    p.add_argument("--demo-gate", action="store_true",
                   help="DEMO gate from the phone's heuristic sigma (never eval)")
    p.add_argument("--enable-drive", action="store_true",
                   help="print drive commands; serial drive requires --teleop")
    p.add_argument("--teleop", action="store_true",
                   help="PROPOSED keyboard drive (%s); UNTESTED on hardware" % TELEOP_KEYS)
    p.add_argument("--confirm-classifier", action="store_true",
                   help="PROPOSED: confirm each audio trigger with pest-sound-m3 "
                        "(needs coremltools; --simulate uses a SYNTHETIC fake)")
    p.add_argument("--confirm-labels", default=None,
                   help="comma separated target labels from PestSoundLabels.json "
                        "(default: the insect classes; never deer or wild_boar)")
    p.add_argument("--log-dir", default=DEFAULT_LOG_DIR,
                   help="where mega-*.jsonl and controller-*.jsonl go")
    p.add_argument("--seconds", type=float, default=None,
                   help="stop after this long (simulate default 20)")
    p.add_argument("--tick-ms", type=float, default=50.0, help="loop period")
    return p.parse_args(argv)


def fmt(label, t, out):
    drive = out.drive["action"] if out.drive else None
    return "%s t=%.2f state=%s mega=%s drive=%s reasons=%s" % (
        label, t, out.state, out.mega_cmd, drive, "; ".join(out.reasons) or "-")


def live_status_key(out):
    """What makes the live loop print a new line. The reasons are part of it, so the line on
    screen never names a hold reason that no longer applies (the event log still records state,
    command and drive changes only)."""
    return (out.state, out.mega_cmd, out.drive, tuple(out.reasons))


def print_confirm(label, runner):
    for line in runner.confirm_new:
        print(line, flush=True)
    runner.confirm_new.clear()


def confirm_summary(label, confirm):
    c = confirm.counts
    return "%s confirmations: confirmed=%d not_confirmed=%d cancelled=%d ignored_triggers=%d" % (
        label, c["CONFIRMED"], c["NOT_CONFIRMED"], c["CANCELLED"], c["ignored_triggers"])


def synthetic_classifier(samples, sample_rate):
    """SYNTHETIC stand in for --simulate: names every window Cricket at 0.99."""
    from controller.confirm import Verdict
    return Verdict("cricket", "Cricket", 0.99, None)


def simulate(args, keyboard=None):
    from controller.fakes import SimWorld
    seconds = 20.0 if args.seconds is None else args.seconds
    world = SimWorld(args.log_dir, seed=1, enable_drive=args.enable_drive,
                     sound_at=4.0, bearing_at=5.0, bearing_deg=25.0,
                     gate_decision="TREAT", tick_s=args.tick_ms / 1000.0)
    world.runner.event_log_path = os.path.join(
        args.log_dir, "controller-SYNTHETIC-%s.jsonl" % time.strftime("%Y%m%dT%H%M%S"))
    if args.teleop:
        from controller.teleop import Teleop
        # ponytail: a single rehearsal burst; the next repeat falls beyond this run.
        world.audio.burst_on_s, world.audio.burst_off_s = 2.0, seconds  # SYNTHETIC seconds
        world.runner.teleop = Teleop(world.clock)
        world.runner.keyboard = keyboard
    if args.confirm_classifier:
        from controller.confirm import Confirmer, inline_submit
        world.runner.confirm = Confirmer(synthetic_classifier, world.trigger.sr,
                                         submit=inline_submit,
                                         model="SYNTHETIC fake classifier",
                                         targets=args.confirm_targets)
        print("SYNTHETIC classifier confirmation on: a fake that names every 5.0 s "
              "window Cricket at 99 percent (SYNTHETIC, not the model)", flush=True)
    last = None
    old_handlers = install_signal_handlers(teleop=True) if args.teleop else {}
    try:
        while world.clock.now() < seconds - 1e-9:
            out = world.step()
            print_confirm("SYNTHETIC", world.runner)
            key = (out.state, out.mega_cmd, out.drive)
            if key != last:
                print(fmt("SYNTHETIC", world.clock.now(), out), flush=True)
                last = key
            if args.teleop:
                world.tick_s = world.runner.teleop.wait_s(args.tick_ms / 1000.)
                time.sleep(world.tick_s)
    except KeyboardInterrupt:
        pass
    finally:
        if args.teleop:
            ignored = ignore_signals(teleop=True)
            try:
                world.runner.halt_drive()
            finally:
                world.link.close()
                world.audio.stop()
                restore_signal_handlers(ignored)
                restore_signal_handlers(old_handlers)
    print("SYNTHETIC done: mega lines ok=%d bad=%d, host lines sent=%d, fake Mega "
          "state=%s" % (world.link.lines_ok, world.link.lines_bad, world.link.sent,
                        world.mega.state), flush=True)
    if world.runner.confirm is not None:
        print(confirm_summary("SYNTHETIC", world.runner.confirm), flush=True)
    return 0


def live(args, keyboard=None):
    from controller.audio import EnergyTrigger, MicAudioSource, MicUnavailable
    from controller.clock import MonotonicClock
    from controller.feeds import (JsonlFileFeed, NullFeed, PhoneFileFeed,
                                  validate_bearing, validate_gate)
    from controller.runner import Runner
    from controller.serial_link import MegaLink, SerialTransport, SerialUnavailable
    from controller.state_machine import Config, StateMachine

    clf = None
    if args.confirm_classifier:
        # Before any feed, microphone or serial port is opened.
        from controller import pest_classifier
        try:
            clf = pest_classifier.load()
        except pest_classifier.ClassifierUnavailable as e:
            print("error: --confirm-classifier: %s" % e, file=sys.stderr)
            return 2
        print("UNTESTED classifier %s loaded in %.2f s (COMPUTED, this machine)" % (
            clf.model, clf.load_s), flush=True)
    clock = MonotonicClock()
    try:
        phone = PhoneFileFeed(clock, args.receiver_dir, args.run_id)
    except ValueError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    bearing = (JsonlFileFeed(clock, args.bearing_file, validate_bearing)
               if args.bearing_file else NullFeed())
    if args.demo_gate:
        from controller.gate_adapter import DemoGateFeed
        gate = DemoGateFeed(clock, phone)
        print("DEMO: gate decisions come from the phone's heuristic sigma_m; "
              "never an eval number.", file=sys.stderr)
    elif args.gate_file:
        gate = JsonlFileFeed(clock, args.gate_file, validate_gate)
    else:
        gate = NullFeed()
    try:
        transport = SerialTransport(args.port)
    except SerialUnavailable as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    boot_deadline = clock.now() + 3.0  # DESIGN Mega reset wait, as in Runner
    audio = link = runner = None
    mic_unavailable = False
    old_handlers = {}
    try:
        old_handlers = install_signal_handlers(teleop=args.teleop)
        audio = MicAudioSource(clock)
        link = MegaLink(transport, clock, args.log_dir, source="USB", port=args.port)
        audio.start()
        runner = Runner(clock, phone, bearing, gate, audio,
                        EnergyTrigger(audio.sr, audio.frame), link,
                        StateMachine(Config(enable_drive=args.enable_drive)),
                        event_log_path=os.path.join(
                            args.log_dir, "controller-%s.jsonl" % time.strftime("%Y%m%dT%H%M%S")),
                        label="UNTESTED", reopen=lambda: SerialTransport(args.port))
        if args.teleop:
            from controller.teleop import Teleop
            runner.teleop = Teleop(clock)
            runner.keyboard = keyboard
        if clf is not None:
            from controller.confirm import Confirmer, thread_submit
            runner.confirm = Confirmer(clf, audio.sr, submit=thread_submit, model=clf.model,
                                       targets=args.confirm_targets)
        print("UNTESTED live run: port %s, run id %s, logs in %s" % (
            args.port, args.run_id, args.log_dir), flush=True)
        t_end = None if args.seconds is None else clock.now() + args.seconds
        last = None
        while t_end is None or clock.now() < t_end:
            out = runner.tick()
            if runner.confirm is not None:
                print_confirm("UNTESTED", runner)
            key = live_status_key(out)
            if key != last:
                print(fmt("UNTESTED", clock.now(), out), flush=True)
                last = key
            time.sleep(runner.teleop.wait_s(args.tick_ms / 1000.) if args.teleop
                       else args.tick_ms / 1000.)
    except MicUnavailable as e:
        mic_unavailable = True
        print("error: %s" % e, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        pass
    finally:
        # Ignore repeated signals until HALT/HOLD and device closure finish.
        ignored = ignore_signals(teleop=args.teleop)
        from controller.protocol import encode_drive, encode_host
        tokens = ("HALT", "HOLD") if args.teleop else (() if mic_unavailable else ("HOLD",))
        if mic_unavailable and clock.now() < boot_deadline:
            tokens = ()
        for token in tokens:
            try:
                if link is not None:
                    (link.send_drive if token == "HALT" else link.send)(token)
                else:
                    transport.write((encode_drive if token == "HALT" else encode_host)(token))
            except BaseException as e:
                print("error: could not send the final %s: %r" % (token, e), file=sys.stderr)
        closes = ([audio.stop] if audio is not None else []) + [
            link.close if link is not None else transport.close]
        for close in closes:
            try:
                close()
            except BaseException:
                pass
        restore_signal_handlers(ignored)
        restore_signal_handlers(old_handlers)
    if runner is not None and runner.confirm is not None:
        print(confirm_summary("UNTESTED", runner.confirm), flush=True)
    return 0


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    args.confirm_targets = None
    if args.confirm_labels is not None and not args.confirm_classifier:
        print("error: --confirm-labels needs --confirm-classifier", file=sys.stderr)
        return 2
    if args.confirm_classifier:
        # Checked against the labels file before any port, feed or microphone.
        from controller import pest_classifier
        try:
            args.confirm_targets = pest_classifier.resolve_targets(args.confirm_labels)
        except pest_classifier.ClassifierUnavailable as e:
            print("error: --confirm-classifier: %s" % e, file=sys.stderr)
            return 2
    if args.teleop:
        if not args.enable_drive or not (args.port or args.simulate):
            print("error: --teleop requires --enable-drive and --port (or --simulate)",
                  file=sys.stderr)
            return 2
        import math
        if not math.isfinite(args.tick_ms) or not 0 < args.tick_ms <= 50:
            print("error: --teleop needs a positive --tick-ms at most 50 (DESIGN)",
                  file=sys.stderr)
            return 2
        print("UNTESTED: PROPOSED teleop can move the base; a person must stay "
              "within reach of the base power switch.", file=sys.stderr, flush=True)
        print("teleop keys: %s. Press r in healthy SEARCH first, then a motion key."
              % TELEOP_KEYS, file=sys.stderr, flush=True)
    elif args.enable_drive:
        print(DRIVE_WARNING, file=sys.stderr, flush=True)
    os.makedirs(args.log_dir, exist_ok=True)
    if args.teleop:
        from controller.teleop import Keyboard
        try:
            with Keyboard() as keyboard:
                if args.simulate:
                    return simulate(args, keyboard)
                if not args.run_id:
                    print("error: a live run needs --run-id (the Brain phone\'s run id).",
                          file=sys.stderr)
                    return 2
                return live(args, keyboard)
        except (ValueError, OSError) as e:
            print("error: %s" % e, file=sys.stderr)
            return 2
    if args.simulate:
        return simulate(args)
    if not args.port:
        print("error: refusing to run live without --port DEVICE. Use --simulate "
              "for a SYNTHETIC run on fakes.", file=sys.stderr)
        return 2
    if not args.run_id:
        print("error: a live run needs --run-id (the Brain phone's run id).",
              file=sys.stderr)
        return 2
    return live(args)


if __name__ == "__main__":
    sys.exit(main())
