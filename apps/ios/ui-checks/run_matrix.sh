#!/bin/bash
# Runs the NativeQA suite once at the simulator's current settings, then TourTests (and the
# Sense tour) across the appearance matrix: dark, light, dark at AX5, light at AX5, and dark
# with Increase Contrast. Restores light, large text, contrast off and the default camera
# height afterwards. Exports screenshots per run.
# Usage: apps/ios/ui-checks/run_matrix.sh <simulator-udid> <output-dir>
# The app must already be built and installed on that simulator (see README).
set -uo pipefail

SIM="$1"
OUT="$2"
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
PROJECT="$ROOT/apps/ios/ui-checks/NativeQA.xcodeproj"
DERIVED="$OUT/derived"
mkdir -p "$OUT"

restore() {
  xcrun simctl ui "$SIM" appearance light
  xcrun simctl ui "$SIM" content_size large
  xcrun simctl ui "$SIM" increase_contrast disabled
  xcrun simctl spawn "$SIM" defaults delete com.pocketnav.demo openrover.cameraHeightCm 2>/dev/null || true
}
trap restore EXIT

run() {
  local name="$1"; shift
  local bundle="$OUT/result-$name.xcresult"
  rm -rf "$bundle"
  TEST_RUNNER_QA_VARIANT="$name" xcodebuild test -project "$PROJECT" -scheme NativeQA \
    -destination "id=$SIM" -derivedDataPath "$DERIVED" -resultBundlePath "$bundle" \
    -parallel-testing-enabled NO "$@" > "$OUT/log-$name.txt" 2>&1
  echo "$name: exit $? $(grep -E '^\*\* TEST|Executed [0-9]+ tests' "$OUT/log-$name.txt" | tail -1)"
  mkdir -p "$OUT/shots-$name"; xcrun xcresulttool export attachments --path "$bundle" --output-path "$OUT/shots-$name" >/dev/null 2>&1
}

restore
xcrun simctl ui "$SIM" appearance dark
run functional-dark -skip-testing:NativeQATests/TourTests -skip-testing:NativeQATests/ExploreTests

for variant in dark light; do
  for size in large accessibility-extra-extra-extra-large; do
    xcrun simctl ui "$SIM" appearance "$variant"
    xcrun simctl ui "$SIM" content_size "$size"
    tag="$variant"; [ "$size" != large ] && tag="$variant-ax5"
    run "tour-$tag" -only-testing:NativeQATests/TourTests
  done
done
xcrun simctl ui "$SIM" content_size large
xcrun simctl ui "$SIM" appearance dark
xcrun simctl ui "$SIM" increase_contrast enabled
run tour-dark-hc -only-testing:NativeQATests/TourTests
xcrun simctl ui "$SIM" appearance light
run tour-light-hc -only-testing:NativeQATests/TourTests
