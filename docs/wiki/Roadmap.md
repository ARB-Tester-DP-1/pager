# Stand und Roadmap

Was fertig ist, was offen ist und was als Nächstes kommt.

## Stand

| Bereich | Stand |
|---|---|
| Planung, Dokumentation, Bauanleitungen | ✅ |
| Firmware Phase 1 (WLAN, MQTT, Alarm, Quittung, Display) | ✅ kompiliert, ⏳ nicht auf Hardware getestet |
| Firmware Mobilfunk (`lte.cpp`) | ⏳ Gerüst |
| Firmware Funk (`radio.cpp`) | ⏳ Gerüst |
| Website | ✅ getestet (automatische Tests in CI, Ende-zu-Ende mit Simulator und echtem Mosquitto) |
| Pager-Simulator | ✅ |
| Funksender (`sender.py`) | ✅ MQTT, Duty Cycle, Kürzen · ⏳ Funkansteuerung |
| Automatischer Build und Tests (GitHub Actions) | ✅ |
| Hardware | ⏳ noch nicht gekauft |

## Aufgaben auf GitHub

Alle Aufgaben stehen als **Issues** im Repository, gruppiert in **Meilensteine** (eine Phase = ein Meilenstein) und gekennzeichnet mit Labels.

| Ansicht | Link |
|---|---|
| Alle offenen Aufgaben | [Issues](https://github.com/ARB-Tester-DP-1/pager/issues) |
| Nach Phase | [Meilensteine](https://github.com/ARB-Tester-DP-1/pager/milestones) |
| Offene Entscheidungen | [Label „entscheidung“](https://github.com/ARB-Tester-DP-1/pager/issues?q=is%3Aopen+label%3Aentscheidung) |
| Projektboard | GitHub Projects (siehe unten) |

| Meilenstein | Aufgaben |
|---|---|
| Phase 0 – Vorbereitung | 7 |
| Phase 1 – Steckbrett + WLAN | 5 |
| Phase 2 – Akku + Messung | 5 |
| Phase 3 – Mobilfunk + Server | 8 |
| Phase 4 – 433-MHz-Funk | 5 |
| Phase 5 – Gehäuse + Langzeittest | 3 |
| ohne Phase (Tests, CI, Sicherheit, Doku) | 4 |

**Labels:** `hardware`, `firmware`, `server`, `web`, `funk`, `doku`, `entscheidung`, `messung`, `ci`, `variante-c3`, `variante-lilygo`.

## Nächste Schritte

1. Internetanschluss prüfen (öffentliche IPv4?)
2. Hardware-Variante wählen, Teile für Phase 1 bestellen
3. System lokal mit Simulator ausprobieren ([Schnellstart](Schnellstart.md))
4. Phase 1 auf Hardware


## Entscheidungen

- [x] **Hardware-Variante:** Phase 1–2 mit dem ESP32-C3, ab Phase 3 LilyGO (siehe [Hardware-LilyGO](Hardware-LilyGO.md) und [`docs/ANLEITUNG.md`](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG.md))
- [x] **Standort der Funksendeeinheit:** Variante A, Server mit Funksender zu Hause (siehe [Architektur](Architektur.md#standort-der-funksendeeinheit))
- [x] **Funkprotokoll:** LoRa (siehe [Funk 433 MHz](Funk-433-MHz.md#protokoll))
- [x] **Server zu Hause oder VPS:** zu Hause, der Anschluss hat eine öffentliche IPv4-Adresse
- [ ] **SIM-Anbieter:** offen, siehe [#42](https://github.com/ARB-Tester-DP-1/pager/issues/42)

## Zu klären

- [ ] Variante C3: Pin-Zuordnung und Versorgung des Waveshare-SIM7080G-Boards laut Wiki
- [ ] Variante LilyGO: alle eigenen Pins gegen die Pinout-Grafik prüfen; RI-Verhalten bei eingehenden Daten (`AT+CFGRI`)
- [ ] SIM-Karte mit dem 1,8-V-SIM-Slot testen
- [ ] Aktuelle BNetzA-Allgemeinzuteilung für 433 MHz lesen, Duty Cycle in `sender.py` umsetzen
- [ ] Modulleistung so einstellen, dass mit Antenne 10 mW ERP eingehalten werden

## Zu messen

- [ ] Stromverbrauch in allen Zuständen ([5.2](Stromverbrauch.md#strombudget))
- [ ] Tatsächlicher eDRX-Zyklus im Netz
- [ ] Reichweite des Funkwegs ([8.4](Funk-433-MHz.md#reichweite))

## Später

- [ ] Funk-Nutzlast verschlüsseln (AES)
- [ ] Eigene Platine (KiCad)
- [ ] Gehäuse (3D-Druck)
- [ ] Fotos vom Aufbau in `docs/bilder/` ergänzen
