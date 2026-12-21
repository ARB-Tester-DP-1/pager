# ESP32-Pager – Wiki

Ein selbst gebauter Pager auf Basis eines ESP32. Nachrichten werden über eine Website abgeschickt und erreichen den Pager auf zwei Wegen: über **Mobilfunk (LTE-M)** und zusätzlich über **433-MHz-Funk**. Der Pager vibriert, blinkt, zeigt den Text an und schickt per Tastendruck eine Quittung zurück.

> **Kein Meldeempfänger-Ersatz.** Privates Lern- und Bastelprojekt, nicht für sicherheitskritische Alarmierung. Siehe [Rechtliches](Rechtliches.md).

```mermaid
flowchart LR
    B[Website] --> M[(MQTT-Broker)]
    M -- LTE-M --> P[📟 Pager]
    M --> F[Funksender] -. 433 MHz .-> P
    P -- Quittung --> M
```

## Wo anfangen?

| Ich möchte … | Seite |
|---|---|
| das System **ohne Hardware ausprobieren** | [Schnellstart](Schnellstart.md) · [Simulator](Simulator.md) |
| verstehen, **wie es funktioniert** | [Architektur](Architektur.md) |
| eine **Hardware-Variante wählen** | [Hardware-Varianten](Hardware-Varianten.md) |
| den Pager **bauen** | [Bauanleitung C3](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md) · [Bauanleitung LilyGO](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md) |
| wissen, **was fertig ist** | [Stand und Roadmap](Roadmap.md) |
| ein **Problem lösen** | [Fehlersuche](Fehlersuche.md) · [FAQ](FAQ.md) |

## Alle Seiten

**Grundlagen**
- [Architektur](Architektur.md) – Aufbau, Nachrichtenablauf, Entwurfsentscheidungen, Fehlerfälle
- [Schnellstart](Schnellstart.md) – lokal testen, bauen, betreiben

**Hardware**
- [Hardware-Varianten](Hardware-Varianten.md) – C3 oder LilyGO
- [Hardware C3](Hardware-C3.md) – Bauteile, Schaltungen, Pinbelegung
- [Hardware LilyGO](Hardware-LilyGO.md) – Board, PMU, Pinbelegung
- [Stromverbrauch](Stromverbrauch.md) – Strombudget, Schlafmodi, Messen
- [Einkaufsliste](Einkaufsliste.md)

**Software**
- [Firmware](Firmware.md) – Aufbau, Build, Konfiguration
- [MQTT-Protokoll](MQTT-Protokoll.md) – Themen und Nachrichtenformate
- [Website](Website.md) – Funktionen, Konfiguration, Betrieb
- [Server und Broker](Server-und-Broker.md) – Mosquitto, TLS, Benutzer
- [Funkweg 433 MHz](Funk-433-MHz.md) – Protokoll, Taktung, Funksender
- [Konzept Mobilfunk](Konzept-Mobilfunk.md) – SIM, Erreichbarkeit, Datenbudget, Schlafmodi, Testplan
- [Konzept Funk](Konzept-Funk.md) – Sendezeit, Link-Budget, Paketformat v2, Testplan
- [Tests und CI](Tests-und-CI.md)
- [Simulator](Simulator.md) – simulierter Pager zum Testen ohne Hardware

**Betrieb und Projekt**
- [Sicherheit](Sicherheit.md)
- [Fehlersuche](Fehlersuche.md)
- [Rechtliches](Rechtliches.md)
- [Stand und Roadmap](Roadmap.md)
- [Mitwirken](Mitwirken.md)
- [FAQ](FAQ.md)
- [Glossar](Glossar.md)
