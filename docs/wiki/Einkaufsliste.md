# Einkaufsliste

Die vollständige Liste mit Links, Preisen und Prüfstatus: [`docs/Pager_Einkaufsliste.xlsx`](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/Pager_Einkaufsliste.xlsx) (Blätter „Variante C3“ und „Variante LilyGO“). Preise Stand Dezember 2026, vor der Bestellung prüfen.

Die vollständige Liste mit Links, Preisen und Lieferstatus liegt in [`docs/Pager_Einkaufsliste.xlsx`](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/Pager_Einkaufsliste.xlsx), mit einem Blatt je Variante. Variante C3 Stand Dezember 2026: **ca. 190 €** (ohne Versand, ohne den vorhandenen Raspberry Pi 4). Variante LilyGO: siehe Blatt „Variante LilyGO“. Preise und Verfügbarkeit ändern sich, vor der Bestellung prüfen.

**Variante C3:**

| Phase | Teile |
|---|---|
| 1 Steckbrett | 2× ESP32-C3, OLED, Vibrationsmotor, 2× BC337-25, 2× 1N4148, 5× 1 kΩ, 3× LED, 3× 220 Ω, 2× Taster, Steckbrett, Jumper-Kabel, USB-Kabel |
| 2 Akku | LiPo 1000 mAh, TP4056 USB-C, INA219 |
| 3 Mobilfunk | SIM7080G-Board mit Antennen, 1NCE-SIM |
| 4 Funk | 2× SX1278, 2× 433-MHz-Antenne |
| 5 Pi 2 | Raspberry Pi Zero 2 W, SD-Karte, Netzteil (entfällt bei Variante A) |

**Noch nicht auf der Liste:**

| Teil | Wofür | Phase |
|---|---|---|
| LDO MCP1700-3302 oder HT7333 | 3,3 V aus dem Akku | 2 |
| 2× 100 kΩ, 1× 100 nF | Spannungsteiler Akku | 2 |
| Elko 470 µF | Stromspitzen Modem | 3 |
| Schiebeschalter | Ein/Aus | 2 |
| ESP32-S3-Board | Endausbau | 3 |

**Variante LilyGO** (statt ESP32-C3, LiPo, TP4056, LDO, Teiler, Elko, Waveshare-Board):

| Phase | Teile |
|---|---|
| 1 | LilyGO T-SIM7080G-S3 mit PMU (inkl. Antennen), 18650 flat-top, USB-C-Datenkabel, Jumper Buchse–Stecker, dazu OLED, Motor, BC337, 1N4148, Widerstände, LED, Taster, Steckbrett wie oben |
| 2 | INA219 (optional), Kupferklebeband für den Batterie-Trenner |
| 3 | 1NCE-SIM (Nano) |
| 4 | 2× SX1278, 2× 433-MHz-Antenne (wie oben) |
