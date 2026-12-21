#!/usr/bin/env python3
# Aufruf: python3 docs/bilder/erzeugen.py docs/bilder   (braucht nur Python 3, keine Pakete)
"""Erzeugt die Schaltbilder für docs/ANLEITUNG.md."""
import os, sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

C = dict(v33="#d62728", gnd="#222222", sda="#1f77b4", scl="#e6a700", sig="#2ca02c",
         bat="#9467bd", box="#f4f6f8", edge="#44505c", txt="#1b1f24", mute="#6a737d")

def svg(name, w, h, body):
    s = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Helvetica, Arial, sans-serif">
<rect width="{w}" height="{h}" fill="#ffffff"/>
{body}
</svg>'''
    open(os.path.join(OUT, name), "w").write(s)

def box(x, y, w, h, title, sub=None, fill=None):
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill or C["box"]}" stroke="{C["edge"]}" stroke-width="1.5"/>'
    s += f'<text x="{x+w/2}" y="{y+(h/2 if not sub else h/2-6)+5}" text-anchor="middle" font-size="15" font-weight="bold" fill="{C["txt"]}">{title}</text>'
    if sub:
        s += f'<text x="{x+w/2}" y="{y+h/2+16}" text-anchor="middle" font-size="12" fill="{C["mute"]}">{sub}</text>'
    return s

def line(pts, color, w=3, dash=None):
    d = " ".join(f"{x},{y}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round"{da}/>'

def text(x, y, t, size=13, anchor="start", color=None, bold=False):
    b = ' font-weight="bold"' if bold else ""
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color or C["txt"]}"{b}>{t}</text>'

def dot(x, y, color):
    return f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>'

def resistor(x, y, horiz=True, label=""):
    # 40 px Gehäuse, Mitte bei x,y
    if horiz:
        s = f'<rect x="{x-20}" y="{y-7}" width="40" height="14" fill="#fff" stroke="{C["txt"]}" stroke-width="2"/>'
        s += text(x, y-12, label, 12, "middle")
    else:
        s = f'<rect x="{x-7}" y="{y-20}" width="14" height="40" fill="#fff" stroke="{C["txt"]}" stroke-width="2"/>'
        s += text(x+14, y+4, label, 12)
    return s

def gnd(x, y):
    return (f'<line x1="{x-12}" y1="{y}" x2="{x+12}" y2="{y}" stroke="{C["gnd"]}" stroke-width="2.5"/>'
            f'<line x1="{x-7}" y1="{y+5}" x2="{x+7}" y2="{y+5}" stroke="{C["gnd"]}" stroke-width="2.5"/>'
            f'<line x1="{x-3}" y1="{y+10}" x2="{x+3}" y2="{y+10}" stroke="{C["gnd"]}" stroke-width="2.5"/>')

def legend(x, y, items):
    s = ""
    for i, (col, t) in enumerate(items):
        s += f'<line x1="{x}" y1="{y+i*20}" x2="{x+28}" y2="{y+i*20}" stroke="{col}" stroke-width="4"/>'
        s += text(x+36, y+i*20+4, t, 12)
    return s

# ---------------------------------------------------------------- 1 Verdrahtung Phase 1
b = text(20, 32, "Phase 1 – Verdrahtung am ESP32-C3-DevKitM-1", 18, bold=True)
b += box(40, 70, 170, 400, "ESP32-C3", "DevKitM-1")
pins = [("3V3", C["v33"]), ("GND", C["gnd"]), ("GPIO4 · SDA", C["sda"]), ("GPIO5 · SCL", C["scl"]),
        ("GPIO7", C["sig"]), ("GPIO6", C["sig"]), ("GPIO1", C["sig"]), ("GPIO3", C["sig"])]
py = {}
for i, (p, col) in enumerate(pins):
    y = 105 + i * 45
    py[p] = y
    b += f'<rect x="200" y="{y-7}" width="20" height="14" fill="{col}"/>'
    b += text(195, y+4, p, 12, "end")
# Schienen
b += line([(220, py["3V3"]), (300, py["3V3"])], C["v33"])
b += line([(300, 80), (300, 470)], C["v33"], 4)
b += text(304, 76, "+3,3 V Schiene", 11, color=C["v33"])
b += line([(220, py["GND"]), (330, py["GND"])], C["gnd"])
b += line([(330, 90), (330, 480)], C["gnd"], 4)
b += text(334, 496, "GND Schiene", 11, color=C["gnd"])
# OLED
b += box(560, 70, 190, 90, "OLED SSD1306", "I2C 0x3C")
for k, (lab, col, src) in enumerate([("VCC", C["v33"], 300), ("GND", C["gnd"], 330), ("SDA", C["sda"], None), ("SCL", C["scl"], None)]):
    yy = 84 + k * 20
    b += text(570, yy+4, lab, 11)
    if src:
        b += line([(src, yy), (560, yy)], col, 2.5); b += dot(src, yy, col)
b += line([(220, py["GPIO4 · SDA"]), (470, py["GPIO4 · SDA"]), (470, 124), (560, 124)], C["sda"])
b += line([(220, py["GPIO5 · SCL"]), (490, py["GPIO5 · SCL"]), (490, 144), (560, 144)], C["scl"])
# LED
b += box(560, 185, 190, 60, "LED rot", "über 220 Ω nach GND")
b += line([(220, py["GPIO7"]), (430, py["GPIO7"]), (430, 215), (560, 215)], C["sig"])
b += resistor(500, 215, True, "220 Ω")
# Motor
b += box(560, 265, 190, 70, "Motor-Treiber", "1 kΩ · BC337 · 1N4148")
b += line([(220, py["GPIO6"]), (410, py["GPIO6"]), (410, 300), (560, 300)], C["sig"])
b += resistor(500, 300, True, "1 kΩ")
# Taster
b += box(560, 360, 190, 45, "Taster 1", "Quittieren")
b += box(560, 420, 190, 45, "Taster 2", "Blättern")
b += line([(220, py["GPIO1"]), (390, py["GPIO1"]), (390, 382), (560, 382)], C["sig"])
b += line([(220, py["GPIO3"]), (370, py["GPIO3"]), (370, 442), (560, 442)], C["sig"])
# GND zu Modulen
for yy in (230, 325, 395, 455):
    b += line([(330, yy), (345, yy)], C["gnd"], 2); b += dot(330, yy, C["gnd"])
b += text(352, 233, "", 10)
b += text(220, 530, "Jedes Modul bekommt zusätzlich GND von der GND-Schiene.", 12, color=C["mute"])
b += text(220, 548, "Motor + hängt an der +3,3-V-Schiene (siehe Motor-Treiber).", 12, color=C["mute"])
b += legend(40, 500, [(C["v33"], "3,3 V"), (C["gnd"], "GND"), (C["sda"], "SDA (Daten)"), (C["scl"], "SCL (Takt)"), (C["sig"], "Signal")])
svg("01_verdrahtung_phase1.svg", 780, 610, b)

# ---------------------------------------------------------------- 2 Motor-Treiber
b = text(20, 32, "Motor-Treiber", 18, bold=True)
# 3V3
b += text(300, 70, "+3,3 V", 14, "middle", C["v33"], True)
b += line([(300, 78), (300, 100)], C["v33"])
b += line([(220, 100), (380, 100)], C["v33"])
# Motor links
b += line([(220, 100), (220, 140)], C["txt"], 2.5)
b += '<circle cx="220" cy="170" r="30" fill="#fff" stroke="#1b1f24" stroke-width="2.5"/>' + text(220, 177, "M", 20, "middle", bold=True)
b += text(160, 175, "Motor", 13, "end")
b += line([(220, 200), (220, 240)], C["txt"], 2.5)
# Diode rechts (Kathode oben)
b += line([(380, 100), (380, 145)], C["txt"], 2.5)
b += '<polygon points="365,185 395,185 380,155" fill="#1b1f24"/>'
b += '<line x1="363" y1="153" x2="397" y2="153" stroke="#1b1f24" stroke-width="3"/>'
b += line([(380, 185), (380, 240)], C["txt"], 2.5)
b += text(405, 165, "1N4148", 13); b += text(405, 182, "Strich (Kathode) oben", 11, color=C["mute"])
b += line([(220, 240), (380, 240)], C["txt"], 2.5)
b += dot(300, 240, C["txt"]); b += dot(300, 100, C["v33"])
# Transistor
b += line([(300, 240), (300, 275)], C["txt"], 2.5)
b += '<circle cx="300" cy="310" r="32" fill="#fff" stroke="#1b1f24" stroke-width="2"/>'
b += '<line x1="285" y1="290" x2="285" y2="330" stroke="#1b1f24" stroke-width="4"/>'
b += line([(285, 300), (300, 285), (300, 275)], C["txt"], 2.5)
b += line([(285, 320), (300, 335), (300, 350)], C["txt"], 2.5)
b += '<polygon points="300,335 289,332 296,325" fill="#1b1f24"/>'
b += text(340, 300, "BC337-25", 13, bold=True); b += text(340, 317, "C oben · B links · E unten", 11, color=C["mute"])
b += text(308, 268, "C", 12, color=C["mute"]); b += text(308, 362, "E", 12, color=C["mute"]); b += text(272, 305, "B", 12, color=C["mute"])
# Basis
b += line([(285, 310), (230, 310)], C["txt"], 2.5)
b += resistor(200, 310, True, "1 kΩ")
b += line([(180, 310), (90, 310)], C["sig"])
b += text(80, 314, "GPIO6", 14, "end", C["sig"], True)
# GND
b += line([(300, 350), (300, 390)], C["txt"], 2.5); b += gnd(300, 390)
# TO-92 Inset
b += f'<rect x="500" y="250" width="250" height="160" rx="8" fill="{C["box"]}" stroke="{C["edge"]}"/>'
b += text(625, 272, "BC337 von vorne (flache Seite)", 12, "middle", bold=True)
b += '<path d="M585,290 L665,290 L665,340 Q625,355 585,340 Z" fill="#333"/>'
b += text(625, 318, "BC337", 11, "middle", "#fff")
for i, (l, x) in enumerate([("C", 600), ("B", 625), ("E", 650)]):
    b += f'<line x1="{x}" y1="345" x2="{x}" y2="385" stroke="#888" stroke-width="3"/>'
    b += text(x, 402, l, 13, "middle", bold=True)
b += text(625, 425, "Herstellerdatenblatt prüfen!", 11, "middle", C["mute"])
b += text(20, 440, "GPIO6 = HIGH → Basisstrom ≈ 2,6 mA → Transistor leitet → Motor läuft (≈ 85 mA).", 13)
b += text(20, 460, "GPIO6 = LOW → Transistor sperrt → Diode fängt die Spannungsspitze der Motorspule ab.", 13)
svg("02_motor_treiber.svg", 780, 480, b)

# ---------------------------------------------------------------- 3 LED + Taster + Teiler
b = text(20, 32, "LED, Taster und Akku-Spannungsteiler", 18, bold=True)
# LED
b += text(30, 75, "LED", 14, bold=True)
b += text(30, 112, "GPIO7", 13, color=C["sig"], bold=True)
b += line([(80, 108), (120, 108)], C["sig"])
b += line([(160, 108), (200, 108)], C["txt"], 2.5)
b += resistor(140, 108, True, "220 Ω")
b += '<polygon points="200,93 200,123 228,108" fill="#d62728"/>'
b += '<line x1="230" y1="93" x2="230" y2="123" stroke="#1b1f24" stroke-width="3"/>'
b += text(214, 145, "Anode → Kathode", 11, "middle", C["mute"])
b += text(214, 160, "(langes Bein links)", 11, "middle", C["mute"])
b += line([(230, 108), (270, 108), (270, 125)], C["txt"], 2.5); b += gnd(270, 125)
# Taster
b += text(330, 75, "Taster (2×)", 14, bold=True)
b += text(330, 112, "GPIO1 / GPIO3", 13, color=C["sig"], bold=True)
b += line([(440, 108), (480, 108)], C["sig"])
b += '<circle cx="482" cy="108" r="3" fill="#1b1f24"/><circle cx="528" cy="108" r="3" fill="#1b1f24"/>'
b += '<line x1="482" y1="98" x2="526" y2="88" stroke="#1b1f24" stroke-width="2.5"/>'
b += '<line x1="505" y1="93" x2="505" y2="78" stroke="#1b1f24" stroke-width="2"/><line x1="495" y1="78" x2="515" y2="78" stroke="#1b1f24" stroke-width="2"/>'
b += line([(528, 108), (570, 108), (570, 125)], C["txt"], 2.5); b += gnd(570, 125)
b += text(330, 160, "Interner Pull-up: offen = HIGH, gedrückt = LOW", 11, color=C["mute"])
b += text(330, 175, "Der 6×6-Taster hat 4 Beine: je 2 sind innen verbunden.", 11, color=C["mute"])
b += text(330, 190, "Diagonal gegenüberliegende Beine benutzen.", 11, color=C["mute"])
# Teiler
b += text(30, 240, "Akku-Spannungsteiler (ab Phase 2)", 14, bold=True)
b += text(30, 282, "Akku +", 13, color=C["bat"], bold=True)
b += line([(90, 278), (140, 278)], C["bat"])
b += line([(140, 278), (140, 300)], C["txt"], 2.5)
b += resistor(140, 320, False, "100 kΩ")
b += line([(140, 340), (140, 380)], C["txt"], 2.5)
b += resistor(140, 400, False, "100 kΩ")
b += line([(140, 420), (140, 440)], C["txt"], 2.5); b += gnd(140, 440)
b += dot(140, 360, C["txt"])
b += line([(140, 360), (300, 360)], C["sig"])
b += text(310, 364, "GPIO0 (ADC)", 13, color=C["sig"], bold=True)
b += line([(220, 360), (220, 385)], C["txt"], 2)
b += '<line x1="208" y1="387" x2="232" y2="387" stroke="#1b1f24" stroke-width="2.5"/><line x1="208" y1="395" x2="232" y2="395" stroke="#1b1f24" stroke-width="2.5"/>'
b += line([(220, 395), (220, 420)], C["txt"], 2); b += gnd(220, 420)
b += text(240, 395, "100 nF", 12)
b += text(330, 400, "4,2 V Akku → 2,1 V am Pin", 12, color=C["mute"])
b += text(330, 416, "Software: U_Akku = U_Pin × 2", 12, color=C["mute"])
svg("03_led_taster_teiler.svg", 640, 470, b)

# ---------------------------------------------------------------- 4 Stromversorgung
b = text(20, 32, "Stromversorgung (Einzelbauteile)", 18, bold=True)
b += box(20, 80, 110, 60, "USB-C", "5 V")
b += box(170, 80, 130, 60, "TP4056", "Lader")
b += box(340, 80, 130, 60, "LiPo", "3,0–4,2 V")
b += box(510, 80, 110, 60, "Schalter")
b += line([(130, 110), (170, 110)], C["v33"])
b += line([(300, 100), (340, 100)], C["bat"]); b += text(303, 95, "B+", 10, color=C["mute"])
b += line([(300, 120), (320, 120), (320, 165), (490, 165), (490, 110), (510, 110)], C["bat"])
b += line([(565, 140), (565, 200)], C["bat"])
b += text(306, 135, "OUT+", 10, color=C["mute"])
b += text(575, 230, "Akkuschiene 3,0–4,2 V", 11, color=C["bat"])
b += line([(565, 200), (565, 260)], C["bat"], 4)
b += line([(150, 260), (720, 260)], C["bat"], 4)
b += box(90, 320, 140, 70, "LDO 3,3 V", "MCP1700 / HT7333")
b += box(300, 320, 150, 70, "SIM7080G", "direkt am Akku")
b += box(520, 320, 180, 70, "Spannungsteiler", "→ ADC")
b += line([(160, 260), (160, 320)], C["bat"]); b += line([(375, 260), (375, 320)], C["bat"]); b += line([(610, 260), (610, 320)], C["bat"])
b += '<line x1="455" y1="296" x2="485" y2="296" stroke="#1b1f24" stroke-width="2.5"/><line x1="455" y1="304" x2="485" y2="304" stroke="#1b1f24" stroke-width="2.5"/>'
b += line([(470, 260), (470, 296)], C["bat"], 2); b += line([(470, 304), (470, 318)], C["txt"], 2); b += gnd(470, 318)
b += text(492, 292, "Elko 470 µF", 11)
b += line([(160, 390), (160, 440)], C["v33"])
b += line([(40, 440), (420, 440)], C["v33"], 4)
b += text(430, 444, "+3,3 V: ESP32, OLED, SX1278, LED, INA219, Motor", 12, color=C["v33"])
b += text(20, 490, "Warum? Der Regler auf dem Dev-Board braucht ca. 1,1 V Reserve und bekäme aus dem LiPo nur ~2,6 V.", 12, color=C["mute"])
b += text(20, 508, "Das Modem zieht Stromspitzen von mehreren 100 mA – darum direkt am Akku mit Elko.", 12, color=C["mute"])
b += text(20, 526, "Beim LilyGO T-SIM7080G-S3 übernimmt die eingebaute PMU all das.", 12, color=C["mute"])
svg("04_stromversorgung.svg", 780, 545, b)

# ---------------------------------------------------------------- 5 SX1278 am Pi
b = text(20, 32, "SX1278 an Raspberry Pi (Pi 4 oder Zero 2 W)", 18, bold=True)
b += f'<rect x="40" y="60" width="150" height="430" rx="8" fill="#2e7d32"/>'
b += text(115, 82, "GPIO-Leiste", 13, "middle", "#fff", True)
used = {1: ("3V3", C["v33"]), 6: ("GND", C["gnd"]), 18: ("GPIO24", C["sig"]), 19: ("GPIO10 MOSI", C["sda"]),
        21: ("GPIO9 MISO", C["sda"]), 22: ("GPIO25", C["sig"]), 23: ("GPIO11 SCLK", C["scl"]), 24: ("GPIO8 CE0", C["scl"])}
coords = {}
for n in range(1, 27):
    row = (n - 1) // 2
    x = 95 if n % 2 else 135
    y = 100 + row * 29
    coords[n] = (x, y)
    col = used.get(n, (None, "#c8c8c8"))[1]
    b += f'<rect x="{x-8}" y="{y-8}" width="16" height="16" fill="{col}" stroke="#fff"/>'
b += text(115, 480, "Pin 1 = eckiges Pad", 10, "middle", "#fff")
b += box(560, 140, 180, 300, "SX1278", "433 MHz")
sx = [("VCC", 1), ("GND", 6), ("SCK", 23), ("MOSI", 19), ("MISO", 21), ("NSS", 24), ("RST", 22), ("DIO0", 18)]
for i, (lab, pin) in enumerate(sx):
    yy = 175 + i * 32
    x, y = coords[pin]
    col = used[pin][1]
    lx = 260 + i * 14
    b += line([(x + 8 if pin % 2 else x + 28, y), (lx, y), (lx, yy), (560, yy)], col, 2.5)
    if pin % 2 == 0: b += line([(x + 8, y), (x + 28, y)], col, 2.5)
    b += text(570, yy + 4, lab, 12, bold=True)
    b += text(552, yy - 5, f"Pin {pin} · {used[pin][0]}", 10, "end", C["mute"])
for n,(x,y) in coords.items():
    if n % 2 == 0:
        b += f'<rect x="{x+10}" y="{y-7}" width="16" height="14" fill="#2e7d32"/>'
    b += text(x - 14 if n % 2 else x + 12, y + 4, str(n), 10, "end" if n % 2 else "start", "#fff")
b += '<line x1="740" y1="180" x2="765" y2="180" stroke="#1b1f24" stroke-width="2.5"/><line x1="765" y1="180" x2="765" y2="110" stroke="#1b1f24" stroke-width="3"/>'
b += text(765, 100, "Antenne", 12, "middle", bold=True)
b += text(560, 470, "Nie ohne Antenne senden!", 13, color=C["v33"], bold=True)
b += text(560, 488, "Nur 3,3 V – nie an 5 V (Pin 2/4).", 12, color=C["mute"])
svg("05_sx1278_pi.svg", 800, 510, b)

# ---------------------------------------------------------------- 6 CAD-Timing
b = text(20, 32, "Getakteter Funkempfang (CAD) – warum der Sender eine lange Präambel braucht", 16, bold=True)
b += text(20, 90, "Pager", 14, bold=True)
b += text(20, 190, "Sender", 14, bold=True)
x0, sc = 100, 140  # 140 px je Sekunde
for t in range(0, 6):
    xx = x0 + t * sc
    b += f'<line x1="{xx}" y1="55" x2="{xx}" y2="240" stroke="#e1e4e8"/>' + text(xx, 262, f"{t} s", 11, "middle", C["mute"])
b += line([(x0, 100), (x0 + 5 * sc, 100)], C["mute"], 2)
for k in range(3):
    cx = x0 + k * 2 * sc + 0.3 * sc
    b += f'<rect x="{cx}" y="78" width="{0.1*sc}" height="22" fill="{C["sig"]}"/>'
b += text(x0 + 0.3 * sc + 20, 72, "CAD ~0,1 s", 11, color=C["sig"])
b += text(x0 + 1.15 * sc, 118, "Schlaf ~2 s", 11, "middle", C["mute"])
# Empfang nach Treffer
hit = x0 + 2.3 * sc
b += f'<rect x="{hit}" y="78" width="{1.3*sc}" height="22" fill="{C["sda"]}" opacity="0.85"/>'
b += text(hit + 0.65 * sc, 93, "Empfang", 11, "middle", "#fff", True)
# Sender
ps = x0 + 1.4 * sc
b += f'<rect x="{ps}" y="170" width="{2.2*sc}" height="26" fill="{C["scl"]}"/>'
b += text(ps + 1.1 * sc, 188, "Präambel > 2,1 s", 12, "middle", bold=True)
b += f'<rect x="{ps+2.2*sc}" y="170" width="{0.4*sc}" height="26" fill="{C["v33"]}"/>'
b += text(ps + 2.4 * sc, 188, "Daten", 11, "middle", "#fff", True)
b += line([(hit + 0.05 * sc, 170), (hit + 0.05 * sc, 104)], C["txt"], 1.5, "4,3")
b += text(hit + 10, 150, "CAD trifft Präambel → Modul bleibt wach", 11)
b += text(20, 290, "Der Pager prüft nur alle ~2 s kurz den Kanal (≈ 5 % der Zeit wach → ≈ 0,6 mA statt ≈ 11 mA).", 12)
b += text(20, 308, "Weil die Präambel länger ist als eine Schlafpause, trifft jede Prüfung sie spätestens beim nächsten Mal.", 12)
svg("06_cad_timing.svg", 840, 325, b)

# ---------------------------------------------------------------- 7 Steckbrett
b = text(20, 32, "So ist ein Steckbrett innen verbunden (400 Kontakte)", 18, bold=True)
X0, Y0, dx = 60, 70, 18
cols = 30
def hole(x, y, col="#bbb"):
    return f'<rect x="{x-4}" y="{y-4}" width="8" height="8" rx="1.5" fill="{col}"/>'
b += f'<rect x="30" y="50" width="{cols*dx+60}" height="330" rx="10" fill="#f7f7f2" stroke="#ccc"/>'
# Schienen oben
for r, (yy, col) in enumerate([(70, C["v33"]), (88, C["sda"])]):
    b += f'<line x1="{X0-10}" y1="{yy}" x2="{X0+cols*dx-10}" y2="{yy}" stroke="{col}" stroke-width="2" opacity="0.5"/>'
    for c in range(cols):
        if c % 6 != 5: b += hole(X0 + c * dx, yy)
b += text(X0 + cols * dx + 5, 74, "+", 14, color=C["v33"], bold=True); b += text(X0 + cols * dx + 5, 92, "−", 14, color=C["sda"], bold=True)
# Felder a-e, f-j
for half, ys in enumerate([range(5), range(5)]):
    for r in ys:
        yy = 125 + r * dx + half * 120
        lab = "abcde"[r] if half == 0 else "fghij"[r]
        b += text(X0 - 22, yy + 4, lab, 10, color=C["mute"])
        for c in range(cols):
            b += hole(X0 + c * dx, yy)
for c in (3, 4):
    xx = X0 + c * dx
    b += f'<rect x="{xx-6}" y="{125-8}" width="12" height="{4*dx+16}" fill="none" stroke="{C["sig"]}" stroke-width="2"/>'
    b += f'<rect x="{xx-6}" y="{245-8}" width="12" height="{4*dx+16}" fill="none" stroke="{C["sig"]}" stroke-width="2"/>'
b += f'<rect x="{X0-10}" y="{220}" width="{cols*dx}" height="10" fill="#e5e5dc"/>'
b += text(X0 + cols * dx / 2, 214, "Mittelrinne – trennt oben und unten", 11, "middle", C["mute"])
for r, (yy, col) in enumerate([(345, C["v33"]), (363, C["sda"])]):
    b += f'<line x1="{X0-10}" y1="{yy}" x2="{X0+cols*dx-10}" y2="{yy}" stroke="{col}" stroke-width="2" opacity="0.5"/>'
    for c in range(cols):
        if c % 6 != 5: b += hole(X0 + c * dx, yy)
b += text(30, 410, "Grün umrandet: Je 5 Löcher einer Spalte (a–e bzw. f–j) sind miteinander verbunden.", 12)
b += text(30, 428, "Rot/Blau: Die Längsschienen (+ / −) laufen über die ganze Länge (bei manchen Brettern in der Mitte geteilt – messen!).", 12)
b += text(30, 446, "Das ESP32-Board wird über die Mittelrinne gesteckt, damit sich gegenüberliegende Pins nicht kurzschließen.", 12)
svg("00_steckbrett.svg", 680, 465, b)
print("ok")

# ---------------------------------------------------------------- 7 LilyGO Verdrahtung
b = text(20, 32, "LilyGO T-SIM7080G-S3 – eigene Bauteile an den freien Pins", 18, bold=True)
b += f'<rect x="40" y="60" width="230" height="470" rx="10" fill="#1d1d1d"/>'
b += text(155, 88, "T-SIM7080G-S3", 15, "middle", "#fff", True)
b += text(155, 106, "ESP32-S3 · SIM7080G · AXP2101", 11, "middle", "#bbb")
# fest belegt
b += f'<rect x="58" y="420" width="194" height="96" rx="6" fill="#333"/>'
b += text(155, 440, "intern fest belegt", 11, "middle", "#ddd", True)
for i, t in enumerate(["Modem: 41 · 4 · 5 · 3 · 42", "PMU: 15 · 7 · 6", "SD: 38 · 39 · 40", "PSRAM: 35–37 (tabu)"]):
    b += text(155, 458 + i * 15, t, 10.5, "middle", "#bbb")
pins = [("3V3", C["v33"]), ("GND", C["gnd"]), ("IO13 · SDA", C["sda"]), ("IO21 · SCL", C["scl"]),
        ("IO2", C["sig"]), ("IO1", C["sig"]), ("IO16", C["sig"]), ("IO17", C["sig"])]
py = {}
for i, (p, col) in enumerate(pins):
    y = 135 + i * 35
    py[p] = y
    b += f'<rect x="262" y="{y-7}" width="20" height="14" fill="{col}"/>'
    b += text(254, y + 4, p, 12, "end", "#fff")
b += line([(282, py["3V3"]), (330, py["3V3"])], C["v33"]); b += line([(330, 115), (330, 420)], C["v33"], 4)
b += text(326, 108, "+3,3 V", 11, "end", C["v33"])
b += line([(282, py["GND"]), (355, py["GND"])], C["gnd"]); b += line([(355, 125), (355, 430)], C["gnd"], 4)
b += text(359, 444, "GND", 11, color=C["gnd"])
b += box(590, 70, 190, 90, "OLED SSD1306", "I2C 0x3C")
for k, (lab, col, src) in enumerate([("VCC", C["v33"], 330), ("GND", C["gnd"], 355), ("SDA", C["sda"], None), ("SCL", C["scl"], None)]):
    yy = 84 + k * 20
    b += text(600, yy + 4, lab, 11)
    if src: b += line([(src, yy), (590, yy)], col, 2.5); b += dot(src, yy, col)
b += line([(282, py["IO13 · SDA"]), (500, py["IO13 · SDA"]), (500, 124), (590, 124)], C["sda"])
b += line([(282, py["IO21 · SCL"]), (520, py["IO21 · SCL"]), (520, 144), (590, 144)], C["scl"])
b += box(590, 185, 190, 55, "LED rot", "220 Ω → GND")
b += line([(282, py["IO2"]), (460, py["IO2"]), (460, 212), (590, 212)], C["sig"]); b += resistor(540, 212, True, "220 Ω")
b += box(590, 260, 190, 60, "Motor-Treiber", "1 kΩ · BC337 · 1N4148")
b += line([(282, py["IO1"]), (440, py["IO1"]), (440, 290), (590, 290)], C["sig"]); b += resistor(540, 290, True, "1 kΩ")
b += box(590, 340, 190, 40, "Taster 1", None)
b += box(590, 395, 190, 40, "Taster 2", None)
b += line([(282, py["IO16"]), (420, py["IO16"]), (420, 360), (590, 360)], C["sig"])
b += line([(282, py["IO17"]), (400, py["IO17"]), (400, 415), (590, 415)], C["sig"])
b += text(200, 560, "Alle Pins vor dem Verdrahten mit der Pinout-Grafik des Boards abgleichen!", 12, color=C["v33"], bold=True)
b += text(200, 578, "SX1278 (Phase 4): SCK 12 · MOSI 11 · MISO 10 · NSS 9 · RST 14 · DIO0 47 · DIO1 48", 12, color=C["mute"])
b += legend(40, 560, [(C["v33"], "3,3 V"), (C["gnd"], "GND"), (C["sda"], "SDA"), (C["scl"], "SCL"), (C["sig"], "Signal")])
svg("07_lilygo_verdrahtung.svg", 800, 665, b)

# ---------------------------------------------------------------- 8 LilyGO Strom
b = text(20, 32, "LilyGO – Stromversorgung über die PMU AXP2101", 18, bold=True)
b += box(20, 80, 130, 60, "USB-C", "5 V, Laden + Upload")
b += box(20, 160, 130, 60, "Solar (opt.)", "4,4–6 V")
b += box(20, 250, 130, 70, "18650", "3,5–4,2 V, flat-top")
b += box(230, 120, 200, 200, "AXP2101", "PMU")
b += line([(150, 110), (230, 150)], C["v33"]); b += line([(150, 190), (230, 200)], C["scl"]); b += line([(150, 285), (230, 270)], C["bat"])
b += text(330, 250, "Laden 4,2 V · 500 mA", 11, "middle", C["mute"]); b += text(330, 266, "Schutz Kurzschluss/Überlast", 11, "middle", C["mute"]); b += text(330, 282, "Akku-Messung per I2C", 11, "middle", C["mute"])
rails = [("DC1", "ESP32-S3", "nie verstellen!", C["v33"]), ("DC3", "SIM7080G (3,0 V)", "per Software ein/aus", C["bat"]),
         ("BLDO1", "Pegelwandler ESP – Modem", "nie abschalten!", C["v33"]), ("BLDO2", "GPS-Antenne", "nicht benötigt", C["mute"]),
         ("ALDO3", "SD-Karte", "nicht benötigt", C["mute"]), ("ALDO1/2/4", "Kamera", "nicht bestückt", C["mute"])]
for i, (r, ziel, hinweis, col) in enumerate(rails):
    y = 90 + i * 45
    b += line([(430, 220), (470, 220), (470, y), (520, y)], col, 2.5)
    b += f'<rect x="520" y="{y-16}" width="270" height="34" rx="6" fill="{C["box"]}" stroke="{C["edge"]}"/>'
    b += text(530, y + 4, r, 12, bold=True); b += text(610, y - 1, ziel, 12); b += text(610, y + 13, hinweis, 10.5, color=col if col != C["mute"] else C["mute"])
b += text(20, 380, "Eigene Bauteile (OLED, Motor, LED, SX1278) hängen am 3V3-Pin der Stiftleiste.", 12)
b += text(20, 398, "Kein LDO, kein Ladeplatinen-Modul, kein Spannungsteiler nötig – das erledigt die PMU.", 12)
b += text(20, 416, "Seitenschalter neben USB muss auf ON stehen, sonst startet das Board nicht vom Akku.", 12, color=C["v33"])
svg("08_lilygo_stromversorgung.svg", 810, 435, b)
print("ok2")
