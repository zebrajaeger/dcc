#pragma once
#include "dcc_packet.h"

// Startet das lückenlose DCC-Signal. invertedPin führt das gegenphasige Signal.
void dccSignalBegin(int pin, int invertedPin);

// Ersetzt die zyklisch gesendeten Pakete, wirksam ab der nächsten Paketgrenze.
void dccSignalSetPackets(const DccPacket &speed, const DccPacket &function);
