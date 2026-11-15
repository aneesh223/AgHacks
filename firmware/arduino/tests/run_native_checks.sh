#!/usr/bin/env bash
# Build and run every native check of the Mega sketch: the Serial1 mirror
# check, then the drive contract check five times (the sketch as it is, left
# side inverted, right side inverted, the MOSFET variant, and a copy of the sketch with both
# invert flags set to true in its config block). Needs a C++11 compiler, sed
# and grep and nothing else: no board, no network. Run from anywhere:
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
# Forward only low side MOSFET variant (LOWSIDE_MOSFET true): gates on pins 5
# and 6, no direction pin ever high, BACK refused.
run drive_contract_check_mosfet drive_contract_check.cpp -DCHECK_MOSFET=1 || status=1
# The documented fix for a side that runs backward is to set LEFT_INVERT or
# RIGHT_INVERT to true in the sketch's config block and upload again. Do that
# to a copy of the sketch: the check has to stay GREEN for it.
sed -e 's/^const bool LEFT_INVERT = false;/const bool LEFT_INVERT = true;/' \
    -e 's/^const bool RIGHT_INVERT = false;/const bool RIGHT_INVERT = true;/' \
    "$here/../mega_sonar/mega_sonar.ino" > "$out/flags_set.ino"
if [ "$(grep -c -E '^const bool (LEFT|RIGHT)_INVERT = true;' "$out/flags_set.ino")" -eq 2 ]; then
  run drive_contract_check_flags_set_in_sketch drive_contract_check.cpp \
    "-DCHECK_SKETCH=\"$out/flags_set.ino\"" || status=1
else
  echo "== drive_contract_check_flags_set_in_sketch"
  echo "RED: could not set both invert flags in a copy of the sketch"
  status=1
fi
if [ "$status" -eq 0 ]; then
  echo "ALL GREEN: 6 native builds"
else
  echo "RED: at least one native build failed"
fi
exit "$status"
