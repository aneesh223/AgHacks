"""DEMO gate adapter: calls pocketnav decide_gate with GateConfig() defaults."""

import unittest

import helpers
from controller import gate_adapter
from controller.clock import FakeClock
from controller.feeds import ScriptedPhoneFeed, validate_gate


class TestDemoGate(unittest.TestCase):
    def test_matches_decide_gate(self):
        from pocketnav.gate import GateConfig, decide_gate, err95_m
        for sigma in (0.1, 1.0, 2.0, 2.04, 2.05, 10.0):
            h = helpers.health(1, 1.0, sigma=sigma)
            msg = gate_adapter.demo_gate_message(h, "T1", 5.0)
            exp = decide_gate(err95_m(sigma), 0, 0, None, GateConfig())
            self.assertEqual((msg["decision"], msg["reason"]), exp)
            self.assertEqual(msg["label"], "DEMO")
            self.assertTrue(validate_gate(msg))

    def test_quarantine_rules(self):
        msg = gate_adapter.demo_gate_message(
            helpers.health(1, 1.0, quarantined=("gps",)), "T1", 5.0)
        self.assertEqual(msg["decision"], "HOLD")
        msg = gate_adapter.demo_gate_message(
            helpers.health(1, 1.0, quarantined=("gps", "vio")), "T1", 5.0)
        self.assertEqual(msg["decision"], "STOP")
        msg = gate_adapter.demo_gate_message(
            helpers.health(1, 1.0, quarantined=("gps", "gps")), "T1", 5.0)
        self.assertEqual(msg["decision"], "HOLD")

    def test_uses_frozen_defaults(self):
        from pocketnav.gate import GateConfig
        self.assertEqual(gate_adapter.GATE_CONFIG, GateConfig())

    def test_demo_feed_only_from_fresh_health(self):
        clock = FakeClock(0.0)
        phone = ScriptedPhoneFeed(clock, helpers.RUN_ID)
        feed = gate_adapter.DemoGateFeed(clock, phone, target_id="T1")
        feed.poll()
        self.assertIsNone(feed.latest)
        phone.push(helpers.health(1, 1.0, sigma=0.5))
        feed.poll()
        self.assertEqual(feed.latest.value["decision"], "TREAT")
        clock.advance(2.5)
        feed.poll()
        self.assertIsNone(feed.latest)


if __name__ == "__main__":
    unittest.main()
