#!/usr/bin/env bash
# Run the laptop's serial contract check against the real Mega sketch, on
# this computer, with no board.
#
#   bash firmware/arduino/tests/run_host_contract.sh
#       builds firmware/arduino/mega_sonar for the host, puts it behind a
#       pseudo terminal and runs
#       python/controller/contract_check.py --port <pty> --group all
#   bash firmware/arduino/tests/run_host_contract.sh SKETCH_DIR
#       the same for another copy of the sketch (a worktree, a draft)
#   bash firmware/arduino/tests/run_host_contract.sh --device COMMAND [ARG...]
#       no build: put COMMAND (anything that speaks the contract on its
#       stdin and stdout) behind the bridge. Used to check the harness.
#
# Environment: PYTHON (default .venv/bin/python at the repo root, or the
# main clone's when this is a git worktree), GROUP (all, decision or
# drive; default all), KEEP=1 keeps the temp directory with the build and
# the logs. HOST_MEGA_DISTANCE_CM, HOST_MEGA_PIN_LOG, HOST_MEGA_SERIAL1_LOG
# and HOST_MEGA_PULSE_BLOCK reach the sketch.
#
# Exit status is contract_check's: 0 every check passed, 1 a check failed,
# 2 the port could not be opened; also 2 when the build or the bridge
# fails. A pass is SYNTHETIC evidence about the sketch logic on a host
# clock. It is not a hardware result: see firmware/arduino/TEST.md.
set -u

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../../.." && pwd)
py=${PYTHON:-$root/.venv/bin/python}
if [ -z "${PYTHON:-}" ] && [ ! -x "$py" ]; then
  # A git worktree has no .venv of its own: use the main clone's.
  common=$(git -C "$root" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
  [ -n "$common" ] && py=$(dirname "$common")/.venv/bin/python
fi
[ -x "$py" ] || { echo "error: no Python at $py (set PYTHON)" >&2; exit 2; }

tmp=$(mktemp -d "${TMPDIR:-/tmp}/host-contract.XXXXXX")
bridge_pid=
cleanup() {
  if [ -n "$bridge_pid" ]; then
    kill "$bridge_pid" 2>/dev/null
    wait "$bridge_pid" 2>/dev/null
  fi
  if [ "${KEEP:-0}" = 1 ]; then echo "kept: $tmp"; else rm -rf "$tmp"; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

if [ "${1:-}" = "--device" ]; then
  shift
  [ $# -gt 0 ] || { echo "error: --device needs a command" >&2; exit 2; }
  device=("$@")
  what="stand in command: $*"
else
  sketch=${1:-$here/../mega_sonar}
  PYTHON="$py" bash "$here/build_host_mega.sh" "$tmp/build" "$sketch" > "$tmp/build.log" 2>&1 || {
    cat "$tmp/build.log" >&2
    echo "error: the host build of $sketch failed" >&2
    exit 2
  }
  grep 'arduino-cli not found' "$tmp/build.log" | sed 's/^/host contract: /'
  device=("$tmp/build/host_mega")
  what="host build of $sketch"
fi

"$py" "$here/host_mega_pty.py" -- "${device[@]}" > "$tmp/bridge.out" 2> "$tmp/bridge.log" &
bridge_pid=$!
port=
for _ in $(seq 50); do  # up to 5 s (DESIGN) for the device path
  port=$(head -n 1 "$tmp/bridge.out" 2>/dev/null)
  [ -n "$port" ] && break
  kill -0 "$bridge_pid" 2>/dev/null || break
  sleep 0.1
done
if [ -z "$port" ]; then
  cat "$tmp/bridge.log" >&2
  echo "error: the bridge did not start" >&2
  exit 2
fi

echo "host contract: $what"
echo "host contract: behind $port on the host clock. SYNTHETIC evidence about"
echo "host contract: the sketch logic only; the board stays UNTESTED on hardware."
"$py" "$root/python/controller/contract_check.py" --port "$port" \
  --group "${GROUP:-all}" 2>&1 | tee "$tmp/contract.log"
status=${PIPESTATUS[0]}

# Two opens inside one bridge poll count as one reset.
echo "host contract: bridge reset the device for a port open" \
  "$(grep -c 'reset: port opened' "$tmp/bridge.log") times," \
  "started it $(grep -c 'started pid' "$tmp/bridge.log") times"
grep -q 'exited by itself' "$tmp/bridge.log" && grep 'exited by itself' "$tmp/bridge.log"
summary=$(grep ' summary: ' "$tmp/contract.log" | tail -n 1)
if [ "$status" -eq 0 ]; then verdict=GREEN; else verdict=RED; fi
echo "host contract: $verdict (contract_check exit $status): ${summary:-no summary line}"
exit "$status"
