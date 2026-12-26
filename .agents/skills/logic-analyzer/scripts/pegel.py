"""Zeigt je Kanal des Logic Analyzers Pegel, Flanken und Pulsbreiten.

Misst nur passiv und öffnet keine serielle Schnittstelle.
Aufruf: python pegel.py [--mhz 4] [--ms 500]
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

RATES = (1, 2, 3, 4, 6, 8, 12, 16, 24)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mhz", type=int, choices=RATES, default=4)
    parser.add_argument("--ms", type=int, default=500)
    args = parser.parse_args()

    sigrok = shutil.which("sigrok-cli") or os.path.expandvars(
        r"%LOCALAPPDATA%\Programs\sigrok-cli\sigrok-cli.exe")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "aufnahme.bin")
        run = subprocess.run([sigrok, "--driver", "fx2lafw", "--config", f"samplerate={args.mhz}m",
                              "--time", str(args.ms), "-O", "binary", "-o", path],
                             capture_output=True, text=True, timeout=args.ms / 1000 + 30)
        if run.returncode or not os.path.exists(path):
            sys.exit(f"Aufzeichnung fehlgeschlagen: {run.stderr.strip()}")
        with open(path, "rb") as f:
            data = f.read()

    wanted = args.ms * args.mhz * 1000
    if len(data) < wanted * 0.99:
        sys.exit(f"Aufzeichnung unvollständig: {len(data)} von {wanted} Abtastwerten, --mhz senken")
    for n in range(8):
        levels = data.translate(bytes(49 if v >> n & 1 else 48 for v in range(256)))
        runs = [m.group() for m in re.finditer(rb"0+|1+", levels)]
        text = f"CH{n}  high {100 * levels.count(b'1') / len(levels):6.2f} %  Flanken {len(runs) - 1}"
        for name, digit in (("high", 49), ("low", 48)):
            widths = [len(r) / args.mhz for r in runs[1:-1] if r[0] == digit]
            if widths:
                text += f"  {name} {min(widths):g}-{max(widths):g} us"
        print(text)


if __name__ == "__main__":
    main()
