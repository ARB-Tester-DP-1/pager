#!/usr/bin/env python3
"""Überträgt docs/wiki/*.md in einen ausgecheckten GitHub-Wiki-Ordner.

Aufruf: python wiki_sync.py <quelle docs/wiki> <ziel wiki-checkout>

- Links auf andere Wiki-Seiten (Seite.md, Seite.md#anker) verlieren die Endung,
  weil das GitHub-Wiki Seiten ohne .md adressiert.
- Seiten, die im Wiki, aber nicht mehr in docs/wiki existieren, werden gelöscht.
"""
import re
import sys
from pathlib import Path

quelle, ziel = Path(sys.argv[1]), Path(sys.argv[2])
seiten = {p.name for p in quelle.glob("*.md")}
LINK = re.compile(r"\]\(([A-Za-z0-9_\-]+)\.md(#[^)]*)?\)")

for p in sorted(quelle.glob("*.md")):
    text = LINK.sub(lambda m: f"]({m.group(1)}{m.group(2) or ''})", p.read_text(encoding="utf-8"))
    (ziel / p.name).write_text(text, encoding="utf-8")
    print("übertragen:", p.name)

for alt in ziel.glob("*.md"):
    if alt.name not in seiten:
        alt.unlink()
        print("entfernt:", alt.name)
