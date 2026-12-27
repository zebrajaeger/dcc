# Bestellung bei JLCPCB

Erzeugt am 27.12.2026 aus `hardware/dcc.kicad_pcb`. Nach jeder Änderung an der Platine neu erzeugen.
**Erst nach dem Versuch auf dem Steckbrett bestellen.**

| Datei | Zweck |
|---|---|
| `gerber.zip` | Leiterplatte: Kupfer, Lötstopp, Aufdruck, Paste, Umriss mit Schlitzen, Bohrungen |
| `bom.csv` | Stückliste, 47 Sorten, 126 Teile |
| `cpl.csv` | Position und Drehung der 126 Teile |

## Einstellungen

- 4 Lagen, 91 × 100 mm, 1,6 mm. Lagenfolge: F_Cu, In1 (Masse), In2 (Versorgung), B_Cu.
- Bestückung: nur Oberseite. Falls angeboten, die Platzierung vor der Fertigung bestätigen lassen
  („Confirm Parts Placement“).
- Kleinste Bohrung 0,2 mm bei 0,5 mm Durchmesser (16 Stück unter U1 und U5). Zeigt JLCPCB dafür einen Aufpreis
  an, vor der Bestellung auf 0,3 mm ändern.
- Klären: Wird die Platine mit den Frässchlitzen bestückt, und was kosten sie?

## Drehung in der Vorschau prüfen

Die Drehungen sind mit einer öffentlichen Korrekturtabelle umgerechnet und **nicht gegen die Bauteile von JLCPCB
geprüft**. Pin 1 muss am Dreieck des Aufdrucks liegen, der Kathodenstrich am Strich des Aufdrucks.

| Teile | Prüfen |
|---|---|
| Q1, D5, D7, U3, U6 | **unsicher**, die Tabellen widersprechen sich: einzelner Pin von Q1, D5, D7 auf dem einzelnen Pad, Pin 1 von U3 und U6 |
| U5 | **unsicher**, Pin 1 |
| J17, J21 | keine Korrektur bekannt: Öffnung zum oberen Platinenrand, Pins auf den Pads |
| D2, D3, D4, D8, D11 bis D14, D21 bis D24, D6 | keine Korrektur bekannt: Kathode |
| Y1, SW1, SW2 | keine Korrektur bekannt: Lage auf den Pads |
| U1, U2, U4, U7, U11 bis U14 | Pin 1 |
| C1, C5 | Pluspol am „+“ |

## Nicht von JLCPCB bestückt

- **Selbst löten:** Klemmen J1, J2, J6, J7, J8, J11 bis J14, J16 (10 Stück, C474881), Buchsenleisten J3 und J4
  (je 1 × 15), Stiftleisten J9 (1 × 3), J10 (1 × 4), J15 (1 × 2 mit Steckbrücke), J19 und J20 (je 2 × 5), J22 (1 × 6).
- **Bleibt frei:** D1, U8, U9, J18, SW3.
