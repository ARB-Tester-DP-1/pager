#!/usr/bin/env python3
"""Pager-Website: Login, Nachrichten senden, Verlauf mit Quittungen, Geräteübersicht.

Start (Entwicklung):
    python app.py create-user <name>      # Benutzer anlegen (fragt nach Passwort)
    python app.py                          # Server auf http://127.0.0.1:5000

Konfiguration über Umgebungsvariablen oder eine Datei .env im selben Ordner
(siehe .env.example).
"""
from __future__ import annotations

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

SCHEMA = """
CREATE TABLE IF NOT EXISTS benutzer (
    id        INTEGER PRIMARY KEY,
    name      TEXT UNIQUE NOT NULL,
    pw_hash   TEXT NOT NULL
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
    einsatz_json TEXT                      -- nur bei geordneten Einsatzmeldungen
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
        for gid in geraete:
            con.execute("INSERT OR IGNORE INTO geraete(id) VALUES (?)", (gid,))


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


def neue_msg_id(con: sqlite3.Connection) -> str:
    """Datum + laufende Nummer des Tages, z. B. 20261221-0003."""
    tag = dt.date.today().strftime("%Y%m%d")
    n = con.execute("SELECT COUNT(*) FROM nachrichten WHERE msg_id LIKE ?",
                    (tag + "-%",)).fetchone()[0]
    return f"{tag}-{n + 1:04d}"


def passwort_pruefen(passwort: str) -> None:
    if len(passwort) < MIN_PASSWORT:
        raise ValueError(f"Passwort muss mindestens {MIN_PASSWORT} Zeichen haben")


def benutzer_anlegen(pfad: str, name: str, passwort: str) -> None:
    if not BENUTZERNAME.fullmatch(name):
        raise ValueError("Name: 2–32 Zeichen, nur Buchstaben, Ziffern, . _ -")
    passwort_pruefen(passwort)
    db_anlegen(pfad, [])
    with db_verbinden(pfad) as con:
        con.execute("INSERT INTO benutzer(name, pw_hash) VALUES (?, ?)",
                    (name, generate_password_hash(passwort)))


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
class MqttBruecke:
    """Verbindet die Website mit dem Broker.

    Sendet Nachrichten auf pager/<id>/alarm und hört auf Quittungen und Status.
    Für Tests kann statt dieser Klasse ein Objekt mit publish() übergeben werden.
    """

    def __init__(self, db_pfad: str):
        import paho.mqtt.client as mqtt

        self.db_pfad = db_pfad
        self.verbunden = threading.Event()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=os.getenv("MQTT_CLIENT_ID", "web"),
                                  clean_session=False)
        user = os.getenv("MQTT_USER")
        if user:
            self.client.username_pw_set(user, os.getenv("MQTT_PASSWORD", ""))
        ca = os.getenv("MQTT_CA")
        if ca:
            self.client.tls_set(ca_certs=ca)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = lambda *a: self.verbunden.clear()
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 60)

    def start(self) -> None:
        host = os.getenv("MQTT_HOST", "127.0.0.1")
        port = int(os.getenv("MQTT_PORT", "1883"))
        self.client.connect_async(host, port, keepalive=60)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print("MQTT abgelehnt:", reason_code, file=sys.stderr)
            return
        client.subscribe([("pager/+/ack", 1), ("pager/+/status", 0)])
        self.verbunden.set()

    def _on_message(self, client, userdata, msg):
        verarbeite_eingang(self.db_pfad, msg.topic, msg.payload)

    def publish(self, topic: str, payload: str, qos: int = 1) -> bool:
        info = self.client.publish(topic, payload, qos=qos)
        return info.rc == 0


def verarbeite_eingang(db_pfad: str, topic: str, payload: bytes) -> None:
    """Quittung oder Status eines Pagers in die Datenbank schreiben."""
    teile = topic.split("/")
    if len(teile) != 3 or teile[0] != "pager":
        return
    geraet, art = teile[1], teile[2]
    if not GERAET_ID.fullmatch(geraet) or art not in ("ack", "status"):
        return
    try:
        daten = json.loads(payload)
        if not isinstance(daten, dict):
            raise ValueError("kein Objekt")
    except (ValueError, TypeError):
        print(f"Ungültige Daten auf {topic}", file=sys.stderr)
        return
    with db_verbinden(db_pfad) as con:
        con.execute("INSERT OR IGNORE INTO geraete(id) VALUES (?)", (geraet,))
        if art == "ack":
            con.execute(
                "UPDATE nachrichten SET quittiert = ?, via = ? "
                "WHERE msg_id = ? AND geraet = ? AND quittiert IS NULL",
                (str(daten.get("acked_at") or jetzt()), str(daten.get("via", "?")),
                 str(daten.get("msg_id", "")), geraet))
        elif art == "status":
            con.execute("UPDATE geraete SET status_json = ?, zuletzt = ? WHERE id = ?",
                        (json.dumps(daten), jetzt(), geraet))


# --------------------------------------------------------------------------- Flask
def create_app(test_config: dict | None = None, mqtt=None) -> Flask:
    lade_env(HIER / ".env")
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        DB=os.getenv("PAGER_DB", str(HIER / "pager.db")),
        GERAETE=[g.strip() for g in os.getenv("PAGER_GERAETE", "p01").split(",") if g.strip()],
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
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
            if not gesendet or not erwartet or not secrets.compare_digest(gesendet, erwartet):
                abort(400, "Formular abgelaufen, bitte Seite neu laden")

    def login_noetig(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            if "benutzer" not in session:
                return redirect(url_for("login", weiter=request.path))
            # gelöschte Benutzer verlieren sofort den Zugang
            if not db().execute("SELECT 1 FROM benutzer WHERE name = ?",
                                (session["benutzer"],)).fetchone():
                session.clear()
                return redirect(url_for("login"))
            return f(*a, **kw)
        return wrapper

    @app.context_processor
    def vorlagen_daten():
        bruecke = app.extensions["mqtt"]
        verbunden = getattr(bruecke, "verbunden", None)
        return {"mqtt_ok": verbunden.is_set() if verbunden else True,
                "benutzer": session.get("benutzer")}

    # ---------------- Seiten
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            name = request.form.get("name", "")
            zeile = db().execute("SELECT * FROM benutzer WHERE name = ?", (name,)).fetchone()
            if zeile and check_password_hash(zeile["pw_hash"], request.form.get("passwort", "")):
                session.clear()
                session["benutzer"] = name
                weiter = request.args.get("weiter", "/")
                return redirect(weiter if weiter.startswith("/") and not weiter.startswith("//") else "/")
            flash("Benutzername oder Passwort falsch", "fehler")
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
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
        if not con.execute("SELECT 1 FROM geraete WHERE id = ?", (geraet,)).fetchone():
            flash("Unbekanntes Gerät", "fehler")
        elif prio not in ("normal", "hoch"):
            flash("Ungültige Priorität", "fehler")
        elif einsatz is not None and not (einsatz.get("stufe") and einsatz.get("ort")):
            flash("Einsatzmeldung braucht mindestens Stufe und Ort", "fehler")
        elif not text or len(text) > MAX_TEXT:
            flash(f"Text muss 1 bis {MAX_TEXT} Zeichen haben (jetzt {len(text)})", "fehler")
        else:
            msg_id = neue_msg_id(con)
            zeit = jetzt()
            daten = {"msg_id": msg_id, "time": zeit, "prio": prio, "text": text}
            if einsatz:
                daten["einsatz"] = einsatz
            if app.extensions["mqtt"].publish(f"pager/{geraet}/alarm",
                                              json.dumps(daten, ensure_ascii=False), qos=1):
                con.execute(
                    "INSERT INTO nachrichten(msg_id, geraet, prio, text, absender, gesendet, einsatz_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (msg_id, geraet, prio, text, session["benutzer"], zeit,
                     json.dumps(einsatz, ensure_ascii=False) if einsatz else None))
                con.commit()
                flash(f"Gesendet an {geraet} ({msg_id})", "ok")
            else:
                flash("Broker nicht erreichbar, Nachricht nicht gesendet", "fehler")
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
                status = json.loads(z["status_json"]) if z["status_json"] else {}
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
        namen = [z["name"] for z in db().execute("SELECT name FROM benutzer ORDER BY name")]
        return render_template("benutzer.html", namen=namen, min_pw=MIN_PASSWORT)

    @app.route("/benutzer/neu", methods=["POST"])
    @login_noetig
    def benutzer_neu():
        name = request.form.get("name", "").strip()
        pw = request.form.get("passwort", "")
        if pw != request.form.get("passwort2", ""):
            flash("Passwörter stimmen nicht überein", "fehler")
        else:
            try:
                benutzer_anlegen(app.config["DB"], name, pw)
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
        if not check_password_hash(zeile["pw_hash"], request.form.get("alt", "")):
            flash("Bisheriges Passwort ist falsch", "fehler")
        elif neu != request.form.get("neu2", ""):
            flash("Neue Passwörter stimmen nicht überein", "fehler")
        else:
            try:
                passwort_pruefen(neu)
                con.execute("UPDATE benutzer SET pw_hash = ? WHERE name = ?",
                            (generate_password_hash(neu), session["benutzer"]))
                con.commit()
                flash("Passwort geändert", "ok")
            except ValueError as e:
                flash(str(e), "fehler")
        return redirect(url_for("benutzer"))

    @app.route("/benutzer/<name>/loeschen", methods=["POST"])
    @login_noetig
    def benutzer_loeschen(name):
        con = db()
        if name == session["benutzer"]:
            flash("Den eigenen Zugang kann man nicht löschen", "fehler")
        elif con.execute("DELETE FROM benutzer WHERE name = ?", (name,)).rowcount:
            con.commit()
            flash(f"Benutzer {name} gelöscht", "ok")
        else:
            flash("Unbekannter Benutzer", "fehler")
        return redirect(url_for("benutzer"))

    return app


# --------------------------------------------------------------------------- Kommandozeile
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
            benutzer_anlegen(db_pfad, argv[1], pw)
        except (ValueError, sqlite3.IntegrityError) as e:
            print("Fehler:", e)
            return 1
        print(f"Benutzer {argv[1]} angelegt")
        return 0
    app = create_app()
    app.run(host=os.getenv("WEB_HOST", "127.0.0.1"), port=int(os.getenv("WEB_PORT", "5000")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
