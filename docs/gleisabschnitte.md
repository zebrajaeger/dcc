# Planung: Leistungsteil und Gleisabschnitte

**Stand 27.12.2026: Planung, nichts davon ist aufgebaut oder gemessen.** Werte mit Quelle
stammen aus Norm oder Datenblatt, alle anderen sind gerechnet oder Startwerte.

## Festgelegt

- Eine Brücke versorgt alle Abschnitte. Bei einem Kurzschluss dürfen alle ausfallen.
- Richtwert: etwa 10 Abschnitte.
- Leistungsteil und Erkennung sind getrennt. Der Leistungsteil liefert nur Gleisspannung,
  Kurzschlussschutz und die RailCom-Pause (Cutout).
- Für die Erkennung stehen zwei Varianten zur Wahl (A und B).

```
ESP32 ──> DRV8874 ──┬─ Schiene A (gemeinsam) ─────────────
                    └─ Schiene B ─┬─ Messung 1  ─ Abschnitt 1
                                  ├─ Messung 2  ─ Abschnitt 2
                                  └─ Messung 10 ─ Abschnitt 10
```

## Leistungsteil

Der L298N wird durch einen DRV8874 ersetzt, für den Versuch als fertige Platine
([Pololu 4035](https://www.pololu.com/product/4035)). Im Cutout dürfen am Kurzschluss höchstens
10 mV bei 34 mA abfallen [1]. Der DRV8874 kommt mit zwei Transistoren zu je 100 bis 120 mΩ
(25 °C) [2] auf rund 7 bis 8 mV, der L298N mit seinen Bipolartransistoren liegt weit darüber.

### Verdrahtung

| Platine | Anschluss | Zweck |
|---|---|---|
| VIN, GND | Labornetzteil 12 V, dazu Elko 220 µF / 35 V | Versorgung |
| OUT1, OUT2 | Schiene A, Schiene B | Gleis |
| PH | GPIO18 | DCC-Signal, wie bisher IN1 |
| EN | GPIO19 | high = Gleis angesteuert, low = Cutout |
| SLEEP | GPIO23, 4,7 kΩ gegen GND | high = Gleis ein, low = Ausgänge hochohmig |
| PMODE | GND | wählt die Betriebsart PH/EN |
| IMODE | offen lassen (20 kΩ auf der Platine) | Strombegrenzung je Halbbit, FAULT meldet sie |
| VREF | 5,1 kΩ gegen GND | setzt die Strombegrenzung auf etwa 1 A |
| FAULT | GPIO35, 10 kΩ gegen 3,3 V | Meldung Überstrom oder Fehler |
| CS | GPIO34 | Strommessung, etwa 1,1 V/A |
| GND | GND des ESP32 | gemeinsame Masse |

- **Strombegrenzung:** Die Platine zieht VREF über 10 kΩ an SLEEP und CS über 2,49 kΩ an
  GND [3]. Mit 5,1 kΩ und 3,3 V an SLEEP ergibt das 1,11 V, also rund 1,0 A. Ohne den
  Widerstand wären es etwa 2,9 A.
- **EN schaltet das Gleis nicht ab.** Low verbindet beide Schienen mit Masse [2]. `aus` und die
  Abschaltung laufen über SLEEP. Vor dem ersten Anschluss prüfen, dass SLEEP beim Booten low
  bleibt. Ob die Platine dort einen eigenen Pull-up hat, ist nicht geklärt.
- **Kurzschluss:** Der Chip begrenzt bei etwa 1 A und zieht dabei FAULT auf low. Hält das länger
  als etwa 10 ms an, schaltet die Firmware SLEEP ab. Beim Einschalten sind etwa 100 ms nötig,
  weil die Decoder erst ihre Kondensatoren laden. Beides sind Startwerte.
- Die feste Abschaltung des Chips greift erst bei 6 bis 10 A [2] und schützt nur den Chip.
- Das Netzteil muss mehr liefern als die eingestellte Grenze, sonst begrenzt es zuerst.

### Stückliste

| Anzahl | Teil |
|---|---|
| 1 | DRV8874-Platine, Pololu 4035 |
| 1 | Elko 220 µF / 35 V |
| je 1 | Widerstand 4,7 kΩ, 5,1 kΩ, 10 kΩ |

### Firmware

1. IN2 (GPIO19) dauerhaft high statt invertiertem DCC-Signal, ENA (GPIO23) wird SLEEP.
2. Abschaltung bei Kurzschluss über FAULT, Strom über CS anzeigen.
3. Später das Cutout an EN: Beginn 26 bis 32 µs nach dem Endbit, Ende nach 454 bis 488 µs [1].

Für Punkt 3 ist offen, wie das zweite Signal erzeugt wird. Ein zweiter RMT-Kanal würde den
Puffer auf 256 Bit halbieren, und damit gab es beim Schreiben in den Flash Fehler (README).

## Variante A: Empfänger zentral am ESP32

Ein RailCom-Empfänger je Abschnitt. Ein 16-fach-Umschalter (z. B. CD74HC4067) legt nach jedem
DCC-Paket den nächsten auf eine serielle Schnittstelle des ESP32.

- Fünf Pins, kein weiterer Controller.
- Ein Durchlauf über 10 Abschnitte dauert etwa 70 ms, eine Lok ist geschätzt nach 0,2 bis 0,3 s
  erkannt.
- Erkennt nur Loks mit eingeschaltetem RailCom.
- Alle Messleitungen laufen sternförmig zur Zentrale und führen kleine Signale.

## Variante B: Module mit eigener Adresse an einem Bus

Jeder Abschnitt bekommt eine Messung und einen kleinen Controller, der auswertet und das
Ergebnis über einen gemeinsamen Bus sendet.

```
                 ┌──── R 4,7 Ω ────┐
Schiene B ───────┼──── D1 ──>|─────┼─────── Abschnitt n
(vom DRV8874)    └──── D2 ──|<─────┘
                 │                 │
                IN+  INA240A1     IN-
                        │
              ┌─────────┴──────────┐
              │ ADC                │ Komparatoren (±)
              │ besetzt, Strom     │ RailCom ──> UART
              └──── Controller, Adresse ────┘
                        │
                     CAN-Bus ──> ESP32
```

### Messwiderstand

Der Widerstand misst kleine Ströme, die Dioden begrenzen den Spannungsabfall. Spannung am
Messwiderstand, gerechnet mit einem einfachen Modell für Siliziumdioden:

| Strom | Bedeutung | 4,7 Ω | 10 Ω | 22 Ω |
|---|---|---|---|---|
| 1 mA | Wagenachse mit etwa 10 kΩ | 4,7 mV | 10 mV | 22 mV |
| 8 mA | Schaltschwelle für RailCom | 38 mV | 80 mV | 176 mV |
| 34 mA | RailCom, Höchstwert | **160 mV** | 338 mV | 582 mV |
| 300 mA | Lok fährt | 0,77 V | 0,80 V | 0,81 V |
| 1 A | Strombegrenzung | 0,89 V | 0,89 V | 0,90 V |

- RailCom erlaubt am Detektor höchstens 200 mV bei 34 mA [1]. **4,7 Ω passt**, 5,6 Ω (190 mV)
  wäre schon knapp. Für reine Besetztmeldung dürfte der Widerstand größer sein.
- Der Detektor muss ab 10 mA eine 0 und bis 6 mA eine 1 erkennen, und zwar in beiden
  Stromrichtungen [1]. Daher eine Schwelle um 8 mA und zwei Komparatoren. Die Richtung verrät
  nebenbei, wie herum die Lok steht, wenn der Decoder sich an die Empfehlung der Norm hält.
- RailCom-Betrieb mit hohem Strom (CV 28, Bit 6; bis 68 mA) muss aus bleiben.
- Im Fahrbetrieb fehlen der Lok knapp 0,8 V, das lässt sich am Netzteil ausgleichen.
- Dioden: Silizium, 3 A (z. B. 1N5404 oder S3-Typen). Schottky-Dioden leiten zu früh und würden
  das RailCom-Signal verfälschen. Verlust bei 1 A knapp 0,9 W, davon 0,2 W im Widerstand.

### Auswertung der Spannung

Das Problem ist nicht die kleine Spannung, sondern dass der Messwiderstand in der Gleisleitung
liegt und mit dem DCC-Signal ständig zwischen 0 und 12 V springt.

| Lösung | Besetzt | RailCom | Bewertung |
|---|---|---|---|
| ADC direkt | ja, nur während Schiene B low ist | nein | am billigsten, braucht Schutz des Eingangs und Messung im Takt des Signals |
| Komparator direkt | ja, ohne Stromwert | ja | Modul muss potentialfrei versorgt sein, Bus über Optokoppler |
| **INA240A1 + ADC + Komparator** | ja, mit Stromwert | ja | **Empfehlung**: Verstärker ist für springende Gleichtaktspannung gebaut |
| INA219 / INA226 (I²C) | bedingt | nein | misst zu langsam für RailCom und das DCC-Signal |

INA240 [4]: Gleichtaktbereich -4 bis 80 V, 400 kHz Bandbreite, höchstens 25 µV Offset, Verstärkung
20 beim Typ A1. Bei 3,3 V Versorgung und Mittelpunkt 1,65 V ergibt 1 mA rund 94 mV am
Ausgang, die RailCom-Schwelle liegt bei ±0,75 V, ab etwa 17 mA ist er am Anschlag. Das genügt
für „besetzt“ und RailCom, aber nicht zum Messen des Fahrstroms. Der Strom muss in der Mitte
eines Halbbits gemessen werden, sonst stören die Umschaltspitzen.

**Zu prüfen:** ob der Verstärker nach dem Anschlag bis zum ersten RailCom-Byte (80 µs nach dem
Endbit) wieder sauber arbeitet, und ob die Bandbreite für 4 µs je Bit reicht.

### Bus

| | CAN | RS-485 |
|---|---|---|
| Wer sendet | jedes Modul bei Änderung, Kollisionen regelt der Bus | Zentrale fragt reihum ab |
| Fehlererkennung | in Hardware | selbst zu programmieren |
| ESP32 | Controller eingebaut (TWAI), Transceiver nötig | UART, Transceiver nötig |

**Empfehlung: CAN**, weil die Module Änderungen sofort und ohne Abfrage melden können.

- Leitungen: Versorgung, GND, CAN-H, CAN-L und **Cutout**. Ohne das Cutout-Signal müsste jedes
  Modul die Pause selbst erkennen.
- Adresse: DIP-Schalter, damit ein Modul ohne Programmieren getauscht werden kann.
- Nachricht: Adresse, besetzt ja/nein, erkannte Lokadresse, Fahrtrichtung. Zusätzlich ein
  regelmäßiges Lebenszeichen, damit der Ausfall eines Moduls auffällt.
- Controller: braucht ADC, zwei Komparatoren, UART und CAN. Kandidat STM32G0B1, Ausstattung vor
  dem Kauf prüfen.

## Vergleich

| | A: zentral | B: Module am Bus |
|---|---|---|
| Besetztmeldung ohne RailCom | nein | ja, auch Wagen mit Widerstandsachsen |
| Alle Abschnitte gleichzeitig | nein, reihum | ja |
| Verdrahtung | sternförmig, empfindliche Signale | ein Bus, kurze Messleitungen |
| Erweiterbar | bis 16 | über 16 hinaus |
| Aufwand je Abschnitt | gering | höher: Verstärker, Controller, Transceiver |
| Software | nur ESP32 | zweite Firmware und Busprotokoll |

**Empfehlung: Variante B.** Sie meldet auch Fahrzeuge ohne RailCom und wächst mit der Anlage.
Lässt sich der Aufwand nicht rechtfertigen, können sich zwei bis vier benachbarte Abschnitte
einen Controller teilen.

## Reihenfolge

1. Leistungsteil umbauen, Kurzschlussabschaltung in die Firmware.
2. **Eine** Messung mit 4,7 Ω, Dioden und INA240 aufbauen und am ESP32 auswerten: zuerst nur
   „besetzt“. Das geht noch ohne Cutout und ohne Bus.
3. Cutout erzeugen und mit dem Analyzer nachmessen.
4. CVs schreiben können, RailCom im Decoder einschalten (CV 29, Bit 3), Empfang mit derselben
   Messung testen.
5. Erst danach zwischen A und B endgültig entscheiden, Modul und Bus entwerfen.

Schritt 2 bis 4 sind für beide Varianten gleich.

## Quellen

- [1] [NMRA S-9.3.2, Entwurf vom 10.04.2026](https://www.nmra.com/sites/default/files/standards/sandrp/DCC/S/s-9-3-2_bi-directional_communications_draft.pdf).
  Es ist ein Entwurf, vor dem Bau mit der gültigen Fassung vergleichen.
- [2] [Datenblatt DRV8874](https://www.ti.com/lit/gpn/drv8874)
- [3] [Pololu 4035](https://www.pololu.com/product/4035)
- [4] [Datenblatt INA240](https://www.ti.com/lit/gpn/ina240)
