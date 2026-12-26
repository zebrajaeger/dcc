#include <Arduino.h>

#include "dcc_signal.h"

static constexpr int PIN_IN1 = 18;
static constexpr int PIN_IN2 = 19;
static constexpr int PIN_ENABLE = 23;

static struct {
  uint16_t address = 3;
  uint8_t speed = 0;
  bool forward = true;
  bool light = false;
  bool emergency = false;
  bool power = false;
} loco;

static void apply() {
  dccSignalSetPackets(dccSpeedPacket(loco.address, loco.speed, loco.forward, loco.emergency),
                      dccLightPacket(loco.address, loco.light));
  digitalWrite(PIN_ENABLE, loco.power ? HIGH : LOW);
}

static void printStatus() {
  Serial.printf("Gleis=%s Adresse=%u Stufe=%u Richtung=%s Licht=%s%s\n",
                loco.power ? "ein" : "aus", loco.address, loco.speed,
                loco.forward ? "vor" : "rueck", loco.light ? "an" : "aus",
                loco.emergency ? " NOTHALT" : "");
}

static void printHelp() {
  Serial.println(
      "ein | aus          Gleisspannung schalten (Fahrstufe wird 0)\n"
      "v <0-28>           Fahrstufe\n"
      "vor | rueck        Richtung (Fahrstufe wird 0)\n"
      "licht an|aus       Licht (F0)\n"
      "!                  Nothalt, wirkt ohne Enter\n"
      "adr <1-10239>      Lokadresse, nur bei Fahrstufe 0\n"
      "status | hilfe");
}

static void emergencyStop() {
  loco.speed = 0;
  loco.emergency = true;
  apply();
  printStatus();
}

static bool parseNumber(const String &text, long low, long high, long &value) {
  if (text.isEmpty() || text.length() > 5) return false;
  for (char c : text) {
    if (!isDigit(c)) return false;
  }
  value = text.toInt();
  return value >= low && value <= high;
}

static void execute(String line) {
  line.trim();
  line.toLowerCase();
  if (line.isEmpty()) return;
  const int space = line.indexOf(' ');
  const String command = space < 0 ? line : line.substring(0, space);
  String argument = space < 0 ? "" : line.substring(space + 1);
  argument.trim();
  long value = 0;

  if (line == "ein" || line == "aus") {
    loco.power = line == "ein";
    loco.speed = 0;
  } else if (line == "vor" || line == "rueck") {
    const bool forward = line == "vor";
    if (forward != loco.forward) loco.speed = 0;
    loco.forward = forward;
  } else if (command == "v" && parseNumber(argument, 0, DCC_MAX_SPEED, value)) {
    loco.speed = value;
    loco.emergency = false;
  } else if (line == "licht an" || line == "licht aus") {
    loco.light = line == "licht an";
  } else if (command == "adr" && parseNumber(argument, 1, DCC_MAX_ADDRESS, value)) {
    if (loco.speed != 0) {
      Serial.println("Fehler: zuerst anhalten (v 0)");
      return;
    }
    loco.address = value;
  } else if (line == "hilfe") {
    printHelp();
    return;
  } else if (line != "status") {
    Serial.println("Fehler: unbekannter Befehl oder Wert, siehe 'hilfe'");
    return;
  }
  apply();
  printStatus();
}

void setup() {
  digitalWrite(PIN_ENABLE, LOW);
  pinMode(PIN_ENABLE, OUTPUT);
  digitalWrite(PIN_ENABLE, LOW);

  Serial.begin(115200);
  apply();
  dccSignalBegin(PIN_IN1, PIN_IN2);
  Serial.println("\nDCC-2 bereit, Gleis ist aus. 'hilfe' zeigt die Befehle.");
  printStatus();
}

void loop() {
  static String line;
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '!') {
      line = "";
      emergencyStop();
    } else if (c == '\n' || c == '\r') {
      execute(line);
      line = "";
    } else if (line.length() < 40) {
      line += c;
    }
  }
  delay(1);
}
