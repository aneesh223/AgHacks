#!/bin/bash
# Captures every tab and state of OpenRover in a booted simulator, for visual QA.
# Usage: tools/ios/screenshots.sh <simulator-udid> <built PocketNav.app> <output-dir>
# Uses only debug launch arguments; never drives the Mac's mouse or keyboard.
# The simulator has no LiDAR or microphone hardware, so lane and audio result
# states come from fixtures that the app tags SIMULATED.
set -euo pipefail

SIM="$1"
APP="$2"
OUT="$3"
BUNDLE=com.pocketnav.demo
mkdir -p "$OUT"

xcrun simctl boot "$SIM" 2>/dev/null || true
xcrun simctl bootstatus "$SIM" -b >/dev/null
xcrun simctl install "$SIM" "$APP"
xcrun simctl privacy "$SIM" grant all "$BUNDLE"

shot() {
  local name="$1"
  shift
  xcrun simctl launch --terminate-running-process "$SIM" "$BUNDLE" "$@" >/dev/null
  sleep "${SETTLE_SECONDS:-4}"
  xcrun simctl io "$SIM" screenshot "$OUT/$name.png" >/dev/null 2>&1
  echo "captured $name"
}

capture_set() {
  local suffix="$1"
  shot "run-idle-$suffix" --initial-tab run
  shot "run-recording-$suffix" --initial-tab run --auto-start-capture
  shot "sense-off-$suffix" --initial-tab sense
  shot "sense-live-$suffix" --initial-tab sense --auto-start-capture --simulated-lanes
  shot "listen-idle-$suffix" --initial-tab listen
  shot "listen-confident-$suffix" --initial-tab listen --simulated-audio confident
  shot "listen-abstained-$suffix" --initial-tab listen --simulated-audio abstained
  shot "tools-$suffix" --initial-tab tools
}

xcrun simctl ui "$SIM" content_size large
xcrun simctl ui "$SIM" appearance dark
capture_set dark
xcrun simctl ui "$SIM" appearance light
capture_set light

xcrun simctl ui "$SIM" appearance dark
xcrun simctl ui "$SIM" content_size accessibility-extra-extra-extra-large
shot run-recording-ax5 --initial-tab run --auto-start-capture
shot sense-live-ax5 --initial-tab sense --auto-start-capture --simulated-lanes
shot listen-confident-ax5 --initial-tab listen --simulated-audio confident
shot tools-ax5 --initial-tab tools
xcrun simctl ui "$SIM" content_size large

xcrun simctl terminate "$SIM" "$BUNDLE" 2>/dev/null || true
echo "done: $(ls "$OUT" | wc -l | tr -d ' ') screenshots in $OUT"
