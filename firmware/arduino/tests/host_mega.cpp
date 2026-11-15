// host_mega.cpp: run the real Mega sketch on this computer, in real time.
//
// Arduino stubs first, then the real sketch is included unchanged, then a
// main() that calls setup() once and loop() forever. Build it with
//   bash firmware/arduino/tests/build_host_mega.sh OUT_DIR [SKETCH_DIR]
// (arduino-cli adds the function prototypes an .ino file needs), and put
// it behind a pseudo terminal with host_mega_pty.py so the laptop tools
// can open it like a serial port. firmware/arduino/TEST.md says what this
// proves. Short version: sketch logic on a host clock, SYNTHETIC. Nothing
// about pins, motors, AVR timing or the real serial port. UNTESTED on
// hardware.
//
// What the stubs do:
//   millis(), micros()   monotonic host clock, zero when the program starts
//   delay(), delayMicroseconds()   really sleep
//   Serial               reads stdin without blocking, writes stdout unbuffered
//   Serial1              no input; output is discarded, or appended to the
//                        file named by HOST_MEGA_SERIAL1_LOG
//   Serial2, Serial3     no input, output discarded
//   pulseIn()            returns at once with the echo time for the distance
//                        in HOST_MEGA_DISTANCE_CM (default 300, DESIGN; 58
//                        microseconds per cm, PROVED, HC-SR04 datasheet).
//                        0, or an echo longer than the timeout, returns 0:
//                        no echo. A real pulseIn blocks for the echo time,
//                        up to its timeout; set HOST_MEGA_PULSE_BLOCK=1 to
//                        sleep that long here too.
//   pinMode(), digitalWrite(), analogWrite()   each call appends one JSON
//                        line to the file named by HOST_MEGA_PIN_LOG:
//                        {"t_ms":1234,"op":"analogWrite","pin":5,"value":150}
//                        t_ms is millis(). pinMode value: INPUT 0, OUTPUT 1,
//                        INPUT_PULLUP 2, as on the AVR core.
//   digitalRead()        the last value written to that pin, else LOW
//   analogRead()         0
//
// Known differences from the board (none of them is checked here):
//   int is 16 bit on the AVR and 32 bit here; unsigned long is 32 bit there
//   and 64 bit here; double is 32 bit there (PROVED, avr-gcc type sizes).
//   Overflow and millis() wrap are not reproduced. The AVR keeps at most 63
//   unread serial bytes (PROVED, arduino:avr 1.8.8 HardwareSerial.h, 64 byte
//   ring) and drops the rest; the stdin pipe here drops nothing. loop() runs
//   once per 200 microseconds (DESIGN) here, not at AVR speed. A sketch
//   global named like a C library function (index, time, read, write, pause,
//   link, y1) will not compile here. Not stubbed: String, the timed Stream
//   readers (readBytesUntil, parseInt), interrupts, timers, EEPROM, Servo,
//   avr/wdt.h.

#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>

#include <fcntl.h>
#include <poll.h>
#include <unistd.h>

#define LOW 0
#define HIGH 1
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 13
#define DEC 10
#define HEX 16
#define OCT 8
#define BIN 2
#define PROGMEM
#define PSTR(s) (s)
#define pgm_read_byte(p) (*(const uint8_t *)(p))

typedef uint8_t byte;
typedef bool boolean;
typedef unsigned int word;

// Analog pin numbers of the Mega 2560 (PROVED, arduino:avr mega pins_arduino.h).
enum { A0 = 54, A1, A2, A3, A4, A5, A6, A7, A8, A9, A10, A11, A12, A13, A14, A15 };

class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper *>(s))

// Host side state. Everything the sketch does not call lives in this
// namespace so it cannot collide with a sketch name.
namespace hostmega {

const unsigned long LOOP_SLEEP_US = 200;  // DESIGN, see the header
const int PIN_COUNT = 256;

uint64_t nowUs() {
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000000ULL + (uint64_t)ts.tv_nsec / 1000ULL;
}

const uint64_t bootUs = nowUs();
double distanceCm = 300.0;  // DESIGN default
bool pulseBlocks = false;
int pinLogFd = -1;
int pinValue[PIN_COUNT];

void sleepUs(uint64_t us) {
  struct timespec ts;
  ts.tv_sec = (time_t)(us / 1000000ULL);
  ts.tv_nsec = (long)(us % 1000000ULL) * 1000L;
  while (nanosleep(&ts, &ts) != 0 && errno == EINTR) {
  }
}

void writeAll(int fd, const uint8_t *buf, size_t n) {
  while (n > 0) {
    ssize_t done = ::write(fd, buf, n);
    if (done < 0) {
      if (errno == EINTR) continue;
      if (errno == EAGAIN) {
        sleepUs(100);
        continue;
      }
      _exit(0);  // the reader is gone: nothing left to talk to
    }
    buf += done;
    n -= (size_t)done;
  }
}

int openAppend(const char *name) {
  const char *path = getenv(name);
  if (path == NULL || path[0] == 0) return -1;
  int fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
  if (fd < 0) {
    fprintf(stderr, "host_mega: cannot open %s=%s: %s\n", name, path, strerror(errno));
    exit(2);
  }
  return fd;
}

void pinLog(const char *op, int pin, int value);

}  // namespace hostmega

// Time ---------------------------------------------------------------------

unsigned long micros() { return (unsigned long)(hostmega::nowUs() - hostmega::bootUs); }
unsigned long millis() { return (unsigned long)((hostmega::nowUs() - hostmega::bootUs) / 1000ULL); }
void delay(unsigned long ms) { hostmega::sleepUs((uint64_t)ms * 1000ULL); }
void delayMicroseconds(unsigned int us) { hostmega::sleepUs(us); }
void yield() {}
void noInterrupts() {}
void interrupts() {}

// Pins ---------------------------------------------------------------------

void hostmega::pinLog(const char *op, int pin, int value) {
  if (pinLogFd < 0) return;
  char line[96];
  int n = snprintf(line, sizeof line, "{\"t_ms\":%lu,\"op\":\"%s\",\"pin\":%d,\"value\":%d}\n",
                   millis(), op, pin, value);
  writeAll(pinLogFd, (const uint8_t *)line, (size_t)n);
}

void pinMode(uint8_t pin, uint8_t mode) { hostmega::pinLog("pinMode", pin, mode); }

void digitalWrite(uint8_t pin, uint8_t value) {
  hostmega::pinValue[pin] = value ? HIGH : LOW;
  hostmega::pinLog("digitalWrite", pin, value);
}

int digitalRead(uint8_t pin) { return hostmega::pinValue[pin]; }

void analogWrite(uint8_t pin, int value) { hostmega::pinLog("analogWrite", pin, value); }

int analogRead(uint8_t) { return 0; }

unsigned long pulseIn(uint8_t, uint8_t, unsigned long timeoutUs = 1000000UL) {
  unsigned long echoUs = 0;
  if (hostmega::distanceCm > 0.0) {
    echoUs = (unsigned long)(hostmega::distanceCm * 58.0 + 0.5);
  }
  if (echoUs > timeoutUs) echoUs = 0;
  if (hostmega::pulseBlocks) hostmega::sleepUs(echoUs ? echoUs : timeoutUs);
  return echoUs;
}

unsigned long pulseInLong(uint8_t pin, uint8_t state, unsigned long timeoutUs = 1000000UL) {
  return pulseIn(pin, state, timeoutUs);
}

long map(long x, long inMin, long inMax, long outMin, long outMax) {
  return (x - inMin) * (outMax - outMin) / (inMax - inMin) + outMin;
}

// Print, Stream, HardwareSerial ----------------------------------------------

class Print {
 public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  virtual size_t write(const uint8_t *buf, size_t n) {
    size_t done = 0;
    while (n--) done += write(*buf++);
    return done;
  }
  size_t write(const char *s) { return s ? write((const uint8_t *)s, strlen(s)) : 0; }
  size_t write(const char *buf, size_t n) { return write((const uint8_t *)buf, n); }
  virtual void flush() {}

  size_t print(const char *s) { return write(s); }
  size_t print(const __FlashStringHelper *s) { return write(reinterpret_cast<const char *>(s)); }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(unsigned char v, int base = DEC) { return print((unsigned long)v, base); }
  size_t print(int v, int base = DEC) { return print((long)v, base); }
  size_t print(unsigned int v, int base = DEC) { return print((unsigned long)v, base); }
  size_t print(long v, int base = DEC) {
    if (base == 0) return write((uint8_t)v);
    if (base == 10 && v < 0) return print('-') + number(0UL - (unsigned long)v, 10);
    // Other bases print the 32 bit pattern, as a long is 32 bit on the AVR.
    return number(base == 10 ? (unsigned long)v : (unsigned long)(uint32_t)v, base);
  }
  size_t print(unsigned long v, int base = DEC) {
    return base == 0 ? write((uint8_t)v) : number(v, base);
  }
  // Same method as the AVR core: add half of the last digit, then cut. The
  // sums are done in float because a double is 32 bit on the AVR.
  size_t print(double v, int digits = 2) {
    float x = (float)v;
    if (std::isnan(x)) return print("nan");
    if (std::isinf(x)) return print("inf");
    if (x > 4294967040.0f || x < -4294967040.0f) return print("ovf");
    size_t n = 0;
    if (x < 0.0f) {
      n += print('-');
      x = -x;
    }
    float half = 0.5f;
    for (int i = 0; i < digits; i++) half /= 10.0f;
    x += half;
    unsigned long whole = (unsigned long)x;
    float rest = x - (float)whole;
    n += print(whole);
    if (digits > 0) n += print('.');
    while (digits-- > 0) {
      rest *= 10.0f;
      unsigned int digit = (unsigned int)rest;
      n += print(digit);
      rest -= (float)digit;
    }
    return n;
  }

  size_t println() { return write("\r\n"); }
  size_t println(const char *s) { return print(s) + println(); }
  size_t println(const __FlashStringHelper *s) { return print(s) + println(); }
  size_t println(char c) { return print(c) + println(); }
  size_t println(unsigned char v, int base = DEC) { return print(v, base) + println(); }
  size_t println(int v, int base = DEC) { return print(v, base) + println(); }
  size_t println(unsigned int v, int base = DEC) { return print(v, base) + println(); }
  size_t println(long v, int base = DEC) { return print(v, base) + println(); }
  size_t println(unsigned long v, int base = DEC) { return print(v, base) + println(); }
  size_t println(double v, int digits = 2) { return print(v, digits) + println(); }

 private:
  size_t number(unsigned long v, int base) {
    char buf[8 * sizeof(unsigned long) + 1];
    char *p = buf + sizeof buf - 1;
    *p = 0;
    if (base < 2) base = 10;
    do {
      unsigned long digit = v % (unsigned long)base;
      v /= (unsigned long)base;
      *--p = (char)(digit < 10 ? '0' + digit : 'A' + digit - 10);
    } while (v);
    return write(p);
  }
};

class Stream : public Print {
 public:
  virtual int available() = 0;
  virtual int read() = 0;
  virtual int peek() = 0;
};

class HardwareSerial : public Stream {
 public:
  int hostInFd;   // -1: no input
  int hostOutFd;  // -1: output discarded
  unsigned long hostBaud;

  HardwareSerial(int inFd, int outFd) : hostInFd(inFd), hostOutFd(outFd), hostBaud(0), len_(0) {}

  void begin(unsigned long baud, uint8_t = 0) { hostBaud = baud; }
  void end() {}
  operator bool() { return true; }
  int availableForWrite() { return 63; }

  int available() override {
    fill();
    return (int)len_;
  }
  int peek() override {
    fill();
    return len_ ? rx_[0] : -1;
  }
  int read() override {
    fill();
    if (!len_) return -1;
    int c = rx_[0];
    memmove(rx_, rx_ + 1, --len_);
    return c;
  }

  using Print::write;
  size_t write(uint8_t c) override { return write(&c, 1); }
  size_t write(const uint8_t *buf, size_t n) override {
    if (hostOutFd >= 0) hostmega::writeAll(hostOutFd, buf, n);
    return n;
  }
  // As on the AVR core, so write(0) and write(65) pick the byte overload.
  size_t write(unsigned long v) { return write((uint8_t)v); }
  size_t write(long v) { return write((uint8_t)v); }
  size_t write(unsigned int v) { return write((uint8_t)v); }
  size_t write(int v) { return write((uint8_t)v); }

 private:
  uint8_t rx_[64];
  size_t len_;

  // Take what is waiting, never block. End of input (a closed pipe) just
  // means no more host bytes; the sketch keeps running.
  void fill() {
    if (hostInFd < 0 || len_ == sizeof rx_) return;
    struct pollfd p;
    p.fd = hostInFd;
    p.events = POLLIN;
    p.revents = 0;
    if (poll(&p, 1, 0) <= 0 || !(p.revents & (POLLIN | POLLHUP))) return;
    ssize_t n = ::read(hostInFd, rx_ + len_, sizeof rx_ - len_);
    if (n > 0) {
      len_ += (size_t)n;
    } else if (n == 0) {
      hostInFd = -1;
    }
  }
};

HardwareSerial Serial(0, 1);
HardwareSerial Serial1(-1, -1);
HardwareSerial Serial2(-1, -1);
HardwareSerial Serial3(-1, -1);

// These come last because they are macros on the AVR core too, and they
// would break the standard headers above.
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define abs(x) ((x) > 0 ? (x) : -(x))
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))

// The real sketch ------------------------------------------------------------

#ifndef HOST_MEGA_SKETCH
#error "Build with firmware/arduino/tests/build_host_mega.sh: it sets HOST_MEGA_SKETCH."
#endif
#include HOST_MEGA_SKETCH

int main() {
  const char *cm = getenv("HOST_MEGA_DISTANCE_CM");
  if (cm != NULL && cm[0] != 0) hostmega::distanceCm = atof(cm);
  const char *block = getenv("HOST_MEGA_PULSE_BLOCK");
  hostmega::pulseBlocks = block != NULL && block[0] == '1';
  hostmega::pinLogFd = hostmega::openAppend("HOST_MEGA_PIN_LOG");
  Serial1.hostOutFd = hostmega::openAppend("HOST_MEGA_SERIAL1_LOG");
  setup();
  for (;;) {
    loop();
    hostmega::sleepUs(hostmega::LOOP_SLEEP_US);
  }
}
