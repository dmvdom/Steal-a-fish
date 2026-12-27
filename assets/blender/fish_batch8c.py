"""Fish batch 8c: the big ocean animals, rebuilt smooth and true to life: Hammerhead, Tiger Shark, Frilled Shark, Sawfish,
Ghost Shark, Whale Shark, Narwhal, Orca, Beluga, Ocean Sunfish, Giant Grouper, Coelacanth, Golden Arowana, Barreleye,
Anglerfish and Electric Eel. Uses the toolkits of fish_batch4.py / 5b / 5c / 7a and their rules: objects are
"<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine segments that the swim code bends
(__tNN = see-through SmoothPlastic, NN % transparent). Whales use SpineV segments (they swim up and down). New here:
  * Skin: a body with sculpted bumps and exact shading, and skin(): its markings are cut along smooth lines
  * decal() / strip() / spots(): markings that lie on the skin and share its shading
  * blade(): solid shark fins and flukes with a flared root; oculus(): a natural eye in a rim of skin
  * bite(): a mouth cut out of the skin with gums, throat and a hinged jaw (Jaws of batch 7a)

    python assets/blender/run_slot.py fish_batch8c.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch8c.py tiles [only=Orca,Beluga] [quick] [views=quarter+side+front+top+...] [pose=1.6]
    python assets/blender/fish_batch8c.py sheet                                   puts the tiles together (needs Pillow)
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
import fish_batch5b as f5b  # noqa: E402,F401
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (LOD, SPACING, T, TAU, V, WHITE, Body, Fish, Geo, R, S, arg, both, curve, cut_geo, dome, ell, fan, fin, flat, frame,  # noqa: E402
                         grid_faces, join, mix, rad, shade, smooth, stats, tube, unit, weld)
from fish_batch5b import recut  # noqa: E402
from fish_batch5c import clean, to_scene, token  # noqa: E402
from fish_batch7a import Jaws, along, stick  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8C_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8c"), "tiles")
NAME = "FishBatch8c"
BUDGET = {"Epic": (32, 5000), "Legendary": (40, 7000)}
RARITY, ALL = {}, {}
BLACK = (18, 18, 24)


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- skin
def fold(a):
    """degrees round the body (0 = right side, 90 = back) -> how high up the flank: -90 belly .. 0 .. 90 back"""
    a = (np.asarray(a, float) + 90) % 360 - 90
    return np.where(a > 90, 180 - a, a)


def bell(x, c, w):
    return np.exp(-((np.asarray(x, float) - c) / w) ** 2)


def step(x, a, b):
    k = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


class Skin(Body):
    """A Body whose cross-section may change its shape along the way (sq = [(t, exponent above, below)]: 1 = oval,
    under 1 = boxy, over 1 = pointed), with sculpted bumps: mods = [(t, degrees, dt, ddeg, height)] on both sides."""

    def __init__(self, path, prof, nose=0.0, tail=0.0, sq=None, mods=()):
        super().__init__(path, prof, 1.0, nose)
        tt = np.linspace(0, 1, 401)
        if tail:
            self.prof *= np.sqrt(np.maximum(1 - np.maximum(1 - (1 - tt) / tail, 0) ** 2, 1e-4))[:, None]
        q = np.array(sq if sq else [(0, 1, 1), (1, 1, 1)], float)
        self.sq = np.stack([np.interp(tt, q[:, 0], q[:, k]) for k in (1, 2)], 1)
        self.mods = list(mods)
        self.tt = tt

    def _g(self, arr, t):
        x = np.clip(t, 0, 1) * 400
        i = np.minimum(x.astype(int), 399)
        u = (x - i)[..., None]
        return arr[i] * (1 - u) + arr[i + 1] * u

    def at(self, t, a, grow=1.0, lift=0.0):
        t, a = np.broadcast_arrays(np.asarray(t, float), np.asarray(a, float))
        c, u, p, q = self._g(self.P, t), self._g(self.u, t), self._g(self.prof, t), self._g(self.sq, t)
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
        e = np.where(sa > 0, q[..., 0], q[..., 1])
        x, z = np.sign(ca) * np.abs(ca) ** e * p[..., 0], np.sign(sa) * np.abs(sa) ** e * np.where(sa > 0, p[..., 1], p[..., 2])
        if self.mods:
            f, h = fold(a), 0
            for t0, d, dt, da, hh in self.mods:
                h = h + hh * np.exp(-((t - t0) / dt) ** 2 - ((f - d) / da) ** 2)
            r = np.maximum(np.hypot(x, z), 1e-6)
            k = 1 + h / r
            x, z = x * k, z * k
        g = np.asarray(grow, float)
        pt = c + np.stack([x * g, x * 0, x * 0], -1) + u * (z * g)[..., None]
        return pt + self.normal(t, a) * np.asarray(lift, float)[..., None] if np.any(lift) else pt

    def normal(self, t, a):
        t, a = np.broadcast_arrays(np.asarray(t, float), np.asarray(a, float))
        t = np.clip(t, 0.003, 0.997)
        dt = self.at(t + 0.003, a) - self.at(t - 0.003, a)
        da = self.at(t, a + 1.5) - self.at(t, a - 1.5)
        n = np.cross(da, dt)
        s = np.sum(n * (self.at(t, a) - self._g(self.P, t)), -1)
        n = n * np.where(s < 0, -1.0, 1.0)[..., None]
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def pt(self, t, deg, grow=1.0):
        return self.at(np.array(float(t)), np.array(float(deg)), grow)

    def nrm(self, t, deg):
        return self.normal(np.array(float(t)), np.array(float(deg)))

    def scale(self, t, a):
        """studs per unit of t and per degree"""
        t = np.clip(np.asarray(t, float), 0.004, 0.996)
        return (np.linalg.norm(self.at(t + 0.004, a) - self.at(t - 0.004, a), axis=-1) / 0.008,
                np.linalg.norm(self.at(t, a + 1.0) - self.at(t, np.asarray(a, float) - 1.0), axis=-1) / 2)

    def t_of(self, y):
        return float(np.interp(-y, -self.P[:, 1], self.tt))


def clip(P, field, fine=False):
    """cuts triangles in (t, degrees, grow) space along field = 0; returns (inside, outside). fine: the edge gets
    one more point in every triangle, so a coarse skin can still carry a round mark"""
    h = field(P[..., 0], fold(P[..., 1]), P[..., 1])
    h = np.broadcast_to(h, P.shape[:2]) + 1e-9
    up = h > 0
    k = up.sum(1)
    ins, out = [P[k == 3]], [P[k == 0]]
    mixd = np.where((k == 1) | (k == 2))[0]
    if len(mixd):
        A, B, own = [], [], []
        for i in mixd:
            for j in range(3):
                q = (j + 1) % 3
                if up[i, j] != up[i, q]:
                    a, b = (P[i, j], P[i, q]) if up[i, j] else (P[i, q], P[i, j])
                    A.append(a), B.append(b), own.append((i, j))
        A, B = np.array(A), np.array(B)
        lo, hi = np.zeros(len(A)), np.ones(len(A))
        for _ in range(12):
            m = (lo + hi) / 2
            x = A + (B - A) * m[:, None]
            s = field(x[:, 0], fold(x[:, 1]), x[:, 1]) + 1e-9 > 0
            lo, hi = np.where(s, m, lo), np.where(s, hi, m)
        X = dict(zip(own, A + (B - A) * ((lo + hi) / 2)[:, None]))
        if fine:
            one = [int(np.where(up[i] == (k[i] == 1))[0][0]) for i in mixd]  # the corner that stands alone
            A = np.array([P[i, j] for i, j in zip(mixd, one)])
            C = np.array([(P[i, (j + 1) % 3] + P[i, (j + 2) % 3]) / 2 for i, j in zip(mixd, one)])
            sa = np.array([k[i] == 1 for i in mixd])
            lo, hi = np.zeros(len(A)), np.full(len(A), 0.97)
            for _ in range(12):
                m = (lo + hi) / 2
                x = A + (C - A) * m[:, None]
                s = (field(x[:, 0], fold(x[:, 1]), x[:, 1]) + 1e-9 > 0) == sa
                lo, hi = np.where(s, m, lo), np.where(s, hi, m)
            M = A + (C - A) * np.maximum((lo + hi) / 2, 0.03)[:, None]
            for i, j, mm, s in zip(mixd, one, M, sa):
                a, b, c = P[i, j], P[i, (j + 1) % 3], P[i, (j + 2) % 3]
                x, y = X[(i, j)], X[(i, (j + 2) % 3)]
                (ins if s else out).append(np.array([(a, x, mm), (a, mm, y)]))
                (out if s else ins).append(np.array([(mm, x, b), (mm, b, c), (mm, c, y)]))
            mixd = []
        for i in mixd:
            for want, to in ((True, ins), (False, out)):
                poly = []
                for j in range(3):
                    if up[i, j] == want:
                        poly.append(P[i, j])
                    if (i, j) in X:
                        poly.append(X[(i, j)])
                to.append(np.array([(poly[0], poly[x], poly[x + 1]) for x in range(1, len(poly) - 1)]))
    return tuple(np.concatenate(q) if len(q) else np.zeros((0, 3, 3)) for q in (ins, out))


def skin(f, b, cuts, back, fields=(), rings=5, seg=22, rings0=13, limb="Spine1", first="Head", mat="", pack=1.7, angs=None, fine=()):
    """The body as pieces that reach into each other. fields = [(fn(t, flank, degrees) > 0 inside, colour, tag[, mat])]:
    markings cut out of the skin, a later one on top (tags in `fine` get smoother edges). pack = how close the rings are at the nose."""
    n = len(cuts) - 1
    b.names = [first if first and k == 0 else f"{limb}_{k - (1 if first else 0)}" for k in range(n)]
    A = np.asarray(angs, float) if angs is not None else np.linspace(-90, 270, seg + 1)
    m = len(A)
    for k in range(n):
        t0, t1 = cuts[k], cuts[k + 1]
        nr = rings[k] if isinstance(rings, (list, tuple)) else rings
        if k == 0:
            ts = [(0.0, 0.0)] + [(t, 1.0) for t in (np.linspace(0, 1, rings0 + 1) ** pack * t1)]
        else:
            sz = float(np.mean(b.get(b.prof, t0)))
            dt = min(0.34 * sz / b.length, 0.7 * (cuts[k] - cuts[k - 1]))
            ts = [(t0 - dt, 0.0), (t0 - dt, 0.95), (t0, 0.995)] + [(t, 1.0) for t in np.linspace(t0, t1, nr + 1)]
        if k == n - 1:
            ts.append((1.0, 0.0))
        G = np.array([[(t, a, g) for a in A] for t, g in ts])
        P = []
        for i in range(len(ts) - 1):
            for j in range(m - 1):
                q = G[i, j], G[i, j + 1], G[i + 1, j + 1], G[i + 1, j]
                P += [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if j < (m - 1) / 2 else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
        left = [(np.array(P), back, "", mat)]
        for fld in fields:
            fn, rgb, tag = fld[:3]
            mt = fld[3] if len(fld) > 3 else ""
            nxt = []
            for tr, c, tg, mm in left:
                if not len(tr):
                    continue
                i, o = clip(tr, fn, tag in fine)
                nxt += [(o, c, tg, mm), (i, rgb, tag, mt)]
            left = nxt
        for tr, c, tg, mm in left:
            if len(tr):
                q = tr.reshape(-1, 3)
                v, nn = b.at(q[:, 0], q[:, 1], q[:, 2]), b.normal(q[:, 0], q[:, 1])
                if k:
                    w = q[:, 2] < 0.9
                    nn[w] = unit(b.nrm(t0, 90) * 0.01 - b.back(t0))
                f.add(b.names[k] + tg, weld(v, nn, np.arange(len(q)).reshape(-1, 3)), c, mm)


# ------------------------------------------------------------------------------- markings on the skin
def decal(f, b, cuts, t, a, lift, rgb, tag, mat="", sides=2, wrap=False, own=None):
    """a grid of (t, degrees) points laid on the skin, `lift` studs above it; sides=2 puts it on both flanks"""
    t, a = np.asarray(t, float), np.asarray(a, float)
    n, m = t.shape
    lift = np.broadcast_to(np.asarray(lift, float), t.shape)
    v, nn = b.at(t, a, 1.0, lift + 1e-6), b.normal(t, a)
    fs = grid_faces(n, m, wrap)
    o = np.array([b.seg(cuts, x) if own is None else own for x in t.reshape(-1)[fs].mean(1)])
    for k in np.unique(o):
        g = Geo(v.reshape(-1, 3), nn.reshape(-1, 3), fs[o == k])
        f.add(f"{b.names[k]}_{tag}", both(g) if sides == 2 else g, rgb, mat)


def strip(f, b, cuts, line, w, rgb, tag, n=8, lift=0.009, mat="", sides=2, across=3, own=None, hollow=None):
    """a stripe along (t, degrees) points; w = half width in studs (a number, or a list from end to end)"""
    p = curve([(t, d, 0) for t, d in line], n)[:, :2]
    w = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(w)), w) if np.ndim(w) else np.full(n, float(w))
    kt, ka = b.scale(p[:, 0], p[:, 1])
    ka = np.maximum(ka, 1e-3)
    d = np.gradient(p, axis=0) * np.stack([kt, ka], 1)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    s = np.stack([-d[:, 1] / kt, d[:, 0] / ka], 1)
    x = np.linspace(-1, 1, across)
    G = p[:, None] + s[:, None] * (x[None, :, None] * w[:, None, None])
    lf = np.broadcast_to(lift * (1 - 0.85 * np.abs(x) ** 3), (n, across)) if hollow is None else np.broadcast_to(np.asarray(hollow, float), (n, across))
    decal(f, b, cuts, G[..., 0], G[..., 1], lf, rgb, tag, mat, sides, own=own)


def spots(f, b, cuts, pts, rgb, tag, k=7, lift=0.012, mat="", sides=2, seed=1, rough=0.0):
    """round marks: pts = [(t, degrees, radius[, stretch along the body[, turn]])], each one fan of k triangles"""
    r = random.Random(seed)
    a = np.arange(k) * TAU / k
    for q in pts:
        t, d, s = q[:3]
        st, tu = (q[3] if len(q) > 3 else 1.0), rad(q[4] if len(q) > 4 else 0)
        kt, ka = b.scale(np.array(float(t)), np.array(float(d)))
        rr = s * (1 + np.array([r.uniform(-rough, rough) for _ in a]))
        x, y = np.cos(a + r.random()) * rr * st, np.sin(a + r.random() * 0) * rr
        x, y = x * math.cos(tu) - y * math.sin(tu), x * math.sin(tu) + y * math.cos(tu)
        tt, dd = np.append(t + x / kt, t), np.append(d + y / max(float(ka), 1e-3), d)
        g = Geo(b.at(tt, dd, 1.0, np.append(np.full(k, 0.003), lift)), b.normal(tt, dd), [(i, (i + 1) % k, k) for i in range(k)])
        f.add(f"{b.names[b.seg(cuts, t)]}_{tag}", both(g) if sides == 2 else g, rgb, mat)


# ------------------------------------------------------------------------------- fins
def smoothrow(p, n):
    return along(curve(p, 80), n)


def blade(O, out, back, lead, trail, th, n=9, bow=0.0, root=0.12, fair=1.7, cs=(0, 0.09, 0.30, 0.64, 1.0), thin=0.82, sweep=0.0):
    """A solid smooth fin. O = where its front edge leaves the skin; lead / trail = [(height, distance back)] from the
    root to the tip; th = half thickness; bow = how far the tip bends toward the lower side; the root flares into the
    skin. Returns its two sides (for a side fin on the right: top, bottom)."""
    O, out = np.asarray(O, float), unit(np.asarray(out, float))
    back = np.asarray(back, float)
    back = unit(back - out * (back @ out))
    nr = np.cross(back, out)
    L, Q = smoothrow(lead, n), smoothrow(trail, n)
    H = max(L[:, 0].max(), 1e-6)
    s = np.linspace(0, 1, n)
    c0 = Q[0, 1] - L[0, 1]
    t = th * (1 - thin * s ** 0.9)
    L[0, 1] -= c0 * 0.10
    Q[0, 1] += c0 * 0.10
    t[0] *= fair
    t[1] *= 1 + (fair - 1) * 0.25
    L = np.vstack([[-root, L[0, 1] - c0 * 0.02], L])
    Q = np.vstack([[-root, Q[0, 1] + c0 * 0.02], Q])
    t = np.append(t[0] * 1.15, t)
    pf = np.interp(cs, [0, 0.09, 0.30, 0.64, 1.0], [0.0, 0.66, 1.0, 0.60, 0.0])
    P = lambda q: O + out * q[:, :1] + back * q[:, 1:2] - nr * (bow * (np.maximum(q[:, :1], 0) / H) ** 2)
    A, B = P(L), P(Q)
    res = []
    fs = grid_faces(len(A), len(cs), False)
    for sg in (1, -1):
        G = np.array([[A[i] + (B[i] - A[i]) * c + nr * sg * t[i] * p for c, p in zip(cs, pf)] for i in range(len(A))]).reshape(-1, 3)
        m = smooth(G, fs)
        res.append(Geo(G, m if np.sum(m * nr) * sg > 0 else -m, fs))
    return res


def on_blade(g, pts, r, k=6, lift=0.006):
    """round marks on one side of a blade(): pts = [(root to tip 0 .. 1, front to back 0 .. 1)]"""
    m = 5
    G, N = g.v.reshape(-1, m, 3), g.n.reshape(-1, m, 3)
    n = len(G)
    cs = np.array([0, 0.09, 0.30, 0.64, 1.0])
    out = []
    a = np.arange(k) * TAU / k
    for u, v in pts:
        x = 1 + u * (n - 2)
        i = min(int(x), n - 2)
        w = x - i
        row = lambda A: np.array([np.interp(v, cs, A[i, :, q]) * (1 - w) + np.interp(v, cs, A[i + 1, :, q]) * w for q in range(3)])
        p, nn = row(G), unit(row(N))
        e1 = unit(np.cross(nn, V(0, 1, 0.01)))
        e2 = np.cross(nn, e1)
        rr = r * (1.1 - 0.4 * u)
        q = [p + (e1 * math.cos(z) + e2 * math.sin(z)) * rr + nn * lift * 0.7 for z in a] + [p + nn * lift * 1.6]
        out.append(Geo(np.array(q), np.repeat(nn[None], k + 1, 0), [(i_, (i_ + 1) % k, k) for i_ in range(k)]))
    return join(*out)


def rayfin(f, piece, rays, nrm, rgb, th=0.024, tips=None, tag="tip", split=0.66, mat="", **kw):
    """fb.fin with an optional second colour for the outer part"""
    if tips is None:
        f.add(piece, fin(rays, nrm, th=th, **kw), rgb, mat)
    else:
        i, o = fin(rays, nrm, th=th, split=split, **kw)
        f.add(piece, i, rgb, mat)
        f.add(f"{piece}_{tag}", o, tips, mat)


def finrow(b, t0, t1, n, h, lean, deg=90, sink=0.05, bend=0.12):
    """rays standing on the back (deg 90) or under the belly (270): h(x), lean(x) for x = 0 .. 1 along the fin"""
    out = []
    for x in np.linspace(0, 1, n):
        t = t0 + (t1 - t0) * x
        p, m, k = b.pt(t, deg), b.nrm(t, deg), b.back(t)
        q, a = p - m * sink, lean(x) if callable(lean) else lean
        hh = h(x) + sink
        d = m * math.cos(rad(a)) + k * math.sin(rad(a))
        out.append((q, q + d * hh, q + m * hh * 0.5 + (d - m) * hh * (0.5 - bend)))
    return out


# ------------------------------------------------------------------------------- faces
def oculus(f, pos, out, r, iris, rim, pupil=27, look=(0.0, 0.0), bulge=0.55, tall=1.0, wide=1.0, ball=(26, 26, 32), iris_deg=60, lid=None, glow=False, m=None, sides=(1, -1),
           rimpiece="Head", rim_r=0.15, shine=1.0, up=(0, 0, 1), ink=(12, 12, 18), rim_k=0.96):
    """A natural eye: a dark ball with a coloured iris and a pupil (tall / wide = its shape), sitting in a rim of skin."""
    E = frame(np.asarray(pos, float), out, up) @ S(r, r, r * bulge)
    g = unit(V(look[0], look[1], 1))
    p = dome((0, 0, 1), 1.045, pupil, 14, 2)
    if tall != 1.0 or wide != 1.0:
        q = p.v.copy()
        q[:, 0] *= wide
        q[:, 1] *= tall
        q[:, 2] = np.sqrt(np.maximum(1.045 ** 2 - q[:, 0] ** 2 - q[:, 1] ** 2, 0))
        p = Geo(q, p.n, p.f)
    a = np.linspace(0, TAU, 15)
    ring = tube(np.stack([np.cos(a) * rim_k, np.sin(a) * rim_k, a * 0 + 0.06], 1), rim_r, 5, cap=False)
    pieces = [("Eye", dome((0, 0, 1), 1, 90, 14, 3), ball, ""), ("Eye_iris", dome(g, 1.022, iris_deg, 14, 2), iris, "n" if glow else ""), ("Pupil", p.xf(frame((0, 0, 0), g)), ink, ""),
              ("Eye_shine", join(dome(unit(g + V(0.34, 0.42, 0)), 1.065, 13 * shine, 8, 2), dome(unit(g + V(-0.30, -0.34, 0)), 1.06, 6 * shine, 7, 1)), WHITE, "n")]
    if rim is not None:
        pieces.append((rimpiece, ring, rim, ""))
    for s in sides:
        for nm, q, c, mt in pieces:
            q = q.xf(E)
            q = q if m is None else q.xf(m)
            f.add(nm, q if s > 0 else q.mirror(), c, mt)


def eye_on(f, b, t, e, r, iris, rim, fwd=0.25, sink=0.10, up_=0.0, **kw):
    """oculus() on the flank of a Skin, turned a little forward"""
    n = b.nrm(t, e)
    out = unit(n + V(0, fwd, up_))
    oculus(f, b.pt(t, e) - out * r * sink, out, r, iris, rim, **kw)


class Bite(Jaws):
    """A mouth in the skin of a head: everything in front of y = yh and under the line z = lip(y) becomes the lower
    jaw, and hangs `gape` degrees open from the corner. short / narrow / chin trim it."""

    def __init__(self, f, b, lip, yh, gape, short=0.97, narrow=0.97, chin=0.0, names=("Head", "Head_belly"), n=12):
        super().__init__(b, lip, yh, gape, n, short, narrow, 0.0)
        k = np.maximum(self.half[:, 1] - yh, 0) / (self.yf - yh)
        self.rim = np.stack([self.half[:, 0] * narrow, (self.half[:, 1] - yh) * short, self.half[:, 2] - self.zc + chin * k ** 2], 1)
        self.L = np.concatenate([self.rim, (self.rim * V(-1, 1, 1))[-2::-1]])
        ln = self.yf - yh
        self.Lw = self.hang(self.L, ln, gape) + V(0, yh, self.zc)
        hole = lambda x, y, z: np.minimum(y - yh, np.array([lip(q) for q in y]) - z) + 1e-7
        for nm in list(f.parts):
            if nm.split("__")[0] in names:
                keep = []
                for g in f.parts[nm]:
                    jaw, rest = cut_geo(g, hole)
                    keep.append(rest)
                    if len(jaw.f):
                        q = jaw.v.copy()
                        q = q - V(0, yh, self.zc)
                        k = np.clip(q[:, 1] / ln, 0, 1.2)
                        q[:, 2] += chin * k ** 2
                        q[:, 0] *= 1 - (1 - narrow) * step(k, 0, 0.5)
                        q[:, 1] *= 1 - (1 - short) * step(k, 0, 0.5)
                        keep.append(Geo(self.hang(q, ln, gape) + V(0, yh, self.zc), self.hang(jaw.n, ln, gape, q[:, 1]), jaw.f))
                f.parts[nm] = [g for g in keep if len(g.f)]

    @staticmethod
    def hang(q, ln, gape, y=None):
        """turns points round the corner of the mouth: not at all beside it, fully further forward, so the skin stays whole"""
        a = np.radians(gape) * step((q[:, 1] if y is None else y) / ln, 0, 0.62)
        c, s = np.cos(a), np.sin(a)
        back = q[:, 2] * s
        if y is None:  # deep skin is pushed back only as far as there is room, or it would fold over
            back = np.maximum(back, -0.6 * np.maximum(q[:, 1], 0))
        return np.stack([q[:, 0], q[:, 1] * c + back, q[:, 2] * c - q[:, 1] * s], 1)

    def inside(self, deep=0.10, high=0.10, arch=0.05, ring=0.45, m=13, rows=3):
        """roof, floor and throat"""
        U, W = along(self.U, m), along(self.Lw, m)
        s = np.linspace(-1, 1, m)
        mid = self.zc - math.sin(rad(self.gape)) * 0.10
        o = np.sqrt(1 - s ** 2 * 0.999)
        y = np.full(m, self.yh + deep) + 0.10 * (1 - s ** 2)
        up, dn = np.stack([U[:, 0] * ring, y, mid + high * o], 1), np.stack([U[:, 0] * ring, y - 0.05, mid - high * 1.25 * o], 1)
        bow = lambda q: (arch * math.sin(math.pi * q) * (1 - s ** 2))[:, None] * V(0, 0, 1)
        qs = np.linspace(0, 1, rows)
        c, gs = V(0, (self.yh + self.yf) / 2, mid), []
        for sheet in ([U + (up - U) * q + bow(q) for q in qs], [W + (dn - W) * q - bow(q) * 0.5 for q in qs], [up, (up + dn) / 2 + V(0, -0.16, 0), dn]):
            v = np.concatenate(sheet)
            fs = grid_faces(len(sheet), m, False)
            nn = smooth(v, fs)
            gs.append(Geo(v, nn if np.sum(nn * (c - v)) > 0 else -nn, fs))
        return join(*gs)

    def lips(self, r, k=4, m=17, low=1.0):
        w = np.interp(np.linspace(0, 1, m), [0, 0.08, 0.5, 0.92, 1], [0.4, 1, 1.05, 1, 0.4]) * r
        return join(stick(along(self.U, m), w, k), stick(along(self.Lw, m), w * low, k))


def bite(f, b, lip, yh, gape, lip_rgb, mouth=(150, 60, 66), lip_r=0.018, lip_piece="Head_belly", deep=0.10, high=0.10, arch=0.05, ring=0.45, m=13, **kw):
    """opens a mouth in the head: jaw, lips, lined throat"""
    j = Bite(f, b, lip, yh, gape, **kw)
    f.add("Mouth", j.inside(deep, high, arch, ring, m), mouth)
    if lip_r:
        f.add(lip_piece, j.lips(lip_r), lip_rgb)
    return j


def peg_row(j, upper, n, ln, r=0.021, a=0.10, sides=5):
    """pointed teeth along both sides of a jaw"""
    C = along(j.U if upper else j.Lw, 161)
    up = V(0, 0, -1) if upper else j.M[:3, :3] @ V(0, 0, 1)
    c = C.mean(0)
    out = []
    for i in range(2 * n + 1):
        s = a + (1 - 2 * a) * (i + (0 if upper else 0.5)) / (2 * n)
        if s > 1 - a + 1e-6:
            continue
        q = int(round(s * 160))
        o = unit((C[q] - c) * V(1, 1, 0))
        p = C[q] - o * 0.022 - up * 0.01
        out.append(fb.cone(p, p + up * (ln + 0.01) - o * 0.012, r, sides, sharp=True))
    return join(*out)


def fang(p, q, r, bow, sides=4):
    """a long thin tooth with a slight bend"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    return stick(np.array([p, p * 0.45 + q * 0.55 + bow, q]), [r, r * 0.66, 0.003], sides, cap=False)


def tongue(j, w, ln, rise=0.05, y0=0.05, th=0.035):
    """lies on the lower jaw"""
    return ell((0, y0 + ln / 2, rise - 0.05), (w, ln / 2, th), 9, 5).xf(j.M)


def gills(f, b, cuts, ts, e0, e1, rgb, w=0.014, slant=0.0, bow=0.012, n=7, tag="gill", own=None, lift=0.010):
    """gill slits: one dark curved line for each t"""
    for i, t in enumerate(ts):
        k = 1 - 0.07 * abs(i - (len(ts) - 1) / 2)
        m, h = (e0 + e1) / 2, (e1 - e0) / 2 * k
        strip(f, b, cuts, [(t - slant * x + bow * (1 - x * x), m + h * x) for x in np.linspace(1, -1, n)], [0.2 * w, 0.8 * w, w, w, 0.2 * w], rgb, tag, n=n, own=own, lift=lift)


def side(f, name, g, rgb, mat=""):
    """a right fin and its mirror image as two parts, so each can row on its own"""
    f.add(name + "_R", g, rgb, mat)
    f.add(name + "_L", g.mirror(), rgb, mat)


# ------------------------------------------------------------------------------- Epic: Hammerhead
DN = V(0, -1, 0)


def wing(f, b, name, y, e, out, back, lead, trail, th, top, under, inset=0.03, **kw):
    """a right side fin whose top and underside have their own colour, and its mirror image"""
    t = b.t_of(y)
    O = b.pt(t, e) - b.nrm(t, e) * inset
    a, c = blade(O, out, back, lead, trail, th, **kw)
    if under is None or under == top:
        side(f, name, join(a, c), top)
    else:
        side(f, name, a, top), side(f, name + "_low", c, under)


def upfin(b, y, lead, trail, th, deg=90, inset=0.03, out=None, back=None, **kw):
    """a fin on the back (deg 90) or under the belly (270)"""
    t = b.t_of(y)
    n = b.nrm(t, deg)
    return join(*blade(b.pt(t, deg) - n * inset, n if out is None else out, b.back(t) if back is None else back, lead, trail, th, **kw))


@fish("Hammerhead", "Epic", cam=-46, tilt=21)
def hammerhead(f):
    grey, white, dark = (120, 130, 145), (235, 235, 240), (58, 64, 76)
    b = Skin([(0, 1.98, 0.03), (0, 1.30, 0.03), (0, 0.55, 0.06), (0, -0.40, 0.03), (0, -1.25, 0.00), (0, -1.75, 0.05), (0, -2.05, 0.28), (0, -2.28, 0.62)],
             [(0, 0.30, 0.10, 0.15), (0.12, 0.33, 0.16, 0.22), (0.20, 0.35, 0.27, 0.29), (0.30, 0.37, 0.39, 0.34), (0.40, 0.36, 0.42, 0.34), (0.55, 0.28, 0.32, 0.28), (0.70, 0.17, 0.20, 0.18), (0.82, 0.085, 0.105, 0.10), (0.90, 0.055, 0.08, 0.075), (1, 0.02, 0.03, 0.03)],
             nose=0.08, tail=0.03, sq=[(0, 1, 0.9), (0.3, 1.1, 0.85), (0.6, 1, 0.95), (1, 1, 1)])
    cuts = [0, 0.27, 0.44, 0.58, 0.71, 0.83, 1.0]
    low = lambda t, e, a: -18 - 4 * np.sin(t * 17) - 90 * step(t, 0.78, 0.92) - e
    skin(f, b, cuts, grey, [(low, white, "_belly")], rings=[0, 3, 2, 2, 2, 2], seg=16, rings0=9)
    # mouth: a crescent under the head
    j = bite(f, b, lambda y: -0.085, 1.20, 11, white, mouth=(150, 66, 72), lip_r=0.016, high=0.05, arch=0.03, narrow=0.94)
    f.add("Teeth", join(j.row(True, 14, lambda s: 0.060, tilt=0.1, drop=0.008), j.row(False, 12, lambda s: 0.05, tilt=0.1, drop=0.008)), (250, 248, 238))
    # the hammer: a lens across the whole head, notched in the middle and twice on each side
    n, m = 23, 11
    x = np.sin(np.linspace(-90, 90, n) * math.pi / 180) * 0.55 + np.linspace(-1, 1, n) * 0.45
    ax = np.abs(x)
    lead = 2.12 - 0.34 * ax ** 2.2 - 0.055 * bell(x, 0, 0.09) - 0.040 * bell(ax, 0.42, 0.08) - 0.03 * bell(ax, 0.74, 0.05)
    trail = 1.32 + 0.24 * step(ax, 0.16, 0.95) - 0.10 * (1 - step(ax, 0.0, 0.35))
    end = np.sqrt(np.maximum(1 - np.maximum((ax - 0.90) / 0.10, 0) ** 2, 0.0004))
    half, mid = (lead - trail) / 2 * (0.55 + 0.45 * end), (lead + trail) / 2
    th = (0.075 + 0.085 * bell(ax, 0, 0.36) + 0.018 * bell(ax, 0.93, 0.10)) * end
    a = np.linspace(0, TAU, m, endpoint=False)
    G = np.array([[(x[i] * 1.02, mid[i] + math.copysign(abs(math.cos(q)) ** 0.8, math.cos(q)) * half[i], 0.045 - 0.05 * ax[i] ** 2 + math.sin(q) * th[i] * (1 + 0.25 * math.cos(q)) * (1 if math.sin(q) > 0 else 1 - 0.55 * bell(ax[i], 0, 0.30))) for q in a] for i in range(n)])
    v = G.reshape(-1, 3)
    fs = grid_faces(n, m, True)
    fs = np.concatenate([fs, [(i0 + 0, i0 + i, i0 + i + 1) for i0 in (0, (n - 1) * m) for i in range(1, m - 1)]])
    ham = Geo(v, smooth(v, fs, np.repeat(np.stack([x * 1.0, mid, 0.045 - 0.05 * ax ** 2], 1), m, 0)), fs)
    top, bot = cut_geo(ham, lambda X, Y, Z: Z - 0.028 + 0.05 * X ** 2)
    f.add("Head", top, grey), f.add("Head_belly", bot, white)
    oculus(f, (1.0, 1.665, 0.0), (1, 0.16, 0.10), 0.088, (206, 182, 104), grey, pupil=30, bulge=0.8, tall=1.25)
    f.add("Head_nostril", both(tube(curve([(0.70, 1.945, -0.012), (0.78, 1.90, -0.015), (0.85, 1.835, -0.018)], 5), [0.006, 0.014, 0.016, 0.014, 0.005], 5)), dark)
    gills(f, b, cuts, [0.200, 0.219, 0.238, 0.257, 0.276], -24, 22, dark, w=0.012, slant=0.006)
    # a tall sickle on the back, and everything else small
    f.add("Spine1_1_fin", upfin(b, 0.60, [(0, 0), (0.45, 0.20), (0.85, 0.44), (1.12, 0.70)], [(0, 0.62), (0.32, 0.56), (0.70, 0.62), (1.10, 0.76)], 0.055, n=10), grey)
    wing(f, b, "Fin_pectoral", 0.86, -34, (0.90, -0.34, -0.36), (0, -1, 0), [(0, 0), (0.42, 0.10), (0.80, 0.34)], [(0, 0.46), (0.30, 0.40), (0.78, 0.44)], 0.042, grey, white, n=8, bow=0.06)
    k = lambda y: b.names[b.seg(cuts, b.t_of(y))]
    f.add(k(-1.12), upfin(b, -1.02, [(0, 0), (0.17, 0.11), (0.24, 0.20)], [(0, 0.20), (0.08, 0.24), (0.22, 0.40)], 0.024, n=6), grey)
    f.add(k(-1.12), upfin(b, -0.98, [(0, 0), (0.18, 0.12), (0.27, 0.24)], [(0, 0.26), (0.10, 0.26), (0.26, 0.36)], 0.024, deg=270, n=6), grey)
    f.add(k(-0.52), both(join(*blade(b.pt(b.t_of(-0.40), -48) * V(1, 1, 1), (0.6, -0.2, -0.75), DN, [(0, 0), (0.16, 0.10), (0.25, 0.20)], [(0, 0.24), (0.12, 0.24), (0.24, 0.27)], 0.024, n=6))), grey)
    f.add(b.names[-1], join(*blade(b.c(0.865), (0, -0.56, 0.83), (0, -0.83, -0.56), [(0, -0.05), (0.50, -0.07), (1.00, 0.0), (1.32, 0.14)], [(0, 0.26), (0.36, 0.17), (0.92, 0.17), (1.02, 0.27), (1.32, 0.18)], 0.045, n=13, root=0.02, fair=1.0)), grey)
    f.add(b.names[-1], join(*blade(b.c(0.865), (0, -0.42, -0.90), (0, -0.90, 0.42), [(0, -0.08), (0.34, 0.02), (0.62, 0.16)], [(0, 0.28), (0.18, 0.22), (0.61, 0.19)], 0.04, n=8, root=0.05, fair=1.1)), grey)
    # dusky tips under the side fins, the mark of the scalloped hammerhead
    tip = mix(grey, dark, 0.85)
    for sd in "RL":
        recut(f, f"Fin_pectoral_low_{sd}", lambda x, y, z: np.abs(x) - 0.80 + 0.06 * np.sin(y * 9), f"Fin_pectoral_tip_{sd}", tip)


# ------------------------------------------------------------------------------- Epic: Tiger Shark
@fish("Tiger Shark", "Epic", cam=-54, tilt=12)
def tiger_shark(f):
    grey, white, dark = (122, 128, 144), (230, 232, 238), (42, 42, 48)
    b = Skin([(0, 2.10, 0.02), (0, 1.55, 0.03), (0, 0.80, 0.02), (0, -0.20, 0.02), (0, -1.10, 0.02), (0, -1.65, 0.07), (0, -2.00, 0.34), (0, -2.26, 0.74)],
             [(0, 0.42, 0.15, 0.20), (0.05, 0.49, 0.215, 0.27), (0.14, 0.545, 0.33, 0.40), (0.24, 0.56, 0.465, 0.50), (0.36, 0.53, 0.55, 0.52), (0.50, 0.42, 0.44, 0.42), (0.64, 0.27, 0.30, 0.27), (0.76, 0.145, 0.17, 0.155), (0.86, 0.085, 0.10, 0.09), (1, 0.02, 0.03, 0.03)],
             nose=0.075, tail=0.03, sq=[(0, 0.75, 0.75), (0.2, 0.92, 0.85), (0.5, 1, 0.9), (0.8, 1, 1), (1, 1, 1)], mods=[(0.115, 42, 0.035, 20, 0.022), (0.77, 0, 0.06, 14, 0.035)])
    cuts = [0, 0.29, 0.44, 0.58, 0.71, 0.84, 1.0]
    low = lambda t, e, a: -12 - 5 * np.sin(t * 21 + 1) + 6 * bell(t, 0, 0.12) - 90 * step(t, 0.76, 0.90) - e
    skin(f, b, cuts, grey, [(low, white, "_belly")], rings=[0, 3, 2, 2, 2, 2], seg=18, rings0=10)
    j = bite(f, b, lambda y: -0.155 + 0.05 * (y - 1.3), 1.24, 17, white, mouth=(150, 58, 66), lip_r=0.020, high=0.10, chin=0.03)
    f.add("Teeth", join(j.row(True, 20, lambda s: 0.115 - 0.05 * abs(2 * s - 1), w=0.62, tilt=0.05, hook=0.18, drop=0.012, inner=0.012, ends=(0.11, 0.89)), j.row(False, 18, lambda s: 0.095 - 0.04 * abs(2 * s - 1), w=0.62, tilt=0.05, hook=0.18, drop=0.012, inner=0.012, ends=(0.11, 0.89))), (250, 248, 238))
    eye_on(f, b, 0.118, 24, 0.098, (92, 96, 70), grey, fwd=0.35, pupil=33, bulge=0.6)
    f.add("Head_nostril", both(tube(curve([b.pt(0.026, -26), b.pt(0.036, -22), b.pt(0.048, -30)], 5), [0.008, 0.018, 0.020, 0.016, 0.006], 5)), dark)
    gills(f, b, cuts, [0.226, 0.243, 0.260, 0.277, 0.294], -26, 26, dark, w=0.014, slant=0.006)
    # the bars that give it its name: wide on the back, running out down the flank, broken low down
    r = random.Random(4)
    bar = mix(dark, grey, 0.16)
    for i, t in enumerate(np.linspace(0.325, 0.82, 12)):
        g = 1 - 0.40 * i / 12
        w = [0.050 * g, 0.066 * g * r.uniform(0.8, 1.15), 0.034 * g * r.uniform(0.6, 1.3), 0.038 * g * r.uniform(0.7, 1.2), 0.004]
        strip(f, b, cuts, [(t + 0.004, 91), (t + r.uniform(-0.007, 0.007), 60), (t - 0.010, 32), (t - 0.002 + r.uniform(-0.007, 0.007), (4, -7, 12)[i % 3])], w, bar, "stripe", n=6, lift=0.013, across=3)
        if i < 10 and i % 2 == 0:
            strip(f, b, cuts, [(t + 0.021, 36), (t + 0.016, 18), (t + 0.022, 0)], [0.004, 0.028 * g, 0.022 * g, 0.003], bar, "stripe", n=5, lift=0.012)
    seg = lambda y: b.names[b.seg(cuts, b.t_of(y))]
    f.add("Spine1_1_fin", upfin(b, 0.66, [(0, 0), (0.34, 0.22), (0.62, 0.46), (0.74, 0.62)], [(0, 0.68), (0.20, 0.62), (0.50, 0.64), (0.73, 0.70)], 0.06, n=9), grey)
    wing(f, b, "Fin_pectoral", 0.92, -36, (0.92, -0.30, -0.42), (0, -1, 0), [(0, 0), (0.45, 0.12), (0.92, 0.40), (1.02, 0.52)], [(0, 0.58), (0.35, 0.50), (0.80, 0.54), (1.02, 0.60)], 0.052, grey, white, n=8, bow=0.08)
    f.add(seg(-1.05), upfin(b, -0.92, [(0, 0), (0.17, 0.12), (0.25, 0.22)], [(0, 0.26), (0.08, 0.28), (0.23, 0.42)], 0.028, n=6), grey)
    f.add(seg(-1.05), upfin(b, -0.94, [(0, 0), (0.18, 0.12), (0.27, 0.24)], [(0, 0.24), (0.10, 0.25), (0.26, 0.34)], 0.028, deg=270, n=6), grey)
    f.add(seg(-0.45), both(join(*blade(b.pt(b.t_of(-0.34), -50), (0.6, -0.2, -0.75), DN, [(0, 0), (0.18, 0.12), (0.28, 0.24)], [(0, 0.28), (0.13, 0.28), (0.27, 0.32)], 0.028, n=6))), grey)
    f.add(b.names[-1], join(*blade(b.c(0.845), (0, -0.55, 0.835), (0, -0.835, -0.55), [(0, -0.06), (0.60, -0.09), (1.20, 0.0), (1.55, 0.14)], [(0, 0.32), (0.42, 0.20), (1.10, 0.19), (1.20, 0.32), (1.55, 0.19)], 0.055, n=13, root=0.02, fair=1.0)), grey)
    f.add(b.names[-1], join(*blade(b.c(0.845), (0, -0.40, -0.92), (0, -0.92, 0.40), [(0, -0.10), (0.36, 0.03), (0.70, 0.20)], [(0, 0.34), (0.22, 0.26), (0.69, 0.23)], 0.045, n=8, root=0.05, fair=1.1)), grey)


# ------------------------------------------------------------------------------- Epic: Frilled Shark
def collar(b, t, e0, e1, h, n, back=0.80):
    """a gill flap: skin that leaves the body along t and ends h further back, standing a little off it, closed at both ends"""
    e = np.linspace(e0, e1, n)
    k = np.sqrt(np.maximum(1 - np.abs(np.linspace(-1, 1, n)) ** 4, 0.0))
    kt, _ = b.scale(np.full(n, t), e)
    G = np.array([b.at(t + q * h * back * (0.35 + 0.65 * k) / kt, e, 1.0, 0.004 + u * k) for q, u in ((0, 0.0), (0.50, 0.036), (1.0, 0.040))])
    v = G.reshape(-1, 3)
    fs = grid_faces(3, n, False)
    m = smooth(v, fs)
    return Geo(v, m if np.sum(m * np.tile(b.normal(np.full(n, t), e), (3, 1))) > 0 else -m, fs)


def lace(b, t, e0, e1, h0, h1, n, seed=0):
    """the red frill that hangs out from under a flap: a row of soft round lobes, seen from both sides"""
    r = random.Random(seed)
    e = np.linspace(e0, e1, n)
    k = np.sqrt(np.maximum(1 - np.abs(np.linspace(-1, 1, n)) ** 4, 0.0))
    kt, _ = b.scale(np.full(n, t), e)
    j = np.array([(0.42, 0.98, 1.0)[i % 3] * r.uniform(0.92, 1.08) for i in range(n)])
    wob = np.array([(0.008, 0.026, 0.016)[i % 3] for i in range(n)])
    A = b.at(t + h0 * (0.35 + 0.65 * k) / kt, e, 1.0, 0.004 + 0.026 * k)
    B = b.at(t + (h0 * (0.35 + 0.65 * k) + (h1 - h0) * j * k) / kt, e, 1.0, 0.004 + (0.024 + wob) * k)
    v = np.concatenate([A, B])
    fs = grid_faces(2, n, False)
    m = smooth(v, fs)
    m = m if np.sum(m * np.tile(b.normal(np.full(n, t), e), (2, 1))) > 0 else -m
    return join(Geo(v, m, fs), Geo(v - m * 0.006, -m, fs))


@fish("Frilled Shark", "Epic", cam=-40, tilt=16)
def frilled_shark(f):
    brown, tan, red = (74, 58, 58), (154, 128, 112), (255, 96, 96)
    b = Skin([(0, 2.10, 0.52), (0, 1.62, 0.50), (0, 1.12, 0.32), (0, 0.50, 0.00), (0, -0.20, -0.14), (0, -0.90, 0.02), (0, -1.60, 0.26), (0, -2.25, 0.28), (0, -2.75, 0.52)],
             [(0, 0.19, 0.08, 0.08), (0.05, 0.27, 0.155, 0.145), (0.10, 0.295, 0.20, 0.19), (0.18, 0.285, 0.235, 0.235), (0.28, 0.275, 0.27, 0.265), (0.42, 0.27, 0.295, 0.295), (0.56, 0.23, 0.275, 0.265), (0.70, 0.155, 0.205, 0.195), (0.84, 0.08, 0.13, 0.125), (1, 0.02, 0.04, 0.04)],
             nose=0.045, tail=0.03, sq=[(0, 0.8, 0.8), (0.2, 1, 0.9), (1, 1, 1)], mods=[(0.052, 36, 0.022, 20, 0.018)])
    cuts = [0, 0.262, 0.35, 0.44, 0.53, 0.62, 0.71, 0.80, 0.89, 1.0]
    low = lambda t, e, a: -44 + 5 * np.sin(t * 31) - 46 * step(t, 0.55, 0.8) - e
    skin(f, b, cuts, brown, [(low, tan, "_belly")], rings=2, seg=14, rings0=11)
    j = bite(f, b, lambda y: 0.49, 1.52, 27, brown, mouth=(196, 104, 108), lip_r=0.016, lip_piece="Head", high=0.08, chin=0.02, short=0.96, m=13)
    # rows of three-pointed needles, white against the dark skin
    r = random.Random(3)
    tr = []
    for up, L in ((True, j.U), (False, j.Lw)):
        C = along(L, 101)
        c = C.mean(0)
        u = V(0, 0, -1) if up else j.M[:3, :3] @ V(0, 0, 1)
        for ring, m in ((0.0, 11), (0.045, 6)):
            for i in range(m):
                q = int(6 + 88 * (i + 0.5) / m)
                a = unit(C[q + 2] - C[q - 2])
                o = unit((C[q] - c) * V(1, 1, 0))
                p = C[q] - o * (0.006 + ring) + u * 0.006
                d = unit(u - o * 0.25)
                for sd in (-1, 0, 1):
                    ln = 0.078 if sd == 0 else 0.056
                    tr.append(flat([p + a * (sd * 0.017 + 0.010), p + a * (sd * 0.017 - 0.010), p - o * 0.014 + a * sd * 0.017, p + d * ln + a * sd * 0.030], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], centre=p + d * 0.02))
    f.add("Teeth", join(*tr), (252, 250, 244))
    eye_on(f, b, 0.066, 26, 0.082, (124, 150, 104), brown, fwd=0.2, pupil=30, tall=0.8, wide=1.2, bulge=0.6)
    f.add("Head_nostril", both(ell(b.pt(0.022, 24), (0.018, 0.026, 0.012), 6, 4)), (30, 22, 24))
    # six ruffled gills; the first one runs right round the throat
    for i, t in enumerate(np.linspace(0.126, 0.234, 6)):
        top = 60 - 4 * i
        for e0, e1 in ([(-180 - top, top)] if i == 0 else [(-76, top), (180 - top, 256)]):
            f.add("Head_frill", lace(b, t, e0, e1, 0.070, 0.158, 31 if i == 0 else 15, seed=i), red)
            f.add("Head", collar(b, t, e0, e1, 0.108, 15 if i == 0 else 7), brown)
    seg = lambda y: b.names[b.seg(cuts, b.t_of(y))]
    side(f, "Fin_pectoral", join(*blade(b.pt(b.t_of(0.52), -42), (0.86, -0.40, -0.34), DN, [(0, 0), (0.26, 0.05), (0.42, 0.18)], [(0, 0.26), (0.24, 0.32), (0.42, 0.24)], 0.028, n=7)), brown)
    f.add(seg(-0.95), both(join(*blade(b.pt(b.t_of(-0.80), -58), (0.62, -0.34, -0.7), DN, [(0, 0), (0.20, 0.08), (0.30, 0.22)], [(0, 0.34), (0.18, 0.36), (0.30, 0.28)], 0.024, n=6))), brown)
    f.add(seg(-1.72), upfin(b, -1.46, [(0, 0), (0.16, 0.16), (0.24, 0.32)], [(0, 0.46), (0.12, 0.50), (0.24, 0.42)], 0.026, n=7), brown)
    f.add(seg(-1.62), upfin(b, -1.30, [(0, 0), (0.18, 0.16), (0.30, 0.40)], [(0, 0.70), (0.16, 0.74), (0.30, 0.54)], 0.026, deg=270, n=7), brown)
    f.add(b.names[-1], join(*blade(b.c(0.86), (0, -0.93, 0.36), (0, -0.36, -0.93), [(0, -0.10), (0.55, -0.12), (0.98, -0.05), (1.12, 0.04)], [(0, 0.12), (0.30, 0.34), (0.62, 0.28), (0.95, 0.17), (1.12, 0.06)], 0.028, n=10, root=0.02, fair=1.0)), brown)


# ------------------------------------------------------------------------------- Epic: Sawfish
@fish("Sawfish", "Epic", cam=-40, tilt=32)
def sawfish(f):
    sand, cream, dark = (176, 160, 128), (240, 230, 208), (90, 74, 48)
    b = Skin([(0, 1.30, 0.00), (0, 0.70, 0.02), (0, 0.00, 0.06), (0, -0.80, 0.05), (0, -1.60, 0.03), (0, -2.20, 0.10), (0, -2.60, 0.36)],
             [(0, 0.17, 0.05, 0.05), (0.06, 0.26, 0.10, 0.08), (0.15, 0.36, 0.17, 0.12), (0.28, 0.42, 0.27, 0.17), (0.42, 0.37, 0.31, 0.20), (0.56, 0.28, 0.265, 0.20), (0.70, 0.19, 0.195, 0.165), (0.82, 0.12, 0.13, 0.12), (0.92, 0.065, 0.08, 0.08), (1, 0.02, 0.03, 0.03)],
             nose=0.03, tail=0.03, sq=[(0, 1.0, 0.7), (0.3, 1.15, 0.6), (0.6, 1.1, 0.75), (1, 1, 1)], mods=[(0.135, 52, 0.035, 14, 0.035)])
    cuts = [0, 0.30, 0.44, 0.57, 0.69, 0.81, 1.0]
    low = lambda t, e, a: -22 - 70 * step(t, 0.8, 0.95) - e
    dusk = mix(sand, dark, 0.34)
    over = lambda t, e, a: e - 44 + 7 * np.sin(t * 23) + 4 * np.sin(t * 51 + 2) + 22 * step(-t, -0.12, 0.0) + 14 * step(t, 0.75, 0.95)
    skin(f, b, cuts, sand, [(low, cream, "_belly"), (over, dusk, "_back")], rings=3, seg=20, rings0=9)
    # the saw: a long flat blade with a ridge along each edge and pairs of teeth, wider apart toward the root
    y = np.linspace(1.12, 3.02, 12)
    s = np.linspace(0, 1, 12)
    w = 0.190 - 0.070 * s
    w[-2:] = [0.108, 0.055]
    sec = [(-1, 0.0), (-0.86, 0.032), (-0.45, 0.022), (0, 0.030), (0.45, 0.022), (0.86, 0.032), (1, 0.0)]
    for sg, col, nm in ((1, dusk, "Snout"), (-1, cream, "Snout_belly")):
        G = np.array([[(u * w[i], y[i], sg * (h * (1 - 0.35 * s[i]) + 0.003) + 0.0) for u, h in sec] for i in range(12)]).reshape(-1, 3)
        fs = grid_faces(12, 7, False)
        m = smooth(G, fs)
        m = m if m[:, 2].sum() * sg > 0 else -m
        end = len(G) - 7
        f.add(nm, Geo(G, m, np.concatenate([fs, [(end, end + i, end + i + 1) for i in range(1, 6)]])), col)
    tt = []
    for i in range(19):
        q = (i / 18) ** 0.90
        yy = 1.36 + 1.58 * q
        ww = float(np.interp(yy, y, w))
        ln = 0.185 - 0.050 * q
        c = V(ww - 0.03, yy, 0.0)
        d = unit(V(1, 0.10, 0))
        tt.append(flat([c + V(0, 0.032, 0), c + V(0, 0, 0.020), c - V(0, 0.032, 0), c - V(0, 0, 0.020), c + d * (ln + 0.03)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], centre=c + d * 0.05))
    f.add("Teeth", both(join(*tt)), (246, 238, 218))
    eye_on(f, b, 0.115, 50, 0.066, (214, 172, 70), sand, fwd=0.1, pupil=26, tall=0.75, wide=1.2, bulge=0.75, sink=-0.05)
    f.add("Head_dark", both(ell(b.pt(0.165, 48), (0.040, 0.062, 0.022), 8, 5)), dark)  # the breathing hole behind the eye
    strip(f, b, cuts, [(0.165, -90), (0.160, -62), (0.172, -34)], [0.012, 0.012, 0.005], (170, 130, 116), "dark", n=7)
    for t in (0.235, 0.252, 0.269, 0.286):
        strip(f, b, cuts, [(t, -44), (t + 0.004, -36), (t, -28)], [0.003, 0.010, 0.003], (170, 130, 116), "dark", n=4, own=0)
    # wide low fins like a ray, two tall ones on the back
    t = b.t_of(0.36)
    a, c = blade(b.pt(t, -6) + V(-0.10, 0.12, -0.02), (1, -0.18, -0.10), DN, [(0, 0), (0.34, 0.20), (0.70, 0.52), (0.84, 0.70)], [(0, 0.80), (0.34, 0.84), (0.66, 0.86), (0.84, 0.76)], 0.055, n=9, fair=1.5, root=0.06)
    side(f, "Fin_pectoral", a, sand), side(f, "Fin_pectoral_low", c, cream)
    seg = lambda q: b.names[b.seg(cuts, b.t_of(q))]
    t = b.t_of(-0.62)
    f.add(seg(-0.75), both(join(*blade(b.pt(t, -14) + V(-0.05, 0.05, 0), (1, -0.30, -0.18), DN, [(0, 0), (0.18, 0.12), (0.36, 0.32)], [(0, 0.40), (0.18, 0.44), (0.36, 0.40)], 0.030, n=6))), sand)
    f.add("Spine1_1_back", upfin(b, -0.42, [(0, 0), (0.32, 0.17), (0.56, 0.36), (0.66, 0.48)], [(0, 0.42), (0.24, 0.42), (0.50, 0.50), (0.65, 0.56)], 0.042, n=8), dusk)
    f.add("Spine1_3_back", upfin(b, -1.40, [(0, 0), (0.28, 0.17), (0.50, 0.34), (0.58, 0.44)], [(0, 0.38), (0.22, 0.38), (0.45, 0.46), (0.57, 0.51)], 0.036, n=8), dusk)
    f.add(b.names[-1], join(*blade(b.c(0.865), (0, -0.68, 0.73), (0, -0.73, -0.68), [(0, -0.09), (0.40, -0.10), (0.76, -0.02), (0.94, 0.08)], [(0, 0.34), (0.30, 0.34), (0.70, 0.26), (0.94, 0.15)], 0.040, n=10, root=0.02, fair=1.0)), sand)
    f.add(b.names[-1], join(*blade(b.c(0.865), (0, -0.60, -0.80), (0, -0.80, 0.60), [(0, -0.08), (0.20, 0.03), (0.36, 0.14)], [(0, 0.26), (0.18, 0.24), (0.36, 0.20)], 0.032, n=6, root=0.04, fair=1.0)), sand)


# ------------------------------------------------------------------------------- Legendary: Ghost Shark
@fish("Ghost Shark", "Legendary", cam=-48, tilt=20)
def ghost_shark(f):
    pearl, white, cyan = (220, 230, 240), (255, 255, 255), (128, 224, 255)
    blue, deep, glow = mix(cyan, (120, 160, 200), 0.55), (74, 112, 150), (83, 224, 255)
    b = Skin([(0, 1.62, -0.02), (0, 1.25, 0.05), (0, 0.65, 0.07), (0, 0.00, 0.02), (0, -0.75, -0.02), (0, -1.50, 0.02), (0, -2.25, 0.16), (0, -3.00, 0.46), (0, -3.55, 0.92)],
             [(0, 0.17, 0.15, 0.14), (0.035, 0.27, 0.26, 0.24), (0.08, 0.34, 0.36, 0.33), (0.15, 0.39, 0.43, 0.40), (0.23, 0.36, 0.42, 0.38), (0.33, 0.28, 0.34, 0.31), (0.45, 0.19, 0.235, 0.21), (0.58, 0.115, 0.145, 0.13), (0.72, 0.062, 0.08, 0.07), (0.86, 0.030, 0.036, 0.034), (1, 0.012, 0.012, 0.012)],
             nose=0.035, tail=0.0, mods=[(0.105, 14, 0.022, 26, -0.030), (0.040, 0, 0.022, 30, 0.02)])
    cuts = [0, 0.245, 0.35, 0.45, 0.55, 0.65, 0.77, 1.0]
    # clouded saddles over the back, like watered silk
    cloud = lambda t, e, a: np.sin(t * 58 + 1.5 * np.sin(np.radians(e) * 2.2)) + 0.9 * np.sin(np.radians(e) * 3.1 + t * 21) + 0.012 * e - 1.05 - 3 * (t < 0.17)
    skin(f, b, cuts, pearl, [(cloud, blue, "_cloud")], rings=[0, 3, 3, 3, 2, 2, 3], seg=18, rings0=14, fine=("_cloud",))
    j = bite(f, b, lambda y: -0.185, 1.20, 14, pearl, mouth=(120, 74, 104), lip_r=0.018, lip_piece="Head", high=0.05, arch=0.02, short=0.97, names=("Head",))
    f.add("Teeth", join(j.row(True, 4, lambda s: 0.055, w=1.0, th=0.3, tilt=0.0, ends=(0.32, 0.68)), j.row(False, 4, lambda s: 0.045, w=1.0, th=0.3, tilt=0.0, ends=(0.34, 0.66))), (240, 244, 232))
    eye_on(f, b, 0.108, 20, 0.158, glow, pearl, fwd=0.25, pupil=30, bulge=0.62, glow=True, ball=(20, 40, 66), iris_deg=58)
    f.add("Head_nostril", both(ell(b.pt(0.020, -34), (0.020, 0.022, 0.014), 7, 4)), deep)
    # the sewn seams of its face: open canals that sense other animals
    lines = [[(0.012, 40), (0.045, 58), (0.095, 56), (0.150, 46), (0.225, 30)], [(0.018, 6), (0.042, 12), (0.066, -4), (0.092, -24), (0.135, -28), (0.172, -8), (0.200, 24)],
             [(0.024, -18), (0.048, -34), (0.080, -46), (0.110, -52)], [(0.045, 58), (0.050, 78), (0.052, 90)]]
    for ln in lines:
        strip(f, b, cuts, ln, [0.004, 0.012, 0.012, 0.012, 0.004], deep, "seam", n=10, lift=0.008, own=0)
    r = random.Random(5)
    pts = [(0.01 + 0.085 * r.random() ** 0.7, r.uniform(-34, 74), r.uniform(0.009, 0.016)) for _ in range(16)]
    spots(f, b, cuts, pts, deep, "seam", k=5, lift=0.007)
    strip(f, b, cuts, [(0.225, 30), (0.31, 20), (0.40, 22), (0.50, 14)], [0.012, 0.011, 0.009, 0.003], deep, "seam", n=14, lift=0.007)
    strip(f, b, cuts, [(0.196, -52), (0.208, -30), (0.206, -8), (0.194, 8)], [0.006, 0.024, 0.020, 0.005], deep, "seam", n=8, lift=0.012, own=0)  # the one gill cover
    # wings: great soft fans it flies with
    O = b.pt(0.232, -30) + V(-0.04, 0, 0)
    ang = np.linspace(4, 92, 12)
    ln = [1.06, 1.18, 1.23, 1.22, 1.16, 1.08, 0.98, 0.87, 0.76, 0.64, 0.52, 0.40]
    A, B = unit(V(0.93, 0.10, 0.36)), V(0.10, -1, -0.10)
    i, o = fan(O, A, B, ang, ln, width=0.34, bend=(0.02, 0, 0.18), curl=-0.10, th=0.024, notch=0.99, vs=4, split=0.74)
    side(f, "Fin_pectoral", i, pearl), side(f, "Fin_pectoral_edge", o, cyan, "t25")
    O = b.pt(0.44, -48)
    i, o = fan(O, unit(V(0.72, -0.30, -0.55)), V(0.05, -1, -0.15), np.linspace(0, 78, 6), [0.46, 0.50, 0.48, 0.42, 0.36, 0.28], width=0.16, th=0.016, notch=0.98, vs=3, split=0.70)
    nm = b.names[b.seg(cuts, 0.45)]
    f.add(nm, both(i), pearl), f.add(nm + "_edge", both(o), cyan, "t25")
    # a venom spine and the sail behind it, then a long low fin all the way down the tail
    p = b.pt(0.225, 90)
    f.add("Spine1_0_spine", tube(curve([p + V(0, 0.02, -0.06), p + V(0, -0.10, 0.42), p + V(0, -0.36, 0.86)], 7), [0.034, 0.030, 0.025, 0.020, 0.014, 0.009, 0.003], 7), white)
    rays = [(p + V(0, -0.03 - 0.10 * k, -0.05), p + V(0, -0.32 - 0.105 * k, 0.80 - 0.135 * k), p + V(0, -0.14 - 0.105 * k, 0.40 - 0.05 * k)) for k in range(6)]
    i, o = fin(rays, (1, 0, 0), th=0.016, notch=0.98, vs=3, split=0.72)
    f.add("Spine1_0_fin", i, pearl), f.add("Spine1_0_edge", o, cyan, "t25")
    h = lambda t: 0.17 * step(t, 0.36, 0.42) * (1 - 0.75 * step(t, 0.5, 0.95)) * (1 - 0.6 * bell(t, 0.60, 0.018)) + 0.012
    for k in range(1, len(cuts) - 1):
        a, c = max(cuts[k], 0.355), min(cuts[k + 1], 0.97)
        if c - a < 0.02:
            continue
        for deg, lo in ((90, 0.355), (270, 0.62)):
            if c > lo + 0.02:
                q = finrow(b, max(a, lo), c, 5, lambda x: h(max(a, lo) + (c - max(a, lo)) * x) * (1 if deg == 90 else 0.7), 38, deg=deg, sink=0.02)
                f.add(f"{b.names[k]}_edge", fin(q, (1, 0, 0), th=0.010, notch=0.95, vs=2), cyan, "t25")


# ------------------------------------------------------------------------------- Legendary: Whale Shark
@fish("Whale Shark", "Legendary", cam=-46, tilt=24)
def whale_shark(f):
    navy, white, pale = (42, 74, 112), (240, 244, 255), (220, 232, 255)
    ridges = (10, 33, 57)
    b = Skin([(0, 2.10, 0.02), (0, 1.40, 0.04), (0, 0.60, 0.06), (0, -0.30, 0.04), (0, -1.15, 0.04), (0, -1.75, 0.10), (0, -2.12, 0.40), (0, -2.36, 0.80)],
             [(0, 0.60, 0.17, 0.19), (0.04, 0.66, 0.24, 0.27), (0.12, 0.69, 0.33, 0.37), (0.22, 0.68, 0.44, 0.45), (0.34, 0.63, 0.53, 0.48), (0.46, 0.53, 0.52, 0.45), (0.58, 0.39, 0.40, 0.36), (0.70, 0.25, 0.27, 0.25), (0.80, 0.145, 0.165, 0.16), (0.88, 0.085, 0.10, 0.10), (1, 0.02, 0.03, 0.03)],
             nose=0.045, tail=0.03, sq=[(0, 0.62, 0.62), (0.15, 0.80, 0.72), (0.4, 1.0, 0.8), (0.8, 1, 1), (1, 1, 1)],
             mods=[(0.50, e, 0.24, 4.5, 0.034) for e in ridges] + [(0.78, 2, 0.07, 14, 0.035)])
    cuts = [0, 0.27, 0.41, 0.54, 0.67, 0.80, 1.0]
    low = lambda t, e, a: -20 + 5 * bell(t, 0, 0.08) - 75 * step(t, 0.74, 0.90) - e
    half = [-90, -58, -34, -14, 3, 10, 17, 26, 33, 40, 50, 57, 64]
    skin(f, b, cuts, navy, [(low, white, "_belly")], rings=[0, 2, 2, 2, 2, 3], rings0=11, angs=half + [90] + [180 - x for x in half[::-1]])
    # a mouth as wide as the head, right at the front
    j = bite(f, b, lambda y: -0.005, 1.74, 22, white, mouth=(58, 40, 62), lip_r=0.030, high=0.14, arch=0.03, narrow=0.985, short=0.98, chin=0.0, ring=0.7, deep=0.0, m=17)
    f.add("Head", stick(along(j.U, 17) + V(0, 0, 0.012), np.interp(np.linspace(0, 1, 17), [0, 0.08, 0.92, 1], [0.3, 1, 1, 0.3]) * 0.034, 5), navy)
    f.add("Mouth_pads", join(*[ell((x, y, z), (0.16, 0.05, 0.05), 6, 3).xf(j.M) for x, y, z in ((-0.30, 0.02, 0.03), (0.0, 0.05, 0.02), (0.30, 0.02, 0.03))]), (176, 150, 172))
    eye_on(f, b, 0.102, -9, 0.062, (120, 132, 150), navy, fwd=0.2, pupil=32, bulge=0.7)
    f.add("Head_nostril", both(ell(b.pt(0.012, 14), (0.030, 0.018, 0.014), 7, 4)), (16, 26, 46))
    gills(f, b, cuts, [0.212, 0.231, 0.250, 0.269, 0.288], -30, 26, (14, 28, 52), w=0.017, slant=0.004, n=6)
    # the pattern: small stars crowding the head, then bars and rows of spots by turns, in the lanes between the ridges
    r = random.Random(11)
    dots = []
    tries = 0
    while len(dots) < 40 and tries < 6000:
        tries += 1
        t, e = 0.012 + 0.245 * r.random(), r.uniform(-14, 88)
        p = b.pt(t, e)
        if (0.198 < t and e < 32) or np.linalg.norm(p - b.pt(0.088, -8)) < 0.13 or (t < 0.06 and e < 24):
            continue
        q = r.uniform(0.018, 0.028) * (0.8 + 1.2 * t)
        if all(np.linalg.norm(p - z) > 0.092 for z, *_ in dots):
            dots.append((p, t, e, q))
    spots(f, b, cuts, [(t, e, q) for _, t, e, q in dots], white, "spot", k=6, lift=0.008)
    lanes = [(-14, 5), (15, 28), (38, 52), (62, 84)]
    ts = np.linspace(0.318, 0.850, 15)
    for i, t in enumerate(ts):
        g = 1 - 0.45 * i / 16
        for k, (a, c) in enumerate(lanes):
            if t > 0.72 and k == 0:
                continue
            if i % 2 == 0:
                strip(f, b, cuts, [(t, a), (t + 0.002, (a + c) / 2), (t, c)], [0.016 * g, 0.022 * g, 0.016 * g], pale, "spot", n=3, lift=0.014)
            else:
                z = [(a + c) / 2] if k in (1, 2) else [a + (c - a) * 0.25, a + (c - a) * 0.78]
                spots(f, b, cuts, [(t, q, 0.043 * g) for q in z], white, "spot", k=7, lift=0.015)
    seg = lambda y: b.names[b.seg(cuts, b.t_of(y))]
    f.add("Spine1_2_fin", upfin(b, -0.12, [(0, 0), (0.30, 0.20), (0.58, 0.42), (0.74, 0.58)], [(0, 0.66), (0.20, 0.60), (0.50, 0.62), (0.73, 0.68)], 0.065, n=9), navy)
    a, c = blade(b.pt(0.292, -34) + V(-0.03, 0, 0), (0.92, -0.34, -0.20), DN, [(0, 0), (0.45, 0.10), (0.95, 0.40), (1.22, 0.66)], [(0, 0.60), (0.35, 0.52), (0.85, 0.62), (1.22, 0.76)], 0.065, n=10, bow=0.10)
    side(f, "Fin_pectoral", a, navy), side(f, "Fin_pectoral_low", c, white)
    # spots on the fins, laid on their upper side
    pts = []
    for u in np.linspace(0.12, 0.86, 8):
        for v in (0.28, 0.52, 0.74)[: 3 if u < 0.6 else 2]:
            pts.append((u + r.uniform(-0.03, 0.03), v))
    f.add("Fin_pectoral_dots_R", on_blade(a, pts, 0.026, 6), white), f.add("Fin_pectoral_dots_L", on_blade(a, pts, 0.026, 6).mirror(), white)
    f.add(seg(-1.12), upfin(b, -1.00, [(0, 0), (0.15, 0.11), (0.24, 0.22)], [(0, 0.24), (0.08, 0.26), (0.23, 0.34)], 0.030, n=6), navy)
    f.add(seg(-1.12), upfin(b, -1.02, [(0, 0), (0.15, 0.11), (0.24, 0.22)], [(0, 0.22), (0.08, 0.24), (0.23, 0.32)], 0.030, deg=270, n=6), navy)
    f.add(seg(-0.6), both(join(*blade(b.pt(b.t_of(-0.5), -46), (0.62, -0.25, -0.72), DN, [(0, 0), (0.18, 0.12), (0.28, 0.24)], [(0, 0.28), (0.13, 0.28), (0.27, 0.32)], 0.030, n=6))), navy)
    up = blade(b.c(0.86), (0, -0.55, 0.835), (0, -0.835, -0.55), [(0, -0.10), (0.60, -0.12), (1.15, -0.03), (1.46, 0.10)], [(0, 0.40), (0.42, 0.30), (1.00, 0.24), (1.46, 0.16)], 0.065, n=11, root=0.02, fair=1.0)
    lo = blade(b.c(0.86), (0, -0.46, -0.89), (0, -0.89, 0.46), [(0, -0.12), (0.45, 0.02), (0.86, 0.22)], [(0, 0.40), (0.30, 0.30), (0.85, 0.27)], 0.052, n=8, root=0.05, fair=1.1)
    f.add(b.names[-1], join(*up, *lo), navy)
    f.add(b.names[-1] + "_spot", join(*[on_blade(g, [(0.30, 0.5), (0.42, 0.32), (0.52, 0.64), (0.64, 0.42), (0.78, 0.5)], 0.030, 6) for g in up], *[on_blade(g, [(0.34, 0.5), (0.58, 0.45)], 0.028, 6) for g in lo]), white)


# ------------------------------------------------------------------------------- Whales
def flukes(f, b, t, lead, trail, th, top, under=None, bow=-0.10, out=(0.92, -0.38, 0.0), n=10, name=None, edge=None):
    """the flat tail of a whale: two lobes and the notch between them"""
    O = b.c(t)
    bk = b.back(t)
    o = unit(V(out[0], 0, 0) + bk * -out[1] + b.up(t) * out[2])
    a, c = blade(O + V(0.0, 0, 0), o, bk, lead, trail, th, n=n, bow=bow, root=0.03, fair=1.6)
    nm = name or b.names[-1]
    f.add(nm, both(a), top), f.add(nm if under in (None, top) else nm + "_belly", both(c), under or top)
    return a


@fish("Narwhal", "Epic", cam=-54, tilt=17)
def narwhal(f):
    pale, slate, ivory = (200, 212, 225), (120, 130, 155), (255, 250, 230)
    b = Skin([(0, 1.62, 0.08), (0, 1.15, 0.12), (0, 0.50, 0.08), (0, -0.30, 0.00), (0, -1.10, 0.02), (0, -1.75, 0.18), (0, -2.25, 0.46)],
             [(0, 0.20, 0.20, 0.17), (0.05, 0.33, 0.32, 0.27), (0.12, 0.42, 0.40, 0.36), (0.20, 0.45, 0.42, 0.42), (0.34, 0.54, 0.52, 0.53), (0.50, 0.52, 0.51, 0.51), (0.64, 0.39, 0.42, 0.38), (0.78, 0.22, 0.27, 0.24), (0.90, 0.10, 0.15, 0.13), (1, 0.05, 0.07, 0.06)],
             nose=0.05, tail=0.03, mods=[(0.055, 74, 0.05, 30, 0.035), (0.155, 60, 0.03, 60, -0.022)])
    cuts = [0, 0.24, 0.40, 0.54, 0.67, 0.79, 1.0]
    r = random.Random(8)
    ph = [r.uniform(0, 6.28) for _ in range(4)]
    dark = lambda t, e, a: e - 52 + 8 * np.sin(t * 27 + ph[0] + e * 0.03) + 4 * np.sin(t * 43 + ph[1]) - 14 * step(-t, -0.16, -0.05) + 26 * step(t, 0.72, 0.9)
    skin(f, b, cuts, pale, [(dark, slate, "_back")], limb="SpineV1", rings=[0, 3, 3, 3, 3, 3], seg=18, rings0=11, fine=("_back",))
    # leopard spots, crowded high up and thinning out toward the pale belly
    pts, tries = [], 0
    while len(pts) < 84 and tries < 9000:
        tries += 1
        t, e = r.uniform(0.045, 0.86), 58 - 88 * r.random() ** 0.8
        if t < 0.10 and e < 24 or r.random() < (30 - e) / 95 or dark(np.array(t), np.array(e), 0) > 6:
            continue
        p, q = b.pt(t, e), r.uniform(0.020, 0.052)
        if all(np.linalg.norm(p - z[0]) > (q + z[1]) * 1.25 for z in pts):
            pts.append((p, q, t, e))
    spots(f, b, cuts, [(t, e, q, r.uniform(1.0, 1.6), r.uniform(-30, 30)) for _, q, t, e in pts], slate, "back", k=6, lift=0.008, rough=0.18, seed=2)
    # the tusk: one tooth through the upper lip, wound to the left
    n, m = 27, 6
    p0, d = b.pt(0.030, -8) * V(0, 1, 1) + V(-0.075, -0.10, 0.0), unit(V(-0.025, 1, 0.045))
    M = frame(p0, d)
    G = []
    for i in range(n):
        s = i / (n - 1)
        R0 = 0.076 * (1 - s) ** 0.75 + 0.006
        G.append([(math.cos(q + s * 26) * R0 * (1.17 if k % 2 == 0 else 0.80), math.sin(q + s * 26) * R0 * (1.17 if k % 2 == 0 else 0.80), s * 2.05) for k, q in enumerate(np.arange(m) * TAU / m)])
    v = np.array(G).reshape(-1, 3)
    fs = grid_faces(n, m, True)
    f.add("Horn", Geo(v, smooth(v, fs, np.repeat(np.array([(0, 0, i / (n - 1) * 2.05) for i in range(n)]), m, 0)), fs).xf(M), ivory)
    f.add("Head", ell(p0 + d * 0.115, (0.085, 0.05, 0.085), 9, 5), pale)
    line = [(0.022, -24), (0.045, -27), (0.070, -27), (0.092, -24)]
    strip(f, b, cuts, line, [0.004, 0.011, 0.011, 0.009, 0.003], (74, 80, 104), "line", n=8, lift=0.010)
    eye_on(f, b, 0.128, 2, 0.052, (70, 56, 48), pale, fwd=0.2, pupil=34, bulge=0.7)
    wing(f, b, "Fin_pectoral", 0.86, -36, (0.84, -0.42, -0.36), DN, [(0, 0), (0.24, 0.02), (0.46, 0.14), (0.54, 0.26)], [(0, 0.34), (0.22, 0.40), (0.44, 0.40), (0.54, 0.34)], 0.045, slate, slate, n=8, bow=-0.12)
    q = finrow(b, 0.47, 0.72, 9, lambda x: 0.050 * math.sin(math.pi * x) ** 0.7 + 0.002, 10, sink=0.03)
    for k in range(1, 6):  # a low ridge instead of a fin, as in every whale that lives under the ice
        a, c = max(cuts[k], 0.45), min(cuts[k + 1], 0.74)
        if c - a > 0.01:
            f.add(b.names[k] + "_back", fin(finrow(b, a, c, 4, lambda x: 0.055 * math.sin(math.pi * (a + (c - a) * x - 0.45) / 0.29) ** 0.7 + 0.002, 10, sink=0.03), (1, 0, 0), th=0.045, notch=1.0, vs=2, web=1.0), slate)
    flukes(f, b, 0.955, [(0, -0.12), (0.34, 0.02), (0.62, 0.22), (0.72, 0.36)], [(0, 0.16), (0.12, 0.36), (0.40, 0.44), (0.72, 0.42)], 0.048, slate)


@fish("Orca", "Legendary", cam=-52, tilt=11)
def orca(f):
    black, white, grey = (20, 20, 25), (245, 245, 245), (140, 146, 158)
    b = Skin([(0, 2.10, 0.00), (0, 1.60, 0.05), (0, 0.90, 0.06), (0, 0.00, 0.03), (0, -0.90, 0.05), (0, -1.60, 0.16), (0, -2.15, 0.36)],
             [(0, 0.15, 0.10, 0.10), (0.04, 0.26, 0.20, 0.19), (0.10, 0.38, 0.33, 0.32), (0.18, 0.48, 0.44, 0.44), (0.30, 0.56, 0.54, 0.54), (0.44, 0.56, 0.56, 0.55), (0.58, 0.45, 0.48, 0.45), (0.71, 0.30, 0.35, 0.31), (0.84, 0.15, 0.22, 0.19), (0.94, 0.075, 0.12, 0.11), (1, 0.05, 0.05, 0.05)],
             nose=0.05, tail=0.03, mods=[(0.080, 60, 0.035, 40, 0.030), (0.036, 20, 0.018, 60, 0.012)])
    cuts = [0, 0.245, 0.365, 0.485, 0.665, 0.80, 1.0]

    def belly(t, e, a):
        low = np.interp(t, [0, 0.05, 0.12, 0.19, 0.26, 0.33, 0.42, 0.52, 0.60, 0.72, 0.80, 0.84], [-14, -20, -24, -34, -52, -62, -58, -50, -44, -56, -78, -130]) - e
        c = -52 + 74 * step(t, 0.53, 0.72)  # the lobe that sweeps up the flank
        w = np.interp(t, [0.50, 0.56, 0.62, 0.68, 0.735, 0.76], [4, 12, 15, 12, 4, -14])
        return np.maximum(low, w - np.abs(e - c))
    skin(f, b, cuts, black, [(belly, white, "_belly")], limb="SpineV1", rings=[0, 4, 4, 7, 5, 4], seg=26, rings0=16, fine=("_belly",))

    def oval(t0, e0, lt, he, rise, rgb, tag, lift=0.010, seg=22, own=None, egg=0.0, power=2.0):
        """a smooth patch: half length lt (t), half height he (degrees), its axis rising toward the back"""
        q = np.linspace(0, TAU, seg, endpoint=False)
        rows = [0.0, 0.5, 0.86, 1.0]
        cx, sy = np.sign(np.cos(q)) * np.abs(np.cos(q)) ** (2 / power), np.sign(np.sin(q)) * np.abs(np.sin(q)) ** (2 / power)
        tt = np.array([t0 + lt * k * cx for k in rows])
        ee = np.array([e0 + he * k * sy * (1 + egg * cx) + rise * k * cx for k in rows])
        decal(f, b, cuts, tt, ee, np.array([lift, lift, lift, 0.002])[:, None], rgb, tag, wrap=True, own=own)
    oval(0.170, 33, 0.052, 12, 7, white, "mark", own=0, egg=-0.22)
    # the grey saddle just behind the fin: a hook on each side
    # half of it on each side: broad at the back line, hooked and swept toward the tail
    q = np.linspace(0, 1, 13)
    e = 90 - 58 * q
    fr = 0.498 + 0.030 * q + 0.070 * q ** 3
    re_ = 0.640 - 0.050 * np.sin(q * math.pi * 0.9) ** 1.2 - 0.034 * q ** 2 + 0.0 * q
    re_ = np.maximum(re_, fr + 0.001)
    k = np.linspace(0, 1, 5)
    lf = np.array([0.003, 0.012, 0.013, 0.012, 0.003])
    decal(f, b, cuts, fr[:, None] + (re_ - fr)[:, None] * k, np.repeat(e[:, None], 5, 1), np.broadcast_to(lf, (13, 5)), grey, "saddle")
    j = bite(f, b, lambda y: -0.055 - 0.075 * (y - 1.45), 1.40, 16, black, mouth=(196, 96, 108), lip_r=0.016, lip_piece="Head", high=0.07, chin=0.0, short=0.965, narrow=0.95, ring=0.5)
    f.add("Teeth", join(peg_row(j, True, 11, 0.074, a=0.13), peg_row(j, False, 11, 0.070, a=0.13)), (250, 246, 232))
    f.add("Mouth_tongue", tongue(j, 0.13, 0.42, rise=0.045, y0=0.03), (232, 142, 150))
    eye_on(f, b, 0.104, 6, 0.050, (92, 62, 46), black, fwd=0.3, pupil=32, bulge=0.8, sink=-0.05)
    f.add("Head_blow", ell(b.pt(0.118, 90) - V(0, 0, 0.006), (0.045, 0.030, 0.012), 8, 4), (58, 58, 68))
    # the tall straight fin of a bull, and paddles for flippers
    f.add("SpineV1_1_fin", upfin(b, 0.46, [(0, 0), (0.50, 0.17), (0.98, 0.34), (1.26, 0.48)], [(0, 0.66), (0.24, 0.56), (0.72, 0.56), (1.26, 0.58)], 0.075, n=11), black)
    wing(f, b, "Fin_pectoral", 1.08, -32, (0.84, -0.42, -0.40), DN, [(0, 0), (0.30, -0.02), (0.66, 0.10), (0.86, 0.30)], [(0, 0.36), (0.26, 0.48), (0.62, 0.56), (0.86, 0.42)], 0.060, black, black, n=9, bow=0.05)
    flukes(f, b, 0.945, [(0, -0.14), (0.42, 0.04), (0.82, 0.28), (0.98, 0.44)], [(0, 0.20), (0.22, 0.30), (0.62, 0.38), (0.98, 0.50)], 0.055, black, white, bow=-0.12)


@fish("Beluga", "Epic", cam=-54, tilt=16)
def beluga(f):
    white, pure, shade_ = (242, 246, 250), (255, 255, 255), (176, 192, 208)
    b = Skin([(0, 1.92, 0.36), (0, 1.52, 0.40), (0, 1.02, 0.30), (0, 0.30, 0.16), (0, -0.50, 0.12), (0, -1.15, 0.04), (0, -1.72, -0.18), (0, -2.12, -0.46)],
             [(0, 0.13, 0.12, 0.12), (0.045, 0.21, 0.19, 0.17), (0.09, 0.32, 0.33, 0.24), (0.15, 0.39, 0.41, 0.32), (0.21, 0.40, 0.38, 0.37), (0.27, 0.44, 0.41, 0.44), (0.38, 0.57, 0.53, 0.58), (0.52, 0.58, 0.54, 0.59), (0.66, 0.43, 0.42, 0.42), (0.79, 0.24, 0.26, 0.24), (0.91, 0.10, 0.14, 0.13), (1, 0.05, 0.05, 0.05)],
             nose=0.05, tail=0.03, mods=[(0.105, 62, 0.032, 44, 0.085), (0.225, 0, 0.018, 200, -0.018), (0.255, 0, 0.012, 200, 0.012), (0.42, -30, 0.05, 24, 0.018), (0.55, -36, 0.05, 24, 0.018)])
    cuts = [0, 0.245, 0.40, 0.54, 0.67, 0.80, 1.0]
    low = lambda t, e, a: -34 + 5 * np.sin(t * 20) - 60 * step(t, 0.72, 0.9) - e
    skin(f, b, cuts, white, [], limb="SpineV1", rings=[0, 5, 4, 4, 4, 3], seg=24, rings0=17)
    j = bite(f, b, lambda y: 0.315 - 0.02 * (y - 1.6), 1.56, 14, white, mouth=(206, 112, 124), lip_r=0.017, lip_piece="Head", high=0.05, arch=0.02, short=0.97)
    f.add("Mouth_tongue", tongue(j, 0.10, 0.26, rise=0.045, y0=0.0, th=0.03), (240, 160, 168))
    strip(f, b, cuts, [(0.094, -14), (0.104, -8), (0.113, 1)], [0.012, 0.010, 0.003], shade_, "fold", n=6, lift=0.008)
    eye_on(f, b, 0.142, 7, 0.056, (66, 60, 66), white, fwd=0.3, pupil=36, bulge=0.75, sink=-0.02)
    f.add("Head_fold", ell(b.pt(0.178, 90) - V(0, 0, 0.004), (0.055, 0.032, 0.012), 8, 4), shade(shade_, 0.8))
    # soft folds of a skin that is far too big for it
    for t, e0, e1, w in ((0.222, -66, 40, 0.012), (0.246, -52, 16, 0.009), (0.330, -62, -20, 0.011), (0.362, -66, -34, 0.009), (0.50, -58, -18, 0.012), (0.535, -62, -30, 0.009), (0.665, -46, 6, 0.011), (0.70, -40, -8, 0.008)):
        strip(f, b, cuts, [(t, e1), (t + 0.012, (e0 + e1) / 2), (t - 0.004, e0)], [0.002, w, w, 0.002], shade_, "fold", n=8, lift=0.013)
    wing(f, b, "Fin_pectoral", 0.62, -30, (0.74, -0.30, -0.60), DN, [(0, 0), (0.26, -0.03), (0.50, 0.06), (0.62, 0.20)], [(0, 0.36), (0.22, 0.46), (0.48, 0.48), (0.62, 0.34)], 0.055, white, shade_, n=8, bow=-0.16)
    for k in range(1, 6):
        a, c = max(cuts[k], 0.46), min(cuts[k + 1], 0.74)
        if c - a > 0.01:
            f.add(b.names[k] + "_fold", fin(finrow(b, a, c, 4, lambda x: 0.060 * math.sin(math.pi * (a + (c - a) * x - 0.46) / 0.28) ** 0.7 + 0.002, 10, sink=0.03), (1, 0, 0), th=0.050, notch=1.0, vs=2, web=1.0), shade_)
    a = flukes(f, b, 0.95, [(0, -0.12), (0.36, 0.00), (0.68, 0.20), (0.80, 0.36)], [(0, 0.18), (0.16, 0.36), (0.46, 0.46), (0.80, 0.42)], 0.052, white, shade_, bow=0.10)


# ------------------------------------------------------------------------------- Epic: Ocean Sunfish
@fish("Ocean Sunfish", "Epic", cam=-58, tilt=10)
def ocean_sunfish(f):
    silver, pale, slate = (154, 168, 184), (224, 232, 240), (90, 106, 128)
    b = Skin([(0, 1.42, 0.02), (0, 0.80, 0.02), (0, 0.00, 0.00), (0, -0.70, 0.00), (0, -1.12, 0.00)],
             [(0, 0.10, 0.13, 0.13), (0.05, 0.16, 0.25, 0.24), (0.14, 0.25, 0.46, 0.44), (0.28, 0.33, 0.74, 0.70), (0.45, 0.36, 0.97, 0.93), (0.60, 0.32, 1.04, 1.00), (0.75, 0.24, 0.99, 0.95), (0.88, 0.14, 0.86, 0.83), (1, 0.055, 0.74, 0.71)],
             nose=0.03, sq=[(0, 1, 1), (0.3, 1.1, 1.1), (1, 1, 1)], mods=[(0.130, 78, 0.05, 30, 0.055), (0.085, -80, 0.035, 30, 0.045), (0.20, 14, 0.05, 30, 0.02)])
    cuts = [0, 0.80, 1.0]
    r = random.Random(6)
    ph = [r.uniform(0, 6.28) for _ in range(6)]
    low = lambda t, e, a: -4 + 40 * bell(t, 0, 0.18) - 6 * np.sin(t * 13) - 4 * np.sin(t * 29 + 1) - e - 30 * step(t, 0.8, 1.0)
    dark = lambda t, e, a: e - 47 + 9 * np.sin(t * 19 + 2) + 7 * np.sin(t * 31 + e * 0.10) + 22 * step(t, 0.72, 1.0)
    skin(f, b, cuts, silver, [(low, pale, "_belly"), (dark, slate, "_back")], rings=[0, 3], seg=26, rings0=17, pack=1.3, fine=("_belly", "_back"))
    # clouds and flecks, as on frosted steel
    pts, tries = [], 0
    while len(pts) < 40 and tries < 5000:
        tries += 1
        t, e = r.uniform(0.20, 0.93), r.uniform(-8, 84)
        q = r.uniform(0.022, 0.058)
        p = b.pt(t, e)
        if np.linalg.norm(p - b.pt(0.40, -2)) > 0.24 and all(np.linalg.norm(p - z[0]) > (q + z[1]) * 1.35 for z in pts):
            pts.append((p, q, t, e))
    spots(f, b, cuts, [(t, e, q, r.uniform(1.0, 1.7), r.uniform(0, 180)) for _, q, t, e in pts], pale, "belly", k=8, lift=0.012, rough=0.10, seed=4)
    # a small round mouth that never closes, with the teeth grown into a beak
    M = frame(b.c(0.0) + V(0, -0.02, 0), (0, 1, 0))
    a = np.linspace(0, TAU, 15)
    f.add("Head_lips", tube(np.stack([np.cos(a) * 0.100, np.sin(a) * 0.115, a * 0 + 0.03], 1), 0.040, 7, cap=False).xf(M), mix(pale, (200, 170, 176), 0.4))
    f.add("Mouth", ell((0, 0, 0.0), (0.085, 0.10, 0.03), 10, 4).xf(M), (84, 48, 60))
    f.add("Teeth", join(ell((0, 0.062, 0.030), (0.060, 0.040, 0.026), 8, 5), ell((0, -0.062, 0.030), (0.056, 0.036, 0.026), 8, 5)).xf(M), (246, 242, 228))
    eye_on(f, b, 0.150, 22, 0.105, (206, 190, 128), silver, fwd=0.35, pupil=31, bulge=0.6)
    strip(f, b, cuts, [(0.345, 12), (0.352, 2), (0.345, -8)], [0.012, 0.040, 0.012], (52, 60, 78), "hole", n=6, lift=0.012, own=0)
    O = b.pt(0.375, 0) - V(0.03, 0, 0)
    side(f, "Fin_pectoral", fan(O, V(0.42, -0.86, 0.30), V(-0.10, 0.22, 0.97), np.linspace(-52, 62, 8), [0.24, 0.31, 0.35, 0.37, 0.37, 0.35, 0.30, 0.23], width=0.17, th=0.014, notch=0.96, vs=2), slate)
    # the two sculls it swims with
    f.add("Fin_dorsal", join(*blade(b.pt(0.60, 90) - V(0, 0, 0.10), (0, -0.16, 1), DN, [(0, 0), (0.55, 0.10), (1.10, 0.26), (1.42, 0.44)], [(0, 0.62), (0.40, 0.50), (0.95, 0.52), (1.42, 0.60)], 0.085, n=12, fair=1.5)), slate)
    f.add("Fin_dorsal_low", join(*blade(b.pt(0.61, 270) + V(0, 0, 0.10), (0, -0.20, -1), DN, [(0, 0), (0.50, 0.10), (1.00, 0.26), (1.30, 0.44)], [(0, 0.58), (0.36, 0.48), (0.86, 0.50), (1.30, 0.58)], 0.080, n=12, fair=1.5)), slate)
    # no tail: only a stiff ruffled rudder along the cut-off end
    n = 31
    z = np.linspace(-1, 1, n)
    H = 0.72
    x = np.array([[0.050, 0.046, 0.034, 0.012], [-0.050, -0.046, -0.034, -0.012]])
    rows = []
    wav = 0.055 * np.cos(z * math.pi * 6.0)
    y0 = b.c(1.0)[1]
    ed = np.sqrt(np.maximum(1 - np.abs(z) ** 4, 0))
    for sg in (0, 1):
        g = np.array([[(x[sg][k] * (0.35 + 0.65 * ed[i]), y0 + 0.10 - q * (0.36 * ed[i] + 0.12 + (wav[i] * ed[i] if k == 3 else wav[i] * ed[i] * 0.4 * k / 3)), z[i] * H * (1 + 0.04 * k)) for k, q in enumerate((0, 0.45, 0.8, 1.0))] for i in range(n)])
        v = g.reshape(-1, 3)
        fs = grid_faces(n, 4, False)
        m = smooth(v, fs)
        rows.append(Geo(v, m if m[:, 0].sum() * x[sg][0] > 0 else -m, fs))
    f.add(b.names[-1] + "_back", join(*rows), slate)


# ------------------------------------------------------------------------------- Epic: Giant Grouper
@fish("Giant Grouper", "Epic", cam=-50, tilt=12)
def giant_grouper(f):
    olive, sand, dark = (122, 106, 64), (200, 184, 128), (58, 48, 32)
    b = Skin([(0, 1.75, -0.12), (0, 1.25, -0.06), (0, 0.60, 0.02), (0, -0.20, 0.02), (0, -0.95, 0.00), (0, -1.55, 0.00)],
             [(0, 0.20, 0.14, 0.20), (0.05, 0.32, 0.26, 0.33), (0.13, 0.43, 0.43, 0.48), (0.25, 0.54, 0.66, 0.62), (0.40, 0.57, 0.80, 0.70), (0.55, 0.50, 0.77, 0.66), (0.70, 0.35, 0.57, 0.50), (0.84, 0.20, 0.35, 0.32), (0.93, 0.13, 0.28, 0.27), (1, 0.08, 0.27, 0.26)],
             nose=0.04, sq=[(0, 0.9, 0.9), (0.3, 1.1, 0.9), (0.6, 1.15, 1.0), (1, 1, 1)], mods=[(0.265, -4, 0.05, 34, 0.035), (0.135, 52, 0.035, 20, 0.03)])
    cuts = [0, 0.33, 0.47, 0.60, 0.73, 0.85, 1.0]
    r = random.Random(21)
    ph = [r.uniform(0, 6.28) for _ in range(6)]
    low = lambda t, e, a: -34 + 8 * np.sin(t * 27 + 1) + 4 * np.sin(t * 44) - e
    blot = lambda t, e, a: np.sin(t * 33 + 2.2 * np.sin(np.radians(e) * 2.6 + ph[0]) + ph[1]) + 0.8 * np.sin(np.radians(e) * 4.3 + 17 * t + ph[2]) - 0.88 + 0.006 * e - 2 * step(-t, -0.13, -0.05) - 2 * step(-e, 28, 44)
    skin(f, b, cuts, olive, [(low, sand, "_belly"), (blot, dark, "_blot")], rings=[0, 2, 2, 1, 1, 2], seg=16, rings0=9, fine=("_blot",))
    j = bite(f, b, lambda y: -0.145 + 0.10 * (y - 1.45), 1.16, 19, sand, mouth=(176, 84, 74), lip_r=0.050, high=0.13, chin=0.05, short=1.05, narrow=1.0, n=13)
    f.add("Teeth", join(peg_row(j, True, 8, 0.072, 0.016, 0.16, 3), peg_row(j, False, 8, 0.064, 0.016, 0.16, 3)), (246, 238, 214))
    f.add("Mouth_tongue", tongue(j, 0.17, 0.40, rise=0.05, y0=0.02), (214, 128, 112))
    eye_on(f, b, 0.150, 40, 0.112, (206, 150, 62), olive, fwd=0.3, pupil=30, bulge=0.6)
    f.add("Head_dark", both(join(ell(b.pt(0.062, 48), (0.030, 0.026, 0.014), 6, 3), ell(b.pt(0.082, 50), (0.024, 0.022, 0.012), 6, 3))), dark)
    # cheek line, gill cover with its three flat spines
    strip(f, b, cuts, [(0.300, 40), (0.326, 20), (0.330, 0), (0.318, -22), (0.292, -44), (0.262, -62)], [0.008, 0.022, 0.026, 0.022, 0.016, 0.004], dark, "dark", n=9, lift=0.018, own=0)
    strip(f, b, cuts, [(0.205, 24), (0.218, 4), (0.214, -18), (0.196, -36)], [0.004, 0.014, 0.014, 0.004], dark, "dark", n=6, lift=0.012, own=0)
    # small dark dots, denser on the head and the fins
    pts, tries = [], 0
    while len(pts) < 7 and tries < 4000:
        tries += 1
        t, e = 0.05 + 0.80 * r.random() ** 1.3, r.uniform(-34, 74)
        p = b.pt(t, e)
        if blot(np.array(t), np.array(e), 0) > -0.45 or np.linalg.norm(p - b.pt(0.15, 40)) < 0.19 or (t < 0.20 and e < 0) or abs(t - 0.32) < 0.02:
            continue
        if all(np.linalg.norm(p - z[0]) > 0.11 for z in pts):
            pts.append((p, r.uniform(0.015, 0.027), t, e))
    spots(f, b, cuts, [(t, e, q) for _, q, t, e in pts], dark, "blot", k=6, lift=0.010)
    # fins: eleven spines, then the soft part; everything rounded
    prof = lambda t: np.interp(t, [0.33, 0.38, 0.50, 0.62, 0.68, 0.78, 0.86, 0.90], [0.12, 0.26, 0.30, 0.24, 0.32, 0.42, 0.32, 0.10])
    for k in range(1, 6):
        a, c = max(cuts[k], 0.335), min(cuts[k + 1], 0.895)
        if c - a > 0.01:
            q = finrow(b, a, c, 4 if k < 4 else 3, lambda x: float(prof(a + (c - a) * x)), lambda x: 26 if a + (c - a) * x < 0.64 else 34)
            i, o = fin(q, (1, 0, 0), th=0.030, notch=0.80 if c < 0.64 else 0.95, vs=2, split=0.70)
            f.add(b.names[k], i, olive), f.add(b.names[k] + "_blot", o, dark)
    a, c = 0.70, 0.85
    i, o = fin(finrow(b, a, c, 6, lambda x: 0.16 + 0.26 * math.sin(math.pi * min(1, x * 1.1 + 0.12)) ** 0.8, 36, deg=270), (1, 0, 0), th=0.026, notch=0.95, vs=2, split=0.70)
    f.add("Spine1_3", i, olive), f.add("Spine1_3_blot", o, dark)
    O = b.c(0.95)
    ang = np.linspace(-62, 62, 8)
    i, o = fan(O, DN, V(0, 0, 1), ang, [0.52, 0.60, 0.64, 0.65, 0.65, 0.64, 0.60, 0.52], width=0.44, th=0.036, notch=0.97, vs=2, split=0.76)
    f.add("Spine1_4", i, olive), f.add("Spine1_4_blot", o, dark)
    O = b.pt(0.345, -26) - V(0.03, 0, 0)
    i, o = fan(O, V(0.66, -0.74, -0.10), V(-0.10, 0.10, 1), np.linspace(-66, 58, 8), [0.34, 0.47, 0.56, 0.59, 0.58, 0.53, 0.44, 0.32], width=0.26, th=0.020, notch=0.97, vs=2, split=0.74)
    side(f, "Fin_pectoral", i, sand), side(f, "Fin_pectoral_edge", o, dark)
    O = b.pt(0.36, -64)
    f.add("Spine1_0", both(fan(O, V(0.34, -0.72, -0.62), V(0.25, 0.60, -0.60), np.linspace(-20, 50, 5), [0.32, 0.45, 0.48, 0.42, 0.28], width=0.10, th=0.024, notch=0.92, vs=1)), olive)


# ------------------------------------------------------------------------------- scales
def scales(f, b, cuts, t0, t1, rows, across, rgb, tag, lift=0.022, long=1.75, wide=1.06, tilt=0.30, skip=None, pick=None, e0=-90, core=None, mat="", core_k=0.62, shift=None, twice=()):
    """Rows of round overlapping scales over the back and both flanks. across = scales round the whole body; every
    second row is shifted by half a scale. rgb = colour, pick(t, e, i) may return another (colour, tag);
    At the joints named in twice the last row is there twice, once in each segment, so a bend opens no gap.
    core = (colour, tag) of a smaller plate on top of each scale; each one leans a little, so it glints on its own."""
    dt = (t1 - t0) / rows
    U = [(-1, 0.02), (-0.88, 0.52), (-0.42, 0.92), (0.0, 1.0), (0.42, 0.92), (0.88, 0.52), (1, 0.02)]
    for i in range(rows):
        t = t0 + dt * i
        for k in range(across):
            a = e0 + 360.0 * (k + (i % 2) * 0.5) / across
            e = float(fold(a))
            if skip and skip(t + dt * 0.5, e):
                continue
            c, tg = rgb, tag
            if pick:
                got = pick(t + dt * 0.5, e, i * 100 + k)
                c, tg = got if got else (c, tg)
            w = 180.0 / across * wide
            t = t0 + dt * i + (shift(e) * (1 - i / rows) if shift else 0)
            for col, tgg, q, up in ((c, tg, 1.0, 0.0),) + (((core[0], core[1], core_k, 0.010),) if core and c == rgb else ()):
                uv = np.array(U)
                x, y = uv[:, 0] * q, (uv[:, 1] - 0.45) * q + 0.45
                tt = np.append(t + dt * long * y, t + dt * long * 0.40)
                aa = np.append(a + x * w, a)
                lf = np.append(0.002 + lift * np.clip(y, 0, 1) + up, lift * 0.75 + up)
                p = b.at(tt, aa, 1.0, lf)
                n = b.nrm(t + dt * 0.7, a)
                bk = b.back(t + dt * 0.7)
                nn = np.array([unit(n - bk * tilt * (0.2 if j == 7 else (0.6 - y[j])) * 1.0 + (b.nrm(t, a + 40) - b.nrm(t, a - 40)) * (0 if j == 7 else x[j]) * 0.16) for j in range(8)])
                sg = b.seg(cuts, t + dt * 0.35)
                for s in [sg] + ([sg + 1] if sg + 1 in twice and cuts[sg + 1] < t + dt * 1.36 else []):
                    f.add(f"{b.names[s]}{'_' + tgg if tgg else ''}", Geo(p, nn, [(j, (j + 1) % 7, 7) for j in range(7)]), col, mat)


def lobe(f, piece, root, d, ln, r0, r1, rgb, up=(0, 0, 1), flat_=0.55, n=5, seg=8, bend=(0, 0, 0)):
    """the fleshy arm that carries a coelacanth's fin; returns its end"""
    root, d = np.asarray(root, float), unit(np.asarray(d, float))
    p = curve([root - d * 0.05, root + d * ln * 0.5 + np.asarray(bend, float) * 0.5, root + d * ln + np.asarray(bend, float)], n)
    s = np.linspace(0, 1, n)
    f.add(piece, tube(p, r0 + (r1 - r0) * s + 0.02 * np.sin(s * math.pi), seg, side=np.asarray(up, float), flatten=flat_), rgb)
    return p[-1], unit(p[-1] - p[-2])


# ------------------------------------------------------------------------------- Legendary: Coelacanth
@fish("Coelacanth", "Legendary", cam=-56, tilt=13)
def coelacanth(f):
    blue, snow, sky = (42, 74, 128), (224, 232, 255), (138, 176, 224)
    deep = shade(blue, 0.72)
    b = Skin([(0, 1.85, -0.04), (0, 1.35, 0.02), (0, 0.70, 0.04), (0, -0.10, 0.02), (0, -0.85, 0.02), (0, -1.40, 0.02), (0, -1.85, 0.02)],
             [(0, 0.17, 0.15, 0.15), (0.05, 0.25, 0.26, 0.24), (0.13, 0.33, 0.40, 0.36), (0.24, 0.40, 0.52, 0.48), (0.38, 0.41, 0.56, 0.53), (0.52, 0.36, 0.51, 0.49), (0.66, 0.27, 0.41, 0.40), (0.80, 0.18, 0.32, 0.31), (0.90, 0.12, 0.21, 0.21), (1, 0.06, 0.09, 0.09)],
             nose=0.045, sq=[(0, 0.95, 0.9), (0.3, 1.05, 0.95), (1, 1, 1)], mods=[(0.215, -2, 0.035, 34, 0.030), (0.085, 48, 0.03, 18, 0.03), (0.150, 76, 0.018, 26, -0.02)])
    cuts = [0, 0.275, 0.40, 0.53, 0.66, 0.79, 1.0]
    skin(f, b, cuts, blue, [], rings=[0, 2, 2, 2, 2, 2], seg=16, rings0=12)
    j = bite(f, b, lambda y: -0.115 + 0.12 * (y - 1.5), 1.38, 17, blue, mouth=(150, 92, 110), lip_r=0.026, lip_piece="Head", high=0.09, chin=0.03, short=1.03, narrow=0.98, names=("Head",))
    f.add("Teeth", join(peg_row(j, True, 6, 0.075, 0.017, 0.17, 4), peg_row(j, False, 6, 0.070, 0.017, 0.17, 4)), (246, 244, 232))
    eye_on(f, b, 0.118, 28, 0.118, (190, 232, 196), deep, fwd=0.3, pupil=33, bulge=0.6, rimpiece="Head_line")
    # bony plates of the skull and the big gill cover
    for ln, w in (([(0.262, 52), (0.288, 30), (0.296, 6), (0.286, -20), (0.262, -44), (0.226, -64)], 0.028), ([(0.182, 24), (0.200, 6), (0.196, -16), (0.176, -34), (0.140, -44)], 0.016), ([(0.060, 62), (0.100, 58), (0.150, 56), (0.205, 60)], 0.012),
                  ([(0.158, 90), (0.160, 74), (0.170, 60)], 0.014), ([(0.200, -70), (0.150, -66), (0.105, -64)], 0.014)):
        strip(f, b, cuts, ln, [0.3 * w, w, w, 0.3 * w], deep, "line", n=7, lift=0.012, own=0)
    spots(f, b, cuts, [(0.030, 30, 0.020), (0.055, 34, 0.020), (0.028, 8, 0.020)], deep, "line", k=6, lift=0.012)
    # scales like chain mail; some of them white: every coelacanth has its own pattern
    r = random.Random(12)
    white_ones = []

    def snowy(t, e, i):
        """white scales, never two side by side"""
        p = b.pt(t, e if i % 100 < 9 else 180 - e)
        near = min([np.linalg.norm(p - q) for q in white_ones] + [9])
        if near < 0.30 or r.random() > 0.30 + 0.2 * (e < 0):
            return None
        white_ones.append(p)
        return (snow, "fleck") if r.random() < 0.72 else (sky, "pale")
    scales(f, b, cuts, 0.268, 0.930, 16, 18, blue, "", lift=0.030, long=1.45, wide=1.0, pick=snowy, tilt=0.75, shift=lambda e: -0.055 * (min(abs(e - 4), 74) / 74) ** 2)
    pts, tries = [], 0
    while len(pts) < 17 and tries < 3000:
        tries += 1
        t, e = r.uniform(0.05, 0.26), r.uniform(-60, 80)
        p = b.pt(t, e)
        if np.linalg.norm(p - b.pt(0.118, 28)) < 0.20 or (t < 0.14 and e < 6):
            continue
        if all(np.linalg.norm(p - z[0]) > 0.15 for z in pts):
            pts.append((p, t, e))
    spots(f, b, cuts, [(t, e, r.uniform(0.026, 0.052), r.uniform(1, 1.5), r.uniform(0, 180)) for _, t, e in pts], snow, "fleck", k=7, lift=0.012, rough=0.15)

    def paddle(piece, tip_piece, end, d, across, ln, spread, n=8, mirror=True, w=0.13, flecks=()):
        """rays all the way round the end of a lobe"""
        ang = np.linspace(-spread, spread, n)
        g = fan(end - d * 0.04, d, across, ang, [ln * (0.78 + 0.22 * math.cos(rad(a * 90 / spread))) for a in ang], width=w, th=0.024, notch=0.94, vs=2, split=0.62)
        for nm, q, c in ((piece, g[0], sky), (tip_piece, g[1], blue)):
            if mirror == "pair":
                side(f, nm, q, c)
            else:
                f.add(nm, both(q) if mirror else q, c)
    # paired fins on arms, moved like legs
    e, d = lobe(f, "tmp", b.pt(0.300, -16) - V(0.05, 0, 0), (0.80, -0.50, -0.34), 0.34, 0.135, 0.085, blue, bend=(0.0, -0.05, -0.02))
    arm = f.parts.pop([k for k in f.parts if k.startswith("tmp")][0])
    side(f, "Fin_pectoral", join(*arm), blue)
    paddle("Fin_pectoral_ray", "Fin_pectoral", e, d, unit(V(-0.25, 0.15, 0.95)), 0.46, 78, 10, "pair", w=0.16)
    e, d = lobe(f, "tmp", b.pt(0.475, -58) - V(0.03, 0, -0.03), (0.52, -0.52, -0.68), 0.28, 0.115, 0.075, blue)
    arm = f.parts.pop([k for k in f.parts if k.startswith("tmp")][0])
    nm = b.names[b.seg(cuts, 0.475)]
    f.add(nm, both(join(*arm)), blue)
    paddle(nm + "_pale", nm, e, d, unit(V(-0.35, 0.55, -0.6)), 0.40, 74, 8, w=0.14)
    # the first back fin is an ordinary sail; the second, and the one under it, stand on lobes
    rays = [(b.pt(0.365 + 0.016 * k, 90) - V(0, 0, 0.05), b.pt(0.365 + 0.016 * k, 90) + V(0, -0.10 - 0.085 * k, 0.50 - 0.030 * k - 0.05 * (k == 0)), b.pt(0.365 + 0.016 * k, 90) + V(0, -0.02 - 0.04 * k, 0.26)) for k in range(8)]
    i, o = fin(rays, (1, 0, 0), th=0.030, notch=0.84, vs=3, split=0.66)
    nm = b.names[b.seg(cuts, 0.395)]
    f.add(nm + "_pale", i, sky), f.add(nm, o, blue)
    for t, deg, dd in ((0.655, 90, (0, -0.72, 0.70)), (0.700, 270, (0, -0.74, -0.68))):
        nm = b.names[b.seg(cuts, t)]
        e, d = lobe(f, nm, b.pt(t, deg) - b.nrm(t, deg) * 0.05, dd, 0.27, 0.125, 0.075, blue, up=(0, 0.7, 0.7), flat_=0.6)
        paddle(nm + "_pale", nm, e, d, unit(np.cross(d, V(1, 0, 0))), 0.42, 74, 8, False, w=0.15)
    # the three-part tail: a fringe above, a fringe below, and the body running on into a small tuft
    nm = b.names[-1]
    for deg, sg in ((90, 1), (270, -1)):
        rays = []
        for x in np.linspace(0, 1, 9):
            t = 0.800 + 0.165 * x
            p = b.pt(t, deg) - b.nrm(t, deg) * 0.04
            a = 38 + 40 * x
            h = 0.36 + 0.26 * math.sin(math.pi * min(1, 0.18 + x * 0.72)) + 0.04
            q = V(0, -math.sin(rad(a)), sg * math.cos(rad(a)))
            rays.append((p, p + q * h, p + q * h * 0.5 + V(0, 0.02, sg * 0.03)))
        i, o = fin(rays, (1, 0, 0), th=0.026, notch=0.95, vs=2, split=0.66)
        f.add(nm + "_pale", i, sky), f.add(nm, o, blue)
    e = b.c(1.0)
    f.add(nm, ell(e + V(0, -0.06, 0), (0.05, 0.16, 0.08), 8, 6), blue)
    i, o = fan(e + V(0, -0.10, 0), DN, V(0, 0, 1), np.linspace(-46, 46, 7), [0.30, 0.36, 0.40, 0.42, 0.40, 0.36, 0.30], width=0.16, th=0.020, notch=0.94, vs=2, split=0.66)
    f.add(nm + "_pale", i, sky), f.add(nm, o, blue)


# ------------------------------------------------------------------------------- Legendary: Golden Arowana
@fish("Golden Arowana", "Legendary", cam=-60, tilt=11)
def golden_arowana(f):
    gold, light, bronze = (255, 200, 48), (255, 240, 160), (200, 138, 16)
    amber = mix(gold, (240, 120, 40), 0.42)
    b = Skin([(0, 2.02, 0.26), (0, 1.55, 0.20), (0, 0.90, 0.10), (0, 0.10, 0.04), (0, -0.80, 0.05), (0, -1.50, 0.10), (0, -1.90, 0.13)],
             [(0, 0.10, 0.045, 0.09), (0.05, 0.17, 0.10, 0.19), (0.12, 0.23, 0.18, 0.36), (0.22, 0.27, 0.30, 0.51), (0.36, 0.285, 0.39, 0.62), (0.52, 0.25, 0.39, 0.60), (0.68, 0.19, 0.33, 0.47), (0.82, 0.12, 0.23, 0.27), (0.93, 0.075, 0.17, 0.185), (1, 0.05, 0.165, 0.175)],
             nose=0.03, sq=[(0, 0.8, 1.0), (0.25, 0.75, 1.15), (0.6, 0.85, 1.25), (1, 1, 1)], mods=[(0.205, -10, 0.03, 34, 0.022)])
    cuts = [0, 0.255, 0.40, 0.53, 0.66, 0.79, 1.0]
    skin(f, b, cuts, bronze, [(lambda t, e, a: 0.246 - t, gold, "_gold"), (lambda t, e, a: np.minimum(0.246 - t, -36 - 90 * step(-t, -0.13, -0.05) - e), light, "_light")], rings=[0, 1, 1, 1, 1, 2], seg=16, rings0=13)
    # the mouth opens upward, like a trapdoor for beetles on the surface
    j = bite(f, b, lambda y: 0.255 - 0.62 * (1.98 - y), 1.60, 7, gold, mouth=(214, 120, 96), lip_r=0.020, lip_piece="Head_gold", high=0.05, arch=0.02, chin=0.02, short=1.05, names=("Head", "Head_gold", "Head_light"))
    f.add("Teeth", join(peg_row(j, True, 7, 0.030, 0.010, 0.14, 4), peg_row(j, False, 7, 0.030, 0.010, 0.14, 4)), WHITE)
    # two barbels on the tip of the chin
    tip = j.Lw[len(j.Lw) // 2]
    p = tip + V(0.048, -0.030, -0.030)
    f.add("Whisker", both(tube(curve([p, p + V(0.045, 0.12, 0.005), p + V(0.085, 0.23, 0.055), p + V(0.11, 0.31, 0.15)], 7), np.linspace(0.022, 0.007, 7), 6)), amber)
    eye_on(f, b, 0.105, 24, 0.092, (232, 84, 36), bronze, fwd=0.25, pupil=29, bulge=0.55, rimpiece="Head")
    f.add("Head", both(ell(b.pt(0.026, 38), (0.016, 0.022, 0.010), 6, 4)), bronze)
    # polished cheek: three plates and the wide gill cover with its soft hem
    for ln, w in (([(0.222, 56), (0.246, 34), (0.254, 8), (0.246, -20), (0.222, -46), (0.186, -68)], 0.026), ([(0.166, 36), (0.180, 12), (0.174, -14), (0.150, -38), (0.110, -56)], 0.013), 
                  ([(0.046, 60), (0.100, 62), (0.170, 64), (0.225, 66)], 0.010)):
        strip(f, b, cuts, ln, [0.3 * w, w, w, 0.3 * w], bronze, "line", n=9, lift=0.012, own=0)
    # big mirror scales: bright rims, paler hearts, dark gold showing between them
    scales(f, b, cuts, 0.240, 0.950, 12, 14, gold, "gold", lift=0.030, long=1.74, wide=0.97, tilt=0.75, shift=lambda e: -0.045 * (min(abs(e - 6), 74) / 74) ** 2, core=(light, "light"), core_k=0.60, e0=-90, twice=(4, 5))
    # fins: wings in front, two long blades far back that nearly meet the small round tail
    O = b.pt(0.262, -52) - V(0.03, 0, 0)
    i, o = fan(O, unit(V(0.62, -0.72, -0.34)), unit(V(0.30, -0.10, 0.95)), np.linspace(-34, 30, 8), [0.60, 0.78, 0.96, 1.04, 1.00, 0.84, 0.64, 0.42], width=0.13, bend=(0, 0, -0.12), th=0.022, notch=0.95, vs=3, split=0.66)
    side(f, "Fin_pectoral", i, gold), side(f, "Fin_pectoral_edge", o, amber)
    O = b.pt(0.50, -74)
    nm = b.names[b.seg(cuts, 0.50)]
    f.add(nm + "_amber", both(fan(O, unit(V(0.42, -0.72, -0.56)), V(0.2, 0.6, -0.7), np.linspace(-18, 26, 5), [0.30, 0.42, 0.44, 0.36, 0.22], width=0.07, th=0.016, notch=0.92, vs=2)), amber)
    dors = lambda t: np.interp(t, [0.655, 0.70, 0.80, 0.90, 0.945], [0.10, 0.25, 0.33, 0.36, 0.22])
    anal = lambda t: np.interp(t, [0.575, 0.63, 0.74, 0.88, 0.945], [0.10, 0.27, 0.36, 0.38, 0.22])
    for k in range(1, 6):
        for deg, fn, lo in ((90, dors, 0.66), (270, anal, 0.58)):
            a, c = max(cuts[k], lo), min(cuts[k + 1], 0.942)
            if c - a > 0.01:
                q = finrow(b, a, c, 7 if k == 5 else 6, lambda x: float(fn(a + (c - a) * x)), lambda x: 34 + 16 * (a + (c - a) * x - lo) / (0.94 - lo), deg=deg)
                i, o = fin(q, (1, 0, 0), th=0.022, notch=0.96, vs=2, split=0.62)
                f.add(b.names[k] + "_gold", i, gold), f.add(b.names[k] + "_amber", o, amber)
    ang = np.linspace(-46, 46, 10)
    i, o = fan(b.c(0.97), DN, V(0, 0, 1), ang, [0.44, 0.51, 0.55, 0.575, 0.585, 0.585, 0.575, 0.55, 0.51, 0.44], width=0.30, th=0.026, notch=0.97, vs=2, split=0.62)
    f.add(b.names[-1] + "_gold", i, gold), f.add(b.names[-1] + "_amber", o, amber)


# ------------------------------------------------------------------------------- Legendary: Barreleye
@fish("Barreleye", "Legendary", cam=-54, tilt=16)
def barreleye(f):
    dark, green, white = (42, 58, 64), (154, 255, 224), (255, 255, 255)
    glow, mid, pale = (92, 255, 142), mix(dark, (150, 190, 196), 0.42), (206, 236, 240)
    b = Skin([(0, 1.62, -0.24), (0, 1.25, -0.20), (0, 0.70, -0.08), (0, 0.00, 0.00), (0, -0.70, 0.02), (0, -1.30, 0.04), (0, -1.70, 0.05)],
             [(0, 0.085, 0.07, 0.07), (0.06, 0.16, 0.12, 0.14), (0.14, 0.30, 0.15, 0.27), (0.24, 0.41, 0.24, 0.42), (0.34, 0.45, 0.47, 0.50), (0.46, 0.42, 0.52, 0.50), (0.60, 0.32, 0.42, 0.39), (0.74, 0.20, 0.27, 0.25), (0.87, 0.115, 0.165, 0.155), (1, 0.07, 0.13, 0.12)],
             nose=0.03, sq=[(0, 1, 1), (0.4, 1.05, 0.95), (1, 1, 1)], mods=[(0.30, -14, 0.04, 30, 0.02)])
    cuts = [0, 0.345, 0.48, 0.61, 0.74, 0.86, 1.0]
    skin(f, b, cuts, dark, [(lambda t, e, a: np.minimum(-46 + 6 * np.sin(t * 21) - 40 * step(t, 0.6, 0.85) - e, t - 0.10), mid, "_mid")], rings=[0, 3, 3, 3, 3, 3], seg=20, rings0=14)
    # the shield: a clear dome from the snout to the nape, filled with fluid
    n, m = 13, 19
    ys = np.sin(np.linspace(-90, 90, n) * math.pi / 180)
    y0, y1 = 0.36, 1.44
    c = lambda y: b.c(b.t_of(y))[2]
    G = []
    for u in ys:
        y = (y0 + y1) / 2 + (y1 - y0) / 2 * u
        t = b.t_of(y)
        k = math.sqrt(max(1 - u * u, 0.0))
        w = float(b._g(b.prof, np.array(t))[0]) * 0.99
        base = b.pt(t, 8)[2]
        h = 0.70 * k ** 0.85 * (1 - 0.20 * u)
        G.append([(math.cos(q) * w * (0.25 + 0.75 * k) * (1 + 0.10 * math.sin(q)), y, base + math.sin(q) * h) for q in np.linspace(-0.12, math.pi + 0.12, m)])
    v = np.array(G).reshape(-1, 3)
    fs = grid_faces(n, m, False)
    nn = smooth(v, fs, np.repeat(np.array([(0, r_[0][1], r_[0][2]) for r_ in G]), m, 0))
    f.add("Head_dome", Geo(v, nn, fs), pale, "t72")
    # a streak of light on it, and the rim where it meets the skin
    q0 = [G[i][13] for i in range(3, 9)]
    hi = [(np.array(G[i][12]) * 1.0 + np.array([0, 0, 0.012]), np.array(G[i][13]) + np.array([-0.012, 0, 0.012])) for i in range(4, 9)]
    vv = np.array([p for ab in hi for p in ab])
    vv[0], vv[-1] = vv[1], vv[-2]
    f.add("Head_gleam", Geo(vv, np.repeat(unit(V(-0.6, 0.1, 0.8))[None], len(vv), 0), grid_faces(5, 2, False)), white, "t35")
    rim = [G[i][0] for i in range(n)] + [G[i][m - 1] for i in range(n - 1, -1, -1)]
    f.add("Head", tube(along(np.vstack([rim, rim[:1]]), 41), 0.030, 6, cap=False), dark)
    # inside: two green telescopes looking up through the skull, on a bed of dark nerves
    f.add("Head", ell((0, 0.80, 0.02), (0.34, 0.42, 0.16), 14, 7), dark)
    d = unit(V(0.10, 0.30, 0.95))
    M = frame(V(0.150, 0.86, 0.04), d)
    tubeprof = [(0.150, 0.0), (0.158, 0.10), (0.142, 0.22), (0.150, 0.30), (0.162, 0.34)]
    from fish_batch5c import lathe
    f.add("Eye_tube", both(lathe(tubeprof, 16, M)), mix(glow, (30, 90, 80), 0.55))
    f.add("Eye", both(dome((0, 0, 1), 0.158, 88, 16, 5).xf(M @ T(0, 0, 0.32) @ S(1, 1, 0.95))), glow, "n")
    f.add("Pupil", both(dome((0, 0, 1), 0.166, 27, 13, 2).xf(M @ T(0, 0, 0.32) @ S(1, 1, 0.95))), (14, 40, 34))
    f.add("Eye_shine", both(join(dome(unit(V(0.45, 0.35, 0.85)), 0.168, 12, 8, 1), dome(unit(V(-0.4, -0.3, 0.9)), 0.168, 7, 7, 1)).xf(M @ T(0, 0, 0.32) @ S(1, 1, 0.95))), white, "n")
    f.add("Head_silver", both(ell((0.165, 0.56, 0.06), (0.10, 0.16, 0.13), 10, 6)), (150, 176, 178))
    # the snout: a small pointed mouth, and smelling pits that everyone takes for its eyes
    strip(f, b, cuts, [(0.004, -20), (0.026, -32), (0.056, -40), (0.082, -38)], [0.006, 0.008, 0.008, 0.002], (12, 18, 22), "ink", n=7, lift=0.010)
    p = b.pt(0.082, 26)
    N = frame(p, unit(b.nrm(0.082, 26) + V(0, 0.4, 0)))
    f.add("Head_silver", both(tube(np.stack([np.cos(np.linspace(0, TAU, 12)) * 0.046, np.sin(np.linspace(0, TAU, 12)) * 0.046, np.zeros(12) + 0.004], 1), 0.013, 5, cap=False).xf(N)), (150, 176, 178))
    f.add("Head_ink", both(dome((0, 0, 1), 0.046, 90, 10, 2).xf(N @ S(1, 1, 0.35))), (12, 18, 22))
    # gill cover, and plates of large dark scales with pale edges
    strip(f, b, cuts, [(0.300, 26), (0.328, 4), (0.326, -22), (0.300, -44), (0.262, -62)], [0.006, 0.022, 0.024, 0.018, 0.004], (12, 18, 22), "ink", n=10, lift=0.014, own=0)
    scales(f, b, cuts, 0.352, 0.930, 9, 16, mix(dark, mid, 0.55), "scale", lift=0.026, long=1.7, tilt=0.7, wide=0.95)
    r = random.Random(3)
    for t in np.linspace(0.37, 0.90, 11):  # a row of cold lights low on the flank
        spots(f, b, cuts, [(t, -40 + 24 * (t - 0.37), 0.027 - 0.014 * (t - 0.37))], (100, 255, 224), "glow", k=8, lift=0.036, mat="n")
    # wide dark fins that hold it still in the water
    def pad(piece, O, a, c, ang, ln, w, mirror, vs=3):
        i, o = fan(O, a, c, ang, ln, width=w, th=0.020, notch=0.98, vs=vs, split=0.70)
        for nm, g, col in ((piece, i, mid), (piece + "_edge", o, dark)):
            side(f, nm, g, col) if mirror == "pair" else f.add(nm.replace("_mid_edge", ""), both(g) if mirror else g, col)
    pad("Fin_pectoral", b.pt(0.355, -26) - V(0.04, 0, 0), unit(V(0.86, -0.46, 0.05)), unit(V(-0.10, 0.12, 0.98)), np.linspace(-64, 56, 9), [0.44, 0.58, 0.68, 0.74, 0.76, 0.74, 0.68, 0.58, 0.44], 0.20, "pair")
    pad(b.names[b.seg(cuts, 0.56)] + "_mid", b.pt(0.555, -58) + V(-0.02, 0, 0.03), unit(V(0.66, -0.52, -0.55)), unit(V(0.10, 0.66, -0.55)), np.linspace(-34, 60, 7), [0.38, 0.50, 0.58, 0.60, 0.56, 0.46, 0.34], 0.14, True, 2)
    for t0, t1, deg, h, n_ in ((0.60, 0.735, 90, 0.44, 7), (0.70, 0.84, 270, 0.34, 6)):
        q = finrow(b, t0, t1, n_, lambda x: h * (0.45 + 0.55 * math.sin(math.pi * min(1, 0.25 + x * 0.8))), lambda x: 18 + 30 * x, deg=deg)
        nm = b.names[b.seg(cuts, (t0 + t1) / 2)]
        i, o = fin(q, (1, 0, 0), th=0.020, notch=0.98, vs=2, split=0.70)
        f.add(nm + "_mid", i, mid), f.add(nm, o, dark)
    for sg in (1, -1):
        i, o = fan(b.c(0.97) + V(0, 0, sg * 0.05), DN, V(0, 0, sg), np.linspace(2, 48, 6), [0.34, 0.42, 0.52, 0.62, 0.68, 0.64], width=0.12, th=0.022, notch=0.98, vs=2, split=0.70)
        f.add(b.names[-1] + "_mid", i, mid), f.add(b.names[-1], o, dark)


# ------------------------------------------------------------------------------- Legendary: Anglerfish
@fish("Anglerfish", "Legendary", cam=-48, tilt=10)
def anglerfish(f):
    dusk, lure, tooth_ = (45, 32, 65), (0, 255, 200), (240, 240, 240)
    plum, night = mix(dusk, (150, 104, 170), 0.40), shade(dusk, 0.62)
    glow = (0, 255, 170)
    b = Skin([(0, 1.12, 0.16), (0, 0.70, 0.10), (0, 0.10, 0.04), (0, -0.50, 0.03), (0, -1.00, 0.06), (0, -1.38, 0.08)],
             [(0, 0.50, 0.26, 0.30), (0.06, 0.62, 0.42, 0.52), (0.16, 0.74, 0.62, 0.74), (0.30, 0.80, 0.80, 0.86), (0.44, 0.74, 0.82, 0.84), (0.58, 0.56, 0.68, 0.66), (0.72, 0.36, 0.46, 0.44), (0.86, 0.20, 0.27, 0.26), (1, 0.12, 0.17, 0.17)],
             nose=0.09, sq=[(0, 0.85, 0.85), (0.4, 1, 1), (1, 1, 1)], mods=[(0.200, 44, 0.05, 15, 0.075), (0.110, 74, 0.05, 26, -0.045), (0.34, 30, 0.08, 14, 0.03)])
    cuts = [0, 0.50, 0.63, 0.75, 0.87, 1.0]
    r = random.Random(9)
    low = lambda t, e, a: -40 + 9 * np.sin(t * 17 + 2) + 6 * np.sin(t * 37) - e
    skin(f, b, cuts, dusk, [(low, plum, "_belly")], rings=[0, 3, 3, 3, 3], seg=24, rings0=15, pack=1.4)
    j = bite(f, b, lambda y: 0.07 + 0.05 * (y - 0.6), 0.40, 33, night, mouth=(126, 40, 78), lip_r=0.040, lip_piece="Head_lip", high=0.30, arch=0.10, chin=0.10, short=1.08, narrow=1.02, ring=0.55, deep=0.0, m=17)
    f.add("Mouth_tongue", tongue(j, 0.30, 0.50, rise=-0.06, y0=0.06, th=0.06), (172, 70, 108))
    # needles of all lengths, the long ones leaning inward; the mouth can not quite close over them
    tt = []
    for up, n in ((True, 17), (False, 15)):
        C = along(j.U if up else j.Lw, 201)
        u = V(0, 0, -1) if up else j.M[:3, :3] @ V(0, 0, 1)
        c = C.mean(0)
        for i in range(n):
            s = 0.07 + 0.86 * (i + 0.5) / n
            q = int(s * 200)
            o = unit((C[q] - c) * V(1, 1, 0))
            big = i % 3 == 1
            ln = (0.40 if big else 0.20) * (0.62 + 0.38 * math.sin(math.pi * s)) * r.uniform(0.85, 1.15) * (1.0 if up else 1.1)
            p = C[q] - o * 0.02 - u * 0.02
            tt.append(fang(p, p + u * ln - o * ln * (0.22 if big else 0.05) + V(r.uniform(-0.03, 0.03), 0, 0), 0.036 if big else 0.026, o * ln * 0.10))
    f.add("Teeth", join(*tt), tooth_)
    eye_on(f, b, 0.190, 40, 0.080, (150, 206, 196), night, fwd=0.55, up_=0.0, pupil=30, bulge=0.7, sink=-0.05, rimpiece="Head_lip", rim_r=0.30)
    f.add("Head_lip", both(ell(b.pt(0.055, 58), (0.040, 0.045, 0.030), 8, 5)), night)
    # the rod grows out of the brow and carries a lamp full of glowing bacteria
    P = curve([b.pt(0.125, 90) - V(0, 0, 0.05), b.pt(0.125, 90) + V(0, 0.02, 0.40), V(0, 1.05, 1.36), V(0, 1.50, 1.42), V(0, 1.78, 1.12)], 13)
    w = np.linspace(0.050, 0.022, 13)
    for k in range(3):
        i0 = max(4 * k - 1, 0)
        f.add(f"Lure1_{k}", tube(P[i0:4 * k + 5], w[i0:4 * k + 5] * np.append(0.8 if k else 1, np.ones(4 * k + 4 - i0)), 7), plum)
    e = P[-1] + V(0, 0.04, -0.13)
    f.add("Lure1_2_bulb", ell(e, (0.125, 0.125, 0.150), 12, 7), glow, "n")
    f.add("Lure1_2_halo", ell(e, (0.185, 0.185, 0.215), 12, 7), lure, "t70")
    f.add("Lure1_2", tube(np.array([P[-1] + V(0, 0.01, 0.02), P[-1] + V(0, 0.035, -0.04)]), [0.060, 0.045], 8), plum)
    f.add("Lure1_2_bulb", join(*[tube(curve([e + V(x * 0.4, y * 0.4, -0.10), e + V(x, y, -0.26), e + V(x * 1.4 + s, y * 1.2, -0.42)], 5), [0.022, 0.018, 0.013, 0.010, 0.014], 5) for x, y, s in ((-0.06, 0.02, -0.03), (0.06, 0.03, 0.03), (0.0, -0.05, 0.0))]), glow, "n")
    # rough skin: small warts with a spine, and a few cold lights
    pts, tries = [], 0
    while len(pts) < 22 and tries < 4000:
        tries += 1
        t, a_ = r.uniform(0.16, 0.80), r.uniform(-20, 80)
        p = b.pt(t, a_)
        if np.linalg.norm(p - b.pt(0.190, 40)) < 0.27 or (t < 0.36 and a_ < 24):
            continue
        if all(np.linalg.norm(p - z[0]) > 0.26 for z in pts):
            pts.append((p, t, a_))
    for p, t, a_ in pts:
        n, bk = b.nrm(t, a_), b.back(t)
        s = r.uniform(0.7, 1.15)
        f.add(b.names[b.seg(cuts, t)], both(fb.cone(p - n * 0.02, p + n * 0.085 * s + bk * 0.05 * s, 0.050 * s, 6)), dusk)
    spots(f, b, cuts, [(t, -26 + 22 * math.sin(t * 9), 0.030) for t in np.linspace(0.46, 0.92, 7)], glow, "glow", k=8, lift=0.018, mat="n")
    # torn fins: rays longer than their skin
    def rag(piece, O, a, c, ang, ln, w, mirror=None, vs=3, notch=0.62, th=0.030):
        i, o = fan(O, a, c, ang, ln, width=w, th=th, notch=notch, vs=vs, split=0.60)
        if mirror == "pair":
            side(f, piece, i, dusk), side(f, piece + "_ray", o, plum)
        else:
            f.add(piece, i, dusk), f.add(piece + "_belly", o, plum)
    rag("Fin_pectoral", b.pt(0.47, -14) - V(0.06, 0, 0), unit(V(0.80, -0.62, 0.02)), unit(V(-0.05, 0.10, 0.99)), np.linspace(-52, 52, 8), [0.40, 0.52, 0.58, 0.60, 0.60, 0.56, 0.50, 0.40], 0.24, "pair")
    rag(b.names[2], b.pt(0.68, 90) - V(0, 0, 0.05), V(0, -0.55, 0.84), DN, np.linspace(-26, 34, 6), [0.44, 0.58, 0.64, 0.62, 0.54, 0.40], 0.30)
    rag(b.names[2], b.pt(0.69, 270) + V(0, 0, 0.05), V(0, -0.60, -0.80), DN, np.linspace(-20, 34, 5), [0.36, 0.48, 0.52, 0.46, 0.34], 0.26)
    rag(b.names[-1], b.c(0.96), DN, V(0, 0, 1), np.linspace(-48, 48, 9), [0.62, 0.74, 0.80, 0.78, 0.76, 0.78, 0.80, 0.74, 0.62], 0.26)


# ------------------------------------------------------------------------------- Epic: Electric Eel
@fish("Electric Eel", "Epic", cam=-38, tilt=18)
def electric_eel(f):
    coal, yellow, spark = (40, 40, 45), (255, 210, 30), (130, 255, 255)
    slate = mix(coal, (130, 126, 120), 0.36)
    b = Skin([(0, 2.05, 0.42), (0, 1.65, 0.44), (0, 1.10, 0.26), (0, 0.45, -0.02), (0, -0.30, -0.14), (0, -1.05, 0.02), (0, -1.75, 0.24), (0, -2.40, 0.24), (0, -2.90, 0.02)],
             [(0, 0.22, 0.10, 0.11), (0.04, 0.29, 0.17, 0.18), (0.09, 0.33, 0.23, 0.25), (0.16, 0.32, 0.27, 0.29), (0.28, 0.30, 0.30, 0.31), (0.45, 0.27, 0.29, 0.28), (0.62, 0.21, 0.235, 0.22), (0.78, 0.14, 0.17, 0.155), (0.92, 0.065, 0.085, 0.08), (1, 0.02, 0.03, 0.03)],
             nose=0.05, tail=0.02, sq=[(0, 0.85, 0.85), (0.3, 0.95, 0.95), (1, 1, 1)], mods=[(0.110, -14, 0.03, 26, 0.022)])
    cuts = [0, 0.185, 0.30, 0.415, 0.53, 0.645, 0.76, 0.88, 1.0]
    low = lambda t, e, a: np.interp(t, [0, 0.05, 0.12, 0.22, 0.34, 0.6, 1.0], [-6, -6, 0, -14, -34, -48, -60]) + 5 * np.sin(t * 47) + 4 * np.sin(t * 95 + 1) - e
    skin(f, b, cuts, coal, [(low, yellow, "_belly")], rings=[0, 3, 3, 3, 3, 3, 3, 3], seg=18, rings0=13)
    j = bite(f, b, lambda y: 0.395 - 0.06 * (2.0 - y), 1.70, 11, coal, mouth=(196, 92, 84), lip_r=0.020, lip_piece="Head", high=0.05, arch=0.03, chin=0.02, short=1.02, narrow=0.99, m=13)
    eye_on(f, b, 0.062, 40, 0.048, (120, 150, 156), coal, fwd=0.3, pupil=34, bulge=0.8, sink=-0.1)
    f.add("Head", both(tube(np.array([b.pt(0.012, 40), b.pt(0.010, 42) + V(0.01, 0.055, 0.025)]), [0.020, 0.013], 6)), coal)
    strip(f, b, cuts, [(0.142, 14), (0.154, -2), (0.150, -20), (0.136, -34)], [0.004, 0.020, 0.018, 0.004], (16, 16, 20), "slit", n=8, lift=0.012, own=0)
    # pits along the head and the side line, through which it feels the field it makes: they shimmer
    r = random.Random(2)
    pits = [(0.020 + 0.012 * i, 62 - 3 * i, 0.015) for i in range(8)] + [(0.030 + 0.016 * i, 20 - 4 * math.sin(i), 0.014) for i in range(6)]
    spots(f, b, cuts, pits, (85, 255, 255), "spark", k=5, lift=0.012, mat="n")
    for k in range(1, 8):
        n = 3
        spots(f, b, cuts, [(cuts[k] + (cuts[k + 1] - cuts[k]) * (i + 0.5) / n, 10 + 2 * math.sin(k * 2 + i), 0.027 - 0.0016 * k, 1.4) for i in range(n)], (85, 255, 255), "spark", k=6, lift=0.013, mat="n")
    side(f, "Fin_pectoral", fan(b.pt(0.172, -6) - V(0.03, 0, 0), V(0.62, -0.78, 0.06), V(-0.15, 0.10, 0.98), np.linspace(-60, 60, 8), [0.15, 0.20, 0.235, 0.25, 0.25, 0.235, 0.20, 0.15], width=0.13, th=0.014, notch=0.96, vs=2), slate)
    # one long fin under the whole body, rippling: the eel swims with it, forward or backward
    hgt = lambda t: 0.27 * step(t, 0.17, 0.30) * (1 - 0.45 * step(t, 0.6, 0.98)) + 0.02
    for k in range(0, 8):
        a, c = max(cuts[k], 0.19), min(cuts[k + 1], 0.985)
        if k == 0 or c - a < 0.01:
            continue
        rays = []
        for t in np.linspace(a, c, 7):
            p, nn, bk = b.pt(t, 270), b.nrm(t, 270), b.back(t)
            h = hgt(t)
            s = V(math.sin(t * 62) * 0.075 * h / 0.27, 0, 0)
            rays.append((p - nn * 0.05, p + nn * h + bk * h * 0.35 + s, p + nn * h * 0.45 + bk * h * 0.10 + s * 0.25))
        f.add(b.names[k], fin(rays, (1, 0, 0), th=0.020, notch=0.95, vs=2), coal)


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        close = kw.pop("close", {})
        LOD[0] = kw.pop("lod", 1.0)
        f = Fish(nm, **kw)
        f.close = close
        fn(f)
        same_hinge(f)
        f.done()
        f.parts = {k: clean(g) for k, g in f.parts.items()}
        out.append(f)
    LOD[0] = 1.0
    return out


def same_hinge(f):
    """The swim code hinges every side fin at the inner end of its own box. The parts of one fin (top, underside,
    edge, dots) get a speck at the same two inner corners, inside the body, so they turn as one."""
    groups = {}
    for nm in f.parts:
        p = nm.split("__c")[0]
        if p.startswith("Fin_") and p[-2:] in ("_R", "_L"):
            groups.setdefault((p.split("_")[1], p[-1]), []).append(nm)
    for (_, sd), ns in groups.items():
        if len(ns) < 2:
            continue
        P = {n: np.concatenate([g.v for g in f.parts[n]]) for n in ns}
        A = np.concatenate(list(P.values()))
        k = 1 if sd == "R" else -1
        x = (A[:, 0] * k).min() * k
        for n in ns:
            for y in (A[:, 1].min(), A[:, 1].max()):
                z = A[np.argmin(np.abs(A[:, 0] - x) + 0.3 * np.abs(A[:, 1] - y)), 2]
                c = V(x, y, z)
                f.parts[n].append(flat([c, c + V(0.004 * k, 0, 0), c + V(0, 0.004 * np.sign(A[:, 1].mean() - y), 0.004)], [(0, 1, 2)], out=np.array([[0, 0, 1.0]])))


def CLOSE(f, v):
    """the face close-up: (middle, width in studs, azimuth, tilt), found from the eye if the fish names none"""
    if v in f.close:
        return f.close[v]
    if v != "eye":
        return None
    p = np.concatenate([g.v for k, g in f.parts.items() if k.startswith("Eye__")])
    p = p[p[:, 0] < 0]
    return tuple((p.min(0) + p.max(0)) / 2 + V(0, 0.05, -0.08)), 1.7, -62, 6


def picked():
    names = list(ALL)
    if arg("only"):
        want = arg("only").split(",")
        names = [n for n in names if n in want or n.replace(" ", "") in want]
    return names


def report(f, more=False):
    n, tr, lo, hi = stats(f)
    a, b = BUDGET[RARITY[f.name]]
    print(f"{f.name}: {n}/{a} parts, {tr}/{b} triangles, size {np.round(hi - lo, 2)}" + ("   <<<<<< OVER" if n > a or tr > b else ""))
    for nm, g in f.parts.items():
        d = (g.v.max(0) - g.v.min(0))
        if d.min() < 0.004:
            print("   THIN", nm, d)
    if more:
        for nm in sorted(f.parts, key=lambda k: -len(f.parts[k].f)):
            print(f"   {len(f.parts[nm].f):5d}  {nm}")


def posed(f, ph, amp=0.9, bend=0.0):
    """the fish in the middle of a tail beat, moved by the copy of the swim code in fish_batch6.py"""
    from fish_batch6 import Rig
    up = any(k.startswith("SpineV") for k in f.parts)
    turn = np.eye(4)
    if up:  # whales beat up and down: lie them on their side for the copy, which only knows sideways
        turn[:3, :3] = R("y", 90)[:3, :3]
    p = {k.replace("SpineV", "Spine"): g.xf(turn) for k, g in f.parts.items()}
    q = Rig(p).pose(p, ph, amp, bend, 0.8)
    return {k: q[k.replace("SpineV", "Spine")].xf(np.linalg.inv(turn)) for k in f.parts}


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        a, b = BUDGET[RARITY[f.name]]
        assert n <= a and tr <= b, (f.name, n, tr)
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
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8c.py (export). Puts the 16 rebuilt big ocean animals into the game."), ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 8c"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


GLOW = {"Common": (214, 226, 236), "Uncommon": (120, 226, 120), "Rare": (90, 170, 255), "Epic": (200, 130, 255), "Legendary": (255, 190, 50)}


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    W, H, top, cols = 640, 500, 92, 4
    rows = -(-len(ALL) // cols)
    im = np.zeros((rows * (H + top) + 20, W * cols, 3))
    im[:] = np.array([64, 142, 190]) + (np.array([22, 66, 122]) - np.array([64, 142, 190])) * np.linspace(0, 1, len(im))[:, None, None]
    im = Image.fromarray(im.astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(ALL):
        x, y = i % cols * W, i // cols * (H + top) + 14
        a = Image.open(tile_path(n, "quarter")).convert("RGBA")
        k = min((W - 30) / a.width, H / a.height)
        a = a.resize((int(a.width * k), int(a.height * k)), Image.LANCZOS)
        im.alpha_composite(a, (int(x + (W - a.width) / 2), int(y + top + (H - a.height) / 2)))
        d.text((x + W / 2, y + 30), n, font=font(38), fill="white", anchor="mm", stroke_width=3, stroke_fill=(6, 22, 48))
        d.text((x + W / 2, y + 68), RARITY[n], font=font(25), fill=GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(6, 22, 48))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


def tile_path(name, v):
    return os.path.join(TILES, f"{name.replace(' ', '')}_{v}.png")


# name: (azimuth, tilt, width / height); "quarter" uses the fish's own camera, "eye" is a close-up of the face
VIEWS = {"side": (-90, 3, 1.6), "left": (90, 3, 1.6), "front": (-10, 5, 1.0), "back": (-140, 22, 1.4), "top": (-90, 80, 1.6), "above": (-60, 48, 1.4), "below": (-60, -30, 1.4), "far": (-90, 3, 1.6)}


def tiles():
    import bpy
    from mathutils import Vector
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    fc.material.__defaults__[0].clear()  # its materials belong to the scene that goes now
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (640, 480), 8 if quick else 36)
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 32
    big = int(arg("w") or (640 if quick else 1200))
    for f in build(picked()):
        report(f)
        t0 = time.time()
        if arg("pose"):
            f.parts = posed(f, float(arg("pose")))
        objs = to_scene(bpy, f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "quarter+side+eye").split("+"):
            close = CLOSE(f, v)
            az, ti, asp = (f.cam, f.tilt, 4 / 3) if v == "quarter" else (close[2], close[3], 4 / 3) if close else VIEWS[v]
            w = int(big * min(1, asp / 1.3))
            sc.render.resolution_x, sc.render.resolution_y = (120, 75) if v == "far" else (w, int(w / asp))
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
            report(f_, "more" in sys.argv)
    elif mode == "final":  # both in one Blender
        export()
        tiles()
    elif mode:
        globals()[mode]()
