#include <Arduino.h>

#include "dcc_signal.h"
#ifdef WLAN_TEST
#include "wlantest/wlan_test.h"
#endif

static constexpr int PIN_IN1 = 18;
static constexpr int PIN_IN2 = 19;
static constexpr int PIN_ENABLE = 23;

// Kopien der drei Signale für den Logic Analyzer
static constexpr int PROBE_IN1 = 16;
static constexpr int PROBE_IN2 = 17;
static constexpr int PROBE_ENABLE = 5;

static struct {
  uint16_t address = 3;
  uint8_t speed = 0;
  bool forward = true;
  uint16_t functions = 0;  // Bit n = Fn, F0 = Licht
  bool emergency = false;
  bool power = false;
} loco;

static void apply() {
  DccPacket functions[DCC_FUNCTION_GROUPS];
  for (uint8_t group = 0; group < DCC_FUNCTION_GROUPS; group++) {
    functions[group] = dccFunctionPacket(loco.address, group, loco.functions);
  }
  dccSignalSetPackets(dccSpeedPacket(loco.address, loco.speed, loco.forward, loco.emergency),
                      functions);
  digitalWrite(PIN_ENABLE, loco.power ? HIGH : LOW);
  digitalWrite(PROBE_ENABLE, loco.power ? HIGH : LOW);
}

static void printStatus() {
  Serial.printf("Gleis=%s Adresse=%u Stufe=%u Richtung=%s Licht=%s",
                loco.power ? "ein" : "aus", loco.address, loco.speed,
                loco.forward ? "vor" : "rueck", (loco.functions & 1) ? "an" : "aus");
  for (int n = 1; n <= DCC_MAX_FUNCTION; n++) {
    if (loco.functions >> n & 1) Serial.printf(" F%d", n);
  }
  Serial.println(loco.emergency ? " NOTHALT" : "");
}

static void printHelp() {
  Serial.println(
      "ein | aus          Gleisspannung schalten (Fahrstufe wird 0)\n"
      "v <0-28>           Fahrstufe\n"
      "vor | rueck        Richtung (Fahrstufe wird 0)\n"
      "licht an|aus       Licht (F0)\n"
      "f <0-12> an|aus    Funktion schalten, z. B. f 1 an\n"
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

static void setFunction(uint8_t number, bool on) {
  if (on) {
    loco.functions |= 1u << number;
  } else {
    loco.functions &= ~(1u << number);
  }
}

// Zerlegt "<0-12> an|aus"
static bool parseFunction(const String &text, long &number, bool &on) {
  const int space = text.indexOf(' ');
  if (space < 0 || !parseNumber(text.substring(0, space), 0, DCC_MAX_FUNCTION, number)) return false;
  String state = text.substring(space + 1);
  state.trim();
  on = state == "an";
  return on || state == "aus";
}

static void execute(String line) {
  line.trim();
  line.toLowerCase();
  if (line.isEmpty()) return;
#ifdef WLAN_TEST
  if (wlanTestCommand(line)) return;
#endif
  const int space = line.indexOf(' ');
  const String command = space < 0 ? line : line.substring(0, space);
  String argument = space < 0 ? "" : line.substring(space + 1);
  argument.trim();
  long value = 0;
  bool on = false;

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
    setFunction(0, line == "licht an");
  } else if (command == "f" && parseFunction(argument, value, on)) {
    setFunction(value, on);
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
  pinMode(PROBE_ENABLE, OUTPUT);

  Serial.begin(115200);
  apply();
  dccSignalBegin(PIN_IN1);
  dccSignalAddOutput(PIN_IN2, true);
  dccSignalAddOutput(PROBE_IN1, false);
  dccSignalAddOutput(PROBE_IN2, true);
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
