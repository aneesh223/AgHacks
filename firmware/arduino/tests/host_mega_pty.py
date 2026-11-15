#!/usr/bin/env python3
"""Put a host build of the Mega sketch behind a pseudo terminal.

    bash firmware/arduino/tests/build_host_mega.sh /private/tmp/host-mega
    .venv/bin/python firmware/arduino/tests/host_mega_pty.py -- /private/tmp/host-mega/host_mega

The first stdout line is the device path (for example /dev/ttys012). Open
it like the real port: `contract_check.py --port`, `run.py --port`, or
pyserial at 115200 8N1 (DESIGN, the contract's link settings; a pseudo
terminal ignores them). The bridge copies bytes both ways, unchanged (raw
mode: NUL, CR and non-ASCII bytes pass), between that device and the stdio
of the command after `--`. It logs each start and each reset to stderr.
SIGTERM or Ctrl-C stops it and kills the command.

The reset, and its limits
-------------------------
A real Mega resets when the laptop opens its port (the DTR line), waits in
its bootloader, then runs setup() and prints its boot replies. A pseudo
terminal has no DTR line and its master side is not told when the device
is opened. Two stand ins, both observed on macOS only (UNTESTED on Linux):

1. A pyserial client is seen opening. pyserial discards pending input
   inside open(), and with packet mode on the master side reads that as a
   control byte. The bridge treats it as the port being opened: it kills
   the command, throws away its unread output, waits --boot-delay-ms
   (default 1000, DESIGN stand in for the bootloader; the real wait is
   UNMEASURED) and starts the command again. This is how contract_check.py
   and the laptop controller get their boot replies.
2. --restart-on-first-byte (default on) covers clients that open without
   discarding input (cat, screen, a shell redirect), which the bridge
   cannot see. It does the same reset when a host byte arrives after
   --idle-gap-s (default 5.0, DESIGN, longer than the 3.0 s DESIGN boot
   reply wait) with no host byte and no reset.

Limits, so nobody reads more into a pass than is there:
- With 2 the reset happens at the first byte, not at the open. A tool that
  waits for the boot reply before it sends anything never gets one; it has
  to go on after its wait, as the laptop controller does after 3.0 s
  (DESIGN).
- Host bytes that arrive while the command is down (the boot delay),
  including the byte that caused a reset, are dropped, and the command
  still comes back after the boot delay. A real Mega 2560 bootloader also
  eats them, but then it does NOT come back while bytes keep arriving: it
  starts the sketch only after 9.0 s without any byte (COMPUTED from the
  bootloader shipped with arduino:avr 1.8.8, UNTESTED on hardware). This
  stand in is kinder than the board there; python/controller/tests/
  test_mega_reset.py has a model of that rule.
- A pyserial client that calls reset_input_buffer() in the middle of a
  session resets the stand in board. A real board would keep running.
- With 2 on, a client that stays silent for the idle gap and then sends
  gets a reset. A real board would not reset. Use
  --no-restart-on-first-byte for such a client.
- A real board also resets for clients that never discard input, and does
  not reset when DTR is held off. Neither is reproduced.
- Closing the device is not seen at all. The command keeps running, and if
  nobody reads, its output is dropped once the terminal queue is full; a
  client that joins without discarding input can see one cut line first.
- No baud rate, no USB, no 64 byte receive buffer on the board side
  (PROVED size, arduino:avr 1.8.8 HardwareSerial.h): this proves nothing
  about the real serial port.
"""

import argparse
import fcntl
import os
import select
import signal
import struct
import subprocess
import sys
import termios
import time
import tty

TIOCPKT = getattr(termios, "TIOCPKT", None)
TIOCPKT_DATA = getattr(termios, "TIOCPKT_DATA", 0x00)
TIOCPKT_FLUSHREAD = getattr(termios, "TIOCPKT_FLUSHREAD", 0x01)
# Observed on macOS: a client discarding its input does not wake a select()
# that is already waiting on the master, but the next read does return the
# control byte. So the loop looks at the master at least this often.
POLL_S = 0.01  # DESIGN


def log(text):
    print("host_mega_pty: %s" % text, file=sys.stderr, flush=True)


class Bridge:
    def __init__(self, cmd, restart_on_first_byte=True, idle_gap_s=5.0, boot_delay_s=1.0):
        self.cmd = cmd
        self.restart_on_first_byte = restart_on_first_byte
        self.idle_gap_s = idle_gap_s
        self.boot_delay_s = boot_delay_s
        self.master, self.slave = os.openpty()
        # The bridge keeps its own slave descriptor open for its whole life:
        # the raw settings then survive clients coming and going, and the
        # master never reads end of file between two clients.
        tty.setraw(self.slave, termios.TCSANOW)
        os.set_blocking(self.master, False)
        os.set_blocking(self.slave, False)
        self.path = os.ttyname(self.slave)
        self.packet = TIOCPKT is not None
        if self.packet:
            fcntl.ioctl(self.master, TIOCPKT, struct.pack("i", 1))
        self.child = None
        self.start_at = time.monotonic()  # first start: at once
        self.last_reset = self.last_host = self.start_at
        self.skip_to_lf = False
        self.wake_r, self.wake_w = os.pipe()
        os.set_blocking(self.wake_w, False)

    # The command ------------------------------------------------------------
    def spawn(self):
        self.child = subprocess.Popen(self.cmd, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, bufsize=0)
        os.set_blocking(self.child.stdin.fileno(), False)
        self.skip_to_lf = False
        log("started pid %d" % self.child.pid)

    def kill_child(self):
        if self.child is None:
            return
        self.child.kill()
        self.child.wait()
        self.child.stdin.close()
        self.child.stdout.close()
        self.child = None

    def reset(self, why):
        """The stand in for the DTR reset: stop, forget, boot again later."""
        self.kill_child()
        try:  # throw away output of the old run that no client has read yet
            while os.read(self.slave, 65536):
                pass
        except BlockingIOError:
            pass
        self.last_reset = time.monotonic()
        self.start_at = self.last_reset + self.boot_delay_s
        log("reset: %s" % why)

    # Bytes ------------------------------------------------------------------
    def on_master(self):
        try:
            data = os.read(self.master, 4096)
        except BlockingIOError:
            return
        if not data:
            return
        if self.packet:
            status, data = data[0], data[1:]
            if status != TIOCPKT_DATA:
                if status & TIOCPKT_FLUSHREAD:
                    self.reset("port opened (the client discarded its input)")
                return
        if not data:
            return
        now = time.monotonic()
        idle = now - max(self.last_host, self.last_reset)
        self.last_host = now
        if self.restart_on_first_byte and idle >= self.idle_gap_s:
            self.reset("first host byte after %.1f s of silence" % idle)
            return
        if self.child is None:
            return  # still in the boot delay: these bytes are lost
        try:
            os.write(self.child.stdin.fileno(), data)
        except (BlockingIOError, BrokenPipeError):
            pass

    def on_child(self):
        data = os.read(self.child.stdout.fileno(), 65536)
        if not data:
            status = self.child.wait()
            self.kill_child()
            self.start_at = float("inf")  # stays down until the next reset
            log("the command exited by itself with status %d" % status)
            return
        if self.skip_to_lf:
            cut = data.find(b"\n")
            if cut < 0:
                return
            data = data[cut + 1:]
            self.skip_to_lf = False
        try:
            done = os.write(self.master, data) if data else 0
        except BlockingIOError:
            done = 0
        if done < len(data):
            # Nobody is reading and the queue is full. Drop the rest and
            # pick the stream up again at the start of a line.
            self.skip_to_lf = not data.endswith(b"\n")

    # Main loop --------------------------------------------------------------
    def stop(self, *_):
        try:
            os.write(self.wake_w, b"x")
        except BlockingIOError:
            pass

    def run(self):
        self.spawn()  # fail before the path is printed if the command is missing
        if self.packet:  # setting up the terminal left control bytes behind
            while select.select([self.master], [], [], 0.05)[0]:
                os.read(self.master, 4096)
        print(self.path, flush=True)
        try:
            while True:
                now = time.monotonic()
                if self.child is None and now >= self.start_at:
                    self.spawn()
                wait = POLL_S if self.child else max(0.0, min(POLL_S, self.start_at - now))
                fds = [self.wake_r, self.master]
                if self.child:
                    fds.append(self.child.stdout)
                ready, _, _ = select.select(fds, [], [], wait)
                if self.wake_r in ready:
                    return 0
                # Host side first, on every pass: a pending reset must win
                # over output of the run it ends.
                self.on_master()
                if self.child and self.child.stdout in ready:
                    self.on_child()
        finally:
            self.kill_child()
            os.close(self.master)
            os.close(self.slave)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--restart-on-first-byte", action=argparse.BooleanOptionalAction,
                   default=True, help="reset when a host byte follows an idle gap "
                   "(default on; see the limits above)")
    p.add_argument("--idle-gap-s", type=float, default=5.0,
                   help="silence that arms --restart-on-first-byte (default 5.0, DESIGN)")
    p.add_argument("--boot-delay-ms", type=float, default=1000.0,
                   help="wait between a reset and the new start (default 1000, DESIGN "
                   "stand in for the bootloader)")
    p.add_argument("cmd", nargs="+", metavar="COMMAND",
                   help="the host binary and its arguments, after --")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        bridge = Bridge(args.cmd, args.restart_on_first_byte, args.idle_gap_s,
                        args.boot_delay_ms / 1000.0)
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sig, bridge.stop)
        return bridge.run()
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
