#pragma once
#include "dcc_packet.h"

// Startet das lückenlose DCC-Signal auf pin.
void dccSignalBegin(int pin);

// Gibt dasselbe Signal zusätzlich auf einem weiteren Pin aus, nach dccSignalBegin().
void dccSignalAddOutput(int pin, bool inverted);

// Ersetzt die zyklisch gesendeten Pakete, wirksam ab der nächsten Paketgrenze.
void dccSignalSetPackets(const DccPacket &speed,
                         const DccPacket (&functions)[DCC_FUNCTION_GROUPS]);
