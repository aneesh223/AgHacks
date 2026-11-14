"""One controller tick: poll every input, step the state machine, send.

HostScheduler (DESIGN): PING every 250 ms; the decision on every change
and repeated every 1000 ms. It only ever yields grammar tokens.

Audio freshness for the state machine is the last non-silent frame: a
source that delivers only silence (RMS under the trigger floor, for
example a muted or dead microphone) counts as stale and means HOLD.
"""

import json
import os

from .protocol import DECISIONS, ProtocolError
from .state_machine import Inputs, StateMachine


class HostScheduler:
    def __init__(self, ping_s=0.25, repeat_s=1.0):
        self.ping_s, self.repeat_s = ping_s, repeat_s
        self.last_ping = None
        self.last_decision = None
        self.last_decision_t = None

    def due(self, now, decision):
        if decision not in DECISIONS:
            raise ProtocolError("scheduler only sends decisions: %r" % (decision,))
        out = []
        if (decision != self.last_decision or self.last_decision_t is None
                or now - self.last_decision_t >= self.repeat_s - 1e-9):
            out.append(decision)
            self.last_decision, self.last_decision_t = decision, now
        if self.last_ping is None or now - self.last_ping >= self.ping_s - 1e-9:
            out.append("PING")
            self.last_ping = now
        return out


class Runner:
    def __init__(self, clock, phone, bearing, gate, audio, trigger, link,
                 machine=None, scheduler=None, event_log_path=None, label="SYNTHETIC"):
        self.clock = clock
        self.phone, self.bearing, self.gate = phone, bearing, gate
        self.audio, self.trigger, self.link = audio, trigger, link
        self.machine = machine or StateMachine()
        self.scheduler = scheduler or HostScheduler()
        self.event_log_path = event_log_path
        self.label = label
        self.last = None
        self.trigger_events = []

    def inputs(self, fired):
        return Inputs(
            pose=self.phone.pose, health=self.phone.health,
            mega_rx=self.link.last_rx, mega_reply=self.link.reply,
            audio_rx=self.trigger.last_live_rx, trigger=fired,
            sonar=self.link.sonar, bearing=self.bearing.latest,
            gate=self.gate.latest)

    def tick(self):
        self.phone.poll()
        self.bearing.poll()
        self.gate.poll()
        fired = False
        for rx, frame in self.audio.poll():
            ev = self.trigger.process(frame, rx)
            if ev is not None:
                fired = True
                self.trigger_events.append(ev)
        self.link.poll()
        now = self.clock.now()
        out = self.machine.step(self.inputs(fired), now)
        for token in self.scheduler.due(now, out.mega_cmd):
            self.link.send(token)
        if self.last is None or (out.state, out.mega_cmd, out.drive) != (
                self.last.state, self.last.mega_cmd, self.last.drive):
            self._log(now, out)
        self.last = out
        return out

    def _log(self, now, out):
        if not self.event_log_path:
            return
        rec = {"type": "controller", "label": self.label, "t_clock": now,
               "state": out.state, "mega_cmd": out.mega_cmd, "drive": out.drive,
               "reasons": list(out.reasons)}
        os.makedirs(os.path.dirname(self.event_log_path) or ".", exist_ok=True)
        with open(self.event_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
