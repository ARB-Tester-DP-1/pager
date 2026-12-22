"""Tests zu den Review-Punkten A1–A4 und B6–B7. Sie schlugen vor den Korrekturen fehl."""
import concurrent.futures as cf
import json
import re
import sys
import threading
import time
import types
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
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")   # erster Benutzer; ohne admin=, damit
    # die Tests zu A1–A4 auch gegen den alten Code (291b687) am eigentlichen Fehler scheitern
    return app, mqtt, db


def zeile(db, msg_id):
    with pager_app.db_verbinden(db) as con:
        return con.execute("SELECT * FROM nachrichten WHERE msg_id = ?", (msg_id,)).fetchone()


# --------------------------------------------------------------------------- A1 Puffergröße
def firmware_puffer() -> int:
    """Puffergröße aus main.cpp: setBufferSize(Zahl) oder setBufferSize(MQTT_PUFFER) mit #define.
    Ohne setBufferSize gilt der Standard von PubSubClient (256 Byte)."""
    quelle = FIRMWARE.read_text()
    quelle = re.sub(r"/\*.*?\*/", "", quelle, flags=re.S)       # Kommentare zählen nicht
    quelle = re.sub(r"//[^\n]*", "", quelle)
    m = re.search(r"setBufferSize\((\w+)\)", quelle)
    if not m:
        return 256
    if m.group(1).isdigit():
        return int(m.group(1))
    return int(re.search(rf"#define\s+{m.group(1)}\s+(\d+)", quelle).group(1))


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
    puffer = firmware_puffer()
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


def test_a2_ohne_puback_nicht_gesendet_melden(umgebung):
    """Nachprüfung: übergeben, aber vom Broker (noch) nicht bestätigt, ist nicht „Gesendet“."""
    app, mqtt, db = umgebung
    mqtt.antwort = "unterwegs"
    c = app.test_client()
    anmelden(c)
    r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "x",
                                "csrf": csrf(c, "/")}, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "warte auf Bestätigung" in html and "Gesendet an" not in html
    assert zeile(db, mqtt.gesendet[0][1]["msg_id"])["zustand"] == "wartet"


def test_a2_gespeichert_vor_dem_senden(umgebung):
    """Die Meldung steht schon in der Datenbank, wenn publish aufgerufen wird."""
    app, mqtt, db = umgebung
    gesehen = {}

    def publish(topic, payload, qos=1, msg_id=None, warten_s=1.0):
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
    alt = mqtt.publish

    def publish(*a, **kw):
        time.sleep(0.05)       # Senden dauert: altes Muster COUNT → publish → INSERT kollidiert dann sicher
        return alt(*a, **kw)
    mqtt.publish = publish

    clients = []
    for _ in range(8):                  # nacheinander anmelden (parallele Logins bremst die Sperre)
        cl = app.test_client()
        anmelden(cl)
        clients.append((cl, csrf(cl, "/")))

    def senden(i):
        cl, token = clients[i]
        return cl.post("/senden", data={"geraet": "p01", "prio": "normal", "text": f"t{i}",
                                        "csrf": token}).status_code
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(senden, range(8)))
    ids = [n["msg_id"] for _, n, _ in mqtt.gesendet]
    assert codes == [302] * 8
    assert len(ids) == 8 and len(set(ids)) == 8


def test_a3_luecke_in_der_nummerierung(umgebung):
    """Nach dem Löschen einer Zeile darf keine ID doppelt vergeben werden (COUNT wäre falsch)."""
    app, mqtt, db = umgebung
    c = app.test_client()
    anmelden(c)
    for text in ("a", "b"):
        c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": text, "csrf": csrf(c, "/")})
    a, b = (n["msg_id"] for _, n, _ in mqtt.gesendet)
    with pager_app.db_verbinden(db) as con:
        con.execute("DELETE FROM nachrichten WHERE msg_id = ?", (a,))
    r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": "c", "csrf": csrf(c, "/")})
    assert r.status_code == 302
    assert mqtt.gesendet[-1][1]["msg_id"] not in (a, b)


# --------------------------------------------------------------------------- A4 retained Status
def test_a4_gespeicherter_status_macht_nicht_online(umgebung):
    app, _, db = umgebung
    alt = "2026-12-01T10:00:00+01:00"
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE geraete SET zuletzt = ? WHERE id = 'p01'", (alt,))
    # über den echten Empfangsweg der Brücke (ohne Verbindung), wie ihn paho aufruft
    bruecke = pager_app.MqttBruecke(db)
    nachricht = types.SimpleNamespace(topic="pager/p01/status", payload=b'{"battery_pct":40}', retain=1)
    bruecke._on_message(None, None, nachricht)
    with pager_app.db_verbinden(db) as con:
        z = con.execute("SELECT * FROM geraete WHERE id = 'p01'").fetchone()
    assert z["zuletzt"] == alt and json.loads(z["status_json"])["battery_pct"] == 40
    nachricht = types.SimpleNamespace(topic="pager/p01/status", payload=b'{"battery_pct":41}', retain=0)
    bruecke._on_message(None, None, nachricht)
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


# --------------------------------------------------------------------------- K5 Typen im Status
def test_k5_falsche_typen_im_status_auch_aus_altdaten(umgebung):
    app, _, db = umgebung
    pager_app.verarbeite_eingang(db, "pager/p01/status", b'{"battery_pct":"x","rssi":[1],"fw":"<b>"}')
    with pager_app.db_verbinden(db) as con:
        assert json.loads(con.execute("SELECT status_json FROM geraete WHERE id='p01'").fetchone()[0]) == {}
        con.execute("UPDATE geraete SET status_json = ? WHERE id = 'p01'", ('{"battery_pct":"x"}',))  # Altdaten
    c = app.test_client()
    anmelden(c)
    assert c.get("/geraete").status_code == 200


@pytest.mark.parametrize("nutzlast", [b'{"msg_id":"\\ud800"}', b"[" * 200_000, b'{"msg_id":["x"]}',
                                      b'{"msg_id":"20261221-0001","via":"\\ud800"}'],
                         ids=["surrogat", "rekursion", "liste", "via-surrogat"])
def test_b1_kaputte_quittung_wirft_nicht(umgebung, nutzlast):
    _, _, db = umgebung
    pager_app.verarbeite_eingang(db, "pager/p01/ack", nutzlast)   # darf keine Ausnahme werfen


# --------------------------------------------------------------------------- K1 Nachsenden nach Neustart
def _wartet(db, text, gesendet, quittiert=None):
    msg_id, _ = pager_app.meldung_anlegen(db, "p01", "normal", text, "anna")
    with pager_app.db_verbinden(db) as con:
        con.execute("UPDATE nachrichten SET gesendet = ?, quittiert = ? WHERE msg_id = ?",
                    (gesendet, quittiert, msg_id))
    return msg_id


def test_k1_nachsenden_auswahl(umgebung):
    _, _, db = umgebung
    jetzt_utc = pager_app.dt.datetime.now(pager_app.dt.timezone.utc)
    vor = lambda minuten, stunden_versatz: (jetzt_utc - pager_app.dt.timedelta(minutes=minuten)).astimezone(
        pager_app.dt.timezone(pager_app.dt.timedelta(hours=stunden_versatz))).isoformat(timespec="seconds")
    sommer_5 = _wartet(db, "5 min alt, Sommerzeit", vor(5, 2))     # als Text „später“ als jetzt in Winterzeit
    winter_50 = _wartet(db, "50 min alt, UTC", vor(50, 0))          # als Text „früher“, ist aber zu alt
    quittiert = _wartet(db, "schon quittiert", vor(2, 1), quittiert=vor(1, 1))
    bis = pager_app.letzte_rowid(db)
    nach_start = _wartet(db, "nach dem Start angelegt", vor(0, 1))
    raus = [z["msg_id"] for z in pager_app.wartende_uebernehmen(db, bis)]
    assert raus == [sommer_5]
    assert zeile(db, winter_50)["zustand"] == "fehler"
    assert zeile(db, quittiert)["zustand"] == "gesendet"
    assert zeile(db, nach_start)["zustand"] == "wartet"


# --------------------------------------------------------------------------- K9 Zeilenzahl
def test_k9_zu_viele_displayzeilen_abgelehnt(umgebung):
    app, mqtt, _ = umgebung
    c = app.test_client()
    anmelden(c)
    fw = int(re.search(r"MAX_ZEILEN\s*=\s*(\d+)", (FIRMWARE.parent / "display.cpp").read_text()).group(1))
    assert pager_app.MAX_DISPLAY_ZEILEN == fw                  # gleiche Grenze wie die Firmware
    zu_viel = "\n".join("x" for _ in range(fw + 1))               # 33 Zeilen, nur 65 Zeichen
    r = c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": zu_viel,
                                "csrf": csrf(c, "/")}, follow_redirects=True)
    assert "Displayzeilen" in r.get_data(as_text=True) and mqtt.gesendet == []
    genau = "\n".join("x" for _ in range(fw))
    c.post("/senden", data={"geraet": "p01", "prio": "normal", "text": genau, "csrf": csrf(c, "/")})
    assert len(mqtt.gesendet) == 1


def test_k9_umbruch_wie_im_simulator():
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "simulator"))
    import pager_sim
    for text in ["Ein ganz langer Satz mit vielen Wörtern, der umbrechen muss", "a\n\nb  c\n" + "x" * 50,
                 "B4 Brand 4\nMusterstraße 1 Einfamilienhaus"]:
        assert pager_app.display_zeilen(text) == pager_sim.display_zeilen(text)


def test_f4_zeitstempel_in_der_zukunft_wird_nicht_nachgesendet(umgebung):
    """Pi ohne Uhrenbatterie: nach einem Stromausfall geht die Uhr nach, ältere Meldungen
    sehen dann „aus der Zukunft“ aus. Deutlich negatives Alter ist kein Grund nachzusenden."""
    _, _, db = umgebung
    jetzt_utc = pager_app.dt.datetime.now(pager_app.dt.timezone.utc)
    zukunft = _wartet(db, "30 min in der Zukunft", (jetzt_utc + pager_app.dt.timedelta(minutes=30))
                      .astimezone().isoformat(timespec="seconds"))
    knapp = _wartet(db, "1 min in der Zukunft (Uhr leicht verstellt)",
                    (jetzt_utc + pager_app.dt.timedelta(minutes=1)).astimezone().isoformat(timespec="seconds"))
    raus = [z["msg_id"] for z in pager_app.wartende_uebernehmen(db, pager_app.letzte_rowid(db))]
    assert raus == [knapp]
    assert zeile(db, zukunft)["zustand"] == "fehler"


def test_f4_dienst_startet_erst_nach_zeitabgleich():
    text = (Path(__file__).resolve().parents[3] / "docs" / "ANLEITUNG_C3.md").read_text()
    unit = text[text.index("/etc/systemd/system/pager-web.service"):].split("```ini", 1)[1].split("```", 1)[0]
    assert "time-sync.target" in unit
    assert "systemd-time-wait-sync" in text


# --------------------------------------------------------------------------- H2 Zeitabgleich vor dem Nachsenden
def _h2_bruecke(umgebung, monkeypatch, ordner, synchron, einstellung="auto"):
    _, _, db = umgebung
    jung = _wartet(db, "jung", pager_app.jetzt())
    monkeypatch.setattr(pager_app, "ZEITABGLEICH_ORDNER", ordner)
    monkeypatch.setattr(pager_app, "ZEITABGLEICH_WARTEN_S", 0.3)
    monkeypatch.setenv("PAGER_ZEITABGLEICH", einstellung)
    if synchron:
        (ordner / "synchronized").write_text("")
    bruecke = pager_app.MqttBruecke(db)
    gesendet = []
    bruecke.publish = lambda topic, payload, **k: gesendet.append(json.loads(payload)["msg_id"])
    bruecke._nachsenden()
    return db, jung, gesendet


def test_h2_ohne_zeitabgleich_nichts_nachsenden(umgebung, monkeypatch, tmp_path):
    (tmp_path / "timesync").mkdir()
    db, jung, gesendet = _h2_bruecke(umgebung, monkeypatch, tmp_path / "timesync", synchron=False)
    assert gesendet == [] and zeile(db, jung)["zustand"] == "fehler"


def test_h2_mit_zeitabgleich_nachsenden(umgebung, monkeypatch, tmp_path):
    (tmp_path / "timesync").mkdir()
    db, jung, gesendet = _h2_bruecke(umgebung, monkeypatch, tmp_path / "timesync", synchron=True)
    assert gesendet == [jung]


def test_h2_ohne_timesyncd_keine_pruefung(umgebung, monkeypatch, tmp_path):
    db, jung, gesendet = _h2_bruecke(umgebung, monkeypatch, tmp_path / "gibt-es-nicht", synchron=False)
    assert gesendet == [jung]


def test_h2_pruefung_abschaltbar(umgebung, monkeypatch, tmp_path):
    (tmp_path / "timesync").mkdir()
    db, jung, gesendet = _h2_bruecke(umgebung, monkeypatch, tmp_path / "timesync", synchron=False,
                                     einstellung="aus")
    assert gesendet == [jung]
