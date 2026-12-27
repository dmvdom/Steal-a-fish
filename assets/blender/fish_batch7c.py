"""Fish batch 7c: five stars of the collection rebuilt from scratch: Crystal Whale and Sunken Sun Turtle (Secret),
Galaxy Whale and Sea Unicorn (Mythic), Saturn Turtle (Legendary). They fill the whole screen in the hatch cutscene
(eye close-up, then flank) and are carried over a player's head, so each has a big layered eye, one signature
feature on the flank or crown, and an outline that reads from 150 studs.
Uses the toolkit of fish_batch4.py / 5c and their rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose
toward +Y, Z up, Spine/Flip/Lure segments that the swim code bends. New here:
  * wonder(): an eye in six layers (white, dark rim, iris, light rays, pupil, shine) with a pattern of its own
  * lay() / Draw: flat drawings (frost, a galaxy, scales, glyphs) wrapped onto the curved skin, cut at the joints
  * gembody(): a body cut like a gem, every facet its own shade; shard(): crystals with a light and a dark side
  * icewing(): flippers and flukes that carry a row of flat ice feathers; bright(): rings that are not dull from below

    python assets/blender/run_slot.py fish_batch7c.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch7c.py tiles [only=CrystalWhale] [quick] [views=a+s+e+f+b+t+k] [pose=15]
    python assets/blender/fish_batch7c.py sheet                                   puts the tiles together (needs Pillow)
"""
import json
import math
import os
import random
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (INK, LOD, PREVIEW, SPACING, T, TAU, V, WHITE, Body, Fish, Geo, R, S, annulus, arg, body, both, cone,  # noqa: E402
                         curve, cut_geo, ell, flat, frame, grid_faces, horn, hx, join, mix, paint, rad, smooth, star, stats, tube, unit)
from fish_batch5c import AHEAD, clean, lathe, plume, speck, swirl, token, torus, wire  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB7C_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb7c"), "tiles")
NAME = "FishBatch7c"
MAXPARTS, MAXTRIS = 45, 9000
RARITY = {}
ALL = {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


def neon(c, k=0.65):
    """a neon colour for Roblox, which draws it about 1.6 times brighter: the weak channels go down so it keeps its hue"""
    m = max(c)
    return tuple(int(round(v * (k + (1 - k) * (v / m) ** 5))) for v in c)


# ------------------------------------------------------------------------------- the eye
def cap(ang, r, seg=30, rings=3, a0=0.0, squash=1.0):
    """a patch of a ball round +Z from a0 to ang degrees; both may be functions of the way round"""
    a = np.linspace(0, TAU, seg, endpoint=False)
    hi = np.array([ang(x) if callable(ang) else ang for x in a])
    lo = np.array([a0(x) if callable(a0) else a0 for x in a])
    p = []
    for q in np.linspace(0, 1, rings + 1):
        b = np.radians(lo + (hi - lo) * q)
        v = np.stack([np.sin(b) * np.cos(a) * squash, np.sin(b) * np.sin(a), np.cos(b)], 1)
        p.append(v / np.linalg.norm(v, axis=1, keepdims=True))
    p = np.concatenate(p)
    return Geo(p * r, p, grid_faces(rings + 1, seg, True))


def onlens(g, r=1.034):
    """a flat drawing round the middle of the eye, bent onto the ball"""
    v = np.column_stack([g.v[:, :2], np.sqrt(np.maximum(0.05, 1 - g.v[:, 0] ** 2 - g.v[:, 1] ** 2))])
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    return Geo(v * r, v, g.f)


def lid_(edge, top, r, n=13, rows=3):
    """a slice of a ball from `edge` degrees above the middle round to the top, and the line along its edge"""
    P = [[(math.sin(a) * k, math.cos(a) * math.sin(rad(e)) * k, math.cos(a) * math.cos(rad(e)) * k) for a in np.linspace(rad(-98), rad(98), n)]
         for e, k in zip([edge - 5] + list(np.linspace(edge, top, rows)), [r * 0.975] + [r] * rows)]
    v = np.array(P).reshape(-1, 3)
    fs = grid_faces(rows + 1, n, False)
    return Geo(v, smooth(v, fs, v * 0), fs), np.array(P[1])


def wonder(f, pos, out, size, white, rim, iris, light, petals, pupil_rgb=INK, look=(0.0, 0.0), lid=None, tilt=0, low=None, lid_rgb=None, liner=None,
           bulge=0.74, sides=(1, -1), m=None, up=(0, 0, 1), pupil=27, slit=1.0, a_iris=50, lidpart="Head", iris_mat="", glint=None, seg=26):
    """The star of the close-up. petals = a function of the way round -> how far (0..1) the light in the iris
    reaches from the pupil to the rim, or a flat drawing (Geo) that is laid onto the ball."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    G = frame((0, 0, 0), V(look[0], look[1], 1), (0, 1, 0))
    k = lambda ang, r, **kw: cap(ang, r, seg, **kw).xf(G)
    res = {"Eye": (cap(100, 1.0, 24, 3, a_iris - 3), white, ""),
           "Eye_rim": (k(a_iris + 6, 1.016, rings=1, a0=a_iris - 1), rim, ""),
           "Eye_iris": (k(a_iris, 1.024, rings=1, a0=pupil - 4), iris, iris_mat),
           "Eye_light": ((onlens(petals) if isinstance(petals, Geo) else cap(lambda a: pupil + (a_iris - 5 - pupil) * petals(a), 1.034, 40, 2, pupil - 1.5)).xf(G), light, "n"),
           "Pupil": (cap(pupil, 1.050, 24, 1, squash=slit).xf(G), pupil_rgb, "")}
    c = lambda x, y, a, r, n=16: cap(a, r, n, 1).xf(frame((0, 0, 0), G[:3, :3] @ V(x, y, 1)))
    sh = [c(0.30, 0.42, 13.5, 1.066), c(-0.32, -0.34, 7.5, 1.062, 10), c(0.44, 0.02, 3.8, 1.060, 8)]
    if glint:
        sh.append(glint.xf(G))
    res["Eye_shine"] = (join(*sh), WHITE, "n")
    lids, lines = [], []
    if lid is not None:
        g, e = lid_(62 - 78 * lid, 104, 1.095)
        lids.append(g.xf(R("z", -tilt))), lines.append(tube(e, 0.052 * np.sin(np.linspace(0.25, math.pi - 0.25, len(e))), 4).xf(R("z", -tilt)))
    if low is not None:
        g, e = lid_(62 - 78 * low, 104, 1.088)
        lids.append(g.xf(R("z", 180 + tilt * 0.3)))
    if lids:
        res["lid"] = (join(*lids), lid_rgb, "")
    if lines and liner:
        res["Eye_rim2"] = (join(*lines), liner, "")
    for key, (g, col, mt) in res.items():
        g = g.xf(E)
        for s in sides:
            h = g if s > 0 else g.mirror()
            h = h.xf(m) if m is not None else h
            f.add(lidpart if key == "lid" else "Eye_rim" if key == "Eye_rim2" else key, h, col, mt)
    p = np.asarray(pos, float)
    o = unit(np.asarray(out, float))
    if m is not None:
        p, o = (m @ np.append(p, 1))[:3], unit(m[:3, :3] @ o)
        size = size * np.linalg.norm(m[:3, 0])
    f.eye = (p, o, size)


rays_ = lambda n, sharp=1.0, lo=0.25, hi=1.0, ph=0.0: (lambda a: lo + (hi - lo) * (0.5 + 0.5 * math.cos(n * (a - ph))) ** sharp)


# ------------------------------------------------------------------------------- drawings on the skin
class Draw:
    """flat strips in a plane (x forward, y up, z out); every strip is two triangles a step"""

    def __init__(self, h=0.016):
        self.h, self.g = h, []

    def line(self, pts, w, z=0.0):
        p = np.asarray(pts, float).reshape(-1, 2)
        w = np.broadcast_to(np.asarray(w, float), (len(p),))
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        s = np.stack([-d[:, 1], d[:, 0]], 1) * w[:, None]
        v = np.concatenate([np.stack([p + s, p - s], 1).reshape(-1, 2), ], 0)
        v = np.column_stack([v, np.full(len(v), self.h + z)])
        self.g.append(Geo(v, np.repeat(V(0, 0, 1)[None], len(v), 0), grid_faces(len(p), 2, False)))
        return self

    def poly(self, pts, z=0.0):
        p = np.asarray(pts, float)
        v = np.vstack([p, p.mean(0)[None]])
        v = np.column_stack([v, np.full(len(v), self.h + z)])
        n = len(p)
        self.g.append(Geo(v, np.repeat(V(0, 0, 1)[None], n + 1, 0), [(i, (i + 1) % n, n) for i in range(n)]))
        return self

    def disc(self, c, r, n=10, z=0.0, ph=0.0):
        a = np.linspace(0, TAU, n, endpoint=False) + ph
        return self.poly(np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r], 1), z)

    def ring(self, c, r, w, n=16, a0=0.0, a1=360.0, z=0.0):
        a = np.radians(np.linspace(a0, a1, n + 1))
        return self.line(np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r], 1), w, z)

    def geo(self, m=None):
        g = join(*self.g)
        return g if m is None else g.xf(m)


def lay(f, b, cuts, t0, d0, g, tag, rgb, mat="", pair=True, piece=None):
    """wraps a flat drawing round the body: its origin at (t0, d0), x toward the nose, y up the flank, z out"""
    w, hu, hd = b.get(b.prof, t0)
    r = (w + max(hu, hd)) / 2
    P, N, ts = [], [], []
    for p, n in zip(g.v, g.n):
        t, d = t0 - p[0] / b.length, d0 + math.degrees(p[1] / r)
        nn = b.nrm(t, d)
        fw = -b.back(t)
        fw = unit(fw - nn * (fw @ nn))
        u = np.cross(nn, fw)
        P.append(b.pt(t, d) + nn * p[2]), N.append(unit(fw * n[0] + u * n[1] + nn * n[2])), ts.append(t)
    P, N, ts = np.array(P), np.array(N), np.array(ts)
    own = np.array([b.seg(cuts, x) for x in ts[g.f].mean(1)])
    for o in np.unique(own):
        q = Geo(P, N, g.f[own == o])
        f.add(piece or f"{b.names[o]}_{tag}", both(q) if pair else q, rgb, mat)


# ------------------------------------------------------------------------------- bodies, blades, crystals
def gembody(f, b, cuts, rows, m, colour, limb="SpineV1", seed=1, jit=0.35, dent=0.035):
    """A body cut like a gem. rows = rings a segment, m = corners a ring; colour(t, degrees, random) -> (tag, rgb)"""
    r = random.Random(seed)
    b.names = ["Head"] + [f"{limb}_{k}" for k in range(len(cuts) - 2)]
    T_, own = [], []
    for k in range(len(cuts) - 1):
        us = np.linspace(0, 1, rows[k] + 1)
        us = us ** 1.7 if k == 0 else us
        for t in (cuts[k] + (cuts[k + 1] - cuts[k]) * us)[1 if k else 0:]:
            T_.append(t), own.append(k)
    st = 360 / m
    G, A = [], []
    for i, t in enumerate(T_):
        edge = any(abs(t - c) < 1e-9 for c in cuts)
        row, an = [], []
        for j in range(m):
            a = 90 + (j + 0.5 * (i % 2)) * st
            tt = t if edge else t + r.uniform(-1, 1) * jit * 0.5 * min(T_[i + 1] - t, t - T_[i - 1])
            a += 0 if edge and i == 0 else r.uniform(-1, 1) * jit * st * 0.35
            row.append(b.pt(tt, a, 1 - r.random() * dent)), an.append(a)
        G.append(row), A.append(an)
    faces = {}

    def tri(k, ps, t, c):
        d = (ps[0] + ps[1] + ps[2]) / 3 - c
        a = math.degrees(math.atan2(d @ b.up(t), d[0]))
        faces.setdefault((k, *colour(t, a, r.random())), []).append((ps, c))
    for i in range(len(T_) - 1):
        k = own[i + 1]
        t = (T_[i] + T_[i + 1]) / 2
        c = b.c(t)
        for j in range(m):
            j2 = (j + 1) % m
            p, q = G[i], G[i + 1]
            quad = ((p[j], p[j2], q[j]), (p[j2], q[j2], q[j])) if i % 2 == 0 else ((p[j], q[j2], q[j]), (p[j], p[j2], q[j2]))
            for x in quad:
                tri(k, x, t, c)
    # the part of every piece that reaches into the one in front, so a bend shows no gap
    for k in range(1, len(cuts) - 1):
        t0 = cuts[k]
        i = T_.index(next(t for t in T_ if abs(t - t0) < 1e-9))
        c1 = b.c(t0 - 0.6 * (cuts[k] - cuts[k - 1]) * min(1, float(np.mean(b.get(b.prof, t0))) * 1.0))
        o = b.c(t0)
        for j in range(m):
            q0, q1 = G[i][j], G[i][(j + 1) % m]
            r0, r1 = c1 + (q0 - o) * 0.9, c1 + (q1 - o) * 0.9
            for x in ((q0, q1, r1), (q0, r1, r0), (r0, r1, c1)):
                tri(k, x, t0, o)
    e = b.c(1.0)
    for j in range(m):
        tri(len(cuts) - 2, (G[-1][j], G[-1][(j + 1) % m], e + b.back(1.0) * 0.03), 1.0, b.c(0.985))
    for (k, tag, rgb), lst in faces.items():
        gs = []
        for ps, c in lst:
            p = np.array(ps)
            n = np.cross(p[1] - p[0], p[2] - p[0])
            if np.linalg.norm(n) < 1e-9:
                continue
            n = unit(n)
            n = n if n @ (p.mean(0) - c) > 0 else -n
            gs.append(Geo(p, np.repeat(n[None], 3, 0), [(0, 1, 2)]))
        f.add(b.names[k] + tag, join(*gs), rgb)


def foil(lead, trail, th, up, nc=(0.0, 0.10, 0.34, 0.70, 1.0), edge=0, tip=None, crisp=False, groups=None, wave=0.0, waves=3.0):
    """A wing or a flipper between two curves (front and back edge, root to tip). th = thickness at each station.
    Returns (main, trim): the trim is the last `edge` strips along the back and everything beyond station `tip`.
    groups = a number for every strip instead: returns one Geo a number; wave lets the borders between them run in waves."""
    L, Q = np.asarray(lead, float), np.asarray(trail, float)
    n, th = len(L), np.broadcast_to(np.asarray(th, float), (len(L),))
    mid = (L + Q) / 2
    sp = np.gradient(mid, axis=0)
    N = np.cross(sp, Q - L)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    N[np.sum(N * np.asarray(up, float), 1) < 0] *= -1
    c = np.array(nc)
    shape = 1.45 * np.sqrt(c) * (1 - c) ** 0.8 * 1.3 + 0.0
    shape /= shape.max()
    m = len(c)
    C = c[None] + wave * np.sin(np.linspace(0, waves * TAU, n))[:, None] * 4 * (c * (1 - c))[None]
    F = grid_faces(n, m, False)
    si, ci = np.repeat(np.arange(n - 1), (m - 1) * 2), np.tile(np.repeat(np.arange(m - 1), 2), n - 1)
    trim = (ci >= m - 1 - edge) | ((si >= tip) if tip is not None else False)
    own = trim.astype(int) if groups is None else np.array(groups)[ci]
    out = [[] for _ in range(own.max() + 1 if groups is not None else 2)]
    for s in (1, -1):
        P = L[:, None] + (Q - L)[:, None] * C[:, :, None] + N[:, None] * (s * th[:, None, None] * shape[None, :, None] / 2 + s * 0.003)
        v = P.reshape(-1, 3)
        nn = smooth(v, F)
        nn = nn if np.sum(nn * np.repeat(N * s, m, 0)) > 0 else -nn
        for k in range(len(out)):
            sel = own == k
            if sel.any():
                out[k].append(flat(v, F[sel], out=np.repeat((N * s)[None], 1, 0)[0][si[sel]]) if crisp else Geo(v, nn, F[sel]))
    return tuple(join(*g) if g else None for g in out)


def shard(p, d, ln, r, seg=6, spin=0.0, sink=0.12, rng=None):
    """A crystal: uneven shoulders and a point off to one side. Returns (light faces, dark faces)."""
    rng = rng or random.Random(1)
    M = frame(np.asarray(p, float) - unit(np.asarray(d, float)) * sink, d)
    h = ln + sink
    a = np.linspace(0, TAU, seg, endpoint=False) + spin
    base = [(math.cos(x) * r * 0.78, math.sin(x) * r * 0.78, 0) for x in a]
    sh = [(math.cos(x) * r, math.sin(x) * r, h * (0.70 + 0.09 * math.cos(x - spin) + rng.uniform(-0.05, 0.05))) for x in a]
    top = (r * 0.28 * math.cos(spin), r * 0.28 * math.sin(spin), h)
    v = np.array(base + sh + [top])
    A, B = [], []
    for i in range(seg):
        j = (i + 1) % seg
        (A if i % 2 else B).extend([(i, j, j + seg), (i, j + seg, i + seg)])
        (B if i % 2 else A).append((i + seg, j + seg, 2 * seg))
    return tuple(flat(v, x, centre=V(0, 0, h * 0.4)).xf(M) for x in (A, B))


def blade(p, d, nrm, ln, w, th):
    """A feather of ice: a long flat crystal with a ridge down the middle. Returns (light half, dark half)."""
    p, d = np.asarray(p, float), unit(np.asarray(d, float))
    n = unit(np.asarray(nrm, float) - d * (np.asarray(nrm, float) @ d))
    s, c = np.cross(d, n), p + d * ln * 0.5
    v = [p - s * w * 0.34, p + s * w * 0.34, p + d * ln * 0.72 - s * w * 0.5, p + d * ln * 0.60 + s * w * 0.5, p + d * ln, p + n * th / 2, p - n * th / 2, p + d * ln * 0.66 + n * th / 2, p + d * ln * 0.66 - n * th / 2]
    return tuple(flat(v, [t for a, b in ((5, 7), (6, 8)) for t in ((q, q + 2, b), (q, b, a), (q + 2, 4, b))], centre=c) for q in (0, 1))


def icewing(ax, back, up, arm, lens, bw, th, first=1):
    """A flipper whose arm carries a row of ice feathers: ax = its line, root to tip. Returns (arm, light, dark)."""
    n = len(ax)
    along = np.gradient(ax, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    A, B = [], []
    for i in range(first, n):
        u = i / (n - 1)
        d = unit(back * (1.0 - 0.72 * u ** 2) + along[i] * (0.18 + 0.95 * u ** 2))
        g = blade(ax[i] - d * 0.05, d, np.asarray(up, float) + d * 0.20 - along[i] * 0.16, np.interp(u, np.linspace(0, 1, len(lens)), lens) * (1.0 if i % 2 else 0.86), bw * (1 - 0.35 * u), th * (1 - 0.4 * u))
        A.append(g[0]), B.append(g[1])
    u = np.linspace(0, 1, n)
    w = arm * np.interp(u, [0, 0.25, 0.75, 1], [1.0, 1.0, 0.62, 0.20])
    k = (1 + 0.20 * (np.arange(n) % 2))
    g, _ = foil(ax - back * (w * k)[:, None], ax + back * (w * 0.75)[:, None], th * 2.0 * (1 - 0.55 * u), up, nc=(0, 0.22, 0.55, 1.0), crisp=True)
    return g, join(*A), join(*B)


def scalerow(b, t0, reach, n, grow, a0=0.0, wide=1.12, skip=None, k=5):
    """a ring of round scales lying on the skin, lifting toward the back"""
    out = []
    x = np.linspace(-1, 1, k)
    for i in range(n):
        dg = a0 + 360 * i / n
        if skip and skip(dg % 360):
            continue
        w = 180 / n * wide
        edge = [(-1, 0.0)] + [(math.sin(q * math.pi / 2), 0.42 + 0.58 * math.cos(q * math.pi / 2)) for q in x] + [(1, 0.0)]
        rim = [b.pt(t0 + reach * v, dg + u * w, 1.0 + (grow - 1.0) * (0.35 + 0.65 * v)) for u, v in edge]
        low = [b.pt(t0 + reach * v, dg + u * w, 0.985) for u, v in edge]
        mid = b.pt(t0 + reach * 0.42, dg, 1.0 + (grow - 1.0) * 1.35)
        m, c = len(rim), b.c(t0 + reach * 0.4)
        out.append(flat(rim + [mid], [(j, (j + 1) % m, m) for j in range(m)], centre=c))
        out.append(flat(rim + low, [t for j in range(1, m - 2) for t in ((j, j + 1, m + j + 1), (j, m + j + 1, m + j))], centre=np.mean(rim, 0) * 0.5 + np.mean(low, 0) * 0.5))
    return join(*out)


def smile(f, b, line, rgb, w=0.024, n=11, grow=1.008):
    """a mouth from corner to corner: line = (t, degrees) from the middle of the lip to the right corner"""
    p = curve([(t, d, 0) for t, d in line], n)
    q = np.array([b.pt(t, d, grow) for t, d, _ in p])
    q[:, 0] = np.abs(q[:, 0])
    pts = np.vstack([q[::-1], (q * V(-1, 1, 1))[1:]])
    s = np.concatenate([np.linspace(0.35, 1, n), np.linspace(1, 0.35, n)[1:]])
    f.add("Mouth", tube(pts, w * s, 6), rgb)


# ------------------------------------------------------------------------------- Secret: Crystal Whale
@fish("Crystal Whale", "Secret", cam=-58, tilt=13)
def crystal_whale(f):
    pale, ice, deep, white = (206, 244, 255), (150, 226, 255), (84, 176, 246), (250, 254, 255)
    abyss, sea, light, belly = (16, 62, 156), (36, 118, 220), neon((60, 224, 255)), (232, 247, 255)
    r = random.Random(7)
    b = Body([(0, 1.95, -0.14), (0, 1.20, -0.02), (0, 0.35, 0.10), (0, -0.55, 0.08), (0, -1.30, 0.14), (0, -2.00, 0.46)],
             [(0, 0.38, 0.30, 0.34), (0.10, 0.56, 0.44, 0.52), (0.26, 0.75, 0.66, 0.74), (0.42, 0.76, 0.68, 0.72), (0.60, 0.54, 0.52, 0.48), (0.80, 0.26, 0.30, 0.26), (0.93, 0.13, 0.17, 0.15), (1, 0.10, 0.12, 0.11)], square=0.92, nose=0.10)
    cuts = [0, 0.47, 0.60, 0.73, 0.86, 1.0]

    def colour(t, a, q):
        """old deep ice low on the flanks, lighter and lighter toward the crown, as if lit from inside"""
        a = a if -90 < a < 90 else 180 - a if a >= 90 else -180 - a
        if a < -36 + 6 * math.sin(t * 9):
            return "_belly", belly
        x = (a + 36) / 126 + (q - 0.5) * 0.30 - 0.06 * (t > 0.44) + 0.10 * (t < 0.10) - 0.42 * math.exp(-((t - 0.395) / 0.12) ** 2 - ((a - 12) / 36) ** 2)
        return ("_sea", sea) if x < 0.24 else ("_deep", deep) if x < 0.50 else ("", ice) if x < 0.84 or t > 0.465 else ("_pale", pale)
    gembody(f, b, cuts, [9, 2, 2, 2, 2], 16, colour, seed=4)
    # pleats of the throat: old blue ice showing through
    for d in (-38, -52, -66, -80):
        p = np.array([(0.05 + 0.40 * u, d + 5 * math.sin(u * 3)) for u in np.linspace(0, 1, 9)])
        f.add("Head_deep", both(wire([b.pt(t, a, 1.0) for t, a in p], 0.020 * np.sin(np.linspace(0.3, 2.9, 9)), 4)), deep)
    smile(f, b, [(0.010, 208), (0.06, 207), (0.12, 201), (0.165, 188), (0.185, 176)], abyss, 0.030)
    # the eye: a frozen star in deep blue
    wonder(f, b.pt(0.185, 13, 0.92), (0.95, 0.28, 0.10), 0.255, (244, 252, 255), abyss, (28, 108, 236), light, rays_(6, 3.0, 0.12), look=(0.06, 0.02), lid=0.18, tilt=-7, lid_rgb=deep, liner=abyss, low=0.02,
           glint=join(*[star((0.62 * math.cos(q), 0.62 * math.sin(q), 0.84), 0.055, (0.62 * math.cos(q), 0.62 * math.sin(q), 0.84), points=4, inner=0.35, thick=0.2) for q in np.arange(6) * TAU / 6 + TAU / 12]))
    # ---- the crown: a glacier's worth of crystals, light shut up inside the great ones
    big = {"pale": [], "white": [], "clear": [], "core": []}

    def grow(t, deg, ln, rr, lean, turn=0.0, clear=False, to=None):
        p, n = b.pt(t, deg, 0.94), b.nrm(t, deg)
        d = unit(n + b.back(t) * lean + V(1, 0, 0) * turn)
        if clear:
            A, B = shard(p, d, ln, rr, 6, r.uniform(0, 1), rng=r)
            big["clear"].append(join(A, B))
            A, B = shard(p, d, ln * 0.80, rr * 0.52, 5, r.uniform(0, 1), rng=r)
            big["core"].append(join(A, B))
            return
        A, B = shard(p, d, ln, rr, 6 if rr > 0.10 else 5, r.uniform(0, 1), rng=r)
        if to:
            f.add(f"{to}_crystal", A, white), f.add(to, B, ice)
        else:
            big["white"].append(A), big["pale"].append(B)
    grow(0.300, 90, 1.42, 0.235, 0.22, clear=True)
    for t, deg, ln, rr, lean in ((0.215, 90, 1.02, 0.175, -0.34), (0.385, 90, 1.16, 0.190, 0.62), (0.280, 66, 0.98, 0.165, 0.02), (0.280, 114, 0.98, 0.165, 0.02), (0.355, 62, 0.84, 0.150, 0.62), (0.355, 118, 0.84, 0.150, 0.62)):
        grow(t, deg, ln, rr, lean, clear=True)
    for t, deg, ln, rr, lean in ((0.150, 90, 0.52, 0.105, -0.50), (0.185, 72, 0.56, 0.10, -0.42), (0.185, 108, 0.56, 0.10, -0.42), (0.250, 78, 1.16, 0.115, -0.10), (0.250, 102, 1.16, 0.115, -0.10), (0.335, 78, 1.30, 0.11, 0.46), (0.335, 102, 1.30, 0.11, 0.46),
                                 (0.225, 52, 0.60, 0.115, -0.15), (0.225, 128, 0.60, 0.115, -0.15), (0.315, 46, 0.58, 0.12, 0.25), (0.315, 134, 0.58, 0.12, 0.25), (0.395, 48, 0.52, 0.11, 0.70), (0.395, 132, 0.52, 0.11, 0.70), (0.440, 74, 0.80, 0.115, 0.85), (0.440, 106, 0.80, 0.115, 0.85),
                                 (0.265, 38, 0.32, 0.085, 0.0), (0.265, 142, 0.32, 0.085, 0.0), (0.360, 36, 0.30, 0.08, 0.5), (0.360, 144, 0.30, 0.08, 0.5)):
        grow(t, deg, ln, rr, lean)
    f.add("Crest_clear", join(*big["clear"]), (150, 230, 255), "t45"), f.add("Crest_core", join(*big["core"]), light, "n")
    f.add("Crest_pale", join(*big["pale"]), ice), f.add("Crest_white", join(*big["white"]), white)
    # and on down the back to the tail
    for k, (t, h) in enumerate(((0.500, 0.74), (0.560, 0.60), (0.630, 0.52), (0.690, 0.42), (0.760, 0.36), (0.820, 0.28), (0.890, 0.24))):
        to = b.names[b.seg(cuts, t)]
        grow(t, 90, h, 0.115 * (1.1 - 0.6 * t), 0.75, to=to)
        for s in (1, -1):
            grow(t + 0.012, 90 + s * 30, h * 0.58, 0.085 * (1.1 - 0.6 * t), 0.75, to=to)
    f.flank = b.pt(0.44, 6)
    # ---- the flank: a great snowflake with light in it, and window frost growing away from it
    fl = Draw(0.022)
    for i in range(6):
        a = TAU * i / 6 + math.pi / 6
        u, v = V(math.cos(a), math.sin(a)), V(-math.sin(a), math.cos(a))
        fl.line([u * 0.09, u * 0.40], [0.030, 0.020])
        for q, ln in ((0.18, 0.13), (0.28, 0.11)):
            for s in (1, -1):
                fl.line([u * q, u * (q + ln * 0.72) + v * s * ln * 0.72], [0.020, 0.012])
        fl.poly([u * 0.38 + v * 0.035, u * 0.47, u * 0.38 - v * 0.035, u * 0.33])
    fl.ring((0, 0), 0.085, 0.020, 6)
    fl.disc((0, 0), 0.036, 6)
    lay(f, b, cuts, 0.392, 9, fl.geo(S(1.22, 1.22, 1)), "", light, "n", piece="Head_frostlight")
    fr = Draw(0.034)  # a bright vein down the middle of every arm, like light caught in glass
    for i in range(6):
        a = TAU * i / 6 + math.pi / 6
        u, v = V(math.cos(a), math.sin(a)), V(-math.sin(a), math.cos(a))
        fr.line([u * q for q in (0.14, 0.23, 0.32, 0.41, 0.50)], [0.013, 0.012, 0.010, 0.008, 0.003])
        for s in (1, -1):
            fr.line([u * 0.24, u * 0.24 + (u + v * s) * 0.075], [0.009, 0.003])
    lay(f, b, cuts, 0.392, 9, fr.geo(), "crystal", white)
    fr = Draw(0.018)

    def flake(c, k, ph, w=1.0, arms=6):
        c = V(*c)
        for i in range(arms):
            a = TAU * i / arms + ph
            u, v = V(math.cos(a), math.sin(a)), V(-math.sin(a), math.cos(a))
            fr.line([c, c + u * k], [0.022 * w, 0.010 * w])
            for s in (1, -1):
                fr.line([c + u * k * 0.48, c + u * k * 0.76 + v * s * k * 0.30], [0.016 * w, 0.008 * w])
        fr.disc(c, 0.050 * w, 6)
    flake((-0.86, 0.12), 0.27, 0.3), flake((-1.42, 0.02), 0.20, 0.1, 0.85), flake((-0.62, -0.30), 0.13, 0.5, 0.7), flake((-1.86, 0.02), 0.13, 0.4, 0.7), flake((-1.14, -0.16), 0.11, 0.2, 0.6)
    for x, y, k in ((-0.60, 0.36, 0.045), (-1.13, 0.22, 0.040), (-0.92, -0.26, 0.034), (-1.64, 0.14, 0.032), (-1.62, -0.12, 0.028), (-0.50, 0.60, 0.035), (0.02, -0.58, 0.03)):
        fr.poly([(x + k * 1.0, y), (x, y + k * 1.7), (x - k * 1.0, y), (x, y - k * 1.7)])
    lay(f, b, cuts, 0.380, 2, fr.geo(), "crystal", white)
    if any(k.startswith("Head_crystal") for k in f.parts):
        f.parts[next(k for k in f.parts if k.startswith("Crest_white"))] += f.parts.pop(next(k for k in f.parts if k.startswith("Head_crystal")))
    # ---- the long arms of a humpback, feathered with blades of ice like a great wing
    root = b.pt(0.315, -34, 0.78)
    ax = curve([root, root + V(0.46, -0.06, -0.24), root + V(0.90, -0.44, -0.58), root + V(1.16, -1.06, -0.86)], 11)
    arm, A, B = icewing(ax, unit(V(-0.12, -0.94, 0.30)), (0.70, 0.20, 0.70), 0.125, (0.50, 0.74, 0.88, 0.84, 0.62), 0.300, 0.085)
    for sd, tg in ((1, "R"), (-1, "L")):
        q = (lambda g: g) if sd > 0 else (lambda g: g.mirror())
        f.add(f"Fin_pectoral_{tg}", q(arm), deep), f.add(f"Fin_pectoral_{tg}", q(A), white), f.add(f"Fin_pectoral_{tg}", q(B), ice)
    # flukes: a crescent of the same blades
    e = b.c(0.965)
    ax = curve([e + V(0.02, 0.10, 0), e + V(0.46, 0.02, 0.20), e + V(0.90, -0.24, 0.48), e + V(1.16, -0.66, 0.76)], 10)
    arm, A, B = icewing(ax, unit(V(0.10, -1, -0.22)), (-0.6, -0.2, 0.8), 0.095, (0.46, 0.62, 0.74, 0.72, 0.56), 0.270, 0.075, first=0)
    last = b.names[-1]
    f.add(last + "_deep", both(arm), deep), f.add(last + "_crystal", both(A), white), f.add(last, both(B), ice)
    # brows of rime, snow in the air
    br = [join(*shard(b.pt(t, d, 0.97), unit(b.nrm(t, d) + b.back(t) * 0.9), ln, 0.040, 5, 0.2, 0.05, r)) for t, d, ln in ((0.135, 42, 0.15), (0.165, 46, 0.21), (0.200, 46, 0.24), (0.238, 42, 0.18))]
    f.add("Crest_white", both(join(*br)), white)
    f.add("Crest_core", join(*[star((x, y, z), k, (-0.75, 0.6, 0.2), points=4, inner=0.26, thick=0.25) for x, y, z, k in ((0.62, 1.30, 1.10, 0.13), (-0.42, 1.50, 1.36, 0.10), (0.70, 0.10, 1.98, 0.12), (-0.6, -0.35, 1.95, 0.10), (0.35, -1.15, 1.32, 0.11), (0.2, 1.0, 1.98, 0.08))]), light, "n")


# ------------------------------------------------------------------------------- Mythic: Galaxy Whale
def spiral(R0, arms, turns, w, n=22, r0=0.10, phase=0.0, h=0.03):
    """the arms of a galaxy as strips that swell in the middle and end in a point, with a ridge so the light catches them"""
    out = []
    for k in range(arms):
        t = np.linspace(0, 1, n)
        a = phase + k * TAU / arms + t * turns * TAU
        r = R0 * (r0 + (1 - r0) * t ** 0.85)
        ww = R0 * w * np.sin(np.pi * np.clip(t * 0.93 + 0.05, 0, 1)) ** 0.75 + 0.002
        c = np.stack([np.cos(a), np.sin(a)], 1)
        v = np.concatenate([np.column_stack([c * (r + ww * s)[:, None], np.full(n, z) * np.minimum(1, 1.2 - t * 0.5)]) for s, z in ((-1, h * 0.35), (0.1, h), (1, h * 0.35))])
        nn = np.concatenate([np.column_stack([c * s * 0.5, np.ones(n)]) for s in (-1, 0, 1)])
        fs = np.array([q for j in range(2) for i in range(n - 1) for q in ((j * n + i, j * n + i + 1, (j + 1) * n + i + 1), (j * n + i, (j + 1) * n + i + 1, (j + 1) * n + i))])
        out.append(Geo(v, nn / np.linalg.norm(nn, axis=1, keepdims=True), fs))
    return join(*out)


@fish("Galaxy Whale", "Mythic", cam=-56, tilt=15)
def galaxy_whale(f):
    night, dusk, plum, belly = (32, 20, 136), (82, 40, 196), (150, 50, 214), (126, 104, 236)
    pink, cy, gold, starw = neon((255, 84, 206)), neon((70, 214, 255)), neon((255, 226, 130)), (255, 250, 226)
    ink = (14, 8, 48)
    r = random.Random(21)
    # a long, calm whale on its way up: the tail lifts into the sky
    b = Body([(0, 1.85, 0.16), (0, 1.15, 0.10), (0, 0.35, 0.02), (0, -0.50, -0.02), (0, -1.25, 0.16), (0, -1.90, 0.62), (0, -2.30, 1.08)],
             [(0, 0.46, 0.40, 0.40), (0.08, 0.58, 0.52, 0.52), (0.22, 0.72, 0.66, 0.66), (0.38, 0.72, 0.66, 0.64), (0.55, 0.52, 0.50, 0.46), (0.74, 0.27, 0.30, 0.27), (0.90, 0.13, 0.16, 0.14), (1, 0.09, 0.11, 0.10)], square=0.96, nose=0.11)
    cuts = [0, 0.45, 0.59, 0.72, 0.85, 1.0]
    skin = lambda k: mix(night, (62, 28, 156), k / 4)
    body(f, b, cuts, skin, belly, limb="SpineV1", first="Head", rings=2, nb=16, nl=7, low=202, poke=0.0, rings0=9)
    # a milky way in the skin: one long cloud from the cheek to the tail, a second colour inside it
    sides = lambda q: [x for t, d, dt, da in q for x in ((t, d, dt, da), (t, 180 - d, dt, da))]
    paint(f, b, cuts, skin, sides([(0.10, -4, 0.085, 17), (0.22, 6, 0.10, 30), (0.42, 20, 0.17, 48), (0.60, 40, 0.10, 34), (0.73, 62, 0.07, 32), (0.85, 78, 0.07, 24)]), dusk, tag="dusk")
    keep = b.names
    b.names = [n + "_dusk" for n in keep]
    for nm in b.names:
        f.parts.setdefault(f"{nm}__c%02X%02X%02X" % dusk, [])
    paint(f, b, cuts, dusk, sides([(0.42, 20, 0.135, 38), (0.57, 40, 0.07, 19), (0.70, 60, 0.05, 17)]), plum, tag="x")
    b.names = keep
    for nm in list(f.parts):  # (the inner clouds share the name of the outer ones, and nothing empty stays)
        gs = [g for g in f.parts.pop(nm) if len(g.f)]
        if gs:
            f.parts.setdefault(nm.replace("_dusk_x", "_veil"), []).extend(gs)
    for d in (-36, -50, -64, -78):
        f.add("Head_dusk", both(wire([b.pt(0.05 + 0.36 * u, d + 4 * math.sin(u * 3), 1.0) for u in np.linspace(0, 1, 8)], 0.018 * np.sin(np.linspace(0.3, 2.9, 8)), 3)), dusk)
    smile(f, b, [(0.010, 204), (0.05, 204), (0.10, 200), (0.150, 187), (0.170, 176)], ink, 0.028)
    # the gentle eye: a small galaxy turns in it
    tw = join(cap(31, 1.0, 26, 1, 24).xf(S(1, 1, 1)), spiral(0.735, 5, 0.26, 0.085, 9, 0.60, 0.4, 0.0))
    dot_ = join(*[cap(q, 1.052, 8, 1).xf(frame((0, 0, 0), V(x, y, 1))) for x, y, q in ((-0.10, 0.20, 2.6), (0.16, -0.22, 2.8), (-0.24, 0.04, 2.0), (0.02, -0.06, 1.8))])
    wonder(f, b.pt(0.175, 8, 0.92), (0.95, 0.28, 0.08), 0.250, (250, 244, 255), ink, (74, 30, 206), pink, tw, look=(0.05, 0.03), lid=0.24, tilt=-13, lid_rgb=dusk, liner=ink, low=0.08, glint=dot_, lidpart="Head_dusk")
    # ---- the galaxy on the flank: a hole into deep space, dim outer arms, bright inner ones, a golden heart, dust of stars
    f.flank = b.pt(0.405, 17)
    g0, sq = (0.410, 19), S(1.12, 0.86, 1)
    n = 32
    a = np.linspace(0, TAU, n, endpoint=False)
    ring_ = lambda q, h: np.stack([np.cos(a) * q, np.sin(a) * q, a * 0 + h], 1)
    v = np.concatenate([ring_(q, 0.012) for q in (0.0, 0.30, 0.60)])
    lay(f, b, cuts, *g0, Geo(v, np.tile([0, 0, 1.0], (len(v), 1)), grid_faces(3, n, True)).xf(sq), "", ink, piece="Eye_rim")
    v = np.concatenate([ring_(0.590, 0.016), ring_(0.665 + 0.035 * (np.arange(n) % 4 == 0) - 0.030 * (np.arange(n) % 4 == 1), 0.012)])  # its rim is torn into little flames that turn with it
    lay(f, b, cuts, *g0, Geo(v, np.tile([0, 0, 1.0], (len(v), 1)), grid_faces(2, n, True)).xf(sq), "", plum, piece="Head_veil")
    lay(f, b, cuts, *g0, spiral(0.60, 2, 0.80, 0.150, 15, phase=0.32, h=0.020).xf(T(0, 0, 0.014) @ sq), "", dusk, piece="Head_dusk")
    for g, col, nm in ((spiral(0.61, 2, 0.84, 0.074, 18, phase=0.55, h=0.034), pink, "Head_galaxya"), (spiral(0.57, 2, 0.80, 0.036, 15, phase=0.55 + math.pi / 2, h=0.030), cy, "Head_galaxyb")):
        lay(f, b, cuts, *g0, g.xf(T(0, 0, 0.016) @ sq), "", col, "n", piece=nm)
    lay(f, b, cuts, *g0, ell((0, 0, 0.015), (0.120, 0.100, 0.080), 12, 6), "", gold, "n", piece="Head_core")
    dust = [star((math.cos(x) * q * 1.12, math.sin(x) * q * 0.86, 0.030), k, (0, 0, 1), points=4, inner=0.28, thick=0.22, up=(0, 1, 0)) for x, q, k in ((0.9, 0.40, 0.050), (2.2, 0.50, 0.062), (3.5, 0.36, 0.044), (4.4, 0.54, 0.056), (5.5, 0.44, 0.050))]
    dust += [speck((math.cos(x) * q * 1.12, math.sin(x) * q * 0.86, 0.030), (0, 0, 1), k, 4, 0.3) for x, q, k in ((0.35, 0.50, 0.020), (1.35, 0.30, 0.018), (1.75, 0.56, 0.024), (2.75, 0.32, 0.018), (3.0, 0.58, 0.022), (3.9, 0.52, 0.018), (4.9, 0.30, 0.020), (5.1, 0.58, 0.022), (5.95, 0.58, 0.018))]
    lay(f, b, cuts, *g0, join(*dust), "", gold, "n", piece="Head_core")
    # ---- stars, and a constellation along the back that draws a little whale's tail
    for k in range(4):
        st = []
        for i in range((24, 9, 8, 6, 5)[k]):
            t = cuts[k] + (cuts[k + 1] - cuts[k]) * r.uniform(0.08, 0.94)
            d = r.uniform(-14, 194)
            if abs(t - 0.41) < 0.15 and min(d, 180 - d) < 62:
                continue
            if k == 0 and (t < 0.05 or (t < 0.25 and 25 < min(d, 180 - d) < 80) or math.hypot((t - 0.175) / 0.075, (min(d, 180 - d) - 8) / 30) < 1):
                continue
            st.append(speck(b.pt(t, d, 1.0), b.nrm(t, d), r.choice((0.016, 0.020, 0.028, 0.036)) * (1.0 if k < 4 else 0.7), 4, 0.35))
        for s in (1, -1):
            t, d = cuts[k] + (cuts[k + 1] - cuts[k]) * (0.5 if k else 0.62), 90 + s * (44 if k else 30)
            st.append(star(b.pt(t, d, 1.008), (0.110, 0.095, 0.080, 0.060, 0.045)[k], b.nrm(t, d), points=4, inner=0.24, thick=0.18))
        f.add(f"{b.names[k]}_star", join(*st), starw, "n")
    # and above the eye a constellation of its own: a little whale
    nodes = [(0.050, 66), (0.072, 46), (0.110, 40), (0.150, 52), (0.190, 58), (0.215, 48), (0.232, 64), (0.190, 58), (0.128, 66), (0.050, 66)]
    P_ = [b.pt(t, d, 1.004) for t, d in nodes]
    ln = [wire([p + (q - p) * x for x in (0.10, 0.5, 0.90)], 0.011, 3) for p, q in zip(P_[:-1], P_[1:])]
    f.add("Head_star", both(join(*ln, *[star(b.pt(t, d, 1.006), k, b.nrm(t, d), points=4, inner=0.32, thick=0.2) for (t, d), k in zip(nodes[:-2] + nodes[-2:-1], (0.050, 0.036, 0.042, 0.032, 0.040, 0.030, 0.044, 0.0301, 0.036)) if k != 0.0301])), starw, "n")
    # ---- a mane of nebula: veils down the back, night at the root, light at the edge
    def veil(t, h, lean, w, nm):
        p0, p1 = b.pt(t - w, 90, 0.88), b.pt(t + w, 90, 0.88)
        n_, bk = b.nrm(t, 90), b.back(t)
        u = np.linspace(0, 1, 9)
        o, end = b.pt(t, 90, 1.0), b.pt(t, 90, 1.0) + n_ * h * 0.92 + bk * h * (lean + 0.85)
        L = curve([p0, p0 + n_ * h * 0.52 + bk * h * lean * 0.12, o + n_ * h * 0.98 + bk * h * (lean + 0.10), end], 9)
        Q = curve([p1, p1 + n_ * h * 0.16 + bk * h * lean * 0.30, o + n_ * h * 0.60 + bk * h * (lean + 0.22), end], 9)
        a, e = foil(L, Q, 0.085 * (1 - 0.75 * u), (1, 0, 0), nc=(0.0, 0.25, 0.70, 1.0), edge=1, tip=6)
        f.add(nm + "_veil", a, plum), f.add("Head_galaxya" if nm == "Head" else nm + "_veiledge", e, pink, "n")
    for t, h, w in ((0.215, 0.52, 0.048), (0.300, 0.80, 0.060), (0.390, 0.78, 0.056), (0.480, 0.65, 0.048), (0.570, 0.50, 0.042), (0.665, 0.38, 0.036), (0.760, 0.27, 0.028)):
        veil(t, h, 0.75, w, b.names[b.seg(cuts, t)])
    # ---- wide wings: dusk at the shoulder, a nebula toward the back, light along the edge, stars at the tips
    n = 13
    u = np.linspace(0, 1, n)
    root = b.pt(0.300, -36, 0.84)
    lead = curve([root + V(0, 0.28, 0), root + V(0.64, 0.16, -0.10), root + V(1.26, -0.36, -0.34), root + V(1.66, -1.40, -0.82)], n)
    trail = curve([root + V(-0.05, -0.40, 0.04), root + V(0.38, -0.86, 0.06), root + V(0.86, -1.24, -0.16), root + V(1.66, -1.48, -0.82)], n)
    trail += np.stack([0 * u, -0.075 * np.abs(np.sin(u * math.pi * 4)), 0 * u], 1)
    fan_ = foil(lead, trail, 0.14 * np.linspace(1, 0.25, n), (0.4, 0, 1), nc=(0, 0.14, 0.46, 0.80, 1.0), groups=(0, 0, 1, 2), wave=0.055, waves=2.2)
    up = unit(np.cross(lead[6] - lead[2], lead[4] - trail[4]))
    up = up if up[2] > 0 else -up
    st = join(*[star(lead[i] + (trail[i] - lead[i]) * q + up * (0.074 - 0.045 * u[i]), k, up, points=4, inner=0.28, thick=0.25, up=(0, 1, 0)) for i, q, k in ((2, 0.30, 0.060), (4, 0.42, 0.085), (6, 0.24, 0.055), (8, 0.40, 0.070), (10, 0.36, 0.045))],
              *[speck(lead[i] + (trail[i] - lead[i]) * q + up * (0.070 - 0.045 * u[i]), up, k, 4, 0.4) for i, q, k in ((3, 0.60, 0.024), (5, 0.16, 0.022), (6, 0.58, 0.026), (7, 0.14, 0.020), (9, 0.20, 0.020), (3, 0.14, 0.022))])
    for sd, tg in ((1, "R"), (-1, "L")):
        q = (lambda g: g) if sd > 0 else (lambda g: g.mirror())
        for g, col, mt in zip(fan_, (dusk, plum, pink), ("", "", "n")):
            f.add(f"Fin_pectoral_{tg}", q(g), col, mt)
    # flukes like a crescent moon
    e, bk, up_ = b.c(0.975), b.back(0.97), b.up(0.97)
    m2 = 13
    P = lambda x, y, z: e + V(1, 0, 0) * x + bk * y + up_ * z
    lead = curve([P(0, -0.16, 0), P(0.42, -0.02, 0.12), P(0.92, 0.20, 0.32), P(1.26, 0.74, 0.58)], m2)
    trail = curve([P(0, 0.38, 0), P(0.32, 0.56, 0.10), P(0.76, 0.70, 0.26), P(1.26, 0.82, 0.58)], m2)
    g = foil(lead, trail, 0.12 * np.linspace(1, 0.3, m2), up_, nc=(0, 0.14, 0.42, 0.78, 1.0), groups=(0, 0, 1, 2), wave=0.05, waves=2.0)
    last = b.names[-1]
    f.add(last + "_dusk", both(g[0]), dusk), f.add(last + "_veil", both(g[1]), plum), f.add(last + "_veiledge", both(g[2]), pink, "n")
    # ---- its moon sails high over the back and draws a thread of light behind it
    c = lambda a: V(0.10 * math.cos(rad(a)), 0.10 + math.cos(rad(a)) * 1.72, 0.10 + math.sin(rad(a)) * 1.78)
    f.add("Head_galaxyb", wire([c(a) for a in np.linspace(142, 56, 20)], np.linspace(0.004, 0.034, 20), 4), cy, "n")
    mp = c(50)
    f.add("Head_moon", ell((0, 0, 0), 0.250, 16, 10).xf(T(*mp)), (236, 232, 250))
    from fish_batch4 import Ball
    L = Ball((0.250, 0.250, 0.250), 2.0)
    f.add("Head_belly", join(*[L.spot(d_, q, grow=1.02, seg=10, rings=1) for d_, q in (((-0.8, 0.3, 0.5), 0.34), ((-0.6, -0.6, 0.4), 0.22), ((-0.95, -0.1, -0.35), 0.26), ((0.8, 0.3, 0.5), 0.34), ((0.6, -0.6, 0.4), 0.22), ((0.95, 0.1, -0.35), 0.26), ((0.1, 0.4, 0.9), 0.24), ((0, 0.9, -0.2), 0.28))]).xf(T(*mp)), belly)
    f.add("Head_star", st, starw, "n"), f.add("Head_star", st.mirror(), starw, "n")
    f.add("Head_star", join(*[star((x, y, z), k, (-0.75, 0.6, 0.2), points=4, inner=0.24, thick=0.25) for x, y, z, k in ((0.4, 1.95, 0.85, 0.10), (-0.3, 0.35, 1.52, 0.09), (0.3, -0.55, 1.55, 0.12), (-0.3, 0.75, 2.12, 0.08))]), starw, "n")


# ------------------------------------------------------------------------------- turtles
def turtle_head(f, m, skin, low, beak, line, snout=1.0, cheek=1.0, seg=20, bpart="Head_beak", grin=1.0):
    """a rounded head with a short horny beak; local space: neck joint at the origin, +Y = forward"""
    q = snout
    st = [(-0.52, -0.05, 0.08, 0.09, 0.09), (-0.44, -0.02, 0.20, 0.18, 0.20), (-0.30, 0.02, 0.31, 0.25, 0.30), (-0.14, 0.05, 0.38, 0.29, 0.36 * cheek), (0.10, 0.07, 0.42, 0.28, 0.42 * cheek), (0.32, 0.02, 0.33, 0.24, 0.37 * cheek), (0.32 + 0.20 * q, -0.04, 0.22, 0.18, 0.27), (0.32 + 0.34 * q, -0.09, 0.13, 0.12, 0.17), (0.32 + 0.41 * q, -0.12, 0.05, 0.05, 0.07)]
    g = fb.loft(st, 13, seg, 0.95)
    lip = lambda y: -0.115 - 0.05 * np.clip((y - 0.45) / 0.3, 0, 1) + (0.10 + 0.06 * (grin - 1)) * np.clip((0.26 + 0.24 * (grin - 1) - y) / 0.3, 0, 1)
    top, bot = cut_geo(g, lambda x, y, z: z - lip(y))
    bk, top = cut_geo(top, lambda x, y, z: y - (0.40 + 0.18 * q * np.clip(z / 0.25, -0.3, 1)) + 0.12 * np.abs(x))
    f.add("Head", top.xf(m), skin), f.add("Head_belly", bot.xf(m), low), f.add(bpart, bk.xf(m), beak)
    a = np.linspace(-1, 1, 17)
    s_ = np.array(st)
    pts = []
    for u in a:
        w = abs(u)
        y = 0.32 + 0.405 * q - w ** 1.7 * (0.30 + 0.41 * q)
        hw = np.interp(y, s_[:, 0], s_[:, 4])
        cz, lo_ = np.interp(y, s_[:, 0], s_[:, 1]), np.interp(y, s_[:, 0], s_[:, 3])
        z = lip(y) + 0.075 * grin * max(0, (w - 0.72) / 0.28) ** 1.5
        k = math.sqrt(max(0, 1 - min(1, abs(z - cz) / max(lo_, 0.05)) ** 2.1))
        pts.append((math.copysign(hw * k * 1.01 if w > 0.03 else 0, u), y, z))
    f.add("Mouth", tube(np.array(pts), 0.020 * np.interp(np.abs(a), [0, 0.8, 1], [1, 1, 0.45]), 4).xf(m), line)
    f.add("Mouth", both(speck((0.055, 0.32 + 0.375 * q, -0.022), (0.35, 0.75, 0.55), 0.022, 6, 0.3)).xf(m), line)


def on_head(y, a, snout=1.0, cheek=1.0, grow=1.0):
    """a point on turtle_head at y, a degrees round (0 = the right side, 90 = the crown), and the way out"""
    q = snout
    st = np.array([(-0.30, 0.02, 0.31, 0.30), (-0.14, 0.05, 0.38, 0.36 * cheek), (0.10, 0.07, 0.42, 0.42 * cheek), (0.32, 0.02, 0.33, 0.37 * cheek), (0.32 + 0.20 * q, -0.04, 0.22, 0.27)])
    cz, up, hw = (np.interp(y, st[:, 0], st[:, k]) for k in (1, 2, 3))
    c, z = math.cos(rad(a)), math.sin(rad(a))
    return V(hw * c * grow, y, cz + up * z * grow), unit(V(c / hw, 0, z / up))


def paddle(f, nm, root, d, ln, wd, cols, edge=None, sweep=0.34, split=True, th=0.15, spots=None, drop=0.0):
    """a turtle's flipper on both sides: nm = (right limb, left limb). Returns the grid function (u, v) -> point"""
    n = 13 if split else 9
    u = np.linspace(0, 1, n)
    d = unit(V(*d))
    bk = unit(V(0, -1, 0) - d * (V(0, -1, 0) @ d))
    mid = np.asarray(root, float) + d * (ln * u)[:, None] + bk * (ln * sweep * u ** 2)[:, None] + V(0, 0, 1) * (drop * u ** 2)[:, None]
    w = ln * wd * np.interp(u, [0, 0.18, 0.42, 0.75, 0.93, 1], [0.62, 0.92, 1.0, 0.72, 0.40, 0.05])
    lead, trail = mid - bk * w[:, None] * 0.85, mid + bk * w[:, None] * 1.05
    trail = trail + bk * (0.035 * ln * np.abs(np.sin(u * math.pi * 5)) * (1 - u))[:, None]
    tk = th * np.interp(u, [0, 0.25, 1], [1.15, 1, 0.3])
    parts = ((0, 7, 0), (6, 13, 1)) if split else ((0, 13, 0),)
    at = lambda q, v, lift=0.0: np.array([np.interp(q, u, (lead + (trail - lead) * v)[:, k]) for k in range(3)]) + V(0, 0, 1) * (np.interp(q, u, tk) * 0.5 * (1.0 if v < 0.6 else 0.62) + lift)
    for a, z, k in parts:
        g, e = foil(lead[a:z], trail[a:z], tk[a:z], (0, 0, 1), nc=(0, 0.10, 0.34, 0.62, 0.86, 1.0), edge=1 if edge else 0)
        for s, limb_ in ((1, nm[0]), (-1, nm[1])):
            q = (lambda x: x) if s > 0 else (lambda x: x.mirror())
            f.add(f"{limb_}_{k}", q(g), cols[k])
            if e is not None:
                f.add(f"{limb_}_{k}_edge", q(e), edge[0], edge[1])
            if spots:
                col, mt, gs = spots(at, k, split)
                if gs:
                    f.add(f"{limb_}_{k}_spots", q(join(*gs)), col, mt)
    return at


def slab_arc(r0, r1, hw, a0, a1, n, ax=(0, 0, 0)):
    """a flat curved bar in the plane x = 0 between two radii, 2 hw thick"""
    a = np.radians(np.linspace(a0, a1, n + 1))
    P = np.array([[(x, math.cos(q) * r, math.sin(q) * r) for x, r in ((-hw, r0), (hw, r0), (hw, r1), (-hw, r1))] for q in a]).reshape(-1, 3)
    c = np.repeat(np.array([(0, math.cos(q) * (r0 + r1) / 2, math.sin(q) * (r0 + r1) / 2) for q in a]), 4, 0)
    fs = grid_faces(n + 1, 4, True)
    p = P[fs]
    nn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    nn[np.sum(nn * (p.mean(1) - c[fs].mean(1)), 1) < 0] *= -1
    g = flat(P, fs, out=nn)
    e = flat(np.vstack([P[:4], P[-4:]]), [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)], centre=P.mean(0))
    return join(g, e).xf(T(*ax))


def glyphs():
    """fourteen carved signs that mean nothing: suns, waves, steps, moons, eyes, drops"""
    out = []
    sp = lambda t0, r0, r1, n=11: np.array([(math.cos(q) * r, math.sin(q) * r) for q, r in zip(np.linspace(t0, t0 + 1.6 * TAU, n), np.linspace(r0, r1, n))])
    D = lambda: Draw(0.0)
    out.append(D().disc((0, 0), 0.030, 8).ring((0, 0), 0.062, 0.011, 12))                                                       # sun
    out.append(D().line([(-0.08, -0.03), (-0.04, 0.035), (0, -0.03), (0.04, 0.035), (0.08, -0.03)], 0.013))                      # wave
    out.append(D().line(sp(0.4, 0.010, 0.068), 0.012))                                                                           # shell
    out.append(D().line([(-0.07, -0.055), (-0.07, 0.0), (-0.01, 0.0), (-0.01, 0.055), (0.07, 0.055)], 0.013).disc((0.045, -0.02), 0.020, 6))  # steps
    a = np.radians(np.linspace(-120, 120, 9))
    out.append(D().line(np.stack([-np.cos(a) * 0.055 + 0.01, np.sin(a) * 0.060], 1), 0.020 * np.cos(a * 0.62) + 0.002).disc((0.030, 0), 0.016, 6))  # moon
    out.append(D().line([(-0.075, 0), (-0.03, 0.045), (0.03, 0.045), (0.075, 0), (0.03, -0.045), (-0.03, -0.045), (-0.075, 0)], 0.011).disc((0, 0), 0.020, 8))  # eye
    out.append(D().poly([(0, 0.07), (0.045, 0.0), (0, -0.065), (-0.045, 0.0)]).disc((0.066, 0.045), 0.014, 5).disc((-0.066, 0.045), 0.014, 5))  # drop
    return out


# ------------------------------------------------------------------------------- Secret: Sunken Sun Turtle
@fish("Sunken Sun Turtle", "Secret", cam=-54, tilt=15)
def sun_turtle(f):
    gold, pale, ember, bronze = (255, 184, 40), (255, 232, 150), (244, 104, 22), (168, 82, 22)
    skin, skin2, cream, dark = (232, 126, 42), (190, 78, 30), (255, 232, 176), (92, 36, 20)
    glow, core, weed, weed2, jade = neon((255, 128, 24)), neon((255, 206, 70)), (62, 150, 84), (132, 196, 72), (0, 184, 170)
    r = random.Random(3)
    # ---- the shell: a rising sun on each flank. The rows of plates run round the middle of the side, not the top
    O, W, Q = V(0, 0, 0.27), 0.88, 1.12
    on = lambda th, a, g=1.0: V(math.cos(rad(th)) * W * g, math.sin(rad(th)) * math.cos(rad(a)) * Q * g, math.sin(rad(th)) * math.sin(rad(a)) * Q * g) + O
    G = np.array([[on(th, a) for a in np.linspace(0, 360, 21)[:-1]] for th in (18, 40, 62, 86)])
    fs = grid_faces(4, 20, True)
    fs = fs[G.reshape(-1, 3)[fs][:, :, 2].max(1) > 0.0]
    f.add("Head_seams", both(Geo(G.reshape(-1, 3), smooth(G.reshape(-1, 3), fs, G.reshape(-1, 3) * 0 + O), fs)), core, "n")
    pl = {gold: [], pale: [], ember: []}
    for t0, t1, n, g, off, cols in ((25, 46, 12, 1.075, 0, (pale, pale)), (47.5, 66.5, 14, 1.085, 0, (gold, gold)), (68.5, 86, 18, 1.07, 0, (ember, ember))):
        for i in range(n):
            a0, a1 = off + 360 * i / n + 19 / n, off + 360 * (i + 1) / n - 19 / n
            tm, am = (t0 + t1) / 2, (a0 + a1) / 2
            if on(tm, am)[2] < 0.0:
                continue
            if t0 == 25:  # the innermost row are the short rays of the sun itself
                c = [(t0, a0 + 2), (t0, a1 - 2), (t1 - 5, a1), (t1 + 1.5, am), (t1 - 5, a0)]
            elif t0 == 47.5:
                c = [(t0 - 2, a0), (t0 + 2.4, am), (t0 - 2, a1), (t1, a1), (t1, a0)]
            else:
                c = [(t0, a0), (t0, a1), (t1, a1), (t1, a0)]
            k = len(c)
            low_ = [on(th, a, 0.98) for th, a in c]
            hi = [on(th + (tm - th) * 0.17, a + (am - a) * 0.17, g) for th, a in c]
            v = low_ + hi + [on(tm, am, g + 0.022)]
            fc_ = [t for q in range(k) for t in ((q, (q + 1) % k, k + (q + 1) % k), (q, k + (q + 1) % k, k + q), (k + q, k + (q + 1) % k, 2 * k))]
            pl[cols[i % 2]].append(flat(v, fc_, centre=on(tm, am, 0.5)))
    for col, gs in pl.items():
        f.add("Head_plate", both(join(*gs)), col)
    C = frame(O + V(W * 0.955, 0, 0), (1, 0, 0))
    f.add("Head_core", both(cap(88, 1.0, 18, 3).xf(C @ S(0.330, 0.330, 0.135))), core, "n")
    f.add("Head_plate", both(torus(0.345, 0.040, C @ T(0, 0, 0.015), 18, 3)), gold)
    sw = spiral(0.285, 5, 0.30, 0.135, 5, 0.30, 0.2, 0.012)
    v = sw.v.copy()
    v[:, 2] += 0.135 * np.sqrt(np.maximum(0, 1 - (v[:, 0] ** 2 + v[:, 1] ** 2) / 0.330 ** 2)) + 0.004
    f.add("Head_glyph", both(Geo(v, sw.n, sw.f).xf(C)), glow, "n")
    f.flank = O + V(W, 0, 0.15)
    # ---- the great disc stands up out of the shell between the two: a ring of signs, then the rays
    A0, A1 = 7, 198
    r0, r1 = Q * 1.03, Q * 1.33
    f.add("Head_ring", slab_arc(r0, r1, 0.085, A0, A1, 20, O), bronze)
    f.add("Head_plate", join(*[slab_arc(x - 0.045, x + 0.045, 0.125, A0 - 1, A1 + 1, 20, O) for x in (r0, r1)]), gold)
    gl = glyphs()
    N = 12
    sg, rm = [], (r0 + r1) / 2
    for i in range(N):
        a = A0 + (A1 - A0) * (i + 0.5) / N
        o_ = V(0, math.cos(rad(a)), math.sin(rad(a)))
        g = gl[(i * 3) % len(gl)].geo(S(1.12))
        M = frame(O + o_ * rm + V(0.093, 0, 0), (1, 0, 0), o_)
        sg.append(g.xf(M))
    f.add("Head_glyph", both(join(*sg)), glow, "n")
    NR = 9
    for i in range(NR):
        a = 38 + (182 - 38) * i / (NR - 1)
        o_, t_ = V(0, math.cos(rad(a)), math.sin(rad(a))), V(0, -math.sin(rad(a)), math.cos(rad(a)))
        ln = (0.66, 0.54)[i % 2] * (0.86 if i in (0, NR - 1) else 1)
        p = O + o_ * (r1 + 0.02)
        v = [p + t_ * 0.150, p + o_ * ln * 0.30 + t_ * 0.105, p + o_ * ln, p + o_ * ln * 0.30 - t_ * 0.105, p - t_ * 0.150, p + V(0.085, 0, 0), p + V(0.075, 0, 0) + o_ * ln * 0.34, p - V(0.085, 0, 0), p + V(-0.075, 0, 0) + o_ * ln * 0.34]
        L = [(0, 1, 6), (0, 6, 5), (1, 2, 6), (0, 1, 8), (0, 8, 7), (1, 2, 8)]
        D = [(4, 3, 6), (4, 6, 5), (3, 2, 6), (4, 3, 8), (4, 8, 7), (3, 2, 8)]
        f.add("Head_plate", flat(v, L, centre=p + o_ * ln * 0.3), gold), f.add("Head_plate", flat(v, D, centre=p + o_ * ln * 0.3), pale)
        if i < NR - 1:
            a2 = rad(a + (182 - 38) / (NR - 1) / 2)
            q = [O + V(0, math.cos(a2 + w) * k, math.sin(a2 + w) * k) for k, w in ((r1, 0), (r1 + 0.13, 0.030), (r1 + 0.26, -0.030), (r1 + 0.42, 0.025))]
            f.add("Head_plate", wire(curve(q, 6), [0.080, 0.098, 0.084, 0.064, 0.038, 0.004], 4, side=(1, 0, 0)), ember)
    # ---- the rim: scutes all round, a jade stud on every other one; the belly
    rim, st, n = {gold: [], ember: []}, [], 18
    e = lambda a, k, z: V(math.cos(rad(a)) * 1.02 * k, math.sin(rad(a)) * 1.30 * k, z)
    for i in range(n):
        a0, a1, am = 360 * i / n, 360 * (i + 1) / n, 360 * (i + 0.5) / n
        v = [e(a0, 0.80, 0.12), e(a1, 0.80, 0.12), e(a1, 1.04, -0.02), e(am, 1.13, -0.05), e(a0, 1.04, -0.02), e(a0, 0.82, -0.20), e(a1, 0.82, -0.20), e(a1, 1.02, -0.12), e(am, 1.10, -0.12), e(a0, 1.02, -0.12), e(am, 0.95, 0.105)]
        fc_ = [(0, 1, 10), (1, 2, 10), (2, 3, 10), (3, 4, 10), (4, 0, 10), (2, 3, 8), (2, 8, 7), (3, 4, 9), (3, 9, 8), (5, 6, 7), (5, 7, 8), (5, 8, 9), (0, 4, 9), (0, 9, 5), (1, 2, 7), (1, 7, 6)]
        rim[(gold, ember)[i % 2]].append(flat(v, fc_, centre=e(am, 0.94, -0.05)))
        if i % 2:
            st.append(speck(e(am, 1.02, 0.055), unit(e(am, 1, 1.2)), 0.062, 6, 0.55))
    for col, gs in rim.items():
        f.add("Head_plate", join(*gs), col)
    f.add("Head_jade", join(*st), jade)
    f.add("Head_belly", fb.Ball((0.92, 1.18, 0.40), 2.4).geo(16, 5).xf(T(0, 0, -0.10)), cream)
    # ---- neck and head
    nk = Body([(0, 1.82, 0.30), (0, 1.60, 0.10), (0, 1.28, -0.08), (0, 0.90, -0.06)], [(0, 0.25, 0.25, 0.25), (0.4, 0.29, 0.28, 0.29), (1, 0.44, 0.34, 0.36)])
    body(f, nk, [0, 1], skin, cream, name="Neck", rings=5, nb=11, nl=5, low=208)
    f.add("Head_lid", join(*[wire([nk.pt(t, a, 1.01) for a in np.linspace(-20, 200, 7)], 0.022, 3) for t in (0.30, 0.46, 0.62)]), skin2)
    m = T(0, 1.90, 0.40) @ R("x", -7) @ S(1.12)
    turtle_head(f, m, skin, cream, (255, 214, 120), dark, 0.95)
    # the wise eye: heavy lids, and the sun itself for an iris
    wonder(f, (0.325, 0.155, 0.13), (0.86, 0.48, 0.14), 0.212, (255, 248, 226), dark, (206, 62, 8), core, rays_(12, 1.6, 0.18, 0.95), look=(0.05, 0.0), lid=0.40, tilt=-13, lid_rgb=skin2, liner=dark, low=0.17, m=m, pupil=24, lidpart="Head_lid")
    for k in range(2):  # laughter lines
        f.add("Head_lid", both(wire(curve([(0.345, -0.06 - 0.05 * k, 0.20 - 0.075 * k), (0.355, -0.13 - 0.05 * k, 0.17 - 0.085 * k), (0.335, -0.20 - 0.04 * k, 0.09 - 0.10 * k)], 5), 0.011 * np.array([0.3, 1, 1, 0.8, 0.2]), 4)).xf(m), skin2)
    br = []
    for i in range(5):  # brows like sea foam at sunrise
        p = V(0.20 + 0.055 * i, 0.38 - 0.105 * i, 0.375 - 0.006 * i * i)
        br.append(wire(curve([p, p + V(0.055, -0.05, 0.085 - 0.01 * i), p + V(0.13, -0.20 - 0.02 * i, 0.075 - 0.02 * i)], 5), [0.045, 0.060, 0.050, 0.032, 0.003], 4))
    f.add("Head_brow", both(join(*br)).xf(m), (255, 246, 214))
    for y, a, k in ((0.00, 90, 0.085), (-0.16, 66, 0.070), (-0.16, 114, 0.070), (-0.30, 90, 0.075), (-0.28, 42, 0.055), (-0.28, 138, 0.055)):
        p, o = on_head(y, a, 0.95, 1.0, 0.99)
        f.add("Head_lid", speck(p, o, k, 6, 0.22).xf(m), skin2)
    # a small sun on the brow with a jade heart
    D_ = frame((0, 0.235, 0.435), (0, 0.42, 1), (0, 1, 0))
    f.add("Head_plate", join(lathe([(0.115, -0.03), (0.115, 0.022), (0.085, 0.040), (0.0, 0.040)], 12, D_, 30), *[cone((math.cos(a) * 0.10, math.sin(a) * 0.10, 0.0), (math.cos(a) * 0.185, math.sin(a) * 0.185, 0.0), 0.040, 4, sharp=True).xf(D_) for a in np.arange(9) * TAU / 9 + 0.17]).xf(m), gold)
    f.add("Head_jade", ell((0, 0, 0.040), (0.055, 0.055, 0.034), 8, 4).xf(D_).xf(m), jade)
    # ---- seaweed for a beard, more of it over the shell, and the coins it has gathered
    wd = {weed: [], weed2: []}

    def frond(pts, w, col, n=5, side=(1, 0, 0)):
        p = curve(pts, n)
        wd[col].append(wire(p, w * np.interp(np.linspace(0, 1, n), [0, 0.3, 0.8, 1], [0.6, 1, 0.75, 0.04]) * (1 + 0.16 * (np.arange(n) % 2)), 4, side=side, flatten=0.34))
    tm = lambda q: (m @ np.append(V(*q), 1))[:3]
    for x, y, ln, col in ((0, 0.50, 0.62, weed), (0.10, 0.44, 0.52, weed2), (-0.10, 0.44, 0.52, weed2), (0.19, 0.32, 0.40, weed), (-0.19, 0.32, 0.40, weed)):
        frond([tm((x, y, -0.24)), tm((x * 1.2, y + 0.05, -0.24 - ln * 0.4)), tm((x * 1.1, y - 0.05, -0.24 - ln * 0.75)), tm((x * 1.3, y - 0.13, -0.24 - ln))], 0.085, col)
    coins = []

    def coin(p, n_, k=1.0):
        M = frame(p, n_) @ S(k)
        coins.append(lathe([(0.0, -0.018), (0.110, -0.012), (0.110, 0.016), (0.080, 0.020), (0.0, 0.010)], 9, M, 30))
        coins.append(speck((0, 0, 0.016), (0, 0, 1), 0.052, 4, 0.35).xf(M))
    coin(tm((0.0, 0.415, -0.90)), (0.35, 1, 0.1), 1.0)
    for s in (1, -1):
        for a, ln, col, dx in ((62, 0.44, weed, 0), (55, 0.30, weed2, 0.02), (-28, 0.52, weed2, 0), (-35, 0.62, weed, 0.03), (-42, 0.42, weed2, 0)):
            p = e(a, 0.93, 0.13)
            o_ = unit(V(p[0], p[1], 0))
            q = [p, p + o_ * 0.22 + V(0, 0, -0.03), p + o_ * 0.27 + V(0, -0.04, -ln * 0.55), p + o_ * 0.20 + V(0, -0.10, -ln)]
            frond([x * V(s, 1, 1) for x in q], 0.080, col, side=(0, 1, 0))
        for a, k, z in ((20, 1.0, 0.115), (-20, 0.90, 0.12), (-52, 1.05, 0.11)):
            p = e(a, 0.97, z)
            coin(p * V(s, 1, 1), unit(V(p[0] * s, p[1] * 0.6, 1.0 + 0.2 * k)), k)
    for col, gs in wd.items():
        f.add("Head_weed", join(*gs), col)
    f.add("Head_coin", join(*coins), (255, 206, 66))
    # ---- flippers: scales like embers, a gold band round each wrist
    def scales(at, k, split):
        rows = ((0.24, 0.30), (0.24, 0.56), (0.36, 0.22), (0.36, 0.46), (0.48, 0.34)) if k == 0 else ((0.62, 0.26), (0.62, 0.52), (0.73, 0.36), (0.83, 0.42))
        rows = rows if split else ((0.30, 0.30), (0.30, 0.58), (0.52, 0.40), (0.70, 0.42))
        return skin2, "", [speck(at(u, v, -0.012), (0, 0, 1), 0.085 * (1.15 - 0.55 * u), 6, 0.32) for u, v in rows]
    at = paddle(f, ("Flip1", "Flip2"), (0.80, 0.86, -0.10), (0.86, -0.12, -0.24), 1.62, 0.210, (skin, mix(skin, skin2, 0.55)), (pale, ""), 0.42, spots=scales)
    paddle(f, ("Flip3", "Flip4"), (0.72, -0.90, -0.12), (0.62, -0.62, -0.16), 0.95, 0.21, (skin,), (pale, ""), 0.22, split=False)
    band_ = []
    for u in (0.13, 0.17):
        p0, p1 = at(u, 0.0), at(u, 1.0)
        mid, ax = (p0 + p1) / 2 - V(0, 0, 0.05), (p1 - p0) / 2
        a = np.linspace(0, TAU, 10)
        band_.append(wire(np.array([mid + ax * math.cos(x) * 1.06 + V(0, 0, 1) * math.sin(x) * 0.115 for x in a]), 0.030, 3))
    for s, nm in ((1, "Flip1_0_band"), (-1, "Flip2_0_band")):
        f.add(nm, join(*band_) if s > 0 else join(*band_).mirror(), gold)
    f.add("Tail1_0", tube(curve([(0, -1.18, -0.06), (0, -1.46, -0.10), (0, -1.74, -0.02)], 6), np.linspace(0.20, 0.03, 6), 7), skin)


# ------------------------------------------------------------------------------- Legendary: Saturn Turtle
@fish("Saturn Turtle", "Legendary", cam=-50, tilt=13)
def saturn_turtle(f):
    cream, tan, honey, clay, lilac = (255, 236, 190), (238, 200, 130), (228, 164, 88), (196, 116, 78), (190, 134, 255)
    skin, skin2, low, dark, gold = (146, 92, 232), (104, 58, 188), (232, 214, 255), (44, 22, 92), (255, 208, 84)
    lite, vio = neon((255, 230, 140)), neon((206, 120, 255))
    r = random.Random(11)
    # ---- the planet: bands of cloud that swirl where they meet, one great storm
    Rp, C = 0.90, V(0, -0.10, 0.78)
    TL = R("y", -14) @ R("x", 15)
    g = ell((0, 0, 0), Rp, 28, 15)
    _, g = cut_geo(g, lambda x, y, z: -0.70 - ((T(*C) @ TL)[2, :3] @ np.stack([x, y, z])))  # (what the shell hides)
    wav = lambda x, y, k: 0.030 * np.sin(np.arctan2(y, x) * k) + 0.016 * np.sin(np.arctan2(y, x) * (k * 2 + 1) + 1.3)
    rest = g
    for lat, k, col in ((0.80, 4, lilac), (0.62, 5, tan), (0.34, 6, cream), (0.16, 5, honey), (-0.08, 6, cream), (-0.30, 5, clay), (-0.52, 4, tan)):
        on_, rest = cut_geo(rest, lambda x, y, z: z / Rp - lat - wav(x, y, k) * 1.0)
        f.add("Head_planet", on_.xf(T(*C) @ TL), col)
    f.add("Head_planet", rest.xf(T(*C) @ TL), honey)
    for s in (1, -1):  # the storm, on both flanks
        d = unit(V(s * 0.95, 0.16, -0.12 if s > 0 else 0.46))
        M = T(*C) @ frame((0, 0, 0), d, TL[:3, 2])

        def onto(q):
            w = q.v.copy()
            rr = np.hypot(w[:, 0], w[:, 1])
            w[:, 2] = np.sqrt(np.maximum(0, Rp ** 2 - rr ** 2)) + w[:, 2]
            return Geo(w, unit_rows(np.column_stack([w[:, :2] / Rp + q.n[:, :2] * 0.6, w[:, 2] / Rp])), q.f).xf(M)
        a = np.linspace(0, TAU, 19)[:-1]
        el = lambda k, z: onto(Geo(np.vstack([np.column_stack([np.cos(a) * q * 0.30 * k, np.sin(a) * q * 0.185 * k, a * 0 + z]) for q in (0.0, 0.5, 1.0)]), np.tile([0, 0, 1.0], (54, 1)), grid_faces(3, 18, True)))
        f.add("Head_planet", el(1.0, 0.010), clay), f.add("Head_planet", el(0.80, 0.018), (236, 120, 84))
        f.add("Head_planet", onto(Geo(*(lambda q: (q.v * V(1, 0.62, 1) + V(0, 0, 0.020), q.n, q.f))(spiral(0.225, 2, 1.1, 0.10, 16, 0.10, 0.0, 0.012)))), cream)
    f.flank = C + V(Rp, 0.05, 0.10)
    # ---- the rings, tilted so they open to both sides
    A = T(*C) @ TL
    for r0, r1, col, mt, h in ((1.12, 1.26, lilac, "t25", 0.012), (1.30, 1.56, cream, "", 0.022), (1.575, 1.70, honey, "", 0.018), (1.76, 1.86, lilac, "t25", 0.012)):
        f.add("Head_ringband", bright(annulus(r0, r1, h, 36)).xf(A), col, mt)
    q = np.linspace(0, TAU, 37)
    f.add("Head_ringline", wire(np.stack([np.cos(q) * 1.73, np.sin(q) * 1.73, q * 0], 1), 0.016, 3).xf(A), vio, "n")
    octa = [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 0.8), (0, 0, -0.8)]
    rock = [flat(np.array(octa) * k, [(i, (i + 1) % 4, e_) for i in range(4) for e_ in (4, 5)]).xf(A @ T(math.cos(x) * w_, math.sin(x) * w_, z) @ R("z", 40 * x))
            for x, w_, z, k in [(TAU * i / 20 + r.uniform(-0.1, 0.1), r.choice((1.28, 1.43, 1.66, 1.92)), r.uniform(0.0, 0.05), r.uniform(0.028, 0.055)) for i in range(20)]]
    f.add("Head_ringband", join(*rock), cream)
    # ---- three small moons, one of them still a crescent
    mo = lambda a, w_, z: (A @ V(math.cos(rad(a)) * w_, math.sin(rad(a)) * w_, z, 1))[:3]
    from fish_batch4 import Ball
    for a, w_, z, k, col, spot in ((104, 2.02, 0.22, 0.160, (240, 236, 250), 0), (222, 2.04, 0.06, 0.120, (255, 170, 206), 0), (322, 2.00, 0.10, 0.135, (140, 226, 255), 0)):
        p = mo(a, w_, z)
        L = Ball((k, k, k), 2.0)
        f.add("Head_moon", L.geo(12, 8).xf(T(*p)), col)
        f.add("Head_crater", join(*[L.spot(d_, w2, grow=1.025, seg=7, rings=1) for d_, w2 in (((-0.8, 0.3, 0.6), 0.36), ((-0.7, -0.6, 0.0), 0.24), ((0.8, 0.3, 0.6), 0.36), ((0.7, -0.6, 0.0), 0.24), ((0.0, 0.2, 1.0), 0.26))]).xf(T(*p)), (150, 120, 206))
    # ---- the lower shell: a bowl of night sky holding the planet, stars set in its rim
    E = S(1.0, 1.22, 1)
    f.add("Head_shell", lathe([(0.0, -0.40), (0.52, -0.37), (0.86, -0.24), (0.98, -0.06), (0.99, 0.06), (0.90, 0.16), (0.72, 0.20)], 24, E, 60), skin2)
    n = 14
    sc = []
    for i in range(n):
        a0, a1, am = (rad(360 * (i + q) / n) for q in (0.03, 0.97, 0.5))
        c_ = lambda a, k, z: V(math.cos(a) * k, math.sin(a) * k * 1.22, z)
        v = [c_(a0, 0.86, 0.17), c_(a1, 0.86, 0.17), c_(a1, 1.05, 0.04), c_(am, 1.13, 0.0), c_(a0, 1.05, 0.04), c_(a0, 1.03, -0.06), c_(am, 1.10, -0.09), c_(a1, 1.03, -0.06), c_(am, 0.98, 0.16)]
        sc.append(flat(v, [(0, 1, 8), (1, 2, 8), (2, 3, 8), (3, 4, 8), (4, 0, 8), (2, 3, 6), (2, 6, 7), (3, 4, 5), (3, 5, 6), (0, 4, 5), (1, 2, 7)], centre=c_(am, 0.9, 0.0)))
        f.add("Head_star", star(c_(am, 1.045, 0.098), 0.062, unit(c_(am, 0.55, 1.0)), points=4, inner=0.42, thick=0.3), lite, "n")
    f.add("Head_rim", join(*sc), gold)
    # ---- neck, a young round face full of stars
    nk = Body([(0, 1.62, 0.12), (0, 1.40, 0.0), (0, 1.12, -0.08), (0, 0.80, -0.06)], [(0, 0.27, 0.27, 0.26), (0.4, 0.29, 0.28, 0.28), (1, 0.42, 0.30, 0.32)])
    body(f, nk, [0, 1], skin, low, name="Neck", rings=5, nb=11, nl=5, low=208)
    m = T(0, 1.72, 0.20) @ R("x", -3) @ S(1.20)
    turtle_head(f, m, skin, low, skin, dark, 0.70, 1.06, bpart="Head", grin=1.9)
    wonder(f, (0.335, 0.160, 0.115), (0.84, 0.52, 0.10), 0.262, (255, 252, 255), dark, (124, 44, 226), lite, lambda a: 0.34 + 0.16 * math.cos(8 * a), look=(0.03, 0.02), lid=0.10, tilt=-10, lid_rgb=skin2, liner=dark, m=m, pupil=27, lidpart="Head_shell")
    f.add("Eye_light", eye_ring(f, m, (0.335, 0.160, 0.115), (0.84, 0.52, 0.10), 0.262, (0.03, 0.02)), lite, "n")
    f.add("Head_moon", both(ell((0, 0, 0), (0.075, 0.050, 0.016), 9, 4).xf(frame((0.375, 0.27, -0.095), (0.9, 0.55, -0.12)))).xf(m), (255, 170, 206))
    fk = []
    for y, a, k in ((0.12, 90, 0.062), (-0.02, 64, 0.044), (-0.05, 118, 0.044), (0.28, 104, 0.038), (0.27, 74, 0.034), (-0.20, 88, 0.040), (-0.24, 30, 0.046), (-0.24, 150, 0.046), (0.46, 58, 0.030), (0.46, 122, 0.030)):
        p, o = on_head(y, a, 0.70, 1.06, 1.01)
        fk.append(star(p, k, o, points=4, inner=0.36, thick=0.25, up=(0, 1, 0)))
    for t, d, k in ((0.40, 40, 0.045), (0.55, 128, 0.045), (0.50, 84, 0.036)):
        f.add("Head_star", star(nk.pt(t, d, 1.01), k, nk.nrm(t, d), points=4, inner=0.35, thick=0.3), lite, "n")
    f.add("Head_star", join(*fk).xf(m), lite, "n")

    def freck(at, k, split):
        rows = ((0.22, 0.34, 0.052), (0.33, 0.60, 0.036), (0.42, 0.30, 0.044)) if k == 0 else ((0.60, 0.42, 0.048), (0.72, 0.28, 0.032), (0.82, 0.50, 0.036))
        rows = rows if split else ((0.32, 0.36, 0.050), (0.52, 0.56, 0.036), (0.70, 0.36, 0.040))
        return lite, "n", [star(at(u, v, 0.0), q, (0, 0, 1), points=4, inner=0.35, thick=0.3, up=(0, 1, 0)) for u, v, q in rows]
    paddle(f, ("Flip1", "Flip2"), (0.78, 0.80, -0.10), (0.88, -0.05, -0.20), 1.38, 0.215, (skin, skin2), (lilac, ""), 0.40, spots=freck)
    paddle(f, ("Flip3", "Flip4"), (0.70, -0.86, -0.12), (0.62, -0.60, -0.14), 0.85, 0.23, (skin,), (lilac, ""), 0.22, split=False)
    f.add("Tail1_0", tube(curve([(0, -1.08, -0.08), (0, -1.36, -0.10), (0, -1.60, 0.02)], 6), np.linspace(0.18, 0.035, 6), 8), skin)
    f.add("Head_star", star((0, -1.70, 0.08), 0.13, (1, 0, 0), points=5, inner=0.45, thick=0.3), lite, "n")


def bright(g):
    """a flat ring whose lower face takes its light from the side: seen from below it keeps its colour"""
    n = g.n.copy()
    low = n[:, 2] < -0.5
    r = unit_rows(g.v * V(1, 1, 0))
    n[low] = unit_rows(r[low] * 0.9 + V(0, 0, -0.42))
    return Geo(g.v, n, g.f)


def unit_rows(n):
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def eye_ring(f, m, pos, out, size, look, bulge=0.74):
    """a planet's ring round the pupil, tilted like the ones on its back"""
    E = frame(pos, out, (0, 0, 1)) @ S(size, size, size * bulge)
    G = frame((0, 0, 0), V(look[0], look[1], 1), (0, 1, 0))
    a = np.linspace(0, TAU, 33)
    P = []
    for w in (0.62, 0.70):
        x, y = np.cos(a) * w, np.sin(a) * w * 0.34
        c, s = math.cos(rad(-20)), math.sin(rad(-20))
        x, y = x * c - y * s, x * s + y * c
        P.append(np.stack([x, y, np.sqrt(np.maximum(0, 1 - x * x - y * y))], 1) * 1.052)
    v = np.concatenate(P)
    fs = grid_faces(2, 33, False)
    return both(Geo(v, unit_rows(v), fs).xf(G).xf(E)).xf(m)


# ------------------------------------------------------------------------------- Mythic: Sea Unicorn
def silk(rays, nrm, th=0.03, split=0.62, k=4, web=0.16, notch=0.90):
    """A veil: rays = [(base, bend, tip)], smooth-shaded, with soft folds between the rays. Returns (inner, outer)"""
    nrm = unit(np.asarray(nrm, float))
    cols = []
    for i, ry in enumerate(rays):
        c = curve(ry, 7)
        cols.append((c, 1.0))
        if i < len(rays) - 1:
            d = curve(rays[i + 1], 7)
            m = (c + d) / 2
            m[1:] = m[1:] + nrm * web * 0.12 * (1 if i % 2 else -1)
            m[-1] = m[0] + (m[-1] - m[0]) * notch
            cols.append((m, 0.35))
    q = np.linspace(0, 1, 7)
    q2 = np.unique(np.concatenate([np.linspace(0, split, k), np.linspace(split, 1, 3)]))
    out = [[], []]
    for s in (1, -1):
        P = np.array([[[np.interp(x, q, c[:, j]) for j in range(3)] + nrm * s * (0.003 + th * h * (1 - 0.85 * x) / 2) for x in q2] for c, h in cols])
        n_, m_ = P.shape[:2]
        v = P.reshape(-1, 3)
        F = grid_faces(n_, m_, False)
        N = smooth(v, F)
        N = N if (N @ nrm).sum() * s > 0 else -N
        ci = np.tile(np.repeat(np.arange(m_ - 1), 2), n_ - 1)
        far = q2[ci] >= split - 1e-9
        out[0].append(Geo(v, N, F[~far])), out[1].append(Geo(v, N, F[far]))
    return join(*out[0]), join(*out[1])


def lock(path, w, side, flat_=0.42, seg=4):
    """a lock of hair: thin at the root, full in the middle, curling to a point"""
    p = np.asarray(path, float)
    u = np.linspace(0, 1, len(p))
    return wire(p, w * np.interp(u, [0, 0.12, 0.40, 0.75, 1], [0.45, 0.85, 1.0, 0.62, 0.03]), 4, side=side, flatten=flat_)


@fish("Sea Unicorn", "Mythic", cam=-60, tilt=10)
def sea_unicorn(f):
    pearl, shade, pink, rose, aqua, sea = (255, 246, 255), (236, 214, 248), (255, 158, 226), (255, 104, 196), (126, 224, 250), (60, 176, 230)
    gold, lilac, ink = (255, 208, 96), (206, 170, 255), (78, 34, 120)
    glow, glowp = neon((110, 236, 255)), neon((255, 130, 220))
    r = random.Random(5)
    b = Body([(0, 0.98, 1.26), (0, 0.86, 0.90), (0, 0.70, 0.46), (0, 0.46, 0.06), (0, 0.02, -0.20), (0, -0.60, -0.24), (0, -1.20, -0.08), (0, -1.76, 0.24), (0, -2.18, 0.66)],
             [(0, 0.20, 0.25, 0.25), (0.10, 0.225, 0.29, 0.28), (0.22, 0.30, 0.36, 0.37), (0.33, 0.40, 0.42, 0.46), (0.44, 0.42, 0.43, 0.44), (0.58, 0.35, 0.37, 0.36), (0.74, 0.24, 0.26, 0.25), (0.88, 0.145, 0.16, 0.155), (1, 0.09, 0.10, 0.10)])
    cuts = [0, 0.41, 0.53, 0.65, 0.77, 0.885, 1.0]
    tail = lambda k: (pearl, (255, 214, 244), pink, lilac, aqua, sea)[k]
    body(f, b, cuts, tail, None, limb="SpineV1", first="Head", rings=2, nb=15, nl=0, poke=0.0, rings0=8)
    # scales that begin at the hips and turn from pearl to pink to sea
    for i, t in enumerate(np.linspace(0.412, 0.93, 12)):
        k = b.seg(cuts, t)
        c = ((255, 238, 252), (255, 182, 234), (236, 128, 226), (160, 170, 255), (90, 206, 246), (150, 236, 255))[k]
        n = 10 if t < 0.72 else 8
        f.add(f"{b.names[k]}_scale", scalerow(b, t, 0.055, n, 1.055, a0=(i % 2) * 180 / n, k=3), c)
    # ---- the head of a horse, small muzzle, deep cheeks
    m = T(0, 1.03, 1.36) @ R("x", -26) @ S(1.22)
    st = [(-0.32, 0, 0.20, 0.24, 0.17), (-0.12, 0.03, 0.29, 0.33, 0.245), (0.08, 0.02, 0.29, 0.36, 0.262), (0.28, -0.03, 0.225, 0.27, 0.212), (0.47, -0.07, 0.165, 0.185, 0.160), (0.64, -0.095, 0.150, 0.160, 0.160), (0.76, -0.11, 0.115, 0.130, 0.135), (0.83, -0.115, 0.05, 0.06, 0.07)]
    g = fb.loft(st, 14, 18, 0.94)
    head, muz = cut_geo(g, lambda x, y, z: 0.50 - 0.25 * z - y + 0.02 * np.cos(x * 20))
    f.add("Head", head.xf(m), pearl), f.add("Head_muzzle", muz.xf(m), (255, 206, 236))
    f.add("Mouth", both(wire(curve([(0.02, 0.815, -0.150), (0.105, 0.735, -0.165), (0.155, 0.62, -0.150), (0.170, 0.50, -0.105)], 7), 0.013 * np.linspace(0.8, 1.1, 7), 4)).xf(m), ink)
    f.add("Mouth", both(ell((0, 0, 0), (0.030, 0.020, 0.012), 8, 4).xf(frame((0.092, 0.775, -0.035), (0.62, 0.62, 0.42), (0, 0.5, 1)))).xf(m), ink)
    # the eye: long lashes, a rose of light, a star
    wonder(f, (0.198, 0.115, 0.045), (0.95, 0.27, 0.10), 0.172, (255, 252, 255), ink, (214, 60, 190), glow, lambda a: 0.30 + 0.60 * abs(math.cos(2.5 * a)) ** 0.8, look=(0.04, 0.0), lid=0.20, tilt=-8, lid_rgb=(255, 206, 236), liner=ink, low=0.0, m=m, pupil=26,
           glint=star((-0.16, 0.10, 1.062), 0.12, (-0.16, 0.10, 1), points=4, inner=0.34, thick=0.10, up=(0, 1, 0)), lidpart="Head_muzzle")
    E = frame((0.198, 0.115, 0.045), (0.95, 0.27, 0.10)) @ S(0.172, 0.172, 0.172 * 0.74)
    la = []
    for q, ln in ((-62, 0.42), (-46, 0.50), (-30, 0.44)):  # (the outer corner is toward the back)
        a = rad(90 - q)
        p = V(math.cos(a) * 0.93, math.sin(a) * 0.80, 0.52)
        la.append(wire(curve([p, p + V(math.cos(a) * ln * 0.6, math.sin(a) * ln * 0.35, 0.16), p + V(math.cos(a) * ln, math.sin(a) * ln * 0.35 + ln * 0.42, 0.10)], 5), [0.080, 0.075, 0.060, 0.038, 0.004], 3))
    lash = join(*la).xf(E)
    if lash.v[:, 1].mean() > 0.115:
        lash = join(*[g_ for g_ in la]).xf(E @ S(-1, 1, 1))
        lash = Geo(lash.v, lash.n, lash.f[:, ::-1])
    f.add("Eye_rim", both(lash).xf(m), ink)
    # ears, fin-shaped
    for s in (1, -1):
        base, tip = V(0.135, -0.13, 0.25), V(0.250, -0.20, 0.66)
        a, e = foil(curve([base + V(-0.02, 0.095, 0), base + V(0.05, 0.13, 0.20), tip], 7), curve([base + V(0.05, -0.10, 0), base + V(0.12, -0.12, 0.18), tip], 7), 0.075, (0.8, 0.5, 0), nc=(0, 0.2, 0.55, 1), edge=1)
        q = (lambda x: x) if s > 0 else (lambda x: x.mirror())
        f.add("Head", q(a).xf(m), pearl), f.add("Head_muzzle", q(e).xf(m), (255, 206, 236))
    # ---- the horn: light wound in gold
    h0, hd, hl = V(0, 0.215, 0.255), unit(V(0, 0.50, 0.90)), 1.06
    H = m @ frame(h0, hd, (0, 1, 0))
    prof = lambda u: 0.088 * (1 - u) + 0.006
    zz = np.linspace(0, 1, 9)
    f.add("Horn", tube(np.stack([zz * 0, zz * 0, zz * hl], 1), [prof(x) for x in zz], 9).xf(H), glow, "n")
    for ph, col, w in ((0.0, pearl, 0.040), (math.pi, gold, 0.026)):
        u = np.linspace(0.0, 0.95, 23)
        a = ph + u ** 0.92 * TAU * 4.2
        pts = np.stack([np.cos(a) * prof(0) * (1 - u) * 1.02, np.sin(a) * prof(0) * (1 - u) * 1.02, u * hl], 1)
        f.add("Horn_twist" if col is pearl else "Crown_gold", wire(pts, w * (1 - 0.80 * u), 3).xf(H), col)
    f.add("Crown_gold", torus(0.098, 0.030, H @ T(0, 0, 0.02), 12, 4), gold)
    f.add("Horn", star((0, 0, hl + 0.045), 0.135, (1, 0, 0), points=4, inner=0.24, thick=0.28, up=(0, 0, 1)).xf(H), glow, "n")
    # ---- a mane like a breaking wave: three colours, each lock curls its own way
    tm = lambda q: (m @ np.append(V(*q), 1))[:3]
    root = [tm((0, 0.10, 0.285)), tm((0, -0.08, 0.32)), tm((0, -0.25, 0.27))] + [b.pt(t, 90, 0.92) for t in (0.045, 0.105, 0.165, 0.225, 0.285, 0.345)]
    cols = [pink, aqua, pearl, rose, aqua, pink, lilac, aqua, pink]
    lens = (0.60, 0.80, 0.94, 1.04, 1.10, 1.08, 0.98, 0.84, 0.66)
    hair = {}
    for i, (p, c, ln) in enumerate(zip(root, cols, lens)):
        for s in (1, -1):
            sp = 0.10 + 0.05 * (i % 2)
            dy, dz = -0.86, (-0.22, -0.30, -0.26, 0.02, -0.02, -0.08, -0.14, -0.20, -0.25)[i]
            q = [p + V(0.02 * s, 0, 0), p + V(s * sp, dy * ln * 0.28, dz * ln * 0.42 + 0.12), p + V(s * (sp + 0.13), dy * ln * 0.66, dz * ln * 0.62), p + V(s * (sp + 0.12), dy * ln * 0.98, dz * ln * 0.60 - 0.10 * ln), p + V(s * (sp + 0.06), dy * ln * 1.28, dz * ln * 0.60 - 0.02 * ln), p + V(s * sp, dy * ln * 1.42, dz * ln * 0.60 + 0.16 * ln)]
            hair.setdefault(c, []).append(lock(curve(q, 8), 0.150 - 0.004 * i, (0, 0.5, 1), 0.40))
        # one along the middle closes the crest
        q = [p, p + V(0, dy * ln * 0.22, dz * ln * 0.5 + (0.12 if i < 3 else 0.20)), p + V(0, dy * ln * 0.60, dz * ln * 0.85 + 0.12), p + V(0, dy * ln * 0.92, dz * ln * 0.90 - 0.02), p + V(0, dy * ln * 1.02, dz * ln * 0.95 + 0.14)]
        hair.setdefault(cols[(i + 1) % len(cols)], []).append(lock(curve(q, 7), 0.150 - 0.004 * i, (0, 0.5, 1), 0.40))
    for s, c in ((1, rose), (-1, aqua)):  # the forelock falls round the horn
        q = [(0.03 * s, 0.10, 0.29), (0.13 * s, 0.24, 0.31), (0.20 * s, 0.34, 0.16), (0.215 * s, 0.33, -0.02), (0.26 * s, 0.38, -0.10)] if s < 0 else [(0.02, 0.10, 0.30), (0.10, 0.27, 0.30), (0.135, 0.42, 0.17), (0.10, 0.50, 0.10)]
        hair.setdefault(c, []).append(lock(curve([tm(x) for x in q], 8), 0.105, (0, 1, 0.2), 0.45))
    for c, gs in hair.items():
        f.add("Crest_mane", join(*gs), c)
    # ---- collar: gold, a scallop and a pearl on the chest
    ring = [b.pt(0.205 + 0.050 * math.cos(rad(a + 90)) , a, 1.035) for a in np.linspace(90, 450, 17)]  # (the seam lies under the mane)
    f.add("Crown_gold", wire(ring, 0.042, 4), gold)
    a0 = 270
    p, n_ = b.pt(0.205 + 0.050 * math.cos(rad(a0 + 90)), a0, 1.04), b.nrm(0.23, a0)
    M = frame(p, n_, (0, 0, 1))
    sh = []
    for i in range(7):
        a = rad(-90 + (i - 3) * 27)
        tip = V(math.cos(a) * 0.205, math.sin(a) * 0.205, 0.035)
        sh.append(wire([V(0, 0.05, 0.03), tip * 0.6 + V(0, 0, 0.02), tip, tip * 1.16 - V(0, 0, 0.02)], [0.018, 0.042, 0.054, 0.020], 4))
    f.add("Crown_gold", join(*sh).xf(M), gold)
    f.add("Horn_twist", ell((0, 0.055, 0.075), (0.078, 0.078, 0.078), 10, 6).xf(M), pearl)
    # ---- forelegs, one raised higher, each ending in a hoof with a fin for a feather
    for s, limb_, pts, hoof in ((1, "Lure1", [(0.22, 0.44, -0.10), (0.27, 0.86, -0.02), (0.27, 1.04, -0.42), (0.27, 0.93, -0.74)], (0, -0.30, -1)), (-1, "Lure2", [(-0.22, 0.40, -0.18), (-0.27, 0.74, -0.34), (-0.27, 0.70, -0.78), (-0.27, 0.50, -1.04)], (0, -0.42, -1))):
        P = [V(*x) for x in pts]
        f.add(f"{limb_}_0", tube(curve([P[0], (P[0] + P[1]) / 2 + V(0, 0.02, 0.04), P[1] + V(0, -0.02, 0.0)], 6), [0.200, 0.190, 0.165, 0.140, 0.118, 0.108], 8), pearl)
        f.add(f"{limb_}_0", ell(P[1], (0.110, 0.115, 0.115), 8, 5), pearl)
        d = unit(V(*hoof))
        f.add(f"{limb_}_1", tube(curve([P[1], P[2], P[3]], 7), [0.106, 0.094, 0.080, 0.074, 0.076, 0.088, 0.092], 8), pearl)
        f.add(f"{limb_}_1", tube(np.array([P[3] - d * 0.01, P[3] + d * 0.03, P[3] + d * 0.17, P[3] + d * 0.19]), [0.085, 0.108, 0.135, 0.115], 8), gold)
        bk = V(0, -1, 0)
        fr = [(P[3] + bk * 0.04 + V(0, 0, 0.12), P[3] + bk * 0.22 + V(0, 0, 0.20), P[3] + bk * 0.40 + V(0, 0, 0.30)), (P[3] + bk * 0.05 + V(0, 0, 0.06), P[3] + bk * 0.24 + V(0, 0, 0.06), P[3] + bk * 0.44 + V(0, 0, 0.08)), (P[3] + bk * 0.05, P[3] + bk * 0.20 + V(0, 0, -0.08), P[3] + bk * 0.34 + V(0, 0, -0.14))]
        a, e = silk(fr, (1, 0, 0), 0.05, 0.55, 3)
        f.add(f"{limb_}_1_fin", join(a, e), aqua if s > 0 else pink)
        ov = P[1] + bk * 0.06
        a, e = silk([(ov + V(0, 0, 0.09), ov + bk * 0.13 + V(0, 0, 0.13), ov + bk * 0.27 + V(0, 0, 0.17)), (ov, ov + bk * 0.13, ov + bk * 0.27 + V(0, 0, 0.0))], (1, 0, 0), 0.05, 0.55, 3)
        f.add(f"{limb_}_1_fin", join(a, e), aqua if s > 0 else pink)
    # ---- veils: from the withers, at the hips, and the great one at the end of the tail
    ts = np.linspace(0.44, 0.66, 6)
    rays = [(b.pt(t, 90, 0.92), b.pt(t, 90, 1) + b.nrm(t, 90) * h * 0.55 + b.back(t) * h * 0.30, b.pt(t, 90, 1) + b.nrm(t, 90) * h * 0.85 + b.back(t) * h * 0.95) for t, h in zip(ts, (0.62, 0.82, 0.84, 0.72, 0.56, 0.38))]
    a, e = silk(rays, (1, 0, 0), 0.05, 0.60)
    f.add("Fin_dorsal", a, aqua), f.add("Fin_dorsal", e, (190, 244, 255), "t30")
    for s, tg in ((1, "R"), (-1, "L")):
        q0 = b.pt(0.47, -22, 0.90)
        rs = [(q0 + V(0, 0.10 - 0.06 * i, 0.03 - 0.02 * i), q0 + V(0.30, -0.12 - 0.09 * i, 0.08 - 0.15 * i), q0 + V(0.52 - 0.03 * i, -0.66 - 0.04 * i, 0.14 - 0.25 * i)) for i in range(4)]
        a, e = silk(rs, unit(V(0.85, 0.45, 0.25)), 0.05, 0.58)
        q = (lambda x: x) if s > 0 else (lambda x: x.mirror())
        f.add(f"Fin_hip_{tg}", q(a), pink), f.add(f"Fin_hip_{tg}", q(e), (255, 206, 242), "t30")
    e0, bk, up_ = b.c(0.985), b.back(0.98), b.up(0.98)
    # two great lobes that stream back and curl, the lower one trailing: silk in a current, not a paper fan
    rs = []
    for w, ln, curl_ in ((-1.0, 1.22, 0.30), (-0.78, 1.36, 0.22), (-0.54, 1.20, 0.14), (-0.28, 0.92, 0.05), (0.0, 0.70, 0.0), (0.26, 1.00, -0.06), (0.50, 1.38, -0.16), (0.74, 1.62, -0.26), (1.0, 1.46, -0.36)):
        a = rad(80 * w)
        d = bk * math.cos(a) + up_ * math.sin(a)
        sd = up_ * math.cos(a) - bk * math.sin(a)
        p0 = e0 - bk * 0.05 + up_ * w * 0.07
        ln *= 1.10
        rs.append((p0, p0 + d * ln * 0.34 + sd * ln * 0.13 * w, p0 + d * ln * 0.70 + sd * ln * (0.02 * w + curl_ * 0.18), p0 + d * ln + sd * ln * curl_))
    a, e = silk(rs, (1, 0, 0), 0.08, 0.50, 4, 0.7, 0.90)
    last = b.names[-1]
    f.add(last + "_veil", a, aqua), f.add(last + "_veiltip", e, (255, 146, 226), "t20")
    f.add(last + "_ray", join(*[wire(curve(x, 7), 0.056 * np.linspace(1, 0.26, 7), 3) for x in rs[::2]]), glow, "n")
    # a mark on the shoulder: a wave of light curling round a star
    mk = Draw(0.014)
    a = np.linspace(-0.9, 4.6, 13)
    mk.line(np.stack([np.cos(a) * (0.215 - 0.028 * a) , np.sin(a) * (0.215 - 0.028 * a)], 1), 0.030 * np.sin(np.linspace(0.15, 3.0, 13)) + 0.002)
    mk.line(curve([(0.15, -0.19, 0), (-0.02, -0.255, 0), (-0.20, -0.20, 0), (-0.36, -0.25, 0)], 9)[:, :2], 0.024 * np.sin(np.linspace(0.1, 3.05, 9)) + 0.002)
    lay(f, b, cuts, 0.345, 24, join(mk.geo(), star((0, 0.0, 0.018), 0.085, (0, 0, 1), points=5, inner=0.45, thick=0.2, up=(0, 1, 0))), "", glow, "n", piece="Horn")
    f.flank = b.pt(0.345, 24)
    # pearls and sparks
    f.add("Horn", join(*[star(q, k, (-0.8, 0.5, 0.2), points=4, inner=0.26, thick=0.25) for q, k in (((0.3, 1.95, 0.35), 0.10), ((-0.2, 0.05, 2.35), 0.11), ((0.3, -0.95, 0.95), 0.10), ((-0.3, 1.75, 1.75), 0.08))]), glow, "n")


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 1.0)
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
        f.parts = {k: clean(g) for k, g in f.parts.items()}
    LOD[0] = 1.0
    return out


def material(bpy, hexs, mt, cache={}):
    """5c's materials; in the previews neon is as bright as the game draws it"""
    m = fc.material(bpy, hexs, mt)
    if PREVIEW[0] and mt == "n" and hexs not in cache:
        cache[hexs] = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        cache[hexs].default_value = 1.15
    return m


def to_scene(bpy, f, x=0.0):
    objs = fc.to_scene(bpy, f, x)
    for nm in f.parts:
        material(bpy, nm.split("__c")[1][:6], token(nm))
    return objs


def picked():
    want = (arg("only") or "").replace(" ", "").split(",")
    return [n for n in ALL if want == [""] or n.replace(" ", "") in want]


def bent(f, deg):
    """the fish in the middle of a stroke: a small copy of client/Animator.luau for spines that wave up and down"""
    segs = {}
    for k in f.parts:
        m = re.match(r"SpineV1_(\d+)", k)
        if m:
            segs.setdefault(int(m[1]), []).append(k)
    if not segs:
        return f.parts
    c = []
    for i in range(len(segs)):
        v = np.concatenate([f.parts[k].v for k in segs[i] if re.match(r"SpineV1_\d+(_belly|_deep|_pale)?__", k)])
        c.append((v.min(0) + v.max(0)) / 2)
    out, M = dict(f.parts), np.eye(4)
    for i in range(len(segs)):
        p = c[0] + (c[0] - c[1]) / 2 if i == 0 else (c[i - 1] + c[i]) / 2
        M = M @ T(*p) @ R("x", deg * math.sin(1.1 + i * 0.95) * (0.6 if i == 0 else 1)) @ T(*-p)
        for k in segs[i]:
            out[k] = f.parts[k].xf(M)
    return out


VIEWS = {"s": (-90, 3), "f": (-6, 6), "t": (-60, 55), "b": (-138, 24), "l": (62, 12)}
BIG, WIDE = (1040, 780), (900, 600)


def tiles():
    import bpy
    from mathutils import Vector
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (640, 480), 10 if quick else 24)
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 24
    for f in build(picked()):
        t0 = time.time()
        n, tr, lo, hi = stats(f)
        tail = ""
        if arg("pose"):
            f.parts = bent(f, float(arg("pose")))
            tail = "_pose"
        objs = to_scene(bpy, f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "a+s+e").split("+"):
            w, h = WIDE if v in ("s", "k") else BIG
            k = 0.62 if quick else 1
            sc.render.resolution_x, sc.render.resolution_y = int(w * k), int(h * k)
            if v in ("e", "k"):  # the close-ups of the cutscene: the eye, then the flank
                p, o, size = f.eye
                az = math.degrees(math.atan2(-o[0], o[1])) if v == "e" else -90
                fb.aim(bpy, cam, pts, az * 0.55 + -90 * 0.45, 6, w / h)
                if v == "k":
                    p, size = V(*getattr(f, "flank", (0.6, 0.1, 0.3))), 0.42
                cam.location = Vector((-p[0], p[1], p[2])) + cam.rotation_euler.to_quaternion() @ Vector((0, 0, 40))
                cam.data.ortho_scale = size * 5.6
            else:
                az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
                fb.aim(bpy, cam, pts, az, ti, w / h)
            sc.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}_{v}{tail}.png")
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s" + ("   <<<<<< OVER" if n > MAXPARTS or tr >= MAXTRIS else ""))
        if "list" in sys.argv:
            for nm in sorted(f.parts, key=lambda k: -len(f.parts[k].f)):
                print(f"   {len(f.parts[nm].f):5d}  {nm}")


def export():
    import bpy
    man = {}
    out = build(list(ALL))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        assert n <= MAXPARTS and tr < MAXTRIS, (f.name, n, tr)
        to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            assert (b - a).min() >= 0.004, (f.name, nm, b - a)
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
    for k, x in man.items():
        print(f"{k}: {x['partCount']} parts, {x['tris']} triangles")
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "meshes,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, and the see-through token"""
    was = fb.IMPORT_LUAU
    lua = was
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch7c.py (export). Puts the 5 rebuilt star fish into the game."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 7c"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


GLOW = {"Legendary": (255, 200, 70), "Mythic": (255, 120, 170), "Secret": (255, 250, 220)}


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender): one row a fish"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    names = list(ALL)
    A, B = (1000, 750), (800, 533)  # the large view, the side view; the two close-ups share what is left
    W, RH = 2400, 790
    H = RH * len(names)
    y_, x_ = np.linspace(0, 1, H)[:, None, None], np.linspace(0, 1, W)[None, :, None]
    im = np.array([[[46, 104, 168]]]) * (1 - y_) + np.array([[[66, 54, 138]]]) * y_
    im = Image.fromarray((im * (1.10 - 0.28 * x_)).clip(0, 255).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        y = i * RH
        im.alpha_composite(Image.new("RGBA", (W, RH), (255, 255, 255, 12 if i % 2 else 0)), (0, y))
        t = lambda v, wh: Image.open(os.path.join(TILES, f"{n.replace(' ', '')}_{v}.png")).convert("RGBA").resize(wh, Image.LANCZOS)
        im.alpha_composite(t("a", A), (0, y + 36))
        im.alpha_composite(t("s", B), (980, y + 70))
        im.alpha_composite(t("s", (225, 150)), (1010, y + 625))
        im.alpha_composite(t("s", (75, 50)), (1270, y + 680))
        im.paste(Image.alpha_composite(Image.new("RGBA", (560, 420), (40, 70, 130, 255)), t("e", (560, 420))), (1816, y + 24))
        im.paste(Image.alpha_composite(Image.new("RGBA", (560, 373), (40, 70, 130, 255)).crop((0, 0, 560, 373)), t("k", (560, 373))).crop((0, 25, 560, 343)), (1816, y + 456))
        d.text((34, y + 24), n, font=font(44), fill="white", stroke_width=3, stroke_fill=(20, 24, 60))
        d.text((36, y + 78), RARITY[n], font=font(26), fill=GLOW[RARITY[n]], stroke_width=2, stroke_fill=(20, 24, 60))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
