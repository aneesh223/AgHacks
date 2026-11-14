"""Host send schedule, the SYNTHETIC SimWorld, and the run.py CLI."""

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from controller import protocol
from controller.fakes import SimWorld
from controller.runner import HostScheduler
from controller.state_machine import HOLD, SEARCH


class TestScheduler(unittest.TestCase):
    def test_ping_every_250ms_and_repeat_every_1s(self):
        s = HostScheduler()
        sent = []
        t = 0.0
        for i in range(201):
            t = i * 0.01
            for tok in s.due(t, "HOLD"):
                sent.append((round(t, 2), tok))
        pings = [x for x in sent if x[1] == "PING"]
        holds = [x for x in sent if x[1] == "HOLD"]
        self.assertEqual([p[0] for p in pings], [0.0, 0.25, 0.5, 0.75, 1.0, 1.25,
                                                 1.5, 1.75, 2.0])
        self.assertEqual([h[0] for h in holds], [0.0, 1.0, 2.0])

    def test_decision_sent_on_change(self):
        s = HostScheduler()
        s.due(0.0, "HOLD")
        self.assertIn("TREAT", s.due(0.1, "TREAT"))
        self.assertNotIn("TREAT", s.due(0.2, "TREAT"))
        self.assertIn("STOP", s.due(0.3, "STOP"))
        self.assertIn("STOP", s.due(1.3, "STOP"))

    def test_refuses_non_decisions(self):
        s = HostScheduler()
        with self.assertRaises(protocol.ProtocolError):
            s.due(0.0, "PING")
        with self.assertRaises(protocol.ProtocolError):
            s.due(0.0, "GO")


class TestSimWorld(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-sim-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_reaches_search_and_writes_only_grammar(self):
        w = SimWorld(self.dir, seed=3)
        out = w.run_until(1.5)
        self.assertEqual(out.state, HOLD)
        out = w.run_until(3.0)
        self.assertEqual(out.state, SEARCH)
        self.assertTrue(w.transport.written)
        for data in w.transport.written:
            self.assertEqual(protocol.parse_host_line(data), data[:-1].decode())


class TestRunCli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="controller-cli-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def call(self, argv):
        import run
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = run.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_refuses_live_without_port(self):
        code, _, err = self.call(["--run-id", "x", "--log-dir", self.dir])
        self.assertEqual(code, 2)
        self.assertIn("--port", err)
        self.assertIn("--simulate", err)

    def test_live_needs_run_id(self):
        code, _, err = self.call(["--port", "/dev/null-x", "--log-dir", self.dir])
        self.assertEqual(code, 2)
        self.assertIn("--run-id", err)

    def test_live_status_line_follows_the_hold_reason(self):
        # First live run against a real phone run file (Sat Nov 14): the screen kept showing
        # "waiting for Mega boot reply" after the hold reason had changed to stale phone data.
        import run
        from controller.state_machine import Output
        boot = Output("HOLD", "HOLD", None, ("waiting for Mega boot reply",))
        stale = Output("HOLD", "HOLD", None, ("pose stale", "health stale"))
        self.assertNotEqual(run.live_status_key(boot), run.live_status_key(stale))
        self.assertEqual(run.live_status_key(stale),
                         run.live_status_key(Output("HOLD", "HOLD", None, ["pose stale", "health stale"])))
        self.assertNotEqual(run.live_status_key(stale),
                            run.live_status_key(Output("SEARCH", "HOLD", None, ("pose stale", "health stale"))))

    def test_simulate_labels_every_line(self):
        code, out, _ = self.call(["--simulate", "--seconds", "12",
                                  "--log-dir", self.dir])
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertTrue(lines)
        self.assertTrue(all(l.startswith("SYNTHETIC") for l in lines), lines)
        text = out
        for state in ("SEARCH", "TRIGGERED", "APPROACH", "ARRIVED"):
            self.assertIn("state=" + state, text)

    def test_enable_drive_warns(self):
        code, out, err = self.call(["--simulate", "--seconds", "1",
                                    "--enable-drive", "--log-dir", self.dir])
        self.assertEqual(code, 0)
        self.assertIn("NO MOTOR BASE EXISTS", err)


if __name__ == "__main__":
    unittest.main()
