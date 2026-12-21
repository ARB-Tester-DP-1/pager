# Bauanleitung ESP32-Pager – Variante „LilyGO T-SIM7080G-S3“

> **Variante:** ESP32-S3, Mobilfunkmodem SIM7080G und Energieverwaltung (PMU AXP2101) sitzen fertig auf einer Platine. Strom kommt aus einem 18650-Rundakku in der Halterung auf der Rückseite.
> Die Variante mit Einzelbauteilen steht in [ANLEITUNG_C3.md](ANLEITUNG_C3.md). Welche passt, erklärt [ANLEITUNG.md](ANLEITUNG.md).

Aufbau wie in der C3-Anleitung: Jede Phase hat **Ziel**, **Material**, **Schritte** mit **Warum?**, **✅ Prüfen** und **Typische Fehler**. Was in beiden Varianten gleich ist (Server, Website, Funksender, Grundlagen), steht nur einmal in der C3-Anleitung. Hier steht dann ein Link mit dem genauen Abschnitt.

> **Stand:** Die LilyGO-spezifischen Angaben (Pins, PMU, Tasten) stammen aus dem offiziellen LilyGO-Repository `Xinyuan-LilyGO/LilyGo-T-SIM7080G` und dem LilyGO-Wiki. Getestet auf echter Hardware ist noch nichts. Wo ich unsicher bin, steht **„prüfen“** dabei.

---

## Inhalt

- [Welche Board-Version?](#welche-board-version)
- [Teil 0 – Vorbereitung](#teil-0--vorbereitung)
- [Teil L – Das Board kennenlernen](#teil-l--das-board-kennenlernen)
- [Phase 1 – Board, Akku, Bauteile, WLAN](#phase-1--board-akku-bauteile-wlan)
- [Phase 2 – Akku und Strom messen](#phase-2--akku-und-strom-messen)
- [Phase 3 – Mobilfunk und Server](#phase-3--mobilfunk-und-server)
- [Phase 4 – 433-MHz-Funk](#phase-4--433-mhz-funk)
- [Phase 5 – Gehäuse und Feinschliff](#phase-5--gehäuse-und-feinschliff)
- [Anhang – Fehlersuche LilyGO](#anhang--fehlersuche-lilygo)

```mermaid
flowchart LR
    V[Teil 0 + L<br/>Vorbereitung,<br/>Board kennenlernen] --> P1[Phase 1<br/>Board, Akku,<br/>Bauteile, WLAN]
    P1 --> P2[Phase 2<br/>Strom messen]
    P2 --> P3[Phase 3<br/>Mobilfunk + Server]
    P3 --> P4[Phase 4<br/>433-MHz-Funk]
    P4 --> P5[Phase 5<br/>Gehäuse]
```

Gegenüber der C3-Variante fällt Folgendes weg: Ladeplatine, LDO, Spannungsteiler, Elko fürs Modem, das Verkabeln des Modems und der Board-Wechsel vor Phase 3.

---

## Welche Board-Version?

Unter dem Namen „T-SIM7080G-S3“ gibt es **zwei verschiedene Boards**:

| | **Original (H606), mit PMU** ← diese Anleitung | „Standard“-Serie |
|---|---|---|
| Energieverwaltung | **AXP2101**-PMU per I2C | ohne AXP2101 |
| Modul | ESP32-S3, 16 MB Flash, **8 MB Octal-PSRAM** | ESP32-S3-WROOM-1 N16R2 (2 MB PSRAM) |
| Modem-Einschaltpin | GPIO41 | anderer Pin |
| Akku | 18650-Halter | 18650 |
| Zusätzlich | Kamera-Anschluss, SD | Qwiic, eSIM-Pads, GNSS an den ESP geführt |

**Beim Kauf auf „mit PMU“ / „AXP2101“ / Herstellernummer „H606“ achten.** Angebote mit „Standard“ oder „Without PMU“ im Namen sind die andere Version. Für sie gelten die Pins und der PMU-Code dieser Anleitung **nicht**.

**Erkennen am Board:** Ein kleiner quadratischer Chip mit der Aufschrift **AXP2101** in der Nähe des Akkuhalters, ein Micro-USB-Anschluss zusätzlich zum USB-C.

---

# Teil 0 – Vorbereitung

### 0.1 Werkzeug und Grundlagen

Wie in der C3-Anleitung, [Teil 0](ANLEITUNG_C3.md#teil-0--vorbereitung): Multimeter, Lötkolben, Steckbrett, Widerstands-Farbcodes, Polung von LED/Diode/Transistor. Zusätzlich:

| Was | Wofür |
|---|---|
| USB-C-Kabel **mit Datenleitungen** | Programmieren (viele USB-C-Kabel können nur laden) |
| Jumper-Kabel **Buchse–Stecker** (female–male) | von der Stiftleiste des Boards zum Steckbrett |
| 18650-Akku **flat-top**, ab 2500 mAh | Stromversorgung |

### 0.2 Sicherheit mit dem 18650-Akku

Ein 18650 speichert ein Vielfaches der Energie des kleinen LiPo. Ein Kurzschluss kann ihn in Sekunden stark erhitzen.

- **Nur flat-top-Zellen** (flacher Pluspol) verwenden, das empfiehlt LilyGO für die Halterung. Zellen mit Knopf passen oft zu stramm oder gar nicht.
- **Polung:** In der Halterung ist `+` und `−` markiert. Falsch herum eingelegt kann die PMU beschädigt werden.
- Ungeschützte Zellen (ohne eingebaute Schutzschaltung) sind hier in Ordnung, weil die PMU Kurzschluss- und Überlastschutz hat. Trotzdem **nie lose in der Tasche** mit Schlüsseln oder Münzen transportieren, nur in einer Kunststoffbox.
- Beschädigte Ummantelung (Schrumpfschlauch eingerissen) → Zelle nicht mehr verwenden. Der Becher ist der Minuspol, eine Beschädigung führt schnell zum Kurzschluss.
- Laden auf nicht brennbarer Unterlage und nicht unbeaufsichtigt.

### 0.3 Software

1. VS Code + PlatformIO + Git wie in der C3-Anleitung, [Abschnitt 0.3](ANLEITUNG_C3.md#03-software-auf-dem-pc).
2. In PlatformIO unten in der blauen Leiste die Umgebung **`lilygo-t-sim7080g-s3`** wählen. Oder im Terminal immer `-e lilygo-t-sim7080g-s3` anhängen:
   ```bash
   pio run -e lilygo-t-sim7080g-s3 -t upload
   pio device monitor -e lilygo-t-sim7080g-s3
   ```
3. Die Umgebung setzt automatisch: 16 MB Flash, Octal-PSRAM, **USB-CDC beim Start** (damit `Serial` über den USB-C-Anschluss läuft), und lädt die Bibliothek **XPowersLib** für die PMU.
4. `firmware/include/secrets.example.h` nach `secrets.h` kopieren.

**USB-Treiber:** Nicht nötig. Der ESP32-S3 hat USB direkt im Chip, Windows, macOS und Linux erkennen ihn ohne Zusatztreiber.

---

# Teil L – Das Board kennenlernen

Bevor irgendetwas angeschlossen wird: Was ist auf dem Board, und was darf man auf keinen Fall tun?

### L.1 Aufbau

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

### L.2 Anschlüsse, Tasten, Schalter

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

### L.3 Fest belegte Pins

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

### L.4 Freie Pins und unsere Belegung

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

### L.5 Was man nie tun darf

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

### L.6 Stromversorgung

![LilyGO Stromversorgung](bilder/08_lilygo_stromversorgung.svg)

Die PMU übernimmt alles, was in der C3-Variante drei Bauteile brauchte:

| Aufgabe | C3-Variante | LilyGO |
|---|---|---|
| Akku laden | TP4056-Platine | PMU, Ladestrom per Software |
| 3,3 V erzeugen | LDO MCP1700 | PMU (DC1) |
| Modem versorgen | direkt am Akku + Elko | PMU (DC3) |
| Akkuspannung messen | Spannungsteiler + ADC | PMU per I2C |
| Schutz | Schutzschaltung im LiPo | PMU |

---

# Phase 1 – Board, Akku, Bauteile, WLAN

**Ziel:** Das Board läuft vom Akku. Display, Motor, LED und Taster funktionieren. Eine Nachricht über WLAN löst den Alarm aus und wird quittiert.

**Material:**

| Anzahl | Teil |
|---|---|
| 1 | LilyGO T-SIM7080G-S3 **mit PMU** (inkl. LTE-/GNSS-Antenne, 2 Stiftleisten) |
| 1 | 18650-Akku flat-top, z. B. Panasonic NCR18650GA |
| 1 | OLED 0,96" SSD1306, I2C |
| 1 | Vibrationsmotor 3 V |
| 1 | BC337-25, 1N4148, 1 kΩ |
| 1 | LED rot, 220 Ω |
| 2 | Taster 6 × 6 mm |
| 1 | Steckbrett, Jumper-Kabel Buchse–Stecker und Stecker–Stecker |
| 1 | USB-C-Datenkabel |
| 1 | Raspberry Pi 4 (Broker) |

**Gesamtschaltung dieser Phase:**

![LilyGO Verdrahtung](bilder/07_lilygo_verdrahtung.svg)

---

### Schritt 1.1 – Stiftleisten anlöten

1. Die beiden 16-poligen Stiftleisten mit den **langen Stiften nach unten** in ein Steckbrett stecken, im Abstand der Lötaugen des Boards.
2. Board von oben auflegen. So stehen die Stifte garantiert senkrecht.
3. Erst je einen Stift an beiden Enden anlöten, Sitz prüfen, dann die übrigen.
4. Board vom Steckbrett ziehen.

**Warum so?** Schief gelötete Stiftleisten passen nie wieder gerade ins Steckbrett.

**Wohin mit dem Board?** Es ist 3,2 cm breit und hat unten den Akkuhalter. Es passt **nicht** sinnvoll in ein 400er-Steckbrett. Das Board liegt deshalb **neben** dem Steckbrett, die Verbindungen laufen über **Buchse–Stecker-Kabel** von der Stiftleiste zum Steckbrett.

**✅ Prüfen:** Mit Lupe alle Lötstellen: glänzend, kegelförmig, keine Brücken zwischen Nachbarstiften.

---

### Schritt 1.2 – Erster Start nur mit USB

Noch **kein Akku**, keine SIM, nichts angeschlossen.

1. Seitenschalter auf **OFF**.
2. USB-C an den PC.
3. Testcode in `src/main.cpp` (Original vorher sichern):

   ```cpp
   #include <Arduino.h>

   void setup() {
     Serial.begin(115200);
   }

   void loop() {
     Serial.printf("Hallo vom ESP32-S3, PSRAM: %u Bytes\n", ESP.getPsramSize());
     delay(1000);
   }
   ```

4. Umgebung `lilygo-t-sim7080g-s3`, hochladen, Monitor öffnen.

**✅ Prüfen:** Jede Sekunde `Hallo vom ESP32-S3, PSRAM: 8388608 Bytes` (oder ein ähnlicher Wert um 8 MB). Steht dort 0, ist die PSRAM-Einstellung falsch oder es ist die „Standard“-Version mit 2 MB.

**Typische Fehler:**

| Problem | Lösung |
|---|---|
| Kein Port sichtbar | Ladekabel statt Datenkabel; anderes Kabel probieren |
| Upload schlägt fehl | **BOOT gedrückt halten**, RST kurz drücken, BOOT loslassen, erneut hochladen |
| Board war vorher falsch abgeschaltet und reagiert nicht | USB einstecken, **BOOT halten, dann PWR halten** → Download-Modus |
| Upload klappt, aber keine Ausgabe | `ARDUINO_USB_CDC_ON_BOOT=1` fehlt (steht in `platformio.ini`); nach dem Upload einmal RST drücken |

---

### Schritt 1.3 – PMU kennenlernen

**Warum zuerst die PMU?** Sie entscheidet, ob Akku geladen wird, ob das Modem Strom bekommt und wie voll der Akku ist. Ohne funktionierende PMU geht später nichts.

**Testcode** (nutzt `src/pmu.cpp` aus dem Repository):

```cpp
#include <Arduino.h>
bool pmuInit();
float pmuAkkuSpannung();
int pmuAkkuProzent();
bool pmuLaedt();
bool pmuUsbDa();

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println(pmuInit() ? "PMU ok" : "PMU FEHLER");
}

void loop() {
  Serial.printf("USB: %s  Akku: %.2f V  %d %%  lädt: %s\n",
                pmuUsbDa() ? "ja" : "nein", pmuAkkuSpannung(),
                pmuAkkuProzent(), pmuLaedt() ? "ja" : "nein");
  delay(2000);
}
```

**Was `pmuInit()` tut** (siehe `src/pmu.cpp`):

| Aufruf | Bedeutung |
|---|---|
| `pmu.begin(Wire1, …, 15, 7)` | PMU auf ihrem eigenen I2C-Bus ansprechen |
| `disableTSPinMeasure()` | Temperaturfühler-Eingang abschalten. Das Board hat **keinen** Fühler (NTC). Ohne diese Zeile blinkt die Lade-LED und **es wird nicht geladen**. |
| `setChargeTargetVoltage(4V2)` | Ladeschluss 4,2 V |
| `setChargerConstantCurr(500MA)` | Ladestrom 500 mA |
| `enableBattVoltageMeasure()` usw. | Messungen einschalten |

**✅ Prüfen:** `PMU ok`, `USB: ja`, `Akku: 0.00 V` (noch kein Akku).

---

### Schritt 1.4 – Akku einsetzen

1. USB abziehen, Seitenschalter **OFF**.
2. 18650 in die Halterung: **Pluspol an `+`** (Markierung in der Halterung). Zweimal hinschauen.
3. USB-C wieder einstecken, Schalter **ON**.

**✅ Prüfen:**
- Monitor zeigt eine Akkuspannung zwischen 3,0 und 4,2 V und `lädt: ja` (außer der Akku ist schon voll).
- Mit dem Multimeter direkt am Akku messen und vergleichen. Abweichung sollte unter 0,05 V liegen.
- USB abziehen: Das Board läuft weiter, `USB: nein`, `lädt: nein`.

**Startet das Board nicht vom Akku:** Schalter auf ON, PWR-Taste **2 s** halten.

**Ladestrom:** 500 mA lädt einen 3450-mAh-Akku in etwa 7–8 Stunden. Schneller geht es mit 1000 mA (`XPOWERS_AXP2101_CHG_CUR_1000MA` in `pmu.cpp`). Für eine Zelle dieser Größe ist 1 A unkritisch (unter 0,3 C), 500 mA schonen aber das Board und die Zelle.

---

### Schritt 1.5 – Stromschienen am Steckbrett

1. Vom Pin **3V3** der Stiftleiste ein rotes Kabel an die **+ Schiene** des Steckbretts.
2. Vom Pin **GND** ein schwarzes Kabel an die **− Schiene**.

**✅ Prüfen:** Board an, an den Schienen **3,3 V** messen. Board aus, Durchgangsprüfung zwischen + und −: kein Piepen.

---

### Schritt 1.6 – LED, Taster, Display, Motor

Die Schaltungen sind **genau dieselben** wie in der C3-Variante. Nur die GPIOs sind andere. Folge der C3-Anleitung und ersetze die Pins:

| Bauteil | C3-Anleitung | Pin dort | **Pin hier** |
|---|---|---|---|
| LED + 220 Ω | [Schritt 1.3](ANLEITUNG_C3.md#schritt-13--led) | GPIO7 | **IO2** |
| Taster 1 / 2 | [Schritt 1.4](ANLEITUNG_C3.md#schritt-14--taster) | GPIO1 / GPIO3 | **IO16 / IO17** |
| OLED SDA / SCL | [Schritt 1.5](ANLEITUNG_C3.md#schritt-15--oled-display) | GPIO4 / GPIO5 | **IO13 / IO21** |
| Motor-Treiber | [Schritt 1.6](ANLEITUNG_C3.md#schritt-16--motor-treiber) | GPIO6 | **IO1** |

Die Testprogramme aus der C3-Anleitung funktionieren, wenn du die Pin-Zahlen änderst. Beim I2C-Scanner: `Wire.begin(13, 21);`

**Wichtig beim I2C-Scanner:** Er scannt den Bus `Wire` (Pins 13/21) und findet dort nur das OLED (0x3C). Die PMU (0x34) hängt auf dem zweiten Bus `Wire1` (Pins 15/7) und erscheint hier **nicht**. Das ist richtig so.

**Warum ein eigener Bus fürs Display?** Die PMU steuert die Stromversorgung des ganzen Boards. Ein Fehler auf ihrem Bus, z. B. durch ein defektes Display, könnte die Kommunikation mit ihr stören. Getrennte Busse halten das auseinander.

**Motor an 3V3?** Ja, wie in der C3-Variante. Die PMU liefert genug Strom. Startet das Board neu, wenn der Motor anläuft, die Diode prüfen und einen Elko (z. B. 100 µF) zwischen + und − Schiene setzen.

**✅ Prüfen:** Jedes Bauteil einzeln mit seinem Testprogramm, genau wie in der C3-Anleitung.

---

### Schritt 1.7 – MQTT-Broker

Identisch: [C3-Anleitung, Schritt 1.7](ANLEITUNG_C3.md#schritt-17--mqtt-broker-auf-dem-raspberry-pi).

---

### Schritt 1.8 – Pager-Firmware Phase 1

1. Original-`main.cpp` wiederherstellen (`git checkout firmware/src/main.cpp`).
2. `secrets.h` ausfüllen wie in der [C3-Anleitung, Schritt 1.8](ANLEITUNG_C3.md#schritt-18--pager-firmware-phase-1). Der ESP32-S3 kann ebenfalls nur **2,4-GHz-WLAN**.
3. Umgebung **`lilygo-t-sim7080g-s3`**, hochladen.

Die Firmware ist dieselbe wie bei der C3-Variante. Durch `-DBOARD_LILYGO` nimmt sie die Pins aus dem LilyGO-Abschnitt von `board.h` und startet zusätzlich die PMU. Im Monitor steht beim Start:

```
Pager auf LilyGO T-SIM7080G-S3
Akku: 3.94 V
MQTT verbinden ... ok
```

**✅ Prüfen:** Die acht Tests aus der [C3-Anleitung, Schritt 1.8](ANLEITUNG_C3.md#schritt-18--pager-firmware-phase-1), zusätzlich: alles auch **ohne USB, nur vom Akku**.

### ✅ Abschluss Phase 1

- [ ] PMU ok, Akku wird geladen, Spannung stimmt mit Multimeter überein
- [ ] Board läuft vom Akku (Schalter ON)
- [ ] LED, Taster, OLED, Motor funktionieren an den neuen Pins
- [ ] Nachricht über WLAN → Alarm → Quittung
- [ ] Doppelte `msg_id` ignoriert, Nachricht nach Offline-Zeit nachgeliefert

---

# Phase 2 – Akku und Strom messen

**Ziel:** Du weißt, wie viel Strom das Board in jedem Zustand braucht, und damit, wie lange der Akku hält.

**Material:** INA219 (optional, aber empfohlen) oder Multimeter mit mA- und µA-Bereich, Kupferklebeband, dünne Litze, ein Streifen dünner Kunststoff (z. B. aus einer Klarsichthülle).

---

### Schritt 2.1 – Wo misst man beim 18650-Halter?

In der C3-Variante wird der INA219 einfach in die Plusleitung gesteckt. Beim LilyGO steckt der Akku direkt in der Halterung, es gibt keine Leitung zum Auftrennen. Die Lösung ist ein **Batterie-Trenner**:

```
        Halterung −                        Akku −
            │                                │
            ▼                                ▼
   ┌────────────────────────────────────────────────┐
   │ Kupferband  ─┐   Kunststoffstreifen   ┌─ Kupferband │
   │ (Seite zur   │   (isoliert beide      │  (Seite zum │
   │  Halterung)  │    Seiten voneinander) │   Akku)     │
   └──────────────┼────────────────────────┼─────────────┘
                  │                        │
               Litze A                  Litze B
                  │                        │
                  └──── INA219 / Multimeter ┘
```

**Bauen:**
1. Einen Kunststoffstreifen, ca. 1 × 4 cm, zuschneiden.
2. Auf **jede Seite** ein Stück Kupferklebeband kleben. Die beiden Kupferstücke dürfen sich **nirgends** berühren, auch nicht an der Kante.
3. An jedes Kupferstück eine dünne Litze löten (schnell, Kunststoff schmilzt).
4. Mit dem Multimeter prüfen: zwischen Litze A und B **kein** Durchgang.

**Einsetzen:**
1. Board aus, USB ab.
2. Streifen zwischen **Minuspol des Akkus** und die **Minus-Feder der Halterung** schieben.
3. Litze A → **VIN+** des INA219, Litze B → **VIN−** (oder Multimeter im mA-Bereich dazwischen).

Jetzt fließt der gesamte Akkustrom durch das Messgerät.

**Warum am Minuspol?** Der Minuspol liegt an der Feder, der Streifen lässt sich dort am leichtesten einschieben. Für den INA219 ist das in Ordnung, er misst den Strom in beide Richtungen.

> **Achtung:** Litzen und Kupfer dürfen nie das Gehäuse der Zelle berühren (der Becher ist Minus, das ist hier zwar dasselbe Potenzial, aber ein Abrutschen auf den Pluspol wäre ein Kurzschluss). Vorsichtig arbeiten.

**INA219 anschließen:** VCC an 3V3, GND an GND, SDA/SCL an **IO13/IO21** (gleicher Bus wie das OLED, Adresse 0x40).

**Messung ohne USB!** Mit USB versorgt die PMU das Board aus USB und lädt den Akku. Der gemessene Strom ist dann Ladestrom, nicht Verbrauch.

---

### Schritt 2.2 – Zustände messen

Jeden Zustand mindestens 30 s, Mittelwert ins [Messprotokoll](ANLEITUNG_C3.md#anhang-b--messprotokoll):

| Zustand | So herstellen |
|---|---|
| Bereit, WLAN verbunden, Display an | Firmware Phase 1 |
| Bereit, WLAN verbunden, Display aus | Taster 1 lang |
| Alarm | Nachricht senden |
| Light Sleep, Modem aus | Testcode 2.3 |

**Ladestrom beobachten:** Mit USB und Batterie-Trenner zeigt der INA219 einen **negativen** Strom, solange geladen wird. So lässt sich die Ladestrom-Einstellung prüfen.

---

### Schritt 2.3 – Light Sleep

Gleiches Prinzip wie in der [C3-Anleitung, Schritt 2.6](ANLEITUNG_C3.md#schritt-26--light-sleep), mit Taster 1 an **IO16**:

```cpp
#include <Arduino.h>
#include "esp_sleep.h"
#include "driver/gpio.h"
#include "board.h"

bool pmuInit();
void pmuModemPower(bool an);

void setup() {
  Serial.begin(115200);
  delay(1000);
  pmuInit();
  pmuModemPower(false);   // Modem ganz aus
  pinMode(PIN_TASTER1, INPUT_PULLUP);
  gpio_wakeup_enable((gpio_num_t)PIN_TASTER1, GPIO_INTR_LOW_LEVEL);
  esp_sleep_enable_gpio_wakeup();
  esp_sleep_enable_timer_wakeup(10ULL * 1000000);
}

void loop() {
  Serial.println("Schlafe ...");
  Serial.flush();
  esp_light_sleep_start();
  Serial.println("Wach");
  delay(2000);
}
```

> Beim ESP32-S3 mit USB-CDC trennt sich die serielle Verbindung im Schlaf. Das ist normal, der Monitor verbindet sich nach dem Aufwachen neu. Zum Messen ist das egal.

**Richtwert:** LilyGO gibt für das Board im **Deep Sleep** etwa **360 µA** an (Beispiel „MinimalDeepSleepExample“). Light Sleep liegt höher. Das ist deutlich mehr als ein nackter ESP32, weil PMU und Pegelwandler mitlaufen.

---

### Schritt 2.4 – Laufzeit abschätzen

Richtwerte, **mit eigenen Messungen ersetzen:**

| Verbraucher | Durchschnitt |
|---|---|
| Board in Light Sleep (ESP32, PMU, Pegelwandler) | ca. 0,5–1 mA |
| SIM7080G mit eDRX | ca. 1 mA |
| SX1278 getaktet | ca. 0,6 mA |
| **Summe** | **ca. 2–2,6 mA** |

```
Laufzeit = 3450 mAh × 0,8 / 2,5 mA ≈ 1100 h ≈ 46 Tage
```

Zum Vergleich: Die C3-Variante mit 1000-mAh-LiPo kommt rechnerisch auf etwa 17 Tage. Der größere Akku gleicht den höheren Grundverbrauch des Boards mehr als aus.

### ✅ Abschluss Phase 2

- [ ] Batterie-Trenner gebaut, kein Kurzschluss
- [ ] Alle Zustände gemessen und eingetragen
- [ ] Light Sleep funktioniert, Taster weckt
- [ ] Laufzeit berechnet

---

# Phase 3 – Mobilfunk und Server

**Ziel:** Nachrichten kommen ohne WLAN über LTE-M an.

Der große Vorteil dieser Variante: **Das Modem ist schon verdrahtet.** Kein Waveshare-Board, keine Kabel, kein Elko.

**Vorher klären:** Hat dein Anschluss eine öffentliche IPv4? → [C3-Anleitung, Entscheidung vor Phase 3, Frage 2](ANLEITUNG_C3.md#entscheidung-vor-phase-3).

---

### 3A – Server absichern

Identisch: [C3-Anleitung, Schritte 3.1 bis 3.5](ANLEITUNG_C3.md#3a--server-absichern) (Zertifikate, Benutzer, TLS, Router, Firewall).

---

### Schritt 3.6 – SIM und Antenne

1. SIM im 1NCE-Portal aktivieren (siehe [C3, Schritt 3.6](ANLEITUNG_C3.md#schritt-36--sim-aktivieren)).
2. **Board komplett aus:** USB ab, Seitenschalter OFF.
3. **LTE-Antenne** auf den passenden U.FL-Anschluss drücken. Die Beschriftung auf der Platine zeigt, welcher LTE und welcher GPS ist. Senkrecht von oben drücken, bis es hörbar einrastet.
4. **Nano-SIM** einlegen, Kontakte nach unten (Richtung auf der Platine beachten).
5. GNSS-Antenne nur bei Bedarf. GPS und Mobilfunk laufen nicht gleichzeitig.

**Warum vor dem Einschalten?** Der SIM7080G erkennt eine SIM nur beim Start. Eine später eingelegte SIM wird ignoriert.

**SIM-Spannung:** Der SIM7080G arbeitet laut Produkthinweisen mit **1,8-V-SIM-Karten**. Moderne IoT-SIMs wie die von 1NCE unterstützen das üblicherweise. Meldet `AT+CPIN?` einen Fehler, ist das eine mögliche Ursache. **Prüfen.**

---

### Schritt 3.7 – Modem einschalten

Zwei Dinge sind nötig, in dieser Reihenfolge:

1. **Strom:** Die PMU schaltet die Versorgung **DC3** ein (3,0 V).
2. **Einschalten:** Ein Impuls auf **GPIO41** (PWR) startet das Modem, wie das Drücken eines Einschaltknopfs.

```mermaid
sequenceDiagram
    participant E as ESP32-S3
    participant P as PMU AXP2101
    participant M as SIM7080G
    E->>P: DC3 auf 3,0 V, einschalten
    E->>M: GPIO41 LOW 100 ms
    E->>M: GPIO41 HIGH 1000 ms
    E->>M: GPIO41 LOW
    M-->>E: nach einigen Sekunden: antwortet auf AT
```

**Durchreiche-Code für AT-Befehle:**

```cpp
#include <Arduino.h>
#include "board.h"

bool pmuInit();
void pmuModemPower(bool an);
HardwareSerial modem(1);

void modemEinschalten() {
  pinMode(PIN_MODEM_PWR, OUTPUT);
  digitalWrite(PIN_MODEM_PWR, LOW);
  delay(100);
  digitalWrite(PIN_MODEM_PWR, HIGH);
  delay(1000);
  digitalWrite(PIN_MODEM_PWR, LOW);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  pmuInit();
  pmuModemPower(true);
  delay(200);
  modem.begin(115200, SERIAL_8N1, PIN_MODEM_RX, PIN_MODEM_TX);
  pinMode(PIN_MODEM_DTR, OUTPUT);
  digitalWrite(PIN_MODEM_DTR, LOW);   // LOW = Modem bleibt wach
  modemEinschalten();
  Serial.println("Modem gestartet, AT-Befehle eingeben:");
}

void loop() {
  while (Serial.available()) modem.write(Serial.read());
  while (modem.available()) Serial.write(modem.read());
}
```

Monitor mit Zeilenende CR+LF:

```bash
pio device monitor -e lilygo-t-sim7080g-s3 --eol CRLF --echo
```

> Die Einschaltsequenz entspricht den LilyGO-Beispielen. Antwortet das Modem nicht, die Sequenz mit dem Beispiel `ATDebug` aus dem LilyGO-Repository vergleichen.

**AT-Befehle:** Genau dieselbe Tabelle wie in der [C3-Anleitung, Schritt 3.8](ANLEITUNG_C3.md#schritt-38--at-befehle-von-hand-testen) (`AT`, `AT+CPIN?`, `AT+CNMP=38`, `AT+CMNB=1`, APN, `AT+CSQ`, `AT+CGATT?`, `AT+CNACT`).

**✅ Prüfen:** `+CGATT: 1` und eine IP bei `AT+CNACT?`.

---

### Schritt 3.8 – MQTT über LTE

Vorgehen wie in der [C3-Anleitung, Schritt 3.9](ANLEITUNG_C3.md#schritt-39--mqtt-über-lte), mit diesen Unterschieden:

| | C3-Variante | LilyGO |
|---|---|---|
| UART-Pins | 18 / 17 | **4 / 5** (`PIN_MODEM_RX/TX`) |
| PWRKEY | 16, Logik laut Waveshare | **41**, Sequenz siehe 3.7 |
| Modemstrom | direkt am Akku | **`pmuModemPower(true)`** vorher aufrufen |
| Vorlage | – | LilyGO-Beispiel **`ModemMqttPublishExample`** im LilyGO-Repository |

**Tipp:** Das LilyGO-Beispiel zuerst unverändert mit eigenem Broker ausprobieren. Läuft es, den MQTT-Teil in `firmware/src/lte.cpp` übernehmen.

---

### Schritt 3.9 – Modem schlafen lassen, ESP per RI wecken

Hier ist die LilyGO-Variante im Vorteil: **RI** und **DTR** sind schon mit dem ESP32 verbunden.

| Signal | Richtung | Bedeutung |
|---|---|---|
| **DTR** (GPIO42) | ESP → Modem | HIGH = Modem darf schlafen (nach `AT+CSCLK=1`), LOW = Modem wach halten |
| **RI** (GPIO3) | Modem → ESP | geht kurz auf LOW, wenn das Modem etwas meldet, z. B. neue Daten |

**Ablauf:**

```mermaid
sequenceDiagram
    participant E as ESP32-S3
    participant M as SIM7080G
    participant N as Netz / Broker
    E->>M: AT+CEDRXS=1,4,"0010" (eDRX 20,48 s)
    E->>M: AT+CSCLK=1, dann DTR HIGH
    Note over E: Light Sleep, Weckquelle RI (GPIO3, LOW)
    Note over M: schläft zwischen den eDRX-Fenstern
    N->>M: neue MQTT-Nachricht
    M->>E: RI → LOW
    Note over E: wacht auf
    E->>M: DTR LOW (Modem wecken)
    E->>M: Daten abholen
    E->>E: Alarm
```

**Weckquelle einrichten:**

```cpp
gpio_wakeup_enable((gpio_num_t)PIN_MODEM_RI, GPIO_INTR_LOW_LEVEL);
gpio_wakeup_enable((gpio_num_t)PIN_TASTER1, GPIO_INTR_LOW_LEVEL);
esp_sleep_enable_gpio_wakeup();
esp_light_sleep_start();
```

> **Prüfen:** Ob und wann das RI-Signal bei eingehenden Daten ausgelöst wird, legt die Modem-Konfiguration fest (z. B. `AT+CFGRI` im AT-Handbuch des SIM7080G). Das LilyGO-Beispiel `MinimalModemSleepMode` zeigt den Schlafmodus des Modems. Erst mit diesen beiden Quellen fest einbauen.

**✅ Prüfen:**
1. Nachricht senden, während ESP und Modem schlafen → Alarm innerhalb von ca. 25 s.
2. Strom in diesem Zustand messen und eintragen.

---

### 3C – Website

Identisch: [C3-Anleitung, Schritte 3.11 und 3.12](ANLEITUNG_C3.md#3c--website).

### ✅ Abschluss Phase 3

- [ ] Modem startet, SIM erkannt, im Netz
- [ ] Nachricht über LTE (WLAN aus) kommt an
- [ ] Quittung auf der Website
- [ ] ESP und Modem schlafen, RI weckt bei neuer Nachricht
- [ ] Strom im Schlaf gemessen

---

# Phase 4 – 433-MHz-Funk

**Ziel und Grundlagen:** wie in der [C3-Anleitung, Phase 4](ANLEITUNG_C3.md#phase-4--433-mhz-funk). Sendeleistung (Schritt 4.2), Präambel (4.3), Sender (4.4, 4.7) und Reichweitentest (4.8) sind identisch.

### Schritt 4.L – SX1278 am LilyGO

| SX1278 | LilyGO |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SCK | IO12 |
| MOSI | IO11 |
| MISO | IO10 |
| NSS | IO9 |
| RST | IO14 |
| DIO0 | IO47 |
| DIO1 | IO48 |

**Antenne zuerst anschrauben.** Pins vorher gegen die Pinout-Grafik prüfen (siehe [L.4](#l4-freie-pins-und-unsere-belegung)).

**Code:** Der ESP32-S3 erlaubt SPI auf beliebigen Pins. Deshalb den SPI-Bus vor RadioLib mit den eigenen Pins starten:

```cpp
#include <SPI.h>
#include <RadioLib.h>
#include "board.h"

SX1278 radio = new Module(PIN_LORA_NSS, PIN_LORA_DIO0, PIN_LORA_RST, PIN_LORA_DIO1);

void funkInit() {
  SPI.begin(PIN_LORA_SCK, PIN_LORA_MISO, PIN_LORA_MOSI, PIN_LORA_NSS);
  int st = radio.begin(434.0, 125.0, 9, 5, 0x12, 9, 520);
  Serial.printf("SX1278: %s (%d)\n", st == RADIOLIB_ERR_NONE ? "ok" : "Fehler", st);
}
```

Die Einstellungen in `radio.begin` müssen **exakt** denen des Senders entsprechen ([C3, Schritt 4.5](ANLEITUNG_C3.md#schritt-45--gemeinsame-funkeinstellungen)). Getakteter Empfang wie in [C3, Schritt 4.6](ANLEITUNG_C3.md#schritt-46--empfang-im-pager-getaktet).

**✅ Prüfen:** `SX1278: ok`, danach die Tests aus dem [C3-Abschluss Phase 4](ANLEITUNG_C3.md#-abschluss-phase-4).

---

# Phase 5 – Gehäuse und Feinschliff

**Ziel:** Tragbares Gerät, eine Woche Alltag ohne Absturz.

### Schritt 5.1 – Maße

Laut Hersteller ist das Board ca. **11 × 3,2 × 2 cm** groß, der 18650-Akku sitzt in der Halterung darunter. Damit ist der Pager eher länglich, etwa so groß wie eine kleine Taschenlampe. Dazu kommen:

| Teil | Platzbedarf |
|---|---|
| Lochrasterplatine mit Motor-Treiber, LED, Tastern | ca. 3 × 4 cm |
| OLED | 2,7 × 2,8 cm, Sichtfenster ca. 2,2 × 1,1 cm |
| Motor | Ø 10 mm, 3 mm hoch |
| SX1278 | ca. 1,6 × 1,6 cm, plus Antenne |
| LTE-Antenne (flexibel) | flach, ca. 4–5 cm lang |

### Schritt 5.2 – Kleine Zusatzplatine statt Steckbrett

Motor-Treiber, LED-Widerstand und Taster passen auf ein Stück Lochraster. Verbindung zum Board über eine Buchsenleiste, die auf die Stiftleiste gesteckt wird. So bleibt das Board austauschbar.

### Schritt 5.3 – Gehäuse

| Anforderung | Umsetzung |
|---|---|
| USB-C erreichbar | Öffnung an der Stirnseite |
| Seitenschalter erreichbar | Schlitz oder Hebelverlängerung |
| PWR-, BOOT-, RST-Taste | kleine Löcher für eine Büroklammer genügen |
| Akku wechselbar | Deckel über dem 18650-Halter |
| LTE-Antenne | an der Gehäusewand, **nicht** über dem Akku, kein Metall in der Nähe |
| Motor spürbar | fest verklebt, möglichst an der Außenwand |
| Micro-USB | muss nicht erreichbar sein |

3D-Druck aus PETG.

### Schritt 5.4 – Langzeittest

Wie in der [C3-Anleitung, Schritt 5.3](ANLEITUNG_C3.md#schritt-53--langzeittest).

### ✅ Abschluss Phase 5

- [ ] Alles im Gehäuse, alle Bedienelemente erreichbar
- [ ] Akku wechselbar, Laden über USB-C funktioniert
- [ ] Eine Woche ohne Absturz
- [ ] Laufzeit wie berechnet (± 30 %)

---

# Anhang – Fehlersuche LilyGO

Allgemeine Fehlersuche: [C3-Anleitung, Anhang A](ANLEITUNG_C3.md#anhang-a--fehlersuche). Zusätzlich für das LilyGO:

| Symptom | Ursache | Lösung |
|---|---|---|
| Board startet nicht vom Akku | Seitenschalter OFF | Schalter ON, PWR 2 s halten |
| Board geht nach 6 s aus | PWR-Taste zu lange gehalten | PWR kurz drücken |
| Lade-LED blinkt, Akku lädt nicht | TS-Pin-Messung aktiv | `disableTSPinMeasure()` in `pmuInit()` (ist im Repository drin) |
| `PMU FEHLER` | falsche Pins, falsche Board-Version | Pins 15/7 prüfen; „Standard“-Version hat keine AXP2101 |
| Kein serieller Port | Ladekabel, CDC-Einstellung | Datenkabel; `ARDUINO_USB_CDC_ON_BOOT=1` |
| Upload schlägt fehl | Bootmodus | BOOT halten, RST drücken, BOOT loslassen |
| Board reagiert nach falscher PMU-Einstellung gar nicht mehr | DC1 oder BLDO1 abgeschaltet | USB einstecken, BOOT halten, PWR halten → Download-Modus, korrigierte Firmware aufspielen |
| Modem antwortet nicht | DC3 aus, PWR-Sequenz | `pmuModemPower(true)` vor der Sequenz, Sequenz aus 3.7 |
| `+CPIN: NOT INSERTED` | SIM nach dem Start eingelegt, falsch herum | Board ganz aus, SIM richtig einlegen, neu starten |
| `+CSQ: 99,99` | Antenne an GPS- statt LTE-Buchse | Beschriftung prüfen, umstecken |
| PSRAM zeigt 0 Bytes | falsche Board-Version oder Einstellung | `memory_type = qio_opi`; Version prüfen |
| OLED wird nicht gefunden, PMU schon | Display hängt am anderen Bus | OLED an 13/21, nicht an 15/7 |
