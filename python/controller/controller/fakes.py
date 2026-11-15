"""SYNTHETIC fakes: FakeMega, synthetic phone and feed streams, SimWorld.

Everything here is SYNTHETIC. It exists to test the laptop side against
the PROPOSED contract in docs/INTERFACES.md; it proves nothing about the
real Mega, phones, or microphone.

FakeMega implements the Mega side exactly as the contract states:
boot HOLD reply; one token per line, at most 16 bytes including the LF,
one trailing CR tolerated, longer lines discarded through the next LF as
one bad line; PING keeps the link alive with no reply and never changes
the state; a 1000 ms watchdog (armed by the first valid line) trips to
HOLD once per silence; sonar at 10 Hz and heartbeat at 1 Hz on the
injected clock, every line under the 160 byte cap, CR LF terminated.
"""

import math
import json

from . import protocol
from .audio import EnergyTrigger, SyntheticAudioSource
from .feeds import ScriptedBearingFeed, ScriptedGateFeed, ScriptedPhoneFeed
from .paths import REPO_ROOT
from .runner import Runner
from .serial_link import FakeTransport, MegaLink
from .state_machine import Config, StateMachine

SIM_RUN_ID = "sim-brain-SYNTHETIC"


class FakeMega:
    label = "SYNTHETIC"

    def __init__(self, clock, distance_cm=300.0, sonar_hz=10.0, heartbeat_hz=1.0,
                 watchdog_s=1.0, max_backlog=50):
        self.clock = clock
        self.distance = distance_cm if callable(distance_cm) else (lambda t: distance_cm)
        self.sonar_period = 1.0 / sonar_hz
        self.hb_period = 1.0 / heartbeat_hz
        self.watchdog_s = watchdog_s
        with open(REPO_ROOT + "/docs/interfaces/serial_vectors.json", encoding="utf-8") as f:
            self.deadman_s = json.load(f)["drive_limits"]["deadman_ms"] / 1000.
        self.max_backlog = max_backlog
        self.boot_t = clock.now()
        self._out = bytearray()
        self._buf = bytearray()
        self._discarding = False
        self.state = "HOLD"
        self.alive = False          # watchdog armed by a valid line
        self.last_valid = None
        self.tripped_from = None
        self.sonar_k = 1
        self.hb_k = 1
        self.readings = 0
        self.valid_readings = 0
        self.replies = []           # (t, state, cause)
        self.bad_lines = 0
        self.sent_lines = []
        self.motor_state = "HALT"
        self.last_drive = None
        self._boot()

    # Mega side output -------------------------------------------------------
    def _t_ms(self, t=None):
        t = self.clock.now() if t is None else t
        return max(0, int((t - self.boot_t) * 1000))

    def _emit(self, line):
        assert len(line) <= protocol.MEGA_LINE_MAX
        self._out += line
        self.sent_lines.append(line)

    def _reply(self, cause):
        self.replies.append((self.clock.now(), self.state, cause))
        self._emit(protocol.encode_decision_reply(self._t_ms(), self.state, cause))

    def _boot(self):
        self.state = "HOLD"
        self.motor_state = "HALT"
        self.last_drive = None
        # Host bytes from before the boot replies are discarded (the sketch's setup()).
        self._buf = bytearray()
        self._discarding = False
        self._reply("boot")
        self._drive_reply("boot")

    def _drive_reply(self, cause):
        self._emit((json.dumps(dict(type="drive", t_ms=self._t_ms(),
                                   state=self.motor_state, cause=cause),
                               separators=(",", ":")) + "\r\n").encode("ascii"))

    def _halt_bad_line(self):
        self.motor_state = "HALT"
        self._drive_reply("bad_line")

    # Mega side input --------------------------------------------------------
    def _match(self, content):
        return protocol.match_host_content(bytes(content))

    def _accept(self, token):
        if token in protocol.DRIVE_TOKENS:
            self.motor_state = token
            self.last_drive = self.clock.now()
            self._drive_reply("cmd")
            return
        self.alive = True
        self.last_valid = self.clock.now()
        if token == "PING":
            return
        self.state = token
        self._reply("cmd")

    def _line(self, content):
        token = self._match(content)
        if token is None:
            self.bad_lines += 1
            self._halt_bad_line()
            self._reply("bad_line")
            return
        self._accept(token)

    def receive(self, data):
        self.tick()  # apply the watchdog before reading late input
        for byte in bytes(data):
            if byte == 0x0A:
                if self._discarding:
                    self._discarding = False
                    self.bad_lines += 1
                    self._halt_bad_line()
                    self._reply("bad_line")
                else:
                    self._line(self._buf)
                self._buf = bytearray()
            elif self._discarding:
                continue
            elif len(self._buf) + 1 >= protocol.HOST_LINE_MAX:
                # This byte plus the LF would exceed 16 bytes.
                self._buf = bytearray()
                self._discarding = True
                self.motor_state = "HALT"  # halt as soon as overflow is known
            else:
                self._buf.append(byte)

    # Time -------------------------------------------------------------------
    def _drive_deadman(self, now):
        if (self.motor_state != "HALT" and self.last_drive is not None
                and now - self.last_drive >= self.deadman_s - 1e-9):  # DESIGN, shared vectors
            self.motor_state = "HALT"
            self._drive_reply("deadman")

    def _watchdog(self, now):
        if self.alive and now - self.last_valid >= self.watchdog_s - 1e-9:
            self.alive = False
            self.tripped_from = self.state
            self.state = "HOLD"
            self._reply("watchdog")

    def tick(self):
        now = self.clock.now()
        self._watchdog(now)
        self._drive_deadman(now)
        events = []
        while self.boot_t + self.sonar_k * self.sonar_period <= now + 1e-9:
            events.append((self.boot_t + self.sonar_k * self.sonar_period, "s"))
            self.sonar_k += 1
        while self.boot_t + self.hb_k * self.hb_period <= now + 1e-9:
            events.append((self.boot_t + self.hb_k * self.hb_period, "h"))
            self.hb_k += 1
        events.sort()
        for t, kind in events[-self.max_backlog:]:
            if kind == "s":
                d = self.distance(t)
                ok = d is not None and math.isfinite(d) and 2.0 <= d <= 400.0
                self.readings += 1
                self.valid_readings += ok
                self._emit(protocol.encode_sonar(self._t_ms(t), d if ok else None))
            else:
                self._emit(protocol.encode_heartbeat(
                    self._t_ms(t), self._t_ms(t) // 1000, self.readings,
                    self.valid_readings))

    def drain(self):
        out = bytes(self._out)
        self._out = bytearray()
        return out


class SyntheticPhone:
    """SYNTHETIC Brain phone: pose at 10 Hz, health at 1 Hz (DESIGN rates)
    pushed into a ScriptedPhoneFeed on the injected clock. die_at stops
    all records (a dead sensor); tracking/recommendation are callables
    of time so a test can degrade them."""

    label = "SYNTHETIC"

    def __init__(self, clock, feed, pose_hz=10.0, health_hz=1.0, die_at=None,
                 tracking=lambda t: "normal", recommendation=lambda t: "go",
                 sigma=lambda t: 0.5):
        self.clock, self.feed = clock, feed
        self.t0 = clock.now()
        self.pose_p, self.health_p = 1.0 / pose_hz, 1.0 / health_hz
        self.die_at = die_at
        self.tracking, self.recommendation, self.sigma = tracking, recommendation, sigma
        self.pk = self.hk = 0
        self.seq = 0

    def _env(self, t, rtype):
        self.seq += 1
        return {"t": 1700000000.0 + t, "t_mono": 5000.0 + t, "seq": self.seq,
                "type": rtype, "run_id": self.feed.run_id}

    def tick(self):
        now = self.clock.now()
        due = []
        while self.t0 + self.pk * self.pose_p <= now + 1e-9:
            due.append((self.t0 + self.pk * self.pose_p, "pose"))
            self.pk += 1
        while self.t0 + self.hk * self.health_p <= now + 1e-9:
            due.append((self.t0 + self.hk * self.health_p, "health"))
            self.hk += 1
        for t, kind in sorted(due):
            if self.die_at is not None and t >= self.die_at - 1e-9:
                continue
            rec = self._env(t, kind)
            if kind == "pose":
                rec.update(pos=[0.1 * t, 0.0, 0.0], quat=[0.0, 0.0, 0.0, 1.0],
                           euler=[0.0, 0.0, 0.0], tracking_state=self.tracking(t),
                           tracking_reason=None, traj_len_m=0.1 * t,
                           depth_health={"fraction_med_high": 0.9,
                                         "fraction_high": 0.8, "valid": True,
                                         "width": 256, "height": 192})
            else:
                src = {"state": "ok", "score": 1.0, "detail": "SYNTHETIC"}
                rec.update(gps=dict(src), vio=dict(src), lidar=dict(src),
                           quarantined=[], simulated_dead=[],
                           sigma_m=self.sigma(t),
                           recommendation=self.recommendation(t))
            self.feed.push(rec)


class SyntheticStream:
    """Pushes make(t) into a feed at hz between start and stop (SYNTHETIC)."""

    def __init__(self, clock, feed, make, hz=10.0, start=0.0, stop=None):
        self.clock, self.feed, self.make = clock, feed, make
        self.p, self.start, self.stop = 1.0 / hz, start, stop
        self.k = 0

    def tick(self):
        now = self.clock.now()
        while self.start + self.k * self.p <= now + 1e-9:
            t = self.start + self.k * self.p
            self.k += 1
            if self.stop is not None and t >= self.stop - 1e-9:
                continue
            rec = self.make(t)
            if rec is not None:
                self.feed.push(rec)


class SimWorld:
    """A whole SYNTHETIC run on a FakeClock: FakeMega over FakeTransport,
    SyntheticPhone, scripted bearing and gate streams, synthetic audio.

    sound_at: audio onset (s) or None. bearing_at: bearing stream start
    or None (no bearing ever). The sonar distance is 300 cm until the
    controller first reaches APPROACH, then closes at approach_cm_s down
    to 30 cm. cut_mega_at pulls the cable; pose_die_at kills the phone;
    audio_stop_at stops the audio source; mega_cls swaps in a FakeMega
    subclass (for deliberately broken boards).
    """

    label = "SYNTHETIC"

    def __init__(self, log_dir, seed=0, enable_drive=False, sound_at=None,
                 bearing_at=None, bearing_deg=25.0, bearing_conf=0.9,
                 gate_decision="TREAT", pose_die_at=None, cut_mega_at=None,
                 audio_stop_at=None, approach_cm_s=100.0, tick_s=0.05,
                 cfg=None, mega_cls=None):
        from .clock import FakeClock
        self.clock = clock = FakeClock(0.0)
        self.tick_s = tick_s
        self.approach_t = None
        self.approach_cm_s = approach_cm_s
        self.mega = (mega_cls or FakeMega)(clock, distance_cm=self._distance)
        self.transport = FakeTransport(self.mega)
        self.link = MegaLink(self.transport, clock, log_dir, source="SYNTHETIC")
        self.phone_feed = ScriptedPhoneFeed(clock, SIM_RUN_ID)
        self.phone = SyntheticPhone(clock, self.phone_feed, die_at=pose_die_at)
        self.bearing_feed = ScriptedBearingFeed(clock)
        self.gate_feed = ScriptedGateFeed(clock)
        streams = [self.phone]
        if bearing_at is not None:
            deg = bearing_deg if callable(bearing_deg) else (lambda t: bearing_deg)
            streams.append(SyntheticStream(
                clock, self.bearing_feed,
                lambda t: {"type": "bearing", "bearing_deg": deg(t),
                           "confidence": bearing_conf, "t": 1700000000.0 + t},
                hz=10.0, start=bearing_at))
        if gate_decision is not None:
            streams.append(SyntheticStream(
                clock, self.gate_feed,
                lambda t: {"type": "gate", "t": 1700000000.0 + t,
                           "target_id": "SIM-T1", "decision": gate_decision,
                           "reason": "SYNTHETIC scripted gate", "err95_m": 3.0},
                hz=5.0, start=0.0))
        self.streams = streams
        self.audio = SyntheticAudioSource(clock, seed=seed, onset_s=sound_at,
                                          burst_on_s=0.3, burst_off_s=0.2,
                                          stop_at_s=audio_stop_at)
        self.trigger = EnergyTrigger(self.audio.sr, self.audio.frame)
        self.machine = StateMachine(cfg or Config(enable_drive=enable_drive))
        self.runner = Runner(clock, self.phone_feed, self.bearing_feed,
                             self.gate_feed, self.audio, self.trigger, self.link,
                             self.machine)
        self.cut_mega_at = cut_mega_at
        self.audio.start()
        self.history = []

    def _distance(self, t):
        if self.approach_t is None:
            return 300.0
        return max(30.0, 300.0 - self.approach_cm_s * (t - self.approach_t))

    def step(self):
        self.clock.advance(self.tick_s)
        now = self.clock.now()
        if self.cut_mega_at is not None and now >= self.cut_mega_at:
            self.transport.cut = True
        for s in self.streams:
            s.tick()
        out = self.runner.tick()
        if out.state == "APPROACH" and self.approach_t is None:
            self.approach_t = now
        self.history.append((now, out))
        return out

    def run_until(self, t):
        out = None
        while self.clock.now() < t - 1e-9:
            out = self.step()
        return out
