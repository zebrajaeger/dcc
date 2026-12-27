---
name: platine
description: Schaltplan und Platine der DCC-Zentrale (KiCad 10, hardware/) ändern, prüfen und Fertigungsdateien für JLCPCB erzeugen. Verwenden bei Änderungen an Bauteilen, Leitungen, Aufdruck oder Lötbrücken, bei Fragen zu DRC, ERC, Gerber, BOM, CPL oder Bauteilen bei JLCPCB und vor jeder Bestellung.
---

# Platine ändern, prüfen und bestellen

Was die Schaltung tut und warum, steht in `docs/gleisabschnitte.md`, der Bestellablauf in
`hardware/fertigung/pruefliste.md`. Hier steht nur, wie man daran arbeitet.

## Was wo steht

| Datei | Inhalt |
|---|---|
| `hardware/*.kicad_sch`, `dcc.kicad_pcb` | Original von Schaltplan und Platine |
| `hardware/verbindungen.txt` | Sollliste: welcher Pin an welchem Netz hängt, von Hand gepflegt |
| `hardware/dcc.kicad_dru` | 2,5 mm Abstand zwischen den beiden Massen, Ausnahme für JP16 und JP17 |
| `hardware/fertigung/` | erzeugte Dateien für JLCPCB, nie von Hand ändern |
| `tools/platine.py` | prüft, exportiert, zeichnet, misst Leitungsbreiten |

Schaltplan und Platine wurden anfangs von Skripten erzeugt. Die gibt es nicht mehr, die KiCad-Dateien sind das Original.

## Werkzeug

Es läuft nur mit dem Python von KiCad (PowerShell):

```powershell
& "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\python.exe" tools\platine.py pruefen
```

| Befehl | Zweck |
|---|---|
| `pruefen` | ERC, Sollliste, DRC, Vergleich mit dem Schaltplan, Löcher in Lötflächen, Trennstreifen, Aufdruck, Strompfade, Aktualität der Fertigungsdateien. Ändert nichts, dauert etwa 15 Sekunden |
| `fertigung` | `gerber.zip`, `bom.csv` und `cpl.csv` neu schreiben, soweit sich ihr Inhalt geändert hat. Nennt die geänderten Dateien |
| `bild <Ordner>` | Ansichten von oben und unten, Schaltplan als PDF. Ordner außerhalb des Repos wählen |
| `weg U1.8-J2.1` | engste Leiterbahn auf dem Weg zwischen zwei Pads |

Meldungen mit `assert` auf der Fehlerausgabe stammen von KiCad und sind harmlos.

## Nur einen Wert ändern

Der häufigste Fall, zum Beispiel ein anderer Widerstand in derselben Baugröße:

1. Wert und Feld `LCSC` **im Schaltplan und auf der Platine** ändern. Beide Dateien enthalten sie, und die BOM
   entsteht aus der Platine. In den Dateien nach `"Reference" "R24"` suchen und den Block dazu bearbeiten.
2. Prüfen, ob die Teilenummer schon in `bom.csv` vorkommt. Dann kommt keine neue Sorte dazu.
3. `fertigung`, danach `pruefen`. Sollliste und Flächen bleiben unverändert.
4. `git grep` nach dem alten Wert in Doku und Schaltplantexten.

## Ablauf einer Änderung an der Schaltung

1. `pruefen` laufen lassen, damit der Ausgangszustand bekannt ist.
2. `verbindungen.txt` zuerst anpassen: Sie beschreibt, was herauskommen soll.
3. Schaltplan ändern. Jedes bestückte Teil braucht das Feld `LCSC` und einen Footprint.
4. Platine ändern (siehe unten), danach **die Flächen neu füllen**. `pruefen` füllt sie nicht.
5. `pruefen`: Außer veralteten Fertigungsdateien darf nichts gemeldet werden. Neue Strompfade, Aufdrucke oder Klemmen in den Tabellen am Anfang von
   `tools/platine.py` ergänzen, sonst werden sie nicht geprüft.
6. `bild` ausführen und die Bilder **ansehen**. Verdeckten oder missverständlichen Aufdruck findet keine Prüfung.
7. `fertigung` ausführen, dann noch einmal `pruefen`, jetzt ganz ohne Befund.
8. `docs/gleisabschnitte.md`, die Teilezahlen in der Prüfliste und bei Bedarf `docs/stand.md` anpassen.
9. Dem Nutzer sagen, welche Dateien er bei JLCPCB neu hochladen muss (`fertigung` nennt sie).

Größere Umbauten macht der Nutzer am bequemsten selbst in KiCad. Vor jeder Änderung prüfen, ob KiCad die Dateien
offen hat (`hardware/~*.lck`). Dann nachfragen, sonst überschreibt eine Seite die andere.

## Platine per Skript ändern

In einer Kopie des Ordners arbeiten und nur `dcc.kicad_pcb` zurückkopieren. `pcbnew` schreibt beim Laden und
Speichern `dcc.kicad_pro` um, dabei gehen Einstellungen verloren. Die Kopie braucht auch `dcc.kicad_pro` und
`dcc.kicad_dru`, sonst werden die Flächen mit falschen Abständen gefüllt.

```python
import pathlib, shutil, tempfile
import pcbnew

original = pathlib.Path("hardware")
copy = pathlib.Path(tempfile.mkdtemp()) / "hardware"
shutil.copytree(original, copy)
board = pcbnew.LoadBoard(str(copy / "dcc.kicad_pcb"))
mm = pcbnew.FromMM

via = pcbnew.PCB_VIA(board)
via.SetPosition(pcbnew.VECTOR2I(mm(79), mm(96)))
via.SetWidth(mm(0.6))
via.SetDrill(mm(0.3))
via.SetNet(board.FindNet("SCHIENE_B"))  # Netze eines Blatts heißen z. B. /Messkanäle/ABSCHNITT_1
board.Add(via)

pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(str(copy / "dcc.kicad_pcb"), board)
shutil.copy(copy / "dcc.kicad_pcb", original)
```

- Koordinaten in mm, x nach rechts, y nach unten, Ursprung oben links.
- Ein neues Teil auf der Platine muss über seine Kennung (`path`) mit dem Symbol im Schaltplan verknüpft sein. Fehlt
  sie, meldet `pruefen` eine Abweichung vom Schaltplan. In KiCad erledigt das „Platine aus Schaltplan aktualisieren“.
- `dcc.kicad_pcb` ist über 3 MB groß: nicht ganz einlesen, sondern suchen oder über `pcbnew` abfragen.

## Regeln der Platine

- **Zwei Massen:** links `GND_NT` (Netzteil), rechts `SCHIENE_B` (springt mit dem Gleis). Nie verbinden. Über den
  Trennstreifen (x 31,5 bis 34,5 mm) gehen nur U2 sowie JP16 und JP17.
- **Lagen:** F.Cu Bauteile und Leitungen, In1 Masse, In2 Versorgung, B.Cu Leitungen und Masse. In den inneren Lagen
  keine Leitungen, einzige Ausnahme ist das kurze Stück `+3V3_REG` zu JP15.
- Unter der ESP32-Antenne (x bis 31,5, y bis 16 mm) und um die Befestigungslöcher bleibt alles frei von Kupfer.
- Nur die Oberseite wird bestückt. Keine Durchkontaktierung in eine Lötfläche setzen.
- Außenmaß höchstens 100 × 100 mm.
- Die Platine soll ohne Beschreibung benutzbar sein: jede Klemme, Leiste, Lötbrücke und jeder Taster mit
  Funktion beschriften, Warnungen direkt daneben.
- Lötbrücken und Klemmen nicht umbenennen, ohne alle Stellen zu suchen (`git grep JP15`): Aufdruck, Schaltplantexte,
  Sollliste, Doku und `tools/platine.py`.

## Bauteile und JLCPCB

- Der Nutzer will gängige, vorrätige Teile und **Basic** vor Preferred vor Extended. Je Extended-Sorte kostet die
  Bestückungsart „Economic“ etwa 3 $ Rüstgebühr je Bestellung, Basic und Preferred nichts. Bei „Standard“ zahlt jede Sorte.
- Bestand, Preis und Typ jedes Mal neu abfragen, sie ändern sich täglich. Ohne Anmeldung geht das Fremdverzeichnis
  `https://jlcsearch.tscircuit.com/api/search?q=C17415`. Seine Preise können abweichen, das dazusagen.
  Dabei nie Projektnamen oder persönliche Daten mitschicken.
- **Die Drehung im CPL weicht von KiCad ab.** Die Korrekturen stehen in `tools/platine.py` und wurden an der Vorschau von
  JLCPCB bestätigt. Öffentliche Drehtabellen widersprachen sich. Bei einem neuen Gehäuse oder einem Ersatzteil muss der
  Nutzer die Vorschau prüfen: Pin 1 am Dreieck des Aufdrucks.
- Gleiche Teile mit verschiedenen Werten (SW1, SW2) müssen in der BOM in einer Zeile stehen.
- Bestellen, hochladen und bezahlen macht der Nutzer selbst.
