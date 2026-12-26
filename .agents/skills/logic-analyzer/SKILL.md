---
name: logic-analyzer
description: Digitale Signale am ESP32 mit dem angeschlossenen Logic Analyzer (AZ-Delivery, 8 Kanäle, sigrok-cli) messen und auswerten. Verwenden, wenn ein Pin, Takt, Timing oder Bus geprüft, das DCC-Signal gemessen oder die Verdrahtung der Kanäle kontrolliert werden soll, auch bei Fragen wie "kommt da ein Signal an?".
---

# Messen mit dem Logic Analyzer

Welcher Kanal an welchem GPIO hängt, steht in der `README.md` unter „Verdrahtung Logic
Analyzer“. Die Verdrahtung ändert sich gelegentlich: im Zweifel den Nutzer fragen.

## Welches Werkzeug

| Aufgabe | Werkzeug |
|---|---|
| DCC-Signal prüfen | `tools/check_dcc.py --stand` (dekodiert Pakete, Gleis bleibt aus) |
| Kontakt, Pegel, Pulsbreiten | `scripts/pegel.py` in diesem Skill |
| Bus dekodieren (I²C, SPI, UART) | `sigrok-cli` mit `-P`, siehe unten |

Die Skripte laufen mit `%USERPROFILE%\.platformio\penv\Scripts\python.exe`.
Vor `check_dcc.py` die Sicherheitsregeln in der `AGENTS.md` lesen: Ohne `--stand` schaltet
es das Gleis ein und fährt.

## Ablauf

1. Kontakt prüfen: `python .agents/skills/logic-analyzer/scripts/pegel.py`. Es misst nur
   passiv und stört den seriellen Monitor nicht.
2. Abtastrate wählen: mindestens das Vierfache der Signalfrequenz, höchstens 24 MHz.
   Für DCC reichen 4 MHz.
3. Messen, während das Signal wirklich anliegt. Für einmalige Ereignisse (z. B. Neustart)
   zuerst die Aufzeichnung starten.
4. Ergebnis gegen Sollwerte prüfen, nicht nur auf „es wackelt etwas“.

## sigrok-cli direkt

Es liegt nicht im `PATH`, der Treiber heißt `fx2lafw`, die Kanäle heißen `D0` bis `D7`:

```powershell
& "$env:LOCALAPPDATA\Programs\sigrok-cli\sigrok-cli.exe" --driver fx2lafw --scan
```

Beispiel I²C (Kanäle anpassen, noch nicht an echter Hardware erprobt):

```powershell
& "$env:LOCALAPPDATA\Programs\sigrok-cli\sigrok-cli.exe" --driver fx2lafw --config samplerate=4m --time 500 -P "i2c:scl=D0:sda=D1" -A i2c
```

Mit `-O binary` ist jedes Byte ein Abtastwert, Bit n gehört zu Kanal Dn.

## Stolperfallen

- **Dauerhaft high** heißt oft „nicht angeschlossen“: Der Analyzer hat 10-kΩ-Pull-ups gegen
  3,3 V. Sind alle Kanäle high, fehlen meist die Leitungen oder die Masse.
- Die Pull-ups wirken auch auf die Schaltung: Ein nicht getriebener Eingang wird high.
- **Unterabtastung:** Teilt die Abtastrate den Takt ganzzahlig (8 MHz bei 40 MHz), kann er
  wie ein Dauerpegel aussehen. Dann mit einer anderen Rate wiederholen.
- PowerShell zerlegt ungequotete Kommalisten: `--channels "D0,D1"` immer in
  Anführungszeichen setzen.
- Es kann nur ein Programm gleichzeitig auf den Analyzer zugreifen (auch PulseView).
- Nur 3,3-V-Logik messen, nie Gleis oder Ausgänge des L298N.
