"""Fish batch 7b: five cephalopods, rebuilt to be the stars of the collection - Kraken, Storm Kraken, Star Kraken,
Mirror Kraken (Mythic) and Giant Squid (Legendary). Toolkit and rules of fish_batch4.py / 5b / 5c: objects are
"<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, "Arm<n>_<seg>" = the joints of an arm. New here:
  * hit(): shoots a ray at a skin, so eyes, marks and mouths sit exactly on whatever shape the head has
  * orb(): a hero eye for full-screen close-ups (dark ring, two-tone iris, shaped pupil, lids)
  * tentacle(): an arm with a constant "underside" that carries real cup-shaped suckers; its last ring overlaps the
    piece before it, so no gap opens when the swim code bends it
  * what an arm HOLDS rigidly (mast, helm, galaxy) is held by a "Head_arm", which does not swim, so nothing slips

    python assets/blender/run_slot.py fish_batch7b.py export
    python assets/blender/run_slot.py fish_batch7b.py tiles [only=Kraken,GiantSquid] [quick] [views=a+side+front+eye+back]
    python assets/blender/fish_batch7b.py sheet            puts the tiles together (needs Pillow)
"""
import json
import math
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
import fish_batch5b as f5  # noqa: E402
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (BONE, INK, LOD, SPACING, TAU, V, WHITE, Body, Fish, Geo, R, S, T, annulus, arg, body, both, cone, crystal, curve,  # noqa: E402
                         cut_geo, dome, ell, fan, fin, flat, frame, frames, grid_faces, horn, join, mix, rad, shade, smooth, star, stats, tube, unit)
from fish_batch5b import bolt, slab, stick  # noqa: E402
from fish_batch5c import clean, lathe, swirl, to_scene, token, torus  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB7B_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb7b"), "tiles")
NAME = "FishBatch7b"
MAXPARTS, MAXTRIS = 45, 9000
RARITY, ALL = {}, {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


def neon(c, k=0.65):
    """the game draws neon about 1.6 times as bright: the weaker channels go down so the colour stays a colour"""
    m = max(c)
    return tuple(int(x if x >= m - 2 else x * k) for x in c)


# ------------------------------------------------------------------------------- shapes for these five
def hull(b, n=16, seg=22, t0=0.0, t1=1.0):
    """the closed skin of a Body in one piece"""
    ts, ang = np.linspace(t0, t1, n), np.linspace(0, 360, seg, endpoint=False) + 90
    G = [np.repeat(b.c(t0)[None], seg, 0)] + [np.array([b.pt(t, a) for a in ang]) for t in ts] + [np.repeat(b.c(t1)[None], seg, 0)]
    mid = [b.c(t0)] + [b.c(t) for t in ts] + [b.c(t1)]
    v = np.concatenate(G)
    f = grid_faces(len(G), seg, True)
    return Geo(v, smooth(v, f, np.repeat(np.array(mid), seg, 0)), f)


def hit(g, o, d):
    """where a ray from o along d first meets a skin: (point, normal), or None"""
    o, d = np.asarray(o, float), unit(np.asarray(d, float))
    a, b, c = (g.v[g.f[:, k]] for k in range(3))
    e1, e2 = b - a, c - a
    p = np.cross(d, e2)
    det = np.sum(e1 * p, 1)
    ok = np.abs(det) > 1e-10
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - a
    u = np.sum(s * p, 1) * inv
    q = np.cross(s, e1)
    v = (q @ d) * inv
    t = np.sum(e2 * q, 1) * inv
    ok &= (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-6)
    if not ok.any():
        return None
    i = np.where(ok)[0][np.argmin(t[ok])]
    n = unit(g.n[g.f[i, 0]] * (1 - u[i] - v[i]) + g.n[g.f[i, 1]] * u[i] + g.n[g.f[i, 2]] * v[i])
    return o + d * t[i], n if n @ d < 0 else -n


def ahead(g, x, z, lift=0.0):
    """the point of a face straight ahead of (x, z)"""
    h = hit(g, (x, 9, z), (0, -1, 0))
    assert h, (x, z)
    return h[0] + h[1] * lift


def drawn(g, pts, r, seg=5, lift=0.0, sub=3, cast=None, taper=None):
    """a line drawn on a skin through the points (x, z) seen from the front; cast(x, z) = another way to look"""
    p = np.array(pts, float)
    q = np.array([p[i] + (p[i + 1] - p[i]) * u for i in range(len(p) - 1) for u in np.linspace(0, 1, sub, endpoint=False)] + [p[-1]])
    P = np.array([(cast or (lambda x, z: ahead(g, x, z, lift)))(x, z) for x, z in q])
    rr = np.broadcast_to(r, (len(P),)) if taper is None else r * np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(taper)), taper)
    return stick(P, rr, seg, cap=True)


def cap(g, ang, r, seg=20, rings=2, th=None, hole=0.0):
    """A patch of a unit ball round the direction g whose edge lies ang(theta) degrees out. hole = where it starts:
    the layers of an eye are rings that only just reach under the next one, so none can poke through another."""
    th = np.linspace(0, TAU, seg, endpoint=False) if th is None else np.asarray(th)
    e, h = np.array([rad(ang(a)) for a in th]), rad(hole)
    p = np.concatenate([np.stack([np.sin(h + (e - h) * q) * np.cos(th), np.sin(h + (e - h) * q) * np.sin(th), np.cos(h + (e - h) * q)], 1) for q in np.linspace(0, 1, rings + 1)])
    m = Geo(p, p, grid_faces(rings + 1, len(th), True)).xf(frame((0, 0, 0), g, (0, 1, 0)))
    return Geo(m.v * r, m.n, m.f)


def spiky(n, a0, a1, off=90):
    """edge function and angles for a star with n points"""
    th = np.array([rad(off) + math.pi * i / n for i in range(2 * n)])
    k = {round(t % TAU, 5): (a1 if i % 2 == 0 else a0) for i, t in enumerate(th)}
    return (lambda t: k[round(t % TAU, 5)]), th


def starry(n, a0, a1, q):
    """like spiky, for few points: its straight edges get q - 1 points in between, or the layer below shows through"""
    c = [V(math.cos(rad(90) + math.pi * i / n), math.sin(rad(90) + math.pi * i / n), 0) * (a1 if i % 2 == 0 else a0) for i in range(2 * n)]
    e = [c[i] * (1 - j / q) + c[(i + 1) % (2 * n)] * j / q for i in range(2 * n) for j in range(q)]
    th = np.array([math.atan2(x[1], x[0]) for x in e])
    edge = {round(float(a), 6): float(np.linalg.norm(x)) for a, x in zip(th, e)}
    return (lambda a: edge[round(float(a), 6)]), th


def orb(f, pos, out, size, iris, ray, rim, white=WHITE, pupil=("round", 27), look=(0.08, 0.0), bulge=0.74, iris_deg=50, rays=(10, 34, 44), lid=None, tilt=0, low=None, lid_rgb=None,
        sides=(1, -1), pupil_rgb=INK, shine=WHITE, lidpart="Head_lid", up=(0, 0, 1), seg=24, shine_k=1.0):
    """The eye a whole cutscene looks into. iris, ray = its two (glowing) tones, rim = the dark ring round it."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = unit(V(look[0], look[1], 1))
    kind, deg = pupil[:2]
    inner = deg * 0.62 if kind == "round" else deg * pupil[2] * 0.8 if kind in ("slit", "bar") else deg * pupil[3] * 0.9
    L = [("Eye", dome((0, 0, 1), 1, 104, seg - 4, 5), white, ""),
         ("Eye_rim", cap(g, lambda a: iris_deg + 5, 1.018, seg, 1, hole=iris_deg - 1.5), rim, ""),
         ("Eye_iris", cap(g, lambda a: iris_deg, 1.034, seg, 2, hole=min(inner, 18)), iris, "n")]
    if rays:
        fn, th = starry(rays[0], rays[1], rays[2], 3) if rays[0] < 8 else spiky(*rays)
        L.append(("Eye_ray", cap(g, fn, 1.060, rings=3 if kind == "slit" and lid and lid > 0.47 else 2, th=th, hole=min(inner, 18)), ray, "n"))
    if kind == "slit":  # an upright cat's eye
        w = pupil[2]
        fn, th = (lambda a: deg * w / math.sqrt(math.sin(a) ** 2 * w ** 2 + math.cos(a) ** 2)), np.linspace(0, TAU, 20, endpoint=False)
    elif kind == "bar":  # lying down, like a real octopus's
        w = pupil[2]
        fn, th = (lambda a: deg * w / math.sqrt(math.cos(a) ** 2 * w ** 2 + math.sin(a) ** 2)), np.linspace(0, TAU, 20, endpoint=False)
    elif kind == "star":
        fn, th = starry(pupil[2], deg * pupil[3], deg, 3)
    else:
        fn, th = (lambda a: deg), np.linspace(0, TAU, 20, endpoint=False)
    L.append(("Pupil", cap(g, fn, 1.084, rings=2, th=th), pupil_rgb, ""))
    k, hy = shine_k, 0.38 if (lid or 0) < 0.4 else 0.14 if lid < 0.47 else 0.02
    L.append(("Eye_shine", join(dome(g + V(-0.30, hy, 0) * k, 1.100, 12.5 * k, 12, 2), dome(g + V(0.27, -0.30, 0) * k, 1.096, 6.5 * k, 8, 1), dome(g + V(-0.05, hy + 0.12, 0) * k, 1.098, 4.5 * k, 7, 1)), shine, "n"))
    if lid is not None:
        L.append((lidpart, fb.lidgeo(62 - 78 * lid, 100, 1.11).xf(R("z", -tilt)), lid_rgb, ""))
    if low is not None:
        L.append((lidpart, fb.lidgeo(62 - 78 * low, 100, 1.105).xf(R("z", 180 + tilt * 0.3)), lid_rgb, ""))
    for s in sides:
        for nm, q, col, mt in L:
            q = q.xf(E)
            f.add(nm, q if s > 0 else q.mirror(), col, mt)
    return E


def cup(p, n, r, seg=7):
    """a sucker: a soft ring with a dip in it"""
    a = np.linspace(0, TAU, seg, endpoint=False)
    rows = [(0.96, -0.20), (0.78, 0.36), (0.0, 0.06)]
    G = np.array([[(math.cos(x) * k * r, math.sin(x) * k * r, z * r) for x in a] for k, z in rows]).reshape(-1, 3)
    fs = grid_faces(3, seg, True)
    m = smooth(G, fs)
    m = m if np.sum(m[:seg, :2] * G[:seg, :2]) > 0 else -m  # the outer slope looks outward, whatever the size
    return Geo(G, m, fs).xf(frame(p, n))


class Arm:
    """An arm along a path. side = the direction that stays sideways, so `under` (the other one) keeps its suckers."""

    def __init__(self, pts, radii, side, n=25, dense=False):
        P = curve(pts, 240)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = np.linspace(0, 1, n)
        self.P = np.stack([np.interp(t * d[-1], d, P[:, k]) for k in range(3)], 1)
        self.t, self.len, self.n = t, d[-1], n
        self.r = np.interp(t, *zip(*radii))
        self.d, self.s, self.u = frames(self.P, side=side) if side is not None else frames(self.P)

    def at(self, t, deg=0, grow=0.0):
        """a point on the skin; deg = 0 sideways, 90 the inside of the curl"""
        L = lambda q: np.array([np.interp(t, self.t, q[:, k]) for k in range(3)])
        w = unit(L(self.s) * math.cos(rad(deg)) + L(self.u) * math.sin(rad(deg)))
        return L(self.P) + w * np.interp(t, self.t, self.r) * grow, w

    def skin(self, i0, i1, seg, open0=False, k0=0.80):
        r = self.r[i0:i1 + 1].copy()
        if open0:
            r[0] *= k0
        a = np.linspace(0, TAU, seg, endpoint=False) + math.pi / 2
        P = self.P[i0:i1 + 1]
        G = [P[i] + (self.s[i0 + i] * np.cos(a)[:, None] + self.u[i0 + i] * np.sin(a)[:, None]) * r[i] for i in range(len(P))]
        mids = list(P)
        G.append(np.repeat((P[-1] + self.d[i1] * r[-1] * (0.7 if i1 == self.n - 1 else 0.2))[None], seg, 0)), mids.append(P[-1])
        v = np.concatenate(G)
        f = grid_faces(len(G), seg, True)
        return Geo(v, smooth(v, f, np.repeat(np.array(mids), seg, 0)), f)

    def suckers(self, t0, t1, under=-90, spread=34, k=0.56, gap=2.65, seg=6, least=0.030, rows=2):
        """[(t, geo)] two rows of cups on the underside, smaller toward the tip"""
        out, t = [], t0
        while t < t1:
            r = max(float(np.interp(t, self.t, self.r)) * k, least)
            for j in range(rows):
                p, w = self.at(t, under + (spread * (1 if j else -1) if rows == 2 else 0), 0.97)
                out.append((t, cup(p, w, r, seg)))
            t += r * gap / self.len
        return out


def tentacle(f, name, a, cols, cuts=(0, 8, 16, 24), seg=9, suck=None, suck_rgb=None, suck_mat="", mats=("", "", ""), own=(1,)):
    """adds the arm as <name>_0.._2; own = the segments whose suckers get a part of their own"""
    for k in range(len(cuts) - 1):
        i0 = cuts[k] - 1 if k else 0
        f.add(f"{name}_{k}", a.skin(i0, cuts[k + 1], seg, open0=k > 0), cols[k], mats[k])
    if suck:
        T_ = [c / (a.n - 1) for c in cuts]
        for t, g in a.suckers(**suck):
            k = next(i for i in range(len(cuts) - 1) if t <= T_[i + 1] + 1e-9)
            if k in own:
                f.add(f"{name}_{k}_sucker", g, suck_rgb, suck_mat)


def plan(o, deg_bend=0.0):
    """turns (r, z[, sideways]) into space for an arm that leaves the body in the direction o (degrees, 90 = ahead)"""
    d, s = V(math.cos(rad(o)), math.sin(rad(o)), 0), V(-math.sin(rad(o)), math.cos(rad(o)), 0)
    return (lambda pts: [d * p[0] + V(0, 0, p[1]) + s * (p[2] if len(p) > 2 else 0) for p in pts]), s


def around(c, axis, r, turns, start, along=0.0, n=9):
    """points of a coil round an axis: how an arm grips a pole"""
    ax = unit(np.asarray(axis, float))
    st = np.asarray(start, float) - np.asarray(c, float)
    x = unit(st - ax * (st @ ax))
    y = np.cross(ax, x)
    t = np.linspace(0, 1, n)
    return [np.asarray(c, float) + ax * (along * u) + (x * math.cos(turns * TAU * u) + y * math.sin(turns * TAU * u)) * (r[0] + (r[1] - r[0]) * u if hasattr(r, "__len__") else r) for u in t]


def solid(balls, seg=11, rings=8, keep=lambda c: True):
    """Balls [(x, y, z, r[, squash])] joined into one lump: what lies inside another ball is thrown away."""
    B = [(V(*b[:3]), V(1, 1, b[4] if len(b) > 4 else 0.92) * b[3]) for b in balls]
    out = []
    for i, (c, r) in enumerate(B):
        g = ell(c, tuple(r), seg, rings, R("z", 37 * i) @ R("x", 20 * i))
        inside = np.zeros(len(g.v), bool)
        for j, (c2, r2) in enumerate(B):
            if j != i:
                inside |= np.sum(((g.v - c2) / (r2 * 0.985)) ** 2, 1) < 1
        out.append((i, Geo(g.v, g.n, g.f[~inside[g.f].all(1)])))
    return out


def decal(g, xs, lo, hi, lift=0.012, rows=3):
    """a shape lying on a face: for every x it reaches from lo(x) up to hi(x)"""
    P = np.array([[ahead(g, x, lo_ + (hi_ - lo_) * q, lift) for q in np.linspace(0, 1, rows)] for x, lo_, hi_ in zip(xs, lo, hi)])
    v = P.reshape(-1, 3)
    fs = grid_faces(len(xs), rows, False)
    n = smooth(v, fs)
    return Geo(v, n if n[:, 1].sum() > 0 else -n, fs)


def hoop(r, w, h, seg=12):
    """a raised ring that lies on a surface: only its two visible slopes"""
    a = np.linspace(0, TAU, seg, endpoint=False)
    v = np.concatenate([np.stack([np.cos(a) * q, np.sin(a) * q, a * 0 + z], 1) for q, z in ((r + w, -h * 0.8), (r, h), (r - w, -h * 0.8))])
    fs = grid_faces(3, seg, True)
    n = smooth(v, fs)
    return Geo(v, n if n[seg:2 * seg, 2].sum() > 0 else -n, fs)


def coral(p, d, ln, w, r, lvl=2, fork=0.55, seg=5, tips=None):
    """a branching coral"""
    p, d = np.asarray(p, float), unit(np.asarray(d, float))
    q = p + d * ln
    out = [stick(np.array([p, (p + q) / 2, q]), [w, w * 0.88, w * 0.80], seg, cap=True)]
    if lvl == 0:
        tips.append(ell(q, w * 1.5, 6, 4))
        return out
    ax = unit(np.cross(d, V(0.15, 1, 0.1)))
    for sg in (1, -1):
        e = unit(d * 0.9 + ax * sg * r.uniform(0.7, 1.2) * fork + V(r.uniform(-0.12, 0.12), r.uniform(-0.25, 0.15), 0.10))
        out += coral(q, e, ln * r.uniform(0.72, 0.92), w * 0.78, r, lvl - 1, fork, seg, tips)
    return out


def sheet_cloth(top, bottom, n, m, sag, nrm, th=0.012, holes=()):
    """a hanging cloth between two rows of points (each a function of u 0..1), filled by wind along nrm; two faces"""
    nrm = unit(np.asarray(nrm, float))
    G = np.array([[top(u) * (1 - v) + bottom(u) * v + nrm * sag * math.sin(math.pi * u) ** 0.7 * math.sin(math.pi * min(1, v * 0.85 + 0.1)) for u in np.linspace(0, 1, n)] for v in np.linspace(0, 1, m)])
    v = G.reshape(-1, 3)
    fs = np.array([q for k, q in enumerate(grid_faces(m, n, False)) if (k // 2) not in holes])
    nn = smooth(v, fs)
    nn = nn if (nn @ nrm).sum() > 0 else -nn
    return join(Geo(v + nrm * th, nn, fs), Geo(v - nrm * th, -nn, fs))


# ------------------------------------------------------------------------------- Kraken
@fish("Kraken", "Mythic", view="front", cam=-24, tilt=9)
def kraken(f):
    skin, dark, pale = (84, 28, 128), (46, 12, 78), (255, 196, 214)
    crimson, bone, mint = (206, 34, 74), (244, 224, 186), neon((0, 255, 150))
    gold, wood, sail = (250, 184, 40), (132, 78, 46), (240, 226, 196)
    r = random.Random(7)
    b = Body([(0, 0.12, -0.34), (0, 0.15, 0.06), (0, 0.10, 0.50), (0, -0.12, 1.00), (0, -0.48, 1.44), (0, -0.98, 1.72), (0, -1.46, 1.70), (0, -1.74, 1.86)],
             [(0, 0.54, 0.50, 0.50), (0.14, 0.72, 0.60, 0.60), (0.30, 0.80, 0.64, 0.66), (0.47, 0.96, 0.72, 0.74), (0.64, 0.84, 0.62, 0.66), (0.80, 0.52, 0.40, 0.44), (0.92, 0.22, 0.17, 0.18), (1, 0.06, 0.05, 0.05)])
    g = hull(b, 18, 24)
    # the maw: a real hole with a throat behind it
    W, z0 = 0.47, 0.13
    zu = lambda x: z0 + 0.10 - 0.16 * np.abs(x / W) ** 2.0
    zl = lambda x: z0 - 0.20 + 0.10 * np.abs(x / W) ** 2.6
    cut, sk = cut_geo(g, lambda x, y, z: np.where(y > 0.3, np.minimum(np.minimum(zu(x) - z, z - zl(x)), W - np.abs(x)), -1.0))
    # storm-dark back, violet throat
    top, low = cut_geo(sk, lambda x, y, z: z - 0.02 + 0.05 * np.sin(x * 11) - 0.35 * np.maximum(y, 0) * (z < 0.3))
    back, face_ = cut_geo(sk, lambda x, y, z: (z - 1.12) * 0.7 - y * 0.55 - 0.05 + 0.055 * np.sin(x * 10) + 0.04 * np.sin(z * 13))
    f.add("Head", face_, skin), f.add("Head_back", back, dark)
    us, vs = np.linspace(-0.985, 0.985, 17), np.linspace(0, 1, 5)
    G = np.array([[ahead(g, u * W, zl(u * W) + (zu(u * W) - zl(u * W)) * v) - V(0, 0.30 * math.sin(math.pi * v) ** 0.6 * (1 - u ** 4), 0) for v in vs] for u in us]).reshape(-1, 3)
    fs = grid_faces(17, 5, False)
    n = smooth(G, fs)
    f.add("Mouth", Geo(G, n if n[:, 1].sum() > 0 else -n, fs), (150, 14, 52))
    lip = [ahead(g, u * W, zu(u * W)) for u in np.linspace(-1, 1, 13)] + [ahead(g, u * W, zl(u * W)) for u in np.linspace(0.9, -0.9, 11)]
    f.add("Head_back", stick(np.array(lip + lip[:1]), 0.048, 5), dark)
    tt = []
    for x, h in ((-0.38, 0.12), (-0.27, 0.21), (-0.15, 0.13), (-0.05, 0.12), (0.05, 0.12), (0.15, 0.13), (0.27, 0.21), (0.38, 0.12)):
        p = ahead(g, x, zu(x) - 0.01) - V(0, 0.035, 0)
        tt.append(cone(p + V(0, -0.02, 0.005), p + V(0, 0.045, -h), 0.056 if h > 0.2 else 0.046, 5))
    for x, h in ((-0.33, 0.11), (-0.20, 0.13), (-0.08, 0.09), (0.09, 0.09), (0.21, 0.13), (0.33, 0.11)):
        p = ahead(g, x, zl(x) + 0.01) - V(0, 0.03, 0)
        tt.append(cone(p - V(0, 0, 0.03), p + V(0, 0.02, h), 0.044, 5))
    f.add("Teeth", join(*tt), (255, 250, 236))
    # eyes of old gold under a brow like a cliff
    e, o = ahead(g, 0.39, 0.52, -0.05), unit(V(0.34, 0.93, 0.02))
    orb(f, e, o, 0.285, iris=neon((255, 150, 20)), ray=neon((255, 226, 70), 0.8), rim=(120, 30, 20), white=(255, 226, 120), pupil=("slit", 38, 0.34), look=(-0.10, -0.06), iris_deg=52, rays=(11, 30, 46), lid=0.46, tilt=24, low=0.05, lid_rgb=dark, lidpart="Head_back")
    br = [ahead(g, x, z, 0.03) for x, z in ((0.06, 0.60), (0.24, 0.70), (0.46, 0.84), (0.66, 0.92))]
    br.append(br[-1] + V(0.14, -0.22, 0.10))
    f.add("Head_back", both(tube(curve(br, 9), np.array([0.05, 0.092, 0.118, 0.128, 0.124, 0.112, 0.094, 0.068, 0.02]), 6)), dark)
    # the crown: two great horns, a comb of smaller ones and living coral
    H = [horn([(0.62, 0.06, 1.02), (1.02, 0.10, 1.16), (1.30, 0.22, 1.52), (1.24, 0.34, 1.98), (1.04, 0.38, 2.26)], 0.215, 10, 8, 0.07)]
    H += [horn([(0.40, 0.36, 1.12), (0.50, 0.48, 1.40), (0.44, 0.44, 1.68)], 0.105, 5, 6)]
    f.add("Horns", both(join(*H)), bone)
    for t, h in ((0.48, 0.56), (0.59, 0.52), (0.70, 0.42), (0.80, 0.32), (0.89, 0.22)):
        p, q = b.pt(t, 90, 0.94), b.nrm(t, 90)
        f.add("Horns", horn([p, p + q * h * 0.6 - b.back(t) * 0.02, p + q * h + b.back(t) * h * 0.55], 0.085 * (1.25 - 0.6 * t) * 1.7, 5, 6), bone)
    tips, co = [], []
    for s in (1, -1):
        co += coral((0.36 * s, 0.10, 1.42), (0.35 * s, 0.05, 1), 0.32, 0.100, r, 2, 0.7, 4, tips)
        co += coral((0.74 * s, -0.18, 1.24), (1.0 * s, -0.25, 0.75), 0.24, 0.085, r, 1, 0.7, 4, tips)
    f.add("Crest_coral", join(*co), crimson), f.add("Crest_glow", join(*tips), mint, "n")
    # old scars full of deep-sea light run down both flanks
    gl = []
    for s in (1, -1):
        for t, lean, d0, d1, w in ((0.40, 0.05, 44, -30, 0.050), (0.50, 0.06, 50, -40, 0.062), (0.60, 0.06, 52, -44, 0.060), (0.70, 0.05, 50, -42, 0.050), (0.79, 0.04, 46, -36, 0.036)):
            P = [b.pt(t + lean * math.sin(math.pi * u), (d0 + (d1 - d0) * u) if s > 0 else 180 - (d0 + (d1 - d0) * u), 1.004) for u in np.linspace(0, 1, 7)]
            gl.append(fc.wire(np.array(P), w * np.array([0.12, 0.65, 1, 1, 0.8, 0.45, 0.1]), 4))
    f.add("Crest_glow", join(*gl), mint, "n")
    # six arms that heave it over the sea bed
    prof = [(0, 0.235), (0.2, 0.205), (0.55, 0.140), (0.85, 0.078), (1, 0.024)]
    shapes = [(64, [(0.28, -0.16), (0.72, -0.46), (1.16, -0.80, 0.05), (1.62, -0.80, 0.14), (1.84, -0.48, 0.18), (1.66, -0.24, 0.18), (1.48, -0.38, 0.16)]),
              (116, [(0.28, -0.16), (0.72, -0.50), (1.10, -0.82, -0.06), (1.48, -0.90, -0.20), (1.78, -0.66, -0.30), (1.70, -0.38, -0.32), (1.50, -0.44, -0.30)]),
              (14, [(0.36, -0.14), (0.86, -0.44), (1.36, -0.80, 0.0), (1.90, -0.84, -0.08), (2.20, -0.52, -0.12), (2.04, -0.22, -0.12), (1.80, -0.34, -0.10)]),
              (166, [(0.36, -0.14), (0.86, -0.46), (1.40, -0.84, 0.0), (1.92, -0.80, 0.08), (2.14, -0.44, 0.12), (1.94, -0.18, 0.12), (1.74, -0.34, 0.10)]),
              (-48, [(0.30, -0.14), (0.76, -0.42), (1.24, -0.78), (1.66, -0.78), (1.88, -0.48), (1.72, -0.24), (1.54, -0.36)]),
              (228, [(0.30, -0.14), (0.76, -0.42), (1.20, -0.80), (1.64, -0.84), (1.90, -0.56), (1.78, -0.28), (1.58, -0.36)])]
    for i, (dg, pts) in enumerate(shapes):
        to, s = plan(dg)
        a = Arm(to(pts), prof, s, 22)
        tentacle(f, f"Arm{i + 1}", a, (skin, (126, 30, 122), (188, 32, 86)), cuts=(0, 7, 14, 21), seg=7 if i < 4 else 6,
                 suck=dict(t0=0.20, t1=0.93, k=0.62, gap=2.9, under=(-90, -90, -52, -128, 0, 0)[i]) if i < 4 else None, suck_rgb=pale, own=(1, 2))
    # its trophies: the mast it tore out, and the helm
    m0, m1 = V(1.42, 0.62, -0.46), V(1.80, 0.36, 2.44)
    ax = unit(m1 - m0)
    M = frame(m0, ax, (0, 1, 0))
    c = m0 + ax * 0.62
    pts = [(0.46, 0.16, -0.14), (0.86, 0.52, -0.40), (1.18, 0.78, -0.22)] + around(c, ax, 0.205, 1.75, (1.30, 0.95, 0.12), 0.86, 13)
    a = Arm(pts, [(0, 0.21), (0.3, 0.175), (0.7, 0.115), (1, 0.03)], None, 23)
    f.add("Head_arm", a.skin(0, 22, 6), (126, 30, 122))
    mast = [stick([m0, m0 + ax * 1.4, m1], [0.092, 0.082, 0.056], 8, True)]
    for i in range(6):  # where it broke
        x = TAU * i / 6
        mast.append(cone((math.cos(x) * 0.055, math.sin(x) * 0.055, 0.06), (math.cos(x) * 0.075, math.sin(x) * 0.075, -0.16 - 0.13 * (i % 3)), 0.042, 4, sharp=True).xf(M))
    mast.append(lathe([(0.10, 1.66), (0.19, 1.72), (0.235, 1.96), (0.200, 1.96), (0.16, 1.80), (0.001, 1.78)], 10, M))
    y0, y1 = m0 + ax * 2.42 + V(-0.52, 0.12, -0.06), m0 + ax * 2.42 + V(0.62, -0.12, 0.10)
    mast.append(stick([y0, (y0 + y1) / 2, y1], [0.030, 0.046, 0.030], 6, True))
    f.add("Head_mast", join(*mast), wood)
    Y = lambda u: y0 + (y1 - y0) * (0.08 + 0.84 * u)
    rag = [0.86, 0.60, 0.96, 0.70, 1.02, 0.62, 0.90, 0.66, 0.78]
    f.add("Head_sail", sheet_cloth(lambda u: Y(u) - V(0, 0, 0.03), lambda u: Y(u) + V(0.03, 0.02, -np.interp(u, np.linspace(0, 1, 9), rag)), 9, 5, 0.20, (0.10, 1, 0.1), holes=(18, 21)), sail)
    f.add("Crest_coral", fin([(m1 + V(0, 0, 0.0), m1 + V(-0.42, -0.16, 0.10)), (m1 - ax * 0.10, m1 + V(-0.34, -0.12, -0.05)), (m1 - ax * 0.20, m1 + V(-0.44, -0.18, -0.20))], (0.3, 1, 0), th=0.02, notch=0.9), crimson)
    c = V(-1.56, 0.62, 0.92)
    K = frame(c, (-0.22, 1, 0.06))
    rim = c + K[:3, :3] @ V(0, -0.36, 0)
    pts = [(-0.46, 0.16, -0.14), (-0.92, 0.50, -0.42), (-1.36, 0.62, -0.32), (-1.62, 0.56, 0.02)] + around(rim, K[:3, 0], 0.115, 1.5, rim + V(0, -0.1, -0.05), 0.22, 10)
    a = Arm(pts, [(0, 0.21), (0.35, 0.165), (0.75, 0.095), (1, 0.03)], None, 21)
    f.add("Head_arm", a.skin(0, 20, 6), (126, 30, 122))
    wh = [torus(0.36, 0.056, K, 18, 5), lathe([(0.10, -0.06), (0.11, 0.0), (0.08, 0.07), (0.001, 0.08)], 10, K)]
    for i in range(8):
        d = K[:3, :3] @ V(math.cos(TAU * i / 8), math.sin(TAU * i / 8), 0)
        wh.append(stick([c + d * 0.05, c + d * 0.42, c + d * 0.48, c + d * 0.60], [0.026, 0.024, 0.042, 0.022], 4, True))
    f.add("Head_helm", join(*wh), gold)


# ------------------------------------------------------------------------------- Storm Kraken
@fish("Storm Kraken", "Mythic", view="front", cam=-22, tilt=6)
def storm(f):
    navy, deep, steel = (44, 70, 138), (22, 32, 78), (92, 114, 176)
    cyan, white, light = neon((90, 226, 255), 0.80), (232, 250, 255), (214, 228, 250)
    b = Body([(0, 0.10, -0.36), (0, 0.13, 0.04), (0, 0.10, 0.50), (0, 0.04, 0.95), (0, 0.0, 1.35)],
             [(0, 0.48, 0.44, 0.46), (0.2, 0.68, 0.58, 0.60), (0.45, 0.80, 0.66, 0.70), (0.75, 0.78, 0.64, 0.68), (1, 0.62, 0.52, 0.54)])
    g = hull(b, 13, 22)
    f.add("Head", g, navy)
    # a thunderhead for a mantle: dark and heavy below, lit from within, a white anvil spreading on top
    def ringof(n, rr, z, q, off=0.0, seed=1):
        rn = random.Random(seed)
        return [(math.cos(TAU * (i + off) / n) * rr, math.sin(TAU * (i + off) / n) * rr * 0.88 - 0.05, z + rn.uniform(-0.05, 0.05), q * rn.uniform(0.9, 1.12)) for i in range(n)]
    lay = [(deep, ringof(8, 0.70, 1.22, 0.30, 0.0, 3)), (cyan, ringof(8, 0.80, 1.36, 0.235, 0.5, 4)), (steel, ringof(7, 0.62, 1.60, 0.46, 0.25, 5)),
           (light, [(0, 0, 2.10, 0.80, 0.8), (0.78, 0.06, 2.00, 0.46, 0.74), (-0.76, 0.10, 2.06, 0.50, 0.74), (0.40, -0.58, 2.02, 0.50, 0.74), (-0.46, -0.58, 2.00, 0.48, 0.74), (0.34, 0.50, 1.98, 0.42, 0.8), (-0.32, 0.52, 2.02, 0.42, 0.8),
                    (1.14, -0.12, 2.12, 0.28, 0.7), (-1.16, -0.08, 2.18, 0.32, 0.7), (0.24, 0.0, 2.44, 0.44, 0.85), (-0.30, -0.12, 2.52, 0.36, 0.85)])]
    balls = [q for _, l in lay for q in l]
    own = [k for k, (_, l) in enumerate(lay) for _ in l]
    for i, q in solid(balls, 10, 7):
        f.add(("Crest_low", "Head_mark", "Crest_mid", "Crest_top")[own[i]], q, lay[own[i]][0], "n" if own[i] == 1 else "")
    # the mark of the sea king, burning on the brow
    m = [drawn(g, [(0, 0.58), (0, 1.04)], 0.042, 5, 0.01, taper=[0.6, 1, 1]), drawn(g, [(-0.21, 1.02), (-0.205, 0.90), (-0.11, 0.81), (0, 0.785), (0.11, 0.81), (0.205, 0.90), (0.21, 1.02)], 0.040, 5, 0.01, sub=2)]
    # and lightning under the skin of both flanks
    for sd in (1, -1):
        side = lambda y, z: (lambda h: h[0] + h[1] * 0.006)(hit(g, (9 * sd, y, z), (-sd, 0, 0)))
        for ps, w in (([(0.10, 1.00), (-0.10, 0.74), (0.04, 0.68), (-0.16, 0.38), (-0.02, 0.32), (-0.20, 0.02)], 0.036), ([(-0.10, 0.74), (-0.34, 0.58), (-0.28, 0.48), (-0.44, 0.30)], 0.026), ([(-0.16, 0.38), (0.16, 0.24), (0.14, 0.14), (0.30, 0.04)], 0.024)):
            m.append(drawn(g, ps, w, 4, cast=side, sub=2, taper=[1, 0.9, 0.2]))
    f.add("Head_mark", join(*m), cyan, "n")
    # furious
    e, o = ahead(g, 0.36, 0.42, -0.05), unit(V(0.34, 0.94, 0.0))
    orb(f, e, o, 0.27, iris=cyan, ray=(225, 250, 255), rim=(8, 40, 96), white=(16, 22, 56), pupil=("star", 34, 4, 0.36), look=(-0.10, -0.05), iris_deg=52, rays=(8, 26, 40), lid=0.42, tilt=26, low=0.02, shine_k=0.68, lid_rgb=deep, lidpart="Head_brow")
    br = [ahead(g, x, z, 0.03) for x, z in ((0.05, 0.50), (0.22, 0.60), (0.44, 0.74), (0.62, 0.80))]
    br.append(br[-1] + V(0.20, -0.10, 0.14))
    f.add("Head_brow", both(tube(curve(br, 9), np.array([0.04, 0.074, 0.094, 0.10, 0.096, 0.086, 0.070, 0.045, 0.01]), 7)), deep)
    # a grin like a crack in the sky
    xs = np.linspace(-0.40, 0.40, 13)
    arc = 0.05 + 0.62 * xs ** 2
    fat = 0.085 * (1 - (np.abs(xs) / 0.40) ** 2.5)
    jag = np.where(np.arange(13) % 2 == 0, 1, -1) * 0.040 * (1 - (np.abs(xs) / 0.42) ** 4)
    f.add("Mouth", decal(g, xs * 1.07, arc - fat * 1.45 + jag - 0.012, arc + fat * 1.45 + jag + 0.012, 0.010), (8, 12, 36))
    f.add("Head_mark", decal(g, xs, arc - fat + jag, arc + fat + jag, 0.024), cyan, "n")
    # six arms with a spark at the end of each
    prof = [(0, 0.215), (0.2, 0.185), (0.55, 0.120), (0.85, 0.066), (1, 0.022)]
    shapes = [(48, [(0.24, -0.18), (0.56, -0.56), (0.92, -0.98), (1.34, -1.10), (1.66, -0.86, 0.06), (1.70, -0.56, 0.1)]),
              (132, [(0.24, -0.18), (0.58, -0.60), (0.96, -1.00), (1.38, -1.06), (1.66, -0.80, -0.06), (1.66, -0.50, -0.1)]),
              (-4, [(0.32, -0.16), (0.76, -0.46), (1.22, -0.84), (1.72, -0.90), (2.08, -0.62), (2.10, -0.28)]),
              (184, [(0.32, -0.16), (0.76, -0.46), (1.22, -0.84), (1.72, -0.90), (2.08, -0.62), (2.10, -0.28)]),
              (-58, [(0.26, -0.16), (0.62, -0.50), (1.00, -0.90), (1.44, -0.98), (1.78, -0.72), (1.80, -0.40)]),
              (238, [(0.26, -0.16), (0.62, -0.50), (1.00, -0.90), (1.44, -0.98), (1.78, -0.72), (1.80, -0.40)])]
    for i, (dg, pts) in enumerate(shapes):
        to, s = plan(dg)
        a = Arm(to(pts), prof, s)
        tentacle(f, f"Arm{i + 1}", a, (navy, mix(navy, steel, 0.45), steel), seg=8, suck=dict(t0=0.18, t1=0.90, under=(-90, -90, -52, -128, 0, 0)[i]) if i < 4 else None, suck_rgb=light)
        p, d = a.P[-1], a.d[-1]
        f.add(f"Arm{i + 1}_2_bolt", join(bolt(p - d * 0.05, p + d * 0.56 + V(0, 0, 0.14), 0.32, np.cross(d, s) * 0.3 + V(0, 1, 0), 2, 0.12)), cyan, "n")
    # two arms raised to the sky, and what jumps between them
    tipz = []
    for s in (1, -1):
        pts = [(0.42 * s, -0.04, -0.14), (0.94 * s, -0.26, -0.36), (1.44 * s, -0.56, -0.08), (1.64 * s, -0.78, 0.60), (1.62 * s, -0.74, 1.32), (1.78 * s, -0.46, 1.96), (1.64 * s, -0.10, 2.46)]
        a = Arm(pts, [(0, 0.20), (0.3, 0.165), (0.7, 0.100), (1, 0.03)], (0, 1, 0), 22)
        f.add("Head_arm", a.skin(0, 21, 8), mix(navy, steel, 0.45))
        f.add("Crest_top", join(*[q for _, q in a.suckers(0.25, 0.92, under=90 * s, k=0.62, gap=3.1)]), light)
        tipz.append(a.P[-1])
    A, B = tipz[1], tipz[0]
    apex = V(0.10, 0.06, 3.16)
    f.add("Crest_core", join(bolt(A, apex + V(0.10, 0, 0.0), 0.055, (0, 1, 0), 3, 0.10, 1.5, taper=(1.0, 0.9)), bolt(B, apex - V(0.10, 0, 0.0), 0.055, (0, 1, 0), 3, 0.10, 1.5, taper=(1.0, 0.9))), (225, 250, 255), "n")
    f.add("Head_mark", join(bolt(A, apex + V(0.10, 0, 0.0), 0.15, (0, 1, 0), 3, 0.10, taper=(1.0, 0.9)), bolt(B, apex - V(0.10, 0, 0.0), 0.15, (0, 1, 0), 3, 0.10, taper=(1.0, 0.9)),
                            bolt((0.95, 0.30, 1.60), (1.35, 0.42, 0.78), 0.20, (0, 1, 0), 2, 0.12), bolt((-0.90, 0.36, 1.10), (-1.22, 0.46, 0.34), 0.20, (0, 1, 0), 2, 0.12)), cyan, "n")


# ------------------------------------------------------------------------------- Star Kraken
@fish("Star Kraken", "Mythic", view="front", cam=-20, tilt=6)
def starkraken(f):
    night, neb, plum = (42, 18, 92), (104, 40, 166), (164, 70, 204)
    gold, pink = neon((255, 214, 80), 0.80), neon((255, 110, 240), 0.80)
    na, ns = 60, 6
    a = np.arange(na) / na * TAU
    k5 = ((a - math.pi / 2) / (TAU / 5) + 0.5) % 5
    which = np.floor(k5).astype(int) % 5  # 0 = the point on top, then to the left round
    c5 = (np.cos(5 * (a - math.pi / 2)) + 1) / 2
    ln = np.array([1.12, 0.86, 0.34, 0.34, 0.86])[which]
    ro = 0.78 + ln * c5 ** 1.9
    cz = 0.72
    rows = list(np.concatenate([np.linspace(0, 1, ns), np.linspace(1, 0, ns)[1:]]))
    G, C_ = [], []
    for i, s in enumerate(rows):
        rr = ro * s
        y = 0.52 * math.sqrt(max(0, 1 - s ** 2.4)) * (1 if i < ns else -1) * (1 + s ** 1.5 * (0.45 * (0.78 / ro) - 0.45)) - 0.34 * (rr / 1.2) ** 2
        G.append(np.stack([np.cos(a) * rr, a * 0 + y, np.sin(a) * rr + cz], 1)), C_.append(np.stack([np.cos(a) * rr * 0.6, a * 0 - 0.34 * (rr / 1.2) ** 2, np.sin(a) * rr * 0.6 + cz], 1))
    v = np.concatenate(G)
    fs = grid_faces(len(rows), na, True)
    g = Geo(v, smooth(v, fs, np.concatenate(C_)), fs)
    mist, sky = cut_geo(g, lambda x, y, z: np.sin(x * 3.1 + np.sin(z * 2.6) * 1.4) + np.cos(z * 3.7 - x * 1.3) - 0.42 - 3.0 * np.maximum(0, 0.62 - np.hypot(x, z - cz)))
    f.add("Head", sky, night), f.add("Head_nebula", mist, neb)
    rim = G[ns - 1]
    f.add("Crest_rim", fc.wire(np.vstack([rim, rim[:1]]), 0.036, 4), pink, "n")
    # constellations
    P = lambda x, z: ahead(g, x, z, 0.012)
    st, li = [], []
    for con in ([(-0.02, 2.06), (0.10, 1.80), (-0.10, 1.58), (0.08, 1.36), (-0.20, 1.24)], [(0.10, 1.80), (0.24, 1.58)], [(0.52, 1.12), (0.80, 1.02), (1.02, 1.14), (1.28, 1.12)], [(0.80, 1.02), (0.74, 0.78)], [(-0.50, 1.16), (-0.76, 1.12), (-0.94, 0.96), (-1.22, 1.13)], [(-0.76, 1.12), (-0.70, 0.86)]):
        li.append(drawn(g, con, 0.011, 3, 0.004, sub=3))
        for j, (x, z) in enumerate(con):
            h = hit(g, (x, 9, z), (0, -1, 0))
            st.append(star(h[0] + h[1] * 0.012, 0.085 if j % 2 else 0.060, h[1], points=4, inner=0.34, thick=0.25))
    for x, z in ((0, 1.75), (0.16, 1.40), (-0.14, 1.15), (0.95, 1.02), (0.62, 0.90), (-0.98, 1.00), (-0.55, 0.80), (0.12, 0.70)):
        h = hit(g, (x, -9, z), (0, 1, 0))
        st.append(star(h[0] + h[1] * 0.012, 0.085, h[1], points=4, inner=0.34, thick=0.25))
    f.add("Head_star", join(*st, *li), gold, "n")
    # it has seen the beginning of everything, and liked it
    e, o = ahead(g, 0.37, 0.70, -0.07), unit(V(0.20, 0.97, 0.02))
    orb(f, e, o, 0.295, iris=pink, ray=gold, rim=(80, 16, 120), pupil=("star", 38, 5, 0.52), look=(-0.06, 0.02), iris_deg=54, rays=(10, 29, 43), lid=0.16, tilt=6, lid_rgb=neb, lidpart="Head_nebula")
    f.add("Mouth", drawn(g, [(x, 0.37 + 1.0 * x * x + 0.04 * abs(math.cos(x * math.pi / 0.19))) for x in np.linspace(-0.19, 0.19, 9)], 0.027, 5, 0.004, sub=1), pink, "n")
    # arms: the whole creature turns like a galaxy
    prof = [(0, 0.20), (0.2, 0.172), (0.55, 0.112), (0.85, 0.060), (1, 0.020)]
    C0 = V(0, -0.14, 0.24)
    hold = {0: ((70, 170, 255), 0.22), 4: ((255, 140, 60), 0.28), 5: ((90, 220, 140), 0.18)}
    for i, (ph, yy, L) in enumerate(((-12, 0.30, 2.00), (-50, 0.60, 1.80), (-92, -0.20, 1.75), (-132, 0.60, 1.85), (-172, 0.25, 1.95), (-212, -0.40, 1.95), (26, -0.50, 1.90))):
        sp = lambda u, k=1.0: C0 + V(math.cos(rad(ph + 46 * u ** 1.3)) * (0.26 + (L - 0.26) * u), yy * math.sin(u * math.pi * 0.62) * 0.9, math.sin(rad(ph + 46 * u ** 1.3)) * (0.26 + (L - 0.26) * u) * 0.92)
        pts = [sp(u) for u in (0, 0.2, 0.4, 0.62, 0.82)]
        d = unit(pts[-1] - pts[-2])
        sd = unit(np.cross(V(0, 1, 0), d)) * -1  # toward the inside of the turn
        q = hold.get(i, (None, 0.13))[1]
        rr = q + 0.05
        c = pts[-1] + d * 0.10 + sd * rr
        x, y = -sd, d
        pts += [c + (x * math.cos(w) + y * math.sin(w)) * rr * (1 - 0.10 * j) for j, w in enumerate(np.linspace(0.35, 4.6, 6))]
        a_ = Arm(pts, prof, (0, 1, 0), 25)
        tentacle(f, f"Arm{i + 1}", a_, (night, neb, plum), cuts=(0, 8, 16, 24), seg=7, suck=dict(t0=0.25, t1=0.92, under=90) if i in (0, 1, 3, 4) else None, suck_rgb=(255, 170, 240), own=(1,))
        if i in hold:
            f.add(f"Arm{i + 1}_2_planet", ell(c, q, 12, 9), hold[i][0])
            if i == 4:
                f.add("Arm5_2_ring", annulus(q * 1.25, q * 1.85, 0.022, 22).xf(T(*c) @ R("x", 28) @ R("y", 20)), (255, 226, 160))
    # and one small galaxy it is still working on
    GM = T(0, 1.02, -0.36) @ R("x", -62) @ R("y", 10)
    f.add("Jewel_galaxy", swirl(0.60, 2, 0.72, 0.20, 0.17, 14, 6, 0.42, 0.4).xf(GM), pink, "n")
    f.add("Jewel_galaxy", swirl(0.58, 2, 0.62, 0.26, 0.10, 12, 5, 0.42, 0.4 + math.pi / 2).xf(GM), neon((110, 200, 255), 0.7), "n")
    f.add("Head_star", ell((0, 0, 0), (0.15, 0.15, 0.10), 12, 7).xf(GM), gold, "n")
    for s in (1, -1):
        ar = Arm([(0.22 * s, 0.22, 0.06), (0.52 * s, 0.62, -0.28), (0.60 * s, 0.98, -0.70), (0.30 * s, 1.16, -0.86), (0.06 * s, 1.14, -0.74)], [(0, 0.17), (0.5, 0.12), (1, 0.03)], None, 18)
        f.add("Head_nebula", ar.skin(0, 17, 9), neb)


# ------------------------------------------------------------------------------- Mirror Kraken
@fish("Mirror Kraken", "Mythic", view="front", cam=-22, tilt=7)
def mirror(f):
    silver, white, steel = (212, 228, 248), (252, 253, 255), (172, 194, 228)
    aqua, pink, lemon, lilac = (150, 240, 255), (255, 186, 234), (255, 240, 170), (206, 182, 255)
    glow = (neon((120, 235, 255), 0.85), neon((255, 140, 220), 0.85), neon((255, 225, 120), 0.85))
    n = 7
    lv = [(-0.32, 0.42, 1), (0.24, 0.80, 0), (0.92, 1.02, 1), (1.55, 0.70, 0), (2.30, 0.0, 1)]
    P = np.array([[(math.sin(TAU * (i + 0.5 * o) / n) * r, math.cos(TAU * (i + 0.5 * o) / n) * r * 0.86 - 0.24 * max(0, z - 0.7) ** 1.4, z) for i in range(n)] for z, r, o in lv])
    v = P.reshape(-1, 3)
    fs, up = [], []
    for k in range(len(lv) - 1):
        for i in range(n):
            a, b, c, d = k * n + i, k * n + (i + 1) % n, (k + 1) * n + i, (k + 1) * n + (i + 1) % n
            for t, u in ((((a, b, c), 1), ((b, d, c), 0)) if lv[k][2] == 0 else (((a, d, c), 0), ((a, b, d), 1))):
                if np.linalg.norm(np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]])) > 1e-6:
                    fs.append(t), up.append((k, i, u))
    fs = np.array(fs)
    skin = flat(v, fs, centre=V(0, -0.1, 0.8))
    cols = ((silver, "Head"), (white, "Head_faceta"), (steel, "Head_facetb"), (aqua, "Head_facetc"), (lilac, "Head_facetd"))
    tone = [(1 if (k + i) % 2 else 0) if u else (3, 0, 4, 1, 2)[(i * 2 + k * 3) % 5] for k, i, u in up]
    for k, (col, nm) in enumerate(cols):
        f.add(nm, Geo(skin.v, skin.n, skin.f[[i for i, t in enumerate(tone) if t == k]]), col)
    # light breaks along the edges, and slides over the panes
    seen = set()
    for tri in fs:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = sorted((tuple(np.round(v[tri[a]], 3)), tuple(np.round(v[tri[b]], 3))))
            if p != q and (p, q) not in seen:
                seen.add((p, q))
                p, q = V(*p), V(*q)
                k = int((math.atan2((p + q)[1], (p + q)[0]) / TAU * 3 + (p + q)[2] * 0.55) % 3)
                f.add(f"Crest_edge{'abc'[k]}", stick([p, q], 0.013, 3), glow[k], "n")

    def glint(A, B, C, t0, t1, lift=0.008):
        A, B, C = (np.asarray(x, float) for x in (A, B, C))
        m = unit(np.cross(B - A, C - A))
        return flat([A + (B - A) * t0, A + (C - A) * t0, A + (C - A) * t1, A + (B - A) * t1], [(0, 1, 2), (0, 2, 3)], out=np.repeat(m[None], 2, 0)), m
    gl = []
    for j, ((k, i, u), tri) in enumerate(zip(up, fs)):
        if k == 0 or (i + k + u) % 3 == 2:
            continue
        A, B, C = v[tri[(j) % 3]], v[tri[(j + 1) % 3]], v[tri[(j + 2) % 3]]
        m = skin.n[skin.f[j][0]]
        c = (A + B + C) / 3
        A, B, C = (c + (x - c) * 0.90 + m * 0.010 for x in (A, B, C))
        for t0, t1 in ((0.44, 0.56), (0.61, 0.66)):
            q = [A + (B - A) * t0, A + (C - A) * t0, A + (C - A) * t1, A + (B - A) * t1]
            gl.append(flat(q, [(0, 1, 2), (0, 2, 3)], out=np.repeat(m[None], 2, 0)))
    f.add("Crest_glint", join(*gl), white, "n")
    # calm, cold eyes
    e, o = ahead(skin, 0.36, 0.50, -0.03), unit(V(0.30, 0.95, 0.02))
    orb(f, e, o, 0.265, iris=(48, 112, 214), ray=neon((120, 220, 255), 0.85), rim=(30, 60, 130), white=(28, 36, 72), pupil=("slit", 34, 0.30), look=(-0.06, 0.0), iris_deg=52, rays=(6, 26, 44), lid=0.46, tilt=2, low=0.04, shine_k=0.70, lid_rgb=steel, lidpart="Head_facetb")
    f.add("Mouth", drawn(skin, [(-0.13, 0.135), (0, 0.115), (0.13, 0.135)], 0.020, 4, 0.014, sub=3, taper=[0.3, 1, 1, 0.3]), (62, 78, 118))
    # a crown of mirror blades
    def blade(root, d, face, ln, w, k, col, nm="Crown_blade"):
        M = frame(root, face, d)
        pts = [(0, ln), (w, ln * 0.62), (w * 0.72, 0), (-w * 0.72, 0), (-w * 0.82, ln * 0.70)]
        f.add(nm, slab(pts, 0.07, M, 0.30), col)
        e_ = [(M @ V(x, y, 0, 1))[:3] for x, y in pts]
        f.add(f"Crest_edge{'abc'[k % 3]}", join(*[stick([e_[i], e_[j]], 0.016, 3) for i, j in ((2, 1), (1, 0), (0, 4), (4, 3))]), glow[k % 3], "n")
    for j, (an, ln, w) in enumerate(((0, 1.55, 0.19), (24, 1.25, 0.165), (-24, 1.25, 0.165), (48, 1.35, 0.16), (-48, 1.35, 0.16), (74, 0.95, 0.14), (-74, 0.95, 0.14))):
        d = unit(V(math.sin(rad(an)), -0.42, math.cos(rad(an))))
        blade(V(0, -0.46, 1.22) + d * V(0.62, 0.3, 0.62), d, (math.sin(rad(an)) * 0.5, 1, 0.42), ln, w, j, silver if j % 2 else white, "Crown_blade")
    # arms cut from the same stone, set like the arms of a chandelier
    for i in range(8):
        dg = 22.5 + 45 * i
        to, s = plan(dg)
        k_ = 1.0 if i % 2 == 0 else 0.86
        J = to([(0.24, -0.16), (0.60 * k_, -0.80), (1.06 * k_, -1.36 * k_), (1.76 * k_, -1.30 * k_), (2.06 * k_, -0.86 * k_)])
        for k, (w, tip, col) in enumerate(((0.185, 0.30, silver), (0.155, 0.32, white), (0.125, 0.22, lilac if i % 2 else aqua))):
            p, q = J[k], J[k + 1]
            d = unit(q - p)
            f.add(f"Arm{i + 1}_{k}", crystal(p - d * 0.07, q + d * 0.09, w, 6, 1 - tip if k < 2 else tip), col)
        d = unit(J[4] - J[3])
        f.add(f"Arm{i + 1}_2", crystal(J[3] - d * 0.10, J[4], 0.075, 6, 0.35), lilac if i % 2 else aqua)
    # and pieces of it hang in the water
    r = random.Random(11)
    for i, (x, y, z, q) in enumerate(((1.42, 0.35, 0.72, 0.24), (1.62, 0.0, 1.24, 0.17), (1.30, 0.30, 1.52, 0.13), (-1.42, 0.30, 0.86, 0.20), (-1.66, 0.0, 1.36, 0.25), (-1.30, 0.42, 0.40, 0.13), (1.46, -0.3, 0.26, 0.12), (-1.46, -0.6, 0.30, 0.16), (0.95, -1.1, 0.9, 0.2), (-0.7, -1.2, 0.6, 0.22))):
        M = frame((x, y, z), (x * 0.35 + r.uniform(-0.3, 0.3), 0.9 if y > -0.5 else -0.9, r.uniform(-0.2, 0.4)), (r.uniform(-0.4, 0.4), 0, 1))
        pts = [(0, q * 1.6), (q * 0.75, q * 0.4), (q * 0.45, -q * 1.1), (-q * 0.3, -q * 1.3), (-q * 0.7, q * 0.2)]
        f.add("Crown_blade", slab(pts, 0.05, M, 0.25), white if i % 2 else silver)
        e_ = [(M @ V(a, b, 0, 1))[:3] for a, b in pts]
        f.add(f"Crest_edge{'abc'[i % 3]}", join(*[stick([e_[a], e_[(a + 1) % 5]], 0.011, 3) for a in range(5)]), glow[i % 3], "n")


# ------------------------------------------------------------------------------- Giant Squid
@fish("Giant Squid", "Legendary", cam=-62, tilt=12)
def squid(f):
    red, dark, pink, cream = (212, 48, 50), (150, 20, 40), (255, 150, 130), (255, 246, 238)
    gold = (255, 190, 50)
    b = Body([(0, 0.26, 0.02), (0, -0.30, 0.08), (0, -1.10, 0.14), (0, -1.95, 0.12), (0, -2.78, -0.02)],
             [(0, 0.46, 0.47, 0.47), (0.10, 0.57, 0.59, 0.57), (0.28, 0.60, 0.63, 0.60), (0.55, 0.46, 0.49, 0.46), (0.80, 0.24, 0.26, 0.24), (1, 0.03, 0.03, 0.03)])
    cuts = [0, 0.48, 1.0]
    body(f, b, cuts, red, cream, rings=7, nb=13, nl=6, low=208)
    # big rings on its flanks, the way real ones flash them
    r = random.Random(4)
    for t, d, q in ((0.16, 30, 0.135), (0.30, 62, 0.115), (0.33, 12, 0.150), (0.47, 40, 0.125), (0.56, 8, 0.095), (0.62, 52, 0.095), (0.18, 74, 0.090), (0.72, 24, 0.075), (0.45, 78, 0.075), (0.80, 58, 0.055)):
        for dd in (d, 180 - d):
            nm = b.names[b.seg(cuts, t)]
            M = frame(b.pt(t, dd, 1.0), b.nrm(t, dd), b.back(t))
            f.add(f"{nm}_ring", hoop(q, q * 0.32, q * 0.20, 14).xf(M @ S(1, 1.25, 1)), dark)
            f.add(f"{nm}_ring", f5.speck(b.pt(t, dd, 1.004), b.nrm(t, dd), q * 0.42, 7, 0.25), dark)
    # head
    st = [(-0.06, 0.0, 0.42, 0.42, 0.44), (0.20, 0.0, 0.44, 0.44, 0.47), (0.50, 0.0, 0.43, 0.42, 0.46), (0.78, -0.02, 0.33, 0.33, 0.36), (0.98, -0.03, 0.22, 0.22, 0.24)]
    f.add("Head", fb.loft(st, 11, 20), red)
    # a collar of white pleats, as worn at court
    n = 44
    x = np.arange(n) / n * TAU
    w = np.where(np.arange(n) % 2 == 0, 1, -1)
    rows = [np.stack([np.cos(x) * q * 1.02, y + w * h_, np.sin(x) * q + 0.02], 1) for q, y, h_ in ((0.40, 0.12, 0.0), (0.58, 0.11, 0.050), (0.84, 0.03, 0.120), (0.84, -0.06, 0.120), (0.58, 0.01, 0.050), (0.40, 0.02, 0.0))]
    f.add("Head_ruff", f5.facet(Geo(np.concatenate(rows), smooth(np.concatenate(rows), grid_faces(6, n, True), np.repeat(np.array([V(0, 0.06, 0.02)])[None], 6 * n, 1)[0]), grid_faces(6, n, True))), cream)
    e = V(0.41, 0.56, 0.08)
    o = unit(V(1, 0.18, 0.06))
    orb(f, e, o, 0.385, iris=neon((255, 190, 30), 0.85), ray=neon((255, 226, 90), 0.85), rim=(170, 70, 10), pupil=("round", 30), look=(0.0, 0.02), iris_deg=60, rays=(18, 38, 54), lid=0.06, tilt=-6, lid_rgb=red, lidpart="Head", bulge=0.62)
    E = frame(e, o)
    ch = [E[:3, :3] @ V(-0.30, -0.30, 0.04) + e, V(0.66, 0.36, -0.52), V(0.70, 0.18, -0.62), V(0.66, 0.06, -0.50)]
    f.add("Head_plate", both(join(torus(0.40, 0.045, E @ T(0, 0, 0.03), 26, 5), *[ell(p, 0.034, 5, 3) for p in curve(ch, 9)])), gold)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.085, 0.055, 0.02), 9, 5).xf(frame((0.27, 0.90, -0.16), (0.75, 0.5, -0.4)))), pink)
    # arrow fins
    rays = [((0.16, -1.30, 0.26), (0.40, -1.32, 0.46)), ((0.15, -1.52, 0.25), (1.02, -1.74, 0.92)), ((0.13, -1.80, 0.22), (1.42, -2.16, 1.22)), ((0.10, -2.06, 0.16), (1.12, -2.56, 0.96)), ((0.07, -2.34, 0.10), (0.58, -2.80, 0.50)), ((0.03, -2.62, 0.02), (0.10, -2.98, 0.06))]
    i_, o_ = fin(rays, unit(V(-0.55, 0, 0.8)), th=0.055, notch=0.97, web=0.7, split=0.74)
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_arrow_{tg}", i_ if s > 0 else i_.mirror(), red), f.add(f"Fin_arrow_{tg}", o_ if s > 0 else o_.mirror(), pink)
    # eight short arms: their stems hold still with the head, the pink ends curl
    for i in range(8):
        w = rad(22.5 + 45 * i)
        o = V(math.cos(w), 0, math.sin(w))
        s = np.cross(V(0, 1, 0), o)
        L = (1.0, 1.16, 1.16, 1.0, 0.92, 0.80, 0.80, 0.92)[i]
        pts = [o * r_ + V(0, 0.80 + (y - 0.80) * L, -0.03) for r_, y in ((0.13, 0.80), (0.24, 1.10), (0.27, 1.42), (0.42, 1.74), (0.68, 1.84), (0.82, 1.66), (0.70, 1.52), (0.60, 1.62))]
        a = Arm(pts, [(0, 0.125), (0.5, 0.092), (0.85, 0.050), (1, 0.020)], s, 18)
        f.add("Head_arms", a.skin(0, 8, 7), red)
        f.add(f"Arm{i + 1}_0", a.skin(7, 17, 7, open0=True), pink)
    # and two that go on for ever, one of them waving
    for nm, pts in (("Arm9", [(0.10, 0.80, -0.14), (0.20, 1.40, -0.40), (0.44, 1.66, -0.96), (0.58, 1.10, -1.32), (0.62, 0.30, -1.30), (0.62, -0.50, -1.12), (0.60, -1.20, -1.16)]),
                    ("Arm10", [(-0.10, 0.80, 0.10), (-0.24, 1.50, 0.22), (-0.42, 2.06, 0.74), (-0.44, 1.86, 1.40), (-0.38, 1.24, 1.62), (-0.34, 0.66, 1.42)])):
        a = Arm(pts, [(0, 0.080), (0.5, 0.062), (0.78, 0.056), (0.85, 0.13), (0.92, 0.17), (1, 0.018)], None, 31)
        tentacle(f, nm, a, (red, red, pink), cuts=(0, 12, 23, 30), seg=8, suck=dict(t0=0.82, t1=0.98, k=0.36, spread=30), suck_rgb=cream, own=(2,))


# ------------------------------------------------------------------------------- output
def unseen(f, res=620):
    """Throws away the triangles nobody can ever see (backs of eyes, roots of horns, what lies inside the head).
    Looks at the pieces that never move on their own from 74 sides and keeps every triangle that shows up."""
    keys = [k for k in f.parts if not k.split("--")[-1].startswith(("Arm", "Spine", "Fin"))]
    P = np.concatenate([f.parts[k].v[f.parts[k].f].reshape(-1, 3) for k in keys])
    n = len(P) // 3
    seen = np.zeros(n, bool)
    size = np.linalg.norm(P.max(0) - P.min(0))
    mid = (P.max(0) + P.min(0)) / 2
    views = [(az, el) for el, m in ((0, 16), (24, 14), (-24, 12), (50, 10), (-50, 8), (74, 6), (-74, 5)) for az in np.arange(m) * TAU / m + el] + [(0, 89.9), (0, -89.9), (0.35, 5)]
    for az, el in views:
        t = rad(el)
        d = V(math.sin(az) * math.cos(t), math.cos(az) * math.cos(t), math.sin(t))
        r = unit(np.cross((0, 0, 1.0), d))
        u = np.cross(d, r)
        Q = P - mid
        X, Y, Z = (Q @ r / size + 0.5) * res, (0.5 - Q @ u / size) * res, Q @ d
        X, Y, Z = X.reshape(-1, 3), Y.reshape(-1, 3), Z.reshape(-1, 3)
        ar = (X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0])
        zb, ids = np.full((res, res), -1e9), np.full((res, res), -1)
        x0, x1 = np.ceil(X.min(1) - 0.5).astype(int), np.floor(X.max(1) - 0.5).astype(int) + 1
        y0, y1 = np.ceil(Y.min(1) - 0.5).astype(int), np.floor(Y.max(1) - 0.5).astype(int) + 1
        for i in np.where((ar < -1e-6) & (x1 > x0) & (y1 > y0))[0]:
            px, py = np.arange(x0[i], x1[i]) + 0.5, (np.arange(y0[i], y1[i]) + 0.5)[:, None]
            a, b, c = X[i], Y[i], Z[i]
            l1 = ((px - a[0]) * (b[2] - b[0]) - (a[2] - a[0]) * (py - b[0])) / ar[i]
            l2 = ((a[1] - a[0]) * (py - b[0]) - (px - a[0]) * (b[1] - b[0])) / ar[i]
            z = c[0] + l1 * (c[1] - c[0]) + l2 * (c[2] - c[0])
            w = (slice(y0[i], y1[i]), slice(x0[i], x1[i]))
            m = (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1) & (z > zb[w])
            zb[w][m], ids[w][m] = z[m], i
        seen[np.unique(ids[ids >= 0])] = True
    # slivers too thin to win a pixel stay if a neighbour in the same piece is seen
    e = 0
    for k in keys:
        g = f.parts[k]
        s = seen[e:e + len(g.f)]
        e += len(g.f)
        area = np.linalg.norm(np.cross(g.v[g.f[:, 1]] - g.v[g.f[:, 0]], g.v[g.f[:, 2]] - g.v[g.f[:, 0]]), axis=1) / 2
        near = np.zeros(len(g.v), bool)
        near[g.f[s]] = True
        keep = s | ((area < 9 * (size / res) ** 2) & (near[g.f].sum(1) >= 2))
        f.parts[k] = clean(Geo(g.v, g.n, g.f[keep]))


def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        LOD[0] = 1.0
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
        f.parts = {k: clean(g) for k, g in f.parts.items()}
        if "nocull" not in sys.argv:
            unseen(f)
        f.parts = {k: g for k, g in f.parts.items() if len(g.f)}
    return out


def picked():
    want = arg("only")
    return [n for n in ALL if not want or n in want.split(",") or n.replace(" ", "") in want.split(",")]


def report(f):
    n, tr, lo, hi = stats(f)
    ey = np.concatenate([g.v for k, g in f.parts.items() if k.startswith("Eye")])
    ahead_ = ey[:, 1].mean() - (lo[1] + hi[1]) / 2
    print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, eyes {ahead_:+.2f} ahead of the middle" + ("   <<<<<< OVER" if n > MAXPARTS or tr >= MAXTRIS else "") + ("   <<<<<< LOOKS BACK" if ahead_ < 0.02 else ""))
    print("     " + ", ".join(f"{k.split('__')[0]} {len(f.parts[k].f)}" for k in sorted(f.parts, key=lambda k: -len(f.parts[k].f))[:9]))
    thin = [k for k, g in f.parts.items() if (g.v.max(0) - g.v.min(0)).min() < 0.004]
    assert not thin, thin
    return n, tr


VIEWS = {"side": (-90, 4), "front": (0, 4), "back": (-150, 22), "left": (62, 10), "top": (-60, 55)}


def tiles():
    import bpy
    from mathutils import Vector
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w, h = (560, 480) if quick else (660, 564)
    cam = fb.studio(bpy, (w, h), 10 if quick else 24)
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 24
    for f in build(picked()):
        t0 = time.time()
        report(f)
        objs = to_scene(bpy, f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        ey = np.concatenate([g.v for k, g in f.parts.items() if k.startswith("Eye__")])
        ey = ey[ey[:, 0] < 0] if f.view == "front" else ey[ey[:, 0] < 0]
        for v in (arg("views") or "a+side+eye+back+left").split("+"):
            az, ti = (f.cam, f.tilt) if v == "a" else (-20 if f.view == "front" else -78, 4) if v == "eye" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, w / h)
            if v == "eye":
                c = (ey.min(0) + ey.max(0)) / 2
                cam.location = Vector(c) + cam.rotation_euler.to_quaternion() @ Vector((0, 0, 60))
                cam.data.ortho_scale = (ey.max(0) - ey.min(0)).max() * 2.1
            k = 1.55 if v == "a" and not quick else 1
            sc.render.resolution_x, sc.render.resolution_y = int(w * k), int(h * k)
            sc.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}_{v}.png")
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"     {time.time() - t0:.0f}s")


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr = report(f)
        _, _, lo, hi = stats(f)
        assert n <= MAXPARTS and tr < MAXTRIS, (f.name, n, tr)
        to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            tok = token(nm)
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok,
                         "material": "Neon" if tok == "n" else "SmoothPlastic", "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0,
                         "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        eye = np.concatenate([g.v for k_, g in f.parts.items() if k_.startswith("Eye__")])
        eye = eye[eye[:, 0] > 0]
        man[f.name] = {"rarity": RARITY[f.name], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "eye": fb.rbx((eye.min(0) + eye.max(0)) / 2),
                       "eyeSize": round(float((eye.max(0) - eye.min(0)).max()), 3), "tris": tr, "partCount": n, "parts": parts}
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, NAME + ".glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x; eye = middle of the right eye, for close-ups"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "parts,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, the see-through token, and the view each model was made for"""
    was = lua = fb.IMPORT_LUAU
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch7b.py (export). Puts the five rebuilt krakens and squid into the game."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 7b"), ("local KEEP_OLD_VIEW = true", "local KEEP_OLD_VIEW = false"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def backdrop(w, h, top=(74, 62, 138), low=(24, 20, 62)):
    from PIL import Image
    t = np.linspace(0, 1, h)[:, None, None]
    im = np.array([[top]]) * (1 - t) + np.array([[low]]) * t
    return Image.fromarray(np.repeat(im, w, 1).astype("uint8")).convert("RGBA")


def look():
    """work in progress: the tiles of the last render next to each other"""
    from PIL import Image
    vs = (arg("views") or "a+side+eye").split("+")
    names = picked()
    w, h = 560, 480
    im = backdrop(w * len(vs), h * len(names))
    for j, n in enumerate(names):
        for i, v in enumerate(vs):
            a = Image.open(os.path.join(TILES, f"{n.replace(' ', '')}_{v}.png")).convert("RGBA").resize((w, h), Image.LANCZOS)
            im.alpha_composite(a, (i * w, j * h))
    im.convert("RGB").save(arg("out") or os.path.join(TILES, "look.png"))


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    W, big, small, top = 1920, (1100, 940), (410, 350), 74
    names = list(ALL)
    rowh = 800 + top
    im = backdrop(W, rowh * len(names))
    d = ImageDraw.Draw(im)
    for j, n in enumerate(names):
        y = j * rowh
        load = lambda v, s: Image.open(os.path.join(TILES, f"{n.replace(' ', '')}_{v}.png")).convert("RGBA").resize(s, Image.LANCZOS)
        im.alpha_composite(load("a", (936, 800)), (20, y + top - 6))
        im.alpha_composite(load("side" if ALL[n][1].get("view") == "front" else "left", (468, 400)), (960, y + top - 6))
        im.alpha_composite(load("back", (468, 400)), (1430, y + top - 6))
        e = load("eye", (620, 530)).crop((40, 70, 580, 460))
        im.alpha_composite(e, (1160, y + top + 396))
        d.rectangle((1160, y + top + 396, 1700, y + top + 786), outline=(255, 255, 255), width=3)
        d.text((488, y + 30), n, font=font(36), fill="white", anchor="mm", stroke_width=3, stroke_fill=(20, 14, 50))
        d.text((488, y + 62), RARITY[n], font=font(20), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet", "look")), None)
    if mode:
        globals()[mode]()
