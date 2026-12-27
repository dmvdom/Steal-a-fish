"""Fish batch 4: 32 of the 180 collectable fish rebuilt from scratch (serpents, dragons, eels, boxfish,
seahorses, crabs and the Secret stars). Same rules as batch 3, so they drop into the game the same way:
  * objects are named "<Fish>--<Piece>__c<RRGGBB>[__n|__g]" (n = neon, g = glass), nose toward +Y, Z up
  * "Spine1_<n>" = body segments nose to tail (SpineV1 = up-and-down swimmers), Arm/Leg/Wing<n>_<seg> = limbs
Every body is lofted in one go and cut up afterwards, keeping the normals of the whole, so the joints
between segments don't show; each segment also reaches a little way into the one before it, so no gap
opens when the body bends.

    sh assets/blender/run.sh fish_batch4.py export                     the .glb, .blend, manifest, import script
    sh assets/blender/run.sh fish_batch4.py tiles [part=1/4] [only=Nessie,Oarfish] [quick]   preview tiles
    sh assets/blender/run.sh fish_batch4.py oldtiles [part=1/4]        the fish they replace, same light
    python assets/blender/fish_batch4.py sheet                         puts the tiles together (needs Pillow)
"""
import json
import math
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB4_TMP") or os.environ.get("TEMP", "/tmp"), "fb4prev")
TAU = 2 * math.pi
rad = math.radians
SPACING = 16.0


def V(*p):
    return np.array(p, dtype=float)


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def hx(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


WHITE, INK = (255, 255, 255), (16, 16, 24)
BONE = (255, 246, 222)
MAW = (150, 34, 58)
PREVIEW = [False]
LOD = [1.0]  # detail of round shapes; a fish with a lot on it (three heads) turns it down


def few(n, least=5):
    return max(least, int(round(n * LOD[0])))


# ------------------------------------------------------------------------------- geometry
class Geo:
    """Triangles with a normal per corner point (flat faces own their points)."""

    def __init__(self, v, n, f):
        self.v, self.n, self.f = np.asarray(v, float).reshape(-1, 3), np.asarray(n, float).reshape(-1, 3), np.asarray(f, int).reshape(-1, 3)

    def xf(self, m):
        r = m[:3, :3]
        n = self.n @ np.linalg.inv(r)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        return Geo(self.v @ r.T + m[:3, 3], n, self.f)

    def mirror(self):
        return self.xf(np.diag([-1.0, 1, 1, 1]))


def join(*geos):
    vs, ns, fs, k = [], [], [], 0
    for g in geos:
        vs.append(g.v), ns.append(g.n), fs.append(g.f + k)
        k += len(g.v)
    return Geo(np.concatenate(vs), np.concatenate(ns), np.concatenate(fs))


def both(g):
    return join(g, g.mirror())


def T(x=0, y=0, z=0):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def S(x, y=None, z=None):
    return np.diag([x, x if y is None else y, x if z is None else z, 1.0])


def R(axis, deg):
    a = rad(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    m[i, i] = m[j, j] = c
    m[i, j], m[j, i] = -s, s
    return m


def frame(pos, out, up=(0, 0, 1)):
    """local +Z = out, +Y as close to `up` as it gets"""
    z = unit(np.asarray(out, float))
    up = np.asarray(up, float)
    if abs(z @ unit(up)) > 0.98:
        up = V(0, 1, 0)
    y = unit(up - z * (z @ up))
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, pos
    return m


def smooth(v, f, centre=None):
    """vertex normals over welded points; `centre` (a point per vertex) says which way is out"""
    keys, inv = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    acc = np.zeros((len(keys), 3))
    for k in range(3):
        np.add.at(acc, inv[f[:, k]], fn)
    n = acc[inv]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    if centre is not None and np.sum(n * (v - centre)) < 0:
        n = -n
    return n


def grid_faces(n, m, wrap):
    f = []
    for i in range(n - 1):
        for j in range(m if wrap else m - 1):
            a, b = i * m + j, i * m + (j + 1) % m
            f += [(a, b, b + m), (a, b + m, a + m)]
    return np.array(f, int).reshape(-1, 3)


def flat(v, f, centre=None, out=None):
    """every face its own shade"""
    v = np.asarray(v, float)
    f = np.asarray(f, int).reshape(-1, 3)
    p = v[f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    ref = out if out is not None else (p.mean(1) - (v.mean(0) if centre is None else centre))
    n *= np.where(np.sum(n * ref, axis=1) < 0, -1.0, 1.0)[:, None]
    return Geo(p.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(len(f) * 3).reshape(-1, 3))


def ell(c, r, seg=14, rings=9, m=None):
    r = (r, r, r) if np.isscalar(r) else r
    seg, rings = few(seg, 6), few(rings, 5)
    p = [[(math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)) for a in np.linspace(0, TAU, seg, endpoint=False)] for b in np.linspace(0, math.pi, rings)]
    p = np.array(p).reshape(-1, 3)
    g = Geo(p, p, grid_faces(rings, seg, True)).xf(S(*r))
    return (g.xf(m) if m is not None else g).xf(T(*c))


def dome(out, r, ang, seg=16, rings=3):
    """a patch of a ball of radius r round the direction `out`"""
    seg = few(seg, 6)
    p = [[(math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)) for a in np.linspace(0, TAU, seg, endpoint=False)] for b in np.linspace(0, rad(ang), rings + 1)]
    p = np.array(p).reshape(-1, 3)
    g = Geo(p, p, grid_faces(rings + 1, seg, True)).xf(frame((0, 0, 0), out))
    return Geo(g.v * r, g.n, g.f)


def curve(pts, n):
    """Catmull-Rom through the points, n samples"""
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for u in np.linspace(0, len(p) - 3 - 1e-9, n):
        i = int(u)
        t = u - i
        a, b, c, d = p[i:i + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def lerp(ts, vs, t):
    """smooth-ish profile lookup through (t, value) pairs"""
    return float(np.interp(t, ts, vs))


def frames(path, side=None):
    d = np.gradient(path, axis=0)
    if np.allclose(path[0], path[-1]):  # a ring: both ends point the same way
        d[0] = d[-1] = path[1] - path[-2]
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    if side is not None:
        s = np.asarray(side, float) - d * (d @ np.asarray(side, float))[:, None]
        s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
        return d, s, np.cross(d, s)
    x = unit(np.cross(d[0], V(0, 0, 1) if abs(d[0][2]) < 0.9 else V(0, 1, 0)))
    xs = []
    for t in d:
        x = unit(x - t * (t @ x))
        xs.append(x)
    xs = np.array(xs)
    return d, xs, np.cross(d, xs)


def tube(path, r, seg=8, side=None, flatten=1.0, cap=True):
    """a tapered tube along a path; r = radius per point"""
    path = np.asarray(path, float)
    seg = few(seg)
    r = np.broadcast_to(np.asarray(r, float), (len(path),)).copy()
    d, s, u = frames(path, side)
    a = np.linspace(0, TAU, seg, endpoint=False)
    P = path[:, None] + s[:, None] * (np.cos(a)[None, :, None] * r[:, None, None]) + u[:, None] * (np.sin(a)[None, :, None] * r[:, None, None] * flatten)
    rings = [P[i] for i in range(len(path))]
    mids = [path[i] for i in range(len(path))]
    if cap:
        if r[0] > 0.004:
            rings.insert(0, np.repeat((path[0] - d[0] * r[0] * 0.45)[None], seg, 0)), mids.insert(0, path[0])
        if r[-1] > 0.004:
            rings.append(np.repeat((path[-1] + d[-1] * r[-1] * 0.6)[None], seg, 0)), mids.append(path[-1])
    v = np.concatenate(rings)
    f = grid_faces(len(rings), seg, True)
    return Geo(v, smooth(v, f, np.repeat(np.array(mids), seg, 0)), f)


def cone(p, q, r, seg=6, sharp=False, bend=None):
    """a spike from p to q"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    if bend is not None:
        return tube(curve([p, (p + q) / 2 + np.asarray(bend, float), q], 5), np.array([1, 0.86, 0.62, 0.33, 0.002]) * r, seg)
    if sharp:
        m = frame(p, q - p)
        h = np.linalg.norm(q - p)
        v = [(math.cos(a) * r, math.sin(a) * r, 0) for a in np.linspace(0, TAU, seg, endpoint=False)] + [(0, 0, h)]
        return flat(v, [(i, (i + 1) % seg, seg) for i in range(seg)]).xf(m)
    return tube(np.array([p, p + (q - p) * 0.5, q]), [r, r * 0.55, 0.002], seg)


def crystal(p, q, r, seg=6, tip=0.72):
    """a gem prism: a shaft with a pointed end"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    h = np.linalg.norm(q - p)
    ring = lambda k, z: [(math.cos(a) * r * k, math.sin(a) * r * k, z) for a in np.linspace(0, TAU, seg, endpoint=False)]
    v = ring(0.72, 0) + ring(1, h * tip) + [(0, 0, h)]
    f = []
    for i in range(seg):
        j = (i + 1) % seg
        f += [(i, j, j + seg), (i, j + seg, i + seg), (i + seg, j + seg, 2 * seg)]
    return flat(v, f).xf(frame(p, q - p))


def star(c, r, out=(1, 0, 0), points=5, thick=0.35, inner=0.45, up=(0, 0, 1)):
    v = [(0, 0, r * thick), (0, 0, -r * thick)]
    for i in range(points * 2):
        a = math.pi / 2 + math.pi * i / points
        k = r * (1 if i % 2 == 0 else inner)
        v.append((math.cos(a) * k, math.sin(a) * k, 0))
    n = points * 2
    f = [(0, 2 + i, 2 + (i + 1) % n) for i in range(n)] + [(1, 2 + i, 2 + (i + 1) % n) for i in range(n)]
    return flat(v, f).xf(frame(c, out, up))


def fin(rays, nrm, th=0.03, notch=0.84, vs=3, web=0.3, split=None):
    """A fin: rays = [(base, tip[, bend point])]. The rays stand out as ridges, the skin between them sinks
    in and is scalloped at the edge. split=0.7 returns (inner, outer) so the tips can have their own colour."""
    nrm = unit(np.asarray(nrm, float))
    cols = []
    for i, ry in enumerate(rays):
        b, t = np.asarray(ry[0], float), np.asarray(ry[1], float)
        m = np.asarray(ry[2], float) if len(ry) > 2 else (b + t) / 2
        if i:
            pb, pt, pm = cols[-1][:3]
            cols.append(((pb + b) / 2, (pb + b) / 2 + ((pt + t) / 2 - (pb + b) / 2) * notch, (pm + m) / 2, th * web))
        cols.append((b, t, m, th))
    cuts = list(np.linspace(0, 1, vs + 1)) if split is None else list(np.linspace(0, split, max(2, vs))) + [1.0]
    Q, W = [], []
    for k, (b, t, m, w) in enumerate(cols):
        edge = k in (0, len(cols) - 1)
        Q.append([b * (1 - v) ** 2 + 2 * m * v * (1 - v) + t * v * v for v in cuts])
        W.append([0.003 if (v >= 1 or edge) else w * (1 - v * 0.75) for v in cuts])
    Q, W = np.array(Q), np.array(W)[..., None]
    out = []
    n = len(cuts)
    spans = [(0, n)] if split is None else [(0, n - 1), (n - 2, n)]
    for j0, j1 in spans:
        parts = []
        for s in (1, -1):
            p = (Q + nrm * W * s)[:, j0:j1].reshape(-1, 3)
            fs = grid_faces(len(cols), j1 - j0, False)
            parts.append(flat(p, fs, out=np.repeat((nrm * s)[None], len(fs), 0)))
        out.append(join(*parts))
    return out[0] if split is None else tuple(out)


def fan(root, a, b, angs, lens, width=0.1, bend=(0, 0, 0), curl=0.0, **kw):
    """a fin whose rays spread from a root: ray i points along a cos + b sin"""
    root, a, b, bend = (np.asarray(q, float) for q in (root, a, b, bend))
    rays, n = [], len(angs)
    for i, (g, ln) in enumerate(zip(angs, lens)):
        d = a * math.cos(rad(g)) + b * math.sin(rad(g))
        side = -a * math.sin(rad(g)) + b * math.cos(rad(g))
        base = root + b * width * (i / max(n - 1, 1) - 0.5)
        tip = base + d * ln + bend * ln * ln
        rays.append((base, tip, base + d * ln * 0.55 - side * curl * ln))
    return fin(rays, np.cross(a, b), **kw)


# ------------------------------------------------------------------------------- a fish and its parts
class Fish:
    def __init__(self, name, view="side", cam=-52, tilt=17):
        self.name, self.view, self.cam, self.tilt = name, view, cam, tilt
        self.parts = {}

    def add(self, piece, geo, rgb, mat=""):
        """mat: "" plastic, "n" neon, "g" glass"""
        self.parts.setdefault(f"{piece}__c%02X%02X%02X" % tuple(int(c) for c in rgb) + (f"__{mat}" if mat else ""), []).append(geo)

    def done(self):
        out = {}
        for nm, gs in self.parts.items():
            g = join(*gs)
            p = g.v[g.f]
            fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            keep = np.linalg.norm(fn, axis=1) > 1e-8
            f, fn = g.f[keep].copy(), fn[keep]
            wrong = np.sum(fn * g.n[f].sum(1), axis=1) < 0
            f[wrong] = f[wrong][:, ::-1]
            used, inv = np.unique(f, return_inverse=True)  # (cutting leaves points behind that no face uses)
            out[nm] = weld(g.v[used], g.n[used], inv.reshape(-1, 3))
        self.parts = out
        return self


class Body:
    """A long body: a path from the nose end (t = 0) to the tail tip (t = 1) with a cross-section along it.
    prof = [(t, half width, up, down)]"""

    def __init__(self, path, prof, square=1.0, nose=0.0):
        P = curve(path, 400)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        self.length = d[-1]
        ts = np.linspace(0, 1, 401)
        self.P = np.stack([np.interp(ts * d[-1], d, P[:, k]) for k in range(3)], 1)
        self.d, self.s, self.u = frames(self.P, side=(1, 0, 0))
        self.square = square
        pr = np.array(prof, float)
        tt = np.linspace(0, 1, 401)
        k = np.ones(21) / 21
        self.prof = np.stack([np.convolve(np.pad(np.interp(tt, pr[:, 0], pr[:, c]), 10, mode="edge"), k, "valid") for c in (1, 2, 3)], 1)
        if nose:  # a round front end
            self.prof *= np.sqrt(np.maximum(1 - np.maximum(1 - tt / nose, 0) ** 2, 1e-4))[:, None]

    def _i(self, t):
        x = min(max(t, 0), 1) * 400
        i = min(int(x), 399)
        return i, x - i

    def get(self, arr, t):
        i, u = self._i(t)
        return arr[i] * (1 - u) + arr[i + 1] * u

    def c(self, t):
        return self.get(self.P, t)

    def up(self, t):
        return unit(self.get(self.u, t))

    def back(self, t):
        return unit(self.get(self.d, t))

    def pt(self, t, deg, grow=1.0):
        w, hu, hd = self.get(self.prof, t)
        ca, sa = math.cos(rad(deg)), math.sin(rad(deg))
        if self.square != 1:
            ca, sa = math.copysign(abs(ca) ** self.square, ca), math.copysign(abs(sa) ** self.square, sa)
        return self.c(t) + V(1, 0, 0) * ca * w * grow + self.up(t) * sa * (hu if sa > 0 else hd) * grow

    def nrm(self, t, deg):
        w, hu, hd = self.get(self.prof, t)
        ca, sa = math.cos(rad(deg)), math.sin(rad(deg))
        return unit(V(1, 0, 0) * ca / max(w, 0.01) + self.up(t) * sa / max(hu if sa > 0 else hd, 0.01))

    def seg(self, cuts, t):
        for k in range(len(cuts) - 1):
            if t <= cuts[k + 1]:
                return max(k, 0)
        return len(cuts) - 2


def body(f, b, cuts, back, belly=None, limb="Spine1", rings=4, nb=11, nl=5, low=205, armor=0.0, poke=0.07, bmat="", lmat="", first=None, name=None, rings0=None):
    """Cuts the body into <limb>_<k> pieces. back / belly: a colour or a function of the segment number;
    armor > 0 flares the rear edge of every segment like plates. first="Head" makes the front piece the head;
    name = one piece with exactly that name (necks); rings0 = more rings for the front piece, packed at the nose."""
    n = len(cuts) - 1
    b.names = [name or (first if first and k == 0 else f"{limb}_{k - (1 if first else 0)}") for k in range(n)]
    backs = back if callable(back) else (lambda k: back)
    bells = belly if callable(belly) else (lambda k: belly)
    if belly is None:
        ang = np.linspace(0, 360, nb + nl, endpoint=False) + 90
        low_cols = []
    else:
        ang = np.concatenate([np.linspace(540 - low, 360 + low, nb + 1) - 360, np.linspace(low, 540 - low, nl + 1)[1:-1]])
        low_cols = list(range(nb, nb + nl))
    m = len(ang)
    ts, own = [], []
    for k in range(n):
        us = np.linspace(0, 1, rings0 + 1) ** 1.9 if rings0 and k == 0 else np.linspace(0, 1, rings + 1)
        for t in (cuts[k] + (cuts[k + 1] - cuts[k]) * us)[(1 if k and not armor else 0):]:
            ts.append(t), own.append(k)

    def flare(i):
        if not armor:
            return 1.0
        k = own[i]
        x = (ts[i] - cuts[k]) / (cuts[k + 1] - cuts[k])
        return 1 + armor * (x - 0.5) * 2 * min(1, (1 - ts[i]) * 6)

    G = np.array([[b.pt(t, a, flare(i)) for a in ang] for i, t in enumerate(ts)])
    mids = np.array([b.c(t) for t in ts])
    if armor:
        N = np.zeros_like(G)
        for k in range(n):
            ii = [i for i in range(len(ts)) if own[i] == k]
            g = G[ii].reshape(-1, 3)
            N[ii] = smooth(g, grid_faces(len(ii), m, True), np.repeat(mids[ii], m, 0)).reshape(len(ii), m, 3)
    else:
        N = smooth(G.reshape(-1, 3), grid_faces(len(ts), m, True), np.repeat(mids, m, 0)).reshape(len(ts), m, 3)
    for k in range(n):
        i0 = min(i for i in range(len(ts)) if own[i] == k) - (1 if k and not armor else 0)
        i1 = max(i for i in range(len(ts)) if own[i] == k)
        for cols, col, mt, nm in (([c for c in range(m) if c not in low_cols], backs(k), bmat, ""), (low_cols, bells(k), lmat, "_belly")):
            if not cols:
                continue
            v, nn, fs = [], [], []
            for i in range(i0, i1):
                for c in cols:
                    c2 = (c + 1) % m
                    q = len(v)
                    v += [G[i, c], G[i, c2], G[i + 1, c2], G[i + 1, c]]
                    nn += [N[i, c], N[i, c2], N[i + 1, c2], N[i + 1, c]]
                    fs += [(q, q + 1, q + 2), (q, q + 2, q + 3)]
            f.add(b.names[k] + nm, weld(v, nn, fs), col, mt)
        if armor and k < n - 1:  # close the open rear of the plate, or you could look inside it
            e = b.c(cuts[k + 1])
            rim = np.concatenate([G[i1], np.repeat((e + b.back(cuts[k + 1]) * 0.004)[None], m, 0)])
            f.add(b.names[k], Geo(rim, np.repeat(b.back(cuts[k + 1])[None], 2 * m, 0), [(c, (c + 1) % m, m) for c in range(m)]), backs(k), bmat)
        # the part that reaches into the piece in front, so a bend never shows a gap
        t0 = cuts[k]
        o = b.c(t0)
        sz = float(np.mean(b.get(b.prof, t0)))
        if k:
            dt = min(0.34 * sz / max(np.linalg.norm(b.c(t0 + 0.01) - b.c(t0 - 0.01)) / 0.02, 1e-6), 0.7 * (cuts[k] - cuts[k - 1]))
            t1 = t0 - dt
            for cols, col, mt, nm in (([c for c in range(m) if c not in low_cols], backs(k), bmat, ""), (low_cols, bells(k), lmat, "_belly")):
                for c in cols:
                    a0, a1 = ang[c], ang[(c + 1) % m]
                    q = np.array([b.pt(t0, a0, 0.985 - armor), b.pt(t0, a1, 0.985 - armor), b.pt(t1, a1, 0.95 - armor), b.pt(t1, a0, 0.95 - armor), b.c(t1)])
                    nn = np.array([unit(q[0] - o), unit(q[1] - o), unit(q[2] - q[4]), unit(q[3] - q[4]), -b.back(t1)])
                    f.add(b.names[k] + nm, Geo(q, nn, [(0, 1, 2), (0, 2, 3), (3, 2, 4)]), col, mt)
            continue
        fwd = -b.back(t0)
        ring = np.array([b.pt(t0, a, 0.97) for a in ang[::2]])
        r2 = np.array([o + (p - o) * 0.8 + fwd * poke * sz / 0.3 for p in ring])
        r3 = np.repeat((o + fwd * poke * 1.5 * sz / 0.3)[None], len(ring), 0)
        vv = np.concatenate([ring, r2, r3])
        ff = grid_faces(3, len(ring), True)
        f.add(b.names[k], Geo(vv, smooth(vv, ff, np.repeat((o - fwd * 0.1)[None], len(vv), 0)), ff), backs(k), bmat)
    # close the tail tip
    e = b.c(1.0)
    f.add(b.names[-1], ell(e, max(0.012, float(np.mean(b.get(b.prof, 1.0))) * 0.96), 8, 5), backs(n - 1), bmat)


def weld(v, n, f):
    v, n, f = np.array(v), np.array(n), np.array(f)
    key = np.round(np.hstack([v, n]), 5)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return Geo(v[first], n[first], inv.reshape(-1)[f])


def ridge(f, b, cuts, h, rgb, per=3, lean=0.5, th=0.026, notch=0.8, tag="fin", mat="", t0=0.0, t1=1.0, tips=None, tmat="n", tips_to=1.0, deg=90, sink=0.88, vs=2):
    """A crest down the back, one piece per segment, the pieces meet at the joints. h(t) = height;
    rgb: colour or function of the segment. tips = colour for the outer third (of the segments before tips_to)."""
    col = rgb if callable(rgb) else (lambda k: rgb)
    for k in range(len(cuts) - 1):
        a, c = max(cuts[k], t0), min(cuts[k + 1], t1)
        if c - a < 0.01:
            continue
        rays = []
        for t in np.linspace(a, c, per):
            p = b.pt(t, deg, sink)
            n = b.nrm(t, deg)
            hh = h(t) + float(np.linalg.norm(b.pt(t, deg) - p))
            tip = p + n * hh + b.back(t) * hh * lean
            rays.append((p, tip, p + n * hh * 0.6 + b.back(t) * hh * lean * 0.15))
        side = V(1, 0, 0) if abs(math.cos(rad(deg))) < 0.5 else b.up((a + c) / 2)
        if tips is None or (a + c) / 2 > tips_to:
            f.add(f"{b.names[k]}_{tag}", fin(rays, side, th=th, notch=notch, vs=vs), col(k), mat)
        else:
            i, o = fin(rays, side, th=th, notch=notch, vs=vs, split=0.66)
            f.add(f"{b.names[k]}_{tag}", i, col(k), mat)
            f.add(f"{b.names[k]}_tip", o, tips(k) if callable(tips) else tips, tmat)


def band(f, b, cuts, ta, tb, rgb, a0=-90, a1=270, grow=1.03, seg=16, tag="mark", mat="", n=2):
    """a stripe lying on the skin"""
    full = a1 - a0 >= 360
    ang = np.linspace(a0, a1, seg + 1)[: seg if full else seg + 1]
    ts = [ta] + list(np.linspace(ta, tb, n + 1)) + [tb]
    gr = [0.97] + [grow] * (n + 1) + [0.97]
    G = np.array([[b.pt(t, a, g) for a in ang] for t, g in zip(ts, gr)])
    if not full:
        G[:, 0] = [b.pt(t, ang[0], 0.97) for t in ts]
        G[:, -1] = [b.pt(t, ang[-1], 0.97) for t in ts]
    v = G.reshape(-1, 3)
    fs = grid_faces(len(ts), len(ang), full)
    f.add(f"{b.names[b.seg(cuts, (ta + tb) / 2)]}_{tag}", Geo(v, smooth(v, fs, np.repeat(np.array([b.c(t) for t in ts]), len(ang), 0)), fs), rgb, mat)


def patch(f, b, cuts, t, deg, dt, da, rgb, tag="mark", mat="", grow=1.022, seg=12, rings=2, turn=0.0, ragged=0.0, rng=None):
    """A flat marking lying on the skin: an oval dt (share of the length) by da degrees round (t, deg)."""
    a = np.linspace(0, TAU, seg, endpoint=False)
    k = 1 + (np.array([rng.uniform(-ragged, ragged) for _ in a]) if ragged else 0)
    rows = [(0.0, grow)] + [(q, grow) for q in np.linspace(0, 1, rings + 1)[1:]] + [(1.03, 0.97)]
    G = []
    for q, g in rows:
        x, y = np.cos(a) * q * k, np.sin(a) * q * k
        c, s = math.cos(rad(turn)), math.sin(rad(turn))
        G.append([b.pt(t + (x_ * c - y_ * s) * dt, deg + (x_ * s + y_ * c) * da, g) for x_, y_ in zip(x, y)])
    v = np.array(G).reshape(-1, 3)
    n = np.repeat(b.nrm(t, deg)[None], len(v), 0)
    fs = grid_faces(len(rows), seg, True)
    sm = smooth(v, fs)
    sm = sm if np.sum(sm * n) > 0 else -sm
    # triangles go to the segment they lie on, so a marking can cross a joint
    ts = np.array([t + (math.cos(w) * q * c_ * math.cos(rad(turn)) - math.sin(w) * q * c_ * math.sin(rad(turn))) * dt for q, _ in rows for w, c_ in zip(a, np.broadcast_to(k, a.shape))])
    own = np.array([b.seg(cuts, x) for x in ts[fs].mean(1)])
    for o in np.unique(own):
        f.add(f"{b.names[o]}_{tag}", Geo(v, sm, fs[own == o]), rgb, mat)



def paint(f, b, cuts, skin, blobs, rgb, tag="mark", mat=""):
    """Big markings cut out of the skin itself, so nothing can poke through: every blob is (t, degrees round,
    half length as a share of the body, half width in degrees). skin = the colour of the back pieces."""
    ts = np.linspace(0, 1, 241)
    cs, ups = np.array([b.c(t) for t in ts]), np.array([b.up(t) for t in ts])

    def height(x, y, z):
        p = np.stack([x, y, z], 1)
        i = np.argmin(((p[:, None] - cs[None]) ** 2).sum(2), 1)
        d = p - cs[i]
        a = np.degrees(np.arctan2((d * ups[i]).sum(1), d[:, 0]))
        h = np.full(len(p), -9.0)
        for n, (t, deg, dt, da) in enumerate(blobs):
            u, v = (ts[i] - t) / dt, ((a - deg + 180) % 360 - 180) / da
            h = np.maximum(h, 1 + 0.10 * np.sin(3 * np.arctan2(v, u) + n * 2.1) - np.hypot(u, v))
        return h + 1e-6
    for k, nm in enumerate(b.names):
        key = f"{nm}__c%02X%02X%02X" % tuple(skin(k) if callable(skin) else skin)
        keep = []
        for g in f.parts[key]:
            on, off = cut_geo(g, height)
            keep.append(off)
            if len(on.f):
                f.add(f"{nm}_{tag}", on, rgb, mat)
        f.parts[key] = keep

def dot(b, t, deg, size, flatten=0.3, seg=8, rings=5):
    return ell((0, 0, 0), (size, size, size * flatten), seg, rings).xf(frame(b.pt(t, deg, 1.0), b.nrm(t, deg), b.back(t)))


# ------------------------------------------------------------------------------- faces
def eye(pos, out, size, look=(0.0, 0.0), bulge=0.72, iris=46, pupil=29, slit=1.0, lid=None, tilt=0, low=None, up=(0, 0, 1)):
    """One big glossy eye as {part: geo}. lid = how far the upper lid comes down (0 open .. 1 shut),
    tilt > 0 = cross, < 0 = gentle; low = the same for the lower lid."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = V(look[0], look[1], 1)
    res = {"Eye": dome((0, 0, 1), 1, 104, 16, 6), "Socket": dome((0, 0, -1), 1.075, 99, 14, 4), "Iris": dome(g, 1.018, iris, 18, 3)}
    p = dome((0, 0, 1), 1.036, pupil, 16, 2)
    if slit != 1.0:
        q = p.v.copy()
        q[:, 0] *= slit
        q[:, 1] *= 1.25
        q[:, 2] = np.sqrt(np.maximum(1.036 ** 2 - q[:, 0] ** 2 - q[:, 1] ** 2, 0))
        p = Geo(q, p.n, p.f)
    res["Pupil"] = p.xf(frame((0, 0, 0), g))
    res["Shine"] = join(dome(g / np.linalg.norm(g) + V(0.30, 0.36, 0), 1.06, 11.5, 10, 2), dome(g / np.linalg.norm(g) + V(-0.26, -0.28, 0), 1.055, 6, 8, 1))
    if lid is not None:
        edge = 62 - 78 * lid  # degrees above the middle where the lid ends
        res["Lid"] = lidgeo(edge, 100, 1.09).xf(R("z", -tilt))
    if low is not None:
        res["Lid"] = join(*([res["Lid"]] if "Lid" in res else []), lidgeo(62 - 78 * low, 100, 1.085).xf(R("z", 180 + tilt * 0.3)))
    return {k: v.xf(E) for k, v in res.items()}


def lidgeo(edge, top, r):
    """a slice of a ball from elevation `edge` (at the front) round to the top"""
    el = [edge - 6] + list(np.linspace(edge, top, 5))
    rr = [r * 0.985] + [r] * 5
    P = []
    for e, k in zip(el, rr):
        row = []
        for a in np.linspace(-100, 100, 11):
            # turn the great circle through both eye corners by e
            x, z = math.sin(rad(a)), math.cos(rad(a))
            row.append((x * k, z * math.sin(rad(e)) * k, z * math.cos(rad(e)) * k))
        P.append(row)
    v = np.array(P).reshape(-1, 3)
    fs = grid_faces(len(el), 11, False)
    return Geo(v, smooth(v, fs, np.zeros_like(v)), fs)


def eyes(f, pos, out, size, iris=(60, 150, 230), white=WHITE, glow=False, lid_rgb=None, sides=(1, -1), pupil_rgb=INK, m=None, lidpart="Head", iris_deg=46, **kw):
    e = eye(pos, out, size, iris=iris_deg, **kw)
    for s in sides:
        for k, g in e.items():
            g = g if s > 0 else g.mirror()
            g = g.xf(m) if m is not None else g
            if k == "Eye":
                f.add("Eye", g, white)
            elif k == "Iris":
                f.add("Eye_iris", g, iris, "n" if glow else "")
            elif k == "Pupil":
                f.add("Pupil", g, pupil_rgb)
            elif k == "Shine":
                f.add("Eye_shine", g, WHITE, "n")
            elif lid_rgb:
                f.add(lidpart, g, lid_rgb)


def loft(st, n=14, seg=18, square=1.0, low=None):
    """Heads: st = rows of (y, centre z, up, down, half width), back to front. low = (a0, a1, y0) splits off
    the angles a0..a1 as a second geo. Returns geo or (upper, lower)."""
    st = np.array(st, float)
    n, seg = few(n, 6), few(seg, 8)
    d = np.concatenate([[0], np.cumsum(np.abs(np.diff(st[:, 0])) + 0.4 * np.abs(np.diff(st[:, 2])))])
    dense = np.stack([np.interp(np.linspace(0, d[-1], 200), d, st[:, k]) for k in range(5)], 1)
    k = np.ones(13) / 13
    sm = np.stack([np.convolve(np.pad(dense[:, c], 6, mode="edge"), k, "valid") for c in range(5)], 1)
    sm[0], sm[-1] = st[0], st[-1]
    rows = sm[np.round(np.linspace(0, 199, n)).astype(int)]
    if low is None:
        ang = np.linspace(0, 360, seg, endpoint=False) + 90
        cl = []
    else:
        a0, a1 = low
        nl = max(4, int(round(seg * (a1 - a0) / 360)))
        ang = np.concatenate([np.linspace(a1 - 360, a0, seg - nl + 1), np.linspace(a0, a1, nl + 1)[1:-1]])
        cl = list(range(seg - nl, seg))
    m = len(ang)
    G = []
    for y, z, hu, hd, w in rows:
        row = []
        for a in ang:
            ca, sa = math.cos(rad(a)), math.sin(rad(a))
            ca, sa = math.copysign(abs(ca) ** square, ca), math.copysign(abs(sa) ** square, sa)
            row.append((ca * w, y, z + sa * (hu if sa > 0 else hd)))
        G.append(row)
    G = np.array(G)
    ends = [np.repeat(V(0, rows[0][0], rows[0][1])[None], m, 0)], [np.repeat(V(0, rows[-1][0] + 0.004, rows[-1][1])[None], m, 0)]
    G = np.concatenate([ends[0][0][None], G, ends[1][0][None]])
    mids = np.concatenate([[V(0, rows[0][0], rows[0][1])], np.stack([rows[:, 0] * 0, rows[:, 0], rows[:, 1]], 1), [V(0, rows[-1][0], rows[-1][1])]])
    v = G.reshape(-1, 3)
    fs = grid_faces(len(G), m, True)
    N = smooth(v, fs, np.repeat(mids, m, 0))
    if low is None:
        return Geo(v, N, fs)
    col = np.array([c for i in range(len(G) - 1) for c in range(m) for _ in (0, 1)])
    lowm = np.isin(col, cl)
    return Geo(v, N, fs[~lowm]), Geo(v, N, fs[lowm])


def teeth(xs, base, tip, r, seg=5):
    return join(*[cone(np.asarray(base(x)), np.asarray(tip(x)), r(x) if callable(r) else r, seg, sharp=True) for x in xs])


def horn(pts, r, n=8, seg=7, rings=0.0):
    p = curve(pts, n)
    t = np.linspace(0, 1, n)
    rr = r * (1 - t) ** 0.8
    if rings:
        rr = rr * (1 + rings * np.where(np.arange(n) % 2 == 0, 1, -1))
    rr[-1] = 0.003
    return tube(p, rr, seg)


def ribbon(pts, r, n=9, seg=6):
    p = curve(pts, n)
    return tube(p, np.append(r * (1 - np.linspace(0, 1, n)[:-1] * 0.8), 0.004), seg)


def antler(root, size=1.0, spread=0.5):
    """a branching dragon antler on the right side"""
    root = np.asarray(root, float)
    p = lambda x, y, z: root + V(x, y, z) * size
    s = spread
    return join(horn([root, p(0.16 * s, -0.22, 0.24), p(0.34 * s, -0.5, 0.42), p(0.36 * s, -0.82, 0.70)], 0.062 * size, 8, 7),
                horn([p(0.17 * s, -0.24, 0.26), p(0.30 * s, -0.16, 0.44), p(0.32 * s, -0.12, 0.62)], 0.042 * size, 5, 6),
                horn([p(0.33 * s, -0.5, 0.42), p(0.5 * s, -0.66, 0.40), p(0.62 * s, -0.84, 0.44)], 0.036 * size, 5, 6))


def dragon_head(f, m, back, belly, snout=1.0, wide=1.0, gape=13, iris=(255, 200, 40), glow=False, eyesize=0.2, lid=0.3, tilt=16, slit=0.62,
                mouth=MAW, mouth_mat="", tongue=None, tooth=BONE, fang=1.0, nr=0.3, lid_rgb=None, look=(0.12, 0.0), low=None, brow=None, ntooth=5, jaw_rgb=None, eye_at=None, nostril=None):
    """A chunky toy dragon's head. Local space: the neck joint at the origin, +Y = forward."""
    L = 0.46 * snout
    w = wide
    st = [(-0.34, 0, nr, nr * 0.96, nr * 0.96), (-0.06, 0.03, 0.39, 0.33, 0.41 * w), (0.13, 0.05, 0.40, 0.19, 0.43 * w), (0.30, 0.03, 0.31, 0.12, 0.37 * w),
          (0.34 + L * 0.42, -0.01, 0.20, 0.09, 0.28 * w), (0.34 + L * 0.82, -0.01, 0.215, 0.08, 0.275 * w), (0.34 + L * 1.06, -0.02, 0.17, 0.075, 0.22 * w), (0.34 + L * 1.18, -0.03, 0.05, 0.04, 0.09 * w)]
    top, bot = loft(st, 15, 20, 0.88, low=(205, 335))
    f.add("Head", top.xf(m), back)
    f.add("Head_belly", bot.xf(m), belly)
    j = m @ T(0, 0.02, -0.15) @ R("x", -gape)
    J = 0.32 + L * 1.02
    jaw = loft([(-0.12, 0.0, 0.05, 0.12, 0.31 * w), (0.12, -0.02, 0.04, 0.15, 0.37 * w), (0.34, -0.02, 0.03, 0.12, 0.29 * w), (J * 0.8, -0.01, 0.03, 0.09, 0.235 * w), (J * 0.96, 0.0, 0.03, 0.07, 0.17 * w), (J * 1.04, 0.0, 0.012, 0.02, 0.06 * w)], 11, 16, 0.9)
    f.add("Head_belly", jaw.xf(j), jaw_rgb or belly)
    f.add("Mouth", ell((0, 0.10 + J * 0.36, -0.115 - gape * 0.0022), (0.30 * w, J * 0.52, 0.045 + gape * 0.0032), 14, 7, R("x", -gape * 0.5)).xf(m), mouth, mouth_mat)
    if tongue:
        f.add("Mouth_tongue", ell((0, J * 0.58, 0.035), (0.10 * w, J * 0.36, 0.028), 10, 6, R("x", 5)).xf(j), tongue)
    width = lambda y: np.interp(y, [0.13, 0.30, 0.34 + L * 0.42, 0.34 + L * 0.82, 0.34 + L * 1.06], [0.43 * w, 0.37 * w, 0.28 * w, 0.275 * w, 0.2 * w])
    if ntooth:
        ys = np.linspace(0.30, 0.34 + L * 0.98, ntooth)
        big = lambda y: (0.075 + 0.085 * fang * (y > 0.34 + L * 0.72))
        up = join(*[cone((width(y) * 0.86, y, -0.055), (width(y) * 0.88, y + 0.015, -0.065 - big(y)), 0.03 + 0.012 * fang * (y > 0.34 + L * 0.72), 5, sharp=True) for y in ys])
        dn = join(*[cone((width(y) * 0.74, y, 0.02), (width(y) * 0.78, y, 0.095), 0.026, 5, sharp=True) for y in ys[:-1] + 0.05]).xf(T(0, 0, 0))
        f.add("Teeth", both(up).xf(m), tooth)
        f.add("Teeth", both(dn).xf(j), tooth)
    nos = both(ell((0.115 * w, 0.34 + L * 0.93, 0.165), (0.055, 0.075, 0.045), 8, 5))
    f.add("Head", nos.xf(m), back)
    f.add("Horns" if nostril else "Head_nostril", both(ell((0.125 * w, 0.34 + L * 1.02, 0.17), (0.026, 0.03, 0.02), 6, 5)).xf(m), nostril or shade(back, 0.35))
    ep = eye_at or (0.335 * w, 0.20, 0.215)
    eyes(f, ep, (0.86, 0.46, 0.22), eyesize, iris=iris, glow=glow, lid_rgb=lid_rgb or back, lid=lid, tilt=tilt, slit=slit, look=look, low=low, m=m, lidpart="Head_lid" if lid_rgb else "Head")
    if brow:
        f.add(brow[0], both(horn([(0.30 * w, 0.36, 0.36), (0.37 * w, 0.12, 0.46), (0.42 * w, -0.16, 0.56)], brow[2], 6, 6)).xf(m), brow[1])


# ------------------------------------------------------------------------------- shared pieces
def cuts_of(n, first=0.0):
    return list(np.linspace(first, 1.0, n + 1))


# neck joint first; the head goes on the front end
PATHS = {
    "proud": [(0, 0.10, 0.62), (0, -0.22, 0.34), (0, -0.62, 0.02), (0, -1.15, -0.08), (0, -1.75, 0.18), (0, -2.30, 0.26), (0, -2.85, 0.02), (0, -3.30, 0.10)],
    "humps": [(0, 0.10, 0.50), (0, -0.20, 0.20), (0, -0.62, -0.06), (0, -1.10, 0.14), (0, -1.55, 0.34), (0, -2.05, 0.10), (0, -2.50, -0.06), (0, -2.98, 0.20), (0, -3.30, 0.46)],
    "calm": [(0, 0.10, 0.22), (0, -0.40, 0.10), (0, -1.05, 0.0), (0, -1.75, 0.08), (0, -2.45, 0.12), (0, -3.20, 0.0)],
}
PATHS = {k: [(x, y * 0.93, z * 1.18) for x, y, z in v] for k, v in PATHS.items()}
STOUT = [(0, 0.29, 0.31, 0.29), (0.12, 0.35, 0.37, 0.35), (0.34, 0.395, 0.41, 0.385), (0.6, 0.31, 0.32, 0.30), (0.82, 0.18, 0.19, 0.18), (1, 0.06, 0.065, 0.06)]


def headmat(b, pitch=0.0, s=1.0):
    """puts a head on the front end of a body, level but for `pitch`"""
    return T(*b.c(0.0)) @ R("x", pitch) @ S(s)


def side_fins(f, b, t, length, rgb, n=6, a0=4, a1=78, deg=-18, back=0.35, droop=-0.18, width=0.3, name="pectoral", shape=None, lift=0.1, tips=None, tmat="n", mat="", on=None, **kw):
    """a pair of paddles, one part each so they flap on their own (on = a body part they join instead)"""
    root = b.pt(t, deg, 0.8)
    a, c = unit(V(1, -back * 0.3, lift)), unit(V(0, -1, -0.12))
    angs = np.linspace(a0, a1, n)
    x = np.linspace(0, 1, n)
    lens = length * (shape(x) if shape else (1 - 0.42 * x))
    g = fan(root, a, c, angs, lens, width=width, bend=(0, 0, droop / max(length, 0.2)), curl=0.10, split=0.7 if tips else None, **kw)
    left = T(2 * b.c(t)[0])  # the other one sits across the middle of the body, not of the world
    for s, tag in ((1, "R"), (-1, "L")):
        if on:
            f.add(on, g if s > 0 else g.mirror().xf(left), rgb, mat)
            continue
        for q, col, mt in (((g[0], rgb, mat), (g[1], tips, tmat)) if tips else ((g, rgb, mat),)):
            f.add(f"Fin_{name}_{tag}", q if s > 0 else q.mirror().xf(left), col, mt)


def tail_fan(f, b, cuts, lens, angs, rgb, width=0.12, tips=None, tmat="n", at=0.97, mat="", tag="fin", curl=0.0, **kw):
    a, u = b.back(at), b.up(at)
    g = fan(b.c(at), a, u, angs, lens, width=width, split=0.68 if tips else None, curl=curl, **kw)
    if tips:
        f.add(f"{b.names[-1]}_{tag}", g[0], rgb, mat)
        f.add(f"{b.names[-1]}_tip", g[1], tips, tmat)
    else:
        f.add(f"{b.names[-1]}_{tag}", g, rgb, mat)


def ear_fins(f, m, rgb, size=0.5, name="Crest", at=(0.33, -0.12, 0.10), n=5, a0=-28, a1=62, mat="", back=0.62, tips=None):
    """a fan behind each cheek"""
    a, c = unit(V(0.75, -back, 0.1)), V(0, 0, 1)
    lens = size * np.sin(np.linspace(0.75, 2.4, n))
    g = fan(at, a, c, np.linspace(a0, a1, n), lens, width=0.24, split=0.68 if tips else None)
    if tips:
        f.add(name, both(g[0]).xf(m), rgb, mat)
        f.add(name + "Tip", both(g[1]).xf(m), tips, "n")
    else:
        f.add(name, both(g).xf(m), rgb, mat)


def hump(*pk):
    """height profile through (t, h) points"""
    ts, hs = zip(*pk)
    return lambda t: float(np.interp(t, ts, hs))


ALL = {}


def fish(name, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        return fn
    return deco


# ------------------------------------------------------------------------------- serpents and dragons
@fish("Leviathan")
def leviathan(f):
    c1, c2, c3 = (0, 150, 160), (0, 255, 230), (0, 74, 92)
    pale = (150, 236, 226)
    b = Body(PATHS["proud"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, c3, k / 14), pale, armor=0.05)
    m = headmat(b, 4, 1.16)
    dragon_head(f, m, c1, pale, snout=1.12, gape=17, iris=c2, glow=True, lid=0.42, tilt=20, fang=1.3, ntooth=6, nostril=c3)
    f.add("Horns", both(join(horn([(0.24, -0.02, 0.36), (0.36, -0.28, 0.56), (0.40, -0.66, 0.66), (0.34, -1.02, 0.62)], 0.105, 9, 7, 0.08),
                             horn([(0.36, -0.06, 0.18), (0.54, -0.28, 0.24), (0.62, -0.56, 0.22)], 0.07, 6, 6))).xf(m), c3)
    ear_fins(f, m, c3, 0.46, at=(0.36, -0.14, -0.06))
    ridge(f, b, cuts, hump((0, 0.24), (0.15, 0.50), (0.4, 0.52), (0.8, 0.28), (1, 0.12)), c2, per=3, lean=0.62, notch=0.62, mat="n")
    for k in range(3, 6):  # glowing spots down the flanks
        for d in (18, 162, 34, 146):
            t = cuts[k] + (0.30 if d in (18, 162) else 0.66) * (cuts[k + 1] - cuts[k])
            patch(f, b, cuts, t, d, 0.017 - 0.0014 * k, 10, c2, tag="glow", mat="n", seg=9, rings=1, grow=1.05)
    side_fins(f, b, 0.16, 0.95, c3, n=6)
    side_fins(f, b, 0.60, 0.45, c3, n=4, on="Spine1_5_fin", width=0.18)
    tail_fan(f, b, cuts, [0.62, 0.86, 0.72, 0.62, 0.72, 0.86, 0.62], [-68, -48, -24, 0, 24, 48, 68], c3, tips=c2)


@fish("Jade Leviathan")
def jade(f):
    c1, c2, c3, leaf = (26, 146, 100), (206, 255, 216), (255, 208, 64), (92, 220, 150)
    b = Body(PATHS["humps"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (14, 104, 84), k / 9), c2)
    m = headmat(b, 0, 1.18)
    dragon_head(f, m, c1, c2, snout=1.0, gape=10, iris=c3, lid=0.36, tilt=8, slit=0.7, fang=0.8, ntooth=4)
    f.add("Horns", both(antler((0.19, 0.0, 0.36), 1.0, 0.8)).xf(m), c3)
    # a mane of jade leaves, golden whiskers and beard
    mane = []
    for i, a in enumerate(np.linspace(-20, 200, 9)):
        d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        p = d * 0.32 + V(0, -0.08, 0)
        q = d * (0.66 if i % 2 else 0.56) + V(0, -0.60, 0)
        side = np.cross(d, V(0, 1, 0))
        mane.append(fin([(p - side * 0.05, q, p - side * 0.22 + (q - p) * 0.4), (p, q + d * 0.03, p + (q - p) * 0.45 + d * 0.06), (p + side * 0.05, q, p + side * 0.22 + (q - p) * 0.4)], d, th=0.05, notch=1.0, vs=4))
    f.add("Crest", join(*mane).xf(m), leaf)
    f.add("Horns", both(join(ribbon([(0.17, 0.84, 0.05), (0.44, 0.96, 0.12), (0.62, 0.70, -0.02), (0.74, 0.30, 0.10)], 0.032), ribbon([(0.11, 0.50, -0.34), (0.14, 0.50, -0.56), (0.08, 0.34, -0.74)], 0.05, 7))).xf(m), c3)
    f.add("Horns", ribbon([(0.0, 0.58, -0.34), (0.0, 0.60, -0.62), (0.0, 0.40, -0.86)], 0.06, 8).xf(m), c3)
    ridge(f, b, cuts, hump((0, 0.16), (0.3, 0.30), (0.7, 0.20), (1, 0.08)), c3, per=3, lean=0.35, notch=0.55, th=0.05)
    side_fins(f, b, 0.17, 0.80, leaf, n=6)
    side_fins(f, b, 0.62, 0.46, leaf, n=4, name="pelvic", width=0.18)
    tail_fan(f, b, cuts, [0.45, 0.62, 0.80, 0.90, 0.80, 0.62, 0.45], [-58, -38, -18, 0, 18, 38, 58], leaf, tips=c3, tmat="", tag="tail")


def hue(h, s=0.78, v=1.0):
    h = (h % 1.0) * 6
    i = int(h)
    x = h - i
    p, q, t = v * (1 - s), v * (1 - s * x), v * (1 - s * (1 - x))
    return tuple(int(255 * c) for c in [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6])


def streamer(a, r0=0.30, r1=0.62, back=0.86, w=0.13, y0=-0.02):
    """one ribbon of a mane, at the angle a round the neck"""
    d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
    side = np.cross(d, V(0, 1, 0))
    p, q = d * r0 + V(0, y0, 0), d * r1 + V(0, -back, 0)
    return fin([(p - side * w * 0.6, q - side * w * 0.2, p + d * 0.34 - side * w * 1.4 + V(0, -back * 0.3, 0)), (p, q - V(0, 0.08, 0), p + d * 0.42 + V(0, -back * 0.3, 0)), (p + side * w * 0.6, q + side * w * 0.2, p + d * 0.34 + side * w * 1.4 + V(0, -back * 0.3, 0))], d, th=0.05, notch=1.0, vs=4)


@fish("Rainbow Leviathan")
def rainbow(f):
    b = Body(PATHS["proud"], STOUT)
    cuts = cuts_of(9)
    cream, sun = (255, 250, 236), (255, 218, 64)
    body(f, b, cuts, lambda k: hue(0.93 + (k + 1) * 0.092, 0.74), cream)
    m = headmat(b, 2, 1.2)
    dragon_head(f, m, (255, 84, 160), cream, snout=0.86, wide=1.06, gape=12, iris=(40, 190, 255), eyesize=0.235, lid=0.16, tilt=-4, slit=0.9, fang=0.5, ntooth=4)
    f.add("Horns", join(horn([(0, 0.20, 0.42), (0, 0.40, 0.84), (0, 0.50, 1.18)], 0.11, 13, 8, 0.16), both(horn([(0.24, -0.06, 0.38), (0.40, -0.30, 0.58), (0.44, -0.62, 0.62)], 0.085, 7, 7, 0.08))).xf(m), sun)
    for a, col in ((90, (64, 210, 255)), (54, (255, 150, 60)), (20, (90, 230, 120)), (-14, (64, 210, 255))):
        g = streamer(a)
        f.add("Crest", (g if a == 90 else both(g)).xf(m), col)
    ridge(f, b, cuts, hump((0, 0.22), (0.2, 0.42), (0.55, 0.40), (1, 0.16)), lambda k: hue(0.93 + (k + 3.4) * 0.092, 0.66), per=3, lean=0.7, notch=0.8, th=0.035)
    side_fins(f, b, 0.17, 1.05, (64, 210, 255), n=7, width=0.36)
    tail_fan(f, b, cuts, [0.66, 0.92, 0.80, 0.70, 0.80, 0.92, 0.66], [-66, -46, -22, 0, 22, 46, 66], (255, 84, 160), tips=sun, tag="tail")


@fish("Koi Dragon", lod=0.8)
def koi(f):
    c1, c2, c3 = (250, 250, 250), (230, 44, 40), (255, 200, 40)
    cream = (255, 230, 204)
    b = Body(PATHS["humps"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, c1, cream)
    paint(f, b, cuts, c1, ((0.13, 100, 0.09, 70), (0.235, 34, 0.055, 44), (0.43, 80, 0.085, 74), (0.36, 150, 0.05, 40), (0.76, 88, 0.075, 95), (0.335, 5, 0.03, 26), (0.60, 24, 0.04, 34), (0.58, 160, 0.04, 34)), c2, tag="fin")
    m = headmat(b, 0, 1.18)
    dragon_head(f, m, c1, cream, snout=0.92, gape=11, iris=c3, lid=0.2, tilt=6, slit=0.85, eyesize=0.215, fang=0.6, ntooth=4, nostril=c3)
    f.add("Crest", ell((0.0, 0.06, 0.36), (0.20, 0.26, 0.125), 14, 7).xf(m), c2)
    f.add("Horns", both(antler((0.20, -0.04, 0.38), 0.95, 0.85)).xf(m), c3)
    f.add("Horns", both(join(ribbon([(0.18, 0.78, 0.04), (0.46, 0.92, 0.10), (0.62, 0.66, -0.06), (0.80, 0.30, 0.04)], 0.034), ribbon([(0.10, 0.50, -0.32), (0.16, 0.50, -0.56), (0.20, 0.32, -0.70)], 0.03, 7))).xf(m), c3)
    ear_fins(f, m, c2, 0.52, name="Crest", tips=c3)
    ridge(f, b, cuts, hump((0, 0.20), (0.25, 0.36), (0.6, 0.30), (1, 0.14)), c2, per=3, lean=0.6, notch=0.78, th=0.03)
    side_fins(f, b, 0.17, 0.90, c2, n=6, tips=c3, tmat="")
    side_fins(f, b, 0.62, 0.50, c2, n=4, on="Spine1_5_fin", width=0.18)
    tail_fan(f, b, cuts, [0.80, 1.0, 0.72, 0.52, 0.72, 1.0, 0.80], [-62, -42, -20, 0, 20, 42, 62], c2, tips=c3, tmat="", curl=0.1)


@fish("Celestial Dragon", lod=0.78)
def celestial(f):
    c1, c2, c3 = (30, 30, 104), (255, 224, 96), (128, 240, 255)
    b = Body(PATHS["proud"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix((44, 48, 148), (22, 18, 78), k / 8), (134, 150, 236))
    m = headmat(b, 2, 1.18)
    dragon_head(f, m, (44, 48, 148), (134, 150, 236), snout=1.0, gape=12, iris=c2, glow=True, lid=0.28, tilt=8, slit=0.7, fang=0.9, ntooth=4, nostril=c2)
    f.add("Horns", both(join(antler((0.20, -0.02, 0.37), 1.0, 0.9), ribbon([(0.18, 0.84, 0.05), (0.46, 0.98, 0.14), (0.66, 0.70, 0.0), (0.84, 0.28, 0.14)], 0.032))).xf(m), c2)
    # a crescent moon carried between the antlers, a mane of cloud
    a = np.linspace(rad(150), rad(390), 15)
    f.add("Crest_star", tube(np.stack([a * 0, -0.04 + np.cos(a) * 0.30, 1.0 + np.sin(a) * 0.30], 1), 0.125 * np.sin(np.linspace(0.03, math.pi - 0.03, 15)) + 0.003, 8).xf(m), c2, "n")
    f.add("Crest_star", star((0, -0.02, 1.06), 0.12, (1, 0, 0)).xf(m), c2, "n")
    puffs = [((0.40, -0.16, 0.10), 0.19), ((0.33, -0.34, 0.33), 0.18), ((0.12, -0.32, 0.46), 0.17), ((0.40, -0.40, -0.08), 0.17), ((0.44, -0.62, 0.16), 0.13), ((0.24, -0.62, 0.40), 0.14), ((0.24, -0.20, -0.30), 0.15)]
    f.add("Crest", both(join(*[ell(c, (r, r * 1.15, r), 9, 6) for c, r in puffs])).xf(m), (206, 248, 255))
    ridge(f, b, cuts, hump((0, 0.22), (0.2, 0.40), (0.6, 0.34), (1, 0.12)), c3, per=3, lean=0.75, notch=0.55, th=0.035, mat="n")
    r = random.Random(4)
    for k in range(5):
        for s in (1, -1):
            for j in range(3):
                t, d = cuts[k] + (j + 0.5) / 27, 90 - s * ((34, 92, 62)[(j + 2 * k) % 3] + r.uniform(-7, 7))
                f.add(f"Spine1_{k}_star", star(b.pt(t, d, 1.02), (0.10, 0.055, 0.075)[(j + k) % 3], b.nrm(t, d)), c2, "n")
    side_fins(f, b, 0.17, 0.98, c3, n=6)
    tail_fan(f, b, cuts, [0.6, 0.80, 0.94, 1.0, 0.94, 0.80, 0.6], [-60, -40, -20, 0, 20, 40, 60], c3, mat="n", notch=0.6)


@fish("Solar Leviathan")
def solar(f):
    c1, c2, c3 = (255, 138, 16), (255, 240, 128), (255, 56, 20)
    b = Body(PATHS["proud"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, c3, k / 9), (255, 226, 130), armor=0.05)
    m = headmat(b, 2, 1.12)
    dragon_head(f, m, c1, (255, 226, 130), snout=1.0, gape=15, iris=(255, 90, 0), glow=True, lid=0.38, tilt=16, fang=1.1, ntooth=5, nostril=c3, tongue=None)
    f.add("Horns", both(horn([(0.22, 0.0, 0.36), (0.32, -0.16, 0.62), (0.28, -0.48, 0.84), (0.20, -0.80, 0.86)], 0.10, 9, 7)).xf(m), c3)
    # the corona: two rings of flame round the neck, behind the cheeks
    out, inn = [], []
    for i in range(16):
        a = TAU * i / 16 + 0.1
        for lst, r1, w, y, off in ((out, 1.16 if i % 2 else 0.92, 0.17, -0.34, 0.0), (inn, 0.74 if i % 2 else 0.88, 0.15, -0.26, 0.12)):
            d = V(math.cos(a + off), 0, math.sin(a + off))
            s = V(-math.sin(a + off), 0, math.cos(a + off))
            p, q = d * 0.30 + V(0, y, 0), d * r1 + s * 0.10 + V(0, y - 0.14, 0)
            lst.append(fin([(p - s * w, q, p + d * 0.22 - s * w * 0.9), (p, q, p + (q - p) * 0.5 + V(0, 0.02, 0)), (p + s * w, q, p + d * 0.22 + s * w * 1.1)], V(0, 1, 0), th=0.05, notch=1.0, vs=2))
    f.add("Crest", join(*out).xf(m), c3)
    f.add("CrestGlow", join(*inn).xf(m), (255, 214, 60), "n")
    ridge(f, b, cuts, hump((0, 0.18), (0.18, 0.42), (0.5, 0.42), (0.85, 0.26), (1, 0.12)), c3, per=3, lean=0.85, notch=0.45, th=0.045, tips=(255, 224, 80), tips_to=0.4)
    side_fins(f, b, 0.17, 0.98, c3, n=6, notch=0.7)
    tail_fan(f, b, cuts, [0.55, 0.80, 0.64, 1.0, 0.64, 0.80, 0.55], [-84, -56, -28, 0, 28, 56, 84], c3, tips=(255, 224, 80), notch=0.55, width=0.16)


@fish("Dream Eater Leviathan")
def dream_eater(f):
    c1, c2, c3 = (74, 28, 122), (255, 96, 224), (255, 224, 96)
    lilac = (206, 164, 255)
    b = Body(PATHS["humps"], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (48, 14, 84), k / 9), lilac)
    m = headmat(b, 0, 1.18)
    dragon_head(f, m, c1, lilac, snout=0.72, wide=1.1, gape=17, iris=c2, glow=True, eyesize=0.24, lid=0.62, tilt=-8, slit=1.0, fang=0.7, ntooth=5, nostril=c3, mouth=(170, 30, 110), look=(0.1, -0.05))
    # a dream-sipping trunk with rings
    tr = curve([(0, 0.62, 0.06), (0, 0.86, 0.02), (0, 1.02, -0.20), (0, 1.20, -0.32), (0, 1.36, -0.18), (0, 1.34, 0.02)], 15)
    f.add("Head", tube(tr, 0.135 * (1 - 0.45 * np.linspace(0, 1, 15)) * (1 + 0.09 * (np.arange(15) % 2)), 10).xf(m), c1)
    # ram horns
    a = np.linspace(0.3, 0.3 + TAU * 1.12, 20)
    rr = np.linspace(0.30, 0.09, 20)
    spiral = np.stack([0.40 + np.linspace(0, 0.20, 20), -0.10 - np.sin(a) * rr * 0.95, 0.22 + np.cos(a) * rr], 1)
    f.add("Horns", both(tube(spiral, np.linspace(0.105, 0.022, 20) * (1 + 0.1 * (np.arange(20) % 2)), 8)).xf(m), c3)
    for k in range(1, 7):
        t = (cuts[k] + cuts[k + 1]) / 2
        for d in (38, 142):
            patch(f, b, cuts, t, d, 0.022, 44, c2, tag="glow", mat="n", seg=10, turn=24 if d < 90 else -24)
    ridge(f, b, cuts, hump((0, 0.18), (0.2, 0.34), (0.6, 0.30), (1, 0.12)), lilac, per=3, lean=0.6, notch=0.86, th=0.04)
    side_fins(f, b, 0.17, 0.86, lilac, n=6)
    tail_fan(f, b, cuts, [0.55, 0.78, 0.9, 0.78, 0.55], [-60, -32, 0, 32, 60], lilac)
    f.add("Spine1_8_glow", star(b.c(1.0) + b.back(0.97) * 0.78, 0.26, (1, 0, 0), up=b.back(0.97), thick=0.22), c3, "n")


@fish("Fever Dream Dragon", lod=0.72)
def fever(f):
    c1, c2, c3 = (128, 64, 255), (64, 255, 224), (255, 64, 128)
    b = Body([(0, y, z * 1.35) for _, y, z in PATHS["humps"]], STOUT)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (196, 70, 255), 0.5 - 0.5 * math.cos(k * 1.6)), (190, 255, 240))
    m = headmat(b, -4, 1.18)
    dragon_head(f, m, c1, (190, 255, 240), snout=0.84, wide=1.06, gape=20, iris=c3, eyesize=0.24, lid=0.12, tilt=-6, slit=1.0, fang=0.6, ntooth=4, nostril=c2)
    eyes(f, (0, 0.30, 0.35), (0, 0.55, 0.85), 0.165, iris=c2, glow=False, sides=(1,), lid=0.1, lid_rgb=c1, m=m, up=(0, 0, 1))
    # a long lolling tongue
    tg = [(0.02, 0.40, -0.17), (0.05, 0.72, -0.18), (0.10, 0.92, -0.30), (0.13, 0.98, -0.52), (0.11, 0.94, -0.74)]
    f.add("Mouth_tongue", tube(curve(tg, 9), [0.10, 0.12, 0.125, 0.125, 0.125, 0.125, 0.12, 0.10, 0.06], 8, side=(1, 0, 0), flatten=0.3).xf(m), (255, 110, 170))
    # corkscrew horns
    for s in (1, -1):
        a = np.linspace(0, TAU * 2.4, 26) * s
        u = np.linspace(0, 1, 26)
        ax = V(0.24 * s, -0.04, 0.34)[None] + u[:, None] * V(0.34 * s, -0.42, 0.72)[None]
        ax += np.stack([np.cos(a) * 0.075, np.sin(a) * 0.075, a * 0], 1) * (1 - u * 0.6)[:, None]
        f.add("Horns", tube(ax, 0.07 * (1 - u) ** 0.7 + 0.004, 6).xf(m), c2)
    ridge(f, b, cuts, lambda t: 0.30 + 0.10 * math.sin(t * 40) - 0.14 * t, lambda k: (c3, c2)[k % 2], per=3, lean=0.4, notch=0.9, th=0.05)
    r = random.Random(9)
    for k in range(8):
        for j in range(4):
            t, d = cuts[k] + 0.030 + 0.017 * j, 90 + (-1) ** j * r.uniform(35, 105)
            patch(f, b, cuts, t, d, r.uniform(0.016, 0.026), r.uniform(12, 19), (c3, c2)[k % 2], tag="fin", seg=9, rings=1)
    side_fins(f, b, 0.17, 0.95, c3, n=6)
    e, d, u = b.c(0.98), b.back(0.97), b.up(0.97)
    a = np.linspace(0, TAU * 1.45, 24)
    rr = np.linspace(0.36, 0.07, 24)
    mid = e + d * 0.10 + u * 0.36
    sp = np.array([mid + d * math.sin(x) * q - u * math.cos(x) * q for x, q in zip(a, rr)])
    f.add("Spine1_8_fin", tube(np.vstack([e[None], sp]), np.append(0.085, np.linspace(0.095, 0.05, 24)), 8), c3)


@fish("Tidal Phoenix Fish", cam=-48, tilt=22)
def phoenix(f):
    c1, c2, c3 = (255, 96, 32), (255, 208, 64), (255, 255, 255)
    fire = (255, 226, 90)
    b = Body(PATHS["proud"], [(t, w * 1.02, u * 1.06, d * 1.06) for t, w, u, d in STOUT])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (226, 40, 44), k / 8), (255, 244, 214))
    m = headmat(b, 0, 1.2)
    top, bot = loft([(-0.34, 0, 0.30, 0.29, 0.29), (-0.05, 0.05, 0.40, 0.34, 0.40), (0.20, 0.05, 0.38, 0.30, 0.38), (0.40, 0.01, 0.24, 0.20, 0.26), (0.50, -0.01, 0.12, 0.12, 0.15)], 12, 20, 0.95, low=(205, 335))
    f.add("Head", top.xf(m), c1)
    f.add("Head_belly", bot.xf(m), (255, 244, 214))
    # hooked beak, a little open
    f.add("Snout", loft([(0.36, 0.04, 0.17, 0.05, 0.20), (0.56, 0.01, 0.14, 0.05, 0.15), (0.74, -0.06, 0.09, 0.05, 0.085), (0.84, -0.17, 0.05, 0.05, 0.035)], 9, 12).xf(m), c2)
    f.add("Snout", loft([(0.34, -0.10, 0.04, 0.08, 0.16), (0.52, -0.13, 0.03, 0.07, 0.11), (0.66, -0.15, 0.02, 0.03, 0.04)], 7, 12).xf(m @ T(0, 0.02, -0.02) @ R("x", -8)), c2)
    eyes(f, (0.325, 0.16, 0.16), (0.88, 0.42, 0.18), 0.215, iris=(255, 120, 20), glow=True, lid=0.3, tilt=14, slit=0.9, look=(0.12, 0), lid_rgb=c1, m=m)
    # crest plumes, curling back, each with a glowing drop
    drops, plumes = [], []
    for x, l, h in ((0.0, 1.15, 0.95), (0.13, 0.98, 0.72), (0.24, 0.80, 0.48)):
        for s in ((1,) if x == 0 else (1, -1)):
            p = curve([(x * s, 0.10, 0.36), (x * 1.5 * s, -0.12, 0.36 + h * 0.62), (x * 2.2 * s, -0.12 - l * 0.45, 0.36 + h * 0.88), (x * 2.6 * s, -0.12 - l * 0.85, 0.36 + h * 0.60)], 9)
            plumes.append(tube(p, np.linspace(0.07, 0.03, 9), 6))
            drops.append(ell((0, 0, 0), (0.05, 0.11, 0.17), 9, 7).xf(frame(p[-1], p[-1] - p[-2])))
    f.add("Crest", join(*plumes).xf(m), (226, 40, 44))
    f.add("CrestGlow", join(*drops).xf(m), fire, "n")
    ridge(f, b, cuts, hump((0, 0.20), (0.25, 0.34), (0.6, 0.30), (1, 0.12)), c2, per=3, lean=0.9, notch=0.6, th=0.035)
    # big flaming wings
    side_fins(f, b, 0.17, 1.55, (226, 40, 44), n=8, a0=-6, a1=84, deg=18, lift=1.05, droop=-0.16, width=0.50, tips=fire, notch=0.74, shape=lambda x: 1 - 0.5 * x ** 1.3, th=0.045)
    # tail plumes with eyes, like a peacock's
    e, d, u = b.c(0.96), b.back(0.96), b.up(0.96)
    for a, l in ((-52, 0.85), (-26, 1.15), (0, 1.35), (26, 1.15), (52, 0.85)):
        q = d * math.cos(rad(a)) + u * math.sin(rad(a))
        s = -d * math.sin(rad(a)) + u * math.cos(rad(a))
        p = curve([e, e + q * l * 0.5 - s * 0.10 * np.sign(a), e + q * l], 7)
        f.add("Spine1_8_fin", tube(p, np.linspace(0.055, 0.03, 7), 6), c2)
        tip = e + q * (l + 0.14)
        f.add("Spine1_8_fin", ell((0, 0, 0), (0.05, 0.17, 0.27), 10, 7).xf(frame(tip, q, (1, 0, 0)) @ R("z", 90) @ R("z", 0)), c2)
        f.add("Spine1_8_tip", ell((0, 0, 0), (0.075, 0.09, 0.14), 9, 6).xf(frame(tip + q * 0.05, q, (1, 0, 0)) @ R("z", 90)), (64, 220, 255), "n")


@fish("Hydra Serpent", cam=-42, lod=0.48)
def hydra(f):
    c1, c2, c3 = (48, 140, 74), (144, 255, 96), (20, 74, 44)
    pale = (206, 246, 168)
    b = Body([(0, -0.18, 0.10), (0, -0.60, -0.04), (0, -1.15, -0.02), (0, -1.75, 0.20), (0, -2.30, 0.20), (0, -2.85, 0.0), (0, -3.25, 0.12)], [(0, 0.42, 0.40, 0.38), (0.2, 0.47, 0.44, 0.40), (0.5, 0.36, 0.35, 0.32), (0.8, 0.18, 0.19, 0.18), (1, 0.06, 0.065, 0.06)])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, c3, k / 12), pale, armor=0.05, rings=3, nb=9, nl=4)
    f.add("Head", ell((0, -0.12, 0.10), (0.44, 0.42, 0.40), 16, 9), c1)
    for path, yaw, pitch, s, look in (([(0, -0.10, 0.10), (0, 0.26, 0.42), (0, 0.20, 0.92), (0, 0.24, 1.28)], 0, -2, 0.98, 0.1), ([(0.20, -0.05, 0.05), (0.52, 0.34, 0.12), (0.74, 0.42, 0.46), (0.80, 0.52, 0.76)], -20, -4, 0.80, 0.1), ([(-0.20, -0.05, 0.05), (-0.56, 0.38, 0.0), (-0.84, 0.52, 0.20), (-0.92, 0.66, 0.44)], 24, 6, 0.80, 0.1)):
        nk = Body(path[::-1], [(0, 0.27 * s, 0.28 * s, 0.27 * s), (0.5, 0.25 * s, 0.26 * s, 0.25 * s), (1, 0.33 * s, 0.34 * s, 0.32 * s)])
        body(f, nk, [0, 1], c1, pale, rings=6, nb=7, nl=3, name="Head", poke=0.02)
        m = T(*nk.c(0.0)) @ R("z", yaw) @ R("x", pitch) @ T(0, 0.10 * s, 0) @ S(s)
        LOD[0] = 0.52 if yaw == 0 else 0.37
        dragon_head(f, m, c1, pale, snout=0.98, gape=16, iris=c2, glow=True, lid=0.36, tilt=18, fang=1.1, ntooth=4 if yaw == 0 else 3, nostril=c3, nr=0.27)
        f.add("Horns", both(horn([(0.22, -0.02, 0.36), (0.32, -0.26, 0.54), (0.32, -0.60, 0.58)], 0.09, 6, 6)).xf(m), c3)
        crest = [(V(0, y, z), V(0, y - 0.30, z + h)) for y, z, h in ((0.16, 0.40, 0.18), (0.0, 0.39, 0.32), (-0.18, 0.31, 0.30), (-0.32, 0.24, 0.20))]
        f.add("Crest", fin(crest, V(1, 0, 0), notch=0.6, th=0.035, vs=2).xf(m), c2, "n")
    ridge(f, b, cuts, hump((0, 0.20), (0.2, 0.38), (0.6, 0.30), (1, 0.12)), c2, per=3, lean=0.7, notch=0.55, th=0.035, mat="n")
    side_fins(f, b, 0.14, 0.80, c3, n=5)
    tail_fan(f, b, cuts, [0.45, 0.66, 0.78, 0.66, 0.45], [-58, -30, 0, 30, 58], c2, mat="n", notch=0.7)


@fish("Nessie", cam=-60, tilt=14)
def nessie(f):
    c1, c2, c3 = (66, 152, 112), (200, 240, 184), (34, 84, 70)
    # head and upper neck, down to a big round body and a short tail
    b = Body([(0, 0.86, 1.62), (0, 0.80, 1.24), (0, 0.58, 0.78), (0, 0.22, 0.36), (0, -0.40, 0.14), (0, -1.10, 0.12), (0, -1.75, 0.02), (0, -2.30, 0.02), (0, -2.78, 0.16)],
             [(0, 0.235, 0.245, 0.235), (0.18, 0.25, 0.26, 0.25), (0.32, 0.32, 0.32, 0.32), (0.44, 0.60, 0.50, 0.50), (0.56, 0.70, 0.58, 0.56), (0.68, 0.54, 0.46, 0.44), (0.82, 0.24, 0.24, 0.22), (1, 0.06, 0.065, 0.06)])
    cuts = [0, 0.10, 0.20, 0.30, 0.42, 0.53, 0.64, 0.75, 0.87, 1.0]
    body(f, b, cuts, c1, c2, nb=12, nl=6, low=212)
    m = T(0, 0.86, 1.68) @ R("x", -4) @ S(1.36)
    top, bot = loft([(-0.26, 0.0, 0.17, 0.17, 0.17), (-0.05, 0.06, 0.27, 0.24, 0.27), (0.16, 0.05, 0.28, 0.20, 0.29), (0.38, -0.03, 0.18, 0.13, 0.23), (0.60, -0.05, 0.16, 0.12, 0.215), (0.72, -0.06, 0.09, 0.08, 0.13)], 13, 20, 0.95, low=(196, 344))
    f.add("Head", top.xf(m), c1)
    f.add("Head_belly", bot.xf(m), c2)
    smile = [(0.245 * math.cos(a) * 1.0, 0.36 + 0.375 * math.sin(a), -0.075 + 0.075 * abs(math.cos(a)) ** 2) for a in np.linspace(rad(-24), rad(204), 17)]
    f.add("Mouth", tube(np.array(smile), 0.017, 5).xf(m), c3)
    f.add("Mouth", both(ell((0.085, 0.70, 0.045), (0.024, 0.03, 0.02), 7, 5)).xf(m), c3)
    eyes(f, (0.225, 0.20, 0.17), (0.84, 0.50, 0.24), 0.165, iris=(255, 190, 60), lid=0.14, tilt=-8, slit=1.0, look=(0.1, 0.05), lid_rgb=c1, m=m, pupil=33)
    fr = lambda a, l: (V(0, -0.05 + 0.20 * math.cos(rad(a)), 0.10 + 0.20 * math.sin(rad(a))), V(0, -0.05 + l * math.cos(rad(a)), 0.10 + l * math.sin(rad(a))))
    f.add("Crest", fin([fr(70, 0.42), fr(96, 0.56), fr(122, 0.62), fr(148, 0.58), fr(172, 0.44)], V(1, 0, 0), th=0.05, notch=0.86).xf(m), (120, 206, 140))
    ear_fins(f, m, (120, 206, 140), 0.26, at=(0.22, -0.04, 0.02), n=4)
    f.add("Crest", both(ell((0.255, 0.33, -0.01), (0.035, 0.06, 0.045), 8, 5)).xf(m), (255, 138, 128))
    ridge(f, b, cuts, hump((0, 0.10), (0.3, 0.18), (0.5, 0.26), (0.8, 0.22), (1, 0.08)), (120, 206, 140), per=3, lean=0.25, notch=0.62, th=0.05, vs=2)
    # humps with darker saddles and freckles
    for ts in (0.475, 0.585, 0.695):
        for d in (50, 130):
            patch(f, b, cuts, ts, d, 0.036, 22, c3, seg=12, turn=0)
    r = random.Random(2)
    for k in range(4, 6):
        for j in range(9):
            t = cuts[k] + (0.14 + 0.72 * j / 8) * (cuts[k + 1] - cuts[k])
            patch(f, b, cuts, t, 90 + (-1) ** j * (98 - 17 * (j // 2 % 3)), r.uniform(0.007, 0.012), r.uniform(5, 8), (150, 255, 200), tag="glow", mat="n", seg=8, rings=1)
    side_fins(f, b, 0.42, 1.10, c1, n=6, a0=18, a1=56, deg=-34, droop=-0.24, width=0.42, name="flipperF", notch=0.98, th=0.085, web=0.8, shape=lambda x: np.sin(0.75 + x * 1.7))
    side_fins(f, b, 0.70, 0.80, c1, n=5, a0=30, a1=70, deg=-34, droop=-0.24, width=0.32, name="flipperB", notch=0.98, th=0.075, web=0.8, shape=lambda x: np.sin(0.75 + x * 1.7))
    tail_fan(f, b, cuts, [0.34, 0.52, 0.60, 0.52, 0.34], [-50, -26, 0, 26, 50], (120, 206, 140), notch=0.92, th=0.05)


@fish("Endless Serpent", cam=-66, tilt=14)
def endless(f):
    c1, c2, c3 = (252, 250, 255), (255, 214, 84), (140, 104, 255)
    R0, cy, cz = 0.86, -1.46, 0.88
    loop = [(0.36 - 0.72 * u, cy - R0 * math.sin(TAU * u), cz - R0 * math.cos(TAU * u)) for u in np.linspace(0.02, 0.98, 13)]
    path = [(0.10, 0.12, 0.66), (0.16, -0.12, 0.44), (0.28, -0.62, 0.10)] + loop + [(-0.30, -2.05, 0.04), (-0.14, -2.60, 0.26), (0, -3.05, 0.60)]
    b = Body(path, [(0, 0.27, 0.29, 0.27), (0.10, 0.31, 0.32, 0.30), (0.3, 0.31, 0.32, 0.30), (0.6, 0.27, 0.28, 0.26), (0.85, 0.17, 0.18, 0.17), (1, 0.06, 0.065, 0.06)])
    cuts = cuts_of(11)
    body(f, b, cuts, lambda k: mix(c1, (206, 192, 255), k / 11), c2, rings=4)
    m = headmat(b, 0, 1.12)
    dragon_head(f, m, c1, c2, snout=0.98, gape=11, iris=c3, glow=True, lid=0.26, tilt=6, slit=0.7, fang=0.8, ntooth=4, nostril=c3)
    f.add("Horns", both(join(horn([(0.22, -0.02, 0.36), (0.38, -0.22, 0.54), (0.42, -0.52, 0.60), (0.34, -0.80, 0.50)], 0.10, 9, 7, 0.06), ribbon([(0.18, 0.80, 0.05), (0.44, 0.92, 0.12), (0.60, 0.66, 0.0), (0.74, 0.30, 0.10)], 0.03))).xf(m), c3)
    # halo: a glowing endless loop over the brow
    a = np.linspace(0, TAU, 25)
    eight = np.stack([0.05 * np.cos(a), 0.10 + np.sin(a) * 0.40, 0.86 + np.sin(a) * np.cos(a) * 0.34], 1)
    f.add("CrestGlow", tube(eight, 0.05, 7, cap=False).xf(m), c2, "n")
    ridge(f, b, cuts, hump((0, 0.18), (0.12, 0.30), (0.7, 0.26), (1, 0.12)), c3, per=3, lean=0.55, notch=0.62, th=0.035, mat="")
    side_fins(f, b, 0.075, 0.72, c3, n=6)
    tail_fan(f, b, cuts, [0.5, 0.72, 0.86, 0.72, 0.5], [-56, -28, 0, 28, 56], c3)


# ------------------------------------------------------------------------------- eels
def snapper(f, m, back, belly, st, jaw, gape=16, hinge=(0.0, -0.14), split=(205, 335), mouth=MAW, mouth_mat="", hole=(0.30, -0.12, 0.27, 0.36, 0.09), jaw_rgb=None, square=0.95):
    """an eel's head: skull, a jaw on a hinge and the inside of the mouth. hole = (y, z, half width, length, height).
    Returns the jaw's matrix."""
    top, bot = loft(st, 14, 20, square, low=split)
    f.add("Head", top.xf(m), back)
    f.add("Head_belly", bot.xf(m), belly)
    j = m @ T(0, *hinge) @ R("x", -gape)
    f.add("Head_belly", loft(jaw, 11, 16, square).xf(j), jaw_rgb or belly)
    y, z, w, l, h = hole
    f.add("Mouth", ell((0, y, z), (w, l, h), 14, 8, R("x", -gape * 0.5)).xf(m), mouth, mouth_mat)
    return j


EEL = [(0, 0.27, 0.31, 0.29), (0.15, 0.30, 0.36, 0.32), (0.4, 0.29, 0.34, 0.31), (0.7, 0.20, 0.24, 0.22), (1, 0.04, 0.07, 0.06)]


@fish("Oarfish", cam=-62)
def oarfish(f):
    c1, c2, c3 = (222, 232, 244), (255, 58, 72), (120, 142, 176)
    b = Body([(0, 0.10, 0.34), (0, -0.40, 0.16), (0, -1.05, 0.04), (0, -1.75, 0.20), (0, -2.45, 0.26), (0, -3.10, 0.06), (0, -3.60, 0.12)],
             [(0, 0.24, 0.37, 0.34), (0.12, 0.27, 0.44, 0.40), (0.4, 0.25, 0.40, 0.36), (0.75, 0.15, 0.25, 0.21), (1, 0.03, 0.07, 0.06)])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (178, 200, 230), k / 10), (250, 252, 255))
    r = random.Random(3)
    for k in range(6):
        t = (cuts[k] + cuts[k + 1]) / 2
        for s in (-1, 1):
            patch(f, b, cuts, t - 0.02, 90 + s * 72, 0.010, 34, c3, tag="mark", seg=9, rings=1, turn=s * 14)
            patch(f, b, cuts, t + 0.028, 90 + s * r.uniform(60, 90), 0.011, 9, c3, tag="mark", seg=7, rings=1)
    m = headmat(b, 0, 1.12)
    top, bot = loft([(-0.34, 0, 0.32, 0.30, 0.215), (0.0, 0.04, 0.41, 0.34, 0.27), (0.24, 0.0, 0.36, 0.30, 0.26), (0.44, -0.08, 0.22, 0.18, 0.18), (0.54, -0.10, 0.10, 0.10, 0.10)], 13, 20, 0.95, low=(214, 326))
    f.add("Head", top.xf(m), c1)
    f.add("Head_belly", bot.xf(m), (250, 252, 255))
    # pouting mouth
    lip = np.linspace(0, TAU, 13)
    f.add("Lips", tube(np.stack([np.cos(lip) * 0.085, 0.53 + np.sin(lip) * 0.035, -0.12 + np.sin(lip) * 0.085], 1), 0.034, 6, cap=False).xf(m), c3)
    f.add("Mouth", ell((0, 0.525, -0.12), (0.075, 0.03, 0.075), 10, 6).xf(m), (120, 24, 50))
    eyes(f, (0.225, 0.16, 0.10), (0.93, 0.32, 0.12), 0.20, iris=(64, 170, 255), lid=0.12, tilt=4, lid_rgb=c1, m=m, pupil=31, look=(0.1, 0))
    # the crown: tall red rays with paddles
    for i, (y, z, dy, h) in enumerate(((0.30, 0.30, 0.34, 0.86), (0.18, 0.38, 0.06, 1.16), (0.04, 0.42, -0.24, 1.22), (-0.10, 0.40, -0.52, 1.10), (-0.22, 0.36, -0.74, 0.90))):
        p = curve([(0, y, z - 0.05), (0, y + dy * 0.35, z + h * 0.55), (0, y + dy, z + h)], 7)
        f.add("Crest", tube(p, np.linspace(0.05, 0.026, 7), 6).xf(m), c2)
        f.add("Crest", ell((0, 0, 0), (0.035, 0.085, 0.17), 9, 6).xf(frame(p[-1] + unit(p[-1] - p[-2]) * 0.10, p[-1] - p[-2], (0, 1, 0))).xf(m), c2)
    fr = [(V(0, y, z), V(0, y - 0.10, z + h)) for y, z, h in ((0.24, 0.30, 0.20), (0.10, 0.36, 0.30), (-0.04, 0.38, 0.32), (-0.20, 0.34, 0.30), (-0.32, 0.28, 0.24))]
    f.add("Crest", fin(fr, V(1, 0, 0), th=0.04, notch=0.8).xf(m), c2)
    ridge(f, b, cuts, hump((0, 0.24), (0.3, 0.30), (0.8, 0.24), (1, 0.12)), c2, per=4, lean=0.45, notch=0.74, th=0.03)
    # two long oars
    for s, tag in ((1, "R"), (-1, "L")):
        p = curve([b.pt(0.10, 270 + 50 * s, 0.85), b.pt(0.10, 270 + 50 * s, 0.85) + V(0.30 * s, -0.22, -0.42), b.pt(0.10, 270 + 50 * s, 0.85) + V(0.46 * s, -0.86, -0.72)], 8)
        g = join(tube(p, np.linspace(0.05, 0.028, 8), 6), ell((0, 0, 0), (0.12, 0.035, 0.24), 10, 7).xf(frame(p[-1] + unit(p[-1] - p[-2]) * 0.17, p[-1] - p[-2], (0, 0, 1))))
        f.add(f"Fin_oar_{tag}", g, c2)
    tail_fan(f, b, cuts, [0.34, 0.50, 0.58, 0.50, 0.34], [-46, -22, 0, 22, 46], c2)


GULP = dict(st=[(-0.32, 0.0, 0.29, 0.27, 0.27), (-0.05, 0.06, 0.34, 0.24, 0.36), (0.22, 0.10, 0.30, 0.12, 0.42), (0.55, 0.12, 0.20, 0.09, 0.42), (0.85, 0.10, 0.14, 0.07, 0.33), (1.02, 0.08, 0.05, 0.04, 0.16)],
            jaw=[(-0.22, 0.02, 0.05, 0.26, 0.28), (0.10, 0.0, 0.03, 0.46, 0.40), (0.45, 0.0, 0.03, 0.44, 0.43), (0.80, 0.02, 0.03, 0.26, 0.36), (1.02, 0.05, 0.03, 0.08, 0.17)])


@fish("Lava Eel", cam=-46)
def lava(f):
    crust, c2, c3 = (74, 28, 24), (255, 106, 16), (255, 212, 70)
    b = Body(PATHS["proud"], [(t, w * 0.93, u * 0.93, d * 0.95) for t, w, u, d in STOUT])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(crust, (46, 16, 18), k / 9), c2, armor=0.09, lmat="n", low=214)
    m = headmat(b, 6, 1.06)
    j = snapper(f, m, crust, c2, GULP["st"], GULP["jaw"], gape=26, hinge=(-0.02, -0.10), mouth=c3, mouth_mat="n", hole=(0.36, -0.10, 0.36, 0.50, 0.17), jaw_rgb=(98, 36, 26))
    edge = [(0.30, 0.415), (0.46, 0.43), (0.62, 0.40), (0.78, 0.345), (0.91, 0.25)]
    f.add("Teeth", both(join(*[cone((w * 0.90, y, 0.04), (w * 0.93, y + 0.01, -0.09 - 0.05 * (i % 2)), 0.038, 5, sharp=True) for i, (y, w) in enumerate(edge)])).xf(m), BONE)
    f.add("Teeth", both(join(*[cone((w * 0.86, y, 0.0), (w * 0.88, y, 0.12 + 0.04 * (i % 2)), 0.036, 5, sharp=True) for i, (y, w) in enumerate(edge)])).xf(j), BONE)
    eyes(f, (0.27, 0.36, 0.33), (0.62, 0.55, 0.56), 0.185, iris=c3, glow=True, white=(255, 240, 214), lid=0.44, tilt=20, slit=0.5, look=(0.1, -0.05), lid_rgb=crust, m=m)
    # rock spikes on the brow and cooling cracks full of light
    r = random.Random(6)
    f.add("Horns", both(join(horn([(0.24, 0.10, 0.36), (0.32, -0.04, 0.58), (0.30, -0.26, 0.74)], 0.10, 6, 6), horn([(0.34, -0.02, 0.18), (0.50, -0.16, 0.30), (0.56, -0.36, 0.34)], 0.085, 5, 6))).xf(m), (46, 16, 18))
    for k in range(7):
        t0 = cuts[k] + 0.012
        for s in (-1, 1):
            d = 90 + s * r.uniform(18, 34)
            pts = [(t0, d)]
            for q in range(4):
                pts.append((pts[-1][0] + 0.022, pts[-1][1] + s * r.uniform(-8, 38)))
            p = np.array([b.pt(t, a, 1.012 + 0.09 * ((t - cuts[k]) / (cuts[k + 1] - cuts[k]) - 0.5) * 2) for t, a in pts])
            f.add(f"Spine1_{k}_glow", tube(p, [0.012, 0.030, 0.034, 0.028, 0.008], 5, cap=False), c3, "n")
    ridge(f, b, cuts, hump((0, 0.16), (0.2, 0.36), (0.6, 0.30), (1, 0.14)), c2, per=3, lean=0.75, notch=0.40, th=0.06, mat="n")
    tail_fan(f, b, cuts, [0.40, 0.62, 0.86, 0.62, 0.40], [-50, -24, 0, 24, 50], c3, mat="n", notch=0.5, tag="glow")


@fish("Black Hole Eel", cam=-46)
def black_hole(f):
    c1, c2, c3 = (30, 12, 48), (168, 76, 255), (255, 72, 200)
    b = Body(PATHS["calm"], [(0, 0.26, 0.28, 0.27), (0.12, 0.31, 0.33, 0.31), (0.34, 0.33, 0.35, 0.33), (0.6, 0.24, 0.25, 0.24), (0.82, 0.13, 0.14, 0.13), (1, 0.045, 0.05, 0.045)])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (12, 4, 24), k / 9), (70, 30, 116))
    m = headmat(b, 4, 1.06)
    j = snapper(f, m, c1, (70, 30, 116), GULP["st"], GULP["jaw"], gape=30, hinge=(-0.02, -0.10), mouth=(4, 0, 8), hole=(0.40, -0.12, 0.36, 0.50, 0.20), jaw_rgb=(52, 22, 88))
    # lips of light, and stars falling into the mouth
    rim = [(0.0, 1.03, 0.045), (0.17, 1.00, 0.045), (0.33, 0.85, 0.045), (0.425, 0.55, 0.035), (0.42, 0.24, 0.0), (0.33, -0.02, -0.06)]
    up = curve(rim[::-1] + [(-x, y, z) for x, y, z in rim[1:]], 23)
    f.add("Lips", tube(up, 0.034, 6).xf(m), c3, "n")
    f.add("Lips", tube(curve([(x, y * 0.985, 0.03) for x, y, _ in rim[::-1]] + [(-x, y * 0.985, 0.03) for x, y, _ in rim[1:]], 23), 0.034, 6).xf(j), c3, "n")
    r = random.Random(8)
    for i in range(7):
        a, q = i * 2.4, 0.16 + 0.035 * i
        f.add("Lure_star", star((math.cos(a) * q, 0.96 + 0.10 * i, -0.22 + math.sin(a) * q * 0.9), 0.045 + 0.011 * i, (0.3, 1, 0.2)).xf(m), (255, 236, 170), "n")
    eyes(f, (0.27, 0.36, 0.33), (0.62, 0.55, 0.56), 0.185, iris=c3, glow=True, white=(236, 214, 255), lid=0.34, tilt=10, slit=0.75, look=(0.1, -0.05), lid_rgb=c1, m=m, pupil_rgb=(10, 0, 16))
    # the accretion disc round its neck, tilted
    M = T(*b.c(0.16)) @ R("x", 58) @ R("y", 10)
    for r0, r1, col in ((0.50, 0.72, c3), (0.77, 0.98, c2)):
        f.add("Spine1_1_glow" if col == c3 else "Spine1_1_ring", annulus(r0, r1, 0.03, 30).xf(M), col, "n")
    for k in range(3, 8):
        t = cuts[k] + 0.055
        band(f, b, cuts, t - 0.012, t + 0.012, mix(c3, c2, k / 7), grow=1.05, seg=14, tag="glow", mat="n", n=1)
    ridge(f, b, cuts, hump((0, 0.12), (0.2, 0.26), (0.6, 0.22), (1, 0.10)), c2, per=3, lean=0.8, notch=0.6, th=0.03)
    f.add("Spine1_8_glow", ell(b.c(1.0) + b.back(0.98) * 0.10, 0.13, 10, 7), c2, "n")


def annulus(r0, r1, h, seg=28):
    a = np.linspace(0, TAU, seg, endpoint=False)
    rows = [(r0, 0), ((r0 + r1) / 2, h), (r1, 0), ((r0 + r1) / 2, -h), (r0, 0)]
    G = np.array([[(math.cos(x) * r, math.sin(x) * r, z) for x in a] for r, z in rows]).reshape(-1, 3)
    c = np.array([[(math.cos(x) * (r0 + r1) / 2, math.sin(x) * (r0 + r1) / 2, 0) for x in a] for _ in rows]).reshape(-1, 3)
    f = grid_faces(5, seg, True)
    p = G[f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n *= np.where(np.sum(n * (p.mean(1) - c[f].mean(1)), 1) < 0, -1, 1)[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return Geo(p.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(len(f) * 3).reshape(-1, 3))


@fish("Moray Eel")
def moray(f):
    c1, c2, c3 = (104, 146, 56), (214, 228, 120), (52, 78, 26)
    b = Body([(0, 0.10, 0.62), (0, -0.16, 0.30), (0, -0.60, 0.02), (0, -1.15, 0.0), (0, -1.70, 0.26), (0, -2.25, 0.22), (0, -2.70, -0.04), (0, -3.10, 0.10)], EEL)
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (78, 114, 42), k / 9), c2)
    r = random.Random(12)
    for i in range(30):
        t, d = 0.02 + 0.74 * (i + 0.5) / 30, 90 + (-1) ** i * r.uniform(24, 104)
        patch(f, b, cuts, t, d, r.uniform(0.010, 0.018), r.uniform(11, 19), c2, tag="mark", seg=8, rings=1, ragged=0.15, rng=r)
    m = headmat(b, -4, 1.14)
    j = snapper(f, m, c1, c2, [(-0.34, 0, 0.32, 0.28, 0.27), (-0.08, 0.06, 0.43, 0.26, 0.34), (0.14, 0.06, 0.37, 0.16, 0.35), (0.36, 0.02, 0.23, 0.09, 0.27), (0.62, 0.0, 0.15, 0.08, 0.20), (0.78, 0.0, 0.10, 0.06, 0.13), (0.83, 0.0, 0.03, 0.03, 0.05)],
                [(-0.16, 0, 0.05, 0.17, 0.27), (0.12, -0.01, 0.04, 0.18, 0.30), (0.40, 0.0, 0.03, 0.12, 0.22), (0.64, 0.02, 0.03, 0.08, 0.14), (0.74, 0.03, 0.015, 0.03, 0.05)], gape=20, hinge=(0.0, -0.13), hole=(0.32, -0.14, 0.24, 0.40, 0.11), jaw_rgb=c1)
    edge = [(0.28, 0.275), (0.42, 0.245), (0.56, 0.215), (0.69, 0.165)]
    f.add("Teeth", both(join(*[cone((w * 0.86, y, -0.03), (w * 0.88, y, -0.12 - 0.05 * (i == 3)), 0.030, 5, sharp=True) for i, (y, w) in enumerate(edge)])).xf(m), BONE)
    f.add("Teeth", both(join(*[cone((w * 0.74, y, 0.01), (w * 0.76, y, 0.10), 0.028, 5, sharp=True) for y, w in edge[:3]])).xf(j), BONE)
    eyes(f, (0.27, 0.22, 0.22), (0.88, 0.42, 0.22), 0.175, iris=(255, 190, 40), lid=0.38, tilt=12, lid_rgb=c1, m=m, look=(0.12, 0))
    f.add("Horns", both(join(horn([(0.07, 0.72, 0.08), (0.10, 0.80, 0.18), (0.13, 0.80, 0.28)], 0.036, 5, 6), ell((0.34, -0.16, -0.02), (0.03, 0.06, 0.06), 8, 5))).xf(m), c3)
    crest = [(V(0, y, z), V(0, y - 0.16, z + h)) for y, z, h in ((0.12, 0.40, 0.10), (-0.02, 0.44, 0.24), (-0.18, 0.38, 0.30), (-0.32, 0.28, 0.26))]
    f.add("Crest", fin(crest, V(1, 0, 0), th=0.04, notch=0.9).xf(m), c3)
    ridge(f, b, cuts, hump((0, 0.22), (0.3, 0.28), (0.8, 0.22), (1, 0.14)), c3, per=3, lean=0.35, notch=0.88, th=0.035)
    ridge(f, b, cuts, hump((0.45, 0.02), (0.6, 0.16), (1, 0.12)), c3, per=3, lean=0.35, notch=0.88, th=0.03, t0=0.45, deg=270)
    tail_fan(f, b, cuts, [0.26, 0.36, 0.40, 0.36, 0.26], [-56, -28, 0, 28, 56], c3, notch=0.93)


@fish("Wolf Eel", cam=-44)
def wolf(f):
    c1, c2, c3 = (134, 138, 152), (214, 216, 228), (62, 64, 78)
    b = Body([(0, 0.10, 0.40), (0, -0.30, 0.20), (0, -0.85, 0.02), (0, -1.45, 0.10), (0, -2.05, 0.30), (0, -2.60, 0.14), (0, -3.10, 0.06)], [(t, w * 1.06, u * 1.04, d * 1.04) for t, w, u, d in EEL])
    cuts = cuts_of(9)
    body(f, b, cuts, lambda k: mix(c1, (104, 108, 124), k / 9), c2)
    r = random.Random(21)
    for i in range(20):  # ringed spots
        t, d = 0.03 + 0.90 * (i + 0.5) / 20, 90 + (-1) ** i * r.uniform(20, 92)
        q = r.uniform(0.75, 1.15)
        patch(f, b, cuts, t, d, 0.022 * q, 23 * q, c3, tag="fin", seg=10, rings=1, ragged=0.08, rng=r)
    m = headmat(b, 0, 1.12)
    j = snapper(f, m, c1, c2, [(-0.34, 0, 0.32, 0.30, 0.30), (-0.05, 0.06, 0.44, 0.28, 0.44), (0.20, 0.10, 0.42, 0.18, 0.47), (0.42, 0.08, 0.27, 0.13, 0.40), (0.58, 0.05, 0.14, 0.10, 0.28), (0.64, 0.04, 0.05, 0.05, 0.14)],
                [(-0.20, 0, 0.05, 0.22, 0.36), (0.10, -0.01, 0.04, 0.28, 0.46), (0.34, 0.0, 0.04, 0.23, 0.42), (0.54, 0.02, 0.04, 0.13, 0.29), (0.62, 0.03, 0.02, 0.05, 0.14)], gape=15, hinge=(0.0, -0.12), hole=(0.26, -0.12, 0.36, 0.34, 0.10), jaw_rgb=c1)
    # fat lips and a snaggle of teeth
    lip = lambda k, z: [(math.sin(a) * 0.42 * k, 0.16 + math.cos(a) * 0.45 * k, z - 0.05 * abs(math.sin(a)) ** 3) for a in np.linspace(-1.75, 1.75, 17)]
    f.add("Lips", tube(np.array(lip(1.0, 0.0)), 0.062, 7).xf(m), c2)
    f.add("Lips", tube(np.array(lip(0.97, 0.03)), 0.058, 7).xf(j), c2)
    f.add("Teeth", both(join(cone((0.09, 0.58, -0.02), (0.095, 0.60, -0.20), 0.048, 6, sharp=True), cone((0.22, 0.52, -0.02), (0.225, 0.53, -0.14), 0.04, 6, sharp=True), cone((0.32, 0.40, -0.02), (0.32, 0.41, -0.12), 0.036, 6, sharp=True))).xf(m), BONE)
    f.add("Teeth", both(join(cone((0.15, 0.55, 0.04), (0.155, 0.57, 0.19), 0.044, 6, sharp=True), cone((0.27, 0.47, 0.03), (0.275, 0.47, 0.14), 0.036, 6, sharp=True))).xf(j), BONE)
    eyes(f, (0.30, 0.34, 0.33), (0.70, 0.62, 0.34), 0.185, iris=(120, 200, 255), lid=0.46, tilt=17, lid_rgb=c1, m=m, look=(0.08, -0.06), low=0.0)
    f.add("Head", both(ell((0.40, 0.02, -0.18), (0.13, 0.20, 0.17), 10, 6)).xf(m), c1)
    ridge(f, b, cuts, hump((0, 0.16), (0.25, 0.28), (0.8, 0.22), (1, 0.12)), c3, per=3, lean=0.35, notch=0.84, th=0.04)
    side_fins(f, b, 0.07, 0.66, c3, n=6, a0=10, a1=96, width=0.40, notch=0.88, shape=lambda x: np.sin(0.9 + x * 1.5))
    tail_fan(f, b, cuts, [0.28, 0.38, 0.42, 0.38, 0.28], [-52, -26, 0, 26, 52], c3, notch=0.9)


# ------------------------------------------------------------------------------- boxfish and puffers
class Ball:
    """A rounded box (k = 2 a ball, 6 nearly a cube) with half sizes r; taper narrows it toward the nose."""

    def __init__(self, r, k=4.0, taper=0.0, tail=0.0):
        self.r, self.k, self.taper, self.tail = np.array(r, float), k, taper, tail

    def at(self, d, grow=1.0):
        d = np.atleast_2d(np.asarray(d, float))
        d = d / np.linalg.norm(d, axis=1, keepdims=True)
        p = d / np.sum(np.abs(d) ** self.k, axis=1, keepdims=True) ** (1 / self.k) * self.r * grow
        y = p[:, 1] / self.r[1]
        s = 1 - self.taper * np.maximum(y, 0) ** 2 - self.tail * np.maximum(-y, 0) ** 2
        p[:, 0] *= s
        p[:, 2] *= s
        return p

    def one(self, d, grow=1.0):
        return self.at(d, grow)[0]

    def nrm(self, d):
        d = unit(np.asarray(d, float))
        a = unit(np.cross(d, V(0.3, 0.5, 0.81)))
        b = np.cross(d, a)
        e = 0.02
        n = np.cross(self.one(d + a * e) - self.one(d - a * e), self.one(d + b * e) - self.one(d - b * e))
        return unit(n if n @ d > 0 else -n)

    def geo(self, seg=26, rings=17):
        u = ell((0, 0, 0), 1, seg, rings)
        v = self.at(u.v)
        return Geo(v, smooth(v, u.f, v * 0), u.f)

    def frame(self, d, up=(0, 0, 1), sink=0.0):
        n = self.nrm(d)
        return frame(self.one(d) - n * sink, n, up)

    def spot(self, d, r, grow=1.02, seg=12, rings=2, stretch=1.0, ragged=0.0, rng=None):
        """a flat round marking of radius r (as an angle, radians)"""
        M = frame((0, 0, 0), d)[:3, :3]
        rows = []
        k = 1 + (np.array([rng.uniform(-ragged, ragged) for _ in range(seg)]) if ragged else np.zeros(seg))
        for q, g in [(0.0, grow)] + [(q, grow) for q in np.linspace(0, 1, rings + 1)[1:]] + [(1.04, 0.975)]:
            a = np.linspace(0, TAU, seg, endpoint=False)
            loc = np.stack([np.cos(a) * q * r * k, np.sin(a) * q * r * k * stretch, np.ones(seg)], 1)
            rows.append(self.at(loc @ M.T, g))
        v = np.concatenate(rows)
        f = grid_faces(len(rows), seg, True)
        return Geo(v, smooth(v, f, v * 0), f)


def cut_geo(g, height):
    """slices a geo where height(points) = 0; returns (above, below) with a clean edge"""
    h = height(g.v[:, 0], g.v[:, 1], g.v[:, 2])
    out = []
    for sign in (1, -1):
        v, n, k = list(g.v), list(g.n), []
        for tri in g.f:
            poly = []
            for a, b in zip(tri, np.roll(tri, -1)):
                ha, hb = h[a] * sign, h[b] * sign
                if ha >= 0:
                    poly.append(a)
                if (ha >= 0) != (hb >= 0):
                    u = ha / (ha - hb)
                    v.append(g.v[a] * (1 - u) + g.v[b] * u)
                    n.append(unit(g.n[a] * (1 - u) + g.n[b] * u))
                    poly.append(len(v) - 1)
            k += [(poly[0], poly[x], poly[x + 1]) for x in range(1, len(poly) - 1)]
        out.append(Geo(np.array(v), np.array(n), k))
    return out


def pouty(f, b, y_dir, size, rgb, inner=(140, 40, 60)):
    M = b.frame(y_dir, sink=0.01) @ S(size)
    a = np.linspace(0, TAU, 13)
    f.add("Lips", tube(np.stack([np.cos(a) * 1.0, np.sin(a) * 0.72, 0.18 + a * 0], 1), 0.36, 7, cap=False).xf(M), rgb)
    f.add("Mouth", ell((0, 0, 0.12), (0.8, 0.55, 0.22), 10, 6).xf(M), inner)


def puff_fins(f, b, rgb, size=1.0, tail=(0.42, 0.50, 0.52, 0.50, 0.42), tail_rgb=None, stem_rgb=None, tips=None, z=0.0, notch=0.9):
    """tail on two spine pieces, side fins, little back and belly fins"""
    y = -b.r[1] * 0.96
    sr = stem_rgb or rgb
    f.add("Spine1_0", tube(np.array([(0, y + 0.10, z), (0, y - 0.10, z), (0, y - 0.24, z)]), [0.20 * size, 0.12 * size, 0.085 * size], 9), sr)
    g = fan((0, y - 0.20, z), (0, -1, 0), (0, 0, 1), np.linspace(-52, 52, len(tail)), np.array(tail) * size, width=0.15 * size, notch=notch, th=0.035, split=0.68 if tips else None)
    if tips:
        f.add("Spine1_1", g[0], tail_rgb or rgb)
        f.add("Spine1_1_tip", g[1], tips)
    else:
        f.add("Spine1_1", g, tail_rgb or rgb)
    p = b.one((1, -0.12, -0.22), 0.96)
    g = fan(p, unit(V(0.80, -0.55, 0.05)), unit(V(-0.25, -0.35, -0.9)), np.linspace(-62, 52, 6), np.array([0.34, 0.42, 0.45, 0.43, 0.38, 0.30]) * size, width=0.24 * size, notch=0.92, th=0.035)
    f.add("Fin_pectoral_R", g, rgb)
    f.add("Fin_pectoral_L", g.mirror(), rgb)
    for s in (1, -1):
        d = V(0, -0.62, 0.78 * s)
        p = b.one(d, 0.95)
        f.add("Fin_back" if s > 0 else "Fin_under", fan(p, unit(V(0, -0.62, 0.8 * s)), unit(V(0, -0.8, -0.62 * s)), np.linspace(-44, 34, 4), np.array([0.30, 0.38, 0.36, 0.26]) * size, width=0.26 * size, notch=0.92, th=0.035), rgb)


@fish("Boxfish", cam=-44, tilt=18, lod=1.0)
def boxfish(f):
    c1, c2 = (255, 216, 48), (42, 42, 48)
    b = Ball((0.66, 0.80, 0.64), 4.6, taper=0.20, tail=0.10)
    top, low = cut_geo(b.geo(28, 19), lambda x, y, z: z + 0.36 + 0.03 * np.sin(y * 9))
    f.add("Head", top, c1)
    f.add("Head_belly", low, (255, 244, 190))
    r = random.Random(1)
    spots = []
    for x, z in ((0.0, 0.62), (0.62, 0.16), (-0.62, 0.16)):  # top and both sides
        for u in (-0.62, -0.20, 0.22):
            for v in (-0.36, 0.06, 0.46) if x else (-0.42, 0.0, 0.42):
                if x and (u > 0.1 and v > 0.0):
                    continue
                d = V(x, u, v) if x else V(v, u, z)
                spots.append((d + V(0, r.uniform(-0.05, 0.05), 0.0), r.uniform(0.105, 0.155)))
    f.add("Head_spots", join(*[b.spot(d, q, seg=10, rings=1) for d, q in spots]), c2)
    eyes(f, b.one((0.60, 0.62, 0.30), 0.97), (0.72, 0.66, 0.14), 0.235, iris=(70, 170, 255), lid=0.06, tilt=-6, lid_rgb=c1, look=(0.10, 0.02), pupil=33)
    pouty(f, b, (0, 1, -0.16), 0.115, (255, 150, 80))
    f.add("Mouth_blush", both(b.spot((0.60, 0.74, -0.16), 0.10, seg=10, rings=1)), (255, 150, 130))
    puff_fins(f, b, (255, 176, 40), 1.0, tail_rgb=(255, 176, 40), stem_rgb=c1)


@fish("Spotted Boxfish", cam=-44, tilt=18, lod=1.0)
def spotted(f):
    c1, c2, c3 = (52, 84, 188), (255, 255, 255), (255, 208, 48)
    b = Ball((0.64, 0.86, 0.62), 5.0, taper=0.22, tail=0.10)
    top, low = cut_geo(b.geo(28, 19), lambda x, y, z: z + 0.30)
    f.add("Head", top, c1)
    f.add("Head_belly", low, c3)
    seam = []
    for x in np.linspace(0, TAU, 33):  # a keel where blue meets gold
        d = V(math.cos(x), math.sin(x) * 1.2, -0.4)
        for _ in range(12):
            d[2] *= -0.30 / b.one(d)[2]
        seam.append(b.one(d, 1.0))
    f.add("Head_spots", tube(np.array(seam), 0.034, 6, cap=False), c2)
    r = random.Random(7)
    spots = []
    for i in range(60):  # even scatter, more on top
        z = 1 - 1.25 * (i + 0.5) / 60
        t = i * 2.399963
        q = math.sqrt(max(0, 1 - z * z))
        d = V(math.cos(t) * q, math.sin(t) * q, z)
        if d[1] > 0.50 and abs(d[0]) > 0.18 and z < 0.75:
            continue
        spots.append(b.spot(d, r.uniform(0.052, 0.078), seg=7, rings=1, grow=1.016))
    f.add("Head_spots", join(*spots), c2)
    # cow horns in front, a pair of spurs behind
    f.add("Snout", both(join(horn([b.one((0.42, 0.62, 0.66), 0.94), b.one((0.42, 0.62, 0.66), 0.94) + V(0.04, 0.20, 0.16), b.one((0.42, 0.62, 0.66), 0.94) + V(0.05, 0.46, 0.20)], 0.105, 7, 8), horn([b.one((0.62, -0.72, -0.62), 0.93), b.one((0.62, -0.72, -0.62), 0.93) + V(0.05, -0.36, -0.08)], 0.10, 5, 7))), c3)
    eyes(f, b.one((0.62, 0.62, 0.24), 0.97), (0.74, 0.64, 0.14), 0.235, iris=c3, lid=0.10, tilt=2, lid_rgb=c1, look=(0.10, 0.02), pupil=33)
    pouty(f, b, (0, 1, -0.20), 0.115, (255, 150, 170))
    puff_fins(f, b, (90, 190, 255), 1.05, stem_rgb=c1, tips=c3)


@fish("Ringed Planet Puffer", cam=-40, tilt=16, lod=1.0)
def planet(f):
    c1, c2, c3 = (228, 158, 92), (255, 226, 166), (168, 104, 255)
    b = Ball((0.80, 0.82, 0.76), 2.15)
    g = b.geo(28, 21)
    # cloud belts, wavy like a gas giant's
    a, bb = cut_geo(g, lambda x, y, z: np.sin((z + 0.022 * np.sin(4 * np.arctan2(y, x))) * 13.2 + 0.6))
    f.add("Head", a, c1)
    f.add("Head_belly", bb, c2)
    r = random.Random(3)
    f.add("Head_spots", join(b.spot((0.92, -0.30, -0.20), 0.24, stretch=0.62, seg=14), b.spot((-0.9, -0.2, 0.30), 0.18, stretch=0.62), b.spot((0.30, -0.5, 0.85), 0.15, seg=10), b.spot((-0.4, 0.05, 0.95), 0.11, seg=10), b.spot((0.72, -0.62, 0.42), 0.10, seg=10)), (206, 92, 62))
    M = R("y", -16) @ R("x", 11)
    f.add("Head_ring", annulus(1.02, 1.22, 0.035, 40).xf(M), c3, "n")
    f.add("Head_ring", annulus(1.27, 1.48, 0.035, 40).xf(M), c2)
    # a moon riding on the ring
    f.add("Head_ring", ell((M @ V(1.25 * math.cos(-0.5), 1.25 * math.sin(-0.5), 0.02, 1))[:3], 0.15, 12, 8), (240, 238, 250))
    r2 = [star((M @ V(1.36 * math.cos(q), 1.36 * math.sin(q), 0.06, 1))[:3], 0.07, (0.4, 0.6, 0.7)) for q in (0.9, 2.2, 3.6, 4.6)]
    f.add("Head_star", join(*r2), (255, 246, 170), "n")
    eyes(f, b.one((0.52, 0.80, 0.34), 0.97), (0.55, 0.80, 0.24), 0.235, iris=c3, glow=True, lid=0.10, tilt=-4, lid_rgb=c2, look=(0.06, 0.02), pupil=32)
    pouty(f, b, (0, 1, -0.10), 0.095, (206, 92, 62))
    puff_fins(f, b, c3, 1.0, stem_rgb=c1, tips=(255, 246, 170))


def gem(sub=2):
    """a ball of flat facets"""
    t = (1 + 5 ** 0.5) / 2
    v = [unit(V(*p)) for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(sub - 1):
        mid, g = {}, []

        def half(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                mid[k] = len(v)
                v.append(unit(v[a] + v[b]))
            return mid[k]
        for a, b, c in f:
            x, y, z = half(a, b), half(b, c), half(c, a)
            g += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = g
    return np.array(v), np.array(f)


@fish("Prism Puffer", cam=-40, tilt=16, lod=1.0)
def prism(f):
    c1, c2 = (128, 240, 255), (255, 128, 255)
    b = Ball((0.74, 0.76, 0.72), 2.0)
    v, fs = gem(2)
    g = flat(v * b.r, fs)
    c = (v[fs]).mean(1)
    tone = np.array([(int(math.floor((p[0] * 1.3 + p[2] * 2.1 + p[1] * 0.7) * 2.0 + 30)) + i) % 3 for i, p in enumerate(c)])
    for k, col in enumerate((c1, (178, 206, 255), (220, 176, 255))):
        f.add("Head" if k == 0 else f"Head_facet{'ab'[k - 1]}", Geo(g.v, g.n, g.f[tone == k]), col)
    # rows of crystals, each row its own colour of the rainbow, clear of the face
    cols = [(255, 112, 150), (255, 190, 90), (150, 246, 150), (110, 200, 255), (190, 130, 255)]
    n = 46
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        t = i * 2.399963
        q = math.sqrt(1 - z * z)
        d = V(math.cos(t) * q, math.sin(t) * q, z)
        if d[1] > 0.42 or d[1] < -0.90:
            continue
        k = int((1 - d[1]) * 2.45) % 5
        p = b.one(d)
        ln = 0.24 + 0.16 * ((i * 7) % 5) / 4 + 0.10 * max(0, d[2])
        dd = unit(d + V(0, -0.35, 0))
        f.add(f"Spikes{'abcde'[k]}", crystal(p - dd * 0.05, p + dd * ln, 0.075, 5), cols[k], "g" if False else "")
    f.add("Crest", join(crystal((0, 0.10, 0.66), (0, 0.02, 1.30), 0.12, 6), both(crystal((0.17, 0.04, 0.62), (0.32, -0.06, 1.08), 0.09, 6))), (255, 250, 255), "n")
    eyes(f, b.one((0.52, 0.80, 0.20), 0.96), (0.55, 0.82, 0.14), 0.235, iris=c2, glow=True, lid=0.08, tilt=-4, lid_rgb=(178, 206, 255), look=(0.06, 0.02), pupil=32)
    pouty(f, b, (0, 1, -0.24), 0.095, (255, 128, 200))
    puff_fins(f, b, c2, 1.0, stem_rgb=c1, tips=(255, 250, 255), notch=0.7)


# ------------------------------------------------------------------------------- seahorses
SEA = [(0, -0.12, 1.02), (0, -0.16, 0.74), (0, -0.02, 0.36), (0, 0.06, -0.02), (0, -0.02, -0.42), (0, -0.14, -0.76), (0, -0.08, -1.08), (0, 0.18, -1.24), (0, 0.42, -1.10), (0, 0.44, -0.86), (0, 0.27, -0.78), (0, 0.20, -0.90)]
SEA = [(x, y * 1.04, z * 0.90 + 0.06) for x, y, z in SEA]


def seahorse(f, back, belly, fin_rgb, iris, girth=1.14, eyesize=0.19, sides=(1, -1), crown=None, tips=None, tmat="n", snout_rgb=None, glow=False, dorsal=0.62, blush=None, armor=0.07, lid=0.1, tilt=-4):
    b = Body(SEA, [(0, 0.23, 0.24, 0.24), (0.09, 0.28, 0.29, 0.30), (0.24, 0.35 * girth, 0.33 * girth, 0.38 * girth), (0.36, 0.33 * girth, 0.31 * girth, 0.36 * girth), (0.5, 0.20, 0.20, 0.21), (0.7, 0.13, 0.13, 0.135), (0.88, 0.085, 0.085, 0.09), (1, 0.035, 0.035, 0.035)])
    cuts = [0, 0.09, 0.18, 0.27, 0.36, 0.46, 0.57, 0.69, 0.83, 1.0]
    body(f, b, cuts, back, belly, limb="SpineV1", armor=armor, rings=4, low=212)
    c1 = back(0) if callable(back) else back
    cb = belly(0) if callable(belly) else belly
    m = T(0, -0.02, 1.20) @ R("x", -14) @ S(1.27)
    top, bot = loft([(-0.34, 0.0, 0.16, 0.18, 0.16), (-0.18, 0.04, 0.29, 0.29, 0.26), (0.04, 0.05, 0.33, 0.30, 0.29), (0.24, 0.0, 0.20, 0.21, 0.19), (0.38, -0.03, 0.105, 0.115, 0.11), (0.62, -0.04, 0.085, 0.09, 0.09), (0.76, -0.04, 0.12, 0.125, 0.12), (0.82, -0.04, 0.10, 0.105, 0.10)], 17, 18, 1.0, low=(214, 326))
    f.add("Head", top.xf(m), c1)
    f.add("Head_belly", bot.xf(m), cb)
    f.add("Mouth", ell((0, 0.815, -0.04), (0.075, 0.03, 0.08), 9, 5).xf(m), (120, 30, 54))
    if snout_rgb:
        for y in (0.44, 0.55, 0.66):
            f.add("Snout", tube(np.array([(0, y - 0.018, -0.035), (0, y, -0.035), (0, y + 0.018, -0.035)]), [0.088, 0.108, 0.088], 12).xf(m), snout_rgb)
    eyes(f, (0.225, 0.10, 0.08), (0.92, 0.36, 0.14), eyesize, iris=iris, glow=glow, lid=lid, tilt=tilt, lid_rgb=c1, m=m, pupil=32, look=(0.1, 0.02), sides=sides)
    if blush:
        f.add("Mouth_blush", both(ell((0.20, 0.22, -0.10), (0.045, 0.06, 0.045), 8, 5)).xf(m), blush)
    # the back fin and the two little ear fins
    t = 0.30
    root = b.pt(t, 90, 0.86)
    g = fan(root, V(0, -1, 0.12), V(0, -0.12, -1), np.linspace(-46, 46, 7), dorsal * np.array([0.72, 0.9, 1, 1.02, 1, 0.9, 0.72]), width=0.50, notch=0.86, th=0.035, split=0.68 if tips else None)
    if tips:
        f.add("Fin_dorsal", g[0], fin_rgb), f.add("Fin_dorsal", g[1], tips, tmat)
    else:
        f.add("Fin_dorsal", g, fin_rgb)
    g = fan((0.20, -0.20, 0.0), unit(V(0.72, -0.62, 0.1)), V(0, 0.05, 1), np.linspace(-44, 44, 5), [0.22, 0.29, 0.32, 0.29, 0.22], width=0.18, notch=0.86, th=0.03).xf(m)
    f.add("Fin_pectoral_R", g, fin_rgb), f.add("Fin_pectoral_L", g.mirror(), fin_rgb)
    return b, cuts, m


def coronet(m, h=0.30, n=5, r=0.055, lean=-0.25, base=0.13):
    out = [ell((0, -0.02, 0.37), (0.13, 0.15, 0.07), 10, 6)]
    for i in range(n):
        a = TAU * i / n + math.pi / 2
        p = V(math.cos(a) * base * 0.7, -0.02 + math.sin(a) * base, 0.38)
        out.append(horn([p, p + V(math.cos(a) * 0.05, math.sin(a) * 0.06 + lean * 0.2, h * 0.6), p + V(math.cos(a) * 0.12, math.sin(a) * 0.12 + lean * 0.5, h)], r, 5, 6))
    return join(*out).xf(m)


def leaf(p, d, up, ln, w):
    """a leaf blade"""
    p, d = np.asarray(p, float), unit(np.asarray(d, float))
    s = unit(np.cross(d, np.asarray(up, float)))
    q = p + d * ln
    n = np.cross(s, d)
    return fin([(p - s * w * 0.15, q, p + d * ln * 0.45 - s * w * 1.5), (p, q + d * 0.02, p + d * ln * 0.5 + n * 0.05), (p + s * w * 0.15, q, p + d * ln * 0.45 + s * w * 1.5)], n, th=0.03, notch=1.0, vs=3)


@fish("Leafy Seahorse", cam=-62, tilt=10)
def leafy(f):
    c1, c2, c3 = (158, 200, 62), (232, 246, 158), (94, 140, 34)
    b, cuts, m = seahorse(f, lambda k: mix(c1, (120, 170, 48), k / 9), c2, c3, (255, 176, 40), snout_rgb=c3, blush=(255, 170, 110), dorsal=0.50)
    lv = []
    for p, d, l in (((0, 0.0, 0.34), (0.0, 0.25, 1), 0.52), ((0.09, -0.12, 0.32), (0.55, -0.45, 0.85), 0.46), ((-0.09, -0.12, 0.32), (-0.55, -0.45, 0.85), 0.46), ((0, -0.24, 0.26), (0, -0.95, 0.75), 0.48), ((0, 0.66, 0.02), (0, 0.35, 1), 0.24)):
        lv.append(leaf(p, d, (0, 1, 0.2), l, 0.16))
    f.add("Crest", join(*lv).xf(m), c3)
    # leaves down the back and out to the sides, on little stalks
    for k, t, dg, l in ((1, 0.13, 52, 0.52), (1, 0.14, 128, 0.52), (4, 0.42, 90, 0.52), (5, 0.52, 44, 0.44), (5, 0.52, 136, 0.44), (6, 0.63, 90, 0.42), (7, 0.76, 60, 0.32), (7, 0.76, 120, 0.32)):
        n = b.nrm(t, dg)
        p = b.pt(t, dg, 0.92)
        d = unit(n + V(0, 0, 0.35))
        f.add(f"SpineV1_{k}_leaf", tube(np.array([p, p + d * 0.10, p + d * 0.18]), [0.035, 0.028, 0.022], 5), c3)
        f.add(f"SpineV1_{k}_leaf", leaf(p + d * 0.12, d, (0, 1, 0.3) if abs(d[1]) < 0.8 else (0, 0, 1), l, 0.17), c3)
    for k, t in ((2, 0.225), (3, 0.315)):
        for dg in (-38, 218):
            f.add(f"SpineV1_{k}_leaf", leaf(b.pt(t, dg, 0.92), b.nrm(t, dg) + V(0, 0.1, -0.2), (0, 0, 1), 0.36, 0.15), c3)


@fish("Starlight Seahorse", cam=-62, tilt=10)
def starlight(f):
    c1, c2, c3 = (58, 78, 190), (255, 240, 128), (255, 255, 255)
    b, cuts, m = seahorse(f, lambda k: mix((66, 88, 206), (40, 40, 130), k / 8), (150, 176, 255), (214, 226, 255), c2, snout_rgb=c2, glow=True, tips=c2, dorsal=0.64)
    f.add("Crest", coronet(m, 0.22), c2)
    f.add("Crest_star", star((0, -0.06, 0.78), 0.23, (1, 0.35, 0.0), thick=0.32).xf(m), c2, "n")
    r = random.Random(5)
    for k in range(7):
        for s in (-1, 1):
            t = (cuts[k] + cuts[k + 1]) / 2 + s * 0.008
            d = 90 + s * r.uniform(48, 76)
            q = (0.10 if k < 4 else 0.065) * r.uniform(0.85, 1.15)
            f.add(f"SpineV1_{k}_star", star(b.pt(t, d, 1.03), q, b.nrm(t, d), thick=0.3), c2, "n")
    f.add("SpineV1_8_star", star(b.c(1.0) + V(0, 0.0, 0.0), 0.13, (1, 0, 0), thick=0.35), c2, "n")


@fish("Aurora Seahorse", cam=-62, tilt=10)
def aurora(f):
    c1, c2, c3 = (48, 224, 160), (160, 96, 255), (255, 255, 255)
    b, cuts, m = seahorse(f, lambda k: mix(c1, (124, 84, 240), min(1, k / 7)), lambda k: mix((206, 255, 232), (222, 200, 255), min(1, k / 7)), c2, c2, snout_rgb=c2, glow=True, blush=(255, 150, 220), dorsal=0.2)
    f.add("Crest", coronet(m, 0.42, 5, 0.06, -0.6), c2)
    # the aurora: three veils of light streaming off the back, each a different colour
    for i, (col, t0, ln, off) in enumerate((((90, 255, 190), 0.13, 1.10, 0.22), ((90, 210, 255), 0.22, 1.25, 0.04), ((190, 120, 255), 0.31, 1.05, -0.16))):
        rays = []
        for j in range(7):
            u = j / 6
            t = t0 + u * 0.13
            p = b.pt(t, 90, 0.85)
            x = 0.12 * math.sin(u * 5 + i * 2)
            tip = p + V(x, -ln * (0.72 + 0.28 * math.sin(u * math.pi)), 0.34 + off - u * 0.18 + 0.07 * math.sin(u * 9))
            rays.append((p, tip, p + V(-x, -ln * 0.5, -0.02 + off * 0.3)))
        f.add("Fin_dorsal", fin(rays, V(1, 0, 0), th=0.03, notch=0.95, vs=4), col, "n")
    for k in range(4, 9):
        t = (cuts[k] + cuts[k + 1]) / 2
        band(f, b, cuts, t - 0.014, t + 0.014, (90, 255, 190), grow=1.05, seg=12, tag="glow", mat="n", n=1)


@fish("Mismatched Seahorse", cam=-62, tilt=10)
def mismatched(f):
    c1, c2, c3 = (64, 224, 160), (255, 96, 224), (255, 224, 64)
    blue, orange = (84, 170, 255), (255, 150, 70)
    quilt = [c1, c3, c2, blue, c1, orange, c2, c3, blue]
    b, cuts, m = seahorse(f, lambda k: quilt[k], lambda k: quilt[(k + 4) % 9], orange, c2, girth=1.18, snout_rgb=c2, sides=(-1,), eyesize=0.245, dorsal=0.58, tips=blue, tmat="", lid=0.05)
    # the other eye is smaller, sleepier and another colour
    eyes(f, (0.225, 0.12, 0.05), (0.92, 0.36, 0.14), 0.15, iris=orange, lid=0.42, tilt=-10, lid_rgb=c3, m=m, pupil=30, look=(0.1, 0.0), sides=(1,))
    f.add("Head_patch", ell((0.16, 0.08, 0.10), (0.15, 0.22, 0.24), 12, 8).xf(m), c3)
    # one horn, one antenna with a button, a bow tie
    f.add("Horns", horn([(-0.11, 0.0, 0.32), (-0.18, -0.04, 0.55), (-0.16, -0.16, 0.74)], 0.075, 9, 7, 0.14).xf(m), c3)
    p = curve([(0.11, -0.02, 0.32), (0.20, -0.02, 0.56), (0.14, 0.08, 0.80)], 7)
    f.add("Crest", join(tube(p, 0.028, 6), ell(p[-1], 0.095, 10, 7)).xf(m), c2)
    f.add("Crest", coronet(m, 0.16, 3, 0.05), c2)
    n = b.pt(0.075, 270, 1.0) + V(0, 0.06, 0.02)
    wing = fin([(n, n + V(0.34, 0.02, 0.17)), (n - V(0, 0, 0.02), n + V(0.38, 0.05, 0.0)), (n - V(0, 0, 0.04), n + V(0.34, 0.02, -0.19))], V(0, 1, 0), th=0.06, notch=0.95)
    f.add("SpineV1_0_bow", join(both(wing), ell(n, 0.075, 9, 7)), (255, 70, 110))
    # stitches where the patches meet
    for k in (2, 3, 4):
        for d in (30, 66, 102, 138):
            p, q = b.pt(cuts[k] - 0.018, d, 1.07), b.pt(cuts[k] + 0.018, d, 1.05)
            f.add(f"SpineV1_{k}_stitch", tube(np.array([p, (p + q) / 2 + b.nrm(cuts[k], d) * 0.012, q]), 0.016, 5), (70, 50, 90))


# ------------------------------------------------------------------------------- crabs
def limb(f, name, pts, radii, cols, seg=8, per=4, knuckle=1.12, mats=None, tagless=True):
    """a jointed leg or arm: pts = joints; every piece is a tapered tube with a round knuckle"""
    for k in range(len(pts) - 1):
        p, q = np.asarray(pts[k], float), np.asarray(pts[k + 1], float)
        path = np.array([p + (q - p) * u for u in np.linspace(0, 1, per)])
        r = radii[k] + (radii[k + 1] - radii[k]) * np.linspace(0, 1, per) ** 0.8
        g = [tube(path, r, seg)]
        if knuckle and k:
            g.append(ell(p, radii[k] * knuckle, 8, 6))
        f.add(f"{name}_{k}", join(*g), cols[k], (mats or [""] * 9)[k])


def pincer(m, size=1.0, gape=26, teeth_n=3):
    """a claw: a fat palm and two curved fingers, pointing along +Y"""
    palm = ell((0, 0.20, 0), (0.21, 0.30, 0.25), 14, 9)
    top = tube(curve([(0, 0.34, 0.11), (0, 0.62, 0.21), (0, 0.86, 0.13), (0, 0.97, 0.01)], 8), np.array([0.145, 0.15, 0.14, 0.12, 0.095, 0.07, 0.04, 0.003]), 8)
    low = tube(curve([(0, 0.32, -0.11), (0, 0.56, -0.20), (0, 0.76, -0.15), (0, 0.87, -0.05)], 7), np.array([0.12, 0.115, 0.10, 0.085, 0.06, 0.035, 0.003]), 8).xf(T(0, 0.3, -0.1) @ R("x", -gape * 0.5) @ T(0, -0.3, 0.1))
    bumps = join(*[ell((0, 0.52 + 0.12 * i, 0.075 + 0.015 * i), 0.042 - 0.006 * i, 7, 5) for i in range(teeth_n)])
    M = m @ S(size)
    return palm.xf(M), join(top, low).xf(M), bumps.xf(M)


def stalk_eyes(f, base, tip, size, iris, skin, r=0.05, glow=False, **kw):
    f.add("Head", both(tube(np.array([base, (np.asarray(base) + tip) / 2, tip]), [r * 1.3, r, r], 8)), skin)
    eyes(f, tip, (0.42, 1.0, 0.18), size, iris=iris, glow=glow, lid_rgb=skin, bulge=0.9, **kw)


@fish("Spider Crab King", view="front", cam=-30, tilt=16, lod=0.78)
def crab_king(f):
    c1, c2, c3, gold = (232, 104, 48), (255, 196, 148), (112, 34, 20), (255, 206, 56)
    # a pear-shaped shell, pointed in front, knobbly on top
    top, low = loft([(-0.72, 0.14, 0.05, 0.05, 0.10), (-0.62, 0.14, 0.30, 0.16, 0.42), (-0.30, 0.16, 0.50, 0.24, 0.70), (0.08, 0.16, 0.50, 0.26, 0.70), (0.42, 0.14, 0.38, 0.22, 0.52), (0.66, 0.12, 0.24, 0.16, 0.34), (0.78, 0.11, 0.08, 0.06, 0.16)], 15, 24, 0.95, low=(188, 352))
    f.add("Head", top, c1)
    f.add("Head_belly", low, c2)
    sp = []
    for i in range(26):
        a = i * 2.399963
        q = math.sqrt((i + 0.5) / 26)
        x, y = math.cos(a) * q * 0.60, math.sin(a) * q * 0.56 - 0.12
        if y > 0.16 or (abs(x) < 0.26 and abs(y + 0.18) < 0.26):
            continue
        z = 0.16 + 0.50 * math.sqrt(max(0.02, 1 - (x / 0.74) ** 2 - ((y + 0.1) / 0.74) ** 2))
        d = unit(V(x * 0.9, y * 0.7, 0.75))
        sp.append(cone(V(x, y, z) - d * 0.05, V(x, y, z) + d * 0.18, 0.075, 6))
    f.add("Spikes", join(*sp), c2)
    # the crown
    a = np.linspace(0, TAU, 21)
    M = T(0, -0.16, 0.62) @ R("x", 4)
    ring = lambda r, z: np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 + z], 1)
    cr = [tube(ring(0.30, 0.05), 0.050, 7, cap=False), tube(ring(0.31, 0.17), 0.030, 6, cap=False)]
    jewels = []
    for i in range(7):
        t = TAU * i / 7 + math.pi / 2
        u, s = V(math.cos(t), math.sin(t), 0), V(-math.sin(t), math.cos(t), 0)
        cr.append(fin([(u * 0.30 - s * 0.13 + V(0, 0, 0.02), u * 0.35 + V(0, 0, 0.46)), (u * 0.30 + V(0, 0, 0.02), u * 0.355 + V(0, 0, 0.47)), (u * 0.30 + s * 0.13 + V(0, 0, 0.02), u * 0.35 + V(0, 0, 0.46))], u, th=0.05, notch=1.0, web=1, vs=2))
        cr.append(ell(u * 0.355 + V(0, 0, 0.50), 0.055, 8, 6))
        jewels.append(ell(u * 0.335 + V(0, 0, 0.13), (0.055, 0.055, 0.065), 8, 6))
    f.add("Crown", join(*cr).xf(M), gold)
    f.add("Jewel", join(*jewels).xf(M), (64, 230, 255), "n")
    f.add("Crown_velvet", ell((0, 0, 0.12), (0.27, 0.27, 0.20), 14, 8).xf(M), (190, 24, 62))
    # face
    stalk_eyes(f, (0.22, 0.46, 0.34), V(0.27, 0.62, 0.62), 0.235, (255, 196, 40), c1, r=0.08, lid=0.24, tilt=10, look=(0.02, 0.0))
    f.add("Mouth", join(tube(np.array([(math.sin(t) * 0.22, 0.645 + 0.115 * math.cos(t), 0.085 - 0.05 * math.cos(t) + 0.05 * abs(math.sin(t))) for t in np.linspace(-1.2, 1.2, 9)]), 0.024, 5)), c3)
    # eight stilt legs, three pieces each
    for s in (1, -1):
        for k in range(4):
            sw = [0.62, 0.16, -0.28, -0.74][k]
            y0 = [0.30, 0.08, -0.16, -0.38][k]
            reach = [0.92, 1.06, 1.06, 0.94][k]
            hip = V(0.56 * s, y0, 0.12)
            d = unit(V(s, sw, 0))
            knee = hip + d * 0.60 * reach + V(0, 0, 0.56)
            shin = hip + d * 1.12 * reach + V(0, 0, 0.10)
            foot = hip + d * 1.30 * reach + V(0, 0, -0.86)
            limb(f, f"Leg{k + 1 + (0 if s > 0 else 4)}", [hip, knee, shin, foot], [0.115, 0.095, 0.085, 0.012], [c1, c2, c3], seg=8, per=3)
    # royal claws held up front
    for s in (1, -1):
        sh, el = V(0.46 * s, 0.40, 0.06), V(1.12 * s, 0.66, -0.06)
        w = V(1.14 * s, 1.00, 0.14)
        f.add("Claw", tube(curve([sh, el, w], 7), np.linspace(0.105, 0.09, 7), 8), c1)
        f.add("Claw", ell(el, 0.125, 9, 7), c1)
        palm, tips, bumps = pincer(T(*w) @ R("z", -8 * s) @ R("x", 22) @ R("y", 20 * s), 1.0)
        f.add("Claw", palm, c1)
        f.add("Claw", join(tips, bumps), c2)


@fish("Crystal Crab", view="front", cam=-30, tilt=18, lod=1.0)
def crystal_crab(f):
    c1, c2, c3 = (118, 214, 255), (206, 246, 255), (255, 255, 255)
    deep = (64, 150, 236)
    # faceted shell
    v, fs = gem(2)
    w = v.copy()
    w = np.sign(w) * np.abs(w) ** 0.92
    g = flat(w * V(0.78, 0.60, 0.42) + V(0, 0, 0.20), fs)
    c = v[fs].mean(1)
    tone = np.where(c[:, 2] < -0.05, 2, np.arange(len(fs)) % 3 == 0)
    f.add("Head", Geo(g.v, g.n, g.f[tone == 0]), c1)
    f.add("Head_facet", Geo(g.v, g.n, g.f[tone == 1]), c2)
    f.add("Head_belly", Geo(g.v, g.n, g.f[tone == 2]), deep)
    # a cluster of crystals growing out of the back, lit from inside
    r = random.Random(4)
    big = [((0, -0.14), (0, -0.10, 1), 1.10, 0.19), ((0.25, -0.18), (0.42, -0.18, 1), 0.86, 0.15), ((-0.26, -0.16), (-0.46, -0.12, 1), 0.92, 0.155), ((0.10, -0.38), (0.12, -0.62, 1), 0.78, 0.14), ((-0.14, -0.38), (-0.26, -0.66, 1), 0.70, 0.13), ((0.46, -0.10), (0.90, -0.10, 0.85), 0.58, 0.115), ((-0.48, -0.08), (-0.92, -0.05, 0.8), 0.56, 0.115), ((0.42, -0.34), (0.72, -0.6, 0.75), 0.52, 0.10), ((-0.42, -0.34), (-0.72, -0.62, 0.75), 0.50, 0.10)]
    for i, ((x, y), d, ln, rr) in enumerate(big):
        d = unit(V(*d))
        p = V(x, y, 0.40 - 0.22 * (abs(x) + abs(y)))
        f.add("Crest" if i % 2 else "CrestLight", crystal(p, p + d * ln, rr, 6), deep if i % 2 else c2)
    f.add("CrestGlow", join(*[crystal((x, y, 0.44), (x * 1.5, y - 0.05, 0.44 + h), 0.07, 5) for x, y, h in ((0.12, 0.02, 0.40), (-0.12, 0.03, 0.46), (0.30, 0.0, 0.26), (-0.32, 0.02, 0.24), (0.0, -0.30, 0.8))]), (150, 255, 250), "n")
    stalk_eyes(f, (0.21, 0.40, 0.36), V(0.255, 0.54, 0.60), 0.215, (60, 120, 255), c1, r=0.065, lid=0.08, tilt=-6, look=(0.02, 0.02))
    f.add("Mouth", tube(np.array([(math.sin(t) * 0.15, 0.585 + 0.03 * math.cos(t), 0.13 - 0.05 * math.cos(t)) for t in np.linspace(-1.2, 1.2, 9)]), 0.022, 5), (36, 84, 170))
    f.add("Mouth_blush", both(ell((0.36, 0.47, 0.17), (0.07, 0.03, 0.045), 8, 5, R("z", -36))), (255, 160, 214))
    for s in (1, -1):
        for k in range(3):
            sw = [0.42, -0.10, -0.62][k]
            hip = V(0.56 * s, [0.20, -0.06, -0.30][k], 0.10)
            d = unit(V(s, sw, 0))
            knee, foot = hip + d * 0.50 + V(0, 0, 0.26), hip + d * 0.88 + V(0, 0, -0.52)
            nm = f"Leg{k + 1 + (0 if s > 0 else 4)}"
            f.add(nm + "_0", join(crystal(hip - d * 0.06, knee + unit(knee - hip) * 0.10, 0.105, 6, 0.78)), deep)
            f.add(nm + "_1", crystal(knee, foot, 0.092, 6, 0.38), c2)
        sh, el = V(0.48 * s, 0.32, 0.10), V(1.02 * s, 0.56, -0.02)
        w = V(1.06 * s, 0.86, 0.14)
        f.add("Claw", join(crystal(sh, el + unit(el - sh) * 0.10, 0.10, 6, 0.82), crystal(el, w + unit(w - el) * 0.08, 0.10, 6, 0.8)), deep)
        M = T(*w) @ R("z", -8 * s) @ R("x", 26) @ R("y", 16 * s)
        big_ = 1.08 if s < 0 else 0.92
        f.add("Claw", join(crystal((0, -0.02, 0), (0, 0.62, 0.02), 0.25, 6, 0.6), crystal((0, 0.36, 0.10), (0, 1.02, 0.12), 0.145, 6, 0.45)).xf(M @ S(big_)), c1)
        f.add("Claw", crystal((0, 0.30, -0.12), (0, 0.84, -0.28), 0.12, 6, 0.4).xf(M @ S(big_)), c1)


@fish("Coral Golem", view="side", cam=-46, tilt=20, lod=0.75)
def golem(f):
    c1, c2, c3 = (255, 112, 134), (255, 212, 166), (48, 230, 198)
    rock, dark = (196, 92, 112), (124, 52, 78)
    # boulder of a head with a heavy brow
    b = Ball((0.62, 0.52, 0.52), 3.4, taper=0.10)
    r = random.Random(11)
    g = b.geo(22, 14)
    top, low = cut_geo(g, lambda x, y, z: z + 0.12 + 0.04 * np.sin(x * 11))
    M = T(0, 0.62, 0.34)
    f.add("Head", top.xf(M), c1)
    f.add("Head_belly", low.xf(M), c2)
    brow = Ball((0.60, 0.17, 0.125), 3.0).geo(18, 9)
    f.add("Head", both(Ball((0.31, 0.16, 0.115), 3.0).geo(12, 8).xf(T(0.27, 0.46, 0.27) @ R("y", -15) @ R("z", -10))).xf(M), rock)
    eyes(f, V(0.27, 0.47, 0.07) + V(0, 0.62, 0.34), (0.30, 1, 0.05), 0.20, iris=c3, glow=True, white=(92, 34, 66), iris_deg=58, pupil=30, lid=0.16, tilt=12, lid_rgb=c1)
    # a mouth like a crack, with two stone tusks
    crack = [(-0.34, 0.03), (-0.22, -0.03), (-0.12, 0.02), (0.0, -0.04), (0.12, 0.02), (0.22, -0.03), (0.34, 0.03)]
    f.add("Mouth", tube(np.array([b.one((x, 1.0, -0.30 + z), 1.0) for x, z in crack]), 0.036, 5).xf(M), dark)
    f.add("Teeth", both(cone((0.20, 0.50, -0.24), (0.23, 0.60, 0.02), 0.068, 6)).xf(M), (255, 248, 230))
    # four armour plates that bend, then a fan of a tail
    for k in range(4):
        y, sc = 0.16 - k * 0.34, 1 - k * 0.13
        pl = Ball((0.70 * sc, 0.27, 0.46 * sc), 3.0)
        up, dn = cut_geo(pl.geo(20, 13), lambda x, y_, z: z + 0.10)
        A = T(0, y, 0.30 - 0.05 * k) @ R("x", 9)
        f.add(f"Spine1_{k}", up.xf(A), mix(c1, rock, k / 4))
        f.add(f"Spine1_{k}_belly", dn.xf(A), c2)
    # coral growing all over it
    def branch(p, d, ln, w, lvl=2):
        d = unit(d)
        q = p + d * ln
        out = [tube(np.array([p, (p + q) / 2, q]), [w, w * 0.9, w * 0.82], 6)]
        if lvl == 0:
            tips.append(ell(q, w * 1.18, 7, 5))
            return out
        ax = unit(np.cross(d, V(0.2, 1, 0.1)))
        for sg in (1, -1):
            e = unit(d * 0.86 + ax * sg * r.uniform(0.38, 0.62) + V(r.uniform(-0.15, 0.15), r.uniform(-0.25, 0.1), 0.15))
            out += branch(q, e, ln * r.uniform(0.74, 0.92), w * 0.80, lvl - 1)
        return out
    tips = []
    f.add("Horns", join(*branch(V(0.34, 0.50, 0.76), V(0.45, -0.1, 1), 0.27, 0.115)), c2)
    f.add("Horns", join(*branch(V(-0.34, 0.50, 0.76), V(-0.45, -0.1, 1), 0.27, 0.115)), c2)
    f.add("Horns_tip", join(*tips), c3, "n")
    for k, (x, lvl, ln) in enumerate(((0.0, 2, 0.30), (0.24, 2, 0.23), (-0.20, 1, 0.26))):
        tips = []
        br = branch(V(x, 0.10 - k * 0.34, 0.68 - 0.09 * k), V(x * 0.8, -0.18, 1), ln, 0.12, lvl)
        f.add(f"Spine1_{k}_coral", join(*br), c2)
        f.add(f"Spine1_{k}_glow", join(*tips), c3, "n")
    # tube sponges and barnacles
    f.add("Spine1_3_coral", join(*[tube(np.array([(x, y, 0.40), (x * 1.2, y - 0.03, 0.40 + h), (x * 1.22, y - 0.03, 0.42 + h)]), [0.075, 0.095, 0.06], 8) for x, y, h in ((0.12, -0.86, 0.30), (-0.10, -0.90, 0.22), (0.0, -0.76, 0.36))]), c2)
    g = fan((0, -1.02, 0.16), V(0, -1, 0.10), V(1, 0, 0), np.linspace(-62, 62, 7), [0.42, 0.52, 0.58, 0.60, 0.58, 0.52, 0.42], width=0.34, notch=0.86, th=0.05, split=0.68)
    f.add("Spine1_3", g[0], rock)
    f.add("Spine1_3_glow", g[1], c3, "n")
    # six stubby pillars to walk on
    for s in (1, -1):
        for k in range(3):
            y = 0.34 - k * 0.42
            hip = V(0.48 * s, y, 0.12)
            knee, foot = hip + V(0.34 * s, 0.03 - 0.05 * k, 0.04), hip + V(0.42 * s, 0.03 - 0.07 * k, -0.48)
            limb(f, f"Leg{k + 1 + (0 if s > 0 else 3)}", [hip, knee, foot], [0.15, 0.15, 0.13], [rock, c2], seg=8, per=3)
    # great coral fists
    for s in (1, -1):
        sh, el, w = V(0.50 * s, 0.78, 0.16), V(0.92 * s, 1.06, 0.10), V(0.86 * s, 1.36, 0.14)
        f.add("Claw", join(tube(curve([sh, el, w], 6), np.linspace(0.14, 0.17, 6), 8), Ball((0.30, 0.30, 0.27), 3.0).geo(14, 10).xf(T(0.84 * s, 1.52, 0.16) @ R("z", 12 * s))), c1)
        kn = [ell((0.84 * s + x, 1.78 - abs(x) * 0.28, 0.24), (0.085, 0.085, 0.085), 8, 6) for x in (-0.17, 0.0, 0.17)] + [ell((0.84 * s + x, 1.77 - abs(x) * 0.28, 0.05), (0.075, 0.075, 0.075), 8, 6) for x in (-0.12, 0.12)]
        f.add("Claw", join(*kn), c2)


# ------------------------------------------------------------------------------- the Secret stars
@fish("Golden Kraken", view="front", cam=-26, tilt=8, lod=0.62)
def golden_kraken(f):
    c1, c2, c3 = (240, 184, 40), (255, 242, 176), (255, 255, 255)
    deep = (190, 116, 18)
    # a tall mantle swept back, the face low in front
    P = [(0, 0.10, 0.10), (0, 0.06, 0.42), (0, -0.02, 0.86), (0, -0.16, 1.30), (0, -0.40, 1.68), (0, -0.66, 1.92)]
    bd = Body(P, [(0, 0.52, 0.46, 0.50), (0.14, 0.60, 0.52, 0.56), (0.34, 0.66, 0.60, 0.60), (0.55, 0.66, 0.62, 0.60), (0.78, 0.44, 0.42, 0.42), (0.94, 0.18, 0.18, 0.18), (1, 0.05, 0.05, 0.05)])
    body(f, bd, [0, 1], c1, None, name="Head", rings=12, nb=13, nl=6)
    # swept fins on the mantle, edged with light
    g = fin([(V(0.40, -0.22, 1.10), V(0.86, -0.40, 0.98)), (V(0.36, -0.30, 1.26), V(1.06, -0.56, 1.24)), (V(0.28, -0.38, 1.42), V(1.02, -0.72, 1.56)), (V(0.20, -0.46, 1.58), V(0.74, -0.84, 1.84)), (V(0.10, -0.54, 1.72), V(0.36, -0.86, 1.98))], unit(V(0.1, 1, 0.35)), th=0.05, notch=0.86, split=0.7)
    f.add("Fin_mantle_R", g[0], deep), f.add("Fin_mantle_L", g[0].mirror(), deep)
    f.add("Fin_mantle_R", g[1], c2), f.add("Fin_mantle_L", g[1].mirror(), c2)
    # spots of ancient gold and a glowing rune on the brow
    r = random.Random(2)
    sp = []
    for i in range(18):
        t, d = 0.30 + 0.52 * (i / 18), (i * 137.5) % 360
        if 40 < d < 140:
            continue
        q = r.uniform(0.06, 0.11)
        sp.append(ell((0, 0, 0), (q, q, 0.022), 9, 5).xf(frame(bd.pt(t, d, 1.0), bd.nrm(t, d))))
    f.add("Head_spots", join(*sp), deep)
    n = bd.nrm(0.50, 90)
    p = bd.pt(0.50, 90, 1.0)
    f.add("Head_rune", join(star(p, 0.24, n, points=4, inner=0.32, thick=0.22), both(star(bd.pt(0.46, 60, 1.0), 0.10, bd.nrm(0.46, 60), points=4, inner=0.35))), c3, "n")
    eyes(f, V(0.36, 0.48, 0.60), (0.50, 1, 0.12), 0.275, iris=(255, 120, 20), glow=True, lid=0.40, tilt=20, slit=0.55, lid_rgb=c1, look=(0.05, -0.02))
    beak = tube(curve([(0.0, 0.50, 0.34), (0.0, 0.70, 0.30), (0.0, 0.74, 0.12)], 6), [0.10, 0.12, 0.11, 0.085, 0.05, 0.004], 8)
    f.add("Snout", beak, deep)
    # eight arms that roll up at the ends, cream undersides with suckers
    for i in range(8):
        a = TAU * (i + 0.5) / 8 + math.pi / 2
        o, tn = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        L = [1.0, 1.12, 1.06, 1.0, 1.0, 1.06, 1.12, 1.0][i]
        up = 1 if i % 2 == 0 else 0.55
        q = [o * 0.30 + V(0, 0, 0.10), o * 0.66 + V(0, 0, -0.12), o * (1.02 * L) + tn * 0.05 + V(0, 0, -0.46), o * (1.42 * L) + tn * 0.12 + V(0, 0, -0.56), o * (1.76 * L) + tn * 0.12 + V(0, 0, -0.30 * up), o * (1.80 * L) + tn * 0.10 + V(0, 0, 0.02 * up), o * (1.62 * L) + tn * 0.08 + V(0, 0, 0.10 * up), o * (1.53 * L) + tn * 0.07 + V(0, 0, -0.06 * up)]
        path = curve(q, 25)
        rr = np.interp(np.linspace(0, 1, 25), [0, 0.2, 0.55, 0.85, 1], [0.215, 0.185, 0.125, 0.07, 0.022])
        col = c1 if i % 2 == 0 else mix(c1, deep, 0.45)
        cut = (0, 8, 16, 24)
        for k in range(3):
            i0, i1 = cut[k], cut[k + 1]
            f.add(f"Arm{i + 1}_{k}", tube(path[max(i0 - 1, 0):i1 + 1], rr[max(i0 - 1, 0):i1 + 1] * np.append(np.where(np.arange(max(i0 - 1, 0), i1) < i0, 0.8, 1.0), 1.0), 8, cap=k == 2 or k == 0), col)
        d = np.gradient(path, axis=0)
        for j in range(8, 18, 2):
            t = unit(d[j])
            s = unit(np.cross(t, tn))
            s = s if s @ (V(0, 0, -1) + o * 0.4) > 0 else -s
            for sg in (1, -1):
                w = unit(s + tn * 0.55 * sg)
                f.add(f"Arm{i + 1}_1_sucker", dome((0, 0, 1), 1, 95, 8, 2).xf(S(rr[j] * 0.44, rr[j] * 0.44, rr[j] * 0.26)).xf(frame(path[j] + w * rr[j] * 0.95, w)), c2)


@fish("The Sleepwalker", view="front", cam=-24, tilt=6, lod=0.76)
def sleepwalker(f):
    c1, c2, c3 = (226, 214, 255), (128, 96, 255), (255, 224, 96)
    R0, H = 0.92, 0.86
    a = np.linspace(0.0, rad(100), 12)
    prof = np.stack([np.sin(a) * R0, np.cos(a) * H], 1)
    seg = 26

    def shell(k, scal=0.0):
        G = []
        for i, (r_, z) in enumerate(prof):
            w = 1 + scal * (i / 11) ** 4 * np.cos(np.arange(seg) / seg * TAU * 14)
            t = np.arange(seg) / seg * TAU
            G.append(np.stack([np.cos(t) * r_ * k * w, np.sin(t) * r_ * k * w, z * k + t * 0], 1))
        v = np.concatenate(G)
        fs = grid_faces(len(prof), seg, True)
        return Geo(v, smooth(v, fs, np.repeat(V(0, 0, 0.1)[None], len(v), 0)), fs)
    f.add("Head", shell(1.0, 0.04), c1)
    # the night sky under the bell, and a warm light inside
    under = shell(0.93)
    f.add("Head_inside", Geo(under.v, -under.n, under.f), c2)
    f.add("Head_light", ell((0, 0, 0.18), (0.42, 0.42, 0.36), 16, 9), c3, "n")
    rim = np.array([(math.cos(t) * R0 * 0.985, math.sin(t) * R0 * 0.985, -0.13 + 0.05 * math.cos(9 * t)) for t in np.linspace(0, TAU, 73)])
    f.add("Head_rim", tube(rim, 0.055, 6, cap=False), c2)
    f.add("Head_star", join(*[star((math.cos(t) * R0 * 1.0, math.sin(t) * R0 * 1.0, -0.30 + 0.05 * (i % 2)), 0.10, (math.cos(t), math.sin(t), 0)) for i, t in enumerate(np.linspace(0, TAU, 9, endpoint=False) + 0.35)]), c3, "n")
    # fast asleep: closed lids with lashes, blush, a tiny snore
    on = lambda x, z, k=1.0: V(x, math.sqrt(max(0, 1 - (x / R0) ** 2 - (z / H) ** 2)) * R0, z) * k
    for s in (1, -1):
        cx, cz = 0.34 * s, 0.30
        lid = np.array([on(cx + math.cos(t) * 0.20, cz - 0.05 + math.sin(t) * 0.115, 1.018) for t in np.linspace(math.pi * 1.04, TAU * 0.98, 11)])
        f.add("Eye", tube(lid, 0.034, 6), (52, 32, 110))
        for t in (math.pi * 1.10, math.pi * 1.27, math.pi * 1.73, math.pi * 1.90):
            p = on(cx + math.cos(t) * 0.20, cz - 0.05 + math.sin(t) * 0.115, 1.02)
            q = on(cx + math.cos(t) * 0.32, cz - 0.06 + math.sin(t) * 0.20, 1.05)
            f.add("Eye", tube(np.array([p, (p + q) / 2, q]), [0.024, 0.018, 0.005], 5), (52, 32, 110))
        f.add("Mouth_blush", ell((0, 0, 0), (0.10, 0.065, 0.02), 10, 5).xf(frame(on(0.55 * s, 0.10, 1.0), on(0.55 * s, 0.10))), (255, 156, 206))
    f.add("Mouth", ell((0, 0, 0), (0.068, 0.082, 0.03), 10, 6).xf(frame(on(0, 0.06, 1.0), on(0, 0.06))), (94, 40, 140))
    # a night cap that has slipped to one side
    M = T(-0.10, -0.06, 0.60) @ R("y", -13) @ R("x", 6)
    cap = curve([(0, 0, 0.02), (0, 0, 0.30), (-0.03, -0.02, 0.58), (-0.24, -0.06, 0.80), (-0.56, -0.06, 0.78), (-0.80, -0.02, 0.56), (-0.86, 0.02, 0.32)], 15)
    f.add("Crest", tube(cap, np.interp(np.linspace(0, 1, 15), [0, 0.15, 0.4, 0.7, 1], [0.60, 0.52, 0.34, 0.17, 0.05]), 16, cap=False).xf(M), c2)
    f.add("Crest_trim", tube(np.array([(math.cos(t) * 0.61, math.sin(t) * 0.61, 0.03) for t in np.linspace(0, TAU, 25)]), 0.115, 8, cap=False).xf(M), (255, 255, 255))
    f.add("Crest_moon", star((M @ V(-0.87, 0.03, 0.18, 1))[:3], 0.21, (0.1, 1, 0.1), thick=0.4), c3, "n")
    zs = []
    for x, z, k in ((0.92, 0.55, 0.09), (1.20, 0.86, 0.125), (1.12, 1.36, 0.18)):
        pts = [(1, 1), (-1, 1), (1, -1), (-1, -1)]
        zs.append(tube(np.array([(x + p[0] * k * 0.8, 0.18, z + p[1] * k) for p in pts[:2]]), 0.03, 5))
        zs.append(tube(np.array([(x + p[0] * k * 0.8, 0.18, z + p[1] * k) for p in pts[1:3]]), 0.03, 5))
        zs.append(tube(np.array([(x + p[0] * k * 0.8, 0.18, z + p[1] * k) for p in pts[2:]]), 0.03, 5))
    f.add("Head_star", join(*zs), c3, "n")
    # eight trailing arms: four wide frilly ones inside, four long ones with beads outside
    for i in range(8):
        t = TAU * (i + 0.5) / 8
        o, tn = V(math.cos(t), math.sin(t), 0), V(-math.sin(t), math.cos(t), 0)
        wide = i % 2 == 0
        r0, ln = (0.34, 1.15) if wide else (0.66, 1.42)
        path = np.array([o * (r0 + 0.10 * math.sin(u * 5 + i)) + tn * 0.10 * math.sin(u * 6 + i * 2) + V(0, 0, -0.02 - ln * u) for u in np.linspace(0, 1, 13)])
        for k in range(3):
            seg_ = path[k * 4:k * 4 + 5]
            if wide:
                rays = [(p - tn * 0.02, p + tn * (0.20 - 0.045 * k) * (1.0 + 0.25 * math.sin(j * 3.1)) + V(0, 0, -0.06)) for j, p in enumerate(seg_)]
                rays2 = [(p + tn * 0.02, p - tn * (0.20 - 0.045 * k) * (1.0 + 0.25 * math.cos(j * 3.1)) + V(0, 0, -0.06)) for j, p in enumerate(seg_)]
                f.add(f"Arm{i + 1}_{k}", join(fin(rays, o, th=0.035, notch=0.8, vs=2), fin(rays2, o, th=0.035, notch=0.8, vs=2)), mix((255, 236, 170), (255, 190, 226), k / 2))
            else:
                w = np.linspace(1, 0, 13)[k * 4:k * 4 + 5]
                f.add(f"Arm{i + 1}_{k}", tube(seg_, 0.022 + 0.055 * w, 7), mix(c2, (86, 60, 200), k / 2))
                if k == 2:
                    f.add(f"Arm{i + 1}_2", ell(seg_[-1], 0.075, 8, 6), mix(c2, (86, 60, 200), 1))


@fish("Big Bang Whale", cam=-50, tilt=14, lod=0.85)
def whale(f):
    c1, c2, c3 = (255, 214, 140), (255, 255, 255), (255, 96, 192)
    b = Body([(0, 1.62, 0.02), (0, 1.0, 0.06), (0, 0.3, 0.10), (0, -0.5, 0.08), (0, -1.15, 0.12), (0, -1.75, 0.30)],
             [(0, 0.56, 0.46, 0.46), (0.12, 0.66, 0.56, 0.56), (0.28, 0.80, 0.70, 0.68), (0.45, 0.78, 0.68, 0.66), (0.65, 0.50, 0.46, 0.42), (0.85, 0.20, 0.22, 0.20), (1, 0.09, 0.09, 0.09)], square=0.95, nose=0.10)
    cuts = [0, 0.44, 0.58, 0.71, 0.84, 1.0]
    dusk = lambda k: mix(c1, (238, 92, 190), [0, 0.18, 0.42, 0.7, 0.95][k])
    body(f, b, cuts, dusk, c2, limb="SpineV1", first="Head", rings=4, nb=14, nl=8, low=196, poke=0.0, rings0=11)
    # throat grooves
    f.add("Head_groove", join(*[tube(np.array([b.pt(t, d, 1.008) for t in np.linspace(0.06, 0.37, 9)]), 0.014, 5) for d in (222, 240, 258, 282, 300, 318)]), (244, 196, 222))
    # a wide smile and big friendly eyes
    sm = [b.pt(t, 180 + 24 - 26 * math.sin(max(0, (t - 0.10)) * 7.5), 1.01) for t in np.linspace(0.18, 0.012, 9)]
    sm = sm + [V(-p[0], p[1], p[2]) for p in sm[::-1]]
    f.add("Mouth", tube(np.array(sm), 0.026, 6), (190, 60, 140))
    eyes(f, b.pt(0.185, 12, 0.93), (0.96, 0.26, 0.06), 0.185, iris=c3, glow=True, lid=0.14, tilt=-8, lid_rgb=c1, look=(0.12, 0.02), pupil=32)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.10, 0.07, 0.02), 10, 5).xf(frame(b.pt(0.235, -8, 1.0), b.nrm(0.235, -8)))), (255, 150, 190))
    # the big bang itself: a burst of light rays and stars out of the blowhole
    o = b.pt(0.26, 90, 0.86)
    burst, burst2 = [], []
    for i in range(24):
        z = 1 - 0.92 * (i + 0.5) / 24
        t = i * 2.399963
        q = math.sqrt(1 - z * z)
        d = V(math.cos(t) * q, math.sin(t) * q - 0.12, z)
        ln = 0.52 + 0.50 * ((i * 5) % 7) / 6
        (burst if i % 2 else burst2).append(crystal(o + d * 0.10, o + d * ln, 0.055 + 0.03 * (i % 3 == 0), 5, 0.42))
    f.add("Crest", join(*burst), c3, "n")
    f.add("CrestLight", join(ell(o + V(0, 0, 0.08), 0.24, 12, 8), *burst2), (255, 244, 170), "n")
    f.add("Crest", join(*[star(o + V(x, y, z), k, (-0.6, 0.6, 0.4)) for x, y, z, k in ((0.52, 0.30, 0.98, 0.12), (-0.44, 0.44, 0.92, 0.14), (0.10, -0.62, 1.05, 0.11), (-0.62, -0.26, 0.84, 0.10), (0.0, 0.16, 1.24, 0.16))]), c3, "n")
    # a spiral galaxy on each flank, stars along the back
    for s in (1, -1):
        gx = []
        for arm in (0, 1):
            for j in range(9):
                th, q = arm * math.pi + j * 0.40, 0.016 + 0.0105 * j
                t, dg = 0.36 + math.cos(th) * q, 90 - s * (66 + math.sin(th) * q * 300)
                gx.append((t, dg, 0.052 * (1 - j / 12)))
        gx.append((0.36, 90 - s * 66, 0.075))
        for t, dg, k in gx:
            f.add(f"{b.names[b.seg(cuts, t)]}_star", ell((0, 0, 0), (k, k, 0.022), 7, 5).xf(frame(b.pt(t, dg, 1.005), b.nrm(t, dg))), (255, 244, 170), "n")
    r = random.Random(5)
    for k, t in enumerate((0.50, 0.55, 0.62, 0.68, 0.75, 0.80, 0.90)):
        d = 90 + (-1) ** k * r.uniform(18, 60)
        f.add(f"{b.names[b.seg(cuts, t)]}_star", star(b.pt(t, d, 1.02), 0.085 * (1.2 - t * 0.5), b.nrm(t, d)), (255, 244, 170), "n")
    # flippers and flukes with glowing edges
    g = fan(b.pt(0.36, -26, 0.9), unit(V(0.86, -0.42, -0.20)), unit(V(-0.30, -0.95, 0.0)), np.linspace(-14, 58, 6), [1.0, 1.06, 0.96, 0.80, 0.62, 0.48], width=0.42, bend=(0, 0, -0.16), notch=0.96, th=0.07, web=0.8, split=0.74)
    for sd, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tg}", g[0] if sd > 0 else g[0].mirror(), c1)
        f.add(f"Fin_pectoral_{tg}", g[1] if sd > 0 else g[1].mirror(), c3)
    e = b.c(0.97)
    g = fan(e, unit(V(0.72, -0.62, 0.16)), unit(V(-0.62, -0.72, 0.1)), np.linspace(-30, 44, 6), [0.98, 1.10, 0.92, 0.74, 0.58, 0.46], width=0.16, notch=0.95, th=0.06, web=0.8, split=0.72)
    f.add("SpineV1_3", both(g[0]), dusk(4))
    f.add("SpineV1_3_star", both(g[1]), (255, 244, 170), "n")
    ridge(f, b, cuts, hump((0.5, 0.0), (0.56, 0.30), (0.68, 0.24), (0.84, 0.10)), dusk(4), per=4, lean=0.7, notch=0.9, th=0.05, t0=0.51, t1=0.70)


@fish("Starmaker Ray", view="top", cam=-38, tilt=38, lod=1.0)
def starmaker(f):
    c1, c2, c3 = (78, 44, 168), (255, 224, 96), (255, 255, 255)
    under, deep = (196, 170, 255), (44, 18, 104)
    W, N = 1.75, 4
    lead = lambda u: 0.46 + 0.12 * math.sin(u * math.pi) - 0.86 * u ** 2.2
    trail = lambda u: -0.66 + 0.36 * math.sin(math.pi * u * 0.55) - 0.12 * u ** 3
    lift = lambda u: 0.16 * u ** 1.6
    x_ = lambda u: 0.20 + (W - 0.20) * u

    def wing_pt(u, c, side):
        """u = along the span, c = 0 front .. 1 back; side 1 = top, -1 = underneath"""
        y = lead(u) + (trail(u) - lead(u)) * c
        tip = max(0.0, 1 - u) ** 0.55
        th = 0.235 * tip * (math.sin(math.pi * min(1, c * 1.0) ** 0.72) ** 0.8) * (1 - 0.35 * u)
        return V(x_(u), y, lift(u) + side * th * (1 if side > 0 else 0.62))
    us = np.linspace(0, 1, 21)
    cs = np.linspace(0, 1, 10)
    for side, nm, col in ((1, "", c1), (-1, "_belly", under)):
        G = np.array([[wing_pt(u, c, side) for c in cs] for u in us])
        v = G.reshape(-1, 3)
        fs = grid_faces(21, 10, False)
        n = smooth(v, fs)
        n = n if n[:, 2].sum() * side > 0 else -n
        for k in range(N):
            sel = fs[(k * 5 * 18):((k + 1) * 5 * 18)]
            g = Geo(v, n, sel)
            cc = mix(col, deep if side > 0 else (150, 120, 240), k / 4)
            f.add(f"Wing1_{k}{nm}", g, cc), f.add(f"Wing2_{k}{nm}", g.mirror(), cc)
    # edges of light, constellations on the wings
    for k in range(N):
        u0, u1 = k / N, (k + 1) / N
        ed = [wing_pt(u, 1.0, 1) + V(0, -0.015, 0) for u in np.linspace(u0, u1 - (0.012 if k == N - 1 else 0), 5)]
        g = tube(np.array(ed), 0.030, 5)
        g2 = [star(wing_pt(u, c, 1) + V(0, 0, 0.012), q, (0, 0, 1), up=(0, 1, 0), thick=0.25) for u, c, q in STARS if u0 <= u < u1]
        ln = [tube(np.array([wing_pt(a[0] + (z[0] - a[0]) * w, a[1] + (z[1] - a[1]) * w, 1) + V(0, 0, 0.006) for w in np.linspace(0, 1, 4)]), 0.010, 4) for a, z in zip(STARS, STARS[1:]) if u0 <= (a[0] + z[0]) / 2 < u1]
        g = join(g, *g2, *ln)
        f.add(f"Wing1_{k}_star", g, c2, "n"), f.add(f"Wing2_{k}_star", g.mirror(), c2, "n")
    # body: a smooth hump with a face in front
    top, low = loft([(-0.86, 0.0, 0.03, 0.03, 0.05), (-0.62, 0.02, 0.14, 0.10, 0.16), (-0.20, 0.03, 0.28, 0.17, 0.32), (0.25, 0.03, 0.31, 0.19, 0.38), (0.54, 0.02, 0.24, 0.16, 0.36), (0.70, 0.0, 0.10, 0.08, 0.25), (0.74, 0.0, 0.03, 0.03, 0.14)], 15, 22, 1.0, low=(188, 352))
    f.add("Head", top, c1)
    f.add("Head_belly", low, under)
    # rolled fins on either side of the mouth
    f.add("Horns", both(tube(curve([(0.27, 0.56, 0.0), (0.33, 0.80, -0.01), (0.27, 1.02, -0.05), (0.15, 1.08, -0.06)], 8), [0.10, 0.105, 0.10, 0.09, 0.078, 0.06, 0.04, 0.01], 8, side=(1, 0, 0), flatten=1.0)), deep)
    eyes(f, (0.33, 0.44, 0.13), (0.86, 0.34, 0.50), 0.165, iris=c2, glow=True, lid=0.10, tilt=-4, lid_rgb=c1, look=(0.14, 0.02), pupil=32)
    f.add("Mouth", tube(np.array([(math.sin(t) * 0.19, 0.705 - 0.02 * math.sin(t) ** 2, 0.02 - 0.055 * math.cos(t)) for t in np.linspace(-1.25, 1.25, 9)]), 0.022, 5), (250, 130, 200))
    # it carries the next star on its back
    f.add("Head_star", star((0, 0.05, 0.40), 0.27, (0, 0.10, 1), up=(0, 1, 0), thick=0.45), c2, "n")
    f.add("Head_ring", annulus(0.33, 0.40, 0.022, 26).xf(T(0, 0.05, 0.42) @ R("x", -16) @ R("y", 12)), c3, "n")
    tl = curve([(0, -0.78, 0.0), (0, -1.15, 0.03), (0, -1.55, 0.10), (0, -1.95, 0.12)], 13)
    for k in range(3):
        f.add(f"Tail1_{k}", tube(tl[k * 4:k * 4 + 5], np.linspace(0.06, 0.022, 13)[k * 4:k * 4 + 5], 7), mix(c1, deep, k / 2))
    f.add("Tail1_2_star", star((0, -2.10, 0.125), 0.20, (0, 0, 1), up=(0, -1, 0), thick=0.35), c2, "n")


STARS = [(0.16, 0.62, 0.075), (0.24, 0.32, 0.105), (0.40, 0.52, 0.075), (0.55, 0.30, 0.095), (0.66, 0.62, 0.07), (0.82, 0.42, 0.075)]


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 0.86)
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
    return out


def stats(f):
    v = np.concatenate([g.v for g in f.parts.values()])
    return len(f.parts), sum(len(g.f) for g in f.parts.values()), v.min(0), v.max(0)


def material(bpy, hexs, mt, cache={}):
    key = hexs + mt
    if key not in cache:
        m = bpy.data.materials.new("C" + key)
        m.use_nodes = True
        p = m.node_tree.nodes["Principled BSDF"]
        lin = tuple((c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in hx(hexs)) + (1.0,)
        p.inputs["Base Color"].default_value = lin
        p.inputs["Roughness"].default_value = 0.42 if mt != "g" else 0.12
        if mt == "n":
            p.inputs["Emission Color"].default_value = lin
            p.inputs["Emission Strength"].default_value = 1.0
        if mt == "g":
            p.inputs["Alpha"].default_value = 0.62
        m.diffuse_color = lin
        if PREVIEW[0]:  # the game does not draw the back of a triangle, so neither do the previews
            nt = m.node_tree
            geo, mul = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY_ADD"
            mul.inputs[1].default_value, mul.inputs[2].default_value = -p.inputs["Alpha"].default_value, p.inputs["Alpha"].default_value
            nt.links.new(geo.outputs["Backfacing"], mul.inputs[0])
            nt.links.new(mul.outputs[0], p.inputs["Alpha"])
        cache[key] = m
    return cache[key]


def to_scene(bpy, f, x=0.0):
    objs = []
    for nm, g in f.parts.items():
        full = f"{f.name}--{nm}"
        me = bpy.data.meshes.new(full)
        me.from_pydata((g.v + V(x, 0, 0)).tolist(), [], g.f.tolist())
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices(g.n.tolist())
        hexs = nm.split("__c")[1][:6]
        me.materials.append(material(bpy, hexs, nm[-1] if nm[-3:] in ("__n", "__g") else ""))
        o = bpy.data.objects.new(full, me)
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    return objs


def studio(bpy, res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 3
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.86, 1.0, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.72
    sc.world = w
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    for nm, e, rot, col in (("Key", 2.5, (38, 0, 0), (1, 0.97, 0.9)), ("Rim", 1.1, (-55, 0, 0), (0.8, 0.9, 1))):
        l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN"))
        l.data.energy, l.data.angle, l.data.color = e, 0.5, col
        sc.collection.objects.link(l)
    return cam


def aim(bpy, cam, pts, az, tilt, aspect, pad=1.06):
    from mathutils import Euler, Vector
    a, t = rad(az), rad(tilt)
    d = Vector((math.sin(a) * math.cos(t), math.cos(a) * math.cos(t), math.sin(t)))
    q = (-d).to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    r, u = np.array(q @ Vector((1, 0, 0))), np.array(q @ Vector((0, 1, 0)))
    x, y = pts @ r, pts @ u
    c = r * (x.min() + x.max()) / 2 + u * (y.min() + y.max()) / 2
    cam.location = Vector(c) + d * 60
    cam.data.ortho_scale = max(x.max() - x.min(), (y.max() - y.min()) * aspect) * pad
    key, rim = bpy.data.objects["Key"], bpy.data.objects["Rim"]
    key.rotation_euler = (Vector((math.sin(a + 0.5), math.cos(a + 0.5), 1.15))).to_track_quat("Z", "Y").to_euler()
    rim.rotation_euler = (Vector((math.sin(a - 2.0), math.cos(a - 2.0), 0.5))).to_track_quat("Z", "Y").to_euler()


def arg(k, d=None):
    for a in sys.argv:
        if a.startswith(k + "="):
            return a.split("=", 1)[1]
    return d


def picked():
    names = list(ALL)
    if arg("only"):
        want = arg("only").split(",")
        names = [n for n in names if n in want or n.replace(" ", "") in want]
    if arg("part"):
        i, n = map(int, arg("part").split("/"))
        names = names[(i - 1) * len(names) // n: i * len(names) // n]
    return names


def shoot(bpy, cam, name, suffix, pts, az, tilt):
    aim(bpy, cam, pts, az, tilt, 4 / 3)
    bpy.context.scene.render.filepath = os.path.join(TILES, f"{name.replace(' ', '')}{suffix}.png")
    bpy.ops.render.render(write_still=True)


def tiles():
    import bpy
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = studio(bpy, (320, 240) if quick else (480, 360), 10 if quick else 24)
    views = (arg("views") or "a").split("+")
    for f in build(picked()):
        t0 = time.time()
        objs = to_scene(bpy, f)
        n, tr, lo, hi = stats(f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in views:
            az, ti = {"a": (f.cam, f.tilt), "s": (-90, 4), "f": (-12, 8), "t": (-60, 55), "b": (-140, 25)}[v]
            shoot(bpy, cam, f.name, "" if v == "a" else "_" + v, pts, az, ti)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s")


# where the model that each fish replaces lives
OLD = {"FishBatch2": ["Leviathan", "Koi Dragon"], "FishBatch3_1": ["Boxfish", "Leafy Seahorse", "Moray Eel"],
       "FishBatch3_2": ["Coral Golem", "Crystal Crab", "Hydra Serpent", "Jade Leviathan", "Lava Eel", "Nessie", "Oarfish", "Rainbow Leviathan", "Spider Crab King", "Spotted Boxfish", "Tidal Phoenix Fish", "Wolf Eel"],
       "FishBatch3_3": ["Aurora Seahorse", "Big Bang Whale", "Black Hole Eel", "Celestial Dragon", "Golden Kraken", "Ringed Planet Puffer", "Solar Leviathan", "Starlight Seahorse", "Starmaker Ray"],
       "FishBatch3_4": ["Dream Eater Leviathan", "Endless Serpent", "Fever Dream Dragon", "Mismatched Seahorse", "Prism Puffer", "The Sleepwalker"]}


def oldtiles():
    """the fish these replace, in the same light and from the same side"""
    import bpy
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = studio(bpy, (320, 240) if quick else (480, 360), 10 if quick else 24)
    for nm in picked():
        file = next(k for k, v in OLD.items() if nm in v)
        with bpy.data.libraries.load(os.path.join(HERE, file + ".blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(nm + "--")]
        objs = [o for o in dst.objects if o and o.type == "MESH"]
        pts, ey = [], []
        for o in objs:
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        for o in objs:
            tok = o.name.split("--")[1]
            o.data.materials.clear()
            o.data.materials.append(material(bpy, tok.split("__c")[1][:6].upper(), "n" if "__n" in tok else "g" if "__g" in tok else ""))
            v = np.array([o.matrix_world @ x.co for x in o.data.vertices])
            pts.append(v)
            if tok.startswith("Eye"):
                ey.append(v.mean(0))
        pts = np.concatenate(pts)
        kw = ALL[nm][1]
        back = ey and np.mean(ey, 0)[1] < (pts.min(0)[1] + pts.max(0)[1]) / 2 - 0.05
        shoot(bpy, cam, nm, "_old", pts, kw.get("cam", -52) + (180 if back else 0), kw.get("tilt", 17))
        for o in objs:
            bpy.data.objects.remove(o)
        print(nm, "old:", len(objs), "parts")


def rbx(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(float(p[0]), 4), round(float(p[2]), 4), round(float(-p[1]), 4)]


def export():
    import bpy
    fish = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(fish):
        n, tr, lo, hi = stats(f)
        assert n <= 45 and tr < 6000, (f.name, n, tr)
        to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            tok = nm[-1] if nm[-3:] in ("__n", "__g") else ""
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok,
                         "material": {"n": "Neon", "g": "Glass", "": "SmoothPlastic"}[tok], "transparency": 0.25 if tok == "g" else 0,
                         "at": rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        man[f.name] = {"view": f.view, "baseSize": 6, "bbox": {"min": rbx((lo[0], hi[1], lo[2])), "max": rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n, "parts": parts}
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, "FishBatch4.glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "FishBatch4.blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, "FishBatch4_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, "FishBatch4_import.luau"))
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "parts,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """The import script carries a short form of the manifest: part sizes (hundredths, two base-36 digits
    per axis) in the order of the sorted part names, plus a checksum of those names."""
    dig = "0123456789abcdefghijklmnopqrstuvwxyz"
    rows = []
    for nm, d in man.items():
        names = sorted(d["parts"])
        code = ""
        for p in names:
            for x in d["parts"][p]["size"]:
                q = max(1, min(1295, round(x * 100)))
                code += dig[q // 36] + dig[q % 36]
        total = 0
        for c in "|".join(names):
            total = (total * 31 + ord(c)) % 1000003
        lo, hi = np.array(d["bbox"]["min"]), np.array(d["bbox"]["max"])
        at = np.array([d["parts"][p]["at"] for p in names])
        eye = np.array([d["parts"][p]["at"] for p in names if p.startswith("Eye")])
        c = (lo + hi) / 2
        nums = ",".join("%.2f" % x for x in (*(hi - lo), *(at.mean(0) - c), *(eye.mean(0) - c)))
        rows.append(f'\t["{nm}"] = {{ "{d["view"]}", {len(names)}, {total}, {{ {nums} }}, "{code}" }},')
    with open(path, "w", encoding="utf8", newline="\n") as h:
        h.write(IMPORT_LUAU.replace("__ROWS__", "\n".join(rows)))


IMPORT_LUAU = r"""-- Written by assets/blender/fish_batch4.py (export). Puts the 32 rebuilt fish into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
__ROWS__
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch4Import")
assert(src, "ServerStorage.FishBatch4Import is missing")
local folder = RS:FindFirstChild("FishModels")
assert(folder, "ReplicatedStorage.FishModels is missing")

-- how much room a box takes along the axes of `cf`'s parent space
local function reach(cf: CFrame, size: Vector3): Vector3
	local x, y, z = cf.RightVector * size.X, cf.UpVector * size.Y, cf.LookVector * size.Z
	return Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
end

local function boxOf(items: { { cf: CFrame, size: Vector3 } }): (Vector3, Vector3)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, it in items do
		local h = reach(it.cf, it.size) / 2
		lo, hi = lo:Min(it.cf.Position - h), hi:Max(it.cf.Position + h)
	end
	return lo, hi
end

-- parts by fish; the importer sometimes adds a number to a repeated name, so only the known form counts
local found: { [string]: { [string]: MeshPart } } = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local fish, piece = d.Name:match("^(.-)%-%-(.+)$")
		if fish then
			found[fish] = found[fish] or {}
			found[fish][piece] = d
		end
	end
end

local out, built, skipped = {}, 0, {}
local names = {}
for name in FISH do
	table.insert(names, name)
end
table.sort(names)
for _, name in names do
	local want = FISH[name]
	local view, count, sum, box, code = want[1], want[2], want[3], want[4], want[5]
	local parts = found[name]
	if not parts then
		table.insert(skipped, name)
		continue
	end
	local bad = {}
	local order = {}
	for piece in parts do
		table.insert(order, piece)
	end
	table.sort(order)
	local total, all = 0, table.concat(order, "|")
	for i = 1, #all do
		total = (total * 31 + all:byte(i)) % 1000003
	end
	if #order ~= count or total ~= sum then
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch4_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
		continue
	end

	-- Work out how the importer placed this fish: its size, and whether it was turned half round.
	local items = {}
	local mid, eye, eyes = Vector3.zero, Vector3.zero, 0
	for i, piece in order do
		local p = parts[piece]
		items[i] = { cf = p.CFrame, size = p.Size }
		mid += p.Position / count
		if piece:match("^Eye") then
			eye += p.Position
			eyes += 1
		end
	end
	local lo, hi = boxOf(items)
	local centre, size = (lo + hi) / 2, hi - lo
	local wantBox = Vector3.new(box[1], box[2], box[3])
	local scale = size.Magnitude / wantBox.Magnitude
	mid = (mid - centre) / scale
	eye = (eye / math.max(eyes, 1) - centre) / scale
	local wantMid, wantEye = Vector3.new(box[4], box[5], box[6]), Vector3.new(box[7], box[8], box[9])
	local place, best = CFrame.new(centre), math.huge
	for _, turn in { 0, math.pi } do
		local r = CFrame.Angles(0, turn, 0)
		local miss = (r * wantMid - mid).Magnitude + (r * wantEye - eye).Magnitude
		if miss < best then
			best, place = miss, CFrame.new(centre) * r
		end
	end
	if best > 0.12 then
		table.insert(bad, ("the parts are not where they should be (off by %.2f)"):format(best))
	end

	local model = Instance.new("Model")
	model.Name = name
	local inverse = place:Inverse()
	local worst = 0
	local built_items = {}
	for i, piece in order do
		local p = parts[piece]
		local np = p:Clone()
		np:ClearAllChildren()
		np.Name = piece
		local rel = inverse * p.CFrame
		np.CFrame = rel.Rotation + rel.Position / scale
		np.Size = p.Size / scale
		local got = reach(np.CFrame, np.Size)
		local axes = { got.X, got.Y, got.Z }
		for a = 1, 3 do
			local at = (i - 1) * 6 + (a - 1) * 2 + 1
			local need = (tonumber(code:sub(at, at + 1), 36) :: number) / 100
			local off = math.abs(axes[a] - need)
			if need >= 0.5 then
				worst = math.max(worst, off / need) -- (the list is rounded to 1/100, too coarse for tiny parts)
			end
			if off > math.max(need * 0.02, 0.012) and not (need < 0.06 and axes[a] < 0.07) then
				table.insert(bad, ("%s is %.2f along %s, should be %.2f"):format(piece, axes[a], ("XYZ"):sub(a, a), need))
			end
		end
		np.Color = Color3.fromHex(piece:match("__c(%x%x%x%x%x%x)") :: string)
		np.Material = if piece:find("__n", 1, true) then Enum.Material.Neon elseif piece:find("__g", 1, true) then Enum.Material.Glass else Enum.Material.SmoothPlastic
		np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0
		np.TextureID = ""
		np.Anchored = true
		np.CanCollide, np.CanQuery, np.CanTouch, np.Massless, np.CastShadow = false, false, false, true, false
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		np.Parent = model
		table.insert(built_items, { cf = np.CFrame, size = np.Size })
	end
	-- the nose has to point toward -Z
	local a, b = boxOf(built_items)
	local z, n = 0, 0
	for _, p in model:GetChildren() do
		if p.Name:match("^Eye") then
			z += (p :: BasePart).Position.Z - (a.Z + b.Z) / 2
			n += 1
		end
	end
	z /= math.max(n, 1)
	if n == 0 or z > 0 then
		table.insert(bad, ("it looks the wrong way (eyes at z %.2f)"):format(z))
	end
	if #bad > 0 then
		model:Destroy()
		table.insert(out, ("%s: SKIPPED, %d problems: %s"):format(name, #bad, table.concat(bad, "; ", 1, math.min(#bad, 4))))
		continue
	end

	local was = folder:FindFirstChild(name)
	local note = ""
	model.WorldPivot = CFrame.new()
	if was then
		for k, v in was:GetAttributes() do
			model:SetAttribute(k, v)
		end
		local had = was:GetAttribute("View")
		if had and had ~= view then
			note = (", View was %s, the model was made for %s"):format(tostring(had), view)
		end
		view = if KEEP_OLD_VIEW and had then had else view
	else
		note = ", there was no old template"
	end
	model:SetAttribute("View", view)
	model:SetAttribute("BaseSize", 6)
	if was then
		local old = SS:FindFirstChild("FishModelsOld") or Instance.new("Folder")
		old.Name = "FishModelsOld"
		old.Parent = SS
		local n2 = 2
		if old:FindFirstChild(name) then -- a second run: the original is already kept under its own name
			while old:FindFirstChild(name .. " " .. n2) do
				n2 += 1
			end
			was.Name = name .. " " .. n2
		end
		was.Parent = old
	end
	model.Parent = folder
	built += 1
	table.insert(out, ("%s: ok, %d parts, sizes within %.1f%%, View %s%s%s"):format(name, count, worst * 100, view, if math.abs(scale - 1) > 0.01 then (", import was scaled %.3f"):format(scale) else "", note))
end
if #skipped > 0 then
	table.insert(out, "Not in this upload: " .. table.concat(skipped, ", "))
end
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 4")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
"""


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    out = os.path.join(ROOT, "previews", "mobs")
    os.makedirs(out, exist_ok=True)
    try:
        big, small = ImageFont.truetype("arialbd.ttf", 21), ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        big = small = ImageFont.load_default()

    def board(w, h):
        t = np.linspace(0, 1, h)[:, None, None]
        im = np.array([[[126, 205, 236]]]) * (1 - t) + np.array([[[44, 118, 176]]]) * t
        return Image.fromarray(np.repeat(im, w, 1).astype("uint8")).convert("RGBA")

    def put(im, name, suffix, x, y, w, h):
        a = Image.open(os.path.join(TILES, name.replace(" ", "") + suffix + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS)
        im.alpha_composite(a, (x, y))
    names = list(ALL)
    w, h, top = 360, 270, 34
    im = board(8 * w, 4 * (h + top))
    d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x, y = i % 8 * w, i // 8 * (h + top)
        put(im, n, "", x, y + top, w, h)
        d.text((x + w / 2, y + 18), n, font=big, fill="white", anchor="mm", stroke_width=2, stroke_fill=(14, 50, 84))
    im.convert("RGB").save(os.path.join(out, "FishBatch4_sheet.png"), optimize=True)
    w, h, top = 300, 225, 32
    im = board(4 * (2 * w + 16), 8 * (h + top))
    d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x, y = i % 4 * (2 * w + 16), i // 4 * (h + top)
        d.rectangle((x + 4, y + 4, x + 2 * w + 10, y + h + top - 3), outline=(255, 255, 255, 90))
        put(im, n, "_old", x + 4, y + top - 4, w, h)
        put(im, n, "", x + w + 8, y + top - 4, w, h)
        for tx, s, f, col in ((x + w + 7, n, big, "white"), (x + 44, "BEFORE", small, (255, 214, 190)), (x + 2 * w - 28, "AFTER", small, (206, 255, 190))):
            d.text((tx, y + 20), s, font=f, fill=col, anchor="mm", stroke_width=2, stroke_fill=(14, 50, 84))
    im.convert("RGB").save(os.path.join(out, "FishBatch4_before_after.png"), optimize=True)
    print("sheets written to", out)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "oldtiles", "sheet")), None)
    if mode:
        globals()[mode]()
