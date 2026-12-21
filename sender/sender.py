#!/usr/bin/env python3
"""Funksendeeinheit (Raspberry Pi Zero 2 W).

Abonniert Nachrichten vom Broker über das VPN und sendet sie mit dem SX1278
auf 433 MHz. Siehe README Abschnitte 6.3 und 10 (Sendeleistung, Duty Cycle).
"""
import json
import os

import paho.mqtt.client as mqtt  # pip install paho-mqtt

BROKER = os.getenv("MQTT_HOST", "10.8.0.1")
PORT = int(os.getenv("MQTT_PORT", "8883"))
USER = os.getenv("MQTT_USER", "sender")
PASSWORD = os.getenv("MQTT_PASSWORD", "")
CA_CERT = os.getenv("MQTT_CA", "/etc/pager/ca.crt")


def funk_senden(msg_id: str, text: str) -> None:
    # TODO: SX1278 ansteuern, Text kürzen, Duty Cycle einhalten
    print(f"[Funk] {msg_id}: {text[:40]}")


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload)
        funk_senden(data["msg_id"], data["text"])
    except (ValueError, KeyError) as e:
        print("Ungültige Nachricht:", e)


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(USER, PASSWORD)
    client.tls_set(ca_certs=CA_CERT)
    client.on_message = on_message
    client.connect(BROKER, PORT)
    client.subscribe("pager/+/alarm", qos=1)
    client.loop_forever()


if __name__ == "__main__":
    main()
