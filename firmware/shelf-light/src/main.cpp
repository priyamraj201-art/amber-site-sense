// Amber shelf light (ESP32-C3). Long-polls GET /api/devices/<id>/commands (X-Device-Key) and blinks a WS2812 strip.
// Commands: blink (amber), blink_red (red), ack (green, 2 s). No camera, no microphone: it only receives commands.
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Adafruit_NeoPixel.h>

#define LED_PIN 8
#define LED_COUNT 8
Adafruit_NeoPixel strip(LED_COUNT, LED_PIN, NEO_GRB + NEO_KHZ800);

static uint32_t colorFor(const char* cmd) {
  if (!strcmp(cmd, "blink_red")) return strip.Color(255, 0, 0);
  if (!strcmp(cmd, "ack")) return strip.Color(0, 200, 0);
  return strip.Color(255, 140, 0);  // amber
}

static void show(uint32_t c) { for (int i = 0; i < LED_COUNT; i++) strip.setPixelColor(i, c); strip.show(); }

static void blinkFor(uint32_t c, int seconds, bool solid) {
  unsigned long end = millis() + (unsigned long)seconds * 1000UL;
  bool on = true;
  while (millis() < end) { show(on || solid ? c : 0); on = !on; delay(250); }
  show(0);
}

void setup() {
  Serial.begin(115200);
  strip.begin(); strip.setBrightness(80); show(0);
  WiFi.mode(WIFI_STA); WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.printf("\nWiFi ok %s\n", WiFi.localIP().toString().c_str());
  blinkFor(strip.Color(0, 0, 255), 1, true);  // boot ok
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) { WiFi.reconnect(); delay(2000); return; }
  HTTPClient http;
  String url = String(SERVER_URL) + "/api/devices/" + DEVICE_ID + "/commands?wait=20&rssi=" + WiFi.RSSI();
  http.setTimeout(30000);
  http.begin(url);
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code = http.GET();
  if (code == 200) {
    JsonDocument doc;
    if (!deserializeJson(doc, http.getString())) {
      for (JsonObject c : doc["commands"].as<JsonArray>()) {
        const char* cmd = c["cmd"] | "blink";
        int secs = c["seconds"] | 20;
        Serial.printf("cmd %s %ds\n", cmd, secs);
        blinkFor(colorFor(cmd), secs, !strcmp(cmd, "ack"));
      }
    }
  } else {
    Serial.printf("poll failed %d\n", code);
    delay(5000);
  }
  http.end();
}
