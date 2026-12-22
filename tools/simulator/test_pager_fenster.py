"""Tests für die Logik des Pager-Fensters (ohne tkinter, ohne Bildschirm)."""
import pager_sim
from pager_fenster import ALARM_MAX_S, PagerZustand

LANG = "Gemeinde Musterstadt:\nB3 Brand 3\nMusterstadt\nMusterstraße 1\nScheune\nkeine Person in Gefahr\nZufahrt über Feldweg"


def meldung(prio="hoch", text=LANG, msg_id="20261222-0001", einsatz=False):
    n = {"msg_id": msg_id, "prio": prio, "text": text, "time": "2026-12-22T02:19:00+01:00"}
    if einsatz:
        n["einsatz"] = {"stufe": "B3 Brand 3", "ort": "Musterstadt"}
    return n


def test_ruhezustand_zeigt_bereit():
    z = PagerZustand("p01")
    bild = z.bildschirm("2026-12-22T02:19:00+01:00")
    assert bild[0].startswith("02:19 22.12.") and "bereit" in bild


def test_neue_meldung_alarm_und_quittung():
    z = PagerZustand()
    z.neue_meldung(meldung(), t=0)
    assert z.alarm_aktiv(1) and z.vibration(0.1) and not z.vibration(0.6)    # 500 ms an/aus
    n = z.taster1_kurz(2)
    assert n["msg_id"] == "20261222-0001" and not z.alarm_aktiv(2)
    assert z.taster1_kurz(3) is None                                          # nur einmal quittieren


def test_alarm_endet_nach_60_s_meldung_bleibt_offen():
    z = PagerZustand()
    z.neue_meldung(meldung(), t=0)
    assert not z.alarm_aktiv(ALARM_MAX_S + 0.1)
    assert z.offen is not None                                                # quittieren geht noch


def test_blaettern_wie_firmware():
    z = PagerZustand()
    z.neue_meldung(meldung(), t=0)
    s1 = z.bildschirm()
    assert s1[0].endswith(pager_sim.RUNTER) and len(z.seiten()) == 2
    z.taster2_kurz(1)
    assert z.bildschirm()[0][19] == pager_sim.HOCH
    z.taster2_kurz(2)
    assert z.bildschirm() == s1                                               # nach der letzten wieder die erste


def test_display_aus_und_ein():
    z = PagerZustand()
    z.neue_meldung(meldung(), t=0)
    z.taster1_lang(1)
    assert z.bildschirm() == [] and z.alarm_aktiv(1)                          # Alarm läuft weiter
    z.taster2_kurz(2)                                                         # Taster 2 schaltet es ein
    assert z.bildschirm() and z.seite == 0


def test_lautlos_kopfzeile_und_kein_ton():
    z = PagerZustand()
    z.neue_meldung(meldung(), t=0)
    assert z.ton(0.05) == 2100
    assert z.taster2_lang(0.1) is True
    assert z.ton(0.05) == 0 and z.bildschirm()[0][15] == "x"
    assert z.vibration(0.1)                                                   # Vibration bleibt


def test_ton_nach_art_und_prioritaet_wie_firmware():
    for einsatz in (True, False):
        for prio, hoch in (("normal", False), ("hoch", True)):
            z = PagerZustand()
            z.neue_meldung(meldung(prio, einsatz=einsatz), t=0)
            for ms in (0, 350, 950, 1250, 2050, 2500, 3100, 10100):
                assert z.ton(ms / 1000) == pager_sim.ton_zu_zeit(einsatz, hoch, ms), (einsatz, prio, ms)


def test_neue_meldung_ersetzt_offene():
    """Wie die Firmware merkt sich der Pager nur eine offene Meldung (#45)."""
    z = PagerZustand()
    z.neue_meldung(meldung(msg_id="a"), t=0)
    z.neue_meldung(meldung(msg_id="b"), t=1)
    assert z.taster1_kurz(2)["msg_id"] == "b"


def test_display_seiten_lautlos_spalte_15():
    seite = pager_sim.display_seiten("x", "2026-12-22T02:19:00+01:00", hoch=True, lautlos=True)[0]
    assert seite[0][15] == "x" and seite[0][17] == "!"


def test_ton_wav_folgt_dem_muster_der_firmware():
    import io
    import struct
    import wave
    from pager_fenster import ABTASTRATE, ton_wav
    for einsatz in (True, False):
        for hoch, dauer in ((True, 3.0), (False, 10.0)):
            with wave.open(io.BytesIO(ton_wav(einsatz, hoch)), "rb") as w:
                assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, ABTASTRATE)
                werte = struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes()))
            assert len(werte) == int(ABTASTRATE * dauer)
            for ms in range(0, int(dauer * 1000), 37):
                block = werte[ms * ABTASTRATE // 1000: ms * ABTASTRATE // 1000 + 40]
                klingt = any(abs(v) > 1000 for v in block)
                vorher, nachher = (pager_sim.ton_zu_zeit(einsatz, hoch, x) for x in (ms - 8, ms + 10))
                if vorher == nachher == 0:
                    assert not klingt, (einsatz, hoch, ms)
                elif vorher and nachher and vorher == nachher:      # mitten in einem Ton
                    assert klingt, (einsatz, hoch, ms)


def test_ton_startet_und_stoppt_mit_dem_alarm(monkeypatch):
    """Mit nachgebautem winsound (Windows gibt es in CI nicht): PlaySound in Schleife beim Alarm,
    Stopp bei lautlos und nach dem Quittieren."""
    import sys
    import time
    import types

    aufrufe = []
    ws = types.SimpleNamespace(SND_FILENAME=1, SND_ASYNC=2, SND_LOOP=4, SND_NODEFAULT=8, SND_PURGE=16,
                               PlaySound=lambda datei, flags: aufrufe.append((datei, flags)))
    monkeypatch.setitem(sys.modules, "winsound", ws)
    from pager_fenster import Ton
    z = PagerZustand()
    ton = Ton(z, an=True)
    try:
        assert ton.verfuegbar
        z.neue_meldung(meldung("hoch"), t=time.monotonic())
        time.sleep(0.2)
        assert aufrufe[-1][0].endswith("ton_freitext_hoch.wav") and aufrufe[-1][1] & ws.SND_LOOP
        z.taster2_lang(0)                                     # lautlos
        time.sleep(0.2)
        assert aufrufe[-1] == (None, ws.SND_PURGE)
        z.taster2_lang(0)                                     # wieder laut
        time.sleep(0.2)
        assert aufrufe[-1][0].endswith("ton_freitext_hoch.wav")
        z.neue_meldung(meldung("hoch", einsatz=True, msg_id="e1"), t=time.monotonic())   # Einsatz
        time.sleep(0.2)
        assert aufrufe[-1][0].endswith("ton_einsatz_hoch.wav")
        z.taster1_kurz(0)                                     # quittiert
        time.sleep(0.2)
        assert aufrufe[-1] == (None, ws.SND_PURGE)
    finally:
        ton.ende.set()
