# Bauanleitung ESP32-Pager – Variante „Einzelbauteile“ (ESP32-C3)

> **Variante:** Phase 1–2 auf einem ESP32-C3-DevKitM-1, ab Phase 3 ESP32-S3 + Waveshare-SIM7080G-Board, Stromversorgung mit LiPo, TP4056 und LDO selbst gebaut.
> Die andere Variante mit fertigem LilyGO-Board steht in [ANLEITUNG_LILYGO.md](ANLEITUNG_LILYGO.md). Welche passt, erklärt [ANLEITUNG.md](ANLEITUNG.md).

Diese Anleitung führt Schritt für Schritt vom leeren Tisch bis zum fertigen Pager. Jede Phase hat dieselbe Gliederung:

| Abschnitt | Inhalt |
|---|---|
| **Ziel** | Was am Ende der Phase funktioniert |
| **Material** | Bauteile aus der [Einkaufsliste](Pager_Einkaufsliste.xlsx), Blatt „Variante C3“ |
| **Schritte** | Was zu tun ist, jeweils mit **Warum?** |
| **✅ Prüfen** | Woran man erkennt, dass der Schritt geklappt hat |
| **Typische Fehler** | Was meistens schiefgeht |

Den technischen Hintergrund (Systemaufbau, Strombudget, Funkrecht) erklärt das [Wiki](wiki/Home.md). Diese Anleitung verweist dorthin, statt alles zu wiederholen.

> **Stand:** Phase 1 ist als Code im Repository vorhanden, aber noch nicht auf echter Hardware getestet. Ab Phase 3 hängen einige Details von der Hardware-Entscheidung ab (siehe [Entscheidung vor Phase 3](#entscheidung-vor-phase-3)). Wo etwas noch geprüft werden muss, steht es dabei.

---

## Inhalt

- [Teil 0 – Vorbereitung](#teil-0--vorbereitung)
  - [0.1 Werkzeug](#01-werkzeug)
  - [0.2 Sicherheit](#02-sicherheit)
  - [0.3 Software auf dem PC](#03-software-auf-dem-pc)
  - [0.4 Grundlagen: Steckbrett, Bauteile erkennen](#04-grundlagen-steckbrett-bauteile-erkennen)
- [Phase 1 – Steckbrett mit WLAN](#phase-1--steckbrett-mit-wlan)
- [Phase 2 – Akku und Messung](#phase-2--akku-und-messung)
- [Entscheidung vor Phase 3](#entscheidung-vor-phase-3)
- [Phase 3 – Mobilfunk und Server](#phase-3--mobilfunk-und-server)
- [Phase 4 – 433-MHz-Funk](#phase-4--433-mhz-funk)
- [Phase 5 – Gehäuse und Feinschliff](#phase-5--gehäuse-und-feinschliff)
- [Anhang A – Fehlersuche](#anhang-a--fehlersuche)
- [Anhang B – Messprotokoll](#anhang-b--messprotokoll)
- [Anhang C – Gesamtcheckliste](#anhang-c--gesamtcheckliste)

```mermaid
flowchart LR
    V[Teil 0<br/>Vorbereitung] --> P1[Phase 1<br/>Steckbrett + WLAN]
    P1 --> P2[Phase 2<br/>Akku + Messung]
    P2 --> E{Entscheidung<br/>Hardware}
    E --> P3[Phase 3<br/>Mobilfunk + Server]
    P3 --> P4[Phase 4<br/>433-MHz-Funk]
    P4 --> P5[Phase 5<br/>Gehäuse]
```

---

# Teil 0 – Vorbereitung

## 0.1 Werkzeug

| Werkzeug | Wofür | Pflicht? |
|---|---|---|
| Multimeter | Spannung, Durchgang, Strom messen | **ja** |
| PC mit USB-Anschluss | Programmieren | **ja** |
| USB-Kabel (Daten, nicht nur Laden) | ESP32 anschließen | **ja** |
| Seitenschneider, Abisolierzange | Drähte kürzen | ja |
| Lötkolben (temperaturgeregelt), Lötzinn bleifrei, Entlötlitze | Stiftleisten anlöten, ab Phase 5 alles | ab Phase 1 meist nötig |
| Pinzette, Lupe | kleine Teile, Lötstellen prüfen | empfohlen |
| Feuerfeste Unterlage, Lipo-Safe-Tasche | Akku laden | ab Phase 2 |

> Viele Module (OLED, INA219, SX1278, Ladeplatine) kommen mit **losen Stiftleisten**. Die müssen vor Phase 1 angelötet werden, sonst gibt es keinen sicheren Kontakt im Steckbrett.

## 0.2 Sicherheit

**Strom:** Alles in diesem Projekt läuft mit 3,3–5 V. Das ist ungefährlich für dich, aber Kurzschlüsse zerstören Bauteile. Deshalb:
- Vor jeder Änderung an der Schaltung **USB abziehen** bzw. Akku abklemmen.
- Bevor du zum ersten Mal Strom anlegst: Mit dem Multimeter im **Durchgangsmodus** zwischen 3V3 und GND messen. Piept es, liegt ein Kurzschluss vor.

**LiPo-Akku:** Ein beschädigter oder kurzgeschlossener LiPo kann brennen.
- Nie kurzschließen, nie durchstechen, nie knicken.
- Aufgeblähte Akkus sofort aussortieren (Wertstoffhof).
- Laden nur auf nicht brennbarer Unterlage und nicht unbeaufsichtigt.
- Kabel einzeln abisolieren, nie Plus und Minus gleichzeitig mit der Zange anfassen.

**Funk (Phase 4):** Nur im erlaubten Bereich senden (siehe [Wiki: Rechtliches](wiki/Rechtliches.md)). Das SX1278 nie ohne Antenne senden lassen.

**Elektrostatik:** Vor dem Anfassen der Platinen kurz einen Heizkörper oder ein geerdetes Metallteil berühren.

## 0.3 Software auf dem PC

1. **Visual Studio Code** installieren: <https://code.visualstudio.com>
2. In VS Code links auf *Erweiterungen* → **PlatformIO IDE** suchen und installieren. Danach VS Code neu starten.
3. **Git** installieren (falls nicht vorhanden): <https://git-scm.com>
4. Repository klonen:
   ```bash
   git clone https://github.com/ARB-Tester-DP-1/pager.git
   ```
5. In VS Code: *Datei → Ordner öffnen* → den Ordner `pager/firmware` wählen. PlatformIO erkennt die `platformio.ini` und lädt beim ersten Bauen die ESP32-Werkzeuge herunter (dauert einige Minuten).
   Die `platformio.ini` enthält zwei Umgebungen. Für diese Variante gilt **`esp32-c3`** (Standard). Unten in der blauen Leiste lässt sich die Umgebung umschalten. Die Pinbelegung steht in `firmware/include/board.h`.
6. Zugangsdaten anlegen: `firmware/include/secrets.example.h` kopieren nach `firmware/include/secrets.h`.

**Warum `secrets.h`?** Passwörter gehören nicht ins öffentliche Repository. `secrets.h` steht in der `.gitignore` und wird nie hochgeladen.

**USB-Treiber:** Das ESP32-C3-DevKitM-1 hat einen USB-Seriell-Wandler (Silicon Labs CP210x). Windows und macOS bringen den Treiber meist mit. Erscheint nach dem Einstecken kein neuer COM-Port (Windows: Geräte-Manager → *Anschlüsse*), den **CP210x-Treiber** von Silicon Labs installieren.

**Die wichtigsten PlatformIO-Befehle** (unten in der blauen Leiste oder im Terminal):

| Befehl | Symbol | Wirkung |
|---|---|---|
| `pio run` | ✓ | Kompilieren |
| `pio run -t upload` | → | Kompilieren und auf den ESP32 laden |
| `pio device monitor` | 🔌 | Seriellen Monitor öffnen (Ausgaben des ESP32 lesen) |

## 0.4 Grundlagen: Steckbrett, Bauteile erkennen

### Das Steckbrett

![Steckbrett innen](bilder/00_steckbrett.svg)

- **Spalten** a–e sind je 5 Löcher, die innen verbunden sind. Dasselbe gilt für f–j.
- Die **Mittelrinne** trennt oben und unten.
- Die **Längsschienen** (+ rot / − blau) laufen an den Rändern entlang. Bei manchen Brettern sind sie in der Mitte unterbrochen. **Mit dem Multimeter prüfen**, bevor du dich darauf verlässt.

**Kabelfarben** (Empfehlung, hilft enorm bei der Fehlersuche):

| Farbe | Verwendung |
|---|---|
| Rot | +3,3 V |
| Schwarz oder Blau | GND |
| Blau | SDA |
| Gelb | SCL |
| Grün, Weiß, andere | Signale |

### Widerstände erkennen

Die Metallschicht-Widerstände (1 %) haben **5 Farbringe**. Der etwas abgesetzte braune Ring (1 %) zeigt nach rechts.

| Wert | Ring 1 | Ring 2 | Ring 3 | Ring 4 (Multiplikator) | Ring 5 |
|---|---|---|---|---|---|
| 220 Ω | rot | rot | schwarz | schwarz | braun |
| 1 kΩ | braun | schwarz | schwarz | braun | braun |
| 100 kΩ | braun | schwarz | schwarz | orange | braun |

Im Zweifel: **Multimeter auf Ω** und messen. Das ist sicherer als Farben lesen.

### Polung: LED, Diode, Transistor

| Bauteil | Erkennen | Falsch herum … |
|---|---|---|
| **LED** | Langes Bein = Anode (+). Am Gehäuse ist die Seite der Kathode (−) abgeflacht. | leuchtet nicht, geht aber meist nicht kaputt |
| **Diode 1N4148** | Der **Ring** auf dem Glaskörper markiert die Kathode. | schließt beim Motor 3,3 V kurz! |
| **BC337** | Flache Seite zu dir, Beine nach unten: meist **C – B – E** (siehe Bild unten). **Datenblatt des Herstellers prüfen.** | Motor läuft nicht oder dauernd |
| **Elko** | Der Streifen mit „−“ markiert Minus, das lange Bein ist Plus. | kann platzen |

---

# Phase 1 – Steckbrett mit WLAN

**Ziel:** Der Pager empfängt eine Nachricht über WLAN, vibriert, blinkt, zeigt den Text und schickt beim Druck auf Taster 1 eine Quittung zurück.

**Material:**

| Anzahl | Teil |
|---|---|
| 1 | ESP32-C3-DevKitM-1 |
| 1 | OLED 0,96" SSD1306, I2C |
| 1 | Vibrationsmotor 3 V |
| 1 | Transistor BC337-25 |
| 1 | Diode 1N4148 |
| 1 | Widerstand 1 kΩ |
| 1 | LED rot 5 mm |
| 1 | Widerstand 220 Ω |
| 2 | Taster 6 × 6 mm |
| 1 | Piezo-Schallwandler 4 kHz (passiv) |
| 1 | Widerstand 100 Ω |
| 1 | Steckbrett, Jumper-Kabel, USB-Kabel |
| 1 | Raspberry Pi 4 (für den Broker) |

**Gesamtschaltung dieser Phase:**

![Verdrahtung Phase 1](bilder/01_verdrahtung_phase1.svg)

Wir bauen sie **Stück für Stück** auf und testen jedes Stück einzeln. So weißt du bei einem Fehler immer, welcher Teil schuld ist.

---

### Schritt 1.1 – Board aufstecken und Stromschienen anlegen

1. ESP32-C3 so auf das Steckbrett stecken, dass es **über der Mittelrinne** sitzt. Die beiden Pinreihen liegen dann links und rechts der Rinne.
2. Ein rotes Kabel von **3V3** zur **+ Schiene**.
3. Ein schwarzes Kabel von **GND** zur **− Schiene**.

**Warum?** Über der Mittelrinne sind gegenüberliegende Pins nicht verbunden. Die Schienen verteilen Strom und Masse an alle Module.

> Ist das Board so breit, dass auf einer Seite keine freie Lochreihe bleibt, zwei Steckbretter nebeneinander stecken (sie lassen sich seitlich verbinden).

**✅ Prüfen:** USB **noch nicht** einstecken. Multimeter auf Durchgang, zwischen + und − Schiene messen: **kein** Piepen.

---

### Schritt 1.2 – Erster Upload: „Hallo“

Bevor irgendein Bauteil dazukommt, prüfen wir, ob PC, Kabel und Board zusammenspielen.

1. In VS Code eine Kopie von `src/main.cpp` sichern (z. B. als `main.cpp.bak` außerhalb von `src/`) und `main.cpp` vorübergehend durch diesen Testcode ersetzen:

   ```cpp
   #include <Arduino.h>

   void setup() {
     Serial.begin(115200);
   }

   void loop() {
     Serial.println("Hallo vom ESP32-C3");
     delay(1000);
   }
   ```

   Die anderen Dateien in `src/` (`display.cpp`, `lte.cpp` …) stören dabei nicht.

2. Board per USB anstecken, **Upload** (→) drücken.
3. **Seriellen Monitor** (🔌) öffnen.

**✅ Prüfen:** Jede Sekunde erscheint `Hallo vom ESP32-C3`.

**Typische Fehler:**

| Problem | Lösung |
|---|---|
| `No serial port found` | Anderes USB-Kabel (viele sind reine Ladekabel). Treiber prüfen (0.3). |
| Upload bricht ab mit `Failed to connect` | Taste **BOOT** gedrückt halten, kurz **RST** drücken, BOOT loslassen, erneut hochladen. |
| Nur Zeichensalat im Monitor | `monitor_speed = 115200` in `platformio.ini` prüfen. |

---

### Schritt 1.3 – LED

![LED, Taster, Teiler](bilder/03_led_taster_teiler.svg)

1. **220-Ω-Widerstand** von **GPIO7** in eine freie Spalte.
2. **LED:** langes Bein (Anode) in dieselbe Spalte wie das andere Ende des Widerstands, kurzes Bein (Kathode) in eine neue Spalte.
3. Von dieser Spalte ein Kabel zur **− Schiene**.

**Warum der Widerstand?** Ohne ihn würde die LED so viel Strom ziehen, wie der Pin hergibt. Das zerstört LED oder Pin. Mit 220 Ω fließen etwa 6 mA.

**Testcode:**

```cpp
#include <Arduino.h>
constexpr int PIN_LED = 7;

void setup() {
  pinMode(PIN_LED, OUTPUT);
}

void loop() {
  digitalWrite(PIN_LED, HIGH);
  delay(500);
  digitalWrite(PIN_LED, LOW);
  delay(500);
}
```

**✅ Prüfen:** LED blinkt im Sekundentakt.

**Typische Fehler:** LED falsch herum (umdrehen), Widerstand und LED nicht in derselben Spalte, Kabel in der falschen Board-Seite.

---

### Schritt 1.4 – Taster

1. Taster **über die Mittelrinne** stecken (dann passen die Beinabstände am besten).
2. Ein Bein mit **GPIO1** verbinden, das **diagonal gegenüberliegende** Bein mit der **− Schiene**.
3. Den zweiten Taster genauso an **GPIO3**.

**Warum diagonal?** Der 6 × 6-Taster hat 4 Beine, von denen je zwei innen fest verbunden sind. Diagonal gegenüberliegende Beine gehören sicher zu verschiedenen Seiten des Schalters.

**Warum kein Widerstand?** Der ESP32 hat eingebaute **Pull-up-Widerstände**. Mit `INPUT_PULLUP` liegt der Pin im Ruhezustand auf HIGH, beim Drücken zieht der Taster ihn auf LOW.

**Warum nicht GPIO2?** GPIO2, 8 und 9 sind beim C3 **Strapping-Pins**. Ihr Pegel beim Einschalten entscheidet, wie der Chip startet. Ein dort angeschlossener Taster könnte den Start stören.

**Testcode:**

```cpp
#include <Arduino.h>
constexpr int PIN_T1 = 1, PIN_T2 = 3;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_T1, INPUT_PULLUP);
  pinMode(PIN_T2, INPUT_PULLUP);
}

void loop() {
  Serial.printf("T1=%d  T2=%d\n", digitalRead(PIN_T1), digitalRead(PIN_T2));
  delay(200);
}
```

**✅ Prüfen:** Im Monitor steht `T1=1 T2=1`. Beim Drücken wird der jeweilige Wert `0`.

**Typische Fehler:** Wert ist immer 0 → Taster um 90° gedreht, die verbundenen Beine liegen auf derselben Seite. Taster drehen.

> **Entprellen:** Ein mechanischer Taster „prellt“ beim Drücken, das heißt er schaltet für einige Millisekunden mehrfach hin und her. Die fertige Firmware wartet deshalb 30 ms, bis der Zustand stabil ist, und reagiert nur auf den Übergang „losgelassen → gedrückt“. So wird pro Druck genau einmal quittiert.

---

### Schritt 1.5 – OLED-Display

1. Display mit **vier Kabeln** anschließen:

   | OLED | ESP32 |
   |---|---|
   | VCC | + Schiene (3,3 V) |
   | GND | − Schiene |
   | SDA | GPIO4 |
   | SCL | GPIO5 |

   > **Achtung:** Bei manchen Displays ist die Reihenfolge **GND, VCC, SCL, SDA**. Immer die Beschriftung auf der Platine lesen.

**Warum I2C?** Über nur zwei Leitungen können mehrere Bausteine angeschlossen werden. Jeder hat eine eigene **Adresse**: das OLED 0x3C, später der INA219 0x40.

**Testcode 1: I2C-Scanner** (findet alle angeschlossenen Bausteine):

```cpp
#include <Arduino.h>
#include <Wire.h>

void setup() {
  Serial.begin(115200);
  Wire.begin(4, 5);  // SDA, SCL
}

void loop() {
  Serial.println("Suche ...");
  for (uint8_t adr = 1; adr < 127; adr++) {
    Wire.beginTransmission(adr);
    if (Wire.endTransmission() == 0) Serial.printf("Gefunden: 0x%02X\n", adr);
  }
  delay(3000);
}
```

**✅ Prüfen:** Ausgabe `Gefunden: 0x3C` (oder `0x3D`). Bei 0x3D in `display.cpp` die Adresse ändern.

**Testcode 2: Text** – dafür die echte `main.cpp` aus dem Repository wiederherstellen (Schritt 1.8) oder kurz testen:

```cpp
#include <Arduino.h>
void displayInit(int sda, int scl);
void displayText(const char* text);

void setup() {
  displayInit(4, 5);
  displayText("Hallo Pager! Umlaute: äöü ÄÖÜ ß und ein langer Satz mit Umbruch.");
}
void loop() {}
```

**✅ Prüfen:** Der Text steht auf dem Display, Umlaute sind richtig, lange Sätze werden an Leerzeichen umgebrochen.

**Typische Fehler:** Nichts gefunden → SDA/SCL vertauscht, VCC/GND vertauscht, Stiftleiste nicht verlötet.

---

### Schritt 1.6 – Motor-Treiber

![Motor-Treiber](bilder/02_motor_treiber.svg)

Das ist der anspruchsvollste Teil von Phase 1. Langsam und genau arbeiten.

1. **BC337** ins Steckbrett, flache Seite zu dir. Jedes Bein in eine eigene Spalte. Von links: **C, B, E** (vorher im Datenblatt bestätigen).
2. **E** (rechts) mit der **− Schiene** verbinden.
3. **1-kΩ-Widerstand** von **GPIO6** zur Spalte von **B** (Mitte).
4. **Motor:** rotes Kabel (+) an die **+ Schiene**, schwarzes Kabel (−) in die Spalte von **C** (links).
5. **Diode 1N4148** parallel zum Motor: **Ring (Kathode) an + Schiene**, anderes Ende in die Spalte von **C**.

**Warum ein Transistor?** Der Motor braucht etwa 85 mA. Ein ESP32-Pin verträgt dauerhaft nur etwa 20 mA. Der Transistor ist ein Schalter: Ein kleiner Strom an der Basis (≈ 2,6 mA) schaltet den großen Motorstrom.

**Warum die Diode?** Der Motor enthält eine Spule. Beim Ausschalten will der Strom in der Spule weiterfließen und erzeugt eine kurze, hohe Spannungsspitze. Die Diode leitet sie um den Motor herum ab, statt dass sie den Transistor trifft.

**Warum die Diode „falsch herum“?** Im Normalbetrieb soll durch sie **kein** Strom fließen. Darum liegt sie in Sperrrichtung: Kathode an Plus. Nur die Gegenspannung der Spule lässt sie leiten.

**Testcode:**

```cpp
#include <Arduino.h>
constexpr int PIN_MOTOR = 6;

void setup() {
  pinMode(PIN_MOTOR, OUTPUT);
}

void loop() {
  digitalWrite(PIN_MOTOR, HIGH);
  delay(300);
  digitalWrite(PIN_MOTOR, LOW);
  delay(1700);
}
```

**✅ Prüfen:** Alle 2 s ein kurzes Brummen. Der Transistor wird nicht spürbar warm.

**Typische Fehler:**

| Problem | Ursache |
|---|---|
| Motor läuft dauernd | C und E vertauscht oder Basis direkt an 3,3 V |
| Motor läuft nie | Transistor falsch herum, Widerstand nicht an B, Motor-Minus nicht an C |
| ESP32 startet neu, sobald der Motor anläuft | Diode fehlt oder falsch herum, schwaches USB-Kabel |
| Diode wird heiß | **Sofort ausstecken!** Diode ist falsch herum und schließt 3,3 V kurz. |

---

### Schritt 1.6b – Piepser

**Warum?** Ein Melder muss man auch hören, wenn er in der Jacke steckt. Der Piepser ergänzt Vibration und LED.

1. Den Piezo-Schallwandler ins Steckbrett stecken. Er hat zwei Beine im Abstand von 7,6 mm; die Polung ist auf dem Gehäuse markiert (+).
2. **GPIO10** → **100 Ω** → Piezo **+**.
3. Piezo **−** → **GND**-Schiene.
4. Testsketch (einmalig hochladen):

   ```cpp
   #include <Arduino.h>

   void setup() {
     ledcSetup(0, 4000, 8);
     ledcAttachPin(10, 0);
   }
   void loop() {
     // Tonfolge „Einsatz“: aufsteigend, zweimal, dann Pause
     const unsigned toene[] = {2100, 2400, 2700, 2100, 2400, 2700, 2700};
     for (unsigned hz : toene) { ledcWriteTone(0, hz); delay(300); }
     ledcWriteTone(0, 0); delay(900);
   }
   ```

5. Es sollte eine aufsteigende Tonfolge zu hören sein. Danach wieder die Pager-Firmware hochladen.

| Problem | Ursache |
|---|---|
| kein Ton | falscher Pin, Piezo nicht an GND, aktiver statt passiver Summer (ein aktiver piept nur bei Dauerstrom und nur in seiner eigenen Tonhöhe) |
| sehr leise | Gehäuse des Wandlers abgedeckt; die Töne (2,1–2,7 kHz) liegen unter der lautesten Frequenz von ca. 4 kHz, zum Vergleich einmal `ledcWriteTone(0, 4000)` probieren |

---

### Schritt 1.7 – MQTT-Broker auf dem Raspberry Pi

Jetzt kommt die Gegenseite: der Broker, über den Nachrichten zum Pager gelangen. In Phase 1 läuft er **ohne Verschlüsselung und nur im Heimnetz**. TLS kommt in Phase 3.

**Was ist MQTT?** Ein Nachrichtensystem nach dem Prinzip „Briefkasten“: Geräte **abonnieren** ein Thema (z. B. `pager/p01/alarm`). Wer auf dieses Thema etwas **veröffentlicht**, erreicht alle Abonnenten. Der **Broker** (Mosquitto) verteilt die Nachrichten.

1. Am Pi anmelden (Tastatur/Bildschirm oder per SSH) und installieren:
   ```bash
   sudo apt update
   sudo apt install -y mosquitto mosquitto-clients
   ```
2. Mosquitto ab Version 2 nimmt ohne Konfiguration nur Verbindungen vom Pi selbst an. Für den Test im Heimnetz eine Datei anlegen:
   ```bash
   sudo nano /etc/mosquitto/conf.d/phase1.conf
   ```
   Inhalt:
   ```conf
   # NUR für Phase 1 im Heimnetz! In Phase 3 löschen.
   listener 1883
   allow_anonymous true
   # Meldungen sofort auf die SD-Karte schreiben (übersteht Stromausfall)
   autosave_on_changes true
   autosave_interval 1
   ```
   Speichern mit `Strg+O`, `Enter`, `Strg+X`.
3. Neu starten und Status prüfen:
   ```bash
   sudo systemctl restart mosquitto
   systemctl status mosquitto
   ```
4. IP-Adresse des Pi notieren:
   ```bash
   hostname -I
   ```

**✅ Prüfen:** Zwei Terminals am Pi öffnen.
- Terminal 1: `mosquitto_sub -h localhost -t 'test/#' -v`
- Terminal 2: `mosquitto_pub -h localhost -t test/hallo -m 'Hallo'`
- In Terminal 1 erscheint `test/hallo Hallo`.

> **Sicherheit:** `allow_anonymous true` lässt jeden im Heimnetz senden. Für Phase 1 vertretbar, **in Phase 3 wird die Datei gelöscht**. Den Port 1883 **nie** am Router freigeben.

---

### Schritt 1.8 – Pager-Firmware Phase 1

1. Die gesicherte Original-`main.cpp` wiederherstellen (bzw. aus dem Repository holen: im Terminal von VS Code, das im Ordner `firmware` steht, `git checkout src/main.cpp`). Die Pins nimmt sie aus `include/board.h`, Abschnitt `ESP32-C3-DevKitM-1`.
2. In `firmware/include/secrets.h` eintragen:
   ```cpp
   #define WIFI_SSID      "dein-wlan"
   #define WIFI_PASSWORD  "dein-passwort"
   #define MQTT_HOST      "192.168.178.50"   // IP aus Schritt 1.7
   #define MQTT_PORT      1883
   #define MQTT_USER      "p01"              // in Phase 1 egal
   #define MQTT_PASSWORD  ""                 // in Phase 1 egal
   #define PAGER_ID       "p01"
   ```
   > Der ESP32-C3 kann nur **2,4-GHz-WLAN**. Ein reines 5-GHz-Netz findet er nicht.
3. Hochladen und Monitor öffnen.

**Was die Firmware tut:**

```mermaid
sequenceDiagram
    participant Pi as Raspberry Pi (Mosquitto)
    participant P as Pager
    P->>Pi: verbinden, abonniert pager/p01/alarm
    Pi->>P: Nachricht mit msg_id t1 und Text
    P->>P: msg_id schon bekannt? → nein
    P->>P: Display zeigt Text, Motor + LED blinken
    Note over P: Benutzer drückt Taster 1
    P->>P: Alarm aus
    P->>Pi: Quittung auf pager/p01/ack
```

**✅ Prüfen:**
1. Im Monitor: `MQTT verbinden ... ok`.
2. Am Pi in Terminal 1 die Quittungen mitlesen:
   ```bash
   mosquitto_sub -h localhost -t 'pager/+/ack' -v
   ```
3. In Terminal 2 eine Nachricht senden:
   ```bash
   mosquitto_pub -h localhost -t pager/p01/alarm -q 1 \
     -m '{"msg_id":"t1","prio":"hoch","text":"Hallo Pager, das ist ein Test mit Umlauten: äöü"}'
   ```
4. Pager vibriert und blinkt, Display zeigt den Text.
5. Taster 1 drücken → Alarm aus, in Terminal 1 erscheint die Quittung.
6. **Dieselbe** Nachricht (gleiche `msg_id`) noch einmal senden → **kein** zweiter Alarm.
7. Taster 1 **lang** (1 s) schaltet das Display aus und wieder ein. Taster 2 kurz blättert bei langen Meldungen zur nächsten Seite.
8. Pager ausstecken, eine Nachricht mit `msg_id` `t2` senden, Pager wieder einstecken → die Nachricht kommt nach dem Verbinden an (persistente Sitzung).

> **Monitor mitlaufen lassen:** Beim ersten echten Alarm den seriellen Monitor offen lassen und die Ausgabe aufheben (kopieren und in eine Textdatei speichern). Damit lässt sich ein Fehler später viel leichter finden.

**Mit der Website statt `mosquitto_pub`** (optional, die Website ist erst in Phase 3 auf dem Pi):

1. Der Broker läuft auf dem **Pi** (`phase1.conf` aus Schritt 1.7), die Website auf deinem **PC** wie in [LOKAL_TESTEN](LOKAL_TESTEN.md), aber **ohne** eigenen lokalen Mosquitto.
2. In `server/web/.env` auf dem PC die Adresse des Pi eintragen:
   ```ini
   MQTT_HOST=192.168.178.50
   MQTT_PORT=1883
   ```
3. Den **Simulator mit der ID `p01` vorher beenden**. Er würde sonst ebenfalls quittieren, und man sieht nicht, ob der echte Pager geantwortet hat.
4. Website starten, auf *Senden* eine Meldung an `p01` schicken: Der Pager piept, und nach Taster 1 steht sie im *Verlauf* als quittiert über `wlan`.

**Typische Fehler:**

| Meldung im Monitor | Bedeutung |
|---|---|
| hängt vor `MQTT verbinden` | WLAN nicht verbunden: Name/Passwort, 2,4 GHz? |
| `Fehler -2` | Broker nicht erreichbar: IP falsch, Port 1883 nicht offen (Schritt 1.7) |
| `Fehler 5` | Broker verlangt Login: `phase1.conf` fehlt oder Mosquitto nicht neu gestartet |
| `Ungültige Nachricht verworfen` | JSON fehlerhaft, z. B. falsche Anführungszeichen beim Kopieren |
| `Brownout detector was triggered`, Neustart beim Alarm | Spannung bricht ein, wenn Motor und WLAN gleichzeitig Strom ziehen: Diode prüfen (Schritt 1.6), kürzeres oder besseres USB-Kabel, anderen USB-Port |

### ✅ Abschluss Phase 1

- [ ] Nachricht kommt an, Text korrekt mit Umlauten
- [ ] Motor und LED blinken, nach 60 s automatisch aus
- [ ] Piepser: Einsatz aufsteigend, Freitext auf und ab; „hoch“ alle 3 s, „normal“ alle 10 s; lautlos mit Taster 2 lang
- [ ] Taster 1 quittiert, Quittung kommt am Pi an
- [ ] Taster 1 lang schaltet das Display aus und ein, Taster 2 kurz blättert
- [ ] Doppelte `msg_id` löst keinen zweiten Alarm aus
- [ ] Nachricht während Offline-Zeit wird nachgeliefert

---

# Phase 2 – Akku und Messung

**Ziel:** Der Pager läuft ohne Kabel. Du weißt, wie viel Strom er in jedem Zustand verbraucht.

**Material:**

| Anzahl | Teil |
|---|---|
| 1 | LiPo 3,7 V 1000 mAh mit Schutzschaltung |
| 1 | Ladeplatine TP4056 USB-C (mit Ausgang) |
| 1 | INA219-Modul |
| 1 | LDO **MCP1700-3302E** (TO-92) |
| 2 | Keramikkondensator 1 µF (für den LDO) |
| 2 | Widerstand 100 kΩ, 1 × Kondensator 100 nF |
| 1 | Schiebeschalter |

**Aufbau der Stromversorgung:**

![Stromversorgung](bilder/04_stromversorgung.svg)

In Phase 2 gibt es das Mobilfunkmodul noch nicht, der Zweig „SIM7080G“ bleibt leer.

---

### Schritt 2.1 – Laden testen

1. **Akku an B+ / B−** der Ladeplatine (rot an B+, schwarz an B−). Auf Polung achten, eine Verpolung zerstört die Platine.
2. USB-C-Kabel an die Ladeplatine.

**✅ Prüfen:**
- Die Lade-LED leuchtet (meist rot = lädt, blau/grün = voll).
- Multimeter an B+ / B−: Die Spannung steigt langsam bis **4,2 V**.

**Warum zuerst nur laden?** So ist sicher, dass Akku und Lader funktionieren, bevor etwas Wertvolles daran hängt.

> **Ladestrom:** Die Platine lädt meist mit 1 A. Für einen 1000-mAh-Akku ist das die Obergrenze. Schonender sind 0,5 A. Dafür den Widerstand R_PROG (oft beschriftet mit „R3“ oder „122“ = 1,2 kΩ) gegen 2,4 kΩ tauschen (laut TP4056-Datenblatt). Optional.

---

### Schritt 2.2 – LDO einbauen

**Warum?** Der ESP32 braucht 3,3 V. Der Akku liefert 3,0–4,2 V. Der Regler auf dem Board selbst braucht aber ca. 1,1 V Reserve und würde bei 3,7 V nur etwa 2,6 V liefern. Ein **LDO** (Low-Dropout-Regler) kommt mit 0,1–0,2 V Reserve aus.

1. **USB vom ESP32 abziehen.** Ab jetzt darf das Board **nicht gleichzeitig** über USB und den LDO versorgt werden, sonst arbeiten zwei Spannungsquellen gegeneinander.
2. LDO ins Steckbrett. Anschlussreihenfolge **im Datenblatt nachsehen**. Beim MCP1700 im TO-92-Gehäuse ist es laut Datenblatt (flache Seite zu dir): **GND – VIN – VOUT**.
3. **VIN** über den Schalter an **OUT+** der Ladeplatine.
4. **GND** an **OUT−** der Ladeplatine und an die − Schiene.
5. **VOUT** an die + Schiene (also an 3V3 des ESP32).
6. Je einen **1-µF-Kondensator** von VIN nach GND und von VOUT nach GND, möglichst nah am LDO.

**Warum die Kondensatoren?** Ohne sie kann ein LDO schwingen und eine unruhige Spannung liefern. Das Datenblatt schreibt sie vor.

**✅ Prüfen** (vor dem Einschalten):
1. ESP32 vorübergehend vom Steckbrett nehmen oder die 3V3-Leitung trennen.
2. Schalter ein, an der + Schiene messen: **3,25–3,35 V**.
3. Erst dann den ESP32 wieder verbinden.

**Programmieren ab jetzt:** Für einen Upload den Schalter **aus**, dann USB einstecken. Nach dem Upload USB ab, Schalter ein.

---

### Schritt 2.3 – Akkuspannung messen

1. Spannungsteiler aufbauen (siehe Bild in Schritt 1.3): **Akku+ (OUT+) → 100 kΩ → Mittelpunkt → 100 kΩ → GND**.
2. Mittelpunkt an **GPIO0**, dazu 100 nF vom Mittelpunkt nach GND.

**Warum?** Der ADC des ESP32 misst nur bis etwa 2,5 V sinnvoll. Der Teiler halbiert 4,2 V auf 2,1 V. Die großen Widerstände halten den Dauerstrom klein (≈ 21 µA).

**Code-Ausschnitt:**

```cpp
constexpr int PIN_AKKU = 0;

float akkuSpannung() {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(PIN_AKKU);
  return (mv / 16.0f) * 2.0f / 1000.0f;   // ×2 wegen Teiler
}

int akkuProzent(float v) {
  // grobe Näherung, LiPo-Kurve ist nicht linear
  if (v >= 4.15f) return 100;
  if (v <= 3.30f) return 0;
  return (int)((v - 3.30f) / (4.15f - 3.30f) * 100);
}
```

**✅ Prüfen:** Angezeigte Spannung mit dem Multimeter am Akku vergleichen. Weicht sie um mehr als 0,05 V ab, einen Korrekturfaktor in den Code einbauen.

---

### Schritt 2.4 – Strom messen mit dem INA219

1. INA219 an den I2C-Bus (VCC, GND, SDA, SCL wie beim OLED).
2. Die Pluslinie **auftrennen**: Schalter-Ausgang → **VIN+** des INA219, **VIN−** → VIN des LDO.

**Warum dort?** So fließt der gesamte Strom des Pagers durch den Messwiderstand (Shunt) des INA219.

```mermaid
flowchart LR
    A[Akku + / OUT+] --> S[Schalter] --> I1[INA219 VIN+]
    I1 -. Shunt 0,1 Ω .-> I2[INA219 VIN−] --> L[LDO VIN] --> E[ESP32 + Module]
```

**Code-Ausschnitt:**

```cpp
#include <Adafruit_INA219.h>
Adafruit_INA219 ina;

void setup() {
  Serial.begin(115200);
  Wire.begin(4, 5);
  ina.begin();
}

void loop() {
  Serial.printf("%.2f V  %.1f mA\n", ina.getBusVoltage_V(), ina.getCurrent_mA());
  delay(500);
}
```

**✅ Prüfen:** I2C-Scanner findet jetzt **0x3C und 0x40**. Die Stromwerte ändern sich, wenn der Motor läuft.

> **Messgrenze:** Der INA219 löst etwa 0,1 mA auf. Für den Schlafstrom (oft unter 1 mA) zusätzlich ein Multimeter im **µA-Bereich** in Reihe schalten.

---

### Schritt 2.5 – Verbrauch messen

Jeden Zustand mindestens 30 s laufen lassen und den Mittelwert ins [Messprotokoll](#anhang-b--messprotokoll) eintragen:

| Zustand | So herstellen |
|---|---|
| Bereit, WLAN verbunden, Display an | Normalbetrieb |
| Bereit, Display aus | Taster 1 lang |
| Alarm | Nachricht senden |
| Light Sleep | Testcode unten |

---

### Schritt 2.6 – Light Sleep

**Was passiert?** Im Light Sleep hält der ESP32 die CPU an, behält aber den Speicherinhalt. Ein Taster oder ein Timer weckt ihn in wenigen Millisekunden wieder.

**Testcode** (ohne WLAN, nur um den Schlafstrom zu messen):

```cpp
#include <Arduino.h>
#include "esp_sleep.h"
#include "driver/gpio.h"

constexpr int PIN_T1 = 1;

void setup() {
  Serial.begin(115200);
  pinMode(PIN_T1, INPUT_PULLUP);
  gpio_wakeup_enable((gpio_num_t)PIN_T1, GPIO_INTR_LOW_LEVEL);
  esp_sleep_enable_gpio_wakeup();
  esp_sleep_enable_timer_wakeup(10ULL * 1000000);  // spätestens nach 10 s
}

void loop() {
  Serial.println("Schlafe ...");
  Serial.flush();
  esp_light_sleep_start();
  Serial.println(digitalRead(PIN_T1) == LOW ? "Geweckt durch Taster" : "Geweckt durch Timer");
  delay(2000);   // 2 s wach zum Messen
}
```

**✅ Prüfen:** Im Schlaf fällt der Strom deutlich (Zielgröße: deutlich unter 1 mA für den ESP32 allein, Display aus). Taster 1 weckt sofort.

> Mit WLAN funktioniert echter Light Sleep nur eingeschränkt, das WLAN-Modul muss wach bleiben. Ab Phase 3 übernimmt das Mobilfunkmodul mit eDRX das Warten, und der ESP32 schläft, bis das Modem ihn per Pin weckt.

### ✅ Abschluss Phase 2

- [ ] Akku lädt bis 4,2 V, Ladeplatine wird nicht heiß
- [ ] LDO liefert 3,3 V ± 0,05 V
- [ ] Akkuanzeige weicht höchstens 0,05 V vom Multimeter ab
- [ ] Alle Zustände im Messprotokoll eingetragen
- [ ] Pager läuft 24 h auf Akku und empfängt dabei Nachrichten

---

# Entscheidung vor Phase 3

Bevor du weiter einkaufst, zwei Fragen klären. Beide verändern Phase 3 grundlegend.

### Frage 1: Welche Hardware?

| | **A: LilyGO T-SIM7080G-S3** | **B: ESP32-S3 + Waveshare-Board** |
|---|---|---|
| Verkabelung Modem | keine | ca. 6 Leitungen |
| Stromversorgung | eingebaute PMU, kein LDO nötig | LDO + Elko selbst |
| Größe | klein | groß |
| Lerneffekt | mittel | hoch |
| Bereits gekauft | nein | Waveshare-Board ja |

**Empfehlung:** A, wenn der Pager später tragbar sein soll. Die Phase-1/2-Schaltung (Display, Motor, LED, Taster) wird einfach an die freien Pins des LilyGO angeschlossen.

### Frage 2: Hat dein Internetanschluss eine öffentliche IPv4-Adresse?

Der Pager muss den Pi von außen erreichen. Das geht nur mit einer eigenen öffentlichen IPv4-Adresse.

**So prüfst du es:**
1. Im Router (z. B. FRITZ!Box: *Internet → Online-Monitor*) die **IPv4-Adresse** ablesen.
2. Am PC <https://ifconfig.me> öffnen und die angezeigte Adresse vergleichen.

| Ergebnis | Bedeutung | Folge |
|---|---|---|
| Beide gleich | öffentliche IPv4 | Portweiterleitung funktioniert |
| Router zeigt `100.64.x.x` bis `100.127.x.x` oder gar keine IPv4 | Carrier-Grade-NAT / DS-Lite | **kein** Zugriff von außen → Broker auf einem gemieteten Server (VPS) oder beim Anbieter eine öffentliche IPv4 anfragen |

---

# Phase 3 – Mobilfunk und Server

**Ziel:** Nachrichten kommen ohne WLAN über LTE-M an. Der Broker ist verschlüsselt und passwortgeschützt. Es gibt eine Website zum Senden.

Diese Phase hat drei Teile: **3A Server absichern**, **3B Modem in Betrieb nehmen**, **3C Website**.

```mermaid
flowchart TB
    subgraph SA [3A – Server]
        A1[Zertifikate] --> A2[Benutzer + ACL] --> A3[Mosquitto TLS] --> A4[Router + DynDNS]
    end
    subgraph SB [3B – Modem]
        B1[SIM aktivieren] --> B2[Anschließen] --> B3[AT-Befehle] --> B4[MQTT über LTE] --> B5[eDRX]
    end
    subgraph SC [3C – Website]
        C1[Backend] --> C2[Nginx + HTTPS] --> C3[Test]
    end
    SA --> SB --> SC
```

---

## 3A – Server absichern

### Schritt 3.1 – Eigene Zertifizierungsstelle und Server-Zertifikat

**Warum?** TLS verschlüsselt die Verbindung. Damit der Pager sicher weiß, dass er mit **deinem** Broker spricht, braucht der Broker ein Zertifikat, und der Pager das Zertifikat der Stelle, die es ausgestellt hat (CA).

Am Pi, in einem neuen Ordner:

```bash
mkdir -p ~/pager-ca && cd ~/pager-ca

# 1. Eigene CA (10 Jahre)
openssl genrsa -out ca.key 4096
openssl req -x509 -new -key ca.key -days 3650 -out ca.crt -subj "/CN=Pager-CA"

# 2. Server-Schlüssel und -Zertifikat für deinen DynDNS-Namen
NAME=pager.example.dyndns.org      # ← anpassen
openssl genrsa -out server.key 2048
openssl req -new -key server.key -out server.csr -subj "/CN=$NAME"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days 825 \
  -extfile <(printf "subjectAltName=DNS:$NAME")

# 3. Für Mosquitto bereitstellen
sudo mkdir -p /etc/mosquitto/certs
sudo cp ca.crt server.crt server.key /etc/mosquitto/certs/
sudo chown mosquitto: /etc/mosquitto/certs/server.key
sudo chmod 600 /etc/mosquitto/certs/server.key
```

**✅ Prüfen:**
```bash
openssl x509 -in server.crt -noout -subject -ext subjectAltName
```
zeigt deinen Namen.

> **`ca.key` ist der Generalschlüssel.** Wer ihn hat, kann gefälschte Zertifikate ausstellen. Auf einem USB-Stick sichern, nie ins Repository, nie verschicken.

### Schritt 3.2 – Benutzer und Zugriffsrechte

```bash
sudo mosquitto_passwd -c /etc/mosquitto/passwd web     # -c nur beim ERSTEN Benutzer!
sudo mosquitto_passwd /etc/mosquitto/passwd p01
sudo mosquitto_passwd /etc/mosquitto/passwd sender
sudo cp ~/pager/server/mosquitto/acl.example /etc/mosquitto/acl
sudo chown mosquitto: /etc/mosquitto/passwd /etc/mosquitto/acl
sudo chmod 600 /etc/mosquitto/passwd
```

**Warum je ein Benutzer pro Gerät?** Wird ein Gerät gestohlen, sperrst du nur dessen Zugang. Die ACL sorgt dafür, dass Pager `p01` nur seine eigenen Themen lesen und schreiben darf.

### Schritt 3.3 – Mosquitto auf TLS umstellen

```bash
sudo rm /etc/mosquitto/conf.d/phase1.conf
sudo cp ~/pager/server/mosquitto/mosquitto.conf /etc/mosquitto/conf.d/pager.conf
sudo systemctl restart mosquitto
sudo journalctl -u mosquitto -n 20
```

**✅ Prüfen** (am Pi, von einem zweiten Terminal):

```bash
mosquitto_sub --cafile ~/pager-ca/ca.crt -h pager.example.dyndns.org -p 8883 \
  -u web -P '<passwort>' -t 'pager/+/ack' -v
```

Ohne Passwort oder mit falschem Passwort muss die Verbindung **abgelehnt** werden.

> Funktioniert der DynDNS-Name im Heimnetz noch nicht, vorübergehend in `/etc/hosts` am Pi eintragen: `127.0.0.1 pager.example.dyndns.org`.

### Schritt 3.4 – Router: DynDNS und Portweiterleitung

1. **DynDNS:** Bei einem Anbieter (z. B. die Dienste, die dein Router direkt unterstützt) einen Namen anlegen und im Router eintragen. Bei der FRITZ!Box: *Internet → Freigaben → DynDNS*.
2. **Dem Pi eine feste IP geben** (im Router: Pi auswählen → „Immer die gleiche IPv4-Adresse zuweisen“).
3. **Portfreigabe** auf den Pi: **8883/TCP** (MQTT). Später **443/TCP** für die Website.

**✅ Prüfen:** Vom **Handy im Mobilfunknetz** (WLAN aus) mit einer MQTT-App (z. B. „MQTT Explorer“ am Laptop über den Handy-Hotspot) auf `pager.example.dyndns.org:8883` mit TLS und Benutzer `web` verbinden.

### Schritt 3.5 – Firewall am Pi

```bash
sudo apt install -y ufw
sudo ufw allow ssh
sudo ufw allow 8883/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

**Warum?** Nur die Dienste, die wirklich gebraucht werden, sind von außen erreichbar.

---

## 3B – Modem in Betrieb nehmen

### Schritt 3.6 – SIM aktivieren

1. Im **1NCE-Portal** anmelden, SIM registrieren und aktivieren.
2. Die SIM-Karte **vor** dem Einlegen ins Modul aktivieren lassen (kann einige Minuten dauern).
3. SIM einlegen, **nur bei ausgeschaltetem Modul**.

### Schritt 3.7 – Modem anschließen

**Variante A (LilyGO):** Modem ist fest verdrahtet. Pinbelegung aus der LilyGO-Dokumentation zum T-SIM7080G-S3 übernehmen.

**Variante B (Waveshare):** Die Belegung des Pico-Steckplatzes im **Waveshare-Wiki** nachsehen und diese Leitungen zum ESP32-S3 legen:

| Signal | ESP32-S3 (vorläufig) | Hinweis |
|---|---|---|
| Modem TX → | GPIO18 (RX) | gekreuzt: TX an RX |
| Modem RX ← | GPIO17 (TX) | gekreuzt: RX an TX |
| PWRKEY | GPIO16 | Einschalten, siehe unten |
| GND | GND | **gemeinsame Masse ist Pflicht** |
| Versorgung | laut Wiki | über Akku + Elko 470 µF (Bild Phase 2) |

**Antennen anschrauben, bevor das Modem eingeschaltet wird.**

**PWRKEY:** Der SIM7080G schaltet ein, wenn PWRKEY etwa 1 s auf Masse gezogen wird. Viele Boards haben dafür einen Transistor eingebaut. Dann bedeutet **GPIO HIGH = Taste gedrückt**. Im Wiki prüfen, welche Logik gilt.

### Schritt 3.8 – AT-Befehle von Hand testen

**Warum?** Bevor eine Bibliothek das Modem steuert, prüfen wir von Hand, ob SIM, Antenne und Netz funktionieren. So weiß man bei Problemen, ob es an Hardware oder Code liegt.

**Durchreiche-Code** (leitet alles zwischen PC und Modem weiter):

```cpp
#include <Arduino.h>
constexpr int PIN_RX = 18, PIN_TX = 17, PIN_PWRKEY = 16;
HardwareSerial modem(1);

void setup() {
  Serial.begin(115200);
  modem.begin(115200, SERIAL_8N1, PIN_RX, PIN_TX);
  pinMode(PIN_PWRKEY, OUTPUT);
  digitalWrite(PIN_PWRKEY, HIGH);   // Logik laut Board prüfen!
  delay(1000);
  digitalWrite(PIN_PWRKEY, LOW);
  Serial.println("Modem eingeschaltet, AT-Befehle eingeben:");
}

void loop() {
  while (Serial.available()) modem.write(Serial.read());
  while (modem.available()) Serial.write(modem.read());
}
```

Monitor mit Zeilenende CR+LF und Echo starten:

```bash
pio device monitor --eol CRLF --echo
```

**Befehle der Reihe nach eingeben:**

| Befehl | Erwartet | Bedeutung |
|---|---|---|
| `AT` | `OK` | Modem antwortet. Wenn nicht: PWRKEY, TX/RX vertauscht, Baudrate |
| `AT+CPIN?` | `+CPIN: READY` | SIM erkannt |
| `AT+CNMP=38` | `OK` | nur LTE verwenden |
| `AT+CMNB=1` | `OK` | nur LTE-M (Cat-M1) |
| `AT+CGDCONT=1,"IP","iot.1nce.net"` | `OK` | APN setzen |
| `AT+CSQ` | `+CSQ: 15,99` | Signal: 10–31 gut, 99 = keins |
| `AT+CGATT?` | `+CGATT: 1` | im Netz angemeldet (kann 1–2 min dauern) |
| `AT+CPSI?` | `+CPSI: LTE CAT-M1,Online,…` | Netzdetails |
| `AT+CNACT=0,1` | `OK` + `+APP PDP: 0,ACTIVE` | Datenverbindung aktiv |
| `AT+CNACT?` | `+CNACT: 0,1,"10.x.x.x"` | zugewiesene IP |

**✅ Prüfen:** Alle Befehle liefern die erwartete Antwort.

### Schritt 3.9 – MQTT über LTE

Zwei Wege sind möglich:

| | TinyGSM + PubSubClient | Eingebauter MQTT-Client des SIM7080G (`AT+SMCONF`, `AT+SMCONN`) |
|---|---|---|
| Code | gleicher MQTT-Code wie in Phase 1 | eigene AT-Befehle |
| TLS | über TinyGSM-SSL-Client | im Modem (Zertifikat wird ins Modem geladen) |
| Stromsparen | ESP32 muss für jede Nachricht arbeiten | Modem kann selbst warten |

**Vorgehen:**
1. Zuerst mit TinyGSM probieren, weil der Code aus Phase 1 fast gleich bleibt. Die Datei `firmware/src/lte.cpp` füllen. Dabei `#define TINY_GSM_MODEM_SIM7080` vor `#include <TinyGsmClient.h>` setzen.
2. Den Inhalt von `ca.crt` in `secrets.h` (`MQTT_CA_CERT`) kopieren.
3. In `secrets.h` `MQTT_HOST` auf den DynDNS-Namen und `MQTT_PORT` auf `8883` setzen.
4. Klappt TLS über TinyGSM nicht zuverlässig, auf den eingebauten MQTT-Client des Modems umsteigen (AT-Befehlshandbuch von SIMCom für den SIM7080G, Kapitel MQTT).

**✅ Prüfen:** WLAN-Daten aus `secrets.h` entfernen. Nachricht über `mosquitto_pub` mit TLS senden → kommt über LTE an.

### Schritt 3.10 – eDRX einschalten

```
AT+CEDRXS=1,4,"0010"
AT+CEDRXRDP
```

`"0010"` fragt einen Zyklus von **20,48 s** an. `AT+CEDRXRDP` zeigt, was das Netz tatsächlich gewährt.

**Warum?** Ohne eDRX hört das Modem dauernd ins Netz und verbraucht mehrere Milliampere. Mit eDRX schläft es zwischen den Zeitfenstern. Nachteil: Eine Nachricht kann bis zu einem Zyklus später ankommen.

**✅ Prüfen:**
- Strom im Messprotokoll eintragen (Modem verbunden, mit/ohne eDRX).
- Zeit vom Senden bis zum Alarm 10-mal messen. Erwartung: höchstens ca. 25 s.

---

## 3C – Website

### Schritt 3.11 – Backend

**Aufgaben des Backends:**

```mermaid
flowchart LR
    B[Browser] -- Login, Formular --> F[Flask-Backend]
    F -- speichert --> D[(SQLite)]
    F -- publish pager/id/alarm --> M[(Mosquitto)]
    M -- pager/+/ack, pager/+/status --> F
```

**Einrichten am Pi:**

```bash
sudo apt install -y python3-venv
cd ~/pager/server/web
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Funktionen, die das Backend braucht:**

| Route | Funktion |
|---|---|
| `GET /login`, `POST /login` | Anmeldung, Passwort-Hash (Werkzeug) prüfen, Sperre nach 5 Fehlversuchen |
| `GET /` | Formular: Pager auswählen, Priorität, Text (max. 160 Zeichen) |
| `POST /senden` | `msg_id` erzeugen und Meldung speichern (eine Transaktion), dann auf MQTT veröffentlichen |
| `GET /verlauf` | Tabelle: Zeit, Text, Status (gesendet / quittiert), Weg |
| `GET /geraete` | letzter Status je Pager: Akku, Signal, zuletzt gesehen |

Ein MQTT-Client im Backend abonniert `pager/+/ack` und `pager/+/status` und aktualisiert die Datenbank.

> Der Code liegt in [`server/web/`](../server/web/), Beschreibung im [Wiki: Website](wiki/Website.md). Vor dem ersten Start einen festen `SECRET_KEY` (mind. 32 Zeichen) in die Umgebungsdatei schreiben. Ohne Schlüssel startet die Website mit einem zufälligen, dann ist man nach jedem Neustart abgemeldet; ein Beispielwert wie `bitte-aendern` oder ein zu kurzer Schlüssel verhindert den Start.

### Schritt 3.12 – Nginx und HTTPS

```bash
sudo apt install -y nginx
```

`/etc/nginx/sites-available/pager`:

```nginx
server {
    listen 443 ssl;
    server_name pager.example.dyndns.org;

    ssl_certificate     /etc/mosquitto/certs/server.crt;
    ssl_certificate_key /etc/nginx/server.key;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        # Überschreiben, nicht anhängen: die Website sperrt nach Fehlversuchen je Adresse
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

```bash
sudo cp ~/pager-ca/server.key /etc/nginx/server.key
sudo chmod 600 /etc/nginx/server.key
sudo ln -s /etc/nginx/sites-available/pager /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

> Mit der eigenen CA zeigt der Browser eine Warnung, bis du `ca.crt` auf deinen Geräten als vertrauenswürdig importierst. Alternative: ein Let's-Encrypt-Zertifikat mit `certbot` (dafür muss zusätzlich Port 80 erreichbar sein).

**Einstellungen der Website** (`/etc/pager/web.env`, nur für root und den Dienst lesbar):

```bash
sudo mkdir -p /etc/pager
sudo nano /etc/pager/web.env
```

```ini
# Schlüssel erzeugen: python3 -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY=hier-den-erzeugten-Schlüssel-eintragen
# Pflicht hinter HTTPS: Cookie nur über verschlüsselte Verbindungen
COOKIE_SECURE=1
PAGER_DB=/home/pi/pager/server/web/pager.db
# Der Name aus dem Server-Zertifikat (Schritt 3.1), nicht 127.0.0.1: sonst schlägt TLS fehl
MQTT_HOST=pager.example.dyndns.org
MQTT_PORT=8883
MQTT_USER=web
MQTT_PASSWORD=Passwort-des-MQTT-Benutzers-web
MQTT_CA=/etc/mosquitto/certs/ca.crt
```

```bash
sudo chown root:pi /etc/pager/web.env
sudo chmod 640 /etc/pager/web.env
```

Damit der Name aus `MQTT_HOST` am Pi auf den Pi selbst zeigt, in `/etc/hosts` eintragen (falls nicht schon in Schritt 3.3 geschehen):

```text
127.0.0.1 pager.example.dyndns.org
```

**Backend als Dienst** (`/etc/systemd/system/pager-web.service`). `pi` und `/home/pi` durch deinen Benutzernamen ersetzen, neuere Raspberry-Pi-OS-Versionen haben keinen Standardbenutzer `pi` mehr:

```ini
[Unit]
Description=Pager Website
# erst nach dem Zeitabgleich: der Pi hat keine Uhrenbatterie, und das Nachsenden nach dem
# Start rechnet mit dem Alter der Meldungen
Wants=network-online.target time-sync.target
After=network-online.target time-sync.target mosquitto.service

[Service]
User=pi
WorkingDirectory=/home/pi/pager/server/web
EnvironmentFile=/etc/pager/web.env
# Waitress statt Flask-Entwicklungsserver; genau EIN Prozess (feste MQTT-Client-ID)
ExecStart=/home/pi/pager/server/web/venv/bin/python app.py serve
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
# time-sync.target gilt erst als erreicht, wenn die Uhr wirklich gestellt ist
sudo systemctl enable systemd-time-wait-sync
# Ohne Internet würde das unbegrenzt warten, und die Website startet nicht. Darum begrenzen:
sudo systemctl edit systemd-time-wait-sync
```

Im Editor zwischen den Kommentarzeilen eintragen und speichern:

```ini
[Service]
TimeoutStartSec=120
```

Nach spätestens 2 min startet die Website dann auch ohne Zeitabgleich (der Dienst nutzt `Wants`, nicht `Requires`). Meldungen, die vor dem Neustart noch nicht beim Broker angekommen waren, sendet sie dann **nicht** nach, sondern markiert sie als „nicht gesendet“: ohne abgeglichene Uhr lässt sich ihr Alter nicht feststellen. Geprüft wird das über die Datei `/run/systemd/timesync/synchronized`, die `systemd-timesyncd` anlegt.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pager-web
```

### ✅ Abschluss Phase 3

- [ ] Broker lehnt Verbindungen ohne TLS oder ohne Passwort ab
- [ ] Pager verbindet sich über LTE-M (WLAN aus)
- [ ] Nachricht von der Website kommt in ≤ 25 s an
- [ ] Quittung erscheint auf der Website
- [ ] Pager 1 h ohne Netz (in Alufolie gewickelt) → verpasste Nachricht kommt danach an
- [ ] Strom mit eDRX im Messprotokoll

---

# Phase 4 – 433-MHz-Funk

**Ziel:** Nachrichten kommen auch ohne Mobilfunk an, solange der Pager in Reichweite der Funksendeeinheit ist.

**Material:** 2 × SX1278, 2 × 433-MHz-Antenne, bei Variante B (siehe [Wiki: Standort der Funksendeeinheit](wiki/Architektur.md#standort-der-funksendeeinheit)) Pi Zero 2 W mit SD-Karte und Netzteil.

> **Vorher lesen:** [Wiki: Funkweg 433 MHz](wiki/Funk-433-MHz.md) (Protokoll, Funkpaket, Taktung) und [Wiki: Rechtliches](wiki/Rechtliches.md) (erlaubte Leistung und Sendezeit).

---

### Schritt 4.1 – Standort festlegen

| Variante | Wo steht der Sender? | Was brauchst du? |
|---|---|---|
| **A (empfohlen)** | am Pi 4 | SX1278 direkt an den Pi 4, **oder** ein ESP32 + SX1278 per USB am Pi 4 |
| B | woanders | Pi Zero 2 W + WireGuard |

### Schritt 4.2 – Sendeleistung berechnen

Erlaubt sind **10 mW ERP** = **10 dBm ERP**. ERP bezieht sich auf einen Dipol, die Antenne ist in dBi angegeben (bezogen auf einen Kugelstrahler). Umrechnung: 10 dBm ERP = 12,15 dBm EIRP.

```
Modulleistung ≤ 12,15 dBm − Antennengewinn (2,5 dBi) + Kabelverlust
             ≤ 9,65 dBm   →  eingestellt: 9 dBm
```

**Warum so genau?** Wer mehr sendet, verstößt gegen die Allgemeinzuteilung und stört andere Nutzer des Bands (Funkthermometer, Garagentore, Autoschlüssel).

### Schritt 4.3 – Präambel und Sendezeit berechnen

Bei LoRa mit Spreading Factor 9 und 125 kHz Bandbreite dauert ein Symbol:

```
T_Symbol = 2^SF / BW = 512 / 125 000 Hz = 4,096 ms
```

Der Pager prüft alle **2 s** den Kanal (CAD). Die Präambel muss länger sein:

```
Präambel ≥ 2,1 s / 4,096 ms ≈ 513 Symbole  →  eingestellt: 520
```

![CAD-Timing](bilder/06_cad_timing.svg)

**Sendezeit pro Nachricht** ≈ 2,1 s Präambel + ca. 0,3–0,4 s Daten ≈ **2,5 s**.
**Erlaubt** sind 10 % = **360 s pro Stunde** → maximal etwa **140 Nachrichten pro Stunde**. Für einen Pager mehr als genug. `sender.py` zählt die Sendezeit mit und sendet nicht mehr, wenn die Grenze erreicht ist.

### Schritt 4.4 – Sender anschließen

**Option 1: SX1278 direkt am Pi**

![SX1278 am Pi](bilder/05_sx1278_pi.svg)

1. **Antenne zuerst anschrauben.**
2. Verkabeln wie im Bild.
3. SPI einschalten: `sudo raspi-config` → *Interface Options* → *SPI* → *Yes* → Neustart.
4. Prüfen: `ls /dev/spidev*` zeigt `/dev/spidev0.0`.

**Option 2 (einfacher): ESP32 + SX1278 per USB am Pi**

Ein zweiter ESP32 übernimmt das Funken. Der Pi schickt ihm jede Nachricht als Textzeile über USB. Vorteil: Sender und Pager benutzen **dieselbe** Bibliothek (RadioLib) mit **denselben** Einstellungen. Das vermeidet die häufigste Fehlerquelle beim Funk.

```mermaid
flowchart LR
    M[(Mosquitto)] --> S[sender.py] -- "USB, Zeile: id|text" --> E[ESP32] -- SPI --> X[SX1278] -. 433 MHz .-> P[Pager]
```

### Schritt 4.5 – Gemeinsame Funkeinstellungen

Auf **Sender und Pager identisch** (RadioLib):

```cpp
#include <RadioLib.h>
// Pins: NSS, DIO0, RST, DIO1
SX1278 radio = new Module(10, 15, 14, 21);

void funkInit() {
  int st = radio.begin(
    434.0,   // Frequenz MHz
    125.0,   // Bandbreite kHz
    9,       // Spreading Factor
    5,       // Coding Rate 4/5
    0x12,    // Sync Word (eigenes Netz)
    9,       // Sendeleistung dBm (Schritt 4.2)
    520      // Präambel in Symbolen (Schritt 4.3)
  );
  if (st != RADIOLIB_ERR_NONE) Serial.printf("Funk-Fehler %d\n", st);
}
```

### Schritt 4.6 – Empfang im Pager (getaktet)

```cpp
void funkPruefen() {
  // kurze Kanalprüfung (CAD)
  if (radio.scanChannel() == RADIOLIB_PREAMBLE_DETECTED) {
    String paket;
    if (radio.receive(paket) == RADIOLIB_ERR_NONE) {
      Serial.printf("Funk: %s  (RSSI %.0f dBm)\n", paket.c_str(), radio.getRSSI());
      // TODO: msg_id auswerten, Doppelerkennung, Alarm
    }
  }
  radio.sleep();
  // danach ~2 s Light Sleep, dann wieder funkPruefen()
}
```

**✅ Prüfen:**
1. Pager und Sender auf dem Tisch, 1 m Abstand.
2. Nachricht über die Website senden.
3. Pager zeigt „FUNK“ (ohne SIM) bzw. nur einmal den Alarm (mit SIM).
4. Strom in Bereitschaft steigt durch das SX1278 um höchstens ca. 1 mA.

### Schritt 4.7 – Sender-Dienst einrichten

1. `sender/sender.py` auf den Pi kopieren, Abhängigkeit installieren:
   ```bash
   python3 -m venv ~/sender-venv
   ~/sender-venv/bin/pip install paho-mqtt pyserial
   ```
2. **TLS-Namen auflösen:** Das Zertifikat gilt für den DynDNS-Namen, nicht für eine IP. Darum in `/etc/hosts` eintragen:
   - Variante A (am Pi 4): `127.0.0.1 pager.example.dyndns.org`
   - Variante B (VPN): `10.8.0.1 pager.example.dyndns.org`
3. Zugangsdaten in `/etc/pager/sender.env`:
   ```ini
   MQTT_HOST=pager.example.dyndns.org
   MQTT_PORT=8883
   MQTT_USER=sender
   MQTT_PASSWORD=...
   MQTT_CA=/etc/pager/ca.crt
   ```
4. Als systemd-Dienst anlegen (wie bei der Website, mit `ExecStart=/home/pi/sender-venv/bin/python /home/pi/pager/sender/sender.py`).

### Schritt 4.8 – Reichweite messen

1. Pager mit SIM **entfernt**, Firmware gibt RSSI im Display aus.
2. Alle 50–100 m eine Nachricht senden (z. B. über die Website vom Handy).
3. Ins Messprotokoll: Ort, Entfernung, empfangen ja/nein, RSSI.

### ✅ Abschluss Phase 4

- [ ] Sendeleistung auf 9 dBm, Präambel 520 Symbole
- [ ] Nachricht kommt ohne SIM per Funk an
- [ ] Mit SIM: genau ein Alarm pro Nachricht
- [ ] Duty-Cycle-Grenze greift (Test: viele Nachrichten in kurzer Zeit)
- [ ] Reichweite gemessen und dokumentiert

---

# Phase 5 – Gehäuse und Feinschliff

**Ziel:** Ein tragbares Gerät, das eine Woche Alltag ohne Absturz übersteht.

### Schritt 5.1 – Von Steckbrett auf Lochraster

1. Schaltplan ([Wiki: Hardware C3](wiki/Hardware-C3.md#schaltungen)) auf Kästchenpapier oder in **KiCad** übertragen.
2. Bauteile so anordnen, dass kurze Leitungen entstehen: Motor-Treiber nah am Motor, Kondensatoren nah am LDO und Modem.
3. Löten, danach **jede Verbindung mit dem Durchgangsprüfer** gegen den Plan abhaken.
4. Vor dem ersten Einschalten: 3V3 gegen GND und Akku+ gegen GND auf Kurzschluss prüfen.

### Schritt 5.2 – Gehäuse

| Anforderung | Umsetzung |
|---|---|
| Display sichtbar | Fenster mit klarer Abdeckung |
| Taster bedienbar | Verlängerte Tasterkappen oder Gummi-Druckpunkte |
| Laden möglich | Öffnung für USB-C |
| LED sichtbar | Lichtleiter oder Bohrung |
| Antennen frei | **kein Metall** über den Antennen, Abstand zum Akku |
| Akku geschützt | eigenes Fach, kein Druck auf den Akku |
| Motor spürbar | fest mit dem Gehäuse verbunden (verklebt) |

3D-Druck aus PETG ist für ein Gerät am Körper robuster als PLA.

### Schritt 5.3 – Langzeittest

Eine Woche im Alltag tragen und protokollieren:
- jede gesendete Nachricht: Zeit gesendet, Zeit angekommen, Weg, quittiert
- täglich: Akkustand
- jeden Neustart oder Ausfall

### ✅ Abschluss Phase 5

- [ ] Keine Verbindung offen, kein Kurzschluss
- [ ] Gerät läuft im Gehäuse, alle Bedienelemente erreichbar
- [ ] Eine Woche ohne Absturz, alle Nachrichten angekommen
- [ ] Akkulaufzeit wie berechnet (± 30 %)

---

# Anhang A – Fehlersuche

**Grundregel:** Immer vom Einfachen zum Komplizierten. Erst Strom, dann Verkabelung, dann Software.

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

| Symptom | Mögliche Ursache | Prüfen |
|---|---|---|
| ESP32 startet dauernd neu | Spannungseinbruch (Motor, Modem) | Diode, Elko, USB-Kabel; im Monitor `Brownout` |
| Upload klappt nicht | Ladekabel, Treiber, Bootmodus | 0.3, Schritt 1.2 |
| Display bleibt schwarz | Adresse, VCC/GND vertauscht | I2C-Scanner |
| Umlaute falsch | alte `display.cpp` | `oled.cp437(true)` vorhanden? |
| Motor schwach | Akku leer, Basiswiderstand zu groß | Spannung messen |
| MQTT `Fehler -2` | Broker nicht erreichbar | IP, Port, Firewall |
| MQTT `Fehler 4/5` | Benutzer/Passwort, ACL | `journalctl -u mosquitto` |
| TLS schlägt fehl | Name ≠ Zertifikat, falsche CA, Uhrzeit | Schritt 3.1, `/etc/hosts` |
| Modem antwortet nicht | PWRKEY-Logik, TX/RX vertauscht | Schritt 3.7 |
| `+CSQ: 99,99` | keine Antenne, kein Netz | Antenne, Standort |
| `+CGATT: 0` | SIM nicht aktiv, falscher APN | 1NCE-Portal, Schritt 3.8 |
| Funk kommt nicht an | Einstellungen ungleich | Frequenz, SF, BW, Sync Word auf beiden Seiten |
| Funk nur auf kurze Distanz | Antenne fehlt/lose, Leistung | Antenne, Schritt 4.2 |

---

# Anhang B – Messprotokoll

### Strom

| Zustand | Phase | gemessen (mA) | Datum |
|---|---|---|---|
| Bereit, WLAN, Display an | 2 | | |
| Bereit, WLAN, Display aus | 2 | | |
| Alarm (Motor + LED) | 2 | | |
| Light Sleep, ESP32 allein | 2 | | |
| Modem verbunden, ohne eDRX | 3 | | |
| Modem verbunden, mit eDRX | 3 | | |
| SX1278 getaktet | 4 | | |
| **Bereitschaft gesamt** | 4 | | |

**Laufzeit:** `1000 mAh × 0,8 / Bereitschaft gesamt (mA)` = ______ h = ______ Tage

### Zustellzeit (LTE)

| Nr. | gesendet | angekommen | Dauer (s) |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| … | | | |

### Reichweite (Funk)

| Ort | Entfernung (m) | empfangen | RSSI (dBm) |
|---|---|---|---|
| | | | |

---

# Anhang C – Gesamtcheckliste

**Vorbereitung**
- [ ] Werkzeug vollständig, Stiftleisten angelötet
- [ ] VS Code + PlatformIO, Repository geklont, `secrets.h` angelegt

**Phase 1**
- [ ] 1.1 Board + Schienen, kein Kurzschluss
- [ ] 1.2 Upload „Hallo“
- [ ] 1.3 LED
- [ ] 1.4 Taster
- [ ] 1.5 OLED (0x3C)
- [ ] 1.6 Motor-Treiber
- [ ] 1.7 Mosquitto im Heimnetz
- [ ] 1.8 Nachricht + Quittung über WLAN

**Phase 2**
- [ ] 2.1 Laden
- [ ] 2.2 LDO 3,3 V
- [ ] 2.3 Akkuspannung
- [ ] 2.4 INA219
- [ ] 2.5 Verbrauch gemessen
- [ ] 2.6 Light Sleep

**Entscheidung**
- [ ] Hardware A oder B
- [ ] Öffentliche IPv4 vorhanden oder VPS

**Phase 3**
- [ ] 3.1–3.5 Server: TLS, Benutzer, Router, Firewall
- [ ] 3.6–3.10 Modem: SIM, AT, MQTT über LTE, eDRX
- [ ] 3.11–3.12 Website

**Phase 4**
- [ ] 4.1–4.3 Standort, Leistung, Präambel
- [ ] 4.4–4.7 Sender und Empfang
- [ ] 4.8 Reichweite

**Phase 5**
- [ ] 5.1 Lochraster
- [ ] 5.2 Gehäuse
- [ ] 5.3 Langzeittest
