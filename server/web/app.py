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
    via         TEXT
);
"""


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
        for gid in geraete:
            con.execute("INSERT OR IGNORE INTO geraete(id) VALUES (?)", (gid,))


def neue_msg_id(con: sqlite3.Connection) -> str:
    """Datum + laufende Nummer des Tages, z. B. 20261221-0003."""
    tag = dt.date.today().strftime("%Y%m%d")
    n = con.execute("SELECT COUNT(*) FROM nachrichten WHERE msg_id LIKE ?",
                    (tag + "-%",)).fetchone()[0]
    return f"{tag}-{n + 1:04d}"


def benutzer_anlegen(pfad: str, name: str, passwort: str) -> None:
    if len(passwort) < 10:
        raise ValueError("Passwort muss mindestens 10 Zeichen haben")
    db_anlegen(pfad, [])
    with db_verbinden(pfad) as con:
        con.execute("INSERT INTO benutzer(name, pw_hash) VALUES (?, ?)",
                    (name, generate_password_hash(passwort)))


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
        return render_template("senden.html", geraete=geraete, letzte=letzte, max_text=MAX_TEXT)

    @app.route("/senden", methods=["POST"])
    @login_noetig
    def senden():
        geraet = request.form.get("geraet", "")
        prio = request.form.get("prio", "normal")
        text = request.form.get("text", "").strip()
        con = db()
        if not con.execute("SELECT 1 FROM geraete WHERE id = ?", (geraet,)).fetchone():
            flash("Unbekanntes Gerät", "fehler")
        elif prio not in ("normal", "hoch"):
            flash("Ungültige Priorität", "fehler")
        elif not text or len(text) > MAX_TEXT:
            flash(f"Text muss 1 bis {MAX_TEXT} Zeichen haben", "fehler")
        else:
            msg_id = neue_msg_id(con)
            zeit = jetzt()
            nutzlast = json.dumps({"msg_id": msg_id, "time": zeit, "prio": prio, "text": text},
                                  ensure_ascii=False)
            if app.extensions["mqtt"].publish(f"pager/{geraet}/alarm", nutzlast, qos=1):
                con.execute(
                    "INSERT INTO nachrichten(msg_id, geraet, prio, text, absender, gesendet) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (msg_id, geraet, prio, text, session["benutzer"], zeit))
                con.commit()
                flash(f"Gesendet an {geraet} ({msg_id})", "ok")
            else:
                flash("Broker nicht erreichbar, Nachricht nicht gesendet", "fehler")
        return redirect(url_for("start"))

    @app.route("/verlauf")
    @login_noetig
    def verlauf():
        zeilen = db().execute("SELECT * FROM nachrichten ORDER BY gesendet DESC LIMIT 200").fetchall()
        return render_template("verlauf.html", zeilen=zeilen)

    @app.route("/geraete")
    @login_noetig
    def geraete():
        zeilen = []
        for z in db().execute("SELECT * FROM geraete ORDER BY id").fetchall():
            status = json.loads(z["status_json"]) if z["status_json"] else {}
            zeilen.append({"id": z["id"], "zuletzt": z["zuletzt"], **status})
        return render_template("geraete.html", zeilen=zeilen)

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
