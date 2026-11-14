"""Controller state machine rules (pure, SYNTHETIC inputs)."""

import dataclasses
import unittest

import helpers
from helpers import bearing, fresh_inputs, gate
from controller.state_machine import (APPROACH, ARRIVED, HOLD, SEARCH,
                                      TRIGGERED, Config, SonarReading,
                                      Stamped, StateMachine)


def run_fresh(sm, t0, t1, dt=0.1, **kw):
    out = None
    t = t0
    while t <= t1 + 1e-9:
        out = sm.step(fresh_inputs(t, **kw), t)
        t = round(t + dt, 9)
    return out, t


def to_search(sm, t0=0.0):
    out, t = run_fresh(sm, t0, t0 + 2.0)
    assert out.state == SEARCH, out
    return t


def to_triggered(sm, t0=0.0):
    t = to_search(sm, t0)
    out = sm.step(fresh_inputs(t, trigger=True), t)
    assert out.state == TRIGGERED, out
    return t + 0.1


def to_approach(sm, t0=0.0, deg=30.0):
    t = to_triggered(sm, t0)
    out = sm.step(fresh_inputs(t, bearing_rec=bearing(deg, 0.9, t),
                               sonar_cm=300.0), t)
    assert out.state == APPROACH, out
    return t + 0.1


def to_arrived(sm, t0=0.0, decision="TREAT"):
    t = to_approach(sm, t0)
    out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t),
                               sonar_cm=40.0, gate_rec=gate(decision, t)), t)
    assert out.state == ARRIVED, out
    return t + 0.1, out


class TestHoldAndStartup(unittest.TestCase):
    def test_boot_hold(self):
        sm = StateMachine()
        self.assertEqual(sm.state, HOLD)
        out = sm.step(fresh_inputs(0.0), 0.0)
        self.assertEqual((out.state, out.mega_cmd, out.drive), (HOLD, "HOLD", None))

    def test_leave_hold_after_two_seconds_fresh(self):
        sm = StateMachine()
        out, _ = run_fresh(sm, 0.0, 1.9)
        self.assertEqual(out.state, HOLD)
        out = sm.step(fresh_inputs(2.0), 2.0)
        self.assertEqual(out.state, SEARCH)
        self.assertEqual(out.mega_cmd, "HOLD")

    def test_interruption_restarts_hold_timer(self):
        sm = StateMachine()
        run_fresh(sm, 0.0, 1.5)
        bad = dataclasses.replace(fresh_inputs(1.6), pose=None)
        self.assertEqual(sm.step(bad, 1.6).state, HOLD)
        out, _ = run_fresh(sm, 1.7, 3.6)
        self.assertEqual(out.state, HOLD)
        out = sm.step(fresh_inputs(3.7), 3.7)
        self.assertEqual(out.state, SEARCH)

    def test_hold_drive_stop_only_when_enabled(self):
        sm = StateMachine(Config(enable_drive=True))
        out = sm.step(fresh_inputs(0.0), 0.0)
        self.assertEqual(out.drive, {"type": "drive", "action": "stop"})


class TestCoreFaults(unittest.TestCase):
    def assert_hold(self, inputs, now, sm=None):
        sm = sm or StateMachine()
        t = to_search(sm)
        out = sm.step(inputs(t), t)
        self.assertEqual(out.state, HOLD, out.reasons)
        self.assertEqual(out.mega_cmd, "HOLD")
        self.assertTrue(out.reasons)
        return out

    def test_each_core_input_missing(self):
        for field in ("pose", "health", "mega_rx", "audio_rx"):
            self.assert_hold(
                lambda t, f=field: dataclasses.replace(fresh_inputs(t), **{f: None}),
                None)

    def test_each_core_input_stale(self):
        ages = {"pose": 0.51, "health": 2.01, "mega_rx": 2.01, "audio_rx": 1.01}
        for field, age in ages.items():
            def make(t, f=field, a=age):
                inp = fresh_inputs(t)
                cur = getattr(inp, f)
                if isinstance(cur, Stamped):
                    return dataclasses.replace(inp, **{f: Stamped(cur.value, t - a)})
                return dataclasses.replace(inp, **{f: t - a})
            self.assert_hold(make, None)

    def test_age_at_threshold_is_fresh(self):
        sm = StateMachine()
        t = to_search(sm)
        inp = dataclasses.replace(
            fresh_inputs(t), pose=Stamped(helpers.pose(1, 1.0), t - 0.5),
            audio_rx=t - 1.0, mega_rx=t - 2.0)
        self.assertEqual(sm.step(inp, t).state, SEARCH)

    def test_tracking_not_normal(self):
        for state in ("limited", "not_available"):
            self.assert_hold(lambda t, s=state: dataclasses.replace(
                fresh_inputs(t), pose=Stamped(helpers.pose(1, 1.0, tracking=s), t)),
                None)

    def test_recommendation_stop(self):
        self.assert_hold(lambda t: dataclasses.replace(
            fresh_inputs(t),
            health=Stamped(helpers.health(1, 1.0, recommendation="stop"), t)), None)

    def test_slow_is_not_hold(self):
        sm = StateMachine()
        t = to_search(sm)
        inp = dataclasses.replace(
            fresh_inputs(t),
            health=Stamped(helpers.health(1, 1.0, recommendation="slow"), t))
        self.assertEqual(sm.step(inp, t).state, SEARCH)

    def test_non_finite_and_malformed(self):
        def nan_pose(t):
            p = helpers.pose(1, 1.0)
            p["pos"] = [float("nan"), 0.0, 0.0]
            return dataclasses.replace(fresh_inputs(t), pose=Stamped(p, t))
        self.assert_hold(nan_pose, None)
        self.assert_hold(lambda t: dataclasses.replace(
            fresh_inputs(t), pose=Stamped("not a dict", t)), None)
        self.assert_hold(lambda t: dataclasses.replace(
            fresh_inputs(t), audio_rx=float("nan")), None)
        # Received in the future relative to the clock: invalid.
        self.assert_hold(lambda t: dataclasses.replace(
            fresh_inputs(t), mega_rx=t + 1.0), None)

    def test_clock_going_backwards(self):
        sm = StateMachine()
        t = to_search(sm)
        out = sm.step(fresh_inputs(t - 1.0), t - 1.0)
        self.assertEqual(out.state, HOLD)

    def test_reply_disagreement(self):
        sm = StateMachine()
        t = to_search(sm)
        # Mega says TREAT while the controller commands HOLD.
        out = sm.step(fresh_inputs(t, reply="TREAT"), t)
        self.assertEqual(out.state, SEARCH)
        out = sm.step(fresh_inputs(t + 0.5, reply="TREAT"), t + 0.5)
        self.assertEqual(out.state, SEARCH)
        out = sm.step(fresh_inputs(t + 0.6, reply="TREAT"), t + 0.6)
        self.assertEqual(out.state, HOLD)

    def test_no_reply_ever_keeps_hold(self):
        sm = StateMachine()
        out, _ = run_fresh(sm, 0.0, 6.0, reply=None)
        self.assertEqual(out.state, HOLD)


class TestMissionFlow(unittest.TestCase):
    def test_trigger_to_triggered(self):
        sm = StateMachine()
        to_triggered(sm)

    def test_triggered_without_bearing_stays(self):
        sm = StateMachine(Config(enable_drive=True))
        t = to_triggered(sm)
        out, _ = run_fresh(sm, t, t + 10.0)
        self.assertEqual(out.state, TRIGGERED)
        self.assertEqual(out.mega_cmd, "HOLD")
        self.assertEqual(out.drive["action"], "stop")

    def test_triggered_low_confidence_stays(self):
        sm = StateMachine()
        t = to_triggered(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(30.0, 0.59, t)), t)
        self.assertEqual(out.state, TRIGGERED)

    def test_triggered_stale_bearing_stays(self):
        sm = StateMachine()
        t = to_triggered(sm)
        inp = dataclasses.replace(fresh_inputs(t),
                                  bearing=Stamped(bearing(30.0, 0.9, t), t - 1.5))
        self.assertEqual(sm.step(inp, t).state, TRIGGERED)

    def test_approach_turns_toward_bearing_sign(self):
        cases = {30.0: "turn_right", -30.0: "turn_left", 5.0: "forward",
                 -5.0: "forward", 90.0: "turn_right", -90.0: "turn_left"}
        for deg, action in cases.items():
            sm = StateMachine(Config(enable_drive=True))
            t = to_triggered(sm)
            out = sm.step(fresh_inputs(t, bearing_rec=bearing(deg, 0.9, t),
                                       sonar_cm=300.0), t)
            self.assertEqual(out.state, APPROACH)
            self.assertEqual(out.drive, {"type": "drive", "action": action}, deg)
            self.assertEqual(out.mega_cmd, "HOLD")

    def test_drive_none_when_disabled(self):
        sm = StateMachine()
        t = to_approach(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t),
                                   sonar_cm=300.0), t)
        self.assertEqual(out.state, APPROACH)
        self.assertIsNone(out.drive)

    def test_approach_requires_bearing_and_sonar(self):
        for missing in ("bearing", "sonar"):
            sm = StateMachine()
            t = to_approach(sm)
            inp = fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t), sonar_cm=300.0)
            inp = dataclasses.replace(inp, **{missing: None})
            self.assertEqual(sm.step(inp, t).state, HOLD, missing)
        sm = StateMachine()
        t = to_approach(sm)
        inp = fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t), sonar_cm=300.0)
        inp = dataclasses.replace(
            inp, sonar=Stamped(SonarReading(300.0, True), t - 0.6))
        self.assertEqual(sm.step(inp, t).state, HOLD)

    def test_approach_low_confidence_back_to_triggered(self):
        sm = StateMachine(Config(enable_drive=True))
        t = to_approach(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(30.0, 0.3, t),
                                   sonar_cm=300.0), t)
        self.assertEqual(out.state, TRIGGERED)
        self.assertEqual(out.drive["action"], "stop")

    def test_sonar_no_echo_keeps_approach(self):
        sm = StateMachine()
        t = to_approach(sm)
        inp = fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t))
        inp = dataclasses.replace(inp, sonar=Stamped(SonarReading(None, False), t))
        self.assertEqual(sm.step(inp, t).state, APPROACH)

    def test_sonar_non_finite_holds(self):
        sm = StateMachine()
        t = to_approach(sm)
        inp = fresh_inputs(t, bearing_rec=bearing(30.0, 0.9, t))
        inp = dataclasses.replace(
            inp, sonar=Stamped(SonarReading(float("inf"), True), t))
        self.assertEqual(sm.step(inp, t).state, HOLD)

    def test_arrived_emits_gate_decision(self):
        for decision in ("TREAT", "HOLD", "STOP"):
            sm = StateMachine()
            _, out = to_arrived(sm, decision=decision)
            self.assertEqual(out.mega_cmd, decision)

    def test_arrive_threshold(self):
        sm = StateMachine()
        t = to_approach(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t),
                                   sonar_cm=50.1, gate_rec=gate("TREAT", t)), t)
        self.assertEqual(out.state, APPROACH)
        out = sm.step(fresh_inputs(t + 0.1, bearing_rec=bearing(5.0, 0.9, t + 0.1),
                                   sonar_cm=50.0, gate_rec=gate("TREAT", t + 0.1)),
                      t + 0.1)
        self.assertEqual(out.state, ARRIVED)

    def test_arrived_requires_gate(self):
        sm = StateMachine()
        t, _ = to_arrived(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t),
                                   sonar_cm=40.0), t)
        self.assertEqual((out.state, out.mega_cmd), (HOLD, "HOLD"))
        sm = StateMachine()
        t, _ = to_arrived(sm)
        inp = fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t), sonar_cm=40.0)
        inp = dataclasses.replace(inp, gate=Stamped(gate("TREAT", t), t - 1.1))
        self.assertEqual(sm.step(inp, t).state, HOLD)

    def test_arrived_bad_gate_decision_holds(self):
        sm = StateMachine()
        t, _ = to_arrived(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t),
                                   sonar_cm=40.0, gate_rec=gate("treat", t)), t)
        self.assertEqual(out.state, HOLD)

    def test_arrived_back_to_approach_when_far(self):
        sm = StateMachine()
        t, _ = to_arrived(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.9, t),
                                   sonar_cm=80.0, gate_rec=gate("TREAT", t)), t)
        self.assertEqual((out.state, out.mega_cmd), (APPROACH, "HOLD"))

    def test_treat_reply_lag_then_disagreement(self):
        sm = StateMachine()
        t, out = to_arrived(sm)
        self.assertEqual(out.mega_cmd, "TREAT")
        # Mega still reports HOLD: tolerated for 0.5 s, then HOLD.
        kw = dict(sonar_cm=40.0)
        out = sm.step(fresh_inputs(t + 0.4, bearing_rec=bearing(5.0, 0.9, t + 0.4),
                                   gate_rec=gate("TREAT", t + 0.4), **kw), t + 0.4)
        self.assertEqual(out.mega_cmd, "TREAT")
        out = sm.step(fresh_inputs(t + 0.7, bearing_rec=bearing(5.0, 0.9, t + 0.7),
                                   gate_rec=gate("TREAT", t + 0.7), **kw), t + 0.7)
        self.assertEqual((out.state, out.mega_cmd), (HOLD, "HOLD"))

    def test_treat_with_agreeing_reply_holds_steady(self):
        sm = StateMachine()
        t, out = to_arrived(sm)
        for i in range(20):
            now = t + 0.1 * i
            out = sm.step(fresh_inputs(now, bearing_rec=bearing(5.0, 0.9, now),
                                       sonar_cm=40.0, gate_rec=gate("TREAT", now),
                                       reply="TREAT"), now)
        self.assertEqual((out.state, out.mega_cmd), (ARRIVED, "TREAT"))


class TestConfigDefaults(unittest.TestCase):
    def test_defaults_match_vectors(self):
        import json
        from pathlib import Path
        v = json.loads((Path(__file__).resolve().parents[3]
                        / "docs/interfaces/serial_vectors.json").read_text())
        c = Config()
        st = v["staleness_s"]
        self.assertEqual(c.pose_stale_s, st["pose"])
        self.assertEqual(c.health_stale_s, st["health"])
        self.assertEqual(c.mega_stale_s, st["mega_any_line"])
        self.assertEqual(c.gate_stale_s, st["gate"])
        self.assertEqual(c.bearing_stale_s, st["bearing"])
        self.assertEqual(c.audio_stale_s, st["audio"])
        self.assertEqual(c.sonar_stale_s, st["sonar"])
        self.assertEqual(c.hold_exit_s, st["hold_exit_all_fresh"])
        self.assertEqual(c.reply_disagree_s,
                         v["limits"]["reply_disagree_max_ms"] / 1000.0)
        self.assertEqual(c.reply_fresh_s,
                         v["limits"]["reply_fresh_max_ms"] / 1000.0)
        self.assertEqual(c.reply_fresh_s, st["decision_reply_while_treat"])
        self.assertEqual(c.arrive_cm, 50.0)
        self.assertFalse(c.enable_drive)


class TestArrivedConfidence(unittest.TestCase):
    def test_low_confidence_in_arrived_drops_to_triggered(self):
        # Found by test_properties seed 251: TREAT with confidence 0.3.
        sm = StateMachine()
        t, _ = to_arrived(sm)
        out = sm.step(fresh_inputs(t, bearing_rec=bearing(5.0, 0.3, t),
                                   sonar_cm=40.0, gate_rec=gate("TREAT", t)), t)
        self.assertEqual((out.state, out.mega_cmd), (TRIGGERED, "HOLD"))


if __name__ == "__main__":
    unittest.main()
