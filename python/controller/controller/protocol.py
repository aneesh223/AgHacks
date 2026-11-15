"""Laptop and Mega line protocol (PROPOSED, docs/INTERFACES.md).

Laptop to Mega: one fixed uppercase token per line, LF terminated, at
most 16 bytes (DESIGN) including the terminator. The encoder refuses
anything outside the grammar, so the controller can never emit a line
the Mega does not know.

Mega to laptop: one JSON object per line with a "type" field, at most
160 bytes (DESIGN, the ESP32 cap) including the CR LF terminator, so at
most 158 bytes of JSON. Parsing is strict: no NaN or Infinity, no
duplicate keys, ASCII only, and the top level must be an object.
"""

import json
import math
import re
from dataclasses import dataclass, field

HOST_TOKENS = ("TREAT", "HOLD", "STOP", "PING")
DRIVE_TOKENS = ("FWD", "BACK", "LEFT", "RIGHT", "HALT")
DRIVE_CAUSES = ("boot", "cmd", "deadman", "bad_line")
DECISIONS = ("TREAT", "HOLD", "STOP")
CAUSES = ("boot", "cmd", "watchdog", "bad_line")
MEGA_TYPES = ("sonar", "heartbeat", "decision", "drive")

HOST_LINE_MAX = 16    # DESIGN, bytes including the terminator
MEGA_LINE_MAX = 160   # DESIGN, bytes including CR LF (ESP32 line cap)
MEGA_CONTENT_MAX = MEGA_LINE_MAX - 2

_HOST_BYTES = {t.encode("ascii"): t for t in HOST_TOKENS + DRIVE_TOKENS}


class ProtocolError(ValueError):
    """A line that is not in the contract."""


# Host side ----------------------------------------------------------------

def encode_host(token):
    """Return the exact bytes for one host token, or raise."""
    if not isinstance(token, str) or token not in HOST_TOKENS:
        raise ProtocolError("not a host token: %r" % (token,))
    line = token.encode("ascii") + b"\n"
    assert len(line) <= HOST_LINE_MAX
    return line


def encode_drive(token):
    """Opt-in teleop encoder; gate tokens remain exclusive to encode_host."""
    if not isinstance(token, str) or token not in DRIVE_TOKENS:
        raise ProtocolError("not a drive token: %r" % (token,))
    return token.encode("ascii") + b"\n"


def match_host_content(content):
    """Mega-side match of one line's bytes before the LF. Returns the
    token or None. One trailing CR is tolerated, nothing else."""
    if not isinstance(content, (bytes, bytearray)):
        return None
    if len(content) + 1 > HOST_LINE_MAX:
        return None
    if content.endswith(b"\r"):
        content = content[:-1]
    return _HOST_BYTES.get(bytes(content))


def parse_host_line(line):
    """Parse one full host line (terminator included). Raises on any
    line outside the grammar."""
    if not isinstance(line, (bytes, bytearray)) or not line.endswith(b"\n"):
        raise ProtocolError("host line must end with LF")
    if len(line) > HOST_LINE_MAX:
        raise ProtocolError("host line over %d bytes" % HOST_LINE_MAX)
    token = match_host_content(line[:-1])
    if token is None:
        raise ProtocolError("not in the grammar: %r" % (bytes(line),))
    return token


# Strict JSON ----------------------------------------------------------------

def _no_constant(name):
    raise ValueError("non-finite JSON constant %s" % name)


def _finite_float(text):
    v = float(text)
    if not math.isfinite(v):
        raise ValueError("non-finite number %s" % text)
    return v


def _no_dupes(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key %r" % k)
        out[k] = v
    return out


MAX_INT_DIGITS = 20      # DESIGN: longer JSON integers are rejected
MAX_SAFE_INT = 2 ** 53   # DESIGN: larger ints are not treated as numbers


def _bounded_int(text):
    digits = text[1:] if text[:1] in "+-" else text
    if len(digits) > MAX_INT_DIGITS:
        raise ValueError("integer over %d digits" % MAX_INT_DIGITS)
    return int(text)


MAX_DEPTH = 32           # DESIGN: deepest allowed array or object nesting
# A JSON string (escapes honoured) or one bracket; strings are skipped. An
# unterminated string runs to the end, which keeps the scan linear (json
# then rejects the text).
_BRACKET_OR_STRING = re.compile(r'"(?:[^"\\]|\\.)*"?|[\[\]{}]')


def _check_depth(text):
    """Raise ValueError if brackets outside strings nest deeper than
    MAX_DEPTH, before json recurses (its own limit differs by version)."""
    depth = 0
    for m in _BRACKET_OR_STRING.finditer(text):
        c = m.group()
        if c in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("nesting deeper than %d" % MAX_DEPTH)
        elif c in "]}":
            depth -= 1


def strict_loads(text):
    """json.loads without NaN, Infinity, overflowed floats, integers over
    20 digits, duplicate keys, or nesting deeper than MAX_DEPTH (32,
    DESIGN). Raises ValueError."""
    _check_depth(text)
    return json.loads(text, parse_constant=_no_constant, parse_int=_bounded_int,
                      parse_float=_finite_float, object_pairs_hook=_no_dupes)


def is_int(v):
    """An int (not bool) within +-2**53. Never raises."""
    return isinstance(v, int) and not isinstance(v, bool) and -MAX_SAFE_INT <= v <= MAX_SAFE_INT


def is_num(v):
    """A finite float, or an int within +-2**53. Never raises."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return -MAX_SAFE_INT <= v <= MAX_SAFE_INT
    if isinstance(v, float):
        try:
            return math.isfinite(v)
        except (OverflowError, ValueError):
            return False
    return False


# Mega side ------------------------------------------------------------------

@dataclass
class MegaMessage:
    type: str
    t_ms: int
    obj: dict = field(repr=False)
    line: str = field(repr=False)
    state: str = None
    cause: str = None
    distance_cm: float = None
    valid: bool = None


def parse_mega_line(line):
    """Parse one Mega line (terminator optional). Returns MegaMessage or
    raises ProtocolError."""
    if isinstance(line, str):
        try:
            line = line.encode("ascii")
        except UnicodeEncodeError:
            raise ProtocolError("non-ASCII Mega line")
    if not isinstance(line, (bytes, bytearray)):
        raise ProtocolError("Mega line must be bytes")
    line = bytes(line)
    if line.endswith(b"\n"):
        line = line[:-1]
    if line.endswith(b"\r"):
        line = line[:-1]
    if not line:
        raise ProtocolError("empty Mega line")
    if len(line) > MEGA_CONTENT_MAX:
        raise ProtocolError("Mega line over %d bytes" % MEGA_LINE_MAX)
    try:
        text = line.decode("ascii")
    except UnicodeDecodeError:
        raise ProtocolError("non-ASCII Mega line")
    try:
        obj = strict_loads(text)
    except (ValueError, RecursionError):
        raise ProtocolError("Mega line is not strict JSON")
    if not isinstance(obj, dict):
        raise ProtocolError("Mega line is not a JSON object")
    mtype = obj.get("type")
    if not isinstance(mtype, str) or mtype not in MEGA_TYPES:
        raise ProtocolError("unknown or missing type")
    t_ms = obj.get("t_ms")
    if not is_int(t_ms) or t_ms < 0:
        raise ProtocolError("t_ms must be a non-negative integer")
    msg = MegaMessage(type=mtype, t_ms=t_ms, obj=obj, line=text)
    if mtype == "drive":
        if not isinstance(obj.get("state"), str) or obj["state"] not in DRIVE_TOKENS:
            raise ProtocolError("bad drive state")
        if not isinstance(obj.get("cause"), str) or obj["cause"] not in DRIVE_CAUSES:
            raise ProtocolError("bad drive cause")
        msg.state, msg.cause = obj["state"], obj["cause"]
    elif mtype == "decision":
        if obj.get("state") not in DECISIONS or not isinstance(obj.get("state"), str):
            raise ProtocolError("bad decision state")
        if obj.get("cause") not in CAUSES or not isinstance(obj.get("cause"), str):
            raise ProtocolError("bad decision cause")
        msg.state, msg.cause = obj["state"], obj["cause"]
    elif mtype == "sonar":
        valid = obj.get("valid")
        dist = obj.get("distance_cm", "missing")
        if not isinstance(valid, bool):
            raise ProtocolError("sonar valid must be a bool")
        if dist is None:
            if valid:
                raise ProtocolError("valid sonar reading needs a distance")
        elif not is_num(dist) or dist < 0:
            raise ProtocolError("sonar distance must be finite and >= 0")
        msg.valid, msg.distance_cm = valid, dist
    else:  # heartbeat
        for key in ("uptime_s", "readings", "valid_readings"):
            if key in obj and (not is_int(obj[key]) or obj[key] < 0):
                raise ProtocolError("heartbeat %s must be an integer" % key)
    return msg


def _mega_line(obj):
    line = json.dumps(obj, separators=(",", ":")).encode("ascii") + b"\r\n"
    if len(line) > MEGA_LINE_MAX:
        raise ProtocolError("encoded Mega line over the cap")
    return line


def encode_decision_reply(t_ms, state, cause):
    """A Mega decision reply as the sketch prints it (used by FakeMega)."""
    if state not in DECISIONS or cause not in CAUSES or not is_int(t_ms) or t_ms < 0:
        raise ProtocolError("bad decision reply")
    return _mega_line({"type": "decision", "t_ms": t_ms, "state": state,
                       "cause": cause})


def encode_sonar(t_ms, distance_cm):
    """A Mega sonar line; distance None means no echo (valid false)."""
    valid = distance_cm is not None
    dist = round(float(distance_cm), 1) if valid else None
    return _mega_line({"type": "sonar", "t_ms": int(t_ms), "distance_cm": dist,
                       "valid": valid})


def encode_heartbeat(t_ms, uptime_s, readings, valid_readings):
    return _mega_line({"type": "heartbeat", "t_ms": int(t_ms),
                       "uptime_s": int(uptime_s), "readings": int(readings),
                       "valid_readings": int(valid_readings)})
