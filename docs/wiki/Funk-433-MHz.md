# Funkweg 433 MHz

Der zweite, vom Mobilfunknetz unabhängige Weg: Protokoll, Funkpaket, getakteter Empfang, Reichweite, Funksendeeinheit.

## Protokoll

| | LoRa | FSK / POCSAG |
|---|---|---|
| Empfindlichkeit | sehr hoch | mittel |
| Reichweite bei 10 mW | größer | kleiner |
| Datenrate | niedrig | höher |
| Getakteter Empfang | einfach über CAD | aufwendiger |
| Bezug zu echten Pagern | keiner | POCSAG ist das klassische Pager-Protokoll |

**Entschieden: LoRa** (Issue [#4](https://github.com/ARB-Tester-DP-1/pager/issues/4)). Gründe:

- Bei den erlaubten 10 mW bringt LoRa deutlich mehr Reichweite, weil der Empfänger viel schwächere Signale noch versteht.
- Der sparsame getaktete Empfang (CAD) ist mit LoRa einfach, der Funkweg kostet im Pager nur ca. 0,09 mA.
- Mit POCSAG hätten wir keinen Vorteil: Die Melder der Feuerwehr arbeiten auf BOS-Frequenzen. Dort dürfen wir nicht senden, und auf 433 MHz könnten sie unsere Meldungen nicht empfangen.

POCSAG bleibt als späteres Experiment möglich, das SX1278 kann auch FSK und RadioLib unterstützt beides.

**Vorgeschlagene LoRa-Einstellungen** (auf Sender und Pager identisch):

| Parameter | Wert |
|---|---|
| Frequenz | 434,40 MHz (innerhalb 433,05–434,79 MHz, weg von 433,92 MHz), siehe [Konzept Funk](Konzept-Funk.md#5-frequenz-und-recht) |
| Bandbreite | 125 kHz |
| Spreading Factor | 9 |
| Coding Rate | 4/5 |
| Sync Word | eigener Wert, z. B. 0x12 |
| Sendeleistung | so eingestellt, dass 10 mW ERP mit Antenne nicht überschritten werden |

## Funkpaket

> **Wird ersetzt:** Dieses Format (Version 1) ist Klartext. Geplant ist Version 2 mit Verschlüsselung, Signatur und Wiederholschutz: [Konzept Funk, Paketformat](Konzept-Funk.md#6-paketformat-version-2).

| Feld | Größe | Inhalt |
|---|---|---|
| Kennung | 1 Byte | Protokollversion |
| Pager-ID | 1 Byte | Empfänger |
| `msg_id` | 4 Byte | fortlaufende Nummer |
| Priorität | 1 Byte | 0 = normal, 1 = hoch |
| Text | max. 64 Byte | gekürzt, UTF-8 |
| Prüfsumme | – | CRC macht das SX1278 selbst |

In Version 1 kommt längerer Text nur über LTE vollständig an. Ab Version 2 trägt auch der Funk die vollen 160 Zeichen.

## Getakteter Empfang

Damit das SX1278 nicht dauernd 11 mA zieht:

```
Pager:   [Schlaf ~ 2 s] [CAD ~ 0,1 s] [Schlaf ~ 2 s] [CAD] ...
Sender:  [—————— Präambel > 2,1 s ——————][Daten]
```

1. Der Pager weckt das SX1278 etwa alle 2 s und führt eine **Kanalprüfung (CAD)** durch. Das dauert nur Millisekunden bis rund 100 ms.
2. Findet CAD eine Präambel, bleibt das Modul im Empfang, bis das Paket da ist.
3. Der Sender schickt eine **Präambel, die länger ist als die Schlafpause**. So trifft jede Kanalprüfung des Pagers mindestens einmal auf sie.

Ergebnis: Eine CAD-Prüfung dauert bei SF9 nur ca. 9 ms. Mit dem kurzen Aufwachen des ESP32 sind das im Mittel **ca. 0,09 mA** statt 11 mA (Rechnung: [Konzept Funk](Konzept-Funk.md#3-getakteter-empfang-korrigierte-rechnung)). Nachteil: bis zu 2 s mehr Verzögerung und eine längere Sendedauer, die gegen die Duty-Cycle-Grenze zählt.

## Reichweite

Bei 10 mW ERP auf 433 MHz, abhängig von Gelände, Bebauung und Antennenhöhe:

| Umgebung | grobe Erwartung mit LoRa SF9 |
|---|---|
| Innerhalb eines Hauses | sicher |
| Dichte Bebauung | einige hundert Meter |
| Freie Sicht, Sender erhöht | ein bis wenige Kilometer |

Das sind Erfahrungswerte, keine Zusage. Die tatsächliche Reichweite in Phase 4 messen (Pager mitnehmen, Empfang protokollieren).

![CAD-Timing](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/06_cad_timing.svg?raw=true)

## Funksendeeinheit


Dienst `sender/sender.py` (Python):

1. Verbindet sich mit dem Broker (lokal oder über WireGuard).
2. Abonniert `pager/+/alarm` mit QoS 1.
3. Kürzt den Text auf die Funk-Nutzlast (siehe [Funkpaket](#funkpaket)).
4. Sendet mit langer Präambel, damit der getaktete Empfänger sie erwischt.
5. Prüft vor jedem Senden die Duty-Cycle-Grenze.
6. *(geplant)* Meldet sich alle 5 min auf `sender/status`. Heute gibt es diese Meldung und die Warnung auf der Website noch nicht.

Läuft als systemd-Dienst, damit er nach einem Neustart automatisch startet.

> **Einfachere Alternative:** Ein ESP32 mit SX1278 hängt per USB am Pi und übernimmt das Funken. Der Pi schickt ihm die Nachrichten über die serielle Schnittstelle. Dann läuft auf Sender und Pager dieselbe RadioLib-Version, was Fehler durch unterschiedliche Einstellungen vermeidet.

## Hardware der Funksendeeinheit


| Bauteil | Zweck |
|---|---|
| Raspberry Pi Zero 2 W | Linux-Rechner, verbindet sich mit dem Broker, steuert das SX1278. Bei Variante A optional, dann hängt das SX1278 am Pi 4. |
| SX1278 + 433-MHz-Antenne (SMA, 2,5 dBi) | Sender. Die Antenne bringt mehr Reichweite als ein Drahtstück. |
| SanDisk High Endurance 32 GB | System-Karte, für Dauerbetrieb mit vielen Schreibzugriffen gebaut. |
| Offizielles Netzteil 5,1 V / 2,5 A, Micro-USB | stabile Versorgung, verhindert Abstürze durch Unterspannung. |

## Verdrahtung SX1278 am Raspberry Pi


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

![SX1278 am Pi](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/05_sx1278_pi.svg?raw=true)

## Sendeleistung und Präambel

| Größe | Rechnung | Ergebnis |
|---|---|---|
| Max. Modulleistung | 12,15 dBm EIRP − 2,5 dBi Antennengewinn | **9 dBm** |
| Symboldauer SF9 / 125 kHz | 2⁹ / 125 000 Hz | 4,096 ms |
| Präambel | 2,1 s / 4,096 ms | **520 Symbole** |
| Sendezeit pro Nachricht | Präambel + Daten (180 Byte) | ca. 3,0 s |
| Grenze bei 10 % Duty Cycle | 360 s / 3,0 s | ca. 120 Nachrichten pro Stunde |

Rechtliche Grundlagen: [Rechtliches](Rechtliches.md). Schrittweise Inbetriebnahme: [ANLEITUNG_C3, Phase 4](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#phase-4--433-mhz-funk).
