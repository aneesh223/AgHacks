// Native check: does mega_sonar.ino speak the host protocol the way FakeMega
// (python/controller/controller/fakes.py) specifies it, and does it switch the
// motor pins safely? Arduino stubs with a fake clock, a fillable receive
// buffer and a log of every motor pin write; then the real sketch is included
// unchanged.
// Run every native check from the repo root:
//   bash firmware/arduino/tests/run_native_checks.sh
// or this one by hand (add -DCHECK_MOSFET=1 for the low side MOSFET variant,
// -DCHECK_LEFT_INVERT=1 or -DCHECK_RIGHT_INVERT=1
// to build the sketch with that invert flag set; without them the flags are
// whatever the sketch's config block says, and the expected pins follow):
//   c++ -std=c++11 -o /private/tmp/drive_contract_check firmware/arduino/tests/drive_contract_check.cpp && /private/tmp/drive_contract_check
// Exit 0 means every check passed. No hardware: a PASS says nothing about a
// real board, a real motor driver, or real timing.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>

#define OUTPUT 1
#define INPUT 0
#define LOW 0
#define HIGH 1

// Expected wiring and duty (DESIGN defaults). Keep these in step with the
// config block at the top of the sketch and the wiring table in ../README.md.
static const int ENA = 5, IN1 = 22, IN2 = 23, ENB = 6, IN3 = 24, IN4 = 25;
static const int DRIVE = 150, TURN = 140;  // out of 255
static const int MOTOR_PINS[6] = {ENA, IN1, IN2, ENB, IN3, IN4};

#ifndef CHECK_LEFT_INVERT
#define CHECK_LEFT_INVERT 0
#endif
#ifndef CHECK_RIGHT_INVERT
#define CHECK_RIGHT_INVERT 0
#endif
#ifndef CHECK_MOSFET
#define CHECK_MOSFET 0
#endif
#if CHECK_MOSFET
// Forward only low side MOSFET variant: gates on pins 5 and 6, no direction
// pins, BACK refused. The invert flags are meaningless there and ignored.
#define LOWSIDE_MOSFET_OVERRIDE
const bool LOWSIDE_MOSFET = true;
#endif
#if CHECK_LEFT_INVERT || CHECK_RIGHT_INVERT
#define MOTOR_INVERT_OVERRIDE
const bool LEFT_INVERT = CHECK_LEFT_INVERT;
const bool RIGHT_INVERT = CHECK_RIGHT_INVERT;
#endif

// Pin model ------------------------------------------------------------------

enum { PIN_COUNT = 70 };
static int modeOf[PIN_COUNT];   // -1 until pinMode or analogWrite
static int levelOf[PIN_COUNT];  // direction pins
static int pwmOf[PIN_COUNT];    // enable pins, 0 to 255
struct PinEvent { int pin; int val; };
static std::vector<PinEvent> pinLog;  // every write to a motor pin, in order
static int orderViolations = 0;       // a direction pin written while an enable is nonzero
static bool sawOtherCall = false;     // first Arduino call that is not a motor pin write
static bool motorsOffFirst = false;
static bool sawDelay = false;
static bool motorsOffAtFirstDelay = false;
static void (*delayHook)() = nullptr;  // runs once inside the next delay

static bool isMotorPin(int pin) {
  for (int i = 0; i < 6; i++) if (MOTOR_PINS[i] == pin) return true;
  return false;
}
static bool isEnablePin(int pin) { return pin == ENA || pin == ENB; }

static bool motorsAllOff() {
  for (int i = 0; i < 6; i++) {
    int p = MOTOR_PINS[i];
    if (modeOf[p] != OUTPUT || levelOf[p] != LOW || pwmOf[p] != 0) return false;
  }
  return true;
}

static void noteOtherCall() {
  if (!sawOtherCall) {
    sawOtherCall = true;
    motorsOffFirst = motorsAllOff();
  }
}

static void motorWrite(int pin, int val) {
  if (isEnablePin(pin)) {
    pwmOf[pin] = val;
  } else {
    if (pwmOf[ENA] != 0 || pwmOf[ENB] != 0) orderViolations++;
    levelOf[pin] = val;
  }
  pinLog.push_back({pin, val});
}

// Arduino stubs --------------------------------------------------------------

static unsigned long fakeMillis = 0;
static unsigned long fakePulseUs = 0;
static int pulseCalls = 0;
static unsigned long lastPulseTimeoutUs = 0;  // the timeout the sketch gave its last pulseIn
static void (*pulseHook)() = nullptr;  // runs once inside the next pulseIn
static unsigned long pulseBlockMs = 0;  // when set, every pulseIn takes this long
static unsigned long txMicrosPerByte = 0;  // when set, every printed byte moves the fake clock
static unsigned long txMicros = 0;
static unsigned long readLateMs = 0;  // one-shot: the next host byte read finds the clock this much later
static bool hbHookArmed = false;      // one-shot: HALT reaches the host input as the first heartbeat byte is written
static bool serial1HeartbeatStarted = false;
static bool motorsOffAtSerial1Heartbeat = false;

void pinMode(int pin, int mode) {
  if (!isMotorPin(pin)) noteOtherCall();
  modeOf[pin] = mode;
}
void digitalWrite(int pin, int val) {
  if (!isMotorPin(pin)) { noteOtherCall(); return; }
  motorWrite(pin, isEnablePin(pin) ? (val ? 255 : 0) : val);
}
void analogWrite(int pin, int val) {  // the AVR core also makes the pin an output
  if (!isMotorPin(pin)) { noteOtherCall(); return; }
  modeOf[pin] = OUTPUT;
  motorWrite(pin, isEnablePin(pin) ? val : (val ? HIGH : LOW));
}
void delay(unsigned long ms) {  // a real delay moves millis()
  noteOtherCall();
  if (!sawDelay) {
    sawDelay = true;
    motorsOffAtFirstDelay = motorsAllOff();
  }
  fakeMillis += ms;
  if (delayHook) {
    void (*hook)() = delayHook;
    delayHook = nullptr;
    hook();
  }
}
void delayMicroseconds(unsigned int) {}
unsigned long millis() { return fakeMillis; }
unsigned long pulseIn(int, int, unsigned long timeoutUs) {
  pulseCalls++;
  lastPulseTimeoutUs = timeoutUs;
  fakeMillis += pulseBlockMs;
  if (pulseHook) {
    void (*hook)() = pulseHook;
    pulseHook = nullptr;
    hook();
  }
  return fakePulseUs;
}

class Print {
 public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  size_t print(const char* s) { size_t n = 0; while (*s) n += write((uint8_t)*s++); return n; }
  size_t print(unsigned long v) { char b[24]; snprintf(b, sizeof b, "%lu", v); return print(b); }
  size_t print(double v, int digits) { char b[32]; snprintf(b, sizeof b, "%.*f", digits, v); return print(b); }
  size_t println(const char* s) { size_t n = print(s); return n + print("\r\n"); }
};

class HardwareSerial : public Print {
 public:
  long baud = 0;
  int id = 0;
  std::string out;  // bytes the sketch printed
  std::string rx;   // bytes the host sent, read from rxPos
  size_t rxPos = 0;
  void begin(long b) { noteOtherCall(); baud = b; }
  int available() { return (int)(rx.size() - rxPos); }
  int read() {
    if (readLateMs) {
      fakeMillis += readLateMs;
      readLateMs = 0;
    }
    return rxPos < rx.size() ? (unsigned char)rx[rxPos++] : -1;
  }
  size_t write(uint8_t c) override {
    out.push_back((char)c);
    bool heartbeatStart = out.size() >= 19 && out.compare(out.size() - 19, 19, "{\"type\":\"heartbeat\"") == 0;
    if (id == 0 && hbHookArmed && heartbeatStart) {
      rx += "HALT\n";  // the host sends HALT as the heartbeat starts printing
    }
    if (id == 1 && hbHookArmed && heartbeatStart && !serial1HeartbeatStarted) {
      serial1HeartbeatStarted = true;
      motorsOffAtSerial1Heartbeat = motorsAllOff();
    }
    txMicros += txMicrosPerByte;
    fakeMillis += txMicros / 1000;
    txMicros %= 1000;
    return 1;
  }
};

HardwareSerial Serial;
HardwareSerial Serial1;
static struct Serial1Id { Serial1Id() { Serial1.id = 1; } } serial1Id;

// Arduino adds prototypes for .ino files; a native build needs them.
void measureOnce(unsigned long nowMs);
void printHeartbeat(unsigned long nowMs);

// run_native_checks.sh also builds this against an edited copy of the sketch.
#ifndef CHECK_SKETCH
#define CHECK_SKETCH "../mega_sonar/mega_sonar.ino"
#endif
#include CHECK_SKETCH

// Harness --------------------------------------------------------------------

static int checks = 0;
static int failures = 0;
static int sonarLines = 0;
static int heartbeatLines = 0;
static int mirrorViolations = 0;  // Serial1 must carry the sonar and heartbeat lines and nothing else

static std::string show(const std::string& s) {
  if (s.empty()) return "(nothing)\n";
  std::string v;
  for (size_t i = 0; i < s.size(); i++) {
    unsigned char c = (unsigned char)s[i];
    if (c == '\r') continue;
    if (c == '\n' || (c >= 0x20 && c < 0x7f)) {
      v.push_back((char)c);
    } else {
      char b[8];
      snprintf(b, sizeof b, "\\x%02x", c);
      v += b;
    }
  }
  if (v.empty() || v[v.size() - 1] != '\n') v += "\n";
  return v;
}

static void check(const std::string& name, bool ok, const std::string& detail = "") {
  checks++;
  printf("%s %s\n", ok ? "PASS" : "FAIL", name.c_str());
  if (!ok) {
    failures++;
    if (!detail.empty()) printf("%s", detail.c_str());
  }
}

// Splits what the sketch printed on USB into replies (returned) and sonar or
// heartbeat lines, which must be exactly what Serial1 carried.
static std::string takeReplies() {
  std::string replies, telemetry;
  size_t pos = 0;
  while (pos < Serial.out.size()) {
    size_t end = Serial.out.find("\r\n", pos);
    size_t len = end == std::string::npos ? Serial.out.size() - pos : end + 2 - pos;
    std::string line = Serial.out.substr(pos, len);
    pos += len;
    bool sonar = line.compare(0, 15, "{\"type\":\"sonar\"") == 0;
    bool heartbeat = line.compare(0, 19, "{\"type\":\"heartbeat\"") == 0;
    if (sonar) sonarLines++;
    if (heartbeat) heartbeatLines++;
    (sonar || heartbeat ? telemetry : replies) += line;
  }
  if (Serial1.out != telemetry) mirrorViolations++;
  Serial.out.clear();
  Serial1.out.clear();
  return replies;
}

static std::string reply(const char* type, unsigned long t, const char* state, const char* cause) {
  char b[200];
  snprintf(b, sizeof b, "{\"type\":\"%s\",\"t_ms\":%lu,\"state\":\"%s\",\"cause\":\"%s\"}\r\n", type, t, state,
           cause);
  return b;
}
static std::string drive(const char* state, const char* cause) { return reply("drive", fakeMillis, state, cause); }
static std::string decision(const char* state, const char* cause) {
  return reply("decision", fakeMillis, state, cause);
}

static void expectReplies(const std::string& name, const std::string& expected) {
  std::string got = takeReplies();
  check(name, got == expected, "  expected: " + show(expected) + "  got:      " + show(got));
}

// The pin pattern the wiring table promises for one drive state. The invert
// flags are the sketch's own (or this build's override of them), so a sketch
// with a flag set to true for a side that ran backward still has to pass.
// MOSFET variant: BACK is refused, so it is HALT on the pins and in the reply.
static const char* eff(const char* state) { return CHECK_MOSFET && !strcmp(state, "BACK") ? "HALT" : state; }

static bool pinsAreMosfet(const char* state) {
  int l = 0, r = 0;  // duty on the left and right gate
  if (!strcmp(state, "FWD")) { l = DRIVE; r = DRIVE; }
  if (!strcmp(state, "LEFT")) { r = TURN; }   // pivot on the left wheel
  if (!strcmp(state, "RIGHT")) { l = TURN; }  // pivot on the right wheel
  for (int i = 0; i < 6; i++) if (modeOf[MOTOR_PINS[i]] != OUTPUT) return false;
  return levelOf[IN1] == 0 && levelOf[IN2] == 0 && levelOf[IN3] == 0 && levelOf[IN4] == 0 && pwmOf[ENA] == l &&
         pwmOf[ENB] == r;
}

static bool pinsAre(const char* state) {
  if (CHECK_MOSFET) return pinsAreMosfet(eff(state));
  int left = 0, right = 0, pwm = 0;  // 1 forward, -1 reverse, 0 off
  if (!strcmp(state, "FWD")) { left = 1; right = 1; pwm = DRIVE; }
  if (!strcmp(state, "BACK")) { left = -1; right = -1; pwm = DRIVE; }
  if (!strcmp(state, "LEFT")) { left = -1; right = 1; pwm = TURN; }   // spin in place
  if (!strcmp(state, "RIGHT")) { left = 1; right = -1; pwm = TURN; }  // spin in place
  if (LEFT_INVERT) left = -left;
  if (RIGHT_INVERT) right = -right;
  for (int i = 0; i < 6; i++) if (modeOf[MOTOR_PINS[i]] != OUTPUT) return false;
  return levelOf[IN1] == (left > 0) && levelOf[IN2] == (left < 0) && levelOf[IN3] == (right > 0) &&
         levelOf[IN4] == (right < 0) && pwmOf[ENA] == pwm && pwmOf[ENB] == pwm;
}

static std::string pinText() {
  char b[240];
  snprintf(b, sizeof b, "  pins (mode 1 is OUTPUT): ENA %d=%d mode %d, IN1 %d=%d mode %d, IN2 %d=%d mode %d, "
                        "ENB %d=%d mode %d, IN3 %d=%d mode %d, IN4 %d=%d mode %d\n",
           ENA, pwmOf[ENA], modeOf[ENA], IN1, levelOf[IN1], modeOf[IN1], IN2, levelOf[IN2], modeOf[IN2], ENB,
           pwmOf[ENB], modeOf[ENB], IN3, levelOf[IN3], modeOf[IN3], IN4, levelOf[IN4], modeOf[IN4]);
  return b;
}

static void expectPins(const std::string& name, const char* state) {
  check(name, pinsAre(state), "  expected the " + std::string(state) + " pattern\n" + pinText());
}

static void expectDrive(const std::string& name, const char* state, const char* cause) {
  state = eff(state);
  std::string got = takeReplies(), expected = drive(state, cause);
  check(name, got == expected && pinsAre(state),
        "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
}

static void expectQuiet(const std::string& name, const char* state) {
  state = eff(state);
  std::string got = takeReplies();
  check(name, got.empty() && pinsAre(state),
        "  expected: no reply and the " + std::string(state) + " pattern\n  got:      " + show(got) + pinText());
}

static void send(const std::string& bytes) { Serial.rx += bytes; }
static void pass() { loop(); }
static void advance(unsigned long ms) {  // 1 ms steps, one loop pass each
  while (ms--) {
    fakeMillis++;
    loop();
  }
}
// Motors halted, decision HOLD, watchdog disarmed, no partial line, output dropped.
static void quiesce() {
  send("\nHALT\n");
  pass();
  advance(1100);
  takeReplies();
}

// One motor change, from pinLog[from]: both enables to zero before the first
// direction write, and no direction write after an enable is raised.
static bool safeChange(size_t from) {
  bool zeroA = false, zeroB = false, raised = false, sawDirection = false;
  for (size_t i = from; i < pinLog.size(); i++) {
    int pin = pinLog[i].pin, val = pinLog[i].val;
    if (isEnablePin(pin)) {
      if (val == 0 && !sawDirection) (pin == ENA ? zeroA : zeroB) = true;
      if (val != 0) raised = true;
    } else {
      if (!zeroA || !zeroB || raised) return false;
      sawDirection = true;
    }
  }
  return sawDirection;
}

static bool hookFired = false;
static void haltDuringPing() {  // a 30 ms ping during which the host sends HALT
  fakeMillis += 30;
  send("HALT\n");
  hookFired = true;
}

static void backDuringSetup() {  // a host that is still sending while the board boots
  send("BACK\n");
}

struct BadLine {
  const char* name;
  std::string line;
};

int main() {
  for (int i = 0; i < PIN_COUNT; i++) modeOf[i] = -1;
  printf("drive_contract_check: LEFT_INVERT=%d RIGHT_INVERT=%d MOSFET=%d\n", (int)LEFT_INVERT, (int)RIGHT_INVERT,
         (int)LOWSIDE_MOSFET);

  // Boot -----------------------------------------------------------------------
  // A laptop tool that was still sending when the board restarted: one BACK
  // reaches the receive buffer while setup() waits for the link to settle.
  delayHook = backDuringSetup;
  setup();
  check("boot: motor pins are outputs and off before any other Arduino call", motorsOffFirst, pinText());
  check("boot: motor pins are off before the first delay", sawDelay && motorsOffAtFirstDelay, pinText());
  expectPins("boot: all six motor pins inactive after setup", "HALT");
  check("boot: Serial and Serial1 at 115200 baud", Serial.baud == 115200 && Serial1.baud == 115200);
  {
    std::string expected = decision("HOLD", "boot") + drive("HALT", "boot");
    check("boot: decision HOLD then drive HALT, cause boot, on USB only",
          Serial.out == expected && Serial1.out.empty(),
          "  expected: " + show(expected) + "  got:      " + show(Serial.out) + "  Serial1:  " + show(Serial1.out));
    Serial.out.clear();
    Serial1.out.clear();
  }
  check("boot: the host bytes that arrived during setup were discarded unread", Serial.available() == 0);
  pass();
  expectReplies("boot: no further reply on the first loop pass", "");
  expectPins("boot: a BACK sent before the boot replies does not move the motors", "HALT");
  advance(600);
  expectQuiet("boot: and nothing comes of it later, no reply and no motion", "HALT");

  // Drive tokens ----------------------------------------------------------------
  const char* tokens[5] = {"FWD", "BACK", "LEFT", "RIGHT", "HALT"};
  for (int i = 0; i < 5; i++) {
    advance(50);
    send(std::string(tokens[i]) + "\n");
    pass();
    expectDrive(std::string("drive: ") + tokens[i] + " sets its pin pattern and replies cmd", tokens[i], "cmd");
  }
  for (int i = 0; i < 5; i++) {
    advance(50);
    send(std::string(tokens[i]) + "\r\n");
    pass();
    expectDrive(std::string("drive: ") + tokens[i] + " with CR LF is accepted", tokens[i], "cmd");
  }

  // Direction changes -----------------------------------------------------------
  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  advance(50);
  {
    size_t from = pinLog.size();
    send("BACK\n");
    pass();
    bool safe = safeChange(from);
    expectDrive("reverse: FWD then BACK without HALT ends in the BACK pattern", "BACK", "cmd");
    check("reverse: enables go to zero before the direction pins change, and rise after", safe);
  }
  advance(50);
  {
    size_t from = pinLog.size();
    send("LEFT\n");
    pass();
    bool safe = safeChange(from);
    expectDrive("reverse: BACK then LEFT ends in the LEFT pattern", "LEFT", "cmd");
    check("reverse: BACK to LEFT uses the same safe order", safe);
  }

  // Deadman ---------------------------------------------------------------------
  quiesce();
  send("FWD\n");
  pass();
  expectDrive("deadman: FWD accepted", "FWD", "cmd");
  advance(499);
  expectQuiet("deadman: still FWD and silent 499 ms after the token", "FWD");
  advance(1);
  expectDrive("deadman: HALT with cause deadman at 500 ms", "HALT", "deadman");
  advance(1500);
  expectQuiet("deadman: trips once, then stays halted and silent", "HALT");

  // Every stop from every motion state, at pin level. The deadman, a HALT
  // token, a bad line and the 16th byte of an oversize line must each leave
  // all six pins inactive whichever way the base was moving, and it must stay
  // that way. The sketch has one generic test for this; these checks keep it
  // generic.
  {
    // BACK is refused in the MOSFET build: it is HALT already, no deadman to trip.
    const char* motion[4] = {"FWD", "BACK", "LEFT", "RIGHT"};
    for (int i = 0; i < 4; i++) {
      if (CHECK_MOSFET && i == 1) continue;
      const char* m = motion[i];
      std::string name = m, line = name + "\n";
      quiesce();
      send(line);
      pass();
      expectDrive("stop: " + name + " accepted", m, "cmd");
      advance(499);
      expectQuiet("stop: still " + name + " and silent 499 ms after the token", m);
      advance(1);
      expectDrive("stop: the deadman halts " + name + " at 500 ms", "HALT", "deadman");
      advance(700);
      expectQuiet("stop: " + name + " stays halted and silent after the deadman", "HALT");

      send(line);
      pass();
      takeReplies();
      advance(50);
      send("HALT\n");
      pass();
      expectDrive("stop: a HALT token halts " + name, "HALT", "cmd");
      advance(700);
      expectQuiet("stop: " + name + " stays halted and silent after HALT", "HALT");

      send(line);
      pass();
      takeReplies();
      advance(50);
      send("?\n");
      pass();
      {
        std::string got = takeReplies(), badLine = drive("HALT", "bad_line") + decision("HOLD", "bad_line");
        check("stop: a bad line halts " + name, got == badLine && pinsAre("HALT"),
              "  expected: " + show(badLine) + "  got:      " + show(got) + pinText());
      }
      advance(700);
      expectQuiet("stop: " + name + " stays halted and silent after a bad line", "HALT");

      send(line);
      pass();
      takeReplies();
      advance(50);
      send(std::string(16, 'X'));
      pass();
      expectQuiet("stop: the 16th byte of an oversize line halts " + name, "HALT");
      advance(700);
      expectQuiet("stop: " + name + " stays halted and silent inside the oversize line", "HALT");
      send("\n");
      pass();
      expectReplies("stop: the LF after " + name + " ends the oversize line as one bad line",
                    drive("HALT", "bad_line") + decision("HOLD", "bad_line"));
    }
    // STOP is a gate decision: it must not feed the drive deadman either.
    quiesce();
    send("FWD\n");
    pass();
    takeReplies();
    advance(400);
    send("STOP\n");
    pass();
    expectReplies("stop: STOP 400 ms after FWD replies cmd", decision("STOP", "cmd"));
    advance(99);
    expectQuiet("stop: that STOP did not feed the deadman, still FWD at 499 ms", "FWD");
    advance(1);
    expectDrive("stop: and the deadman halts FWD at 500 ms", "HALT", "deadman");
    quiesce();
  }

  send("FWD\n");
  pass();
  takeReplies();
  advance(400);
  {
    size_t from = pinLog.size();
    send("FWD\n");
    pass();
    bool dropped = false;
    for (size_t i = from; i < pinLog.size(); i++) {
      if (isEnablePin(pinLog[i].pin) && pinLog[i].val == 0) dropped = true;
    }
    expectDrive("deadman: a repeat of FWD replies cmd and keeps the FWD pattern", "FWD", "cmd");
    check("deadman: a repeat of the same token does not drop the enables", !dropped);
  }
  advance(499);
  expectQuiet("deadman: the repeat fed it, still FWD 499 ms after the repeat", "FWD");
  advance(1);
  expectDrive("deadman: HALT 500 ms after the repeat", "HALT", "deadman");

  send("FWD\n");
  pass();
  advance(499);
  takeReplies();
  fakeMillis++;
  send("FWD\n");
  pass();
  {
    std::string got = takeReplies(), expected = drive("HALT", "deadman") + drive("FWD", "cmd");
    check("deadman: a repeat read at 500 ms comes after the trip (HALT deadman, then FWD cmd)",
          got == expected && pinsAre("FWD"), "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
  }

  // HALT ------------------------------------------------------------------------
  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  advance(100);
  send("HALT\n");
  pass();
  expectDrive("halt: HALT takes effect in the loop pass that reads it", "HALT", "cmd");
  advance(700);
  expectQuiet("halt: stays halted, and a halted base gets no deadman reply", "HALT");
  send("LEFT\nRIGHT\nHALT\nPING\nTREAT\n");
  pass();
  {
    std::string got = takeReplies();
    std::string expected = drive("LEFT", "cmd") + drive("RIGHT", "cmd") + drive("HALT", "cmd") + decision("TREAT", "cmd");
    check("halt: five lines in one read are taken in order and end halted", got == expected && pinsAre("HALT"),
          "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
  }

  // Line framing ----------------------------------------------------------------
  quiesce();
  send("FW");
  pass();
  expectQuiet("framing: half a token does nothing", "HALT");
  advance(20);
  send("D");
  pass();
  advance(20);
  send("\n");
  pass();
  expectDrive("framing: a line split across three reads is one FWD", "FWD", "cmd");

  // Bad lines: docs/interfaces/serial_vectors.json host_to_mega_invalid and
  // drive_to_mega_invalid, then near misses of the drive tokens.
  std::vector<BadLine> bad;
  bad.push_back({"oversize, 21 bytes", "TREATTREATTREATTREAT\n"});
  bad.push_back({"oversize by one, 17 bytes", "HOLDHOLDHOLDHOLD\n"});
  bad.push_back({"lowercase decision token", "treat\n"});
  bad.push_back({"mixed case", "Hold\n"});
  bad.push_back({"JSON, 16 bytes", "{\"cmd\":\"TREAT\"}\n"});
  bad.push_back({"empty line", "\n"});
  bad.push_back({"empty line with CR LF", "\r\n"});
  bad.push_back({"embedded NUL", std::string("TRE\0AT\n", 7)});
  bad.push_back({"non ASCII byte", "TR\xc3\x89""AT\n"});
  bad.push_back({"unknown token", "GO\n"});
  bad.push_back({"trailing spaces", "TREAT  \n"});
  bad.push_back({"leading space", " STOP\n"});
  bad.push_back({"two tokens", "TREAT STOP\n"});
  bad.push_back({"double CR", "HOLD\r\r\n"});
  bad.push_back({"prefix match", "TREATX\n"});
  bad.push_back({"lowercase drive token", "fwd\n"});
  bad.push_back({"drive token with a trailing space", "HALT \n"});
  bad.push_back({"two drive tokens", "LEFT RIGHT\n"});
  bad.push_back({"near miss FW", "FW\n"});
  bad.push_back({"near miss FWDX", "FWDX\n"});
  bad.push_back({"near miss FWDFWD", "FWDFWD\n"});
  bad.push_back({"near miss back", "back\n"});
  bad.push_back({"near miss Back", "Back\n"});
  bad.push_back({"near miss BAC", "BAC\n"});
  bad.push_back({"near miss BACKWARD", "BACKWARD\n"});
  bad.push_back({"near miss REV", "REV\n"});
  bad.push_back({"near miss BACK with double CR", "BACK\r\r\n"});
  bad.push_back({"CR before the token", "\rFWD\n"});
  bad.push_back({"CR inside the token", "HA\rLT\n"});
  bad.push_back({"NUL after the token", std::string("FWD\0\n", 5)});
  bad.push_back({"probe", "?\n"});
  for (size_t i = 0; i < bad.size(); i++) {
    advance(20);
    send("TREAT\nFWD\n");
    pass();
    std::string before = takeReplies();
    bool ok = before == decision("TREAT", "cmd") + drive("FWD", "cmd") && pinsAre("FWD");
    advance(20);
    send(bad[i].line);
    pass();
    std::string got = takeReplies();
    std::string expected = drive("HALT", "bad_line") + decision("TREAT", "bad_line");
    ok = ok && got == expected && pinsAre("HALT");
    std::string pins = pinText();
    advance(20);
    std::string extra = takeReplies();
    check(std::string("bad line: ") + bad[i].name + " halts the motors and gets one drive and one decision bad_line reply",
          ok && extra.empty(),
          "  setup:    " + show(before) + "  expected: " + show(expected) + "  got:      " + show(got) + "  extra:    " +
              show(extra) + pins);
  }

  // Overflow --------------------------------------------------------------------
  quiesce();
  send("TREAT\nFWD\n");
  pass();
  takeReplies();
  advance(20);
  send(std::string(15, 'X'));
  pass();
  expectQuiet("overflow: 15 bytes with no LF is not an overflow yet, still FWD", "FWD");
  advance(20);
  send("X");
  pass();
  expectQuiet("overflow: the 16th byte halts the motors at once, no reply yet", "HALT");
  advance(20);
  send("XXXXXXXXFWD");
  pass();
  expectQuiet("overflow: the rest of the run is discarded, a glued FWD is lost", "HALT");
  advance(20);
  send("\nSTOP\n");
  pass();
  {
    std::string got = takeReplies();
    std::string expected = drive("HALT", "bad_line") + decision("TREAT", "bad_line") + decision("STOP", "cmd");
    check("overflow: the LF ends it as one bad line and the next line is read normally",
          got == expected && pinsAre("HALT"), "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
  }
  advance(20);
  send("FWD\n");
  pass();
  expectDrive("overflow: FWD is accepted again afterwards", "FWD", "cmd");

  // Decision tokens ---------------------------------------------------------------
  quiesce();
  const char* decisions[4] = {"TREAT", "STOP", "HOLD", "HOLD"};
  for (int i = 0; i < 4; i++) {
    advance(100);
    send(std::string(decisions[i]) + "\n");
    pass();
    expectReplies(std::string("decision: ") + decisions[i] + (i == 3 ? " repeated" : "") + " replies cmd",
                  decision(decisions[i], "cmd"));
  }
  for (int i = 0; i < 3; i++) {
    advance(100);
    send(std::string(decisions[i]) + "\r\n");
    pass();
    expectReplies(std::string("decision: ") + decisions[i] + " with CR LF replies cmd", decision(decisions[i], "cmd"));
  }
  advance(100);
  send("FWD\n");
  pass();
  takeReplies();
  advance(50);
  send("STOP\n");
  pass();
  {
    std::string got = takeReplies(), expected = decision("STOP", "cmd");
    check("decision: STOP is a gate decision, the motors keep their state", got == expected && pinsAre("FWD"),
          "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
  }

  // PING and the watchdog ---------------------------------------------------------
  quiesce();
  send("PING\n");
  pass();
  expectReplies("ping: no reply", "");
  advance(999);
  expectReplies("ping: a lone PING armed the watchdog, nothing at 999 ms", "");
  advance(1);
  expectReplies("ping: HOLD with cause watchdog 1000 ms after a lone PING", decision("HOLD", "watchdog"));
  advance(2500);
  expectReplies("watchdog: trips once per silence", "");
  send("TREAT\n");
  pass();
  expectReplies("watchdog: TREAT accepted", decision("TREAT", "cmd"));
  advance(999);
  expectReplies("watchdog: nothing 999 ms after TREAT", "");
  advance(1);
  expectReplies("watchdog: HOLD with cause watchdog at 1000 ms", decision("HOLD", "watchdog"));
  advance(100);
  send("PING\n?\n");
  pass();
  expectReplies("watchdog: PING after a trip does not restore TREAT",
                drive("HALT", "bad_line") + decision("HOLD", "bad_line"));
  advance(100);
  send("TREAT\n");
  pass();
  expectReplies("watchdog: a fresh TREAT enters TREAT again", decision("TREAT", "cmd"));
  advance(900);
  send("PING\n");
  pass();
  advance(999);
  expectReplies("ping: a PING at 900 ms fed the watchdog, nothing until 999 ms after it", "");
  advance(1);
  expectReplies("ping: HOLD with cause watchdog 1000 ms after the last PING", decision("HOLD", "watchdog"));

  // Watchdog and deadman are independent --------------------------------------------
  quiesce();
  send("TREAT\n");
  pass();
  takeReplies();
  {
    bool fed = true;
    for (int k = 0; k < 9; k++) {
      advance(100);
      send("FWD\n");
      pass();
      fed = fed && takeReplies() == drive("FWD", "cmd");
    }
    advance(99);
    fed = fed && takeReplies().empty();
    check("independent: nine FWD repeats reply cmd and nothing else up to 999 ms after TREAT", fed);
  }
  advance(1);
  expectReplies("independent: drive tokens do not feed the decision watchdog", decision("HOLD", "watchdog"));
  expectPins("independent: a watchdog trip leaves the motors as they were", "FWD");

  quiesce();
  send("FWD\n");
  pass();
  advance(100);
  send("HALT\n");
  pass();
  takeReplies();
  advance(1500);
  expectReplies("independent: drive tokens alone never arm the watchdog", "");

  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  {
    unsigned long t0 = fakeMillis;
    advance(100);
    send("PING\n");
    pass();
    advance(100);
    send("HOLD\n");
    pass();
    advance(100);
    send("TREAT\n");
    pass();
    advance(100);
    send("PING\n");
    pass();
    advance(99);
    std::string got = takeReplies();
    std::string expected = reply("decision", t0 + 200, "HOLD", "cmd") + reply("decision", t0 + 300, "TREAT", "cmd");
    check("independent: decision tokens and PING do not feed the drive deadman, still FWD at 499 ms",
          got == expected && pinsAre("FWD"), "  expected: " + show(expected) + "  got:      " + show(got) + pinText());
  }
  advance(1);
  expectDrive("independent: the deadman still trips 500 ms after the FWD", "HALT", "deadman");

  quiesce();
  send("TREAT\n");
  pass();
  takeReplies();
  advance(900);
  send("?\n");
  pass();
  expectReplies("independent: a bad line keeps the decision state",
                drive("HALT", "bad_line") + decision("TREAT", "bad_line"));
  advance(99);
  expectReplies("independent: nothing at 999 ms after TREAT", "");
  advance(1);
  expectReplies("independent: a bad line does not feed the watchdog", decision("HOLD", "watchdog"));

  // millis() rollover. unsigned long is 32 bits on the Mega and usually 64 bits
  // here; the wrap is tested at this build's width, the same modular subtraction.
  quiesce();
  fakeMillis = ~0UL - 199;
  pass();
  expectReplies("rollover: a clock jump alone causes no reply", "");
  send("FWD\nTREAT\n");
  pass();
  expectReplies("rollover: FWD and TREAT accepted 200 ms before the wrap", drive("FWD", "cmd") + decision("TREAT", "cmd"));
  advance(499);
  check("rollover: the fake clock wrapped", fakeMillis == 299);
  expectQuiet("rollover: still FWD and silent 499 ms after the token, across the wrap", "FWD");
  advance(1);
  expectDrive("rollover: deadman at 500 ms across the wrap", "HALT", "deadman");
  advance(499);
  expectReplies("rollover: no watchdog reply at 999 ms across the wrap", "");
  advance(1);
  expectReplies("rollover: watchdog at 1000 ms across the wrap", decision("HOLD", "watchdog"));

  // The sonar ping blocks the loop; commands must be read right after it -------------
  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  hookFired = false;
  pulseHook = haltDuringPing;
  for (int i = 0; i < 200 && !hookFired; i++) {
    fakeMillis++;
    loop();
  }
  check("ping block: a sonar ping ran", hookFired);
  {
    // Every latency figure in the sketch header and the 40 ms ping guard rest
    // on a ping never blocking loop() for longer than this (DESIGN).
    char detail[80];
    snprintf(detail, sizeof detail, "  pulseIn got a timeout of %lu us\n", lastPulseTimeoutUs);
    check("ping block: the sketch gives pulseIn a 30000 us timeout", lastPulseTimeoutUs == 30000, detail);
  }
  expectDrive("ping block: a HALT sent during a 30 ms ping is applied before that loop pass ends", "HALT", "cmd");

  // A ping with no echo blocks the loop for 30 ms (DESIGN pulseIn timeout). A
  // ping that starts just before a timer limit would make that timer act late,
  // so it has to wait for the limit. Here every ping blocks 30 ms and one is
  // due 10 ms before the limit.
  {
    const char* names[2] = {"deadman", "watchdog"};
    const char* tokens2[2] = {"FWD\n", "TREAT\n"};
    const unsigned long limits[2] = {500, 1000};
    for (int k = 0; k < 2; k++) {
      quiesce();
      int before = pulseCalls;
      for (int i = 0; i < 200 && pulseCalls == before; i++) {  // stop just after a ping
        fakeMillis++;
        loop();
      }
      advance(10);  // pings are now due 90, 190, ... ms from here: one 10 ms before the limit
      takeReplies();
      pulseBlockMs = 30;
      send(tokens2[k]);
      pass();
      unsigned long t0 = fakeMillis;
      std::string accepted = takeReplies();
      std::string got;
      int pingsAtToken = pulseCalls;
      int pingsBeforeTrip = 0;  // pings before the loop pass in which the timer acted
      for (int i = 0; i < 1200 && got.empty(); i++) {
        pingsBeforeTrip = pulseCalls;
        fakeMillis++;
        loop();
        got = takeReplies();
      }
      std::string expected = k == 0 ? reply("drive", t0 + limits[k], "HALT", "deadman")
                                    : reply("decision", t0 + limits[k], "HOLD", "watchdog");
      // Pings due 90, 190, ... ms after the token ran; only the last one waited.
      int ran = pingsBeforeTrip - pingsAtToken, wanted = k == 0 ? 4 : 9;
      char count[80];
      snprintf(count, sizeof count, "  %d pings ran before the limit, expected %d\n", ran, wanted);
      check(std::string("ping guard: the ") + names[k] + " acts at its limit when a blocking ping is due just before it",
            got == expected && ran == wanted,
            "  accepted: " + show(accepted) + "  expected: " + show(expected) + "  got:      " + show(got) + count);
      for (int i = 0; i < 3; i++) {
        fakeMillis++;
        loop();
      }
      pulseBlockMs = 0;
      check(std::string("ping guard: the held back ping is not lost, it runs once within 3 ms of the ") + names[k],
            pulseCalls == pingsBeforeTrip + 1);
      takeReplies();
    }
  }
  // The guard only moves a ping near a limit: with tokens flowing every ping
  // still blocks 30 ms and none is skipped.
  quiesce();
  {
    int s0 = sonarLines;
    pulseBlockMs = 30;
    unsigned long start = fakeMillis;
    while (fakeMillis - start < 1000) {
      send("FWD\nPING\n");
      for (int i = 0; i < 50; i++) {
        fakeMillis++;
        loop();
      }
    }
    pulseBlockMs = 0;
    takeReplies();
    char detail[80];
    snprintf(detail, sizeof detail, "  %d sonar lines\n", sonarLines - s0);
    check("ping guard: 9 or 10 sonar lines in 1000 ms of blocking pings while tokens flow",
          sonarLines - s0 >= 9 && sonarLines - s0 <= 10, detail);
  }

  // Replies take time to print (a full transmit buffer blocks the sketch), so the
  // timers must be checked before every line, not once per read. 87 us per byte
  // is 10 bits at 115200 baud (COMPUTED), as if every byte had to wait.
  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  {
    unsigned long t0 = fakeMillis;
    advance(450);
    takeReplies();
    for (int i = 0; i < 12; i++) send("HOLD\n");
    txMicrosPerByte = 87;
    pass();
    txMicrosPerByte = 0;
    std::string got = takeReplies();
    size_t at = got.find("\"state\":\"HALT\",\"cause\":\"deadman\"");
    unsigned long tripMs = 0;
    if (at != std::string::npos) {
      size_t lineStart = got.rfind('\n', at);
      lineStart = lineStart == std::string::npos ? 0 : lineStart + 1;
      size_t t = got.find("\"t_ms\":", lineStart);
      tripMs = strtoul(got.c_str() + t + 7, nullptr, 10);
    }
    char detail[120];
    snprintf(detail, sizeof detail, "  FWD read at %lu, deadman reply t_ms %lu (0 means no reply in that pass)\n", t0,
             tripMs);
    check("slow replies: the deadman trips within 7 ms of its limit while 12 HOLD replies print",
          at != std::string::npos && tripMs >= t0 + 500 && tripMs <= t0 + 507 && pinsAre("HALT"), detail + show(got));
  }

  // A flood cannot hold the loop -------------------------------------------------------
  quiesce();
  {
    int before = pulseCalls;
    for (int i = 0; i < 200 && pulseCalls == before; i++) {  // stop just after a ping: none is due for 99 ms
      fakeMillis++;
      loop();
    }
    takeReplies();
    std::string flood;
    for (int i = 0; i < 40; i++) flood += "PING\n";
    send(flood + "FWD\n");
    size_t start = Serial.rxPos;
    fakeMillis++;
    pass();
    size_t took = Serial.rxPos - start;
    char detail[80];
    snprintf(detail, sizeof detail, "  read %lu of 204 bytes in one pass\n", (unsigned long)took);
    check("flood: one loop pass reads some input but at most 64 bytes", took > 0 && took <= 64, detail);
    for (int i = 0; i < 50 && Serial.available() > 0; i++) {
      fakeMillis++;
      pass();
    }
    expectDrive("flood: the rest is read on the following passes, in order", "FWD", "cmd");
  }

  // Sonar and heartbeat keep their schedule ---------------------------------------------
  quiesce();
  {
    int s0 = sonarLines, h0 = heartbeatLines;
    for (int i = 0; i < 10; i++) {
      send("FWD\nPING\n");
      pass();
      advance(100);
    }
    takeReplies();
    char detail[80];
    snprintf(detail, sizeof detail, "  %d sonar and %d heartbeat lines\n", sonarLines - s0, heartbeatLines - h0);
    check("telemetry: 10 sonar lines and 1 heartbeat line in 1000 ms while tokens flow",
          sonarLines - s0 == 10 && heartbeatLines - h0 == 1, detail);
  }

  // The watchdog reply blocks across the deadman deadline: the deadman still trips,
  // and a pending FWD in the same read cannot renew it first (COMPUTED order).
  quiesce();
  send("TREAT\n");
  pass();
  takeReplies();
  {
    unsigned long t0 = fakeMillis;  // watchdog due at t0 + 1000
    advance(502);
    send("FWD\n");
    pass();                          // deadman due at t0 + 1002
    takeReplies();
    advance(1000 - 503 - 3);         // now t0 + 996, nothing due yet
    send("FWD\n");
    readLateMs = 5;                  // the loop is slow: the LF is seen at t0 + 1001, watchdog due
    txMicrosPerByte = 87;            // the watchdog reply then takes about 6 ms to print
    pass();
    txMicrosPerByte = 0;
    std::string got = takeReplies();
    check("watchdog print crossing the deadman deadline: the deadman reply still appears",
          got.find("\"cause\":\"watchdog\"") != std::string::npos &&
              got.find("\"state\":\"HALT\",\"cause\":\"deadman\"") != std::string::npos,
          "  got: " + show(got));
  }

  // HALT arrives while the heartbeat prints: it acts between the two heartbeat outputs.
  quiesce();
  send("FWD\n");
  pass();
  takeReplies();
  {
    unsigned long target = lastHeartbeatMs + HEARTBEAT_INTERVAL_MS;
    hbHookArmed = true;
    while (fakeMillis < target - 1) {
      fakeMillis++;
      if (fakeMillis % 100 == 0) Serial.rx += "FWD\n";
      loop();
    }
    fakeMillis++;
    loop();
    hbHookArmed = false;
    takeReplies();
    check("heartbeat: HALT sent as the heartbeat starts acts before the Serial1 heartbeat output",
          serial1HeartbeatStarted && motorsOffAtSerial1Heartbeat);
  }

  // MOSFET variant ---------------------------------------------------------------------------
  if (CHECK_MOSFET) {
    // BACK must never put PWM on a gate, from rest or from any motion state.
    const char* from[4] = {"HALT", "FWD", "LEFT", "RIGHT"};
    for (int i = 0; i < 4; i++) {
      quiesce();
      if (strcmp(from[i], "HALT")) {
        send(std::string(from[i]) + "\n");
        pass();
        takeReplies();
        advance(50);
      }
      size_t mark = pinLog.size();
      send("BACK\n");
      pass();
      bool noPwm = true;
      for (size_t k = mark; k < pinLog.size(); k++) {
        if (isEnablePin(pinLog[k].pin) && pinLog[k].val != 0) noPwm = false;
      }
      expectDrive(std::string("mosfet: BACK from ") + from[i] + " is refused: HALT pins, HALT reply cmd", "BACK", "cmd");
      check(std::string("mosfet: BACK from ") + from[i] + " never writes PWM to a gate", noPwm && pwmOf[ENA] == 0 &&
            pwmOf[ENB] == 0, pinText());
    }
    // Each token's exact gate pattern: left gate pin 5, right gate pin 6.
    const char* all[5] = {"FWD", "BACK", "LEFT", "RIGHT", "HALT"};
    for (int i = 0; i < 5; i++) {
      quiesce();
      send(std::string(all[i]) + "\n");
      pass();
      takeReplies();
      check(std::string("mosfet: ") + all[i] + " pin pattern", pinsAre(all[i]), pinText());
    }
    quiesce();
    // No direction pin was written high at any point in the whole run.
    bool dirHigh = false;
    for (size_t k = 0; k < pinLog.size(); k++) {
      if (!isEnablePin(pinLog[k].pin) && pinLog[k].val != 0) dirHigh = true;
    }
    check("mosfet: direction pins 22 to 25 were never written high in the whole run", !dirHigh);
  }

  // Whole run -----------------------------------------------------------------------------
  quiesce();
  expectPins("end: motors halted", "HALT");
  {
    char detail[80];
    snprintf(detail, sizeof detail, "  %d violation(s) in %lu motor pin writes\n", orderViolations,
             (unsigned long)pinLog.size());
    check("order: no direction pin was ever written while an enable was nonzero",
          orderViolations == 0 && !pinLog.empty(), detail);
  }
  check("mirror: Serial1 carried every sonar and heartbeat line and never a reply",
        mirrorViolations == 0 && sonarLines > 0 && heartbeatLines > 0);

  printf("%s: %d checks, %d failure(s)\n", failures ? "RED" : "GREEN", checks, failures);
  return failures ? 1 : 0;
}
