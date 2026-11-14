/*
 * mega_sonar.ino
 * BiteCount Auto: HC-SR04 ultrasonic ranging node on an Elegoo Mega 2560 R3.
 *
 * The Mega is a sensor hub, not a rover brain. It pings the HC-SR04 ten
 * times a second and prints one JSON line per reading over USB Serial.
 * The MacBook bridge (bridge.py) reads those lines and serves them to the
 * phones over Wi-Fi. The phones are the brains; the cart is pushed by hand.
 *
 * UNTESTED ON HARDWARE: this sketch has not yet run on the real Mega.
 * Upload it, open the Serial Monitor at 115200 baud, and confirm JSON
 * lines appear before trusting anything downstream.
 *
 * Wiring (see README.md for the ASCII diagram):
 *   HC-SR04 VCC  -> Mega 5V
 *   HC-SR04 GND  -> Mega GND
 *   HC-SR04 TRIG -> Mega digital pin 9
 *   HC-SR04 ECHO -> Mega digital pin 10
 * Both boards are 5V logic, so no level shifting is needed (PROVED,
 * HC-SR04 datasheet operating voltage 5V DC, Mega 2560 logic level 5V).
 * Do not power the HC-SR04 from 3.3V; it needs 5V to ping.
 *
 * ESP32-CAM link: every JSON line is also mirrored to Serial1 (TX1 pin 18)
 * at 115200 baud. USB Serial stays the Mac bridge fallback. Mega TX1 is 5V
 * and the ESP32-CAM RX (GPIO13) is 3.3V: a level shift on that line, the
 * 1.8k/3.3k divider in ../../esp32cam/README.md, is REQUIRED. Never wire
 * Mega TX1 straight into the ESP32-CAM.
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
 */

#if defined(ARDUINO_ARCH_ESP32)
// ESP32-CAM (AI-Thinker) running this sketch directly, no Mega.
// GPIO13/14 are free when the microSD card is unused. Avoid GPIO0
// (boot/flash-mode strap, camera clock), GPIO16 (PSRAM chip select),
// GPIO1/3 (USB serial), GPIO6-11 (flash), GPIO12 (strap), GPIO4 (LED).
// ECHO is a 5V output: put a 1k/2k divider between ECHO and GPIO13.
const int TRIG_PIN = 14;
const int ECHO_PIN = 13;
#else
// Mega 2560: matches header wiring. Pin 0 is RX0 (USB serial/upload).
const int TRIG_PIN = 9;
const int ECHO_PIN = 10;
#endif

const unsigned long MEASURE_INTERVAL_MS = 100;   // 10 Hz, DESIGN
const unsigned long HEARTBEAT_INTERVAL_MS = 1000; // 1 Hz, DESIGN
const unsigned long PULSE_TIMEOUT_US = 30000;     // DESIGN, see header
const float MIN_CM = 2.0;    // PROVED, datasheet minimum range
const float MAX_CM = 400.0;  // PROVED, datasheet maximum range

unsigned long lastMeasureMs = 0;
unsigned long lastHeartbeatMs = 0;
unsigned long readingCount = 0;
unsigned long validCount = 0;

void setup() {
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
  Serial.begin(115200);
  Serial1.begin(115200);  // TX1 pin 18 to ESP32-CAM, through the divider
  // Give the serial link a moment to settle before the first line.
  delay(500);
}

void loop() {
  unsigned long now = millis();

  if (now - lastMeasureMs >= MEASURE_INTERVAL_MS) {
    lastMeasureMs = now;
    measureOnce(now);
  }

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

// 1 Hz heartbeat so the bridge can tell a live board from a dead link.
void printHeartbeat(unsigned long nowMs) {
  printHeartbeatTo(Serial, nowMs);
  printHeartbeatTo(Serial1, nowMs);
}
