"""Tests für die Website, ohne echten MQTT-Broker."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402


class FakeMqtt:
    def __init__(self, ok=True):
        self.gesendet, self.ok = [], ok

    def publish(self, topic, payload, qos=1):
        self.gesendet.append((topic, json.loads(payload), qos))
        return self.ok


@pytest.fixture
def umgebung(tmp_path):
    db = str(tmp_path / "t.db")
    mqtt = FakeMqtt()
    app = pager_app.create_app({"DB": db, "TESTING": True, "SECRET_KEY": "x"}, mqtt=mqtt)
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")
    return app, mqtt, db


def csrf(client, pfad="/login"):
    html = client.get(pfad).get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def anmelden(client, pw="geheimes-passwort"):
    return client.post("/login", data={"name": "anna", "passwort": pw, "csrf": csrf(client)})


def test_ohne_login_umgeleitet(umgebung):
    app, _, _ = umgebung
    r = app.test_client().get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_falsches_passwort(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    r = anmelden(c, "falsch")
    assert "falsch" in r.get_data(as_text=True)
    assert c.get("/").status_code == 302


def test_ohne_csrf_abgelehnt(umgebung):
    app, _, _ = umgebung
    r = app.test_client().post("/login", data={"name": "anna", "passwort": "geheimes-passwort"})
    assert r.status_code == 400


def test_senden_und_quittung(umgebung):
    app, mqtt, db = umgebung
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "hoch", "text": "Hallo äöü",
                                "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "Gesendet an p01" in r.get_data(as_text=True)
    topic, nutzlast, qos = mqtt.gesendet[0]
    assert topic == "pager/p01/alarm" and qos == 1
    assert nutzlast["text"] == "Hallo äöü" and nutzlast["prio"] == "hoch"
    assert re.fullmatch(r"\d{8}-0001", nutzlast["msg_id"])

    # Quittung vom Pager kommt an
    pager_app.verarbeite_eingang(db, "pager/p01/ack",
                                 json.dumps({"msg_id": nutzlast["msg_id"], "via": "wlan"}).encode())
    assert "quittiert" in c.get("/verlauf").get_data(as_text=True)


def test_msg_id_zaehlt_hoch(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    for _ in range(3):
        c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x", "csrf": csrf(c, "/")})
    ids = [n["msg_id"][-4:] for _, n, _ in mqtt.gesendet]
    assert ids == ["0001", "0002", "0003"]


@pytest.mark.parametrize("daten", [
    {"geraet": "gibtsnicht", "prio": "normal", "text": "x"},
    {"geraet": "p01", "prio": "egal", "text": "x"},
    {"geraet": "p01", "prio": "normal", "text": ""},
    {"geraet": "p01", "prio": "normal", "text": "x" * 161},
])
def test_ungueltige_eingaben(umgebung, daten):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    c.post("/senden", data={**daten, "csrf": csrf(c, "/")})
    assert mqtt.gesendet == []


def test_broker_weg(tmp_path):
    db = str(tmp_path / "t.db")
    app = pager_app.create_app({"DB": db, "SECRET_KEY": "x"}, mqtt=FakeMqtt(ok=False))
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x",
                                "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "nicht gesendet" in r.get_data(as_text=True)
    assert "Noch keine Nachrichten" in c.get("/verlauf").get_data(as_text=True)


def test_status_und_muell(umgebung):
    app, _, db = umgebung
    pager_app.verarbeite_eingang(db, "pager/p01/status",
                                 b'{"battery_v":3.9,"battery_pct":75,"rssi":-80,"lte":true,"fw":"0.1.0"}')
    pager_app.verarbeite_eingang(db, "pager/p01/status", b"[1,2,3]")   # ignoriert
    pager_app.verarbeite_eingang(db, "pager/p01/ack", b"kein json")    # ignoriert
    c = app.test_client()
    anmelden(c)
    html = c.get("/geraete").get_data(as_text=True)
    assert "75 %" in html and "-80 dBm" in html


def test_offene_weiterleitung_verhindert(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    tok = csrf(c)
    r = c.post("/login?weiter=//boese.example", data={"name": "anna", "passwort": "geheimes-passwort", "csrf": tok})
    assert r.headers["Location"] == "/"


def test_kurzes_passwort(tmp_path):
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, [])
    with pytest.raises(ValueError):
        pager_app.benutzer_anlegen(db, "x", "kurz")
