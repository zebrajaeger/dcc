#pragma once
#include <stdint.h>

// Aufbau der DCC-Pakete (NMRA S-9.2, S-9.2.1), ohne Hardwarezugriff.

struct DccPacket {
  uint8_t data[5];  // Adresse (1-2), Befehl, Prüfbyte
  uint8_t length;
};

constexpr uint16_t DCC_MAX_ADDRESS = 10239;
constexpr uint8_t DCC_MAX_SPEED = 28;
constexpr uint8_t DCC_MAX_FUNCTION = 12;
constexpr uint8_t DCC_FUNCTION_GROUPS = 3;

DccPacket dccIdlePacket();

// speed: 0 = Halt, 1..28 = Fahrstufe. emergency hat Vorrang vor speed.
DccPacket dccSpeedPacket(uint16_t address, uint8_t speed, bool forward, bool emergency);

// functions: Bit n = Fn. group: 0 = F0-F4, 1 = F5-F8, 2 = F9-F12.
DccPacket dccFunctionPacket(uint16_t address, uint8_t group, uint16_t functions);
