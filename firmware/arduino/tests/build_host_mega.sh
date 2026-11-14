#!/usr/bin/env bash
# Build the real Mega sketch for this computer.
#
#   bash firmware/arduino/tests/build_host_mega.sh OUT_DIR [SKETCH_DIR]
#
# SKETCH_DIR defaults to firmware/arduino/mega_sonar. The binary is written
# to OUT_DIR/host_mega and its path is the last line printed.
#
# arduino-cli (arduino:avr core) turns the .ino into C++ the way a board
# build does: it adds the function prototypes. That output is compiled with
# host_mega.cpp, which supplies the Arduino functions. No AVR code is
# produced and nothing is uploaded.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
out=${1:?usage: build_host_mega.sh OUT_DIR [SKETCH_DIR]}
sketch=${2:-$here/../mega_sonar}

command -v arduino-cli >/dev/null || {
  echo "error: arduino-cli not found; it adds the sketch prototypes" >&2
  exit 2
}

mkdir -p "$out/include"
out=$(cd "$out" && pwd)
# The converted sketch starts with #include <Arduino.h>. host_mega.cpp has
# already defined the Arduino functions by then, so the header is empty.
: > "$out/include/Arduino.h"
arduino-cli compile --fqbn arduino:avr:mega --preprocess "$sketch" > "$out/sketch.cpp"
"${CXX:-c++}" -std=c++11 -O1 -Wall -I "$out/include" \
  -DHOST_MEGA_SKETCH="\"$out/sketch.cpp\"" -o "$out/host_mega" "$here/host_mega.cpp"
echo "$out/host_mega"
