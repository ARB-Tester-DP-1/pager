"""Tests für die Website, ohne echten MQTT-Broker."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402


class FakeMqtt:
    """Ersatz für MqttBruecke. ok=False: keine Verbindung zum Broker."""

    def __init__(self, ok=True):
        import threading
        self.gesendet = []
        self.verbunden = threading.Event()
        if ok:
            self.verbunden.set()
        self.antwort = "bestaetigt"

    def publish(self, topic, payload, qos=1, msg_id=None, warten_s=1.0):
        self.gesendet.append((topic, json.loads(payload), qos))
        return self.antwort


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
    html = c.get("/verlauf").get_data(as_text=True)
    assert '<span class="etikett gruen">quittiert</span>' in html and "über WLAN" in html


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
    assert "etikett rot\">nicht gesendet" in c.get("/verlauf").get_data(as_text=True)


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


# --------------------------------------------------------------------------- Geräte (#25, #17)
def post(c, pfad, daten, seite="/geraete"):
    return c.post(pfad, data={**daten, "csrf": csrf(c, seite)}, follow_redirects=True).get_data(as_text=True)


def test_geraet_anlegen_umbenennen_loeschen(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    assert "Gerät p02 angelegt" in post(c, "/geraete/neu", {"id": "P02", "bezeichnung": "Küche"})
    assert "Küche" in c.get("/").get_data(as_text=True)          # erscheint im Senden-Formular
    assert "gibt es schon" in post(c, "/geraete/neu", {"id": "p02"})
    assert "umbenannt" in post(c, "/geraete/p02/umbenennen", {"bezeichnung": "Flur"})
    assert "Flur" in c.get("/geraete").get_data(as_text=True)
    assert "gelöscht" in post(c, "/geraete/p02/loeschen", {})
    assert "Unbekanntes Gerät" in post(c, "/geraete/p02/loeschen", {})


@pytest.mark.parametrize("gid", ["", "p/01", "p+", "#", "a" * 17, "ä1"])
def test_geraet_ungueltige_id(umgebung, gid):
    app, _, db = umgebung
    c = app.test_client()
    anmelden(c)
    assert "Geräte-ID" in post(c, "/geraete/neu", {"id": gid})


def test_geraet_mit_verlauf_bleibt(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    anmelden(c)
    c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x", "csrf": csrf(c, "/")})
    assert "bleibt erhalten" in post(c, "/geraete/p01/loeschen", {})


def test_bezeichnung_zu_lang(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    anmelden(c)
    assert "höchstens" in post(c, "/geraete/p01/umbenennen", {"bezeichnung": "x" * 41})


def test_status_online_offline_akku(umgebung):
    app, _, db = umgebung
    pager_app.verarbeite_eingang(db, "pager/p01/status",
                                 b'{"battery_v":3.5,"battery_pct":12,"rssi":-70,"lte":false,"fw":"0.2.0"}')
    c = app.test_client()
    anmelden(c)
    html = c.get("/geraete").get_data(as_text=True)
    assert '<span class="etikett gruen">online</span>' in html and "gerade eben" in html
    assert '<span class="warnung">12 %</span>' in html and "WLAN" in html
    # 2 Stunden alt → offline
    with pager_app.db_verbinden(db) as con:
        alt = (pager_app.dt.datetime.now().astimezone() - pager_app.dt.timedelta(hours=2)).isoformat()
        con.execute("UPDATE geraete SET zuletzt = ? WHERE id = 'p01'", (alt,))
    html = c.get("/geraete").get_data(as_text=True)
    assert '<span class="etikett grau">offline</span>' in html and "vor 2 h" in html


def test_status_unbekanntes_thema_und_id(umgebung):
    _, _, db = umgebung
    pager_app.verarbeite_eingang(db, "pager/Bö se/status", b'{"battery_pct":1}')
    pager_app.verarbeite_eingang(db, "pager/p09/irgendwas", b'{"a":1}')
    with pager_app.db_verbinden(db) as con:
        ids = [z[0] for z in con.execute("SELECT id FROM geraete")]
    assert ids == ["p01"]


@pytest.mark.parametrize("minuten,text", [(None, "nie"), (0.5, "gerade eben"), (5, "vor 5 min"),
                                          (180, "vor 3 h"), (3 * 1440, "vor 3 Tagen")])
def test_alter_text(minuten, text):
    assert pager_app.alter_text(minuten) == text


def test_alter_minuten_kaputt():
    assert pager_app.alter_minuten("kein datum") is None


# --------------------------------------------------------------------------- Benutzer (#25)
def test_benutzer_anlegen_und_loeschen(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    anmelden(c)
    pw = {"passwort": "noch-ein-passwort", "passwort2": "noch-ein-passwort"}
    assert "Benutzer ben angelegt" in post(c, "/benutzer/neu", {"name": "ben", **pw}, "/benutzer")
    assert "gibt es schon" in post(c, "/benutzer/neu", {"name": "ben", **pw}, "/benutzer")
    assert "stimmen nicht" in post(c, "/benutzer/neu", {"name": "cara", "passwort": "a" * 12,
                                                        "passwort2": "b" * 12}, "/benutzer")
    assert "Name:" in post(c, "/benutzer/neu", {"name": "x y", **pw}, "/benutzer")
    assert "mindestens" in post(c, "/benutzer/neu", {"name": "cara", "passwort": "kurz",
                                                     "passwort2": "kurz"}, "/benutzer")
    assert "eigenen Zugang" in post(c, "/benutzer/anna/loeschen", {}, "/benutzer")
    assert "Benutzer ben gelöscht" in post(c, "/benutzer/ben/loeschen", {}, "/benutzer")


def test_geloeschter_benutzer_fliegt_raus(umgebung):
    app, _, db = umgebung
    pager_app.benutzer_anlegen(db, "ben", "noch-ein-passwort")
    anna, ben = app.test_client(), app.test_client()
    anmelden(anna)
    ben.post("/login", data={"name": "ben", "passwort": "noch-ein-passwort", "csrf": csrf(ben)})
    assert ben.get("/").status_code == 200
    post(anna, "/benutzer/ben/loeschen", {}, "/benutzer")
    assert ben.get("/").status_code == 302


def test_passwort_aendern(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    anmelden(c)
    assert "falsch" in post(c, "/benutzer/passwort", {"alt": "nein", "neu": "x" * 12, "neu2": "x" * 12}, "/benutzer")
    assert "stimmen nicht" in post(c, "/benutzer/passwort",
                                   {"alt": "geheimes-passwort", "neu": "x" * 12, "neu2": "y" * 12}, "/benutzer")
    assert "Passwort geändert" in post(c, "/benutzer/passwort",
                                       {"alt": "geheimes-passwort", "neu": "neues-passwort!", "neu2": "neues-passwort!"},
                                       "/benutzer")
    neu = app.test_client()
    assert anmelden(neu, "geheimes-passwort").status_code == 200       # altes geht nicht mehr
    assert anmelden(neu, "neues-passwort!").status_code == 302


def test_verwaltung_braucht_login_und_csrf(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    assert c.get("/benutzer").status_code == 302
    anmelden(c)
    assert c.post("/benutzer/neu", data={"name": "x"}).status_code == 400
    assert c.post("/geraete/neu", data={"id": "p05"}).status_code == 400


# --------------------------------------------------------------------------- Einsatzmeldung
EINSATZ = {"gruppe": "Gemeinde Musterstadt", "stufe": "B2 Brand 2 Zimmerbrand", "ort": "Musterstraße 1",
           "beschreibung": "Mehrfamilienhaus", "zusatz": "keine Personen in Gefahr"}


def test_einsatz_geordnet_senden(umgebung):
    app, mqtt, db = umgebung
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "hoch", "art": "einsatz", **EINSATZ,
                                "csrf": csrf(c, "/?art=einsatz")}, follow_redirects=True)
    assert "Gesendet an p01" in r.get_data(as_text=True)
    _, n, _ = mqtt.gesendet[0]
    assert n["text"] == ("Gemeinde Musterstadt:\nB2 Brand 2 Zimmerbrand\nMusterstraße 1\n"
                         "Mehrfamilienhaus\nkeine Personen in Gefahr")
    assert n["einsatz"] == EINSATZ and n["prio"] == "hoch"
    # zuletzt benutzte Werte werden als Vorschlag angeboten
    html = c.get("/?art=einsatz").get_data(as_text=True)
    assert '<option value="Gemeinde Musterstadt">' in html


def test_einsatz_ohne_pflichtfelder(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "hoch", "art": "einsatz", "gruppe": "G",
                                "ort": "X", "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "Stufe und Ort" in r.get_data(as_text=True) and mqtt.gesendet == []


def test_einsatz_leere_felder_und_doppelpunkt():
    assert pager_app.einsatz_text({"gruppe": "G:", "stufe": "S", "ort": "O", "zusatz": ""}) == "G:\nS\nO"
    assert pager_app.einsatz_text({"stufe": "  B1   Brand ", "ort": "O"}) == "B1 Brand\nO"


def test_einsatz_zu_lang(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "hoch", "art": "einsatz", "stufe": "S",
                                "ort": "o" * 160, "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "jetzt 162" in r.get_data(as_text=True) and mqtt.gesendet == []


def test_freitext_crlf_wird_normalisiert(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "  a \r\n\r\nb\r\n",
                            "csrf": csrf(c, "/")})
    assert mqtt.gesendet[0][1]["text"] == "a\nb" and "einsatz" not in mqtt.gesendet[0][1]


def test_alte_datenbank_wird_nachgeruestet(tmp_path):
    import sqlite3
    db = str(tmp_path / "alt.db")
    con = sqlite3.connect(db)
    con.executescript(pager_app.SCHEMA.replace(",\n    einsatz_json TEXT", "").split("\n\n# ")[0])
    con.close()
    pager_app.db_anlegen(db, ["p01"])
    spalten = [z[1] for z in sqlite3.connect(db).execute("PRAGMA table_info(nachrichten)")]
    assert "einsatz_json" in spalten


def test_datum_und_dauer():
    assert pager_app.datum_text("2026-12-21T21:05:00+01:00") == "21.12.2026, 21:05 Uhr"
    assert pager_app.datum_text(None) == "–"
    assert pager_app.dauer_text("2026-12-21T21:05:00+01:00", "2026-12-21T21:05:42+01:00") == "0:42 min"
    assert pager_app.dauer_text("2026-12-21T21:05:00+01:00", "2026-12-21T21:35:00+01:00") == "30 min"
    assert pager_app.dauer_text("2026-12-21T21:05:00+01:00", "2026-12-21T21:05:42") == ""   # ohne Zeitzone
    assert pager_app.dauer_text(None, None) == ""


def test_seiten_zeigen_status_und_navigation(umgebung):
    app, _, _ = umgebung
    c = app.test_client()
    anmelden(c)
    html = c.get("/").get_data(as_text=True)
    assert "Broker verbunden" in html and "Angemeldet als <strong>anna</strong>" in html
    assert 'class="aktiv">' in html and "Vorschau" in html
