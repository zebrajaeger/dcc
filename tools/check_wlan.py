"""Misst das DCC-Signal ohne Last, mit WLAN-Last und mit Flash-Schreibzugriffen.

Braucht die Firmware aus der Umgebung wlantest.
Das Gleis bleibt aus, es werden keine Fahrbefehle gesendet.

Mit --netz meldet sich der ESP32 mit den Zugangsdaten aus config.h im WLAN an und tauscht
Daten mit diesem PC aus. PC und ESP32 müssen sich im Netz erreichen können.

Mit --direkt spannt der ESP32 ein eigenes Netz auf, mit dem sich dieser PC per WLAN
verbindet (Windows, der PC sollte per Kabel im Internet sein). Verglichen werden volle und
reduzierte Sendeleistung. Das WLAN-Profil wird am Ende wieder gelöscht.

Aufruf: %USERPROFILE%/.platformio/penv/Scripts/python.exe tools/check_wlan.py [--netz|--direkt] [COM11]
"""
import contextlib
import io
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor

import serial

import check_dcc as dcc

ROUNDS = 3  # Aufzeichnungen zu je 5 s


def evaluate(data):
    """Läuft in einem eigenen Prozess, liefert Ausgabe und Fehler."""
    dcc.errors.clear()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        dcc.decode(data)
        dcc.check(b"1" not in dcc.channel(data, dcc.CH_ENABLE), "Gleis durchgehend aus")
    return output.getvalue(), list(dcc.errors)


class Traffic:
    """Datenstrom in beide Richtungen und kurze Webanfragen an den ESP32."""

    def __init__(self, host):
        self.host, self.running = host, True
        self.failed = 0  # Webanfragen ohne Antwort
        self.threads = [threading.Thread(target=t, daemon=True) for t in (self.stream, self.requests)]
        for thread in self.threads:
            thread.start()

    def stream(self):
        while self.running:
            try:
                with socket.create_connection((self.host, 8080), 3) as link:
                    link.settimeout(3)
                    reader = threading.Thread(target=self.read, args=(link,), daemon=True)
                    reader.start()
                    while self.running and reader.is_alive():
                        link.sendall(bytes(1460))
                    link.shutdown(socket.SHUT_RDWR)
            except OSError:
                time.sleep(0.2)

    def read(self, link):
        try:
            while self.running and link.recv(65536):
                pass
        except OSError:
            pass

    def requests(self):
        while self.running:
            try:
                with socket.create_connection((self.host, 8081), 3) as link:
                    link.settimeout(3)
                    link.sendall(b"GET / HTTP/1.1\r\n\r\n")
                    link.recv(200)
            except OSError:
                self.failed += 1
            time.sleep(0.05)

    def stop(self):
        self.running = False
        for thread in self.threads:
            thread.join(5)


SSID = "DCC-2-Test"
PROFILE = f"""<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">
<name>{SSID}</name><SSIDConfig><SSID><name>{SSID}</name></SSID></SSIDConfig>
<connectionType>ESS</connectionType><connectionMode>manual</connectionMode>
<MSM><security><authEncryption><authentication>WPA2PSK</authentication>
<encryption>AES</encryption><useOneX>false</useOneX></authEncryption>
<sharedKey><keyType>passPhrase</keyType><protected>false</protected>
<keyMaterial>%s</keyMaterial></sharedKey></security></MSM></WLANProfile>"""


def netsh(*args):
    result = subprocess.run(["netsh", "wlan", *args], capture_output=True, timeout=20)
    return result.returncode == 0, result.stdout.decode("cp850", "replace").strip()


def join(password):
    """Verbindet diesen PC mit dem Netz des ESP32."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "profil.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(PROFILE % password)
        ok, text = netsh("add", "profile", f"filename={path}", "user=current")
    if not ok:
        sys.exit(f"WLAN-Profil nicht angelegt: {text}")
    for _ in range(8):
        ok, text = netsh("connect", f"name={SSID}", f"ssid={SSID}")
        for _ in range(5):
            try:
                socket.create_connection(("192.168.4.1", 8081), 1).close()
                return
            except OSError:
                time.sleep(0.5)
    sys.exit(f"PC erreicht den ESP32 nicht: {text}")


def leave():
    netsh("disconnect")
    netsh("delete", "profile", f"name={SSID}")


LOCAL = [  # Name, Befehle, Datenverkehr, Zähler, die steigen müssen
    ("ohne Last", [], False, ()),
    ("WLAN", ["test wlan"], False, ("Suchen",)),
    ("Flash", ["test aus", "test flash"], False, ("Schreibvorgaenge",)),
    ("WLAN und Flash", ["test wlan"], False, ("Suchen", "Schreibvorgaenge")),
]
TRAFFIC = ("Empfangen", "Gesendet", "Anfragen")
NETWORK = [
    ("verbunden", [], False, ()),
    ("Datenverkehr", [], True, TRAFFIC),
    ("Datenverkehr und Flash", ["test flash"], True, (*TRAFFIC, "Schreibvorgaenge")),
    ("Neuverbinden", ["test aus", "test neu"], False, ("Neuverbindungen",)),
]

DIRECT = [  # test tx: Viertel-dBm; volle Leistung zuletzt, weil sie die Verbindung stören kann
    ("7 dBm", ["test tx 34"], True, TRAFFIC),
    ("7 dBm und Flash", ["test flash"], True, (*TRAFFIC, "Schreibvorgaenge")),
    ("volle Leistung", ["test aus", "test tx 78"], True, TRAFFIC),
]


def main():
    args = sys.argv[1:]
    network, direct = "--netz" in args, "--direkt" in args
    ports = [a for a in args if not a.startswith("--")]
    port = serial.Serial()
    port.port = ports[0] if ports else "COM11"
    port.baudrate, port.timeout, port.dtr, port.rts = 115200, 0.3, False, True
    port.open(); time.sleep(0.1); port.rts = False; time.sleep(1.5)

    def state(command="test", timeout=3):
        """Sendet einen Testbefehl und liefert die Zähler."""
        port.reset_input_buffer()
        port.write(command.encode() + b"\n")
        text, end = "", time.time() + timeout
        while time.time() < end:
            text += port.read(port.in_waiting or 1).decode("utf-8", "replace")
            match = re.search(r"Test: (.*RSSI=\S+)\r?\n", text)
            if match:
                return dict(item.split("=", 1) for item in match[1].split())
        sys.exit(f"Keine Antwort auf '{command}': falsche Firmware oder ESP32 abgestürzt")

    phases, traffic = [], None
    try:
        if network:
            info = state("test netz", 20)
            if info["IP"] == "-":
                sys.exit("Keine WLAN-Verbindung: config.h und Empfang (2,4 GHz) prüfen")
            print(f"Verbunden, Empfang {info['RSSI']} dBm, Sendeleistung {int(info['TX']) / 4} dBm")
        if direct:
            password = secrets.token_hex(8)
            state(f"test ap {password}", 10)
            join(password)
            info = {"IP": "192.168.4.1"}
            print("PC ist direkt mit dem ESP32 verbunden")
        for name, commands, with_traffic, wanted in NETWORK if network else DIRECT if direct else LOCAL:
            print(f"Messe {name} ...", flush=True)
            for command in commands:
                state(command)
            if with_traffic and not traffic:
                traffic = Traffic(info["IP"])
            elif traffic and not with_traffic:
                traffic.stop()
                traffic = None
            time.sleep(3)
            before, start, failed = state(), time.time(), traffic.failed if traffic else 0
            captures = [dcc.capture(5000) for _ in range(ROUNDS)]
            after, seconds = state(), time.time() - start
            done = {key: int(after[key]) - int(before[key]) for key in before if key not in ("Grund", "TX", "IP", "RSSI")}
            done["Fehlversuche"] = traffic.failed - failed if traffic else 0
            print(f"  Sendeleistung {int(after['TX']) / 4} dBm, Empfang {after['RSSI']} dBm")
            phases.append((name, captures, done, seconds, wanted))
    finally:
        if traffic:
            traffic.stop()
        if direct:
            leave()
        port.write(b"test aus\naus\n"); port.flush(); time.sleep(0.5); port.close()

    # Erst nach allen Messungen auswerten, damit die Rechenlast sie nicht stört
    results, total = [], 0
    with ProcessPoolExecutor(4) as pool:
        jobs = [[pool.submit(evaluate, data) for data in captures] for _, captures, *_ in phases]
        for (name, _, done, seconds, wanted), futures in zip(phases, jobs):
            print(f"\n== {name}")
            failed = 0
            for future in futures:
                output, errors = future.result()
                print(output, end="")
                failed += len(errors)
            dcc.errors.clear()
            if done["Trennungen"]:
                print(f"          {done['Trennungen']} WLAN-Trennungen")
            if done["Fehlversuche"]:
                print(f"          {done['Fehlversuche']} Webanfragen ohne Antwort")
            for label in wanted:
                unit = " KiB" if label in ("Empfangen", "Gesendet") else ""
                dcc.check(done[label] > 0, f"{label}: {done[label]}{unit} in {seconds:.0f} s")
            failed += len(dcc.errors)
            results.append((name, failed))
            total += failed
    print("\nErgebnis: " + ", ".join(f"{name}: {n} Fehler" for name, n in results))
    return bool(total)


if __name__ == "__main__":
    sys.exit(main())
