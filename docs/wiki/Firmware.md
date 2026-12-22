# Firmware

Aufbau, Konfiguration und Build der Pager-Firmware für beide Hardware-Varianten.

## Überblick

| | |
|---|---|
| Ordner | [`firmware/`](https://github.com/ARB-Tester-DP-1/pager/tree/main/firmware) |
| Umgebung | PlatformIO, Framework Arduino (espressif32 6.9.0) |
| Umgebungen | `esp32-c3` (Standard), `lilygo-t-sim7080g-s3` |
| Stand | Phase 1 (WLAN, MQTT, Alarm, Quittung) fertig und kompiliert; Mobilfunk und Funk als Gerüst |

## Dateien

| Datei | Inhalt | Stand |
|---|---|---|
| `platformio.ini` | Umgebungen, Bibliotheken mit festen Versionen | fertig |
| `include/board.h` | Pinbelegung je Variante | fertig, LilyGO-Pins gegen Pinout prüfen |
| `include/secrets.example.h` | Vorlage für Zugangsdaten → `secrets.h` | fertig |
| `include/version.h` | Firmware-Version (`FW_VERSION`) | fertig |
| `include/toene.h` | Tonmuster des Piepsers (hoch/normal) | fertig |
| `include/akku.h` | Akkuspannung → Prozent (Kennlinie), Plausibilitätsprüfung | fertig, Kennlinie nach Messung anpassen |
| `src/main.cpp` | WLAN, MQTT, Doppelerkennung, Quittung, entprellte Taster, Statusmeldung | Phase 1 fertig |
| `src/display.cpp` | OLED, UTF-8 → CP437 (Umlaute), Kopfzeile (Uhrzeit, Datum, ! bei hoher Priorität, ▲▼), Wortumbruch, Zeilenumbrüche, Blättern in Seiten zu 7 Zeilen | fertig |
| `src/alarm.cpp` | Motor- und LED-Muster, nicht blockierend, Auto-Stopp nach 60 s | fertig |
| `src/pmu.cpp` | AXP2101: Laden, Akkuspannung, Modemversorgung (nur LilyGO) | fertig |
| `src/lte.cpp` | Modem, MQTT über LTE | Gerüst |
| `src/radio.cpp` | SX1278, getakteter Empfang | Gerüst |

## Bauen und Hochladen

```bash
cd firmware
cp include/secrets.example.h include/secrets.h     # einmalig, dann ausfüllen
pio run -e esp32-c3 -t upload                       # oder -e lilygo-t-sim7080g-s3
pio device monitor -e esp32-c3
```

## Variante wählen

Die Pins stehen in `include/board.h`. Die Umgebung `lilygo-t-sim7080g-s3` setzt `-DBOARD_LILYGO`, dadurch gilt der LilyGO-Abschnitt und `pmu.cpp` wird mitkompiliert. Für ein anderes Board einen neuen Abschnitt in `board.h` und eine neue Umgebung in `platformio.ini` anlegen.

## Konfiguration (`secrets.h`)

| Konstante | Phase 1 | ab Phase 3 |
|---|---|---|
| `WIFI_SSID`, `WIFI_PASSWORD` | eigenes WLAN (nur 2,4 GHz) | entfällt |
| `MQTT_HOST` | IP des Brokers im Heimnetz | DynDNS-Name |
| `MQTT_PORT` | 1883 | 8883 |
| `MQTT_USER`, `MQTT_PASSWORD` | beliebig | eigener Benutzer je Pager |
| `PAGER_ID` | `p01` | `p01` |
| `APN` | – | `iot.1nce.net` |
| `MQTT_CA_CERT` | – | Inhalt von `ca.crt` |

`secrets.h` steht in `.gitignore` und wird nie hochgeladen.

## Bibliotheken

| Bibliothek | Zweck |
|---|---|
| Adafruit SSD1306, Adafruit GFX | Display |
| Adafruit INA219 | Strommessung (Entwicklung) |
| PubSubClient | MQTT |
| ArduinoJson 7 | Nachrichten lesen und schreiben |
| TinyGSM | SIM7080G |
| RadioLib | SX1278 (LoRa/FSK) |
| XPowersLib | AXP2101 (nur LilyGO) |

## Verhalten Phase 1

| Ereignis | Reaktion |
|---|---|
| Nachricht auf `pager/<id>/alarm` | JSON prüfen, `msg_id` gegen die letzten 20 prüfen, Text anzeigen, Alarm starten |
| ungültiges JSON, kein Objekt, keine `msg_id` | verwerfen, Meldung im seriellen Monitor |
| Taster 1 kurz | Alarm stoppen, Quittung auf `pager/<id>/ack` |
| Taster 1 lang (1 s) | Display ein/aus |
| Taster 2 kurz | nächste Seite, nach der letzten wieder die erste; schaltet ein ausgeschaltetes Display ein |
| Taster 2 lang (1 s) | lautlos ein/aus, bleibt nach Neustart erhalten; Kopfzeile zeigt `x` |
| Alarm | Vibration und LED 500 ms an/aus; Piepser je nach Priorität (siehe [Hardware C3, Piepser](Hardware-C3.md#piepser-passiver-piezo-schallwandler-4-khz)) |
| Alarm 60 s ohne Reaktion | Motor und LED aus, Nachricht bleibt offen |
| WLAN weg | automatische Neuverbindung |
| MQTT weg | Neuverbindung alle 5 s, persistente Sitzung (Broker liefert nach) |
| nach jedem Verbinden und alle 30 min | Status auf `pager/<id>/status` mit retain: Akku (nur wenn plausibel, also zwischen 2,5 und 4,5 V), WLAN-Signal, `lte: false`, Firmware-Version |

## Geplanter Zustandsautomat (ab Phase 3)
```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> Verbinden: Hardware initialisiert
    Verbinden --> Bereit: LTE + MQTT verbunden
    Verbinden --> Bereit: Zeitüberschreitung 120 s (nur Funk)
    Bereit --> Schlaf: 30 s keine Aktivität
    Schlaf --> Bereit: Interrupt (Modem, Funk, Taster)
    Bereit --> Alarm: neue Nachricht
    Alarm --> Anzeige: Taster 1 (quittiert)
    Alarm --> Anzeige: 60 s ohne Reaktion
    Anzeige --> Bereit: Display aus
```

**Ablauf beim Empfang:**

1. Nachricht kommt über LTE (MQTT) oder Funk (SX1278).
2. `msg_id` mit den letzten 20 gespeicherten IDs vergleichen. Bekannt → verwerfen.
3. *(geplant, [#45](https://github.com/ARB-Tester-DP-1/pager/issues/45))* Nachricht im Ringspeicher ablegen (letzte 10 Nachrichten, zusätzlich im Flash, damit sie einen Neustart überstehen). **Heute** gibt es nur eine offene Meldung: eine zweite ersetzt die erste.
4. Alarm: Vibrationsmuster nach Priorität, LED blinkt, Text und Weg („LTE“ / „FUNK“) im Display.
5. Taster 1 → Alarm stoppen, Quittung per MQTT senden.
6. *(geplant, [#23](https://github.com/ARB-Tester-DP-1/pager/issues/23))* Kein LTE → Quittung in einer Warteschlange speichern und senden, sobald LTE wieder da ist. **Heute** geht eine Quittung ohne Verbindung verloren.

| Priorität | Vibrationsmuster | Dauer |
|---|---|---|
| `normal` | 500 ms an / 500 ms aus (geplant: 2 × kurz, einmalig) | bis zur Quittung, max. 60 s |
| `hoch` | 500 ms an / 500 ms aus | bis zur Quittung, max. 60 s |

Den Unterschied macht heute der Piepser (siehe `include/toene.h`): Einsatzmeldungen spielen eine aufsteigende Tonfolge, Freitext eine auf und ab; Priorität „hoch“ wiederholt sie alle 3 s, „normal“ alle 10 s.

**Verbindungsüberwachung:**
- MQTT-Keep-Alive 300 s, angepasst an eDRX.
- Bei Verbindungsverlust neu verbinden mit wachsendem Abstand (5 s, 10 s, 20 s … bis 5 min).
- Alle 30 min Status an `pager/<id>/status` (Akku, Signal, Weg).
- Zeigt im Display ein Symbol für LTE verbunden / getrennt.
