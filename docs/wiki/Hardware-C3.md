# Hardware – Variante C3 (Einzelbauteile)

Alle Bauteile, Schaltungen und Pinbelegungen der Variante mit ESP32-C3 (Phase 1–2), danach ESP32-S3 und Waveshare-Modem. Schritt-für-Schritt-Aufbau: [ANLEITUNG_C3.md](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md).

## Bauteile

### ESP32-Entwicklungsboard (Mikrocontroller)
Das „Gehirn“ des Pagers. Steuert alle Bauteile, verarbeitet Nachrichten und schläft zwischendurch, um Strom zu sparen.

- **Phase 1–2:** ESP32-C3-DevKitM-1 (RISC-V, 1 Kern, 160 MHz, WLAN, Bluetooth LE). Günstig und für Display, Motor, LED und Taster ausreichend.
- **Ab Phase 3:** ESP32-S3. Der C3 hat nach Abzug von Flash-, USB-, Boot- und Programmier-Pins nur etwa 8 frei nutzbare Pins. Mobilfunk (UART + PWRKEY = 3 Pins) und Funk (SPI + RST + DIO = 6–7 Pins) passen zusätzlich zu Display, Motor, LED und Tastern nicht mehr darauf.
- Logikpegel **3,3 V**. Kein Pin verträgt 5 V.

### OLED-Display 0,96 Zoll, SSD1306, I2C
Zeigt Nachrichtentext, Uhrzeit, Akkustand und Empfangsweg (LTE / Funk).

- 128 × 64 Pixel, einfarbig, bei Textgröße 1 etwa 21 Zeichen × 8 Zeilen.
- Anschluss über **I2C**: SDA (Daten) und SCL (Takt), plus 3,3 V und GND.
- Adresse meist **0x3C** (bei manchen Modulen 0x3D).
- Verbraucht eingeschaltet je nach Inhalt etwa 10–20 mA. Deshalb nach 30 s automatisch aus.

### Vibrationsmotor (EKULIT VM1003A3.0, 3 V, 85 mA)
Spürbarer Alarm durch eine Unwucht auf der Motorwelle.

- 85 mA sind deutlich mehr, als ein ESP32-Pin liefern darf (empfohlen max. ca. 20 mA). Deshalb über einen Transistor geschaltet.

### Transistor BC337-25 (NPN)
Elektronischer Schalter für den Motor. Ein kleiner Basisstrom lässt einen großen Strom von Kollektor zu Emitter fließen.

- Kollektorstrom bis 800 mA, Stromverstärkung (hFE) der Gruppe -25: 160–400.
- Für 85 mA Motorstrom reichen rechnerisch etwa 0,5 mA Basisstrom. Mit 2,6 mA (siehe unten) ist der Transistor sicher voll durchgeschaltet.

### Widerstand 1 kΩ (Basiswiderstand)
Begrenzt den Strom vom ESP32-Pin in die Basis:

```
I_B = (3,3 V − 0,7 V) / 1000 Ω ≈ 2,6 mA
```

### Diode 1N4148 (Freilaufdiode)
Der Motor ist eine Spule. Beim Abschalten erzeugt sie eine kurze Gegenspannung, die den Transistor zerstören kann. Die Diode liegt **parallel zum Motor, in Sperrrichtung** (Kathode zu Plus) und schließt diese Spitze kurz.

### LED + Widerstand 220 Ω
Optischer Alarm und Statusanzeige.

```
I_LED = (3,3 V − 2,0 V) / 220 Ω ≈ 6 mA   (rote LED, Flussspannung ca. 2 V)
```

| Muster | Bedeutung |
|---|---|
| schnelles Blinken | Alarm aktiv |
| kurzer Blitz alle 10 s | ungelesene Nachricht |
| aus | nichts Neues |

### Piepser (passiver Piezo-Schallwandler, 4 kHz)
Akustischer Alarm, wie bei einem echten Melder. Verwendet wird ein **passiver** Schallwandler (EKULIT RMP-14P/HT, reichelt SUMMER EPM 121): Er hat keine eigene Elektronik, der ESP32 erzeugt die Töne selbst mit der PWM (LEDC). So sind verschiedene Tonmuster möglich.

```
GPIO10 ──[100 Ω]── Piezo + ── Piezo − ── GND
```

- Der Wandler braucht laut Datenblatt höchstens 5 mA, er darf deshalb direkt am GPIO hängen. Der 100-Ω-Widerstand begrenzt die Umladeströme der Piezoscheibe.
- Am lautesten ist er nahe seiner Resonanz von ca. 4 kHz. Die 85 dB aus dem Datenblatt gelten für 10 cm Abstand und höhere Spannungen, an 3,3 V ist er leiser. Wird es zu leise, später auf zwei gegenphasig angesteuerte Pins umbauen (doppelte Spannung, ca. +6 dB).

| Meldung | Tonfolge (7 Töne à 300 ms = 2,1 s) |
|---|---|
| Einsatz | aufsteigend 2100 → 2400 → 2700 Hz, zweimal, der letzte hohe Ton bleibt stehen |
| Freitext | auf und ab 2100 → 2400 → 2700 → 2400 → 2100 → 2400 → 2700 Hz |

| Priorität | Wiederholung |
|---|---|
| hoch | alle 3 s, bis quittiert (max. 60 s) |
| normal | alle 10 s, bis quittiert (max. 60 s) |
| lautlos | kein Ton, nur Vibration und LED; in der Kopfzeile steht ein `x` |

Die Töne liegen bewusst unter der Resonanz: angenehmer als ein schriller 4-kHz-Piep, dafür etwas leiser. Ist der Pager in der Jacke zu leise, lassen sich die Töne in `toene.h` nach oben schieben (z. B. 2800/3200/3600 Hz).

Die Tonmuster stehen in `firmware/include/toene.h`. Lautlos wird mit Taster 2 lang umgeschaltet und bleibt nach einem Neustart erhalten.

### Taster (2 Stück, 6 × 6 mm)
| Taster | Kurz drücken | Lang drücken (1 s) |
|---|---|---|
| 1 | Alarm stoppen und quittieren | Display ein/aus |
| 2 | nächste Seite der Meldung (später: nach der letzten Seite die vorige Meldung) | lautlos ein/aus (kurzer Piep beim Einschalten des Tons) |

Beide schalten gegen GND. Der **interne Pull-up** des ESP32 hält den Pin im Ruhezustand auf HIGH, gedrückt wird er LOW. Entprellung in der Software (ca. 30 ms). Taster 1 dient auch als Weckquelle aus dem Schlaf.

### LiPo-Akku 3,7 V, 1000 mAh (Akyga LP803040, mit Schutzschaltung)
- Spannung: 4,2 V voll, 3,7 V nominal, ca. 3,0 V leer.
- Maße 40 × 30 × 8 mm, 20 g, JST-Stecker.
- Die Schutzschaltung (PCM) schaltet bei Tiefentladung, Überladung und Kurzschluss ab.

### Ladeplatine TP4056 mit USB-C
Lädt den Akku mit max. 1 A nach dem Verfahren Konstantstrom/Konstantspannung bis 4,2 V.

- Bei 1000 mAh entspricht 1 A der Laderate 1 C, das ist die Obergrenze. Schonender sind 0,5 A. Der Ladestrom lässt sich über den Widerstand R_PROG auf der Platine ändern (laut TP4056-Datenblatt: 2,4 kΩ ≈ 0,5 A).
- Der Pager darf während des Ladens laufen.

### INA219 (Strom- und Spannungsmesser)
Nur für die Entwicklung. Misst den Strom in jedem Betriebszustand, um die Akkulaufzeit zu berechnen (siehe [Strombudget](Stromverbrauch.md#strombudget)).

- I2C, Adresse **0x40**, teilt sich den Bus mit dem Display.
- Messbereich bis ±3,2 A über einen 0,1-Ω-Shunt, Auflösung ca. 0,1 mA. Für Ströme unter 1 mA (Tiefschlaf) zu ungenau, dafür ein Multimeter im µA-Bereich nehmen.

### Mobilfunkmodul SIM7080G (Waveshare-Board für Raspberry Pi Pico)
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

### IoT-SIM (1NCE Lifetime Flat)

> **Nur für Firmen:** 1NCE verkauft laut eigener FAQ nicht an Privatpersonen. Alternativen und Entscheidung: [Konzept Mobilfunk, SIM-Karte](Konzept-Mobilfunk.md#3-sim-karte-und-tarif).
- 12 € für 10 Jahre plus 1 € für die Karte, inklusive Datenvolumen und SMS.
- Eine Nachricht ist wenige hundert Byte groß. Selbst tausende Nachrichten verbrauchen kaum Volumen.
- APN: `iot.1nce.net`.

### Funkmodul SX1278 (433 MHz, Empfänger im Pager)
- Kann **LoRa** (sehr empfindlich, große Reichweite, langsam) und **FSK** (schneller, für POCSAG-ähnliche Signale).
- Anschluss über **SPI** (SCK, MOSI, MISO, NSS) plus RST und DIO0.
- Empfangsstrom ca. 10–12 mA, Schlafstrom unter 1 µA. Deshalb wird der Empfang getaktet (siehe [Getakteter Empfang](Funk-433-MHz.md#getakteter-empfang)).
- **Nur 3,3 V.**

## Schaltungen


### Motor-Treiber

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

### LED

```
GPIO ──[220 Ω]──►|── GND
                LED: langes Bein (Anode) zum Widerstand
```

### Taster

```
GPIO ──[Taster]── GND      (interner Pull-up aktiv)
```

### I2C-Bus (Display + INA219)

```
3V3   ──┬──────────────┬──────────
GND   ──┼──┬───────────┼──┬───────
SDA   ──┼──┼──┬────────┼──┼──┬────
SCL   ──┼──┼──┼──┬─────┼──┼──┼──┬─
        V  G  D  C     V  G  D  C
       [ OLED 0x3C ]  [ INA219 0x40 ]
```

Beide Module haben in der Regel eigene Pull-up-Widerstände auf SDA und SCL. Zusätzliche Widerstände sind nicht nötig.

### Akkuspannung messen

```
Akku + ──[100 kΩ]──┬──[100 kΩ]── GND
                   │
                 GPIO (ADC)
```

Halbiert die Akkuspannung: 4,2 V → 2,1 V. Der Teiler zieht dauerhaft ca. 21 µA, das ist vernachlässigbar. Ein 100-nF-Kondensator vom ADC-Pin nach GND beruhigt die Messung.

![Verdrahtung Phase 1](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/01_verdrahtung_phase1.svg?raw=true)

![Motor-Treiber](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/02_motor_treiber.svg?raw=true)

![LED, Taster, Teiler](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/03_led_taster_teiler.svg?raw=true)

## Pinbelegung Phase 1–2 (ESP32-C3-DevKitM-1)

| Funktion | Pin | Gegenstelle |
|---|---|---|
| I2C SDA | GPIO4 | OLED SDA, INA219 SDA |
| I2C SCL | GPIO5 | OLED SCL, INA219 SCL |
| Motor | GPIO6 | 1 kΩ → Basis BC337 |
| LED | GPIO7 | 220 Ω → LED |
| Taster 1 | GPIO1 | Taster → GND |
| Taster 2 | GPIO3 | Taster → GND |
| Piepser | GPIO10 | 100 Ω → Piezo → GND |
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

## Pinbelegung ab Phase 3 (ESP32-S3, vorläufig)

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

## Stromversorgung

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

**Warum das Mobilfunkmodul direkt am Akku?**
Beim Senden zieht es kurze Stromspitzen von mehreren hundert Milliampere. Über den kleinen LDO würde die Spannung einbrechen und der ESP32 neu starten. Ein Elko mit 470 µF nahe am Modul puffert die Spitzen.

![Stromversorgung](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/04_stromversorgung.svg?raw=true)
