from pager_sim import Doppelerkennung, nachricht_pruefen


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
