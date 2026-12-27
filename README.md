# DCC-2

Ansteuerung einer digitalen Spur-N-Lok (DCC) mit einem ESP32.

**Stand (27.12.2026):** DCC-Signal und serielle Konsole sind implementiert und mit dem
Logic Analyzer geprüft. Die Lok fährt am L298N in beide Richtungen, das weiße Licht
lässt sich schalten und wechselt mit der Fahrtrichtung. Einige
[Fragen](docs/offene-fragen.md) sind noch offen, vor allem die Kurzschlussabschaltung.
WLAN ist nur als Signaltest erprobt, die normale Firmware benutzt es noch nicht.
Der nächste Ausbau (neuer Leistungsteil, Gleisabschnitte, RailCom) ist in
[docs/gleisabschnitte.md](docs/gleisabschnitte.md) geplant.

## Vorgaben

| Thema | Festlegung |
|---|---|
| Ziel | Spur-N-Lok mit DCC-Decoder ansteuern |
| Entwicklungsumgebung | PlatformIO |
| Framework | Arduino |
| Umfang (erste Version) | Eine Lok: Fahren, Richtung, Licht (F0), Nothalt; ergänzt um F1 bis F12 |
| Bedienung (erste Version) | Serielle Konsole über USB |
| DCC-Signal | Eigener Encoder über die RMT-Hardware des ESP32 |
| Controller | ESP32 DevKit V1.1 |
| Gleistreiber | L298N |
| Netzteil | Labornetzteil, 12 V, Strombegrenzung 0,5 A |
| Messgerät | AZ-Delivery Logic Analyzer, 8 Kanäle, 24 MHz, angeschlossen |

## Pinbelegung

| Signal | L298N | Kopie für den Analyzer |
|---|---|---|
| IN1 (DCC) | GPIO18 | GPIO16 |
| IN2 (DCC invertiert) | GPIO19 | GPIO17 |
| ENA (Gleisspannung) | GPIO23 | GPIO5 |

Die Firmware gibt jedes Signal doppelt aus. So kann der Analyzer mitmessen, während
der L298N angeschlossen ist. Er sieht dabei nur die Kopien, nicht die Leitungen zum L298N.

## Verdrahtung Logic Analyzer

| Kanal | GPIO | Anmerkung |
|---|---|---|
| CH0 | 15 | unbenutzt |
| CH1 | 2 | unbenutzt |
| CH2 | 4 | unbenutzt |
| CH3 | 16 | Kopie IN1, gemessen |
| CH4 | 17 | Kopie IN2, gemessen |
| CH5 | 5 | Kopie ENA, gemessen (nur Pegel low) |
| CH6 | 18 | IN1, **kein Signal gemessen**, Kontakt prüfen |
| CH7 | – | frei |

GPIO6 bis GPIO11 gehören zum internen Flash-Speicher und dürfen nicht benutzt werden.

## Bedienung

Serielle Konsole mit 115200 Baud. Nach dem Start ist das Gleis aus, Adresse 3.

| Befehl | Wirkung |
|---|---|
| `ein`, `aus` | Gleisspannung schalten, Fahrstufe wird 0 |
| `v 0` bis `v 28` | Fahrstufe (28-Stufen-Format) |
| `vor`, `rueck` | Richtung, beim Wechsel wird die Fahrstufe 0 |
| `licht an`, `licht aus` | Licht (F0) |
| `f 1 an`, `f 1 aus` | Funktion F0 bis F12 schalten |
| `!` | Nothalt der Lok, wirkt ohne Enter; Gleis bleibt unter Spannung |
| `adr 1` bis `adr 10239` | Lokadresse, nur bei Fahrstufe 0; ab 128 lange Adresse |
| `status`, `hilfe` | Zustand und Befehlsübersicht |

## Getestete Lok

Fleischmann 7370027 (BR 260, DB), Decoder ZIMO MX616, Adresse 3.
Aufdruck unter der Lok: `U7370027-1` und `9 48 c5`.

| Taste | Funktion |
|---|---|
| F0 | Licht, wechselt mit der Fahrtrichtung |
| F3 | Rangiergang |
| F12 | Anfahr- und Bremsverzögerung |

- Das Licht (F0) ist auf beiden Seiten weiß, ein rotes Schlusslicht wurde nicht gefunden.
- **Licht bleibt trotz `licht an` dunkel:** Mindestens eine der Funktionen F1 bis F12
  unterdrückt es, vermutlich F1 (noch nicht einzeln bestätigt). Abhilfe: die Funktionen
  ausschalten oder den ESP32 neu starten, danach sind alle aus.

## Aufbau

- `src/dcc_packet.*`: DCC-Pakete, ohne Hardwarezugriff
- `src/dcc_signal.*`: endloses Signal über RMT (1-Bit 2 × 58 µs, 0-Bit 2 × 100 µs)
- `src/main.cpp`: Konsole und Zustand der Lok
- `src/pintest/`: Verdrahtungstest
- `src/wlantest/`: WLAN- und Flash-Last für den Signaltest
- `tools/check_dcc.py`: automatische Signalprüfung mit dem Analyzer
- `tools/check_wlan.py`: Signalprüfung unter WLAN- und Flash-Last
- `tools/check_netz.py`: vergleicht den Schaltplan mit der Sollliste der Verbindungen
- `tools/platine.py`: prüft die Platine und erzeugt die Fertigungsdateien (Python von KiCad nötig)
- `docs/stand.md`: Projektstand, nächste Schritte und Gründe für Entscheidungen
- `hardware/`: Schaltplan und Layout der geplanten Platine (KiCad 10), noch nicht aufgebaut

## Am Gerät festgestellt

- ESP32-D0WD-V3 (Revision 3.1), 4 MB Flash, CH340 an COM11
- PlatformIO Core 6.2.0, liegt unter `%USERPROFILE%\.platformio\penv\Scripts`, nicht im `PATH`
- Analyzer wird von sigrok-cli 0.7.2 als `fx2lafw` mit D0 bis D7 erkannt (Treiber WinUSB)
- Die zuvor vorhandene Firmware `DCC station 0.1.0` wurde mit Zustimmung ohne Backup
  überschrieben. Reste davon führen beim Start zur Meldung
  `core dump data check failed`, der Start gelingt trotzdem.
- Der Analyzer hat interne Pull-ups (10 kΩ gegen 3,3 V). Offene Leitungen und nicht
  getriebene Pins erscheinen deshalb als high.

## WLAN und DCC auf einem ESP32

Gemessen am 27.12.2026 mit `tools/check_wlan.py`, je Fall 3 × 5 s, Gleis aus. Angegeben
sind die Fehler (falsche Prüfsumme oder zerstörte Präambel) bei je rund 2350 Paketen:

| RMT-Puffer | ohne Last | WLAN | Flash schreiben | WLAN und Flash |
|---|---|---|---|---|
| 64 Bit | 0 | 0 | 273 | 215 |
| 256 Bit | 0 | 0 | 54 | 49 |
| 512 Bit (Standard) | 0 | 0 | 0 | 0 |

- WLAN allein stört das Signal nicht, Schreibzugriffe auf den Flash schon.
- WLAN-Last war hier ein eigener Zugangspunkt mit dauernder Netzsuche.
- Der große Puffer verzögert Befehle rechnerisch um bis zu etwa 75 ms, auch den Nothalt `!`.
  `aus` schaltet ENA direkt und ist davon nicht betroffen.
- Auch mit 512 Bit den Flash möglichst nur bei ausgeschaltetem Gleis beschreiben: Löschen
  kann länger dauern als in dieser Messung.

Mit `--netz` im echten WLAN, Puffer 512 Bit, zwei Läufe mit je 3 × 5 s pro Fall:

| Fall | Last in 15 s (Lauf 1 / Lauf 2) | DCC-Fehler |
|---|---|---|
| verbunden | keine | 0 |
| Datenverkehr | 1758 / 691 KiB, 136 / 112 Webanfragen | 0 |
| Datenverkehr und Flash | 1986 / 684 KiB, 132 / 109 Webanfragen, 604 / 645 Schreibvorgänge | 0 |
| Neuverbinden | 4 / 2 Neuverbindungen | 0 |

- **Sendeleistung begrenzen:** Mit voller Leistung (19,5 dBm) brach die Verbindung nach
  Sekunden zusammen, auch ohne DCC-Signal. Mit `WiFi.setTxPower(WIFI_POWER_8_5dBm)`
  (eingestellt werden 7 dBm) blieb sie nutzbar. Der Aufruf wirkt nur nach dem Verbinden und
  muss nach jeder Anmeldung wiederholt werden.
- Vermutete Ursache, nicht gemessen: Spannungseinbrüche beim Senden oder die Lage der Antenne.
- **Nicht geprüft:** OTA-Updates und das Fahren mit aktivem WLAN.

Mit `--direkt` spannt der ESP32 ein eigenes Netz auf, der PC verbindet sich ohne Router.
Je Leistung drei unabhängige Versuche, Summe beider Richtungen nach 12 s:

| Sendeleistung | Datenmenge | Verlauf |
|---|---|---|
| 7 dBm | 6192 bis 6250 KiB | gleichmäßig, rund 510 KiB/s |
| 18 dBm (voll) | 2569 bis 3410 KiB | startet gleich schnell, bricht nach etwa 4 s ein |

- Ohne Router ist das WLAN deutlich schneller, und alle Pings vor der Last kamen an.
- Der Einbruch bei voller Leistung bleibt auch ohne Router. Das spricht für eine Ursache am
  ESP32-Aufbau und nicht am Router.
- Das DCC-Signal blieb auch bei dieser Last fehlerfrei, mit und ohne Flash-Schreibzugriffe.

## Sicherheit

- Den Analyzer nur an 3,3-V-Logiksignale anschließen, **nie an Gleis oder L298N-Ausgang**.
- ESP32, L298N und Analyzer brauchen eine gemeinsame Masse.
- Der Enable-Eingang des L298N muss beim Booten low sein, damit das Gleis erst auf
  Befehl Spannung bekommt: Pull-down gegen GND vorsehen und den ENA-Jumper am
  L298N-Modul abziehen. Hängt der Analyzer direkt an ENA, zieht er mit 10 kΩ nach high.
  Dann muss der Pull-down etwa 1 kΩ haben (ergibt rund 0,3 V).
- Es gibt noch **keine Strommessung und keine Kurzschlussabschaltung** in der Firmware.
  Bis dahin begrenzt das Labornetzteil den Strom auf 0,5 A.
- Bricht die USB-Verbindung ab, fährt die Lok mit dem letzten Befehl weiter.

## Befehle

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -t upload
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor
```

Verdrahtungstest, **nur ohne angeschlossenen L298N**:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e pintest -t upload
```

Volle Signalprüfung (schaltet das Gleis ein und fährt, **vorher das Netzteil des L298N ausschalten**):

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_dcc.py
```

Nur die Funktionen prüfen (Gleis bleibt aus, kein Fahrbefehl):

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_dcc.py --stand
```

Signal unter WLAN- und Flash-Last prüfen (Gleis bleibt aus). Für `--netz` vorher
`config.example.h` nach `config.h` kopieren und die WLAN-Zugangsdaten eintragen. Danach wieder die normale
Firmware aufspielen:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -e wlantest -t upload
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_wlan.py
```

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_wlan.py --netz
```

Direkt mit dem ESP32 verbinden, ohne Router (der PC sollte per Kabel im Internet sein):

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_wlan.py --direkt
```
