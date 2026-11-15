#!/usr/bin/env python3
"""Host side of RobustnessTests.testLaptopLinkTellsTheTruth. Standard library only.

Usage: python3 apps/ios/ui-checks/link_schedule.py <simulator-udid> <port> <outdir>
Start it, then run the test with TEST_RUNNER_QA_LINK_PORT=<port>. When the app's capture starts
(a new local log appears in its Documents), the receiver stays down 10 s, runs 10 s, is killed for
10 s, then runs 12 s more (all DESIGN). Then it checks the receiver's run file: one file for the
run, the session_start record (seq 0) first, records before the kill and after the restart, and
session_start sent again on the reconnect. Prints a COMPUTED summary; exit 1 on a failed check.
"""
import glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
IOS = os.path.dirname(HERE)


def container(sim):
    out = subprocess.run(["xcrun", "simctl", "get_app_container", sim, "com.pocketnav.demo", "data"],
                         capture_output=True, text=True).stdout.strip()
    return os.path.join(out, "Documents") if out else None


def receiver(port, outdir):
    return subprocess.Popen([sys.executable, os.path.join(IOS, "receiver.py"), "--host", "127.0.0.1",
                             "--port", str(port), "--outdir", outdir, "--no-qr", "--quiet"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    sim, port, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    shutil.rmtree(outdir, ignore_errors=True)
    os.makedirs(outdir)
    docs = None
    before = set()
    deadline = time.time() + 180
    while time.time() < deadline:
        docs = docs or container(sim)
        if docs and os.path.isdir(docs):
            before = set(glob.glob(docs + "/*.jsonl"))
            break
        time.sleep(0.5)
    print("waiting for a capture to start", flush=True)
    t0 = None
    while time.time() < deadline:
        now_logs = set(glob.glob(docs + "/*.jsonl")) if docs else set()
        if now_logs - before:
            t0 = time.time()
            break
        time.sleep(0.1)
    if t0 is None:
        sys.exit("no capture started")
    time.sleep(max(0, t0 + 10 - time.time()))
    rx = receiver(port, outdir); up1 = time.time()
    time.sleep(max(0, t0 + 20 - time.time()))
    rx.kill(); rx.wait(); down = time.time()
    time.sleep(max(0, t0 + 30 - time.time()))
    rx = receiver(port, outdir); up2 = time.time()
    time.sleep(max(0, t0 + 42 - time.time()))
    rx.terminate(); rx.wait()
    files = glob.glob(outdir + "/*.jsonl")
    recs = []
    for f in files:
        with open(f) as fh:
            recs += [json.loads(l) for l in fh if l.strip()]
    starts = [r for r in recs if r.get("type") == "session_start"]
    before_kill = [r for r in recs if r.get("t", 0) < down]
    after_restart = [r for r in recs if r.get("t", 0) >= up2]
    summary = {"run_files": len(files), "records": len(recs), "first_seq": recs[0]["seq"] if recs else None,
               "first_type": recs[0]["type"] if recs else None, "session_start_records": len(starts),
               "records_before_kill": len(before_kill), "records_after_restart": len(after_restart),
               "receiver_up_s_after_start": round(up1 - t0, 2), "restart_s_after_start": round(up2 - t0, 2)}
    print("COMPUTED link schedule " + json.dumps(summary), flush=True)
    ok = (len(files) == 1 and recs and recs[0]["type"] == "session_start" and recs[0]["seq"] == 0
          and len(starts) >= 2 and before_kill and after_restart)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
