"""Fish batch 7a: five of the rarest fish, rebuilt to be the stars of the collection: Megalodon and Phantom Megalodon
(Secret), Bone Shark, Abyssal Dragonfish and Thunder Ray (Mythic). Uses the toolkits of fish_batch4.py / 5b / 5c and
their rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine/Wing/Tail segments that
the swim code bends (__tNN = see-through SmoothPlastic, NN % transparent). New here:
  * jaws(): a mouth cut out of the body's own skin, with a hinged lower jaw, a lined throat and rows of teeth
  * foil(): solid fins with a thick front edge and a torn back edge
  * stare(): eyes with a burning iris, made to fill the screen
  * Storm: a ray's wing made of three banks of cloud with one skin each; puffs(), scowl(), hoop()

    python assets/blender/run_slot.py fish_batch7a.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch7a.py tiles [only=Megalodon] [quick] [samples=16] [w=820] [views=quarter+side+eye+...]
    python assets/blender/run_slot.py fish_batch7a.py final                       export and all tiles in one go
    python assets/blender/fish_batch7a.py sheet                                   puts the tiles together (needs Pillow)
"""
import copy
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
import fish_batch5b as f5b  # noqa: E402,F401  (its finer eyes)
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (INK, LOD, SPACING, T, TAU, V, WHITE, Body, Fish, Geo, R, S, arg, body, both, cone, curve, cut_geo, dome, ell,  # noqa: E402
                         fan, flat, frame, grid_faces, horn, join, lidgeo, loft, mix, rad, ridge, smooth, star, stats, tube, unit)
from fish_batch5b import flame, speck  # noqa: E402
from fish_batch5c import clean, lathe, to_scene, token, torus  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB7A_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb7a"), "tiles")
NAME = "FishBatch7a"
MAXPARTS, MAXTRIS = 45, 9000
RARITY, ALL, LOOKS = {}, {}, {}


def fish(name, rarity, **kw):
    """eye / flank = (middle, width in studs, azimuth, tilt) of the two close-ups"""
    def deco(fn):
        LOOKS[name] = {k: kw.pop(k) for k in ("eye", "flank") if k in kw}
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- skins and fins
def foil(lead, trail, th, nrm, cs=(0, 0.10, 0.34, 0.68, 1.0), edge=0.0):
    """A solid fin between a front edge and a back edge (two rows of points, root to tip): thick near the front,
    thin at the back. th = half thickness (number or per point), nrm = the way its flat sides look."""
    lead, trail = np.asarray(lead, float), np.asarray(trail, float)
    n = len(lead)
    if len(trail) != n:
        raise ValueError((n, len(trail)))
    th = np.broadcast_to(np.asarray(th, float), (n,))
    nrm = np.asarray(nrm, float)
    nrm = np.repeat(nrm[None], n, 0) if nrm.ndim == 1 else nrm
    nrm = nrm / np.linalg.norm(nrm, axis=1, keepdims=True)
    prof = np.interp(cs, [0, 0.10, 0.34, 0.68, 1.0], [0.0, 0.72, 1.0, 0.62, edge])
    out = []
    for s in (1, -1):
        G = np.array([[lead[i] + (trail[i] - lead[i]) * c + nrm[i] * s * th[i] * p for c, p in zip(cs, prof)] for i in range(n)])
        v = G.reshape(-1, 3)
        fs = grid_faces(n, len(cs), False)
        m = smooth(v, fs)
        out.append(Geo(v, m if np.sum(m * np.repeat(nrm, len(cs), 0)) * s > 0 else -m, fs))
    return join(*out)


def stick(path, r, seg=4, cap=True, **kw):
    """a tube with exactly `seg` sides (fb.tube never goes below 5)"""
    was, fb.few = fb.few, lambda n, least=5: n
    try:
        return tube(np.asarray(path, float), r, seg, cap=cap, **kw)
    finally:
        fb.few = was


def hoop(r, th, m, seg=10, ring=3):
    """a thin ring round something, three-sided: cheaper than torus()"""
    a = np.linspace(0, TAU, seg + 1)
    return stick(np.stack([np.cos(a) * r, np.sin(a) * r, a * 0], 1), th, ring, cap=False).xf(m)


def along(pts, n):
    """n points along a polyline, evenly spaced"""
    p = np.asarray(pts, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    x = np.linspace(0, d[-1], n)
    return np.stack([np.interp(x, d, p[:, k]) for k in range(p.shape[1])], 1)


def lay(b, pts, w, rise=0.014, sink=0.012, lift=0.0):
    """A strip lying on the skin of a Body along (t, degrees) points, w = half width per point.
    Returns [(t in the middle, geo)] per stretch, so it can be handed to the segments."""
    P = np.array([b.pt(t, d, 1.0) for t, d in pts])
    N = np.array([b.nrm(t, d) for t, d in pts])
    w = np.broadcast_to(np.asarray(w, float), (len(P),))
    d = np.gradient(P, axis=0)
    s = np.cross(N, d)
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    P = P + N * lift
    G = np.stack([P + s * w[:, None] - N * sink, P + N * rise * np.minimum(1, w / 0.02)[:, None], P - s * w[:, None] - N * sink], 1)
    out = []
    for i in range(len(P) - 1):
        q = np.concatenate([G[i], G[i + 1]])
        g = flat(q, [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4)], out=np.repeat(((N[i] + N[i + 1]) / 2)[None], 4, 0))
        out.append(((pts[i][0] + pts[i + 1][0]) / 2, g))
    return out


def on_skin(f, b, cuts, strips, tag, rgb, mat="", mirror=True):
    for t, g in strips:
        f.add(f"{b.names[b.seg(cuts, t)]}_{tag}", both(g) if mirror else g, rgb, mat)


def fork(r, t, deg, ang, ln, w, kids=2, wild=34, aspect=0.0040, step=5):
    """A branching crack over the skin: list of ((t, degrees) points, half widths). ang: 0 = toward the tail,
    90 = up; ln = length as a share of the body; aspect = share of the body per degree round it."""
    pts, a = [(t, deg)], ang
    out = []
    for i in range(step):
        a = ang + (wild if i % 2 else -wild) * r.uniform(0.4, 1.0)
        q = ln / step * r.uniform(0.8, 1.2)
        t, deg = t + math.cos(rad(a)) * q, deg + math.sin(rad(a)) * q / aspect
        pts.append((t, deg))
    out.append((pts, w * np.linspace(1, 0.12, len(pts))))
    for k in range(kids):
        i = 1 + int((step - 2) * (k + 0.5) / max(kids, 1))
        sg = 1 if k % 2 == 0 else -1
        out += fork(r, *pts[i], ang + sg * r.uniform(38, 62), ln * r.uniform(0.38, 0.55), w * 0.62, 0, wild, aspect, 3)
    return out


def scute(b, outline, h, inset=0.22, peak=0.0, at=None, sink=0.03, back=0.0):
    """An armour plate on the skin: outline = (t, degrees) corners, standing h proud, its top `inset` smaller and
    rising to a point of height h + peak at `at` (the middle if None), pushed `back` studs toward the tail."""
    o = np.array(outline, float)
    c = o.mean(0) if at is None else np.array(at, float)
    n = len(o)
    low = [b.pt(t, d, 1.0) - b.nrm(t, d) * sink for t, d in o]
    q = c + (o - c) * (1 - inset)
    top = [b.pt(t, d, 1.0) + b.nrm(t, d) * h for t, d in q]
    tip = b.pt(*c, 1.0) + b.nrm(*c) * (h + peak) + b.back(c[0]) * back
    v = low + top + [tip]
    f = [x for i in range(n) for x in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i), (n + i, n + (i + 1) % n, 2 * n))]
    return flat(v, f, centre=b.pt(*c, 0.9) - b.nrm(*c) * 0.1)


def tooth(p, d, along_, w, ln, th=0.45, hook=0.0):
    """a flat three-sided blade of a tooth: from p along d, w = half width along the gum"""
    d, a = unit(np.asarray(d, float)), np.asarray(along_, float)
    a = unit(a - d * (a @ d))
    n = np.cross(d, a)
    p = np.asarray(p, float) - d * ln * 0.12
    return flat([p + a * w, p + n * w * th, p - a * w, p - n * w * th, p + d * ln * 1.12 + n * hook * ln], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], centre=p + d * ln * 0.3)


# ------------------------------------------------------------------------------- a mouth cut out of the skin
class Jaws:
    """The mouth of a shark. The skin of the head is cut along the line z = lip(y) from the corner at y = yh
    forward; a lower jaw of the same outline hangs from the corner, `gape` degrees open."""

    def __init__(self, b, lip, yh, gape, n=15, short=0.93, narrow=0.93, chin=0.05):
        self.b, self.lip, self.yh, self.gape = b, lip, yh, gape
        ty = lambda y: float(np.interp(-y, -b.P[:, 1], np.linspace(0, 1, len(b.P))))
        th = ty(yh)
        dg = np.linspace(-90, 85, 176)
        gap = lambda t: b.pt(t, -90)[2] - lip(b.pt(t, -90)[1])
        lo, hi = 0.0, th
        for _ in range(40):  # where the line leaves the underside of the snout
            m = (lo + hi) / 2
            lo, hi = (m, hi) if gap(m) > 0 else (lo, m)
        tf = hi
        half = []
        for t in tf + (th - tf) * np.linspace(1, 0, 60) ** 2.0:
            z = np.array([b.pt(t, d)[2] - lip(b.pt(t, d)[1]) for d in dg])
            half.append(b.pt(t, float(np.interp(0, z, dg)) if z[0] < 0 else -90))
        half[-1][0] = 0.0
        self.half = along(half, n)
        self.U = np.concatenate([self.half, (self.half * V(-1, 1, 1))[-2::-1]])
        self.zc, self.yf = self.half[0][2], self.half[-1][1]
        self.M = T(0, yh, self.zc) @ R("x", -gape)
        k = (self.half[:, 1] - yh) / (self.yf - yh)
        self.rim = np.stack([self.half[:, 0] * narrow, (self.half[:, 1] - yh) * short, chin * k ** 2], 1)
        self.L = np.concatenate([self.rim, (self.rim * V(-1, 1, 1))[-2::-1]])
        self.Lw = self.L @ self.M[:3, :3].T + self.M[:3, 3]

    def cut(self, f, names=("Head", "Head_belly")):
        """takes the mouth out of the skin"""
        hole = lambda x, y, z: np.minimum(y - self.yh, np.array([self.lip(q) for q in y]) - z) + 1e-7
        for nm in list(f.parts):
            if nm.split("__")[0] in names:
                keep = []
                for g in f.parts[nm]:
                    keep.append(cut_geo(g, hole)[1])
                f.parts[nm] = [g for g in keep if len(g.f)]

    def jaw(self, depth, back=0.42, k=8, power=2.4, square=0.85):
        """the skin of the lower jaw, open on top"""
        rows = [(self.rim[0][0] * q, -back * (1 - i / 3), 0.0) for i, q in ((0, 0.90), (1, 0.97), (2, 1.0))]
        rows = [V(*r) for r in rows] + list(self.rim)
        ln = self.rim[-1][1]
        a = np.linspace(0, 180, k)
        G = []
        for x, y, z in rows:
            d = depth * max(0.0, 1 - max(0, y / ln) ** power) ** (1 / 1.7) * (1 if y > 0 else 1 + y * 0.3)
            G.append([(math.copysign(abs(math.cos(rad(q))) ** square, math.cos(rad(q))) * x, y, z - math.sin(rad(q)) ** square * d) for q in a])
        v = np.array(G).reshape(-1, 3)
        fs = grid_faces(len(rows), k, False)
        mid = np.repeat(np.array([(0, r[1], r[2] - depth * 0.3) for r in rows]), k, 0)
        return Geo(v, smooth(v, fs, mid), fs).xf(self.M)

    def lining(self, deep=0.10, arch=0.10, ring=0.45, high=0.12):
        """the inside of the mouth: (roof and floor, throat)"""
        m = len(self.U)
        s = np.linspace(-1, 1, m)
        mid = (self.zc - math.sin(rad(self.gape)) * 0.10)
        x = self.U[:, 0] * ring
        y = np.full(m, self.yh + deep) + 0.10 * (1 - s ** 2)
        up = np.stack([x, y, mid + high * np.sqrt(1 - s ** 2 * 0.999)], 1)
        dn = np.stack([x, y - 0.05, mid - high * 1.25 * np.sqrt(1 - s ** 2 * 0.999)], 1)
        roof = [self.U + (up - self.U) * q + V(0, 0, 1) * (arch * math.sin(math.pi * q) * (1 - s ** 2))[:, None] for q in (0, 0.3, 0.65, 1.0)]
        floor = [self.Lw + (dn - self.Lw) * q - V(0, 0, 1) * (arch * 0.5 * math.sin(math.pi * q) * (1 - s ** 2))[:, None] for q in (1.0, 0.65, 0.3, 0)]
        gul = [up, up * 0.7 + dn * 0.3 + V(0, -0.16, 0), up * 0.3 + dn * 0.7 + V(0, -0.16, 0), dn]
        c = V(0, (self.yh + self.yf) / 2, mid)
        res = []
        for sheets in ((roof, floor), (gul,)):
            gs = []
            for rows in sheets:
                v = np.concatenate(rows)
                fs = grid_faces(len(rows), m, False)
                n = smooth(v, fs)
                gs.append(Geo(v, n if np.sum(n * (c - v)) > 0 else -n, fs))
            res.append(join(*gs))
        return res

    def gums(self, r=0.035, k=6):
        w = np.interp(np.linspace(0, 1, len(self.U)), [0, 0.08, 0.5, 0.92, 1], [0.4, 1, 1.1, 1, 0.4]) * r
        return join(stick(self.U + V(0, 0, 0.004), w, k), stick(self.Lw, w, k))

    def row(self, upper, n, size, inner=0.0, tilt=0.18, th=0.45, skip=(), seed=1, ends=(0.05, 0.95), hook=0.0, w=0.44, drop=0.0):
        """a row of teeth; size(s) = length at s = 0 .. 1 round the jaw; inner = studs behind the gum line"""
        r = random.Random(seed)
        C = along(self.U if upper else self.Lw, 121)
        up = V(0, 0, -1) if upper else (self.M[:3, :3] @ V(0, 0, 1))
        c = C.mean(0)
        out = []
        pitch = np.linalg.norm(np.diff(C, axis=0), axis=1).sum() * (ends[1] - ends[0]) / n
        for i in range(n):
            if i in skip:
                continue
            s = ends[0] + (ends[1] - ends[0]) * (i + 0.5) / n
            j = int(round(s * 120))
            a = unit(C[min(j + 2, 120)] - C[max(j - 2, 0)])
            o = unit(np.cross(a, up))
            o = o if o @ (C[j] - c) > 0 else -o
            ln = size(s) * r.uniform(0.88, 1.12)
            out.append(tooth(C[j] - o * inner + up * drop, up + o * tilt, a, min(pitch * 0.52, ln * w), ln, th, hook if (o @ np.cross(unit(up + o * tilt), a)) > 0 else -hook))
        return join(*out)


# ------------------------------------------------------------------------------- eyes that fill the screen
def burst(a_in, a_out, r, n=22, jit=0.0, seed=3, m=None):
    """a round patch of a ball with a rim of flames"""
    q = random.Random(seed)
    rows = [(0.0, [0] * (2 * n))]
    P = [(0, 0, 1)]
    ring = lambda ang: [(math.sin(rad(x)) * math.cos(TAU * i / (2 * n)), math.sin(rad(x)) * math.sin(TAU * i / (2 * n)), math.cos(rad(x))) for i, x in enumerate(ang)]
    P += ring([a_in * 0.6] * (2 * n)) + ring([(a_out + q.uniform(-jit, jit)) if i % 2 else a_in for i in range(2 * n)])
    v = np.array(P, float)
    k = 2 * n
    fs = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)] + [t for i in range(k) for t in ((1 + i, 1 + k + i, 1 + k + (i + 1) % k), (1 + i, 1 + k + (i + 1) % k, 1 + (i + 1) % k))]
    g = Geo(v * r, v, fs)
    return g if m is None else g.xf(m)


def stare(f, pos, out, size, white, outer, inner, pupil=INK, bulge=0.72, look=(0.08, 0.0), iris=54, slit=0.42, pup=33, lid=None, low=None, tilt=0, lid_rgb=None,
          lidpart="Head", rays=22, m=None, sides=(1, -1), up=(0, 0, 1), rim=None, seg=20):
    """An eye worth a close-up: ball, a burning iris in two colours (flames of the inner one lick into the outer
    one), a slit or round pupil, two lights. Everything is a layer on the ball, nothing is painted."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = unit(V(look[0], look[1], 1))
    G = frame((0, 0, 0), g)
    was, LOD[0] = LOD[0], 1.0
    p = dome((0, 0, 1), 1.066, pup, 18, 2)
    q = p.v.copy()
    q[:, 0] *= slit
    q[:, 1] *= 1.22 if slit < 0.95 else 1.0
    q[:, 2] = np.sqrt(np.maximum(1.066 ** 2 - q[:, 0] ** 2 - q[:, 1] ** 2, 0))
    res = [("Eye", dome((0, 0, 1), 1, 106, seg, 4), white, ""), ("Eye_iris", dome(g, 1.024, iris, seg, 4), outer, "n"),
           ("Eye_core", burst(iris * 0.50, iris * 0.84, 1.040, rays, iris * 0.07).xf(G), inner, "n"), ("Pupil", Geo(q, p.n, p.f).xf(G), pupil, ""),
           ("Eye_shine", join(dome(unit(g + V(0.30, 0.38, 0)), 1.092, 11.5, 11, 1), dome(unit(g + V(-0.27, -0.30, 0)), 1.088, 6, 8, 1)), WHITE, "n")]
    lids = []
    if lid is not None:
        lids.append(lidgeo(62 - 78 * lid, 100, 1.12).xf(R("z", -tilt)))
    if low is not None:
        lids.append(lidgeo(62 - 78 * low, 100, 1.105).xf(R("z", 180 + tilt * 0.3)))
    if lids:
        res.append((lidpart, join(*lids), lid_rgb, ""))
    if rim:
        rr, col, piece = rim
        a = np.linspace(0, TAU, 17)
        res.append((piece, tube(np.stack([np.cos(a) * 1.06, np.sin(a) * 1.06, a * 0 + 0.10], 1), rr, 5, cap=False), col, ""))
    LOD[0] = was
    for s in sides:
        for nm, x, col, mt in res:
            x = x.xf(E)
            x = x if s > 0 else x.mirror()
            f.add(nm, x if m is None else x.xf(m), col, mt)


def puffs(balls, seg=13, rings=8, sq=0.86):
    """a heap of round clouds without the triangles that lie inside a neighbour"""
    out = []
    inside = lambda v, c, r: ((v[:, 0] - c[0]) ** 2 + (v[:, 1] - c[1]) ** 2 + ((v[:, 2] - c[2]) / sq) ** 2) < (r * 0.97) ** 2
    for i, (c, r) in enumerate(balls):
        g = ell(c, (r, r, r * sq), seg, rings)
        hid = np.zeros(len(g.f), bool)
        for j, (c2, r2) in enumerate(balls):
            if j != i:
                hid |= inside(g.v, c2, r2)[g.f].all(1)
        out.append(Geo(g.v, g.n, g.f[~hid]))
    return join(*out)


def scowl(E, r, th, seg=6):
    """the bar of bone over an eye socket: high behind, low toward the nose. Local x = toward the nose, y = up"""
    p = curve([(-1.25 * r, 0.80 * r, -0.05), (-0.62 * r, 0.98 * r, 0.05), (0.15 * r, 0.74 * r, 0.09), (0.86 * r, 0.24 * r, 0.07), (1.42 * r, -0.24 * r, -0.05)], 9)
    return tube(p, th * np.array([0.12, 0.60, 0.88, 1.0, 1.0, 0.92, 0.74, 0.46, 0.10]), seg, side=(0, 0, 1), flatten=1.25).xf(E)


def finer(g, near, r):
    """splits the triangles close to a place in four, so that a hole cut there gets a smooth edge"""
    c = g.v[g.f].mean(1)
    big = np.linalg.norm(c - near, axis=1) < r
    v, n, k = [g.v], [g.n], len(g.v)
    fs = [g.f[~big]]
    a, b, c = (g.f[big][:, i] for i in range(3))
    m = []
    for p, q in ((a, b), (b, c), (c, a)):
        v.append((g.v[p] + g.v[q]) / 2)
        x = g.n[p] + g.n[q]
        n.append(x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9))
        m.append(np.arange(k, k + len(p)))
        k += len(p)
    fs += [np.stack(q, 1) for q in ((a, m[0], m[2]), (b, m[1], m[0]), (c, m[2], m[1]), (m[0], m[1], m[2]))]
    return Geo(np.concatenate(v), np.concatenate(n), np.concatenate(fs))


def washer(r0, r1, h, m=None, n=10):
    """a low ring lying on a surface, without an underside"""
    a = np.arange(n) * TAU / n
    v = np.concatenate([np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 + z], 1) for r, z in ((r0, -h * 0.4), ((r0 + r1) / 2, h), (r1, -h * 0.4))])
    g = Geo(v, np.repeat(V(0, 0, 1)[None], len(v), 0), grid_faces(3, n, True))
    c = np.stack([np.cos(a), np.sin(a), a * 0], 1)
    g.n = np.concatenate([V(0, 0, 0.8) - c * 0.6, V(0, 0, 1) + c * 0, V(0, 0, 0.8) + c * 0.6])
    return g if m is None else g.xf(m)


def brow(b, pts, r, grow=1.0, seg=6, flat_=0.8):
    """a ridge of bone over the eye: a swelling along (t, degrees) points of the skin, not a loose sausage"""
    p = np.array([b.pt(t, d, grow) for t, d in along(curve([(t, d / 300, 0) for t, d in pts], 20), 9) [:, :2] * V(1, 300)[:2]])
    n = b.nrm(*pts[len(pts) // 2])
    return tube(p, r * np.array([0.10, 0.55, 0.85, 1.0, 1.0, 0.92, 0.75, 0.45, 0.08]), seg, side=n, flatten=flat_)


def link(m, r=0.075, th=0.022, ln=1.5):
    """one link of a chain, long along local Y"""
    a = np.linspace(0, TAU, 11)
    return stick(np.stack([np.cos(a) * r, np.sin(a) * r * ln, a * 0], 1), th, 4).xf(m)


def chain(pts, n, r=0.075, th=0.022):
    p = along(curve(pts, 40), n + 1)
    out = []
    for i in range(n):
        d = p[i + 1] - p[i]
        out.append(link(T(*((p[i] + p[i + 1]) / 2)) @ frame((0, 0, 0), unit(np.cross(d, V(1, 0, 0) if i % 2 else V(0.2, 0, 1))) if abs(unit(d)[0]) < 0.9 else (0, 0, 1), d), r, th, np.linalg.norm(d) * 0.72 / r))
    return join(*out)


def tips_of(pts):
    return np.array(pts, float)


# ------------------------------------------------------------------------------- Secret: Megalodon
@fish("Megalodon", "Secret", cam=-54, tilt=12, eye=((-0.55, 0.90, 0.36), 1.10, -66, 5), flank=((-0.4, -0.05, 0.22), 2.5, -80, 8))
def megalodon(f):
    slate, dusk, plate, belly = (66, 74, 98), (44, 49, 68), (30, 32, 44), (206, 206, 216)
    lava, hot, gum, maw = (255, 34, 14), (255, 116, 6), (126, 26, 40), (92, 14, 26)
    rust, scar, ivory = (166, 84, 44), (128, 136, 160), (255, 244, 216)
    b = Body([(0, 1.78, 0.16), (0, 1.25, 0.16), (0, 0.5, 0.10), (0, -0.4, 0.05), (0, -1.3, 0.07), (0, -2.10, 0.20)],
             [(0, 0.24, 0.17, 0.12), (0.07, 0.42, 0.32, 0.21), (0.17, 0.58, 0.52, 0.40), (0.30, 0.68, 0.70, 0.62), (0.42, 0.65, 0.70, 0.60), (0.56, 0.47, 0.52, 0.46),
              (0.70, 0.29, 0.35, 0.29), (0.84, 0.14, 0.19, 0.15), (0.94, 0.085, 0.12, 0.10), (1, 0.075, 0.10, 0.09)], square=0.92, nose=0.055)
    cuts = [0, 0.37, 0.51, 0.64, 0.76, 0.88, 1.0]
    skin = lambda k: mix(slate, dusk, k / 6)
    body(f, b, cuts, skin, lambda k: belly if k < 5 else skin(6), first="Head", rings=3, nb=14, nl=7, low=203, poke=0.0, rings0=15)
    lip = lambda y: float(np.interp(y, [0.60, 0.80, 1.10, 1.40, 1.60], [-0.13, -0.06, -0.015, -0.03, -0.06]))
    J = Jaws(b, lip, 0.62, 34, n=15, short=0.94, narrow=0.94, chin=0.09)
    J.cut(f)
    f.add("Head_belly", J.jaw(0.36), belly)
    roof, throat = J.lining(0.34, 0.09, 0.66, 0.15)
    f.add("Mouth", roof, maw), f.add("Mouth_throat", throat, hot, "n")
    f.add("Mouth_gum", J.gums(0.044, 4), gum)
    f.add("Mouth_gum", ell((0, 1.06, -0.36), (0.21, 0.30, 0.085), 11, 6, R("x", -26)), gum)
    big = lambda s: 0.115 + 0.125 * math.sin(math.pi * s) ** 0.8
    f.add("Teeth", join(J.row(True, 17, big, 0.0, 0.22, skip=(4,), seed=2), J.row(True, 14, lambda s: big(s) * 0.72, 0.075, 0.0, seed=3),
                        J.row(False, 15, lambda s: big(s) * 0.92, 0.0, 0.20, skip=(9,), seed=4), J.row(False, 12, lambda s: big(s) * 0.66, 0.075, 0.0, seed=5)), ivory)

    # ---- the eye, deep under a brow of iron
    te = 0.198
    p, o = b.pt(te, 27, 0.90), unit(V(0.88, 0.42, 0.20))
    stare(f, p, o, 0.188, (26, 8, 14), lava, hot, lid=0.42, tilt=20, lid_rgb=plate, lidpart="Head_plate", look=(0.10, -0.04), slit=0.34, iris=57, rim=(0.13, plate, "Head_plate"))

    def armour(piece, o_, h, inset, peak, at=None, back=0.0, pair=True, glow=1.0):
        """a plate with fire showing in the gap round it"""
        g = scute(b, o_, h, inset, peak, at, back=back)
        f.add(piece, both(g) if pair else g, plate)
        if glow:
            c = np.mean(o_, 0)
            g = scute(b, [c + (np.array(q) - c) * (1 + 0.13 * glow) for q in o_], 0.004, 0.12, 0.0, sink=0.02)
            f.add(piece.replace("plate", "crack"), both(g) if pair else g, lava, "n")
    armour("Head_plate", [(0.110, 44), (0.140, 31), (0.200, 38), (0.258, 34), (0.300, 46), (0.262, 64), (0.150, 64)], 0.095, 0.20, 0.09, (0.200, 45), glow=0)  # the brow
    armour("Head_plate", [(0.270, 8), (0.300, 0), (0.340, 10), (0.342, 30), (0.312, 38), (0.274, 26)], 0.045, 0.22, 0.045)
    armour("Head_plate", [(0.040, 90), (0.070, 58), (0.122, 70), (0.122, 110), (0.070, 122)], 0.034, 0.22, 0.04, pair=False)
    armour("Head_plate", [(0.136, 90), (0.150, 71), (0.235, 71), (0.268, 90), (0.235, 109), (0.150, 109)], 0.060, 0.18, 0.13, (0.225, 90), back=0.10, pair=False)
    f.add("Head_plate", both(horn([b.pt(0.225, 50, 0.95), b.pt(0.245, 51, 1.24), b.pt(0.300, 56, 1.46)], 0.100, 6, 6)), plate)

    # a ridge of plates all the way down the spine, a row of smaller ones beside it
    for t, dt, h, w in ((0.305, 0.040, 0.26, 24), (0.360, 0.034, 0.24, 23), (0.540, 0.036, 0.32, 27), (0.612, 0.036, 0.30, 30), (0.684, 0.034, 0.26, 33), (0.752, 0.032, 0.21, 36), (0.818, 0.030, 0.17, 38), (0.880, 0.028, 0.12, 40)):
        armour(f"{b.names[b.seg(cuts, t)]}_plate", [(t - dt, 90), (t - dt * 0.5, 90 - w), (t + dt * 0.7, 90 - w), (t + dt, 90), (t + dt * 0.7, 90 + w), (t - dt * 0.5, 90 + w)], 0.035, 0.30, h, (t + dt * 0.35, 90), back=h * 0.75, pair=False, glow=0)
    for t, d, k in ((0.414, 50, 1.15), (0.482, 49, 1.15), (0.552, 45, 1.05), (0.622, 43, 0.95), (0.692, 40, 0.85), (0.758, 38, 0.7)):
        armour(f"{b.names[b.seg(cuts, t)]}_plate", [(t - 0.030 * k, d), (t - 0.008, d - 13), (t + 0.030 * k, d - 4), (t + 0.024 * k, d + 11), (t - 0.012, d + 12)], 0.036, 0.26, 0.05, glow=1.0)

    # ---- gills and cracks with fire behind them, white scars of old fights
    for k, t in enumerate((0.318, 0.336, 0.354)):
        q = [(t + 0.010 * math.sin((d + 34) / 52 * math.pi), d) for d in np.linspace(-34, 0 if k == 0 else 4, 6)]
        on_skin(f, b, cuts, lay(b, q, 0.017 * np.array([0.3, 1, 1, 1, 1, 0.3])), "crack", lava, "n")
    # three molten claw marks across the flank: whatever did this was bigger still
    for j in range(3):
        u = np.linspace(0, 1, 7)
        q = [(0.408 + 0.036 * j + 0.055 * x + 0.012 * math.sin(x * 3), 33 - 4 * j - (62 - 6 * j) * x) for x in u]
        w = (0.040, 0.046, 0.036)[j] * np.sin(np.pi * np.clip(u * 0.92 + 0.04, 0, 1)) ** 0.7
        on_skin(f, b, cuts, lay(b, q, w + 0.018, 0.002), "plate", plate)
        on_skin(f, b, cuts, lay(b, q, w, 0.016, 0.004), "crack", lava, "n")
        on_skin(f, b, cuts, lay(b, q[1:-1], w[1:-1] * 0.36, 0.026, -0.010), "hot", hot, "n")
    r = random.Random(11)
    net = fork(r, 0.500, 8, 4, 0.14, 0.032, 2) + fork(r, 0.640, 14, 2, 0.15, 0.028, 2) + fork(r, 0.785, 14, -4, 0.11, 0.022, 1) + fork(r, 0.232, 0, 2, 0.05, 0.016, 1) + fork(r, 0.42, -14, 190, 0.05, 0.014, 0)
    for q, w in net:
        on_skin(f, b, cuts, lay(b, q, w), "crack", lava, "n")
    # round scars left by the suckers of a kraken
    for t, d, q in ((0.565, -8, 0.052), (0.600, -2, 0.040), (0.628, -10, 0.032), (0.100, 14, 0.030), (0.120, 4, 0.022)):
        f.add(f"{b.names[b.seg(cuts, t)]}_scar", both(washer(q * 0.62, q * 1.2, 0.016, frame(b.pt(t, d, 1.0), b.nrm(t, d)))), scar)
    q = [(0.075 + 0.085 * u, 38 - 30 * u) for u in np.linspace(0, 1, 6)]
    on_skin(f, b, cuts, lay(b, q, 0.014 * np.array([0.1, 0.8, 1, 1, 0.8, 0.1]), 0.010), "scar", scar)
    f.add("Head_plate", both(ell((0, 0, 0), (0.028, 0.045, 0.012), 8, 5).xf(frame(b.pt(0.035, 38, 1.0), b.nrm(0.035, 38)))), plate)

    # ---- the torn dorsal, with an anchor nobody ever got back
    lead = curve([(0, 0.24, 0.60), (0, -0.02, 1.02), (0, -0.30, 1.40), (0, -0.62, 1.66)], 11)
    trail = tips_of([(-0.60, 0.56), (-0.52, 0.74), (-0.62, 0.86), (-0.50, 0.98), (-0.40, 1.10), (-0.42, 1.22), (-0.60, 1.30), (-0.70, 1.40), (-0.60, 1.44), (-0.70, 1.56), (-0.64, 1.67)])
    trail = np.stack([trail[:, 0] * 0, trail[:, 0], trail[:, 1]], 1)
    f.add("Spine1_0", foil(lead, trail, np.linspace(0.085, 0.012, 11), (1, 0, 0)), skin(1))
    f.add("Spine1_0_crack", tube(trail[1:10], 0.016, 5), lava, "n")
    A = T(0, -0.44, 1.05) @ R("x", 54) @ S(1.10)
    a = np.linspace(rad(205), rad(335), 11)
    arms = tube(np.stack([a * 0, np.cos(a) * 0.40, 0.40 + np.sin(a) * 0.40], 1), np.interp(np.linspace(0, 1, 11), [0, 0.5, 1], [0.034, 0.062, 0.034]), 6)
    fl = [flat([(0.10, 0, -0.05), (-0.10, 0, -0.05), (0, 0.035, 0.02), (0, -0.035, 0.02), (0, 0, 0.20)], [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (0, 1, 2), (0, 1, 3)], centre=V(0, 0, 0.03)).xf(T(0, math.cos(x) * 0.40, 0.40 + math.sin(x) * 0.40) @ R("x", sg)) for x, sg in ((a[0], 26), (a[-1], -26))]
    f.add("Spine1_0_anchor", join(tube(np.array([(0, 0, 0.0), (0, 0, 0.45), (0, 0, 0.92)]), [0.066, 0.050, 0.046], 7), arms, *fl, tube(np.array([(-0.24, 0, 0.78), (0, 0, 0.78), (0.24, 0, 0.78)]), [0.030, 0.042, 0.030], 7),
                                  ell((-0.25, 0, 0.78), 0.050, 7, 5), ell((0.25, 0, 0.78), 0.050, 7, 5), torus(0.085, 0.024, T(0, 0, 1.0) @ R("y", 90), 12, 5)).xf(A), rust)
    e = (A @ V(0, 0, 1.08, 1))[:3]
    f.add("Spine1_0_anchor", chain([e, e + V(0.02, -0.18, -0.08), e + V(0.05, -0.28, -0.32), e + V(0.0, -0.22, -0.56)], 4, 0.058, 0.021), rust)

    # ---- fins like old blades
    lead = curve([(0.48, 0.42, -0.22), (0.86, 0.26, -0.46), (1.20, -0.10, -0.68), (1.36, -0.52, -0.80)], 11)
    trail = np.array([(0.46, -0.14, -0.26), (0.58, -0.20, -0.34), (0.72, -0.18, -0.42), (0.80, -0.30, -0.50), (0.88, -0.24, -0.53), (0.98, -0.32, -0.60), (1.04, -0.46, -0.65), (1.12, -0.38, -0.68), (1.20, -0.48, -0.73), (1.28, -0.56, -0.77), (1.365, -0.535, -0.805)])
    g = foil(lead, trail, np.linspace(0.075, 0.012, 11), unit(V(0.52, 0.05, 0.85)))
    f.add("Fin_pectoral_R", g, skin(2)), f.add("Fin_pectoral_L", g.mirror(), skin(2))
    last = b.names[-1]
    lead = curve([(0, -1.70, 0.24), (0, -2.10, 0.54), (0, -2.42, 0.98), (0, -2.86, 1.42)], 11)
    trail = np.array([(-2.20, 0.18), (-2.30, 0.36), (-2.42, 0.52), (-2.38, 0.62), (-2.52, 0.76), (-2.64, 0.92), (-2.58, 0.98), (-2.70, 1.10), (-2.86, 1.16), (-2.78, 1.24), (-2.87, 1.43)])
    t2 = np.stack([trail[:, 0] * 0, trail[:, 0], trail[:, 1]], 1)
    f.add(last, foil(lead, t2, np.linspace(0.105, 0.012, 11), (1, 0, 0)), skin(6))
    f.add(f"{last}_crack", tube(t2[2:10], 0.015, 5), lava, "n")
    lead = curve([(0, -1.74, 0.08), (0, -2.06, -0.12), (0, -2.30, -0.42), (0, -2.56, -0.62)], 8)
    trail = np.array([(-2.20, 0.22), (-2.26, 0.08), (-2.36, -0.04), (-2.32, -0.14), (-2.44, -0.28), (-2.52, -0.38), (-2.48, -0.48), (-2.565, -0.625)])
    f.add(last, foil(lead, np.stack([trail[:, 0] * 0, trail[:, 0], trail[:, 1]], 1), np.linspace(0.065, 0.012, 8), (1, 0, 0)), skin(6))
    k = b.names[b.seg(cuts, 0.70)]
    z0 = b.pt(0.70, -90, 0.85)
    f.add(k, foil(curve([z0 + V(0, 0.16, 0.02), z0 + V(0, -0.02, -0.18), z0 + V(0, -0.24, -0.32)], 5), curve([z0 + V(0, -0.10, 0.04), z0 + V(0, -0.14, -0.10), z0 + V(0, -0.25, -0.33)], 5), np.linspace(0.04, 0.01, 5), (1, 0, 0)), skin(3))


# ------------------------------------------------------------------------------- Secret: Phantom Megalodon
def tongue_of_fire(pts, w, n=8, flat_=0.34, seg=6, fat=0.26, foot=0.62):
    """a flat flame in the middle plane of the fish: pts = (y, z) from its foot to its point"""
    t = np.linspace(0, 1, n)
    rr = w * np.where(t < fat, foot + (1 - foot) * np.sin(t / fat * math.pi / 2), np.maximum(1 - (t - fat) / (1 - fat), 0) ** 0.9)
    rr[-1] = 0.006
    return tube(curve([(0, y, z) for y, z in pts], n), rr, seg, side=(1, 0, 0)).xf(S(flat_, 1, 1))


def heart(r, th=0.5, n=14):
    """a plump heart, its point down, lying in the YZ plane"""
    a = np.linspace(0, TAU, n, endpoint=False)
    y, z = 16 * np.sin(a) ** 3, 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)
    rows, mid = [], []
    for q, x in ((0.0, 1.0), (0.45, 0.86), (0.80, 0.52), (1.0, 0.0), (0.80, -0.52), (0.45, -0.86), (0.0, -1.0)):
        rows.append(np.stack([a * 0 + x * th * r, y / 16 * q * r, (z + 2.5) / 16 * q * r], 1))
    v = np.concatenate(rows)
    fs = grid_faces(7, n, True)
    return Geo(v, smooth(v, fs, v * 0), fs)


def shell(f, b, cuts, names, cols, mats, grow=1.0, nb=22, rings=4, rings0=15):
    """The skin of a see-through Body: like body(), but without the collars that reach into the piece in front
    (one would see them), and one colour all round."""
    ang = np.linspace(0, 360, nb, endpoint=False) + 90
    ts, own = [], []
    for k in range(len(cuts) - 1):
        us = np.linspace(0, 1, rings0 + 1) ** 1.8 if k == 0 else np.linspace(0, 1, rings + 1)
        for t in (cuts[k] + (cuts[k + 1] - cuts[k]) * us)[1 if k else 0:]:
            ts.append(t), own.append(k)
    g = lambda t: grow if np.isscalar(grow) else grow(t)
    G = np.array([[b.pt(t, a, g(t)) for a in ang] for t in ts])
    v = G.reshape(-1, 3)
    n = smooth(v, grid_faces(len(ts), nb, True), np.repeat(np.array([b.c(t) for t in ts]), nb, 0))
    fs = grid_faces(len(ts), nb, True).reshape(len(ts) - 1, -1, 3)
    for k, nm in enumerate(names):
        f.add(nm, Geo(v, n, np.concatenate([fs[i] for i in range(len(ts) - 1) if own[i + 1] == k])), cols[k], mats[k])


def hollow(f, start, holes):
    """cuts balls (middle, radius) out of the parts whose names start like this"""
    for nm in [k for k in f.parts if k.startswith(start)]:
        gs = []
        for g in f.parts[nm]:
            for c, r in holes:
                g = cut_geo(g, lambda x, y, z: r - np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) + 1e-7)[1]
            gs.append(g)
        f.parts[nm] = gs


def socket(E, r, deep=1.0, seg=18):
    """the inside of an eye socket: a bowl one looks into"""
    g = dome((0, 0, -1), 1, 98, seg, 5).xf(S(r, r, r * deep))
    return Geo(g.v, -g.n, g.f).xf(E)


def rib(b, t, side, a0, a1, r, grow=0.86, sweep=0.05, n=9, seg=5, flat_=0.7):
    """one rib along the inside of a Body, thick in the middle, swept back at its lower end"""
    u = np.linspace(0, 1, n)
    p = np.array([b.pt(t + sweep * x ** 1.6, 90 - side * (a0 + (a1 - a0) * x), grow) for x in u])
    return stick(p, r * np.interp(u, [0, 0.15, 0.6, 1], [0.8, 1.0, 0.9, 0.35]), seg, side=(0, 1, 0), flatten=flat_)


@fish("Phantom Megalodon", "Secret", cam=-50, tilt=10, eye=((-0.50, 0.86, 0.34), 1.25, -66, 4), flank=((-0.4, -0.1, 0.25), 2.5, -84, 5))
def phantom(f):
    ice, wisp, bone, cyan, night, soul, pale = (128, 196, 255), (186, 230, 255), (236, 250, 255), (20, 176, 255), (4, 24, 60), (255, 12, 66), (40, 172, 255)
    b = Body([(0, 1.70, -0.02), (0, 1.15, 0.04), (0, 0.45, 0.06), (0, -0.4, 0.00), (0, -1.15, 0.10), (0, -1.80, 0.40)],
             [(0, 0.20, 0.15, 0.11), (0.08, 0.39, 0.32, 0.20), (0.20, 0.56, 0.55, 0.40), (0.34, 0.66, 0.70, 0.60), (0.50, 0.60, 0.66, 0.56), (0.66, 0.42, 0.48, 0.40),
              (0.82, 0.24, 0.29, 0.25), (1, 0.08, 0.11, 0.10)], square=0.95, nose=0.06)
    cuts = [0, 0.40, 0.55, 0.70, 0.85, 1.0]
    b.names = ["Head"] + [f"Spine1_{k}" for k in range(4)]
    shell(f, b, cuts, b.names, [ice] * 5, ["t66"] * 5, nb=18, rings0=12)
    h = Fish("x")
    shell(h, b, [0, 0.33], ["Head_skull"], [bone], [""], grow=0.86, nb=17, rings0=10)
    lip = lambda y: float(np.interp(y, [0.52, 0.75, 1.05, 1.35, 1.55], [-0.16, -0.09, -0.05, -0.07, -0.12]))
    J = Jaws(b, lip, 0.55, 38, n=15, short=0.95, narrow=0.94, chin=0.10)
    J.cut(f, ("Head",)), J.cut(h, ("Head_skull",))
    f.add("Head", J.jaw(0.30), ice, "t66")
    # its side is torn open: one looks straight at the heart
    tc, dc, rt, rd = 0.424, 2.0, 0.104, 42.0
    edge = lambda a_: 1 + 0.13 * np.sin(5 * a_ + 0.6) + 0.07 * np.sin(9 * a_)
    ys_, ts_ = -b.P[:, 1], np.linspace(0, 1, len(b.P))

    def torn(x, y, z):
        t = np.interp(-y, ys_, ts_)
        w = np.array([b.get(b.prof, q) for q in t])
        zc = np.array([b.c(q)[2] for q in t])
        d = np.degrees(np.arctan2((z - zc) / np.where(z > zc, w[:, 1], w[:, 2]), np.abs(x) / w[:, 0]))
        u_, v_ = (t - tc) / rt, (d - dc) / rd
        return edge(np.arctan2(v_, u_)) - np.hypot(u_, v_) + 1e-7
    for nm in ("Head", "Spine1_0", "Spine1_1"):
        for key in [q for q in f.parts if q.startswith(nm + "__")]:
            f.parts[key] = [cut_geo(finer(finer(g, b.pt(tc, dc), 0.52), b.pt(tc, 180 - dc), 0.52), torn)[1] for g in f.parts[key]]
    a = np.linspace(0, TAU, 33)
    q = edge(a) * 1.0
    strip = lay(b, [(tc + math.cos(x) * k * rt, dc + math.sin(x) * k * rd) for x, k in zip(a, q)], 0.020 + 0.014 * np.sin(5 * a + 0.6) ** 2, 0.020)
    for t, g in strip:
        f.add("Head_crack" if t < cuts[1] else "Spine1_0_bone", both(g), cyan if t < cuts[1] else pale, "n")
    # an eye socket you can look into, with a flame burning in it
    p, o = b.pt(0.225, 27, 0.97), unit(V(0.90, 0.36, 0.22))
    r0 = 0.195
    E = frame(p, o)
    holes = [(p * V(s, 1, 1), r0) for s in (1, -1)]
    hollow(f, "Head__", holes)
    c2 = b.pt(0.315, 6, 0.86)  # the hole behind the cheekbone
    hollow(h, "Head_skull", [(c, r * 1.10) for c, r in holes] + [(c2 * V(s, 1, 1), 0.17) for s in (1, -1)])
    for nm, g in h.parts.items():  # its back edge has crumbled away
        f.add("Head_skull", cut_geo(join(*g), lambda x, y, z: 0.62 + 0.13 * abs(np.sin(np.arctan2(z, np.abs(x)) * 4.5 + 0.6)) - y + 1e-7)[1], bone)
    b2 = copy.copy(b)
    b2.prof = b.prof * 0.865
    r = random.Random(4)
    for q, w in fork(r, 0.10, 62, 20, 0.12, 0.030, 2) + fork(r, 0.115, 16, 10, 0.07, 0.022, 1):
        for t, g in lay(b2, q, w, 0.012):
            f.add("Head_crack", both(g), cyan, "n")
    f.add("Eye", both(ell((0, 0, 0), (0.030, 0.070, 0.022), 9, 5).xf(frame(b2.pt(0.045, 40), b2.nrm(0.045, 40), (0.3, 1, 0)))), night)
    f.add("Eye", both(socket(E, r0 * 1.03, 1.25)), night)
    a = np.linspace(0, TAU, 19)
    f.add("Head_skull", both(join(tube(np.stack([np.cos(a) * r0 * 1.04, np.sin(a) * r0 * 1.04, a * 0], 1), 0.030, 5, cap=False).xf(E), scowl(E, r0, 0.082))), bone)
    fl = lambda pts, w, x=0.0, z=0.0: tube(curve([(q[0] + x, q[1], z + q[2]) for q in pts], 8), np.append(w * np.array([0.5, 0.92, 1, 0.86, 0.62, 0.38, 0.18]), 0.004), 6)
    f.add("Eye_iris", both(join(fl([(0.02, -0.135, -0.03), (0.02, -0.03, 0.0), (0.0, 0.07, 0.01), (-0.06, 0.175, 0.0)], 0.104), fl([(-0.04, -0.07, -0.05), (-0.09, 0.01, 0.0), (-0.145, 0.11, 0.02)], 0.054), fl([(0.07, -0.08, -0.05), (0.11, -0.02, 0.0), (0.115, 0.05, 0.0)], 0.046)).xf(E)), cyan, "n")
    f.add("Eye_core", both(join(fl([(0.02, -0.105, 0.06), (0.02, -0.03, 0.085), (0.0, 0.055, 0.075)], 0.056)).xf(E)), WHITE, "n")
        # teeth of ice in jaws of bone; breath of light in the throat
    roof, throat = J.lining(0.16, 0.10, 0.60, 0.16)
    f.add("Mouth", roof, (24, 92, 160)), f.add("Mouth_throat", throat, cyan, "n")
    f.add("Head_skull", J.gums(0.036, 4), bone)
    big = lambda s: 0.12 + 0.15 * math.sin(math.pi * s) ** 0.8
    f.add("Teeth", join(J.row(True, 15, big, 0.0, 0.20, skip=(3, 10), seed=2), J.row(True, 12, lambda s: big(s) * 0.62, 0.07, 0.0, seed=3),
                        J.row(False, 13, lambda s: big(s) * 0.92, 0.0, 0.18, skip=(8,), seed=4), J.row(False, 10, lambda s: big(s) * 0.6, 0.07, 0.0, seed=5)), WHITE)
    # the skeleton: a spine of light with ribs, and the heart that never stopped
    for k in range(5):
        c0, c1 = max(cuts[k], 0.33), cuts[k + 1]
        n = 2 if k == 0 else 3
        for i in range(n):
            t = c0 + (c1 - c0) * (i + 0.5) / n
            w = float(np.mean(b.get(b.prof, t)))
            c, d, up = b.pt(t, 90, 0.42), b.back(t), b.up(t)
            q = 0.030 + 0.085 * w
            f.add(f"{b.names[k]}_bone", join(tube(np.array([c - d * q * 0.95, c - d * q * 0.4, c + d * q * 0.4, c + d * q * 0.95]), [q * 0.95, q * 0.6, q * 0.6, q * 0.95], 5),
                                             cone(c + up * q * 0.4, c + up * (q + 0.36 * w) + d * 0.22 * w, q * 0.42, 4)), pale, "n")
        if k in (1, 2):
            for i in range(3):
                t = c0 + (c1 - c0) * (i + 0.3) / 3
                f.add(f"{b.names[k]}_bone", both(rib(b, t, 1, 16, 150 - 12 * (i + 3 * (k - 1)), 0.036 - 0.003 * (i + 3 * (k - 1)), n=7, seg=4)), pale, "n")
    H_ = T(0, 0.13, -0.075) @ R("x", 12)
    f.add("Spine1_0_heart", heart(0.27, 0.80).xf(H_), soul, "n"), f.add("Spine1_0_heart", heart(0.36, 0.82).xf(H_), (255, 40, 96), "t40")
    # it burns away into the water: a fin of cold fire on the back, one for a tail, small ones between
    tip = b.c(1.0)
    F = lambda nm, pts, w, layers=2: (f.add(nm + "_wisp", tongue_of_fire(pts, w), wisp, "t40"), layers > 1 and f.add(nm + "_fire", tongue_of_fire([(y + (pts[0][0] - y) * 0.22, z + (pts[0][1] - z) * 0.22) for y, z in pts], w * 0.55, flat_=0.75), cyan, "n"))
    F("Spine1_0", [(0.02, 0.50), (-0.18, 1.00), (-0.52, 1.36), (-0.98, 1.52)], 0.27)
    F("Spine1_0", [(-0.22, 0.52), (-0.46, 0.92), (-0.80, 1.10), (-1.20, 1.10)], 0.19)
    F("Spine1_0", [(0.24, 0.56), (0.14, 0.84), (-0.04, 1.04), (-0.30, 1.22)], 0.13, 1)
    F("Spine1_1", [(-0.52, 0.48), (-0.72, 0.70), (-1.02, 0.80), (-1.30, 0.76)], 0.12, 1)
    F("Spine1_2", [(-0.98, 0.40), (-1.14, 0.62), (-1.38, 0.74), (-1.62, 0.92)], 0.10, 1)
    y, z = tip[1], tip[2]
    F("Spine1_3", [(y + 0.10, z - 0.02), (y - 0.26, z + 0.34), (y - 0.40, z + 0.86), (y - 0.86, z + 1.28)], 0.22)
    F("Spine1_3", [(y + 0.06, z - 0.02), (y - 0.44, z + 0.10), (y - 0.76, z + 0.42), (y - 1.22, z + 0.50)], 0.17)
    F("Spine1_3", [(y + 0.10, z), (y - 0.26, z - 0.22), (y - 0.40, z - 0.62), (y - 0.80, z - 0.86)], 0.18)
    F("Spine1_3", [(y + 0.20, z - 0.06), (y - 0.02, z - 0.34), (y - 0.10, z - 0.58), (y - 0.34, z - 0.80)], 0.09, 1)
    # side fins of the same stuff
    n = unit(V(0.50, 0.05, 0.85))
    lead = curve([(0.50, 0.36, -0.24), (0.88, 0.18, -0.46), (1.20, -0.20, -0.62), (1.42, -0.76, -0.62)], 11)
    trail = np.array([(0.46, -0.22, -0.26), (0.58, -0.50, -0.30), (0.66, -0.34, -0.38), (0.78, -0.34, -0.46), (0.92, -0.76, -0.48), (0.96, -0.50, -0.54), (1.04, -0.50, -0.58), (1.16, -0.92, -0.54), (1.20, -0.62, -0.62), (1.30, -0.66, -0.63), (1.425, -0.80, -0.615)])
    g = foil(lead, trail, np.linspace(0.055, 0.012, 11), n)
    f5b.pair(f, "Fin_pectoral", g, wisp, "t40")
    f5b.pair(f, "Fin_pectoral", tube(lead, np.linspace(0.034, 0.010, 11), 5), cyan, "n")
    # sparks that come off it
    f.add("Spine1_3_fire", join(*[star((0.1 * math.sin(i * 2.0), yy, zz), q, (1, 0, 0), points=4, inner=0.35, thick=0.5) for i, (yy, zz, q) in enumerate(((-2.40, 0.62, 0.065), (-2.72, 1.18, 0.05), (-2.95, 0.70, 0.055), (-2.30, -0.10, 0.05)))]), cyan, "n")


# ------------------------------------------------------------------------------- Mythic: Bone Shark
def striped(lead, trail, th, nrm, cols=2, cs=(0, 0.10, 0.5, 1.0), edge=0.35):
    """a cloth fin cut across into strips: returns one geo per colour, strips taking turns"""
    out = [[] for _ in range(cols)]
    for i in range(len(lead) - 1):
        out[i % cols].append(foil(lead[i:i + 2], trail[i:i + 2], th, nrm, cs, edge))
    return [join(*g) for g in out]


def barnacle(p, n, r, h=0.9, k=7):
    """a little volcano: (shell, its dark mouth)"""
    a = np.arange(k) * TAU / k
    c = np.stack([np.cos(a), np.sin(a)], 1)
    ring_ = lambda q, z: [(x * q * r, y * q * r, z * r) for x, y in c]
    v = ring_(1.0, -0.25) + ring_(0.55, h) + ring_(0.34, h) + [(0, 0, h * 0.45 * r)]
    side = [t for e in (0, k) for i in range(k) for t in ((e + i, e + (i + 1) % k, e + k + (i + 1) % k), (e + i, e + k + (i + 1) % k, e + k + i))]
    cup = [(2 * k + i, 2 * k + (i + 1) % k, 3 * k) for i in range(k)]
    m = frame(p, n)
    return flat(v, side, out=np.array([(v[t[0]][0], v[t[0]][1], 0.6 * r) for t in side])).xf(m), flat(v, cup, out=V(0, 0, 1)).xf(m)


@fish("Bone Shark", "Mythic", cam=-52, tilt=11, eye=((-0.50, 0.92, 0.36), 1.15, -66, 4), flank=((-0.4, 0.0, 0.30), 2.5, -86, 6))
def bone_shark(f):
    bone, worn, dark = (240, 230, 206), (206, 188, 152), (44, 22, 34)
    red, black, wood, brass, rope = (214, 32, 44), (44, 36, 54), (122, 74, 44), (232, 164, 48), (206, 168, 104)
    ember, hot = (255, 34, 24), (255, 124, 10)
    path = [(0, 1.72, 0.10), (0, 1.20, 0.14), (0, 0.50, 0.12), (0, -0.40, 0.06), (0, -1.25, 0.10), (0, -2.00, 0.28)]
    b = Body(path, [(0, 0.20, 0.15, 0.10), (0.07, 0.38, 0.30, 0.19), (0.18, 0.55, 0.52, 0.38), (0.30, 0.62, 0.62, 0.54), (0.42, 0.62, 0.58, 0.62), (0.56, 0.50, 0.48, 0.52),
                    (0.70, 0.32, 0.33, 0.34), (0.85, 0.17, 0.20, 0.18), (1, 0.08, 0.10, 0.09)], square=0.92, nose=0.06)
    cuts = [0, 0.34, 0.46, 0.58, 0.70, 0.85, 1.0]
    b.names = ["Head"] + [f"Spine1_{k}" for k in range(5)]
    # ---- the skull
    shell(f, b, [0, 0.395], ["Head"], [bone], [""], nb=18, rings0=13)
    lip = lambda y: float(np.interp(y, [0.55, 0.78, 1.08, 1.38, 1.58], [-0.13, -0.05, 0.0, -0.02, -0.06]))
    J = Jaws(b, lip, 0.58, 34, n=13, short=0.95, narrow=0.95, chin=0.10)
    J.cut(f, ("Head",))
    p, o = b.pt(0.215, 28, 0.97), unit(V(0.90, 0.36, 0.20))
    r0, c2, r2 = 0.205, b.pt(0.312, 14, 0.98), 0.145
    E, E2 = frame(p, o), frame(c2, b.nrm(0.312, 14))
    hollow(f, "Head__", [(q * V(s_, 1, 1), r_) for q, r_ in ((p, r0), (c2, r2)) for s_ in (1, -1)])
    keep = f.parts.pop(next(k for k in f.parts if k.startswith("Head__")))
    f.add("Head", cut_geo(join(*keep), lambda x, y, z: 0.36 + 0.13 * abs(np.sin(np.arctan2(z, np.abs(x)) * 4.0 + 0.4)) - y + 1e-7)[1], bone)
    h = Fish("x")
    shell(h, b, [0.24, 0.350], ["i"], [dark], [""], grow=0.86, nb=14, rings0=3)
    f.add("Eye", cut_geo(join(*h.parts.popitem()[1]), lambda x, y, z: lip(0.9) + 0.02 - z)[1], dark)
    f.add("Eye", both(join(socket(E, r0 * 1.03, 1.0, 14), socket(E2, r2 * 1.03, 0.8, 11))), dark)
    a = np.linspace(0, TAU, 15)
    f.add("Head", both(join(tube(np.stack([np.cos(a) * r0 * 1.05, np.sin(a) * r0 * 1.05, a * 0], 1), 0.040, 5, cap=False).xf(E),
                            scowl(E, r0, 0.085))), bone)
    stare(f, p - o * 0.055, unit(o + V(0, 0.10, 0)), 0.140, (60, 6, 16), ember, hot, look=(0.04, 0.0), slit=0.36, iris=60)
    f.add("Eye", both(ell((0, 0, 0), (0.034, 0.080, 0.024), 9, 5).xf(frame(b.pt(0.045, 40), b.nrm(0.045, 40), (0.35, 1, 0)))), dark)
    r = random.Random(9)
    for q, w in fork(r, 0.115, 148, 190, 0.09, 0.024, 2, wild=40)  + fork(r, 0.10, 34, 20, 0.08, 0.02, 1):
        for t, g in lay(b, q, w, 0.006):
            f.add("Head_crack", g, dark)
    f.add("Head", J.jaw(0.25, power=3.0), bone)
    roof, throat = J.lining(0.10, 0.08, 0.60, 0.16)
    f.add("Mouth", roof, (84, 24, 38)), f.add("Mouth_throat", throat, ember, "n")
    f.add("Mouth_gum", J.gums(0.036, 4), worn)
    big = lambda s_: 0.13 + 0.14 * math.sin(math.pi * s_) ** 0.8
    f.add("Teeth", join(J.row(True, 15, big, 0.0, 0.20, skip=(10,), seed=2), J.row(True, 12, lambda s_: big(s_) * 0.60, 0.07, 0.0, seed=3), J.row(False, 13, lambda s_: big(s_) * 0.95, 0.0, 0.18, skip=(4, 9), seed=4)), (255, 250, 236))
    C = along(J.U, 121)[int(120 * (0.05 + 0.90 * 10.5 / 15))]
    f.add("Teeth_gold", tooth(C, (0, 0, -1), (0.75, 0.6, 0), 0.062, 0.27, 0.6), brass)
    # ---- the backbone and the ribs
    for k in range(1, 6):
        c0, c1 = max(cuts[k], 0.37), cuts[k + 1]
        n = 2 if k < 4 else 3
        g = []
        for i in range(n):
            t = c0 + (c1 - c0) * (i + 0.5) / n
            w = float(np.mean(b.get(b.prof, t)))
            c, d, up = b.pt(t, 90, 0.62), b.back(t), b.up(t)
            q = 0.050 + 0.130 * w
            g += [tube(np.array([c - d * q * 0.98, c - d * q * 0.45, c + d * q * 0.45, c + d * q * 0.98]), [q * 0.98, q * 0.66, q * 0.66, q * 0.98], 6),
                  stick(np.array([c + up * q * 0.5, c + up * (q + 0.20 * w) + d * 0.08 * w, c + up * (q + 0.42 * w) + d * 0.34 * w]), [q * 0.42, q * 0.32, 0.006], 4)]
        f.add(b.names[k], join(*g), bone)
        if k <= 4:
            m = (0, 2, 2, 2, 2)[k]
            for i in range(m):
                t = (0.352, 0.512)[i] if k == 1 else (0.548, 0.584)[i] if k == 2 else c0 + (c1 - c0) * (i + 0.45) / m
                j = 2 * (k - 1) + i
                f.add(b.names[k], both(rib(b, t, 1, 14, 164 - max(0, j - 3) * 16, 0.068 - 0.0045 * j, 0.98, 0.045, 7, 5, 0.62)), bone)
    f.add("Spine1_0", tube(np.array([b.pt(t, -90, 0.93) for t in (0.375, 0.43, 0.49)]), [0.05, 0.075, 0.05], 6, side=(1, 0, 0), flatten=1), bone)
    f.add("Spine1_1", tube(np.array([b.pt(t, -90, 0.93) for t in (0.48, 0.54, 0.60)]), [0.05, 0.065, 0.02], 6), bone)
    # ---- the hat of the last captain who hunted it
    H_ = T(0, 1.02, 0.665) @ R("x", -15) @ R("y", 7) @ S(1.08)
    a = np.linspace(0, TAU, 25)
    co = np.cos(3 * a)  # +1 at the three corners (one points ahead), -1 where the brim is turned up
    rad_ = 0.50 + 0.15 * co - 0.05 * np.maximum(0, -co)
    rad_[[8, 13]] -= (0.09, 0.07)  # shot through
    rim = np.stack([np.sin(a) * rad_ * 1.0, np.cos(a) * rad_ * 1.06, 0.155 - 0.165 * co], 1)
    rim[-1] = rim[0]
    ring = lambda r_, z_: np.stack([np.sin(a) * r_, np.cos(a) * r_ * 1.06, a * 0 + z_], 1)
    for rows, out_ in (((ring(0.29, 0.02), ring(0.40, 0.02) * 0.55 + rim * 0.45 - V(0, 0, 0.02), rim), -1), ((ring(0.30, 0.0), ring(0.41, -0.02) * 0.55 + rim * 0.45 - V(0, 0, 0.05), rim - V(0, 0, 0.022)), 1)):
        v = np.concatenate(rows)
        fs = grid_faces(3, 25, False)
        n = smooth(v, fs)
        c = np.stack([np.sin(a), np.cos(a), a * 0 - 0.6], 1)
        n = n if np.sum(n * np.tile(c, (3, 1))) * out_ > 0 else -n
        f.add("Head_hat", Geo(v, n, fs).xf(H_), (46, 38, 60))
    f.add("Head_hat", lathe([(0.315, -0.06), (0.300, 0.10), (0.285, 0.24), (0.235, 0.33), (0.13, 0.365), (0.0, 0.37)], 14).xf(H_), (46, 38, 60))
    f.add("Head_band", lathe([(0.318, 0.02), (0.328, 0.03), (0.318, 0.115), (0.300, 0.12)], 14).xf(H_), red)
    f.add("Head_trim", tube(rim, 0.026, 5, cap=False).xf(H_), brass)
    # a feather, a bit the worse for wear
    q = curve([(0.27, 0.02, 0.08), (0.35, -0.14, 0.42), (0.33, -0.46, 0.68), (0.27, -0.88, 0.66)], 9)
    d = np.gradient(q, axis=0)
    fe = [stick(q, [0.026, 0.026, 0.024, 0.022, 0.020, 0.017, 0.014, 0.010, 0.005], 4)]
    for sg, wd in ((1, (0.02, 0.10, 0.17, 0.20, 0.20, 0.17, 0.12, 0.02)), (-1, (0.02, 0.07, 0.11, 0.13, 0.13, 0.11, 0.08, 0.02))):
        u = [unit(np.cross(V(1, 0, 0), x)) * sg for x in d]
        fe.append(fb.fin([(q[i + 1], q[i + 1] + u[i + 1] * w + unit(d[i + 1]) * (0.10 + w * 0.5)) for i, w in enumerate(wd)], V(1, 0, 0), th=0.022, notch=0.70, vs=1))
    f.add("Head_band", join(*fe).xf(H_), red)
    # ---- the light in its chest: the lantern of the ship it swallowed
    L = T(0, 0.045, -0.08) @ S(1.34)
    k = 4
    A = np.arange(k) * TAU / k + TAU / 8
    cage = [lathe([(0.0, 0.18), (0.22, 0.20), (0.20, 0.25), (0.07, 0.32), (0.05, 0.38), (0.0, 0.40)], 10), lathe([(0.0, -0.33), (0.12, -0.31), (0.22, -0.26), (0.21, -0.20), (0.0, -0.18)], 10)]
    cage += [stick([(math.cos(x) * 0.195, math.sin(x) * 0.195, -0.20), (math.cos(x) * 0.225, math.sin(x) * 0.225, 0.0), (math.cos(x) * 0.195, math.sin(x) * 0.195, 0.20)], 0.020, 4) for x in A]
    cage += [torus(0.055, 0.016, T(0, 0, 0.44) @ R("y", 90), 10, 4)]
    f.add("Spine1_0_lamp", join(*cage).xf(L), brass)
    f.add("Spine1_0_glow", ell((0, 0, 0), (0.185, 0.185, 0.190), 12, 7).xf(L), (255, 96, 30), "t80")
    f.add("Spine1_0_flame", flame([(0, 0, -0.17), (0.0, 0.02, 0.0), (0.0, -0.04, 0.17)], 0.100, 7, 9).xf(L), (255, 116, 10), "n")
    # ---- a mast in its back, and what the storm left of the sail
    mast = curve([(0, 0.30, 0.42), (0, 0.10, 1.02), (0, -0.16, 1.62)], 5)
    f.add("Spine1_0_mast", tube(mast, [0.070, 0.062, 0.056, 0.050, 0.042], 7), wood)
    y0, y1 = V(0, 0.42, 0.92), V(0, -0.72, 2.14)
    f.add("Spine1_0_mast", tube(np.array([y0, (y0 + y1) / 2 + V(0, 0.03, 0.03), y1]), [0.034, 0.050, 0.030], 6), wood)
    n = 7
    lead = [y0 + (y1 - y0) * x + V(0, -0.02, -0.02) for x in np.linspace(0.06, 0.96, n)]
    trail = np.array([(0, 0.20, 0.74), (0, -0.34, 0.80), (0, -0.62, 0.92), (0, -0.60, 1.18), (0, -0.92, 1.34), (0, -0.80, 1.66), (0, -0.86, 1.92)])
    # every strip ends in its own ragged edge
    r = random.Random(5)
    for i in range(n - 1):
        m = 4
        x = np.linspace(0, 1, m)
        a_ = np.array([lead[i] + (lead[i + 1] - lead[i]) * q for q in x])
        e = np.array([trail[i] + (trail[i + 1] - trail[i]) * q for q in x])
        e = e + (e - a_) * np.array([0.0, r.uniform(-0.22, -0.08), r.uniform(0.02, 0.14), 0.0])[:, None]
        f.add("Spine1_0_sail" if i % 2 == 0 else "Spine1_0_sail2", foil(a_, e, 0.020, (1, 0, 0), (0, 0.08, 0.5, 1), 0.4), red if i % 2 == 0 else black)
    c = mast[2] + V(0, 0.03, 0.10)
    f.add("Spine1_0_rope", join(*[hoop(0.082, 0.026, T(*(c + V(0, -0.022 * q, 0.045 * q))) @ R("x", 20 + 14 * (q % 2)), 10, 4) for q in range(-1, 2)],
                                stick(curve([y0 + V(0.03, -0.05, 0.02), (0.05, 0.46, 0.76), (0.02, 0.40, 0.62), (0.06, 0.44, 0.52)], 6), 0.020, 4), ell((0.06, 0.44, 0.50), 0.040, 6, 5)), rope)
    # ---- fins: bones with rags of the same sail
    n_ = unit(V(0.50, 0.05, 0.85))
    lead = curve([(0.44, 0.36, -0.26), (0.84, 0.20, -0.48), (1.18, -0.16, -0.68), (1.36, -0.62, -0.78)], 7)
    trail = np.array([(0.42, -0.14, -0.28), (0.60, -0.44, -0.40), (0.74, -0.32, -0.48), (0.92, -0.62, -0.58), (1.02, -0.50, -0.63), (1.20, -0.82, -0.72), (1.36, -0.72, -0.78)])
    A_, B_ = striped(lead, trail, 0.020, n_)
    f5b.pair(f, "Fin_pectoral", A_, red), f5b.pair(f, "Fin_pectoral", B_, black)
    f5b.anchor(f, "Fin_pectoral", black, lead[0])
    spar = join(tube(lead, np.linspace(0.060, 0.018, 7), 6), *[tube(np.array([lead[0], lead[0] + (trail[i] - lead[0]) * 0.55 + V(0, 0, 0.03), trail[i] + (trail[i] - lead[0]) * 0.03]), [0.042, 0.030, 0.012], 5) for i in (1, 3, 5)])
    f5b.pair(f, "Fin_pectoral", spar, bone)
    last = b.names[-1]
    e = b.c(1.0)
    up_ = curve([e + V(0, 0.20, 0.02), e + V(0, -0.14, 0.42), e + V(0, -0.50, 0.94), e + V(0, -0.96, 1.30)], 7)
    dn_ = curve([e + V(0, 0.16, -0.02), e + V(0, -0.10, -0.34), e + V(0, -0.40, -0.70), e + V(0, -0.74, -0.92)], 6)
    f.add(last, join(tube(up_, np.linspace(0.070, 0.014, 7), 6), tube(dn_, np.linspace(0.062, 0.014, 6), 6), tube(np.array([e + V(0, 0.1, 0), e + V(0, -0.34, 0.16), e + V(0, -0.62, 0.42)]), [0.06, 0.036, 0.012], 5)), bone)
    tr = e + np.array([(0, -0.20, 0.10), (0, -0.52, 0.30), (0, -0.50, 0.52), (0, -0.84, 0.70), (0, -0.74, 0.92), (0, -1.02, 1.08), (0, -0.98, 1.29)])
    A_, B_ = striped(up_, tr, 0.018, (1, 0, 0))
    f.add(last + "_sail", A_, red), f.add(last + "_sail", B_, black)
    tr = e + np.array([(0, -0.18, 0.06), (0, -0.44, -0.10), (0, -0.40, -0.30), (0, -0.70, -0.46), (0, -0.60, -0.66), (0, -0.76, -0.91)])
    A_, B_ = striped(dn_, tr, 0.018, (1, 0, 0))
    f.add(last + "_sail", A_, red), f.add(last + "_sail", B_, black)
    # ---- the sea has moved in: barnacles and a starfish
    for t, d, q in ((0.262, 196, 0.040), (0.282, 188, 0.055), (0.325, 122, 0.056), (0.345, 134, 0.042)):
        g, m = barnacle(b.pt(t, d), b.nrm(t, d), q)
        f.add("Head_barnacle", g, (150, 176, 178)), f.add("Eye", m, dark)
    f.add("Head_star", star(b.pt(0.335, 156, 1.02), 0.120, b.nrm(0.335, 156), points=5, thick=0.38, inner=0.46), (255, 110, 60))


# ------------------------------------------------------------------------------- Mythic: Abyssal Dragonfish
@fish("Abyssal Dragonfish", "Mythic", cam=-52, tilt=13, eye=((-0.55, 1.14, 0.72), 1.42, -64, 4), flank=((-0.3, -0.35, 0.10), 2.4, -86, 6))
def dragonfish(f):
    ink, violet, plum, blush = (50, 24, 100), (88, 40, 152), (122, 46, 160), (255, 196, 232)
    pink, hot, pale, maw = (255, 26, 116), (255, 120, 190), (255, 224, 240), (120, 16, 74)
    b = Body([(0, 1.62, 0.34), (0, 1.16, 0.40), (0, 0.62, 0.30), (0, 0.02, -0.02), (0, -0.62, -0.20), (0, -1.24, 0.00), (0, -1.80, 0.36), (0, -2.36, 0.46), (0, -2.86, 0.24)],
             [(0, 0.18, 0.13, 0.10), (0.035, 0.29, 0.19, 0.15), (0.07, 0.34, 0.22, 0.20), (0.115, 0.44, 0.42, 0.32), (0.19, 0.42, 0.44, 0.40), (0.30, 0.31, 0.37, 0.35), (0.50, 0.25, 0.31, 0.28), (0.72, 0.18, 0.22, 0.20), (0.90, 0.09, 0.12, 0.10), (1, 0.03, 0.05, 0.04)], square=0.95, nose=0.04)
    cuts = [0, 0.235, 0.355, 0.475, 0.595, 0.705, 0.81, 0.905, 1.0]
    skin = lambda k: mix(ink, violet, k / 8)
    body(f, b, cuts, skin, None, first="Head", rings=3, nb=15, nl=7, poke=0.0, rings0=15)
    lip = lambda y: float(np.interp(y, [0.70, 0.90, 1.15, 1.40, 1.56], [0.12, 0.20, 0.27, 0.27, 0.24]))
    J = Jaws(b, lip, 0.74, 40, n=13, short=1.10, narrow=0.98, chin=0.05)
    J.cut(f, ("Head",))
    f.add("Head", J.jaw(0.20, back=0.30, power=3.0), skin(0))
    roof, throat = J.lining(0.16, 0.08, 0.60, 0.13)
    f.add("Mouth", roof, maw), f.add("Mouth_throat", throat, pink, "n")
    f.add("Mouth_gum", J.gums(0.034, 4), plum)
    # needles: a few very long ones among short ones, the longest in the lower jaw
    lens = (0.16, 0.30, 0.14, 0.40, 0.17, 0.22, 0.15, 0.22, 0.17, 0.40, 0.14, 0.30, 0.16)
    up_ = lambda s_: lens[min(12, int(s_ * 13))]
    low_ = lambda s_: (0.20, 0.13, 0.42, 0.16, 0.52, 0.17, 0.17, 0.52, 0.16, 0.42, 0.13, 0.20)[min(11, int(s_ * 12))]
    f.add("Teeth", join(J.row(True, 13, up_, 0.0, 0.16, seed=2, w=0.15, th=0.8, ends=(0.03, 0.97)), J.row(False, 12, low_, 0.0, 0.26, seed=3, w=0.125, th=0.8, ends=(0.03, 0.97))), pale)
    p, o = b.pt(0.118, 28, 0.90), unit(V(0.90, 0.40, 0.16))
    stare(f, p, o, 0.178, (30, 4, 40), pink, (255, 96, 172), lid=0.36, low=0.0, tilt=18, lid_rgb=violet, look=(0.10, -0.02), slit=0.30, iris=62)
    # a lamp under each eye, as the real ones have
    for t, g in lay(b, [(0.105 + 0.075 * x, 1 + 5 * math.sin(x * 3.1)) for x in np.linspace(0, 1, 6)], 0.030 * np.array([0.3, 0.9, 1.0, 1.0, 0.8, 0.3]), 0.02):
        f.add("Head_light", both(g), pink, "n")
    # nostrils that smoulder, and war paint down the snout
    f.add("Head", both(torus(0.038, 0.020, frame(b.pt(0.030, 44, 1.0), b.nrm(0.030, 44)), 9, 3)), violet)
    f.add("Head_light", both(speck(b.pt(0.030, 44, 1.0), b.nrm(0.030, 44), 0.034, 7, 0.3)), pink, "n")
    for t, g in lay(b, [(0.040 + 0.045 * x, 52 + 26 * math.sin(x * 2.6)) for x in np.linspace(0, 1, 6)], 0.018 * np.array([0.2, 0.8, 1, 1, 0.8, 0.2])) + lay(b, [(0.050 + 0.030 * x, 24 + 14 * x) for x in np.linspace(0, 1, 5)], 0.015 * np.array([0.2, 0.9, 1, 0.9, 0.2])):
        f.add("Head_light", both(g), pink, "n")
    # ---- dragon: horns, a frill of spines behind the cheek, a crest down the whole back
    h0 = b.pt(0.160, 56, 0.90)
    f.add("Horns", both(join(horn([h0, h0 + V(0.12, -0.02, 0.22), h0 + V(0.25, -0.26, 0.46), h0 + V(0.22, -0.72, 0.62), h0 + V(0.10, -1.08, 0.86)], 0.118, 11, 6, 0.07),
                             horn([b.pt(0.185, 30, 0.90), b.pt(0.205, 30, 1.35), b.pt(0.250, 34, 1.72)], 0.060, 6, 6), horn([b.pt(0.105, 58, 0.92), b.pt(0.112, 58, 1.18), b.pt(0.135, 60, 1.34)], 0.050, 5, 6))), blush)
    f.add("Head_brow", both(brow(b, [(0.060, 30), (0.090, 46), (0.130, 55), (0.185, 50)], 0.085, 1.0)), violet)
    c = b.pt(0.205, -4, 0.92)
    i_, o_ = fan(c, V(0.55, -0.80, 0.0), V(0.10, 0.05, 1.0), (-58, -34, -10, 14, 38), (0.42, 0.60, 0.68, 0.62, 0.46), width=0.34, notch=0.62, th=0.026, vs=3, split=0.62)
    f.add("Head_fin", both(i_), plum), f.add("Head_light", both(o_), pink, "n")
    h_ = lambda t: float(np.interp(t, [0.17, 0.24, 0.36, 0.60, 0.88, 1.0], [0.30, 0.56, 0.62, 0.44, 0.26, 0.10]))
    ridge(f, b, cuts, h_, lambda k: plum, per=4, lean=0.75, notch=0.55, t0=0.165, t1=0.90, tips=pink, tips_to=1, sink=0.90, vs=2, th=0.024)
    for nm in [q for q in f.parts if "_tip__" in q]:
        f.parts.setdefault(nm.replace("_tip__", "_light__"), []).extend(f.parts.pop(nm))
    # ---- rows of lights: a string of big ones, small ones between and below
    N = 21
    for i in range(N):
        t = 0.245 + (0.965 - 0.245) * i / (N - 1)
        w = float(np.mean(b.get(b.prof, t)))
        nm = b.names[b.seg(cuts, t)]
        f.add(f"{nm}_light", both(dome((0, 0, 1), 0.020 + 0.150 * w, 70, 8, 2).xf(frame(b.pt(t, -14, 1.0), b.nrm(t, -14)) @ S(1, 1, 0.45))), pink, "n")
        t2 = t + 0.018
        if t2 < 0.95:
            f.add(f"{nm}_light", both(join(speck(b.pt(t2, -44, 1.005), b.nrm(t2, -44), 0.012 + 0.085 * w, 6, 0.4), speck(b.pt(t2, 22, 1.005), b.nrm(t2, 22), 0.008 + 0.055 * w, 5, 0.4))), pink, "n")
    # ---- the lure: a long whip from the brow, a lantern at its end, and three barbels from the chin
    r_ = curve([b.pt(0.095, 90, 0.9), b.pt(0.095, 90, 1.0) + V(0, 0.02, 0.50), (0, 1.66, 1.42), (0, 2.12, 1.22), (0, 2.24, 0.92)], 14)
    f.add("Lure_stalk", tube(r_, np.linspace(0.050, 0.020, 14), 5), violet)
    e = r_[-1]
    f.add("Lure_bulb", ell(e + V(0, 0.01, -0.13), (0.125, 0.125, 0.150), 11, 7), (255, 40, 126), "n")
    f.add("Lure_halo", ell(e + V(0, 0.01, -0.13), (0.205, 0.205, 0.225), 14, 8), (255, 120, 190), "t65")
    f.add("Lure_stalk", join(*[flame([e + V(0, 0, -0.02), e + V(math.cos(x) * 0.14, math.sin(x) * 0.14, 0.03), e + V(math.cos(x) * 0.27, math.sin(x) * 0.27, -0.10), e + V(math.cos(x) * 0.24, math.sin(x) * 0.24, -0.36)], 0.034, 5, 5) for x in np.arange(4) * TAU / 4 + 0.3]), violet)
    ch = lambda x, y: (J.M @ V(x, y, -0.09, 1))[:3]
    for q, (x, y, ln) in enumerate(((0.0, 0.64, 1.0), (0.17, 0.50, 0.75), (-0.17, 0.50, 0.75))):
        a_ = ch(x, y)
        w_ = curve([a_, a_ + V(x * 0.9, 0.05, -0.26 * ln), a_ + V(x * 1.5, -0.20, -0.52 * ln), a_ + V(x * 1.9, -0.62 * ln, -0.60 * ln)], 9)
        f.add("Lure_stalk", stick(w_, np.linspace(0.026, 0.012, 9), 4), violet)
        f.add("Lure_bulb", ell(w_[-1], (0.055, 0.075, 0.055), 8, 6), (255, 40, 126), "n")
    # ---- fins
    n_ = unit(V(0.55, 0.05, 0.80))
    i_, o_ = fan(b.pt(0.285, -30, 0.85), V(0.66, -0.55, -0.42), V(-0.35, -0.82, 0.30), (-30, -8, 14, 38, 62), (0.74, 0.86, 0.80, 0.62, 0.44), width=0.18, notch=0.55, th=0.026, vs=3, split=0.66)
    f5b.pair(f, "Fin_side", i_, plum), f5b.pair(f, "Fin_side", o_, pink, "n")
    f5b.anchor(f, "Fin_side", pink, b.pt(0.285, -30, 0.70), "n")
    e, d_ = b.c(0.985), b.back(0.985)
    i_, o_ = fan(e, unit(V(0, -0.9, 0.05)), V(0, 0.05, 1), (-62, -38, -14, 10, 34, 58), (0.56, 0.78, 0.60, 0.66, 0.90, 0.66), width=0.10, notch=0.50, th=0.026, vs=3, split=0.60)
    f.add(b.names[-1] + "_fin", i_, plum), f.add(b.names[-1] + "_light", o_, pink, "n")
    # ---- a head worthy of a dragon: everything in front of the neck swells to 1.3 times its size
    c = b.c(0.235)
    for nm in f.parts:
        if not nm.startswith(("Spine", "Fin")):
            whole = not nm.startswith("Head")
            for g in f.parts[nm]:
                x = np.clip((g.v[:, 1:2] - c[1]) / 0.28, 0, 1)
                g.v = c + (g.v - c) * (1 + 0.30 * (1 if whole else x * x * (3 - 2 * x)))


# ------------------------------------------------------------------------------- Mythic: Thunder Ray
def zap(p, q, w, nrm, th):
    """the bolt everybody draws, from p to its point q; w = its width as a share of the length"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = q - p
    s_ = unit(np.cross(nrm, d)) * np.linalg.norm(d)
    n = unit(np.cross(d, s_))
    o = [p + d * a + s_ * b_ * w for a, b_ in ((0, 0.0), (0.56, 0.62), (0.47, 0.13), (1.0, 0.0), (0.44, -0.62), (0.53, -0.13))]
    c = [(o[0] + o[2] + o[5]) / 3, (o[3] + o[2] + o[5]) / 3]
    v, fs, out = list(o) + [x + n * th * e for e in (1, -1) for x in c], [], []
    for e, k in ((1, 6), (-1, 8)):
        for a, b_, m in ((0, 1, k), (1, 2, k), (5, 0, k), (2, 3, k + 1), (3, 4, k + 1), (4, 5, k + 1), (2, 5, k), (2, 5, k + 1)):
            fs.append((a, b_, m)), out.append(n * e)
    return flat(v, fs, out=np.array(out))


class Storm:
    """A wing made of three banks of cloud lying on each other like shingles, the darkest and thickest in front.
    The back edge of every bank is cut into round lobes; the creases between them run a little way into the bank."""
    TIP = 2.34
    LEAD = ([0.12, 0.60, 1.20, 1.75, TIP], [0.52, 0.62, 0.54, 0.26, -0.16])
    #        back edge without its lobes, height, how far it rolls down, where the lobes meet
    BANK = [(([0.12, 0.70, 1.30, 1.85, TIP], [0.00, 0.10, 0.12, -0.02, -0.17]), 0.275, 0.17, (0.12, 0.50, 0.90, 1.26, 1.58, 1.86, 2.10, TIP)),
            (([0.12, 0.70, 1.30, 1.85, TIP], [-0.42, -0.36, -0.28, -0.22, -0.20]), 0.165, 0.15, (0.12, 0.34, 0.74, 1.08, 1.45, 1.74, 1.99, 2.19, TIP)),
            (([0.12, 0.70, 1.30, 1.85, TIP], [-0.98, -0.90, -0.70, -0.44, -0.23]), 0.085, 0.13, (0.12, 0.50, 0.92, 1.30, 1.62, 1.89, 2.12, TIP))]
    NOSE = BANK[0][3]

    @staticmethod
    def lobe(x, cusp):
        i = min(max(int(np.searchsorted(cusp, x, "right")) - 1, 0), len(cusp) - 2)
        w = cusp[i + 1] - cusp[i]
        return math.sqrt(max(0.0, 1 - (2 * (x - cusp[i]) / w - 1) ** 2)), w

    def lift(self, x):
        return 0.15 * max(0.0, x - 0.4) ** 1.6

    def thin(self, x):
        return (1 - 0.50 * x / self.TIP) * math.sqrt(max(0.0, 1 - max(0.0, (x - 1.95) / (self.TIP - 1.95)) ** 2))

    def lead(self, x):
        q, w = self.lobe(x, self.NOSE)
        return float(np.interp(x, *self.LEAD)) + 0.30 * w * q

    def trail(self, k, x):
        q, w = self.lobe(x, self.BANK[k][3])
        return float(np.interp(x, *self.BANK[k][0])) - 0.42 * w * q

    def z(self, k, x, y):
        """height of bank k"""
        _, h, r, cusp = self.BANK[k]
        low = self.BANK[k + 1][1] - 0.02 if k < 2 else 0.0
        d = max(0.0, y - self.trail(k, x))
        q, _ = self.lobe(x, cusp)
        up = math.sqrt(1 - (1 - min(1.0, d / r)) ** 2)
        up *= 1 - 0.42 * (1 - q) * math.exp(-d / 0.20)  # the crease between two lobes
        v = low + (h * (1 + (0.16 * q if k == 0 else 0.10 * q)) - low) * up
        e = max(0.0, self.lead(x) - y)
        if e < 0.24:
            q2, _ = self.lobe(x, self.NOSE)
            v *= math.sqrt(1 - (1 - e / 0.24) ** 2) * (1 - 0.30 * (1 - q2) * math.exp(-e / 0.12))
        return self.lift(x) + v * self.thin(x)

    def top(self, x, y):
        if not 0.12 <= x <= self.TIP or y > self.lead(x) or y < self.trail(2, x):
            return -9.0
        return max(self.z(k, x, y) for k in range(3) if y >= self.trail(k, x))

    def xs(self, cusp, x0, x1, n=5):
        """samples along the span, close together where the lobes meet"""
        s = {round(x0, 4), round(x1, 4)}
        for a, b_ in zip(cusp, cusp[1:]):
            s |= {round(a + (b_ - a) * (1 - math.cos(math.pi * i / n)) / 2, 4) for i in range(n + 1)}
        s = sorted(x for x in s if x0 - 1e-6 <= x <= x1 + 1e-6)
        return [x for i, x in enumerate(s) if i == 0 or x - s[i - 1] > 0.012 or x == round(x1, 4)]

    def sheet(self, k, x0, x1, sink=0.0):
        """bank k between two places on the span, k = 3: the underside"""
        rows = []
        cusp = self.BANK[min(k, 2)][3]
        for x in self.xs(cusp, x0, x1) if k < 3 else sorted(set(self.xs(cusp, x0, x1)) | set(self.xs(self.NOSE, x0, x1))):
            if k == 3:
                a, e = self.trail(2, x), self.lead(x)
                c = (0, 0.22, 0.72, 1)
                rows.append([(x, a + (e - a) * q, self.lift(x) - 0.13 * self.thin(x) * math.sqrt(max(0, 1 - (2 * q - 1) ** 2)) + sink) for q in c])
                continue
            a = self.trail(k, x)
            r = self.BANK[k][2]
            e = self.lead(x) if k == 0 else min(self.lead(x), self.trail(k - 1, x) + 0.12)
            if k == 0:
                w = e - a
                ys = [a, a + min(0.02, w * 0.1), a + min(0.07, w * 0.25), a + min(r, w * 0.42), a + w * 0.62, e - min(0.08, w * 0.24), e]
            else:
                w = max(e - a, 1e-3)
                ys = [a, a + min(0.02, w * 0.12), a + min(0.07, w * 0.38), a + min(r, w * 0.75), e]
            rows.append([(x, y, self.z(k, x, y) - sink) for y in ys])
        G = np.array(rows)
        v = G.reshape(-1, 3)
        fs = grid_faces(len(rows), G.shape[1], False)
        n = smooth(v, fs)
        return Geo(v, n if (n[:, 2].sum() > 0) == (k < 3) else -n, fs)


@fish("Thunder Ray", "Mythic", view="top", cam=-42, tilt=36, eye=((-0.40, 0.80, 0.24), 1.20, -40, 14), flank=((-1.05, -0.05, 0.1), 2.3, -62, 50))
def thunder(f):
    navy, storm, silver, under = (36, 54, 134), (60, 92, 194), (168, 196, 250), (150, 180, 240)
    yellow, blue, bone, maw = (255, 176, 0), (16, 150, 255), (244, 238, 214), (20, 16, 56)
    # ---- the wings
    W, cut = Storm(), (0.12, 0.90, 1.45, Storm.TIP)
    seg_ = lambda x: 0 if x < 0.90 else 1 if x < 1.45 else 2

    def wing(k, tag, g, rgb, mat=""):
        f.add(f"Wing1_{k}{tag}", g, rgb, mat), f.add(f"Wing2_{k}{tag}", g.mirror(), rgb, mat)
    for s_ in range(3):
        for k, (tag, col) in enumerate((("_front", navy), ("", storm), ("_edge", silver), ("_edge", silver))):  # pale underneath, as rays are
            wing(s_, tag, W.sheet(k, cut[s_], cut[s_ + 1]), col)
            if s_:  # reaches into the piece before it, so a wing beat opens no gap
                wing(s_, tag, W.sheet(k, cut[s_] - 0.10, cut[s_], 0.012), col)
    top = W.top

    def vein(pts, w0, w1, rgb, tag, up=0.026, top=top, piece=None):
        """a bolt that climbs over the clouds"""
        P = along(pts, max(3, int(sum(math.dist(p, q) for p, q in zip(pts, pts[1:])) / 0.075)))
        P = np.concatenate([P, np.array(pts, float)])  # keep the corners sharp
        s_ = [np.argmin([abs(np.linalg.norm(p - np.array(a)) + np.linalg.norm(p - np.array(b_)) - math.dist(a, b_)) for a, b_ in zip(pts, pts[1:])]) for p in P]
        cum = np.concatenate([[0], np.cumsum([math.dist(a, b_) for a, b_ in zip(pts, pts[1:])])])
        q = np.array([cum[i] + np.linalg.norm(p - np.array(pts[i])) for i, p in zip(s_, P)])
        o_ = np.argsort(q)
        keep = [o_[0]]
        for b_ in o_[1:]:
            if q[b_] - q[keep[-1]] > 0.022:
                keep.append(b_)
        P, q = P[keep], q[keep] / cum[-1]
        d = np.gradient(P, axis=0)
        s2 = np.stack([-d[:, 1], d[:, 0]], 1)
        s2 /= np.maximum(np.linalg.norm(s2, axis=1, keepdims=True), 1e-9)
        w = w0 + (w1 - w0) * q
        Z = np.array([[top(*(p + s2[i] * w[i])), top(*p), top(*(p - s2[i] * w[i]))] for i, p in enumerate(P)])
        ok = Z[:, 1] > -1
        mid = np.interp(q, q[ok], Z[ok, 1])
        Z = np.where(Z > -1, Z, mid[:, None])
        zz = Z.max(1)  # level across, and it climbs a step before it gets there
        zz = np.max([zz, np.append(zz[1:], zz[-1]) - 0.055, np.append(zz[0], zz[:-1]) - 0.055], 0)
        rows = [np.array([(*(P[i] + s2[i] * w[i]), zz[i] - 0.045), (*P[i], zz[i] + up), (*(P[i] - s2[i] * w[i]), zz[i] - 0.045)]) for i in range(len(P))]
        for i in range(len(P) - 1):
            v = np.concatenate([rows[i], rows[i + 1]])
            g = flat(v, [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4)], out=np.repeat(V(0, 0, 1)[None], 4, 0))
            if piece:
                f.add(piece, g, rgb, "n")
            else:
                wing(seg_((P[i][0] + P[i + 1][0]) / 2), f"_{tag}", g, rgb, "n")
    # one great bolt from the shoulder to the tip; its branches shoot out through the notches of the back edge
    vein([(0.32, 0.12), (0.68, 0.36), (0.74, 0.02), (1.14, 0.28), (1.20, -0.04), (1.60, 0.12), (1.66, -0.12), (2.16, -0.13)], 0.088, 0.016, yellow, "vein")
    for a, w in (([(0.74, 0.02), (0.58, -0.30), (0.80, -0.48), (0.71, -0.94)], 0.058), ([(1.20, -0.04), (1.12, -0.32), (1.32, -0.46), (1.24, -0.82)], 0.050), ([(1.66, -0.12), (1.58, -0.28), (1.74, -0.38), (1.68, -0.60)], 0.040)):
        vein(a, w, w * 0.62, yellow, "vein")
    vein([(0.68, 0.36), (0.88, 0.44), (0.92, 0.34), (1.06, 0.46)], 0.034, 0.008, yellow, "vein")
    for x, y, dx, dy, w in ((0.70, -0.88, 0.05, -0.64, 0.46), (1.22, -0.76, 0.12, -0.56, 0.46), (1.66, -0.54, 0.16, -0.44, 0.46)):
        z = W.lift(x) + 0.02
        wing(seg_(x), "_vein", zap((x, y, z), (x + dx, y + dy, z + 0.02), w, (0, 0, 1), 0.045), yellow, "n")
    # ---- the body
    st = [(-1.02, 0.04, 0.05, 0.05, 0.07), (-0.70, 0.05, 0.20, 0.12, 0.21), (-0.25, 0.06, 0.34, 0.20, 0.38), (0.25, 0.07, 0.42, 0.24, 0.47), (0.62, 0.07, 0.40, 0.24, 0.48), (0.90, 0.05, 0.28, 0.22, 0.42), (1.05, 0.03, 0.15, 0.15, 0.30), (1.10, 0.02, 0.05, 0.05, 0.14)]
    tp, low = loft(st, 15, 20, 0.95, low=(196, 344))
    st = np.array(st)

    def crown(x, y):
        c, u, w = (float(np.interp(y, st[:, 0], st[:, q])) for q in (1, 2, 4))
        return c + u * math.sqrt(max(0.0, 1 - (x / w) ** 2)) + 0.012

    def face(x, z, out=0.0):
        """the point of the front of the head straight ahead of (x, z)"""
        for y in np.linspace(1.10, 0.2, 181):
            c, u, d, w = (float(np.interp(y, st[:, 0], st[:, q])) for q in (1, 2, 3, 4))
            if (abs(x) / w) ** 2 + (abs(z - c) / (u if z > c else d)) ** 2 <= 1:
                return V(x, y + out, z)
        return V(x, 0.2, z)
    f.add("Head", tp, storm), f.add("Head_belly", low, under)
    # a thunderhead piled on its back, silver where the light catches it
    pf = [((0, -0.10, 0.50), 0.31), ((0.29, -0.06, 0.36), 0.22), ((-0.29, -0.06, 0.36), 0.22), ((0.13, -0.46, 0.44), 0.25), ((-0.17, -0.42, 0.40), 0.22), ((0.28, -0.38, 0.28), 0.17), ((-0.32, -0.36, 0.25), 0.16), ((0, -0.78, 0.26), 0.18)]
    f.add("Head_cloud", puffs(pf), silver)
    # great ringed horns, and the spark that jumps between them
    hp = [(0.22, 0.42, 0.36), (0.50, 0.30, 0.64), (0.70, 0.36, 0.98), (0.60, 0.56, 1.30), (0.34, 0.70, 1.50)]
    f.add("Horns", both(horn(hp, 0.155, 13, 7, 0.05)), bone)
    hc = curve(hp, 40)
    f.add("Horns_ring", both(join(*[hoop(0.155 * (1 - x) ** 0.8 + 0.010, 0.030, frame(hc[int(x * 39)], hc[int(x * 39) + 1] - hc[int(x * 39)]), 10) for x in (0.12, 0.25, 0.38)])), yellow, "n")
    e = np.array(hp[-1])
    arc = [(0.32, 0.70, 1.51), (0.20, 0.70, 1.70), (0.13, 0.74, 1.47), (0.0, 0.72, 1.76), (-0.08, 0.74, 1.48), (-0.21, 0.70, 1.70), (-0.32, 0.70, 1.51)]
    f.add("Horns_arc", join(stick(arc, [0.018, 0.038, 0.040, 0.046, 0.040, 0.038, 0.018], 5), *[star(e * V(s_, 1, 1), 0.13, (0, 0.6, 0.8), points=6, thick=0.5, inner=0.4) for s_ in (1, -1)]), blue, "n")
    vein([(0.05, 0.16), (-0.11, 0.48), (0.10, 0.54), (-0.03, 0.98)], 0.090, 0.014, yellow, "", 0.028, crown, "Horns_ring")
    # ---- the face: a grin full of voltage
    stare(f, (0.39, 0.76, 0.23), (0.78, 0.52, 0.36), 0.195, (10, 16, 48), blue, (120, 214, 255), lid=0.38, tilt=22, lid_rgb=navy, look=(0.04, 0.0), slit=0.38, iris=62, seg=16, rays=18)
    u = np.linspace(-1, 1, 15)
    hi, lo = 0.02 + 0.135 * u ** 2, 0.02 + 0.135 * u ** 2 - 0.145 * np.sqrt(1 - u ** 2 * 0.998)
    X = 0.405 * u
    rows = np.array([[face(x, a + (b_ - a) * q, 0.012) for x, a, b_ in zip(X, hi, lo)] for q in (0, 0.5, 1)])
    v = rows.reshape(-1, 3)
    fs = grid_faces(3, 15, False)
    n = smooth(v, fs)
    f.add("Mouth", Geo(v, n if n[:, 1].sum() > 0 else -n, fs), maw)
    f.add("Head", stick(np.concatenate([rows[0], rows[2][-2:0:-1], rows[0][:1]]), 0.031, 4, cap=False), navy)
    tt = []
    for i, x in enumerate(np.linspace(-0.86, 0.86, 9)):
        a, b_ = (float(np.interp(x, u, q)) for q in (hi, lo))
        p, h = face(0.405 * x, a - 0.012, 0.016), (a - b_)
        tt.append(tooth(p, face(0.405 * x, a - h * 0.95, 0.045) - p, (1, 0, -0.7 * x), 0.036, h * (1.05 if i in (2, 6) else 0.72), 0.6))
    f.add("Teeth", join(*tt), WHITE)
    for s_ in (1, -1):  # paddles beside the mouth, like the horns of a manta
        g = tube(curve([(0.38, 0.80, -0.06), (0.52, 1.10, -0.12), (0.44, 1.40, -0.12)], 7), [0.10, 0.125, 0.12, 0.10, 0.075, 0.045, 0.010], 7, side=(1, 0, 0), flatten=0.5)
        f.add("Head", g if s_ > 0 else g.mirror(), navy)
    # ---- the whip of a tail, raised like a scorpion's, a bolt at its end
    P = curve([(0, -0.90, 0.05), (0.0, -1.42, 0.02), (0.0, -1.95, 0.12), (0.0, -2.42, 0.50), (0.0, -2.66, 1.02)], 19)
    rr = np.linspace(0.115, 0.042, 19)
    for k in range(3):
        f.add(f"Tail1_{k}", tube(P[k * 6:k * 6 + 7], rr[k * 6:k * 6 + 7], 7), mix(storm, navy, k / 2))
        for i in (1, 3, 5):
            j = k * 6 + i
            f.add(f"Tail1_{k}_ring", hoop(rr[j] * 1.10, 0.022, frame(P[j], P[j + 1] - P[j]), 9), yellow, "n")
    e, d = P[-1], unit(V(0, -0.52, 0.85))
    f.add("Tail1_2_ring", zap(e - d * 0.10, e + d * 1.22, 0.46, (1, 0, 0), 0.13), yellow, "n")
    f.add("Tail1_2_glow", zap(e - d * 0.26, e + d * 1.44, 0.48, (1, 0, 0), 0.045), blue, "n")


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 1.0)
        f = Fish(nm, **kw)
        fn(f)
        f.done()
        f.parts = {nm: clean(g) for nm, g in f.parts.items()}
        out.append(f)
    LOD[0] = 1.0
    return out


def picked():
    names = list(ALL)
    if arg("only"):
        want = arg("only").split(",")
        names = [n for n in names if n in want or n.replace(" ", "") in want]
    return names


def report(f, more=False):
    n, tr, lo, hi = stats(f)
    print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}" + ("   <<<<<< OVER" if n > MAXPARTS or tr >= MAXTRIS else ""))
    for nm, g in f.parts.items():
        d = (g.v.max(0) - g.v.min(0))
        if d.min() < 0.004:
            print("   THIN", nm, d)
    if more:
        for nm in sorted(f.parts, key=lambda k: -len(f.parts[k].f))[:14]:
            print(f"   {len(f.parts[nm].f):5d}  {nm}")


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        assert n <= MAXPARTS and tr < MAXTRIS, (f.name, n, tr)
        assert max(map(len, f.parts)) + len(f.name) + 2 <= 63, f.name
        to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            tok = token(nm)
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok, "material": "Neon" if tok == "n" else "SmoothPlastic",
                         "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0, "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        man[f.name] = {"rarity": RARITY[f.name], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n, "parts": parts}
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, NAME + ".glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "parts,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, and the see-through token"""
    was = lua = fb.IMPORT_LUAU
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch7a.py (export). Puts five rebuilt Mythic and Secret fish into the game."), ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 7a"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


GLOW = {"Mythic": (255, 90, 120), "Secret": (255, 250, 220)}


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender): one row per fish, three-quarter
    view, side (or top) view, eye close-up with the flank under it, and how small it is over a player's head"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    W, H, top = 2100, 620, 70
    im = np.zeros((len(ALL) * (H + top), W, 3))
    im[:] = np.array([20, 46, 92]) + (np.array([8, 16, 44]) - np.array([20, 46, 92])) * np.linspace(0, 1, len(im))[:, None, None]
    im = Image.fromarray(im.astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)

    def put(n, v, x, y, w, h, fill=None):
        a = Image.open(tile_path(n, v)).convert("RGBA")
        k = min(w / a.width, h / a.height)
        a = a.resize((int(a.width * k), int(a.height * k)), Image.LANCZOS)
        if fill:
            d.rectangle((x, y, x + a.width - 1, y + a.height - 1), fill=fill)
        im.alpha_composite(a, (int(x + (0 if fill else (w - a.width) / 2)), int(y + (0 if fill else (h - a.height) / 2))))
    for i, n in enumerate(ALL):
        y = i * (H + top) + top
        put(n, "quarter", 0, y, 830, H)
        put(n, "top" if ALL[n][1].get("view") == "top" else "side", 800, y, 780, H)
        put(n, "eye", 1580, y - 40, 440, 330, (34, 78, 128))
        put(n, "flank", 1580, y + 300, 440, 330, (34, 78, 128))
        put(n, "far", 1470, y + H - 70, 90, 56, (70, 140, 190))
        d.text((40, y - 34), n, font=font(40), fill="white", anchor="lm", stroke_width=2, stroke_fill=(6, 12, 34))
        d.text((60 + d.textlength(n, font=font(40)), y - 30), RARITY[n], font=font(24), fill=GLOW[RARITY[n]], anchor="lm", stroke_width=2, stroke_fill=(6, 12, 34))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


def tile_path(name, v):
    return os.path.join(TILES, f"{name.replace(' ', '')}_{v}.png")


# name: (azimuth, tilt, width / height); "quarter" uses the fish's own camera, "eye" and "flank" its close-ups
VIEWS = {"side": (-90, 3, 1.6), "left": (90, 3, 1.6), "front": (-10, 5, 1.0), "back": (-140, 22, 1.4), "top": (-90, 80, 1.6), "above": (-60, 48, 1.4), "far": (-90, 3, 1.6)}  # (a ray's "far" uses its own camera)


def tiles():
    import bpy
    from mathutils import Vector
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    fc.material.__defaults__[0].clear()  # its materials belong to the scene that goes now
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (640, 480), int(arg("samples") or (8 if quick else 36)))
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 32
    big = int(arg("w") or (640 if quick else 1200))
    for f in build(picked()):
        report(f, True)
        t0 = time.time()
        if arg("pose"):
            from fish_batch6 import Rig  # the swim code, copied (one spine only)
            f.parts = Rig(f.parts).pose(f.parts, float(arg("pose")), 0.9, 0.0)
        objs = to_scene(bpy, f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "quarter+side+eye").split("+"):
            close = LOOKS[f.name].get(v)
            if v == "quarter":
                az, ti, asp = f.cam, f.tilt, 4 / 3
            elif v == "far" and f.view == "top":
                az, ti, asp = f.cam, f.tilt, 1.6
            elif close:
                az, ti, asp = close[2], close[3], 4 / 3
            else:
                az, ti, asp = VIEWS[v]
            w = int(big * min(1, asp / 1.3))
            sc.render.resolution_x, sc.render.resolution_y = (90, 56) if v == "far" else (w, int(w / asp))
            fb.aim(bpy, cam, pts, az, ti, asp)
            if close:
                cam.location = Vector(close[0]) + cam.rotation_euler.to_quaternion() @ Vector((0, 0, 60))
                cam.data.ortho_scale = close[1]
            sc.render.filepath = tile_path(f.name, v + (arg("tag") or ""))
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"   {time.time() - t0:.1f}s")


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet", "count", "final")), None)
    if mode == "count":
        for f_ in build(picked()):
            report(f_, True)
    elif mode == "final":  # both in one Blender
        export()
        tiles()
    elif mode:
        globals()[mode]()
