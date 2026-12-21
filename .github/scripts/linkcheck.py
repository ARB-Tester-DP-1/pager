#!/usr/bin/env python3
"""Prüft relative Links und Anker in den Markdown-Dateien des Repositorys.

Aufruf: python .github/scripts/linkcheck.py
Links auf https://github.com/<repo>/blob/main/... werden wie lokale Dateien geprüft.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLOB = re.compile(r"https://github\.com/[^/]+/pager/(?:blob|tree)/main/")
LINK = re.compile(r"\]\(([^)\s]+)\)")


def slug(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anker(datei: Path) -> set[str]:
    gesehen, out = {}, set()
    im_code = False
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        if zeile.startswith("```"):
            im_code = not im_code
        if im_code:
            continue
        m = re.match(r"^#{1,6} (.*)$", zeile)
        if m:
            s = slug(m.group(1))
            n = gesehen.get(s, 0)
            out.add(s if n == 0 else f"{s}-{n}")
            gesehen[s] = n + 1
    return out


fehler = 0
for md in sorted(ROOT.rglob("*.md")):
    if any(p in md.parts for p in (".git", "venv", "node_modules")):
        continue
    text = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"`[^`\n]*`", "", text)
    for ziel in LINK.findall(text):
        ziel = BLOB.sub(lambda m: str(ROOT) + "/", ziel)
        if re.match(r"^[a-z]+:", ziel) and not ziel.startswith(str(ROOT)):
            continue
        ziel = ziel.split("?")[0]
        pfad, _, frag = ziel.partition("#")
        datei = Path(pfad) if pfad.startswith(str(ROOT)) else (md.parent / pfad if pfad else md)
        if not datei.exists():
            print(f"{md.relative_to(ROOT)}: Datei fehlt → {pfad}")
            fehler += 1
            continue
        if frag and datei.suffix == ".md" and frag not in anker(datei):
            print(f"{md.relative_to(ROOT)}: Anker fehlt → {pfad or md.name}#{frag}")
            fehler += 1
print(f"{fehler} Fehler")
sys.exit(1 if fehler else 0)
