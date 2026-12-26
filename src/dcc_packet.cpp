#include "dcc_packet.h"

static DccPacket addressed(uint16_t address, uint8_t instruction) {
  DccPacket p = {};
  if (address > 127) {
    p.data[p.length++] = 0xC0 | (address >> 8);  // lange Adresse
  }
  p.data[p.length++] = address & 0xFF;
  p.data[p.length++] = instruction;
  uint8_t check = 0;
  for (uint8_t i = 0; i < p.length; i++) check ^= p.data[i];
  p.data[p.length++] = check;
  return p;
}

DccPacket dccIdlePacket() { return {{0xFF, 0x00, 0xFF}, 3}; }

DccPacket dccSpeedPacket(uint16_t address, uint8_t speed, bool forward, bool emergency) {
  // 01DCSSSS: C ist bei 28 Fahrstufen das niederwertigste Bit
  uint8_t bits = 0;
  if (emergency) {
    bits = 0x01;
  } else if (speed > 0) {
    const uint8_t value = speed + 3;
    bits = (value >> 1) | ((value & 1) << 4);
  }
  return addressed(address, 0x40 | (forward ? 0x20 : 0) | bits);
}

DccPacket dccLightPacket(uint16_t address, bool lightOn) {
  return addressed(address, 0x80 | (lightOn ? 0x10 : 0));
}
