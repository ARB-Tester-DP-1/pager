"""Tests zu den Review-Punkten A1–A4 und B6–B7. Sie schlugen vor den Korrekturen fehl."""
import concurrent.futures as cf
import json
import re
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402
from test_app import FakeMqtt, anmelden, csrf  # noqa: E402

FIRMWARE = Path(__file__).resolve().parents[3] / "firmware" / "src" / "main.cpp"


@pytest.fixture
def umgebung(tmp_path):
    db = str(tmp_path / "t.db")
    mqtt = FakeMqtt()
    app = pager_app.create_app({"DB": db, "TESTING": True, "SECRET_KEY": "x"}, mqtt=mqtt)
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort", admin=True)
    return app, mqtt, db


def zeile(db, msg_id):
    with pager_app.db_verbinden(db) as con:
        return con.execute("SELECT * FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()


# --------------------------------------------------------------------------- A1 Puffergröße
def test_a1_groesste_meldung_passt_in_den_firmware_puffer(umgebung):
    """Größte erlaubte Einsatzmeldung: 160 Zeichen, nur Zeichen, die in UTF-8 bzw. JSON
    2 Byte brauchen (Umlaute, Anführungszeichen), alle Felder belegt."""
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    # 5 Felder, 4 Zeilenumbrüche, 1 Doppelpunkt: 31 + 31 + 31 + 31 + 31 Zeichen + 5 = 160
    felder = {k: ('Ä"' * 16)[:31] for k in ("gruppe", "stufe", "ort", "beschreibung", "zusatz")}
    c.post("/senden", data={"geraet": "p01", "prio": "hoch", "art": "einsatz", **felder,
                            "csrf": csrf(c, "/")})
    topic, nutzlast, _ = mqtt.gesendet[-1]
    assert len(nutzlast["text"]) == pager_app.MAX_TEXT
    roh = json.dumps(nutzlast, ensure_ascii=False).encode()
    # MQTT-PUBLISH: Festkopf (1) + Restlänge (bis 2) + Themenlänge (2) + Thema + Paket-ID (2) + Nutzlast
    paket = 1 + 2 + 2 + len(topic.encode()) + 2 + len(roh)
    puffer = int(re.search(r"#define MQTT_PUFFER\s+(\d+)", FIRMWARE.read_text()).group(1))
    assert "setBufferSize(MQTT_PUFFER)" in FIRMWARE.read_text()
    assert paket <= puffer, f"Paket {paket} Byte > Puffer {puffer} Byte"
    assert paket * 1.5 <= puffer  # Reserve für längere Geräte-IDs und künftige Felder


# --------------------------------------------------------------------------- A2 ehrlicher Status
def test_a2_ohne_broker_nicht_gesendet_und_neue_id_je_versuch(umgebung):
    app, mqtt, db = umgebung
    mqtt.verbunden.clear()
    c = app.test_client()
    anmelden(c)
    for text in ("Text A", "Text B korrigiert"):
        r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": text,
                                    "csrf": csrf(c, "/")}, follow_redirects=True)
        assert "nicht gesendet" in r.get_data(as_text=True)
    assert mqtt.gesendet == []                     # nichts in irgendeine Warteschlange gelegt
    with pager_app.db_verbinden(db) as con:
        zeilen = con.execute("SELECT msg_id, zustand FROM nachrichten ORDER BY msg_id").fetchall()
    assert [z["zustand"] for z in zeilen] == ["fehler", "fehler"]
    assert len({z["msg_id"] for z in zeilen}) == 2  # jeder Versuch eigene ID
    assert "nicht gesendet" in c.get("/verlauf").get_data(as_text=True)


def test_a2_warteschlange_und_spaetere_bestaetigung(umgebung):
    app, mqtt, db = umgebung
    mqtt.antwort = "warteschlange"                  # Verbindung bricht genau beim Senden ab
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x",
                                "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "nachgesendet" in r.get_data(as_text=True)
    msg_id = mqtt.gesendet[0][1]["msg_id"]
    assert zeile(db, msg_id)["zustand"] == "wartet"
    pager_app.zustellung_bestaetigt(db, msg_id)     # PUBACK vom Broker kommt später
    assert zeile(db, msg_id)["zustand"] == "gesendet"


def test_a2_gespeichert_vor_dem_senden(umgebung):
    """Die Meldung steht schon in der Datenbank, wenn publish aufgerufen wird."""
    app, mqtt, db = umgebung
    gesehen = {}

    def publish(topic, payload, qos=1, msg_id=None):
        gesehen["zeile"] = zeile(db, msg_id)
        return "unterwegs"
    mqtt.publish = publish
    c = app.test_client()
    anmelden(c)
    c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x", "csrf": csrf(c, "/")})
    assert gesehen["zeile"] is not None and gesehen["zeile"]["zustand"] == "wartet"


# --------------------------------------------------------------------------- A3 parallele IDs
def test_a3_parallel_eindeutige_ids_ohne_fehler(umgebung):
    app, mqtt, _ = umgebung
    lock = threading.Lock()
    alt = mqtt.publish

    def publish(*a, **kw):
        with lock:
            return alt(*a, **kw)
    mqtt.publish = publish

    def senden(i):
        cl = app.test_client()
        anmelden(cl)
        return cl.post("/senden", data={"geraet": "p01", "prio": "normal", "text": f"t{i}",
                                        "csrf": csrf(cl, "/")}).status_code
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(senden, range(8)))
    ids = [n["msg_id"] for _, n, _ in mqtt.gesendet]
    assert codes == [302] * 8
    assert len(ids) == 8 and len(set(ids)) == 8


def test_a3_luecke_in_der_nummerierung(umgebung):
    """Nach dem Löschen einer Zeile darf keine ID doppelt vergeben werden (COUNT wäre falsch)."""
    _, _, db = umgebung
    a, _ = pager_app.meldung_anlegen(db, "p01", "normal", "a", "anna")
    b, _ = pager_app.meldung_anlegen(db, "p01", "normal", "b", "anna")
    with pager_app.db_verbinden(db) as con:
        con.execute("DELETE FROM nachrichten WHERE msg_id = ?", (a,))
    c, _ = pager_app.meldung_anlegen(db, "p01", "normal", "c", "anna")
    assert c != b


# --------------------------------------------------------------------------- A4 retained Status
def test_a4_gespeicherter_status_macht_nicht_online(umgebung):
    app, _, db = umgebung
    alt = "2026-12-01T10:00:00+01:00"
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE geraete SET zuletzt = ? WHERE id = 'p01'", (alt,))
    pager_app.verarbeite_eingang(db, "pager/p01/status", b'{"battery_pct":40}', retained=True)
    with pager_app.db_verbinden(db) as con:
        z = con.execute("SELECT * FROM geraete WHERE id = 'p01'").fetchone()
    assert z["zuletzt"] == alt and json.loads(z["status_json"])["battery_pct"] == 40
    pager_app.verarbeite_eingang(db, "pager/p01/status", b'{"battery_pct":41}', retained=False)
    with pager_app.db_verbinden(db) as con:
        assert con.execute("SELECT zuletzt FROM geraete WHERE id='p01'").fetchone()[0] != alt


# --------------------------------------------------------------------------- B6 SECRET_KEY
@pytest.mark.parametrize("schluessel", ["bitte-aendern", "kurz", "change-me"])
def test_b6_unsicherer_schluessel_wird_abgelehnt(tmp_path, monkeypatch, schluessel):
    monkeypatch.setenv("SECRET_KEY", schluessel)
    with pytest.raises(SystemExit):
        pager_app.create_app({"DB": str(tmp_path / "t.db")}, mqtt=FakeMqtt())


def test_b6_ohne_schluessel_zufaellig(tmp_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    app = pager_app.create_app({"DB": str(tmp_path / "t.db")}, mqtt=FakeMqtt())
    assert len(app.config["SECRET_KEY"]) >= 32


# --------------------------------------------------------------------------- B7 Passwortraten, Rollen
def test_b7_sperre_nach_fehlversuchen(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    for _ in range(pager_app.MAX_FEHLVERSUCHE):
        anmelden(c, "falsch")
    r = anmelden(c)                                    # richtiges Passwort, aber gesperrt
    assert r.status_code == 429 or "Zu viele" in r.get_data(as_text=True)
    assert c.get("/").status_code == 302


def test_b7_nur_admins_verwalten_benutzer(umgebung):
    app, _, db = umgebung
    pager_app.benutzer_anlegen(db, "ben", "noch-ein-passwort")       # kein Admin
    ben = app.test_client()
    ben.post("/login", data={"name": "ben", "passwort": "noch-ein-passwort", "csrf": csrf(ben)})
    assert ben.post("/benutzer/anna/loeschen", data={"csrf": csrf(ben, "/benutzer")}).status_code == 403
    assert ben.post("/benutzer/neu", data={"name": "x", "passwort": "y" * 12, "passwort2": "y" * 12,
                                           "csrf": csrf(ben, "/benutzer")}).status_code == 403
    # eigenes Passwort ändern darf jeder
    r = ben.post("/benutzer/passwort", data={"alt": "noch-ein-passwort", "neu": "z" * 12, "neu2": "z" * 12,
                                             "csrf": csrf(ben, "/benutzer")}, follow_redirects=True)
    assert "Passwort geändert" in r.get_data(as_text=True)


def test_b7_letzter_admin_bleibt(umgebung):
    _, _, db = umgebung
    with pytest.raises(ValueError):
        pager_app.admin_setzen(db, "anna", False)
