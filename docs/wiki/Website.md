# Website

Web-Oberfläche zum Senden von Nachrichten und Verfolgen der Quittungen. Code: [`server/web/`](https://github.com/ARB-Tester-DP-1/pager/tree/main/server/web).

## Funktionen

| Seite | Pfad | Funktion |
|---|---|---|
| Anmelden | `/login` | Benutzername + Passwort |
| Senden | `/` | Reiter **Einsatz** (geordnet: Gruppe, Stufe/Stichwort, Ort, Beschreibung, Zusatz; Stufe und Ort Pflicht) oder **Freitext** (bis 160 Zeichen, Zeilenumbrüche erlaubt). Daneben eine Live-Vorschau des Pager-Displays (Kopfzeile + 7 Zeilen à 21 Zeichen, eine Box je Seite) mit Zähler; zeigt die letzten 5 Nachrichten |
| Verlauf | `/verlauf` | letzte 200 Nachrichten mit Status „gesendet“ / „✔ quittiert“, Zeit und Weg der Quittung |
| Geräte | `/geraete` | je Pager: online/offline, Alter der letzten Meldung, Akku (rot unter 20 %), Signal, Weg (WLAN/LTE-M), Firmware. Darunter: Gerät anlegen, umbenennen, löschen |
| Benutzer | `/benutzer` | Benutzer anlegen und löschen, eigenes Passwort ändern |
| Abmelden | `POST /logout` | Sitzung beenden |

**Einsatzmeldung:** Jedes Feld wird eine eigene Zeile auf dem Pager, die Gruppe bekommt einen Doppelpunkt. Leere Felder fallen weg. Die Felder bieten die zuletzt benutzten Werte als Vorschlag an (aus den eigenen gesendeten Meldungen, nichts ist fest vorgegeben). Priorität steht bei Einsätzen auf „hoch“.

**Online/offline:** Der Pager meldet sich alle 30 min. Kam länger als 65 min (zwei verpasste Meldungen + 5 min) nichts, steht er auf „offline“.

**Geräte verwalten:** Die ID muss genau der `PAGER_ID` in `secrets.h` entsprechen (1–16 Zeichen, `a–z`, `0–9`, `_`, `-`), weil sie Teil des MQTT-Themas ist. Ein Gerät mit Nachrichten im Verlauf lässt sich nicht löschen, damit der Verlauf vollständig bleibt. Meldet sich ein unbekannter Pager mit gültiger ID, wird er automatisch angelegt.

**Benutzer und Rollen:** Alle Benutzer dürfen Meldungen senden und das eigene Passwort ändern. Benutzer anlegen, löschen und zu Administratoren machen dürfen nur **Administratoren**. Der erste Benutzer und jeder über `create-user` angelegte ist Administrator; mindestens einer bleibt immer. Namen sind ohne Rücksicht auf Groß- und Kleinschreibung eindeutig („Anna“ neben „anna“ geht nicht). Den eigenen Zugang kann man nicht löschen. Ein gelöschter Benutzer verliert sofort den Zugang, auch wenn er noch angemeldet ist.

**Zustand einer Meldung:** Jede Meldung wird **zuerst gespeichert** (eigene `msg_id` für jeden Versuch, vergeben in einer Datenbank-Transaktion) und dann gesendet.

| Zustand im Verlauf | Bedeutung |
|---|---|
| nicht gesendet | Broker war nicht erreichbar, die Meldung wurde nicht abgeschickt und wird auch nicht nachgesendet |
| wartet | an den MQTT-Client übergeben, der Broker hat noch nicht bestätigt (z. B. Verbindung brach genau beim Senden ab). Solange die Website läuft, sendet der MQTT-Client nach dem Neuverbinden selbst nach. Seine Warteschlange liegt aber nur im Speicher: Nach einem Neustart der Website werden „wartet“-Meldungen, die jünger als 10 min sind, mit derselben `msg_id` erneut gesendet (der Pager erkennt Doppelte), ältere werden „nicht gesendet“. |
| offen | der Broker hat die Meldung angenommen (PUBACK), der Pager hat noch nicht quittiert |
| quittiert | Quittung vom Pager ist da, mit Zeit und Weg |

Nach dem Senden wartet die Website bis zu 1 s auf die Bestätigung des Brokers. Nur dann meldet sie „Gesendet“, sonst „Übergeben, warte auf Bestätigung“. Nachgesendet werden nach einem Neustart nur Meldungen, die vor dem Start angelegt und noch nicht quittiert wurden; das Alter wird als Zeitpunkt verglichen, damit die Zeitumstellung nicht stört. Liegt eine Meldung mehr als 2 min „in der Zukunft“, stimmte die Uhr nicht (der Pi hat keine Uhrenbatterie); sie wird dann nicht nachgesendet, sondern „nicht gesendet“. Der Dienst startet deshalb erst nach dem Zeitabgleich (`time-sync.target`, höchstens 2 min Wartezeit). Ist die Uhr danach noch nicht abgeglichen (keine Datei `/run/systemd/timesync/synchronized`), wird gar nicht nachgesendet: Die Meldungen werden „nicht gesendet“. Ohne `systemd-timesyncd` (z. B. lokal unter Windows) entfällt die Prüfung.

**Kaputte Daten vom Pager:** Quittungen und Status werden geprüft (Größe bis 2 KB, `msg_id` im Format `JJJJMMTT-NNNN`, nur bekannte Statusfelder mit passendem Typ). Ungültiges wird protokolliert und verworfen. Ein Fehler beim Verarbeiten beendet nie die MQTT-Verbindung; ist die Datenbank kurz gesperrt, werden das Speichern einer Broker-Bestätigung, einer Quittung oder eines Status und das Nachsenden nach dem Start wiederholt (bis gut 8 min). Wiederholt wird der Reihe nach in einer einzigen Warteschlange (höchstens 1000 Aufträge, ein Thread); solange dort etwas wartet, stellen sich neue Meldungen hinten an, damit ein alter Status nie einen neueren überschreibt. Gespeichert wird die Zeit des Empfangs, nicht die des Speicherns. Quittungen bestätigt die Website beim Broker erst, wenn sie gespeichert (oder als kaputt verworfen) sind; endet die Website vorher, liefert der Broker sie nach dem Neustart erneut. Je Pager wartet höchstens der neueste Status; ist die Schlange voll, wird ein alter Status geopfert, keine Quittung. Nur kaputte Daten werden verworfen. Die Anzeige „Broker verbunden“ prüft auch, ob der MQTT-Thread noch läuft.

**Status vom Broker gespeichert (retain):** Beim Verbinden liefert der Broker den zuletzt gespeicherten Status jedes Pagers. Die Werte (Akku usw.) werden übernommen, „zuletzt gesehen“ ändert sich dadurch aber nicht. Sonst stünde ein seit Wochen stiller Pager nach jedem Neustart der Website eine Stunde lang auf „online“.

**Aussehen:** hell und schlicht wie eine kommunale Webseite: Schrift Barlow Condensed (SIL Open Font License, lokal in `static/fonts/` eingebunden, keine Anfragen an Google Fonts), Überschriften in Versalien, warme Grautöne, gedecktes Rot als Akzent. Die Display-Vorschau ist einem LCD-Meldeempfänger nachempfunden. Aufbau jeder Seite: Servicezeile (Broker-Status, angemeldeter Benutzer, Abmelden), Kopf mit Hauptmenü, Seitentitel mit Brotkrumen und kurzer Einleitung, Inhalt, Fußzeile. Der Verlauf lädt sich alle 30 s neu und zeigt, nach welcher Zeit und über welchen Weg quittiert wurde. Auf dem Handy werden Tabellenzeilen untereinander dargestellt. Kein Wappen, Logo oder Name einer echten Gemeinde.

Die Oberfläche passt sich an Handy-Bildschirme an. Ist der Broker nicht erreichbar, zeigt jede Seite einen roten Hinweis, und Nachrichten werden nicht als gesendet gespeichert.

## Aufbau

```mermaid
flowchart LR
    R[Browser] -->|HTTP| F[Flask-Routen]
    F --> D[(SQLite<br/>pager.db)]
    F -->|publish| Q[MqttBruecke]
    Q <-->|paho-mqtt| M[(Mosquitto)]
    Q -->|ack, status| D
```

| Baustein | Aufgabe |
|---|---|
| `create_app()` | baut die Flask-App; für Tests kann ein Ersatz-MQTT-Objekt übergeben werden |
| `MqttBruecke` | Verbindung zum Broker im Hintergrund, abonniert `pager/+/ack` und `pager/+/status` |
| `verarbeite_eingang()` | prüft Quittungen und Status und schreibt sie in die Datenbank, verwirft ungültige Daten |
| `meldung_anlegen()` | vergibt die `msg_id` (`JJJJMMTT-NNNN`, laufend pro Tag) und speichert die Meldung in einer Transaktion |
| `wartende_uebernehmen()` | wählt nach einem Neustart die nachzusendenden Meldungen aus |

## Datenbank

| Tabelle | Spalten |
|---|---|
| `benutzer` | `id`, `name`, `pw_hash`, `admin` |
| `sitzungen` | `token`, `name`, `erstellt` (eine Zeile je angemeldetem Browser) |
| `geraete` | `id` (z. B. `p01`), `bezeichnung`, `status_json`, `zuletzt` |
| `nachrichten` | `msg_id`, `geraet`, `prio`, `text`, `absender`, `gesendet`, `quittiert`, `via`, `einsatz_json`, `zustand` |

## Konfiguration (`server/web/.env`)

| Variable | Standard | Bedeutung |
|---|---|---|
| `SECRET_KEY` | zufällig bei jedem Start | Schlüssel für Sitzungs-Cookies, **fest setzen** (mind. 32 Zeichen, z. B. `python -c "import secrets; print(secrets.token_hex(32))"`), sonst ist man nach jedem Neustart abgemeldet. Der Beispielwert `bitte-aendern` und zu kurze Werte werden beim Start **abgelehnt**, weil man damit Anmelde-Cookies fälschen könnte. |
| `PAGER_GERAETE` | `p01` | Geräte, kommagetrennt |
| `PAGER_DB` | `server/web/pager.db` | Pfad der Datenbank |
| `PAGER_ZEITABGLEICH` | `auto` | `aus` schaltet die Prüfung auf den Zeitabgleich vor dem Nachsenden ab (für Systeme ohne `systemd-timesyncd`, die trotzdem `/run/systemd/timesync` haben) |
| `TRUSTED_PROXY` | `127.0.0.1` | Adresse von Nginx; nur von dort wird `X-Forwarded-For` übernommen (nur bei `app.py serve`) |
| `MQTT_HOST`, `MQTT_PORT` | `127.0.0.1`, `1883` | Broker |
| `MQTT_USER`, `MQTT_PASSWORD` | – | Zugang (ab Phase 3: Benutzer `web`) |
| `MQTT_CA` | – | CA-Zertifikat, schaltet TLS ein |
| `MQTT_CLIENT_ID` | `web` | feste Client-ID für die persistente Sitzung |
| `COOKIE_SECURE` | `0` | hinter HTTPS **auf `1` setzen** (`app.py serve` warnt sonst) |
| `WEB_HOST`, `WEB_PORT` | `127.0.0.1`, `5000` | Adresse des Entwicklungsservers |

## Befehle

```bash
python app.py create-user <name>     # ersten Benutzer anlegen (Passwort mind. 10 Zeichen), weitere dann im Browser
python app.py                         # Entwicklung (Flask-Server, nur lokal)
python app.py serve                   # Betrieb: Waitress, genau EIN Prozess
python -m pytest server/web/tests     # Tests
```

## Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| Passwörter | nur als Hash (Werkzeug, PBKDF2/scrypt) |
| CSRF | Token in jedem Formular, Vergleich mit `compare_digest` |
| Sitzung | HttpOnly, SameSite=Lax, Secure hinter HTTPS. Jede Anmeldung bekommt einen Eintrag in `sitzungen`; Abmelden löscht ihn, ein Passwortwechsel beendet alle anderen Sitzungen des Benutzers (auch eine, deren Login gerade parallel läuft), nach 12 h ist man abgemeldet. Ein kopiertes Cookie gilt danach nicht mehr |
| Weiterleitung nach Login | nur auf eigene Pfade aus einer festen Zeichenauswahl (kein Tab, CR, LF, `\`, kein `//` am Anfang) |
| Anfragegröße | höchstens 64 KB (HTTP 413) |
| Eingaben | Gerät muss existieren, Priorität aus fester Liste, Textlänge begrenzt, Geräte-IDs und Benutzernamen nur mit erlaubten Zeichen, Jinja-Autoescape |
| Passwort ändern | nur mit dem bisherigen Passwort; falsche Versuche zählen wie beim Login (nach 5: HTTP 429); zwei gleichzeitige Wechsel: nur der erste gilt |
| Passwortraten | jeder Versuch zählt schon vor der Prüfung (auch parallele), Benutzername auf 64 Zeichen gekürzt; auch unbekannte Namen werden gegen einen Ersatz-Hash geprüft, damit die Antwortzeit nicht verrät, ob es den Namen gibt; nach 5 Fehlversuchen für denselben Namen von derselben Adresse 15 min gesperrt, zusätzlich nach 20 Fehlversuchen einer Adresse über alle Namen (vor der Hash-Prüfung, gegen wechselnde Fantasienamen); Versuche, die schon die Namenssperre abweist, zählen für die Adresse nicht (HTTP 429); Zähler nur im Speicher. Hinter Nginx kommt die Adresse aus `X-Forwarded-For`, das Waitress nur von `TRUSTED_PROXY` (Standard `127.0.0.1`) annimmt; Nginx muss den Kopf mit `$remote_addr` überschreiben |
| Rollen | Benutzerverwaltung nur für Administratoren (HTTP 403 sonst) |
| Schlüssel | unsicherer `SECRET_KEY` verhindert den Start |
| Eingehende MQTT-Daten | nur Themen `ack`/`status`, gültige Geräte-IDs, geprüfte Felder und Typen, höchstens 2 KB |

## Betrieb auf dem Server

Entwicklungsserver (`python app.py`) nur lokal. Im Betrieb `python app.py serve` (Waitress, 4 Threads) hinter **Nginx mit HTTPS** und als **systemd-Dienst**. **Nur ein Prozess starten:** Der MQTT-Client hat eine feste Client-ID mit persistenter Sitzung (`MQTT_CLIENT_ID`, Standard `web`); zwei Prozesse mit derselben ID werfen sich gegenseitig vom Broker, siehe [ANLEITUNG_C3, 3C – Website](https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/ANLEITUNG_C3.md#3c--website). Lokal ausprobieren: [Schnellstart](Schnellstart.md).
