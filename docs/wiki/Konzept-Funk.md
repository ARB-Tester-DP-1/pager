# Konzept Funk (433 MHz, LoRa)

Detailplanung für den zweiten Weg: Website → Broker → **Sender am Raspberry Pi (SX1278)** → Pager. Die Grundlagen stehen in [Funk 433 MHz](Funk-433-MHz.md). Diese Seite rechnet nach, legt das Paketformat fest und plant die Tests.

Rechenwerkzeug: [`tools/rechner/funk.py`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/rechner/funk.py).

---

## 1. Ergebnis in Kürze

| Frage | Antwort |
|---|---|
| Rolle | **Nahbereich und Rückfall**, kein Ersatz für LTE-M. Realistisch ca. 1–2 km draußen, einige 100 m in Gebäuden. |
| Modulation | LoRa SF9, 125 kHz, CR 4/5 |
| Frequenz | 434,40 MHz (weg von der überfüllten 433,92 MHz) |
| Sendeleistung | 9 dBm am Modul (mit 2,5-dBi-Antenne innerhalb 10 mW ERP) |
| Empfang im Pager | getaktet mit CAD alle 2 s, **ca. 0,09 mA** im Mittel (korrigiert, vorher 0,6 mA) |
| Verzögerung | bis ca. 3 s |
| Kapazität | ca. 120 Alarme pro Stunde bei 10 % Duty Cycle (volle 160 Zeichen) |
| Sicherheit | **neu:** verschlüsselt und signiert (AES-128-CCM), Zähler gegen Wiederholung |

---

## 2. Sendezeit und Duty Cycle

Formel aus dem Semtech-Datenblatt (SX1276/77/78/79, Abschnitt 4.1.1.7), umgesetzt in `funk.py`:

```
T_sym       = 2^SF / BW
T_präambel  = (n_präambel + 4,25) × T_sym
n_nutz      = 8 + max(ceil((8·PL − 4·SF + 28 + 16·CRC − 20·IH) / (4·(SF − 2·DE))) × (CR + 4), 0)
T_paket     = T_präambel + n_nutz × T_sym
```

PL = Nutzlast in Byte, CRC = 1, IH = 0 (expliziter Kopf), DE = 1 bei Symbolen über 16 ms, CR = 1 für 4/5.

| Größe | Wert |
|---|---|
| Symboldauer SF9 / 125 kHz | 4,096 ms |
| Präambel für 2 s Schlafpause + 0,1 s Reserve | 513 Symbole ≈ 2,10 s |
| Alarm mit vollen 160 Zeichen, 180 Byte (Format unten) | **ca. 2,99 s** |
| Alarm mit 64 Zeichen, 84 Byte | ca. 2,56 s |
| Quittung, 20 Byte, kurze Präambel (8 Symbole) | ca. 0,19 s |
| Alarme pro Stunde bei 10 % Duty Cycle (180 Byte) | 120 (bei zweifachem Senden 60) |

Die lange Präambel macht 70 % der Sendezeit aus (bei vollem Text). Das ist der Preis für den sparsamen Empfang.

---

## 3. Getakteter Empfang: korrigierte Rechnung

Die frühere Schätzung „5 % Empfang, 0,6 mA“ war zu vorsichtig. Eine CAD-Prüfung dauert bei LoRa etwa **2 Symbole**, also ca. 8 ms bei SF9, plus ca. 0,5 ms Anlaufzeit.

| Anteil | Rechnung | Mittel |
|---|---|---|
| SX1278 im CAD | 8,7 ms × 11 mA / 2 s | ca. 0,048 mA |
| SX1278 im Schlaf | ca. 1 µA | ca. 0,001 mA |
| ESP32 wacht kurz auf (3 ms × 25 mA / 2 s) | | ca. 0,038 mA |
| **Summe** | | **ca. 0,09 mA** |

Fehlalarme (CAD meldet Rauschen oder fremde LoRa-Geräte) kosten zusätzlich: Pro Fehlalarm bleibt der Empfänger bis zum Timeout (ca. 100 ms) an. Bei einem Fehlalarm pro Minute sind das nur ca. 0,02 mA mehr. Messung: [Testplan F3](#testplan).

**Folge für den Stromverbrauch:** Der Funkweg kostet im Pager fast nichts. Er darf immer an sein. Angepasst in [Stromverbrauch](Stromverbrauch.md).

---

## 4. Link-Budget und Reichweite

| Posten | Wert |
|---|---|
| Sendeleistung am Modul | +9 dBm |
| Antenne Sender (Stab, SMA) | +2,5 dBi |
| Antenne Pager (kleine Wendel im Gehäuse) | −5 dBi (Annahme, kann −10 dBi sein) |
| Empfindlichkeit SX1278, SF9/125 kHz | −129 dBm (typischer Wert, Datenblatt) |
| Schwundreserve | −10 dB |
| **Erlaubte Streckendämpfung** | **125,5 dB** |

Reichweite mit dem Okumura-Hata-Modell (Sender 10 m hoch, Pager 1,5 m, 434 MHz), zusätzlich 15 dB für „im Gebäude“:

| Umgebung | draußen | im Gebäude |
|---|---|---|
| Land, freie Fläche | ca. 4,9 km | ca. 2,0 km |
| Vorort / Kleinstadt | ca. 1,7 km | ca. 0,7 km |
| Stadt | ca. 1,0 km | ca. 0,4 km |
| Freie Sicht (Theorie) | ca. 100 km | – |

Hata ist für mindestens 1 km und 30 m Masthöhe gedacht; bei 10 m und Hügeln ist es nur eine grobe Richtung. Hügel (Schwarzwald) können Strecken ganz abschatten oder auf Sicht sehr weit tragen. **Der Reichweitentest entscheidet** ([F1](#testplan)).

**Hebel für mehr Reichweite (in dieser Reihenfolge):**

1. Sendeantenne hoch und frei (Dachboden, Fenster). Jede Verdoppelung der Höhe bringt nach Hata ca. 4–6 dB.
2. Bessere Pager-Antenne (λ/4-Draht 17,3 cm statt Wendel bringt einige dB).
3. SF10: +3 dB Empfindlichkeit, aber doppelte Sendezeit und Präambel.
4. Keine Verstärker: Mehr als 10 mW ERP ist nicht erlaubt.

---

## 5. Frequenz und Recht

- Band **433,05–434,79 MHz**, allgemeine Funkanwendungen geringer Reichweite: höchstens **10 mW ERP**, Duty Cycle **10 %** (Details: [Rechtliches](Rechtliches.md)).
- 9 dBm + 2,5 dBi = 11,5 dBm EIRP = 9,35 dBm ERP, also unter 10 dBm ERP.
- Der Teilbereich 434,04–434,79 MHz erlaubt bei Bandbreiten bis 25 kHz höhere Belegung. LoRa mit 125 kHz fällt **nicht** darunter. Es gilt die 10-%-Regel. Eine Schmalband-FSK-Variante wäre möglich, hätte aber deutlich weniger Reichweite. Nicht verfolgt.
- **Frequenz 434,40 MHz:** Das 125-kHz-Signal liegt bei 434,3375–434,4625 MHz, ganz im Band, und weit weg von 433,92 MHz, wo Wetterstationen, Funksteckdosen und Garagentore senden.
- Vor dem Festlegen: Sender misst 24 h das Grundrauschen (RSSI) auf 434,40 MHz und zwei Ausweichkanälen ([F2](#testplan)).

---

## 6. Paketformat Version 2

Das alte Format (Klartext, nur CRC) wird ersetzt. Grund: Alarmtexte können Adressen und Einsatzinfos enthalten, und jeder mit einem 20-€-Empfänger könnte mitlesen oder Alarme fälschen.

| Byte | Feld | Inhalt |
|---|---|---|
| 0 | Version/Typ | obere 4 Bit Version (2), untere 4 Bit Typ: 1 = Alarm, 2 = Quittung, 3 = Test |
| 1–2 | Pager-Nummer | 16 Bit, `0xFFFF` = alle |
| 3–6 | Zähler | 32 Bit, steigt bei jedem Paket des Senders |
| 7–10 | Nachrichtennummer | aus `msg_id` `JJJJMMTT-NNNN`: 16 Bit Tage seit 01.01.2020 + 16 Bit `NNNN` |
| 11 | Flags | Bit 0 Priorität hoch, Bit 1 Wiederholung |
| 12–171 | Text | **verschlüsselt**, max. 160 Byte, schon in CP437 umgewandelt (1 Byte je Zeichen), Zeilenumbrüche als `\n` |
| danach | Prüfwert | 8 Byte CCM-Tag |

- **Verfahren:** AES-128-CCM (mbedTLS, im ESP32 mit Hardware-AES). Byte 0–11 sind lesbar, aber durch den Tag geschützt. Nur der Text ist verschlüsselt.
- **Nonce (13 Byte):** Pager-Nummer, Zähler, Typ, Rest Nullen. Der Zähler wiederholt sich nie, damit ist jede Nonce eindeutig.
- **Wiederholschutz:** Der Pager speichert den höchsten Zähler im NVS und verwirft alles mit kleinerem oder gleichem Zähler. Damit das Flash nicht leidet: nur jeden 16. Wert schreiben und beim Start 16 aufschlagen.
- **Schlüssel:** einer pro Pager, 16 Byte, liegt in `secrets.h` (Pager) und in der `.env` des Senders. Nie im Repo.
- **Länge:** Text bis 160 Byte, also genauso viel wie auf der Website. Ein echtes Einsatzbeispiel (Gruppe, Stufe, Ort, Beschreibung, Zusatz) hat ca. 100 Zeichen und wäre mit den ursprünglich geplanten 56 Byte abgeschnitten worden. Das Paket ist höchstens 180 Byte lang (LoRa erlaubt 255). Die geordneten Felder (`einsatz`) gehen nicht über Funk, nur der fertige Text.
- **Quittung per Funk:** Typ 2, gleiche Kopfdaten, Text leer, 20 Byte. Der Sender (Netzstrom, Dauerempfang) braucht keine lange Präambel.

---

## 7. Zusammenspiel mit LTE-M

- **Immer beide Wege.** Die Website schickt jeden Alarm an den Broker; der Sender abonniert ihn und funkt ihn zusätzlich. Der Pager zeigt ihn einmal an (Doppelerkennung über `msg_id`).
- Quittung geht über den Weg, der gerade funktioniert: zuerst LTE-M, sonst Funk. Feld `via` = `lte` oder `funk`.
- Der Sender wiederholt einen Alarm nach 60 s, wenn bis dahin keine Quittung (egal über welchen Weg) da ist, höchstens 2-mal.
- Duty-Cycle-Wächter im Sender: Reicht das Budget nicht, wird die Wiederholung verworfen, nie der erste Versuch.

Eskalationsablauf: [Konzept Mobilfunk, Abschnitt 4](Konzept-Mobilfunk.md#eskalation-auf-dem-server).

---

## Testplan

| # | Test | Ablauf | Ziel |
|---|---|---|---|
| F1 | Reichweite | Sender fest, Pager zu Fuß/Rad an 10 Punkten (Karte), je 20 Pakete | Paketrate ≥ 90 % pro Punkt, RSSI und SNR notieren |
| F2 | Störungen | Sender loggt 24 h RSSI auf 434,40 / 434,10 / 433,40 MHz | ruhigsten Kanal wählen |
| F3 | Strom CAD | Pager 24 h nur Funk, Messgerät | Mittelwert unter 0,15 mA |
| F4 | Fehlalarme CAD | Zähler im Pager: CAD-Treffer ohne gültiges Paket | unter 1 pro Minute |
| F5 | Verzögerung | 50 Alarme, Zeit bis Anzeige | höchstens 3 s |
| F6 | Sicherheit | altes Paket erneut senden, Byte verfälschen, falscher Schlüssel | alles verworfen |
| F7 | Duty Cycle | 200 Alarme in einer Stunde schicken | Sender bremst ab 10 % |

## Offene Entscheidungen

- [ ] Frequenz endgültig (nach F2)
- [ ] SF9 oder SF10 (nach F1)
- [ ] Antenne im Pager (Wendel oder Draht, hängt am Gehäuse)
- [ ] Wiederholung nach 60 s ja/nein (nach F5)

## Quellen

- Sendezeit-Formel, Empfindlichkeit, Ströme: Semtech-Datenblatt SX1276/77/78/79
- Ausbreitungsmodell: Okumura-Hata (Hata 1980)
- Frequenzregeln: Allgemeinzuteilung der Bundesnetzagentur für Funkanwendungen geringer Reichweite (siehe [Rechtliches](Rechtliches.md))
