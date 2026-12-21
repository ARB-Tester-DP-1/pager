# Fehlersuche

Grundregel: **vom Einfachen zum Komplizierten** – erst Strom, dann Verkabelung, dann Software.

```mermaid
flowchart TD
    A[Etwas funktioniert nicht] --> B{Liegen 3,3 V an<br/>VCC und GND des Moduls?}
    B -- nein --> B1[Stromversorgung, Schienen,<br/>Kabel prüfen]
    B -- ja --> C{Wird das Modul erkannt?<br/>I2C-Scanner / AT / SPI}
    C -- nein --> C1[Signalleitungen: vertauscht?<br/>Lötstelle? richtiger Pin im Code?]
    C -- ja --> D{Einzeltest-Code<br/>funktioniert?}
    D -- nein --> D1[Bibliothek, Adresse,<br/>Einstellungen prüfen]
    D -- ja --> E[Fehler liegt im<br/>Zusammenspiel der Firmware]
```

## Ausführliche Tabellen

| Bereich | Wo |
|---|---|
| Hardware allgemein, Upload, Display, Motor, MQTT, TLS, Modem, Funk | [ANLEITUNG_C3, Anhang A](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#anhang-a--fehlersuche) |
| LilyGO: Akku, PMU, Bootmodus, SIM, Antenne | [ANLEITUNG_LILYGO, Anhang](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md#anhang--fehlersuche-lilygo) |
| Website, Simulator, Mosquitto auf dem PC | [LOKAL_TESTEN, Abschnitt 6](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/LOKAL_TESTEN.md#6-typische-fehler) |

## Häufigste Fehler

| Symptom | Wahrscheinlichste Ursache |
|---|---|
| Upload schlägt fehl | Ladekabel statt Datenkabel; Bootmodus (BOOT halten, RST drücken) |
| ESP32 startet neu, wenn der Motor anläuft | Freilaufdiode fehlt oder falsch herum |
| Display bleibt schwarz | SDA/SCL oder VCC/GND vertauscht, Adresse 0x3D statt 0x3C |
| `MQTT verbinden ... Fehler -2` | Broker nicht erreichbar (IP, Port, Firewall) |
| `Fehler 4` / `5` | Benutzer, Passwort oder ACL |
| TLS-Verbindung scheitert | Hostname passt nicht zum Zertifikat, falsche CA, Uhrzeit |
| Nachricht bleibt auf „gesendet“ | Pager/Simulator offline, falsche Pager-ID |
| Modem antwortet nicht | PWRKEY-Logik, TX/RX vertauscht, (LilyGO) DC3 aus |
| `+CPIN: NOT INSERTED` | SIM nach dem Einschalten eingelegt |
| Funk kommt nicht an | Einstellungen auf Sender und Empfänger nicht identisch |

## Diagnosewerkzeuge

| Werkzeug | Wofür |
|---|---|
| Multimeter | Spannung, Durchgang, Strom |
| Serieller Monitor (`pio device monitor`) | Ausgaben der Firmware |
| I2C-Scanner | welche I2C-Adressen antworten |
| `mosquitto_sub -t 'pager/#' -v` | alles mitlesen, was über den Broker geht |
| `journalctl -u mosquitto` | Broker-Log (Anmeldefehler, TLS) |
| Pager-Simulator | Server testen, ohne dass der Pager beteiligt ist |
