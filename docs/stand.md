# Projektstand

**27.12.2026.** Einstieg für alle, die neu dazukommen. Einzelheiten stehen in den verlinkten Dokumenten. Wer den
Stand ändert, passt diese Seite im selben Commit an.

## Worum es geht

Eine DCC-Zentrale für eine Spur-N-Lok mit einem ESP32. Heute steuert sie eine Lok über die serielle Konsole. Geplant
sind ein neuer Leistungsteil mit Kurzschlussschutz und die Überwachung von etwa zehn Gleisabschnitten mit RailCom.

## Was fertig ist

| Bereich | Stand | Einzelheiten |
|---|---|---|
| Firmware mit L298N | läuft, mit Analyzer und echter Lok geprüft | [README](../README.md) |
| WLAN neben DCC | nur als Signaltest gemessen, nicht in der Firmware | [README](../README.md#wlan-und-dcc-auf-einem-esp32) |
| Schaltplan und Platine | gezeichnet, Prüfungen in KiCad ohne Befund, **nicht gebaut oder gemessen** | [Planung](gleisabschnitte.md) |
| Fertigungsdateien | erzeugt, Drehung der Teile an der Vorschau von JLCPCB geprüft, **nicht bestellt** | [Prüfliste](../hardware/fertigung/pruefliste.md) |
| Firmware für DRV8876 | **fehlt**, die heutige passt nicht zum DRV8876 | [Planung](gleisabschnitte.md#firmware) |
| Firmware für den RP2040 | **fehlt** | [Planung](gleisabschnitte.md#module-mit-rp2040-variante-b-bevorzugt) |

## Nächste Schritte

1. DevKit nachmessen: Reihenabstand (bisher grob etwa 25 mm gemessen, gezeichnet 25,4 mm), Lage der Antenne, Höhe unter dem Board, Platz für USB.
2. Leistungsteil mit dem Pololu-Board 4036 auf dem Steckbrett erproben. Dafür zuerst die Firmware anpassen.
3. Einen Messkanal auf dem Steckbrett erproben.
4. Erst danach die Platine bestellen.

1 und die Beschaffung liegen beim Nutzer. Die ausführliche Reihenfolge steht in der
[Planung](gleisabschnitte.md#reihenfolge), ungeklärte Punkte in [offene Fragen](offene-fragen.md).

## Entscheidungen und Gründe

| Entscheidung | Grund |
|---|---|
| Eigener DCC-Encoder, eine endlose RMT-Übertragung | keine Lücken zwischen Paketen |
| RMT-Puffer mit 512 Bit | darunter Fehler beim Schreiben in den Flash (gemessen) |
| DRV8876 statt DRV8874 | DRV8874 war bei JLCPCB nicht vorrätig |
| Eine Brücke für alle Abschnitte | bei Kurzschluss dürfen alle ausfallen |
| Eigener RP2040 je vier Abschnitte, Bus RS-485 | misst schnell genug, erweiterbar, ESP32 bleibt frei für DCC |
| Masse des Moduls auf Schiene B | Messung ohne teure Verstärker, braucht dafür die Trennung durch U2 |
| MX3502S statt LM393 | LM393 wäre Basic, ist aber für RailCom zu langsam |
| Zwei Widerstände mit 10 Ω statt 4,7 Ω | beide Basic, 4,7 Ω in 1206 wäre Extended |
| Quarz ABM8-272-T3 trotz Aufpreis | Beschaltung vom Hersteller des RP2040 genau dafür angegeben |
| Eine Platine für Zentrale und Module, linker Teil absägbar | nur ein Entwurf, eine Bestellung |
| JP16 und JP17 zwischen J2 und J8 | keine Drähte auf der Zentrale, trotzdem trennbar |
| Steckbrücke J15, Lötbrücke JP15 als Ersatz | verhindert, dass zwei 3,3-V-Regler gegeneinander arbeiten |

## Leicht zu verwechseln

- **J15** ist die Steckbrücke für die 3,3 V des ESP32, **JP15** ihr Ersatz zum Löten. Die Brücken zum Gleis heißen
  **JP17 (A)** und **JP16 (B)**. Bis Commit `9d8846c` hieß JP17 noch JP15.
- **A und B** bedeuten je nach Anschluss Schiene, Bus oder Steuersignal, siehe
  [Aufdruck](gleisabschnitte.md#aufdruck).
- **GND** auf der rechten Hälfte ist Schiene B, nicht die Masse des Netzteils.
- GPIO19 ist heute das invertierte DCC-Signal (IN2), am DRV8876 wird daraus EN.
