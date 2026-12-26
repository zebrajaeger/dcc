# DCC-2

Ansteuerung einer digitalen Spur-N-Lok (DCC) mit einem ESP32.

**Stand (26.12.2026):** DCC-Signal und serielle Konsole sind implementiert und mit dem
Logic Analyzer geprüft. Erster Test mit Lok (Angabe des Nutzers): Sie
lässt sich steuern, das weiße Licht wechselt mit der Fahrtrichtung. Einige
[Fragen](docs/offene-fragen.md) sind noch offen, vor allem die Kurzschlussabschaltung.

## Vorgaben

| Thema | Festlegung |
|---|---|
| Ziel | Spur-N-Lok mit DCC-Decoder ansteuern |
| Entwicklungsumgebung | PlatformIO |
| Framework | Arduino |
| Umfang (erste Version) | Eine Lok: Fahren, Richtung, Licht (F0), Nothalt |
| Bedienung (erste Version) | Serielle Konsole über USB |
| DCC-Signal | Eigener Encoder über die RMT-Hardware des ESP32 |
| Controller | ESP32 DevKit V1.1 |
| Gleistreiber | L298N |
| Messgerät | AZ-Delivery Logic Analyzer, 8 Kanäle, 24 MHz, angeschlossen |

## Verdrahtung Logic Analyzer

| Kanal | GPIO | Anmerkung |
|---|---|---|
| CH0 | 16 | gemessen |
| CH1 | 17 | gemessen |
| CH2 | 6 (Angabe) | **Kein Signal**, Beschriftung schlecht lesbar; Ziel: GPIO5 |
| CH3 | 18 | gemessen |
| CH4 | 19 | gemessen |
| CH5 | 21 | gemessen |
| CH6 | 22 | gemessen |
| CH7 | 23 | gemessen |

GPIO6 ist beim ESP32 der Takt des internen Flash-Speichers und darf nicht als
Ausgang benutzt werden. 

## Pinbelegung L298N

| Signal | GPIO | Analyzer |
|---|---|---|
| IN1 (DCC) | 18 | CH3 |
| IN2 (DCC invertiert) | 19 | CH4 |
| ENA (Gleisspannung) | 23 | CH7 |

## Bedienung

Serielle Konsole mit 115200 Baud. Nach dem Start ist das Gleis aus, Adresse 3.

| Befehl | Wirkung |
|---|---|
| `ein`, `aus` | Gleisspannung schalten, Fahrstufe wird 0 |
| `v 0` bis `v 28` | Fahrstufe (28-Stufen-Format) |
| `vor`, `rueck` | Richtung, beim Wechsel wird die Fahrstufe 0 |
| `licht an`, `licht aus` | Licht (F0) |
| `!` | Nothalt der Lok, wirkt ohne Enter; Gleis bleibt unter Spannung |
| `adr 1` bis `adr 10239` | Lokadresse, nur bei Fahrstufe 0; ab 128 lange Adresse |
| `status`, `hilfe` | Zustand und Befehlsübersicht |

## Aufbau

- `src/dcc_packet.*`: DCC-Pakete, ohne Hardwarezugriff
- `src/dcc_signal.*`: endloses Signal über RMT (1-Bit 2 × 58 µs, 0-Bit 2 × 100 µs)
- `src/main.cpp`: Konsole und Zustand der Lok
- `src/pintest/`: Verdrahtungstest
- `tools/check_dcc.py`: automatische Signalprüfung mit dem Analyzer

## Am Gerät festgestellt

- ESP32-D0WD-V3 (Revision 3.1), 4 MB Flash, CH340 an COM11
- PlatformIO Core 6.2.0, liegt unter `%USERPROFILE%\.platformio\penv\Scripts`, nicht im `PATH`
- Analyzer wird von sigrok-cli 0.7.2 als `fx2lafw` mit D0 bis D7 erkannt (Treiber WinUSB)
- Die zuvor vorhandene Firmware `DCC station 0.1.0` wurde mit Zustimmung ohne Backup
  überschrieben. Reste davon führen beim Start zur Meldung
  `core dump data check failed`, der Start gelingt trotzdem.
- Verdrahtungstest (`pintest`): CH0, CH1 und CH3 bis CH7 sind wie in der Tabelle verdrahtet.
- Der Analyzer hat interne Pull-ups (10 kΩ gegen 3,3 V). Offene Leitungen und nicht
  getriebene Pins erscheinen deshalb als high.
- CH2 bleibt durchgehend high und reagiert auf keinen der getesteten GPIOs
  (0, 2, 4, 5, 12 bis 19, 21 bis 23, 25 bis 27, 32, 33), auch nicht auf den
  Flash-Takt an GPIO6 (24 MHz Abtastrate). Vermutlich sitzt die Leitung lose
  oder steckt an einem anderen Pin.

## Sicherheit

- Den Analyzer nur an 3,3-V-Logiksignale anschließen, **nie an Gleis oder L298N-Ausgang**.
- ESP32, L298N und Analyzer brauchen eine gemeinsame Masse.
- Der Enable-Eingang des L298N muss beim Booten low sein, damit das Gleis erst auf
  Befehl Spannung bekommt. Die 10-kΩ-Pull-ups des Analyzers ziehen ihn sonst high.
  Der Pull-down muss daher deutlich stärker sein: etwa 1 kΩ gegen GND (ergibt rund 0,3 V).
  Den ENA-Jumper am L298N-Modul abziehen.

- Es gibt noch **keine Strommessung und keine Kurzschlussabschaltung**.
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

Signalprüfung, **nur ohne angeschlossenen L298N** (schaltet das Gleis ein und fährt):

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" tools\check_dcc.py
```
