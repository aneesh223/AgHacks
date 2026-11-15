// Native check for the ESP32-CAM board block of mega_sonar.ino: the same
// sketch, compiled as if for ARDUINO_ARCH_ESP32, driving two low side MOSFET
// gates (left GPIO13, right GPIO14, DESIGN) forward only. Arduino stubs with
// a fake clock and a log of every pin call; then the real sketch is included
// unchanged. Run every native check from the repo root:
//   bash firmware/arduino/tests/run_native_checks.sh
// or this one by hand:
//   c++ -std=c++11 -o /private/tmp/esp32_drive_check firmware/arduino/tests/esp32_drive_check.cpp && /private/tmp/esp32_drive_check
// Exit 0 means every check passed. No hardware: a PASS says nothing about a
// real ESP32-CAM, a real MOSFET, a real motor, or real timing.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>

#define ARDUINO_ARCH_ESP32 1
#define OUTPUT 1
#define INPUT 0
#define LOW 0
#define HIGH 1

// Expected gate pins and duty (DESIGN). Keep in step with the ESP32 gate pin
// block at the top of the sketch.
static const int LEFT_GATE = 13, RIGHT_GATE = 14;
static const int DRIVE = 150, TURN = 140;  // out of 255

// Pin model ------------------------------------------------------------------

enum { PIN_COUNT = 70 };
static int modeOf[PIN_COUNT];
static int dutyOf[PIN_COUNT];
static std::vector<int> touchedPins;   // every pin any pin call named
static bool beginSeen = false;
static bool gatesLowAtBegin = false;
static int serial1Begins = 0;
static int pulseCalls = 0;
static int gateWritesBeforeOutput = 0;  // a write to a gate that was not yet an output
static bool inSetup = true;
// Which peripheral owns each pin, as in the ESP32 Arduino core 3.x: pinMode puts a
// pin on the GPIO bus, analogWrite detaches it and attaches LEDC, and digitalWrite
// on a pin that is not on the GPIO bus does nothing (esp32-hal-gpio.c, core 3.3.12).
enum { BUS_NONE = 0, BUS_GPIO = 1, BUS_LEDC = 2 };
static int busOf[PIN_COUNT];
static int ignoredGateWrites = 0;        // digitalWrite on a gate the core would ignore
static bool gpioLowBeforeLedc[PIN_COUNT]; // pinMode OUTPUT then digitalWrite LOW before the first analogWrite
static int gateHighDuringBoot = 0;       // a nonzero write to a gate before setup() returned

static bool isGate(int pin) { return pin == LEFT_GATE || pin == RIGHT_GATE; }
static void touch(int pin) { touchedPins.push_back(pin); }
static bool gatesOutputLow() {
  return modeOf[LEFT_GATE] == OUTPUT && modeOf[RIGHT_GATE] == OUTPUT && dutyOf[LEFT_GATE] == 0 &&
         dutyOf[RIGHT_GATE] == 0;
}

// Arduino stubs --------------------------------------------------------------

static unsigned long fakeMillis = 0;

void pinMode(int pin, int mode) { touch(pin); modeOf[pin] = mode; busOf[pin] = BUS_GPIO; }
void digitalWrite(int pin, int val) {
  touch(pin);
  if (isGate(pin) && modeOf[pin] != OUTPUT) gateWritesBeforeOutput++;
  if (busOf[pin] != BUS_GPIO) {  // the real core ignores it
    if (isGate(pin)) ignoredGateWrites++;
    return;
  }
  if (isGate(pin) && inSetup && val) gateHighDuringBoot++;
  if (isGate(pin) && modeOf[pin] == OUTPUT && !val) gpioLowBeforeLedc[pin] = true;
  dutyOf[pin] = val ? 255 : 0;
}
void analogWrite(int pin, int val) {  // the ESP32 core attaches the pin as an output
  touch(pin);
  modeOf[pin] = OUTPUT;
  busOf[pin] = BUS_LEDC;
  if (isGate(pin) && inSetup && val) gateHighDuringBoot++;
  dutyOf[pin] = val;
}
void delay(unsigned long ms) { fakeMillis += ms; }
void delayMicroseconds(unsigned int) {}
unsigned long millis() { return fakeMillis; }
unsigned long pulseIn(int, int, unsigned long) { pulseCalls++; return 0; }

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
  std::string out, rx;
  size_t rxPos = 0;
  void begin(long b) {
    baud = b;
    if (id == 1) { serial1Begins++; return; }
    if (!beginSeen) { beginSeen = true; gatesLowAtBegin = gatesOutputLow(); }
  }
  int available() { return (int)(rx.size() - rxPos); }
  int read() { return rxPos < rx.size() ? (unsigned char)rx[rxPos++] : -1; }
  size_t write(uint8_t c) override { out.push_back((char)c); return 1; }
};

HardwareSerial Serial;
HardwareSerial Serial1;
static struct Serial1Id { Serial1Id() { Serial1.id = 1; } } serial1Id;

// Arduino adds prototypes for .ino files; a native build needs them.
void printHeartbeat(unsigned long nowMs);

// run_native_checks.sh also builds this against edited copies of the sketch.
#ifndef CHECK_SKETCH
#define CHECK_SKETCH "../mega_sonar/mega_sonar.ino"
#endif
#include CHECK_SKETCH

// Harness --------------------------------------------------------------------

static int checks = 0, failures = 0;
static void check(const std::string& name, bool ok, const std::string& detail = "") {
  checks++;
  printf("%s %s\n", ok ? "PASS" : "FAIL", name.c_str());
  if (!ok) { failures++; if (!detail.empty()) printf("  %s\n", detail.c_str()); }
}

// Replies printed since the last call, heartbeat lines removed and counted.
static int heartbeats = 0;
static std::vector<unsigned long> heartbeatTimes;  // t_ms of each heartbeat line
static std::string takeReplies() {
  std::string replies;
  size_t pos = 0;
  while (pos < Serial.out.size()) {
    size_t end = Serial.out.find("\r\n", pos);
    size_t len = end == std::string::npos ? Serial.out.size() - pos : end + 2 - pos;
    std::string line = Serial.out.substr(pos, len);
    pos += len;
    if (line.compare(0, 19, "{\"type\":\"heartbeat\"") == 0) {
      heartbeats++;
      heartbeatTimes.push_back(strtoul(line.c_str() + 27, nullptr, 10));
    } else {
      replies += line;
    }
  }
  Serial.out.clear();
  return replies;
}
static std::string reply(const char* type, unsigned long t, const char* state, const char* cause) {
  char b[200];
  snprintf(b, sizeof b, "{\"type\":\"%s\",\"t_ms\":%lu,\"state\":\"%s\",\"cause\":\"%s\"}\r\n", type, t, state, cause);
  return b;
}
static void expectReplies(const std::string& name, const std::string& expected) {
  std::string got = takeReplies();
  check(name, got == expected, "expected " + expected + " got " + got);
}
static bool gatesAre(int l, int r) {
  return modeOf[LEFT_GATE] == OUTPUT && modeOf[RIGHT_GATE] == OUTPUT && dutyOf[LEFT_GATE] == l &&
         dutyOf[RIGHT_GATE] == r;
}
static void send(const std::string& s) { Serial.rx += s; }
static void pass() { loop(); }
static void advance(unsigned long ms) { for (unsigned long i = 0; i < ms; i++) { fakeMillis++; pass(); } }

int main() {
  setup();
  inSetup = false;
  check("boot: no gate is ever driven high during setup()", gateHighDuringBoot == 0);
  check("boot: both gates are OUTPUT and LOW before Serial.begin", beginSeen && gatesLowAtBegin);
  check("boot: no gate write before the gate is an output", gateWritesBeforeOutput == 0);
  check("boot: each gate is made an OUTPUT and written LOW on the GPIO bus before LEDC takes it",
        gpioLowBeforeLedc[LEFT_GATE] && gpioLowBeforeLedc[RIGHT_GATE]);
  check("boot: Serial at 115200 (UART0)", Serial.baud == 115200);
  check("boot: Serial1 is never started", serial1Begins == 0);
  expectReplies("boot replies: decision HOLD then drive HALT, cause boot",
                reply("decision", fakeMillis, "HOLD", "boot") + reply("drive", fakeMillis, "HALT", "boot"));

  send("FWD\n"); pass();
  check("FWD: both gates at DRIVE", gatesAre(DRIVE, DRIVE));
  expectReplies("FWD reply", reply("drive", fakeMillis, "FWD", "cmd"));
  send("LEFT\n"); pass();
  check("LEFT: right gate only, at TURN", gatesAre(0, TURN));
  expectReplies("LEFT reply", reply("drive", fakeMillis, "LEFT", "cmd"));
  send("RIGHT\n"); pass();
  check("RIGHT: left gate only, at TURN", gatesAre(TURN, 0));
  expectReplies("RIGHT reply", reply("drive", fakeMillis, "RIGHT", "cmd"));
  send("HALT\n"); pass();
  check("HALT: both gates off", gatesAre(0, 0));
  expectReplies("HALT reply", reply("drive", fakeMillis, "HALT", "cmd"));
  send("FWD\n"); pass(); takeReplies();
  send("BACK\n"); pass();
  check("BACK refused: both gates off", gatesAre(0, 0));
  expectReplies("BACK refused: reply drive HALT cmd", reply("drive", fakeMillis, "HALT", "cmd"));
  send("FWD\r\n"); pass();
  check("one trailing CR tolerated", gatesAre(DRIVE, DRIVE));
  takeReplies();

  // Deadman: 500 ms with no drive token while moving.
  unsigned long t0 = fakeMillis;
  advance(499);
  check("deadman: still moving 499 ms after FWD", gatesAre(DRIVE, DRIVE));
  takeReplies();
  advance(1);
  check("deadman: gates off at 500 ms", gatesAre(0, 0));
  expectReplies("deadman reply", reply("drive", t0 + 500, "HALT", "deadman"));

  // Watchdog: 1000 ms with no decision token or PING falls to HOLD.
  send("TREAT\n"); pass();
  unsigned long t1 = fakeMillis;
  expectReplies("TREAT reply", reply("decision", t1, "TREAT", "cmd"));
  advance(999);
  expectReplies("watchdog: no reply before 1000 ms", "");
  advance(1);
  expectReplies("watchdog: HOLD at 1000 ms", reply("decision", t1 + 1000, "HOLD", "watchdog"));
  send("PING\n"); pass();
  expectReplies("PING: no reply", "");

  // Bad and oversize lines halt the gates.
  send("FWD\n"); pass(); takeReplies();
  send("XYZ\n"); pass();
  check("bad line: gates off", gatesAre(0, 0));
  expectReplies("bad line: drive HALT and decision HOLD, cause bad_line",
                reply("drive", fakeMillis, "HALT", "bad_line") + reply("decision", fakeMillis, "HOLD", "bad_line"));
  send("FWD\n"); pass(); takeReplies();
  send("ABCDEFGHIJKLMNOPQ");  // 17 bytes, no LF yet
  pass();
  check("oversize line: gates off before its LF", gatesAre(0, 0));
  send("\n"); pass(); takeReplies();

  // Heartbeat on Serial every 250 ms (DESIGN, owner decision Sat Nov 14 22:55);
  // nothing else of the Mega's telemetry. The Mega build stays at 1 Hz
  // (drive_contract_check.cpp).
  heartbeats = 0;
  heartbeatTimes.clear();
  advance(3000);
  takeReplies();
  check("heartbeat lines on Serial every 250 ms (12 in 3 s)", heartbeats == 12,
        "got " + std::to_string(heartbeats));
  bool evenly = heartbeatTimes.size() >= 2;
  for (size_t i = 1; i < heartbeatTimes.size(); i++) evenly = evenly && heartbeatTimes[i] - heartbeatTimes[i - 1] == 250;
  check("heartbeat gap exactly 250 ms on a quiet link", evenly);
  check("no sonar ping (pulseIn never called)", pulseCalls == 0);
  check("nothing printed on Serial1", Serial1.out.empty());
  check("no sonar line on Serial", Serial.out.find("\"sonar\"") == std::string::npos);

  bool onlyGates = true;
  for (int p : touchedPins) if (!isGate(p)) { onlyGates = false; printf("  touched pin %d\n", p); }
  check("no pin call on any pin but GPIO13 and GPIO14 (none on 22 to 25, 9 or 10)", onlyGates);
  check("no digitalWrite on a gate after LEDC took it (the core would ignore it)", ignoredGateWrites == 0);

  printf("%s: %d checks, %d failed (ESP32-CAM board block, native, no hardware)\n",
         failures ? "RED" : "GREEN", checks, failures);
  return failures ? 1 : 0;
}
