#!/usr/bin/env python3
"""Funksendeeinheit.

Abonniert Nachrichten vom Broker und gibt sie an das Funkmodul weiter.
Siehe docs/wiki/Funk-433-MHz.md, docs/wiki/Rechtliches.md und docs/ANLEITUNG_C3.md, Phase 4.

Konfiguration über Umgebungsvariablen (z. B. in /etc/pager/sender.env).
"""
import json
import os
import time
from collections import deque

import paho.mqtt.client as mqtt  # pip install paho-mqtt

# Muss zum Namen im Server-Zertifikat passen, sonst schlägt die TLS-Prüfung fehl.
# Bei VPN: in /etc/hosts "10.8.0.1 pager.example.dyndns.org" eintragen.
BROKER = os.getenv("MQTT_HOST", "pager.example.dyndns.org")
PORT = int(os.getenv("MQTT_PORT", "8883"))
USER = os.getenv("MQTT_USER", "sender")
PASSWORD = os.getenv("MQTT_PASSWORD", "")
CA_CERT = os.getenv("MQTT_CA", "/etc/pager/ca.crt")

MAX_TEXT_BYTES = 64          # Funk-Nutzlast, siehe docs/wiki/Funk-433-MHz.md
AIRTIME_S = 2.5              # geschätzte Sendedauer pro Nachricht (Präambel + Daten)
DUTY_CYCLE = 0.10            # max. 10 % pro Stunde (433,05–434,79 MHz)

_sendezeiten = deque()       # Zeitpunkte der Sendungen der letzten Stunde


def kuerzen(text: str, max_bytes: int = MAX_TEXT_BYTES) -> bytes:
    """Kürzt UTF-8-Text auf max_bytes, ohne ein Zeichen zu zerschneiden."""
    roh = text.encode("utf-8")
    if len(roh) <= max_bytes:
        return roh
    return roh[: max_bytes - 3].decode("utf-8", errors="ignore").encode("utf-8") + "…".encode("utf-8")


def duty_cycle_frei() -> bool:
    jetzt = time.monotonic()
    while _sendezeiten and jetzt - _sendezeiten[0] > 3600:
        _sendezeiten.popleft()
    return (len(_sendezeiten) + 1) * AIRTIME_S <= 3600 * DUTY_CYCLE


def funk_senden(msg_id: str, text: bytes) -> None:
    if not duty_cycle_frei():
        print(f"[Funk] {msg_id} NICHT gesendet: Duty-Cycle-Grenze erreicht")
        return
    _sendezeiten.append(time.monotonic())
    # TODO: an SX1278 bzw. an den Funk-ESP32 (serielle Schnittstelle) übergeben
    print(f"[Funk] {msg_id}: {text.decode('utf-8')}")


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print("Verbindung abgelehnt:", reason_code)
        return
    # Hier abonnieren, damit das Abo nach jedem Neuverbinden wieder besteht
    client.subscribe("pager/+/alarm", qos=1)
    print("Verbunden, abonniert pager/+/alarm")


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload)
        if not isinstance(data, dict):
            raise ValueError("kein JSON-Objekt")
        msg_id = str(data["msg_id"])
        text = str(data.get("text", ""))
    except (ValueError, KeyError, TypeError) as e:
        print("Ungültige Nachricht verworfen:", e)
        return
    funk_senden(msg_id, kuerzen(text))


def main():
    # Feste Client-ID + clean_session=False: der Broker hebt Nachrichten auf,
    # die während eines Verbindungsabbruchs ankommen.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id="sender-1", clean_session=False)
    client.username_pw_set(USER, PASSWORD)
    client.tls_set(ca_certs=CA_CERT)
    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.connect(BROKER, PORT, keepalive=60)
    client.loop_forever(retry_first_connection=True)


if __name__ == "__main__":
    main()
