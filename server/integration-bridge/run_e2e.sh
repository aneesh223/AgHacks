#!/bin/bash
# BiteCount Auto end to end verification run (software replay).
#
# Copies server/dispatch into a fresh mktemp scratch dir and runs the
# dispatch server from there on a free local port, so the real
# dispatch state.json, ledger.jsonl, and outbox are never touched.
# Then drives the pipeline with bridge.py: DEMO map3d hotspots in,
# task queue, outbox to the pocketnav Navigator replay (SYNTHETIC
# poses), arrival back, a SYNTHETIC inhibit pause and resume through
# the dispatch inhibit API, completion, and the treatment ledger.
# Prints PASS/FAIL per check. This is a replay on DEMO data, not a
# live filter run and not a hardware result.
#
# Outputs (e2e-report.json and friends) go to the scratch dir, which
# this script created and removes on exit. Set E2E_OUT_DIR to keep
# them somewhere else. Python is the repo root .venv unless PYTHON is
# set by the caller.
#
# Usage (any working directory): bash server/integration-bridge/run_e2e.sh
# No em dashes in this file, by team rule.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PYTHON="${PYTHON:-$REPO/.venv/bin/python}"

SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/bitecount-e2e.XXXXXX")" || exit 1
SERVER_PID=""
BRIDGE_PID=""
cleanup() {
  for pid in $BRIDGE_PID $SERVER_PID; do
    kill "$pid" 2>/dev/null
    wait "$pid" 2>/dev/null
  done
  # Only the dir mktemp created for this run is removed.
  rm -rf "$SCRATCH"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
echo "scratch dir: $SCRATCH"

OUT_DIR="${E2E_OUT_DIR:-$SCRATCH/out}"
PORT="$("$PYTHON" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')" || exit 1

cp -R "$REPO/server/dispatch" "$SCRATCH/dispatch" || exit 1
rm -rf "$SCRATCH/dispatch/state.json" "$SCRATCH/dispatch/ledger.jsonl" \
  "$SCRATCH/dispatch/outbox" "$SCRATCH/dispatch/__pycache__"

(cd "$SCRATCH/dispatch" && exec "$PYTHON" dispatch_server.py \
  --host 127.0.0.1 --port "$PORT" --fresh) > "$SCRATCH/server.log" 2>&1 &
SERVER_PID=$!

for _ in $(seq 1 30); do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    break
  fi
  if curl -sf "http://127.0.0.1:$PORT/api/state" > /dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
if ! kill -0 "$SERVER_PID" 2>/dev/null \
   || ! curl -sf "http://127.0.0.1:$PORT/api/state" > /dev/null 2>&1; then
  echo "dispatch server did not start; server log follows"
  cat "$SCRATCH/server.log"
  exit 1
fi
echo "dispatch server up on port $PORT (scratch copy, pid $SERVER_PID)"

"$PYTHON" "$HERE/bridge.py" e2e \
  --dispatch-url "http://127.0.0.1:$PORT" \
  --dispatch-dir "$SCRATCH/dispatch" \
  --map3d "$REPO/web/map3d/hotspots.json" \
  --out-dir "$OUT_DIR" &
BRIDGE_PID=$!
# Background plus wait, so INT/TERM run the cleanup trap immediately.
wait "$BRIDGE_PID"
RC=$?
BRIDGE_PID=""
echo "bridge exit code: $RC"
echo "report: $OUT_DIR/e2e-report.json (removed with the scratch dir unless E2E_OUT_DIR is set)"
exit $RC
