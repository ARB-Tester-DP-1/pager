"""Tests für die Logik des Pager-Fensters (ohne tkinter, ohne Bildschirm)."""
import pager_sim
from pager_fenster import ALARM_MAX_S, PagerZustand

LANG = "Gemeinde Musterstadt:\nB3 Brand 3\nMusterstadt\nMusterstraße 1\nScheune\nkeine Person in Gefahr\nZufahrt über Feldweg"


def meldung(prio="hoch", text=LANG, msg_id="20261222-0001"):
    return {"msg_id": msg_id, "prio": prio, "text": text, "time": "2026-12-22T02:19:00+01:00"}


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
    assert z.ton(0.05) == 4000
    assert z.taster2_lang(0.1) is True
    assert z.ton(0.05) == 0 and z.bildschirm()[0][15] == "x"
    assert z.vibration(0.1)                                                   # Vibration bleibt


def test_ton_normal_und_hoch_wie_firmware():
    for prio, hoch in (("normal", False), ("hoch", True)):
        z = PagerZustand()
        z.neue_meldung(meldung(prio), t=0)
        for ms in (0, 120, 450, 2100, 2500):
            assert z.ton(ms / 1000) == pager_sim.ton_zu_zeit(hoch, ms)


def test_neue_meldung_ersetzt_offene():
    """Wie die Firmware merkt sich der Pager nur eine offene Meldung (#45)."""
    z = PagerZustand()
    z.neue_meldung(meldung(msg_id="a"), t=0)
    z.neue_meldung(meldung(msg_id="b"), t=1)
    assert z.taster1_kurz(2)["msg_id"] == "b"


def test_display_seiten_lautlos_spalte_15():
    seite = pager_sim.display_seiten("x", "2026-12-22T02:19:00+01:00", hoch=True, lautlos=True)[0]
    assert seite[0][15] == "x" and seite[0][17] == "!"
