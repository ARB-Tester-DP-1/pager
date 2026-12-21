from pager_sim import Doppelerkennung, nachricht_pruefen
import pager_sim as ps


def test_doppelerkennung():
    d = Doppelerkennung(n=3)
    assert not d.schon_bekannt("a")
    assert d.schon_bekannt("a")
    for x in "bcd":
        d.schon_bekannt(x)
    assert not d.schon_bekannt("a")  # aus dem Speicher gefallen, wie in der Firmware


def test_nachricht_pruefen():
    assert nachricht_pruefen(b'{"msg_id":"1","text":"hi"}')["text"] == "hi"
    assert nachricht_pruefen(b"[1]") is None
    assert nachricht_pruefen(b"kaputt") is None
    assert nachricht_pruefen(b'{"text":"ohne id"}') is None


# --------------------------------------------------------------------------- Display-Vorschau
BEISPIEL = ("Gemeinde Musterstadt:\nB2 Brand 2 Zimmerbrand\nMusterstraße 1\n"
            "Mehrfamilienhaus\nkeine Personen in Gefahr")


def test_display_zeilenumbrueche_und_umbruch():
    z = ps.display_zeilen(BEISPIEL)
    assert z == ["Gemeinde Musterstadt:", "B2 Brand 2", "Zimmerbrand", "Musterstraße 1",
                 "Mehrfamilienhaus", "keine Personen in", "Gefahr"]
    assert all(len(x) <= ps.DISPLAY_BREITE for x in z)


def test_display_crlf_und_leerzeilen():
    assert ps.display_zeilen("a\r\n\r\n  b  ") == ["a", "b"]


def test_display_genau_21_zeichen_bleibt_eine_zeile():
    assert ps.display_zeilen("x" * 21) == ["x" * 21]


def test_display_langes_wort_wird_hart_getrennt():
    assert ps.display_zeilen("y" * 30) == ["y" * 21, "y" * 9]


def test_kopfzeile():
    assert ps.kopf_aus("2026-12-21T21:05:00+01:00") == "21:05 21.12."
    assert ps.kopf_aus("") == "--:--" and ps.kopf_aus("kaputt") == "--:--"


def test_eine_seite_mit_prio():
    (seite,) = ps.display_seiten(BEISPIEL, "2026-12-21T21:05:00+01:00", hoch=True)
    assert seite[0] == "21:05 21.12.     !   " and len(seite[0]) == ps.DISPLAY_BREITE
    assert seite[1] == "Gemeinde Musterstadt:" and len(seite) == 8


def test_blaettern_ueber_mehrere_seiten():
    seiten = ps.display_seiten("\n".join(f"Zeile {i}" for i in range(12)))
    assert len(seiten) == 2
    assert seiten[0][0][19:] == " ▼" and seiten[1][0][19:] == "▲ "
    assert seiten[1][1:] == [f"Zeile {i}" for i in range(7, 12)]


def test_leere_meldung_hat_eine_seite():
    assert ps.display_seiten("") == [["--:--".ljust(21)]]


def test_display_kasten():
    k = ps.display_kasten("Hallo", "2026-12-21T21:05:00+01:00").splitlines()
    assert k[1] == "▓ " + "21:05 21.12.".ljust(21) + " ▓"
    assert k[2] == "| " + "Hallo".ljust(21) + " |" and len(k) == 4


# --------------------------------------------------------------------------- Piepser
def test_tonmuster_hoch():
    assert ps.ton_zu_zeit(True, 0) == 4000 and ps.ton_zu_zeit(True, 150) == 3200
    assert ps.ton_zu_zeit(True, 2500) == 0 and ps.ton_zu_zeit(True, 3000) == 4000


def test_tonmuster_normal():
    assert [ps.ton_zu_zeit(False, t) for t in (0, 100, 200, 300, 400, 500, 600)] == [4000, 0, 4000, 0, 4000, 0, 0]
    assert ps.ton_zu_zeit(False, 5000) == 4000


def test_ton_text_lautlos():
    assert "lautlos" in ps.ton_text(True, lautlos=True)
