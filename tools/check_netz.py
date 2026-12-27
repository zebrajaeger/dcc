"""Vergleicht die KiCad-Netzliste Pin für Pin mit hardware/verbindungen.txt.

Aufruf: python tools/check_netz.py <netzliste>
Die Netzliste erzeugt:
  kicad-cli sch export netlist --format kicadsexpr -o <netzliste> hardware/dcc.kicad_sch
"""
import pathlib
import re
import sys

SOLL = pathlib.Path(__file__).parent.parent / "hardware" / "verbindungen.txt"


def read_expected():
    pins = {}
    for line in SOLL.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        net, names = line.split(": ")
        for pin in names.split():
            if pin in pins:
                sys.exit(f"{pin} steht doppelt in der Sollliste")
            pins[pin] = net
    return pins


def read_actual(path):
    text = pathlib.Path(path).read_text(encoding="utf-8")
    text = text[text.index("(nets"):]
    pins = {}
    for block in re.split(r"\(net\s+(?=\(code)", text)[1:]:
        name = re.search(r'\(name "([^"]*)"', block)[1]
        for ref, pin in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block):
            pins[f"{ref}.{pin}"] = name
    return pins


def main():
    expected, actual = read_expected(), read_actual(sys.argv[1])
    errors = [f"{pin}: fehlt im Schaltplan" for pin in expected if pin not in actual]
    errors += [f"{pin}: fehlt in der Sollliste" for pin in actual if pin not in expected]
    for pin, net in expected.items():
        if pin not in actual:
            continue
        name = actual[pin].rsplit("/", 1)[-1]
        if net == "-":
            if not name.startswith("unconnected-"):
                errors.append(f"{pin}: soll offen sein, liegt an {name}")
        elif name != net:
            errors.append(f"{pin}: soll {net}, ist {name}")
    # Gleicher Kurzname auf zwei Blättern wäre trotzdem getrennt.
    full = {}
    for pin, name in actual.items():
        full.setdefault(name.rsplit("/", 1)[-1], set()).add(name)
    errors += [f"{short}: mehrere getrennte Netze {sorted(names)}" for short, names in full.items() if len(names) > 1]
    print("\n".join(errors))
    print(f"{len(expected)} Pins verglichen, {len(errors)} Abweichungen")
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
