# Hardware-Varianten

Der Pager lässt sich als **Variante C3** (Einzelbauteile) oder als **Variante LilyGO** (fertiges Board mit Modem und Energieverwaltung) bauen. Details je Variante: [Hardware C3](Hardware-C3.md), [Hardware LilyGO](Hardware-LilyGO.md).

Der Pager lässt sich auf zwei Arten bauen. Software, Server, Funksender und die Schaltungen für Motor, LED, Taster und Display sind in beiden gleich. Unterschiedlich sind der Mikrocontroller, das Mobilfunkmodem und die Stromversorgung.

| | **[Variante C3 – Einzelbauteile](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md)** | **[Variante LilyGO](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md)** |
|---|---|---|
| Mikrocontroller | ESP32-C3 (Phase 1–2), danach ESP32-S3 | ESP32-S3 von Anfang an |
| Mobilfunk | Waveshare-SIM7080G-Board, selbst verkabelt | SIM7080G fest auf dem Board |
| Akku | LiPo 1000 mAh, flach | 18650, ca. 3000–3500 mAh, rund |
| Laden | TP4056-Platine | PMU AXP2101 auf dem Board |
| 3,3 V | LDO selbst einbauen | PMU |
| Akkuspannung messen | Spannungsteiler | PMU |
| Modem schlafen / wecken | RI und DTR selbst verkabeln | RI und DTR schon verbunden |
| Board-Wechsel vor Phase 3 | ja, Pins ändern sich | nein |
| Bauform | frei wählbar, mit eigener Platine sehr flach möglich | länglich, ca. 11 × 3,2 × 2 cm plus Akku |
| Laufzeit (Schätzung) | ca. 17 Tage | ca. 46 Tage |
| Lerneffekt Elektronik | **hoch**: Laden, Spannungsregelung, Modemanschluss | mittel: Schwerpunkt Software |
| Risiko beim Üben | gering, C3 kostet ca. 10 € | höher, ein Fehler trifft das teurere Board |
| Teilekosten Hardware (ohne Pi, Stand 12/2026) | siehe Einkaufsliste, Blatt „Variante C3“ | siehe Einkaufsliste, Blatt „Variante LilyGO“ |

### Entscheidungshilfe

```mermaid
flowchart TD
    A{Soll der fertige Pager<br/>möglichst flach sein?} -- ja --> C3[Variante C3<br/>+ später eigene Platine]
    A -- egal --> B{Willst du Laden, Spannungsregelung<br/>und Modemanschluss selbst bauen<br/>und verstehen?}
    B -- ja --> C3
    B -- nein, lieber schnell<br/>zur funktionierenden Software --> L[Variante LilyGO]
```

### Gemeinsame Teile

Diese Abschnitte stehen nur in der C3-Anleitung, die LilyGO-Anleitung verlinkt darauf:

| Thema | Abschnitt |
|---|---|
| Werkzeug, Sicherheit, Steckbrett, Bauteile erkennen | [Teil 0](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#teil-0--vorbereitung) |
| LED, Taster, OLED, Motor-Treiber (Schaltung) | [Schritte 1.3–1.6](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#schritt-13--led) |
| MQTT-Broker im Heimnetz | [Schritt 1.7](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#schritt-17--mqtt-broker-auf-dem-raspberry-pi) |
| Server absichern (TLS, Benutzer, Router, Firewall) | [3A](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#3a--server-absichern) |
| AT-Befehle des Modems | [Schritt 3.8](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#schritt-38--at-befehle-von-hand-testen) |
| Website | [3C](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#3c--website) |
| Funk: Leistung, Präambel, Sender, Reichweite | [Phase 4](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#phase-4--433-mhz-funk) |
| Fehlersuche, Messprotokoll | [Anhänge](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#anhang-a--fehlersuche) |

### Firmware

Eine Firmware für beide Varianten. Die Variante wählt man in PlatformIO über die Umgebung:

| Variante | Umgebung | Pins in `firmware/include/board.h` |
|---|---|---|
| C3 | `esp32-c3` (Standard) | Abschnitt `ESP32-C3-DevKitM-1` |
| LilyGO | `lilygo-t-sim7080g-s3` | Abschnitt `BOARD_LILYGO` |
