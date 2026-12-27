# Planung: Leistungsteil und Gleisabschnitte

**Stand 27.12.2026: Planung, nichts davon ist aufgebaut oder gemessen.** Werte mit Quelle
stammen aus Norm oder Datenblatt, alle anderen sind gerechnet oder Startwerte.

## Vorgaben

- Eine Brücke versorgt alle Abschnitte. Bei einem Kurzschluss dürfen alle ausfallen.
- Richtwert: etwa 10 Abschnitte.
- Eine gemeinsame Platine für Zentrale und Module, **höchstens 100 × 100 mm**.
- Leistungsteil und Erkennung sind elektrisch getrennt. Der Leistungsteil liefert nur Gleisspannung,
  Kurzschlussschutz und die RailCom-Pause (Cutout).
- Die Platinen werden bei JLCPCB bestückt bestellt. Gängige, vorrätige Bauteile gehen vor,
  ein günstiger Preis ist erwünscht. „Basic“-Teile bevorzugen, wenige verschiedene
  „Extended“-Teile (je Sorte und Bestellung etwa 3 $).

```
ESP32 ──> DRV8876 ──┬─ Schiene A (gemeinsam) ─────────────
                    └─ Schiene B ─┬─ Modul 1 ─ Abschnitt 1 bis 4
                                  ├─ Modul 2 ─ Abschnitt 5 bis 8
                                  └─ Modul 3 ─ Abschnitt 9 bis 12
```

## Leistungsteil

Ein DRV8876 ersetzt den L298N. Der stärkere DRV8874 schied aus, weil er bei JLCPCB nicht
vorrätig war. Für den Versuch gibt es den DRV8876 als fertige Platine
([Pololu 4036](https://www.pololu.com/product/4036)).

### Verdrahtung

| DRV8876 | Pololu | Anschluss | Zweck |
|---|---|---|---|
| VM, GND | VIN, GND | 12 V, Elko 220 µF / 35 V, 100 nF | Versorgung |
| OUT1, OUT2 | OUT1, OUT2 | Schiene A, Schiene B | Gleis |
| PH | PH | GPIO18 | DCC-Signal, wie bisher IN1 |
| EN | EN | GPIO19 | high = Gleis angesteuert, low = Cutout |
| nSLEEP | SLEEP | GPIO23, 4,7 kΩ gegen GND | high = Gleis ein, low = Ausgänge hochohmig |
| PMODE | PMODE | GND | wählt die Betriebsart PH/EN |
| IMODE | IMODE | 20 kΩ gegen GND | Strombegrenzung je Halbbit, nFAULT meldet sie |
| VREF, IPROPI | VREF, CS | siehe Strombegrenzung | Grenzwert und Strommessung (GPIO34) |
| nFAULT | FAULT | GPIO35, 10 kΩ gegen 3,3 V | Meldung Überstrom oder Fehler |
| VCP, CPH, CPL | – | 100 nF von VCP nach VM, 22 nF zwischen CPH und CPL | Ladungspumpe |

Ob auf der Pololu-Platine IMODE und SLEEP schon beschaltet sind, vor dem Aufbau im Schaltplan
prüfen.

- **Strombegrenzung etwa 1 A:** Grenze = VREF / (R an IPROPI × 1000 µA/A) [2].
  - Eigene Platine: 2,2 kΩ an IPROPI, VREF 2,2 V aus 3,3 V über 10 kΩ und 20 kΩ.
  - Pololu: 2,49 kΩ und 10 kΩ nach SLEEP sind vorhanden [3]. Mit 30 kΩ von VREF nach GND
    ergeben sich 0,99 A, ohne diesen Widerstand 1,3 A (SLEEP an 3,3 V).
- **EN schaltet das Gleis nicht ab.** Low verbindet beide Schienen mit Masse [2]. `aus` und die
  Abschaltung laufen über nSLEEP. Der Chip hat dort einen Pull-down (100 kΩ), dazu kommt
  R6 mit 4,7 kΩ. **An nSLEEP nie den Analyzer anschließen:** Sein Pull-up (10 kΩ) ergäbe rechnerisch etwa 1 V,
  das ist kein sicheres Low, und das Gleis könnte angehen.
- **Kurzschluss:** Der Chip begrenzt bei etwa 1 A und zieht dabei nFAULT auf low. Hält das länger
  als etwa 10 ms an, schaltet die Firmware nSLEEP ab. Beim Einschalten sind etwa 100 ms nötig,
  weil Decoder und Module erst ihre Kondensatoren laden. Beides sind Startwerte.
- Die feste Abschaltung des Chips greift erst bei 3,5 bis 5,5 A [2] und schützt nur den Chip.
- Das Netzteil muss mehr liefern als die eingestellte Grenze, sonst begrenzt es zuerst.
- Strommessung: Fehler höchstens ±7,5 mA unter 0,15 A [2], brauchbar auch für einzelne Loks.
- **Abweichung von der Norm:** Im Cutout dürfen bei 34 mA höchstens 10 mV abfallen [1]. Zwei
  Transistoren mit je 350 mΩ (höchstens 420 mΩ bei 25 °C) [2] ergeben 24 bis 29 mV. Ein Problem
  ist nicht zu erwarten, weil Decoder auch bei 2,2 V zwischen den Schienen noch senden
  müssen [1]. Im Versuch prüfen.

### Firmware

1. IN2 (GPIO19) dauerhaft high statt invertiertem DCC-Signal, ENA (GPIO23) wird nSLEEP.
   **Mit der heutigen Firmware darf der DRV8876 nicht ans Gleis.**
2. Abschaltung bei Kurzschluss über nFAULT, Strom über IPROPI anzeigen.
3. Später das Cutout an EN: Beginn 26 bis 32 µs nach dem Endbit, Ende nach 454 bis 488 µs [1].

Für Punkt 3 ist offen, wie das zweite Signal erzeugt wird. Ein zweiter RMT-Kanal würde den
Puffer auf 256 Bit halbieren, und damit gab es beim Schreiben in den Flash Fehler (README).

## Module mit RP2040 (Variante B, bevorzugt)

Jedes Modul überwacht vier Abschnitte, hat eine eigene Adresse und meldet über einen
gemeinsamen RS-485-Bus.

### Masse des Moduls liegt auf Schiene B

Ein Messwiderstand in der Gleisleitung springt mit dem DCC-Signal zwischen 0 und 12 V. Statt
das mit einem teuren Verstärker auszugleichen, liegt die Masse des ganzen Moduls auf Schiene B,
vor den Messwiderständen. Für das Modul ist die Messspannung dann klein und ruhig.

```
Schiene A ──┬── Diode ── Elko ── TPS54202 ── 3,3 V (Modul)
            └── 47 kΩ ──┬── GPIO: DCC-Signal mitlesen
                        └── 15 kΩ und Klemmdiode ── Modulmasse

Schiene B = Modulmasse ──┬── R 5 Ω ────┬── Abschnitt n
                         ├── D1 ──>|───┤
                         └── D2 ──|<───┤
                                       │
                                     1 kΩ
                                       │
              3,3 V ── 4,7 kΩ ─────────┼──> ADC: besetzt
                                       └──> MX3502S (2 Komparatoren) ──> 2 GPIO: RailCom
```

- Das Modul versorgt sich aus dem Gleis. Ohne eigenes Netzteil an J16 meldet es bei
  ausgeschaltetem Gleis nichts.
- Ein Schaltregler TPS54202 erzeugt die 3,3 V, derselbe Typ wie für den ESP32 (siehe Versorgung mit
  3,3 V). Er verträgt 4,5 bis 28 V am Eingang [13].
- **USB und Debugger am RP2040 nur bei abgeklemmtem Gleis anschließen**, sonst liegt Schiene B auf der
  Masse des PCs. Sind JP16 und JP17 geschlossen, zusätzlich J1 vom Netzteil trennen.
- Der ESP32 liegt auf der Masse des Netzteils und muss deshalb galvanisch getrennt sein (siehe Bus).

### Messwiderstand

Der Widerstand misst kleine Ströme, die Dioden begrenzen den Spannungsabfall. Gerechnet mit
einem einfachen Modell für Siliziumdioden:

| Strom | Bedeutung | 5 Ω | 10 Ω | 22 Ω |
|---|---|---|---|---|
| 1 mA | Wagenachse mit etwa 10 kΩ | 5 mV | 10 mV | 22 mV |
| 24 mA | RailCom, kleinster Sendestrom | 120 mV | 235 mV | 0,5 V |
| 34 mA | RailCom, Höchstwert | **170 mV** | 338 mV | 582 mV |
| 300 mA | Lok fährt | 0,77 V | 0,80 V | 0,81 V |
| 1 A | Strombegrenzung | 0,89 V | 0,89 V | 0,90 V |

- RailCom erlaubt am Detektor höchstens 200 mV bei 34 mA [1]. **5 Ω passt**, 5,6 Ω (190 mV)
  wäre schon knapp.
- Gebaut wird er aus **zwei Widerständen mit 10 Ω parallel** (R31 mit R35 bis R34 mit R38, Größe 0805). Beide
  sind Basic-Teile, 4,7 Ω in 1206 wäre bei JLCPCB Extended. Bei 1 A (0,89 V) nimmt jeder etwa 0,08 W auf,
  erlaubt sind 0,125 W.
- Dioden: Silizium, 3 A (S3MB). Schottky-Dioden leiten zu früh und verfälschen RailCom.
- Im Fahrbetrieb fehlen der Lok knapp 0,8 V, das lässt sich am Netzteil ausgleichen.
- RailCom-Betrieb mit hohem Strom (CV 28, Bit 6; bis 68 mA) muss aus bleiben.

### Auswertung

1 kΩ und 4,7 kΩ heben die Ruhelage auf 0,58 V an, damit beide Stromrichtungen messbar sind. Im
Fahrbetrieb bleibt der Knoten zwischen -0,16 und 1,32 V.

| | Signal am Knoten |
|---|---|
| Wagenachse, 1 mA | 4,1 mV, etwa 5 ADC-Stufen |
| RailCom, 24 mA | 99 mV |
| RailCom, 34 mA | 140 mV |

- **Besetzt:** Der ADC misst in der Mitte beider Halbbits. Die Differenz ist unabhängig von
  Toleranzen der Ruhelage. Über viele Messungen mitteln.
- **RailCom:** Ein Doppelkomparator MX3502S je Abschnitt, eine Hälfte je Stromrichtung, mit
  Schwellen von etwa ±44 mV um die Ruhelage (Teiler 10 kΩ, 330 Ω, 2 kΩ, gemeinsam für alle
  Abschnitte). Der RP2040 tastet alle acht Ausgänge per PIO und DMA gleichzeitig ab und wertet
  sie danach aus. Welcher Komparator schaltet, zeigt die Stromrichtung.
- **Geschwindigkeit:** Der MX3502S schaltet laut Datenblatt bei 25 °C in höchstens 10 ns, sofern das
  Signal die Schwelle um mindestens 5 mV überschreitet [4]. Ein RailCom-Bit dauert 4000 ns.
- **Reserve im ungünstigsten Fall:** Widerstände mit 1 % (je etwa 10 mV an Ruhelage und Schwelle),
  Offset 6,5 mV [4] und Hysterese (6 mV, davon die Hälfte) verschieben die Schwelle zusammen um
  höchstens etwa 29 mV. Beim kleinsten Sendestrom bleiben etwa 19 mV Überschreitung, in Ruhe etwa
  15 mV Abstand.
- So schnelle Komparatoren reagieren auch auf kurze Störungen. Abblockkondensatoren direkt am
  Chip, kurze Leitungen, einzelne falsche Abtastwerte in der Software ausfiltern.
- Die Schwellen der Norm (0 ab 10 mA, 1 bis 6 mA) [1] werden damit nicht streng eingehalten. Dafür
  wären genauere Widerstände (0,1 %) und ein Abgleich nötig.
- **Nur mit dem ADC, ohne Komparator:** 500.000 Messungen pro Sekunde sind zwei je Bit. In einer
  idealisierten Simulation (mit INA240 davor) wurden 73 % der Bytes richtig erkannt, mit
  aufwendigerer Auswertung 91 % bei 2 % falschen. Das genügt für die ständig wiederholte
  Adresse, aber kaum zum Lesen von CVs.

### Keine Leitung für das Cutout

Das Modul liest das DCC-Signal an Schiene A selbst mit. Es kennt damit das Ende jedes Pakets,
den Beginn der Pause und die angesprochene Adresse, der es die Antwort zuordnen kann.

### Bus

- RS-485 mit SP3485, nur zwei Leitungen (A, B). Als gemeinsamer Bezug dient Schiene B, die ohnehin zu
  jedem Modul führt. Zwischen den Modulen ist deshalb keine Trennung nötig.
- **Getrennt wird nur einmal:** Ein digitaler Isolator (CA-IS3722HS) verbindet den ESP32 mit dem RP2040 der Zentrale
  (serielle Schnittstelle, GPIO25 und GPIO26). Dieser RP2040 hat Adresse 0 und fragt die anderen ab.
- **Geschwindigkeit:** Startwert auf beiden Strecken sind 115200 Baud. Der Isolator begrenzt nicht, er schafft
  laut Datenblatt 150 Mbit/s [10]. Fehlt auf einer Seite die Versorgung, liefert er auf der anderen
  high, also den Ruhepegel der seriellen Schnittstelle.
- **Der Bus springt mit dem Gleis.** Er darf nie direkt an PC, Analyzer oder ESP32. Stecker so wählen,
  dass sie nicht mit anderen Anschlüssen verwechselt werden können.
- Abschluss (120 Ω) nur auf den beiden äußersten Platinen, Ruhepegel (2 × 680 Ω) nur auf der Zentrale,
  beides über Lötbrücken. Adresse über Lötbrücken oder DIP-Schalter.
- **Adresse mit 8 Bit** (0 bis 255), Summe der geschlossenen Brücken, alle offen ist die Zentrale. Die acht
  Brücken liegen in einer Reihe, darüber passt ein 8-poliger DIP-Schalter (SW3, bedrahtet, 7,62 mm
  Reihenabstand, wird nicht mitbestückt). **Mit Schalter müssen alle acht Brücken offen sein**, eine geschlossene
  setzt ihr Bit dauerhaft und ist unter dem Schalter nicht mehr erreichbar. ON = Bit gesetzt. Die
  Bits liegen auf GPIO10 bis 17 nebeneinander. Vorschlag: 255 für Nachrichten an alle freihalten.
- Der Adressraum gilt für die ganze Anlage, nicht für einen einzelnen Bus. Jede Adresse kommt nur einmal
  vor, auch wenn es später mehrere Busse gibt.
- **Je Bus höchstens 32 Teilnehmer** [15]. Eine Abfragerunde dauert dann bei 115200 Baud gerechnet etwa 0,1 s.
  Mehrere Busse brauchen je einen eigenen Bustreiber und Abfrager. Wie sie an den ESP32 kommen, ist offen,
  die Platine hat bisher einen Anschluss dafür.
- **Versorgung:** Bei einem einzigen Bus begrenzt zuerst der Strom aus dem Gleis (gerechnet):

  | Platinen | Strom aus dem Gleis | Laden der Elkos beim Einschalten, bei 1 A |
  |---|---|---|
  | 8 | 0,2 bis 0,35 A | etwa 40 ms |
  | 16 | 0,4 bis 0,7 A | etwa 80 ms |
  | 32 | 0,8 bis 1,4 A | etwa 160 ms |

  Der DRV8876 ist auf 1 A begrenzt, und die Loks brauchen davon den größten Teil. Bis etwa 8 Platinen
  bleibt es bei der jetzigen Schaltung. Darüber bekommen die Module ein eigenes Netzteil an J16.
- **Eigene Modulversorgung (J16, Diode D8):** 12 bis 15 V, ein Netzteil für alle Platinen. Die höhere der
  beiden Spannungen (Gleis oder J16) versorgt das Modul, deshalb J16 mindestens so hoch wie die
  Gleisspannung wählen. Ohne Netzteil bleibt die Klemme frei.
  - Das Netzteil muss **potentialfrei** sein, sein Minus liegt an Schiene B und springt mit dem Gleis.
    **Nie das Netzteil des Leistungsteils (J1) verwenden**, das schließt die Brücke kurz.
  - Mit J16 bleiben die Module auch bei ausgeschaltetem Gleis in Betrieb. Die Firmware darf fehlende
    Gleisspannung dann nicht als „frei“ melden.
- Antwort: je Abschnitt besetzt ja/nein, Lokadresse, Zähler. Bleibt sie aus, gilt der Zustand der
  Abschnitte als unbekannt, nicht als frei.
- CAN wäre möglich, der RP2040 hat aber keinen CAN-Controller. ESP-NOW wurde verworfen: Es
  braucht je Modul einen ESP32 und teilt sich den Funkkanal mit dem WLAN der Zentrale.

## Gemeinsame Platine

Zentrale und Module sind dieselbe Platine. Für 12 Abschnitte sind drei Stück nötig.

| Bereich | Masse | Inhalt | Zentrale | Weitere Platinen |
|---|---|---|---|---|
| Steuerung und Leistung | Netzteil | Steckplatz für das ESP32 DevKit, DRV8876 | in Betrieb | ungenutzt, ohne ESP32 |
| Sensoren und Bus | Schiene B | RP2040, vier Abschnitte, SP3485, 3,3-V-Regler | in Betrieb | in Betrieb |

- **Zwei Massebereiche** mit deutlichem Abstand, ohne gemeinsame Kupferfläche. Nur der
  Isolator zwischen ESP32 und RP2040 und die Lötbrücken JP16 und JP17 überbrücken die Grenze.
- Alle RP2040 laufen mit derselben Firmware. Adresse 0 übernimmt zusätzlich die Abfrage des Busses.
- **Brückenausgang und Gleiseingang haben getrennte Klemmen.** Auf der Zentrale verbinden
  die Lötbrücken JP16 und JP17 beide, auf den anderen Platinen bleiben sie offen. Nie zwei Brücken an
  dasselbe Gleis anschließen. Eine stärkere Brücke lässt sich so später extern anschließen.
- Ohne ESP32 halten die Pull-downs den DRV8876 abgeschaltet, 12 V werden dort nicht angeschlossen.
- **Bestückung:** Vorgesehen ist, alle Platinen gleich zu bestücken und nur den ESP32 wegzulassen.
  Zwei Varianten wären vermutlich zwei Aufträge mit doppelter Einrichtung und doppelten
  Gebühren, der Leistungsteil kostet nur etwa 1 bis 2 $ je Platine. JLCPCB bestückt ab 2 Stück [7].
  Ob ein Auftrag verschiedene Bestückungen erlaubt, vor der Bestellung klären.
- **Größe:** JLCPCB nennt für einzelne Platinen bis 102 × 102 mm einen Sonderpreis [8]. Alle Bauteile
  haben auf 91 × 100 mm Platz (siehe Platine). Die Klemmen sitzen an den Rändern.

### Versorgung mit 3,3 V

Zwei gleiche Schaltregler TPS54202, einer je Massebereich. Ein gemeinsamer Regler würde die Trennung
aufheben.

| | U3 | U6 |
|---|---|---|
| Eingang | 12 V vom Netzteil | Gleis über Diode D3, zum Programmieren auch USB |
| Versorgt | ESP32 DevKit am Pin 3V3 | RP2040, Komparatoren, Bus |
| Masse | Netzteil | Schiene B |

- Beschaltung nach Datenblatt [13]: 10 µH, 2 × 22 µF, 100 kΩ und 22 kΩ, 56 pF. Gerechnet ergibt das 3,31 V.
- **Steckbrücke J15 ziehen, bevor USB am DevKit angesteckt wird.** Sonst arbeiten dessen eigener Regler
  und U3 auf dieselbe Leitung.
- **JP15** (links neben J15) ist die Lötbrücke als Ersatz für J15. Geschlossen wirkt sie wie eine dauerhaft gesteckte
  Brücke. Nur schließen, wenn USB am DevKit nicht mehr gebraucht wird, und J15 dann nicht bestücken. Vor USB-Betrieb
  müssen beide offen sein.
- Zu prüfen auf dem Steckbrett: ob das DevKit mit 3,3 V am Pin 3V3 und freiem VIN sauber läuft, auch mit WLAN.
- **Filter für die Messkanäle:** Bei kleiner Last arbeitet der Regler mit unregelmäßigen Pulsen [13].
  Ruhelage, Schwellen und ADC hängen deshalb an einer eigenen Leitung `+3V3_A` hinter 10 Ω und 22 µF
  (Grenzfrequenz etwa 720 Hz). Ob das genügt, ist am ersten Messkanal nachzumessen.
- Im Layout die Regler und Spulen von den Messkanälen fernhalten.
- Der XL1509-3.3 schied aus: Er braucht 1,5 V Abstand zwischen Ein- und Ausgang [14], das reicht über USB nicht.

### Notlösung: Linearregler

Falls die Schaltregler WLAN oder Messung stören, ist auf beiden Seiten ein Linearregler LDL1117S33R
(C435835, SOT-223) vorgesehen, aber **nicht bestückt**: U8 ersetzt U3, U9 ersetzt U6.

- **Umbau:** Regler auflöten **und** Lötbrücke schließen (JP13 bei U8, JP14 bei U9). Die Brücke schaltet den
  Schaltregler ab. Nie beide gleichzeitig arbeiten lassen. Kondensatoren und Steckbrücke J15 bleiben gleich.
- **Vorher die Ursache prüfen:** J15 ziehen und das DevKit über USB versorgen. Bleibt die Störung, liegt es
  nicht an U3.
- **Wärme:** Geschätzt 0,12 A am ESP32 ergeben bei 12 V etwa 1 W, am RP2040 0,6 bis 1 W. Ohne Kühlfläche
  (120 °C/W [16]) wäre das zu heiß. Vorgesehen sind an der Fahne je mindestens 6 cm² Kupfer. U8 hat im Layout
  etwa 8 cm² auf beiden Seiten, unten durch Leitungen unterteilt, und liegt unter dem ESP32. Temperatur nachmessen.
- **Strom aus dem Gleis:** Mit U9 braucht jede Platine 70 bis 125 mA statt 25 bis 43 mA. Ab etwa vier Platinen
  ist dann die eigene Modulversorgung (J16) nötig.
- Eingang bis 18 V, für Keramikkondensatoren ausgelegt [16]. Der AMS1117 passt auf dieselben Anschlüsse,
  darf aber nur 15 V und fordert laut Datenblatt einen Tantalkondensator.

## Schaltplan

KiCad 10, [hardware/dcc.kicad_pro](../hardware/dcc.kicad_pro), vier Blätter: Leistungsteil und ESP32,
RP2040, Versorgung und Bus, Messkanäle. **Gezeichnet und gerechnet, nicht aufgebaut.**

- `hardware/verbindungen.txt` ist die Sollliste aller Verbindungen. `tools/check_netz.py` vergleicht sie
  Pin für Pin mit der Netzliste. Wer eine Verbindung ändert, ändert beides.
- Stand 27.12.2026: ERC ohne Meldung, 550 Pins ohne Abweichung. Das beweist nur, dass der Plan der
  Liste entspricht, nicht, dass die Schaltung funktioniert.
- `hardware/dcc.kicad_sym` enthält eigene und aus der KiCad-Bibliothek abgeleitete Symbole (CC-BY-SA 4.0).

### Verpolschutz am 12-V-Eingang

Drei Möglichkeiten liegen auf der Platine parallel, **nur eine wird bestückt oder geschlossen**:

| Variante | Bestückung | Verlust bei 1 A (gerechnet) |
|---|---|---|
| P-Kanal-MOSFET (Vorgabe) | Q1, AO3401A (C15127), R7 10 kΩ, R8 15 kΩ | höchstens 60 mV, 0,06 W |
| Schottky-Diode | D1, SS34 (C8678) | etwa 0,4 bis 0,5 V, 0,5 W |
| kein Schutz | Lötbrücke JP7 | keiner |

- D1 ist im Schaltplan als „nicht bestückt“ markiert. Für die Dioden-Variante die Markierung dort
  entfernen und bei Q1, R7 und R8 setzen. Alle Teile sind Basic.
- R7 und R8 teilen die Gatespannung: -4,8 V bei 12 V. Der AO3401A verträgt höchstens ±12 V [12], ohne Teiler
  wäre er bei 12 V schon an der Grenze.
- Der AO3400A (N-Kanal) müsste in die Masseleitung. Über die USB-Masse des ESP32 ließe er sich
  umgehen, deshalb der P-Kanal-Typ in der Plusleitung.
- **JP7 hebt den Schutz auf**, auch wenn D1 oder Q1 bestückt ist.

### Offene Punkte

Vor der Bestellung zu klären oder zu beachten:

- **ESP32 DevKit:** 30 Pins, Reihenabstand etwa 25 mm gemessen, im Raster also 25,4 mm. Vor der Bestellung
  das Board auf einen 1:1-Ausdruck stecken. Die Pinfolge ist mit dem Board verglichen
  und stimmt (TX2 und RX2 sind dort mit D17 und D16 beschriftet).
- **C53:** 10 µF zwischen EN und Masse des ESP32. Manche Boards starten sonst beim Programmieren nicht
  von selbst in den Bootloader, und man muss die BOOT-Taste drücken. Der ESP32 startet dadurch beim
  Einschalten etwas später (geschätzt 0,1 s). Mit dem eigenen Board noch nicht erprobt.
- **Pinbelegungen und Lötflächen** sind mit den Datenblättern der gewählten Teilenummern verglichen
  (27.12.2026), auch SM712 und BAT54S. Keine Verdrahtungsfehler gefunden. Ausnahmen und Hinweise:
  - Sicherung F1: Der Hersteller empfiehlt größere Flächen als die Standardform (außen 7,0 mm, 3,45 mm
    Abstand). Verwendet wird die größte passende KiCad-Form (außen 5,75 mm).
  - Qwiic-Buchse J17: Im Datenblatt bei LCSC fehlen die Maßzahlen. Verwendet wird die KiCad-Form für genau
    diese Buchse, die Maße sind nicht unabhängig geprüft.
  - LED D6: Das Datenblatt zählt den Pluspol als Pin 1, KiCad den Minuspol. Die Drehung in der
    Bestückungsvorschau von JLCPCB prüfen, ebenso bei allen anderen gepolten Teilen.
  - Bei einfachen Widerständen und Kondensatoren wurde nur die Baugröße geprüft.
- **Quarz:** ABM8-272-T3, weil Raspberry Pi die Beschaltung genau dafür angibt [9]. Der Basic-Quarz
  C9002 (20 pF statt 10 pF) spart etwa 0,50 $ und eine Extended-Sorte, müsste aber selbst erprobt werden.
- **Sicherung:** selbstrückstellend, 2 A. Mit dem Netzteil abstimmen.

## Platine

[hardware/dcc.kicad_pcb](../hardware/dcc.kicad_pcb), 91 × 100 mm, vier Lagen. **Stand 27.12.2026: Bauteile platziert
und alle Leitungen verlegt, Prüfung in KiCad (DRC) ohne Befund.** Nicht aufgebaut und nicht gemessen, bestellt
wird erst nach dem Versuch auf dem Steckbrett.

- Links Netzteil-Masse (ESP32, DRV8876, U3), rechts Schiene B (RP2040, Messkanäle, Bus, U6). Dazwischen
  3 mm ohne Kupfer auf allen Lagen, nur U2 und die Lötbrücken JP16 und JP17 überbrücken sie. `dcc.kicad_dru` verlangt 2,5 mm Abstand zwischen
  beiden Seiten, die Prüfung in KiCad (DRC) meldet Verstöße.
- Lagen: oben Bauteile, darunter Masse, dann Versorgung (12 V links, 3,3 V rechts), unten Leitungen und Masse.
- Der Leistungsteil (Sicherung, Verpolschutz, DRV8876) sitzt unten direkt an den Klemmen J1 und J2. So bleiben
  die Wege kurz: J1 bis F1 etwa 8 mm, DRV8876 bis J2 etwa 12 mm je Leitung.
- Der ESP32 steckt auf Sockeln. Darunter liegen am USB-Ende der Schaltregler U3 mit Spule L1 und der Platz für
  U8, weit weg von der Antenne. Dort nur flache Teile verwenden (Annahme: höchstens etwa 6 mm), der Elko C1 steht
  deshalb weiter unten.
- Die Antenne des ESP32 zeigt nach oben. Die Fläche darunter ist bis zum Rand ohne Kupfer (31 × 16 mm). Am
  Befestigungsloch H1 daneben am besten eine Kunststoffschraube verwenden, Metall könnte die Antenne stören. Die Lage der Antenne zu den
  Steckleisten ist angenommen und am Board nachzumessen, ebenso der Platz für den USB-Stecker.
- **Sechs Löcher für M3.** Um jedes ist auf allen Lagen ein Kreis von 7 mm Durchmesser ohne Kupfer, damit
  ein Metallgehäuse die beiden Massen nicht verbindet.
- **Der linke Teil ist abtrennbar**, wenn ESP32 und Leistungsteil nicht gebraucht werden. Der rechte Teil ist
  dann 57 × 100 mm groß und hat vier eigene Löcher. Außer U2 und den Lötbrücken JP16 und JP17 verbindet nichts die beiden Hälften (am Layout
  geprüft).
  - Im Trennstreifen liegen vier gefräste Schlitze (2 mm breit), dazwischen und an den Enden fünf Stege von 5 bis
    6,6 mm Breite. Einer liegt unter U2, damit der Chip nicht über einer Lücke sitzt.
  - Ohne Spannung **zuerst U2 auslöten** (oder nicht bestücken), dann die Stege sägen. Nicht brechen: Biegen kann
    Kondensatoren und Lötstellen in der Nähe beschädigen.
  - Ohne U2 ist der Eingang RP_RX am RP2040 offen, die Firmware schaltet dort den internen Pull-up ein.
  - Mit JLCPCB zu klären: Schlitzbreite, mögliche Mehrkosten und ob die Platine damit noch bestückt wird. Die
    Festigkeit ist geschätzt.
- `hardware/dcc.pretty` enthält den DIP-Schalter mit freigegebenem Platz für die Lötbrücken und die
  USB-C-Buchse, beide abgeleitet aus der KiCad-Bibliothek (CC-BY-SA 4.0).
- **Leitungen:** Schaltregler, Quarz, USB am RP2040, Gleisstrom und Eingang sind gezielt verlegt, der Rest mit
  Freerouting 2.6.0. Die Leitungen liegen außen, die inneren Lagen sind durchgehende Flächen (nur von
  Durchkontaktierungen unterbrochen). Einzige Ausnahme: ein etwa 4 mm langes Stück zu JP15 in der Versorgungslage.
  - Breite im Strompfad: Gleis A 2,2 mm, Abschnitte 1,5 mm, 12-V-Eingang 1,5 bis 2 mm, Brückenausgang etwa 1 mm. Direkt
    an den Pins des DRV8876 sind es auf wenigen Millimetern 0,4 mm, mehr lässt der Pinabstand nicht zu. Die
    Erwärmung ist nicht berechnet und beim Aufbau zu messen.
  - Signale: mindestens 0,13 mm breit, Abstand mindestens 0,125 mm, Durchkontaktierungen mit 0,3 mm Loch. Keine
    sitzt in einer Lötfläche, ausgenommen die Kühlflächen unter U1 und U5.
  - U3 ist gegenüber der ersten Platzierung gedreht, damit der Weg zur Spule L1 kurz und gerade ist.

### Verbindung zum Gleis (JP17, JP16)

Der Brückenausgang (J2) und der Gleiseingang (J8) sind im Auslieferungszustand getrennt. Zwei Lötbrücken auf dem
Steg zwischen den Hälften verbinden sie: **JP17 für A, JP16 für B**. Drähte von J2 nach J8 sind dann nicht nötig.

| Verwendung | JP16 und JP17 |
|---|---|
| Zentrale mit DRV8876 | **beide** schließen |
| Externer Treiber (J22) | offen, sein Ausgang geht an J8 |
| Weiteres Modul, linker Teil unbenutzt oder abgesägt | offen, das Gleissignal kommt an J8 an |

- Erst schließen, wenn der Leistungsteil allein geprüft ist.
- Nie nur eine von beiden schließen.
- Der Sägeschnitt geht genau zwischen den Lötflächen hindurch. Vorher das Lötzinn entfernen.
- Die Leitungen sind mindestens 1 mm breit (Schiene A auf der Unterseite 1,5 mm). Erwärmung nicht gemessen.
- **USB und SWD am RP2040:** Bei geschlossenen Lötbrücken reicht es nicht, J8 abzuklemmen. Vorher das Netzteil von
  J1 trennen.
- Zwischen den beiden Lötflächen einer Brücke sind es nur 0,3 mm statt 2,5 mm. Zur Netzteil-Masse bleiben die
  2,5 mm eingehalten (im Layout nachgemessen).

### Alle Lötbrücken

Im Auslieferungszustand sind alle offen.

| Brücke | Aufdruck | Schließen |
|---|---|---|
| JP16, JP17 | B, A | auf der Zentrale beide, siehe oben |
| JP15 | statt J15 | nur wenn J15 fehlt und USB am ESP32 nicht mehr gebraucht wird |
| JP5, JP6 | Ruhe A, Ruhe B | auf der Zentrale beide, sobald der Bus benutzt wird |
| JP4 | Abschluss | auf den beiden äußersten Platinen am Bus |
| JP1 bis JP3, JP8 bis JP12 | 1 bis 128 | nach Adresse des Moduls, Zentrale alle offen. Mit DIP-Schalter SW3 alle offen |
| JP7 | JP7 | normalerweise nie, hebt den Verpolschutz auf |
| JP13, JP14 | U3 aus, U6 aus | nur zusammen mit dem Linearregler U8 beziehungsweise U9 |

### Aufdruck

Anschlüsse, Taster und Lötbrücken sind mit Funktion und Pinbelegung beschriftet. Die Pinnamen wurden aus der
Netzliste erzeugt.

- **A, B** an J2, J8 und J11 bis J14: Schiene A und B. J2 ist der Ausgang der Brücke, er wird über JP16 und JP17 mit J8 verbunden.
  An J11 bis J14 führt B über den Messwiderstand des Abschnitts.
- **A, B** an J6 und J7: Busleitungen. Der Bezug läuft über Schiene B, eine Masseklemme gibt es nicht.
- **GND** auf der rechten Hälfte ist Schiene B, nicht die Masse des Netzteils. Beide nie verbinden.
- **A, B** an J22: Steuersignale für einen externen Treiber, nicht das Gleis.
- **K1A bis K2B** an J20: Komparatoren der Abschnitte 1 und 2 (KOMP_1A bis KOMP_2B).
- **JP5, JP6 „Ruhe A/B“:** Ruhepegel des Busses, nur auf der Zentrale. **JP4 „Abschluss“:** 120 Ω, nur an den Enden.

### Externer Treiber (J22)

An J22 lässt sich statt des DRV8876 ein anderer Motortreiber betreiben. Die Leiste führt nur Steuersignale mit
3,3 V, Bezug ist die Masse des Netzteils. Bisher nur gezeichnet, mit keinem Treiber erprobt.

| Pin | Aufdruck | Signal | Zweck |
|---|---|---|---|
| 1 | GND | GND_NT | Masse Netzteil |
| 2 | 3V3 | +3V3_ESP | nur für die Logik des Treibers |
| 3 | EN | DCC_EN (GPIO19) | geplant: high = Gleis angesteuert, low = Cutout |
| 4 | SLEEP | GLEIS_EIN (GPIO23) | high = Gleis ein, low = aus |
| 5 | A | GPIO16 | DCC-Signal |
| 6 | B | GPIO17 | DCC-Signal invertiert |

- **A und B sind Eingangssignale für den Treiber,** nicht der Gleisausgang. Sie passen zu Treibern mit zwei
  Eingängen (IN1/IN2). Ein Treiber mit PH/EN braucht nur A (an PH) und EN.
- Der externe Treiber bekommt seine Motorspannung direkt vom Netzteil, nicht über J22. Die Massen müssen verbunden sein.
- Seine Ausgänge gehen direkt ans Gleis und an J8. **J2 bleibt dann frei, JP16 und JP17 bleiben offen:** Zwei Brücken nie parallel schalten,
  das wäre ein Kurzschluss zwischen den Treibern. Der DRV8876 läuft ohne Last mit, weil er dieselben Signale bekommt.
- Strombegrenzung und Fehlermeldung des DRV8876 wirken dann nicht. Der externe Treiber braucht einen eigenen
  Kurzschlussschutz.
- An SLEEP darf kein Pull-up hängen (R6 zieht mit 4,7 kΩ nach Masse), sonst kann das Gleis bei stehendem ESP32
  angehen. Aus demselben Grund dort keinen Logic Analyzer anschließen.
- Mit der heutigen Firmware führt EN (GPIO19) noch das invertierte DCC-Signal. Vor dem ersten Betrieb die
  Firmware anpassen, siehe [Firmware](#firmware).

### Programmieren und Fehlersuche

| Leiste | Zweck | Belegung |
|---|---|---|
| J21 | USB des RP2040, USB-C-Buchse | USB 2.0 |
| J10 | USB des RP2040, Stiftleiste parallel zu J21 | 5 V, D-, D+, Masse |
| J9 | SWD, z. B. für die Raspberry Pi Debug Probe | SWCLK, Masse, SWDIO |
| J19 | Logic Analyzer, Masse Netzteil | DCC_PH, DCC_EN, GPIO16, GPIO17, GPIO5, ESP_TX, ESP_RX, DRV_FAULT, 2 × Masse |
| J20 | Logic Analyzer, Masse Schiene B | KOMP_1A, 1B, 2A, 2B, BUS_TX, BUS_RX, BUS_DIR, DEBUG (GPIO19), 2 × Masse |

- **J21 und J10 nie gleichzeitig anschließen**, die Leitungen sind direkt verbunden.
- J21 ist C2765186 (Extended, 0,07 $, 1,1 Mio. auf Lager, Stand 27.12.2026). USB-Buchsen als Basic-Teil bietet
  JLCPCB laut Teilefilter nicht an, Micro-USB (C10418) war teurer und gilt dort als schwer zu bestücken. Der
  Footprint folgt dem Datenblatt, probeweise bestückt ist er nicht. Kein eigener ESD-Schutz.
- **J9, J10, J20 und J21 liegen auf Schiene B.** Ist der PC gleichzeitig mit dem ESP32 oder einem geerdeten Netzteil
  verbunden, schließt er die Brücke kurz. USB und SWD nur bei abgeklemmtem Gleis, bei geschlossenem
  JP16 und JP17 nur mit vom Netzteil getrenntem J1.
- **Messen im Betrieb an J20** nur mit galvanisch getrenntem USB (USB-Isolator) vor dem Analyzer. J19 und J20
  nie mit demselben Analyzer gleichzeitig verbinden.
- Nicht an den Analyzer-Leisten, weil dessen Pull-ups stören: `GLEIS_EIN` (das Gleis könnte bei stehendem ESP32
  angehen) und `DCC_LESEN` (Spannungsteiler). Das mitgelesene DCC-Signal kann die Firmware an DEBUG ausgeben.

## Anschluss für Signale und Weichen (I2C)

Das Modul liest DCC mit und kann damit auch Zubehörbefehle auswerten. Die Schaltausgänge sitzen nicht auf
der Platine, sondern auf externen Modulen. Bisher ist nur der Anschluss gezeichnet, Firmware gibt es dafür nicht.

- **J17:** Qwiic-Buchse (JST SH, 4-polig, 1 mm), 1 = Masse, 2 = 3,3 V, 3 = SDA, 4 = SCL. **J18:** Stiftleiste
  mit 2,54 mm und gleicher Belegung, parallel dazu, wird nur bei Bedarf eingelötet.
- SDA an GPIO24, SCL an GPIO25 (I2C0), Pull-ups je 4,7 kΩ. Die LED liegt dafür an GPIO23. Viele fertige
  Module haben eigene Pull-ups; bei mehreren Modulen die überzähligen dort auftrennen.
- Der Raspberry Pi Pico führt GPIO23 bis 25 nicht heraus. Auf dem Steckbrett für I2C andere Pins nehmen,
  zum Beispiel GPIO10 und 11.
- **Die Masse ist Schiene B und springt mit dem Gleis.** Externe Module dürfen keine Verbindung zu PC, ESP32
  oder anderen Netzteilen haben, außer über Optokoppler oder Relais.
- I2C ist nur für kurze Leitungen gedacht, Richtwert 30 cm.
- Über die 3,3 V nur Bausteine und einzelne LEDs versorgen, der Strom kommt aus dem Gleis. Servos und
  Weichenspulen brauchen eine eigene Versorgung.
- Weichen und Signale bekommen DCC-Zubehöradressen, unabhängig von der 8-Bit-Adresse am Bus.

## Bauteile bei JLCPCB

Abfrage vom 27.12.2026. Mit * markierte Werte stammen aus dem Fremdverzeichnis
[jlcsearch](https://jlcsearch.tscircuit.com), das beim Preis stark abweichen kann. Vor jeder
Bestellung neu prüfen.

| Teil | Nr. | Je Modul | Bestand | Preis | Typ |
|---|---|---|---|---|---|
| RP2040 | C2040 | 1 | 94.600 | 1,08 $ | Extended |
| Flash W25Q16JVSSIQ | C131025 | 1 | 31.100 | 1,29 $ | Extended |
| Doppelkomparator MX3502S | C19269867 | 4 | 16.900 | 0,32 $ | Extended |
| Diode S3MB | C18199102 | 9 | 250.700 | 0,03 $ | Preferred* |
| 10 Ω 0805, 0805W8F100JT5E | C17415 | 8 | 2.923.600* | 0,004 $* | Basic |
| Digitaler Isolator CA-IS3722HS | C428879 | 1 | 34.500* | 0,46 $* | Extended |
| SP3485EN | C8963 | 1 | 319.000 | 0,23 $ | Basic |
| Schaltregler TPS54202DDCR | C191884 | 2 | 67.700* | 0,18 $* | Extended |
| Spule 10 µH, FXL0630-100-M | C167223 | 2 | 296.300* | 0,09 $* | Extended |
| Qwiic-Buchse SM04B-SRSS-TB | C160404 | 1 | 69.700* | 0,22 $* | Extended |
| Quarz 12 MHz, ABM8-272-T3 | C20625731 | 1 | 3.500* | 0,62 $* | Extended |

Leistungsteil: DRV8876PWPR (C575551), 15.900 Stück, 0,73 $, Extended. Alle übrigen Teile stehen mit
LCSC-Nummer im Schaltplan.

**Kosten,** nach der Stückliste im Schaltplan mit Preisen aus dem Fremdverzeichnis*: etwa 9 $ Bauteile je
Platine ohne Klemmen. Je Bestellung kommen etwa **37 $ für 12 Extended-Sorten** und etwa 10 $ Einrichtung
dazu (Bestückungsart „Economic“; bei „Standard“ kostet jede Sorte 1,53 $, auch Basic),
außerdem Platinen, Versand und Zoll. Klemmen selbst löten.

Nicht gewählt:

| Teil | Grund |
|---|---|
| DRV8874PWPR | Bestand 0, 5,52 $ |
| INA240A1DR | 3,73 $ ab 10 Stück, bei 10 Abschnitten der teuerste Posten |
| STM32G0B1 | etwa 2.000 Stück*, 7,76 $* |
| LM393 | 0,06 $ und Basic, aber 1,3 µs bei kleiner Übersteuerung [5]: zu unsicher bei 4 µs je Bit |
| TLV3201 | schnell und genauer, aber 24 Stück für drei Module kosten etwa 18 $ statt 4 $ |
| Optokoppler LTV-217-B-G | 0,08 $ und Basic, aber langsam (Schätzung: bis etwa 19200 Baud), braucht zwei Stück und vier Widerstände |
| LMV331TP | 0,08 $, nennt die Schaltzeit aber nur typisch und nur bei stärkeren Signalen (100 mV) |

**Direkter Ersatz für den MX3502S:** TLV3502AIDR von Texas Instruments (C131165, 2.100 Stück,
2,76 $ ab 10). Anschlussbelegung, Offset und Hysterese stimmen laut Datenblatt überein [6].

**Direkter Ersatz für den CA-IS3722HS:** ISO7721DR von Texas Instruments (C366164, 19.100 Stück*,
0,66 $*). Anschlussbelegung und Ruhepegel stimmen laut Datenblatt überein [11].

## Zentrale Empfänger am ESP32 (Variante A)

Ein RailCom-Empfänger je Abschnitt, ein 16-fach-Umschalter (z. B. CD74HC4067) legt nach jedem
DCC-Paket den nächsten auf eine serielle Schnittstelle des ESP32.

| | A: zentral | B: Module am Bus |
|---|---|---|
| Besetztmeldung ohne RailCom | nein | ja, auch Wagen mit Widerstandsachsen |
| Alle Abschnitte gleichzeitig | nein, etwa 70 ms je Durchlauf | ja |
| Verdrahtung | sternförmig, empfindliche Signale | ein Bus, kurze Messleitungen |
| Erweiterbar | bis 16 | über 16 hinaus |
| Masse | die des ESP32, daher Verstärker oder Trennung je Abschnitt | auf Schiene B, einfache Messung |
| Software | nur ESP32 | zweite Firmware und Busprotokoll |

## Reihenfolge

Vorab das DevKit nachmessen (siehe [Offene Punkte](#offene-punkte) und [Platine](#platine)).

1. Leistungsteil umbauen, Kurzschlussabschaltung in die Firmware.
2. **Einen** Abschnitt mit einem fertigen Pico auf dem Steckbrett aufbauen, zuerst nur „besetzt“.
3. Cutout erzeugen und mit dem Analyzer nachmessen.
4. CVs schreiben können, RailCom im Decoder einschalten (CV 29, Bit 3), Empfang mit
   einem MX3502S testen.
5. Erst danach die gemeinsame Platine bestellen. Das Layout ist fertig verlegt und wird an die Ergebnisse angepasst. Ein Fehler betrifft alle Platinen.

## Quellen

- [1] [NMRA S-9.3.2, Entwurf vom 10.04.2026](https://www.nmra.com/sites/default/files/standards/sandrp/DCC/S/s-9-3-2_bi-directional_communications_draft.pdf).
  Es ist ein Entwurf, vor dem Bau mit der gültigen Fassung vergleichen.
- [2] [Datenblatt DRV8876](https://www.ti.com/lit/gpn/drv8876)
- [3] [Pololu 4036](https://www.pololu.com/product/4036)
- [4] [Datenblatt MX3502S](https://www.maxinmicro.com/action/download?file=96)
- [5] [Datenblatt LM393](https://www.ti.com/lit/gpn/lm393)
- [6] [Datenblatt TLV3502](https://www.ti.com/lit/gpn/tlv3502)
- [7] [JLCPCB, Prototypen-Bestückung](https://jlcpcb.com/solutions/pcb-prototype-assembly)
- [8] [JLCPCB, Aufpreise](https://jlcpcb.com/help/article/In-what-cases-will-there-be-charged-extra)
- [9] Raspberry Pi, „Hardware design with RP2040“ (RP-008279)
- [10] [Datenblatt CA-IS372x, Version 1.08](https://www.chipanalog.com/Public/Uploads/uploadfile/files/20250215/CAIS372xdatasheetVersion1.08.pdf) (chinesisch)
- [11] [Datenblatt ISO7721](https://www.ti.com/lit/gpn/iso7721)
- [12] [Datenblatt AO3401A](https://www.aosmd.com/pdfs/datasheet/AO3401A.pdf)
- [13] [Datenblatt TPS54202](https://www.ti.com/lit/gpn/tps54202)
- [14] [Datenblatt XL1509](https://www.xlsemi.com/datasheet/XL1509-EN.pdf)
- [15] [Datenblatt SP3485](https://www.maxlinear.com/ds/sp3485.pdf)
- [16] [Datenblatt LDL1117](https://www.st.com/resource/en/datasheet/ldl1117.pdf)
