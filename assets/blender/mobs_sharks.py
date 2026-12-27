# The shark guardians as box-mobs (see boxlib.py): 14 species on one set of joints, each with its own
# head, fins and skin. Clips: SharkSwimClips.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boxlib import *  # noqa: F401,F403

# ---------------------------------------------------------------- silhouettes ('#' = painted, column 0 = front)
DORSAL = [
    ".......##",
    "......###",
    ".....####",
    "....####.",
    "...#####.",
    "...#####.",
    "..######.",
    ".########",
    "#########",
    "#########",
]
DORSAL_BLUNT = [
    "....####.",
    "...#####.",
    "..######.",
    "..######.",
    ".########",
    ".########",
    "#########",
    "#########",
]
DORSAL2 = ["..###", ".####", "#####"]
TAIL = [  # crescent, long upper lobe
    ".......###",
    "......####",
    ".....####.",
    "....#####.",
    "...#####..",
    "..#####...",
    "######....",
    "######....",
    "######....",
    "..#####...",
    "...####...",
    "....####..",
    ".....###..",
]
TAIL_LOW = [  # long, low sweep for the bottom dwellers
    "..........###",
    "........#####",
    "......######.",
    "....######...",
    "#########....",
    "########.....",
    "#######......",
    "..####.......",
    "...###.......",
]
PEC = [  # +X fin seen from above, column 0 = the body
    "#####........",
    "########.....",
    "##########...",
    "############.",
    ".############",
    "...########..",
    ".....####....",
]
PEC_WIDE = [
    "######.........",
    "##########.....",
    "#############..",
    "###############",
    ".##############",
    "..###########..",
    "....#######....",
    "......###......",
]
PELVIC = ["####..", "######", ".#####", "...##."]
ANAL = ["#####", ".####", "...##"]
TEETH_UP = ["#.#.#.#.#", "#.#.#.#.#"]
TEETH_LOW = [".#.#.#.#."]


def shark(head="point", stocky=0.0, dorsal=DORSAL, tail=TAIL, pec=PEC, teeth=True, extra=()):
    """The shared skeleton. stocky widens the trunk."""
    k = stocky
    b = [
        Box("Body", (0, 3.3, 0), (0, 3.3, 0), (4.33 + k, 4.0 + k * 0.6, 5.67)),
        Box("Hump", (0, 5.2, 0), (0, 5.45 + k * 0.3, 0.33), (2.33 + k, 0.67, 4.33), "Body"),
        Box("Head", (0, 3.6, -2.7), (0, 3.95, -4.1), (3.67 + k, 2.67, 3.33), "Body"),
        Box("Mid", (0, 3.3, 2.7), (0, 3.4, 4.3), (3.33 + k * 0.7, 3.0, 3.67), "Body"),
        Box("TailBase", (0, 3.5, 6.0), (0, 3.6, 7.2), (1.67, 1.67, 3.0), "Mid"),
        Box("Tail", (0, 3.7, 8.6), (0, 4.4, 9.9), parent="TailBase", mask=tail, thick=0.6),
        Box("Dorsal", (0, 5.6, 0.2), (0, 7.2 + k * 0.4, 0.9), parent="Body", mask=dorsal, thick=0.67),
        Box("Dorsal2", (0, 4.8, 4.6), (0, 5.3, 4.9), parent="Mid", mask=DORSAL2, thick=0.4),
        Box("Anal", (0, 1.9, 4.6), (0, 1.5, 4.9), parent="Mid", mask=ANAL, thick=0.4),
    ]
    b += pair("Pec", (2.0 + k / 2, 2.1, -0.9), (2.0 + k / 2 + len(pec[0]) / 6, 2.1, -0.2), mask=pec, plane="top", thick=0.42, parent="Body")
    b += pair("Pelvic", (1.4, 2.0, 3.4), (2.2, 2.0, 3.7), mask=PELVIC, plane="top", thick=0.33, parent="Mid")
    if head == "point":
        b += [Box("Snout", (0, 4.0, -5.7), (0, 4.0, -6.4), (2.67 + k, 1.67, 1.33), "Head"),
              Box("Jaw", (0, 2.75, -2.9), (0, 2.2, -4.2), (3.0 + k, 1.0, 3.0), "Head")]
        front = -5.8
    elif head == "blunt":
        b += [Box("Snout", (0, 4.0, -5.7), (0, 4.0, -6.0), (3.0 + k, 2.0, 0.67), "Head"),
              Box("Jaw", (0, 2.75, -2.9), (0, 2.2, -4.2), (3.33 + k, 1.0, 3.0), "Head")]
        front = -5.8
    if teeth:
        b += [Box("TeethTop", (0, 2.7, front), (0, 2.35, front + 0.35), parent="Head", mask=TEETH_UP, plane="front", thick=0.33),
              Box("TeethLow", (0, 2.7, front), (0, 2.85, front + 0.45), parent="Jaw", mask=TEETH_LOW, plane="front", thick=0.33)]
    b += list(extra)
    return b


# ---------------------------------------------------------------- skins
def paint(c, box, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    r = c.rnd
    if box.startswith("Teeth"):
        c.fill(P["tooth"])
        c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}
        return
    if box in ("Body", "Mid", "TailBase", "Hump"):
        if box == "Hump":
            c.fill(top)
        else:
            c.countershade(top, belly, 0.62)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
        if box == "Body" and c.side:
            for g in range(5):  # gill slits, slanting back
                for j in range(3, 9):
                    c.put(1 + g * 2 + (1 if j > 5 else 0), j, P["gill"])
    elif box == "Head":
        c.countershade(top, belly, 0.72)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
        elif c.face == "bottom":
            c.fill(P["mouth"])
        elif c.side:
            c.rect(1, 1, 4, 1, back)  # brow
            for i in range(c.w):  # gum line and teeth along the lip
                c.put(i, -1, P["mouth"])
                if i % 2 == 0 and i < c.w - 2:
                    c.put(i, -1, P["tooth"], True)
        elif c.face == "front":
            c.row(-1, P["mouth"])
    elif box == "Snout":
        c.countershade(top, belly, 0.75)
        if c.face == "front":
            c.put(1, 2, back)
            c.put(-2, 2, back)
        if c.face == "bottom":
            c.speckle(mix(belly, back, 0.4), 0.18)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 2, 3, c.h - 3, mix(P["mouth"], (255, 170, 170), 0.35))  # tongue
        elif c.side:
            for i in range(0, c.w - 2):
                if i % 2 == 1:
                    c.put(i, 0, P["tooth"], True)
        if c.face == "bottom":
            c.speckle(mul(belly, 0.88), 0.2)
    elif box in ("Tail", "Dorsal", "Dorsal2", "Anal"):
        c.fill(top)
        for j in range(c.h):
            for i in range(c.w):
                if i + j < 3 or (box != "Tail" and j < 2):
                    c.put(i, j, back)
        tip = P.get("tip")
        if tip:
            c.rect(0, 0, c.w, 3 if box != "Tail" else 2, tip)
            if box == "Tail":
                c.rect(0, c.h - 2, c.w, 2, tip)
    elif box.startswith("Pec") or box.startswith("Pelvic"):
        c.fill(top if c.face == "top" else mix(belly, top, 0.25))
        c.row(-1, back)
        out = -1 if box.endswith("R") else 0
        if P.get("tip"):
            c.rect(c.w - 3 if out else 0, 0, 3, c.h, P["tip"])
    else:
        c.fill(top)
    mark = P.get("mark")
    if mark:
        mark(c, box, P)


SKIN = ("Body", "Mid", "TailBase", "Head", "Hump", "Snout")


def tiger(c, box, P):
    if box in SKIN and c.face != "bottom" and box != "Snout":
        c.stripes(P["stripe"], 4, 2 if c.side else 1, start=1, vertical=c.side, wobble=True, j1=round(c.h * 0.6) if c.side else None)
    if box in ("Tail", "Dorsal"):
        c.stripes(P["stripe"], 4, 1, start=1, vertical=False)


def scarred(c, box, P):
    if c.side and box in ("Mid", "TailBase", "Body"):
        for i, j, n in ((2, 1, 5), (7, 2, 4), (1, 5, 3)):
            for q in range(n):
                c.put(i + q, j + q // 2, P["scar"])
    if box == "Head" and c.side:
        for q in range(5):
            c.put(4 + q // 2, q, P["scar"])
    if box == "Dorsal":
        c.rect(6, 4, 3, 2, back_or(P))
    if box in SKIN and c.face == "top":
        c.speckle(P["scar"], 0.035, 0.6)


def back_or(P):
    return mul(P["back"], 0.7)


def stars(c, box, P):
    if box in SKIN + ("Tail", "Dorsal", "PecL", "PecR") and c.face != "bottom":
        for _ in range(max(1, c.w * c.h // 26)):
            c.put(r_(c, c.w), r_(c, max(1, round(c.h * 0.7))), P["star"], True)
        if c.w > 7 and c.h > 7:
            i, j = 1 + r_(c, c.w - 3), 1 + r_(c, max(1, c.h // 2))
            for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                c.put(max(0, i + a), max(0, j + b), P["star"] if (a, b) == (0, 0) else P["nebula"], True)


def r_(c, n):
    return c.rnd.randrange(max(1, n))


def lava(c, box, P):
    """rocky plates with glowing cracks"""
    if box in SKIN + ("Jaw", "Tail", "Dorsal", "PecL", "PecR"):
        c.speckle(P["back"], 0.25, 0.7)
        if box in ("Jaw",) and c.face == "top":
            return
        i, j = r_(c, c.w), 0
        for _ in range(c.h + c.w // 2):
            c.put(i, j, P["lava"], True)
            if c.rnd.random() < 0.55:
                i = min(c.w - 1, max(0, i + c.rnd.choice((-1, 1))))
            else:
                j += 1
            if j >= c.h:
                i, j = r_(c, c.w), 0
        c.speckle(P["ember"], 0.03)


def gummy(c, box, P):
    """sugar-dusted jelly with a pale filling"""
    if box in SKIN + ("Tail", "Dorsal", "PecL", "PecR", "Jaw") and not (box == "Jaw" and c.face == "top"):
        for j in range(c.h):
            for i in range(c.w):
                if (i + j) % 7 == 0 and c.face != "bottom":
                    c.put(i, j, mix(c.get(i, j), (255, 255, 255), 0.28))
        c.speckle((255, 255, 255), 0.07)


def glitch(c, box, P):
    """broken scan lines and colour blocks"""
    if box.startswith("Teeth") or (box in ("Jaw",) and c.face == "top"):
        return
    for _ in range(max(1, c.w * c.h // 30)):
        w = 2 + r_(c, 4)
        c.rect(r_(c, c.w), r_(c, c.h), w, 1, c.rnd.choice((P["g1"], P["g2"], P["g3"])), True)
    if c.side:
        for j in range(1, c.h, 4):
            for i in range(c.w):
                c.put(i, j, mul(c.get(i, j), 0.75))


def hollow(c, box, P):
    """bone white, with black cracks and an empty mouth"""
    if box in SKIN + ("Tail", "Dorsal", "PecL", "PecR"):
        i, j = r_(c, c.w), 0
        while j < c.h:
            c.put(i, j, P["void"])
            i = min(c.w - 1, max(0, i + c.rnd.choice((-1, 0, 1))))
            j += 1
        c.speckle(mul(P["top"], 0.9), 0.12)


def megamouth(c, box, P):
    if box == "Lip":
        c.fill(P["lip"])
        c.speckle(mix(P["lip"], (255, 255, 255), 0.35), 0.2)
    elif box == "Jaw" and c.face in ("front", "left", "right"):
        c.fill(P["belly"])
        c.row(0, P["lip"])
    elif box in ("Body", "Head") and c.face != "bottom":
        c.speckle(mix(P["top"], P["belly"], 0.35), 0.06)
    if P.get("star"):
        stars(c, box, P)


def basking(c, box, P):
    if box in ("Body", "Head", "Mid") and c.face != "bottom":
        c.speckle(P["back"], 0.12, 0.6)
    if box == "Body" and c.side:  # gill slits that nearly circle the neck
        for g in range(5):
            for j in range(0, c.h - 1):
                c.put(1 + g * 2, j, P["gill"])
    if box == "Rakers":
        c.fill(P["mouth"])
        c.stripes(P["raker"], 2, 1)


def goblin(c, box, P):
    if box == "Blade":
        c.fill(P["top"])
        c.row(-1, P["back"])
        c.speckle(P["back"], 0.12)
    elif box in SKIN and c.face != "bottom":
        c.speckle(mix(P["top"], P["vein"], 0.5), 0.1, 0.5)
    if P.get("void"):
        hollow(c, box, P)


def hammer(c, box, P):
    if box == "Hammer":
        c.countershade(P["top"], P["belly"], 0.62)
        if c.face == "front":
            c.rect(3, 2, 1, 1, P["back"])
            c.rect(c.w - 4, 2, 1, 1, P["back"])
        if c.face == "top":
            c.row(0, P["back"])
    if P.get("g1"):
        glitch(c, box, P)


W = (255, 255, 250)
BASE = {"mouth": (150, 28, 45), "tooth": W, "gill": (40, 48, 60)}


def pal(top, back, belly, **kw):
    return {**BASE, "top": top, "back": back, "belly": belly, **kw}


GREAT = pal((96, 116, 140), (68, 86, 110), (236, 240, 244))
MEGA = pal((58, 66, 82), (38, 44, 58), (198, 202, 210), scar=(158, 168, 180), mark=scarred, gill=(170, 26, 34), mouth=(170, 20, 32))
BULL = pal((150, 144, 132), (112, 106, 96), (236, 230, 218))
TIGER = pal((132, 144, 112), (98, 108, 82), (238, 238, 220), stripe=(62, 68, 50), mark=tiger)
STAR = pal((74, 44, 146), (48, 26, 104), (255, 190, 255), star=(255, 244, 140), nebula=(255, 140, 240), mark=stars, tip=(255, 210, 90), gill=(255, 140, 240))
METEOR = pal((104, 88, 82), (66, 54, 52), (176, 150, 130), lava=(255, 140, 30), ember=(255, 220, 90), mark=lava, gill=(255, 120, 30), mouth=(255, 96, 20))
GUMMY = pal((255, 112, 168), (236, 70, 136), (255, 232, 244), mark=gummy, gill=(214, 52, 120), mouth=(190, 30, 100), tip=(120, 236, 255))
HAMMER = pal((124, 138, 158), (92, 104, 124), (240, 242, 246), mark=hammer)
GLITCH = pal((34, 224, 110), (16, 130, 70), (20, 26, 30), mark=hammer, g1=(255, 40, 200), g2=(60, 240, 255), g3=(255, 255, 90), gill=(255, 40, 200), mouth=(255, 40, 200))
GOBLIN = pal((236, 158, 168), (206, 116, 132), (250, 216, 220), mark=goblin, vein=(190, 70, 100), gill=(178, 60, 84))
NOTHING = pal((244, 244, 250), (208, 208, 220), (255, 255, 255), mark=goblin, vein=(200, 200, 210), void=(12, 12, 18), gill=(12, 12, 18), mouth=(8, 8, 12), tooth=(12, 12, 18))
BASK = pal((108, 110, 124), (80, 80, 94), (190, 186, 182), mark=basking, mouth=(232, 132, 142), raker=(255, 214, 206))
MEGAM = pal((84, 74, 84), (58, 48, 58), (168, 158, 160), mark=megamouth, lip=(226, 214, 208), mouth=(210, 110, 130))
VOIDM = pal((40, 18, 70), (22, 8, 42), (132, 70, 196), mark=megamouth, lip=(196, 120, 255), mouth=(255, 90, 220), star=(214, 160, 255), nebula=(130, 60, 210), gill=(196, 120, 255))


# ---------------------------------------------------------------- special heads
def hammer_boxes():
    b = shark(head="none", teeth=False, dorsal=[".." + DORSAL[0]] + [".." + r for r in DORSAL])
    b += [Box("Hammer", (0, 3.9, -5.4), (0, 3.95, -6.4), (10.0, 1.67, 2.0), "Head"),
          Box("Jaw", (0, 2.75, -2.9), (0, 2.25, -4.0), (2.67, 1.0, 2.67), "Head"),
          Box("TeethTop", (0, 2.7, -5.4), (0, 2.45, -5.3), parent="Head", mask=["#.#.#.#"], plane="front", thick=0.33)]
    return b


def goblin_boxes():
    blade = ["......########", "...###########", "##############", "...###########"]
    b = shark(head="none", teeth=False, dorsal=DORSAL_BLUNT, tail=TAIL_LOW)
    b += [Box("Snout", (0, 4.3, -5.7), (0, 4.3, -6.1), (2.33, 1.33, 1.0), "Head"),
          Box("Blade", (0, 4.5, -5.9), (0, 4.75, -8.6), parent="Head", mask=blade, thick=1.33),
          Box("Jaw", (0, 2.8, -2.9), (0, 2.25, -4.7), (2.67, 1.0, 4.0), "Head"),
          Box("TeethTop", (0, 2.7, -5.8), (0, 2.35, -5.6), parent="Head", mask=["#.#.#.#", "#.#.#.#"], plane="front", thick=0.33),
          Box("TeethLow", (0, 2.7, -5.8), (0, 3.0, -6.4), parent="Jaw", mask=["#.#.#.#", "#.#.#.#"], plane="front", thick=0.33)]
    return b


def basking_boxes():
    b = shark(head="none", teeth=False, stocky=0.67)
    b += [Box("Snout", (0, 4.6, -5.7), (0, 4.7, -6.5), (2.33, 1.33, 2.0), "Head"),
          Box("Jaw", (0, 2.75, -2.9), (0, 1.75, -4.6), (4.0, 1.33, 4.0), "Head"),
          Box("Rakers", (0, 2.7, -2.9), (0, 2.6, -3.3), (3.67, 2.0, 0.67), "Head")]
    return b


def megamouth_boxes():
    b = shark(head="none", teeth=False, stocky=1.0, dorsal=DORSAL_BLUNT, tail=TAIL_LOW, pec=PEC_WIDE)
    b += [Box("Snout", (0, 4.3, -5.7), (0, 4.4, -6.1), (4.67, 2.0, 1.0), "Head"),
          Box("Lip", (0, 3.0, -5.7), (0, 3.2, -6.3), (5.0, 0.67, 1.33), "Head"),
          Box("Jaw", (0, 2.75, -2.9), (0, 2.0, -4.9), (5.0, 1.33, 4.33), "Head")]
    return b


# ---------------------------------------------------------------- clips
CHAIN = ["Mid", "TailBase", "Tail"]


def swim(t, amp=1.0, jaw=0.05, snap=0.0, lag=0.75):
    pose = swish(t, CHAIN, 0.42 * amp, lag=lag, grow=0.8)
    pose = add(pose, {
        "Head": (0.03 * amp * s(t, 0.6), 0.10 * amp * s(t, 0.5), 0),
        "Jaw": (-jaw - snap * (0.5 + 0.5 * s(2 * t)), 0, 0),
        "Dorsal": (0, 0, 0.07 * amp * s(t, -0.6)),
        "PecL": (0.10 * amp * s(t, 0.9), 0.06 * s(t), -0.12 + 0.16 * amp * s(t, 0.3)),
        "PecR": (0.10 * amp * s(t, 0.9), 0.06 * s(t), 0.12 + 0.16 * amp * s(t, 0.3)),
        "PelvicL": (0, 0, 0.12 * amp * s(t, -0.9)),
        "PelvicR": (0, 0, 0.12 * amp * s(t, -0.9)),
        "Dorsal2": (0, 0, 0.12 * amp * s(t, -1.2)),
    })
    return pose, (0.10 * amp * s(t, 2.2), 0.16 * amp * s(2 * t, 1.0), 0, 0.025 * amp * s(2 * t, 0.3), 0.09 * amp * s(t, 3.6), 0.06 * amp * s(t, 0.4))


def chase(t):
    pose, root = swim(t, 1.45, 0.16, 0.34, 0.95)
    pose = add(pose, {"Head": (0.10, 0, 0), "PecL": (0, -0.35, 0.18), "PecR": (0, 0.35, -0.18)})  # fins swept back
    return pose, root[:3] + (root[3] - 0.05,) + root[4:]


def idle(t):
    pose, root = swim(t, 0.4, 0.08)
    pose = add(pose, {"Head": (0.05 * s(t, 1.0), 0.16 * s(t), 0), "Jaw": (-0.05 - 0.05 * s(t, 1.0), 0, 0)})
    return pose, root


def sleep(t):
    b = s(t)
    pose = {
        "Head": (-0.10 + 0.02 * b, 0.10, 0), "Jaw": (-0.03 - 0.03 * b, 0, 0),
        "Mid": (0, 0.16, 0), "TailBase": (0.05, 0.24, 0), "Tail": (0, 0.30 + 0.05 * s(t, -1), 0),
        "PecL": (0, 0.12, 0.30 + 0.03 * b), "PecR": (0, -0.12, -0.30 - 0.03 * b),
        "PelvicL": (0, 0, 0.3), "PelvicR": (0, 0, -0.3), "Dorsal": (0, 0, 0.10),
    }
    return pose, (0, -0.75 + 0.07 * b, 0, -0.03, 0, 0.10)


def wake(t):
    a, z = sleep(0), idle(0)
    jolt = ({"Head": (0.30, 0, 0), "Jaw": (-0.15, 0, 0), "Mid": (0, -0.2, 0), "TailBase": (0, -0.3, 0), "Tail": (0, -0.5, 0),
             "PecL": (0, 0, -0.55), "PecR": (0, 0, 0.55)}, (0, 0.9, 0.5, 0.20, 0, 0))
    roar = ({"Head": (0.36, 0, 0), "Jaw": (-0.95, 0, 0), "PecL": (0, 0.25, -0.65), "PecR": (0, -0.25, 0.65)}, (0, 0.5, -0.7, 0.10, 0, 0))
    pose, root = keys(t, (0, a), (0.18, jolt, ease_out), (0.34, blend(jolt, z, 0.6)), (0.5, roar, back_out), (0.78, roar), (1, z))
    if 0.45 < t < 0.95:  # the roar shakes the whole body
        k = math.sin((t - 0.45) / 0.5 * math.pi)
        w = math.sin((t - 0.45) * TAU * 7)
        pose = add(pose, {"Head": (0, 0.16 * k * w, 0), "Mid": (0, -0.14 * k * w, 0), "TailBase": (0, -0.22 * k * w, 0), "Tail": (0, -0.35 * k * w, 0)})
    return pose, root


def attack(t):
    rest = swim(0, 0.6)
    coil = ({"Head": (0.42, 0, 0), "Jaw": (-1.05, 0, 0), "Mid": (0, 0.28, 0), "TailBase": (0, 0.42, 0), "Tail": (0, 0.6, 0),
             "PecL": (0, 0.3, -0.5), "PecR": (0, -0.3, 0.5)}, (0, 0.4, 1.8, 0.12, 0, 0))
    lunge = ({"Head": (0.18, 0, 0), "Jaw": (-0.95, 0, 0), "Mid": (0, -0.2, 0), "TailBase": (0, -0.35, 0), "Tail": (0, -0.55, 0),
              "PecL": (0, -0.5, 0.2), "PecR": (0, 0.5, -0.2)}, (0, 0.1, -2.6, -0.05, 0, 0))
    bite = ({"Head": (-0.16, 0, 0), "Jaw": (0.06, 0, 0), "PecL": (0, -0.4, 0.1), "PecR": (0, 0.4, -0.1)}, (0, 0, -3.2, -0.10, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, coil, ease_out), (0.45, lunge, ease_in), (0.5, bite, ease_in), (0.8, bite), (1, rest))
    if 0.5 < t < 0.85:  # shakes what it caught
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 6)
        pose = add(pose, {"Head": (0, 0.42 * k * w, 0.15 * k * w), "Mid": (0, -0.25 * k * w, 0), "TailBase": (0, -0.3 * k * w, 0), "Tail": (0, -0.4 * k * w, 0)})
    return pose, root


CLIPS = ClipSet("SharkSwimClips", [
    ("Swim", "cycle", 1.5, swim), ("Chase", "cycle", 0.6, chase), ("Idle", "cycle", 3.0, idle),
    ("Sleep", "cycle", 4.0, sleep), ("Attack", "once", 1.0, attack), ("Wake", "once", 1.4, wake),
], {"Attack": 0.5})

RED = dict(white=(255, 66, 48), pupil=(40, 6, 10), shine=(255, 214, 170))
DARK = dict(white=(24, 26, 34), pupil=(8, 8, 12), shine=(255, 255, 255))


def eye(i=2, j=2, w=3, h=2, **k):
    return Eye("Head", i, j, w, h, **k)


MOBS = [
    Mob("Great White Shark", "GreatWhite", shark(), GREAT, paint, CLIPS, 19, [eye(**DARK)]),
    Mob("Megalodon", "Megalodon2", shark(stocky=0.67), MEGA, paint, CLIPS, 30, [eye(**RED)]),
    Mob("Bull Shark", "BullShark", shark("blunt", 0.67, DORSAL_BLUNT), BULL, paint, CLIPS, 17, [eye(**DARK)]),
    Mob("Tiger Shark", "TigerShark", shark("blunt"), TIGER, paint, CLIPS, 18, [eye(white=(244, 226, 110), ring=(62, 68, 50))]),
    Mob("Hammerhead Shark", "Hammerhead", hammer_boxes(), HAMMER, paint, CLIPS, 18, [Eye("Hammer", 1, 1, 3, 2, **DARK)]),
    Mob("Basking Shark", "BaskingShark", basking_boxes(), BASK, paint, CLIPS, 21, [eye(1, 2, 2, 2, **DARK)]),
    Mob("Goblin Shark", "GoblinShark", goblin_boxes(), GOBLIN, paint, CLIPS, 19, [eye(1, 2, 2, 2, white=(250, 240, 200))]),
    Mob("Megamouth Shark", "Megamouth", megamouth_boxes(), MEGAM, paint, CLIPS, 21, [eye(1, 2, 2, 2, **DARK)]),
    Mob("Star Shark", "StarShark", shark(), STAR, paint, CLIPS, 19, [eye(white=(255, 255, 255), pupil=(60, 20, 90), ring=(30, 14, 70))]),
    Mob("Meteor Shark", "MeteorShark", shark("blunt", 0.33), METEOR, paint, CLIPS, 18, [eye(white=(255, 236, 120), pupil=(170, 30, 0), ring=(34, 24, 24))]),
    Mob("Void Megamouth", "VoidMegamouth", megamouth_boxes(), VOIDM, paint, CLIPS, 22, [eye(1, 2, 2, 2, white=(255, 170, 255), pupil=(90, 0, 120))]),
    Mob("Gummy Shark", "GummyShark", shark("blunt", 0.33, DORSAL_BLUNT), GUMMY, paint, CLIPS, 17, [eye(w=3, h=3, white=(255, 255, 255), pupil=(90, 20, 70), ring=(214, 52, 120))]),
    Mob("Glitch Shark", "GlitchShark", hammer_boxes(), GLITCH, paint, CLIPS, 18, [Eye("Hammer", 1, 1, 3, 2, white=(255, 255, 90), pupil=(255, 40, 200), ring=(16, 22, 26))]),
    Mob("Nothing Shark", "NothingShark", goblin_boxes(), NOTHING, paint, CLIPS, 19, [eye(1, 2, 3, 3, white=(10, 10, 16), pupil=(255, 255, 255), shine=None)]),
]
for m in MOBS:
    m.P.setdefault("lid", m.P["back"])

if __name__ == "__main__":
    run("Sharks", MOBS, "mobs_sharks.py")
