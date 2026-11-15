"""PROPOSED laptop teleoperation, UNTESTED on hardware. Timings are DESIGN."""

import os
import select
import sys
import termios
import tty

MOTION_KEYS = {"w": "FWD", "s": "BACK", "a": "LEFT", "d": "RIGHT"}  # PROPOSED key map


class Keyboard:
    """POSIX terminal only; no thread, no blocking read, preserves Ctrl-C."""

    def __init__(self, stream=None):
        self.stream = sys.stdin if stream is None else stream

    def __enter__(self):
        if not self.stream.isatty():
            raise ValueError("--teleop requires stdin to be a terminal")
        self.fd = self.stream.fileno()
        self.saved = termios.tcgetattr(self.fd)
        try:
            tty.setcbreak(self.fd, termios.TCSANOW)
            termios.tcflush(self.fd, termios.TCIFLUSH)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def poll(self):
        if not select.select([self.fd], [], [], 0)[0]:
            return ""
        data = os.read(self.fd, 4096)  # DESIGN bounded read per control tick
        if not data:
            raise EOFError("keyboard reader closed")
        return data.decode("ascii", errors="replace")

    def __exit__(self, *exc):
        try:
            termios.tcsetattr(self.fd, termios.TCSANOW, self.saved)
        except (OSError, termios.error):
            pass  # a disconnected terminal cannot be restored (termios.error on Linux)


class Teleop:
    """Pure key/latch/send schedule on the controller clock.

    DESIGN: repeat every .1 s, release after .3 s without a motion key.
    Starts latched: resume in healthy SEARCH before driving.
    """

    def __init__(self, clock):
        self.clock = clock
        self.latched = True
        self.action = "HALT"
        self.key_t = None
        self.last_sent = None
        self.sent_t = None
        self.retry = False

    def update(self, out, keys="", failed=False, key_rx=None):
        now = self.clock.now()
        key_rx = now if key_rx is None else key_rx
        if not 0 <= now - key_rx < .3 - 1e-9:
            keys = " "  # stale batches halt and cannot carry a resume
        safe = out.state == "SEARCH" and not out.reasons and not failed
        if not safe:
            self.latched = True
            self.action, self.key_t = "HALT", None
        else:
            # HALT wins a read batch, even if autorepeat queued motion after space.
            if " " in keys:
                self.latched = True
                self.action, self.key_t = "HALT", None
            elif "r" in keys:
                self.latched = False
                self.action, self.key_t = "HALT", None
            else:
                for key in keys:
                    if key in MOTION_KEYS and not self.latched:
                        self.action = MOTION_KEYS[key]
                        self.key_t = key_rx
                    else:
                        self.action, self.key_t = "HALT", None
        if self.key_t is None or not 0 <= now - self.key_t < .3 - 1e-9:
            self.action = "HALT"
        if (self.retry or self.action != self.last_sent or self.sent_t is None
                or now - self.sent_t >= .1 - 1e-9):
            self.retry = False
            self.last_sent, self.sent_t = self.action, now
            return self.action
        return None

    def wait_s(self, tick_s):
        """Wake for the next DESIGN repeat even when tick_s does not divide it."""
        if self.retry or self.sent_t is None:
            return tick_s
        return max(0., min(tick_s, self.sent_t + .1 - self.clock.now()))
