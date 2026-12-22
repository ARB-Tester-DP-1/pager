#!/usr/bin/env python3
"""Pager-Simulator: verhält sich per MQTT wie ein echter Pager.

- abonniert pager/<id>/alarm (QoS 1, persistente Sitzung)
- erkennt doppelte msg_id
- zeigt die Nachricht an und „vibriert“ im Terminal
- quittiert automatisch nach N Sekunden oder per Enter (--manuell)
- sendet regelmäßig einen Status mit simuliertem Akku

Beispiele:
    python pager_sim.py                       # lokaler Broker, Pager p01, Quittung nach 3 s
    python pager_sim.py --manuell             # mit Enter quittieren
    python pager_sim.py --id p02 --keine-quittung
    python pager_sim.py --host pager.example.dyndns.org --port 8883 \\
        --user p01 --password ... --ca ca.crt  # gegen den echten Broker (TLS)
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import queue
import sys
import threading
import time

import paho.mqtt.client as mqtt

FW = "sim-0.5.0"
DISPLAY_BREITE, DISPLAY_ZEILEN = 21, 8   # OLED 128×64, Textgröße 1
TEXTZEILEN = DISPLAY_ZEILEN - 1          # Zeile 0 ist die Kopfzeile
HOCH, RUNTER = "▲", "▼"


def display_zeilen(text: str) -> list[str]:
    """Bildet umbrechen() aus firmware/src/display.cpp nach:
    21 Zeichen je Zeile, Umbruch an Leerzeichen, \\n = neue Zeile."""
    zeilen: list[str] = []
    for absatz in text.replace("\r", "").split("\n"):
        absatz = absatz.strip()
        while absatz:
            n = min(len(absatz), DISPLAY_BREITE)
            if n < len(absatz):
                leer = absatz.rfind(" ", 0, n + 1)
                if leer > 0:
                    n = leer
            zeilen.append(absatz[:n])
            absatz = absatz[n:].strip()
    return zeilen


# Wie firmware/include/toene.h (test_pager_sim.py vergleicht beide mit g++)
TOENE_EINSATZ = (2100, 2400, 2700, 2100, 2400, 2700, 2700)    # aufsteigend, zweimal
TOENE_FREITEXT = (2100, 2400, 2700, 2400, 2100, 2400, 2700)   # auf und ab
TON_SCHRITT_MS = 300
PERIODE_HOCH_MS, PERIODE_NORMAL_MS = 3000, 10000


def ton_zu_zeit(einsatz: bool, hoch: bool, t_ms: int) -> int:
    """Wie tonZuZeit() in firmware/include/toene.h: Frequenz in Hz oder 0."""
    i = (t_ms % (PERIODE_HOCH_MS if hoch else PERIODE_NORMAL_MS)) // TON_SCHRITT_MS
    if i >= 7:
        return 0
    return (TOENE_EINSATZ if einsatz else TOENE_FREITEXT)[i]


def ton_text(einsatz: bool, hoch: bool, lautlos: bool = False) -> str:
    if lautlos:
        return "🔇 lautlos (nur Vibration)"
    folge = "aufsteigend (Einsatz)" if einsatz else "auf und ab (Freitext)"
    return f"🔊 Tonfolge {folge}, 2100–2700 Hz, alle {3 if hoch else 10} s"


def kopf_aus(zeit_iso: str) -> str:
    """'2026-12-21T21:05:00+01:00' → '21:05 21.12.' (wie kopfAus() in der Firmware)."""
    t = zeit_iso or ""
    if len(t) < 16 or t[10] != "T":
        return "--:--"
    return f"{t[11:16]} {t[8:10]}.{t[5:7]}."


def display_seiten(text: str, zeit_iso: str = "", hoch: bool = False,
                   lautlos: bool = False) -> list[list[str]]:
    """Alle Seiten einer Meldung, je 8 Zeilen: Kopfzeile + 7 Textzeilen.
    Kopfzeile wie meldungZeichnen() in der Firmware: x = lautlos (Spalte 15), ! = hoch (17),
    ▲/▼ = weitere Seiten (19/20)."""
    zeilen = display_zeilen(text)
    anzahl = max(1, -(-len(zeilen) // TEXTZEILEN))
    seiten = []
    for s in range(anzahl):
        kopf = list(kopf_aus(zeit_iso).ljust(DISPLAY_BREITE))
        if lautlos:
            kopf[15] = "x"
        if hoch:
            kopf[17] = "!"
        if s > 0:
            kopf[19] = HOCH
        if s < anzahl - 1:
            kopf[20] = RUNTER
        seiten.append(["".join(kopf)] + zeilen[s * TEXTZEILEN:(s + 1) * TEXTZEILEN])
    return seiten


def display_kasten(text: str, zeit_iso: str = "", hoch: bool = False) -> str:
    """Display fürs Terminal, Seite für Seite. Die Kopfzeile ist mit ▓ eingerahmt (invertiert)."""
    rand = "+" + "-" * (DISPLAY_BREITE + 2) + "+"
    teile = []
    seiten = display_seiten(text, zeit_iso, hoch)
    for nr, seite in enumerate(seiten, 1):
        if len(seiten) > 1:
            teile.append(f"  Seite {nr}/{len(seiten)} (Taster 2 kurz = weiter)")
        teile.append(rand)
        teile.append(f"▓ {seite[0]} ▓")
        teile += [f"| {z.ljust(DISPLAY_BREITE)} |" for z in seite[1:]]
        teile.append(rand)
    return "\n".join(teile)


def jetzt() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


class Doppelerkennung:
    """Merkt sich die letzten n msg_ids, genau wie die Firmware (20)."""

    def __init__(self, n: int = 20):
        self.ids = collections.deque(maxlen=n)

    def schon_bekannt(self, msg_id: str) -> bool:
        if msg_id in self.ids:
            return True
        self.ids.append(msg_id)
        return False


def nachricht_pruefen(payload: bytes) -> dict | None:
    """Gibt das Nachrichtenobjekt zurück oder None, wenn es ungültig ist."""
    try:
        d = json.loads(payload)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict) or not d.get("msg_id"):
        return None
    d["msg_id"] = str(d["msg_id"])
    d["text"] = str(d.get("text", ""))
    d["prio"] = str(d.get("prio", "normal"))
    d["time"] = str(d.get("time", ""))
    return d


class Simulator:
    def __init__(self, args):
        self.args = args
        self.thema_alarm = f"pager/{args.id}/alarm"
        self.thema_ack = f"pager/{args.id}/ack"
        self.thema_status = f"pager/{args.id}/status"
        self.doppelt = Doppelerkennung()
        self.offen: "queue.Queue[dict]" = queue.Queue()
        self.akku = 100.0
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=args.id, clean_session=False)
        if args.user:
            self.c.username_pw_set(args.user, args.password or "")
        if args.ca:
            self.c.tls_set(ca_certs=args.ca)
        self.c.on_connect = self.on_connect
        self.c.on_disconnect = self.on_disconnect
        self.c.on_message = self.on_message
        self.c.reconnect_delay_set(1, 30)

    # ---------------- MQTT
    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"✖ Verbindung abgelehnt: {reason_code}")
            return
        client.subscribe(self.thema_alarm, qos=1)
        print(f"✔ verbunden mit {self.args.host}:{self.args.port}, höre auf {self.thema_alarm}")
        self.status_senden()

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        print(f"… Verbindung getrennt ({reason_code}), verbinde neu")

    def on_message(self, client, userdata, msg):
        n = nachricht_pruefen(msg.payload)
        if n is None:
            print("⚠ ungültige Nachricht verworfen:", msg.payload[:80])
            return
        if self.doppelt.schon_bekannt(n["msg_id"]):
            print(f"· {n['msg_id']} schon bekannt, ignoriert")
            return
        self.anzeigen(n)

    def anzeigen(self, n: dict) -> None:
        """Neue Meldung im Terminal zeigen und (je nach Einstellung) quittieren."""
        alarm = "!!! ALARM !!!" if n["prio"] == "hoch" else "Neue Nachricht"
        print("\n" + "=" * 48)
        print(f" 📳  {alarm}   [{n['msg_id']}]")
        print(display_kasten(n["text"], n.get("time", ""), n["prio"] == "hoch"))
        print("   " + ton_text(isinstance(n.get("einsatz"), dict), n["prio"] == "hoch", self.args.lautlos))
        print("=" * 48)
        if self.args.keine_quittung:
            return
        if self.args.manuell:
            self.offen.put(n)
            print("   Enter drücken zum Quittieren")
        else:
            threading.Timer(self.args.auto, self.quittieren, args=(n,)).start()

    def quittieren(self, n: dict) -> None:
        nutzlast = json.dumps({"msg_id": n["msg_id"], "via": "sim", "acked_at": jetzt()})
        self.c.publish(self.thema_ack, nutzlast, qos=1)
        print(f"   ✔ quittiert {n['msg_id']}")

    def status_senden(self) -> None:
        self.akku = max(0.0, self.akku - 0.5)
        status = {"battery_v": round(3.3 + 0.9 * self.akku / 100, 2), "battery_pct": int(self.akku),
                  "rssi": -85, "lte": False, "fw": FW}
        self.c.publish(self.thema_status, json.dumps(status), qos=0, retain=True)

    # ---------------- Ablauf
    def status_schleife(self) -> None:
        """Sendet den Status im eingestellten Abstand, unabhängig von der Tastatur."""
        while not self.ende.wait(self.args.status):
            if self.c.is_connected():
                self.status_senden()

    def run(self) -> None:
        self.ende = threading.Event()
        self.c.connect_async(self.args.host, self.args.port, keepalive=60)
        self.c.loop_start()
        threading.Thread(target=self.status_schleife, daemon=True).start()
        try:
            while True:
                if self.args.manuell:
                    if sys.stdin.readline() == "":
                        # keine Tastatur (z. B. im Hintergrund gestartet): automatisch quittieren
                        print("   Keine Tastatureingabe möglich – quittiere ab jetzt automatisch")
                        self.args.manuell = False
                        while not self.offen.empty():
                            self.quittieren(self.offen.get_nowait())
                        continue
                    try:
                        self.quittieren(self.offen.get_nowait())
                    except queue.Empty:
                        print("   (nichts zu quittieren)")
                else:
                    time.sleep(1)
        except KeyboardInterrupt:
            print("\nBeendet.")
        finally:
            self.ende.set()
            self.c.loop_stop()
            self.c.disconnect()


def argumente(argv=None):
    p = argparse.ArgumentParser(description="Pager-Simulator (MQTT)")
    p.add_argument("--id", default="p01", help="Pager-ID (Standard: p01)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--user")
    p.add_argument("--password")
    p.add_argument("--ca", help="CA-Zertifikat für TLS")
    p.add_argument("--auto", type=float, default=3.0, help="automatisch quittieren nach Sekunden")
    p.add_argument("--manuell", action="store_true", help="mit Enter quittieren")
    p.add_argument("--keine-quittung", action="store_true")
    p.add_argument("--lautlos", action="store_true", help="Piepser aus, nur Vibration")
    p.add_argument("--status", type=float, default=60.0, help="Status alle n Sekunden")
    p.add_argument("--fenster", action="store_true",
                   help="Pager als Fenster mit Display und Tastern (braucht tkinter)")
    p.add_argument("--ohne-ton", action="store_true", help="im Fenster nicht piepen (nur Windows piept)")
    return p.parse_args(argv)


if __name__ == "__main__":
    a = argumente()
    if a.fenster:
        from pager_fenster import fenster_starten
        fenster_starten(a)
    else:
        Simulator(a).run()
