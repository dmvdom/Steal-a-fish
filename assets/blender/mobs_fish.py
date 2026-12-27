# The "Fish" guardians as box-mobs (see boxlib.py): ten bony fishes on six body plans.
#   HeavyFishClips  Giant Grouper, Moon Grouper, Fangtooth Fish     big-mouthed gulpers, rowing fins, flaring gills
#   LongFishClips   Giant Catfish, Giant Grenadier                  a wave down a long tail, trailing whiskers
#   HoverFishClips  Barreleye Fish, Deep-Sea Hatchetfish            stiff bodies on fluttering fins that dart
#   BlobfishClips   Blobfish                                        jelly: every flap wobbles after the body
#   StargazerClips  Stargazer Fish                                  buried ambusher that bursts out of the sand
#   PufferClips     Lollipop Puffer                                 waddling candy ball that puffs up its spikes
# Everything below is measured in PIXELS (3 a stud): x right, y up, z back, floor at y = 0.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403


# ================================================================ little toolkit on top of boxlib
def _px(v):
    return tuple(k / PX for k in v)


def _rng(v):
    return (-v / 2, v / 2) if isinstance(v, (int, float)) else v


def solid(name, parent, joint, x, y, z, **kw):
    """a cuboid from its edges: x / y / z = (from, to); a plain number for x = that wide, centred"""
    r = [_rng(v) for v in (x, y, z)]
    at = [(a + b) / 2 for a, b in r]
    return Box(name, _px(joint), _px(at), _px([b - a for a, b in r]), parent, **kw)


def solids(name, parent, joint, x, y, z, **kw):
    """the same, as a left/right pair (give the +X one)"""
    r = [_rng(v) for v in (x, y, z)]
    at = [(a + b) / 2 for a, b in r]
    return _own_side(pair(name, _px(joint), _px(at), size=_px([b - a for a, b in r]), parent=parent, **kw))


def _own_side(p):
    """parent "Eye*" = the box of the same side"""
    for b, q in zip(p, "LR"):
        b.parent = b.parent.replace("*", q)
    return p


def _cut_at(mask, plane, x, y, z):
    w, h = len(mask[0]), len(mask)
    return {"side": (x, y + h / 2, z + w / 2), "top": (x + w / 2, y, z + h / 2), "front": (x + w / 2, y + h / 2, z)}[plane]


def cut(name, parent, joint, mask, x, y, z, plane="side", thick=2.0, **kw):
    """a cut-out: (x, y, z) = its lowest corner, except along the thin axis, where it is the middle"""
    return Box(name, _px(joint), _px(_cut_at(mask, plane, x, y, z)), parent=parent, mask=mask, plane=plane, thick=thick / PX, **kw)


def cuts(name, parent, joint, mask, x, y, z, plane="side", thick=1.5, **kw):
    return _own_side(pair(name, _px(joint), _px(_cut_at(mask, plane, x, y, z)), mask=mask, plane=plane, thick=thick / PX, parent=parent, **kw))


def up(hs, sunk=0):
    """a fin standing on its base: one height for every column, front to back. sunk = extra rows at the
    root, hidden in the body, so a fin that swings up never lifts off it"""
    hs = [q + sunk for q in hs]
    H = max(hs)
    return ["".join("#" if q >= H - j else "." for q in hs) for j in range(H)]


def down(hs, sunk=0):
    return up(hs, sunk)[::-1]


def fan(w, h, base=0.3, notch=3):
    """a rounded tail fan with a frayed rim"""
    rows = []
    for j in range(h):
        v = abs(j - (h - 1) / 2) / ((h - 1) / 2)
        a = round(max(0, v - base) / (1 - base) * w * 0.5)
        b = w - round(v ** 3 * w * 0.35) - (1 if notch and j % notch == 1 and v > 0.12 else 0)
        rows.append("." * a + "#" * (b - a) + "." * (w - b))
    return rows


def fork(w, h, cut_=0.5, base=0.3):
    """a forked tail"""
    rows = []
    for j in range(h):
        v = abs(j - (h - 1) / 2) / ((h - 1) / 2)
        a = round(max(0, v - base) / (1 - base) * w * 0.62)
        b = max(a + 2, round(w * (cut_ + (1 - cut_) * v ** 1.2)))
        rows.append("." * a + "#" * (b - a) + "." * (w - b))
    return rows


def h2(*k):
    return zlib.crc32(repr(k).encode()) % 1000 / 1000


def cloud(a, b, seed, size=4.0):
    """soft blotchy noise 0..1 (for mottling that runs on across the boxes)"""
    a, b = a / size, b / size
    i, j = math.floor(a), math.floor(b)
    u, v = smooth(a - i), smooth(b - j)
    top = h2(i, j, seed) * (1 - u) + h2(i + 1, j, seed) * u
    low = h2(i, j + 1, seed) * (1 - u) + h2(i + 1, j + 1, seed) * u
    return top * (1 - v) + low * v


def painter(boxes, fn):
    """Lets a skin be painted in creature space, so bars, seams and swirls run on from box to box:
    c.at(i, j) -> (x, y, z) in pixels, c.on(i, j) -> inside the cut-out?, c.each(f) colours by position."""
    geo = {b.name: b for b in boxes}

    def paint(c, name, P):
        b = geo[name]
        lo = [(b.at[k] - b.size[k] / 2) * PX for k in range(3)]
        hi = [(b.at[k] + b.size[k] / 2) * PX for k in range(3)]

        def at(i, j):
            if c.side:
                return (lo[0] if c.face == "left" else hi[0], hi[1] - j - 0.5, lo[2] + i + 0.5)
            if c.face in ("top", "bottom"):
                return (lo[0] + i + 0.5, hi[1] if c.face == "top" else lo[1], lo[2] + j + 0.5)
            return (lo[0] + i + 0.5, hi[1] - j - 0.5, lo[2] if c.face == "front" else hi[2])

        def each(f):
            for j in range(c.h):
                for i in range(c.w):
                    v = f(*at(i, j))
                    if v is not None:
                        c.put(i, j, v)
        c.at, c.each = at, each
        c.on = lambda i, j: 0 <= i < c.w and 0 <= j < c.h and (not b.mask or b.mask[j][i] != ".")
        fn(c, name, P)
    return paint


def fin_skin(c, name, web, ray, rim, root="d", every=3, rows=False, tip=None):
    """a fin: webbing, rays, and a rim along the cut-out edge. root = the side that sits on the body
    (d u f b, or s = whichever side faces the body on a top-plane fin)"""
    if root == "s":
        root = "f" if name.endswith("R") else "b"

    def on(i, j):
        if (root == "d" and j >= c.h) or (root == "u" and j < 0) or (root == "f" and i < 0) or (root == "b" and i >= c.w):
            return True
        return c.on(i, j)
    for j in range(c.h):
        for i in range(c.w):
            if not c.on(i, j):
                continue
            k = j if rows else i
            col = ray if k % every == 0 else web
            if not (on(i - 1, j) and on(i + 1, j) and on(i, j - 1) and on(i, j + 1)):
                col = rim
            c.put(i, j, col)
    if tip:
        tip(c)


def glint(c, col, *spots):
    for i, j in spots:
        c.put(i, j, col, True)


W = (255, 255, 250)

# eyelids: an eye centred on its own little box counts as a mirrored pair in boxlib, so drop the double
_eye_rects = boxlib.eye_rects


def _single_eyes(mob):
    seen, out = set(), []
    for e in _eye_rects(mob):
        k = (e["box"], e["face"], tuple(round(v, 3) for v in e["at"]))
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


boxlib.eye_rects = _single_eyes

# previews only: draw glass boxes see-through (the GLB is already written by then)
_setup_render = boxlib.setup_render


def _setup_glass():
    for m in MOBS:
        for b in m.boxes:
            o = bpy.data.objects.get(f"{m.template}__{b.name}")
            if o and b.glass:
                mat = o.data.materials[0].copy()
                mat.diffuse_color = (1, 1, 1, 1 - b.glass[3])
                o.data.materials[0] = mat
    return _setup_render()


boxlib.setup_render = _setup_glass
if "side" in ARGS:
    boxlib.VIEW = (-1, 0.12, -0.12)
elif "face" in ARGS:
    boxlib.VIEW = (-0.18, 0.25, -1)
elif "top" in ARGS:
    boxlib.VIEW = (-0.35, 1, -0.6)


# ================================================================ motion helpers
def lr(name, x=0.0, y=0.0, z=0.0):
    """mirrored pose for a pair (given for the +X one)"""
    return {name + "R": (x, y, z), name + "L": (x, -y, -z)}


def pulse(t, n=1, ph=0.0, p=2.0):
    """n soft bumps a loop, 0..1, sharper with p"""
    return (0.5 + 0.5 * math.sin(TAU * n * t + ph)) ** p


def ring(t, t0, turns, fade):
    """a wobble that starts at t0 and dies away"""
    return 0.0 if t < t0 else math.sin((t - t0) * TAU * turns) * math.exp(-(t - t0) / fade)


def hump(t, a, b):
    return math.sin((t - a) / (b - a) * math.pi) if a < t < b else 0.0


def shift(r, *d):
    return tuple(a + b for a, b in zip(r, d))


# ================================================================ 1. HEAVY FISH: groupers and the fangtooth
def heavy(head=(14, 15), dorsal=None, dorsal2=None, tail=None, pec=None):
    """the grouper skeleton: a deep trunk, an underslung pout, gill plates that flare"""
    b = [
        solid("Body", None, (0, 14, 0), 15, (4, 25), (-8, 9)),
        solid("Hump", "Body", (0, 24, 0), 9, (24, 27), (-7, 7)),
        solid("Head", "Body", (0, 13, -7), 14, (8, 23), (-19, -6)),
        solid("Snout", "Head", (0, 15, -18), 11, (11, 19), (-22, -18)),
        solid("LipTop", "Head", (0, 12, -19), 15, (9, 13), (-24, -17.5)),
        solid("Jaw", "Head", (0, 9, -8), 13, (3.6, 10), (-23.6, -7)),
        solid("LipLow", "Jaw", (0, 8, -22), 16, (6, 10.4), (-26, -20)),
        solid("Mid", "Body", (0, 14, 8), 11, (7, 23), (8, 18)),
        solid("TailBase", "Mid", (0, 15, 17), 6, (10, 20), (17, 23)),
        cut("Tail", "TailBase", (0, 15, 22), tail or fan(11, 19, 0.35), 0, 5.5, 21.5),
        cut("Dorsal", "Hump", (0, 26, -7), dorsal or SPINY, 0, 23.5 - 1, -7.5, thick=2),
        cut("Dorsal2", "Mid", (0, 22, 9), dorsal2 or up([3, 6, 7, 8, 8, 7, 7, 5, 3], 1), 0, 21, 8.6, thick=2),
        cut("Anal", "Mid", (0, 8, 10), down([2, 4, 6, 6, 5, 4, 2], 1), 0, 2, 9.7, thick=2),
    ]
    b += cuts("Gill", "Head", (7, 14, -9), GILL, 7.8, 8.4, -9.5, thick=2)
    b += cuts("Pec", "Body", (7.5, 11, 0.5), pec or PADDLE, 8, 5, 0, thick=1.4)
    b += cuts("Pelvic", "Body", (4.5, 5, -4), down([5, 5, 4, 3, 2, 1]), 4.5, 0.4, -5, thick=1.4)
    b += solids("Brow", "Head", (7.2, 21, -10), (6, 8.4), (20, 22), (-18, -9.5))
    return b


SPINY = up([3, 8, 5, 4, 9, 6, 5, 10, 7, 6, 9, 6, 5, 7, 4, 3], 3)
GILL = [
    "...####.",
    ".######.",
    "#######.",
    "########",
    "########",
    "########",
    "########",
    "########",
    "#######.",
    "#######.",
    ".#####..",
    "..###...",
]
PADDLE = [
    "....#####..",
    "..########.",
    ".##########",
    "###########",
    "###########",
    "##########.",
    "###########",
    ".##########",
    "..########.",
    "....#####..",
]


def gill_rows(c, name, z1, P):
    """red gills on the shoulder: hidden under the gill plate until it flares"""
    if name == "Body" and c.side:
        c.each(lambda x, y, z: (P["mouth"] if math.floor(z) % 2 else P["tongue"]) if z < z1 and 10 < y < 18 else None)


def grouper_skin(c, name, P):
    top, back, belly, bar, lip, mouth = (P[k] for k in ("top", "back", "belly", "bar", "lip", "mouth"))
    if name in ("Dorsal", "Dorsal2"):
        return fin_skin(c, name, P["web"], P["ray"], back, every=3)
    if name == "Anal":
        return fin_skin(c, name, P["web"], P["ray"], back, root="u")
    if name == "Tail":
        return fin_skin(c, name, P["web"], P["ray"], back, root="f", rows=True)
    if name[:3] == "Pec":
        return fin_skin(c, name, P["web"], P["ray"], back, root="f", rows=True)
    if name[:6] == "Pelvic":
        return fin_skin(c, name, P["web"], P["ray"], back, root="u", every=2)
    if name[:3] == "Lip":
        c.fill(lip)
        if c.face in ("front", "left", "right"):
            c.row(0, mix(lip, W, 0.35))
            c.row(-1, mul(lip, 0.78))
        if name == "LipLow" and c.face == "top" or name == "LipTop" and c.face == "bottom":
            c.each(lambda x, y, z: mouth if abs(x) < 6 and z > -23.5 else None)
        if c.face == "front":  # fat, wrinkled lips
            for i in range(2, c.w - 1, 5):
                c.put(i, -2 if name == "LipTop" else 1, mul(lip, 0.84))
        return
    if name[:4] == "Brow":
        return c.fill(back)

    def skin(x, y, z):
        k = z + 1.4 * math.sin(y * 0.55) + 1.2 * math.sin(x * 0.5)
        seam = 9.5 + 1.2 * math.sin(z * 0.8) - max(0, -z - 8) * 0.12
        if y < seam:
            return mix(belly, top, 0.25) if y > seam - 1.2 else belly
        if name in ("Head", "Snout", "Jaw"):  # freckled face
            if (math.floor(x if not c.side else z) * 7 + math.floor(y if c.face != "top" else z) * 13) % 17 == 0:
                return bar
            return back if y > 22 and abs(x) < 3 else top
        q = (k + 9) % 8.5
        if q < 3.6 and y > 11:
            return mix(bar, back, 0.35) if q < 0.8 or q > 2.8 else bar
        return back if c.face == "top" and abs(x) < 2 else top
    c.each(skin)
    if name == "Jaw" and c.face == "top":
        c.fill(mouth)
        c.rect(c.w // 2 - 2, 4, 5, c.h - 6, P["tongue"])
    if name == "Head" and c.face == "bottom":
        c.fill(mouth)
    if name[:4] == "Gill":
        c.each(lambda x, y, z: None)
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not c.on(i + 1, j):
                    c.put(i, j, P["gill"])
        c.put(3, 4, bar)
        c.put(4, 7, bar)
        c.put(2, 7, bar)
    if name == "Snout" and c.face == "front":
        glint(c, back, (2, 3), (-3, 3))
    gill_rows(c, name, -3, P)


GROUPER = dict(top=(176, 126, 70), back=(108, 70, 40), belly=(244, 222, 174), bar=(118, 76, 44), lip=(226, 150, 118), mouth=(142, 34, 44),
               tongue=(226, 110, 116), web=(142, 94, 54), ray=(214, 164, 92), gill=(92, 58, 34), lid=(140, 96, 54))


# ---- Moon Grouper: a swimming moon: craters you can see from the side, a crescent for a fin
CRESCENT = [
    "......######....",
    "....######......",
    "...#####........",
    "..####..........",
    ".#####..........",
    ".####...........",
    "#####...........",
    "#####...........",
    "#####...........",
    "#####..........#",
    "######........##",
    ".######......##.",
    ".##############.",
    "..############..",
    "....#########...",
    "......#####.....",
    "......#####.....",
    ".....#######....",
    ".....#######....",
]
MOONTAIL = [
    ".......####",
    ".....#####.",
    "....#####..",
    "...#####...",
    "..#####....",
    "..#####....",
    ".#####.....",
    ".#####.....",
    "######.....",
    "######.....",
    ".#####.....",
    ".#####.....",
    "..#####....",
    "..#####....",
    "...#####...",
    "....#####..",
    ".....#####.",
    ".......####",
]
CRATER = [
    "..#####..",
    ".##...##.",
    "##.....##",
    "#.......#",
    "#.......#",
    "#.......#",
    "##.....##",
    ".##...##.",
    "..#####..",
]
CRATER_S = [".####.", "##..##", "#....#", "#....#", "##..##", ".####."]


def moon_boxes():
    b = heavy(dorsal=CRESCENT, dorsal2=up([2, 3, 4, 4, 3, 3, 2, 2, 1], 1), tail=MOONTAIL)
    d = next(q for q in b if q.name == "Dorsal")
    d.glow, d.light = (255, 240, 176), 18
    d.at = (d.at[0], d.at[1] + 0.6 / PX, d.at[2])
    d.offset = tuple(d.at[k] - d.joint[k] for k in range(3))
    b += cuts("CraterA", "Body", (7.4, 23.5, 3), CRATER, 8, 15.6, -1.4, thick=1.8)
    b += cuts("CraterB", "Mid", (5.4, 20.6, 13), CRATER_S, 5.9, 15, 11, thick=1.6)
    b += [cut("CraterC", "Head", (0, 22.8, -17), CRATER, -4.5, 23.4, -17.6, plane="top", thick=1.8)]
    return b


def moon_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name[:6] == "Crater":  # a raised rim, lit from above
        c.fill(P["rim"])
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and (c.face == "top" or j < c.h * 0.4):
                    c.put(i, j, P["rim2"])
        return
    if name in ("Dorsal2", "Anal", "Tail") or name[:3] in ("Pec", "Pel") or name[:3] == "Lip" or name[:4] == "Brow":
        return grouper_skin(c, name, P)
    if name == "Jaw" and c.face == "top" or name == "Head" and c.face == "bottom":
        return grouper_skin(c, name, P)

    def moon(x, y, z):  # bright highlands, dark flat seas with a crisp shore
        k = cloud(z, y if c.side or c.face in ("front", "back") else x + 40, 8, 6.5)
        if y < 9 + 1.2 * math.sin(z * 0.8) or c.face == "bottom":
            return belly
        return P["sea"] if k > 0.63 else mix(top, P["sea"], 0.45) if k > 0.56 else top
    c.each(moon)
    holes = {"Body": (20.1, 3.1, 4), "Mid": (18, 14, 2.4), "Head": (0, -13, 4)}
    if name in holes and (c.side if name != "Head" else c.face == "top"):  # the crater floors
        v0, z0, rad = holes[name]
        c.each(lambda x, y, z: P["pit"] if ((y if c.side else x) - v0) ** 2 + (z - z0) ** 2 < rad ** 2 else None)
        c.each(lambda x, y, z: P["pit2"] if ((y if c.side else x) - v0 + 1.2) ** 2 + (z - z0) ** 2 < (rad * 0.62) ** 2 else None)
    pocks = {"Head": ((12, -9), (10, -13)), "Mid": ((11, 10), (12, 16)), "Body": ((20, -5), (11, 3)), "Snout": ()}.get(name, ())
    if c.side:  # small pocks: a dark dip with a bright lower lip
        for y0, z0 in pocks:
            c.each(lambda x, y, z: P["pit"] if y0 < y < y0 + 2 and z0 < z < z0 + 2 else P["rim2"] if y0 - 1 < y < y0 and z0 < z < z0 + 2 else None)
    if name[:4] == "Gill":
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not c.on(i + 1, j):
                    c.put(i, j, P["gill"])
    gill_rows(c, name, -3, P)


MOON = dict(top=(206, 211, 228), back=(104, 112, 146), belly=(246, 248, 255), bar=(150, 156, 180), lip=(255, 222, 150), mouth=(62, 48, 104),
            tongue=(150, 122, 206), web=(120, 128, 166), ray=(228, 234, 255), gill=(84, 90, 126), sea=(140, 148, 182), rim=(188, 194, 216),
            rim2=(255, 255, 255), pit=(92, 100, 138), pit2=(116, 124, 160), lid=(150, 158, 184))

# ---- Fangtooth: mostly head, all fangs
FANGS = [  # rises from the lower jaw, in front of the face
    ".#............#.",
    ".#............#.",
    "###..........###",
    "###..........###",
    "###..........###",
    "###..#....#..###",
    "###..#....#..###",
    "###.###..###.###",
    "###.###..###.###",
    "###.###..###.###",
]
SIDEFANGS = [  # hangs from the upper jaw, outside the lower one
    "###.###.##.##",
    "###.###.##.#.",
    "###.###.#..#.",
    "###..#..#....",
    ".#...#.......",
    ".#...........",
]


def fang_boxes():
    b = [
        solid("Body", None, (0, 14, 0), 14, (6, 23), (-6, 6)),
        solid("Head", "Body", (0, 14, -5), 17, (8, 25), (-19, -4)),
        solid("Crest", "Head", (0, 24, -8), 11, (24, 27.5), (-16, -3)),
        solid("Ridge", "Head", (0, 26, -8), 4, (26.5, 29), (-14, -1)),
        solid("Snout", "Head", (0, 14, -18), 13, (10, 18), (-20.4, -18)),
        solid("Jaw", "Head", (0, 9, -6), 15.4, (4, 10), (-21, -5)),
        cut("FangLow", "Jaw", (0, 9, -21), FANGS, -8, 7, -21.4, plane="front", thick=1.8),
        solid("Mid", "Body", (0, 14, 5), 10, (8.5, 20.5), (5, 12)),
        solid("TailBase", "Mid", (0, 14, 11), 5, (11, 18), (11, 16)),
        cut("Tail", "TailBase", (0, 14.5, 15), fork(9, 15, 0.55), 0, 7, 14.5),
        cut("Dorsal", "Body", (0, 22.5, -3), up([4, 7, 8, 8, 7, 6, 5, 4, 3], 2), 0, 20, -3.4, thick=1.6),
        cut("Anal", "Mid", (0, 9, 6), down([2, 4, 5, 4, 3], 1), 0, 4.5, 6, thick=1.6),
    ]
    b += cuts("FangSide", "Head", (8.4, 9, -13), SIDEFANGS, 8.7, 4, -19.3, thick=1.6)
    b += cuts("Gill", "Head", (8.4, 14, -7), [r[:7] for r in GILL], 8.9, 10, -7.4, thick=2)
    b += cuts("Pec", "Body", (7, 11, -0.5), [r[:9] for r in PADDLE[1:9]], 7.5, 7, -1, thick=1.4)
    b += cuts("Pelvic", "Body", (4.5, 7, 0), down([4, 4, 3, 2]), 4.5, 3.2, 0, thick=1.4)
    b += solids("Brow", "Head", (8.6, 22.4, -8), (7, 10), (20.8, 23.4), (-18, -7.5))
    return b


def scutes(u, v, seed, size=6.6):
    """irregular bone plates: (distance to the nearest seam, plate number)"""
    i, j = math.floor(u / size), math.floor(v / size)
    best = []
    for a in range(i - 1, i + 2):
        for b in range(j - 1, j + 2):
            pu, pv = (a + 0.2 + 0.6 * h2(a, b, seed)) * size, (b + 0.2 + 0.6 * h2(b, a, seed + 1)) * size
            best.append((math.hypot(u - pu, v - pv), h2(a, b, seed + 2)))
    best.sort()
    return best[1][0] - best[0][0], best[0][1]


def fang_skin(c, name, P):
    top, back, belly, ridge = P["top"], P["back"], P["belly"], P["ridge"]
    if name[:4] == "Fang":
        c.fill(P["tooth"])
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, P["tooth"], True)
                if c.on(i, j) and not c.on(i + 1, j) and c.on(i - 1, j):
                    c.put(i, j, P["tooth2"], True)
        return
    if name == "Tail":
        return fin_skin(c, name, P["web"], P["ray"], back, root="f", rows=True, every=2)
    if name in ("Dorsal",):
        return fin_skin(c, name, P["web"], P["ray"], back, every=2)
    if name == "Anal" or name[:6] == "Pelvic":
        return fin_skin(c, name, P["web"], P["ray"], back, root="u", every=2)
    if name[:3] == "Pec":
        return fin_skin(c, name, P["web"], P["ray"], back, root="f", rows=True, every=2)
    if name in ("Crest", "Ridge") or name[:4] == "Brow":
        c.fill(ridge if name != "Crest" else mix(top, ridge, 0.5))
        if name == "Crest":
            c.stripes(back, 4, 1, start=2, vertical=c.side or c.face not in ("top", "bottom"))
        else:
            c.row(-1, mul(ridge, 0.7))
        return
    if name in ("Head", "Snout", "Jaw") or name[:4] == "Gill":  # bone plates: dark cells in a pale net
        def plate(x, y, z):
            seam, n = scutes(z if c.face not in ("front", "back") else x, y if c.face not in ("top", "bottom") else x + 60, 7)
            return mix(top, ridge, 0.75) if seam < 0.8 else mix(top, ridge, 0.16) if n > 0.72 else mix(top, back, 0.65) if n < 0.3 else top
        c.each(plate)
    else:  # scales
        def scale_(x, y, z):
            u, v = math.floor(z if c.face not in ("front", "back") else x), math.floor(y if c.face not in ("top", "bottom") else x)
            if y < 9:
                return belly if (u + v) % 3 else mix(belly, top, 0.3)
            return mix(top, ridge, 0.32) if (u + 2 * (v // 2 % 2)) % 4 == 0 and v % 2 == 0 else (back if v % 4 == 1 and u % 4 == 2 else top)
        c.each(scale_)
    if name == "Jaw":
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 4, 5, c.h - 5, P["tongue"])
        elif c.side:
            for i in range(0, c.w - 3):
                c.put(i, 0, P["mouth"])
                if i % 3 == 1:
                    c.rect(i, 0, 1, 2, P["tooth"], True)
    if name == "Head" and c.face == "bottom":
        c.fill(P["mouth"])
    if name == "Snout" and c.face == "front":
        c.rect(3, 2, 2, 1, (24, 12, 20))
        c.rect(c.w - 5, 2, 2, 1, (24, 12, 20))
        c.row(-1, P["mouth"])
    if name[:4] == "Gill":
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not c.on(i + 1, j):
                    c.put(i, j, P["mouth"])
    gill_rows(c, name, -2, P)


FANG = dict(top=(86, 56, 74), back=(48, 28, 44), belly=(128, 92, 104), ridge=(182, 140, 146), web=(74, 46, 66), ray=(158, 112, 128), mouth=(176, 30, 56),
            tongue=(238, 104, 120), tooth=W, tooth2=(222, 214, 190), lid=(70, 44, 60))

HEAVY = ["Mid", "TailBase", "Tail"]


def heavy_swim(t, amp=1.0, jaw=0.08, lag=0.8):
    br = pulse(t, 2, -1.2, 1)  # two breaths a loop: the jaw drops, then the gills open
    br2 = pulse(t, 2, -2.4, 1)
    p = swish(t, HEAVY, 0.44 * amp, lag=lag, grow=0.9)
    p = add(p, {
        "Head": (0.03 * s(2 * t, 0.4), 0.09 * amp * s(t, 0.6), 0.03 * amp * s(t)),
        "Jaw": (-0.03 - jaw * br, 0, 0),
        "Dorsal": (0.09 + 0.05 * s(t, 0.5), 0, 0.06 * amp * s(t, -0.6)),
        "Dorsal2": (0, 0.10 * amp * s(t, -1.1), 0.08 * amp * s(t, -1.0)),
        "Anal": (0, 0.10 * amp * s(t, -1.1), -0.08 * amp * s(t, -1.0)),
        # the paddles row one after the other, twisting as they pull
        "PecR": (0.32 * s(t, -1.0), 0.78 + 0.40 * s(t), 0),
        "PecL": (0.32 * s(t, 2.14), -0.78 - 0.40 * s(t, math.pi), 0),
        "PelvicR": (0.14 * s(t, -0.7), 0, 0.22 + 0.10 * s(t, -1)),
        "PelvicL": (0.14 * s(t, -0.7), 0, -0.22 + 0.10 * s(t, -1)),
    }, lr("Gill", y=0.05 + 0.18 * br2), lr("Brow", x=-0.05))
    return p, (0.12 * amp * s(t, 2.2), 0.16 * amp * s(2 * t, 1.0), 0, 0.03 * amp * s(2 * t, 0.2), 0.10 * amp * s(t, 3.6), 0.06 * amp * s(t, 0.4))


def heavy_chase(t):
    p, r = heavy_swim(t, 1.5, 0.0, 1.0)
    gulp = pulse(t, 2, 0.4, 2)  # snapping mouthfuls as it comes
    after = pulse(t, 2, -0.9, 2)
    p = add(p, {
        "Head": (0.06 + 0.20 * gulp, 0.08 * s(t, 2.4), 0), "Jaw": (-0.10 - 0.62 * gulp, 0, 0),
        "Dorsal": (-0.18, 0, 0), "Dorsal2": (-0.10, 0, 0),
    }, lr("Gill", y=0.10 + 0.45 * after), lr("Pec", y=-0.30), lr("Brow", x=-0.20), lr("Pelvic", x=-0.5))
    return p, shift(r, 0, 0.10 * gulp, -0.45 * gulp, 0.07 * gulp - 0.04, 0, 0.06 * s(t, 1.0))


def heavy_idle(t):
    p, r = heavy_swim(t, 0.4, 0.14)
    p = add(p, {"Head": (0.05 * s(t, 1.0), 0.17 * s(t), 0), "Dorsal": (-0.10 * pulse(t, 1, 2.0, 3), 0, 0)},
            lr("Pec", x=0.10 * s(2 * t), y=0.18 * s(2 * t, 0.8)), lr("Brow", x=0.14 * s(t, 2.0)))
    return p, r


def heavy_sleep(t):
    b, b2 = pulse(t, 1, 0, 1), pulse(t, 1, -1.0, 1)
    p = {"Head": (-0.09 + 0.03 * b, 0.08, 0), "Jaw": (-0.02 - 0.10 * b, 0, 0), "Mid": (0, 0.16, 0), "TailBase": (0.02, 0.24, 0),
         "Tail": (0, 0.30 + 0.05 * s(t, -1.4), 0), "Dorsal": (0.26 - 0.03 * b, 0, 0.03), "Dorsal2": (0.18, 0, 0), "Anal": (-0.55, 0, 0)}
    p = add(p, lr("Gill", y=0.04 + 0.20 * b2), lr("Pec", x=0.45, y=0.42 + 0.05 * b2), lr("Pelvic", x=-0.6, z=1.0), lr("Brow", x=0.10))
    return p, (0, -1.25 + 0.06 * b, 0, -0.02, 0, 0.09)


def heavy_wake(t):
    a, z = heavy_sleep(0), heavy_idle(0)
    jolt = (add({"Head": (0.34, 0, 0), "Jaw": (-0.20, 0, 0), "Mid": (0, -0.24, 0), "TailBase": (0, -0.34, 0), "Tail": (0, -0.50, 0), "Dorsal": (-0.12, 0, 0)},
                lr("Pec", y=1.35), lr("Gill", y=0.2), lr("Brow", x=0.35), lr("Pelvic", z=0.7)), (0, 1.1, 0.7, 0.24, 0, 0))
    gulp = (add({"Head": (-0.10, 0, 0), "Jaw": (0.0, 0, 0), "Dorsal": (0.1, 0, 0)}, lr("Pec", y=0.5), lr("Brow", x=-0.2)), (0, 0.1, 0.9, -0.12, 0, 0))
    roar = (add({"Head": (0.34, 0, 0), "Jaw": (-0.92, 0, 0), "Dorsal": (-0.24, 0, 0), "Dorsal2": (-0.2, 0, 0), "Anal": (0.2, 0, 0)},
                lr("Gill", y=0.95), lr("Pec", x=-0.35, y=1.30), lr("Brow", x=-0.24), lr("Pelvic", z=0.6)), (0, 0.6, -0.8, 0.12, 0, 0))
    p, r = keys(t, (0, a), (0.14, jolt, ease_out), (0.36, gulp), (0.50, roar, back_out), (0.80, roar), (1, z))
    k, w = hump(t, 0.45, 0.92), math.sin((t - 0.45) * TAU * 8)
    p = add(p, {"Head": (0, 0.15 * k * w, 0.05 * k * w), "Jaw": (0.08 * k * w, 0, 0), "Mid": (0, -0.14 * k * w, 0), "TailBase": (0, -0.2 * k * w, 0),
                "Tail": (0, -0.34 * k * w, 0), "Dorsal": (0, 0, 0.08 * k * w)}, lr("Gill", y=0.16 * k * w))
    return p, r


def heavy_attack(t):
    rest = heavy_swim(0, 0.6)
    coil = (add({"Head": (0.30, 0, 0), "Jaw": (-0.25, 0, 0), "Mid": (0, 0.30, 0), "TailBase": (0, 0.42, 0), "Tail": (0, 0.60, 0), "Dorsal": (-0.2, 0, 0)},
                lr("Gill", y=0.1), lr("Pec", x=-0.3, y=1.35), lr("Brow", x=-0.22)), (0, 0.4, 2.1, 0.14, 0, 0))
    gape = (add({"Head": (0.44, 0, 0), "Jaw": (-1.10, 0, 0), "Mid": (0, -0.22, 0), "TailBase": (0, -0.36, 0), "Tail": (0, -0.55, 0), "Dorsal": (-0.2, 0, 0)},
                lr("Gill", y=0.35), lr("Pec", y=0.25), lr("Brow", x=-0.22)), (0, 0.2, -2.2, 0.02, 0, 0))
    snap = (add({"Head": (-0.14, 0, 0), "Jaw": (0.06, 0, 0), "Dorsal": (-0.1, 0, 0)},
                lr("Gill", y=1.0), lr("Pec", y=0.35), lr("Brow", x=-0.22)), (0, 0, -3.1, -0.10, 0, 0))
    p, r = keys(t, (0, rest), (0.30, coil, ease_out), (0.44, gape, ease_in), (0.50, snap, ease_in), (0.80, snap), (1, rest))
    if t > 0.5:  # gulps it down: jaw and gills pump, the body follows
        w = ring(t, 0.5, 5.5, 0.16)
        p = add(p, {"Head": (0.10 * abs(w), 0.38 * w, 0.14 * w), "Jaw": (-0.30 * abs(ring(t, 0.5, 5, 0.2)), 0, 0), "Mid": (0, -0.24 * w, 0),
                    "TailBase": (0, -0.3 * w, 0), "Tail": (0, -0.42 * w, 0)}, lr("Gill", y=-0.75 * smooth((t - 0.5) / 0.3) * (1 - smooth((t - 0.8) / 0.2))))
    return p, r


HEAVY_CLIPS = ClipSet("HeavyFishClips", [
    ("Swim", "cycle", 1.8, heavy_swim), ("Chase", "cycle", 0.6, heavy_chase), ("Idle", "cycle", 3.0, heavy_idle),
    ("Sleep", "cycle", 4.0, heavy_sleep), ("Attack", "once", 1.0, heavy_attack), ("Wake", "once", 1.4, heavy_wake),
], {"Attack": 0.5}, optional=("Dorsal2",))


# ================================================================ 2. LONG FISH: catfish and grenadier
def catfish_boxes():
    b = [
        solid("Body", None, (0, 11, -4), 16, (4.5, 18), (-12, 3)),
        solid("Head", "Body", (0, 11, -11), 21, (6, 15), (-28, -10)),
        solid("Crown", "Head", (0, 14, -13), 14, (14, 17), (-21, -9)),
        solid("LipTop", "Head", (0, 10, -26), 23, (8.5, 12), (-30, -24)),
        solid("Jaw", "Head", (0, 7.5, -12), 19, (4, 8.6), (-29, -11)),
        solid("Mid", "Body", (0, 11, 2), 11, (6, 17), (2, 13)),
        solid("Rear", "Mid", (0, 11.5, 12), 7, (7, 16), (12, 21)),
        solid("TailBase", "Rear", (0, 12, 20), 4, (9, 15), (20, 25)),
        cut("Tail", "TailBase", (0, 12, 24), fork(10, 17, 0.6, 0.25), 0, 3.5, 24),
        cut("Dorsal", "Body", (0, 17.5, -8), up([12, 12, 11, 10, 9, 8, 7, 5, 3], 1), 0, 16, -8, thick=1.8),
        cut("Adipose", "Rear", (0, 15.5, 13), up([1, 2, 4, 5, 4, 2]), 0, 15, 13, thick=1.6),
        cut("Anal", "Mid", (0, 6.5, 3), down([2, 4, 5, 5, 5, 5, 4, 4, 3, 2]), 0, 1.7, 2.7, thick=1.6),
    ]
    b += cuts("Pec", "Body", (7.6, 6.5, -10), CATPEC, 7, 6.5, -11, plane="top", thick=1.6)
    b += cuts("Pelvic", "Mid", (4.6, 7, 4), ["####..", "######", ".#####", "..###."], 4.4, 7, 4, plane="top", thick=1.3)
    b += solids("Eye", "Head", (10, 14, -19), (7.4, 12), (12, 18), (-24, -18))
    b += solids("Brow", "Eye*", (10, 17.8, -18.4), (7.8, 13), (17.2, 19), (-25, -17.6))
    b += solids("WhiskA", "LipTop", (11.2, 10.4, -28.6), (10.6, 12.3), (9.6, 11.3), (-29.4, -18.6))
    b += solids("WhiskB", "WhiskA*", (11.5, 10.4, -19), (10.8, 12.1), (9.8, 11.1), (-19.6, -8.6))
    b += solids("WhiskC", "WhiskB*", (11.5, 10.4, -9), (11, 12), (10, 11), (-9.4, 2.6))
    b += solids("Chin", "Jaw", (5, 4.5, -26), (4.3, 5.7), (0.2, 5), (-26.8, -25.4))
    return b


CATPEC = [
    "###########....",
    "##############.",
    "###############",
    ".#############.",
    ".############..",
    "..#########....",
    "...######......",
    "....###........",
]


def catfish_skin(c, name, P):
    top, back, belly, band = P["top"], P["back"], P["belly"], P["band"]
    if name in ("Tail", "Dorsal", "Adipose", "Anal") or name[:3] == "Pec" or name[:6] == "Pelvic":
        root = {"Tail": "f", "Anal": "u"}.get(name, "s" if name[:1] == "P" else "d")
        fin_skin(c, name, P["web"], P["ray"], P["rim"], root=root, rows=name == "Tail" or name[:1] == "P")
        if name == "Dorsal":  # the stiff spine in front
            c.col(0, P["spine"])
            c.col(1, mix(P["spine"], P["web"], 0.5))
        if name[:3] == "Pec":
            c.row(0, P["spine"])
        return
    if name[:5] == "Whisk" or name[:4] == "Chin":
        c.fill(P["whisk"])
        if name[:6] == "WhiskC":
            c.each(lambda x, y, z: P["whisk2"] if z > -4 else None)
        if name[:4] == "Chin":
            c.each(lambda x, y, z: P["whisk2"] if y < 2.2 else None)
        return
    if name == "LipTop":
        c.fill(P["lip"])
        if c.face != "bottom":
            c.row(0, mix(P["lip"], W, 0.3))
        if c.face == "front":
            c.rect(6, 1, 1, 1, back)
            c.rect(c.w - 7, 1, 1, 1, back)
        if c.face == "bottom":
            c.each(lambda x, y, z: P["mouth"] if abs(x) < 9 else None)
        return
    if name[:3] == "Eye":
        return c.fill(top if c.face != "top" else back)
    if name[:4] == "Brow":
        return c.fill(back)

    def skin(x, y, z):
        lo = 8.3 + 0.8 * math.sin(z * 0.5)
        hi = lo + 3.2 - max(0, z - 4) * 0.02
        if y < lo - 1 or c.face == "bottom":
            return belly
        if name not in ("Head", "Crown", "Jaw") and y < hi:  # the pale stripe down the side
            return band
        k = cloud(z, y if c.side else x, 11, 3.6)
        if name in ("Head", "Crown") and y < 9.2:
            return mix(belly, top, 0.4)
        return back if k > 0.62 else top
    c.each(skin)
    if name == "Jaw":
        c.each(lambda x, y, z: P["lip"] if z < -25.5 and y > 6 else belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 4, 5, 9, c.h - 6, P["tongue"])
    if name == "Head" and c.face == "bottom":
        c.fill(P["mouth"])
    if name == "Body" and c.side:
        for j in range(4, 10):  # one gill slit
            c.put(1 + (j > 7), j, P["gill"])
    if name == "Head" and c.face == "top":
        c.each(lambda x, y, z: back if abs(x) < 1 else None)


CATFISH = dict(top=(130, 113, 88), back=(82, 67, 54), belly=(244, 234, 206), band=(250, 240, 210), web=(222, 92, 44), ray=(255, 146, 70), rim=(170, 56, 34), spine=(255, 214, 140),
               whisk=(58, 44, 42), whisk2=(255, 214, 140), lip=(214, 150, 126), mouth=(142, 40, 52), tongue=(232, 120, 124), gill=(62, 48, 42), lid=(92, 78, 62))


def grenadier_boxes():
    b = [
        solid("Body", None, (0, 13, -6), 12, (6.5, 22), (-12, 0)),
        solid("Head", "Body", (0, 13, -11), 15, (7, 23.5), (-26, -10)),
        solid("Snout", "Head", (0, 16, -25), 10, (11.5, 19.5), (-30, -25)),
        solid("SnoutTip", "Snout", (0, 15, -29.8), 6, (12.5, 17.5), (-33.5, -29.5)),
        solid("Jaw", "Head", (0, 8.5, -13), 12, (4.6, 9), (-25.5, -12)),
        solid("Mid", "Body", (0, 14, -1), 9, (9, 20.5), (-1, 9)),
        solid("Rear", "Mid", (0, 14.5, 8), 6, (11, 18.5), (8, 17)),
        solid("TailBase", "Rear", (0, 15, 16), 3.4, (12.8, 17.2), (16, 27)),
        cut("Tail", "TailBase", (0, 15, 26.5), RATTAIL, 0, 12.4, 26, thick=1.5),
        cut("Dorsal", "Body", (0, 21.5, -10), up([14, 13, 11, 9, 7, 6, 4, 3], 1), 0, 20, -10.5, thick=1.6),
        cut("Fringe", "Mid", (0, 20, 0), up([2, 3, 3, 4, 3, 4, 3, 3, 2]), 0, 19.8, -0.4, thick=1.2),
        cut("Fringe2", "Rear", (0, 18, 9), up([2, 3, 2, 3, 2, 2, 2, 1]), 0, 17.8, 8.6, thick=1.2),
        cut("Anal", "Mid", (0, 10, 0), down([3, 5, 6, 5, 6, 5, 5, 4, 5]), 0, 4, -0.4, thick=1.4),
        cut("Anal2", "Rear", (0, 12, 9), down([4, 4, 3, 4, 3, 3, 2, 2]), 0, 8, 8.6, thick=1.2),
    ]
    b += cuts("Pec", "Body", (5.8, 12, -9), ["######......", "##########..", "############", "..########..", "....####...."], 5.4, 12, -10, plane="top", thick=1.3)
    b += cuts("Pelvic", "Body", (3.4, 7.2, -6), ["####......", ".#######..", "...#######", "......####"], 3.2, 7.2, -7, plane="top", thick=1.2)
    b += solids("Brow", "Head", (7.6, 21.8, -13), (6.4, 9), (21.6, 23.2), (-24.5, -12.4))
    b += [solid("ChinL", "Jaw", (0, 5, -23), 1.4, (0.4, 5.2), (-23.8, -22.4))]
    return b


RATTAIL = [
    "##..............",
    "######..........",
    "################",
    "#########.......",
    "####............",
]


def grenadier_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name in ("Dorsal", "Fringe", "Fringe2", "Anal", "Anal2") or name[:3] == "Pec" or name[:6] == "Pelvic":
        fin_skin(c, name, P["web"], P["ray"], P["rim"], root="u" if name[:4] == "Anal" else "s" if name[:1] == "P" else "d", every=2, rows=name[:1] == "P")
        if name == "Dorsal":
            c.col(0, P["ray"])
        return
    if name == "Tail":
        c.fill(back)
        return c.rect(9, 0, 7, 5, P["ray"])
    if name[:4] == "Brow":
        return c.fill(back)
    if name[:4] == "Chin":
        c.fill(P["ray"])
        return
    if name in ("Snout", "SnoutTip"):
        c.fill(P["mask"] if name == "SnoutTip" else top)
        if name == "SnoutTip" and c.face == "front":
            c.rect(1, 1, 1, 2, back)
            c.rect(c.w - 2, 1, 1, 2, back)
        if name == "Snout":
            c.each(lambda x, y, z: (P["mask"] if abs(x) < 3.2 else None) if y > 18.5 else P["shine"] if 13 < y < 14.4 else belly if y < 13 else None)
            if c.side:
                c.rect(1, 3, 2, 1, P["mask"])
        return

    def skin(x, y, z):
        u = math.floor(z if c.face not in ("front", "back") else x)
        v = math.floor(y if c.face not in ("top", "bottom") else x)
        if y < 10 - max(0, z) * -0.12 and z < 6:
            return belly if (u + v) % 4 else mix(belly, top, 0.35)
        if name in ("Head", "Jaw"):  # a dark mask over the eyes, pale cheeks
            if c.face == "top":
                return P["mask"] if abs(x) < 3.2 else back if abs(x) < 4.2 or h2(u // 2, v // 2, 6) > 0.8 else top
            if y > 22:
                return back
            if 13 < y < 14.4:  # the bony cheek ridge, running into the snout
                return P["shine"]
            if y < 13:
                return belly if (u + v) % 5 else mix(belly, top, 0.4)
            return top if h2(u // 2, v // 2, 4) > 0.2 else mix(top, back, 0.4)
        # rows of rough scales, each with a lit front edge
        k = (u + 2 * (v // 2 % 2)) % 4
        if v % 2 == 0 and k == 0:
            return P["shine"]
        return back if (v % 2 == 1 and k == 2) or y > 20.5 else top
    c.each(skin)
    if name == "Jaw":
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 4, 4, c.h - 5, P["tongue"])
        elif c.side or c.face == "front":
            for i in range(c.w if not c.side else c.w - 3):
                c.put(i, 0, P["mouth"] if i % 2 else W, i % 2 == 0)
    if name == "Head" and c.face == "bottom":
        c.fill(P["mouth"])
    if name == "Head" and c.side:
        for j in range(8, 15):
            c.put(-2 if j < 12 else -3, j, P["gill"])


GRENADIER = dict(top=(142, 146, 172), back=(84, 84, 116), belly=(222, 224, 240), mask=(74, 62, 104), shine=(196, 206, 232), web=(92, 74, 134), ray=(186, 158, 236), rim=(60, 48, 92),
                 mouth=(120, 34, 66), tongue=(220, 116, 150), gill=(66, 58, 92), lid=(84, 74, 112))

LONG = ["Mid", "Rear", "TailBase", "Tail"]


def whiskers(t, out=0.85, curl=-0.16, wave=1.0, n=1, droop=-0.02):
    """three links that trail one after the other"""
    p = {}
    for i, k in enumerate("ABC"):
        a = wave * (0.10 + 0.09 * i)
        lag = -1.0 * i
        for sd, q in (("R", 1), ("L", -1)):
            ph = lag if q > 0 else lag + 0.9
            p[f"Whisk{k}{sd}"] = ((droop if i == 0 else 0.02) + a * s(n * t, ph), q * ((out if i == 0 else curl) + a * 0.8 * s(n * t, ph + 1.3)), 0)
    return p


def long_swim(t, amp=1.0, jaw=0.06, lag=0.95, whisk=True):
    p = swish(t, LONG, 0.52 * amp, lag=lag, grow=0.75)
    p = add(p, {
        "Head": (0.03 * s(2 * t), 0.15 * amp * s(t, 0.8), 0.03 * amp * s(t, 0.3)),
        "Jaw": (-0.02 - jaw * pulse(t, 2, 0, 1), 0, 0),
        "Dorsal": (0.05, 0, 0.09 * amp * s(t, -0.5)),
        "Anal": (0, 0.05 * s(t, -1), -0.16 * amp * s(t, -1.2)),
        "PecR": (0.12 * s(t, -0.4), -0.10 + 0.10 * s(t, 0.6), 0.02 + 0.18 * amp * s(t, 0.2)),
        "PecL": (0.12 * s(t, -0.4), 0.10 + 0.10 * s(t, 0.6), -0.02 + 0.18 * amp * s(t, 0.2)),
        "PelvicR": (0, 0, 0.14 * amp * s(t, -0.8)), "PelvicL": (0, 0, 0.14 * amp * s(t, -0.8)),
        "ChinR": (-0.35 + 0.14 * s(t, 0.5), 0, 0.10), "ChinL": (-0.35 + 0.14 * s(t, -0.4), 0, -0.10),
    })
    if whisk:
        p = add(p, whiskers(t))
    return p, (0.16 * amp * s(t, 2.5), 0.12 * amp * s(2 * t, 1.0), 0, 0.02 * amp * s(2 * t), 0.13 * amp * s(t, 3.9), 0.07 * amp * s(t, 0.6))


def long_chase(t):
    p, r = long_swim(t, 1.35, 0.0, 1.15, whisk=False)
    snap = pulse(t, 2, 0.6, 3)
    p = add(p, whiskers(t, out=0.42, curl=-0.10, wave=1.4, n=2, droop=-0.20),
            {"Head": (0.05 + 0.20 * snap, 0, 0.10 * s(t, 1.4)), "Jaw": (-0.12 - 0.58 * snap, 0, 0), "Dorsal": (-0.08, 0, 0), "Anal": (0, 0, 0)},
            lr("Pec", y=-0.55, z=0.12), lr("Pelvic", y=-0.4), lr("Chin", x=-0.7), lr("Brow", x=-0.12))
    return p, shift(r, 0, 0.06 * snap, -0.40 * snap, 0.05 * snap - 0.03, 0, 0)


def long_idle(t):
    p, r = long_swim(t, 0.42, 0.10, whisk=False)
    p = add(p, whiskers(t, out=0.95, curl=-0.12, wave=1.5),  # feeling around
            {"Head": (0.05 * s(t, 1.0), 0.17 * s(t), 0)}, lr("Pec", z=0.08 * s(2 * t)), lr("Brow", x=0.05 * s(t, 2.0)))
    return p, r


def long_sleep(t):
    b, b2 = pulse(t, 1, 0, 1), pulse(t, 1, -1.2, 1)
    p = {"Head": (-0.03 + 0.03 * b, 0.20, 0), "Jaw": (-0.02 - 0.07 * b, 0, 0), "Mid": (0, 0.30, 0), "Rear": (0.02, 0.42, 0), "TailBase": (0.03, 0.46, 0),
         "Tail": (0, 0.50 + 0.06 * s(t, -1.5), 0), "Dorsal": (0.20, 0, 0.10 + 0.02 * b), "Anal": (-0.30, 0, 0.5)}
    p = add(p, lr("Pec", y=-0.15, z=-0.12 - 0.05 * b2), lr("Pelvic", z=-0.2), lr("Chin", x=-1.35), lr("Brow", x=0.03),
            whiskers(t, out=0.75, curl=-0.26, wave=0.22, droop=0.10))
    return p, (0, -1.20 + 0.06 * b, 0, 0, 0, 0.03)


def long_wake(t):
    a, z = long_sleep(0), long_idle(0)
    up_ = {}
    for i, k in enumerate("ABC"):
        up_.update(lr("Whisk" + k, x=(-0.55, -0.30, 0.25)[i], y=(1.55, 0.35, -0.25)[i]))
    jolt = (add({"Head": (0.30, 0, 0), "Jaw": (-0.15, 0, 0), "Mid": (0, -0.30, 0), "Rear": (0, -0.38, 0), "TailBase": (0, -0.40, 0), "Tail": (0, -0.5, 0), "Dorsal": (-0.1, 0, 0)},
                lr("Pec", z=0.6), lr("Pelvic", z=0.4), lr("Chin", x=0.4), lr("Brow", x=0.12), scale(up_, 0.8)), (0, 1.1, 0.6, 0.20, 0, 0))
    roar = (add({"Head": (0.36, 0, 0), "Jaw": (-0.88, 0, 0), "Mid": (-0.06, 0, 0), "Rear": (-0.10, 0, 0), "TailBase": (-0.12, 0, 0), "Tail": (-0.10, 0, 0), "Dorsal": (-0.18, 0, 0)},
                lr("Pec", y=0.25, z=0.62), lr("Pelvic", z=0.4), lr("Chin", x=0.7), lr("Brow", x=-0.14), up_), (0, 0.9, -0.7, 0.16, 0, 0))
    p, r = keys(t, (0, a), (0.15, jolt, ease_out), (0.34, blend(jolt, z, 0.7)), (0.52, roar, back_out), (0.80, roar), (1, z))
    k = hump(t, 0.42, 0.95)
    for i, q in enumerate(["Head"] + LONG):  # a shiver runs from the head to the tail tip
        p = add(p, {q: (0, (0.12, -0.12, -0.18, -0.24, -0.32)[i] * k * math.sin((t - 0.42) * TAU * 7 - i * 0.9), 0)})
    w = math.sin((t - 0.42) * TAU * 7)
    p = add(p, lr("WhiskB", x=0.25 * k * w), lr("WhiskC", x=-0.4 * k * w))
    return p, r


def long_attack(t):
    rest = long_swim(0, 0.6)
    back = {}
    for i, k in enumerate("ABC"):
        back.update(lr("Whisk" + k, x=-0.10, y=(0.25, -0.05, -0.05)[i]))
    fore = {}
    for i, k in enumerate("ABC"):
        fore.update(lr("Whisk" + k, x=(-0.35, -0.45, 0.15)[i], y=(1.5, 0.35, 0.2)[i]))
    coil = (add({"Head": (0.24, -0.18, 0), "Jaw": (-0.45, 0, 0), "Mid": (0, 0.55, 0), "Rear": (0, -0.50, 0), "TailBase": (0, -0.55, 0), "Tail": (0, -0.5, 0)},
                lr("Pec", y=0.25, z=0.45), lr("Chin", x=0.3), lr("Brow", x=-0.14), back), (0.4, 0.4, 2.2, 0.12, -0.16, 0.10))
    gape = (add({"Head": (0.38, 0, 0), "Jaw": (-1.0, 0, 0), "Mid": (0, -0.15, 0), "Rear": (0, 0.20, 0), "TailBase": (0, 0.30, 0), "Tail": (0, 0.4, 0)},
                lr("Pec", y=-0.6, z=0.1), lr("Chin", x=-0.9), lr("Brow", x=-0.14), scale(back, 0.6)), (0, 0.2, -2.4, 0.0, 0.04, 0))
    snap = (add({"Head": (-0.12, 0, 0), "Jaw": (0.05, 0, 0)}, lr("Pec", y=-0.45), lr("Chin", x=-0.2), lr("Brow", x=-0.12), fore), (0, 0, -3.3, -0.08, 0, 0))
    p, r = keys(t, (0, rest), (0.32, coil, ease_out), (0.44, gape, ease_in), (0.50, snap, ease_in), (0.78, snap), (1, rest))
    if t > 0.5:  # death roll: twists as it shakes
        w = ring(t, 0.5, 5, 0.18)
        p = add(p, {"Head": (0, 0.30 * w, 0.30 * w), "Mid": (0, -0.26 * w, 0), "Rear": (0, -0.32 * w, 0), "TailBase": (0, -0.34 * w, 0), "Tail": (0, -0.4 * w, 0)},
                lr("WhiskB", x=0.28 * w), lr("WhiskC", x=-0.45 * w))
        r = shift(r, 0, 0, 0, 0, 0, 0.16 * w)
    return p, r


LONG_CLIPS = ClipSet("LongFishClips", [
    ("Swim", "cycle", 1.7, long_swim), ("Chase", "cycle", 0.6, long_chase), ("Idle", "cycle", 3.2, long_idle),
    ("Sleep", "cycle", 4.4, long_sleep), ("Attack", "once", 1.0, long_attack), ("Wake", "once", 1.4, long_wake),
], {"Attack": 0.5}, optional=[f"Whisk{k}{q}" for k in "ABC" for q in "LR"] + ["ChinL", "ChinR", "BrowL", "BrowR"])


# ================================================================ 3. HOVERING FISH: barreleye and hatchetfish
def barreleye_boxes():
    b = [
        solid("Body", None, (0, 11, 0), 12, (5, 18.5), (-6, 7)),
        solid("Head", "Body", (0, 9, -5), 15, (4.4, 12), (-20, -5)),
        solid("Snout", "Head", (0, 8, -19), 11, (5.6, 11.4), (-24, -19)),
        solid("Jaw", "Head", (0, 6, -14), 10, (3, 6.4), (-23.4, -13)),
        solid("Dome", "Head", (0, 11.8, -11), 17, (11.6, 22.4), (-20.6, -3), glass=(176, 236, 255, 0.62)),
        solid("DomeTop", "Dome", (0, 22, -11), 13, (22.3, 24.6), (-18, -6), glass=(206, 246, 255, 0.55)),
        solid("Mid", "Body", (0, 11, 6), 8, (6.5, 16.5), (6, 14)),
        solid("TailBase", "Mid", (0, 11.5, 13), 4, (8.6, 14.4), (13, 18)),
        cut("Tail", "TailBase", (0, 11.5, 17.5), fork(9, 16, 0.5), 0, 3.5, 17),
        cut("Dorsal", "Body", (0, 18, 0), up([3, 6, 7, 7, 6, 5, 3], 1), 0, 16.6, -0.3, thick=1.5),
        cut("Anal", "Mid", (0, 7, 7), down([3, 5, 5, 4, 3, 2], 1), 0, 2.4, 7, thick=1.5),
    ]
    b += solids("Tube", "Head", (4, 12, -11), (1, 7), (11, 19.4), (-14, -8))
    b += cuts("Lens", "Tube*", (4, 17.6, -11), HALO, 0.1, 17.6, -15, plane="top", thick=2, glow=(96, 255, 128))
    next(q for q in b if q.name == "LensL").light = 16
    b += cuts("Pec", "Body", (5.8, 8, -3), WINGPEC, 5.4, 8, -4, plane="top", thick=1.3)
    b += cuts("Pelvic", "Body", (4.8, 5.8, 3), WINGPEC[2:], 4.4, 5.8, 3, plane="top", thick=1.2)
    return b


HALO = [".######."] + ["#......#"] * 6 + [".######."]
WINGPEC = [
    "#####........",
    "##########...",
    "#############",
    "############.",
    "###########..",
    ".#######.....",
    "..####.......",
]


def barreleye_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name in ("Tail", "Dorsal", "Anal") or name[:3] == "Pec" or name[:6] == "Pelvic":
        return fin_skin(c, name, P["web"], P["ray"], P["rim"], root={"Tail": "f", "Anal": "u", "Dorsal": "d"}.get(name, "s"), rows=name == "Tail" or name[:1] == "P")
    if name[:4] == "Tube":  # silver cup below, glowing green above
        def tube(x, y, z):
            return P["green"] if y > 14.8 else P["green2"] if y > 13.6 else P["silver"]
        c.each(tube)
        if c.face not in ("top", "bottom"):
            for j in range(4):
                for i in range(c.w):
                    c.put(i, j, c.get(i, j), True)
        return

    def skin(x, y, z):
        u = math.floor(z if c.face not in ("front", "back") else x)
        v = math.floor(y if c.face not in ("top", "bottom") else x)
        if name in ("Body", "Mid", "TailBase"):  # big scales with lit rims
            k = (u + 2 * (v // 3 % 2)) % 4
            if v % 3 == 0 and k != 0:
                return P["scale"]
            if k == 0 and v % 3 == 1:
                return P["scale"]
            return top if y > 8 else belly
        return top if y > 7 else belly
    c.each(skin)
    if name == "Head" and c.face == "top":  # what you see through the dome
        c.fill(P["flesh"])
        c.each(lambda x, y, z: P["flesh2"] if (math.floor(x) + math.floor(z)) % 5 == 0 or abs(x) < 1 else None)
    if name == "Body" and c.face == "front":
        c.each(lambda x, y, z: mix(top, P["green"], 0.28) if y > 12 else None)
    if name == "Head" and c.side:
        c.row(0, P["rimlight"])
        c.row(1, mix(P["rimlight"], top, 0.6))
    if name == "Snout":
        c.fill(mix(top, P["flesh"], 0.35))
        if c.face == "front":  # nostrils that look like a second, sad pair of eyes
            c.rect(2, 1, 2, 2, (18, 14, 26))
            c.rect(c.w - 4, 1, 2, 2, (18, 14, 26))
        c.row(-1, P["mouth"])
    if name == "Jaw":
        c.fill(mix(top, P["flesh"], 0.25))
        if c.face == "top":
            c.fill(P["mouth"])
    if name == "Head" and c.face == "bottom":
        c.fill(mix(top, back, 0.4))


BARREL = dict(top=(62, 58, 86), back=(36, 32, 54), belly=(96, 86, 116), scale=(108, 104, 146), silver=(196, 208, 224), green=(98, 240, 128), green2=(44, 160, 92), flesh=(236, 178, 190),
              flesh2=(206, 128, 156), rimlight=(150, 232, 220), web=(72, 66, 104), ray=(150, 150, 196), rim=(44, 40, 66), mouth=(150, 60, 84), lid=(46, 130, 84))


def hatchet_boxes():
    b = [
        solid("Body", None, (0, 20, 0), 7, (15, 28), (-8, 6)),
        solid("Head", "Body", (0, 20, -7), 8.6, (14.5, 28.6), (-16, -7)),
        solid("Jaw", "Head", (0, 16, -8), 7.4, (11.5, 19), (-19, -8)),
        cut("Blade", "Body", (0, 17, 0), BLADE, 0, 3, -13, thick=4.4),
        cut("Lights", "Blade", (0, 9, 0), LIGHTS, 0, 3, -13, thick=5.4, glow=(110, 230, 255), light=15),
        solid("Mid", "Body", (0, 21, 5), 4.6, (17.5, 25.5), (5, 11)),
        cut("LightsB", "Mid", (0, 18, 8), ["##.##", "##.##"], 0, 17, 5.6, thick=5.4, glow=(110, 230, 255)),
        solid("TailBase", "Mid", (0, 21.5, 10), 3, (19, 24), (10, 14)),
        cut("Tail", "TailBase", (0, 21.5, 13.5), fork(8, 16, 0.45), 0, 13.5, 13, thick=1.4),
        cut("Dorsal", "Body", (0, 27.5, -5), up([5, 9, 8, 7, 6, 4, 3, 2], 1), 0, 26, -5, thick=1.4),
        cut("Anal", "Mid", (0, 18, 6.8), down([5, 4, 3, 2], 1), 0, 13.4, 6.7, thick=1.2),
    ]
    b += cuts("Pec", "Body", (3.4, 17, -5), ["#######......", "###########..", "#############", "..#########..", "....####....."], 3, 17, -6, plane="top", thick=1.2)
    return b


BLADE = [
    "####################",
    "####################",
    "####################",
    "####################",
    "###################.",
    "##################..",
    "#################...",
    "################....",
    "###############.....",
    ".#############......",
    ".############.......",
    "..##########........",
    "...########.........",
    ".....####...........",
]
LIGHTS = [
    "....................",
    "....................",
    ".................##.",
    ".................##.",
    "....................",
    ".##...........##....",
    ".##...........##....",
    "....................",
    "............##......",
    "..##........##......",
    "..##................",
    "......##.##.........",
    "......##.##.........",
    "....................",
]


def hatchet_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name in ("Tail", "Dorsal", "Anal") or name[:3] == "Pec":
        fin_skin(c, name, P["web"], P["ray"], P["rim"], root={"Tail": "f", "Anal": "u", "Dorsal": "d"}.get(name, "s"), every=2, rows=name == "Tail" or name[:1] == "P")
        if name == "Dorsal":
            c.col(1, P["ray"])
        return

    def skin(x, y, z):  # a mirror: dark blue back, chrome flank with slanting glints, white keel
        if c.face == "top":
            return back
        if y > 25.4:
            return back if y > 26.6 or math.floor(z) % 2 else top
        k = (z * 0.9 + y) % 11
        if y < 8:
            return belly if k > 2 else P["chrome"]
        if k < 1.3:
            return W
        if k < 4:
            return P["chrome"]
        return mix(top, P["chrome"], 0.35) if y < 16 else top
    c.each(skin)
    if name == "Blade":  # plates along the belly
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not (c.on(i, j + 1) and c.on(i - 1, j) and c.on(i + 1, j)) and j > 3:
                    c.put(i, j, P["edge"])
    if name == "Jaw":
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face in ("front", "left", "right"):
            c.each(lambda x, y, z: P["chrome"] if y < 17 else back)
            for i in range(c.w if c.face == "front" else 4):
                c.put(i, 0, W if i % 2 == 0 else P["mouth"], i % 2 == 0)
    if name == "Head" and c.face in ("front", "bottom"):
        c.each(lambda x, y, z: P["mouth"] if y < 20 else back if y > 24 else top)


HATCHET = dict(top=(164, 184, 214), back=(52, 72, 122), belly=(236, 246, 255), chrome=(214, 228, 246), edge=(120, 146, 190), web=(120, 158, 206), ray=(208, 236, 255), rim=(66, 92, 148),
               mouth=(150, 52, 84), lid=(90, 112, 160))

HOVER = ["Mid", "TailBase", "Tail"]


def tubes(x, cross=0.0, l=0.0, r=0.0):
    """the barreleye's telescopes: 0 = straight up, negative = swung to the front"""
    return {"TubeR": (x + r, 0, -cross), "TubeL": (x + l, 0, cross)}


def flutter(t, n, amp, ph=0.0, sweep=0.12):
    """fins beating n times a loop; the hind pair follows the front one"""
    return add(lr("Pec", x=0.20 * amp * s(n * t, ph + 1.4), y=sweep * s(n * t, ph + 0.8), z=0.05 + amp * s(n * t, ph)),
               lr("Pelvic", x=0.12 * amp * s(n * t, ph + 0.2), z=0.02 + 0.6 * amp * s(n * t, ph - 1.2)))


def hover_swim(t, amp=1.0):
    flick = pulse(t, 1, 0.8, 2)  # two quick tail beats, then a glide
    p = {}
    for i, q in enumerate(HOVER):
        p[q] = (0, (0.16, 0.26, 0.42)[i] * amp * (0.35 + 0.65 * flick) * s(2 * t, -0.8 * i), 0)
    p = add(p, flutter(t, 3, 0.34 * amp), tubes(-0.62 + 0.14 * s(t, 1.0), 0, 0.05 * s(t), 0.05 * s(t, 1)), {
        "Head": (0.04 * s(t, 0.6), 0.04 * s(2 * t, 1.0), 0), "Jaw": (-0.04 - 0.06 * pulse(t, 2), 0, 0),
        "Dorsal": (0, 0, 0.10 * amp * s(2 * t, -1)), "Anal": (0, 0, -0.10 * amp * s(2 * t, -1)),
    })
    return p, (0.05 * s(t, 1), 0.22 * amp * s(t, 0.2), -0.22 * amp * s(t, 0.2), 0.05 * amp * s(t, 1.6), 0.05 * amp * s(2 * t, 2.6), 0.05 * amp * s(t, 0.7))


def hover_chase(t):
    dash = pulse(t, 1, 0.6, 1.6)
    p = {}
    for i, q in enumerate(HOVER):
        p[q] = (0, (0.26, 0.40, 0.62)[i] * s(2 * t, -0.9 * i), 0)
    chomp = pulse(t, 2, 1.0, 2)
    p = add(p, flutter(t, 2, 0.42, sweep=0.2), lr("Pec", y=-0.45), lr("Pelvic", y=-0.4), tubes(-1.12 + 0.10 * s(2 * t), 0, 0.10 * s(2 * t, 1), -0.10 * s(2 * t, 1)), {
        "Head": (0.04 + 0.14 * chomp, 0.10 * s(2 * t, 1.2), 0), "Jaw": (-0.12 - 0.50 * chomp, 0, 0),
        "Dorsal": (-0.12, 0, 0.14 * s(2 * t, -1)), "Anal": (0.12, 0, -0.14 * s(2 * t, -1)),
    })
    return p, (0.12 * s(t, 2), 0.16 * s(2 * t, 0.5), -0.75 * dash + 0.3, -0.10 + 0.10 * s(t, 2.0), 0.12 * s(2 * t, 2.6), 0.22 * s(t, 0.4))


def hover_idle(t):
    p, r = hover_swim(t, 0.0)
    for i, q in enumerate(HOVER):
        p[q] = (0, (0.05, 0.08, 0.14)[i] * s(2 * t, -0.8 * i), 0)
    look = s(t)
    p = add(p, flutter(t, 4, 0.22), {"Head": (0.04 * s(t, 1), 0.14 * look, 0)}, tubes(-0.55 - 0.42 * s(t, 2.0), 0, 0.22 * look, -0.22 * look))
    return p, (0, 0.16 * s(2 * t), 0, 0.03 * s(t), 0.05 * look, 0.04 * s(t, 1))


def hover_sleep(t):
    b = pulse(t, 1, 0, 1)
    p = add({"Head": (-0.04 + 0.03 * b, 0.06, 0), "Jaw": (-0.03 - 0.08 * b, 0, 0), "Mid": (0, 0.14, 0), "TailBase": (0, 0.20, 0), "Tail": (0, 0.24 + 0.05 * s(t, -1.3), 0),
             "Dorsal": (0.16, 0, 0), "Anal": (-0.55, 0, 0.2)},
            lr("Pec", y=-0.30, z=-0.10 - 0.06 * b), lr("Pelvic", y=-0.3, z=-0.04), tubes(0.10, 0.10))
    return p, (0, -0.85 + 0.06 * b, 0, 0, 0, 0.20 + 0.01 * s(t))


def hover_wake(t):
    a, z = hover_sleep(0), hover_idle(0)
    jolt = (add({"Head": (0.20, 0, 0), "Jaw": (-0.30, 0, 0), "Mid": (0, -0.3, 0), "TailBase": (0, -0.4, 0), "Tail": (0, -0.5, 0)},
                lr("Pec", z=0.95), lr("Pelvic", z=0.8), tubes(0.30, -0.15)), (0, 1.5, 0.6, 0.30, 0, -0.18))
    spin = (add({"Head": (0.05, 0.30, 0), "Jaw": (-0.1, 0, 0)}, lr("Pec", z=-0.4), lr("Pelvic", z=-0.3), tubes(-0.7, 0, 0.7, -0.6)), (0, 1.0, 0.2, 0, 0.5, 0.15))
    show = (add({"Head": (0.22, 0, 0), "Jaw": (-0.72, 0, 0), "Dorsal": (-0.25, 0, 0), "Anal": (0.25, 0, 0)},
                lr("Pec", y=0.25, z=0.75), lr("Pelvic", y=0.2, z=0.55), tubes(-1.18)), (0, 0.8, -0.8, 0.10, 0, 0))
    p, r = keys(t, (0, a), (0.13, jolt, ease_out), (0.34, spin), (0.50, show, back_out), (0.80, show), (1, z))
    k, w = hump(t, 0.45, 0.95), math.sin((t - 0.45) * TAU * 9)
    p = add(p, {"Mid": (0, 0.14 * k * w, 0), "TailBase": (0, 0.22 * k * w, 0), "Tail": (0, 0.34 * k * w, 0), "Head": (0, -0.10 * k * w, 0)}, lr("Pec", z=0.20 * k * w), lr("Pelvic", z=-0.2 * k * w))
    return p, shift(r, 0, 0.12 * k * w, 0, 0, 0, 0.05 * k * w)


def hover_attack(t):
    rest = hover_swim(0, 0.6)
    aim = (add({"Head": (0.16, 0, 0), "Jaw": (-0.15, 0, 0), "Mid": (0, 0.28, 0), "TailBase": (0, 0.42, 0), "Tail": (0, 0.6, 0)},
               lr("Pec", y=0.3, z=0.65), lr("Pelvic", y=0.2, z=0.5), tubes(-1.20, 0.10)), (0, 0.8, 2.0, -0.12, 0, 0))  # rises, takes aim with its telescopes
    dart = (add({"Head": (0.26, 0, 0), "Jaw": (-0.80, 0, 0), "Mid": (0, -0.24, 0), "TailBase": (0, -0.36, 0), "Tail": (0, -0.5, 0)},
                lr("Pec", y=-0.7, z=0.1), lr("Pelvic", y=-0.6), tubes(-1.25, 0.10)), (0, 0.3, -2.4, -0.16, 0, 0))
    snap = (add({"Head": (-0.10, 0, 0), "Jaw": (0.05, 0, 0)}, lr("Pec", y=-0.4, z=0.3), lr("Pelvic", y=-0.3, z=0.2), tubes(-1.0, 0.18)), (0, 0, -3.1, -0.06, 0, 0))
    p, r = keys(t, (0, rest), (0.32, aim, ease_out), (0.45, dart, ease_in), (0.50, snap, ease_in), (0.80, snap), (1, rest))
    if t > 0.5:  # tugs backwards, terrier style
        w = ring(t, 0.5, 6, 0.17)
        p = add(p, {"Head": (0.18 * w, 0.22 * w, 0), "Mid": (0, -0.24 * w, 0), "TailBase": (0, -0.32 * w, 0), "Tail": (0, -0.45 * w, 0)}, lr("Pec", z=0.35 * w), tubes(0, 0, 0.2 * w, -0.2 * w))
        r = shift(r, 0, 0.10 * w, 0.55 * abs(w), 0.10 * w, 0, 0)
    return p, r


HOVER_CLIPS = ClipSet("HoverFishClips", [
    ("Swim", "cycle", 1.8, hover_swim), ("Chase", "cycle", 0.6, hover_chase), ("Idle", "cycle", 3.2, hover_idle),
    ("Sleep", "cycle", 4.0, hover_sleep), ("Attack", "once", 1.0, hover_attack), ("Wake", "once", 1.4, hover_wake),
], {"Attack": 0.5}, optional=("TubeL", "TubeR", "PelvicL", "PelvicR"))


# ================================================================ 4. BLOBFISH
FROWN = [
    "......##########......",
    "...################...",
    ".#######......#######.",
    "#####............#####",
    "####..............####",
    "###................###",
]


def blob_boxes():
    b = [
        solid("Body", None, (0, 11, 0), 23, (4, 21), (-10, 7)),
        solid("Dome", "Body", (0, 20, -1), 18, (20, 25), (-8.4, 5)),
        solid("DomeTop", "Dome", (0, 24, -2), 12, (24, 26.6), (-6.4, 2.6)),
        solid("Nose", "Body", (0, 17, -9.5), 5, (11, 18), (-13, -9)),
        solid("NoseTip", "Nose", (0, 13.6, -12), 8, (9.4, 14.6), (-16.4, -10.4)),
        cut("Frown", "Body", (0, 9, -10), FROWN, -11, 3.4, -10.9, plane="front", thick=2.4),
        solid("Jaw", "Body", (0, 7.4, 0), 19, (2.6, 7.6), (-11.4, 3)),
        solid("LipLow", "Jaw", (0, 5, -10.5), 14, (3.2, 6.8), (-13.4, -9.6)),
        solid("Rear", "Body", (0, 10, 6), 15, (4.6, 17.5), (6, 13)),
        solid("TailBase", "Rear", (0, 9.5, 12.4), 8, (5.6, 13), (12.4, 17.4)),
        cut("Tail", "TailBase", (0, 9.4, 17), fan(8, 13, 0.45), 0, 3, 16.6),
        cut("Dorsal", "Rear", (0, 17, 6), up([2, 4, 5, 4, 5, 4, 3]), 0, 16.8, 5.6, thick=1.6),
    ]
    b += solids("Cheek", "Body", (11.4, 12.4, -3.5), (10.4, 15), (2.6, 13), (-9, 2.4))
    b += solids("Eye", "Body", (7, 17, -9.5), (3.6, 9.6), (12.6, 18.6), (-12.2, -9))
    b += solids("Brow", "Body", (3.6, 19.4, -10), (3, 11.2), (18.2, 20.2), (-13.4, -8.4))
    b += cuts("Pec", "Body", (11.3, 8, 3), ["..#####..", ".########", "#########", "########.", "#########", ".########", "..#####.."], 12, 4.6, 2.6, thick=1.4)
    b += [solid("Drool", "LipLow", (5.4, 4, -12.6), (4.6, 6.4), (0.4, 4.4), (-13.8, -12.2), glass=(214, 244, 255, 0.4))]
    return b


def blob_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name in ("Tail", "Dorsal") or name[:3] == "Pec":
        return fin_skin(c, name, P["web"], P["ray"], back, root="d" if name == "Dorsal" else "f", rows=name != "Dorsal", every=2)
    if name in ("Frown", "LipLow"):
        c.fill(P["lip"])
        if name == "LipLow" and c.face in ("front", "left", "right"):
            c.row(0, P["lip2"])
        if name == "Frown":
            for j in range(c.h):
                for i in range(c.w):
                    if c.on(i, j) and not c.on(i, j - 1):
                        c.put(i, j, P["lip2"])
        if name == "LipLow" and c.face == "top":
            c.fill(P["mouth"])
        return
    if name in ("Nose", "NoseTip"):
        c.fill(P["nose"])
        if name == "NoseTip":
            if c.face == "front":
                c.rect(1, 1, 3, 1, mix(P["nose"], W, 0.6), True)
                c.rect(1, 2, 1, 1, mix(P["nose"], W, 0.6), True)
                c.rect(2, c.h - 2, 2, 1, back)
                c.rect(c.w - 4, c.h - 2, 2, 1, back)
            if c.face == "bottom":
                c.fill(back)
        return
    if name[:4] == "Brow":
        c.fill(back)
        return
    if name[:3] == "Eye":
        return c.fill(mix(top, back, 0.35))

    def skin(x, y, z):  # pale jelly, rosier on top, a few soft blotches
        k = cloud(z + x * 0.6, y + x * 0.3, 21, 4.4)
        if y < 7 or c.face == "bottom":
            return belly
        if y > 23:
            return P["glow"]
        return mix(top, back, 0.45) if k > 0.70 else mix(top, belly, 0.5) if k < 0.24 else top
    c.each(skin)
    if name == "Dome" and c.face != "bottom" or name == "DomeTop" and c.face == "top":  # wet highlights
        i = 2 if c.face != "right" else c.w - 5
        c.rect(i, 1, 3, 1, W, True)
        c.rect(i + 4, 1, 1, 1, W, True)
    if name == "Body" and c.face == "front":
        c.each(lambda x, y, z: P["mouth"] if y < 8 and abs(x) < 9.5 else None)
    if name == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 3, 3, 7, c.h - 5, P["tongue"])
    if name[:5] == "Cheek":
        c.each(lambda x, y, z: P["blush"] if (z + 4) ** 2 + (y - 7.5) ** 2 < 9 else None)
        c.row(-1, back)


BLOB = dict(top=(244, 168, 178), back=(206, 112, 134), belly=(255, 214, 214), nose=(255, 146, 158), lip=(190, 84, 112), lip2=(226, 122, 144), mouth=(104, 26, 52), tongue=(236, 116, 134),
            blush=(255, 136, 156), glow=(255, 196, 200), web=(236, 148, 168), ray=(255, 204, 210), lid=(222, 134, 152))


def jelly(t, amp, n=1, ph=0.0):
    """every flap swings after the body does, the loosest ones last and furthest"""
    w = lambda lag: amp * s(n * t, ph - lag)
    return {
        "Dome": (0.10 * w(1.0), 0, 0.16 * w(0.9)), "DomeTop": (0.10 * w(1.9), 0, 0.20 * w(1.8)),
        "Nose": (0.10 * w(1.2), 0.10 * w(0.8), 0.18 * w(1.0)), "NoseTip": (0.16 * w(2.1), 0.10 * w(1.6), 0.26 * w(1.9)),
        "CheekR": (0.10 * w(1.6), 0, 0.10 * amp + 0.22 * w(1.3)), "CheekL": (0.10 * w(1.6), 0, -0.10 * amp + 0.22 * w(1.3)),
        "Frown": (0, 0, 0.05 * w(0.8)), "LipLow": (0, 0, 0.10 * w(1.4)), "Drool": (0.20 * w(2.4), 0, 0.40 * w(2.4)),
        "Rear": (0, 0.16 * w(0.9), 0), "TailBase": (0, 0.26 * w(1.7), 0), "Tail": (0, 0.42 * w(2.5), 0), "Dorsal": (0, 0, 0.24 * w(1.9)),
    }


SAD = lr("Brow", z=-0.30)


def blob_swim(t, amp=1.0):
    p = add(jelly(t, amp), SAD, {"Jaw": (-0.05 - 0.05 * pulse(t, 2), 0, 0)},
            {"PecR": (0.30 * s(t, 0.6), 0.75 + 0.40 * s(t, 1.6), 0), "PecL": (0.30 * s(t, 3.7), -0.75 - 0.40 * s(t, 4.7), 0)})
    return p, (0.20 * amp * s(t, 1.4), 0.22 * amp * pulse(t, 2, 0.6, 1), 0, 0.05 * amp * s(2 * t, 0.4), 0.10 * amp * s(t, 2.8), 0.13 * amp * s(t))


def blob_chase(t):
    """belly-flops after you: a hop, a splat, and everything keeps wobbling"""
    air = abs(math.sin(math.pi * t))  # one hop a loop, a hard landing at t = 0
    splat = math.exp(-t * 7) + math.exp(-(1 - t) * 14)
    wob = math.sin(TAU * 2 * t)
    p = add(SAD, {
        "Dome": (-0.26 * splat + 0.14 * air + 0.06 * wob, 0, 0.12 * s(t, 1)), "DomeTop": (-0.30 * splat + 0.18 * air, 0, 0.16 * s(t, 0.2)),
        "Nose": (0.36 * air - 0.18, 0.10 * s(t), 0.12 * s(t)), "NoseTip": (0.52 * air - 0.30 * splat, 0, 0.22 * s(t, -1)),
        "Jaw": (-0.18 - 0.62 * air, 0, 0), "LipLow": (0.16 * splat, 0, 0), "Drool": (0.8 * air - 0.2, 0, 0.3 * s(t)),
        "Rear": (0.20 * air - 0.10, 0.10 * s(t), 0), "TailBase": (0.26 * air - 0.12, 0.18 * s(t, -0.8), 0), "Tail": (0.10 * air, 0.40 * s(2 * t, -1), 0), "Dorsal": (0, 0, 0.2 * s(2 * t)),
    }, lr("Cheek", z=0.60 * air + 0.05), lr("Pec", x=-0.5 * air + 0.2, y=0.55 + 0.75 * air), lr("Brow", z=0.14))
    return p, (0, 1.40 * air - 0.40, -0.35 * s(t, -0.6), 0.16 * math.cos(TAU * t) * 0.9, 0.06 * s(t), 0.07 * s(t, 0.5))


def blob_idle(t):
    p = add(jelly(t, 0.45), lr("Brow", z=-0.30 - 0.06 * s(t)), {"Jaw": (-0.04 - 0.06 * pulse(t, 1), 0, 0)}, lr("Pec", x=0.18 * s(2 * t), y=0.70 + 0.22 * s(2 * t, 1)))
    return p, (0, 0.14 * s(2 * t), 0, 0.04 * s(t, 0.8), 0.12 * s(t), 0.05 * s(t))


def blob_sleep(t):
    """a puddle with a face: slumps, and the cheeks spread with each breath"""
    b, b2 = pulse(t, 1, 0, 1), pulse(t, 1, -1.1, 1)
    p = add({"Dome": (0.10 - 0.06 * b, 0, -0.04), "DomeTop": (0.12 - 0.08 * b2, 0, -0.06), "Nose": (-0.05 + 0.05 * b, 0, 0.10), "NoseTip": (0.06 + 0.10 * b2, 0, 0.14),
             "Jaw": (-0.02 - 0.09 * b, 0, 0), "Rear": (0.10, 0.10, 0), "TailBase": (0.06, 0.18, 0), "Tail": (0, 0.24 + 0.05 * s(t, -1.6), 0), "Dorsal": (0.1, 0, 0.25), "Drool": (0.9 + 0.1 * b, 0, 0.1)},
            lr("Cheek", z=0.34 + 0.14 * b2), lr("Pec", x=0.4, y=0.55 + 0.06 * b2), lr("Brow", z=-0.42))
    return p, (0, -0.95 + 0.07 * b, 0, -0.04, 0, 0.05)


def blob_wake(t):
    a, z = blob_sleep(0), blob_idle(0)
    jolt = (add({"Dome": (-0.30, 0, 0), "DomeTop": (-0.35, 0, 0), "Nose": (0.55, 0, 0), "NoseTip": (0.50, 0, 0), "Jaw": (-0.35, 0, 0), "Rear": (0.2, 0, 0), "Drool": (0.8, 0, 0)},
                lr("Cheek", z=1.10), lr("Pec", x=-0.4, y=1.4), lr("Brow", z=0.0, x=0.0)), (0, 1.6, 0.6, 0.20, 0, 0))
    land = (add({"Dome": (0.10, 0, 0), "Nose": (-0.12, 0, 0), "NoseTip": (-0.2, 0, 0), "Jaw": (0, 0, 0)}, lr("Cheek", z=0.0), lr("Pec", y=0.4), lr("Brow", z=-0.2)), (0, -0.4, 0.2, -0.05, 0, 0))
    wail = (add({"Dome": (-0.16, 0, 0), "DomeTop": (-0.2, 0, 0), "Nose": (0.42, 0, 0), "NoseTip": (0.30, 0, 0), "Jaw": (-0.62, 0, 0), "Drool": (0.4, 0, 0), "Rear": (0.1, 0, 0)},
                lr("Cheek", z=0.62), lr("Pec", x=-0.3, y=1.25), lr("Brow", z=0.30)), (0, 1.0, -0.6, 0.24, 0, 0))
    p, r = keys(t, (0, a), (0.14, jolt, ease_out), (0.30, land, ease_in), (0.48, wail, back_out), (0.82, wail), (1, z))
    k = hump(t, 0.42, 0.99)
    p = add(p, scale(jelly(t * 6, 1.0), 0.9 * k))  # the wail makes it all wobble
    w = ring(t, 0.30, 4, 0.10)
    p = add(p, lr("Cheek", z=0.4 * abs(w)), {"Dome": (0.2 * w, 0, 0), "NoseTip": (0.4 * w, 0, 0)})
    return p, shift(r, 0, 0.10 * k * math.sin(t * TAU * 6), 0, 0, 0, 0.05 * k * math.sin(t * TAU * 6 + 0.6))


def blob_attack(t):
    rest = blob_swim(0, 0.6)
    rear = (add({"Dome": (-0.2, 0, 0), "Nose": (0.35, 0, 0), "NoseTip": (0.2, 0, 0), "Jaw": (-0.30, 0, 0), "Rear": (-0.15, 0, 0), "TailBase": (-0.15, 0, 0), "Drool": (0.2, 0, 0)},
                lr("Cheek", z=0.4), lr("Pec", x=-0.4, y=1.35), lr("Brow", z=0.34)), (0, 1.0, 1.9, 0.42, 0, 0))
    gape = (add({"Dome": (0.24, 0, 0), "DomeTop": (0.3, 0, 0), "Nose": (0.75, 0, 0), "NoseTip": (0.55, 0, 0), "Jaw": (-0.80, 0, 0), "Drool": (0.9, 0, 0), "Rear": (0.15, 0, 0)},
                lr("Cheek", z=0.95), lr("Pec", y=0.35), lr("Brow", z=0.40)), (0, 1.2, -1.8, 0.05, 0, 0))
    snap = (add({"Dome": (-0.24, 0, 0), "DomeTop": (-0.3, 0, 0), "Nose": (-0.10, 0, 0), "NoseTip": (-0.25, 0, 0), "Jaw": (0.05, 0, 0)},
                lr("Cheek", z=-0.05), lr("Pec", y=0.5), lr("Brow", z=0.3)), (0, -0.5, -2.8, -0.14, 0, 0))
    p, r = keys(t, (0, rest), (0.32, rear, ease_out), (0.45, gape, ease_in), (0.50, snap, ease_in), (0.80, snap), (1, rest))
    if t > 0.5:  # splat: then it jiggles until it has settled
        w, v = ring(t, 0.5, 4.5, 0.20), ring(t, 0.54, 4.5, 0.22)
        p = add(p, {"Dome": (0.30 * w, 0, 0), "DomeTop": (0.40 * v, 0, 0), "Nose": (0.35 * w, 0, 0), "NoseTip": (0.6 * v, 0, 0), "Jaw": (-0.24 * abs(w), 0, 0),
                    "Rear": (0.12 * w, 0, 0), "TailBase": (0.2 * v, 0, 0), "Tail": (0, 0.4 * v, 0), "Drool": (0.5 * v, 0, 0)}, lr("Cheek", z=0.55 * abs(v)))
    return p, r


BLOB_CLIPS = ClipSet("BlobfishClips", [
    ("Swim", "cycle", 2.0, blob_swim), ("Chase", "cycle", 0.6, blob_chase), ("Idle", "cycle", 3.2, blob_idle),
    ("Sleep", "cycle", 4.4, blob_sleep), ("Attack", "once", 1.0, blob_attack), ("Wake", "once", 1.4, blob_wake),
], {"Attack": 0.5})


# ================================================================ 5. STARGAZER
FENCE = [
    "#...#...#...#...#..",
    "#...#...#...#...#..",
    "##.###.###.###.###.",
    "###################",
]


def stargazer_boxes():
    b = [
        solid("Body", None, (0, 8, 0), 19, (2.4, 15), (-7, 6)),
        solid("Head", "Body", (0, 8, -6), 23, (2, 18), (-20, -6)),
        solid("Plate", "Head", (0, 17, -10), 19, (17.4, 19.4), (-18.4, -4)),
        solid("Jaw", "Head", (0, 4, -19.4), 21, (3, 17), (-24.6, -19)),
        solid("Chin", "Jaw", (0, 5, -22), 17, (4, 12), (-26.2, -23)),
        cut("TeethLow", "Jaw", (0, 16.4, -22.6), FENCE, -9.5, 16, -22.4, plane="front", thick=1.6),
        cut("TeethTop", "Head", (0, 18, -18.4), [r[2:] + r[:0] for r in FENCE[1:]], -8.5, 17.6, -18.6, plane="front", thick=1.5),
        solid("LureA", "Jaw", (0, 12, -20.4), 1.8, (11, 20), (-21.3, -19.5)),
        solid("LureB", "LureA", (0, 19.6, -20.4), 1.5, (19.4, 23.6), (-21.1, -19.6)),
        cut("LureTip", "LureB", (0, 23, -20.4), ["##.", "###", "##."], 0, 21.9, -23, thick=1.7),
        solid("Mid", "Body", (0, 8, 5), 14, (3, 13.4), (5, 13)),
        solid("TailBase", "Mid", (0, 8, 12.4), 8, (4, 11.6), (12.4, 18)),
        cut("Tail", "TailBase", (0, 8, 17.6), fan(9, 14, 0.4), 0, 1, 17, thick=1.8),
        cut("Dorsal", "Mid", (0, 13, 5), up([4, 6, 5, 6, 5, 5, 4, 3]), 0, 12.8, 4.6, thick=1.6),
    ]
    b += solids("Eye", "Head", (6, 18, -13), (2.6, 8.6), (18.4, 24.4), (-16.8, -10.8))
    b += cuts("Pec", "Body", (9, 5.5, -4), SHOVEL, 8.4, 5.5, -6, plane="top", thick=1.8)
    b += cuts("Spine", "Head", (11.3, 13, -7), ["####.....", "#########", "####....."], 11.8, 11.6, -8, thick=1.8)
    b += cuts("Spark", "Plate", (5, 19.2, -8), ["##...", ".##..", "####.", "..##.", "...##"], 3.6, 19.4, -10.4, plane="top", thick=1.0, glow=(255, 244, 110))
    return b


SHOVEL = [
    "########....",
    "##########..",
    "###########.",
    "############",
    "############",
    "###########.",
    "############",
    ".##########.",
    ".#########..",
    "..#####.....",
]


def stargazer_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name[:5] == "Teeth":
        c.fill(P["tooth"])
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, P["tooth"] if j < c.h - 1 else P["gum"], j < c.h - 1)
        return
    if name[:4] == "Lure":
        c.fill(P["worm"])
        if name != "LureTip":
            c.stripes(P["worm2"], 3, 1, vertical=False)
        return
    if name[:5] == "Spine":
        c.fill(P["rim"])
        c.rect(4, 0, 3, 3, P["ray"])
        return c.rect(7, 0, 2, 3, W)
    if name in ("Tail", "Dorsal") or name[:3] == "Pec":
        fin_skin(c, name, P["web"], P["ray"], P["rim"], root={"Tail": "f", "Dorsal": "d"}.get(name, "s"), rows=name != "Dorsal")
        return
    if name[:3] == "Eye":
        c.fill(back)
        if c.face == "top":
            c.rect(1, 1, c.w - 2, c.h - 2, top)
        if c.side:  # the eyeball bulges round the corner, so it reads from the side too
            c.rect(0, 1, 1, 4, (206, 246, 104))
            c.rect(1, 2, 1, 2, (150, 190, 70))
        return

    def skin(x, y, z):
        u = z if c.face not in ("front", "back") else x
        v = y if c.face not in ("top", "bottom") else x
        if y < 5 or c.face == "bottom":
            return belly
        # cream spots in rows, bigger towards the tail, on a brown that darkens to the back
        big = 6 if z > -6 else 5
        row = math.floor(v / big)
        i, j = math.floor(u + (row % 2) * big / 2) % big, math.floor(v) % big
        r = 3 if z > 4 else 2 if z > -6 else 1
        if i < r and j < r and y > 6 and not (r == 3 and i == 2 and j == 2):
            return P["spot"]
        return back if c.face == "top" or y > 13.5 + 1.2 * math.sin(u * 0.9) else top
    c.each(skin)
    if name == "Jaw":
        if c.face == "back":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 3, 4, 7, c.h - 5, P["tongue"])
        elif c.face in ("front", "left", "right"):
            c.row(0, P["lip"])
            c.row(1, mix(P["lip"], top, 0.5))
        elif c.face == "top":
            c.fill(P["mouth"])
    if name == "Chin":
        c.each(lambda x, y, z: P["lip"] if y > 11 else mix(top, belly, 0.5) if y > 6 else belly)
        if c.face == "front":
            c.stripes(mix(top, belly, 0.2), 4, 1, start=2, j0=1)
    if name == "Head" and c.face == "front":
        c.fill(P["mouth"])
        c.row(0, P["lip"])
    if name == "Plate":
        c.each(lambda x, y, z: P["sand"] if cloud(x, z, 35, 3.4) > 0.42 else top)
        if c.side or c.face == "front":
            c.fill(mix(P["sand"], top, 0.4))


STAR = dict(top=(168, 122, 78), back=(112, 76, 50), belly=(240, 220, 180), spot=(255, 242, 206), sand=(232, 204, 146), lip=(208, 128, 100), mouth=(126, 26, 44), tongue=(224, 104, 110),
            tooth=W, gum=(196, 92, 96), worm=(255, 92, 120), worm2=(214, 54, 90), spine=(120, 82, 60), web=(146, 100, 64), ray=(244, 214, 154), rim=(96, 64, 44), lid=(140, 98, 62))

GAZE = ["Mid", "TailBase", "Tail"]


def lure(t, n=2, amp=1.0):
    return {"LureA": (0.16 * amp * s(n * t), 0, 0.26 * amp * s(n * t, 0.9)), "LureB": (0.30 * amp * s(n * t, -1.0), 0, 0.42 * amp * s(n * t, -0.2)), "LureTip": (0.4 * amp * s(n * t, -1.8), 0.5 * amp * s(n * t, -1.2), 0)}


def star_swim(t, amp=1.0, jaw=0.05):
    """a brick with fins: shovels its way along, tail sweeping wide"""
    p = swish(t, GAZE, 0.50 * amp, lag=0.8, grow=0.8)
    p = add(p, lure(t, 2, 0.6), {
        "Head": (0.04 * s(2 * t, 0.5), 0.10 * amp * s(t, 0.7), 0.04 * amp * s(t)), "Jaw": (-0.02 - jaw * pulse(t, 2), 0, 0),
        "Dorsal": (0, 0.06 * s(t, -1), 0.10 * amp * s(t, -0.8)),
        # breast-stroke: both shovels reach forward, then push down and back
        "PecR": (0.30 * s(2 * t, 1.6), 0.12 + 0.30 * s(2 * t), 0.10 + 0.34 * amp * s(2 * t, 1.2)), "PecL": (0.30 * s(2 * t, 1.6), -0.12 - 0.30 * s(2 * t), -0.10 - 0.34 * amp * s(2 * t, 1.2)),
    }, lr("Spine", y=0.18 + 0.05 * s(t)))
    return p, (0.10 * amp * s(t, 2.2), 0.24 * amp * s(2 * t, -0.6), -0.20 * amp * s(2 * t, 0.2), 0.05 * amp * s(2 * t, 0.6), 0.10 * amp * s(t, 3.6), 0.05 * amp * s(t, 0.5))


def star_chase(t):
    p, r = star_swim(t, 1.35)
    snap = pulse(t, 2, 0.8, 2.5)  # the trapdoor mouth slaps open and shut
    p = add(p, {"Jaw": (-0.10 - 0.62 * snap, 0, 0), "Head": (-0.10 + 0.12 * snap, 0, 0)}, lure(t, 2, 0.8), lr("Spine", y=0.45 + 0.1 * s(2 * t)))
    return p, shift(r, 0, 0.45 + 0.12 * snap, -0.4 * snap, -0.10 + 0.08 * snap, 0, 0.10 * s(t, 1.0))


def star_idle(t):
    p, r = star_swim(t, 0.0, 0.06)
    for i, q in enumerate(GAZE):
        p[q] = (0, (0.05, 0.08, 0.14)[i] * s(t, -0.8 * i), 0)
    p = add({k: v for k, v in p.items() if k[:3] != "Pec"}, lure(t, 2, 0.5), {"Head": (0.05 * s(t, 1), 0.14 * s(t), 0)}, lr("Pec", x=0.12 * s(2 * t, 1), y=0.05, z=0.10 * s(2 * t)))
    return p, (0, 0.12 * s(2 * t), 0, 0.03 * s(t, 0.6), 0.05 * s(t), 0)


def star_sleep(t):
    """buried to the eyes: only the gaze, the fence of teeth and a wriggling worm show"""
    b = pulse(t, 1, 0, 1)
    p = add({"Head": (0.05 + 0.02 * b, 0, 0), "Jaw": (-0.03 - 0.05 * b, 0, 0), "Mid": (0.02, 0.10, 0), "TailBase": (0, 0.14, 0), "Tail": (0, 0.16, 0), "Dorsal": (0, 0, 0.1)},
            lure(t, 3, 0.9), lr("Pec", z=0.10 + 0.04 * b), lr("Spine", y=0.05))
    return p, (0, -2.0 + 0.10 * b, 0, 0.02, 0, 0)


def star_wake(t):
    a, z = star_sleep(0), star_idle(0)
    dig = (add({"Head": (-0.10, 0, 0), "Jaw": (0.02, 0, 0)}, lr("Pec", z=0.70), lr("Spine", y=0.1)), (0, -2.25, 0.2, -0.07, 0, 0))
    burst = (add({"Head": (0.26, 0, 0), "Jaw": (-0.95, 0, 0), "Mid": (0.30, 0, 0), "TailBase": (0.30, 0, 0), "Tail": (0.1, 0, 0), "LureA": (-0.3, 0, 0)},
                 lr("Pec", y=-0.25, z=-0.60), lr("Spine", y=0.9)), (0, 2.6, -0.4, 0.42, 0, 0))
    crash = (add({"Head": (-0.05, 0, 0), "Jaw": (-0.12, 0, 0), "Mid": (-0.08, 0, 0)}, lr("Pec", y=0.2, z=0.30), lr("Spine", y=0.6)), (0, -0.45, -0.5, -0.06, 0, 0))
    show = (add({"Head": (0.14, 0, 0), "Jaw": (-0.80, 0, 0), "Dorsal": (-0.2, 0, 0)}, lr("Pec", y=0.35, z=0.50), lr("Spine", y=1.05)), (0, 0.4, -0.7, 0.10, 0, 0))
    p, r = keys(t, (0, a), (0.10, dig, ease_out), (0.27, burst, ease_out), (0.44, crash, ease_in), (0.58, show, back_out), (0.82, show), (1, z))
    k, w = hump(t, 0.14, 0.42), math.sin(t * TAU * 11)  # shakes off the sand in the air ...
    k2, w2 = hump(t, 0.52, 0.95), math.sin(t * TAU * 8)  # ... then snaps its trapdoor at you
    p = add(p, {"Head": (0, 0.20 * k * w, 0), "Mid": (0, -0.24 * k * w, 0), "TailBase": (0, -0.34 * k * w, 0), "Tail": (0, -0.5 * k * w, 0)},
            {"Head": (0, 0.10 * k2 * w2, 0), "Jaw": (0.40 * k2 * abs(w2), 0, 0), "Tail": (0, -0.3 * k2 * w2, 0)}, lure(t, 5, 0.8), lr("Spine", y=0.12 * k2 * w2))
    return p, shift(r, 0, 0, 0, 0, 0, 0.12 * k * w)


def star_attack(t):
    rest = star_swim(0, 0.6)
    crouch = (add({"Head": (-0.20, 0, 0), "Jaw": (-0.15, 0, 0), "Mid": (0, 0.26, 0), "TailBase": (0, 0.36, 0), "Tail": (0, 0.5, 0)}, lr("Pec", y=0.35, z=0.55), lr("Spine", y=0.8), lure(0.1, 1, 1)),
              (0, -0.1, 1.8, -0.13, 0, 0))
    leap = (add({"Head": (0.20, 0, 0), "Jaw": (-1.25, 0, 0), "Mid": (0.1, -0.2, 0), "TailBase": (0.1, -0.3, 0), "Tail": (0, -0.5, 0)}, lr("Pec", y=-0.5, z=-0.35), lr("Spine", y=0.3)), (0, 1.5, -2.0, 0.26, 0, 0))
    snap = (add({"Head": (-0.10, 0, 0), "Jaw": (0.03, 0, 0)}, lr("Pec", y=-0.3, z=0.1), lr("Spine", y=0.6)), (0, 0.1, -3.0, -0.14, 0, 0))
    p, r = keys(t, (0, rest), (0.30, crouch, ease_out), (0.44, leap, ease_out), (0.50, snap, ease_in), (0.80, snap), (1, rest))
    if t > 0.5:
        w = ring(t, 0.5, 5.5, 0.18)
        p = add(p, {"Head": (0.10 * abs(w), 0.36 * w, 0.18 * w), "Jaw": (-0.20 * abs(w), 0, 0), "Mid": (0, -0.26 * w, 0), "TailBase": (0, -0.34 * w, 0), "Tail": (0, -0.5 * w, 0)}, lure(t, 5, 0.6))
    return p, r


STAR_CLIPS = ClipSet("StargazerClips", [
    ("Swim", "cycle", 1.6, star_swim), ("Chase", "cycle", 0.6, star_chase), ("Idle", "cycle", 3.0, star_idle),
    ("Sleep", "cycle", 4.0, star_sleep), ("Attack", "once", 1.0, star_attack), ("Wake", "once", 1.4, star_wake),
], {"Attack": 0.5})


# ================================================================ 6. LOLLIPOP PUFFER
CONE = ["..y..", "..y..", ".www.", ".www.", ".ttt.", "ttttt", "ttttt", "ttttt"]
CONE_S = [".y.", ".y.", "www", "ttt", "ttt"]


def cones(n, gap, cone=CONE):
    """a row of candy cones standing on their base"""
    return [("." * gap).join([r] * n) for r in cone]


def turn(mask):
    """lays a standing row on its side: tips to +X"""
    h, w = len(mask), len(mask[0])
    return ["".join(mask[h - 1 - i][j] for i in range(h)) for j in range(w)]


WRAP = [
    "........##",
    "......####",
    "....#####.",
    "...#######",
    "..#######.",
    "##########",
    "#########.",
    "##########",
    "..#######.",
    "...#######",
    "....#####.",
    "......####",
    "........##",
]


def puffer_boxes():
    b = [
        solid("Body", None, (0, 15.6, -2), 20, (5.6, 25.6), (-12, 8)),
        # shell plates, hinged in front and sunk deep in the ball: they swing out to puff it up
        solid("PuffTop", "Body", (0, 24, -9.4), 15, (19, 27), (-9.4, 5.4)),
        solid("PuffLow", "Body", (0, 7, -9.4), 15.6, (4.2, 11), (-9.4, 5.4)),
        solid("Face", "Body", (0, 15.6, -2), 17, (8.2, 23.2), (-13.6, 9.6)),
        solid("Beak", "Face", (0, 13, -13), 8, (11.8, 14.4), (-16.6, -13)),
        solid("Jaw", "Face", (0, 10.6, -12.6), 7, (8.4, 11), (-16.2, -12)),
        cut("Teeth", "Beak", (0, 12.4, -15.8), ["##.##", "##.##"], -2.5, 10.2, -15.6, plane="front", thick=1.6),
        solid("Knot", "Body", (0, 15.6, 9), 7, (12.2, 19), (9, 12.4)),
        solid("StickA", "Knot", (0, 15.6, 11.6), 3, (14.1, 17.1), (11.6, 22)),
        solid("StickB", "StickA", (0, 15.6, 21.6), 2.6, (14.3, 16.9), (21.6, 31)),
        cut("Tail", "StickB", (0, 15.6, 30), WRAP, 0, 9.1, 29.6, thick=1.8),
        cut("SpikeTopA", "PuffTop", (0, 26.4, -5.6), cones(3, 2), -9.5, 25, -5.6, plane="front", thick=2),
        cut("SpikeTopB", "PuffTop", (0, 26.4, 2.4), cones(3, 2), -9.5, 25, 2.4, plane="front", thick=2),
        cut("SpikeLow", "PuffLow", (0, 4.8, -2), cones(3, 3, CONE_S)[::-1], -7.5, 0.4, -2, plane="front", thick=1.8),
    ]
    b += solids("Puff", "Body", (9, 15.6, -10.4), (5, 11.6), (7.6, 23.6), (-10.4, 5.6))
    b += cuts("SpikeSide", "Puff*", (11, 15.6, 3.8), turn(cones(3, 2)), 9.6, 6.1, 3.8, plane="front", thick=2)
    b += cuts("Pec", "Puff*", (11.4, 10, -0.4), ["..####.", ".######", "#######", "######.", "#######", ".######", "..####."], 12, 6.4, -0.6, thick=1.4)
    return b


def swirl(y, z, P):
    """the lollipop: one fat pink band and one white one, wound around the middle of the ball"""
    dy, dz = y - 15.6, z + 2.4
    a = (math.atan2(dy, dz) / TAU + math.hypot(dy, dz) / 7.6) % 1
    return P["top"] if a < 0.44 else P["deep"] if a < 0.54 else P["white"]


def puffer_skin(c, name, P):
    if name[:5] == "Spike":
        c.fill(P["t"])
        return
    if name == "Teeth":
        c.fill(W)
        c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}
        return
    if name in ("Tail",) or name[:3] == "Pec":
        return fin_skin(c, name, P["web"], P["ray"], P["rim"], root="f", rows=True, every=2)
    if name in ("StickA", "StickB"):  # rolled paper
        c.fill(P["paper"])
        c.each(lambda x, y, z: P["paper2"] if (math.floor(z) + math.floor(y if c.side else x)) % 5 == 0 else None)
        return
    if name == "Knot":
        c.fill(P["web"])
        c.stripes(P["ray"], 2, 1, vertical=c.side)
        return
    if name in ("Beak", "Jaw"):
        c.fill(P["beak"])
        if c.face == ("bottom" if name == "Beak" else "top"):
            c.fill(P["mouth"])
        if name == "Beak" and c.face != "bottom":
            c.row(0, mix(P["beak"], W, 0.5))
        return
    c.each(lambda x, y, z: swirl(y, z, P))
    if name == "Face" and c.face == "front":
        c.fill(P["top"])
        c.row(0, P["white"])
        c.row(-1, P["white"])
        c.row(-2, P["white"])
        c.rect(1, 10, 3, 2, P["blush"])
        c.rect(c.w - 4, 10, 3, 2, P["blush"])
    if name == "Body" and c.face == "front":
        c.fill(P["white"])


PUFF = dict(top=(255, 88, 158), white=(255, 246, 252), deep=(214, 40, 122), web=(96, 226, 214), ray=(196, 255, 246), rim=(38, 170, 170), paper=(255, 252, 244), paper2=(255, 150, 190),
            beak=(255, 176, 208), mouth=(150, 24, 84), blush=(255, 158, 200), y=(255, 232, 96), w=(255, 255, 255), t=(64, 214, 204), lid=(255, 88, 158))


def shell(k, wob=0.0):
    """how far the shell plates are blown out: 0 = slim, 1 = a proper ball"""
    return add({"PuffTop": (-0.27 * k - wob, 0, 0), "PuffLow": (0.22 * k, 0, 0)}, lr("Puff", y=0.30 * k + wob))


def spikes(f, top2=None, low=None, side=None):
    """f = how flat the spikes lie: 1 = folded back, 0 = standing straight out"""
    a = 1.34
    g = lambda v: a * (f if v is None else v)
    return add({"SpikeTopA": (a * f, 0, 0), "SpikeTopB": (g(top2), 0, 0), "SpikeLow": (-g(low), 0, 0)}, lr("SpikeSide", y=-g(side)))


STICK = ["Knot", "StickA", "StickB", "Tail"]


def puff_fins(t, n, amp, out=0.75):
    return {"PecR": (0.35 * amp * s(n * t, 1.2), out + 0.55 * amp * s(n * t), 0), "PecL": (0.35 * amp * s(n * t, 1.2 + 2.2), -out - 0.55 * amp * s(n * t, 2.2), 0)}


def puff_swim(t, amp=1.0, f=0.82):
    wig = {}
    for i, q in enumerate(STICK):
        wig[q] = (0, (0.10, 0.16, 0.22, 0.42)[i] * amp * s(t, -0.7 * i), 0)
    flap = 0.06 * s(2 * t)
    p = add(wig, puff_fins(t, 5, 0.9), spikes(f + flap, f + 0.06 * s(2 * t, -1), f + 0.05 * s(2 * t, -2), f + 0.06 * s(2 * t, -1.6)), shell(0.10 + 0.10 * s(2 * t)), {"Jaw": (-0.05 - 0.10 * pulse(t, 2, 0, 3), 0, 0)})
    return p, (0.20 * amp * s(t, 1.2), 0.24 * amp * s(2 * t, 0.4), 0, 0.07 * amp * s(2 * t, 1.6), 0.10 * amp * s(t, 2.8), 0.16 * amp * s(t))


def puff_chase(t):
    """a furious candy ball: rocks from side to side, half puffed, teeth chattering"""
    wig = {}
    for i, q in enumerate(STICK):
        wig[q] = (0.05 * s(2 * t, -i), (0.16, 0.24, 0.32, 0.60)[i] * s(t, -0.9 * i), 0)
    q = 0.34 + 0.16 * s(2 * t)
    p = add(wig, puff_fins(t, 4, 1.0, 0.8), spikes(q, 0.34 + 0.16 * s(2 * t, -1.0), 0.34 + 0.16 * s(2 * t, -2), 0.34 + 0.16 * s(2 * t, -1.6)),
            shell(0.50 + 0.16 * s(2 * t)), {"Jaw": (-0.10 - 0.50 * pulse(t, 4, 0, 1.5), 0, 0)})
    hop = abs(math.sin(TAU * t))
    return p, (0.30 * s(t, 1.4), 0.55 * hop - 0.25, -0.25 * s(2 * t), -0.10 + 0.14 * s(2 * t, 1.0), 0.14 * s(t, 2.6), 0.34 * s(t))


def puff_idle(t):
    p, r = puff_swim(t, 0.35, 0.86)
    p = add(p, {"Knot": (0, 0, 0)}, puff_fins(t, 6, 0.1, 0))
    return p, (0, 0.20 * s(2 * t), 0, 0.05 * s(t, 1.0), 0.14 * s(t), 0.07 * s(t, 0.6))


def puff_sleep(t):
    """settles on its belly and deflates a little with each snore"""
    b, b2 = pulse(t, 1, 0, 1), pulse(t, 1, -0.9, 1)
    p = add(spikes(1.02 - 0.10 * b, 1.02 - 0.10 * b2, 1.12, 1.0 - 0.10 * b2), shell(0.24 * b2), {"Jaw": (-0.04 - 0.16 * b, 0, 0), "Knot": (0.05, 0.10, 0), "StickA": (0.10, 0.14, 0), "StickB": (0.06, 0.16, 0),
            "Tail": (0, 0.2 + 0.06 * s(t, -1.4), 0)}, lr("Pec", x=0.3, y=0.30 + 0.05 * b))
    return p, (0, -1.0 + 0.06 * b, 0, -0.05 + 0.02 * b, 0, 0.16)


def puff_wake(t):
    a, z = puff_sleep(0), puff_idle(0)
    pop = (add(spikes(0.9), {"Jaw": (-0.25, 0, 0), "Knot": (-0.15, -0.2, 0), "StickA": (-0.15, -0.3, 0), "StickB": (-0.1, -0.3, 0), "Tail": (0, -0.5, 0)}, lr("Pec", y=1.35)), (0, 1.4, 0.5, 0.20, 0, -0.1))
    gulp = (add(spikes(1.1), shell(-0.05), {"Jaw": (-0.6, 0, 0)}, lr("Pec", y=0.35)), (0, -0.1, 0.6, 0.26, 0, 0))  # a big breath in ...
    puff = (add(spikes(-0.05), shell(1.05), {"Jaw": (0.05, 0, 0), "Knot": (-0.12, 0, 0), "StickA": (-0.10, 0, 0)}, lr("Pec", x=-0.3, y=1.30)), (0, 1.0, -0.6, -0.04, 0, 0))
    p, r = keys(t, (0, a), (0.13, pop, ease_out), (0.34, gulp), (0.48, puff, back_out), (0.84, puff), (1, z))
    # ... and the spikes pop up in a ripple from front to back
    if 0.34 < t < 0.99:
        for q, d in (("SpikeTopA", 0.0), ("SpikeTopB", 0.05), ("SpikeSide", 0.08), ("SpikeLow", 0.12)):
            up_ = back_out((t - 0.34 - d) / 0.13, 3.2)
            fold = 1.1 - 1.15 * up_ if t < 0.84 else keys(t, (0.84, ({"a": (-0.05, 0, 0)}, (0,) * 6)), (1, ({"a": (0.86, 0, 0)}, (0,) * 6)))[0]["a"][0]
            v = {"SpikeTopA": (1.34 * fold, 0, 0), "SpikeTopB": (1.34 * fold, 0, 0), "SpikeLow": (-1.34 * fold, 0, 0)}
            p.update({q: v[q]} if q in v else lr(q, y=-1.34 * fold))
    k, w = hump(t, 0.46, 0.92), math.sin(t * TAU * 10)
    p = add(p, {"Tail": (0, 0.4 * k * w, 0), "StickB": (0, 0.14 * k * w, 0), "PuffTop": (0.05 * k * w, 0, 0), "Jaw": (-0.18 * k * abs(w), 0, 0)}, lr("Pec", y=0.25 * k * w))
    return p, shift(r, 0, 0.05 * k * w, 0, 0, 0.10 * k * w, 0.10 * k * math.sin(t * TAU * 10 + 1.2))


def puff_attack(t):
    rest = puff_swim(0, 0.6)
    wind = (add(spikes(1.05), shell(0.0), {"Jaw": (-0.35, 0, 0), "Knot": (0, 0.12, 0), "StickA": (0, 0.22, 0), "StickB": (0, 0.25, 0), "Tail": (0, 0.5, 0)}, lr("Pec", x=-0.4, y=1.35)), (0, 0.9, 2.0, 0.42, 0, 0.12))
    dive = (add(spikes(0.25), shell(0.5), {"Jaw": (-0.95, 0, 0), "Knot": (0, -0.1, 0), "StickA": (0, -0.2, 0), "StickB": (0, -0.25, 0), "Tail": (0, -0.4, 0)}, lr("Pec", y=0.2)), (0, 0.6, -2.0, -0.20, 0, -0.10))
    snap = (add(spikes(-0.05), shell(1.0), {"Jaw": (0.05, 0, 0)}, lr("Pec", y=0.6)), (0, 0.1, -3.0, -0.26, 0, 0))
    p, r = keys(t, (0, rest), (0.32, wind, ease_out), (0.45, dive, ease_in), (0.50, snap, ease_in), (0.80, snap), (1, rest))
    if t > 0.5:  # crunch, crunch, crunch
        w = ring(t, 0.5, 5.5, 0.20)
        p = add(p, {"Jaw": (-0.50 * abs(ring(t, 0.5, 5, 0.26)), 0, 0), "Knot": (0, -0.1 * w, 0), "StickA": (0, -0.2 * w, 0), "StickB": (0, -0.25 * w, 0), "Tail": (0, -0.5 * w, 0)}, lr("Pec", y=0.4 * w))
        r = shift(r, 0, 0, 0, 0.10 * abs(w), 0.20 * w, 0.20 * w)
    return p, r


PUFF_CLIPS = ClipSet("PufferClips", [
    ("Swim", "cycle", 1.8, puff_swim), ("Chase", "cycle", 0.7, puff_chase), ("Idle", "cycle", 3.0, puff_idle),
    ("Sleep", "cycle", 4.0, puff_sleep), ("Attack", "once", 1.0, puff_attack), ("Wake", "once", 1.4, puff_wake),
], {"Attack": 0.5})


# ================================================================ the cast
def mob(species, template, boxes, P, skin, clips, studs, eyes):
    return Mob(species, template, boxes, P, painter(boxes, skin), clips, studs, eyes)


MOBS = [
    mob("Giant Grouper", "GiantGrouper", heavy(), GROUPER, grouper_skin, HEAVY_CLIPS, 18,
        [Eye("Head", 3, 4, 4, 4, white=(255, 214, 92), pupil=(30, 18, 14), ring=(74, 46, 28), pupil_at=(1, 1))]),
    mob("Moon Grouper", "MoonGrouper", moon_boxes(), MOON, moon_skin, HEAVY_CLIPS, 18,
        [Eye("Head", 3, 4, 4, 4, white=(255, 232, 130), pupil=(36, 26, 78), ring=(84, 88, 122), pupil_at=(1, 1))]),
    mob("Fangtooth Fish", "FangtoothFish", fang_boxes(), FANG, fang_skin, HEAVY_CLIPS, 14,
        [Eye("Head", 3, 5, 4, 4, white=(150, 236, 240), pupil=(16, 12, 26), ring=(34, 18, 32), pupil_at=(1, 1))]),
    mob("Giant Catfish", "GiantCatfish", catfish_boxes(), CATFISH, catfish_skin, LONG_CLIPS, 21,
        [Eye("EyeR", 1, 1, 4, 4, "right", white=(255, 222, 96), pupil=(24, 16, 14), pupil_at=(1, 1)), Eye("EyeL", 1, 1, 4, 4, "left", white=(255, 222, 96), pupil=(24, 16, 14), pupil_at=(1, 1))]),
    mob("Giant Grenadier", "GiantGrenadier", grenadier_boxes(), GRENADIER, grenadier_skin, LONG_CLIPS, 19,
        [Eye("Head", 2, 2, 7, 7, white=(134, 236, 232), pupil=(20, 16, 44), ring=(48, 40, 74), pupil_at=(1, 2))]),
    mob("Barreleye Fish", "BarreleyeFish", barreleye_boxes(), BARREL, barreleye_skin, HOVER_CLIPS, 16,
        [Eye("TubeR", 1, 1, 4, 4, "top", white=(178, 255, 186), pupil=(6, 44, 26), pupil_at=(1, 1), shine=None), Eye("TubeL", 1, 1, 4, 4, "top", white=(178, 255, 186), pupil=(6, 44, 26), pupil_at=(1, 1), shine=None)]),
    mob("Deep-Sea Hatchetfish", "DeepSeaHatchetfish", hatchet_boxes(), HATCHET, hatchet_skin, HOVER_CLIPS, 11,
        [Eye("Head", 2, 2, 5, 5, white=(255, 255, 255), pupil=(14, 18, 44), ring=(40, 56, 104), pupil_at=(1, 0))]),
    mob("Blobfish", "Blobfish", blob_boxes(), BLOB, blob_skin, BLOB_CLIPS, 13,
        [Eye("EyeR", 1, 1, 4, 4, "front", pupil=(40, 18, 34), pupil_at=(1, 2)), Eye("EyeL", 1, 1, 4, 4, "front", pupil=(40, 18, 34), pupil_at=(1, 2))]),
    mob("Stargazer Fish", "StargazerFish", stargazer_boxes(), STAR, stargazer_skin, STAR_CLIPS, 16,
        [Eye("EyeR", 1, 1, 4, 4, "front", white=(206, 246, 104), pupil=(24, 18, 14), pupil_at=(1, 0)), Eye("EyeL", 1, 1, 4, 4, "front", white=(206, 246, 104), pupil=(24, 18, 14), pupil_at=(1, 0))]),
    mob("Lollipop Puffer", "LollipopPuffer", puffer_boxes(), PUFF, puffer_skin, PUFF_CLIPS, 15.4,
        [Eye("Face", 1, 2, 6, 6, "front", pupil=(60, 16, 74), pupil_at=(2, 2), ring=(214, 40, 122))]),
]

if __name__ == "__main__":
    run("Fish", MOBS, "mobs_fish.py")
