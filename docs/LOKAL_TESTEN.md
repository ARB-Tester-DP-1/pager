# Das System lokal ausprobieren – ohne Hardware, ohne Raspberry Pi

Mit dieser Anleitung läuft das komplette System auf deinem eigenen PC:

```mermaid
flowchart LR
    B[Browser<br/>127.0.0.1:5000] -- Login, Senden --> W[Website<br/>server/web/app.py]
    W -- "pager/p01/alarm" --> M[(Mosquitto<br/>127.0.0.1:1883)]
    M --> S[Pager-Simulator<br/>tools/simulator]
    S -- "pager/p01/ack<br/>pager/p01/status" --> M
    M --> W
```

Der **Simulator** verhält sich wie der echte Pager: Er empfängt die Nachricht, erkennt doppelte `msg_id`, zeigt die Nachricht im Terminal an, quittiert und sendet regelmäßig einen Status mit simuliertem Akkustand. Später ersetzt der echte Pager den Simulator. Weil `lokal.conf` nur Verbindungen vom eigenen PC annimmt, läuft der Broker dafür auf dem Raspberry Pi, und die Website verbindet sich mit dessen Adresse; siehe [ANLEITUNG_C3, Schritt 1.8](ANLEITUNG_C3.md#schritt-18--pager-firmware-phase-1), Abschnitt „Mit der Website statt `mosquitto_pub`“.

Dauer: ca. 20–30 Minuten beim ersten Mal.

---

## 1. Was du brauchst

| Programm | Wofür | Download |
|---|---|---|
| **Python 3.10 oder neuer** | Website und Simulator | <https://www.python.org/downloads/> |
| **Mosquitto** | MQTT-Broker | <https://mosquitto.org/download/> |
| **Git** | Repository holen | <https://git-scm.com> (hast du für PlatformIO schon) |

**Windows, bei der Python-Installation:** Im ersten Fenster unbedingt **„Add python.exe to PATH“** ankreuzen. Sonst findet die Eingabeaufforderung `python` nicht.

---

## 2. Mosquitto starten

### Windows

Nach der Installation läuft Mosquitto meist schon als **Windows-Dienst**. Ab Version 2 nimmt er ohne eigene Einstellungen nur Verbindungen vom eigenen PC an und verlangt kein Passwort. Genau das brauchen wir zum Testen.

**Prüfen,** ob er läuft:
1. `Win + R` → `services.msc` → Eintrag **Mosquitto Broker** → Status „Wird ausgeführt“.
2. Falls nicht: Rechtsklick → **Starten**.

**Alternativ von Hand** (falls du den Dienst nicht willst): Dienst stoppen, dann im Repository-Ordner:

```bat
"C:\Program Files\mosquitto\mosquitto.exe" -v -c server\mosquitto\lokal.conf
```

Das Fenster offen lassen. Mit `-v` siehst du jede Verbindung und jede Nachricht.

### macOS

```bash
brew install mosquitto
mosquitto -v -c server/mosquitto/lokal.conf
```

### Linux

```bash
sudo apt install mosquitto mosquitto-clients
sudo systemctl stop mosquitto          # Dienst aus, damit Port 1883 frei ist
mosquitto -v -c server/mosquitto/lokal.conf
```

**Warum `lokal.conf`?** Die Datei lässt Verbindungen ohne Passwort zu, aber **nur** vom eigenen Rechner (`127.0.0.1`). Niemand im WLAN oder Internet kommt dran.

---

## 3. Website einrichten

Neues Terminal (Windows: Eingabeaufforderung oder PowerShell) im Repository-Ordner:

**Windows:**
```bat
cd server\web
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

**macOS / Linux:**
```bash
cd server/web
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

**Was passiert da?**

| Befehl | Bedeutung |
|---|---|
| `python -m venv venv` | legt eine eigene Python-Umgebung nur für dieses Projekt an, damit nichts mit anderen Programmen kollidiert |
| `activate` | schaltet sie ein, vorne im Terminal steht dann `(venv)` |
| `pip install -r requirements.txt` | installiert Flask (Webserver) und paho-mqtt |
| `.env` | Einstellungen der Website, für den lokalen Test passen die Vorgaben |

**Geheimen Schlüssel setzen** (für die Anmelde-Cookies):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Ausgabe kopieren und in `.env` bei `SECRET_KEY=` eintragen.

**Benutzer anlegen:**

```bash
python app.py create-user anna
```

Passwort zweimal eingeben, mindestens 10 Zeichen. Beim Tippen erscheint nichts, das ist normal.

**Website starten:**

```bash
python app.py
```

Im Browser öffnen: **<http://127.0.0.1:5000>** und anmelden.

---

## 4. Simulator starten

Drittes Terminal, im Repository-Ordner:

**Windows:**
```bat
cd tools\simulator
..\..\server\web\venv\Scripts\activate
python pager_sim.py --manuell
```

**macOS / Linux:**
```bash
cd tools/simulator
source ../../server/web/venv/bin/activate
python pager_sim.py --manuell
```

Der Simulator nutzt dieselbe Python-Umgebung wie die Website, weil er auch nur `paho-mqtt` braucht.

Ausgabe:
```
✔ verbunden mit 127.0.0.1:1883, höre auf pager/p01/alarm
```

**Optionen:**

| Option | Wirkung |
|---|---|
| *(keine)* | quittiert automatisch nach 3 s |
| `--manuell` | quittiert erst, wenn du im Terminal **Enter** drückst, wie Taster 1 am echten Pager |
| `--auto 10` | quittiert automatisch nach 10 s |
| `--keine-quittung` | quittiert nie, so lässt sich „Pager reagiert nicht“ testen |
| `--id p02` | spielt einen zweiten Pager (vorher in `.env` bei `PAGER_GERAETE=p01,p02` eintragen) |
| `--status 10` | sendet alle 10 s den Status statt alle 60 s |
| `--fenster` | zeigt den Pager als **eigenes Fenster** mit Display, LED und anklickbaren Tastern (siehe unten) |

**Als Fenster** (`--fenster`): Der Pager erscheint als kleines Gerät mit Display, wie der echte, und mit den Tastern 1 und 2. Kurz klicken oder die Tasten `1` und `2` drücken; gedrückt halten (1 s) ist der lange Druck. Bei einem Alarm blinkt die LED und das Gehäuse „vibriert“; unter Windows piept es im Tonmuster der Firmware (`--ohne-ton` schaltet das ab).

```bat
..\..\server\web\venv\Scripts\python.exe pager_sim.py --fenster
```

![Pager-Simulator als Fenster mit einer Einsatzmeldung](bilder/simulator-fenster.png)

Tkinter ist beim Python-Installer von python.org dabei. Unter Linux ggf. `sudo apt install python3-tk`.

Alle Optionen, Testszenarien und Interna: [Wiki: Simulator](wiki/Simulator.md).

---

## 5. Ausprobieren

| Test | Erwartung |
|---|---|
| Auf der Website eine Nachricht mit Priorität **hoch** senden | Im Simulator erscheint `📳 !!! ALARM !!!` mit dem Text |
| Im Simulator **Enter** drücken | `✔ quittiert`, auf der Website unter **Verlauf** steht „✔ quittiert · sim“ |
| Umlaute im Text (äöüß) | kommen richtig an |
| Seite **Geräte** | zeigt Akku (sinkt langsam), Signal, Firmware „sim-0.1.0“, zuletzt gesehen |
| Simulator mit `Strg + C` beenden, eine Nachricht senden, Simulator neu starten | Die Nachricht kommt nach dem Start an (persistente Sitzung) |
| Mosquitto beenden, Nachricht senden | Website meldet „Keine Verbindung zum MQTT-Broker“ bzw. „nicht gesendet“ |
| Text mit mehr als 160 Zeichen | wird abgelehnt |

**Mitlesen, was auf dem Broker passiert** (optional, viertes Terminal):

```bash
mosquitto_sub -h 127.0.0.1 -t 'pager/#' -v
```

Unter Windows liegt `mosquitto_sub.exe` im Mosquitto-Ordner; im Befehl dort die einfachen Anführungszeichen weglassen.

---

## 6. Typische Fehler

| Meldung | Ursache | Lösung |
|---|---|---|
| `python` wird nicht gefunden | Python nicht im PATH | Python neu installieren mit „Add to PATH“, oder `py` statt `python` |
| `venv\Scripts\activate` wird blockiert (PowerShell) | Skriptausführung gesperrt | Eingabeaufforderung (cmd) statt PowerShell nehmen |
| Simulator: `Connection refused` | Mosquitto läuft nicht | Schritt 2 |
| Mosquitto: `Address already in use` | Dienst läuft schon | Dienst nutzen oder stoppen, nicht beides |
| Website: „Formular abgelaufen“ | Seite war zu lange offen oder Server neu gestartet | Seite neu laden |
| Website zeigt „Keine Verbindung zum MQTT-Broker“ | Mosquitto nicht gestartet, falscher Host/Port in `.env` | Schritt 2, `.env` prüfen |
| Nachricht bleibt auf „gesendet“ | Simulator läuft nicht, falsche `--id`, oder `--keine-quittung` | Simulator-Fenster prüfen |

---

## 7. Und später?

| Jetzt (lokal) | Später (Phase 3) |
|---|---|
| Mosquitto auf dem PC, ohne Passwort, nur `127.0.0.1` | Mosquitto auf dem Server mit TLS und Benutzern (`server/mosquitto/mosquitto.conf`) |
| Website auf `127.0.0.1:5000` | Website hinter Nginx mit HTTPS |
| Simulator | echter Pager |

In der `.env` der Website werden dann nur `MQTT_HOST`, `MQTT_PORT`, `MQTT_USER`, `MQTT_PASSWORD`, `MQTT_CA` und `COOKIE_SECURE=1` geändert. Der Simulator kann auch gegen den echten Broker laufen:

```bash
python pager_sim.py --host pager.example.dyndns.org --port 8883 --user p01 --password ... --ca ca.crt
```
