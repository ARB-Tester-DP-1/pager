# Konzept Mobilfunk (LTE-M)

Detailplanung für den Hauptweg ab Phase 3: Website → Broker → **LTE-M** → Pager. Alle Zahlen sind Schätzungen aus Datenblättern und Herstellerangaben. Sie werden im [Testplan](#testplan) gemessen und hier ersetzt.

Rechenwerkzeug: [`tools/rechner/mobilfunk.py`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/rechner/mobilfunk.py), Funk-Gegenstück: [Konzept Funk](Konzept-Funk.md).

---

## 1. Ergebnis in Kürze

| Frage | Antwort |
|---|---|
| Netz | LTE-M (Cat-M1) im Telekom-Netz, Bänder B3/B20. NB-IoT als Notnagel, aber zu träge für Alarme. |
| SIM | **Offen.** 1NCE verkauft nur an Firmen. Favorit für Privatpersonen: Simbase (siehe [Abschnitt 3](#3-sim-karte-und-tarif)). |
| Größtes Risiko | Der Rückweg Server → Pager. Hinter dem Carrier-NAT kann eine ruhende TCP-Verbindung still sterben. Dann kommt ein Alarm erst nach dem nächsten Keep-Alive an. |
| Gegenmittel | Keep-Alive **kürzer als der NAT-Timeout**, Weckruf per SMS, Alarm parallel über 433 MHz, Quittungsüberwachung auf dem Server. |
| Datenverbrauch | ca. 40 MB/Jahr bei 300 s Keep-Alive. Unkritisch bei Preis pro MB, knapp bei 500 MB für 10 Jahre. |
| Strom (Modem) | ca. 2,5 mA bei 300 s, ca. 1,4 mA bei 1200 s Keep-Alive. |
| Laufzeit LilyGO (3450 mAh) | ca. 5–7 Wochen (Schätzung, alles zusammen). |

---

## 2. Netz

- Telekom hat LTE-M bundesweit ausgebaut, auf den Bändern **B3 (1800 MHz) und B20 (800 MHz)**. Der SIM7080G unterstützt beide.
- Telekom gibt für LTE-M und NB-IoT eine Abdeckung von **über 99 %** in Deutschland an. Das ist Flächenangabe des Anbieters; Keller, Stahlbeton und Funklöcher im Schwarzwald sind damit nicht ausgeschlossen. Vor Ort prüfen ([Testplan T1](#testplan)).
- Telekom unterstützt **Coverage Enhancement Mode A** (bessere Gebäudedurchdringung durch Wiederholungen). Mode B wird nicht angeboten.
- **Wichtig:** Der SIM7080G kann nur Cat-M und NB-IoT, kein normales LTE. Eine normale Handy-SIM hilft deshalb meist nicht, weil Privatkunden-Tarife LTE-M in der Regel nicht freischalten.

**Warum LTE-M und nicht NB-IoT?** NB-IoT hat höhere Latenz (Sekunden bis zig Sekunden), keine Zellwechsel im verbundenen Zustand und ist für seltene Messwerte gedacht. Ein Pager muss schnell empfangen, also LTE-M. NB-IoT bleibt als Rückfall im Modem eingestellt (`AT+CMNB=3`, beide), Priorität LTE-M.

---

## 3. SIM-Karte und Tarif

> **1NCE ist für Privatpersonen nicht erlaubt:** Laut 1NCE-FAQ richtet sich die Lifetime Flat nur an Firmen; Verbraucher dürfen sie nicht kaufen, und für den Kauf wird eine USt-ID verlangt. Die bisherigen Anleitungen nennen 1NCE. Sie werden angepasst, sobald die SIM entschieden ist.

| Anbieter | Für Privat? | Preis | LTE-M in DE | Bewertung |
|---|---|---|---|---|
| 1NCE | nein (nur Firmen) | 500 MB + 250 SMS für 10 Jahre | ja, Telekom | technisch ideal, rechtlich raus |
| Simbase | laut Erfahrungsberichten ja | 0,01 €/Tag aktiv + 0,005 €/MB | laut Anbieter Telekom, Vodafone, O2 | **Favorit**, vorher LTE-M per Support bestätigen |
| Hologram | ja (Kreditkarte) | 0,03 $/MB + 1 $/Monat + 3 $ SIM | nicht garantiert | Plan B |
| melita.io, Telekom, O2 | nein (Geschäftskunden) | – | ja | raus |

**Rechnung Simbase** (Annahme ca. 42 MB/Jahr, siehe [Datenbudget](#6-datenbudget)): 365 × 0,01 € + 42 × 0,005 € ≈ **3,90 € pro Jahr**. Mit Preis pro MB ist der Datenverbrauch kein Grund mehr, am Keep-Alive zu sparen. Das ändert die Planung: Erreichbarkeit geht vor Datensparen.

**Vor dem Kauf klären (Issue anlegen):**

1. Bestätigt Simbase LTE-M (nicht nur LTE) im Telekom-Netz für Deutschland?
2. Welcher APN, welche Zugangsart (IPv4, NAT)?
3. Gibt es eine API für Mobile-Terminated-SMS (SMS an das Gerät) und was kostet sie?
4. Unterstützt die SIM 1,8 V (Pflicht für den SIM7080G)?

---

## 4. Erreichbarkeit: das Kernproblem

Ein Sensor schickt nur Daten nach oben. Ein Pager muss **jederzeit empfangen**. Mobilfunk-IoT ist dafür nicht gebaut:

```mermaid
flowchart LR
    P[Pager<br/>private IP] -- TCP raus --> N[Carrier-NAT<br/>des SIM-Anbieters] --> B[Broker<br/>öffentliche IP]
    B -. Antwort nur, solange<br/>NAT-Eintrag lebt .-> N -.-> P
```

- Die SIM bekommt eine **private IP**. Verbindungen gehen nur vom Gerät nach außen. Bei 1NCE ist das ausdrücklich so beschrieben; bei anderen Anbietern ist es fast immer genauso.
- Der NAT merkt sich jede offene Verbindung nur für eine begrenzte Zeit ohne Verkehr. Danach löscht er den Eintrag **ohne Bescheid zu sagen**. Erfahrungsberichte aus dem Nordic-Forum nennen bei manchen virtuellen Netzbetreibern schon etwa 60 s.
- Folge: Pager und Broker halten die Verbindung noch für offen. Der Broker schickt den Alarm, er kommt nie an. QoS 1 rettet die Nachricht zwar (der Broker schickt sie nach dem Neuverbinden erneut), aber erst, wenn der Pager beim nächsten Keep-Alive merkt, dass die Leitung tot ist.

**Schlimmste Verzögerung ohne Gegenmittel:** Keep-Alive + Antwort-Timeout, also bei 300 s bis über 5 Minuten. Für einen Alarm-Pager nicht akzeptabel.

### Gegenmittel (alle zusammen)

| # | Maßnahme | Wirkung | Kosten |
|---|---|---|---|
| E1 | **Keep-Alive < NAT-Timeout** (Faktor 0,8) | Verbindung bleibt offen, Alarm kommt in Sekunden | Strom, etwas Daten |
| E2 | **Quittungsüberwachung** auf dem Server: kein `ack` nach 30 s → Eskalation | merkt jeden stillen Ausfall | nur Software |
| E3 | **SMS-Weckruf** (MT-SMS über die API des Anbieters). Der Pager verbindet sich sofort neu und holt die gespeicherte QoS-1-Nachricht | funktioniert auch bei totem NAT | ein paar Cent pro SMS, falls vom Anbieter angeboten |
| E4 | **Alarm gleichzeitig über 433 MHz** (siehe [Konzept Funk](Konzept-Funk.md)) | unabhängiger zweiter Weg im Nahbereich | Duty Cycle |
| E5 | Optional **VPN des Anbieters** (1NCE bietet OpenVPN, damit erreicht der Server die SIM direkt) | Server kann aktiv verbinden | nur mit passendem Anbieter |

Die Doppelerkennung über die letzten 20 `msg_id` ([MQTT-Protokoll](MQTT-Protokoll.md)) sorgt dafür, dass ein Alarm, der über mehrere Wege ankommt, nur einmal angezeigt wird.

### Eskalation auf dem Server

```mermaid
sequenceDiagram
    participant W as Website
    participant B as Broker
    participant F as 433-MHz-Sender
    participant P as Pager
    W->>B: alarm (QoS 1, persistent)
    W->>F: gleiche msg_id per Funk
    B-->>P: über LTE-M
    F-->>P: über 433 MHz (falls in Reichweite)
    P->>B: ack (via lte oder funk)
    Note over W: kein ack nach 30 s
    W->>P: SMS-Weckruf (API des SIM-Anbieters)
    P->>B: neu verbinden, Nachricht abholen, ack
    Note over W: kein ack nach 180 s
    W->>W: Warnung "nicht zugestellt" anzeigen
```

**Zeitgrenzen (Startwerte, im Test anpassen):** Funk-Wiederholung nach 60 s, SMS nach 30 s, Warnung nach 180 s.

---

## 5. Schlafmodi des Modems

| Modus | Was passiert | Erreichbar? | Verzögerung | Strom (SIM7080G) |
|---|---|---|---|---|
| Aktiv (RRC Connected) | Senden/Empfangen | ja | sofort | 10 mA und mehr, beim Senden kurz mehrere 100 mA |
| Idle mit DRX | hört alle 1,28–2,56 s auf Paging | **ja** | ca. 1–3 s | Idle ca. 10 mA, mit Schlaf (`AT+CSCLK=1`) ca. 0,6–1 mA |
| eDRX | hört z. B. alle 10,24 s oder 20,48 s | ja, verzögert | bis Zykluslänge | weniger als DRX |
| PSM | Modem fast aus | **nein** | bis zum nächsten Aufwachen | 3,2 µA |

**Entscheidung:**

- **PSM aus.** Ein Pager im PSM ist nicht erreichbar.
- **Start mit DRX und Modem-Schlaf** (`AT+CSCLK=1`, DTR-Pin steuert Aufwachen). Verzögerung 1–3 s.
- **eDRX nur als Messversuch.** Erfahrungen aus dem Nordic-Forum: Mit TCP und eDRX kommen Downlink-Daten manchmal erst nach dem nächsten Uplink an. Das muss mit der echten SIM getestet werden ([T5](#testplan)).

**ESP32 schläft mit:** Das ESP32-S3 geht in Light Sleep. Das Modem weckt es über den **RI-Pin** (GPIO 3), sobald Daten oder eine SMS ankommen (`AT+CFGRI=1`). Das ESP32 weckt das Modem über **DTR** (GPIO 42), bevor es sendet.

---

## 6. Datenbudget

Berechnet mit [`mobilfunk.py`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/rechner/mobilfunk.py). Gezählt werden IP-Pakete mit allen Kopfdaten (IPv4 + TCP + TLS 1.2), so wie Anbieter abrechnen.

| Vorgang | Bytes (Schätzung) |
|---|---|
| Keep-Alive-Runde (PINGREQ/PINGRESP + ACKs) | ca. 270 |
| Alarm + Quittung (je mit PUBACK) | ca. 850 |
| Statusmeldung | ca. 240 |
| Neuverbindung (DNS, TCP, TLS-Handshake mit Zertifikat, CONNECT, SUBSCRIBE) | ca. 4500 |

Annahmen: 10 Nachrichten/Tag, Status alle 30 min, 4 Neuverbindungen/Tag.

| Keep-Alive | MB pro Jahr | 500 MB reichen | Modem im Mittel |
|---|---|---|---|
| 60 s | ca. 156 | 3,2 Jahre | ca. 8,3 mA |
| 120 s | ca. 85 | 5,9 Jahre | ca. 4,7 mA |
| **300 s** | **ca. 42** | **11,8 Jahre** | **ca. 2,5 mA** |
| 600 s | ca. 28 | 17,8 Jahre | ca. 1,7 mA |
| 1200 s | ca. 21 | 23,8 Jahre | ca. 1,4 mA |

**Erkenntnisse:**

1. Der Keep-Alive ist der größte Posten bei Daten **und** Strom. Er wird nicht geraten, sondern aus dem gemessenen NAT-Timeout abgeleitet: `keepalive = 0,8 × NAT-Timeout`, höchstens ca. 1700 s (Grenze vieler Load-Balancer laut Nordic-Forum).
2. Ist der NAT-Timeout sehr kurz (z. B. 60 s), wird LTE-M teuer an Strom. Dann tragen E2–E4 die Erreichbarkeit, und der Keep-Alive darf länger sein.
3. Jede Neuverbindung kostet so viel wie ca. 17 Keep-Alives, vor allem wegen des TLS-Handshakes. Sparen durch: Zertifikatskette kurz halten (eigene CA, ein Zwischenzertifikat), TLS-Session-Resumption, Neuverbindungen nur bei Bedarf.

---

## 7. Strom und Laufzeit (LilyGO, 18650 mit 3450 mAh)

| Verbraucher | Keep-Alive 300 s | Keep-Alive 1200 s |
|---|---|---|
| Board in Light Sleep (ESP32-S3, PMU, Wandler) | ca. 0,75 mA | ca. 0,75 mA |
| ESP32 wach für jede Keep-Alive-Runde (ca. 2 s × 40 mA) | ca. 0,27 mA | ca. 0,07 mA |
| SIM7080G (DRX + Keep-Alive-Spitzen) | ca. 2,5 mA | ca. 1,4 mA |
| SX1278 getaktet (CAD, siehe [Konzept Funk](Konzept-Funk.md)) | ca. 0,09 mA | ca. 0,09 mA |
| **Summe** | **ca. 3,6 mA** | **ca. 2,3 mA** |
| Laufzeit (× 0,8 nutzbar) | ca. 770 h ≈ **32 Tage** | ca. 1200 h ≈ **50 Tage** |

Die Werte für das Modem sind der unsicherste Teil (Nachlaufzeit im verbundenen Zustand hängt vom Netz ab). Messung: [T4](#testplan).

---

## 8. Software-Weg: TLS im ESP32 oder im Modem?

| | A: TLS im ESP32 (TinyGSM + PubSubClient + mbedTLS) | B: MQTT(S) im Modem (`AT+SMCONF`, `AT+SMCONN`, `AT+SMPUB`, `AT+SMSUB`) |
|---|---|---|
| Code | gleicher MQTT-Code wie im WLAN-Weg | eigener AT-Pfad |
| Zertifikat | im Flash des ESP32 | ins Modem hochladen (`AT+CFSWFILE`, `AT+CSSLCFG`) |
| Persistente Session, QoS 1 | volle Kontrolle | Fähigkeiten im Handbuch prüfen |
| Schlaf | ESP32 muss für jeden Keep-Alive aufwachen | Modem erledigt Keep-Alive allein, ESP32 schläft länger |
| Fehlersuche | gut (Logs im ESP32) | schwieriger |

**Entscheidung für Phase 3:** **A** zuerst, weil dieselbe Logik schon im WLAN-Weg läuft und getestet ist. **B** als Optimierung in Phase 5, wenn die Messungen zeigen, dass das Aufwachen des ESP32 nennenswert Strom kostet.

### Zustandsautomat `lte.cpp`

```mermaid
stateDiagram-v2
    [*] --> Aus
    Aus --> Einschalten: DC3 an, PWRKEY 1 s
    Einschalten --> Pruefen: AT antwortet
    Einschalten --> Fehler: 10 s keine Antwort
    Pruefen --> Einbuchen: SIM bereit (AT+CPIN?)
    Einbuchen --> Datenverbindung: AT+CEREG? = 1 oder 5
    Einbuchen --> Fehler: 180 s nicht eingebucht
    Datenverbindung --> MQTT: PDP aktiv (AT+CNACT)
    MQTT --> Bereit: CONNACK + SUBACK
    Bereit --> Bereit: Keep-Alive, Alarm, Quittung
    Bereit --> MQTT: Verbindung verloren
    Bereit --> MQTT: SMS-Weckruf über RI
    Fehler --> Aus: Rückoff 30 s, 60 s, 120 s … max. 15 min
```

**AT-Startsequenz (Skizze, vor Phase 3 gegen das SIMCom-Handbuch prüfen):**

| Befehl | Zweck |
|---|---|
| `AT+CFUN=0` | Funk aus, Einstellungen setzen |
| `AT+CNMP=38` | nur LTE |
| `AT+CMNB=1` | nur Cat-M (später `3` für Cat-M + NB-IoT) |
| `AT+CGDCONT=1,"IP","<APN>"` | APN des SIM-Anbieters |
| `AT+CPSMS=0` | PSM aus |
| `AT+CEDRXS=0` | eDRX aus (Start) |
| `AT+CFUN=1` | Funk an |
| `AT+CEREG?` | Einbuchung prüfen |
| `AT+CNACT=0,1` | Datenverbindung öffnen |
| `AT+CSCLK=1` | Schlaf über DTR erlauben |
| `AT+CMGF=1`, `AT+CNMI=2,1` | SMS im Textmodus, Meldung bei Eingang (für den Weckruf) |

Der Weckruf-SMS-Text enthält nur ein festes Kennwort und die `msg_id`, **keinen Alarmtext**. Der Pager prüft das Kennwort und verbindet sich neu. Eine gefälschte SMS kann so höchstens eine Neuverbindung auslösen.

---

## 9. Broker-Einstellungen für den Mobilfunk

| Einstellung | Wert | Grund |
|---|---|---|
| `persistence true` | an | QoS-1-Nachrichten überleben Neustarts |
| `max_queued_messages` | 100 | Puffer für einen länger offline liegenden Pager |
| `persistent_client_expiration` | 30d | alte Sessions räumen |
| Keep-Alive | kommt vom Pager | Broker trennt nach 1,5 × Keep-Alive |
| Port | 8883 (TLS) | Mobilfunk nie unverschlüsselt |

Der Broker braucht eine erreichbare Adresse. Siehe [Server und Broker](Server-und-Broker.md) und das DynDNS-Issue [#19](https://github.com/ARB-Tester-DP-1/pager/issues/19).

---

## Testplan

| # | Test | Messung | Ziel |
|---|---|---|---|
| T1 | Empfang an den üblichen Orten (Zimmer, Keller, Feuerwehrhaus, Auto) | `AT+CESQ`, `AT+CPSI?` (RSRP, RSRQ, Band) | RSRP besser als −115 dBm |
| T2 | **NAT-Timeout** | Verbindung offen, Keep-Alive 60, 120, 300, 600, 1200 s; Server schickt nach Ruhezeit eine Testnachricht | größter Abstand, bei dem die Nachricht sicher ankommt |
| T3 | Zustellzeit | Website → Anzeige, 50 Wiederholungen | Median unter 5 s, 95 % unter 15 s |
| T4 | Strom | 24 h mit Batterie-Trenner und Messgerät | Mittelwert, Spitzen |
| T5 | eDRX | wie T3 mit eDRX 10,24 s | Zustellzeit, kommt alles an? |
| T6 | SMS-Weckruf | TCP absichtlich tot (Broker-Firewall), SMS senden | Zeit bis zur Quittung |
| T7 | Neuverbindung | Modem aus/an, Funkloch (Alufolie, Keller) | Rückoff funktioniert, keine Nachricht geht verloren |
| T8 | Datenverbrauch | Anbieterportal nach 7 Tagen | Vergleich mit `mobilfunk.py`, Rechner anpassen |

## Offene Entscheidungen

- [ ] SIM-Anbieter (nach Antwort von Simbase auf die vier Fragen)
- [ ] Keep-Alive-Wert (nach T2)
- [ ] DRX oder eDRX (nach T4/T5)
- [ ] TLS im ESP32 oder im Modem (nach T4)
- [ ] SMS-Weckruf ja/nein (hängt an der API des Anbieters)

## Quellen

- 1NCE: Tarif, nur Firmen, NAT/VPN, MT-SMS: [FAQ](https://1nce.com/en-ap/support/faq/can-1nce-sim-cards-be-purchased-by-private), [VPN-Dienst](https://help.1nce.com/dev-hub/docs/network-services-vpn-service), [MT-SMS](https://help.1nce.com/dev-hub/docs/examples-mt-sms)
- Telekom LTE-M (Bänder, CE Mode A): [GSMA Deployment Map](https://www.gsma.com/solutions-and-impact/technologies/internet-of-things/map_points/germany/), [Telekom IoT Hub](https://hub.iot.telekom.com/docs/device-to-cloud/general-info/lte-m-network-information/)
- Simbase-Preise: [simbase.com](https://simbase.com/best-iot-sim-card/germany); private Bestellung: [Traccar-Forum](https://www.traccar.org/forums/topic/iot-sim-for-europa-for-private-use/)
- Hologram-Preise: [hologram.io/pricing](https://hologram.io/pricing/)
- SIM7080G-Ströme: SIMCom-Datenblatt SIM7080G
- NAT- und Keep-Alive-Erfahrungen: Nordic DevZone (nRF91-Foren)
