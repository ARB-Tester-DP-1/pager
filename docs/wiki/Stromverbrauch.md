# Stromverbrauch und Akkulaufzeit

Richtwerte, Schlafmodi und wie man misst. Alle Zahlen sind Schätzungen aus Datenblättern und Herstellerangaben, bis sie gemessen sind.

## Strombudget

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
| SIM7080G (DRX, Keep-Alive 300 s, siehe [Konzept Mobilfunk](Konzept-Mobilfunk.md#7-strom-und-laufzeit-lilygo-18650-mit-3450-mah)) | ca. 2,5 mA |
| SX1278 getaktet (CAD, siehe [Konzept Funk](Konzept-Funk.md#3-getakteter-empfang-korrigierte-rechnung)) | ca. 0,09 mA |
| Rest (Teiler, LDO, Leckströme) | 0,1 mA |
| **Summe** | **ca. 2,9 mA** |

```
Laufzeit [h] = Akkukapazität [mAh] × 0,8 / Durchschnittsstrom [mA]
             = 1000 × 0,8 / 1,9 ≈ 420 h ≈ 17 Tage
```

Der Faktor 0,8 berücksichtigt, dass der Akku nicht ganz leer gefahren wird und altert.

**Zum Vergleich ohne Taktung des SX1278:**
Ein Dauerempfang mit 11 mA kommt allein schon auf ca. 1000 × 0,8 / 11 ≈ 73 h ≈ **3 Tage**. Der getaktete Empfang ist deshalb Pflicht.

Alarme und Display-Nutzung kommen dazu. Ein Alarm mit 10 s Vibration kostet etwa 85 mA × 10 s ≈ 0,24 mAh, also kaum etwas.

## Schlafmodi

| Modus | Was läuft | Aufwachen durch |
|---|---|---|
| Aktiv | alles | – |
| Light Sleep | RAM bleibt erhalten, CPU steht | GPIO-Interrupt (Modem-Ring, SX1278 DIO, Taster), Timer |
| Deep Sleep | nur RTC, RAM geht verloren | Timer, bestimmte GPIOs |

Der Pager nutzt **Light Sleep**, weil er bei einer Nachricht sofort reagieren muss und die MQTT-Sitzung im RAM liegen bleibt.

## Mobilfunk-Stromsparmodi

| Modus | Verhalten | Erreichbarkeit | Eignung |
|---|---|---|---|
| Verbunden (ohne Sparmodus) | Modem hört dauernd | sofort | zu hoher Verbrauch |
| **eDRX** | Modem hört in festen Abständen ins Netz | Verzögerung bis Zykluslänge | **gewählt** |
| PSM | Modem schläft Stunden, nicht erreichbar | erst beim nächsten Aufwachen | ungeeignet |

Geplant ist zunächst **DRX ohne eDRX**: Eine Nachricht kommt nach ca. 1–3 s an. eDRX (z. B. 10,24 s) spart Strom, wird aber erst getestet, weil Downlink-Daten mit TCP und eDRX manchmal verspätet ankommen. Details: [Konzept Mobilfunk, Schlafmodi](Konzept-Mobilfunk.md#5-schlafmodi-des-modems).

## Variante LilyGO

| Verbraucher | Durchschnitt |
|---|---|
| Board in Light Sleep (ESP32, PMU, Pegelwandler) | ca. 0,5–1 mA |
| ESP32 wach für Keep-Alive (300 s) | ca. 0,3 mA |
| SIM7080G (DRX, Keep-Alive 300 s) | ca. 2,5 mA |
| SX1278 getaktet | ca. 0,09 mA |
| **Summe** | **ca. 3,4–3,9 mA** |

```
Laufzeit = 3450 mAh × 0,8 / 3,6 mA ≈ 770 h ≈ 32 Tage
Mit Keep-Alive 1200 s: ≈ 2,3 mA ≈ 1200 h ≈ 50 Tage
```

LilyGO gibt für das Board im Deep Sleep etwa 360 µA an.

## Messen

| Variante | Methode | Anleitung |
|---|---|---|
| C3 | INA219 in der Plusleitung zwischen Schalter und LDO | [ANLEITUNG_C3, Schritt 2.4](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#schritt-24--strom-messen-mit-dem-ina219) |
| LilyGO | Batterie-Trenner zwischen Akku-Minuspol und Halterung | [ANLEITUNG_LILYGO, Schritt 2.1](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_LILYGO.md#schritt-21--wo-misst-man-beim-18650-halter) |

Messwerte gehören ins [Messprotokoll](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#anhang-b--messprotokoll).
