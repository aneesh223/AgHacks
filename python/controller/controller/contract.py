"""Contract checks shared by the tests and contract_check.py.

One body for both targets: a Harness wraps a transport factory, a clock,
and an advance(dt) function. For FakeMega that is a FakeTransport, a
FakeClock, and FakeClock.advance (SYNTHETIC). For the real Mega it is a
SerialTransport, MonotonicClock, and time.sleep (UNTESTED until a person
observes the LEDs). reset() opens a fresh transport: for the real Mega,
opening the port resets the board.
"""

from collections import deque
from dataclasses import dataclass

from .protocol import (MEGA_LINE_MAX, ProtocolError, parse_host_line,
                       parse_mega_line)
from .serial_link import LineReader

PROBE = "?\n"  # a bad line used to read the current state


@dataclass
class Result:
    name: str
    ok: bool
    detail: str = ""

    def __str__(self):
        status = "NOT RUN" if self.ok is None else ("PASS" if self.ok else "FAIL")
        return "%s %s%s" % (status, self.name,
                            (": " + self.detail) if self.detail else "")


class Harness:
    def __init__(self, open_transport, clock, advance, poll_dt=0.01):
        self.open_transport = open_transport
        self.clock, self.advance, self.poll_dt = clock, advance, poll_dt
        self.transport = None
        self.reader = LineReader(MEGA_LINE_MAX)
        self.pending = deque()
        self.pending_drive = deque()
        self.lines_seen = 0
        self.bad_lines = []

    def reset(self):
        if self.transport is not None:
            self.transport.close()
        self.transport = self.open_transport()
        self.reader = LineReader(MEGA_LINE_MAX)
        self.pending.clear()
        self.pending_drive.clear()

    def close(self):
        if self.transport is not None:
            self.transport.close()
            self.transport = None

    def pump(self):
        for line, ok in self.reader.feed(self.transport.read()):
            self.lines_seen += 1
            if not ok:
                self.bad_lines.append("over the %d byte cap" % MEGA_LINE_MAX)
                continue
            try:
                msg = parse_mega_line(line)
            except ProtocolError as e:
                self.bad_lines.append("%s: %r" % (e, line[:60]))
                continue
            if msg.type == "decision":
                self.pending.append(msg)
            elif msg.type == "drive":
                self.pending_drive.append(msg)

    def send(self, text):
        self.transport.write(text.encode("utf-8"))
        self.pump()

    def wait(self, ms, keepalive=None, every_ms=None):
        end = self.clock.now() + ms / 1000.0
        next_send = self.clock.now()
        while True:
            now = self.clock.now()
            if keepalive is not None and now >= next_send - 1e-9 and now < end - 1e-9:
                self.send(keepalive)
                next_send += every_ms / 1000.0
            if now >= end - 1e-9:
                break
            self.advance(min(self.poll_dt, end - now))
            self.pump()
        self.pump()

    def next_reply(self, within_ms):
        end = self.clock.now() + within_ms / 1000.0
        self.pump()
        while not self.pending and self.clock.now() < end - 1e-9:
            self.advance(min(self.poll_dt, end - self.clock.now()))
            self.pump()
        return self.pending.popleft() if self.pending else None


def _expect(h, exp, within_ms):
    msg = h.next_reply(within_ms)
    if msg is None:
        return "no reply within %d ms, expected %s/%s" % (within_ms, exp["state"],
                                                          exp["cause"])
    if (msg.state, msg.cause) != (exp["state"], exp["cause"]):
        return "got %s/%s, expected %s/%s" % (msg.state, msg.cause, exp["state"],
                                              exp["cause"])
    return None


def run_scenario(h, scenario):
    name = "scenario:" + scenario["name"]
    try:
        for i, step in enumerate(scenario["steps"]):
            err = None
            if step.get("reset"):
                h.reset()
            elif "send" in step and "every_ms" in step:
                h.wait(step["for_ms"], keepalive=step["send"], every_ms=step["every_ms"])
            elif "send" in step:
                h.send(step["send"])
            elif "wait_ms" in step:
                h.wait(step["wait_ms"])
            elif "expect_reply" in step:
                err = _expect(h, step["expect_reply"], step["within_ms"])
            elif step.get("expect_no_reply"):
                h.pump()
                if h.pending:
                    m = h.pending[0]
                    err = "unexpected reply %s/%s" % (m.state, m.cause)
            if err:
                return Result(name, False, "step %d: %s" % (i, err))
        return Result(name, True)
    except Exception as e:  # report, never crash the run
        return Result(name, False, "error: %r" % (e,))


def _set_hold(h):
    h.send("HOLD\n")
    return _expect(h, {"state": "HOLD", "cause": "cmd"}, 300)


def run_host_vectors(h, vectors):
    """Each valid token gets its reply (PING none); each invalid line gets
    exactly one bad_line reply and leaves the state at HOLD."""
    results = []
    h.reset()
    err = _expect(h, {"state": "HOLD", "cause": "boot"}, 3000)
    results.append(Result("host:boot_before_vectors", err is None, err or ""))
    for case in vectors["host_to_mega_valid"]:
        name = "host_valid:" + case["name"]
        err = _set_hold(h)
        if not err:
            parse_host_line(case["line"].encode("utf-8"))  # grammar self-check
            h.send(case["line"])
            if case["token"] == "PING":
                h.wait(300)
                if h.pending:
                    err = "PING got a reply"
            else:
                err = _expect(h, {"state": case["token"], "cause": "cmd"}, 300)
        results.append(Result(name, err is None, err or ""))
    for case in vectors["host_to_mega_invalid"]:
        name = "host_invalid:" + case["name"]
        err = _set_hold(h)
        if not err:
            h.send(case["line"])
            err = _expect(h, {"state": "HOLD", "cause": "bad_line"}, 300)
        if not err:
            h.wait(150)
            if h.pending:
                m = h.pending[0]
                err = "extra reply %s/%s" % (m.state, m.cause)
                h.pending.clear()
        results.append(Result(name, err is None, err or ""))
    return results


def run_parser_vectors(vectors):
    """Laptop-side parser checks (no device involved)."""
    results = []
    for case in vectors["mega_to_host_valid"]:
        try:
            msg = parse_mega_line(case["line"].encode("utf-8") + b"\r\n")
            ok = msg.type == case["type"]
            results.append(Result("mega_valid:" + case["name"], ok))
        except ProtocolError as e:
            results.append(Result("mega_valid:" + case["name"], False, str(e)))
    for case in vectors["mega_to_host_invalid"]:
        try:
            parse_mega_line(case["line"].encode("utf-8") + b"\r\n")
            results.append(Result("mega_invalid:" + case["name"], False, "accepted"))
        except ProtocolError:
            results.append(Result("mega_invalid:" + case["name"], True))
    return results


def run_all(h, vectors):
    results = run_parser_vectors(vectors)
    try:
        results += run_host_vectors(h, vectors)
        for s in vectors["timed_scenarios"]:
            results.append(run_scenario(h, s))
    finally:
        h.close()
    bad = h.bad_lines
    results.append(Result("stream:all_lines_parse", not bad,
                          "%d of %d device lines bad, first: %s" % (
                              len(bad), h.lines_seen, bad[0]) if bad else
                          "%d device lines" % h.lines_seen))
    return results


def run_drive(h, vectors):
    """PROPOSED independent motor checks. All timings DESIGN; fake results SYNTHETIC.

    A separate drive reply makes a drive-only sketch checkable without LEDs,
    sonar, or decision replies. Serial status never proves physical motion.
    BACK gets the FWD checks (reply, deadman, bad line, HALT wins) plus a
    reversal in both directions with no HALT in between.
    """
    invalid = vectors["host_to_mega_invalid"] + vectors["drive_to_mega_invalid"]
    names = (["boot_halted"] + [c["name"] for c in vectors["drive_to_mega_valid"]]
             + ["reverse_setup", "back_to_fwd", "fwd_to_back",
                "back_deadman_setup", "back_deadman_not_early", "back_deadman_halts",
                "deadman_setup", "deadman_not_early", "deadman_halts"]
             + [prefix + c["name"] for c in invalid for prefix in ("setup_", "malformed_")]
             + ["back_bad_line_setup", "back_bad_line_halts",
                "halt_wins_left", "halt_wins_right", "halt_wins", "halt_stays_halted",
                "halt_wins_back", "halt_wins_after_back", "halt_stays_halted_after_back"])
    results = [Result("drive:" + name, None, "not run after drive group stopped") for name in names]

    class DriveFailed(Exception):
        pass

    def record(name, ok, detail=""):
        results[names.index(name)] = Result("drive:" + name, ok, detail)
        if not ok:
            raise DriveFailed()  # no more motion commands; finally attempts HALT immediately

    def expect(name, state, cause, within_ms=300):
        end = h.clock.now() + within_ms / 1000.
        h.pump()
        while not h.pending_drive and h.clock.now() < end - 1e-9:
            h.advance(min(h.poll_dt, end - h.clock.now()))
            h.pump()
        msg = h.pending_drive.popleft() if h.pending_drive else None
        ok = msg is not None and (msg.state, msg.cause) == (state, cause)
        record(name, ok, "" if ok else "expected %s/%s, got %s" % (state, cause, msg))

    def deadman(token, prefix):
        drive_t = h.clock.now()  # the window is timed from the motion send
        h.send(token + "\n")
        expect(prefix + "deadman_setup", token, "cmd")
        limit_ms = vectors["drive_limits"]["deadman_ms"]
        early_ms = 25  # DESIGN: poll quantization before the limit
        # DESIGN: the sketch reads the token up to one sonar ping with no echo
        # late (30 ms pulseIn timeout) and counts from that read; the rest is
        # reply latency.
        late_ms = 50
        h.wait(max(0., limit_ms - early_ms - (h.clock.now() - drive_t) * 1000.),
               keepalive="PING\nHOLD\n", every_ms=100)  # DESIGN keepalive interval
        record(prefix + "deadman_not_early", not h.pending_drive)
        expect(prefix + "deadman_halts", "HALT", "deadman",
               max(0., limit_ms + late_ms - (h.clock.now() - drive_t) * 1000.))

    try:
        h.reset()
        expect("boot_halted", "HALT", "boot", 3000)
        for case in vectors["drive_to_mega_valid"]:
            h.send(case["line"])
            expect(case["name"], case["token"], "cmd")
        h.send("BACK\n")
        expect("reverse_setup", "BACK", "cmd")
        h.send("FWD\n")  # a reversal needs no HALT in between, either way
        expect("back_to_fwd", "FWD", "cmd")
        h.send("BACK\n")
        expect("fwd_to_back", "BACK", "cmd")
        deadman("BACK", "back_")
        deadman("FWD", "")
        for case in invalid:
            h.send("FWD\n")
            expect("setup_" + case["name"], "FWD", "cmd")
            h.send(case["line"])
            expect("malformed_" + case["name"], "HALT", "bad_line")
        h.send("BACK\n")
        expect("back_bad_line_setup", "BACK", "cmd")
        h.send(PROBE)
        expect("back_bad_line_halts", "HALT", "bad_line")
        h.send("LEFT\nRIGHT\nHALT\nPING\nTREAT\n")
        expect("halt_wins_left", "LEFT", "cmd")
        expect("halt_wins_right", "RIGHT", "cmd")
        expect("halt_wins", "HALT", "cmd")
        h.wait(600)
        record("halt_stays_halted", not h.pending_drive)
        h.send("BACK\nHALT\nPING\nTREAT\n")
        expect("halt_wins_back", "BACK", "cmd")
        expect("halt_wins_after_back", "HALT", "cmd")
        h.wait(600)
        record("halt_stays_halted_after_back", not h.pending_drive)
    except DriveFailed:
        pass
    except Exception as e:
        results.append(Result("drive:error", False, repr(e)))
    finally:
        # A real check can move motors. Always attempt HALT before closing.
        if h.transport is not None:
            try:
                h.send("HALT\n")
            except Exception as e:
                results.append(Result("drive:cleanup_halt", False, repr(e)))
            finally:
                h.close()
    return results
