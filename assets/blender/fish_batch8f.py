"""Fish batch 8f: the 16 smaller SPACE fish of world 2, rebuilt smooth and lifelike (they replace the plain ones of
batches 1-3). Every one is a real animal first (guppy, minnow, tetra, goby, smelt, sardine, puffer, swimming crab,
sea star, freshwater angelfish, fancy goldfish, lionfish, eel) with one idea from space on top.
Uses the toolkits of fish_batch4.py / fish_batch5c.py and their rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]",
nose toward +Y, Z up, Spine/Arm/Leg segments that the swim code bends. New here:
  * skin()  one lofted body with gill covers; its markings are cut out of the skin, so nothing lies on top of it
  * sail()  fins that start as thick as the body they grow out of and thin out to the edge, with soft rays

    python assets/blender/run_slot.py fish_batch8f.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch8f.py tiles [only=StarGuppy,GravityEel] [quick] [eevee] [views=a+s+f+t+b+w]
    python assets/blender/fish_batch8f.py count                                   parts and triangles, without Blender
    python assets/blender/fish_batch8f.py sheet                                   puts the tiles together (needs Pillow)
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
from fish_batch4 import (INK, LOD, SPACING, T, TAU, V, WHITE, Body, Fish, Geo, R, S, arg, both, cone, curve, dome, ell,  # noqa: E402
                         frame, grid_faces, hump, join, mix, rad, shade, smooth, stats, tube, unit)
from fish_batch5c import clean, lathe, plume, round_end, token, torus  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8F_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8f"), "tiles")
NAME = "FishBatch8f"
RARITY, ALL = {}, {}
BUDGET = {"Common": (16, 2500), "Uncommon": (20, 3000), "Rare": (26, 4000), "Epic": (32, 5000), "Legendary": (40, 7000)}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


def neon(c, k=0.65):
    """Roblox draws neon about 1.6 times as bright: hold the weaker channels back or it turns white"""
    top = max(c)
    return tuple(int(x if x == top else x * k) for x in c)


# ------------------------------------------------------------------------------- cutting colours out of a surface
def cutq(g, q, h, pull=0.34):
    """cut_geo for a geo with numbers per vertex (q: name -> array); returns ((above, q), (below, q)). Points that lie
    close to the cut are first pulled onto it, which saves about a third of the triangles; edges stay where they are."""
    keys = list(q)
    A = np.stack([q[k] for k in keys], 1) if keys else np.zeros((len(g.v), 0))
    D = np.hstack([g.v, g.n, A])
    h = np.array(h, float)
    E = np.concatenate([g.f[:, [0, 1]], g.f[:, [1, 2]], g.f[:, [2, 0]]])
    if pull:
        code = E.min(1) * len(D) + E.max(1)
        _, inv, cnt = np.unique(code, return_inverse=True, return_counts=True)
        locked = np.zeros(len(D), bool)
        locked[E[cnt[inv.reshape(-1)] == 1].reshape(-1)] = True
        best = {}
        for a, b in E[h[E[:, 0]] * h[E[:, 1]] < 0]:
            u = h[a] / (h[a] - h[b])
            for p, o, w in ((a, b, u), (b, a, 1 - u)):
                if w < pull and not locked[p] and w < best.get(p, (9,))[0]:
                    best[p] = (w, o)
        old = D.copy()
        for p, (w, o) in best.items():
            D[p] = old[p] * (1 - w) + old[o] * w
            h[p] = 0.0
    out = []
    for sign in (1, -1):
        s = h * sign
        t = s[g.f]
        used = (t > 0).any(1) | ((t == 0).all(1) & (sign > 0))
        whole = used & (t >= 0).all(1)
        rows, f = [D], [g.f[whole]]
        n = len(D)
        made = {}
        for tri in g.f[used & ~whole]:
            poly = []
            for a, b in zip(tri, np.roll(tri, -1)):
                if s[a] >= 0:
                    poly.append(a)
                if s[a] * s[b] < 0:
                    k = (min(a, b), max(a, b))
                    if k not in made:
                        u = s[a] / (s[a] - s[b])
                        rows.append((D[a] * (1 - u) + D[b] * u)[None])
                        made[k] = n
                        n += 1
                    poly.append(made[k])
            f.append(np.array([(poly[0], poly[x], poly[x + 1]) for x in range(1, len(poly) - 1)], int).reshape(-1, 3))
        E_, F = np.concatenate(rows), np.concatenate(f)
        nn = E_[:, 3:6] / np.maximum(np.linalg.norm(E_[:, 3:6], axis=1, keepdims=True), 1e-9)
        out.append((Geo(E_[:, :3], nn, F), {k: E_[:, 6 + i] for i, k in enumerate(keys)}))
    return out


def lay(f, piece, g, q, base, layers=()):
    """adds a surface in several colours: layers = [(rgb, mat, height(q))], the first one lies on top"""
    q = dict(q, x=g.v[:, 0], y=g.v[:, 1], z=g.v[:, 2])
    for rgb, mat, h, pull in [(*x[:3], x[4] if len(x) > 4 else 0.34) for x in layers]:
        if not len(g.f):
            return
        used = np.unique(g.f)
        hh = np.asarray(h(q), float) + 1e-7
        if (hh[used] <= 0).all():
            continue
        (on, _), (g, q) = cutq(g, q, hh, pull)
        if len(on.f):
            f.add(piece, on, rgb, mat)
    if len(g.f):
        f.add(piece, g, *base)


def bump(x, c, w):
    return np.exp(-((np.asarray(x, float) - c) / w) ** 2)


def skin(f, b, cuts, rings, m, base, layers=(), first="Head", limb="Spine1", gill=None, disp=None, warp=None, reach=0.34, segs=None, tip=True, bias=1.7):
    """The body in one go, cut into <first>, <limb>_0, <limb>_1 ... `rings` = rings per segment; base = (rgb, mat);
    rings may also be a list of rows of t; warp(t, e) shifts the rings along the body, and q.r is t before that.
    layers as in lay() + (rgb, mat, height, segments, pull), with q: t along the body, e = degrees up from the middle of the belly (0) to the back (180),
    side = +1 / -1. gill = (t, how far its edge bows back, height of the step). disp(t, e, side) = swelling (share)."""
    n = len(cuts) - 1
    b.names = [first if first and k == 0 else f"{limb}_{k - (1 if first else 0)}" for k in range(n)]
    ang = np.linspace(0, 360, m, endpoint=False) + 90
    e = 180 - np.abs((ang - 90 + 180) % 360 - 180)
    side = np.where(np.cos(np.radians(ang)) >= 0, 1.0, -1.0)
    ts, own = [], []
    for k in range(n):
        if np.ndim(rings[k]):
            row = np.array([cuts[k], *rings[k], cuts[k + 1]], float)
        else:
            us = np.linspace(0, 1, rings[k] + 1)
            row = cuts[k] + (cuts[k + 1] - cuts[k]) * (us ** bias if k == 0 else us)
        if gill and cuts[k] < gill[0] < cuts[k + 1]:  # two rings close together make the edge of the gill cover
            row = [t for t in row if abs(t - gill[0]) > 0.030 or t in (cuts[k], cuts[k + 1])] + [gill[0] - 0.007, gill[0] + 0.007]
            row = np.sort(row)
        for t in row[1 if k else 0:]:
            ts.append(float(t)), own.append(k)
    ts, own = np.array(ts), np.array(own)

    def place(t, a, ee, sd, grow=1.0):
        t2, k = t, 1.0
        if gill:
            tg, bow, step = gill
            t2 = t + bow * bump(t, tg, 0.075) * (1 - ((ee - 92) / 62.0) ** 2 if abs(ee - 92) < 88 else -1.0)
            if t <= tg:
                k += step * max(0.0, 1 - (tg - t) / 0.16) * max(0.0, 1 - ((ee - 88) / 78.0) ** 2)
        if disp:
            k += disp(t, ee, sd)
        if warp:
            t2 = t2 + warp(t, ee)
        return b.pt(t2, a, k * grow), t2
    G, Tq, Rq = np.zeros((len(ts), m, 3)), np.zeros((len(ts), m)), np.repeat(ts[:, None], m, 1)
    for i, t in enumerate(ts):
        for j in range(m):
            G[i, j], Tq[i, j] = place(t, ang[j], e[j], side[j])
    every = layers
    mids = np.array([b.c(t) for t in ts])
    N = smooth(G.reshape(-1, 3), grid_faces(len(ts), m, True), np.repeat(mids, m, 0)).reshape(len(ts), m, 3)
    for k in range(n):
        if segs is not None and k not in segs:
            continue
        i0 = int(np.min(np.nonzero(own == k)[0])) - (1 if k else 0)
        i1 = int(np.max(np.nonzero(own == k)[0]))
        r = i1 - i0 + 1
        g = Geo(G[i0:i1 + 1].reshape(-1, 3), N[i0:i1 + 1].reshape(-1, 3), grid_faces(r, m, True))
        q = {"t": Tq[i0:i1 + 1].reshape(-1), "r": Rq[i0:i1 + 1].reshape(-1), "e": np.tile(e, r), "side": np.tile(side, r)}
        layers = [x for x in every if len(x) < 4 or k in x[3]]
        lay(f, b.names[k], g, q, base, layers)
        if k == 0:  # the very tip of the nose
            c = b.c(0) - b.back(0) * 0.002
            v = np.concatenate([G[0], c[None]])
            g = Geo(v, np.concatenate([N[0], -b.back(0)[None]]), [(j, (j + 1) % m, m) for j in range(m)])
            lay(f, b.names[0], g, {"t": np.zeros(m + 1), "r": np.zeros(m + 1), "e": np.append(e, 90), "side": np.append(side, 1)}, base, layers)
        elif reach:  # reaches into the piece in front, so a bend never shows a gap
            t0 = cuts[k]
            sz = float(np.mean(b.get(b.prof, t0)))
            dt = min(reach * sz / max(np.linalg.norm(b.c(t0 + 0.01) - b.c(t0 - 0.01)) / 0.02, 1e-6), 0.7 * (cuts[k] - cuts[k - 1]))
            t1, o = t0 - dt, b.c(t0 - dt)
            A = np.array([b.c(t0) + (p - b.c(t0)) * 0.985 for p in G[i0]])
            B = np.array([b.pt(t1, a, 0.93) for a in ang])
            v = np.concatenate([A, B, o[None]])
            nn = np.concatenate([N[i0], np.array([unit(p - o) for p in B]), -b.back(t1)[None]])
            ff = np.concatenate([grid_faces(2, m, True), [(m + j, m + (j + 1) % m, 2 * m) for j in range(m)]])
            lay(f, b.names[k], Geo(v, nn, ff), {"t": np.full(2 * m + 1, t0 + 0.004), "r": np.full(2 * m + 1, t0 + 0.004), "e": np.append(np.tile(e, 2), 90), "side": np.append(np.tile(side, 2), 1)}, base, layers)
    if tip and (segs is None or n - 1 in segs):
        i = len(ts) - 1
        c = b.c(1.0) + b.back(1.0) * 0.6 * float(np.mean(b.get(b.prof, 1.0)))
        v = np.concatenate([G[i], c[None]])
        g = Geo(v, np.concatenate([N[i], b.back(1.0)[None]]), [(j, (j + 1) % m, m) for j in range(m)])
        lay(f, b.names[-1], g, {"t": np.ones(m + 1), "r": np.ones(m + 1), "e": np.append(e, 90), "side": np.append(side, 1)}, base, layers)
    return b


# ------------------------------------------------------------------------------- things lying on the skin
def on(b, t, deg, grow=1.0, lift=0.0):
    return b.pt(t, deg, grow) + b.nrm(t, deg) * lift


def snap(b, p, lift=0.0):
    """the point of the skin nearest to p, and the way out of it"""
    i = int(np.argmin(((b.P - p) ** 2).sum(1)))
    t = i / (len(b.P) - 1)
    d = p - b.c(t)
    w, hu, hd = b.get(b.prof, t)
    z = d @ b.up(t)
    deg = math.degrees(math.atan2(z / (hu if z > 0 else hd), d[0] / w))
    return on(b, t, deg, 1.0, lift), b.nrm(t, deg)


def decal(b, t, deg, rows, turn=0.0):
    """a small shape moulded onto the skin: rows = [([(x, y) ...], height)] from the outside in, the last may be one point"""
    M = frame(b.pt(t, deg), b.nrm(t, deg), b.up(t)) @ R("z", turn)
    P, m = [], len(rows[0][0])
    for xy, h in rows:
        xy = list(xy) if len(xy) > 1 else list(xy) * m
        P.append([snap(b, (M @ V(x, y, 0, 1))[:3], h)[0] for x, y in xy])
    v = np.array(P).reshape(-1, 3)
    fs = grid_faces(len(rows), m, True)
    n = smooth(v, fs)
    out = b.nrm(t, deg)
    return Geo(v, n if np.sum(n @ out) > 0 else -n, fs)


def circle(r, n=9, phase=0.0, wob=None):
    a = np.linspace(0, TAU, n, endpoint=False) + phase
    k = np.ones(n) if wob is None else 1 + np.asarray(wob)
    return [(math.cos(x) * r * q, math.sin(x) * r * q) for x, q in zip(a, k)]


def retag(f, old, new):
    """gives a part of the head a name of its own, so its size does not count as the size of the head"""
    f.parts[new] = f.parts.pop(old) + f.parts.pop(new, [])


def crater(b, t, deg, r, n=9, rim=0.030, wob=None):
    """(rim, floor): a ring wall standing up out of the skin round a sunken-looking floor"""
    h = rim * (0.5 + 2.6 * r)
    c = lambda k: circle(r * k, n, 0.3, wob)
    return decal(b, t, deg, [(c(1.40), -0.008), (c(1.02), h), (c(0.74), 0.008)]), decal(b, t, deg, [(c(0.80), 0.006), ([(0, 0)], 0.013)])


def twinkle(b, t, deg, r, points=4, inner=0.30, turn=0.0, lift=0.016, skew=1.0):
    """a little star moulded onto the skin"""
    xy = [(math.sin(math.pi * i / points) * r * (1 if i % 2 == 0 else inner), math.cos(math.pi * i / points) * r * (skew if i % 2 == 0 else inner)) for i in range(points * 2)]
    return decal(b, t, deg, [(xy, -0.004), ([(0, 0)], lift)], turn)


def tape(b, pts, w, lift=0.012, sink=0.004, both_=True, n=None):
    """a line drawn on the skin through (t, degrees): flat, with its edges tucked into the skin"""
    p = curve([(t, d, 0) for t, d in pts], n)[:, :2] if n else np.asarray(pts, float)
    w = np.broadcast_to(np.asarray(w, float), (len(p),)) if np.ndim(w) == 0 or len(w) == len(p) else np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(w)), w)
    C, N = np.array([on(b, t, d) for t, d in p]), np.array([b.nrm(t, d) for t, d in p])
    g = strip(C, N, w, lift, sink, lambda q: snap(b, q))
    return both(g) if both_ else g


def strip(C, N, w, lift, sink, fit=None):
    d = np.gradient(C, axis=0)
    sd = np.cross(N, d)
    sd /= np.maximum(np.linalg.norm(sd, axis=1, keepdims=True), 1e-9)
    L, Q = C + sd * w[:, None], C - sd * w[:, None]
    if fit:
        L, Q = (np.array([p - n * sink for p, n in map(fit, X)]) for X in (L, Q))
    v = np.stack([L, C + N * lift, Q], 1).reshape(-1, 3)
    fs = grid_faces(len(C), 3, False)
    n = smooth(v, fs)
    ref = np.repeat(N, 3, 0)
    return Geo(v, unit_rows(ref * 0.75 + n * np.sign(np.sum(n * ref) + 1e-9) * 0.5), fs)


def unit_rows(n):
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def wire(path, r, seg=4, cap=False):
    return fc.wire(path, r, seg, cap)


# ------------------------------------------------------------------------------- faces
def capring(a0, a1, r, rows=2, seg=14):
    """the part of a ball between two angles from its pole"""
    p = np.array([[(math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)) for a in np.linspace(0, TAU, seg, endpoint=False)] for b in np.radians(np.linspace(a0, a1, rows + 1))]).reshape(-1, 3)
    return Geo(p * r, p, grid_faces(rows + 1, seg, True))


def eye(f, pos, out, size, iris, skin_rgb, pupil=36, ring=None, bulge=0.55, rim=1.0, seg=13, sides=(1, -1), pupil_rgb=INK, skin_mat="", rim_part="Head", look=(0, 0), glow="", slot=1.0, deep=2.3):
    """A real fish's eye: a flat dome that is nearly all iris, a round black pupil, a wet highlight, and a lid of
    skin round it that reaches `deep` into the head. ring = a thin bright ring round the pupil; slot < 1 = an upright pupil."""
    out = unit(np.asarray(out, float))
    M = frame(pos, out) @ S(size, size, size * bulge)
    L = np.linalg.inv(M[:3, :3])
    lk = unit(V(look[0], look[1], 1))
    A = frame((0, 0, 0), lk)
    parts = [("Eye", capring(pupil - 3, 80, 1, 2, seg).xf(A), iris, glow)]
    pd = capring(0, pupil, 1.016, 2 if slot != 1 else 1, seg)
    if slot != 1:
        pd = Geo(np.stack([pd.v[:, 0] * slot, pd.v[:, 1] * 1.1, np.sqrt(np.maximum(1.03 - (pd.v[:, 0] * slot) ** 2 - (pd.v[:, 1] * 1.1) ** 2, 0))], 1), pd.n, pd.f)
        parts[0] = ("Eye", capring(8, 84, 1, 4, seg).xf(A), iris, glow)
    parts.append(("Pupil", pd.xf(A), pupil_rgb, ""))
    if ring:
        parts.append(("Eye_ring", capring(pupil - 2, pupil + 9, 1.012, 1, seg).xf(A), ring, ""))
    hi = unit(L @ (out + V(0, 0.42, 0.55)))
    lo = unit(L @ (out + V(0, -0.40, -0.30)))
    parts.append(("Eye_shine", join(dome(hi, 1.035, 13, 8, 1), dome(lo, 1.028, 6.5, 6, 1)), WHITE, "n"))
    if rim:
        k = 1 + 0.26 * rim
        parts.append((rim_part, lathe([(k * 0.86 if deep > 2 else 0.62, -deep), (1 + 0.20 * rim, 0.16), (0.95, 0.36)], seg, None, 100), skin_rgb, skin_mat))
    for nm, g, rgb, mat in parts:
        g = g.xf(M)
        for s in sides:
            f.add(nm, g if s > 0 else g.mirror(), rgb, mat)


def eye_on(f, b, t, deg, size, iris, skin_rgb, fwd=0.22, up=0.0, sink=0.12, **kw):
    out = unit(b.nrm(t, deg) + V(0, fwd, up))
    eye(f, b.pt(t, deg) - out * size * sink, out, size, iris, skin_rgb, **kw)


def mouth(f, b, tc, deg, lip, seam, r=0.020, n=9, gap=0.9, part="Head", seam_part="Mouth", bow=0.0, jaw=0.0, grow=1.0):
    """lips that run round the nose to a corner at (tc, -deg) on both sides, and the dark line between them"""
    s = np.linspace(-1, 1, n)
    P = np.array([b.pt(tc * abs(x) ** 1.35, (-deg if x >= 0 else 180 + deg), grow) for x in s]) + np.stack([s * 0, s * 0, -bow * (1 - s ** 2)], 1)
    out = np.array([unit(p - b.c(min(0.14, tc * 1.5)) * V(0, 1, 1) + V(0, 1e-4, 0)) for p in P])
    k = 0.45 + 0.55 * np.sqrt(np.maximum(1 - s ** 2, 0.0))
    up = V(0, 0, 1)
    f.add(part, tube(P + up * gap * r * k[:, None], r * k, 6, cap=True), lip)
    f.add(part, tube(P - up * gap * r * k[:, None] + V(0, jaw, 0) * k[:, None], r * k * 1.05, 6, cap=True), lip)
    if seam:
        f.add(seam_part, tube(P + out * r * 0.42 + V(0, jaw * 0.5, 0), r * 0.55 * k, 4, cap=True), seam)
    return P


# ------------------------------------------------------------------------------- fins
def sail(B, E, nrm, th=0.04, rows=3, web=0.35, notch=0.035, bow=(0, 0, 0), ex=1.0, mid=None, tipth=0.0045, crisp=0.55):
    """A fin: ray i runs from B[i] (inside the body) to E[i] (or E has the points between the rays too, 2n - 1).
    rows = how many steps along a ray, or the steps themselves (put them where a colour ends). It starts `th` thick (half) and thins out toward the
    edge; the skin between two rays is thinner and hangs back a little at the edge (notch). mid = where the middle
    of every ray goes (default straight), bow = pushes the middle sideways. Returns (geo, q) for lay(): q.u, q.v."""
    B, E = np.asarray(B, float), np.asarray(E, float)
    H = None
    if len(E) == 2 * len(B) - 1 and len(B) > 1:
        E, H = E[::2], E[1::2]
    M = (B + E) / 2 if mid is None else np.asarray(mid, float)
    nr = np.asarray(nrm, float)
    nr = unit_rows(np.repeat(nr[None], len(B), 0) if nr.ndim == 1 else nr)
    bow = np.asarray(bow, float)
    cols = []
    n = len(B)
    for i in range(n):
        if i:
            b_, m_, e_ = (B[i - 1] + B[i]) / 2, (M[i - 1] + M[i]) / 2, (E[i - 1] + E[i]) / 2 if H is None else H[i - 1]
            cols.append((b_, m_, b_ + (e_ - b_) * (1 - notch), unit(nr[i - 1] + nr[i]), web, (i - 0.5) / (n - 1)))
        cols.append((B[i], M[i], E[i], nr[i], 1.0, i / (n - 1)))
    vs = np.linspace(0, 1, rows + 1) ** 0.9 if np.ndim(rows) == 0 else np.array([0, *rows, 1], float)
    P, W, NN, U = [], [], [], []
    for k, (b_, m_, e_, nn, w, u) in enumerate(cols):
        edge = k in (0, len(cols) - 1)
        c = 2 * m_ - (b_ + e_) / 2
        P.append([b_ * (1 - v) ** 2 + 2 * c * v * (1 - v) + e_ * v * v + bow * 4 * v * (1 - v) for v in vs])
        W.append([0.0 if v >= 1 or edge else (th * (1 - v) ** ex) * (w + (1 - w) * (1 - v) ** 4) + tipth for v in vs])
        NN.append([nn] * len(vs)), U.append([u] * len(vs))
    P, W, NN = np.array(P), np.array(W)[..., None], np.array(NN)
    q = {"u": np.tile(np.array(U).reshape(-1), 2), "v": np.tile(np.tile(vs, len(cols)), 2)}
    out = []
    for s in (1, -1):
        p = (P + NN * W * s).reshape(-1, 3)
        fs = grid_faces(len(cols), len(vs), False)
        nn = smooth(p, fs)
        ref = NN.reshape(-1, 3) * s
        nn = nn * np.where(np.sum(nn * ref, 1) < 0, -1, 1)[:, None]
        flat_ = np.sum(nn * ref, 1)[:, None] * ref
        out.append(Geo(p, unit_rows(flat_ + (nn - flat_) * (1 + crisp)), fs))
    return join(*out), q


def rays(ctrl, n):
    """n points on a smooth line through the control points, evenly along it"""
    P = curve(ctrl, 120)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    return np.stack([np.interp(np.linspace(0, d[-1], n), d, P[:, k]) for k in range(3)], 1)


def medial(b, t0, t1, edge, n=7, deg=90, sink=0.80, th=0.035, bend=0.10, **kw):
    """a fin on the middle line of the back (deg 90) or belly (270). edge = [(back, out)] = the outline from front to
    end, measured from the foot of the first ray, along and away from the body"""
    ts = np.linspace(t0, t1, n)
    B = np.array([b.pt(t, deg, sink) for t in ts])
    o = b.pt(t0, deg)
    d, u = b.back((t0 + t1) / 2), b.up((t0 + t1) / 2) * (1 if deg == 90 else -1)
    E = rays([o + d * x + u * y for x, y in edge], 2 * n - 1)
    F = E[::2]
    ln = np.linalg.norm(F - B, axis=1, keepdims=True)
    mid = (B + F) / 2 + u * ln * bend * 0.5 - d * ln * bend * 0.6
    return sail(B, E, V(1, 0, 0), th=th, mid=mid, **kw)


def caudal(b, edge, n=11, at=0.96, th=None, bend=0.0, tall=0.92, **kw):
    """a tail fin: edge = [(back, up)] from the upper to the lower corner, measured from the end of the body"""
    w, hu, hd = b.get(b.prof, at)
    c, d, u = b.c(at), b.back(at), b.up(at)
    B = np.array([c + u * z for z in np.linspace(hu * tall, -hd * tall, n)])
    E = rays([c + d * x + u * z for x, z in edge], 2 * n - 1)
    mid = None
    if bend:
        k = np.linspace(1, -1, n)[:, None]
        mid = (B + E[::2]) / 2 + u * k * bend
    return sail(B, E, V(1, 0, 0), th=th or w * 0.95, mid=mid, **{"ex": 1.7, **kw})


def paired(b, t, deg, foot, edge, n=6, sink=0.86, th=0.026, bow=0.0, **kw):
    """the right one of a pair of fins: foot = (along, up) half size of its base; edge = [(out, back, up)] from the
    leading ray to the last one, measured from its root"""
    o = b.pt(t, deg, sink)
    fd = V(0, -foot[0], foot[1])
    B = np.array([o - fd + 2 * fd * u for u in np.linspace(0, 1, n)])
    E = rays([o + V(x, -y, z) for x, y, z in edge], 2 * n - 1)
    nr = unit(np.cross(E.mean(0) - o, E[-1] - E[0]))
    return sail(B, E, nr, th=th, bow=nr * bow, **{"rows": 2, **kw})


def pair(f, nm, g, q, base, layers=()):
    """R and L as parts of their own, so they flap; "+name" joins them to a body part instead"""
    if nm[0] == "+":
        lay(f, nm[1:], g, q, base, layers)
        lay(f, nm[1:], g.mirror(), q, base, layers)
    else:
        lay(f, nm + "_R", g, q, base, layers)
        lay(f, nm + "_L", g.mirror(), q, base, layers)


def tongue(p, d, up, ln, w, wave=0.10, n=7, seg=6, flat_=0.40, turn=0.0):
    """a tongue of flame: a flattened, licking plume from p along d"""
    d, up = unit(np.asarray(d, float)), np.asarray(up, float)
    t = np.linspace(0, 1, n)
    C = np.asarray(p, float) + np.outer(t * ln, d) + np.outer(np.sin(t * 4.2 + turn) * wave * ln * t, up)
    r = w * np.interp(t, [0, 0.25, 1], [0.75, 1.0, 0.02]) * (1 - 0.35 * t)
    return tube(C, r, seg, side=up, flatten=flat_)


# ------------------------------------------------------------------------------- Common
@fish("Star Guppy", "Common", cam=-62, tilt=12)
def star_guppy(f):
    """a male guppy: slim, a little pot-bellied, mouth turned up, back fin like a banner, and the great tail is a star"""
    c1, low, gold, pink = (74, 50, 172), (190, 172, 244), (255, 226, 92), (255, 112, 240)
    b = Body([(0, 0.80, 0.05), (0, 0.45, 0.02), (0, 0.0, 0.0), (0, -0.55, 0.03)], [(0, 0.09, 0.08, 0.10), (0.12, 0.150, 0.150, 0.18), (0.34, 0.200, 0.240, 0.29), (0.58, 0.155, 0.215, 0.21), (0.82, 0.085, 0.155, 0.15), (1, 0.05, 0.110, 0.11)], nose=0.10)
    cuts = [0, 0.46, 0.66, 0.84, 1.0]
    belly = lambda q: 74 + 10 * np.sin(q["t"] * 9 + 0.6) - q["e"] - 330 * np.maximum(q["t"] - 0.20, 0)
    flame = lambda q: np.maximum(1 - np.hypot((q["t"] - 0.72) / 0.20, (q["e"] - 84 - 34 * np.sin(q["t"] * 14)) / 46), 14 * (q["t"] - 0.80) - 0.5 * np.cos(np.radians(q["e"] * 4)))
    skin(f, b, cuts, [9, 3, 3, 2], 18, (c1, ""), [(low, "", belly, (0,), 0.10), (pink, "", lambda q: q["t"] * 0 + 1, (3,)), (pink, "", flame, (1, 2), 0.24)], gill=(0.27, 0.022, 0.05))
    eye_on(f, b, 0.125, 22, 0.105, gold, c1, pupil=40)
    mouth(f, b, 0.045, -4, low, c1, r=0.020, n=7, seam_part="Head")
    f.add("Head_star", both(join(*[twinkle(b, t, d, r, turn=a) for t, d, r, a in ((0.36, 36, 0.080, 8), (0.42, -2, 0.050, 0))])), gold)
    f.add("Spine1_0_star", both(join(twinkle(b, 0.545, 44, 0.066, turn=-8), twinkle(b, 0.615, 12, 0.045))), gold)
    g, q = medial(b, 0.50, 0.63, [(-0.02, 0.0), (0.12, 0.30), (0.40, 0.42), (0.68, 0.36), (0.56, 0.16), (0.18, 0.0)], n=8, rows=(0.25,), bend=0.2)
    lay(f, "Spine1_0", g, q, (pink, ""), [(c1, "", lambda q: 0.25 - q["v"])])
    g, q = medial(b, 0.60, 0.69, [(0.0, 0.0), (0.10, 0.17), (0.24, 0.22), (0.27, 0.08), (0.15, 0.0)], n=5, deg=270, rows=1)
    lay(f, "Spine1_0", g, q, (pink, ""))
    g, q = paired(b, 0.32, -14, (0.03, 0.05), [(0.16, 0.20, 0.10), (0.22, 0.30, -0.02), (0.18, 0.30, -0.14), (0.08, 0.20, -0.16)], n=5)
    pair(f, "Fin_pectoral", g, q, (low, ""))
    # the star: rays from its middle, which sits on the end of the tail
    C, n = V(0, -0.815, 0.03), 20
    a = np.radians(180 + np.linspace(0, 360, n + 1))
    rr = np.where(np.arange(n + 1) % 4 == 2, 0.56, np.where(np.arange(n + 1) % 4 == 0, 0.29, 0.38))
    E = C + np.stack([a * 0, -np.cos(a) * rr * 1.04, np.sin(a) * rr], 1)
    g, q = sail(C + (E - C) * 0.10, E, V(1, 0, 0), th=0.066, rows=(0.36, 0.72), notch=0.0, ex=0.75)
    lay(f, "Spine1_2_star", g, q, (pink, ""), [(gold, "", lambda q: 0.72 - q["v"])])
    f.add("Spine1_2_star", ell(C, (0.078, 0.12, 0.10), 10, 7), gold)


@fish("Meteor Minnow", "Common", cam=-58, tilt=10)
def meteor_minnow(f):
    """a blunt little fish whose head is a burnt, cracked rock; the rest of it is still molten and streams away behind"""
    rock, orange, cream, red = (88, 62, 60), (255, 122, 48), (255, 224, 150), (232, 52, 22)
    hot = neon((255, 140, 30), 0.72)
    b = Body([(0, 0.74, -0.02), (0, 0.35, 0.0), (0, -0.10, 0.02), (0, -0.62, 0.05)], [(0, 0.17, 0.17, 0.18), (0.13, 0.27, 0.28, 0.28), (0.32, 0.30, 0.33, 0.32), (0.56, 0.22, 0.27, 0.25), (0.80, 0.11, 0.16, 0.15), (1, 0.05, 0.10, 0.10)], nose=0.15)
    cuts = [0, 0.48, 0.66, 0.84, 1.0]
    r = random.Random(4)
    lumps = [(r.uniform(0, 0.42), r.uniform(0, 360), r.uniform(0.02, 0.055)) for _ in range(16)]

    def disp(t, e, s):
        a = (90 + (180 - e) * (1 if s > 0 else -1))
        k = sum(h * math.exp(-((t - lt) / 0.06) ** 2 - (((a - ld + 180) % 360 - 180) / 26) ** 2) for lt, ld, h in lumps)
        return (k + 0.05) * max(0.0, 1 - max(0.0, t - 0.34) / 0.10)
    zig = lambda q, k, p: np.abs(((q["e"] * k / 180 + p) % 1.0) * 2 - 1)
    skin(f, b, cuts, [10, 4, 2, 2], 20, (orange, ""), [(rock, "", lambda q: 0.40 - 0.10 * zig(q, 3.0, 0.2) - q["t"], (0,)), (cream, "", lambda q: 0.485 + 0.15 * zig(q, 3.0, 0.7) - q["t"], (0, 1))], disp=disp)
    crack = [[(0.05, 60), (0.13, 74), (0.20, 60), (0.28, 66), (0.33, 58)], [(0.20, 60), (0.24, 38), (0.31, 30)], [(0.13, 74), (0.19, 90), (0.27, 96)], [(0.05, -52), (0.13, -36), (0.22, -44), (0.30, -26), (0.34, -30)], [(0.22, -44), (0.29, -66), (0.33, -70)], [(0.30, -26), (0.31, 0)]]
    f.add("Head_crack", join(*[tape(b, c, np.linspace(0.026, 0.008, len(c)) if i else np.array([0.01, 0.028, 0.030, 0.022, 0.012]), lift=0.040, sink=-0.012) for i, c in enumerate(crack)]), hot, "n")
    eye_on(f, b, 0.150, 14, 0.115, (255, 206, 70), rock, pupil=38, sink=-0.12)
    mouth(f, b, 0.075, 18, rock, red, r=0.028, n=7, seam_part="Head_flame", grow=1.04)
    # fins of fire
    for t0, t1, d, k in ((0.49, 0.66, 90, 1.0), (0.56, 0.68, 270, 0.62)):
        g, q = medial(b, t0, t1, [(0.02, 0.02), (0.14 * k, 0.24 * k), (0.44 * k, 0.42 * k), (0.70 * k, 0.40 * k), (0.42 * k, 0.12 * k)], n=6, deg=d, rows=2, notch=0.26, bend=0.25)
        lay(f, "Spine1_0", g, q, (red, ""), [(orange, "", lambda q: 0.52 - q["v"])])
    g, q = paired(b, 0.40, -22, (0.05, 0.06), [(0.20, 0.10, 0.03), (0.32, 0.30, -0.04), (0.30, 0.44, -0.16), (0.10, 0.28, -0.20)], n=5, notch=0.24)
    pair(f, "Fin_pectoral", g, q, (orange, ""))
    # the molten trail: a tail fin of three licking flames, white-hot where it leaves the body
    e = b.c(0.96)
    lick = lambda p, d, ln, w, wv, ph: tongue(e + V(0, 0.06, 0) + V(*p), d, V(0, 0, 1), ln, w, wv, 7, 6, 0.42, ph)
    f.add("Spine1_2_red", join(lick((0, 0, 0.05), V(0, -1, 0.42), 0.86, 0.120, -0.16, 0.2), lick((0, 0, -0.05), V(0, -1, -0.40), 0.74, 0.115, 0.16, 0.2)), red)
    f.add("Spine1_2", join(lick((0.035, 0, 0.0), V(0.03, -1, 0.06), 1.06, 0.130, 0.10, 0.3), lick((-0.035, 0, 0.07), V(-0.03, -1, 0.30), 0.60, 0.100, -0.12, 0.0), lick((-0.035, 0, -0.06), V(-0.03, -1, -0.26), 0.54, 0.095, 0.12, 0.0)), orange)
    f.add("Spine1_2_core", lick((0, -0.02, 0.0), V(0, -1, 0.02), 0.46, 0.118, 0.04, 0.0).xf(T(0, e[1], 0) @ S(1.25, 1, 1) @ T(0, -e[1], 0)), cream)


@fish("Space Krill", "Common", cam=-56, tilt=10)
def krill(f):
    """krill as they are: a humped, ringed body, big black eyes, a basket of feathery legs, swimming legs, a tail
    fan and rows of light organs along the belly - in a fishbowl of a space helmet"""
    pink, deep, pale = (255, 158, 196), (244, 84, 148), (255, 236, 242)
    b = Body([(0, 0.66, 0.16), (0, 0.36, 0.17), (0, 0.0, 0.12), (0, -0.42, -0.02), (0, -0.80, -0.26), (0, -1.02, -0.50)],
             [(0, 0.05, 0.05, 0.06), (0.10, 0.13, 0.14, 0.13), (0.26, 0.185, 0.205, 0.215), (0.40, 0.175, 0.195, 0.20), (0.44, 0.150, 0.165, 0.165), (0.70, 0.112, 0.128, 0.122), (0.92, 0.066, 0.076, 0.074), (1, 0.045, 0.05, 0.05)], nose=0.06)
    cuts = [0, 0.42, 0.62, 0.81, 1.0]
    saw = lambda t: (((t - 0.42) / 0.0967) % 1.0 - 0.55) * 0.16 if t > 0.421 else 0.0
    skin(f, b, cuts, [8, 4, 4, 4], 14, (pink, ""), [(pale, "", lambda q: 66 - q["e"] - 500 * np.maximum(q["t"] - 0.33, 0), (0,)), (deep, "", lambda q: q["e"] - 140 - 12 * np.sin((q["t"] - 0.42) * 65) - 42 * np.exp(-((q["t"] - 0.42) / 0.05) ** 2), (1, 2, 3))], limb="SpineV1", disp=lambda t, e, s: saw(t))
    # the eyes: black globes on short stalks
    eye(f, V(0.105, 0.585, 0.235), (0.86, 0.50, 0.18), 0.112, (150, 26, 96), pink, pupil=62, bulge=0.95, rim=0.5, seg=12, deep=1.1)
    stick = lambda P, r: wire(P, r, 3)
    leg = []
    for i in range(6):
        p = b.pt(0.17 + 0.042 * i, -62, 0.92)
        ln = 0.42 + 0.05 * math.sin(i * 0.8)
        leg.append(stick(curve([p, p + V(0.07, 0.07, -0.42 * ln), p + V(0.045, 0.20, -0.80 * ln), p + V(0.0, 0.36, -0.86 * ln)], 5), [0.026, 0.023, 0.018, 0.013, 0.005]))
    f.add("Head_legs", both(join(*leg)), deep)
    for k, tt in enumerate(((0.46, 0.55), (0.65, 0.74), (0.83,))):
        g = []
        for t in tt:
            p = b.pt(t, -70, 0.85)
            g.append(ell((0, 0, 0), (0.018, 0.050, 0.120), 6, 5, R("x", -24)).xf(T(*(p + V(0.02, -0.06, -0.10)))))
        f.add(f"SpineV1_{k}", both(join(*g)), deep)
    f.add("Head_light", join(*[ell(b.pt(t, -90, 1.0), 0.036, 6, 5) for t in (0.20, 0.28, 0.36)]), neon((255, 236, 130), 0.8), "n")
    # tail fan: the middle spike and two blades on each side
    c, d, u = b.c(0.98), b.back(1.0), b.up(1.0)
    fanb = [ell((0, 0, 0), (0.052, 0.21, 0.018), 6, 5).xf(T(0, -0.18, 0))] + [ell((0, 0, 0), (0.075, 0.215, 0.015), 7, 5).xf(R("z", a) @ T(0, -0.20, z)) for a, z in ((28, 0.004), (58, -0.006), (-28, 0.004), (-58, -0.006))]
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = V(1, 0, 0), -d, u, c
    f.add("SpineV1_2", join(*fanb).xf(M), deep)
    # helmet: a clear bowl on a ring, the feelers sticking out like aerials
    f.add("Head_bowl", ell(V(0, 0.560, 0.190), 0.330, 12, 8), (206, 240, 255), "t72")
    f.add("Head_collar", torus(0.215, 0.036, frame(b.c(0.245), -b.back(0.22)), 12, 5), (240, 244, 252))
    f.add("Head_legs", both(join(stick(curve([V(0.04, 0.70, 0.22), V(0.12, 0.92, 0.42), V(0.24, 0.92, 0.66), V(0.34, 0.66, 0.84)], 8), np.linspace(0.016, 0.006, 8)),
                                 stick(curve([V(0.05, 0.71, 0.15), V(0.20, 1.02, 0.16), V(0.44, 1.02, 0.12), V(0.66, 0.70, 0.02)], 8), np.linspace(0.016, 0.006, 8)))), deep)


@fish("Orbit Tetra", "Common", cam=-54, tilt=14)
def orbit(f):
    """a neon tetra (blunt nose, deep flat body, the light stripe, the little second back fin) with a planet's ring and
    a moon"""
    c1, cyan, pale = (34, 66, 176), (124, 240, 255), (236, 244, 255)
    b = Body([(0, 0.72, -0.02), (0, 0.4, 0.0), (0, -0.05, 0.01), (0, -0.62, 0.02)], [(0, 0.09, 0.10, 0.11), (0.12, 0.155, 0.20, 0.20), (0.36, 0.180, 0.33, 0.34), (0.60, 0.130, 0.24, 0.255), (0.84, 0.06, 0.115, 0.115), (1, 0.04, 0.095, 0.095)], nose=0.13)
    cuts = [0, 0.50, 0.76, 1.0]
    stripe = lambda q: 1 - np.abs(q["z"] - 0.085 * np.cos((q["t"] - 0.40) * 3.0)) / (0.066 * np.clip((0.80 - q["t"]) / 0.30, 0.0, 1) + 1e-4) - 30 * np.maximum(0.165 - q["t"], 0)
    skin(f, b, cuts, [9, 4, 3], 20, (c1, ""), [(neon(cyan, 0.72), "n", stripe, (0, 1)), (pale, "", lambda q: 76 - 230 * np.maximum(q["t"] - 0.44, 0) - q["e"], (0, 1))], gill=(0.285, 0.022, 0.05))
    eye_on(f, b, 0.140, 16, 0.122, cyan, c1, pupil=40)
    mouth(f, b, 0.050, 2, pale, c1, r=0.020, n=7, seam_part="Head")
    g, q = medial(b, 0.37, 0.49, [(0.0, 0.02), (0.10, 0.22), (0.24, 0.32), (0.36, 0.28), (0.34, 0.12), (0.22, 0.02)], n=6, rows=2, bend=0.2)
    lay(f, "Head_fin", g, q, (pale, ""))
    lay(f, "Spine1_1", *medial(b, 0.775, 0.815, [(0.0, 0.0), (0.05, 0.10), (0.13, 0.12), (0.12, 0.02)], n=3, rows=1), (pale, ""))
    g, q = medial(b, 0.53, 0.68, [(0.0, 0.02), (0.05, 0.16), (0.18, 0.24), (0.32, 0.20), (0.34, 0.08), (0.28, 0.0)], n=6, deg=270, rows=1)
    lay(f, "Spine1_0", g, q, (pale, ""))
    g, q = caudal(b, [(0.50, 0.40), (0.42, 0.24), (0.26, 0.10), (0.20, 0.0), (0.26, -0.10), (0.42, -0.24), (0.50, -0.40)], n=9, bend=0.05, rows=(0.30, 0.60))
    lay(f, "Spine1_1", g, q, (pale, ""), [(c1, "", lambda q: 0.30 - q["v"])])
    pair(f, "Fin_pectoral", *paired(b, 0.31, -24, (0.03, 0.045), [(0.14, 0.18, 0.04), (0.18, 0.28, -0.06), (0.10, 0.26, -0.16)], n=4, rows=1), (pale, ""))
    # the ring stands round its middle like Saturn's, two bands and a gap; the moon runs along the outer one
    M = T(0, 0.10, 0.0) @ R("x", 90) @ R("x", -24) @ R("y", 20)
    ring = lambda r0, r1, h: lathe([(r0, 0), ((r0 + r1) / 2, h), (r1, 0), ((r0 + r1) / 2, -h), (r0, 0)], 26, M, 100)
    f.add("Head_ring", join(ring(0.490, 0.570, 0.014), ring(0.600, 0.640, 0.010)), cyan)
    a = rad(214)
    f.add("Head_fin", ell((M @ V(math.cos(a) * 0.62, math.sin(a) * 0.62, 0, 1))[:3], 0.100, 10, 7), pale)


@fish("Asteroid Goby", "Common", cam=-54, tilt=15)
def asteroid(f):
    """a goby propped on its fins: broad flat head, eyes on top of it, wide mouth, two back fins, a round tail - all of
    it cratered rock with a little gold in it"""
    rock, dust, gold, hole = (128, 128, 138), (186, 184, 194), (255, 208, 96), (66, 62, 78)
    b = Body([(0, 0.86, 0.02), (0, 0.5, 0.07), (0, 0.0, 0.07), (0, -0.45, 0.04), (0, -0.86, 0.06)], [(0, 0.15, 0.10, 0.11), (0.10, 0.25, 0.185, 0.185), (0.26, 0.285, 0.235, 0.235), (0.48, 0.215, 0.21, 0.20), (0.75, 0.125, 0.145, 0.135), (1, 0.06, 0.105, 0.105)], nose=0.12)
    cuts = [0, 0.42, 0.62, 0.82, 1.0]
    r = random.Random(11)
    lumps = [(r.uniform(0.02, 0.95), r.uniform(0, 360), r.uniform(-0.06, 0.09)) for _ in range(40)]
    spots = [(0.36, 34, 0.088), (0.270, 98, 0.066), (0.375, 122, 0.064), (0.31, 152, 0.050), (0.38, 172, 0.062), (0.50, 60, 0.076), (0.57, 14, 0.056), (0.54, 128, 0.066), (0.475, 172, 0.052)]

    def disp(t, e, s):
        a = (90 + (180 - e) * (1 if s > 0 else -1))
        k = sum(h * math.exp(-((t - lt) / 0.05) ** 2 - (((a - ld + 180) % 360 - 180) / 26) ** 2) for lt, ld, h in lumps)
        for st, sd, _ in spots:  # level ground round the craters
            k *= 1 - math.exp(-((t - st) / 0.05) ** 4 - (((a - sd + 180) % 360 - 180) / 30) ** 4)
        return k
    skin(f, b, cuts, [9, 3, 2, 2], 16, (rock, ""), [(dust, "", lambda q: 66 + 9 * np.sin(q["t"] * 21) - q["e"] - 500 * np.maximum(q["t"] - 0.29, 0), (0,))], disp=disp, gill=(0.30, 0.02, 0.06))
    for t, d, rr in spots:
        w = [r.uniform(-0.10, 0.10) for _ in range(8 if rr > 0.055 else 7)]
        rim, floor = crater(b, t, d, rr, len(w), 0.036, w)
        nm = b.names[b.seg(cuts, t)]
        f.add(nm, rim, dust), f.add(nm + "_hole", floor, hole)
    # gold in the rock
    ore = [(0.30, 12, 0.044), (0.27, 60, 0.036), (0.315, 74, 0.026), (0.375, 80, 0.030), (0.24, 128, 0.036), (0.345, 142, 0.026)]
    f.add("Head", join(*[decal(b, t, d, [(circle(rr, 6, t * 9, [0.25, -0.2, 0.1, 0.3, -0.25, 0.0]), -0.004), ([(0, 0)], rr * 0.55)]) for t, d, rr in ore]), gold)
    # eyes high up, close together, on bumps
    for s in (1, -1):
        f.add("Head", ell(b.pt(0.155, 90 - 40 * s, 0.80), (0.115, 0.135, 0.105), 9, 6), rock)
    eye(f, b.pt(0.140, 52, 1.0) + V(0.012, 0.018, 0.035), (0.80, 0.42, 0.44), 0.108, gold, rock, pupil=36)
    mouth(f, b, 0.105, 8, dust, hole, r=0.032, n=8, seam_part="Head_hole", jaw=0.012)
    g, q = medial(b, 0.33, 0.47, [(0.02, 0.05), (0.06, 0.32), (0.24, 0.36), (0.40, 0.20), (0.38, 0.02)], n=6, rows=(0.8,), notch=0.22)
    edge = (gold, "", lambda q: q["v"] - 0.8)
    lay(f, "Head", g, q, (rock, ""), [edge])
    g, q = medial(b, 0.53, 0.86, [(0.02, 0.04), (0.10, 0.24), (0.32, 0.24), (0.58, 0.25), (0.74, 0.16), (0.70, 0.0)], n=8, rows=(0.8,), notch=0.08)
    lay(f, "Spine1_1", g, q, (rock, ""), [edge])
    g, q = medial(b, 0.58, 0.86, [(0.02, 0.02), (0.10, 0.15), (0.34, 0.16), (0.60, 0.15), (0.60, 0.0)], n=6, deg=270, rows=1)
    lay(f, "Spine1_1", g, q, (rock, ""))
    g, q = caudal(b, [(0.16, 0.19), (0.36, 0.22), (0.50, 0.10), (0.53, 0.0), (0.50, -0.10), (0.36, -0.22), (0.16, -0.19)], n=9, rows=(0.3, 0.8))
    lay(f, "Spine1_2", g, q, (rock, ""), [edge])
    g, q = paired(b, 0.33, -10, (0.03, 0.10), [(0.20, 0.10, 0.12), (0.34, 0.24, 0.06), (0.38, 0.32, -0.08), (0.30, 0.30, -0.20), (0.12, 0.18, -0.20)], n=6)
    pair(f, "Fin_pectoral", g, q, (rock, ""))
    g, q = paired(b, 0.24, -66, (0.03, 0.02), [(0.10, -0.02, -0.12), (0.12, 0.10, -0.17), (0.02, 0.20, -0.16)], n=4)
    pair(f, "+Head", g, q, (rock, ""))


@fish("Twinkle Fry", "Common", cam=-56, tilt=10)
def twinkle_fry(f):
    """a newly hatched fish: all head and eyes, a thread of a body inside one clear fin, and the yolk it still lives on
    is a small star"""
    c1, pale, pink = (255, 218, 84), (255, 250, 226), (255, 132, 240)
    b = Body([(0, 0.60, 0.03), (0, 0.30, 0.06), (0, -0.10, 0.05), (0, -0.55, 0.0), (0, -0.98, 0.04)], [(0, 0.13, 0.13, 0.12), (0.10, 0.225, 0.225, 0.19), (0.22, 0.25, 0.26, 0.21), (0.36, 0.175, 0.19, 0.16), (0.55, 0.105, 0.12, 0.11), (0.80, 0.06, 0.065, 0.06), (1, 0.02, 0.022, 0.02)], nose=0.13)
    cuts = [0, 0.40, 0.60, 0.80, 1.0]
    skin(f, b, cuts, [10, 3, 3, 3], 18, (c1, ""), [(pale, "", lambda q: 70 - q["e"] - 420 * np.maximum(q["t"] - 0.25, 0), (0,))], gill=(0.27, 0.02, 0.05))
    eye_on(f, b, 0.135, 12, 0.165, pink, c1, pupil=44, fwd=0.30, sink=0.26, bulge=0.56, rim=0.55)
    mouth(f, b, 0.045, 14, pale, pink, r=0.019, n=7, seam_part="Head_star")
    # the yolk: a clear sac with a star burning in it
    Y = V(0, 0.10, -0.185)
    f.add("Head_yolk", ell(Y, (0.185, 0.255, 0.185), 14, 9), (255, 236, 170), "t55")
    st = []
    for i in range(5):
        a = rad(90 + 72 * i)
        d = V(0, math.cos(a), math.sin(a))
        st.append(cone(Y, Y + d * 0.150, 0.058, 6))
    f.add("Head_glow", join(ell(Y, (0.062, 0.075, 0.075), 10, 7), *st), neon((255, 222, 80), 0.85), "n")
    # one fin runs from the back round the tail to the belly
    clear = ((255, 240, 190), "t30")
    for k, (t0, t1) in enumerate(((0.40, 0.60), (0.60, 0.80))):
        for deg in (90, 270):
            h = (lambda t: 0.004 + 0.151 * min(1, (t - 0.40) / 0.26) ** 0.75)
            ts = np.linspace(t0, t1, 4)
            B = np.array([b.pt(t, deg, 0.7) for t in ts])
            E = np.array([b.pt(t, deg) + V(0, -0.06, h(t) * (1 if deg == 90 else -1)) for t in ts])
            lay(f, f"Spine1_{k}_fin", *sail(B, E, V(1, 0, 0), th=0.018, rows=1, notch=0.0, crisp=-0.85), clear)
    n = 11
    B = np.array([b.pt(0.80 + 0.2 * (1 - abs(x)), 90 if x > 0 else 270, 0.7) for x in np.linspace(1, -1, n)])
    E = rays([b.pt(0.80, 90) + V(0, -0.06, 0.155), V(0, -0.95, 0.225), V(0, -1.16, 0.17), V(0, -1.27, 0.04), V(0, -1.16, -0.09), V(0, -0.95, -0.145), b.pt(0.80, 270) + V(0, -0.06, -0.155)], n)
    lay(f, "Spine1_2_fin", *sail(B, E, V(1, 0, 0), th=0.018, rows=2, notch=0.03, crisp=-0.6), clear)
    pair(f, "Fin_pectoral", *paired(b, 0.33, -4, (0.02, 0.05), [(0.16, 0.06, 0.14), (0.26, 0.16, 0.08), (0.26, 0.22, -0.06), (0.12, 0.14, -0.12)], n=5), clear)
    f.add("Head_star", join(twinkle(b, 0.245, 90, 0.115, lift=0.02), both(twinkle(b, 0.31, 40, 0.066))), pink)


@fish("Plasma Smelt", "Common", cam=-64, tilt=10)
def plasma(f):
    """a smelt: long, slim, big-mouthed, with a small fleshy second back fin. Behind the head it is see-through like a
    plasma lamp, and the lightning runs from its spine to its skin"""
    vio, deep, pale, cyan = (166, 74, 255), (104, 34, 196), (255, 198, 255), (64, 255, 255)
    b = Body([(0, 1.02, 0.02), (0, 0.55, 0.02), (0, 0.0, 0.0), (0, -0.55, 0.0), (0, -0.98, 0.02)], [(0, 0.06, 0.055, 0.075), (0.10, 0.115, 0.115, 0.13), (0.24, 0.145, 0.165, 0.175), (0.44, 0.15, 0.195, 0.20), (0.66, 0.115, 0.155, 0.155), (0.86, 0.06, 0.09, 0.09), (1, 0.035, 0.075, 0.075)], nose=0.07)
    cuts = [0, 0.27, 0.52, 0.78, 1.0]
    skin(f, b, cuts, [9, 4, 3, 2], 16, (vio, "t42"), [(pale, "", lambda q: 74 - q["e"], (0,)), (deep, "", lambda q: q["t"] * 0 + 1, (0,))], gill=(0.24, 0.02, 0.05), reach=0.0)
    eye_on(f, b, 0.095, 20, 0.088, cyan, deep, pupil=40)
    mouth(f, b, 0.085, -2, pale, deep, r=0.017, n=9, seam_part="Head", jaw=0.03)
    # the arcs
    r = random.Random(3)
    C = np.array([b.c(t) for t in np.linspace(0, 1, 101)])
    names = ["Spine1_0", "Spine1_1", "Spine1_2"]
    for k, (t0, t1) in enumerate(((0.24, 0.525), (0.515, 0.785), (0.775, 0.985))):
        sp = np.array([b.c(t) + V(r.uniform(-0.014, 0.014), 0, r.uniform(-0.020, 0.020)) * (0 if j in (0, 6) else 1) for j, t in enumerate(np.linspace(t0, t1, 7))])
        f.add(names[k] + "_core", wire(sp, np.interp(np.linspace(t0, t1, 7), [0.24, 0.5, 1.0], [0.034, 0.030, 0.012]), 5, cap=True), pale)
        arcs = []
        for j in range((7, 5, 0)[k]):
            t = t0 + (t1 - t0) * (j + 0.6) / (7, 5, 1)[k]
            a = 40 + j * 137.5
            q = b.pt(min(t + 0.06, t1 - 0.012), a, 0.95)
            p = b.c(t)
            path = [p + (q - p) * u + V(r.uniform(-1, 1), r.uniform(-1.6, 1.6), r.uniform(-1, 1)) * 0.026 * (0 < u < 1) for u in np.linspace(0, 1, 5)]
            arcs.append(wire(path, [0.015, 0.013, 0.012, 0.010, 0.007], 3))
            e = path[2]
            q2 = b.pt(min(t + 0.10, t1 - 0.012), a + 42, 0.95)
            arcs.append(wire([e, (e + q2) / 2 + V(0, 0.02, 0.012), q2], [0.011, 0.009, 0.006], 3))
        if arcs:
            f.add(names[k] + "_arc", join(*arcs), neon(cyan), "n")
    g, q = medial(b, 0.40, 0.52, [(0.0, 0.02), (0.10, 0.26), (0.24, 0.30), (0.32, 0.16), (0.24, 0.0)], n=6, rows=2)
    lay(f, "Spine1_0", g, q, (deep, ""))
    lay(f, "Spine1_1", *medial(b, 0.735, 0.775, [(0.0, 0.0), (0.05, 0.10), (0.15, 0.12), (0.12, 0.0)], n=3, rows=1), (deep, ""))
    lay(f, "Spine1_1", *medial(b, 0.62, 0.775, [(0.0, 0.0), (0.05, 0.18), (0.16, 0.16), (0.30, 0.06), (0.32, 0.0)], n=5, deg=270, rows=1), (deep, ""))
    g, q = caudal(b, [(0.52, 0.40), (0.30, 0.18), (0.15, 0.0), (0.30, -0.18), (0.52, -0.40)], n=11, bend=0.05, at=0.93)
    lay(f, "Spine1_2", g, q, (deep, ""))
    pair(f, "+Head", *paired(b, 0.245, -40, (0.02, 0.03), [(0.14, 0.12, -0.02), (0.18, 0.24, -0.08), (0.08, 0.22, -0.12)], n=4), (deep, ""))


@fish("Rocket Sardine", "Common", cam=-62, tilt=12)
def rocket(f):
    """a sardine built like a rocket: nose cone, a row of lit portholes where a sardine has its spots, swept fins and
    a burner"""
    tin, low, red, gold, dark = (206, 212, 226), (248, 250, 255), (240, 58, 34), (255, 208, 64), (58, 62, 82)
    b = Body([(0, 1.02, 0.0), (0, 0.5, 0.0), (0, 0.0, 0.0), (0, -0.74, 0.0)], [(0, 0.045, 0.045, 0.05), (0.10, 0.125, 0.135, 0.145), (0.24, 0.175, 0.205, 0.22), (0.46, 0.185, 0.225, 0.24), (0.74, 0.135, 0.165, 0.17), (1, 0.085, 0.105, 0.105)], nose=0.045)
    cuts = [0, 0.46, 0.75, 1.0]
    step = lambda t, e, s: 0.045 * bump(t, 0.098, 0.013) + 0.030 * bump(t, 0.46, 0.010) + 0.05 * bump(t, 0.90, 0.016)
    back = lambda q: q["e"] - 124 - 5 * np.sin(q["t"] * 26)
    skin(f, b, cuts, [10, 4, 4], 16, (tin, ""), [(red, "", lambda q: 0.098 - q["t"], (0,)), (dark, "", lambda q: np.where(q["t"] > 0.90, 1.0, back(q))), (low, "", lambda q: 66 - q["e"] - 500 * np.maximum(q["t"] - 0.36, 0), (0,))], disp=step, gill=(0.275, 0.022, 0.06))
    eye_on(f, b, 0.165, 14, 0.110, gold, tin, pupil=40)
    mouth(f, b, 0.075, 12, red, dark, r=0.017, n=7, seam_part="Head")
    for t, rr in ((0.340, 0.052), (0.414, 0.050), (0.488, 0.047), (0.562, 0.044), (0.636, 0.040)):
        nm = b.names[b.seg(cuts, t)]
        c = lambda k: circle(rr * k, 10)
        f.add(nm, both(decal(b, t, 12, [(c(1.42), -0.006), (c(1.20), 0.022), (c(0.92), 0.004)])), dark)
        f.add(nm + "_window", both(decal(b, t, 12, [(c(1.0), 0.006), ([(0, 0)], 0.014)])), gold)
    g, q = medial(b, 0.36, 0.52, [(0.12, 0.05), (0.32, 0.26), (0.46, 0.36), (0.50, 0.28), (0.44, 0.0)], n=5, rows=2, notch=0.0, th=0.04)
    lay(f, "Spine1_0", g, q, (red, ""))
    g, q = medial(b, 0.60, 0.74, [(0.08, 0.02), (0.22, 0.14), (0.32, 0.20), (0.34, 0.12), (0.30, 0.0)], n=4, deg=270, rows=1, notch=0.0, th=0.035)
    lay(f, "Spine1_0", g, q, (red, ""))
    g, q = paired(b, 0.33, -40, (0.06, 0.02), [(0.20, 0.16, -0.10), (0.32, 0.34, -0.17), (0.28, 0.42, -0.16), (0.06, 0.26, -0.06)], n=4, notch=0.0, th=0.03)
    pair(f, "+Head", g, q, (red, ""))
    retag(f, "Head__cF03A22", "Head_red__cF03A22")
    # the forked tail: four swept fins round the burner, the upright two larger, as on the real fish
    for a, k in ((90, 1.0), (270, 1.0), (0, 0.62), (180, 0.62)):
        o = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        t = np.linspace(0.83, 0.985, 4)
        B = np.array([b.pt(x, a, 0.8) for x in t])
        E = rays([b.c(0.86) + o * 0.16, b.c(0.98) + o * (0.12 + 0.24 * k) + V(0, -0.12, 0), b.c(1.0) + o * (0.12 + 0.38 * k) + V(0, -0.36 * k - 0.04, 0), b.c(1.0) + o * (0.09 + 0.28 * k) + V(0, -0.30 * k, 0), b.c(1.0) + o * 0.10 + V(0, 0.0, 0)], 4)
        nr = np.cross(V(0, 1, 0), o)
        lay(f, "Spine1_1", *sail(B, E, nr, th=0.036, rows=2, notch=0.0), (red, ""))
    A = T(*b.c(1.0)) @ fc.AHEAD
    f.add("Spine1_1", lathe([(0.080, 0.02), (0.100, -0.05), (0.132, -0.115), (0.143, -0.110), (0.105, -0.03), (0.095, 0.03)][::-1], 14, A), dark)
    e = b.c(1.0)
    f.add("Spine1_1_fire", plume(e + V(0, 0.02, 0), e + V(0, -0.62, 0), 0.104, (0, 0, 0), 9, 8, 0.36), neon((255, 200, 50), 0.8), "n")


# ------------------------------------------------------------------------------- Uncommon
@fish("Comet Minnow", "Uncommon", cam=-62, tilt=12)
def comet(f):
    """a slim minnow with a head of ice; its forked tail is the comet's two tails, a straight blue one of gas and a
    curved white one of dust"""
    ice, sky, blue = (250, 253, 255), (120, 200, 255), (70, 126, 250)
    b = Body([(0, 0.98, 0.0), (0, 0.55, 0.01), (0, 0.05, 0.01), (0, -0.45, 0.02)], [(0, 0.08, 0.075, 0.085), (0.13, 0.155, 0.17, 0.175), (0.34, 0.180, 0.235, 0.245), (0.60, 0.130, 0.175, 0.175), (0.84, 0.065, 0.095, 0.095), (1, 0.04, 0.075, 0.075)], nose=0.10)
    cuts = [0, 0.46, 0.64, 0.82, 1.0]
    lick = lambda q, a, w, p: w * (np.abs(((q["e"] / 180 * a + p) % 1.0) * 2 - 1) ** 1.5 - 0.5)  # streaks blown back from the head
    skin(f, b, cuts, [10, 4, 3, 2], 20, (blue, ""), [(ice, "", lambda q: 0.31 + lick(q, 3.5, 0.22, 0.55) + 0.04 * (q["e"] < 50) - q["t"], (0,)), (sky, "", lambda q: 0.64 + lick(q, 4.5, 0.32, 0.2) - q["t"], (0, 1, 2))], gill=(0.27, 0.022, 0.05))
    eye_on(f, b, 0.130, 14, 0.112, blue, ice, pupil=40)
    mouth(f, b, 0.050, 0, ice, sky, r=0.019, n=7, seam_part="Head")
    g, q = medial(b, 0.47, 0.60, [(0.02, 0.0), (0.16, 0.26), (0.36, 0.34), (0.50, 0.26), (0.32, 0.02)], n=6, rows=2, bend=0.2)
    lay(f, "Spine1_0", g, q, (sky, ""), [(blue, "", lambda q: 0.30 - q["v"])])
    g, q = medial(b, 0.66, 0.78, [(0.0, 0.0), (0.12, 0.17), (0.28, 0.20), (0.26, 0.02)], n=5, deg=270, rows=1)
    lay(f, "Spine1_1", g, q, (sky, ""))
    pair(f, "Fin_pectoral", *paired(b, 0.30, -26, (0.03, 0.045), [(0.15, 0.16, 0.03), (0.22, 0.32, -0.05), (0.16, 0.36, -0.13), (0.05, 0.20, -0.12)], n=5), (sky, ""))
    # the two tails, each a long veil
    gas = np.array([b.c(0.95), V(0, -0.80, 0.16), V(0, -1.30, 0.36), V(0, -1.95, 0.60)])
    dust = np.array([b.c(0.95), V(0, -0.78, -0.10), V(0, -1.20, -0.34), V(0, -1.62, -0.72)])

    def stream(C, up, w, col, mat, th, tag):
        """a long tapering veil round the line C"""
        P = curve(C, 19)
        s = np.linspace(0, 1, 19)
        hw = w * np.interp(s, [0, 0.16, 0.42, 1], [0.42, 1.0, 0.86, 0.02])
        ripple = 0.045 * np.sin(s * 11) * s
        for k, (i0, i1) in enumerate(((0, 19),)):
            rows = []
            for j in range(i0, i1):
                d = unit(P[min(j + 1, 18)] - P[max(j - 1, 0)])
                n = np.cross(V(1, 0, 0), d) * up
                rows.append([P[j] + n * hw[j] * z + V(ripple[j] * z, 0, 0) for z in (-1, -0.5, 0, 0.5, 1)])
            G = np.array(rows)
            half = np.array([0.003, th * 0.7, th, th * 0.7, 0.003])[None, :, None] * np.interp(s[i0:i1], [0, 1], [1, 0.25])[:, None, None]
            for sg in (1, -1):
                v = (G + V(1, 0, 0) * np.maximum(half, 0.003) * sg).reshape(-1, 3)
                fs = grid_faces(i1 - i0, 5, False)
                nn = smooth(v, fs)
                nn *= np.where(nn[:, :1] * sg < 0, -1, 1)
                f.add(f"Spine1_{k + 2}{tag}", Geo(v, nn, fs), col, mat)
    glint = []
    for C, u, dz, rr in ((gas, 0.34, 0.03, 0.058), (gas, 0.62, -0.01, 0.046), (dust, 0.30, 0.0, 0.052), (dust, 0.52, 0.02, 0.062), (dust, 0.74, 0.0, 0.044), (gas, 0.84, 0.0, 0.036)):
        P = curve(C, 41)
        glint.append(sparkle(P[int(u * 40)] + V(0, 0, dz), rr).xf(np.eye(4)))
        glint[-1].v[:, 0] *= 2.6
    f.add("Spine1_2_glow", join(*glint), neon(sky, 0.8), "n")
    stream(gas, 1, 0.150, blue, "", 0.030, "")
    stream(dust, -1, 0.165, ice, "", 0.032, "_dust")
    stream(curve([gas[0], (gas[1] + dust[1]) / 2 + V(0, -0.06, 0), V(0, -1.22, 0.02), V(0, -1.62, 0.0)], 4), 1, 0.10, neon(sky, 0.8), "n", 0.022, "_glow")


from fish_batch7d import ball_points, halfclip  # noqa: E402


def cells(seeds, reach_=2.0):
    """the cell of every seed on the ball as a ring of directions"""
    out = []
    for i, s in enumerate(seeds):
        M = frame((0, 0, 0), s)[:3, :3]
        poly = [(-2, -2), (2, -2), (2, 2), (-2, 2)]
        for j, o in enumerate(seeds):
            if j != i and s @ o > -0.3:
                n = unit(s - o)
                poly = halfclip(poly, n @ M[:, 0], n @ M[:, 1], n @ s)
        out.append(np.array([unit(M @ V(x, y, 1)) for x, y in poly]))
    return out


@fish("Meteor Puffer", "Uncommon", cam=-44, tilt=12)
def meteor_puffer(f):
    """a puffed-up porcupinefish that is a falling rock: a crust of cooled plates and stone spines over a glowing inside,
    with a puffer's beak, round fins and small fast tail"""
    rock, pale, orange, gold = (98, 80, 88), (158, 138, 138), (255, 122, 48), (255, 208, 64)
    s = np.linspace(0, 1, 15)
    ball = [(0.80 * x, 0.62 * math.sqrt(max(0, 1 - (2 * x - 1) ** 2)) + 0.01) for x in s[:-1]]
    prof = [(t, w, w, w) for t, w in ball] + [(0.785, 0.16, 0.16, 0.16), (0.88, 0.095, 0.115, 0.115), (1, 0.05, 0.10, 0.10)]
    b = Body([(0, 0.62, 0), (0, 0, 0), (0, -0.62, 0), (0, -0.93, 0.02)], prof)
    cuts = [0, 0.76, 0.87, 1.0]
    skin(f, b, cuts, [9, 2, 2], 16, (neon(orange), "n"), [(rock, "", lambda q: q["t"] * 0 + 1, (1, 2))], bias=1.0)
    ce, seeds = V(0, 0.0, 0), ball_points(41, 5)
    face = [unit(V(sx * 0.62, 0.72, 0.26)) for sx in (1, -1)]
    spikes = {}
    for sd, ring in zip(seeds, cells(seeds)):
        if sd[1] < -0.93 or sd @ unit(V(0, 1, -0.16)) > 0.955:
            continue
        size = np.linalg.norm(ring - sd, axis=1).mean()
        inn = lambda k: unit_rows(ring + (sd - ring) * k)
        R0 = 0.620
        k = len(ring)
        rows = [inn(0.05 + 0.017 / size) * (R0 - 0.02), inn(0.14 + 0.03 / size) * (R0 + 0.034)]
        v = np.concatenate(rows + [sd[None] * (R0 + 0.056)])
        nn = np.concatenate([unit_rows(rows[0] - sd * R0 * 0.78), unit_rows(unit_rows(rows[1] - sd * R0 * 0.72) + unit_rows(rows[1]) * 1.6), sd[None]])
        fs = np.concatenate([grid_faces(2, k, True), [(k + j, k + (j + 1) % k, 2 * k) for j in range(k)]])
        col = pale if sd[2] < -0.42 else rock
        f.add("Head_crust" if col is rock else "Head_belly", Geo(v + ce, nn, fs), col)
        if max(sd @ q for q in face) < 0.80 and sd @ V(0, 1, -0.1) < 0.80 and sd[1] > -0.70 and size > 0.2:
            d = unit(sd + V(0, -0.30, 0))
            ln = 0.21 if sd[2] > -0.42 else 0.15
            p = sd * (R0 + 0.03)
            at = lambda u: p + d * ln * u
            f.add("Head_crust" if col is rock else "Head_belly", tube(np.array([at(0), at(0.25), at(0.60)]), [0.066, 0.040, 0.021], 5, cap=False), col)
            f.add("Head_crust", tube(np.array([at(0.59), at(1)]), [0.022, 0.002], 5, cap=False), gold)
    eye(f, face[0] * 0.625, face[0] + V(0.12, 0.05, 0), 0.155, gold, rock, pupil=38, rim_part="Head_crust", bulge=0.60)
    # the beak: two plates of tooth in a round mouth
    M = frame(unit(V(0, 1, -0.16)) * 0.610, unit(V(0, 1, -0.16)))
    f.add("Head_crust", torus(0.125, 0.048, M @ T(0, 0, 0.012), 12, 5, 0.78), rock)
    f.add("Head_beak", ell((0, 0.030, 0.030), (0.100, 0.052, 0.062), 8, 5).xf(M), (255, 240, 206))
    f.add("Head_beak", ell((0, -0.034, 0.020), (0.092, 0.044, 0.060), 8, 5).xf(M), (255, 240, 206))
    edge = lambda c, v0: (c, "", lambda q: q["v"] - v0)
    B0 = b.pt(0.42, -6, 0.95)
    g, q = paired(b, 0.44, -8, (0.045, 0.13), [(0.20, 0.10, 0.20), (0.34, 0.26, 0.17), (0.38, 0.32, 0.0), (0.32, 0.30, -0.17), (0.16, 0.18, -0.22)], n=7, sink=0.97, rows=(0.40, 0.75), th=0.04)
    pair(f, "Fin_pectoral", g, q, (orange, ""), [edge(gold, 0.75)])
    for deg in (90, 270):
        o = V(0, -0.60, 0.21 * (1 if deg == 90 else -1))
        u = 1 if deg == 90 else -1
        B = np.array([o + V(0, 0.09 - 0.20 * x, u * (0.03 - 0.05 * x)) for x in np.linspace(0, 1, 6)])
        E = rays([o + V(0, y, z * u) for y, z in ((-0.02, 0.22), (-0.16, 0.34), (-0.32, 0.32), (-0.36, 0.16), (-0.26, 0.04))], 6)
        lay(f, "Spine1_0", *sail(B, E, V(1, 0, 0), th=0.035, rows=1, notch=0.15), (orange, ""))
    g, q = caudal(b, [(0.16, 0.20), (0.38, 0.27), (0.50, 0.12), (0.54, 0.0), (0.50, -0.12), (0.38, -0.27), (0.16, -0.20)], n=8, notch=0.12, rows=(0.35, 0.75))
    lay(f, "Spine1_1", g, q, (orange, ""), [edge(gold, 0.75)])


@fish("Satellite Crab", "Uncommon", view="front", cam=-30, tilt=22)
def satellite(f):
    """a shore crab (broad toothed shell, eyes on stalks, four pairs of walking legs) that keeps orbit: a dish on its back,
    gold foil underneath and claws made of solar panels"""
    tin, blue, gold, dark = (198, 206, 216), (52, 132, 250), (255, 208, 64), (70, 78, 98)
    b = Body([(0, 0.46, 0.0), (0, 0.2, 0.02), (0, -0.2, 0.02), (0, -0.50, 0.0)], [(0, 0.34, 0.09, 0.08), (0.14, 0.52, 0.16, 0.13), (0.34, 0.62, 0.225, 0.17), (0.62, 0.52, 0.215, 0.17), (0.86, 0.36, 0.15, 0.12), (1, 0.24, 0.08, 0.07)], square=0.92, nose=0.10)
    round_end(b, 0.10)
    groove = lambda t, e, s: -0.05 * bump(t, 0.56, 0.030) * max(0, 1 - ((e - 180) / 62) ** 2) + 0.03 * bump(t, 0.34, 0.12)
    skin(f, b, [0, 1.0], [11], 20, (tin, ""), [(gold, "", lambda q: 74 - q["e"])], bias=1.0, disp=groove)
    teeth_ = [cone(b.pt(t, 6, 0.93), b.pt(t, 6, 1.0) + V(0.085, 0.055, 0.0), 0.062, 5, sharp=True) for t in (0.10, 0.19, 0.28)]
    f.add("Head", both(join(*teeth_)), tin)
    f.add("Head", join(*[cone(V(x, 0.42, 0.045), V(x * 1.05, 0.53, 0.05), 0.055, 5, sharp=True) for x in (-0.10, 0.0, 0.10)]), tin)
    # the mouth plates: two tall doors under the forehead
    f.add("Head", both(ell((0, 0, 0), (0.056, 0.030, 0.066), 8, 6, R("y", 10)).xf(T(0.054, 0.436, -0.040))), tin)
    # stalk eyes
    f.add("Head", both(tube(np.array([(0.20, 0.36, 0.06), (0.225, 0.42, 0.16), (0.235, 0.44, 0.23)]), [0.060, 0.045, 0.050], 9)), tin)
    eye(f, V(0.238, 0.455, 0.275), (0.30, 1.0, 0.22), 0.108, blue, tin, pupil=42, bulge=0.92, rim=0.7, deep=0.95)
    # legs
    for k, (y, ln, sw) in enumerate(((0.16, 0.80, 0.34), (0.0, 0.90, 0.06), (-0.16, 0.86, -0.22), (-0.30, 0.72, -0.50))):
        d = unit(V(1, sw, 0))
        o = V(0.42 + 0.03 * (k in (1, 2)), y, -0.03)
        at = lambda u, z: o + d * ln * u + V(0, 0, z)
        P = np.array([at(-0.05, 0.0), at(0.16, 0.06), at(0.40, 0.17), at(0.47, 0.16), at(0.62, -0.02), at(0.70, -0.13), at(0.84, -0.30), at(0.88, -0.42)])
        g = tube(P, [0.058, 0.064, 0.050, 0.056, 0.050, 0.042, 0.024, 0.003], 5, side=V(0, 0, 1), flatten=0.72, cap=False)
        for s, i in ((1, k + 1), (-1, k + 5)):
            f.add(f"Leg{i}_0", g if s > 0 else g.mirror(), tin)
    # arms and solar claws
    P = np.array([(0.44, 0.24, 0.0), (0.62, 0.40, 0.02), (0.78, 0.46, 0.10), (0.84, 0.52, 0.22)])
    arm = tube(curve(P, 7), [0.070, 0.074, 0.066, 0.060, 0.066, 0.074, 0.070], 7, cap=False)
    W = V(0.86, 0.54, 0.30)
    palm = ell(W, (0.105, 0.088, 0.125), 11, 8)
    metal, cellg, gilt = [arm], [], [palm]
    for ang, L0, w0, w1 in ((26, 0.74, 0.135, 0.175), (-52, 0.52, 0.110, 0.140)):
        # a panel in the plane that faces ahead, hinged on the palm
        M = T(*W) @ R("z", -10) @ R("y", ang) @ T(0, 0, 0.09)
        out = [(-0.035, 0.0), (0.035, 0.0), (w0, 0.11), (w1, L0 - 0.05), (w1 - 0.05, L0), (-w1 + 0.05, L0), (-w1, L0 - 0.05), (-w0, 0.11)]
        Q = M @ R("x", 90)
        metal.append(fc.slab(out, 0.040, Q, 0.05))
        for i in range(4 if L0 > 0.6 else 3):
            n = 4 if L0 > 0.6 else 3
            z0, z1 = 0.135 + (L0 - 0.165) * i / n, 0.135 + (L0 - 0.165) * (i + 1) / n - 0.018
            for sx in (1, -1):
                xa, xb = 0.009, None
                wa, wb = (np.interp(z, [0.11, L0 - 0.05], [w0, w1]) - 0.022 for z in (z0, z1))
                for h in (0.0255, -0.0255):
                    v = np.array([(sx * xa, z0, h), (sx * wa, z0, h), (sx * wb, z1, h), (sx * xa, z1, h)])
                    c4 = v.mean(0) * V(1, 1, 1)
                    v2 = np.concatenate([v * V(1, 1, 0.70), c4 + (v - c4) * V(0.93, 0.93, 1)])
                    cellg.append(fb.flat(v2, [(4, 5, 6), (4, 6, 7)] + [t for a in range(4) for t in ((a, (a + 1) % 4, 4 + (a + 1) % 4), (a, 4 + (a + 1) % 4, 4 + a))][:0], out=V(0, 0, h)).xf(Q))
    for s, i in ((1, 1), (-1, 2)):
        for nm, gs, c in (("", metal, tin), ("_cells", cellg, blue), ("_foil", gilt, gold)):
            g = join(*gs)
            f.add(f"Arm{i}_0{nm}", g if s > 0 else g.mirror(), c)
    # the dish
    D = T(-0.02, -0.18, 0.300) @ R("z", 16) @ R("x", -34)
    f.add("Head", tube(np.array([V(-0.02, -0.21, 0.16), V(-0.02, -0.19, 0.25), (D @ V(0, 0, 0.066, 1))[:3]]), [0.090, 0.066, 0.050], 8, cap=False), tin)
    f.add("Head", lathe([(0.02, 0.055), (0.20, 0.100), (0.345, 0.250), (0.350, 0.270)], 18, D), tin)
    f.add("Head_dish", lathe([(0.350, 0.270), (0.200, 0.122), (0.0, 0.078)], 18, D), (250, 252, 255))
    tip = V(0, 0, 0.33)
    f.add("Head_dish", join(*[wire([V(math.cos(a) * 0.25, math.sin(a) * 0.25, 0.165), tip], 0.011, 4) for a in np.radians((90, 210, 330))]).xf(D), (250, 252, 255))
    f.add("Head", ell(tip, (0.045, 0.045, 0.050), 9, 6).xf(D), gold)


def star_surface(rho, q, L0, w, h):
    """a point of a starfish's arm: rho along it, q (-1..1) across; returns (along, across, height)"""
    half = w(rho)
    lim = min(half, rho * math.tan(rad(36)))
    d = lim * q
    return rho, d, h(rho) * math.sqrt(max(0.0, 1 - (d / half) ** 2)) if half > 1e-6 else 0.0


@fish("Lunar Star", "Uncommon", view="top", cam=-26, tilt=48)
def lunar(f):
    """a sea star of moon rock: five plump arms with raised tips, craters all over, and the line between day and night
    running right across it"""
    day, night, white = (222, 222, 230), (142, 144, 166), (255, 255, 255)
    L0, seg = 1.02, 8
    w = lambda p: float(np.interp(p, [0, 0.25, 0.42, 0.62, 0.84, 0.95, 1.0, L0], [0.50, 0.40, 0.285, 0.215, 0.158, 0.118, 0.075, 0.012]))
    top = lambda p: float(np.interp(p, [0, 0.2, 0.42, 0.64, 0.86, 0.95, 1.0, L0], [0.30, 0.275, 0.225, 0.180, 0.138, 0.108, 0.070, 0.008]))
    lift = lambda p: 0.20 * max(0.0, (p - 0.42) / 0.6) ** 2
    bend = [0.10, -0.16, 0.12, 0.14, -0.10]
    r = random.Random(8)
    lumps = []

    def arm_frame(i):
        a = rad(90 + 72 * i)
        return V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)

    def pt(i, rho, q, up=1.0):
        x, d, z = star_surface(rho, q, L0, w, top)
        A, B = arm_frame(i)
        side = bend[i] * max(0.0, (rho - 0.36) / 0.66) ** 2
        return A * x + B * (d + side) + V(0, 0, lift(rho) + (z if up > 0 else -0.34 * z))
    shade_line = lambda q: 0.10 + 0.05 * np.sin(q["y"] * 5) - (q["x"] * 0.86 + q["y"] * 0.34)  # > 0 = day
    meet_ = min(np.linspace(0.2, 0.6, 2001), key=lambda p: abs(w(p) - p * math.tan(rad(36))))
    rows = [0, 0.13, 0.26, 0.35, float(meet_), 0.50, 0.62]
    tips = [0.62, 0.74, 0.85, 0.94, 0.99, L0]
    qs = np.sin(np.linspace(-1, 1, seg + 1) * math.pi / 2)
    GN = {}
    allv, allf, key, base = [], [], [], 0
    for i in range(5):
        for part, rr in (("in", rows), ("tip", tips)):
            for up in (1, -1):
                qq = qs if up > 0 else qs[::2]
                v = np.array([pt(i, p, x, up) for p in rr for x in qq])
                fs = grid_faces(len(rr), len(qq), False)
                key.append((i, part, up, base, len(v), fs))
                allv.append(v), allf.append(fs + base)
                base += len(v)
    Vv, Ff = np.concatenate(allv), np.concatenate(allf)
    # one set of normals over all of it
    Nn = np.zeros_like(Vv)
    keys_, inv = np.unique(np.round(Vv, 4), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    acc = np.zeros((len(keys_), 3))
    for i, part, up, b0, n, fs in key:
        p = Vv[fs + b0]
        fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        fn *= np.where(fn[:, 2] * up < 0, -1, 1)[:, None]
        for c in range(3):
            np.add.at(acc, inv[fs[:, c] + b0], fn)
    Nn = unit_rows(acc[inv])
    sunny = {}
    for i, part, up, b0, n, fs in key:
        g = Geo(Vv[b0:b0 + n], Nn[b0:b0 + n], fs)
        if part == "in":
            lay(f, f"Arm{i + 1}_0", g, {}, (night, ""), [(day, "", shade_line)])
        else:
            m = g.v.mean(0)
            sunny[i] = shade_line({"x": m[0], "y": m[1]}) > 0
            f.add(f"Arm{i + 1}_1", g, day if sunny[i] else night)
            if up > 0:  # reaches into the arm
                v = np.array([pt(i, p, x, u) * V(1, 1, 1) + (pt(i, p, 0, 1) * 0.5 + pt(i, p, 0, -1) * 0.5 - pt(i, p, x, u)) * k for p, k in ((0.62, 0.015), (0.55, 0.08)) for u, xs in ((1, qs), (-1, qs[::-1][1:-1])) for x in xs])
                m2 = len(v) // 2
                f.add(f"Arm{i + 1}_1", Geo(v, smooth(v, grid_faces(2, m2, True), np.repeat(v.reshape(2, m2, 3).mean(1), m2, 0)), grid_faces(2, m2, True)), day if sunny[i] else night)
    # craters: rim in the colour of the ground, floor a shade the other way

    def dish(i, rho, qq, rr, n, name=None):
        c = pt(i, rho, qq)
        e = 0.02
        nn = unit(np.cross(pt(i, rho + e, qq) - pt(i, rho - e, qq), pt(i, rho, min(qq + 0.05, 1)) - pt(i, rho, max(qq - 0.05, -1))))
        nn = nn if nn[2] > 0 else -nn
        M = frame(c, nn)
        A, B = arm_frame(i)

        def fit(x, y, h):
            p = (M @ V(x, y, 0, 1))[:3]
            rh = max(0.0, p @ A)
            sd = p @ B - bend[i] * max(0.0, (rh - 0.36) / 0.66) ** 2
            half = w(rh)
            z = lift(rh) + top(rh) * math.sqrt(max(0.0, 1 - min(1, abs(sd) / half) ** 2))
            return V(p[0], p[1], z) + nn * h
        wob = [r.uniform(-0.08, 0.08) for _ in range(n)]
        def ringgeo(rows_):
            v = np.array([fit(x, y, h) for k, h in rows_ for x, y in (circle(rr * k, n, 0.2, wob) if k else [(0, 0)] * n)])
            fs = grid_faces(len(rows_), n, True)
            sm = smooth(v, fs)
            return Geo(v, sm if np.sum(sm @ nn) > 0 else -sm, fs)
        hh = 0.014 + 0.10 * rr
        lit = shade_line({"x": c[0], "y": c[1]}) > 0
        piece = name or (f"Arm{i + 1}_0" if rho < 0.62 else f"Arm{i + 1}_1")
        f.add(piece, ringgeo([(1.42, -0.006), (1.10, hh), (0.90, hh * 0.9), (0.72, 0.008)]), day if lit else night)
        return piece, ringgeo([(0.78, 0.006), (0.4, 0.012), (0, 0.014)]), lit
    spots = [(0, 0.34, 0.45, 0.072), (0, 0.56, -0.25, 0.060), (1, 0.30, 0.30, 0.085), (1, 0.52, -0.35, 0.050), (2, 0.40, 0.05, 0.092), (2, 0.20, -0.5, 0.045), (3, 0.36, -0.30, 0.060), (3, 0.53, 0.32, 0.062), (4, 0.26, 0.1, 0.070), (4, 0.47, -0.10, 0.076), (1, 0.50, 0.55, 0.034), (0, 0.17, 0.0, 0.042)]
    for i, p, qq, rr in spots:
        piece, g, lit = dish(i, p, qq, rr, 9 if rr > 0.05 else 7)
        f.add(piece, g, night if lit else day)
    for i, p, qq, rr in ((0, 0.80, 0.15, 0.045), (1, 0.78, 0.0, 0.050), (2, 0.76, -0.2, 0.052), (3, 0.79, 0.1, 0.046), (4, 0.77, 0.15, 0.052)):
        dish(i, p, qq, rr, 8)
    # two eyes in the middle, each in a crater of its own
    c = V(0.125, 0.10, 0.268)
    eye(f, c, unit(V(0.24, 0.42, 1.0)), 0.098, (120, 178, 255), white, pupil=42, bulge=0.75, rim=1.25, rim_part="Head")


@fish("Quasar Angelfish", "Uncommon", cam=-66, tilt=8)
def quasar(f):
    """a freshwater angelfish, tall and thin as a coin. A quasar burns in its side: a bright core, matter spiralling in,
    and the two jets run up and down through its great fins"""
    c1, vio, pink, cyan = (46, 32, 108), (92, 62, 178), (255, 96, 224), (128, 240, 255)
    b = Body([(0, 0.66, -0.02), (0, 0.3, 0.0), (0, -0.1, 0.0), (0, -0.56, 0.02)], [(0, 0.045, 0.06, 0.06), (0.10, 0.085, 0.145, 0.135), (0.28, 0.130, 0.345, 0.33), (0.50, 0.135, 0.485, 0.485), (0.70, 0.095, 0.375, 0.385), (0.86, 0.05, 0.165, 0.165), (1, 0.03, 0.125, 0.125)], nose=0.07)
    cuts = [0, 0.62, 0.82, 1.0]
    skin(f, b, cuts, [11, 4, 2], 22, (c1, ""), [], gill=(0.245, 0.018, 0.04))
    # the quasar on each flank: two arms of matter winding into a white core
    cy = b.c(0.50)[1]

    def disc(rows, n, z=1.0):
        P = np.array([[snap(b, V(0.3, cy + math.cos(a) * r_, math.sin(a) * r_ * z), h)[0] for a in np.linspace(0, TAU, n, endpoint=False)] for r_, h in rows]).reshape(-1, 3)
        fs = grid_faces(len(rows), n, True)
        nn = smooth(P, fs)
        return Geo(P, nn if nn[:, 0].sum() > 0 else -nn, fs)
    f.add("Head_core", both(disc([(0.080, 0.010), (0.045, 0.030), (0.0, 0.036)], 10)), (255, 252, 255))
    f.add("Head", both(disc([(0.112, -0.004), (0.097, 0.016), (0.078, 0.008)], 12)), neon(cyan, 0.8), "n")
    arm = []
    for k in range(3):
        u = np.linspace(0, 1, 12)
        a = k * TAU / 3 + 0.4 - u * 3.9
        r_ = 0.128 + 0.285 * u ** 0.85
        C, N = zip(*[snap(b, V(0.3, cy + math.cos(x) * y, math.sin(x) * y * 1.02)) for x, y in zip(a, r_)])
        arm.append(strip(np.array(C), np.array(N), 0.044 * np.sin(math.pi * np.clip(u * 0.86 + 0.12, 0, 1)) ** 0.8 + 0.003, 0.014, 0.004, lambda p: snap(b, p)))
    f.add("Head_arms", both(join(*arm)), pink)
    eye_on(f, b, 0.128, 14, 0.086, pink, c1, pupil=42)
    mouth(f, b, 0.040, -8, vio, None, r=0.017, n=7)
    for deg, k in ((90, 1.0), (270, 1.06)):
        g, q = medial(b, 0.42, 0.88, [(0.03, 0.02), (0.18, 0.30 * k), (0.42, 0.60 * k), (0.90, 0.94 * k), (0.80, 0.56 * k), (0.66, 0.28 * k), (0.52, 0.02)], n=9, deg=deg, rows=(0.30, 0.86), sink=0.90, th=0.030, bend=0.22, notch=0.05)
        lay(f, "Spine1_0", g, q, (vio, ""), [(pink, "", lambda q: q["v"] - 0.86)])
        u = 1 if deg == 90 else -1
        o = b.pt(0.50, deg, 0.94)
        J = curve([o, o + V(0, -0.09, 0.27 * u), o + V(0, -0.27, 0.57 * u), o + V(0, -0.60, 0.90 * u)], 7)
        f.add("Spine1_0_jet", tube(J, np.array([0.062, 0.054, 0.046, 0.038, 0.029, 0.018, 0.003]), 6), neon(cyan, 0.8), "n")
    g, q = caudal(b, [(0.62, 0.34), (0.44, 0.22), (0.40, 0.08), (0.40, -0.08), (0.44, -0.22), (0.62, -0.34)], n=8, rows=(0.40, 0.80))
    lay(f, "Spine1_1", g, q, (vio, ""), [(pink, "", lambda q: q["v"] - 0.80)])
    p = b.pt(0.32, 270, 0.90)
    th_ = [wire(curve([p + V(0.03, 0, 0.02), p + V(0.07, 0.03, -0.32), p + V(0.08, -0.12, -0.74), p + V(0.10, -0.42, -1.10)], 8), [0.026, 0.025, 0.021, 0.017, 0.014, 0.011, 0.008, 0.004], 4)]
    f.add("Head_feeler", both(join(*th_)), pink)
    pair(f, "Fin_pectoral", *paired(b, 0.265, -22, (0.02, 0.04), [(0.12, 0.05, 0.02), (0.17, 0.10, -0.08), (0.12, 0.10, -0.18)], n=4, rows=1), (cyan, "t35"))


@fish("Solar Flare Fish", "Uncommon", cam=-54, tilt=12)
def solar_flare(f):
    """a fancy goldfish, round and hump-backed with a double tail. It is a small sun: bright cells on its skin, loops of
    fire standing on its back and fins that lick like flames"""
    c1, gold, white, red = (255, 116, 22), (255, 224, 96), (255, 252, 226), (238, 62, 20)
    b = Body([(0, 0.70, -0.06), (0, 0.38, 0.0), (0, -0.05, 0.02), (0, -0.48, 0.06)], [(0, 0.12, 0.12, 0.12), (0.14, 0.245, 0.235, 0.245), (0.34, 0.325, 0.395, 0.385), (0.58, 0.315, 0.40, 0.42), (0.82, 0.165, 0.205, 0.225), (1, 0.075, 0.115, 0.115)], nose=0.14)
    cuts = [0, 0.56, 0.74, 0.88, 1.0]
    skin(f, b, cuts, [11, 4, 2, 2], 20, (c1, ""), [(gold, "", lambda q: (58 - q["e"] - 420 * np.maximum(q["t"] - 0.60, 0)) / 90, (0,))], gill=(0.29, 0.022, 0.05))
    # bright cells on the skin, big in the middle of the flank and small toward the ends
    r = random.Random(5)
    for t, d, rr in ((0.36, 46, 0.088), (0.37, 8, 0.070), (0.46, 26, 0.095), (0.47, 62, 0.075), (0.515, -4, 0.062), (0.39, 72, 0.055), (0.25, 70, 0.050), (0.30, 58, 0.040), (0.625, 40, 0.078), (0.64, 8, 0.066), (0.66, 66, 0.052), (0.705, 26, 0.048)):
        wob = [r.uniform(-0.20, 0.20) for _ in range(8)]
        cell = [(x * 1.18, y * 0.86) for x, y in circle(rr, 8, r.uniform(0, 6), wob)]
        f.add(b.names[b.seg(cuts, t)], both(decal(b, t, d, [(cell, -0.003), ([(0, 0)], 0.016)])), gold)
    eye_on(f, b, 0.150, 14, 0.128, gold, c1, pupil=40)
    mouth(f, b, 0.045, 4, c1, red, r=0.024, n=7, seam_part="Head_red")
    # its back fin is a flare: loops of fire one inside the other, standing in a veil of glowing gas
    hot = neon((255, 206, 70), 0.78)
    p0, p1 = b.pt(0.30, 90, 0.90), b.pt(0.70, 90, 0.90)
    mid_, fwd_ = (p0 + p1) / 2, (p0 - p1) / 2

    def arch(u, h, z, x=0.0):
        """u = half width, h = height; it leans back like a fin"""
        up_ = math.sin(z) ** 0.85
        return mid_ + fwd_ * u * math.cos(z) * (1 + 0.16 * math.sin(z)) + V(x * math.cos(z), -0.30 * h * up_, h * up_)
    for u, h, x, w in ((1.0, 0.56, 0.030, 0.030), (0.66, 0.38, -0.035, 0.025), (0.32, 0.22, 0.030, 0.021)):
        a = np.linspace(0, math.pi, 11)
        f.add("Head_loop", tube(np.array([arch(u, h, z, x) for z in a]), w * (0.62 + 0.75 * np.abs(np.cos(a)) ** 2.5), 5, cap=False), hot, "n")
    a = np.linspace(0.12, math.pi - 0.12, 9)
    g, q = sail(np.array([mid_ + fwd_ * math.cos(z) * 0.8 - V(0, 0, 0.05) for z in a]), np.array([arch(1.0, 0.56, z) for z in a]), V(1, 0, 0), th=0.014, rows=1, notch=0.0, crisp=-0.85)
    f.add("Head_glow", g, (255, 122, 30), "t45")
    fire = [(red, "", lambda q: q["v"] - 0.80), (gold, "", lambda q: 0.38 - q["v"])]
    # the double tail
    nn = 10
    w_, hu, hd = b.get(b.prof, 0.95)
    c0 = b.c(0.95)
    for s in (1, -1):
        B = np.array([c0 + V(s * w_ * 0.45, 0, z) for z in np.linspace(hu * 0.9, -hd * 0.9, nn)])
        E = rays([c0 + V(s * x, -y, z) for x, y, z in ((0.10, 0.48, 0.60), (0.20, 0.78, 0.50), (0.24, 0.62, 0.22), (0.27, 0.78, 0.02), (0.28, 0.66, -0.20), (0.30, 0.80, -0.44), (0.24, 0.46, -0.52))], 2 * nn - 1)
        g, q = sail(B, E, unit(V(1, 0.32 * s, 0)), th=0.048, rows=(0.38, 0.80), notch=0.14, ex=1.4, bow=V(0.05 * s, 0, 0))
        lay(f, "Spine1_2", g, q, (c1, ""), fire)
    for t0, t1, x in ((0.80, 0.90, 0.055),):
        g, q = medial(b, t0, t1, [(0.0, 0.0), (0.14, 0.20), (0.32, 0.28), (0.30, 0.04)], n=5, deg=270, rows=1, notch=0.16)
        for s in (1, -1):
            lay(f, "Spine1_1", g.xf(T(x * s, 0, 0) @ R("y", -10 * s)), q, (c1, ""))
    g, q = paired(b, 0.33, -30, (0.04, 0.06), [(0.24, 0.10, 0.02), (0.36, 0.30, -0.06), (0.30, 0.46, -0.20), (0.10, 0.30, -0.22)], n=6, notch=0.16, rows=(0.38,), sink=0.92)
    pair(f, "Fin_pectoral", g, q, (c1, ""), [fire[1]])
    g, q = paired(b, 0.46, -66, (0.05, 0.02), [(0.10, 0.06, -0.24), (0.16, 0.24, -0.32), (0.10, 0.34, -0.20)], n=5, notch=0.24, sink=0.94)
    pair(f, "+Head", g, q, (c1, ""))


# ------------------------------------------------------------------------------- Rare
def sparkle(p, r, m=None):
    """a four-pointed star with a body, 16 triangles"""
    v = [(0, 0, 0.30 * r), (0, 0, -0.30 * r)] + [(math.sin(math.pi * i / 4) * r * (1 if i % 2 == 0 else 0.34), math.cos(math.pi * i / 4) * r * (1 if i % 2 == 0 else 0.34), 0) for i in range(8)]
    g = fb.flat(v, [(0, 2 + i, 2 + (i + 1) % 8) for i in range(8)] + [(1, 2 + i, 2 + (i + 1) % 8) for i in range(8)])
    return g.xf(T(*p) @ (R("y", 90) if m is None else m))


@fish("Cosmic Lionfish", "Rare", cam=-46, tilt=12)
def cosmic(f):
    """a lionfish: thirteen free spines on the back, feathered pectorals wider than the fish, banded skin, tassels over
    the eyes. Each pectoral turns like the arms of a galaxy and every spine ends in a star"""
    c1, vio, pink, white = (62, 26, 108), (128, 62, 196), (255, 128, 255), (255, 250, 255)
    star_ = neon((255, 244, 190), 0.9)
    b = Body([(0, 0.86, -0.04), (0, 0.45, 0.0), (0, -0.05, 0.02), (0, -0.72, 0.03)], [(0, 0.10, 0.10, 0.12), (0.12, 0.185, 0.195, 0.215), (0.28, 0.225, 0.29, 0.285), (0.46, 0.195, 0.29, 0.27), (0.72, 0.115, 0.18, 0.17), (0.90, 0.055, 0.115, 0.11), (1, 0.04, 0.11, 0.11)], nose=0.10)
    cuts = [0, 0.40, 0.60, 0.80, 1.0]
    # dark bands with pink between and a thin white line on either side of the pink
    edges = [(0.055, 0.105), (0.200, 0.232), (0.318, 0.366), (0.436, 0.486), (0.548, 0.592), (0.660, 0.706), (0.765, 0.790), (0.866, 0.905)]
    inside = lambda w0: (lambda q: np.max([np.minimum(q["r"] - a + w0, c + w0 - q["r"]) for a, c in edges], 0))
    row = lambda lo, hi, more=(): sorted([x for a, c in edges for x in ((a, c, a - 0.011, c + 0.011) if hi < 0.5 else (a, c)) if lo + 0.004 < x < hi - 0.004] + list(more))
    bow = lambda t, e: (0.040 * (1 - ((e - 90) / 90.0) ** 2) - 0.018) * min(1, t / 0.14) * (t < 0.98)
    skin(f, b, cuts, [row(0, 0.40, (0.004, 0.022, 0.15, 0.272)), row(0.40, 0.60), row(0.60, 0.80), row(0.80, 1.0)], 14, (c1, ""), [(pink, "", inside(0.0)), (white, "", inside(0.011), (0,))], warp=bow)
    eye_on(f, b, 0.150, 24, 0.108, (255, 196, 90), c1, pupil=38, up=0.1)
    mouth(f, b, 0.095, 10, pink, c1, r=0.022, n=7, seam_part="Head", jaw=0.02)
    # tassels over the eyes and round the mouth
    p = b.pt(0.155, 52, 0.96)
    f.add("Head", both(tube(curve([p, p + V(0.05, 0.03, 0.16), p + V(0.10, 0.10, 0.27), p + V(0.10, 0.06, 0.36)], 6), [0.026, 0.020, 0.020, 0.026, 0.020, 0.003], 5)), c1)
    q0 = b.pt(0.085, -40, 0.95)
    f.add("Head", both(join(*[wire(curve([q0 + V(0, -dy, 0), q0 + V(0.02, 0.01 - dy, -0.08), q0 + V(0.05, 0.04 - dy, -0.15)], 4), [0.018, 0.014, 0.010, 0.004], 4) for dy in (0, 0.07)])), pink)
    # back spines, banded, each with a star on its tip
    def banded(P, r, cols, seg, **kw):
        """a tapering ray in rings of colour: {rgb: geo}"""
        got = {}
        for i in range(len(P) - 1):
            got.setdefault(cols[i % len(cols)], []).append(fc.wire(P[i:i + 2], r[i:i + 2], seg, **kw))
        return {c: join(*g) for c, g in got.items()}
    tips = []
    for i, t in enumerate(np.linspace(0.215, 0.60, 11)):
        o = b.pt(t, 90, 0.88)
        ln = 0.32 + 0.34 * math.sin(math.pi * (0.22 + 0.62 * i / 10))
        d = unit(V(0.10 * math.sin(i * 2.1), -0.16 - 0.055 * i, 1))
        P = np.array([o + d * ln * u + V(0, -0.10 * ln * u * u, 0) for u in np.linspace(0, 1, 6)])
        for c, g in banded(P, np.linspace(0.027, 0.008, 6), (pink, white), 3).items():
            f.add("Head_spines", g, c)
        if i % 2 == 0:
            tips.append(sparkle(P[-1], 0.056))
    # the skin between the feet of the spines
    g, q = medial(b, 0.20, 0.62, [(-0.04, 0.12), (0.18, 0.20), (0.36, 0.22), (0.54, 0.18), (0.62, 0.04)], n=11, rows=1, notch=0.30, th=0.022)
    f.add("Head_spines", g, vio)
    f.add("Head_star", join(*tips), star_, "n")
    # soft back fin, belly fins and tail
    spotty = (pink, "", lambda q: q["v"] - 0.62)
    g, q = medial(b, 0.69, 0.86, [(0.0, 0.04), (0.10, 0.26), (0.28, 0.32), (0.36, 0.18), (0.26, 0.0)], n=6, rows=2)
    lay(f, "Spine1_1", g, q, (pink, ""))
    g, q = medial(b, 0.67, 0.84, [(0.0, 0.04), (0.10, 0.25), (0.28, 0.31), (0.36, 0.18), (0.26, 0.0)], n=6, deg=270, rows=2)
    lay(f, "Spine1_1", g, q, (pink, ""))
    g, q = caudal(b, [(0.20, 0.23), (0.44, 0.25), (0.54, 0.12), (0.56, 0.0), (0.54, -0.12), (0.44, -0.25), (0.20, -0.23)], n=8, rows=(0.30, 0.62))
    lay(f, "Spine1_2", g, q, (vio, ""), [spotty])
    g, q = paired(b, 0.33, -64, (0.04, 0.02), [(0.08, 0.10, -0.26), (0.14, 0.30, -0.36), (0.12, 0.44, -0.26), (0.04, 0.30, -0.08)], n=6, rows=2)
    pair(f, "+Head", g, q, (pink, ""))
    # the galaxies: free rays that all bend the same way round
    o = b.pt(0.315, -12, 0.90)
    X, Z = unit(V(0.62, -0.42, 0.0)), V(0, 0, 1)
    nr = unit(np.cross(X, Z))
    st, web_e, web_b = [], [], []
    side = {}
    for i, a in enumerate(np.linspace(82, -62, 10)):
        ln = 0.62 + 0.24 * math.sin(math.pi * (i + 1.2) / 11.4)
        P = []
        for u in np.linspace(0, 1, 7):
            ang = rad(a - 34 * u * u)
            P.append(o + (X * math.cos(ang) + Z * math.sin(ang)) * ln * u + nr * 0.10 * u * u + Z * 0.05 * math.sin(rad(a)) * (1 - u))
        P = np.array(P)
        wide = [0.020, 0.027, 0.031, 0.032, 0.028, 0.020, 0.006]
        for c, g in banded(P, np.array(wide), (vio, pink, white, pink, vio, pink), 4, side=np.cross(nr, unit(P[-1] - P[0])), flatten=0.45).items():
            side.setdefault(c, []).append(g)
        if i % 2 == 0:
            st.append(sparkle(P[-1], 0.060, frame((0, 0, 0), nr)))
        web_b.append(P[0]), web_e.append(P[4])
    g, q = sail(np.array(web_b), np.array(web_e), nr, th=0.014, rows=1, notch=0.24)
    side[vio].append(g)
    side[star_] = st
    for c, gs in side.items():
        g = join(*gs)
        for s, tag in ((1, "R"), (-1, "L")):
            f.add(f"Fin_pectoral_{tag}", g if s > 0 else g.mirror(), c, "n" if c is star_ else "")


@fish("Gravity Eel", "Rare", cam=-66, tilt=11)
def gravity(f):
    """an eel caught in orbit: its body makes a full loop round a small black hole, whose glowing disc of matter fills the
    loop, and the lines of light on its skin are pulled in toward it"""
    c1, low, vio, white = (50, 32, 96), (112, 84, 176), (178, 116, 255), (255, 250, 255)
    k = 0.150
    path = [(0, 1.42, 0.34), (0.0, 1.10, 0.42), (0.02, 0.70, 0.50), (0.08, 0.30, 0.575), (k, -0.02, 0.58), (k, -0.40, 0.41), (k, -0.565, 0.0), (0.10, -0.40, -0.41), (0.0, 0.0, -0.575), (-0.10, 0.40, -0.41), (-k, 0.565, 0.0), (-k, 0.40, 0.41), (-k, 0.02, 0.58), (-0.08, -0.30, 0.575), (-0.02, -0.72, 0.46), (0, -1.12, 0.36), (0, -1.55, 0.44)]
    b = Body(path, [(0, 0.060, 0.050, 0.060), (0.035, 0.115, 0.105, 0.105), (0.085, 0.135, 0.145, 0.135), (0.20, 0.125, 0.140, 0.130), (0.60, 0.115, 0.130, 0.120), (0.85, 0.070, 0.090, 0.085), (1, 0.012, 0.035, 0.030)], nose=0.035)
    cuts = [0, 0.145, 0.27, 0.39, 0.51, 0.63, 0.75, 0.87, 1.0]
    skin(f, b, cuts, [8, 4, 5, 5, 5, 5, 4, 3], 14, (c1, ""), [(low, "", lambda q: 62 - q["e"] - 900 * np.maximum(q["t"] - 0.10, 0), (0,))], gill=(0.098, 0.006, 0.05), bias=1.5)
    eye_on(f, b, 0.040, 26, 0.074, white, c1, pupil=42, fwd=0.35, up=0.1)
    mouth(f, b, 0.046, 36, low, None, r=0.018, n=9, jaw=0.012)
    # one long fin along the whole back and round the tail
    for i in range(len(cuts) - 1):
        a0, a1 = max(cuts[i], 0.125), cuts[i + 1]
        n = 3 if i == 0 else 5
        if a1 - a0 < 0.01:
            continue
        ts = np.linspace(a0, a1, n)
        h = lambda t: 0.105 * min(1, (t - 0.12) / 0.08 + 0.05) * (1 + 0.25 * t)
        B = np.array([b.pt(t, 90, 0.80) for t in ts])
        E = np.array([b.pt(t, 90) + b.up(t) * h(t) + b.back(t) * h(t) * 0.55 for t in ts])
        lay(f, b.names[i], *sail(B, E, V(1, 0, 0), th=0.020, rows=1, notch=0.12, web=0.6), (vio, ""))
    # a row of small lights down each flank
    for t in np.concatenate([np.linspace(0.165, 0.60, 13), np.linspace(0.645, 0.90, 8)]):
        i = b.seg(cuts, t)
        if min(abs(t - c) for c in cuts) > 0.008:
            rr = 0.030 * min(1, (1.08 - t) / 0.4)
            f.add(b.names[i], join(*[decal(b, t, d, [(circle(rr, 6), -0.003), ([(0, 0)], 0.012)]) for d in (8, 172)]), vio)
    # the black hole and its disc, riding on the piece of the loop below it
    H = V(0, 0, 0.0)
    f.add("Core_hole", ell(H, 0.165, 16, 11), (10, 6, 18))
    M = T(*H) @ R("z", 0) @ R("y", 90) @ R("x", 26) @ R("y", 14)
    dring = lambda r0, r1, h: lathe([(r0, 0), ((r0 + r1) / 2, h), (r1, 0), ((r0 + r1) / 2, -h), (r0, 0)], 26, M, 100)
    f.add("Core_disc", dring(0.200, 0.255, 0.020), neon((255, 236, 200), 0.85), "n")
    f.add("Core_disc", dring(0.268, 0.345, 0.014), neon(vio, 0.7), "n")
    f.add("Core_halo", dring(0.355, 0.400, 0.009), low)
    pair(f, "+Head", *paired(b, 0.108, -8, (0.02, 0.045), [(0.12, 0.05, 0.06), (0.18, 0.16, 0.0), (0.12, 0.20, -0.08)], n=4), (vio, ""))


# ------------------------------------------------------------------------------- the swim code, in small
def posed(f, ph=1.2, amp=1.0, turn=0.0):
    """the parts of a fish in the middle of a stroke: client/Animator.luau for spines (fish, eel, whale, stiff)"""
    G = {"fish": (5, 0.024, -0.09, 0.2), "eel": (8.2, 0.02, -0.015, 0.09), "whale": (3.6, 0.014, -0.075, 0.165)}
    to = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)  # Blender -> Roblox
    back = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)

    def box(gs):
        b = [(to(g.v).min(0), to(g.v).max(0)) for g in gs]
        vol = [np.prod(hi - lo) for lo, hi in b]
        b = [x for x, k in zip(b, vol) if k >= max(vol) * 0.4]
        lo, hi = np.min([x[0] for x in b], 0), np.max([x[1] for x in b], 0)
        return (lo + hi) / 2, (hi - lo) / 2
    segs, heads = {}, []
    for nm, g in f.parts.items():
        m = re.match(r"(Spine\w?1)_(\d+)", nm)
        if m:
            segs.setdefault(int(m[2]), []).append(nm)
        elif re.match(r"Head(_belly)?__", nm):
            heads.append(g)
    if not segs:
        return dict(f.parts)
    vert = any(nm.startswith("SpineV") for nm in f.parts)
    n = len(segs)
    bx = [box([f.parts[k] for k in segs[i]]) for i in range(n)]
    bd = box(heads or [g for nm, g in f.parts.items() if nm.startswith("Head")])
    into = lambda p, b: np.clip(p, b[0] - b[1], b[0] + b[1])

    def meet(a, b):
        lo, hi = np.maximum(a[0] - a[1], b[0] - b[1]), np.minimum(a[0] + a[1], b[0] + b[1])
        return (lo + hi) / 2
    J = [meet(bd, bx[0])] + [meet(bx[i - 1], bx[i]) for i in range(1, n)]
    J.append(into(bx[-1][0] * 2 - J[-1], bx[-1]))
    nose = V(J[0][0], J[0][1], min(bd[0][2] - bd[1][2], J[0][2] - 0.01))
    J = [nose] + J
    every = np.concatenate([to(g.v) for g in f.parts.values()])
    size = every.max(0) - every.min(0)
    gait = "whale" if vert else "eel" if n >= 7 else "stiff" if n <= 1 or bd[1][0] * 2 > size[2] * 0.55 or "Puffer" in f.name else "fish"
    ln = [np.linalg.norm(J[i + 1] - J[i]) for i in range(n + 1)]
    L = sum(ln)
    half = [np.zeros(3)] + [np.minimum(bx[i][1], (bx[i - 1] if i else bd)[1]) for i in range(n)]
    P, s, last, Ms = J[0].copy(), 0.0, 0.0, []
    if gait != "stiff":
        kk, a0, a1, a2 = G[gait]
        A = lambda s: (a0 + (a1 + a2 * s) * s) * L * amp * math.sin(ph - kk * s)
        P = P + (V(0, A(0), 0) if vert else V(A(0), 0, 0))
    for i in range(n + 1):
        s1 = s + ln[i] / L
        ms = (s + s1) / 2
        w = (-0.05 + 0.64 * ms ** 3) * amp * math.sin(ph - 1.6 * ms) if gait == "stiff" else math.atan((A(s1) - A(s)) / ln[i])
        yaw = turn * (0.35 - ms) + (0 if vert else w)
        c_, s_ = math.cos(-w if vert else yaw), math.sin(-w if vert else yaw)
        Rm = np.array([[1, 0, 0], [0, c_, -s_], [0, s_, c_]]) if vert else np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
        u = (J[i + 1] - J[i]) / ln[i]
        if i:
            d = abs((w if vert else yaw) - last)
            P = P - Rm @ u * (half[i][1] * 0.7 if vert else half[i][0] * 0.75) * d * d / (d + 0.05)
        last = w if vert else yaw
        Ms.append((Rm, P - Rm @ J[i]))
        P = Rm @ J[i + 1] + (P - Rm @ J[i])
        s = s1
    out = {}
    headish = re.compile(r"Head|Eye|Pupil|Mouth|Claw|Antenna|Teeth|Crest")
    for nm, g in f.parts.items():
        m = re.match(r"Spine\w?1_(\d+)", nm)
        if m:
            k = int(m[1]) + 1
        elif headish.match(nm):
            k = 0
        else:
            c = box([g])[0]
            off = [np.linalg.norm(c - J[i] - (J[i + 1] - J[i]) * np.clip((c - J[i]) @ (J[i + 1] - J[i]) / ln[i] ** 2, 0, 1)) for i in range(n + 1)]
            k = int(np.argmin(off))
        Rm, t = Ms[k]
        out[nm] = Geo(back(to(g.v) @ Rm.T + t), back(to(g.n) @ Rm.T), g.f)
    return out


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        LOD[0] = 1.0
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
        f.parts = {k: clean(g) for k, g in f.parts.items()}
        f.parts = {k: g for k, g in f.parts.items() if len(g.f)}
    return out


def picked():
    want = (arg("only") or "").replace(" ", "").split(",")
    return [n for n in ALL if want == [""] or n.replace(" ", "") in want]


def over(f):
    n, tr, lo, hi = stats(f)
    p, t = BUDGET[RARITY[f.name]]
    return n, tr, hi - lo, ("   <<<<<< OVER %d / %d" % (p, t)) if n > p or tr > t else ""


def count():
    for f in build(picked()):
        n, tr, size, bad = over(f)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(size, 2)}{bad}")
        if "list" in sys.argv:
            for nm, g in sorted(f.parts.items()):
                print("   ", nm, len(g.f))


VIEWS = {"s": (-90, 3), "f": (-4, 5), "t": (-60, 60), "b": (-140, 25), "u": (-60, -40)}


def game_neon(bpy):
    """in the previews neon shines 1.6 times as bright as its colour, like in the game"""
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    for m in bpy.data.materials:
        if m.name.startswith("C") and m.name[7:8] == "n":
            p = m.node_tree.nodes["Principled BSDF"]
            p.inputs["Base Color"].default_value = (0, 0, 0, 1)
            p.inputs["Specular IOR Level"].default_value = 0
            p.inputs["Emission Color"].default_value = (*[lin(min(1, int(m.name[i:i + 2], 16) / 255 * 1.6)) for i in (1, 3, 5)], 1)
            p.inputs["Emission Strength"].default_value = 1.0


def tiles():
    import bpy
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (480, 360) if quick else (800, 600), 8 if quick else 24)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    fast = "eevee" in sys.argv  # on the graphics card: a second a picture, for when the processor is busy
    if fast:
        bpy.context.scene.render.engine = "BLENDER_EEVEE"
        bpy.context.scene.eevee.taa_render_samples = 32
    for f in build(picked()):
        t0 = time.time()
        rest = f.parts
        for v in (arg("views") or "a").split("+"):
            f.parts = posed(f, *{"w": (1.2, 1.2, 0.0), "v": (3.4, 1.2, 0.5)}[v]) if v in "wv" else rest
            objs = fc.to_scene(bpy, f)
            game_neon(bpy)
            if fast:
                for m in bpy.data.materials:
                    if m.name[7:8] == "t":
                        m.surface_render_method = "BLENDED"
            pts = np.concatenate([g.v for g in f.parts.values()])
            az, ti = (f.cam, f.tilt) if v in "awv" else VIEWS[v]
            if v in "wv":
                ti = 42
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}{'' if v == 'a' else '_' + v}.png")
            bpy.ops.render.render(write_still=True)
            for o in objs:
                bpy.data.objects.remove(o)
            f.parts = rest
        n, tr, size, bad = over(f)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(size, 2)}, {time.time() - t0:.1f}s{bad}")


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, size, bad = over(f)
        assert not bad, (f.name, bad)
        lo, hi = stats(f)[2:]
        fc.to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            assert (b - a).min() >= 0.004, (f.name, nm, b - a)
            tok = token(nm)
            assert tok != "g", nm
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok, "material": "Neon" if tok == "n" else "SmoothPlastic",
                         "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0,
                         "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        man[f.name] = {"rarity": RARITY[f.name], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n, "parts": parts}
        print(f"{f.name}: {n} parts, {tr} triangles")
    assert sum(x["partCount"] for x in man.values()) <= 800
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
    was = fb.IMPORT_LUAU
    lua = was
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8f.py (export). Puts the 16 rebuilt space fish into the game."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 8f"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    cols, w, top, pad = 4, 600, 84, 12
    h = w * 3 // 4
    W, H = cols * (w + pad) + pad, -(-len(ALL) // cols) * (h + top) + pad
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[88, 104, 176]]]) * (1 - t) + np.array([[[44, 38, 100]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(ALL):
        x, y = pad + (i % cols) * (w + pad), (i // cols) * (h + top)
        im.alpha_composite(Image.open(os.path.join(TILES, n.replace(" ", "") + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS), (x, y + top))
        d.text((x + w / 2, y + 34), n, font=font(34), fill="white", anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
        d.text((x + w / 2, y + 66), RARITY[n], font=font(22), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet", "count")), None)
    if mode:
        globals()[mode]()
