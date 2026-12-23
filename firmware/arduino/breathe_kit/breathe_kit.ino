/*
  Breathe Kit — ESP32 Arduino starter sketch
  Sensors: PMS5003 (PM2.5/PM10), SCD4x (CO2), BME280 (temp/humidity)
  Telemetry: Wi-Fi HTTP POST, then deep sleep.

  Libraries (Arduino Library Manager):
    - WiFi (built-in for ESP32)
    - HTTPClient (built-in for ESP32)
    - Wire (built-in)
    - Adafruit BME280 Library
    - Sensirion I2C SCD4x

  Copy config.h.example to config.h before flashing.
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_BME280.h>
#include <SensirionI2CScd4x.h>

#if __has_include("config.h")
#include "config.h"
#else
#include "config.h.example"
#endif

static const int PIN_PMS_RX = 16;
static const int PIN_PMS_TX = 17;
static const int PIN_LED = 4;

Adafruit_BME280 bme;
SensirionI2CScd4x scd4x;
HardwareSerial pmsSerial(2);

struct Sample {
  float pm25;
  float pm10;
  float co2;
  float temperature;
  float humidity;
  bool ok;
};

void blink(int times) {
  for (int i = 0; i < times; i++) {
    digitalWrite(PIN_LED, HIGH);
    delay(80);
    digitalWrite(PIN_LED, LOW);
    delay(80);
  }
}

bool readPmsFrame(float &pm25, float &pm10) {
  const uint8_t frameLen = 32;
  uint8_t buf[frameLen];
  unsigned long start = millis();
  while (millis() - start < 3000) {
    if (pmsSerial.available() >= frameLen) {
      if (pmsSerial.read() == 0x42 && pmsSerial.peek() == 0x4D) {
        buf[0] = 0x42;
        pmsSerial.readBytes(buf + 1, frameLen - 1);
        uint16_t sum = 0;
        for (int i = 0; i < 30; i++) sum += buf[i];
        uint16_t check = (buf[30] << 8) | buf[31];
        if (sum != check) continue;
        pm25 = (buf[12] << 8) | buf[13];  // atmospheric ug/m3
        pm10 = (buf[14] << 8) | buf[15];
        return true;
      } else {
        pmsSerial.read();
      }
    }
    delay(10);
  }
  return false;
}

Sample collectSample() {
  Sample s{};
  s.ok = false;

  delay(PMS_WARMUP_MS);
  float pm25 = NAN, pm10 = NAN;
  bool pmsOk = readPmsFrame(pm25, pm10);

  uint16_t co2 = 0;
  float scdTemp = 0, scdRh = 0;
  uint16_t err = scd4x.readMeasurement(co2, scdTemp, scdRh);
  bool scdOk = (err == 0 && co2 > 0);

  float temperature = bme.readTemperature();
  float humidity = bme.readHumidity();
  bool bmeOk = !isnan(temperature) && !isnan(humidity);

  if (!bmeOk && scdOk) {
    temperature = scdTemp;
    humidity = scdRh;
    bmeOk = true;
  }

  s.pm25 = pmsOk ? pm25 : -1;
  s.pm10 = pmsOk ? pm10 : -1;
  s.co2 = scdOk ? co2 : -1;
  s.temperature = bmeOk ? temperature : NAN;
  s.humidity = bmeOk ? humidity : NAN;
  s.ok = pmsOk && scdOk && bmeOk;
  return s;
}

bool connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < WIFI_TIMEOUT_MS) {
    delay(250);
  }
  return WiFi.status() == WL_CONNECTED;
}

bool postTelemetry(const Sample &s) {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  http.begin(TELEMETRY_URL);
  http.addHeader("Content-Type", "application/json");

  char body[384];
  snprintf(
      body,
      sizeof(body),
      "{\"device_id\":\"%s\",\"location\":\"%s\",\"room\":\"%s\","
      "\"pm25\":%.1f,\"pm10\":%.1f,\"co2\":%.0f,\"temperature\":%.1f,"
      "\"humidity\":%.1f,\"rssi\":%d,\"firmware\":\"arduino-0.1.0\",\"synthetic\":false}",
      DEVICE_ID,
      DEVICE_LOCATION,
      DEVICE_ROOM,
      s.pm25,
      s.pm10,
      s.co2,
      s.temperature,
      s.humidity,
      WiFi.RSSI());

  int code = http.POST(body);
  http.end();
  return code >= 200 && code < 300;
}

void goToSleep() {
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  esp_sleep_enable_timer_wakeup((uint64_t)SLEEP_SECONDS * 1000000ULL);
  esp_deep_sleep_start();
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
  pmsSerial.begin(9600, SERIAL_8N1, PIN_PMS_RX, PIN_PMS_TX);
  Wire.begin(21, 22);

  bme.begin(0x76);
  scd4x.begin(Wire);
  scd4x.stopPeriodicMeasurement();
  delay(500);
  scd4x.startPeriodicMeasurement();

  blink(1);
  Sample sample = collectSample();
  bool wifiOk = connectWifi();
  bool posted = wifiOk && sample.ok && postTelemetry(sample);

  if (posted) blink(2);
  else blink(5);

  Serial.printf(
      "pm25=%.1f pm10=%.1f co2=%.0f t=%.1f rh=%.1f wifi=%d post=%d\n",
      sample.pm25, sample.pm10, sample.co2, sample.temperature, sample.humidity,
      wifiOk, posted);

  goToSleep();
}

void loop() {
  // Deep sleep restarts at setup().
}
