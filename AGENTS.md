# Hinweise für Agenten

DCC-Zentrale für eine Spur-N-Lok: ESP32, Arduino, PlatformIO. Pinbelegung, Konsolenbefehle
und Aufbau stehen in der [README.md](README.md), offene Entscheidungen in
[docs/offene-fragen.md](docs/offene-fragen.md). **Zuerst [docs/stand.md](docs/stand.md) lesen:** Dort steht, was
fertig ist, was nur geplant ist und was als Nächstes kommt.

## Sicherheit

Am ESP32 hängen ein L298N, ein Gleis und eine echte Lok.

- Gleisspannung (`ein`) und Fahrbefehle (`v`) nie ungefragt senden.
- `tools/check_dcc.py` ohne `--stand` schaltet das Gleis ein und fährt. Vorher bestätigen
  lassen, dass das Netzteil des L298N aus ist. Mit `--stand` bleibt das Gleis aus.
- Die Umgebung `pintest` steuert auch die Pins des L298N an. Ebenfalls nur bei
  ausgeschaltetem Netzteil.
- Ein Upload startet den ESP32 neu und schaltet das Gleis ab. Vorher muss die Lok stehen.
- Die geplante Platine hat zwei getrennte Massen. **Vor USB am ESP32** J15 ziehen (JP15 offen). **Vor USB oder SWD
  am RP2040** das Gleis abklemmen und bei geschlossenen JP16 und JP17 auch J1 vom Netzteil trennen.
- ENA (GPIO23) muss in `setup()` als Erstes auf low gesetzt werden.

## Werkzeuge

- `pio` liegt nicht im `PATH`: `%USERPROFILE%\.platformio\penv\Scripts\pio.exe`.
  Im selben Ordner liegt das Python mit `pyserial` für `tools/check_dcc.py`.
- Der ESP32 hängt an COM11. Ist der Port belegt, läuft meist der serielle Monitor des
  Nutzers: nachfragen, nicht beenden.
- Das Öffnen des Ports mit aktivem RTS setzt den ESP32 zurück.

## DCC-Signal

- Das Signal ist eine einzige endlose RMT-Übertragung. Einzelne Übertragungen pro Paket
  würden Lücken erzeugen.
- `encode()` läuft im Interrupt: kurz halten, nichts Blockierendes aufrufen.
- Zwischen zwei Paketen an dieselbe Adresse müssen mindestens 5 ms liegen, dafür sorgen
  die Idle-Pakete.
- Schreibzugriffe auf den Flash (z. B. NVS) können den Interrupt verzögern und das Signal
  stören. Wer so etwas ergänzt, muss es mit dem Analyzer nachmessen.
- Der RMT-Puffer von 512 Bit fängt kurze Sperren ab (Messwerte in der README). Nicht
  verkleinern. Er belegt alle RMT-Kanäle, weitere RMT-Nutzung ist damit nicht möglich.
- WLAN: Sendeleistung nach jedem Verbinden auf `WIFI_POWER_8_5dBm` setzen und
  `WiFi.persistent(false)` verwenden.

## Prüfen

- Nach Änderungen an `src/` bauen, nach Änderungen am Signal zusätzlich aufspielen und mit
  `tools/check_dcc.py --stand` messen. Neue Befehle oder Pakete dort ergänzen.
- Nach Änderungen an WLAN oder Flash-Zugriffen die Umgebung `wlantest` aufspielen und mit
  `tools/check_wlan.py` messen (Gleis bleibt aus), danach wieder `esp32dev` aufspielen.
- Für andere Messungen gibt es den Skill `.agents/skills/logic-analyzer/SKILL.md`. Inhalte nur
  dort pflegen, `.claude/skills/` enthält lediglich einen Verweis.
- Der Analyzer hat Pull-ups: Dauerhaft high kann auch eine offene Leitung bedeuten.
- Er misst nur die Kopien an GPIO16, 17 und 5, nicht die Leitungen zum L298N.
- Für alles an `hardware/` gilt der Skill `.agents/skills/platine/SKILL.md`. Nach jeder Änderung
  `tools/platine.py pruefen` mit dem Python von KiCad laufen lassen (Aufruf im Skill) und
  `hardware/verbindungen.txt` mitpflegen.

## Repo

- Committen und pushen nur, wenn der Nutzer es sagt.
- `config.h` enthält WLAN-Zugangsdaten: nie committen, nie ausgeben. Vorlage ist
  `config.example.h` mit leeren Werten.
- Das Repo ist öffentlich: keine Datenblätter oder Bilder Dritter committen, nur Links in
  `Datasheets/source.md`.
- Dokumentation, Kommentare und Commit-Nachrichten auf Deutsch, Bezeichner im Code auf Englisch.
- Ändern sich Pins, Befehle oder Verdrahtung, die README im selben Commit anpassen.
- Gemessenes und Vermutetes in der Dokumentation klar trennen.
