"""One controller tick: poll every input, step the state machine, send.

HostScheduler (DESIGN): PING every 250 ms; the decision on every change
and repeated every 1000 ms. It only ever yields grammar tokens.

Audio freshness for the state machine is the last non-silent frame: a
source that delivers only silence (RMS under the trigger floor, for
example a muted or dead microphone) counts as stale and means HOLD.

PROPOSED opt in (runner.confirm, a controller.confirm.Confirmer; None by
default, and then nothing below changes): a SEARCH to TRIGGERED step starts
one classifier window; until it is CONFIRMED the machine cannot leave
TRIGGERED forward, NOT_CONFIRMED returns TRIGGERED to SEARCH for that tick
(no trigger is taken on the release tick), and leaving TRIGGERED for HOLD or
SEARCH any other way cancels the window on that same tick. A release only
sets the machine state; teleop stays latched until the operator's resume key.
For HOLDOFF_S after a release a sound that is still on does not retrigger,
and a new trigger event does only after HOLDOFF_QUIET_S without a persistent
frame (reported once). The hold off only withholds the SEARCH to TRIGGERED
input, HOLD and the resume checks see the unsuppressed trigger, and it never
applies while teleop is unlatched; an accepted resume ends it. So with teleop
the flag never makes the base stop on sound later than without it. Confirmation log records and console lines are queued
and written at the end of the tick, after every serial write.
"""

import json
import os
from collections import deque
from dataclasses import replace

from . import confirm as confirm_mod
from .protocol import DECISIONS, ProtocolError
from .state_machine import Inputs, StateMachine
from .warn import RateLimitedWarn


class HostScheduler:
    def __init__(self, ping_s=0.25, repeat_s=1.0):
        self.ping_s, self.repeat_s = ping_s, repeat_s
        self.last_ping = None
        self.last_decision = None
        self.last_decision_t = None

    def invalidate(self):
        """A send failed: resend the decision and a PING on the next tick."""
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
    """Every component call in tick() is guarded. On an exception the error
    is counted in self.errors, one rate-limited stderr line is printed,
    the affected inputs are treated as missing, and the tick is forced to
    HOLD (Mega command HOLD). The loop keeps running; when the transport
    failed and a reopen callable was given, the old transport is closed
    and a new one opened, at most once per reopen_s. The same reopen runs
    when the Mega has sent lines and then none for the machine's mega_stale_s
    (DESIGN 2.0 s): a Mega that reset in the middle of a run is held in its
    bootloader by the bytes this loop writes, and only a reset followed by a
    silent laptop starts its sketch again (ASSUMED stock Mega 2560
    bootloader, UNTESTED on hardware). A failed event log write
    is counted and reported; teleop additionally forces HOLD and HALT.

    Boot wait (DESIGN): opening the port resets the Mega, so after the
    transport is opened (when the Runner is made) and after each reopen,
    nothing is sent until a decision reply with cause boot arrives or
    boot_wait_s pass; the machine is held in HOLD meanwhile."""

    def __init__(self, clock, phone, bearing, gate, audio, trigger, link,
                 machine=None, scheduler=None, event_log_path=None, label="SYNTHETIC",
                 reopen=None, reopen_s=1.0, max_events=256, boot_wait_s=3.0):
        self.clock = clock
        self.phone, self.bearing, self.gate = phone, bearing, gate
        self.audio, self.trigger, self.link = audio, trigger, link
        self.machine = machine or StateMachine()
        self.scheduler = scheduler or HostScheduler()
        self.event_log_path = event_log_path
        self.label = label
        self.reopen, self.reopen_s = reopen, reopen_s
        self.last_reopen = None
        self.last = None
        self.trigger_events = deque(maxlen=max_events)
        self.errors = {}
        self.warner = RateLimitedWarn(clock, label=label)
        self.boot_wait_s = boot_wait_s
        self.boot_deadline = clock.now() + boot_wait_s  # waiting while set
        self.teleop = None  # opt in only; legacy runners never write drive tokens
        self.keyboard = None
        self.keyboard_lost = False
        self.keyboard_poll_t = clock.now()
        self.started_t = clock.now()
        self.confirm = None  # opt in only (--confirm-classifier)
        self.confirm_new = []  # console lines not yet printed by the CLI
        self._confirm_records = []  # written at the end of the tick
        self.holdoff_until = None
        self._holdoff_reported = False

    def halt_drive(self):
        if self.teleop is not None:
            self.teleop.latched = True
            self.teleop.action, self.teleop.key_t = "HALT", None
            try:
                self.link.send_drive("HALT")
            except BaseException:
                self.teleop.retry = True  # failed HALT must retry on the next tick
                raise

    def inputs(self, fired, failed=(), await_confirm=False):
        phone_ok = "phone" not in failed
        link_ok = "link_read" not in failed and "link_write" not in failed
        audio_ok = "audio" not in failed and "trigger" not in failed
        return Inputs(
            pose=self.phone.pose if phone_ok else None,
            health=self.phone.health if phone_ok else None,
            mega_rx=self.link.last_rx if link_ok else None,
            mega_reply=self.link.reply if link_ok else None,
            audio_rx=self.trigger.last_live_rx if audio_ok else None,
            trigger=fired and audio_ok,
            sonar=self.link.sonar if link_ok else None,
            bearing=self.bearing.latest if "bearing" not in failed else None,
            gate=self.gate.latest if "gate" not in failed else None,
            await_confirm=await_confirm)

    def _guard(self, name, failed, fn, *args):
        try:
            return fn(*args), True
        except Exception as e:  # counted, reported, and turned into HOLD
            self.errors[name] = self.errors.get(name, 0) + 1
            failed.add(name)
            self.warner.warn(name, "%r (%d so far); forcing HOLD" % (e, self.errors[name]))
            return None, False

    def _maybe_reopen(self, now):
        if self.reopen is None:
            return
        if self.last_reopen is not None and now - self.last_reopen < self.reopen_s:
            return
        self.last_reopen = now
        # Close first: with exclusive=True the old handle holds the lock, so
        # opening a second one on the same device node would fail.
        try:
            self.link.transport.close()
        except Exception:
            pass
        self.link.reset_reader()  # drop any partial line from the old port
        try:
            new = self.reopen()
        except Exception as e:
            self.errors["reopen"] = self.errors.get("reopen", 0) + 1
            self.warner.warn("reopen", "transport reopen failed: %r" % (e,))
            return
        self.link.transport = new
        self.boot_deadline = now + self.boot_wait_s
        self.scheduler.invalidate()

    def tick(self):
        failed = set()
        keys = ""
        key_rx = self.clock.now()
        if self.teleop is not None:
            if self.keyboard_lost:
                failed.add("keyboard")
            else:
                keys, ok = self._guard("keyboard", failed, self.keyboard.poll)
                key_rx = self.clock.now()
                if key_rx - self.keyboard_poll_t > .150 + 1e-9:  # DESIGN poll gap bound
                    if ok and keys:
                        self.warner.warn("keyboard_gap", ("resume refused: " if "r" in keys else "") +
                                         "keyboard batch discarded: poll gap exceeded 150 ms (DESIGN)")
                        keys = " "  # discard the whole batch, including resume
                    else:
                        self.teleop.key_t = None  # expire motion without latching an empty read
                self.keyboard_poll_t = key_rx
                if not ok:
                    self.keyboard_lost = True
                    keys = ""
        self._guard("phone", failed, self.phone.poll)
        self._guard("bearing", failed, self.bearing.poll)
        self._guard("gate", failed, self.gate.poll)
        fired = False
        trigger_t = None
        frames, ok = self._guard("audio", failed, self.audio.poll)
        quiet_event = False  # an event after HOLDOFF_QUIET_S without a persistent frame
        for rx, frame in (frames or ()) if ok else ():
            prev_above = self.trigger.last_above_rx
            ev, ok = self._guard("trigger", failed, self.trigger.process, frame, rx)
            if not ok:
                break
            if self.confirm is not None:
                self._guard("confirm", failed, self.confirm.feed, rx, frame)
            if ev is not None:
                fired = True
                trigger_t = ev.t
                if prev_above is None or ev.t - prev_above >= confirm_mod.HOLDOFF_QUIET_S - 1e-9:
                    quiet_event = True
                self.trigger_events.append(ev)
                if self.confirm is not None and self.confirm.pending:
                    self.confirm.counts["ignored_triggers"] += 1
        event_fired = fired
        still_on = False
        if not failed & {"audio", "trigger"}:
            # A sound that is still on counts too, so SEARCH recovers after a
            # fault without waiting for the trigger to re-arm.
            active, ok = self._guard("trigger", failed, self.trigger.active,
                                     self.clock.now())
            still_on = ok and active is True
            fired = fired or still_on
        msgs, _ = self._guard("link_read", failed, self.link.poll)
        now = self.clock.now()
        if (self.teleop is not None and self.boot_deadline is None
                and any(m.cause == "boot" for m in msgs or ())):
            # The Mega restarted mid run (brownout, reset button): its motors are off and
            # stay off until the operator resumes, like every other stop.
            if not self.teleop.latched:
                self.warner.warn("mega_boot", "the Mega restarted (boot reply): drive "
                                 "latched off; resume with r")
            keys = " "
        if self.boot_deadline is not None and (
                any(m.type == "decision" and m.cause == "boot" for m in msgs or ())
                or now >= self.boot_deadline - 1e-9):
            self.boot_deadline = None
        booting = self.boot_deadline is not None
        if (self.reopen is not None and not booting and "link_read" not in failed
                and self.link.last_rx is not None
                and now - self.link.last_rx > self.machine.cfg.mega_stale_s + 1e-9):
            # The Mega sent lines and then went silent with the port still open. If it reset
            # (brownout, reset button), the bytes this loop keeps writing hold the stock Mega
            # 2560 bootloader, the sketch never starts again and the motor pins float. Opening
            # the port again resets the board, and the boot wait keeps this side silent so the
            # bootloader can start the sketch. Checked before anything is written on this
            # tick, and only at the machine's own stale limit, where it holds anyway.
            self.warner.warn("mega_silent", "no line from the Mega for %.1f s: reopening the "
                             "port, which resets the Mega" % self.machine.cfg.mega_stale_s)
            self._maybe_reopen(now)
            booting = self.boot_deadline is not None
        released = None
        step_fired = fired
        if self.confirm is not None:
            res, ok = self._guard("confirm", failed, self.confirm.poll, now)
            if ok and res is not None:
                rel = (res.outcome == confirm_mod.NOT_CONFIRMED and not failed
                       and not booting and self.machine.state == "TRIGGERED")
                if rel:
                    # step still checks every input before accepting SEARCH.
                    self.machine.state = "SEARCH"
                    released = res
                    self.holdoff_until = now + confirm_mod.HOLDOFF_S
                    self._holdoff_reported = False
                self._report_confirm(now, res, rel)
            if released is not None:
                step_fired = False
            elif (self.holdoff_until is not None and now < self.holdoff_until - 1e-9
                  and (self.teleop is None or self.teleop.latched)
                  and step_fired and not quiet_event):
                # Only the SEARCH to TRIGGERED input is withheld; never while
                # teleop could be driving, and it never reaches HOLD logic.
                step_fired = False
                if self.machine.state == "SEARCH" and not self._holdoff_reported:
                    self._holdoff_reported = True
                    self._report_holdoff(now)
        resume_reason = None
        if self.teleop is not None and "r" in keys:
            above = self.trigger.last_above_rx
            if failed or booting:
                resume_reason = "component fault or waiting for Mega boot"
            elif " " in keys:
                resume_reason = "space in keyboard batch"
            elif not 0 <= now - key_rx < .3 - 1e-9:  # DESIGN key freshness
                resume_reason = "stale keyboard batch"
            elif self.machine.state == "HOLD":
                resume_reason = "controller is in HOLD"
            elif fired or now - (self.started_t if above is None else above) < 1.0 - 1e-9:
                resume_reason = "sound has not been quiet for 1.0 s (DESIGN)"
            else:
                # step still checks all input freshness before accepting SEARCH.
                self.machine.state = "SEARCH"
        if failed:
            out = self.machine.force_hold(
                now, ["component failed: " + ", ".join(sorted(failed))])
        elif booting:
            out = self.machine.force_hold(now, ["waiting for Mega boot reply"])
        else:
            out = self.machine.step(self.inputs(
                step_fired, failed, await_confirm=(self.confirm is not None
                                              and not self.confirm.confirmed)), now)
            if released is not None and out.state == "SEARCH":
                out = replace(out, reasons=out.reasons + (
                    "classifier not confirmed: %s" % released.reason,))
        if self.teleop is not None and "r" in keys:
            if resume_reason is None and (out.state != "SEARCH" or out.reasons):
                resume_reason = "; ".join(out.reasons) or out.state
            if resume_reason is not None:
                self.warner.warn("resume", "resume refused: " + resume_reason)
                keys = " "
            else:
                self.holdoff_until = None  # the operator resumed: a sound stops at once
        drive_token = None
        if self.teleop is not None:
            drive_token = self.teleop.update(out, keys, failed=bool(failed) or booting,
                                             key_rx=key_rx)
            if drive_token is not None and not booting:
                # Send while inputs/keys are fresh, before gate I/O can block.
                _, ok = self._guard("link_write", failed, self.link.send_drive, drive_token)
                if not ok:
                    self.teleop.retry = True
        for token in () if booting else self.scheduler.due(now, out.mega_cmd):
            _, ok = self._guard("link_write", failed, self.link.send, token)
            if not ok:
                break
        if "link_write" in failed and out.mega_cmd != "HOLD":
            out = self.machine.force_hold(now, ["component failed: link_write"])
            if not booting:
                self._guard("link_write", failed, self.link.send, "HOLD")
        if "link_write" in failed:
            self.scheduler.invalidate()
        if self.teleop is not None:
            if failed:
                out = self.machine.force_hold(now, ["component failed: " + ", ".join(sorted(failed))])
                if not booting:
                    self._guard("link_write", failed, self.halt_drive)
                self.scheduler.invalidate()
            out = replace(out, drive={"type": "drive", "action": self.teleop.action})
        if "link_read" in failed or "link_write" in failed:
            self._maybe_reopen(now)
        if self.last is None or (out.state, out.mega_cmd, out.drive) != (
                self.last.state, self.last.mega_cmd, self.last.drive):
            _, ok = self._guard("log", set(), self._log, now, out)
            if not ok and self.teleop is not None:
                out = self.machine.force_hold(now, ["component failed: log"])
                if not booting:
                    self._guard("link_write", failed, self.halt_drive)
                out = replace(out, drive={"type": "drive", "action": "HALT"})
        self.last = out
        if self.confirm is not None:
            # After the final out (a log failure HOLD cancels on this tick)
            # and after every serial write: a slow sink delays nothing here.
            self._sync_confirm(now, out, frames if frames else (), trigger_t)
            self._flush_confirm()
        return out

    def _sync_confirm(self, now, out, frames, trigger_t):
        """Start a window on entering TRIGGERED; cancel it on leaving."""
        c = self.confirm
        if out.state == "TRIGGERED" and c.state == confirm_mod.IDLE:
            t0 = trigger_t
            if t0 is None:  # a sound still on, no new event this tick
                t0 = self.trigger.last_above_rx if self.trigger.last_above_rx is not None else now
            c.start(t0, frames)
        elif out.state in ("SEARCH", "HOLD"):
            res = c.cancel(now, "machine left TRIGGERED for " + out.state)
            if res is not None:
                self._report_confirm(now, res, False)

    def _report_confirm(self, now, res, released):
        self.confirm_new.append(confirm_mod.format_result(self.label, now, res))
        self._confirm_records.append(
            confirm_mod.record(self.label, now, res, released, self.confirm.model))

    def _report_holdoff(self, now):
        self.confirm_new.append(
            "%s classifier HOLDOFF t=%.2f: a sound still on does not retrigger until "
            "t=%.2f (DESIGN %.1f s after a release); a new trigger event still does" % (
                self.label, now, self.holdoff_until, confirm_mod.HOLDOFF_S))
        self._confirm_records.append({"type": "classifier_holdoff", "label": self.label,
                                      "t_clock": now, "until": self.holdoff_until})

    def _flush_confirm(self):
        recs, self._confirm_records = self._confirm_records, []
        for rec in recs:
            self._guard("log", set(), self._write, rec)

    def _write(self, rec):
        if not self.event_log_path:
            return
        os.makedirs(os.path.dirname(self.event_log_path) or ".", exist_ok=True)
        with open(self.event_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def _log(self, now, out):
        if not self.event_log_path:
            return
        rec = {"type": "controller", "label": self.label, "t_clock": now,
               "state": out.state, "mega_cmd": out.mega_cmd, "drive": out.drive,
               "reasons": list(out.reasons)}
        os.makedirs(os.path.dirname(self.event_log_path) or ".", exist_ok=True)
        with open(self.event_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
