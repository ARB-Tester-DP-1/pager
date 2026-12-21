# Rechtliches

Funkrecht, Haftungsausschluss und Lizenz. Keine Rechtsberatung – im Zweifel bei der Bundesnetzagentur nachlesen.

## Kein Ersatz für Meldeempfänger

Dieses Projekt ist ein privates Lern- und Bastelprojekt. Es ersetzt **keinen** offiziellen Meldeempfänger (z. B. für Feuerwehr oder Rettungsdienst) und darf für keine sicherheitskritische Alarmierung verwendet werden.

## Funk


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

## Lizenz

MIT, siehe [`LICENSE`](https://github.com/ARB-Tester-DP-1/pager/blob/main/LICENSE). Verwendete Bibliotheken haben eigene Lizenzen.
