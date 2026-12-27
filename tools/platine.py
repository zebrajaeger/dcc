"""Prüft die Platine und erzeugt die Fertigungsdateien für JLCPCB.

Braucht das Python von KiCad 10 (Modul pcbnew), nicht das von PlatformIO:
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" tools\\platine.py pruefen

Befehle:
  pruefen              Schaltplan und Platine prüfen, ändert nichts
  fertigung            veraltete Dateien in hardware/fertigung neu erzeugen
  bild <Ordner>        Platine von oben und unten sowie den Schaltplan ausgeben
  weg J1.1-F1.1 ...    engste Leiterbahn zwischen zwei Pads desselben Netzes in mm

Gelesen wird immer eine Kopie der Platine: pcbnew schreibt sonst beim Laden
hardware/dcc.kicad_pro um.
"""
import collections
import contextlib
import csv
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parent.parent
HARDWARE = ROOT / "hardware"
OUTPUT = HARDWARE / "fertigung"
CLI = pathlib.Path(sys.executable).with_name("kicad-cli.exe")
MM = 1e6

# Drehung bei JLCPCB = Drehung in KiCad + Korrektur. An der Vorschau von JLCPCB geprüft
# (27.12.2026). Alle anderen Gehäuse brauchen keine. Die erste passende Zeile gilt.
ROTATION = [("SOT-23-6", 270), ("SOT-23", 180), ("SOIC-", 270), ("HTSSOP-", 270)]
ROTATION_BY_VALUE = {"MX3502S": 0}
# J21: Bezugspunkt bei JLCPCB ist die Mitte der Lötflächen, in mm nach unten.
OFFSET_Y = {"J21": 1.31}
# Gleiches Teil mit verschiedenen Werten muss in der Stückliste in einer Zeile stehen.
COMMON_NAME = {"C318884": "TS-1187A Taster"}
# Klemmen und Leisten lötet der Nutzer selbst.
BY_HAND = ("TerminalBlock", "PinHeader", "PinSocket")

LAYERS = ("F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,"
          "F.Mask,B.Mask,Edge.Cuts")

# Zwischen x = 31,5 und 34,5 mm trennt ein Streifen die beiden Massen.
STRIP = (31.5, 34.5)
STRIP_ALLOWED = {"BRUECKE_A", "BRUECKE_B", "SCHIENE_A", "SCHIENE_B"}  # an JP16 und JP17

# Strompfade und die Breite, unter die sie nicht fallen sollen. Es sind die Werte
# des jetzigen Layouts (abgerundet), keine berechneten Grenzwerte.
PATHS = [("J1.1", "F1.1", 1.5), ("U1.8", "J2.1", 0.9), ("J2.1", "JP17.1", 0.9),
         ("J2.2", "JP16.1", 0.9), ("JP17.2", "J8.1", 1.2), ("JP16.2", "J8.2", 1.2),
         ("J8.1", "J11.1", 1.5), ("J8.1", "J14.1", 1.5), ("J11.2", "R31.2", 0.9),
         ("J14.2", "R38.2", 0.9), ("L1.2", "J15.1", 1.0), ("J15.1", "JP15.1", 0.7),
         ("J15.2", "J3.1", 0.7)]

# Aufdruck neben einem Pin der Anschlüsse und die Netze, zu denen er passt.
LABELS = {
    "+12V": "+12V_EIN V_MODUL", "GND": "GND_NT SCHIENE_B",
    "A": "ESP_D16 SCHIENE_A BRUECKE_A BUS_A",
    "B": "ESP_D17 SCHIENE_B BRUECKE_B BUS_B ABSCHNITT_1 ABSCHNITT_2 ABSCHNITT_3 ABSCHNITT_4",
    "3V3": "+3V3_M +3V3_ESP", "5V": "USB_5V", "D-": "USB_DM", "D+": "USB_DP",
    "SDA": "I2C_SDA", "SCL": "I2C_SCL", "CLK": "SWCLK", "DIO": "SWDIO",
    "K1A": "KOMP_1A", "K1B": "KOMP_1B", "K2A": "KOMP_2A", "K2B": "KOMP_2B",
    "TX": "BUS_TX ESP_TX", "RX": "BUS_RX ESP_RX", "DIR": "BUS_DIR", "DBG": "DEBUG",
    "EN": "ESP_EN DCC_EN", "PH": "DCC_PH", "D16": "ESP_D16", "D17": "ESP_D17",
    "D5": "ESP_D5", "FAULT": "DRV_FAULT", "SLEEP": "GLEIS_EIN", "D23": "GLEIS_EIN",
    "VIN": "unconnected-(J4-Pin_1-Pad1)",
}


def short(net):
    return net.rsplit("/", 1)[-1]


def cli(*args):
    run = subprocess.run([str(CLI), *map(str, args)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    if run.returncode:
        sys.exit(f"kicad-cli {' '.join(map(str, args[:3]))} fehlgeschlagen:\n{run.stdout}{run.stderr}")


@contextlib.contextmanager
def loaded_board():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name in ("dcc.kicad_pcb", "dcc.kicad_pro", "dcc.kicad_dru"):
            shutil.copy(HARDWARE / name, folder)
        yield pcbnew.LoadBoard(str(pathlib.Path(folder) / "dcc.kicad_pcb"))


def find_pad(board, name):
    ref, number = name.split(".")
    footprint = board.FindFootprintByReference(ref)
    pads = [p for p in footprint.Pads() if p.GetNumber() == number] if footprint else []
    if not pads:
        sys.exit(f"Pad {name} gibt es nicht")
    return pads[0]


def narrowest(board, start, end):
    """Engste Stelle auf dem breitesten Weg. Flächen und Durchkontaktierungen zählen als breit."""
    first, last = find_pad(board, start), find_pad(board, end)
    net = first.GetNetCode()
    if net != last.GetNetCode():
        sys.exit(f"{start} und {end} liegen nicht am selben Netz")
    items = [t for t in board.GetTracks() if t.GetNetCode() == net]
    items += [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetCode() == net]
    width = [i.GetWidth() / MM if i.Type() == pcbnew.PCB_TRACE_T else 9 for i in items]
    areas = [(z.GetFilledPolysList(layer), layer) for z in board.Zones()
             if not z.GetIsRuleArea() and z.GetNetCode() == net for layer in z.GetLayerSet().Seq()]
    copper = list(board.GetEnabledLayers().CuStack())

    def touches(i, j):
        if i >= len(items) and j >= len(items):
            return False
        if i >= len(items):
            i, j = j, i
        item = items[i]
        if j >= len(items):
            poly, layer = areas[j - len(items)]
            return item.IsOnLayer(layer) and poly.Collide(item.GetEffectiveShape(layer), int(0.02 * MM))
        other = items[j]
        return any(item.IsOnLayer(q) and other.IsOnLayer(q)
                   and item.GetEffectiveShape(q).Collide(other.GetEffectiveShape(q), 0) for q in copper)

    def index(pad):
        return next(i for i, item in enumerate(items) if item.m_Uuid == pad.m_Uuid)

    width += [8] * len(areas)
    best, done, goal = {index(first): 99}, set(), index(last)
    while True:
        rest = [k for k in best if k not in done]
        if not rest:
            return 0
        k = max(rest, key=best.get)
        if k == goal:
            return round(best[k], 2)
        done.add(k)
        for j in range(len(width)):
            reach = min(best[k], width[j])
            if j not in done and reach > best.get(j, 0) and touches(k, j):
                best[j] = reach


def holes_in_pads(board):
    """Durchkontaktierungen in Lötflächen saugen beim Bestücken das Lot ab."""
    found = []
    pads = [(f, p) for f in board.GetFootprints() for p in f.Pads()
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.F_Cu)]
    for via in board.GetTracks():
        if via.Type() != pcbnew.PCB_VIA_T:
            continue
        for footprint, pad in pads:
            if pad.GetEffectiveShape(pcbnew.F_Cu).Collide(via.GetPosition(), via.GetDrillValue() // 2):
                found.append(f"{footprint.GetReference()}.{pad.GetNumber()}: Loch in der Lötfläche")
    return found


def tracks_in_strip(board):
    found = set()
    middle = sum(STRIP) / 2
    for track in board.GetTracks():
        x = [track.GetStart().x / MM, track.GetEnd().x / MM]
        inside = any(STRIP[0] < v < STRIP[1] for v in x) or (x[0] < middle) != (x[1] < middle)
        if inside and short(track.GetNetname()) not in STRIP_ALLOWED:
            found.add(f"{short(track.GetNetname())}: Leitung im Trennstreifen")
    return sorted(found)


def wrong_labels(board):
    pads = [(short(p.GetNetname()), p.GetPosition(), f"{f.GetReference()}.{p.GetNumber()}")
            for f in board.GetFootprints() for p in f.Pads()
            if (re.fullmatch(r"J\d+", f.GetReference()) and f.GetReference() != "J21")
            or f.GetReference() in ("JP16", "JP17")]
    found, count = [], 0
    for text in board.GetDrawings():
        if not isinstance(text, pcbnew.PCB_TEXT) or text.GetLayer() != pcbnew.F_SilkS:
            continue
        if text.GetText() not in LABELS:
            continue
        count += 1
        spot = text.GetPosition()
        net, _, name = min(pads, key=lambda p: math.hypot(p[1].x - spot.x, p[1].y - spot.y))
        if net not in LABELS[text.GetText()].split():
            found.append(f"Aufdruck „{text.GetText()}“ steht neben {name} mit dem Netz {net}")
    return found, count


def parts(board):
    """Zeilen für Stückliste und Bestückung sowie die nicht bestückten Teile."""
    def natural(footprint):
        ref = footprint.GetReference()
        return re.match(r"\D*", ref)[0], int((re.search(r"\d+", ref) or ["0"])[0])

    bom, cpl, empty = collections.defaultdict(list), [], []
    for footprint in sorted(board.GetFootprints(), key=natural):
        ref, value = footprint.GetReference(), footprint.GetValue()
        name = str(footprint.GetFPID().GetLibItemName())
        if footprint.IsExcludedFromPosFiles():
            continue
        if footprint.IsDNP():
            empty.append(ref)
            continue
        if name.startswith(BY_HAND):
            continue
        number = {f.GetName(): f.GetText() for f in footprint.GetFields()}.get("LCSC", "")
        if not re.fullmatch(r"C\d+", number):
            sys.exit(f"{ref}: Feld LCSC fehlt")
        extra = next((angle for prefix, angle in ROTATION if name.startswith(prefix)), 0)
        extra = ROTATION_BY_VALUE.get(value, extra)
        spot = footprint.GetPosition()
        bom[(COMMON_NAME.get(number, value), name, number)].append(ref)
        cpl.append((ref, f"{spot.x / MM:.4f}mm", f"{-spot.y / MM - OFFSET_Y.get(ref, 0):.4f}mm", "Top",
                    round((footprint.GetOrientationDegrees() + extra) % 360) % 360))
    rows = [(value, ",".join(refs), name, number) for (value, name, number), refs in bom.items()]
    return rows, cpl, empty


def export_gerbers(folder):
    source = HARDWARE / "dcc.kicad_pcb"
    cli("pcb", "export", "gerbers", "--check-zones", "--subtract-soldermask", "-l", LAYERS,
        "-o", f"{folder}/", source)
    cli("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
        "--excellon-oval-format", "alternate", "-u", "mm", "-o", f"{folder}/", source)
    files = sorted(pathlib.Path(folder).iterdir(), key=lambda f: f.name)
    if len(files) != 14:
        sys.exit(f"14 Dateien erwartet, {len(files)} erzeugt: {[f.name for f in files]}")
    return files


def gerbers_differ(files):
    """Vergleicht mit gerber.zip und übergeht die Zeilen mit dem Erstellungsdatum."""
    def content(data):
        return [line for line in data.splitlines() if not re.search(rb"CreationDate|[Dd]ate[: ]", line)]

    path = OUTPUT / "gerber.zip"
    if not path.exists():
        return True
    with zipfile.ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(f.name for f in files):
            return True
        return any(content(archive.read(f.name)) != content(f.read_bytes()) for f in files)


def differs(path, rows):
    if not path.exists():
        return True
    with open(path, encoding="utf-8", newline="") as file:
        old = list(csv.reader(file))[1:]
    return sorted(old) != sorted([str(v) for v in row] for row in rows)


def check():
    problems = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = pathlib.Path(folder)
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda args: cli(*args), [
                ("sch", "erc", "--severity-all", "--format", "json", "-o", folder / "erc.json",
                 HARDWARE / "dcc.kicad_sch"),
                ("sch", "export", "netlist", "--format", "kicadsexpr", "-o", folder / "dcc.net",
                 HARDWARE / "dcc.kicad_sch"),
                ("pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json",
                 "-o", folder / "drc.json", HARDWARE / "dcc.kicad_pcb")]))
        erc = json.loads((folder / "erc.json").read_text(encoding="utf-8"))
        drc = json.loads((folder / "drc.json").read_text(encoding="utf-8"))
        nets = subprocess.run([sys.executable, str(ROOT / "tools" / "check_netz.py"), str(folder / "dcc.net")],
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def report(title, found, note=""):
        print(f"{'ok    ' if not found else 'FEHLER'} {title}: {len(found)} Befunde{note}")
        for line in found[:20]:
            print("       ", line)
        problems.extend(found)

    def describe(entry):
        where = "; ".join(i["description"][:70] + (" @ {x}, {y}".format(**i["pos"]) if "pos" in i else "")
                          for i in entry["items"])
        return f"{entry['type']}: {entry['description'][:120]} [{where}]"

    report("Schaltplan (ERC)", [describe(v) for sheet in erc["sheets"] for v in sheet["violations"]])
    lines = (nets.stdout + nets.stderr).strip().splitlines()
    report("Verbindungsliste", lines[:-1] if nets.returncode else [], f" ({lines[-1]})")
    report("Platine (DRC)", [describe(v) for v in drc["violations"]])
    report("Platine wie Schaltplan", [describe(v) for v in drc["schematic_parity"]])
    report("offene Verbindungen", [describe(v) for v in drc["unconnected_items"]])
    with loaded_board() as board:
        report("Löcher in Lötflächen", holes_in_pads(board))
        report("Trennstreifen", tracks_in_strip(board))
        found, count = wrong_labels(board)
        report("Aufdruck an den Pins", found, f" ({count} geprüft)")
        measured = [(a, b, low, narrowest(board, a, b)) for a, b, low in PATHS]
        report("Breite der Strompfade", [f"{a} bis {b}: {w} mm statt mindestens {low} mm"
                                         for a, b, low, w in measured if w < low])
        bom, cpl, _ = parts(board)
    old = [name for name, rows in (("bom.csv", bom), ("cpl.csv", cpl)) if differs(OUTPUT / name, rows)]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        if gerbers_differ(export_gerbers(folder)):
            old.append("gerber.zip")
    report("Fertigungsdateien aktuell", [f"{name} ist veraltet, „fertigung“ ausführen" for name in old])
    print("\nAlles in Ordnung" if not problems else f"\n{len(problems)} Befunde")
    return bool(problems)


def manufacture():
    def write(name, head, rows):
        with open(OUTPUT / name, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(head)
            writer.writerows(rows)

    changed = []
    with loaded_board() as board:
        bom, cpl, empty = parts(board)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        files = export_gerbers(folder)
        if gerbers_differ(files):
            changed.append("gerber.zip")
            with zipfile.ZipFile(OUTPUT / "gerber.zip", "w", zipfile.ZIP_DEFLATED) as archive:
                for file in files:
                    archive.write(file, file.name)
    for name, head, rows in (("bom.csv", ["Comment", "Designator", "Footprint", "JLCPCB Part #"], bom),
                             ("cpl.csv", ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], cpl)):
        if differs(OUTPUT / name, rows):
            changed.append(name)
            write(name, head, rows)
    print("Geändert, bei JLCPCB neu hochladen:", ", ".join(changed) or "nichts")
    print(f"{len(bom)} Sorten, {len(cpl)} Teile, nicht bestückt: {', '.join(empty)}")
    print("Zahlen in hardware/fertigung/pruefliste.md vergleichen.")


def pictures(folder):
    folder = pathlib.Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    jobs = [("pcb", "render", "--side", side, "--width", 1850, "--height", 2000, "--zoom", 0.98,
             "-o", folder / f"{side}.png", HARDWARE / "dcc.kicad_pcb") for side in ("top", "bottom")]
    jobs.append(("sch", "export", "pdf", "-o", folder / "schaltplan.pdf", HARDWARE / "dcc.kicad_sch"))
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda args: cli(*args), jobs))
    print(f"top.png, bottom.png und schaltplan.pdf in {folder}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    command, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if command == "pruefen":
        sys.exit(check())
    elif command == "fertigung":
        manufacture()
    elif command == "bild" and len(args) == 1:
        pictures(args[0])
    elif command == "weg" and args:
        with loaded_board() as board:
            for pair in args:
                start, end = pair.split("-")
                print(f"{pair}: {narrowest(board, start, end)} mm")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
