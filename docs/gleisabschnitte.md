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
  Abschaltung laufen über nSLEEP. Der Chip hat dort einen Pull-down (100 kΩ), der externe
  hält den Pin auch bei angeschlossenem Analyzer low.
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
Schiene A ──┬── Diode ── Elko ── AMS1117 ── 3,3 V (Modul)
            └── 47 kΩ ──┬── GPIO: DCC-Signal mitlesen
                        └── 12 kΩ und Klemmdiode ── Modulmasse

Schiene B = Modulmasse ──┬── R 4,7 Ω ──┬── Abschnitt n
                         ├── D1 ──>|───┤
                         └── D2 ──|<───┤
                                       │
                                     1 kΩ
                                       │
              3,3 V ── 4,7 kΩ ─────────┼──> ADC: besetzt
                                       └──> MX3502S (2 Komparatoren) ──> 2 GPIO: RailCom
```

- Das Modul versorgt sich aus dem Gleis. Bei ausgeschaltetem Gleis meldet es nichts.
- Der AMS1117 wird warm: Bei 12 V und 50 mA setzt er 0,4 W um, die Komparatoren können bis zu
  0,35 W hinzufügen. Genug Kupferfläche vorsehen oder gleich einen Schaltregler wählen.
- Der AMS1117 verträgt höchstens 15 V am Eingang. Bei höherer Gleisspannung einen
  Schaltregler vorsehen (z. B. TPS5430).
- **USB und Debugger nur bei abgeklemmtem Gleis anschließen**, sonst liegt Schiene B auf der
  Masse des PCs.
- Zum Bus muss das Modul galvanisch getrennt sein, weil alle anderen Massen dort anders liegen.

### Messwiderstand

Der Widerstand misst kleine Ströme, die Dioden begrenzen den Spannungsabfall. Gerechnet mit
einem einfachen Modell für Siliziumdioden:

| Strom | Bedeutung | 4,7 Ω | 10 Ω | 22 Ω |
|---|---|---|---|---|
| 1 mA | Wagenachse mit etwa 10 kΩ | 4,7 mV | 10 mV | 22 mV |
| 24 mA | RailCom, kleinster Sendestrom | 113 mV | 235 mV | 0,5 V |
| 34 mA | RailCom, Höchstwert | **160 mV** | 338 mV | 582 mV |
| 300 mA | Lok fährt | 0,77 V | 0,80 V | 0,81 V |
| 1 A | Strombegrenzung | 0,89 V | 0,89 V | 0,90 V |

- RailCom erlaubt am Detektor höchstens 200 mV bei 34 mA [1]. **4,7 Ω passt**, 5,6 Ω (190 mV)
  wäre schon knapp.
- Dioden: Silizium, 3 A (S3MB). Schottky-Dioden leiten zu früh und verfälschen RailCom.
- Im Fahrbetrieb fehlen der Lok knapp 0,8 V, das lässt sich am Netzteil ausgleichen.
- RailCom-Betrieb mit hohem Strom (CV 28, Bit 6; bis 68 mA) muss aus bleiben.

### Auswertung

1 kΩ und 4,7 kΩ heben die Ruhelage auf 0,58 V an, damit beide Stromrichtungen messbar sind. Im
Fahrbetrieb bleibt der Knoten zwischen -0,16 und 1,32 V.

| | Signal am Knoten |
|---|---|
| Wagenachse, 1 mA | 3,9 mV, knapp 5 ADC-Stufen |
| RailCom, 24 mA | 93 mV |
| RailCom, 34 mA | 132 mV |

- **Besetzt:** Der ADC misst in der Mitte beider Halbbits. Die Differenz ist unabhängig von
  Toleranzen der Ruhelage. Über viele Messungen mitteln.
- **RailCom:** Ein Doppelkomparator MX3502S je Abschnitt, eine Hälfte je Stromrichtung, mit
  Schwellen von etwa ±45 mV um die Ruhelage (Teiler 27 kΩ, 910 Ω, 5,36 kΩ, gemeinsam für alle
  Abschnitte). Der RP2040 tastet alle acht Ausgänge per PIO und DMA gleichzeitig ab und wertet
  sie danach aus. Welcher Komparator schaltet, zeigt die Stromrichtung.
- **Geschwindigkeit:** Der MX3502S schaltet laut Datenblatt bei 25 °C in höchstens 10 ns, sofern das
  Signal die Schwelle um mindestens 5 mV überschreitet [4]. Ein RailCom-Bit dauert 4000 ns.
- **Reserve im ungünstigsten Fall:** Widerstände mit 1 % (je 9,6 mV an Ruhelage und Schwelle),
  Offset 6,5 mV [4] und Hysterese (6 mV, davon die Hälfte) verschieben die Schwelle zusammen um
  höchstens etwa 29 mV. Beim kleinsten Sendestrom bleiben etwa 17 mV Überschreitung, in Ruhe etwa
  14 mV Abstand.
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

- RS-485, der ESP32 fragt die Module reihum ab. Bei drei bis vier Modulen genügen 19200 Baud,
  das schaffen auch einfache Optokoppler (TX, RX, Sendefreigabe).
- Leitungen: 5 V, GND, A, B. Die 5 V versorgen nur die Busseite, je Modul mit eigenem 3,3-V-Regler.
- Adresse über Lötbrücken.
- Antwort: je Abschnitt besetzt ja/nein, Lokadresse, Zähler. Bleibt sie aus, gilt der Zustand der
  Abschnitte als unbekannt, nicht als frei.
- CAN wäre möglich, der RP2040 hat aber keinen CAN-Controller. ESP-NOW wurde verworfen: Es
  braucht je Modul einen ESP32 und teilt sich den Funkkanal mit dem WLAN der Zentrale.

## Gemeinsame Platine

Zentrale und Module sind dieselbe Platine. Für 12 Abschnitte sind drei Stück nötig.

| Bereich | Masse | Inhalt | Zentrale | Weitere Platinen |
|---|---|---|---|---|
| Steuerung und Leistung | Netzteil | Steckplatz für das ESP32 DevKit, DRV8876 | in Betrieb | ungenutzt, ohne ESP32 |
| Bus | Netzteil | SP3485, 3,3-V-Regler | in Betrieb | in Betrieb |
| Sensoren | Schiene B | RP2040, vier Abschnitte, eigener 3,3-V-Regler | in Betrieb | in Betrieb |

- **Zwei Massebereiche** mit deutlichem Abstand, ohne gemeinsame Kupferfläche. Nur die drei
  Optokoppler zwischen SP3485 und RP2040 überbrücken die Grenze.
- Auch auf der Zentrale sprechen ESP32 und RP2040 nur über den Bus. Der ESP32 braucht dafür einen
  eigenen Bustreiber, also einen zweiten SP3485. Alle RP2040 laufen mit derselben Firmware.
- **Brückenausgang und Gleiseingang haben getrennte Klemmen.** Auf der Zentrale verbinden zwei
  Drähte beide, auf den anderen Platinen bleibt der Brückenausgang frei. Nie zwei Brücken an
  dasselbe Gleis anschließen. Eine stärkere Brücke lässt sich so später extern anschließen.
- Ohne ESP32 halten die Pull-downs den DRV8876 abgeschaltet, 12 V werden dort nicht angeschlossen.
- **Bestückung:** Vorgesehen ist, alle Platinen gleich zu bestücken und nur den ESP32 wegzulassen.
  Zwei Varianten wären vermutlich zwei Aufträge mit doppelter Einrichtung und doppelten
  Gebühren, der Leistungsteil kostet nur etwa 1 bis 2 $ je Platine. JLCPCB bestückt ab 2 Stück [7].
  Ob ein Auftrag verschiedene Bestückungen erlaubt, vor der Bestellung klären.
- **Größe:** JLCPCB nennt für einzelne Platinen bis 102 × 102 mm einen Sonderpreis [8]. Der Platz ist
  noch nicht mit einem Layout geprüft, dürfte aber reichen. Die Klemmen gehören an die Ränder.
- **Offen:** woher die 5 V für ESP32 und Bus kommen, vom USB-Anschluss des DevKits oder von einem
  Schaltregler an den 12 V.

## Bauteile bei JLCPCB

Abfrage vom 27.12.2026. Mit * markierte Werte stammen aus dem Fremdverzeichnis
[jlcsearch](https://jlcsearch.tscircuit.com), das beim Preis stark abweichen kann. Vor jeder
Bestellung neu prüfen.

| Teil | Nr. | Je Modul | Bestand | Preis | Typ |
|---|---|---|---|---|---|
| RP2040 | C2040 | 1 | 94.600 | 1,08 $ | Extended |
| Flash W25Q16JVSSIQ | C131025 | 1 | 31.100 | 1,29 $ | Extended |
| Doppelkomparator MX3502S | C19269867 | 4 | 16.900 | 0,32 $ | Extended |
| Diode S3MB | C18199102 | 9 | 250.700 | 0,03 $ | Extended, evtl. ohne Gebühr |
| 4,7 Ω 1206, RC1206FR-074R7L | C137258 | 4 | 185.500* | 0,02 $* | Extended |
| Optokoppler LTV-217-B-G | C115450 | 3 | 602.100 | 0,08 $ | Basic |
| SP3485EN | C8963 | 1 | 319.000 | 0,23 $ | Basic |
| AMS1117-3.3 | C6186 | 2 | 823.700* | 0,21 $* | Basic |
| Quarz 12 MHz, X322512MSB4SI | C9002 | 1 | 426.400* | 0,10 $* | Basic |

Leistungsteil: DRV8876PWPR (C575551), 15.900 Stück, 0,73 $, Extended. Für den Busanschluss des
ESP32 kommt ein zweiter SP3485EN je Platine dazu.

**Kosten:** grob 7 bis 8 $ Bauteile je Platine mit Leistungsteil. Je Bestellung kommen etwa 15 bis 18 $ für
Extended-Sorten und etwa 10 $ Einrichtung dazu, außerdem Platinen, Versand und Zoll. Klemmen selbst
löten.

Nicht gewählt:

| Teil | Grund |
|---|---|
| DRV8874PWPR | Bestand 0, 5,52 $ |
| INA240A1DR | 3,73 $ ab 10 Stück, bei 10 Abschnitten der teuerste Posten |
| STM32G0B1 | etwa 2.000 Stück*, 7,76 $* |
| LM393 | 0,06 $ und Basic, aber 1,3 µs bei kleiner Übersteuerung [5]: zu unsicher bei 4 µs je Bit |
| TLV3201 | schnell und genauer, aber 24 Stück für drei Module kosten etwa 18 $ statt 4 $ |
| LMV331TP | 0,08 $, nennt die Schaltzeit aber nur typisch und nur bei stärkeren Signalen (100 mV) |

**Direkter Ersatz für den MX3502S:** TLV3502AIDR von Texas Instruments (C131165, 2.100 Stück,
2,76 $ ab 10). Anschlussbelegung, Offset und Hysterese stimmen laut Datenblatt überein [6].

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

1. Leistungsteil umbauen, Kurzschlussabschaltung in die Firmware.
2. **Einen** Abschnitt mit einem fertigen Pico auf dem Steckbrett aufbauen, zuerst nur „besetzt“.
3. Cutout erzeugen und mit dem Analyzer nachmessen.
4. CVs schreiben können, RailCom im Decoder einschalten (CV 29, Bit 3), Empfang mit
   einem MX3502S testen.
5. Erst danach die gemeinsame Platine entwerfen und bestellen. Ein Fehler betrifft alle Platinen.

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
