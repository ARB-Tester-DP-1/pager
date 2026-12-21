# Stand und Roadmap

Was fertig ist, was offen ist und was als Nächstes kommt.

## Stand

| Bereich | Stand |
|---|---|
| Planung, Dokumentation, Bauanleitungen | ✅ |
| Firmware Phase 1 (WLAN, MQTT, Alarm, Quittung, Display) | ✅ kompiliert, ⏳ nicht auf Hardware getestet |
| Firmware Mobilfunk (`lte.cpp`) | ⏳ Gerüst |
| Firmware Funk (`radio.cpp`) | ⏳ Gerüst |
| Website | ✅ getestet (13 Tests, Ende-zu-Ende mit Simulator) |
| Pager-Simulator | ✅ |
| Funksender (`sender.py`) | ✅ MQTT, Duty Cycle, Kürzen · ⏳ Funkansteuerung |
| Automatischer Build und Tests (GitHub Actions) | ✅ |
| Hardware | ⏳ noch nicht gekauft |

## Nächste Schritte

1. Internetanschluss prüfen (öffentliche IPv4?)
2. Hardware-Variante wählen, Teile für Phase 1 bestellen
3. System lokal mit Simulator ausprobieren ([Schnellstart](Schnellstart.md))
4. Phase 1 auf Hardware


## Entscheidungen

- [ ] **Hardware-Variante:** C3 (Einzelbauteile) oder LilyGO (siehe [3.1](Hardware-LilyGO.md) und [`docs/ANLEITUNG.md`](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG.md)) – am besten **vor Phase 2** entscheiden
- [ ] **Standort der Funksendeeinheit:** Variante A, B oder C (siehe [2.1](Architektur.md#standort-der-funksendeeinheit))
- [ ] **Funkprotokoll:** LoRa (Vorschlag) oder POCSAG/FSK (siehe [8.1](Funk-433-MHz.md#protokoll))
- [ ] **Server zu Hause oder VPS:** abhängig davon, ob der Anschluss eine öffentliche IPv4-Adresse hat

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
