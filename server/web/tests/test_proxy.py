"""Login-Sperre hinter Nginx: echte Waitress-Instanz mit den Betriebs-Einstellungen."""
import http.cookiejar
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as pager_app  # noqa: E402
from test_app import FakeMqtt  # noqa: E402

waitress = pytest.importorskip("waitress")


class OhneUmleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _server(tmp_path, **abweichend):
    db = str(tmp_path / "t.db")
    app = pager_app.create_app({"DB": db, "SECRET_KEY": "x" * 32}, mqtt=FakeMqtt())
    pager_app.benutzer_anlegen(db, "anna", "geheimes-passwort")
    optionen = {**pager_app.waitress_optionen(), **abweichend}
    server = waitress.create_server(app, host="127.0.0.1", port=0, **optionen)
    threading.Thread(target=server.run, daemon=True).start()
    return server, f"http://127.0.0.1:{server.effective_port}"


def _login(basis, adresse, passwort):
    """Ein Anmeldeversuch so, wie Nginx ihn weitergibt (X-Forwarded-For = Adresse des Browsers)."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                         OhneUmleitung)
    kopf = {"X-Forwarded-For": adresse}
    html = opener.open(urllib.request.Request(basis + "/login", headers=kopf), timeout=5).read().decode()
    token = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
    daten = urllib.parse.urlencode({"name": "anna", "passwort": passwort, "csrf": token}).encode()
    try:
        return opener.open(urllib.request.Request(basis + "/login", data=daten, headers=kopf), timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


def test_sperre_trifft_nur_die_angreifende_adresse(tmp_path):
    server, basis = _server(tmp_path)
    try:
        for _ in range(pager_app.MAX_FEHLVERSUCHE):
            assert _login(basis, "6.6.6.6", "falsch") == 200
        assert _login(basis, "6.6.6.6", "geheimes-passwort") == 429
        assert _login(basis, "10.0.0.2", "geheimes-passwort") == 302   # anna kommt rein
    finally:
        server.close()


def test_kopf_von_fremder_adresse_wird_ignoriert(tmp_path):
    """Kommt die Anfrage nicht vom eingetragenen Proxy, zählt X-Forwarded-For nicht:
    ein Angreifer kann die Sperre nicht durch wechselnde Kopfzeilen umgehen."""
    server, basis = _server(tmp_path, trusted_proxy="127.0.0.2")
    try:
        for i in range(pager_app.MAX_FEHLVERSUCHE):
            assert _login(basis, f"6.6.6.{i}", "falsch") == 200
        assert _login(basis, "6.6.6.99", "geheimes-passwort") == 429
    finally:
        server.close()


def test_serve_nutzt_die_betriebs_einstellungen(monkeypatch):
    """`python app.py serve` muss waitress_optionen() verwenden (Proxy-Einstellungen)."""
    gesehen = {}
    monkeypatch.setattr(waitress, "serve", lambda app, **kw: gesehen.update(kw))
    monkeypatch.setattr(pager_app, "create_app", lambda: object())
    assert pager_app.main(["serve"]) == 0
    for k, v in pager_app.waitress_optionen().items():
        assert gesehen.get(k) == v, k
    assert gesehen["trusted_proxy"] == "127.0.0.1"
