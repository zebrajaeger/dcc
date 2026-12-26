#include <Arduino.h>
#include <esp_flash.h>

// Verdrahtungstest, nur ohne angeschlossenen L298N verwenden!
// 200-ms-Rahmen: Zuerst gibt Pin n (Tabellenindex) n+1 Pulse aus, danach
// wird 80 ms lang der Flash gelesen. GPIO6 (Flash-Takt) wird nie als Ausgang
// gesetzt, wäre aber in der zweiten Hälfte an sehr vielen Flanken erkennbar.
static const uint8_t PINS[] = {16, 17, 5,  18, 19, 21, 22, 23, 4,  0,
                               2,  15, 13, 12, 14, 27, 26, 25, 33, 32};
static const int COUNT = sizeof(PINS);
static uint8_t buffer[4096];

void setup() {
  for (uint8_t pin : PINS) {
    // GPIO0 hängt am BOOT-Taster, daher nur gegen Masse ziehen
    pinMode(pin, pin == 0 ? OUTPUT_OPEN_DRAIN : OUTPUT);
    digitalWrite(pin, LOW);
  }
}

void loop() {
  const uint32_t start = millis();
  for (int pulse = 0; pulse < COUNT; pulse++) {
    for (int i = pulse; i < COUNT; i++) digitalWrite(PINS[i], HIGH);
    delay(2);
    for (uint8_t pin : PINS) digitalWrite(pin, LOW);
    delay(2);
  }
  while (millis() - start < 100) delay(1);
  while (millis() - start < 180) esp_flash_read(nullptr, buffer, 0x10000, sizeof(buffer));
  while (millis() - start < 200) delay(1);
}