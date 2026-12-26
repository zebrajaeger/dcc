"""Prüft das DCC-Signal mit dem Logic Analyzer an den Messpins.

Steuert den ESP32 über die serielle Konsole und dekodiert das gemessene Signal
unabhängig von der Firmware. CH3 = GPIO16 (Kopie von IN1),
CH4 = GPIO17 (Kopie von IN2), CH5 = GPIO5 (Kopie von ENA).

ACHTUNG: Der volle Test schaltet das Gleis ein und fährt. Dafür das Netzteil des
L298N ausschalten. Mit --stand prüft er nur Funktionen, ohne das
Gleis einzuschalten und ohne Fahrbefehle.

Aufruf: %USERPROFILE%/.platformio/penv/Scripts/python.exe tools/check_dcc.py [--stand] [COM11]
"""
import os
import re
import subprocess
import sys
import tempfile
import time

import serial

SIGROK = os.path.expandvars(r"%LOCALAPPDATA%\Programs\sigrok-cli\sigrok-cli.exe")
MHZ = 4
CH_IN1, CH_IN2, CH_ENABLE = 3, 4, 5
IDLE = (0xFF, 0x00, 0xFF)
errors = []


def check(ok, text):
    print(("  ok      " if ok else "  FEHLER  ") + text)
    if not ok:
        errors.append(text)


def capture(ms):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "c.bin")
        subprocess.run([SIGROK, "--driver", "fx2lafw", "--config", f"samplerate={MHZ}m",
                        "--time", str(ms), "-O", "binary", "-o", path], check=True, timeout=60)
        with open(path, "rb") as f:
            data = f.read()
    assert len(data) >= ms * MHZ * 1000 * 0.99, "Aufzeichnung unvollständig"
    return data


def channel(data, n):
    return data.translate(bytes(49 if v >> n & 1 else 48 for v in range(256)))


def decode(data):
    """Liefert Pakete als (Startzeit, Endzeit, Bytes) in µs; prüft Zeiten und Gegenphase."""
    a = channel(data, CH_IN1)
    runs = [(m.start() / MHZ, (m.end() - m.start()) / MHZ, m.group()[0] == 49)
            for m in re.finditer(rb"0+|1+", a)][1:-1]
    if runs and not runs[0][2]:
        runs = runs[1:]
    bits, bad, ones, zeros = [], 0, [], []
    for (t, high, _), (_, low, _) in zip(runs[::2], runs[1::2]):
        if 55 <= high <= 61 and 55 <= low <= 61 and abs(high - low) <= 3:
            bits.append((t, 1)); ones += [high, low]
        elif 95 <= high <= 9900 and 95 <= low <= 9900:
            bits.append((t, 0)); zeros += [high, low]
        else:
            bad += 1
    check(bits and bad == 0, f"{len(bits)} Bits, {bad} mit unzulässiger Zeit")
    if ones and zeros:
        print(f"          1-Halbbit {min(ones)}-{max(ones)} us, 0-Halbbit {min(zeros)}-{max(zeros)} us")
    same = sum(1 for v in data if (v >> CH_IN1 & 1) == (v >> CH_IN2 & 1))
    check(same <= len(runs) * 2, f"IN1/IN2 gegenphasig ({same} von {len(data)} Abtastwerten gleich)")

    packets, i, count, broken = [], 0, 0, 0
    while i < len(bits):
        if bits[i][1]:
            count += 1; i += 1
            continue
        if count < 14:
            broken += bool(packets)  # vor dem ersten Paket nur Synchronisation
            count = 0; i += 1
            continue
        start, values = bits[i][0], []
        while i + 9 < len(bits) and bits[i][1] == 0:
            values.append(int("".join(str(b[1]) for b in bits[i + 1:i + 9]), 2)); i += 9
        if i + 9 >= len(bits):
            break
        xor = 0
        for v in values:
            xor ^= v
        broken += xor != 0
        packets.append((start, bits[i][0], tuple(values)))
        count = 0  # das Endbit zählt nicht zur Präambel
        i += 1
    check(packets and broken == 0, f"{len(packets)} Pakete, {broken} fehlerhaft")
    return packets


def packet(*values):
    xor = 0
    for v in values:
        xor ^= v
    return (*values, xor)


def main():
    args = sys.argv[1:]
    standing = "--stand" in args
    ports = [a for a in args if not a.startswith("--")]
    port = serial.Serial()
    port.port = ports[0] if ports else "COM11"
    port.baudrate, port.timeout, port.dtr, port.rts = 115200, 0.3, False, True
    port.open(); time.sleep(0.1); port.rts = False; time.sleep(1.5)
    print(port.read(port.in_waiting).decode("utf-8", "replace")[-160:])

    def send(text):
        port.reset_input_buffer()
        port.write(text.encode()); time.sleep(0.2)
        return port.read(port.in_waiting).decode("utf-8", "replace").strip()

    def expected(speed, g1=0x80, g2=0xB0, g3=0xA0, address=(3,)):
        return {packet(*address, value) for value in (speed, g1, g2, g3)}

    long = (0xC3, 0xE8)
    # Name, Eingabe, erwartete Pakete außer Idle, Gleis ein?
    functions = [
        ("Start", "", expected(0x60), False),
        ("F1", "f 1 an\n", expected(0x60, 0x81), False),
        ("F0, F4, F5, F12", "f 1 aus\nf 0 an\nf 4 an\nf 5 an\nf 12 an\n",
         expected(0x60, 0x98, 0xB1, 0xA8), False),
        ("F2, F3, F8, F9", "f 0 aus\nf 4 aus\nf 5 aus\nf 12 aus\nf 2 an\nf 3 an\nf 8 an\nf 9 an\n",
         expected(0x60, 0x86, 0xB8, 0xA1), False),
        ("F6, F7, F10, F11", "f 2 aus\nf 3 aus\nf 8 aus\nf 9 aus\nf 6 an\nf 7 an\nf 10 an\nf 11 an\n",
         expected(0x60, 0x80, 0xB6, 0xA6), False),
        ("ungültige Eingaben", "f 13 an\nf 1\nf 1 ein\nf an\n", expected(0x60, 0x80, 0xB6, 0xA6), False),
        ("alle aus", "f 6 aus\nf 7 aus\nf 10 aus\nf 11 aus\n", expected(0x60), False),
    ]
    driving = [
        ("Gleis ein", "ein\n", expected(0x60), True),
        ("Stufe 1 vor", "v 1\n", expected(0x62), True),
        ("Stufe 28, Licht", "v 28\nlicht an\n", expected(0x7F, 0x90), True),
        ("ungültige Stufe", "v 29\n", expected(0x7F, 0x90), True),
        ("Nothalt ohne Enter", "!", expected(0x61, 0x90), True),
        ("rückwärts Stufe 2", "rueck\nv 2\n", expected(0x52, 0x90), True),
        ("Adresse bei Fahrt gesperrt", "adr 5\n", expected(0x52, 0x90), True),
        ("lange Adresse 1000", "v 0\nadr 1000\n", expected(0x40, 0x90, address=long), True),
        ("Gleis aus", "v 5\naus\n", expected(0x40, 0x90, address=long), False),
    ]
    steps = functions if standing else functions + driving
    try:
        for name, text, wanted, power in steps:
            print(f"\n{name}: {send(text) if text else ''}")
            data = capture(300)
            packets = decode(data)
            seen = {p[2] for p in packets} - {IDLE}
            check(seen == wanted, "Inhalt " + ", ".join(bytes(p).hex(" ") for p in sorted(seen)))
            level = channel(data, CH_ENABLE)
            check(level.count(b"1" if power else b"0") == len(level), f"ENA durchgehend {'high' if power else 'low'}")
            gaps = [q[0] - p[1] for n, p in enumerate(packets) for q in packets[n + 1:n + 4]
                    if p[2] != IDLE and q[2] != IDLE]
            check(gaps and min(gaps) >= 5000, f"Abstand gleicher Adresse min. {min(gaps, default=0):.0f} us")

        print("\nDauertest 5 s mit Konsolenlast:")
        job = subprocess.Popen([sys.executable, __file__, "--capture"], stdout=subprocess.PIPE)
        end = time.time() + 7
        while time.time() < end and job.poll() is None:
            port.write(b"status\nhilfe\n"); port.read(port.in_waiting); time.sleep(0.02)
        data = job.communicate(timeout=30)[0]
        check(len(data) >= 5000 * MHZ * 990, "Aufzeichnung vollständig")
        decode(data)
    finally:
        port.write(b"aus\n"); port.flush(); time.sleep(0.2); port.close()
    print(f"\nErgebnis: {len(errors)} Fehler")
    return bool(errors)


if __name__ == "__main__":
    if sys.argv[1:] == ["--capture"]:
        sys.stdout.buffer.write(capture(5000))
    else:
        sys.exit(main())
