#!/usr/bin/env bash
# Build and run every native check of the Mega sketch: the Serial1 mirror
# check, then the drive contract check three times (default flags, left side
# inverted, right side inverted). Needs a C++11 compiler and nothing else: no
# board, no network. Run from anywhere:
#   bash firmware/arduino/tests/run_native_checks.sh
# Exit 0 means every build was GREEN. It is not a hardware result.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

run() {  # run NAME SOURCE [compiler flags]
  local name="$1" source="$2" code=0
  shift 2
  echo "== $name"
  c++ -std=c++11 "$@" -o "$out/$name" "$here/$source" || return 1
  "$out/$name" > "$out/$name.txt" || code=$?
  grep -E '^(FAIL|GREEN|RED)' "$out/$name.txt" || true
  return "$code"
}

status=0
run serial1_mirror_check serial1_mirror_check.cpp || status=1
run drive_contract_check drive_contract_check.cpp || status=1
run drive_contract_check_left_invert drive_contract_check.cpp -DCHECK_LEFT_INVERT=1 || status=1
run drive_contract_check_right_invert drive_contract_check.cpp -DCHECK_RIGHT_INVERT=1 || status=1
if [ "$status" -eq 0 ]; then
  echo "ALL GREEN: 4 native builds"
else
  echo "RED: at least one native build failed"
fi
exit "$status"
