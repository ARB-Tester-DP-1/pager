"""Tests mit der echten MqttBruecke und einem echten Mosquitto.

Die übrigen Tests nutzen einen Ersatz für MQTT und können Fehler im Zusammenspiel mit paho
(Sperren, Threads, Warteschlange) nicht finden. Ohne Mosquitto werden diese Tests
übersprungen; in CI ist PAGER_MOSQUITTO_PFLICHT=1 gesetzt, dann schlagen sie stattdessen fehl.
"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402
from test_app import csrf  # noqa: E402

MOSQUITTO = shutil.which("mosquitto") or ("/usr/sbin/mosquitto" if Path("/usr/sbin/mosquitto").exists() else None)


def _freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def broker(tmp_path):
    if not MOSQUITTO:
        if os.getenv("PAGER_MOSQUITTO_PFLICHT") == "1":
            pytest.fail("mosquitto nicht gefunden, in CI aber Pflicht")
        pytest.skip("mosquitto nicht installiert")
    port = _freier_port()
    conf = tmp_path / "mosquitto.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\n"
                    f"persistence true\npersistence_location {tmp_path}/\n"
                    + ("user root\n" if os.geteuid() == 0 else ""))

    class Broker:
        proc = None

        def start(self):
            self.log = open(tmp_path / "mosquitto.log", "ab")
            self.proc = subprocess.Popen([MOSQUITTO, "-c", str(conf)],
                                         stdout=self.log, stderr=subprocess.STDOUT)
            for _ in range(50):
                try:
                    socket.create_connection(("127.0.0.1", port), 0.2).close()
                    return
                except OSError:
                    time.sleep(0.1)
            self.proc.kill()
            raise RuntimeError("mosquitto startet nicht:\n" + (tmp_path / "mosquitto.log").read_text(errors="replace"))

        def stop(self):
            if self.proc:
                self.proc.terminate()
                self.proc.wait(5)
                self.proc = None

    b = Broker()
    b.port = port
    b.start()
    yield b
    b.stop()


def _website(tmp_path, broker, monkeypatch, db=None, client_id=None):
    monkeypatch.setenv("MQTT_HOST", "127.0.0.1")
    monkeypatch.setenv("MQTT_PORT", str(broker.port))
    monkeypatch.setenv("MQTT_CLIENT_ID", client_id or "test-" + uuid.uuid4().hex[:8])
    db = db or str(tmp_path / "t.db")
    app = pager_app.create_app({"DB": db, "TESTING": True, "SECRET_KEY": "x" * 32})
    bruecke = app.extensions["mqtt"]
    assert bruecke.verbunden.wait(10), "keine Verbindung zum Broker"
    return app, bruecke, db


def _anmelden(app, name):
    c = app.test_client()
    c.post("/login", data={"name": name, "passwort": "geheimes-passwort", "csrf": csrf(c)})
    assert c.get("/").status_code == 200
    return c


def _zustaende(db):
    with pager_app.db_verbinden(db) as con:
        return [z["zustand"] for z in con.execute("SELECT zustand FROM nachrichten")]


def test_paralleles_senden_ohne_haenger(tmp_path, broker, monkeypatch):
    """Zwei Benutzer senden gleichzeitig. Vorher blieb die Website nach wenigen Dutzend
    Meldungen stehen: publish() hielt die eigene Sperre während client.publish(), der
    paho-Thread hielt beim PUBACK seine Sperre und wartete in on_publish auf unsere."""
    app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    for name in ("anna", "bert"):
        pager_app.benutzer_anlegen(db, name, "geheimes-passwort")
    clients = [_anmelden(app, n) for n in ("anna", "bert")]
    je_client = 150
    fehler = []

    def senden(c):
        try:
            token = csrf(c, "/")
            for i in range(je_client):
                r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": f"T{i}",
                                            "csrf": token})
                assert r.status_code == 302
        except Exception as e:      # noqa: BLE001
            fehler.append(e)

    threads = [threading.Thread(target=senden, args=(c,), daemon=True) for c in clients]
    for t in threads:
        t.start()
    frist = time.monotonic() + 60
    for t in threads:
        t.join(max(0, frist - time.monotonic()))
    haengt = any(t.is_alive() for t in threads)
    try:
        assert not haengt, "Senden hängt (Deadlock)"
        assert not fehler, fehler
        frist = time.monotonic() + 15
        while time.monotonic() < frist and _zustaende(db).count("gesendet") < 2 * je_client:
            time.sleep(0.1)
        zustaende = _zustaende(db)
        assert len(zustaende) == 2 * je_client
        assert zustaende.count("gesendet") == 2 * je_client, {z: zustaende.count(z) for z in set(zustaende)}
    finally:
        if not haengt:          # bei einem Deadlock würde loop_stop() selbst ewig warten
            bruecke.stoppen()


def test_wartende_meldung_wird_nach_neustart_nachgesendet(tmp_path, broker, monkeypatch):
    """Meldung im Zustand „wartet“ (paho-Warteschlange nur im Speicher), dann Neustart
    der Website: jüngere werden mit derselben msg_id erneut gesendet, ältere als
    „nicht gesendet“ markiert."""
    import paho.mqtt.client as mqtt

    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    jung, _ = pager_app.meldung_anlegen(db, "p01", "hoch", "Jung", "anna")
    alt, _ = pager_app.meldung_anlegen(db, "p01", "normal", "Alt", "anna")
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE nachrichten SET gesendet = ? WHERE msg_id = ?",
                    ((pager_app.dt.datetime.now().astimezone() - pager_app.dt.timedelta(minutes=30))
                     .isoformat(timespec="seconds"), alt))

    empfangen = []
    pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-test")
    pager.on_message = lambda c, u, m: empfangen.append(m.payload.decode())
    pager.connect("127.0.0.1", broker.port)
    pager.subscribe("pager/+/alarm", 1)
    pager.loop_start()
    try:
        time.sleep(0.3)
        _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db)
        try:
            frist = time.monotonic() + 10
            while time.monotonic() < frist and pager_app.db_verbinden(db).execute(
                    "SELECT zustand FROM nachrichten WHERE msg_id = ?", (jung,)).fetchone()[0] != "gesendet":
                time.sleep(0.1)
            with pager_app.db_verbinden(db) as con:
                z = dict(con.execute("SELECT msg_id, zustand FROM nachrichten").fetchall())
            assert z == {jung: "gesendet", alt: "fehler"}
            time.sleep(0.3)
            assert len(empfangen) == 1 and jung in empfangen[0] and "Jung" in empfangen[0]
        finally:
            bruecke.stoppen()
    finally:
        pager.loop_stop()
        pager.disconnect()


def _warte_auf(bedingung, s=10):
    frist = time.monotonic() + s
    while time.monotonic() < frist:
        if bedingung():
            return True
        time.sleep(0.05)
    return False


def _zustand(db, msg_id):
    with pager_app.db_verbinden(db) as con:
        return con.execute("SELECT zustand FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0]


@pytest.mark.parametrize("thema, nutzlast", [
    ("pager/p01/ack", '{"msg_id":"\\ud800"}'.encode()),          # einzelnes Surrogat: SQLite kann es nicht speichern
    ("pager/p01/ack", b"[" * 200_000),                             # RecursionError im JSON-Parser
    ("pager/p01/status", b'{"battery_pct":"x","rssi":"\\ud800"}'),  # falsche Typen (K5)
], ids=["surrogat", "rekursion", "falsche-typen"])
def test_kaputte_pagerdaten_legen_die_bruecke_nicht_still(tmp_path, broker, monkeypatch, thema, nutzlast):
    """B1: Eine Ausnahme im paho-Thread beendete ihn; „verbunden“ blieb gesetzt, neue Meldungen
    blieben für immer auf „wartet“. Danach muss alles weiterlaufen."""
    import paho.mqtt.client as mqtt

    app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    try:
        pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-kaputt")
        pager.connect("127.0.0.1", broker.port)
        pager.loop_start()
        pager.publish(thema, nutzlast, qos=1).wait_for_publish(5)
        pager.loop_stop()
        pager.disconnect()
        time.sleep(0.5)
        msg_id, zeit = pager_app.meldung_anlegen(db, "p01", "normal", "danach", "anna")
        assert bruecke.publish("pager/p01/alarm", pager_app.nutzlast(msg_id, zeit, "normal", "danach", None),
                               msg_id=msg_id) == "bestaetigt"
        assert _zustand(db, msg_id) == "gesendet"
        assert bruecke.bereit()
        pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")
        c = _anmelden(app, "anna")
        assert c.get("/geraete").status_code == 200
    finally:
        bruecke.stoppen()


def test_puback_wird_nachgetragen_wenn_speichern_fehlschlaegt(tmp_path, broker, monkeypatch):
    """B1: Schlägt das Speichern der Bestätigung fehl (Datenbank gesperrt), wird es wiederholt."""
    app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    echt = pager_app.zustellung_bestaetigt
    fehlschlaege = []

    def einmal_gesperrt(pfad, msg_id):
        if not fehlschlaege:
            fehlschlaege.append(msg_id)
            raise pager_app.sqlite3.OperationalError("database is locked")
        echt(pfad, msg_id)
    monkeypatch.setattr(pager_app, "zustellung_bestaetigt", einmal_gesperrt)
    try:
        msg_id, zeit = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
        bruecke.publish("pager/p01/alarm", pager_app.nutzlast(msg_id, zeit, "normal", "x", None), msg_id=msg_id)
        assert _warte_auf(lambda: _zustand(db, msg_id) == "gesendet"), "Bestätigung nicht nachgetragen"
        assert fehlschlaege == [msg_id] and bruecke.bereit()
    finally:
        bruecke.stoppen()


REPO_CONF = Path(__file__).resolve().parents[2] / "mosquitto" / "mosquitto.conf"


def test_bestaetigte_meldung_uebersteht_stromausfall(tmp_path):
    """W1: Broker bestätigt die Meldung (PUBACK), der Pager ist offline, dann fällt der Strom
    aus (kill -9). Nach dem Neustart muss die Meldung beim Pager ankommen. Die Einstellungen
    zur Speicherung stammen aus server/mosquitto/mosquitto.conf."""
    import paho.mqtt.client as mqtt

    if not MOSQUITTO:
        if os.getenv("PAGER_MOSQUITTO_PFLICHT") == "1":
            pytest.fail("mosquitto nicht gefunden, in CI aber Pflicht")
        pytest.skip("mosquitto nicht installiert")
    speichern = [z for z in REPO_CONF.read_text().splitlines()
                 if z.split(" ")[0] in ("persistence", "autosave_on_changes", "autosave_interval")]
    assert any(z.startswith("persistence true") for z in speichern)
    port = _freier_port()
    conf = tmp_path / "m.conf"
    als_root = "user root\n" if os.geteuid() == 0 else ""   # sonst wechselt mosquitto zu „mosquitto“ und darf nicht schreiben
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence_location {tmp_path}/\n" + als_root
                    + "\n".join(speichern) + "\n")

    def starten():
        p = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert _warte_auf(lambda: _port_offen(port), 5), "mosquitto startet nicht"
        return p

    proc = starten()
    try:
        empfangen = []
        pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-strom", clean_session=False)
        pager.on_message = lambda c, u, m: empfangen.append(m.payload)
        pager.connect("127.0.0.1", port)
        pager.loop_start()
        pager.subscribe("pager/p01/alarm", 1)
        time.sleep(0.5)
        pager.disconnect()                                    # Pager offline
        pager.loop_stop()

        web = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="web-strom")
        web.connect("127.0.0.1", port)
        web.loop_start()
        info = web.publish("pager/p01/alarm", b'{"msg_id":"20261221-0001"}', qos=1)
        info.wait_for_publish(5)
        assert info.is_published()                            # vom Broker bestätigt
        web.loop_stop()
        time.sleep(1.5)                                       # autosave_interval
        proc.kill()                                           # Stromausfall: kein sauberes Beenden
        proc.wait(5)

        proc = starten()
        pager.reconnect()
        pager.loop_start()
        assert _warte_auf(lambda: empfangen, 5), "Meldung nach Neustart verloren"
        pager.loop_stop()
        pager.disconnect()
    finally:
        proc.kill()
        proc.wait(5)


def _port_offen(port):
    try:
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        return True
    except OSError:
        return False
