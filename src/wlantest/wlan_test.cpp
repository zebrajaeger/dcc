// Nur in der Umgebung wlantest: erzeugt WLAN- und Flash-Last, während das
// DCC-Signal gemessen wird. "test netz" meldet sich mit den Daten aus config.h im
// WLAN an, alle anderen Befehle kommen ohne fremdes Netz aus.
#include "wlan_test.h"

#include <Preferences.h>
#include <WiFi.h>
#include <esp_wifi.h>

#if __has_include("../../config.h")
#include "../../config.h"
#else
#define WIFI_SSID ""
#define WIFI_PASSWORD ""
#endif

static volatile bool scanning = false;
static volatile bool writing = false;
static volatile uint32_t scans = 0;
static volatile uint32_t writes = 0;
static volatile bool reconnecting = false;
static volatile uint32_t reconnects = 0;
static volatile uint32_t received = 0;  // KiB
static volatile uint32_t sent = 0;      // KiB
static volatile uint32_t requests = 0;
static volatile uint32_t disconnects = 0;
static volatile int disconnectReason = 0;  // wifi_err_reason_t

// Dauernde Netzsuche: Senden, Empfangen und Kanalwechsel ohne Pause
static void scanTask(void *) {
  for (;;) {
    if (scanning && WiFi.scanNetworks() >= 0) {
      scans = scans + 1;
      WiFi.scanDelete();
    }
    delay(10);
  }
}

// Schreibt fortlaufend in den NVS, etwa alle 126 Einträge wird ein Sektor gelöscht
static void flashTask(void *) {
  Preferences preferences;
  preferences.begin("wlantest");
  bool dirty = false;
  for (;;) {
    if (writing) {
      dirty = true;
      if (preferences.putUInt("n", writes + 1)) writes = writes + 1;
    } else if (dirty) {
      preferences.clear();
      dirty = false;
    }
    delay(20);
  }
}

// Port 8080: Datenstrom in beide Richtungen, solange die Gegenstelle verbunden ist.
// Läuft wie die Konsole auf Kern 1, dort liegt auch der Interrupt des DCC-Signals.
static void streamTask(void *) {
  static uint8_t buffer[1460];
  NetworkServer server(8080);
  server.begin();
  uint32_t in = 0, out = 0;
  for (;;) {
    NetworkClient client = server.accept();
    while (client.connected()) {
      while (client.available() > 0) {
        const int n = client.read(buffer, sizeof(buffer));
        if (n <= 0) break;
        in += n;
        received = in / 1024;
      }
      out += client.write(buffer, sizeof(buffer));
      sent = out / 1024;
    }
    client.stop();
    delay(5);
  }
}

// Port 8081: kurze Webanfragen, je eine Verbindung
static void requestTask(void *) {
  NetworkServer server(8081);
  server.begin();
  for (;;) {
    NetworkClient client = server.accept();
    if (client) {
      client.setTimeout(500);
      client.readStringUntil('\n');
      client.print("HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok");
      client.stop();
      requests = requests + 1;
    }
    delay(1);
  }
}

static bool waitForNetwork() {
  for (int i = 0; i < 150 && WiFi.status() != WL_CONNECTED; i++) delay(100);
  return WiFi.status() == WL_CONNECTED;
}

static void reconnectTask(void *) {
  for (;;) {
    if (reconnecting) {
      WiFi.disconnect();
      delay(200);
      WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
      if (waitForNetwork()) reconnects = reconnects + 1;
    }
    delay(300);
  }
}

static void startServers() {
  xTaskCreatePinnedToCore(streamTask, "stream", 4096, nullptr, 1, nullptr, 1);
  xTaskCreatePinnedToCore(requestTask, "request", 4096, nullptr, 1, nullptr, 1);
}

// Eigenes Netz, mit dem sich der PC direkt verbindet. Ohne Gateway, damit der PC
// seinen Internetverkehr nicht hierher schickt.
static void startAccessPoint(const String &password) {
  static bool started = false;
  if (started || password.length() < 8) return;
  started = true;
  WiFi.persistent(false);
  WiFi.mode(WIFI_AP);
  WiFi.softAPConfig(IPAddress(192, 168, 4, 1), IPAddress(0, 0, 0, 0), IPAddress(255, 255, 255, 0));
  WiFi.softAP("DCC-2-Test", password);
  startServers();
}

// Empfangsstärke der verbundenen Gegenstelle
static int signalStrength() {
  wifi_sta_list_t stations = {};
  if (WiFi.getMode() == WIFI_AP && esp_wifi_ap_get_sta_list(&stations) == ESP_OK && stations.num > 0) {
    return stations.sta[0].rssi;
  }
  return WiFi.RSSI();
}

static void startNetwork() {
  static bool started = false;
  if (started || WIFI_SSID[0] == '\0') return;
  started = true;
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.onEvent(
      [](arduino_event_id_t, arduino_event_info_t info) {
        disconnects = disconnects + 1;
        disconnectReason = info.wifi_sta_disconnected.reason;
      },
      ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  // Mit voller Leistung bricht die Verbindung an diesem Aufbau nach Sekunden zusammen.
  // Erst nach dem Verbinden setzen, vorher gesetzt blieb es bei voller Leistung.
  WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t) { WiFi.setTxPower(WIFI_POWER_8_5dBm); },
               ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  waitForNetwork();
  startServers();
  xTaskCreatePinnedToCore(reconnectTask, "reconnect", 4096, nullptr, 1, nullptr, 0);
}

static void startWlan() {
  static bool started = false;
  if (started) return;
  started = true;
  WiFi.persistent(false);
  WiFi.mode(WIFI_AP_STA);
  WiFi.setSleep(false);
  // Zufälliges Kennwort: Am Zugangspunkt soll sich niemand anmelden
  char password[17];
  snprintf(password, sizeof(password), "%08lx%08lx", (unsigned long)esp_random(),
           (unsigned long)esp_random());
  WiFi.softAP("DCC-2-Test", password);
  xTaskCreatePinnedToCore(scanTask, "scan", 4096, nullptr, 1, nullptr, 0);
}

bool wlanTestCommand(const String &line) {
  static bool flashStarted = false;
  if (line == "test wlan") {
    startWlan();
    scanning = true;
  } else if (line == "test netz") {
    startNetwork();
  } else if (line.startsWith("test ap ")) {
    startAccessPoint(line.substring(8));
  } else if (line.startsWith("test tx ")) {
    WiFi.setTxPower(static_cast<wifi_power_t>(line.substring(8).toInt()));
  } else if (line == "test neu") {
    reconnecting = true;
  } else if (line == "test flash") {
    if (!flashStarted) xTaskCreatePinnedToCore(flashTask, "flash", 4096, nullptr, 1, nullptr, 0);
    flashStarted = true;
    writing = true;
  } else if (line == "test aus") {
    scanning = false;
    writing = false;
    reconnecting = false;
  } else if (line != "test") {
    return false;
  }
  Serial.printf(
      "Test: Suchen=%lu Schreibvorgaenge=%lu Empfangen=%lu Gesendet=%lu Anfragen=%lu "
      "Neuverbindungen=%lu Trennungen=%lu Grund=%d TX=%d IP=%s RSSI=%d\n",
      (unsigned long)scans, (unsigned long)writes, (unsigned long)received, (unsigned long)sent,
      (unsigned long)requests, (unsigned long)reconnects,
      (unsigned long)disconnects, disconnectReason, (int)WiFi.getTxPower(),
      WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString().c_str() : "-", signalStrength());
  return true;
}
