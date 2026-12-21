# Architektur

Wie das System aufgebaut ist, wie eine Nachricht durch das System läuft und warum es so gebaut ist.

## Funktionsprinzip

Ein klassischer Pager ist ein reiner Empfänger: Eine Leitstelle sendet, der Pager lauscht. Dieses Projekt erweitert das Prinzip um einen Rückkanal (Quittung) und einen zweiten Übertragungsweg.

| Schritt | Was passiert | Wo |
|---|---|---|
| 1 | Benutzer meldet sich auf der Website an und schreibt eine Nachricht. | Browser → Pi 4 |
| 2 | Das Backend vergibt eine eindeutige `msg_id` und veröffentlicht die Nachricht auf dem Broker. | Pi 4 |
| 3a | Der Pager ist per LTE-M mit dem Broker verbunden und bekommt die Nachricht. | Mobilfunk |
| 3b | Gleichzeitig holt die Funksendeeinheit die Nachricht und sendet sie auf 433 MHz. | 433 MHz |
| 4 | Der Pager prüft die `msg_id`. Kennt er sie schon vom anderen Weg, verwirft er die Kopie. | Pager |
| 5 | Alarm: Motor vibriert, LED blinkt, Display zeigt Text und Empfangsweg. | Pager |
| 6 | Benutzer drückt Taster 1. Die Quittung geht per MQTT zurück, die Website zeigt „gelesen“. | Pager → Pi 4 |

**Warum zwei Wege?**
Mobilfunk deckt fast überall ab, fällt aber in Funklöchern (Keller, Tiefgarage) oder bei Netzstörungen aus. Der 433-MHz-Weg reicht nur einige hundert Meter bis wenige Kilometer, braucht aber kein Mobilfunknetz.

**Grenzen (ehrlich):**
- Der Funkweg ist nur dann unabhängig vom Internet, wenn die Funksendeeinheit direkt am Server steht (siehe [Standort der Funksendeeinheit](#standort-der-funksendeeinheit)).
- Fällt der Server selbst aus (Strom, Internetanschluss), kommt über **keinen** Weg eine Nachricht an.
- Über Funk gibt es keine Quittung, weil der Pager auf 433 MHz nur empfängt.

## Systemübersicht

```mermaid
flowchart LR
    U[Benutzer<br/>Browser] -- HTTPS + Login --> W

    subgraph PI4 [Raspberry Pi 4 Model B – Server]
        W[Website<br/>Backend]
        M[(Mosquitto<br/>MQTT-Broker)]
        DB[(SQLite)]
        W -- publish --> M
        W --- DB
    end

    M -- "MQTT über TLS, Port 8883<br/>Internet → LTE-M" --> P

    subgraph SEND [Funksendeeinheit]
        Z[Sende-Dienst]
        T[SX1278<br/>433 MHz]
        Z -- SPI --> T
    end

    M -- "MQTT (lokal oder über WireGuard)" --> Z
    T -. "433 MHz Funk" .-> P

    subgraph PAGER [Pager – ESP32]
        P[Firmware]
    end

    P -- "Quittung + Status (MQTT, nur LTE)" --> M
```

| Gerät | Rolle | Standort | Läuft |
|---|---|---|---|
| Raspberry Pi 4 Model B (1 GB, vorhanden) | Website, MQTT-Broker, Datenbank, VPN-Server | zu Hause | dauerhaft |
| Funksendeeinheit (Pi Zero 2 W + SX1278) | sendet Nachrichten auf 433 MHz | siehe unten | dauerhaft |
| Pager (ESP32) | Empfang, Alarm, Quittung | am Körper | Akku |

## Standort der Funksendeeinheit

Die Funksendeeinheit bekommt ihre Nachrichten vom Broker. Wie sie mit ihm verbunden ist, entscheidet, wie unabhängig der Funkweg wirklich ist.

| Variante | Aufbau | Unabhängig vom Internet? | Bewertung |
|---|---|---|---|
| **A – am Server** | SX1278 direkt am Pi 4 (SPI) oder Pi Zero im selben Heimnetz | **ja**, solange der Pi 4 läuft | empfohlen für den Anfang |
| B – entfernt | Pi Zero an einem anderen Ort, per WireGuard über das Internet verbunden | **nein**, VPN braucht Internet an beiden Orten | nur für größere Abdeckung |
| C – Broker im Rechenzentrum | Mosquitto und Website auf einem gemieteten Server (VPS), Pi 4 und Pi Zero sind Clients | nein, aber Stromausfall zu Hause legt das System nicht lahm | später überlegen |

**Entschieden: Variante A** (Issue [#3](https://github.com/ARB-Tester-DP-1/pager/issues/3)). Der Server steht zu Hause, das SX1278 hängt direkt an seinen GPIO-Pins. Damit entfallen der zweite Pi und das VPN, und der Funkweg funktioniert auch ohne Internet.

## Ablauf einer Nachricht

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Website (Flask)
    participant M as Mosquitto
    participant P as Pager
    participant F as Funksender
    B->>W: POST /senden (Login, CSRF-Token)
    W->>W: msg_id vergeben, in SQLite speichern
    W->>M: publish pager/p01/alarm (QoS 1)
    par Mobilfunk
        M->>P: Nachricht über LTE-M
    and Funk
        M->>F: Nachricht
        F-->>P: 433 MHz (gekürzt)
    end
    P->>P: msg_id bekannt? Kopie verwerfen
    P->>P: Alarm (Motor, LED, Display)
    Note over P: Taster 1
    P->>M: publish pager/p01/ack
    M->>W: Quittung
    W->>W: Nachricht als quittiert markieren
    B->>W: GET /verlauf → „✔ quittiert“
```

## Entwurfsentscheidungen

| Entscheidung | Gewählt | Verworfen | Begründung |
|---|---|---|---|
| Nachrichtenweg | **MQTT** mit Broker | HTTP-Polling, SMS | Push statt Abfragen spart Strom; QoS 1 und persistente Sitzungen liefern Nachrichten nach, wenn der Pager kurz offline war |
| Mobilfunk | **LTE-M** (NB-IoT als Notlösung) | 2G/GSM, LTE Cat-1 | 2G wird abgeschaltet; LTE-M ist sparsam, hat kurze Latenz und unterstützt Zellwechsel |
| Stromsparen Modem | **eDRX ~20 s** | PSM, dauerhaft verbunden | PSM macht den Pager stundenlang unerreichbar, Dauerverbindung leert den Akku |
| Zweiter Weg | **433 MHz SRD, LoRa** | BOS-Frequenzen, POCSAG auf fremden Frequenzen | anmeldefrei und legal; LoRa ist empfindlich und lässt sich gut takten |
| Doppelerkennung | **`msg_id`** im Pager | Duplikate vermeiden | QoS 1 und zwei Wege erzeugen zwangsläufig Kopien, die nur der Empfänger sicher erkennt |
| Datenbank | **SQLite** | PostgreSQL, MySQL | eine Datei, kein eigener Dienst, für wenige Geräte mehr als ausreichend |
| Website | **Flask** | Node, PHP | klein, gut lesbar, gleiche Sprache wie Sender und Simulator |
| Firmware | **PlatformIO + Arduino** | ESP-IDF pur | große Bibliotheksauswahl (TinyGSM, RadioLib), einfacher Einstieg |
| Zwei Boards, eine Firmware | **`board.h`** mit Pinbelegung je Variante | zwei Codezweige | Logik nur einmal pflegen |


## Fehlerfälle und Verhalten

| Fehler | Was der Pager tut | Was die Website zeigt |
|---|---|---|
| Kein Mobilfunknetz | Symbol „kein LTE“, Funk bleibt aktiv, Quittungen werden zwischengespeichert *(geplant, [#23](https://github.com/ARB-Tester-DP-1/pager/issues/23))* | Meldung „offen“, nicht „quittiert“ |
| Server nicht erreichbar | Neuverbindung mit wachsendem Abstand | – (Server aus) |
| Funksendeeinheit aus | merkt nichts, LTE funktioniert weiter | *(geplant)* Warnung: `sender/status` veraltet; heute keine Anzeige |
| Akku unter 3,4 V | Warnung im Display, Status an Server | Akku-Warnung beim Gerät |
| Akku unter 3,2 V | Modem aus, nur noch Funk, Display „Akku leer“ | Gerät „zuletzt gesehen“ veraltet |
| Doppelte Nachricht | verworfen | – |
| Nachricht zu lang für Funk | Funk zeigt gekürzt, LTE vollständig | – |
| Neustart des Pagers | letzte Nachrichten aus dem Flash, Broker liefert Verpasstes nach | – |
