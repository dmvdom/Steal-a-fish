# The Lost Sea scenery kit C: Thunder Reef (storm crystals, lightning, brass) and Dragon's Deep (obsidian,
# magma, gold hoard, dragons). Semi-realistic low-poly pieces, same conventions as make_landmarks.py:
# Roblox coordinates, 1 unit = 1 stud, origin = bottom centre where the piece meets the floor (rocky feet go
# about 1 stud below it), front = -Z, one mesh per colour named "<Model>__<Part>", glowing parts are Neon
# and start with "Glow".
#
#   python assets/blender/run_slot.py make_lostsea_c.py                      full export + preview sheets
#   python assets/blender/run_slot.py make_lostsea_c.py quick out=<folder> [only=StormSpire,DragonGate] [views=fsb]
#                                                                            pictures only (front / side / back)
#
# Writes assets/models/LostSeaKit_C.glb + LostSeaKit_C_manifest.json, assets/blender/LostSeaKit_C.blend and
# assets/previews/LostSeaKit_C_*.png.
import bpy, bmesh, math, random, json, os, sys, time, zlib
from contextlib import contextmanager
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import make_landmarks as lm  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = os.path.dirname(HERE)
KIT = "LostSeaKit_C"
QUICK = "quick" in ARGS
TAU, PI = math.pi * 2, math.pi
rng = random.Random(1)
bm.rng = lm.rng = rng  # one seeded generator for every helper


def arg(k, d=None):
    for a in ARGS:
        if a.startswith(k + "="):
            return a.split("=", 1)[1]
    return d


# --- colours. Neon is drawn about 1.6x brighter in the game, so glows keep their weak channels low.
STORM = (72, 80, 122)
STORM_L = (124, 138, 196)
STORM_D = (42, 46, 76)
BRASS = (222, 164, 66)
COPPER = (214, 118, 62)
G_BOLT = (255, 176, 14)
G_BLUE = (24, 104, 255)
G_VIOLET = (140, 40, 255)

OBSID = (66, 48, 84)
OBSID_L = (146, 106, 186)
STONE = (134, 114, 138)
STONE_L = (196, 172, 178)
GOLD = (255, 190, 52)
GOLD_D = (206, 128, 30)
JADE = (74, 158, 122)
JADE_L = (150, 212, 160)
BONE = (236, 222, 190)
G_LAVA = (255, 62, 8)
G_HOT = (255, 140, 10)

ITEMS, BUILD = [], []


def model(zone, size, limit):
    """registers a builder: @model(zone, (w, h, d), triangle limit); it gets the empty Model"""
    def deco(fn):
        name = "".join(w.capitalize() for w in fn.__name__.split("_"))
        BUILD.append((name, zone, size, limit, fn))
        return fn
    return deco


# ---------------------------------------------------------------------------------------------
# toolkit
# ---------------------------------------------------------------------------------------------
XF = [Matrix.Identity(4)]


def _vv(self, p):
    return self.bm.verts.new(bm.R2B(*(XF[-1] @ Vector((p[0], p[1], p[2])))))


bm.Part.vv = _vv
bm.Part.v = lambda self, x, y, z: _vv(self, (x, y, z))


@contextmanager
def at(m):
    """everything built inside goes through the matrix m (on top of the current one)"""
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def mat(pos=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, mirror=False):
    s = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    return (Matrix.Translation(Vector(pos)) @ Matrix.Rotation(math.radians(yaw), 4, "Y") @ Matrix.Rotation(math.radians(pitch), 4, "X")
            @ Matrix.Rotation(math.radians(roll), 4, "Z") @ Matrix.Diagonal((-s[0] if mirror else s[0], s[1], s[2], 1)))


def look(pos, forward, up=(0, 1, 0), scale=1.0):
    """local -Z points along forward, local +Y as near to up as it can"""
    z = -Vector(forward).normalized()
    x = Vector(up).cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(Vector(pos)) @ m @ Matrix.Scale(scale, 4)


def U(a, b):
    return rng.uniform(a, b)


def lerp(a, b, t):
    return a + (b - a) * t


def spline(pts, n):
    """n points along a Catmull-Rom curve, evenly spaced; works for points of any length"""
    P = [np.array(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    fine = []
    for i in range(1, len(P) - 2):
        for k in range(24):
            t = k / 24
            a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
            fine.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    fine.append(P[-2])
    fine = np.array(fine)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine[:, :3], axis=0), axis=1))])
    return [tuple(np.array([np.interp(s, L, fine[:, k]) for k in range(fine.shape[1])])) for s in np.linspace(0, L[-1], n)]


def hull(part, pts):
    """convex block round the points: the building stone of every rock, claw and plate here"""
    t = bmesh.new()
    vs = [t.verts.new(Vector(p)) for p in pts]
    bmesh.ops.convex_hull(t, input=vs)
    used = {v for f in t.faces for v in f.verts}
    mp = {v: part.vv(v.co) for v in used}
    part._closed([part.f([mp[v] for v in f.verts]) for f in t.faces])
    t.free()


def ring(c, r, n, jit=0.0, axis=(0, 1, 0), phase=0.0, sq=1.0, ref=(1, 0, 0.001)):
    """n jittered points in the plane across axis; sq squashes the second direction"""
    a = Vector(axis).normalized()
    u = (Vector(ref) - a * Vector(ref).dot(a)).normalized()
    w = a.cross(u)
    out = []
    for k in range(n):
        t = phase + TAU * k / n
        rr = r * (1 + U(-jit, jit))
        out.append(Vector(c) + u * math.cos(t) * rr + w * math.sin(t) * rr * sq)
    return out


def shard(part, base, tip, r, n=5, belly=0.45, top=0.55, jit=0.12, sq=1.0):
    """pointed crystal / splinter: widest a bit up from the base, chisel tip"""
    b, t = Vector(base), Vector(tip)
    d = t - b
    ph = U(0, TAU)
    pts = ring(b, r * 0.8, n, jit, d, ph, sq) + ring(b + d * belly, r, n, jit, d, ph, sq) + ring(b + d * 0.82, r * top, n, jit, d, ph, sq)
    hull(part, pts + [t])


def rock(part, c, r, scale=(1, 1, 1), n=13, flat=None):
    """chiselled boulder"""
    pts = []
    for k in range(n):
        y = 1 - 2 * (k + 0.5) / n
        a = k * 2.39996 + U(-0.35, 0.35)
        q = math.sqrt(1 - y * y)
        s = r * U(0.84, 1.08)
        p = [c[0] + math.cos(a) * q * s * scale[0], c[1] + y * s * scale[1], c[2] + math.sin(a) * q * s * scale[2]]
        if flat is not None:
            p[1] = max(p[1], flat)
        pts.append(p)
    hull(part, pts)


def limb(part, pts, radii, n=7, jit=0.12, ledge=0.86, sq=1.0, alt=None, every=3):
    """rock arm along a path: overlapping chiselled blocks with small ledges between them"""
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        d = b - a
        ph = U(0, TAU)
        p = alt if alt and i % every == every - 1 else part
        hull(p, ring(a - d * 0.08, radii[i], n, jit, d, ph, sq) + ring(a + d * 0.6, (radii[i] * 0.45 + radii[i + 1] * 0.55) * 1.05, n, jit, d, ph + 0.3, sq)
             + ring(b, radii[i + 1] * ledge, n, jit, d, ph + 0.3, sq))


def lathe(part, prof, n=12, c=(0, 0, 0), axis=(0, 1, 0), phase=0.0, sq=1.0):
    """closed turned shape: prof = [(radius, height along axis)] bottom to top"""
    a = Vector(axis).normalized()
    rings = [[tuple(p) for p in ring(Vector(c) + a * h, max(r, 0.01), n, 0, a, phase, sq)] for r, h in prof]
    lm.loft(part, rings)


def torus(part, c, R, r, axis=(0, 1, 0), n=12, m=4, sq=1.0, arc=TAU, start=0.0):
    a = Vector(axis).normalized()
    ref = (1, 0, 0.001) if abs(a.x) < 0.9 else (0, 0, 1)
    u = (Vector(ref) - a * Vector(ref).dot(a)).normalized()
    w = a.cross(u)
    full = arc >= TAU - 1e-6
    k = n if full else n + 1
    pts = [Vector(c) + u * math.cos(start + arc * i / n) * R + w * math.sin(start + arc * i / n) * R * sq for i in range(k)]
    part.tube(pts, r, segs=m, loop=full, up=tuple(a), phase=PI / m)


def cone(part, base, tip, r, n=4, sq=1.0, ref=(1, 0, 0.001)):
    """spike: n triangles + base"""
    b, t = Vector(base), Vector(tip)
    pts = [part.vv(p) for p in ring(b, r, n, 0, t - b, PI / n, sq, ref)]
    e = part.vv(t)
    part._closed([part.f([pts[i], pts[(i + 1) % n], e]) for i in range(n)] + [part.f(list(reversed(pts)))])


def ball(part, c, r, sub=1, scale=(1, 1, 1)):
    part.ico(c, r, sub, scale=scale)


def sweep(part, pts, secs, side, segs=8, caps=True, shape=1.0):
    """tube with an oval section: secs = (half width along side, half height); side = one vector or one per point.
    Returns the frames [(point, along, back, side, w, h)] so plates and spikes can sit on it. back = side x along"""
    P = [Vector(p[:3]) for p in pts]
    fr, rings = [], []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        s = Vector(side[i] if isinstance(side, list) else side)
        s = (s - t * s.dot(t)).normalized()
        n = s.cross(t)
        w, h = secs[i] if isinstance(secs, list) else secs
        fr.append((p, t, n, s, w, h))
        rg = []
        for k in range(segs):
            a = TAU * k / segs
            c_, s_ = math.cos(a), math.sin(a)
            rg.append(tuple(p + n * h * math.copysign(abs(c_) ** shape, c_) + s * w * math.copysign(abs(s_) ** shape, s_)))
        rings.append(rg)
    if caps:
        lm.loft(part, rings)
    return fr


def bolt(part, pts, w, th, normal=(0, 0, 1), taper=(0.0, 0.0), dark=None):
    """solid lightning bolt: a mitred zig-zag with a diamond section. dark = a second part for the facets on one side"""
    P, N = [Vector(p) for p in pts], Vector(normal).normalized()
    n = len(P)
    L, R, F, B = [], [], [], []
    for i in range(n):
        d0 = (P[i] - P[i - 1]).normalized() if i else (P[1] - P[0]).normalized()
        d1 = (P[i + 1] - P[i]).normalized() if i < n - 1 else d0
        s0, s1 = N.cross(d0).normalized(), N.cross(d1).normalized()
        m = (s0 + s1)
        m = m.normalized() / max(0.45, m.normalized().dot(s0)) if m.length > 1e-3 else s0
        f = w[i] if isinstance(w, (list, tuple)) else w * (taper[0] if i == 0 else taper[1] if i == n - 1 else 1)
        f = max(f, 0.02)
        L.append(P[i] + m * f)
        R.append(P[i] - m * f)
        k = f / (max(w) if isinstance(w, (list, tuple)) else w)
        F.append(P[i] + N * th * k)
        B.append(P[i] - N * th * k)
    if dark is None:
        lm.loft(part, [[tuple(q[i]) for q in (L, F, R, B)] for i in range(n)])
        return
    lm.loft(part, [[tuple(q[i]) for q in (L, F, B)] for i in range(n)])
    lm.loft(dark, [[tuple(q[i]) for q in (F, R, B)] for i in range(n)])


def zigzag(p0, p1, n, amp, normal=(0, 0, 1), sharp=0.35):
    """points of a lightning path from p0 to p1: big swings that fall back a little before the next one"""
    a, b = Vector(p0), Vector(p1)
    d = b - a
    s = Vector(normal).cross(d).normalized()
    out, sg = [tuple(a)], rng.choice((-1, 1))
    for i in range(1, n):
        t = i / n + (sharp / n if i % 2 else -sharp / n) * 0.5
        out.append(tuple(a + d * t + s * sg * amp * U(0.7, 1.15)))
        sg = -sg
    return out + [tuple(b)]


def tree(*parts):
    """ray target made of everything built so far in these parts (Roblox coordinates)"""
    V, F = [], []
    for p in parts:
        base = len(V)
        p.bm.verts.index_update()
        V += [bm.B2R(v.co) for v in p.bm.verts]
        F += [[base + v.index for v in f.verts] for f in p.bm.faces]
    return BVHTree.FromPolygons(V, F)


def crack(glow, fmap, pts, width, lift=0.3, sink=0.18, step=0.9):
    """glowing crack that hugs a surface. pts = 2D path; fmap(u, v) -> (surface point, outward normal) or None;
    width = half width, one number or one per path point"""
    W = list(width) if isinstance(width, (list, tuple)) else [width] * len(pts)
    P, D = [], []
    for i in range(len(pts) - 1):
        a, b = np.array(pts[i], float), np.array(pts[i + 1], float)
        k = max(1, int(np.linalg.norm(b - a) / step))
        for j in range(k):
            P.append(a + (b - a) * j / k)
            D.append(lerp(W[i], W[i + 1], j / k))
    P.append(np.array(pts[-1], float))
    D.append(W[-1])
    rows = []
    for i, p in enumerate(P):
        d0 = p - P[i - 1] if i else P[1] - p
        d1 = P[i + 1] - p if i < len(P) - 1 else d0
        s0 = np.array((-d0[1], d0[0])) / (np.linalg.norm(d0) + 1e-9)
        s1 = np.array((-d1[1], d1[0])) / (np.linalg.norm(d1) + 1e-9)
        m = s0 + s1
        m = m / (np.linalg.norm(m) + 1e-9)
        m = m / max(0.5, float(m @ s0))
        w = max(D[i], 0.03)
        hits = [fmap(*(p + m * w)), fmap(*p), fmap(*(p - m * w))]
        if not all(hits):
            rows.append(None)
            continue
        (l, ln), (c, cn), (r, rn) = hits
        rows.append((l - cn * sink, c + cn * lift * (min(1, 0.35 + w) if sink > 0 else 1), r - cn * sink, cn))
    for a, b in zip(rows[:-1], rows[1:]):
        if a is None or b is None or (a[1] - b[1]).length > step * 4 + 2:
            continue
        for q in ((a[0], b[0], b[1], a[1]), (a[1], b[1], b[2], a[2])):
            nn = (q[1] - q[0]).cross(q[3] - q[0]) + (q[2] - q[1]).cross(q[3] - q[1])
            q = q if nn.dot(a[3] + b[3]) > 0 else q[::-1]
            glow.f([glow.vv(p) for p in q])


def from_front(t, sign=1, far=60):
    """map (x, y) onto what you see looking along +Z (sign 1: the front) or -Z (the back)"""
    def f(x, y):
        h = t.ray_cast(Vector((x, y, -sign * far)), Vector((0, 0, sign)))
        return (h[0], Vector(h[1]) if h[1].z * -sign > 0 else -h[1]) if h[0] else None
    return f


def from_axis(t, r=6.0, cx=0.0, cz=0.0, far=60, rmin=0.0):
    """map (arc length at radius r, y) onto the surface round a vertical axis; u = 0 is the front.
    Hits nearer to the axis than rmin (seen through a gap) do not count"""
    def f(u, y):
        a = u / r - PI / 2
        o = Vector((cx + math.cos(a) * far, y, cz + math.sin(a) * far))
        d = Vector((cx, y, cz)) - o
        h = t.ray_cast(o, d.normalized())
        if not h[0] or math.hypot(h[0].x - cx, h[0].z - cz) < rmin:
            return None
        return h[0], h[1] if h[1].dot(d) < 0 else -h[1]
    return f


def from_top(t, far=60):
    def f(x, z):
        h = t.ray_cast(Vector((x, far, z)), Vector((0, -1, 0)))
        return (h[0], h[1] if h[1].y > 0 else -h[1]) if h[0] else None
    return f


def mirrored(pts):
    return [(-p[0],) + tuple(p[1:]) for p in pts]


# ---------------------------------------------------------------------------------------------
# THUNDER REEF
# ---------------------------------------------------------------------------------------------
@model("Thunder Reef", (17, 38, 17), 4500)
def storm_spire(m):
    """A rock spire split from top to bottom by one huge lightning bolt."""
    dark = m.part("Rock", STORM, "Slate", collide=True, fidelity="Default")
    light = m.part("RockLight", STORM_L, "Slate")
    glow = m.part("GlowBolt", G_BOLT, "Neon")
    blue = m.part("GlowSpark", G_BLUE, "Neon")
    # the bolt that splits it (x, y) and how wide the rock is at each of its corners
    path = [(0.6, -1.0), (-1.4, 4.6), (1.9, 8.6), (-1.9, 15.2), (1.7, 19.2), (-1.3, 26.0), (1.1, 29.4), (0.2, 38.0)]
    rad = [7.2, 6.5, 5.6, 5.1, 4.3, 3.7, 2.7]
    gap = [1.5, 1.45, 1.4, 1.3, 1.2, 1.05, 0.95]
    for sd in (-1, 1):
        prev = None
        for i in range(7):
            x, y = path[i]
            R, g = rad[i], gap[i]
            def half(R, y, jit):
                pts = [(x + sd * g * 0.5, y, -R * 0.86), (x + sd * g * 0.5, y, R * 0.86)]
                for a, q in ((-62, 0.95), (-22, 1.04), (18, 1.0), (58, 0.97)):
                    k = R * q * (1 + U(-jit, jit))
                    pts.append((sd * max(math.cos(math.radians(a)) * k, abs(x) + g * 0.5 + 0.7), y + U(-0.5, 0.5) * (i > 0), math.sin(math.radians(a)) * k))
                return pts
            if prev:
                hull(light if (i + (sd > 0)) % 4 == 0 else dark, prev + half(R * 1.06, y, 0.08))
            prev = half(R * 0.93, y - 0.05, 0.1)
        # the two horns at the top
        x, y = path[6]
        tip = (sd * 2.4 - 0.2, 36.4 if sd < 0 else 33.6, 0.3 * sd)
        hull(dark if sd < 0 else light, prev + [tip, (sd * 2.7, y + 2.5, 0.8), (sd * 2.0, y + 2.2, -1.0)])
    t = tree(dark, light)
    for a, y, h, r, lt in ((2.5, 6, 21, 1.9, 1), (0.75, 9, 27, 1.8, 0), (-0.55, 2, 16.5, 2.0, 1), (-2.75, 3, 13.5, 1.9, 0), (3.5, 12, 30, 1.5, 0), (0.1, 15, 24.5, 1.4, 1)):
        k = lerp(6.6, 3.4, y / 24)
        c = Vector((math.cos(a) * k, y - 3, math.sin(a) * k))
        shard(light if lt else dark, c, Vector((c.x * 1.16, h, c.z * 1.16)), r, 5, 0.35, 0.55)
    # the bolt itself: fills the split and sticks out of the top
    rings = []
    for i, (x, y) in enumerate(path):
        g = (gap[i] if i < 7 else 0.05) * 0.5 + 0.14
        d = (rad[i] * 0.86 if i < 7 else 0.1)
        d = d - 0.25 if i < 6 else (1.5 if i == 6 else 0.05)
        rings.append([(x - g, y, -d), (x, y, -d - 0.35), (x + g, y, -d), (x + g, y, d), (x, y, d + 0.35), (x - g, y, d)])
    lm.loft(glow, rings)
    # smaller cracks round the sides, on the body between the splinters
    fm = from_axis(t, 6.0)
    for u0, y0, u1, y1, n in ((-6.6, 25, -8.4, 4, 7), (5.6, 27, 6.6, 9, 6), (4.0, 13, 5.2, 0, 4), (-4.4, 11, -5.0, 0, 4), (13.4, 20, 14.6, 1, 6)):
        z = [(p[0], p[1]) for p in zigzag((u0, y0, 0), (u1, y1, 0), n, 0.9)]
        crack(glow, fm, z, [0.08] + [0.36] * (len(z) - 2) + [0.42])
    # splinters of rock thrown up round the foot, with small blue sparks between them
    for k in range(11):
        a = TAU * k / 11 + U(-0.14, 0.14)
        r, h = U(5.7, 6.9), U(4.0, 11.5)
        if abs(math.cos(a)) < 0.42:
            h, r = U(2.5, 4.5), U(6.6, 7.2)
        c = (math.cos(a) * r, -1.0, math.sin(a) * r)
        shard(light if k % 3 == 1 else dark, c, (c[0] * 1.12, h, c[2] * 1.12), U(1.3, 2.0), 5, 0.4, 0.6)
    for k in range(6):
        a = TAU * (k + 0.55) / 6 + U(-0.1, 0.1)
        c = (math.cos(a) * 7.3, -0.5, math.sin(a) * 7.3)
        shard(blue, c, (c[0] * 1.08, U(2.2, 4.0), c[2] * 1.08), 0.5, 4, 0.5, 0.6)


@model("Thunder Reef", (42, 28, 13), 4500)
def thunder_arch(m):
    """Two stone horns that never meet: a lightning bolt closes the arch."""
    dark = m.part("Rock", STORM, "Slate", collide=True, fidelity="Default")
    light = m.part("RockLight", STORM_L, "Slate")
    brass = m.part("Brass", BRASS, "Metal")
    glow = m.part("GlowBolt", G_BOLT, "Neon")
    blue = m.part("GlowSpark", G_BLUE, "Neon")
    left = [(-16.8, -1, 0), (-17.4, 4.6, 0.2), (-17.2, 9.6, -0.2), (-16.1, 14.4, 0.2), (-14.1, 18.9, 0), (-10.8, 22.2, 0.1), (-7.4, 24.6, 0)]
    lrad = [4.9, 4.3, 4.0, 3.6, 3.1, 2.5, 1.7]
    right = [(16.8, -1, 0), (17.6, 4.8, -0.2), (17.2, 10.0, 0.2), (15.9, 14.8, -0.1), (13.7, 18.8, 0), (10.4, 21.2, 0.1), (7.6, 22.8, 0)]
    rrad = [4.8, 4.4, 3.9, 3.4, 2.9, 2.3, 1.6]
    for pts, rad in ((left, lrad), (right, rrad)):
        limb(dark, pts, rad, 7, 0.1, 0.84, 1.24, alt=light, every=3)
        t = tree(dark, light)
        sg = 1 if pts[0][0] > 0 else -1
        for face in (1, -1):
            fm = from_front(t, face)
            z, w = [], []
            for i, p in enumerate(spline(pts, 13)[:-1]):
                z.append((p[0] + (0.95 if i % 2 else -0.95) * face * (1 - i * 0.045), p[1] + (0.35 if i % 2 else -0.35)))
                w.append(lerp(0.62, 0.36, i / 11))
            crack(glow, fm, z, w, 0.34)
        # splinters down the back of the horn: a jagged outer edge
        for i in (1, 2, 3, 4, 5):
            p, q = Vector(pts[i]), Vector(pts[min(i + 1, 6)])
            d = (q - p).normalized()
            out = Vector((sg * d.y * sg, -d.x, 0)) if sg > 0 else Vector((-d.y, d.x, 0))
            out = out if out.x * sg > 0 or out.y > 0 else -out
            b = p + out * rad[i] * 0.55
            shard(light if i % 2 else dark, b, b + (out * (0.7 if i < 3 else 1.0) + d * 1.5).normalized() * (rad[i] * 1.35 + 0.8), rad[i] * 0.42, 5, 0.35, 0.6, sq=1.3)
        # boulders at the foot, clear of the opening
        x = pts[0][0]
        for k in range(7):
            a = TAU * k / 7 + U(-0.2, 0.2)
            r = U(1.1, 2.0)
            c = [x + math.cos(a) * 3.3, r * 0.3, math.sin(a) * 5.0]
            if (c[0] * sg) - r * 1.1 < 11.2:
                c[0] = sg * (11.3 + r * 1.1)
            rock(light if k % 3 == 0 else dark, c, r, (1.05, 0.8, 1.05))
        # brass claw that holds the end of the bolt
        e, d = Vector(pts[-1]), (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        lathe(brass, [(rad[-1] * 1.0, -1.0), (rad[-1] * 1.28, -0.8), (rad[-1] * 1.28, 0.1), (0.75, 0.75), (0.55, 1.2)], 10, e, d)
        torus(brass, e - d * 2.2, rad[-1] * 1.42, 0.34, d, 12, 4, 1.15)
        ball(blue, e + d * 1.55, 0.85, 2)
    # the bolt across the gap: a fat main one and thin side sparks
    a, b = Vector(left[-1]) + Vector((1.3, 0.7, 0)), Vector(right[-1]) + Vector((-1.3, 0.6, 0))
    c, e = Vector((1.5, 26.9, 0)), Vector((-1.7, 22.7, 0))
    bolt(glow, [a, c, e, b], [0.3, 1.15, 1.15, 0.3], 0.85)
    bolt(blue, [c + Vector((0.2, 0.2, 0)), c + Vector((1.5, 0.5, 0.2)), c + Vector((1.3, 1.1, 0.2)), c + Vector((3.2, 1.7, 0.3))], [0.36, 0.34, 0.3, 0.02], 0.25)
    bolt(blue, [e + Vector((-0.2, -0.2, 0)), e + Vector((-1.6, -0.4, -0.2)), e + Vector((-1.3, -1.1, -0.2)), e + Vector((-3.0, -2.0, -0.3))], [0.36, 0.34, 0.3, 0.02], 0.25)


@model("Thunder Reef", (11, 21, 11), 2200)
def tesla_coral(m):
    """Coral that grew into tesla coils: copper windings and a glowing ball on every branch."""
    base = m.part("Rock", STORM, "Slate")
    coral = m.part("Coral", (150, 84, 214), "SmoothPlastic", smooth=True)
    coil = m.part("Copper", COPPER, "Metal")
    brass = m.part("Brass", BRASS, "Metal", smooth=True)
    glow = m.part("GlowTips", G_BLUE, "Neon")
    arc = m.part("GlowArcs", G_BOLT, "Neon")
    for k in range(6):
        a = TAU * k / 6 + 0.3
        rock(base, (math.cos(a) * 2.6, 0.3, math.sin(a) * 2.6), U(1.6, 2.2), (1.1, 0.75, 1.1), 11)
    stalks = [((0, 0.5, 0), (0.5, 9, 0.2), (0.0, 17.4, 0), 1.25, 6), ((-1.2, 0.5, -0.8), (-4.1, 5.5, -1.6), (-3.7, 11.8, -1.6), 1.0, 4),
              ((1.4, 0.5, -0.8), (4.0, 4.0, -1.6), (3.9, 8.2, -1.9), 0.9, 3), ((0.8, 0.5, 1.4), (2.7, 6.0, 3.3), (2.6, 11.4, 3.4), 0.95, 4)]
    tops = []
    for a, b, c, r, rings in stalks:
        pts = spline([a, b, c], 6)
        coral.tube(pts, [r * 1.5, r * 1.02, r * 0.86, r * 0.76, r * 0.7, r * 0.66], segs=6)
        d = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        # cone of windings, wide at the bottom
        fine = spline(pts, 40)
        for k in range(rings):
            t = 0.4 + 0.5 * k / (rings - 1)
            p, q = Vector(fine[int(t * 39)]), Vector(fine[int(t * 39) - 1])
            R = r * lerp(1.75, 1.2, k / (rings - 1))
            lathe(coil, [(R * 0.7, -0.34), (R, 0), (R * 0.7, 0.34)], 8, p, p - q)
        e = Vector(pts[-1])
        torus(brass, e + d * 0.35, r * 1.35, r * 0.52, d, 10, 5)
        ball(glow, e + d * (0.55 + r * 1.0), r * 1.12, 2)
        tops.append(e + d * (0.55 + r * 1.0))
    # sparks jumping from ball to ball
    for i, j in ((0, 1), (0, 3), (1, 2)):
        a, b = tops[i], tops[j]
        n = (b - a).cross(Vector((0, 1, 0))).normalized().cross((b - a).normalized())
        z = zigzag(a, b, 5, 0.75, (b - a).cross(Vector((0, 1, 0))))
        bolt(arc, z, [0.2, 0.26, 0.26, 0.26, 0.26, 0.2], 0.2, (b - a).cross(n))
    # stubby young coral at the foot
    for k in range(5):
        a = TAU * k / 5 + 0.9
        p = (math.cos(a) * 3.7, 0.6, math.sin(a) * 3.7)
        q = (p[0] * 1.16, U(2.4, 3.6), p[2] * 1.16)
        coral.cyl(p, q, 0.55, 0.36, 6)
        ball(glow, q, 0.52, 0)


@model("Thunder Reef", (7, 31, 7), 2200)
def lightning_rod(m):
    """Brass storm catcher: a tall mast with rings turning round a caught ball of lightning."""
    stone = m.part("Stone", STORM_L, "Slate", collide=True, fidelity="Default")
    brass = m.part("Brass", BRASS, "Metal", collide=True, fidelity="Default")
    copper = m.part("Copper", COPPER, "Metal")
    cer = m.part("Insulators", (60, 190, 190), "SmoothPlastic", smooth=False)
    glow = m.part("GlowBall", G_BLUE, "Neon", smooth=True)
    spark = m.part("GlowBolt", G_BOLT, "Neon")
    lathe(stone, [(3.5, -1), (3.4, 0.9), (3.1, 1.2), (2.7, 1.2), (2.6, 2.3), (2.3, 2.6), (1.6, 2.6)], 8, phase=PI / 8)
    lathe(brass, [(1.7, 2.5), (1.5, 3.1), (0.85, 3.9), (0.66, 9.0), (0.5, 16.0), (0.4, 21.4)], 8)
    for k in range(4):  # feet
        a = TAU * k / 4 + PI / 4
        c, s = math.cos(a), math.sin(a)
        hull(brass, [(c * 2.5 + s * w, 2.45, s * 2.5 - c * w) for w in (-0.25, 0.25)] + [(c * 0.5 + s * w, y, s * 0.5 - c * w) for w in (-0.25, 0.25) for y in (2.5, 7.2)]
             + [(c * 1.9 + s * w, 3.3, s * 1.9 - c * w) for w in (-0.25, 0.25)])
    for y0, n, R in ((8.2, 3, 1.55), (13.4, 3, 1.35)):  # stacks of glazed insulators
        for k in range(n):
            y = y0 + k * 0.85
            lathe(cer, [(R * 0.45, y - 0.1), (R, y), (R * 0.9, y + 0.28), (R * 0.4, y + 0.6)], 10)
        torus(copper, (0, y0 - 0.45, 0), R * 0.7, 0.22, n=10)
        torus(copper, (0, y0 + n * 0.85 + 0.15, 0), R * 0.6, 0.22, n=10)
    lathe(copper, [(0.5, 18.2), (1.5, 18.9), (1.7, 19.3), (0.5, 19.7)], 10)
    # cradle and rings round the ball
    C = Vector((0, 24.2, 0))
    for k in range(4):
        a = TAU * k / 4
        p = [(math.cos(a) * r, y, math.sin(a) * r) for r, y in ((0.35, 20.6), (1.5, 21.0), (2.25, 22.4), (2.15, 23.6))]
        brass.tube(spline(p, 5), [0.3, 0.26, 0.2, 0.14, 0.05], segs=4)
    torus(brass, C, 3.3, 0.24, (0.25, 1, 0.15), 20, 4)
    torus(copper, C, 2.9, 0.2, (0.9, 0.35, 0.3), 18, 4)
    ball(glow, C, 1.7, 3)
    # spear on top
    lathe(brass, [(0.14, 26.6), (0.3, 27.1), (0.24, 27.5)], 6)
    torus(brass, C, 2.75, 0.17, (0, 0, 1), 16, 4)
    lathe(brass, [(0.3, 26.9), (0.62, 28.2), (0.05, 31.0)], 4)
    for a0 in (0.4, 2.5, 4.5):
        d = Vector((math.cos(a0), 0.3, math.sin(a0))).normalized()
        n = Vector((-d.z, 0, d.x))
        bolt(spark, zigzag(C + d * 1.5, C + d * 3.3, 4, 0.42, n), [0.24, 0.24, 0.2, 0.16, 0.02], 0.2, n)


def puff(part, c, r, sub, others, scale=(1, 0.8, 1), low=None):
    """one ball of a cloud; faces hidden inside the other balls are left out"""
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=sub, radius=1.0)
    ry = U(0, TAU)
    mp = {}

    def pos(v):
        x, z = bm.roty(v.co.x, v.co.y, ry)
        q = Vector((c[0] + x * r * scale[0], c[1] + v.co.z * r * scale[1], c[2] + z * r * scale[2]))
        if low is not None and q.y < low:
            q.y = low - (low - q.y) * 0.25
        return q

    def inside(q):
        return any(sum(((q[i] - o[0][i]) / (o[1] * o[2][i])) ** 2 for i in range(3)) < 0.86 for o in others)
    P = {v: pos(v) for v in t.verts}
    I = {v: inside(P[v]) for v in t.verts}
    for f in t.faces:
        if all(I[v] for v in f.verts):
            continue
        for v in f.verts:
            if v not in mp:
                mp[v] = part.vv(P[v])
        vs = [mp[v] for v in f.verts]
        a, b, d = (P[v] for v in f.verts)
        n = (b - a).cross(d - a)
        part.f(vs if n.dot((a + b + d) / 3 - Vector(c)) > 0 else vs[::-1])
    t.free()


@model("Thunder Reef", (28, 11, 19), 4500)
def storm_cloud(m):
    """Thundercloud that hangs in the water: dark puffs, glowing belly, bolts reaching for the floor."""
    low = m.part("CloudDark", (70, 76, 118), "SmoothPlastic", smooth=True)
    top = m.part("Cloud", (118, 128, 190), "SmoothPlastic", smooth=True)
    glow = m.part("GlowBelly", G_BLUE, "Neon", smooth=True)
    bol = m.part("GlowBolt", G_BOLT, "Neon")
    sc, fl = (1, 0.72, 1), (1, 0.6, 1)
    base = [((0, 6.0, 0), 5.4, sc), ((-6.2, 5.8, 0.8), 4.3, sc), ((6.4, 5.7, -0.4), 4.5, sc), ((-10.4, 5.5, -0.6), 3.4, sc), ((10.6, 5.4, 0.8), 3.3, sc),
            ((-3.0, 5.6, -5.0), 3.9, sc), ((3.6, 5.6, -5.4), 3.7, sc), ((-3.6, 5.6, 5.2), 3.9, sc), ((3.2, 5.7, 5.6), 3.7, sc), ((8.0, 5.4, 4.0), 3.0, sc), ((-8.4, 5.4, -4.0), 3.0, sc)]
    crown = [((-1.4, 7.8, -1.0), 4.2, (1, 0.76, 1)), ((4.0, 7.7, 0.8), 3.4, (1, 0.76, 1)), ((-6.0, 7.4, 1.2), 3.0, (1, 0.76, 1)), ((1.2, 7.4, -4.4), 2.7, (1, 0.76, 1)), ((8.2, 7.1, -0.8), 2.3, (1, 0.76, 1)),
             ((-0.8, 7.4, 4.2), 2.7, (1, 0.76, 1)), ((-9.6, 6.9, -0.6), 1.9, (1, 0.76, 1))]
    everything = base + crown
    for i, (c, r, s) in enumerate(base):
        puff(low, c, r, 3, [o for o in everything if o[0] != c], s, low=4.4)
    for c, r, s in crown:
        puff(top, c, r, 3, [o for o in everything if o[0] != c], s)
    # lit from inside: bright lumps under the belly
    lumps = [((-2.6, 3.8, -2.6), 3.3), ((3.6, 3.8, -3.0), 2.9), ((-7.6, 3.9, -0.8), 2.5), ((8.2, 3.9, 0.4), 2.5), ((-2.0, 3.8, 4.2), 3.0), ((3.8, 3.8, 3.8), 2.9)]
    for c, r in lumps:
        puff(glow, c, r, 2, [(b, q * 0.86, e) for b, q, e in base], (1, 0.48, 1))
    for (x, z), h, w in (((-1.6, -2.6), 0.0, 0.8), ((5.0, -1.6), 0.8, 0.62), ((-7.4, 0.4), 1.2, 0.56), ((2.2, 4.0), 0.9, 0.6)):
        y = 3.6
        s = (y - h)
        pts = [(x, y, z), (x - 0.95, y - s * 0.46, z), (x + 0.85, y - s * 0.52, z), (x + 0.1, h, z)]
        bolt(bol, pts, [w * 1.3, w * 1.3, w * 1.1, 0.02], w * 0.7)


@model("Thunder Reef", (11, 13, 11), 2200)
def bolt_crystals(m):
    """Crystals that grew in the shape of lightning bolts."""
    base = m.part("Rock", STORM, "Slate")
    glow = m.part("GlowCrystal", G_BOLT, "Neon")
    dark = m.part("Crystal", (226, 104, 22), "SmoothPlastic")
    blue = m.part("GlowCrystalBlue", G_BLUE, "Neon")
    navy = m.part("CrystalBlue", (22, 52, 168), "SmoothPlastic")
    for k in range(8):
        a = TAU * k / 8
        rock(base, (math.cos(a) * 3.2, 0.2, math.sin(a) * 3.2), U(1.5, 2.3), (1.1, 0.75, 1.1), 12)
    rock(base, (0, 0.6, 0), 2.8, (1.2, 0.7, 1.2), 14)

    def crystal(x, z, h, w, yaw, lean, pair, flip=1):
        # the shape of the "flash" sign: long strokes that jump back sideways
        sh = [(0.05, -0.06), (-0.09, 0.33), (0.105, 0.385), (-0.075, 0.68), (0.1, 0.725), (0.02, 1.0)]
        ww = [0.8, 1.0, 1.0, 0.85, 0.8, 0.02]
        with at(mat((x, 0.4, z), yaw) @ mat(roll=lean)):
            bolt(pair[0], [(flip * px * h, py * h, 0) for px, py in sh], [w * q for q in ww], w * 0.95, (0, 0, 1), dark=pair[1])
    Y, B = (glow, dark), (blue, navy)
    crystal(0.0, 0.4, 12.6, 1.05, 14, 0, Y)
    crystal(-3.0, 0.6, 8.8, 0.82, -24, 16, Y, -1)
    crystal(3.1, 0.2, 7.6, 0.76, 36, -18, B)
    crystal(-1.6, -3.0, 5.6, 0.62, 10, 14, B, -1)
    crystal(1.6, -3.2, 4.6, 0.55, -12, -12, Y)
    crystal(0.6, 3.4, 7.0, 0.7, 84, 10, B)
    for k in range(6):
        a = TAU * k / 6 + 0.5
        c = (math.cos(a) * 4.4, 0.5, math.sin(a) * 4.4)
        shard(dark if k % 2 else navy, c, (c[0] * 1.15, U(1.8, 2.8), c[2] * 1.15), 0.42, 4)


@model("Thunder Reef", (8, 13, 8), 2200)
def plasma_orb(m):
    """A storm caught in a ball, held by brass claws."""
    stone = m.part("Stone", STORM_L, "Slate", collide=True, fidelity="Default")
    brass = m.part("Brass", BRASS, "Metal")
    copper = m.part("Copper", COPPER, "Metal")
    shell = m.part("Shell", (110, 150, 255), "SmoothPlastic", 0.78, smooth=True)
    arcs = m.part("GlowArcs", (255, 36, 170), "Neon")
    core = m.part("GlowCore", G_BLUE, "Neon", smooth=True)
    lathe(stone, [(4.0, -1), (3.9, 0.7), (3.5, 1.0), (2.9, 1.0), (2.7, 1.9), (2.1, 2.2), (1.7, 3.4), (2.0, 4.0), (2.5, 4.3), (2.3, 4.6)], 8, phase=PI / 8)
    torus(brass, (0, 1.05, 0), 3.2, 0.3, n=16)
    for y, R in ((2.45, 2.15), (2.95, 2.0), (3.45, 1.95)):
        torus(copper, (0, y, 0), R, 0.24, n=14)
    C, R = Vector((0, 8.9, 0)), 3.75
    lathe(brass, [(2.0, 4.5), (2.5, 4.9), (2.3, 5.5), (1.2, 5.9)], 10)
    for k in range(4):
        a = TAU * k / 4 + PI / 4
        p = [(math.cos(a) * r, y, math.sin(a) * r) for r, y in ((1.8, 4.9), (3.3, 6.0), (4.05, 8.0), (3.75, 10.0))]
        brass.tube(spline(p, 6), [0.5, 0.46, 0.4, 0.32, 0.24, 0.04], segs=5)
    lathe(brass, [(0.9, 12.25), (0.7, 12.6), (0.25, 12.8), (0.02, 13.2)], 8)
    ball(shell, C, R, 3)
    brass.cyl((0, 5.8, 0), (0, 7.8, 0), 0.4, 0.28, 6)
    ball(core, C, 1.05, 2)
    for k in range(9):  # arcs from the core to the shell
        y = 1 - 2 * (k + 0.5) / 9
        a = k * 2.4 + 0.4
        d = Vector((math.cos(a) * math.sqrt(1 - y * y), y, math.sin(a) * math.sqrt(1 - y * y)))
        n = d.orthogonal().normalized()
        z = zigzag(C + d * 0.8, C + d * (R - 0.25), 5, 0.42, n)
        bolt(arcs, z, [0.26, 0.24, 0.2, 0.18, 0.14, 0.1], 0.2, n)
        e, f = Vector(z[3]), (d + d.cross(n) * 0.8).normalized()
        bolt(arcs, [e, e + f * 0.6 + n * 0.2, C + (e + f * 1.2 - C).normalized() * (R - 0.3)], [0.14, 0.12, 0.04], 0.12, n)


@model("Thunder Reef", (10, 21, 10), 2200)
def storm_buoy(m):
    """A weather buoy the storm threw down here; its lamp still blinks."""
    hull_ = m.part("Hull", (236, 92, 44), "Metal", collide=True, fidelity="Default")
    white = m.part("White", (232, 232, 226), "Metal")
    rust = m.part("Rust", (134, 78, 58), "CorrodedMetal")
    iron = m.part("Frame", (238, 186, 60), "Metal")
    rockp = m.part("Rock", STORM, "Slate")
    glow = m.part("GlowLamp", (255, 40, 24), "Neon")
    blue = m.part("GlowBolt", G_BOLT, "Neon")
    with at(mat((0.5, 0.2, 0.2), 0, 7, 13)):
        lathe(hull_, [(1.6, -1.2), (4.0, 0.6), (4.35, 1.4), (4.35, 3.0), (4.0, 3.5), (1.6, 3.9)], 14)
        lathe(white, [(4.42, 1.75), (4.5, 1.85), (4.5, 2.55), (4.42, 2.65)], 14)
        for k in range(7):  # tyres
            a = TAU * k / 7 + 0.2
            d = Vector((math.cos(a), 0, math.sin(a)))
            if k in (2, 5):
                continue
            torus(rust, d * 4.55 + Vector((0, 2.2, 0)), 0.72, 0.3, d, 8, 4)
        # lattice tower with three legs, one of them snapped
        legs = []
        for k in range(3):
            a = TAU * k / 3 - PI / 2
            lo, hi = Vector((math.cos(a) * 2.7, 3.4, math.sin(a) * 2.7)), Vector((math.cos(a) * 1.0, 14.6, math.sin(a) * 1.0))
            legs.append((lo, hi))
            iron.cyl(lo, hi, 0.24, 0.2, 5)
        for t0 in (0.02, 0.32, 0.62, 0.92):
            q = [a.lerp(b, t0) for a, b in legs]
            for k in range(3):
                iron.cyl(q[k], q[(k + 1) % 3], 0.14, 0.14, 4)
                if t0 < 0.9:
                    r = legs[(k + 1) % 3][0].lerp(legs[(k + 1) % 3][1], t0 + 0.3)
                    iron.cyl(q[k], r, 0.11, 0.11, 4)
        # day mark: two crossed white panels, one bent
        for a, r in ((0.5, 0), (2.1, 14)):
            with at(mat((0, 9.0, 0), math.degrees(a), 0, r)):
                hull(white, [(sx * 2.4, y, z) for sx in (-1, 1) for y in (-1.5, 1.5) for z in (-0.08, 0.08)] + [(0, 2.2, 0)])
        lathe(rust, [(1.5, 14.4), (1.6, 14.6), (1.6, 15.0), (1.3, 15.2)], 10)
        lathe(glow, [(0.85, 15.2), (0.95, 15.6), (0.9, 16.8), (0.5, 17.3)], 8)
        for k in range(4):
            a = TAU * k / 4
            iron.cyl((math.cos(a) * 1.15, 15.1, math.sin(a) * 1.15), (math.cos(a) * 0.95, 17.4, math.sin(a) * 0.95), 0.09, 0.09, 4)
        lathe(hull_, [(1.35, 17.3), (1.2, 17.7), (0.3, 18.3)], 8)
        # wind cups
        iron.cyl((0, 18.2, 0), (0, 20.3, 0), 0.12, 0.1, 4)
        for k in range(3):
            a = TAU * k / 3 + 0.4
            d, s = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
            e = Vector((0, 20.0, 0)) + d * 2.0
            iron.cyl((0, 20.0, 0), e, 0.09, 0.09, 4)
            lathe(white, [(0.55, 0), (0.42, 0.4), (0.05, 0.58)], 7, e, s)
        bolt(blue, [(-1.6, 17.0, -0.9), (-2.6, 15.0, -1.2), (-1.5, 14.7, -1.2), (-2.9, 11.9, -1.8), (-1.9, 11.7, -1.9), (-3.0, 8.6, -2.4)], [0.1, 0.3, 0.34, 0.34, 0.28, 0.02], 0.24)
    for k in range(7):
        a = TAU * k / 7 + 0.2
        rock(rockp, (math.cos(a) * 3.7 - 0.4, 0.1, math.sin(a) * 3.9), U(1.0, 1.7), (1.1, 0.8, 1.1), 11)
    # snapped anchor chain
    p = spline([(-3.4, 1.4, -2.6), (-4.0, 0.5, -3.6), (-2.6, 0.32, -4.6), (-0.6, 0.3, -4.5), (1.0, 0.3, -4.9)], 8)
    for i in range(7):
        a, b = Vector(p[i]), Vector(p[i + 1])
        d = (b - a).normalized()
        s = Vector((0, 1, 0)) if i % 2 else d.cross(Vector((0, 1, 0)))
        link(rust, (a + b) / 2, d, s, (b - a).length * 0.66, 0.42, 0.14, 8, 3)


def link(part, c, d, normal, half, wide, r, n=10, m=4):
    """chain link: a stadium of tube round normal, long along d"""
    d, k = Vector(d).normalized(), Vector(normal)
    k = (k - d * k.dot(d)).normalized()
    s = k.cross(d)
    pts = []
    for i in range(n):
        a = TAU * i / n
        x, y = math.cos(a), math.sin(a)
        x = math.copysign(abs(x) ** 0.7, x)
        pts.append(Vector(c) + d * x * half + s * y * wide)
    part.tube(pts, r, segs=m, loop=True, up=tuple(k), phase=PI / m)


@model("Thunder Reef", (22, 0.6, 16), 2200)
def bolt_patch(m):
    """Where lightning hit the sea floor: a burnt star with a glowing lightning tree in it."""
    burn = m.part("Burn", (20, 22, 42), "Slate")
    plates = m.part("Plates", STORM, "Slate")
    glow = m.part("GlowBolt", G_BOLT, "Neon")
    blue = m.part("GlowSpark", G_BLUE, "Neon")
    # burnt star, just above the floor
    pts = []
    for k in range(22):
        a = TAU * k / 22
        r = U(0.92, 1.0) if k % 2 else U(0.7, 0.84)
        pts.append((math.cos(a) * 11 * r, math.sin(a) * 8 * r))
    lm.loft(burn, [[(x, -0.3, z) for x, z in pts], [(x * 0.985, 0.1, z * 0.985) for x, z in pts], [(x * 0.9, 0.17, z * 0.9) for x, z in pts]])

    def run(part, p, a, length, w, depth, y):
        n = max(3, int(length / 1.5))
        q, sg = [Vector((p[0], y, p[1]))], rng.choice((-1, 1))
        for i in range(1, n + 1):
            aa = a + sg * U(0.45, 0.8) * (0.5 if i == n else 1)
            sg = -sg
            q.append(q[-1] + Vector((math.cos(aa) * length / n * 1.12, 0, math.sin(aa) * 0.8 * length / n * 1.12)))
        ww = [w * (1 - 0.86 * i / n) for i in range(n + 1)]
        ww[-1] = 0.02
        bolt(part, q, ww, 0.26 if part is glow else 0.18, (0, 1, 0))
        if depth:
            for i in range(1, n):
                if U(0, 1) < 0.72:
                    run(part, (q[i].x, q[i].z), a + (1 if i % 2 else -1) * U(0.7, 1.1), length * (1 - i / n) * 0.62 + 1.0, ww[i] * 0.62, depth - 1, y - 0.02)
    for k in range(6):
        a = TAU * k / 6 + 0.25
        ln = 9.2 / math.sqrt(math.cos(a) ** 2 + (math.sin(a) * 1.35) ** 2) * U(0.92, 1.04)
        run(glow, (math.cos(a) * 0.6, math.sin(a) * 0.5), a, ln, 0.46, 1, 0.24)
    for k in range(5):
        a = TAU * (k + 0.5) / 5
        run(blue, (math.cos(a) * 2.0, math.sin(a) * 1.4), a, 5.4, 0.22, 0, 0.2)
    ball(glow, (0, 0.2, 0), 0.95, 2, (1, 0.34, 1))
    # broken plates lifted round the hit
    for k in range(13):
        a = TAU * k / 13 + U(-0.12, 0.12)
        r = U(0.84, 0.97)
        c = Vector((math.cos(a) * 11 * r, 0.05, math.sin(a) * 8 * r))
        s = U(0.7, 1.25)
        rock(plates, tuple(c), s, (1.1, 0.42, 0.9), 9)


# ---------------------------------------------------------------------------------------------
# DRAGONS
# ---------------------------------------------------------------------------------------------
def fin(part, p, along, out, side, size, base, thick, lean=0.55):
    """flat spike: sits on a back, leans towards the tail"""
    p = Vector(p)
    hull(part, [p - along * base, p + along * base, p + side * thick, p - side * thick, p + out * size - along * size * lean])


def fins(part, fr, ids, size, base=0.6, thick=0.22, lean=0.6):
    for i in ids:
        p, t, n, s, w, h = fr[i]
        k = size(i) if callable(size) else size
        fin(part, p + n * h * 0.86, t, n, s, k, base * k / 1.6 + 0.15, thick, lean)


def plates(part, fr, a, b):
    """overlapping belly plates between two frames of a sweep"""
    for i in range(a, b):
        pts = []
        for (p, t, n, s, w, h), e in ((fr[i], 1.0), (fr[i + 1], 1.13)):
            pts += [p - n * h * 1.07 * e, p + s * w * 0.6 * e - n * h * 0.86 * e, p - s * w * 0.6 * e - n * h * 0.86 * e, p + s * w * 0.66 - n * h * 0.4, p - s * w * 0.66 - n * h * 0.4]
        hull(part, pts)


def paw(skin, claw, pos, forward, up=(0, 1, 0), scale=1.0, toes=3):
    with at(look(pos, forward, up, scale)):
        hull(skin, [(x, y, z) for x in (-1, 1) for y, z in ((0, 0.7), (0, -0.7))] + [(-0.6, 1.0, 0.5), (0.6, 1.0, 0.5), (-0.6, 0.75, -0.6), (0.6, 0.75, -0.6)])
        for k in range(toes):
            x = (k - (toes - 1) / 2) * 0.85
            hull(skin, [(x * 0.8 - 0.32, 0.05, -0.4), (x * 0.8 + 0.32, 0.05, -0.4), (x * 0.8, 0.75, -0.4), (x * 1.25 - 0.3, 0.0, -1.7), (x * 1.25 + 0.3, 0.0, -1.7), (x * 1.2, 0.72, -1.5)])
            cone(claw, (x * 1.25, 0.32, -1.6), (x * 1.45, -0.15, -2.8), 0.34, 4)


def arm(skin, claw, pts, r, forward, up=(0, 1, 0), size=1.0):
    skin.tube(spline(pts, 5), [r * 1.35, r * 1.2, r * 0.95, r * 0.85, r * 0.7], segs=6)
    paw(skin, claw, pts[-1], forward, up, size)


def wing(bone, skin, root, wrist, tips, r=0.6, sag=0.24, bow=0.08):
    """bat wing: arm to the wrist, one finger to each tip, scalloped skin between them"""
    R, W = Vector(root), Vector(wrist)
    T = [Vector(t) for t in tips]
    bone.tube([R, R.lerp(W, 0.5) + (W - R).cross(T[0] - W).normalized() * 0.01, W], [r * 1.2, r, r * 0.85], segs=5)
    cone(bone, W, W + (W - R).normalized() * r * 3.4, r * 0.8, 4)
    for t in T:
        out = (t - W)
        mid = W + out * 0.5 + (W - R).normalized() * out.length * bow
        bone.tube([W, mid, t], [r * 0.7, r * 0.5, r * 0.12], segs=4)
    edge = T + [R]
    for a, b in zip(edge[:-1], edge[1:]):
        m = (a + b) / 2
        m = m + (W - m) * sag
        skin.dtri(W, a, m)
        skin.dtri(W, m, b)


def dragon_head(P, open_=24, whiskers=False, beard=False, teeth=True, horns=1.0):
    """local space: neck joint at the origin, snout along -Z, about 10 long and 6 wide. P: skin, horn, teeth, eye, brow"""
    skin, horn, tooth, eye, brow = P["skin"], P["horn"], P["teeth"], P["eye"], P.get("brow", P["skin"])

    def sec(z, w, top, bot):
        mid = lerp(bot, top, 0.42)
        return [(0, top, z), (w * 0.58, lerp(mid, top, 0.86), z), (w, mid, z), (w * 0.84, bot, z), (0, bot, z), (-w * 0.84, bot, z), (-w, mid, z), (-w * 0.58, lerp(mid, top, 0.86), z)]
    lm.loft(skin, [sec(1.6, 1.8, 1.7, -1.6), sec(-0.4, 2.55, 2.4, -1.1), sec(-2.3, 2.5, 2.15, -0.8), sec(-3.6, 1.7, 1.25, -0.7), sec(-5.4, 1.35, 0.95, -0.65),
                   sec(-7.2, 1.6, 1.3, -0.65), sec(-8.5, 1.25, 0.9, -0.75), sec(-9.2, 0.5, 0.15, -1.15)])
    with at(mat((0, -0.95, -0.4), 0, -open_)):
        def js(z, w, top, bot):
            return [(w * 0.9, top, z), (w, lerp(top, bot, 0.4), z), (w * 0.55, bot, z), (-w * 0.55, bot, z), (-w, lerp(top, bot, 0.4), z), (-w * 0.9, top, z)]
        lm.loft(skin, [js(1.0, 1.7, 0.2, -1.3), js(-1.6, 2.1, 0.2, -1.35), js(-4.4, 1.2, 0.0, -0.95), js(-6.8, 1.2, 0.1, -0.85), js(-8.0, 0.6, 0.45, -0.35)])
        for sd in (-1, 1):
            if teeth:
                for z, l, x in ((-7.4, 1.5, 0.8), (-6.2, 0.8, 1.0), (-5.0, 0.8, 1.02), (-3.8, 0.7, 1.15)):
                    cone(tooth, (sd * x, 0.0, z), (sd * x * 1.05, l, z - 0.12), 0.3, 3)
            cone(horn, (sd * 1.7, -0.6, -1.2), (sd * 3.2, -1.5, 1.6), 0.5, 4)
        if beard:
            for x, z, l in ((0, -7.0, 3.2), (-0.7, -6.0, 2.4), (0.7, -6.0, 2.4), (0, -4.6, 2.2)):
                cone(horn, (x, -0.6, z), (x * 1.5, -0.7 - l, z + l * 0.55), 0.42, 4)
    for sd in (-1, 1):
        if teeth:
            for z, l, x in ((-8.0, 1.9, 0.95), (-6.7, 0.95, 1.25), (-5.5, 0.85, 1.12), (-4.3, 0.85, 1.2), (-3.2, 0.7, 1.5)):
                cone(tooth, (sd * x, -0.55, z), (sd * x * 1.03, -0.6 - l, z - 0.1), 0.34, 3)
        # angry brow, and the eye glowing under it
        hull(brow, [(sd * 0.45, 1.75, -4.4), (sd * 1.5, 1.6, -4.2), (sd * 2.75, 1.95, -2.6), (sd * 3.0, 2.7, -0.6), (sd * 3.5, 3.5, 1.2), (sd * 0.9, 2.95, -0.9), (sd * 0.7, 2.6, -2.8)])
        hull(eye, [(sd * 1.5, 0.95, -4.0), (sd * 2.65, 1.45, -1.9), (sd * 2.3, 1.85, -3.0), (sd * 2.35, 0.65, -2.7), (sd * 2.85, 1.15, -2.8), (sd * 1.6, 1.4, -3.2)])
        rock(skin, (sd * 0.85, 1.05, -7.7), 0.72, (0.9, 0.8, 1.1), 9)
        # horns
        h = horns
        horn.tube(spline([(sd * 1.5, 2.1, -0.4), (sd * 2.5, 3.3 * h, 2.4 * h), (sd * 3.3, 4.2 * h, 5.0 * h), (sd * 2.9, 6.3 * h, 7.2 * h)], 6), [0.95, 0.85, 0.7, 0.52, 0.32, 0.03], segs=6)
        horn.tube(spline([(sd * 2.2, 0.8, 0.2), (sd * 3.7, 0.9, 1.9), (sd * 4.5, 2.0, 4.0)], 4), [0.6, 0.5, 0.32, 0.03], segs=5)
        cone(horn, (sd * 2.2, -0.3, 0.2), (sd * 3.9, -0.7, 2.5), 0.5, 4)
        if whiskers:
            horn.tube(spline([(sd * 1.2, 0.3, -8.1), (sd * 2.9, 0.1, -8.7), (sd * 4.3, -1.3, -7.4), (sd * 5.3, -2.1, -5.2), (sd * 6.6, -1.1, -3.6)], 8), [0.26, 0.24, 0.22, 0.19, 0.16, 0.13, 0.1, 0.03], segs=4)
    for z, l in ((-6.9, 1.5), (-1.9, 1.5), (-0.4, 1.9), (1.1, 1.9)):
        y = 1.15 if z < -6 else 2.1
        fin(horn, (0, y, z), Vector((0, 0, -1)), Vector((0, 1, 0)), Vector((1, 0, 0)), l, 0.6, 0.24)


def lava_pool(glow, hot, crust, cx, cz, rx, rz, seed_n=26, y=0.35, plates_n=8):
    pts = []
    for k in range(seed_n):
        a = TAU * k / seed_n
        r = U(0.86, 1.0)
        pts.append((math.cos(a) * rx * r, math.sin(a) * rz * r))
    lm.loft(glow, [[(cx + x * f, yy, cz + z * f) for x, z in pts] for f, yy in ((1, -0.4), (0.99, y * 0.6), (0.9, y))])
    for k in range(plates_n):
        a, r = U(0, TAU), math.sqrt(U(0.05, 0.72))
        rock(crust, (cx + math.cos(a) * rx * r, y + 0.02, cz + math.sin(a) * rz * r), U(0.7, 1.35), (1.2, 0.2, 1.0), 9)


# ---------------------------------------------------------------------------------------------
# DRAGON'S DEEP
# ---------------------------------------------------------------------------------------------
@model("Dragon's Deep", (46, 36, 13), 4500)
def dragon_gate(m):
    """Two stone dragons rear up and guard a burning pearl between their jaws; swim through under it."""
    stone = m.part("Stone", STONE, "Slate", collide=True, fidelity="Default", smooth=38)
    light = m.part("StoneLight", STONE_L, "Slate")
    base = m.part("Obsidian", OBSID, "Basalt", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Metal")
    skin = m.part("Wings", (158, 58, 62), "Slate")
    eyes = m.part("GlowEyes", G_HOT, "Neon")
    pearl = m.part("GlowPearl", G_LAVA, "Neon", smooth=True)
    P = {"skin": stone, "horn": gold, "teeth": gold, "eye": eyes, "brow": light}
    for sd in (1, -1):
        with at(mat(mirror=sd < 0)):
            # plinth
            for x0, x1, z, y0, y1 in ((10.3, 23.0, 6.5, -1, 1.5), (10.9, 22.4, 5.9, 1.5, 3.0)):
                c = 0.8
                hull(base, [(x, y, zz) for y in (y0, y1) for x, zz in ((x0 + c, -z), (x1 - c, -z), (x1, -z + c), (x1, z - c), (x1 - c, z), (x0 + c, z), (x0, z - c), (x0, -z + c))])
            for x in (13.2, 16.6, 20.0):
                hull(gold, [(x + a * 0.75, y, -6.4 - d) for a, y, d in ((0, 0.0, 0), (0, 1.35, 0), (-1, 0.68, 0), (1, 0.68, 0), (0, 0.68, 0.32))])
            # body, chest and neck in one S
            pts = [(20.6, 3.6, 2.2, 2.3, 2.3), (19.4, 7.4, 1.2, 3.1, 3.3), (17.1, 12.2, 0.3, 3.3, 3.4), (16.3, 16.6, 0, 2.6, 2.7), (17.7, 21.2, 0, 1.95, 2.05), (17.8, 25.4, 0, 1.7, 1.75), (15.2, 28.3, 0, 1.7, 1.7), (12.0, 28.7, 0, 1.75, 1.7)]
            s = spline(pts, 15)
            fr = sweep(stone, s, [(p[3], p[4]) for p in s], (0, 0, -1), 9)
            back = fr[7][2].x
            if back < 0:
                raise SystemExit("gate: the back faces the opening")
            plates(light, fr, 2, 13)
            fins(gold, fr, range(2, 14), lambda i: 2.3 - abs(i - 6) * 0.13, 0.75, 0.26)
            with at(look((12.4, 28.7, 0), (-1, -0.16, 0), scale=0.93)):
                dragon_head(P, 27)
            # arms on the edge of the plinth, haunch behind them
            for z in (-1, 1):
                arm(stone, gold, [(16.4, 14.2, z * 2.2), (17.2, 9.4, z * 4.5), (13.9, 6.6, z * 4.7), (13.1, 3.1, z * 3.9)], 1.05, (-1, 0, z * 0.12), size=1.0)
                rock(stone, (19.0, 5.9, z * 3.0), 2.9, (0.95, 1.05, 0.75), 14)
                paw(stone, gold, (17.6, 3.05, z * 4.5), (-0.55, 0, z), scale=0.95)
            # wings folded up behind the shoulders
            for z in (-1, 1):
                wing(stone, skin, (17.9, 15.4, z * 1.6), (21.4, 26.6, z * 4.3), [(23.2, 19.6, z * 5.6), (23.2, 13.6, z * 5.9), (21.8, 8.6, z * 5.3)], 0.55)
            # tail round the front of the plinth
            t = spline([(20.4, 4.4, 2.6, 1.9), (22.0, 4.2, -1.6, 1.4), (20.0, 3.9, -4.8, 1.1), (16.0, 2.6, -6.2, 0.8), (13.2, 1.2, -6.4, 0.5), (12.1, 1.8, -6.2, 0.2)], 11)
            fr = sweep(stone, t, [(p[3], p[3]) for p in t], (1, 0.2, 0.3), 6)
            e = Vector(t[-1][:3])
            hull(gold, [e + Vector(q) for q in ((0.7, -0.5, 0), (-0.4, 1.2, 0.15), (-0.4, 1.2, -0.15), (-1.5, 0.6, 0), (-1.1, -0.5, 0), (-0.2, 0.2, 0.35), (-0.2, 0.2, -0.35))])
    ball(pearl, (0, 26.0, 0), 2.2, 3)
    for k in range(7):  # flames licking up round it
        a = TAU * k / 7
        d = Vector((math.cos(a), 0, math.sin(a)))
        hull(eyes, [Vector((0, 26.0, 0)) + d * q + Vector((0, y, 0)) + d.cross(Vector((0, 1, 0))) * w for q, y, w in ((1.75, -0.5, 0), (2.5, 0.7, 0.62), (2.5, 0.7, -0.62), (2.75, 0.5, 0), (1.3, 1.6, 0), (1.7, 3.0 + 1.3 * (k % 2), 0.0))])


@model("Dragon's Deep", (22, 36, 22), 4500)
def dragon_statue(m):
    """An old jade dragon coiled round a pillar, wings open, guarding whoever comes near."""
    jade = m.part("Jade", JADE, "Marble", collide=True, fidelity="Default", smooth=40)
    light = m.part("JadeLight", JADE_L, "Marble")
    base = m.part("Obsidian", OBSID, "Basalt", collide=True, fidelity="Default")
    trim = m.part("Plinth", STONE, "Slate", collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD, "Metal")
    skin = m.part("Wings", (206, 92, 52), "Marble")
    eyes = m.part("GlowEyes", G_LAVA, "Neon")
    lathe(trim, [(11.0, -1), (10.9, 1.2), (10.2, 1.8), (9.2, 1.8), (9.1, 3.2), (8.4, 3.8), (3, 3.8)], 8, phase=PI / 8)
    torus(gold, (0, 1.85, 0), 9.7, 0.34, n=8, m=4, start=PI / 8)
    lathe(base, [(3.6, 3.7), (3.4, 4.8), (2.7, 5.4), (2.5, 12), (2.3, 21.5), (2.9, 22.2), (3.2, 23.2)], 9)
    # tail on the plinth, two turns up the pillar, neck over the top
    S, side = [], []
    n = 27
    for i in range(n):
        u = i / (n - 1)
        a = -PI * 0.2 + u * TAU * 1.8
        R = lerp(6.9, 4.5, min(1, u * 1.25))
        y = 4.6 + 17.6 * u ** 1.25
        w = 0.25 + 2.0 * min(1, u * 2.6) ** 0.8
        S.append((math.cos(a) * R, y, math.sin(a) * R, w))
        side.append(Vector((0, 1, 0)))
    last = Vector(S[-1][:3])
    neck = spline([S[-2], S[-1], (last.x * 0.45 + 1.0, 26.2, 4.6, 2.05), (0.2, 29.4, 2.9, 1.8), (0, 30.3, 0.2, 1.75)], 9)[2:]
    for i, p in enumerate(neck):
        S.append(p)
        side.append(Vector((0, 1, 0)).lerp(Vector((1, 0, 0)), min(1, (i + 1) / 4)))
    fr = sweep(jade, S, [(p[3] * 0.95, p[3]) for p in S], side, 8)
    fins(gold, fr, range(5, len(fr) - 1), lambda i: 0.9 + min(i, 20) * 0.055, 0.75, 0.26)
    plates(light, fr, n + 1, len(fr) - 1)
    P = {"skin": jade, "horn": gold, "teeth": light, "eye": eyes, "brow": jade}
    with at(look((0, 30.0, -0.4), (0, -0.3, -1), scale=0.98)):
        dragon_head(P, 24, whiskers=True, beard=True, horns=0.92)
    # arms hold on to the pillar and reach out over the visitor
    arm(jade, gold, [(2.6, 23.4, 1.8), (5.6, 21.8, -1.6), (4.6, 20.0, -5.0), (3.4, 21.6, -7.4)], 0.9, (-0.15, 0.25, -1), (0, 1, 0.2), 0.95)
    arm(jade, gold, [(-2.6, 23.4, 1.8), (-6.0, 21.0, -1.4), (-5.2, 18.0, -4.6), (-3.6, 18.6, -7.0)], 0.9, (0.15, 0.1, -1), (0, 1, 0.2), 0.95)
    for sd in (-1, 1):
        wing(jade, skin, (sd * 1.8, 25.4, 4.2), (sd * 7.2, 32.4, 6.0), [(sd * 11.3, 28.8, 6.6), (sd * 11.0, 22.4, 7.2), (sd * 7.4, 17.4, 7.4)], 0.62)
    for k in range(4):  # little fires round the foot
        a = TAU * k / 4 + PI / 4
        c = (math.cos(a) * 9.4, 1.8, math.sin(a) * 9.4)
        lathe(gold, [(0.4, 0), (0.35, 0.8), (0.95, 1.5), (0.8, 1.6)], 6, c)
        cone(eyes, (c[0], c[1] + 1.4, c[2]), (c[0], c[1] + 3.4, c[2]), 0.62, 5)


@model("Dragon's Deep", (28, 11, 24), 4500)
def dragon_hoard(m):
    """A hill of gold with a king's crown on top, chests, swords and glowing gems."""
    gold = m.part("Gold", (240, 160, 34), "Foil", collide=True, fidelity="Default")
    coin = m.part("Coins", (255, 206, 72), "Metal")
    wood = m.part("Wood", (142, 74, 46), "WoodPlanks")
    iron = m.part("Steel", (150, 162, 196), "Metal")
    ruby = m.part("GlowGems", (255, 16, 60), "Neon")
    teal = m.part("GlowGemsTeal", (0, 220, 150), "Neon")
    ph = [U(0, TAU) for _ in range(3)]

    def h(x, z):
        a = math.atan2(z, x)
        w = 1 + 0.08 * math.sin(3 * a + ph[0]) + 0.05 * math.sin(5 * a + ph[1])
        d = math.hypot(x / 13.6, z / 11.6) / w
        k = max(0.0, 1 - d * d)
        return -0.4 + 5.9 * k ** 1.15 + 2.4 * math.exp(-((x + 1.0) ** 2 + (z - 1.5) ** 2) / 14) + 1.3 * math.exp(-((x - 7) ** 2 + (z - 2) ** 2) / 9)
    rings = []
    for i in range(8):
        f = 1.0 - i / 8
        rr = []
        for k in range(22):
            a = TAU * (k + 0.5 * (i % 2)) / 22
            w = 1 + 0.08 * math.sin(3 * a + ph[0]) + 0.05 * math.sin(5 * a + ph[1])
            x, z = math.cos(a) * 13.6 * f * w, math.sin(a) * 11.6 * f * w
            rr.append((x, (h(x, z) + U(-0.25, 0.25)) if i else -0.6, z))
        rings.append(rr)
    lm.loft(gold, rings)

    def up(x, z):
        e = 0.4
        return Vector((h(x - e, z) - h(x + e, z), 2 * e, h(x, z - e) - h(x, z + e))).normalized()

    def cn(x, z, r, tilt=0.35, y=None):
        n = (up(x, z) + Vector((U(-tilt, tilt), 0, U(-tilt, tilt)))).normalized()
        p = Vector((x, (h(x, z) if y is None else y) + 0.05, z))
        coin.cyl(p, p + n * 0.3, r, r, 7)
    for k in range(66):
        a, r = U(0, TAU), math.sqrt(U(0.03, 0.96))
        cn(math.cos(a) * 13 * r, math.sin(a) * 11 * r, U(0.6, 0.95))
    for k in range(20):  # the back of the hill
        a = PI * (0.12 + 0.76 * (k + U(0, 1)) / 20)
        r = (0.45, 0.8, 0.62)[k % 3] + U(-0.08, 0.08)
        cn(math.cos(a) * 13 * r, math.sin(a) * 11 * r, U(0.7, 1.05))
    for k in range(12):  # loose coins on the floor
        a = U(0, TAU)
        x, z = math.cos(a) * U(12.6, 13.4), math.sin(a) * U(10.8, 11.4)
        coin.cyl((x, 0.0, z), (x + U(-0.05, 0.05), 0.28, z), 0.75, 0.75, 7)
    # the crown
    with at(mat((-1.0, 7.0, 1.2), 20, -12, 9)):
        n = 12
        o = [ring((0, y, 0), r, n) for y, r in ((0, 2.5), (1.5, 2.75))]
        i_ = [ring((0, y, 0), r, n) for y, r in ((0, 2.15), (1.5, 2.4))]
        for k in range(n):
            j = (k + 1) % n
            for q in ((o[0][k], o[0][j], o[1][j], o[1][k]), (i_[0][j], i_[0][k], i_[1][k], i_[1][j]), (o[1][k], o[1][j], i_[1][j], i_[1][k])):
                coin.f([coin.vv(p) for p in q])
        for k in range(6):
            a = TAU * (k + 0.5) / 6
            d, s = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
            hull(coin, [d * 2.58 + Vector((0, 1.3, 0)) + s * 1.05, d * 2.58 + Vector((0, 1.3, 0)) - s * 1.05, d * 2.3 + Vector((0, 1.3, 0)), d * 2.85 + Vector((0, 1.3, 0)), d * 3.0 + Vector((0, 3.4, 0))])
            ball(ruby if k % 2 else teal, d * 3.02 + Vector((0, 3.55, 0)), 0.42, 1)
            hull(ruby, [d * 2.6 + s * a_ + Vector((0, y, 0)) for a_, y in ((0.42, 0.75), (-0.42, 0.75), (0, 1.2), (0, 0.3))] + [d * 3.0 + Vector((0, 0.75, 0))])

    def chest(x, z, yaw, tilt, roll, s, y=0.0, lid=62):
        with at(mat((x, h(x, z) + y, z), yaw, tilt, roll, s)):
            hull(wood, [(a * 2.1 * k, yy, b * 1.35 * k) for a in (-1, 1) for b in (-1, 1) for yy, k in ((-0.8, 0.94), (1.7, 1.0))])
            for a in (-1.55, 0, 1.55):
                hull(iron, [(a + q * 0.2, yy, b * 1.46 * k) for q in (-1, 1) for b in (-1, 1) for yy, k in ((-0.8, 0.94), (1.72, 1.0))])
            hull(coin, [(a * 1.75, 1.6, b * 1.05) for a in (-1, 1) for b in (-1, 1)] + [(0.3, 2.5, 0), (-0.9, 2.2, 0.3), (0.9, 2.3, -0.3)])
            for a, b, g in ((0.7, -0.6, ruby), (-0.8, -0.5, teal), (0.0, 0.2, ruby)):
                ball(g, (a, 2.35, b), 0.46, 1)
            with at(mat((0, 1.75, 1.35), 0, lid)):
                hull(wood, [(a * 2.1, math.sin(t) * 1.25, -1.35 + math.cos(t) * 1.35) for a in (-1, 1) for t in (0, 0.63, 1.26, 1.88, 2.51, PI)])
                for e in (-1.55, 1.55):
                    hull(iron, [(e + q * 0.2, math.sin(t) * 1.36, -1.35 + math.cos(t) * 1.46) for q in (-1, 1) for t in (0, 0.63, 1.26, 1.88, 2.51, PI)])
    chest(-7.6, -5.2, 28, 10, 6, 1.3, 0.5)
    chest(7.6, -3.4, -34, 8, -8, 1.1, 0.6, 48)

    def sword(x, z, l, yaw, lean, s=1.0):
        with at(mat((x, h(x, z) - 0.8, z), yaw, 0, lean, s)):
            bolt(iron, [(0, 0, 0), (0, l * 0.3, 0), (0, l * 0.63, 0)], [0.5, 0.55, 0.62], 0.2)
            hull(coin, [(a, l * 0.62 + b, c) for a, b, c in ((-1.5, 0.25, 0), (1.5, 0.25, 0), (-0.4, -0.15, 0.25), (0.4, -0.15, -0.25), (-0.4, 0.3, -0.25), (0.4, 0.3, 0.25))])
            wood.cyl((0, l * 0.62 + 0.2, 0), (0, l * 0.62 + 1.7, 0), 0.2, 0.2, 5)
            ball(ruby, (0, l * 0.62 + 2.0, 0), 0.4, 1)
    sword(3.6, -1.6, 7.0, 24, -16, 1.05)
    sword(-6.4, 1.6, 7.6, -20, 26, 1.1)
    sword(9.8, 4.6, 6.6, 50, -24, 1.05)
    # goblet and round shield
    with at(mat((1.8, h(1.8, -7.4) + 0.1, -7.4), 0, 30, 26, 1.15)):
        lathe(coin, [(0.9, 0), (0.3, 0.3), (0.22, 1.2), (0.9, 1.7), (1.1, 2.6), (0.85, 2.6), (0.5, 1.9)], 9)
    with at(mat((-2.6, h(-2.6, -6.6) + 1.1, -7.2), 10, -52, 0)):
        lathe(iron, [(2.0, 0), (2.0, 0.22), (1.6, 0.35)], 14)
        lathe(wood, [(1.62, 0.3), (0.8, 0.62), (0.7, 0.62)], 14)
        lathe(coin, [(0.72, 0.55), (0.5, 0.95), (0.02, 1.1)], 8)
    for k in range(15):
        a, r = U(0, TAU), math.sqrt(U(0.12, 0.9))
        x, z = math.cos(a) * 12.4 * r, math.sin(a) * 10.6 * r
        s = U(0.5, 0.9)
        n = (up(x, z) + Vector((U(-0.5, 0.5), 0, U(-0.5, 0.5)))).normalized()
        lathe(ruby if k % 2 else teal, [(0.05, -s), (s, 0.1 * s), (s * 0.62, 0.62 * s)], 6, (x, h(x, z) + s * 0.4, z), n)


@model("Dragon's Deep", (15, 36, 15), 4500)
def obsidian_spire(m):
    """Glassy obsidian blades that burst out of the floor like the claw of a dragon, molten along every edge."""
    dark = m.part("Obsidian", OBSID, "SmoothPlastic", collide=True, fidelity="Default")
    light = m.part("ObsidianLight", OBSID_L, "SmoothPlastic")
    glow = m.part("GlowMagma", G_LAVA, "Neon")
    hot = m.part("GlowHot", G_HOT, "Neon")
    rockp = m.part("Rock", (84, 62, 74), "Basalt")

    def blade(a0, r0, h, w, curl, lean, seam=True):
        """a: compass direction it stands in; curl: how far the tip bends back over the middle"""
        d, s = Vector((math.cos(a0), 0, math.sin(a0))), Vector((-math.sin(a0), 0, math.cos(a0)))
        pts = spline([d * r0 + Vector((0, -1, 0)), d * (r0 + lean) + Vector((0, h * 0.32, 0)), d * (r0 + lean * 0.7) + Vector((0, h * 0.68, 0)), d * (r0 - curl) + Vector((0, h, 0))], 9)
        ww = [w * k for k in (1.0, 1.06, 1.04, 0.98, 0.88, 0.74, 0.55, 0.32, 0.01)]
        # five-sided section: a sharp outer keel, two bright facets, a flat inside
        cols = [[], [], [], [], []]
        for i, p in enumerate(pts):
            p = Vector(p)
            t = (Vector(pts[min(i + 1, 8)]) - Vector(pts[max(i - 1, 0)])).normalized()
            o = (d - t * d.dot(t)).normalized()
            tw = 0.35 * math.sin(i * 0.5 + a0)
            ss = (s + o * tw).normalized()
            q = ww[i]
            for c, v in zip(cols, (o * 1.0 * q, o * 0.15 * q + ss * 0.95 * q, -o * 0.8 * q + ss * 0.5 * q, -o * 0.8 * q - ss * 0.5 * q, o * 0.15 * q - ss * 0.95 * q)):
                c.append(tuple(p + v))
        lm.loft(dark, [[c[i] for c in cols] for i in range(9)])
        mid = [tuple(Vector(p) * 0.0 + Vector(p)) for p in pts]
        lm.loft(light, [[tuple(Vector(cols[0][i]) * 1.002 + (Vector(cols[0][i]) - Vector(mid[i])) * 0.02), tuple(Vector(cols[1][i]) + (Vector(cols[1][i]) - Vector(mid[i])) * 0.03), mid[i]] for i in range(9)])
        if seam:  # molten line down the keel, broken in the middle
            for i0, i1 in ((0, 4), (5, 8)):
                k = [Vector(cols[0][i]) + d * 0.04 for i in range(i0, i1 + 1)]
                ws = [0.46 * ww[i] / w + 0.05 for i in range(i0, i1 + 1)]
                ws[-1] = 0.02
                bolt(glow, k, ws, 0.22, s.cross(Vector((0, 1, 0))))
    blade(-PI / 2 + 0.35, 1.2, 36, 3.3, 5.2, 1.6)
    blade(PI * 0.9, 3.0, 26.5, 2.7, 3.6, 2.6)
    blade(0.05, 3.2, 22, 2.6, 2.4, 2.6)
    blade(PI * 0.45, 2.8, 30, 2.7, 3.8, 2.4)
    blade(-PI * 0.74, 4.0, 15, 2.0, 0.6, 1.6)
    blade(-PI * 0.2, 4.0, 11.5, 1.9, 0.2, 1.5)
    blade(PI * 0.68, 4.2, 13, 1.8, 0.4, 1.4)
    t = tree(dark, light)
    for u0, y0, u1, y1, n, rm in ((-1.2, 24, 1.6, 1.0, 8, 0), (-13, 16, -11, 1, 6, 4.2), (8, 15, 7.4, 1, 6, 4.2), (15.4, 18, 16.4, 1, 6, 4.2)):
        fm = from_axis(t, 5.0, rmin=rm)
        z = [(p[0], p[1]) for p in zigzag((u0, y0, 0), (u1, y1, 0), n, 0.9)]
        crack(hot, fm, z, [0.05] + [0.42] * (len(z) - 2) + [0.6], 0.3)
    # splinters and a molten ring at the foot
    lava_pool(glow, hot, dark, 0, 0, 6.6, 6.6, 20, 0.3, 0)
    for k in range(9):
        a = TAU * k / 9 + U(-0.12, 0.12)
        rock(rockp, (math.cos(a) * 6.0, 0.1, math.sin(a) * 6.0), U(1.0, 1.6), (1.1, 0.75, 1.0), 11)
    for k in range(7):
        a = TAU * k / 7 + 0.3
        c = Vector((math.cos(a) * 5.4, -0.5, math.sin(a) * 5.4))
        shard(light if k % 2 else dark, c, c * 1.22 + Vector((0, U(3.0, 5.4), 0)), U(0.6, 0.95), 4, 0.3, 0.6)


@model("Dragon's Deep", (26, 32, 16), 4500)
def magma_fall(m):
    """A dragon's head carved out of the cliff spits a river of lava into a pool."""
    rk = m.part("Rock", (92, 70, 84), "Basalt", collide=True, fidelity="Default")
    light = m.part("RockLight", (146, 114, 126), "Basalt")
    head = m.part("Head", STONE, "Slate", smooth=38)
    bone = m.part("Horns", (232, 206, 164), "SmoothPlastic")
    glow = m.part("GlowLava", G_LAVA, "Neon", smooth=True)
    hot = m.part("GlowHot", G_HOT, "Neon")
    crust = m.part("Crust", (46, 30, 38), "Basalt")

    def column(x, z, h, r, n=6, part=rk):
        """rough basalt block standing on the floor, broken off at a slant"""
        ph = U(0, TAU)
        a, b = U(-1.2, 1.2), U(-1.2, 1.2)
        top = [p + Vector((0, a * math.cos(i) + b * math.sin(i), 0)) for i, p in enumerate(ring((x, h, z), r * 0.8, n, 0.12, phase=ph))]
        hull(part, ring((x, -1, z), r * 1.08, n, 0.1, phase=ph) + ring((x, h * 0.55, z), r, n, 0.1, phase=ph) + top)
    for x, z, h, r, lt in ((-10.2, 4.4, 15.5, 2.9, 0), (-6.6, 5.4, 24.0, 3.0, 0), (-2.6, 5.2, 30.0, 3.1, 0), (2.4, 5.4, 31.6, 3.1, 1), (6.8, 5.2, 26.0, 3.1, 0), (10.4, 4.6, 18.0, 2.8, 1),
                          (-8.6, 0.8, 10.0, 2.7, 1), (-4.8, 1.4, 17.0, 2.7, 0), (4.9, 1.6, 18.2, 2.8, 0), (9.0, 1.0, 11.5, 2.7, 0), (0, 2.6, 21.0, 3.6, 0),
                          (-11.0, -1.2, 5.4, 2.0, 0), (11.2, -1.0, 6.4, 2.0, 1), (-6.6, -2.4, 6.6, 2.1, 0), (6.8, -2.2, 7.4, 2.1, 0), (0.2, -1.6, 7.4, 3.3, 1)):
        column(x, z, h, r, 6, light if lt else rk)
    P = {"skin": head, "horn": bone, "teeth": bone, "eye": hot, "brow": light}
    with at(look((0, 22.4, 1.2), (0, -0.12, -1), scale=1.02)):
        dragon_head(P, 33, horns=0.8)

    def stream(pts, streaks=2, segs=7):
        """river of lava: flat rounded band with hotter threads on it; pts = (x, y, z, half width)"""
        s = spline(pts, max(8, len(pts) * 3))
        fr = sweep(glow, s, [(p[3], min(0.75, 0.3 + p[3] * 0.22)) for p in s], (1, 0, 0), segs)
        for k in range(streaks):
            u = (k + 0.5) / streaks * 1.5 - 0.75
            q, w = [], []
            for i, (p, t, n, sd, hw, hh) in enumerate(fr):
                e = u + 0.1 * math.sin(i * 1.1 + k * 2)
                sg = 1 if n.z < 0 or (abs(n.z) < 0.3 and n.y > 0) else -1
                q.append(p + sd * hw * e + n * sg * (hh * math.sqrt(max(0.05, 1 - e * e)) + 0.03))
                w.append(max(0.03, 0.16 * hw * (0.7 + 0.3 * math.sin(i * 1.7 + k))))
            w[0] = w[-1] = 0.03
            bolt(hot, q[1:], w[1:], 0.12, (0, 0.35, -1))
    stream([(0, 21.4, 1.0, 1.1), (0, 19.8, -3.4, 1.15), (0, 17.6, -6.4, 1.25), (0, 13.6, -7.1, 1.5), (0, 9.0, -6.6, 1.9), (0, 6.4, -5.9, 2.3), (0, 3.4, -6.4, 2.5), (0, 0.1, -7.0, 3.1)], 3)
    stream([(-7.6, 13.0, 5.6, 0.7), (-8.2, 12.2, 1.2, 0.95), (-8.9, 9.8, -1.4, 0.9), (-9.0, 5.8, -2.6, 1.0), (-8.8, 2.6, -4.0, 1.1), (-8.0, 0.1, -5.0, 1.4)], 1, 6)
    stream([(8.0, 17.2, 5.0, 0.7), (7.9, 15.6, 1.4, 0.9), (7.6, 11.4, -1.4, 0.9), (8.6, 7.0, -3.4, 0.9), (8.5, 3.0, -4.6, 1.0), (7.6, 0.1, -5.2, 1.3)], 1, 6)
    lava_pool(glow, hot, crust, 0, -4.2, 11.6, 3.6, 24, 0.4, 9)
    # the back of the cliff: magma shines through the cracks, broken blocks at the foot
    fm = from_front(tree(rk, light), -1)
    for u0, y0, u1, y1, n, w in ((3.2, 28.5, 0.6, 0, 9, 0.42), (-3.8, 22, -6.4, 0, 7, 0.34), (8.4, 17, 9.8, 0, 6, 0.32)):
        z = [(p[0], p[1]) for p in zigzag((u0, y0, 0), (u1, y1, 0), n, 1.0)]
        crack(glow, fm, z, [0.05] + [w] * (len(z) - 2) + [w * 1.5])
        a = z[len(z) // 2]
        crack(glow, fm, [a, (a[0] + 1.3, a[1] - 0.8), (a[0] + 1.5, a[1] - 2.4), (a[0] + 2.7, a[1] - 3.2)], [w * 0.8, w * 0.6, w * 0.5, 0.03])
    for x, h, rr in ((-9.0, 3.4, 1.5), (-3.4, 2.4, 1.4), (3.6, 4.2, 1.5), (6.6, 2.2, 1.2)):
        column(x, 7.3, h, rr, 5, light if h > 3 else rk)
    for k in range(13):
        a = PI + PI * k / 12
        c = (math.cos(a) * 11.6, 0.15, -4.0 + math.sin(a) * 3.5)
        rock(rk if k % 3 else light, c, U(0.9, 1.5), (1.15, 0.8, 0.95), 11)


def scaled_egg(part, r, h, cols=9, rows=9, bump=0.13):
    """egg standing on the origin, covered in overlapping scales (local space)"""
    def P(j, k, out=0.0):
        t = min(max(j / (rows + 1), 0), 1)
        a = PI * (1 - t)
        y = h * 0.5 - math.cos(PI - a) * h * 0.5
        y = h * (0.5 - 0.5 * math.cos(PI * t))
        w = r * math.sin(PI * t) ** 0.92 * (1.0 + 0.16 * math.cos(PI * t))
        an = TAU * (k + 0.5 * (j % 2)) / cols
        o = Vector((math.cos(an), 0.0, math.sin(an)))
        n = (o + Vector((0, -0.7 * math.cos(PI * t), 0))).normalized()
        return o * w + Vector((0, y, 0)) + n * out, n
    for j in range(-1, rows):
        for k in range(cols):
            odd = j % 2
            tip, n = P(max(j, 0), k if j >= 0 else k + 0.5, bump * r if j >= 0 else 0)
            foot, _ = P(max(j, 0), k if j >= 0 else k + 0.5)
            l, _ = P(j + 1, k - (0 if odd else 1))
            q, _ = P(j + 1, k + (1 if odd else 0))
            t, _ = P(min(j + 2, rows + 1), k)
            down = (tip - t).normalized() + n * 0.3  # the lip of a scale looks down the slope
            for tri, d in (((t, l, tip), n), ((t, tip, q), n), ((l, foot, tip), down), ((foot, q, tip), down)):
                a = (tri[1] - tri[0]).cross(tri[2] - tri[0])
                if a.length < 1e-4:
                    continue
                part.f([part.vv(p) for p in (tri if a.dot(d) > 0 else tri[::-1])])


@model("Dragon's Deep", (18, 9, 18), 2200)
def dragon_egg_nest(m):
    """Three huge dragon eggs about to hatch in a nest of obsidian splinters."""
    nest = m.part("Nest", (84, 62, 74), "Basalt")
    spl = m.part("Splinters", (128, 104, 128), "Basalt")
    eggs = [m.part("EggJade", (46, 176, 124), "SmoothPlastic"), m.part("EggViolet", (132, 70, 210), "SmoothPlastic"), m.part("EggPearl", (244, 222, 196), "SmoothPlastic")]
    glow = m.part("GlowCracks", G_LAVA, "Neon")
    lathe(nest, [(6.4, -0.6), (6.6, 0.4), (5.0, 0.9), (2.0, 0.7)], 14)
    for part, x, z, r, h, tilt, yaw, cu in ((eggs[0], -3.3, 0.6, 3.0, 8.4, 9, 160, -0.9), (eggs[1], 3.2, 1.4, 2.75, 7.6, 11, 30, 0.7), (eggs[2], 0.7, -3.2, 2.3, 6.3, 12, -70, 0.1)):
        with at(mat((x, 0.4, z), yaw, tilt)):
            scaled_egg(part, r, h, 8, 8, 0.1)
            core = bm.Part(m, "tmp", (0, 0, 0), "", 0, False, "", {})
            scaled_egg(core, r, h, 12, 8, 0.0)
        t = tree(core)
        mid = [bm.B2R(v.co) for v in core.bm.verts]  # the egg leans: wrap the crack round its real middle
        mx, mz = (sum(q[i] for q in mid) / len(mid) for i in (0, 2))
        core.bm.free()
        fm = from_axis(t, r, mx, mz)
        q = [(p[0], p[1]) for p in zigzag((cu, h * 0.99, 0), (cu + 0.2, h * 0.3, 0), 6, 0.5 * r / 3)]
        lift, edge = r * 0.1 + 0.08, -r * 0.03
        crack(glow, fm, q, [w * r / 3 for w in (0.2, 0.3, 0.3, 0.27, 0.24, 0.18, 0.02)], lift, edge, 0.9 * r / 3)
        e = r / 3
        for k in (2, 3, 4):
            a = q[k]
            sg = 1 if a[0] > q[k - 1][0] else -1  # branches leave on the outside of each corner
            crack(glow, fm, [a, (a[0] + sg * 0.75 * e, a[1] + 0.1), (a[0] + sg * 1.05 * e, a[1] - 0.75 * e), (a[0] + sg * 1.9 * e, a[1] - 0.8 * e)], [w * e for w in (0.24, 0.2, 0.15, 0.02)], lift, edge, 0.9 * e)
    # ring of splinters, leaning out like a crown of thorns
    for k in range(17):
        a = TAU * k / 17 + U(-0.08, 0.08)
        d = Vector((math.cos(a), 0, math.sin(a)))
        l = U(2.6, 4.6) if math.sin(a) > -0.4 else U(1.8, 2.8)
        shard(spl if k % 2 else nest, d * U(6.0, 6.6) + Vector((0, -0.6, 0)), d * U(8.2, 9.0) + Vector((U(-0.6, 0.6), l, U(-0.6, 0.6))), U(0.75, 1.1), 4, 0.35, 0.6)
    for k in range(10):
        a = TAU * k / 10 + 0.2
        rock(nest, (math.cos(a) * 6.3, 0.2, math.sin(a) * 6.3), U(1.0, 1.5), (1.2, 0.7, 1.0), 10)


@model("Dragon's Deep", (9, 32, 9), 4500)
def chain_pillar(m):
    """A broken pillar with a chain round it that once held something enormous."""
    st = m.part("Stone", STONE_L, "Slate", collide=True, fidelity="Default")
    light = m.part("StoneDark", (104, 84, 108), "Slate")
    iron = m.part("Chain", (58, 52, 74), "Metal", smooth=60)
    gold = m.part("Gold", GOLD, "Metal")
    glow = m.part("GlowMagma", G_LAVA, "Neon")
    lathe(light, [(4.5, -1), (4.4, 1.2), (3.9, 1.7), (3.9, 2.5), (3.3, 3.2)], 8, phase=PI / 8)
    torus(gold, (0, 2.95, 0), 3.35, 0.32, n=16)
    # fluted drums, each turned a little against the last one, the top one snapped
    y = 3.0
    for i, h in enumerate((6.2, 6.6, 6.0, 5.4)):
        n = 16
        dx, dz, ph = U(-0.25, 0.25), U(-0.25, 0.25), U(0, 0.4)
        def rg(y, r):
            return [(dx + math.cos(ph + TAU * k / n) * r * (1 if k % 2 else 0.88), y, dz + math.sin(ph + TAU * k / n) * r * (1 if k % 2 else 0.88)) for k in range(n)]
        r0, r1 = lerp(3.0, 2.5, i / 4), lerp(3.0, 2.5, (i + 1) / 4)
        top = rg(y + h, r1)
        if i == 3:
            top = [(p[0], p[1] + 2.4 * p[0] / r1 + (1.1 if k % 3 == 0 else -0.7) + 0.6, p[2]) for k, p in enumerate(top)]
        lm.loft(st, [rg(y, r0 * 0.93), rg(y + 0.35, r0), rg(y + h - 0.35, r1) if i < 3 else [(p[0], p[1] - 0.9, p[2]) for p in top], top if i == 3 else rg(y + h, r1 * 0.93)]
                + ([[(dx + (p[0] - dx) * 0.3, y + h - 1.0 + 0.6 * p[0], dz + (p[2] - dz) * 0.3) for p in top]] if i == 3 else []))  # broken surface sinks to the middle
        y += h
    hull(st, [(1.0, y - 1, -1.5), (2.2, y - 1, 0.6), (0.6, y - 1, 1.6), (1.9, y + 5.0, 0.0), (2.3, y + 2.4, 0.3), (0.6, y + 2.6, -0.5)])
    t = tree(st)
    fm = from_axis(t, 2.7)
    for u0, y0, u1, y1, n in ((-0.8, 27.5, 0.9, 13, 7), (8, 24, 6.6, 9, 6), (-5, 12, -4, 3.4, 4)):
        z = [(p[0], p[1]) for p in zigzag((u0, y0, 0), (u1, y1, 0), n, 0.7)]
        crack(glow, fm, z, [0.05] + [0.36] * (len(z) - 2) + [0.05], 0.26)
    # the chain: down round the pillar, its last links hang off the front
    n, turns = 20, 2.35
    P = []
    for i in range(n + 1):
        u = i / n
        a = -PI * 0.42 - u * TAU * turns
        R = 3.3 if u < 0.95 else 3.6
        P.append(Vector((math.cos(a) * R, 25.4 - 20.4 * u, math.sin(a) * R)))
    for i in range(len(P) - 1):
        c, d = (P[i] + P[i + 1]) / 2, P[i + 1] - P[i]
        o = Vector((c.x, 0, c.z)).normalized()
        link(iron, c, d, o if i % 2 else d.cross(o), d.length * 0.7, 1.12, 0.42, 8, 5)
    # shackle on the last link and a gold spike that pins the first one
    torus(iron, P[0] + Vector((0, 0.3, 0)) * 1.0, 1.2, 0.44, (P[0].x, 0, P[0].z), 10, 4)
    o = Vector((P[0].x, 0, P[0].z)).normalized()
    cone(gold, P[0] + o * 1.0, P[0] - o * 2.0, 0.5, 6)
    ball(gold, P[0] + o * 1.0, 0.75, 2, (1, 1, 1))


@model("Dragon's Deep", (24, 0.6, 15), 2200)
def magma_crack(m):
    """The floor has burst: black plates drift on glowing magma."""
    glow = m.part("GlowMagma", G_LAVA, "Neon")
    hot = m.part("GlowHot", G_HOT, "Neon")
    crust = m.part("Crust", (66, 46, 56), "Basalt")
    light = m.part("CrustLight", (112, 82, 92), "Basalt")

    # a long wandering tear, wide in the middle, with side arms
    def tear(p0, p1, wide, n, amp, y):
        z = zigzag((p0[0], p0[1], 0), (p1[0], p1[1], 0), n, amp)
        pts = [(p[0], y, p[1]) for p in z]
        w = [wide * math.sin(PI * (0.06 + 0.88 * i / (len(pts) - 1))) ** 0.8 * U(0.85, 1.1) for i in range(len(pts))]
        w[0] = w[-1] = 0.04
        return pts, w
    runs = []
    main, w = tear((-11.8, 1.2), (11.8, -1.4), 1.75, 9, 1.5, 0.14)
    runs.append((main, w))
    for i, e, ww in ((2, (-7.4, 7.2), 0.75), (3, (-4.6, -7.2), 0.8), (5, (3.6, 7.0), 0.9), (6, (5.0, -7.3), 0.75), (7, (10.0, 5.2), 0.6)):
        q, v = tear((main[i][0], main[i][2]), e, ww, 4, 0.7, 0.12)
        v[0] = ww
        runs.append((q, v))
    for q, v in runs:
        bolt(glow, q, v, 0.12, (0, 1, 0))
        bolt(hot, [(p[0], p[1] + 0.07, p[2]) for p in q], [k * 0.42 for k in v], 0.1, (0, 1, 0))
    # broken edges tipped up along the tears
    for q, v in runs:
        for i in range(len(q) - 1):
            a, b = Vector(q[i]), Vector(q[i + 1])
            d = (b - a)
            L = d.length
            d.normalize()
            s = Vector((-d.z, 0, d.x))
            for sd in (-1, 1):
                k0 = 0.0
                while k0 < L - 0.5:
                    ln = min(U(1.5, 2.6), L - k0)
                    wa, wb = lerp(v[i], v[i + 1], k0 / L), lerp(v[i], v[i + 1], (k0 + ln) / L)
                    if wa + wb > 0.35:
                        o = U(0.9, 1.7)
                        p0, p1 = a + d * (k0 + 0.1), a + d * (k0 + ln - 0.1)
                        i0, i1 = s * sd * (wa * 0.86 + 0.02), s * sd * (wb * 0.86 + 0.02)
                        up = Vector((0, 1, 0))
                        g0, g1 = Vector((p0.x, 0, p0.z)), Vector((p1.x, 0, p1.z))
                        clear = all(min(((g0 + g1) / 2 + s * sd * 0.8 + (i0 + i1) / 2 - Vector((r[0], 0, r[2]))).length for r in rq) > 0.7 for rq, _ in runs if rq is not q)
                        if clear:
                            hh = U(0.34, 0.62)
                            hull(light if U(0, 1) < 0.3 else crust, [g0 + i0 + up * hh, g1 + i1 + up * hh * U(0.8, 1), g0 + i0 - up * 0.3, g1 + i1 - up * 0.3, g0 + i0 + s * sd * o - up * 0.15, g1 + i1 + s * sd * o * U(0.6, 1.1) - up * 0.15,
                                                                   (g0 + g1) / 2 + (i0 + i1) / 2 + s * sd * o * 1.25 - up * 0.2])
                    k0 += ln
    # islands of crust in the widest part
    for i in (3, 4, 5, 6):
        c = (Vector(main[i]) + Vector(main[min(i + 1, 9)])) / 2
        rock(crust, (c.x, 0.24, c.z), U(0.5, 0.8), (1.3, 0.3, 0.9), 9)


@model("Dragon's Deep", (34, 15, 16), 4500)
def bone_giant(m):
    """A dragon as big as a ship died here: its ribs stand in the ash and one clawed hand still grips the floor."""
    bone = m.part("Bone", BONE, "Limestone", collide=True, fidelity="Default", smooth=42)
    dark = m.part("BoneDark", (188, 158, 126), "Limestone", smooth=42)
    claw = m.part("Claws", OBSID, "SmoothPlastic")
    gold = m.part("Gold", GOLD, "Metal")
    ash = m.part("Ash", (88, 58, 62), "Sand")
    glow = m.part("GlowEmbers", G_LAVA, "Neon")

    def shaft(part, a, b, r, knob=1.45, segs=7):
        """long bone: thin in the middle, a knuckle at both ends"""
        a, b = Vector(a), Vector(b)
        d = b - a
        part.tube([a, a + d * 0.1, a + d * 0.24, a + d * 0.5, a + d * 0.76, a + d * 0.9, b], [r * 0.8, r * knob, r * 1.05, r * 0.85, r * 1.0, r * knob * 0.92, r * 0.7], segs=segs)
    # spine: arches out of the ash and goes back in
    sp = spline([(-3.0, 4.6, 1.6), (0.8, 10.0, 1.2), (5.4, 12.6, 0.8), (10.4, 11.2, 0.4), (14.6, 5.6, 0.2), (16.4, -0.6, 0.4)], 11)
    for i in range(10):
        a, b = Vector(sp[i]), Vector(sp[i + 1])
        d = (b - a).normalized()
        up = Vector((0, 0, 1)).cross(d)
        up = up if up.y > 0 else -up
        k = 1.0 - 0.045 * abs(i - 4)
        hull(bone, ring(a + d * 0.12, 1.15 * k, 6, 0.05, d) + ring(b - d * 0.42, 1.0 * k, 6, 0.05, d) + ring((a + b) / 2, 0.85 * k, 6, 0, d))
        fin(dark, (a + b) / 2 + up * 0.6 * k, d * (1 if d.y < 0 or i < 4 else 1), up, Vector((0, 0, 1)), 2.6 * k, 0.75, 0.3, 0.35)
    # ribs: curve out from the spine and stand in the ash; one is snapped
    for i, reach, cut in ((2, 5.4, 1), (3, 6.6, 1), (4, 7.2, 1), (5, 7.2, 1), (6, 6.8, 1), (7, 5.6, 1)):
        p = Vector(sp[i])
        for sd in (-1, 1):
            c = 0.52 if (i, sd) in ((4, -1), (6, 1)) else 1.0
            q = spline([p + Vector((0, 0.1, sd * 0.6)), (p.x + 0.4, p.y + 0.5, p.z + sd * reach * 0.62), (p.x + 0.9, p.y * 0.55, p.z + sd * reach), (p.x + 0.6, 0.8, p.z + sd * reach * 0.86), (p.x + 0.2, -1.0, p.z + sd * reach * 0.62)], 11)
            k = max(4, int(11 * c))
            q = q[:k]
            r = [lerp(0.78, 0.5, j / 10) * (1.2 if j == 0 else 1) for j in range(k)]
            if c < 1:
                r[-1] *= 0.75
            else:
                r[-1] = 0.3
            bone.tube(q, r, segs=5)
            if c < 1:  # splintered end
                e, d = Vector(q[-1]), (Vector(q[-1]) - Vector(q[-2])).normalized()
                shard(bone, e - d * 0.4, e + d * 1.3 + Vector((0.3, 0, 0)), 0.42, 4)
    # forearm out of the ground, a broad palm, and a hand spread wide that digs its claws in
    cx = -11.2
    shaft(bone, (cx + 1.6, -1.0, 7.0), (cx - 0.7, 9.0, 3.0), 1.0)
    shaft(dark, (cx + 4.0, -1.0, 6.0), (cx + 1.3, 8.8, 2.8), 0.8)
    torus(gold, (cx + 1.4, 4.6, 4.6), 2.5, 0.55, (0.24, 1, 0.42), 12, 5)
    for k in range(5):
        an = PI + PI * k / 4
        ball(glow, Vector((cx + 1.4, 4.6, 4.6)) + Vector((math.cos(an) * 2.9, -math.cos(an) * 0.7 - math.sin(an) * 1.2, math.sin(an) * 2.7)), 0.55, 1)
    for x, z in ((-1.6, 2.0), (0.2, 1.7), (1.9, 2.0), (0.4, 3.3)):
        rock(bone, (cx + x, 9.7, z), 1.25, (1, 0.8, 1), 11)
    for k, (dx, h, ln) in enumerate(((-5.6, 9.6, -4.6), (-2.1, 11.6, -6.4), (1.9, 11.9, -6.7), (5.3, 10.2, -5.2))):
        a, b, c = (cx + dx * 0.72, h, ln * 0.12), (cx + dx * 1.0, h * 0.66, ln * 0.72), (cx + dx * 1.04, 2.6, ln)
        shaft(bone, (cx + dx * 0.24, 9.6, 1.6), a, 0.72, 1.4, 6)
        shaft(bone, a, b, 0.72, 1.42, 6)
        shaft(bone, b, c, 0.62, 1.42, 6)
        claw.tube(spline([(c[0], c[1] + 0.5, c[2] + 0.1), (c[0], 1.1, c[2] - 1.0), (c[0], -0.9, c[2] - 0.5)], 5), [0.86, 0.8, 0.62, 0.38, 0.03], segs=6)
    shaft(bone, (cx + 2.2, 8.9, 1.8), (cx + 5.2, 5.6, 0.6), 0.66, 1.4, 6)
    shaft(bone, (cx + 5.2, 5.6, 0.6), (cx + 6.0, 2.2, -0.9), 0.6, 1.4, 6)
    claw.tube(spline([(cx + 6.0, 2.6, -0.8), (cx + 6.1, 1.0, -1.7), (cx + 5.9, -0.8, -1.3)], 4), [0.76, 0.68, 0.42, 0.03], segs=6)
    # ash drifts it lies in, embers in the ash
    for x, z, rx, ry, rz in ((8.5, 0, 9.0, 1.3, 5.6), (-9.0, 5.4, 4.4, 1.6, 2.6), (-11.4, -5.2, 6.2, 0.7, 2.6)):
        with at(mat((x, 0, z), U(-6, 6), scale=(rx, ry, rz))):
            lm.loft(ash, [[(math.cos(TAU * k / 14) * r * (1 + 0.07 * math.sin(k * 2.3 + x)), y, math.sin(TAU * k / 14) * r * (1 + 0.07 * math.sin(k * 2.3 + x))) for k in range(14)] for r, y in ((1.0, -0.4), (0.8, 0.45), (0.45, 0.85), (0.1, 1.0))])
    for k in range(9):
        x, z = U(2, 14), U(-4, 4)
        ball(glow, (x, 0.9, z), U(0.2, 0.38), 1)


# ---------------------------------------------------------------------------------------------
# build, export, pictures
# ---------------------------------------------------------------------------------------------
ZONES = {"Thunder Reef": {"floor": (44, 50, 78), "water": (36, 50, 104), "sun": (0.86, 0.92, 1.0), "sky": (0.62, 0.74, 1.0)},
         "Dragon's Deep": {"floor": (52, 26, 30), "water": (70, 18, 34), "sun": (1.0, 0.9, 0.78), "sky": (1.0, 0.72, 0.66)}}


CLEAR = {"ThunderArch": (22, 17), "DragonGate": (20, 20)}


def blocked(m, w, h):
    """rays through the opening along Z, every half stud: where something is in the way"""
    t = tree(*m.parts)
    bad = []
    for i in range(int(w * 2) + 1):
        for j in range(1, int(h * 2) + 1):
            x, y = -w / 2 + i / 2, j / 2
            if t.ray_cast(Vector((x, y, -40)), Vector((0, 0, 1)))[0]:
                bad.append((x, y))
    return bad


def build(names):
    bm.clear_scene()
    out = []
    for name, zone, size, limit, fn in BUILD:
        if names and name not in names:
            continue
        rng.seed(zlib.crc32(name.encode()))
        m = bm.Model(name, " ".join(fn.__doc__.split()))
        fn(m)
        m.parts = [p for p in m.parts if len(p.bm.verts)]
        if name in CLEAR:
            bad = blocked(m, *CLEAR[name])
            print(name, "opening", CLEAR[name], "is clear" if not bad else f"BLOCKED at {len(bad)} points: {bad[:8]}")
        empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs, parts = [1e9] * 3, [-1e9] * 3, {}
        for p in m.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                mins = [min(a, b) for a, b in zip(mins, q)]
                maxs = [max(a, b) for a, b in zip(maxs, q)]
        for p in m.parts:
            smooth = p.extra.pop("smooth", False)
            obj = p.finish(empty)
            if smooth:
                me = obj.data
                w = bmesh.new()
                w.from_mesh(me)
                w.to_mesh(me)
                w.free()
                me.shade_smooth()
                me.set_sharp_from_angle(angle=math.radians(smooth if smooth is not True else 50))
            paint(obj, p)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency, "collide": p.collide,
                               "fidelity": p.fidelity, "smooth": bool(smooth), "tris": sum(len(q.vertices) - 2 for q in obj.data.polygons)}
        tris = sum(v["tris"] for v in parts.values())
        sz = [maxs[0] - mins[0], maxs[1], maxs[2] - mins[2]]
        off = [round(100 * (a / b - 1)) for a, b in zip(sz, size)]
        warn = "  !! " + " ".join(w for w, bad in (("TRIS", tris > limit), ("PARTS", len(parts) > 7), ("SIZE", max(map(abs, off[:1] + off[2:] + ([off[1]] if size[1] > 2 else []))) > 15)) if bad)
        print(f"{name}: {sz[0]:.1f} x {sz[1]:.1f} x {sz[2]:.1f} (off {off} %), y from {mins[1]:.2f}, x {mins[0]:.1f}..{maxs[0]:.1f}, z {mins[2]:.1f}..{maxs[2]:.1f}, {tris}/{limit} tris, {len(parts)} parts",
              {k: v["tris"] for k, v in parts.items()}, warn if len(warn) > 5 else "")
        out.append({"name": name, "zone": zone, "note": m.note, "empty": empty, "min": mins, "max": maxs, "parts": parts, "tris": tris, "limit": limit})
    return out


def paint(obj, p):
    """preview look of a part: neon lit the way the game draws it, metal, see-through"""
    mt = obj.data.materials[0]
    n = mt.node_tree.nodes["Principled BSDF"]
    lin = tuple(bm.srgb_to_lin(c) for c in p.color) + (1.0,)
    n.inputs["Base Color"].default_value = lin
    if p.material == "Neon":
        n.inputs["Base Color"].default_value = (0, 0, 0, 1)
        n.inputs["Emission Color"].default_value = lin
        n.inputs["Emission Strength"].default_value = 1.0
    elif p.material in ("Metal", "Foil"):
        n.inputs["Roughness"].default_value = 0.38
        n.inputs["Metallic"].default_value = 0.35
    if p.transparency:
        n.inputs["Alpha"].default_value = 1 - p.transparency
        n.inputs["Roughness"].default_value = 0.2


def export(items):
    man = {"version": 1, "models": {}}
    for it in items:
        man["models"][it["name"]] = {"bboxMin": [round(v, 4) for v in it["min"]], "bboxMax": [round(v, 4) for v in it["max"]], "parts": it["parts"],
                                     "id": it["name"], "note": it["note"], "zone": it["zone"], "tris": it["tris"]}
    with open(os.path.join(ROOT, "models", KIT + "_manifest.json"), "w", newline="\n") as fh:
        json.dump(man, fh, indent=1)
    path = os.path.join(ROOT, "models", KIT + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", path, os.path.getsize(path) // 1024, "KB,", len(items), "models,", sum(i["tris"] for i in items), "triangles")


class Studio:
    def __init__(self, zone, samples):
        z = ZONES[zone]
        sc = self.sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 3
        sc.cycles.transparent_max_bounces = 6
        sc.view_settings.view_transform = "Raw"
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_depth = "16"
        w = bpy.data.worlds.new("W")
        w.use_nodes = True
        nt = w.node_tree
        bg = nt.nodes["Background"]
        water = tuple(bm.srgb_to_lin(c) for c in z["water"]) + (1,)
        # the camera sees the zone's water, the models get a soft light of the same mood
        lp, mix, sky = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBackground")
        sky.inputs[0].default_value = (*z["sky"], 1)
        sky.inputs[1].default_value = 0.62
        bg.inputs[0].default_value = water
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(sky.outputs[0], mix.inputs[1])
        nt.links.new(bg.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["World Output"].inputs["Surface"])
        sc.world = w
        self.cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        self.cam.data.clip_end = 4000
        sc.collection.objects.link(self.cam)
        sc.camera = self.cam
        self.sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        self.sun.data.energy, self.sun.data.angle, self.sun.data.color = 2.9, 0.1, z["sun"]
        sc.collection.objects.link(self.sun)
        me = bpy.data.meshes.new("Floor")
        me.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
        self.floor = bpy.data.objects.new("Floor", me)
        me.materials.append(self.mat("Floor", z["floor"]))
        sc.collection.objects.link(self.floor)
        self.extra = [self.cam, self.sun, self.floor]
        self.people = []

    def mat(self, name, color):
        m = bpy.data.materials.new("PV_" + name)
        m.use_nodes = True
        n = m.node_tree.nodes["Principled BSDF"]
        n.inputs["Base Color"].default_value = tuple(bm.srgb_to_lin(c) for c in color) + (1,)
        n.inputs["Roughness"].default_value = 0.9
        return m

    def person(self, x, z):
        """5 studs tall, as big as a player"""
        me = bpy.data.meshes.new("Person")
        V, F = [], []
        for (cx, cy, sx, sy, sz) in ((0, 1.0, 2, 2, 1), (0, 3.0, 2, 2, 1), (-1.5, 3.0, 0.98, 2, 1), (1.5, 3.0, 0.98, 2, 1), (0, 4.5, 1.2, 1.1, 1.1)):
            b = len(V)
            V += [tuple(bm.R2B(x + cx + a * sx / 2, cy + q * sy / 2, z + c * sz / 2)) for a in (-1, 1) for q in (-1, 1) for c in (-1, 1)]
            F += [[b + i for i in f] for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
        me.from_pydata(V, [], F)
        o = bpy.data.objects.new("Person", me)
        me.materials.append(bpy.data.materials.get("PV_Person") or self.mat("Person", (235, 235, 240)))
        self.sc.collection.objects.link(o)
        self.extra.append(o)
        self.people.append(o)

    def shoot(self, frm, to, lens, path, w, h):
        s, cam = self.sc, self.cam
        cam.location = bm.R2B(*frm)
        d = bm.R2B(*to) - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        flat_ = Vector((d.x, d.y, 0)).normalized()
        side = Vector((-flat_.y, flat_.x, 0))
        self.sun.rotation_euler = (-flat_ * 0.9 + side * 0.75 + Vector((0, 0, 1.25))).to_track_quat("Z", "Y").to_euler()
        s.render.resolution_x, s.render.resolution_y = w, h
        tmp = os.path.splitext(path)[0] + "_tmp.exr"
        s.render.filepath = tmp
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        develop(tmp, path)
        os.remove(tmp)
        print("PICTURE", path, f"{time.time() - t0:.0f}s")

    def close(self):
        for o in self.extra:
            bpy.data.objects.remove(o, do_unlink=True)


def develop(src, dst):
    """linear picture -> png, with neon drawn 1.6x and the soft bloom the game puts round it"""
    im = bpy.data.images.load(src)
    w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, -1)[:, :, :3]
    bpy.data.images.remove(im)
    sat = a.max(2)
    hot = np.where((sat > 0.72)[..., None], a, 0)
    hot = np.minimum(hot, 1.4)
    glow = np.zeros_like(a)
    for r in (max(2, w // 260), max(4, w // 90), max(8, w // 36)):
        g = hot
        for _ in range(2):
            for ax in (0, 1):
                k = 2 * r + 1
                pad = [(0, 0)] * 3
                pad[ax] = (r + 1, r)
                c = np.cumsum(np.pad(g, pad, mode="edge"), axis=ax, dtype=np.float64)
                g = ((np.take(c, range(k, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - k), ax)) / k).astype(np.float32)
        glow += g / 3
    a = a + glow * 0.55
    a = np.clip(a, 0, 1)
    s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    out = bpy.data.images.new("out", w, h)
    px = np.ones((h, w, 4), np.float32)
    px[:, :, :3] = s
    out.colorspace_settings.name = "Non-Color"
    out.pixels = px.ravel()
    out.file_format = "PNG"
    out.filepath_raw = dst
    out.save()
    bpy.data.images.remove(out)


def lay_out(items, cols, gap=5.0):
    """puts the pieces of one sheet side by side; returns the width and height of the group"""
    x = 0
    w = [i["max"][0] - i["min"][0] for i in items]
    total = sum(w) + gap * (len(items) - 1)
    x = -total / 2
    for it, wi in zip(items, w):
        it["x"] = x - it["min"][0]
        it["empty"].location = bm.R2B(it["x"], 0, 0)
        x += wi + gap
    return total, max(i["max"][1] for i in items)


def show(items, only):
    names = {i["name"] for i in only}
    for it in items:
        for ch in it["empty"].children:
            ch.hide_render = it["name"] not in names


def view_dir(v):
    return {"f": (-0.42, 0.2, -1.0), "s": (-1.0, 0.16, -0.18), "b": (0.5, 0.3, 1.0), "t": (-0.3, 1.1, -0.9), "n": (0.0, 0.05, -1.0), "u": (-0.35, -0.02, -1.0)}[v]


def quick(items):
    out = arg("out")
    os.makedirs(out, exist_ok=True)
    W, H = (int(v) for v in arg("size", "760x620").split("x"))
    for zone in ZONES:
        mine = [i for i in items if i["zone"] == zone]
        if not mine:
            continue
        st = Studio(zone, int(arg("samples", "12")))
        for it in mine:
            show(items, [it])
            it["empty"].location = (0, 0, 0)
            sz = [b - a for a, b in zip(it["min"], it["max"])]
            c = [(a + b) / 2 for a, b in zip(it["min"], it["max"])]
            st.person(it["max"][0] + 2.5, it["min"][2] + 1)
            for v in arg("views", "f"):
                d = Vector(view_dir(v)).normalized()
                r = max(max(sz[0], sz[2]) * 0.62, sz[1] * 0.62 * W / H) / math.tan(math.atan(18 / 50))
                r += max(sz[2], sz[0]) * 0.3
                frm = Vector((c[0], max(c[1], 1), c[2])) + d * r
                frm.y = max(frm.y, 1.2)
                st.shoot(frm, (c[0], max(sz[1] * 0.47, 0.3), c[2]), 50, os.path.join(out, f"{it['name']}_{v}.png"), W, H)
            for p in st.people:
                p.hide_render = True
        st.close()


def sheets(items):
    prev = os.path.join(ROOT, "previews")
    for zone, tag in (("Thunder Reef", "ThunderReef"), ("Dragon's Deep", "DragonsDeep")):
        mine = {i["name"]: i for i in items if i["zone"] == zone}
        st = Studio(zone, 16)
        for k, names in enumerate(SHEETS[zone]):
            group = [mine[n] for n in names]
            show(items, group)
            w, h = lay_out(group, len(group))
            for p in st.people:
                p.hide_render = True
            st.person(w / 2 + 3.5, -2)
            W, H = 1600, 800
            r = max((w + 8) * 0.5, h * 0.62 * W / H) / (18 / 40)
            st.shoot((-r * 0.16 + 1, h * 0.42 + r * 0.16, -r), (1, h * 0.43, 0), 40, os.path.join(prev, f"{KIT}_{tag}{k + 1}.png"), W, H)
        for p in st.people:
            p.hide_render = True
        # one scene of the zone, the way a player meets it
        show(items, list(mine.values()))
        for it in mine.values():
            it["empty"].location = bm.R2B(0, -500, 0)
        extra = []
        for name, x, z, yaw in SCENES[zone]["place"]:
            it = mine[name]
            e = bpy.data.objects.new("PV", None)
            bpy.context.scene.collection.objects.link(e)
            for ch in it["empty"].children:
                c = ch.copy()
                bpy.context.scene.collection.objects.link(c)
                c.parent = e
                extra.append(c)
            e.location = bm.R2B(x, 0 if name != "StormCloud" else 26, z)
            e.rotation_euler = (0, 0, math.radians(yaw))
            extra.append(e)
        st.person(*SCENES[zone]["person"])
        st.shoot(*SCENES[zone]["cam"], os.path.join(prev, f"{KIT}_{tag}_Scene.png"), 1600, 880)
        for o in extra:
            bpy.data.objects.remove(o, do_unlink=True)
        st.close()
    x = 0
    for it in items:  # a tidy row for the .blend
        it["empty"].location = bm.R2B(x - it["min"][0], 0, 0 if it["zone"] == "Thunder Reef" else 70)
        x += it["max"][0] - it["min"][0] + 6
        if it["name"] == "BoltPatch":
            x = 0
    show(items, items)


SHEETS = {"Thunder Reef": [("StormSpire", "ThunderArch", "LightningRod"), ("TeslaCoral", "BoltCrystals", "PlasmaOrb", "StormBuoy"), ("StormCloud", "BoltPatch")],
          "Dragon's Deep": [("DragonGate", "DragonStatue"), ("ObsidianSpire", "MagmaFall", "ChainPillar"), ("DragonHoard", "DragonEggNest"), ("BoneGiant", "MagmaCrack")]}
SCENES = {"Thunder Reef": {"place": [("ThunderArch", 0, 0, 0), ("StormSpire", -36, 14, 15), ("StormSpire", 44, 40, 130), ("LightningRod", 27, -8, 0), ("StormCloud", -22, 44, 10),
                                     ("StormCloud", 40, 10, -20), ("BoltCrystals", -24, -14, 10), ("TeslaCoral", 32, 12, -30), ("PlasmaOrb", -13, -26, 0), ("StormBuoy", 14, 34, 20), ("BoltPatch", 4, -20, 0),
                                     ("BoltCrystals", 17, -30, 70)],
                           "person": (0, -6), "cam": ((-10, 13, -72), (1, 14, 0), 30)},
          "Dragon's Deep": {"place": [("DragonGate", 0, 0, 0), ("ObsidianSpire", -38, 12, 0), ("ObsidianSpire", 46, 34, 120), ("MagmaFall", 38, 8, -20), ("DragonStatue", -26, 44, 10), ("ChainPillar", -27, -10, 0),
                                      ("DragonHoard", 0, 36, 0), ("DragonEggNest", 24, -18, 0), ("MagmaCrack", -2, -26, 10), ("BoneGiant", -30, -30, 25)],
                            "person": (0, -6), "cam": ((-6, 14, -76), (1, 15, 0), 30)}}


def main():
    t0 = time.time()
    only = arg("only")
    items = build(only.split(",") if only else None)
    if QUICK:
        if arg("out"):
            quick(items)
        return
    bad = [i["name"] for i in items if i["tris"] > i["limit"] or len(i["parts"]) > 7]
    if bad:
        raise SystemExit("over the limit: " + ", ".join(bad))
    export(items)
    sheets(items)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, KIT + ".blend"))
    print("SAVED", KIT, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
