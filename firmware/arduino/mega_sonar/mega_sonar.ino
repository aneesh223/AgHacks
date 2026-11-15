/*
 * mega_sonar.ino
 * BiteCount Auto: rover base and HC-SR04 ranging node on an Elegoo Mega 2560 R3.
 *
 * The laptop is the brain. It sends one fixed token per line over USB Serial.
 * This sketch keeps the gate decision (TREAT, HOLD, STOP) and reports it back,
 * drives the two motor sides (FWD, BACK, LEFT, RIGHT, HALT), and pings the
 * HC-SR04 ten times a second, one JSON line per reading. No LED is driven
 * yet: the decision is a reported state only. The contract is
 * docs/INTERFACES.md section 1 and the executable specification is FakeMega
 * in python/controller/controller/fakes.py.
 *
 * UNTESTED ON HARDWARE: this sketch has never run on a real Mega, a real
 * motor driver, or a real motor. It compiles and passes the native checks in
 * ../tests. First power on: wheels off the ground, a person at the battery
 * switch. See ../README.md.
 *
 * Host protocol (all DESIGN):
 *   Line: uppercase ASCII token, LF terminated, at most 16 bytes with the LF,
 *   one trailing CR tolerated. A longer line is discarded through its LF.
 *   Decision tokens TREAT, HOLD, STOP set the state and get
 *     {"type":"decision","t_ms":N,"state":"TREAT","cause":"cmd"}
 *   PING gets no reply. TREAT, HOLD, STOP and PING arm and feed a 1000 ms
 *   watchdog; when it runs out the state falls to HOLD, cause watchdog.
 *   Drive tokens FWD, BACK, LEFT, RIGHT, HALT set the motors and get
 *     {"type":"drive","t_ms":N,"state":"FWD","cause":"cmd"}
 *   A moving base with no drive token for 500 ms is halted, cause deadman.
 *   Decision tokens do not feed the deadman; drive tokens do not feed the
 *   watchdog. Any other line halts the motors and gets a drive reply and a
 *   decision reply, both cause bad_line; the decision state does not change.
 *   Boot: motors off, state HOLD, host bytes that arrived before then are
 *   discarded, then one decision reply and one drive reply, cause boot.
 *   Replies go to USB Serial only.
 *
 * Timing (COMPUTED from this code and the AVR core, UNTESTED on hardware):
 *   pulseIn blocks the loop for up to 30 ms when no echo returns (open
 *   space, or no sensor wired), so the loop reads the host at the top of
 *   every pass and again right after each ping, and checks the watchdog and
 *   the deadman at both points and before every line. Worst case from the
 *   LF of a token reaching the Mega to the motor pins changing is about
 *   31 ms (one timed out ping plus the sonar print), plus about 6 ms for
 *   each reply that has to print ahead of it in the same read. With no ping
 *   in progress it is one loop pass plus at most one heartbeat line (the host
 *   is read between the two heartbeat outputs, about 9.5 ms on the wire,
 *   COMPUTED). No ping starts within
 *   40 ms (DESIGN) before a watchdog or deadman limit, so a ping never makes
 *   either timer late: they act at most about 13 ms after their limits (up
 *   to two reply prints ahead of them; with nothing printing, one loop
 *   pass). The held back ping runs right after the limit, so one sonar
 *   reading can be up to 40 ms late per limit. The deadman counts from when
 *   a drive token is read, so the motors stop at most about 0.55 s after
 *   the last drive token arrives.
 *
 * Sonar wiring (see README.md for the ASCII diagram):
 *   HC-SR04 VCC  -> Mega 5V
 *   HC-SR04 GND  -> Mega GND
 *   HC-SR04 TRIG -> Mega digital pin 9
 *   HC-SR04 ECHO -> Mega digital pin 10
 * Both boards are 5V logic, so no level shifting is needed (PROVED,
 * HC-SR04 datasheet operating voltage 5V DC, Mega 2560 logic level 5V).
 * Do not power the HC-SR04 from 3.3V; it needs 5V to ping.
 *
 * Serial1 mirror: every sonar and heartbeat line is also mirrored to Serial1
 * (TX1 pin 18) at 115200 baud, for an ESP32-CAM. Mega TX1 is 5V and the
 * ESP32-CAM RX (GPIO13) is 3.3V: a level shift on that line, the 1.8k/3.3k
 * divider in ../../esp32cam/README.md, is REQUIRED. Never wire Mega TX1
 * straight into the ESP32-CAM.
 *
 * ESP32-CAM board block (ARDUINO_ARCH_ESP32, DESIGN, UNTESTED on hardware):
 *   the same parser, watchdog, deadman and replies drive two low side
 *   N channel MOSFET gates, forward only (LOWSIDE_MOSFET forced on). Gate
 *   pins: left GPIO13, right GPIO14, in the ESP32 gate pin block below. No
 *   sonar ping, no Serial1 mirror, and no pin call on 22 to 25, 9 or 10 (on
 *   this chip they are camera or flash nets, or do not exist). Both gates are
 *   made outputs and driven LOW first in setup(), before Serial.begin. Before
 *   that, from reset until setup(), the 10 kOhm gate pulldowns are expected to
 *   hold GPIO13 low (ASSUMED); GPIO14 is a JTAG pin with a weak pullup at reset
 *   and may be driven by the boot ROM, which a pulldown cannot hold (UNTESTED):
 *   check both gates for a pulse at reset on the bench before the motors are
 *   powered (../../esp32cam/BENCH-MOSFET.md, step 4). Serial is UART0 at 115200
 *   through the programmer board. Heartbeat lines go to Serial every 250 ms
 *   (DESIGN); the Mega build keeps 1 Hz.
 *
 * Numbers and labels:
 *   Range 2 cm to 400 cm: PROVED, HC-SR04 datasheet.
 *   Measuring angle 15 degrees: PROVED, HC-SR04 datasheet.
 *   Resolution 0.3 cm: PROVED, HC-SR04 datasheet.
 *   Distance formula, duration_us / 58.0: PROVED, HC-SR04 datasheet.
 *   Speed of sound 343 m/s at 20 C: PROVED, physics.
 *   10 Hz reading rate: DESIGN. The datasheet recommends a 60 ms
 *   measurement cycle so old echoes die; 100 ms per reading is safe.
 *   pulseIn timeout 30000 us: DESIGN. It covers 5.17 m, beyond the
 *   4 m valid range, so a timeout means no echo, not a far wall.
 *   Serial 115200 baud: DESIGN.
 *   Watchdog 1000 ms, deadman 500 ms, host line cap 16 bytes: DESIGN,
 *   docs/interfaces/serial_vectors.json.
 */

#if defined(ARDUINO_ARCH_ESP32)
#define ROVER_ESP32 1
#else
#define ROVER_ESP32 0
#endif

#if ROVER_ESP32
// ================ ESP32-CAM GATE PINS: EDIT HERE ONLY (DESIGN) ================
// One gate signal per motor side. If two MOSFETs share a side, both gates take
// that side's pin, each through its own series resistor with its own 10 kOhm
// pulldown. Never GPIO0 (flash mode at reset) and never a camera or flash pin.
const int LEFT_PWM_PIN = 13;   // left motor gate(s)
const int RIGHT_PWM_PIN = 14;  // right motor gate(s); free only while the microSD is unused
// ================================================================================
static const bool LEFT_INVERT = false;   // unused: forward only
static const bool RIGHT_INVERT = false;  // unused: forward only
const bool LOWSIDE_MOSFET = true; // this board drives low side MOSFETs, forward only
#else
// ===================== MOTOR DRIVER CONFIG: EDIT HERE ONLY =====================
// ASSUMED driver: an L298N style dual H bridge, ENA and ENB jumpers removed.
// A TB6612 takes the same six signals but also needs its STBY pin held high
// and its own logic supply. An L293D shield is different and needs a code
// change. Every value in this block is DESIGN and UNTESTED on hardware. If
// you change a pin or a duty, change the wiring table in ../README.md and the
// expected map at the top of ../tests/drive_contract_check.cpp too.
const int LEFT_PWM_PIN = 5;    // ENA, left side speed
const int LEFT_IN1_PIN = 22;   // IN1 high and IN2 low runs the left side forward
const int LEFT_IN2_PIN = 23;   // IN2
const int RIGHT_PWM_PIN = 6;   // ENB, right side speed
const int RIGHT_IN3_PIN = 24;  // IN3 high and IN4 low runs the right side forward
const int RIGHT_IN4_PIN = 25;  // IN4
#ifndef MOTOR_INVERT_OVERRIDE  // set only by ../tests/drive_contract_check.cpp
const bool LEFT_INVERT = false;   // true if the left side runs backward on FWD
const bool RIGHT_INVERT = false;  // true if the right side runs backward on FWD
#endif
#ifndef LOWSIDE_MOSFET_OVERRIDE  // set only by ../tests/drive_contract_check.cpp
// true for the forward only low side MOSFET variant: one N channel MOSFET gate
// per motor, PWM only, no direction pins, no reverse. Left gate is
// LEFT_PWM_PIN (5), right gate is RIGHT_PWM_PIN (6); pins 22 to 25 are kept
// OUTPUT LOW and never driven high. FWD is both gates at DRIVE_PWM, LEFT is
// the right gate only at TURN_PWM (pivot on the left wheel), RIGHT is the
// left gate only. BACK is refused: the pins HALT and the reply says state
// HALT, cause cmd (a well formed drive reply, never a motion state). The
// invert flags above are meaningless in this mode and are ignored.
const bool LOWSIDE_MOSFET = false;
#endif
#endif  // ROVER_ESP32
const int DRIVE_PWM = 150;     // FWD and BACK duty, out of 255
const int TURN_PWM = 140;      // LEFT and RIGHT duty, out of 255 (spin in place)
// ================================================================================

#if !ROVER_ESP32
const int TRIG_PIN = 9;
const int ECHO_PIN = 10;
#endif

const unsigned long MEASURE_INTERVAL_MS = 100;   // 10 Hz, DESIGN
#if ROVER_ESP32
// 4 Hz, DESIGN (owner decision Sat Nov 14 22:55): with no sonar this is the
// board's only unprompted line, so it is sent well inside the laptop tools'
// 1.0 s and 2.0 s silence limits.
const unsigned long HEARTBEAT_INTERVAL_MS = 250;
#else
const unsigned long HEARTBEAT_INTERVAL_MS = 1000; // 1 Hz, DESIGN
#endif
const unsigned long PULSE_TIMEOUT_US = 30000;     // DESIGN, see header
const float MIN_CM = 2.0;    // PROVED, datasheet minimum range
const float MAX_CM = 400.0;  // PROVED, datasheet maximum range

unsigned long lastMeasureMs = 0;
unsigned long lastHeartbeatMs = 0;
unsigned long readingCount = 0;
unsigned long validCount = 0;

// Host protocol, docs/INTERFACES.md section 1 (PROPOSED). All DESIGN.
const unsigned long WATCHDOG_MS = 1000;  // no decision token or PING: fall to HOLD
const unsigned long DEADMAN_MS = 500;    // no drive token while moving: HALT
const uint8_t HOST_LINE_MAX = 16;        // bytes in one host line, LF included
const uint8_t HOST_READ_MAX = 64;        // bytes read per call, one full AVR receive buffer
// No ping starts this close to a watchdog or deadman limit (DESIGN): longer
// than one ping with no echo (30 ms) plus its two sonar line prints.
const unsigned long PING_GUARD_MS = 40;

const char *const DECISION_NAMES[] = {"TREAT", "HOLD", "STOP"};
const uint8_t DECISION_COUNT = 3;
const uint8_t DECISION_HOLD = 1;

// Drive states and what each one does to a side: 1 forward, -1 reverse, 0 off.
// LEFT and RIGHT spin in place.
const char *const DRIVE_NAMES[] = {"FWD", "BACK", "LEFT", "RIGHT", "HALT"};
const int8_t DRIVE_LEFT_SIDE[] = {1, -1, -1, 1, 0};
const int8_t DRIVE_RIGHT_SIDE[] = {1, -1, 1, -1, 0};
const uint8_t DRIVE_COUNT = 5;
const uint8_t DRIVE_FWD = 0;
const uint8_t DRIVE_BACK = 1;
const uint8_t DRIVE_LEFT = 2;
const uint8_t DRIVE_RIGHT = 3;
const uint8_t DRIVE_HALT = 4;

uint8_t decisionState = DECISION_HOLD;
bool watchdogArmed = false;        // armed by the first decision token or PING
unsigned long lastValidMs = 0;     // last decision token or PING
uint8_t driveState = DRIVE_HALT;
unsigned long lastDriveMs = 0;     // last drive token
char hostLine[HOST_LINE_MAX - 1];  // one line without its LF
uint8_t hostLen = 0;
bool hostDiscarding = false;       // inside an oversize line, until its LF

// The only function that writes the motor pins. Every change runs the same
// steps in the same order, so a stop is never half applied: both enables to
// zero, then the four direction pins, then (moving states only) both enables
// up. A repeat of the moving state the pins already hold writes nothing.
void setDrive(uint8_t state) {
  if (state == driveState && state != DRIVE_HALT) {
    return;
  }
  analogWrite(LEFT_PWM_PIN, 0);
  analogWrite(RIGHT_PWM_PIN, 0);
  // MOSFET variant: no reverse, so the direction pins stay LOW in every state.
  // The side signs are 0 (off) or 1 (forward) and the invert flags are ignored.
  int8_t left = DRIVE_LEFT_SIDE[state];
  int8_t right = DRIVE_RIGHT_SIDE[state];
  if (LOWSIDE_MOSFET) {
    left = (state == DRIVE_FWD || state == DRIVE_RIGHT) ? 1 : 0;
    right = (state == DRIVE_FWD || state == DRIVE_LEFT) ? 1 : 0;
  } else {
    left = LEFT_INVERT ? -left : left;
    right = RIGHT_INVERT ? -right : right;
  }
#if !ROVER_ESP32  // the ESP32-CAM has no direction pins
  digitalWrite(LEFT_IN1_PIN, !LOWSIDE_MOSFET && left > 0 ? HIGH : LOW);
  digitalWrite(LEFT_IN2_PIN, !LOWSIDE_MOSFET && left < 0 ? HIGH : LOW);
  digitalWrite(RIGHT_IN3_PIN, !LOWSIDE_MOSFET && right > 0 ? HIGH : LOW);
  digitalWrite(RIGHT_IN4_PIN, !LOWSIDE_MOSFET && right < 0 ? HIGH : LOW);
#endif
  driveState = state;
  if (state != DRIVE_HALT) {
    int pwm = (state == DRIVE_LEFT || state == DRIVE_RIGHT) ? TURN_PWM : DRIVE_PWM;
    // H bridge: both enables up. MOSFET: only the gates whose side is on.
    analogWrite(LEFT_PWM_PIN, LOWSIDE_MOSFET && left == 0 ? 0 : pwm);
    analogWrite(RIGHT_PWM_PIN, LOWSIDE_MOSFET && right == 0 ? 0 : pwm);
  }
}

// One reply line, USB Serial only. Serial1 carries sonar and heartbeat lines.
void printReply(const char *type, unsigned long nowMs, const char *state, const char *cause) {
  Serial.print("{\"type\":\"");
  Serial.print(type);
  Serial.print("\",\"t_ms\":");
  Serial.print(nowMs);
  Serial.print(",\"state\":\"");
  Serial.print(state);
  Serial.print("\",\"cause\":\"");
  Serial.print(cause);
  Serial.println("\"}");
}

void printDecision(unsigned long nowMs, const char *cause) {
  printReply("decision", nowMs, DECISION_NAMES[decisionState], cause);
}

void printDrive(unsigned long nowMs, const char *cause) {
  printReply("drive", nowMs, DRIVE_NAMES[driveState], cause);
}

// Index of the name that equals the first len bytes of hostLine, or count.
uint8_t matchHostLine(const char *const names[], uint8_t count, uint8_t len) {
  for (uint8_t i = 0; i < count; i++) {
    if (strlen(names[i]) == len && memcmp(hostLine, names[i], len) == 0) {
      return i;
    }
  }
  return count;
}

// A line outside the grammar: motors off, both replies, decision state kept.
// It does not feed the watchdog or the deadman.
void hostBadLine(unsigned long nowMs) {
  setDrive(DRIVE_HALT);
  printDrive(nowMs, "bad_line");
  printDecision(nowMs, "bad_line");
}

// One complete line, hostLen bytes in hostLine. Exact whole token match after
// one optional trailing CR; nothing is trimmed.
void hostLineDone(unsigned long nowMs) {
  uint8_t len = hostLen;
  if (len > 0 && hostLine[len - 1] == '\r') {
    len--;
  }
  uint8_t i = matchHostLine(DRIVE_NAMES, DRIVE_COUNT, len);
  if (i < DRIVE_COUNT) {
    if (LOWSIDE_MOSFET && i == DRIVE_BACK) {
      i = DRIVE_HALT;  // no reverse on a low side MOSFET: refuse, reply HALT cmd
    }
    setDrive(i);
    lastDriveMs = nowMs;
    printDrive(nowMs, "cmd");
    return;
  }
  i = matchHostLine(DECISION_NAMES, DECISION_COUNT, len);
  bool ping = (len == 4 && memcmp(hostLine, "PING", 4) == 0);
  if (i == DECISION_COUNT && !ping) {
    hostBadLine(nowMs);
    return;
  }
  watchdogArmed = true;
  lastValidMs = nowMs;
  if (!ping) {
    decisionState = i;
    printDecision(nowMs, "cmd");
  }
}

// Watchdog, then deadman, as FakeMega orders them. A watchdog reply can block
// for several ms, so the deadman is checked against a fresh millis() taken
// after it: a stale time would miss a deadline the print ran past, and the
// FWD waiting behind it would then renew the deadman. millis() differences
// are unsigned, so rollover is safe.
void hostTimers() {
  unsigned long now = millis();
  if (watchdogArmed && now - lastValidMs >= WATCHDOG_MS) {
    watchdogArmed = false;
    decisionState = DECISION_HOLD;
    printDecision(now, "watchdog");
    now = millis();
  }
  if (driveState != DRIVE_HALT && now - lastDriveMs >= DEADMAN_MS) {
    setDrive(DRIVE_HALT);
    printDrive(now, "deadman");
  }
}

void hostByte(uint8_t c) {
  if (c == '\n') {
    hostTimers();  // replies to earlier lines in this read took time to print
    unsigned long now = millis();
    if (hostDiscarding) {
      hostDiscarding = false;
      hostBadLine(now);
    } else {
      hostLineDone(now);
    }
    hostLen = 0;
  } else if (hostDiscarding) {
    // Still inside the oversize line.
  } else if (hostLen + 1 >= HOST_LINE_MAX) {
    // This byte plus the LF would pass 16 bytes: halt now, reply at the LF.
    hostLen = 0;
    hostDiscarding = true;
    setDrive(DRIVE_HALT);
  } else {
    hostLine[hostLen++] = (char)c;
  }
}

// Timers first, then whatever the host sent, as FakeMega does. Never waits
// for input and reads a bounded number of bytes, so the timers run on every
// call, and again before every line.
void serviceHost() {
  hostTimers();
  for (uint8_t n = 0; n < HOST_READ_MAX && Serial.available() > 0; n++) {
    hostByte((uint8_t)Serial.read());
  }
}

// True when the watchdog or the deadman would run out during a ping that
// starts now and gets no echo. loop() holds the ping back until the limit has
// been acted on, so neither timer is late because of a ping. A limit is only
// this close when the host has gone quiet, and each one clears itself (the
// watchdog disarms, the deadman halts), so a ping waits at most
// PING_GUARD_MS per limit.
bool hostLimitSoon(unsigned long now) {
  if (watchdogArmed && now - lastValidMs + PING_GUARD_MS >= WATCHDOG_MS) {
    return true;
  }
  return driveState != DRIVE_HALT && now - lastDriveMs + PING_GUARD_MS >= DEADMAN_MS;
}

void setup() {
#if ROVER_ESP32
  // Gates first: outputs driven LOW before anything else, before Serial.begin.
  pinMode(LEFT_PWM_PIN, OUTPUT);
  digitalWrite(LEFT_PWM_PIN, LOW);
  pinMode(RIGHT_PWM_PIN, OUTPUT);
  digitalWrite(RIGHT_PWM_PIN, LOW);
  setDrive(DRIVE_HALT);
  Serial.begin(115200);  // UART0, through the programmer board
#else
  // Motors off before anything else and before any delay: latch every motor
  // pin low, then make it an output, so no motor pin is ever driven high here.
  setDrive(DRIVE_HALT);
  pinMode(LEFT_PWM_PIN, OUTPUT);
  pinMode(LEFT_IN1_PIN, OUTPUT);
  pinMode(LEFT_IN2_PIN, OUTPUT);
  pinMode(RIGHT_PWM_PIN, OUTPUT);
  pinMode(RIGHT_IN3_PIN, OUTPUT);
  pinMode(RIGHT_IN4_PIN, OUTPUT);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
  Serial.begin(115200);
  Serial1.begin(115200);  // TX1 pin 18 to ESP32-CAM, through the divider
#endif
  // Give the serial link a moment to settle before the first line.
  delay(500);
  // Host bytes that arrived before now were sent to a board that had not
  // booted (a laptop tool still sending through a restart): they are stale.
  // Drop them, so no line sent before the boot replies can move the motors.
  while (Serial.available() > 0) {
    Serial.read();
  }
  // Contract boot replies: decision HOLD, then drive HALT, both cause boot.
  // The laptop controller stays in HOLD until it sees the decision reply.
  unsigned long now = millis();
  printDecision(now, "boot");
  printDrive(now, "boot");
}

void loop() {
  serviceHost();
  unsigned long now = millis();

#if !ROVER_ESP32  // no sonar on the ESP32-CAM rover
  if (now - lastMeasureMs >= MEASURE_INTERVAL_MS && !hostLimitSoon(now)) {
    lastMeasureMs = now;
    measureOnce(now);
    serviceHost();  // the ping can block for 30 ms: read the host again now
  }
#endif

  if (now - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = now;
    printHeartbeat(now);
  }
}

// One sonar JSON line to one output (USB Serial or Serial1).
void printReading(Print &out, unsigned long nowMs, bool valid, float distanceCm) {
  out.print("{\"type\":\"sonar\",\"t_ms\":");
  out.print(nowMs);
  out.print(",\"distance_cm\":");
  if (valid) {
    out.print(distanceCm, 1);
  } else {
    out.print("null");
  }
  out.print(",\"valid\":");
  out.print(valid ? "true" : "false");
  out.println("}");
}

// One heartbeat JSON line to one output (USB Serial or Serial1).
void printHeartbeatTo(Print &out, unsigned long nowMs) {
  out.print("{\"type\":\"heartbeat\",\"t_ms\":");
  out.print(nowMs);
  out.print(",\"uptime_s\":");
  out.print(nowMs / 1000);
  out.print(",\"readings\":");
  out.print(readingCount);
  out.print(",\"valid_readings\":");
  out.print(validCount);
  out.println("}");
}

#if !ROVER_ESP32
// One ping: 10 us trigger pulse, echo width to distance, one JSON line
// to USB Serial and the same line to Serial1.
void measureOnce(unsigned long nowMs) {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  unsigned long durationUs = pulseIn(ECHO_PIN, HIGH, PULSE_TIMEOUT_US);
  readingCount++;

  bool valid = false;
  float distanceCm = 0.0;
  if (durationUs > 0) {
    distanceCm = durationUs / 58.0;
    valid = (distanceCm >= MIN_CM && distanceCm <= MAX_CM);
  }
  if (valid) {
    validCount++;
  }

  printReading(Serial, nowMs, valid, distanceCm);
  printReading(Serial1, nowMs, valid, distanceCm);
}
#endif

// Heartbeat (Mega 1 Hz, ESP32-CAM every 250 ms, DESIGN) so the bridge can tell
// a live board from a dead link.
void printHeartbeat(unsigned long nowMs) {
  printHeartbeatTo(Serial, nowMs);
#if !ROVER_ESP32
  serviceHost();  // a HALT that arrived during the first output acts before the second
  printHeartbeatTo(Serial1, nowMs);
#endif
}
