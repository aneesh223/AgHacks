"""Shared vectors and timed scenarios against FakeMega (SYNTHETIC).

The test body is contract.run_all(harness, vectors). contract_check.py
calls the same function with a SerialTransport and MonotonicClock, so the
checks that pass here are the checks a real Mega must pass.
"""

import json
import unittest
from pathlib import Path

from controller import contract
from controller.clock import FakeClock
from controller.fakes import FakeMega
from controller.serial_link import FakeTransport

REPO = Path(__file__).resolve().parents[3]
VECTORS = json.loads((REPO / "docs/interfaces/serial_vectors.json")
                     .read_text(encoding="utf-8"))


def fake_harness(mega_cls=FakeMega):
    clock = FakeClock(0.0)

    def open_transport():
        return FakeTransport(mega_cls(clock, distance_cm=lambda t: 120.0))

    return contract.Harness(open_transport, clock, clock.advance)


class TestContractAgainstFake(unittest.TestCase):
    def test_all_vectors_and_scenarios_pass(self):
        results = contract.run_all(fake_harness(), VECTORS)
        failed = [r for r in results if not r.ok]
        self.assertEqual(failed, [], "\n".join(str(r) for r in failed))
        names = {r.name for r in results}
        for s in VECTORS["timed_scenarios"]:
            self.assertIn("scenario:" + s["name"], names)
        for c in VECTORS["host_to_mega_invalid"]:
            self.assertIn("host_invalid:" + c["name"], names)
        for c in VECTORS["mega_to_host_invalid"]:
            self.assertIn("mega_invalid:" + c["name"], names)
        self.assertIn("stream:all_lines_parse", names)

    def test_each_scenario_individually(self):
        for s in VECTORS["timed_scenarios"]:
            r = contract.run_scenario(fake_harness(), s)
            self.assertTrue(r.ok, str(r))


class PingRaises(FakeMega):
    """Broken on purpose: PING re-enters TREAT after a watchdog."""

    def _accept(self, token):
        if token == "PING" and self.state == "HOLD" and self.tripped_from == "TREAT":
            self.state = "TREAT"
        return super()._accept(token)


class NoWatchdog(FakeMega):
    def _watchdog(self, now):
        return


class NoBootReply(FakeMega):
    def _boot(self):
        self.state = "HOLD"


class TrimsSpaces(FakeMega):
    def _match(self, content):
        return super()._match(content.strip())


class TestContractCatchesBrokenMegas(unittest.TestCase):
    def assert_fails(self, cls, scenario_or_prefix):
        results = contract.run_all(fake_harness(cls), VECTORS)
        failed = {r.name for r in results if not r.ok}
        self.assertTrue(any(n.startswith(scenario_or_prefix) for n in failed),
                        (cls.__name__, failed))

    def test_ping_raising_state_is_caught(self):
        self.assert_fails(PingRaises, "scenario:treat_after_watchdog")

    def test_missing_watchdog_is_caught(self):
        self.assert_fails(NoWatchdog, "scenario:watchdog_trip")

    def test_missing_boot_reply_is_caught(self):
        self.assert_fails(NoBootReply, "scenario:boot")

    def test_space_trimming_is_caught(self):
        self.assert_fails(TrimsSpaces, "host_invalid:trailing_spaces")


if __name__ == "__main__":
    unittest.main()
