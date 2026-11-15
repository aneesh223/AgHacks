#!/usr/bin/env bash
# Mutation check for the ESP32-CAM board block: each mutant is a one line
# edit of a copy of mega_sonar.ino that breaks a stated requirement, and
# esp32_drive_check.cpp must fail (or the copy must not build) for every one.
# Needs a C++11 compiler, sed and nothing else. Run from anywhere:
#   bash firmware/arduino/tests/esp32_mutants.sh
# Exit 0 means every mutant was killed. It is not a hardware result.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sketch="$here/../mega_sonar/mega_sonar.ino"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
killed=0
survived=0

# Baseline first: the unchanged sketch must build and pass, or every mutant
# below would count as killed (a broken compiler or check would read GREEN).
if ! c++ -std=c++11 -o "$out/baseline" "$here/esp32_drive_check.cpp" 2>/dev/null; then
  echo "RED: the unchanged sketch does not build against esp32_drive_check.cpp"
  exit 1
fi
if ! "$out/baseline" > /dev/null; then
  echo "RED: the unchanged sketch fails esp32_drive_check.cpp"
  exit 1
fi
echo "baseline: the unchanged sketch builds and passes"

mutant() {  # mutant NAME SED_EXPRESSION...
  local name="$1"
  shift
  sed "$@" "$sketch" > "$out/$name.ino"
  if cmp -s "$sketch" "$out/$name.ino"; then
    echo "RED $name: the edit did not apply (the sketch changed; update this script)"
    survived=$((survived + 1))
    return
  fi
  if ! c++ -std=c++11 "-DCHECK_SKETCH=\"$out/$name.ino\"" -o "$out/$name" "$here/esp32_drive_check.cpp" 2>/dev/null; then
    echo "killed $name (does not build)"
    killed=$((killed + 1))
  elif "$out/$name" > /dev/null; then
    echo "SURVIVED $name"
    survived=$((survived + 1))
  else
    echo "killed $name"
    killed=$((killed + 1))
  fi
}

mutant swap_pins -e 's/^const int LEFT_PWM_PIN = 13;/const int LEFT_PWM_PIN = 14;/' \
  -e 's/^const int RIGHT_PWM_PIN = 14;/const int RIGHT_PWM_PIN = 13;/'
mutant gate_on_gpio0 -e 's/^const int LEFT_PWM_PIN = 13;/const int LEFT_PWM_PIN = 0;/'
mutant serial_begin_first -e 's|^  pinMode(LEFT_PWM_PIN, OUTPUT);$|  Serial.begin(115200); pinMode(LEFT_PWM_PIN, OUTPUT);|'
mutant gate_high_at_boot -e 's|^  digitalWrite(RIGHT_PWM_PIN, LOW);$|  digitalWrite(RIGHT_PWM_PIN, HIGH);|'
mutant no_gpio_setup -e '/^  pinMode(LEFT_PWM_PIN, OUTPUT);$/d' -e '/^  digitalWrite(LEFT_PWM_PIN, LOW);$/d'
mutant mosfet_mode_off -e 's|^const bool LOWSIDE_MOSFET = true; // this board|const bool LOWSIDE_MOSFET = false; // this board|'
mutant serial1_started -e 's|^  Serial.begin(115200);  // UART0, through the programmer board|  Serial.begin(115200); Serial1.begin(115200);|'
mutant wrong_baud -e 's|^  Serial.begin(115200);  // UART0|  Serial.begin(9600);  // UART0|'
mutant deadman_600 -e 's/^const unsigned long DEADMAN_MS = 500;/const unsigned long DEADMAN_MS = 600;/'
mutant watchdog_900 -e 's/^const unsigned long WATCHDOG_MS = 1000;/const unsigned long WATCHDOG_MS = 900;/'
mutant sonar_on -e 's|^#if !ROVER_ESP32  // no sonar on the ESP32-CAM rover|#if 1|'
mutant direction_pins_on -e 's|^#if !ROVER_ESP32  // the ESP32-CAM has no direction pins|#if 1|'
mutant back_allowed -e 's|      i = DRIVE_HALT;  // no reverse on a low side MOSFET: refuse, reply HALT cmd|      ;|'
mutant halt_by_digitalwrite -e 's|^  analogWrite(LEFT_PWM_PIN, 0);$|  digitalWrite(LEFT_PWM_PIN, LOW);|'
mutant full_duty -e 's/^const int DRIVE_PWM = 150; /const int DRIVE_PWM = 255; /'
mutant heartbeat_1hz_on_esp32 -e 's/^const unsigned long HEARTBEAT_INTERVAL_MS = 250;/const unsigned long HEARTBEAT_INTERVAL_MS = 1000;/'

echo "$killed killed, $survived survived or not applied"
[ "$survived" -eq 0 ] && echo "GREEN: every mutant killed" || echo "RED: a mutant survived"
[ "$survived" -eq 0 ]
