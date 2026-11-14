"""Trust-boundary tests for receiver.py. Stdlib only.

Runs the real receiver server on localhost with its output directory
inside a fresh temporary folder, sends hostile and valid WebSocket
messages, and checks the files on disk. Nothing may be created outside
<tmp>/out, a rejected input may not stop the server, and a following
valid connection must still be written.

Run from apps/ios:
    ../../.venv/bin/python -m unittest test_receiver_trust -v
"""

import base64
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest

import receiver

# Limit the receiver must enforce; the fallback lets the red run show
# behavior instead of an AttributeError.
LIMIT = getattr(receiver, "MAX_MESSAGE_BYTES", 1024 * 1024)
# RunIdentity.makeRunID format: UTC stamp plus a UUID.
PHONE_RUN_ID = "pocketnav-20261113T230700Z-6F9619FF-8B86-4D11-B42D-00C04FC964FF"


def envelope(run_id, seq=0, rtype="event", **extra):
    rec = {"t": 1793000000.0, "t_mono": 12345.0, "seq": seq,
           "type": rtype, "run_id": run_id}
    rec.update(extra)
    return rec


def connect(port):
    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    key = base64.b64encode(b"trust-test-key-1").decode()
    sock.sendall(("GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\n"
                  "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
                  "Sec-WebSocket-Version: 13\r\n\r\n" % key).encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(4096)
        if not chunk:
            break
        resp += chunk
    assert b" 101 " in resp, resp[:200]
    return sock


def frame_header(length, opcode=0x1, fin=True):
    b0 = (0x80 if fin else 0) | opcode
    if length < 126:
        return bytes([b0, 0x80 | length])
    if length < 65536:
        return bytes([b0, 0x80 | 126]) + length.to_bytes(2, "big")
    return bytes([b0, 0x80 | 127]) + length.to_bytes(8, "big")


def frame(payload, opcode=0x1, fin=True):
    mask = b"\x01\x02\x03\x04"
    body = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return frame_header(len(payload), opcode, fin) + mask + body


def closed_by_server(sock, wait=3.0):
    """True if the server closes the connection within `wait` seconds."""
    sock.settimeout(wait)
    try:
        while True:
            data = sock.recv(65536)
            if not data:
                return True
            if data[0] & 0x0F == 0x8:  # close frame
                return True
    except socket.timeout:
        return False
    except OSError:
        return True


class ReceiverTrustTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="receiver-trust-")
        self.outdir = os.path.join(self.tmp, "out")
        self.writer = receiver.RunWriter(self.outdir)
        self.server = receiver.PocketNavServer(("127.0.0.1", 0), self.writer, quiet=True)
        self.port = self.server.server_address[1]
        # socketserver reports an exception that escaped a worker
        # thread through handle_error; record it so a crash fails.
        self.worker_errors = []
        self.server.handle_error = (
            lambda request, addr: self.worker_errors.append(repr(sys.exc_info()[1])))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.canary_seq = 0

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.writer.close_all()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers --

    def send_records(self, records):
        sock = connect(self.port)
        try:
            for rec in records:
                data = rec if isinstance(rec, bytes) else json.dumps(rec).encode()
                sock.sendall(frame(data))
            sock.sendall(frame(b"", opcode=0x8))
            closed_by_server(sock, wait=2.0)
        finally:
            sock.close()

    def read_run(self, run_id, want_count, wait=2.0):
        path = os.path.join(self.outdir, run_id + ".jsonl")
        deadline = time.time() + wait
        lines = []
        while time.time() < deadline:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as fh:
                    lines = [json.loads(x) for x in fh if x.strip()]
                if len(lines) >= want_count:
                    break
            time.sleep(0.05)
        return lines

    def assert_contained(self):
        """Nothing outside <tmp>/out, only safe names inside it, and no
        worker thread died on an exception."""
        self.assertEqual(self.worker_errors, [], "worker thread crashed")
        self.assertEqual(sorted(os.listdir(self.tmp)), ["out"])
        for name in os.listdir(self.outdir):
            self.assertTrue(name.endswith(".jsonl"), name)
            self.assertEqual(os.path.basename(name), name)

    def assert_server_alive(self):
        """A fresh valid connection still gets written."""
        self.canary_seq += 1
        rec = envelope(PHONE_RUN_ID, seq=1000 + self.canary_seq, name="canary")
        self.send_records([rec])
        seqs = [r["seq"] for r in self.read_run(PHONE_RUN_ID, 1)]
        self.assertIn(rec["seq"], seqs, "valid connection after rejection was not written")

    def assert_dropped(self, records):
        # One connection per record, so a worker crash on one input
        # cannot hide what the receiver does with the next.
        for rec in records:
            self.send_records([rec])
        time.sleep(0.3)
        self.assert_contained()
        self.assertEqual(os.listdir(self.outdir), [],
                         "rejected input created a file: %s" % os.listdir(self.outdir))
        self.assert_server_alive()
        self.assert_contained()

    # -- cases --

    def test_normal_phone_run_id_written(self):
        recs = [envelope(PHONE_RUN_ID, seq=i) for i in range(3)]
        self.send_records(recs)
        self.assertEqual([r["seq"] for r in self.read_run(PHONE_RUN_ID, 3)], [0, 1, 2])
        self.assert_contained()

    def test_listen_result_event_written_and_summarized(self):
        msg = ("class=Cricket; percent=99; reason=none; model=pest-sound-m3; "
               "source=file; not field validated")
        rec = envelope(PHONE_RUN_ID, seq=5, name="listen_result", message=msg)
        self.send_records([rec])
        lines = self.read_run(PHONE_RUN_ID, 1)
        self.assertEqual([(r["name"], r["message"]) for r in lines], [("listen_result", msg)])
        self.assertEqual(receiver.summarize(rec), "LISTEN RESULT " + msg)
        self.assert_contained()

    def test_absolute_run_id_rejected(self):
        self.assert_dropped([envelope(os.path.join(self.tmp, "abs-escape"))])

    def test_traversal_run_id_rejected(self):
        self.assert_dropped([envelope("../trav-escape"),
                             envelope("sub/../../trav2"),
                             envelope("..")])

    def test_invalid_or_oversized_run_id_rejected(self):
        self.assert_dropped([envelope(123), envelope(["x"]), envelope({"a": 1}),
                             envelope(True), envelope(""), envelope("a/b"),
                             envelope("bad\x00name"), envelope("x" * 200),
                             envelope(".hidden"), envelope("con\\sole")])

    def test_non_dict_and_invalid_json_rejected(self):
        self.assert_dropped([b"[1, 2, 3]", b"\"text\"", b"null", b"42",
                             b"{not json", b"\xff\xfe"])

    def test_invalid_record_type_rejected(self):
        self.assert_dropped([envelope(PHONE_RUN_ID, rtype=123),
                             envelope(PHONE_RUN_ID, rtype=None),
                             envelope(PHONE_RUN_ID, rtype="../x"),
                             envelope(PHONE_RUN_ID, rtype="bogus"),
                             envelope(PHONE_RUN_ID, rtype=["uwb"]),
                             envelope(PHONE_RUN_ID, rtype="uwb", peer_id="anchor",
                                      distance_m=None, quality=["high"]),
                             {"run_id": PHONE_RUN_ID, "seq": 0}])

    def test_malformed_verbose_record_does_not_kill_connection(self):
        # summarize() formats checkpoint fields; garbage must not end
        # the connection before the following valid record.
        bad = envelope(PHONE_RUN_ID, seq=0, rtype="checkpoint", pos="xyz", count="n")
        good = envelope(PHONE_RUN_ID, seq=1)
        self.server.quiet = False
        self.send_records([bad, good])
        self.assertIn(1, [r["seq"] for r in self.read_run(PHONE_RUN_ID, 2)])
        self.assert_contained()

    def test_oversized_declared_frame_closes_connection(self):
        for length in (LIMIT + 1, 8 * 1024 * 1024, 2 ** 62):
            sock = connect(self.port)
            try:
                sock.sendall(frame_header(length) + b"\x01\x02\x03\x04" + b"a" * 64)
                self.assertTrue(closed_by_server(sock),
                                "declared length %d did not close the connection" % length)
            finally:
                sock.close()
        self.assertEqual(os.listdir(self.outdir), [])
        self.assert_server_alive()
        self.assert_contained()

    def test_oversized_fragmented_total_closes_connection(self):
        chunk = b"a" * (256 * 1024)
        n = LIMIT // len(chunk) + 2
        sock = connect(self.port)
        try:
            try:
                sock.sendall(frame(chunk, opcode=0x1, fin=False))
                for _ in range(n):
                    sock.sendall(frame(chunk, opcode=0x0, fin=False))
            except OSError:
                pass  # server already closed: that is the required outcome
            self.assertTrue(closed_by_server(sock),
                            "fragmented total past the limit did not close the connection")
        finally:
            sock.close()
        self.assertEqual(os.listdir(self.outdir), [])
        self.assert_server_alive()
        self.assert_contained()

    def test_valid_uwb_record_preserves_nulls(self):
        rec = envelope(PHONE_RUN_ID, seq=6, rtype="uwb", peer_id="anchor",
                       distance_m=None, direction=None, horizontal_angle=None,
                       quality="unavailable", edm_local_supported=True,
                       edm_peer_supported=None, edm_requested=False, edm_active=None)
        self.send_records([rec])
        lines = self.read_run(PHONE_RUN_ID, 1)
        self.assertEqual(len(lines), 1)
        for key in ("distance_m", "direction", "horizontal_angle",
                    "edm_peer_supported", "edm_active"):
            self.assertIn(key, lines[0])
            self.assertIsNone(lines[0][key])
        self.assert_contained()

    def test_many_tiny_fragments_linear_and_written(self):
        # 40000 empty continuation frames: re-summing a growing list on
        # every frame is quadratic (about 8e8 steps, far past the wait);
        # linear accumulation finishes in well under a second. The
        # fragmented message is still reassembled and written.
        sock = connect(self.port)
        try:
            sock.sendall(frame(b"", opcode=0x1, fin=False))
            sock.sendall(frame(b"", opcode=0x0, fin=False) * 40000)
            sock.sendall(frame(json.dumps(envelope(PHONE_RUN_ID, seq=5)).encode(),
                               opcode=0x0, fin=True))
            sock.sendall(frame(b"", opcode=0x8))
            closed_by_server(sock, wait=5.0)
        finally:
            sock.close()
        self.assertIn(5, [r["seq"] for r in self.read_run(PHONE_RUN_ID, 1)],
                      "fragmented message not written within the wait")
        self.assert_contained()

    def test_hostile_json_numbers_and_nesting_rejected(self):
        deep = b"[" * 100000 + b"]" * 100000
        deep_obj = b'{"type":"event","run_id":"%s","x":' % PHONE_RUN_ID.encode() + deep + b"}"
        giant = b'{"type":"event","run_id":"%s","seq":%s}' % (PHONE_RUN_ID.encode(), b"9" * 5000)
        self.assert_dropped([deep, deep_obj, giant])
        # The rejection drops the message, not the connection.
        self.send_records([giant, deep, envelope(PHONE_RUN_ID, seq=77)])
        self.assertIn(77, [r["seq"] for r in self.read_run(PHONE_RUN_ID, 2)],
                      "valid record after a hostile one on the same connection was lost")
        self.assert_contained()

    def test_enormous_uwb_int_rejected(self):
        # Parseable (under the digit limit) but past float range, so
        # math.isfinite would raise OverflowError.
        big = int("9" * 400)
        base = dict(peer_id="anchor", distance_m=None, direction=None,
                    horizontal_angle=None, quality="unavailable",
                    edm_local_supported=True, edm_peer_supported=None,
                    edm_requested=False, edm_active=None)
        recs = []
        for key in ("t", "t_mono", "distance_m", "horizontal_angle"):
            rec = envelope(PHONE_RUN_ID, seq=0, rtype="uwb", **base)
            rec[key] = big
            if key == "distance_m":
                rec["quality"] = "degraded"
            recs.append(rec)
        recs.append(envelope(PHONE_RUN_ID, seq=0, rtype="uwb",
                             **dict(base, direction=[0, big, 1])))
        self.assert_dropped(recs)

    def test_uwb_nullable_bools_reject_ints(self):
        base = dict(peer_id="anchor", distance_m=None, direction=None,
                    horizontal_angle=None, quality="unavailable",
                    edm_local_supported=True, edm_peer_supported=None,
                    edm_requested=False, edm_active=None)
        self.assert_dropped([
            envelope(PHONE_RUN_ID, rtype="uwb", **dict(base, edm_peer_supported=0)),
            envelope(PHONE_RUN_ID, rtype="uwb", **dict(base, edm_peer_supported=1)),
            envelope(PHONE_RUN_ID, rtype="uwb", **dict(base, edm_active=0)),
            envelope(PHONE_RUN_ID, rtype="uwb", **dict(base, edm_active=1.0)),
        ])
        # Real bools and null are still accepted.
        ok = [envelope(PHONE_RUN_ID, seq=20 + i, rtype="uwb",
                       **dict(base, edm_peer_supported=p, edm_active=a))
              for i, (p, a) in enumerate([(True, None), (False, False), (None, None)])]
        self.send_records(ok)
        seqs = [r["seq"] for r in self.read_run(PHONE_RUN_ID, 4)]
        for rec in ok:
            self.assertIn(rec["seq"], seqs)
        self.assert_contained()

    def test_writer_rejects_unsafe_run_id_directly(self):
        # File-write boundary: defense in depth if a caller skips the
        # network check.
        for bad in (os.path.join(self.tmp, "abs"), "../trav", "a/b", "x" * 200, ""):
            with self.assertRaises(ValueError):
                self.writer.append(bad, "{}")
        self.assertEqual(os.listdir(self.outdir), [])
        self.assert_contained()


if __name__ == "__main__":
    unittest.main()
