#!/usr/bin/env python3
"""Pager-Simulator als Fenster: Display, LED, Taster 1 und 2, „Vibration“ und Ton.

Start:  python pager_sim.py --fenster        (alle anderen Optionen wie im Terminal)

Verhält sich wie die Firmware (firmware/src/main.cpp, alarm.cpp, display.cpp):
- Display 128×64 OLED: Kopfzeile invertiert, 7 Textzeilen à 21 Zeichen, seitenweise
- Alarm: Vibration und LED 500 ms an / 500 ms aus, Tonfolge nach Art (Einsatz/Freitext) und
  Priorität, nach 60 s aus
- Taster 1 kurz: Alarm aus und quittieren · lang (1 s): Display aus/ein
- Taster 2 kurz: nächste Seite (schaltet ein ausgeschaltetes Display ein) · lang: lautlos
- Wie die Firmware merkt sich der Pager nur EINE offene Meldung (#45): eine neue ersetzt sie

Tastatur: 1 und 2 wie die Taster (gedrückt halten = lang), Esc beendet.
Ton gibt es nur unter Windows (winsound.PlaySound mit erzeugten WAV-Dateien); --ohne-ton schaltet ihn ab.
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
        return ton_zu_zeit(self.ist_einsatz(), self.meldung.get("prio") == "hoch", int((t - self.alarm_seit) * 1000))

    def ist_einsatz(self) -> bool:
        return bool(self.meldung) and isinstance(self.meldung.get("einsatz"), dict)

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
ABTASTRATE = 22050


def ton_wav(einsatz: bool, hoch: bool, lautstaerke: float = 0.35) -> bytes:
    """Eine Periode der Tonfolge als WAV (16 bit, mono), Abtastwert für Abtastwert aus
    ton_zu_zeit(), also genau das Muster der Firmware (hoch 3 s, normal 10 s). Weiche Flanken
    (6 ms) und eine kleine Oberwelle machen den Klang runder als einen reinen Piep."""
    import io
    import math
    import struct
    import wave
    from pager_sim import PERIODE_HOCH_MS, PERIODE_NORMAL_MS, TON_SCHRITT_MS
    dauer_ms = PERIODE_HOCH_MS if hoch else PERIODE_NORMAL_MS
    rampe_ms = 6.0
    phase, werte = 0.0, bytearray()
    for i in range(ABTASTRATE * dauer_ms // 1000):
        ms = i * 1000 / ABTASTRATE
        hz = ton_zu_zeit(einsatz, hoch, int(ms))
        if hz:
            im_ton = ms % TON_SCHRITT_MS
            huelle = min(1.0, im_ton / rampe_ms, (TON_SCHRITT_MS - im_ton) / rampe_ms)
            phase += 2 * math.pi * hz / ABTASTRATE       # Phase läuft weiter: kein Knacken beim Wechsel
            welle = (math.sin(phase) + 0.15 * math.sin(2 * phase)) / 1.15
            wert = int(32767 * lautstaerke * huelle * welle)
        else:
            phase, wert = 0.0, 0
        werte += struct.pack("<h", wert)
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(ABTASTRATE)
        w.writeframes(bytes(werte))
    return puffer.getvalue()


class Ton:
    """Spielt das Tonmuster unter Windows über PlaySound (normaler Tonweg, wie Systemklänge).
    winsound.Beep bleibt auf manchen Rechnern stumm, darum WAV-Dateien in Schleife."""

    def __init__(self, zustand: PagerZustand, an: bool):
        self.zustand = zustand
        self.ende = threading.Event()
        try:
            import winsound
            self._ws = winsound
        except ImportError:
            self._ws = None
        self.verfuegbar = an and self._ws is not None
        if self.verfuegbar:
            import tempfile
            ordner = tempfile.mkdtemp(prefix="pager-ton-")
            self._dateien = {}
            for einsatz in (True, False):
                for hoch in (True, False):
                    pfad = f"{ordner}/ton_{'einsatz' if einsatz else 'freitext'}_{'hoch' if hoch else 'normal'}.wav"
                    with open(pfad, "wb") as f:
                        f.write(ton_wav(einsatz, hoch))
                    self._dateien[(einsatz, hoch)] = pfad
            threading.Thread(target=self._schleife, daemon=True).start()

    def _schleife(self) -> None:
        laeuft = None                                     # (hoch, alarm_seit) des laufenden Tons
        ws = self._ws
        while not self.ende.is_set():
            t = time.monotonic()
            z = self.zustand
            soll = None
            if z.alarm_aktiv(t) and not z.lautlos and z.meldung:
                soll = (z.ist_einsatz(), z.meldung.get("prio") == "hoch", z.alarm_seit)
            if soll != laeuft:
                try:
                    if soll is None:
                        ws.PlaySound(None, ws.SND_PURGE)
                    else:
                        ws.PlaySound(self._dateien[soll[:2]],
                                     ws.SND_FILENAME | ws.SND_ASYNC | ws.SND_LOOP | ws.SND_NODEFAULT)
                except RuntimeError:
                    pass
                laeuft = soll
            time.sleep(0.05)
        try:
            ws.PlaySound(None, ws.SND_PURGE)
        except RuntimeError:
            pass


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
    HINTERGRUND = "#101114"
    GEH_OBEN, GEH_UNTEN, KANTE, KANTE_HELL = "#353a42", "#1c1f24", "#0a0b0d", "#4b515b"
    PIXEL, AUS = "#eaf6ff", "#020304"           # OLED: hellblau-weiß auf schwarz
    ROT_AN, ROT_AUS = "#ff2d20", "#3a1210"
    AKZENT = "#c8352a"                          # Feuerwehrrot als schmale Linie
    SCHRIFT_GRAU, GRUEN, GELB, ROT = "#8b929c", "#3ccf6e", "#f5c542", "#ff5a4f"

    root = tk.Tk()
    root.title(f"Pager {args.id}")
    root.configure(bg=HINTERGRUND)
    root.resizable(False, False)

    familien = set(tkfont.families())
    mono = next((f for f in ("Consolas", "DejaVu Sans Mono", "Menlo", "Courier New") if f in familien), "Courier")
    sans = next((f for f in ("Segoe UI", "Helvetica Neue", "DejaVu Sans", "Arial") if f in familien), "TkDefaultFont")
    schrift = tkfont.Font(family=mono, size=-19)
    zeichen_b, zeile_h = schrift.measure("M"), schrift.metrics("linespace") + 1
    klein = tkfont.Font(family=sans, size=-11)
    klein_fett = tkfont.Font(family=sans, size=-11, weight="bold")
    marke = tkfont.Font(family=sans, size=-12, weight="bold")
    taste_schrift = tkfont.Font(family=sans, size=-20, weight="bold")

    disp_b, disp_h = DISPLAY_BREITE * zeichen_b + 18, DISPLAY_ZEILEN * zeile_h + 14
    rand = 30
    breite = disp_b + 2 * rand + 28
    hoehe = disp_h + 300
    c = tk.Canvas(root, width=breite + 40, height=hoehe + 40, bg=HINTERGRUND, highlightthickness=0)
    c.pack()

    def mischen(a: str, b: str, f: float) -> str:
        a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(a, b))

    def abgerundet(x0, y0, x1, y1, r, **kw):
        """Rechteck mit echten Kreisbögen als Ecken (passt genau zu verlauf())."""
        import math
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        p = []
        for cx, cy, start in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90),
                              (x0 + r, y0 + r, 180)):
            for i in range(17):
                w = math.radians(start + i * 90 / 16)
                p += [cx + r * math.cos(w), cy + r * math.sin(w)]
        return c.create_polygon(p, **kw)

    def verlauf(x0, y0, x1, y1, r, oben, unten, tags, schritt=2):
        """Senkrechter Farbverlauf in einem abgerundeten Rechteck (Tk kennt keine Verläufe)."""
        h = y1 - y0
        for y in range(int(y0), int(y1), schritt):
            dy = min(y - y0, y1 - y)
            einzug = r - (r * r - (r - dy) ** 2) ** 0.5 if dy < r else 0
            c.create_line(x0 + einzug, y, x1 - einzug, y, fill=mischen(oben, unten, (y - y0) / h),
                          width=schritt, tags=tags)

    ox, oy = 20, 20
    # Schatten unter dem Gerät
    for i in range(10, 0, -1):
        abgerundet(ox - i + 6, oy - i + 10, ox + breite + i + 6, oy + hoehe + i + 10, 44 + i,
                   fill=mischen(HINTERGRUND, "#000000", 0.08 * (11 - i)), outline="", tags="pager")
    # Gehäuse mit Verlauf, dunkler Außenkante und heller Lichtkante
    abgerundet(ox - 2, oy - 2, ox + breite + 2, oy + hoehe + 2, 46, fill=KANTE, outline="", tags="pager")
    verlauf(ox, oy, ox + breite, oy + hoehe, 44, GEH_OBEN, GEH_UNTEN, "pager")
    abgerundet(ox + 3, oy + 3, ox + breite - 3, oy + hoehe - 3, 41, fill="", outline=KANTE_HELL, width=1,
               tags="pager")

    # Oben: Lautsprecherschlitze, Marke, LED
    mitte = ox + breite / 2
    for i in range(-3, 4):
        x = mitte + i * 12
        c.create_line(x, oy + 16, x, oy + 28, fill="#0d0e10", width=4, capstyle="round", tags="pager")
    c.create_text(ox + rand, oy + 24, text="PAGER", anchor="w", fill=SCHRIFT_GRAU, font=marke, tags="pager")
    c.create_text(ox + rand + marke.measure("PAGER ") + 2, oy + 24, text=args.id.upper(), anchor="w",
                  fill="#5d636d", font=marke, tags="pager")
    lx, ly = ox + breite - rand - 6, oy + 22
    led_schein = [c.create_oval(lx - r, ly - r, lx + r, ly + r, fill="", outline="", tags="pager")
                  for r in (16, 12, 9)]
    c.create_oval(lx - 7, ly - 7, lx + 7, ly + 7, fill="#0b0b0c", outline="", tags="pager")
    led = c.create_oval(lx - 5, ly - 5, lx + 5, ly + 5, fill=ROT_AUS, outline="", tags="pager")
    led_glanz = c.create_oval(lx - 3, ly - 4, lx - 0, ly - 1, fill="#6b2a26", outline="", tags="pager")

    # Display: glänzender Rahmen, darin das OLED
    dx, dy = ox + rand + 14, oy + 54
    abgerundet(dx - 14, dy - 14, dx + disp_b + 14, dy + disp_h + 14, 16, fill="#050506", outline="#000",
               tags="pager")
    c.create_line(dx - 6, dy - 12, dx + disp_b + 6, dy - 12, fill="#2a2d33", width=1, tags="pager")  # Lichtkante
    c.create_rectangle(dx, dy, dx + disp_b, dy + disp_h, fill=AUS, outline="#15171a", tags="pager")
    tx, ty = dx + 9, dy + 7
    kopf_balken = c.create_rectangle(tx - 3, ty, tx + DISPLAY_BREITE * zeichen_b + 3, ty + zeile_h - 1,
                                     fill=AUS, outline="", tags="pager")
    zeilen = [c.create_text(tx, ty + i * zeile_h, text="", anchor="nw", font=schrift, fill=PIXEL,
                            tags="pager") for i in range(DISPLAY_ZEILEN)]
    # schmale rote Linie unter dem Display
    c.create_line(dx + 30, dy + disp_h + 26, dx + disp_b - 30, dy + disp_h + 26, fill=AKZENT, width=2,
                  capstyle="round", tags="pager")

    # Statussymbole: Verbindung (Balken), Akku, lautlos, Ton; darunter eine Meldungszeile
    sy = dy + disp_h + 48
    balken = [c.create_rectangle(ox + rand + 2 + i * 6, sy + 6 - i * 4, ox + rand + 6 + i * 6, sy + 10,
                                 fill="", outline=SCHRIFT_GRAU, tags="pager") for i in range(3)]
    netz_text = c.create_text(ox + rand + 26, sy + 4, text="", anchor="w", fill=SCHRIFT_GRAU, font=klein,
                              tags="pager")
    ax = ox + breite - rand - 30
    c.create_rectangle(ax, sy - 2, ax + 26, sy + 10, outline=SCHRIFT_GRAU, tags="pager")
    c.create_rectangle(ax + 26, sy + 1, ax + 29, sy + 7, fill=SCHRIFT_GRAU, outline="", tags="pager")
    akku_fuellung = c.create_rectangle(ax + 2, sy, ax + 24, sy + 8, fill=GRUEN, outline="", tags="pager")
    akku_text = c.create_text(ax - 6, sy + 4, text="", anchor="e", fill=SCHRIFT_GRAU, font=klein, tags="pager")
    plakette = abgerundet(mitte - 34, sy - 4, mitte + 34, sy + 12, 8, fill="", outline="", tags="pager")
    plakette_text = c.create_text(mitte, sy + 4, text="", fill="#111", font=klein_fett, tags="pager")
    meldung_text = c.create_text(mitte, sy + 30, text="", fill=SCHRIFT_GRAU, font=klein, tags="pager")

    # Taster: körperliche Tasten mit Schatten, hellerer Oberseite und Einsinken beim Drücken
    tasten = {}
    tb, th = (breite - 2 * rand - 26) // 2, 64
    ty0 = sy + 52
    for nr, (symbol, kurz, lang) in {1: ("✓", "QUITTIEREN", "lang: Display"),
                                     2: ("▼", "BLÄTTERN", "lang: lautlos")}.items():
        x0 = ox + rand + (nr - 1) * (tb + 26)
        abgerundet(x0 - 1, ty0 + 3, x0 + tb + 1, ty0 + th + 5, 22, fill="#08090a", outline="", tags="pager")
        teile = [abgerundet(x0, ty0, x0 + tb, ty0 + th, 22, fill="#2e3238", outline="#4a4f58", width=1,
                            tags=("pager", f"t{nr}")),
                 abgerundet(x0 + 6, ty0 + 3, x0 + tb - 6, ty0 + th / 2 - 2, 16, fill="#33373e", outline="",
                            tags=("pager", f"t{nr}")),
                 c.create_text(x0 + 30, ty0 + th / 2, text=str(nr), fill="#6d737d", font=klein_fett,
                               tags=("pager", f"t{nr}")),
                 c.create_text(x0 + tb / 2 + 8, ty0 + th / 2 - 1, text=symbol, fill="#f2f4f7",
                               font=taste_schrift, tags=("pager", f"t{nr}"))]
        c.create_text(x0 + tb / 2, ty0 + th + 20, text=kurz, fill=SCHRIFT_GRAU, font=klein_fett, tags="pager")
        c.create_text(x0 + tb / 2, ty0 + th + 35, text=lang, fill="#5d636d", font=klein, tags="pager")
        tasten[nr] = teile
    c.create_text(mitte, oy + hoehe - 18, text="Tasten 1 und 2 · halten = lang · Esc beendet",
                  fill="#4d525b", font=klein, tags="pager")
    tasten_unten: set[int] = set()

    def taste_zeigen(nr, unten):
        if (nr in tasten_unten) == unten:
            return
        flaeche, glanz = tasten[nr][0], tasten[nr][1]
        for teil in tasten[nr]:
            c.move(teil, 0, 3 if unten else -3)
        c.itemconfigure(flaeche, fill="#24272c" if unten else "#2e3238")
        c.itemconfigure(glanz, fill="#292c32" if unten else "#33373e")
        (tasten_unten.add if unten else tasten_unten.discard)(nr)

    # ---------------- Bedienung
    gedrueckt: dict[int, float] = {}
    lang_gemeldet: set[int] = set()
    verbunden = [False]
    hinweis = [""]

    def taster_runter(nr):
        if nr in gedrueckt:
            return                                   # Tastatur-Wiederholung beim Halten
        gedrueckt[nr] = time.monotonic()
        taste_zeigen(nr, True)

    def taster_hoch(nr):
        seit = gedrueckt.pop(nr, None)
        taste_zeigen(nr, False)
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
        # LED mit Lichtschein
        c.itemconfigure(led, fill=ROT_AN if vib else ROT_AUS)
        c.itemconfigure(led_glanz, fill="#ffb3ad" if vib else "#6b2a26")
        for i, schein in enumerate(led_schein):
            c.itemconfigure(schein, fill=mischen(GEH_OBEN, ROT_AN, (0.18, 0.35, 0.6)[i]) if vib else "")
        # „Vibration“: das ganze Gerät zittert im Takt des Motors
        ziel = (2 if int(t * 40) % 2 else -2) if vib else 0
        if ziel != versatz[0]:
            c.move("pager", ziel - versatz[0], 0)
            versatz[0] = ziel
        # Verbindung
        for b in balken:
            c.itemconfigure(b, fill=GRUEN if verbunden[0] else "", outline=GRUEN if verbunden[0] else SCHRIFT_GRAU)
        c.itemconfigure(netz_text, text="verbunden" if verbunden[0] else "keine Verbindung",
                        fill=GRUEN if verbunden[0] else ROT)
        # Akku
        pct = max(0, min(100, int(sim.akku)))
        x0 = c.coords(akku_fuellung)[0]
        c.coords(akku_fuellung, x0, c.coords(akku_fuellung)[1], x0 + 22 * pct / 100, c.coords(akku_fuellung)[3])
        c.itemconfigure(akku_fuellung, fill=GRUEN if pct >= 50 else GELB if pct >= 20 else ROT)
        c.itemconfigure(akku_text, text=f"{pct} %")
        # Plakette in der Mitte: lautlos oder Ton
        if zustand.lautlos:
            c.itemconfigure(plakette, fill=GELB)
            c.itemconfigure(plakette_text, text="LAUTLOS", fill="#1a1a1a")
        elif zustand.ton(t) or (zustand.alarm_aktiv(t) and not ton.verfuegbar):
            c.itemconfigure(plakette, fill="#3a3f47")
            c.itemconfigure(plakette_text, text="♪ TON" if ton.verfuegbar else "♪ ohne Ton", fill="#e6e8eb")
        else:
            c.itemconfigure(plakette, fill="")
            c.itemconfigure(plakette_text, text="")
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
