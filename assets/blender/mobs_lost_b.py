# The Lost Sea guardians, part 2 (family "LostRuins"), as box-mobs (see boxlib.py). Ten bodies, ten clip sets:
#   Sunken City:  Bronze Talos Crab, Marble Turtle, Gladiator Lobster, Trident Marlin, Medusa Jelly
#   Ghost Harbor: Phantom Shark, Bonefish King, Ghost Ray, Anchor Crab, Captain Octopus
# Flat pieces are drawn as polygons straight in creature space (flat()), skins are painted by position (skin()),
# so cracks, planks and patterns run on from one box to the next.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403
from mobs_shells import both, layered, line, cube_eyes, eye_cubes, edge_light
from mobs_cephalopods import chain, tremble, after_eyes
from mobs_deep import separate

PI = math.pi
BLACK = (14, 14, 20)


# ================================================================ drawing flat pieces
def inside(pts, u, v):
    """is (u, v) in this polygon? (or in this shape, if it is a function)"""
    if callable(pts):
        return pts(u, v)
    hit, n = False, len(pts)
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        if (y0 > v) != (y1 > v) and u < (x1 - x0) * (v - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def ball(cu, cv, r, hole=0.0):
    return lambda u, v: hole <= math.hypot(u - cu, v - cv) <= r


def stroke(pts, w0, w1=None):
    """a brush line through points, w0 wide at the start and w1 at the end"""
    w1 = w0 if w1 is None else w1
    ln = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    total = sum(ln)

    def f(u, v):
        run = 0.0
        for (a, b), l in zip(zip(pts, pts[1:]), ln):
            k = max(0.0, min(1.0, ((u - a[0]) * (b[0] - a[0]) + (v - a[1]) * (b[1] - a[1])) / (l * l)))
            if math.hypot(u - a[0] - k * (b[0] - a[0]), v - a[1] - k * (b[1] - a[1])) <= (w0 + (w1 - w0) * (run + k * l) / total) / 2:
                return True
            run += l
        return False
    f.box = (min(p[0] for p in pts) - w0, max(p[0] for p in pts) + w0, min(p[1] for p in pts) - w0, max(p[1] for p in pts) + w0)
    return f


def gear(cu, cv, r, teeth, hub=0.0, spokes=0):
    def f(u, v):
        d, a = math.hypot(u - cu, v - cv), math.atan2(v - cv, u - cu)
        if d < hub or d > (r if (a * teeth / TAU) % 1 < 0.52 else r - 0.8):
            return False
        return not (spokes and r * 0.34 < d < r * 0.62 and abs((a * spokes / TAU) % 1 - 0.5) < 0.30)
    return f


def flat(name, plane, k, shapes, joint, thick, parent=None, cut=(), reach=22, **kw):
    """A flat piece from polygons in creature space: "side" points are (z, y), "top" (x, z), "front" (x, y);
    k = where it sits on the thin axis. cut = shapes taken away again."""
    lo, hi = [9e9, 9e9], [-9e9, -9e9]
    for q in shapes:
        pts = [(-reach, -reach), (reach, reach)] if callable(q) else q
        if callable(q) and hasattr(q, "box"):
            pts = [(q.box[0], q.box[2]), (q.box[1], q.box[3])]
        for p in pts:
            for a in (0, 1):
                lo[a], hi[a] = min(lo[a], p[a]), max(hi[a], p[a])
    i0, i1, j0, j1 = math.floor(lo[0] * PX) - 1, math.ceil(hi[0] * PX) + 1, math.floor(lo[1] * PX) - 1, math.ceil(hi[1] * PX) + 1
    on = {}
    for i in range(i0, i1):
        for j in range(j0, j1):
            u, v = (i + 0.5) / PX, (j + 0.5) / PX
            if any(inside(q, u, v) for q in shapes) and not any(inside(q, u, v) for q in cut):
                on[(i, j)] = True
    a0, a1 = min(p[0] for p in on), max(p[0] for p in on) + 1
    b0, b1 = min(p[1] for p in on), max(p[1] for p in on) + 1
    rows = range(b0, b1) if plane == "top" else range(b1 - 1, b0 - 1, -1)
    mask = ["".join("#" if (i, j) in on else "." for i in range(a0, a1)) for j in rows]
    u, v = (a0 + a1) / 2 / PX, (b0 + b1) / 2 / PX
    at = {"side": (k, v, u), "top": (u, k, v), "front": (u, v, k)}[plane]
    return Box(name, joint, at, parent=parent, mask=mask, plane=plane, thick=thick, **kw)


def mirror(b, parent=None):
    """the -X twin of a +X box called ...R"""
    m = flip(b.mask) if b.mask and b.plane != "side" else b.mask
    x = lambda p: (-p[0], p[1], p[2])
    par = parent or (b.parent[:-1] + "L" if b.parent and b.parent.endswith("R") else b.parent)
    return Box(b.name[:-1] + "L", x(b.joint), x(b.at), None if m else b.size, par, m, b.plane, b.size[{"side": 0, "top": 1, "front": 2}[b.plane]] if m else 0.5, b.glow, b.glass, b.light)


def two(*boxes):
    """both sides of these +X boxes, parents first"""
    return [q for b in boxes for q in (mirror(b), b)]


# ================================================================ painting by position
def rnd3(i, j, k, seed=0):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 144269) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0x1000000


def noise(x, y, z, cell=2.0, seed=0):
    """smooth 3D noise 0..1"""
    x, y, z = x / cell, y / cell, z / cell
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    a, b, c = (smooth(v) for v in (x - i, y - j, z - k))
    v = 0.0
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                v += rnd3(i + di, j + dj, k + dk, seed) * (a if di else 1 - a) * (b if dj else 1 - b) * (c if dk else 1 - c)
    return v


def cells(x, y, z, cell=3.0, seed=0):
    """3D shards: the number 0..1 of the shard this point is in"""
    x, y, z = x / cell, y / cell, z / cell
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    best = []
    for a in range(i - 1, i + 2):
        for b in range(j - 1, j + 2):
            for c in range(k - 1, k + 2):
                p = (a + rnd3(a, b, c, seed + 1), b + rnd3(a, b, c, seed + 2), c + rnd3(a, b, c, seed + 3))
                best.append((math.dist(p, (x, y, z)), rnd3(a, b, c, seed + 4)))
    return min(best)[1]


def cracks(c, b, cell=3.0, seed=0):
    """the pixels where one 3D shard meets the next: thin lines that run on round every corner and box"""
    ids = {(i, j): cells(*place(b, c.face, i, j, c.w, c.h), cell, seed) for j in range(c.h + 1) for i in range(c.w + 1)}
    return {(i, j) for j in range(c.h) for i in range(c.w) if ids[(i, j)] != ids[(i + 1, j)] or ids[(i, j)] != ids[(i, j + 1)]}


def place(b, face, i, j, w, h):
    """creature-space position (at rest) of the middle of a pixel"""
    o = face_point(b, face, (i + 0.5) / w, (j + 0.5) / h)
    return b.joint[0] + o[0], b.joint[1] + o[1], b.joint[2] + o[2]


def skin(c, b, fn):
    """fn(x, y, z, i, j) -> a colour, (colour, True) to keep it unshaded, or None to leave the pixel"""
    for j in range(c.h):
        for i in range(c.w):
            if b.mask and b.mask[j][i] == ".":
                continue
            r = fn(*place(b, c.face, i, j, c.w, c.h), i, j)
            if r is not None:
                c.put(i, j, r[0] if isinstance(r[0], tuple) else r, isinstance(r[0], tuple))


def on(b, i, j):
    return 0 <= j < len(b.mask) and 0 <= i < len(b.mask[0]) and b.mask[j][i] != "."


def outline(c, b, col, bright=False, width=1):
    for j in range(c.h):
        for i in range(c.w):
            if on(b, i, j) and any(not on(b, i + p * q, j + r * q) for q in range(1, width + 1) for p, r in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                c.put(i, j, col, bright)


def frame(c, hi, lo):
    """a raised plate: lit top and front edge, dark lower and back edge"""
    c.col(-1, lo)
    c.row(-1, lo)
    c.col(0, hi)
    c.row(0, hi)


def rivets(c, light, dark, every=4, inset=1):
    for i in range(inset, c.w - inset, every):
        for j in (inset, c.h - 1 - inset):
            c.put(i, j, light)
            if j + 1 < c.h - 1:
                c.put(i, j + 1, dark)
    for j in range(inset + every, c.h - 1 - inset, every):
        for i in (inset, c.w - 1 - inset):
            c.put(i, j, light)
            if j + 1 < c.h - 1:
                c.put(i, j + 1, dark)


GREEK = ["######", ".....#", ".###.#", ".#...#", ".#####"]


def greek(c, j, col, start=0, i0=0, i1=None, rows=GREEK, bright=False):
    """a Greek key band, five pixels high"""
    for i in range(i0, c.w if i1 is None else i1):
        for k, r in enumerate(rows):
            if r[(i + start) % len(r)] == "#":
                c.put(i, j + k, col, bright)


def spun(turns, t):
    """an endless spin for a cycle (starts and ends on 0)"""
    a = (turns * t) % 1.0
    return TAU * (a if a < 0.5 else a - 1.0) if 1e-9 < a < 1 - 1e-9 else 0.0


def pal(top, back, belly, hi, **kw):
    return {"mouth": (96, 16, 34), "tooth": (255, 250, 232), "top": top, "back": back, "belly": belly, "hi": hi, "lid": back, **kw}


# ================================================================ BRONZE TALOS CRAB: a clockwork giant with a forge hammer
CORE = (16, 232, 205)


def talos():
    b = [
        Box("Body", (0, 3.0, 0), (0, 3.75, 0.3), (8.67, 3.0, 6.67)),
        Box("Dome", (0, 5.2, 0.5), (0, 5.75, 0.6), (6.67, 1.33, 5.33), "Body"),
        flat("Ring", "top", 6.6, [ball(0, -0.6, 2.0)], (0, 6.4, -0.6), 0.67, "Dome", cut=[ball(0, -0.6, 1.15)]),
        Box("Core", (0, 6.4, -0.6), (0, 6.6, -0.6), (2.33, 1.0, 2.33), "Dome", glow=CORE, light=20),
        flat("Gear1", "front", 2.2, [gear(-1.5, 7.3, 3.4, 9, 0.5, 4)], (-1.5, 7.3, 2.2), 1.0, "Dome"),
        flat("Gear2", "front", 2.2, [gear(2.75, 6.9, 1.9, 6, 0.4)], (2.75, 6.9, 2.2), 0.8, "Dome"),
        Box("Head", (0, 4.2, -2.6), (0, 4.0, -3.7), (5.33, 2.33, 1.67), "Body"),
        Box("Jaw", (0, 2.95, -2.8), (0, 2.45, -3.75), (4.67, 1.0, 2.0), "Head"),
    ]
    b += eye_cubes(1.95, 5.95, -3.3, "Head", 5, 5, 5)
    # the hammer arm on the right, a riveted pincer on the left
    b += [
        Box("ArmR", (3.9, 3.7, -2.2), (4.4, 3.7, -3.9), (2.0, 2.0, 3.67), "Body"),
        Box("ForeR", (4.4, 3.7, -5.4), (4.4, 3.7, -6.7), (1.0, 1.0, 3.67), "ArmR"),
        Box("Hammer", (4.4, 3.7, -8.2), (4.4, 3.7, -9.6), (3.33, 4.0, 3.33), "ForeR"),
        Box("HamT", (4.4, 5.6, -9.6), (4.4, 6.3, -9.6), (4.33, 1.67, 4.33), "Hammer"),
        Box("HamB", (4.4, 1.8, -9.6), (4.4, 1.1, -9.6), (4.33, 1.67, 4.33), "Hammer"),
        Box("ArmL", (-3.9, 3.7, -2.2), (-4.4, 3.7, -3.9), (2.0, 2.0, 3.67), "Body"),
        flat("ClawL", "side", -4.4, [[(-5.1, 2.4), (-5.1, 5.0), (-6.6, 6.2), (-9.0, 6.4), (-11.0, 5.4), (-11.7, 3.9), (-10.3, 4.5), (-8.8, 4.2), (-7.9, 3.6), (-7.6, 2.0), (-6.2, 1.8)]],
             (-4.4, 3.7, -5.4), 1.67, "ArmL"),
        flat("ThumbL", "side", -4.4, [[(-7.0, 3.4), (-7.0, 1.4), (-9.2, 0.9), (-11.0, 1.9), (-11.6, 3.4), (-10.2, 2.7), (-8.6, 2.9)]], (-4.4, 2.6, -7.2), 1.0, "ClawL"),
    ]
    b += two(flat("HubR", "side", 4.75, [gear(-1.9, 3.9, 1.6, 6, 0.35)], (4.75, 3.9, -1.9), 0.5, "Body"),
             Box("PipeR", (2.4, 6.2, 3.0), (2.4, 7.2, 3.0), (1.0, 3.0, 1.0), "Dome"))
    for k, z in enumerate((-0.9, 1.4, 3.3)):
        b += two(Box(f"Leg{k + 1}R", (3.9, 3.3, z), (6.0, 3.5, z), (4.33, 1.2, 1.2), "Body"),
                 flat(f"Foot{k + 1}R", "front", z, [[(7.2, 4.4), (8.6, 4.6), (9.8, 2.8), (10.1, 0), (9.4, 0), (8.6, 2.2), (7.3, 2.8)]], (7.9, 3.6, z), 0.9, f"Leg{k + 1}R"))
    return b


def paint_talos(c, box, P):
    b = P["_b"][box]
    base, dark, hi, green, gold = P["top"], P["back"], P["hi"], P["green"], P["gold"]

    def metal(x, y, z, i, j):  # old bronze: broad soft patches, green where water sits
        n = noise(abs(x), y, z, 1.6, 3)
        g = noise(abs(x), y, z, 2.4, 9)
        if g > 0.72 and (i + j) % 2 == 0 or g > 0.77:
            return green
        return mix(base, hi, 0.22) if n > 0.62 else mix(base, dark, 0.22) if n < 0.36 else base
    skin(c, b, metal)
    if box.startswith("Eye"):
        c.fill(P["iron"])
        c.row(0, gold)
        c.row(-1, dark)
        return
    if box in ("Body", "Dome", "Hammer", "ArmR", "ArmL"):
        frame(c, hi, dark)
        rivets(c, gold, dark, 6 if box in ("Body", "Dome") else 7 if box == "Hammer" else 4)
    if box == "Body":
        if c.side:
            c.rect(4, 6, c.w - 6, 1, dark)  # vent slots with the core light behind them
            for i in range(9, c.w - 3, 3):
                c.rect(i, 3, 1, 3, P["iron"])
                c.rect(i + 1, 3, 1, 3, P["core"], True)
        elif c.face == "bottom":
            c.fill(P["iron"])
            rivets(c, base, BLACK, 5)
        elif c.face == "back":
            c.rect(6, 2, c.w - 12, 5, P["iron"])
            for i in range(7, c.w - 7, 2):
                c.rect(i, 3, 1, 3, P["core"], True)
    elif box == "Dome":
        if c.face == "top":
            for k in (4, c.w - 5):
                c.col(k, dark)
                c.col(k + 1 if k < c.w / 2 else k - 1, hi)
    elif box == "Ring":
        c.fill(gold)
        outline(c, b, P["gold2"])
        for a in range(8):
            c.put(round(5.5 + 4.6 * math.cos(a * PI / 4)), round(5.5 + 4.6 * math.sin(a * PI / 4)), P["iron"])
    elif box.startswith("Gear") or box.startswith("Hub"):
        big = box == "Gear1"
        c.fill(gold if big else P["copper"])
        edge_light(c, b, (255, 240, 160) if big else (255, 170, 120), P["gold2"] if big else dark)
        skin(c, b, lambda x, y, z, i, j: (P["gold2"] if big else dark) if 1.0 < math.hypot((x if box[0] == "G" else z) - (b.joint[0] if box[0] == "G" else b.joint[2]), y - b.joint[1]) < 1.35 else None)
    elif box == "Head":
        frame(c, hi, dark)
        if c.face == "front":  # the smith god's brow and moustache of riveted plate
            m = c.w // 2
            c.rect(0, 0, c.w, 2, gold)
            c.rect(m - 1, 1, 2, 5, gold)
            c.rect(2, 5, c.w - 4, 2, P["iron"])
            for i in range(3, c.w - 3, 2):
                c.rect(i, 5, 1, 2, P["core"], True)
            c.rect(m - 1, 5, 2, 2, gold)
    elif box == "Jaw":
        c.fill(dark)
        if c.face not in ("top", "bottom"):
            c.row(0, gold)
            c.stripes(P["iron"], 3, 1, start=0, j0=0, j1=2)
        elif c.face == "top":
            c.fill(P["core"])
    elif box.startswith("Ham"):
        if box == "Hammer":
            if c.face != "bottom" and c.face != "top":  # a glowing rune
                m, n = c.w // 2, c.h // 2
                for q in range(-3, 4):
                    c.put(m + q if q < 1 else m + q - 0, n - abs(q) + 1, P["core"], True)
                c.rect(m, n - 3, 1, 7, P["core"], True)
        else:
            c.fill(P["iron"])
            frame(c, P["iron2"], BLACK)
            if c.face in ("left", "right", "front", "back"):
                c.row(1 if box == "HamB" else c.h - 2, gold)
                c.row(2 if box == "HamB" else c.h - 3, gold)
                rivets(c, P["iron2"], BLACK, 5, 1)
    elif box == "ForeR":
        c.fill(P["iron"])
        for k in range(0, max(c.w, c.h), 3):
            (c.row if c.face in ("top", "bottom") else c.col)(min(k, (c.h if c.face in ("top", "bottom") else c.w) - 1), P["iron2"])
    elif box in ("ClawL", "ThumbL"):
        edge_light(c, b, hi, dark)
        skin(c, b, lambda x, y, z, i, j: P["iron"] if z < -10.4 else gold if (box == "ClawL" and abs(z + 6.2) < 0.34) else None)
        if box == "ClawL":
            for i, j in ((8, 3), (12, 4), (16, 5)):
                c.put(i, j, gold)
    elif box.startswith("Pipe"):
        c.fill(P["iron"])
        if c.face == "top":
            c.rect(0, 0, 3, 3, BLACK)
        elif c.face != "bottom":
            c.rect(0, 0, 3, 2, gold)
            c.row(4, P["iron2"])
    elif box.startswith("Leg"):  # pistons: a bright rod between two dark sleeves
        out = (lambda i: i if box.endswith("R") else c.w - 1 - i) if c.face not in ("left", "right") else None
        if out:
            for i in range(c.w):
                q = out(i)
                c.col(i, dark if q < 3 or q == 9 else P["steel"] if 4 < q < 9 else gold if q in (3, 4) else base)
                if 4 < q < 9:
                    c.put(i, 0, (255, 246, 226))
                    c.put(i, -1, P["gold2"])
    elif box.startswith("Foot"):
        skin(c, b, lambda x, y, z, i, j: P["iron"] if y < 1.2 else gold if y < 1.6 else None)
        edge_light(c, b, hi, None)


# ================================================================ MARBLE TURTLE: an old philosopher with a temple on his back
LAUREL = [
    "..........##.",
    "......##.###.",
    "..##.###.##.#",
    ".###.##.#####",
    "###.########.",
    "..########...",
    "#####........",
]
COLUMNS = ["####.####.####.####"] + [".##...##...##...##."] * 9 + ["####.####.####.####"]
BROKEN = ["####.####......####"] + [".##...##........##."] * 5 + [".##...##...#....##."] + [".##...##...##...##."] * 3 + ["####.####.####.####"]
COLUMNS_SIDE = ["####.####.####"] + [".##...##...##."] * 9 + ["####.####.####"]


def turtle():
    z0 = 0.8
    b = [
        Box("Body", (0, 2.6, 0), (0, 3.0, z0), (10.0, 2.33, 12.0)),
        Box("Shell", (0, 4.2, z0), (0, 4.9, z0), (8.67, 1.67, 10.67), "Body"),
        Box("Step", (0, 5.7, z0), (0, 6.0, z0), (7.67, 0.67, 9.67), "Shell"),
        Box("ColF", (0, 6.3, z0 - 4), (0, 6.33 + 11 / 6, z0 - 4), parent="Shell", mask=COLUMNS, plane="front", thick=0.67),
        Box("ColB", (0, 6.3, z0 + 4), (0, 6.33 + 11 / 6, z0 + 4), parent="Shell", mask=BROKEN, plane="front", thick=0.67),
        Box("ColL", (-2.83, 6.3, z0), (-2.83, 6.33 + 11 / 6, z0), parent="Shell", mask=COLUMNS_SIDE, thick=0.67),
        Box("ColR", (2.83, 6.3, z0), (2.83, 6.33 + 11 / 6, z0), parent="Shell", mask=COLUMNS_SIDE, thick=0.67),
        Box("Arch", (0, 10.0, z0), (0, 10.5, z0), (7.0, 1.0, 9.0), "Shell"),
        flat("Roof", "front", z0, [[(-4.2, 11.0), (-4.2, 11.4), (0, 13.7), (4.2, 11.4), (4.2, 11.0)]], (0, 11.0, z0), 10.0, "Arch"),
        flat("Sun", "front", z0 - 4.6, [ball(0, 14.4, 1.05)] + [stroke([(0, 14.4), (1.9 * math.sin(a * PI / 4), 14.4 + 1.9 * math.cos(a * PI / 4))], 0.45) for a in range(-3, 4)], (0, 13.6, z0 - 4.6), 0.67, "Roof"),
        Box("Bowl", (0, 6.3, z0), (0, 6.8, z0), (2.0, 1.0, 2.0), "Shell"),
        flat("Flame", "side", 0, [[(z0 - 0.9, 7.2), (z0 - 1.0, 8.0), (z0 - 0.4, 8.7), (z0 - 0.3, 9.7), (z0 + 0.4, 8.9), (z0 + 0.7, 9.2), (z0 + 1.0, 8.0), (z0 + 0.8, 7.2)]], (0, 7.2, z0), 1.67, "Bowl", glow=(255, 140, 20), light=22),
        Box("Neck", (0, 3.6, -4.9), (0, 3.8, -6.0), (3.0, 2.67, 3.33), "Body"),
        Box("Head", (0, 4.2, -7.2), (0, 5.4, -9.2), (5.33, 4.33, 4.67), "Neck"),
        Box("Brow", (0, 7.2, -10.0), (0, 7.05, -10.4), (6.0, 0.8, 3.0), "Head"),
        Box("Beak", (0, 4.6, -11.4), (0, 4.45, -11.9), (2.67, 2.67, 1.33), "Head"),
        Box("Jaw", (0, 3.2, -7.6), (0, 2.85, -9.7), (4.33, 0.8, 4.67), "Head"),
        flat("Beard", "front", -11.4, [[(-1.8, 3.2), (-2.0, 1.9), (-1.2, 1.3), (-1.0, 0.5), (0, 0.0), (1.0, 0.5), (1.2, 1.3), (2.0, 1.9), (1.8, 3.2)]], (0, 2.9, -11.0), 1.33, "Jaw"),
        Box("Tail", (0, 2.8, 6.6), (0, 2.8, 7.7), (1.67, 1.33, 2.33), "Body"),
    ]
    b += two(Box("LaurelR", (2.8, 6.4, -8.4), (2.9, 7.6, -8.6), parent="Head", mask=LAUREL, thick=0.5),
             flat("FlipR", "top", 2.7, [[(4.4, -4.6), (4.4, -1.2), (7.2, -0.8), (8.6, -2.4), (8.3, -4.8), (6.2, -5.4)]], (4.7, 2.7, -3.0), 1.2, "Body"),
             flat("PawR", "top", 2.7, [[(7.7, -4.8), (7.4, -1.4), (9.6, 0.4), (11.6, 3.0), (12.4, 2.6), (12.0, 0.0), (10.8, -2.6), (9.4, -4.4)]], (8.0, 2.7, -3.0), 0.9, "FlipR"),
             flat("BackR", "top", 2.5, [[(4.2, 4.2), (4.4, 6.6), (6.4, 8.6), (8.0, 9.0), (8.6, 7.6), (7.0, 5.2)]], (4.6, 2.5, 5.4), 0.9, "Body"))
    return b


def paint_turtle(c, box, P):
    b = P["_b"][box]
    white, vein, shade, gold = P["top"], P["vein"], P["back"], P["gold"]
    seams = box in ("Body", "Shell", "Head", "FlipR", "FlipL", "PawR", "PawL", "BackR", "BackL", "Neck", "Beak")

    mended = cracks(c, b, 4.4, 5) if seams else ()

    def marble(x, y, z, i, j):
        if (i, j) in mended:  # broken once and mended with gold
            return gold, True
        if (i, j - 1) in mended:
            return shade
        n = noise(x + z * 0.6, y * 1.5, z - x * 0.5, 2.2, 11)
        return vein if abs(n - 0.5) < 0.035 else mix(white, shade, 0.30) if n > 0.68 else white
    skin(c, b, marble)
    if box in ("Body", "Shell", "Step"):
        if c.face not in ("top", "bottom"):
            c.row(0, P["hi"])
            c.row(-1, shade)
        if box == "Shell" and c.face not in ("top", "bottom"):
            c.row(-1, gold)
        if box == "Body" and c.face not in ("top", "bottom"):  # moss creeping up from the water line
            for i in range(c.w):
                k = int(4.6 * noise(i, 0, 5 if c.side else 9, 2.4, 21) - 0.4)
                for j in range(k):
                    c.put(i, c.h - 1 - j, P["moss"] if (i + j) % 3 else P["moss2"])
        if box == "Shell" and c.face not in ("top", "bottom"):  # ivy hanging over the edge
            for i in range(c.w):
                k = int(12.0 * noise(i, 0, 25 if c.side else 39, 3.6, 27) - 5.2)
                for j in range(k):
                    c.put(i, j, P["moss2"] if (i * 2 + j) % 3 == 0 else P["moss"])
        if box == "Step":
            c.fill(white)
            c.row(-1, shade)
            if c.face == "top":
                c.stripes(vein, 4, 1)
                c.stripes(vein, 4, 1, vertical=False)
    elif box.startswith("Col"):
        c.fill(white)
        for i in range(c.w):
            full = [r[i] for r in b.mask]
            if full[4] == "#":  # fluting: a lit and a shaded stripe down every shaft
                first = i == 0 or b.mask[4][i - 1] == "."
                for j in range(1, c.h - 1):
                    c.put(i, j, P["hi"] if first else shade)
        c.row(0, gold)
        c.row(-1, mix(gold, shade, 0.3))
    elif box == "Arch":
        c.fill(P["frieze"])
        if c.face not in ("top", "bottom"):
            c.row(0, gold)
            c.row(-1, gold)
            for i in range(0, c.w, 2):
                c.put(i, 1, white)
    elif box == "Roof":
        for j in range(c.h):
            c.row(j, P["tile"] if j % 2 else P["tile2"])
        skin(c, b, lambda x, y, z, i, j: white if 11.25 < y < 13.4 - abs(x) * 0.62 else None)
        m = c.w // 2
        c.rect(m - 1, 4, 3, 3, gold)
        c.rect(m, 3, 1, 1, gold)
    elif box == "Sun":
        c.fill(gold)
        edge_light(c, b, (255, 240, 160), P["gold2"])
    elif box == "Bowl":
        c.fill(gold)
        c.row(-1, P["gold2"])
    elif box.startswith("Laurel"):
        c.fill(gold)
        edge_light(c, b, (255, 240, 160), P["gold2"])
    elif box == "Beard":  # carved curls
        for j in range(c.h):
            for i in range(c.w):
                k = (i + (1 if (j // 2) % 2 else 0)) % 4
                c.put(i, j, shade if k == 0 else P["hi"] if k == 2 else white)
        outline(c, b, mix(white, shade, 0.7))
    elif box == "Head":
        if c.face == "front":
            c.rect(0, 0, c.w, c.h, white)
            for i in (4, c.w - 5):
                c.rect(i, 9, 1, 3, shade)  # lines from the nose to the mouth
        elif c.side:
            c.rect(6, 5, 3, 1, shade)  # crow's feet
            c.rect(6, 7, 4, 1, shade)
        elif c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Brow":
        c.fill(P["hi"])
        if c.face not in ("top", "bottom"):
            c.row(-1, shade)
    elif box == "Beak":
        if c.face == "front":
            c.col(0, P["hi"])
            c.rect(2, 4, 1, 1, P["mouth"])
            c.rect(c.w - 3, 4, 1, 1, P["mouth"])
        if c.face not in ("top", "bottom"):
            c.row(-1, P["mouth"])
        if c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Jaw":
        c.fill(white)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(-1, shade)
    elif box[:-1] in ("Flip", "Paw", "Back"):
        outline(c, b, mix(white, shade, 0.55))


# ================================================================ GLADIATOR LOBSTER: stands up like a boxer behind his claw shield
FAN_MID = ["#####", "#####", "#####", "#####", "#####", "#####", ".###."]
FAN_SIDE = ["###.....", "#####...", "######..", "#######.", "########", "########", ".#######", "..#####.", "...###.."]


def gladiator():
    sx, sy = -3.5, 8.6  # middle of the shield
    b = [
        Box("Hips", (0, 3.2, 1.0), (0, 3.8, 2.4), (4.67, 2.67, 5.33)),
        Box("Torso", (0, 4.8, 0.6), (0, 7.3, -0.2), (5.33, 5.0, 3.67), "Hips"),
        Box("Skirt", (0, 5.0, -0.2), (0, 4.6, -0.2), (6.0, 1.67, 4.33), "Torso"),
        Box("Head", (0, 9.6, -0.4), (0, 11.2, -0.9), (4.33, 3.67, 4.0), "Torso"),
        Box("Helm", (0, 12.8, -0.6), (0, 13.5, -0.6), (4.67, 2.0, 4.67), "Head"),
        Box("Brim", (0, 12.8, -0.6), (0, 12.85, -0.6), (6.33, 0.67, 5.67), "Head"),
        Box("Mouth", (0, 9.9, -2.4), (0, 9.4, -2.7), parent="Head", mask=["#.##.#", "#.##.#", "#.##.#", "..#..."], plane="front", thick=0.67),
        flat("Plume", "side", 0, [[(-3.0, 14.2), (-3.9, 15.3), (-3.9, 16.6), (-3.0, 17.9), (-1.2, 18.9), (0.6, 19.2), (1.8, 19.0), (1.8, 14.2)]], (0, 14.4, -0.4), 1.33, "Helm"),
        flat("PlumeB", "side", 0, [[(1.5, 19.0), (3.4, 18.2), (4.9, 16.4), (5.8, 13.8), (6.6, 10.6), (5.4, 10.2), (4.2, 12.0), (3.0, 13.8), (1.5, 14.4)]], (0, 16.4, 1.7), 1.0, "Plume"),
        Box("ArmR", (3.0, 8.6, -0.4), (3.5, 8.6, -2.1), (1.67, 1.67, 4.0), "Torso"),
        Box("PadR", (3.2, 9.0, -0.6), (3.75, 9.2, -0.5), (2.67, 2.33, 3.33), "ArmR"),
        Box("ForeR", (3.5, 8.6, -3.8), (3.5, 8.6, -5.2), (1.67, 1.67, 3.33), "ArmR"),
        flat("ClawR", "side", 3.5, [[(-6.4, 7.4), (-6.4, 9.8), (-7.6, 10.8), (-9.4, 10.6), (-10.6, 9.4), (-9.6, 9.3), (-8.4, 8.9), (-8.4, 8.4), (-9.6, 8.0), (-10.6, 7.8), (-9.4, 6.7), (-7.6, 6.5)]],
             (3.5, 8.6, -6.6), 2.0, "ForeR"),
        flat("Sword", "side", 3.5, [[(-10.0, 10.6), (-10.0, 17.0), (-9.2, 18.4), (-8.4, 17.0), (-8.4, 10.6)], [(-11.0, 9.9), (-11.0, 10.7), (-7.4, 10.7), (-7.4, 9.9)], [(-9.6, 6.4), (-9.6, 10), (-8.7, 10), (-8.7, 6.4)], ball(-9.17, 5.9, 0.75)],
             (3.5, 8.6, -9.2), 0.67, "ClawR"),
    ]
    b += [Box("ArmL", (-3.0, 8.6, -0.4), (-3.5, 8.6, -2.1), (1.67, 1.67, 4.0), "Torso"), Box("PadL", (-3.2, 9.0, -0.6), (-3.75, 9.2, -0.5), (2.67, 2.33, 3.33), "ArmL"),
          Box("ForeL", (-3.5, 8.6, -3.8), (-3.5, 8.6, -5.2), (1.67, 1.67, 3.33), "ArmL"),
          flat("Shield", "front", -7.2, [ball(sx, sy, 3.7), stroke([(sx - 2.7, sy + 1.8), (sx - 2.6, sy + 4.0), (sx - 1.1, sy + 5.7)], 2.2, 0.5), stroke([(sx + 2.7, sy + 1.8), (sx + 2.6, sy + 4.0), (sx + 1.1, sy + 5.7)], 2.2, 0.5)],
               (sx, sy, -6.7), 0.67, "ForeL"),
          Box("Boss", (sx, sy, -7.4), (sx, sy, -7.8), (2.0, 2.0, 1.0), "Shield")]
    b += two(flat("AntR", "side", 1.4, [stroke([(-2.5, 10.6), (-4.6, 11.0), (-6.4, 12.8), (-7.0, 15.4), (-6.2, 18.0)], 0.55, 0.3)], (1.4, 10.6, -2.6), 0.33, "Head"))
    for k, z in enumerate((0.8, 2.6, 4.4)):
        b += two(flat(f"Leg{k + 1}R", "front", z, [[(2.0, 2.9), (2.2, 4.3), (4.4, 5.4), (5.6, 5.0), (7.2, 0.0), (6.4, 0.0), (4.7, 3.8), (3.4, 3.2)]], (2.2, 3.5, z), 0.8, "Hips"))
    b += [
        Box("Tail1", (0, 4.2, 4.7), (0, 3.8, 6.1), (4.0, 2.33, 3.33), "Hips"),
        Box("Tail2", (0, 4.0, 7.5), (0, 3.7, 8.8), (3.33, 2.0, 3.0), "Tail1"),
        Box("Tail3", (0, 3.9, 10.0), (0, 3.6, 11.0), (2.67, 1.67, 2.33), "Tail2"),
        Box("Fan", (0, 3.6, 12.0), (0, 3.6, 13.1), parent="Tail3", mask=FAN_MID, plane="top", thick=0.6),
    ]
    b += two(Box("FanR", (0.7, 3.55, 12.0), (1.95, 3.55, 13.2), parent="Tail3", mask=FAN_SIDE, plane="top", thick=0.4))
    return b


def paint_gladiator(c, box, P):
    b = P["_b"][box]
    P = {**P, "plume4": (255, 96, 90)}
    red, dark, pale, hi, gold, gold2, steel = P["top"], P["back"], P["belly"], P["hi"], P["gold"], P["gold2"], P["steel"]
    c.fill(red)

    def lobster(x, y, z, i, j):
        return hi if noise(abs(x), y, z, 0.9, 5) > 0.70 else dark if noise(abs(x), y, z, 1.3, 8) < 0.24 else red
    skin(c, b, lobster)
    if box == "Torso":
        if c.face == "back":
            for k in range(2, c.h, 4):
                c.row(k, dark)
                c.row(k + 1, hi)
        else:  # a bronze muscle breastplate
            c.fill(gold)
            c.row(0, (255, 236, 150))
            if c.face == "front":
                m = c.w // 2
                c.rect(m, 1, 1, c.h - 1, gold2)
                for sg in (-1, 1):
                    x0 = m + 2 if sg > 0 else m - 6
                    c.rect(x0, 5, 5, 1, gold2)      # chest
                    c.rect(x0 + (4 if sg > 0 else 0), 3, 1, 2, gold2)
                    c.rect(x0 + 1, 2, 2, 1, (255, 236, 150))
                    for k in (8, 11):
                        c.rect(m + 1 if sg > 0 else m - 3, k, 3, 1, gold2)  # stomach
            elif c.side:
                c.rect(c.w - 4, 0, 4, c.h, red)
                c.rect(c.w - 5, 0, 1, c.h, gold2)
            c.row(-1, gold2)
    elif box == "Skirt":  # leather strips with brass studs
        c.fill(P["leather"])
        if c.face not in ("top", "bottom"):
            for i in range(0, c.w, 3):
                c.col(i, P["leather2"])
                c.put(i + 1, 3, gold)
                c.put(i + 2, 3, gold)
            c.row(0, gold)
            c.row(1, gold2)
    elif box == "Head":
        c.fill(red)
        if c.face == "front" or c.side:
            c.rect(0, 0, c.w, 1, dark)  # shadow under the brim
            if c.side:  # cheek guard
                c.rect(5, 0, 5, c.h - 1, gold)
                c.rect(5, 0, 1, c.h - 1, (255, 236, 150))
                c.rect(9, 0, 1, c.h - 1, gold2)
                c.rect(5, c.h - 2, 5, 1, gold2)
            else:
                m = c.w // 2
                c.rect(0, 7, 2, 4, gold)
                c.rect(c.w - 2, 7, 2, 4, gold)
                c.rect(m - 3, 8, 7, 2, P["mouth"])
                for i in (m - 3, m - 1, m + 1, m + 3):
                    c.put(i, 8, P["tooth"], True)
        elif c.face == "bottom":
            c.fill(pale)
    elif box == "Helm":
        c.fill(gold)
        frame(c, (255, 236, 150), gold2)
        if c.face == "front":
            m = c.w // 2
            c.rect(m - 1, 0, 3, c.h, gold2)
            c.rect(m, 0, 1, c.h, (255, 236, 150))
        elif c.side:
            c.art(["..g..", ".g.g.", "g...g", ".g.g.", "..g.."], 4, 0)
    elif box == "Brim":
        c.fill(gold)
        if c.face == "bottom":
            c.fill(gold2)
        elif c.face == "top":
            c.border((255, 236, 150))
        else:
            c.row(-1, gold2)
    elif box in ("Plume", "PlumeB"):  # stiff red bristles, bound in gold at the root
        skin(c, b, lambda x, y, z, i, j: (P["plume2"] if int(math.atan2(y - 13.0, z - 0.6) * 7.5 + 40) % 2 else P["plume"]) if math.hypot(z - 0.6, y - 13.0) > 2.1 else gold)
        skin(c, b, lambda x, y, z, i, j: gold if y < 14.7 and z < 2 else P["plume4"] if math.hypot(z - 0.6, y - 13.0) > 5.4 and (i + j) % 3 == 0 else None)
    elif box.startswith("Pad"):
        c.fill(gold)
        frame(c, (255, 236, 150), gold2)
        if c.face != "bottom":
            c.row(3, gold2)
            c.row(5, gold2)
    elif box.startswith("Arm") or box.startswith("Fore"):
        if box == "ForeR":  # the padded sword sleeve
            c.fill(P["leather"])
            for k in range(0, 12, 2):
                if c.face in ("top", "bottom"):
                    c.row(min(k, c.h - 1), P["leather2"])
                elif c.side:
                    c.col(min(k, c.w - 1), P["leather2"])
    elif box == "ClawR":
        edge_light(c, b, hi, dark)
        skin(c, b, lambda x, y, z, i, j: P["tip"] if z < -9.7 else gold if z > -7.0 else None)
    elif box == "Sword":
        c.fill(steel)
        skin(c, b, lambda x, y, z, i, j: (gold if y < 6.8 or 9.8 < y < 10.8 else P["leather"]) if y < 10.8 else ((255, 255, 255), True) if z < -9.5 else P["steel2"] if abs(z + 9.17) < 0.2 else steel)
    elif box == "Shield":
        cx, cy = -3.5, 8.6

        def disc(x, y, z, i, j):
            d, a = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx)
            if d > 3.75:
                return P["tip"] if d > 5.0 else red  # the claw tips show above the rim
            if d > 3.05:
                return gold if (a * 12 / TAU) % 1 < 0.72 else gold2
            if d > 2.7:
                return gold2
            return P["cloth"] if (a * 8 / TAU) % 1 < 0.5 else pale
        skin(c, b, disc)
        if c.face == "back":
            skin(c, b, lambda x, y, z, i, j: P["leather"] if math.hypot(x - cx, y - cy) < 3.0 else None)
    elif box == "Boss":
        c.fill(gold)
        frame(c, (255, 236, 150), gold2)
    elif box.startswith("Ant"):
        skin(c, b, lambda x, y, z, i, j: pale if int(y * 1.5) % 2 else red)
    elif box == "Mouth":
        c.fill(pale)
    elif box.startswith("Leg"):
        skin(c, b, lambda x, y, z, i, j: P["tip"] if y < 1.0 else gold if 1.0 <= y < 1.5 else gold if abs(abs(x) - 4.5) < 0.35 else None)
        edge_light(c, b, hi, None)
    elif box in ("Tail1", "Tail2", "Tail3"):  # banded armour
        if c.face in ("top", "left", "right"):
            n = c.h if c.face == "top" else c.w
            for k in range(n):
                q = (k % 5)
                col = (255, 236, 150) if q == 0 else gold if q < 2 else gold2 if q == 2 else red
                (c.row if c.face == "top" else c.col)(k, col)
        if c.side:
            c.row(-1, pale)
        if c.face == "bottom":
            c.fill(pale)
    elif box.startswith("Fan"):
        for i in range(1, c.w, 3):
            c.col(i, dark)
        skin(c, b, lambda x, y, z, i, j: gold if not on(b, i, j + 1) else hi if not on(b, i, j + 2) else None)
    elif box == "Hips":
        c.countershade(red, pale, 0.75)
        if c.side:
            c.speckle(hi, 0.06)


# ================================================================ TRIDENT MARLIN: a sea king's fish with a golden trident for a bill
def marlin():
    y = 5.0

    def tip(x, z, r=1.0, l=2.0):
        return [(x - r, z + l), (x, z), (x + r, z + l), (x + 0.45, z + l * 0.8), (x - 0.45, z + l * 0.8)]
    side_tip = lambda z, r, l: [(z, y), (z + l, y + r), (z + l * 0.8, y + 0.34), (z + l * 0.8, y - 0.34), (z + l, y - r)]
    b = [
        Box("Body", (0, y, 0), (0, y, -0.3), (3.33, 5.0, 6.67)),
        Box("Collar", (0, y, -3.6), (0, y, -3.6), (4.0, 5.67, 1.0), "Body"),
        Box("Head", (0, y, -3.6), (0, y - 0.1, -5.2), (3.33, 4.67, 3.0), "Body"),
        Box("Snout", (0, y - 0.1, -6.6), (0, y - 0.2, -7.3), (2.33, 3.0, 1.67), "Head"),
        Box("Jaw", (0, 3.4, -4.6), (0, 2.85, -6.2), (2.33, 1.0, 3.67), "Head"),
        flat("Fork", "top", y, [[(-0.7, -7.6), (-0.7, -9.6), (0.7, -9.6), (0.7, -7.6)], [(-0.5, -9), (-0.5, -16.2), (0.5, -16.2), (0.5, -9)], tip(0, -18.0, 1.3, 2.6),
                                stroke([(-3.5, -14.4), (-3.5, -11.6), (-2.6, -9.9), (0, -9.3), (2.6, -9.9), (3.5, -11.6), (3.5, -14.4)], 1.0), tip(-3.5, -16.2, 1.2, 2.5), tip(3.5, -16.2, 1.2, 2.5)],
             (0, y, -7.8), 0.67, "Snout"),
        flat("Barb", "side", 0, [side_tip(-18.0, 1.3, 2.6), [(-16, y + 0.34), (-9.6, y + 0.6), (-8, y + 0.9), (-8, y - 0.9), (-9.6, y - 0.6), (-16, y - 0.34)]], (0, y, -7.8), 0.67, "Fork"),
        Box("Gem", (0, y, -9.0), (0, y, -9.4), (1.33, 1.33, 1.33), "Fork", glow=(0, 190, 255), light=14),
        flat("Sail1", "side", 0, [[(-3.0, y + 2), (-3.4, 9.0), (-3.0, 11.6), (-2.0, 13.2), (-1.4, 12.4), (-1.0, 13.8), (-0.2, 12.6), (0.3, 13.0), (0.4, y + 2)]], (0, 7.2, -1.4), 0.5, "Body"),
        flat("Sail2", "side", 0, [[(0.1, y + 2), (0.1, 12.6), (0.9, 11.0), (1.4, 11.6), (2.1, 9.8), (2.6, 10.2), (3.0, 8.9), (3.0, y + 2)]], (0, 7.2, 1.0), 0.5, "Body"),
        Box("Body2", (0, y, 2.8), (0, y, 4.6), (2.67, 4.0, 4.0), "Body"),
        flat("Sail3", "side", 0, [[(2.8, y + 1.6), (2.8, 8.9), (3.8, 8.2), (4.3, 8.6), (5.2, 7.7), (6.4, 7.3), (6.4, y + 1.6)]], (0, 6.8, 4.0), 0.5, "Body2"),
        flat("Anal", "side", 0, [[(3.4, 3.4), (4.9, 0.9), (5.9, 0.6), (5.4, 1.9), (6.2, 3.4)]], (0, 3.2, 4.4), 0.5, "Body2"),
        Box("Tail1", (0, y, 6.4), (0, y, 8.0), (2.0, 2.67, 3.67), "Body2"),
        Box("Tail2", (0, y, 9.6), (0, y, 10.7), (1.33, 1.67, 2.67), "Tail1"),
        flat("TailFin", "side", 0, [[(11.4, y + 0.8), (12.4, y + 3.0), (14.0, y + 5.6), (15.8, y + 7.0), (15.0, y + 4.2), (13.8, y + 1.6), (13.5, y), (13.8, y - 1.6), (15.0, y - 4.2), (15.8, y - 6.6), (14.0, y - 5.4), (12.4, y - 3.0), (11.4, y - 0.8)]],
             (0, y, 11.6), 0.67, "Tail2"),
    ]
    for q in ("Barb",):  # the two outer prongs get their own upright blades
        for sg, sd in ((-1, "L"), (1, "R")):
            b.append(flat("Barb" + sd, "side", sg * 3.5, [side_tip(-16.2, 1.2, 2.5)], (sg * 3.5, y, -11), 0.67, "Fork"))
    b += two(flat("PecR", "top", 3.6, [[(1.2, -2.8), (1.2, -1.0), (3.6, 0.6), (6.2, 3.4), (7.6, 4.4), (7.2, 2.4), (5.6, -0.4), (3.4, -2.4)]], (1.5, 3.6, -1.9), 0.5, "Body"),
             flat("VentR", "side", 0.8, [stroke([(-1.8, 2.8), (0.2, 1.4), (3.2, 0.9)], 0.7, 0.35)], (0.8, 2.8, -1.8), 0.33, "Body"))
    return b


def paint_marlin(c, box, P):
    b = P["_b"][box]
    top, back, belly, hi, gold, gold2 = P["top"], P["back"], P["belly"], P["hi"], P["gold"], P["gold2"]
    if box in ("Body", "Head", "Snout", "Body2", "Tail1", "Tail2"):
        def hide(x, y, z, i, j):
            edge = 3.4 + (0.33 if (i // 2) % 2 else 0) + max(0, z - 3) * 0.14
            if c.face == "bottom" or y < edge:
                return belly
            if y < edge + 0.34:
                return P["pink"]
            if c.face == "top" or y > 6.8 - max(0, z - 2) * 0.16:
                return back
            if box in ("Body", "Body2") and (z + 30) % 1.67 < 0.6 and y > 5.6 - max(0, z - 3) * 0.1:
                return hi
            return top
        skin(c, b, hide)
        if box in ("Body", "Body2") and c.side:  # a gold Greek key along the flank
            j0 = 8 if box == "Body" else 6
            c.rect(0, j0 - 1, c.w, 1, back)
            c.rect(0, j0, c.w, 5, back)
            greek(c, j0, gold, 0 if box == "Body" else 2)
        if box == "Tail2" and c.face not in ("front", "back"):
            along = c.row if c.face in ("top", "bottom") else c.col
            for k in (3, 4):
                along(k, gold)
            along(5, gold2)
    if box == "Head":
        if c.side:
            c.rect(c.w - 2, 2, 1, 9, back)
        if c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Snout":
        if c.face not in ("top", "bottom"):
            c.row(-1, P["mouth"])
            c.rect(0, 0, c.w, 2, gold)
        if c.face == "front":
            c.border(gold)
        if c.face == "bottom":
            c.fill(P["mouth"])
        if c.face == "top":
            c.fill(gold)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.teeth(0, P["tooth"], 2, 0)
    elif box == "Collar":
        c.fill(gold)
        frame(c, P["gold3"], gold2)
        if c.side:
            for j in range(3, c.h - 2, 5):
                c.rect(1, j, 1, 2, P["gem"], True)
        elif c.face == "top":
            c.rect(c.w // 2 - 1, 1, 2, 1, P["gem"], True)
    elif box in ("Fork", "Barb", "BarbL", "BarbR"):
        c.fill(gold)
        edge_light(c, b, P["gold3"], gold2)
        skin(c, b, lambda x, y, z, i, j: ((255, 250, 214), True) if z < (-16.8 if abs(x) < 1.6 else -15.0) else gold2 if -8.9 < z < -8.5 else None)
    elif box.startswith("Sail"):  # gold rays holding up a violet sail, darker towards the edge
        skin(c, b, lambda x, y, z, i, j: gold if (z + 30) % 1.34 < 0.36 else P["sail"] if y < 9.4 - max(0, z) * 0.4 or (i + j) % 2 and y < 10.6 - max(0, z) * 0.4 else P["sail2"])
        outline(c, b, back)
    elif box in ("TailFin", "Anal"):
        skin(c, b, lambda x, y, z, i, j: gold if abs(z - 11.6 - abs(y - 5) * 0.52) < 0.34 and box == "TailFin" else P["sail"] if (i + j) % 4 else P["sail2"])
        outline(c, b, back)
        if box == "TailFin":
            skin(c, b, lambda x, y, z, i, j: gold if abs(y - 5) > 5.2 else None)
    elif box.startswith("Pec"):
        c.fill(P["sail"])
        skin(c, b, lambda x, y, z, i, j: gold if abs(x) > 6.3 else P["sail2"] if (i + 2 * j) % 5 == 0 else None)
        outline(c, b, back)
    elif box.startswith("Vent"):
        c.fill(gold)


# ================================================================ MEDUSA JELLY: a stone gorgon's face with living snakes underneath
SNAKES = {"A": (1.9, -4.0), "B": (4.0, -1.9), "C": (4.0, 1.9), "D": (1.9, 4.0)}


def medusa():
    b = [
        Box("Bell", (0, 11.0, 0), (0, 12.6, 0), (9.33, 5.33, 9.33)),
        Box("Cap", (0, 15.0, 0), (0, 15.8, 0), (7.67, 1.67, 7.67), "Bell"),
        Box("Cap2", (0, 16.4, 0), (0, 17.0, 0), (5.0, 1.33, 5.0), "Cap"),
        Box("Rim", (0, 10.2, 0), (0, 9.8, 0), (10.67, 1.67, 10.67), "Bell"),
        Box("BrowR", (2.4, 14.0, -4.8), (2.5, 14.0, -5.1), (4.0, 1.33, 1.33), "Bell"),
        Box("BrowL", (-2.4, 14.0, -4.8), (-2.5, 14.0, -5.1), (4.0, 1.33, 1.33), "Bell"),
        Box("Nose", (0, 13.0, -4.8), (0, 12.4, -5.1), (1.33, 3.0, 1.33), "Bell"),
        Box("Jaw", (0, 9.9, -4.6), (0, 9.4, -5.6), (5.67, 1.33, 2.0), "Rim"),
        flat("Hair", "front", -3.4, [stroke([(-1.0, 14.6), (-1.6, 17.4), (-0.6, 18.8), (-1.4, 20.4)], 1.2, 1.0), stroke([(2.4, 14.6), (2.0, 17.2), (3.2, 18.4), (2.6, 19.8)], 1.2, 1.0),
                                       stroke([(-3.6, 14.4), (-4.6, 16.2), (-3.9, 17.6), (-5.2, 18.8)], 1.2, 1.0), stroke([(4.4, 14.2), (5.6, 15.4), (5.2, 16.8), (6.6, 17.6)], 1.1, 0.9),
                                       ball(-1.6, 20.5, 0.95), ball(2.4, 19.9, 0.95), ball(-5.5, 18.9, 0.95), ball(6.8, 17.7, 0.9)], (0, 15.0, -3.4), 1.0, "Cap"),
        Box("Core", (0, 9.2, 0), (0, 8.8, 0), (4.33, 1.33, 4.33), "Rim", glow=(130, 255, 30), light=22),
    ]
    for n, (x, z) in SNAKES.items():
        b += two(Box(f"Sn{n}1R", (x, 9.2, z), (x, 7.4, z), (1.67, 4.0, 1.67), "Rim"),
                 Box(f"Sn{n}2R", (x, 5.7, z), (x, 4.1, z), (1.33, 3.67, 1.33), f"Sn{n}1R"),
                 Box(f"Sn{n}3R", (x, 2.5, z), (x, 1.2, z - 0.1), (1.67, 2.67, 1.33), f"Sn{n}2R"))
    return b


def paint_medusa(c, box, P):
    b = P["_b"][box]
    stone, dark, hi, gold = P["top"], P["back"], P["hi"], P["gold"]
    if box.startswith("Sn"):  # a snake: zig-zag back, pale belly, a head with its own little eyes
        warm = (box[2] in "BD") != box.endswith("L")
        a, d, l = (P["snake"], P["snake2"], P["snake3"]) if warm else (P["asp"], P["asp2"], P["asp3"])
        c.fill(a)
        n = int(box[3])
        if c.face in ("left", "right", "back"):
            for j in range(c.h):
                q = (j + (0 if n == 1 else 1)) % 6
                m = c.w // 2
                w = 2 - abs(q - 3) if q > 1 else 0
                for i in range(c.w):
                    if q in (0,) or abs(i - m) < w and q in (2, 3, 4):
                        c.put(i, j, d)
        if c.face == "front":
            c.fill(l)
            for j in range(0, c.h, 2):
                c.row(j, mix(l, a, 0.45))
        if n == 3:
            if c.face == "front":  # the top of the head once the snake has curled forward? no: its throat
                c.fill(l)
            if c.side:
                c.rect(0, 3, c.w, 1, d)
                f = 1
                c.rect(f, 4, 2, 2, (255, 246, 120), True)
                c.put(f, 5, BLACK, True)
                c.rect(0, c.h - 1, c.w, 1, d)
            if c.face == "back":
                c.rect(1, 2, c.w - 2, 4, d)
            if c.face == "bottom":
                c.fill(a)
                c.rect(1, 1, c.w - 2, 1, (255, 60, 90), True)
        return

    def rock(x, y, z, i, j):
        n = noise(x, y, z, 1.7, 31)
        return mix(stone, hi, 0.5) if n > 0.66 else mix(stone, dark, 0.4) if n < 0.33 else stone
    skin(c, b, rock)
    split = cracks(c, b, 6.4, 17) if box in ("Bell", "Cap", "Cap2", "Rim") else ()
    for i, j in split:
        c.put(i, j, P["split"])
    if box in ("Bell", "Cap", "Cap2") and c.face not in ("top", "bottom"):
        c.row(0, hi)
    if box == "Bell":
        if c.face != "top" and c.face != "bottom":  # gold band of Greek key round the brow
            c.rect(0, 0, c.w, 1, gold)
            if c.face != "front":
                c.rect(0, 1, c.w, 5, dark)
                greek(c, 1, gold, i0=2, i1=c.w - 2)
                c.rect(0, 6, c.w, 1, gold)
        if c.face == "front":
            c.rect(2, 4, 10, 7, dark)  # deep eye sockets
            c.rect(c.w - 12, 4, 10, 7, dark)
            c.rect(3, 11, 7, 1, hi)
            c.rect(c.w - 10, 11, 7, 1, hi)
    elif box.startswith("Brow"):
        c.row(-1, dark)
        c.row(0, hi)
    elif box == "Nose":
        if c.face == "front":
            c.col(0, hi)
            c.rect(0, c.h - 2, 1, 1, dark)
            c.rect(c.w - 1, c.h - 2, 1, 1, dark)
    elif box == "Rim":
        if c.face not in ("top", "bottom"):
            c.row(0, gold)
            c.row(1, P["gold2"])
            for i in range(c.w):  # a scalloped jelly edge
                if i % 4 == 3:
                    c.rect(i, 3, 1, 2, dark)
            if c.face == "front":  # upper lip and fangs
                m = c.w // 2
                c.rect(m - 7, 3, 14, 2, P["mouth"])
                for i in range(m - 7, m + 7, 2):
                    c.put(i, 3, P["tooth"], True)
                for i in (m - 6, m + 5):
                    c.rect(i, 3, 1, 2, P["tooth"], True)
        elif c.face == "bottom":
            c.fill(P["under"])
            c.border(dark)
    elif box == "Jaw":
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(0, dark)
            if c.face == "front":
                for i in range(1, c.w - 1, 3):
                    c.put(i, 0, P["tooth"], True)
    elif box == "Hair":
        def hair(x, y, z, i, j):
            k = 1 if x < -2.8 or 1.2 < x < 4.0 and y > 14 else 0
            a, d = (P["snake"], P["snake2"]) if k else (P["asp"], P["asp2"])
            return d if (int(y * 1.5) % 3 == 0) else a
        skin(c, b, hair)
        for hx, hy in ((-1.6, 20.5), (2.4, 19.9), (-5.5, 18.9), (6.8, 17.7)):
            skin(c, b, lambda x, y, z, i, j: ((255, 246, 120), True) if abs(y - hy - 0.17) < 0.2 and 0.2 < abs(x - hx) < 0.6 else None)


# ================================================================ PHANTOM SHARK: half faded away, ragged fins, an eyepatch and an old harpoon
VEIL = (120, 255, 205, 0.45)


def phantom():
    y = 4.9
    fan = lambda *p: list(p)
    b = [
        Box("Body", (0, y, 0), (0, y, -1.2), (5.33, 5.0, 6.67)),
        Box("Head", (0, y, -4.2), (0, y + 0.4, -6.1), (5.67, 4.0, 4.33), "Body"),
        Box("Snout", (0, y + 0.5, -7.9), (0, y + 0.6, -9.2), (3.67, 2.67, 2.67), "Head"),
        Box("Jaw", (0, 3.2, -4.8), (0, 2.6, -7.2), (4.33, 1.0, 5.67), "Head"),
        Box("TeethU", (0, 4.0, -9.9), (0, 3.9, -9.9), parent="Head", mask=["#########", "#.##.##.#", "#..#..#.."], plane="front", thick=0.5),
        Box("TeethD", (0, 3.0, -9.6), (0, 3.4, -9.6), parent="Jaw", mask=["..#.#..#..", "#.#.##.#.#", "##########"], plane="front", thick=0.5),
        Box("Fire", (0, 3.6, -5.0), (0, 3.5, -5.6), (3.67, 1.0, 5.0), "Head", glow=(40, 255, 140), light=18),
        Box("EyeR", (2.5, 5.9, -7.4), (2.6, 5.9, -7.6), (1.67, 1.67, 2.0), "Head"),
        Box("Patch", (-2.5, 5.9, -7.4), (-2.6, 5.8, -7.6), (1.67, 2.33, 2.33), "Head"),
        Box("Body2", (0, y, 1.9), (0, y + 0.1, 3.7), (4.33, 4.0, 4.0), "Body"),
        Box("Tail1", (0, y, 5.4), (0, y + 0.2, 7.0), (3.0, 2.67, 3.33), "Body2", glass=(130, 236, 200, 0.25)),
        Box("Tail2", (0, y, 8.3), (0, y + 0.2, 9.6), (2.0, 1.67, 2.67), "Tail1", glass=(120, 246, 204, 0.4)),
        flat("TailFin", "side", 0, [[(10.2, y + 0.9), (12.2, 8.8), (14.2, 12.0), (15.4, 13.4), (15.0, 11.0), (15.8, 10.6), (14.6, 9.0), (15.0, 8.0), (13.4, 7.0), (13.8, 5.9), (12.6, 5.0), (13.4, 4.0), (12.9, 3.0), (13.6, 1.8), (12.2, 2.0), (11.4, 3.0), (10.2, y - 0.5)]],
             (0, y + 0.2, 10.6), 0.67, "Tail2", cut=[ball(13.2, 9.0, 0.45), ball(12.0, 6.4, 0.4)], glass=VEIL),
        # the back fin: a bony front edge with a torn sail behind it
        flat("Dorsal", "side", 0, [stroke([(-2.6, 7.2), (-1.4, 10.0), (0.4, 12.4)], 1.5, 0.7)], (0, 7.2, -1.2), 1.0, "Body"),
        flat("DorsalV", "side", 0, [[(-2.0, 7.2), (-0.8, 10.0), (0.7, 12.4), (1.6, 12.6), (1.2, 11.2), (2.2, 11.0), (1.6, 9.8), (2.8, 9.4), (2.2, 8.4), (3.2, 7.8), (2.8, 7.2)]], (0, 7.2, -1.2), 0.5, "Dorsal", cut=[ball(0.9, 10.4, 0.42), ball(1.3, 8.6, 0.42)], glass=VEIL),
        flat("Dorsal2", "side", 0, [[(4.0, 6.8), (4.8, 8.4), (6.2, 9.0), (5.6, 8.0), (6.6, 7.6), (5.8, 6.8)]], (0, 6.9, 4.6), 0.5, "Body2", glass=VEIL),
        # a harpoon that never slowed it down, with a scrap of rope and flag
        flat("Harpoon", "side", 1.3, [stroke([(1.0, 6.4), (4.4, 14.4)], 0.55), [(0.4, 7.2), (0.2, 8.6), (1.0, 8.2), (2.4, 8.0), (1.6, 6.8)]], (1.3, 7.0, 1.4), 0.5, "Body"),
        flat("Flag", "side", 1.3, [[(4.3, 14.2), (6.2, 14.0), (8.0, 14.6), (9.6, 13.8), (8.8, 12.9), (9.8, 12.2), (8.2, 11.9), (8.6, 10.8), (7.0, 11.4), (5.4, 10.6), (3.2, 11.2)]], (1.3, 12.6, 3.9), 0.33, "Harpoon", cut=[ball(6.6, 12.9, 0.45)]),
    ]
    b += two(flat("PecR", "top", 3.3, [stroke([(2.4, -3.4), (5.0, -2.2), (8.6, 1.4)], 1.7, 0.7)], (2.6, 3.4, -2.8), 0.8, "Body"),
             flat("PecVR", "top", 3.3, [[(2.4, -3.0), (5.0, -1.8), (8.8, 1.8), (8.4, 2.8), (7.6, 2.0), (7.4, 3.4), (6.4, 1.8), (6.0, 3.0), (5.0, 1.0), (4.2, 2.0), (3.6, 0.4), (2.4, 0.2)]], (2.6, 3.4, -2.8), 0.4, "PecR", cut=[ball(6.0, 0.8, 0.4)], glass=VEIL),
             flat("PelvicR", "top", 3.2, [[(1.8, 3.4), (3.4, 4.4), (4.8, 6.2), (3.8, 5.8), (3.6, 6.6), (2.8, 5.4), (1.8, 5.6)]], (1.9, 3.2, 4.4), 0.4, "Body2", glass=VEIL))
    return b


def paint_phantom(c, box, P):
    b = P["_b"][box]
    top, back, belly, hi, void, ghost = P["top"], P["back"], P["belly"], P["hi"], P["void"], P["ghost"]

    def hide(x, y, z, i, j):
        n = noise(x, y, z, 2.0, 41)
        edge = 4.3 + (n - 0.5) * 1.2
        if c.face == "bottom" or y < edge:
            return belly
        if c.face == "top" or y > 6.9:
            return mix(back, top, 0.35) if n > 0.6 else back
        return mix(top, back, 0.3) if n < 0.36 else top
    skin(c, b, hide)
    if box == "Body":
        if c.side:
            for k in range(4):  # gills with ghost light in them
                c.rect(2 + 3 * k, 4 + k % 2, 1, 6, void)
                c.rect(3 + 3 * k, 5 + k % 2, 1, 4, ghost, True)
            line(c, 13, 2, 18, 5, hi)
            line(c, 14, 5, 18, 2, hi)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 3, c.h, mul(back, 0.85))
            c.rect(11, 14, 2, 3, void)
    elif box == "Body2":  # worn through: ribs and ghost light show
        if c.side:
            for i, j, w, h in ((1, 4, 3, 5), (6, 3, 4, 6), (8, 2, 2, 1)):
                c.rect(i, j, w, h, void)
            c.rect(2, 5, 1, 4, ghost, True)
            for i in (7, 9):
                c.rect(i, 4, 1, 4, P["bone"])
            for i in range(c.w):  # fades into mist at the back edge
                if i > c.w - 4:
                    for j in range(c.h):
                        if (i + j) % 2 or i == c.w - 1:
                            c.put(i, j, P["mist"])
        elif c.face == "top":
            for j in range(c.h - 3, c.h):
                for i in range(c.w):
                    if (i + j) % 2 or j == c.h - 1:
                        c.put(i, j, P["mist"])
    elif box == "Head":  # the strap of the eyepatch runs right round
        if c.side:
            c.countershade(top, belly, 0.72)
            c.rect(0, 0, c.w, 1, back)
            if c.face == "left":
                line(c, 6, 5, c.w - 1, 1, P["strap"])
                line(c, 6, 4, c.w - 1, 0, P["strap"])
            else:
                line(c, 7, 8, 10, 4, hi)
        elif c.face == "top":
            line(c, 1, 2, c.w - 1, c.h - 3, P["strap"])
            line(c, 1, 3, c.w - 1, c.h - 2, P["strap"])
        elif c.face == "bottom":
            c.fill(P["mouth"])
        if c.face == "right":
            c.rect(c.w - 1, 1, 1, 6, P["strap"])
    elif box == "Snout":
        if c.face == "front":
            c.rect(2, 3, 2, 1, void)
            c.rect(c.w - 4, 3, 2, 1, void)
        if c.side:
            for i, j in ((2, 3), (4, 2), (5, 4)):
                c.put(i, j, back)
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["gum"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.side:
            c.teeth(0, P["tooth"], 3, 0)
            c.put(5, 0, void)
    elif box.startswith("Teeth"):
        c.fill(P["tooth"])
        c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}
        c.row(0 if box == "TeethU" else -1, P["gum"])
    elif box == "Patch":
        c.fill(P["strap"])
        c.border((70, 62, 84))
        if c.face in ("left", "front"):  # a little fish skull stitched on
            c.art([".bb.", "bbbb", "b..b", ".bb."] if c.w > 5 else [".bb.", "bbbb", "b..b", ".bb."], c.w // 2 - 2, c.h // 2 - 2, True)
    elif box == "EyeR":
        c.fill(void)
        c.row(0, back)
    elif box == "Dorsal" or box.startswith("Pec"):
        if box != "Dorsal":
            skin(c, b, lambda x, y, z, i, j: belly if c.face == "bottom" else top if noise(x, y, z, 1.4, 44) > 0.4 else mix(top, back, 0.5))
        outline(c, b, back)
    elif box == "Harpoon":
        c.fill(P["wood"])
        skin(c, b, lambda x, y, z, i, j: P["iron"] if y < 9 else P["wood2"] if (i + j) % 4 == 0 else None)
    elif box == "Flag":
        c.fill(P["flag"])
        skin(c, b, lambda x, y, z, i, j: P["bone"] if math.hypot(z - 5.0, y - 12.6) < 0.62 else P["flag2"] if (i + j // 2) % 5 == 0 else None)
        outline(c, b, P["flag2"])


# ================================================================ BONEFISH KING: a drowned king, all bones, crown, cape and soul fire
def hoop(cx, w, top, bot, t=0.75):
    """a rib cage hoop seen from the front, open at the bottom"""
    cy, a, h = (top + bot) / 2, w / 2, (top - bot) / 2
    e = lambda u, v, p, q: abs((u - cx) / p) ** 2.6 + abs((v - cy) / q) ** 2.6
    return lambda u, v: e(u, v, a, h) <= 1 and e(u, v, a - t, h - t) > 1 and not (abs(u - cx) < 0.7 and v < cy)


def bonefish():
    y = 7.6
    b = [
        Box("Spine", (0, y, 0), (0, y, -0.8), (1.33, 1.33, 5.33)),
        Box("Skull", (0, y, -3.2), (0, y - 0.2, -5.6), (5.0, 5.0, 5.0), "Spine"),
        Box("Snout", (0, y - 0.8, -7.8), (0, y - 1.0, -8.7), (3.67, 2.0, 2.0), "Skull"),
        Box("Jaw", (0, 4.4, -4.0), (0, 3.4, -7.0), (4.33, 1.33, 6.67), "Skull"),
        Box("Teeth", (0, 5.6, -9.3), (0, 5.1, -9.5), parent="Skull", mask=["###########", "#.##.#.##.#", "#..#.#.#..#", "#.........#"], plane="front", thick=0.5),
        Box("TeethD", (0, 4.0, -10.0), (0, 4.5, -10.1), parent="Jaw", mask=["#...........#", "#..#.#.#.#..#", "##.#.#.#.#.##", "#############"], plane="front", thick=0.5),
        Box("Spine2", (0, y, 1.7), (0, y, 3.4), (1.33, 1.33, 3.67), "Spine"),
        Box("Spine3", (0, y, 5.1), (0, y, 6.8), (1.0, 1.0, 3.67), "Spine2"),
        Box("Spine4", (0, y, 8.5), (0, y, 9.9), (1.0, 1.0, 3.0), "Spine3"),
        flat("Tail", "side", 0, [stroke([(11.0, y), (12.8, y + 2.6), (15.4, y + 5.6)], 1.0, 0.6), stroke([(11.0, y), (13.0, y + 1.3), (15.6, y + 3.0)], 0.8, 0.5), stroke([(11.0, y), (14.6, y)], 0.8, 0.5),
                                 stroke([(11.0, y), (13.0, y - 1.3), (15.6, y - 3.0)], 0.8, 0.5), stroke([(11.0, y), (12.8, y - 2.6), (15.4, y - 5.6)], 1.0, 0.6), stroke([(12.4, y - 2.2), (12.7, y), (12.4, y + 2.2)], 0.5)],
             (0, y, 11.0), 0.67, "Spine4"),
        flat("Soul", "side", 0, [[(-3.2, 5.2), (-2.6, 6.6), (-1.2, 6.9), (0.4, 6.9), (1.6, 6.6), (3.0, 7.0), (5.2, 6.4), (4.2, 6.0), (5.4, 5.2), (3.4, 5.0), (3.8, 4.0), (2.2, 4.2), (1.2, 3.2), (-0.6, 3.4), (-2.2, 3.8)]], (0, 6.8, -0.4), 2.0, "Spine",
             glow=(50, 255, 120), light=26),
    ]
    for k, (z, w, bot) in enumerate(((-2.1, 5.4, 1.6), (0.3, 6.0, 1.0))):
        b.append(flat(f"Rib{k + 1}", "front", z, [hoop(0, w, y + 0.6, bot)], (0, y, z), 0.8, "Spine"))
    b.append(flat("Rib3", "front", 2.7, [hoop(0, 5.2, y + 0.6, 2.0)], (0, y, 2.7), 0.8, "Spine2"))
    b.append(flat("Rib4", "front", 5.2, [hoop(0, 3.8, y + 0.5, 3.6, 0.67)], (0, y, 5.2), 0.67, "Spine3"))
    b += [
        flat("Spikes", "side", 0, [stroke([(4.6 + 1.9 * k, y), (5.6 + 1.9 * k, y + 3.4 - 0.5 * k)], 0.7, 0.4) for k in range(3)] + [stroke([(6.6 + 1.7 * k, y), (7.6 + 1.7 * k, y - 2.8 + 0.6 * k)], 0.6, 0.4) for k in range(2)], (0, y, 6.4), 0.5, "Spine3"),
        # crown: four sides of a ring, all riding on the front one
        flat("CrownF", "front", -7.4, [[(-2.4, 9.7), (-2.4, 12.6), (-1.6, 11.4), (-0.9, 12.2), (0, 13.6), (0.9, 12.2), (1.6, 11.4), (2.4, 12.6), (2.4, 9.7)]], (0, 9.8, -5.4), 0.67, "Skull"),
        flat("CrownB", "front", -3.4, [[(-2.4, 9.7), (-2.4, 12.6), (-1.6, 11.4), (-0.9, 12.2), (0, 13.2), (0.9, 12.2), (1.6, 11.4), (2.4, 12.6), (2.4, 9.7)]], (0, 9.8, -5.4), 0.67, "CrownF"),
        Box("Cloth", (0, 9.8, -5.4), (0, 10.6, -5.4), (3.67, 2.0, 3.67), "CrownF"),
        # a royal cape, more moth hole than cape
        flat("Cape1", "top", 8.8, [[(-2.6, -3.4), (2.6, -3.4), (3.6, 0.6), (3.6, 1.0), (-3.6, 1.0), (-3.6, 0.6)]], (0, 8.6, -3.0), 0.67, "Spine"),
        flat("Cape2", "top", 8.8, [[(-3.6, 0.7), (3.6, 0.7), (4.2, 4.6), (-4.2, 4.6)]], (0, 8.8, 0.8), 0.5, "Cape1", cut=[ball(2.2, 3.0, 0.5)]),
        flat("Cape3", "top", 8.8, [[(-4.2, 4.3), (4.2, 4.3), (4.6, 7.6), (3.9, 9.4), (3.2, 7.4), (2.4, 8.8), (1.6, 7.0), (0.6, 9.8), (-0.4, 7.6), (-1.2, 8.8), (-2.0, 7.2), (-3.0, 9.6), (-3.6, 7.8), (-4.4, 8.6)]], (0, 8.8, 4.4), 0.4, "Cape2", cut=[ball(-1.8, 5.8, 0.5)]),
    ]
    b += two(flat("CrownR", "side", 2.4, [[(-7.1, 9.7), (-7.1, 11.6), (-6.3, 11.4), (-5.4, 13.0), (-4.5, 11.4), (-3.7, 11.6), (-3.7, 9.7)]], (0, 9.8, -5.4), 0.67, "CrownF"),
             flat("PecR", "front", -2.9, [stroke([(1.6, 5.0), (4.6, 5.4)], 0.8, 0.7), stroke([(4.4, 5.5), (7.2, 7.0)], 0.7, 0.5), stroke([(4.4, 5.3), (7.8, 5.0)], 0.7, 0.5), stroke([(4.4, 5.0), (6.8, 2.8)], 0.7, 0.5)], (2.2, 5.2, -2.9), 0.67, "Spine"))
    return b


def paint_bonefish(c, box, P):
    b = P["_b"][box]
    bone, shade, dark, hi, gold, gold2 = P["top"], P["belly"], P["back"], P["hi"], P["gold"], P["gold2"]
    n3 = lambda x, y, z, i, j: hi if noise(x, y, z, 1.3, 51) > 0.68 else shade if noise(x, y, z, 1.5, 52) < 0.32 else bone
    skin(c, b, n3)
    if box.startswith("Spine"):  # one vertebra after another
        along = c.row if c.face in ("top", "bottom") else c.col
        if c.face not in ("front", "back"):
            for k in range(c.h if c.face in ("top", "bottom") else c.w):
                along(k, dark if k % 4 == 3 else hi if k % 4 == 0 else bone)
    elif box.startswith("Rib") or box in ("Tail", "Spikes") or box.startswith("Pec"):
        edge_light(c, b, hi, dark if box.startswith("Rib") else shade)
        if box.startswith("Rib") and c.face == "back":
            c.fill(shade)
    elif box == "Skull":
        if c.side:
            c.rect(9, 8, 5, 6, dark)      # the hollow behind the cheek
            c.rect(10, 9, 3, 5, P["void"])
            c.rect(0, c.h - 1, 9, 1, dark)
            line(c, 11, 0, 9, 3, dark)
            line(c, 9, 3, 11, 5, dark)
        elif c.face == "front":
            c.rect(4, 9, c.w - 8, 6, dark)
            line(c, 4, 0, 6, 3, dark)
        elif c.face == "bottom":
            c.fill(P["void"])
        elif c.face == "back":
            c.rect(3, 4, c.w - 6, c.h - 7, P["void"])
    elif box == "Snout":
        if c.side or c.face == "front":
            c.row(-1, dark)
        if c.side:
            c.rect(1, 1, 2, 2, P["void"])
        if c.face == "bottom":
            c.fill(P["void"])
    elif box == "Jaw":
        if c.face == "top":
            c.fill(P["void"])
            c.rect(3, 0, c.w - 6, c.h - 2, P["glowin"], True)
        elif c.side:
            c.teeth(0, P["tooth"], 3, 1)
            c.rect(12, 1, 3, 2, dark)
    elif box.startswith("Teeth"):
        c.fill(P["tooth"])
        c.row(0 if box == "Teeth" else -1, shade)
    elif box.startswith("Crown"):
        c.fill(gold)
        edge_light(c, b, (255, 244, 170), gold2)
        c.row(-1, gold2)
        c.row(-2, (255, 244, 170))
        gems = {"CrownF": ((c.w // 2, P["ruby"]), (2, P["emer"]), (c.w - 3, P["emer"])), "CrownB": ((c.w // 2, P["ruby"]),)}.get(box, ((c.w // 2, P["sapp"]),))
        for i, col in gems:
            c.rect(i - 1 if i == c.w // 2 else i, c.h - 6, 3 if i == c.w // 2 else 1, 3 if i == c.w // 2 else 2, col, True)
            c.put(i - 1 if i == c.w // 2 else i, c.h - 6, (255, 255, 255), True)
    elif box == "Cloth":
        c.fill(P["cape2"])
        if c.face == "top":
            c.speckle(P["cape"], 0.3)
    elif box.startswith("Cape"):
        if c.face == "bottom":
            c.fill(P["cape2"])
        else:
            skin(c, b, lambda x, y, z, i, j: P["cape2"] if int(abs(x) * 1.1 + 0.3 * math.sin(z * 0.8)) % 2 else P["cape"])
        if box == "Cape1":  # an ermine collar
            for j in range(4):
                c.row(j, (246, 244, 250))
            for i in range(1, c.w, 4):
                c.put(i, 1, BLACK)
                c.put(i + 2, 3, BLACK)
        for j in range(c.h):  # gold hem down both sides
            idx = [i for i in range(c.w) if on(b, i, j)]
            if idx and not (box == "Cape1" and j < 4):
                c.put(idx[0], j, gold)
                c.put(idx[-1], j, gold)


# ================================================================ GHOST RAY: a bed-sheet ghost with a ball and chain
SHEET = (196, 184, 250, 0.4)


def ghostray():
    y = 4.4
    b = [
        Box("Body", (0, y, 0.4), (0, y, 1.0), (5.67, 2.33, 8.0)),
        Box("Head", (0, y + 0.2, -2.4), (0, y + 1.6, -4.0), (6.67, 5.33, 5.0), "Body"),
        Box("HoodTop", (0, y + 4.0, -3.6), (0, y + 4.8, -3.6), (5.0, 1.33, 4.0), "Head"),
        Box("Point1", (0, y + 5.2, -3.2), (0, y + 6.1, -2.8), (3.0, 1.67, 2.67), "HoodTop"),
        Box("Point2", (0, y + 6.4, -1.6), (0, y + 6.4, -0.2), (1.33, 1.0, 3.33), "Point1"),
        Box("Throat", (0, y - 0.8, -3.0), (0, y - 1.2, -4.4), (4.0, 0.67, 3.0), "Head", glow=(60, 255, 130), light=18),
        Box("Jaw", (0, y - 1.2, -2.2), (0, y - 1.85, -4.2), (5.67, 1.0, 4.67), "Head"),
        flat("Drape1", "top", y, [[(-2.8, 4.6), (2.8, 4.6), (3.4, 6.8), (2.8, 9.0), (2.2, 7.6), (1.4, 9.4), (0.6, 8.0), (-0.4, 9.8), (-1.2, 7.8), (-2.0, 9.2), (-2.6, 7.6), (-3.4, 8.4)]], (0, y, 4.8), 1.0, "Body", cut=[ball(1.6, 6.6, 0.5)]),
        # ball and chain for a tail
        flat("Link1", "side", 0, [ball(6.6, y + 1.0, 1.15, 0.5)], (0, y + 0.9, 5.4), 0.5, "Body"),
        flat("Link2", "top", y + 1.0, [ball(0, 8.2, 1.15, 0.5)], (0, y + 1.0, 7.4), 0.5, "Link1"),
        flat("Link3", "side", 0, [ball(9.8, y + 1.0, 1.15, 0.5)], (0, y + 1.0, 9.0), 0.5, "Link2"),
        flat("Link4", "top", y + 1.0, [ball(0, 11.4, 1.15, 0.5)], (0, y + 1.0, 10.6), 0.5, "Link3"),
        Box("Ball", (0, y + 1.0, 12.1), (0, y + 1.0, 13.8), (3.0, 3.0, 3.0), "Link4"),
        flat("Spike1", "front", 13.8, [[(-2.3, y + 1.0), (0, y + 3.3), (2.3, y + 1.0), (0, y - 1.3)]], (0, y + 1.0, 13.8), 1.33, "Ball"),
        flat("Spike2", "side", 0, [[(11.5, y + 1.0), (13.8, y + 3.3), (16.1, y + 1.0), (13.8, y - 1.3)]], (0, y + 1.0, 13.8), 1.33, "Ball"),
    ]
    b += two(
        flat("Wing1R", "top", y, [[(2.4, -3.8), (4.6, -3.4), (6.6, -2.4), (6.6, 5.8), (5.8, 6.8), (5.0, 5.4), (4.2, 6.6), (3.2, 5.0), (2.4, 5.4)]], (2.6, y, 0.6), 1.33, "Body"),
        flat("Wing2R", "top", y, [[(6.3, -2.6), (8.4, -1.4), (10.0, 0.2), (10.0, 6.0), (9.2, 7.4), (8.6, 5.6), (7.6, 7.2), (7.0, 5.4), (6.3, 6.2)]], (6.5, y, 1.4), 1.0, "Wing1R", cut=[ball(8.4, 3.4, 0.7)]),
        flat("Wing3R", "top", y, [[(9.7, -0.1), (11.6, 2.4), (13.0, 5.6), (13.4, 8.8), (12.4, 7.2), (12.0, 9.0), (11.2, 6.6), (10.6, 8.0), (9.7, 6.0)]], (9.9, y, 2.8), 0.67, "Wing2R", cut=[ball(11.4, 4.6, 0.5)], glass=SHEET),
        # two limp little ghost hands
        flat("HandR", "front", -6.0, [[(3.2, 5.6), (4.8, 6.0), (6.2, 5.0), (6.8, 3.2), (6.8, 1.6), (6.0, 1.4), (5.8, 2.4), (5.4, 0.9), (4.6, 1.2), (4.7, 2.6), (4.0, 1.9), (3.6, 2.8), (3.9, 4.0), (3.2, 4.0)]], (3.4, 5.0, -5.4), 0.8, "Head"))
    return b


def paint_ghostray(c, box, P):
    b = P["_b"][box]
    white, fold, dark, hi, void = P["top"], P["fold"], P["back"], P["hi"], P["void"]
    if box.startswith("Link"):
        c.fill(P["iron2"])
        edge_light(c, b, P["iron3"], P["iron"])
        return
    if box == "Ball" or box.startswith("Spike"):
        c.fill(P["iron"])
        if box == "Ball":
            frame(c, P["iron2"], void)
            if c.face in ("left", "right", "top", "back"):  # "13" for bad luck
                c.art(["#.###", "#...#", "#..##", "#...#", "#.###"], 2, 2)
        else:
            outline(c, b, P["iron3"])
        return

    def sheet(x, y, z, i, j):  # soft folds falling away from the middle
        if c.face == "bottom":
            return fold
        f = math.sin(abs(x) * 1.5 + 0.9 * math.sin(z * 0.5)) if c.face == "top" else math.sin((x if c.face in ("front", "back") else z) * 1.7 + 0.5 * math.sin(y * 0.8))
        return hi if f > 0.72 else fold if f < -0.80 else white
    skin(c, b, sheet)
    if box == "Head":
        if c.face == "bottom":
            c.fill(void)
        elif c.face != "top":
            for i in range(c.w):  # torn hem over the mouth
                if (i * 7) % 5 < 2:
                    c.put(i, c.h - 1, dark)
        if c.face == "right":
            patch(c, 8, 9, P)
    elif box in ("Wing1L", "Wing2R") and c.face == "top":
        patch(c, 4, 9, P)
    elif box == "Jaw":
        if c.face == "top":
            c.fill(void)
        elif c.face != "bottom":
            c.row(-1, fold)
            for i in range(c.w):
                if (i * 5) % 7 < 3:
                    c.put(i, c.h - 1, dark)
            if c.face == "front":
                c.rect(c.w // 2 - 3, 0, 6, 1, void)
    elif box == "Body" and c.side:
        c.row(-1, dark)
    if b.mask and not box.startswith("Hand"):
        outline(c, b, mix(white, dark, 0.45))
    elif box.startswith("Hand"):
        outline(c, b, mix(white, dark, 0.35))


def patch(c, i, j, P):
    """a stitched-on patch"""
    c.rect(i, j, 5, 5, P["patch"])
    for k in range(-1, 6, 2):
        for a, q in ((i + k, j - 1), (i + k, j + 5), (i - 1, j + k), (i + 5, j + k)):
            c.put(max(0, a), max(0, q), P["stitch"])


def ghost_eyes(c, box, P):
    """round off the two big hollow eyes and add the wailing mouth"""
    paint_ghostray(c, box, P)
    if box == "Head" and c.face == "front":
        def soft():
            for x in (3, c.w - 3 - 5):
                for i, j in ((0, 0), (4, 0), (0, 7), (4, 7)):
                    c.put(x + i, 2 + j, P["top"])
            m = c.w // 2
            c.rect(m - 4, 13, 8, 3, P["void"], True)
            c.rect(m - 3, 12, 6, 1, P["void"], True)
        after_eyes(c, soft)


# ================================================================ ANCHOR CRAB: wears the bow of the ship it sank, swings the anchor
def anchor(cx, top):
    """an anchor hanging from its ring at (cx, top)"""
    return [ball(cx, top - 0.7, 1.05, 0.5), stroke([(cx, top - 1.4), (cx, top - 7.4)], 1.2), stroke([(cx - 2.1, top - 2.5), (cx + 2.1, top - 2.5)], 0.9),
            stroke([(cx - 3.2, top - 4.9), (cx - 2.7, top - 6.4), (cx - 1.5, top - 7.4), (cx, top - 7.8), (cx + 1.5, top - 7.4), (cx + 2.7, top - 6.4), (cx + 3.2, top - 4.9)], 1.25),
            [(cx - 4.4, top - 5.4), (cx - 3.4, top - 3.2), (cx - 1.9, top - 5.0)], [(cx + 4.4, top - 5.4), (cx + 3.4, top - 3.2), (cx + 1.9, top - 5.0)]]


def anchorcrab():
    b = [
        Box("Body", (0, 2.8, 0), (0, 3.1, 0.2), (8.33, 2.67, 6.33)),
        Box("Head", (0, 3.2, -2.6), (0, 3.1, -3.4), (5.67, 2.33, 1.67), "Body"),
        Box("Mouth", (0, 2.4, -4.0), (0, 1.9, -4.2), parent="Head", mask=["##.###.##", "##.#.#.##", ".#.....#."], plane="front", thick=0.67),
        # the wreck: hull, a stepped bow, deck, figurehead, bowsprit, a broken mast with half a sail
        Box("Hull", (0, 4.6, 1.0), (0, 6.4, 1.6), (8.0, 4.33, 6.67), "Body"),
        Box("Bow1", (0, 6.4, -1.6), (0, 6.6, -2.6), (6.33, 4.67, 2.33), "Hull"),
        Box("Bow2", (0, 6.6, -3.6), (0, 6.9, -4.3), (4.33, 5.0, 1.67), "Bow1"),
        Box("Bow3", (0, 6.9, -5.0), (0, 7.3, -5.6), (2.0, 5.67, 1.67), "Bow2"),
        flat("Deck", "top", 8.7, [[(-4.3, 5.4), (-4.3, -1.8), (-3.4, -3.8), (-2.2, -5.3), (-1.0, -6.6), (1.0, -6.6), (2.2, -5.3), (3.4, -3.8), (4.3, -1.8), (4.3, 6.2), (3.4, 4.6), (2.6, 6.6), (1.8, 5.0), (0.8, 6.0), (0.0, 4.4), (-1.0, 6.4), (-1.8, 5.2), (-2.6, 6.0), (-3.2, 4.8)]],
             (0, 8.6, 1.0), 0.67, "Hull"),
        Box("Figure", (0, 8.4, -6.2), (0, 8.0, -7.0), (2.0, 2.33, 1.67), "Bow3"),
        flat("Sprit", "side", 0, [stroke([(-5.4, 9.2), (-10.6, 11.6)], 0.8, 0.55)], (0, 9.4, -5.8), 0.67, "Bow3"),
        flat("Mast", "front", 1.6, [[(-0.5, 8.8), (-0.5, 16.4), (-0.2, 15.8), (0.1, 17.2), (0.5, 16.2), (0.5, 8.8)], stroke([(-3.8, 15.2), (3.6, 14.4)], 0.67)], (0, 9.0, 1.6), 1.0, "Hull"),
        flat("Sail", "front", 1.0, [[(-3.5, 15.0), (3.3, 14.3), (3.4, 11.4), (2.7, 12.0), (2.2, 10.4), (1.4, 11.4), (0.7, 9.9), (-0.2, 11.0), (-1.2, 9.7), (-1.9, 10.9), (-3.0, 10.2), (-3.3, 12.0)]], (0, 14.6, 1.1), 0.5, "Mast", cut=[ball(1.9, 12.8, 0.6), ball(-2.6, 12.0, 0.4)]),
        Box("Port1", (0, 6.6, 0.2), (0, 6.6, 0.2), (8.33, 1.33, 1.33), "Hull", glow=(60, 255, 130), light=14),
        Box("Port2", (0, 6.6, 3.2), (0, 6.6, 3.2), (8.33, 1.33, 1.33), "Hull", glow=(60, 255, 130), light=14),
        Box("ArmR", (3.8, 3.3, -2.0), (4.6, 3.3, -3.8), (1.67, 1.67, 4.0), "Body"),
        flat("Chain", "side", 4.6, [ball(-6.2, 3.3, 1.0, 0.45)], (4.6, 3.3, -5.4), 0.5, "ArmR"),
        flat("Anchor", "front", -7.2, anchor(4.6, 4.7), (4.6, 4.0, -7.0), 1.33, "Chain"),
        Box("ArmL", (-3.8, 3.3, -2.0), (-4.6, 3.3, -3.8), (1.67, 1.67, 4.0), "Body"),
        flat("ClawL", "side", -4.6, [[(-5.2, 2.2), (-5.2, 4.6), (-6.6, 6.0), (-9.2, 6.2), (-11.2, 5.0), (-11.8, 3.6), (-10.4, 4.1), (-8.8, 3.9), (-7.8, 3.3), (-7.6, 1.8), (-6.2, 1.4)]], (-4.6, 3.3, -5.4), 2.0, "ArmL"),
        flat("ThumbL", "side", -4.6, [[(-7.0, 3.0), (-7.0, 1.0), (-9.2, 0.5), (-11.0, 1.4), (-11.7, 3.0), (-10.2, 2.4), (-8.6, 2.5)]], (-4.6, 2.2, -7.2), 1.33, "ClawL"),
    ]
    b += two(Box("StalkR", (3.5, 4.0, -3.0), (3.6, 5.1, -3.8), (0.67, 3.0, 0.67), "Body"), Box("EyeR", (3.6, 6.4, -3.8), (3.6, 7.0, -4.0), (2.0, 2.0, 1.67), "StalkR"))
    for k, z in enumerate((-0.6, 1.5, 3.3)):
        b += two(flat(f"Leg{k + 1}R", "front", z, [[(3.6, 2.2), (3.8, 3.8), (6.6, 5.4), (8.0, 5.0), (9.9, 0.0), (9.0, 0.0), (7.2, 3.6), (5.2, 2.6)]], (4.0, 2.9, z), 1.0, "Body"))
    return b


def paint_anchorcrab(c, box, P):
    b = P["_b"][box]
    red, dark, pale, hi, wood, wood2, wood3 = P["top"], P["back"], P["belly"], P["hi"], P["wood"], P["wood2"], P["wood3"]
    if box in ("Hull", "Bow1", "Bow2", "Bow3"):  # planks: four pixels high, staggered joints, a red stripe and a gold rail
        def plank(x, y, z, i, j):
            row = math.floor((y - 4.2) * PX / 3)
            seam = math.floor((y - 4.2) * PX) % 3 == 0
            cut = (math.floor((z + abs(x) * 0.0 + 40) * PX) + row * 5) % 13 == 0 and c.side
            if y > 8.0:
                return P["gold"] if y > 8.7 else P["stripe"]
            if seam or cut:
                return wood3
            n = noise(x, row * 3.0, z, 1.8, 61)
            if y < 5.4 and noise(x, y, z, 1.0, 62) > 0.60:
                return P["weed"]
            return wood2 if n < 0.42 else wood
        skin(c, b, plank)
        if c.face == "bottom":
            c.fill(wood3)
        if box == "Hull" and c.face == "back":  # torn open: black inside, broken planks round it
            for j in range(3, c.h - 1):
                w = [3, 2, 4, 1, 3, 2, 3, 4, 2, 3, 1, 3, 2][j % 13]
                c.rect(w, j, c.w - 2 * w + (j % 3), 1, P["void"])
            c.rect(8, 6, 2, 2, P["ghost"], True)
            c.rect(14, 6, 2, 2, P["ghost"], True)
        if box == "Hull" and c.side:  # brass rings round the portholes
            for z in (0.2, 3.2):
                i = round((z + 1.73) * PX)
                c.rect(i - 3, 4, 6, 6, P["gold2"])
    elif box == "Deck":
        skin(c, b, lambda x, y, z, i, j: wood3 if math.floor((x + 20) * PX) % 4 == 0 else wood2 if noise(x * 2, 0, z, 1.4, 66) < 0.45 else wood)
        outline(c, b, P["gold"])
    elif box == "Figure":  # a gilded skull for a figurehead
        c.fill(P["gold"])
        if c.face == "front":
            c.rect(1, 2, 1, 2, P["void"])
            c.rect(4, 2, 1, 2, P["void"])
            c.rect(1, 5, 4, 1, P["void"])
            c.put(2, 5, P["gold"])
            c.put(4, 5, P["gold"])
        elif c.side:
            c.rect(0, 2, 1, 2, P["void"])
            c.row(-1, P["gold2"])
        elif c.face == "top":
            c.border((255, 240, 160))
    elif box in ("Sprit", "Mast"):
        c.fill(wood)
        skin(c, b, lambda x, y, z, i, j: P["rope"] if (box == "Mast" and (abs(y - 14.8) < 0.8 and abs(x) < 0.9 or abs(y - 10.2) < 0.34)) or (box == "Sprit" and abs(z + 7.8) < 0.34) else wood2 if (i + 2 * j) % 5 == 0 else None)
    elif box == "Sail":
        c.fill(P["sail"])
        skin(c, b, lambda x, y, z, i, j: P["sail2"] if i % 5 == 0 else None)
        outline(c, b, P["sail2"])
        c.art([".kkkkk.", "kkkkkkk", "k..k..k", "kkk.kkk", ".kkkkk.", ".k.k.k."], 6, 3)  # a skull in black paint
    elif box in ("Chain", "Anchor"):  # rusty iron
        skin(c, b, lambda x, y, z, i, j: P["rust"] if noise(x, y, z, 1.1, 71) > 0.60 else P["iron2"] if noise(x, y, z, 1.3, 72) > 0.6 else P["iron"])
        edge_light(c, b, P["iron3"], P["iron4"])
        if box == "Anchor":
            skin(c, b, lambda x, y, z, i, j: P["weed"] if abs(y + 1.0 - 0.0) < 0 else P["barn"] if rnd3(i, j, 5) > 0.95 else None)
    elif box.startswith("Eye"):
        c.fill(P["hi"])
        c.row(0, red)
    elif box.startswith("Stalk"):
        c.fill(pale)
        c.stripes(red, 3, 1, vertical=False)
    else:  # the crab itself
        def shell(x, y, z, i, j):
            n = noise(abs(x), y, z, 1.2, 81)
            return hi if n > 0.70 else dark if n < 0.26 else red
        skin(c, b, shell)
        if box in ("Body", "Head"):
            c.countershade(red, pale, 0.72)
            if c.face == "top":
                c.fill(dark)
        if box == "Head" and c.face == "front":
            m = c.w // 2
            c.rect(3, 1, 3, 1, dark)
            c.rect(c.w - 6, 1, 3, 1, dark)
            c.rect(m - 4, 4, 8, 2, P["mouth"])
            for i in range(m - 4, m + 4, 2):
                c.put(i, 4, P["tooth"], True)
        elif box == "Mouth":
            c.fill(pale)
            c.row(-1, P["tip"])
        elif box.startswith("Arm"):
            along = c.row if c.face in ("top", "bottom") else c.col
            if c.face not in ("front", "back"):
                for k in (0, 4, 8):
                    along(k, dark)
        elif box in ("ClawL", "ThumbL"):
            edge_light(c, b, hi, dark)
            skin(c, b, lambda x, y, z, i, j: P["tip"] if z < -10.4 else pale if y < 2.0 and box == "ClawL" else P["barn"] if rnd3(i // 2, j // 2, 7) > 0.93 else None)
        elif box.startswith("Leg"):
            skin(c, b, lambda x, y, z, i, j: P["tip"] if y < 1.0 else pale if abs(abs(x) - 6.8) < 0.4 or y < 1.4 else None)
            edge_light(c, b, hi, None)


# ================================================================ CAPTAIN OCTOPUS: hat, hook, cutlass and a lot of nerve
CAP = {"B": ("s", 0.95), "C": ("s", 1.75), "D": ("b", 2.70)}  # legs: axis at rest, usual heading (0 = front, pi = back)
CAP_REST = {"B": PI / 2, "C": PI / 2, "D": PI}


def captain():
    y = 4.0
    b = [
        Box("Coat", (0, y, 0), (0, y + 0.5, 0), (7.0, 3.33, 6.33)),
        Box("Head", (0, y + 1.4, 0), (0, y + 2.8, -0.2), (5.33, 3.0, 5.0), "Coat"),
        Box("Eyes", (0, y + 3.8, -1.4), (0, y + 4.7, -1.7), (6.67, 2.67, 2.67), "Head"),
        Box("Mantle", (0, y + 4.0, 0.6), (0, y + 6.9, 1.2), (6.67, 6.0, 6.0), "Head"),
        Box("Brim", (0, y + 9.0, 0.4), (0, y + 9.6, 0.2), (8.0, 0.8, 7.0), "Mantle"),
        flat("HatF", "front", -2.6, [[(-7.0, y + 11.0), (-6.4, y + 12.6), (-4.6, y + 11.8), (-2.8, y + 13.2), (-1.2, y + 14.6), (0, y + 15.0), (1.2, y + 14.6), (2.8, y + 13.2), (4.6, y + 11.8), (6.4, y + 12.6), (7.0, y + 11.0), (5.6, y + 9.6), (3.6, y + 9.0), (-3.6, y + 9.0), (-5.6, y + 9.6)]],
             (0, y + 9.4, -2.4), 1.0, "Brim"),
        Box("HatC", (0, y + 10.0, 0.4), (0, y + 11.3, 0.4), (5.0, 3.0, 5.0), "Brim"),
        flat("Feather", "side", 2.9, [stroke([(-1.6, y + 10.4), (0.6, y + 13.6), (3.2, y + 15.4), (6.0, y + 15.0), (7.8, y + 13.0)], 1.0, 2.0)], (2.9, y + 10.6, -1.4), 0.5, "Brim"),
        # a beard of little tentacles
        flat("Beard", "front", -3.0, [stroke([(-1.9, y + 2.8), (-2.2, y + 0.8), (-3.2, y - 0.2), (-3.0, y - 1.2)], 1.2, 0.7), stroke([(-0.7, y + 2.8), (-0.8, y + 0.2), (-1.3, y - 1.6)], 1.2, 0.7),
                                      stroke([(0.7, y + 2.8), (0.8, y + 0.2), (1.3, y - 1.6)], 1.2, 0.7), stroke([(1.9, y + 2.8), (2.2, y + 0.8), (3.2, y - 0.2), (3.0, y - 1.2)], 1.2, 0.7), [(-2.4, y + 3.3), (2.4, y + 3.3), (2.4, y + 2.3), (-2.4, y + 2.3)]],
             (0, y + 2.6, -2.8), 0.8, "Head"),
    ]
    # two arms in front: the cutlass on the right, the hook on the left
    for sg, sd in ((-1, "L"), (1, "R")):
        b += chain("ArmA" + sd, (sg * 2.9, y + 0.6, -2.2), "f", ((1.67, 1.67, 3.33), (1.47, 1.47, 3.0), (1.33, 1.33, 2.67)), "Coat", ov=0.5)
    b += [
        flat("Sword", "side", 2.9, [stroke([(-9.8, y + 1.6), (-10.0, y + 5.4), (-9.0, y + 8.6), (-7.0, y + 10.8)], 1.5, 0.9), [(-11.3, y + 1.2), (-11.3, y + 1.9), (-8.4, y + 1.9), (-8.4, y + 1.2)], stroke([(-8.8, y + 1.6), (-8.5, y + 0.4), (-9.0, y - 0.9)], 0.5), [(-10.2, y - 1.2), (-10.2, y + 1.4), (-9.4, y + 1.4), (-9.4, y - 1.2)]],
             (2.9, y + 0.6, -9.4), 0.67, "ArmAR3"),
        flat("Hook", "side", -2.9, [[(-9.4, y - 0.3), (-9.4, y + 1.5), (-10.4, y + 1.3), (-10.4, y - 0.1)], stroke([(-10.2, y + 0.6), (-11.8, y + 0.6), (-13.2, y + 1.4), (-13.6, y + 3.0), (-12.6, y + 4.2), (-11.2, y + 3.8)], 0.85, 0.45)], (-2.9, y + 0.6, -9.2), 0.67, "ArmAL3"),
    ]
    seg = ((1.67, 1.67, 3.33), (1.4, 1.33, 3.0), (1.13, 1.0, 2.67))
    for a, (x, z) in {"B": (2.6, -1.4), "C": (2.6, 1.2), "D": (1.5, 2.4)}.items():
        for sg, sd in ((-1, "L"), (1, "R")):
            b += chain(f"Leg{a}{sd}", (sg * x, y - 0.4, z), CAP[a][0] if a == "D" else ("r" if sg > 0 else "l"), seg[:3 if a != "D" else 2], "Coat", ov=0.5)
    return b


def paint_captain(c, box, P):
    b = P["_b"][box]
    pink, dark, pale, hi, coat, gold = P["top"], P["back"], P["belly"], P["hi"], P["coat"], P["gold"]
    if box.startswith(("ArmA", "Leg")):
        sleeve = box in ("ArmAR1", "ArmAL1")
        c.fill(pink)
        n = max(c.w, c.h)
        under = c.face == "bottom"
        lengthways = c.face in ("top", "bottom") and box[:4] in ("ArmA", "LegD")
        lengthways = (lambda i, j: j) if lengthways else (lambda i, j: i)
        for j in range(c.h):
            for i in range(c.w):
                k = lengthways(i, j)
                if under:
                    o = i if lengthways(1, 0) == 0 else j
                    c.put(i, j, pale)
                    if (k + o) % 3 == 0:
                        c.put(i, j, P["sucker"], True)
                elif (k * 3 + (i + j - k) * 5) % 11 == 0:
                    c.put(i, j, dark)
        if sleeve:  # navy sleeves with a gold cuff
            c.fill(coat)
            along = c.row if c.face in ("top", "bottom") else c.col
            if c.face not in ("front", "back"):
                for k in (0, 1):
                    along(k, gold)
                along(2, P["gold2"])
        elif c.side or box[:3] == "Leg" and c.face in ("front", "back"):
            for i in range(0, c.w, 2):
                c.put(i, c.h - 1, pale)
        return

    def hide(x, y, z, i, j):
        n = noise(abs(x), y, z, 1.7, 91)
        return hi if n > 0.72 else dark if n < 0.27 else pink
    skin(c, b, hide)
    if box == "Coat":
        c.fill(coat)
        if c.face == "bottom":
            c.fill(pale)
            c.rect(c.w // 2 - 3, c.h // 2 - 3, 6, 6, P["mouth"])
        elif c.face != "top":
            c.row(0, gold)
            c.row(-1, P["gold2"])
            c.row(-2, P["coat2"])
            if c.face == "front":
                m = c.w // 2
                c.rect(m - 3, 0, 6, c.h, (250, 244, 232))  # shirt front
                c.rect(m - 4, 0, 1, c.h, gold)
                c.rect(m + 3, 0, 1, c.h, gold)
                for j in (2, 5, 8):
                    c.rect(m - 7, j, 2, 1, gold)
                    c.rect(m + 5, j, 2, 1, gold)
    elif box == "Eyes":
        c.fill(mix(pink, dark, 0.35))
        if c.face in ("left", "right", "front"):
            c.row(0, dark)
            c.row(1, dark)
        elif c.face == "top":
            c.border(dark)
        if c.face == "front":  # moustache-like frown between the eyes
            m = c.w // 2
            c.rect(m - 2, 3, 4, 3, pink)
    elif box == "Head":
        if c.face == "front":
            m = c.w // 2
            c.rect(m - 3, 1, 6, 2, P["mouth"])
            for i in (m - 3, m - 1, m + 1):
                c.put(i, 1, P["tooth"], True)
            c.put(m + 2, 1, gold, True)
    elif box == "Mantle":
        if c.face == "bottom":
            c.fill(dark)
    elif box in ("Brim", "HatC", "HatF"):
        c.fill(P["hat"])
        if box == "Brim" and c.face not in ("top", "bottom"):
            c.row(0, P["hat2"])
        elif box == "HatC" and c.face not in ("top", "bottom"):
            c.row(-1, P["ribbon"])
            c.row(-2, P["ribbon"])
        elif box == "HatF":
            outline(c, b, gold)
            skin(c, b, lambda x, y, z, i, j: P["gold2"] if not on(b, i, j + 1) else None)
            m = c.w // 2
            c.art([".wwwww.", "wwwwwww", "w..w..w", "w..w..w", "wwwwwww", ".w.w.w."], m - 3, 5, True)  # skull
            for q in (-1, 1):  # crossed bones either side
                for a, r in ((5, 7), (6, 8), (7, 9), (5, 11), (6, 10), (8, 8), (8, 10)):
                    c.put(m + q * a - (0 if q > 0 else 0), r + 2, (250, 246, 236), True)
    elif box == "Feather":
        c.fill(P["feather"])
        edge_light(c, b, P["feather3"], P["feather2"])
        skin(c, b, lambda x, y, z, i, j: P["feather2"] if (i + j) % 4 == 0 else None)
    elif box == "Beard":
        skin(c, b, lambda x, y, z, i, j: pale if j % 3 == 2 and rnd3(i, 0, 3) > 0.35 else hi if (i + j) % 5 == 0 else pink)
        edge_light(c, b, None, dark)
    elif box == "Sword":
        skin(c, b, lambda x, y, z, i, j: (gold if y > 5.0 or z > -9.2 else P["leather"]) if y < 6.05 else ((255, 255, 255), True) if not on(b, i - 1, j) else P["steel2"] if not on(b, i + 1, j) else P["steel"])
    elif box == "Hook":
        c.fill(P["steel"])
        edge_light(c, b, (255, 255, 255), P["steel2"])
        skin(c, b, lambda x, y, z, i, j: gold if z > -10.45 and i > c.w - 4 else None)


# ================================================================ motion helpers
def mir(pose):
    """poses for the +X side ("LegR", "LegBR2") are copied, mirrored, to the -X side"""
    out = dict(pose)
    for k, v in pose.items():
        base, n = (k[:-1], k[-1]) if k[-1].isdigit() else (k, "")
        if base.endswith("R") and base[:-1] + "L" + n not in pose:
            out[base[:-1] + "L" + n] = (v[0], -v[1], -v[2])
    return out


def up(*v):
    """a root pose from its first few numbers: x, y, z, rx, ry, rz"""
    return tuple(v) + (0,) * (6 - len(v))


def tick(t, stops, snap=0.22):
    """clockwork: jumps from stop to stop with a little overshoot and holds there"""
    n = len(stops)
    k = int(t * n) % n
    a, b = stops[k - 1], stops[k]
    return a + (b - a) * back_out((t * n - int(t * n)) / snap, 2.2)


def hard(x):
    """a wave with flat tops: moves like a machine, not like a muscle"""
    return math.tanh(2.6 * math.sin(x)) / math.tanh(2.6)


def tripod(t, beats, swing, lift, n=3, wave=math.sin, foot=None):
    """crab legs in two sets: one set swings forward in the air while the other pushes"""
    out = {}
    for k in range(n):
        for sd, sg in (("L", -1), ("R", 1)):
            ph = TAU * beats * t + (PI if (k + (sd == "R")) % 2 else 0) - 0.3 * k
            h = max(0.0, math.cos(ph))
            out[f"Leg{k + 1}{sd}"] = (0, sg * swing * wave(ph), sg * lift * h)
            if foot:
                out[f"{foot}{k + 1}{sd}"] = (0, 0, -sg * lift * 1.5 * h)
    return out


def fan3(a, z=0.0):
    """three pairs of legs spread like a fan"""
    return mir({"Leg1R": (0, a, z), "Leg2R": (0, 0, z), "Leg3R": (0, -a, z)})


def shake(t, a, b, turns, pose, root=(0, 0, 0, 0, 0, 0)):
    """`pose` times a shiver that swells and fades between a and b"""
    w = tremble(t, a, b, turns)
    return scale(pose, w), tuple(v * w for v in root)


def plus(pr, *more):
    pose, root = pr
    for p, r in more:
        pose, root = add(pose, p), tuple(a + b for a, b in zip(root, r))
    return pose, root


# ---------------------------------------------------------------- Talos: everything happens in clicks and thuds
def squat(h, length=4.0):
    """two-part legs with the body lowered by h, feet still flat on the floor"""
    a = math.asin(max(-0.9, min(0.9, h / length)))
    return mir({q: v for k in (1, 2, 3) for q, v in ((f"Leg{k}R", (0, 0, a)), (f"Foot{k}R", (0, 0, -a)))})


TALOS = {**fan3(0.35), "ArmR": (0.42, -0.50, 0), "ForeR": (-0.30, 0.45, 0), "ArmL": (0.10, 0.48, 0), "ClawL": (0.05, -0.60, 0), "ThumbL": (0.10, 0, 0)}


def cogs(a):
    """the gears mesh: nine teeth drive six"""
    return {"Gear1": (0, 0, a), "Gear2": (0, 0, -a), "HubR": (a, 0, 0), "HubL": (a, 0, 0)}


def talos_swim(t):
    a = spun(2, t)
    pose = add(TALOS, cogs(a), tripod(t, 2, 0.34, 0.34, wave=hard, foot="Foot"), {
        "Head": (0.02 * s(2 * t), 0.10 * hard(TAU * t), 0), "Jaw": (-0.10 - 0.10 * hard(TAU * 2 * t), 0, 0),
        "ArmR": (0.10 * s(2 * t, 0.4), 0.05 * s(t), 0), "ForeR": (0.14 * s(2 * t, -0.5), 0, 0), "Hammer": (0.05 * s(2 * t, -1.1), 0, 0.06 * s(t, -0.6)),
        "ArmL": (0.08 * s(t), 0.08 * s(t, 0.5), 0), "ClawL": (0.06 * s(t, -0.6), 0, 0), "ThumbL": (0.30 * max(0, hard(TAU * t)), 0, 0), "Dome": (0, 0, 0.015 * hard(TAU * 2 * t))})
    return pose, up(0.10 * hard(TAU * t), 0.35 + 0.16 * abs(s(2 * t)), 0, 0.02 * s(2 * t, 0.9), 0.03 * s(t, 0.3), 0.045 * hard(TAU * t))


def talos_chase(t):
    """a steam engine off its rails: hammer high, claw snapping, the whole body stamping"""
    pose = add(TALOS, cogs(spun(2, t)), tripod(t, 2, 0.52, 0.55, wave=hard, foot="Foot"), {
        "Head": (0.10 + 0.05 * s(2 * t), 0.06 * s(t), 0), "Jaw": (-0.30 - 0.16 * s(2 * t), 0, 0),
        "ArmR": (0.75 + 0.14 * s(2 * t, 0.3), 0.10, 0), "ForeR": (0.75 + 0.20 * s(2 * t, -0.6), 0, 0), "Hammer": (0.10 * s(2 * t, -1.4), 0, 0.08 * s(t)),
        "ArmL": (0.24 + 0.14 * s(t), -0.10, 0), "ClawL": (0.10 + 0.10 * s(t, -0.6), 0.10, 0), "ThumbL": (0.32 + 0.38 * hard(TAU * t), 0, 0), "Dome": (0.02 * s(2 * t), 0, 0)})
    return pose, up(0.14 * s(t), 1.1 + 0.42 * abs(s(2 * t, 0.4)), 0, 0.10 + 0.05 * s(2 * t, 0.2), 0.05 * s(t), 0.08 * hard(TAU * t))


def talos_idle(t):
    """on watch: the head clicks round from stop to stop, the hammer taps the floor"""
    tap = math.exp(-((t - 0.55) / 0.05) ** 2) + math.exp(-((t - 0.70) / 0.05) ** 2)
    look = tick(t, [0, 0.0, 0.34, 0.34, -0.30, -0.30])
    pose = add(TALOS, cogs(spun(1, t)), {
        "Head": (0.02 * s(t), look, 0), "Jaw": (-0.06 - 0.06 * s(3 * t), 0, 0), "ArmR": (0.22 * tap, 0, 0), "ForeR": (0.12 * tap, 0, 0),
        "ArmL": (0.06 * s(t), 0.05 * s(t, 1), 0), "ClawL": (0.05 * s(t, -0.7), 0, 0), "ThumbL": (0.35 * max(0, tick(t, [0, 1, 0, 0, 1, 0])), 0, 0),
        "Dome": (0, 0.02 * s(2 * t), 0)}, squat(0.12 + 0.12 * s(t)))
    return pose, up(0, -0.12 - 0.12 * s(t), 0, 0, 0.25 * 0.2 * s(t), 0.012 * s(2 * t))


def talos_sleep(t):
    """switched off: settled on its plates, head hanging, one gear still ticking over"""
    b = 0.5 + 0.5 * s(t)
    h = 2.05 - 0.07 * b
    pose = add(TALOS, squat(h), {"Head": (-0.20 + 0.02 * b, 0, 0), "Jaw": (-0.05, 0, 0), "ArmR": (0.18, 0.06, 0), "ForeR": (-0.26, 0, 0), "Hammer": (-0.02, 0, 0),
                                  "ArmL": (0.02, -0.06, 0), "ClawL": (-0.02, 0, 0), "ThumbL": (-0.06, 0, 0),
                                  "Gear1": (0, 0, 0.09 * tick(t, [0, 1, 0, 1])), "Gear2": (0, 0, -0.13 * tick(t, [0, 1, 0, 1]))})
    return pose, up(0, -h, 0, 0, 0, 0)


def talos_wake(t):
    """boots up: a jolt, the gears catch, it rises in three clanks and shows you the hammer"""
    a, z = talos_sleep(0), talos_idle(0)
    c1 = (add(TALOS, squat(1.2), {"Head": (0.15, 0, 0), "ArmR": (0.1, 0, 0), "ForeR": (-0.1, 0, 0)}), up(0, -1.2, 0, 0, 0, 0.05))
    c2 = (add(TALOS, squat(0.3), {"Head": (-0.10, 0.25, 0), "ThumbL": (0.4, 0, 0)}), up(0, -0.3, 0, 0, 0, -0.05))
    roar = (add(TALOS, squat(-0.7), {"Head": (0.28, 0, 0), "Jaw": (-0.55, 0, 0), "ArmR": (1.05, 0.05, 0), "ForeR": (1.05, 0, 0), "ArmL": (0.75, 0.15, 0), "ClawL": (0.25, 0, 0), "ThumbL": (0.85, 0, 0)}), up(0, 1.9, 0.4, 0.22))
    pr = keys(t, (0, a), (0.10, c1, back_out), (0.17, c1), (0.26, c2, back_out), (0.33, c2), (0.50, roar, back_out), (0.80, roar), (1, z))
    turn = TAU * 3 * ease_in(t) if t < 0.8 else TAU * 3 * 0.512 + (t - 0.8) * TAU * 1.5
    return plus(pr, (cogs(turn), up()), shake(t, 0.46, 0.84, 9, {"Hammer": (0, 0, 0.10), "Jaw": (0.14, 0, 0), "Dome": (0, 0, 0.04), "ThumbL": (0.2, 0, 0)}, up(0, 0, 0, 0, 0, 0.035)))


def talos_attack(t):
    """the hammer goes up, everything clicks into place, and it comes down like a forge"""
    rest = (dict(TALOS), up(0, 0.3))
    lift = (add(TALOS, squat(-0.8), {"Head": (0.20, 0, 0), "Jaw": (-0.45, 0, 0), "ArmR": (1.15, 0.30, 0), "ForeR": (1.45, 0, 0), "Hammer": (0.2, 0, 0), "ArmL": (0.45, 0.20, 0), "ClawL": (0.1, 0, 0), "ThumbL": (0.8, 0, 0)}), up(0, 2.6, 1.6, 0.30, -0.12))
    slam = (add(TALOS, squat(0.9), {"Head": (-0.05, 0, 0), "Jaw": (0.02, 0, 0), "ArmR": (-0.20, 0.42, 0), "ForeR": (0.16, 0, 0), "Hammer": (0.06, 0, 0), "ArmL": (0.25, 0.25, 0), "ThumbL": (0.3, 0, 0)}), up(0, -0.75, -2.6, -0.06, 0.16))
    bounce = (add(TALOS, squat(0.2), {"ArmR": (0.05, 0.36, 0), "ForeR": (0.10, 0, 0), "ArmL": (0.3, 0.2, 0), "Head": (0.05, 0, 0)}), up(0, 0.1, -2.4, 0.05, 0.12))
    pr = keys(t, (0, rest), (0.30, lift, ease_out), (0.39, lift), (0.5, slam, ease_in), (0.56, slam), (0.64, bounce, ease_out), (0.74, slam, ease_in), (0.84, slam), (1, rest))
    return plus(pr, (cogs(-0.6 * smooth(t / 0.35) + TAU * 1.5 * ease_out((t - 0.38) / 0.62)), up()),
                shake(t, 0.5, 0.75, 11, {"Dome": (0, 0, 0.05), "Head": (0, 0.06, 0), "ArmL": (0.05, 0, 0)}, up(0, 0.12, 0, 0, 0, 0.03)))


TALOS_CLIPS = ClipSet("TalosCrabClips", [
    ("Swim", "cycle", 53 / 30, talos_swim), ("Chase", "cycle", 0.7, talos_chase), ("Idle", "cycle", 97 / 30, talos_idle),
    ("Sleep", "cycle", 4.0, talos_sleep), ("Attack", "once", 1.0, talos_attack), ("Wake", "once", 1.5, talos_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Marble Turtle: slow, grand, and heavier than it looks
def flaps(a, b, twist=0.0, sweep=0.0, back=0.0):
    """front flippers: a = up at the shoulder, b = more at the elbow"""
    return mir({"FlipR": (twist, -sweep, a), "PawR": (twist * 0.6, -sweep * 0.8, b), "BackR": (0, -back * 0.5, back)})


def flame(t, f=5, a=0.10):
    return {"Flame": (a * s(f * t) + 0.5 * a * s((f + 2) * t, 1), 0.3 * s((f - 2) * t, 2), a * s((f + 1) * t, 0.6))}


def old_man(neck=0.0, head=0.0, yaw=0.0, jaw=0.0, beard=0.0):
    return {"Neck": (neck, yaw * 0.5, 0), "Head": (head, yaw * 0.5, 0), "Jaw": (-jaw, 0, 0), "Beard": (beard, 0, 0)}


def turtle_swim(t):
    pose = add(flaps(0.05 + 0.42 * s(t), 0.05 + 0.42 * s(t, -1.0), 0.22 * s(t, -1.6), 0.05 + 0.10 * s(t, 1.2), 0.18 * s(t, -2.0)), flame(t),
               old_man(0.04 + 0.05 * s(t, 0.4), 0.02 - 0.05 * s(t, 0.2), 0.10 * s(t), 0.05, 0.14 * s(t, -1.0)), {"Tail": (0.1 * s(t, -2.4), 0.18 * s(t, 0.5), 0), "Arch": (0, 0, 0.008 * s(2 * t)), "Sun": (0, 0.25 * s(t), 0)})
    return pose, up(0.05 * s(t), 1.6 - 0.55 * s(t, -0.4), 0, 0.05 * s(t, -1.9), 0.02 * s(t), 0.035 * s(t, 0.5))


def turtle_chase(t):
    """who woke me? four great strokes a second, neck stretched out, mouth open"""
    pose = add(flaps(0.05 + 0.72 * s(t), 0.05 + 0.66 * s(t, -1.0), 0.32 * s(t, -1.6), 0.14 + 0.24 * s(t, 1.2), 0.34 * s(t, -2.0)), flame(t, 5, 0.22),
               old_man(-0.05 + 0.07 * s(t, 0.4), 0.10 - 0.06 * s(t, 0.2), 0.10 * s(t), 0.30 + 0.12 * s(t, 0.6), 0.35 + 0.25 * s(t, -1.0)), {"Tail": (0.2 * s(t, -2.4), 0, 0), "Arch": (0.012 * s(t), 0, 0.014 * s(2 * t)), "Sun": (0, 0.4 * s(t), 0)})
    return pose, up(0, 2.7 - 0.85 * s(t, -0.4), 0.2 * s(t, 1), 0.09 * s(t, -1.9), 0.02 * s(t), 0.04 * s(t, 0.5))


def turtle_idle(t):
    """stands on its flippers and thinks deep thoughts"""
    think = tick(t, [0, 0.34, 0.34, -0.20, -0.36, 0], 0.7)
    pose = add(flaps(-0.13 + 0.03 * s(t), -0.10 + 0.04 * s(t, -0.8), 0, 0.05, -0.10 + 0.02 * s(t)), flame(t, 6),
               old_man(0.14 + 0.03 * s(t), -0.10 + 0.05 * s(t, 0.8), think, 0.03 + 0.05 * max(0, s(4 * t)), 0.06 * s(t, -0.8)), {"Tail": (0, 0.15 * s(2 * t), 0), "Sun": (0, 0.15 * s(t), 0)})
    return pose, up(0, 0.32 + 0.10 * s(t), 0, 0.012 * s(t, 0.6), 0, 0.008 * s(t))


def turtle_sleep(t):
    """flat on the sand like a ruin, head tucked round the side, beard for a pillow"""
    b = s(t)
    pose = add(flaps(-0.03, -0.02, 0, 0.30, -0.02), flame(t, 6, 0.05),
               {"Neck": (0.06 + 0.012 * b, 0.75, 0), "Head": (-0.06, 0.62, 0.0), "Jaw": (-0.03 - 0.03 * max(0, b), 0, 0), "Beard": (1.35, 0, 0), "Tail": (0.05, 0.35, 0)})
    return pose, up(0, -1.72 + 0.06 * b)


def turtle_wake(t):
    a, z = turtle_sleep(0), turtle_idle(0)
    snap = (add(flaps(-0.25, -0.25, 0, 0.1, -0.2), old_man(0.35, 0.10, 0.0, 0.10, -0.5), {"Tail": (0.3, 0, 0)}), up(0, 0.4, 0.3, 0.05))
    glare = (add(flaps(-0.22, -0.15, 0, 0.0, -0.2), old_man(0.10, -0.22, -0.5, 0.0, 0.1)), up(0, 0.8, 0, 0.0))
    rear = (add(flaps(0.75, 0.45, -0.3, -0.05, -0.55), old_man(0.10, 0.10, 0.0, 0.55, -0.4)), up(0, 4.0, 1.0, 0.42))
    stomp = (add(flaps(-0.35, -0.30, 0, 0.0, 0.1), old_man(-0.05, -0.05, 0.0, 0.10, 0.5)), up(0, 0.4, -0.6, -0.07))
    pr = keys(t, (0, a), (0.14, snap, back_out), (0.22, snap), (0.32, glare), (0.40, glare), (0.60, rear, ease_out), (0.68, rear), (0.78, stomp, ease_in), (0.86, stomp), (1, z))
    return plus(pr, (flame(t, 7, 0.25), up()), shake(t, 0.77, 0.97, 9, {"Arch": (0, 0, 0.05), "Sun": (0, 0.7, 0), "Beard": (0.25, 0, 0)}, up(0, 0.10, 0, 0, 0, 0.012)))


def turtle_attack(t):
    """rears up until you see its belly, then drops the whole temple on you, beak first"""
    rest = (add(flaps(0, 0), old_man(0.05, 0, 0, 0.1)), up(0, 1.4))
    rear = (add(flaps(0.95, 0.60, -0.35, -0.10, -0.55), old_man(0.30, 0.15, 0.0, 0.62, -0.5), {"Tail": (-0.3, 0, 0)}), up(0, 5.0, 2.6, 0.55))
    slam = (add(flaps(-0.42, -0.30, 0.2, 0.15, 0.20), old_man(-0.28, 0.00, 0.0, -0.02, 0.8), {"Tail": (0.3, 0, 0)}), up(0, 2.4, -2.9, -0.16))
    pr = keys(t, (0, rest), (0.32, rear, ease_out), (0.40, rear), (0.5, slam, ease_in), (0.76, slam), (1, rest))
    bite = add(old_man(0, 0, 0.35, 0, 0), {"Neck": (0, 0.12, 0)})
    return plus(pr, (flame(t, 7, 0.3), up()), shake(t, 0.5, 0.80, 6, bite, up(0, 0.06, 0, 0, 0.04, 0.03)), shake(t, 0.48, 0.75, 11, {"Arch": (0, 0, 0.05), "Sun": (0, 0.8, 0)}))


TURTLE_CLIPS = ClipSet("MarbleTurtleClips", [
    ("Swim", "cycle", 2.6, turtle_swim), ("Chase", "cycle", 0.9, turtle_chase), ("Idle", "cycle", 5.0, turtle_idle),
    ("Sleep", "cycle", 5.0, turtle_sleep), ("Attack", "once", 1.0, turtle_attack), ("Wake", "once", 1.6, turtle_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Gladiator Lobster: guard up, sword ready, playing to the crowd
GLAD = {**fan3(0.30), "Torso": (0.04, 0, 0), "ArmR": (0.0, -0.42, 0), "ForeR": (0.45, 0.42, 0), "ClawR": (-0.10, 0, 0), "ArmL": (-0.10, 0.10, 0), "ForeL": (0.16, -0.06, 0),
        "Tail1": (0.05, 0, 0), "Tail2": (0.08, 0, 0), "Tail3": (0.08, 0, 0), "Fan": (-0.10, 0, 0), "FanR": (-0.08, 0.18, 0), "FanL": (-0.08, -0.18, 0), "AntR": (0.05, -0.45, 0), "AntL": (0.05, 0.45, 0)}


def tail4(t, a, turns=1, ph=0.0, base=0.0, axis=0):
    out = {}
    for k, n in enumerate(("Tail1", "Tail2", "Tail3", "Fan")):
        v = [0, 0, 0]
        v[axis] = base * (0.7 + 0.15 * k) + a * (0.6 + 0.2 * k) * s(turns * t, ph - 0.7 * k)
        out[n] = tuple(v)
    out["FanL"] = out["FanR"] = out["Fan"]
    return out


def crest(t, a, turns=1, ph=0.0, base=0.0):
    """the plume whips after every move of the head"""
    return {"Plume": (base + a * s(turns * t, ph), 0, 0.4 * a * s(turns * t, ph + 1)), "PlumeB": (1.6 * base + 1.7 * a * s(turns * t, ph - 0.9), 0, 0.9 * a * s(turns * t, ph + 0.2))}


def feel(t, a, turns=1):
    return {"AntR": (a * s(turns * t), 0.8 * a * s(turns * t, 0.7), 0), "AntL": (a * s(turns * t, 1.6), 0.8 * a * s(turns * t, 2.2), 0)}


def glad_swim(t):
    """a proud march: left, right, shield steady, plume nodding"""
    pose = add(GLAD, tripod(t, 2, 0.32, 0.36), tail4(t, 0.09, 2), crest(t, 0.06, 2), feel(t, 0.14), {
        "Torso": (0.02 * s(2 * t), 0.09 * s(t), 0), "Head": (0.03 * s(2 * t, -0.5), -0.09 * s(t), 0), "ArmR": (0.10 * s(2 * t, 0.4), 0.06 * s(t), 0), "ForeR": (0.08 * s(2 * t, -0.3), 0, 0),
        "ArmL": (0.05 * s(2 * t, 0.9), 0.04 * s(t), 0), "ForeL": (0.03 * s(2 * t), 0, 0), "Mouth": (0.14 * s(4 * t), 0, 0), "Skirt": (0, 0, 0.03 * s(t))})
    return pose, up(0.06 * s(t), 0.16 * abs(s(2 * t)), 0, 0.015 * s(2 * t, 0.8), 0.04 * s(t, 0.2), 0.04 * s(t))


def glad_chase(t):
    """charge! low behind the shield, blade levelled and stabbing"""
    stab = max(0.0, s(t)) ** 2
    pose = add(GLAD, tripod(t, 2, 0.55, 0.50), tail4(t, 0.22, 1), crest(t, 0.08, 2, 0, 0.22), {
        "Torso": (-0.30 + 0.05 * s(2 * t), 0.12 - 0.34 * (stab - 0.3), 0), "Head": (0.26 - 0.04 * s(2 * t), -0.10 + 0.28 * (stab - 0.3), 0),
        "ArmR": (0.35 - 0.10 * stab, 0.30, 0), "ForeR": (0.35 - 0.55 * stab, -0.20, 0), "ClawR": (-1.05 + 0.10 * s(t, -0.8), 0, 0),
        "ArmL": (0.30 + 0.06 * s(2 * t), -0.22, 0), "ForeL": (0.05, 0.10, 0), "Mouth": (0.3 * s(3 * t), 0, 0),
        "AntR": (0.85 + 0.12 * s(2 * t), 0.2, 0), "AntL": (0.85 + 0.12 * s(2 * t, 1), -0.2, 0)})
    return pose, up(0.10 * s(t), 0.55 + 0.30 * abs(s(2 * t)), 0, 0.04 * s(2 * t, 0.2), 0.05 * s(t), 0.06 * s(t, 0.5))


def glad_idle(t):
    """bangs his sword on his shield twice, then stares you down"""
    beat = max(math.exp(-((t - 0.42) / 0.028) ** 2), math.exp(-((t - 0.56) / 0.028) ** 2))
    near = smooth((t - 0.26) / 0.1) * (1 - smooth((t - 0.62) / 0.12))
    pose = add(GLAD, tail4(t, 0.05), crest(t, 0.05, 2), feel(t, 0.16, 2), {
        "Torso": (0.02 * s(t), -0.10 * near + 0.05 * s(t), 0), "Head": (0.02 * s(t, 1), 0.12 * near + 0.10 * s(t, 0.4), 0),
        "ArmR": (0.10 * near + 0.03 * s(t), 0.40 * near, 0), "ForeR": (0.05 * near, 0.35 * near + 0.24 * beat, 0), "ClawR": (0, 0, 0.42 * near),
        "ArmL": (0.12 * near, -0.10 * near, 0), "ForeL": (0, -0.16 * near - 0.10 * beat, 0), "Mouth": (0.12 * s(5 * t), 0, 0)})
    return pose, up(0, 0.06 * s(t), 0, 0, 0, 0.012 * s(t))


def glad_sleep(t):
    """knelt down behind the shield, chin on his chest, blade over the shoulder"""
    b = s(t)
    pose = add(fan3(0.40, 0.44), tail4(t, 0.01, 1, 0, 0.02), {
        "Torso": (-0.30 + 0.02 * b, 0, 0), "Head": (-0.30 + 0.03 * s(t, -0.6), 0.10, 0.06), "ArmR": (0.06, -0.30, 0), "ForeR": (0.62, 0.45, 0), "ClawR": (0.42, 0, 0), "ArmL": (0.04, -0.12, 0), "ForeL": (0.20, 0.0, 0),
        "Plume": (-0.05, 0, 0), "PlumeB": (0.10 + 0.04 * s(t, -1), 0, 0), "AntR": (-0.55 + 0.03 * b, -0.5, 0), "AntL": (-0.55 + 0.03 * b, 0.5, 0), "Mouth": (0.08 * b, 0, 0), "FanR": (0, -0.2, 0), "FanL": (0, 0.2, 0)})
    return pose, up(0, -2.20 + 0.05 * b)


def glad_wake(t):
    """on his feet in one jump, a salute to the emperor, then the guard comes up"""
    a, z = glad_sleep(0), glad_idle(0)
    jump = (add(GLAD, {"Torso": (0.10, 0, 0), "Head": (0.20, 0, 0), "ArmR": (0.3, -0.2, 0), "ArmL": (0.2, 0.3, 0), "Plume": (-0.35, 0, 0), "PlumeB": (-0.5, 0, 0)}, fan3(-0.1, -0.35)), up(0, 3.6, 0.4, 0.08))
    salute = (add(GLAD, {"Torso": (0.14, 0, 0), "Head": (0.16, 0, 0), "ArmR": (1.25, 0.36, 0), "ForeR": (-0.10, -0.40, 0), "ClawR": (-0.95, 0, 0), "ArmL": (0.15, 0.55, 0), "ForeL": (0, -0.35, 0), "Plume": (0.15, 0, 0), "PlumeB": (0.25, 0, 0), "Mouth": (0.4, 0, 0)}), up(0, 0.3, 0, 0.05))
    guard = (add(GLAD, {"Torso": (-0.12, 0.10, 0), "ArmL": (0.15, -0.30, 0), "ArmR": (0.35, 0.05, 0), "ForeR": (0.3, 0, 0), "Plume": (-0.15, 0, 0)}), up(0, -0.1, -0.6, -0.02))
    pr = keys(t, (0, a), (0.18, jump, ease_out), (0.30, blend(jump, salute, 0.6), ease_in), (0.42, salute, back_out), (0.66, salute), (0.78, guard, back_out), (0.86, guard), (1, z))
    return plus(pr, shake(t, 0.40, 0.70, 6, {"Plume": (0.05, 0, 0.12), "PlumeB": (0, 0, 0.25), "AntR": (0.2, 0, 0), "AntL": (0.2, 0, 0), "Mouth": (0.2, 0, 0)}))


def glad_attack(t):
    """a shove with the shield, the sword swings right over the top"""
    rest = (dict(GLAD), up())
    wind = (add(GLAD, {"Torso": (0.22, -0.42, 0), "Head": (-0.10, 0.35, 0), "ArmR": (1.65, 0.10, 0), "ForeR": (0.75, -0.2, 0), "ClawR": (0.45, 0, 0), "ArmL": (0.32, -0.38, 0), "ForeL": (0, 0.2, 0), "Plume": (0.2, 0, 0), "PlumeB": (0.3, 0, 0),
                       "AntR": (0.4, 0, 0), "AntL": (0.4, 0, 0), "Mouth": (0.4, 0, 0)}), up(0, 1.3, 1.8, 0.16))
    chop = (add(GLAD, {"Torso": (-0.42, 0.42, 0), "Head": (0.20, -0.30, 0), "ArmR": (-0.10, 0.40, 0), "ForeR": (-0.50, -0.25, 0), "ClawR": (-1.15, 0, 0), "ArmL": (0.10, 0.55, 0), "ForeL": (0, 0.1, 0), "Plume": (-0.3, 0, 0), "PlumeB": (-0.5, 0, 0)}, tail4(0, 0, 1, 0, -0.18)), up(0, 0.2, -3.2, -0.06))
    pr = keys(t, (0, rest), (0.30, wind, ease_out), (0.39, wind), (0.5, chop, ease_in), (0.72, chop), (1, rest))
    return plus(pr, shake(t, 0.5, 0.78, 9, {"ClawR": (0.08, 0, 0.05), "PlumeB": (0.3, 0, 0.1), "AntR": (0.25, 0, 0), "AntL": (0.25, 0, 0)}, up(0, 0.05, 0, 0, 0, 0.02)))


GLAD_CLIPS = ClipSet("GladiatorLobsterClips", [
    ("Swim", "cycle", 1.5, glad_swim), ("Chase", "cycle", 0.66, glad_chase), ("Idle", "cycle", 4.2, glad_idle),
    ("Sleep", "cycle", 4.4, glad_sleep), ("Attack", "once", 1.0, glad_attack), ("Wake", "once", 1.5, glad_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Trident Marlin: a spear that swims
def lance(t, a, lag=0.75, turns=1, ph=0.0):
    out = swish(turns * t, ["Body2", "Tail1", "Tail2", "TailFin"], a, lag=lag, grow=0.8, ph=ph)
    return add(out, {"Head": (0, 0.16 * a * s(turns * t, ph + 0.6), 0)})


def sail(t, fold, a, turns=1, side=0.0):
    """fold = laid flat along the back, a = ripple running from front to back"""
    return {f"Sail{k + 1}": (fold * (1 - 0.12 * k), a * s(turns * t, -0.9 * k), side * s(turns * t, 0.4 - 0.9 * k)) for k in range(3)}


def oars(a, back=0.0, twist=0.0):
    return mir({"PecR": (twist, -back, a), "VentR": (0.3 * a, 0, 0.4 * a)})


def marlin_swim(t):
    pose = add(lance(t, 0.34), sail(t, 0.10, 0.10, 1, 0.08), oars(-0.10 + 0.14 * s(t, 0.4), 0.05), {"Jaw": (-0.05, 0, 0), "Anal": (0, 0, 0.1 * s(t))})
    return pose, up(0.12 * s(t, 2.0), 1.2 + 0.25 * s(t, 0.5), 0, 0.03 * s(t, 1.4), 0.07 * s(t, 3.6), 0.05 * s(t, 0.4))


def marlin_chase(t):
    """sail folded, fins tucked: nothing left but speed and three points"""
    pose = add(lance(t, 0.56, 0.95), sail(t, 1.05, 0.05), oars(0.10 + 0.10 * s(t), 0.55, 0.1), {"Jaw": (-0.16 - 0.10 * s(2 * t), 0, 0)})
    return pose, up(0.16 * s(t, 2.0), 1.6 + 0.20 * s(2 * t, 1), 0.35 * s(2 * t), -0.03 + 0.03 * s(2 * t, 1.4), 0.09 * s(t, 3.6), 0.12 * s(t, 0.4))


def marlin_idle(t):
    """treads water, sail half up, making slow passes with the trident"""
    pose = add(lance(t, 0.20, 0.8, 2), sail(t, 0.28 - 0.22 * s(t), 0.12, 2, 0.10), oars(0.05 + 0.26 * s(2 * t), -0.05, 0.12 * s(2 * t, 1)), {"Head": (0.05 * s(t, 0.5), 0.10 * s(t), 0), "Jaw": (-0.05 - 0.04 * s(2 * t), 0, 0)})
    return pose, up(0.1 * s(t), 1.3 + 0.35 * s(t, 0.8), 0, 0.05 * s(t, 0.5), 0.10 * s(t), 0.04 * s(t, 1))


def marlin_sleep(t):
    """sleeps standing on its own trident, tail adrift above it"""
    b = s(t)
    pose = add(lance(t, 0.10, 0.9), sail(t, 0.85, 0.04), oars(-0.35 + 0.05 * b, 0.15), {"Jaw": (-0.04 - 0.03 * max(0, b), 0, 0), "Body2": (-0.05, 0, 0), "Tail1": (0.10 + 0.03 * b, 0, 0), "Tail2": (0.14 + 0.05 * s(t, -0.8), 0, 0), "TailFin": (0.10, 0, 0)})
    return pose, up(0, 2.55, 0, -0.42 + 0.006 * b, 0, 0.05 * b)


def marlin_wake(t):
    """stuck! tugs once, tugs twice, pops out backwards and puts its sail up"""
    a, z = marlin_sleep(0), marlin_idle(0)
    a2 = (add(a[0], {"Tail1": (-0.2, 0, 0), "Tail2": (-0.3, 0, 0), "TailFin": (-0.3, 0, 0)}, oars(0.5)), up(0, 2.7, 0.25, -0.38))
    pull = (add(a[0], {"Tail1": (0.3, 0, 0), "Tail2": (0.4, 0, 0), "TailFin": (0.4, 0, 0)}, oars(-0.35)), up(0, 2.6, -0.1, -0.45))
    pop = (add(sail(0, -0.10, 0), oars(0.75, -0.3), {"Head": (0.15, 0, 0), "Jaw": (-0.4, 0, 0), "Body2": (0.10, 0, 0), "Tail1": (0.30, 0, 0), "Tail2": (0.35, 0, 0), "TailFin": (0.3, 0, 0)}), up(0, 7.4, 3.0, 0.52))
    show = (add(sail(0, -0.08, 0), oars(0.35, -0.15), {"Jaw": (-0.25, 0, 0), "Head": (-0.05, 0, 0), "Body2": (-0.05, 0, 0)}), up(0, 1.8, -0.6, -0.08))
    pr = keys(t, (0, a), (0.10, a2, ease_out), (0.17, pull), (0.27, a2, ease_out), (0.34, pull), (0.50, pop, ease_out), (0.58, pop), (0.72, show, back_out), (0.86, show), (1, z))
    return plus(pr, shake(t, 0.04, 0.38, 14, {"Body2": (0, 0.10, 0), "Tail1": (0, 0.16, 0), "TailFin": (0, 0.2, 0)}, up(0, 0, 0, 0, 0.012)),
                shake(t, 0.66, 0.96, 7, {"Sail1": (0, 0.2, 0.06), "Sail2": (0, -0.2, 0.06), "Sail3": (0, 0.2, 0), "Head": (0, 0.12, 0)}, up(0, 0, 0, 0, 0.06, 0.05)))


def marlin_attack(t):
    """draws back like a javelin, then drives the trident home with a twist"""
    rest = (add(oars(0, 0.2), sail(0, 0.6, 0)), up(0, 1.4))
    draw = (add(sail(0, -0.05, 0), oars(0.70, -0.3), {"Jaw": (-0.35, 0, 0), "Body2": (0, 0.30, 0), "Tail1": (0, 0.42, 0), "Tail2": (0, 0.45, 0), "TailFin": (0, 0.40, 0), "Head": (0, -0.05, 0)}), up(0, 4.6, 4.2, 0.04, -0.06, -0.65))
    hit = (add(sail(0, 1.15, 0), oars(0.0, 0.75), {"Jaw": (-0.10, 0, 0), "Body2": (0, -0.10, 0), "Tail1": (0, -0.12, 0), "TailFin": (0, -0.15, 0)}), up(0, 1.7, -5.0, -0.05, 0.0, 1.9))
    jab = (add(sail(0, 0.9, 0), oars(0.25, 0.45), {"Jaw": (-0.30, 0, 0)}), up(0, 1.8, -4.2, 0.05, 0.0, 0.25))
    pr = keys(t, (0, rest), (0.30, draw, ease_out), (0.39, draw), (0.5, hit, ease_in), (0.62, jab, ease_out), (0.74, jab), (1, rest))
    return plus(pr, shake(t, 0.28, 0.42, 14, {"TailFin": (0, 0.12, 0), "Head": (0.02, 0, 0)}, up(0, 0.05)), shake(t, 0.5, 0.82, 6, {"Head": (0, 0.10, 0), "Body2": (0, -0.18, 0), "Tail1": (0, -0.24, 0), "Tail2": (0, -0.24, 0)}, up(0, 0, 0, 0, 0.10, 0.08)))


MARLIN_CLIPS = ClipSet("TridentMarlinClips", [
    ("Swim", "cycle", 1.5, marlin_swim), ("Chase", "cycle", 0.6, marlin_chase), ("Idle", "cycle", 3.6, marlin_idle),
    ("Sleep", "cycle", 4.6, marlin_sleep), ("Attack", "once", 1.0, marlin_attack), ("Wake", "once", 1.6, marlin_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Medusa Jelly: a calm stone face over eight bad tempers
WAY = {"A": (0.45, -0.89), "B": (0.90, -0.43), "C": (0.90, 0.43), "D": (0.45, 0.89)}  # which way each snake leans (x, z)


def snake(n, sd, outs, fwd=(0, 0, 0), side=(0, 0, 0)):
    """outs = away from the middle per joint, fwd = towards the front, side = sideways (both snakes of a pair mirrored)"""
    x, z = WAY[n]
    sg = 1 if sd == "R" else -1
    return {f"Sn{n}{k + 1}{sd}": (-z * outs[k] + fwd[k], 0, sg * (x * outs[k] + side[k])) for k in range(3)}


def nest(t, base, amp, turns=1, lag=1.1, fwd=(0, 0, 0), wig=0.16, front=None):
    """all eight: each writhes in its own time, the wave runs down to the head"""
    out = {}
    for i, n in enumerate("ABCD"):
        for sd in "LR":
            ph = 1.7 * i + (0.9 if sd == "R" else 0)
            b = front if front and n in "AB" else base
            o = tuple(b[k] + amp[k] * s(turns * t, ph - lag * k) for k in range(3))
            w = tuple(wig * (0.5 + 0.5 * k) * s(turns * t, ph + 1.9 - lag * k) for k in range(3))
            out.update(snake(n, sd, o, fwd, w))
    return out


def face(brow, jaw=0.0, lift=0.0):
    """brow > 0 = angry, < 0 = surprised"""
    return {"BrowR": (lift, 0, brow), "BrowL": (lift, 0, -brow), "Jaw": (-jaw, 0, 0)}


def beat(t, ph=0.0):
    """a jellyfish pulse: snaps shut, opens slowly (1 = shut)"""
    t = (t + ph) % 1.0
    return ease_out(t / 0.28) if t < 0.28 else 1 - smooth((t - 0.28) / 0.72)


def cobra(k):
    """the two pairs beside the face rear up like cobras, heads bent over to look at you"""
    return mir({"SnB1R": (0.35, 0, 1.55), "SnB2R": (0.0, 0, 1.15), "SnB3R": (0.75, 0, -0.95), "SnC1R": (0.75, 0, 1.75), "SnC2R": (0, 0, 0.85), "SnC3R": (0.55, 0, -0.75)})


def medusa_swim(t):
    out = {}
    for i, n in enumerate("ABCD"):
        for k, sd in enumerate("LR"):
            p = [beat(t, -0.05 * i - 0.10 * j) for j in range(3)]
            out.update(snake(n, sd, (0.62 - 0.50 * p[0], 0.30 - 0.50 * p[1], -0.35 - 0.35 * p[2] + 0.12 * s(t, 1.3 * i + k)), (0, 0, 0.35), (0.05 * s(t, i), 0.10 * s(t, i - 1), 0.14 * s(t, i - 2))))
    pose = add(out, face(0.22 + 0.04 * s(t), 0.05), {"Hair": (0.10 * s(t, -1.4), 0, 0.05 * s(t)), "Rim": (0.02 * s(t), 0, 0)})
    return pose, up(0.08 * s(t), 1.2 + 0.75 * s(t, -1.1), 0, -0.05 + 0.03 * s(t, 1), 0.05 * s(t, 0.5), 0.03 * s(t, 0.8))


def medusa_chase(t):
    """leans into it, snakes streaming and biting at the water in front"""
    out = nest(t, (0.35, 0.10, -0.25), (0.16, 0.26, 0.34), 1, 1.0, (-0.32, -0.12, 0.30), 0.12, front=(0.72, 0.34, -0.10))
    pose = add(out, face(0.36, 0.42 + 0.20 * s(2 * t)), {"Hair": (0.30 + 0.12 * s(2 * t), 0, 0.10 * s(t)), "Rim": (0.03 * s(2 * t), 0, 0)})
    return pose, up(0.15 * s(t), 1.7 + 0.55 * s(t, 0.4), 0, -0.16 + 0.05 * s(t, 1.6), 0.06 * s(t), 0.08 * s(t, 0.8))


def medusa_idle(t):
    pose = add(nest(t, (0.42, 0.05, -0.55), (0.08, 0.20, 0.30), 1, 1.1, (0, 0.05, 0.40), 0.20), face(0.16 + 0.08 * s(t, 1), 0.06 + 0.05 * s(2 * t)),
               {"Hair": (0.05 * s(t), 0, 0.09 * s(t, 0.8))})
    return pose, up(0.1 * s(t, 0.6), 0.5 + 0.30 * s(t), 0, 0.02 * s(t, 1), 0.14 * s(t, 0.2), 0.02 * s(t, 1.5))


def medusa_sleep(t):
    """a toppled statue: the bell on the sand, the snakes spread out flat and curled up"""
    b = s(t)
    out = {}
    for i, n in enumerate("ABCD"):
        for sd in "LR":
            sg, turn = (1 if sd == "R" else -1), (1 if (i + (sd == "R")) % 2 else -1)
            x, z = WAY[n]
            tip = 1.52 if z < 0 else -1.52  # laid over to the front or the back, then turned on the spot
            out.update({f"Sn{n}1{sd}": (tip, 0, sg * math.atan2(x, abs(z))), f"Sn{n}2{sd}": (0, 0, 0.45 * turn), f"Sn{n}3{sd}": (0, 0, 0.95 * turn + 0.05 * s(t, i))})
    pose = add(out, face(-0.10, 0.02 + 0.03 * max(0, b)), {"Hair": (-0.35 + 0.03 * b, 0, 0.05 * s(t, 1))})
    return pose, up(0, -8.05 + 0.09 * b, 0, 0, 0, 0)


def medusa_wake(t):
    a, z = medusa_sleep(0), medusa_idle(0)
    pop = (add(nest(0, (0.15, -0.05, -0.1), (0, 0, 0), wig=0), face(-0.28, 0.5, 0.2), {"Hair": (0.4, 0, 0)}), up(0, 3.2, 0.4, 0.06))
    flare = (add(nest(0, (1.75, 0.50, -0.80), (0, 0, 0), fwd=(0.10, 0.1, 0.35), wig=0), face(0.40, 0.70), {"Hair": (-0.25, 0, 0)}), up(0, 2.2, 0.2, 0.14))
    pr = keys(t, (0, a), (0.20, pop, ease_out), (0.30, pop), (0.48, flare, back_out), (0.80, flare), (1, z))
    hiss = nest(0, (0.10, 0.14, 0.30), (0, 0, 0), wig=0)
    return plus(pr, shake(t, 0.44, 0.88, 8, add(hiss, {"Hair": (0.12, 0, 0.12), "Jaw": (0.12, 0, 0)}), up(0, 0.08, 0, 0, 0.02, 0.03)))


def medusa_attack(t):
    """the look that turns you to stone, and then eight bites at once"""
    rest = (add(nest(0, (0.42, 0.05, -0.45), (0, 0, 0), fwd=(0, 0, 0.35), wig=0), face(0.2, 0.05)), up(0, 1.0))
    rear = (add(nest(0, (0.55, -0.30, -0.5), (0, 0, 0), fwd=(-0.35, -0.1, 0.4), wig=0), cobra(0), face(0.42, 0.55), {"Hair": (0.35, 0, 0)}), up(0, 3.4, 2.2, 0.26))
    strike = (add(nest(0, (0.05, 0.05, 0.0), (0, 0, 0), fwd=(1.00, 0.30, 0.12), wig=0, front=(0.12, 0.10, 0.1)), face(0.45, 0.80), {"Hair": (-0.45, 0, 0)}), up(0, 0.9, -3.0, -0.12))
    pr = keys(t, (0, rest), (0.30, rear, ease_out), (0.40, rear), (0.5, strike, ease_in), (0.74, strike), (1, rest))
    wring = nest(0, (0, 0.10, 0.16), (0, 0, 0), wig=0)
    return plus(pr, shake(t, 0.26, 0.44, 13, {"Hair": (0.08, 0, 0.1), "Jaw": (0.06, 0, 0)}, up(0, 0.05, 0, 0, 0, 0.012)), shake(t, 0.5, 0.80, 7, add(wring, {"Hair": (0.2, 0, 0.1), "Jaw": (0.25, 0, 0)}), up(0.1, 0, 0, 0, 0.06, 0.05)))


MEDUSA_CLIPS = ClipSet("MedusaJellyClips", [
    ("Swim", "cycle", 1.9, medusa_swim), ("Chase", "cycle", 0.8, medusa_chase), ("Idle", "cycle", 3.6, medusa_idle),
    ("Sleep", "cycle", 4.8, medusa_sleep), ("Attack", "once", 1.0, medusa_attack), ("Wake", "once", 1.5, medusa_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Phantom Shark: drifts like smoke until it doesn't
def rags(t, a, turns=1, trail=0.0):
    """the torn, see-through bits always arrive a little later than the shark"""
    return {"DorsalV": (0, a * s(turns * t, -0.9), 0.4 * a * s(turns * t, -1.5)), "Dorsal2": (0, 1.2 * a * s(turns * t, -1.6), 0), "PecVR": (0.6 * a * s(turns * t, -1.0) - trail, 0, 0), "PecVL": (0.6 * a * s(turns * t, -1.4) - trail, 0, 0),
            "PelvicR": (a * s(turns * t, -2.0), 0, 0.5 * a * s(turns * t)), "PelvicL": (a * s(turns * t, -2.4), 0, -0.5 * a * s(turns * t))}


def banner(t, a, turns=2, back=0.0):
    return {"Harpoon": (0.12 * a * s(turns * t, 0.8) + back, 0, 0.10 * a * s(turns * t)), "Flag": (0.35 * a * s(turns * t, 0.4), 1.2 * a * s(turns * t, -0.8), 0)}


def spine(t, a, turns=1, lag=0.75, ph=0.0):
    return add(swish(turns * t, ["Body2", "Tail1", "Tail2", "TailFin"], a, lag=lag, grow=0.8, ph=ph), {"Head": (0, -0.35 * a * s(turns * t, ph + 0.7), 0)})


def pecs(a, back=0.0, twist=0.0):
    return mir({"PecR": (twist, -back, a)})


def phantom_swim(t):
    pose = add(spine(t, 0.30), rags(t, 0.20), banner(t, 0.30, 2), pecs(-0.12 + 0.14 * s(t, 0.5), 0.05, 0.10 * s(t)), {"Jaw": (-0.10 - 0.05 * s(t), 0, 0)})
    return pose, up(0.25 * s(t, 1.0), 0.9 + 0.45 * s(t, 0.2), 0, 0.04 * s(t, 1.4), 0.07 * s(t, 3.4), 0.10 * s(t, 0.6))


def phantom_chase(t):
    """mouth wide open, everything that is torn streaming straight back"""
    pose = add(spine(t, 0.52, 1, 0.95), rags(t, 0.28, 2, 0.12), banner(t, 0.34, 3, 0.30), pecs(0.06 + 0.12 * s(t, 0.4), 0.35, 0.1), {"Jaw": (-0.62 + 0.22 * s(2 * t), 0, 0)})
    return add(pose, {"Head": (0.10 + 0.04 * s(2 * t), 0, 0)}), up(0.22 * s(t, 1.0), 1.5 + 0.30 * s(t, 0.2), 0.3 * s(2 * t), 0.05 * s(2 * t, 1.4), 0.10 * s(t, 3.4), 0.14 * s(t, 0.6))


def phantom_idle(t):
    """hangs in the water and slowly turns its one good eye on you"""
    pose = add(spine(t, 0.16, 2), rags(t, 0.16, 2), banner(t, 0.18, 2), pecs(0.04 + 0.18 * s(2 * t), 0.0, 0.12 * s(2 * t, 1)), {"Jaw": (-0.10 - 0.10 * max(0, s(t, 2.4)), 0, 0), "Head": (0.04 * s(t), 0.24 * s(t), -0.10 * s(t))})
    return pose, up(0.3 * s(t), 0.9 + 0.40 * s(2 * t, 0.8), 0, 0.03 * s(2 * t), 0.12 * s(t, -0.5), 0.05 * s(t))


def phantom_sleep(t):
    """keeled over like a wreck on the sea bed: jaw hanging, flag drooping, one fin in the air"""
    b = s(t)
    pose = add({"Jaw": (-0.30 - 0.04 * b, 0, 0), "Head": (0.04, 0.10, 0.10), "Body2": (0.0, 0.10, 0), "Tail1": (0.0, 0.10, 0), "Tail2": (0.0, 0.08 + 0.03 * b, 0), "TailFin": (0, 0.05 + 0.05 * s(t, -0.8), 0),
                "PecL": (0, 1.05, 0.50), "PecVL": (0, 0, 0), "PecR": (0, -0.25, -0.10 + 0.07 * b), "PecVR": (0.12 * s(t, -0.8), 0, 0), "PelvicL": (0, 0.5, 0.9), "DorsalV": (0, 0.06 * s(t, -1), 0),
                "Harpoon": (0, 0, 0.10), "Flag": (0.05 * b, 0.55 + 0.06 * s(t, -1), 0.2)})
    return pose, up(0, 0.30 + 0.05 * b, 0, 0.03, 0, 0.62)


def phantom_wake(t):
    """floats up stiff as a board, straightens like a vampire out of a coffin, and screams"""
    a, z = phantom_sleep(0), phantom_idle(0)
    stiff = (add(pecs(-0.35, 0.3), {"Jaw": (0.05, 0, 0), "Flag": (0, 0.2, 0)}), up(0, 2.6, 0, 0.0, 0, 0.10))
    coil = (add(pecs(-0.45, 0.45), {"Jaw": (0.05, 0, 0), "Head": (-0.22, 0, 0), "Body2": (-0.10, 0, 0), "Tail1": (-0.15, 0, 0)}), up(0, 2.4, 1.6, -0.10))
    roar = (add(pecs(0.62, -0.30), {"Jaw": (-0.95, 0, 0), "Head": (0.32, 0, 0), "Body2": (0.12, 0, 0), "Tail1": (0.22, 0, 0), "Tail2": (0.28, 0, 0), "TailFin": (0.2, 0, 0), "Harpoon": (0.25, 0, 0)}), up(0, 3.6, -1.6, 0.20))
    pr = keys(t, (0, a), (0.24, stiff), (0.33, stiff), (0.42, coil, ease_out), (0.54, roar, back_out), (0.82, roar), (1, z))
    return plus(pr,
                shake(t, 0.50, 0.88, 9, add({"Head": (0, 0.10, 0.05), "Jaw": (0.10, 0, 0), "Flag": (0, 0.7, 0), "DorsalV": (0, 0.25, 0)}, pecs(0.08)), up(0.05, 0.05, 0, 0, 0.02, 0.03)))


def phantom_attack(t):
    """opens up, bites, and shakes its head like a dog with a slipper"""
    rest = (add(pecs(0, 0.1), {"Jaw": (-0.1, 0, 0)}), up(0, 1.0))
    coil = (add(pecs(0.60, -0.35), {"Jaw": (-1.05, 0, 0), "Head": (0.40, 0, 0), "Body2": (0, 0.28, 0), "Tail1": (0, 0.38, 0), "Tail2": (0, 0.42, 0), "TailFin": (0, 0.40, 0)}), up(0, 3.0, 3.6, 0.16, -0.10, -0.25))
    bite = (add(pecs(-0.10, 0.75), {"Jaw": (0.10, 0, 0), "Head": (-0.16, 0, 0), "Body2": (0, -0.12, 0), "Tail1": (0, -0.14, 0), "TailFin": (0, -0.15, 0), "Harpoon": (0.45, 0, 0)}), up(0, 0.9, -4.6, -0.10, 0, 0.20))
    pr = keys(t, (0, rest), (0.30, coil, ease_out), (0.40, coil), (0.5, bite, ease_in), (0.76, bite), (1, rest))
    return plus(pr, shake(t, 0.26, 0.44, 12, {"Jaw": (0.05, 0, 0), "Flag": (0, 0.4, 0)}),
                shake(t, 0.5, 0.84, 6, {"Head": (0, 0.30, 0.10), "Body2": (0, -0.26, 0), "Tail1": (0, -0.24, 0), "Tail2": (0, -0.24, 0), "Flag": (0, 0.9, 0), "DorsalV": (0, 0.3, 0)}, up(0, 0, 0, 0, 0.12, 0.10)))


PHANTOM_CLIPS = ClipSet("PhantomSharkClips", [
    ("Swim", "cycle", 2.6, phantom_swim), ("Chase", "cycle", 0.8, phantom_chase), ("Idle", "cycle", 4.2, phantom_idle),
    ("Sleep", "cycle", 4.8, phantom_sleep), ("Attack", "once", 1.0, phantom_attack), ("Wake", "once", 1.6, phantom_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Bonefish King: rattles, billows and never forgives a wobbly crown
def bones(t, a, turns=1, lag=0.8, ph=0.0, axis=1):
    out = {}
    for k, n in enumerate(("Spine2", "Spine3", "Spine4", "Tail")):
        v = [0, 0, 0]
        v[axis] = a * (0.7 + 0.35 * k) * s(turns * t, ph - lag * k)
        out[n] = tuple(v)
    out["Skull"] = (0, -0.3 * a * s(turns * t, ph + 0.8), 0) if axis == 1 else (-0.2 * a * s(turns * t, ph + 0.8), 0, 0)
    return out


def rattle(t, a, turns):
    """loose bones: every rib keeps its own time (whole numbers of turns, so loops still close)"""
    return {**{f"Rib{k}": (a * s((turns + k % 3) * t, 1.7 * k), 0, 0.6 * a * s((turns + (k + 1) % 3) * t, 2.1 * k)) for k in range(1, 5)}, "Spikes": (0, 0, 0.6 * a * s(turns * t, 2))}


def cape(t, a, turns=1, base=0.0, ph=0.0):
    """a ripple running down the cape"""
    return {f"Cape{k + 1}": (base * (1.0 - 0.45 * k) + a * (0.5 + 0.5 * k) * s(turns * t, ph - 1.1 * k), 0, 0.35 * a * s(turns * t, ph + 0.6 - 0.8 * k)) for k in range(3)}


def handfins(a, back=0.0):
    return mir({"PecR": (0, -back, a)})



def bone_swim(t):
    pose = add(bones(t, 0.26), rattle(t, 0.05, 3), cape(t, 0.15, 2, 0.02), handfins(-0.10 + 0.24 * s(2 * t), 0.15), {"Jaw": (-0.08 - 0.06 * s(2 * t), 0, 0), "CrownF": (0.04 * s(2 * t, 0.5), 0, 0.05 * s(t))})
    return pose, up(0.12 * s(t, 1), 0.7 + 0.35 * s(t, 0.4), 0, 0.03 * s(t, 1.5), 0.05 * s(t, 3.4), 0.05 * s(t, 0.6))


def bone_chase(t):
    """jaw clattering like castanets, cape flying, one bone short of falling apart"""
    pose = add(bones(t, 0.44, 1, 0.95), rattle(t, 0.10, 4), cape(t, 0.20, 2, -0.16), handfins(0.10 + 0.40 * s(2 * t), 0.35), {"Jaw": (-0.38 + 0.34 * s(2 * t), 0, 0), "CrownF": (0.06 + 0.07 * s(2 * t, 0.5), 0, 0.08 * s(t))})
    return add(pose, {"Skull": (0.10 + 0.08 * s(2 * t, 1), 0, 0)}), up(0.16 * s(t, 1), 1.2 + 0.40 * s(2 * t, 0.4), 0.3 * s(2 * t), 0.05 * s(2 * t, 1.5), 0.09 * s(t, 3.4), 0.09 * s(t, 0.6))


def bone_idle(t):
    """the crown slips down over one eye; he tosses his head, it lands straight; nobody saw that"""
    slip = smooth((t - 0.15) / 0.35) * (1 - (t >= 0.56))
    toss = math.exp(-((t - 0.555) / 0.045) ** 2)
    hop = math.sin(PI * min(1, max(0, (t - 0.54) / 0.10)))
    pose = add(bones(t, 0.10, 2), rattle(t, 0.03 + 0.10 * toss, 3), cape(t, 0.10, 2, 0.06), handfins(0.02 + 0.16 * s(2 * t), 0.05), {
        "Skull": (0.32 * toss - 0.06 * slip, 0.10 * s(t), 0.05 * slip), "CrownF": (-0.10 * slip + 0.15 * hop, 0, 0.30 * slip), "Jaw": (-0.06 - 0.30 * toss - 0.10 * max(0, s(3 * t)) * (t > 0.67), 0, 0)})
    return pose, up(0, 0.55 + 0.25 * s(t, 0.6) + 0.4 * toss, 0, 0.02 * s(t), 0.06 * s(t, 0.4), 0.02 * s(t))


def bone_sleep(t):
    """a heap of bones under a blanket, crown over one eye"""
    b = s(t)
    pose = {"Skull": (0.18, 0.12, 0.10), "Jaw": (0.16 - 0.03 * b, 0, 0), "Spine2": (0.10, 0.25, 0.05), "Spine3": (0.12, 0.32, 0.05), "Spine4": (0.12, 0.36, 0), "Tail": (0.08, 0.35 + 0.03 * b, 0.9),
            "CrownF": (-0.16, 0, 0.34), "Rib1": (0.12, 0, 0.0), "Rib2": (-0.10, 0, 0.0), "Rib3": (0.12, 0, 0), "Rib4": (-0.10, 0, 0), "PecR": (0, -0.5, -0.42), "PecL": (0, 0.5, 0.42),
            "Cape1": (0.06, 0, 0.03 * b), "Cape2": (0.08 + 0.02 * b, 0, 0), "Cape3": (0.10 + 0.03 * s(t, -0.8), 0.08, 0), "Spikes": (-0.05, 0, 0)}
    return pose, up(0, -0.80 + 0.05 * b, 0, -0.06, 0, -0.05)


def bone_wake(t):
    """clack, clack, clack: puts itself together from tail to skull, then lets out the royal scream"""
    a, z = bone_sleep(0), bone_idle(0)
    c1 = (add(a[0], {"Tail": (-0.4, -0.5, -0.9), "Spine4": (-0.35, -0.5, 0), "PecR": (0, 0.3, 0.6), "PecL": (0, -0.3, -0.6)}), up(0, -0.4, 0, 0.05))
    c2 = (add(c1[0], {"Spine3": (-0.30, -0.45, 0), "Spine2": (-0.2, -0.3, 0), "Rib1": (-0.3, 0, 0), "Rib2": (0.3, 0, 0), "Rib3": (-0.3, 0, 0), "Rib4": (0.3, 0, 0)}), up(0, 0.5, 0, 0.10, 0, 0.05))
    c3 = (add(bones(0, 0), {"Skull": (-0.25, 0.0, 0), "CrownF": (0.1, 0, 0), "Jaw": (0.05, 0, 0)}), up(0, 1.2, 0.8, -0.05))
    scream = (add(handfins(0.75, -0.2), {"Skull": (0.42, 0, 0), "Jaw": (-1.0, 0, 0), "CrownF": (0.28, 0, 0), "Spine2": (0.10, 0, 0), "Spine3": (0.15, 0, 0), "Spine4": (0.18, 0, 0), "Tail": (0.15, 0, 0), "Cape1": (-0.40, 0, 0), "Cape2": (-0.25, 0, 0), "Cape3": (0.25, 0, 0)}), up(0, 4.2, -0.8, 0.22))
    pr = keys(t, (0, a), (0.10, c1, back_out), (0.16, c1), (0.26, c2, back_out), (0.32, c2), (0.42, c3, back_out), (0.46, c3), (0.56, scream, back_out), (0.82, scream), (1, z))
    return plus(pr, shake(t, 0.03, 0.44, 12, {"Rib1": (0.12, 0, 0.1), "Rib2": (-0.12, 0, 0.1), "Rib3": (0.12, 0, -0.1), "Rib4": (-0.12, 0, 0.1), "Jaw": (0.10, 0, 0)}),
                shake(t, 0.52, 0.88, 10, {"Skull": (0, 0.06, 0.05), "Jaw": (0.14, 0, 0), "CrownF": (0, 0, 0.12), "Cape2": (0.14, 0, 0), "Cape3": (0.35, 0, 0.1), "Rib1": (0.08, 0, 0), "Rib2": (-0.08, 0, 0), "PecR": (0, 0, 0.1), "PecL": (0, 0, 0.1)}, up(0, 0.05, 0, 0, 0, 0.03)))


def bone_attack(t):
    """the skull shoots out on its neck, bites, and the rest of him catches up"""
    rest = (add(handfins(0.0, 0.1), {"Jaw": (-0.1, 0, 0)}), up(0, 0.8))
    coil = (add(handfins(0.70, -0.2), {"Skull": (0.55, 0, 0), "Jaw": (-1.10, 0, 0), "CrownF": (0.12, 0, 0), "Spine2": (0, 0.35, 0), "Spine3": (0, 0.45, 0), "Spine4": (0, 0.45, 0), "Tail": (0, 0.40, 0), "Cape1": (-0.10, 0, 0), "Cape2": (0.15, 0, 0)}), up(0, 2.4, 3.4, 0.18, -0.10))
    bite = (add(handfins(0.10, 0.65), {"Skull": (-0.24, 0, 0), "Jaw": (0.14, 0, 0), "CrownF": (-0.22, 0, 0), "Spine2": (0, -0.12, 0), "Spine3": (0, -0.12, 0), "Tail": (0, -0.15, 0), "Cape1": (-0.35, 0, 0), "Cape2": (-0.30, 0, 0), "Cape3": (-0.2, 0, 0)}), up(0, 1.0, -4.6, -0.08))
    pr = keys(t, (0, rest), (0.30, coil, ease_out), (0.40, coil), (0.5, bite, ease_in), (0.74, bite), (1, rest))
    return plus(pr, shake(t, 0.28, 0.46, 12, {"Jaw": (0.10, 0, 0), "CrownF": (0, 0, 0.05)}),
                shake(t, 0.5, 0.86, 7, add(rattle(0.13, 0.2, 3), {"Skull": (0, 0.18, 0.12), "CrownF": (0.12, 0, 0.16), "Spine3": (0, -0.2, 0), "Tail": (0, -0.3, 0), "Cape3": (0.3, 0, 0)}), up(0, 0, 0, 0, 0.08, 0.08)))


BONE_CLIPS = ClipSet("BonefishKingClips", [
    ("Swim", "cycle", 1.8, bone_swim), ("Chase", "cycle", 0.7, bone_chase), ("Idle", "cycle", 4.4, bone_idle),
    ("Sleep", "cycle", 4.4, bone_sleep), ("Attack", "once", 1.0, bone_attack), ("Wake", "once", 1.7, bone_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Ghost Ray: a bed sheet with a grudge and a ball on a chain
def sheets(a, b, c, twist=0.0):
    """both wings: up at the shoulder, the middle and the tip"""
    return mir({"Wing1R": (twist, 0, a), "Wing2R": (twist, 0, b), "Wing3R": (twist * 1.4, 0, c)})


def ball_chain(up1, bend=0.0, yaw=0.0):
    """five joints: `up1` at the first link, `bend` at each of the others (+ = down)"""
    return {"Link1": (up1, yaw, 0), "Link2": (bend, yaw, 0), "Link3": (bend, yaw, 0), "Link4": (bend, yaw, 0), "Ball": (bend, yaw, 0)}


def drag(t, a, turns=1, ph=0.0, axis=0):
    out = {}
    for k, n in enumerate(("Drape1", "Link1", "Link2", "Link3", "Link4", "Ball")):
        v = [0, 0, 0]
        v[axis] = a * (0.4 + 0.15 * k) * s(turns * t, ph - 0.55 * k)
        out[n] = tuple(v)
    return out


def spooky(t, a, lift=0.0, turns=1):
    """limp little hands"""
    return {"HandR": (lift + a * s(turns * t), 0, 0.5 * a * s(turns * t, 0.8)), "HandL": (lift + a * s(turns * t, 0.9), 0, -0.5 * a * s(turns * t, 1.6))}


def hood(t, a, turns=1, ph=0.0, base=0.0):
    return {"HoodTop": (base + 0.4 * a * s(turns * t, ph), 0, 0), "Point1": (base + 0.8 * a * s(turns * t, ph - 0.7), 0, 0.6 * a * s(turns * t, ph)), "Point2": (base + 1.6 * a * s(turns * t, ph - 1.5), 1.2 * a * s(turns * t, ph - 0.6), 0)}


def ghost_swim(t):
    pose = add(sheets(0.05 + 0.32 * s(t), 0.02 + 0.40 * s(t, -0.9), 0.05 + 0.50 * s(t, -1.8), 0.10 * s(t, -1.6)), drag(t, 0.22), ball_chain(-0.05, 0.06), spooky(t, 0.20, 0.25), hood(t, 0.10, 1, 1), {"Jaw": (-0.10 - 0.06 * s(t), 0, 0), "Head": (0.05 * s(t, 1), 0, 0)})
    return pose, up(0.1 * s(t, 1), 1.5 - 0.55 * s(t, -0.5), 0, 0.05 * s(t, -1.9), 0.03 * s(t), 0.05 * s(t, 0.6))


def ghost_chase(t):
    """arms out, wailing, the ball bouncing along behind"""
    pose = add(sheets(0.10 + 0.55 * s(t), 0.05 + 0.58 * s(t, -0.9), 0.05 + 0.62 * s(t, -1.8), 0.20 * s(t, -1.6)), drag(t, 0.42), ball_chain(-0.18, 0.05), spooky(t, 0.22, 1.35, 2), hood(t, 0.16, 2, 0, 0.18), {"Jaw": (-0.50 + 0.16 * s(2 * t), 0, 0), "Head": (0.12 + 0.05 * s(2 * t), 0, 0.06 * s(t))})
    return pose, up(0.15 * s(t, 1), 2.4 - 0.80 * s(t, -0.5), 0, 0.09 * s(t, -1.9), 0.05 * s(t), 0.08 * s(t, 0.6))


def ghost_idle(t):
    """hovers, tilts its head and slowly waves one hand"""
    wave = smooth((t - 0.15) / 0.12) * (1 - smooth((t - 0.70) / 0.12))
    pose = add(sheets(-0.10 + 0.14 * s(2 * t), -0.12 + 0.18 * s(2 * t, -0.9), -0.15 + 0.26 * s(2 * t, -1.8)), drag(t, 0.12, 2), ball_chain(0.10, 0.02), spooky(t, 0.12, 0.10, 2), hood(t, 0.09, 2), {
        "Head": (0.03 * s(2 * t), 0.10 * s(t), 0.16 * wave), "Jaw": (-0.06 - 0.12 * wave, 0, 0), "HandR": (1.2 * wave, 0, wave * (0.55 + 0.40 * s(8 * t)))})
    return pose, up(0.15 * s(t), 1.0 + 0.30 * s(2 * t, 0.6), 0, 0.02 * s(2 * t), 0.05 * s(t), 0.03 * s(t))


def ghost_sleep(t):
    """dropped on the floor like laundry, tip of the hood hanging over its face"""
    b = s(t)
    pose = add(sheets(-0.10, -0.08, -0.04 + 0.02 * b), {"Head": (-0.10 + 0.02 * b, 0.0, 0.10), "Jaw": (-0.03 - 0.04 * max(0, b), 0, 0), "HoodTop": (-0.08, 0, 0), "Point1": (-0.45 + 0.03 * b, 0, 0.25), "Point2": (0.25, PI * 0.82, 0.0),
                                                        "HandR": (0.55, 0, 0.75), "HandL": (0.55, 0, -0.75), "Drape1": (0.02, 0, 0), "Link1": (0.20, 0.35, 0), "Link2": (0.12, 0.35, 0), "Link3": (0.0, 0.35, 0), "Link4": (0, 0.35, 0), "Ball": (-0.1, 0.3, 0)})
    return pose, up(0, -1.35 + 0.06 * b)


def ghost_wake(t):
    """the laundry stirs, two hands come up, then BOO"""
    a, z = ghost_sleep(0), ghost_idle(0)
    lump = (add(sheets(-0.45, -0.35, -0.25), {"Head": (-0.25, 0, 0), "HandR": (0.2, 0, 0.1), "HandL": (0.2, 0, -0.1), "HoodTop": (-0.1, 0, 0), "Point1": (-0.2, 0, 0), "Point2": (-0.2, 0.6, 0)}, ball_chain(0.3, 0.05)), up(0, 2.4, 0.3, 0.02))
    low = (add(sheets(-0.75, -0.55, -0.45), {"Head": (-0.35, 0, 0), "HandR": (-0.2, 0, 0.2), "HandL": (-0.2, 0, -0.2), "Point1": (-0.3, 0, 0), "Point2": (-0.3, 0, 0)}, ball_chain(0.35, 0.0)), up(0, 4.4, 1.4, -0.12))
    boo = (add(sheets(0.85, 0.62, 0.50, -0.15), {"Head": (0.18, 0, 0), "Jaw": (-0.85, 0, 0), "HandR": (2.35, 0, 0.75), "HandL": (2.35, 0, -0.75), "HoodTop": (0.10, 0, 0), "Point1": (0.25, 0, 0), "Point2": (0.55, 0, 0)}, ball_chain(-0.15, 0.10)), up(0, 5.0, -1.2, 0.50))
    pr = keys(t, (0, a), (0.20, lump, ease_out), (0.28, lump), (0.42, low), (0.54, boo, back_out), (0.82, boo), (1, z))
    return plus(pr, shake(t, 0.50, 0.88, 8, add(sheets(0.06, 0.12, 0.20), {"HandR": (0.25, 0, 0.2), "HandL": (-0.25, 0, 0.2), "Jaw": (0.12, 0, 0), "Point2": (0.2, 0.3, 0)}), up(0.05, 0.06, 0, 0, 0, 0.03)))


def ghost_attack(t):
    """throws the whole sheet over you: rears up and folds the wings shut round you"""
    rest = (add(sheets(0, 0, 0), ball_chain(0, 0), {"HandR": (0.2, 0, 0), "HandL": (0.2, 0, 0)}), up(0, 1.5))
    load = (add(sheets(0.45, 0.35, 0.30), mir({"Wing1R": (0, -0.30, 0), "Wing2R": (0, -0.2, 0)}), ball_chain(0.35, 0.10), {"Head": (0.20, 0, 0), "Jaw": (-0.30, 0, 0), "HandR": (1.0, 0, 0.2), "HandL": (1.0, 0, -0.2), "Point2": (0.3, 0, 0), "Drape1": (0.2, 0, 0)}), up(0, 5.2, 3.0, 0.34))
    # rears up belly first, so folding the wings "down" closes them round whoever is in front
    wrap = (add(sheets(-0.42, -0.72, -0.62), ball_chain(-0.20, -0.22), {"Drape1": (0.30, 0, 0), "Head": (-0.62, 0, 0), "Jaw": (-0.95, 0, 0), "HandR": (1.35, 0, 0.35), "HandL": (1.35, 0, -0.35),
                                                                       "HoodTop": (0.10, 0, 0), "Point2": (0.45, 0, 0)}), up(0, 7.0, -4.6, 0.85))
    pr = keys(t, (0, rest), (0.28, load, ease_out), (0.38, load), (0.5, wrap, ease_in), (0.72, wrap), (1, rest))
    return plus(pr, shake(t, 0.5, 0.80, 7, add(mir({"Wing1R": (0, 0, 0.06), "Wing2R": (0, 0, 0.12), "Wing3R": (0, 0, 0.16)}), ball_chain(0.08, 0.08), {"Head": (0, 0.14, 0.08), "Jaw": (0.2, 0, 0)}), up(0, 0.08, 0, 0.02, 0.04, 0.05)))


GHOST_CLIPS = ClipSet("GhostRayClips", [
    ("Swim", "cycle", 2.4, ghost_swim), ("Chase", "cycle", 0.9, ghost_chase), ("Idle", "cycle", 4.4, ghost_idle),
    ("Sleep", "cycle", 5.0, ghost_sleep), ("Attack", "once", 1.0, ghost_attack), ("Wake", "once", 1.6, ghost_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Anchor Crab: a wreck on legs that leans on its own anchor
def hold(arm, total, out=0.45, roll=0.0):
    """arm lifted by `arm`; the anchor's own angle is `total`: 0 hangs, pi/2 points ahead, pi stands on its ring"""
    return {"ArmR": (arm, -out, 0), "Chain": (total - arm, 0, 0), "Anchor": (0, (1.0 if total < 2 else -1.0) * out, roll)}


def claw(arm, yaw, bend, snap):
    return {"ArmL": (arm, yaw, 0), "ClawL": (0, bend, 0), "ThumbL": (snap, 0, 0)}


def stalks(rx=0.0, out=0.0, wob=(0, 0)):
    return {"StalkR": (rx + wob[0], 0, -out), "StalkL": (rx + wob[1], 0, out)}


def rigging(t, a, turns=1, ph=0.0):
    return {"Mast": (0.35 * a * s(turns * t, ph + 0.5), 0, a * s(turns * t, ph)), "Sail": (0.10 + 1.6 * a * s(turns * t, ph - 0.8), 0, 0)}


STAND = fan3(0.38)


def anchor_swim(t):
    """hobbles: plant the anchor, heave the ship past it, plant again"""
    pole = s(t)  # the anchor is a walking stick
    pose = add(STAND, tripod(t, 2, 0.30, 0.38), hold(1.22 - 0.05 * s(t, 0.6), 0.34 + 0.40 * pole, 0.42), claw(0.18 + 0.08 * s(t), 0.50, -0.55, 0.18 * max(0, s(2 * t))), stalks(0, 0.06, (0.10 * s(2 * t, 0.6), 0.10 * s(2 * t, 1.4))), rigging(t, 0.05))
    return pose, up(0.12 * s(t), 0.36 + 0.22 * abs(s(2 * t)), 0, 0.03 * s(2 * t, 0.8), 0.04 * s(t), 0.05 * s(t, 0.6))


def anchor_chase(t):
    """anchor brandished overhead, the whole wreck rocking like in a storm"""
    pose = add(STAND, tripod(t, 2, 0.55, 0.52), hold(1.18 + 0.12 * s(2 * t), 3.05 + 0.34 * s(t, -0.6), 0.55, 0.20 * s(t)), claw(0.30 + 0.16 * s(t), 0.55, -0.45, 0.35 + 0.32 * s(2 * t)), stalks(-0.12, 0.10, (0.16 * s(2 * t), 0.16 * s(2 * t, 1.5))), rigging(t, 0.10, 2))
    return pose, up(0.16 * s(t), 0.75 + 0.42 * abs(s(2 * t)), 0, 0.05 + 0.05 * s(2 * t, 0.2), 0.06 * s(t), 0.09 * s(t, 0.5))


def anchor_idle(t):
    """leans on the anchor; the eyes wander off in different directions, then both snap to you"""
    a = tick(t, [0, 0.45, 0.45, -0.25, 0, 0], 0.4)
    c_ = tick(t, [0, -0.25, 0.5, 0.5, 0, 0], 0.4)
    snap = max(0, tick(t, [0, 0, 1, 0, 1, 0], 0.5))
    pose = add(STAND, hold(1.02 + 0.02 * s(t), 0.42 + 0.03 * s(t), 0.42), claw(0.15 + 0.05 * s(t), 0.46, -0.55, 0.40 * snap), stalks(0, 0.05, (0.06 * s(2 * t), 0.06 * s(2 * t, 1))), {"EyeR": (0, a, 0), "EyeL": (0, c_, 0)}, rigging(t, 0.035))
    return pose, up(0.05 * s(t), 0.06 * s(t), 0, 0.012 * s(t, 1), 0, 0.02 * s(t))


def anchor_sleep(t):
    """drops anchor and pulls its head in: only a wreck to be seen, two lights in the stern"""
    b = s(t)
    pose = add(fan3(0.45, 0.42), hold(-0.12, 1.53, 0.30), claw(0.34, 0.10, -0.75, -0.05), {"StalkR": (0.10, 0, -1.05 + 0.03 * b), "StalkL": (0.10, 0, 1.05 - 0.03 * s(t, -0.6)), "EyeR": (0, 0, 0.55), "EyeL": (0, 0, -0.55), "Head": (-0.05, 0, 0)}, rigging(t, 0.03), {"Mast": (0, 0, 0.07)})
    return pose, up(0, -1.80 + 0.05 * b, 0, 0, 0, 0.05)


def anchor_wake(t):
    """one eye up, then the other, then the whole wreck gets up and it is furious"""
    a, z = anchor_sleep(0), anchor_idle(0)
    one = (add(a[0], {"StalkR": (-0.10, 0, 1.10), "EyeR": (0, 0.4, -0.55)}), up(0, -1.75, 0, 0, 0, 0.03))
    two_ = (add(a[0], {"StalkR": (-0.10, 0, 1.10), "EyeR": (0, 0.0, -0.55), "StalkL": (-0.10, 0, -1.10), "EyeL": (0, 0, 0.55)}), up(0, -1.70, 0, 0, 0, 0))
    rise = (add(fan3(0.2, -0.32), hold(1.30, 3.05, 0.60), claw(0.80, 0.75, -0.35, 0.80), stalks(-0.15, 0.15), {"Mast": (0.10, 0, 0), "Head": (0.12, 0, 0)}), up(0, 1.7, 0.6, 0.18))
    pr = keys(t, (0, a), (0.09, one, back_out), (0.18, one), (0.26, two_, back_out), (0.36, two_), (0.53, rise, back_out), (0.82, rise), (1, z))
    return plus(pr, shake(t, 0.46, 0.88, 8, {"Anchor": (0, 0, 0.16), "ThumbL": (0.35, 0, 0), "Mast": (0, 0, 0.08), "Sail": (0.25, 0, 0), "StalkR": (0.10, 0, 0), "StalkL": (-0.10, 0, 0)}, up(0, 0.05, 0, 0, 0, 0.04)))


def anchor_attack(t):
    """over the shoulder, all the way round and flat on the sea bed: everything on deck jumps"""
    rest = (add(STAND, hold(0.9, 0.5, 0.42), claw(0.15, 0.45, -0.5, 0.1)), up(0, 0.2))
    wind = (add(fan3(0.15, -0.22), hold(1.42, 3.30, 1.10), claw(0.50, 0.75, -0.35, 0.6), stalks(0.18, 0.05), {"Mast": (0.10, 0, 0), "Head": (0.10, 0, 0)}), up(0, 1.6, 1.8, 0.24, -0.12))
    slam = (add(fan3(0.50, 0.22), hold(-0.30, 1.62, 0.05), claw(0.40, 0.70, -0.45, 0.5), stalks(-0.35, 0.05), {"Mast": (-0.10, 0, 0), "Sail": (0.5, 0, 0)}), up(0, -0.55, -2.4, -0.03, 0.10))
    bounce = (add(fan3(0.45, 0.10), hold(-0.10, 1.75, 0.05), claw(0.35, 0.65, -0.45, 0.3), stalks(0.12, 0.1), {"Mast": (0.05, 0, 0), "Sail": (0.1, 0, 0)}), up(0, 0.0, -2.2, 0.04, 0.10))
    pr = keys(t, (0, rest), (0.30, wind, ease_out), (0.39, wind), (0.5, slam, ease_in), (0.55, slam), (0.63, bounce, ease_out), (0.72, slam, ease_in), (0.82, slam), (1, rest))
    return plus(pr, shake(t, 0.5, 0.78, 10, {"Mast": (0, 0, 0.07), "StalkR": (0.12, 0, 0.05), "StalkL": (-0.12, 0, 0.05)}, up(0, 0.05, 0, 0, 0, 0.03)))


ANCHOR_CLIPS = ClipSet("AnchorCrabClips", [
    ("Swim", "cycle", 1.8, anchor_swim), ("Chase", "cycle", 0.8, anchor_chase), ("Idle", "cycle", 4.6, anchor_idle),
    ("Sleep", "cycle", 5.0, anchor_sleep), ("Attack", "once", 1.0, anchor_attack), ("Wake", "once", 1.7, anchor_wake),
], {"Attack": 0.5})


# ---------------------------------------------------------------- Captain Octopus: swagger first, swordplay second
def legs8(b=(0.55, -0.80, 0.30, 0.55), c=(-0.30, -0.80, 0.30, 0.55), d=(0.45, 0.82, -0.50), curl=0.0):
    """six walking arms: (turn, slope, second joint, tip) for the two side pairs, (spread, slope, tip) for the pair behind"""
    return mir({"LegBR1": (0, b[0], b[1]), "LegBR2": (0, curl * 0.6, b[2]), "LegBR3": (0, curl, b[3]),
                "LegCR1": (0, c[0], c[1]), "LegCR2": (0, -curl * 0.6, c[2]), "LegCR3": (0, -curl, c[3]),
                "LegDR1": (d[1], d[0], 0), "LegDR2": (d[2], curl * 0.8, 0)})


def strut(t, beats, swing, lift):
    """each arm reaches, plants and pulls; neighbours are a third of a step apart"""
    out = {}
    for i, n in enumerate("BCD"):
        for sd, sg in (("R", 1), ("L", -1)):
            ph = TAU * beats * t + TAU * i / 3 + (PI if sd == "R" else 0)
            h, w = max(0.0, math.cos(ph)), math.sin(ph)
            if n == "D":
                out.update({f"LegD{sd}1": (-lift * h, 0.4 * swing * w * sg, 0), f"LegD{sd}2": (0.9 * lift * h, 0, 0)})
            else:
                out.update({f"Leg{n}{sd}1": (0, sg * swing * w, sg * lift * h), f"Leg{n}{sd}2": (0, sg * 0.4 * swing * w, -sg * 0.3 * lift * h), f"Leg{n}{sd}3": (0, sg * 0.5 * swing * w, -sg * 0.9 * lift * h)})
    return out


def arm(sd, a, b, c_, tool=(0, 0, 0)):
    """a front arm: three (up, outwards) pairs, then what it holds"""
    sg = -1 if sd == "R" else 1
    return {f"ArmA{sd}1": (a[0], sg * a[1], 0), f"ArmA{sd}2": (b[0], sg * b[1], 0), f"ArmA{sd}3": (c_[0], sg * c_[1], 0), "Sword" if sd == "R" else "Hook": tool}


def finery(t, a, turns=1, ph=0.0, tilt=0.0):
    """hat, feather and beard always a beat behind"""
    return {"Brim": (tilt + 0.35 * a * s(turns * t, ph - 0.6), 0, 0.25 * a * s(turns * t, ph)), "Feather": (0.4 * tilt + 1.2 * a * s(turns * t, ph - 1.3), 0, 0.8 * a * s(turns * t, ph - 1)), "Beard": (0.10 + a * s(turns * t, ph - 1.1), 0, 0.5 * a * s(turns * t, ph - 0.4))}


GUARD = {**arm("R", (0.30, 0.75), (0.30, -0.25), (0.15, -0.30), (0.0, 0, -0.10)), **arm("L", (0.05, 0.75), (0.25, -0.45), (0.25, -0.30))}


def captain_swim(t):
    pose = add(GUARD, legs8(), strut(t, 1, 0.34, 0.42), finery(t, 0.10, 2), {
        "Head": (0.03 * s(2 * t), 0.08 * s(t), 0.05 * s(t)), "Mantle": (-0.04 + 0.05 * s(2 * t, -0.7), 0, 0.06 * s(t, -0.6)), "ArmAR1": (0.14 * s(t, 0.5), 0.10 * s(t), 0), "ArmAR3": (0.08 * s(t, -0.6), 0, 0), "Sword": (0.12 * s(t, -1.0), 0, 0),
        "ArmAL1": (-0.14 * s(t, 0.5), 0.10 * s(t), 0), "ArmAL3": (0.12 * s(t, 2.2), 0, 0), "Hook": (0.15 * s(t, 1.5), 0, 0)})
    return pose, up(0.15 * s(t), 0.30 + 0.20 * abs(s(2 * t)), 0, 0.02 * s(2 * t, 0.5), 0.05 * s(t), 0.05 * s(t, 0.3))


def captain_chase(t):
    """all hands! gallops on six arms with the cutlass circling overhead"""
    pose = add(legs8((0.45, -0.70, 0.25, 0.45), (-0.35, -0.72, 0.25, 0.45), (0.40, 0.74, -0.45)), strut(t, 1, 0.58, 0.62), finery(t, 0.16, 2, 0, 0.14),
               arm("R", (0.95 + 0.14 * s(t), 0.55 + 0.18 * s(t, 1.57)), (0.35, -0.2), (0.10, -0.1), (-0.65 + 0.35 * s(t, -0.6), 0, 0.35 * s(t, 0.97))),
               arm("L", (0.35 + 0.10 * s(2 * t), 0.35), (0.15, -0.3), (0.10, -0.2), (0.2 * s(2 * t, 1), 0, 0)), {"Head": (-0.10 + 0.05 * s(2 * t), 0, 0.06 * s(t)), "Mantle": (0.16 + 0.08 * s(2 * t, -0.7), 0, 0.08 * s(t, -0.6))})
    return pose, up(0.15 * s(t), 0.85 + 0.45 * abs(s(2 * t)), 0, -0.04 + 0.05 * s(2 * t, 0.4), 0.06 * s(t), 0.07 * s(t, 0.5))


def captain_idle(t):
    """two flicks of the cutlass, then he scratches his beard with the hook"""
    flick = smooth((t - 0.10) / 0.06) * (1 - smooth((t - 0.17) / 0.05)) + smooth((t - 0.23) / 0.05) * (1 - smooth((t - 0.31) / 0.08))
    scratch = smooth((t - 0.50) / 0.10) * (1 - smooth((t - 0.86) / 0.10))
    toss = math.exp(-((t - 0.21) / 0.08) ** 2)
    pose = add(GUARD, legs8(), finery(t, 0.05, 2), {
        "Head": (0.02 * s(t), -0.14 * toss + 0.16 * scratch, 0.05 * scratch), "Mantle": (0.05 * s(t, -0.6), 0, 0.03 * s(t)), "ArmAR1": (0.55 * toss, 0.10 * toss, 0), "ArmAR2": (0.35 * toss, 0, 0), "Sword": (-1.9 * flick, 0, 0.5 * flick),
        "ArmAL1": (0.05 * scratch, -0.60 * scratch, 0), "ArmAL2": (0.20 * scratch, -0.75 * scratch, 0), "ArmAL3": (0.10 * scratch, (-0.85 + 0.12 * s(10 * t)) * scratch, 0), "Beard": (0.10 * scratch * s(10 * t, 1), 0, 0)})
    for n in ("LegBR3", "LegCL3", "LegDR2"):  # a tip here and there keeps tapping
        ax = 0 if n[3] == "D" else 2
        v = list(pose[n])
        v[ax] += 0.12 * s(3 * t, ord(n[3])) * (1 if n[4] == "R" else -1)
        pose[n] = tuple(v)
    return pose, up(0.05 * s(t), 0.10 * s(t, 0.5), 0, 0.01 * s(t), 0.02 * s(t), 0.015 * s(t, 1))


def captain_sleep(t):
    """hat over his eyes, arms in a heap, cutlass within reach"""
    b = s(t)
    pose = add(legs8((0.40, -0.06, -0.02, 0.05), (-0.45, -0.06, -0.02, 0.05), (0.45, 0.08, 0.0), 0.75), {
        "Head": (-0.04, 0, 0), "Mantle": (-0.30 + 0.025 * b, 0, 0.05), "Brim": (-0.42 - 0.02 * b, 0, 0.0), "Feather": (0.45 + 0.05 * s(t, -0.8), 0, 0), "Beard": (0.55 + 0.03 * b, 0, 0)},
        arm("R", (-0.12, 0.35), (-0.04, -0.2), (0.14, -0.3), (-0.02, 0, -1.45)), arm("L", (-0.10, 0.30), (-0.05, -0.55), (0.10, -0.75), (0, 0, 1.2)))
    return pose, up(0, -2.85 + 0.05 * b)


def captain_wake(t):
    """the hat jumps, the captain jumps after it, and the cutlass is out before he lands"""
    a, z = captain_sleep(0), captain_idle(0)
    jolt = (add(legs8((0.4, -0.15, 0.0, 0.1), (-0.4, -0.15, 0.0, 0.1), (0.4, 0.15, 0)), {"Mantle": (0.15, 0, 0), "Brim": (0.40, 0, 0), "Feather": (-0.3, 0, 0), "Beard": (0.7, 0, 0)}, arm("R", (0.1, 0.5), (0.1, 0), (0.1, 0), (-0.2, 0, -0.9)), arm("L", (0.1, 0.5), (0.1, 0), (0.1, 0), (0, 0, 0.6))), up(0, -1.8, 0.3, 0.04))
    leap = (add(legs8((0.5, -1.15, -0.10, -0.10), (-0.4, -1.15, -0.10, -0.10), (0.35, 1.15, 0.10)), {"Mantle": (0.10, 0, 0), "Brim": (0.10, 0, 0), "Feather": (-0.2, 0, 0), "Beard": (-0.2, 0, 0)}, arm("R", (0.6, 0.8), (0.3, 0), (0.2, 0), (0.2, 0, -0.2)), arm("L", (0.6, 0.8), (0.2, 0), (0.1, 0))), up(0, 4.2, 0.2, 0.06))
    show = (add(legs8((0.62, -0.88, 0.25, 0.6), (-0.42, -0.88, 0.25, 0.6), (0.5, 0.90, -0.5)), {"Head": (0.12, 0, 0), "Mantle": (0.12, 0, 0), "Brim": (0.05, 0, 0), "Beard": (0.3, 0, 0)}, arm("R", (1.05, 0.62), (0.30, 0.0), (0.05, 0), (-1.05, 0, -0.15)), arm("L", (0.55, 1.00), (0.45, 0.0), (0.30, 0.1), (0.1, 0, 0))), up(0, 0.7, 0, 0.08))
    pr = keys(t, (0, a), (0.10, jolt, back_out), (0.18, jolt), (0.33, leap, ease_out), (0.46, show, ease_in), (0.82, show), (1, z))
    return plus(pr, shake(t, 0.45, 0.88, 7, {"Beard": (0.25, 0, 0.12), "Feather": (0.2, 0, 0.1), "Sword": (0.10, 0, 0.12), "Hook": (0.25, 0, 0), "Mantle": (0, 0, 0.05), "Brim": (0.05, 0, 0.05)}, up(0, 0.05, 0, 0, 0, 0.02)))


def captain_attack(t):
    """a big round cut with the cutlass, and the hook right behind it"""
    rest = (add(GUARD, legs8()), up(0, 0.3))
    wind = (add(legs8((0.75, -0.90, 0.2, 0.6), (-0.15, -0.85, 0.25, 0.6), (0.5, 0.85, -0.45)), {"Head": (0.10, 0.12, 0), "Mantle": (0.18, 0, 0), "Brim": (0.10, 0, 0), "Feather": (0.2, 0, 0), "Beard": (0.35, 0, 0)}, arm("R", (1.05, 1.05), (0.40, 0.10), (0.15, 0.0), (-0.95, 0, -0.05)), arm("L", (0.30, 1.05), (0.20, 0.3), (0.2, 0.2))), up(0, 1.5, 1.8, 0.18, -0.22))
    cut = (add(legs8((0.25, -0.75, 0.30, 0.5), (-0.65, -0.70, 0.30, 0.45), (0.4, 0.75, -0.5)), {"Head": (-0.10, -0.10, 0), "Mantle": (-0.25, 0, 0), "Brim": (-0.10, 0, 0), "Feather": (-0.3, 0, 0), "Beard": (0.6, 0, 0)}, arm("R", (0.05, -0.15), (-0.05, -0.15), (-0.05, -0.10), (-1.45, 0, 0.25)), arm("L", (0.45, 1.10), (0.35, 0.2), (0.3, 0.1), (0.3, 0, 0))), up(0, 0.45, -2.8, -0.10, 0.18))
    hook = (add(legs8((0.40, -0.78, 0.30, 0.5), (-0.50, -0.72, 0.30, 0.45), (0.4, 0.75, -0.5)), {"Head": (-0.06, 0.12, 0), "Mantle": (-0.18, 0, 0), "Brim": (-0.05, 0, 0), "Beard": (0.3, 0, 0)}, arm("R", (0.20, 0.55), (0.05, 0.1), (0.05, 0), (-0.9, 0, -0.3)), arm("L", (0.02, -0.15), (-0.02, -0.12), (0.0, -0.1), (-0.65, 0, 0))), up(0, 0.45, -3.2, -0.08, -0.16))
    pr = keys(t, (0, rest), (0.29, wind, ease_out), (0.38, wind), (0.5, cut, ease_in), (0.58, cut), (0.69, hook, ease_in), (0.80, hook), (1, rest))
    return plus(pr, shake(t, 0.5, 0.62, 3, {"Beard": (0.2, 0, 0), "Sword": (0.06, 0, 0)}, up(0, 0, 0, 0, 0, 0.02)), shake(t, 0.68, 0.86, 4, {"Beard": (0.2, 0, 0), "Hook": (0.12, 0, 0), "Feather": (0.2, 0, 0)}, up(0, 0, 0, 0, 0, 0.02)))


CAPTAIN_CLIPS = ClipSet("CaptainOctopusClips", [
    ("Swim", "cycle", 1.6, captain_swim), ("Chase", "cycle", 0.66, captain_chase), ("Idle", "cycle", 4.2, captain_idle),
    ("Sleep", "cycle", 4.8, captain_sleep), ("Attack", "once", 1.0, captain_attack), ("Wake", "once", 1.5, captain_wake),
], {"Attack": 0.5})


# ================================================================ the family
P_TALOS = pal((196, 118, 50), (112, 60, 30), (150, 84, 40), (246, 184, 98), gold=(255, 206, 84), gold2=(196, 134, 40), green=(76, 172, 150), iron=(54, 50, 62), iron2=(96, 92, 110),
              steel=(214, 206, 200), copper=(214, 104, 66), core=(40, 255, 226), lid=(150, 84, 40))
P_TURTLE = pal((238, 234, 224), (176, 172, 176), (206, 202, 200), (255, 254, 248), vein=(202, 200, 206), gold=(255, 196, 54), gold2=(204, 140, 34), moss=(96, 160, 84), moss2=(60, 118, 72),
               frieze=(40, 104, 160), tile=(224, 96, 62), tile2=(182, 66, 48), lid=(200, 196, 198), mouth=(108, 72, 84))
P_GLAD = pal((176, 34, 40), (104, 14, 30), (255, 178, 128), (222, 74, 56), gold=(250, 190, 66), gold2=(180, 116, 34), steel=(214, 224, 234), steel2=(140, 154, 176), leather=(134, 72, 40), leather2=(84, 42, 28),
             plume=(240, 40, 60), plume2=(190, 18, 48), plume3=(150, 10, 40), cloth=(214, 40, 50), tip=(66, 14, 24), lid=(104, 14, 30))
P_MARLIN = pal((136, 38, 132), (74, 20, 92), (250, 240, 226), (206, 84, 190), pink=(236, 140, 190), sail=(160, 60, 190), sail2=(112, 34, 150), gold=(255, 198, 56), gold2=(200, 130, 30), gold3=(255, 240, 150), gem=(60, 220, 255), lid=(96, 26, 108))
P_MEDUSA = pal((158, 156, 168), (98, 96, 114), (190, 188, 198), (206, 204, 214), split=(74, 72, 92), gold=(255, 200, 66), gold2=(196, 134, 40), under=(90, 120, 80), mouth=(44, 20, 50),
               snake=(52, 190, 88), snake2=(20, 104, 62), snake3=(224, 240, 130), asp=(238, 120, 50), asp2=(150, 48, 40), asp3=(255, 224, 150), lid=(120, 118, 134))
P_PHANTOM = pal((150, 214, 196), (72, 132, 134), (226, 255, 242), (242, 255, 250), void=(12, 30, 34), ghost=(70, 255, 160), mist=(130, 236, 200), bone=(240, 244, 220), strap=(34, 26, 42), gum=(94, 60, 90), mouth=(20, 44, 46),
                wood=(150, 104, 66), wood2=(98, 64, 44), iron=(150, 160, 172), flag=(196, 44, 62), flag2=(128, 22, 48), lid=(72, 132, 134))
P_BONE = pal((240, 230, 198), (112, 104, 96), (198, 186, 154), (255, 252, 234), void=(16, 26, 24), glowin=(50, 200, 110), gold=(255, 200, 60), gold2=(196, 132, 36), ruby=(255, 46, 80), emer=(40, 230, 130), sapp=(70, 150, 255),
             cape=(170, 28, 74), cape2=(112, 14, 56), lid=(170, 158, 128))
P_GHOST = pal((226, 220, 250), (120, 104, 180), (190, 180, 236), (252, 250, 255), fold=(186, 174, 234), void=(18, 12, 34), patch=(150, 110, 210), stitch=(74, 50, 120), iron=(58, 58, 74), iron2=(104, 106, 126), iron3=(164, 168, 188), lid=(186, 174, 234))
P_ANCHOR = pal((222, 74, 48), (146, 36, 40), (255, 190, 140), (250, 120, 76), wood=(134, 100, 76), wood2=(106, 76, 62), wood3=(66, 46, 44), stripe=(176, 44, 50), gold=(238, 186, 76), gold2=(170, 116, 44), weed=(84, 140, 92), void=(14, 18, 24), ghost=(70, 255, 140),
              rope=(214, 190, 130), sail=(216, 212, 200), sail2=(166, 160, 158), k=(38, 34, 46), iron=(92, 96, 114), iron2=(120, 126, 146), iron3=(164, 170, 190), iron4=(54, 54, 70), rust=(196, 98, 48), barn=(226, 220, 200), tip=(70, 22, 34), lid=(146, 36, 40))
P_CAPTAIN = pal((222, 62, 128), (146, 26, 92), (255, 196, 214), (250, 110, 164), sucker=(255, 240, 244), coat=(38, 56, 120), coat2=(24, 34, 84), gold=(255, 204, 72), gold2=(196, 136, 40), hat=(34, 30, 46), hat2=(66, 60, 84), ribbon=(200, 40, 60), w=(250, 246, 236),
              feather=(70, 220, 200), feather2=(30, 150, 160), feather3=(190, 255, 240), steel=(206, 216, 230), steel2=(130, 142, 166), leather=(110, 62, 40), lid=(146, 26, 92))
KEYS = {"b": "bone", "#": "iron3","g": "gold2"}

MOBS = [
    Mob("Bronze Talos Crab", "BronzeTalosCrab", talos(), P_TALOS, paint_talos, TALOS_CLIPS, 22, cube_eyes(5, 5, 1, 3, white=(60, 255, 228), pupil=(8, 60, 70), shine=(230, 255, 250)), KEYS),
    Mob("Marble Turtle", "MarbleTurtle", turtle(), P_TURTLE, paint_turtle, TURTLE_CLIPS, 24,
        [Eye("Head", 0, 3, 4, 4, "side", white=(255, 226, 130), pupil=(20, 50, 120), pupil_at=(0, 1), ring=(120, 110, 126)),
         Eye("Head", 0, 3, 3, 4, "front", white=(255, 226, 130), pupil=(20, 50, 120), pupil_at=(1, 1), ring=(120, 110, 126))], KEYS),
    Mob("Gladiator Lobster", "GladiatorLobster", gladiator(), P_GLAD, paint_gladiator, GLAD_CLIPS, 24,
        [Eye("Head", 1, 3, 4, 4, "front", white=(255, 240, 180), pupil=(24, 8, 16), pupil_at=(2, 1)), Eye("Head", 1, 3, 3, 4, "side", white=(255, 240, 180), pupil=(24, 8, 16), pupil_at=(0, 1))], KEYS),
    Mob("Trident Marlin", "TridentMarlin", marlin(), P_MARLIN, paint_marlin, MARLIN_CLIPS, 28,
        [Eye("Head", 2, 3, 4, 4, "side", white=(255, 238, 150), pupil=(26, 8, 40), pupil_at=(0, 1), ring=(255, 198, 56))], KEYS),
    Mob("Medusa Jelly", "MedusaJelly", medusa(), P_MEDUSA, paint_medusa, MEDUSA_CLIPS, 20,
        [Eye("Bell", 4, 5, 6, 5, "front", white=(200, 255, 40), pupil=(20, 60, 10), shine=(255, 255, 220), pupil_at=(2, 0))], KEYS),
    Mob("Phantom Shark", "PhantomShark", phantom(), P_PHANTOM, paint_phantom, PHANTOM_CLIPS, 24,
        [Eye("EyeR", 0, 1, 5, 4, "right", white=(90, 255, 150), pupil=(6, 40, 30), pupil_at=(0, 1)), Eye("EyeR", 0, 1, 5, 4, "front", white=(90, 255, 150), pupil=(6, 40, 30), pupil_at=(1, 1))], KEYS),
    Mob("Bonefish King", "BonefishKing", bonefish(), P_BONE, paint_bonefish, BONE_CLIPS, 24,
        [Eye("Skull", 1, 4, 6, 6, "side", white=(14, 22, 22), pupil=(60, 255, 130), shine=(220, 255, 230), pupil_at=(1, 2), ring=(112, 104, 96))], KEYS),
    Mob("Ghost Ray", "GhostRay", ghostray(), P_GHOST, ghost_eyes, GHOST_CLIPS, 24,
        [Eye("Head", 3, 2, 5, 8, "front", white=(18, 12, 34), pupil=(70, 255, 140), shine=(210, 255, 220), pupil_at=(1, 3))], KEYS),
    Mob("Anchor Crab", "AnchorCrab", anchorcrab(), P_ANCHOR, paint_anchorcrab, ANCHOR_CLIPS, 22,
        [e for e in cube_eyes(6, 5, 2, 4, white=(255, 244, 190), pupil=(24, 10, 24))], KEYS),
    Mob("Captain Octopus", "CaptainOctopus", captain(), P_CAPTAIN, paint_captain, CAPTAIN_CLIPS, 22,
        [Eye("Eyes", 1, 3, 6, 4, "front", white=(255, 238, 150), pupil=(40, 10, 40), pupil_at=(3, 1)), Eye("Eyes", 0, 3, 5, 4, "side", white=(255, 238, 150), pupil=(40, 10, 40), pupil_at=(0, 1))], KEYS),
]
for _m in MOBS:
    _m.P["_b"] = {b.name: b for b in _m.boxes}
    separate(_m)

ZONE = {"SunkenCity": (30, 130, 160), "GhostHarbor": (28, 64, 62)}
CITY = {"BronzeTalosCrab", "MarbleTurtle", "GladiatorLobster", "TridentMarlin", "MedusaJelly"}
_setup, _show = boxlib.setup_render, boxlib.show_only


def setup_render():
    """previews only: glass boxes are drawn see-through (the exported file keeps its one skin)"""
    for m in MOBS:
        for b in m.boxes:
            o = bpy.data.objects.get(f"{m.template}__{b.name}") if b.glass else None
            if o:
                mat = bpy.data.materials.new(f"Glass_{m.template}_{b.name}")
                mat.diffuse_color = tuple(lin(v) for v in b.glass[:3]) + (1 - b.glass[3],)
                o.data.materials.clear()
                o.data.materials.append(mat)
    return _setup()


def show_only(built, template):
    """previews only: each guardian in the water of its own zone"""
    bpy.context.scene.world.color = tuple(lin(v) for v in ZONE["SunkenCity" if template in CITY else "GhostHarbor"])
    return _show(built, template)


if __name__ == "__main__":
    boxlib.setup_render, boxlib.show_only = setup_render, show_only
    run("LostRuins", MOBS, "mobs_lost_b.py")
