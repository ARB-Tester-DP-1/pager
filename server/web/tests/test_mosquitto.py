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
                    f"persistence true\npersistence_location {tmp_path}/\n")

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


def _website(tmp_path, broker, monkeypatch, db=None):
    monkeypatch.setenv("MQTT_HOST", "127.0.0.1")
    monkeypatch.setenv("MQTT_PORT", str(broker.port))
    monkeypatch.setenv("MQTT_CLIENT_ID", "test-" + uuid.uuid4().hex[:8])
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
