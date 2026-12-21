# ESP32-Pager

[![Build](https://github.com/ARB-Tester-DP-1/pager/actions/workflows/build.yml/badge.svg)](https://github.com/ARB-Tester-DP-1/pager/actions/workflows/build.yml)
[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-blue.svg)](LICENSE)

Ein selbst gebauter Pager auf Basis eines ESP32. Nachrichten werden über eine Website abgeschickt und erreichen den Pager auf zwei Wegen:

1. **Mobilfunk (Hauptweg):** LTE-M / NB-IoT → Internet → MQTT-Broker
2. **433-MHz-Funk (Zusatzweg):** eigene Funksendeeinheit → Pager, ohne Mobilfunknetz

Der Pager vibriert, blinkt, zeigt die Nachricht auf einem OLED an und wird per Taster quittiert. Die Quittung erscheint auf der Website.

> **Hinweis:** Privates Lern- und Bastelprojekt. Es ersetzt **keinen** offiziellen Meldeempfänger (z. B. für Feuerwehr oder Rettungsdienst) und darf für keine sicherheitskritische Alarmierung verwendet werden.

```mermaid
flowchart LR
    U[Browser] -- HTTPS --> W[Website]
    W -- publish --> M[(MQTT-Broker<br/>Mosquitto)]
    M -- "TLS · LTE-M" --> P[📟 Pager<br/>ESP32]
    M --> F[Funksender] -. "433 MHz" .-> P
    P -- Quittung, Status --> M --> W
```

## Dokumentation

| | |
|---|---|
| 🌐 **[Projektwebseite](https://arb-tester-dp-1.github.io/pager/)** | Wiki und Anleitungen als durchsuchbare Webseite |
| 📖 **[Wiki](docs/wiki/Home.md)** | vollständige Dokumentation: Architektur, Hardware, Firmware, MQTT-Protokoll, Server, Funk, Sicherheit, Fehlersuche, FAQ |
| 🧪 **[Lokal testen](docs/LOKAL_TESTEN.md)** | Website + simulierter Pager auf dem eigenen PC, ganz ohne Hardware |
| 🔧 **[Bauanleitung C3](docs/ANLEITUNG_C3.md)** | Variante mit Einzelbauteilen (ESP32-C3, später ESP32-S3 + Waveshare-Modem) |
| 🔧 **[Bauanleitung LilyGO](docs/ANLEITUNG_LILYGO.md)** | Variante mit LilyGO T-SIM7080G-S3 (ESP32-S3, Modem, PMU auf einer Platine) |
| ⚖️ **[Welche Variante?](docs/ANLEITUNG.md)** | Vergleich und Entscheidungshilfe |
| 🛒 **[Einkaufsliste](docs/Pager_Einkaufsliste.xlsx)** | Teile, Preise, Links, je Variante ein Blatt |

Das Wiki liegt als Quelle in [`docs/wiki/`](docs/wiki) und wird automatisch ins GitHub-Wiki und auf die Projektwebseite übertragen. Fragen und Ideen: [Discussions](https://github.com/ARB-Tester-DP-1/pager/discussions).

## Stand

| Bereich | Stand |
|---|---|
| Dokumentation, Bauanleitungen, Schaltbilder | ✅ |
| Firmware Phase 1 (WLAN, MQTT, Alarm, Quittung, Display mit Umlauten) | ✅ kompiliert für beide Boards · ⏳ auf Hardware ungetestet |
| Firmware Mobilfunk und Funk | ⏳ Gerüst |
| Website (Login, Senden, Verlauf, Geräte) | ✅ getestet |
| Pager-Simulator | ✅ |
| Funksender | ✅ MQTT, Duty Cycle · ⏳ Funkansteuerung |
| CI: Firmware-Build, Tests, Linkprüfung | ✅ |

Details und nächste Schritte: [Roadmap](docs/wiki/Roadmap.md).

## Schnellstart

**Ohne Hardware ausprobieren** (Linux/macOS; Windows-Befehle in [LOKAL_TESTEN.md](docs/LOKAL_TESTEN.md)):

```bash
git clone https://github.com/ARB-Tester-DP-1/pager.git && cd pager

# Terminal 1: Broker
mosquitto -v -c server/mosquitto/lokal.conf

# Terminal 2: Website → http://127.0.0.1:5000
cd server/web
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt && cp .env.example .env
python app.py create-user anna
python app.py

# Terminal 3: simulierter Pager (gleiche venv)
cd tools/simulator && python pager_sim.py --manuell
```

**Firmware bauen:**

```bash
cd firmware
cp include/secrets.example.h include/secrets.h        # ausfüllen
pio run -e esp32-c3 -t upload                          # oder -e lilygo-t-sim7080g-s3
```

## Aufbau

| Teil | Technik | Ordner |
|---|---|---|
| Pager | ESP32 (C3 / S3), OLED, Vibrationsmotor, SIM7080G (LTE-M), SX1278 (433 MHz) | [`firmware/`](firmware) |
| Broker | Mosquitto, TLS, Benutzer, ACL | [`server/mosquitto/`](server/mosquitto) |
| Website | Python, Flask, SQLite | [`server/web/`](server/web) |
| Funksender | Python, paho-mqtt, SX1278 | [`sender/`](sender) |
| Simulator | Python, verhält sich wie ein Pager | [`tools/simulator/`](tools/simulator) |
| Doku | Markdown, Mermaid, SVG | [`docs/`](docs) |

## Lizenz

MIT, siehe [`LICENSE`](LICENSE).
