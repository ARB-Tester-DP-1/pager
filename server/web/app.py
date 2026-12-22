#!/usr/bin/env python3
"""Pager-Website: Login, Nachrichten senden, Verlauf mit Quittungen, Geräteübersicht.

Start:
    python app.py create-user <name>      # Administrator anlegen (fragt nach Passwort)
    python app.py                          # Entwicklung: http://127.0.0.1:5000
    python app.py serve                    # Betrieb: Waitress, ein Prozess

Konfiguration über Umgebungsvariablen oder eine Datei .env im selben Ordner
(siehe .env.example).
"""
from __future__ import annotations

import collections
import datetime as dt
import functools
import getpass
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import traceback
import time
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

HIER = Path(__file__).resolve().parent
MAX_TEXT = 160
GERAET_ID = re.compile(r"[a-z0-9_-]{1,16}")       # wird Teil des MQTT-Themas, also kein / + #
BENUTZERNAME = re.compile(r"[A-Za-z0-9._-]{2,32}")
MAX_BEZEICHNUNG = 40
MIN_PASSWORT = 10
STATUS_INTERVALL_MIN = 30                          # so oft meldet sich der Pager
OFFLINE_NACH_MIN = 2 * STATUS_INTERVALL_MIN + 5    # zwei verpasste Meldungen = offline
AKKU_WARNUNG_PCT = 20
MAX_FEHLVERSUCHE = 5                               # danach Anmeldung gesperrt …
MAX_FEHL_ADRESSE = 20       # … und je Adresse über alle Namen (wechselnde Fantasienamen, G1)
SPERRE_S = 15 * 60                                 # … für 15 Minuten
SITZUNG_S = 12 * 3600       # Anmeldung gilt höchstens 12 h
MAX_ANFRAGE = 64 * 1024     # Byte je Anfrage; Formulare sind viel kleiner
UNSICHERE_SCHLUESSEL = {"bitte-aendern", "change-me", "changeme", "geheim", "secret", "hier-den-erzeugten-schlüssel-eintragen"}
# Zustand einer Meldung: wartet (in die MQTT-Warteschlange gegeben, Broker hat noch nicht
# bestätigt), gesendet (Broker hat PUBACK geschickt), fehler (gar nicht gesendet)
ZUSTAENDE = ("wartet", "gesendet", "fehler")

SCHEMA = """
CREATE TABLE IF NOT EXISTS benutzer (
    id        INTEGER PRIMARY KEY,
    name      TEXT UNIQUE NOT NULL,
    pw_hash   TEXT NOT NULL,
    admin     INTEGER NOT NULL DEFAULT 0     -- darf Benutzer verwalten
);
CREATE TABLE IF NOT EXISTS sitzungen (           -- eine Zeile je angemeldetem Browser
    token     TEXT PRIMARY KEY,                  -- steht im (signierten) Cookie
    name      TEXT NOT NULL,
    erstellt  REAL NOT NULL                      -- time.time()
);
CREATE TABLE IF NOT EXISTS geraete (
    id          TEXT PRIMARY KEY,          -- z. B. p01
    bezeichnung TEXT NOT NULL DEFAULT '',
    status_json TEXT,
    zuletzt     TEXT
);
CREATE TABLE IF NOT EXISTS nachrichten (
    msg_id      TEXT PRIMARY KEY,
    geraet      TEXT NOT NULL REFERENCES geraete(id),
    prio        TEXT NOT NULL,
    text        TEXT NOT NULL,
    absender    TEXT NOT NULL,
    gesendet    TEXT NOT NULL,
    quittiert   TEXT,
    via         TEXT,
    einsatz_json TEXT,                     -- nur bei geordneten Einsatzmeldungen
    zustand     TEXT NOT NULL DEFAULT 'gesendet'   -- wartet | gesendet | fehler
);
"""

# Felder einer geordneten Einsatzmeldung, in der Reihenfolge der Zeilen auf dem Pager
EINSATZ_FELDER = [
    ("gruppe", "Gruppe", "Gemeinde Musterstadt"),
    ("stufe", "Stufe / Stichwort", "B2 Brand 2 Zimmerbrand"),
    ("ort", "Ort", "Musterstraße 1"),
    ("beschreibung", "Beschreibung", "Mehrfamilienhaus"),
    ("zusatz", "Zusatz", "keine Personen in Gefahr"),
]


# --------------------------------------------------------------------------- Konfiguration
def lade_env(pfad: Path) -> None:
    """Sehr einfacher .env-Leser: KEY=WERT je Zeile, # für Kommentare."""
    if not pfad.exists():
        return
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        k, v = zeile.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def jetzt() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- Datenbank
def db_verbinden(pfad: str) -> sqlite3.Connection:
    con = sqlite3.connect(pfad, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def db_anlegen(pfad: str, geraete: list[str]) -> None:
    with db_verbinden(pfad) as con:
        con.executescript(SCHEMA)
        # ältere Datenbanken nachrüsten
        spalten = {z["name"] for z in con.execute("PRAGMA table_info(nachrichten)")}
        if "einsatz_json" not in spalten:
            con.execute("ALTER TABLE nachrichten ADD COLUMN einsatz_json TEXT")
        if "zustand" not in spalten:
            con.execute("ALTER TABLE nachrichten ADD COLUMN zustand TEXT NOT NULL DEFAULT 'gesendet'")
        spalten = {z["name"] for z in con.execute("PRAGMA table_info(benutzer)")}
        if "admin" not in spalten:
            con.execute("ALTER TABLE benutzer ADD COLUMN admin INTEGER NOT NULL DEFAULT 0")
            con.execute("UPDATE benutzer SET admin = 1")   # bisherige Benutzer behalten ihre Rechte
        # Namen ohne Rücksicht auf Groß-/Kleinschreibung eindeutig (G5): der Fehlversuchszähler
        # rechnet mit kleingeschriebenen Namen, „Anna“ dürfte sonst die Sperre von „anna“ lösen
        try:
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS benutzer_name_klein ON benutzer(lower(name))")
        except sqlite3.IntegrityError:
            print("WARNUNG: Benutzernamen unterscheiden sich nur in der Schreibweise. Bitte einen "
                  "davon löschen, dann wird der Name eindeutig gemacht.", file=sys.stderr)
        for gid in geraete:
            con.execute("INSERT OR IGNORE INTO geraete(id) VALUES (?)", (gid,))


DISPLAY_BREITE = 21
MAX_DISPLAY_ZEILEN = 32     # = MAX_ZEILEN in firmware/src/display.cpp; mehr Zeilen zeigt der Pager nicht


def display_zeilen(text: str) -> list[str]:
    """Wie umbrechen() in firmware/src/display.cpp (und Vorschau/Simulator): 21 Zeichen je Zeile,
    Umbruch an Leerzeichen, \\n = neue Zeile, leere Absätze ergeben keine Zeile."""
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


def text_normalisieren(text: str) -> str:
    """Zeilenumbrüche vereinheitlichen (Browser schicken \\r\\n), Leerzeilen und Ränder entfernen."""
    zeilen = [z.strip() for z in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(z for z in zeilen if z)


def einsatz_text(einsatz: dict) -> str:
    """Baut aus den Feldern den Text für den Pager, eine Zeile je Feld, wie bei echten Meldungen."""
    zeilen = []
    for schluessel, _, _ in EINSATZ_FELDER:
        wert = " ".join(str(einsatz.get(schluessel, "")).split())
        if not wert:
            continue
        zeilen.append(wert + ":" if schluessel == "gruppe" and not wert.endswith(":") else wert)
    return "\n".join(zeilen)


def meldung_anlegen(pfad: str, geraet: str, prio: str, text: str, absender: str,
                    einsatz: dict | None = None) -> tuple[str, str]:
    """Vergibt die msg_id und speichert die Meldung mit Zustand „wartet“, BEVOR gesendet wird.

    msg_id = Datum + laufende Nummer des Tages, z. B. 20261221-0003. Vergabe und INSERT
    laufen in einer Schreibtransaktion (BEGIN IMMEDIATE), damit gleichzeitige Anfragen
    nie dieselbe Nummer bekommen. Gezählt wird ab der höchsten vergebenen Nummer, nicht
    mit COUNT, damit gelöschte Zeilen keine Nummer doppelt freigeben.
    """
    tag = dt.date.today().strftime("%Y%m%d")
    zeit = jetzt()
    con = db_verbinden(pfad)
    con.isolation_level = None          # Transaktion selbst steuern
    try:
        con.execute("BEGIN IMMEDIATE")
        hoechste = con.execute(
            "SELECT MAX(CAST(substr(msg_id, 10) AS INTEGER)) FROM nachrichten WHERE msg_id LIKE ?",
            (tag + "-%",)).fetchone()[0] or 0
        msg_id = f"{tag}-{hoechste + 1:04d}"
        con.execute(
            "INSERT INTO nachrichten(msg_id, geraet, prio, text, absender, gesendet, einsatz_json, zustand) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'wartet')",
            (msg_id, geraet, prio, text, absender, zeit,
             json.dumps(einsatz, ensure_ascii=False) if einsatz else None))
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    return msg_id, zeit


def nutzlast(msg_id: str, zeit: str, prio: str, text: str, einsatz: dict | None) -> str:
    daten = {"msg_id": msg_id, "time": zeit, "prio": prio, "text": text}
    if einsatz:
        daten["einsatz"] = einsatz
    return json.dumps(daten, ensure_ascii=False)


# Zeitabgleich vor dem Nachsenden (H2): Der Pi hat keine Uhrenbatterie. Ohne Abgleich kann ein
# Stunden alter Alarm „frisch“ aussehen. systemd-timesyncd legt die Datei an, sobald die Uhr
# gestellt ist. Gibt es den Ordner nicht (kein timesyncd, z. B. Windows), entfällt die Prüfung;
# PAGER_ZEITABGLEICH=aus schaltet sie ab.
ZEITABGLEICH_ORDNER = Path("/run/systemd/timesync")
ZEITABGLEICH_WARTEN_S = 120
ZUKUNFT_TOLERANZ_S = 120  # so weit darf eine Meldung „in der Zukunft“ liegen (Uhr leicht verstellt)
NACHSENDEN_MAX_S = 600   # „wartet“-Meldungen nach einem Neustart nur so lange erneut senden


def letzte_rowid(pfad: str) -> int:
    with db_verbinden(pfad) as con:
        return con.execute("SELECT COALESCE(MAX(rowid), 0) FROM nachrichten").fetchone()[0]


def wartende_uebernehmen(pfad: str, bis_rowid: int,
                         max_alter_s: int = NACHSENDEN_MAX_S) -> list[sqlite3.Row]:
    """Nach einem Neustart: paho hielt „wartet“-Meldungen nur im Speicher, sie sind weg.

    Betrachtet nur Meldungen, die VOR dem Start dieses Prozesses angelegt wurden (rowid bis
    bis_rowid; neuere sendet die laufende Website selbst) und die noch nicht quittiert sind (dann kam sie ja an).
    Ältere als max_alter_s werden „fehler“ (nicht gesendet), jüngere zurückgegeben, um sie mit
    derselben msg_id erneut zu senden. Doppelt ankommende erkennt der Pager an der msg_id.
    Zeiten werden als Zeitpunkte verglichen, nicht als Text, damit die Zeitumstellung nicht stört."""
    jetzt_ = dt.datetime.now(dt.timezone.utc)
    nachsenden, zu_alt = [], []
    with db_verbinden(pfad) as con:
        for z in con.execute("SELECT * FROM nachrichten WHERE zustand = 'wartet' AND rowid <= ? "
                             "ORDER BY msg_id", (bis_rowid,)):
            try:
                angelegt = dt.datetime.fromisoformat(z["gesendet"])
                if angelegt.tzinfo is None:
                    angelegt = angelegt.astimezone()          # alte Einträge ohne Zeitzone: Ortszeit
            except (TypeError, ValueError):
                zu_alt.append(z["msg_id"])
                continue
            if z["quittiert"]:
                con.execute("UPDATE nachrichten SET zustand = 'gesendet' WHERE msg_id = ?", (z["msg_id"],))
            elif not -ZUKUNFT_TOLERANZ_S <= (jetzt_ - angelegt).total_seconds() <= max_alter_s:
                # zu alt, oder deutlich „aus der Zukunft“: dann stimmte die Uhr nicht (Pi ohne
                # Uhrenbatterie nach Stromausfall), und das Alter ist unbekannt
                zu_alt.append(z["msg_id"])
            else:
                nachsenden.append(z)
        con.executemany("UPDATE nachrichten SET zustand = 'fehler' WHERE msg_id = ?", [(m,) for m in zu_alt])
    return nachsenden


def zustand_setzen(pfad: str, msg_id: str, zustand: str) -> None:
    assert zustand in ZUSTAENDE
    with db_verbinden(pfad) as con:
        con.execute("UPDATE nachrichten SET zustand = ? WHERE msg_id = ?", (zustand, msg_id))


def zustellung_bestaetigt(pfad: str, msg_id: str) -> None:
    """Der Broker hat die Meldung angenommen (PUBACK bei QoS 1)."""
    with db_verbinden(pfad) as con:
        con.execute("UPDATE nachrichten SET zustand = 'gesendet' WHERE msg_id = ? AND zustand = 'wartet'",
                    (msg_id,))


def passwort_pruefen(passwort: str) -> None:
    if len(passwort) < MIN_PASSWORT:
        raise ValueError(f"Passwort muss mindestens {MIN_PASSWORT} Zeichen haben")


def benutzer_anlegen(pfad: str, name: str, passwort: str, admin: bool = False) -> None:
    """Legt einen Benutzer an. Der erste Benutzer überhaupt wird immer Administrator."""
    if not BENUTZERNAME.fullmatch(name):
        raise ValueError("Name: 2–32 Zeichen, nur Buchstaben, Ziffern, . _ -")
    passwort_pruefen(passwort)
    db_anlegen(pfad, [])
    with db_verbinden(pfad) as con:
        if con.execute("SELECT 1 FROM benutzer WHERE lower(name) = lower(?)", (name,)).fetchone():
            raise ValueError(f"Den Namen {name} gibt es schon (Groß-/Kleinschreibung zählt nicht)")
        erster = con.execute("SELECT COUNT(*) FROM benutzer WHERE admin = 1").fetchone()[0] == 0
        con.execute("INSERT INTO benutzer(name, pw_hash, admin) VALUES (?, ?, ?)",
                    (name, generate_password_hash(passwort), 1 if (admin or erster) else 0))


class _Schreibtransaktion:
    """BEGIN IMMEDIATE: Prüfen und Ändern laufen ohne andere Schreiber dazwischen."""

    def __init__(self, pfad: str):
        self.con = db_verbinden(pfad)
        self.con.isolation_level = None

    def __enter__(self) -> sqlite3.Connection:
        self.con.execute("BEGIN IMMEDIATE")
        return self.con

    def __exit__(self, typ, *_):
        self.con.execute("ROLLBACK" if typ else "COMMIT")
        self.con.close()


def admin_setzen(pfad: str, name: str, admin: bool) -> None:
    with _Schreibtransaktion(pfad) as con:
        if not admin:
            andere = con.execute("SELECT COUNT(*) FROM benutzer WHERE admin = 1 AND name <> ?",
                                 (name,)).fetchone()[0]
            if andere == 0:
                raise ValueError("Mindestens ein Administrator muss bleiben")
        if not con.execute("UPDATE benutzer SET admin = ? WHERE name = ?", (1 if admin else 0, name)).rowcount:
            raise ValueError("Unbekannter Benutzer")


def benutzer_entfernen(pfad: str, name: str, ausfuehrender: str) -> None:
    """Löscht einen Benutzer samt seinen Sitzungen. Der letzte Administrator bleibt."""
    if name == ausfuehrender:
        raise ValueError("Den eigenen Zugang kann man nicht löschen")
    with _Schreibtransaktion(pfad) as con:
        zeile = con.execute("SELECT admin FROM benutzer WHERE name = ?", (name,)).fetchone()
        if not zeile:
            raise ValueError("Unbekannter Benutzer")
        if zeile["admin"] and con.execute("SELECT COUNT(*) FROM benutzer WHERE admin = 1 AND name <> ?",
                                          (name,)).fetchone()[0] == 0:
            raise ValueError("Mindestens ein Administrator muss bleiben")
        con.execute("DELETE FROM benutzer WHERE name = ?", (name,))
        con.execute("DELETE FROM sitzungen WHERE name = ?", (name,))


@functools.lru_cache(maxsize=1)
def ersatz_hash() -> str:
    """Fester Hash für unbekannte Namen, damit die Prüfung gleich lange dauert."""
    return generate_password_hash(secrets.token_hex(16))


def sichere_weiterleitung(ziel: str | None) -> str:
    """Nur eigene Pfade. Browser entfernen Tab/CR/LF und lesen \\ wie /, daher nur eine feste
    Zeichenauswahl erlauben; „//“ am Anfang wäre ein fremder Host."""
    if ziel and re.fullmatch(r"/(?![/\\])[A-Za-z0-9/_.~?&=%+-]*", ziel):
        return ziel
    return "/"


def geraet_anlegen(pfad: str, gid: str, bezeichnung: str = "") -> None:
    if not GERAET_ID.fullmatch(gid):
        raise ValueError("Geräte-ID: 1–16 Zeichen, nur a–z, 0–9, _ und -")
    if len(bezeichnung) > MAX_BEZEICHNUNG:
        raise ValueError(f"Bezeichnung höchstens {MAX_BEZEICHNUNG} Zeichen")
    with db_verbinden(pfad) as con:
        con.execute("INSERT INTO geraete(id, bezeichnung) VALUES (?, ?)", (gid, bezeichnung))


def alter_minuten(zeitpunkt: str | None, jetzt_: dt.datetime | None = None) -> float | None:
    """Minuten seit einem ISO-Zeitstempel, None bei fehlendem oder kaputtem Wert."""
    if not zeitpunkt:
        return None
    try:
        t = dt.datetime.fromisoformat(zeitpunkt)
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.astimezone()
    jetzt_ = jetzt_ or dt.datetime.now().astimezone()
    return max((jetzt_ - t).total_seconds() / 60, 0.0)


def datum_text(zeitpunkt: str | None, mit_jahr: bool = True) -> str:
    """'2026-12-21T21:05:00+01:00' → '21.12.2026, 21:05 Uhr'."""
    if not zeitpunkt:
        return "–"
    try:
        t = dt.datetime.fromisoformat(zeitpunkt)
    except ValueError:
        return zeitpunkt
    return t.strftime("%d.%m.%Y, %H:%M Uhr" if mit_jahr else "%d.%m., %H:%M Uhr")


def dauer_text(von: str | None, bis: str | None) -> str:
    """Zeit zwischen Senden und Quittung, z. B. '0:42 min' oder '12 min'."""
    try:
        sek = (dt.datetime.fromisoformat(bis) - dt.datetime.fromisoformat(von)).total_seconds()
    except (TypeError, ValueError):
        return ""
    if sek < 0:
        return ""
    if sek < 600:
        return f"{int(sek // 60)}:{int(sek % 60):02d} min"
    if sek < 7200:
        return f"{int(sek // 60)} min"
    return f"{sek / 3600:.1f} h".replace(".", ",")


def alter_text(minuten: float | None) -> str:
    if minuten is None:
        return "nie"
    if minuten < 1:
        return "gerade eben"
    if minuten < 60:
        return f"vor {int(minuten)} min"
    if minuten < 48 * 60:
        return f"vor {int(minuten // 60)} h"
    return f"vor {int(minuten // 1440)} Tagen"


# --------------------------------------------------------------------------- MQTT
MAX_WARTESCHLANGE = 1000    # so viele Schreibaufträge dürfen auf die Datenbank warten
MAX_WIEDERHOLUNGEN = 20     # bei gesperrter Datenbank: 0,2 s, 0,4 s, … bis 30 s, zusammen gut 8 min


def _wartezeit(versuch: int) -> float:
    return min(2 ** versuch * 0.2, 30)


def uhr_abgeglichen(warten_s: float | None = None) -> bool:
    """True, wenn die Uhr abgeglichen ist oder sich das nicht prüfen lässt. Wartet bis zu
    warten_s Sekunden auf den Abgleich (nur beim ersten Aufruf, danach ist das Ergebnis fest)."""
    if os.getenv("PAGER_ZEITABGLEICH", "auto").lower() == "aus" or not ZEITABGLEICH_ORDNER.is_dir():
        return True
    frist = time.monotonic() + (ZEITABGLEICH_WARTEN_S if warten_s is None else warten_s)
    while True:
        if (ZEITABGLEICH_ORDNER / "synchronized").exists():
            return True
        if time.monotonic() >= frist:
            return False
        time.sleep(min(1.0, max(0.05, frist - time.monotonic())))


class MqttBruecke:
    """Verbindet die Website mit dem Broker.

    Sendet Nachrichten auf pager/<id>/alarm und hört auf Quittungen und Status.
    Für Tests kann statt dieser Klasse ein Objekt mit publish() übergeben werden.
    """

    def __init__(self, db_pfad: str):
        import paho.mqtt.client as mqtt

        self.db_pfad = db_pfad
        self.verbunden = threading.Event()
        self.abonniert = threading.Event()   # Broker hat das Abo bestätigt (SUBACK)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=os.getenv("MQTT_CLIENT_ID", "web"),
                                  clean_session=False,
                                  # Eingehende Quittungen erst bestätigen, wenn sie gespeichert sind
                                  # (H1): sonst löscht der Broker sie, während sie nur im Speicher
                                  # warten, und ein Neustart verliert sie
                                  manual_ack=True)
        user = os.getenv("MQTT_USER")
        if user:
            self.client.username_pw_set(user, os.getenv("MQTT_PASSWORD", ""))
        ca = os.getenv("MQTT_CA")
        if ca:
            self.client.tls_set(ca_certs=ca)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = lambda *a: self.verbunden.clear()
        self.client.on_message = self._on_message
        self.client.on_subscribe = lambda *a: self.abonniert.set()
        self.client.on_publish = self._on_publish
        # Zweite Sicherung: eine Ausnahme in einem Rückruf beendet sonst den paho-Thread,
        # „verbunden“ bliebe gesetzt und neue Meldungen hingen für immer auf „wartet“.
        self.client.suppress_exceptions = True
        self.client.reconnect_delay_set(1, 60)
        self._mids: dict[int, str] = {}        # MQTT-Paket-ID → msg_id, bis der Broker bestätigt
        self._frueh: dict[int, float] = {}     # PUBACKs, die vor dem Eintrag in _mids ankamen
        self._lock = threading.Lock()          # nur für _mids/_frueh, NIE während client.publish()
        self._erstes_verbinden = True
        self._ws: collections.deque = collections.deque()   # wartende Schreibaufträge
        self._ws_lock = threading.Lock()
        self._arbeiter: threading.Thread | None = None
        self._bis_rowid = letzte_rowid(db_pfad)          # nur Meldungen von vor dem Start nachsenden

    def start(self) -> None:
        host = os.getenv("MQTT_HOST", "127.0.0.1")
        port = int(os.getenv("MQTT_PORT", "1883"))
        self.client.connect_async(host, port, keepalive=60)
        self.client.loop_start()

    def stoppen(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print("MQTT abgelehnt:", reason_code, file=sys.stderr)
            return
        self.abonniert.clear()
        client.subscribe([("pager/+/ack", 1), ("pager/+/status", 0)])
        self.verbunden.set()
        if self._erstes_verbinden:
            # Nur nach dem Start des Prozesses. Bei späterem Neuverbinden sendet paho seine
            # Warteschlange selbst nach; ein zweites Senden wäre überflüssig.
            self._erstes_verbinden = False
            threading.Thread(target=self._nachsenden, daemon=True).start()

    def _nachsenden(self) -> None:
        """Läuft einmal nach dem Start in einem eigenen Thread. Ist die Datenbank gesperrt,
        wird die Auswahl wiederholt (sonst blieben Meldungen für immer auf „wartet“)."""
        for versuch in range(MAX_WIEDERHOLUNGEN + 1):
            try:
                auswahl = wartende_uebernehmen(self.db_pfad, self._bis_rowid)
                break
            except sqlite3.OperationalError:
                print(f"Nachsenden: Datenbank gesperrt (Versuch {versuch + 1})", file=sys.stderr)
                time.sleep(_wartezeit(versuch))
        else:
            print("Nachsenden aufgegeben: Datenbank dauerhaft gesperrt", file=sys.stderr)
            return
        if auswahl and not uhr_abgeglichen():                 # einmal prüfen, bis 2 min warten
            # Alter unbekannt: lieber nicht senden als einen alten Alarm als neu ausgeben
            print("Uhr nicht abgeglichen: wartende Meldungen werden nicht nachgesendet", file=sys.stderr)
            for z in auswahl:
                zustand_setzen(self.db_pfad, z["msg_id"], "fehler")
            return
        for z in auswahl:
            einsatz = json.loads(z["einsatz_json"]) if z["einsatz_json"] else None
            print(f"Sende {z['msg_id']} nach Neustart erneut", file=sys.stderr)
            self.publish(f"pager/{z['geraet']}/alarm",
                         nutzlast(z["msg_id"], z["gesendet"], z["prio"], z["text"], einsatz),
                         qos=1, msg_id=z["msg_id"], warten_s=0)

    def bereit(self) -> bool:
        """Verbunden UND der paho-Thread läuft noch."""
        thread = getattr(self.client, "_thread", None)
        return self.verbunden.is_set() and thread is not None and thread.is_alive()

    def _on_message(self, client, userdata, msg):
        # retain: der Broker liefert den zuletzt gespeicherten Status beim Abonnieren erneut;
        # das ist keine neue Meldung des Pagers
        # Empfangszeit jetzt festhalten: eine Wiederholung später speichert sonst eine falsche Zeit
        self._schreiben(("eingang", msg.topic, bytes(msg.payload), bool(msg.retain), jetzt(),
                         getattr(msg, "mid", 0), getattr(msg, "qos", 0)))

    # ---------------- Schreiben in die Datenbank, der Reihe nach
    # Normalfall: sofort schreiben. Ist die Datenbank gesperrt, kommt der Auftrag in EINE begrenzte
    # Warteschlange, die EIN Arbeiter-Thread der Reihe nach abarbeitet. Solange dort etwas wartet,
    # stellen sich neue Aufträge hinten an: so überschreibt nie ein alter Status einen neueren.
    def _schreiben(self, auftrag: tuple) -> None:
        with self._ws_lock:
            if self._ws:
                self._einreihen(auftrag)
                return
        try:
            self._ausfuehren(auftrag)
        except sqlite3.OperationalError:
            print(f"Datenbank nicht verfügbar, {auftrag[0]} wird wiederholt", file=sys.stderr)
            with self._ws_lock:
                self._einreihen(auftrag)

    @staticmethod
    def _ist_status(auftrag: tuple) -> bool:
        return auftrag[0] == "eingang" and auftrag[1].endswith("/status")

    def _einreihen(self, auftrag: tuple) -> None:            # nur mit self._ws_lock aufrufen
        # Je Pager zählt nur der neueste Status: einen wartenden älteren ersetzen (nicht den
        # vordersten, an dem der Arbeiter gerade sein kann)
        if self._ist_status(auftrag):
            for eintrag in list(self._ws)[1:]:
                if self._ist_status(eintrag[0]) and eintrag[0][1] == auftrag[1]:
                    eintrag[0], eintrag[1] = auftrag, 0
                    return
        if len(self._ws) >= MAX_WARTESCHLANGE:
            # Platz schaffen: lieber einen alten Status opfern als eine Quittung
            alt = next((e for e in list(self._ws)[1:] if self._ist_status(e[0])), None)
            if alt is not None and not self._ist_status(auftrag):
                self._ws.remove(alt)
            else:
                # nicht bestätigt: eine Quittung liefert der Broker beim nächsten Verbinden erneut
                print(f"Warteschlange voll, {auftrag[:2]} zurückgestellt", file=sys.stderr)
                return
        self._ws.append([auftrag, 0])
        if self._arbeiter is None:
            self._arbeiter = threading.Thread(target=self._abarbeiten, name="db-schreiber", daemon=True)
            self._arbeiter.start()

    def _ausfuehren(self, auftrag: tuple) -> None:
        """Wirft sqlite3.OperationalError zum Wiederholen; andere Fehler (kaputte Daten) werden
        protokolliert und verworfen, damit sie den MQTT-Thread nie beenden."""
        try:
            if auftrag[0] == "eingang":
                _, topic, payload, retained, empfangen, _mid, _qos = auftrag
                verarbeite_eingang(self.db_pfad, topic, payload, retained=retained, zeit=empfangen)
            else:
                zustellung_bestaetigt(self.db_pfad, auftrag[1])
        except sqlite3.OperationalError:
            raise
        except Exception:                                       # noqa: BLE001
            # kaputte Daten: verwerfen UND beim Broker bestätigen, sonst kämen sie immer wieder
            print(f"Fehler beim Verarbeiten von {auftrag[:2]!r}:", file=sys.stderr)
            traceback.print_exc()
        self._broker_bestaetigen(auftrag)

    def _broker_bestaetigen(self, auftrag: tuple) -> None:
        """PUBACK für eine eingegangene QoS-1-Nachricht, erst nachdem sie gespeichert (oder als
        kaputt verworfen) ist. Thread-sicher: paho reiht das Paket unter eigener Sperre ein."""
        if auftrag[0] != "eingang" or not auftrag[6]:
            return
        try:
            self.client.ack(auftrag[5], auftrag[6])
        except Exception:                                       # noqa: BLE001
            traceback.print_exc()

    def _abarbeiten(self) -> None:
        while True:
            with self._ws_lock:
                if not self._ws:
                    self._arbeiter = None
                    return
                eintrag = self._ws[0]
            try:
                self._ausfuehren(eintrag[0])
            except sqlite3.OperationalError:
                eintrag[1] += 1
                if eintrag[1] > MAX_WIEDERHOLUNGEN:
                    print(f"{eintrag[0][:2]!r} nach {MAX_WIEDERHOLUNGEN} Versuchen aufgegeben", file=sys.stderr)
                else:
                    time.sleep(_wartezeit(eintrag[1] - 1))
                    continue
            with self._ws_lock:
                self._ws.popleft()

    def _on_publish(self, client, userdata, mid, reason_code=None, properties=None):
        # Läuft im paho-Thread, während paho seine eigene Sperre (_out_message_mutex) hält.
        with self._lock:
            msg_id = self._mids.pop(mid, None)
            if msg_id is None:
                # PUBACK kam vor dem Eintrag in publish() an; merken, publish() bestätigt dann
                self._frueh[mid] = time.monotonic()
        if msg_id:
            self._bestaetigen(msg_id)

    def _bestaetigen(self, msg_id: str) -> None:
        """PUBACK speichern; bei gesperrter Datenbank über die Warteschlange wiederholen,
        sonst bliebe die Meldung für immer auf „wartet“."""
        self._schreiben(("bestaetigt", msg_id))

    def publish(self, topic: str, payload: str, qos: int = 1, msg_id: str | None = None,
                warten_s: float = 1.0) -> str:
        """Gibt zurück: „bestaetigt“ (Broker hat innerhalb von warten_s mit PUBACK bestätigt),
        „unterwegs“ (übergeben, Bestätigung steht noch aus), „warteschlange“ (keine Verbindung,
        paho sendet nach dem Neuverbinden selbst nach, solange die Website läuft) oder „fehler“."""
        import paho.mqtt.client as mqtt
        # client.publish() OHNE eigene Sperre aufrufen: paho nimmt darin _out_message_mutex,
        # und der paho-Thread hält genau diese Sperre, während er _on_publish() aufruft, das
        # auf self._lock wartet. Mit beiden Sperren gleichzeitig hängen sonst beide Threads.
        info = self.client.publish(topic, payload, qos=qos)
        frueh = False
        with self._lock:
            grenze = time.monotonic() - 60
            for mid in [m for m, t in self._frueh.items() if t < grenze]:
                del self._frueh[mid]        # alte Einträge ohne msg_id (z. B. QoS 0) verwerfen
            frueh = self._frueh.pop(info.mid, None) is not None
            if msg_id and not frueh and info.rc in (mqtt.MQTT_ERR_SUCCESS, mqtt.MQTT_ERR_NO_CONN):
                self._mids[info.mid] = msg_id
        if msg_id and frueh:
            self._bestaetigen(msg_id)
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            if qos > 0 and warten_s > 0:
                try:
                    info.wait_for_publish(warten_s)     # bei QoS 1: bis zum PUBACK
                except (RuntimeError, ValueError):
                    pass
            return "bestaetigt" if info.is_published() and qos > 0 else "unterwegs"
        if info.rc == mqtt.MQTT_ERR_NO_CONN:
            return "warteschlange"
        return "fehler"


MAX_EINGANG = 2048                                  # Byte; der Pager sendet höchstens ~160
MSG_ID = re.compile(r"\d{8}-\d{4,6}")
KURZTEXT = re.compile(r"[A-Za-z0-9._+:-]{1,40}")    # via, fw, acked_at: nur unkritische Zeichen
STATUS_FELDER = {"battery_v": "zahl", "battery_pct": "zahl", "rssi": "zahl", "lte": "bool", "fw": "text"}


def _status_bereinigen(daten: dict) -> dict:
    """Nur bekannte Felder mit passendem Typ übernehmen; alles andere verwerfen."""
    sauber = {}
    for feld, art in STATUS_FELDER.items():
        wert = daten.get(feld)
        if art == "zahl" and isinstance(wert, (int, float)) and not isinstance(wert, bool) \
                and -1e6 < wert < 1e6:
            sauber[feld] = wert
        elif art == "bool" and isinstance(wert, bool):
            sauber[feld] = wert
        elif art == "text" and isinstance(wert, str) and KURZTEXT.fullmatch(wert):
            sauber[feld] = wert
    return sauber


def verarbeite_eingang(db_pfad: str, topic: str, payload: bytes, retained: bool = False,
                       zeit: str | None = None) -> None:
    """Quittung oder Status eines Pagers in die Datenbank schreiben."""
    teile = topic.split("/")
    if len(teile) != 3 or teile[0] != "pager":
        return
    geraet, art = teile[1], teile[2]
    if not GERAET_ID.fullmatch(geraet) or art not in ("ack", "status"):
        return
    if len(payload) > MAX_EINGANG:
        print(f"Zu große Nachricht auf {topic} ({len(payload)} Byte) verworfen", file=sys.stderr)
        return
    try:
        daten = json.loads(payload)
        if not isinstance(daten, dict):
            raise ValueError("kein Objekt")
    except (ValueError, TypeError, RecursionError):
        print(f"Ungültige Daten auf {topic}", file=sys.stderr)
        return
    if art == "ack":
        msg_id = daten.get("msg_id")
        if not isinstance(msg_id, str) or not MSG_ID.fullmatch(msg_id):
            print(f"Quittung mit ungültiger msg_id auf {topic} verworfen", file=sys.stderr)
            return
        via = daten.get("via")
        via = via if isinstance(via, str) and KURZTEXT.fullmatch(via) else "?"
        empfangen = zeit or jetzt()
        quittiert = daten.get("acked_at")
        quittiert = quittiert if isinstance(quittiert, str) and KURZTEXT.fullmatch(quittiert) else empfangen
    else:
        daten = _status_bereinigen(daten)
    with db_verbinden(db_pfad) as con:
        con.execute("INSERT OR IGNORE INTO geraete(id) VALUES (?)", (geraet,))
        if art == "ack":
            con.execute(
                "UPDATE nachrichten SET quittiert = ?, via = ? "
                "WHERE msg_id = ? AND geraet = ? AND quittiert IS NULL",
                (quittiert, via, msg_id, geraet))
        elif art == "status" and retained:
            # gespeicherter Status: Werte übernehmen, „zuletzt gesehen“ aber nicht verändern
            con.execute("UPDATE geraete SET status_json = ? WHERE id = ?", (json.dumps(daten), geraet))
        elif art == "status":
            con.execute("UPDATE geraete SET status_json = ?, zuletzt = ? WHERE id = ?",
                        (json.dumps(daten), zeit or jetzt(), geraet))


def broker_bereit(bruecke) -> bool:
    if hasattr(bruecke, "bereit"):
        return bruecke.bereit()
    verbunden = getattr(bruecke, "verbunden", None)
    return verbunden.is_set() if verbunden is not None else True


# --------------------------------------------------------------------------- Flask
def create_app(test_config: dict | None = None, mqtt=None) -> Flask:
    lade_env(HIER / ".env")
    schluessel = os.getenv("SECRET_KEY", "")
    if schluessel and (schluessel.lower() in UNSICHERE_SCHLUESSEL or len(schluessel) < 32):
        raise SystemExit(
            "SECRET_KEY in .env ist unsicher (Beispielwert oder kürzer als 32 Zeichen).\n"
            "Neuen Schlüssel erzeugen:  python -c \"import secrets; print(secrets.token_hex(32))\"\n"
            "oder die Zeile löschen (dann gilt bei jedem Start ein zufälliger Schlüssel).")
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=schluessel or secrets.token_hex(32),
        DB=os.getenv("PAGER_DB", str(HIER / "pager.db")),
        GERAETE=[g.strip() for g in os.getenv("PAGER_GERAETE", "p01").split(",") if g.strip()],
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=dt.timedelta(seconds=SITZUNG_S),
        MAX_CONTENT_LENGTH=MAX_ANFRAGE,
    )
    if test_config:
        app.config.update(test_config)
    db_anlegen(app.config["DB"], app.config["GERAETE"])

    if mqtt is None:
        mqtt = MqttBruecke(app.config["DB"])
        mqtt.start()
    app.extensions["mqtt"] = mqtt

    # ---------------- Hilfen
    def db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = db_verbinden(app.config["DB"])
        return g.db

    @app.teardown_appcontext
    def db_schliessen(_exc):
        con = g.pop("db", None)
        if con is not None:
            con.close()

    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.filters["datum"] = datum_text
    app.jinja_env.filters["dauer"] = dauer_text

    @app.before_request
    def csrf_pruefen():
        if request.method == "POST":
            gesendet, erwartet = request.form.get("csrf"), session.get("csrf")
            # als Bytes vergleichen: compare_digest wirft bei Nicht-ASCII-Text sonst TypeError (500)
            if not gesendet or not erwartet or not secrets.compare_digest(
                    gesendet.encode("utf-8", "replace"), erwartet.encode("utf-8", "replace")):
                abort(400, "Formular abgelaufen, bitte Seite neu laden")

    def login_noetig(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            if "benutzer" not in session:
                return redirect(url_for("login", weiter=request.path))
            # Sitzung muss serverseitig noch bestehen: abgemeldet, Passwort geändert, Benutzer
            # gelöscht oder älter als SITZUNG_S → ein kopiertes Cookie gilt nicht mehr
            zeile = db().execute(
                "SELECT b.admin, s.erstellt FROM sitzungen s JOIN benutzer b ON b.name = s.name "
                "WHERE s.token = ? AND s.name = ?", (session.get("sid", ""), session["benutzer"])).fetchone()
            if not zeile or time.time() - zeile["erstellt"] > SITZUNG_S:
                if zeile:
                    db().execute("DELETE FROM sitzungen WHERE token = ?", (session.get("sid", ""),))
                    db().commit()
                session.clear()
                return redirect(url_for("login"))
            g.admin = bool(zeile["admin"])
            return f(*a, **kw)
        return wrapper

    def admin_noetig(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            if not g.get("admin"):
                abort(403, "Nur Administratoren dürfen Benutzer verwalten")
            return f(*a, **kw)
        return wrapper

    # Fehlversuche je (Adresse, Name): Liste der Zeitpunkte, nur im Speicher
    fehlversuche: dict[tuple[str, str], list[float]] = {}
    fehl_lock = threading.Lock()

    def versuch_anmelden(schluessel, grenze: int = MAX_FEHLVERSUCHE) -> bool:
        """Zählt den Versuch VOR der Passwortprüfung (sonst prüfen parallele Anfragen mehr als
        MAX_FEHLVERSUCHE). Gibt False zurück, wenn gesperrt. Bei Erfolg wird der Zähler gelöscht."""
        jetzt_ = time.monotonic()
        with fehl_lock:
            if len(fehlversuche) > 1000:                     # alte Einträge aufräumen
                for k in [k for k, v in fehlversuche.items() if not v or jetzt_ - v[-1] >= SPERRE_S]:
                    del fehlversuche[k]
            zeiten = [t for t in fehlversuche.get(schluessel, []) if jetzt_ - t < SPERRE_S]
            if len(zeiten) >= grenze:
                fehlversuche[schluessel] = zeiten
                return False
            fehlversuche[schluessel] = zeiten + [jetzt_]
            return True

    def versuch_zuruecknehmen(schluessel) -> None:
        """Erfolgreicher Versuch: den zuletzt vorgemerkten Eintrag wieder entfernen."""
        with fehl_lock:
            zeiten = fehlversuche.get(schluessel)
            if zeiten:
                zeiten.pop()

    @app.context_processor
    def vorlagen_daten():
        bruecke = app.extensions["mqtt"]
        return {"mqtt_ok": broker_bereit(bruecke),
                "benutzer": session.get("benutzer"), "ist_admin": g.get("admin", False)}

    # ---------------- Seiten
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            name = request.form.get("name", "")[:64]          # lange Namen nicht im Speicher halten
            schluessel = (request.remote_addr or "?", name.lower())
            # alle Namen dieser Adresse zusammen; None kann kein Name sein (H4)
            adresse = (request.remote_addr or "?", None)
            if not versuch_anmelden(adresse, MAX_FEHL_ADRESSE):
                flash("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", "fehler")
                return render_template("login.html"), 429
            if not versuch_anmelden(schluessel):
                # schon von der Namenssperre abgewiesen: zählt nicht für die Adresse (H3), sonst
                # sperrt einer, der sich oft vertippt, alle anderen an derselben Adresse aus
                versuch_zuruecknehmen(adresse)
                flash("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", "fehler")
                return render_template("login.html"), 429
            zeile = db().execute("SELECT * FROM benutzer WHERE name = ?", (name,)).fetchone() \
                if BENUTZERNAME.fullmatch(name) else None
            # Auch bei unbekanntem Namen einen Hash prüfen, sonst verrät die Antwortzeit, ob es
            # den Namen gibt (F7)
            pw_hash = zeile["pw_hash"] if zeile else ersatz_hash()
            token = secrets.token_urlsafe(32)
            angelegt = 0
            if check_password_hash(pw_hash, request.form.get("passwort", "")) and zeile:
                db().execute("DELETE FROM sitzungen WHERE erstellt < ?", (time.time() - SITZUNG_S,))
                # Sitzung nur anlegen, wenn das Passwort seit der Prüfung nicht geändert wurde (F5):
                # Prüfen und Einfügen in einer Anweisung, ein Passwortwechsel löscht danach alle
                angelegt = db().execute(
                    "INSERT INTO sitzungen(token, name, erstellt) SELECT ?, ?, ? "
                    "WHERE EXISTS (SELECT 1 FROM benutzer WHERE name = ? AND pw_hash = ?)",
                    (token, name, time.time(), name, pw_hash)).rowcount
                db().commit()
            if angelegt:
                versuch_zuruecknehmen(adresse)               # nur diesen Versuch, nicht alle
                with fehl_lock:
                    fehlversuche.pop(schluessel, None)
                session.clear()
                session.permanent = True                      # Cookie mit Ablaufzeit
                session["benutzer"] = name
                session["sid"] = token
                return redirect(sichere_weiterleitung(request.args.get("weiter")))
            flash("Benutzername oder Passwort falsch", "fehler")
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        db().execute("DELETE FROM sitzungen WHERE token = ?", (session.get("sid", ""),))
        db().commit()
        session.clear()
        return redirect(url_for("login"))

    @app.route("/")
    @login_noetig
    def start():
        geraete = db().execute("SELECT id, bezeichnung FROM geraete ORDER BY id").fetchall()
        letzte = db().execute("SELECT * FROM nachrichten ORDER BY gesendet DESC LIMIT 5").fetchall()
        # Vorschläge: zuletzt benutzte Werte je Feld (aus den eigenen Meldungen, nichts Vorgegebenes)
        vorschlaege = {k: [] for k, _, _ in EINSATZ_FELDER}
        for z in db().execute("SELECT einsatz_json FROM nachrichten WHERE einsatz_json IS NOT NULL "
                              "ORDER BY gesendet DESC LIMIT 100"):
            try:
                e = json.loads(z["einsatz_json"])
            except ValueError:
                continue
            for k in vorschlaege:
                if e.get(k) and e[k] not in vorschlaege[k] and len(vorschlaege[k]) < 10:
                    vorschlaege[k].append(e[k])
        return render_template("senden.html", geraete=geraete, letzte=letzte, max_text=MAX_TEXT,
                               felder=EINSATZ_FELDER, vorschlaege=vorschlaege,
                               max_zeilen=MAX_DISPLAY_ZEILEN,
                               art="einsatz" if request.args.get("art") == "einsatz" else "frei",
                               status=geraete_status())

    @app.route("/senden", methods=["POST"])
    @login_noetig
    def senden():
        geraet = request.form.get("geraet", "")
        prio = request.form.get("prio", "normal")
        art = request.form.get("art", "frei")
        einsatz = None
        if art == "einsatz":
            einsatz = {k: " ".join(request.form.get(k, "").split()) for k, _, _ in EINSATZ_FELDER}
            einsatz = {k: v for k, v in einsatz.items() if v}
            text = einsatz_text(einsatz)
        else:
            text = text_normalisieren(request.form.get("text", ""))
        con = db()
        bruecke = app.extensions["mqtt"]
        if not con.execute("SELECT 1 FROM geraete WHERE id = ?", (geraet,)).fetchone():
            flash("Unbekanntes Gerät", "fehler")
        elif prio not in ("normal", "hoch"):
            flash("Ungültige Priorität", "fehler")
        elif einsatz is not None and not (einsatz.get("stufe") and einsatz.get("ort")):
            flash("Einsatzmeldung braucht mindestens Stufe und Ort", "fehler")
        elif not text or len(text) > MAX_TEXT:
            flash(f"Text muss 1 bis {MAX_TEXT} Zeichen haben (jetzt {len(text)})", "fehler")
        elif len(display_zeilen(text)) > MAX_DISPLAY_ZEILEN:
            flash(f"Text ergibt {len(display_zeilen(text))} Displayzeilen, der Pager zeigt höchstens "
                  f"{MAX_DISPLAY_ZEILEN}. Bitte weniger Zeilenumbrüche verwenden.", "fehler")
        else:
            # Erst speichern (eigene ID für jeden Versuch), dann senden
            msg_id, zeit = meldung_anlegen(app.config["DB"], geraet, prio, text, session["benutzer"], einsatz)
            if not broker_bereit(bruecke):
                # Nicht an paho übergeben: paho würde die Nachricht sonst still zwischenspeichern
                # und nach dem Neuverbinden doch noch senden.
                zustand_setzen(app.config["DB"], msg_id, "fehler")
                flash(f"Broker nicht erreichbar, Meldung {msg_id} wurde nicht gesendet", "fehler")
            else:
                ergebnis = bruecke.publish(f"pager/{geraet}/alarm",
                                           nutzlast(msg_id, zeit, prio, text, einsatz), qos=1, msg_id=msg_id)
                if ergebnis == "bestaetigt":
                    flash(f"Gesendet an {geraet} ({msg_id}), vom Broker bestätigt", "ok")
                elif ergebnis == "unterwegs":
                    flash(f"Übergeben an den Broker, warte auf Bestätigung ({msg_id}). "
                          "Stand im Verlauf.", "fehler")
                elif ergebnis == "warteschlange":
                    flash(f"Verbindung zum Broker gerade unterbrochen: {msg_id} wird nachgesendet, "
                          "sobald sie wieder steht. Stand im Verlauf.", "fehler")
                else:
                    zustand_setzen(app.config["DB"], msg_id, "fehler")
                    flash(f"Fehler beim Senden, Meldung {msg_id} wurde nicht gesendet", "fehler")
        return redirect(url_for("start", art=art))

    @app.route("/verlauf")
    @login_noetig
    def verlauf():
        zeilen = db().execute("SELECT * FROM nachrichten ORDER BY gesendet DESC LIMIT 200").fetchall()
        offen = sum(1 for z in zeilen if not z["quittiert"])
        return render_template("verlauf.html", zeilen=zeilen, offen=offen)

    def geraete_status() -> list[dict]:
        zeilen = []
        for z in db().execute("SELECT * FROM geraete ORDER BY id").fetchall():
            try:
                status = _status_bereinigen(json.loads(z["status_json"])) if z["status_json"] else {}   # auch Altdaten
            except ValueError:
                status = {}
            minuten = alter_minuten(z["zuletzt"])
            pct = status.get("battery_pct")
            zeilen.append({
                **{k: status[k] for k in ("battery_v", "battery_pct", "rssi", "lte", "fw") if k in status},
                "id": z["id"], "bezeichnung": z["bezeichnung"],
                "alter": alter_text(minuten),
                "online": minuten is not None and minuten <= OFFLINE_NACH_MIN,
                "akku_niedrig": isinstance(pct, (int, float)) and pct < AKKU_WARNUNG_PCT,
            })
        return zeilen

    @app.route("/geraete")
    @login_noetig
    def geraete():
        return render_template("geraete.html", zeilen=geraete_status(), offline_nach=OFFLINE_NACH_MIN,
                               max_bezeichnung=MAX_BEZEICHNUNG)

    @app.route("/geraete/neu", methods=["POST"])
    @login_noetig
    def geraet_neu():
        gid = request.form.get("id", "").strip().lower()
        try:
            geraet_anlegen(app.config["DB"], gid, request.form.get("bezeichnung", "").strip())
            flash(f"Gerät {gid} angelegt", "ok")
        except ValueError as e:
            flash(str(e), "fehler")
        except sqlite3.IntegrityError:
            flash(f"Gerät {gid} gibt es schon", "fehler")
        return redirect(url_for("geraete"))

    @app.route("/geraete/<gid>/umbenennen", methods=["POST"])
    @login_noetig
    def geraet_umbenennen(gid):
        neu = request.form.get("bezeichnung", "").strip()
        if len(neu) > MAX_BEZEICHNUNG:
            flash(f"Bezeichnung höchstens {MAX_BEZEICHNUNG} Zeichen", "fehler")
        elif db().execute("UPDATE geraete SET bezeichnung = ? WHERE id = ?", (neu, gid)).rowcount:
            db().commit()
            flash(f"Gerät {gid} umbenannt", "ok")
        else:
            flash("Unbekanntes Gerät", "fehler")
        return redirect(url_for("geraete"))

    @app.route("/geraete/<gid>/loeschen", methods=["POST"])
    @login_noetig
    def geraet_loeschen(gid):
        con = db()
        if con.execute("SELECT 1 FROM nachrichten WHERE geraet = ? LIMIT 1", (gid,)).fetchone():
            flash(f"{gid} hat Nachrichten im Verlauf und bleibt erhalten", "fehler")
        elif con.execute("DELETE FROM geraete WHERE id = ?", (gid,)).rowcount:
            con.commit()
            flash(f"Gerät {gid} gelöscht", "ok")
        else:
            flash("Unbekanntes Gerät", "fehler")
        return redirect(url_for("geraete"))

    @app.route("/benutzer")
    @login_noetig
    def benutzer():
        zeilen = db().execute("SELECT name, admin FROM benutzer ORDER BY name").fetchall()
        return render_template("benutzer.html", zeilen=zeilen, min_pw=MIN_PASSWORT)

    @app.route("/benutzer/<name>/admin", methods=["POST"])
    @login_noetig
    @admin_noetig
    def benutzer_admin(name):
        neu = request.form.get("admin") == "1"
        try:
            admin_setzen(app.config["DB"], name, neu)
            flash(f"{name} ist {'jetzt' if neu else 'kein'} Administrator", "ok")
        except ValueError as e:
            flash(str(e), "fehler")
        return redirect(url_for("benutzer"))

    @app.route("/benutzer/neu", methods=["POST"])
    @login_noetig
    @admin_noetig
    def benutzer_neu():
        name = request.form.get("name", "").strip()
        pw = request.form.get("passwort", "")
        if pw != request.form.get("passwort2", ""):
            flash("Passwörter stimmen nicht überein", "fehler")
        else:
            try:
                benutzer_anlegen(app.config["DB"], name, pw, admin=request.form.get("admin") == "1")
                flash(f"Benutzer {name} angelegt", "ok")
            except ValueError as e:
                flash(str(e), "fehler")
            except sqlite3.IntegrityError:
                flash(f"Benutzer {name} gibt es schon", "fehler")
        return redirect(url_for("benutzer"))

    @app.route("/benutzer/passwort", methods=["POST"])
    @login_noetig
    def passwort_aendern():
        con = db()
        zeile = con.execute("SELECT pw_hash FROM benutzer WHERE name = ?",
                            (session["benutzer"],)).fetchone()
        neu = request.form.get("neu", "")
        # gleicher Zähler wie beim Login: auch hier lässt sich sonst das Passwort erraten (F6)
        schluessel = (request.remote_addr or "?", session["benutzer"].lower())
        if not versuch_anmelden(schluessel):
            flash("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", "fehler")
            return benutzer(), 429
        alt_ok = check_password_hash(zeile["pw_hash"], request.form.get("alt", ""))
        if alt_ok:
            with fehl_lock:
                fehlversuche.pop(schluessel, None)
        if not alt_ok:
            flash("Bisheriges Passwort ist falsch", "fehler")
        elif neu != request.form.get("neu2", ""):
            flash("Neue Passwörter stimmen nicht überein", "fehler")
        else:
            try:
                passwort_pruefen(neu)
                # nur ändern, wenn das Passwort seit der Prüfung gleich geblieben ist (G6): sonst
                # überschriebe ein zweiter, gleichzeitiger Wechsel mit dem alten Passwort den ersten
                geaendert = con.execute("UPDATE benutzer SET pw_hash = ? WHERE name = ? AND pw_hash = ?",
                                        (generate_password_hash(neu), session["benutzer"],
                                         zeile["pw_hash"])).rowcount
                if geaendert:
                    # alle anderen Sitzungen dieses Benutzers beenden, die eigene bleibt
                    con.execute("DELETE FROM sitzungen WHERE name = ? AND token <> ?",
                                (session["benutzer"], session.get("sid", "")))
                con.commit()
                if geaendert:
                    flash("Passwort geändert", "ok")
                else:
                    flash("Das Passwort wurde inzwischen anderswo geändert. Bitte neu anmelden.", "fehler")
            except ValueError as e:
                flash(str(e), "fehler")
        return redirect(url_for("benutzer"))

    @app.route("/benutzer/<name>/loeschen", methods=["POST"])
    @login_noetig
    @admin_noetig
    def benutzer_loeschen(name):
        try:
            benutzer_entfernen(app.config["DB"], name, session["benutzer"])
            flash(f"Benutzer {name} gelöscht", "ok")
        except ValueError as e:
            flash(str(e), "fehler")
        return redirect(url_for("benutzer"))

    return app


# --------------------------------------------------------------------------- Kommandozeile
def waitress_optionen() -> dict:
    """Einstellungen für Waitress hinter Nginx.

    Hinter Nginx ist die Gegenstelle immer 127.0.0.1. Ohne diese Einstellungen würde die
    Login-Sperre deshalb je Benutzername für ALLE gelten, und ein Fremder könnte jeden
    bekannten Benutzer aussperren. Waitress übernimmt X-Forwarded-For nur von der
    vertrauenswürdigen Adresse (Nginx) und entfernt den Kopf bei allen anderen.
    Nginx muss den Kopf ÜBERSCHREIBEN (proxy_set_header X-Forwarded-For $remote_addr),
    nicht anhängen, sonst könnte der Browser einen eigenen Wert davorsetzen.
    """
    return {
        "threads": 4,
        "trusted_proxy": os.getenv("TRUSTED_PROXY", "127.0.0.1"),
        "trusted_proxy_headers": {"x-forwarded-for"},
        "clear_untrusted_proxy_headers": True,
    }


def main(argv: list[str]) -> int:
    lade_env(HIER / ".env")
    db_pfad = os.getenv("PAGER_DB", str(HIER / "pager.db"))
    if len(argv) >= 2 and argv[0] == "create-user":
        db_anlegen(db_pfad, [])
        pw = getpass.getpass("Passwort (mind. 10 Zeichen): ")
        if pw != getpass.getpass("Wiederholen: "):
            print("Passwörter stimmen nicht überein")
            return 1
        try:
            benutzer_anlegen(db_pfad, argv[1], pw, admin=True)   # über die Kommandozeile immer Admin
        except (ValueError, sqlite3.IntegrityError) as e:
            print("Fehler:", e)
            return 1
        print(f"Benutzer {argv[1]} angelegt")
        return 0
    if argv and argv[0] == "serve":
        # Betrieb: Waitress statt Flask-Entwicklungsserver. Nur EIN Prozess, weil der
        # MQTT-Client eine feste Client-ID mit persistenter Sitzung hat.
        from waitress import serve
        if os.getenv("COOKIE_SECURE", "0") != "1":
            print("WARNUNG: COOKIE_SECURE ist nicht 1. Hinter HTTPS (Nginx) COOKIE_SECURE=1 setzen, "
                  "sonst kann das Anmelde-Cookie unverschlüsselt übertragen werden.", file=sys.stderr)
        serve(create_app(), host=os.getenv("WEB_HOST", "127.0.0.1"),
              port=int(os.getenv("WEB_PORT", "5000")), **waitress_optionen())
        return 0
    app = create_app()
    app.run(host=os.getenv("WEB_HOST", "127.0.0.1"), port=int(os.getenv("WEB_PORT", "5000")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
