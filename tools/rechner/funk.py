#!/usr/bin/env python3
"""Rechner für den 433-MHz-LoRa-Funkweg.

- Sendezeit (Time on Air) nach der Formel aus dem Semtech-Datenblatt SX1276/77/78/79
- Duty Cycle: wie viele Nachrichten pro Stunde erlaubt sind
- Strombedarf des getakteten Empfangs (CAD)
- Reichweite grob nach Freiraum- und Okumura-Hata-Modell

Aufruf:  python funk.py            (Standardwerte des Projekts)
         python funk.py --sf 10 --nutzlast 40 --praeambel 260
"""
from __future__ import annotations

import argparse
import math


# --------------------------------------------------------------------------- Sendezeit
def symboldauer_s(sf: int, bw_hz: float) -> float:
    return (2 ** sf) / bw_hz


def sendezeit_s(nutzlast: int, sf: int = 9, bw_hz: float = 125e3, cr: int = 1,
                praeambel: int = 8, crc: bool = True, impliziter_kopf: bool = False,
                ldro: bool | None = None) -> float:
    """Time on Air eines LoRa-Pakets in Sekunden.

    cr: 1..4 für Coding Rate 4/5..4/8. ldro: Low Data Rate Optimize, automatisch,
    wenn die Symboldauer über 16 ms liegt (Vorgabe im Datenblatt).
    """
    t_sym = symboldauer_s(sf, bw_hz)
    if ldro is None:
        ldro = t_sym > 0.016
    de = 1 if ldro else 0
    ih = 1 if impliziter_kopf else 0
    t_pre = (praeambel + 4.25) * t_sym
    zaehler = 8 * nutzlast - 4 * sf + 28 + 16 * (1 if crc else 0) - 20 * ih
    nenner = 4 * (sf - 2 * de)
    n_nutz = 8 + max(math.ceil(zaehler / nenner) * (cr + 4), 0)
    return t_pre + n_nutz * t_sym


def praeambel_fuer(schlafpause_s: float, sf: int, bw_hz: float, reserve_s: float = 0.1) -> int:
    """Kleinste Präambel (Symbole), die länger ist als Schlafpause + Reserve."""
    return math.ceil((schlafpause_s + reserve_s) / symboldauer_s(sf, bw_hz))


def nachrichten_pro_stunde(sendezeit: float, duty_cycle: float = 0.10, wiederholungen: int = 1) -> int:
    return int(3600 * duty_cycle // (sendezeit * wiederholungen))


# --------------------------------------------------------------------------- Empfangsstrom
def cad_mittelstrom_ma(sf: int, bw_hz: float, intervall_s: float,
                       i_cad_ma: float = 11.0, i_schlaf_ma: float = 0.001,
                       cad_symbole: float = 2.0, anlauf_s: float = 0.0005,
                       esp_wach_s: float = 0.003, i_esp_ma: float = 25.0) -> float:
    """Mittlerer Strom für getakteten Empfang: SX1278-CAD plus kurzes Aufwachen des ESP32."""
    t_cad = cad_symbole * symboldauer_s(sf, bw_hz) + anlauf_s
    funk = (t_cad * i_cad_ma + (intervall_s - t_cad) * i_schlaf_ma) / intervall_s
    esp = esp_wach_s * i_esp_ma / intervall_s
    return funk + esp


# --------------------------------------------------------------------------- Reichweite
def freiraumdaempfung_db(d_km: float, f_mhz: float) -> float:
    return 20 * math.log10(d_km) + 20 * math.log10(f_mhz) + 32.44


def hata_db(d_km: float, f_mhz: float, h_basis_m: float, h_mobil_m: float, umgebung: str) -> float:
    """Okumura-Hata (gültig etwa 150–1500 MHz, 1–20 km; darunter nur grobe Näherung)."""
    a_hm = (1.1 * math.log10(f_mhz) - 0.7) * h_mobil_m - (1.56 * math.log10(f_mhz) - 0.8)
    l = (69.55 + 26.16 * math.log10(f_mhz) - 13.82 * math.log10(h_basis_m) - a_hm
         + (44.9 - 6.55 * math.log10(h_basis_m)) * math.log10(d_km))
    if umgebung == "vorort":
        l -= 2 * math.log10(f_mhz / 28) ** 2 + 5.4
    elif umgebung == "land":
        l -= 4.78 * math.log10(f_mhz) ** 2 - 18.33 * math.log10(f_mhz) + 40.94
    return l


def reichweite_km(max_daempfung_db: float, modell, **kw) -> float:
    """Entfernung, bei der die Dämpfung die erlaubte maximale Dämpfung erreicht (Bisektion)."""
    lo, hi = 0.001, 500.0
    for _ in range(80):
        mid = (lo * hi) ** 0.5
        if modell(mid, **kw) > max_daempfung_db:
            hi = mid
        else:
            lo = mid
    return lo


# --------------------------------------------------------------------------- Ausgabe
def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="LoRa-Rechner für den Pager")
    p.add_argument("--sf", type=int, default=9)
    p.add_argument("--bw", type=float, default=125.0, help="Bandbreite in kHz")
    p.add_argument("--cr", type=int, default=1, help="1 = 4/5 … 4 = 4/8")
    p.add_argument("--nutzlast", type=int, default=76, help="Bytes")
    p.add_argument("--intervall", type=float, default=2.0, help="CAD-Abstand im Pager in s")
    p.add_argument("--praeambel", type=int, default=0, help="0 = automatisch aus --intervall")
    p.add_argument("--sendeleistung", type=float, default=9.0, help="dBm am Modul")
    p.add_argument("--g-sender", type=float, default=2.5, help="Antennengewinn Sender dBi")
    p.add_argument("--g-pager", type=float, default=-5.0, help="Antennengewinn Pager dBi")
    p.add_argument("--empfindlichkeit", type=float, default=-129.0, help="dBm (SF9/125 kHz typ.)")
    p.add_argument("--reserve", type=float, default=10.0, help="Schwundreserve dB")
    p.add_argument("--gebaeude", type=float, default=15.0, help="Zusatzdämpfung im Gebäude dB")
    p.add_argument("--h-sender", type=float, default=10.0, help="Antennenhöhe Sender m")
    a = p.parse_args(argv)

    bw = a.bw * 1e3
    t_sym = symboldauer_s(a.sf, bw)
    pre = a.praeambel or praeambel_fuer(a.intervall, a.sf, bw)
    toa = sendezeit_s(a.nutzlast, a.sf, bw, a.cr, pre)
    i_rx = cad_mittelstrom_ma(a.sf, bw, a.intervall)
    budget = a.sendeleistung + a.g_sender + a.g_pager - a.empfindlichkeit - a.reserve

    print(f"Symboldauer          {t_sym*1000:8.3f} ms")
    print(f"Präambel             {pre:8d} Symbole = {pre*t_sym:.2f} s")
    print(f"Sendezeit            {toa:8.3f} s  (Nutzlast {a.nutzlast} Byte)")
    print(f"10 % Duty Cycle      {nachrichten_pro_stunde(toa):8d} Nachrichten/h (ohne Wiederholung)")
    print(f"                     {nachrichten_pro_stunde(toa, wiederholungen=2):8d} Nachrichten/h (je 2× gesendet)")
    print(f"Empfang (CAD+ESP)    {i_rx:8.3f} mA im Mittel")
    print(f"Max. Streckendämpf.  {budget:8.1f} dB (inkl. {a.reserve:.0f} dB Reserve)")
    f = 434.0
    for name, modell, kw in [
        ("Freiraum, Sicht", freiraumdaempfung_db, {"f_mhz": f}),
        ("Hata Land", hata_db, {"f_mhz": f, "h_basis_m": a.h_sender, "h_mobil_m": 1.5, "umgebung": "land"}),
        ("Hata Vorort", hata_db, {"f_mhz": f, "h_basis_m": a.h_sender, "h_mobil_m": 1.5, "umgebung": "vorort"}),
        ("Hata Stadt", hata_db, {"f_mhz": f, "h_basis_m": a.h_sender, "h_mobil_m": 1.5, "umgebung": "stadt"}),
    ]:
        aussen = reichweite_km(budget, modell, **kw)
        innen = reichweite_km(budget - a.gebaeude, modell, **kw)
        print(f"Reichweite {name:<16} {aussen:7.2f} km draußen, {innen:6.2f} km im Gebäude")


if __name__ == "__main__":
    main()
