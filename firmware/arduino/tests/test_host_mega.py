"""Checks for the host harness: host_mega.cpp behind host_mega_pty.py.

Run from the repo root (local macOS check, not in CI; needs a C++
compiler and pyserial, and arduino-cli with the arduino:avr core for the
two tests that need it: the prototype fallback compared against it, and the
compile size that firmware/arduino/README.md quotes):

    .venv/bin/python -m unittest firmware/arduino/tests/test_host_mega.py -v

It builds the real sketch (firmware/arduino/mega_sonar) and the fixture
sketch (host_api_probe) for this machine, starts each behind the pseudo
terminal bridge and talks to it the way the laptop tools do, with
pyserial. Everything here runs on the host clock: it is SYNTHETIC
evidence about the harness and the sketch logic, never a hardware result.
"""

import json
import os
import re
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest

import serial  # pyserial: the client under test is the one the laptop uses

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BUILD = os.path.join(HERE, "build_host_mega.sh")
BRIDGE = os.path.join(HERE, "host_mega_pty.py")
PROTOTYPES = os.path.join(HERE, "ino_prototypes.py")
MEGA_SKETCH = os.path.join(HERE, "..", "mega_sonar")
PROBE_SKETCH = os.path.join(HERE, "host_api_probe")

sys.path.insert(0, os.path.join(REPO, "python", "controller"))
from controller.protocol import parse_mega_line  # noqa: E402

SONAR_RE = re.compile(
    rb'^\{"type":"sonar","t_ms":(\d+),"distance_cm":(null|\d+\.\d),"valid":(true|false)\}\r$')
HEARTBEAT_RE = re.compile(
    rb'^\{"type":"heartbeat","t_ms":(\d+),"uptime_s":(\d+),"readings":(\d+),'
    rb'"valid_readings":(\d+)\}\r$')


def sonar_t_ms(line):
    m = SONAR_RE.match(line)
    return int(m.group(1)) if m else None


class LineSource:
    """Complete lines (without the LF) from a pyserial port or a raw fd."""

    def __init__(self, read):
        self.read = read
        self.buf = b""

    def lines(self, seconds, until=None):
        """Read for up to `seconds`; stop early once until(lines) is true."""
        out = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            chunk = self.read()
            if not chunk:
                time.sleep(0.005)
                continue
            self.buf += chunk
            *done, self.buf = self.buf.split(b"\n")
            out += done
            if until is not None and until(out):
                break
        return out

    def first(self, seconds, match):
        """The first line for which match(line) is true, or None."""
        found = []

        def until(lines):
            found[:] = [x for x in lines if match(x)]
            return bool(found)

        self.lines(seconds, until)
        return found[0] if found else None


class HostMegaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="host-mega-test-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.mega = cls.build("mega")
        cls.probe = cls.build("probe", PROBE_SKETCH)

    @classmethod
    def build(cls, name, sketch=None, env=None):
        out = os.path.join(cls.tmp, name)
        cmd = ["bash", BUILD, out] + ([sketch] if sketch else [])
        done = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if done.returncode != 0:
            raise AssertionError("build failed: %s\n%s%s" % (cmd, done.stdout, done.stderr))
        return os.path.join(out, "host_mega")

    # Helpers ----------------------------------------------------------------
    def start_bridge(self, binary, env=None, args=("--boot-delay-ms", "50")):
        """Start the bridge; return (device path, process, stderr log path)."""
        fd, log = tempfile.mkstemp(prefix="bridge-", suffix=".log", dir=self.tmp)
        proc = subprocess.Popen(
            [sys.executable, BRIDGE, *args, "--", binary], stdout=subprocess.PIPE,
            stderr=fd, env=dict(os.environ, **(env or {})))
        os.close(fd)
        self.addCleanup(self.stop_bridge, proc)
        ready, _, _ = select.select([proc.stdout], [], [], 5.0)
        self.assertTrue(ready, "bridge printed nothing within 5 s (DESIGN wait)")
        path = proc.stdout.readline().decode().strip()
        return path, proc, log

    def stop_bridge(self, proc):
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc.stdout.close()

    def open_port(self, path):
        """Open the way controller.serial_link.SerialTransport does."""
        port = serial.Serial(port=path, baudrate=115200, bytesize=8, parity="N",
                             stopbits=1, timeout=0, write_timeout=0.5, exclusive=True)
        port.reset_input_buffer()
        self.addCleanup(port.close)
        return port, LineSource(lambda: port.read(4096))

    def pin_events(self, log):
        with open(log, encoding="ascii") as f:
            events = [json.loads(x) for x in f]
        for e in events:
            self.assertEqual(sorted(e), ["op", "pin", "t_ms", "value"])
            self.assertIsInstance(e["t_ms"], int)
        return [(e["op"], e["pin"], e["value"]) for e in events]

    # The build without arduino-cli (the Linux CI runner has none) ------------
    @staticmethod
    def env_without_arduino_cli():
        dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep)
                if d and not os.path.exists(os.path.join(d, "arduino-cli"))]
        return dict(os.environ, PATH=os.pathsep.join(dirs), PYTHON=sys.executable)

    def test_build_without_arduino_cli_runs_the_sketch(self):
        env = self.env_without_arduino_cli()
        self.assertIsNone(shutil.which("arduino-cli", path=env["PATH"]))
        binary = self.build("mega-no-cli", env=env)
        proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        for last in (proc.stdout.close, proc.stdin.close, proc.wait, proc.kill):
            self.addCleanup(last)  # cleanups run in reverse: kill first
        os.set_blocking(proc.stdout.fileno(), False)
        src = LineSource(lambda: proc.stdout.read(4096) or b"")
        lines = src.lines(3.0, lambda got: len(got) >= 2)
        boot = [parse_mega_line(x + b"\n") for x in lines[:2]]
        self.assertEqual([(m.type, m.state, m.cause) for m in boot],
                         [("decision", "HOLD", "boot"), ("drive", "HALT", "boot")])

    @unittest.skipUnless(shutil.which("arduino-cli"),
                         "needs arduino-cli: it is the reference this compares against")
    def test_fallback_prototypes_match_arduino_cli(self):
        for sketch in (MEGA_SKETCH, PROBE_SKETCH):
            with self.subTest(sketch=os.path.basename(sketch)):
                want = subprocess.run(
                    ["arduino-cli", "compile", "--fqbn", "arduino:avr:mega", "--preprocess",
                     sketch], capture_output=True, check=True).stdout
                got = subprocess.run([sys.executable, PROTOTYPES, sketch],
                                     capture_output=True, check=True).stdout
                self.assertEqual(got.decode(), want.decode())

    # The bridge -------------------------------------------------------------
    def test_bridge_prints_a_device_path_first(self):
        path, _, _ = self.start_bridge(self.mega)
        self.assertTrue(path.startswith("/dev/"), path)
        self.assertTrue(stat.S_ISCHR(os.stat(path).st_mode), path)

    def test_sigterm_exits_cleanly_and_kills_the_child(self):
        _, proc, log = self.start_bridge(self.mega)
        pid = None
        end = time.monotonic() + 3.0
        while pid is None and time.monotonic() < end:
            with open(log, encoding="utf-8") as f:
                m = re.search(r"started pid (\d+)", f.read())
            pid = int(m.group(1)) if m else None
            time.sleep(0.02)
        self.assertIsNotNone(pid, "bridge never logged the child pid")
        os.kill(pid, 0)  # alive before the signal
        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(3.0), 0)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    # The real sketch --------------------------------------------------------
    def test_sonar_and_heartbeat_lines_have_the_documented_format(self):
        path, _, _ = self.start_bridge(self.mega)
        _, src = self.open_port(path)

        def enough(lines):
            return (sum(bool(SONAR_RE.match(x)) for x in lines) >= 6
                    and any(HEARTBEAT_RE.match(x) for x in lines))

        lines = src.lines(6.0, enough)
        self.assertTrue(enough(lines), lines)
        for line in lines:
            msg = parse_mega_line(line + b"\n")  # the laptop's own strict parser
            if msg.type == "sonar":
                self.assertRegex(line, SONAR_RE)
            elif msg.type == "heartbeat":
                self.assertRegex(line, HEARTBEAT_RE)
        sonar = [SONAR_RE.match(x) for x in lines if SONAR_RE.match(x)]
        for m in sonar:  # default HOST_MEGA_DISTANCE_CM is 300 (DESIGN)
            self.assertEqual((m.group(2), m.group(3)), (b"300.0", b"true"))
        gaps = sorted(int(b.group(1)) - int(a.group(1)) for a, b in zip(sonar, sonar[1:]))
        # 10 Hz (DESIGN) on the host clock: never early, and not late on a calm machine.
        self.assertGreaterEqual(gaps[0], 100)
        self.assertLessEqual(gaps[len(gaps) // 2], 120)

    def test_distance_env_changes_the_reading(self):
        for cm, want in (("42.5", (b"42.5", b"true")), ("0", (b"null", b"false"))):
            with self.subTest(cm=cm):
                path, proc, _ = self.start_bridge(self.mega, {"HOST_MEGA_DISTANCE_CM": cm})
                port, src = self.open_port(path)
                line = src.first(4.0, SONAR_RE.match)
                self.assertIsNotNone(line, "no sonar line within 4 s")
                self.assertEqual(SONAR_RE.match(line).groups()[1:], want)
                port.close()
                self.stop_bridge(proc)

    def test_pin_log_and_serial1_file_are_written(self):
        pins = os.path.join(self.tmp, "pins.jsonl")
        serial1 = os.path.join(self.tmp, "serial1.txt")
        path, proc, _ = self.start_bridge(
            self.mega, {"HOST_MEGA_PIN_LOG": pins, "HOST_MEGA_SERIAL1_LOG": serial1})
        _, src = self.open_port(path)
        line = src.first(4.0, SONAR_RE.match)
        self.assertIsNotNone(line, "no sonar line within 4 s")
        self.stop_bridge(proc)
        events = self.pin_events(pins)
        for want in (("pinMode", 9, 1), ("pinMode", 10, 0),
                     ("digitalWrite", 9, 1), ("digitalWrite", 9, 0)):
            self.assertIn(want, events)
        with open(serial1, "rb") as f:
            self.assertIn(line + b"\n", f.read())  # Serial1 mirrors the USB line

    def test_pyserial_open_restarts_the_sketch(self):
        path, _, _ = self.start_bridge(self.mega, args=("--boot-delay-ms", "100"))
        port, src = self.open_port(path)
        self.assertIsNotNone(src.first(5.0, lambda x: (sonar_t_ms(x) or 0) >= 700))
        port.close()
        opened = time.monotonic()
        _, src = self.open_port(path)
        line = src.first(4.0, SONAR_RE.match)
        self.assertIsNotNone(line, "no sonar line after the reopen")
        # A fresh boot: the sketch clock restarted, after the boot delay plus
        # the sketch's own 500 ms settle delay (both DESIGN).
        self.assertLess(sonar_t_ms(line), 700)
        self.assertGreaterEqual(time.monotonic() - opened, 0.55)

    def raw_client(self, path):
        """A client that opens without flushing: the bridge cannot see it."""
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        self.addCleanup(os.close, fd)

        def read():
            try:
                return os.read(fd, 4096)
            except BlockingIOError:
                return b""

        return fd, LineSource(read)

    def test_first_byte_after_an_idle_gap_restarts_the_sketch(self):
        path, _, _ = self.start_bridge(
            self.mega, args=("--boot-delay-ms", "100", "--idle-gap-s", "1.5"))
        fd, src = self.raw_client(path)
        self.assertIsNotNone(src.first(5.0, lambda x: (sonar_t_ms(x) or 0) >= 1700))
        os.write(fd, b"\n")  # first host byte after more than 1.5 s of silence
        line = src.first(3.0, lambda x: (sonar_t_ms(x) or 9999) < 1700)
        self.assertIsNotNone(line, "the sketch clock never restarted")
        os.write(fd, b"\n")  # not idle any more: no second restart
        later = [sonar_t_ms(x) for x in src.lines(0.5) if SONAR_RE.match(x)]
        self.assertEqual(later, sorted(later))
        self.assertGreater(len(later), 2)

    def test_first_byte_restart_can_be_switched_off(self):
        path, _, _ = self.start_bridge(
            self.mega, args=("--boot-delay-ms", "100", "--idle-gap-s", "1.5",
                             "--no-restart-on-first-byte"))
        fd, src = self.raw_client(path)
        self.assertIsNotNone(src.first(5.0, lambda x: (sonar_t_ms(x) or 0) >= 1700))
        os.write(fd, b"\n")
        later = [sonar_t_ms(x) for x in src.lines(0.7) if SONAR_RE.match(x)]
        self.assertEqual(later, sorted(later))
        self.assertGreaterEqual(later[0], 1700)

    # The stubs, through the fixture sketch ----------------------------------
    def test_fixture_sketch_reads_host_bytes_and_writes_pins(self):
        pins = os.path.join(self.tmp, "probe-pins.jsonl")
        serial1 = os.path.join(self.tmp, "probe-serial1.txt")
        path, proc, _ = self.start_bridge(
            self.probe, {"HOST_MEGA_PIN_LOG": pins, "HOST_MEGA_SERIAL1_LOG": serial1,
                         "HOST_MEGA_DISTANCE_CM": "132.5"})
        port, src = self.open_port(path)
        self.assertEqual(src.first(4.0, bool), b"probe ready\r")

        def ask(data):
            port.write(data)
            return src.first(2.0, bool)

        # The pseudo terminal passes every byte unchanged: NUL, CR, non-ASCII.
        self.assertEqual(ask(b"TRE\x00AT\r\n"), b"got 7 5452450041540D\r")
        self.assertEqual(ask(b"TR\xc3\x89AT\n"), b"got 6 5452C3894154\r")
        self.assertEqual(ask(b"\n"), b"got 0 \r")
        # Every print overload; 132.25 with one digit rounds up as on the AVR core.
        self.assertEqual(ask(b"print\n"), b"c -7 7 -70000 70000 132.3 3.14 FF wxyz\r")
        self.assertEqual(ask(b"pulse\n"), b"pulse 7685\r")  # 132.5 cm * 58 us per cm
        self.assertEqual(ask(b"pins\n"), b"pins ok 1\r")
        self.stop_bridge(proc)
        events = self.pin_events(pins)
        for want in (("pinMode", 5, 1), ("pinMode", 22, 1), ("pinMode", 2, 2),
                     ("digitalWrite", 22, 1), ("analogWrite", 5, 150)):
            self.assertIn(want, events)
        with open(serial1, "rb") as f:  # one line per boot: the open above reset it
            self.assertEqual(set(f.read().split(b"\n")), {b"probe serial1\r", b""})

    def test_pulse_block_env_makes_pulsein_take_real_time(self):
        path, _, _ = self.start_bridge(
            self.probe, {"HOST_MEGA_PULSE_BLOCK": "1", "HOST_MEGA_DISTANCE_CM": "0"})
        port, src = self.open_port(path)
        self.assertEqual(src.first(4.0, bool), b"probe ready\r")
        sent = time.monotonic()
        port.write(b"pulse\n")
        self.assertEqual(src.first(2.0, bool), b"pulse 0\r")
        # No echo: pulseIn waits out the timeout the fixture passes, 30000 us.
        self.assertGreaterEqual(time.monotonic() - sent, 0.030)


class ReadmeCompileSizeTest(unittest.TestCase):
    """firmware/arduino/README.md quotes the size of the AVR build (COMPUTED). The number went
    stale twice on Sat Nov 14, each time the sketch changed."""

    @unittest.skipUnless(shutil.which("arduino-cli"), "needs arduino-cli with the arduino:avr core")
    def test_readme_quotes_the_size_arduino_cli_reports(self):
        cores = subprocess.run(["arduino-cli", "core", "list"], capture_output=True, text=True)
        if not re.search(r"arduino:avr\s+1\.8\.8\b", cores.stdout):
            self.skipTest("the README figure is for arduino:avr 1.8.8")
        with tempfile.TemporaryDirectory(prefix="host-mega-size-") as out:
            done = subprocess.run(
                ["arduino-cli", "compile", "--fqbn", "arduino:avr:mega", "--build-path", out,
                 MEGA_SKETCH], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        flash = re.search(r"Sketch uses (\d+) bytes \((\d+)%\) of program storage space\. "
                          r"Maximum is (\d+) bytes", done.stdout)
        ram = re.search(r"Global variables use (\d+) bytes \((\d+)%\)", done.stdout)
        self.assertTrue(flash and ram, done.stdout)
        want = "%s bytes of flash (%s percent of %s) and %s bytes of RAM (%s percent of 8192)" % (
            flash.group(1), flash.group(2), flash.group(3), ram.group(1), ram.group(2))
        with open(os.path.join(HERE, "..", "README.md"), encoding="utf-8") as f:
            readme = " ".join(f.read().split())
        self.assertTrue(want in readme, "firmware/arduino/README.md (Upload) should quote: " + want)


if __name__ == "__main__":
    unittest.main()
