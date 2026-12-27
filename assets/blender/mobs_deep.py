# The deep-sea guardians as box-mobs (see boxlib.py): lure fishers, fang fish, a barbel dragon and a
# fish that swallowed something bigger than itself. Four body plans, four clip sets:
#   DeepAnglerClips (Event Horizon Angler, Anglerfish)   DeepViperClips (Viperfish, Sloane's Viperfish)
#   DeepDragonClips (Dragonfish)                         DeepSwallowerClips (Black Swallower)
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403


# ================================================================ shape helpers
def trim(rows):
    """cuts empty border rows and columns off a mask (the mesh must fill its box)"""
    while not rows[0].strip("."):
        rows = rows[1:]
    while not rows[-1].strip("."):
        rows = rows[:-1]
    while all(r[0] == "." for r in rows):
        rows = [r[1:] for r in rows]
    while all(r[-1] == "." for r in rows):
        rows = [r[:-1] for r in rows]
    return rows


def needles(w, teeth, h, up=True):
    """a gum row with needle teeth: teeth = {column: height} (height > 4: two pixels wide at the root)"""
    g = [["."] * w for _ in range(h)]
    g[h - 1] = ["#"] * w
    for i, n in teeth.items():
        for k in range(1, n + 1):
            if h - 1 - k >= 0:
                g[h - 1 - k][i] = "#"
                if n > 4 and k <= n // 2 and i + 1 < w:
                    g[h - 1 - k][i + 1] = "#"
    rows = ["".join(r) for r in g]
    return rows if up else rows[::-1]


def disc(w, h, cx, cy, r_out, r_in=0.0, ragged=None):
    """pixels between two circles; ragged(angle) trims the outer edge"""
    rows = []
    for j in range(h):
        r = ""
        for i in range(w):
            x, y = i + 0.5 - cx, j + 0.5 - cy
            d = math.hypot(x, y)
            out = r_out - (ragged(math.atan2(y, x)) if ragged else 0)
            r += "#" if r_in <= d <= out else "."
        rows.append(r)
    return rows


# ================================================================ paint helpers
def shade(c, P, lo=0.62, hi=0.16):
    """dark back, main colour, pale belly, with clean checkered seams"""
    back, top, belly = P["back"], P["top"], P["belly"]
    if c.face == "top":
        c.fill(back)
        for j in range(c.h):
            for i in (0, -1):
                c.put(i, j, top if j % 2 else mix(top, back, 0.5))
        return
    if c.face == "bottom":
        c.fill(belly)
        return
    a, b = max(1, round(c.h * hi)), round(c.h * lo)
    for j in range(c.h):
        c.row(j, back if j < a else top if j < b else belly)
    for i in range(c.w):
        if i % 2:
            c.put(i, a, mix(back, top, 0.35))
        if (i // 2) % 2 and b < c.h:
            c.put(i, b, mix(top, belly, 0.45))
        if i % 4 == 1 and b + 1 < c.h:
            c.put(i, b + 1, mix(top, belly, 0.6))


def blots(c, col, n, light=None, j1=None):
    """soft plus-shaped blotches, kept apart"""
    seen = []
    top = max(3, j1 or c.h - 2)
    for _ in range(n * 6):
        i, j = c.rnd.randrange(1, max(2, c.w - 1)), c.rnd.randrange(1, top)
        if len(seen) >= n or any(abs(i - a) + abs(j - b) < 5 for a, b in seen):
            continue
        seen.append((i, j))
        for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            c.put(max(0, min(c.w - 1, i + a)), max(0, min(c.h - 1, j + b)), col)
        if light:
            c.put(i, j, light)


def bright(c, col):
    c.fill(col)
    c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}


def tooth_paint(c, P, up):
    """ivory needles, pink at the gum, white tips"""
    bright(c, P["tooth"])
    c.row(-1 if up else 0, P["gum"])
    j = c.h - 2 if up else 1
    for i in range(c.w):
        c.put(i, j, mix(P["tooth"], P["gum"], 0.25), True)


def rays(c, dark, light, tip=None, tips=2, vertical=False):
    """fin rays: every second pixel row (or column) is darker, bright far edge"""
    for j in range(c.h):
        for i in range(c.w):
            c.put(i, j, dark if (i if vertical else j) % 2 else light)
    if tip:
        for j in range(c.h):
            for i in range(c.w):
                if (j < tips if vertical else i >= c.w - tips):
                    c.put(i, j, tip, True)


W_ = (255, 250, 236)

# ================================================================ ANGLERS
ANG_TAIL = [
    "......###.",
    "....######",
    "..#######.",
    ".#########",
    "#########.",
    "##########",
    "#########.",
    "##########",
    "#########.",
    "##########",
    "#########.",
    ".#########",
    "..#######.",
    "....######",
    "......###.",
]
ANG_PEC = ["###....", "######.", "#######", "######.", "#######", "#####.."]
ANG_DORSAL = [
    "....#.#.#",
    "..#.#.###",
    "..#######",
    ".########",
    "#########",
]
ANG_ANAL = [r for r in reversed(ANG_DORSAL[1:])]
BROW = ["####...........####", "######.......######", "...#####...#####..."]


def wave(a):
    return 1.6 * (0.5 + 0.5 * math.sin(a * 9)) + 0.8 * (0.5 + 0.5 * math.sin(a * 17 + 1))


EVT_TAIL = trim(disc(12, 23, -1.0, 11.5, 12.6, 0, wave))
EVT_PEC = trim(disc(10, 38, -10.5, 19, 19.4, 0, wave))
EVT_DORSAL = trim([r[:13] for r in disc(16, 10, 7.0, 10.0, 9.0, 3.0)])
RING_A = trim(disc(13, 13, 6.5, 6.5, 6.5, 2.7))
RING_B = trim(disc(11, 11, 5.5, 5.5, 5.4, 2.6))
HALO = trim(disc(13, 13, 6.5, 6.5, 6.5, 3.0))


def angler(event=False):
    """a ball with a face: two crossed boxes make the round body, the lower jaw sticks out past the upper"""
    b = [
        Box("Body", (0, 4.8, 1), (0, 5.0, 1.0), (7.33, 5.67, 5.67)),
        Box("Core", (0, 4.8, 1), (0, 5.0, 1.0), (5.33, 8.33, 4.33), "Body"),
        Box("Rump", (0, 4.8, 3.5), (0, 4.9, 4.6), (4.67, 4.67, 2.67), "Body"),
        Box("TailBase", (0, 4.9, 5.6), (0, 4.9, 6.5), (1.67, 2.33, 2.0), "Rump"),
        Box("Head", (0, 5.2, -1.4), (0, 6.0, -2.9), (6.33, 3.67, 4.0), "Body"),
        Box("Crown", (0, 7.7, -2.2), (0, 8.0, -2.2), (4.67, 1.0, 3.0), "Head"),
        Box("Brow", (0, 7.4, -4.9), (0, 7.3, -4.95), parent="Head", mask=BROW, plane="front", thick=0.5),
        Box("Jaw", (0, 3.2, -1.0), (0, 2.6, -3.6), (6.67, 2.0, 6.0), "Body"),
        Box("Chin", (0, 3.4, -6.1), (0, 3.7, -6.2), (6.0, 1.33, 1.2), "Jaw"),
        Box("TeethLow", (0, 4.3, -6.3), (0, 5.45, -6.35), parent="Chin", plane="front", thick=0.33,
            mask=needles(17, {0: 3, 2: 7, 5: 3, 7: 5, 9: 4, 11: 3, 13: 7, 16: 3}, 8)),
        Box("TeethTop", (0, 4.3, -4.7), (0, 3.45, -4.65), parent="Head", plane="front", thick=0.33,
            mask=needles(17, {1: 3, 4: 6, 7: 3, 9: 4, 11: 6, 15: 3}, 7, up=False)),
        Box("Rod1", (0, 8.3, -2.4), (0, 9.7, -2.4), (0.67, 3.0, 0.67), "Crown"),
        Box("Rod2", (0, 11.0, -2.4), (0, 11.0, -4.1), (0.5, 0.5, 3.67), "Rod1"),
        Box("Line", (0, 11.0, -5.75), (0, 10.5, -5.75), (0.33, 1.33, 0.33), "Rod2"),
    ]
    b += pair("TeethSide", (3.0, 3.6, -4.0), (3.05, 4.3, -3.9), parent="Jaw", thick=0.33,
              mask=needles(11, {1: 5, 4: 2, 6: 4, 9: 2}, 6))
    tail, pec, dor, ana = (EVT_TAIL, EVT_PEC, EVT_DORSAL, ANG_ANAL) if event else (ANG_TAIL, ANG_PEC, ANG_DORSAL, ANG_ANAL)
    b += [
        Box("Tail", (0, 4.9, 7.3), (0, 4.9, 7.1 + len(tail[0]) / 6), parent="TailBase", mask=tail, thick=0.5),
        Box("Dorsal", (0, 7.1, 4.4), (0, 7.05 + len(dor) / 6, 4.6), parent="Rump", mask=dor, thick=0.4),
        Box("Anal", (0, 2.7, 4.4), (0, 2.75 - len(ana) / 6, 4.6), parent="Rump", mask=ana, thick=0.4),
    ]
    if event:
        b += pair("Pec", (3.5, 4.5, 1.6), (3.45 + len(pec[0]) / 6, 4.5, 1.6), mask=pec, plane="top", thick=0.4, parent="Body")
        b += [
            Box("Lure", (0, 9.95, -5.75), (0, 9.1, -5.75), (1.67, 1.67, 1.67), "Line"),
            Box("Strands", (0, 9.1, -5.75), (0, 9.1, -5.75), (0.4, 4.0, 0.4), "Lure", glow=(255, 236, 200)),
            Box("Ring1", (0, 9.1, -5.75), (0, 9.1, -5.75), parent="Lure", mask=RING_A, plane="top", thick=0.33, glow=(255, 122, 30), light=22),
            Box("Ring2", (0, 9.1, -5.75), (0, 9.1, -5.75), parent="Lure", mask=RING_B, plane="top", thick=0.33, glow=(255, 206, 84)),
            Box("Halo", (0, 4.9, 6.7), (0, 4.9, 6.7), parent="TailBase", mask=HALO, plane="front", thick=0.33, glow=(255, 122, 30)),
        ]
    else:
        b += pair("Pec", (3.5, 4.0, 1.2), (3.45 + len(pec[0]) / 6, 4.0, 1.6), mask=pec, plane="top", thick=0.4, parent="Body")
        b += [
            Box("Lure", (0, 9.95, -5.75), (0, 9.1, -5.75), (1.67, 1.5, 1.67), "Line", glow=(70, 255, 214), light=20),
            Box("LureCap", (0, 9.95, -5.75), (0, 9.8, -5.75), (2.0, 0.5, 2.0), "Lure"),
            Box("Strands", (0, 8.5, -5.75), (0, 7.8, -5.75), parent="Lure", plane="front", thick=0.33, mask=["#####", "#.#.#", "#.#.#", "..#.#", "..#.."]),
        ]
    return b


def angler_paint(c, box, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if box.startswith("Teeth"):
        return tooth_paint(c, P, box != "TeethTop")
    if box in ("Body", "Core", "Rump", "TailBase"):
        shade(c, P, 0.66 if box != "Core" else 0.78, 0.12 if box != "Core" else 0.3)
        if box == "Body" and c.face == "front":  # what you see down the throat
            c.rect(1, 6, c.w - 2, c.h - 6, P["throat"])
            c.rect(6, 8, c.w - 12, c.h - 8, mul(P["throat"], 0.55))
    elif box == "Head":
        shade(c, P, 0.8, 0.12)
        if c.face == "bottom":  # ribbed palate
            c.fill(P["mouth"])
            c.stripes(mul(P["mouth"], 0.8), 3, 1, start=1, vertical=False)
        elif c.face == "front":
            c.rect(8, 6, 1, 1, back)
            c.rect(10, 6, 1, 1, back)
            c.row(-1, P["gum"])
        elif c.side:
            c.rect(0, c.h - 1, c.w - 2, 1, P["gum"])
    elif box == "LureCap":
        c.fill(P["fin"])
        c.border(back)
    elif box == "Crown":
        c.fill(back)
        if c.side:
            c.row(-1, top)
    elif box == "Brow":
        c.fill(mul(back, 0.72))
    elif box in ("Jaw", "Chin"):
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            if box == "Jaw":
                c.rect(c.w // 2 - 3, 3, 6, c.h - 5, P["tongue"])
                c.rect(c.w // 2, 4, 1, c.h - 7, mul(P["tongue"], 0.8))
        elif c.face == "back" and box == "Chin":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(0, P["gum"])
    elif box in ("Tail", "Dorsal", "Anal"):
        v = box != "Tail"
        rays(c, P["ray"], P["fin"], P["tip"], 1, v)
        if box == "Anal":
            rays(c, P["ray"], P["fin"], None, 0, True)
    elif box.startswith("Pec"):
        rays(c, P["ray"], P["fin"])
        c.col(-1 if box.endswith("R") else 0, P["tip"])
    elif box in ("Rod1", "Rod2", "Line"):
        c.fill(top)
        c.stripes(P["rod"], 3, 1, start=1, vertical=box == "Rod2" and c.face != "front")
    elif box == "Strands":
        bright(c, P["tip"])
        c.row(0, P["rod"])
    P["mark"](c, box, P)


def ang_mark(c, box, P):
    """soft dark blotches and rows of tiny teal sense organs"""
    if box in ("Body", "Rump", "Head", "Core") and c.face not in ("bottom",) and not (box == "Body" and c.face == "front"):
        blots(c, P["back"], max(1, c.w * c.h // 60), P["wart"], round(c.h * 0.62) if c.face != "top" else None)
    if c.side:
        if box == "Body":
            for i in range(1, c.w, 3):
                c.put(i, 7 + (i // 3) % 2, P["dot"], True)
        if box == "Rump":
            for i in range(1, c.w, 3):
                c.put(i, 7 + (i // 3) % 2, P["dot"], True)
        if box == "Head":
            for i, j in ((4, 6), (6, 7), (8, 6), (10, 7)):
                c.put(i, j, P["dot"], True)
        if box == "Jaw":
            for i in range(2, c.w - 3, 3):
                c.put(i, 3, P["dot"], True)


HOT = ((255, 246, 214), (255, 206, 84), (255, 138, 36), (206, 56, 26), (110, 20, 48))


def heat(d):
    return HOT[max(0, min(4, int(d)))]


def evt_mark(c, box, P):
    """a black hole burnt into each flank, light bent round it, stars pulled into streaks"""
    if box in ("PecL", "PecR"):  # one half of the accretion disc
        for j in range(c.h):
            for i in range(c.w):
                x = (i if box == "PecR" else c.w - 1 - i) + 0.5 + 10.5
                d = math.hypot(x, j + 0.5 - c.h / 2)
                c.put(i, j, P["back"] if 15.2 < d < 16.2 else heat((d - 10.3) / 2.1 if d < 15.7 else (d - 14.4) / 1.6 + 1), True)
        return
    if box == "Tail":
        for j in range(c.h):
            for i in range(c.w):
                d = math.hypot(i + 1.5, j + 0.5 - c.h / 2)
                c.put(i, j, P["back"] if 6.2 < d < 7.4 else heat(d / 2.2 if d < 7 else (d - 7) / 1.4 + 1), True)
        return
    if box == "Dorsal":
        for j in range(c.h):
            for i in range(c.w):
                d = math.hypot(i + 0.5 - 6.5, j + 0.5 - c.h)
                c.put(i, j, heat((d - 2.5) / 1.5), True)
        return
    if box in ("Body", "Rump", "Core", "Head", "Crown", "TailBase") and c.face not in ("bottom", "front") or (box in ("Head",) and c.face == "front"):
        for _ in range(max(1, c.w * c.h // 34)):  # streaks
            i, j, n = c.rnd.randrange(c.w), c.rnd.randrange(1, max(2, round(c.h * 0.9))), c.rnd.choice((1, 1, 2, 3))
            col = c.rnd.choice((P["star"], P["star"], P["dot"]))
            c.rect(i, j, n if c.side else 1, 1 if c.side else n, col, True)
    if box == "Body" and c.side:
        cx, cy = 8.5, 7.0
        for j in range(c.h):
            for i in range(c.w):
                d = math.hypot(i + 0.5 - cx, (j + 0.5 - cy))
                if d < 3.1:
                    c.put(i, j, (4, 0, 8), True)
                elif d < 4.2:
                    c.put(i, j, HOT[0] if j < cy else HOT[1], True)
                elif d < 5.2:
                    c.put(i, j, HOT[2], True)
                elif d < 6.3:
                    c.put(i, j, HOT[4], True)
                elif abs(j + 0.5 - cy) < 1:  # the disc seen edge-on
                    c.put(i, j, HOT[2] if d < 8 else HOT[3], True)
    if box == "Lure":
        bright(c, (6, 0, 12))
        if c.face in ("top", "bottom"):
            return
        c.put(1, 1, (60, 30, 90), True)
    if box in ("Rod1", "Rod2", "Line"):
        c.fill((44, 22, 70))
        c.stripes(HOT[2], 3, 1, start=1, vertical=box == "Rod2" and c.face != "front")


ANGLER = dict(top=(94, 66, 138), back=(62, 42, 98), belly=(168, 124, 178), wart=(126, 94, 172), dot=(110, 255, 220),
              mouth=(206, 58, 108), throat=(110, 20, 62), tongue=(244, 122, 150), gum=(150, 40, 88), tooth=W_,
              fin=(142, 96, 176), ray=(88, 58, 128), tip=(96, 240, 210), rod=(150, 116, 190), mark=ang_mark, lid=(62, 42, 98))
EVENT = dict(top=(42, 20, 70), back=(20, 8, 40), belly=(86, 34, 92), dot=(255, 176, 90), star=(226, 206, 255),
             mouth=(255, 122, 30), throat=(120, 24, 20), tongue=(255, 206, 84), gum=(150, 40, 30), tooth=(255, 252, 244),
             fin=(120, 40, 60), ray=(60, 16, 54), tip=(255, 138, 36), rod=(255, 138, 36), mark=evt_mark, lid=(20, 8, 40))


# ---------------------------------------------------------------- angler clips
def rod(lean, curl, ph=None, amp=0.0, side=0.0, f=1, t=0.0):
    """the fishing rod: lean = how far it tips forward, curl = how far its second half lifts back up. Each
    part swings later and further than the one before; the line always wants to hang straight down."""
    a = [amp * s(f * t, (ph or 0) - 0.9 * k) * g for k, g in enumerate((0.45, 0.8, 1.5, 0.7))]
    z = [side * s(f * t / 1, (ph or 0) + 0.8 - 0.9 * k) * g for k, g in enumerate((0.3, 0.5, 1.2, 0.9))]
    return {"Rod1": (-lean + a[0], z[0] * 0.5, z[0]), "Rod2": (curl + a[1], z[1], 0), "Line": (lean - curl + a[2], 0, z[2]),
            "Lure": (a[3] * 0.5, 0, z[3] * 0.4), "Strands": (a[3] * 1.4, 0, z[3] * 1.3)}


def spin(t, f=1, tilt=0.38):
    """the rings reel round the black hole like a gyroscope"""
    return {"Ring1": (tilt * s(f * t), 0, tilt * s(f * t, math.pi / 2)),
            "Ring2": (1.05 + tilt * s(f * t, 2.4), 0, tilt * 1.4 * s(f * t, 0.9))}


def fins(up, back=0.0, twist=0.0):
    """both side fins together: up = tips up, back = swept back"""
    return {"PecL": (twist, back, -up), "PecR": (twist, -back, up)}


def a_swim(t, amp=1.0, jaw=0.26):
    pose = swish(t, ["Rump", "TailBase", "Tail"], 0.52 * amp, lag=0.85, grow=0.9)
    pose = add(pose, fins(0.10 + 0.34 * s(3 * t), 0.12, 0.22 * s(3 * t, 1.3)), rod(0.34, 0.72, -0.6, 0.16 * amp, 0.12 * amp, 1, t), spin(t), {
        "Head": (0.05 * amp * s(t, 0.5), 0.07 * amp * s(t, 0.7), 0),
        "Jaw": (-jaw - 0.07 * s(t, -0.7), 0, 0),
        "Dorsal": (0, 0, 0.14 * amp * s(t, -1.2)), "Anal": (0, 0, 0.14 * amp * s(t, -1.5)),
    })
    return pose, (0.10 * amp * s(t, 2.0), 0.30 + 0.28 * amp * s(t), 0, 0.05 * amp * s(t, 1.3), 0.10 * amp * s(t, 3.7), 0.07 * amp * s(t, 0.6))


def a_idle(t):
    pose, root = a_swim(t, 0.45, 0.22)
    k = math.sin(math.pi * max(0.0, min(1.0, (t - 0.35) / 0.4))) ** 2  # come closer, little fish: the lure dances
    w = math.sin(TAU * 7 * t)
    pose = add(pose, {"Rod1": (-0.12 * k, 0, 0), "Rod2": (0.16 * k * w - 0.10 * k, 0.10 * k * w, 0), "Line": (-0.45 * k * w, 0, 0.25 * k * s(5 * t)),
                      "Strands": (0.5 * k * w, 0, 0), "Head": (0.07 * k, 0.12 * s(t, 0.4), 0), "Jaw": (-0.14 * k, 0, 0)})
    return pose, root


def chomp(t, shut=0.62):
    """0 = shut .. 1 = wide open: opens greedily, snaps shut at `shut`, closed at both ends of the loop"""
    t %= 1.0
    if t < shut:
        return ease_out(t / shut) if t < shut * 0.7 else ease_out(0.7) + (1 - ease_out(0.7)) * smooth((t / shut - 0.7) / 0.3)
    return 1 - ease_in(min(1.0, (t - shut) / 0.16))


def a_chase(t):
    g = chomp(t)
    pose = swish(t * 2, ["Rump", "TailBase", "Tail"], 0.80, lag=0.95, grow=0.9)
    pose = add(pose, fins(0.05 + 0.62 * s(4 * t), 0.30, 0.4 * s(4 * t, 1.3)), rod(-0.55, 0.70, 0.2, 0.26, 0.20, 2, t), spin(t, 2, 0.5), {
        "Line": (-0.75, 0, 0), "Strands": (-0.35, 0, 0),
        "Head": (0.04 + 0.46 * g, 0.10 * s(2 * t, 0.9), 0.07 * s(t)), "Jaw": (-0.08 - 0.62 * g, 0, 0),
        "Dorsal": (0, 0, 0.25 * s(2 * t, -1.2)), "Anal": (0, 0, 0.25 * s(2 * t, -1.5)),
    })
    return pose, (0.14 * s(2 * t, 2.0), 1.1 + 1.1 * g, 0.35 * s(t, 1.2), -0.06 + 0.12 * s(t, 2.4), 0.16 * s(2 * t, 3.7), 0.14 * s(t, 0.6))


def a_sleep(t):
    b = s(t)
    pose = add(fins(-0.30 - 0.05 * b, 0.10), spin(t, 1, 0.16), {
        "Rump": (0.04, 0.10, 0), "TailBase": (0.05, 0.22, 0), "Tail": (0, 0.34 + 0.05 * s(t, -1), 0),
        "Head": (-0.05 + 0.03 * b, 0, 0), "Jaw": (-0.05 - 0.05 * s(t, 0.4), 0, 0), "Dorsal": (0, 0, 0.25), "Anal": (0.35, 0, 0.3),
        "Rod1": (-1.15 + 0.03 * b, 0.05, 0.05), "Rod2": (0.95 + 0.05 * s(t, -0.8), 0, 0), "Line": (0.20 - 0.08 * b, 0, 0.10 * s(t, -1.4)),
        "Lure": (0, 0, 0), "Strands": (0, 0, 0.12 * s(t, -2.0)),
    })
    return pose, (0, -0.92 + 0.07 * b, 0, 0.0, 0, 0.07)


def a_wake(t):
    a, z = a_sleep(0), a_idle(0)
    jolt = (add(fins(0.75, -0.2), {"Head": (0.20, 0, 0), "Jaw": (-0.10, 0, 0), "Rump": (0, -0.2, 0), "TailBase": (0, -0.3, 0), "Tail": (0, -0.4, 0),
                 "Rod1": (0.35, 0, 0), "Rod2": (0.7, 0, 0), "Line": (0.4, 0, 0), "Strands": (0.7, 0, 0)}), (0, 1.5, 0.7, 0.20, 0, 0))
    dip = (add(fins(-0.2, 0.3), {"Head": (-0.12, 0, 0), "Jaw": (0, 0, 0), "Rod1": (-0.8, 0, 0), "Rod2": (0.2, 0, 0), "Line": (0.2, 0, 0)}), (0, 0.2, 0.5, -0.12, 0, 0))
    roar = (add(fins(0.65, -0.35), {"Head": (0.52, 0, 0), "Jaw": (-0.95, 0, 0), "Rod1": (-0.15, 0, 0), "Rod2": (0.95, 0, 0), "Line": (-0.5, 0, 0)}), (0, 1.7, -0.9, 0.10, 0, 0))
    pose, root = keys(t, (0, a), (0.13, jolt, back_out), (0.30, dip), (0.46, roar, back_out), (0.80, roar), (1, z))
    pose = add(pose, spin(t * 2, 1, 0.4 * math.sin(math.pi * t)))
    if 0.42 < t < 0.92:  # the roar rattles everything it has; the lure whips round
        k = math.sin((t - 0.42) / 0.5 * math.pi)
        w = math.sin((t - 0.42) * TAU * 8)
        pose = add(pose, {"Head": (0, 0.10 * k * w, 0.05 * k * w), "Jaw": (0.06 * k * w, 0, 0), "Rump": (0, -0.12 * k * w, 0), "Tail": (0, -0.4 * k * w, 0),
                          "Rod1": (0, 0, 0.30 * k * s(t * 4)), "Line": (0.3 * k * w, 0, 0.7 * k * s(t * 4, -0.9)), "PecL": (0, 0, -0.18 * k * w), "PecR": (0, 0, 0.18 * k * w)})
    return pose, root


def a_attack(t):
    rest = a_swim(0, 0.6)
    bait = (add(fins(-0.3, 0.2), {"Head": (0.40, 0, 0), "Jaw": (-1.0, 0, 0), "Rump": (0, 0.2, 0), "TailBase": (0, 0.35, 0), "Tail": (0, 0.5, 0),
                 "Rod1": (-0.75, 0, 0), "Rod2": (0.15, 0, 0), "Line": (0.45, 0, 0), "Strands": (0.3, 0, 0)}), (0, 1.8, 2.2, 0.14, 0, 0))
    lunge = (add(fins(0.5, 0.9), {"Head": (0.62, 0, 0), "Jaw": (-1.15, 0, 0), "Rump": (0, -0.2, 0), "TailBase": (0, -0.35, 0), "Tail": (0, -0.6, 0),
                  "Rod1": (0.55, 0, 0), "Rod2": (0.7, 0, 0), "Line": (-0.9, 0, 0), "Strands": (-0.5, 0, 0)}), (0, 2.0, -2.4, 0.05, 0, 0))
    bite = (add(fins(0.1, 0.8), {"Head": (-0.10, 0, 0), "Jaw": (0.04, 0, 0), "Rod1": (0.25, 0, 0), "Rod2": (0.5, 0, 0), "Line": (0.7, 0, 0), "Strands": (0.7, 0, 0)}), (0, -0.1, -3.3, -0.14, 0, 0))
    gulp = (add(fins(0.3, 0.2), {"Head": (0.10, 0, 0), "Jaw": (0.02, 0, 0), "Rod1": (-0.5, 0, 0), "Rod2": (0.6, 0, 0)}), (0, 0.5, -1.8, 0.22, 0, 0))
    pose, root = keys(t, (0, rest), (0.30, bait, ease_out), (0.36, bait), (0.46, lunge, ease_in), (0.5, bite, ease_in), (0.72, bite), (0.84, gulp), (1, rest))
    pose = add(pose, spin(t * 3, 1, 0.45 * math.sin(math.pi * t)))
    if 0.5 < t < 0.8:  # worries at what it caught
        k = 1 - (t - 0.5) / 0.3
        w = math.sin((t - 0.5) * TAU * 7)
        pose = add(pose, {"Rump": (0, -0.3 * k * w, 0), "TailBase": (0, -0.35 * k * w, 0), "Tail": (0, -0.4 * k * w, 0), "Line": (0, 0, 0.6 * k * w)})
        root = root[:4] + (root[4] + 0.30 * k * w, root[5] + 0.12 * k * w)
    return pose, root


ANGLER_CLIPS = ClipSet("DeepAnglerClips", [
    ("Swim", "cycle", 1.8, a_swim), ("Chase", "cycle", 0.8, a_chase), ("Idle", "cycle", 3.6, a_idle),
    ("Sleep", "cycle", 4.0, a_sleep), ("Attack", "once", 1.0, a_attack), ("Wake", "once", 1.4, a_wake),
], {"Attack": 0.5}, optional=("Ring1", "Ring2"))

# ================================================================ VIPERFISH
FANG_LOW = [  # column 0 = front: one sabre that curls back over the snout, a small tooth far behind it
    "...#......",
    "...##.....",
    "...##.....",
    "..##......",
    "..##......",
    ".##.......",
    ".##.......",
    "##........",
    "##......#.",
    "##..#...#.",
    "##..#..##.",
    "##########",
]
FANG_TOP = ["######", "##.##.", "##.##.", "##..#.", ".#....", ".#...."]
FANG_LOW_S = [  # Sloane's: thinner and straighter
    "...#.....",
    "...#.....",
    "..##.....",
    "..##.....",
    "..#......",
    ".##......",
    ".##......",
    ".#.......",
    "##.....#.",
    "##..#..#.",
    "##..#..#.",
    "#########",
]
FANG_TOP_S = ["#####", "##.#.", "##.#.", ".#...", ".#..."]
VIP_TAIL = [
    "........###",
    "......#####",
    "....######.",
    "..######...",
    "######.....",
    "#####......",
    "####.......",
    "#####......",
    "######.....",
    "..######...",
    "....######.",
    "......#####",
    "........###",
]
SLO_TAIL = [  # a swallow tail that ends in streamers
    "...........######",
    "........######...",
    "......#####......",
    "....#####........",
    "..#####..........",
    "#####............",
    "####.............",
    "#####............",
    "..#####..........",
    "....#####........",
    "......#####......",
    "........######...",
    "...........######",
]
VIP_DORSAL = ["..#...#..", "..#.#.##.", ".#######.", "#########", "#########"]
ADIPOSE = ["...###", ".#####", "######"]
VIP_ANAL = ["#######", "#######", ".#####.", ".#.#.#.", "...#..."]
VIP_PEC = ["###....", "######.", ".######", "..#####", "....###", ".....##"]
VIP_PELVIC = ["##...", "####.", ".####", "..###", "...##"]
SLO_PEC = ["###.......", "######....", ".########.", "...#######", "......####"]
SLO_SAIL = [  # a ragged sail of long rays
    "..............###",
    "..........######.",
    ".......#######...",
    ".....#######.....",
    "...#######.......",
    "..########.#.....",
    ".###########.#...",
    "#############.#..",
]
SLO_VEIL = [  # the long skirt under the tail
    "################",
    "################",
    "..#############.",
    "...####.####.##.",
    "....##...##..#..",
    ".....#....#.....",
]


def viper():
    """Viperfish: the brawler. Deep trunk, big slab head, sabres on both jaws."""
    b = [
        Box("Body", (0, 4.6, -0.8), (0, 4.6, -0.7), (2.67, 3.67, 4.67)),
        Box("Hunch", (0, 6.2, -1.2), (0, 6.5, -1.0), (1.67, 0.67, 3.33), "Body"),
        Box("Head", (0, 5.2, -2.7), (0, 5.4, -4.4), (3.0, 3.0, 4.0), "Body"),
        Box("Snout", (0, 5.0, -6.2), (0, 5.05, -6.6), (2.33, 1.67, 1.0), "Head"),
        Box("EyeBall", (0, 5.8, -4.6), (0, 5.8, -4.6), (3.67, 2.0, 2.0), "Head"),
        Box("Jaw", (0, 3.8, -2.9), (0, 3.2, -5.2), (3.33, 1.0, 5.33), "Head"),
        Box("Tongue", (0, 3.7, -4.6), (0, 3.7, -4.7), (1.67, 0.33, 3.33), "Jaw"),
        Box("Mid", (0, 4.6, 1.4), (0, 4.6, 3.2), (2.33, 3.0, 4.33), "Body"),
        Box("Mid2", (0, 4.6, 5.1), (0, 4.65, 6.8), (2.0, 2.33, 4.0), "Mid"),
        Box("TailBase", (0, 4.7, 8.6), (0, 4.7, 9.7), (1.33, 1.67, 2.67), "Mid2"),
        Box("Tail", (0, 4.7, 10.7), (0, 4.7, 12.4), parent="TailBase", mask=VIP_TAIL, thick=0.5),
        Box("Ray1", (0, 6.7, -2.0), (0, 8.1, -2.0), (0.5, 3.33, 0.5), "Body"),
        Box("Ray2", (0, 9.5, -2.0), (0, 9.5, -3.9), (0.33, 0.33, 4.0), "Ray1"),
        Box("Lure", (0, 9.4, -5.7), (0, 9.0, -5.8), (1.0, 1.0, 1.0), "Ray2", glow=(90, 200, 255), light=18),
        Box("Dorsal", (0, 6.0, 2.4), (0, 6.6, 2.9), parent="Mid", mask=VIP_DORSAL, thick=0.4),
        Box("Adipose", (0, 5.7, 7.6), (0, 6.1, 7.8), parent="Mid2", mask=ADIPOSE, thick=0.33),
        Box("Anal", (0, 3.6, 7.2), (0, 2.9, 7.3), parent="Mid2", mask=VIP_ANAL, thick=0.33),
        Box("LightsA", (0, 3.4, -0.7), (0, 3.4, -0.7), parent="Body", thick=2.87, glow=(60, 200, 255), mask=["#..#..#..#..#", ".............", ".#..#..#..#.."]),
        Box("LightsB", (0, 3.75, 3.4), (0, 3.75, 3.4), parent="Mid", thick=2.53, glow=(60, 200, 255), mask=["#..#..#..#", "..........", ".#..#..#.."]),
        Box("LightsC", (0, 4.1, 7.1), (0, 4.1, 7.1), parent="Mid2", thick=2.2, glow=(60, 200, 255), mask=["#..#..#..#"]),
    ]
    b += pair("FangLow", (1.6, 3.3, -7.0), (1.6, 5.2, -6.2), parent="Jaw", mask=FANG_LOW, thick=0.4)
    b += pair("FangTop", (0.95, 4.5, -6.0), (0.95, 3.75, -5.9), parent="Head", mask=FANG_TOP, thick=0.4)
    b += pair("Pec", (1.3, 3.8, -1.6), (2.35, 3.8, -1.0), parent="Body", mask=VIP_PEC, plane="top", thick=0.33)
    b += pair("Pelvic", (1.0, 3.3, 2.6), (1.75, 3.3, 3.0), parent="Mid", mask=VIP_PELVIC, plane="top", thick=0.33)
    return b


def sloane():
    """Sloane's: the needle. Low and long, pointed head, a sail, a veil and a streamer tail."""
    cy = (150, 255, 255)
    b = [
        Box("Body", (0, 4.6, -0.8), (0, 4.6, -0.5), (2.0, 2.67, 5.0)),
        Box("Head", (0, 4.9, -2.7), (0, 5.0, -4.2), (2.33, 2.33, 3.67), "Body"),
        Box("Snout", (0, 4.8, -5.8), (0, 4.75, -6.5), (1.67, 1.33, 1.67), "Head"),
        Box("EyeBall", (0, 5.3, -4.3), (0, 5.3, -4.3), (3.0, 2.0, 2.0), "Head"),
        Box("Jaw", (0, 3.8, -2.7), (0, 3.4, -5.2), (2.67, 0.67, 5.67), "Head"),
        Box("Tongue", (0, 3.75, -4.6), (0, 3.75, -4.8), (1.33, 0.33, 3.33), "Jaw"),
        Box("Mid", (0, 4.6, 1.8), (0, 4.6, 3.8), (1.67, 2.33, 4.67), "Body"),
        Box("Mid2", (0, 4.6, 5.9), (0, 4.6, 7.6), (1.33, 1.67, 4.0), "Mid"),
        Box("TailBase", (0, 4.6, 9.3), (0, 4.6, 10.2), (0.67, 1.0, 2.33), "Mid2"),
        Box("Tail", (0, 4.6, 11.0), (0, 4.6, 13.7), parent="TailBase", mask=SLO_TAIL, thick=0.4),
        Box("Ray1", (0, 5.8, -1.8), (0, 6.8, -1.8), (0.33, 2.67, 0.33), "Body"),
        Box("Ray2", (0, 8.0, -1.8), (0, 8.0, -4.4), (0.33, 0.33, 5.33), "Ray1"),
        Box("Lure", (0, 7.9, -6.9), (0, 7.7, -7.1), (0.67, 0.67, 1.33), "Ray2", glow=cy, light=16),
        Box("Dorsal", (0, 5.7, 2.2), (0, 6.9, 4.6), parent="Mid", mask=SLO_SAIL, thick=0.33),
        Box("Anal", (0, 3.9, 7.4), (0, 3.1, 7.7), parent="Mid2", mask=SLO_VEIL, thick=0.33),
        Box("LightsA", (0, 3.7, -0.5), (0, 3.75, -0.5), parent="Body", thick=2.2, glow=cy, mask=["#.#.#.#.#.#.#"]),
        Box("LightsB", (0, 3.85, 3.8), (0, 3.85, 3.8), parent="Mid", thick=1.87, glow=cy, mask=["#.#.#.#.#.#"]),
        Box("LightsC", (0, 4.2, 7.6), (0, 4.2, 7.6), parent="Mid2", thick=1.53, glow=cy, mask=["#.#.#.#.#"]),
        Box("StripeA", (0, 5.0, -0.5), (0, 5.0, -0.5), parent="Body", thick=2.13, glow=(140, 130, 255), mask=["####.####.####"]),
        Box("StripeB", (0, 4.95, 3.8), (0, 4.95, 3.8), parent="Mid", thick=1.8, glow=(140, 130, 255), mask=["###.###.###"]),
    ]
    b += pair("FangLow", (1.25, 3.5, -7.4), (1.25, 5.3, -6.5), parent="Jaw", mask=FANG_LOW_S, thick=0.33)
    b += pair("FangTop", (0.7, 4.3, -6.2), (0.7, 3.92, -6.1), parent="Head", mask=FANG_TOP_S, thick=0.33)
    b += pair("Pec", (0.95, 3.9, -1.6), (2.55, 3.9, -1.1), parent="Body", mask=SLO_PEC, plane="top", thick=0.33)
    return b


def viper_paint(c, box, P):
    top, back, belly, sheen = P["top"], P["back"], P["belly"], P["sheen"]
    if box.startswith("Fang"):
        bright(c, P["tooth"])
        up = "Low" in box
        c.row(-1 if up else 0, P["gum"])
        for i in range(c.w):  # glassy tips, a shaded rear edge
            for j in range(c.h):
                far = j if up else c.h - 1 - j
                if far < 4:
                    c.put(i, j, P["fangtip"], True)
        return
    if box in ("Body", "Mid", "Mid2", "TailBase", "Head", "Hunch", "Snout"):
        shade(c, P, 0.68 if box != "Head" else 0.86, 0.18)
        if c.side and P["scales"] and box in ("Body", "Mid", "Mid2"):  # mirror scales in offset rows
            a, b = max(1, round(c.h * 0.18)) + 1, round(c.h * 0.68)
            for n, j in enumerate(range(a, b, 2)):
                for i in range(1 + 2 * (n % 2), c.w, 4):
                    c.put(i, j, mix(top, sheen, 0.85 - 0.2 * n))
                    c.put(i + 1, j, mix(top, sheen, 0.45 - 0.1 * n))
        if box == "Head":
            if c.face == "bottom":
                c.fill(P["mouth"])
                c.stripes(mul(P["mouth"], 0.8), 3, 1, start=1, vertical=False)
            elif c.side:
                c.row(-1, P["gum"])
                for j in range(3, c.h - 1):  # gill cover
                    c.put(-2 if j < c.h - 3 else -3, j, back)
                c.rect(1, 1, 7, 1, mul(back, 0.7))
            elif c.face == "front":
                c.row(-1, P["gum"])
        if box == "Snout":
            if c.face == "bottom":
                c.fill(P["mouth"])
            elif c.face == "front":
                c.put(1, 1, mul(back, 0.6))
                c.put(-2, 1, mul(back, 0.6))
                c.row(-1, P["gum"])
            elif c.side:
                c.row(-1, P["gum"])
    elif box == "EyeBall":
        c.fill(mul(back, 0.7))
        if c.face == "front":
            for j in range(2, 5):
                c.put(0, j, P["glare"], True)
                c.put(-1, j, P["glare"], True)
    elif box == "Jaw":
        c.fill(back)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(0, P["gum"])
            c.row(-1, belly)
    elif box == "Tongue":
        c.fill(P["tongue"])
    elif box in ("Tail", "Dorsal", "Adipose", "Anal", "Pelvic") or box.startswith(("Pec", "Pelvic")):
        if box == "Tail":
            for j in range(c.h):
                for i in range(c.w):
                    k = min(1, i / (c.w - 1))
                    c.put(i, j, mix(P["fin"], P["ray"], 0.8 if (i + (j if j < c.h // 2 else c.h - 1 - j)) % 3 == 0 else 0.0) if i < c.w - 3 else P["tip"], i >= c.w - 3)
        elif box in ("Dorsal", "Anal", "Adipose"):
            rays(c, P["ray"], P["fin"], None, 0, True)
            j = 0 if box != "Anal" else c.h - 1
            for i in range(c.w):  # lit ray tips
                c.put(i, j, P["tip"], True)
        else:
            rays(c, P["ray"], P["fin"])
            c.col(-1 if box.endswith("R") else 0, P["tip"])
    elif box in ("Ray1", "Ray2"):
        c.fill(mix(back, sheen, 0.5))
        c.stripes(P["tip"], 4, 1, start=2, vertical=box == "Ray2" and c.face != "front")
    P["mark"](c, box, P)


def vip_mark(c, box, P):
    if box == "Hunch" and c.face == "top":
        c.stripes(P["sheen"], 4, 1, start=1, vertical=False)
    if box == "Head" and c.side:  # cheek lights
        for i, j in ((3, 6), (6, 7), (8, 6)):
            c.put(i, j, P["tip"], True)


def slo_mark(c, box, P):
    """a pearl sheen that runs from violet on the back to sea green, head to tail"""
    if c.side and box in ("Body", "Mid", "Mid2", "TailBase", "Head"):
        at = {"Head": 0.0, "Body": 0.2, "Mid": 0.45, "Mid2": 0.7, "TailBase": 0.9}[box]
        j0 = {"Head": 4, "Body": 4, "Mid": 4, "Mid2": 2, "TailBase": 1}[box]
        for i in range(c.w):  # one clean shining band
            k = min(1.0, at + 0.25 * i / c.w)
            c.put(i, j0, mix(P["pearl1"], P["pearl2"], k))
            if i % 2 and j0 + 1 < c.h:
                c.put(i, j0 + 1, mix(mix(P["pearl1"], P["pearl2"], k), P["top"], 0.45))
    if box == "Head" and c.side:
        for i in range(1, 9, 2):
            c.put(i, 6, P["tip"], True)


VIPER = dict(top=(66, 82, 124), back=(36, 44, 74), belly=(26, 28, 46), sheen=(124, 160, 214), mouth=(186, 34, 60), gum=(120, 22, 48), tongue=(236, 96, 116),
             tooth=(240, 246, 250), fangtip=(186, 236, 255), fin=(74, 96, 146), ray=(44, 56, 92), tip=(90, 214, 255), glare=(214, 250, 255), scales=True, mark=vip_mark, lid=(36, 44, 74))
SLOANE = dict(top=(104, 116, 182), back=(62, 62, 122), belly=(190, 206, 232), sheen=(168, 196, 240), pearl1=(172, 140, 236), pearl2=(110, 226, 214), mouth=(214, 84, 150), gum=(120, 54, 120),
              tongue=(255, 160, 200), tooth=(248, 252, 255), fangtip=(170, 255, 250), fin=(132, 150, 222), ray=(92, 98, 172), tip=(150, 255, 250), glare=(255, 246, 190), scales=False, mark=slo_mark, lid=(62, 62, 122))


# ---------------------------------------------------------------- viper clips
VCHAIN = ["Mid", "Mid2", "TailBase", "Tail"]


def ray(t, lean=0.35, curl=0.55, f=1, amp=0.14, side=0.10, ph=0.0):
    """the fishing ray over its head, whippy: every joint swings later and wider"""
    return {"Ray1": (-lean + amp * 0.6 * s(f * t, ph), 0, side * s(f * t, ph + 0.7)),
            "Ray2": (curl + amp * 1.4 * s(f * t, ph - 1.0), side * 1.6 * s(f * t, ph - 0.4), 0),
            "Lure": (lean - curl + amp * 2.4 * s(f * t, ph - 2.0), 0, side * 3 * s(f * t, ph - 1.4))}


def v_swim(t, amp=1.0, jaw=0.40, lift=0.10):
    pose = swish(t, VCHAIN, 0.46 * amp, lag=0.95, grow=0.7)
    pose = add(pose, ray(t, amp=0.12 * amp, side=0.12 * amp), {
        "Head": (lift + 0.04 * amp * s(t, 0.4), 0.17 * amp * s(t, 0.6), 0),
        "Jaw": (-jaw - 0.07 * s(t, -0.5), 0, 0),
        "Dorsal": (0, 0, 0.16 * amp * s(t, -1.3)), "Adipose": (0, 0, 0.16 * amp * s(t, -2.2)), "Anal": (0, 0, 0.20 * amp * s(t, -2.4)),
        "PecL": (0.25 * s(t, 0.6), 0.2, 0.15 - 0.30 * s(t)), "PecR": (0.25 * s(t, 0.6), -0.2, -0.15 + 0.30 * s(t)),
        "PelvicL": (0, 0.1, 0.3 - 0.22 * s(t, -1)), "PelvicR": (0, -0.1, -0.3 + 0.22 * s(t, -1)),
    })
    return pose, (0.14 * amp * s(t, 2.4), 0.12 * amp * s(2 * t, 1.0), 0, 0.03 * s(t, 0.3), 0.16 * amp * s(t, 3.6), 0.08 * amp * s(t, 0.6))


def v_idle(t):
    """hangs in the dark, nose up, dangling its light"""
    pose, root = v_swim(t, 0.45, 0.34, 0.06)
    k = math.sin(math.pi * max(0.0, min(1.0, (t - 0.4) / 0.4))) ** 2
    w = math.sin(TAU * 8 * t)
    pose = add(pose, {"Ray2": (0.10 * k * w, 0.12 * k * s(4 * t), 0), "Lure": (0.5 * k * w, 0, 0.4 * k * s(5 * t)), "Jaw": (-0.22 * k, 0, 0), "Head": (0.10 * k, 0.10 * s(t, 1), 0),
                      "Mid": (-0.05, 0, 0), "Mid2": (-0.05, 0, 0)})
    return pose, root[:1] + (root[1] + 0.25 * s(t, 0.5), root[2], root[3] + 0.08) + root[4:]


def v_chase(t):
    """throws its head right back so the jaw can swing out like a gin trap, and stabs, again and again"""
    g = chomp(t, 0.6)
    pose = swish(t * 2, VCHAIN, 0.66, lag=1.05, grow=0.7)
    pose = add(pose, ray(t, -0.95, 0.75, 2, 0.16, 0.14), {
        "Lure": (-0.5, 0, 0), "Head": (0.06 + 0.52 * g, 0.24 * s(2 * t, 0.7), 0.10 * s(t)), "Jaw": (-0.10 - 0.98 * g, 0, 0),
        "Dorsal": (0, 0, 0.25 * s(2 * t, -1.3)), "Adipose": (0, 0, 0.25 * s(2 * t, -2.2)), "Anal": (0, 0, 0.3 * s(2 * t, -2.4)),
        "PecL": (0, 0.75, 0.25 - 0.2 * s(2 * t)), "PecR": (0, -0.75, -0.25 + 0.2 * s(2 * t)),
        "PelvicL": (0, 0.6, 0.35), "PelvicR": (0, -0.6, -0.35),
    })
    return pose, (0.16 * s(2 * t, 2.4), 0.25 + 0.55 * g, 0.5 * s(t, 1.4), -0.05 + 0.10 * s(t, 2.2), 0.20 * s(2 * t, 3.6), 0.16 * s(t, 0.4))


def v_sleep(t):
    b = s(t)
    pose = {
        "Head": (0.03 + 0.03 * b, -0.18, 0), "Jaw": (-0.10 - 0.05 * s(t, 0.5), 0, 0),
        "Mid": (0, 0.30, 0), "Mid2": (0, 0.42, 0), "TailBase": (0, 0.42, 0), "Tail": (0, 0.30 + 0.05 * s(t, -1), 0),
        "Dorsal": (0, 0, 0.35), "Adipose": (0, 0, 0.3), "Anal": (0, 0, 1.1),
        "PecL": (0, 0.15, 0.42 + 0.05 * b), "PecR": (0, -0.15, -0.42 - 0.05 * b), "PelvicL": (0, 0.1, 0.2), "PelvicR": (0, -0.1, -0.2),
        "Ray1": (-0.90 + 0.03 * b, 0.0, 0.08), "Ray2": (0.66 + 0.05 * s(t, -0.8), 0, 0), "Lure": (0.24 - 0.08 * b, 0, 0.12 * s(t, -1.5)),
    }
    return pose, (0, -2.30 + 0.07 * b, 0, 0, 0, 0.08)


def v_wake(t):
    a, z = v_sleep(0), v_idle(0)
    jolt = ({"Head": (0.35, 0.1, 0), "Jaw": (-0.15, 0, 0), "Mid": (-0.1, -0.35, 0), "Mid2": (-0.1, -0.5, 0), "TailBase": (0, -0.5, 0), "Tail": (0, -0.6, 0),
             "Ray1": (0.25, 0, 0), "Ray2": (0.9, 0, 0), "Lure": (0.4, 0, 0), "PecL": (0, -0.2, -0.8), "PecR": (0, 0.2, 0.8)}, (0, 1.2, 0.8, 0.18, 0, 0))
    coil = ({"Head": (-0.05, 0.2, 0), "Jaw": (-0.05, 0, 0), "Mid": (0, 0.35, 0), "Mid2": (0, 0.3, 0), "TailBase": (0, -0.2, 0), "Tail": (0, -0.4, 0),
             "Ray1": (-0.5, 0, 0), "Ray2": (0.4, 0, 0)}, (0, 0.2, 0.9, -0.05, -0.2, 0))
    show = ({"Head": (0.62, 0, 0), "Jaw": (-1.30, 0, 0), "Mid": (-0.10, 0.30, 0), "Mid2": (-0.10, -0.35, 0), "TailBase": (-0.1, -0.45, 0), "Tail": (0, -0.3, 0),
             "Ray1": (-0.05, 0, 0), "Ray2": (0.95, 0, 0), "Lure": (-0.5, 0, 0), "PecL": (0, -0.25, -0.7), "PecR": (0, 0.25, 0.7),
             "PelvicL": (0, 0, -0.5), "PelvicR": (0, 0, 0.5)}, (0, 1.3, -1.0, 0.16, 0, 0))
    pose, root = keys(t, (0, a), (0.13, jolt, back_out), (0.30, coil), (0.46, show, back_out), (0.80, show), (1, z))
    if 0.42 < t < 0.92:
        k = math.sin((t - 0.42) / 0.5 * math.pi)
        w = math.sin((t - 0.42) * TAU * 9)
        pose = add(pose, {"Head": (0, 0.12 * k * w, 0), "Jaw": (0.10 * k * w, 0, 0), "Mid": (0, -0.10 * k * w, 0), "Mid2": (0, -0.14 * k * w, 0), "Tail": (0, -0.4 * k * w, 0),
                          "Ray2": (0, 0.3 * k * s(4 * t), 0), "Lure": (0.5 * k * w, 0, 0.8 * k * s(4 * t, -1)), "PecL": (0, 0, -0.2 * k * w), "PecR": (0, 0, 0.2 * k * w)})
    return pose, root


def v_attack(t):
    rest = v_swim(0, 0.6)
    coil = ({"Head": (0.70, 0, 0), "Jaw": (-1.45, 0, 0), "Mid": (0, 0.45, 0), "Mid2": (0, -0.5, 0), "TailBase": (0, -0.5, 0), "Tail": (0, 0.3, 0),
             "Ray1": (0.1, 0, 0), "Ray2": (0.7, 0, 0), "Lure": (-0.3, 0, 0), "PecL": (0, -0.1, -0.6), "PecR": (0, 0.1, 0.6)}, (0, 0.9, 2.6, 0.10, -0.14, 0))
    stab = ({"Head": (0.55, 0, 0), "Jaw": (-1.35, 0, 0), "Mid": (0, -0.08, 0), "Mid2": (0, 0.05, 0), "TailBase": (0, 0.1, 0), "Tail": (0, -0.2, 0),
             "Ray1": (0.7, 0, 0), "Ray2": (0.6, 0, 0), "Lure": (-0.9, 0, 0), "PecL": (0, 1.0, 0.2), "PecR": (0, -1.0, -0.2)}, (0, 0.7, -2.8, -0.02, 0, 0))
    bite = ({"Head": (-0.22, 0, 0), "Jaw": (0.02, 0, 0), "Mid": (0.05, 0, 0), "Ray1": (0.2, 0, 0), "Ray2": (0.3, 0, 0), "Lure": (0.8, 0, 0),
             "PecL": (0, 0.8, 0.1), "PecR": (0, -0.8, -0.1)}, (0, 0.3, -3.8, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, coil, ease_out), (0.37, coil), (0.46, stab, ease_in), (0.5, bite, ease_in), (0.78, bite), (1, rest))
    if 0.5 < t < 0.85:  # a terrier with a rat
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 7)
        pose = add(pose, {"Head": (0.08 * k * w, 0.48 * k * w, 0.22 * k * w), "Mid": (0, -0.3 * k * w, 0), "Mid2": (0, -0.35 * k * w, 0), "TailBase": (0, -0.35 * k * w, 0), "Tail": (0, -0.4 * k * w, 0),
                          "Lure": (0, 0, 0.7 * k * w)})
    return pose, root


VIPER_CLIPS = ClipSet("DeepViperClips", [
    ("Swim", "cycle", 1.4, v_swim), ("Chase", "cycle", 0.7, v_chase), ("Idle", "cycle", 3.4, v_idle),
    ("Sleep", "cycle", 4.2, v_sleep), ("Attack", "once", 1.0, v_attack), ("Wake", "once", 1.4, v_wake),
], {"Attack": 0.5}, optional=("Adipose", "PelvicL", "PelvicR"))

# ================================================================ DRAGONFISH
DRA_TAIL = [
    ".......####",
    ".....#####.",
    "...######..",
    ".#######...",
    "#######....",
    "######.....",
    "#######....",
    ".#######...",
    "...######..",
    ".....#####.",
    ".......####",
]
DRA_SAIL = [  # dorsal and (upside down) anal fin, set far back like the fletching of an arrow
    ".......#..#..#",
    "....#..#.##.##",
    "....#.########",
    "..#.#########.",
    "..###########.",
    ".############.",
    "#############.",
]
RIDGE = ["..#...#...#", ".##..##..##", "###########"]
HORN = ["......###", "...######", "#######..", "####....."]
DRA_TEETH_LOW = needles(14, {0: 7, 4: 3, 7: 5, 10: 2, 13: 2}, 8)
DRA_TEETH_TOP = needles(11, {0: 3, 3: 2, 6: 3, 9: 2}, 4, up=False)
DRA_PEC = [  # three loose rays
    "####......",
    "########..",
    "###...####",
    ".#####....",
    "...######.",
    "..##....##",
    "...####...",
    ".....###..",
]
CLAW = ["..#..", ".###.", "#####", "#.#.#"]


def dragon():
    """a black ribbon with a horned head at one end and an arrow at the other"""
    pink, red = (255, 70, 140), (255, 44, 34)
    b = [
        Box("Body", (0, 6.1, -1.0), (0, 6.1, -1.0), (2.33, 2.67, 4.33)),
        Box("Head", (0, 6.3, -2.8), (0, 6.5, -4.3), (3.0, 2.67, 3.67), "Body"),
        Box("Snout", (0, 6.1, -6.0), (0, 6.05, -6.5), (2.33, 1.67, 1.33), "Head"),
        Box("EyeBall", (0, 7.0, -4.8), (0, 7.05, -4.8), (3.67, 1.67, 2.0), "Head"),
        Box("Cheek", (0, 5.8, -4.0), (0, 5.8, -3.9), (3.4, 0.8, 1.33), "Head", glow=red),
        Box("Jaw", (0, 5.1, -2.8), (0, 4.75, -4.9), (3.0, 1.0, 5.0), "Head"),
        Box("Barb1", (0, 4.3, -6.3), (0, 3.5, -6.3), (0.33, 1.83, 0.33), "Jaw"),
        Box("Barb2", (0, 2.7, -6.3), (0, 2.1, -6.3), (0.33, 1.5, 0.33), "Barb1"),
        Box("Claw", (0, 1.6, -6.3), (0, 1.35, -6.3), parent="Barb2", mask=CLAW, plane="front", thick=0.33),
        Box("Bulb", (0, 1.2, -6.3), (0, 0.75, -6.3), (1.0, 1.0, 1.0), "Claw", glow=pink, light=18),
        Box("S2", (0, 6.1, 0.9), (0, 6.1, 2.5), (2.33, 2.33, 3.67), "Body"),
        Box("S3", (0, 6.1, 4.2), (0, 6.1, 5.8), (2.0, 2.33, 3.67), "S2"),
        Box("S4", (0, 6.1, 7.5), (0, 6.1, 9.1), (1.67, 2.0, 3.67), "S3"),
        Box("S5", (0, 6.1, 10.8), (0, 6.1, 11.9), (1.33, 1.33, 2.67), "S4"),
        Box("Tail", (0, 6.1, 13.0), (0, 6.1, 14.7), parent="S5", mask=DRA_TAIL, thick=0.4),
        Box("Dorsal", (0, 6.9, 7.6), (0, 8.0, 9.6), parent="S4", mask=DRA_SAIL, thick=0.33),
        Box("Anal", (0, 5.3, 7.6), (0, 4.2, 9.6), parent="S4", mask=DRA_SAIL[::-1], thick=0.33),
        Box("RidgeA", (0, 7.3, -0.6), (0, 7.75, -0.6), parent="Body", mask=RIDGE, thick=0.4),
        Box("RidgeB", (0, 7.2, 2.5), (0, 7.55, 2.5), parent="S2", mask=RIDGE, thick=0.4),
        Box("RidgeC", (0, 7.2, 5.8), (0, 7.5, 5.8), parent="S3", mask=RIDGE, thick=0.4),
        Box("LightsA", (0, 5.7, -1), (0, 5.75, -0.8), parent="Body", thick=2.5, glow=pink, mask=["#..#..#..#", "..........", "#..#..#..#"]),
        Box("LightsB", (0, 5.7, 2.5), (0, 5.75, 2.5), parent="S2", thick=2.5, glow=pink, mask=["#..#..#..#", "..........", "#..#..#..#"]),
        Box("LightsC", (0, 5.7, 5.8), (0, 5.75, 5.8), parent="S3", thick=2.17, glow=pink, mask=["#..#..#..#", "..........", "#..#..#..#"]),
    ]
    b += pair("Horn", (1.0, 7.4, -3.2), (1.1, 7.8, -2.1), parent="Head", mask=HORN, thick=0.5)
    b += pair("TeethLow", (1.4, 5.2, -5.0), (1.35, 6.25, -5.05), parent="Jaw", mask=DRA_TEETH_LOW, thick=0.33)
    b += pair("TeethTop", (1.0, 5.3, -5.4), (1.0, 4.95, -5.4), parent="Head", mask=DRA_TEETH_TOP, thick=0.33)
    b += pair("Pec", (1.1, 5.4, -1.6), (2.7, 5.4, -1.0), parent="Body", mask=DRA_PEC, plane="top", thick=0.33)
    return b


def dragon_paint(c, box, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if box.startswith("Teeth"):
        return tooth_paint(c, P, "Low" in box)
    if box in ("Body", "S2", "S3", "S4", "S5"):
        shade(c, P, 0.74, 0.16)
        if c.side or c.face == "bottom":  # belly plates, like a real dragon
            for i in range(c.w):
                rows = range(round(c.h * 0.74), c.h) if c.side else (i,)
                if c.side:
                    for j in rows:
                        c.put(i, j, P["plate"] if i % 3 else belly)
            if c.face == "bottom":
                c.fill(P["plate"])
                c.stripes(belly, 3, 1, vertical=False)
        if c.side and box != "S5":  # a faint shine along the flank
            for i in range(0, c.w, 4):
                c.rect(i + 1, 2, 2, 1, P["sheen"])
    elif box == "Head":
        shade(c, P, 0.99, 0.2)
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.stripes(mul(P["mouth"], 0.78), 3, 1, start=1, vertical=False)
        elif c.side:
            c.row(-1, P["gum"])
            c.rect(4, 4, 6, 4, mul(back, 0.7))  # dark socket round the cheek light
            c.row(-1, P["gum"])
            for j in range(2, c.h - 1):
                c.put(-1, j, back)
        elif c.face == "front":
            c.row(-1, P["gum"])
    elif box == "Snout":
        shade(c, P, 0.99, 0.2)
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["gum"])
        if c.face == "front":
            c.put(1, 1, P["tip"], True)
            c.put(-2, 1, P["tip"], True)
        elif c.face == "top":
            c.rect(c.w // 2 - 1, 0, c.w - 2 * (c.w // 2 - 1), c.h, P["sheen"])
    elif box == "EyeBall":
        c.fill(mul(back, 0.75))
        if c.face == "front":
            for j in range(1, c.h - 1):
                c.put(0, j, (255, 226, 120), True)
                c.put(-1, j, (255, 226, 120), True)
        elif c.face == "top":
            c.stripes(top, 3, 1, start=1, vertical=False)
    elif box == "Jaw":
        c.fill(back)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 3, 3, c.h - 6, P["tongue"])
        elif c.face == "bottom":
            c.fill(P["plate"])
            c.stripes(belly, 3, 1, vertical=False)
        else:
            c.row(0, P["gum"])
            for i in range(1, c.w - 1, 3):
                c.put(i, 2, P["tip"], c.side)
    elif box in ("Barb1", "Barb2"):
        c.fill(mix(back, P["tip"], 0.35))
        c.stripes(P["tip"], 2, 1, vertical=False)
    elif box == "Claw":
        c.fill(mix(back, P["tip"], 0.55))
        c.row(-1, P["glare"])
    elif box.startswith("Horn"):
        for i in range(c.w):
            c.col(i, mix(back, P["tip"], max(0, (i - 2) / (c.w - 3))))
        c.col(-1, P["glare"])
    elif box.startswith("Ridge"):
        c.fill(back)
        c.row(0, P["tip"])
        c.row(1, mix(back, P["tip"], 0.5))
    elif box in ("Dorsal", "Anal"):
        rays(c, P["ray"], P["fin"], None, 0, True)
        for j in range(c.h):
            for i in range(c.w):
                k = j if box == "Dorsal" else c.h - 1 - j
                if k < 2 or (k == 2 and i % 2):
                    c.put(i, j, P["tip"], True)
    elif box == "Tail":
        for j in range(c.h):
            for i in range(c.w):
                k = i - abs(j - c.h // 2) * 0.4
                c.put(i, j, P["tip"] if i >= c.w - 3 else P["fin"] if (i + j) % 3 else P["ray"], i >= c.w - 3)
    elif box.startswith("Pec"):
        for i in range(c.w):
            k = i if box.endswith("R") else c.w - 1 - i
            c.col(i, mix(P["fin"], P["tip"], max(0, (k - 3) / (c.w - 4))))


DRAGON = dict(top=(62, 54, 86), back=(32, 27, 48), belly=(24, 18, 34), plate=(108, 46, 84), sheen=(104, 92, 140), mouth=(210, 30, 84), gum=(120, 16, 56), tongue=(255, 110, 150),
              tooth=(250, 244, 240), fin=(92, 40, 82), ray=(54, 28, 58), tip=(255, 84, 146), glare=(255, 236, 214), lid=(32, 27, 48))

# ---------------------------------------------------------------- dragon clips
DCHAIN = ["S2", "S3", "S4", "S5", "Tail"]


def serpent(t, amp, lag=1.05, roll=0.0, f=1, ph=0.0):
    """a full travelling wave, side to side, with a smaller up-and-down one a quarter turn behind"""
    out = {}
    for i, n in enumerate(DCHAIN):
        a = amp * (0.75 + 0.12 * i)
        out[n] = (roll * s(f * t, ph - lag * (i + 1) + 1.6), a * s(f * t, ph - lag * (i + 1)), 0)
    return out


def barbel(t, back=0.30, amp=0.22, side=0.20, f=1, ph=0.0):
    """the chin whisker: trails back, every joint later and wider than the last"""
    return {"Barb1": (-back + amp * s(f * t, ph - 0.6), 0, side * s(f * t, ph + 0.4)),
            "Barb2": (-back * 0.7 + amp * 1.5 * s(f * t, ph - 1.5), 0, side * 1.5 * s(f * t, ph - 0.6)),
            "Claw": (-back * 0.3 + amp * 1.5 * s(f * t, ph - 2.4), 0, side * 1.8 * s(f * t, ph - 1.5))}


def feather(up, back=0.0, twist=0.0):
    return {"PecL": (twist, back, -up), "PecR": (twist, -back, up)}


def d_swim(t, amp=1.0, jaw=0.20):
    pose = add(serpent(t, 0.37 * amp, 1.05, 0.12 * amp), barbel(t, 0.20, 0.17 * amp + 0.04, 0.16 * amp), feather(0.10 + 0.32 * s(t, 0.5), 0.35, 0.3 * s(t, 1.8)), {
        "Head": (0.05 * amp * s(t, 1.0), 0.30 * amp * s(t, 0.5), 0),
        "Jaw": (-jaw - 0.06 * s(t, -0.5), 0, 0),
        "Dorsal": (0, 0, 0.22 * amp * s(t, -3.6)), "Anal": (0, 0, 0.22 * amp * s(t, -3.6)),
    })
    return pose, (0.30 * amp * s(t, 2.2), 0.70 + 0.20 * amp * s(t, 1.0), 0, 0.10 * amp * s(t, 0.2), 0.28 * amp * s(t, 3.6), 0.14 * amp * s(t, 0.8))


def d_idle(t):
    """stands in the water like a cobra and twirls its light in slow circles"""
    pose, root = d_swim(t, 0.42, 0.14)
    pose = add(pose, {"Head": (-0.24, 0.16 * s(t, 1.2), 0), "S2": (-0.12, 0, 0), "S3": (-0.10, 0, 0), "S4": (-0.06, 0, 0),
                      "Barb1": (0.24 + 0.22 * s(2 * t), 0, 0.26 * s(2 * t, math.pi / 2)), "Barb2": (0.2 + 0.30 * s(2 * t, -0.8), 0, 0.34 * s(2 * t, 0.8)),
                      "Claw": (0.3 * s(2 * t, -1.6), 0, 0.3 * s(2 * t)), "Jaw": (-0.10 * max(0, s(t, -0.8)), 0, 0)})
    return pose, root[:1] + (root[1] + 0.2 + 0.2 * s(t, 0.6), root[2], root[3] + 0.26) + root[4:]


def d_chase(t):
    """a whip with teeth: the whole body cracks from head to tail and the jaws never stop"""
    g = chomp(2 * t, 0.6)
    pose = add(serpent(t, 0.58, 1.15, 0.16, 2), barbel(t, 1.0, 0.30, 0.30, 2), feather(0.15 + 0.25 * s(2 * t), 0.85), {
        "Head": (0.04 + 0.34 * g, 0.40 * s(2 * t, 0.5), 0.12 * s(t)), "Jaw": (-0.06 - 0.80 * g, 0, 0),
        "Dorsal": (0, 0, 0.3 * s(2 * t, -3.6)), "Anal": (0, 0, 0.3 * s(2 * t, -3.6)),
    })
    return pose, (0.30 * s(2 * t, 2.2), 0.2 + 0.35 * s(t, 0.3), 0.5 * s(2 * t, 1.4), 0.10 * s(t, 1.7), 0.34 * s(2 * t, 3.6), 0.28 * s(t, 0.4))


def d_sleep(t):
    """rolled up like a rope, the light laid out in front of its nose"""
    b = s(t)
    pose = add(feather(-0.25 - 0.04 * b, 0.3), {
        "Head": (0.02 + 0.03 * b, -0.34, 0), "Jaw": (-0.05 - 0.04 * s(t, 0.5), 0, 0),
        "S2": (0.02, 0.62, 0), "S3": (0, 0.78 + 0.015 * b, 0), "S4": (0, 0.80, 0), "S5": (0, 0.72, 0), "Tail": (0, 0.55 + 0.06 * s(t, -1), 0),
        "Dorsal": (0, 0, 0.35), "Anal": (0, 0, 1.25),
        "Barb1": (1.72 + 0.03 * b, 0.3, 0), "Barb2": (0.10 + 0.04 * s(t, -0.7), 0, 0.2), "Claw": (0.05 * s(t, -1.4), 0, 0.15 * s(t, -1.2)),
    })
    return pose, (0, -4.25 + 0.07 * b, 0, 0, 0, 0.05)


def d_wake(t):
    a, z = d_sleep(0), d_idle(0)
    jolt = (add(feather(0.7, -0.1), {"Head": (0.30, 0.2, 0), "Jaw": (-0.10, 0, 0), "S2": (-0.05, -0.2, 0), "S3": (0, -0.35, 0), "S4": (0, -0.4, 0), "S5": (0, 0.5, 0), "Tail": (0, 0.7, 0),
                 "Barb1": (0.9, 0, 0), "Barb2": (0.7, 0, 0), "Claw": (0.5, 0, 0)}), (0, 0.6, 0.6, 0.15, 0.1, 0))
    coil = (add(feather(0.1, 0.4), {"Head": (-0.30, 0, 0), "Jaw": (-0.04, 0, 0), "S2": (-0.25, 0.4, 0), "S3": (-0.12, -0.5, 0), "S4": (0, -0.5, 0), "S5": (0, 0.2, 0), "Tail": (0, 0.4, 0),
                 "Barb1": (-0.2, 0, 0), "Barb2": (-0.3, 0, 0)}), (0, 0.2, 0.9, 0.22, 0, 0))
    rear = (add(feather(0.65, -0.45), {"Head": (0.06, 0, 0), "Jaw": (-1.05, 0, 0), "S2": (-0.38, 0.35, 0), "S3": (-0.22, -0.55, 0), "S4": (-0.05, -0.6, 0), "S5": (0, -0.3, 0), "Tail": (0, 0.2, 0),
                 "Barb1": (0.35, 0, 0), "Barb2": (0.5, 0, 0), "Claw": (0.4, 0, 0)}), (0, 1.9, -0.4, 0.62, 0, 0))
    pose, root = keys(t, (0, a), (0.14, jolt, back_out), (0.30, coil), (0.47, rear, back_out), (0.80, rear), (1, z))
    if 0.42 < t < 0.94:  # hisses, sways and cracks the whisker like a whip
        k = math.sin((t - 0.42) / 0.52 * math.pi)
        w = math.sin((t - 0.42) * TAU * 9)
        q = (t - 0.42) * 4
        pose = add(pose, {"Head": (0, 0.10 * k * w + 0.25 * k * s(q / 2), 0), "Jaw": (0.08 * k * w, 0, 0), "S3": (0, 0.2 * k * s(q, -1), 0), "S4": (0, 0.3 * k * s(q, -2), 0), "S5": (0, 0.4 * k * s(q, -3), 0),
                          "Tail": (0, 0.5 * k * s(q, -4), 0), "Barb1": (0.3 * k * s(q), 0, 0.5 * k * s(q, 1)), "Barb2": (0.4 * k * s(q, -1), 0, 0.7 * k * s(q)), "Claw": (0, 0, 0.8 * k * s(q, -1)),
                          "PecL": (0, 0, -0.2 * k * w), "PecR": (0, 0, 0.2 * k * w)})
    return pose, root


def d_attack(t):
    rest = d_swim(0, 0.6)
    coil = (add(feather(0.55, -0.2), {"Head": (0.15, 0.10, 0), "Jaw": (-1.10, 0, 0), "S2": (-0.30, 0.65, 0), "S3": (-0.18, -0.85, 0), "S4": (0, -0.75, 0), "S5": (0, 0.3, 0), "Tail": (0, 0.6, 0),
                 "Barb1": (0.4, 0, 0), "Barb2": (0.4, 0, 0), "Claw": (0.3, 0, 0)}), (0.4, 1.4, 3.0, 0.42, -0.12, 0))
    dart = (add(feather(0.1, 1.1), {"Head": (0.40, 0, 0), "Jaw": (-1.10, 0, 0), "S2": (0.04, -0.06, 0), "S3": (0, 0.06, 0), "S4": (0, 0.05, 0), "S5": (0, -0.1, 0), "Tail": (0, -0.2, 0),
                 "Barb1": (-1.1, 0, 0), "Barb2": (-0.6, 0, 0), "Claw": (-0.4, 0, 0)}), (0, 0.5, -3.0, -0.06, 0, 0))
    bite = (add(feather(0.2, 0.9), {"Head": (-0.10, 0, 0), "Jaw": (0.03, 0, 0), "S2": (0, 0.05, 0), "Barb1": (0.7, 0, 0), "Barb2": (0.8, 0, 0), "Claw": (0.5, 0, 0)}), (0, 0.1, -4.0, -0.14, 0, 0))
    pose, root = keys(t, (0, rest), (0.33, coil, ease_out), (0.38, coil), (0.46, dart, ease_in), (0.5, bite, ease_in), (0.80, bite), (1, rest))
    if 0.5 < t < 0.88:  # twists like a crocodile, the twist running down the body
        k = 1 - (t - 0.5) / 0.38
        q = (t - 0.5) * 5.2
        pose = add(pose, {"Head": (0, 0.20 * k * s(q), 0)}, scale(serpent(q, 0.75, 0.8), k))
        root = root[:3] + (root[3], root[4] + 0.16 * k * s(q, 0.5), root[5] + 0.85 * k * s(q))
    return pose, root


DRAGON_CLIPS = ClipSet("DeepDragonClips", [
    ("Swim", "cycle", 1.6, d_swim), ("Chase", "cycle", 0.8, d_chase), ("Idle", "cycle", 4.0, d_idle),
    ("Sleep", "cycle", 4.5, d_sleep), ("Attack", "once", 1.0, d_attack), ("Wake", "once", 1.4, d_wake),
], {"Attack": 0.5})

# ================================================================ BLACK SWALLOWER
SWA_TAIL = [
    "......###",
    "....####.",
    "..#####..",
    "#####....",
    "####.....",
    "###......",
    "####.....",
    "#####....",
    "..#####..",
    "....####.",
    "......###",
]
SWA_DORSAL = [".#...#...#...", ".##..##..##..", ".####.####.#.", "#############", "#############"]
SWA_PEC = ["###...", "#####.", "######", ".#####", "..###.", "...#.."]
PREY_TAIL = ["...###", "..####", ".####.", "####..", ".####.", "..####", "...###"]
PREY_FIN = ["...###...", ".#######.", "#########"]
VEIL_SIDE = [  # the dark skin gives out in drips where the belly is stretched thin
    "####################",
    "####################",
    "########.#####.#####",
    "##..##...##.#...####",
    "##...#....#......##.",
    ".#...#............#.",
    ".#................#.",
]
VEIL_FRONT = [
    "#################",
    "#################",
    "###.###.#####.###",
    "##...#...#.#...##",
    ".#...#...#.....#.",
    ".#.............#.",
]


def swallower():
    """a small fish wearing an enormous lunch"""
    b = [
        Box("Body", (0, 7.1, 0), (0, 7.1, 0.2), (2.67, 2.0, 5.33)),
        Box("Head", (0, 7.1, -2.2), (0, 7.4, -3.6), (2.67, 2.0, 3.33), "Body"),
        Box("EyeBall", (0, 8.0, -3.8), (0, 8.1, -3.8), (3.33, 1.67, 1.67), "Head"),
        Box("Jaw", (0, 6.4, -2.2), (0, 6.05, -3.9), (3.0, 1.0, 4.0), "Head"),
        Box("TeethTop", (0, 6.5, -5.1), (0, 6.2, -5.05), parent="Head", mask=needles(8, {0: 2, 2: 1, 5: 1, 7: 2}, 3, up=False), plane="front", thick=0.33),
        Box("Saddle", (0, 6.6, 0.7), (0, 6.35, 0.8), (3.67, 1.0, 5.33), "Body"),
        Box("Belly", (0, 6.0, 0.8), (0, 4.1, 0.9), (5.67, 4.0, 6.67), "Body", glass=(212, 196, 244, 0.7)),
        Box("BellyLow", (0, 2.1, 0.9), (0, 1.65, 0.9), (4.33, 1.0, 5.33), "Belly", glass=(212, 196, 244, 0.7)),
        Box("Collar", (0, 6.2, 0.7), (0, 6.0, 0.8), (5.0, 1.0, 6.0), "Belly"),
        Box("VeilF", (0, 6.0, -2.45), (0, 5.22, -2.45), parent="Belly", mask=VEIL_FRONT, plane="front", thick=0.25),
        Box("VeilB", (0, 6.0, 4.25), (0, 5.22, 4.25), parent="Belly", mask=VEIL_FRONT, plane="front", thick=0.25),
        Box("Prey", (0, 5.4, 0.8), (0, 3.45, 0.2), (2.0, 2.67, 3.67), "Belly"),
        Box("PreyTail", (0, 3.45, 1.9), (0, 3.45, 2.8), parent="Prey", mask=PREY_TAIL, thick=0.4),
        Box("PreyFin", (0, 4.7, 0.3), (0, 5.1, 0.3), parent="Prey", mask=PREY_FIN, thick=0.4),
        Box("Mid", (0, 7.1, 2.7), (0, 7.1, 4.2), (2.0, 1.67, 3.33), "Body"),
        Box("Mid2", (0, 7.1, 5.6), (0, 7.15, 6.7), (1.33, 1.33, 2.67), "Mid"),
        Box("Tail", (0, 7.15, 7.7), (0, 7.15, 9.1), parent="Mid2", mask=SWA_TAIL, thick=0.4),
        Box("Dorsal", (0, 8.0, 0.8), (0, 8.75, 0.9), parent="Body", mask=SWA_DORSAL, thick=0.33),
        Box("Anal", (0, 6.4, 4.6), (0, 6.0, 4.8), parent="Mid", mask=SWA_DORSAL[:1:-1], thick=0.33),
    ]
    b += pair("Veil", (2.85, 6.0, 0.9), (2.85, 5.08, 0.9), parent="Belly", mask=VEIL_SIDE, thick=0.25)
    b += pair("TeethLow", (1.33, 6.4, -4.6), (1.33, 6.9, -4.5), parent="Jaw", mask=needles(9, {0: 5, 3: 2, 5: 3, 8: 2}, 6), thick=0.33)
    b += pair("Pec", (1.2, 6.8, -1.2), (2.2, 6.8, -0.7), parent="Body", mask=SWA_PEC, plane="top", thick=0.33)
    return b


def swallower_paint(c, box, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if box.startswith("Teeth"):
        return tooth_paint(c, P, "Low" in box)
    if box in ("Body", "Mid", "Mid2"):
        shade(c, P, 0.80, 0.18)
        if c.side:
            for i in range(1, c.w, 3):  # a neat lateral line
                c.put(i, c.h // 2, P["tip"], True)
        elif c.face == "top":
            c.stripes(mix(back, top, 0.55), 4, 1, start=1, vertical=False)
    elif box == "Head":
        shade(c, P, 0.99, 0.2)
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.rect(2, 3, c.w - 4, c.h - 3, P["throat"])
        elif c.face in ("front", "left", "right"):
            c.row(-1, P["gum"])
            if c.face == "front":
                c.put(2, 2, mul(back, 0.6))
                c.put(-3, 2, mul(back, 0.6))
            else:
                c.rect(-2, 2, 1, c.h - 4, back)
    elif box == "EyeBall":
        c.fill(back)
        if c.face == "front":
            for j in range(1, c.h - 1):
                c.put(0, j, P["glare"], True)
                c.put(-1, j, P["glare"], True)
    elif box == "Jaw":
        c.fill(top)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(3, 3, c.w - 6, c.h - 5, P["tongue"])
        elif c.face == "bottom":
            c.fill(belly)
        else:
            c.row(0, P["gum"])
    elif box == "Saddle":
        c.fill(back if c.face == "top" else top)
        if c.side:
            c.stripes(mix(top, back, 0.6), 4, 1, start=2)
    elif box == "Collar":
        c.fill(back if c.face == "top" else top)
        if c.face not in ("top", "bottom"):
            for i in range(c.w):
                c.put(i, -1, mix(top, P["skin"], 0.8 if i % 2 else 0.4))
    elif box.startswith("Veil"):
        for j in range(c.h):
            c.row(j, mix(top, P["skin"], max(0, (j - 1) / (c.h - 1))))
    elif box == "Prey":
        c.fill(P["prey"])
        if c.face == "top":
            c.fill(P["prey2"])
        elif c.face == "bottom":
            c.fill(P["prey3"])
        elif c.side:
            c.rect(0, 5, c.w, 3, P["prey3"])
            c.row(0, P["prey2"])
            for i in (4, 7):  # clown stripes
                c.rect(i, 0, 1, c.h, P["prey3"])
            c.rect(1, 1, 3, 3, (255, 255, 255), True)  # wide awake in there
            c.rect(1, 2, 1, 1, (20, 16, 30), True)
            c.put(0, 5, P["throat"])
        elif c.face == "front":
            for i in (0, -2):
                c.rect(i if i >= 0 else c.w + i, 1, 2, 3, (255, 255, 255), True)
                c.put(0 if i == 0 else -1, 2, (20, 16, 30), True)
            c.rect(2, 5, 2, 2, P["throat"], True)
    elif box in ("PreyTail", "PreyFin"):
        rays(c, P["prey2"], P["prey"], None, 0, box == "PreyFin")
    elif box in ("Tail", "Dorsal", "Anal"):
        rays(c, P["ray"], P["fin"], None, 0, box != "Tail")
        for j in range(c.h):
            for i in range(c.w):
                if (box == "Tail" and i >= c.w - 2) or (box == "Dorsal" and j == 0) or (box == "Anal" and j == c.h - 1):
                    c.put(i, j, P["tip"], True)
    elif box.startswith("Pec"):
        rays(c, P["ray"], P["fin"])
        c.col(-1 if box.endswith("R") else 0, P["tip"])


SWALLOWER = dict(top=(78, 62, 100), back=(44, 34, 62), belly=(110, 86, 128), skin=(168, 150, 190), mouth=(236, 104, 50), throat=(110, 26, 30), tongue=(255, 172, 96), gum=(168, 60, 40),
                 tooth=W_, fin=(108, 82, 126), ray=(66, 50, 86), tip=(255, 158, 66), glare=(255, 214, 90), prey=(255, 132, 44), prey2=(226, 84, 28), prey3=(255, 226, 170), lid=(44, 34, 62))

# ---------------------------------------------------------------- swallower clips
SCHAIN = ["Mid", "Mid2", "Tail"]


def slosh(t, x=0.0, z=0.0, f=1, ph=0.0, base=0.0):
    """the belly swings after the body, lunch swings after the belly and its tail after that"""
    return {"Belly": (base + x * s(2 * f * t, ph - 1.1), 0, z * s(f * t, ph - 0.9)),
            "Prey": (-base * 0.5 + x * 1.6 * s(2 * f * t, ph - 2.3), 0.9 * z * s(f * t, ph - 1.4), z * 1.9 * s(f * t, ph - 2.0)),
            "PreyTail": (0, 0.25 * s(2 * f * t, ph - 2.6), 0)}


def w_swim(t, amp=1.0, jaw=0.16):
    pose = swish(2 * t, SCHAIN, 0.46 * amp, lag=0.9, grow=0.8)
    pose = add(pose, slosh(t, 0.055 * amp, 0.13 * amp), feather(0.05 + 0.40 * s(2 * t, 0.6), 0.15, 0.3 * s(2 * t, 1.9)), {
        "Head": (0.06 * amp * s(2 * t, 0.4), 0.09 * amp * s(2 * t, 0.7), 0), "Jaw": (-jaw - 0.08 * s(2 * t, -0.6), 0, 0),
        "Dorsal": (0, 0, 0.12 * amp * s(t, -1)), "Anal": (0, 0, 0.15 * amp * s(2 * t, -1.8)),
    })
    return pose, (0.12 * amp * s(t, 2.0), 0.24 * amp * s(2 * t), 0, 0.06 * amp * s(2 * t, 1.5), 0.05 * amp * s(2 * t, 3.7), 0.10 * amp * s(t, 0.3))


def w_idle(t):
    """hangs there digesting; every so often lunch kicks and the swallower looks down at itself"""
    pose, root = w_swim(t, 0.45, 0.10)
    k = math.sin(math.pi * max(0.0, min(1.0, (t - 0.42) / 0.34))) ** 2
    w = math.sin(TAU * 9 * t)
    look = math.sin(math.pi * max(0.0, min(1.0, (t - 0.46) / 0.44))) ** 2
    pose = add(pose, {"Prey": (0.12 * k * w, 0.22 * k * w, 0), "PreyTail": (0, 0.7 * k * w, 0), "Belly": (0.05 * k * w, 0, 0.05 * k * s(9 * t, 1)),
                      "Head": (-0.40 * look, 0.42 * look, 0), "Jaw": (-0.20 * look, 0, 0)})
    return pose, root


def w_chase(t):
    """far too heavy and far too greedy: tail a blur, belly slamming about, neck stretched at the thief"""
    g = chomp(t, 0.62)
    pose = swish(t * 3, SCHAIN, 0.70, lag=1.0, grow=0.8)
    pose = add(pose, slosh(t, 0.12, 0.20, 1, 0.3, -0.18), feather(0.1 + 0.65 * s(3 * t), 0.35, 0.4 * s(3 * t, 1.3)), {
        "Head": (0.06 + 0.50 * g, 0.14 * s(t, 0.7), 0.08 * s(t)), "Jaw": (-0.10 - 1.0 * g, 0, 0), "PreyTail": (0, 0.5 * s(4 * t), 0),
        "Dorsal": (0, 0, 0.2 * s(t, -1)), "Anal": (0, 0, 0.25 * s(3 * t, -1.8)),
    })
    return pose, (0.30 * s(t, 1.0), 0.45 + 0.50 * s(2 * t, 0.2), 0.30 * s(2 * t, 1.6), -0.08 + 0.10 * s(2 * t, 2.0), 0.10 * s(t, 3.7), 0.18 * s(t, 0.3))


def w_sleep(t):
    """sits on its lunch like a beanbag, chin on its chest"""
    b = s(t)
    pose = add(feather(-0.55 - 0.06 * b, 0.1), {
        "Head": (-0.34 + 0.05 * b, 0.10, 0), "Jaw": (-0.06 - 0.08 * s(t, 0.6), 0, 0),
        "Belly": (0.02 * b, 0, -0.03), "Prey": (0.05 * s(t, -0.8), 0.10 * s(t, -0.5), 0.28 + 0.06 * s(t, -1.0)), "PreyTail": (0, 0.3 + 0.1 * s(t, -1.5), 0),
        "Mid": (0.26 - 0.03 * b, 0.12, 0), "Mid2": (0.34, 0.2, 0), "Tail": (0.1, 0.25 + 0.05 * s(t, -1), 0), "Dorsal": (0, 0, 0.3), "Anal": (0, 0, 0.3),
    })
    return pose, (0, -1.04 + 0.07 * b, 0, 0.02 * b, 0, 0.04)


def w_wake(t):
    a, z = w_sleep(0), w_idle(0)
    jolt = (add(feather(0.8, -0.1), {"Head": (0.35, 0, 0), "Jaw": (-0.25, 0, 0), "Belly": (0.22, 0, 0), "Prey": (0.3, 0, 0), "Mid": (-0.25, 0, 0), "Mid2": (-0.3, 0, 0), "Tail": (0, 0.3, 0)}),
            (0, 1.7, 0.3, 0.12, 0, 0))
    squash = (add(feather(-0.3, 0.2), {"Head": (-0.30, 0, 0), "Jaw": (0, 0, 0), "Belly": (-0.18, 0, 0), "Prey": (-0.3, 0, 0), "Mid": (0.15, 0, 0)}), (0, -0.3, 0.5, -0.10, 0, 0))
    gape = (add(feather(0.6, -0.3), {"Head": (0.66, 0, 0), "Jaw": (-1.55, 0, 0), "Belly": (-0.30, 0, 0), "Prey": (-0.15, 0, 0), "Mid": (-0.16, 0, 0), "Mid2": (-0.16, 0, 0)}), (0, 1.0, -0.9, 0.22, 0, 0))
    pose, root = keys(t, (0, a), (0.13, jolt, back_out), (0.30, squash), (0.46, gape, back_out), (0.80, gape), (1, z))
    if t > 0.10:  # everything soft keeps wobbling
        k = math.sin(min(1.0, (t - 0.10) / 0.9) * math.pi)
        pose = add(pose, {"Belly": (0.07 * k * s(6 * t), 0, 0.15 * k * s(5 * t)), "Prey": (0.15 * k * s(6 * t, -1), 0.2 * k * s(4 * t), 0.30 * k * s(5 * t, -1.1)), "PreyTail": (0, 0.7 * k * s(9 * t), 0)})
    if 0.44 < t < 0.90:
        k = math.sin((t - 0.44) / 0.46 * math.pi)
        w = math.sin((t - 0.44) * TAU * 8)
        pose = add(pose, {"Head": (0, 0.12 * k * w, 0), "Jaw": (0.08 * k * w, 0, 0), "Mid": (0, -0.12 * k * w, 0), "Mid2": (0, -0.2 * k * w, 0), "Tail": (0, -0.35 * k * w, 0)})
    return pose, root


def w_attack(t):
    rest = w_swim(0, 0.6)
    rear = (add(feather(0.5, -0.2), {"Head": (0.60, 0, 0), "Jaw": (-1.50, 0, 0), "Belly": (0.20, 0, 0), "Prey": (0.25, 0, 0), "Mid": (0, 0.3, 0), "Mid2": (0, 0.4, 0), "Tail": (0, 0.5, 0)}), (0, 0.8, 2.0, 0.26, 0, 0))
    lunge = (add(feather(0.1, 0.9), {"Head": (0.62, 0, 0), "Jaw": (-1.60, 0, 0), "Belly": (-0.42, 0, 0), "Prey": (-0.25, 0, 0), "Mid": (0, -0.2, 0), "Mid2": (0, -0.3, 0), "Tail": (0, -0.4, 0)}), (0, 0.5, -2.2, 0.02, 0, 0))
    bite = (add(feather(0.2, 0.6), {"Head": (-0.16, 0, 0), "Jaw": (0.03, 0, 0), "Belly": (0.30, 0, 0), "Prey": (0.40, 0, 0)}), (0, 0.1, -3.0, -0.10, 0, 0))
    gulp = (add(feather(0.4, 0.1), {"Head": (0.55, 0, 0), "Jaw": (-0.08, 0, 0), "Belly": (-0.10, 0, 0), "Prey": (-0.2, 0, 0)}), (0, 0.9, -1.8, 0.20, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, rear, ease_out), (0.37, rear), (0.46, lunge, ease_in), (0.5, bite, ease_in), (0.62, bite), (0.76, gulp), (0.84, gulp), (1, rest))
    if t > 0.5:  # down it goes: the belly takes the bounce
        k = math.exp(-4 * (t - 0.5)) * min(1.0, (1 - t) / 0.12)
        q = (t - 0.5) * 6
        pose = add(pose, {"Belly": (0.10 * k * s(q), 0, 0.20 * k * s(q, 0.6)), "Prey": (0.2 * k * s(q, -1), 0.3 * k * s(q), 0.35 * k * s(q, -0.8)), "PreyTail": (0, 0.8 * k * s(1.5 * q), 0),
                          "Mid": (0, -0.35 * k * s(q), 0), "Mid2": (0, -0.4 * k * s(q, -0.8), 0), "Tail": (0, -0.5 * k * s(q, -1.6), 0)})
        root = root[:4] + (root[4] + 0.22 * k * s(q), root[5])
    return pose, root


SWALLOWER_CLIPS = ClipSet("DeepSwallowerClips", [
    ("Swim", "cycle", 2.0, w_swim), ("Chase", "cycle", 0.9, w_chase), ("Idle", "cycle", 4.0, w_idle),
    ("Sleep", "cycle", 4.2, w_sleep), ("Attack", "once", 1.0, w_attack), ("Wake", "once", 1.4, w_wake),
], {"Attack": 0.5})

# ================================================================ the family
MOBS = [
    Mob("Event Horizon Angler", "EventAngler", angler(True), EVENT, angler_paint, ANGLER_CLIPS, 17.5,
        [Eye("Head", 0, 2, 3, 3, "side", white=(255, 206, 84), pupil=(10, 0, 16), shine=(255, 250, 230), pupil_at=(0, 1), ring=(10, 2, 20)),
         Eye("Head", 0, 2, 3, 3, "front", white=(255, 206, 84), pupil=(10, 0, 16), shine=(255, 250, 230), pupil_at=(2, 1), ring=(10, 2, 20))]),
    Mob("Anglerfish", "Anglerfish", angler(), ANGLER, angler_paint, ANGLER_CLIPS, 16,
        [Eye("Head", 0, 2, 3, 3, "side", white=(255, 240, 150), pupil_at=(0, 1), ring=(40, 26, 66)),
         Eye("Head", 0, 2, 3, 3, "front", white=(255, 240, 150), pupil_at=(2, 1), ring=(40, 26, 66))]),
    Mob("Viperfish", "Viperfish", viper(), VIPER, viper_paint, VIPER_CLIPS, 21.5,
        [Eye("EyeBall", 1, 2, 4, 3, "side", white=(214, 250, 255), pupil=(8, 14, 34), pupil_at=(0, 0))]),
    Mob("Sloane's Viperfish", "SloanesViperfish", sloane(), SLOANE, viper_paint, VIPER_CLIPS, 21,
        [Eye("EyeBall", 1, 2, 4, 3, "side", white=(255, 246, 190), pupil=(40, 20, 80), pupil_at=(0, 0))]),
    Mob("Dragonfish", "Dragonfish", dragon(), DRAGON, dragon_paint, DRAGON_CLIPS, 21.8,
        [Eye("EyeBall", 1, 1, 4, 3, "side", white=(255, 226, 120), pupil=(70, 0, 28), shine=(255, 150, 170), pupil_at=(0, 0))]),
    Mob("Black Swallower", "BlackSwallower", swallower(), SWALLOWER, swallower_paint, SWALLOWER_CLIPS, 13.9,
        [Eye("EyeBall", 1, 1, 3, 3, "side", white=(255, 214, 90), pupil=(30, 14, 36), pupil_at=(0, 1))]),
]


# ================================================================ checks and previews
def check_masks():
    """the game centres each mesh in its box, so a cut-out must touch all four sides of its grid"""
    for m in MOBS:
        for b in m.boxes:
            if b.mask:
                assert trim(b.mask) == b.mask, f"{m.species}: the mask of {b.name} has an empty border"


def separate(m):
    """two boxes whose faces lie in one plane flicker in the game: nudges one of them by a hair (teeth and
    veils outwards, everything else inwards)"""
    thin = {"side": 0, "top": 1, "front": 2}
    for _ in range(12):
        clean = True
        for i, a in enumerate(m.boxes):
            for b in m.boxes[i + 1:]:
                for k in range(3):
                    if not any(abs(a.at[k] + d * a.size[k] / 2 - b.at[k] - d * b.size[k] / 2) < 0.02 for d in (-1, 1)):
                        continue
                    if min(min(a.at[q] + a.size[q] / 2, b.at[q] + b.size[q] / 2) - max(a.at[q] - a.size[q] / 2, b.at[q] - b.size[q] / 2) for q in range(3) if q != k) < 0.05:
                        continue
                    can = [x for x in (b, a) if not x.mask or thin[x.plane] == k]
                    if can:
                        x = next((x for x in can if x.name.startswith(("Teeth", "Fang", "Veil"))), can[0])
                        x.size = tuple(v + (0.05 if x.name.startswith(("Teeth", "Fang", "Veil")) else -0.05) * (q == k) for q, v in enumerate(x.size))
                        clean = False
        if clean:
            return


for _m in MOBS:
    separate(_m)

_setup = boxlib.setup_render


def setup_render():
    """previews only: draws the glass boxes see-through (the exported file keeps its one skin)"""
    for m in MOBS:
        for b in m.boxes:
            o = bpy.data.objects.get(f"{m.template}__{b.name}") if b.glass else None
            if o:
                mat = bpy.data.materials.new(f"Glass_{m.template}_{b.name}")
                mat.diffuse_color = tuple(lin(v) for v in b.glass[:3]) + (1 - b.glass[3],)
                o.data.materials.clear()
                o.data.materials.append(mat)
    return _setup()


check_masks()
if __name__ == "__main__":
    boxlib.setup_render = setup_render
    run("Deep", MOBS, "mobs_deep.py")
