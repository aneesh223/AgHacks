"""Phone file tail and scripted feeds (SYNTHETIC records)."""

import json
import os
import shutil
import tempfile
import unittest

import helpers
from controller.clock import FakeClock
from controller.feeds import (MAX_RECORD_BYTES, JsonlFileFeed, PhoneFileFeed,
                              ScriptedBearingFeed, ScriptedGateFeed,
                              ScriptedPhoneFeed, validate_bearing,
                              validate_gate, validate_health, validate_pose)

RUN = helpers.RUN_ID


class TempDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-feed-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.clock = FakeClock(100.0)
        self.path = os.path.join(self.dir, RUN + ".jsonl")

    def write(self, *lines, raw=False):
        with open(self.path, "a", encoding="utf-8") as f:
            for line in lines:
                f.write(line if raw else json.dumps(line) + "\n")


class TestValidators(unittest.TestCase):
    def test_pose_and_health(self):
        self.assertTrue(validate_pose(helpers.pose(1, 1.0)))
        self.assertTrue(validate_health(helpers.health(1, 1.0)))
        for mutate in (lambda p: p.update(pos=[0, 0]),
                       lambda p: p.update(pos=[0, float("nan"), 0]),
                       lambda p: p.update(quat=[0, 0, 0, "1"]),
                       lambda p: p.update(euler=None),
                       lambda p: p.update(tracking_state="great"),
                       lambda p: p.update(seq=True),
                       lambda p: p.update(seq=-1),
                       lambda p: p.update(t_mono=float("inf")),
                       lambda p: p.pop("run_id")):
            p = helpers.pose(1, 1.0)
            mutate(p)
            self.assertFalse(validate_pose(p), p)
        for mutate in (lambda h: h.update(sigma_m=float("nan")),
                       lambda h: h.update(sigma_m=-1.0),
                       lambda h: h.update(recommendation="maybe"),
                       lambda h: h.update(gps={"state": "fine", "score": 1.0}),
                       lambda h: h.update(vio=[1]),
                       lambda h: h.update(quarantined="gps"),
                       lambda h: h.update(quarantined=[1])):
            h = helpers.health(1, 1.0)
            mutate(h)
            self.assertFalse(validate_health(h), h)
        self.assertFalse(validate_pose([1]))
        self.assertFalse(validate_health(None))

    def test_bearing_and_gate(self):
        self.assertTrue(validate_bearing(helpers.bearing(-90.0, 0.0, 1.0)))
        self.assertTrue(validate_bearing(helpers.bearing(90, 1, 1.0)))
        for b in (helpers.bearing(91.0, 0.5, 1.0), helpers.bearing(0.0, 1.2, 1.0),
                  helpers.bearing(float("nan"), 0.5, 1.0),
                  helpers.bearing(0.0, 0.5, None), {"type": "bearing"},
                  helpers.bearing(True, 0.5, 1.0), "x"):
            self.assertFalse(validate_bearing(b), b)
        self.assertTrue(validate_gate(helpers.gate("STOP", 1.0)))
        for g in (helpers.gate("GO", 1.0), helpers.gate("TREAT", 1.0, err95=-1.0),
                  helpers.gate("TREAT", 1.0, err95=float("inf")),
                  helpers.gate("TREAT", float("nan"))):
            self.assertFalse(validate_gate(g), g)


class TestPhoneFileFeed(TempDir):
    def test_tails_new_records_and_stamps_laptop_time(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        feed.poll()
        self.assertIsNone(feed.pose)
        self.write(helpers.pose(1, 5.0), helpers.health(2, 5.0))
        self.clock.advance(0.2)
        feed.poll()
        self.assertEqual(feed.pose.rx, 100.2)
        self.assertEqual(feed.pose.value["seq"], 1)
        self.assertEqual(feed.health.value["seq"], 2)

    def test_listen_result_event_is_ignored(self):
        # The phone streams Listen results as event records into the same file. The tail must
        # skip them: inputs stay valid and nothing counts as bad, so they cannot force HOLD.
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        feed.poll()
        self.write(helpers.pose(1, 5.0), helpers.health(2, 5.0))
        feed.poll()
        event = {"t": 1700000005.0, "t_mono": 5.1, "seq": 3, "type": "event", "run_id": RUN,
                 "name": "listen_result",
                 "message": "class=Cricket; percent=99; reason=none; model=pest-sound-m3; "
                            "source=file; not field validated"}
        self.write(event)
        self.clock.advance(0.1)
        feed.poll()
        self.assertIsNotNone(feed.pose)
        self.assertIsNotNone(feed.health)
        self.assertEqual(feed.pose.value["seq"], 1)
        self.assertEqual(feed.health.value["seq"], 2)
        self.assertEqual((feed.bad, feed.order_violations, feed.refused), (0, 0, 0))

    def test_existing_history_skipped(self):
        self.write(helpers.pose(1, 5.0))
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        feed.poll()
        self.assertIsNone(feed.pose)
        self.write(helpers.pose(2, 5.1))
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 2)

    def test_partial_line_waits_for_newline(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        line = json.dumps(helpers.pose(1, 5.0))
        self.write(line[:20], raw=True)
        feed.poll()
        self.assertIsNone(feed.pose)
        self.write(line[20:] + "\n", raw=True)
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 1)

    def test_bad_records_count_as_missing(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        self.write("{not json\n", "[1]\n", "5\n",
                   '{"type":"pose","t_mono":NaN}\n', raw=True)
        self.write(helpers.pose(1, 5.0, run_id="other-run"))
        feed.poll()
        self.assertIsNone(feed.pose)
        self.assertGreaterEqual(feed.bad, 5)

    def test_oversize_record_rejected(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        big = helpers.pose(1, 5.0)
        big["pad"] = "x" * (MAX_RECORD_BYTES + 10)
        self.write(big, helpers.pose(2, 5.1))
        feed.poll()
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 2)
        self.assertGreaterEqual(feed.bad, 1)

    def test_non_increasing_seq_invalidates(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        self.write(helpers.pose(5, 5.0))
        feed.poll()
        self.assertIsNotNone(feed.pose)
        self.write(helpers.pose(5, 5.1))
        feed.poll()
        self.assertIsNone(feed.pose)
        self.assertEqual(feed.order_violations, 1)
        # An old record never refreshes the feed.
        self.write(helpers.pose(4, 5.2))
        feed.poll()
        self.assertIsNone(feed.pose)
        self.write(helpers.pose(6, 5.3))
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 6)

    def test_non_increasing_t_mono_invalidates(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        self.write(helpers.health(1, 5.0), helpers.health(2, 5.0))
        feed.poll()
        self.assertIsNone(feed.health)

    def test_bounded_read_per_poll(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN, max_read_bytes=4096)
        self.write(*[helpers.pose(i, 5.0 + i) for i in range(1, 200)])
        feed.poll()
        first = feed.pose.value["seq"]
        self.assertLess(first, 199)
        for _ in range(100):
            feed.poll()
        self.assertEqual(feed.pose.value["seq"], 199)

    def test_truncated_file_restarts(self):
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        self.write(helpers.pose(1, 5.0), helpers.pose(2, 5.1))
        feed.poll()
        os.truncate(self.path, 0)
        feed.poll()
        self.write(helpers.pose(3, 5.2))
        feed.poll()
        self.assertEqual(feed.pose.value["seq"], 3)

    def test_unsafe_run_ids_refused(self):
        for bad in ("../x", "a/b", "", ".hidden", "x" * 200, None, "a\x00b"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                PhoneFileFeed(self.clock, self.dir, bad)

    def test_symlink_refused(self):
        outside = tempfile.mkdtemp(prefix="controller-outside-")
        self.addCleanup(shutil.rmtree, outside, True)
        target = os.path.join(outside, "secret.jsonl")
        with open(target, "w") as f:
            f.write(json.dumps(helpers.pose(1, 5.0)) + "\n")
        os.symlink(target, self.path)
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        with open(target, "a") as f:
            f.write(json.dumps(helpers.pose(2, 5.1)) + "\n")
        feed.poll()
        self.assertIsNone(feed.pose)
        self.assertGreaterEqual(feed.refused, 1)

    def test_directory_at_path_refused(self):
        os.mkdir(self.path)
        feed = PhoneFileFeed(self.clock, self.dir, RUN)
        feed.poll()
        self.assertIsNone(feed.pose)


class TestScriptedFeeds(unittest.TestCase):
    def test_scripted_phone_schedule(self):
        clock = FakeClock(0.0)
        feed = ScriptedPhoneFeed(clock, RUN, [(0.5, helpers.pose(1, 1.0)),
                                              (1.0, helpers.health(2, 1.0))])
        feed.poll()
        self.assertIsNone(feed.pose)
        clock.advance(0.6)
        feed.poll()
        self.assertEqual(feed.pose.rx, 0.6)
        self.assertIsNone(feed.health)
        feed.push(helpers.pose(3, 1.5))
        self.assertEqual(feed.pose.value["seq"], 3)
        feed.push(helpers.pose(3, 1.6))
        self.assertIsNone(feed.pose)

    def test_scripted_bearing_and_gate(self):
        clock = FakeClock(0.0)
        b = ScriptedBearingFeed(clock, [(1.0, helpers.bearing(20.0, 0.8, 10.0)),
                                        (2.0, helpers.bearing(25.0, 0.8, 10.0))])
        clock.advance(1.0)
        b.poll()
        self.assertEqual(b.latest.value["bearing_deg"], 20.0)
        clock.advance(1.0)
        b.poll()
        self.assertIsNone(b.latest)  # non-increasing source t
        g = ScriptedGateFeed(clock)
        self.assertFalse(g.push(helpers.gate("GO", 1.0)))
        self.assertTrue(g.push(helpers.gate("TREAT", 1.0)))
        self.assertEqual(g.latest.rx, 2.0)


class TestJsonlFileFeed(TempDir):
    def test_bearing_file(self):
        path = os.path.join(self.dir, "bearing.jsonl")
        feed = JsonlFileFeed(self.clock, path, validate_bearing)
        with open(path, "a") as f:
            f.write(json.dumps(helpers.bearing(10.0, 0.7, 1.0)) + "\n")
        feed.poll()
        self.assertEqual(feed.latest.value["bearing_deg"], 10.0)


if __name__ == "__main__":
    unittest.main()
