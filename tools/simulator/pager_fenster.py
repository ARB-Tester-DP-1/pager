#!/usr/bin/env python3
"""Pager-Simulator als Fenster: Display, LED, Taster 1 und 2, „Vibration“ und Ton.

Start:  python pager_sim.py --fenster        (alle anderen Optionen wie im Terminal)

Verhält sich wie die Firmware (firmware/src/main.cpp, alarm.cpp, display.cpp):
- Display 128×64 OLED: Kopfzeile invertiert, 7 Textzeilen à 21 Zeichen, seitenweise
- Alarm: Vibration und LED 500 ms an / 500 ms aus, Ton nach Priorität, nach 60 s aus
- Taster 1 kurz: Alarm aus und quittieren · lang (1 s): Display aus/ein
- Taster 2 kurz: nächste Seite (schaltet ein ausgeschaltetes Display ein) · lang: lautlos
- Wie die Firmware merkt sich der Pager nur EINE offene Meldung (#45): eine neue ersetzt sie

Tastatur: 1 und 2 wie die Taster (gedrückt halten = lang), Esc beendet.
Ton gibt es nur unter Windows (winsound); --ohne-ton schaltet ihn ab.
"""
from __future__ import annotations

import datetime as dt
import queue
import sys
import threading
import time

from pager_sim import (DISPLAY_BREITE, DISPLAY_ZEILEN, Simulator, display_seiten, kopf_aus,
                       ton_zu_zeit)

LANG_S = 1.0            # ab so lange gedrückt gilt ein Taster als „lang“ (wie LANG_MS)
ALARM_MAX_S = 60.0      # Alarm hört nach 60 s von selbst auf (alarmLoop)


class PagerZustand:
    """Was der Pager gerade zeigt und tut, ohne Fenster: von Tests und vom Fenster genutzt.

    Alle Zeiten in Sekunden (time.monotonic()), damit Tests sie vorgeben können."""

    def __init__(self, pager_id: str = "p01", lautlos: bool = False):
        self.pager_id = pager_id
        self.lautlos = lautlos
        self.meldung: dict | None = None
        self.seite = 0
        self.display_an = True
        self.alarm_seit: float | None = None
        self.offen: dict | None = None          # noch nicht quittierte Meldung (nur eine, wie #45)

    # ---------------- Ereignisse
    def neue_meldung(self, n: dict, t: float) -> None:
        self.meldung = n
        self.seite = 0
        self.display_an = True
        self.alarm_seit = t
        self.offen = n

    def taster1_kurz(self, t: float) -> dict | None:
        """Alarm aus, Display an; gibt die zu quittierende Meldung zurück (oder None)."""
        self.alarm_seit = None
        self.display_an = True
        offen, self.offen = self.offen, None
        return offen

    def taster1_lang(self, t: float) -> None:
        self.display_an = not self.display_an

    def taster2_kurz(self, t: float) -> None:
        if not self.display_an:
            self.display_an = True
        elif self.meldung:
            self.seite = (self.seite + 1) % len(self.seiten())

    def taster2_lang(self, t: float) -> bool:
        self.lautlos = not self.lautlos
        return self.lautlos

    # ---------------- Ablesen
    def alarm_aktiv(self, t: float) -> bool:
        if self.alarm_seit is not None and t - self.alarm_seit > ALARM_MAX_S:
            self.alarm_seit = None
        return self.alarm_seit is not None

    def vibration(self, t: float) -> bool:
        """Motor und LED: 500 ms an, 500 ms aus."""
        return self.alarm_aktiv(t) and int((t - self.alarm_seit) * 1000 / 500) % 2 == 0

    def ton(self, t: float) -> int:
        """Frequenz in Hz oder 0, wie tonZuZeit() in firmware/include/toene.h."""
        if self.lautlos or not self.alarm_aktiv(t):
            return 0
        return ton_zu_zeit(self.meldung.get("prio") == "hoch", int((t - self.alarm_seit) * 1000))

    def seiten(self) -> list[list[str]]:
        n = self.meldung
        return display_seiten(n["text"], n.get("time", ""), n.get("prio") == "hoch", self.lautlos)

    def bildschirm(self, jetzt_iso: str = "") -> list[str]:
        """Die 8 Zeilen des Displays (erste = Kopfzeile), leer bei ausgeschaltetem Display."""
        if not self.display_an:
            return []
        if not self.meldung:
            kopf = list(kopf_aus(jetzt_iso).ljust(DISPLAY_BREITE))
            if self.lautlos:
                kopf[15] = "x"
            return ["".join(kopf), "", f"Pager {self.pager_id}", "bereit", "", "keine Meldung"]
        seiten = self.seiten()
        return seiten[min(self.seite, len(seiten) - 1)]


# --------------------------------------------------------------------------- Fenster
class Ton:
    """Spielt die Tonmuster in einem eigenen Thread (winsound.Beep blockiert). Nur Windows."""

    def __init__(self, zustand: PagerZustand, an: bool):
        self.zustand = zustand
        self.ende = threading.Event()
        try:
            import winsound
            self._beep = winsound.Beep
        except ImportError:
            self._beep = None
        self.verfuegbar = an and self._beep is not None
        if self.verfuegbar:
            threading.Thread(target=self._schleife, daemon=True).start()

    def _schleife(self) -> None:
        while not self.ende.is_set():
            hz = self.zustand.ton(time.monotonic())
            if hz:
                try:
                    self._beep(hz, 50)
                except RuntimeError:
                    time.sleep(0.05)
            else:
                time.sleep(0.02)


class FensterSimulator(Simulator):
    """Simulator, der Meldungen und Verbindung an das Fenster meldet statt ins Terminal."""

    def __init__(self, args, ereignisse: queue.Queue):
        super().__init__(args)
        self.ereignisse = ereignisse

    def anzeigen(self, n: dict) -> None:
        self.ereignisse.put(("meldung", n))

    def on_connect(self, client, userdata, flags, reason_code, properties):
        super().on_connect(client, userdata, flags, reason_code, properties)
        self.ereignisse.put(("verbindung", not reason_code.is_failure))

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        super().on_disconnect(client, userdata, flags, reason_code, properties)
        self.ereignisse.put(("verbindung", False))


def fenster_starten(args) -> None:
    try:
        import tkinter as tk
        import tkinter.font as tkfont
    except ImportError:
        sys.exit("Für --fenster wird tkinter gebraucht. Unter Windows ist es beim Python-Installer "
                 "von python.org dabei; unter Linux z. B. „sudo apt install python3-tk“.")

    ereignisse: queue.Queue = queue.Queue()
    sim = FensterSimulator(args, ereignisse)
    zustand = PagerZustand(args.id, args.lautlos)
    ton = Ton(zustand, not args.ohne_ton)

    # ---------------- Farben und Maße
    HINTERGRUND, GEHAEUSE, KANTE = "#16181b", "#2b2e34", "#41454d"
    PIXEL, AUS = "#e8f4ff", "#05070a"           # OLED: hellblau-weiß auf schwarz
    ROT, ROT_AUS, GRAU, GRUEN = "#ff3b30", "#4a1a18", "#9aa0a8", "#34c759"

    root = tk.Tk()
    root.title(f"Pager {args.id}")
    root.configure(bg=HINTERGRUND)
    root.resizable(False, False)

    familien = set(tkfont.families())
    mono = next((f for f in ("Consolas", "DejaVu Sans Mono", "Menlo", "Courier New") if f in familien), "Courier")
    schrift = tkfont.Font(family=mono, size=-20)
    zeichen_b, zeile_h = schrift.measure("M"), schrift.metrics("linespace") + 2
    klein = tkfont.Font(family="Segoe UI" if "Segoe UI" in familien else "DejaVu Sans", size=-12)
    taste_schrift = tkfont.Font(family=klein.actual("family"), size=-22, weight="bold")

    disp_b, disp_h = DISPLAY_BREITE * zeichen_b + 16, DISPLAY_ZEILEN * zeile_h + 12
    rand = 34
    breite = disp_b + 2 * rand + 24
    hoehe = disp_h + 330
    c = tk.Canvas(root, width=breite + 24, height=hoehe + 24, bg=HINTERGRUND, highlightthickness=0)
    c.pack()

    def abgerundet(x0, y0, x1, y1, r, **kw):
        p = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
             x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return c.create_polygon(p, smooth=True, **kw)

    # Gehäuse (alles mit Tag „pager“, damit es zusammen vibrieren kann)
    ox, oy = 12, 12
    abgerundet(ox, oy, ox + breite, oy + hoehe, 36, fill=GEHAEUSE, outline=KANTE, width=2, tags="pager")
    c.create_text(ox + rand, oy + 30, text=f"PAGER  {args.id.upper()}", anchor="w", fill=GRAU,
                  font=klein, tags="pager")
    led = c.create_oval(ox + breite - rand - 16, oy + 22, ox + breite - rand, oy + 38,
                        fill=ROT_AUS, outline="#000", tags="pager")

    # Display
    dx, dy = ox + rand + 12, oy + 58
    abgerundet(dx - 10, dy - 10, dx + disp_b + 10, dy + disp_h + 10, 10, fill="#0b0c0e", outline="#000",
               tags="pager")
    c.create_rectangle(dx, dy, dx + disp_b, dy + disp_h, fill=AUS, outline="", tags="pager")
    tx, ty = dx + 8, dy + 6
    kopf_balken = c.create_rectangle(tx - 2, ty, tx + DISPLAY_BREITE * zeichen_b + 2, ty + zeile_h - 1,
                                     fill=AUS, outline="", tags="pager")
    zeilen = [c.create_text(tx, ty + i * zeile_h, text="", anchor="nw", font=schrift, fill=PIXEL,
                            tags="pager") for i in range(DISPLAY_ZEILEN)]

    # Statuszeile
    sy = dy + disp_h + 26
    status = c.create_text(ox + rand, sy, text="", anchor="w", fill=GRAU, font=klein, tags="pager")
    meldung_text = c.create_text(ox + rand, sy + 22, text="", anchor="w", fill=GRAU, font=klein, tags="pager")

    # Taster
    tasten = {}
    tb, th, ty0 = (breite - 2 * rand - 24) // 2, 92, sy + 56
    for nr, (kurz, lang) in {1: ("quittieren", "Display"), 2: ("blättern", "lautlos")}.items():
        x0 = ox + rand + (nr - 1) * (tb + 24)
        flaeche = abgerundet(x0, ty0, x0 + tb, ty0 + th, 18, fill="#3a3e46", outline="#555a63", width=2,
                             tags=("pager", f"t{nr}"))
        c.create_text(x0 + tb / 2, ty0 + 30, text=str(nr), fill="#ffffff", font=taste_schrift,
                      tags=("pager", f"t{nr}"))
        c.create_text(x0 + tb / 2, ty0 + 62, text=f"kurz: {kurz}\nlang: {lang}", fill=GRAU, font=klein,
                      justify="center", tags=("pager", f"t{nr}"))
        tasten[nr] = flaeche
    c.create_text(ox + breite / 2, ty0 + th + 26, text="Tastatur: 1 und 2 (halten = lang) · Esc beendet",
                  fill="#6b7079", font=klein, tags="pager")

    # ---------------- Bedienung
    gedrueckt: dict[int, float] = {}
    lang_gemeldet: set[int] = set()
    verbunden = [False]
    hinweis = [""]

    def taster_runter(nr):
        if nr in gedrueckt:
            return                                   # Tastatur-Wiederholung beim Halten
        gedrueckt[nr] = time.monotonic()
        c.itemconfigure(tasten[nr], fill="#262930")

    def taster_hoch(nr):
        seit = gedrueckt.pop(nr, None)
        c.itemconfigure(tasten[nr], fill="#3a3e46")
        if seit is None or nr in lang_gemeldet:
            lang_gemeldet.discard(nr)
            return
        t = time.monotonic()
        if nr == 1:
            n = zustand.taster1_kurz(t)
            if n and not args.keine_quittung:
                sim.quittieren(n)
                hinweis[0] = f"✔ {n['msg_id']} quittiert"
        else:
            zustand.taster2_kurz(t)

    def lang_pruefen():
        t = time.monotonic()
        for nr, seit in list(gedrueckt.items()):
            if nr not in lang_gemeldet and t - seit >= LANG_S:
                lang_gemeldet.add(nr)
                if nr == 1:
                    zustand.taster1_lang(t)
                    hinweis[0] = "Display " + ("an" if zustand.display_an else "aus")
                else:
                    hinweis[0] = "lautlos an" if zustand.taster2_lang(t) else "lautlos aus"

    # Tastatur: Beim Halten schickt die Tastenwiederholung (unter Linux) ständig „los“ und
    # „gedrückt“ im Wechsel. Ein Loslassen zählt deshalb erst, wenn 60 ms kein neues Drücken kam.
    los_geplant: dict[int, str] = {}

    def taste_runter(nr):
        plan = los_geplant.pop(nr, None)
        if plan:
            root.after_cancel(plan)              # nur Wiederholung, die Taste ist noch unten
            return
        taster_runter(nr)

    def taste_hoch(nr):
        def wirklich_los():
            los_geplant.pop(nr, None)
            taster_hoch(nr)
        los_geplant[nr] = root.after(60, wirklich_los)

    for nr in (1, 2):
        c.tag_bind(f"t{nr}", "<ButtonPress-1>", lambda e, nr=nr: taster_runter(nr))
        c.tag_bind(f"t{nr}", "<ButtonRelease-1>", lambda e, nr=nr: taster_hoch(nr))
        root.bind(f"<KeyPress-{nr}>", lambda e, nr=nr: taste_runter(nr))
        root.bind(f"<KeyRelease-{nr}>", lambda e, nr=nr: taste_hoch(nr))
    root.bind("<Escape>", lambda e: root.destroy())

    # ---------------- Zeichnen, etwa 30-mal pro Sekunde
    versatz = [0]

    def zeichnen():
        while True:
            try:
                art, wert = ereignisse.get_nowait()
            except queue.Empty:
                break
            if art == "meldung":
                zustand.neue_meldung(wert, time.monotonic())
                hinweis[0] = ("!!! ALARM !!!  " if wert["prio"] == "hoch" else "Neue Meldung  ") + wert["msg_id"]
                root.deiconify()
                root.lift()
            else:
                verbunden[0] = wert
        lang_pruefen()
        t = time.monotonic()
        bild = zustand.bildschirm(dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        for i, z in enumerate(zeilen):
            c.itemconfigure(z, text=bild[i] if i < len(bild) else "", fill=AUS if i == 0 else PIXEL)
        c.itemconfigure(kopf_balken, fill=PIXEL if bild else AUS)
        vib = zustand.vibration(t)
        c.itemconfigure(led, fill=ROT if vib else ROT_AUS)
        # „Vibration“: das ganze Gehäuse zittert im Takt des Motors
        ziel = (2 if int(t * 40) % 2 else -2) if vib else 0
        if ziel != versatz[0]:
            c.move("pager", ziel - versatz[0], 0)
            versatz[0] = ziel
        teile = ["● verbunden" if verbunden[0] else "○ nicht verbunden", f"Akku {int(sim.akku)} %"]
        if zustand.lautlos:
            teile.append("lautlos")
        elif zustand.ton(t):
            teile.append("♪ Ton" if ton.verfuegbar else "♪ (ohne Ton)")
        c.itemconfigure(status, text="   ".join(teile), fill=GRUEN if verbunden[0] else GRAU)
        c.itemconfigure(meldung_text, text=hinweis[0])
        root.after(33, zeichnen)

    sim.ende = threading.Event()
    sim.c.connect_async(args.host, args.port, keepalive=60)
    sim.c.loop_start()
    threading.Thread(target=sim.status_schleife, daemon=True).start()
    root.after(33, zeichnen)
    try:
        root.mainloop()
    finally:
        ton.ende.set()
        sim.ende.set()
        sim.c.loop_stop()
        sim.c.disconnect()
