/*
 * esp32cam.ino
 * BiteCount Auto, Automation Challenge 1 (localization): ESP32-CAM node.
 * Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15 2026.
 * Finals Sun Nov 15, 1pm CT.
 *
 * UNTESTED ON HARDWARE: no code in this module has run on the real
 * ESP32-CAM or the real Mega yet. Do not present any number from this
 * module as measured until TEST.md has a filled-in table.
 *
 * What this board does, in one line: it is the robot's radio and second
 * eye for localization. It runs its own Wi-Fi access point, streams the
 * OV2640 camera as MJPEG, and bridges Mega sonar readings onto Wi-Fi so
 * the phones get a range input for the navigation integrity layer.
 *
 * No extra libraries beyond the ESP32 Arduino core and its bundled
 * esp_camera driver. The HTTP layer is a plain WiFiServer with a small
 * state machine, so a streaming viewer never blocks the sonar API.
 * No AsyncWebServer, no ArduinoJson: fewer dependencies, fewer ways
 * for Saturday morning to go wrong.
 *
 * Endpoints, all on port 80, all on the AP at 192.168.4.1 (DESIGN,
 * pinned by softAPConfig; 192.168.4.1 is also the ESP32 softAP default):
 *   GET /           tiny status page, refreshes every 2 seconds
 *   GET /stream     live MJPEG camera stream (multipart/x-mixed-replace)
 *   GET /api/sonar  latest Mega sonar reading plus short history,
 *                   same JSON shape as the Mac bridge (bridge.py), so
 *                   the phone app switches by changing only the base URL
 *
 * Mega link: Mega Serial1 (TX1 pin 18, RX1 pin 19) at 115200 baud,
 * wired to ESP32-CAM UART2, RX GPIO13, TX GPIO15. See README.md for the
 * pin choice and the rejections (GPIO12 is a strapping pin and must
 * NOT be used; GPIO0 is the camera clock and flash-mode pin; GPIO1/3
 * are the FTDI programming port; GPIO4 is the flash LED; GPIO16/17
 * are PSRAM). The Mega sketch (firmware/arduino/mega_sonar) mirrors its
 * JSON lines to Serial1. This sketch does NOT edit the Mega.
 *
 * LEVEL WARNING, read before wiring: the Mega TX1 line is 5V logic and
 * the ESP32-CAM RX pin is 3.3V logic. A resistive divider on the Mega
 * TX1 line is REQUIRED (1.8k/3.3k, about 3.2V out, COMPUTED). Wiring
 * 5V TX straight into GPIO13 can damage the ESP32-CAM. The reverse
 * direction (ESP32-CAM TX to Mega RX1) is direct: 3.3V clears the Mega
 * input-high threshold of 3.0V (PROVED, ATmega2560 datasheet, 0.6 x 5V).
 *
 * Fallback: if the camera fails to init, the AP and the sonar API
 * still come up. /stream then answers 503 and the status page shows
 * the camera as FAILED. A dead camera must never take down the radio.
 *
 * Numbers and labels:
 *   AP SSID BiteCountAuto: DESIGN. The AP password is not in the
 *   repo: it comes from wifi_secrets.h (ignored by git) through
 *   wifi_config.h, which stops the build unless it is 8 to 63
 *   characters (PROVED, WPA2 passphrase length).
 *   AP IP 192.168.4.1: PROVED, ESP32 softAP default, pinned explicitly.
 *   UART 115200 baud, 8N1: DESIGN, matches the Mega sketch.
 *   Stream 10 fps, max 2 simultaneous stream viewers: DESIGN.
 *   Sonar history 20 readings, line buffer 160 chars: DESIGN. Mega
 *   lines are about 70 to 90 chars, so 160 leaves headroom.
 *   Link timeout 2000 ms: DESIGN. No sonar line for 2 s means the
 *   Mega link is down even if the HTTP server still answers.
 *   Camera pins below: PROVED, esp32-camera AI-Thinker board config.
 *   XCLK 20 MHz, JPEG, SVGA with PSRAM else QVGA: DESIGN, follows the
 *   standard CameraWebServer example pattern.
 */

#include <WiFi.h>
#include <esp_camera.h>
#include "wifi_config.h"  // AP_SSID and AP_PASS; the password is in wifi_secrets.h

// ------------------------------------------------------------------
// Wi-Fi access point (DESIGN)
// ------------------------------------------------------------------
// AP_SSID and AP_PASS come from wifi_config.h.
static const int AP_CHANNEL = 1;               // DESIGN
static const int AP_MAX_CLIENTS = 8;           // DESIGN, 2 phones + laptop + spare
static const IPAddress AP_IP(192, 168, 4, 1);
static const IPAddress AP_GATEWAY(192, 168, 4, 1);
static const IPAddress AP_SUBNET(255, 255, 255, 0);
static const int HTTP_PORT = 80;

// ------------------------------------------------------------------
// Mega UART link: UART2, RX GPIO13, TX GPIO15, 115200 baud (DESIGN)
// Mega side is Serial1: TX1 pin 18, RX1 pin 19 (PROVED, Mega specs).
// ------------------------------------------------------------------
static const int MEGA_UART_NUM = 2;
static const int MEGA_UART_RX_PIN = 13;
static const int MEGA_UART_TX_PIN = 15;
static const long MEGA_BAUD = 115200;
HardwareSerial MegaSerial(MEGA_UART_NUM);

// ------------------------------------------------------------------
// Camera pins, AI-Thinker ESP32-CAM (PROVED, esp32-camera board config)
// ------------------------------------------------------------------
#define PWDN_GPIO_NUM 32
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM 0
#define SIOD_GPIO_NUM 26
#define SIOC_GPIO_NUM 27
#define Y9_GPIO_NUM 35
#define Y8_GPIO_NUM 34
#define Y7_GPIO_NUM 39
#define Y6_GPIO_NUM 36
#define Y5_GPIO_NUM 21
#define Y4_GPIO_NUM 19
#define Y3_GPIO_NUM 18
#define Y2_GPIO_NUM 5
#define VSYNC_GPIO_NUM 25
#define HREF_GPIO_NUM 23
#define PCLK_GPIO_NUM 22
#define FLASH_GPIO_NUM 4  // white flash LED, also the boot blink

// ------------------------------------------------------------------
// Sonar state: latest reading, short history, heartbeats
// ------------------------------------------------------------------
static const int SONAR_HISTORY_LEN = 20;   // DESIGN
static const int SONAR_LINE_MAX = 160;     // DESIGN, Mega lines are ~70-90 chars
static const unsigned long SONAR_LINK_TIMEOUT_MS = 2000;  // DESIGN

static char latestSonarLine[SONAR_LINE_MAX];
static char latestHeartbeatLine[SONAR_LINE_MAX];
static char sonarHistory[SONAR_HISTORY_LEN][SONAR_LINE_MAX];
static int historyHead = 0;   // next slot to write
static int historyCount = 0;  // readings stored, capped at SONAR_HISTORY_LEN
static bool haveSonar = false;
static bool haveHeartbeat = false;
static float latestDistanceCm = 0.0;
static bool latestValid = false;
static unsigned long latestMegaMs = 0;
static unsigned long lastSonarRxMs = 0;
static unsigned long lastHeartbeatRxMs = 0;
static unsigned long sonarLineCount = 0;
static unsigned long heartbeatCount = 0;
static unsigned long uartLineCount = 0;
static unsigned long uartOverflowCount = 0;

// UART line assembly buffer. Mega lines end with \r\n (println).
static char uartLine[SONAR_LINE_MAX];
static int uartLineLen = 0;
static bool uartDiscarding = false;  // true while skipping an overlong line

// ------------------------------------------------------------------
// Camera state
// ------------------------------------------------------------------
static bool cameraOK = false;
static const char* cameraFrameSize = "unknown";
static unsigned long framesServed = 0;
static unsigned long frameErrors = 0;

// ------------------------------------------------------------------
// HTTP server: plain WiFiServer, one request handled per loop pass.
// Stream clients live in slots so streaming never blocks /api/sonar.
// ------------------------------------------------------------------
WiFiServer server(HTTP_PORT);

static const int MAX_STREAM_CLIENTS = 2;  // DESIGN, MJPEG is heavy
static const unsigned long STREAM_FRAME_INTERVAL_MS = 100;  // 10 fps, DESIGN
struct StreamSlot {
  WiFiClient client;
  bool active = false;
  unsigned long lastFrameMs = 0;
};
static StreamSlot streamSlots[MAX_STREAM_CLIENTS];
static unsigned long streamStarts = 0;

// Forward declarations
void drainMegaUart();
void handleUartLine(const char* line);
void parseSonarValues(const char* line);
void pushHistory(const char* line);
bool initCamera();
void acceptClients();
void discardHeaders(WiFiClient& client);
void sendSonarApi(WiFiClient& client);
void sendStatusPage(WiFiClient& client);
void send404(WiFiClient& client);
void send503(WiFiClient& client, const char* message);
void startStream(WiFiClient client);
void serviceStreams();
bool sendOneFrame(StreamSlot& slot);
bool sonarLinkOk();

// ------------------------------------------------------------------
// Setup: blink, Mega UART, camera (non-fatal if it fails), AP, server.
// ------------------------------------------------------------------
void setup() {
  Serial.begin(115200);  // FTDI console, also the USB debug port
  delay(500);
  Serial.println();
  Serial.println("BiteCountAuto ESP32-CAM starting. UNTESTED ON HARDWARE.");

  // Boot blink on the flash LED: one short blink means the sketch runs.
  // Useful on the cart, where there is no serial monitor to look at.
  pinMode(FLASH_GPIO_NUM, OUTPUT);
  digitalWrite(FLASH_GPIO_NUM, HIGH);
  delay(150);
  digitalWrite(FLASH_GPIO_NUM, LOW);

  // Mega link first, so no sonar line is missed while the camera inits.
  MegaSerial.setRxBufferSize(1024);  // holds ~14 Mega lines at 10 Hz
  MegaSerial.begin(MEGA_BAUD, SERIAL_8N1, MEGA_UART_RX_PIN, MEGA_UART_TX_PIN);
  Serial.println("UART2 to Mega: RX GPIO13, TX GPIO15, 115200 baud.");

  // Camera init. Failure is non-fatal: the AP and sonar API still come up.
  cameraOK = initCamera();
  if (cameraOK) {
    Serial.print("Camera OK, frame size ");
    Serial.println(cameraFrameSize);
  } else {
    Serial.println("Camera init FAILED. AP and sonar API will still come up.");
  }

  // Wi-Fi access point. The robot carries its own network; no venue
  // Wi-Fi dependency. Phones and laptop join BiteCountAuto.
  WiFi.mode(WIFI_AP);
  WiFi.softAPConfig(AP_IP, AP_GATEWAY, AP_SUBNET);
  bool apOK = WiFi.softAP(AP_SSID, AP_PASS, AP_CHANNEL, false, AP_MAX_CLIENTS);
  if (!apOK) {
    Serial.println("ERROR: softAP failed to start. Check SSID/password.");
  }
  Serial.print("AP up: SSID ");
  Serial.print(AP_SSID);
  Serial.print(", IP http://");
  Serial.print(WiFi.softAPIP());
  Serial.println("/ (expect 192.168.4.1)");

  server.begin();
  server.setNoDelay(true);
  Serial.println("HTTP server on port 80: /  /stream  /api/sonar");
}

// ------------------------------------------------------------------
// Loop: drain UART, accept one HTTP client, feed stream clients,
// print a 5 s debug heartbeat on the FTDI console.
// ------------------------------------------------------------------
void loop() {
  drainMegaUart();
  acceptClients();
  serviceStreams();

  static unsigned long lastDebugMs = 0;
  if (millis() - lastDebugMs >= 5000) {
    lastDebugMs = millis();
    Serial.print("[5s] uptime ");
    Serial.print(millis() / 1000);
    Serial.print("s, sonar lines ");
    Serial.print(sonarLineCount);
    Serial.print(", heartbeats ");
    Serial.print(heartbeatCount);
    Serial.print(", AP clients ");
    Serial.print(WiFi.softAPgetStationNum());
    Serial.print(", frames ");
    Serial.print(framesServed);
    Serial.print(", free heap ");
    Serial.print(ESP.getFreeHeap());
    Serial.println(" bytes");
  }

  yield();  // feed the watchdog
}

// ------------------------------------------------------------------
// Camera init for the AI-Thinker board. Returns false on failure;
// the caller keeps going without the camera.
// ------------------------------------------------------------------
bool initCamera() {
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;  // 20 MHz, DESIGN, standard for OV2640
  config.pixel_format = PIXFORMAT_JPEG;

  // PSRAM present on the AI-Thinker board (4 MB). With PSRAM, SVGA
  // with two frame buffers; without it, QVGA with one buffer so the
  // sketch still runs on a no-PSRAM variant.
  if (psramFound()) {
    config.frame_size = FRAMESIZE_SVGA;  // 800x600, DESIGN
    config.jpeg_quality = 10;            // lower is better quality, DESIGN
    config.fb_count = 2;
    cameraFrameSize = "SVGA 800x600";
  } else {
    config.frame_size = FRAMESIZE_QVGA;  // 320x240, DESIGN
    config.jpeg_quality = 12;
    config.fb_count = 1;
    cameraFrameSize = "QVGA 320x240 (no PSRAM)";
  }

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.print("esp_camera_init failed, error 0x");
    Serial.println((int)err, HEX);
    cameraFrameSize = "init failed";
    return false;
  }

  // If the mounted camera image is upside down, uncomment these lines:
  // sensor_t* s = esp_camera_sensor_get();
  // if (s) { s->set_vflip(s, 1); }
  return true;
}

// ------------------------------------------------------------------
// Mega UART: assemble newline-terminated JSON lines, handle each one.
// ------------------------------------------------------------------
void drainMegaUart() {
  while (MegaSerial.available()) {
    char c = (char)MegaSerial.read();
    if (c == '\n') {
      if (uartDiscarding) {
        // End of the overlong line: drop it and resume normal reads.
        uartDiscarding = false;
        uartLineLen = 0;
      } else {
        uartLine[uartLineLen] = '\0';
        if (uartLineLen > 0) {
          handleUartLine(uartLine);
        }
        uartLineLen = 0;
      }
    } else if (c == '\r') {
      // Ignore: Mega lines end with \r\n from println.
    } else if (uartDiscarding) {
      // Skip bytes of the overlong line until its newline.
    } else if (uartLineLen < SONAR_LINE_MAX - 1) {
      uartLine[uartLineLen++] = c;
    } else {
      // Line too long to be a Mega JSON line: drop it whole.
      uartDiscarding = true;
      uartOverflowCount++;
    }
  }
}

// Sort one complete Mega line into sonar, heartbeat, or unknown.
// Unknown lines are ignored but still counted in uartLineCount.
void handleUartLine(const char* line) {
  uartLineCount++;
  if (strstr(line, "\"type\":\"sonar\"") != nullptr) {
    strncpy(latestSonarLine, line, SONAR_LINE_MAX - 1);
    latestSonarLine[SONAR_LINE_MAX - 1] = '\0';
    pushHistory(line);
    parseSonarValues(line);
    haveSonar = true;
    lastSonarRxMs = millis();
    sonarLineCount++;
  } else if (strstr(line, "\"type\":\"heartbeat\"") != nullptr) {
    strncpy(latestHeartbeatLine, line, SONAR_LINE_MAX - 1);
    latestHeartbeatLine[SONAR_LINE_MAX - 1] = '\0';
    haveHeartbeat = true;
    lastHeartbeatRxMs = millis();
    heartbeatCount++;
  }
  // Anything else: ignore. The Mega prints nothing else today.
}

// Minimal field parser for a sonar line. No JSON library on purpose:
// the fields are fixed order in the Mega sketch, and strstr is enough.
// Example line:
// {"type":"sonar","t_ms":123450,"distance_cm":132.5,"valid":true}
void parseSonarValues(const char* line) {
  const char* p;
  p = strstr(line, "\"distance_cm\":");
  if (p != nullptr) {
    p += 14;  // strlen("\"distance_cm\":")
    if (strncmp(p, "null", 4) == 0) {
      latestDistanceCm = 0.0;
    } else {
      latestDistanceCm = atof(p);
    }
  }
  p = strstr(line, "\"valid\":");
  if (p != nullptr) {
    p += 8;  // strlen("\"valid\":")
    latestValid = (strncmp(p, "true", 4) == 0);
  }
  p = strstr(line, "\"t_ms\":");
  if (p != nullptr) {
    p += 7;  // strlen("\"t_ms\":")
    latestMegaMs = (unsigned long)atol(p);
  }
}

void pushHistory(const char* line) {
  strncpy(sonarHistory[historyHead], line, SONAR_LINE_MAX - 1);
  sonarHistory[historyHead][SONAR_LINE_MAX - 1] = '\0';
  historyHead = (historyHead + 1) % SONAR_HISTORY_LEN;
  if (historyCount < SONAR_HISTORY_LEN) {
    historyCount++;
  }
}

bool sonarLinkOk() {
  return haveSonar && (millis() - lastSonarRxMs < SONAR_LINK_TIMEOUT_MS);
}

// ------------------------------------------------------------------
// HTTP: accept one new client per loop pass and route it.
// Short requests are answered inline and closed. Stream requests
// move into a slot and are fed by serviceStreams().
// ------------------------------------------------------------------
void acceptClients() {
  WiFiClient client = server.available();
  if (!client) {
    return;
  }
  client.setTimeout(500);
  String requestLine = client.readStringUntil('\n');
  requestLine.trim();
  if (requestLine.length() == 0) {
    client.stop();
    return;
  }
  discardHeaders(client);

  if (requestLine.startsWith("GET /stream")) {
    startStream(client);
    return;  // the slot now owns the client, or it was stopped inside
  }
  if (requestLine.startsWith("GET /api/sonar")) {
    sendSonarApi(client);
    client.stop();
    return;
  }
  if (requestLine.startsWith("GET / ") || requestLine.startsWith("GET /?")) {
    sendStatusPage(client);
    client.stop();
    return;
  }
  send404(client);
  client.stop();
}

// Read and drop the request headers, up to a blank line.
// Bounded: 200 ms per header line, 10 lines max. Browsers send the
// headers in one packet, so the normal cost is near zero. The bound
// matters because a stalled client must not starve the UART drain:
// the 1024 byte RX buffer holds only about 1.4 s of Mega lines.
void discardHeaders(WiFiClient& client) {
  client.setTimeout(200);
  for (int i = 0; i < 10; i++) {
    String h = client.readStringUntil('\n');
    if (h.length() <= 1) {
      break;  // blank line ("\r") ends the headers
    }
  }
}

// GET /api/sonar: latest reading, history (oldest to newest),
// last heartbeat, and stats. Same shape as the Mac bridge, so the
// phone app switches by changing only the base URL. Query params
// (such as ?n=50) are accepted and ignored; history is fixed at 20.
void sendSonarApi(WiFiClient& client) {
  client.print(F("HTTP/1.1 200 OK\r\n"));
  client.print(F("Content-Type: application/json\r\n"));
  client.print(F("Access-Control-Allow-Origin: *\r\n"));
  client.print(F("Connection: close\r\n\r\n"));

  client.print(F("{\"latest\":"));
  if (haveSonar) {
    client.print(latestSonarLine);  // already a JSON object
  } else {
    client.print(F("null"));
  }

  client.print(F(",\"history\":["));
  for (int i = 0; i < historyCount; i++) {
    int idx = (historyHead + SONAR_HISTORY_LEN - historyCount + i) % SONAR_HISTORY_LEN;
    if (i > 0) {
      client.print(F(","));
    }
    client.print(sonarHistory[idx]);
  }
  client.print(F("]"));

  client.print(F(",\"heartbeat\":"));
  if (haveHeartbeat) {
    client.print(latestHeartbeatLine);
  } else {
    client.print(F("null"));
  }

  unsigned long sonarAge = haveSonar ? (millis() - lastSonarRxMs) : 0;
  unsigned long heartbeatAge = haveHeartbeat ? (millis() - lastHeartbeatRxMs) : 0;
  client.print(F(",\"stats\":{\"lines\":"));
  client.print(uartLineCount);
  client.print(F(",\"sonar_lines\":"));
  client.print(sonarLineCount);
  client.print(F(",\"heartbeats\":"));
  client.print(heartbeatCount);
  client.print(F(",\"uart_overflows\":"));
  client.print(uartOverflowCount);
  client.print(F(",\"last_line_age_ms\":"));
  client.print(sonarAge);
  client.print(F(",\"heartbeat_age_ms\":"));
  client.print(heartbeatAge);
  client.print(F(",\"link_ok\":"));
  client.print(sonarLinkOk() ? F("true") : F("false"));
  client.print(F("},\"camera_ok\":"));
  client.print(cameraOK ? F("true") : F("false"));
  client.print(F(",\"frames_served\":"));
  client.print(framesServed);
  client.print(F(",\"uptime_s\":"));
  client.print(millis() / 1000);
  client.print(F(",\"ap_clients\":"));
  client.print(WiFi.softAPgetStationNum());
  client.print(F("}"));
}

// GET /: tiny status page, refreshes every 2 seconds.
void sendStatusPage(WiFiClient& client) {
  client.print(F("HTTP/1.1 200 OK\r\n"));
  client.print(F("Content-Type: text/html\r\n"));
  client.print(F("Access-Control-Allow-Origin: *\r\n"));
  client.print(F("Connection: close\r\n\r\n"));

  client.print(F("<!DOCTYPE html><html><head><meta charset=\"utf-8\">"));
  client.print(F("<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"));
  client.print(F("<meta http-equiv=\"refresh\" content=\"2\">"));
  client.print(F("<title>BiteCount Auto, ESP32-CAM</title></head><body>"));
  client.print(F("<h1>BiteCount Auto, ESP32-CAM</h1>"));
  client.print(F("<p><b>UNTESTED ON HARDWARE.</b> Robot radio and second eye for localization.</p>"));

  client.print(F("<p>AP: "));
  client.print(AP_SSID);
  client.print(F(" at http://192.168.4.1/ , clients connected: "));
  client.print(WiFi.softAPgetStationNum());
  client.print(F("</p>"));

  client.print(F("<p>Uptime: "));
  client.print(millis() / 1000);
  client.print(F(" s</p>"));

  client.print(F("<p>Camera: "));
  if (cameraOK) {
    client.print(F("OK, "));
    client.print(cameraFrameSize);
    client.print(F(", frames served: "));
    client.print(framesServed);
    client.print(F(", errors: "));
    client.print(frameErrors);
    client.print(F(", streams started: "));
    client.print(streamStarts);
  } else {
    client.print(F("FAILED to init. Sonar bridge still works. See /api/sonar."));
  }
  client.print(F("</p>"));

  client.print(F("<p>Sonar link: "));
  if (haveSonar) {
    client.print(sonarLinkOk() ? F("OK") : F("STALE, no line for 2 s or more"));
    client.print(F(", last distance: "));
    if (latestValid) {
      client.print(latestDistanceCm, 1);
      client.print(F(" cm"));
    } else {
      client.print(F("invalid (out of range or no echo)"));
    }
    client.print(F(", Mega t_ms: "));
    client.print(latestMegaMs);
    client.print(F(", age: "));
    client.print(millis() - lastSonarRxMs);
    client.print(F(" ms, lines: "));
    client.print(sonarLineCount);
    client.print(F(", heartbeats: "));
    client.print(heartbeatCount);
  } else {
    client.print(F("no sonar line received yet. Check the Mega patch, wiring, and divider."));
  }
  client.print(F("</p>"));

  client.print(F("<p><a href=\"/stream\">Live camera stream</a> | "));
  client.print(F("<a href=\"/api/sonar\">Sonar JSON</a></p>"));
  client.print(F("</body></html>"));
}

void send404(WiFiClient& client) {
  client.print(F("HTTP/1.1 404 Not Found\r\n"));
  client.print(F("Content-Type: text/plain\r\n"));
  client.print(F("Connection: close\r\n\r\n"));
  client.print(F("Not found. Try /, /stream, /api/sonar\r\n"));
}

void send503(WiFiClient& client, const char* message) {
  client.print(F("HTTP/1.1 503 Service Unavailable\r\n"));
  client.print(F("Content-Type: text/plain\r\n"));
  client.print(F("Connection: close\r\n\r\n"));
  client.print(message);
  client.print(F("\r\n"));
}

// GET /stream: send the multipart headers, then hand the client to a
// stream slot. Fails cleanly (503) when the camera is down or both
// viewer slots are taken.
void startStream(WiFiClient client) {
  if (!cameraOK) {
    send503(client, "Camera not available. AP and sonar API still work.");
    client.stop();
    return;
  }
  int slot = -1;
  for (int i = 0; i < MAX_STREAM_CLIENTS; i++) {
    if (!streamSlots[i].active) {
      slot = i;
      break;
    }
  }
  if (slot < 0) {
    send503(client, "Too many stream viewers (max 2). Close another viewer.");
    client.stop();
    return;
  }
  client.print(F("HTTP/1.1 200 OK\r\n"));
  client.print(F("Content-Type: multipart/x-mixed-replace; boundary=frame\r\n"));
  client.print(F("Cache-Control: no-cache\r\n"));
  client.print(F("Access-Control-Allow-Origin: *\r\n"));
  client.print(F("Connection: close\r\n\r\n"));
  streamSlots[slot].client = client;
  streamSlots[slot].active = true;
  streamSlots[slot].lastFrameMs = 0;  // send the first frame at once
  streamStarts++;
  Serial.print("Stream started in slot ");
  Serial.println(slot);
}

// Feed every active stream client one frame per interval. Dead
// clients are dropped here; a failed frame grab is skipped, not fatal.
void serviceStreams() {
  for (int i = 0; i < MAX_STREAM_CLIENTS; i++) {
    StreamSlot& slot = streamSlots[i];
    if (!slot.active) {
      continue;
    }
    if (!slot.client.connected()) {
      slot.client.stop();
      slot.active = false;
      Serial.print("Stream closed in slot ");
      Serial.println(i);
      continue;
    }
    if (millis() - slot.lastFrameMs >= STREAM_FRAME_INTERVAL_MS) {
      slot.lastFrameMs = millis();
      if (!sendOneFrame(slot)) {
        slot.client.stop();
        slot.active = false;
        Serial.print("Stream dropped in slot ");
        Serial.println(i);
      }
    }
  }
}

// Grab one JPEG frame and send it as one multipart part.
// Returns false if the write failed, so the caller drops the client.
bool sendOneFrame(StreamSlot& slot) {
  camera_fb_t* fb = esp_camera_fb_get();
  if (fb == nullptr) {
    frameErrors++;
    return true;  // skip this frame, keep the stream alive
  }
  String head = "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: ";
  head += String(fb->len);
  head += "\r\n\r\n";
  slot.client.print(head);
  size_t frameLen = fb->len;  // save before return: fb is invalid after it
  size_t written = slot.client.write(fb->buf, fb->len);
  slot.client.print("\r\n");
  esp_camera_fb_return(fb);
  if (written != frameLen) {
    // Short write: the stream is corrupt for this client. Drop it.
    return false;
  }
  framesServed++;
  return true;
}
