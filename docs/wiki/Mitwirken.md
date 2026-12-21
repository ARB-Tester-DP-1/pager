# Mitwirken

## Repository-Struktur

```
pager/
├── README.md                  # Kurzüberblick
├── LICENSE                    # MIT
├── .github/workflows/
│   ├── build.yml              # Firmware bauen, Tests
│   ├── wiki.yml               # docs/wiki → GitHub-Wiki
│   └── pages.yml              # docs → Projektwebseite (MkDocs)
├── docs/
│   ├── wiki/                  # Quelle dieses Wikis
│   ├── ANLEITUNG.md           # Variantenvergleich
│   ├── ANLEITUNG_C3.md        # Bauanleitung C3
│   ├── ANLEITUNG_LILYGO.md    # Bauanleitung LilyGO
│   ├── LOKAL_TESTEN.md        # Website + Simulator auf dem PC
│   ├── Pager_Einkaufsliste.xlsx
│   └── bilder/                # Schaltbilder (SVG) + erzeugen.py
├── firmware/                  # ESP32, PlatformIO
│   ├── platformio.ini
│   ├── include/               # board.h, secrets.example.h
│   └── src/                   # main, display, alarm, pmu, lte, radio
├── server/
│   ├── mosquitto/             # mosquitto.conf, lokal.conf, acl.example
│   ├── web/                   # Website (Flask) + Tests
│   └── wireguard/             # wg0.example.conf
├── sender/sender.py           # Funksendeeinheit
└── tools/simulator/           # Pager-Simulator + Tests
```

## Regeln

| Thema | Regel |
|---|---|
| Geheimnisse | nie committen: `secrets.h`, `.env`, `*.key`, `passwd`. Vorlagen heißen `*.example*` |
| Office-Dateien | Sperrdateien `~$*` sind ignoriert; Excel vor dem Commit schließen |
| Sprache | Doku, Kommentare und Bezeichner auf Deutsch, technische Begriffe dürfen englisch bleiben |
| Firmware | Pins nur in `board.h`; nicht blockierend programmieren (`millis()` statt `delay()` im Betrieb) |
| Bibliotheken | Versionen in `platformio.ini` festlegen, Aktualisierungen gemeinsam testen |
| Python | Abhängigkeiten in `requirements.txt`; neue Funktionen mit Test |
| Doku | Wiki-Seiten in `docs/wiki/` bearbeiten, nicht direkt im GitHub-Wiki (wird überschrieben) |
| Grafiken | `docs/bilder/erzeugen.py` anpassen und neu erzeugen, nicht die SVGs von Hand |
| Commits | kurze Beschreibung im Imperativ oder als Ergebnis, z. B. „Website: Geräteseite ergänzt“ |
| CI | `main` soll grün sein; vor dem Push lokal testen |

## Wiki bearbeiten

1. Datei in `docs/wiki/` ändern oder neu anlegen. Dateiname = Seitenname, Leerzeichen als `-`.
2. Links zwischen Wiki-Seiten als `[Text](Seitenname.md)` schreiben. Der Wiki-Workflow entfernt beim Übertragen die Endung `.md`, damit die Links in beiden Ansichten funktionieren.
3. Neue Seite in `_Sidebar.md` und `Home.md` eintragen.
4. Pushen. Der Workflow „Wiki“ überträgt alles ins GitHub-Wiki, der Workflow „Pages“ baut die Projektwebseite.

## Projektwebseite lokal ansehen

```bash
pip install -r .github/requirements-pages.txt
python .github/scripts/pages_prep.py
mkdocs serve          # → http://127.0.0.1:8000
```

## Arbeiten mit Branch-Schutz

`main` ist geschützt: Änderungen kommen über einen **Pull Request**, und alle Prüfungen müssen grün sein.

```bash
git switch -c mein-thema
# ändern, committen
git push -u origin mein-thema
# auf GitHub Pull Request öffnen, Prüfungen abwarten, mergen
```

## Fragen und Ideen

Über [Discussions](https://github.com/ARB-Tester-DP-1/pager/discussions), Kategorien „Q&A“ und „Ideas“ haben Vorlagen.
