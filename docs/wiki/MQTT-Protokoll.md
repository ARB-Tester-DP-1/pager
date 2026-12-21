# MQTT-Protokoll

Themen, Nachrichtenformate und Zustellregeln zwischen Website, Pager und Funksender. Diese Seite ist die verbindliche Schnittstellenbeschreibung.


| Thema | Richtung | QoS | Retain | Inhalt |
|---|---|---|---|---|
| `pager/<id>/alarm` | Server → Pager, Sender | 1 | nein | neue Nachricht |
| `pager/<id>/ack` | Pager → Server | 0 (Firmware), 1 (Simulator) | nein | Quittung |
| `pager/<id>/status` | Pager → Server | 0 | ja | Akku, Signal, Weg |
| `sender/status` | Sender → Server | 0 | ja | Status der Funksendeeinheit |

**Nachricht** (`pager/p01/alarm`):

```json
{
  "msg_id": "20261221-0001",
  "time": "2026-12-21T02:40:00+01:00",
  "prio": "hoch",
  "text": "Testnachricht"
}
```

**Einsatzmeldung** (geordnet, Beispiel mit erfundenen Daten):

```json
{
  "msg_id": "20261221-0002",
  "time": "2026-12-21T21:00:00+01:00",
  "prio": "hoch",
  "text": "Gemeinde Musterstadt:\nB2 Brand 2 Zimmerbrand\nMusterstraße 1\nMehrfamilienhaus\nkeine Personen in Gefahr",
  "einsatz": {
    "gruppe": "Gemeinde Musterstadt",
    "stufe": "B2 Brand 2 Zimmerbrand",
    "ort": "Musterstraße 1",
    "beschreibung": "Mehrfamilienhaus",
    "zusatz": "keine Personen in Gefahr"
  }
}
```

Auf dem Display (Kopfzeile invertiert, dann 7 Zeilen à 21 Zeichen; längere Meldungen werden mit Taster 2 geblättert, ▲▼ in der Kopfzeile zeigen weitere Seiten an):

```
21:00 21.12.     !
Gemeinde Musterstadt:
B2 Brand 2
Zimmerbrand
Musterstraße 1
Mehrfamilienhaus
keine Personen in
Gefahr
```

**Quittung** (`pager/p01/ack`):

```json
{
  "msg_id": "20261221-0001",
  "via": "lte",
  "received_at": "2026-12-21T02:40:05+01:00",
  "acked_at": "2026-12-21T02:40:12+01:00"
}
```

**Status** (`pager/p01/status`):

```json
{
  "battery_v": 3.92,
  "battery_pct": 78,
  "rssi": -85,
  "lte": true,
  "fw": "0.1.0"
}
```

> **QoS der Quittung:** PubSubClient, die MQTT-Bibliothek der Firmware, kann nur mit QoS 0 senden. Eine Quittung, die unterwegs verloren geht, wird deshalb vom Broker nicht wiederholt. Geplant ist, dass der Pager unbestätigte Quittungen speichert und erneut sendet, bis die Website sie sieht ([#23](https://github.com/ARB-Tester-DP-1/pager/issues/23)). Bis dahin zeigt die Website eine Meldung ohne Quittung als „offen“.

**Begriffe:**
- **QoS 1:** Der Broker wiederholt die Nachricht, bis der Empfänger den Empfang bestätigt. Doppelte Zustellung ist möglich, deshalb die Prüfung der `msg_id`.
- **Persistente Sitzung** (`clean session = false`): Der Broker merkt sich Nachrichten für den Pager, solange dieser offline ist, und liefert sie nach.
- **Retain:** Der Broker speichert die letzte Nachricht des Themas und gibt sie jedem neuen Abonnenten sofort. Sinnvoll für Status, nicht für Alarme.

## Felder im Detail

**Nachricht (`pager/<id>/alarm`)**

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `msg_id` | Text | ja | eindeutig, Format `JJJJMMTT-NNNN` (laufende Nummer pro Tag) |
| `time` | ISO 8601 | nein | Sendezeit mit Zeitzone |
| `prio` | `normal` \| `hoch` | nein, Standard `normal` | steuert Vibrationsmuster |
| `text` | Text, UTF-8 | ja | max. 160 Zeichen, Zeilenumbrüche als `\n` (beginnen auf dem Display eine neue Zeile). Über Funk gleiche Länge |
| `einsatz` | Objekt | nein | nur bei geordneten Einsatzmeldungen: `gruppe`, `stufe`, `ort`, `beschreibung`, `zusatz` (leere Felder fehlen). `text` enthält dieselben Angaben schon fertig, eine Zeile je Feld. Pager, die `einsatz` nicht kennen, zeigen einfach `text` |

**Quittung (`pager/<id>/ack`)**

| Feld | Typ | Pflicht | Bedeutung |
|---|---|---|---|
| `msg_id` | Text | ja | quittierte Nachricht |
| `via` | `wlan` \| `lte` \| `funk` \| `sim` | ja | Empfangsweg (`sim` = Simulator) |
| `received_at` | ISO 8601 | nein | Empfangszeit |
| `acked_at` | ISO 8601 | nein | Zeit des Tastendrucks; fehlt sie, nimmt der Server die Eingangszeit |

**Status (`pager/<id>/status`)**: `battery_v` (V), `battery_pct` (%), `rssi` (dBm), `lte` (bool), `fw` (Text). Weitere Felder werden ignoriert. Der Pager sendet nach jedem Verbinden und dann alle 30 min, mit retain. Fehlen `battery_v`/`battery_pct`, ist kein Akku messbar (z. B. Betrieb am USB in Phase 1). `rssi` ist im WLAN die WLAN-Signalstärke, über LTE-M die Mobilfunk-Signalstärke.

## Regeln

1. Empfänger **müssen** doppelte `msg_id` erkennen (QoS 1 und zwei Wege erzeugen Kopien).
2. Ungültige Nachrichten (kein JSON, kein Objekt, keine `msg_id`) werden verworfen, nie mit Fehler beendet.
3. Eine Quittung zählt nur einmal; spätere Quittungen derselben `msg_id` ändern nichts.
4. Pager verbinden sich mit fester Client-ID (= Pager-ID) und `clean session = false`.
5. Status wird mit `retain` gesendet, Alarme nie.

## Ausprobieren

```bash
mosquitto_sub -h 127.0.0.1 -t 'pager/#' -v
mosquitto_pub -h 127.0.0.1 -t pager/p01/alarm -q 1 -m '{"msg_id":"t1","prio":"hoch","text":"Test"}'
```
