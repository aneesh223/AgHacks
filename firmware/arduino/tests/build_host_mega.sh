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
# produced and nothing is uploaded. Without arduino-cli (the Linux CI
# runner) ino_prototypes.py adds the prototypes instead; it needs python3,
# or the interpreter named by PYTHON.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
out=${1:?usage: build_host_mega.sh OUT_DIR [SKETCH_DIR]}
sketch=${2:-$here/../mega_sonar}

mkdir -p "$out/include"
out=$(cd "$out" && pwd)
# The converted sketch starts with #include <Arduino.h>. host_mega.cpp has
# already defined the Arduino functions by then, so the header is empty.
: > "$out/include/Arduino.h"
if command -v arduino-cli >/dev/null; then
  arduino-cli compile --fqbn arduino:avr:mega --preprocess "$sketch" > "$out/sketch.cpp"
else
  echo "arduino-cli not found: prototypes from ino_prototypes.py"
  "${PYTHON:-python3}" "$here/ino_prototypes.py" "$sketch" > "$out/sketch.cpp"
fi
"${CXX:-c++}" -std=c++11 -O1 -Wall -I "$out/include" \
  -DHOST_MEGA_SKETCH="\"$out/sketch.cpp\"" -o "$out/host_mega" "$here/host_mega.cpp"
echo "$out/host_mega"
