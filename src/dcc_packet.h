#pragma once
#include <stdint.h>

// Aufbau der DCC-Pakete (NMRA S-9.2, S-9.2.1), ohne Hardwarezugriff.

struct DccPacket {
  uint8_t data[5];  // Adresse (1-2), Befehl, Prüfbyte
  uint8_t length;
};

constexpr uint16_t DCC_MAX_ADDRESS = 10239;
constexpr uint8_t DCC_MAX_SPEED = 28;

DccPacket dccIdlePacket();

// speed: 0 = Halt, 1..28 = Fahrstufe. emergency hat Vorrang vor speed.
DccPacket dccSpeedPacket(uint16_t address, uint8_t speed, bool forward, bool emergency);

// Funktionsgruppe 1, F1 bis F4 bleiben aus.
DccPacket dccLightPacket(uint16_t address, bool lightOn);
