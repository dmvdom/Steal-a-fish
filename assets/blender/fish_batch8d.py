"""Fish batch 8d: 16 shells, stars and soft animals (Seahorse, Crab, Starfish, Octopus, Sea Turtle, Jellyfish, Hermit Crab,
Sea Bunny, Candy Shrimp, Banded Sea Snake, Moon Jelly, Cushion Star, Cuttlefish, Mimic Octopus, Spiny Lobster, Gumdrop Jelly),
rebuilt smooth and true to the real animal. Toolkit and rules of fish_batch4.py / 5c: objects are
"<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine/Arm/Leg/Flip segments that the swim code bends.
Budgets are strict here (many of them share a tank on a phone): Uncommon 20 parts / 3000 triangles, Rare 26 / 4000. New:
  * wrap(): the skin of soft shapes melted together (a distance field), with the exact normals, so few triangles look round
  * Grid / chain(): one skin cut into swim segments, each reaching into the piece before it; lay() cuts markings INTO it
  * peeper(): an animal's eye - real iris colour, dark rim and pupil, highlight - in three parts
  * posed(): the swim code's poses (a small copy of client/Animator.luau), to see whether anything tears

    python assets/blender/run_slot.py fish_batch8d.py export
    python assets/blender/run_slot.py fish_batch8d.py tiles [only=Seahorse,SeaTurtle] [quick] [views=a+s+f+t+b] [pose=1.2] [list]
    python assets/blender/fish_batch8d.py sheet            puts the tiles together (needs Pillow)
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
from fish_batch4 import (INK, LOD, PREVIEW, SPACING, T, TAU, V, WHITE, Body, Fish, Geo, R, S, arg, both, cone, curve, dome, ell, fan, fin,  # noqa: E402
                         frame, frames, grid_faces, join, mix, rad, shade, smooth, stats, tube, unit)
from fish_batch5c import clean, to_scene, token, wire  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8D_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8d"), "tiles")
NAME = "FishBatch8d"
BUDGET = {"Common": (16, 2500), "Uncommon": (20, 3000), "Rare": (26, 4000), "Epic": (32, 5000), "Legendary": (40, 7000)}
RARITY, ALL = {}, {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- distance fields
def f_ell(c, r, m=None):
    """an ellipsoid; m = a 4x4 turn round its middle"""
    c, r = np.asarray(c, float), np.broadcast_to(np.asarray(r, float), (3,))
    A = np.eye(3) if m is None else m[:3, :3]

    def d(p):
        q = (p - c) @ A
        k0, k1 = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / r ** 2, axis=-1)
        return np.where(k1 < 1e-6, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))
    return d


def f_rod(pts, radii):
    """a tapering rod through points"""
    pts, radii = np.asarray(pts, float), np.asarray(radii, float)

    def d(p):
        out = np.full(p.shape[:-1], 1e9)
        for a, b, ra, rb in zip(pts, pts[1:], radii, radii[1:]):
            ab = b - a
            h = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            out = np.minimum(out, np.linalg.norm(p - a - ab * h[..., None], axis=-1) - (ra + (rb - ra) * h))
        return out
    return d


def melt(k, *fs):
    """soft union: the shapes flow into each other over about k"""
    def d(p):
        out = fs[0](p)
        for g in fs[1:]:
            e = g(p)
            h = np.maximum(k - np.abs(out - e), 0) / k
            out = np.minimum(out, e) - h * h * k / 4
        return out
    return d


def dent(k, base, tool):
    """soft subtraction"""
    def d(p):
        a, b = base(p), -tool(p)
        h = np.maximum(k - np.abs(a - b), 0) / k
        return np.maximum(a, b) + h * h * k / 4
    return d


def twin(fn, *a, **k):
    """the same shape on both sides"""
    g = fn(*a, **k)
    return lambda p: g(np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1))


def slope(sdf, p, e=2e-3):
    g = np.stack([sdf(p + np.eye(3)[k] * e) - sdf(p - np.eye(3)[k] * e) for k in range(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)


def settle(sdf, p, n=6):
    """moves points onto the skin"""
    p = np.asarray(p, float)
    for _ in range(n):
        p = p - slope(sdf, p) * sdf(p)[..., None]
    return p, slope(sdf, p)


# ------------------------------------------------------------------------------- skins
class Skin(Geo):
    """a Geo whose points also know where they are on the body: a = (t, cos, sin)"""

    def __init__(self, v, n, f, a):
        super().__init__(v, n, f)
        self.a = np.asarray(a, float)

    def xf(self, m):
        g = super().xf(m)
        return Skin(g.v, g.n, g.f, self.a)


class Grid:
    """rows of points round a body: P, N (rows, columns, 3), A (rows, columns, 3), C the middle of every row"""

    def __init__(self, P, N, A, C):
        self.P, self.N, self.A, self.C = P, N, A, C
        self.D = np.gradient(C, axis=0)
        self.D /= np.maximum(np.linalg.norm(self.D, axis=1, keepdims=True), 1e-9)

    def geo(self, i0=0, i1=None, cols=None):
        i1 = len(self.P) - 1 if i1 is None else i1
        m = self.P.shape[1]
        P, N, A = (x[i0:i1 + 1].reshape(-1, 3) for x in (self.P, self.N, self.A))
        fs = grid_faces(i1 - i0 + 1, m, True)
        if cols is not None:
            fs = fs[np.isin(np.repeat(np.tile(np.arange(m), i1 - i0), 2), cols)]
        return Skin(P, N, fs, A)

    def plug(self, i, depth, fit=0.97):
        """the end that reaches into the piece in front (just inside its skin, whatever its shape), so a bend never shows a gap"""
        m = self.P.shape[1]
        back, k = 0.0, i
        while k > 1:
            step = float(np.linalg.norm(self.C[k] - self.C[k - 1]))
            if back + step >= depth:
                break
            back, k = back + step, k - 1
        u = min(max((depth - back) / max(float(np.linalg.norm(self.C[k] - self.C[k - 1])), 1e-6), 0.0), 1.0)
        P1, C1 = self.P[k] + (self.P[k - 1] - self.P[k]) * u, self.C[k] + (self.C[k - 1] - self.C[k]) * u
        P, C, D = self.P[i], self.C[i], self.D[i]
        rows = [C + (P - C) * fit, C1 + (P1 - C1) * (fit - 0.015), np.repeat((C1 - D * depth * 0.1)[None], m, 0)]
        N = [self.N[i], self.N[i], np.repeat(-D[None], m, 0)]
        return Skin(np.concatenate(rows), np.concatenate(N), grid_faces(3, m, True), np.tile(self.A[i], (3, 1)))

    def heel(self, i, depth, fit=0.95):
        """the same the other way: a rounded end that reaches back into the piece behind, for wide bodies that bend a lot"""
        m, k, back = self.P.shape[1], i, 0.0
        while k < len(self.C) - 3 and back < depth:
            back, k = back + float(np.linalg.norm(self.C[k + 1] - self.C[k])), k + 1
        rows = [self.C[i] + (self.P[i] - self.C[i]) * 0.99, self.C[k] + (self.P[k] - self.C[k]) * fit, np.repeat((self.C[k] + self.D[i] * 0.03)[None], m, 0)]
        return Skin(np.concatenate(rows), np.concatenate([self.N[i], self.N[k], np.repeat(self.D[i][None], m, 0)]), grid_faces(3, m, True), np.tile(self.A[i], (3, 1)))


def jskin(*gs):
    g = join(*gs)
    return Skin(g.v, g.n, g.f, np.concatenate([x.a for x in gs]))


def cut(g, h):
    """slices a skin where h (a value per point) = 0: (above, below)"""
    h = np.asarray(h(g.v, g.a) if callable(h) else h, float)
    h = np.where(np.abs(h) < 1e-6, 1e-6, h)
    out = []
    for sg in (1, -1):
        H = h * sg
        full = (H[g.f] > 0).all(1)
        v, n, a, k = list(g.v), list(g.n), list(g.a), [tuple(t) for t in g.f[full]]
        for tri in g.f[~full & (H[g.f] > 0).any(1)]:
            poly = []
            for p, q in zip(tri, np.roll(tri, -1)):
                if H[p] > 0:
                    poly.append(p)
                if (H[p] > 0) != (H[q] > 0):
                    u = H[p] / (H[p] - H[q])
                    v.append(g.v[p] * (1 - u) + g.v[q] * u), n.append(unit(g.n[p] * (1 - u) + g.n[q] * u)), a.append(g.a[p] * (1 - u) + g.a[q] * u)
                    poly.append(len(v) - 1)
            k += [(poly[0], poly[x], poly[x + 1]) for x in range(1, len(poly) - 1)]
        out.append(Skin(np.array(v), np.array(n), np.array(k, int).reshape(-1, 3), np.array(a)))
    return out


def lay(f, name, g, rgb, paints=(), mat=""):
    """adds a skin with its markings cut out of it: paints = (tag, colour, height function[, material]); by faces if the function has .faces"""
    for tag, col, h, *mt in paints:
        if getattr(h, "faces", False):
            m = np.asarray(h(g.v[g.f].mean(1), g.a[g.f].mean(1))) > 0
            on, g = Skin(g.v, g.n, g.f[m], g.a), Skin(g.v, g.n, g.f[~m], g.a)
        else:
            on, g = cut(g, h)
        if len(on.f):
            f.add(name + tag, on, col, mt[0] if mt else "")
    if len(g.f):
        f.add(name, g, rgb, mat)


def byface(fn):
    fn.faces = True
    return fn


def chain(f, G, rows, names, rgb, paints=(), depth=0.35, mat="", fit=0.97, heel=0.0):
    """cuts a Grid into swim segments at the given rows"""
    for k, nm in enumerate(names):
        gs = [G.geo(rows[k], rows[k + 1])]
        if k:
            i = rows[k]
            r = float(np.linalg.norm(G.P[i] - G.C[i], axis=1).mean())
            room = float(np.linalg.norm(G.C[i] - G.C[rows[k - 1]]))
            gs.append(G.plug(i, min(depth * r, room * 0.8), fit))
        if heel and k < len(names) - 1:
            gs.append(G.heel(rows[k + 1], heel))
        lay(f, nm, jskin(*gs), rgb[k] if isinstance(rgb, list) else rgb, paints(k) if callable(paints) else paints, mat)


def wrap(sdf, path, nr, nc, side=(1, 0, 0), caps=(3, 3), rmax=2.0, ts=None, steps=56, off=90.0):
    """the skin of a distance field seen from a line inside it"""
    P0 = curve(path, 200)
    d_, s_, u_ = frames(P0, side=side)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P0, axis=0), axis=1))])
    ts = np.linspace(0, 1, nr) if ts is None else np.asarray(ts, float)
    at = lambda q, t: np.array([np.interp(t * L[-1], L, q[:, k]) for k in range(3)])
    ang = np.radians(np.linspace(0, 360, nc, endpoint=False) + off)
    rows = [(0.0, 90 - 90 * j / caps[0]) for j in range(caps[0])] + [(t, 0.0) for t in ts] + [(1.0, -90 * (j + 1) / caps[1]) for j in range(caps[1])]
    O, D, A = [], [], []
    for t, tilt in rows:
        o, d, s, u = at(P0, t), unit(at(d_, t)), unit(at(s_, t)), unit(at(u_, t))
        c, k = math.cos(rad(tilt)), math.sin(rad(tilt))
        O.append(np.repeat(o[None], nc, 0))
        D.append((s * np.cos(ang)[:, None] + u * np.sin(ang)[:, None]) * c - d * k)
        A.append(np.stack([np.full(nc, t + (-0.0 if tilt >= 0 else 0.0)), np.cos(ang), np.sin(ang)], 1))
    O, D, A = np.array(O), np.array(D), np.array(A)
    q = np.linspace(0, 1, steps) ** 1.25 * rmax
    X = O[:, :, None] + D[:, :, None] * q[None, None, :, None]
    val = sdf(X)
    outside = val > 0
    outside[..., 0] = False
    i = np.maximum(np.argmax(outside, axis=2), 1)
    lo, hi = q[i - 1], q[i]
    for _ in range(12):
        mid = (lo + hi) / 2
        o = sdf(O + D * mid[..., None]) > 0
        lo, hi = np.where(o, lo, mid), np.where(o, mid, hi)
    P = O + D * ((lo + hi) / 2)[..., None]
    N = slope(sdf, P)
    G = Grid(P, N, A, np.array([O[k, 0] for k in range(len(rows))]))
    G.rows0 = caps[0]
    return G


class Rope(Body):
    """a Body that may also wind sideways"""

    def __init__(self, path, prof, **kw):
        super().__init__(path, prof, **kw)
        d = self.d
        s = np.cross(V(0, 0, 1), d)
        s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
        self.s, self.u = s, np.cross(d, s)

    def sd(self, t):
        return unit(self.get(self.s, t))

    def pt(self, t, deg, grow=1.0):
        w, hu, hd = self.get(self.prof, t)
        c, s = math.cos(rad(deg)), math.sin(rad(deg))
        return self.c(t) + self.sd(t) * c * w * grow + self.up(t) * s * (hu if s > 0 else hd) * grow

    def nrm(self, t, deg):
        w, hu, hd = self.get(self.prof, t)
        c, s = math.cos(rad(deg)), math.sin(rad(deg))
        return unit(self.sd(t) * c / max(w, 0.01) + self.up(t) * s / max(hu if s > 0 else hd, 0.01))


def skin_of(b, ts, nc, grow=None, off=90.0, ang=None, close=(True, True)):
    """the skin of a Body as a Grid; grow(t, deg) shapes rings and keels"""
    ang = np.linspace(0, 360, nc, endpoint=False) + off if ang is None else np.asarray(ang, float)
    P = np.array([[b.pt(t, a, grow(t, a) if grow else 1.0) for a in ang] for t in ts])
    C = np.array([b.c(t) for t in ts])
    A = np.array([[(t, math.cos(rad(a)), math.sin(rad(a))) for a in ang] for t in ts])
    m = len(ang)
    if close[0]:
        P, C, A = np.concatenate([np.repeat(C[:1, None], m, 1), P]), np.concatenate([C[:1], C]), np.concatenate([A[:1], A])
    if close[1]:
        P, C, A = np.concatenate([P, np.repeat(C[-1:, None], m, 1)]), np.concatenate([C, C[-1:]]), np.concatenate([A, A[-1:]])
    v = P.reshape(-1, 3)
    N = smooth(v, grid_faces(len(P), m, True), np.repeat(C, m, 0)).reshape(P.shape)
    G = Grid(P, N, A, C)
    G.D = np.array([b.back(a[0][0]) for a in A])
    return G


def sheet_of(fn, us, vs, out=None, wrapped=False):
    """a surface fn(u, v) as a Geo; out(p) = which way is up for it"""
    v = np.array([[fn(a, b) for b in vs] for a in us]).reshape(-1, 3)
    fs = grid_faces(len(us), len(vs), wrapped)
    n = smooth(v, fs)
    if out is not None and np.sum(n * (out(v) if callable(out) else np.asarray(out, float))) < 0:
        n = -n
    a = np.array([[(p, q, 0) for q in vs] for p in us]).reshape(-1, 3)
    return Skin(v, n, fs, a)


def back_of(g, th=0.008):
    """the other face of a sheet"""
    return Skin(g.v - g.n * th, -g.n, g.f, g.a)


def two(g, th=0.008):
    return join(g, back_of(g, th))


def sticker(sdf, p, r, seg=9, long=1.0, turn=0.0, lift=0.006, rings=1):
    """a round marking that lies on the skin of a distance field"""
    p, n = settle(sdf, np.asarray(p, float)[None])
    M = frame(p[0], n[0], (0.1, 1, 0.2)) @ R("z", turn)
    a = np.linspace(0, TAU, seg, endpoint=False)
    rows = [M[:3, 3][None].repeat(seg, 0)] + [(np.stack([np.cos(a) * r * long * q, np.sin(a) * r * q, a * 0], 1)) @ M[:3, :3].T + M[:3, 3] for q in np.linspace(0, 1, rings + 1)[1:]]
    v, n = settle(sdf, np.concatenate(rows))
    return Geo(v + n * lift, n, grid_faces(len(rows), seg, True))


def stud(p, n, r, h=0.5, seg=6, soft=0.75):
    """a small round bump on a skin: seg triangles, shaded round"""
    M = frame(p, n)
    a = np.linspace(0, TAU, seg, endpoint=False)
    v = np.concatenate([np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 - 0.12 * r], 1), [[0, 0, r * h]]])
    nn = np.concatenate([np.stack([np.cos(a) * soft, np.sin(a) * soft, a * 0 + 0.66], 1), [[0, 0, 1]]])
    return Geo(v, nn / np.linalg.norm(nn, axis=1, keepdims=True), [(i, (i + 1) % seg, seg) for i in range(seg)]).xf(M)


def tuft(p, n, r, h, seg=4, calm=0.45, lean=None, turn=0.0):
    """one soft rounded papilla of a furry slug; calm = how much of its shading comes from the body under it"""
    n = unit(np.asarray(n, float))
    M = frame(p, n if lean is None else lean) @ R("z", turn)
    a = np.linspace(0, TAU, seg, endpoint=False)
    v = np.concatenate([np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 - 0.25 * r], 1), [[0, 0, h]]])
    q = np.concatenate([np.stack([np.cos(a) * 0.75, np.sin(a) * 0.75, a * 0 + 0.66], 1), [[0, 0, 1]]]) @ M[:3, :3].T
    return Geo(v @ M[:3, :3].T + M[:3, 3], unit_(q * (1 - calm) + n * calm), [(i, (i + 1) % seg, seg) for i in range(seg)])


def thorn(p, d, r, ln, seg=5, tip=None, base_n=None, fluff=0.0):
    """a spike of seg triangles; fluff > 0 shades it like the skin it stands on (fur, papillae)"""
    d = unit(np.asarray(d, float))
    M = frame(p, d)
    a = np.linspace(0, TAU, seg, endpoint=False)
    ring = np.stack([np.cos(a) * r, np.sin(a) * r, a * 0], 1) @ M[:3, :3].T
    q = np.asarray(p, float) + d * ln if tip is None else np.asarray(tip, float)
    n = ring / r
    bn = d if base_n is None else unit(np.asarray(base_n, float))
    nn = np.concatenate([n * (1 - fluff) + bn * fluff, [bn * 0.6 + d * 0.4]])
    return Geo(np.concatenate([ring + p, [q]]), nn / np.linalg.norm(nn, axis=1, keepdims=True), [(i, (i + 1) % seg, seg) for i in range(seg)])


def plate(at, poly, lift=0.02, inset=0.16, crown=1.5, sub=1, sink=0.012):
    """a scute lying on a surface at(x, y) -> (point, normal): sloping edge, gently domed top"""
    q = np.asarray(poly, float)
    if sub > 1:
        q = np.array([q[i] + (q[(i + 1) % len(q)] - q[i]) * j / sub for i in range(len(q)) for j in range(sub)])
    c = q.mean(0)
    m = len(q)
    rows = []
    for k, h in ((1.0, -sink), (1 - inset, lift), (0.0, lift * crown)):
        rows += [(lambda o: o[0] + o[1] * h)(at(*(c + (x - c) * k))) for x in q]
    v = np.array(rows)
    fs = grid_faces(3, m, True)
    p, n0 = at(*c)
    n = smooth(v, fs)
    return Geo(v, n if np.sum(n @ n0) > 0 else -n, fs)


# ------------------------------------------------------------------------------- eyes
def cap_(g, r, a1, a0=0.0, seg=16, rings=2, fn=None):
    """part of a ball of radius r between a0 and a1 degrees round the direction g"""
    th = np.linspace(0, TAU, seg, endpoint=False)
    e = np.array([rad(fn(t)) if fn else rad(a1) for t in th])
    h = rad(a0)
    p = np.concatenate([np.stack([np.sin(h + (e - h) * q) * np.cos(th), np.sin(h + (e - h) * q) * np.sin(th), np.cos(h + (e - h) * q)], 1) for q in np.linspace(0, 1, rings + 1)])
    m = Geo(p, p, grid_faces(rings + 1, seg, True)).xf(frame((0, 0, 0), g, (0, 1, 0)))
    return Geo(m.v * r, m.n, m.f)


def lid_(edge, top=100, r=1.13, n=8):
    """an eyelid: a slice of a ball from elevation `edge` over to the top"""
    rows = [(edge - 7, r * 0.97)] + [(e, r) for e in np.linspace(edge, top, 3)]
    P = np.array([[(math.sin(rad(a)) * k, math.cos(rad(a)) * math.sin(rad(e)) * k, math.cos(rad(a)) * math.cos(rad(e)) * k) for a in np.linspace(-98, 98, n)] for e, k in rows])
    v = P.reshape(-1, 3)
    return Geo(v, unit_(v), grid_faces(len(rows), n, False))


def unit_(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def peeper(f, pos, out, size, iris, pupil=("round", 31), look=(0.10, 0.04), bulge=0.78, rim=INK, lid=None, lid_rgb=None, tilt=0, low=None, iris_deg=60, up=(0, 0, 1), sides=(1, -1),
           lidpart="Head", m=None, seg=13, shine=1.0, edge=100):
    """An animal's eye in three parts: Eye (the iris), Pupil (pupil and dark rim), Eye_shine. Lids join `lidpart`."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = unit(V(look[0], look[1], 1))
    kind, deg = pupil[:2]
    if kind == "round":
        pu = cap_(g, 1.06, deg, seg=11)
    elif kind == "bar":  # lying down (octopus)
        w = pupil[2]
        pu = cap_(g, 1.06, deg, seg=16, fn=lambda a: deg * w / math.sqrt(math.cos(a) ** 2 * w ** 2 + math.sin(a) ** 2))
    elif kind == "slit":
        w = pupil[2]
        pu = cap_(g, 1.06, deg, seg=16, fn=lambda a: deg * w / math.sqrt(math.sin(a) ** 2 * w ** 2 + math.cos(a) ** 2))
    else:  # the W of a cuttlefish
        x = np.array([-0.60, -0.46, -0.24, 0.0, 0.24, 0.46, 0.60])
        z = np.array([0.24, 0.00, -0.16, 0.04, -0.16, 0.00, 0.24]) + 0.02
        w = np.array([0.02, 0.13, 0.15, 0.13, 0.15, 0.13, 0.02])
        q = np.concatenate([np.stack([x, z - w, x * 0], 1), np.stack([x, z + w, x * 0], 1)])
        q[:, 2] = np.sqrt(np.maximum(1 - q[:, 0] ** 2 - q[:, 1] ** 2, 0.02))
        pu = Geo(q * 1.07, q, grid_faces(2, 7, False)).xf(frame((0, 0, 0), g, (0, 1, 0)))
    L = [("Eye", cap_(g, 1.025, iris_deg, seg=seg, rings=2), iris, ""), ("Pupil", join(pu, cap_(g, 0.995, edge, iris_deg - 3, seg, 2)), rim, ""),
         ("Eye_shine", join(cap_(g + V(-0.28, 0.34, 0), 1.12, 13 * shine, seg=8, rings=1), cap_(g + V(0.24, -0.26, 0), 1.115, 6.5 * shine, seg=7, rings=1)), WHITE, "n")]
    if lid is not None:
        L.append((lidpart, lid_(62 - 78 * lid).xf(R("z", -tilt)), lid_rgb, ""))
    if low is not None:
        L.append((lidpart, lid_(62 - 78 * low, 100, 1.12).xf(R("z", 180 + tilt * 0.3)), lid_rgb, ""))
    for s in sides:
        for nm, q, col, mt in L:
            q = q.xf(E)
            q = q if s > 0 else q.mirror()
            f.add(nm, q.xf(m) if m is not None else q, col, mt)
    return E


class Arm:
    """an arm along a path; `side` stays sideways, so the underside keeps its suckers"""

    def __init__(self, pts, radii, side, n=17, crowd=1.0):
        P = curve(pts, 400)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = 1 - (1 - np.linspace(0, 1, n)) ** crowd
        self.P = np.stack([np.interp(t * d[-1], d, P[:, k]) for k in range(3)], 1)
        self.t, self.len, self.n = t, d[-1], n
        self.r = np.interp(t, *zip(*radii))
        self.d, self.s, self.u = frames(self.P, side=side)

    def at(self, t, deg, grow=1.0):
        L = lambda q: np.array([np.interp(t, self.t, q[:, k]) for k in range(3)])
        w = unit(L(self.s) * math.cos(rad(deg)) + L(self.u) * math.sin(rad(deg)))
        return L(self.P) + w * np.interp(t, self.t, self.r) * grow, w

    def grid(self, seg, flat_=1.0):
        a = np.linspace(0, TAU, seg, endpoint=False) - math.pi / 2 + math.pi / seg * (seg % 2 == 0)
        P = np.array([p + (s * np.cos(a)[:, None] + u * np.sin(a)[:, None] * flat_) * r for p, s, u, r in zip(self.P, self.s, self.u, self.r)])
        A = np.array([[(t, math.cos(x), math.sin(x)) for x in a] for t in self.t])
        end = self.P[-1] + self.d[-1] * self.r[-1]
        P = np.concatenate([P, np.repeat(end[None, None], seg, 1)])
        A = np.concatenate([A, A[-1:]])
        C = np.vstack([self.P, end])
        N = smooth(P.reshape(-1, 3), grid_faces(len(P), seg, True), np.repeat(C, seg, 0)).reshape(P.shape)
        return Grid(P, N, A, C)

    def suckers(self, t0, t1, k=0.42, spread=30, gap=2.3, least=0.022, seg=6, rows=2, h=0.55):
        out, t, j = [], t0, 0
        while t < t1:
            r = max(float(np.interp(t, self.t, self.r)) * k, least)
            for sg in ((1, -1) if rows == 2 else (0,)):
                p, w = self.at(t, -90 + spread * sg, 0.97)
                out.append((t, stud(p, w, r, h, seg)))
            t += r * gap / self.len
        return out


def curl(at, r0, r1, a0, turns, n=9):
    """(r, z) points of a spiral round `at`, from the angle a0 (degrees) on"""
    out = []
    for u in np.linspace(0, 1, n):
        a, q = rad(a0) + u * turns * TAU, r0 * (r1 / r0) ** u
        out.append((at[0] + math.cos(a) * q, at[1] + math.sin(a) * q))
    return out


def plan(deg):
    """turns (r, z[, sideways]) into space for an arm that leaves in the direction deg (90 = ahead)"""
    d, s = V(math.cos(rad(deg)), math.sin(rad(deg)), 0), V(-math.sin(rad(deg)), math.cos(rad(deg)), 0)
    return (lambda pts: [d * p[0] + V(0, 0, p[1]) + s * (p[2] if len(p) > 2 else 0) for p in pts]), s, d

# ------------------------------------------------------------------------------- shared anatomy
def pebble(pts, c, top, bot, bump=None):
    """a flat animal: an outline (x, y), and how high (part of the way out, z) its back and its belly are"""
    pts, c = np.asarray(pts, float), np.asarray(c, float)
    m = len(pts)
    rows, A = [], []
    for sg, prof in ((1, top), (-1, bot)):
        for q, z in prof:
            xy = c + (pts - c) * q
            zz = np.full(m, float(z))
            if bump is not None:
                zz = zz + bump(xy[:, 0], xy[:, 1], q, sg)
            rows.append(np.column_stack([xy, zz]))
            an = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
            A.append(np.stack([np.full(m, q if sg > 0 else 2 - q), np.cos(an), np.sin(an)], 1))
    P = np.array(rows)
    fs = grid_faces(len(rows), m, True)
    v = P.reshape(-1, 3)
    mid = np.zeros_like(v) + V(c[0], c[1], (top[0][1] + bot[-1][1]) / 2)
    return Skin(v, smooth(v, fs, mid), fs, np.concatenate(A))


def spline(pts, n):
    """a closed outline through points, n samples evenly apart"""
    p = np.asarray(pts, float)
    p = np.vstack([p[-1:], p, p[:2]])
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for t in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.array(out + out[:1])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(q, s, out[:, k]) for k in range(out.shape[1])], 1)


def sym(pts):
    """the other half of an outline that starts and ends on the middle line"""
    return list(pts) + [(-x, y) for x, y in pts[-2:0:-1]]


def skewed(b, rows, nc, skew, close=(True, True), off=90.0):
    """the skin of a Body whose rows lean back towards the belly: rows = (t, size); A[0] = the row number"""
    ang = np.linspace(0, 360, nc, endpoint=False) + off
    down = np.abs((ang - 90 + 180) % 360 - 180) / 180
    k = lambda t: skew * math.sin(math.pi * min(max(t, 0.0), 1.0)) ** 0.5
    P = np.array([[b.pt(t + k(t) * (w - 0.4), a, g) for a, w in zip(ang, down)] for t, g in rows])
    C = np.array([b.c(t) for t, _ in rows])
    A = np.array([[(i, math.cos(rad(a)), math.sin(rad(a))) for a in ang] for i in range(len(rows))], float)
    if close[0]:
        P, C, A = np.concatenate([np.repeat(C[:1, None], nc, 1), P]), np.concatenate([C[:1], C]), np.concatenate([A[:1], A])
    if close[1]:
        P, C, A = np.concatenate([P, np.repeat(C[-1:, None], nc, 1)]), np.concatenate([C, C[-1:]]), np.concatenate([A, A[-1:]])
    N = smooth(P.reshape(-1, 3), grid_faces(len(P), nc, True), np.repeat(C, nc, 0)).reshape(P.shape)
    G = Grid(P, N, A, C)
    G.D = np.array([b.back(min(max(x, 0), 1)) for x in ([rows[0][0]] if close[0] else []) + [t for t, _ in rows] + ([rows[-1][0]] if close[1] else [])])
    return G


def shank(pts, radii, n=9, seg=6, flatten=1.0, side=None):
    """a jointed leg or stalk: radii at the points, more rows where it bends"""
    P = curve(pts, n)
    return tube(P, np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii), seg, side=side, flatten=flatten)


def chela(M, L=0.6, H=0.2, W=0.13, gape=0.5, dark=0.45, seg=10, bite=1.0):
    """a pincer along local +X, its height along Z: (hand with the finger roots, finger tips)"""
    rows = [(0.0, 0.30, 0.45), (0.06, 0.66, 0.75), (0.20, 0.95, 0.98), (0.38, 1.0, 1.0), (0.52, 0.86, 0.85), (0.60, 0.50, 0.55)]
    a = np.linspace(0, TAU, seg, endpoint=False)
    P = np.array([np.stack([np.full(seg, s * L), np.cos(a) * w * W, np.sin(a) * h * H], 1) for s, h, w in rows])
    P = np.concatenate([np.repeat(V(0, 0, 0)[None, None], seg, 1), P, np.repeat(V(0.62 * L, 0, 0)[None, None], seg, 1)])
    v = P.reshape(-1, 3)
    mid = np.repeat(P.mean(1), seg, 0)
    fs = grid_faces(len(P), seg, True)
    hand, tips = [Geo(v, smooth(v, fs, mid), fs)], []
    lo = curve([(0.42 * L, 0, -0.42 * H), (0.70 * L, 0, -0.62 * H), (0.92 * L, 0, -0.46 * H), (1.04 * L, 0, -0.10 * H * bite)], 8)
    hi = curve([(0.44 * L, 0, 0.46 * H), (0.66 * L, 0, (0.72 + gape * 0.5) * H), (0.90 * L, 0, (0.60 + gape * 0.6) * H), (1.05 * L, 0, (0.10 + gape * 0.5) * H)], 8)
    k = max(2, int(round(7 * (1 - dark))))
    for p, r in ((lo, 0.40), (hi, 0.36)):
        rr = np.interp(np.linspace(0, 1, 8), [0, 0.5, 0.85, 1], [r, r * 0.82, r * 0.42, 0.06]) * H
        hand.append(tube(p[:k + 1], rr[:k + 1], 6, side=(0, 1, 0), cap=False))
        tips.append(tube(p[k:], rr[k:] * 1.01, 6, side=(0, 1, 0)))
    return join(*hand).xf(M), join(*tips).xf(M)


def along(p, q, up=(0, 0, 1)):
    """a matrix whose +X runs from p to q"""
    x = unit(np.asarray(q, float) - np.asarray(p, float))
    y = unit(np.cross(np.asarray(up, float), x))
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, np.cross(x, y), p
    return m


# ------------------------------------------------------------------------------- the animals
@fish("Seahorse", "Uncommon", view="side", cam=-58, tilt=8)
def seahorse(f):
    """The yellow seahorse: bony rings, a pot belly, a tail that winds itself up, a five-pointed crown."""
    skin, pale, dark = (255, 145, 45), (255, 205, 125), (200, 90, 30)
    b = Body([(0, 0.05, 1.06), (0, -0.10, 0.84), (0, -0.15, 0.52), (0, -0.06, 0.16), (0, -0.01, -0.16), (0, -0.08, -0.50), (0, -0.19, -0.82), (0, -0.16, -1.13), (0, 0.04, -1.36),
              (0, 0.33, -1.36), (0, 0.51, -1.13), (0, 0.43, -0.88), (0, 0.22, -0.85), (0, 0.13, -1.00), (0, 0.23, -1.12)],
             [(0, 0.15, 0.15, 0.15), (0.06, 0.155, 0.155, 0.165), (0.14, 0.215, 0.19, 0.26), (0.23, 0.275, 0.21, 0.38), (0.31, 0.25, 0.20, 0.35), (0.38, 0.18, 0.165, 0.22), (0.46, 0.145, 0.14, 0.15),
              (0.60, 0.112, 0.112, 0.112), (0.76, 0.078, 0.078, 0.078), (0.90, 0.050, 0.050, 0.050), (1, 0.028, 0.028, 0.028)])
    hip = 0.40
    ringsA, ringsB = np.linspace(0.02, hip, 10), np.concatenate([[hip], hip + (1 - hip) * (1 - (1 - np.linspace(0, 1, 15)[1:]) ** 1.12)])
    crest = []

    def rows(e):
        out = [e[0]]
        for a, z in zip(e, e[1:]):
            crest.append((a + (z - a) * 0.40, a + (z - a) * 0.72))
            out += [crest[-1][0], crest[-1][1], z]
        return out
    tA, tB = rows(ringsA), rows(ringsB)
    onring = lambda t: any(p - 1e-6 <= t <= q + 1e-6 for p, q in crest)

    def armour(corner, k):
        def grow(t, a):
            if not onring(t):
                return 0.97
            edge = abs((a - 90 + corner / 2) % corner - corner / 2) < 1
            return 1.045 + (k if edge else 0.0)
        return grow
    gA = skin_of(b, tA, 12, armour(60, 0.10), close=(True, False))
    gB = skin_of(b, tB, 8, armour(90, 0.11), off=90, close=(False, True))
    ringed = byface(lambda v, a: np.where(np.array([onring(t) for t in a[:, 0]]), 1, -1))
    belly = lambda v, a: -a[:, 2] - np.interp(a[:, 0], [0, 0.10, 0.30, 0.36, 0.42], [0.60, 0.62, 0.68, 0.95, 1.2])
    n = 1 + 3 * np.array([0, 5, 9])
    chain(f, gA, [0, n[1], n[2]], ["SpineV1_0", "SpineV1_1"], skin, [("", pale, ringed), ("", pale, belly)])
    m = 3 * np.array([0, 4, 8, 14])
    chain(f, gB, [m[0], m[1], m[2], m[3] + 1], ["SpineV1_2", "SpineV1_3", "SpineV1_4"], [skin, skin, mix(skin, dark, 0.3)], [("", pale, ringed)])
    f.add("SpineV1_2", gB.plug(0, 0.08), skin)
    # the head
    d = melt(0.10, f_ell((0, 0.10, 1.16), (0.165, 0.25, 0.185)), twin(f_ell, (0.075, 0.07, 1.05), (0.10, 0.165, 0.125)), f_rod([(0, 0.26, 1.13), (0, 0.55, 1.055), (0, 0.80, 1.015)], [0.105, 0.062, 0.058]),
             f_ell((0, 0.83, 1.015), (0.062, 0.055, 0.082)), f_rod([(0, 0.02, 1.08), (0, -0.08, 0.88)], [0.14, 0.125]), twin(f_ell, (0.10, 0.17, 1.27), (0.055, 0.11, 0.05)))
    g = wrap(d, [(0, -0.02, 1.13), (0, 0.25, 1.12), (0, 0.55, 1.055), (0, 0.82, 1.012)], 11, 11, caps=(2, 2))
    under = lambda v, a: np.interp(v[:, 1], [-0.2, 0.1, 0.35, 0.9], [0.86, 0.99, 1.02, 0.965]) - v[:, 2]
    snoutband = lambda v, a: 0.018 - np.abs(v[:, 1] - 0.52)
    lay(f, "Head", g.geo(), skin, [("", dark, snoutband), ("", pale, under)])
    crown = []
    base = V(0, -0.03, 1.33)
    for q in range(5):
        a = TAU * q / 5 + math.pi / 2
        o = V(math.cos(a), math.sin(a), 0)
        crown.append(thorn(base + o * 0.052 + V(0, 0, 0.035), o * 0.8 + V(0, 0, 1), 0.036, 0.0, 6, tip=base + o * 0.150 + V(0, 0, 0.165)))
    f.add("Head", join(tube([(0, 0.0, 1.26), (0, -0.02, 1.33), (0, -0.03, 1.385)], [0.11, 0.068, 0.078], 8), *crown), dark)
    f.add("Head", both(join(thorn((0.10, 0.16, 1.30), (0.45, 0.1, 1), 0.034, 0.10, 5), thorn((0.155, 0.02, 1.03), (1, -0.2, -0.3), 0.03, 0.07, 5))), dark)
    f.add("Head", ell((0, 0.872, 1.012), (0.03, 0.02, 0.05), 8, 5), dark)
    peeper(f, (0.136, 0.200, 1.185), (1, 0.34, 0.06), 0.098, (255, 214, 70), ("round", 33), look=(-0.10, 0.04), lid=0.30, lid_rgb=pale, low=0.12, lidpart="Head", seg=14)
    # fins
    e = lambda t: b.pt(t, 90, 0.92)
    rays = [(e(t), b.pt(t, 90) + b.up(t) * ln + b.back(t) * bk) for t, ln, bk in zip(np.linspace(0.262, 0.385, 8), [0.18, 0.28, 0.34, 0.365, 0.36, 0.32, 0.25, 0.14], np.linspace(-0.13, 0.13, 8))]
    inner, outer = fin(rays, (1, 0, 0), th=0.03, notch=0.93, split=0.74)
    f.add("Fin_dorsal", inner, pale), f.add("Fin_dorsal", outer, dark)
    ear = fan((0.135, -0.06, 1.05), (0.42, -1, 0), (0, 0, 1), np.linspace(-52, 58, 5), [0.14, 0.195, 0.215, 0.20, 0.15], width=0.12, th=0.022, vs=2, notch=0.92)
    f.add("Fin_pectoral_R", ear, pale), f.add("Fin_pectoral_L", ear.mirror(), pale)


@fish("Crab", "Uncommon", view="front", cam=-24, tilt=26)
def crab(f):
    """A red rock crab: a wide fan of a shell with a toothed rim, black claw tips, eight walking legs."""
    red, pale, ink = (220, 50, 40), (255, 145, 120), (40, 20, 20)
    half = [(0, 0.47), (0.13, 0.475), (0.30, 0.47), (0.50, 0.43), (0.70, 0.32), (0.86, 0.15), (0.92, -0.04), (0.80, -0.23), (0.58, -0.42), (0.32, -0.53), (0, -0.55)]
    P = spline(sym(half), 42)
    out = P.copy()
    teeth = [i for i in range(42) if P[i, 1] > -0.02 and abs(P[i, 0]) > 0.24]
    for i in teeth:
        out[i] = P[i] * (1.045 if i % 2 else 0.955)
    for i in range(42):  # the brow between the eyes: three small teeth
        if P[i, 1] > 0.3 and abs(P[i, 0]) < 0.11:
            out[i, 1] += 0.035 if i % 2 == 0 else 0.0
    g2 = lambda x, y, cx, cy, sx, sy: np.exp(-((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)

    def lobes(x, y, q, sg):
        x = np.abs(x)
        if sg < 0:
            return x * 0
        return 0.055 * g2(x, y, 0.15, 0.20, 0.14, 0.13) + 0.045 * g2(x, y, 0.0, -0.12, 0.2, 0.12) + 0.06 * g2(x, y, 0.52, 0.02, 0.2, 0.22) + 0.03 * g2(x, y, 0, -0.38, 0.22, 0.1) - 0.04 * g2(x, y, 0.27, -0.03, 0.05, 0.25)
    dome_ = [(q, 0.335 * (1 - q ** 2.5) + 0.02) for q in (0.0, 0.22, 0.45, 0.68, 0.87, 1.0)]
    belly = [(1.0, 0.0), (0.82, -0.115), (0, -0.21)]
    shell = pebble(out, (0, -0.02), dome_, [(1.0, -0.01)], lobes)
    f.add("Head", shell, red)
    low = pebble(out, (0, -0.02), [(1.0, 0.0)], belly)
    f.add("Head_belly", low, pale)
    rim = lambda v: v
    spots = []
    on = lambda x, y: V(x, y, 0.336 * (1 - (math.hypot(x / 0.92, (y + 0.02) / 0.5)) ** 2.5) + 0.02 + float(lobes(np.array([x]), np.array([y]), 0, 1)[0]))
    for x, y, r in ((0.15, 0.27, 0.030), (0.10, 0.13, 0.022), (0.30, 0.22, 0.026), (0.42, 0.15, 0.034), (0.55, 0.05, 0.040), (0.46, -0.04, 0.026), (0.66, -0.02, 0.026), (0.52, -0.18, 0.030), (0.33, -0.26, 0.024), (0.62, 0.17, 0.024)):
        e = 0.02
        n = unit(np.cross(on(x + e, y) - on(x - e, y), on(x, y + e) - on(x, y - e)))
        spots.append(stud(on(x, y) + n * 0.004, n, r, 0.28, 6, 0.45))
    f.add("Head_belly", both(join(*spots)), pale)
    # mouthparts under the brow
    jaw = join(ell((0.085, 0.42, -0.075), (0.075, 0.06, 0.10), 6, 5), ell((0.20, 0.40, -0.06), (0.055, 0.05, 0.085), 5, 5))
    f.add("Head_belly", both(jaw), pale)
    f.add("Head", both(shank([(0.055, 0.46, 0.05), (0.08, 0.56, 0.09), (0.05, 0.63, 0.17)], [0.018, 0.014, 0.006], 5, 4)), red)
    # eyes on short stalks, out of their notches
    f.add("Head", both(shank([(0.195, 0.40, 0.08), (0.205, 0.50, 0.15), (0.215, 0.535, 0.225)], [0.06, 0.055, 0.062], 5, 8)), red)
    peeper(f, (0.215, 0.545, 0.255), (0.22, 1, 0.28), 0.098, (255, 190, 60), ("round", 36), bulge=0.95, look=(-0.05, 0.0), iris_deg=72)
    f.add("Head", both(cap_((0, -0.6, 0.35), 0.099, 100, 0, 9, 2).xf(T(0.215, 0.545, 0.255))), red)
    # the big front limbs
    for s in (1, -1):
        up = 0.10 if s > 0 else -0.02
        wrist = V(s * 1.06, 0.66, 0.05 + up * 0.6)
        arm = join(shank([(s * 0.66, 0.26, -0.03), (s * 0.90, 0.42, 0.03 + up * 0.3), (s * 1.02, 0.56, 0.05 + up * 0.5)], [0.10, 0.125, 0.115], 5, 8), ell(wrist + V(0, -0.02, 0), 0.128, 8, 6))
        tip = V(s * 0.52, 1.18, -0.06 + up)
        M = along(wrist, tip) @ R("x", -14 * s)
        hand, tips = chela(M, 0.80 if s > 0 else 0.74, 0.225 if s > 0 else 0.205, 0.145, 0.55 if s > 0 else 0.25, 0.60, 8)
        f.add("Claw", join(arm, hand), red), f.add("Claw", tips, ink)
    for k, (y, ky, ty, ln) in enumerate(((0.16, 0.30, 0.34, 1.0), (0.00, 0.02, 0.00, 1.06), (-0.16, -0.27, -0.36, 1.02), (-0.30, -0.52, -0.70, 0.90))):
        x0 = [0.74, 0.76, 0.70, 0.55][k]
        pts = [(x0, y, -0.03), (x0 + 0.36 * ln, ky, 0.19), (x0 + 0.56 * ln, (ky + ty) / 2, 0.10), (x0 + 0.76 * ln, ty * 0.98, -0.18), (x0 + 0.84 * ln, ty, -0.46)]
        leg = shank(pts, [0.078, 0.082, 0.062, 0.046, 0.008], 7, 6, side=(0, 1, 0))
        f.add(f"Leg{k + 1}_0", leg, red), f.add(f"Leg{k + 5}_0", leg.mirror(), red)


@fish("Starfish", "Uncommon", view="top", cam=-28, tilt=52)
def starfish(f):
    """A knobbly red-pink sea star on the sand: five supple arms, a net of pale knobs, eyespots at the arm tips."""
    pink, pale, deep = (255, 110, 150), (255, 205, 215), (200, 60, 100)
    ln = [1.10, 1.06, 1.02, 1.05, 1.08]
    paths = []
    for i in range(5):
        a = 90 - 72 * i
        to, side, d = plan(a)
        bend = [0.16, -0.14, 0.12, -0.16, 0.15][i]
        lift = [0.02, 0.16, 0.0, 0.05, 0.13][i]
        paths.append(curve(to([(0.0, 0.03, 0), (0.35 * ln[i], 0.01, bend * 0.12), (0.7 * ln[i], -0.02, bend * 0.55), (ln[i], 0.0 + lift * 0.9, bend * 1.25)]), 14))
    rr = np.interp(np.linspace(0, 1, 14), [0, 0.2, 0.5, 0.8, 1], [0.27, 0.225, 0.165, 0.115, 0.072])
    flat_ = np.diag([1, 1, 1 / 0.74])
    rods = [f_rod(p @ flat_, rr) for p in paths]
    puff = f_ell((0, 0, 0.03), (0.40, 0.40, 0.30))
    star_ = lambda p: melt(0.16, puff, *rods)(p @ flat_)
    floor_ = lambda p: np.where(p[..., 2] < 0.6, p[..., 2] + 0.105, 1.0)  # (flat underneath, but the tips may lift)

    def d(p):
        a, r = star_(p), np.linalg.norm(p[..., :2], axis=-1)
        b_ = -(p[..., 2] + 0.10 - np.maximum(r - 0.55, 0) * 0.22)
        h = np.maximum(0.05 - np.abs(a - b_), 0) / 0.05
        return np.maximum(a, b_) + h * h * 0.0125
    # the middle, out to where the arms begin
    ang = np.linspace(0, TAU, 40, endpoint=False)
    edge = lambda q: next((r - 0.012 for r in np.linspace(0.2, 0.62, 85) if d(np.array([[math.cos(q) * r, math.sin(q) * r, -0.015]]))[0] > 0), 0.62)
    near = lambda q: np.array([min(edge(x), 0.50) for x in q])
    P = np.stack([np.cos(ang) * near(ang), np.sin(ang) * near(ang)], 1)
    v = [np.column_stack([P * q, np.full(40, 0.6)]) for q in (0, 0.3, 0.62, 0.88, 1.0)]
    X = np.concatenate(v)
    lo, hi = np.full(len(X), -0.02), np.full(len(X), 0.6)
    for _ in range(18):
        mid = (lo + hi) / 2
        inn = d(np.column_stack([X[:, :2], mid])) < 0
        lo, hi = np.where(inn, mid, lo), np.where(inn, hi, mid)
    X[:, 2] = lo
    f.add("Head", Geo(X, slope(d, X), grid_faces(5, 40, True)), pink)
    under = pebble(P * 0.86, (0, 0), [(1, -0.095)], [(1, -0.10), (0, -0.095)])
    f.add("Head", under, pink)
    knobs, seen = {i: [] for i in range(-1, 5)}, []
    up_ = V(0, 0, 1)

    def knob(i, x, y, r):
        lo, hi = -0.02, 0.8
        for _ in range(16):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if d(np.array([[x, y, mid]]))[0] < 0 else (lo, mid)
        p = V(x, y, lo)
        n = slope(d, p[None])[0]
        if n[2] > 0.15 and all(np.linalg.norm(p - o) > 0.075 for o in seen):
            seen.append(p)
            knobs[i].append(stud(p, n, r, 0.55, 6))
    for i, p in enumerate(paths):
        ax = Arm(p, [(0, 0.2), (1, 0.05)], plan(90 - 72 * i)[1], 24)
        g = wrap(d, p[3:], 11, 9, side=plan(90 - 72 * i)[1], caps=(1, 3), rmax=0.6)
        for k_, dip in ((0, 0.05), (1, 0.05), (2, 0.022)):  # the first rows dive into the middle
            g.P[k_] -= g.N[k_] * dip
        lay(f, f"Arm{i + 1}_0", g.geo(1), pink)
        for j, u in enumerate(np.linspace(0.16, 0.93, 9)):
            w = float(np.interp(u, np.linspace(0, 1, 14), rr))
            q, s = [np.array([np.interp(u, ax.t, z[:, k]) for k in range(3)]) for z in (ax.P, ax.s)]
            knob(i if u > 0.33 else -1, q[0], q[1], 0.040 - 0.014 * u)
            if j % 2 == 0 or u > 0.3:
                for sg in (1, -1):
                    qq = q + s * sg * w * 0.62 + ax.d[min(int(u * 23), 23)] * 0.045
                    knob(i if u > 0.33 else -1, qq[0], qq[1], 0.031 - 0.010 * u)
        # tube feet along the edge
        feet = []
        for u in np.linspace(0.36, 0.95, 9):
            w = float(np.interp(u, np.linspace(0, 1, 14), rr))
            q, s = [np.array([np.interp(u, ax.t, z[:, k]) for k in range(3)]) for z in (ax.P, ax.s)]
            for sg in (1, -1):
                pp, nn = settle(d, (q + s * sg * w * 0.95 + V(0, 0, -0.045))[None])
                feet.append(thorn(pp[0] - nn[0] * 0.012, nn[0] + s * sg * 0.4 + V(0, 0, -0.25), 0.026, 0.055, 4))
        f.add(f"Arm{i + 1}_0", join(*feet), deep)
    for a in np.arange(5) * 72 + 126:
        knob(-1, math.cos(rad(a)) * 0.20, math.sin(rad(a)) * 0.20, 0.034)
    for i in range(5):
        f.add(f"Arm{i + 1}_0", join(*knobs[i]), pale)
    f.add("Head", join(*knobs[-1]), pale)
    x, y = 0.10 * math.cos(rad(54)), 0.10 * math.sin(rad(54))  # the sieve plate every sea star has beside its middle
    p, n = settle(d, np.array([[x, y, 0.3]]))
    f.add("Head", stud(p[0], n[0], 0.05, 0.35, 9), deep)
    tips = []
    for i in (0, 1, 4):  # the red eyespot a star has at the end of every arm (the two behind stay arm colour: the eyes say which way is ahead)
        p = paths[i]
        o = unit(p[-1] - p[-2])
        q = p[-1] + o * 0.010 + V(0, 0, 0.04)
        q, n = settle(d, q[None])
        tips.append(ell(q[0] - n[0] * 0.008, 0.034, 7, 5))
    f.add("Eye", join(*tips), (120, 16, 44))


@fish("Octopus", "Rare", view="front", cam=-22, tilt=12)
def octopus(f):
    """The common octopus, calm and clever: a big soft mantle leaning back, raised eyes with lying pupils, eight arms with cup suckers."""
    skin, pale, white = (150, 70, 205), (220, 160, 255), (255, 255, 255)
    tilt_ = R("x", 24)
    d = melt(0.20, f_ell((0, -0.30, 0.86), (0.50, 0.50, 0.64), tilt_), f_ell((0, 0.06, 0.30), (0.33, 0.32, 0.32)), twin(f_ell, (0.235, 0.17, 0.50), (0.145, 0.15, 0.15)), f_ell((0, 0.02, 0.02), (0.50, 0.50, 0.17)))
    g = wrap(d, [(0, -0.42, 1.12), (0, -0.24, 0.75), (0, 0.02, 0.35), (0, 0.03, 0.0)], 11, 16, caps=(3, 1), rmax=1.4)
    lay(f, "Head", g.geo(), skin)
    rng = random.Random(8)
    spots, put = [], []
    for _ in range(400):
        a, z = rng.uniform(0, TAU), rng.uniform(0.62, 1.5)
        q = V(math.cos(a) * 0.5, -0.30 + math.sin(a) * 0.5, z)
        p, n = settle(d, q[None])
        r = rng.choice([0.070, 0.052, 0.036, 0.028])
        if len(put) < 22 and p[0][2] > 0.62 and all(np.linalg.norm(p[0] - o) > (r + s) * 1.45 for o, s in put) and np.linalg.norm(p[0] - V(0.235, 0.17, 0.5)) > 0.28 and np.linalg.norm(p[0] - V(-0.235, 0.17, 0.5)) > 0.28:
            put.append((p[0], r))
            spots.append(sticker(d, p[0], r, 9, rng.uniform(1.0, 1.3), rng.uniform(0, 180), 0.007))
    f.add("Head", join(*spots), pale)
    f.add("Head", shank([(0.20, 0.22, 0.20), (0.25, 0.36, 0.20), (0.27, 0.46, 0.25)], [0.085, 0.07, 0.055], 5, 8), pale)  # the siphon
    peeper(f, (0.285, 0.265, 0.545), (0.60, 0.95, 0.12), 0.135, (255, 196, 60), ("bar", 44, 0.42), bulge=0.80, look=(-0.10, 0.02), lid=0.27, lid_rgb=skin, low=0.12, tilt=-5, iris_deg=66)
    shapes = {  # (r, z, sideways)
        62: ([(0.16, 0.06), (0.42, 0.02), (0.68, -0.12), (0.88, -0.19)] + curl((1.04, 0.07), 0.27, 0.055, -80, 1.30), 1),
        20: ([(0.16, 0.06), (0.46, 0.02), (0.78, -0.12), (1.02, -0.18)] + curl((1.24, 0.14), 0.33, 0.06, -82, 1.42), 1),
        -22: ([(0.16, 0.05), (0.5, 0.0), (0.86, -0.15, -0.05), (1.16, -0.19, -0.16), (1.40, -0.10, -0.30), (1.50, 0.04, -0.46)], 0),
        -64: ([(0.16, 0.05), (0.5, 0.0), (0.84, -0.15, 0.06), (1.10, -0.19, 0.18), (1.28, -0.12, 0.34), (1.32, 0.0, 0.50)], 0)}
    for k, (deg, (pts, curls)) in enumerate(shapes.items()):
        for s in (1, -1):
            a = deg if s > 0 else 180 - deg
            to, side, _ = plan(a)
            wob = 1.0 if s > 0 else 0.93
            p = to([(q[0] * (1 if i < 2 else wob), q[1], (q[2] if len(q) > 2 else 0) * s) for i, q in enumerate(pts)])
            nm = f"Arm{k * 2 + (1 if s > 0 else 2)}"
            arm = Arm(p, [(0, 0.185), (0.2, 0.15), (0.45, 0.105), (0.7, 0.066), (0.88, 0.040), (1, 0.016)], side, 20 if curls else 11, 1.45 if curls else 1.0)
            G = arm.grid(8 if curls else 7)
            if curls:
                chain(f, G, [0, 8, len(G.P) - 1], [nm + "_0", nm + "_1"], skin)
            else:
                chain(f, G, [0, len(G.P) - 1], [nm + "_0"], skin)
            tc = arm.t[8] if curls else 2
            for t, q in arm.suckers(tc if curls else 0.45, 0.95, k=0.44, gap=2.9, least=0.019, seg=5, h=0.45):
                f.add(nm + ("_1" if curls else "_0"), q, pale)


def ray_at(d, c, far=1.5):
    """the skin of a distance field seen from a point inside: at(azimuth, elevation) -> (point, normal); 0 = ahead, 90 = right"""
    c = np.asarray(c, float)

    def at(az, el):
        w = V(math.sin(rad(az)) * math.cos(rad(el)), math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el)))
        q = np.linspace(0, far, 120)
        out = np.argmax(d(c + w * q[:, None]) > 0)
        lo, hi = q[max(out - 1, 0)], q[max(out, 1)]
        for _ in range(12):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if d((c + w * mid)[None])[0] > 0 else (mid, hi)
        p = c + w * lo
        return p, slope(d, p[None])[0]
    return at


def foil(lead, trail, thick, cols=9, rows=11, rise=None):
    """a flipper between a leading and a trailing edge: (Grid, at(u, v) on its upper face)"""
    A, B = curve(lead, 80), curve(trail, 80)
    q = np.linspace(0, 1, 80)
    get = lambda P, u: np.array([np.interp(u, q, P[:, k]) for k in range(3)])
    th = lambda u: float(np.interp(u, np.linspace(0, 1, len(thick)), thick))
    prof = lambda v: math.sqrt(max(v, 0)) * (1 - v) ** 0.75 * 1.9
    side = 1 if get(A, 0.5)[0] > 0 else -1

    def up(u):
        d = get(A, min(u + 0.02, 1)) + get(B, min(u + 0.02, 1)) - get(A, max(u - 0.02, 0)) - get(B, max(u - 0.02, 0))
        n = unit(np.cross(d, get(A, u) - get(B, u) + V(0, 1e-4, 0)))
        return n if n[2] > 0 else -n

    def pt(u, v, sg):
        return get(A, u) * (1 - v) + get(B, u) * v + up(u) * th(u) * prof(v) * sg
    half = cols // 2
    vs = [(x, 1) for x in np.linspace(0, 1, half + 1) ** 1.25] + [(x, -1) for x in np.linspace(1, 0, cols - half + 1)[1:-1] ** 1.25]
    us = np.linspace(0, 1, rows)
    P = np.array([[pt(u, v, sg) for v, sg in vs] for u in us])
    tip = (get(A, 1) + get(B, 1)) / 2
    P = np.concatenate([P, np.repeat(tip[None, None], len(vs), 1)])
    C = np.array([(get(A, u) + get(B, u)) / 2 for u in us] + [tip])
    AA = np.array([[(u, v, sg) for v, sg in vs] for u in list(us) + [1.0]])
    N = smooth(P.reshape(-1, 3), grid_faces(len(P), len(vs), True), np.repeat(C, len(vs), 0)).reshape(P.shape)

    def at(u, v):
        p, e = pt(u, v, 1), 0.02
        n = unit(np.cross(pt(min(u + e, 1), v, 1) - pt(max(u - e, 0), v, 1), pt(u, min(v + e, 0.99), 1) - pt(u, max(v - e, 0.01), 1)))
        return p, n if n[2] > 0 else -n
    return Grid(P, N, AA, C), at


def tiles_on(at, bands, u0, u1, gap=0.012, lift=0.012, crown=1.3):
    """scales on a flipper: bands = (v from, v to, how many along, shift); returns [(u, plate)]"""
    out = []
    for v0, v1, n, sh in bands:
        e = np.linspace(u0, u1, n + 1)
        for a, b in zip(e, e[1:]):
            a, b = a + gap, b - gap
            a2, b2 = a + sh * (b - a), b + sh * (b - a)
            if b2 > 0.985:
                b2 = 0.985
            out.append(((a + b) / 2, plate(at, [(a, v0), (b, v0), (b2, v1), (a2, v1)], lift, 0.2, crown)))
    return out


@fish("Sea Turtle", "Rare", view="side", cam=-40, tilt=34)
def turtle(f):
    """A green sea turtle: a teardrop shell with its thirteen big scutes and a ring of small ones, scaled flippers like wings."""
    green, pale, brown = (60, 140, 70), (175, 205, 125), (110, 80, 40)
    scale_, cream = mix(green, brown, 0.42), (244, 236, 190)
    half = [(0, 0.93), (0.22, 0.90), (0.50, 0.78), (0.72, 0.50), (0.78, 0.12), (0.70, -0.30), (0.50, -0.70), (0.26, -0.97), (0, -1.08)]
    O = spline(sym(half), 34)
    fine = spline(sym(half), 360)
    fa, fr = np.arctan2(fine[:, 1], fine[:, 0]), np.linalg.norm(fine, axis=1)
    o = np.argsort(fa)
    rim = lambda a: float(np.interp(a, fa[o], fr[o], period=TAU))

    def z(x, y):
        q = math.hypot(x, y) / max(rim(math.atan2(y, x)), 1e-6)
        return 0.05 + 0.44 * (1 - min(q, 1.0) ** 2.15) + 0.025 * math.exp(-(x / 0.07) ** 2) * (1 - min(q, 1))

    def at(x, y, e=0.012):
        n = V(-(z(x + e, y) - z(x - e, y)) / 2 / e, -(z(x, y + e) - z(x, y - e)) / 2 / e, 1)
        return V(x, y, z(x, y)), unit(n)
    top = pebble(O, (0, 0), [(q, 0.05 + 0.44 * (1 - q ** 2.15)) for q in (0, 0.4, 0.72, 0.92, 1.0)], [(1.0, 0.03)])
    f.add("Head", top, pale)
    f.add("Head_belly", pebble(O * 0.985, (0, 0), [(1.0, 0.035)], [(1.0, 0.03), (0.85, -0.075), (0, -0.14)]), cream)
    scutes, rays = [], []

    def scute(poly, c0=None, lift=0.026, streaks=True, sub=2):
        scutes.append(plate(at, poly, lift, 0.13, 1.6, sub))
        if streaks:
            q = np.asarray(poly, float)
            c = q.mean(0)
            p0, n0 = at(*c)
            for i in range(len(q)):
                for w, ln in ((0.0, 0.74), (0.5, 0.60)):
                    e = q[i] + (q[(i + 1) % len(q)] - q[i]) * w
                    pe, ne = at(*(c + (e - c) * ln))
                    pm = p0 + n0 * (lift * 1.6 + 0.005)
                    pe = pe + ne * (lift * (1.6 - 0.6 * ln / 0.87) + 0.007)
                    s = unit(np.cross(n0, pe - pm)) * 0.018
                    s1 = s * 0.35
                    rays.append(Geo([pm, pe + s, pe - s], [n0, ne, ne], [(0, 1, 2)]))
    yb = [0.75, 0.43, 0.08, -0.30, -0.64, -0.90]
    wide = [0.17, 0.155, 0.16, 0.155, 0.12, 0.07]
    ym = [(a + b) / 2 for a, b in zip(yb, yb[1:])]
    wm = [0.25, 0.255, 0.25, 0.21, 0.15]
    g_ = 0.011
    for i in range(5):
        a, b_, m, w0, w1, wm_ = yb[i] - g_, yb[i + 1] + g_, ym[i], wide[i] - g_, wide[i + 1] - g_, wm[i] - g_
        scute([(w0, a), (wm_, m), (w1, b_), (-w1, b_), (-wm_, m), (-w0, a)])
    ring = lambda deg, q: (math.cos(rad(deg)) * rim(rad(deg)) * q, math.sin(rad(deg)) * rim(rad(deg)) * q)
    degs = [68, 28, -14, -48, -72]
    for i in range(4):
        n = V(0, 0, 0)
        poly = [(wm[i] + g_, ym[i] - g_), (wide[i + 1] + g_ * 1.6, yb[i + 1]), (wm[i + 1] + g_, ym[i + 1] + g_), ring(degs[i + 1] + 1.4, 0.80), ring((degs[i] + degs[i + 1]) / 2, 0.80), ring(degs[i] - 1.4, 0.80)]
        for s in (1, -1):
            scute([(x * s, y) for x, y in poly])
    e = np.linspace(90, -90, 12)
    for a, b_ in zip(e, e[1:]):
        for s in (1, -1):
            q = [ring(a - 1.3, 0.835), ring(b_ + 1.3, 0.835), ring(b_ + 1.3, 1.0), ring(a - 1.3, 1.0)]
            scute([(x * s, y) for x, y in q], lift=0.018, streaks=False, sub=1)
    f.add("Head", join(*scutes), green), f.add("Head", join(*rays), brown)
    # head and neck
    d = melt(0.12, f_ell((0, 1.30, 0.155), (0.195, 0.25, 0.185)), f_ell((0, 1.49, 0.115), (0.115, 0.12, 0.115)), f_rod([(0, 0.70, 0.04), (0, 1.12, 0.08)], [0.21, 0.165]), twin(f_ell, (0.09, 1.30, 0.07), (0.10, 0.17, 0.11)))
    g = wrap(d, [(0, 0.78, 0.05), (0, 1.10, 0.09), (0, 1.32, 0.14), (0, 1.52, 0.115)], 12, 12, caps=(1, 2))
    lay(f, "Head", g.geo(), pale)
    ha = ray_at(d, (0, 1.30, 0.14))
    caps_ = [plate(ha, q, 0.010, 0.16, 1.2, 1) for q in ([(-13, 34), (0, 24), (13, 34), (16, 58), (0, 66), (-16, 58)], [(-28, 82), (28, 82), (152, 74), (180, 66), (208, 74)])]
    for s in (1, -1):
        for q in ([(4, 9), (4, 20), (17, 30), (24, 14)], [(22, 36), (34, 52), (62, 58), (62, 40), (40, 30)], [(68, 40), (68, 60), (112, 62), (118, 44)], [(98, 18), (98, 36), (124, 38), (128, 18)], [(98, -4), (98, 13), (126, 13), (126, -4)],
                  [(132, 20), (130, 44), (152, 50), (154, 24)], [(131, -2), (132, 14), (154, 18), (152, 0)], [(98, -24), (98, -9), (124, -9), (122, -24)]):
            caps_.append(plate(ha, [(x * s, y) for x, y in q], 0.010, 0.18, 1.2, 1))
    f.add("Head_scale", join(*caps_), scale_)
    mouth = [ha(a, el)[0] + ha(a, el)[1] * 0.004 for a, el in ((-82, -13), (-55, -15), (-25, -9), (0, -14), (25, -9), (55, -15), (82, -13))]
    f.add("Head", wire(curve(mouth, 13), 0.011, 4), brown)
    f.add("Head", both(ell((0.03, 1.598, 0.165), 0.012, 6, 4)), brown)
    peeper(f, (0.145, 1.385, 0.200), (1, 0.62, 0.16), 0.084, (96, 66, 30), ("round", 38), look=(0.0, 0.0), lid=0.10, lid_rgb=pale, low=0.10, bulge=0.8, iris_deg=66)
    # flippers
    L = [(0.46, 0.66, 0.00), (0.86, 0.84, 0.03), (1.30, 0.76, 0.05), (1.72, 0.36, -0.02), (2.00, -0.16, -0.13)]
    B = [(0.52, 0.20, 0.00), (0.88, 0.27, 0.02), (1.20, 0.20, 0.03), (1.55, -0.02, -0.04), (1.96, -0.22, -0.14)]
    G, at2 = foil(L, B, [0.085, 0.075, 0.055, 0.035, 0.018], 8, 11)
    H, at3 = foil([(0.38, -0.60, 0.0), (0.66, -0.72, 0.0), (0.92, -0.98, -0.04), (0.98, -1.24, -0.08)], [(0.24, -0.82, 0.0), (0.42, -1.00, 0.0), (0.62, -1.20, -0.04), (0.90, -1.32, -0.08)], [0.06, 0.055, 0.04, 0.018], 7, 6)
    fs = tiles_on(at2, [(0.05, 0.36, 8, 0.12), (0.42, 0.66, 8, 0.12), (0.72, 0.92, 9, 0.0)], 0.12, 1.0, 0.007)
    rs = tiles_on(at3, [(0.08, 0.44, 4, 0.1), (0.54, 0.88, 4, 0.0)], 0.12, 1.0, 0.015)
    for s in (1, -1):
        m = (lambda g: g) if s > 0 else (lambda g: g.mirror())
        for k, (a, b_) in enumerate(((0, 5), (5, 11))):
            q = [G.geo(a, b_)] + ([G.plug(5, 0.05)] if k else [])
            nm = f"Flip{1 if s > 0 else 2}_{k}"
            f.add(nm, m(join(*q)), pale)
            f.add(nm, m(join(*[p for u, p in fs if (u > 0.5) == (k == 1)])), scale_)
        nm = f"Flip{3 if s > 0 else 4}_0"
        f.add(nm, m(H.geo()), pale), f.add(nm, m(join(*[p for _, p in rs])), scale_)
    f.add("Head", shank([(0, -0.95, 0.0), (0, -1.12, -0.02), (0, -1.24, -0.04)], [0.07, 0.045, 0.008], 4, 6), pale)


def frill(path, wide, waves, amp, n=22, side=(1, 0, 0), turn=0.0, across=4, phase=0.0, th=0.010):
    """a ruffled ribbon that hangs along a path; returns rows of points to cut: fn(row0, row1) -> two-sided Geo"""
    P = curve(path, 200)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    t = np.linspace(0, 1, n)
    P = np.stack([np.interp(t * L[-1], L, P[:, k]) for k in range(3)], 1)
    d_, s_, u_ = frames(P, side=side)
    w = np.interp(t, *zip(*wide))
    a = rad(turn) + t * rad(70)
    S1 = s_ * np.cos(a)[:, None] + u_ * np.sin(a)[:, None]
    U1 = np.cross(d_, S1)
    vs = np.linspace(-1, 1, across + 1)
    X = np.array([[P[i] + S1[i] * v * w[i] * (1 - 0.12 * abs(v)) + U1[i] * math.sin(TAU * waves * t[i] + phase + (1.4 if v < 0 else 0)) * abs(v) ** 1.4 * amp * min(1, w[i] / 0.08) for v in vs] for i in range(n)])

    def part(i0, i1):
        v = X[i0:i1 + 1].reshape(-1, 3)
        fs = grid_faces(i1 - i0 + 1, across + 1, False)
        return two(Skin(v, smooth(v, fs), fs, np.zeros_like(v)), th)
    return part


def bell(prof, n, wave=None, start=0.0):
    """a jelly's bell turned round z: prof = (radius, height) from the top down; wave(angle, row 0..1) -> (radius factor, height)"""
    a = np.linspace(0, TAU, n, endpoint=False) + start
    m = len(prof)
    X = []
    for i, (r, z) in enumerate(prof):
        k, dz = zip(*[(wave(q, i / (m - 1)) if wave else (1, 0)) for q in a])
        X.append(np.stack([np.cos(a) * r * np.array(k), np.sin(a) * r * np.array(k), z + np.array(dz)], 1))
    v = np.concatenate(X)
    fs = grid_faces(m, n, True)
    mid = np.zeros_like(v) + V(0, 0, prof[-1][1])
    return Skin(v, smooth(v, fs, mid), fs, np.zeros_like(v))


def arcs(prof, n):
    """n points evenly along a smooth profile"""
    P = curve([(r, 0, z) for r, z in prof], 200)[:, [0, 2]]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n)
    return [(max(float(np.interp(x, s, P[:, 0])), 0.0), float(np.interp(x, s, P[:, 1]))) for x in q]


@fish("Jellyfish", "Rare", view="front", cam=-20, tilt=10)
def jellyfish(f):
    """A sea nettle: a round see-through bell with compass stripes, a lappeted rim, four long frilly mouth arms and trailing threads."""
    pink, pale, white = (255, 120, 220), (255, 200, 245), (255, 255, 255)
    deep = mix(pink, (150, 20, 110), 0.45)
    P = arcs([(0, 0.80), (0.34, 0.75), (0.64, 0.55), (0.82, 0.26), (0.86, 0.02), (0.80, -0.12)], 8)
    lap = lambda a, u: (1 + 0.022 * math.cos(16 * a) * u ** 3, 0.045 * math.cos(16 * a) * max(u - 0.75, 0) * 4)
    f.add("Head", bell(P, 32, lap), pale, "t45")
    Q = arcs([(0, 0.745), (0.32, 0.69), (0.59, 0.49), (0.74, 0.22), (0.78, -0.04)], 7)
    f.add("Head_inner", bell(Q, 18), pink, "t15")
    under = bell(arcs([(0, 0.40), (0.3, 0.34), (0.55, 0.14), (0.79, -0.10)], 5), 24)
    f.add("Head_inner", Geo(under.v, -under.n, under.f), mix(pink, deep, 0.3), "")
    a16 = [TAU * (i + 0.5) / 16 for i in range(16)]
    get = lambda u: [float(np.interp(u * 7, np.arange(8), [p[k] for p in P])) for k in (0, 1)]
    marks = []
    for i, a in enumerate(a16):  # the compass: a V in every sector, joined at the crown
        for sg in (1, -1):
            us = np.arange(1, 8) / 7
            row = []
            for u in us:
                r, z_ = get(u)
                off = sg * (0.03 + 0.105 * max(u - 0.2, 0) / 0.8)
                hw = (0.018 if u < 0.2 else 0.040 * (1 - 0.55 * (u - 0.2) / 0.8)) / max(r, 0.12)
                row.append([V(math.cos(a + off + e) * (r + 0.012), math.sin(a + off + e) * (r + 0.012), z_ + 0.010) for e in (-hw, hw)])
            v = np.array(row).reshape(-1, 3)
            fs = grid_faces(len(us), 2, False)
            n = v * [1, 1, 1.1] / np.linalg.norm(v * [1, 1, 1.1], axis=1, keepdims=True)
            marks.append(Geo(v, n, fs))
    f.add("Head_stripe", join(*marks), deep)
    f.add("Head_stripe", dome((0, 0, 1), 0.80, 11, 12, 1).xf(T(0, 0, 0.008)), deep)
    rimp = [V(math.cos(a) * P[-1][0] * (lap(a, 1)[0]), math.sin(a) * P[-1][0] * (lap(a, 1)[0]), P[-1][1] + lap(a, 1)[1]) for a in np.linspace(0, TAU, 33)]
    f.add("Head_rim", wire(rimp, 0.024, 4), white)
    # the eight sense organs of the rim: real jellies see light with them; only those in front carry the Eye name
    for i in range(8):
        a = TAU * i / 8 + TAU / 32
        p = V(math.cos(a), math.sin(a), 0) * 0.835 + V(0, 0, -0.085)
        q = ell(p, 0.036, 6, 5)
        f.add("Eye" if math.sin(a) > 0.1 else "Head_stripe", q, (120, 14, 70) if math.sin(a) > 0.1 else deep)
    for i in range(4):
        a = TAU * i / 4 + TAU / 8
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        path = [o * 0.13 + V(0, 0, 0.32), o * 0.24 + V(0, 0, -0.15), o * 0.30 + s * 0.08 + V(0, 0, -0.62), o * 0.24 - s * 0.06 + V(0, 0, -1.08), o * 0.32 + s * 0.05 + V(0, 0, -1.55)]
        part = frill(path, [(0, 0.10), (0.25, 0.20), (0.55, 0.17), (0.85, 0.10), (1, 0.03)], 5.0, 0.095, 24, s, 0, 4, i * 1.3)
        for k, (i0, i1) in enumerate(((0, 8), (8, 16), (16, 23))):
            f.add(f"Arm{i + 1}_{k}", part(i0, i1), [white, white, pale][k])
    for i in range(8):
        a = TAU * (i + 0.5) / 8 + TAU / 32
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        ln = [1.95, 1.7, 1.85, 1.6, 1.9, 1.75, 1.6, 1.85][i]
        pts = [o * 0.80 + V(0, 0, -0.07)] + [o * (0.80 + 0.06 * math.sin(k * 1.1 + i)) + s * 0.10 * math.sin(k * 1.35 + i * 1.7) + V(0, 0, -0.10 - ln * k / 6) for k in range(1, 7)]
        f.add(f"Arm{i + 5}_0", wire(curve(pts, 13), np.linspace(0.028, 0.010, 13), 3), pink)


@fish("Hermit Crab", "Uncommon", view="front", cam=-34, tilt=18)
def hermit(f):
    """A hermit crab peeping out of a whorled sea snail shell: one big claw as a door, long eye stalks."""
    orange, cream, brown = (224, 112, 64), (245, 214, 168), (106, 58, 32)
    ax = unit(V(-0.62, -0.62, 0.52))
    w = V(0.05, 0.86, -0.52)
    w = unit(w - ax * (ax @ w))
    e2, e1 = -w, unit(np.cross(-w, ax))
    e1 = e1 if e1[2] < 0 else -e1
    k, rc, rt, h = 0.50, 0.40, 0.44, 1.02
    turns = np.concatenate([np.linspace(0, 1.4, 19), np.linspace(1.4, 3.1, 15)[1:]])
    deg = np.array([-150, -108, -72, -40, -8, 22, 48, 80, 125, 170])
    org = V(0.02, 0.12, 0.42) - e1 * rc + ax * h * 0.0
    P, C, A = [], [], []
    for q in turns:
        s, ph = k ** q, TAU * q
        o = e1 * math.cos(ph) + e2 * math.sin(ph)
        c = org + o * rc * s + ax * h * (1 - s)
        rib = 1 + 0.045 * math.cos(ph * 11)
        P.append([c + (o * math.cos(rad(a)) * (1.0 + 0.10 * (a == 48)) + ax * math.sin(rad(a)) * (1.0 + 0.13 * (a == 48))) * rt * s * rib for a in deg])
        C.append(c), A.append([(q, math.cos(rad(a)), math.sin(rad(a))) for a in deg])
    end = org + ax * h * (1 - k ** turns[-1] * 0.4)
    P.append([end] * len(deg)), C.append(C[-1]), A.append([(turns[-1], 1, 0)] * len(deg))
    P, C, A = np.array(P), np.array(C), np.array(A)
    fs = grid_faces(len(P), len(deg), True)
    shell = Skin(P.reshape(-1, 3), smooth(P.reshape(-1, 3), fs, np.repeat(C, len(deg), 0)), fs, A.reshape(-1, 3))
    col = lambda v, a: np.degrees(np.arctan2(a[:, 2], a[:, 1]))
    band = byface(lambda v, a: np.where((np.abs(col(v, a) - 64) < 15) | (np.abs(col(v, a) + 24) < 14), 1, -1))
    lay(f, "Head", shell, cream, [("", brown, band)])
    lip = [p for p in P[0]] + [P[0][0]]
    f.add("Head", tube(curve(lip, 15), 0.045, 5, cap=False), cream)
    inner = np.array([[C[0] + (p - C[0]) * 0.97 for p in P[0]], [C[0] + (p - C[0]) * 0.9 - w * 0.22 for p in P[0]], [C[0] - w * 0.3] * len(deg)])
    v = inner.reshape(-1, 3)
    fs = grid_faces(3, len(deg), True)
    n = smooth(v, fs)
    f.add("Head", Geo(v, n if np.sum(n @ w) > 0 else -n, fs), brown)
    # the crab
    d = melt(0.08, f_ell((0, 0.40, 0.22), (0.21, 0.30, 0.165)), f_ell((0, 0.62, 0.20), (0.155, 0.13, 0.125)), f_ell((0, 0.10, 0.28), (0.26, 0.26, 0.22)))
    f.add("Head", wrap(d, [(0, 0.0, 0.26), (0, 0.35, 0.22), (0, 0.64, 0.20)], 7, 10, caps=(1, 2)).geo(), orange)
    for s in (1, -1):
        f.add("Head", shank([(s * 0.075, 0.60, 0.27), (s * 0.095, 0.70, 0.40), (s * 0.125, 0.74, 0.55)], [0.042, 0.036, 0.046], 5, 7), orange)
        f.add("Antenna", shank([(s * 0.12, 0.69, 0.23), (s * 0.24, 0.92, 0.42), (s * 0.55, 1.02, 0.72), (s * 0.98, 0.86, 0.86)], [0.026, 0.016, 0.011, 0.005], 8, 3), brown)
        f.add("Antenna", shank([(s * 0.04, 0.72, 0.24), (s * 0.06, 0.82, 0.32), (s * 0.05, 0.86, 0.44)], [0.018, 0.012, 0.006], 4, 3), brown)
        f.add("Head", ell((s * 0.05, 0.735, 0.12), (0.042, 0.04, 0.08), 6, 5), cream)
    peeper(f, (0.13, 0.755, 0.60), (0.22, 1, 0.12), 0.088, (120, 205, 190), ("round", 36), bulge=1.0, look=(-0.06, 0.0), iris_deg=70, edge=170, seg=12)
    big = [(0.17, 0.52, 0.12), (0.40, 0.68, 0.08), (0.46, 0.84, 0.10)]
    f.add("Claw", shank(big, [0.09, 0.115, 0.12], 4, 6), orange)
    M = along((0.46, 0.80, 0.10), (0.10, 1.32, 0.0)) @ R("x", 28)
    hand, tips = chela(M, 0.74, 0.235, 0.165, 0.30, 0.5, 8)
    f.add("Claw", hand, orange), f.add("Claw", tips, cream)
    bumps = []
    for x, a in ((0.10, 60), (0.20, 100), (0.22, 45), (0.32, 75), (0.32, 115), (0.40, 95), (0.12, 125), (0.42, 55)):
        for sg in (1,):
            q = V(x, math.cos(rad(a)) * 0.160, math.sin(rad(a)) * 0.228)
            bumps.append(stud(q, (0, math.cos(rad(a)) / 0.16, math.sin(rad(a)) / 0.23), 0.026, 0.6, 5))
            q = q * [1, -1, 1]
            bumps.append(stud(q, (0, -math.cos(rad(a)) / 0.16, math.sin(rad(a)) / 0.23), 0.026, 0.6, 5))
    f.add("Claw", join(*bumps).xf(M), cream)
    f.add("Claw", shank([(-0.17, 0.52, 0.12), (-0.38, 0.70, 0.06), (-0.44, 0.84, 0.06)], [0.065, 0.075, 0.08], 5, 6), orange)
    hand, tips = chela(along((-0.44, 0.82, 0.06), (-0.20, 1.18, -0.02)) @ R("x", -20), 0.46, 0.125, 0.09, 0.4, 0.5, 6)
    f.add("Claw", hand, orange), f.add("Claw", tips, cream)
    for s in (1, -1):
        for j, (y, a, b_, c_) in enumerate((((0.46), (0.58, 0.56, 0.36), (0.90, 0.62, 0.10), (1.10, 0.74, -0.30)), ((0.32), (0.66, 0.24, 0.40), (1.02, 0.16, 0.12), (1.20, 0.18, -0.30)))):
            nm = f"Leg{(1 if s > 0 else 3) + j}"
            m = V(s, 1, 1)
            f.add(nm + "_0", shank([V(0.16, y, 0.14) * m, V(*a) * m, V(*b_) * m], [0.065, 0.082, 0.055], 5, 6), orange)
            tip = shank([V(*b_) * m, (V(*b_) * 0.45 + V(*c_) * 0.55) * m + V(s * 0.03, 0, 0.02), V(*c_) * m], [0.060, 0.045, 0.008], 6, 6)
            f.add(nm + "_1", tip, orange)


def dot_(b, t, deg, r, seg=7, lift=0.006):
    """a round marking flat on the skin of a Body"""
    p, n = b.pt(t, deg), b.nrm(t, deg)
    e1 = unit(np.cross(n, b.back(t)))
    pts = [p + n * lift * 2]
    for q in np.linspace(0, TAU, seg, endpoint=False):
        w = e1 * math.cos(q) * r + b.back(t) * math.sin(q) * r
        pts.append(p + w - n * (np.linalg.norm(w) ** 2) * 0.9 + n * lift)
    return Geo(pts, np.repeat(n[None], seg + 1, 0), [(0, i + 1, (i + 1) % seg + 1) for i in range(seg)])


@fish("Sea Bunny", "Uncommon", view="side", cam=-44, tilt=24)
def sea_bunny(f):
    """The sea bunny slug (Jorunna parva): a furry white cushion with black freckles, two dark feelers like ears, a gill tuft for a tail."""
    white, blush, black = (255, 255, 255), (255, 224, 236), (32, 32, 32)
    snow = (250, 248, 246)
    b = Body([(0, 0.80, 0.02), (0, 0.4, 0.03), (0, -0.1, 0.03), (0, -0.5, 0.02), (0, -0.86, -0.02)],
             [(0, 0.05, 0.05, 0.05), (0.04, 0.24, 0.20, 0.13), (0.12, 0.36, 0.31, 0.16), (0.28, 0.45, 0.40, 0.17), (0.5, 0.48, 0.44, 0.17), (0.72, 0.42, 0.37, 0.16), (0.88, 0.29, 0.25, 0.13), (0.97, 0.13, 0.12, 0.09), (1, 0.03, 0.03, 0.03)])
    ts = [0.0, 0.035, 0.09, 0.17, 0.26, 0.36, 0.47, 0.58, 0.69, 0.79, 0.88, 0.95, 1.0]
    G = skin_of(b, ts, 14)
    cut_ = [0, 4, 7, 10, 14]
    names = ["Head", "Spine1_0", "Spine1_1", "Spine1_2"]
    chain(f, G, cut_, names, snow, [("", blush, byface(lambda v, a: np.where(a[:, 2] < -0.80, 1, -1)))], depth=0.7, heel=0.10)
    edge = [ts[c - 1] for c in cut_[1:3]] + [ts[cut_[3] - 1]]
    owner = lambda t: names[sum(t > e for e in edge)]
    rng = random.Random(5)
    spots = [(0.15, 60), (0.15, 122), (0.25, 22), (0.24, 160), (0.27, 92), (0.37, 48), (0.36, 134), (0.41, 5), (0.41, 176), (0.46, 84), (0.52, 32), (0.51, 148), (0.57, 112), (0.62, 8), (0.61, 172), (0.63, 62), (0.72, 140), (0.72, 40), (0.90, 40), (0.90, 140)]
    for t, a in spots:
        n = b.nrm(t, a)
        size = rng.choice([0.050, 0.058, 0.066])
        f.add(owner(t), dot_(b, t, a, size, 8), black)
        for j in range(3):
            q = TAU * j / 3 + t * 9
            t2, a2 = t + math.cos(q) * size * 0.26, a + math.sin(q) * size * 45
            f.add(owner(t), tuft(b.pt(t2, a2), b.nrm(t2, a2), 0.030, 0.052, 4, 0.5, turn=j * 40), black)
    kept = [b.pt(t, a) for t, a in spots]
    clear_ = [V(s * 0.150, 0.700, 0.135) for s in (1, -1)]
    for i in range(2500):
        t, a = rng.uniform(0.02, 0.985), rng.uniform(-24, 204)
        p = b.pt(t, a)
        if len(kept) < 262 and min(np.linalg.norm(p - q) for q in clear_) > 0.125 and all(np.linalg.norm(p - q) > (0.085 if k < len(spots) else 0.063) for k, q in enumerate(kept)):
            kept.append(p)
            n = b.nrm(t, a)
            lean = n + b.back(t) * 0.35 + V(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.2))
            f.add(owner(t), tuft(p, n, 0.044, rng.uniform(0.046, 0.066), 4, 0.40, lean, rng.uniform(0, 90)), blush if a < -8 or a > 188 else snow)
    # the ears are its noses (rhinophores): furry clubs with dark tips
    for s in (1, -1):
        prof = [(0.0, 0.058), (0.10, 0.070), (0.20, 0.094), (0.31, 0.100), (0.40, 0.078), (0.45, 0.034)]
        base, o = V(s * 0.155, 0.45, 0.33), unit(V(s * 0.30, 0.10, 1))
        sway = lambda h_: V(s * 0.05, -0.09, 0) * (h_ / 0.44) ** 2
        pts = np.array([base + o * h_ + sway(h_) for h_, _ in prof])
        rr = [q for _, q in prof]
        f.add("Head_ear", tube(pts[:2], rr[:2], 8, cap=False), blush), f.add("Head_ear", tube(pts[1:], np.array(rr[1:]), 8), black)
        e1 = unit(np.cross(o, V(0, 1, 0)))
        for j in range(26):
            u, a = rng.uniform(0.02, 0.42), rng.uniform(0, TAU)
            q = float(np.interp(u, *zip(*prof)))
            n = e1 * math.cos(a) + np.cross(o, e1) * math.sin(a)
            f.add("Head_ear", tuft(base + o * u + sway(u) + n * q * 0.97, n, 0.030, 0.036, 4, 0.4, n + o * 0.5, j * 31), black if u > 0.10 else blush)
    # the gill flower at the back
    root = b.pt(0.80, 90) - V(0, 0, 0.04)
    for i in range(10):
        inner_ = i < 3
        a = TAU * i / 3 + 0.5 if inner_ else TAU * (i - 3) / 7
        h_, up_ = V(math.cos(a), math.sin(a), 0), V(0, -0.10, 1)
        side = unit(np.cross(up_, h_))
        ln, open_, wd = (0.30, 0.25, 0.060) if inner_ else (0.27, 0.72, 0.074)

        def petal(u, v):
            w_ = wd * math.sin(math.pi * min(0.16 + 0.80 * u, 1.0)) ** 0.8 * (1 if u < 0.99 else 0.25)
            return root + h_ * (0.03 + open_ * ln * u ** 1.25) + unit(up_) * ln * (u - 0.22 * open_ * u * u) + side * v * w_ + h_ * 0.022 * v * v
        for us, col in (((0, 0.40, 0.72), blush if i % 2 else snow), ((0.72, 0.88, 1.0), black)):
            f.add("Spine1_2", two(sheet_of(petal, us, (-1, 0, 1), out=-h_ + V(0, 0, 0.5)), 0.012), col)
    peeper(f, (0.150, 0.700, 0.135), (0.62, 1, 0.12), 0.062, (70, 46, 40), ("round", 40), look=(0, 0), bulge=0.9, iris_deg=64, seg=11, shine=1.25)
    f.add("Head", both(thorn((0.10, 0.775, 0.0), (0.5, 1, -0.25), 0.035, 0.10, 6)), blush)


@fish("Candy Shrimp", "Uncommon", view="side", cam=-58, tilt=16)
def candy_shrimp(f):
    """A cleaner shrimp in candy-cane stripes: sword on the brow, ten legs, six white whips for feelers."""
    pink, white, hot = (255, 111, 168), (255, 255, 255), (255, 45, 106)
    b = Body([(0, 0.78, 0.18), (0, 0.45, 0.20), (0, 0.10, 0.26), (0, -0.22, 0.32), (0, -0.52, 0.26), (0, -0.78, 0.06), (0, -0.94, -0.16)],
             [(0, 0.05, 0.05, 0.05), (0.05, 0.115, 0.10, 0.12), (0.15, 0.175, 0.16, 0.20), (0.30, 0.205, 0.19, 0.235), (0.44, 0.195, 0.185, 0.21), (0.60, 0.17, 0.165, 0.17), (0.78, 0.125, 0.12, 0.13), (1, 0.065, 0.06, 0.07)])
    rows_ = [(0.0, 0.6), (0.03, 1), (0.085, 1), (0.125, 1), (0.195, 1), (0.235, 1), (0.305, 1), (0.345, 1.0), (0.43, 1.06)]
    bands = {2, 4, 6}
    marks = [len(rows_)]
    for a, z in zip(np.linspace(0.425, 1.0, 7), np.linspace(0.425, 1.0, 7)[1:]):
        bands.add(len(rows_))
        rows_ += [(a + 0.002, 0.90), (a + (z - a) * 0.36, 1.0), (a + (z - a) * 0.97, 1.07)]
        marks.append(len(rows_))
    G = skewed(b, rows_, 12, 0.085)
    cane = byface(lambda v, a: np.where(np.isin(np.floor(a[:, 0] + 0.01), list(bands)), 1, -1))
    rows = [0, marks[0], marks[2], marks[4], marks[6] + 1]
    names = ["Head", "Spine1_0", "Spine1_1", "Spine1_2"]
    chain(f, G, rows, names, pink, [("", white, cane)], depth=0.15)
    f.add("Head", tube([(0, 0.42, 0.375), (0, 0.72, 0.36), (0, 1.02, 0.44)], [0.032, 0.036, 0.006], 5), hot)
    f.add("Head", join(*[thorn((0, y, z_), (0, 0.55, 1), 0.018, 0.055, 4) for y, z_ in ((0.52, 0.385), (0.64, 0.385), (0.76, 0.39), (0.87, 0.415))]), hot)
    e = b.pt(1, 90, 0)
    back = b.back(0.97)
    up = np.cross(V(1, 0, 0), back)
    up = up if up[2] > 0 else -up
    tail = [fan(e - back * 0.05, back, V(1, 0, 0), [-9, 0, 9], [0.36, 0.40, 0.36], 0.08, th=0.045, vs=1, split=0.68)]
    for s in (1, -1):
        for a0, ln in ((24, 0.43), (46, 0.41)):
            tail.append(fan(e - back * 0.04 + V(s * 0.03, 0, 0) - up * 0.012, back, V(s, 0, 0), [a0 - 10, a0, a0 + 10], [ln * 0.93, ln, ln * 0.90], 0.06, th=0.035, vs=1, split=0.68))
    for inn, out in tail:
        f.add("Spine1_2", inn, white), f.add("Spine1_2", out, pink)
    for k in range(5):  # swimming paddles under the tail
        t = 0.50 + 0.085 * k
        p, n = b.pt(t, -112 + 0), b.nrm(t, -112)
        q = b.pt(t, -112, 0.9)
        leaf = ell((0, 0, 0), (0.020, 0.045, 0.105), 5, 4).xf(frame(q + n * 0.07, n * 0.8 + b.back(t) * 0.2 + V(0, 0, 0), (0, 1, 0)))
        f.add(names[1 + min(k // 2, 2)], both(leaf), white if k % 2 else pink)
    f.add("Head", both(shank([(0.06, 0.60, 0.27), (0.105, 0.72, 0.30), (0.135, 0.78, 0.33)], [0.036, 0.032, 0.040], 4, 7)), pink)
    peeper(f, (0.145, 0.80, 0.345), (0.85, 0.75, 0.18), 0.078, (150, 60, 40), ("round", 40), bulge=1.0, look=(0, 0), iris_deg=74, edge=165, seg=12)
    for s in (1, -1):
        for q, r in (([(0.05, 0.76, 0.17), (0.12, 1.02, 0.36), (0.30, 1.10, 0.78), (0.62, 0.62, 1.02), (0.86, 0.02, 0.90)], 0.017), ([(0.04, 0.80, 0.20), (0.05, 1.08, 0.46), (0.12, 1.06, 0.90), (0.26, 0.66, 1.18)], 0.014),
                     ([(0.09, 0.72, 0.12), (0.24, 1.06, 0.14), (0.52, 1.12, 0.32), (0.92, 0.80, 0.42)], 0.015)):
            q = [V(x * s, y, z_) for x, y, z_ in q]
            f.add("Antenna", wire(curve(q, 9), np.linspace(r, 0.006, 9), 3), white)
        f.add("Head", fan((s * 0.075, 0.70, 0.15), (0.35 * s, 1, 0.05), (0.7 * s, -0.2, -0.3), [-14, 4, 22], [0.22, 0.25, 0.19], 0.05, th=0.025, vs=2), hot)
    for s in (1, -1):
        w = V(s, 1, 1)
        for q0, q1, q2, q3, size in (((0.11, 0.42, 0.02), (0.26, 0.62, -0.10), (0.30, 0.80, -0.02), (0.26, 1.02, 0.10), 0.05), ((0.11, 0.30, 0.0), (0.34, 0.44, -0.12), (0.46, 0.66, -0.16), (0.44, 0.94, -0.08), 0.062)):
            f.add("Claw", shank([V(*q0) * w, V(*q1) * w, V(*q2) * w, (V(*q2) * 0.4 + V(*q3) * 0.6) * w], [0.030, 0.026, 0.026, size * 0.8], 7, 5), white)
            a_, z_ = V(*q2) * w, V(*q3) * w
            m_, u_ = (a_ * 0.45 + z_ * 0.55), unit(np.cross(z_ - a_, V(1, 0, 0)))
            f.add("Claw", join(cone(m_ + u_ * size * 0.4, z_ + u_ * 0.012, size * 0.42, 5), cone(m_ - u_ * size * 0.4, z_ - u_ * 0.012, size * 0.42, 5)), white)
        for j, (y, out, y2) in enumerate(((0.18, 0.34, 0.30), (0.04, 0.38, 0.06), (-0.10, 0.36, -0.20))):
            q = [V(0.12, y, 0.02) * w, V(out, (y + y2) / 2 + 0.03, 0.10) * w, V(out + 0.10, y2, -0.20) * w, V(out + 0.13, y2 + 0.02, -0.46) * w]
            f.add(f"Leg{j + 1 + (0 if s > 0 else 3)}_0", shank(q, [0.034, 0.032, 0.022, 0.006], 7, 5), hot)


@fish("Banded Sea Snake", "Uncommon", view="side", cam=-52, tilt=30)
def sea_snake(f):
    """The banded sea krait: black rings on pale blue, a pale snout, a paddle for a tail, wound for the next stroke."""
    white, black, blue = (240, 240, 240), (32, 32, 32), (58, 106, 160)
    sky, lipc = mix(white, blue, 0.34), (250, 240, 196)
    X = lambda y: 0.56 * math.sin((y - 0.98) * 3.55) * min(1, max(0.0, (1.20 - y)) / 0.45 + 0.05) * min(1, max(0.0, (y + 1.55)) / 0.5 + 0.35)
    ys = np.linspace(1.12, -1.42, 21)
    lift = lambda y: 0.10 + 0.26 * max(0, (y - 0.45) / 0.70) ** 1.6 + 0.05 * math.sin(y * 2.2)
    b = Rope([(X(y), y, lift(y)) for y in ys], [(0, 0.115, 0.11, 0.105), (0.05, 0.115, 0.115, 0.11), (0.14, 0.135, 0.14, 0.13), (0.35, 0.165, 0.17, 0.155), (0.6, 0.155, 0.17, 0.155), (0.78, 0.105, 0.125, 0.115), (0.86, 0.06, 0.13, 0.12), (0.93, 0.036, 0.225, 0.21), (0.98, 0.028, 0.21, 0.20), (1, 0.014, 0.10, 0.10)])
    ts = np.linspace(0, 1, 57)
    G = skin_of(b, ts, 11, close=(False, True))
    n = 21.0
    band = byface(lambda v, a: np.where((np.floor(a[:, 0] * 56 + 1e-6) % 4 >= 2), 1, -1))
    cuts_ = [0, 8, 16, 24, 32, 40, 48, 57]
    chain(f, G, cuts_, [f"Spine1_{k}" for k in range(7)], sky, [("", black, band)], depth=0.5)
    # the head follows the neck
    o, fw, up = b.c(0), -b.back(0), b.up(0)
    M = np.eye(4)
    fw = unit(V(fw[0], fw[1], fw[2] * 0.35))
    s_ = unit(np.cross(fw, V(0, 0, 1)))
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = s_, fw, np.cross(s_, fw), o
    d = melt(0.07, f_ell((0, 0.13, 0.005), (0.145, 0.20, 0.110)), f_ell((0, 0.30, -0.012), (0.098, 0.13, 0.078)), f_rod([(0, -0.10, 0), (0, 0.05, 0)], [0.108, 0.108]))
    g = wrap(d, [(0, -0.09, 0), (0, 0.15, 0), (0, 0.34, -0.01)], 11, 14, caps=(1, 3))
    top_ = lambda v, a: np.minimum(v[:, 2] - 0.012 + 0.10 * np.maximum(v[:, 1] - 0.24, 0), np.minimum(0.315 - v[:, 1], v[:, 1] + 0.02))
    eyeline = lambda v, a: np.minimum(0.026 - np.abs(v[:, 2] - 0.018), np.minimum(0.25 - v[:, 1], v[:, 1] + 0.05))
    nape = lambda v, a: np.minimum(0.0 - v[:, 1], v[:, 1] + 0.07)
    tmp = Fish("x")
    lay(tmp, "Head", g.geo(), lipc, [("", black, lambda v, a: np.maximum(np.maximum(np.minimum(top_(v, a), 9), eyeline(v, a)), nape(v, a)))])
    for k, gs in tmp.parts.items():
        for q in gs:
            f.add("Head", q.xf(M), (32, 32, 32) if "202020" in k else lipc)
    ha = ray_at(d, (0, 0.18, 0.0))
    line = [ha(a, el)[0] + ha(a, el)[1] * 0.002 for a, el in ((-118, -17), (-80, -20), (-45, -14), (-18, -11), (0, -10), (18, -11), (45, -14), (80, -20), (118, -17))]
    f.add("Head", wire(curve(line, 15), 0.008, 3).xf(M), black)
    f.add("Head", both(ell((0.036, 0.418, 0.030), (0.010, 0.012, 0.010), 5, 4)).xf(M), black)
    peeper(f, (0.108, 0.232, 0.046), (1, 0.50, 0.32), 0.052, (224, 168, 60), ("round", 36), look=(0, 0), m=M, bulge=0.8, seg=12)
    f.add("Mouth", join(wire([(0, 0.40, -0.052), (0, 0.50, -0.058), (0.0, 0.55, -0.05)], 0.009, 3), wire([(0, 0.545, -0.05), (0.03, 0.62, -0.035)], 0.007, 3), wire([(0, 0.545, -0.05), (-0.03, 0.62, -0.035)], 0.007, 3)).xf(M), (200, 60, 80))


@fish("Moon Jelly", "Uncommon", view="front", cam=-16, tilt=12)
def moon_jelly(f):
    """A moon jelly tipping towards you: a wide glass saucer with four violet horseshoes, a fine fringe and four ruffled arms."""
    ice, snow, blue = (200, 224, 255), (240, 248, 255), (154, 184, 255)
    violet = mix(blue, (190, 110, 235), 0.55)
    tip = R("x", -24)
    P = arcs([(0, 0.40), (0.34, 0.375), (0.70, 0.25), (0.96, 0.04), (1.02, -0.08)], 7)
    notch = lambda a, u: (1 - 0.035 * max(0, math.cos(8 * a)) ** 6 * u ** 4, 0.0)
    f.add("Head", bell(P, 32, notch).xf(tip), ice, "t50")
    Q = arcs([(0, 0.30), (0.34, 0.275), (0.66, 0.15), (0.93, -0.055)], 5)
    f.add("Head_inner", bell(Q, 20).xf(tip), blue, "t30")
    under = bell(arcs([(0, 0.12), (0.4, 0.10), (0.94, -0.07)], 4), 20)
    f.add("Head_inner", Geo(under.v, -under.n, under.f).xf(tip), mix(ice, blue, 0.4))
    zq = lambda r: float(np.interp(r, [p[0] for p in P], [p[1] for p in P]))
    shoes = []
    for i in range(4):
        a = TAU * i / 4 + TAU / 8
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        path = []
        for q in np.linspace(-138, 138, 11):
            p = o * (0.335 + 0.150 * math.cos(rad(q))) + s * 0.165 * math.sin(rad(q))
            path.append(p + V(0, 0, zq(np.linalg.norm(p)) - 0.012))
        shoes.append(tube(path, np.interp(np.linspace(0, 1, 11), [0, 0.15, 0.85, 1], [0.028, 0.046, 0.046, 0.028]), 5, side=(0, 0, 1), flatten=1.15))
    f.add("Head_ring", join(*shoes).xf(tip), violet)
    veins = []
    for i in range(16):  # canals from the middle to the rim, every other one forked
        a = TAU * i / 16
        for da, r0 in (((0.0, 0.56),) if i % 2 else ((0.0, 0.10), (0.11, 0.66), (-0.11, 0.66))):
            rows = []
            for r in np.linspace(r0, 0.985, 4 if r0 > 0.5 else 5):
                q = a + da * max(0, (r - r0) / (1 - r0))
                hw = 0.0085 / r
                rows.append([V(math.cos(q + e) * r, math.sin(q + e) * r, zq(r) + 0.009) for e in (-hw, hw)])
            v = np.array(rows).reshape(-1, 3)
            n = v * [0.5, 0.5, 0] + [0, 0, 1]
            veins.append(Geo(v, n / np.linalg.norm(n, axis=1, keepdims=True), grid_faces(len(rows), 2, False)))
    f.add("Head_fringe", join(*veins).xf(tip), snow)
    hair = []
    for i in range(56):
        a = TAU * (i + 0.5) / 56
        o = V(math.cos(a), math.sin(a), 0)
        ln = 0.17 + 0.05 * math.sin(i * 2.7)
        hair.append(thorn(o * 1.0 + V(0, 0, -0.075), o * 0.12 + V(0.12 * math.sin(i * 1.9), 0.12 * math.cos(i * 2.3), -1), 0.012, ln, 3, base_n=o + V(0, 0, 0.9), fluff=0.85))
    f.add("Head_fringe", join(*hair).xf(tip), snow)
    for i in range(8):
        a = TAU * i / 8
        p = V(math.cos(a), math.sin(a), 0) * 0.985 + V(0, 0, -0.072)
        front = math.sin(a) > -0.1
        f.add("Eye" if front else "Head_ring", ell(p, 0.030, 6, 5).xf(tip), (196, 92, 48) if front else violet)
    for i in range(4):
        a = TAU * i / 4 + TAU / 8
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        path = [o * 0.10 + V(0, 0, 0.10), o * 0.24 + V(0, 0, -0.18), o * 0.36 + s * 0.10 + V(0, 0, -0.48), o * 0.33 + s * 0.03 + V(0, 0, -0.80), o * 0.46 + s * 0.12 + V(0, 0, -1.10)]
        path = [(tip[:3, :3] @ p) * (1 if k < 2 else 1) + V(0, -0.05 * k, 0) for k, p in enumerate(path)]
        part = frill(path, [(0, 0.09), (0.25, 0.19), (0.6, 0.16), (1, 0.03)], 4.5, 0.075, 19, s, 0, 4, i * 1.3)
        for k, (i0, i1) in enumerate(((0, 7), (6, 13), (12, 18))):
            f.add(f"Arm{i + 1}_{k}", part(i0, i1), snow)


@fish("Cushion Star", "Uncommon", view="top", cam=-26, tilt=48)
def cushion_star(f):
    """The pin cushion star: a plump five-cornered pillow, a mosaic of plates and beads, hundreds of tiny feet under the rim."""
    orange, pale, brown = (255, 154, 48), (255, 208, 138), (192, 80, 16)
    n = 45
    a = TAU * np.arange(n) / n + math.pi / 2
    c5 = np.cos(5 * (a - math.pi / 2))
    rim = lambda q: 0.915 + 0.105 * np.cos(5 * (q - math.pi / 2)) + 0.018 * np.cos(10 * (q - math.pi / 2))
    O = np.stack([np.cos(a) * rim(a), np.sin(a) * rim(a)], 1)
    H = 0.50

    def z(x, y):
        r, q = math.hypot(x, y), math.atan2(y, x)
        u = min(r / float(rim(np.array(q))), 1)
        seam = math.cos(5 * (q - math.pi / 2))
        return H * (1 - u ** 3.1) ** 0.62 + (0.055 * seam * math.sin(math.pi * min(u, 1)) if u < 1 else 0)
    qs = [0, 0.16, 0.34, 0.52, 0.69, 0.83, 0.93, 0.985, 1.0]
    P = np.array([[V(x * q, y * q, z(x * q * 0.99999, y * q * 0.99999)) for x, y in O] for q in qs[:-1]] + [[V(x, y, -0.02) for x, y in O]])
    v = P.reshape(-1, 3)
    fs = grid_faces(len(P), n, True)
    f.add("Head", Skin(v, smooth(v, fs, np.zeros_like(v) + V(0, 0, 0.1)), fs, v), orange)
    f.add("Head_belly", pebble(O, (0, 0), [(1.0, -0.02)], [(1.0, -0.021), (0.93, -0.10), (0.6, -0.15), (0, -0.13)]), pale)

    def at(x, y, e=0.012):
        k = V(-(z(x + e, y) - z(x - e, y)) / 2 / e, -(z(x, y + e) - z(x, y - e)) / 2 / e, 1)
        return V(x, y, z(x, y)), unit(k)
    # brown mosaic patches between the corners, pale beads along the five seams and all over
    rng = random.Random(3)
    patches, beads, taken = [], [], []

    def disc(x, y, r, seg, lift, wob=0.0):
        p0, n0 = at(x, y)
        M = frame(p0, n0, (0, 1, 0.1))
        rows = [[p0 + n0 * lift] * seg]
        ph = rng.uniform(0, TAU)
        for k_ in (0.55, 1.0):
            row = []
            for i in range(seg):
                q = TAU * i / seg
                rr = r * k_ * (1 + wob * math.sin(3 * q + ph) + wob * 0.6 * math.sin(2 * q + ph * 2))
                p = p0 + M[:3, 0] * math.cos(q) * rr + M[:3, 1] * math.sin(q) * rr
                s, m = at(p[0], p[1])
                row.append(s + m * lift * (1.0 if k_ < 1 else 0.7))
            rows.append(row)
        v = np.array(rows).reshape(-1, 3)
        nn = np.array([at(p[0], p[1])[1] for p in v])
        return Geo(v, nn, grid_faces(3, seg, True))
    for i in range(5):
        for dq, u, r in ((36, 0.42, 0.105), (24, 0.68, 0.095), (48, 0.68, 0.085), (36, 0.80, 0.055), (12, 0.45, 0.05)):
            q = 90 + 72 * i + dq + rng.uniform(-3, 3)
            R_ = float(rim(np.array(rad(q)))) * (u + rng.uniform(-0.02, 0.02))
            x, y = math.cos(rad(q)) * R_, math.sin(rad(q)) * R_
            patches.append(disc(x, y, r, 9, 0.007, 0.16)), taken.append((x, y, r * 1.1))
    f.add("Head_mark", join(*patches), brown)
    for i in range(5):
        for u in (0.17, 0.31, 0.45, 0.59, 0.72, 0.84, 0.94):
            q = rad(90 + 72 * i)
            R_ = float(rim(np.array(q))) * u
            x, y = math.cos(q) * R_, math.sin(q) * R_
            p, m = at(x, y)
            beads.append(stud(p, m, 0.046 - 0.016 * u, 0.55, 7)), taken.append((x, y, 0.045))
    for _ in range(1500):
        q, u = rng.uniform(0, TAU), math.sqrt(rng.uniform(0.02, 0.90))
        R_ = float(rim(np.array(q))) * u
        x, y = math.cos(q) * R_, math.sin(q) * R_
        if len(beads) < 112 and all(math.hypot(x - a_, y - b_) > r_ + 0.045 for a_, b_, r_ in taken):
            taken.append((x, y, 0.030))
            p, m = at(x, y)
            beads.append(stud(p, m, rng.choice([0.020, 0.024, 0.029]), 0.5, 5))
    f.add("Head_beads", join(*beads), pale)
    plates_ = []
    for i in range(35):  # the row of plates that edges the pillow
        q0, q1 = [TAU * (i + e) / 35 + math.pi / 2 for e in (0.08, 0.92)]
        g = lambda q, k_: V(math.cos(q) * float(rim(np.array(q))) * k_, math.sin(q) * float(rim(np.array(q))) * k_, 0)
        ro = [g(q0, 0.985) + V(0, 0, 0.115), g(q1, 0.985) + V(0, 0, 0.115), g(q1, 1.03) + V(0, 0, 0.0), g(q0, 1.03) + V(0, 0, 0.0)]
        c = sum(ro) / 4
        o = unit(V(c[0], c[1], 0) + V(0, 0, 0.25))
        v = np.array([p - o * 0.02 for p in ro] + [c + (p - c) * 0.72 + o * 0.018 for p in ro])
        fs = np.concatenate([grid_faces(2, 4, True), [(4, 5, 6), (4, 6, 7)]])
        nn = np.array([unit(o * 0.7 + unit(p - c)) for p in ro] + [unit(o + unit(p - c) * 0.25) for p in ro])
        plates_.append(Geo(v, nn, fs))
    f.add("Head_beads", join(*plates_), pale)
    feet = []
    for i in range(5):
        for j in range(-5, 6):
            q = rad(90 + 72 * i + j * 2.3)
            o = V(math.cos(q), math.sin(q), 0)
            feet.append(thorn(o * (float(rim(np.array(q))) * 0.965) + V(0, 0, -0.045), o + V(0.25 * math.sin(j * 2.0), 0, -0.35 + 0.2 * math.cos(j * 2.6)), 0.018, 0.11 + 0.03 * math.sin(j * 1.7), 4))
    f.add("Head_mark", join(*feet), brown)
    p, m = at(0.10, 0.07)
    f.add("Head_mark", stud(p, m, 0.055, 0.3, 9), brown)
    eyes_ = []
    for i in (0, 1, 4):  # a red eyespot at the tips (only the three ahead carry the Eye name)
        q = rad(90 + 72 * i)
        o = V(math.cos(q), math.sin(q), 0)
        eyes_.append(ell(o * 1.045 + V(0, 0, 0.075), 0.034, 7, 5))
    f.add("Eye", join(*eyes_), (140, 20, 30))


@fish("Cuttlefish", "Rare", view="side", cam=-54, tilt=26)
def cuttlefish(f):
    """The common cuttlefish: a zebra-striped shield with a rippling skirt, W-shaped pupils, eight arms held like a bouquet."""
    tan, cream, wine = (192, 138, 96), (242, 216, 176), (106, 58, 80)
    b = Body([(0, 0.52, 0.02), (0, 0.10, 0.045), (0, -0.40, 0.035), (0, -0.90, 0.0), (0, -1.22, -0.05)],
             [(0, 0.30, 0.20, 0.19), (0.08, 0.37, 0.255, 0.23), (0.25, 0.435, 0.30, 0.26), (0.5, 0.42, 0.285, 0.25), (0.75, 0.32, 0.21, 0.19), (0.92, 0.17, 0.11, 0.10), (1, 0.03, 0.03, 0.03)])
    n = 25
    ts = np.linspace(0.0, 1.0, n)
    sign = np.array([-1.0] + [(1.0 if k % 2 else -1.0) for k in range(1, n - 1)] + [-1.0])
    lean = lambda t, a: t + 0.030 * math.sin(rad(a) * 2 + t * 21) * math.sin(math.pi * t)
    P_ = np.array([[b.pt(lean(t, a), a) for a in np.linspace(0, 360, 16, endpoint=False) + 90] for t in ts])
    A_ = np.array([[(s, math.cos(rad(a)), math.sin(rad(a))) for a in np.linspace(0, 360, 16, endpoint=False) + 90] for s in sign])
    C_ = np.array([b.c(t) for t in ts])
    N_ = smooth(P_.reshape(-1, 3), grid_faces(n, 16, True), np.repeat(C_, 16, 0)).reshape(P_.shape)
    G = Grid(P_, N_, A_, C_)
    zebra = lambda v, a: a[:, 0] * 0.55 + 0.10 - np.maximum(0, 0.52 - a[:, 2]) * 1.5 - np.maximum(0, np.abs(np.sin(v[:, 1] * 9 + 1)) - 0.8) * 1.2
    pale = byface(lambda v, a: np.where(a[:, 2] < -0.30, 1, -1))
    names, rows = ["Spine1_0", "Spine1_1", "Spine1_2"], [0, 8, 16, n - 1]
    chain(f, G, rows, names, tan, [("", cream, pale), ("", wine, zebra)], depth=0.7, heel=0.08)
    f.add("Spine1_0", Geo(np.concatenate([P_[0], C_[:1] + V(0, 0.06, 0)]), np.repeat(V(0, 1, 0)[None], 17, 0), [(i, (i + 1) % 16, 16) for i in range(16)]), tan)
    # the skirt
    ph = 0.0
    for k, nm in enumerate(names):
        us = np.linspace(rows[k] / (n - 1) - (0.045 if k else 0), rows[k + 1] / (n - 1), 10)
        us = np.minimum(us, 0.992)

        def hem(u, v):
            wd = 0.21 * math.sin(math.pi * min(1, 0.10 + u * 0.86)) ** 0.5
            p = b.pt(u, -6, 0.96)
            return p + V(v * wd, -v * 0.05, 0.060 * math.sin(u * TAU * 4.0) * v ** 1.3 - 0.015 * v)
        g = sheet_of(hem, us, [0, 0.5, 1.0], out=(0, 0, 1))
        f.add(nm, both(two(g, 0.012)), cream)
    d = melt(0.10, f_ell((0, 0.66, 0.01), (0.315, 0.29, 0.235)), twin(f_ell, (0.235, 0.70, 0.06), (0.14, 0.155, 0.145)), f_ell((0, 0.92, -0.03), (0.23, 0.18, 0.18)))
    g = wrap(d, [(0, 0.46, 0.0), (0, 0.68, 0.0), (0, 0.92, -0.03)], 9, 14, caps=(2, 2))
    lay(f, "Head", g.geo(), tan, [("", cream, lambda v, a: -0.075 - v[:, 2]), ("", wine, lambda v, a: np.minimum(0.026 - np.abs(v[:, 1] - 0.56 - 0.1 * np.abs(v[:, 0])), v[:, 2] - 0.06)),
                               ("", wine, lambda v, a: np.minimum(0.024 - np.abs(v[:, 1] - 0.80 + 0.25 * np.abs(v[:, 0])), v[:, 2] - 0.05))])
    peeper(f, (0.283, 0.745, 0.078), (1, 0.45, 0.12), 0.130, (232, 186, 70), ("w", 0), look=(0, 0), lid=0.22, lid_rgb=tan, low=0.12, bulge=0.72, iris_deg=68, edge=95)
    f.add("Head", tube([(0, 0.50, -0.20), (0, 0.66, -0.245), (0, 0.80, -0.25)], [0.10, 0.085, 0.065], 8), cream)
    arms = [((0.060, 1.00, 0.070), [(0.085, 1.16, 0.15), (0.11, 1.31, 0.27), (0.135, 1.38, 0.42), (0.15, 1.35, 0.52)], 0.082), ((0.135, 1.00, 0.01), [(0.185, 1.20, 0.02), (0.205, 1.42, -0.01), (0.20, 1.60, -0.08), (0.19, 1.70, -0.06)], 0.084),
            ((0.140, 0.99, -0.08), [(0.18, 1.18, -0.12), (0.18, 1.37, -0.19), (0.16, 1.52, -0.29), (0.14, 1.57, -0.38)], 0.088), ((0.055, 1.00, -0.13), [(0.065, 1.17, -0.20), (0.065, 1.33, -0.30), (0.055, 1.42, -0.43), (0.05, 1.41, -0.52)], 0.090)]
    for k, (root, pts, r) in enumerate(arms):
        ar = Arm([V(root[0] * 0.7, 0.86, root[2] * 0.8), root] + pts, [(0, r), (0.3, r), (0.6, r * 0.8), (0.85, r * 0.45), (1, r * 0.16)], (1, 0, 0), 8)
        g = ar.grid(7, 0.85)
        for s in (1, -1):
            q = g.geo()
            f.add(f"Arm{k * 2 + (1 if s > 0 else 2)}_0", q if s > 0 else q.mirror(), [mix(tan, wine, 0.35), tan, mix(tan, cream, 0.25), mix(tan, cream, 0.5)][k])


@fish("Mimic Octopus", "Rare", view="front", cam=-24, tilt=30)
def mimic(f):
    """The mimic octopus: long thin arms in brown and cream rings, horns over the eyes; two arms raised as banded sea snakes."""
    tan, cream, dark = (200, 160, 96), (255, 240, 208), (58, 42, 32)
    lean = R("x", 40)
    d = melt(0.13, f_ell((0, -0.24, 0.50), (0.235, 0.225, 0.36), lean), f_ell((0, 0.04, 0.29), (0.175, 0.17, 0.19)), twin(f_ell, (0.125, 0.09, 0.44), (0.085, 0.09, 0.095)), f_ell((0, 0.0, 0.08), (0.27, 0.27, 0.12)))
    g = wrap(d, [(0, -0.40, 0.68), (0, -0.22, 0.48), (0, 0.0, 0.28), (0, 0.02, 0.05)], 10, 13, caps=(3, 2), rmax=1.0)
    stripe = lambda v, a: np.minimum(0.030 - np.abs(np.abs(v[:, 0]) - 0.105 - 0.10 * np.maximum(0, 0.6 - v[:, 2])), np.minimum(v[:, 2] - 0.46, 9))
    saddle = lambda v, a: 0.050 - np.abs(np.linalg.norm((v - V(0, -0.47, 0.74)) * [1, 1, 1], axis=1) - 0.20)
    lay(f, "Head", g.geo(), tan, [("", cream, saddle), ("", dark, stripe)])
    f.add("Head", both(join(thorn((0.135, 0.075, 0.515), (0.35, -0.05, 1), 0.036, 0.21, 6), thorn((0.165, 0.04, 0.505), (0.9, -0.1, 0.8), 0.02, 0.08, 5))), dark)
    f.add("Head", shank([(0.10, 0.12, 0.19), (0.14, 0.23, 0.20), (0.155, 0.30, 0.24)], [0.05, 0.042, 0.032], 4, 7), cream)
    peeper(f, (0.150, 0.140, 0.455), (0.62, 0.95, 0.14), 0.082, (255, 214, 120), ("bar", 46, 0.42), look=(-0.08, 0.02), lid=0.22, lid_rgb=tan, low=0.08, tilt=-4, iris_deg=66)
    shapes = [(58, [(0.10, 0.08), (0.36, 0.0), (0.74, -0.05, 0.09), (1.14, -0.04, 0.05), (1.48, -0.02, -0.08), (1.72, 0.08, -0.10), (1.76, 0.24, -0.06), (1.62, 0.30, -0.02)]),
              (22, [(0.10, 0.08), (0.36, 0.05), (0.66, 0.12, 0.02), (0.92, 0.38, 0.05), (1.02, 0.74, -0.03), (1.20, 1.00, -0.08), (1.46, 1.03, 0.02), (1.60, 0.90, 0.06)]),
              (-16, [(0.10, 0.08), (0.40, 0.0), (0.84, -0.05, -0.10), (1.26, -0.04, -0.05), (1.62, -0.02, 0.09), (1.88, 0.05, 0.08), (1.98, 0.18, 0.02)]),
              (-58, [(0.10, 0.08), (0.40, 0.0), (0.78, -0.05, 0.08), (1.14, -0.04, 0.02), (1.44, 0.0, -0.10), (1.60, 0.12, -0.10)])]
    for k, (deg, pts) in enumerate(shapes):
        for s in (1, -1):
            to, side, _ = plan(deg if s > 0 else 180 - deg)
            wob = 1.0 if s > 0 else [1.08, 0.94, 0.95, 1.05][k]
            p = to([(q[0] * wob, q[1] * (1 if s > 0 else [1, 0.82, 1, 1][k]), (q[2] if len(q) > 2 else 0) * s * (1 if s > 0 else 0.8)) for q in pts])
            nm = f"Arm{k * 2 + (1 if s > 0 else 2)}"
            rows = 25 if k == 1 else 21
            arm = Arm(p, [(0, 0.115), (0.15, 0.094), (0.5, 0.066), (0.8, 0.038), (1, 0.014)], side, rows)
            G = arm.grid(6)
            G.A[:, :, 0] = np.arange(len(G.P))[:, None]
            rings = byface(lambda v, a: np.where((np.floor(a[:, 0] + 0.01) % 4 >= 2), 1, -1))
            if k == 1:
                chain(f, G, [0, 12, len(G.P) - 1], [nm + "_0", nm + "_1"], dark, [("", cream, rings)])
            else:
                chain(f, G, [0, len(G.P) - 1], [nm + "_0"], dark, [("", cream, rings)])
            for t, q in arm.suckers(0.5 if k == 1 else 0.62, 0.95, k=0.42, gap=4.2, least=0.015, seg=4, h=0.4):
                f.add(nm + ("_1" if k == 1 else "_0"), q, cream)


@fish("Spiny Lobster", "Rare", view="side", cam=-56, tilt=22)
def spiny_lobster(f):
    """The spiny lobster: no pincers, but horns over the eyes, a thorny back, whips thicker than its legs and a wide tail fan."""
    rust, sand, dark = (192, 64, 32), (240, 160, 96), (58, 16, 16)
    b = Body([(0, 0.62, 0.14), (0, 0.30, 0.17), (0, -0.05, 0.17), (0, -0.40, 0.18), (0, -0.80, 0.14), (0, -1.15, 0.04)],
             [(0, 0.12, 0.11, 0.10), (0.05, 0.215, 0.18, 0.17), (0.20, 0.31, 0.275, 0.23), (0.42, 0.335, 0.30, 0.23), (0.50, 0.305, 0.275, 0.21), (0.75, 0.255, 0.225, 0.165), (1, 0.17, 0.135, 0.10)])
    car = [0.0, 0.03, 0.09, 0.17, 0.235, 0.255, 0.33, 0.41, 0.475]
    ts, grow = list(car), [1, 1, 1, 1.0, 1.0, 0.95, 1.0, 1.02, 1.05]
    seg_ = np.linspace(0.47, 1.0, 8)
    tag = [0.0] * len(car)
    marks = [len(car)]
    for a, z_ in zip(seg_, seg_[1:]):
        ts += [a + 0.002, a + (z_ - a) * 0.42, a + (z_ - a) * 0.78, a + (z_ - a) * 0.97]
        grow += [0.89, 0.99, 1.055, 1.065]
        tag += [0.0, 0.0, 1.0, 1.0]
        marks.append(len(ts))
    table = dict(zip(ts, grow))
    G = skin_of(b, ts, 14, lambda t, a: table[t], close=(True, True))
    G.A[1:-1, :, 0] = np.array(tag)[:, None]
    under = byface(lambda v, a: np.where((a[:, 2] < -0.55) | (a[:, 0] > 0.9), 1, -1))
    rows = [0, marks[0], marks[2], marks[4], marks[6], marks[7] + 1]
    names = ["Head", "Spine1_0", "Spine1_1", "Spine1_2", "Spine1_3"]
    chain(f, G, rows, names, rust, [("", sand, under)], depth=0.12)
    owner = lambda t: names[sum(t > e for e in (seg_[0], seg_[2], seg_[4], seg_[6]))]
    # thorns on the back, a pale eye on the side of every tail ring
    for t, degs, ln, r in ((0.12, (52, 128), 0.13, 0.032), (0.19, (90, 20, 160), 0.10, 0.030), (0.24, (55, 125), 0.12, 0.032), (0.31, (90, 25, 155), 0.10, 0.030), (0.36, (58, 122), 0.10, 0.030), (0.42, (90, 28, 152), 0.085, 0.028), (0.28, (-8, 188), 0.08, 0.026), (0.15, (-2, 182), 0.09, 0.028)):
        for a in degs:
            n = b.nrm(t, a)
            f.add("Head", thorn(b.pt(t, a, 0.99), n - b.back(t) * 1.1, r, ln, 5), sand)
    for a, z_ in zip(seg_, seg_[1:]):
        t = a + (z_ - a) * 0.40
        for g_ in (38, 142):
            f.add(owner(t), stud(b.pt(t, g_, 0.985), b.nrm(t, g_), 0.030, 0.35, 7), sand)
        for g_ in (-12, 192):  # the pointed side of every ring
            p = b.pt(a + (z_ - a) * 0.6, g_, 1.0)
            f.add(owner(t), thorn(p, b.nrm(t, g_) * 0.35 - V(0, 0, 1) + b.back(t) * 0.5, 0.055, 0.14, 4), sand)
    e, back = b.c(0.985), b.back(0.97)
    fanw = [(0, 0.50, 0.12, 0.0)] + [(s, ln, a, dz) for s in (1, -1) for a, ln, dz in ((27, 0.50, -0.010), (54, 0.46, -0.022))]
    for q in fanw:
        if q[0] == 0:
            inn, out = fan(e, back, V(1, 0, 0), [-12, -4, 4, 12], [0.40, 0.44, 0.44, 0.40], 0.13, th=0.04, vs=2, split=0.62)
        else:
            s, ln, a, dz = q
            inn, out = fan(e + V(s * 0.05, 0, dz), back, V(s, 0, 0), [a - 13, a - 4, a + 5, a + 14], [ln * 0.90, ln, ln * 0.99, ln * 0.86], 0.09, th=0.035, vs=2, split=0.62)
        f.add("Spine1_3", inn, rust), f.add("Spine1_3", out, sand)
    # brow horns, eyes, antennae
    f.add("Head", both(cone((0.115, 0.50, 0.33), (0.165, 0.84, 0.53), 0.062, 6)), sand)
    f.add("Head", both(shank([(0.12, 0.50, 0.24), (0.185, 0.60, 0.27), (0.225, 0.645, 0.295)], [0.05, 0.045, 0.05], 4, 7)), rust)
    peeper(f, (0.237, 0.66, 0.305), (0.9, 0.7, 0.16), 0.095, (214, 160, 70), ("round", 40), bulge=1.0, look=(0, 0), iris_deg=72, edge=165, seg=12)
    for s in (1, -1):
        w = V(s, 1, 1)
        base = [V(0.105, 0.56, 0.10) * w, V(0.20, 0.76, 0.14) * w, V(0.25, 0.92, 0.24) * w]
        f.add("Antenna", shank(base, [0.080, 0.085, 0.066], 6, 8), rust)
        whip = curve([base[2], V(0.33, 1.02, 0.44) * w, V(0.46, 0.98, 0.74) * w, V(0.66, 0.70, 1.00) * w, V(0.86, 0.26, 1.10) * w, V(0.98, -0.20, 1.06) * w], 19)
        G = Arm(whip, [(0, 0.064), (1, 0.012)], (1, 0, 0), 19).grid(5)
        G.A[:, :, 0] = np.arange(len(G.P))[:, None]
        lay(f, "Antenna", G.geo(), rust, [("", sand, byface(lambda v, a: np.where(np.floor(a[:, 0] + 0.01) % 4 == 3, 1, -1)))])
        f.add("Antenna", join(*[thorn(base[1] + V(0.05 * s, -0.10 + 0.12 * j, 0.05), (s * 0.5, 0.6, 0.8), 0.024, 0.075, 4) for j in range(3)]), sand)
        for q in ([(0.05, 0.64, 0.13), (0.07, 0.94, 0.20), (0.10, 1.18, 0.40), (0.20, 1.30, 0.62)], [(0.05, 0.64, 0.12), (0.10, 0.96, 0.14), (0.20, 1.22, 0.22), (0.36, 1.38, 0.38)]):
            f.add("Antenna", shank([V(*x) * w for x in q], [0.028, 0.022, 0.014, 0.005], 7, 4), rust)
    for s in (1, -1):
        w = V(s, 1, 1)
        for j, (y, out, y1, y2) in enumerate(((0.42, 0.50, 0.66, 0.92), (0.29, 0.60, 0.40, 0.56), (0.17, 0.64, 0.16, 0.16), (0.05, 0.62, -0.10, -0.26), (-0.06, 0.54, -0.34, -0.64))):
            q = [V(0.17, y, 0.02), V(out, y1, 0.22), V(out + 0.18, (y1 + y2) / 2, -0.04), V(out + 0.24, y2, -0.38)]
            f.add(f"Leg{j + 1 + (0 if s > 0 else 5)}_0", shank([x * w for x in q], [0.062, 0.058, 0.038, 0.008], 7, 6), [rust, mix(rust, sand, 0.35)][j % 2])


@fish("Gumdrop Jelly", "Rare", view="front", cam=-20, tilt=10)
def gumdrop(f):
    """A jelly that is a gumdrop: a tall chewy dome rolled in sugar, a mint piping round the rim, twisted sweet-stick arms."""
    pink, blush, mint = (255, 90, 160), (255, 208, 240), (154, 255, 218)
    P = arcs([(0, 1.12), (0.26, 1.08), (0.46, 0.90), (0.58, 0.55), (0.68, 0.20), (0.74, 0.02), (0.70, -0.08)], 11)
    f.add("Head", bell(P, 24), pink, "t20")
    Q = arcs([(0, 1.02), (0.24, 0.98), (0.41, 0.81), (0.52, 0.48), (0.62, 0.05)], 7)
    f.add("Head_core", bell(Q, 16), blush)
    under = bell(arcs([(0, 0.10), (0.4, 0.06), (0.70, -0.06)], 4), 24)
    f.add("Head_core", Geo(under.v, -under.n, under.f), blush)
    PP = np.array(P)
    sl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(PP, axis=0), axis=1))])

    def at(a, u):
        r, z_ = [float(np.interp(u * sl[-1], sl, PP[:, k])) for k in (0, 1)]
        r1, z1 = [float(np.interp(min(u + 0.03, 1) * sl[-1], sl, PP[:, k])) for k in (0, 1)]
        r0, z0 = [float(np.interp(max(u - 0.03, 0) * sl[-1], sl, PP[:, k])) for k in (0, 1)]
        t = unit(V(r1 - r0, 0, z1 - z0))
        return V(math.cos(a) * r, math.sin(a) * r, z_), unit(V(-t[2] * math.cos(a), -t[2] * math.sin(a), t[0]))
    rng = random.Random(11)
    sugar, kept = [], []
    face = [at(math.pi / 2 + s * 0.42, 0.66)[0] for s in (1, -1)]
    for _ in range(3000):
        a, u = rng.uniform(0, TAU), rng.uniform(0.0, 0.93) ** 0.6 * 0.95
        p, n = at(a, u)
        if len(kept) < 190 and all(np.linalg.norm(p - q) > 0.082 for q in kept) and min(np.linalg.norm(p - q) for q in face) > 0.17:
            kept.append(p)
            r = rng.choice([0.019, 0.024, 0.030])
            M = frame(p + n * r * 0.15, n + V(rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(-.5, .5)), (0.2, 1, 0.3)) @ R("z", rng.uniform(0, 90))
            c = np.array([(1, 0, 0), (-0.5, 0.87, 0), (-0.5, -0.87, 0), (0, 0, 1.0)]) * r * 1.15
            fs = np.array([(0, 1, 3), (1, 2, 3), (2, 0, 3)])
            sugar.append(fb.flat(c, fs, out=np.array([(1, 1.7, 1), (-1, 0, 1), (1, -1.7, 1)], float)).xf(M))
    f.add("Head_sugar", join(*sugar), WHITE)
    pipe = []
    for i in range(16):  # mint piping: a rope of soft drops
        a = TAU * i / 16
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        pipe.append(ell(o * 0.715 + V(0, 0, -0.055), (0.165, 0.085, 0.082), 6, 5, frame((0, 0, 0), V(0, 0, 1), o) @ R("y", 24)))
    f.add("Head_rim", join(*pipe), mint)
    # box jellies really have lens eyes at the rim: two of them, looking ahead
    p, n = at(math.pi / 2 - 0.42, 0.66)
    peeper(f, p - n * 0.02, n, 0.125, (60, 190, 160), ("round", 38), look=(-0.06, 0.02), bulge=0.62, iris_deg=68, seg=14, lidpart="Head_sugar")
    for i in range(6):
        a = TAU * i / 6 + math.pi / 6
        o, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        ln = [1.0, 0.9, 1.05, 0.95, 1.0, 0.9][i]
        path = [o * 0.40 + V(0, 0, 0.06), o * 0.42 + V(0, 0, -0.25 * ln), o * 0.50 + s * 0.04 + V(0, 0, -0.58 * ln), o * 0.66 + s * 0.02 + V(0, 0, -0.86 * ln), o * 0.86 + V(0, 0, -0.90 * ln), o * 0.90 + V(0, 0, -0.72 * ln)]
        ar = Arm(path, [(0, 0.10), (0.3, 0.115), (0.7, 0.092), (0.92, 0.068), (1, 0.040)], s, 13)
        seg = 8
        rows = []
        for t, c, ss, uu, r in zip(ar.t, ar.P, ar.s, ar.u, ar.r):
            rows.append([c + (ss * math.cos(q) + uu * math.sin(q)) * r * (1.12 if j % 2 else 0.80) for j, q in enumerate(np.linspace(0, TAU, seg, endpoint=False) + t * TAU * 0.75)])
        end = ar.P[-1] + ar.d[-1] * ar.r[-1] * 0.7
        rows.append([end] * seg)
        X, C = np.array(rows), np.vstack([ar.P, end])
        N = smooth(X.reshape(-1, 3), grid_faces(len(X), seg, True), np.repeat(C, seg, 0)).reshape(X.shape)
        G = Grid(X, N, np.zeros_like(X), C)
        cols = (pink, blush) if i % 2 == 0 else (mint, blush)
        chain(f, G, [0, 4, 8, 13], [f"Arm{i + 1}_{k}" for k in range(3)], [cols[0], cols[1], cols[0]], fit=0.86)


#@@ANIMALS@@

# ------------------------------------------------------------------------------- the swim code's poses
HEADISH = re.compile(r"^(Head|Eye|Pupil|Horn|Whisker|Mouth|Antenna|Snout|Teeth|Crown|Crest|Claw|Neck|Shell)")


def posed(f, ph, amp=1.0):
    """the parts of a fish in the middle of a stroke, joints worked out like client/Animator.luau does it"""
    segs, loose = {}, []
    for k, g in f.parts.items():
        m = re.match(r"([A-Za-z]+\d+)_(\d+)", k)
        if m:
            segs.setdefault(m[1], {}).setdefault(int(m[2]), []).append(k)
        else:
            loose.append(k)
    box = lambda ks: (lambda bs: (np.min([b[0] for b in bs], 0), np.max([b[1] for b in bs], 0)))([b for b in [(f.parts[k].v.min(0), f.parts[k].v.max(0)) for k in ks]
                                                                                                   if np.prod(b[1] - b[0]) >= 0.4 * max(np.prod(f.parts[k].v.max(0) - f.parts[k].v.min(0)) for k in ks)])
    body = box([k for k in loose if re.match(r"Head(_belly)?__", k)] or loose)
    into = lambda p, b: np.minimum(np.maximum(p, b[0]), b[1])
    mid = lambda b: (b[0] + b[1]) / 2
    meet = lambda a, b: (np.maximum(a[0], b[0]) + np.minimum(a[1], b[1])) / 2
    out = dict(f.parts)
    rot = lambda ax, a, p: T(*p) @ axis_turn(ax, a) @ T(*(-np.asarray(p)))
    allv = np.concatenate([g.v for g in f.parts.values()])
    size = allv.max(0) - allv.min(0)
    arms = {}
    for nm, sg in segs.items():
        ks = sorted(sg)
        B = [box(sg[k]) for k in ks]
        J = [None] + [meet(B[i - 1], B[i]) for i in range(1, len(B))]
        J[0] = meet(body, B[0]) if nm.startswith("Spine") else into(mid(B[0]) * 2 - J[1], B[0]) if len(B) > 1 else into(mid(body), B[0])
        tip = into(mid(B[-1]) * 2 - J[-1], B[-1])
        arms[nm] = (ks, J, tip)
    hang = [(tip - J[0]) for nm, (ks, J, tip) in arms.items() if nm.startswith("Arm")]
    reach = sum(np.linalg.norm(h) for h in hang) or 1
    hv = np.sum(hang, 0) if hang else V(0, 0, 0)
    hg = np.linalg.norm(hv) / reach
    style = "star" if hg < 0.2 and size[2] < 0.4 * max(size[0], size[1]) else "octopus" if hg < 0.65 else "jelly"
    down = V(0, 0, -1) if hg < 0.2 else unit(hv)
    middle = np.mean([J[0] for nm, (ks, J, tip) in arms.items() if nm.startswith("Arm")], 0) if hang else None
    for nm, (ks, J, tip) in arms.items():
        M = np.eye(4)
        n = len(ks)
        for i, k in enumerate(ks):
            if nm.startswith("SpineV"):
                s = (i + 0.7) / (n + 0.5)
                up = abs((tip - J[0])[2]) > abs((tip - J[0])[1])
                a = (0.03 + 0.3 * s * s if up else 0.10 + 0.16 * s) * amp * math.sin(ph - 2.6 * s)
                last = 0 if i == 0 else prev
                M, prev = M @ rot((1, 0, 0), a - last, J[i]), a
            elif nm.startswith("Spine"):
                s = (i + 0.7) / (n + 0.5)
                lob = any(x.startswith("Leg") for x in arms)
                a = (0.26 * s * s if lob else 0.16 + 0.28 * s if n >= 7 else 0.08 + 0.42 * s) * amp * math.sin(ph - (1.2 if lob else 8.2 if n >= 7 else 5) * s)
                last = 0 if i == 0 else prev
                M, prev = M @ rot((1, 0, 0) if lob else (0, 0, 1), a - last, J[i]), a
            elif nm.startswith("Arm"):
                o = J[0] - middle
                o = o - down * (o @ down)
                if np.linalg.norm(o) < 0.02 * np.linalg.norm(size):
                    o = tip - middle
                    o = o - down * (o @ down)
                ax = np.cross(down, unit(o)) if np.linalg.norm(o) > 1e-3 else V(1, 0, 0)
                sp = lambda x: 0.5 - 0.5 * math.cos(x + 0.5 * math.cos(x))
                q = ph - i * (0.55 if style == "octopus" else 0.7)
                a = {"star": 0.12 * math.sin(ph), "octopus": (-0.5 if i == 0 else -0.26) * (1 - sp(q)) * amp, "jelly": (0.2 * sp(q) - (0.14 if i == 0 else 0.1)) * amp}[style]
                M = M @ rot(ax, a, J[i])
            elif nm.startswith("Leg"):
                sd = 1 if mid(box(segs[nm][ks[0]]))[0] > 0 else -1
                M = M @ rot((0, 1, 0), -sd * (0.25 if i == 0 else -0.3) * amp * max(0, math.sin(ph + int(nm[3:]) * math.pi)), J[i])
            elif nm.startswith("Flip"):
                sd = 1 if mid(box(segs[nm][ks[0]]))[0] > 0 else -1
                M = M @ rot((0, 1, 0), -sd * (0.48 if i == 0 else 0.24) * amp * math.sin(ph - i * 0.6) * (1 if nm in ("Flip1", "Flip2") else 0.3), J[i])
            for p in segs[nm][k]:
                out[p] = f.parts[p].xf(M)
    return out


def axis_turn(ax, a):
    x, y, z = unit(np.asarray(ax, float))
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[:3, :3] = [[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s], [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                 [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]]
    return m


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


def report(f):
    n, tr, lo, hi = stats(f)
    ey = np.concatenate([g.v for k, g in f.parts.items() if k.startswith("Eye")])
    eye = (ey.min(0)[1] + ey.max(0)[1]) / 2 - (lo[1] + hi[1]) / 2
    mp, mt = BUDGET[RARITY[f.name]]
    print(f"{f.name}: {n}/{mp} parts, {tr}/{mt} triangles, size {np.round(hi - lo, 2)}, eyes {eye:+.2f} ahead" + ("   <<<<<< OVER" if n > mp or tr > mt else "") + ("   <<<<<< LOOKS BACK" if eye < 0.02 else ""))
    thin = [k for k, g in f.parts.items() if (g.v.max(0) - g.v.min(0)).min() < 0.004]
    assert not thin, thin
    return n, tr


VIEWS = {"s": (-90, 4), "f": (0, 6), "t": (-60, 60), "b": (-150, 24), "l": (50, 12), "u": (-40, -25)}


def tiles():
    import bpy
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (400, 300) if quick else (720, 540), 8 if quick else 32)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    for f in build(picked()):
        t0 = time.time()
        report(f)
        if "list" in sys.argv:
            print("     " + ", ".join(f"{k} {len(f.parts[k].f)}" for k in sorted(f.parts, key=lambda k: -len(f.parts[k].f))))
        sfx = ""
        if arg("pose"):
            f.parts, sfx = posed(f, float(arg("pose"))), "_p" + arg("tag", "")
        objs = to_scene(bpy, f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "a").split("+"):
            az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}_{v}{sfx}.png")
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
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8d.py (export). Puts the 16 rebuilt shells, stars and soft animals into the game."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 8d"), ("local KEEP_OLD_VIEW = true", "local KEEP_OLD_VIEW = false"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def backdrop(w, h, top=(126, 200, 226), low=(40, 112, 168)):
    from PIL import Image
    t = np.linspace(0, 1, h)[:, None, None]
    im = np.array([[top]]) * (1 - t) + np.array([[low]]) * t
    return Image.fromarray(np.repeat(im, w, 1).astype("uint8")).convert("RGBA")


def look():
    """work in progress: the last tiles next to each other; vs = views across, per = fish per row"""
    from PIL import Image, ImageDraw
    vs = (arg("views") or "a").split("+")
    names = picked()
    w = int(arg("w", "400"))
    h, per = w * 3 // 4, int(arg("per", "1"))
    im = backdrop(w * len(vs) * per, h * ((len(names) + per - 1) // per))
    d = ImageDraw.Draw(im)
    for j, n in enumerate(names):
        for i, v in enumerate(vs):
            p = os.path.join(TILES, f"{n.replace(' ', '')}_{v}.png")
            if os.path.exists(p):
                im.alpha_composite(Image.open(p).convert("RGBA").resize((w, h), Image.LANCZOS), ((j % per * len(vs) + i) * w, j // per * h))
        d.text((j % per * len(vs) * w + 6, j // per * h + 4), n, fill="white")
    im.convert("RGB").save(arg("out") or os.path.join(TILES, "look.png"))


def sheet():
    """4 x 4, name and rarity over each fish"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    names, w, h, top = list(ALL), 480, 360, 64
    im = backdrop(4 * w, 4 * (h + top), (112, 186, 214), (34, 92, 146))
    d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x, y = i % 4 * w, i // 4 * (h + top)
        im.alpha_composite(Image.open(os.path.join(TILES, n.replace(" ", "") + "_a.png")).convert("RGBA").resize((w, h), Image.LANCZOS), (x, y + top - 6))
        d.text((x + w / 2, y + 22), n, font=font(25), fill="white", anchor="mm", stroke_width=2, stroke_fill=(14, 40, 70))
        d.text((x + w / 2, y + 48), RARITY[n], font=font(16), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(14, 40, 70))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet", "look")), None)
    if mode:
        globals()[mode]()
