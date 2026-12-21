#!/usr/bin/env python3
"""Datenverbrauch des Pagers über LTE-M (MQTT über TLS über TCP/IPv4).

Gezählt wird, was der Mobilfunkanbieter abrechnet: IP-Pakete inklusive Kopfdaten.
Alle Größen sind Schätzungen; nach dem Aufbau mit dem echten Verbrauch im Portal
des SIM-Anbieters vergleichen.

Aufruf:  python mobilfunk.py
         python mobilfunk.py --keepalive 60 --nachrichten 20
"""
from __future__ import annotations

import argparse

IP_TCP = 52          # IPv4 20 + TCP 20 + TCP-Zeitstempel 12
TLS_RECORD = 29      # TLS 1.2 AES-GCM: Kopf 5 + expliziter Nonce 8 + Tag 16


def paket(nutzdaten: int) -> int:
    """Bytes auf der Leitung für einen TLS-Record mit MQTT-Nutzdaten in einem TCP-Segment."""
    return IP_TCP + TLS_RECORD + nutzdaten


def keepalive_bytes() -> int:
    # PINGREQ (2) hoch, PINGRESP (2) runter, je ein reines TCP-ACK zurück
    return paket(2) + paket(2) + 2 * IP_TCP


def nachricht_bytes(text_bytes: int = 120) -> int:
    # Alarm (JSON ~ 60 + Text, MQTT-Kopf ~ 25) runter, PUBACK (4) hoch,
    # Quittung (JSON ~ 80, Kopf ~ 20) hoch, PUBACK runter, ACKs
    alarm = paket(85 + text_bytes)
    quittung = paket(100)
    return alarm + paket(4) + quittung + paket(4) + 4 * IP_TCP


def status_bytes() -> int:
    return paket(110) + IP_TCP


def verbindung_bytes(tls_handshake: int = 3500) -> int:
    # DNS (~200), TCP-Aufbau (3 × 60), TLS-Handshake, CONNECT/CONNACK, SUBSCRIBE/SUBACK
    return 200 + 3 * 60 + tls_handshake + paket(60) + paket(4) + paket(30) + paket(5) + 4 * IP_TCP


def verbrauch(keepalive_s: float, nachrichten_tag: float, status_min: float,
              verbindungen_tag: float, tls_handshake: int = 3500, text_bytes: int = 120) -> dict:
    tag = (86400 / keepalive_s * keepalive_bytes()
           + nachrichten_tag * nachricht_bytes(text_bytes)
           + 1440 / status_min * status_bytes()
           + verbindungen_tag * verbindung_bytes(tls_handshake))
    monat = tag * 30.4 / 1e6
    jahr = tag * 365 / 1e6
    return {"tag_kb": tag / 1e3, "monat_mb": monat, "jahr_mb": jahr,
            "jahre_500mb": 500 / jahr if jahr else float("inf")}


def mittelstrom_ma(keepalive_s: float, i_ruhe_ma: float = 1.0, t_aktiv_s: float = 2.0,
                   i_aktiv_ma: float = 120.0, t_nachlauf_s: float = 10.0,
                   i_nachlauf_ma: float = 20.0) -> float:
    """Grobe Schätzung des mittleren Modemstroms.

    i_ruhe_ma: Ruhestrom mit DRX/eDRX inkl. Paging (SIM7080G: Sleep 0,6 mA laut SIMCom).
    Jede Keep-Alive-Runde: t_aktiv_s Senden/Empfangen, danach t_nachlauf_s im
    RRC-Connected-Zustand, bis das Netz die Verbindung freigibt (netzabhängig).
    """
    ladung = t_aktiv_s * i_aktiv_ma + t_nachlauf_s * i_nachlauf_ma
    return i_ruhe_ma + ladung / keepalive_s


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Datenverbrauch LTE-M")
    p.add_argument("--keepalive", type=float, default=300, help="MQTT-Keep-Alive in s")
    p.add_argument("--nachrichten", type=float, default=10, help="Nachrichten pro Tag")
    p.add_argument("--status", type=float, default=30, help="Status alle n Minuten")
    p.add_argument("--verbindungen", type=float, default=4, help="Neuverbindungen pro Tag")
    p.add_argument("--handshake", type=int, default=3500, help="TLS-Handshake in Byte")
    a = p.parse_args(argv)

    print(f"Keep-Alive-Runde     {keepalive_bytes():6d} Byte")
    print(f"Nachricht+Quittung   {nachricht_bytes():6d} Byte")
    print(f"Status               {status_bytes():6d} Byte")
    print(f"Neuverbindung        {verbindung_bytes(a.handshake):6d} Byte")
    v = verbrauch(a.keepalive, a.nachrichten, a.status, a.verbindungen, a.handshake)
    print(f"\nPro Tag  {v['tag_kb']:8.1f} kB")
    print(f"Pro Monat{v['monat_mb']:8.2f} MB")
    print(f"Pro Jahr {v['jahr_mb']:8.1f} MB  → 500 MB reichen {v['jahre_500mb']:.1f} Jahre")
    print("\nKeep-Alive-Vergleich (sonst gleiche Werte):")
    for ka in (60, 120, 300, 600, 1200, 1800):
        w = verbrauch(ka, a.nachrichten, a.status, a.verbindungen, a.handshake)
        print(f"  {ka:5d} s: {w['jahr_mb']:7.1f} MB/Jahr, 500 MB reichen {w['jahre_500mb']:5.1f} Jahre,"
              f" Modem im Mittel ca. {mittelstrom_ma(ka):.2f} mA")


if __name__ == "__main__":
    main()
