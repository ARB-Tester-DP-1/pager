"""Nachprüfung: Weiterleitung (W2), Sitzungen (W3), Login-Sperre (K6), CSRF (K7), letzter Admin (K8)."""
import concurrent.futures as cf
import gc
import sys
import threading
import tracemalloc
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402
from test_app import FakeMqtt, anmelden, csrf  # noqa: E402

PW = "geheimes-passwort"


@pytest.fixture
def umgebung(tmp_path):
    db = str(tmp_path / "t.db")
    app = pager_app.create_app({"DB": db, "TESTING": True, "SECRET_KEY": "x" * 32}, mqtt=FakeMqtt())
    pager_app.benutzer_anlegen(db, "anna", PW)
    return app, db


# --------------------------------------------------------------------------- W2
@pytest.mark.parametrize("ziel", ["//boese.example", "/\t/boese.example", "/\r/boese.example",
                                  "/\n/boese.example", "/\\boese.example", "/\\\\boese.example",
                                  "https://boese.example", "/\x00/boese.example",
                                  "/ /boese.example"])
def test_w2_keine_weiterleitung_nach_aussen(umgebung, ziel):
    app, _ = umgebung
    c = app.test_client()
    r = c.post("/login", query_string={"weiter": ziel},
               data={"name": "anna", "passwort": PW, "csrf": csrf(c)})
    assert r.status_code == 302
    ort = r.headers["Location"]
    assert ort == "/" or (ort.startswith("/") and not ort.startswith("//") and "boese" not in ort), ort


def test_w2_eigener_pfad_bleibt(umgebung):
    app, _ = umgebung
    c = app.test_client()
    r = c.post("/login", query_string={"weiter": "/verlauf?x=1"},
               data={"name": "anna", "passwort": PW, "csrf": csrf(c)})
    assert r.headers["Location"] == "/verlauf?x=1"


# --------------------------------------------------------------------------- W3
def _neue_sitzung(app):
    c = app.test_client()
    anmelden(c)
    assert c.get("/").status_code == 200
    return c


def test_w3_passwortwechsel_beendet_andere_sitzungen(umgebung):
    app, _ = umgebung
    hier, dort = _neue_sitzung(app), _neue_sitzung(app)
    r = hier.post("/benutzer/passwort", data={"alt": PW, "neu": "ganz-neues-passwort",
                                              "neu2": "ganz-neues-passwort", "csrf": csrf(hier, "/benutzer")})
    assert r.status_code == 302
    assert hier.get("/").status_code == 200                       # die eigene Sitzung bleibt
    r = dort.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_w3_kopiertes_cookie_gilt_nach_abmelden_nicht(umgebung):
    app, _ = umgebung
    c = _neue_sitzung(app)
    cookie = c.get_cookie("session").value
    c.post("/logout", data={"csrf": csrf(c, "/")})
    kopie = app.test_client()
    kopie.set_cookie("session", cookie)
    r = kopie.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_w3_sitzung_laeuft_ab(umgebung, monkeypatch):
    app, _ = umgebung
    c = _neue_sitzung(app)
    spaeter = pager_app.time.time() + pager_app.SITZUNG_S + 60
    monkeypatch.setattr(pager_app.time, "time", lambda: spaeter)
    r = c.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_w3_cookie_ablauf_gesetzt(umgebung):
    app, _ = umgebung
    c = app.test_client()
    r = c.post("/login", data={"name": "anna", "passwort": PW, "csrf": csrf(c)})
    assert "Expires=" in r.headers["Set-Cookie"]


# --------------------------------------------------------------------------- K6
def test_k6_parallele_versuche_zaehlen(umgebung):
    app, _ = umgebung
    geprueft = []
    echt = pager_app.check_password_hash

    def zaehlen(*a):
        geprueft.append(1)
        return echt(*a)
    pager_app.check_password_hash = zaehlen
    try:
        def versuch(_):
            c = app.test_client()
            return c.post("/login", data={"name": "anna", "passwort": "falsch", "csrf": csrf(c)}).status_code
        with cf.ThreadPoolExecutor(20) as ex:
            codes = list(ex.map(versuch, range(20)))
    finally:
        pager_app.check_password_hash = echt
    assert len(geprueft) <= pager_app.MAX_FEHLVERSUCHE, len(geprueft)
    assert codes.count(429) >= 20 - pager_app.MAX_FEHLVERSUCHE


def test_k6_lange_namen_kosten_keinen_speicher(umgebung):
    app, _ = umgebung
    c = app.test_client()
    token = csrf(c)
    # großer Name: die Anfrage wird abgewiesen (zu groß)
    r = c.post("/login", data={"name": "x" * 400_000, "passwort": "falsch", "csrf": token})
    assert r.status_code == 413
    # knapp unter der Grenze: viele verschiedene lange Namen dürfen nicht im Speicher bleiben
    gc.collect()
    tracemalloc.start()
    vorher = tracemalloc.get_traced_memory()[0]
    for i in range(100):
        c.post("/login", data={"name": f"{i}" + "x" * 60_000, "passwort": "falsch", "csrf": token})
    del r
    gc.collect()
    zuwachs = tracemalloc.get_traced_memory()[0] - vorher
    tracemalloc.stop()
    assert zuwachs < 1_000_000, f"{zuwachs / 1e6:.1f} MB"   # ohne Kürzung wären es ≈ 6 MB


# --------------------------------------------------------------------------- K7
def test_k7_csrf_mit_umlaut_400(umgebung):
    app, _ = umgebung
    c = app.test_client()
    csrf(c)
    r = c.post("/login", data={"name": "anna", "passwort": PW, "csrf": "ä" * 43})
    assert r.status_code == 400


# --------------------------------------------------------------------------- K8
def test_k8_letzter_admin_bleibt_auch_parallel(tmp_path):
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, [])
    for _ in range(50):
        with pager_app.db_verbinden(db) as con:
            con.execute("DELETE FROM benutzer")
        pager_app.benutzer_anlegen(db, "anna", PW)
        pager_app.benutzer_anlegen(db, "bert", PW, admin=True)
        start = threading.Barrier(2)

        def entziehen(name):
            start.wait()
            try:
                pager_app.admin_setzen(db, name, False)
            except ValueError:
                pass
        ts = [threading.Thread(target=entziehen, args=(n,)) for n in ("anna", "bert")]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        with pager_app.db_verbinden(db) as con:
            assert con.execute("SELECT COUNT(*) FROM benutzer WHERE admin = 1").fetchone()[0] >= 1


def test_k8_gegenseitig_loeschen_laesst_einen_admin(tmp_path):
    db = str(tmp_path / "t.db")
    pager_app.db_anlegen(db, [])
    for _ in range(50):
        with pager_app.db_verbinden(db) as con:
            con.execute("DELETE FROM benutzer")
        pager_app.benutzer_anlegen(db, "anna", PW)
        pager_app.benutzer_anlegen(db, "bert", PW, admin=True)
        start = threading.Barrier(2)

        def loeschen(wer, wen):
            start.wait()
            try:
                pager_app.benutzer_entfernen(db, wen, wer)
            except ValueError:
                pass
        ts = [threading.Thread(target=loeschen, args=p) for p in (("anna", "bert"), ("bert", "anna"))]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        with pager_app.db_verbinden(db) as con:
            assert con.execute("SELECT COUNT(*) FROM benutzer WHERE admin = 1").fetchone()[0] >= 1


# --------------------------------------------------------------------------- F5–F7
def test_f5_passwortwechsel_waehrend_des_logins(umgebung, monkeypatch):
    """Zwischen Passwortprüfung und Anlegen der Sitzung wechselt jemand das Passwort
    (Zeitfenster künstlich: der Wechsel passiert in der Prüfung). Keine gültige Sitzung."""
    app, db = umgebung
    echt = pager_app.check_password_hash

    def pruefen_dann_wechseln(h, pw):
        ok = echt(h, pw)
        with pager_app.db_verbinden(db) as con:
            con.execute("UPDATE benutzer SET pw_hash = ? WHERE name = 'anna'",
                        (pager_app.generate_password_hash("ganz-neues-passwort"),))
            con.execute("DELETE FROM sitzungen WHERE name = 'anna'")
        return ok
    c = app.test_client()
    tok = csrf(c)
    monkeypatch.setattr(pager_app, "check_password_hash", pruefen_dann_wechseln)
    c.post("/login", data={"name": "anna", "passwort": PW, "csrf": tok})
    monkeypatch.setattr(pager_app, "check_password_hash", echt)
    r = c.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_f6_passwort_aendern_ist_gebremst(umgebung):
    app, _ = umgebung
    c = app.test_client()
    anmelden(c)
    codes = []
    for _ in range(pager_app.MAX_FEHLVERSUCHE + 1):
        r = c.post("/benutzer/passwort", data={"alt": "falsch", "neu": "ganz-neues-passwort",
                                               "neu2": "ganz-neues-passwort", "csrf": csrf(c, "/benutzer")})
        codes.append(r.status_code)
    assert codes[-1] == 429, codes
    assert 429 not in codes[:-1]


@pytest.mark.parametrize("name", ["unbekannt", "anna", "x" * 64, "ungültig name"])
def test_f7_hashpruefung_auch_bei_unbekanntem_namen(umgebung, monkeypatch, name):
    app, _ = umgebung
    aufrufe = []
    echt = pager_app.check_password_hash
    monkeypatch.setattr(pager_app, "check_password_hash", lambda h, p: aufrufe.append(1) or echt(h, p))
    c = app.test_client()
    c.post("/login", data={"name": name, "passwort": "falsch", "csrf": csrf(c)})
    assert aufrufe == [1]


# --------------------------------------------------------------------------- G1, G2
def test_g1_viele_fantasienamen_von_einer_adresse(umgebung, monkeypatch):
    app, _ = umgebung
    aufrufe = []
    echt = pager_app.check_password_hash
    monkeypatch.setattr(pager_app, "check_password_hash", lambda h, p: aufrufe.append(1) or echt(h, p))
    c = app.test_client()
    tok = csrf(c)
    for i in range(pager_app.MAX_FEHL_ADRESSE):
        assert c.post("/login", data={"name": f"name{i}", "passwort": "x", "csrf": tok}).status_code == 200
    vorher = len(aufrufe)
    r = c.post("/login", data={"name": "nocheiner", "passwort": "x", "csrf": tok})
    assert r.status_code == 429 and len(aufrufe) == vorher      # ohne Hash-Prüfung abgewiesen
    # andere Adresse ist nicht betroffen
    andere = app.test_client()
    r = andere.post("/login", data={"name": "anna", "passwort": PW, "csrf": csrf(andere)},
                    environ_base={"REMOTE_ADDR": "10.0.0.9"})
    assert r.status_code == 302


def test_g1_erfolgreiche_logins_zaehlen_nicht(umgebung):
    app, _ = umgebung
    for _ in range(pager_app.MAX_FEHL_ADRESSE + 5):
        c = app.test_client()
        assert c.post("/login", data={"name": "anna", "passwort": PW, "csrf": csrf(c)}).status_code == 302


def test_g2_zeitabgleich_wartet_nicht_ewig():
    text = (Path(__file__).resolve().parents[3] / "docs" / "ANLEITUNG_C3.md").read_text()
    unit = text[text.index("/etc/systemd/system/pager-web.service"):].split("```ini", 1)[1].split("```", 1)[0]
    assert "Requires=time-sync.target" not in unit and "Wants=" in unit and "time-sync.target" in unit
    abschnitt = text[text.index("/etc/systemd/system/pager-web.service"):][:3000]
    assert "systemctl edit systemd-time-wait-sync" in abschnitt and "TimeoutStartSec=120" in abschnitt


# --------------------------------------------------------------------------- G7: Testlücken
def _pw_aendern(c, alt, neu="ganz-neues-passwort"):
    return c.post("/benutzer/passwort", data={"alt": alt, "neu": neu, "neu2": neu,
                                              "csrf": csrf(c, "/benutzer")}).status_code


def test_g7_passwort_aendern_und_login_teilen_den_zaehler(umgebung):
    app, _ = umgebung
    c = app.test_client()
    anmelden(c)
    for _ in range(pager_app.MAX_FEHLVERSUCHE):
        _pw_aendern(c, "falsch")
    neu = app.test_client()                          # gleicher Name, gleiche Adresse
    r = neu.post("/login", data={"name": "anna", "passwort": PW, "csrf": csrf(neu)})
    assert r.status_code == 429


def test_g7_erfolg_beim_passwort_aendern_setzt_zaehler_zurueck(umgebung):
    app, _ = umgebung
    c = app.test_client()
    anmelden(c)
    for _ in range(pager_app.MAX_FEHLVERSUCHE - 1):
        assert _pw_aendern(c, "falsch") != 429
    assert _pw_aendern(c, PW, "zweites-passwort-1") == 302
    codes = [_pw_aendern(c, "falsch") for _ in range(pager_app.MAX_FEHLVERSUCHE - 1)]
    assert 429 not in codes, codes


def test_g7_ersatz_hash_ist_ein_echter_hash():
    """Gleiches Verfahren und gleiche Parameter wie ein echter Hash, sonst ist die Prüfung bei
    unbekannten Namen schneller und verrät sie wieder (F7)."""
    ersatz, echt = pager_app.ersatz_hash(), pager_app.generate_password_hash("irgendwas")
    assert ersatz.split("$")[0] == echt.split("$")[0]
    assert len(ersatz) == len(echt) and not pager_app.check_password_hash(ersatz, "irgendwas")


# --------------------------------------------------------------------------- G5, G6
def test_g5_name_nur_einmal_egal_welche_schreibweise(umgebung):
    _, db = umgebung
    with pytest.raises((ValueError, pager_app.sqlite3.IntegrityError)):
        pager_app.benutzer_anlegen(db, "Anna", PW)
    with pager_app.db_verbinden(db) as con:
        assert con.execute("SELECT COUNT(*) FROM benutzer WHERE lower(name) = 'anna'").fetchone()[0] == 1


def test_g6_nur_der_erste_passwortwechsel_gilt(umgebung, monkeypatch):
    """Zwei Wechsel gleichzeitig (Zeitfenster künstlich): Der Besitzer ändert das Passwort,
    während ein zweiter Wechsel mit dem alten Passwort schon geprüft ist. Der zweite darf
    das neue Passwort nicht überschreiben."""
    app, db = umgebung
    c = app.test_client()
    anmelden(c)
    echt = pager_app.check_password_hash
    besitzer_hash = pager_app.generate_password_hash("passwort-des-besitzers")

    def pruefen_dann_besitzer_wechselt(h, pw):
        ok = echt(h, pw)
        with pager_app.db_verbinden(db) as con:
            con.execute("UPDATE benutzer SET pw_hash = ? WHERE name = 'anna'", (besitzer_hash,))
        return ok
    monkeypatch.setattr(pager_app, "check_password_hash", pruefen_dann_besitzer_wechselt)
    _pw_aendern(c, PW, "passwort-des-angreifers")
    monkeypatch.setattr(pager_app, "check_password_hash", echt)
    with pager_app.db_verbinden(db) as con:
        assert con.execute("SELECT pw_hash FROM benutzer WHERE name = 'anna'").fetchone()[0] == besitzer_hash


# --------------------------------------------------------------------------- H3, H4, H5
def _versuch(app, name, pw="falsch"):
    c = app.test_client()
    return c.post("/login", data={"name": name, "passwort": pw, "csrf": csrf(c)}).status_code


def test_h3_wer_sich_vertippt_sperrt_andere_nicht_aus(umgebung):
    app, db = umgebung
    pager_app.benutzer_anlegen(db, "bernd", PW)
    for _ in range(pager_app.MAX_FEHL_ADRESSE):
        _versuch(app, "anna")                    # ab dem 6. schon von der Namenssperre abgewiesen
    assert _versuch(app, "bernd", PW) == 302


def test_h4_name_stern_ist_nicht_der_adresszaehler(umgebung):
    app, db = umgebung
    pager_app.benutzer_anlegen(db, "bernd", PW)
    for _ in range(pager_app.MAX_FEHLVERSUCHE):
        _versuch(app, "*")
    for i in range(pager_app.MAX_FEHL_ADRESSE - pager_app.MAX_FEHLVERSUCHE - 1):
        _versuch(app, f"name{i}")
    assert _versuch(app, "bernd", PW) == 302         # 19 Fehlversuche, der 20. Platz ist frei


def test_h5_erfolg_nimmt_nur_den_eigenen_versuch_zurueck(umgebung):
    app, _ = umgebung
    for i in range(pager_app.MAX_FEHL_ADRESSE - 1):
        _versuch(app, f"name{i}")
    assert _versuch(app, "anna", PW) == 302
    assert _versuch(app, "nochwer") == 200
    assert _versuch(app, "undnochwer") == 429


def test_h5_start_mit_altdaten_anna_und_Anna(tmp_path):
    db = str(tmp_path / "alt.db")
    pager_app.db_anlegen(db, [])
    with pager_app.db_verbinden(db) as con:         # alte Datenbank: ohne Index, beide Schreibweisen
        con.execute("DROP INDEX benutzer_name_klein")
        for name in ("anna", "Anna"):
            con.execute("INSERT INTO benutzer(name, pw_hash, admin) VALUES (?, ?, 1)",
                        (name, pager_app.generate_password_hash(PW)))
    pager_app.db_anlegen(db, ["p01"])               # darf nicht abstürzen
    app = pager_app.create_app({"DB": db, "TESTING": True, "SECRET_KEY": "x" * 32}, mqtt=FakeMqtt())
    for name in ("anna", "Anna"):
        assert _versuch(app, name, PW) == 302


def test_h5_index_verhindert_doppelte_schreibweise_auch_per_sql(umgebung):
    _, db = umgebung
    with pytest.raises(pager_app.sqlite3.IntegrityError):
        with pager_app.db_verbinden(db) as con:
            con.execute("INSERT INTO benutzer(name, pw_hash) VALUES ('Anna', 'x')")


def test_h5_verlierer_beim_passwortwechsel_beendet_keine_sitzungen(umgebung, monkeypatch):
    app, db = umgebung
    verlierer = app.test_client()
    anmelden(verlierer)
    tok = csrf(verlierer, "/benutzer")
    gewinner = app.test_client()
    anmelden(gewinner)
    with pager_app.db_verbinden(db) as con:
        sitzung_gewinner = con.execute("SELECT token FROM sitzungen ORDER BY erstellt DESC").fetchone()[0]
    echt = pager_app.check_password_hash

    def gewinner_ist_schneller(h, pw):
        ok = echt(h, pw)
        with pager_app.db_verbinden(db) as con:        # wie ein echter Wechsel des Gewinners
            con.execute("UPDATE benutzer SET pw_hash = ? WHERE name = 'anna'",
                        (pager_app.generate_password_hash("passwort-des-gewinners"),))
            con.execute("DELETE FROM sitzungen WHERE name = 'anna' AND token <> ?", (sitzung_gewinner,))
        return ok
    monkeypatch.setattr(pager_app, "check_password_hash", gewinner_ist_schneller)
    verlierer.post("/benutzer/passwort", data={"alt": PW, "neu": "passwort-des-verlierers",
                                               "neu2": "passwort-des-verlierers", "csrf": tok})
    monkeypatch.setattr(pager_app, "check_password_hash", echt)
    assert gewinner.get("/").status_code == 200, "Sitzung des Gewinners beendet"
