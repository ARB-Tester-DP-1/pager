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


def test_display_ueberlaenge_mit_markierung():
    z = ps.display_zeilen("\n".join(f"Zeile {i}" for i in range(12)))
    assert len(z) == ps.DISPLAY_ZEILEN and z[-1].endswith("»") and len(z[-1]) == ps.DISPLAY_BREITE


def test_display_kasten():
    k = ps.display_kasten("Hallo").splitlines()
    assert k[1] == "| " + "Hallo".ljust(21) + " |" and len(k) == 3
