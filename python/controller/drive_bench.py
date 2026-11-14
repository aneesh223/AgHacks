"""PROPOSED manual drive bench, UNTESTED on hardware. Keys to drive tokens and nothing else.

    .venv/bin/python python/controller/drive_bench.py --port /dev/cu.usbmodemXXXX

It needs pyserial only: no phone, no microphone, no state machine. That is the point and the
risk. A sound, a stale phone feed or a controller HOLD cannot stop the base here; use
run.py --teleop for the drive that stops on a sound.

What still stops the base (all DESIGN): space, releasing the key (0.3 s), a loop stall over
150 ms, any keyboard or serial fault, q, Ctrl-C, and the Mega's own 500 ms deadman.

First power on: wheels off the ground and a hand on the battery switch.
Keys: r arm, then w forward, a left, d right (and the back key once the contract has BACK),
space halt (arm again with r), q quit.
"""

import argparse
import sys
import time

from controller.clock import MonotonicClock
from controller.paths import DEFAULT_LOG_DIR
from controller.state_machine import Output
from controller.teleop import Teleop

LABEL = "UNTESTED"
BOOT_WAIT_S = 3.0   # DESIGN, the Mega resets when the port opens (same wait as the Runner)
POLL_GAP_S = .150   # DESIGN, same keyboard poll bound as the Runner
CONFIRM_S = .5      # DESIGN, a drive reply is expected well inside this
# The bench has no state machine: Teleop is always shown a clean SEARCH, so only its own
# rules (arming, space, key freshness, faults) decide.
_CLEAR = Output("SEARCH", "HOLD", None)


class Bench:
    """One tick: read keys, read the Mega, send at most one drive token, report changes."""

    def __init__(self, clock, link, keyboard, out=None):
        self.clock = clock
        self.link = link
        self.keyboard = keyboard
        self.out = out if out is not None else (lambda line: print(line, flush=True))
        self.teleop = Teleop(clock)
        self.boot_deadline = clock.now() + BOOT_WAIT_S   # waiting while set
        self.poll_t = clock.now()
        self.mega_state = None
        self.mega_cause = None
        self.mega_rx = None        # when the last drive reply arrived
        self.sonar_cm = None
        self._want = None
        self._want_since = None
        self._unconfirmed_reported = False
        self._printed = None

    def _halt(self):
        self.teleop.latched = True
        self.teleop.action, self.teleop.key_t = "HALT", None
        self.link.send_drive("HALT")

    def _stop(self, what, error):
        print("%s error: %s fault: %r; sending HALT and stopping" % (LABEL, what, error),
              file=sys.stderr, flush=True)
        try:
            self._halt()
        except Exception as e:
            print("%s error: could not send HALT: %r (the Mega deadman is the stop now)" % (
                LABEL, e), file=sys.stderr, flush=True)

    def tick(self):
        """False when the run must end (quit key or a fault)."""
        try:
            keys = self.keyboard.poll()
        except Exception as e:
            self._stop("keyboard", e)
            return False
        key_rx = self.clock.now()
        quit_now = "q" in keys   # read before any discard: a stall must not swallow a quit
        if key_rx - self.poll_t > POLL_GAP_S + 1e-9:
            if keys:
                keys = self._discard(keys)
            else:
                self.teleop.key_t = None   # expire motion without latching an empty read
        self.poll_t = key_rx
        try:
            msgs = self.link.poll()
        except Exception as e:
            self._stop("serial", e)
            return False
        if keys and self.clock.now() - key_rx > POLL_GAP_S + 1e-9:
            keys = self._discard(keys)   # the serial read itself stalled after the key read
        now = self.clock.now()
        for m in msgs:
            if m.type == "drive":
                self.mega_state, self.mega_cause, self.mega_rx = m.state, m.cause, now
            elif m.type == "sonar":
                self.sonar_cm = m.distance_cm if m.valid else None
        if self.boot_deadline is not None and (
                any(m.type == "decision" and m.cause == "boot" for m in msgs)
                or now >= self.boot_deadline - 1e-9):
            self.boot_deadline = None
        booting = self.boot_deadline is not None
        if quit_now:
            keys = " "
        token = self.teleop.update(_CLEAR, keys, failed=booting, key_rx=key_rx)
        if token is not None and not booting:
            try:
                self.link.send_drive(token)
            except Exception as e:
                self.teleop.retry = True
                self._stop("serial", e)
                return False
        silent = self._check_confirmation(now, booting)
        self._report(now, booting, silent)
        return not quit_now

    def _discard(self, keys):
        print("%s warning: keys discarded, the loop stalled over 150 ms (DESIGN); "
              "arm again with r" % LABEL, file=sys.stderr, flush=True)
        return " "   # the whole batch, including an arm key

    def _check_confirmation(self, now, booting):
        """Every token, HALT included, is answered by a drive reply, and the tokens repeat every
        0.1 s. So the Mega confirms what is asked only while a matching reply is fresh; a reply
        cached from before a pulled cable does not count. Returns True while replies are stale."""
        want = self.teleop.action
        if booting or want != self._want:
            self._want, self._want_since, self._unconfirmed_reported = want, now, False
        fresh = self.mega_rx is not None and now - self.mega_rx < CONFIRM_S - 1e-9
        if fresh and self.mega_state == want:
            self._unconfirmed_reported = False
        elif now - self._want_since >= CONFIRM_S - 1e-9 and not self._unconfirmed_reported:
            self._unconfirmed_reported = True
            self.out("%s bench warning: the Mega has not confirmed %s for %.1f s (no matching "
                     "drive reply). Is the drive sketch uploaded, is this the right port, is "
                     "the cable in?" % (LABEL, want, CONFIRM_S))
        return not booting and not fresh

    def _report(self, now, booting, silent):
        key = (self.teleop.action, self.teleop.latched, self.mega_state, self.mega_cause, booting,
               silent)
        if key == self._printed:
            return
        self._printed = key
        if self.mega_state is None:
            mega = "none yet"
        elif silent:
            mega = "no reply for %.1f s (last %s)" % (CONFIRM_S, self.mega_state)
        else:
            mega = "%s(%s)" % (self.mega_state, self.mega_cause)
        sonar = "no echo" if self.sonar_cm is None else "%.0f cm" % self.sonar_cm
        self.out("%s bench t=%.2f keys=%s armed=%s mega=%s sonar=%s%s" % (
            LABEL, now, self.teleop.action, "no" if self.teleop.latched else "yes", mega, sonar,
            " waiting for the Mega boot reply" if booting else ""))

    def close(self):
        """Final HALT, whatever the state."""
        try:
            self._halt()
        except Exception as e:
            print("%s error: could not send the final HALT: %r" % (LABEL, e),
                  file=sys.stderr, flush=True)


def _run(args, keyboard):
    import run as run_cli   # the signal helpers of the controller CLI
    from controller.protocol import encode_drive
    from controller.serial_link import MegaLink, SerialTransport, SerialUnavailable
    clock = MonotonicClock()
    try:
        transport = SerialTransport(args.port)
    except SerialUnavailable as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    link = bench = None
    old = run_cli.install_signal_handlers(teleop=True)
    try:
        link = MegaLink(transport, clock, args.log_dir, source="USB", port=args.port)
        bench = Bench(clock, link, keyboard)
        print("%s MANUAL DRIVE BENCH (PROPOSED) on %s. No sound stop, no phone check: only "
              "the keys and the Mega deadman stop the base. Keep a hand on the battery switch."
              % (LABEL, args.port), file=sys.stderr, flush=True)
        print("%s keys: r arm, w forward, a left, d right, space halt, q quit." % LABEL,
              file=sys.stderr, flush=True)
        while bench.tick():
            time.sleep(bench.teleop.wait_s(args.tick_ms / 1000.))
    except KeyboardInterrupt:
        pass
    finally:
        ignored = run_cli.ignore_signals(teleop=True)
        try:
            if bench is not None:
                bench.close()
            else:
                transport.write(encode_drive("HALT"))
        except BaseException as e:
            print("error: could not send the final HALT: %r" % (e,), file=sys.stderr)
        try:
            (link.close if link is not None else transport.close)()
        except BaseException:
            pass
        run_cli.restore_signal_handlers(ignored)
        run_cli.restore_signal_handlers(old)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="Mega serial device (arduino-cli board list shows it)")
    p.add_argument("--log-dir", default=DEFAULT_LOG_DIR, help="where mega-*.jsonl goes")
    p.add_argument("--tick-ms", type=float, default=20.0, help="loop period, at most 50 (DESIGN)")
    args = p.parse_args(argv)
    if not args.port:
        print("error: --port DEVICE is required (arduino-cli board list shows it).",
              file=sys.stderr)
        return 2
    if not 0 < args.tick_ms <= 50:
        print("error: --tick-ms must be positive and at most 50 (DESIGN)", file=sys.stderr)
        return 2
    from controller.teleop import Keyboard
    try:
        with Keyboard() as keyboard:
            return _run(args, keyboard)
    except ValueError:
        print("error: drive_bench needs stdin to be a terminal (it reads single keys).",
              file=sys.stderr)
        return 2
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
