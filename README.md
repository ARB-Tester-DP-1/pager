# ESP32-Pager

[![Build](https://github.com/ARB-Tester-DP-1/pager/actions/workflows/build.yml/badge.svg)](https://github.com/ARB-Tester-DP-1/pager/actions/workflows/build.yml)

Ein selbst gebauter Pager auf Basis eines ESP32. Nachrichten werden über eine Weboberfläche abgeschickt und erreichen den Pager auf zwei Wegen:

1. **Mobilfunk (Hauptweg):** LTE-M / NB-IoT → Internet → MQTT-Broker → Pager
2. **433-MHz-Funk (Zusatzweg):** eigene Funksendeeinheit → Pager, ohne Mobilfunknetz

Der Pager vibriert, blinkt, zeigt die Nachricht auf einem OLED an und wird per Taster quittiert. Die Quittung geht über Mobilfunk zurück an den Server.

> **Bauanleitung:** Schritt für Schritt mit Schaltbildern, in zwei Hardware-Varianten:
> - [`docs/ANLEITUNG_C3.md`](docs/ANLEITUNG_C3.md) – Einzelbauteile (ESP32-C3, später ESP32-S3 + Waveshare-Modem)
> - [`docs/ANLEITUNG_LILYGO.md`](docs/ANLEITUNG_LILYGO.md) – LilyGO T-SIM7080G-S3 (ESP32-S3, Modem und PMU auf einer Platine)
>
> Vergleich und Entscheidungshilfe: [`docs/ANLEITUNG.md`](docs/ANLEITUNG.md)
>
> **Ohne Hardware ausprobieren:** Website + Pager-Simulator auf dem eigenen PC, siehe [`docs/LOKAL_TESTEN.md`](docs/LOKAL_TESTEN.md)

> **Hinweis:** Dies ist ein privates Lern- und Bastelprojekt. Es ersetzt **keinen** offiziellen Meldeempfänger (z. B. für Feuerwehr oder Rettungsdienst) und darf für keine sicherheitskritische Alarmierung verwendet werden.

---

## Inhaltsverzeichnis

1. [Funktionsprinzip](#1-funktionsprinzip)
2. [Systemübersicht](#2-systemübersicht)
3. [Komponenten im Detail](#3-komponenten-im-detail)
4. [Schaltung und Pinbelegung](#4-schaltung-und-pinbelegung)
5. [Stromversorgung und Akkulaufzeit](#5-stromversorgung-und-akkulaufzeit)
6. [Software-Architektur](#6-software-architektur)
7. [MQTT-Themen und Nachrichtenformat](#7-mqtt-themen-und-nachrichtenformat)
8. [Funkweg im Detail](#8-funkweg-im-detail)
9. [Sicherheit](#9-sicherheit)
10. [Aufbau Schritt für Schritt](#10-aufbau-schritt-für-schritt)
11. [Fehlerfälle und Verhalten](#11-fehlerfälle-und-verhalten)
12. [Rechtliches zum Funk](#12-rechtliches-zum-funk)
13. [Einkaufsliste](#13-einkaufsliste)
14. [Offene Punkte und Entscheidungen](#14-offene-punkte-und-entscheidungen)
15. [Repository-Struktur](#15-repository-struktur)
16. [Glossar](#16-glossar)

---

## 1. Funktionsprinzip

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
- Der Funkweg ist nur dann unabhängig vom Internet, wenn die Funksendeeinheit direkt am Server steht (siehe [Abschnitt 2.1](#21-standort-der-funksendeeinheit)).
- Fällt der Server selbst aus (Strom, Internetanschluss), kommt über **keinen** Weg eine Nachricht an.
- Über Funk gibt es keine Quittung, weil der Pager auf 433 MHz nur empfängt.

---

## 2. Systemübersicht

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
| Funksendeeinheit (Pi Zero 2 W + SX1278) | sendet Nachrichten auf 433 MHz | siehe 2.1 | dauerhaft |
| Pager (ESP32) | Empfang, Alarm, Quittung | am Körper | Akku |

### 2.1 Standort der Funksendeeinheit

Die Funksendeeinheit bekommt ihre Nachrichten vom Broker. Wie sie mit ihm verbunden ist, entscheidet, wie unabhängig der Funkweg wirklich ist.

| Variante | Aufbau | Unabhängig vom Internet? | Bewertung |
|---|---|---|---|
| **A – am Server** | SX1278 direkt am Pi 4 (SPI) oder Pi Zero im selben Heimnetz | **ja**, solange der Pi 4 läuft | empfohlen für den Anfang |
| B – entfernt | Pi Zero an einem anderen Ort, per WireGuard über das Internet verbunden | **nein**, VPN braucht Internet an beiden Orten | nur für größere Abdeckung |
| C – Broker im Rechenzentrum | Mosquitto und Website auf einem gemieteten Server (VPS), Pi 4 und Pi Zero sind Clients | nein, aber Stromausfall zu Hause legt das System nicht lahm | später überlegen |

**Entscheidung offen** (siehe [Abschnitt 14](#14-offene-punkte-und-entscheidungen)). Bei Variante A entfällt der zweite Pi und das VPN.

---

## 3. Komponenten im Detail

### 3.1 Pager

#### ESP32-Entwicklungsboard (Mikrocontroller)
Das „Gehirn“ des Pagers. Steuert alle Bauteile, verarbeitet Nachrichten und schläft zwischendurch, um Strom zu sparen.

- **Phase 1–2:** ESP32-C3-DevKitM-1 (RISC-V, 1 Kern, 160 MHz, WLAN, Bluetooth LE). Günstig und für Display, Motor, LED und Taster ausreichend.
- **Ab Phase 3:** ESP32-S3. Der C3 hat nach Abzug von Flash-, USB-, Boot- und Programmier-Pins nur etwa 8 frei nutzbare Pins. Mobilfunk (UART + PWRKEY = 3 Pins) und Funk (SPI + RST + DIO = 6–7 Pins) passen zusätzlich zu Display, Motor, LED und Tastern nicht mehr darauf.
- Logikpegel **3,3 V**. Kein Pin verträgt 5 V.

#### Variante LilyGO: T-SIM7080G-S3
Eine Platine mit ESP32-S3 (16 MB Flash, 8 MB Octal-PSRAM), SIM7080G, 18650-Akkuhalter und der Energieverwaltung **AXP2101** (PMU). Ersetzt ESP32-Board, Waveshare-Board, LiPo, TP4056, LDO und Spannungsteiler.

| | Variante C3 (Einzelbauteile) | Variante LilyGO |
|---|---|---|
| Verkabelung Modem | ca. 6 Leitungen zum Waveshare-Board | fest verdrahtet |
| Baugröße | frei, mit eigener Platine flach | ca. 11 × 3,2 × 2 cm plus 18650 |
| Akku | LiPo 1000 mAh | 18650, ca. 3000–3500 mAh |
| Stromversorgung | selbst lösen (TP4056, LDO, Elko) | PMU auf der Platine |
| Modem schlafen / wecken | RI, DTR selbst verkabeln | RI (GPIO3), DTR (GPIO42) verbunden |
| Lerneffekt Elektronik | hoch | mittel |
| Laufzeit (Schätzung) | ca. 17 Tage | ca. 46 Tage |

> **Board-Version beachten:** Es gibt eine ältere Version **mit AXP2101 (H606)** und eine neuere „Standard“-Serie **ohne** AXP2101 mit anderer Pinbelegung. Dieses Projekt bezieht sich auf die Version **mit PMU**.

LilyGO-spezifische Hinweise aus dem Hersteller-Repository: GPIO 35–37 gehören zum PSRAM, DC1 (ESP32) nie verstellen, BLDO1 (Pegelwandler zum Modem) nie abschalten, SIM nur vor dem Einschalten einlegen, GPS und Mobilfunk nicht gleichzeitig. Ohne NTC muss die Temperaturmessung der PMU abgeschaltet werden, sonst lädt der Akku nicht.

Vollständige Anleitung: [`docs/ANLEITUNG_LILYGO.md`](docs/ANLEITUNG_LILYGO.md).

#### OLED-Display 0,96 Zoll, SSD1306, I2C
Zeigt Nachrichtentext, Uhrzeit, Akkustand und Empfangsweg (LTE / Funk).

- 128 × 64 Pixel, einfarbig, bei Textgröße 1 etwa 21 Zeichen × 8 Zeilen.
- Anschluss über **I2C**: SDA (Daten) und SCL (Takt), plus 3,3 V und GND.
- Adresse meist **0x3C** (bei manchen Modulen 0x3D).
- Verbraucht eingeschaltet je nach Inhalt etwa 10–20 mA. Deshalb nach 30 s automatisch aus.

#### Vibrationsmotor (EKULIT VM1003A3.0, 3 V, 85 mA)
Spürbarer Alarm durch eine Unwucht auf der Motorwelle.

- 85 mA sind deutlich mehr, als ein ESP32-Pin liefern darf (empfohlen max. ca. 20 mA). Deshalb über einen Transistor geschaltet.

#### Transistor BC337-25 (NPN)
Elektronischer Schalter für den Motor. Ein kleiner Basisstrom lässt einen großen Strom von Kollektor zu Emitter fließen.

- Kollektorstrom bis 800 mA, Stromverstärkung (hFE) der Gruppe -25: 160–400.
- Für 85 mA Motorstrom reichen rechnerisch etwa 0,5 mA Basisstrom. Mit 2,6 mA (siehe unten) ist der Transistor sicher voll durchgeschaltet.

#### Widerstand 1 kΩ (Basiswiderstand)
Begrenzt den Strom vom ESP32-Pin in die Basis:

```
I_B = (3,3 V − 0,7 V) / 1000 Ω ≈ 2,6 mA
```

#### Diode 1N4148 (Freilaufdiode)
Der Motor ist eine Spule. Beim Abschalten erzeugt sie eine kurze Gegenspannung, die den Transistor zerstören kann. Die Diode liegt **parallel zum Motor, in Sperrrichtung** (Kathode zu Plus) und schließt diese Spitze kurz.

#### LED + Widerstand 220 Ω
Optischer Alarm und Statusanzeige.

```
I_LED = (3,3 V − 2,0 V) / 220 Ω ≈ 6 mA   (rote LED, Flussspannung ca. 2 V)
```

| Muster | Bedeutung |
|---|---|
| schnelles Blinken | Alarm aktiv |
| kurzer Blitz alle 10 s | ungelesene Nachricht |
| aus | nichts Neues |

#### Taster (2 Stück, 6 × 6 mm)
| Taster | Kurz drücken | Lang drücken (2 s) |
|---|---|---|
| 1 | Alarm stoppen und quittieren | Display ein/aus |
| 2 | nächste Nachricht | Statusseite (Akku, Signal, Verbindung) |

Beide schalten gegen GND. Der **interne Pull-up** des ESP32 hält den Pin im Ruhezustand auf HIGH, gedrückt wird er LOW. Entprellung in der Software (ca. 30 ms). Taster 1 dient auch als Weckquelle aus dem Schlaf.

#### LiPo-Akku 3,7 V, 1000 mAh (Akyga LP803040, mit Schutzschaltung)
- Spannung: 4,2 V voll, 3,7 V nominal, ca. 3,0 V leer.
- Maße 40 × 30 × 8 mm, 20 g, JST-Stecker.
- Die Schutzschaltung (PCM) schaltet bei Tiefentladung, Überladung und Kurzschluss ab.

#### Ladeplatine TP4056 mit USB-C
Lädt den Akku mit max. 1 A nach dem Verfahren Konstantstrom/Konstantspannung bis 4,2 V.

- Bei 1000 mAh entspricht 1 A der Laderate 1 C, das ist die Obergrenze. Schonender sind 0,5 A. Der Ladestrom lässt sich über den Widerstand R_PROG auf der Platine ändern (laut TP4056-Datenblatt: 2,4 kΩ ≈ 0,5 A).
- Der Pager darf während des Ladens laufen.

#### INA219 (Strom- und Spannungsmesser)
Nur für die Entwicklung. Misst den Strom in jedem Betriebszustand, um die Akkulaufzeit zu berechnen (siehe [Abschnitt 5.2](#52-strombudget)).

- I2C, Adresse **0x40**, teilt sich den Bus mit dem Display.
- Messbereich bis ±3,2 A über einen 0,1-Ω-Shunt, Auflösung ca. 0,1 mA. Für Ströme unter 1 mA (Tiefschlaf) zu ungenau, dafür ein Multimeter im µA-Bereich nehmen.

#### Mobilfunkmodul SIM7080G (Waveshare-Board für Raspberry Pi Pico)
Verbindet den Pager über **LTE-M (Cat-M1)** oder **NB-IoT** mit dem Internet.

| | LTE-M | NB-IoT |
|---|---|---|
| Datenrate | bis ca. 1 Mbit/s | wenige 10 kbit/s |
| Verzögerung | gering (ca. 100 ms) | hoch (Sekunden) |
| Mobilität (Zellwechsel) | ja | eingeschränkt |
| Für den Pager | **bevorzugt** | Notlösung |

- Steuerung über **UART** mit AT-Befehlen.
- Zusätzlich **GNSS** (GPS) eingebaut, optional für Standortanzeige.
- Antennen für LTE und GNSS liegen bei.
- Das Board ist für den Pico gebaut. Am ESP32 werden die benötigten Pins einzeln verbunden. Die Pin-Zuordnung und die Spannungsversorgung stehen im Waveshare-Wiki zum Produkt „SIM7080G NB-IoT/Cat-M/GNSS for Raspberry Pi Pico“ und müssen vor dem Anschließen geprüft werden.
- Der SIM-Slot arbeitet laut Produkthinweis mit 1,8 V. Die SIM-Karte muss das unterstützen.

#### IoT-SIM (1NCE Lifetime Flat)
- 12 € für 10 Jahre plus 1 € für die Karte, inklusive Datenvolumen und SMS.
- Eine Nachricht ist wenige hundert Byte groß. Selbst tausende Nachrichten verbrauchen kaum Volumen.
- APN: `iot.1nce.net`.

#### Funkmodul SX1278 (433 MHz, Empfänger im Pager)
- Kann **LoRa** (sehr empfindlich, große Reichweite, langsam) und **FSK** (schneller, für POCSAG-ähnliche Signale).
- Anschluss über **SPI** (SCK, MOSI, MISO, NSS) plus RST und DIO0.
- Empfangsstrom ca. 10–12 mA, Schlafstrom unter 1 µA. Deshalb wird der Empfang getaktet (siehe [Abschnitt 8.3](#83-getakteter-empfang)).
- **Nur 3,3 V.**

### 3.2 Funksendeeinheit

| Bauteil | Zweck |
|---|---|
| Raspberry Pi Zero 2 W | Linux-Rechner, verbindet sich mit dem Broker, steuert das SX1278. Bei Variante A optional, dann hängt das SX1278 am Pi 4. |
| SX1278 + 433-MHz-Antenne (SMA, 2,5 dBi) | Sender. Die Antenne bringt mehr Reichweite als ein Drahtstück. |
| SanDisk High Endurance 32 GB | System-Karte, für Dauerbetrieb mit vielen Schreibzugriffen gebaut. |
| Offizielles Netzteil 5,1 V / 2,5 A, Micro-USB | stabile Versorgung, verhindert Abstürze durch Unterspannung. |

### 3.3 Server (Raspberry Pi 4 Model B, 1 GB)

| Dienst | Aufgabe | Port |
|---|---|---|
| Mosquitto | MQTT-Broker, Nachrichtenzentrale | 8883/TCP (TLS) |
| Nginx | HTTPS für die Website, leitet an das Backend weiter | 443/TCP |
| Backend (Python, Flask) | Login, Nachrichten, Verlauf, Quittungen | intern 5000 |
| SQLite | Benutzer, Nachrichten, Quittungen | – |
| WireGuard | VPN, nur bei Variante B | 51820/UDP |

1 GB RAM reicht für diese Dienste.

---

## 4. Schaltung und Pinbelegung

### 4.1 Teilschaltungen

#### Motor-Treiber

```
            3V3
             │
        ┌────┴────┐
        │         │
     (Motor)    ──┴──  1N4148
        │       ──▲──  Kathode (Strich) oben, zu 3V3
        │         │
        └────┬────┘
             │
             C
GPIO ──[1 kΩ]── B   BC337-25
             E
             │
            GND
```

GPIO HIGH → Basisstrom fließt → Transistor leitet → Motor läuft.
GPIO LOW → Transistor sperrt → Motor aus, die Diode fängt die Spannungsspitze ab.

> Beim BC337 im TO-92-Gehäuse (flache Seite zu dir, Beine nach unten) ist die Reihenfolge meist **C – B – E**. Immer im Datenblatt des konkreten Herstellers prüfen.

> Wird der Motor statt aus 3V3 direkt aus dem Akku versorgt, entlastet das den Spannungsregler. Er läuft dann bei vollem Akku (4,2 V) etwas stärker, das ist für den Motor unkritisch.

#### LED

```
GPIO ──[220 Ω]──►|── GND
                LED: langes Bein (Anode) zum Widerstand
```

#### Taster

```
GPIO ──[Taster]── GND      (interner Pull-up aktiv)
```

#### I2C-Bus (Display + INA219)

```
3V3   ──┬──────────────┬──────────
GND   ──┼──┬───────────┼──┬───────
SDA   ──┼──┼──┬────────┼──┼──┬────
SCL   ──┼──┼──┼──┬─────┼──┼──┼──┬─
        V  G  D  C     V  G  D  C
       [ OLED 0x3C ]  [ INA219 0x40 ]
```

Beide Module haben in der Regel eigene Pull-up-Widerstände auf SDA und SCL. Zusätzliche Widerstände sind nicht nötig.

#### Akkuspannung messen

```
Akku + ──[100 kΩ]──┬──[100 kΩ]── GND
                   │
                 GPIO (ADC)
```

Halbiert die Akkuspannung: 4,2 V → 2,1 V. Der Teiler zieht dauerhaft ca. 21 µA, das ist vernachlässigbar. Ein 100-nF-Kondensator vom ADC-Pin nach GND beruhigt die Messung.

### 4.2 Pinbelegung Phase 1–2 (ESP32-C3-DevKitM-1)

| Funktion | Pin | Gegenstelle |
|---|---|---|
| I2C SDA | GPIO4 | OLED SDA, INA219 SDA |
| I2C SCL | GPIO5 | OLED SCL, INA219 SCL |
| Motor | GPIO6 | 1 kΩ → Basis BC337 |
| LED | GPIO7 | 220 Ω → LED |
| Taster 1 | GPIO1 | Taster → GND |
| Taster 2 | GPIO3 | Taster → GND |
| Akkuspannung | GPIO0 | Spannungsteiler (ab Phase 2) |
| 3,3 V | 3V3 | OLED, INA219, Motor + |
| Masse | GND | alle GND |

**Nicht verwenden beim C3:**

| Pins | Grund |
|---|---|
| GPIO2, GPIO8, GPIO9 | Strapping-Pins: bestimmen beim Einschalten den Startmodus |
| GPIO12–17 | intern für den Flash-Speicher |
| GPIO18, GPIO19 | USB |
| GPIO20, GPIO21 | UART0, wird zum Programmieren über den USB-Wandler gebraucht |

Damit bleiben nur GPIO0, 1, 3, 4, 5, 6, 7 und 10 frei. Deshalb der Wechsel auf den S3 ab Phase 3.

### 4.3 Pinbelegung ab Phase 3 (ESP32-S3, vorläufig)

| Funktion | Pin | Gegenstelle |
|---|---|---|
| I2C SDA | GPIO8 | OLED, INA219 |
| I2C SCL | GPIO9 | OLED, INA219 |
| Motor | GPIO4 | 1 kΩ → BC337 |
| LED | GPIO5 | 220 Ω → LED |
| Taster 1 | GPIO6 | → GND |
| Taster 2 | GPIO7 | → GND |
| SIM7080G TX → ESP RX | GPIO18 | UART1 RX |
| SIM7080G RX ← ESP TX | GPIO17 | UART1 TX |
| SIM7080G PWRKEY | GPIO16 | Modul einschalten |
| SX1278 SCK | GPIO12 | SPI-Takt |
| SX1278 MOSI | GPIO11 | Daten zum Modul |
| SX1278 MISO | GPIO13 | Daten vom Modul |
| SX1278 NSS | GPIO10 | Chip-Select |
| SX1278 RST | GPIO14 | Reset |
| SX1278 DIO0 | GPIO15 | Interrupt: Paket empfangen / CAD fertig |
| SX1278 DIO1 | GPIO21 | Interrupt: CAD hat Signal erkannt |
| Akkuspannung | GPIO1 | Spannungsteiler |

**Nicht verwenden beim S3:** GPIO0, 3, 45, 46 (Strapping), GPIO19/20 (USB), GPIO26–32 (Flash), bei Octal-PSRAM zusätzlich GPIO35–37.

### 4.3a Pinbelegung Variante LilyGO T-SIM7080G-S3

**Fest auf dem Board** (laut LilyGO-Repository):

| Baustein | Signal | GPIO |
|---|---|---|
| Modem | PWR / RXD / TXD / RI / DTR | 41 / 4 / 5 / 3 / 42 |
| PMU AXP2101 | SDA / SCL / IRQ | 15 / 7 / 6 |
| SD-Karte | CMD / CLK / DATA | 39 / 38 / 40 |
| PSRAM | intern | 35–37 (tabu) |

**Eigene Bauteile** (auf den Kamera-Pins, frei ohne Kamera):

| Funktion | GPIO |
|---|---|
| I2C SDA / SCL (OLED, INA219) | 13 / 21 |
| Motor | 1 |
| LED | 2 |
| Taster 1 / 2 | 16 / 17 |
| SX1278 SCK / MOSI / MISO / NSS | 12 / 11 / 10 / 9 |
| SX1278 RST / DIO0 / DIO1 | 14 / 47 / 48 |
| Akkuspannung | über PMU, kein Pin |

> Vor dem Verdrahten mit der Pinout-Grafik des Herstellers abgleichen, ob jeder Pin auf der Stiftleiste liegt. Die Belegung steht in `firmware/include/board.h`.

### 4.4 Funksendeeinheit (Raspberry Pi ↔ SX1278)

Gilt für Pi 4 und Pi Zero 2 W gleich.

| SX1278 | Pi-GPIO | Physischer Pin |
|---|---|---|
| VCC (3,3 V) | 3V3 | 1 |
| GND | GND | 6 |
| SCK | GPIO11 (SPI0 SCLK) | 23 |
| MOSI | GPIO10 (SPI0 MOSI) | 19 |
| MISO | GPIO9 (SPI0 MISO) | 21 |
| NSS | GPIO8 (SPI0 CE0) | 24 |
| RST | GPIO25 | 22 |
| DIO0 | GPIO24 | 18 |

SPI aktivieren: `sudo raspi-config` → *Interface Options* → *SPI* → *Yes*, danach neu starten. Prüfen mit `ls /dev/spidev*`.

> **Das SX1278 nie ohne Antenne senden lassen.** Die reflektierte Leistung kann die Sendestufe zerstören.

---

## 5. Stromversorgung und Akkulaufzeit

### 5.1 Aufbau

```
USB-C ──► TP4056 ──► LiPo 3,7 V ──[Schalter]──┬──► LDO 3,3 V ──► ESP32, OLED, SX1278, LED, INA219
                                               │
                                               ├──► SIM7080G (3,0–4,3 V, + Elko 470 µF)
                                               │
                                               └──► Spannungsteiler → ADC
```

**Warum ein eigener LDO?**
Der Regler auf ESP32-Entwicklungsboards (meist AMS1117) braucht ca. 1,1 V mehr am Eingang, als er ausgibt. Aus 3,7 V Akkuspannung kämen nur etwa 2,6 V heraus, zu wenig für den ESP32. Außerdem zieht er im Leerlauf mehrere Milliampere.

| Regler | Spannungsabfall | Eigenverbrauch | max. Strom |
|---|---|---|---|
| AMS1117 (auf Dev-Boards) | ca. 1,1 V | ca. 5 mA | 1 A |
| HT7333 | ca. 0,1 V | ca. 4 µA | 250 mA |
| MCP1700-3302 | ca. 0,18 V | ca. 1,6 µA | 250 mA |

Die Werte sind Richtwerte aus den Datenblättern. Der LDO speist direkt den 3V3-Pin. Der USB-Anschluss des Boards darf dann nicht gleichzeitig angeschlossen sein, oder es muss eine Diode dazwischen.

**Variante LilyGO:** Akku (18650), Laden (bis 1 A, per Software einstellbar), 3,3 V und Modemversorgung übernimmt die PMU AXP2101. Die Akkuspannung wird per I2C von der PMU gelesen. Siehe [`docs/ANLEITUNG_LILYGO.md`, Abschnitt L.6](docs/ANLEITUNG_LILYGO.md#l6-stromversorgung).

**Warum das Mobilfunkmodul direkt am Akku?**
Beim Senden zieht es kurze Stromspitzen von mehreren hundert Milliampere. Über den kleinen LDO würde die Spannung einbrechen und der ESP32 neu starten. Ein Elko mit 470 µF nahe am Modul puffert die Spitzen.

### 5.2 Strombudget

Richtwerte aus Datenblättern, **müssen mit dem INA219 nachgemessen werden.**

| Bauteil | aktiv | Ruhe / Schlaf |
|---|---|---|
| ESP32-C3 / S3 | 20–80 mA (WLAN aus) | Light Sleep ca. 0,1–0,3 mA |
| OLED | 10–20 mA | aus: unter 0,01 mA |
| SX1278 | Empfang 10–12 mA | Schlaf unter 0,001 mA |
| SIM7080G | Senden kurzzeitig mehrere 100 mA | eDRX im Mittel ca. 0,5–2 mA (netzabhängig) |
| Motor | 85 mA | 0 |
| LED | 6 mA | 0 |
| LDO (MCP1700) | – | 0,002 mA |
| Spannungsteiler | – | 0,021 mA |

**Rechenbeispiel Bereitschaft:**

| Verbraucher | Durchschnitt |
|---|---|
| ESP32 Light Sleep | 0,2 mA |
| SIM7080G mit eDRX | 1,0 mA |
| SX1278 getaktet (5 % Empfang, siehe 8.3) | 0,6 mA |
| Rest (Teiler, LDO, Leckströme) | 0,1 mA |
| **Summe** | **ca. 1,9 mA** |

```
Laufzeit [h] = Akkukapazität [mAh] × 0,8 / Durchschnittsstrom [mA]
             = 1000 × 0,8 / 1,9 ≈ 420 h ≈ 17 Tage
```

Der Faktor 0,8 berücksichtigt, dass der Akku nicht ganz leer gefahren wird und altert.

**Zum Vergleich ohne Taktung des SX1278:**
Ein Dauerempfang mit 11 mA kommt allein schon auf ca. 1000 × 0,8 / 11 ≈ 73 h ≈ **3 Tage**. Der getaktete Empfang ist deshalb Pflicht.

Alarme und Display-Nutzung kommen dazu. Ein Alarm mit 10 s Vibration kostet etwa 85 mA × 10 s ≈ 0,24 mAh, also kaum etwas.

### 5.3 Schlafmodi

| Modus | Was läuft | Aufwachen durch |
|---|---|---|
| Aktiv | alles | – |
| Light Sleep | RAM bleibt erhalten, CPU steht | GPIO-Interrupt (Modem-Ring, SX1278 DIO, Taster), Timer |
| Deep Sleep | nur RTC, RAM geht verloren | Timer, bestimmte GPIOs |

Der Pager nutzt **Light Sleep**, weil er bei einer Nachricht sofort reagieren muss und die MQTT-Sitzung im RAM liegen bleibt.

### 5.4 Mobilfunk-Stromsparmodi

| Modus | Verhalten | Erreichbarkeit | Eignung |
|---|---|---|---|
| Verbunden (ohne Sparmodus) | Modem hört dauernd | sofort | zu hoher Verbrauch |
| **eDRX** | Modem hört in festen Abständen ins Netz | Verzögerung bis Zykluslänge | **gewählt** |
| PSM | Modem schläft Stunden, nicht erreichbar | erst beim nächsten Aufwachen | ungeeignet |

Geplanter eDRX-Zyklus: **20,48 s**. Eine Nachricht kommt also spätestens etwa 20 s nach dem Absenden an. Den tatsächlichen Wert legt das Netz fest, der Pager kann ihn nur anfragen.

---

## 6. Software-Architektur

### 6.1 Pager-Firmware

**Umgebung:** PlatformIO, Framework Arduino (siehe `firmware/platformio.ini`).

| Bibliothek | Zweck |
|---|---|
| `Adafruit_SSD1306`, `Adafruit_GFX` | Display |
| `Adafruit_INA219` | Strommessung (nur Entwicklung) |
| `TinyGSM` | SIM7080G steuern |
| `PubSubClient` | MQTT |
| `RadioLib` | SX1278, LoRa/FSK, POCSAG |
| `ArduinoJson` | Nachrichten lesen und schreiben |

**Dateien:**

| Datei | Inhalt |
|---|---|
| `main.cpp` | Pinbelegung, Zustandsautomat, Taster |
| `display.cpp` | Ausgabe auf dem OLED |
| `alarm.cpp` | Motor- und LED-Muster |
| `lte.cpp` | Modem, Netz, MQTT über TLS |
| `radio.cpp` | SX1278, getakteter Empfang |
| `include/secrets.h` | Zugangsdaten (nicht im Repository, Vorlage: `secrets.example.h`) |

**Zustandsautomat:**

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
3. Nachricht im Ringspeicher ablegen (letzte 10 Nachrichten, zusätzlich im Flash, damit sie einen Neustart überstehen).
4. Alarm: Vibrationsmuster nach Priorität, LED blinkt, Text und Weg („LTE“ / „FUNK“) im Display.
5. Taster 1 → Alarm stoppen, Quittung per MQTT senden.
6. Kein LTE → Quittung in einer Warteschlange speichern und senden, sobald LTE wieder da ist.

| Priorität | Vibrationsmuster | Dauer |
|---|---|---|
| `normal` | 2 × kurz | einmalig |
| `hoch` | 500 ms an / 500 ms aus | bis zur Quittung, max. 60 s |

**Verbindungsüberwachung:**
- MQTT-Keep-Alive 300 s, angepasst an eDRX.
- Bei Verbindungsverlust neu verbinden mit wachsendem Abstand (5 s, 10 s, 20 s … bis 5 min).
- Alle 30 min Status an `pager/<id>/status` (Akku, Signal, Weg).
- Zeigt im Display ein Symbol für LTE verbunden / getrennt.

### 6.2 Server (Raspberry Pi 4)

**Betriebssystem:** Raspberry Pi OS Lite, 64 Bit.

**Website-Funktionen:**

| Seite | Funktion |
|---|---|
| Login | Benutzername und Passwort (gespeichert als Hash, z. B. bcrypt) |
| Senden | Empfänger-Pager, Priorität, Text (max. 160 Zeichen) |
| Verlauf | gesendete Nachrichten mit Status: gesendet / zugestellt / quittiert |
| Geräte | letzter Status jedes Pagers (Akku, Signal, zuletzt gesehen) |

Umgesetzt in `server/web/app.py` (Flask, SQLite, CSRF-Schutz, Passwörter als Hash). Lokal ausprobieren: [`docs/LOKAL_TESTEN.md`](docs/LOKAL_TESTEN.md).

Das Backend ist selbst ein MQTT-Client: Es sendet auf `pager/<id>/alarm` und hört auf `pager/+/ack` und `pager/+/status`, um die Datenbank zu aktualisieren.

**Erreichbarkeit aus dem Internet:**
- **Portweiterleitung** am Router: 8883/TCP (MQTT) und 443/TCP (Website), bei Variante B zusätzlich 51820/UDP.
- **DynDNS-Name**, weil sich die öffentliche IP des Heimanschlusses ändern kann.
- Manche Anschlüsse (DS-Lite, Glasfaser mit CGNAT) haben keine eigene öffentliche IPv4-Adresse. Dann funktioniert die Portweiterleitung nicht, und Variante C (VPS) wird nötig. **Vorher beim eigenen Anschluss prüfen.**

### 6.3 Funksendeeinheit

Dienst `sender/sender.py` (Python):

1. Verbindet sich mit dem Broker (lokal oder über WireGuard).
2. Abonniert `pager/+/alarm` mit QoS 1.
3. Kürzt den Text auf die Funk-Nutzlast (siehe [Abschnitt 8.2](#82-funkpaket)).
4. Sendet mit langer Präambel, damit der getaktete Empfänger sie erwischt.
5. Prüft vor jedem Senden die Duty-Cycle-Grenze.
6. Meldet sich alle 5 min auf `sender/status`.

Läuft als systemd-Dienst, damit er nach einem Neustart automatisch startet.

> **Einfachere Alternative:** Ein ESP32 mit SX1278 hängt per USB am Pi und übernimmt das Funken. Der Pi schickt ihm die Nachrichten über die serielle Schnittstelle. Dann läuft auf Sender und Pager dieselbe RadioLib-Version, was Fehler durch unterschiedliche Einstellungen vermeidet.

---

## 7. MQTT-Themen und Nachrichtenformat

| Thema | Richtung | QoS | Retain | Inhalt |
|---|---|---|---|---|
| `pager/<id>/alarm` | Server → Pager, Sender | 1 | nein | neue Nachricht |
| `pager/<id>/ack` | Pager → Server | 1 | nein | Quittung |
| `pager/<id>/status` | Pager → Server | 0 | ja | Akku, Signal, Weg |
| `sender/status` | Sender → Server | 0 | ja | Status der Funksendeeinheit |

**Nachricht** (`pager/p01/alarm`):

```json
{
  "msg_id": "20261221-0001",
  "time": "2026-12-21T02:40:00+01:00",
  "prio": "hoch",
  "text": "Testnachricht"
}
```

**Quittung** (`pager/p01/ack`):

```json
{
  "msg_id": "20261221-0001",
  "via": "lte",
  "received_at": "2026-12-21T02:40:05+01:00",
  "acked_at": "2026-12-21T02:40:12+01:00"
}
```

**Status** (`pager/p01/status`):

```json
{
  "battery_v": 3.92,
  "battery_pct": 78,
  "rssi": -85,
  "lte": true,
  "fw": "0.1.0"
}
```

**Begriffe:**
- **QoS 1:** Der Broker wiederholt die Nachricht, bis der Empfänger den Empfang bestätigt. Doppelte Zustellung ist möglich, deshalb die Prüfung der `msg_id`.
- **Persistente Sitzung** (`clean session = false`): Der Broker merkt sich Nachrichten für den Pager, solange dieser offline ist, und liefert sie nach.
- **Retain:** Der Broker speichert die letzte Nachricht des Themas und gibt sie jedem neuen Abonnenten sofort. Sinnvoll für Status, nicht für Alarme.

---

## 8. Funkweg im Detail

### 8.1 Protokoll

| | LoRa | FSK / POCSAG |
|---|---|---|
| Empfindlichkeit | sehr hoch | mittel |
| Reichweite bei 10 mW | größer | kleiner |
| Datenrate | niedrig | höher |
| Getakteter Empfang | einfach über CAD | aufwendiger |
| Bezug zu echten Pagern | keiner | POCSAG ist das klassische Pager-Protokoll |

**Vorschlag:** LoRa für den Anfang, weil Reichweite und Stromsparen wichtiger sind. POCSAG später als Experiment möglich, RadioLib unterstützt beides.

**Vorgeschlagene LoRa-Einstellungen** (auf Sender und Pager identisch):

| Parameter | Wert |
|---|---|
| Frequenz | 434,0 MHz (innerhalb 433,05–434,79 MHz) |
| Bandbreite | 125 kHz |
| Spreading Factor | 9 |
| Coding Rate | 4/5 |
| Sync Word | eigener Wert, z. B. 0x12 |
| Sendeleistung | so eingestellt, dass 10 mW ERP mit Antenne nicht überschritten werden |

### 8.2 Funkpaket

| Feld | Größe | Inhalt |
|---|---|---|
| Kennung | 1 Byte | Protokollversion |
| Pager-ID | 1 Byte | Empfänger |
| `msg_id` | 4 Byte | fortlaufende Nummer |
| Priorität | 1 Byte | 0 = normal, 1 = hoch |
| Text | max. 64 Byte | gekürzt, UTF-8 |
| Prüfsumme | – | CRC macht das SX1278 selbst |

Längerer Text kommt nur über LTE vollständig an. Über Funk erscheint er gekürzt mit „…“.

### 8.3 Getakteter Empfang

Damit das SX1278 nicht dauernd 11 mA zieht:

```
Pager:   [Schlaf ~ 2 s] [CAD ~ 0,1 s] [Schlaf ~ 2 s] [CAD] ...
Sender:  [—————— Präambel > 2,1 s ——————][Daten]
```

1. Der Pager weckt das SX1278 etwa alle 2 s und führt eine **Kanalprüfung (CAD)** durch. Das dauert nur Millisekunden bis rund 100 ms.
2. Findet CAD eine Präambel, bleibt das Modul im Empfang, bis das Paket da ist.
3. Der Sender schickt eine **Präambel, die länger ist als die Schlafpause**. So trifft jede Kanalprüfung des Pagers mindestens einmal auf sie.

Ergebnis: Empfangsanteil ca. 5 %, also durchschnittlich ca. 0,6 mA statt 11 mA. Nachteil: bis zu 2 s mehr Verzögerung und eine längere Sendedauer, die gegen die Duty-Cycle-Grenze zählt.

### 8.4 Reichweite

Bei 10 mW ERP auf 433 MHz, abhängig von Gelände, Bebauung und Antennenhöhe:

| Umgebung | grobe Erwartung mit LoRa SF9 |
|---|---|
| Innerhalb eines Hauses | sicher |
| Dichte Bebauung | einige hundert Meter |
| Freie Sicht, Sender erhöht | ein bis wenige Kilometer |

Das sind Erfahrungswerte, keine Zusage. Die tatsächliche Reichweite in Phase 4 messen (Pager mitnehmen, Empfang protokollieren).

---

## 9. Sicherheit

| Maßnahme | Wo | Warum |
|---|---|---|
| TLS 1.2+ | Mosquitto, Port 8883 | verschlüsselt alle Nachrichten im Internet |
| Benutzername + Passwort | Mosquitto `password_file` | nur eigene Geräte dürfen verbinden |
| ACL | Mosquitto `acl_file` | jedes Gerät darf nur seine Themen lesen/schreiben |
| HTTPS + Login | Nginx + Backend | nur berechtigte Personen senden Nachrichten |
| Passwort-Hashing | Backend | Klartextpasswörter liegen nirgends |
| WireGuard | Pi 4 ↔ Pi Zero (Variante B) | Sender hängt nicht offen im Internet |
| Firewall | Pi 4 (`ufw`) | nur 443, 8883 und ggf. 51820 offen |
| Updates | alle Pis | `sudo apt update && sudo apt full-upgrade` regelmäßig |
| Keine Geheimnisse im Repository | GitHub | `secrets.h`, `.env`, Schlüssel und `passwd` stehen in `.gitignore` |

**Hinweis Funk:** Die 433-MHz-Pakete sind unverschlüsselt. Wer in der Nähe ist und die Einstellungen kennt, kann mitlesen. Nichts Vertrauliches über Funk schicken, oder den Text später mit AES verschlüsseln (das SX1278 hat keine eingebaute Verschlüsselung, das muss die Software tun).

### 9.1 Eigene Zertifizierungsstelle (CA) erstellen

```bash
# CA (10 Jahre gültig)
openssl genrsa -out ca.key 4096
openssl req -x509 -new -key ca.key -days 3650 -out ca.crt -subj "/CN=Pager-CA"

# Server-Zertifikat für den DynDNS-Namen
openssl genrsa -out server.key 2048
openssl req -new -key server.key -out server.csr -subj "/CN=pager.example.dyndns.org"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days 825 \
  -extfile <(printf "subjectAltName=DNS:pager.example.dyndns.org")

sudo cp ca.crt server.crt server.key /etc/mosquitto/certs/
sudo chown mosquitto: /etc/mosquitto/certs/server.key
```

`ca.crt` kommt in `secrets.h` (Pager) und auf die Funksendeeinheit. `ca.key` sicher aufbewahren, **nie** ins Repository.

### 9.2 Benutzer anlegen

```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd web   # -c nur beim ersten Mal
sudo mosquitto_passwd /etc/mosquitto/passwd p01
sudo mosquitto_passwd /etc/mosquitto/passwd sender
sudo cp server/mosquitto/acl.example /etc/mosquitto/acl
sudo systemctl restart mosquitto
```

---

## 10. Aufbau Schritt für Schritt

Kurzfassung. Die ausführlichen Anleitungen stehen in [`docs/ANLEITUNG_C3.md`](docs/ANLEITUNG_C3.md) und [`docs/ANLEITUNG_LILYGO.md`](docs/ANLEITUNG_LILYGO.md). Die Kurzfassung folgt der Variante C3. Bei der Variante LilyGO entfallen in Phase 2 Ladeplatine, LDO und Spannungsteiler, und in Phase 3 das Verkabeln des Modems.

Jede Phase endet mit einem **Test**. Erst wenn er bestanden ist, geht es weiter.

### Phase 1 – Steckbrett mit WLAN

**Ziel:** Grundfunktionen des Pagers, Nachrichten über WLAN.

1. ESP32-C3 auf das Steckbrett, per USB an den PC.
2. In `firmware/` das Projekt mit PlatformIO öffnen, `secrets.example.h` nach `secrets.h` kopieren und WLAN eintragen.
3. LED an GPIO7 → in `alarm.cpp` testweise blinken lassen.
4. Taster an GPIO1 und GPIO3 → Druck im seriellen Monitor (`pio device monitor`) ausgeben.
5. OLED an I2C → I2C-Scanner muss `0x3C` finden, dann Text anzeigen.
6. Motor-Treiber aufbauen → Motor vibriert auf Befehl. Vorher mit dem Multimeter prüfen: Diode richtig herum, Transistor-Beine richtig.
7. Auf dem Pi 4 Mosquitto installieren, zunächst ohne TLS nur im Heimnetz:
   ```bash
   sudo apt install mosquitto mosquitto-clients
   ```
8. ESP32 per WLAN verbinden und `pager/p01/alarm` abonnieren.
9. Testnachricht vom Pi senden:
   ```bash
   mosquitto_pub -h localhost -t pager/p01/alarm -q 1 \
     -m '{"msg_id":"t1","prio":"hoch","text":"Hallo Pager"}'
   ```
10. Quittung mitlesen:
    ```bash
    mosquitto_sub -h localhost -t 'pager/+/ack' -v
    ```

**Test bestanden, wenn:** Nachricht → Pager vibriert, LED blinkt, Text im Display. Taster 1 stoppt den Alarm, und `mosquitto_sub` zeigt die Quittung. Dieselbe `msg_id` zweimal senden → nur ein Alarm.

### Phase 2 – Akku und Messung

**Ziel:** Pager läuft ohne Kabel, Verbrauch ist gemessen.

1. TP4056 mit dem LiPo verbinden. Beim Laden leuchtet die rote LED, wenn er voll ist die blaue/grüne.
2. LDO zwischen Akku (über Schalter) und 3V3 einbauen. **USB des ESP32-Boards dabei nicht gleichzeitig anstecken.**
3. Spannungsteiler an GPIO0, Akkuspannung im Display anzeigen. Mit dem Multimeter vergleichen und die Abweichung in der Software korrigieren.
4. INA219 in die Plusleitung zwischen Schalter und Verbrauchern.
5. Strom messen und in die Tabelle in [Abschnitt 5.2](#52-strombudget) eintragen: Bereit, Light Sleep, Display an, Alarm.
6. Light Sleep programmieren, Taster 1 als Weckquelle.

**Test bestanden, wenn:** Pager läuft 24 h auf Akku, empfängt dabei Nachrichten über WLAN, und der gemessene Verbrauch passt zur berechneten Laufzeit (±30 %).

### Entscheidung vor Phase 3

- [ ] LilyGO T-SIM7080G-S3 oder Einzelbauteile (ESP32-S3 + Waveshare-Board)?
- [ ] Hat der Internetanschluss eine öffentliche IPv4-Adresse, oder wird ein VPS nötig?

### Phase 3 – Mobilfunk

**Ziel:** Nachrichten kommen ohne WLAN an, Website ist fertig.

1. SIM im 1NCE-Portal aktivieren.
2. Modem anschließen (UART, PWRKEY, Versorgung laut Wiki bzw. LilyGO-Doku), Antennen anschrauben.
3. AT-Befehle über eine Durchreiche im ESP32 testen:

   | Befehl | Erwartete Antwort | Bedeutung |
   |---|---|---|
   | `AT` | `OK` | Modem antwortet |
   | `AT+CPIN?` | `+CPIN: READY` | SIM erkannt |
   | `AT+CNMP=38` | `OK` | nur LTE |
   | `AT+CMNB=1` | `OK` | nur LTE-M (Cat-M) |
   | `AT+CGDCONT=1,"IP","iot.1nce.net"` | `OK` | APN setzen |
   | `AT+CSQ` | `+CSQ: <10–31>,99` | Signalstärke, 99 = kein Signal |
   | `AT+CGATT?` | `+CGATT: 1` | im Netz angemeldet |
   | `AT+CPSI?` | `LTE CAT-M1,Online,…` | Netzdetails |
   | `AT+CEDRXS=1,4,"0010"` | `OK` | eDRX 20,48 s anfragen |

4. Auf dem Pi 4: TLS-Zertifikate ([9.1](#91-eigene-zertifizierungsstelle-ca-erstellen)), Benutzer ([9.2](#92-benutzer-anlegen)), `server/mosquitto/mosquitto.conf` nach `/etc/mosquitto/conf.d/pager.conf`.
5. Portweiterleitung 8883 und DynDNS am Router einrichten.
6. Von außen testen (z. B. vom Handy-Hotspot aus):
   ```bash
   mosquitto_sub --cafile ca.crt -h pager.example.dyndns.org -p 8883 \
     -u web -P '<passwort>' -t 'pager/+/status' -v
   ```
7. Firmware: TinyGSM + PubSubClient über TLS, persistente Sitzung, eDRX.
8. Strom erneut messen, Tabelle aktualisieren.
9. Website: Nginx + Backend + SQLite, Login, Senden, Verlauf, Geräte.

**Test bestanden, wenn:** WLAN am Pager aus. Nachricht über die Website → kommt per LTE spätestens nach ca. 25 s an. Quittung erscheint auf der Website. Pager 1 h ohne Netz (z. B. in Alufolie), danach Netz wieder da → verpasste Nachricht wird nachgeliefert.

### Phase 4 – 433-MHz-Funk

**Ziel:** Zweiter Weg, der ohne Mobilfunk funktioniert.

1. Standort-Variante festlegen ([2.1](#21-standort-der-funksendeeinheit)).
2. SX1278 an den Pi (SPI aktivieren, [4.4](#44-funksendeeinheit-raspberry-pi--sx1278)), Antenne anschrauben **bevor** gesendet wird.
3. Bei Variante B: WireGuard zwischen Pi 4 und Pi Zero (`server/wireguard/wg0.example.conf`).
4. `sender/sender.py` mit Funkansteuerung, Präambel und Duty-Cycle-Prüfung, als systemd-Dienst.
5. SX1278 an den Pager (SPI), getakteter Empfang mit CAD.
6. Doppelerkennung über `msg_id` testen.
7. Reichweite messen: Pager mitnehmen, Empfang und RSSI protokollieren.

**Test bestanden, wenn:** SIM aus dem Pager. Nachricht über die Website → kommt per Funk an, Display zeigt „FUNK“. Mit SIM: Nachricht erscheint genau einmal. Stromverbrauch in Bereitschaft steigt durch das SX1278 um höchstens ca. 1 mA.

### Phase 5 – Gehäuse und Feinschliff

1. Schaltung von Steckbrett auf Lochraster übertragen, später eigene Platine (z. B. mit KiCad).
2. Gehäuse entwerfen (3D-Druck) mit Öffnungen für USB-C, Taster, LED und Display.
3. Antennen so legen, dass kein Metall (Akku, Platine) sie abschirmt.
4. Ein-/Ausschalter in die Akkuleitung.
5. Firmware-Version im Display und im Status anzeigen.
6. Langzeittest: eine Woche im Alltag, alle Nachrichten und Quittungen protokollieren.

**Test bestanden, wenn:** Eine Woche ohne Absturz, alle Nachrichten angekommen, Akkulaufzeit wie berechnet.

---

## 11. Fehlerfälle und Verhalten

| Fehler | Was der Pager tut | Was die Website zeigt |
|---|---|---|
| Kein Mobilfunknetz | Symbol „kein LTE“, Funk bleibt aktiv, Quittungen werden zwischengespeichert | Nachricht „gesendet“, nicht „zugestellt“ |
| Server nicht erreichbar | Neuverbindung mit wachsendem Abstand | – (Server aus) |
| Funksendeeinheit aus | merkt nichts, LTE funktioniert weiter | Warnung: `sender/status` veraltet |
| Akku unter 3,4 V | Warnung im Display, Status an Server | Akku-Warnung beim Gerät |
| Akku unter 3,2 V | Modem aus, nur noch Funk, Display „Akku leer“ | Gerät „zuletzt gesehen“ veraltet |
| Doppelte Nachricht | verworfen | – |
| Nachricht zu lang für Funk | Funk zeigt gekürzt, LTE vollständig | – |
| Neustart des Pagers | letzte Nachrichten aus dem Flash, Broker liefert Verpasstes nach | – |

---

## 12. Rechtliches zum Funk

- Der Funkweg nutzt das **SRD-Band 433,05–434,79 MHz** (Short Range Devices). Es ist anmeldefrei, aber mit Auflagen. Laut ERC-Empfehlung 70-03, Anhang 1 gelten unter anderem:

  | Bereich | max. Leistung | Duty Cycle |
  |---|---|---|
  | 433,05–434,79 MHz | 10 mW ERP | max. 10 % |
  | 434,04–434,79 MHz | 10 mW ERP | bis 100 %, nur mit max. 25 kHz Bandbreite |

  Vor dem Betrieb mit der aktuellen **Allgemeinzuteilung der Bundesnetzagentur** abgleichen. LoRa mit 125 kHz Bandbreite fällt in die erste Zeile, also max. 10 % Sendezeit (360 s pro Stunde).
- Die Sendeleistung am Modul plus Antennengewinn darf 10 mW ERP nicht überschreiten. Bei 2,5 dBi Antennengewinn heißt das: Modulleistung entsprechend niedriger einstellen.
- **Es wird nicht auf BOS-Frequenzen** (Feuerwehr, Polizei, Rettungsdienst) gesendet. Ohne Zuteilung ist das verboten.
- **Fremden Funkverkehr** (z. B. echte Alarmierungen) abzuhören und auszuwerten ist in Deutschland nicht erlaubt. Der Pager empfängt nur die Signale der eigenen Funksendeeinheit.
- Eine **Amateurfunklizenz ist nicht nötig**, solange die SRD-Regeln eingehalten werden.

---

## 13. Einkaufsliste

Die vollständige Liste mit Links, Preisen und Lieferstatus liegt in [`docs/Pager_Einkaufsliste.xlsx`](docs/Pager_Einkaufsliste.xlsx), mit einem Blatt je Variante. Variante C3 Stand Dezember 2026: **ca. 190 €** (ohne Versand, ohne den vorhandenen Raspberry Pi 4). Variante LilyGO: siehe Blatt „Variante LilyGO“. Preise und Verfügbarkeit ändern sich, vor der Bestellung prüfen.

**Variante C3:**

| Phase | Teile |
|---|---|
| 1 Steckbrett | 2× ESP32-C3, OLED, Vibrationsmotor, 2× BC337-25, 2× 1N4148, 5× 1 kΩ, 3× LED, 3× 220 Ω, 2× Taster, Steckbrett, Jumper-Kabel, USB-Kabel |
| 2 Akku | LiPo 1000 mAh, TP4056 USB-C, INA219 |
| 3 Mobilfunk | SIM7080G-Board mit Antennen, 1NCE-SIM |
| 4 Funk | 2× SX1278, 2× 433-MHz-Antenne |
| 5 Pi 2 | Raspberry Pi Zero 2 W, SD-Karte, Netzteil (entfällt bei Variante A) |

**Noch nicht auf der Liste:**

| Teil | Wofür | Phase |
|---|---|---|
| LDO MCP1700-3302 oder HT7333 | 3,3 V aus dem Akku | 2 |
| 2× 100 kΩ, 1× 100 nF | Spannungsteiler Akku | 2 |
| Elko 470 µF | Stromspitzen Modem | 3 |
| Schiebeschalter | Ein/Aus | 2 |
| ESP32-S3-Board | Endausbau | 3 |

**Variante LilyGO** (statt ESP32-C3, LiPo, TP4056, LDO, Teiler, Elko, Waveshare-Board):

| Phase | Teile |
|---|---|
| 1 | LilyGO T-SIM7080G-S3 mit PMU (inkl. Antennen), 18650 flat-top, USB-C-Datenkabel, Jumper Buchse–Stecker, dazu OLED, Motor, BC337, 1N4148, Widerstände, LED, Taster, Steckbrett wie oben |
| 2 | INA219 (optional), Kupferklebeband für den Batterie-Trenner |
| 3 | 1NCE-SIM (Nano) |
| 4 | 2× SX1278, 2× 433-MHz-Antenne (wie oben) |

---

## 14. Offene Punkte und Entscheidungen

### Entscheidungen

- [ ] **Hardware-Variante:** C3 (Einzelbauteile) oder LilyGO (siehe [3.1](#variante-lilygo-t-sim7080g-s3) und [`docs/ANLEITUNG.md`](docs/ANLEITUNG.md)) – am besten **vor Phase 2** entscheiden
- [ ] **Standort der Funksendeeinheit:** Variante A, B oder C (siehe [2.1](#21-standort-der-funksendeeinheit))
- [ ] **Funkprotokoll:** LoRa (Vorschlag) oder POCSAG/FSK (siehe [8.1](#81-protokoll))
- [ ] **Server zu Hause oder VPS:** abhängig davon, ob der Anschluss eine öffentliche IPv4-Adresse hat

### Zu klären

- [ ] Variante C3: Pin-Zuordnung und Versorgung des Waveshare-SIM7080G-Boards laut Wiki
- [ ] Variante LilyGO: alle eigenen Pins gegen die Pinout-Grafik prüfen; RI-Verhalten bei eingehenden Daten (`AT+CFGRI`)
- [ ] SIM-Karte mit dem 1,8-V-SIM-Slot testen
- [ ] Aktuelle BNetzA-Allgemeinzuteilung für 433 MHz lesen, Duty Cycle in `sender.py` umsetzen
- [ ] Modulleistung so einstellen, dass mit Antenne 10 mW ERP eingehalten werden

### Zu messen

- [ ] Stromverbrauch in allen Zuständen ([5.2](#52-strombudget))
- [ ] Tatsächlicher eDRX-Zyklus im Netz
- [ ] Reichweite des Funkwegs ([8.4](#84-reichweite))

### Später

- [ ] Funk-Nutzlast verschlüsseln (AES)
- [ ] Eigene Platine (KiCad)
- [ ] Gehäuse (3D-Druck)
- [ ] Fotos vom Aufbau in `docs/bilder/` ergänzen

---

## 15. Repository-Struktur

```
pager/
├── README.md
├── .gitignore                 # secrets.h, .env, Schlüssel, passwd
├── .github/workflows/
│   └── build.yml              # baut beide Firmware-Varianten, testet Website und Simulator
├── docs/
│   ├── ANLEITUNG.md           # Variantenvergleich, Entscheidungshilfe
│   ├── ANLEITUNG_C3.md        # Bauanleitung Variante Einzelbauteile
│   ├── ANLEITUNG_LILYGO.md    # Bauanleitung Variante LilyGO
│   ├── LOKAL_TESTEN.md        # Website + Simulator auf dem PC
│   ├── Pager_Einkaufsliste.xlsx
│   └── bilder/                # Schaltbilder (SVG)
├── firmware/                  # ESP32, PlatformIO
│   ├── platformio.ini         # Umgebungen esp32-c3 und lilygo-t-sim7080g-s3
│   ├── include/
│   │   ├── board.h            # Pinbelegung je Variante
│   │   └── secrets.example.h  # Vorlage → secrets.h
│   └── src/
│       ├── main.cpp           # Phase 1: WLAN, MQTT, Taster, Quittung
│       ├── display.cpp        # OLED mit Umlauten und Umbruch
│       ├── alarm.cpp          # Motor, LED
│       ├── pmu.cpp            # PMU AXP2101 (nur LilyGO)
│       ├── lte.cpp            # Modem, MQTT über LTE (Gerüst)
│       └── radio.cpp          # SX1278 (Gerüst)
├── server/                    # Raspberry Pi 4
│   ├── mosquitto/
│   │   ├── mosquitto.conf     # Betrieb: TLS + Login
│   │   ├── lokal.conf         # nur lokaler Test
│   │   └── acl.example
│   ├── web/                   # Website: app.py, templates/, static/, tests/
│   └── wireguard/
│       └── wg0.example.conf
├── sender/
│   └── sender.py              # Funksendeeinheit (MQTT fertig, Funk-Ansteuerung offen)
└── tools/
    └── simulator/
        └── pager_sim.py       # simulierter Pager zum Testen ohne Hardware
```

---

## 16. Glossar

| Begriff | Erklärung |
|---|---|
| **ACL** | Access Control List: legt fest, wer welche MQTT-Themen lesen oder schreiben darf |
| **ADC** | Analog-Digital-Wandler: misst eine Spannung am Pin |
| **AT-Befehle** | Textbefehle zur Steuerung von Modems, z. B. `AT+CSQ` |
| **CA** | Certificate Authority: stellt Zertifikate aus, denen die Geräte vertrauen |
| **CAD** | Channel Activity Detection: kurze Prüfung des SX1278, ob gerade jemand sendet |
| **Duty Cycle** | Anteil der Zeit, in der gesendet werden darf, z. B. 10 % |
| **eDRX** | Extended Discontinuous Reception: Modem hört nur in Abständen ins Netz, spart Strom |
| **ERP** | Effective Radiated Power: abgestrahlte Leistung inklusive Antennengewinn |
| **FSK** | Frequency Shift Keying: Daten durch Wechsel zwischen zwei Frequenzen |
| **GNSS** | Satellitennavigation (GPS, Galileo usw.) |
| **I2C** | Zweidraht-Bus (SDA, SCL) für mehrere Bausteine mit eigener Adresse |
| **LDO** | Low-Dropout-Regler: Spannungsregler mit geringem Spannungsverlust |
| **LoRa** | Funkverfahren mit großer Reichweite bei sehr kleiner Datenrate |
| **LTE-M** | Mobilfunkstandard für IoT-Geräte, sparsam, mit Zellwechsel |
| **MQTT** | Leichtes Nachrichtenprotokoll: Geräte veröffentlichen und abonnieren Themen über einen Broker |
| **NB-IoT** | Mobilfunkstandard für sehr sparsame, langsame IoT-Geräte |
| **PCM** | Protection Circuit Module: Schutzschaltung im Akku |
| **PMU** | Power Management Unit: Chip für Laden und Spannungsversorgung, beim LilyGO der AXP2101 |
| **POCSAG** | Klassisches Pager-Protokoll |
| **PSM** | Power Saving Mode: Modem schläft lange und ist dann nicht erreichbar |
| **Pull-up** | Widerstand, der einen Pin im Ruhezustand auf HIGH hält |
| **QoS** | Quality of Service bei MQTT: 0 = höchstens einmal, 1 = mindestens einmal, 2 = genau einmal |
| **RSSI** | Empfangsstärke in dBm, je näher an 0, desto besser |
| **SPI** | Schneller Vierdraht-Bus (SCK, MOSI, MISO, CS) |
| **SRD** | Short Range Devices: anmeldefreie Funkanwendungen mit kleiner Leistung |
| **Strapping-Pin** | Pin, dessen Pegel beim Einschalten den Startmodus des ESP32 festlegt |
| **TLS** | Verschlüsselung der Verbindung, wie bei HTTPS |
| **UART** | Serielle Schnittstelle mit TX (senden) und RX (empfangen) |
| **VPS** | Virtual Private Server: gemieteter Server im Rechenzentrum |
| **WireGuard** | Schlankes VPN zur sicheren Verbindung zweier Standorte |

---

## Lizenz

MIT, siehe [`LICENSE`](LICENSE).
