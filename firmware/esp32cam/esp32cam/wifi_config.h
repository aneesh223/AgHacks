// Wi-Fi access point credentials for the ESP32-CAM sketch.
//
// The password is not in the repo. It comes from wifi_secrets.h,
// which git ignores. Before the first build:
//
//   cp wifi_secrets.example.h wifi_secrets.h
//
// then set WIFI_AP_PASS in wifi_secrets.h to a password of your own.
// Share it with the team in person, never in a commit, a PR, or a doc.
//
// The build stops if the file is missing or the password is outside
// the WPA2 passphrase length (8 to 63 characters; PROVED, IEEE
// 802.11i). Host check: python firmware/esp32cam/test_wifi_secret.py
#ifndef BITECOUNT_WIFI_CONFIG_H
#define BITECOUNT_WIFI_CONFIG_H

#if defined(__has_include)
#if !__has_include("wifi_secrets.h")
#error "wifi_secrets.h is missing. Copy wifi_secrets.example.h to wifi_secrets.h and set WIFI_AP_PASS."
#endif
#endif
#include "wifi_secrets.h"

#ifndef WIFI_AP_PASS
#error "wifi_secrets.h must define WIFI_AP_PASS."
#endif

// __builtin_strlen (GCC and Clang) counts up to the first NUL, so a
// literal with an embedded NUL cannot pass as a longer password, and
// a non-literal is rejected because it is not a constant expression.
static_assert(__builtin_strlen(WIFI_AP_PASS) >= 8,
              "WIFI_AP_PASS in wifi_secrets.h is too short: WPA2 needs 8 or more characters.");
static_assert(__builtin_strlen(WIFI_AP_PASS) <= 63,
              "WIFI_AP_PASS in wifi_secrets.h is too long: WPA2 allows 63 characters at most.");

static const char* AP_SSID = "BiteCountAuto";  // DESIGN
static const char* AP_PASS = WIFI_AP_PASS;

#endif  // BITECOUNT_WIFI_CONFIG_H
