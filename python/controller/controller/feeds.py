"""Input feeds: the Brain phone's receiver file, bearing, and gate.

Every accepted record is stamped with the controller's own receive time
on the injected clock. Phone times (t, t_mono) are never compared with
laptop time; within a run a non-increasing seq or t_mono for a record
type invalidates that type until a strictly newer record arrives.

File reads are bounded: at most max_read_bytes per poll, and a record
over MAX_RECORD_BYTES (DESIGN, 64 KiB) is discarded through its newline.
A parse error, a wrong run_id, or a failed field check counts as bad and
leaves the latest value unchanged (so it ages into staleness).

The phone file path is confined to the receiver dir: the run_id must
match the receiver's own run id pattern, the dir is resolved once, and
the file is opened with O_NOFOLLOW so a symlink is refused.
"""

import errno
import os
import re
import stat

from .protocol import is_int, is_num, strict_loads
from .state_machine import TRACKING_STATES, Stamped

MAX_RECORD_BYTES = 64 * 1024        # DESIGN
MAX_READ_BYTES = 1024 * 1024        # DESIGN, per poll
# Same pattern as apps/ios/receiver.py RUN_ID_RE (copied, not imported).
RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")

SOURCE_STATES = ("ok", "degraded", "quarantined")
RECOMMENDATIONS = ("go", "slow", "stop")
DECISIONS = ("TREAT", "HOLD", "STOP")


def _vec(v, n):
    return (isinstance(v, list) and len(v) == n and all(is_num(x) for x in v))


def _envelope_ok(obj):
    return (isinstance(obj, dict) and is_num(obj.get("t"))
            and is_num(obj.get("t_mono")) and is_int(obj.get("seq"))
            and obj["seq"] >= 0 and isinstance(obj.get("type"), str)
            and isinstance(obj.get("run_id"), str))


def validate_pose(obj):
    if not _envelope_ok(obj) or obj["type"] != "pose":
        return False
    if not (_vec(obj.get("pos"), 3) and _vec(obj.get("quat"), 4)
            and _vec(obj.get("euler"), 3)):
        return False
    return obj.get("tracking_state") in TRACKING_STATES and isinstance(
        obj.get("tracking_state"), str)


def _source_ok(s):
    return (isinstance(s, dict) and isinstance(s.get("state"), str)
            and s["state"] in SOURCE_STATES and is_num(s.get("score")))


def validate_health(obj):
    if not _envelope_ok(obj) or obj["type"] != "health":
        return False
    if not all(_source_ok(obj.get(k)) for k in ("gps", "vio", "lidar")):
        return False
    q = obj.get("quarantined")
    if not isinstance(q, list) or not all(isinstance(x, str) for x in q):
        return False
    if not is_num(obj.get("sigma_m")) or obj["sigma_m"] < 0:
        return False
    rec = obj.get("recommendation")
    return isinstance(rec, str) and rec in RECOMMENDATIONS


def validate_bearing(obj):
    """{"type":"bearing","bearing_deg":[-90,90],"confidence":[0,1],"t":num}"""
    if not isinstance(obj, dict) or obj.get("type") != "bearing":
        return False
    b, c = obj.get("bearing_deg"), obj.get("confidence")
    return (is_num(b) and -90.0 <= b <= 90.0 and is_num(c) and 0.0 <= c <= 1.0
            and is_num(obj.get("t")))


def validate_gate(obj):
    """{"type":"gate","t","target_id","decision","reason","err95_m"}"""
    if not isinstance(obj, dict) or obj.get("type") != "gate":
        return False
    d = obj.get("decision")
    return (isinstance(d, str) and d in DECISIONS and is_num(obj.get("t"))
            and isinstance(obj.get("target_id"), str)
            and isinstance(obj.get("reason"), str)
            and is_num(obj.get("err95_m")) and obj["err95_m"] >= 0)


class JsonlTail:
    """Bounded, symlink-refusing tail of one JSONL file.

    poll() returns (lines, n_bad). If the file exists when the tail is
    created, reading starts at its end so old history is never stamped
    as fresh; a file created later is read from the start. A file that
    shrinks or is replaced (new inode) is read again from the start.
    """

    def __init__(self, path, max_record_bytes=MAX_RECORD_BYTES,
                 max_read_bytes=MAX_READ_BYTES):
        self.path = path
        self.max_record = int(max_record_bytes)
        self.max_read = int(max_read_bytes)
        self.offset = 0
        self.inode = None
        self.buf = b""
        self.discarding = False
        self.refused = 0
        try:
            st = os.lstat(path)
            if stat.S_ISREG(st.st_mode):
                self.inode = (st.st_dev, st.st_ino)
                self.offset = st.st_size
        except OSError:
            pass

    def _read(self):
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            fd = os.open(self.path, flags)
        except OSError as e:
            if e.errno in (errno.ELOOP, errno.EMLINK) or os.path.islink(self.path):
                self.refused += 1
            return b""
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                self.refused += 1
                return b""
            ident = (st.st_dev, st.st_ino)
            if ident != self.inode or st.st_size < self.offset:
                self.inode = ident
                self.offset = 0
                self.buf = b""
                self.discarding = False
            n = min(st.st_size - self.offset, self.max_read)
            if n <= 0:
                return b""
            os.lseek(fd, self.offset, os.SEEK_SET)
            data = os.read(fd, n)
            self.offset += len(data)
            return data
        finally:
            os.close(fd)

    def poll(self):
        data = self._read()
        lines, bad = [], 0
        if not data:
            return lines, bad
        parts = data.split(b"\n")
        for part in parts[:-1]:
            full = self.buf + part
            self.buf = b""
            if self.discarding or len(full) > self.max_record:
                bad += 1
                self.discarding = False
                continue
            lines.append(full)
        tail = parts[-1]
        if not self.discarding:
            self.buf += tail
            if len(self.buf) > self.max_record:
                self.buf = b""
                self.discarding = True
        return lines, bad


def _parse(raw):
    try:
        return strict_loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None


class PhoneFeedBase:
    """Latest pose and health for one run id, with ordering checks."""

    TYPES = {"pose": validate_pose, "health": validate_health}

    def __init__(self, clock, run_id):
        if not isinstance(run_id, str) or RUN_ID_RE.fullmatch(run_id) is None:
            raise ValueError("unsafe or invalid run_id %r" % (run_id,))
        self.clock = clock
        self.run_id = run_id
        self.latest = {"pose": None, "health": None}
        self.high = {}  # type -> (seq, t_mono) high-water mark
        self.bad = 0
        self.order_violations = 0
        self.refused = 0

    @property
    def pose(self):
        return self.latest["pose"]

    @property
    def health(self):
        return self.latest["health"]

    def ingest(self, obj):
        """Validate one record and stamp it. Returns True if accepted."""
        if not isinstance(obj, dict) or obj.get("run_id") != self.run_id:
            self.bad += 1
            return False
        rtype = obj.get("type")
        check = self.TYPES.get(rtype)
        if check is None:
            # Other record types (imu, gps, event, ...) are not read here.
            return False
        if not check(obj):
            self.bad += 1
            return False
        key = (obj["seq"], obj["t_mono"])
        prev = self.high.get(rtype)
        if prev is not None and (key[0] <= prev[0] or key[1] <= prev[1]):
            # Stale or replayed: invalid until a strictly newer record.
            self.order_violations += 1
            self.latest[rtype] = None
            return False
        self.high[rtype] = key
        self.latest[rtype] = Stamped(obj, self.clock.now())
        return True


class PhoneFileFeed(PhoneFeedBase):
    """Tails <receiver_dir>/<run_id>.jsonl written by apps/ios/receiver.py.
    Binds nothing; the receiver owns port 8765."""

    def __init__(self, clock, receiver_dir, run_id,
                 max_record_bytes=MAX_RECORD_BYTES, max_read_bytes=MAX_READ_BYTES):
        super().__init__(clock, run_id)
        self.dir = os.path.realpath(receiver_dir)
        path = os.path.join(self.dir, run_id + ".jsonl")
        if os.path.dirname(path) != self.dir:
            raise ValueError("run_id escapes the receiver dir")
        self.path = path
        self.tail = JsonlTail(path, max_record_bytes, max_read_bytes)

    def poll(self):
        lines, bad = self.tail.poll()
        self.bad += bad
        self.refused = self.tail.refused
        for raw in lines:
            obj = _parse(raw)
            if obj is None:
                self.bad += 1
                continue
            self.ingest(obj)


class ScriptedPhoneFeed(PhoneFeedBase):
    """SYNTHETIC phone feed: schedule of (clock_time, record), or push()."""

    def __init__(self, clock, run_id, schedule=()):
        super().__init__(clock, run_id)
        self.schedule = sorted(schedule, key=lambda x: x[0])

    def push(self, obj):
        return self.ingest(obj)

    def poll(self):
        now = self.clock.now()
        while self.schedule and self.schedule[0][0] <= now:
            self.ingest(self.schedule.pop(0)[1])


class RecordFeed:
    """Latest record of one kind, with a validator and increasing source t."""

    def __init__(self, clock, validator):
        self.clock = clock
        self.validator = validator
        self.latest = None
        self.last_t = None
        self.bad = 0

    def push(self, obj):
        if not self.validator(obj):
            self.bad += 1
            return False
        if self.last_t is not None and obj["t"] <= self.last_t:
            self.bad += 1
            self.latest = None
            return False
        self.last_t = obj["t"]
        self.latest = Stamped(obj, self.clock.now())
        return True


class ScriptedFeed(RecordFeed):
    def __init__(self, clock, validator, schedule=()):
        super().__init__(clock, validator)
        self.schedule = sorted(schedule, key=lambda x: x[0])

    def poll(self):
        now = self.clock.now()
        while self.schedule and self.schedule[0][0] <= now:
            self.push(self.schedule.pop(0)[1])


class ScriptedBearingFeed(ScriptedFeed):
    """SYNTHETIC bearing feed for tests and --simulate."""

    def __init__(self, clock, schedule=()):
        super().__init__(clock, validate_bearing, schedule)


class ScriptedGateFeed(ScriptedFeed):
    """SYNTHETIC gate feed for tests and --simulate."""

    def __init__(self, clock, schedule=()):
        super().__init__(clock, validate_gate, schedule)


class JsonlFileFeed(RecordFeed):
    """Tails a JSONL file of bearing or gate records (symlinks refused)."""

    def __init__(self, clock, path, validator, max_record_bytes=MAX_RECORD_BYTES,
                 max_read_bytes=MAX_READ_BYTES):
        super().__init__(clock, validator)
        self.tail = JsonlTail(path, max_record_bytes, max_read_bytes)

    def poll(self):
        lines, bad = self.tail.poll()
        self.bad += bad
        for raw in lines:
            obj = _parse(raw)
            if obj is None:
                self.bad += 1
                continue
            self.push(obj)


class NullFeed:
    """A feed that never has data (input absent: its consumers HOLD)."""

    latest = None

    def poll(self):
        pass
