/*
 * host_api_probe.ino
 * Test fixture for firmware/arduino/tests/test_host_mega.py. NOT rover
 * firmware: never upload it to a board.
 *
 * It calls the Arduino functions that host_mega.cpp stubs (serial input,
 * every print overload, pin writes, pulseIn), so the stubs and the pseudo
 * terminal bridge are exercised before the real sketch depends on them.
 * It speaks its own tiny line protocol, not the rover contract.
 *
 * Host lines, LF terminated:
 *   pins    writes the pins below, replies "pins ok <digitalRead of DIR_PIN>"
 *   print   replies one line built from the print and write overloads
 *   pulse   replies "pulse <pulseIn microseconds>"
 *   other   replies "got <byte count> <hex of the bytes before the LF>"
 */

const uint8_t PWM_PIN = 5;
const uint8_t DIR_PIN = 22;
const uint8_t PULLUP_PIN = 2;
const uint8_t ECHO_PIN = 10;

char line[40];
uint8_t lineLen = 0;

void setup() {
  pinMode(PWM_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  pinMode(PULLUP_PIN, INPUT_PULLUP);
  Serial.begin(115200);
  Serial1.begin(115200);
  while (!Serial) {
  }
  Serial.println(F("probe ready"));
  Serial1.println("probe serial1");
}

void loop() {
  while (Serial.available() > 0) {
    int peeked = Serial.peek();
    int c = Serial.read();
    if (peeked != c) {
      Serial.println("peek mismatch");
    }
    if (c == '\n') {
      handleLine();
      lineLen = 0;
    } else if (lineLen < sizeof(line)) {
      line[lineLen++] = (char)c;
    }
  }
}

bool lineIs(const char *word) {
  return lineLen == strlen(word) && memcmp(line, word, lineLen) == 0;
}

void handleLine() {
  if (lineIs("pins")) {
    digitalWrite(DIR_PIN, HIGH);
    analogWrite(PWM_PIN, 150);
    Serial.print("pins ok ");
    Serial.println(digitalRead(DIR_PIN));
  } else if (lineIs("print")) {
    Serial.print('c');
    Serial.print(' ');
    Serial.print(-7);
    Serial.print(' ');
    Serial.print(7U);
    Serial.print(' ');
    Serial.print(-70000L);
    Serial.print(' ');
    Serial.print(70000UL);
    Serial.print(' ');
    Serial.print(132.25, 1);
    Serial.print(' ');
    Serial.print(3.14159f);
    Serial.print(' ');
    Serial.print(255, HEX);
    Serial.print(' ');
    Serial.write('w');
    Serial.write("xy");
    Serial.write((const uint8_t *)"z!", 1);
    Serial.println();
    Serial.flush();
  } else if (lineIs("pulse")) {
    Serial.print("pulse ");
    Serial.println(pulseIn(ECHO_PIN, HIGH, 30000UL));
  } else {
    Serial.print("got ");
    Serial.print(lineLen);
    Serial.print(' ');
    for (uint8_t i = 0; i < lineLen; i++) {
      uint8_t b = (uint8_t)line[i];
      if (b < 16) {
        Serial.print('0');
      }
      Serial.print(b, HEX);
    }
    Serial.println();
  }
}
