# The Lost Sea (4th ocean), scenery kit B: Sunken City and Ghost Harbor.
#
#   python assets/blender/run_slot.py make_lostsea_b.py                       full export + preview sheets
#   python assets/blender/run_slot.py make_lostsea_b.py quick out=<dir> only=Temple,Column     previews only
#
# Writes assets/models/LostSeaKit_B.glb (+ LostSeaKit_B_manifest.json), assets/blender/LostSeaKit_B.blend and
# assets/previews/LostSeaKit_B_*.png. Conventions of build_models.py / make_landmarks.py: Roblox coordinates,
# 1 unit = 1 stud, origin = bottom centre at floor level (rocky feet reach about 1 stud below 0), front = -Z.
# Mesh objects are "<Model>__<Part>"; one part = one colour + material. Neon parts start with "Glow".
import json
import math
import os
import random
import sys
from contextlib import contextmanager

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import make_landmarks as lm  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "quick" in ARGS
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
ONLY = [s for s in OPT.get("only", "").split(",") if s]
ROOT = os.path.abspath(os.path.join(HERE, ".."))
KIT = "LostSeaKit_B"
TAU = math.pi * 2
rng = random.Random(1)

# ------------------------------------------------------------------------------------------ palette
MARBLE = (242, 236, 220)
SHADE = (204, 192, 170)
LAPIS = (48, 84, 168)
LAPIS_D = (34, 54, 104)
TURQ = (36, 168, 160)
GOLD = (255, 196, 60)
GOLD_D = (206, 140, 40)
CORAL = (242, 104, 104)
WEED = (62, 134, 84)
TERRA = (206, 110, 72)
GLOW_GOLD = (255, 170, 30)

WOOD = (124, 108, 92)
WOOD_L = (158, 140, 116)
WOOD_D = (62, 54, 56)
RUST = (150, 82, 52)
IRON = (74, 78, 88)
SAIL = (196, 206, 190)
BONE = (170, 178, 160)
BONE_D = (118, 128, 116)
STONE = (148, 158, 156)
STONE_D = (92, 102, 106)
MOSS = (74, 122, 78)
BLACK = (34, 32, 40)
GLOW_GREEN = (40, 255, 120)

ZONES = {
    "SunkenCity": {"floor": (214, 202, 176), "water": (30, 130, 160), "sun": (1.0, 0.95, 0.84), "power": 3.0, "amb": 0.9},
    "GhostHarbor": {"floor": (62, 74, 72), "water": (28, 64, 62), "sun": (0.78, 1.0, 0.9), "power": 2.9, "amb": 1.5},
}
BUILDERS = []  # (name, zone, function)
ITEMS = []


def model(zone, size, note, center=True, clear=None, glow=None):
    """Decorator: registers a builder. size = the W x H x D asked for; clear = (width, height) you sail through."""
    def deco(fn):
        name = "".join(w.capitalize() for w in fn.__name__.split("_"))
        BUILDERS.append({"name": name, "zone": zone, "size": size, "note": note, "fn": fn, "center": center,
                         "clear": clear, "glow": glow})
        return fn
    return deco


# ------------------------------------------------------------------------------------------ helpers
def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return tuple(lerp(p, q, t) for p, q in zip(a, b))


def rot(rx=0.0, ry=0.0, rz=0.0):
    return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()


def xform(pivot=(0, 0, 0), r=(0, 0, 0), move=(0, 0, 0), scale=1.0):
    """Turn about `pivot` (degrees), then move."""
    m, pv, mv = rot(*r), Vector(pivot), Vector(move)
    return lambda p: m @ ((Vector(p) - pv) * scale) + pv + mv


@contextmanager
def moved(m, fn):
    """Everything added to the model's parts inside the block goes through fn (Roblox coordinates)."""
    start = {id(p): len(p.bm.verts) for p in m.parts}
    yield
    for p in m.parts:
        for v in list(p.bm.verts)[start.get(id(p), 0):]:
            v.co = bm.R2B(*fn(bm.B2R(v.co)))


def solid(part, vs, quads):
    vv = [part.vv(v) for v in vs]
    part._closed([part.f([vv[i] for i in q]) for q in quads])


CUBE = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))


def box(part, c, size, r=(0, 0, 0), jitter=0.0, taper=1.0):
    """Plain 12-triangle block, centre c; taper shrinks the top; jitter knocks the corners about (rubble)."""
    m = rot(*r)
    vs = []
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                t = taper if j > 0 else 1.0
                q = Vector((i * size[0] / 2 * t, j * size[1] / 2, k * size[2] / 2 * t))
                if jitter:
                    q += Vector([rng.uniform(-jitter, jitter) for _ in range(3)])
                vs.append(m @ q + Vector(c))
    solid(part, vs, CUBE)


def beam(part, a, b, w, h, up=(0, 1, 0), w1=None, h1=None):
    """Square timber / stone beam from a to b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = Vector(up)
    s = d.cross(u)
    if s.length < 1e-4:
        s = d.orthogonal()
    s.normalize()
    u = s.cross(d).normalized()
    w1, h1 = w if w1 is None else w1, h if h1 is None else h1
    vs = []
    for q, ww, hh in ((a, w, h), (b, w1, h1)):
        for j in (-1, 1):
            for k in (-1, 1):
                vs.append(q + u * (j * hh / 2) + s * (k * ww / 2))
    solid(part, vs, CUBE)


def extrude(part, outline, w0, w1, at):
    """Closed slab: 2D outline (u, v) between depths w0 and w1; at(u, v, w) -> point."""
    a = [part.vv(at(u, v, w0)) for u, v in outline]
    b = [part.vv(at(u, v, w1)) for u, v in outline]
    n = len(outline)
    faces = [part.f(list(reversed(a))), part.f(b)]
    faces += [part.f([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]) for i in range(n)]
    part._closed(faces)


def strip_wall(part, low, up, z0, z1, at=None):
    """Closed wall between a lower and an upper outline (lists of (x, y), same length): arches, ragged ruins."""
    at = at or (lambda x, y, z: (x, y, z))
    grid = [[part.vv(at(x, y, z)) for x, y in line] for z in (z0, z1) for line in (low, up)]
    lf, uf, lb, ub = grid
    faces = [part.f([lf[0], uf[0], ub[0], lb[0]]), part.f([lf[-1], lb[-1], ub[-1], uf[-1]])]
    for i in range(len(low) - 1):
        for a, b in ((lf, uf), (uf, ub), (ub, lb), (lb, lf)):
            faces.append(part.f([a[i], a[i + 1], b[i + 1], b[i]]))
    part._closed(faces)


def ring(c, r, n, phase=0.0, sx=1.0, sz=1.0, star=1.0):
    return [(c[0] + math.cos(phase + TAU * k / n) * r * sx * (star if k % 2 else 1), c[1],
             c[2] + math.sin(phase + TAU * k / n) * r * sz * (star if k % 2 else 1)) for k in range(n)]


def loft(part, rings, cap0=True, cap1=True):
    """lm.loft with optional ends (hidden ends cost triangles)."""
    if cap0 and cap1:
        return lm.loft(part, rings)
    vs = [[part.vv(p) for p in r] for r in rings]
    n = len(rings[0])
    faces = [part.f([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]) for a, b in zip(vs[:-1], vs[1:]) for k in range(n)]
    if cap0:
        faces.append(part.f(list(reversed(vs[0]))))
    if cap1:
        faces.append(part.f(vs[-1]))
    part._closed(faces)


WAVE = [(-1.25, -1.0), (1.25, -1.0), (0.62, -0.62), (0.4, -0.15), (0.5, 0.3), (0.95, 0.62), (0.35, 0.95), (-0.35, 0.72), (-0.85, 0.1)]  # breaking wave


def lathe(part, c, profile, n=10, star=1.0, phase=0.0):
    """Turned shape: profile = [(radius, y)...] from the bottom up."""
    lm.loft(part, [ring((c[0], c[1] + y, c[2]), max(r, 0.02), n, phase, star=star) for r, y in profile])


def pipe(part, a, b, r0, r1=None, n=6, caps=True):
    part.cyl(a, b, r0, r0 if r1 is None else r1, segs=n, caps=caps)


def rock(part, c, r, scale=(1, 0.75, 1), jitter=0.2, subdiv=2, floor=-1.0):
    """Faceted boulder, flattened where it would go deeper than `floor`."""
    n0 = len(part.bm.verts)
    part.ico(c, r, subdiv, scale=scale, jitter=jitter, rot=rng.uniform(0, TAU))
    for v in list(part.bm.verts)[n0:]:
        v.co.z = max(v.co.z, floor)


def sheet(part, fn, nu, nv, skip=None, both=True):
    """Thin surface fn(u, v); skip(i, j) leaves torn holes."""
    pts = [[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    for flip in ((False, True) if both else (False,)):
        vs = {}
        for i in range(nu):
            for j in range(nv):
                if skip and skip(i, j):
                    continue
                q = []
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    if (a, b) not in vs:
                        vs[(a, b)] = part.vv(pts[a][b])
                    q.append(vs[(a, b)])
                part.f(list(reversed(q)) if flip else q)


def crack(part, pts, normal, width=0.3, lift=0.04):
    """Dark zig-zag line on a surface, pointed at both ends, seen from the `normal` side."""
    n = Vector(normal).normalized()
    pts = [Vector(p) + n * lift for p in pts]
    L, R = [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        s = n.cross(d).normalized()
        w = width * (0.08 if i in (0, len(pts) - 1) else 0.5)
        L.append(part.vv(p + s * w))
        R.append(part.vv(p - s * w))
    for i in range(len(pts) - 1):
        part.f([R[i], R[i + 1], L[i + 1], L[i]])


def blades(part, c, n, h, spread=0.8, w=0.5):
    """Clump of sea grass: curved double-sided blades."""
    for k in range(n):
        a = TAU * k / n + rng.uniform(-0.4, 0.4)
        hh, out = h * rng.uniform(0.65, 1.1), spread * rng.uniform(0.5, 1.2)
        d = Vector((math.cos(a), 0, math.sin(a)))
        s = Vector((-d.z, 0, d.x))
        base = Vector(c) + d * out * 0.3
        mid, tip = base + d * out * 0.35 + Vector((0, hh * 0.55, 0)), base + d * out * 1.1 + Vector((0, hh, 0))
        part.dquad(base - s * w / 2, base + s * w / 2, mid + s * w * 0.42, mid - s * w * 0.42)
        part.dtri(mid - s * w * 0.42, mid + s * w * 0.42, tip)


def drape(part, top, length, w=0.45, yaw=0.0):
    """Hanging weed: a wavy double-sided strip ending in a point."""
    s = Vector((math.cos(yaw), 0, math.sin(yaw)))
    f = Vector((-s.z, 0, s.x))
    ph = rng.uniform(0, TAU)
    pts = [Vector(top) + f * (0.25 * math.sin(ph + t * 5)) + s * (0.3 * math.sin(ph + t * 4)) - Vector((0, length * t, 0)) for t in (0, 0.4, 0.75, 1)]
    ws = (w * 0.5, w * 0.6, w * 0.45)
    for i in range(2):
        part.dquad(pts[i] - s * ws[i], pts[i] + s * ws[i], pts[i + 1] + s * ws[i + 1], pts[i + 1] - s * ws[i + 1])
    part.dtri(pts[2] - s * ws[2], pts[2] + s * ws[2], pts[3])


def twig(part, a, d, length, r, depth, tips=None, bend=0.35, n=4, fork=2):
    """Bare branching coral. tips = list that collects the branch ends."""
    d = Vector(d).normalized()
    a = Vector(a)
    b = a + (d + Vector((rng.uniform(-bend, bend), 0.1, rng.uniform(-bend, bend)))).normalized() * length * 0.5
    c = b + (d + Vector((rng.uniform(-bend, bend), 0.3, rng.uniform(-bend, bend)))).normalized() * length * 0.5
    part.tube([a, b, c], [r, r * 0.8, r * 0.62], segs=n, caps=depth == 0)
    if depth == 0:
        if tips is not None:
            tips.append((tuple(c), r))
        return
    a0 = rng.uniform(0, TAU)
    for k in range(fork):
        an = a0 + TAU * k / fork
        side = Vector((math.cos(an), 0, math.sin(an)))
        twig(part, c, d + side * rng.uniform(0.6, 0.95), length * rng.uniform(0.62, 0.8), r * 0.62, depth - 1, tips, bend, n, fork)


def coral_tubes(part, c, n, h, r, spread=1.0):
    """Little bunch of coral fingers."""
    for k in range(n):
        a = TAU * k / n + rng.uniform(-0.3, 0.3)
        o = 0 if k == 0 else spread
        hh = h * (1 if k == 0 else rng.uniform(0.5, 0.85))
        b = (c[0] + math.cos(a) * o * 0.5, c[1] - 0.2, c[2] + math.sin(a) * o * 0.5)
        t = (c[0] + math.cos(a) * o * 1.1, c[1] + hh, c[2] + math.sin(a) * o * 1.1)
        part.cyl(b, t, r * 0.7, r, segs=5)


def chain(part, pts, link, wire, n=8, start=0, sides=4):
    """Chain of real links along a curve: every other link is turned a quarter."""
    pts = [Vector(p) for p in pts]
    cum = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        cum.append(cum[-1] + (b - a).length)

    def at(s):
        for i in range(len(pts) - 1):
            if s <= cum[i + 1] or i == len(pts) - 2:
                return pts[i].lerp(pts[i + 1], (s - cum[i]) / max(1e-6, cum[i + 1] - cum[i]))
    step = link * 0.74
    count = max(1, int(cum[-1] / step))
    for k in range(count):
        s = cum[-1] * (k + 0.5) / count
        c, d = at(s), (at(min(cum[-1], s + 0.2)) - at(max(0, s - 0.2))).normalized()
        side = d.cross(Vector((0, 1, 0)))
        side = side.normalized() if side.length > 0.05 else Vector((1, 0, 0)) - d * d.x
        side.normalize()
        up = side.cross(d).normalized()
        e = side if (k + start) % 2 else up
        loop = []
        for j in range(n):
            t = TAU * (j + 0.5) / n
            loop.append(c + d * (math.cos(t) * link * 0.5) + e * (math.sin(t) * link * 0.33))
        part.tube(loop, wire, segs=sides, loop=True, up=tuple(d.cross(e)))


def arch_pts(cx, cy, r, n, a0=180.0, a1=0.0):
    return [(cx + math.cos(math.radians(lerp(a0, a1, i / n))) * r, cy + math.sin(math.radians(lerp(a0, a1, i / n))) * r) for i in range(n + 1)]


def voussoirs(part, cx, cy, r0, r1, z0, z1, n, a0=180.0, a1=0.0, gap=0.0, only=None, at=None):
    """Wedge stones round an arch."""
    at = at or (lambda x, y, z: (x, y, z))
    for i in range(n):
        if only and not only(i):
            continue
        t0, t1 = math.radians(lerp(a0, a1, (i + gap) / n)), math.radians(lerp(a0, a1, (i + 1 - gap) / n))
        vs = [at(cx + math.cos(t) * r, cy + math.sin(t) * r, z) for t in (t0, t1) for r in (r0, r1) for z in (z0, z1)]
        solid(part, vs, CUBE)


def column(stone, trim, c, h, r, n=16, cap=True, broken=None, gold=None, plinth=1.32):
    """Fluted column with a plinth and capital; broken = height of the jagged stump."""
    x, y, z = c
    box(trim, (x, y + r * 0.16, z), (r * 2 * plinth, r * 0.32, r * 2 * plinth))
    trim.cyl((x, y + r * 0.32, z), (x, y + r * 0.72, z), r * 1.24, r * 1.0, segs=10, caps=False)
    y0, y1 = y + r * 0.7, y + (h - r * 0.95 if cap else h)
    if broken:
        rings = [ring((x, y0, z), r, n, star=0.86)]
        top = ring((x, y + broken, z), r * 0.95, n, star=0.86)
        ph = rng.uniform(0, TAU)
        top = [(p[0], p[1] + r * 0.9 * math.sin(ph + TAU * k / n) + rng.uniform(-0.25, 0.25) * r, p[2]) for k, p in enumerate(top)]
        loft(stone, rings + [top], cap0=False)
        return
    loft(stone, [ring((x, y0, z), r, n, star=0.86), ring((x, y1, z), r * 0.84, n, star=0.86)], False, False)
    if cap:
        (gold or trim).cyl((x, y1 - r * 0.02, z), (x, y1 + r * 0.6, z), r * 0.86, r * 1.25, segs=10, caps=False)
        box(trim, (x, y1 + r * 0.77, z), (r * 2.6, r * 0.36, r * 2.6))


def scallop(shell, rib, c, r, depth, n=7, ribs=True):
    """Fan shell standing up, ribs on its -Z face."""
    x, y, z = c
    pts = [(-r * 0.42, 0.0)]
    for k in range(n):
        for q, f in ((0.08, 0.93), (0.5, 1.06), (0.92, 0.93)):
            a = math.radians(188 - 196 * (k + q) / n)
            pts.append((math.cos(a) * r * f, math.sin(a) * r * f * 0.92 + r * 0.12))
    pts.append((r * 0.42, 0.0))
    extrude(shell, pts, -depth / 2, depth / 2, lambda u, v, w: (x + u, y + v, z + w))
    if not ribs:
        return
    for k in range(n):
        a = math.radians(188 - 196 * (k + 0.5) / n)
        beam(rib, (x + math.cos(a) * r * 0.2, y + math.sin(a) * r * 0.2 + r * 0.1, z - depth / 2 - 0.1),
             (x + math.cos(a) * r * 0.94, y + math.sin(a) * r * 0.86 + r * 0.12, z - depth / 2), 0.3, 0.5, up=(0, 0, 1), w1=0.75, h1=0.5)


def outline_trident(s=1.0, base=-1.0):
    """Trident silhouette, about 2 wide and 2 tall, pointing up."""
    half = [(0.0, 1.0), (0.2, 0.62), (0.09, 0.62), (0.09, 0.05), (0.5, 0.12), (0.62, 0.5), (0.5, 0.5), (0.74, 0.9),
            (0.92, 0.5), (0.8, 0.5), (0.7, -0.06), (0.09, -0.16), (0.09, base)]
    return [(x * s, y * s) for x, y in half] + [(-x * s, y * s) for x, y in reversed(half[1:])]


def outline_fish(s=1.0, flip=1):
    """Leaping fish / dolphin silhouette, about 2.4 long."""
    p = [(1.2, -0.25), (0.95, 0.12), (0.55, 0.36), (0.22, 0.44), (0.02, 0.78), (-0.16, 0.4), (-0.6, 0.12), (-0.86, -0.18), (-1.2, -0.06),
         (-1.08, -0.4), (-1.16, -0.82), (-0.84, -0.52), (-0.4, -0.22), (0.1, -0.06), (0.3, -0.34), (0.46, -0.06), (0.9, -0.22)]
    return [(x * s * flip, y * s) for x, y in p]


def outline_star(r0, r1, n=5, phase=90):
    return [(math.cos(math.radians(phase + 180 * k / n)) * (r1 if k % 2 else r0), math.sin(math.radians(phase + 180 * k / n)) * (r1 if k % 2 else r0))
            for k in range(2 * n)]


def catenary(a, b, sag, n=14):
    return [Vector(a).lerp(Vector(b), i / n) - Vector((0, sag * 4 * (i / n) * (1 - i / n), 0)) for i in range(n + 1)]


# ==========================================================================================
# SUNKEN CITY
# ==========================================================================================
@model("SunkenCity", (52, 36, 38), "Ruined sea temple: sail straight through along Z. Right back corner and half the roof have fallen.",
       center=False, clear=(14, 18), glow=(255, 170, 60))
def temple(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Default")
    shade = m.part("Trim", SHADE, "Limestone", collide=True, fidelity="Default")
    roof = m.part("Roof", LAPIS, "Slate", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Foil")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    glow = m.part("GlowAltar", GLOW_GOLD, "Neon")
    F, H = 2.7, 16.8  # floor and column height
    top = F + H
    # stepped platform left and right of the sail-through way, which is only paved
    for sx in (-1, 1):
        for i, (x0, x1, z, y0, y1) in enumerate(((7.3, 26, 19, -1.0, 0.9), (7.5, 25, 18, 0.9, 1.8), (7.7, 24, 17, 1.8, F))):
            (shade if i % 2 else marble).cbox(sx * (x0 + x1) / 2, y0, 0, x1 - x0, y1 - y0, z * 2, cut=0.15, bevel=0.15)
    for k in range(6):
        box(shade, (rng.uniform(-0.2, 0.2), -0.3, -15.6 + k * 6.2), (13.6, 0.9, 5.7), (0, rng.uniform(-1, 1), rng.uniform(-0.6, 0.6)))
    # columns: the right (+X) corner has come down
    spots = [(x, -15.2) for x in (-22, -15.8, -9.7, 9.7, 15.8)] + [(-22, z) for z in (-7.6, 0, 7.6)] + [(x, 15.2) for x in (-22, -15.8, -9.7)]
    for x, z in spots:
        column(marble, shade, (x, F, z), H, 1.62, gold=gold if z < -15 else None, n=12, plinth=1.2)
    for x, z, h in ((22, -15.2, 8.0), (22, -7.6, 12.5), (22, 0, 9.0), (22, 7.6, 3.6), (22, 15.2, 6.5), (15.8, 15.2, 2.4), (9.7, 15.2, 11.5)):
        column(marble, shade, (x, F, z), H, 1.62, broken=h, n=12, plinth=1.2)
    # entablature: beam, marble frieze with gold studs, cornice; broken off on the right
    def ent(x0, z0, x1, z1, lost=(0, 0, 0)):
        d = Vector((x1 - x0, 0, z1 - z0)).normalized()
        a, b = Vector((x0, 0, z0)), Vector((x1, 0, z1))
        for y, w, h, l in ((0.8, 3.4, 1.6, lost[0]), (2.3, 3.0, 1.5, lost[1]), (3.5, 4.3, 0.9, lost[2])):
            beam(marble if h == 1.5 else shade, a + Vector((0, top + y, 0)), b - d * l + Vector((0, top + y, 0)), w, h)
    ent(-24.2, -15.2, 19.6, -15.2, (0, 1.6, 3.4))
    ent(-22, -13.5, -22, 17)
    ent(-24.2, 15.2, -5.4, 15.2, (0, 1.4, 2.4))
    for k in range(10):
        x = -22 + k * 4
        box(gold, (x, top + 2.3, -16.7), (0.85, 0.85, 0.5), (0, 0, 45))
    box(shade, (19.6, top + 0.7, -15.2), (1.6, 1.5, 3.2), (0, 8, -10), jitter=0.3)
    # pediment: the right third has broken away in steps
    E0, RY = top + 3.95, 35.0
    edge = lambda x: E0 + 0.1 + (RY - 1.4 - E0) * (1 - abs(x) / 23)
    xs = [-23, -11.5, 0, 8.0, 10.2, 10.3, 13.2, 13.3, 15.6]
    ups = [edge(x) for x in xs[:4]] + [edge(10.2) - 0.4, edge(10.2) - 2.6, edge(10.2) - 3.4, E0 + 0.9, E0 + 0.25]
    strip_wall(roof, [(x, E0) for x in xs], list(zip(xs, ups)), -15.6, -14.6)
    c0, c1 = (0.3, RY - 0.6, -15.6), (12.4, lerp(RY - 0.6, E0 + 0.3, 12.4 / 25.6), -15.6)
    beam(marble, (-25.6, E0 + 0.3, -15.6), (0.3, RY - 0.6, -15.6), 3.0, 1.5)
    beam(marble, c0, c1, 3.0, 1.5)
    box(marble, (12.8, c1[1] - 0.2, -15.6), (1.5, 1.4, 2.6), (0, 5, -38), jitter=0.3)
    beam(gold, (-25.4, E0 + 1.25, -16.5), (0, RY + 0.35, -16.5), 1.3, 0.4)
    beam(gold, (0, RY + 0.35, -16.5), (9.6, RY + 0.35 - 9.6 * 0.424, -16.5), 1.3, 0.4)
    # gold relief: trident between two leaping dolphins (one is losing its wall)
    face = lambda ox, oy: (lambda u, v, w: (ox + u, oy + v, -15.5 - w))
    extrude(gold, outline_trident(3.7, -0.78), 0, 0.7, face(0, E0 + 3.4))
    extrude(gold, outline_fish(3.5, -1), 0, 0.6, face(-8.0, E0 + 2.6))
    extrude(gold, outline_fish(3.2, 1), 0, 0.6, face(7.2, E0 + 2.4))
    gold.ico((-14.6, E0 + 1.5, -15.7), 0.9, 1)
    gold.ico((-17.4, E0 + 1.0, -15.7), 0.6, 1)
    # corner and ridge ornaments: gold shells; the right one lies on the steps
    scallop(gold, gold, (0, RY + 0.1, -15.6), 1.9, 0.7, n=5, ribs=False)
    scallop(gold, gold, (-25.0, E0 + 0.7, -15.6), 1.6, 0.6, n=5, ribs=False)
    # roof: rows of lapis tiles; the left slope reaches far back, the right one is mostly gone
    def slope(sx, rows):
        a, b = Vector((sx * 26.0, E0 + 0.35, 0)), Vector((0, RY - 0.1, 0))
        for i, t0 in enumerate(rows):
            z = -13.0 + i * 2.55
            cuts = [t for t in (0.0, 0.34, 0.68, 1.0) if t >= t0]
            for q0, q1 in zip(cuts[:-1], cuts[1:]):
                lift = Vector((0, 0.42 - 0.2 * q0, z))
                beam(roof, a.lerp(b, q0) + lift + Vector((0, 0.35, 0)), a.lerp(b, q1) + lift - Vector((0, 0.1, 0)), 2.45, 0.6)
            if i % 2 and cuts[0] < 1:  # raised joint on every other row, with a gold end tile at the eave
                p0, p1 = a.lerp(b, cuts[0]) + Vector((0, 1.0, z + 1.27)), b + Vector((0, 0.9, z + 1.27))
                beam(roof, p0, p1, 0.6, 0.5)
                if sx < 0 and cuts[0] == 0:
                    gold.ico(tuple(p0), 0.62, 1)
    slope(-1, [0, 0, 0, 0, 0, 0, 0.34, 0, 0.34, 0.68])
    slope(1, [0.68, 0.68, 0.34, 0.68, 0.68])
    beam(marble, (0, RY - 0.1, -14), (0, RY - 0.1, 9.5), 1.5, 1.2)
    # bare rafters where the tiles fell
    for z, t in ((-10.5, 0.55), (-5.4, 0.72), (-0.4, 0.46), (4.6, 0.62), (9.0, 0.3)):
        beam(shade, (0, RY - 0.9, z), (lerp(0, 25, t), lerp(RY - 0.9, E0 - 0.2, t), z), 0.8, 0.9)
    for z, t in ((12.4, 0.5), (15.2, 0.62)):
        beam(shade, (-24, E0 + 0.4, z), (lerp(-24, 0, t), lerp(E0, RY, t), z), 0.8, 0.9)
    # fallen roof slab, drums, cornice and shell on the right side (never in the way through)
    with moved(m, xform((17, F, 4), (4, 14, 24), (0, 1.4, 0))):
        for i in range(4):
            for j in range(2):
                box(roof, (13.4 + j * 3.6, F, -0.5 + i * 2.5), (3.5, 0.6, 2.4), jitter=0.12)

    def drum(c, r, a, l):
        c, d = Vector(c), Vector((math.cos(math.radians(a)), 0.06, math.sin(math.radians(a)))) * l / 2
        s = Vector((-math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
        lm.loft(marble, [[tuple(c + d * e + (s * math.cos(TAU * k / 12) + Vector((0, math.sin(TAU * k / 12), 0))) * r * (0.86 if k % 2 else 1)) for k in range(12)] for e in (-1, 1)])
    drum((22.4, 1.5, -21.0), 1.55, 22, 4.6)
    drum((15.5, F + 1.4, 11.6), 1.45, 70, 2.8)
    drum((24.8, 1.5, 11.0), 1.55, -75, 3.0)
    with moved(m, xform((26.0, 0.9, -15.4), (-24, 20, 14))):
        scallop(gold, gold, (26.0, 0.6, -17.6), 1.6, 0.6, n=5)
    for c, z in (((12.5, F + 0.8, 7.5), 1.9), ((17.4, 0.7, -21.4), 1.6), ((26.0, 0.6, -10.6), 1.5)):
        box(shade, c, (z * 1.5, z, z), (rng.uniform(-15, 15), rng.uniform(0, 90), rng.uniform(-15, 15)), jitter=0.2)
    # altars with sea fire, one in each aisle
    for sx, z in ((-1, 0.5), (1, -3.5)):
        x = sx * 14.6
        box(shade, (x, F + 0.5, z), (5.2, 1.0, 4.2))
        box(marble, (x, F + 2.3, z), (3.8, 2.8, 3.0), taper=0.86)
        lathe(gold, (x, F + 3.7, z), [(0.9, 0), (1.3, 0.4), (2.4, 1.3), (2.6, 1.7), (2.2, 1.7)], 10)
        for k, (dx, dz, h, r) in enumerate(((0, 0, 5.2, 1.35), (-0.9, 0.3, 3.4, 0.9), (0.9, -0.3, 3.7, 0.9), (0.1, -0.9, 2.8, 0.7))):
            y = F + 5.2
            glow.tube([(x + dx, y, z + dz), (x + dx * 1.2, y + h * 0.35, z + dz), (x + dx * 1.0 + 0.3, y + h * 0.7, z + dz * 1.2), (x + dx * 1.3, y + h, z + dz)],
                      [r * 0.8, r, r * 0.55, 0.05], segs=5)
    # sea life: weed hanging from the beams, coral on the ruins
    for x, l in ((-19, 6.5), (-12.6, 4.2), (12.8, 5.0), (18.9, 7.5)):
        drape(weed, (x, top + 0.2, -17.0), l, 0.8)
    for x in (-5.8, 5.6):
        drape(weed, (x, top, -16.9), 1.3, 0.6)
    for z in (-10, 3, 11):
        drape(weed, (-23.8, top + 0.4, z), rng.uniform(4, 7), 0.8, math.pi / 2)
    coral_tubes(coral, (22, F + 3.4, 7.6), 4, 2.2, 0.42, 1.0)
    coral_tubes(coral, (-24.6, 0.9, -17.6), 5, 2.6, 0.45, 1.0)
    coral_tubes(coral, (22, F + 7.6, -15.2), 5, 2.4, 0.42, 1.0)
    for x, z in ((-25.4, 6), (25.2, -9), (-13, -18.8)):
        blades(weed, (x, 0.9, z), 4, 3.2, 0.9, 0.6)


@model("SunkenCity", (44, 32, 10), "City gate with a round arch and gold reliefs: sail through along Z.", center=False, clear=(18, 20, 15.5), glow=None)
def city_gate(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Default")
    shade = m.part("Trim", SHADE, "Limestone", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Foil")
    lapis = m.part("Lapis", LAPIS, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    R, CY, K = 9.9, 16.0, 0.58  # flat (basket) arch: half width, springing height, rise / half width: 21.5 high in the middle
    squash = lambda x, y, z: (x, CY + (y - CY) * K, z)
    # towers: battered walls in courses, the right one has lost its top
    for sx in (-1, 1):
        cx = sx * 16.0
        shade.cbox(cx, -1.0, 0, 12.4, 3.0, 10.0, cut=0.5, bevel=0.4)
        h = 24.0 if sx < 0 else 21.0
        y, k = 2.0, 0
        while y < h:
            hh = 3.6 if k % 2 == 0 else 0.7
            hh = min(hh, h - y)
            w, d = (11.4, 8.4) if k % 2 == 0 else (11.8, 8.8)
            (marble if k % 2 == 0 else shade).cbox(cx, y, 0, w, hh, d, cut=0.4, bevel=0.0)
            y += hh
            k += 1
        if sx < 0:
            shade.cbox(cx, 24.0, 0, 12.8, 1.2, 10.0, cut=0.4, bevel=0.3)
            for i in range(4):  # swallow-tail battlements like little waves
                for z in (-4.2, 4.2):
                    box(marble, (cx - 4.8 + i * 3.2, 26.3, z), (2.0, 2.2, 1.3), taper=0.8)
            lathe(marble, (cx, 25.0, 0), [(4.0, 0), (4.0, 1.4)], 12)
            lathe(gold, (cx, 26.4, 0), [(4.3, 0), (4.3, 0.4), (3.9, 0.5), (3.5, 2.2), (2.4, 3.6), (0.9, 4.4), (0.35, 4.6), (0.35, 5.2)], 12)
            gold.ico((cx, 31.9, 0), 0.65, 1)
        else:
            # broken crown: jagged courses stepping down to the outside, big crack
            for x0, w, hh, z in ((11.8, 3.6, 3.4, 0), (15.2, 3.0, 2.0, -1.2), (15.0, 3.0, 2.9, 2.4), (18.4, 2.6, 1.0, 1.5)):
                box(marble, (x0, h + hh / 2 - 0.1, z), (w, hh, 7.0 if z == 0 else 4.0), (0, rng.uniform(-4, 4), rng.uniform(-3, 3)), jitter=0.25)
            crack(lapis, [(19.6, h, -4.22), (18.4, 17.6, -4.22), (19.5, 15.2, -4.22), (17.8, 12.4, -4.22), (18.9, 10.0, -4.22)], (0, 0, -1), 0.7)
    # arch: spandrel wall, gold and marble wedge stones
    pts = [(x, CY + (y - CY) * K) for x, y in arch_pts(0, CY, R + 0.1, 12)]
    low = [(-10.4, CY)] + pts + [(10.4, CY)]
    strip_wall(marble, low, [(x, 24.0) for x, _ in low], -3.6, 3.6)
    voussoirs(shade, 0, CY, R - 0.2, R + 2.1, -4.5, 4.5, 15, only=lambda i: i % 2 == 0, at=squash)
    voussoirs(gold, 0, CY, R - 0.05, R + 1.8, -4.3, 4.3, 15, only=lambda i: i % 2 == 1 and i != 7, at=squash)
    solid(gold, [(x, y, z) for x, y in ((-0.95, 21.3), (-1.5, 24.4), (0.95, 21.3), (1.5, 24.4)) for z in (-4.9, 4.9)], CUBE)
    for sx in (-1, 1):
        shade.cbox(sx * 10.3, CY - 1.0, 0, 1.6, 1.1, 9.2, cut=0.1, bevel=0.15)
    # attic: lapis frieze with a gold wave band, cornice broken on the right
    box(lapis, (-0.4, 25.2, 0), (20.0, 2.4, 6.6))
    for z in (-1, 1):
        for k in range(7):
            x = -8.2 + k * 2.6
            extrude(gold, WAVE, 0, 0.35, lambda u, v, w, x=x, z=z: (x + u, 25.2 + v, z * (3.2 + w)))
    for k in range(6):
        if k != 4:
            box(shade, (-9.0 + k * 3.55, 27.0, 0), (3.45, 1.2, 8.2), (0, 0, rng.uniform(-1.5, 1.5) * (k > 3)))
    # crest over the arch: a scallop shell with gold ribs and a pearl
    scallop(marble, gold, (0, 27.4, -1.2), 4.4, 1.6)
    gold.ico((0, 28.2, -3.0), 1.05, 2)
    # gold sea horses on the towers
    for sx in (-1, 1):
        cx = sx * 15.6
        box(lapis, (cx, 9.8, -4.2), (6.0, 12.4, 0.9))
        box(gold, (cx, 3.4, -4.35), (6.6, 0.6, 0.9))
        box(gold, (cx, 16.2, -4.35), (6.6, 0.6, 0.9))
        f = -sx  # they face the arch
        body = [(0.9, 13.9), (-0.1, 13.6), (-0.9, 12.2), (-0.6, 10.6), (0.3, 9.2), (0.2, 7.6), (-0.7, 6.4), (-0.4, 5.2), (0.6, 5.0), (0.9, 5.9), (0.3, 6.3)]
        gold.tube([(cx + f * u, v, -4.5) for u, v in body], [0.85, 0.95, 0.8, 1.15, 1.1, 0.75, 0.55, 0.42, 0.34, 0.26, 0.2], segs=6)
        # head, fin, crown, eye
        pipe(gold, (cx + f * 0.9, 13.8, -4.5), (cx + f * 2.5, 13.0, -4.5), 0.55, 0.32)
        fin = [(-0.5, 12.0), (-2.4, 12.4), (-1.9, 11.3), (-2.6, 10.6), (-1.6, 10.0), (-1.9, 9.0), (-0.4, 9.2)]
        extrude(gold, fin, -4.5, -4.95, lambda u, v, w: (cx + f * u, v, w))
        for q, (u, v) in enumerate(((-0.3, 14.4), (-0.9, 13.8), (0.3, 14.7))):
            pipe(gold, (cx + f * u, v - 0.3, -4.5), (cx + f * (u * 1.7 - 0.1), v + 0.9, -4.5), 0.28, 0.04, n=5)
        lapis.ico((cx + f * 0.75, 14.05, -5.3), 0.24, 1)
    for x, l in ((-9.9, 6.0), (-5.0, 0.9), (6.2, 0.7), (10.0, 5.0)):
        drape(weed, (x, 22.4 - abs(x) * 0.3, -4.7), l + 0.6, 0.8)
    for x, y, l in ((-20.6, 23.8, 6.0), (20.4, 20.0, 5.5)):
        drape(weed, (x, y, -4.9), l, 0.9)
    coral_tubes(coral, (19.6, 21.2, -1.0), 6, 2.8, 0.5, 1.3)
    coral_tubes(coral, (-21.4, 2.0, -3.6), 5, 2.6, 0.45, 1.0)
    coral_tubes(coral, (10.9, 2.0, -4.2), 4, 1.8, 0.4, 0.8)
    for x, z in ((20.2, -4.9), (-10.8, -4.6), (14.5, -4.9)):
        blades(weed, (x, 0, z), 5, 3.4, 0.45, 0.6)
    for c, s in (((22.4, 0.5, -4.6), 2.1), ((23.0, 0.2, 2.5), 1.7), ((18.2, 0.2, -4.9), 1.2)):
        box(marble, c, (s * 1.3, s, s), (rng.uniform(-20, 20), rng.uniform(0, 90), rng.uniform(-20, 20)), jitter=0.2)


@model("SunkenCity", (16, 40, 16), "Bearded sea king with a gold trident, his left arm broken off and lying beside him.")
def sea_king_statue(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Default")
    shade = m.part("Trim", SHADE, "Limestone", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Foil")
    dark = m.part("Dark", LAPIS_D, "SmoothPlastic")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    # plinth with a gold wave band
    shade.cbox(0, -1.0, 0, 13.0, 2.4, 12.0, cut=0.8, bevel=0.4)
    marble.cbox(0, 1.4, 0, 11.4, 4.0, 10.4, cut=0.7, bevel=0.0)
    shade.cbox(0, 5.4, 0, 12.2, 1.2, 11.2, cut=0.7, bevel=0.3)
    for k in range(4):
        wave = [(u, v * 1.1) for u, v in WAVE]
        for at in ((lambda u, v, w, k=k: (-3.9 + k * 2.6 + u, 3.4 + v, -5.15 - w)), (lambda u, v, w, k=k: (-5.65 - w, 3.4 + v, 3.6 - k * 2.4 - u)),
                   (lambda u, v, w, k=k: (5.65 + w, 3.4 + v, -3.6 + k * 2.4 + u))):
            extrude(gold, wave, 0, 0.3, at)
    # he rises out of a ring of curling stone waves
    for k in range(9):
        a = TAU * k / 9 - math.pi / 2
        big = k % 2 == 0
        c, s = Vector((math.cos(a), 0, math.sin(a) * 0.95)), Vector((-math.sin(a), 0, math.cos(a)))
        f = 1.75 if big else 1.25
        extrude(shade, WAVE, -0.55, 0.55, lambda u, v, w, c=c, s=s, f=f: tuple(c * (4.35 + w - 0.35 * v) + s * u * f * 1.25 + Vector((0, 6.5 + f * 1.0 + v * f, 0))))
    # robe: deep folds flaring to the hem
    def robe(y, rx, rz, cx, cz, deep, tw):
        out = []
        n = 22
        for k in range(n):
            a = TAU * k / n + tw
            f = 1 + deep * (1 if k % 2 else -1) * (0.6 + 0.4 * math.sin(a * 2))
            out.append((cx + math.cos(a) * rx * f, y, cz + math.sin(a) * rz * f))
        return out
    loft(marble, [robe(6.4, 4.5, 3.9, 0, 0.2, 0.10, 0), robe(10.5, 3.75, 3.1, -0.1, 0.1, 0.11, 0.05), robe(15.5, 3.1, 2.5, -0.2, 0.0, 0.09, 0.12),
                  robe(19.5, 2.95, 2.2, -0.1, 0.0, 0.05, 0.2), robe(21.4, 2.5, 1.85, 0, 0, 0.02, 0.26)], False, True)
    # cloak falling from the shoulders to the plinth, wide enough to frame him
    def cloak(u, v):
        t = u * 2 - 1
        wide = lerp(3.5, 6.2, v ** 1.3)
        z = lerp(1.0, 3.2, v ** 0.8) + 1.0 * (1 - t * t) + 0.45 * math.sin(u * 19 + v * 2) * (0.3 + v)
        return (t * wide + 0.4 * v, lerp(29.6, 6.7 + 0.6 * math.sin(u * 9), v) - 0.8 * t * t * (1 - v), z)
    sheet(shade, cloak, 12, 4)
    # knee pressing through the cloth and a sash falling from the belt
    marble.tube([(1.2, 20.0, -1.4), (1.5, 16.0, -2.1), (1.7, 13.6, -2.7), (1.6, 11.0, -2.5), (1.5, 8.0, -2.3)], [0.9, 1.35, 1.5, 1.15, 0.9], segs=7)
    shade.tube([(2.5, 20.9, -1.2), (0.6, 19.4, -2.7), (-1.6, 18.2, -2.6), (-2.9, 17.6, -1.2)], [0.45, 0.8, 0.85, 0.5], segs=5)
    shade.tube([(-1.9, 18.4, -2.4), (-2.2, 15.5, -3.0), (-1.9, 12.6, -3.2), (-2.4, 10.2, -3.5)], [0.6, 0.8, 0.7, 1.0], segs=5)
    # belt with a shell buckle
    gold.tube([(math.cos(TAU * k / 14) * 2.75, 21.1 + 0.1 * math.sin(TAU * k / 7), math.sin(TAU * k / 14) * 2.1) for k in range(14)], 0.42, segs=5, loop=True, up=(0, 1, 0))
    fan = [(math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r) for a, r in ((-90, 0.5), (0, 1.1), (30, 0.95), (55, 1.25), (90, 1.05), (125, 1.25), (150, 0.95), (180, 1.1))]
    extrude(gold, fan, 0, 0.4, lambda u, v, w: (u - 0.2, 21.0 + v, -2.45 - w))
    # chest and shoulders
    def torso(y, rx, rz, cz=0.0, n=14):
        return [(math.copysign(abs(math.cos(TAU * k / n)) ** 0.8, math.cos(TAU * k / n)) * rx, y, cz + math.copysign(abs(math.sin(TAU * k / n)) ** 0.85, math.sin(TAU * k / n)) * rz) for k in range(n)]
    lm.loft(marble, [torso(20.8, 2.45, 1.85), torso(23.0, 2.7, 1.95, -0.1), torso(25.6, 3.6, 2.35, -0.15), torso(27.6, 4.1, 2.4), torso(29.2, 3.7, 1.9, 0.1), torso(30.2, 1.8, 1.4, 0), torso(31.6, 1.35, 1.3, -0.1)])
    for sx in (-1, 1):  # chest and stomach muscles
        marble.ico((sx * 1.7, 26.9, -1.75), 1.75, 2, scale=(1.1, 0.72, 0.5))
    # head
    HY = 33.6
    marble.ico((0, HY, -0.35), 2.15, 2, scale=(0.92, 1.14, 1.02))
    marble.tube([(0, HY + 0.7, -2.25), (0, HY - 0.05, -2.75), (0, HY - 0.55, -2.7)], [0.32, 0.45, 0.5], segs=5)  # nose
    for sx in (-1, 1):
        dark.ico((sx * 0.82, HY + 0.25, -2.1), 0.5, 1, scale=(1.15, 0.72, 0.6))
        marble.ico((sx * 0.8, HY + 0.2, -2.38), 0.25, 1)
        marble.tube([(sx * 0.2, HY + 0.85, -2.45), (sx * 1.0, HY + 1.05, -2.35), (sx * 1.7, HY + 0.6, -1.75)], [0.34, 0.42, 0.2], segs=5)  # brow
        # moustache
        marble.tube([(sx * 0.15, HY - 0.85, -2.65), (sx * 0.95, HY - 1.05, -2.6), (sx * 1.65, HY - 1.7, -2.2), (sx * 2.0, HY - 1.6, -2.1)], [0.42, 0.48, 0.32, 0.08], segs=5)
    dark.ico((0, HY - 1.35, -2.25), 0.45, 1, scale=(1.3, 0.5, 0.5))
    # beard: long wavy locks down to the chest
    for k, (x, l, z) in enumerate(((0, 6.4, -2.5), (-0.95, 5.8, -2.4), (0.95, 5.9, -2.4), (-1.75, 4.7, -1.8), (1.75, 4.8, -1.8), (-0.45, 5.0, -2.9), (0.5, 4.6, -2.95))):
        s = 1 if k % 2 else -1
        y = HY - 1.3
        (marble if k not in (5, 6) else shade).tube([(x * 0.8, y, z + 0.4), (x * 1.15 + 0.12 * s, y - l * 0.3, z - 0.35), (x * 1.05 - 0.22 * s, y - l * 0.62, z - 0.25), (x * 0.7 + 0.25 * s, y - l * 0.86, z - 0.3), (x * 0.55 - 0.1 * s, y - l, z - 0.55)],
                    [0.7, 0.85, 0.7, 0.42, 0.08], segs=5)
    # hair streaming back over the shoulders
    for k in range(9):
        a = math.radians(-20 + 220 * k / 8)
        c, s = math.cos(a), math.sin(a)
        w = 0.35 * (1 if k % 2 else -1)
        marble.tube([(c * 1.7, HY + 1.3, s * 1.8 - 0.3), (c * 2.35, HY - 0.6, s * 2.2 + w * 0.5), (c * 2.5 + w, HY - 2.8, s * 2.5 + 0.2), (c * 3.0 - w, HY - 4.8, s * 2.6 + 0.5)], [0.75, 0.95, 0.75, 0.1], segs=5)
    # crown of tridents
    lathe(gold, (0, HY + 1.35, -0.25), [(2.05, 0), (2.2, 0.9), (2.0, 0.9)], 12)
    for k in range(7):
        a = -math.pi / 2 + TAU * k / 7
        c, s = math.cos(a), math.sin(a)
        h = 2.7 if k == 0 else 2.0
        pipe(gold, (c * 2.05, HY + 1.9, -0.25 + s * 2.05), (c * 2.45, HY + 2.1 + h, -0.25 + s * 2.45), 0.75, 0.05, n=4)
    dark.ico((0, HY + 1.95, -2.5), 0.42, 1)
    # right arm holding the trident up
    marble.tube([(3.4, 28.6, 0), (4.9, 28.1, -0.2), (6.1, 25.9, -1.0), (6.4, 25.3, -1.4), (6.1, 26.6, -2.7), (5.9, 27.7, -3.6)], [1.25, 1.4, 1.05, 0.95, 0.85, 0.65], segs=8)
    marble.ico((5.9, 28.2, -3.9), 0.95, 1, scale=(1, 1.05, 1))
    TX, TZ = 6.0, -4.5
    for k in range(4):
        pipe(marble, (TX - 0.95, 27.5 + k * 0.48, TZ + 0.3), (TX + 0.7, 27.4 + k * 0.48, TZ - 0.55), 0.26, 0.24, n=5)
    pipe(gold, (TX, 6.4, TZ), (TX, 35.6, TZ), 0.36, 0.36, n=8)
    for y in (11, 18, 25):
        pipe(gold, (TX, y, TZ), (TX, y + 0.6, TZ), 0.6, 0.6, n=8)
    gold.ico((TX, 34.4, TZ), 0.8, 1)
    beam(gold, (TX - 2.0, 35.5, TZ), (TX + 2.0, 35.5, TZ), 0.6, 0.7)
    for dx, h in ((-1.95, 38.7), (0, 40.2), (1.95, 38.7)):
        pipe(gold, (TX + dx, 35.3, TZ), (TX + dx * 1.12, h - 1.4, TZ), 0.32, 0.3, n=6)
        extrude(gold, [(0, 1.5), (0.62, -0.1), (0.22, 0.1), (-0.22, 0.1), (-0.62, -0.1)], -0.22, 0.22, lambda u, v, w, dx=dx, h=h: (TX + dx * 1.12 + u, h - 1.5 + v, TZ + w))
    # broken left arm: the stump up here ...
    n = 9
    d = Vector((-0.62, -0.78, -0.05)).normalized()
    e1 = Vector((0.78, -0.62, 0)).normalized()
    e2 = Vector((0, 0, 1))
    circle = lambda c, r, rag=0.0: [tuple(Vector(c) + (e1 * math.cos(TAU * k / n) + e2 * math.sin(TAU * k / n)) * r + d * rng.uniform(-rag, rag)) for k in range(n)]
    loft(marble, [circle((-3.7, 28.6, 0), 1.35), circle((-4.9, 27.0, -0.1), 1.4), circle((-5.9, 25.6, -0.15), 1.2, 0.35)], False, True)
    dark.cyl(tuple(Vector((-5.8, 25.7, -0.15))), tuple(Vector((-5.8, 25.7, -0.15)) + d * 0.55), 0.8, 0.65, segs=7)
    # ... with a shell pauldron, and the arm itself on the sea floor
    for sx, x in ((-1, -3.9), (1, 4.3)):
        gold.ico((x, 29.0, 0), 1.75, 2, scale=(1.0, 0.62, 1.12))
        for k in range(5):
            a = math.radians(-70 + 35 * k)
            pipe(gold, (x, 29.9, 0), (x + sx * math.cos(a) * 1.9, 28.35, math.sin(a) * 2.1), 0.3, 0.42, n=4)
    marble.tube([(-7.6, 0.5, 3.4), (-7.7, 0.75, 0.6), (-7.2, 0.95, -1.5), (-6.7, 0.9, -4.2)], [0.95, 1.15, 0.95, 0.65], segs=8)
    marble.ico((-6.5, 0.95, -5.0), 0.9, 1, scale=(1.05, 0.7, 1.1))
    for k in range(5):
        a = math.radians(-128 + k * 24 if k < 4 else -20)
        q = Vector((-6.5, 0.95, -5.1))
        d = Vector((math.cos(a), 0, math.sin(a)))
        marble.tube([q + d * 0.6, q + d * 1.4 + Vector((0, 0.35, 0)), q + d * 2.0 + Vector((0, 0.15, 0))], [0.32, 0.28, 0.2], segs=5)
    gold.tube([(-7.5 + 1.13 * math.cos(TAU * k / 10), 0.85 + 1.13 * math.sin(TAU * k / 10), -0.4) for k in range(10)], 0.26, segs=4, loop=True)
    # age: cracks, coral on the shoulder and plinth, weed over the crown
    crack(dark, [(2.6, 29.6, -2.0), (2.2, 28.2, -2.5), (2.9, 27.2, -2.75), (2.3, 25.7, -2.75), (2.7, 24.4, -2.4)], (0.15, 0, -1), 0.42, 0.1)
    crack(dark, [(3.4, 5.4, -5.22), (2.5, 3.9, -5.55), (3.3, 2.9, -5.55), (2.7, 1.5, -5.22)], (0, 0, -1), 0.5, 0.06)
    coral_tubes(coral, (-4.9, 6.6, -4.4), 5, 2.2, 0.42, 1.0)
    coral_tubes(coral, (4.0, 30.0, 0.7), 4, 1.7, 0.34, 0.7)
    coral_tubes(coral, (5.4, 1.3, -5.6), 5, 1.7, 0.38, 0.8)
    drape(weed, (-1.9, HY + 2.0, -1.4), 3.6, 0.55)
    drape(weed, (4.7, 28.0, -1.6), 4.4, 0.6)
    drape(weed, (-2.6, 21.0, -2.0), 5.0, 0.6)
    for x, z in ((-5.9, -5.8), (6.3, 3.0), (6.8, -4.0)):
        blades(weed, (x, 0, z), 5, 3.0, 0.8, 0.5)


@model("SunkenCity", (50, 24, 8), "Aqueduct with two big arches (each about 16 wide, 14.5 high) and a broken right end.", center=False)
def aqueduct(m):
    stone = m.part("Stone", (238, 228, 204), "Limestone", collide=True, fidelity="Default")
    trim = m.part("Trim", (196, 178, 148), "Limestone")
    gold = m.part("Gold", GOLD, "Foil")
    lapis = m.part("Lapis", LAPIS, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    R, CY = 8.3, 6.8
    piers = (-21.0, 0.0, 21.0)
    arches = (-10.5, 10.5)
    for i, x in enumerate(piers):
        trim.cbox(x, -1.0, 0, 6.0, 2.6, 8.0, cut=0.4, bevel=0.3)
        stone.cbox(x, 1.6, 0, 4.8, CY - 2.2, 6.4, cut=0.25, bevel=0.0)
        trim.cbox(x, CY - 0.7, 0, 5.6, 0.9, 7.2, cut=0.2, bevel=0.15)
        if i < 2:  # buttress
            for z in (-1, 1):
                box(stone, (x, CY + 3.0, z * 3.4), (2.6, 7.0, 0.9), taper=0.75)
    # wall over the arches up to the first cornice
    low = [(-23.4, CY)] + arch_pts(-10.5, CY, R, 10) + arch_pts(10.5, CY, R, 10) + [(23.4, CY)]
    top = [(x, 16.4 if x < 20 else 14.8 if x < 23 else 13.6) for x, _ in low]
    strip_wall(stone, low, top, -2.8, 2.8)
    for cx in arches:
        voussoirs(trim, cx, CY, R - 0.15, R + 1.5, -3.35, 3.35, 13, gap=0.05)
        for z in (-1, 1):
            box(gold, (cx, CY + R + 0.75, z * 3.4), (1.6, 2.4, 0.9), taper=1.25)
    for z in (-1, 1):  # gold star medallion on the middle pier
        extrude(gold, outline_star(1.75, 0.75), 0, 0.4, lambda u, v, w, z=z: (u, 12.0 + v, z * (3.8 + w)))
    x0 = -23.8
    for k in range(9):  # cornice in blocks, last ones missing or slipping
        if k < 8:
            box(trim, (x0 + 2.7 + k * 5.35, 16.8, 0), (5.25, 0.8, 7.0), (0, 0, -5 if k == 7 else 0))
            if k < 7:  # lapis frieze with gold waves under it
                box(lapis, (x0 + 2.7 + k * 5.35, 15.5, 0), (5.2, 1.7, 6.0))
                for q in (-1.3, 1.3):
                    extrude(gold, [(u, v * 0.7) for u, v in WAVE], 0, 0.3, lambda u, v, w: (x0 + 2.7 + k * 5.35 + q + u, 15.45 + v, -3.0 - w))
    # upper row of small arches carrying the channel; it crumbles towards the right
    for k in range(9):
        x = -22.0 + k * 4.3
        h = (4.4, 4.4, 4.4, 4.4, 4.4, 4.4, 3.0, 1.4, 0)[k]
        if h:
            box(stone, (x, 17.2 + h / 2, 0), (1.5, h, 4.6), jitter=0.0 if h > 4 else 0.25)
        if k < 5:
            cx = x + 2.15
            low = arch_pts(cx, 20.0, 1.42, 6)
            low = [(x, 20.0)] + low + [(x + 4.3, 20.0)]
            strip_wall(stone, low, [(q, 22.2) for q, _ in low], -2.2, 2.2)
    box(stone, (0.6, 21.0, 0), (2.6, 2.0, 4.2), (0, 0, -7), jitter=0.3)
    # the channel on top, snapped off in the middle
    L0, L1 = -23.6, 1.6
    for z in (-1, 1):
        beam(trim, (L0, 23.1, z * 2.2), (L1 + (0.9 if z > 0 else -0.6), 23.1, z * 2.2), 1.0, 1.9)
    box(stone, ((L0 + L1) / 2, 22.6, 0), (L1 - L0 - 0.8, 0.9, 3.6))
    # fallen blocks under the broken end, weed and coral
    for c, s in (((23.6, 0.6, -2.6), 2.1), ((16.6, 0.3, -2.6), 1.6), ((24.4, 0.3, 1.2), 1.7), ((14.2, 0.2, 2.4), 1.3)):
        box(stone, c, (s * 1.4, s, s * 1.1), (rng.uniform(-20, 20), rng.uniform(0, 90), rng.uniform(-20, 20)), jitter=0.25)
    for x, y, l in ((-19, 16.4, 5.0), (-14.5, 16.4, 2.6), (-3.0, 16.4, 5.6), (2.5, 16.4, 6.4), (8.0, 16.2, 2.2), (17.8, 16.2, 6.0), (-8, 24.0, 4.4), (-20.5, 24.0, 5.2)):
        drape(weed, (x, y, -3.6 if y < 20 else -2.9), l, 0.9)
    coral_tubes(coral, (19.0, 17.0, -0.6), 6, 2.8, 0.5, 1.3)
    coral_tubes(coral, (-22.9, 1.4, -3.0), 5, 2.4, 0.42, 0.9)
    coral_tubes(coral, (1.9, 1.4, -3.1), 5, 2.0, 0.4, 0.8)
    for x in (-17.4, 3.9, 17.2):
        blades(weed, (x, 0, -2.8), 5, 3.6, 0.8, 0.6)


@model("SunkenCity", (22, 17, 22), "Fallen palace dome, tilted and half buried, with a few plates missing.")
def gold_dome(m):
    gold = m.part("Gold", GOLD, "Foil", collide=True, fidelity="Default")
    deep = m.part("GoldRibs", GOLD_D, "Foil")
    dark = m.part("Dark", LAPIS_D, "SmoothPlastic")
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Default")
    sand = m.part("Sand", (214, 202, 176), "Sand")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    N, R = 16, 9.4
    prof = [(1.0, 0.0), (1.035, 0.16), (0.99, 0.38), (0.86, 0.62), (0.63, 0.84), (0.34, 0.99), (0.1, 1.06)]  # slightly onion-shaped
    holes = {(12, 1), (12, 2), (13, 2), (11, 1), (13, 1), (12, 3), (4, 2), (5, 2), (8, 3)}

    def P(k, t, off=0.0):
        a = TAU * k / N
        r, y = t
        return (math.cos(a) * (r * R + off), y * R * 1.02 + off * 0.4, math.sin(a) * (r * R + off))
    with moved(m, xform((0, 0, 0), (-17, 0, -20), (1.0, 4.4, 0.6))):
        lathe(dark, (0, 0, 0), [(R * 0.97, 0.0), (R * 0.99, 1.6), (R * 0.95, 3.6), (R * 0.82, 6.0), (R * 0.6, 8.1), (R * 0.3, 9.6)], N)
        for k in range(N):
            for j in range(len(prof) - 1):
                if (k, j) in holes:
                    continue
                q = [Vector(P(k + 0.04, prof[j])), Vector(P(k + 0.96, prof[j])), Vector(P(k + 0.96, prof[j + 1])), Vector(P(k + 0.04, prof[j + 1]))]
                c = sum(q, Vector()) / 4
                q = [c + (p - c) * 0.97 for p in q]
                gold.f([gold.vv(p) for p in reversed(q)])  # plates with a dark seam between them
        for k in range(0, N, 2):  # ribs
            deep.tube([P(k, t, 0.18) for t in prof], [0.42, 0.42, 0.4, 0.36, 0.32, 0.26, 0.2], segs=4, caps=False)
        # bent plates hanging at the hole
        for k, y, tilt in ((11.4, 2.6, 34), (13.7, 2.0, -28)):
            c = Vector(P(k, (1.1, y / R)))
            box(gold, c, (0.2, 2.6, 2.8), (0, -math.degrees(TAU * k / N), tilt))
        # drum with a lapis band and gold studs, little arcade, finial
        lathe(marble, (0, 0, 0), [(R * 1.1, -0.5), (R * 1.14, 0.0), (R * 1.14, 0.35), (R * 1.04, 0.5)], N)
        lathe(dark, (0, 0, 0), [(R * 0.98, -4.0), (R * 0.98, -0.4)], N)
        for k in range(N):
            a = TAU * (k + 0.5) / N
            c, s = math.cos(a) * R * 1.05, math.sin(a) * R * 1.05
            marble.cyl((c, -4.0, s), (c, -0.4, s), 0.6, 0.55, segs=5, caps=False)
            box(deep, (math.cos(a) * R * 1.14, 0.1, math.sin(a) * R * 1.14), (0.5, 0.6, 0.6), (0, -math.degrees(a), 0))
        lathe(marble, (0, 0, 0), [(R * 1.12, -5.4), (R * 1.12, -4.0)], N)
        lathe(deep, (0, R * 1.05, 0), [(1.5, 0), (1.7, 0.4), (0.7, 0.9), (0.5, 1.5)], 8)
        gold.ico((0, R * 1.05 + 2.2, 0), 1.0, 1)
        extrude(gold, outline_trident(1.25, -0.8), -0.2, 0.2, lambda u, v, w: (u, R * 1.05 + 3.9 + v, w))
    # sand banked up round it
    for k in range(5):
        a = TAU * k / 5 + 0.1
        rock(sand, (math.cos(a) * 6.8, -0.6, math.sin(a) * 6.8), rng.uniform(3.8, 4.4), (1.25, 0.42, 1.0), 0.08, 2, floor=-3.0)
    for c, s in (((-9.6, 0.8, -4.6), 1.9), ((9.6, 0.5, -5.4), 1.4)):
        box(marble, c, (s * 1.5, s, s), (rng.uniform(-20, 20), rng.uniform(0, 90), rng.uniform(-20, 20)), jitter=0.2)
    coral_tubes(coral, (7.2, 1.0, -7.4), 6, 2.8, 0.5, 1.2)
    coral_tubes(coral, (-7.6, 1.0, -6.6), 5, 2.0, 0.42, 1.0)
    for x, z in ((-3.4, -9.4), (9.6, 1.0), (3.2, -9.6)):
        blades(weed, (x, 0.2, z), 5, 3.2, 0.9, 0.55)


@model("SunkenCity", (5, 22, 5), "Standing marble column with a gold leaf capital and a kelp ribbon.")
def column_(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Box")
    trim = m.part("Trim", SHADE, "Limestone")
    gold = m.part("Gold", GOLD, "Foil")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    trim.cbox(0, -1.0, 0, 5.0, 1.9, 5.0, cut=0.2, bevel=0.2)
    lathe(trim, (0, 0.9, 0), [(2.2, 0), (2.4, 0.35), (2.2, 0.75), (1.85, 0.95), (1.85, 1.1), (2.05, 1.35), (1.9, 1.6)], 16)
    lm.loft(marble, [ring((0, y, 0), r, 20, star=0.87) for y, r in ((2.4, 1.75), (7.5, 1.74), (13, 1.62), (18.0, 1.45))])
    lathe(gold, (0, 9.6, 0), [(1.72, 0), (1.92, 0.15), (1.92, 0.75), (1.7, 0.9)], 16)
    lathe(gold, (0, 17.7, 0), [(1.45, 0), (1.7, 0.2), (1.7, 0.45), (1.45, 0.6)], 14)
    lathe(marble, (0, 18.2, 0), [(1.35, 0), (1.45, 1.2), (2.0, 2.3), (2.1, 2.5)], 12)
    for row, (n, y, h, o) in enumerate(((8, 18.3, 1.5, 0.75), (8, 18.9, 2.0, 1.0))):  # curling gold leaves
        for k in range(n):
            a = TAU * (k + 0.5 * row) / n
            d, s = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
            p = [d * 1.5 + Vector((0, y, 0)), d * 1.75 + Vector((0, y + h * 0.6, 0)), d * (1.6 + o) + Vector((0, y + h, 0)), d * (1.9 + o) + Vector((0, y + h * 0.72, 0))]
            w = (0.42, 0.55, 0.42, 0.05)
            for i in range(3):
                gold.dquad(p[i] - s * w[i], p[i] + s * w[i], p[i + 1] + s * w[i + 1], p[i + 1] - s * w[i + 1])
    trim.cbox(0, 20.7, 0, 5.0, 1.2, 5.0, cut=0.25, bevel=0.25)
    for sx in (-1, 1):
        for sz in (-1, 1):
            gold.ico((sx * 1.95, 20.4, sz * 1.95), 0.55, 1)
    # kelp ribbon winding up the shaft
    pts = []
    for i in range(16):
        t = i / 15
        a = -1.2 + t * TAU * 1.4
        pts.append(Vector((math.cos(a) * 2.0, 2.4 + t * 11.5, math.sin(a) * 2.0)))
    for i in range(15):
        up = Vector((0, 0.42 * (1 - 0.6 * i / 15), 0))
        weed.dquad(pts[i] - up, pts[i + 1] - up, pts[i + 1] + up, pts[i] + up)
    for i in (3, 6, 9, 12):
        d = Vector((pts[i].x, 0, pts[i].z)).normalized()
        weed.dtri(pts[i], pts[i] + d * 0.9 + Vector((0, 1.3, 0)), pts[i] + Vector((0, 0.6, 0)))
    coral_tubes(coral, (1.7, 0.9, -1.8), 5, 1.7, 0.32, 0.7)


@model("SunkenCity", (6, 12, 6), "Snapped marble column with coral growing out of the break.")
def broken_column(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Box")
    trim = m.part("Trim", SHADE, "Limestone")
    gold = m.part("Gold", GOLD, "Foil")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    trim.cbox(0.3, -1.0, 0.2, 4.8, 1.9, 4.8, cut=0.2, bevel=0.2)
    lathe(trim, (0.3, 0.9, 0.2), [(2.2, 0), (2.35, 0.4), (1.85, 0.9), (1.95, 1.3)], 14)
    n = 20
    top = [(0.3 + math.cos(TAU * k / n) * 1.68 * (0.87 if k % 2 else 1), 9.3 + 1.1 * math.sin(TAU * k / n + 0.6) + rng.uniform(-0.6, 0.6), 0.2 + math.sin(TAU * k / n) * 1.68 * (0.87 if k % 2 else 1)) for k in range(n)]
    lm.loft(marble, [ring((0.3, 2.1, 0.2), 1.75, n, star=0.87), ring((0.3, 5.0, 0.2), 1.75, n, star=0.87), top])
    lathe(gold, (0.3, 4.6, 0.2), [(1.72, 0), (1.95, 0.15), (1.95, 0.7), (1.7, 0.85)], 14)
    for x, z, d, l in ((0.2, 0.0, (0.1, 1, -0.2), 1.7), (0.9, 0.5, (0.6, 1, 0.1), 1.4), (-0.5, 0.3, (-0.7, 1, -0.1), 1.5)):
        twig(coral, (x, 9.0, z), d, l, 0.36, 1, n=5)
    # the chip that broke off
    box(marble, (-2.0, 0.35, -2.1), (1.7, 1.5, 1.4), (20, 30, 12), jitter=0.25)
    drape(weed, (0.8, 8.9, -1.75), 3.4, 0.5)
    blades(weed, (2.1, 0, -2.4), 5, 2.6, 0.45, 0.4)


@model("SunkenCity", (22, 5, 5), "Marble column lying on the sea floor in three pieces (along X).")
def fallen_column(m):
    marble = m.part("Marble", MARBLE, "Marble", collide=True, fidelity="Default")
    trim = m.part("Trim", SHADE, "Limestone")
    gold = m.part("Gold", GOLD, "Foil")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    n = 18

    def drum(a, b, r0, r1, rag0=0.0, rag1=0.0):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector((0, 1, 0))).normalized()
        u = s.cross(d)
        rings = []
        for c, r, rag in ((a, r0, rag0), (b, r1, rag1)):
            rings.append([tuple(c + (u * math.cos(TAU * k / n) + s * math.sin(TAU * k / n)) * r * (0.87 if k % 2 else 1) + d * (rng.uniform(-1, 1) * rag)) for k in range(n)])
        lm.loft(marble, rings)
        return a, b, d
    drum((-8.6, 1.5, 0.3), (-2.4, 1.45, -0.3), 1.85, 1.8, 0, 0.5)
    drum((-1.5, 1.2, -0.7), (3.6, 1.35, 0.4), 1.78, 1.72, 0.5, 0.45)
    drum((4.4, 1.3, 0.2), (8.0, 1.5, -0.4), 1.7, 1.62, 0.45, 0)
    # base at the left end, capital at the right end
    with moved(m, xform((-9.4, 1.5, 0.35), (0, 5, 4))):
        pipe(trim, (-9.6, 1.5, 0.35), (-8.6, 1.5, 0.35), 2.35, 2.0, n=14)
        box(trim, (-10.2, 1.5, 0.35), (1.3, 4.6, 4.6))
    with moved(m, xform((8.0, 1.5, -0.2), (7, 6, 3))):
        pipe(gold, (7.7, 1.5, -0.4), (8.2, 1.5, -0.4), 1.9, 1.9, n=14)
        pipe(marble, (8.0, 1.5, -0.4), (9.9, 1.5, -0.4), 1.5, 2.2, n=12)
        for k in range(8):
            a = TAU * (k + 0.5) / 8
            d, s = Vector((0, math.sin(a), math.cos(a))), Vector((0, math.cos(a), -math.sin(a)))
            p = [Vector((8.2, 1.5, -0.4)) + d * 1.65, Vector((9.2, 1.5, -0.4)) + d * 1.9, Vector((9.8, 1.5, -0.4)) + d * 2.55]
            for i, (w0, w1) in enumerate(((0.45, 0.6), (0.6, 0.1))):
                gold.dquad(p[i] - s * w0, p[i] + s * w0, p[i + 1] + s * w1, p[i + 1] - s * w1)
        box(trim, (10.4, 1.5, -0.2), (1.1, 4.5, 4.5))
    pipe(gold, (-6.3, 1.47, 0.08), (-5.5, 1.47, 0.0), 2.0, 2.0, n=14)
    for x, z in ((-2.0, -0.6), (4.0, 0.3)):
        for k in range(3):
            box(marble, (x + rng.uniform(-0.8, 0.8), 0.1, z - 1.9 - k * 0.45), (0.9, 0.7, 0.7), (rng.uniform(0, 60), rng.uniform(0, 90), 0), jitter=0.12)
    twig(coral, (1.2, 2.8, 0.0), (0.1, 1, -0.1), 1.5, 0.32, 1, n=5, fork=3)
    coral_tubes(coral, (-4.2, 3.0, 0.0), 5, 1.4, 0.3, 0.6)
    for x, z in ((-1.8, 1.4), (4.1, -1.5), (6.6, -1.9), (-7.4, -1.7)):
        blades(weed, (x, 0, z), 5, 2.4, 0.5, 0.4)


@model("SunkenCity", (5, 19, 5), "Lapis obelisk with glowing sea runes on all four sides.", glow=(255, 180, 60))
def rune_obelisk(m):
    lapis = m.part("Lapis", LAPIS_D, "Slate", collide=True, fidelity="Box")
    marble = m.part("Marble", MARBLE, "Marble")
    gold = m.part("Gold", GOLD, "Foil")
    glow = m.part("GlowRunes", GLOW_GOLD, "Neon")
    coral = m.part("Coral", CORAL, "SmoothPlastic")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    marble.cbox(0, -1.0, 0, 5.2, 1.8, 5.2, cut=0.3, bevel=0.25)
    marble.cbox(0, 0.8, 0, 4.3, 0.9, 4.3, cut=0.25, bevel=0.25)
    gold.cbox(0, 1.7, 0, 3.7, 0.5, 3.7, cut=0.2, bevel=0.12)
    y0, y1, w0, w1 = 2.2, 16.0, 1.6, 1.05
    lapis.cbox(0, y0, 0, w0 * 2, 0.2, w0 * 2, cut=0.1, bevel=0)
    solid(lapis, [(i * w, y, k * w) for i in (-1, 1) for y, w in ((y0, w0), (y1, w1)) for k in (-1, 1)], CUBE)
    gold.cbox(0, 16.0, 0, 2.5, 0.45, 2.5, cut=0.12, bevel=0.1)
    solid(gold, [(i * w, y, k * w) for i in (-1, 1) for y, w in ((16.45, 1.08), (19.1, 0.03)) for k in (-1, 1)], CUBE)
    # runes: our own signs built from strokes (wave, trident, eye, fish, spiral, star)
    signs = [
        [((-0.6, 0.1), (-0.25, 0.45)), ((-0.25, 0.45), (0.1, 0.1)), ((0.1, 0.1), (0.55, 0.5)), ((-0.6, -0.4), (0.6, -0.4))],
        [((0, -0.6), (0, 0.6)), ((-0.5, 0.55), (-0.5, 0.05)), ((0.5, 0.55), (0.5, 0.05)), ((-0.5, 0.05), (0.5, 0.05))],
        [((-0.65, 0), (0, 0.5)), ((0, 0.5), (0.65, 0)), ((0.65, 0), (0, -0.5)), ((0, -0.5), (-0.65, 0)), ((0, 0.14), (0, -0.14))],
        [((-0.6, 0.35), (0.35, -0.35)), ((-0.6, -0.35), (0.35, 0.35)), ((0.35, 0.35), (0.7, 0)), ((0.7, 0), (0.35, -0.35))],
        [((-0.5, 0.5), (0.5, 0.5)), ((0.5, 0.5), (0.5, -0.5)), ((0.5, -0.5), (-0.4, -0.5)), ((-0.4, -0.5), (-0.4, 0.1)), ((-0.4, 0.1), (0.1, 0.1))],
        [((0, 0.6), (0, -0.6)), ((-0.55, 0.3), (0.55, -0.3)), ((0.55, 0.3), (-0.55, -0.3))],
    ]
    for f in range(4):
        r = rot(0, 90 * f, 0)
        for i in range(6):
            y = 3.9 + i * 2.05
            t = (y - y0) / (y1 - y0)
            w = lerp(w0, w1, t)
            s = lerp(0.95, 0.68, t)
            for (a, b), (c, d) in signs[(i * (1 if f % 2 else 5) + f * 2) % 6]:
                pa, pb = Vector((a * s, y + b * s * 1.25, -w - 0.02)), Vector((c * s, y + d * s * 1.25, -w - 0.02))
                e = (pb - pa).normalized() * 0.06
                beam(glow, r @ (pa - e), r @ (pb + e), 0.2, 0.2)
    coral_tubes(coral, (-1.8, 0.8, -1.9), 5, 1.5, 0.28, 0.5)
    coral_tubes(coral, (1.9, 0.8, 1.7), 4, 1.3, 0.28, 0.5)
    for x, z in ((2.2, -2.4), (-2.3, 1.8)):
        blades(weed, (x, 0, z), 5, 2.6, 0.3, 0.36)


@model("SunkenCity", (24, 0.7, 24), "Round mosaic floor with a sea star; some tiles are missing.")
def mosaic(m):
    base = m.part("Base", (150, 140, 124), "Limestone")
    white = m.part("TilesWhite", MARBLE, "Marble")
    lapis = m.part("TilesLapis", LAPIS, "SmoothPlastic")
    turq = m.part("TilesTurquoise", TURQ, "SmoothPlastic")
    gold = m.part("TilesGold", GOLD, "Foil")
    coral = m.part("TilesCoral", (244, 116, 92), "SmoothPlastic")
    top = 0.42
    edge = [(math.cos(TAU * k / 40) * 12 * (1 + (rng.uniform(-0.05, 0.0) if k % 5 else -0.07)), math.sin(TAU * k / 40) * 12 * (1 + (rng.uniform(-0.05, 0.0) if k % 5 else -0.07))) for k in range(40)]
    lm.loft(base, [[(x * 1.02, -0.7, z * 1.02) for x, z in edge], [(x, top, z) for x, z in edge]])

    def tile(part, pts, lift=0.07, shrink=0.93):
        """Tile face with a tiny random lean, so the floor catches light like real mosaic."""
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        gx, gz = rng.uniform(-0.035, 0.035), rng.uniform(-0.035, 0.035)
        q = [(c[0] + (x - c[0]) * shrink, c[1] + (z - c[1]) * shrink) for x, z in pts]
        v = [part.vv((x, top + lift + (x - c[0]) * gx + (z - c[1]) * gz, z)) for x, z in q]
        f = part.f(v)
        if f:
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()

    def polar(r, a):
        return (math.cos(a) * r, math.sin(a) * r)

    def ring_tiles(r0, r1, n, pick, miss=0.05, off=0.0):
        for k in range(n):
            if rng.random() < miss:
                continue
            a0, a1 = TAU * (k + off) / n, TAU * (k + 1 + off) / n
            tile(pick(k), [polar(r0, a0), polar(r1, a0), polar(r1, a1), polar(r0, a1)])
    # border: white, a gold and lapis wave, white
    ring_tiles(10.45, 11.35, 44, lambda k: white if k % 2 else gold, 0.12)
    ring_tiles(9.75, 10.4, 40, lambda k: lapis, 0.05)
    n = 20
    for k in range(n):  # running wave: gold hooks on lapis
        a0, a1 = TAU * k / n, TAU * (k + 1) / n
        am = (a0 + a1) / 2
        tile(gold, [polar(8.35, a0), polar(9.7, lerp(a0, a1, 0.45)), polar(9.0, lerp(a0, a1, 0.62)), polar(8.35, a1)])
        tile(lapis, [polar(9.7, lerp(a0, a1, 0.52)), polar(9.7, a1), polar(8.5, a1), polar(9.0, lerp(a0, a1, 0.68))])
        tile(lapis, [polar(8.5, a0), polar(9.7, a0), polar(9.7, lerp(a0, a1, 0.4))], shrink=0.85)
    ring_tiles(7.55, 8.25, 36, lambda k: white, 0.04)

    # the star: five fat arms, each a spine of gold studs with coral scales either side
    def arm_w(r):
        return 2.55 * (1 - (r / 7.3) ** 1.35) * (1.0 if r > 1.6 else 0.9) + 0.18
    rs = [1.5, 2.6, 3.7, 4.75, 5.7, 6.5, 7.2]
    for a5 in range(5):
        a = math.pi / 2 + TAU * a5 / 5
        c, s = math.cos(a), math.sin(a)
        P = lambda u, w: (c * u - s * w, s * u + c * w)
        for r0, r1 in zip(rs[:-1], rs[1:]):
            w0, w1 = min(arm_w(r0), r0 * 0.72), min(arm_w(r1), r1 * 0.72)
            for sg in (-1, 1):
                tile(coral, [P(r0, sg * w0 * 0.3), P(r1, sg * w1 * 0.3), P(r1, sg * w1), P(r0, sg * w0)], lift=0.12)
            tile(gold, [P(r0, -w0 * 0.3), P(r1, -w1 * 0.3), P(r1, w1 * 0.3), P(r0, w0 * 0.3)], lift=0.16)
        # turquoise and lapis water between the arms, in rows that follow the ring
        b = a + TAU / 10
        for r0, r1, nn in ((2.6, 3.9, 1), (3.9, 5.1, 3), (5.1, 6.3, 5), (6.3, 7.45, 7)):
            rm = (r0 + r1) / 2
            half = math.pi / 5 - math.atan2(arm_w(rm) + 0.12, rm)
            if half <= 0.05:
                continue
            for i in range(nn):
                if rng.random() < 0.04:
                    continue
                q0, q1 = b - half + 2 * half * i / nn, b - half + 2 * half * (i + 1) / nn
                tile(turq if (i + int(r0 * 2)) % 3 else (white if r0 < 6 else lapis), [polar(r0, q0), polar(r1, q0), polar(r1, q1), polar(r0, q1)])
    # friendly face in the middle
    for k in range(10):
        a0, a1 = TAU * k / 10, TAU * (k + 1) / 10
        tile(coral, [polar(0.0, a0), polar(1.62, a0), polar(1.62, a1)], lift=0.13, shrink=1.0)
    for sx in (-1, 1):
        tile(white, [(sx * 0.66 + math.cos(TAU * k / 8) * 0.56, 0.35 + math.sin(TAU * k / 8) * 0.66) for k in range(8)], lift=0.2)
        tile(lapis, [(sx * 0.58 + math.cos(TAU * k / 6) * 0.32, 0.27 + math.sin(TAU * k / 6) * 0.4) for k in range(6)], lift=0.25)
    tile(lapis, [(-0.75, -0.62), (0.75, -0.62), (0.42, -1.0), (0, -1.12), (-0.42, -1.0)], lift=0.2)
    # three loose tiles lying about
    for x, z, p in ((9.4, 8.2, white), (-10.9, 5.0, gold), (3.0, -11.6, lapis)):
        box(p, (x, 0.55, z), (0.9, 0.22, 0.7), (rng.uniform(-14, 14), rng.uniform(0, 90), rng.uniform(-14, 14)))


@model("SunkenCity", (8, 5, 6), "Painted wine jars: one standing, one leaning, one broken with gold coins.")
def amphoras(m):
    clay = m.part("Clay", TERRA, "SmoothPlastic")
    paint = m.part("Paint", LAPIS_D, "SmoothPlastic")
    gold = m.part("Coins", GOLD, "Foil")
    weed = m.part("Weed", WEED, "SmoothPlastic")
    N = 8

    def jar(s, broken=False):
        """Standing at the origin, 5 * s tall."""
        prof = [(0.5, 0), (0.42, 0.2), (0.95, 0.95), (1.42, 2.1), (1.42, 2.7), (1.2, 3.25), (0.55, 3.8), (0.45, 4.5), (0.8, 4.85), (0.72, 5.0)]
        if broken:
            rag = [(math.cos(TAU * k / N) * 1.3 * s, (2.9 + (0.7 if k % 2 else -0.35) * rng.uniform(0.7, 1.1)) * s, math.sin(TAU * k / N) * 1.3 * s) for k in range(N)]
            loft(clay, [ring((0, y * s, 0), r * s, N) for r, y in prof[:4]] + [rag], True, False)
            lathe(paint, (0, 0, 0), [(1.3 * s, 2.0 * s), (1.22 * s, 2.35 * s)], N)  # dark inside
            return
        loft(clay, [ring((0, y * s, 0), r * s, N) for r, y in prof], True, False)
        lathe(paint, (0, 0, 0), [(0.55 * s, 4.7 * s), (0.7 * s, 4.93 * s)], N)
        loft(paint, [ring((0, y * s, 0), r * s, N) for r, y in ((1.44, 2.0), (1.5, 2.4), (1.38, 2.95))], False, False)
        for k in range(N):  # zig-zag on the band
            a0, a1 = TAU * k / N, TAU * (k + 1) / N
            f = lambda r, a, y: (math.cos(a) * r * s, y * s, math.sin(a) * r * s)
            clay.f([clay.vv(p) for p in (f(1.48, a1, 2.05), f(1.48, (a0 + a1) / 2, 2.62), f(1.48, a0, 2.05))])
        for sx in (-1, 1):
            clay.tube([(sx * 0.4 * s, 4.45 * s, 0), (sx * 1.2 * s, 4.45 * s, 0), (sx * 1.3 * s, 3.8 * s, 0), (sx * 1.0 * s, 3.1 * s, 0)], 0.17 * s, segs=4)
    with moved(m, xform((0, 0, 0), (0, 25, 2), (1.6, -0.15, 1.2))):
        jar(1.02)
    with moved(m, xform((0, 0, 0), (-10, 0, 34), (-0.5, 0.25, 1.6), 1.0)):
        jar(0.8)
    with moved(m, xform((0, 0, 0), (-84, 38, 0), (1.9, 1.1, -0.4), 1.0)):
        jar(0.86, broken=True)
    # gold pouring out of the broken one towards the front
    for k in range(9):
        a, r = rng.uniform(-2.8, -1.0), 0.6 + 1.5 * (k / 9)
        c = Vector((0.6 + math.cos(a) * r, 0.62 - r * 0.24, -1.9 + math.sin(a) * r * 0.55))
        t = rot(rng.uniform(-35, 35), 0, rng.uniform(-35, 35)) @ Vector((0, 0.08, 0))
        gold.cyl(tuple(c - t), tuple(c + t), 0.42, 0.42, segs=6)
    gold.ico((0.5, 0.0, -1.9), 1.15, 1, scale=(1.15, 0.6, 0.85))
    for x, z in ((3.3, -0.6), (-2.6, 1.0)):
        blades(weed, (x, 0, z), 3, 2.0, 0.5, 0.35)


# ==========================================================================================
# GHOST HARBOR
# ==========================================================================================
def quad_out(part, pts, out):
    """One-sided quad / polygon that faces `out`."""
    v = [Vector(p) for p in pts]
    n = Vector()
    for a, b in zip(v, v[1:] + v[:1]):
        n += a.cross(b)
    if n.dot(Vector(out)) < 0:
        v.reverse()
    part.f([part.vv(p) for p in v])


def rag_sail(part, corner, right, down, nu, nv, belly, seed, holes=2, cut=0.35):
    """Torn sail hanging from `corner`: zig-zag bottom edge, bitten sides, holes. belly = vector it blows towards."""
    r = random.Random(seed)
    right, down, belly = Vector(right), Vector(down), Vector(belly)
    length = [1 - (cut * r.uniform(0.5, 1.0) if i % 2 else cut * r.uniform(0.0, 0.35)) for i in range(nu + 1)]
    gone = set()
    for _ in range(holes):
        gone.add((r.randint(1, nu - 2), r.randint(1, nv - 2)))
    if r.random() < 0.6:
        gone |= {(0, nv - 1), (nu - 1, nv - 1), (nu - 1, nv - 2)}

    def fn(u, v):
        i = min(nu, int(round(u * nu)))
        vv = v * length[i]
        pinch = 1 - 0.10 * math.sin(math.pi * v)
        return tuple(Vector(corner) + right * (0.5 + (u - 0.5) * pinch) + down * vv + belly * math.sin(math.pi * min(1, vv * 0.95 + 0.02)) * (0.35 + 0.65 * math.sin(math.pi * u)))
    sheet(part, fn, nu, nv, lambda i, j: (i, j) in gone)


@model("GhostHarbor", (66, 48, 24), "Listing ghost galleon: torn sails, a hole with glowing ribs, green windows. Bow points to -X.", glow=(60, 255, 130))
def ghost_ship(m):
    hull = m.part("Hull", WOOD, "WoodPlanks", collide=True, fidelity="Default")
    dark = m.part("HullDark", WOOD_D, "Wood")
    light = m.part("Timber", WOOD_L, "Wood")
    sail = m.part("Sails", SAIL, "Fabric")
    trim = m.part("Trim", (164, 132, 66), "CorrodedMetal")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    glow = m.part("GlowWindows", GLOW_GREEN, "Neon")

    def half(u):  # half breadth at the rail, u = 0 stern .. 1 bow
        if u < 0.35:
            q = u / 0.35
            return 7.4 * (0.70 + 0.30 * q * q * (3 - 2 * q))
        return 7.4 * (1 - 0.95 * ((u - 0.35) / 0.65) ** 2.7)

    def rail(u):
        return 11.5 + 4.6 * (2 * u - 0.9) ** 2

    def keel(u):
        return 9.5 * max(0, (u - 0.78) / 0.22) ** 2 + 3.2 * max(0, (0.14 - u) / 0.14) ** 1.4

    def P(u, v, s, off=0.0):
        w = math.sin(min(1.0, v * 1.45) * math.pi / 2) ** 0.75 * (1 - 0.11 * max(0, v - 0.6) / 0.4)
        return Vector((27 - 50 * u - 4.5 * v * u ** 6, lerp(keel(u), rail(u), v), s * (half(u) * w + off)))

    def castle(u, h, s, off=0.0):
        """Point on the raised sides above the rail."""
        return Vector((27 - 50 * u - 4.5 * u ** 6 + 0.14 * h * (1 if u < 0.5 else -1) * (1 if u < 0.05 or u > 0.9 else 0), rail(u) + h, s * (half(u) * 0.89 * (1 - 0.018 * h) + off)))
    with moved(m, xform((0, 0, 0), (-11, 0, -4.5), (0.5, -2.2, 1.6))):
        # planking: overlapping strakes over a dark inner shell, so the seams read; big hole on the -Z side
        NU, NV = 15, 6
        lost = {-1: {(7, 2), (7, 3), (8, 2), (8, 3), (8, 4), (9, 3), (9, 2), (10, 3), (3, 1)}, 1: {(5, 3), (6, 3), (6, 4), (11, 2), (12, 2)}}
        r = random.Random(5)
        for s in (-1, 1):
            for j in range(NV):
                v0, v1 = j / NV, (j + 1) / NV
                for i in range(NU):
                    if (i, j) in lost[s]:
                        continue
                    u0, u1 = i / NU, (i + 1) / NU
                    pts = [P(u0, v0, s, 0.22), P(u1, v0, s, 0.22), P(u1, v1, s), P(u0, v1, s)]
                    if any((i + d, j) in lost[s] for d in (-1, 1)) and r.random() < 0.8:  # splintered plank ends
                        k = 1 if (i + 1, j) in lost[s] else 0
                        a, b = (1, 2) if k else (0, 3)
                        pts[a] = pts[a] + (pts[1 - a if a < 2 else 0] - pts[a]) * r.uniform(-0.25, 0.3)
                        pts[b] = pts[b] + (pts[3 if b == 2 else 2] - pts[b]) * r.uniform(-0.25, 0.3)
                    part = light if r.random() < 0.13 else dark if r.random() < 0.08 else hull
                    quad_out(part, pts, (0, -0.2, s))
            for i in range(8):
                for j in range(3):
                    quad_out(dark, [P((i + a) / 8, (j + b) / 3, s, -0.75) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], (0, -0.1, s))
        # the hole: ghost light behind bare ribs
        for i, v0, v1 in ((7, 0.36, 0.64), (8, 0.36, 0.8), (9, 0.36, 0.64), (10, 0.5, 0.62)):
            quad_out(glow, [P(i / NU, v0, -1, -0.5), P((i + 1) / NU, v0, -1, -0.5), P((i + 1) / NU, v1, -1, -0.5), P(i / NU, v1, -1, -0.5)], (0, 0, -1))
        for u in (0.49, 0.535, 0.58, 0.625, 0.67, 0.715):
            light.tube([P(u, v, -1, -0.15) for v in (0.24, 0.45, 0.65, 0.88)], [0.36, 0.42, 0.42, 0.3], segs=4)
        quad_out(glow, [P(u, v, 1, -0.5) for u, v in ((0.36, 0.52), (0.45, 0.52), (0.45, 0.7), (0.36, 0.7))], (0, 0, 1))
        for u in (0.37, 0.42):
            light.tube([P(u, v, 1, -0.15) for v in (0.42, 0.6, 0.86)], 0.38, segs=4)
        # wales, rail, stem and keel
        us = [k / 9 for k in range(10)]
        for s in (-1, 1):
            dark.tube([P(u, 0.68, s, 0.2) for u in us if not (s < 0 and 0.45 < u < 0.7)][:5], 0.42, segs=4)
            if s > 0:
                dark.tube([P(u, 0.68, s, 0.2) for u in us[5:]], 0.42, segs=4)
            else:
                dark.tube([P(u, 0.68, s, 0.2) for u in us[7:]], 0.42, segs=4)
            light.tube([P(u, 1.0, s, 0.1) for u in us], 0.45, segs=4)
        dark.tube([P(1.0, v, 0) + Vector((-0.2, 0, 0)) for v in (0.0, 0.35, 0.7, 1.05)], [0.9, 0.8, 0.7, 0.6], segs=5)
        dark.tube([P(u, 0.0, 0) for u in (0.0, 0.15, 0.5, 0.8, 0.9, 1.0)], 0.8, segs=4)
        # decks
        for u0, u1, h, part in ((0.33, 0.44, -1.4, light), (0.46, 0.56, -1.4, hull), (0.57, 0.66, -1.4, light), (0.68, 0.78, -1.4, hull)):
            quad_out(part, [castle(u0, h, -1), castle(u1, h, -1), castle(u1, h, 1), castle(u0, h, 1)], (0, 1, 0))
        # stern castle in two steps, forecastle
        for u0, u1, h0, h1, n in ((0.0, 0.34, 0, 4.6, 3), (0.0, 0.17, 4.6, 8.4, 2), (0.76, 0.96, 0, 3.6, 2)):
            for s in (-1, 1):
                for i in range(n):
                    a, b = lerp(u0, u1, i / n), lerp(u0, u1, (i + 1) / n)
                    quad_out(hull if (i + int(h0)) % 2 == 0 else light, [castle(a, h0, s), castle(b, h0, s), castle(b, h1, s), castle(a, h1, s)], (0, 0, s))
                pts = [castle(lerp(u0, u1, i / n), h1 + 0.25, s, 0.1) for i in range(n + 1)]
                dark.tube(pts, 0.48, segs=4)
                dark.tube([castle(lerp(u0, u1, i / n), h0 + 0.2, s, 0.12) for i in range(n + 1)], 0.36, segs=4)
            quad_out(light, [castle(u0, h1 - 0.7, -1), castle(u1, h1 - 0.7, -1), castle(u1, h1 - 0.7, 1), castle(u0, h1 - 0.7, 1)], (0, 1, 0))
            e = u1 if u0 < 0.5 else u0
            quad_out(dark, [castle(e, h0 - 1.4, -1), castle(e, h0 - 1.4, 1), castle(e, h1, 1), castle(e, h1, -1)], (-1 if u0 < 0.5 else 1, 0, 0))
        # stern: planks up to the rail, then a carved gallery with windows
        for j in range(NV):
            quad_out(hull if j % 2 else dark, [P(0, j / NV, -1), P(0, j / NV, 1), P(0, (j + 1) / NV, 1), P(0, (j + 1) / NV, -1)], (1, 0, 0))
        quad_out(hull, [castle(0, 0, -1), castle(0, 0, 1), castle(0, 8.4, 1), castle(0, 8.4, -1)], (1, 0, 0))
        crown = [(-4.6, 8.2), (-3.4, 9.2), (-2.2, 9.0), (-1.2, 10.4), (0, 11.0), (1.2, 10.4), (2.2, 9.0), (3.4, 9.2), (4.6, 8.2)]
        sx = 27.0
        extrude(trim, crown, 0.4, 1.3, lambda q, h, w: (sx + 0.8 + w * 0.6, rail(0) + h, q))
        for z in (-3.1, 0, 3.1):
            for h in (1.2, 5.4):
                box(glow, (sx + 0.5 + 0.14 * h, rail(0) + h + 1.0, z), (0.5, 2.3, 1.7))
                box(trim, (sx + 0.6 + 0.14 * h, rail(0) + h - 0.4, z), (0.9, 0.45, 2.4))
        # side windows of the cabin, gun ports with raised lids
        for s in (-1, 1):
            for u, h in ((0.06, 1.0), (0.155, 1.0), (0.25, 1.0), (0.055, 5.1), (0.12, 5.1)):
                q = castle(u, h + 1.05, s, 0.12)
                box(glow, q, (1.7, 2.0, 0.4), (0, 0, 4))
                box(trim, q + Vector((0, 1.3, s * 0.12)), (2.3, 0.45, 0.7), (0, 0, 4))
                box(trim, q + Vector((0, -1.25, s * 0.12)), (2.3, 0.4, 0.6), (0, 0, 4))
            for k, u in enumerate((0.17, 0.29, 0.40, 0.76, 0.86)):
                if s > 0 and k == 2:
                    continue
                q = P(u, 0.60, s, 0.16)
                yaw = 0 if u < 0.7 else s * (14 if u < 0.8 else 26)
                box(glow if k in (0, 2, 3) else dark, q, (1.7, 1.7, 0.5), (0, yaw, 0))
                box(light, q + Vector((0, 1.35, s * 0.6)), (1.9, 0.25, 1.6), (s * 24, yaw, 0))
        # figurehead: a horned sea serpent under the bowsprit
        hx = -27.2
        trim.tube([(hx + 1.6, 11.5, 0), (hx - 0.6, 13.6, 0), (hx - 1.4, 16.4, 0), (hx - 3.2, 18.0, 0), (hx - 5.6, 17.2, 0)], [1.3, 1.25, 1.05, 1.05, 0.45], segs=6)
        trim.tube([(hx - 2.6, 16.6, 0), (hx - 4.2, 15.9, 0), (hx - 5.2, 15.7, 0)], [0.6, 0.45, 0.2], segs=5)
        for s in (-1, 1):
            pipe(trim, (hx - 2.4, 18.5, s * 0.5), (hx + 0.2, 20.4, s * 1.5), 0.4, 0.05, n=4)
            box(glow, (hx - 3.5, 18.0, s * 0.92), (0.75, 0.55, 0.35), (0, 0, -20))
        light.tube([(-22.5, 17.5, 0), (-29, 21.0, 0), (-35.2, 24.2, 0)], [0.75, 0.6, 0.3], segs=6)
        # masts and yards
        def yard(c, l, yaw, tilt, r0=0.5):
            d = Vector((math.cos(math.radians(yaw)) * math.cos(math.radians(tilt)), math.sin(math.radians(tilt)), math.sin(math.radians(yaw)) * math.cos(math.radians(tilt))))
            a, b = Vector(c) - d * l / 2, Vector(c) + d * l / 2
            light.tube([a, Vector(c), b], [r0 * 0.5, r0, r0 * 0.5], segs=5)
            return a, b, d
        MX = 3.0
        light.tube([(MX, 6, 0), (MX, 30, 0), (MX + 0.4, 51, 0)], [1.05, 0.85, 0.4], segs=7)  # main mast
        pipe(dark, (MX, 32.6, 0), (MX, 34.8, 0), 1.6, 2.3, n=8)
        for y, l, tilt, h, bel, nu, seed in ((28.6, 22.0, -5, 13.0, 4.0, 8, 4), (43.0, 14.5, 7, 9.5, 2.6, 6, 11)):
            a, b, d = yard((MX, y, -0.9), l, 36, tilt)
            nrm = Vector((-d.z, 0, d.x)).normalized() * -1
            rag_sail(sail, a + d * 0.8 - Vector((0, 0.4, 0)), d * (l - 1.6), (0, -h, 0), nu, 5, nrm * bel, seed, 3, 0.5)
        # fore mast: snapped, the top hangs in its ropes with a rag of sail
        FX = -14.5
        light.tube([(FX, 9, 0), (FX, 20, 0), (FX - 0.3, 29.0, 0)], [0.95, 0.85, 0.75], segs=6)
        for k in range(4):
            a = TAU * k / 4 + 0.4
            pipe(light, (FX - 0.3 + math.cos(a) * 0.4, 28.6, math.sin(a) * 0.4), (FX - 0.4 + math.cos(a) * 0.6, 30.4 + (k % 2) * 0.9, math.sin(a) * 0.6), 0.35, 0.03, n=4)
        light.tube([(FX + 0.6, 29.0, -1.0), (FX - 5.0, 21.5, -5.0), (FX - 8.4, 16.4, -7.6)], [0.75, 0.6, 0.35], segs=6)
        a, b, d = yard((FX, 24.0, -1.0), 14.0, 30, -14, 0.42)
        rag_sail(sail, a + d * 0.5, d * 12.5, (0, -8.4, 0), 6, 4, Vector((d.z, 0, -d.x)) * 2.0, 21, 2, 0.62)
        # mizzen with a slanting gaff sail that shows from the side
        ZX = 18.0
        light.tube([(ZX, 16, 0), (ZX, 30, 0), (ZX + 0.6, 42.0, 0)], [0.85, 0.7, 0.35], segs=6)
        light.tube([(ZX - 8.5, 25.0, -0.6), (ZX, 33.0, -0.8), (ZX + 7.6, 40.4, -0.6)], [0.25, 0.45, 0.22], segs=5)

        def gaff(u, v):
            top = Vector((ZX - 8.0 + 15.2 * u, 25.2 + 14.6 * u, -0.7))
            low = Vector((ZX - 6.0 + 15.0 * u, 23.4 + 1.6 * math.sin(u * 14), -0.7))
            q = top.lerp(low, v * (1 - 0.32 * (int(round(u * 7)) % 2) * v))
            return tuple(q + Vector((0, 0, -1.8 * math.sin(math.pi * v) * math.sin(math.pi * u))))
        sheet(sail, gaff, 7, 5, lambda i, j: (i, j) in ((2, 2), (4, 3), (6, 4), (6, 3), (5, 1)))
        # jib: a narrow rag between bowsprit and fore mast
        def jib(u, v):
            a, b = Vector((-33.5, 23.2, 0)), Vector((FX - 0.6, 27.4, 0))
            q = a.lerp(b, u)
            return tuple(q - Vector((0, v * (5.8 * u + 0.6) * (1 - 0.35 * (int(round(u * 6)) % 2)), 0)) + Vector((0, 0, -0.9 * math.sin(math.pi * v * 0.8) * u)))
        sheet(sail, jib, 6, 3, lambda i, j: (i, j) in ((3, 1), (5, 2)))
        # rigging
        for s in (-1, 1):
            for x, y, us in ((MX, 32.4, (0.40, 0.45, 0.52)), (ZX, 30.0, (0.13, 0.2)), (FX, 26.5, (0.79, 0.85))):
                for u in us:
                    beam(dark, (x, y, 0), castle(u, 0.2 if 0.34 < u < 0.76 else 4.0 if u < 0.3 else 3.4, s), 0.2, 0.2)
        beam(dark, (MX, 49, 0), (FX, 28.6, 0), 0.16, 0.16)
        beam(dark, (MX, 48, 0), (ZX + 0.5, 41, 0), 0.16, 0.16)
        # flag and stern lantern
        sheet(sail, lambda u, v: (MX + 0.4 + 8.0 * u, 50.6 - (4.4 - 1.2 * u) * v - 0.5 * u + 0.3 * math.sin(u * 6), 0.7 * math.sin(u * 6)), 5, 2, lambda i, j: (i, j) == (4, 1))
        fish_bones(dark, lambda u, v, w: (MX + 3.9 - u, 48.3 + v, 0.55 + w), 1.55, thick=0.45)
        pipe(trim, (sx + 1.6, rail(0) + 9.6, 0), (sx + 2.2, rail(0) + 12.2, 0), 0.25, 0.25, n=4)
        lathe(glow, (sx + 2.3, rail(0) + 12.2, 0), [(0.6, 0), (0.95, 0.5), (0.95, 1.7), (0.6, 2.1)], 6)
        lathe(trim, (sx + 2.3, rail(0) + 14.2, 0), [(1.2, 0), (0.7, 0.6), (0.1, 1.3)], 6)
        # weed on the hull and yards
        for u, v, l in ((0.1, 1.0, 5), (0.3, 0.98, 4.4), (0.44, 1.0, 3.0), (0.74, 1.0, 5.5), (0.88, 1.0, 4.5)):
            drape(weed, P(u, v, -1, 0.75), l, 1.0)
            drape(weed, P(u + 0.03, v, 1, 0.75), l * 0.9, 1.0)
        for x, y, z, l in ((MX - 6, 28.2, -6, 6), (MX + 6.5, 27.4, 3.4, 5), (FX - 8.2, 16.4, -7.6, 4.0), (-31, 21.8, 0, 4.0)):
            drape(weed, (x, y, z), l, 0.8)
        for u in (0.08, 0.24, 0.8, 0.9):
            q = castle(u, 4.8 if u < 0.3 else 3.8, -1)
            rock(weed, tuple(q), 1.1, (1.6, 0.45, 0.8), 0.2, 1, floor=-99)
    for x, z in ((-19, -7), (-8, -9.5), (8, -9.6), (24, -7.5), (20, 8.5), (-12, 9)):
        blades(weed, (x, 0, z), 5, 3.6, 1.1, 0.7)


@model("GhostHarbor", (18, 46, 20), "Cracked lighthouse whose top half has slipped; the ghost lamp still burns.", glow=(60, 255, 130))
def leaning_lighthouse(m):
    wall = m.part("Wall", (206, 210, 196), "Concrete", collide=True, fidelity="Default")
    band = m.part("Bands", (164, 74, 62), "Concrete", collide=True, fidelity="Default")
    stone = m.part("Rock", STONE_D, "Rock", collide=True, fidelity="Default")
    dark = m.part("Dark", (30, 34, 40), "SmoothPlastic")
    iron = m.part("Iron", IRON, "Metal")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    glow = m.part("GlowLamp", GLOW_GREEN, "Neon")
    N = 12
    for k in range(7):
        a = TAU * k / 7 + 0.35
        rock(stone, (math.cos(a) * 6.0, 0.7, math.sin(a) * 6.6), rng.uniform(2.7, 3.7), (1.05, 0.72, 1.0), 0.2, 2, floor=-1.0)
    rock(stone, (0, 0.4, 0), 6.4, (1, 0.42, 1), 0.08, 2, floor=-1.0)

    def radius(y):
        return lerp(5.1, 3.5, y / 30) + 0.5 * max(0, 1 - y / 4)

    def tower(y0, y1, jag0=None, jag1=None):
        """Striped shell between two heights; jag = height offsets for a broken edge."""
        cuts = [y0] + [y for y in (6.0, 10.5, 15.0, 19.5, 24.0, 28.5) if y0 + 1.2 < y < y1 - 1.2] + [y1]
        for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            stripe = band if int((a + 0.01 + 3) / 4.5) % 2 else wall
            lo = [(p[0], p[1] + (jag0[k] if jag0 and i == 0 else 0), p[2]) for k, p in enumerate(ring((0, a, 0), radius(a), N))]
            hi = [(p[0], p[1] + (jag1[k] if jag1 and i == len(cuts) - 2 else 0), p[2]) for k, p in enumerate(ring((0, b, 0), radius(b), N))]
            loft(stripe, [lo, hi], False, False)
    jag = [0.9, -0.8, 0.5, -1.2, 0.2, 1.2, -0.5, 0.8, -1.4, 0.3, -0.6, 1.0]
    with moved(m, xform((0, 0, 0), (-3, 0, -7), (-1.6, 0.8, 0.2))):
        tower(0.6, 17.0, None, jag)
        lathe(dark, (0, 0, 0), [(4.0, 12.0), (3.9, 19.4)], N)  # hollow inside
        # door, crooked, with steps
        box(stone, (0, 1.6, -5.9), (3.6, 1.0, 2.4))
        box(stone, (0, 0.6, -7.2), (4.2, 1.0, 2.6))
        dark.cbox(0, 2.0, -5.0, 2.8, 4.6, 1.0, cut=0.1, bevel=0)
        voussoirs(stone, 0, 5.6, 1.5, 2.3, -5.75, -4.6, 5)
        for sx in (-1, 1):
            box(stone, (sx * 1.9, 3.8, -5.2), (0.8, 3.8, 1.1))
        box(iron, (1.9, 3.9, -6.6), (0.3, 3.9, 2.5), (0, -24, 8))
        # one round window low, like a tired eye
        for x, y in ((0.4, 12.0),):
            z = -radius(y) - 0.05
            pipe(stone, (x, y, z + 0.7), (x, y, z - 0.25), 1.55, 1.45, n=9)
            pipe(dark, (x, y, z), (x, y, z - 0.32), 1.05, 1.05, n=8)
        crack(dark, [(-2.6, 17.4, -3.3), (-1.9, 15.2, -3.95), (-2.9, 13.6, -3.45), (-2.2, 11.4, -4.0), (-3.0, 9.8, -3.6), (-2.5, 7.6, -4.15)], (-0.5, 0, -1), 0.9, 0.12)
        crack(dark, [(3.0, 16.6, -2.9), (3.4, 14.4, -2.8), (2.7, 12.6, -3.5), (3.3, 11.0, -3.1)], (0.7, 0, -1), 0.6, 0.12)
        for k in range(3):  # bricks showing where plaster fell off
            for j in range(2 + (k == 1)):
                box(band, (-2.0 + j * 1.0 + 0.5 * (k % 2), 8.3 - k * 0.62, -4.62 + 0.18 * abs(j - 1)), (0.9, 0.5, 0.4), (0, 10 - j * 12, 0))
        # upper half: slipped sideways and leaning the other way
        with moved(m, xform((0, 17.5, 0), (4, 9, 15), (0.9, 0.35, -0.3))):
            tower(17.0, 30.0, [q * 0.9 + 0.7 for q in jag], None)
            for x, y in ((-1.5, 24.4), (1.5, 24.4)):  # two windows under the lamp: a face
                z = -math.sqrt(radius(y) ** 2 - x * x) + 0.02
                pipe(stone, (x, y, z + 0.7), (x * 1.06, y, z - 0.35), 1.12, 1.05, n=8)
                pipe(dark, (x, y, z), (x * 1.06, y, z - 0.42), 0.75, 0.75, n=7)
            # gallery with a bent, gappy railing
            stone.cyl((0, 29.4, 0), (0, 30.4, 0), 3.8, 5.1, segs=N)
            stone.cyl((0, 30.4, 0), (0, 31.0, 0), 5.2, 5.2, segs=N)
            for k in range(10):
                if k in (3, 4):
                    continue
                a = TAU * k / 10
                pipe(iron, (math.cos(a) * 4.8, 31, math.sin(a) * 4.8), (math.cos(a) * 4.9, 33.0, math.sin(a) * 4.9), 0.14, 0.14, n=4)
            iron.tube([(math.cos(TAU * k / 10) * 4.9, 33.0, math.sin(TAU * k / 10) * 4.9) for k in range(5, 13)] + [(math.cos(TAU * 0.33) * 5.6, 31.9, math.sin(TAU * 0.33) * 5.6)], 0.16, segs=4)
            # lantern room: iron posts round a big ghost flame, half of the roof left
            lathe(iron, (0, 31.0, 0), [(3.1, 0), (3.1, 0.7)], 8)
            for k in range(8):
                a = TAU * (k + 0.5) / 8
                beam(iron, (math.cos(a) * 2.9, 31.6, math.sin(a) * 2.9), (math.cos(a) * 2.9, 36.4, math.sin(a) * 2.9), 0.32, 0.32)
            glow.ico((0, 33.7, 0), 1.95, 2, scale=(1, 1.12, 1))
            glow.tube([(0, 34.6, 0), (0.3, 35.9, 0), (-0.1, 37.0, 0)], [1.3, 0.7, 0.05], segs=6)
            for k in range(8):  # roof plates, two are gone, one hangs
                a0, a1 = TAU * (k + 0.5) / 8, TAU * (k + 1.5) / 8
                if k in (4, 5):
                    continue
                q = [Vector((math.cos(a0) * 3.9, 36.2, math.sin(a0) * 3.9)), Vector((math.cos(a1) * 3.9, 36.2, math.sin(a1) * 3.9)), Vector((math.cos(a1) * 0.4, 40.0, math.sin(a1) * 0.4)), Vector((math.cos(a0) * 0.4, 40.0, math.sin(a0) * 0.4))]
                band.dquad(*q)
            iron.tube([(math.cos(TAU * k / 8) * 3.6, 36.3, math.sin(TAU * k / 8) * 3.6) for k in range(8)], 0.3, segs=4, loop=True)
            iron.ico((0, 40.2, 0), 0.75, 1)
            iron.tube([(0, 40.4, 0), (0.1, 42.6, 0), (0.9, 44.2, 0)], [0.22, 0.18, 0.05], segs=4)
            for a, l in ((-2.3, 4.6), (-1.0, 6.0), (0.4, 5.0), (2.4, 5.5)):
                drape(weed, (math.cos(a) * 5.25, 30.8, math.sin(a) * 5.25), l, 0.9, a + math.pi / 2)
    # masonry that fell out of the crack
    for c, s in (((6.4, 2.6, -5.6), 1.7), ((-6.8, 1.0, -7.6), 1.5), ((7.6, 1.2, 3.4), 1.4)):
        box(wall, c, (s * 1.4, s, s), (rng.uniform(-25, 25), rng.uniform(0, 90), rng.uniform(-25, 25)), jitter=0.2)
    for x, z in ((-5.6, -7.6), (5.2, -8.0), (-8.0, 1.5), (3.0, 8.0)):
        blades(weed, (x, 0.2, z), 5, 3.0, 0.9, 0.55)


@model("GhostHarbor", (28, 26, 26), "Giant skull of rock with glowing eyes and a cave mouth full of teeth, looking to -Z.", glow=(60, 255, 130))
def skull_rock(m):
    import bmesh
    skull = m.part("Rock", BONE, "Rock", collide=True, fidelity="Default")
    dark = m.part("Hollow", (30, 38, 38), "Rock")
    teeth = m.part("Teeth", (214, 214, 186), "Limestone")
    base = m.part("RockDark", STONE_D, "Rock", collide=True, fidelity="Default")
    moss = m.part("Moss", MOSS, "Grass")
    glow = m.part("GlowEyes", GLOW_GREEN, "Neon")

    def bump(x, y, cx, cy, rx, ry, soft=0.55):
        """1 inside an ellipse, fading to 0 at its rim."""
        d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
        t = max(0.0, min(1.0, (1 - d) / soft))
        return t * t * (3 - 2 * t)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=4, radius=1.0)
    for v in tmp.verts:  # more triangles on the face side ...
        v.co = (v.co + Vector((0, 0.42, 0))).normalized()

    def near_hole(v):
        x, y, z = bm.B2R(v.co)
        return z < 0 and (abs(math.hypot((abs(x) - 0.40) / 0.29, (y + 0.02) / 0.26) - 0.72) < 0.34 or math.hypot(x / 0.17, (y + 0.36) / 0.2) < 1.1)
    # ... and once more round the eye sockets and nose, so the holes get clean edges
    edges = {e for f in tmp.faces if any(near_hole(v) for v in f.verts) for e in f.edges}
    bmesh.ops.subdivide_edges(tmp, edges=list(edges), cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(tmp, faces=[f for f in tmp.faces if len(f.verts) > 3])
    RIM = 0.76

    def hole_dist(x, y):
        """Distance from the nearest eye socket / nose centre, 1 = its outer edge."""
        ax = abs(x)
        return min(math.hypot((ax - 0.40) / 0.29, (y + 0.10 * (ax - 0.4) + 0.02) / 0.26), math.hypot(x / 0.155, (y + 0.36) / 0.19))
    for v in tmp.verts:
        x, y, z = bm.B2R(v.co.normalized())
        q = hole_dist(x, y)
        if z < 0 and 0.6 < q < 0.93:  # pull these onto the rim
            nose = math.hypot(x / 0.155, (y + 0.36) / 0.19) < 1.0
            cx, cy = (0.0, -0.36) if nose else (math.copysign(0.40, x), -0.02)
            for _ in range(3):
                f = RIM / max(0.01, hole_dist(x, y))
                x, y = cx + (x - cx) * f, cy + (y - cy) * f
            z = -math.sqrt(max(0.01, 1 - x * x - y * y))
        v.co = bm.R2B(x, y, z)
    pos, hollow = {}, {}
    for v in tmp.verts:
        d = Vector(bm.B2R(v.co))
        front = max(0.0, -d.z)
        x, y = d.x, d.y
        p = Vector((d.x * 12.4, d.y * 11.6, d.z * 12.2))
        if y < 0:  # square jaw instead of a ball
            k = max(0.2, math.sqrt(max(0.0, 1 - y * y))) ** -0.62
            p.x, p.z = p.x * k, p.z * min(k, 1.35)
        # narrower below the cheeks, flat forehead, bulging back of the head
        if y < 0:
            p.x *= 1 - 0.40 * min(1, -y * 1.35) ** 1.3
        push = 0.0
        eye = 0.0
        if d.z < 0.15:
            ax = abs(x)
            eye = bump(ax, y + 0.10 * (ax - 0.4), 0.40, -0.02, 0.29, 0.26, 0.5)
            nose = bump(ax, y, 0.0, -0.36, 0.155, 0.19, 0.6)
            push += 1.5 * bump(ax, y, 0.34, 0.33, 0.42, 0.15, 0.9)       # brow
            push += 2.3 * bump(ax, y, 0.68, -0.30, 0.24, 0.20, 0.9)      # cheek bones
            push += 1.6 * bump(ax, y, 0.0, -0.58, 0.46, 0.26, 0.8)       # upper jaw
            push -= 1.8 * bump(ax, y, 0.93, 0.02, 0.2, 0.3, 0.9)         # temples
            push -= 4.6 * eye + 3.4 * nose
            eye = 1.0 if hole_dist(x, y) < RIM + 0.03 else 0.0
        p += d * push
        p += Vector([rng.uniform(-0.3, 0.3) for _ in range(3)]) * (1 - eye)
        p += Vector((0, 14.2, 1.2))
        if p.z < 2 and p.y < 5.2:  # flat bite line over the cave mouth
            p.y = 5.2 + rng.uniform(-0.25, 0.25)
        pos[v], hollow[v] = p, eye
    vs, vd = {}, {}
    sk = []
    for f in tmp.faces:
        deep = sum(hollow[v] for v in f.verts) > 2.5
        part, store = (dark, vd) if deep else (skull, vs)
        for v in f.verts:
            if v not in store:
                store[v] = part.vv(pos[v])
        g = part.f([store[v] for v in f.verts])
        if g and not deep:
            sk.append((g, f))
            # moss where the skull faces up
            c = sum((pos[v] for v in f.verts), Vector()) / 3
            a, b, e = (pos[v] for v in f.verts)
            n = (b - a).cross(e - a).normalized()
            if abs(n.y) > 0.62 and c.y > 17 and math.sin(c.x * 0.55 + 1.0) + math.sin(c.z * 0.6 + c.x * 0.3) > 0.15:
                q = [pos[v] + Vector((0, 0.22, 0)) for v in f.verts]
                quad_out(moss, q, (0, 1, 0))
    tmp.free()
    # cave mouth: dark throat, crooked teeth above and below, lower jaw sunk in the sand
    lathe(dark, (0, 0, -1.4), [(6.0, -1.0), (6.1, 6.4)], 12)

    def arc(t, r=1.0):
        a = math.radians(-90 + t * 66)
        return Vector((math.cos(a) * 6.7 * r, 0, -1.4 + math.sin(a) * 8.0 * r))
    for i in range(8):
        t = (i - 3.5) / 3.5
        if i == 5:
            continue
        q = arc(t)
        h = 3.5 if i in (3, 4) else 4.4 if i in (2, 6) else 2.8
        box(teeth, (q.x, 6.1 - h / 2, q.z + 0.2), (1.8, h, 1.5), (0, -t * 55, rng.uniform(-5, 5)), taper=1.0, jitter=0.12)
    for i in range(9):  # lower jaw: rocks in a horseshoe
        t = (i - 4) / 4
        a = math.radians(-90 + t * 82)
        rock(base, (math.cos(a) * 9.4, 0.1, -0.9 + math.sin(a) * 10.4), rng.uniform(2.0, 2.6), (1.1, 0.72, 1.0), 0.18, 2, floor=-1.0)
    for i in range(6):
        t = (i - 2.5) / 2.7
        if i == 2:
            continue
        q = arc(t, 1.03)
        box(teeth, (q.x, 1.6, q.z - 0.7), (1.6, 2.6, 1.3), (0, -t * 55, rng.uniform(-8, 8)), taper=0.62, jitter=0.1)
    # eyes: ghost flames sitting deep in the sockets
    for sx in (-1, 1):
        x, y, z = sx * 4.35, 13.5, -7.1
        glow.ico((x, y, z), 1.6, 2, scale=(1.0, 1.0, 0.8))
        glow.tube([(x, y + 0.8, z), (x + sx * 0.35, y + 1.9, z - 0.2), (x + sx * 0.1, y + 2.8, z)], [1.1, 0.65, 0.05], segs=6)
    # rocks behind, weed like hair
    for x, z, r in ((-10.0, 3.5, 3.4), (9.8, 5.0, 3.8), (0, 8.6, 4.0), (-6.6, 8.0, 3.2), (4.6, 8.0, 3.4)):
        rock(base, (x, 0.8, z), r, (1.15, 0.75, 1), 0.2, 2, floor=-1.0)
    for x, y, z, l in ((-9.4, 21.2, -4.0, 6.0), (-7.6, 22.6, -5.6, 4.0), (9.6, 20.8, -4.4, 7.0), (-11.6, 18.4, -1.0, 6.5), (11.9, 17.6, -0.4, 5.0)):
        drape(moss, (x, y, z), l, 1.1)


@model("GhostHarbor", (15, 22, 6), "Giant rusty anchor standing crooked in the sea floor, chain round its shank.")
def giant_anchor(m):
    rust = m.part("Rust", RUST, "CorrodedMetal", collide=True, fidelity="Default")
    iron = m.part("Iron", IRON, "Metal")
    wood = m.part("Stock", WOOD, "Wood")
    shell = m.part("Barnacles", (206, 204, 180), "Limestone")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    stone = m.part("Rock", STONE_D, "Rock")
    with moved(m, xform((0, 2, 0), (5, 0, -13), (-0.6, -0.4, 0))):
        # shank: square, tapering, chamfered
        lm.loft(rust, [ring((0, y, 0), r, 8, math.pi / 8, star=1.0) for y, r in ((1.6, 1.35), (8, 1.05), (17.6, 0.85), (18.6, 1.05), (19.4, 1.0))])
        # arms: a crescent that thickens to the crown, with spade flukes
        arm = []
        rad = []
        for k in range(13):
            a = math.radians(186 + 168 * k / 12)
            arm.append((math.cos(a) * 6.7, 8.6 + math.sin(a) * 7.2, 0))
            rad.append(0.62 + 0.85 * math.sin(math.pi * k / 12))
        rust.tube(arm, rad, segs=6, up=(0, 0, 1))
        rust.cyl((0, 0.2, 0), (0, 2.6, 0), 0.7, 1.7, segs=6)
        for sx in (-1, 1):
            tip = Vector((sx * 6.75, 9.1, 0))
            out = [(0, 2.0), (1.35, -0.2), (0.9, -2.2), (0, -1.7), (-0.9, -2.2), (-1.35, -0.2)]  # spade, across the arm
            d = Vector((sx * 0.12, 0.99, 0)).normalized()
            n = Vector((sx * -0.99, 0.12, 0)).normalized()
            extrude(rust, out, -0.32, 0.32, lambda u, v, w, tip=tip, d=d, n=n: tuple(tip + d * (v - 0.5) + Vector((0, 0, 1)) * u * 1.55 + n * (w + 0.35)))
            pipe(rust, tuple(tip - d * 1.8), tuple(tip + d * 2.2), 0.55, 0.08, n=5)
        # wooden stock with iron bands
        for sx in (-1, 1):
            wood.tube([(sx * 0.3, 16.4, 0), (sx * 3.2, 16.5, 0), (sx * 6.4, 16.2, 0)], [1.15, 1.0, 0.72], segs=8)
            for x in (1.5, 4.9):
                pipe(iron, (sx * x, 16.45, 0), (sx * (x + 0.55), 16.45, 0), 1.22 if x < 2 else 1.0, 1.2 if x < 2 else 0.98, n=8)
        # ring
        rust.tube([(math.cos(TAU * k / 14) * 1.7, 20.6 + math.sin(TAU * k / 14) * 1.7, math.sin(TAU * k / 14) * 0.25) for k in range(14)], 0.36, segs=5, loop=True)
        # chain: from the ring, twice round the shank and off to the floor
        pts = [(0.6, 19.4, -1.3)]
        for k in range(13):
            t = k / 12
            a = -1.2 + t * TAU * 1.35
            pts.append((math.cos(a) * 1.7, 14.6 - t * 6.4, math.sin(a) * 1.7))
        pts += [(2.0, 5.6, -1.9), (3.2, 2.4, -2.5)]
        chain(iron, pts, 2.3, 0.3, n=6, sides=4)
        for x, y, z, r in ((-5.0, 3.6, -1.3, 0.55), (-4.2, 2.6, -1.4, 0.4), (4.6, 3.1, -1.3, 0.5), (0.2, 11.6, -1.0, 0.42), (-0.35, 13.6, -0.9, 0.34)):
            pipe(shell, (x, y, z + 0.4), (x, y, z - 0.35), r * 1.2, r * 0.6, n=6)
        for x, y, z, l in ((-5.6, 16.0, -0.75, 4.6), (4.9, 16.0, -0.8, 3.2), (-2.4, 15.9, -1.05, 3.0), (6.7, 8.6, -1.2, 3.0)):
            drape(weed, (x, y, z), l, 0.75)
    chain(iron, [(3.2, 0.9, -2.5), (5.0, 0.3, -2.7), (7.6, 0.25, -1.6)], 2.3, 0.3, n=6)
    for c, r in (((-1.8, 0.2, -1.2), 1.7), ((1.6, 0.0, -1.5), 1.4), ((0.4, 0.2, 1.2), 1.7), ((-3.8, 0, 0.6), 1.2)):
        rock(stone, c, r, (1.2, 0.7, 1), 0.2, 2, floor=-1.0)
    blades(weed, (-3.2, 0, -1.8), 5, 2.8, 0.8, 0.5)
    blades(weed, (3.2, 0, 1.0), 5, 3.2, 0.8, 0.5)


@model("GhostHarbor", (38, 22, 5), "Two mooring towers with huge drooping chains: sail underneath along Z.", center=False, clear=(24, 12), glow=(60, 255, 130))
def chain_arch(m):
    wood = m.part("Timber", WOOD, "Wood", collide=True, fidelity="Default")
    dark = m.part("TimberDark", WOOD_D, "Wood")
    stone = m.part("Stone", STONE, "Rock", collide=True, fidelity="Default")
    iron = m.part("Iron", IRON, "Metal")
    rust = m.part("Rust", RUST, "CorrodedMetal")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    glow = m.part("GlowLanterns", GLOW_GREEN, "Neon")
    for sx in (-1, 1):
        cx = sx * 15.6
        stone.cbox(cx, -1.0, 0, 6.2, 2.4, 5.0, cut=0.5, bevel=0.4)
        stone.cbox(cx + sx * 0.2, 1.4, 0, 5.0, 1.8, 4.4, cut=0.4, bevel=0.35)
        # three piles lashed together, chopped at different heights
        for dx, dz, h, r in ((-0.1, -0.9, 21.0 if sx < 0 else 19.4, 1.35), (1.25, 0.8, 17.6, 1.15), (-1.2, 0.9, 16.0 if sx < 0 else 18.0, 1.1)):
            x = cx + sx * dx
            wood.tube([(x, 2.6, dz), (x - sx * 0.25, h * 0.6, dz * 0.9), (x - sx * 0.35, h - 1.0, dz * 0.8)], [r * 1.1, r, r * 0.92], segs=8, caps=False)
            dark.cyl((x - sx * 0.35, h - 1.0, dz * 0.8), (x - sx * 0.4, h, dz * 0.8), r * 0.95, r * 0.45, segs=8)
        for y in (5.2, 13.6):
            rust.tube([(cx - sx * 0.12 + math.cos(TAU * k / 12) * 2.75, y + 0.15 * math.sin(TAU * k / 6), math.sin(TAU * k / 12) * 2.35) for k in range(12)], 0.5, segs=4, loop=True, up=(0, 1, 0))
        # the ring bolt the chains hang from
        rust.tube([(cx - sx * (2.1 + math.cos(TAU * k / 10) * 0.9), 17.4 + math.sin(TAU * k / 10) * 1.0, -0.9) for k in range(10)], 0.34, segs=5, loop=True)
        # lantern on an iron arm on the outside, facing the front
        ax, ay, az = cx + sx * 1.0, 11.2, -2.2
        beam(iron, (cx, ay, -1.8), (cx, ay + 0.5, -2.3), 0.35, 0.35)
        lathe(glow, (cx, 7.6, -2.35 - 0.6), [(0.55, 0), (0.85, 0.4), (0.85, 1.6), (0.6, 2.0)], 6)
        lathe(iron, (cx, 9.5, -2.95), [(1.15, 0), (0.7, 0.5), (0.12, 1.1), (0.12, 1.6)], 6)
        lathe(iron, (cx, 7.1, -2.95), [(0.5, 0), (0.95, 0.3), (0.95, 0.55)], 6)
        for k in range(3):
            a = TAU * (k + 0.25) / 3
            beam(iron, (cx + math.cos(a) * 0.9, 7.5, -2.95 + math.sin(a) * 0.9), (cx + math.cos(a) * 0.9, 9.6, -2.95 + math.sin(a) * 0.9), 0.16, 0.16)
        for y, l in ((5.0, 3.0), (13.4, 4.4)):
            drape(weed, (cx - sx * 1.2, y, -2.75), l, 0.8)
        blades(weed, (cx + sx * 2.6, 0.2, -2.6), 4, 3.0, 0.7, 0.5)
    # the big chains
    chain(iron, catenary((-13.2, 17.4, -0.9), (13.2, 17.0, -0.9), 3.4, 20), 3.3, 0.5, n=8)
    chain(rust, catenary((-13.4, 14.6, 1.1), (13.4, 18.4, 1.0), 1.7, 20), 2.6, 0.36, n=8, start=1)
    # a broken one dangling down the left tower
    chain(iron, [(-13.3, 16.4, -1.5), (-13.3, 11.8, -1.6), (-13.4, 6.8, -1.7)], 2.3, 0.32, n=6)
    for x, y, l in ((-7.4, 14.6, 2.2), (3.0, 13.4, 1.2), (8.6, 15.0, 2.6)):
        drape(weed, (x, y, -0.9), l, 0.7)


@model("GhostHarbor", (32, 13, 12), "Broken wooden pier; somebody's fishing rod still has a (bony) bite.")
def broken_pier(m):
    pile = m.part("Piles", (98, 88, 84), "Wood", collide=True, fidelity="Default")
    plank = m.part("Planks", WOOD, "WoodPlanks", collide=True, fidelity="Default")
    light = m.part("PlanksPale", WOOD_L, "WoodPlanks")
    rope = m.part("Rope", (186, 164, 118), "Fabric")
    iron = m.part("Iron", IRON, "Metal")
    bone = m.part("Bone", (222, 226, 204), "SmoothPlastic")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    D = 8.0
    rows = [(-14.0, 11.6, 10.4), (-6.8, 9.2, 12.6), (0.4, 11.0, 9.2), (7.4, 6.4, 8.8), (13.6, 2.6, 4.2)]
    for i, (x, h0, h1) in enumerate(rows):
        for z, h in ((-4.6, h0), (4.6, h1)):
            lean = rng.uniform(-0.5, 0.5) + (1.2 if i > 2 else 0)
            pile.tube([(x, -1, z), (x + lean, h - 0.6, z * 0.98)], [1.05, 0.88], segs=8, caps=False)
            pile.cyl((x + lean, h - 0.6, z * 0.98), (x + lean * 1.05, h, z * 0.98), 0.88, 0.5, segs=8)
            if h > D + 1.5:
                rope.tube([(x + lean + math.cos(TAU * k / 8) * 1.06, h - 1.6 + 0.12 * (k % 2), z * 0.98 + math.sin(TAU * k / 8) * 1.06) for k in range(8)], 0.26, segs=4, loop=True, up=(0, 1, 0))
        if i < 3:
            beam(pile, (x + 0.2, D - 1.2, -5.6), (x + 0.2, D - 1.2, 5.6), 1.0, 1.0)
            beam(pile, (x, 1.2, -4.4), (x + 0.2, D - 1.6, 4.4), 0.5, 0.7)
    for z in (-3.2, 3.2):
        beam(pile, (-15.6, D - 0.35, z), (3.4, D - 0.35, z), 0.8, 0.7)
    # long braces on the front side, one hanging loose
    beam(pile, (-13.8, 2.0, -5.4), (-7.0, D - 1.4, -5.4), 0.5, 0.8)
    beam(pile, (-0.2, D - 1.6, -5.5), (-4.6, 1.0, -5.9), 0.5, 0.8)
    # deck boards: gaps, crooked ones, then the end that has caved in
    x = -15.6
    k = 0
    while x < 3.2:
        w = rng.uniform(1.25, 1.7)
        if k not in (4, 9):
            l = 11.4 + rng.uniform(-0.6, 0.6)
            box(light if k % 3 == 1 else plank, (x + w / 2, D + 0.28, rng.uniform(-0.3, 0.3)), (w * 0.93, 0.5, l), (rng.uniform(-1.4, 1.4), rng.uniform(-2.5, 2.5), rng.uniform(-2, 2)))
        x += w
        k += 1
    box(plank, (-9.0, D - 1.0, 2.6), (1.4, 0.5, 6.4), (24, 6, 4))  # a board that fell through
    for i, (px, py, rz, z, l) in enumerate(((4.6, D - 0.7, -24, 0.3, 11.0), (6.2, D - 1.7, -34, -0.6, 10.0), (7.8, D - 3.0, -42, 0.9, 10.6), (9.4, D - 4.5, -44, -0.4, 8.0), (10.9, D - 5.9, -40, 1.4, 9.0), (12.4, 1.1, -30, -1.2, 7.0))):
        box(light if i in (1, 4) else plank, (px, py, z), (1.45, 0.5, l), (rng.uniform(-6, 6), rng.uniform(-9, 9), rz))
    beam(pile, (3.0, D - 0.4, -3.2), (13.6, 0.4, -3.4), 0.8, 0.7)
    beam(pile, (3.0, D - 0.4, 3.2), (12.0, 1.0, 3.6), 0.8, 0.7)
    for px, z, ry in ((15.0, 3.0, 40), (15.4, -3.2, -25)):
        box(light, (px, 0.3, z), (1.4, 0.45, 5.0), (4, ry, 6))
    # fishing rod wedged at the front edge, a fish skeleton on the hook
    a, b, c = Vector((-11.0, D + 0.6, -3.0)), Vector((-10.8, D + 3.4, -5.0)), Vector((-10.4, D + 4.6, -6.6))
    light.tube([a, b, c], [0.22, 0.16, 0.08], segs=5)
    pipe(iron, tuple(a.lerp(b, 0.3) - Vector((0.35, 0, 0))), tuple(a.lerp(b, 0.3) + Vector((0.35, 0, 0))), 0.45, 0.45, n=7)
    f = Vector((-10.4, D - 2.0, -6.6))
    beam(rope, c, f + Vector((0, 1.6, 0)), 0.09, 0.09)
    fish_bones(bone, lambda u, v, w: (f.x + v, f.y - u + 0.2, f.z + w), 1.45)
    # coil of rope and an iron bollard
    for j in range(2):
        rope.tube([(-3.4 + math.cos(TAU * k / 10) * (1.3 - j * 0.25), D + 0.8 + j * 0.42, 2.6 + math.sin(TAU * k / 10) * (1.3 - j * 0.25)) for k in range(10)], 0.28, segs=4, loop=True, up=(0, 1, 0))
    lathe(iron, (-3.0, D + 0.5, -3.6), [(0.7, 0), (0.5, 0.3), (0.5, 1.2), (0.95, 1.5), (0.8, 1.9)], 8)
    for x, z, l in ((-14.6, -5.8, 4.0), (-7.8, -5.9, 5.0), (-2.2, -5.8, 3.4), (2.2, -5.5, 5.0), (-11.0, 5.9, 4.5), (0.0, 5.9, 4.0)):
        drape(weed, (x, D + 0.2, z), l, 0.8)
    for x, z in ((-13.0, -5.8), (0.8, -5.9), (8.6, 5.2)):
        blades(weed, (x, 0, z), 5, 3.0, 0.8, 0.5)


def fish_bones(part, at, s, thick=0.16, eye=None):
    """Fish skeleton relief: head to +u, about 3 * s long. at(u, v, w) -> point."""
    head = [(1.6, 0.02), (1.3, 0.42), (0.85, 0.55), (0.6, 0.35), (0.6, -0.35), (0.85, -0.55), (1.3, -0.4), (1.62, -0.16), (1.25, -0.1)]
    extrude(part, [(u * s, v * s) for u, v in head], -thick, thick, at)
    extrude(part, [(0.65 * s, 0.08 * s), (0.65 * s, -0.08 * s), (-1.1 * s, -0.06 * s), (-1.1 * s, 0.06 * s)], -thick, thick, at)
    for k, h in enumerate((0.5, 0.46, 0.38, 0.28)):
        u = 0.32 - k * 0.36
        extrude(part, [(u * s, h * s), ((u + 0.13) * s, h * s), ((u + 0.13 + 0.12) * s, 0), ((u + 0.13) * s, -h * s), (u * s, -h * s), ((u + 0.12) * s, 0)], -thick, thick, at)
    extrude(part, [(-1.0 * s, 0.0), (-1.65 * s, 0.5 * s), (-1.4 * s, 0.0), (-1.65 * s, -0.5 * s)], -thick, thick, at)


@model("GhostHarbor", (11, 6, 7), "Sailors' graves: fish-bone stone, stone anchor, ship's wheel and ghost candles.", glow=(60, 255, 130))
def gravestones(m):
    stone = m.part("Stone", STONE, "Rock")
    pale = m.part("StonePale", (176, 184, 176), "Rock")
    dark = m.part("Carving", (48, 56, 60), "Rock")
    dirt = m.part("Dirt", (80, 72, 62), "Ground")
    moss = m.part("Moss", MOSS, "SmoothPlastic")
    glow = m.part("GlowCandles", GLOW_GREEN, "Neon")

    def slab(part, pts, th, at):
        extrude(part, pts, -th / 2, th / 2, at)

    def frame(x, z, ry, rz, rx=0):
        r = rot(rx, ry, rz)
        return lambda u, v, w: tuple(r @ Vector((u, v, w)) + Vector((x, 0, z)))
    # 1 tall round-topped stone with a fish skeleton
    f = frame(-2.7, 0.6, 8, 4)
    slab(stone, [(-1.55, -1), (1.55, -1), (1.5, 3.9), (1.15, 4.9), (0.45, 5.5), (-0.45, 5.5), (-1.15, 4.9), (-1.5, 3.9)], 1.0, f)
    fish_bones(dark, lambda u, v, w: f(-v * 1.0, 3.1 + u, -0.52 + w * 0.6), 0.95)
    # 2 anchor of stone
    f2 = frame(1.3, 1.4, -10, -5)
    an = [(-0.32, 0.9), (-0.32, 3.3), (-1.2, 3.3), (-1.2, 3.85), (-0.32, 3.85), (-0.5, 4.35), (0, 4.85), (0.5, 4.35), (0.32, 3.85), (1.2, 3.85), (1.2, 3.3), (0.32, 3.3), (0.32, 0.9),
          (1.0, 1.25), (1.2, 1.9), (0.85, 1.9), (1.6, 2.7), (2.05, 1.8), (1.75, 1.8), (1.35, 0.55), (0, -0.2), (-1.35, 0.55), (-1.75, 1.8), (-2.05, 1.8), (-1.6, 2.7), (-0.85, 1.9), (-1.2, 1.9), (-1.0, 1.25)]
    slab(pale, [(u, v + 0.5) for u, v in an], 0.7, f2)
    box(stone, (1.3, 0.1, 1.4), (3.4, 1.2, 1.7), (0, 10, -3), taper=0.85)
    # 3 ship's wheel stone, sunk and leaning
    f3 = frame(4.1, -0.7, -22, -13, 6)
    slab(stone, [(-0.9, -1), (0.9, -1), (0.7, 1.5), (-0.7, 1.5)], 0.8, f3)
    slab(stone, [(math.cos(TAU * k / 16) * (1.75 if k % 2 == 0 else 1.32), 2.7 + math.sin(TAU * k / 16) * (1.75 if k % 2 == 0 else 1.32)) for k in range(16)], 0.7, f3)
    slab(dark, [(math.cos(TAU * k / 8) * 0.95, 2.7 + math.sin(TAU * k / 8) * 0.95) for k in range(8)], 0.76, f3)
    for k in range(2):
        a = math.pi / 4 + math.pi / 2 * k
        d, s = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
        slab(stone, [tuple(Vector((0, 2.7)) + d * 1.1 * i + s * 0.16 * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 0.86, f3)
    # 4 small broken one at the front
    f4 = frame(-5.0, -0.2, 34, 14)
    slab(pale, [(-0.9, -1), (0.9, -1), (0.85, 1.2), (0.4, 1.9), (0.1, 1.4), (-0.4, 1.7), (-0.85, 0.9)], 0.7, f4)
    # graves: low mounds, moss, candles
    for x, z, r in ((-2.5, -1.6, 1.9), (1.4, -1.2, 1.8)):
        rock(dirt, (x, -0.35, z), r, (0.85, 0.5, 1.25), 0.08, 2, floor=-1.0)
    for x, z, h in ((-1.0, -0.6, 1.15), (-0.4, -1.1, 0.7), (2.9, -1.9, 0.9)):
        lathe(pale, (x, -0.1, z), [(0.4, 0), (0.28, 0.12), (0.26, h)], 5)
        lathe(glow, (x, h - 0.1, z), [(0.08, 0), (0.24, 0.25), (0.02, 0.85)], 5)
    box(moss, (-2.75, 5.35, 0.62), (1.5, 0.45, 1.15), (0, 8, 4), jitter=0.15)
    drape(moss, (-3.75, 4.6, 0.0), 2.2, 0.45)
    drape(moss, (2.6, 4.3, 0.95), 1.8, 0.4)
    for x, z in ((3.0, 0.4), (-4.4, -1.2), (5.0, -1.4)):
        blades(moss, (x, 0, z), 3, 1.7, 0.5, 0.35)


@model("GhostHarbor", (4, 14, 4), "Crooked post with a ghost flame in a lantern; the flame has a face.", glow=(60, 255, 130))
def ghost_lantern(m):
    wood = m.part("Post", WOOD, "Wood", collide=True, fidelity="Box")
    iron = m.part("Iron", IRON, "Metal")
    glow = m.part("GlowLantern", GLOW_GREEN, "Neon")
    dark = m.part("Face", (16, 44, 32), "SmoothPlastic")
    stone = m.part("Rock", STONE_D, "Rock")
    weed = m.part("Weed", MOSS, "SmoothPlastic")
    wood.tube([(-0.9, -1, 0.5), (-1.15, 4.0, 0.5), (-0.85, 8.4, 0.5), (-1.25, 13.0, 0.5)], [0.62, 0.55, 0.5, 0.4], segs=7)
    pipe(iron, (-1.1, 3.0, 0.5), (-1.12, 3.6, 0.5), 0.74, 0.74, n=8)
    pipe(iron, (-1.02, 10.7, 0.5), (-1.06, 11.3, 0.5), 0.62, 0.62, n=8)
    wood.cyl((-1.25, 13.0, 0.5), (-1.3, 13.7, 0.5), 0.55, 0.05, segs=6)
    iron.tube([(-1.1, 11.0, 0.5), (-0.5, 12.6, 0.3), (0.5, 13.0, 0.0), (1.0, 12.4, -0.2), (0.8, 11.9, -0.2)], [0.24, 0.24, 0.22, 0.18, 0.12], segs=5)
    beam(iron, (-1.0, 9.6, 0.45), (0.2, 12.5, 0.1), 0.2, 0.26)
    # lantern: tall enough to read from far away
    X, Y, Z = 0.75, 7.6, -0.25
    iron.tube([(X, 11.95, Z), (X + 0.22, 11.6, Z), (X, 11.3, Z), (X - 0.22, 11.6, Z)], 0.09, segs=4, loop=True)
    lathe(iron, (X, Y + 2.9, Z), [(1.45, 0), (1.35, 0.25), (0.5, 0.75), (0.12, 1.0)], 6)
    lathe(iron, (X, Y - 0.5, Z), [(0.35, -0.45), (0.8, 0), (1.35, 0.25), (1.35, 0.5)], 6)
    for k in range(6):
        a = TAU * k / 6
        beam(iron, (X + math.cos(a) * 1.18, Y, Z + math.sin(a) * 1.18), (X + math.cos(a) * 1.18, Y + 2.95, Z + math.sin(a) * 1.18), 0.17, 0.17)
    lathe(glow, (X, Y, Z), [(0.55, 0), (0.92, 0.55), (0.98, 1.25), (0.72, 1.9), (0.3, 2.45), (0.05, 2.85)], 8)
    for sx in (-1, 1):  # eyes and a small open mouth between the bars
        dark.ico((X + sx * 0.32, Y + 1.42, Z - 0.88), 0.25, 1, scale=(0.85, 1.35, 0.5))
    dark.ico((X, Y + 0.72, Z - 0.92), 0.24, 1, scale=(1.1, 0.75, 0.5))
    for c, r in (((-1.2, 0.1, -0.4), 0.9), ((-0.3, 0.0, 0.9), 0.85), ((-0.2, 0.0, -0.6), 0.7)):
        rock(stone, c, r, (1.1, 0.7, 1), 0.2, 2, floor=-1.0)
    drape(weed, (-1.1, 10.7, -0.15), 3.6, 0.45)
    blades(weed, (0.8, 0, -0.9), 4, 2.0, 0.5, 0.34)


@model("GhostHarbor", (14, 17, 12), "Dead black coral with glowing tips.", glow=(60, 255, 130))
def dead_coral(m):
    black = m.part("Branches", (52, 44, 60), "Rock", collide=False)
    pale = m.part("Rock", STONE_D, "Rock")
    glow = m.part("GlowTips", GLOW_GREEN, "Neon")
    weed = m.part("Weed", (96, 116, 92), "Fabric")
    tips = []
    # gnarled trunk that splits into crooked claws
    trunk = [(0.4, -0.8, 0), (-0.5, 2.0, 0.2), (0.4, 4.4, -0.2), (-0.1, 6.2, 0)]
    black.tube(trunk, [1.7, 1.15, 1.0, 0.9], segs=7)
    for k in range(6):  # roots
        a = TAU * k / 6 + 0.3
        black.tube([(math.cos(a) * 0.5, 1.6, math.sin(a) * 0.5), (math.cos(a) * 1.8, 0.7, math.sin(a) * 1.8), (math.cos(a) * 3.2, -0.6, math.sin(a) * 3.0)], [0.75, 0.55, 0.2], segs=5)

    def limb(a, d, l, r, depth):
        """Bent branch: goes outwards, then hooks upwards like a finger."""
        a, d = Vector(a), Vector(d).normalized()
        b = a + d * l * 0.45
        up = (d * 0.75 + Vector((rng.uniform(-0.25, 0.25), 0.75, rng.uniform(-0.25, 0.25)))).normalized()
        c = b + up * l * 0.35
        e = c + (up + Vector((-d.x * 0.35, 0.5, -d.z * 0.35))).normalized() * l * 0.35
        black.tube([a, b, c, e], [r, r * 0.8, r * 0.66, r * (0.5 if depth else 0.28)], segs=5 if r > 0.4 else 4, caps=depth == 0)
        if depth == 0:
            tips.append((e, r))
            return
        for s in (-1, 1):
            side = Vector((-d.z, 0, d.x)) * s
            limb(c if s < 0 else e, (d * 0.55 + side * rng.uniform(0.55, 0.9) + Vector((0, rng.uniform(0.2, 0.5), 0))), l * rng.uniform(0.62, 0.78), r * 0.6, depth - 1)
    for a, up, l, y in ((195, 0.12, 6.0, 3.9), (-12, 0.2, 6.0, 5.0), (100, 0.35, 5.2, 5.4), (262, 0.45, 5.4, 5.3), (325, 1.3, 4.6, 5.8)):
        q = math.radians(a)
        limb((0, y, 0), (math.cos(q), up, math.sin(q) * 0.85), l, 0.62, 2)
    for e, r in tips:
        glow.ico(tuple(e), 0.36, 1, scale=(1, 1.6, 1))
    for c, r in (((1.6, 0.0, -1.7), 1.2), ((-2.0, 0.0, -0.9), 1.0)):
        rock(pale, c, r, (1.2, 0.7, 1), 0.2, 1, floor=-1.0)
    for i in (1, 6, 11, 16):  # rags of old net
        if i < len(tips):
            e = tips[i][0]
            drape(weed, (e.x * 0.7, e.y - 2.2, e.z * 0.7), 2.6, 0.5)


@model("GhostHarbor", (9, 4, 8), "Fallen ship's cannon with a pile of cannonballs.")
def cannon_pile(m):
    iron = m.part("Iron", (88, 94, 106), "Metal", collide=False)
    rust = m.part("Rust", RUST, "CorrodedMetal")
    wood = m.part("Carriage", WOOD, "WoodPlanks")
    dark = m.part("Dark", (22, 24, 30), "SmoothPlastic")
    weed = m.part("Weed", MOSS, "SmoothPlastic")

    def ball(part, c, r):
        lathe(part, c, [(r * 0.5, -r * 0.86), (r * 0.97, -r * 0.25), (r * 0.9, r * 0.45), (r * 0.42, r * 0.9)], 7)

    # barrel, muzzle to the front left
    with moved(m, xform((0, 0, 0), (-76, 62, 0), (1.3, 1.95, 1.5))):
        loft(iron, [ring((0, y, 0), r, 9) for y, r in ((-1.7, 0.75), (-1.2, 1.12), (1.2, 1.0), (4.2, 0.74), (4.6, 0.98), (5.1, 0.92))], True, False)
        for y, r in ((-0.7, 1.24), (1.3, 1.12), (3.0, 0.95)):
            rust.cyl((0, y, 0), (0, y + 0.42, 0), r, r, segs=9)
        dark.cyl((0, 4.75, 0), (0, 5.02, 0), 0.72, 0.72, segs=8)
        ball(rust, (0, -2.1, 0), 0.5)
        pipe(iron, (-1.9, 1.0, 0), (1.9, 1.0, 0), 0.34, 0.34, n=6)
    # carriage: two stepped cheeks, one wheel off
    with moved(m, xform((0, 0, 0), (0, 62, 3), (1.4, 0, 1.45))):
        for sx in (-1, 1):
            extrude(wood, [(-2.6, 0.55), (2.0, 0.55), (2.0, 2.2), (0.8, 2.3), (0.6, 1.7), (-0.8, 1.7), (-1.0, 1.2), (-2.4, 1.1)], -0.22, 0.22, lambda u, v, w, sx=sx: (sx * 1.35 + w, v, -u))
        box(wood, (0, 0.8, -1.3), (2.6, 0.5, 0.6))
        box(wood, (0, 0.8, 1.8), (2.6, 0.5, 0.6))
        for sx, z in ((-1, -1.3), (1, -1.3), (-1, 1.8)):
            pipe(wood, (sx * 1.6, 0.55, z), (sx * 2.1, 0.55, z), 0.72, 0.72, n=8)
    pipe(wood, (3.4, 0.12, -2.0), (3.5, 0.5, -1.8), 0.74, 0.74, n=8)
    # cannonballs
    for x, y, z in ((-1.6, 0.62, -2.2), (-3.0, 0.62, -2.5), (-2.1, 0.62, -3.5), (-2.25, 1.68, -2.75), (0.4, 0.55, -3.4)):
        ball(iron if (x, z) != (-2.1, -3.5) else rust, (x, y, z), 0.74)
    blades(weed, (-3.8, 0, -1.4), 4, 1.9, 0.5, 0.35)
    blades(weed, (4.0, 0, 0.6), 4, 2.2, 0.5, 0.35)
    drape(weed, (-0.4, 2.7, -0.7), 1.7, 0.45)


# @@END@@
# ==========================================================================================
# build, checks, export
# ==========================================================================================
def tri_limit(size):
    return 4500 if max(size) > 25 else 2200 if max(size) > 12 else 900


def build_all():
    for b in BUILDERS:
        if ONLY and b["name"] not in ONLY:
            continue
        seed = sum(ord(c) * (i + 3) for i, c in enumerate(b["name"]))
        rng.seed(seed)
        lm.rng.seed(seed)
        bm.rng.seed(seed)
        m = bm.Model(b["name"], b["note"])
        b["fn"](m)
        finish(m, b)


def cut_below(p, y):
    """Drops everything buried deeper than y: nobody sees it and it only costs triangles."""
    import bmesh
    if p.closed:
        faces = [f for f in p.closed if f.is_valid]
        bmesh.ops.recalc_face_normals(p.bm, faces=faces)
        todo = set(faces)
        while todo:  # ragged shapes can come out inside-out: check every island by its volume
            isle, stack = [], [todo.pop()]
            while stack:
                f = stack.pop()
                isle.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g in todo:
                            todo.discard(g)
                            stack.append(g)
            c = sum((f.calc_center_median() for f in isle), Vector()) / len(isle)
            if sum((f.calc_center_median() - c).dot(f.normal) * f.calc_area() for f in isle) < 0:
                for f in isle:
                    f.normal_flip()
        p.closed = []
    if any(v.co.z < y - 0.01 for v in p.bm.verts):
        bmesh.ops.bisect_plane(p.bm, geom=list(p.bm.verts) + list(p.bm.edges) + list(p.bm.faces), plane_co=(0, 0, y), plane_no=(0, 0, 1), clear_inner=True)


def finish(m, b):
    for p in m.parts:
        cut_below(p, -1.0)
    mins, maxs = [1e9] * 3, [-1e9] * 3
    for p in m.parts:
        for v in p.bm.verts:
            q = bm.B2R(v.co)
            for a in range(3):
                mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
    # x / z centred on the origin (unless the gap must stay in the middle); y = 0 stays the floor
    off = [0.0, 0.0, 0.0]
    if b["center"]:
        off = [-(mins[0] + maxs[0]) / 2, 0.0, -(mins[2] + maxs[2]) / 2]
        for p in m.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                v.co = bm.R2B(q[0] + off[0], q[1], q[2] + off[2])
    mins, maxs = [mins[a] + off[a] for a in range(3)], [maxs[a] + off[a] for a in range(3)]
    empty = bpy.data.objects.new(m.name, None)
    bpy.context.scene.collection.objects.link(empty)
    parts = {}
    for p in m.parts:
        smooth = p.extra.pop("smooth", False)
        obj = p.finish(empty)
        for poly in obj.data.polygons:
            poly.use_smooth = smooth
        parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency, "collide": p.collide,
                           "fidelity": p.fidelity, "smooth": smooth, "tris": sum(len(f.vertices) - 2 for f in obj.data.polygons)}
        preview_material(obj, p)
    size = [maxs[0] - mins[0], maxs[1], maxs[2] - mins[2]]
    tris = sum(d["tris"] for d in parts.values())
    warn = []
    for a, ax in enumerate("WHD"):
        if abs(size[a] - b["size"][a]) > max(0.35, b["size"][a] * 0.15):
            warn.append(f"{ax} {size[a]:.1f} wanted {b['size'][a]}")
    if tris > tri_limit(b["size"]):
        warn.append(f"TRIS over {tri_limit(b['size'])}")
    if len(parts) > 7:
        warn.append("PARTS")
    for s, d in parts.items():
        if not d["tris"]:
            warn.append("EMPTY " + s)
        if (d["material"] == "Neon") != s.startswith("Glow") or d["material"] == "Glass":
            warn.append("MATERIAL " + s)
    if b["clear"]:
        hit = blocked(empty, b["clear"])
        if hit:
            warn.append(f"BLOCKED by {hit}")
    print("ITEM", m.name, "x".join(f"{s:.1f}" for s in size), "low", round(mins[1], 2), "tris", tris, {s: d["tris"] for s, d in parts.items()}, "!! " + "; ".join(warn) if warn else "ok")
    info = {"id": m.name, "note": m.note, "zone": b["zone"]}
    if b["clear"]:
        info["clear"] = list(b["clear"][:2])
    glows = [s for s in parts if s.startswith("Glow")]
    if glows:
        info["glow"] = {"parts": glows, "color": list(b["glow"] or parts[glows[0]]["color"])}
    ITEMS.append({"name": m.name, "zone": b["zone"], "empty": empty, "min": mins, "max": maxs, "size": size, "tris": tris, "warn": warn,
                  "manifest": {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts, **info}})


def blocked(empty, clear):
    """Shoots rays along Z through the promised opening (top corners may be rounded); returns the parts in the way."""
    from mathutils.bvhtree import BVHTree
    w, h = clear[:2]
    bad = {}
    for o in empty.children:
        if o.name.split("__")[1] in ("Weed", "Moss"):
            continue
        t = BVHTree.FromPolygons([v.co for v in o.data.vertices], [list(p.vertices) for p in o.data.polygons])
        for i in range(29):
            for j in range(25):
                x, y = -w / 2 + w * i / 28, 0.7 + (h - 0.7) * j / 24
                if len(clear) > 2 and y > clear[2] and (x / (w / 2)) ** 2 + ((y - clear[2]) / (h - clear[2])) ** 2 > 1:
                    continue
                hit = t.ray_cast(bm.R2B(x, y, -100), bm.R2B(0, 0, 1))
                if hit[0]:
                    bad.setdefault(o.name.split("__")[1], []).append((round(x, 1), round(y, 1), round(bm.B2R(hit[0])[2], 1)))
    return {k: (len(v), v[0]) for k, v in bad.items()}


def export():
    models_dir = os.path.join(ROOT, "models")
    x = 0.0
    for it in ITEMS:
        it["empty"].location = bm.R2B(x - it["min"][0], 0, 0)
        x += it["max"][0] - it["min"][0] + 6
    keep = {ob for it in ITEMS for ob in (it["empty"], *it["empty"].children)}
    for ob in bpy.context.scene.objects:
        ob.select_set(ob in keep)
    # plain colours in the file: the preview's node materials would only confuse the importer
    glb = os.path.join(models_dir, KIT + ".glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    man = os.path.join(models_dir, KIT + "_manifest.json")
    with open(man, "w") as fh:
        json.dump({"version": 1, "models": {it["name"]: it["manifest"] for it in ITEMS}}, fh, indent=1)
    print("EXPORTED", glb, os.path.getsize(glb), "models", len(ITEMS), "tris", sum(it["tris"] for it in ITEMS))


# ==========================================================================================
# previews: Eevee, one-sided faces like in Roblox, zone light, zone floor, 5-stud person
# ==========================================================================================
FOG = {}


def preview_material(obj, p):
    mat = obj.data.materials[0]
    mat.use_backface_culling = True
    if p.transparency:
        mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    col = [bm.srgb_to_lin(c) for c in p.color]
    bsdf.inputs["Roughness"].default_value = 0.35 if p.material == "Foil" else 0.85
    bsdf.inputs["Specular IOR Level"].default_value = 0.6 if p.material == "Foil" else 0.15
    bsdf.inputs["Alpha"].default_value = 1 - p.transparency
    if p.material == "Neon":
        bsdf.inputs["Emission Color"].default_value = (*col, 1)
        bsdf.inputs["Emission Strength"].default_value = 1.25
        bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)


def add_fog(near, far, amount):
    """Water haze: every material fades to the water colour with distance (only for the scene pictures)."""
    for mat in bpy.data.materials:
        if not mat.node_tree or "Fog" in mat.node_tree.nodes:
            continue
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out or not out.inputs["Surface"].links:
            continue
        src = out.inputs["Surface"].links[0].from_socket
        cam, rng_, em, mix = (nt.nodes.new(t) for t in ("ShaderNodeCameraData", "ShaderNodeMapRange", "ShaderNodeEmission", "ShaderNodeMixShader"))
        em.name = "Fog"
        rng_.name = "FogRange"
        nt.links.new(cam.outputs["View Distance"], rng_.inputs["Value"])
        nt.links.new(rng_.outputs["Result"], mix.inputs["Fac"])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    for mat in bpy.data.materials:
        if mat.node_tree and "Fog" in mat.node_tree.nodes:
            r = mat.node_tree.nodes["FogRange"]
            r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = near, far
            r.inputs["To Max"].default_value = amount
            mat.node_tree.nodes["Fog"].inputs["Color"].default_value = (*FOG["color"], 1)


def strip_fog():
    for mat in bpy.data.materials:
        if mat.node_tree and "Fog" in mat.node_tree.nodes:
            nt = mat.node_tree
            mix = nt.nodes["Fog"].outputs["Emission"].links[0].to_node
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            nt.links.new(mix.inputs[1].links[0].from_socket, out.inputs["Surface"])
            for n in [n for n in nt.nodes if n.type in ("CAMERA", "MAP_RANGE", "EMISSION", "MIX_SHADER")]:
                nt.nodes.remove(n)


def simple_mat(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*[bm.srgb_to_lin(c) for c in color], 1)
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.0
    return mat


class Studio:
    def __init__(self):
        sc = self.sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"
        sc.view_settings.view_transform = "Standard"
        sc.eevee.taa_render_samples = 12 if QUICK else 32
        sc.eevee.use_shadows = True
        sc.eevee.use_raytracing = False
        sc.render.image_settings.file_format = "PNG"
        sc.world = bpy.data.worlds.new("Water")
        sc.world.use_nodes = True
        nt = sc.world.node_tree
        # the water colour behind everything, but a softer grey-blue light on the models
        bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
        out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
        self.sky, self.fill = bg, nt.nodes.new("ShaderNodeBackground")
        lp, mix = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(self.fill.outputs["Background"], mix.inputs[1])
        nt.links.new(self.sky.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.angle = 0.05
        self.sun = bpy.data.objects.new("Sun", sun)
        sc.collection.objects.link(self.sun)
        self.sun.rotation_euler = (-bm.R2B(-0.55, 1.0, -0.75)).to_track_quat("-Z", "Y").to_euler()
        rim = bpy.data.lights.new("Rim", "SUN")
        rim.use_shadow = False
        self.rim = bpy.data.objects.new("Rim", rim)
        sc.collection.objects.link(self.rim)
        self.rim.rotation_euler = (-bm.R2B(0.9, 0.35, 0.3)).to_track_quat("-Z", "Y").to_euler()
        self.cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        self.cam.data.clip_end = 5000
        sc.collection.objects.link(self.cam)
        sc.camera = self.cam
        me = bpy.data.meshes.new("Floor")
        me.from_pydata([(-3000, -3000, 0), (3000, -3000, 0), (3000, 3000, 0), (-3000, 3000, 0)], [], [(0, 1, 2, 3)])
        self.floor = bpy.data.objects.new("Floor", me)
        sc.collection.objects.link(self.floor)
        me = bpy.data.meshes.new("Person")
        g = bm.Model("PersonProp").part("Block", (250, 200, 60))
        bm.MODELS.pop()
        g.cbox(0, 0, 0, 1.0, 2.0, 1.0, cut=0.05, bevel=0)
        g.cbox(0, 2.0, 0, 2.0, 1.9, 1.0, cut=0.05, bevel=0.05)
        g.cbox(0, 3.9, 0, 1.1, 1.1, 1.1, cut=0.15, bevel=0.1)
        self.person = g.finish(None)
        self.copies = []

    def zone(self, name):
        z = ZONES[name]
        water = [bm.srgb_to_lin(c) for c in z["water"]]
        FOG["color"] = water
        self.sky.inputs["Color"].default_value = (*water, 1)
        g = [0.55 * w + 0.45 * 0.5 for w in water]
        k = z["amb"]
        self.fill.inputs["Color"].default_value = (g[0], g[1], g[2], 1)
        self.fill.inputs["Strength"].default_value = k
        self.sun.data.energy, self.sun.data.color = z["power"], z["sun"]
        self.rim.data.energy, self.rim.data.color = 0.7, tuple(0.4 + 0.6 * w for w in water)
        self.floor.data.materials.clear()
        self.floor.data.materials.append(simple_mat("Floor_" + name, z["floor"]))

    def hide_models(self, hidden=True):
        for it in ITEMS:
            for ob in it["empty"].children:
                ob.hide_render = hidden

    def place(self, name, x, z, yaw=0.0, y=0.0):
        it = next(i for i in ITEMS if i["name"] == name)
        e = bpy.data.objects.new("P_" + name, None)
        self.sc.collection.objects.link(e)
        self.copies.append(e)
        for ch in it["empty"].children:
            c = ch.copy()
            self.sc.collection.objects.link(c)
            c.parent, c.hide_render = e, False
            self.copies.append(c)
        e.location = bm.R2B(x, y, z)
        e.rotation_euler = (0, 0, math.radians(yaw))
        return e

    def clear(self):
        for o in self.copies:
            bpy.data.objects.remove(o)
        self.copies = []

    def shoot(self, frm, to, lens, path, w, h):
        self.cam.data.type = "PERSP"
        self.cam.location = bm.R2B(*frm)
        self.cam.rotation_euler = (bm.R2B(*to) - self.cam.location).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = lens
        self.sc.render.resolution_x, self.sc.render.resolution_y = w, h
        self.sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def portrait(self, it, path, w, h, view=(-0.5, 0.17, -1.0), pad=1.06):
        """One piece filling the picture, person block beside it."""
        self.clear()
        self.place(it["name"], 0, 0)
        mn, mx = it["min"], it["max"]
        self.person.location = bm.R2B(mn[0] - 1.6 if view[0] < 0 else mx[0] + 1.6, 0, mn[2] + min(2.0, (mx[2] - mn[2]) / 3))
        d = Vector(view).normalized()
        lens = 50
        fov = 2 * math.atan(18 / lens)
        pts = [Vector((x, y, z)) for x in (mn[0] - 2.6 if view[0] < 0 else mn[0], mx[0] if view[0] < 0 else mx[0] + 2.6) for y in (0, mx[1]) for z in (mn[2], mx[2])]
        c = sum(pts, Vector()) / 8
        f = -d
        right = f.cross(Vector((0, 1, 0))).normalized()
        up = right.cross(f)
        for _ in range(3):  # fit the box in perspective
            dist = 0
            tw, th = math.tan(fov / 2), math.tan(fov / 2) * h / w
            if h > w:
                tw, th = math.tan(fov / 2) * w / h, math.tan(fov / 2)
            for q in pts:
                r = q - c
                dist = max(dist, abs(r.dot(right)) * pad / tw - r.dot(f), abs(r.dot(up)) * pad / th - r.dot(f))
            cam = c - f * dist
            us = [((q - cam).dot(up) / (q - cam).dot(f)) for q in pts]
            rs = [((q - cam).dot(right) / (q - cam).dot(f)) for q in pts]
            c = c + up * ((min(us) + max(us)) / 2 * dist) + right * ((min(rs) + max(rs)) / 2 * dist)
        cam = c - f * dist
        self.shoot(tuple(cam), tuple(c), lens, path, w, h)
        self.person.location = (0, 0, -500)


def read_png(path):
    import numpy as np
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def write_png(path, a):
    h, w = a.shape[:2]
    img = bpy.data.images.new("Sheet", w, h)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


def contact_sheet(st, names, cols, w, h, path, tmp, view=None):
    import numpy as np
    rows = math.ceil(len(names) / cols)
    out = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
    out[..., 3] = 1
    for i, n in enumerate(names):
        it = next(k for k in ITEMS if k["name"] == n)
        f = os.path.join(tmp, "tile.png")
        st.zone(it["zone"])
        v = (0.7, 0.35, 1.0) if view == "back" else (view or {}).get(n)
        st.portrait(it, f, w - 6, h - 6, **({"view": v} if v else {}))
        r, c = rows - 1 - i // cols, i % cols
        out[r * h + 3:(r + 1) * h - 3, c * w + 3:(c + 1) * w - 3] = read_png(f)
    write_png(path, out)
    print("SHEET", path)


SHEETS = [
    ("SunkenCity_Big", 2, 900, 700, ["Temple", "CityGate", "Aqueduct", "GoldDome"], None),
    ("SunkenCity_Small", 4, 560, 700, ["SeaKingStatue", "Column", "BrokenColumn", "RuneObelisk", "FallenColumn", "Amphoras", "Mosaic"], {"Mosaic": (-0.12, 1.1, -1.0)}),
    ("GhostHarbor_Big", 2, 900, 700, ["GhostShip", "SkullRock", "ChainArch", "BrokenPier"], None),
    ("GhostHarbor_Small", 3, 700, 700, ["LeaningLighthouse", "GiantAnchor", "GhostLantern", "DeadCoral", "Gravestones", "CannonPile"], {"GhostLantern": (-0.12, 0.1, -1.0)}),
    ("Backs", 4, 560, 480, ["Temple", "CityGate", "SeaKingStatue", "GoldDome", "GhostShip", "LeaningLighthouse", "SkullRock", "BrokenPier"], "back"),
]
SCENES = {
    "SunkenCity": {
        "cam": ((-20, 10, -106), (2, 15, 0), 27), "person": (-8, -72),
        "at": [("CityGate", 2, -22, 0), ("Temple", 8, 62, 0), ("SeaKingStatue", -40, -20, -14), ("GoldDome", 48, -8, 20), ("Aqueduct", -66, 44, -28), ("Aqueduct", 78, 60, 24),
               ("Mosaic", 6, 18, 0), ("Column", -17, 0, 0), ("Column", 27, 4, 30), ("BrokenColumn", -18, 26, 0), ("BrokenColumn", 29, -42, 40), ("RuneObelisk", -27, -47, 8),
               ("RuneObelisk", 20, -50, -8), ("FallenColumn", -36, -58, 24), ("Amphoras", 8, -66, 10), ("Column", -52, 4, 10), ("Column", -30, 40, 0), ("Column", 36, 36, 0)]},
    "GhostHarbor": {
        "cam": ((-14, 9, -112), (2, 14, 0), 27), "person": (-6, -78),
        "at": [("GhostShip", 6, 22, -8), ("SkullRock", -46, -18, -22), ("LeaningLighthouse", 56, -6, 14), ("ChainArch", 14, -36, 6), ("BrokenPier", 44, -44, -20),
               ("GiantAnchor", -22, -48, 10), ("DeadCoral", -40, -56, 0), ("Gravestones", -14, -68, -6), ("GhostLantern", 3, -62, 0), ("GhostLantern", 26, -66, 160), ("CannonPile", 14, -72, 20),
               ("DeadCoral", 72, -30, 80), ("DeadCoral", -66, 10, 40), ("GiantAnchor", 84, 30, -30)]},
}


def final_previews(st, out, tmp):
    names = {it["name"]: it for it in ITEMS}
    for title, cols, w, h, items, views in SHEETS:
        items = [n for n in items if n in names]
        if items:
            st.zone(names[items[0]]["zone"])
            contact_sheet(st, items, cols, w, h, os.path.join(out, f"{KIT}_{title}.png"), tmp, views)
    st.clear()
    st.person.location = (0, 0, -500)
    st.sc.eevee.taa_render_samples = 48
    for zone, sc in SCENES.items():
        st.zone(zone)
        add_fog(55, 330, 0.88)
        st.clear()
        for n, x, z, yaw in sc["at"]:
            if n in names:
                st.place(n, x, z, yaw)
        st.person.location = bm.R2B(sc["person"][0], 0, sc["person"][1])
        frm, to, lens = sc["cam"]
        st.shoot(frm, to, lens, os.path.join(out, f"{KIT}_{zone}_Scene.png"), 1800, 1000)
        print("SCENE", zone)


def main():
    import tempfile
    bm.clear_scene()
    build_all()
    out = OPT.get("out") or os.path.join(ROOT, "previews")
    tmp = OPT.get("out") or tempfile.mkdtemp()
    os.makedirs(out, exist_ok=True)
    if not QUICK:
        export()
    for it in ITEMS:
        it["empty"].location = (0, 0, 0)
    st = Studio()
    st.hide_models()
    st.person.location = (0, 0, -500)
    if QUICK and "sheets" in ARGS:  # the final pictures, but in the out folder and without an export
        final_previews(st, out, tmp)
        return
    if QUICK:
        views = {"front": (-0.5, 0.17, -1.0), "back": (0.7, 0.45, 1.0), "face": (0, 0.12, -1), "top": (-0.3, 1.2, -0.8), "side": (-1.0, 0.2, -0.15), "right": (0.7, 0.3, -1.0)}
        for it in ITEMS:
            st.zone(it["zone"])
            for v in OPT.get("views", "front").split(","):
                f = os.path.join(out, f"{it['name']}_{v}.png")
                s = int(OPT.get("res", "900"))
                st.portrait(it, f, s, int(s * (0.8 if it["size"][0] > it["size"][1] * 0.8 else 1.25)), views[v])
        return
    final_previews(st, out, tmp)
    st.clear()
    strip_fog()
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
