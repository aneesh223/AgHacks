"""COMPUTED check on SYNTHETIC records: what the laptop controller's DEMO gate decides for each
health record the phone would send. The controller lives on origin/main; export it first:
  git archive origin/main python/controller python/pocketnav firmware/arduino/bridge.py | tar -x -C <scratch>
  HEALTH_RECORDS_OUT=<scratch>/records.jsonl /private/tmp/openrover-health-check
  python3 -I apps/ios/health-checks/gate_check.py <scratch> <scratch>/records.jsonl --expect-no-treat
Records whose run_id starts with "control" may say TREAT (real GPS and VIO healthy)."""
import json, sys
repo, path = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo + "/python/controller")
from controller.gate_adapter import demo_gate_message
bad = []
for line in open(path):
    if not line.strip():
        continue
    rec = json.loads(line)
    msg = demo_gate_message(rec, "DEMO-T1", 0.0)
    states = " ".join("%s=%s(%.2f)" % (k, rec[k]["state"], rec[k]["score"]) for k in ("gps", "vio", "lidar"))
    print("%-32s sigma_m=%-6g quarantined=%-24s %s -> %s (%s)" % (
        rec["run_id"], rec["sigma_m"], ",".join(rec["quarantined"]) or "-", states, msg["decision"], msg["reason"]))
    if msg["decision"] == "TREAT" and not rec["run_id"].startswith("control"):
        bad.append(rec["run_id"])
if "--expect-no-treat" in sys.argv:
    assert not bad, "TREAT on a record without full evidence: %s" % bad
    print("COMPUTED: no TREAT on any pre-data, partial, forced-fault, stalled or interrupted record (DEMO gate)")
