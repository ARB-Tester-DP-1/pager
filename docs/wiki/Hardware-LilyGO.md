# Hardware – Variante LilyGO T-SIM7080G-S3

ESP32-S3, Mobilfunkmodem SIM7080G und Energieverwaltung AXP2101 auf einer Platine, Strom aus einem 18650-Akku. Schritt-für-Schritt-Aufbau: [ANLEITUNG_LILYGO.md](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md).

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


## Welche Board-Version?

Unter dem Namen „T-SIM7080G-S3“ gibt es **zwei verschiedene Boards**:

| | **Original (H606), mit PMU** ← dieses Projekt | „Standard“-Serie |
|---|---|---|
| Energieverwaltung | **AXP2101**-PMU per I2C | ohne AXP2101 |
| Modul | ESP32-S3, 16 MB Flash, **8 MB Octal-PSRAM** | ESP32-S3-WROOM-1 N16R2 (2 MB PSRAM) |
| Modem-Einschaltpin | GPIO41 | anderer Pin |
| Akku | 18650-Halter | 18650 |
| Zusätzlich | Kamera-Anschluss, SD | Qwiic, eSIM-Pads, GNSS an den ESP geführt |

**Beim Kauf auf „mit PMU“ / „AXP2101“ / Herstellernummer „H606“ achten.** Angebote mit „Standard“ oder „Without PMU“ im Namen sind die andere Version. Für sie gelten die Pins und der PMU-Code dieses Projekts **nicht**.

**Erkennen am Board:** Ein kleiner quadratischer Chip mit der Aufschrift **AXP2101** in der Nähe des Akkuhalters, ein Micro-USB-Anschluss zusätzlich zum USB-C.

## Aufbau

```mermaid
flowchart LR
    USB[USB-C] --> ESP
    USB --> PMU
    MUSB[Micro-USB<br/>nur Modem-Firmware] --> MOD
    AKKU[18650] --> PMU
    SOL[Solar 4,4–6 V] --> PMU
    PMU[AXP2101<br/>PMU] -- DC1 --> ESP[ESP32-S3<br/>16 MB Flash, 8 MB PSRAM]
    PMU -- DC3 --> MOD[SIM7080G<br/>LTE-M / NB-IoT / GNSS]
    PMU -- ALDO3 --> SD[microSD]
    ESP -- "UART 4/5, PWR 41,<br/>RI 3, DTR 42" --> MOD
    ESP -- "I2C 15/7, IRQ 6" --> PMU
    MOD --- SIM[Nano-SIM]
    MOD --- ANT[LTE- und<br/>GNSS-Antenne]
    ESP --> HDR[Stiftleisten<br/>2 × 16 Pins]
```

## Anschlüsse, Tasten, Schalter

| Element | Funktion |
|---|---|
| **USB-C** | Programmieren, serielle Ausgabe, Laden |
| **Micro-USB** | nur für Modem-Firmware-Updates. **Nicht benutzen.** LilyGO rät grundsätzlich davon ab, die Modem-Firmware zu aktualisieren. |
| **Seitenschalter** (neben USB) | trennt den Akku. Muss auf **ON**, sonst startet das Board nicht vom Akku. |
| **PWR-Taste** (PMU) | kurz (ca. 0,1 s) = einschalten, **6 s halten = ausschalten** |
| **BOOT** | für den Upload-Modus |
| **RST** | Neustart des ESP32 |
| **Nano-SIM-Halter** | SIM nur bei ausgeschaltetem Board einlegen |
| **LTE-Antenne, GNSS-Antenne** | U.FL-Stecker, vorsichtig aufdrücken |
| **Solar-Eingang** (PH2.0) | optional, 4,4–6 V, lädt nur den Akku |

## Fest belegte Pins

Laut LilyGO-Repository:

| Baustein | Signal | GPIO |
|---|---|---|
| Modem | PWR (Einschalten) | 41 |
| Modem | RXD (ESP empfängt) | 4 |
| Modem | TXD (ESP sendet) | 5 |
| Modem | RI (Modem meldet sich) | 3 |
| Modem | DTR (Schlaf erlauben) | 42 |
| PMU | SDA / SCL / IRQ | 15 / 7 / 6 |
| SD-Karte | CMD / CLK / DATA | 39 / 38 / 40 |
| PSRAM | intern | **35, 36, 37 – nie benutzen** |
| USB | D− / D+ | 19 / 20 |

## Freie Pins und unsere Belegung

Laut LilyGO sind **alle Kamera-Pins frei, wenn keine Kamera steckt**. Daraus nehmen wir:

| Funktion | GPIO | (Kamera-Funktion, ungenutzt) |
|---|---|---|
| I2C SDA (OLED, INA219) | **13** | D6 |
| I2C SCL | **21** | D5 |
| Motor | **1** | SCL |
| LED | **2** | SDA |
| Taster 1 | **16** | VSYNC |
| Taster 2 | **17** | HREF |
| SX1278 SCK | **12** | PCLK |
| SX1278 MOSI | **11** | D7 |
| SX1278 MISO | **10** | D8 |
| SX1278 NSS | **9** | D9 |
| SX1278 RST | **14** | D2 |
| SX1278 DIO0 | **47** | D3 |
| SX1278 DIO1 | **48** | D4 |
| Piepser (über 100 Ω) | **18** | Reset |
| Reserve | 8 | XCLK |

SDA 13 / SCL 21 verwendet LilyGO selbst als Beispiel für einen zusätzlichen I2C-Bus.

> **⚠️ Prüfen, bevor du verdrahtest:** Welche dieser GPIOs tatsächlich auf die beiden Stiftleisten geführt sind, zeigt nur die **Pinout-Grafik** des Herstellers (im LilyGO-Repository und auf der Produktseite) bzw. die Beschriftung auf der Platine. Liegt ein Pin nicht auf der Leiste, einen anderen aus der Liste nehmen und in `firmware/include/board.h` ändern. **Nicht verwenden:** 0, 3, 45, 46 (Strapping), 19, 20 (USB), 35–37 (PSRAM) und alle Pins aus L.3.

Diese Belegung steht in der Firmware in `firmware/include/board.h`, Abschnitt `BOARD_LILYGO`.

## Was man nie tun darf

Aus den Warnungen von LilyGO:

| Nie … | weil … |
|---|---|
| die Spannung **DC1** per Software ändern | DC1 versorgt den ESP32-S3 |
| **BLDO1** abschalten | dann können ESP32 und Modem nicht mehr miteinander reden (Pegelwandler) |
| Spannungen anderer Bausteine verstellen | kann sie dauerhaft beschädigen |
| GPIO 35–37 benutzen | gehören zum PSRAM |
| die SIM bei laufendem Modem einstecken | sie wird dann nicht erkannt |
| GPS und Mobilfunk gleichzeitig erwarten | der SIM7080G kann nur eines von beiden zur selben Zeit |
| mehr als 1 A aus DC5 ziehen | Überlast |

## Stromversorgung

![LilyGO Stromversorgung](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/08_lilygo_stromversorgung.svg?raw=true)

Die PMU übernimmt alles, was in der C3-Variante drei Bauteile brauchte:

| Aufgabe | C3-Variante | LilyGO |
|---|---|---|
| Akku laden | TP4056-Platine | PMU, Ladestrom per Software |
| 3,3 V erzeugen | LDO MCP1700 | PMU (DC1) |
| Modem versorgen | direkt am Akku + Elko | PMU (DC3) |
| Akkuspannung messen | Spannungsteiler + ADC | PMU per I2C |
| Schutz | Schutzschaltung im LiPo | PMU |

## Gemeinsame Schaltungen

LED, Taster, OLED und Motor-Treiber sind identisch mit der Variante C3, nur an anderen GPIOs: siehe [Hardware C3 – Schaltungen](Hardware-C3.md#schaltungen).

![LilyGO Verdrahtung](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/07_lilygo_verdrahtung.svg?raw=true)
