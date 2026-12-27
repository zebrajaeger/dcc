#include "dcc_signal.h"

#include <Arduino.h>
#include <driver/rmt_tx.h>
#include <esp_rom_gpio.h>
#include <soc/gpio_struct.h>

// Halbbit-Zeiten in µs (NMRA S-9.1), RMT-Takt = 1 MHz
static constexpr uint16_t ONE_US = 58;
static constexpr uint16_t ZERO_US = 100;
static constexpr uint8_t PREAMBLE_BITS = 16;  // mindestens 14

// RMT-Puffer in Bits, wird in Hälften nachgefüllt. 512 ist das Maximum und belegt
// alle acht RMT-Kanäle. Das übersteht Interruptsperren bis etwa 30 ms (Schreiben in
// den Flash), verzögert aber jeden Befehl um bis zu etwa 75 ms.
static constexpr size_t BUFFER_BITS = 512;

// Je Funktionsgruppe: Fahren, Idle, Funktion, Idle. Die Idle-Pakete halten die
// 5 ms Abstand zwischen zwei Paketen an dieselbe Adresse ein.
static constexpr uint8_t SLOTS_PER_GROUP = 4;
static constexpr uint8_t SLOT_COUNT = SLOTS_PER_GROUP * DCC_FUNCTION_GROUPS;

static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
static DccPacket slots[SLOT_COUNT];

// Zustand des Bitgenerators, nur vom Encoder-Callback benutzt
static DccPacket current;
static uint8_t slot = 0;
static uint8_t preambleLeft = PREAMBLE_BITS;
static uint8_t byteIndex = 0;
static int8_t bitIndex = 8;  // 8 = Startbit, 7..0 = Datenbits

static bool IRAM_ATTR nextBit() {
  if (preambleLeft > 0) {
    if (--preambleLeft == 0) {
      portENTER_CRITICAL_SAFE(&lock);
      current = slots[slot];
      portEXIT_CRITICAL_SAFE(&lock);
      slot = (slot + 1) % SLOT_COUNT;
      byteIndex = 0;
      bitIndex = 8;
    }
    return true;
  }
  if (byteIndex == current.length) {  // Endbit
    preambleLeft = PREAMBLE_BITS;
    return true;
  }
  if (bitIndex == 8) {
    bitIndex = 7;
    return false;
  }
  const bool bit = (current.data[byteIndex] >> bitIndex) & 1;
  if (--bitIndex < 0) {
    bitIndex = 8;
    byteIndex++;
  }
  return bit;
}

// Füllt den RMT-Speicher nach. Meldet nie "fertig", die Übertragung ist endlos.
static size_t IRAM_ATTR encode(const void *, size_t, size_t, size_t symbolsFree,
                               rmt_symbol_word_t *symbols, bool *, void *) {
  for (size_t i = 0; i < symbolsFree; i++) {
    const uint16_t half = nextBit() ? ONE_US : ZERO_US;
    symbols[i].level0 = 1;
    symbols[i].duration0 = half;
    symbols[i].level1 = 0;
    symbols[i].duration1 = half;
  }
  return symbolsFree;
}

static uint32_t signalIndex;  // RMT-Ausgang in der GPIO-Matrix

void dccSignalBegin(int pin) {
  for (DccPacket &packet : slots) {
    if (packet.length == 0) packet = dccIdlePacket();
  }

  rmt_tx_channel_config_t channelConfig = {};
  channelConfig.gpio_num = static_cast<gpio_num_t>(pin);
  channelConfig.clk_src = RMT_CLK_SRC_DEFAULT;
  channelConfig.resolution_hz = 1000000;
  channelConfig.mem_block_symbols = BUFFER_BITS;
  channelConfig.trans_queue_depth = 1;
  rmt_channel_handle_t channel = nullptr;
  ESP_ERROR_CHECK(rmt_new_tx_channel(&channelConfig, &channel));

  signalIndex = GPIO.func_out_sel_cfg[pin].func_sel;

  rmt_simple_encoder_config_t encoderConfig = {};
  encoderConfig.callback = encode;
  encoderConfig.min_chunk_size = 1;
  rmt_encoder_handle_t encoder = nullptr;
  ESP_ERROR_CHECK(rmt_new_simple_encoder(&encoderConfig, &encoder));

  ESP_ERROR_CHECK(rmt_enable(channel));
  static const uint8_t unused = 0;  // der Treiber verlangt Nutzdaten
  rmt_transmit_config_t transmitConfig = {};
  ESP_ERROR_CHECK(rmt_transmit(channel, encoder, &unused, sizeof(unused), &transmitConfig));
}

void dccSignalAddOutput(int pin, bool inverted) {
  pinMode(pin, OUTPUT);
  esp_rom_gpio_connect_out_signal(pin, signalIndex, inverted, false);
}

void dccSignalSetPackets(const DccPacket &speed,
                         const DccPacket (&functions)[DCC_FUNCTION_GROUPS]) {
  portENTER_CRITICAL(&lock);
  for (uint8_t group = 0; group < DCC_FUNCTION_GROUPS; group++) {
    slots[group * SLOTS_PER_GROUP] = speed;
    slots[group * SLOTS_PER_GROUP + 2] = functions[group];
  }
  portEXIT_CRITICAL(&lock);
}
