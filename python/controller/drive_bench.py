"""PROPOSED manual drive bench, UNTESTED on hardware. Keys to drive tokens and nothing else.

    .venv/bin/python python/controller/drive_bench.py --port /dev/cu.usbmodemXXXX

It needs pyserial only: no phone, no microphone, no state machine. That is the point and the
risk. A sound, a stale phone feed or a controller HOLD cannot stop the base here; use
run.py --teleop for the drive that stops on a sound.

What stops the base from this side (all DESIGN): space, releasing the key (0.3 s), a loop
stall over 150 ms, a paste of keys, 10 s armed without a motion key, a Mega restart, 1.0 s
without any line from the Mega (the port is then opened again, which resets the Mega: a Mega
that reset by itself is otherwise held in its bootloader by the tokens this program keeps
sending), any keyboard or serial fault, q and Ctrl-C. If this program is
killed or the laptop dies, only the Mega's own 500 ms deadman stops the motors, and that
exists only if the drive sketch is the one on the board: check it first (README, first power
on). Close every other program that reads the port (the Arduino Serial Monitor, bridge.py).

First power on: wheels off the ground and a hand on the battery switch.
Keys: r arm, then w forward, s back, a left, d right, space halt (arm again with r), q quit.
Hold a key to keep moving; the terminal's key repeat keeps it fed.
"""

import argparse
import sys
import time

from controller.clock import MonotonicClock
from controller.paths import DEFAULT_LOG_DIR
from controller.state_machine import Output
from controller.teleop import Teleop

LABEL = "UNTESTED"
BOOT_WAIT_S = 3.0     # DESIGN, the Mega resets when the port opens (same wait as the Runner)
POLL_GAP_S = .150     # DESIGN, same keyboard poll bound as the Runner
CONFIRM_S = .5        # DESIGN, a drive reply is expected well inside this
SILENT_S = 1.0        # DESIGN, no line of any kind from the Mega for this long disarms
ARMED_IDLE_S = 10.0   # DESIGN, armed this long without a motion key disarms
PASTE_MAX = 8         # DESIGN, more keys than this in one read is a paste, not typing
NAG_S = 1.0           # DESIGN, repeat period of the still moving after HALT warning
# The bench has no state machine: Teleop is always shown a clean SEARCH, so only its own
# rules (arming, space, key freshness, faults) decide.
_CLEAR = Output("SEARCH", "HOLD", None)


def key_legend():
    from controller.protocol import DRIVE_TOKENS
    back = ", s back" if "BACK" in DRIVE_TOKENS else ""
    return "keys: r arm, w forward%s, a left, d right, space halt, q quit" % back


class Bench:
    """One tick: read keys, read the Mega, send at most one drive token, report changes."""

    def __init__(self, clock, link, keyboard, out=None, wall=None, reopen=None):
        self.clock = clock
        self.link = link
        self.keyboard = keyboard
        self.reopen = reopen             # opens the port again; None in most SYNTHETIC tests
        self.out = out if out is not None else (lambda line: print(line, flush=True))
        self.wall = wall if wall is not None else time.time
        self.teleop = Teleop(clock)
        self.fault = False               # a keyboard or serial fault ended the run
        now = clock.now()
        self.boot_deadline = now + BOOT_WAIT_S   # waiting while set
        self.poll_t = now
        self.wall_t = self.wall()
        self.mega_state = None
        self.mega_cause = None
        self.mega_rx = None              # when the last drive reply arrived
        self.sonar_cm = None
        self._quiet_since = now          # last line of any kind from the Mega (or boot end)
        self._quiet_reported = False
        self._reopened = False           # the port was reopened and no line has come since
        self._idle_since = now
        self._want = None
        self._want_since = now
        self._unconfirmed_reported = False
        self._nag_t = None
        self._printed = None

    def _halt(self):
        self.teleop.latched = True
        self.teleop.action, self.teleop.key_t = "HALT", None
        self.link.send_drive("HALT")

    def _stop(self, what, error):
        self.fault = True
        print("%s error: %s fault: %r; sending HALT and stopping" % (LABEL, what, error),
              file=sys.stderr, flush=True)
        try:
            self._halt()
        except Exception as e:
            print("%s error: could not send HALT: %r (only the Mega deadman can stop the "
                  "motors now)" % (LABEL, e), file=sys.stderr, flush=True)

    def _reopen(self, now):
        """Close the port and open it again. On a real Mega that is a reset (the DTR line,
        ASSUMED), and the boot wait that follows keeps this program silent, so the bootloader
        can start the sketch. False when the port could not be opened: the run ends."""
        try:
            self.link.transport.close()
        except Exception:
            pass
        self.link.reset_reader()         # drop any partial line from the old port
        try:
            self.link.transport = self.reopen()
        except Exception as e:
            self._stop("serial", e)
            return False
        self.boot_deadline = now + BOOT_WAIT_S
        self._reopened = True
        return True

    def _discard(self, why):
        print("%s warning: keys discarded, %s; arm again with r" % (LABEL, why),
              file=sys.stderr, flush=True)
        return " "   # the whole batch, including an arm key: Teleop latches on space

    def tick(self):
        """False when the run must end (quit key or a fault)."""
        try:
            keys = self.keyboard.poll()
        except Exception as e:
            self._stop("keyboard", e)
            return False
        key_rx = self.clock.now()
        wall_now = self.wall()
        quit_now = "q" in keys   # read before any discard: a stall must not swallow a quit
        # The wall clock catches a laptop sleep, during which the monotonic clock stands still.
        stalled = (key_rx - self.poll_t > POLL_GAP_S + 1e-9
                   or wall_now - self.wall_t > POLL_GAP_S + 1e-9)
        self.poll_t, self.wall_t = key_rx, wall_now
        if stalled:
            if keys:
                keys = self._discard("the loop stalled over 150 ms (DESIGN)")
            else:
                self.teleop.key_t = None   # expire motion without latching an empty read
        elif len(keys) > PASTE_MAX:
            keys = self._discard("more than %d keys in one read (a paste?)" % PASTE_MAX)
        try:
            msgs = self.link.poll()
        except Exception as e:
            self._stop("serial", e)
            return False
        if (self.clock.now() - key_rx > POLL_GAP_S + 1e-9
                or self.wall() - wall_now > POLL_GAP_S + 1e-9):
            # The serial read itself stalled (or the laptop slept in it): same rule as a stall.
            if keys:
                keys = self._discard("the serial read stalled over 150 ms (DESIGN)")
            else:
                self.teleop.key_t = None   # a held motion must not outlive the stall
        now = self.clock.now()
        was_booting = self.boot_deadline is not None
        if was_booting:
            keys = " "   # nothing typed before the boot wait ends may arm, on its last tick too
        boot_reply = False     # the decision boot reply: the first line a full sketch prints
        any_boot = False       # either boot reply; a drive only sketch prints just the drive one
        for m in msgs:
            self._quiet_since, self._quiet_reported, self._reopened = now, False, False
            if m.type == "drive":
                self.mega_state, self.mega_cause, self.mega_rx = m.state, m.cause, now
            elif m.type == "sonar":
                self.sonar_cm = m.distance_cm if m.valid else None
            elif m.type == "decision" and m.cause == "boot":
                boot_reply = True
            if m.cause == "boot":
                any_boot = True
        if was_booting and (boot_reply or now >= self.boot_deadline - 1e-9):
            self.boot_deadline = None
            if not self._reopened:
                # After a reopen that brought no line the silence goes on: the port is opened
                # again below, before anything is written.
                self._quiet_since = max(self._quiet_since, now)
        elif any_boot and not was_booting:
            # A reset mid run (a brownout when the motors start, a pulled and replaced cable).
            # Disarm on either boot reply. Say so only if that changes anything: the drive boot
            # reply of the first boot can arrive one read after the decision one.
            if not self.teleop.latched:
                self.out("%s bench: the Mega restarted (boot reply): its motors are off; arm "
                         "again with r" % LABEL)
            keys = " "
        booting = self.boot_deadline is not None
        if not booting and now - self._quiet_since >= SILENT_S - 1e-9:
            keys = " "
            # Only a Mega that has sent a line before can have reset in the middle of the run.
            can_reopen = self.reopen is not None and self.link.last_rx is not None
            if not self._quiet_reported:
                self._quiet_reported = True
                self.out("%s bench: no line from the Mega for %.1f s: disarmed. The Mega reset "
                         "(this program's own bytes then hold it in its bootloader), a wrong "
                         "port, a pulled cable, or another program reading the port? %s" % (
                             LABEL, SILENT_S,
                             "Now reopening the port, which resets the Mega; arm again with r "
                             "after its boot reply." if can_reopen else
                             "Quit and start this program again."))
            if can_reopen:
                # A Mega that reset is held in its bootloader by the tokens sent here, HALT
                # included. Reset it and stay silent for the boot wait.
                if not self._reopen(now):
                    return False
                booting = True
        if quit_now:
            keys = " "
        token = self.teleop.update(_CLEAR, keys, failed=booting, key_rx=key_rx)
        if self.teleop.latched or self.teleop.action != "HALT":
            self._idle_since = now
        elif now - self._idle_since >= ARMED_IDLE_S - 1e-9:
            self.teleop.latched = True
            self._idle_since = now
            self.out("%s bench: disarmed after %.0f s without a motion key (DESIGN); arm again "
                     "with r" % (LABEL, ARMED_IDLE_S))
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

    def _check_confirmation(self, now, booting):
        """Every token, HALT included, is answered by a drive reply, and the tokens repeat every
        0.1 s. So the Mega confirms what is asked only while a matching reply is fresh; a reply
        cached from before a pulled cable does not count. Returns True while replies are stale."""
        want = self.teleop.action
        if booting or want != self._want:
            self._want, self._want_since, self._unconfirmed_reported = want, now, False
            self._nag_t = None
        fresh = self.mega_rx is not None and now - self.mega_rx < CONFIRM_S - 1e-9
        overdue = now - self._want_since >= CONFIRM_S - 1e-9
        if fresh and self.mega_state == want:
            self._unconfirmed_reported = False
        elif overdue and not self._unconfirmed_reported:
            self._unconfirmed_reported = True
            self.out("%s bench warning: the Mega has not confirmed %s for %.1f s (no matching "
                     "drive reply). Is the drive sketch uploaded, is this the right port, is "
                     "the cable in?" % (LABEL, want, CONFIRM_S))
        if (want == "HALT" and fresh and self.mega_state != "HALT" and overdue
                and (self._nag_t is None or now - self._nag_t >= NAG_S - 1e-9)):
            self._nag_t = now
            self.out("%s bench WARNING: THE MEGA STILL REPORTS %s AFTER HALT. Use the battery "
                     "switch." % (LABEL, self.mega_state))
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
        """Final HALT, whatever the state, and a last line that says so."""
        try:
            self._halt()
        except Exception as e:
            self.fault = True
            print("%s error: could not send the final HALT: %r" % (LABEL, e),
                  file=sys.stderr, flush=True)
            self.out("%s bench ended WITHOUT a confirmed HALT write; only the Mega deadman can "
                     "stop the motors." % LABEL)
            return
        self.out("%s bench ended: HALT sent." % LABEL)


def _run(args, keyboard):
    import run as run_cli   # the signal helpers of the controller CLI
    from controller import serial_link
    from controller.protocol import encode_drive
    clock = MonotonicClock()
    try:
        transport = serial_link.SerialTransport(args.port)
    except serial_link.SerialUnavailable as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    link = bench = None
    old = run_cli.install_signal_handlers(teleop=True)
    try:
        link = serial_link.MegaLink(transport, clock, args.log_dir, source="USB", port=args.port)
        bench = Bench(clock, link, keyboard,
                      reopen=lambda: serial_link.SerialTransport(args.port))
        print("%s MANUAL DRIVE BENCH (PROPOSED) on %s. No sound stop and no phone check here. "
              "First power on: wheels off the ground. Keep a hand on the battery switch."
              % (LABEL, args.port), file=sys.stderr, flush=True)
        print("%s If this program dies, only the Mega deadman (500 ms, DESIGN) stops the motors; "
              "it exists only with the drive sketch uploaded." % LABEL, file=sys.stderr, flush=True)
        print("%s %s. Hold a key to keep moving." % (LABEL, key_legend()),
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
    return 1 if bench is not None and bench.fault else 0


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
    keyboard = Keyboard()
    try:
        keyboard.__enter__()
    except ValueError:
        print("error: drive_bench needs stdin to be a terminal (it reads single keys).",
              file=sys.stderr)
        return 2
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    try:
        return _run(args, keyboard)
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    finally:
        keyboard.__exit__(None, None, None)


if __name__ == "__main__":
    sys.exit(main())
