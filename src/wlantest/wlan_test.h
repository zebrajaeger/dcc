#pragma once

#include <Arduino.h>

// Störquellen für den Signaltest. Liefert true, wenn der Befehl erkannt wurde:
// "test wlan", "test netz", "test ap <Kennwort>", "test tx <Viertel-dBm>",
// "test neu", "test flash", "test aus"
bool wlanTestCommand(const String &line);
