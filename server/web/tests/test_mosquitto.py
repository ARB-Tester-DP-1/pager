"""Tests mit der echten MqttBruecke und einem echten Mosquitto.

Die übrigen Tests nutzen einen Ersatz für MQTT und können Fehler im Zusammenspiel mit paho
(Sperren, Threads, Warteschlange) nicht finden. Ohne Mosquitto werden diese Tests
übersprungen; in CI ist PAGER_MOSQUITTO_PFLICHT=1 gesetzt, dann schlagen sie stattdessen fehl.
"""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import types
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
    # erst wenn der Broker das Abo bestätigt hat, kommen Quittungen sicher an; vorher gesendete
    # gehen bei der allerersten Verbindung verloren (in CI einmal passiert)
    assert bruecke.abonniert.wait(10), "Abo nicht bestätigt"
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


# --------------------------------------------------------------------------- W4: Tests, die eingebaute Fehler finden
def test_deadlock_direkt_viele_threads(tmp_path, broker, monkeypatch):
    """Wie im Betrieb unter Last: 4 Threads rufen publish() direkt und ohne Warten auf.
    Findet eine Sperre um client.publish() zuverlässig (der Test über die Website nur manchmal)."""
    _app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    fertig = []

    def senden(n):
        for i in range(500):
            bruecke.publish("pager/p01/alarm", f'{{"i":{i}}}', qos=1, msg_id=f"t{n}-{i}", warten_s=0)
        fertig.append(n)
    threads = [threading.Thread(target=senden, args=(n,), daemon=True) for n in range(4)]
    for t in threads:
        t.start()
    frist = time.monotonic() + 30
    for t in threads:
        t.join(max(0, frist - time.monotonic()))
    haengt = len(fertig) < 4
    try:
        assert not haengt, "publish() hängt (Deadlock)"
    finally:
        if not haengt:
            bruecke.stoppen()


def test_frueher_puback_wird_verbucht(tmp_path):
    """Der PUBACK kann ankommen, bevor publish() die Paket-ID eingetragen hat. Nachgestellt,
    indem _on_publish genau in dieser Lücke aufgerufen wird (ohne Broker, damit nur dieser
    eine Aufruf zählt)."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    bruecke = pager_app.MqttBruecke(db)
    echt = bruecke.client.publish

    def publish_mit_fruehem_puback(*a, **kw):
        info = echt(*a, **kw)
        bruecke._on_publish(bruecke.client, None, info.mid)
        return info
    bruecke.client.publish = publish_mit_fruehem_puback
    msg_id, zeit = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
    bruecke.publish("pager/p01/alarm", "{}", msg_id=msg_id, warten_s=0)
    assert _zustand(db, msg_id) == "gesendet"
    assert not bruecke._mids and not bruecke._frueh


def test_ohne_puback_nicht_bestaetigt(tmp_path, broker, monkeypatch):
    """Broker eingefroren (Verbindung steht noch, aber kein PUBACK): nicht „bestaetigt“."""
    _app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    try:
        msg_id, zeit = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
        broker.proc.send_signal(signal.SIGSTOP)
        try:
            ergebnis = bruecke.publish("pager/p01/alarm", "{}", msg_id=msg_id, warten_s=0.5)
            zustand = _zustand(db, msg_id)      # prüfen, solange der Broker noch eingefroren ist
        finally:
            broker.proc.send_signal(signal.SIGCONT)
        assert ergebnis == "unterwegs" and zustand == "wartet"
        assert _warte_auf(lambda: _zustand(db, msg_id) == "gesendet"), "PUBACK nach dem Auftauen fehlt"
    finally:
        bruecke.stoppen()


def test_broker_weg_wird_erkannt(tmp_path, broker, monkeypatch):
    """Broker beendet: bereit() wird falsch, die Website sendet nicht und sagt das."""
    app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")
    c = _anmelden(app, "anna")
    try:
        broker.stop()
        assert _warte_auf(lambda: not bruecke.bereit(), 5), "Verbindungsabbruch nicht erkannt"
        r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x", "csrf": csrf(c, "/")},
                   follow_redirects=True)
        assert "nicht gesendet" in r.get_data(as_text=True)
        assert _zustaende(db) == ["fehler"]
        broker.start()
        assert _warte_auf(bruecke.bereit, 15), "kein Neuverbinden"
    finally:
        bruecke.stoppen()


def test_neuverbinden_sendet_nicht_doppelt(tmp_path, broker, monkeypatch):
    """Meldung liegt in pahos Warteschlange (Broker weg). Nach dem Neuverbinden sendet paho
    selbst nach; die Website darf sie nicht zusätzlich senden (das tut sie nur nach ihrem Start)."""
    import paho.mqtt.client as mqtt

    empfangen = []
    pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-doppelt", clean_session=False)
    pager.on_message = lambda c, u, m: empfangen.append(m.payload.decode())
    pager.reconnect_delay_set(0.2, 1)
    pager.connect("127.0.0.1", broker.port)
    pager.subscribe("pager/p01/alarm", 1)
    pager.loop_start()
    _app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    bruecke.client.reconnect_delay_set(0.2, 1)
    try:
        time.sleep(0.5)
        broker.stop()
        assert _warte_auf(lambda: not bruecke.bereit(), 5)
        msg_id, zeit = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
        assert bruecke.publish("pager/p01/alarm", pager_app.nutzlast(msg_id, zeit, "normal", "x", None),
                               msg_id=msg_id) == "warteschlange"
        broker.start()
        assert _warte_auf(lambda: _zustand(db, msg_id) == "gesendet", 15)
        assert _warte_auf(lambda: empfangen, 10), "Pager hat nichts bekommen"
        time.sleep(1.5)
        assert sum(msg_id in e for e in empfangen) == 1, empfangen
    finally:
        bruecke.stoppen()
        pager.loop_stop()
        pager.disconnect()


def test_quittung_waehrend_neustart_der_website_geht_nicht_verloren(tmp_path, broker, monkeypatch):
    """Persistente Sitzung (clean_session=False): Quittungen, die ankommen, während die Website
    neu startet, hält der Broker fest und liefert sie danach."""
    import paho.mqtt.client as mqtt

    db = str(tmp_path / "t.db")
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-fest")
    msg_id, _ = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
    bruecke.stoppen()                                       # Website aus
    pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-ack")
    pager.connect("127.0.0.1", broker.port)
    pager.loop_start()
    pager.publish("pager/p01/ack", f'{{"msg_id":"{msg_id}","via":"wlan"}}', qos=1).wait_for_publish(5)
    pager.loop_stop()
    pager.disconnect()
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-fest")
    try:
        assert _warte_auf(lambda: pager_app.db_verbinden(db).execute(
            "SELECT quittiert FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0], 10), \
            "Quittung verloren"
    finally:
        bruecke.stoppen()


def test_nachsenden_nur_beim_ersten_verbinden(tmp_path):
    """Nach dem Start einmal nachsenden; bei jedem späteren Neuverbinden sendet paho seine
    Warteschlange selbst nach, ein zweites Nachsenden der Website wäre doppelt."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    bruecke = pager_app.MqttBruecke(db)
    starts = []
    bruecke._nachsenden = lambda: starts.append(1)
    client = types.SimpleNamespace(subscribe=lambda *a, **k: None)
    ok = types.SimpleNamespace(is_failure=False)
    for _ in range(3):                                  # Start, dann zweimal Neuverbinden
        bruecke._on_connect(client, None, None, ok, None)
    time.sleep(0.2)
    assert starts == [1]


# --------------------------------------------------------------------------- F1: Einstellungen aus der Anleitung
ANLEITUNG = Path(__file__).resolve().parents[3] / "docs" / "ANLEITUNG_C3.md"


def _web_env_aus_anleitung() -> dict:
    """Die ini-Vorlage für /etc/pager/web.env aus ANLEITUNG_C3, Abschnitt 3C."""
    text = ANLEITUNG.read_text()
    start = text.index("**Einstellungen der Website** (`/etc/pager/web.env`")
    block = text[start:].split("```ini", 1)[1].split("```", 1)[0]
    werte = {}
    for zeile in block.splitlines():
        zeile = zeile.strip()
        if zeile and not zeile.startswith("#") and "=" in zeile:
            k, v = zeile.split("=", 1)
            werte[k] = v
    return werte


def _zertifikate_aus_anleitung(ordner: Path) -> str:
    """Führt die openssl-Befehle aus ANLEITUNG_C3, Schritt 3.1, aus (ohne die sudo-Zeilen)."""
    text = ANLEITUNG.read_text()
    block = text[text.index("openssl genrsa -out ca.key"):].split("```", 1)[0]
    block = block.split("# 3.", 1)[0]
    name = re.search(r"^NAME=(\S+)", block, re.M).group(1)
    subprocess.run(["bash", "-e", "-c", block], cwd=ordner, check=True, capture_output=True)
    return name


def test_f1_website_verbindet_sich_mit_werten_aus_der_anleitung(tmp_path, monkeypatch):
    if not MOSQUITTO or not shutil.which("openssl"):
        if os.getenv("PAGER_MOSQUITTO_PFLICHT") == "1":
            pytest.fail("mosquitto/openssl nicht gefunden, in CI aber Pflicht")
        pytest.skip("mosquitto oder openssl fehlt")
    name = _zertifikate_aus_anleitung(tmp_path)
    env = _web_env_aus_anleitung()
    port = _freier_port()
    conf = tmp_path / "tls.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\n"
                    f"cafile {tmp_path}/ca.crt\ncertfile {tmp_path}/server.crt\nkeyfile {tmp_path}/server.key\n"
                    + ("user root\n" if os.geteuid() == 0 else ""))
    proc = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert _warte_auf(lambda: _port_offen(port), 5), "mosquitto mit TLS startet nicht"
        # /etc/hosts aus der Anleitung nachbilden: der DynDNS-Name zeigt auf den Pi selbst
        echt = socket.getaddrinfo
        monkeypatch.setattr(socket, "getaddrinfo",
                            lambda host, *a, **k: echt("127.0.0.1" if host == name else host, *a, **k))
        monkeypatch.setenv("MQTT_HOST", env["MQTT_HOST"])
        monkeypatch.setenv("MQTT_PORT", str(port))
        monkeypatch.setenv("MQTT_CA", str(tmp_path / "ca.crt"))
        monkeypatch.setenv("MQTT_CLIENT_ID", "web-tls-" + uuid.uuid4().hex[:6])
        monkeypatch.delenv("MQTT_USER", raising=False)
        app = pager_app.create_app({"DB": str(tmp_path / "t.db"), "TESTING": True, "SECRET_KEY": "x" * 32})
        bruecke = app.extensions["mqtt"]
        try:
            assert bruecke.verbunden.wait(10), f"keine TLS-Verbindung mit MQTT_HOST={env['MQTT_HOST']}"
        finally:
            bruecke.stoppen()
        # die Anleitung sagt an dieser Stelle, wie der Name auf den Pi zeigt
        assert "/etc/hosts" in ANLEITUNG.read_text().split("**Einstellungen der Website**", 1)[1][:2500]
    finally:
        proc.kill()
        proc.wait(5)


def test_f1_platzhalter_aus_der_anleitung_verhindert_den_start(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", _web_env_aus_anleitung()["SECRET_KEY"])
    with pytest.raises(SystemExit):
        pager_app.create_app({"DB": str(tmp_path / "t.db")}, mqtt=object())


# --------------------------------------------------------------------------- F2, F3: Datenbank kurz gesperrt
def _einmal_gesperrt(monkeypatch, name):
    """Die Funktion pager_app.<name> wirft beim ersten Aufruf „database is locked“."""
    echt = getattr(pager_app, name)
    aufrufe = []

    def ersatz(*a, **k):
        aufrufe.append(1)
        if len(aufrufe) == 1:
            raise pager_app.sqlite3.OperationalError("database is locked")
        return echt(*a, **k)
    monkeypatch.setattr(pager_app, name, ersatz)
    return aufrufe


def test_f2_quittung_bei_gesperrter_datenbank_wird_nachgetragen(tmp_path, broker, monkeypatch):
    import paho.mqtt.client as mqtt

    _app, bruecke, db = _website(tmp_path, broker, monkeypatch)
    try:
        msg_id, _ = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
        aufrufe = _einmal_gesperrt(monkeypatch, "verarbeite_eingang")
        pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-f2")
        pager.connect("127.0.0.1", broker.port)
        pager.loop_start()
        pager.publish("pager/p01/ack", f'{{"msg_id":"{msg_id}","via":"wlan"}}', qos=1).wait_for_publish(5)
        pager.loop_stop()
        pager.disconnect()
        assert _warte_auf(lambda: pager_app.db_verbinden(db).execute(
            "SELECT quittiert FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0], 10), \
            "Quittung nach der Sperre nicht gespeichert"
        assert len(aufrufe) >= 2 and bruecke.bereit()
    finally:
        bruecke.stoppen()


def test_f2_kaputte_daten_werden_nicht_wiederholt(tmp_path, monkeypatch):
    """Kaputte Daten (hier: ValueError beim Verarbeiten) werden verworfen, nicht eingereiht."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    bruecke = pager_app.MqttBruecke(db)
    aufrufe = []

    def kaputt(*a, **k):
        aufrufe.append(1)
        raise ValueError("kaputt")
    monkeypatch.setattr(pager_app, "verarbeite_eingang", kaputt)
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 1}))
    time.sleep(0.2)
    assert aufrufe == [1] and not bruecke._ws and bruecke._arbeiter is None


def test_f3_nachsenden_ueberlebt_gesperrte_datenbank(tmp_path, broker, monkeypatch):
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    jung, _ = pager_app.meldung_anlegen(db, "p01", "hoch", "Jung", "anna")
    alt, _ = pager_app.meldung_anlegen(db, "p01", "normal", "Alt", "anna")
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE nachrichten SET gesendet = ? WHERE msg_id = ?",
                    ((pager_app.dt.datetime.now().astimezone() - pager_app.dt.timedelta(minutes=30))
                     .isoformat(timespec="seconds"), alt))
    aufrufe = _einmal_gesperrt(monkeypatch, "wartende_uebernehmen")
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db)
    try:
        assert _warte_auf(lambda: _zustand(db, jung) == "gesendet" and _zustand(db, alt) == "fehler", 15), \
            (_zustand(db, jung), _zustand(db, alt))
        assert len(aufrufe) >= 2
    finally:
        bruecke.stoppen()


# --------------------------------------------------------------------------- G3, G4: Wiederholungen der Reihe nach
def _bruecke_mit_sperre(tmp_path, monkeypatch, fehlschlaege):
    """Brücke ohne Broker; verarbeite_eingang wirft die ersten `fehlschlaege` Male
    „database is locked“, Wartezeiten sind auf Millisekunden verkürzt."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    echt = pager_app.verarbeite_eingang
    zaehler = [0]

    def gesperrt(*a, **k):
        zaehler[0] += 1
        if zaehler[0] <= fehlschlaege:
            raise pager_app.sqlite3.OperationalError("database is locked")
        return echt(*a, **k)
    monkeypatch.setattr(pager_app, "verarbeite_eingang", gesperrt)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 0.05)
    return db, pager_app.MqttBruecke(db), zaehler


def _status(db):
    with pager_app.db_verbinden(db) as con:
        z = con.execute("SELECT status_json, zuletzt FROM geraete WHERE id = 'p01'").fetchone()
    return (json.loads(z["status_json"]) if z["status_json"] else {}), z["zuletzt"]


def _nachricht(thema, daten, retain=0):
    return types.SimpleNamespace(topic=thema, payload=json.dumps(daten).encode(), retain=retain)


def test_g3_wiederholter_alter_status_ueberschreibt_den_neuen_nicht(tmp_path, monkeypatch):
    db, bruecke, _ = _bruecke_mit_sperre(tmp_path, monkeypatch, fehlschlaege=1)
    zeiten = iter(["2026-12-22T00:00:01+01:00", "2026-12-22T00:00:02+01:00"]
                  + [f"2026-12-22T00:05:{i:02d}+01:00" for i in range(60)])
    monkeypatch.setattr(pager_app, "jetzt", lambda: next(zeiten))
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 80}))   # scheitert
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 15}))
    assert _warte_auf(lambda: _status(db)[0].get("battery_pct") == 15, 5)
    time.sleep(0.3)                                       # eine späte Wiederholung dürfte jetzt kommen
    status, zuletzt = _status(db)
    assert status["battery_pct"] == 15, "alter Status hat den neuen überschrieben"
    assert zuletzt == "2026-12-22T00:00:02+01:00", "Zeit des Speicherns statt des Empfangs"


def test_g3_wiederholung_behaelt_retained(tmp_path, monkeypatch):
    db, bruecke, _ = _bruecke_mit_sperre(tmp_path, monkeypatch, fehlschlaege=1)
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE geraete SET zuletzt = '2026-12-01T10:00:00+01:00' WHERE id = 'p01'")
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 40}, retain=1))
    assert _warte_auf(lambda: _status(db)[0].get("battery_pct") == 40, 5)
    assert _status(db)[1] == "2026-12-01T10:00:00+01:00"


def test_g3_quittung_mit_empfangszeit(tmp_path, monkeypatch):
    db, bruecke, _ = _bruecke_mit_sperre(tmp_path, monkeypatch, fehlschlaege=3)
    msg_id, _ = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
    t0 = time.monotonic()        # Uhr, die je 50 ms eine „Sekunde“ weiterzählt
    monkeypatch.setattr(pager_app, "jetzt",
                        lambda: f"2026-12-22T00:00:{int((time.monotonic() - t0) * 20):02d}+01:00")
    bruecke._on_message(None, None, _nachricht("pager/p01/ack", {"msg_id": msg_id, "via": "wlan"}))
    assert _warte_auf(lambda: pager_app.db_verbinden(db).execute(
        "SELECT quittiert FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0], 5), \
        "nach 3 Fehlschlägen nicht gespeichert"
    assert pager_app.db_verbinden(db).execute(
        "SELECT quittiert FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0] == "2026-12-22T00:00:00+01:00"


def test_g4_viele_fehler_ein_thread(tmp_path, monkeypatch):
    db, bruecke, _ = _bruecke_mit_sperre(tmp_path, monkeypatch, fehlschlaege=10 ** 9)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 30)   # Wiederholung hängt fest
    vorher = threading.active_count()
    for i in range(500):
        bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": i % 100}))
    time.sleep(0.2)
    assert threading.active_count() - vorher <= 1, threading.active_count() - vorher


# --------------------------------------------------------------------------- H5: Warteschlange genauer prüfen
def _bruecke_mit_fehlern(tmp_path, monkeypatch, scheitern):
    """verarbeite_eingang wirft „database is locked“, wenn scheitern(nummer, payload) wahr ist."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    echt = pager_app.verarbeite_eingang
    zaehler = [0]

    def vielleicht(db_pfad, topic, payload, **k):
        zaehler[0] += 1
        if scheitern(zaehler[0], payload):
            raise pager_app.sqlite3.OperationalError("database is locked")
        return echt(db_pfad, topic, payload, **k)
    monkeypatch.setattr(pager_app, "verarbeite_eingang", vielleicht)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 0.02)
    return db, pager_app.MqttBruecke(db)


def test_h5_arbeiter_startet_auch_beim_zweiten_mal(tmp_path, monkeypatch):
    db, bruecke = _bruecke_mit_fehlern(tmp_path, monkeypatch, lambda n, p: n in (1, 3))
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 50}))   # 1 scheitert, 2 klappt
    assert _warte_auf(lambda: _status(db)[0].get("battery_pct") == 50 and bruecke._arbeiter is None, 5)
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 40}))   # 3 scheitert, 4 klappt
    assert _warte_auf(lambda: _status(db)[0].get("battery_pct") == 40, 5), "zweite Sperre: nichts gespeichert"


def test_h5_schlange_hat_eine_grenze(tmp_path, monkeypatch):
    db, bruecke = _bruecke_mit_fehlern(tmp_path, monkeypatch, lambda n, p: True)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 30)
    for i in range(pager_app.MAX_WARTESCHLANGE + 200):
        bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": i % 100}))
    assert len(bruecke._ws) <= pager_app.MAX_WARTESCHLANGE


def test_h5_arbeiter_gibt_auf_und_macht_weiter(tmp_path, monkeypatch):
    db, bruecke = _bruecke_mit_fehlern(tmp_path, monkeypatch, lambda n, p: b"99" in p)   # dieser scheitert immer
    monkeypatch.setattr(pager_app, "MAX_WIEDERHOLUNGEN", 3)
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 99}))
    bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": 42}))
    assert _warte_auf(lambda: _status(db)[0].get("battery_pct") == 42, 5), "Arbeiter hängt am kaputten Auftrag"


# --------------------------------------------------------------------------- H1: Bestätigung erst nach dem Speichern
def _quittung_senden(broker, msg_id, nutzlast=None):
    import paho.mqtt.client as mqtt
    pager = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="pager-h1-" + uuid.uuid4().hex[:4])
    pager.connect("127.0.0.1", broker.port)
    pager.loop_start()
    pager.publish("pager/p01/ack", nutzlast or f'{{"msg_id":"{msg_id}","via":"wlan"}}', qos=1).wait_for_publish(5)
    pager.loop_stop()
    pager.disconnect()


def _quittiert(db, msg_id):
    with pager_app.db_verbinden(db) as con:
        return con.execute("SELECT quittiert FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()[0]


def test_h1_wartende_quittung_uebersteht_neustart(tmp_path, broker, monkeypatch):
    """Datenbank gesperrt, die Quittung wartet in der Schlange, dann endet die Website. Weil sie
    die Quittung beim Broker noch nicht bestätigt hat, liefert er sie nach dem Neustart erneut."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    msg_id, _ = pager_app.meldung_anlegen(db, "p01", "normal", "x", "anna")
    echt = pager_app.verarbeite_eingang

    def immer_gesperrt(*a, **k):
        raise pager_app.sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(pager_app, "verarbeite_eingang", immer_gesperrt)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 30)
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-h1")
    _quittung_senden(broker, msg_id)
    assert _warte_auf(lambda: len(bruecke._ws) == 1, 5)
    bruecke.stoppen()                                    # Website endet, Quittung nur im Speicher
    monkeypatch.setattr(pager_app, "verarbeite_eingang", echt)
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-h1")
    try:
        assert _warte_auf(lambda: _quittiert(db, msg_id), 10), "Quittung nach Neustart verloren"
    finally:
        bruecke.stoppen()


def test_h1_kaputte_quittung_wird_trotzdem_bestaetigt(tmp_path, broker, monkeypatch):
    """Verworfene kaputte Daten werden beim Broker bestätigt, sonst kämen sie nach jedem
    Neustart wieder."""
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, ["p01"])
    echt = pager_app.verarbeite_eingang

    def wirft(*a, **k):                                   # Fehler beim Verarbeiten, kein Sperrfehler
        raise ValueError("kaputt")
    monkeypatch.setattr(pager_app, "verarbeite_eingang", wirft)
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-h1b")
    _quittung_senden(broker, None, nutzlast=b'{"msg_id":"20261222-0001"}')
    time.sleep(0.5)
    bruecke.stoppen()
    gesehen = []
    monkeypatch.setattr(pager_app, "verarbeite_eingang", lambda *a, **k: gesehen.append(a[1]) or echt(*a, **k))
    _app, bruecke, _ = _website(tmp_path, broker, monkeypatch, db=db, client_id="web-h1b")
    try:
        time.sleep(1)
        assert gesehen == [], f"kaputte Quittung erneut zugestellt: {gesehen}"
    finally:
        bruecke.stoppen()


def test_h1_volle_schlange_behaelt_quittungen_und_neuesten_status(tmp_path, monkeypatch):
    db, bruecke = _bruecke_mit_fehlern(tmp_path, monkeypatch, lambda n, p: True)
    monkeypatch.setattr(pager_app, "_wartezeit", lambda versuch: 30)
    for i in range(pager_app.MAX_WARTESCHLANGE + 1):
        bruecke._on_message(None, None, _nachricht("pager/p01/status", {"battery_pct": i % 100, "n": i}))
    bruecke._on_message(None, None, _nachricht("pager/p01/ack", {"msg_id": "20261222-0001"}))
    arten = [e[0][1].split("/")[-1] for e in bruecke._ws]
    assert "ack" in arten, "Quittung bei voller Schlange verworfen"
    status = [json.loads(e[0][2]) for e in bruecke._ws if e[0][1].endswith("/status")]
    assert status[-1]["n"] == pager_app.MAX_WARTESCHLANGE, "neuester Status fehlt"
