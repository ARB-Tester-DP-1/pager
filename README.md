# ESP32-Pager

Ein selbst gebauter Pager auf Basis eines ESP32. Nachrichten werden über eine Weboberfläche abgeschickt und kommen auf zwei unabhängigen Wegen beim Pager an:

1. **Mobilfunk (Hauptweg):** LTE-M / NB-IoT → Internet → MQTT-Broker
2. **433-MHz-Funk (Zusatzweg):** eigener Funksender → Pager, auch ohne Mobilfunknetz

Der Pager vibriert, blinkt, zeigt die Nachricht auf einem OLED an und kann per Taster quittiert werden. Die Quittung geht über Mobilfunk zurück an den Server.

> **Hinweis:** Dies ist ein privates Lern- und Bastelprojekt. Es ersetzt **keinen** offiziellen Meldeempfänger (z. B. für Feuerwehr oder Rettungsdienst) und darf für keine sicherheitskritische Alarmierung verwendet werden.

---

## Inhaltsverzeichnis

1. [Funktionsprinzip](#1-funktionsprinzip)
2. [Systemübersicht](#2-systemübersicht)
3. [Komponenten im Detail](#3-komponenten-im-detail)
4. [Schaltung und Pinbelegung](#4-schaltung-und-pinbelegung)
5. [Stromversorgung](#5-stromversorgung)
6. [Software-Architektur](#6-software-architektur)
7. [MQTT-Themen und Nachrichtenformat](#7-mqtt-themen-und-nachrichtenformat)
8. [Sicherheit](#8-sicherheit)
9. [Aufbau Schritt für Schritt](#9-aufbau-schritt-für-schritt)
10. [Rechtliches zum Funk](#10-rechtliches-zum-funk)
11. [Einkaufsliste](#11-einkaufsliste)
12. [Offene Punkte](#12-offene-punkte)
13. [Repository-Struktur](#13-repository-struktur)

---

## 1. Funktionsprinzip

Ein klassischer Pager ist ein reiner Empfänger: Eine Leitstelle sendet, der Pager lauscht. Dieses Projekt erweitert das Prinzip:

| Schritt | Was passiert |
|---|---|
| 1 | Ein Benutzer meldet sich auf der Website an und schreibt eine Nachricht. |
| 2 | Der Webserver veröffentlicht die Nachricht auf dem MQTT-Broker (Mosquitto). |
| 3a | Der Pager ist per LTE-M mit dem Broker verbunden und bekommt die Nachricht sofort. |
| 3b | Parallel holt die Funksendeeinheit die Nachricht vom Broker und sendet sie auf 433 MHz aus. |
| 4 | Der Pager erkennt anhand der Nachrichten-ID, ob er die Nachricht schon über den anderen Weg hat, und zeigt sie nur einmal an. |
| 5 | Der Pager vibriert, die LED blinkt, das Display zeigt den Text. |
| 6 | Der Benutzer drückt den Quittier-Taster. Die Quittung geht per MQTT zurück, die Website zeigt „gelesen“. |

**Warum zwei Wege?**
Mobilfunk funktioniert fast überall, fällt aber bei Netzstörungen oder in Funklöchern (Keller, Tiefgarage) aus. Der 433-MHz-Weg ist lokal begrenzt, aber unabhängig vom Internet. Zusammen erhöhen sie die Zustellwahrscheinlichkeit.

---

## 2. Systemübersicht

```mermaid
flowchart LR
    U[Benutzer<br/>Browser] -- HTTPS + Login --> W

    subgraph PI4 [Raspberry Pi 4 Model B – Server]
        W[Website<br/>Backend]
        M[(Mosquitto<br/>MQTT-Broker)]
        W -- publish --> M
    end

    M -- "MQTT über TLS (Port 8883)<br/>Internet / LTE-M" --> P

    subgraph SEND [Raspberry Pi Zero 2 W – Funksendeeinheit]
        Z[Sende-Dienst]
        T[SX1278<br/>433 MHz]
        Z -- SPI --> T
    end

    M -- "MQTT über WireGuard-VPN" --> Z
    T -. "433 MHz Funk" .-> P

    subgraph PAGER [Pager – ESP32]
        P[Firmware]
    end

    P -- "Quittung (MQTT, nur Mobilfunk)" --> M
```

**Die drei Geräte:**

| Gerät | Rolle | Standort |
|---|---|---|
| Raspberry Pi 4 Model B (1 GB) | Server: Website, MQTT-Broker, Benutzerverwaltung | Zuhause, dauerhaft an |
| Raspberry Pi Zero 2 W + SX1278 | Funksendeeinheit für den 433-MHz-Weg | Dort, wo der Funk gebraucht wird; per VPN mit dem Pi 4 verbunden |
| Pager (ESP32) | Empfänger mit Display, Motor, LED, Tastern, Akku | Mobil, am Körper |

> Steht die Funksendeeinheit am selben Ort wie der Pi 4, kann das SX1278 auch direkt an den Pi 4 angeschlossen werden. Der zweite Pi und das VPN sind nur nötig, wenn der Sender woanders stehen soll.

---

## 3. Komponenten im Detail

### 3.1 Pager

#### ESP32-Entwicklungsboard (Mikrocontroller)
Das „Gehirn“ des Pagers. Der ESP32 steuert alle anderen Bauteile, verarbeitet Nachrichten und spart im Schlafmodus Strom.

- **Phase 1:** ESP32-C3-DevKitM-1 (günstig, reicht für Display, Motor, LED, Taster).
- **Endausbau:** ESP32-S3 empfohlen. Der C3 hat zu wenige freie Pins für Mobilfunkmodul (UART) **und** Funkmodul (SPI) gleichzeitig (siehe [Abschnitt 4.3](#43-pinbelegung-endausbau-esp32-s3-vorläufig)).
- Arbeitet mit **3,3 V**. Kein Pin darf mehr als 3,3 V bekommen.

#### OLED-Display 0,96 Zoll, SSD1306, I2C
Zeigt Nachrichtentext, Uhrzeit, Akkustand und Empfangsweg (LTE / Funk).

- 128 × 64 Pixel, einfarbig.
- Anschluss über **I2C**: nur zwei Datenleitungen (SDA = Daten, SCL = Takt) plus Strom.
- I2C-Adresse meist **0x3C**.

#### Vibrationsmotor (3 V, ca. 85 mA)
Spürbarer Alarm. Ein kleiner Motor mit Unwucht.

- Braucht mehr Strom, als ein ESP32-Pin liefern darf (max. ca. 20–40 mA). Deshalb wird er über einen **Transistor** geschaltet.

#### Transistor BC337 (NPN)
Elektronischer Schalter für den Motor. Ein kleiner Strom vom ESP32 an der **Basis** lässt einen großen Strom vom **Kollektor** zum **Emitter** fließen.

- Bis 800 mA belastbar, für den Motor mehr als genug.

#### Widerstand 1 kΩ (Basiswiderstand)
Begrenzt den Strom vom ESP32-Pin in die Basis des Transistors auf ca. 2–3 mA. Ohne ihn würde der Pin überlastet.

#### Diode 1N4148 (Freilaufdiode)
Ein Motor ist eine Spule. Beim Abschalten erzeugt sie eine kurze, hohe Gegenspannung, die den Transistor zerstören kann. Die Diode liegt **parallel zum Motor** und leitet diese Spannungsspitze ab.

#### LED + Widerstand 220 Ω
Optischer Alarm und Statusanzeige (z. B. blinkt bei ungelesener Nachricht).

- Der 220-Ω-Widerstand begrenzt den Strom auf ca. 5–6 mA, damit LED und Pin nicht überlastet werden.

#### Taster (2 Stück)
- **Taster 1:** Nachricht quittieren / Alarm stoppen
- **Taster 2:** Durch Nachrichten blättern / Display einschalten

Sie schalten gegen GND. Der ESP32 nutzt seinen **internen Pull-up-Widerstand**, sodass der Pin im Ruhezustand HIGH ist und beim Drücken LOW wird. Ein Taster kann den ESP32 auch aus dem Tiefschlaf wecken.

#### LiPo-Akku 3,7 V, 1000 mAh (mit Schutzschaltung)
Energiequelle für den mobilen Betrieb.

- Spannung: ca. 4,2 V (voll) bis 3,0 V (leer).
- Die eingebaute Schutzschaltung (PCM) verhindert Tiefentladung, Überladung und Kurzschluss.

#### Ladeplatine TP4056 mit USB-C
Lädt den Akku sicher über USB-C mit max. 1 A und schützt ihn zusätzlich.

#### INA219 (Strom- und Spannungsmesser)
Nur für die Entwicklung: misst, wie viel Strom der Pager in jedem Zustand (Schlaf, Empfang, Alarm) verbraucht. Daraus lässt sich die Akkulaufzeit berechnen.

- Ebenfalls I2C, Adresse **0x40**. Kann am selben Bus wie das Display hängen.

#### Mobilfunkmodul SIM7080G (Waveshare-Board)
Verbindet den Pager mit dem Internet über **LTE-M (Cat-M1)** oder **NB-IoT**. Beide Verfahren sind für IoT-Geräte gemacht: wenig Daten, wenig Stromverbrauch, gute Gebäudedurchdringung.

- Wird über **UART** (serielle Schnittstelle: TX, RX) mit AT-Befehlen gesteuert.
- Hat zusätzlich **GNSS** (GPS), optional für Standortanzeige.
- Das Board ist für den Raspberry Pi Pico gebaut. Es lässt sich mit Jumper-Kabeln am ESP32 betreiben, die Pins müssen dafür einzeln verbunden werden (siehe Waveshare-Wiki).
- Antennen für LTE und GPS liegen bei.

#### IoT-SIM (1NCE)
Prepaid-SIM speziell für IoT: 10 Jahre Laufzeit, fester Preis, ausreichend Datenvolumen für Textnachrichten.

- Eine MQTT-Nachricht ist nur wenige hundert Byte groß. Selbst tausende Nachrichten verbrauchen kaum Volumen.

#### Funkmodul SX1278 (433 MHz, Empfang am Pager)
Empfängt die Nachrichten der Funksendeeinheit.

- Kann LoRa und FSK. Mit FSK lassen sich auch POCSAG-ähnliche Pager-Signale empfangen.
- Anschluss über **SPI** (SCK, MOSI, MISO, NSS) plus RST und DIO0 (Interrupt „Paket empfangen“).
- **Nur 3,3 V!**
- Im Pager wird das Modul ausschließlich als **Empfänger** betrieben.

### 3.2 Funksendeeinheit

#### Raspberry Pi Zero 2 W
Kleiner Linux-Rechner mit WLAN. Er hält eine VPN-Verbindung zum Pi 4, abonniert die Nachrichten vom Broker und gibt sie an das Funkmodul weiter.

#### SX1278 (433 MHz, Sender) + Antenne
Gleiches Modul wie im Pager, hier als **Sender**. Die Antenne mit SMA-Anschluss sorgt für bessere Reichweite als ein Drahtstück.

#### SD-Karte (SanDisk High Endurance 32 GB)
Betriebssystem und Software. „High Endurance“ hält Dauerbetrieb mit vielen Schreibzugriffen deutlich länger aus als normale Karten.

#### Netzteil (offiziell, 5,1 V / 2,5 A, Micro-USB)
Stabile Versorgung für den Pi Zero. Billige Netzteile führen oft zu Abstürzen.

### 3.3 Server

#### Raspberry Pi 4 Model B (1 GB) – vorhanden
Läuft dauerhaft und stellt bereit:

- **Mosquitto:** MQTT-Broker, die Nachrichtenzentrale. Alle Geräte verbinden sich hierhin.
- **Website:** Anmeldung, Nachricht schreiben, Verlauf, Quittungsstatus.
- **WireGuard:** VPN-Server für die Funksendeeinheit.
- **Nginx:** Webserver vor der Website, kümmert sich um HTTPS.

1 GB RAM reicht dafür aus.

---

## 4. Schaltung und Pinbelegung

### 4.1 Teilschaltungen

#### Motor-Treiber

```
           3V3
            │
       ┌────┴────┐
       │         │
     (Motor)   ──┴── 1N4148
       │       ──▲──  (Strich/Kathode zeigt nach oben zu 3V3)
       │         │
       └────┬────┘
            │
            C
GPIO6 ──[1 kΩ]── B   BC337
            E
            │
           GND
```

**Funktion:** GPIO6 HIGH → Strom fließt über 1 kΩ in die Basis → Transistor leitet → Motor läuft. GPIO6 LOW → Transistor sperrt → Motor aus, die Diode fängt die Spannungsspitze ab.

> Beim BC337 im TO-92-Gehäuse (flache Seite zu dir, Beine nach unten) ist die Reihenfolge meist **C – B – E**. Immer im Datenblatt prüfen.

#### LED

```
GPIO7 ──[220 Ω]──►|── GND
                 LED (langes Bein = Anode, zum Widerstand)
```

#### Taster

```
GPIO1 ──[Taster 1]── GND      (interner Pull-up aktiv)
GPIO3 ──[Taster 2]── GND      (interner Pull-up aktiv)
```

#### I2C-Bus (Display + INA219)

```
3V3 ─────┬──────────┐
GND ─────┼────┬─────┼────┐
GPIO4 ───┼SDA─┼─────┼SDA │
GPIO5 ───┼SCL─┼─────┼SCL │
       [OLED 0x3C] [INA219 0x40]
```

Beide Bauteile hängen parallel an denselben zwei Leitungen. Sie werden über ihre Adresse unterschieden.

### 4.2 Pinbelegung Phase 1 (ESP32-C3-DevKitM-1)

| Funktion | ESP32-C3-Pin | Gegenstelle |
|---|---|---|
| I2C SDA | GPIO4 | OLED SDA, INA219 SDA |
| I2C SCL | GPIO5 | OLED SCL, INA219 SCL |
| Motor | GPIO6 | 1 kΩ → Basis BC337 |
| LED | GPIO7 | 220 Ω → LED |
| Taster 1 | GPIO1 | Taster → GND |
| Taster 2 | GPIO3 | Taster → GND |
| 3,3 V | 3V3 | OLED VCC, INA219 VCC, Motor + |
| Masse | GND | alle GND |

**Bewusst nicht verwendet:**
- **GPIO2, GPIO8, GPIO9:** Strapping-Pins. Ihr Pegel beim Einschalten bestimmt den Startmodus.
- **GPIO12–17:** intern für den Flash-Speicher belegt.
- **GPIO18/19:** USB.
- **GPIO20/21:** UART0, wird zum Programmieren über USB gebraucht.

### 4.3 Pinbelegung Endausbau (ESP32-S3, vorläufig)

| Funktion | ESP32-S3-Pin | Gegenstelle |
|---|---|---|
| I2C SDA | GPIO8 | OLED, INA219 |
| I2C SCL | GPIO9 | OLED, INA219 |
| Motor | GPIO4 | 1 kΩ → BC337 |
| LED | GPIO5 | 220 Ω → LED |
| Taster 1 | GPIO6 | → GND |
| Taster 2 | GPIO7 | → GND |
| SIM7080G TX → ESP RX | GPIO18 | UART1 RX |
| SIM7080G RX ← ESP TX | GPIO17 | UART1 TX |
| SIM7080G PWRKEY | GPIO16 | Einschalten des Moduls |
| SX1278 SCK | GPIO12 | SPI-Takt |
| SX1278 MOSI | GPIO11 | SPI Daten zum Modul |
| SX1278 MISO | GPIO13 | SPI Daten vom Modul |
| SX1278 NSS | GPIO10 | Chip-Select |
| SX1278 RST | GPIO14 | Reset |
| SX1278 DIO0 | GPIO15 | Interrupt „Paket empfangen“ |
| SX1278 DIO1 | GPIO21 | optional, für FSK-Modus |
| Akkuspannung | GPIO1 | Spannungsteiler 100 kΩ / 100 kΩ |

**Nicht verwenden beim S3:** GPIO0, 3, 45, 46 (Strapping), GPIO19/20 (USB), GPIO26–32 (Flash), bei Boards mit Octal-PSRAM zusätzlich GPIO35–37.

> Diese Belegung wird final festgelegt, sobald das konkrete S3-Board feststeht.

### 4.4 Funksendeeinheit (Pi Zero 2 W ↔ SX1278)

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

SPI muss vorher mit `sudo raspi-config` → *Interface Options* → *SPI* aktiviert werden.

> **Wichtig:** Das SX1278 **nie ohne Antenne senden lassen**. Die reflektierte Leistung kann die Sendestufe zerstören.

---

## 5. Stromversorgung

```
USB-C ──► TP4056 ──► LiPo 3,7 V ──┬──► LDO 3,3 V ──► ESP32, OLED, SX1278, LED, Motor
                                  │
                                  └──► SIM7080G (direkt, 3,0–4,3 V)
```

**Warum so?**

- **ESP32-Boards** haben meist einen 5-V-Eingang mit eingebautem Spannungsregler. Der braucht ca. 1 V mehr Eingangsspannung als Ausgang. Ein LiPo liefert aber nur 3,0–4,2 V. Deshalb wird für den Akkubetrieb ein **LDO-Regler mit geringem Spannungsabfall** (z. B. MCP1700-3302 oder HT7333) direkt auf den 3V3-Pin gelegt. Alternativ ein ESP32-Board, das Akkuanschluss und Lader schon eingebaut hat.
- **Das Mobilfunkmodul** zieht beim Senden kurze Stromspitzen. Es wird deshalb direkt aus dem Akku versorgt, nicht über den kleinen 3,3-V-Regler. Ein Elko (z. B. 470 µF) nahe am Modul fängt die Spitzen ab. Wie das Waveshare-Board genau versorgt wird, steht im Waveshare-Wiki und muss vor dem Anschließen geprüft werden.
- **Akkustand:** Ein Spannungsteiler aus zwei 100-kΩ-Widerständen halbiert die Akkuspannung (max. 4,2 V → 2,1 V), damit der ADC des ESP32 sie messen kann.

### 5.1 Stromsparen

Der größte Verbraucher ist das Warten auf Nachrichten. Es gibt einen Zielkonflikt:

| Modus | Verhalten | Verbrauch | Verzögerung |
|---|---|---|---|
| Dauerhaft verbunden | MQTT-Verbindung offen, Modem aktiv | hoch | sofort |
| **eDRX** | Modem hört nur in festen Abständen ins Netz (z. B. alle 20 s) | mittel | bis zur Länge des Zyklus |
| PSM | Modem schläft lange, ist nicht erreichbar | sehr niedrig | ungeeignet für Pager |

**Plan:** eDRX mit kurzem Zyklus. Der ESP32 schläft (Light Sleep), bis das Modem oder das SX1278 per Interrupt eine Nachricht meldet oder ein Taster gedrückt wird.

**Laufzeit berechnen:**

```
Laufzeit [h] = Akkukapazität [mAh] / Durchschnittsstrom [mA]
```

Den Durchschnittsstrom misst man mit dem INA219 in jedem Zustand. Die Zahlen werden hier nachgetragen, sobald sie gemessen sind.

---

## 6. Software-Architektur

### 6.1 Pager-Firmware (ESP32)

**Umgebung:** PlatformIO oder Arduino IDE, Framework Arduino.

**Bibliotheken:**

| Bibliothek | Zweck |
|---|---|
| `Adafruit_SSD1306` + `Adafruit_GFX` | Display |
| `Adafruit_INA219` | Strommessung (nur Entwicklung) |
| `TinyGSM` | Steuerung des SIM7080G |
| `PubSubClient` oder `ArduinoMqttClient` | MQTT |
| `RadioLib` | SX1278 (enthält auch einen POCSAG-Client) |
| `ArduinoJson` | Nachrichten lesen und schreiben |

**Zustandsautomat:**

```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> Verbinden: Hardware initialisiert
    Verbinden --> Bereit: LTE + MQTT verbunden
    Verbinden --> Bereit: nur Funk (kein Netz)
    Bereit --> Schlaf: keine Aktivität
    Schlaf --> Bereit: Interrupt (Modem, Funk, Taster)
    Bereit --> Alarm: neue Nachricht
    Alarm --> Anzeige: Taster 1 (quittiert)
    Alarm --> Anzeige: Zeitüberschreitung
    Anzeige --> Bereit: Display aus
```

**Ablauf beim Empfang:**

1. Nachricht kommt über LTE (MQTT) oder Funk (SX1278).
2. Nachrichten-ID prüfen. Schon bekannt → verwerfen (Doppel über den anderen Weg).
3. Nachricht in einem Ringspeicher ablegen (z. B. die letzten 10).
4. Alarm: Vibrationsmuster, LED blinkt, Text auf dem Display, Empfangsweg anzeigen.
5. Taster 1 → Alarm stoppen, Quittung per MQTT senden.
6. Kein LTE verfügbar → Quittung zwischenspeichern und später senden.

**Verbindungsüberwachung:**
- MQTT-Keep-Alive und automatische Neuverbindung.
- Zeigt im Display, ob LTE verbunden ist.
- Sendet regelmäßig einen Status (Akkustand, Signalstärke) an den Server.

### 6.2 Server (Raspberry Pi 4)

**Betriebssystem:** Raspberry Pi OS Lite (64 Bit).

| Dienst | Aufgabe |
|---|---|
| `mosquitto` | MQTT-Broker, Port 8883 (TLS) |
| Website-Backend (z. B. Python mit Flask) | Login, Nachrichten senden, Verlauf, Quittungen |
| `nginx` | HTTPS für die Website, Weiterleitung an das Backend |
| `wireguard` | VPN-Server für die Funksendeeinheit |
| SQLite | Speichert Benutzer, Nachrichten und Quittungen |

**Erreichbarkeit aus dem Internet:** Der Pager muss den Broker über das Mobilfunknetz erreichen. Dafür braucht der Router eine **Portweiterleitung** für 8883 (MQTT), 443 (Website) und 51820/UDP (WireGuard) sowie einen **DynDNS-Namen**, falls sich die IP-Adresse ändert.

### 6.3 Funksendeeinheit (Pi Zero 2 W)

Ein kleiner Dienst (z. B. Python oder C++ mit RadioLib):

1. Baut beim Start die WireGuard-Verbindung zum Pi 4 auf.
2. Verbindet sich mit Mosquitto über die VPN-Adresse und abonniert `pager/+/alarm`.
3. Kodiert jede Nachricht (ID + Text) und sendet sie über das SX1278.
4. Meldet seinen Status an `sender/status`.

> Einfachere Alternative: Ein zweiter ESP32 mit SX1278 hängt per USB am Pi Zero und übernimmt das Senden. Dann läuft auf beiden Seiten dieselbe RadioLib-Arduino-Version.

---

## 7. MQTT-Themen und Nachrichtenformat

| Thema | Richtung | Inhalt |
|---|---|---|
| `pager/<id>/alarm` | Server → Pager, Sender | neue Nachricht |
| `pager/<id>/ack` | Pager → Server | Quittung |
| `pager/<id>/status` | Pager → Server | Akku, Signal, Verbindung |
| `sender/status` | Sender → Server | Status der Funksendeeinheit |

**Beispiel Nachricht** (`pager/p01/alarm`, QoS 1):

```json
{
  "msg_id": "20261221-0001",
  "time": "2026-12-21T02:40:00+01:00",
  "prio": "hoch",
  "text": "Testnachricht"
}
```

**Beispiel Quittung** (`pager/p01/ack`):

```json
{
  "msg_id": "20261221-0001",
  "via": "lte",
  "acked_at": "2026-12-21T02:40:12+01:00"
}
```

- **QoS 1:** Der Broker wiederholt die Nachricht, bis der Empfänger sie bestätigt.
- **Persistente Sitzung** (`clean session = false`): Nachrichten, die ankommen, während der Pager kurz offline ist, werden nachgeliefert.
- **Funk:** Über 433 MHz wird nur `msg_id` + gekürzter Text übertragen, weil Funkpakete klein sein müssen.

---

## 8. Sicherheit

| Maßnahme | Wo | Warum |
|---|---|---|
| TLS (Port 8883) | Mosquitto | Nachrichten sind im Internet verschlüsselt |
| Benutzername + Passwort | Mosquitto (`password_file`) | Nur eigene Geräte dürfen verbinden |
| ACL (Zugriffsliste) | Mosquitto (`acl_file`) | Jeder Pager darf nur seine eigenen Themen lesen und schreiben |
| HTTPS + Login | Website | Nur berechtigte Personen können Nachrichten senden |
| WireGuard-VPN | Pi 4 ↔ Pi Zero | Funksender hängt nicht offen im Internet |
| Updates | alle Pis | `sudo apt update && sudo apt upgrade` regelmäßig |
| Keine Zugangsdaten im Repository | GitHub | Passwörter in `secrets.h` / `.env`, beide in `.gitignore` |

**Zertifikat:** Entweder Let's Encrypt (braucht einen Domainnamen) oder eine eigene kleine CA. Bei einer eigenen CA muss das CA-Zertifikat in die Pager-Firmware eingebaut werden.

**Beispiel `mosquitto.conf`:**

```conf
listener 8883
cafile   /etc/mosquitto/certs/ca.crt
certfile /etc/mosquitto/certs/server.crt
keyfile  /etc/mosquitto/certs/server.key
tls_version tlsv1.2

allow_anonymous false
password_file /etc/mosquitto/passwd
acl_file      /etc/mosquitto/acl

persistence true
```

**Beispiel `acl`:**

```conf
user web
topic write pager/+/alarm
topic read  pager/+/ack
topic read  pager/+/status

user p01
topic read  pager/p01/alarm
topic write pager/p01/ack
topic write pager/p01/status

user sender
topic read  pager/+/alarm
topic write sender/status
```

---

## 9. Aufbau Schritt für Schritt

Jede Phase endet mit einem **Test**. Erst wenn er klappt, geht es weiter.

### Phase 1 – Steckbrett mit WLAN

Ziel: Grundfunktionen des Pagers, Nachrichten zunächst über WLAN.

1. ESP32 auf das Steckbrett stecken, per USB an den PC.
2. Testprogramm „Blink“ aufspielen → Board und Toolchain funktionieren.
3. LED mit 220 Ω an GPIO7 → blinkt.
4. Taster an GPIO1 und GPIO3 → Druck wird im seriellen Monitor angezeigt.
5. OLED an I2C → I2C-Scanner findet 0x3C, Text erscheint.
6. Motor-Treiber aufbauen (Transistor, 1 kΩ, Diode) → Motor vibriert auf Befehl.
7. Mosquitto auf dem Pi 4 installieren, zunächst nur im Heimnetz.
8. ESP32 per WLAN mit dem Broker verbinden, `pager/p01/alarm` abonnieren.
9. Nachricht mit `mosquitto_pub` senden.

**Test:** Nachricht vom PC → Pager vibriert, LED blinkt, Text im Display, Taster 1 schickt Quittung.

### Phase 2 – Akku und Messung

Ziel: Pager läuft ohne Kabel, Verbrauch ist bekannt.

1. TP4056 mit LiPo verbinden, Laden über USB-C testen (LED am Modul).
2. LDO zwischen Akku und 3V3 einbauen.
3. INA219 in die Plusleitung des Akkus schalten.
4. Strom in jedem Zustand messen: Schlaf, Bereit, Alarm.
5. Spannungsteiler für den Akkustand, Anzeige im Display.
6. Schlafmodus programmieren, Taster als Weckquelle.

**Test:** Pager läuft eine definierte Zeit auf Akku. Gemessene Laufzeit stimmt grob mit der berechneten überein.

### Phase 3 – Mobilfunk

Ziel: Nachrichten kommen ohne WLAN an.

1. SIM aktivieren (1NCE-Portal).
2. SIM7080G per UART an den ESP32, Antenne anschrauben.
3. Mit AT-Befehlen testen: `AT`, `AT+CPIN?` (SIM erkannt), `AT+CSQ` (Signal), `AT+CGATT?` (im Netz).
4. TLS-Zertifikat und Zugangsdaten auf dem Broker einrichten.
5. Portweiterleitung und DynDNS am Router.
6. TinyGSM + MQTT über TLS in der Firmware.
7. eDRX einstellen und Stromverbrauch erneut messen.
8. Website auf dem Pi 4 aufsetzen (Login, Nachricht senden, Quittungsliste).

**Test:** WLAN am Pager aus. Nachricht über die Website → kommt per LTE an, Quittung erscheint auf der Website.

### Phase 4 – 433-MHz-Funk (Zusatzweg)

Ziel: Zweiter, vom Internet unabhängiger Weg.

1. SX1278 an den Pi Zero 2 W, SPI aktivieren.
2. WireGuard zwischen Pi Zero und Pi 4 einrichten.
3. Sende-Dienst auf dem Pi Zero: abonniert MQTT, sendet per Funk.
4. Zweites SX1278 an den Pager (SPI), Empfang mit RadioLib.
5. Doppelerkennung über `msg_id` in der Pager-Firmware.
6. Sendeleistung und Sendedauer auf die erlaubten Werte begrenzen (siehe [Abschnitt 10](#10-rechtliches-zum-funk)).

**Test:** SIM aus dem Pager entfernen. Nachricht über die Website → kommt per Funk an. Mit SIM: Nachricht erscheint nur einmal, Display zeigt den schnelleren Weg.

### Phase 5 – Gehäuse und Feinschliff

1. Schaltung von Steckbrett auf Lochraster oder eigene Platine übertragen.
2. Gehäuse entwerfen (z. B. 3D-Druck) mit Öffnungen für USB-C, Taster, LED und Display.
3. Antennen im Gehäuse unterbringen, ohne dass Metall sie abschirmt.
4. Ein-/Ausschalter in die Akkuleitung.
5. Langzeittest über mehrere Tage.

---

## 10. Rechtliches zum Funk

- Der 433-MHz-Weg nutzt das **SRD-Band 433,05–434,79 MHz** („Short Range Devices“). Es ist anmeldefrei, aber mit Auflagen:
  - **Sendeleistung max. 10 mW ERP.**
  - **Begrenzte Sendedauer** (Duty Cycle). Genaue Werte stehen in der Allgemeinzuteilung der Bundesnetzagentur und müssen vor dem Betrieb geprüft werden.
- **Es wird nicht auf BOS-Frequenzen** (Feuerwehr, Polizei, Rettungsdienst) **gesendet.** Ohne Zuteilung ist das verboten.
- **Fremden Funkverkehr** (z. B. echte Alarmierungen) abzuhören und auszuwerten ist in Deutschland nicht erlaubt. Der Pager empfängt nur die Signale der eigenen Funksendeeinheit.
- Für den Betrieb ist **keine Amateurfunklizenz** nötig, solange die SRD-Regeln eingehalten werden.

---

## 11. Einkaufsliste

Die vollständige Liste mit Links, Preisen und Lieferstatus liegt in [`docs/Pager_Einkaufsliste.xlsx`](docs/Pager_Einkaufsliste.xlsx). Gesamtkosten Stand Dezember 2026: **ca. 190 €** (ohne Versand, ohne den vorhandenen Raspberry Pi 4).

| Phase | Teile |
|---|---|
| 1 Steckbrett | 2× ESP32, OLED, Vibrationsmotor, 2× BC337, 2× 1N4148, 5× 1 kΩ, 3× LED, 3× 220 Ω, 2× Taster, Steckbrett, Jumper-Kabel, USB-Kabel |
| 2 Akku | LiPo 1000 mAh, TP4056 USB-C, INA219 |
| 3 Mobilfunk | SIM7080G-Board (mit Antennen), 1NCE-SIM |
| 4 Funk | 2× SX1278, 2× 433-MHz-Antenne |
| 5 Pi 2 | Raspberry Pi Zero 2 W, SD-Karte, Netzteil |

**Noch nicht auf der Liste:** LDO-Regler, 2× 100 kΩ (Spannungsteiler), Elko 470 µF, Ein-/Ausschalter, ESP32-S3 für den Endausbau.

---

## 12. Offene Punkte

- [ ] Endgültiges ESP32-S3-Board auswählen und Pinbelegung festlegen
- [ ] Versorgung des Waveshare-SIM7080G-Boards laut Wiki klären
- [ ] Prüfen, dass die SIM-Karte mit dem 1,8-V-SIM-Slot des Moduls funktioniert
- [ ] LDO-Regler auswählen
- [ ] Funkprotokoll festlegen: LoRa-Pakete oder POCSAG-ähnliches FSK
- [ ] Duty-Cycle-Grenzen für 433 MHz nachlesen und in der Sender-Software umsetzen
- [ ] Stromverbrauch messen und Laufzeit eintragen
- [ ] Gehäuse entwerfen

### Erkenntnisse aus der Planungsprüfung

- [ ] **Funkweg ist nicht unabhängig:** Die Funksendeeinheit bekommt ihre Nachrichten vom Pi 4 über VPN, also über das Internet. Fallen dort Strom oder Internet aus, sind beide Wege tot. Lösung: Sender direkt neben den Pi 4 stellen oder den Broker auf einen Server im Rechenzentrum verlegen.
- [ ] **SX1278 im Dauerempfang leert den Akku:** etwa 10–12 mA, bei 1000 mAh allein rund 4 Tage. Empfang takten (Kanalprüfung/CAD) und beim Sender eine lange Präambel verwenden.
- [ ] **Reichweite 433 MHz begrenzt:** Mit 10 mW je nach Gelände einige hundert Meter bis wenige Kilometer. Der Funkweg bleibt ein lokaler Zusatz.
- [ ] **Baugröße:** ESP32-Board, Waveshare-Board, Lader und Funkmodul werden zusammen zu groß. Vor Phase 3 prüfen, ob das **LilyGO T-SIM7080G-S3** (ESP32-S3, SIM7080G, Lader und Energieverwaltung auf einer Platine) eingesetzt wird. Langfristig eigene Platine.
- [ ] **Reihenfolge:** Den Funkweg erst angehen, wenn der Mobilfunkweg zuverlässig läuft und der Stromverbrauch gemessen ist.

---

## 13. Repository-Struktur

```
pager/
├── README.md
├── docs/
│   ├── Pager_Einkaufsliste.xlsx
│   ├── blockschaltbild.vsdx
│   └── bilder/
├── firmware/              # ESP32 (PlatformIO)
│   ├── platformio.ini
│   ├── src/
│   │   ├── main.cpp
│   │   ├── display.cpp
│   │   ├── alarm.cpp
│   │   ├── lte.cpp
│   │   └── radio.cpp
│   └── include/
│       └── secrets.example.h
├── server/                # Raspberry Pi 4
│   ├── mosquitto/
│   │   ├── mosquitto.conf
│   │   └── acl.example
│   ├── web/
│   └── wireguard/
│       └── wg0.example.conf
├── sender/                # Raspberry Pi Zero 2 W
│   └── sender.py
└── .gitignore             # secrets.h, .env, echte Schlüssel
```

---

## Lizenz

Noch festzulegen (z. B. MIT).
