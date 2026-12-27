# Bestellung bei JLCPCB

Erzeugt am 27.12.2026 aus `hardware/dcc.kicad_pcb`. Nach jeder Änderung an der Platine neu erzeugen.
**Erst nach dem Versuch auf dem Steckbrett bestellen.**

| Datei | Zweck |
|---|---|
| `gerber.zip` | Leiterplatte: Kupfer, Lötstopp, Aufdruck, Paste, Umriss mit Schlitzen, Bohrungen |
| `bom.csv` | Stückliste, 46 Sorten, 130 Teile |
| `cpl.csv` | Position und Drehung der 130 Teile |

## Einstellungen

- 4 Lagen, 91 × 100 mm, 1,6 mm. Lagenfolge: F_Cu, In1 (Masse), In2 (Versorgung), B_Cu.
- Bestückungsart „Economic“, falls angeboten. Bei „Standard“ kostet jede Sorte Rüstgebühr, auch Basic.
- Bestückung: nur Oberseite. Falls angeboten, die Platzierung vor der Fertigung bestätigen lassen
  („Confirm Parts Placement“).
- Kleinste Bohrung 0,2 mm bei 0,5 mm Durchmesser (16 Stück unter U1 und U5). Zeigt JLCPCB dafür einen Aufpreis
  an, vor der Bestellung auf 0,3 mm ändern.
- Klären: Wird die Platine mit den Frässchlitzen bestückt, und was kosten sie?

## Drehung in der Vorschau prüfen

Die Drehungen wurden am 27.12.2026 anhand der Vorschau von JLCPCB geprüft. In der ersten Fassung waren U3, U5, U6,
U11 bis U14, C1 und C5 falsch gedreht, und J21 saß etwa 1,3 mm zu weit oben. Die korrigierte
Fassung ist in der Vorschau vom selben Tag für alle gepolten Teile bestätigt. Pin 1 (violetter Punkt) muss am Dreieck des Aufdrucks liegen.

| Teile | Soll in der Vorschau |
|---|---|
| U3, U6 | Punkt unten rechts, Pins links und rechts auf den Pads |
| U11 bis U14 | Punkt unten rechts, Pins links und rechts auf den Pads |
| U5 | Punkt oben links |
| C1, C5 | Plus links, am „+“ des Aufdrucks |
| J21 | Kontakte auf den Pads, Öffnung über den oberen Rand |
| Q1, D5, D7, U1, U2, U4, U7, J17, Y1, Dioden, D6 | saßen schon richtig, unverändert |

Bei der Drehung zählt das Teil in der Bibliothek von JLCPCB. Wird ein Teil durch ein anderes ersetzt, neu prüfen.

## Nicht von JLCPCB bestückt

- **Lötbrücken:** Alle kommen offen. Welche auf der Zentrale und den Modulen zu schließen sind, steht in
  `docs/gleisabschnitte.md` unter „Alle Lötbrücken“. JP16 und JP17 erst schließen, wenn der Leistungsteil geprüft ist.
- **Selbst löten:** Klemmen J1, J2, J6, J7, J8, J11 bis J14, J16 (10 Stück, C474881), Buchsenleisten J3 und J4
  (je 1 × 15), Stiftleisten J9 (1 × 3), J10 (1 × 4), J15 (1 × 2 mit Steckbrücke), J19 und J20 (je 2 × 5), J22 (1 × 6).
- **Bleibt frei:** D1, U8, U9, J18, SW3.
