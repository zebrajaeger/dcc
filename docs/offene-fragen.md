# Offene Fragen

Antworten werden hier eingetragen. „Vorschlag“ ist eine Empfehlung, noch keine Entscheidung.

## Vor der ersten Implementierung

| Nr. | Frage | Vorschlag | Antwort |
|---|---|---|---|
| 1 | Hängt CH2 wirklich an GPIO6 oder an GPIO5? | CH2 auf GPIO5 stecken, GPIO6 gehört zum Flash | Erledigt: Analyzer neu verdrahtet, siehe README |
| 2 | Darf die vorhandene Firmware `DCC station 0.1.0` überschrieben werden? | Vorher ein Flash-Backup ziehen | Ja, ohne Backup (erledigt) |
| 3 | Wie wird die Lok bedient: serielle Konsole, Weboberfläche per WLAN, Handregler, App (z. B. Z21-Protokoll)? | Mit serieller Konsole beginnen | Serielle Konsole |
| 4 | Was gehört zur ersten Version? | Eine Lok: Fahren, Richtung, Licht (F0), Nothalt | Wie vorgeschlagen, genau eine Lok |
| 5 | Eigener DCC-Encoder oder fertige Bibliothek? | Eigener Encoder über die RMT-Hardware des ESP32 | Eigener Encoder mit RMT |
| 6 | Welche Pins steuern den L298N? | GPIO18 = IN1, GPIO19 = IN2, GPIO23 = ENA | Wie vorgeschlagen |

## Vor dem Anschluss von L298N und Gleis

| Nr. | Frage | Vorschlag | Antwort |
|---|---|---|---|
| 7 | Welche Lok, welcher Decoder, welche Adresse? | Werkseinstellung ist meist Adresse 3 | Fleischmann 7370027 (BR 260, DB), Decoder ZIMO MX616, Adresse 3 |
| 8 | Welches Netzteil (Spannung, Strom)? | Etwa 14 bis 15 V DC mit Strombegrenzung; am L298N fallen grob 2 bis 3 V ab | Labornetzteil, 12 V, Strombegrenzung 0,5 A |
| 9 | Wie werden Strommessung und Kurzschlussabschaltung gelöst? | Nötig vor dem Dauerbetrieb, z. B. Stromsensor am ADC | Für Versuche: Strombegrenzung des Labornetzteils. Dauerbetrieb: geplant mit DRV8876, siehe [Planung](gleisabschnitte.md) |
| 10 | Sollen Decoder-Einstellungen (CVs) gelesen oder geschrieben werden? | Später; Lesen braucht die Strommessung | offen |

Hinweis zu Frage 8: Bei vielen L298N-Modulen darf der 5-V-Jumper nur bis etwa
12 V Eingangsspannung gesteckt sein. Das konkrete Modul vorher prüfen.

Decoder ZIMO MX616 (laut [ZIMO-Katalog 2016](https://www.zimo.at/web2010/documents/Decoder-Katalog%202016_November.pdf)):
höchstens 24 V Fahrspannung, 0,7 A Dauerstrom (1,5 A Spitze), 6 Funktionsausgänge
(Licht vorn und hinten, FA1 bis FA4). Ob FA1 bis FA4 in der Lok belegt sind, ist offen.

## Aus dem Betrieb

| Nr. | Frage | Vorschlag | Antwort |
|---|---|---|---|
| 11 | Welche Funktion unterdrückt das Licht? | Bei `licht an` F1 bis F12 einzeln ein- und ausschalten, mit F1 beginnen | offen |
| 12 | Verträgt sich WLAN mit dem DCC-Signal, oder braucht es einen zweiten Controller? | Ein ESP32 | Ein ESP32 reicht, gemessen bei ausgeschaltetem Gleis (siehe README). Fahren mit WLAN: offen |
| 13 | Warum bricht das WLAN bei voller Sendeleistung ein? | USB-Kabel, 5-V-Versorgung und Lage der Antenne prüfen; bis dahin 7 dBm | offen |
| 14 | Wie hält die Lok an, wenn die WLAN-Bedienung ausfällt? | Lebenszeichen der Bedienung, ohne das die Firmware anhält | offen |
| 15 | Wie werden etwa 10 Gleisabschnitte überwacht: Empfänger zentral am ESP32 oder Module an einem Bus? | RP2040-Module für je 4 Abschnitte an RS-485, siehe [Planung](gleisabschnitte.md) | offen, nach dem ersten Versuchsaufbau |
| 16 | Dürfen bei einem Kurzschluss alle Abschnitte ausfallen? | Ja, dann reicht eine Brücke | Ja |
