# Einkaufsliste

Die vollständige Liste mit Links, Preisen und Prüfstatus: [`docs/Pager_Einkaufsliste.xlsx`](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/Pager_Einkaufsliste.xlsx). Preise Stand 21.12.2026, inkl. MwSt., ohne Versand. Vor der Bestellung kurz prüfen.

## Bestellplan (unser Weg)

Das Blatt **„Bestellplan“** fasst zusammen, was wirklich gekauft wird: Phase 1–2 mit dem ESP32-C3, ab Phase 3 das LilyGO-Board, der Server mit Funksender steht zu Hause (Variante A, siehe [Architektur](Architektur.md#standort-der-funksendeeinheit)).

| Phase | Teile | Summe |
|---|---|---|
| 1 Steckbrett (jetzt bestellen) | 2× ESP32-C3, OLED, Vibrationsmotor, 2× BC337, 2× 1N4148, 5× 1 kΩ, 3× LED, 3× 220 Ω, 2× Taster, Piezo-Piepser, 2× 100 Ω, Steckbrett 830, Jumper, Micro-USB-Kabel | ca. 41,51 € |
| 2 Akku und Messung (C3) | LiPo 1000 mAh, TP4056, INA219, 2× LDO MCP1700-3302E (TO-92), 2× 1 µF, 2× 100 kΩ, 100 nF, Schiebeschalter | ca. 20,98 € |
| 3 LilyGO und Mobilfunk | LilyGO T-SIM7080G-S3 (H606), Jumper Buchse–Stecker, USB-C-Datenkabel, 18650 flat-top, Elko 100 µF, Kupferfolie (optional), IoT-SIM (offen, [#42](https://github.com/ARB-Tester-DP-1/pager/issues/42)) | ca. 63,62 € + SIM |
| 4 Funk 433 MHz | 2× SX1278, 2× 433-MHz-Antenne | ca. 27,62 € |
| 5 Server zu Hause | Raspberry Pi Zero 2 WH, SD-Karte, Netzteil | ca. 58,95 € |
| **Gesamt** | | **ca. 212,68 € + SIM** |

OLED, Motor, Piepser, Transistoren, LEDs, Taster, Steckbrett und Jumper aus Phase 1 werden ab Phase 3 am LilyGO weiterverwendet. Darum fehlen sie in Phase 3.

## Die beiden Varianten im Einzelnen

**Variante C3** (Blatt „Variante C3“, ca. 194 €): wie oben Phase 1–2, dazu ab Phase 3 ein Waveshare-SIM7080G-Board und ein zweiter Pi als Funksender.

| Phase | Teile |
|---|---|
| 1 Steckbrett | 2× ESP32-C3, OLED, Vibrationsmotor, 2× BC337-25, 2× 1N4148, 5× 1 kΩ, 3× LED, 3× 220 Ω, 2× Taster, Piezo-Piepser, 2× 100 Ω, Steckbrett, Jumper-Kabel, USB-Kabel |
| 2 Akku | LiPo 1000 mAh, TP4056 USB-C, INA219, LDO MCP1700-3302E, 2× 1 µF, 2× 100 kΩ, 100 nF, Schiebeschalter |
| 3 Mobilfunk | SIM7080G-Board mit Antennen, IoT-SIM |
| 4 Funk | 2× SX1278, 2× 433-MHz-Antenne |
| 5 Pi 2 | Raspberry Pi Zero 2 W, SD-Karte, Netzteil |

**Variante LilyGO** (statt ESP32-C3, LiPo, TP4056, LDO, Teiler, Elko, Waveshare-Board):

| Phase | Teile |
|---|---|
| 1 | LilyGO T-SIM7080G-S3 mit PMU (inkl. Antennen), 18650 flat-top, USB-C-Datenkabel, Jumper Buchse–Stecker, dazu OLED, Motor, BC337, 1N4148, Widerstände, LED, Taster, Steckbrett wie oben |
| 2 | INA219 (optional), selbstklebende Kupferfolie für den Batterie-Trenner |
| 3 | IoT-SIM (Anbieter offen, [#42](https://github.com/ARB-Tester-DP-1/pager/issues/42)) |
| 4 | 2× SX1278, 2× 433-MHz-Antenne (wie oben) |
