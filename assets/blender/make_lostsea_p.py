# The Lost Dimension, scenery kit P: THE PORTAL. A moon gate held by two stone sea dragons, with a galaxy
# whirlpool in it. (The game puts it together and moves it: src/client/MysticPortal.luau.)
#
#   python assets/blender/run_slot.py make_lostsea_p.py                                  full export + the three pictures
#   python assets/blender/run_slot.py make_lostsea_p.py quick out=<dir> only=MysticGate views=front,back   pieces only
#   python assets/blender/run_slot.py make_lostsea_p.py quick out=<dir> scene=night,day [half]             put together
#
# Writes assets/models/LostSeaKit_P.glb (+ LostSeaKit_P_manifest.json), assets/blender/LostSeaKit_P.blend and
# assets/previews/LostSeaKit_P_Night.png, _Day.png, _Pieces.png. Conventions of make_lostsea_b.py: Roblox
# coordinates, 1 unit = 1 stud, front = -Z, mesh objects "<Model>__<Part>", neon parts start with "Glow".
# STANDING models: origin = bottom centre. FLOATING / TURNING models: origin = the exact middle, disc in the XY plane.
import json
import math
import os
import random
import sys
from contextlib import contextmanager

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import make_landmarks as lm  # noqa: E402
import make_lostsea_b as kb  # noqa: E402  (its helpers: loft, box, rock, crack, drape, fog-free studio, png tools)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "quick" in ARGS
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
ONLY = [s for s in OPT.get("only", "").split(",") if s]
ROOT = os.path.abspath(os.path.join(HERE, ".."))
KIT = "LostSeaKit_P"
TAU = math.pi * 2
rng = random.Random(1)
lerp, ring, loft = kb.lerp, kb.ring, kb.loft

# ------------------------------------------------------------------------------------------ palette
STONE = (74, 70, 126)  # dark blue-violet slate
EDGE = (142, 140, 200)  # its pale, worn edges, scales and fins
GOLD = (255, 196, 60)
MOSS = (58, 142, 118)
CYAN = (20, 200, 255)
MAGENTA = (255, 36, 190)
HEART = (120, 226, 255)
DEEP = (44, 10, 112)
DEEP2 = (196, 24, 176)
HAZE = (150, 84, 255)
STAR = (255, 214, 120)
PINK = (255, 96, 196)
WHITE = (255, 255, 255)

MID = 9.2  # height of the opening's middle
OPEN_R = 7.6
FLOOR = 1.4  # top of the dais
HEART_AT = (0, 33, 0)

ZONES = {
    "Night": {"floor": (96, 88, 128), "sky": ((10, 4, 34), (62, 28, 110)), "sun": (0.62, 0.66, 1.0), "power": 1.5, "fill": (0.17, 0.13, 0.36), "amb": 1.0, "rim": (0.95, 0.45, 1.0), "rimpower": 1.0},
    "Day": {"floor": (240, 220, 165), "sky": ((70, 150, 235), (190, 228, 250)), "sun": (1.0, 0.95, 0.84), "power": 3.3, "fill": (0.62, 0.7, 0.85), "amb": 0.85, "rim": (0.8, 0.9, 1.0), "rimpower": 0.5},
}
BUILDERS, ITEMS = [], []


def model(name, size, note, kind="stand", limit=None, glow=None):
    """Registers a builder. kind: stand = origin at the floor, float = origin in the middle."""
    def deco(fn):
        BUILDERS.append({"name": name, "size": size, "note": note, "fn": fn, "kind": kind, "glow": glow,
                         "limit": limit or (4500 if max(size) > 25 else 2200 if max(size) > 12 else 900)})
        return fn
    return deco


# ==========================================================================================
# helpers
# ==========================================================================================
def arc(cx, cy, r, a0, a1, n, sx=1.0, sy=1.0):
    return [(cx + math.cos(math.radians(lerp(a0, a1, i / n))) * r * sx, cy + math.sin(math.radians(lerp(a0, a1, i / n))) * r * sy) for i in range(n + 1)]


def circle(cx, cy, r, n, phase=0.0, sx=1.0, sy=1.0):
    return arc(cx, cy, r, phase, phase + 360 * (n - 1) / n, n - 1, sx, sy)


class Face:
    """A drawing plane: origin + right / up as the onlooker sees them, out = towards the onlooker."""

    def __init__(self, o, right, up):
        self.o, self.r, self.u = Vector(o), Vector(right).normalized(), Vector(up).normalized()
        self.n = self.r.cross(self.u).normalized()

    def at(self, u, v, w=0.0):
        return self.o + self.r * u + self.u * v + self.n * w

    def shifted(self, u, v, turn=0.0, scale=1.0):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        f = Face(self.at(u, v), self.r * c + self.u * s, self.u * c - self.r * s)
        f.k = getattr(self, "k", 1.0) * scale
        return f


def front(z, x=0.0, y=0.0):
    return Face((x, y, z), (-1, 0, 0), (0, 1, 0))


def back(z, x=0.0, y=0.0):
    return Face((x, y, z), (1, 0, 0), (0, 1, 0))


def both(z, x=0.0, y=0.0):
    return front(-z, x, y), back(z, x, y)


def poly(part, face, pts, w1=0.04, w0=None):
    """Filled outline on a face, at height w1; with w0 it gets side walls down to there."""
    k = getattr(face, "k", 1.0)
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    if a < 0:
        pts = pts[::-1]
    top = [face.at(u * k, v * k, w1) for u, v in pts]
    part.f([part.vv(p) for p in top])
    if w0 is not None:
        low = [face.at(u * k, v * k, w0) for u, v in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            part.f([part.vv(p) for p in (low[i], low[j], top[j], top[i])])


def stroke(part, face, pts, w, w1=0.04, w0=None, closed=False, ends=None):
    """Line of width w through the points, mitred; ends = (start, end) width factors for tapered lines."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    L, R = [], []
    for i, p in enumerate(pts):
        a = pts[i - 1] if (closed or i) else p
        b = pts[(i + 1) % n] if (closed or i < n - 1) else p
        d0, d1 = (p - a), (b - p)
        d0, d1 = (d0.normalized() if d0.length > 1e-6 else d1.normalized()), (d1.normalized() if d1.length > 1e-6 else d0.normalized())
        t = (d0 + d1)
        t = t.normalized() if t.length > 1e-6 else d1
        m = Vector((-t.y, t.x))
        s = w / 2 / max(0.45, m.dot(Vector((-d1.y, d1.x))))
        if ends:
            s *= lerp(ends[0], ends[1], i / (n - 1))
        L.append(p + m * s)
        R.append(p - m * s)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        poly(part, face, [tuple(R[i]), tuple(R[j]), tuple(L[j]), tuple(L[i])], w1, w0)


def band(part, face, r0, r1, n, w1=0.04, a0=0.0, a1=360.0, w0=None):
    """Flat ring (or part of one) on a face."""
    for i in range(n):
        a, b = math.radians(lerp(a0, a1, i / n)), math.radians(lerp(a0, a1, (i + 1) / n))
        poly(part, face, [(math.cos(a) * r0, math.sin(a) * r0), (math.cos(a) * r1, math.sin(a) * r1), (math.cos(b) * r1, math.sin(b) * r1), (math.cos(b) * r0, math.sin(b) * r0)], w1, w0)


# small rune signs in a box from -0.5 to 0.5: lists of (points, closed)
RUNES = [
    [([(0, -0.5), (0, 0.5)], 0), ([(-0.34, 0.46), (-0.34, 0.06), (0.34, 0.06), (0.34, 0.46)], 0)],  # trident
    [([(-0.45, 0.12), (-0.2, 0.34), (0.05, 0.12), (0.45, 0.4)], 0), ([(-0.45, -0.3), (-0.2, -0.08), (0.05, -0.3), (0.45, -0.02)], 0)],  # waves
    [([(-0.48, 0), (0, 0.32), (0.48, 0), (0, -0.32)], 1), ([(0, 0.12), (0, -0.12)], 0)],  # eye
    [([(0.24, 0.48), (-0.2, 0.32), (-0.34, 0), (-0.2, -0.32), (0.24, -0.48)], 0), ([(0.12, 0), (0.36, 0)], 0)],  # moon
    [([(0, -0.5), (0, 0.5)], 0), ([(-0.42, -0.25), (0.42, 0.25)], 0), ([(-0.42, 0.25), (0.42, -0.25)], 0)],  # star
    [([(-0.4, 0.45), (0, -0.48), (0.4, 0.45)], 0), ([(-0.24, 0.4), (0.24, 0.4)], 0)],  # fang
    [([(0.05, 0.02), (0.2, 0.2), (-0.1, 0.36), (-0.34, 0.05), (-0.15, -0.36), (0.3, -0.36), (0.45, 0.05)], 0)],  # shell
    [([(0.46, 0.3), (-0.12, -0.28), (-0.45, 0), (-0.12, 0.28), (0.46, -0.3)], 0)],  # fish
    [([(-0.42, 0.48), (-0.34, 0.02), (0, -0.12), (0.34, 0.02), (0.42, 0.48)], 0), ([(0, -0.12), (0, -0.5)], 0)],  # horns
    [([(-0.36, -0.46), (-0.36, 0.16), (0, 0.46), (0.36, 0.16), (0.36, -0.46)], 0), ([(0, -0.24), (0, 0.08)], 0)],  # gate
    [([(-0.3, -0.48), (0.3, -0.12), (-0.3, 0.16), (0.24, 0.48)], 0)],  # bolt
    [([(0, 0.5), (0.3, 0.08), (0, -0.2), (-0.3, 0.08)], 1), ([(-0.3, -0.42), (0.3, -0.42)], 0)],  # drop
]


def rune(part, face, i, size, w=0.17, w1=0.04, w0=None):
    for pts, closed in RUNES[i % len(RUNES)]:
        stroke(part, face, [(x * size, y * size) for x, y in pts], w * size, w1, w0, closed)


def spline(ctrl, step):
    """Catmull-Rom through (position, radius) controls -> evenly spaced samples (position, radius, tangent, length so far)."""
    P = [Vector(c[0]) for c in ctrl]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    R = [c[1] for c in ctrl]
    R = [R[0]] + R + [R[-1]]
    dense = []
    for i in range(1, len(P) - 2):
        for k in range(24):
            t = k / 24
            q = 0.5 * (2 * P[i] + (P[i + 1] - P[i - 1]) * t + (2 * P[i - 1] - 5 * P[i] + 4 * P[i + 1] - P[i + 2]) * t * t + (3 * P[i] - P[i - 1] - 3 * P[i + 1] + P[i + 2]) * t ** 3)
            dense.append((q, lerp(R[i], R[i + 1], t * t * (3 - 2 * t))))
    dense.append((P[-2], R[-2]))
    cum = [0.0]
    for (a, _), (b, _) in zip(dense, dense[1:]):
        cum.append(cum[-1] + (b - a).length)
    n = max(2, round(cum[-1] / step))
    out, j = [], 0
    for k in range(n + 1):
        s = cum[-1] * k / n
        while j < len(cum) - 2 and cum[j + 1] < s:
            j += 1
        t = (s - cum[j]) / max(1e-6, cum[j + 1] - cum[j])
        out.append([dense[j][0].lerp(dense[j + 1][0], t), lerp(dense[j][1], dense[j + 1][1], t), None, s])
    for k in range(n + 1):
        out[k][2] = (out[min(n, k + 1)][0] - out[max(0, k - 1)][0]).normalized()
    return out


def horn(part, pts, r0, n=5, caps=True, flat=1.0, up=None):
    """Curved spike: tube that ends in a point."""
    pts = [Vector(p) for p in pts]
    k = len(pts) - 1
    part.tube(pts, [max(0.015, r0 * (1 - (i / k) ** 1.4)) for i in range(k + 1)], segs=n, caps=caps, up=up)


@contextmanager
def mirrored(m, on=True):
    """What is built inside the block is flipped to the other side (x -> -x), faces turned back outwards."""
    start = {id(p): (len(p.bm.verts), len(p.bm.faces)) for p in m.parts}
    yield
    if on:
        for p in m.parts:
            nv, nf = start.get(id(p), (0, 0))
            for v in list(p.bm.verts)[nv:]:
                v.co.x = -v.co.x
            for f in list(p.bm.faces)[nf:]:
                f.normal_flip()


# ==========================================================================================
# THE GATE
# ==========================================================================================
SPINE = [  # the right dragon from the tip of the tail to the back of the head: (position, radius)
    ((16.0, 8.8, -3.0), 0.16), ((16.2, 6.2, -3.7), 0.5), ((15.6, 3.7, -4.5), 0.95), ((13.7, 2.65, -4.9), 1.25), ((11.7, 3.3, -4.8), 1.5),
    ((10.6, 5.4, -4.2), 1.75), ((10.6, 8.2, -3.6), 1.95), ((11.5, 11.2, -2.7), 2.05), ((12.1, 14.4, -1.2), 2.1), ((11.6, 17.6, 0.1), 2.1),
    ((10.4, 20.6, 0.5), 2.0), ((10.1, 23.6, 0.3), 1.85), ((11.4, 26.7, 0.0), 1.7), ((12.9, 29.6, 0.0), 1.6), ((12.6, 32.5, 0.0), 1.55), ((10.7, 34.3, 0.0), 1.5),
]


def frames(ctrl, step, zb=0.0):
    """Spline samples with a frame: tangent t, back d (left of the way it goes, seen from behind), side s."""
    out = []
    for p, r, t, l in spline(ctrl, step):
        d = Vector((t.y, -t.x, 0.0))
        d = d - t * d.dot(t)
        d = d.normalized() if d.length > 1e-3 else Vector((0, 1, 0))
        out.append((p, r, t, d, t.cross(d).normalized(), l))
    return out


def serpent(stone, edge, fr, sides=8, plates=True, fin=(1.0, 1.0), scale_every=1, caps=(True, True), fin_until=1.0):
    """Body of a sea serpent along frames: tube, belly plates, overlapping scales, a sail of spines."""
    n = len(fr) - 1

    def skin(p, r, d, s, a, lift=0.0):
        seg = 360 / sides
        k = math.cos(math.radians(seg / 2)) / math.cos(math.radians(((a % seg) - seg / 2)))
        a = math.radians(a)
        return p + (d * math.cos(a) + s * math.sin(a)) * (r * k + lift)
    loft(stone, [[skin(p, r, d, s, 360 * k / sides) for k in range(sides)] for p, r, t, d, s, _ in fr], *caps)

    def mid(i, f):
        a, b = fr[i], fr[min(n, i + 1)]
        return a[0].lerp(b[0], f), lerp(a[1], b[1], f), a[3].lerp(b[3], f).normalized(), a[4].lerp(b[4], f).normalized()
    for i in range(n):
        p, r, t, d, s, _ = fr[i]
        q, r2, t2, d2, s2, _ = fr[i + 1]
        big = min(1.0, r / 1.2)
        if r < 0.3:
            continue
        # belly: shingled plates, the headward end tucked under
        if plates:
            hi, lo = 0.17 * big, 0.03
            A = [skin(p, r, d, s, a, hi) for a in (134, 180, 226)]
            B = [skin(q, r2, d2, s2, a, lo) for a in (134, 180, 226)]
            C = [skin(p, r, d, s, a, -0.05) for a in (134, 180, 226)]
            for k in range(2):
                kb.quad_out(edge, [A[k], A[k + 1], B[k + 1], B[k]], -d)
                kb.quad_out(edge, [C[k], C[k + 1], A[k + 1], A[k]], -t)
        # scales: two folded triangles each, in alternating rows
        if i % scale_every == 0:
            for a in ((32, 88), (60,))[i // scale_every % 2]:
                for sg in (1, -1):
                    pc, rc, dc, sc = mid(i, 0.45)
                    w = {32: 21, 60: 17, 88: 19}[a]
                    up = skin(*mid(i, 1.0), a * sg, 0.02)
                    tail = skin(*mid(max(0, i - 1), 0.72), a * sg, 0.34 * big)
                    l1 = skin(pc, rc, dc, sc, a * sg - w, 0.02)
                    l2 = skin(pc, rc, dc, sc, a * sg + w, 0.02)
                    out = dc * math.cos(math.radians(a)) + sc * math.sin(math.radians(a * sg))
                    part = stone if a == 88 else edge  # pale along the back, dark on the flanks
                    kb.quad_out(part, [up, l1, tail], out)
                    kb.quad_out(part, [up, tail, l2], out)
        # the sail: spines swept back towards the tail, webbed in between
        u = i / n
        if fin and u < fin_until:
            h = lerp(fin[0], fin[1], u) * min(1, r / 0.9)
            base0, base1 = p + d * r * 0.9, q + d2 * r2 * 0.9
            tip = p + d * (r + h) - t * h * 0.75
            low = base1.lerp(q + d2 * (r2 + h), 0.42) - t2 * h * 0.3
            for sg in (1, -1):
                e = s * sg * 0.2 * big
                kb.quad_out(edge, [base0 + e, base1 + e, low], s * sg)
                kb.quad_out(edge, [base0 + e, low, tip], s * sg)
            kb.quad_out(edge, [base0 + s * 0.2 * big, base0 - s * 0.2 * big, tip], -t)


class Head:
    """Drawing frame of a dragon head: f = forward, u = up, s = side (towards the front of the gate)."""

    def __init__(self, o, f, u, k=1.0):
        self.o, self.k = Vector(o), k
        self.f = Vector(f).normalized()
        self.u = (Vector(u) - self.f * Vector(u).dot(self.f)).normalized()
        self.s = self.f.cross(self.u)

    def __call__(self, f, u, s=0.0):
        return self.o + (self.f * f + self.u * u + self.s * s) * self.k

    def tilted(self, f, u, deg):
        """The same frame, nodded by deg (+ = up) about the hinge (f, u)."""
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        return Head(self(f, u), self.f * c + self.u * s, self.u * c - self.f * s, self.k)


def skull(part, h, stations, caps=(True, True)):
    """Loft through head sections (f, half width, top, bottom, height of the widest place 0..1, flatness of the top)."""
    rings = []
    for f, w, yt, yb, wide, flat in stations:
        ym = lerp(yb, yt, wide)
        half = [(0, yt), (w * flat, lerp(ym, yt, 0.86)), (w, ym), (w * 0.86, lerp(yb, ym, 0.35)), (w * 0.42, yb)]
        rings.append([h(f, u, s) for s, u in half] + [h(f, u, -s) for s, u in reversed(half[1:])])
    loft(part, rings, *caps)


def web(part, root, tips, mids=None, valley=0.74, spine=None, spine_r=0.13, sides=3):
    """Webbed fin: a fan of spines with skin in between, both sides."""
    root = Vector(root)
    tips = [Vector(t) for t in tips]
    mids = [Vector(q) for q in mids] if mids else [root.lerp(t, 0.55) for t in tips]
    for i in range(len(tips) - 1):
        v = root.lerp(tips[i].lerp(tips[i + 1], 0.5), valley)
        for a, b, c in ((root, mids[i], mids[i + 1]), (mids[i], tips[i], v), (mids[i], v, mids[i + 1]), (mids[i + 1], v, tips[i + 1])):
            part.dtri(a, b, c)
    if spine:
        for q, t in zip(mids, tips):
            spine.tube([root, q, t.lerp(t + (t - q), 0.1)], [spine_r * 1.5, spine_r, 0.02], segs=sides, caps=False)


def dragon(P, who):
    """One sea dragon, built as the right one. who = 1 right, -1 left (a few things differ: they are two persons)."""
    stone, edge, gold, moss, eyes = P["Stone"], P["StoneEdge"], P["Gold"], P["Moss"], P["GlowEyes"]
    fr = frames(SPINE, 1.7)
    n = len(fr) - 1
    serpent(stone, edge, fr, fin=(0.7, 1.75), caps=(False, False))

    def at(l):  # frame at a length along the body, counted from the head
        L = fr[-1][5] - l
        i = min(range(n + 1), key=lambda k: abs(fr[k][5] - L))
        return fr[i]
    # tail fluke
    p, r, t, d, s, _ = fr[0]
    web(edge, p + t * 0.9, [p - t * 0.4 + d * 2.0, p - t * 2.3 + d * 1.5 - s * 0.3, p - t * 3.1, p - t * 2.2 - d * 1.5 + s * 0.3, p - t * 0.2 - d * 1.9], valley=0.6)
    # gold collars
    for l, w in ((5.0, 0.5), (28.0, 0.55)):
        p, r, t, d, s, _ = at(l)
        prof = ((-w, 0.02), (-w * 0.8, 0.3), (w * 0.8, 0.3), (w, 0.02))
        rings = [[p + t * a + (d * math.cos(TAU * k / 8) + s * math.sin(TAU * k / 8)) * (r * 1.0 + b) for k in range(8)] for a, b in prof]
        loft(gold, rings, False, False)
        for sg in (1, -1):  # a glowing jewel on each side of the collar
            c = p + s * sg * (r * 0.98 + 0.3)
            q = [c + t * 0.42, c + d * 0.55, c - t * 0.42, c - d * 0.55]
            top = c + s * sg * 0.22
            for k in range(4):
                kb.quad_out(eyes, [q[k], q[(k + 1) % 4], top], s * sg)

    # ---- the head
    h = Head((10.35, 34.5, 0.0), (-1.0, -0.07, 0.0), (0, 1, 0), 1.03)
    skull(stone, h, [(-1.0, 1.2, 1.15, -1.45, 0.5, 0.7), (0.5, 1.72, 1.6, -1.55, 0.5, 0.72), (1.9, 1.95, 1.78, -1.15, 0.45, 0.66), (3.1, 1.55, 1.5, -0.62, 0.36, 0.6),
                     (4.3, 1.08, 0.92, -0.5, 0.36, 0.62), (5.7, 0.98, 0.72, -0.52, 0.36, 0.7), (6.9, 1.16, 1.08, -0.5, 0.4, 0.62), (7.7, 0.96, 0.98, -0.62, 0.4, 0.55), (8.35, 0.34, 0.3, -0.95, 0.5, 0.5)], (False, True))
    jaw = h.tilted(1.2, -1.05, -25)
    skull(stone, jaw, [(-0.6, 1.35, 0.35, -0.75, 0.6, 0.9), (1.0, 1.32, 0.1, -0.95, 0.7, 0.92), (3.0, 0.92, 0.02, -0.72, 0.7, 0.92), (4.6, 0.84, 0.06, -0.66, 0.7, 0.92), (5.6, 0.72, 0.22, -0.6, 0.7, 0.9), (6.1, 0.3, 0.3, -0.2, 0.6, 0.8)])
    # tongue
    edge.tube([jaw(0.8, 0.3), jaw(2.4, 0.42), jaw(3.8, 0.85), jaw(4.7, 1.5)], [0.42, 0.4, 0.3, 0.04], segs=3, caps=False)
    for sg in (1, -1):
        # teeth
        for f, w, ln in ((7.45, 0.72, 1.25), (6.3, 1.0, 0.7), (5.3, 0.92, 0.62), (4.3, 1.0, 0.8), (3.3, 1.25, 0.6)):
            b = h(f, -0.42, w * sg)
            horn(edge, [b, b + (h.u * -1.0 - h.f * 0.12) * ln], 0.25 if ln > 1 else 0.2, 3, False)
        for f, w, ln in ((5.45, 0.55, 1.15), (4.3, 0.75, 0.6), (3.2, 0.82, 0.55), (2.1, 1.0, 0.5)):
            b = jaw(f, 0.02, w * sg)
            horn(edge, [b, b + (jaw.u * 1.0 - jaw.f * 0.12) * ln], 0.24 if ln > 1 else 0.19, 3, False)
        # eye: a burning almond with a slit, deep under an angry brow
        out = (h.s * sg * 1.0 + h.f * 0.42 + h.u * 0.1).normalized()
        c = h(2.62, 0.62, 1.8 * sg)
        ef = (h.f - out * h.f.dot(out) - h.u * 0.16).normalized()
        eu = out.cross(ef) * (1 if out.cross(ef).dot(h.u) > 0 else -1)
        almond = [(0.98, -0.2), (0.55, 0.22), (0.0, 0.5), (-0.6, 0.46), (-1.0, 0.1), (-0.55, -0.32), (0.0, -0.46), (0.55, -0.42)]
        rim = [c + ef * x + eu * y for x, y in almond]
        for k in range(8):
            kb.quad_out(eyes, [rim[k], rim[(k + 1) % 8], c + out * 0.3], out)
        sl = [c + out * 0.33 + ef * x + eu * y for x, y in ((0.13, 0.0), (0.0, 0.46), (-0.13, 0.0), (0.0, -0.44))]
        kb.quad_out(stone, sl, out)
        # socket under the eye + brow that sweeps up into a spike
        edge.tube([h(3.75, 0.2, 1.38 * sg), h(2.9, -0.05, 1.82 * sg), h(1.6, 0.1, 2.06 * sg)], [0.1, 0.17, 0.06], segs=4, caps=False)
        edge.tube([h(4.3, 0.78, 0.92 * sg), h(3.3, 1.16, 1.62 * sg), h(2.2, 1.55, 2.02 * sg), h(0.9, 2.15, 2.15 * sg), h(-0.5, 3.0, 2.3 * sg)], [0.14, 0.34, 0.42, 0.28, 0.02], segs=5, caps=False)
        # nostril
        edge.tube([h(7.5, 0.72, 0.86 * sg), h(6.9, 1.02, 1.12 * sg), h(6.3, 0.86, 1.12 * sg)], [0.12, 0.27, 0.05], segs=4, caps=False)
        # antlers
        full = who > 0 or sg > 0
        main = [h(0.7, 1.45, 0.75 * sg), h(-0.6, 2.35, 1.15 * sg), h(-2.3, 2.7, 1.65 * sg), h(-3.9, 2.55, 2.0 * sg), h(-5.3, 2.8, 2.1 * sg), h(-6.2, 3.1, 1.95 * sg)]
        if full:
            gold.tube(main, [0.58, 0.54, 0.46, 0.36, 0.24, 0.02], segs=5, caps=False)
            horn(gold, [h(-1.8, 2.6, 1.5 * sg), h(-2.3, 3.1, 1.9 * sg), h(-3.3, 3.45, 2.0 * sg)], 0.33, 4, False)
        else:  # broken off in some old fight
            gold.tube([*main[:2], h(-1.7, 2.75, 1.5 * sg)], [0.5, 0.46, 0.4], segs=6)
        loft(edge, [[h(0.95 - 0.5 * q, 1.35 + 0.35 * q, 0.7 * sg) + (h.u * 0.8 * math.cos(TAU * k / 6) + h.s * math.sin(TAU * k / 6) + h.f * 0.55 * math.cos(TAU * k / 6)) * rr for k in range(6)] for q, rr in ((0, 0.62), (1, 0.6))], False, True)
        # ear fin
        web(edge, h(0.5, -0.2, 1.6 * sg), [h(-0.9, 2.2, 2.9 * sg), h(-2.5, 1.35, 3.5 * sg), h(-3.0, -0.1, 3.6 * sg), h(-2.5, -1.5, 3.2 * sg), h(-1.0, -2.3, 2.5 * sg)], valley=0.68)
        # whiskers
        k = 1.0 if who > 0 else 0.86
        way = [h(6.8, 0.25, 1.05 * sg), h(7.4, -0.2, 2.0 * sg), h(6.3, -1.7, 2.9 * sg), h(4.4, -2.9 * k, 3.2 * sg), h(2.6, -2.7 * k, 3.1 * sg), h(1.9, -1.5 * k, 3.0 * sg), h(2.7, -1.0 * k, 3.0 * sg)]
        way = spline([(q, 0.2 - 0.028 * i) for i, q in enumerate(way)], 0.92)
        gold.tube([q[0] for q in way], [*[q[1] for q in way[:-1]], 0.02], segs=3, caps=False)
        # beard along the jaw
        for f, w, ln in ((5.3, 0.45, 1.8), (3.3, 0.75, 1.4)):
            b = jaw(f, -0.5, w * sg)
            horn(edge, [b, b - jaw.u * 0.5 * ln - jaw.f * 0.12 * ln, b - jaw.u * 0.95 * ln - jaw.f * 0.55 * ln], 0.3, 3, False)
    # small gold crown: three points between the antlers
    for f, ln in ((2.4, 0.9), (1.2, 1.5), (0.0, 1.1)):
        b = h(f, 1.6, 0)
        horn(gold, [b, b + h.u * ln * 0.6 - h.f * 0.15 * ln, b + h.u * ln - h.f * 0.6 * ln], 0.3, 4, False)
    # mane: flames of stone round the back of the head
    for l, angs, ln in ((0.6, (-104, -62, -21, 21, 62, 104), 3.3), (2.6, (-84, -42, 0, 42, 84), 3.0)):
        p, r, t, d, s, _ = at(l)
        for a in angs:
            o = d * math.cos(math.radians(a)) + s * math.sin(math.radians(a))
            lk = ln * rng.uniform(0.82, 1.1)
            b = p + o * r * 0.8
            edge.tube([b, b + o * lk * 0.42 - t * lk * 0.2, b + o * lk * 0.6 - t * lk * 0.62, b + o * lk * 0.98 - t * lk * 0.98], [0.56, 0.5, 0.33, 0.02], segs=3, caps=False, up=tuple(o))

    # ---- arms: it clutches the ring with both hands
    for zs in (-1, 1):
        a = math.radians(47)
        c, sn = math.cos(a), math.sin(a)

        def rim(r, tang, z):  # a point on the ring: radius, along the ring, depth
            return Vector((c * r + sn * tang, MID + sn * r - c * tang, z))
        sh, el, wr, paw = Vector((11.4, 17.6, 1.5 * zs)), Vector((10.9, 21.6, 3.1 * zs)), Vector((8.9, 19.5, 2.9 * zs)), rim(10.9, 0.0, 2.1 * zs)
        stone.tube([sh, sh.lerp(el, 0.6), el, wr, paw], [1.4, 1.3, 0.95, 0.8, 1.05], segs=6, caps=False)
        horn(edge, [el, el + Vector((0.5, 1.9, 0.5 * zs))], 0.7, 4, False)
        for tang, ln in ((-1.15, 0.9), (0.0, 1.0), (1.15, 0.95)):
            k0, k1, k2, k3 = rim(11.2, tang * 0.7, 2.0 * zs), rim(10.75, tang, 2.75 * zs), rim(10.9 - 1.1 * ln, tang * 1.15, 2.2 * zs), rim(10.9 - 2.35 * ln, tang * 1.2, 1.8 * zs)
            stone.tube([k0, k1, k2], [0.6, 0.62, 0.46], segs=5, caps=False)
            horn(gold, [k2 + (k1 - k2) * 0.2, k2.lerp(k3, 0.4) + Vector((0, 0, 0.4 * zs)), k3], 0.48, 4, False)

    # ---- wing fin on the shoulder
    root = Vector((11.7, 17.2, 0.9))
    tips = [Vector(q) for q in ((15.2, 26.6, 1.7), (17.7, 23.4, 2.3), (17.9, 19.4, 2.7), (16.9, 15.6, 2.8), (14.6, 12.9, 2.4))]
    if who < 0:
        tips[1] += Vector((-1.3, -1.6, 0))  # an old tear
    mids = [root.lerp(q, 0.52) + Vector((0.2, 0.9 - 0.25 * i, -0.35)) for i, q in enumerate(tips)]
    web(edge, root, tips, mids, 0.78, stone, 0.2)


@model("MysticGate", (36, 38, 13), "Moon gate: a ring of rune stones held by two stone sea dragons, a star crystal in their jaws. Opening: circle of radius 7.6 round (0, 9.2, 0).", limit=7000, glow=CYAN)
def mystic_gate(m):
    P = {"Stone": m.part("Stone", STONE, "Slate", collide=True, fidelity="PreciseConvexDecomposition", smooth=38),
         "StoneEdge": m.part("StoneEdge", EDGE, "Limestone", smooth=30),
         "Gold": m.part("Gold", GOLD, "Foil", smooth=40), "Moss": m.part("Moss", MOSS, "SmoothPlastic"),
         "GlowRunes": m.part("GlowRunes", CYAN, "Neon"), "GlowEyes": m.part("GlowEyes", MAGENTA, "Neon"), "GlowHeart": m.part("GlowHeart", HEART, "Neon")}
    stone, edge, gold, moss, runes = P["Stone"], P["StoneEdge"], P["Gold"], P["Moss"], P["GlowRunes"]

    # ---- the ring: twenty wedge stones, worn a little differently, a rune on both faces
    N = 20
    order = [0, 7, 3, 10, 2, 5, 8, 1, 11, 4, 9, 6]
    for i in range(N):
        a0, a1 = TAU * i / N, TAU * (i + 1) / N
        am = (a0 + a1) / 2
        if MID + math.sin(am) * 7.76 * 0.97 < 1.3 and abs(math.cos(am)) < 0.05:
            continue  # under the floor
        ro = 10.95 + (0.12 if i % 2 else -0.1) + rng.uniform(-0.06, 0.06)
        zz = 1.75 if i % 2 else 1.63
        prof = [(7.76, -zz), (ro - 0.35, -zz), (ro, -1.35), (ro, 1.35), (ro - 0.35, zz), (7.76, zz)]
        loft(stone, [[(math.cos(a) * r, MID + math.sin(a) * r, z) for r, z in prof] for a in (a0, a1)], i % 2 == 1, i % 2 == 1)
        for f in both(zz, 0, MID):
            turn = math.degrees(am)
            sx = -1 if f.r.x < 0 else 1
            c = f.shifted(math.cos(am) * 9.2 * sx, math.sin(am) * 9.2, turn=(turn - 90) * sx)
            rune(runes, c, order[i % 12], 1.4, 0.16, 0.05)
    for f in both(1.75, 0, MID):
        band(gold, f, 7.76, 8.2, 20, 0.05)
        band(edge, f, 10.3, 10.6, 20, 0.05)

    # ---- the two dragons
    for who in (1, -1):
        with mirrored(m, who < 0):
            dragon(P, who)

    # ---- keystone with a gold moon that cradles the crystal
    lm.loft(stone, [ring((0, y, 0), r, 6, 0, 1.0, 0.8) for y, r in ((18.6, 2.3), (20.6, 2.0), (21.1, 1.3), (22.6, 0.85))])
    loft(edge, [ring((0, y, 0), r, 6, 0, 1.0, 0.8) for y, r in ((20.5, 2.05), (20.6, 2.35), (20.95, 2.3), (21.05, 1.9))], False, True)
    moon = []
    for k in range(13):
        a = math.radians(lerp(158, 382, k / 12))
        w = math.sin(math.pi * k / 12)
        moon.append(((math.cos(a) * 3.5, 26.0 + math.sin(a) * 3.5), (math.cos(a) * (3.5 - 1.5 * w - 0.05), 26.0 + math.sin(a) * (3.5 - 1.5 * w - 0.05) + 0.0), 0.1 + 0.42 * w))
    loft(gold, [[(o[0], o[1], 0), ((o[0] + q[0]) / 2, (o[1] + q[1]) / 2, -t), (q[0], q[1], 0), ((o[0] + q[0]) / 2, (o[1] + q[1]) / 2, t)] for o, q, t in moon])
    for f in both(1.58):
        rune(runes, f.shifted(0, 19.65), 9, 1.35, 0.15, 0.06)

    # ---- the star crystal
    heart = P["GlowHeart"]
    hx, hy, hz = HEART_AT
    for sc, phase in (((2.5, 3.5, 2.0), 0), ((1.55, 1.55, 1.2), 45)):
        cs, sn = math.cos(math.radians(phase)), math.sin(math.radians(phase))

        def P3(x, y, z):
            return (hx + x * cs - y * sn, hy + x * sn + y * cs, hz + z)
        for ox in (1, -1):
            for oy in (1, -1):
                for oz in (1, -1):
                    ax, ay, az = P3(sc[0] * ox, 0, 0), P3(0, sc[1] * oy, 0), P3(0, 0, sc[2] * oz)
                    xy, yz, xz = P3(0.62 * ox, 0.78 * oy, 0), P3(0, 0.7 * oy, 0.55 * oz), P3(0.62 * ox, 0, 0.55 * oz)
                    c = P3(0.5 * ox, 0.6 * oy, 0.48 * oz)
                    o = Vector((ox * cs - oy * sn, ox * sn + oy * cs, oz))
                    for tri in ((ax, xy, c), (ax, c, xz), (ay, xy, c), (ay, c, yz), (az, yz, c), (az, c, xz)):
                        kb.quad_out(heart, tri, o)

    # ---- the feet: plinths, broken blocks, a coil of the body behind, moss, corals, barnacles
    for sx in (1, -1):
        # stepped footing outside the opening
        for x0, x1, y1, d in ((4.9, 9.6, 2.35, 5.0), (7.1, 9.8, 4.0, 4.5)):
            kb.box(stone, ((x0 + x1) / 2 * sx, y1 / 2, 0), (x1 - x0, y1, d), (0, 0, 0), 0.06, 0.95)
            kb.box(edge, ((x0 + x1) / 2 * sx, y1 + 0.1, 0), (x1 - x0 + 0.1, 0.34, d + 0.15), (0, 0, 0), 0.04, 0.96)
        for x, z, r in ((16.8, -0.4, 1.5), (8.6, -5.5, 1.0), (13.4, 4.9, 1.6)):
            stone.ico((x * sx + rng.uniform(-0.3, 0.3), 1.5, z), r, 1, scale=(1, rng.uniform(0.8, 1.2), 0.8), jitter=0.16, rot=rng.uniform(0, TAU))
        for x, y, z, r in ((16.7, 2.7, -0.3, 1.1), (13.2, 2.6, 5.2, 0.9), (8.6, 4.2, -1.3, 1.0), (7.4, 2.5, 2.1, 0.8)):
            moss.ico((x * sx, y, z), r, 1, scale=(1.15, 0.36, 0.95), jitter=0.2, rot=rng.uniform(0, TAU))
        for x, y, z, hh in ((16.3, 1.6, -2.1, 2.4), (7.9, 1.6, -4.7, 1.7), (15.6, 1.6, 5.6, 2.0)):  # tube corals
            for k in range(3 if z < 0 else 2):
                a = TAU * k / 3 + x
                b, q = Vector((x * sx + math.cos(a) * 0.2, y - 0.3, z + math.sin(a) * 0.2)), 1 - 0.17 * k
                moss.cyl(b, b + Vector((math.cos(a) * 0.55, hh * q, math.sin(a) * 0.55)), 0.2, 0.36, segs=4)
    # moss that hangs from the ring
    for x, y, z, ln, yaw in ((-3.9, 18.6, -1.82, 1.9, 0), (-3.0, 19.0, -1.84, 1.2, 0), (4.4, 18.3, 1.84, 1.8, 0), (3.6, 18.8, 1.84, 1.1, 0), (-8.9, 14.3, 1.84, 2.0, 0)):
        kb.drape(moss, (x, y, z), ln, 0.75, yaw)
    # exactly 36 wide, 13 deep: the outermost stones
    for sx in (1, -1):
        kb.box(stone, (17.2 * sx, 1.9, 2.2), (1.6, 1.8, 2.4), (0, 0, 0), 0.0, 0.8)


# ==========================================================================================
# THE DAIS
# ==========================================================================================
def ell(n, a, b, y, phase=0.0):
    return [(math.cos(phase + TAU * k / n) * a, y, math.sin(phase + TAU * k / n) * b) for k in range(n)]


@model("PortalDais", (40, 1.4, 30), "Round stepped platform, flat top at 1.4. GlowCircle = the magic circle in the top.", glow=CYAN)
def portal_dais(m):
    stone = m.part("Stone", STONE, "Slate", collide=True, fidelity="Default", smooth=30)
    edge = m.part("StoneEdge", EDGE, "Limestone", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Foil")
    glow = m.part("GlowCircle", CYAN, "Neon")
    n = 48
    loft(stone, [ell(n, 19.75, 14.75, -0.6), ell(n, 19.75, 14.75, 0.58)], False, True)
    loft(stone, [ell(n, 18.2, 13.2, 0.5), ell(n, 18.2, 13.2, 1.28)], False, True)

    def slab(a0, a1, ax0, bz0, ax1, bz1, y0, y1, part, segs=1, tilt=0.0):
        """Tile of an oval ring: outer half axes ax0, bz0, inner ax1, bz1; bevelled top."""
        angs = [lerp(a0, a1, k / segs) for k in range(segs + 1)]
        outer = [(math.cos(a) * ax0, math.sin(a) * bz0) for a in angs]
        inner = [(math.cos(a) * ax1, math.sin(a) * bz1) for a in reversed(angs)]
        pts = outer + inner
        cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)

        def lay(k, y):
            return [(cx + (x - cx) * k, y + tilt * (x - cx), cz + (z - cz) * k) for x, z in pts]
        loft(part, [lay(1.0, y0), lay(1.0, y1 - 0.07), lay(0.955, y1)], False, True)
    # treads of the lower step: pale worn blocks with grooves; some cracked in two, two lost
    N = 36
    for i in range(N):
        a0, a1 = TAU * i / N + 0.012, TAU * (i + 1) / N - 0.012
        if i in (5, 23):
            continue
        y = 0.7 - (0.05 if i in (11, 30) else 0)
        if i in (3, 9, 16, 28, 33):
            c = lerp(a0, a1, rng.uniform(0.35, 0.65))
            slab(a0, c - 0.012, 20, 15, 18.3, 13.3, 0.35, y, edge)
            slab(c + 0.012, a1, 20, 15, 18.3, 13.3, 0.35, y - 0.05, edge)
        else:
            slab(a0, a1, 20, 15, 18.3, 13.3, 0.35, y, edge)
    # rim of the top step + a ring of dark paving
    N = 32
    for i in range(N):
        a0, a1 = TAU * (i + 0.5) / N + 0.012, TAU * (i + 1.5) / N - 0.012
        if i in (2, 13, 21, 27):
            c = lerp(a0, a1, 0.4)
            slab(a0, c - 0.014, 18.45, 13.45, 16.4, 11.4, 0.95, 1.4, edge)
            slab(c + 0.014, a1, 18.45, 13.45, 16.4, 11.4, 0.95, 1.36, edge)
        else:
            slab(a0, a1, 18.45, 13.45, 16.4, 11.4, 0.95, 1.4, edge)
    N = 24
    for i in range(N):
        a0, a1 = TAU * i / N + 0.014, TAU * (i + 1) / N - 0.014
        slab(a0, a1, 15.9, 10.95, 11.0, 10.5, 1.0, 1.4, stone, 1)
    loft(stone, [[(math.cos(TAU * k / 40) * 10.35, y, math.sin(TAU * k / 40) * 10.35) for k in range(40)] for y in (1.0, 1.4)], False, True)
    top = Face((0, 1.4, 0), (-1, 0, 0), (0, 0, 1))  # seen from above, up = away from the onlooker
    # gold inlay: an oval line, and a compass of eight blades between the paving stones
    for i in range(48):
        a, b = TAU * i / 48, TAU * (i + 1) / 48
        poly(gold, top, [(math.cos(a) * 16.32, math.sin(a) * 11.33), (math.cos(b) * 16.32, math.sin(b) * 11.33), (math.cos(b) * 15.98, math.sin(b) * 11.02), (math.cos(a) * 15.98, math.sin(a) * 11.02)], 0.02)
    band(gold, top, 10.36, 10.62, 48, 0.02)
    for k in range(8):
        a = 360 * k / 8
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        far = 15.6 if abs(s) < 0.1 else 10.9 if abs(c) < 0.1 else 13.2
        if far > 11:
            f = top.shifted(0, 0, a)
            poly(gold, f, [(10.7, 0.42), (far - 0.35, 0), (10.7, -0.42)], 0.025)
    # the magic circle
    lift = 0.045
    band(glow, top, 9.72, 9.92, 56, lift)
    band(glow, top, 7.86, 8.0, 48, lift)
    for i in range(16):
        a = 360 * i / 16 + 11.25
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if i % 2:
            rune(glow, top.shifted(c * 8.86, s * 8.86, a + 90 if s < 0 else a - 90), (i * 5) // 2, 1.15, 0.15, lift)
        else:
            f = top.shifted(c * 8.86, s * 8.86, a)
            poly(glow, f, [(0.5, 0), (0.12, 0.12), (0, 0.5), (-0.12, 0.12), (-0.5, 0), (-0.12, -0.12), (0, -0.5), (0.12, -0.12)], lift)
    star = [(math.cos(math.radians(90 + 135 * k)) * 7.82, math.sin(math.radians(90 + 135 * k)) * 7.82) for k in range(8)]
    for p, q in zip(star, star[1:] + star[:1]):  # eight-pointed star in one line
        stroke(glow, top, [p, q], 0.13, lift)
    band(glow, top, 2.5, 2.64, 24, lift)
    # worn corners: rubble on the steps
    for x, z in ((-17.6, -7.4), (18.3, -5.6), (9.5, 13.3), (-12.0, 12.2)):
        for k in range(2):
            s = rng.uniform(0.5, 1.0)
            kb.box(edge, (x + k * 0.9, 0.75 + s * 0.2, z + rng.uniform(-0.4, 0.4)), (s * 1.3, s * 0.8, s), (rng.uniform(-14, 14), rng.uniform(0, 90), rng.uniform(-14, 14)), 0.08) if False else None


# ==========================================================================================
# THE WHIRLPOOL   (all of it winds the same way: a point further out lies at a bigger angle, x to y)
# ==========================================================================================
def wind(r, r0, k, a=0.0):
    t = a + k * math.log(max(r, 0.05) / r0)
    return math.cos(t) * r, math.sin(t) * r


def funnel_z(r, r0=0.85, depth=6.0):
    return depth * (1 - (r - r0) / (OPEN_R - r0)) ** 1.75


@model("VortexFunnel", (15.2, 15.2, 6), "Whirlpool funnel: rim (radius 7.6) at z = 0, throat at z = 6. Turn it about Z (+).", "float", glow=DEEP2)
def vortex_funnel(m):
    deep = m.part("GlowDeep", DEEP, "Neon")
    rib = m.part("GlowDeep2", DEEP2, "Neon")
    n = 40
    radii = [7.6, 6.3, 5.0, 3.8, 2.75, 1.9, 1.25, 0.85]
    for (ra, rb) in zip(radii, radii[1:]):
        for i in range(n):
            a, b = TAU * i / n, TAU * (i + 1) / n
            q = [(math.cos(t) * r, math.sin(t) * r, funnel_z(r)) for r, t in ((ra, a), (ra, b), (rb, b), (rb, a))]
            part_q = [Vector(p) for p in q]
            kb.quad_out(deep, part_q, (0, 0, -1))
            kb.quad_out(deep, part_q, (0, 0, 1))
    # throat: a last light
    for z, s in ((5.7, -1), (5.95, 1)):
        kb.quad_out(rib, [(math.cos(TAU * k / 12) * 0.95, math.sin(TAU * k / 12) * 0.95, z) for k in range(12)], (0, 0, s))
    # ribbons: pointed at the rim, wide where they dive in
    for j in range(14):
        a0 = TAU * j / 14
        far = (7.45, 6.9, 6.2, 7.3)[j % 4]
        span = (0.42, 0.075, 0.27, 0.075)[j % 4]
        steps = 12
        L, R = [], []
        for k in range(steps + 1):
            t = k / steps
            r = lerp(far, 0.9, t ** 0.8)
            w = span * (math.sin(min(1, t * 1.7) * math.pi / 2)) ** 1.3
            x0, y0 = wind(r, 1.0, 1.75, a0 - w / 2)
            x1, y1 = wind(r, 1.0, 1.75, a0 + w / 2)
            z = funnel_z(r)
            lift = 0.10 + 0.12 * (j % 4 == 2)
            z = min(max(z, 0.23), 5.75)
            L.append(Vector((x0, y0, z)))
            R.append(Vector((x1, y1, z)))
        for k in range(steps):
            q = [L[k], R[k], R[k + 1], L[k + 1]]
            for s in (-1, 1):
                kb.quad_out(rib, [p + Vector((0, 0, s * lift)) - Vector((p.x, p.y, 0)) * (0.02 * -s) for p in q], (0, 0, s))


@model("VortexArms", (14.8, 14.8, 1), "Two-armed spiral galaxy in front of the funnel. Turn it about Z (+): it winds inwards.", "float", glow=CYAN)
def vortex_arms(m):
    glow = m.part("GlowArms", CYAN, "Neon")
    haze = m.part("Haze", HAZE, "SmoothPlastic", 0.45)
    r = random.Random(11)
    K = 2.75

    def arm(part, a0, r0, r1, wfun, steps, h=0.0, z=0.0, side=0.0):
        """Spiral ribbon; h > 0 gives it a raised back (a lens in cross-section)."""
        rows = []
        for i in range(steps + 1):
            t = i / steps
            rr = lerp(r0, r1, t ** 0.9)
            w = wfun(t)
            x, y = wind(rr, 0.7, K, a0)
            d = Vector((x, y, 0)).normalized()
            c = Vector((x, y, z))
            rows.append((c - d * w * (1 - side), c + d * w * 0.1, c + d * w * (1 + side), h * min(1, w / 0.5)))
        for a, b in zip(rows, rows[1:]):
            for s in (-1, 1):
                up = Vector((0, 0, s))
                am, bm_ = a[1] + up * a[3], b[1] + up * b[3]
                if h:
                    kb.quad_out(part, [a[0], b[0], bm_, am], up)
                    kb.quad_out(part, [am, bm_, b[2], a[2]], up)
                else:
                    kb.quad_out(part, [a[0], b[0], b[2], a[2]], up)

    for q in range(2):
        a = math.pi * q
        # the main arm: swells, then thins out to a hair; lumpy like star clouds
        arm(glow, a, 0.9, 7.4, lambda t: (0.14 + 0.56 * math.sin(math.pi * min(1, t * 1.12) ** 0.62)) * (1 + 0.26 * math.sin(t * 34 + 1.2)) * (1 - t ** 5) + 0.012, 40, 0.4)
        # its companion: a thinner stream that splits off
        arm(glow, a + 0.95, 2.6, 7.15, lambda t: 0.30 * math.sin(math.pi * t) ** 0.8 * (1 + 0.3 * math.sin(t * 25)) + 0.01, 22, 0.16)
        # feathers that peel off the outside
        for u, ln, w in ((1.9, 0.62, 0.13), (2.6, 0.62, 0.15), (3.4, 0.6, 0.16), (4.3, 0.5, 0.15), (5.2, 0.4, 0.13), (6.0, 0.28, 0.1)):
            pts = []
            for i in range(7):
                t = i / 6
                x, y = wind(u * (1 + ln * 0.62 * t), 0.7, K, a - 0.12 - 0.62 * t)
                pts.append((x, y, w * math.sin(math.pi * min(1, 0.25 + t * 0.75)) + 0.005))
            for (x0, y0, w0), (x1, y1, w1) in zip(pts, pts[1:]):
                d0, d1 = Vector((x0, y0, 0)).normalized(), Vector((x1, y1, 0)).normalized()
                p0, p1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
                for s in (-1, 1):
                    kb.quad_out(glow, [p0 - d0 * w0, p1 - d1 * w1, p1 + d1 * w1, p0 + d0 * w0], (0, 0, s))
        # loose knots of stars beside the arm
        for i in range(8):
            rr = r.uniform(2.4, 6.7)
            x, y = wind(rr, 0.7, K, a - r.uniform(0.5, 1.0))
            glow.ico((x, y, r.uniform(-0.2, 0.2)), r.uniform(0.09, 0.2), 1)
        # haze: wide soft sheets under the arms
        arm(haze, a - 0.22, 1.2, 7.35, lambda t: 1.35 * math.sin(math.pi * min(1, 0.12 + t * 0.9)) ** 0.8 * (1 + 0.1 * math.sin(t * 21)) + 0.02, 34, 0.0, 0.28)
        arm(haze, a + 1.25, 2.4, 6.9, lambda t: 0.62 * math.sin(math.pi * t) * (1 + 0.16 * math.sin(t * 17)) + 0.01, 24, 0.0, 0.12)


def spark(part, c, r, long=1.0, turn=0.0, thick=0.28, k=0.24):
    """Four-pointed star, both sides."""
    cx, cy, cz = c
    pts = []
    for i in range(8):
        a = math.radians(turn + 45 * i)
        q = (r * (long if i % 4 == 2 else 1.0)) if i % 2 == 0 else r * k
        pts.append((cx + math.cos(a) * q, cy + math.sin(a) * q, cz))
    for i in range(8):
        for s in (-1, 1):
            kb.quad_out(part, [pts[i], pts[(i + 1) % 8], (cx, cy, cz + s * r * thick)], (0, 0, s))


@model("VortexStars", (14, 14, 1.2), "Seventy little stars and three comets that fall inwards. Turn it about Z (-): the comets fly head first.", "float", glow=STAR)
def vortex_stars(m):
    glow = m.part("GlowStars", STAR, "Neon")
    pink = m.part("GlowPink", PINK, "Neon")
    r = random.Random(29)
    spots = [(6.72, 0.0, 0.28), (6.72, math.pi, 0.28), (6.72, math.pi / 2, 0.28), (6.72, -math.pi / 2, 0.28)]  # they set the exact size
    tries = 0
    while len(spots) < 70 and tries < 9000:
        tries += 1
        rr = 1.9 + 4.95 * r.random() ** 0.8
        a = r.uniform(0, TAU)
        big = r.random()
        s = 0.42 if big > 0.93 else 0.26 if big > 0.7 else 0.15
        if rr + s > 6.98:
            continue
        # denser between the arms' lanes: a loose spiral of dust
        lane = math.cos(2 * (a - 2.75 * math.log(rr / 0.7)))
        if lane < r.uniform(-1.3, 0.6):
            continue
        if all((math.cos(a) * rr - math.cos(b) * q) ** 2 + (math.sin(a) * rr - math.sin(b) * q) ** 2 > (s + t + 0.3) ** 2 for q, b, t in spots):
            spots.append((rr, a, s))
    for i, (rr, a, s) in enumerate(spots):
        z = 0.0 if i < 4 else r.uniform(-0.5, 0.5)
        spark(pink if i % 5 == 2 else glow, (math.cos(a) * rr, math.sin(a) * rr, z), s, 1.45 if s > 0.25 and i > 3 else 1.0, r.uniform(-12, 12) if i > 3 else 0, 0.3, 0.26)
    # comets: the head is the inner end
    for j in range(3):
        part = pink if j == 1 else glow
        a0 = TAU * j / 3 + 0.5
        r0, r1 = 2.5 + 0.35 * j, 5.6 + 0.4 * j
        pts = []
        for i in range(19):
            t = i / 18
            rr = lerp(r0, r1, t)
            x, y = wind(rr, r0, 1.9, a0)
            pts.append((Vector((x, y, -0.5 + 0.5 * t)), 0.17 * (1 - t) ** 0.7 + 0.008))
        for (p, w), (q, v) in zip(pts, pts[1:]):
            d = (q - p).normalized()
            n = Vector((-d.y, d.x, 0)).normalized()
            for s in (-1, 1):
                kb.quad_out(part, [p - n * w, q - n * v, q + n * v, p + n * w], (0, 0, s))
        spark(part, tuple(pts[0][0]), 0.42, 1.0, math.degrees(a0), 0.2, 0.42)
    # the layer is exactly 1.2 deep
    for x, y, z in ((3.1, 2.2, -0.6), (-3.1, -2.2, 0.6)):
        spark(glow, (x, y, z - math.copysign(0.09, z)), 0.3, 1.0, 0, 0.3)


@model("VortexHeart", (4.6, 4.6, 2), "The light in the middle: a star with an eye that looks back at you (both sides).", "float", glow=STAR)
def vortex_heart(m):
    core = m.part("GlowCore", (255, 206, 96), "Neon")
    iris = m.part("GlowIris", MAGENTA, "Neon")
    # three crowns of rays, one behind the other
    for n, r0, r1, depth, ph in ((8, 2.3, 0.95, 0.5, 0), (8, 1.75, 1.0, 0.62, 22.5), (16, 1.4, 1.12, 0.7, 11.25)):
        pts = [(math.cos(math.radians(ph + 180 * k / n)) * (r1 if k % 2 else r0), math.sin(math.radians(ph + 180 * k / n)) * (r1 if k % 2 else r0), 0.0) for k in range(2 * n)]
        for i in range(2 * n):
            for s in (-1, 1):
                kb.quad_out(core, [pts[i], pts[(i + 1) % (2 * n)], (0, 0, s * depth)], (0, 0, s))
    for f in both(0.0):
        # iris: a ring with a flamed edge, its middle pushed forward like a real eye
        n = 24
        for i in range(n):
            a, b = TAU * i / n, TAU * (i + 1) / n
            ro0, ro1 = (1.14 if i % 2 else 0.98), (0.98 if i % 2 else 1.14)
            pts = [(math.cos(a) * ro0, math.sin(a) * ro0, 0.72), (math.cos(b) * ro1, math.sin(b) * ro1, 0.72), (math.cos(b) * 0.42, math.sin(b) * 0.42, 0.92), (math.cos(a) * 0.42, math.sin(a) * 0.42, 0.92)]
            kb.quad_out(iris, [f.at(*p) for p in pts], f.n)
        kb.quad_out(iris, [f.at(math.cos(TAU * k / 24) * 0.42, math.sin(TAU * k / 24) * 0.42, 0.92) for k in range(24)], f.n)
        # slit
        slit = [(0.0, 0.98), (0.17, 0.45), (0.24, 0.0), (0.17, -0.45), (0.0, -0.98), (-0.17, -0.45), (-0.24, 0.0), (-0.17, 0.45)]
        dome = lambda v: 0.96 - 0.28 * max(0.0, abs(v) - 0.42)
        for i in range(8):
            p, q = slit[i], slit[(i + 1) % 8]
            kb.quad_out(core, [f.at(p[0], p[1], dome(p[1])), f.at(q[0], q[1], dome(q[1])), f.at(0, 0, 1.0)], f.n)


# ==========================================================================================
# ASTROLABE RINGS
# ==========================================================================================
def hoop(part, r0, r1, z, n, a0=0.0, a1=360.0, z1=None):
    """Closed ring (or arc) with a square section: radii r0..r1, half depth z."""
    z1 = z if z1 is None else z1
    full = abs(a1 - a0) >= 359.9
    rings = []
    for i in range(n if full else n + 1):
        a = math.radians(lerp(a0, a1, i / n))
        c, s = math.cos(a), math.sin(a)
        rings.append([(c * r0, s * r0, -z), (c * r1, s * r1, -z1), (c * r1, s * r1, z1), (c * r0, s * r0, z)])
    if full:
        vs = [[part.vv(p) for p in r] for r in rings]
        part._closed([part.f([a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]]) for a, b in zip(vs, vs[1:] + vs[:1]) for k in range(4)])
    else:
        loft(part, rings)


def radial(part, a, r0, r1, w, z, w1=None):
    """Little bar that points outwards at angle a (degrees)."""
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    w1 = w if w1 is None else w1
    P = []
    for r, ww in ((r0, w), (r1, w1)):
        for t in (-1, 1):
            for zz in (-1, 1):
                P.append((c * r - s * ww * t / 2, s * r + c * ww * t / 2, z * zz))
    kb.solid(part, P, kb.CUBE)


def signs(part, r, z, angles, size, first=0):
    for i, a in enumerate(angles):
        c, s = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
        for f in both(z):
            sx = -1 if f.r.x < 0 else 1
            rune(part, f.shifted(c * sx, s, (a - 90) * sx), first + i * 5, size, 0.17, 0.05)


def planet(part, a, r, size, ring_=None):
    c, s = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
    part.ico((c, s, 0), size, 2)
    if ring_:  # a saturn ring, tilted
        t = math.radians(a + 24)
        e = Vector((math.cos(t), math.sin(t), 0))
        g = Vector((-math.sin(t) * 0.32, math.cos(t) * 0.32, 0.55 / max(ring_, 1)))
        for k in range(12):
            p, q = TAU * k / 12, TAU * (k + 1) / 12
            pts = [Vector((c, s, 0)) + (e * math.cos(u) + g * math.sin(u)) * w for u, w in ((p, ring_), (q, ring_), (q, ring_ * 0.72), (p, ring_ * 0.72))]
            nrm = e.cross(g)
            kb.quad_out(part, pts, nrm)
            kb.quad_out(part, pts, -nrm)


@model("RuneRingBig", (31, 31, 1.3), "Astrolabe ring: hour marks, four planets, twelve signs. Turn it about Z.", "float", glow=CYAN)
def rune_ring_big(m):
    gold = m.part("Gold", GOLD, "Foil", smooth=40)
    glow = m.part("GlowSigns", CYAN, "Neon")
    n = 72
    hoop(gold, 14.62, 14.86, 0.3, n)
    hoop(gold, 13.42, 13.6, 0.22, n)
    # hour marks between the two hoops, long and short, and thorns outside
    for i in range(48):
        a = 360 * i / 48
        if i % 4 == 0:
            continue
        radial(gold, a, 14.05 if i % 2 else 13.75, 14.7, 0.2, 0.14)
    for i in range(12):
        a = 30 * i
        # a plate for each sign
        c = [(13.35, -0.95), (13.35, 0.95), (15.0, 1.1), (15.0, -1.1)]
        cs, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = [(cs * r - sn * t, sn * r + cs * t) for r, t in c]
        kb.extrude(gold, pts, -0.36, 0.36, lambda u, v, w: (u, v, w))
        if i % 3:
            radial(gold, a, 14.9, 15.5, 0.6, 0.2, 0.02)
    signs(glow, 14.18, 0.36, [30 * i for i in range(12)], 1.2)
    for i in range(4):
        planet(gold, 90 * i, 14.98, 0.52 if i else 0.52, None)
    for i, (a, s) in enumerate(((15, 0.55), (105, 0.65), (195, 0.55), (285, 0.65))):
        planet(gold, a, 14.7, s, 1.05 if i % 2 else None)


@model("RuneRingMid", (26, 26, 1.3), "Astrolabe ring: waves, phases of the moon, two little moons, eight signs. Turn it about Z the other way.", "float", glow=MAGENTA)
def rune_ring_mid(m):
    gold = m.part("Gold", GOLD, "Foil", smooth=40)
    glow = m.part("GlowSigns", MAGENTA, "Neon")
    n = 64
    hoop(gold, 12.42, 12.64, 0.26, n)
    hoop(gold, 11.3, 11.46, 0.2, n)
    # one long wave runs between the hoops
    pts = []
    for i in range(128):
        a = TAU * i / 128
        q = 11.94 + 0.36 * math.sin(32 * a)
        pts.append((math.cos(a) * q, math.sin(a) * q, 0.0))
    gold.tube(pts, 0.11, segs=3, loop=True, up=(0, 0, 1))
    # eight signs on round shields
    for i in range(8):
        a = 45 * i + 22.5
        c, s = math.cos(math.radians(a)) * 12.0, math.sin(math.radians(a)) * 12.0
        pts = circle(c, s, 0.98, 12, a)
        kb.extrude(gold, pts, -0.42, 0.42, lambda u, v, w: (u, v, w))
    signs(glow, 12.0, 0.42, [45 * i + 22.5 for i in range(8)], 1.12, 3)
    # moons that grow and shrink, between the signs, horns outwards
    for i in range(8):
        a = 45 * i
        if i % 4 == 0:
            continue
        w = (0, 0.35, 0.62, 0.35)[i % 4] if i % 4 else 0
        half = [(math.cos(t) * 0.86, math.sin(t) * 0.86) for t in [math.radians(lerp(-130, 130, k / 8)) for k in range(9)]]
        inner = [(math.cos(t) * 0.86 * w + 0.02 - 0.28, math.sin(t) * 0.70) for t in [math.radians(lerp(110, -110, k / 6)) for k in range(7)]]
        out = half + inner
        cs, sn = math.cos(math.radians(a + 180)), math.sin(math.radians(a + 180))
        cx, cy = math.cos(math.radians(a)) * 12.12, math.sin(math.radians(a)) * 12.12
        kb.extrude(gold, [(cx + x * cs - y * sn, cy + x * sn + y * cs) for x, y in out], -0.34, 0.34, lambda u, v, ww: (u, v, ww))
    for i in range(2):
        planet(gold, 180 * i, 12.35, 0.65, 1.0)
    for i in range(16):  # rays outside
        radial(gold, 22.5 * i + 11.25, 12.62, 13.0, 0.4, 0.14, 0.02)


# ==========================================================================================
# RUNE TABLETS
# ==========================================================================================
def tablet(m, seed, draw):
    """Broken slate slab 3.4 x 4.8 x 1.1 with a carved frame; draw(part, face) paints the sign (about 2.3 x 3)."""
    stone = m.part("Stone", STONE, "Slate")
    edge = m.part("StoneEdge", EDGE, "Limestone")
    glow = m.part("GlowSign", WHITE, "Neon")
    r = random.Random(seed)
    # outline: arched top, chipped corners
    pts = [(-1.7, -1.75), (-1.35, -2.25), (-0.5, -2.4), (0.6, -2.28), (1.25, -2.4), (1.7, -1.9), (1.62, -0.4), (1.7, 1.1), (1.45, 1.85), (0.75, 2.4), (-0.4, 2.36), (-1.2, 2.15), (-1.7, 1.45), (-1.6, 0.2)]
    if seed % 2:
        pts = [(-x, y) for x, y in reversed(pts)]
    keep = {min(range(14), key=lambda i: pts[i][0]), max(range(14), key=lambda i: pts[i][0]), min(range(14), key=lambda i: pts[i][1]), max(range(14), key=lambda i: pts[i][1])}
    pts = [(x, y) if i in keep else (x + r.uniform(-0.12, 0.12) * (1 if abs(x) < 1.5 else 0) - math.copysign(r.uniform(0, 0.08), x), y + (r.uniform(-0.14, 0.14) if abs(y) < 2.1 else -math.copysign(r.uniform(0, 0.1), y))) for i, (x, y) in enumerate(pts)]
    rows = [(0.9, -0.46), (1.0, -0.3), (1.0, 0.3), (0.9, 0.46)]
    # slab with pale broken edges: the core is dark, the rim (sides + bevels) is pale
    rings = [[(x * (1 - (1 - k) * 0.62), y * (1 - (1 - k) * 0.45), z) for x, y in pts] for k, z in rows]
    for a, b in zip(rings, rings[1:]):
        vs, us = [edge.vv(p) for p in a], [edge.vv(p) for p in b]
        edge._closed([edge.f([vs[i], vs[(i + 1) % 14], us[(i + 1) % 14], us[i]]) for i in range(14)])
    for z, g in ((-0.46, rings[0]), (0.46, rings[-1])):
        kb.quad_out(stone, g, (0, 0, z))
    for f in both(0.46):
        draw(glow, f)


def T(fn):
    return lambda part, f: fn(lambda pts: poly(part, f, pts, 0.09, -0.02), lambda pts, w, closed=False, ends=None: stroke(part, f, pts, w, 0.09, None, closed, ends))


def sign_shell(fill, line):
    # five ribs that fan out from the hinge, scalloped edge
    for k in range(5):
        a = math.radians(90 + (k - 2) * 27)
        d, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        ln = 2.3 - 0.27 * abs(k - 2) ** 1.4
        prof = [(0.42, 0.06), (ln * 0.62, 0.24), (ln * 0.88, 0.33), (ln * 0.98, 0.2), (ln, 0.0), (ln * 0.98, -0.2), (ln * 0.88, -0.33), (ln * 0.62, -0.24), (0.42, -0.06)]
        fill([(d[0] * u + n[0] * v, -1.0 + d[1] * u + n[1] * v) for u, v in prof])
    fill([(-0.66, -1.42), (0.66, -1.42), (0.36, -0.78), (0.0, -0.66), (-0.36, -0.78)])


def sign_kelp(fill, line):
    line([(0.1, -1.6), (-0.12, -0.9), (0.1, -0.1), (-0.05, 0.6), (0.05, 1.0)], 0.2)
    for x, y, sx, k in ((-0.05, -0.95, 1, 1.0), (0.02, -0.5, -1, 1.0), (0.08, 0.05, 1, 0.92), (0.0, 0.42, -1, 0.82)):
        leaf = [(0.1, -0.02), (0.42, 0.02), (0.86, 0.3), (1.12, 0.78), (0.7, 0.72), (0.3, 0.44)]
        fill([(x + sx * u * k, y + v * k) for u, v in leaf])
    fill([(0.05, 0.85), (0.3, 1.15), (0.22, 1.5), (0.0, 1.75), (-0.2, 1.42), (-0.2, 1.1)])


def sign_coral(fill, line):
    line([(0, -1.6), (0, -0.7), (0.0, 0.2), (0.0, 1.35)], 0.36, False, (1.15, 0.8))
    line([(0, -0.75), (-0.62, -0.3), (-0.78, 0.35), (-0.72, 0.95)], 0.3, False, (1.0, 0.85))
    line([(-0.72, 0.0), (-1.12, 0.35), (-1.2, 0.72)], 0.24)
    line([(0, -0.35), (0.6, 0.1), (0.74, 0.62), (0.66, 1.2)], 0.3, False, (1.0, 0.85))
    line([(0.68, 0.35), (1.1, 0.6), (1.18, 0.98)], 0.24)
    for x, y, r in ((0, 1.5, 0.28), (-0.72, 1.08, 0.25), (-1.2, 0.84, 0.2), (0.65, 1.34, 0.25), (1.18, 1.1, 0.2)):
        fill(circle(x, y, r, 8, 22))
    fill([(-0.62, -1.72), (0.62, -1.72), (0.3, -1.38), (-0.3, -1.38)])


def sign_ship(fill, line):
    fill([(-1.28, -0.5), (1.28, -0.5), (0.86, -1.18), (-0.78, -1.18)])
    fill([(-0.02, -0.36), (0.14, -0.36), (0.14, 1.75), (-0.02, 1.75)])
    fill([(0.26, -0.25), (1.12, -0.25), (0.92, 0.5), (0.26, 1.5)])
    fill([(-0.16, -0.25), (-1.0, -0.25), (-0.62, 0.5), (-0.16, 1.15)])
    fill([(0.14, 1.75), (0.72, 1.58), (0.14, 1.4)])
    line([(-1.28, -1.55), (-0.85, -1.38), (-0.42, -1.55), (0.0, -1.38), (0.42, -1.55), (0.85, -1.38), (1.28, -1.55)], 0.17)


def sign_volcano(fill, line):
    fill([(-1.3, -1.6), (-0.14, -1.6), (-0.3, -0.95), (-0.1, -0.45), (-0.26, -0.02), (-0.52, -0.02)])
    fill([(1.3, -1.6), (0.14, -1.6), (0.02, -0.95), (0.2, -0.45), (0.06, -0.02), (0.52, -0.02)])
    fill([(0.0, 0.16), (0.42, 0.42), (0.52, 0.84), (0.3, 1.18), (0.28, 0.92), (0.06, 1.78), (-0.22, 1.3), (-0.3, 0.98), (-0.44, 1.2), (-0.54, 0.76), (-0.4, 0.38)])
    fill([(-0.98, 0.32), (-0.74, 0.5), (-0.9, 0.78), (-1.12, 0.56)])
    fill([(0.98, 0.42), (0.8, 0.66), (1.0, 0.88), (1.16, 0.62)])


def sign_crystal(fill, line):
    # each crystal in two facets with a gap between them
    fill([(-0.4, -1.3), (-0.04, -1.3), (-0.04, 1.72), (-0.4, 1.05)])
    fill([(0.04, -1.3), (0.4, -1.3), (0.4, 1.05), (0.04, 1.72)])
    fill([(-0.5, -1.3), (-0.86, -1.3), (-1.24, 0.3), (-1.0, 0.78), (-0.72, 0.4), (-0.5, -0.4)])
    fill([(0.5, -1.3), (0.86, -1.3), (1.22, -0.12), (1.02, 0.32), (0.74, 0.02), (0.5, -0.6)])
    fill([(-1.1, -1.42), (1.1, -1.42), (0.8, -1.66), (-0.8, -1.66)])


def sign_eye(fill, line):
    lid = [(-1.2, 0), (-0.7, 0.46), (0, 0.64), (0.7, 0.46), (1.2, 0), (0.72, -0.46), (0, -0.64), (-0.72, -0.46)]
    line(lid, 0.18, True)
    fill([(0, 0.42), (0.2, 0.0), (0, -0.42), (-0.2, 0.0)])
    for sg in (1, -1):
        line([(0.32 * sg, 0.24), (0.44 * sg, 0.0), (0.32 * sg, -0.24)], 0.13)
        for a, r0, r1 in ((90, 0.86, 1.7), (62, 0.84, 1.42), (118, 0.84, 1.42), (38, 0.98, 1.36), (142, 0.98, 1.36)):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            if sg < 0 and a in (38, 142):
                continue
            fill([(c * r0 - s * 0.12, (s * r0 + c * 0.12) * sg), (c * r0 + s * 0.12, (s * r0 - c * 0.12) * sg), (c * r1, s * r1 * sg)])


def sign_rebirth(fill, line):
    # a star with wings of fire that rises through a round arrow
    pts = arc(0, -0.25, 1.12, 128, 402, 16)
    line(pts, 0.2, False, (0.45, 1.15))
    a = math.radians(402)
    tip = (math.cos(a) * 1.12, -0.25 + math.sin(a) * 1.12)
    d = (-math.sin(a), math.cos(a))
    n = (math.cos(a), math.sin(a))
    fill([(tip[0] + n[0] * 0.36, tip[1] + n[1] * 0.36), (tip[0] + d[0] * 0.58, tip[1] + d[1] * 0.58), (tip[0] - n[0] * 0.36, tip[1] - n[1] * 0.36)])
    star = [(math.cos(math.radians(90 + 36 * k)) * (0.27 if k % 2 else 0.66), 0.95 + math.sin(math.radians(90 + 36 * k)) * (0.27 if k % 2 else 0.66) + (0.12 if k == 0 else 0)) for k in range(10)]
    fill(star)
    fill([(0.0, 0.42), (0.17, -0.1), (0.0, -0.98), (-0.17, -0.1)])
    for sg in (1, -1):
        fill([(0.2 * sg, 0.36), (0.44 * sg, 0.12), (0.5 * sg, -0.3), (0.34 * sg, -0.66), (0.32 * sg, -0.2)])


for i_, (fn_, what_) in enumerate(((sign_shell, "scallop shell"), (sign_kelp, "kelp leaf"), (sign_coral, "branching coral"), (sign_ship, "sailing ship"),
                                   (sign_volcano, "volcano with a flame"), (sign_crystal, "crystal cluster"), (sign_eye, "deep-sea eye"), (sign_rebirth, "rising star, rebirth"))):
    model(f"RuneStone{i_ + 1}", (3.4, 4.8, 1.1), f"Floating rune tablet: {what_}. GlowSign is white, the game colours it.", "float", glow=WHITE)(lambda m, i=i_, fn=fn_: tablet(m, i + 3, T(fn)))


# ==========================================================================================
# FLOATING ROCKS, CRYSTALS
# ==========================================================================================
def float_rock(m, w, h, d, n, seed, column):
    stone = m.part("Stone", STONE, "Slate", smooth=False)
    edge = m.part("StoneEdge", EDGE, "Limestone")
    moss = m.part("Moss", MOSS, "SmoothPlastic")
    vein = m.part("GlowVein", CYAN, "Neon")
    r = random.Random(seed)
    top = h * (0.5 if not column else 0.24)
    body = top + h / 2
    prof = [(1.0, 0.0, 0.92), (1.0, 0.16, 1.0), (0.84, 0.36, 0.86), (0.56, 0.62, 0.58), (0.3, 0.82, 0.3), (0.05, 1.0, 0.05)]
    rings = []
    for q, t, _ in prof:
        off = (math.sin(t * 5 + seed) * 0.3 * t, math.cos(t * 4 + seed) * 0.25 * t)
        rings.append([(math.cos(TAU * k / n) * w / 2 * q * (1 if t < 0.2 and k % (n // 4) == 0 else r.uniform(0.86, 1.0)) + off[0] * (1 - q), top - 0.35 - (body - 0.35) * t + (r.uniform(-0.25, 0.25) if 0.1 < t < 0.95 else 0),
                       math.sin(TAU * k / n) * d / 2 * q * (1 if t < 0.2 and k % (n // 4) == 0 else r.uniform(0.86, 1.0)) + off[1] * (1 - q)) for k in range(n)])
    rings[-1] = [(p[0], -h / 2, p[2]) for p in rings[-1]]
    lm.loft(stone, rings)
    # a broken piece of the old floor on top
    pts = [(math.cos(TAU * k / 9 + 0.3) * w * 0.42 * r.uniform(0.86, 1.05), math.sin(TAU * k / 9 + 0.3) * d * 0.42 * r.uniform(0.86, 1.05)) for k in range(9)]
    kb.extrude(edge, pts, top - 0.45, top if not column else top, lambda u, v, ww: (u, ww, v))
    if column:  # a stump of a column
        lm.loft(stone, [[(math.cos(TAU * k / 8) * rr - 0.2, y + (0.35 * math.cos(TAU * k / 8) if last else 0), math.sin(TAU * k / 8) * rr) for k in range(8)] for y, rr, last in ((top - 0.1, 0.92, 0), (top + 0.3, 0.92, 0), (top + 0.36, 0.72, 0), (h / 2 - 0.35, 0.66, 1))])
    # moss over the edge
    for k in range(5):
        a = TAU * k / 5 + 0.7
        moss.ico((math.cos(a) * w * 0.36, top - 0.08, math.sin(a) * d * 0.36), 0.62, 1, scale=(1.2, 0.3, 1.0), jitter=0.2, rot=a) if k % 2 == 0 else None
        kb.drape(moss, (math.cos(a) * w * 0.45, top - 0.12, math.sin(a) * d * 0.45), r.uniform(0.9, 1.7), 0.6, a + math.pi / 2)
    # a glowing vein that runs down to the point, on both sides
    from mathutils.bvhtree import BVHTree
    stone.bm.normal_update()
    tree = BVHTree.FromBMesh(stone.bm)
    for a in (-90, 28, 150):
        path = []
        for t in range(6):
            aa = math.radians(a + (16 if t % 2 else -13) * (1 - t / 6))
            y = lerp(top - 0.75, -h / 2 + 0.5, t / 5)
            o = Vector((math.cos(aa) * w, y, math.sin(aa) * d))
            hit = tree.ray_cast(bm.R2B(*o), (bm.R2B(0, y, 0) - bm.R2B(*o)).normalized())
            if hit[0]:
                path.append(Vector(bm.B2R(hit[0])))
        if len(path) > 2:
            c = math.radians(a)
            kb.crack(vein, path, (math.cos(c), -0.25, math.sin(c)), 0.42, 0.1)


@model("FloatRock1", (6, 5, 5), "Floating chunk of the ruin with a piece of floor.", "float", glow=CYAN)
def float_rock1(m):
    float_rock(m, 6, 5, 5, 8, 4, False)


@model("FloatRock2", (4, 6, 4), "Floating chunk of the ruin with the stump of a column.", "float", glow=CYAN)
def float_rock2(m):
    float_rock(m, 4, 6, 4, 8, 9, True)


@model("PortalCrystals", (10, 9, 8), "Tall magic crystals out of broken stone.", glow=CYAN)
def portal_crystals(m):
    stone = m.part("Stone", STONE, "Slate")
    cy = m.part("GlowCrystal", CYAN, "Neon")
    mg = m.part("GlowCrystal2", MAGENTA, "Neon")
    shell = m.part("CrystalShell", (196, 214, 255), "SmoothPlastic", 0.66)

    def crystal(part, base, tip, r, core=0.56, n=6, sh=True):
        b, t = Vector(base), Vector(tip)
        d = (t - b)
        ln = d.length
        d.normalize()
        e = d.cross(Vector((0, 0, 1))).normalized()
        g = d.cross(e)

        def lay(q, k, off=0.0):
            return [tuple(b + d * ln * q + (e * math.cos(TAU * (i + off) / n) + g * math.sin(TAU * (i + off) / n)) * r * k) for i in range(n)]
        if sh:
            loft(shell, [lay(0, 0.8), lay(0.62, 1.0), lay(0.8, 0.86), lay(1.0, 0.03)], False, False)
            loft(part, [lay(0.02, core * 0.8), lay(0.6, core), lay(0.9, 0.02)], False, False)
        else:
            loft(part, [lay(0, 0.75), lay(0.66, 1.0), lay(1.0, 0.03)], False, False)
    crystal(cy, (0.1, 0.2, 0.3), (-0.3, 9.0, 0.1), 1.25)
    crystal(mg, (1.4, 0.2, 0.0), (3.2, 6.6, -0.9), 0.95)
    crystal(cy, (-1.6, 0.2, -0.2), (-3.6, 5.9, -1.2), 0.9)
    crystal(mg, (-0.6, 0.2, 1.4), (-1.9, 6.2, 2.7), 0.8)
    crystal(cy, (1.2, 0.2, 1.4), (2.9, 4.8, 3.6), 0.72, sh=False)
    crystal(mg, (-0.6, 0.2, -1.3), (-1.0, 4.2, -2.7), 0.62, sh=False)
    crystal(cy, (1.0, 0.2, -1.5), (2.1, 3.4, -4.0), 0.5, sh=False)
    crystal(cy, (2.6, 0.2, 0.6), (5.0, 2.9, 1.5), 0.48, sh=False)
    crystal(mg, (-2.6, 0.2, 0.8), (-5.0, 2.8, 1.7), 0.45, sh=False)
    for k in range(9):
        a = TAU * k / 9 + 0.2
        s = rng.uniform(1.15, 1.6)
        kb.box(stone, (math.cos(a) * 3.55, 0.35, math.sin(a) * 2.75), (s * 1.5, s * 1.25, s * 1.15), (rng.uniform(-18, 18), -math.degrees(a) + rng.uniform(-12, 12), rng.uniform(-18, 18)), 0.16, 0.72)
    lm.loft(stone, [ring((0, y, 0), r, 9, 0, 1.0, 0.8) for y, r in ((-0.8, 3.6), (0.5, 3.4), (1.0, 2.3))])


# ==========================================================================================
# build, checks, export
# ==========================================================================================
def build_all():
    for b in BUILDERS:
        if ONLY and b["name"] not in ONLY:
            continue
        seed = sum(ord(c) * (i + 3) for i, c in enumerate(b["name"]))
        for r in (rng, kb.rng, lm.rng, bm.rng):
            r.seed(seed)
        m = bm.Model(b["name"], b["note"])
        b["fn"](m)
        finish(m, b)


def in_opening(m):
    """Every vertex and edge point of the gate must stay out of the round opening."""
    worst, bad = 99.0, {}
    for p in m.parts:
        for f in p.bm.faces:
            q = [bm.B2R(v.co) for v in f.verts]
            for a, b in zip(q, q[1:] + q[:1]):
                for k in range(5):
                    x, y = lerp(a[0], b[0], k / 4), lerp(a[1], b[1], k / 4)
                    if max(a[1], b[1]) < FLOOR:
                        continue
                    r = math.hypot(x, y - MID)
                    if r < worst:
                        worst = r
                    if r < OPEN_R - 0.005 and y > FLOOR:
                        bad.setdefault(p.suffix, (round(x, 2), round(y, 2), round(a[2], 2)))
    return worst, bad


def finish(m, b):
    for p in m.parts:
        kb.cut_below(p, -1e6 if b["kind"] == "float" else 1.1 if b["name"] == "MysticGate" else -1.0)
    warn = []
    if b["name"] == "MysticGate":
        worst, bad = in_opening(m)
        print("OPENING nearest point", round(worst, 3), bad or "clear")
        if bad:
            warn.append(f"OPENING {bad}")
    mins, maxs = [1e9] * 3, [-1e9] * 3
    for p in m.parts:
        for v in p.bm.verts:
            q = bm.B2R(v.co)
            for a in range(3):
                mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
    empty = bpy.data.objects.new(m.name, None)
    bpy.context.scene.collection.objects.link(empty)
    parts = {}
    for p in m.parts:
        smooth = p.extra.pop("smooth", False)
        obj = p.finish(empty)
        if smooth:
            obj.data.shade_smooth()
            obj.data.set_sharp_from_angle(angle=math.radians(smooth))
        parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency, "collide": p.collide,
                           "fidelity": p.fidelity, "smooth": bool(smooth), "tris": sum(len(f.vertices) - 2 for f in obj.data.polygons)}
        kb.preview_material(obj, p)
    fl = b["kind"] == "float"
    size = [maxs[0] - mins[0], maxs[1] - (mins[1] if fl else 0), maxs[2] - mins[2]]
    tris = sum(d["tris"] for d in parts.values())
    for a, ax in enumerate("WHD"):
        if abs(size[a] - b["size"][a]) > max(0.12, b["size"][a] * 0.03):
            warn.append(f"{ax} {size[a]:.2f} wanted {b['size'][a]}")
        mid = 0 if a != 1 or fl else None
        if mid is not None and b["name"] != "VortexFunnel" and abs(mins[a] + maxs[a]) / 2 > max(0.06, b["size"][a] * 0.02):
            warn.append(f"{ax} off centre by {(mins[a] + maxs[a]) / 2:.2f}")
    if tris > b["limit"]:
        warn.append(f"TRIS over {b['limit']}")
    if len(parts) > 7:
        warn.append("PARTS")
    for s, d in parts.items():
        if not d["tris"]:
            warn.append("EMPTY " + s)
        if (d["material"] == "Neon") != s.startswith("Glow"):
            warn.append("MATERIAL " + s)
    print("ITEM", m.name, " x ".join(f"{s:.2f}" for s in size), "x", round(mins[0], 2), round(maxs[0], 2), "y", round(mins[1], 2), round(maxs[1], 2), "z", round(mins[2], 2), round(maxs[2], 2),
          "tris", tris, {s: d["tris"] for s, d in parts.items()}, "!! " + "; ".join(warn) if warn else "ok")
    glows = [s for s in parts if s.startswith("Glow")]
    info = {"id": m.name, "note": m.note, "zone": "Portal", "kind": b["kind"], "glow": {"parts": glows, "color": list(b["glow"] or parts[glows[0]]["color"])}}
    ITEMS.append({"name": m.name, "zone": "Night", "empty": empty, "min": mins, "max": maxs, "size": size, "tris": tris, "warn": warn, "kind": b["kind"],
                  "manifest": {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts, **info}})


def export():
    models_dir = os.path.join(ROOT, "models")
    x = 0.0
    for it in ITEMS:
        it["empty"].location = bm.R2B(x - it["min"][0], 0, 0)
        x += it["max"][0] - it["min"][0] + 6
    keep = {ob for it in ITEMS for ob in (it["empty"], *it["empty"].children)}
    for ob in bpy.context.scene.objects:
        ob.select_set(ob in keep)
    glb = os.path.join(models_dir, KIT + ".glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    with open(os.path.join(models_dir, KIT + "_manifest.json"), "w") as fh:
        json.dump({"version": 1, "models": {it["name"]: it["manifest"] for it in ITEMS}}, fh, indent=1)
    print("EXPORTED", glb, os.path.getsize(glb), "models", len(ITEMS), "tris", sum(it["tris"] for it in ITEMS))


# ==========================================================================================
# previews: the way the game shows it (src/client/MysticPortal.luau), night and day
# ==========================================================================================
class Stage(kb.Studio):
    def __init__(self):
        super().__init__()
        sc = self.sc
        nt = sc.world.node_tree
        # a sky that goes from the horizon colour to the top colour
        geo, sep, ramp = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
        neg = nt.nodes.new("ShaderNodeMath")
        neg.operation = "MULTIPLY"
        neg.inputs[1].default_value = -1.6
        nt.links.new(geo.outputs["Incoming"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], neg.inputs[0])
        nt.links.new(neg.outputs[0], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], self.sky.inputs["Color"])
        self.ramp = ramp
        self.lamps, self.props = [], []

    def zone(self, name):
        z = ZONES[name]
        lin = lambda c: [bm.srgb_to_lin(v) for v in c]
        top, low = z["sky"]
        self.ramp.color_ramp.elements[0].color = (*lin(low), 1)
        self.ramp.color_ramp.elements[1].color = (*lin(top), 1)
        self.sky.inputs["Strength"].default_value = 1.0
        self.fill.inputs["Color"].default_value = (*z["fill"], 1)
        self.fill.inputs["Strength"].default_value = z["amb"]
        self.sun.data.energy, self.sun.data.color = z["power"], z["sun"]
        self.rim.data.energy, self.rim.data.color = z["rimpower"], z["rim"]
        self.floor.data.materials.clear()
        self.floor.data.materials.append(kb.simple_mat("Floor_" + name, z["floor"]))
        self.now = name

    def lamp(self, at, color, energy, size=2.0):
        l = bpy.data.lights.new("Lamp", "POINT")
        l.energy, l.color, l.shadow_soft_size = energy, color, size
        l.use_shadow = False
        o = bpy.data.objects.new("Lamp", l)
        o.location = bm.R2B(*at)
        self.sc.collection.objects.link(o)
        self.lamps.append(o)

    def stars(self, n=420):
        """Little lights in the night sky."""
        p = bm.Model("SkyProp").part("GlowSky", (225, 215, 255), "Neon")
        bm.MODELS.pop()
        r = random.Random(3)
        for _ in range(n):
            a, e = r.uniform(0, TAU), math.asin(r.uniform(0.03, 0.95))
            d = Vector((math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)))
            p.ico(d * 900, r.choice((0.7, 0.9, 1.0, 1.6)), 1)
        o = p.finish(None)
        kb.preview_material(o, p)
        o.data.materials[0].use_backface_culling = False
        self.props.append(o)

    def clear(self):
        super().clear()
        for o in self.lamps + self.props:
            bpy.data.objects.remove(o)
        self.lamps, self.props = [], []

    def put(self, name, matrix):
        """Copy of a model with a Roblox-space matrix."""
        it = next((i for i in ITEMS if i["name"] == name), None)
        if not it:
            return
        e = self.place(name, 0, 0)
        c = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Roblox -> Blender
        e.matrix_world = c @ matrix @ c.inverted()
        return e

    def shine(self, path, w, h, amount=0.9):
        """Bloom like Roblox gives neon: only what glows is drawn a second time, blurred and added."""
        import numpy as np
        sc = self.sc
        keep = (self.sun.data.energy, self.rim.data.energy, self.fill.inputs["Strength"].default_value, self.sky.inputs["Strength"].default_value, sc.eevee.taa_render_samples)
        energies = [o.data.energy for o in self.lamps]
        self.sun.data.energy = self.rim.data.energy = 0
        self.fill.inputs["Strength"].default_value = self.sky.inputs["Strength"].default_value = 0
        for o in self.lamps:
            o.data.energy = 0
        tmp = path + ".glow.png"
        sc.render.filepath = tmp
        sc.eevee.taa_render_samples = 8
        bpy.ops.render.render(write_still=True)
        self.sun.data.energy, self.rim.data.energy, self.fill.inputs["Strength"].default_value, self.sky.inputs["Strength"].default_value, sc.eevee.taa_render_samples = keep
        for o, e in zip(self.lamps, energies):
            o.data.energy = e
        a, g = kb.read_png(path), kb.read_png(tmp)
        os.remove(tmp)
        lin = np.where(g[..., :3] <= 0.04045, g[..., :3] / 12.92, ((g[..., :3] + 0.055) / 1.055) ** 2.4)
        fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]
        add = np.zeros_like(lin)
        for sigma, k in ((w * 0.004, 0.45), (w * 0.013, 0.35), (w * 0.04, 0.3)):
            G = np.exp(-2 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
            for c in range(3):
                add[..., c] += k * np.real(np.fft.ifft2(np.fft.fft2(lin[..., c]) * G))
        base = np.where(a[..., :3] <= 0.04045, a[..., :3] / 12.92, ((a[..., :3] + 0.055) / 1.055) ** 2.4)
        res = np.clip(base + amount * np.clip(add, 0, None), 0, 1)
        a[..., :3] = np.where(res <= 0.0031308, res * 12.92, 1.055 * res ** (1 / 2.4) - 0.055)
        kb.write_png(path, a)


def mat(at=(0, 0, 0), r=(0, 0, 0), scale=1.0):
    """CFrame.new(at) * CFrame.Angles(r in degrees) * scale, in Roblox space."""
    x, y, z = (Matrix.Rotation(math.radians(v), 4, ax) for v, ax in zip(r, "XYZ"))
    return Matrix.Translation(Vector(at)) @ x @ y @ z @ Matrix.Scale(scale, 4)


def look_at(at, eye, scale=1.0):
    """CFrame.lookAt(at, eye): the front (-Z) of the model shows itself to the eye."""
    z = (Vector(at) - Vector(eye)).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    return Matrix.Translation(Vector(at)) @ Matrix(((x.x, y.x, z.x, 0), (x.y, y.y, z.y, 0), (x.z, y.z, z.z, 0), (0, 0, 0, 1))) @ Matrix.Scale(scale, 4)


SIGN_COLORS = [(255, 214, 110), (90, 230, 120), (255, 120, 150), (90, 190, 255), (255, 110, 40), (190, 120, 255), (60, 235, 230), (255, 205, 90)]


def assemble(st, eye, layout="game"):
    """The open gate, all eight tablets lit. layout: 'open' = the numbers of MysticPortal.luau when it is
    open (tablets circle it), 'game' = its arc of tablets while you collect, 'wide' = the same arc without tablets in front of the
    dragons' faces, 'spec' = rings round the opening. Several, one for each view: 'wide+open'."""
    st.put("PortalDais", mat())
    st.put("MysticGate", mat())
    st.put("VortexFunnel", mat((0, MID, 0.5), (0, 0, 20)))
    st.put("VortexArms", mat((0, MID, 0.2), (0, 0, 35)))
    st.put("VortexStars", mat((0, MID, -0.8), (0, 0, -20)))
    st.put("VortexHeart", mat((0, MID, -0.6), (0, 0, 8)))
    if layout == "spec":
        st.put("RuneRingBig", mat((0, MID, 0), (-18, 0, 0)) @ mat(r=(0, 0, 7)))
        st.put("RuneRingMid", mat((0, MID, 0), (24, 0, 0)) @ mat(r=(0, 0, -11)))
    else:
        st.put("RuneRingBig", mat((0, 17, 5.5), (2, 6, 7), 1.3))
        st.put("RuneRingMid", mat((0, 17, 7.1), (-4, 5, -11), 1.3))
    for i in range(8):
        if layout == "spec":
            a = math.radians(202 - 224 * i / 7)
            at = (math.cos(a) * 17, 12 + math.sin(a) * 17, -6)
        else:
            a = math.radians(196 - 212 * i / 7 if layout == "game" else (196 - 22 * i if i < 4 else 50 - 22 * (i - 4)))  # "wide" leaves the faces free
            at = (math.cos(a) * 21.5, 13.5 + math.sin(a) * 19 + 0.45 * math.sin(i * 0.9), -8.5)
        if layout == "open":  # the gate is open: they circle it
            b = TAU * (i + 0.5) / 8
            at = (math.cos(b) * 25, 15 + math.sin(2 * b) * 2.2, math.sin(b) * 19)
        e = st.put(f"RuneStone{i + 1}", look_at(at, (eye[0], at[1] + (eye[1] - at[1]) * 0.35, eye[2]), 1.05))
        if e:  # its zone's colour
            for c in e.children:
                if c.name.split("__")[1].startswith("GlowSign"):
                    name = f"Sign{i}"
                    mt = bpy.data.materials.get(name)
                    if not mt:
                        mt = c.data.materials[0].copy()
                        mt.name = name
                        b = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                        b.inputs["Emission Color"].default_value = (*[bm.srgb_to_lin(v) for v in SIGN_COLORS[i]], 1)
                    c.data = c.data.copy()
                    c.data.materials[0] = mt
    for i in range(1, 9):
        side = 1 if i % 2 == 0 else -1
        at = (side * (19 + (i * 5.3) % 7), 5 + (i * 7.7) % 27, -4 + (i * 3.1) % 10)
        st.put(f"FloatRock{i % 2 + 1}", mat(at, (6, i * 77, 5), 0.55 + (i * 0.37) % 0.5))
    for side in (-1, 1):
        st.put("PortalCrystals", mat((side * 23, 0, -5), (0, math.degrees(0.7) * side, 0), 0.9))


def night_or_day(st, name):
    st.zone(name)
    night = name == "Night"
    if night:
        st.stars()
    k = 1.0 if night else 0.35
    st.lamp((0, MID, -4.5), (0.25, 0.65, 1.0), 9000 * k)
    st.lamp((0, 31, -5), (1.0, 0.25, 0.85), 6500 * k)
    st.lamp((0, MID, 9), (0.8, 0.25, 1.0), 6000 * k)
    for x in (-22, 23):
        st.lamp((x, 5, -11), (0.3, 0.7, 1.0), 1800 * k)


def scene_picture(st, name, path, w, h, layout="game"):
    """Two pictures side by side: straight from the front, and from 35 degrees at eye height."""
    import numpy as np
    out = np.zeros((h, w * 2 + 6, 4), dtype=np.float32)
    out[..., 3] = 1
    a = math.radians(35)
    for i, (frm, to, lens) in enumerate((((0, 7.5, -66), (0, 17.6, 0), 38), ((-math.sin(a) * 50, 5.0, -math.cos(a) * 50), (0, 16.4, 0), 29))):
        st.clear()
        night_or_day(st, name)
        assemble(st, frm, layout.split("+")[min(i, layout.count("+"))])
        st.person.location = bm.R2B(-7.5 if i == 0 else -10, 0, -18.5)
        tmp = path + f".{i}.png"
        st.shoot(frm, to, lens, tmp, w, h)
        st.shine(tmp, w, h, 0.85 if name == "Night" else 0.4)
        out[:, i * (w + 6):i * (w + 6) + w] = kb.read_png(tmp)
        os.remove(tmp)
    kb.write_png(path, out)
    print("SCENE", path)


VIEWS = {"front": (-0.42, 0.14, -1.0), "face": (0, 0.05, -1), "back": (0.55, 0.3, 1.0), "top": (-0.2, 1.3, -0.9), "side": (-1.0, 0.2, -0.2), "right": (0.75, 0.25, -1.0), "flat": (0, 0, -1)}


def piece(st, it, path, w, h, view, person=True, pad=1.06, shine=0.5):
    """One model filling the picture (floating ones hang in the air)."""
    st.clear()
    st.zone(it.get("light", "Night"))
    lift = 0.0 if it["kind"] == "stand" else 1.0 - it["min"][1]
    mn = [it["min"][0], it["min"][1] + lift, it["min"][2]]
    mx = [it["max"][0], it["max"][1] + lift, it["max"][2]]
    st.put(it["name"], mat((0, lift, 0)))
    keep = (it["min"], it["max"])
    size = max(mx[a] - mn[a] for a in range(3))
    lv = Vector(view).normalized() * size * 1.3
    st.lamp((lv.x - size * 0.5, mx[1] + size * 0.4 + max(lv.y, 0), lv.z), (0.85, 0.85, 1.0), (170 if st.now == "Night" else 40) * size * size)
    d = Vector(view).normalized()
    lens = 50
    tw = 18 / lens
    th = tw * h / w
    if h > w:
        tw, th = tw * w / h, tw
    pts = [Vector((x, y, z)) for x in (mn[0], mx[0]) for y in (max(0, mn[1]), mx[1]) for z in (mn[2], mx[2])]
    c, f = sum(pts, Vector()) / 8, -d
    right = f.cross(Vector((0, 1, 0))).normalized()
    up = right.cross(f)
    for _ in range(3):
        dist = max(max(abs((q - c).dot(right)) * pad / tw, abs((q - c).dot(up)) * pad / th) - (q - c).dot(f) for q in pts)
        cam = c - f * dist
        us, rs = [(q - cam).dot(up) / (q - cam).dot(f) for q in pts], [(q - cam).dot(right) / (q - cam).dot(f) for q in pts]
        c = c + up * ((min(us) + max(us)) / 2 * dist) + right * ((min(rs) + max(rs)) / 2 * dist)
    cam = c - f * dist
    st.person.location = bm.R2B(mn[0] - 1.6, 0, mn[2]) if person else (0, 0, -500)
    st.shoot(tuple(cam), tuple(c), lens, path, w, h)
    st.shine(path, w, h, shine)
    st.person.location = (0, 0, -500)
    return keep


def pieces_sheet(st, path):
    """Every model on its own: the gate big (front and back), the rest in a grid."""
    import numpy as np
    names = {it["name"]: it for it in ITEMS}
    W, H = 2400, 2600
    out = np.zeros((H, W, 4), dtype=np.float32)
    out[..., 3] = 1
    cells = [("MysticGate", 0, 0, 900, 900, "front"), ("MysticGate", 900, 0, 900, 900, "back"), ("PortalDais", 1800, 0, 600, 450, "top"), ("PortalCrystals", 1800, 450, 600, 450, "front"),
             ("VortexFunnel", 0, 900, 480, 480, "right"), ("VortexArms", 480, 900, 480, 480, "flat"), ("VortexStars", 960, 900, 480, 480, "flat"), ("VortexHeart", 1440, 900, 480, 480, "face"), ("FloatRock1", 1920, 900, 480, 480, "front"),
             ("RuneRingBig", 0, 1380, 660, 660, "flat"), ("RuneRingMid", 660, 1380, 660, 660, "flat"), ("RuneRingBig", 1320, 1380, 600, 660, "front"), ("FloatRock2", 1920, 1380, 480, 660, "front")]
    cells += [(f"RuneStone{i + 1}", 300 * i, 2040, 300, 560, "face" if i % 2 else "right") for i in range(8)]
    tmp = path + ".tile.png"
    for n, x, y, w, h, v in cells:
        if n in names:
            piece(st, names[n], tmp, w - 6, h - 6, VIEWS[v], person=n in ("MysticGate", "PortalDais", "PortalCrystals"))
            out[H - y - h + 3:H - y - 3, x + 3:x + w - 3] = kb.read_png(tmp)
    if os.path.exists(tmp):
        os.remove(tmp)
    kb.write_png(path, out)
    print("SHEET", path)


def main():
    bm.clear_scene()
    kb.ZONES.update(ZONES)
    kb.ITEMS = ITEMS  # its studio places what this file built
    build_all()
    out = OPT.get("out") or os.path.join(ROOT, "previews")
    os.makedirs(out, exist_ok=True)
    if not QUICK:
        export()
    for it in ITEMS:
        it["empty"].location = (0, 0, 0)
    st = Stage()
    st.hide_models()
    st.person.location = (0, 0, -500)
    if QUICK:
        st.sc.eevee.taa_render_samples = 12
        for s in [s for s in OPT.get("scene", "").split(",") if s]:
            w, h = (800, 800) if "half" in ARGS else (1300, 1300)
            scene_picture(st, s.capitalize(), os.path.join(out, f"{KIT}_{s.capitalize()}{'_' + OPT['layout'] if 'layout' in OPT else ''}.png"), w, h, OPT.get("layout", "game"))
        if "sheet" in ARGS:
            pieces_sheet(st, os.path.join(out, KIT + "_Pieces.png"))
        if "scene" not in OPT and "sheet" not in ARGS and "views" in OPT:
            for it in ITEMS:
                it["light"] = OPT.get("light", "Night").capitalize()
                for v in OPT["views"].split(","):
                    s = int(OPT.get("res", "900"))
                    piece(st, it, os.path.join(out, f"{it['name']}_{v}.png"), s, s, VIEWS[v], person=it["kind"] == "stand")
        return
    st.sc.eevee.taa_render_samples = 40
    scene_picture(st, "Night", os.path.join(out, KIT + "_Night.png"), 1400, 1400, "wide+open")
    scene_picture(st, "Day", os.path.join(out, KIT + "_Day.png"), 1400, 1400, "wide+open")
    pieces_sheet(st, os.path.join(out, KIT + "_Pieces.png"))
    st.clear()
    for it in ITEMS:
        for ob in it["empty"].children:
            ob.hide_render = False
    x = 0.0
    for it in ITEMS:
        it["empty"].location = bm.R2B(x - it["min"][0], 0, 0)
        x += it["max"][0] - it["min"][0] + 6
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", KIT + ".blend"), compress=True)
    print("SAVED", len(ITEMS), "models; warnings:", [(it["name"], it["warn"]) for it in ITEMS if it["warn"]])


if __name__ == "__main__":
    main()
