// Native check: does mega_sonar.ino mirror every JSON line to Serial1?
// Minimal Arduino stubs, then the real sketch is included unchanged.
// Run from the repo root:
//   c++ -std=c++11 -o /private/tmp/serial1_mirror_check firmware/arduino/tests/serial1_mirror_check.cpp && /private/tmp/serial1_mirror_check
// Exit 0 means the boot replies went to USB only, and USB and Serial1
// carried identical lines for a valid reading, a timeout (null) reading,
// and a heartbeat. No hardware. The host protocol and the motor pins are
// checked in drive_contract_check.cpp.

#include <cstdio>
#include <cstring>
#include <cstdint>
#include <string>

#define OUTPUT 1
#define INPUT 0
#define LOW 0
#define HIGH 1

static unsigned long fakePulseUs = 0;
void pinMode(int, int) {}
void digitalWrite(int, int) {}
void analogWrite(int, int) {}
void delay(unsigned long) {}
void delayMicroseconds(unsigned int) {}
unsigned long millis() { return 0; }
unsigned long pulseIn(int, int, unsigned long) { return fakePulseUs; }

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
  std::string out;
  void begin(long b) { baud = b; }
  int available() { return 0; }  // the host sends nothing in this check
  int read() { return -1; }
  size_t write(uint8_t c) override { out.push_back((char)c); return 1; }
};

HardwareSerial Serial;
HardwareSerial Serial1;

// Arduino adds prototypes for .ino files; a native build needs them.
void measureOnce(unsigned long nowMs);
void printHeartbeat(unsigned long nowMs);

#include "../mega_sonar/mega_sonar.ino"

static int failures = 0;

static void check(const char* name, const std::string& expectUsb) {
  bool usbOk = Serial.out == expectUsb;
  bool mirrorOk = Serial1.out == Serial.out;
  printf("%s %s\n  USB:     %s  Serial1: %s", (usbOk && mirrorOk) ? "PASS" : "FAIL", name,
         Serial.out.c_str(), Serial1.out.empty() ? "(nothing)\n" : Serial1.out.c_str());
  if (!usbOk) printf("  USB expected: %s", expectUsb.c_str());
  if (!usbOk || !mirrorOk) failures++;
  Serial.out.clear();
  Serial1.out.clear();
}

int main() {
  setup();
  bool beginOk = Serial.baud == 115200 && Serial1.baud == 115200;
  printf("%s begin: Serial %ld baud, Serial1 %ld baud\n", beginOk ? "PASS" : "FAIL", Serial.baud,
         Serial1.baud);
  if (!beginOk) failures++;

  // Contract boot replies (docs/INTERFACES.md section 1, PROPOSED): one
  // decision line (HOLD) then one drive line (HALT), both cause boot, on USB
  // only. Serial1 carries sonar and heartbeat lines and nothing else.
  const std::string bootLines = "{\"type\":\"decision\",\"t_ms\":0,\"state\":\"HOLD\",\"cause\":\"boot\"}\r\n"
                                "{\"type\":\"drive\",\"t_ms\":0,\"state\":\"HALT\",\"cause\":\"boot\"}\r\n";
  bool bootOk = Serial.out == bootLines && Serial1.out.empty();
  printf("%s boot replies, USB only\n  USB:     %s  Serial1: %s", bootOk ? "PASS" : "FAIL",
         Serial.out.empty() ? "(nothing)\n" : Serial.out.c_str(),
         Serial1.out.empty() ? "(nothing)\n" : Serial1.out.c_str());
  if (!bootOk) failures++;
  Serial.out.clear();
  Serial1.out.clear();

  fakePulseUs = 7685;  // 7685 / 58.0 = 132.5 cm, inside 2 to 400 cm
  measureOnce(123450);
  check("valid reading", "{\"type\":\"sonar\",\"t_ms\":123450,\"distance_cm\":132.5,\"valid\":true}\r\n");

  fakePulseUs = 0;  // pulseIn timeout: no echo
  measureOnce(123550);
  check("timeout reading", "{\"type\":\"sonar\",\"t_ms\":123550,\"distance_cm\":null,\"valid\":false}\r\n");

  printHeartbeat(124000);
  check("heartbeat",
        "{\"type\":\"heartbeat\",\"t_ms\":124000,\"uptime_s\":124,\"readings\":2,\"valid_readings\":1}\r\n");

  printf("%s: %d failure(s)\n", failures ? "RED" : "GREEN", failures);
  return failures ? 1 : 0;
}
