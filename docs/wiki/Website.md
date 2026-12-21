# Website

Web-Oberfläche zum Senden von Nachrichten und Verfolgen der Quittungen. Code: [`server/web/`](https://github.com/ARB-Tester-DP-1/pager/tree/main/server/web).

## Funktionen

| Seite | Pfad | Funktion |
|---|---|---|
| Anmelden | `/login` | Benutzername + Passwort |
| Senden | `/` | Gerät, Priorität (normal/hoch), Text bis 160 Zeichen; zeigt die letzten 5 Nachrichten |
| Verlauf | `/verlauf` | letzte 200 Nachrichten mit Status „gesendet“ / „✔ quittiert“, Zeit und Weg der Quittung |
| Geräte | `/geraete` | je Pager: Akku, Signal, LTE ja/nein, Firmware, zuletzt gesehen |
| Abmelden | `POST /logout` | Sitzung beenden |

Die Oberfläche passt sich an Handy-Bildschirme und den Dunkelmodus an. Ist der Broker nicht erreichbar, zeigt jede Seite einen roten Hinweis, und Nachrichten werden nicht als gesendet gespeichert.

## Aufbau

```mermaid
flowchart LR
    R[Browser] -->|HTTP| F[Flask-Routen]
    F --> D[(SQLite<br/>pager.db)]
    F -->|publish| Q[MqttBruecke]
    Q <-->|paho-mqtt| M[(Mosquitto)]
    Q -->|ack, status| D
```

| Baustein | Aufgabe |
|---|---|
| `create_app()` | baut die Flask-App; für Tests kann ein Ersatz-MQTT-Objekt übergeben werden |
| `MqttBruecke` | Verbindung zum Broker im Hintergrund, abonniert `pager/+/ack` und `pager/+/status` |
| `verarbeite_eingang()` | schreibt Quittungen und Status in die Datenbank, ignoriert ungültige Daten |
| `neue_msg_id()` | `JJJJMMTT-NNNN`, laufend pro Tag |

## Datenbank

| Tabelle | Spalten |
|---|---|
| `benutzer` | `id`, `name`, `pw_hash` |
| `geraete` | `id` (z. B. `p01`), `bezeichnung`, `status_json`, `zuletzt` |
| `nachrichten` | `msg_id`, `geraet`, `prio`, `text`, `absender`, `gesendet`, `quittiert`, `via` |

## Konfiguration (`server/web/.env`)

| Variable | Standard | Bedeutung |
|---|---|---|
| `SECRET_KEY` | zufällig bei jedem Start | Schlüssel für Sitzungs-Cookies, **fest setzen**, sonst ist man nach jedem Neustart abgemeldet |
| `PAGER_GERAETE` | `p01` | Geräte, kommagetrennt |
| `PAGER_DB` | `server/web/pager.db` | Pfad der Datenbank |
| `MQTT_HOST`, `MQTT_PORT` | `127.0.0.1`, `1883` | Broker |
| `MQTT_USER`, `MQTT_PASSWORD` | – | Zugang (ab Phase 3: Benutzer `web`) |
| `MQTT_CA` | – | CA-Zertifikat, schaltet TLS ein |
| `MQTT_CLIENT_ID` | `web` | feste Client-ID für die persistente Sitzung |
| `COOKIE_SECURE` | `0` | hinter HTTPS auf `1` |
| `WEB_HOST`, `WEB_PORT` | `127.0.0.1`, `5000` | Adresse des Entwicklungsservers |

## Befehle

```bash
python app.py create-user <name>     # Benutzer anlegen (Passwort mind. 10 Zeichen)
python app.py                         # starten
python -m pytest server/web/tests     # Tests
```

## Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| Passwörter | nur als Hash (Werkzeug, PBKDF2/scrypt) |
| CSRF | Token in jedem Formular, Vergleich mit `compare_digest` |
| Sitzung | HttpOnly, SameSite=Lax, Secure hinter HTTPS |
| Weiterleitung nach Login | nur auf eigene Pfade (kein offener Redirect) |
| Eingaben | Gerät muss existieren, Priorität aus fester Liste, Textlänge begrenzt, Jinja-Autoescape |

## Betrieb auf dem Server

Entwicklungsserver nur lokal. Im Betrieb hinter **Nginx mit HTTPS** und als **systemd-Dienst**, siehe [ANLEITUNG_C3, 3C – Website](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#3c--website). Lokal ausprobieren: [Schnellstart](Schnellstart.md).
