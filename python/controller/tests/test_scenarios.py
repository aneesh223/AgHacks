"""End to end SYNTHETIC scenarios on SimWorld (FakeMega, fake phone,
scripted bearing and gate, synthetic audio, FakeClock)."""

import shutil
import tempfile
import unittest

from controller.fakes import FakeMega, SimWorld
from controller.state_machine import (APPROACH, ARRIVED, HOLD, SEARCH,
                                      TRIGGERED)

TICK = 0.05


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-scen-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def world(self, **kw):
        return SimWorld(self.dir, tick_s=TICK, **kw)

    def first(self, w, pred, after=0.0):
        for t, out in w.history:
            if t >= after - 1e-9 and pred(out):
                return t, out
        return None, None

    def never_treat(self, w, after=0.0):
        for t, out in w.history:
            if t >= after - 1e-9:
                self.assertNotEqual(out.mega_cmd, "TREAT", t)


class TestSoundToApproach(Base):
    def test_sound_then_bearing_then_approach_turn_right(self):
        w = self.world(enable_drive=True, sound_at=4.0, bearing_at=6.0,
                       bearing_deg=35.0)
        w.run_until(5.9)
        self.assertEqual(w.history[-1][1].state, TRIGGERED)
        t_trig, _ = self.first(w, lambda o: o.state == TRIGGERED)
        self.assertGreaterEqual(t_trig, 4.0)
        self.assertLess(t_trig, 4.5)
        w.run_until(6.3)
        t_app, out = self.first(w, lambda o: o.state == APPROACH)
        self.assertIsNotNone(t_app)
        self.assertGreaterEqual(t_app, 6.0 - 1e-6)  # FakeClock float sums
        self.assertEqual(out.drive, {"type": "drive", "action": "turn_right"})
        self.assertEqual(out.mega_cmd, "HOLD")

    def test_turn_left_for_negative_bearing(self):
        w = self.world(enable_drive=True, sound_at=4.0, bearing_at=6.0,
                       bearing_deg=-35.0)
        w.run_until(6.3)
        _, out = self.first(w, lambda o: o.state == APPROACH)
        self.assertEqual(out.drive["action"], "turn_left")

    def test_drive_none_when_disabled(self):
        w = self.world(enable_drive=False, sound_at=4.0, bearing_at=6.0,
                       bearing_deg=35.0)
        w.run_until(9.0)
        self.assertIsNotNone(self.first(w, lambda o: o.state == APPROACH)[0])
        self.assertTrue(all(out.drive is None for _, out in w.history))

    def test_full_run_arrives_and_treats(self):
        w = self.world(sound_at=4.0, bearing_at=5.0, bearing_deg=5.0)
        w.run_until(12.0)
        t_arr, out = self.first(w, lambda o: o.state == ARRIVED)
        self.assertIsNotNone(t_arr)
        self.assertEqual(out.mega_cmd, "TREAT")
        self.assertEqual(w.mega.state, "TREAT")
        self.never_treat_before(w, t_arr)

    def never_treat_before(self, w, t_end):
        for t, out in w.history:
            if t < t_end - 1e-9:
                self.assertNotEqual(out.mega_cmd, "TREAT", t)

    def test_gate_stop_shows_stop(self):
        w = self.world(sound_at=4.0, bearing_at=5.0, gate_decision="STOP")
        w.run_until(12.0)
        _, out = self.first(w, lambda o: o.state == ARRIVED)
        self.assertEqual(out.mega_cmd, "STOP")
        self.assertEqual(w.mega.state, "STOP")
        self.never_treat(w)

    def test_no_gate_never_treats(self):
        w = self.world(sound_at=4.0, bearing_at=5.0, gate_decision=None)
        w.run_until(15.0)
        self.never_treat(w)
        self.assertIsNone(self.first(w, lambda o: o.state == ARRIVED)[0])


class TestNoBearing(Base):
    def test_trigger_without_bearing_stays_triggered(self):
        w = self.world(enable_drive=True, sound_at=4.0, bearing_at=None)
        w.run_until(20.0)
        t_trig, _ = self.first(w, lambda o: o.state == TRIGGERED)
        self.assertIsNotNone(t_trig)
        for t, out in w.history:
            if t >= t_trig:
                self.assertEqual(out.state, TRIGGERED, t)
                self.assertEqual(out.mega_cmd, "HOLD")
                self.assertEqual(out.drive["action"], "stop")

    def test_low_confidence_bearing_stays_triggered(self):
        w = self.world(sound_at=4.0, bearing_at=5.0, bearing_conf=0.5)
        w.run_until(12.0)
        self.assertIsNone(self.first(w, lambda o: o.state == APPROACH)[0])
        self.assertEqual(w.history[-1][1].state, TRIGGERED)

    def test_no_sound_stays_search(self):
        w = self.world(sound_at=None, bearing_at=1.0)
        w.run_until(12.0)
        self.assertEqual(w.history[-1][1].state, SEARCH)


class TestSensorDeath(Base):
    def test_pose_dies_mid_approach_hold_within_threshold(self):
        die = 6.0
        w = self.world(sound_at=4.0, bearing_at=5.0, pose_die_at=die,
                       approach_cm_s=10.0)
        w.run_until(10.0)
        self.assertEqual(self.first(w, lambda o: o.state == APPROACH)[1].state,
                         APPROACH)
        t_hold, out = self.first(w, lambda o: o.state == HOLD, after=die)
        self.assertIsNotNone(t_hold)
        # Last pose at die - 0.1 s; stale after 0.5 s; one tick of slack.
        self.assertLessEqual(t_hold - die, 0.5 + TICK + 1e-6)
        self.assertTrue(any("pose" in r for r in out.reasons), out.reasons)
        for t, o in w.history:
            if t >= t_hold:
                self.assertEqual(o.state, HOLD)
        self.never_treat(w, after=die)

    def test_audio_stops_hold_within_threshold(self):
        stop = 3.0
        w = self.world(sound_at=None, audio_stop_at=stop)
        w.run_until(6.0)
        t_hold, out = self.first(w, lambda o: o.state == HOLD, after=stop)
        self.assertLessEqual(t_hold - stop, 1.0 + TICK + 1e-6)
        self.assertTrue(any("audio" in r for r in out.reasons))

    def test_tracking_limited_and_recommendation_stop(self):
        w = self.world(sound_at=None)
        w.phone.tracking = lambda t: "limited" if 4.0 <= t < 5.0 else "normal"
        w.run_until(10.0)
        t_hold, _ = self.first(w, lambda o: o.state == HOLD, after=4.0)
        self.assertLessEqual(t_hold - 4.0, 0.1 + TICK + 1e-6)
        # Leaves HOLD only 2.0 s after inputs are good again.
        t_back, _ = self.first(w, lambda o: o.state == SEARCH, after=t_hold)
        self.assertGreaterEqual(t_back - 5.0, 2.0 - TICK - 1e-6)
        w2 = self.world(sound_at=None)
        w2.phone.recommendation = lambda t: "stop" if t >= 4.0 else "go"
        w2.run_until(8.0)
        t_hold, out = self.first(w2, lambda o: o.state == HOLD, after=4.0)
        self.assertLessEqual(t_hold - 4.0, 1.0 + TICK + 1e-6)
        self.assertEqual(w2.history[-1][1].state, HOLD)


class TestMegaSilent(Base):
    def test_cable_pulled_while_treating(self):
        cut = 9.0
        w = self.world(sound_at=4.0, bearing_at=5.0, cut_mega_at=cut)
        w.run_until(cut - TICK)
        self.assertEqual(w.history[-1][1].mega_cmd, "TREAT")
        self.assertEqual(w.mega.state, "TREAT")
        w.run_until(cut + 3.0)
        # FakeMega watchdog: HOLD about 1.0 s after the last line it got.
        trips = [r for r in w.mega.replies if r[2] == "watchdog"]
        self.assertEqual(len(trips), 1)
        self.assertLessEqual(trips[0][0] - cut, 1.0 + TICK + 1e-6)
        self.assertEqual(w.mega.state, "HOLD")
        # Controller: Mega lines stale after 2.0 s, so HOLD by then.
        t_hold, out = self.first(w, lambda o: o.state == HOLD, after=cut)
        self.assertLessEqual(t_hold - cut, 2.0 + 2 * TICK + 1e-6)
        # Sonar (0.5 s) goes stale before the Mega link (2.0 s) does.
        self.assertTrue(any("sonar" in r or "mega" in r for r in out.reasons),
                        out.reasons)
        for t, o in w.history:
            if t >= t_hold:
                self.assertEqual(o.state, HOLD, t)
        later = [o for t, o in w.history if t >= cut + 2.0 + 2 * TICK]
        self.assertTrue(any("mega link stale" in r for r in later[-1].reasons))

    def test_mega_ignoring_treat_means_hold(self):
        class IgnoresTreat(FakeMega):
            def _accept(self, token):
                if token == "TREAT":
                    token = "HOLD"
                return super()._accept(token)

        w = self.world(sound_at=4.0, bearing_at=5.0, mega_cls=IgnoresTreat)
        w.run_until(14.0)
        t_treat, _ = self.first(w, lambda o: o.mega_cmd == "TREAT")
        self.assertIsNotNone(t_treat)
        t_hold, out = self.first(w, lambda o: o.state == HOLD, after=t_treat)
        self.assertLessEqual(t_hold - t_treat, 0.5 + 2 * TICK + 1e-6)
        self.assertTrue(any("disagrees" in r for r in out.reasons), out.reasons)
        self.assertNotEqual(w.mega.state, "TREAT")


if __name__ == "__main__":
    unittest.main()
