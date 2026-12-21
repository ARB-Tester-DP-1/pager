import math

import funk
import mobilfunk


def test_symboldauer():
    assert math.isclose(funk.symboldauer_s(9, 125e3), 0.004096)


def test_sendezeit_semtech_beispiel():
    # SF7, 125 kHz, CR 4/5, 8 Symbole Präambel, 10 Byte, CRC an: 41,22 ms (Semtech-Rechner)
    assert math.isclose(funk.sendezeit_s(10, 7, 125e3, 1, 8), 0.041216, rel_tol=1e-3)


def test_ldro_automatisch():
    # SF12/125 kHz → Symbol 32,8 ms → LDRO an
    mit = funk.sendezeit_s(30, 12, 125e3, 1, 8)
    ohne = funk.sendezeit_s(30, 12, 125e3, 1, 8, ldro=False)
    assert mit > ohne


def test_praeambel_laenger_als_pause():
    n = funk.praeambel_fuer(2.0, 9, 125e3)
    assert n * funk.symboldauer_s(9, 125e3) > 2.0


def test_projektwerte():
    toa = funk.sendezeit_s(76, 9, 125e3, 1, funk.praeambel_fuer(2.0, 9, 125e3))
    assert 2.4 < toa < 2.7
    assert funk.cad_mittelstrom_ma(9, 125e3, 2.0) < 0.2


def test_hata_steigt_mit_entfernung():
    a = funk.hata_db(1, 434, 10, 1.5, "stadt")
    b = funk.hata_db(2, 434, 10, 1.5, "stadt")
    assert b > a


def test_datenverbrauch_keepalive():
    kurz = mobilfunk.verbrauch(60, 10, 30, 4)
    lang = mobilfunk.verbrauch(600, 10, 30, 4)
    assert kurz["jahr_mb"] > 5 * lang["jahr_mb"] / 2
    assert lang["jahre_500mb"] > 10


def test_modemstrom_sinkt_mit_keepalive():
    assert mobilfunk.mittelstrom_ma(60) > mobilfunk.mittelstrom_ma(600) > 1.0
