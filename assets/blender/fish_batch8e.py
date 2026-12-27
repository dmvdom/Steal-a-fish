"""Fish batch 8e: rays, octopuses and squids - 16 fish in the smooth, true-to-life style. Toolkit and rules of
fish_batch4.py / 5b / 5c / 7b: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up. New here:
  * Ray: one skin with a real wing section that thickens into the body, cut into the pieces the swim code bends;
    every piece but the first reaches a little way under the one before it, so nothing opens in mid stroke
  * paint(): markings are cut out of the skin itself; stamp() / trace() lay small ones exactly on the faces under them
  * gaze(): an animal's eye - dark rim, one real iris colour, shaped pupil, highlight, a hood of skin - in 3 parts
  * octopus arms go two to a limb ("Arm1" .. "Arm4"): neighbours move alike anyway, and it saves half the parts
  * pose: a copy of the ray, octopus, turtle and spine moves of client/Animator.luau, to look for gaps

    python assets/blender/run_slot.py fish_batch8e.py export
    python assets/blender/run_slot.py fish_batch8e.py tiles [only=MantaRay,Stingray] [quick] [views=a+s+f+t+b+u] [pose=1.6]
    python assets/blender/fish_batch8e.py sheet            puts the tiles together (needs Pillow)
"""
import hashlib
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
from fish_batch4 import (INK, LOD, SPACING, TAU, V, WHITE, Body, Fish, Geo, R, S, T, arg, body, both, cone, curve, cut_geo, dome, ell,  # noqa: E402
                         flat, frame, grid_faces, join, lidgeo, loft, mix, rad, smooth, star, stats, tube, unit)
from fish_batch5c import clean, lathe, to_scene, token, torus  # noqa: E402
from fish_batch7b import Arm, ahead, hit, hull, neon, plan, unseen  # noqa: E402
from fish_batch7d import game_neon  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8E_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8e"), "tiles")
NAME = "FishBatch8e"
BUDGET = {"Common": (16, 2500), "Uncommon": (20, 3000), "Rare": (26, 4000), "Epic": (32, 5000), "Legendary": (40, 7000)}
RARITY, ALL = {}, {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- skins
def sheet_(P, th=0.02, closed=False):
    """A smooth fin: P = a grid of points (n, m, 3), th = half thickness per point (0 at the rim closes it).
    Returns its two sides; closed = the grid goes round (its last row meets the first)."""
    P = np.asarray(P, float)
    n, m = P.shape[:2]
    v = P.reshape(-1, 3)
    fs = grid_faces(n, m, closed)
    N = smooth(v, fs)
    t = np.broadcast_to(np.asarray(th, float), (n, m)).reshape(-1, 1)
    return Geo(v + N * t, N, fs), Geo(v - N * t, -N, fs)


def rimmed(n, m, th, root=0.6, sides=True):
    """half thickness for sheet_: thick at the root (first row), nothing at the other edges"""
    u, w = np.linspace(0, 1, n)[:, None], np.linspace(-1, 1, m)[None]
    k = (1 - u ** 3) * (root + (1 - root) * np.sin(np.pi * np.clip(u * 0.8 + 0.2, 0, 1)))
    k = k * (np.sqrt(np.maximum(1 - w ** 4, 0)) if sides else 1)
    return th * k


def trim_(g, height, mids=1):
    """cut_geo with true curves: the crossing points are searched for on every edge, and `mids` more points between
    them inside each triangle. Returns (above, below)"""
    F = g.f
    H = lambda p: height(p[:, 0], p[:, 1], p[:, 2]) + 1e-7
    h = H(g.v)
    up = h[F] >= 0
    k = up.sum(1)
    out = [[F[k == 3]], [F[k == 0]]]
    v, n = [g.v], [g.n]
    size = len(g.v)
    for lone, sel in ((True, k == 1), (False, k == 2)):
        T_ = F[sel]
        if not len(T_):
            continue
        j = np.argmax(up[sel] == lone, 1)
        r = np.arange(len(T_))
        a, b, c = T_[r, j], T_[r, (j + 1) % 3], T_[r, (j + 2) % 3]
        qs = []
        for i in range(mids + 2):  # rays from the corner that stands alone to the other side
            w = i / (mids + 1)
            e, en = g.v[b] * (1 - w) + g.v[c] * w, g.n[b] * (1 - w) + g.n[c] * w
            lo, hi = np.zeros(len(a)), np.ones(len(a))
            for _ in range(18):
                m = (lo + hi) / 2
                same = (H(g.v[a] + (e - g.v[a]) * m[:, None]) >= 0) == lone
                lo, hi = np.where(same, m, lo), np.where(same, hi, m)
            m = hi[:, None]
            v.append(g.v[a] + (e - g.v[a]) * m)
            q = g.n[a] + (en - g.n[a]) * m
            n.append(q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9))
            qs.append(size + r)
            size += len(a)
        mine, other = (0, 1) if lone else (1, 0)
        half = (mids + 1) // 2
        for i in range(mids + 1):
            out[mine].append(np.stack([a, qs[i], qs[i + 1]], 1))
            out[other].append(np.stack([b if i < half else c, qs[i + 1], qs[i]], 1))
        out[other].append(np.stack([b, c, qs[half]], 1))
    v, n = np.concatenate(v), np.concatenate(n)
    res = []
    for o in out:
        f_ = np.concatenate(o)
        ar = np.linalg.norm(np.cross(v[f_[:, 1]] - v[f_[:, 0]], v[f_[:, 2]] - v[f_[:, 0]]), axis=1)
        res.append(Geo(v, n, f_[ar > 1e-7]))
    return res


def finer(g, height, near):
    """cuts every triangle near the line height = 0 in four (their neighbours follow, so no gap opens)"""
    h = height(g.v[:, 0], g.v[:, 1], g.v[:, 2])[g.f]
    big = (h.min(1) < near) & (h.max(1) > -near)
    v, n, mid_, fs = list(g.v), list(g.n), {}, []
    edges = {tuple(sorted((t[i], t[(i + 1) % 3]))) for t in g.f[big].tolist() for i in range(3)}

    def m(a, b):
        k = tuple(sorted((a, b)))
        if k not in mid_:
            e = g.v[b] - g.v[a]  # the new point lies on the curve the normals describe, not on the flat face
            c = (g.v[a] + g.v[b]) / 2 + ((e @ g.n[a]) * g.n[a] - (e @ g.n[b]) * g.n[b]) / -8
            mid_[k] = len(v)
            v.append(c), n.append(unit(g.n[a] + g.n[b]))
        return mid_[k]
    for t in g.f.tolist():
        for _ in range(3):  # turned until the split sides come first
            q = [tuple(sorted((t[i], t[(i + 1) % 3]))) in edges for i in range(3)]
            if sum(q) in (0, 3) or (q[0] and not q[2]):
                break
            t = t[1:] + t[:1]
        a, b, c = t
        if sum(q) == 3:
            x, y, z = m(a, b), m(b, c), m(c, a)
            fs += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        elif sum(q) == 2:
            x, y = m(a, b), m(b, c)
            fs += [(x, b, y), (a, x, y), (a, y, c)]
        elif sum(q) == 1:
            x = m(a, b)
            fs += [(a, x, c), (x, b, c)]
        else:
            fs.append((a, b, c))
    return Geo(np.array(v), np.array(n), np.array(fs))


def paint(geo, rules, mids=1):
    """cuts a skin into colours: rules = [(tag, colour, material, height)], the first one that is above 0 wins.
    Returns [(tag, colour, material, geo)] and what is left"""
    out = []
    for tag, rgb, mat, h in rules:
        if not len(geo.f):
            break
        on, geo = trim_(geo, h, mids)
        if len(on.f):
            out.append((tag, rgb, mat, on))
    return out, geo


def inlay(f, piece, geo, base, rules, mirror=None):
    """paint() straight into the fish; mirror = the name of the same piece on the other side"""
    done, rest = paint(geo, rules)
    for tag, rgb, mat, g in done + [("", base, "", rest)]:
        if len(g.f):
            f.add(piece + tag, g, rgb, mat)
            if mirror:
                f.add(mirror + tag, g.mirror(), rgb, mat)


def oval(x0, y0, rx, ry, turn=0.0, wob=0.0, k=3, ph=0.0):
    """height function of an (uneven) oval seen from above"""
    c, s = math.cos(rad(turn)), math.sin(rad(turn))

    def h(x, y, z):
        a, b = ((x - x0) * c + (y - y0) * s) / rx, (-(x - x0) * s + (y - y0) * c) / ry
        return 1 + wob * np.sin(k * np.arctan2(b, a) + ph) - np.hypot(a, b)
    return h


def pool(p, n, rx, ry, up=(0, 0, 1), k=4, turn=0.0):
    """height function of a rounded patch on a skin, round p (n = the way out there); k = 2 oval .. 8 nearly square"""
    M = frame(p, n, up) @ R("z", turn)
    o, X, Y, Z = np.asarray(p, float), M[:3, 0], M[:3, 1], M[:3, 2]

    def h(x, y, z):
        q = np.stack([x, y, z], -1) - o
        return np.where(q @ Z > -0.8 * max(rx, ry), 1 - (np.abs(q @ X / rx) ** k + np.abs(q @ Y / ry) ** k) ** (1 / k), -1)
    return h


def most(*hs):
    return lambda x, y, z: np.max([h(x, y, z) for h in hs], 0)


def stamp(g, p, n, pts, lift=0.008, up=(0, 0, 1), hole=None, depth=0.6):
    """A flat marking laid on the faces of g round p (n = the way out there): pts = its outline [(x, y)] in the
    plane of the skin, star-shaped round (0, 0). hole = scale of an inner edge (a ring)."""
    M = frame(p, n, up)
    r = M[:3, :3]
    nn = r[:, 2]
    pts = np.asarray(pts, float)
    rows = [pts] + ([pts * hole] if hole else [pts[:1] * 0])
    vs, ns = [], []
    for row in rows:
        for x, y in row:
            o = np.asarray(p, float) + r[:, 0] * x + r[:, 1] * y
            q = hit(g, o + nn * depth, -nn)
            q = q if q and abs((q[0] - o) @ nn) < 0.45 * depth + 0.1 else (o, nn)
            vs.append(q[0] + q[1] * lift), ns.append(q[1])
    k = len(pts)
    if hole:
        fs = [t for i in range(k) for t in ((i, (i + 1) % k, k + (i + 1) % k), (i, k + (i + 1) % k, k + i))]
    else:
        fs = [(i, (i + 1) % k, k) for i in range(k)]
    return Geo(vs, ns, fs)


def blob(r, k=8, wob=0.0, rng=None, sx=1.0, sy=1.0, turn=0.0):
    a = np.arange(k) / k * TAU + turn
    w = 1 + (np.array([rng.uniform(-wob, wob) for _ in a]) if rng else 0)
    return np.stack([np.cos(a) * r * sx * w, np.sin(a) * r * sy * w], 1)


def spark(r, points=4, inner=0.30, turn=0.0):
    a = np.arange(points * 2) / (points * 2) * TAU + math.pi / 2 + turn
    k = np.where(np.arange(points * 2) % 2 == 0, 1.0, inner) * r
    return np.stack([np.cos(a) * k, np.sin(a) * k], 1)


def trace(cast, pts, w, lift=0.010, step=0.09, taper=(1, 1)):
    """a line on a skin: pts are what cast(point) turns into (place, way out). Returns [(middle of the piece, geo)]"""
    p = np.array(pts, float)
    q = [p[i] + (p[i + 1] - p[i]) * u for i in range(len(p) - 1) for u in np.linspace(0, 1, max(1, int(round(np.linalg.norm(p[i + 1] - p[i]) / step))), endpoint=False)] + [p[-1]]
    hits = [cast(x) for x in q]
    C, N = np.array([h[0] for h in hits]), np.array([h[1] for h in hits])
    d = np.gradient(C, axis=0)
    s = np.cross(N, d)
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    ww = (w * np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(taper)), taper))[:, None]
    L, Q = C + s * ww + N * lift, C - s * ww + N * lift
    return [((C[i] + C[i + 1]) / 2, Geo([L[i], Q[i], Q[i + 1], L[i + 1]], [N[i], N[i], N[i + 1], N[i + 1]], [(0, 1, 2), (0, 2, 3)])) for i in range(len(C) - 1)]


class Ray:
    """The skin of a ray, right half: lead(u) and trail(u) give the front and back edge (x, y) from the middle (0) to
    the wing tip (1); H(u) = half thickness, lift(x, y) = where the middle of the wing lies, bump(x, y) = what
    the back adds. cuts = the shares u where one swim piece ends and the next begins."""

    def __init__(s, lead, trail, H, lift=lambda x, y: x * 0, bump=None, cuts=(0.26, 0.55, 0.78), nu=(5, 4, 4, 5), nc=11, nb=7, under=0.7, blunt=0.26, by="x", front=1.7, over=0.05, tipd=1.5):
        if by == "x":
            A, B = curve([(*p, 0) for p in lead], 260), curve([(*p, 0) for p in trail], 260)
            W = A[-1, 0]
            s.lead = lambda u: np.stack([u * W, np.interp(u * W, A[:, 0], A[:, 1])], -1)
            s.trail = lambda u: np.stack([u * W, np.interp(u * W, B[:, 0], B[:, 1])], -1)
        else:
            s.lead, s.trail = lead, trail
        hu = curve([(a, b, 0) for a, b in H], 200)
        s.H = lambda u: np.interp(u, hu[:, 0], np.maximum(hu[:, 1], 0.004))
        s.lift, s.bump, s.under, s.blunt = lift, bump, under, blunt
        cu = [0.0, *cuts, 1.0]
        us, s.idx = [0.0], [0]
        for k in range(len(cu) - 1):
            q = np.linspace(0, 1, nu[k] + 1)[1:]
            q = 1 - (1 - q) ** tipd if k == len(cu) - 2 else q
            us += list(cu[k] + (cu[k + 1] - cu[k]) * q)
            s.idx.append(len(us) - 1)
        s.us, s.cuts, s.over = np.array(us), cu, over
        cs = lambda n: np.linspace(0, 1, n) ** front
        s.grid = {1: s.skin(s.us, cs(nc), 1), -1: s.skin(s.us, cs(nb), -1)}
        s.cs = {1: cs(nc), -1: cs(nb)}
        s.nrm = {}
        for side in (1, -1):
            G = s.grid[side]
            full = np.concatenate([G[:0:-1] * V(-1, 1, 1), G])
            n, m = full.shape[:2]
            N = smooth(full.reshape(-1, 3), grid_faces(n, m, False)).reshape(n, m, 3)
            N = N if N[..., 2].sum() * side > 0 else -N
            s.nrm[side] = N[n - len(G):]
        s.top = join(*[s.piece(k, 1) for k in range(len(cu) - 1)])
        s.low = join(*[s.piece(k, -1) for k in range(len(cu) - 1)])

    def skin(s, us, cs, side):
        L, B = s.lead(np.asarray(us, float)), s.trail(np.asarray(us, float))
        c = np.asarray(cs, float)[None, :, None]
        p = L[:, None] * (1 - c) + B[:, None] * c
        c = c[..., 0]
        q = np.sqrt(np.maximum(1 - np.maximum(1 - c / s.blunt, 0) ** 2, 0)) * (1 - np.maximum((c - s.blunt) / (1 - s.blunt), 0) ** 1.7)
        z = s.lift(p[..., 0], p[..., 1])
        h = s.H(np.asarray(us, float))[:, None] * q
        h = h * (1 if side > 0 else s.under)
        if s.bump and side > 0:
            h = h + s.bump(p[..., 0], p[..., 1]) * np.minimum(1, q * 2.2)
        return np.concatenate([p, (z + side * h)[..., None]], -1)

    def piece(s, k, side):
        i0, i1 = s.idx[k], s.idx[k + 1]
        G, N = s.grid[side][i0:i1 + 1], s.nrm[side][i0:i1 + 1]
        if k == 0:
            G, N = np.concatenate([G[:0:-1] * V(-1, 1, 1), G]), np.concatenate([N[:0:-1] * V(-1, 1, 1), N])
        else:  # reaches under the piece before it
            Q = s.skin([s.us[i0] - s.over], s.cs[side], side)
            z = s.lift(Q[..., 0], Q[..., 1])
            Q[..., 2] = z + (Q[..., 2] - z) * 0.80 - side * 0.004
            G, N = np.concatenate([Q, G]), np.concatenate([N[:1], N])
        n, m = G.shape[:2]
        return Geo(G.reshape(-1, 3), N.reshape(-1, 3), grid_faces(n, m, False))

    def seg(s, p):
        """which piece a point of the skin belongs to, and on which side: (0 = body, 1.. = wing piece, +1 / -1)"""
        x, y = abs(p[0]), p[1]
        g = s.grid[1]
        d = np.min((g[..., 0] - x) ** 2 + (g[..., 1] - y) ** 2, 1)
        i = int(np.argmin(d))
        k = sum(i > j for j in s.idx[1:-1])
        return k, 1 if p[0] >= 0 else -1

    def down(s, p, side=1):
        """the point of the skin above (or below) (x, y)"""
        h = hit(s.top if side > 0 else s.low, (abs(p[0]), p[1], 5 * side), (0, 0, -side))
        if h and p[0] < 0:
            h = (h[0] * V(-1, 1, 1), h[1] * V(-1, 1, 1))
        if not h:
            z = float(s.lift(np.array(abs(p[0])), np.array(p[1])))
            h = (V(p[0], p[1], z), V(0, 0, side))
        return h

    def name(s, p):
        k, sd = s.seg(p)
        return "Head" if k == 0 else f"Wing{1 if sd > 0 else 2}_{k - 1}"

    def build(s, f, top, low, rules=(), low_rules=(), low_tag="_belly"):
        """adds every piece, painted; rules as in paint(), height(|x|, y, z)"""
        ab = lambda rs: [(t, c, m, (lambda h: lambda x, y, z: h(np.abs(x), y, z))(h)) for t, c, m, h in rs]
        for k in range(len(s.cuts) - 1):
            a, b = ("Head", None) if k == 0 else (f"Wing1_{k - 1}", f"Wing2_{k - 1}")
            inlay(f, a, s.piece(k, 1), top(k) if callable(top) else top, ab(rules), b)
            if low is None:
                inlay(f, a, s.piece(k, -1), top(k) if callable(top) else top, [], b)
            else:
                inlay(f, a + low_tag, s.piece(k, -1), low, ab(low_rules), b + low_tag if b else None)

    def mark(s, f, p, pts, tag, rgb, mat="", side=1, mirror=True, **kw):
        """a stamp on the wing or the back, given to the piece it lies on"""
        q, n = s.down(p, side)
        g = s.top if side > 0 else s.low
        g = stamp(g if p[0] >= 0 else g.mirror(), q, n, pts, up=(0, 1, 0), **kw)
        f.add(s.name(q) + tag, g, rgb, mat)
        if mirror:
            f.add(s.name(q * V(-1, 1, 1)) + tag, g.mirror(), rgb, mat)

    def draw(s, f, pts, w, tag, rgb, mat="", side=1, mirror=True, **kw):
        for c, g in trace(lambda p: s.down(p, side), pts, w, **kw):
            f.add(s.name(c) + tag, g, rgb, mat)
            if mirror:
                f.add(s.name(c * V(-1, 1, 1)) + tag, g.mirror(), rgb, mat)


def whip(f, pts, radii, cols, name="Tail1", per=5, seg=7, flat_=1.0):
    """a tail in len(cols) pieces"""
    n = len(cols) * per + 1
    P = curve(pts, n)
    r = np.interp(np.linspace(0, 1, n), *zip(*radii))
    for k, c in enumerate(cols):
        i0 = max(0, k * per - 1)
        rr = r[i0:(k + 1) * per + 1].copy()
        if k:
            rr[0] *= 0.8
        f.add(f"{name}_{k}", tube(P[i0:(k + 1) * per + 1], rr, seg, side=(1, 0, 0), flatten=flat_), c)
    return P, r


# ------------------------------------------------------------------------------- eyes and arms
def welt(r, h, n=16):
    """the soft edge of skin an eye sits in: only the half of the ring one can see"""
    a = np.linspace(0, TAU, n, endpoint=False)
    G = np.array([[((r + h * math.cos(b)) * math.cos(x), (r + h * math.cos(b)) * math.sin(x), h * math.sin(b)) for x in a] for b in np.radians((-35, 25, 85, 150))])
    N = np.array([[(math.cos(b) * math.cos(x), math.cos(b) * math.sin(x), math.sin(b)) for x in a] for b in np.radians((-35, 25, 85, 150))])
    return Geo(G.reshape(-1, 3), N.reshape(-1, 3), grid_faces(4, n, True))


def gaze(f, pos, out, size, iris, pupil=(1.0, 1.0), pd=30, look=(0.0, 0.0), bulge=0.74, lid=None, lid_rgb=None, lidpart="Head", rim=INK, ring=0.13, up=(0, 0, 1), sides=(1, -1), tilt=0, ia=58, low=None, glow=False, shine=1.0, seg=16, ink=INK):
    """An animal's eye in three parts: a dark ball, an iris of one colour, a shaped pupil (width, height), a highlight.
    lid = how far the hood of skin comes down (0 .. 1); ring = the soft edge of skin round it."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = unit(V(look[0], look[1], 1))
    a = np.linspace(0, TAU, seg, endpoint=False)
    band = lambda b0, b1, r, n: (lambda p: Geo(p * r, p, grid_faces(n + 1, seg, True)))(np.array([[(math.sin(b) * math.cos(x), math.sin(b) * math.sin(x), math.cos(b)) for x in a] for b in np.radians(np.linspace(b0, b1, n + 1))]).reshape(-1, 3))
    q = dome((0, 0, 1), 1.0, pd, seg, 2)
    v = q.v.copy()
    if len(pupil) > 2:  # a bar with square ends, like an octopus has
        t = np.hypot(v[:, 0], v[:, 1])
        w = np.where(t > 1e-6, 1 / np.maximum((np.abs(v[:, 0]) ** 4 + np.abs(v[:, 1]) ** 4) ** 0.25 / np.maximum(t, 1e-9), 1e-6), 1)
        v[:, :2] *= w[:, None]
    v[:, 0] *= pupil[0]
    v[:, 1] *= pupil[1]
    v[:, 2] = np.sqrt(np.maximum(1 - v[:, 0] ** 2 - v[:, 1] ** 2, 0))
    L = frame((0, 0, 0), g, (0, 1, 0))
    pu = Geo(v * 1.050, v, q.f).xf(L)
    ir = dome((0, 0, 1), 1.022, ia, seg, 2).xf(L)
    sh = join(dome(unit(g + V(0.30, 0.38, 0)), 1.078, 13 * shine, 9, 1), dome(unit(g + V(-0.30, -0.30, 0)), 1.072, 6 * shine, 7, 1))
    parts = [("Pupil", join(band(ia * 0.90, 102, 1.0, 2)), rim, ""), ("Pupil", pu, ink, ""), ("Eye", ir, iris, "n" if glow else ""), ("Eye_shine", sh, WHITE, "n")]
    if lid_rgb is not None:
        sk = []
        if ring:
            sk.append(welt(1.03, ring))
        if lid is not None:
            sk.append(lidgeo(62 - 78 * lid, 100, 1.115).xf(R("z", -tilt)))
        if low is not None:
            sk.append(lidgeo(62 - 78 * low, 100, 1.11).xf(R("z", 180)))
        parts.append((lidpart, join(*sk), lid_rgb, ""))
    for nm, q, col, mt in parts:
        for s in sides:
            f.add(nm, q.xf(E) if s > 0 else q.xf(E).mirror(), col, mt)
    return E


def thorn(p, q, r0, r1=0.0, k=3, up=(0, 0, 1)):
    """a tiny round-looking thread from p to q with hardly any triangles; r1 = 0: it ends in a point"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    M = frame(p, q - p, up)[:3, :3]
    a = np.arange(k) / k * TAU + math.pi / 2
    n = np.stack([np.cos(a), np.sin(a), a * 0], 1) @ M.T
    if r1 > 0:
        return Geo(np.concatenate([p + n * r0, q + n * r1]), np.concatenate([n, n]), grid_faces(2, k, True))
    return Geo(np.concatenate([p + n * r0, q[None]]), np.concatenate([n, unit(q - p)[None]]), [(i, (i + 1) % k, k) for i in range(k)])


def arm_skin(a, i0, i1, seg, open0=False, wide=62, under=-90, k0=0.82):
    """the skin of an Arm between two stations, split into (back, underside)"""
    g = a.skin(i0, i1, seg, open0, k0)
    c = np.degrees(np.linspace(0, TAU, seg, endpoint=False) + math.pi / 2 + math.pi / seg)
    low = np.abs((c - under + 180) % 360 - 180) < wide
    col = np.tile(np.repeat(np.arange(seg), 2), len(g.f) // (2 * seg))
    return Geo(g.v, g.n, g.f[~low[col]]), Geo(g.v, g.n, g.f[low[col]])


def nub(p, n, r, k=6, h=0.42):
    """a sucker: a little rounded button, 2 k triangles less its back"""
    M = frame(p, n)
    a = np.arange(k) / k * TAU
    v = np.concatenate([np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 - 0.1 * r], 1), [[0, 0, r * h]]])
    nn = np.concatenate([np.stack([np.cos(a) * 0.75, np.sin(a) * 0.75, a * 0 + 0.66], 1), [[0, 0, 1.0]]])
    return Geo(v, nn, [(i, (i + 1) % k, k) for i in range(k)]).xf(M)


def arms8(f, shapes, prof, cols, under, cuts=(0, 6, 15), seg=8, suck=(0.30, 0.96, 0.5, 2.5), pair=lambda i: i // 2 + 1, side_=-90, tag="_pale", wide=62, own=(1,), rows=2, spread=26):
    """Eight arms, two to a limb. shapes = [(direction in degrees, [(out, up, sideways)])]"""
    res = []
    for i, (dg, pts) in enumerate(shapes):
        to, sd = plan(dg)
        a = Arm(to(pts), prof, sd, cuts[-1] + 1)
        res.append(a)
        nm = f"Arm{pair(i)}"
        col = cols(i) if callable(cols) else cols
        for k in range(len(cuts) - 1):
            i0 = cuts[k] - 1 if k else 0
            up_, lo_ = arm_skin(a, i0, cuts[k + 1], seg, k > 0, wide, side_)
            if under is None or k not in own:
                f.add(f"{nm}_{k}", join(up_, lo_), col[k])
            else:
                f.add(f"{nm}_{k}", up_, col[k]), f.add(f"{nm}_{k}{tag}", lo_, under)
        if suck and under is not None:
            t0, t1, q, gap = suck
            t = t0
            while t < t1:
                r = max(float(np.interp(t, a.t, a.r)) * q, 0.018)
                k = next(j for j in range(len(cuts) - 1) if t <= cuts[j + 1] / cuts[-1] + 1e-9)
                for j in ((-1, 1) if rows == 2 else (0,)):
                    p, w = a.at(t, side_ + spread * j, 0.985)
                    if k in own:
                        f.add(f"{nm}_{k}{tag}", nub(p, w, r), under)
                t += r * gap / a.len
    return res


def collar(r0, z0, r1, z1, dirs, dip=0.10, n=48, rows=5, c=(0, 0.0), flare=0.6, th=None):
    """the web between the arms of an octopus: a skirt from the head down to the arms, reaching further along each one"""
    a = np.linspace(0, TAU, n, endpoint=False) + rad(dirs[0])
    k = np.max([np.maximum(0, np.cos(np.clip((np.degrees(a) - d + 180) % 360 - 180, -24, 24) / 24 * math.pi / 2)) ** 1.4 for d in dirs], 0)
    G = []
    for q in np.linspace(0, 1, rows):
        r = r0 + (r1 + dip * k - r0) * q ** (1 + flare)
        z = z0 + (z1 - z0 - 0.35 * dip * k) * q ** (1 / (1 + flare))
        G.append(np.stack([np.cos(a) * r + c[0], np.sin(a) * r + c[1], a * 0 + z], 1))
    G.append(np.stack([np.cos(a) * r * 0.90 + c[0], np.sin(a) * r * 0.90 + c[1], a * 0 + z - 0.035], 1))
    v = np.concatenate(G)
    fs = grid_faces(rows + 1, n, True)
    return Geo(v, smooth(v, fs, np.repeat(V(c[0], c[1], min(z0, z1) - 0.2)[None], len(v), 0)), fs)


# =============================================================================== the rays
def cephalic(f, pts, h, out_rgb, in_rgb, th=0.045, cup=0.10, piece="Head", inner="Head", n=8):
    """the paddles beside a manta's mouth: a scoop standing on edge, cupped toward the mouth"""
    c = curve(pts, n)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    upv = V(0, 0, 1) - d * d[:, 2:3]
    upv /= np.linalg.norm(upv, axis=1, keepdims=True)
    out = np.cross(d, upv)
    out *= np.where(out[:, :1] < 0, -1, 1)
    w = np.linspace(-1, 1, 6)
    hh = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(h)), h)
    P = np.array([[c[i] + upv[i] * x * hh[i] - out[i] * cup * hh[i] / max(h) * x * x for x in w] for i in range(n)])
    t = th * np.interp(np.linspace(0, 1, n), [0, 0.2, 0.9, 1], [1, 1, 0.55, 0.0])[:, None] * np.sqrt(np.maximum(1 - w ** 4, 0))[None]
    a, b = sheet_(P, t)
    if (a.n[:, 0]).sum() < 0:
        a, b = b, a
    f.add(piece, both(a), out_rgb), f.add(inner, both(b), in_rgb)


@fish("Manta Ray", "Epic", view="top", cam=-32, tilt=34)
def manta(f):
    back, mid, white, ink = (36, 48, 104), (62, 80, 146), (240, 242, 248), (20, 24, 52)
    lift = lambda x, y: 0.50 * (np.abs(x) / 1.95) ** 2.3 - 0.02
    ry = Ray([(0, 0.80), (0.30, 0.79), (0.46, 0.67), (0.80, 0.56), (1.20, 0.30), (1.60, -0.14), (1.86, -0.58), (1.95, -0.84)],
             [(0, -0.84), (0.16, -0.82), (0.40, -0.60), (0.80, -0.36), (1.20, -0.34), (1.60, -0.54), (1.86, -0.76), (1.95, -0.86)],
             [(0, 0.25), (0.14, 0.24), (0.24, 0.185), (0.42, 0.115), (0.70, 0.065), (1, 0.008)], lift, lambda x, y: 0.10 * np.exp(-(x / 0.30) ** 2 - ((y - 0.10) / 0.62) ** 2),
             cuts=(0.25, 0.50, 0.75), nu=(6, 5, 5, 6), nc=13, nb=8, under=0.72, blunt=0.30)
    # the white shoulder patches every reef manta wears, hooked back at the outer end; paler tips to the wings
    sh = lambda x, y, z: np.minimum(np.minimum(0.62 - 0.30 * (x - 0.3) - y + 0.02 * np.sin(x * 9), y - (0.36 - 0.34 * np.maximum(x - 0.30, 0) ** 1.0 - 0.10 * np.cos((x - 0.25) * 5.0))) * 4, np.minimum(x - 0.17 + 0.3 * (y - 0.3), 1.02 - x - 0.35 * (0.4 - y)) * 3)
    hook = oval(0.93, 0.13, 0.13, 0.25, -30, 0.05)
    trim = lambda x, y, z: (np.interp(x, [0, 0.4, 0.8, 1.2, 1.6, 1.86, 1.95], [-1.5, -0.62, -0.37, -0.34, -0.54, -0.76, -0.86]) + 0.085 + 0.018 * np.sin(x * 17) - y) * 3
    ry.build(f, back, white, [("", white, "", most(sh, hook)), ("_mid", mid, "", trim)], [("_mid", mid, "", lambda x, y, z: np.where(x > 0.45, trim(x, y, z) + 0.10, -1))], low_tag="")
    # mouth: a wide slot at the very front
    lip = [(x, 0.0) for x in np.linspace(-0.27, 0.27, 9)]
    f.add("Head_dark", stamp(join(ry.top, ry.low), (0, 0.80, -0.035), (0, 1, -0.05), np.array([(0.285, 0.0), (0.20, 0.052), (0.0, 0.066), (-0.20, 0.052), (-0.285, 0.0), (-0.20, -0.046), (0, -0.056), (0.20, -0.046)]), 0.006, depth=0.4), ink)
    cephalic(f, [(0.37, 0.60, -0.01), (0.45, 0.84, -0.02), (0.47, 1.08, -0.05), (0.40, 1.28, -0.10), (0.30, 1.36, -0.13)], [0.13, 0.165, 0.150, 0.105, 0.03], back, white)
    # gill slits and the belly spots divers tell them apart by
    r = random.Random(3)
    for i in range(5):
        ry.mark(f, (0.24 - 0.022 * i, 0.40 - 0.095 * i), np.array([(0.085, 0.0), (0, 0.016), (-0.085, 0.004), (0, -0.018)]), "_dark", ink, side=-1)
    for x, y, q in ((0.06, -0.12, 0.045), (0.17, -0.24, 0.035), (0.05, -0.36, 0.05), (0.26, -0.10, 0.028), (0.14, -0.46, 0.028)):
        ry.mark(f, (x, y), blob(q, 7, 0.2, r), "_dark", ink, side=-1)
    gaze(f, (0.475, 0.585, 0.055), (0.90, 0.36, 0.24), 0.105, (150, 128, 96), (1.15, 0.80), 36, lid=0.10, lid_rgb=back)
    a, b = sheet_([[(0, y0 + (y1 - y0) * v, z) for v in np.linspace(0, 1, 5)] for y0, y1, z in ((-0.56, -0.88, 0.05), (-0.64, -0.90, 0.15), (-0.75, -0.93, 0.225), (-0.86, -0.95, 0.25))], rimmed(4, 5, 0.024))
    f.add("Head", join(a, b), back)
    whip(f, [(0, -0.72, 0.03), (0, -1.05, 0.03), (0.03, -1.45, 0.07), (0.10, -1.85, 0.16)], [(0, 0.075), (0.2, 0.048), (1, 0.010)], (back, back), seg=7)


@fish("Stingray", "Rare", view="top", cam=-36, tilt=42)
def stingray(f):
    skin, dark, pale = (138, 114, 92), (50, 42, 38), (232, 221, 208)
    # the edge of the disc runs in waves
    def lift(x, y):
        x = np.abs(x)
        q = np.clip((x / 1.32) ** 2 + ((y - 0.0) / 1.30) ** 4 * 0.2, 0, 1.2)
        return 0.115 * q ** 1.5 * np.sin(np.arctan2(y, x) * 4.6 + 0.5) + 0.10 * (x / 1.32) ** 2
    ry = Ray([(0, 1.02), (0.12, 0.985), (0.40, 0.78), (0.80, 0.46), (1.10, 0.20), (1.27, 0.00), (1.32, -0.20)],
             [(0, -0.92), (0.16, -0.98), (0.40, -0.96), (0.72, -0.80), (1.05, -0.58), (1.26, -0.40), (1.32, -0.20)],
             [(0, 0.19), (0.18, 0.175), (0.40, 0.105), (0.70, 0.055), (0.92, 0.034), (1, 0.010)], lift, lambda x, y: 0.10 * np.exp(-(x / 0.24) ** 2 - ((y - 0.05) / 0.55) ** 2),
             cuts=(0.32, 0.66), nu=(5, 6, 7), nc=12, nb=6, under=0.45, blunt=0.22, front=1.4)
    rim = lambda x, y, z: np.maximum(np.abs(x) - np.interp(y, [-0.98, -0.80, -0.54, -0.2, 0.16, 0.46, 0.78, 1.02], [0.30, 0.66, 1.01, 1.265, 1.07, 0.73, 0.33, -0.02]), 0) - 0.004
    ry.build(f, skin, pale, [("_pale", pale, "", rim)], low_tag="_pale")
    r = random.Random(12)
    pts, k = [], 0
    while len(pts) < 34 and k < 4000:
        k += 1
        x, y = r.uniform(0.07, 1.13), r.uniform(-0.84, 0.72)
        q = r.uniform(0.045, 0.078) * (1 - 0.25 * x)
        if y > 0.92 - 0.80 * x - 0.10 or y < -1.02 + 0.52 * x + 0.10 or math.hypot(x - 0.22, y - 0.50) < 0.20:
            continue
        if min(abs(x - 0.4224), abs(x - 0.8712)) < q + 0.012 or any(math.dist((x, y), p[:2]) < q + p[2] + 0.055 for p in pts):
            continue
        pts.append((x, y, q))
    for x, y, q in pts:
        ry.mark(f, (x, y), blob(q, 7, 0.18, r, 1.0, 1.15, r.uniform(0, 3)), "_spot", dark, lift=0.009)
    # eyes on knobs, a breathing hole behind each of them
    g = ell((0.235, 0.47, 0.235), (0.135, 0.20, 0.105), 12, 8)
    f.add("Head", both(g), skin)
    gaze(f, (0.285, 0.505, 0.285), (0.80, 0.34, 0.42), 0.100, (214, 170, 84), (1.15, 0.62), 34, lid=0.24, lid_rgb=skin)
    q = stamp(join(ry.top, g), (0.27, 0.285, 0.26), (0.55, -0.45, 0.8), blob(0.062, 8, 0, None, 1.0, 0.75), 0.010)
    f.add("Head_spot", both(q), dark)
    # nostrils, mouth and gills under the snout
    ry.mark(f, (0, 0.62), np.array([(0.15, -0.015), (0.08, 0.02), (0, 0.03), (-0.08, 0.02), (-0.15, -0.015), (0, -0.012)]), "_spot", dark, side=-1, mirror=False)
    for i in range(5):
        ry.mark(f, (0.27 - 0.018 * i, 0.36 - 0.09 * i), np.array([(0.06, 0.0), (0, 0.012), (-0.06, 0.004), (0, -0.014)]), "_spot", dark, side=-1)
    # pelvic fins
    P = np.array([[(0.10 + 0.06 * u + (0.17 + 0.10 * u) * v, -0.80 - 0.42 * u - 0.05 * math.sin(v * math.pi) * u + 0.10 * v * v, -0.02 - 0.03 * u) for v in np.linspace(0, 1, 6)] for u in np.linspace(0, 1, 5)])
    a, b = sheet_(P, rimmed(5, 6, 0.04))
    f.add("Head", both(join(a, b)), skin)
    # the whip, with a row of thorns before it and the sting on it
    P, rr = whip(f, [(0, -0.80, 0.06), (0, -1.20, 0.10), (0.06, -1.62, 0.26), (0.20, -2.02, 0.44), (0.42, -2.30, 0.50)], [(0, 0.115), (0.25, 0.068), (0.6, 0.040), (1, 0.010)], (skin, dark), per=7, seg=7)
    th = [cone((0, y, float(ry.down((0, y))[0][2]) - 0.01), (0, y - 0.05, float(ry.down((0, y))[0][2]) + 0.055), 0.022, 4) for y in np.linspace(0.12, -0.70, 6)]
    f.add("Head_spot", join(*th), dark)
    i = 6
    f.add("Tail1_0_pale", cone(P[i] + V(0, 0, rr[i] * 0.5), P[i] + V(0.02, -0.40, 0.20), 0.030, 6), pale)


@fish("Electric Ray", "Epic", view="top", cam=-34, tilt=42)
def electric(f):
    tan, cream, choc, glow = (214, 166, 98), (255, 238, 198), (112, 70, 42), neon((255, 214, 40), 0.72)
    amber = (176, 116, 40)
    kid = lambda x, y, z: 1 - np.hypot((x - 0.60 + 0.20 * ((y - 0.18) / 0.46) ** 2) / 0.175, (y - 0.18) / 0.47)
    lift = lambda x, y: 0.05 * (np.abs(x) / 1.04) ** 2
    ry = Ray([(0, 0.86), (0.26, 0.885), (0.52, 0.84), (0.80, 0.63), (0.98, 0.30), (1.035, 0.06)],
             [(0, -0.70), (0.26, -0.74), (0.52, -0.66), (0.80, -0.44), (0.98, -0.14), (1.035, 0.04)],
             [(0, 0.215), (0.25, 0.205), (0.50, 0.170), (0.75, 0.125), (0.93, 0.075), (1, 0.012)], lift,
             lambda x, y: 0.05 * np.exp(-(x / 0.22) ** 2 - ((y + 0.1) / 0.6) ** 2) + 0.055 * np.clip(kid(np.abs(x), y, 0) * 2.2, 0, 1),
             cuts=(0.34, 0.68), nu=(6, 7, 7), nc=17, nb=7, under=0.55, blunt=0.30, front=1.25, over=0.13)
    ry.build(f, tan, cream, [("_organ", amber, "", kid)])
    # the living battery: a honeycomb of cells standing in each kidney-shaped organ
    hexa = blob(0.047, 6)
    for i in range(-3, 9):
        for j in range(-2, 4):
            x, y = 0.60 + 0.098 * (j + 0.5 * (i % 2)) - 0.10, 0.18 + (i - 2.5) * 0.085
            if kid(x, y, 0) > 0.24 and min(abs(x - 0.352), abs(x - 0.704)) > 0.030:
                ry.mark(f, (x, y), hexa, "_cell", glow, "n", lift=0.012)
    # ringed spots, like the ocellate torpedo wears them
    r = random.Random(5)
    for x, y, q in ((0.0, 0.06, 0.092), (0.0, -0.36, 0.088), (0.24, -0.16, 0.080), (0.23, -0.52, 0.072), (0.52, -0.46, 0.082), (0.90, 0.20, 0.052), (0.84, -0.18, 0.062), (0.22, 0.24, 0.05), (0.50, 0.72, 0.050), (0.13, -0.02, 0.026), (0.40, -0.32, 0.040), (0.10, -0.60, 0.040), (0.13, 0.68, 0.045), (0.86, 0.46, 0.036)):
        m = x > 0.01
        ry.mark(f, (x, y), blob(q, 10, 0.05, r), "_pale", cream, lift=0.008, mirror=m)
        if q > 0.045:
            ry.mark(f, (x, y), blob(q * 0.60, 8, 0.08, r), "_spot", choc, lift=0.015, mirror=m)
    g = ell((0.175, 0.52, 0.225), (0.115, 0.15, 0.085), 11, 7)
    f.add("Head", both(g), tan)
    gaze(f, (0.205, 0.565, 0.265), (0.62, 0.52, 0.58), 0.090, (236, 190, 70), (1.15, 0.62), 34, lid=0.20, lid_rgb=tan)
    q = stamp(join(ry.top, g), (0.205, 0.385, 0.25), (0.35, -0.6, 0.8), blob(0.045, 7), 0.010)
    f.add("Head_spot", both(q), choc)
    ry.mark(f, (0, 0.58), np.array([(0.13, -0.02), (0.07, 0.025), (0, 0.04), (-0.07, 0.025), (-0.13, -0.02), (0, -0.02)]), "_spot", choc, side=-1, mirror=False)
    # round pelvic fins, then a stout tail that really swims: two back fins and a paddle
    P = np.array([[(0.10 + 0.05 * u + (0.24 + 0.06 * u) * v, -0.58 - 0.46 * u * (1 - 0.35 * v ** 2), -0.02) for v in np.linspace(0, 1, 6)] for u in np.linspace(0, 1, 5)])
    a, b = sheet_(P, rimmed(5, 6, 0.05))
    f.add("Head", both(join(a, b)), tan)
    whip(f, [(0, -0.36, 0.02), (0, -0.85, 0.03), (0, -1.30, 0.05), (0, -1.66, 0.09)], [(0, 0.12), (0.2, 0.165), (0.45, 0.125), (0.8, 0.070), (1, 0.045)], (tan, tan), per=5, seg=10)

    def lobe(y0, y1, h, z0, lean, k=6):
        u, v = np.linspace(0, 1, 5), np.linspace(0, 1, k)
        P = np.array([[(0, y0 + (y1 - y0) * w - lean * x + 0.0, z0 + h * x * (1 - 0.45 * (2 * w - 1) ** 2 * x)) for w in v] for x in u])
        return join(*sheet_(P, rimmed(5, k, 0.028)))
    f.add("Tail1_0", lobe(-0.86, -1.08, 0.24, 0.11, 0.13), tan)
    f.add("Tail1_1", lobe(-1.18, -1.38, 0.22, 0.09, 0.13), tan)
    P = np.array([[(0, -1.52 - 0.36 * x + 0.07 * x * (2 * w - 1) ** 2, 0.09 + (2 * w - 1) * (0.05 + 0.20 * math.sin(math.pi * min(1, x * 0.72 + 0.10)))) for w in np.linspace(0, 1, 8)] for x in np.linspace(0, 1, 6)])
    f.add("Tail1_1_pale", join(*sheet_(P, rimmed(6, 8, 0.036))), cream)


@fish("Moon Ray", "Epic", view="top", cam=-30, tilt=50)
def moon(f):
    lit, shine, sea, deep = (206, 210, 222), (250, 250, 255), (150, 156, 174), (92, 98, 124)
    glow = (255, 246, 214)
    # both edges are arcs of a circle: the wings ARE a crescent moon
    ph, R1, C1 = rad(116), 1.42, V(0, -0.52)
    tip = C1 + R1 * V(math.sin(ph), math.cos(ph))
    y0 = -0.36
    yc = (tip[0] ** 2 + tip[1] ** 2 - y0 ** 2) / (2 * (tip[1] - y0))
    R2 = y0 - yc
    p2 = math.atan2(tip[0], tip[1] - yc)
    sq = lambda u: np.asarray(u, float)
    lead = lambda u: np.stack([np.sin(sq(u) * ph) * R1, C1[1] + np.cos(sq(u) * ph) * R1], -1) + np.stack([sq(u) * 0, 0.05 * np.exp(-(sq(u) / 0.16) ** 2)], -1)
    trail = lambda u: np.stack([np.sin(sq(u) * p2) * R2, yc + np.cos(sq(u) * p2) * R2], -1)
    crater = [(0.62, 0.30, 0.165), (0.98, -0.12, 0.150), (0.34, -0.02, 0.105), (0.80, 0.02, 0.070), (1.20, -0.50, 0.095), (0.66, -0.18, 0.085), (0.42, 0.62, 0.075), (1.25, -0.80, 0.055), (0.93, 0.27, 0.060), (0.0, 0.18, 0.115)]

    def bump(x, y):
        z = 0.10 * np.exp(-(x / 0.30) ** 2 - ((y - 0.25) / 0.45) ** 2)
        for cx, cy, r in crater:
            d = np.hypot(np.abs(x) - cx, y - cy) / r
            z = z + r * 0.30 * np.exp(-((d - 1.0) / 0.26) ** 2) - r * 0.42 * np.clip(1 - d ** 2, 0, 1)
        return z
    lift = lambda x, y: 0.26 * (np.abs(x) / 1.42) ** 2.2 - 0.05
    ry = Ray(lead, trail, [(0, 0.22), (0.12, 0.21), (0.28, 0.155), (0.55, 0.10), (0.80, 0.055), (1, 0.008)], lift, bump, cuts=(0.20, 0.45, 0.70), nu=(5, 5, 5, 6), nc=12, nb=4, under=0.55, blunt=0.22, by="u", front=1.12, tipd=1.2)
    floor = most(*[(lambda cx, cy, r: lambda x, y, z: 1 - np.hypot(x - cx, y - cy) / (r * 0.80))(*c) for c in crater])
    maria = most(oval(0.30, 0.30, 0.17, 0.26, 20, 0.16, 3), oval(0.86, 0.10, 0.20, 0.13, -40, 0.18, 4, 1.0), oval(1.10, -0.36, 0.11, 0.20, -20, 0.15, 3, 2.0), oval(0.52, 0.04, 0.12, 0.15, 0, 0.15, 3, 0.4))
    inner = lambda x, y, z: np.minimum(maria(x, y, z), (0.685 * ph - np.arctan2(x, y - C1[1])) * 4)
    edge = lambda x, y, z: (np.hypot(x, y - C1[1]) - (R1 - 0.075)) * 5
    ry.build(f, lit, deep, [("_deep", deep, "", floor), ("_sea", sea, "", inner), ("_shine", shine, "", edge)], low_tag="_deep")
    gaze(f, (0.265, 0.655, 0.185), (0.62, 0.62, 0.46), 0.110, (255, 206, 96), (1.1, 0.66), 34, lid=0.22, lid_rgb=lit)
    f.add("Head", both(ell((0.225, 0.62, 0.135), (0.13, 0.16, 0.10), 11, 7)), lit)
    ry.mark(f, (0, 0.66), np.array([(0.16, -0.02), (0.08, 0.02), (0, 0.03), (-0.08, 0.02), (-0.16, -0.02), (0, -0.015)]), "_shine", shine, side=-1, mirror=False)
    whip(f, [(0, -0.22, 0.06), (0, -0.62, 0.05), (0.02, -1.05, 0.10), (0.0, -1.52, 0.24)], [(0, 0.105), (0.25, 0.055), (1, 0.026)], (lit, lit), per=6, seg=8)
    # the full moon it carries at the end of its tail
    f.add("Tail1_1_glow", ell((0.0, -1.63, 0.275), 0.135, 13, 9), glow, "n")


@fish("Comet Ray", "Rare", view="top", cam=-36, tilt=40)
def comet(f):
    blue, sky, white, deep = (58, 98, 206), (120, 214, 255), (244, 250, 255), (38, 60, 150)
    lift = lambda x, y: 0.20 * (np.abs(x) / 1.36) ** 1.8 - 0.02
    ry = Ray([(0, 1.22), (0.16, 1.15), (0.34, 0.90), (0.60, 0.44), (0.95, -0.10), (1.22, -0.56), (1.36, -0.92)],
             [(0, -0.62), (0.18, -0.62), (0.42, -0.58), (0.72, -0.62), (1.02, -0.74), (1.24, -0.86), (1.36, -0.94)],
             [(0, 0.24), (0.16, 0.225), (0.34, 0.14), (0.62, 0.07), (1, 0.008)], lift, lambda x, y: 0.13 * np.exp(-(x / 0.24) ** 2 - ((y - 0.25) / 0.6) ** 2),
             cuts=(0.30, 0.64), nu=(5, 5, 5), nc=12, nb=5, under=0.6, blunt=0.24, front=1.3)
    # white hot at the nose, cooling in tongues toward the back
    far = lambda x, y: 1.24 - y - 0.62 * x
    tong = lambda x, k, p: np.abs(np.sin(x * k + p)) ** 1.5  # noqa: E731
    hot = lambda x, y, z: (0.60 + 0.20 * np.abs(np.cos(np.arctan2(x, 1.10 - y) * 3.0)) ** 1.4 - np.hypot(x * 1.12, 1.10 - y)) * 2  # the nucleus, with licks of fire round it
    warm = lambda x, y, z: (0.80 + 0.62 * tong(x, 7.0, 0.35) - far(x, y)) * 2
    ry.build(f, blue, deep, [("_hot", white, "", hot), ("_warm", sky, "", warm)], low_tag="")
    gaze(f, (0.262, 0.74, 0.115), (0.84, 0.36, 0.36), 0.128, (40, 120, 255), (1.0, 1.0), 30, lid=0.02, lid_rgb=white, lidpart="Head_hot")
    # streamers torn off the back edge, and the great tail of light
    def stream(p, q, w, bend=(0, 0, 0), n=6):
        c = curve([p, (V(*p) + V(*q)) / 2 + V(*bend), q], n)
        t = np.linspace(0, 1, n)
        ww = w * np.interp(t, [0, 0.25, 1], [0.9, 1, 0.04])
        P = np.stack([c + V(1, 0, 0.18) * (x * ww[:, None]) + V(0, 0, 0.05) * (1 - x * x) * ww[:, None] * 2 for x in np.linspace(-1, 1, 5)], 1)
        th = (0.030 * (1 - t ** 2))[:, None] * np.sqrt(np.maximum(1 - np.linspace(-1, 1, 5) ** 2, 0))[None]
        return join(*sheet_(P, th))
    for k, rows in enumerate((((0.52, -0.50, -1.62, 0.115), (0.76, -0.54, -1.34, 0.095)), ((0.97, -0.62, -1.80, 0.095), (1.17, -0.74, -1.46, 0.070)))):
        g = join(*[stream((x, y, float(lift(np.array(x), 0)) + 0.005), (x + 0.16, y1, float(lift(np.array(x), 0)) + 0.14), w, (0.07, 0, -0.05)) for x, y, y1, w in rows])
        f.add(f"Wing1_{k}_warm", g, sky), f.add(f"Wing2_{k}_warm", g.mirror(), sky)
    n = 17
    P = curve([(0, -0.30, 0.07), (0, -0.95, 0.05), (0.02, -1.60, 0.10), (0.05, -2.35, 0.24)], n)
    t = np.linspace(0, 1, n)
    for scale, nm, col, mt, reach in ((1.0, "", sky, "t45", 1.0), (0.52, "_core", white, "n", 0.74)):
        r = scale * np.interp(t / reach, [0, 0.22, 0.55, 1], [0.15, 0.20, 0.15, 0.004])
        for k in range(2):
            i0, i1 = max(0, k * 8 - (1 if mt == "n" and k else 0)), min(n - 1, (k + 1) * 8)
            i1 = min(i1, int(np.ceil(reach * (n - 1))))
            g = tube(P[i0:i1 + 1], np.maximum(r[i0:i1 + 1], 0.004), 8, side=(1, 0, 0), flatten=0.72, cap=k == 1 or mt == "n")
            f.add(f"Tail1_{k}{nm}", g, col, mt)
    # the coma: a veil of light blown back from its brow
    x = np.linspace(-0.62, 0.62, 13)
    e = np.array([[a, float(np.interp(abs(a), [0, 0.16, 0.34, 0.60, 0.95], [1.22, 1.15, 0.90, 0.44, -0.10])), float(lift(np.array(a), 0)) + 0.01] for a in x])
    o = np.array([unit(V(a * 1.5, 0.75, 0)) for a in x])
    w = 0.17 * (1 - (x / 0.66) ** 2) + 0.02
    G = np.array([[e[i] + o[i] * w[i] * v for v in (-0.5, 0.15, 0.65, 1.0)] for i in range(13)])
    f.add("Head_coma", join(*sheet_(G, np.array([0.10, 0.085, 0.05, 0.003])[None] * np.ones((13, 1)))), sky, "t50")
    # sparks it leaves behind
    rr = random.Random(2)
    for x, y, q in ((0.17, -0.10, 0.060), (0.36, -0.30, 0.045), (0.62, -0.28, 0.050), (0.74, -0.44, 0.040), (0.0, -0.38, 0.050)):
        ry.mark(f, (x, y), spark(q), "_hot", white, mirror=x > 0.01, lift=0.010)


@fish("Constellation Manta", "Legendary", view="top", cam=-32, tilt=34)
def constellation(f):
    night, violet, rimc, star_ = (30, 34, 108), (84, 70, 196), neon((120, 156, 255), 0.70), WHITE
    lift = lambda x, y: 0.62 * (np.abs(x) / 2.15) ** 2.2 + 0.05 * np.sin(np.abs(x) * 2.6) - 0.03
    ld = [(0, 0.92), (0.30, 0.91), (0.50, 0.76), (0.86, 0.72), (1.26, 0.52), (1.66, 0.10), (1.96, -0.44), (2.15, -1.06)]
    tl = [(0, -0.95), (0.18, -0.92), (0.44, -0.66), (0.86, -0.38), (1.26, -0.34), (1.66, -0.52), (1.96, -0.82), (2.15, -1.10)]
    ry = Ray(ld, tl, [(0, 0.27), (0.13, 0.26), (0.23, 0.20), (0.42, 0.12), (0.70, 0.065), (1, 0.008)], lift, lambda x, y: 0.11 * np.exp(-(x / 0.32) ** 2 - ((y - 0.10) / 0.66) ** 2),
             cuts=(0.24, 0.49, 0.74), nu=(6, 6, 6, 7), nc=14, nb=7, under=0.72, blunt=0.30)
    # the Milky Way runs over it from wing to wing
    way = lambda x, y, z: np.minimum(y - (-0.12 + 0.24 * np.sin(x * 1.9 + 0.4) - 0.16 * x ** 1.6 - 0.10 + 0.035 * np.sin(x * 13)), (0.40 + 0.20 * np.sin(x * 1.9 + 0.3) - 0.22 * x ** 1.6 + 0.045 * np.sin(x * 10 + 1)) - y) * 3
    hole = most(oval(0.52, 0.10, 0.12, 0.07, 20, 0.2), oval(1.10, 0.14, 0.17, 0.06, -20, 0.2, 3, 1))
    ry.build(f, night, violet, [("_way", violet, "", lambda x, y, z: np.minimum(way(x, y, z), -hole(x, y, z)))], low_tag="_way")
    # its edge is a thin line of dawn
    n = 25
    for nm, e, q in (("lead", ry.lead, 0), ("trail", ry.trail, 1)):
        u = np.linspace(0.285 if q == 0 else 0.07, 1.0, n)
        P = np.column_stack([e(u), lift(e(u)[:, 0], 0)])
        w = 0.024 * np.interp(u, [0, 0.8, 1], [1, 0.8, 0.5])
        for k in range(4):
            ii = [i for i in range(n) if ry.cuts[k] - 0.02 <= u[i] <= ry.cuts[k + 1] + 0.02]
            if len(ii) < 2:
                continue
            g = tube(P[ii], w[ii], 5, side=(0, 0, 1))
            if k == 0:
                f.add("Head_edge", both(g), rimc, "n")
            else:
                f.add(f"Wing1_{k - 1}_edge", g, rimc, "n"), f.add(f"Wing2_{k - 1}_edge", g.mirror(), rimc, "n")
    # two drawings in the stars: a fish on its right wing, a sea horse on its left
    pisces = [(0.44, 0.24), (0.66, 0.46), (0.98, 0.50), (1.28, 0.28), (1.58, 0.04), (1.80, -0.06), (1.74, -0.36), (1.58, 0.04), (1.30, -0.10), (0.96, -0.16), (0.64, -0.06), (0.44, 0.24)]
    horse = [(0.46, 0.44), (0.70, 0.34), (0.86, 0.52), (1.10, 0.42), (1.14, 0.14), (0.94, -0.06), (1.20, -0.20), (1.50, -0.12), (1.72, -0.30), (1.62, -0.48)]
    big = {(0.98, 0.50), (1.58, 0.04), (0.44, 0.24), (0.86, 0.52), (1.50, -0.12)}
    for pts, sg in ((pisces, 1), (horse, -1)):
        ry.draw(f, [V(x * sg, y) for x, y in pts], 0.0125, "_star", star_, "n", mirror=False, step=0.13, lift=0.012)
        for x, y in dict.fromkeys(pts):
            ry.mark(f, V(x * sg, y), spark(0.105 if (x, y) in big else 0.066), "_star", star_, "n", mirror=False, lift=0.018)
    r = random.Random(8)
    for _ in range(26):
        x = r.uniform(0.36, 1.95) * r.choice((1, -1))
        a_, b_ = ry.lead(abs(x) / 2.15), ry.trail(abs(x) / 2.15)
        y = b_[1] + (a_[1] - b_[1]) * r.uniform(0.14, 0.86)
        if min(math.dist((x, y), (p[0] * s, p[1])) for pts, s in ((pisces, 1), (horse, -1)) for p in pts) > 0.13:
            ry.mark(f, V(x, y), blob(r.uniform(0.014, 0.024), 4), "_star", star_, "n", mirror=False, lift=0.010)
    # a crown of stars over its brow, one on every step of its spine
    for x, y, q in ((0, 0.70, 0.115), (0.145, 0.66, 0.075), (0.27, 0.57, 0.052)):
        ry.mark(f, V(x, y), spark(q), "_star", star_, "n", mirror=x > 0, lift=0.016)
    for y, q in ((0.34, 0.055), (0.10, 0.048), (-0.14, 0.042), (-0.36, 0.036), (-0.56, 0.030)):
        ry.mark(f, V(0, y), spark(q), "_star", star_, "n", mirror=False, lift=0.012)
    # belly: gill slits of light and a scatter of stars
    for i in range(5):
        ry.mark(f, (0.27 - 0.024 * i, 0.46 - 0.105 * i), np.array([(0.10, 0.0), (0, 0.016), (-0.10, 0.004), (0, -0.018)]), "_edge", rimc, "n", side=-1)
    for x, y, q in ((0.10, -0.16, 0.055), (0.24, -0.34, 0.035), (0.05, -0.46, 0.032), (0.66, 0.20, 0.050), (1.0, 0.02, 0.040), (1.35, 0.02, 0.045)):
        ry.mark(f, (x, y), spark(q), "_star", star_, "n", side=-1)
    f.add("Head", stamp(join(ry.top, ry.low), (0, 0.92, -0.04), (0, 1, -0.05), np.array([(0.30, 0.0), (0.20, 0.058), (0.0, 0.074), (-0.20, 0.058), (-0.30, 0.0), (-0.20, -0.05), (0, -0.062), (0.20, -0.05)]), 0.006, depth=0.4), night)
    cephalic(f, [(0.39, 0.68, -0.01), (0.50, 0.96, -0.03), (0.54, 1.24, -0.02), (0.47, 1.48, 0.04), (0.34, 1.58, 0.13)], [0.14, 0.18, 0.165, 0.115, 0.03], night, violet, inner="Head_way", n=9)
    gaze(f, (0.490, 0.690, 0.135), (0.78, 0.40, 0.42), 0.132, neon((110, 190, 255), 0.75), (1.0, 1.0), 30, lid=0.12, lid_rgb=night, glow=True)
    # a tail like a shooting star, in two trains
    for s in (1, -1):
        m = 13
        c = curve([(0.03 * s, -0.78, 0.04), (0.09 * s, -1.20, 0.05), (0.24 * s, -1.66, 0.14), (0.30 * s, -2.10, 0.32), (0.18 * s, -2.42, 0.50)], m)
        t = np.linspace(0, 1, m)
        w = np.interp(t, [0, 0.12, 0.6, 1], [0.05, 0.075, 0.085, 0.01])
        tw = 0.3 + 0.9 * t
        sd = np.stack([np.cos(tw) * s, tw * 0, np.sin(tw)], 1)
        G = np.stack([c + sd * (x * w)[:, None] for x in np.linspace(-1, 1, 5)], 1)
        th = (0.034 * (1 - 0.7 * t))[:, None] * np.sqrt(np.maximum(1 - np.linspace(-1, 1, 5) ** 2, 0))[None]
        for k, (i0, i1) in enumerate(((0, 6), (6, 12))):
            f.add(f"Tail1_{k}", join(*sheet_(G[i0:i1 + 1], th[i0:i1 + 1])), (night, violet)[k])
    f.add("Tail1_1_star", both(star((0.17, -2.46, 0.52), 0.17, (0.3, 0.25, 1), points=4, inner=0.28, thick=0.35, up=(0, 1, 0))), star_, "n")


@fish("Paper Crane Ray", "Rare", view="top", cam=-38, tilt=30)
def paper(f):
    paper_, red, ink = (250, 249, 242), (244, 62, 62), (40, 40, 52)
    th = 0.011

    def leaf(pts, faces):
        """one sheet of folded paper: every face flat, white above and red below; the corners are shared, so it is closed"""
        p = np.array(pts, float)
        fs = np.array(faces, int)
        q = p[fs]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        n[n[:, 2] < 0] *= -1
        c = np.zeros_like(p)
        np.add.at(c, fs.reshape(-1), np.repeat(n, 3, 0))
        c /= np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-9)
        k = np.arange(len(fs) * 3).reshape(-1, 3)
        N = np.repeat(n, 3, 0)
        return Geo((p + c * th)[fs].reshape(-1, 3), N, k), Geo((p - c * th)[fs].reshape(-1, 3), -N, k)
    # the wing: creases fan out from the shoulder, up and down in turn; the tip is folded back and shows the red side
    root = [V(0.13, 0.62, 0.05), V(0.16, 0.10, 0.12), V(0.13, -0.44, 0.04)]
    m1 = [V(0.62, 0.50, 0.22), V(0.62, 0.24, 0.12), V(0.62, -0.02, 0.23), V(0.62, -0.26, 0.13), V(0.62, -0.50, 0.18)]
    m2 = [V(1.12, 0.24, 0.36), V(1.12, 0.04, 0.27), V(1.12, -0.14, 0.37), V(1.12, -0.32, 0.28), V(1.12, -0.50, 0.32)]
    tp = [V(1.62, -0.16, 0.55), V(1.70, -0.36, 0.52), V(1.56, -0.50, 0.50)]
    A = [(root + m1, [(0, 3, 4), (0, 4, 1), (1, 4, 5), (1, 5, 6), (1, 6, 2), (2, 6, 7)]),
         (m1 + m2, [t for i in range(4) for t in ((i, i + 5, i + 6), (i, i + 6, i + 1))]),
         (m2 + tp, [(0, 5, 1), (1, 5, 6), (1, 6, 2), (2, 6, 3), (3, 6, 7), (3, 7, 4)])]
    for k, (p, fs) in enumerate(A):
        if k:  # a flap that reaches in under the piece before it
            m = 5
            e = [q + V(-0.07, 0.0, -0.030) for q in p[:m]]
            fs = fs + [t for i in range(m - 1) for t in ((len(p) + i, i, i + 1), (len(p) + i, i + 1, len(p) + i + 1))]
            p = p + e
        t, b = leaf(p, fs)
        for nm, q in (("Wing1", lambda g: g), ("Wing2", lambda g: g.mirror())):
            f.add(f"{nm}_{k}", q(t), paper_), f.add(f"{nm}_{k}_red", q(b), red)
    t, b = leaf([m2[0] + V(0.16, -0.05, 0.10), tp[0] + V(0, 0, 0.012), tp[1] + V(0, 0, 0.012), V(1.30, -0.24, 0.47)], [(0, 1, 3), (1, 2, 3)])
    for nm, q in (("Wing1", lambda g: g), ("Wing2", lambda g: g.mirror())):  # the tip of the wing turned over
        f.add(f"{nm}_2_red", join(q(t), q(b)), red)
    # cherry blossom printed on the paper
    a = np.arange(20) / 20 * TAU
    flower = np.stack([np.cos(a), np.sin(a)], 1) * (0.62 + 0.38 * np.abs(np.cos(a * 2.5)) ** 0.7 - 0.10 * (np.abs(np.cos(a * 2.5)) > 0.99))[:, None]
    for k, pts in ((0, [(0.40, 0.30, 0.105), (0.42, -0.14, 0.070)]), (1, [(0.88, 0.17, 0.085), (0.80, -0.30, 0.095)])):
        g = leaf(*A[k])[0]
        for x, y, r in pts:
            h = hit(g, (x, y, 3), (0, 0, -1))
            q = stamp(g, h[0], h[1], flower * r, 0.008, up=(0, 1, 0), hole=0.30)
            f.add(f"Wing1_{k}_red", q, red), f.add(f"Wing2_{k}_red", q.mirror(), red)
    # the body: a folded kite, ridge on top and keel below
    top = [V(0, 0.86, 0.10), V(0.20, 0.55, 0.04), V(0.22, 0.05, 0.05), V(0.13, -0.55, 0.03), V(0, -0.86, 0.10), V(0, 0.34, 0.31), V(0, -0.30, 0.25)]
    low = [V(0, 0.30, -0.24), V(0, -0.34, -0.17)]
    v = np.array(top + low)
    tf = [(0, 1, 5), (1, 2, 5), (2, 6, 5), (2, 3, 6), (3, 4, 6)]
    bf = [(0, 1, 7), (1, 2, 7), (2, 8, 7), (2, 3, 8), (3, 4, 8)]
    f.add("Head", both(flat(v, tf, centre=V(0, 0, 0.05))), paper_), f.add("Head_red", both(flat(v, bf, centre=V(0, 0, 0.05))), red)

    def spike(pts, rows, tag="", col=paper_, k0=0):
        """a thin folded arm: at each point a rhombus (half width, half height)"""
        P = [np.array(p, float) for p in pts]
        d = [unit(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]) for i in range(len(P))]
        R_ = []
        for p, e, (w, h) in zip(P, d, rows):
            u = np.cross(V(1, 0, 0), e)
            u = u if u[2] > 0 or abs(u[2]) < 0.2 else -u
            R_.append([p + V(w, 0, 0), p + u * h, p - V(w, 0, 0), p - u * h])
        v = np.array(R_).reshape(-1, 3)
        fs = grid_faces(len(P), 4, True)
        c = np.array([P[i // 8] * 0.5 + P[i // 8 + 1] * 0.5 for i in range(len(fs))])
        q = v[fs]
        return flat(v, fs, out=q.mean(1) - c)
    # the crane's neck rises out of the ray, the head is one fold further
    f.add("Head", spike([(0, 0.62, 0.12), (0, 0.98, 0.38), (0, 1.22, 0.78)], [(0.115, 0.15), (0.095, 0.105), (0.070, 0.085)]), paper_)
    hd = spike([(0, 1.13, 0.79), (0, 1.26, 0.80), (0, 1.40, 0.72), (0, 1.76, 0.50)], [(0.03, 0.03), (0.115, 0.115), (0.090, 0.085), (0.004, 0.004)])
    f.add("Head", hd, paper_)
    cr, _ = cut_geo(hd, lambda x, y, z: np.minimum(z - (0.825 - 0.60 * (y - 1.24)), 1.42 - y))
    f.add("Head_red", Geo(cr.v + cr.n * 0.010, cr.n, cr.f), red)
    bk, _ = cut_geo(hd, lambda x, y, z: y - 1.50)
    f.add("Head_ink", Geo(bk.v + bk.n * 0.006, bk.n, bk.f), ink)
    gaze(f, (0.078, 1.315, 0.765), (0.93, 0.25, 0.10), 0.062, (255, 190, 70), (1.0, 1.0), 34, bulge=0.6)
    # a ray's tail, folded to a long point and kinked twice
    P = [(0, -0.62, 0.10), (0, -1.02, 0.18), (0, -1.38, 0.40), (0, -1.96, 0.52)]
    f.add("Tail1_0", spike(P[:3], [(0.12, 0.10), (0.085, 0.075), (0.060, 0.055)]), paper_)
    f.add("Tail1_1", spike([(0, -1.30, 0.352), P[2], P[3]], [(0.050, 0.045), (0.060, 0.055), (0.004, 0.004)]), red)


# =============================================================================== the octopuses
@fish("Blue-Ringed Octopus", "Rare", view="front", cam=-30, tilt=16)
def bluering(f):
    sand, pale, brown, blue = (236, 196, 88), (255, 240, 184), (126, 78, 34), neon((40, 120, 255), 0.62)
    b = Body([(0, 0.12, -0.22), (0, 0.15, 0.10), (0, 0.10, 0.36), (0, -0.16, 0.70), (0, -0.56, 0.96), (0, -0.92, 1.06)],
             [(0, 0.36, 0.30, 0.32), (0.16, 0.38, 0.32, 0.34), (0.32, 0.35, 0.27, 0.32), (0.52, 0.47, 0.36, 0.40), (0.72, 0.47, 0.36, 0.40), (0.86, 0.33, 0.25, 0.28), (0.95, 0.17, 0.14, 0.15), (1, 0.03, 0.03, 0.03)])
    g = hull(b, 12, 14)
    dirs = [22.5 + 45 * i for i in range(8)]
    f.add("Head", collar(0.33, 0.0, 0.50, -0.25, dirs, 0.16, 24, 3, (0, 0.13)), sand)
    for s in (1, -1):  # the eyes stand on two hills
        f.add("Head", ell((0.27 * s, 0.31, 0.37), (0.165, 0.15, 0.17), 9, 6), sand)
    gaze(f, (0.315, 0.375, 0.40), (0.62, 0.76, 0.16), 0.135, (255, 208, 90), (1.0, 0.46, 1), 36, lid=0.26, lid_rgb=sand, tilt=-6, seg=14)
    f.add("Head", tube(curve([(0.26, 0.28, 0.10), (0.42, 0.42, 0.06), (0.50, 0.55, 0.08)], 5), [0.10, 0.085, 0.080, 0.075, 0.072], 8), sand)
    spots = ((0.50, 92, 0.098), (0.62, 52, 0.092), (0.62, 130, 0.092), (0.76, 92, 0.085), (0.48, 14, 0.082), (0.48, 168, 0.082), (0.74, 6, 0.082), (0.74, 176, 0.082), (0.57, 232, 0.088), (0.57, 308, 0.088), (0.76, 270, 0.080), (0.36, 270, 0.075))
    inlay(f, "Head", g, sand, [("_dark", brown, "", most(*[pool(b.pt(t, d), b.nrm(t, d), q * 1.34, q * 1.24, k=2.2) for t, d, q in spots]))])
    for t, d, q in spots:
        f.add("Head_ring", stamp(g, b.pt(t, d), b.nrm(t, d), blob(q, 8), 0.011, hole=0.52), blue, "n")
    prof = [(0, 0.165), (0.3, 0.135), (0.65, 0.080), (1, 0.014)]
    base = [(0.20, -0.12), (0.52, -0.36), (0.92, -0.56), (1.28, -0.56), (1.52, -0.36), (1.52, -0.12), (1.36, -0.02)]
    sway = [0.10, -0.16, 0.18, -0.08, 0.14, -0.18, 0.10, -0.14]
    reach = [1.0, 1.06, 0.90, 0.92, 1.05, 0.98, 0.94, 1.02]
    shapes = [(d, [(x * reach[i], z + 0.03 * (i % 3), sway[i] * x ** 1.6) for x, z in base]) for i, d in enumerate(dirs)]
    arms = arms8(f, [(d, [(x, z, y) for x, z, y in p]) for d, p in shapes], prof, (sand, sand), pale, cuts=(0, 5, 13), seg=6, suck=(0.42, 0.88, 0.68, 3.5), rows=1)
    for i, a in enumerate(arms):
        for t, q in ((0.24, 0.060), (0.36, 0.055), (0.50, 0.046), (0.63, 0.036)):
            p, n = a.at(t, 90, 1.0)
            sk = a.skin(0, 13, 6)
            f.add(f"Arm{i // 2 + 1}_{0 if t < 0.385 else 1}_ring", stamp(sk, p, n, blob(q, 6), 0.013, hole=0.46, depth=0.2), blue, "n")


@fish("Dumbo Octopus", "Epic", view="front", cam=-26, tilt=10)
def dumbo(f):
    pink, blush, rose, deep = (255, 158, 188), (255, 222, 234), (226, 106, 146), (176, 64, 102)
    b = Body([(0, 0.02, -0.18), (0, 0.03, 0.20), (0, 0.0, 0.62), (0, -0.08, 1.02), (0, -0.16, 1.24)],
             [(0, 0.50, 0.48, 0.48), (0.18, 0.56, 0.53, 0.53), (0.42, 0.58, 0.54, 0.54), (0.68, 0.50, 0.46, 0.48), (0.86, 0.34, 0.32, 0.33), (0.96, 0.16, 0.15, 0.15), (1, 0.03, 0.03, 0.03)])
    g = hull(b, 14, 22)
    f.add("Head", g, pink)
    # the umbrella: eight arms joined by a web nearly down to their tips, one sail of four per limb
    dirs = [22.5 + 45 * i for i in range(8)]

    def web(th, v):
        """th in degrees, v = 0 at the head .. 1 at the arm tips"""
        k = max(math.cos(rad((th - d + 180) % 360 - 180) * 4) if abs((th - d + 180) % 360 - 180) < 22.5 else -1 for d in dirs)  # 1 on an arm, 0 between
        k = max(0.0, k)
        q = v * (0.74 + 0.26 * k ** 1.2)
        r = np.interp(q, [0, 0.25, 0.55, 0.8, 1], [0.45, 0.66, 0.94, 1.16, 1.36]) + 0.045 * k ** 2 * min(1, v * 4)
        z = np.interp(q, [0, 0.25, 0.55, 0.8, 1], [-0.02, -0.22, -0.56, -0.80, -0.92]) + 0.05 * k ** 2
        return V(math.cos(rad(th)) * r, math.sin(rad(th)) * r + 0.02, z)
    for q in range(4):
        th = np.linspace(-3, 93, 17) + 90 * q
        for k, (v0, v1, n) in enumerate(((0.0, 0.52, 4), (0.44, 1.0, 5))):
            P = np.array([[web(t, v) * (1 if k == 0 or v > v0 else 0.985) for v in np.linspace(v0, v1, n)] for t in th])
            tk = np.full(P.shape[:2], 0.022)
            if k:
                tk[:, -1] = 0.004
            a, c = sheet_(P, tk)
            if (a.n[:, 2]).sum() < 0:
                a, c = c, a
            f.add(f"Arm{q + 1}_{k}", a, pink if k == 0 else blush), f.add(f"Arm{q + 1}_{k}_in", c, rose)
        for d in dirs[2 * q:2 * q + 2]:  # free tips, curling up; fine feelers under each arm
            to, sd = plan(d)
            e = web(d, 0.90)
            u = V(math.cos(rad(d)), math.sin(rad(d)), 0)
            f.add(f"Arm{q + 1}_1", tube(curve([e - V(0, 0, 0.02), e + u * 0.16 - V(0, 0, 0.09), e + u * 0.33 - V(0, 0, 0.02), e + u * 0.36 + V(0, 0, 0.13), e + u * 0.27 + V(0, 0, 0.17)], 8), np.linspace(0.066, 0.016, 8), 6), blush)
            for v in (0.62, 0.76, 0.90):
                p = web(d, v)
                f.add(f"Arm{q + 1}_1_in", nub(p - V(0, 0, 0.03) - u * 0.01, u * -0.45 + V(0, 0, -1), 0.040, 6), rose)
    f.add("Head", collar(0.44, 0.10, 0.62, -0.17, dirs, 0.03, 32, 3, (0, 0.02)), pink)
    # the ears it flies with
    n, m = 10, 9
    u, w = 1 - (1 - np.linspace(0, 1, n)) ** 1.35, np.linspace(-1, 1, m)
    c = curve([(0.40, -0.08, 0.74), (0.72, -0.10, 0.92), (1.06, -0.14, 1.10), (1.34, -0.16, 1.16)], 101)[np.round(u * 100).astype(int)]
    wd = np.interp(u, [0, 0.2, 0.45, 0.65, 0.80, 0.90, 0.96, 1], [0.17, 0.24, 0.335, 0.36, 0.325, 0.245, 0.16, 0.03])
    P = np.array([[c[i] + V(-0.42, 0.0, 0.90) * wd[i] * x + V(0, 0.13, 0) * (x * x) * wd[i] / 0.33 * u[i] + V(0, 0.022, 0) * math.sin(x * 9) * u[i] for x in w] for i in range(n)])
    a, d_ = sheet_(P, 0.062 * np.interp(u, [0, 0.3, 1], [1, 0.6, 0.05])[:, None] * np.sqrt(np.maximum(1 - w ** 6, 0))[None])
    if a.n[:, 1].sum() < 0:
        a, d_ = d_, a
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_ear_{tg}", a if s > 0 else a.mirror(), blush), f.add(f"Fin_ear_{tg}", d_ if s > 0 else d_.mirror(), pink)
    # large dark eyes, wide apart, the way they are
    e = b.pt(0.34, 42, 0.95)
    gaze(f, e, b.nrm(0.34, 42), 0.185, (96, 52, 120), (1.0, 1.0), 40, lid=0.10, lid_rgb=pink, look=(-0.06, 0.02), ring=0.12, shine=1.25)
    # freckles, a small funnel
    r = random.Random(6)
    sp = [stamp(g, b.pt(t, d), b.nrm(t, d), blob(q, 7, 0.12, r), 0.008) for t, d, q in ((0.64, 74, 0.052), (0.73, 100, 0.044), (0.62, 118, 0.036), (0.80, 66, 0.032), (0.55, 92, 0.028), (0.52, 200, 0.050), (0.60, 230, 0.040), (0.52, 340, 0.050), (0.60, 312, 0.042), (0.70, 270, 0.055), (0.52, 262, 0.036), (0.72, 20, 0.036), (0.72, 162, 0.034))]
    f.add("Head_spot", join(*sp), rose)
    f.add("Head", tube(curve([(0, 0.46, 0.02), (0, 0.60, 0.01), (0, 0.70, 0.045)], 4), [0.11, 0.095, 0.088, 0.085], 10), pink)
    f.add("Head_spot", stamp(g, (0, 0.72, 0.05), (0, 1, 0.3), blob(0.055, 8), 0.004, depth=0.001), rose)


@fish("Inkblot Octopus", "Epic", view="front", cam=-22, tilt=9)
def inkblot(f):
    white, ink, grey = (250, 250, 252), (22, 22, 28), (92, 94, 108)
    b = Body([(0, 0.10, -0.24), (0, 0.13, 0.08), (0, 0.08, 0.42), (0, -0.06, 0.86), (0, -0.30, 1.34), (0, -0.50, 1.60)],
             [(0, 0.36, 0.33, 0.34), (0.15, 0.40, 0.36, 0.36), (0.28, 0.42, 0.34, 0.38), (0.46, 0.60, 0.44, 0.50), (0.68, 0.64, 0.46, 0.54), (0.86, 0.42, 0.32, 0.36), (0.96, 0.18, 0.15, 0.16), (1, 0.03, 0.03, 0.03)])
    g = hull(b, 12, 17)
    # a Rorschach blot, the same left and right: lobes that run into each other, with bays and islands
    # (x, z, radius, weight); the same for the back
    face = [(0.0, 1.00, 0.17, 1), (0.0, 0.76, 0.10, 1), (0.20, 1.16, 0.17, 1), (0.40, 1.20, 0.12, 1), (0.26, 0.90, 0.13, 1), (0.47, 0.80, 0.12, 1), (0.12, 1.42, 0.085, 1), (0.0, 0.56, 0.075, 1), (0.0, 1.25, 0.05, -1.4)]
    rear = [(0.0, 1.0, 0.18, 1), (0.24, 1.14, 0.17, 1), (0.42, 0.98, 0.12, 1), (0.24, 0.76, 0.13, 1), (0.0, 0.56, 0.12, 1), (0.10, 1.38, 0.09, 1)]

    def rorschach(x, y, z):
        front = y > np.interp(z, [0.0, 0.6, 1.0, 1.6], [0.12, 0.04, -0.12, -0.45])
        out = np.zeros(len(x))
        for blobs, sel in ((face, front), (rear, ~front)):
            s = np.zeros(len(x))
            for a, c, r, w in blobs:
                s += w * np.exp(-1.4 * ((np.abs(x) - a) ** 2 + (z - c) ** 2) / r ** 2 + 1.4)
                if a:
                    s += w * np.exp(-1.4 * ((np.abs(x) + a) ** 2 + (z - c) ** 2) / r ** 2 + 1.4)
            out = np.where(sel, s, out)
        return np.log(np.maximum(out, 1e-6))
    dirs = [22.5 + 45 * i for i in range(8)]
    col_ = collar(0.36, 0.04, 0.55, -0.24, dirs, 0.16, 24, 3, (0, 0.11))
    g = finer(g, rorschach, 0.55)
    inlay(f, "Head", g, white, [("_ink", ink, "", rorschach)])
    f.add("Head", col_, white)
    for s in (1, -1):
        f.add("Head", ell((0.285 * s, 0.335, 0.36), (0.17, 0.15, 0.18), 9, 5), white)
    gaze(f, (0.325, 0.405, 0.385), (0.54, 0.82, 0.14), 0.145, (176, 180, 196), (0.98, 0.48, 1), 38, lid=0.24, lid_rgb=white, tilt=4)
    f.add("Head", tube(curve([(0, 0.40, 0.06), (0, 0.56, 0.04), (0, 0.66, 0.08)], 4), [0.10, 0.088, 0.080, 0.078], 9), white)
    # white arms that have been dipped in the ink: it climbs them in runs, and drips off the ends
    prof = [(0, 0.165), (0.25, 0.140), (0.6, 0.092), (0.9, 0.050), (1, 0.014)]
    A = [[(0.24, -0.10), (0.56, -0.30), (0.88, -0.62), (0.98, -1.00), (1.16, -1.30), (1.44, -1.36), (1.62, -1.16), (1.56, -0.94)],
         [(0.24, -0.10), (0.50, -0.32), (0.72, -0.68), (0.74, -1.08), (0.88, -1.40), (1.14, -1.50), (1.34, -1.32), (1.30, -1.10)]]
    sh = []
    for i, d in enumerate(dirs):
        # left and right alike, as a blot has to be
        d2 = {0: 14, 1: 62, 2: 118, 3: 166, 4: 202, 5: 248, 6: 292, 7: 338}[i]
        o = 1 if i in (0, 1, 6, 7) else -1
        k = 0 if i in (0, 3, 4, 7) else 1
        sh.append((d2, [(x, z, 0.14 * o * x * (1 if i < 4 else -1) * (0.6 if k else -0.4)) for x, z in A[k]]))
    for i, (dg, pts) in enumerate(sh):
        to, sd = plan(dg)
        a = Arm(to(pts), prof, sd, 13)
        nm = f"Arm{i // 2 + 1}"
        up_, lo_ = arm_skin(a, 0, 5, 6)
        w = join(up_, lo_)
        run = lambda x, y, z: (-0.56 + 0.13 * np.sin(np.arctan2(y - to([(0.8, 0)])[0][1], x - to([(0.8, 0)])[0][0]) * 3 + i) - z) * 3
        done, rest = paint(w, [("", ink, "", run)], 0)
        f.add(f"{nm}_0", rest, white)
        for *_, q in done:
            f.add(f"{nm}_0_ink", q, ink)
        up_, lo_ = arm_skin(a, 4, 12, 6, True)
        f.add(f"{nm}_1", join(up_, lo_), ink)
        t = 0.44
        while t < 0.97:
            r = max(float(np.interp(t, a.t, a.r)) * 0.60, 0.02)
            for j in (0,):
                p, n = a.at(t, -90 + j, 0.99)
                f.add(f"{nm}_1_pale", nub(p, n, r), grey)
            t += r * 4.3 / a.len
        # a drop about to fall from the lowest bend
        j = int(np.argmin(a.P[:, 2]))
        p = a.P[j] - V(0, 0, a.r[j] * 0.7)
        L = 0.20 if k else 0.26
        if i % 2 == (i < 4):
            continue
        f.add(f"{nm}_1", tube(np.array([p, p - V(0, 0, L * 0.35), p - V(0, 0, L * 0.75), p - V(0, 0, L)]), [0.050, 0.022, 0.050, 0.026], 6), ink)


@fish("Balloon Octopus", "Uncommon", view="front", cam=-28, tilt=12)
def balloon(f):
    red, pink, white = (255, 52, 84), (255, 150, 170), WHITE
    b = Body([(0, 0.10, -0.28), (0, 0.12, 0.05), (0, 0.04, 0.52), (0, -0.12, 1.02), (0, -0.28, 1.36)],
             [(0, 0.20, 0.20, 0.20), (0.10, 0.36, 0.34, 0.34), (0.30, 0.60, 0.56, 0.56), (0.55, 0.74, 0.68, 0.68), (0.76, 0.63, 0.59, 0.59), (0.88, 0.42, 0.39, 0.39), (0.95, 0.24, 0.22, 0.22), (1, 0.07, 0.07, 0.07)])
    g = hull(b, 12, 18)
    # light on the rubber: a tall window and a short one, a thin gleam at the other side, one behind
    lamp = lambda t, d, rx, ry, turn=0, k=3.2: pool(b.pt(t, d), b.nrm(t, d), rx, ry, turn=turn, k=k)
    inlay(f, "Head", g, red, [("_shine", white, "n", most(lamp(0.66, 128, 0.115, 0.215, -12), lamp(0.475, 131, 0.085, 0.075, -8), lamp(0.66, 34, 0.045, 0.20, 12), lamp(0.64, 246, 0.10, 0.19, 10)))])
    for k in [k for k in f.parts if k.startswith("Head_shine")]:  # one part with the lights in its eyes
        f.parts[k.replace("Head_shine", "Eye_shine")] = f.parts.pop(k)
    # the knot, where a mantle has its tip
    knot, d = b.c(1.0), b.back(0.99)
    f.add("Head", lathe([(0.075, -0.02), (0.060, 0.03), (0.080, 0.070), (0.055, 0.105), (0.10, 0.17), (0.155, 0.235), (0.05, 0.16), (0.001, 0.15)], 9, frame(knot - d * 0.03, d), 80), red)
    # each arm is one long balloon, twisted once in the middle
    dirs = [22.5 + 45 * i for i in range(8)]
    for i, dg in enumerate(dirs):
        lo = (0, 1, 0, 1, 1, 0, 1, 0)[i]
        to, sd = plan(dg)
        P = curve(to([(0.10, -0.14), (0.46, -0.36), (0.84, -0.58), (1.12, -0.52), (1.36, -0.30), (1.47, -0.02)] if lo else [(0.10, -0.16), (0.38, -0.48), (0.70, -0.84), (1.02, -0.96), (1.34, -0.86), (1.54, -0.62)]), 41)
        nm, col = f"Arm{i + 1}", (red, pink)[i % 2]
        cap_ = np.array([0.0, 0.06, 0.18, 0.50, 0.82, 0.94, 1.0])
        rr = np.array([0.060, 0.115, 0.158, 0.174, 0.158, 0.115, 0.060])
        for k, (i0, i1, s) in enumerate(((0, 21, 1.0), (18.5, 37, 0.92))):
            x = i0 + (i1 - i0) * cap_
            r = rr * s
            if k:  # its first ring sits inside the twist
                x[1], r[0], r[1] = 21.2, 0.050, 0.095
                x[2] = 23.0
            q = np.array([[np.interp(y, np.arange(41), P[:, j]) for j in range(3)] for y in x])
            f.add(f"{nm}_{k}", tube(q, r, 7, cap=False), col)
        f.add(f"{nm}_1", tube(P[[37, 38, 40]], [0.045, 0.042, 0.020], 5), col)
    for s in (1, -1):
        f.add("Head", ell((0.30 * s, 0.50, 0.28), (0.17, 0.14, 0.17), 8, 5), red)
    gaze(f, (0.325, 0.575, 0.30), (0.42, 0.90, 0.12), 0.150, (255, 206, 70), (0.98, 0.50, 1), 38, lid=0.20, lid_rgb=red, tilt=-5, seg=12)
    f.add("Head", tube(curve([(0, 0.40, 0.02), (0, 0.55, -0.02), (0, 0.66, 0.01)], 4), [0.10, 0.09, 0.08, 0.075], 7), red)
    # a curl of ribbon from the knot
    t = np.linspace(0, 1, 20)
    c = knot + d * 0.09
    q = np.stack([c[0] + 0.13 * np.sin(t * 17) * (0.3 + t), c[1] - 0.02 - 0.42 * t - 0.12 * np.cos(t * 17) * t, c[2] + 0.02 + 0.10 * np.sin(t * 3.1) - 0.95 * t ** 1.6], 1)
    G = np.stack([q - V(0.0, 0.0, 0.036), q + V(0.0, 0.0, 0.036)], 1)
    A, B = sheet_(G, 0.004)
    f.add("Eye_shine", join(A, B), white, "n")


# =============================================================================== the squids
def squid_arms(f, c, r0, L, prof, cols, under, cuts=(0, 6, 13), seg=7, flare=1.0, back=1, suck=None, lens=None, drop=0.0, first=1):
    """eight arms in a ring round the mouth, two to a limb; back = +1 ahead of the head, -1 behind it"""
    c = np.asarray(c, float)
    out = []
    for i in range(8):
        w = rad(22.5 + 45 * i)
        o = V(math.cos(w), 0, math.sin(w))
        s = np.cross(V(0, back, 0), o)
        q = L * (lens[i] if lens else 1)
        pts = [c + o * r_ * r0 / 0.16 * (1 if j == 0 else flare) + V(0, y * q * back, -drop * y * y) for j, (r_, y) in enumerate(((0.16, 0.0), (0.25, 0.28), (0.30, 0.58), (0.44, 0.86), (0.60, 0.98), (0.66, 0.86)))]
        a = Arm(pts, prof, s, cuts[-1] + 1)
        out.append(a)
        nm = f"Arm{i // 2 + first}"
        for k in range(len(cuts) - 1):
            u_, l_ = arm_skin(a, cuts[k] - 1 if k else 0, cuts[k + 1], seg, k > 0, 66, -90 if back > 0 else 90)
            if under is None or k == 0:
                f.add(f"{nm}_{k}", join(u_, l_), cols[k])
            else:
                f.add(f"{nm}_{k}", u_, cols[k]), f.add(f"{nm}_{k}_pale", l_, under)
    return out


def tentacle2(f, nm, pts, r, club, col, rgb2=None, n=12, seg=5, k=0):
    """one of the two long tentacles, with its leaf-shaped club"""
    P = curve(pts, n)
    t = np.linspace(0, 1, n)
    rr = np.interp(t, [0, 0.74, 0.80, 0.90, 1], [r, r * 0.62, club * 0.7, club, 0.012])
    if rgb2:
        i = int(0.74 * (n - 1))
        f.add(f"{nm}_{k}", tube(P[:i + 1], rr[:i + 1], seg), col), f.add(f"{nm}_{k}_club", tube(P[i:], rr[i:], seg + 1), rgb2)
    else:
        f.add(f"{nm}_{k}", tube(P, rr, seg), col)


@fish("Eyeball Squid", "Uncommon", cam=-38, tilt=12)
def eyeball(f):
    pink, white, wine, light = (255, 122, 152), (255, 252, 250), (132, 34, 62), (255, 92, 116)
    RR = 0.80
    # the mantle of this squid is one great eyeball, and it swims eye first (squid do go backwards)
    ball = ell((0, 0, 0), RR, 18, 12, R("x", -90))
    f.add("Head", ball, white)
    look = unit(V(0.0, 1, 0.02))
    E = frame((0, 0, 0), look) @ S(RR)
    a = np.linspace(0, TAU, 28, endpoint=False)
    ring_ = lambda b0, b1, r, n, wob=0.0: (lambda p: Geo(p * r, p, grid_faces(n + 1, 28, True)).xf(E))(np.array([[(math.sin(b * (1 + wob * (j % 2))) * math.cos(x), math.sin(b * (1 + wob * (j % 2))) * math.sin(x), math.cos(b * (1 + wob * (j % 2)))) for j, x in enumerate(a)] for b in np.radians(np.linspace(b0, b1, n + 1))]).reshape(-1, 3))
    f.add("Pupil", join(ring_(0.01, 18.5, 1.052, 2), ring_(36, 40, 1.018, 1)), INK)
    f.add("Eye", ring_(16, 37.5, 1.030, 2), wine)
    # the spokes of the iris
    P = []
    for i in range(14):
        x = TAU * (i + 0.5) / 14
        for k, (b0, b1, w) in enumerate(((18, 33.5, 0.085),)):
            v = [(math.sin(rad(b)) * math.cos(x + d), math.sin(rad(b)) * math.sin(x + d), math.cos(rad(b))) for b, d in ((b0, -w), (b0, w), ((b0 + b1) / 2, w * 0.9), (b1, 0), ((b0 + b1) / 2, -w * 0.9))]
            v = np.array(v)
            P.append(Geo(v * 1.046, v, [(0, 1, 2), (0, 2, 4), (4, 2, 3)]))
    f.add("Eye_ray", join(*P).xf(E), light)
    f.add("Eye_shine", join(dome((0.21, 0.24, 1), 1.066, 7.5, 12, 1), dome((-0.17, -0.18, 1), 1.062, 3.6, 8, 1)).xf(E), WHITE, "n")
    # veins creep in from behind
    r = random.Random(9)
    cast = lambda p: (unit(p) * RR, unit(p))
    for i in range(9):
        x = TAU * (i + r.uniform(-0.2, 0.2)) / 9
        d = lambda b, dx: V(math.sin(rad(b)) * math.cos(x + dx), math.cos(rad(b)), math.sin(rad(b)) * math.sin(x + dx))
        j = r.uniform(-0.12, 0.12)
        line_ = [d(112, 0), d(90, j), d(74, -j), d(58 + r.uniform(-4, 6), j * 1.6)]
        for _, g in trace(cast, line_, 0.020, 0.007, 0.16, (1.2, 0.25)) + trace(cast, [line_[1], d(76, j + 0.16), d(66, j + 0.20)], 0.013, 0.007, 0.16, (1, 0.3)):
            f.add("Eye_ray", g, light)
    # the mantle's own skin: a hood drawn over it like an eyelid, with a full soft hem
    lid_ = ell((0, 0, 0), RR * 1.075, 18, 10, R("x", -90))
    n1 = unit(V(0, -0.86, 0.60))
    on, _ = trim_(lid_, lambda x, y, z: x * n1[0] + y * n1[1] + z * n1[2] - RR * 0.16)
    f.add("Head_lid", on, pink)
    q = math.sqrt((RR * 1.06) ** 2 - (RR * 0.16) ** 2)
    f.add("Head_lid", torus(q, 0.062, frame(n1 * RR * 0.16, n1), 20, 5), pink)
    # neck, arms streaming out behind it, two long tentacles
    f.add("Head_lid", tube(np.array([(0, -0.62, 0.0), (0, -0.86, -0.01), (0, -1.06, -0.02), (0, -1.16, -0.02)]), [0.46, 0.33, 0.27, 0.24], 14), pink)
    squid_arms(f, (0, -1.06, -0.02), 0.17, 1.10, [(0, 0.115), (0.5, 0.085), (0.85, 0.045), (1, 0.014)], (pink, pink), None, cuts=(0, 5, 11), seg=6, back=-1, flare=1.05, lens=(1, 0.88, 0.94, 1.04, 0.92, 1.0, 0.86, 0.96))
    for s in (1, -1):
        tentacle2(f, "Arm5" if s > 0 else "Arm6", [(0.08 * s, -1.05, -0.02), (0.18 * s, -1.60, -0.10 * s), (0.42 * s, -2.02, 0.02), (0.50 * s, -2.30, 0.24 * s + 0.10)], 0.055, 0.105, pink, wine, 13, 6)
    # the arrow fins of a squid
    n, m = 6, 7
    u, w = np.linspace(0, 1, n), np.linspace(-1, 1, m)
    c = curve([(0.66, -0.36, 0.20), (0.98, -0.50, 0.42), (1.28, -0.68, 0.52)], n)
    wd = np.interp(u, [0, 0.35, 0.7, 1], [0.30, 0.36, 0.24, 0.03])
    P = np.array([[c[i] + V(-0.10, 0.92, 0.05) * wd[i] * x + V(-0.1, 0, 0.6) * 0.06 * math.sin(x * 5) * u[i] for x in w] for i in range(n)])
    g = join(*sheet_(P, 0.045 * np.interp(u, [0, 1], [1, 0.1])[:, None] * np.sqrt(np.maximum(1 - w ** 4, 0))[None]))
    f.add("Fin_side_R", g, pink), f.add("Fin_side_L", g.mirror(), pink)


@fish("Pixel Squid", "Rare", cam=-58, tilt=20)
def pixel(f):
    skin, skin2, green, mag = (40, 42, 50), (66, 70, 84), neon((64, 255, 128), 0.55), neon((255, 64, 255), 0.62)
    b = Body([(0, 0.30, 0.0), (0, -0.20, 0.03), (0, -0.90, 0.05), (0, -1.55, 0.02), (0, -1.86, 0.0)],
             [(0, 0.36, 0.33, 0.33), (0.08, 0.44, 0.40, 0.39), (0.30, 0.52, 0.46, 0.44), (0.58, 0.46, 0.41, 0.39), (0.82, 0.27, 0.24, 0.23), (0.95, 0.10, 0.09, 0.09), (1, 0.025, 0.025, 0.025)])
    g = hull(b, 12, 16)
    top, low = trim_(g, lambda x, y, z: z + 0.14 + 0.02 * np.sin(y * 9))
    f.add("Head_mantle", top, skin), f.add("Head_under", low, skin2)
    st = [(0.14, 0.0, 0.29, 0.28, 0.32), (0.36, 0.0, 0.30, 0.28, 0.35), (0.62, 0.0, 0.29, 0.27, 0.36), (0.86, -0.01, 0.23, 0.22, 0.28), (1.02, -0.02, 0.17, 0.17, 0.20)]
    f.add("Head", loft(st, 7, 14), skin)
    # the skin is a living screen: neat rows of glowing cells, and a picture running across it
    L, rows = b.length, 19
    ts = np.linspace(0.045, 0.875, rows)
    heart = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    N = 24

    def cell(t, d, k=0.70):
        h, w = (ts[1] - ts[0]) / 2 * k, 180.0 / N * k
        c = [b.pt(t + a * h, d + e * w) for a, e in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
        n = b.nrm(t, d)
        return Geo([p + n * 0.012 for p in c], [n] * 4, [(0, 1, 2), (0, 2, 3)])
    for j, t in enumerate(ts):
        for i in range(N):
            d = 90 + (i - N / 2 + 0.5) * 360 / N  # degrees round, 90 = the back
            if d < -10 or d > 190:
                continue
            up_ = abs(d - 90)  # 0 = along the back, 97 = the lowest row
            row = int((97.5 - up_) / 15)  # 0 = low on the flank .. 6 = the back
            y_ = 6 - row  # line of the picture: 0 = top
            x_ = j - 3
            hit_ = 1 <= y_ <= 6 and 0 <= x_ < 7 and heart[y_ - 1][x_] == "1"
            near = 0 <= y_ <= 7 and -1 <= x_ <= 7 and any(0 <= x_ + a < 7 and 0 <= y_ - 1 + c < 6 and heart[y_ - 1 + c][x_ + a] == "1" for a in (-1, 0, 1) for c in (-1, 0, 1))
            if hit_:
                f.add("Head_pixb", cell(t, d, 0.80), mag, "n")
            elif near:
                continue
            else:  # a wave of bright and small cells round the picture
                k = 0.36 + 0.40 * (0.5 + 0.5 * math.sin(j * 0.75 + row * 0.9))
                f.add("Head_pix", cell(t, d, k), green, "n")
    hd = loft(st, 9, 16)
    for y in (0.30, 0.42, 0.54, 0.66, 0.78):
        for x in (-0.16, -0.055, 0.055, 0.16):
            q = hit(hd, (x * (1.25 - 0.5 * y), y, 2), (0, 0, -1))
            f.add("Head_pix", stamp(hd, q[0], q[1], np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * (0.036 if (x + y * 3) % 0.2 > 0.1 else 0.022), 0.010, up=(0, 1, 0)), green, "n")
    gaze(f, (0.315, 0.58, 0.03), (0.96, 0.18, 0.12), 0.215, neon((90, 255, 150), 0.7), (1.0, 1.0), 31, lid=0.12, lid_rgb=skin, glow=True, bulge=0.6, ring=0.12)
    # one long fin round the whole mantle, like a bigfin reef squid; its hem is lit
    n, m = 14, 6
    u, v = np.linspace(0, 1, n), np.array([0, 0.3, 0.55, 0.76, 0.90, 1.0])
    P, tk = [], []
    for x in u:
        t = 0.03 + 0.95 * x
        w = 0.44 * math.sin(math.pi * x ** 1.25) ** 0.62 if 0 < x < 1 else 0.0
        p0 = b.pt(t, 4, 0.92)
        P.append([p0 + V(w * q + 0.03 * (x in (0, 1)) * 0, -0.10 * w * q, 0.085 * math.sin(x * 15.5) * q ** 1.4 * min(1, w * 4) + 0.05 * q * w) for q in v])
        tk.append([0.030 * (1 - q ** 2) * min(1, w * 5) + 0.0025 for q in v])
    a, c = sheet_(P, tk)
    col = np.tile(np.repeat(np.arange(m - 1), 2), n - 1)
    for s, tg in ((1, "R"), (-1, "L")):
        for h, sel, rgb, mt in (("", col < m - 2, skin2, ""), ("_hem", col >= m - 2, green, "n")):
            q = join(*[Geo(z.v, z.n, z.f[sel]) for z in (a, c)])
            f.add(f"Fin_side_{tg}{h}", q if s > 0 else q.mirror(), rgb, mt)
    arms = squid_arms(f, (0, 0.92, -0.02), 0.13, 0.92, [(0, 0.098), (0.5, 0.072), (0.85, 0.040), (1, 0.012)], (skin, skin2), None, cuts=(0, 4, 10), seg=6, lens=(1, 1.12, 1.12, 1, 0.92, 0.84, 0.84, 0.92))
    for s in (1, -1):
        tentacle2(f, "Arm5" if s > 0 else "Arm6", [(0.07 * s, 0.92, -0.06), (0.16 * s, 1.40, -0.20), (0.24 * s, 1.80, -0.16), (0.30 * s, 2.16, 0.04)], 0.045, 0.080, skin2)
    for i, a in enumerate(arms):
        for t in (0.46, 0.57, 0.68, 0.79):
            p, n_ = a.at(t, 90, 1.0)
            q = float(np.interp(t, a.t, a.r)) * 0.52
            f.add(f"Arm{i // 2 + 1}_1_pix", stamp(a.skin(0, 10, 6), p, n_, np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * q, 0.010, up=a.d[int(t * 10)], depth=0.12), green, "n")


@fish("Pulsar Squid", "Rare", cam=-56, tilt=14)
def pulsar(f):
    dark, mid, pale, cyan, white = (70, 40, 150), (104, 66, 196), (176, 150, 255), neon((96, 240, 255), 0.72), WHITE
    # a glass squid: the mantle is a clear balloon, and a neutron star burns in it
    b = Body([(0, 0.34, 0.0), (0, -0.10, 0.04), (0, -0.70, 0.06), (0, -1.30, 0.04), (0, -1.66, 0.0)],
             [(0, 0.28, 0.27, 0.27), (0.10, 0.42, 0.40, 0.40), (0.30, 0.60, 0.57, 0.57), (0.52, 0.62, 0.59, 0.58), (0.76, 0.44, 0.42, 0.41), (0.93, 0.18, 0.17, 0.17), (1, 0.06, 0.06, 0.06)])
    f.add("Head_glass", hull(b, 11, 14), (150, 120, 255), "t58")
    C = b.c(0.43)
    f.add("Head_star", ell(C, 0.165, 11, 7), white, "n")
    f.add("Head_halo", ell(C, 0.285, 10, 7), cyan, "t60")
    # the two beams a pulsar sweeps round the sky: through the glass and out at both ends
    ax = unit(V(0.0, -0.94, 0.42))
    for s in (1, -1):
        q = C + ax * s * 0.08
        e = C + ax * s * (1.42 if s > 0 else 1.12)
        g = tube(q + (e - q) * np.array([0, 0.30, 0.62, 0.86, 1.0])[:, None], [0.050, 0.105, 0.120, 0.075, 0.010], 9, cap=False)
        f.add("Head_beam", g, cyan, "t45")
        f.add("Head_star", tube(np.array([q, q + (e - q) * 0.45, q + (e - q) * 0.90]), [0.040, 0.032, 0.005], 4), white, "n")
    # pulses: rings of light that run along the mantle, closer and closer together
    for t, w in ((0.115, 0.026), (0.225, 0.030), (0.365, 0.030), (0.545, 0.030), (0.70, 0.026), (0.825, 0.021), (0.915, 0.016)):
        a = np.linspace(0, 360, 18)
        for k in (1, -1):  # a flat ring of light, seen from inside as well
            G = np.array([[b.pt(t + e * w * 0.42, x, 1.012 if k > 0 else 1.004) for e in (-1, 1)] for x in a])
            N = np.array([[b.nrm(t, x) * k] * 2 for x in a])
            f.add("Head_pulse", Geo(G.reshape(-1, 3), N.reshape(-1, 3), grid_faces(18, 2, False)), cyan, "n")
    # what else shows through: the long silvery gland, always upright
    f.add("Head_gland", tube(curve([(0, 0.30, -0.02), (0, 0.02, -0.12), (0, -0.30, -0.20), (0, -0.60, -0.22)], 7), [0.05, 0.085, 0.10, 0.10, 0.085, 0.05, 0.015], 5), pale)
    st = [(0.20, 0.0, 0.24, 0.24, 0.25), (0.38, 0.0, 0.27, 0.26, 0.29), (0.58, 0.0, 0.26, 0.25, 0.30), (0.78, -0.01, 0.20, 0.20, 0.23), (0.92, -0.02, 0.15, 0.15, 0.17)]
    f.add("Head", loft(st, 7, 14), dark)
    f.add("Head", tube(np.array([b.pt(0.03, x, 1.02) for x in np.linspace(0, 360, 15)]), 0.045, 4, cap=False), dark)
    # eyes that bulge on short stalks
    f.add("Head", both(tube(np.array([(0.18, 0.54, 0.0), (0.33, 0.56, 0.02), (0.42, 0.57, 0.03)]), [0.17, 0.175, 0.17], 10)), dark)
    gaze(f, (0.44, 0.575, 0.03), (0.97, 0.18, 0.14), 0.205, neon((110, 235, 255), 0.75), (1.0, 1.0), 32, lid=0.10, lid_rgb=dark, glow=True, bulge=0.72, ring=0.11, seg=14)
    # two small round fins like paddles at the very end
    n, m = 6, 7
    u, w = np.linspace(0, 1, n), np.linspace(-1, 1, m)
    c = curve([(0.05, -1.52, 0.02), (0.26, -1.66, 0.06), (0.52, -1.78, 0.12)], n)
    wd = np.interp(u, [0, 0.4, 0.75, 1], [0.12, 0.25, 0.22, 0.03])
    P = np.array([[c[i] + V(0.30, 0.90, 0.0) * wd[i] * x + V(0, 0, 0.03) * math.cos(x * 3) * u[i] for x in w] for i in range(n)])
    g = join(*sheet_(P, 0.034 * np.interp(u, [0, 1], [1, 0.1])[:, None] * np.sqrt(np.maximum(1 - w ** 4, 0))[None]))
    f.add("Fin_rear_R", g, mid), f.add("Fin_rear_L", g.mirror(), mid)
    squid_arms(f, (0, 0.84, -0.02), 0.115, 0.70, [(0, 0.080), (0.5, 0.060), (0.85, 0.034), (1, 0.012)], (dark, mid), None, cuts=(0, 4, 10), seg=6, flare=1.2, lens=(1, 1.2, 1.2, 1, 0.9, 0.8, 0.8, 0.9))
    for s in (1, -1):
        tentacle2(f, "Arm5" if s > 0 else "Arm6", [(0.06 * s, 0.84, -0.05), (0.15 * s, 1.30, -0.22), (0.30 * s, 1.70, -0.36 + 0.10 * s), (0.34 * s, 2.02, -0.24 + 0.16 * s)], 0.040, 0.085, mid)


# =============================================================================== the other two
@fish("Axolotl Royale", "Legendary", cam=-46, tilt=15)
def royale(f):
    pink, pale, plum, gold, white = (255, 178, 202), (255, 226, 234), (214, 40, 100), (255, 196, 48), (255, 252, 248)
    velvet, ruby, mint = (150, 22, 78), (255, 40, 90), (60, 214, 190)
    b = Body([(0, 0.42, 0.06), (0, 0.02, 0.02), (0, -0.50, 0.0), (0, -1.05, 0.03), (0, -1.62, 0.14), (0, -1.98, 0.28)],
             [(0, 0.32, 0.30, 0.30), (0.14, 0.38, 0.34, 0.35), (0.34, 0.37, 0.33, 0.34), (0.52, 0.24, 0.25, 0.24), (0.70, 0.13, 0.18, 0.17), (0.88, 0.065, 0.10, 0.09), (1, 0.02, 0.03, 0.03)])
    cuts = [0, 0.20, 0.38, 0.55, 0.75, 1.0]
    body(f, b, cuts, pink, pale, rings=3, nb=9, nl=4, low=212)
    M = T(0, 0.66, 0.16) @ R("x", 5)
    st = [(-0.40, -0.02, 0.26, 0.26, 0.28), (-0.18, 0.0, 0.36, 0.31, 0.46), (0.06, 0.02, 0.385, 0.32, 0.60), (0.30, 0.01, 0.33, 0.28, 0.585), (0.48, -0.02, 0.235, 0.215, 0.46), (0.60, -0.035, 0.12, 0.12, 0.27), (0.645, -0.04, 0.04, 0.045, 0.12)]
    hd = loft(st, 10, 18, 0.96)
    f.add("Head_belly", tube(np.array([(0, 0.26, 0.03), (0, 0.44, 0.05), (0, 0.64, 0.10)]), [0.315, 0.30, 0.20], 12, cap=False), pale)
    top, low = trim_(hd, lambda x, y, z: z + 0.075 - 0.05 * np.maximum(0, np.abs(x) - 0.25))
    f.add("Head", top.xf(M), pink), f.add("Head_belly", low.xf(M), pale)
    # the long mouth line of an axolotl, turned up at the corners because that is how they are built
    if True:
        P = []
        for a in np.linspace(-0.88, 0.88, 17):
            x = a * 0.545
            y = 0.645 - 0.47 * abs(a) ** 2.3
            z = -0.085 + 0.030 * abs(a) ** 2 + 0.055 * max(0, abs(a) - 0.75) * 4 * 0.5
            q = hit(hd, (x * 2.2, y + 0.9 * (1 - abs(a) ** 2) + 0.05, z), unit(V(-x * 2.2 + x * 0.35, -0.9 * (1 - abs(a) ** 2) - 0.10, 0)))
            P.append(q[0] if q else (x, y, z))
        f.add("Mouth", tube(np.array(P), 0.017 * np.interp(np.abs(np.linspace(-1, 1, 17)), [0, 0.85, 1], [1, 1, 0.3]), 4).xf(M), (176, 62, 104))
    for x in (0.075, -0.075):
        q = hit(hd, (x, 2, 0.045), (0, -1, 0))
        f.add("Mouth", stamp(hd, q[0], q[1], blob(0.022, 6), 0.006).xf(M), (176, 62, 104))
    h = hit(hd, (1.5, 1.0, 0.30), unit(V(-1.5 + 0.42, -1.0 + 0.32, -0.30 + 0.14)))
    e = (M @ np.append(h[0], 1))[:3]
    gaze(f, e - M[:3, :3] @ h[1] * 0.02, M[:3, :3] @ unit(h[1] + V(0, 0.15, 0.1)), 0.118, (255, 186, 60), (1.0, 1.0), 38, lid=0.04, lid_rgb=pink, ring=0.14, shine=1.2)
    # gills like the plumes of a royal hat: three a side, every one a fringe of fine threads with golden ends
    for i, (p0, d, ln, sag) in enumerate((((0.36, -0.10, 0.27), (0.66, -0.50, 0.84), 0.92, 0.16), ((0.47, -0.12, 0.13), (0.92, -0.60, 0.40), 0.98, 0.20), ((0.46, -0.14, -0.02), (0.92, -0.66, -0.02), 0.80, 0.22))):
        d = unit(V(*d))
        p0 = V(*p0)
        c = curve([p0 - d * 0.10, p0 + d * ln * 0.35 + V(0, 0, 0.03), p0 + d * ln * 0.72 + V(0, -0.02, -0.02), p0 + d * ln + V(0.02, -0.10, -sag * 0.9)], 9)
        f.add("Crest", both(tube(c, np.linspace(0.078, 0.020, 9), 5)).xf(M), plum)
        dd = np.gradient(c, axis=0)
        dd /= np.linalg.norm(dd, axis=1, keepdims=True)
        side = unit(np.cross(d, V(0.15, 0.95, 0.30)))
        n = 10
        for sg in (1, -1):
            for j in range(n):
                t = 0.17 + 0.83 * j / (n - 1)
                q = np.array([np.interp(t, np.linspace(0, 1, 9), c[:, k]) for k in range(3)])
                w = np.array([np.interp(t, np.linspace(0, 1, 9), dd[:, k]) for k in range(3)])
                h_ = 0.27 * math.sin(math.pi * min(1, 0.24 + 0.72 * t)) ** 0.7 * (1 - 0.15 * i)
                o = unit(side * sg * 0.95 + w * 0.72 + V(0, -0.20, 0))
                m1 = q + o * h_ * 0.60 + V(0, 0, 0.012)
                m2 = q + o * h_ + w * 0.05 - V(0, 0, 0.035)
                f.add("Crest", both(thorn(q, m1, 0.026, 0.034)).xf(M), plum)
                f.add("Crest_gold", both(thorn(m1, m2 + (m2 - m1) * 0.15, 0.036)).xf(M), gold)
    # the crown sits a little back on the broad head
    K = M @ T(0, 0.03, 0.375) @ R("x", -8)
    f.add("Crown", lathe([(0.200, -0.05), (0.235, -0.04), (0.222, 0.0), (0.222, 0.085), (0.242, 0.11), (0.206, 0.125), (0.200, 0.02)], 14, K, 50), gold)
    f.add("Crown_velvet", ell((0, 0, 0.09), (0.205, 0.205, 0.155), 10, 6).xf(K), velvet)
    for i in range(6):
        a = TAU * (i + 0.5) / 6 + rad(0)
        ca, sa = math.cos(a), math.sin(a)
        arch = [(ca * 0.215, sa * 0.215, 0.10), (ca * 0.262, sa * 0.262, 0.22), (ca * 0.19, sa * 0.19, 0.325), (0, 0, 0.300)]
        f.add("Crown", tube(curve(arch, 5), [0.036, 0.034, 0.031, 0.028, 0.026], 4).xf(K), gold)
        f.add("Crown_jewel" if i % 2 == 0 else "Crown_jewelb", ell((0, 0, 0), (0.036, 0.046, 0.024), 7, 4).xf(K @ frame((ca * 0.226, sa * 0.226, 0.048), (ca, sa, 0))), ruby if i % 2 == 0 else mint)
    f.add("Crown", ell((0, 0, 0.345), 0.052, 8, 5).xf(K), gold)
    f.add("Crown", join(cone((0, 0, 0.37), (0, 0, 0.475), 0.026, 5), tube(np.array([(-0.045, 0, 0.42), (0, 0, 0.42), (0.045, 0, 0.42)]), [0.016, 0.016, 0.016], 5)).xf(K), gold)
    # a velvet cape over its shoulders, edged with ermine
    A0, A1 = -26, 206

    def cape(t, q, lift=0.0):
        """t along the body, q = -1 .. 1 across"""
        d = (A0 + A1) / 2 + (A1 - A0) / 2 * q
        fl = (t - 0.03) / 0.50
        p = b.pt(t, d, 1.05) + b.nrm(t, d) * (0.028 + 0.10 * max(0, fl) ** 1.5 + 0.030 * math.sin(q * 11) * max(0, fl) + lift)
        return p + V(math.copysign(1, q) * 0.20 * max(0, abs(q) - 0.55) * max(0, fl), 0, 0)
    tt = [0.03, 0.20, 0.38, 0.535]
    qs = np.linspace(-1, 1, 19)
    for k in range(3):
        t = np.linspace(tt[k] - (0.012 if k else 0), tt[k + 1], 4)
        A, B = sheet_(np.array([[cape(x, q) for q in qs] for x in t]), 0.012)
        f.add(f"Spine1_{k}_cape", join(A, B), velvet)
        for s in (1, -1):  # the fur down both front edges
            f.add(f"Spine1_{k}_fur", tube(np.array([cape(x, s, 0.006) for x in t[::3]]), 0.050, 6), white)
    hem = np.array([cape(0.535 + 0.0, q, 0.006) for q in np.linspace(-1, 1, 19)])
    f.add("Spine1_2_fur", tube(hem, 0.054, 6), white)
    f.add("Spine1_0_fur", tube(np.array([b.pt(0.045, d, 1.0) + b.nrm(0.045, d) * 0.045 for d in np.linspace(0, 360, 19)]), 0.100, 6, cap=False), white)
    r = random.Random(4)
    for q in np.linspace(-0.86, 0.86, 8):
        p = cape(0.535, q, 0.006)
        n = unit(b.nrm(0.52, (A0 + A1) / 2 + (A1 - A0) / 2 * q) + b.back(0.52) * 0.5)
        f.add("Spine1_2_spot", nub(p + n * 0.046, n, 0.024, 5, 0.5), INK)
    for d in np.linspace(18, 342, 9):
        if d:
            n = unit(b.nrm(0.045, d) - b.back(0.045) * 0.3)
            f.add("Spine1_0_spot", nub(b.pt(0.045, d, 1.0) + b.nrm(0.045, d) * 0.045 + n * 0.089, n, 0.027, 5, 0.5), INK)
    n = b.nrm(0.045, 270) - b.back(0.045) * 0.9
    f.add("Crown", ell((0, 0, 0), (0.085, 0.085, 0.045), 10, 5).xf(frame(b.pt(0.045, 270, 1.0) + unit(n) * 0.145, n)), gold)
    # the tail fin: one soft sail from the cape to the tip, above and below
    up_ = lambda t: float(np.interp(t, [0.50, 0.60, 0.72, 0.86, 0.95, 1.0], [0.02, 0.17, 0.27, 0.27, 0.19, 0.06]))
    dn_ = lambda t: float(np.interp(t, [0.56, 0.66, 0.78, 0.90, 0.97, 1.0], [0.0, 0.09, 0.17, 0.19, 0.13, 0.05]))
    for k, (t0, t1) in ((3, (0.545, 0.75)), (4, (0.735, 1.0))):
        for fn, d in ((up_, 90), (dn_, 270)):
            G = np.array([[b.pt(t, d, 0.55) + b.nrm(t, d) * (float(np.linalg.norm(b.pt(t, d) - b.pt(t, d, 0.55))) + fn(t)) * v + b.back(t) * fn(t) * 0.35 * v for v in (0, 0.34, 0.68, 1.0)] for t in np.linspace(t0, t1, 8)])
            th = np.array([0.042, 0.026, 0.014, 0.0025])[None] * np.ones((8, 1))
            f.add(f"Spine1_{k}_fin", join(*sheet_(G, th)), (255, 140, 176))
    G = np.array([[b.c(1.0) + b.back(1.0) * 0.13 * math.cos(a) * v + b.up(1.0) * (0.07 * math.sin(a)) * v for v in (0, 0.5, 1.0)] for a in np.linspace(-1.5, 1.5, 7)])
    f.add("Spine1_4_fin", join(*sheet_(G, np.array([0.02, 0.012, 0.0025])[None] * np.ones((7, 1)))), (255, 140, 176))
    # four short legs, four fingers in front and five toes behind
    for s in (1, -1):
        for k, (t, sw, nt) in enumerate(((0.10, 0.16, 4), (0.47, -0.10, 5))):
            hip = b.pt(t, -34 if s > 0 else 214, 0.72)
            knee = hip + V(0.25 * s, sw, -0.12)
            foot = knee + V(0.10 * s, 0.12, -0.22)
            nm = f"Leg{k + 1 + (0 if s > 0 else 2)}"
            f.add(nm + "_0", tube(curve([hip, (hip + knee) / 2 + V(0, 0, 0.02), knee, (knee + foot) / 2, foot], 6), [0.125, 0.116, 0.100, 0.088, 0.077, 0.070], 7), pink)
            toes = [ell(foot + V(0, 0.02, 0), (0.082, 0.080, 0.045), 7, 4)]
            for a in np.linspace(-60, 60, nt):
                o = V(math.sin(rad(a)) + 0.35 * s, math.cos(rad(a)), -0.12)
                o = unit(o)
                toes.append(tube(np.array([foot + o * 0.06, foot + o * 0.185 - V(0, 0, 0.015)]), [0.034, 0.018], 5))
            f.add(nm + "_1", join(*toes), pale)


@fish("Marshmallow Turtle", "Rare", cam=-48, tilt=22)
def marshmallow(f):
    from fish_batch7c import paddle, turtle_head
    skin, low, puff, rose, toast = (255, 194, 214), (255, 236, 242), (255, 253, 250), (255, 164, 200), (238, 194, 140)
    C, RS = V(0, -0.10, 0.06), V(0.84, 1.04, 0.46)
    dm = lambda x, y: C + V(x, y, RS[2] * math.sqrt(max(0.0, 1 - (x / RS[0]) ** 2 - (y / RS[1]) ** 2)))
    nr = lambda p: unit((p - C) / RS ** 2)
    f.add("Head_shell", trim_(ell(C, tuple(RS), 16, 9), lambda x, y, z: z - 0.05)[0], rose)
    f.add("Head_plastron", lathe([(0.001, -0.20), (0.45, -0.185), (0.74, -0.10), (0.86, 0.02), (0.84, 0.10)], 14, T(0, -0.10, 0) @ S(0.98, 1.20, 1), 80), low)

    def pillow(x, y, r, h, k=10):
        """a marshmallow: a soft drum, a little fuller in the middle, its rounded top toasted"""
        r *= 1.10
        p = dm(x, y)
        a = np.arange(k) / k * TAU
        wob = 0.05 * h * np.sin(a * 3 + x * 7 + y * 5)
        h *= 1.30
        rings = [(0.93, 0.0, 0), (1.03, 0.42, 0), (0.95, 0.82, 0), (0.64, 1.03, 0.6), (0.0, 1.09, 0)]
        G = np.array([[(math.cos(t) * r * q, math.sin(t) * r * q, h * z + e * w) for t, w in zip(a, wob)] for q, z, e in rings]).reshape(-1, 3)
        N = np.array([[(math.cos(t) * c, math.sin(t) * c, d) for t in a] for c, d in ((0.98, -0.18), (1.0, 0.05), (0.78, 0.62), (0.30, 0.95), (0, 1))]).reshape(-1, 3)
        E = frame(p, nr(p), (0, 1, 0))
        fs = grid_faces(5, k, True)
        side = Geo(G, N, fs[:6 * k]).xf(E)
        cap_ = Geo(G, N, fs[6 * k:]).xf(E)
        return side, cap_
    # laid like the plates of a real shell: five down the middle, four on each side
    mid_ = [(0, 0.66, 0.200), (0, 0.30, 0.215), (0, -0.09, 0.225), (0, -0.48, 0.215), (0, -0.83, 0.180)]
    side_ = [(0.38, 0.47, 0.200), (0.475, 0.08, 0.215), (0.465, -0.32, 0.210), (0.34, -0.67, 0.190)]
    for i, (x, y, r) in enumerate(mid_):
        s, c = pillow(x, y, r, 0.215 if 0 < i < 4 else 0.17)
        f.add("Head_puff", s, puff), f.add("Head_toast", c, toast)
    for i, (x, y, r) in enumerate(side_):
        s, c = pillow(x, y, r, 0.185)
        f.add("Head_puff" if i % 2 else "Head_puffb", both(s), puff if i % 2 else (255, 206, 224)), f.add("Head_toast", both(c), toast)
    # a twisted rope of pink and white marshmallow for the rim
    n, sg = 32, 8
    a = np.linspace(0, TAU, n + 1)
    G, N = [], []
    for i, x in enumerate(a):
        c = V(math.cos(x) * 0.875, math.sin(x) * 1.085 - 0.10, 0.075)
        o = unit(V(math.cos(x) / 0.875, math.sin(x) / 1.085, 0))
        row, rn = [], []
        for j in range(sg):
            w = TAU * j / sg + x * 6.0
            q = o * math.cos(w) + V(0, 0, 1) * math.sin(w)
            row.append(c + q * (0.105 + 0.022 * math.cos(2 * (TAU * j / sg))))
            rn.append(q)
        G.append(row), N.append(rn)
    v = np.array(G).reshape(-1, 3)
    fs = grid_faces(n + 1, sg, True)
    g = Geo(v, smooth(v, fs, np.repeat(np.array(G).mean(1), sg, 0)), fs)
    col = np.tile(np.repeat(np.arange(sg), 2), n)
    pinkish = ((col + 1) % sg) // 2 % 2 == 0
    f.add("Head_puff", Geo(g.v, g.n, g.f[~pinkish]), puff), f.add("Head_shell", Geo(g.v, g.n, g.f[pinkish]), rose)
    # neck and a real turtle's head
    nk = Body([(0, 1.44, 0.18), (0, 1.20, 0.08), (0, 0.84, 0.0)], [(0, 0.13, 0.13, 0.10), (0.4, 0.22, 0.21, 0.20), (1, 0.32, 0.25, 0.24)])
    body(f, nk, [0, 1], skin, skin, name="Neck", rings=3, nb=9, nl=4, low=208)
    m = T(0, 1.52, 0.26) @ R("x", -4) @ S(0.86)
    turtle_head(f, m, skin, low, (255, 226, 206), (150, 72, 96), 0.80, 1.0, seg=15, bpart="Head_beak")
    gaze(f, (m @ V(0.335, 0.20, 0.125, 1))[:3], (0.86, 0.46, 0.14), 0.150, (150, 84, 60), (1.0, 1.0), 36, lid=0.20, lid_rgb=skin, tilt=-6, shine=1.2, seg=14)

    def scales(at, k, split):
        q = ((0.16, 0.40, 0.080), (0.30, 0.30, 0.066), (0.31, 0.62, 0.058), (0.45, 0.42, 0.064)) if k == 0 else ((0.60, 0.40, 0.060), (0.73, 0.42, 0.048), (0.85, 0.45, 0.034))
        q = q if split else ((0.30, 0.42, 0.066), (0.52, 0.42, 0.058), (0.74, 0.45, 0.042))
        gs = []
        for u, w, r in q:
            c = at(u, w, 0.0)
            gs.append(nub(c - V(0, 0, 0.004), (0, 0, 1), r, 6, 0.22))
        return low, "", gs
    paddle(f, ("Flip1", "Flip2"), (0.66, 0.66, -0.04), (0.88, 0.02, -0.16), 1.20, 0.20, (skin, skin), None, 0.42, spots=scales, th=0.15)
    d = unit(V(0.88, 0.02, -0.16))
    bk = unit(V(0, -1, 0) + d * d[1])
    el = V(0.66, 0.66, -0.04) + d * 0.60 + bk * (1.20 * 0.42 * 0.25 + 0.02)  # an elbow inside the skin, so the joint stays closed
    g = ell((0, 0, 0), (0.13, 0.205, 0.040), 9, 5).xf(frame(el, np.cross(d, bk) * -np.sign(np.cross(d, bk)[2]) * -1, bk))
    f.add("Flip1_0", g, skin), f.add("Flip2_0", g.mirror(), skin)
    paddle(f, ("Flip3", "Flip4"), (0.58, -0.86, -0.06), (0.62, -0.60, -0.12), 0.66, 0.25, (skin,), None, 0.22, split=False, th=0.12)
    f.add("Neck", tube(curve([(0, -1.05, -0.04), (0, -1.28, -0.06), (0, -1.46, 0.0)], 5), np.linspace(0.13, 0.03, 5), 7), skin)


# ------------------------------------------------------------------------------- output
def build(names):
    return list(built(names))


def built(names):
    for nm in names:
        fn, kw = ALL[nm]
        LOD[0] = 1.0
        f = Fish(nm, **kw)
        fn(f)
        f.done()
        f.parts = {k: clean(g) for k, g in f.parts.items()}
        cull(f)
        f.parts = {k: g for k, g in f.parts.items() if len(g.f)}
        yield f


def cull(f):
    """throws away what nobody can ever see: the hidden sides of the pieces that hold still"""
    if "nocull" in sys.argv:
        return
    q = Fish("x")
    q.parts = {k: g for k, g in f.parts.items() if not re.match(r"[A-Za-z]+\d+_", k) and not k.startswith("Fin") and "__t" not in k}
    h = hashlib.md5(repr(sorted(q.parts)).encode())  # (looking from 74 sides is slow: a model that did not change is looked up)
    for k in sorted(q.parts):
        h.update(np.round(q.parts[k].v, 5).tobytes() + np.asarray(q.parts[k].f, np.int64).tobytes())
    path = os.path.join(os.path.dirname(TILES), "seen", h.hexdigest() + ".npz")
    if os.path.exists(path):
        kept = np.load(path)
        for i, k in enumerate(sorted(q.parts)):
            q.parts[k] = Geo(kept[f"v{i}"], kept[f"n{i}"], kept[f"f{i}"])
    else:
        names = sorted(q.parts)
        unseen(q)
        gone = Geo(np.zeros((1, 3)), np.zeros((1, 3)), np.zeros((0, 3), int))
        q.parts = {k: q.parts.get(k, gone) for k in names}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        np.savez(path, **{f"{c}{i}": getattr(q.parts[k], c) for i, k in enumerate(names) for c in "vnf"})
    f.parts.update(q.parts)


def report(f, more=False):
    n, tr, lo, hi = stats(f)
    mp, mt = BUDGET[RARITY[f.name]]
    ey = np.array([(g.v.min(0) + g.v.max(0)) / 2 for k, g in f.parts.items() if k.startswith("Eye")])
    front = ey[:, 1].mean() - (lo[1] + hi[1]) / 2
    print(f"{f.name}: {n}/{mp} parts, {tr}/{mt} triangles, size {np.round(hi - lo, 2)}" + ("   <<<<<< OVER" if n > mp or tr > mt else "") + ("   <<<<<< LOOKS BACK" if front < 0.02 and f.view != "front" else ""))
    if more:
        print("     " + ", ".join(f"{k} {len(f.parts[k].f)}" for k in sorted(f.parts, key=lambda k: -len(f.parts[k].f))))
    thin = [k for k, g in f.parts.items() if (g.v.max(0) - g.v.min(0)).min() < 0.004]
    assert not thin, thin
    return n, tr, lo, hi


def posed(f, ph, amp=1.2):
    """The parts in mid stroke: a small copy of client/Animator.luau (rays, octopuses and squids, turtles, spines
    that wave up and down). Works in Roblox axes: x, y up, z toward the tail."""
    Q = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]])  # ours -> theirs
    Qi = np.linalg.inv(Q)
    box = {k: ((lambda w: (w.min(0), w.max(0)))(g.v @ Q[:3, :3].T)) for k, g in f.parts.items()}
    limbs, loose = {}, []
    for k in f.parts:
        m = re.match(r"([A-Za-z]+\d+)_(\d+)", k)
        if m:
            limbs.setdefault(m[1], {}).setdefault(int(m[2]), []).append(k)
        else:
            loose.append(k)

    def around(ks):
        vol = {k: np.prod((box[k][1] - box[k][0]) / 2) for k in ks}
        ks = [k for k in ks if vol[k] >= max(vol.values()) * 0.4]
        return np.min([box[k][0] for k in ks], 0), np.max([box[k][1] for k in ks], 0)
    heads = [k for k in loose if re.match(r"Head(_belly)?__", k)]
    bdy = around(heads or loose)
    lo, hi = np.min([b[0] for b in box.values()], 0), np.max([b[1] for b in box.values()], 0)
    size = hi - lo
    meet = lambda a, b: (np.maximum(a[0], b[0]) + np.minimum(a[1], b[1])) / 2
    into = lambda p, b: np.clip(p, b[0], b[1])
    mid = lambda b: (b[0] + b[1]) / 2
    L = {}
    for nm, segs in sorted(limbs.items()):
        ks = [segs[i] for i in sorted(segs)]
        bx = [around(s) for s in ks]
        J = [None] + [meet(bx[i - 1], bx[i]) for i in range(1, len(bx))]
        J[0] = meet(bdy, bx[0]) if nm.startswith("Spine") else into(mid(bx[0]) * 2 - J[1], bx[0]) if len(bx) > 1 else into(mid(bdy), bx[0])
        J.append(into(mid(bx[-1]) * 2 - J[-1], bx[-1]))
        L[nm] = (ks, bx, J)
    out = {}
    rot = lambda ax, a: (lambda K: np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K)(np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]))

    def M4(r, t):
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = r, t
        return m

    def put(ks, m):
        for k in ks:
            out[k] = f.parts[k].xf(Qi @ m @ Q)
    X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
    body_ = np.eye(4)
    spread = lambda x: 0.5 - 0.5 * math.cos(x + 0.5 * math.cos(x))
    span = max(abs(lo[0]), abs(hi[0]))
    if "Spine1" in L:
        ks, bx, J = L["Spine1"]
        J = [V(J[0][0], J[0][1], min(bdy[0][2], J[0][2] - 0.01))] + J
        ln = [np.linalg.norm(J[i + 1] - J[i]) for i in range(len(J) - 1)]
        s, P = 0.0, J[0]
        for i in range(len(J) - 1):
            ms = s + ln[i] / sum(ln) / 2
            w = 0.26 * ms ** 2 * amp * math.sin(ph - 1.2 * ms)  # (the lobster gait: spine and legs)
            r = rot(X, -w)
            m = M4(r, P - r @ J[i])
            if i:
                put(ks[i - 1], m)
            P = r @ J[i + 1] + P - r @ J[i]
            s += ln[i] / sum(ln)
    wings = [n for n in L if n.startswith("Wing")]
    for nm in wings:
        ks, bx, J = L[nm]
        side = 1 if mid(bx[0])[0] > 0 else -1
        x0, x1 = abs(J[0][0]), abs(J[-1][0])
        u = [min(max((abs(j[0]) - x0) / (x1 - x0), 0), 1) for j in J]
        am, lag = [0.34 * span * x ** 1.5 for x in u], [1.3 * x for x in u]
        P, h0 = J[0], am[0] * amp * math.sin(ph - lag[0])
        for i in range(len(ks)):
            h1 = am[i + 1] * amp * (math.sin(ph - lag[i + 1]) + 0.12)
            um = (u[i] + u[i + 1]) / 2
            r = rot(Z, side * math.atan((h1 - h0) / np.linalg.norm(J[i + 1] - J[i]))) @ rot(X, 0.16 * um ** 1.4 * amp * math.cos(ph - 1.3 * um))
            put(ks[i], M4(r, P - r @ J[i]))
            P, h0 = r @ J[i + 1] + P - r @ J[i], h1
    arms = [n for n in L if n.startswith("Arm")]
    if arms:
        tb = [L[n][2][-1] - L[n][2][0] for n in arms]
        hang = np.linalg.norm(sum(tb)) / sum(np.linalg.norm(x) for x in tb)
        style = "octopus" if hang < 0.65 else "jelly"
        down = -Y if hang < 0.2 else unit(sum(tb))
        c = np.mean([L[n][2][0] for n in arms], 0)
        for n in arms:
            ks, bx, J = L[n]
            o = J[0] - c
            o = o - down * (o @ down)
            ax = np.cross(down, unit(o))
            m = body_
            for i in range(len(ks)):
                if style == "octopus":
                    a = (-0.5 if i == 0 else -0.26) * (1 - spread(ph - i * 0.55)) * amp
                else:
                    op = spread(ph - i * 0.7)
                    a = (0.2 * op - (0.14 if i == 0 else 0.1)) * amp
                r = rot(ax, a)
                m = m @ M4(r, J[i] - r @ J[i])
                put(ks[i], m)
        print(f"     {style}, hang {hang:.2f}")
    for n in L:
        ks, bx, J = L[n]
        m = body_
        side = 1 if (J[-1][0] + J[0][0]) / 2 >= mid(bdy)[0] else -1
        for i in range(len(ks)):
            if n.startswith("Flip"):
                a = ph - i * 0.6
                k = amp if i == 0 else amp * 0.5
                r = rot(Y, side * 0.2 * k * math.sin(a - 0.6)) @ rot(Z, side * (0.48 * k * math.sin(a) + 0.06)) @ rot(X, 0.32 * k * math.cos(a)) if J[0][2] < mid(bdy)[2] else rot(Y, side * 0.24 * amp * math.sin(a))
            elif n.startswith("Leg"):
                r = rot(Y, -side * 0.2 * amp * math.cos(ph)) if i == 0 else rot(Z, -side * 0.15)
            elif n.startswith("Tail"):
                r = rot(Y, 0.09 * math.sin(ph - i * 0.7) * 1.5)
            else:
                break
            m = m @ M4(r, J[i] - r @ J[i])
            put(ks[i], m)
    for k in loose:
        if k.startswith("Fin"):
            b = box[k]
            c, h_ = mid(b), (b[1] - b[0]) / 2
            sd = 1 if c[0] > 0 else -1
            p = c - V(sd * h_[0], 0, h_[2] * 0.6)
            r = rot(X, 0.15 * math.cos(ph)) @ rot(Z, sd * 0.3 * math.sin(ph))
            out[k] = f.parts[k].xf(Qi @ M4(r, p - r @ p) @ Q)
        else:
            out[k] = f.parts[k]
    return out


VIEWS = {"s": (-90, 4), "f": (0, 5), "t": (-40, 72), "b": (-145, 26), "u": (-28, -32), "l": (52, 14)}


def key(name):
    return name.replace(" ", "").replace("-", "")


def picked():
    want = (arg("only") or "").replace("-", "").replace(" ", "").split(",")
    return [n for n in ALL if want == [""] or key(n) in want]


def tiles():
    import bpy
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (480, 360) if quick else (800, 600), 10 if quick else 28)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    for f in built(picked()):
        t0 = time.time()
        report(f, "list" in sys.argv)
        tail = ""
        if arg("pose"):
            f.parts = posed(f, float(arg("pose")))
            tail = "_p" + arg("pose").replace(".", "")
        objs = to_scene(bpy, f)
        game_neon(bpy)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "a").split("+"):
            az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{key(f.name)}_{v}{tail}.png")
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"     {time.time() - t0:.0f}s")


def count():
    for f in build(picked()):
        report(f, True)


def export():
    import bpy
    man = {}
    out = build(list(ALL))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = report(f)
        mp, mt = BUDGET[RARITY[f.name]]
        assert n <= mp and tr <= mt, (f.name, n, tr)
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
    assert sum(x["partCount"] for x in man.values()) <= 800
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, NAME + ".glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "meshes,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, the see-through token, and the view each model was made for"""
    was = lua = fb.IMPORT_LUAU
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8e.py (export). Puts the 16 rebuilt rays, octopuses and squids into the game."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 8e"), ("local KEEP_OLD_VIEW = true", "local KEEP_OLD_VIEW = false"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def backdrop(w, h, top=(104, 168, 196), low=(40, 72, 128)):
    from PIL import Image
    t = np.linspace(0, 1, h)[:, None, None]
    return Image.fromarray(np.repeat(np.array([[top]]) * (1 - t) + np.array([[low]]) * t, w, 1).astype("uint8")).convert("RGBA")


def look():
    """work in progress: last tiles next to each other. views=a+s+f  only=...  small = 120 pixel versions too"""
    from PIL import Image
    vs = (arg("views") or "a").split("+")
    names = picked()
    w, h = (int(x) for x in (arg("size") or "480x360").split("x"))
    across = int(arg("across") or (3 if len(vs) == 1 else len(vs)))
    cells = [(n, v) for n in names for v in vs]
    im = backdrop(w * across, h * -(-len(cells) // across))
    for i, (n, v) in enumerate(cells):
        a = Image.open(os.path.join(TILES, f"{key(n)}_{v}.png")).convert("RGBA").resize((w, h), Image.LANCZOS)
        im.alpha_composite(a, (i % across * w, i // across * h))
        if "small" in sys.argv:
            im.alpha_composite(a.resize((120, 90), Image.LANCZOS), (i % across * w, i // across * h))
    im.convert("RGB").save(arg("out") or os.path.join(TILES, "look.png"))


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    w, h, top = 560, 420, 76
    names = list(ALL)
    im = backdrop(w * 4, (h + top) * 4)
    d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x, y = i % 4 * w, i // 4 * (h + top)
        im.alpha_composite(Image.open(os.path.join(TILES, key(n) + "_a.png")).convert("RGBA").resize((w, h), Image.LANCZOS), (x, y + top - 4))
        d.text((x + w / 2, y + 30), n, font=font(30), fill="white", anchor="mm", stroke_width=3, stroke_fill=(16, 28, 60))
        d.text((x + w / 2, y + 60), RARITY[n], font=font(20), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(16, 28, 60))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet", "look", "count")), None)
    if mode:
        globals()[mode]()
