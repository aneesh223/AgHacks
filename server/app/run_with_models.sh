#!/usr/bin/env bash
# BiteCount app plus wingbeat model, one command.
#
# Starts the wingbeat inference sidecar (torch, loads the 3-seed
# ensemble once) in the background, waits until it answers /health,
# then starts the app server. Ctrl-C, a normal app exit, or a startup
# failure stops both. Only the two processes this script started are
# ever signalled.
#
# Usage (any working directory):
#   bash server/app/run_with_models.sh                 # HTTP on port 8000
#   bash server/app/run_with_models.sh --https         # HTTPS (needed for iPhone mic)
#   bash server/app/run_with_models.sh --https --port 8000
#
# Paths resolve from this script's location: the sidecar is
# python/wingbeat/sidecar.py with its ensemble in python/wingbeat/out,
# and both processes run under the repo root .venv. The sidecar needs
# ffmpeg for browser audio (webm/mp4); wav clips work without it.
#
# Sidecar port: DESIGN 8003 (8002 belongs to the sonar bridge). Override
# with WINGBEAT_SIDECAR_PORT. If WINGBEAT_SIDECAR_URL is also set it
# must point at that same local port, otherwise the script refuses.
# A port that is already in use is refused, never reused.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$APP_DIR/../.." && pwd)"
WINGBEAT_DIR="$REPO_DIR/python/wingbeat"
PYTHON="$REPO_DIR/.venv/bin/python"
SIDECAR_PORT="${WINGBEAT_SIDECAR_PORT:-8003}"
SIDECAR_URL="http://127.0.0.1:$SIDECAR_PORT"

if [ -n "${WINGBEAT_SIDECAR_URL:-}" ] && [ "$WINGBEAT_SIDECAR_URL" != "$SIDECAR_URL" ]; then
  echo "ERROR: WINGBEAT_SIDECAR_URL=$WINGBEAT_SIDECAR_URL does not match the sidecar this" >&2
  echo "script starts ($SIDECAR_URL). Set WINGBEAT_SIDECAR_PORT instead." >&2
  exit 2
fi
if [ ! -x "$PYTHON" ]; then
  echo "ERROR: no Python at $PYTHON (create the repo root .venv first)." >&2
  exit 2
fi
if (exec 3<>"/dev/tcp/127.0.0.1/$SIDECAR_PORT") 2>/dev/null; then
  echo "ERROR: port $SIDECAR_PORT is already in use by another process; not reusing it." >&2
  echo "Stop that process or set WINGBEAT_SIDECAR_PORT to a free port." >&2
  exit 2
fi

SIDECAR_PID=""
APP_PID=""
cleanup() {
  for pid in $APP_PID $SIDECAR_PID; do
    kill "$pid" 2>/dev/null || true
  done
  for pid in $APP_PID $SIDECAR_PID; do
    wait "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$PYTHON" "$WINGBEAT_DIR/sidecar.py" \
  --port "$SIDECAR_PORT" --ensemble "$WINGBEAT_DIR/out" &
SIDECAR_PID=$!

echo "Waiting for the wingbeat sidecar on port $SIDECAR_PORT (model load takes ~30 s)..."
for i in $(seq 1 90); do
  if ! kill -0 "$SIDECAR_PID" 2>/dev/null; then
    echo "ERROR: wingbeat sidecar exited during startup. Check the log above." >&2
    exit 1
  fi
  if curl -sf "$SIDECAR_URL/health" >/dev/null 2>&1; then
    echo "Wingbeat sidecar live."
    break
  fi
  if [ "$i" = "90" ]; then
    echo "ERROR: sidecar did not come up in 90 s. Check the log above." >&2
    exit 1
  fi
  sleep 1
done

export WINGBEAT_SIDECAR_URL="$SIDECAR_URL"
cd "$APP_DIR"
# Not exec: the shell must stay alive so the EXIT trap stops the sidecar.
"$PYTHON" server.py "$@" &
APP_PID=$!
set +e
wait "$APP_PID"
RC=$?
set -e
exit "$RC"
