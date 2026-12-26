# Hinweise für Agenten

DCC-Zentrale für eine Spur-N-Lok: ESP32, Arduino, PlatformIO. Pinbelegung, Konsolenbefehle
und Aufbau stehen in der [README.md](README.md), offene Entscheidungen in
[docs/offene-fragen.md](docs/offene-fragen.md).

## Sicherheit

Am ESP32 hängen ein L298N, ein Gleis und eine echte Lok.

- Gleisspannung (`ein`) und Fahrbefehle (`v`) nie ungefragt senden.
- `tools/check_dcc.py` ohne `--stand` schaltet das Gleis ein und fährt. Vorher bestätigen
  lassen, dass das Netzteil des L298N aus ist. Mit `--stand` bleibt das Gleis aus.
- Die Umgebung `pintest` steuert auch die Pins des L298N an. Ebenfalls nur bei
  ausgeschaltetem Netzteil.
- Ein Upload startet den ESP32 neu und schaltet das Gleis ab. Vorher muss die Lok stehen.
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

## Prüfen

- Nach Änderungen an `src/` bauen, nach Änderungen am Signal zusätzlich aufspielen und mit
  `tools/check_dcc.py --stand` messen. Neue Befehle oder Pakete dort ergänzen.
- Für andere Messungen gibt es den Skill `.agents/skills/logic-analyzer/SKILL.md`. Inhalte nur
  dort pflegen, `.claude/skills/` enthält lediglich einen Verweis.
- Der Analyzer hat Pull-ups: Dauerhaft high kann auch eine offene Leitung bedeuten.
- Er misst nur die Kopien an GPIO16, 17 und 5, nicht die Leitungen zum L298N.

## Repo

- Das Repo ist öffentlich: keine Datenblätter oder Bilder Dritter committen, nur Links in
  `Datasheets/source.md`.
- Dokumentation, Kommentare und Commit-Nachrichten auf Deutsch, Bezeichner im Code auf Englisch.
- Ändern sich Pins, Befehle oder Verdrahtung, die README im selben Commit anpassen.
- Gemessenes und Vermutetes in der Dokumentation klar trennen.
