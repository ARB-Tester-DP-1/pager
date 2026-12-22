# Tests und CI

## Automatisch bei jedem Push

GitHub Actions ([`.github/workflows/build.yml`](https://github.com/ARB-Tester-DP-1/pager/blob/main/.github/workflows/build.yml)) führt sechs Jobs aus:

| Job | Prüft |
|---|---|
| Firmware (esp32-c3) | Firmware kompiliert für die Variante C3 |
| Firmware (lilygo-t-sim7080g-s3) | Firmware kompiliert für die Variante LilyGO |
| Sender (Python) | `sender.py` kompiliert, Kürzen auf 64 Byte UTF-8 funktioniert |
| Website und Simulator (Tests) | pytest für Website, Simulator und Rechner; Website-Tests auch mit echtem Mosquitto (Pflicht in CI) und echter Waitress-Instanz |
| Links in der Dokumentation | relative Links und Anker in allen Markdown-Dateien |
| Projektseite (mkdocs --strict) | baut die GitHub-Pages-Seite wie `pages.yml`, aber bei jedem Push und ohne zu veröffentlichen; Bilder im Wiki deshalb immer als `https://github.com/ARB-Tester-DP-1/pager/blob/main/docs/bilder/…?raw=true` einbinden |

Das Abzeichen oben in der README zeigt den Stand von `main`. Schlägt ein Job fehl, verschickt GitHub eine Mail.

## Lokal ausführen

```bash
# Firmware bauen
cd firmware && pio run -e esp32-c3 && pio run -e lilygo-t-sim7080g-s3

# Website und Simulator testen
pip install -r server/web/requirements.txt pytest
python -m pytest -q server/web/tests
cd tools/simulator && python -m pytest -q
```

## Was getestet wird

**Website** (`server/web/tests/test_app.py`)

| Test | Prüft |
|---|---|
| ohne Login umgeleitet | geschützte Seiten nur mit Anmeldung |
| falsches Passwort | Anmeldung schlägt fehl |
| ohne CSRF abgelehnt | Formulare ohne Token → 400 |
| senden und Quittung | Nachricht geht mit richtigem Thema, QoS und Inhalt raus; Quittung erscheint im Verlauf |
| `msg_id` zählt hoch | 0001, 0002, 0003 |
| ungültige Eingaben (4 Fälle) | unbekanntes Gerät, falsche Priorität, leerer und zu langer Text werden nicht gesendet |
| Broker weg | Meldung, nichts wird gespeichert |
| Status und Müll | Status erscheint, ungültige Daten werden ignoriert |
| offene Weiterleitung | Login leitet nicht auf fremde Seiten weiter |
| kurzes Passwort | unter 10 Zeichen abgelehnt |

**Simulator**: Doppelerkennung (inkl. Verdrängen alter IDs), Prüfung eingehender Nachrichten.

## Ende-zu-Ende mit dem Simulator

Broker, Website und Simulator zusammen, siehe [Schnellstart A](Schnellstart.md#a--ohne-hardware-ausprobieren-ca-30-min). Alle Optionen, Testszenarien und Interna: [Simulator](Simulator.md). Der Simulator kann mit `--host`, `--port`, `--user`, `--password`, `--ca` auch gegen den echten Broker laufen.

## Noch nicht automatisch getestet

- Firmware auf echter Hardware (Phase 1)
- Mobilfunk- und Funk-Code (noch Gerüst)
- Unit-Tests für Firmware-Logik (geplant: PlatformIO-Umgebung `native` für Doppelerkennung und Textumbruch)
