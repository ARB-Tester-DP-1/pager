# Pager-Simulator

Der Simulator ist ein kleines Python-Programm, das sich **gegenüber dem Broker genau wie ein echter Pager verhält**. Damit lassen sich Website, Broker und das MQTT-Protokoll vollständig testen, bevor ein einziges Bauteil gelötet ist – und später jederzeit, ohne den echten Pager aus der Tasche zu nehmen.

| | |
|---|---|
| Datei | [`tools/simulator/pager_sim.py`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/simulator/pager_sim.py) |
| Tests | [`tools/simulator/test_pager_sim.py`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/simulator/test_pager_sim.py) |
| Abhängigkeit | `paho-mqtt` 2.x ([`requirements.txt`](https://github.com/ARB-Tester-DP-1/pager/blob/main/tools/simulator/requirements.txt)) |
| Python | 3.10 oder neuer |
| Firmware-Stand | `sim-0.1.0` |

---

## Inhalt

- [Wozu ein Simulator?](#wozu-ein-simulator)
- [So funktioniert er](#so-funktioniert-er)
- [Installation](#installation)
- [Starten](#starten)
- [Alle Optionen](#alle-optionen)
- [Als Fenster mit Tastern](#als-fenster-mit-tastern)
- [Was im Fenster erscheint](#was-im-fenster-erscheint)
- [Was der Simulator an den Broker schickt](#was-der-simulator-an-den-broker-schickt)
- [Testszenarien](#testszenarien)
- [Mehrere Pager gleichzeitig](#mehrere-pager-gleichzeitig)
- [Gegen den echten Broker (TLS)](#gegen-den-echten-broker-tls)
- [Mitlesen, was passiert](#mitlesen-was-passiert)
- [Simulator und echter Pager im Vergleich](#simulator-und-echter-pager-im-vergleich)
- [Aufbau des Codes](#aufbau-des-codes)
- [Erweitern](#erweitern)
- [Fehlersuche](#fehlersuche)

---

## Wozu ein Simulator?

| Ohne Simulator | Mit Simulator |
|---|---|
| Website und Broker lassen sich erst testen, wenn der Pager fertig ist | sofort, auf jedem PC |
| Bei einem Fehler unklar: Hardware, Firmware, Netz oder Server? | Server-Seite lässt sich unabhängig vom Pager prüfen |
| Für Tests mit mehreren Geräten braucht man mehrere Pager | beliebig viele Pager, je ein Fenster |
| Sonderfälle (Pager offline, keine Quittung, doppelte Nachricht) schwer nachzustellen | mit einem Schalter |

---

## So funktioniert er

```mermaid
flowchart LR
    W[Website] -- "pager/p01/alarm" --> M[(Mosquitto)]
    M -- Nachricht --> S
    subgraph S [Simulator p01]
        direction TB
        E[Empfang] --> D{msg_id<br/>bekannt?}
        D -- ja --> X[ignorieren]
        D -- nein --> A[Anzeige 📳]
        A --> Q[Quittung:<br/>automatisch / Enter / nie]
        T[Status-Takt] 
    end
    Q -- "pager/p01/ack" --> M
    T -- "pager/p01/status (retain)" --> M
    M --> W
```

**Ablauf einer Nachricht:**

```mermaid
sequenceDiagram
    participant W as Website
    participant M as Mosquitto
    participant S as Simulator p01
    S->>M: verbinden (Client-ID p01, persistente Sitzung)
    S->>M: abonnieren pager/p01/alarm (QoS 1)
    S->>M: Status (retain)
    W->>M: pager/p01/alarm {msg_id, prio, text}
    M->>S: Nachricht
    S->>S: prüfen: JSON? Objekt? msg_id? schon bekannt?
    S->>S: 📳 Anzeige im Terminal
    Note over S: nach 3 s / bei Enter
    S->>M: pager/p01/ack {msg_id, via: "sim", acked_at}
    M->>W: Quittung → „✔ quittiert · sim“
    loop alle 60 s
        S->>M: pager/p01/status {battery_v, battery_pct, rssi, lte, fw}
    end
```

---

## Installation

Der Simulator braucht nur `paho-mqtt`. Am einfachsten nutzt er die Python-Umgebung der Website mit, dort ist `paho-mqtt` schon installiert.

**Windows**
```bat
cd %USERPROFILE%\Projekte\pager\tools\simulator
..\..\server\web\venv\Scripts\activate
```

**macOS / Linux**
```bash
cd ~/Projekte/pager/tools/simulator
source ../../server/web/venv/bin/activate
```

**Eigene Umgebung** (falls die Website nicht eingerichtet ist):
```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Außerdem muss ein **MQTT-Broker** laufen, lokal z. B. Mosquitto – siehe [Schnellstart](Schnellstart.md).

---

## Starten

```bash
python pager_sim.py --manuell
```

Ausgabe bei Erfolg:

```
✔ verbunden mit 127.0.0.1:1883, höre auf pager/p01/alarm
```

Beenden mit **`Strg + C`**.

---

## Alle Optionen

| Option | Standard | Wirkung |
|---|---|---|
| `--id ID` | `p01` | Pager-ID. Bestimmt die Themen (`pager/<ID>/…`) und die MQTT-Client-ID |
| `--host HOST` | `127.0.0.1` | Adresse des Brokers |
| `--port PORT` | `1883` | Port des Brokers (mit TLS meist `8883`) |
| `--user NAME` | – | Benutzername am Broker |
| `--password PW` | – | Passwort am Broker |
| `--ca DATEI` | – | CA-Zertifikat; schaltet **TLS** ein |
| `--auto SEK` | `3` | automatisch quittieren nach so vielen Sekunden |
| `--manuell` | aus | erst quittieren, wenn im Fenster **Enter** gedrückt wird |
| `--keine-quittung` | aus | nie quittieren |
| `--status SEK` | `60` | Abstand der Statusmeldungen in Sekunden |
| `--lautlos` | aus | Piepser aus, nur Vibration (Kopfzeile zeigt `x`) |
| `--fenster` | aus | Pager als eigenes Fenster mit Display, LED und Tastern statt im Terminal |
| `--ohne-ton` | aus | im Fenster nicht piepen (Ton gibt es nur unter Windows) |

**Quittungsarten im Vergleich:**

| Aufruf | Verhalten | Entspricht beim echten Pager |
|---|---|---|
| `python pager_sim.py` | quittiert jede Nachricht nach 3 s | jemand drückt sofort Taster 1 |
| `python pager_sim.py --auto 20` | quittiert nach 20 s | jemand reagiert langsam |
| `python pager_sim.py --manuell` | quittiert bei Enter, die **älteste** offene Nachricht zuerst | Taster 1 |
| `python pager_sim.py --keine-quittung` | quittiert nie | niemand reagiert, Pager in der Schublade |

Wird `--manuell` ohne Tastatur gestartet (z. B. im Hintergrund oder mit umgeleiteter Eingabe), schaltet der Simulator selbst auf automatisches Quittieren um und meldet das.

**Beispiele:**

```bash
python pager_sim.py --id p02 --auto 10 --status 15
python pager_sim.py --host 192.168.178.50          # Broker auf einem anderen Rechner im Heimnetz
python pager_sim.py --keine-quittung --status 5
```

---

## Als Fenster mit Tastern

```bash
python pager_sim.py --fenster
```

![Pager-Simulator als Fenster mit einer Einsatzmeldung](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/simulator-fenster.png?raw=true)

Das Fenster verhält sich wie die Firmware:

| Was | Wie beim echten Pager |
|---|---|
| Display | OLED weiß auf schwarz, Kopfzeile invertiert mit Uhrzeit, Datum, `x` (lautlos), `!` (hoch), `▲`/`▼` (Seiten); 7 Zeilen à 21 Zeichen |
| Alarm | LED blinkt und das Gehäuse „vibriert“ 500 ms an / 500 ms aus, nach 60 s von selbst aus |
| Ton | unter Windows dieselben Tonfolgen wie die Firmware: Einsatz aufsteigend, Freitext auf und ab, „hoch“ alle 3 s, „normal“ alle 10 s; mit weichen Flanken (der echte Piezo klingt etwas härter); sonst nur das Symbol ♪ |
| Taster 1 kurz | Alarm aus und quittieren (`"via": "sim"`) |
| Taster 1 lang (1 s) | Display aus und wieder ein |
| Taster 2 kurz | nächste Seite; schaltet ein ausgeschaltetes Display ein |
| Taster 2 lang (1 s) | lautlos ein/aus |
| Mehrere Meldungen | nur die neueste ist offen, wie in der Firmware ([#45](https://github.com/ARB-Tester-DP-1/pager/issues/45)) |

Bedienung mit der Maus (klicken bzw. gedrückt halten) oder mit den Tasten `1` und `2` (halten = lang); `Esc` beendet. Die Logik steckt in `PagerZustand` (`tools/simulator/pager_fenster.py`) und ist ohne Fenster getestet (`test_pager_fenster.py`).

## Was im Fenster erscheint

| Ausgabe | Bedeutung |
|---|---|
| `✔ verbunden mit 127.0.0.1:1883, höre auf pager/p01/alarm` | Verbindung steht, Abo aktiv |
| `📳  !!! ALARM !!!   [20261221-0001]` + Text | neue Nachricht mit Priorität **hoch** |
| `📳  Neue Nachricht   [20261221-0002]` + Text | neue Nachricht mit Priorität **normal** |
| `Enter drücken zum Quittieren` | nur mit `--manuell` |
| `✔ quittiert 20261221-0001` | Quittung wurde gesendet |
| `(nichts zu quittieren)` | Enter gedrückt, aber keine offene Nachricht |
| `· 20261221-0001 schon bekannt, ignoriert` | doppelte Nachricht (gleiche `msg_id`) erkannt |
| `⚠ ungültige Nachricht verworfen: b'…'` | kein JSON, kein Objekt oder keine `msg_id` |
| `… Verbindung getrennt (…), verbinde neu` | Broker weg; der Simulator versucht es alle 1–30 s erneut |
| `✖ Verbindung abgelehnt: …` | falscher Benutzer/Passwort, ACL, oder TLS-Problem |
| `Keine Tastatureingabe möglich – quittiere ab jetzt automatisch` | `--manuell` ohne Tastatur |

---

## Was der Simulator an den Broker schickt

Genau die Formate aus dem [MQTT-Protokoll](MQTT-Protokoll.md).

**Quittung** – `pager/<id>/ack`, QoS 1, ohne retain:

```json
{"msg_id": "20261221-0001", "via": "sim", "acked_at": "2026-12-21T17:48:23+01:00"}
```

`via` ist immer `sim`. So erkennt man im Verlauf der Website sofort, dass die Quittung vom Simulator kam.

**Status** – `pager/<id>/status`, QoS 0, **retain**:

```json
{"battery_v": 4.19, "battery_pct": 98, "rssi": -85, "lte": false, "fw": "sim-0.1.0"}
```

| Feld | Wie der Simulator ihn erzeugt |
|---|---|
| `battery_pct` | startet bei 100 % und sinkt **vor jeder** Statusmeldung um 0,5 % (nie unter 0); die erste Meldung zeigt daher 99 % |
| `battery_v` | linear aus dem Prozentwert: 3,3 V + 0,9 V × Prozent / 100 |
| `rssi` | fest −85 dBm |
| `lte` | fest `false` |
| `fw` | `sim-0.1.0` |

Die erste Statusmeldung geht direkt nach dem Verbinden raus, danach im Abstand von `--status` Sekunden. Mit dem Standard (60 s) sinkt der simulierte Akku also um 30 % pro Stunde – deutlich schneller als in echt, damit man auf der Website eine Veränderung sieht.

**Verbindung:**

| Einstellung | Wert | Wirkung |
|---|---|---|
| Client-ID | = Pager-ID (`p01`) | der Broker erkennt den „gleichen“ Pager nach einem Neustart wieder |
| Clean Session | `false` (persistente Sitzung) | Nachrichten, die ankommen, während der Simulator aus ist, werden beim nächsten Start nachgeliefert |
| Abo | `pager/<id>/alarm`, QoS 1 | Zustellung mindestens einmal |
| Keep-Alive | 60 s | |
| Neuverbindung | automatisch, 1 s bis 30 s Abstand | |

> **Achtung:** Zwei Programme mit derselben Client-ID werfen sich am Broker gegenseitig raus. Nie zwei Simulatoren mit derselben `--id` starten – und später nicht Simulator und echten Pager mit derselben ID.

---

## Testszenarien

Jedes Szenario mit Website, Broker und Simulator wie im [Schnellstart](Schnellstart.md).

### 1. Normalfall

| Schritt | Erwartung |
|---|---|
| Simulator: `python pager_sim.py --manuell` | `✔ verbunden …` |
| Website: Nachricht an `p01`, Priorität **hoch** | Simulator: `📳 !!! ALARM !!!` mit Text |
| Simulator: Enter | `✔ quittiert …` |
| Website → Verlauf | „✔ quittiert“, darunter Uhrzeit und `sim` |

### 2. Priorität normal

| Schritt | Erwartung |
|---|---|
| Nachricht mit Priorität **normal** | Simulator zeigt `Neue Nachricht` statt `!!! ALARM !!!` |
| Verlauf | ohne rotes `!` neben dem Gerät |

### 3. Umlaute und Sonderzeichen

| Schritt | Erwartung |
|---|---|
| Text `Übung Gerätehaus – 19:30 Uhr, Größe XL` | kommt unverändert an |

### 4. Pager offline, Nachricht wird nachgeliefert

| Schritt | Erwartung |
|---|---|
| Simulator mit `Strg + C` beenden | |
| Website: Nachricht senden | Verlauf: „gesendet“ |
| Simulator wieder starten | Nachricht erscheint sofort nach `✔ verbunden`, wird quittiert |
| Verlauf | jetzt „✔ quittiert“ |

Prüft die **persistente Sitzung** und **QoS 1**.

### 5. Niemand reagiert

| Schritt | Erwartung |
|---|---|
| `python pager_sim.py --keine-quittung` | |
| Nachricht senden | Simulator zeigt sie an |
| Verlauf | bleibt dauerhaft auf „gesendet“ |

### 6. Doppelte Nachricht

Die Website vergibt immer neue `msg_id`. Eine doppelte Nachricht lässt sich daher nur von Hand erzeugen (siehe [Mitlesen](#mitlesen-was-passiert)):

```bat
"C:\Program Files\mosquitto\mosquitto_pub.exe" -t pager/p01/alarm -q 1 -m "{\"msg_id\":\"test-1\",\"text\":\"eins\"}"
"C:\Program Files\mosquitto\mosquitto_pub.exe" -t pager/p01/alarm -q 1 -m "{\"msg_id\":\"test-1\",\"text\":\"nochmal\"}"
```

Erwartung: erste Nachricht wird angezeigt, zweite mit `· test-1 schon bekannt, ignoriert`.

### 7. Kaputte Nachricht

```bat
"C:\Program Files\mosquitto\mosquitto_pub.exe" -t pager/p01/alarm -m "kein json"
```

Erwartung: `⚠ ungültige Nachricht verworfen`, der Simulator läuft weiter.

### 8. Broker fällt aus

| Schritt | Erwartung |
|---|---|
| Mosquitto-Dienst stoppen (`services.msc` → Mosquitto → Beenden) | Simulator: `… Verbindung getrennt`; Website: roter Hinweis „Keine Verbindung zum MQTT-Broker“ |
| Nachricht senden | Website: „Broker nicht erreichbar, Nachricht nicht gesendet“ |
| Dienst wieder starten | beide verbinden sich von selbst neu |

### 9. Akku und Geräteseite

| Schritt | Erwartung |
|---|---|
| `python pager_sim.py --status 5` | |
| Website → Geräte, mehrmals neu laden | Akku sinkt alle 5 s um 0,5 %, „zuletzt gesehen“ aktualisiert sich |

---

## Mehrere Pager gleichzeitig

1. In `server/web/.env` die Geräte eintragen und die Website neu starten:
   ```
   PAGER_GERAETE=p01,p02,p03
   ```
2. Pro Pager ein eigenes Fenster:
   ```bash
   python pager_sim.py --id p01 --manuell
   python pager_sim.py --id p02 --auto 5
   python pager_sim.py --id p03 --keine-quittung
   ```
3. Auf der Website im Auswahlfeld den Empfänger wählen. Nur das passende Fenster reagiert – die ACL-Logik „jeder Pager nur seine Themen“ lässt sich so nachvollziehen.

---

## Gegen den echten Broker (TLS)

Ab [Phase 3](Server-und-Broker.md) läuft der Broker mit TLS und Benutzern. Der Simulator kann sich wie ein echter Pager anmelden:

```bash
python pager_sim.py --host pager.example.dyndns.org --port 8883 \
    --user p01 --password "…" --ca ca.crt
```

| Was | Hinweis |
|---|---|
| `--ca` | das **CA-Zertifikat** (`ca.crt`), nicht das Server-Zertifikat |
| `--host` | muss zum Namen im Server-Zertifikat passen, sonst schlägt die TLS-Prüfung fehl |
| Benutzer | braucht laut ACL Leserechte auf `pager/<id>/alarm` und Schreibrechte auf `ack` und `status` |
| Passwort | in der Kommandozeile im Verlauf sichtbar; auf gemeinsam genutzten Rechnern vermeiden |

So lässt sich nach dem Einrichten des Servers prüfen, ob Zertifikate, Benutzer und Portfreigabe stimmen – bevor der echte Pager ins Spiel kommt.

---

## Mitlesen, was passiert

Alles, was über den Broker läuft, in einem eigenen Fenster anzeigen:

**Windows**
```bat
"C:\Program Files\mosquitto\mosquitto_sub.exe" -t pager/# -v
```

**macOS / Linux**
```bash
mosquitto_sub -h 127.0.0.1 -t 'pager/#' -v
```

Beispielausgabe:

```
pager/p01/status {"battery_v": 4.2, "battery_pct": 99, "rssi": -85, "lte": false, "fw": "sim-0.1.0"}
pager/p01/alarm {"msg_id": "20261221-0001", "time": "…", "prio": "hoch", "text": "Testalarm äöü"}
pager/p01/ack {"msg_id": "20261221-0001", "via": "sim", "acked_at": "2026-12-21T17:48:23+01:00"}
```

Unter Windows können Umlaute in diesem Fenster falsch aussehen, weil die Konsole einen alten Zeichensatz nutzt. Abhilfe: vorher `chcp 65001` eingeben. Die Nachricht selbst ist korrekt, im Simulator und auf der Website erscheinen die Umlaute richtig.

---

## Simulator und echter Pager im Vergleich

| Eigenschaft | Simulator | Echter Pager (Firmware) |
|---|---|---|
| Themen, Nachrichtenformat | identisch | identisch |
| Doppelerkennung | letzte 20 `msg_id` | letzte 20 `msg_id` |
| Ungültige Nachrichten | verwerfen | verwerfen |
| Client-ID / persistente Sitzung | Pager-ID / ja | Pager-ID / ja |
| Quittung `via` | `sim` | `wlan`, `lte` oder `funk` |
| Quittungsfelder | `msg_id`, `via`, `acked_at` | Phase 1: `msg_id`, `via` |
| Alarm | Text im Terminal | Motor, LED, OLED |
| Alarm-Ende nach 60 s | nein | ja |
| Status | alle `--status` s, simulierter Akku | geplant alle 30 min, echter Akku |
| Quittung ohne Netz zwischenspeichern | nein | geplant (Phase 3) |
| Funkweg 433 MHz | nein | ab Phase 4 |
| Stromsparen, Schlafmodi | nein | ja |

Der Simulator prüft also die **Server-Seite und das Protokoll**. Hardware, Funk und Stromverbrauch prüft nur der echte Pager.

---

## Aufbau des Codes

```mermaid
classDiagram
    class Simulator {
        args
        thema_alarm / thema_ack / thema_status
        doppelt : Doppelerkennung
        offen : Queue
        akku : float
        on_connect()
        on_disconnect()
        on_message()
        quittieren(n)
        status_senden()
        status_schleife()
        run()
    }
    class Doppelerkennung {
        ids : deque(maxlen=20)
        schon_bekannt(msg_id) bool
    }
    Simulator --> Doppelerkennung
```

| Baustein | Aufgabe |
|---|---|
| `nachricht_pruefen(payload)` | JSON lesen; gibt das Objekt zurück oder `None` bei kaputten Daten, Nicht-Objekten oder fehlender `msg_id`; setzt Standardwerte für `text` und `prio` |
| `Doppelerkennung` | merkt sich die letzten *n* IDs (Standard 20) in einer `deque`; ältere fallen heraus – genau wie in der Firmware |
| `Simulator.on_message` | prüfen → doppelt? → anzeigen → je nach Modus Timer starten oder in die Warteschlange legen |
| `Simulator.quittieren` | Quittung mit QoS 1 senden |
| `Simulator.status_schleife` | eigener Hintergrund-Thread; sendet den Status im Takt, auch während auf Enter gewartet wird |
| `Simulator.run` | Verbindung im Hintergrund (`loop_start`), Hauptschleife für Tastatur bzw. Warten, sauberes Beenden bei `Strg + C` |
| `argumente()` | Kommandozeilenoptionen |

**Nebenläufigkeit:** paho-mqtt verarbeitet Nachrichten in einem eigenen Thread. Automatische Quittungen laufen über `threading.Timer`, der Status über einen eigenen Thread, die Tastatur im Hauptthread. Offene Nachrichten für `--manuell` liegen in einer thread-sicheren `queue.Queue`.

**Tests** (`python -m pytest -q` im Ordner `tools/simulator`, läuft auch in der CI):

| Test | Prüft |
|---|---|
| `test_doppelerkennung` | erkennt Wiederholungen; nach 3 neuen IDs ist eine alte vergessen (bei `n=3`) |
| `test_nachricht_pruefen` | gültige Nachricht, JSON-Liste, kaputtes JSON, fehlende `msg_id` |

---

## Erweitern

| Idee | Wo ansetzen |
|---|---|
| `received_at` in der Quittung mitsenden | in `on_message` die Empfangszeit merken, in `quittieren` ergänzen |
| Funkweg simulieren (`via: "funk"`) | Option `--via`, in `quittieren` verwenden |
| zufällige Ausfälle (Netz weg) | Option `--ausfall SEK`, im Hintergrund `disconnect()`/`reconnect()` |
| realistischer Akku | Verbrauch pro Nachricht und pro Stunde statt pro Statusmeldung |
| Alarm-Ende nach 60 s wie die Firmware | Timer in `on_message`, offene Nachricht als „verpasst“ markieren |
| Lasttest | viele Simulatoren per Skript starten, z. B. `p01` … `p50` |

Neue Funktionen bitte mit Test in `test_pager_sim.py` ergänzen, siehe [Mitwirken](Mitwirken.md).

---

## Fehlersuche

| Problem | Ursache | Lösung |
|---|---|---|
| `ModuleNotFoundError: No module named 'paho'` | Python-Umgebung nicht aktiv | `venv\Scripts\activate` bzw. `source venv/bin/activate`, vorne muss `(venv)` stehen |
| `ConnectionRefusedError` / nichts passiert nach dem Start | Broker läuft nicht | Mosquitto starten (Windows: Dienst prüfen mit `sc query mosquitto`) |
| `✖ Verbindung abgelehnt: Not authorized` | Broker verlangt Login | `--user` / `--password` angeben oder lokal `lokal.conf` verwenden |
| TLS-Fehler (`certificate verify failed`) | falsche CA, Host passt nicht zum Zertifikat, Uhrzeit falsch | richtige `ca.crt`, `--host` = Name im Zertifikat |
| Simulator fliegt immer wieder raus | zweites Programm mit derselben Client-ID | jede `--id` nur einmal verwenden |
| Nachricht kommt nicht an | falsche `--id` oder Website sendet an anderes Gerät | Auswahlfeld auf der Website prüfen |
| Verlauf bleibt auf „gesendet“ | `--keine-quittung`, oder Website nicht mit dem Broker verbunden | Simulator-Modus prüfen; roter Hinweis auf der Website? |
| Emojis erscheinen als Kästchen | alte Konsole oder Schriftart | Windows Terminal verwenden; die Funktion ist davon nicht betroffen |
| Umlaute in `mosquitto_sub` sehen falsch aus (Windows) | Konsole nutzt einen alten Zeichensatz | vorher `chcp 65001` eingeben; an der Nachricht selbst ist nichts falsch |
