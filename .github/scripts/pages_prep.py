#!/usr/bin/env python3
"""Bereitet die Quelle für die Projektwebseite (GitHub Pages, MkDocs) vor.

Kopiert docs/wiki, die Anleitungen und die Bilder nach _site_src/ und passt
Links an, damit alles innerhalb der Webseite verlinkt ist.
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
ZIEL = ROOT / "_site_src"
BLOB = "https://github.com/ARB-Tester-DP-1/pager/blob/main/"
ANLEITUNGEN = ["ANLEITUNG.md", "ANLEITUNG_C3.md", "ANLEITUNG_LILYGO.md", "LOKAL_TESTEN.md"]

shutil.rmtree(ZIEL, ignore_errors=True)
ZIEL.mkdir()
shutil.copytree(DOCS / "bilder", ZIEL / "bilder", ignore=shutil.ignore_patterns("*.py"))


def anpassen(text: str) -> str:
    # Bilder aus dem Repository → lokale Kopie
    text = re.sub(re.escape(BLOB) + r"docs/bilder/([^)?]+)(\?raw=true)?", r"bilder/\1", text)
    # Anleitungen im Repository → Seiten der Webseite
    for a in ANLEITUNGEN:
        text = text.replace(BLOB + "docs/" + a, a)
    # Links der Anleitungen ins Wiki-Verzeichnis
    text = text.replace("](wiki/", "](")
    text = text.replace("](../README.md)", "](" + BLOB + "README.md)")
    text = text.replace("](Pager_Einkaufsliste.xlsx", "](" + BLOB + "docs/Pager_Einkaufsliste.xlsx")
    # Startseite
    text = text.replace("](Home.md", "](index.md")
    return text


for p in (DOCS / "wiki").glob("*.md"):
    if p.name.startswith("_"):
        continue
    name = "index.md" if p.name == "Home.md" else p.name
    (ZIEL / name).write_text(anpassen(p.read_text(encoding="utf-8")), encoding="utf-8")

for a in ANLEITUNGEN:
    (ZIEL / a).write_text(anpassen((DOCS / a).read_text(encoding="utf-8")), encoding="utf-8")

print("Quelle vorbereitet:", ZIEL)
