"""Fish batch 8a: the 16 small ocean fish every player hatches first, rebuilt as REAL species in the smooth style
(Clownfish, Goldfish, Sardine, Guppy, Blue Tang, Neon Tetra, Bubble Goby, Pebble Blenny, Sunny Minnow, Cherry Barb,
Zebra Danio, Mudskipper, Silver Smelt, Lemon Tetra, Kelp Perch, Coral Chromis).
Names follow fish_batch4.py: "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine1_<n> behind the Head.
How these are made (all Common: at most 16 parts and 2500 triangles):
  * Skin: a body from its real outline (back line, belly line, width), sampled as one smooth surface. Its normals are
    those of the whole body, so the joints don't show; every piece reaches a little way into the one in front.
  * Markings are CUT out of the skin (and the fins) along smooth curves, never stuck on. One colour in one segment
    is always one part, whatever it is made of.
  * web(): fins as thin curved sheets whose rays show by their shading.

    python assets/blender/run_slot.py fish_batch8a.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch8a.py [export] tiles [only=Clownfish,BlueTang] [quick] [views=a+s+f+t+b+h] [pose=1]
    python assets/blender/fish_batch8a.py sheet                                   puts the tiles together (needs Pillow)
"""
import json
import math
import os
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import INK, LOD, PREVIEW, SPACING, TAU, V, WHITE, Fish, Geo, R, S, T, arg, curve, dome, ell, frame, grid_faces, join, mix, rad, shade, stats, tube, unit  # noqa: E402
from fish_batch5c import clean, token  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8A_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8a"), "tiles")
NAME = "FishBatch8a"
MAXPARTS, MAXTRIS = 16, 2500
RARITY = {}
ALL = {}


def fish(name, rarity="Common", **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- surfaces that remember where they are
class Mesh(Geo):
    """a Geo whose points also carry two numbers: (s, height round the body) on a skin, (across, out) on a fin"""

    def __init__(self, v, n, f, uv):
        super().__init__(v, n, f)
        self.uv = np.asarray(uv, float).reshape(-1, 2)

    def mirror(self):
        return Mesh(self.v * V(-1, 1, 1), self.n * V(-1, 1, 1), self.f, self.uv)


def cut(g, h):
    """slices a Mesh where the value h (one per point) is zero: (above, below), with a clean edge"""
    h = np.where(np.abs(h) < 1e-7, 1e-7, h)
    up = h[g.f] > 0
    k = up.sum(1)
    mixed = np.nonzero((k > 0) & (k < 3))[0]
    v, n, uv = [g.v], [g.n], [g.uv]
    base, made, out = len(g.v), {}, ([], [])
    new = []

    def point(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in made:
            a, b = key
            t = h[a] / (h[a] - h[b])
            made[key] = base + len(new)
            new.append((g.v[a] + (g.v[b] - g.v[a]) * t, unit(g.n[a] + (g.n[b] - g.n[a]) * t), g.uv[a] + (g.uv[b] - g.uv[a]) * t))
        return made[key]
    for i in mixed:
        for want in (0, 1):
            poly = []
            for a, b in zip(g.f[i], np.roll(g.f[i], -1)):
                if (h[a] > 0) != bool(want):
                    poly.append(a)
                if (h[a] > 0) != (h[b] > 0):
                    poly.append(point(a, b))
            out[want].extend((poly[0], poly[x], poly[x + 1]) for x in range(1, len(poly) - 1))
    if new:
        v.append(np.array([p[0] for p in new])), n.append(np.array([p[1] for p in new])), uv.append(np.array([p[2] for p in new]))
    v, n, uv = np.concatenate(v), np.concatenate(n), np.concatenate(uv)
    return tuple(Mesh(v, n, np.concatenate([g.f[k == w], np.array(o, int).reshape(-1, 3)]), uv) for w, o in ((3, out[0]), (0, out[1])))


def pchip(pts, x):
    """a smooth curve through the points that never overshoots them"""
    p = np.array(pts, float)
    X, Y = p[:, 0], p[:, 1]
    if len(X) == 1:
        return np.full(np.shape(x), Y[0])
    h, d = np.diff(X), np.diff(Y) / np.diff(X)
    m = np.zeros(len(X))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(X) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    x = np.clip(x, X[0], X[-1])
    i = np.clip(np.searchsorted(X, x) - 1, 0, len(h) - 1)
    t = (x - X[i]) / h[i]
    return (2 * t ** 3 - 3 * t ** 2 + 1) * Y[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i] + (3 * t ** 2 - 2 * t ** 3) * Y[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1]


def thin(g, lab, target=0, tol=1e-9, keyed=False):
    """Fewer triangles for the same look: takes away points whose loss changes the shape least, until `target`
    triangles are left or a step would move the surface more than `tol`. lab = a number per face; the lines between
    different numbers (the edges of markings, the joints) keep their course. keyed = points with different normals stay apart."""
    k = np.round(g.v, 5) if not keyed else np.round(np.hstack([g.v, g.n * 0.5]), 4)
    _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    X, NN, UV = g.v[first], g.n[first], g.uv[first]
    F = inv.reshape(-1)[g.f]
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F, lab = F[ok], np.asarray(lab)[ok]
    c = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
    wrong = (c * NN[F].sum(1)).sum(1) < 0
    F[wrong] = F[wrong][:, ::-1]
    c[wrong] *= -1
    ar = np.linalg.norm(c, axis=1)
    fn = c / np.maximum(ar, 1e-12)[:, None]
    Q = np.zeros((len(X), 4, 4))
    pl = np.column_stack([fn, -(fn * X[F[:, 0]]).sum(1)])
    qf = pl[:, :, None] * pl[:, None, :] * ar[:, None, None]
    for j in range(3):
        np.add.at(Q, F[:, j], qf)
    F = F.tolist()
    at = [set() for _ in X]
    edges = {}
    for i, t in enumerate(F):
        for j in range(3):
            at[t[j]].add(i)
            a, b = t[j], t[(j + 1) % 3]
            edges.setdefault((min(a, b), max(a, b)), []).append(i)
    line = [set() for _ in X]  # neighbours along the lines that must stay
    for (a, b), fs in edges.items():
        if len(fs) != 2 or lab[fs[0]] != lab[fs[1]]:
            line[a].add(b), line[b].add(a)
            d = X[b] - X[a]
            for i in fs:
                n = np.cross(d, fn[i])
                ln = np.linalg.norm(n)
                if ln > 1e-12:
                    n = n / ln
                    p = np.append(n, -n @ X[a])
                    q = np.outer(p, p) * (d @ d) * 20
                    Q[a] += q
                    Q[b] += q
    alive = [True] * len(F)
    left, ver = len(F), [0] * len(X)
    import heapq
    heap = []

    def near(a):
        return {x for i in at[a] for x in F[i]} - {a}

    def push(a):
        if len(line[a]) not in (0, 2):
            return
        for b in (line[a] if line[a] else near(a)):
            h = np.append(X[b], 1)
            e = h @ (Q[a] + Q[b]) @ h
            d = X[b] - X[a]
            heapq.heappush(heap, (e + 2e-6 * (d @ d) + 3e-5 * (1 - NN[a] @ NN[b]), a, b, ver[a], ver[b]))
    for a in range(len(X)):
        push(a)
    while heap and left > target:
        e, a, b, va, vb = heapq.heappop(heap)
        if ver[a] != va or ver[b] != vb or not at[a]:
            continue
        if e > tol:
            break
        if len(near(a) & near(b)) != len([i for i in at[a] if b in F[i]]):
            continue
        bad = False
        for i in at[a]:
            t = F[i]
            if b in t:
                continue
            p = [X[b] if x == a else X[x] for x in t]
            m = np.cross(p[1] - p[0], p[2] - p[0])
            ln = np.linalg.norm(m)
            long = max((p[1] - p[0]) @ (p[1] - p[0]), (p[2] - p[0]) @ (p[2] - p[0]), (p[2] - p[1]) @ (p[2] - p[1]))
            o = [X[x] for x in t]
            m0 = np.cross(o[1] - o[0], o[2] - o[0])
            l0 = np.linalg.norm(m0)
            if ln < 0.04 * long and ln < 0.9 * l0 or ln < 1e-9 or (l0 > 1e-9 and m @ m0 < 0.55 * ln * l0) or min(m @ (NN[b] if x == a else NN[x]) for x in t) < 0.25 * ln:
                bad = True
                break
        if bad:
            continue
        ring = near(a)
        for i in list(at[a]):
            t = F[i]
            if b in t:
                alive[i] = False
                left -= 1
                for x in t:
                    at[x].discard(i)
            else:
                F[i] = [b if x == a else x for x in t]
                at[b].add(i)
        at[a] = set()
        if line[a]:
            o = [x for x in line[a] if x != b]
            line[b].discard(a)
            for x in o:
                line[x].discard(a)
                line[x].add(b), line[b].add(x)
            line[a] = set()
        Q[b] += Q[a]
        ver[a] += 1
        for x in ring:
            ver[x] += 1
        for x in ring:
            if at[x]:
                push(x)
    keep = np.nonzero(alive)[0]
    return Mesh(X, NN, np.array(F)[keep], UV), lab[keep]


def settle(f, group, **kw):
    """thins a group of coloured pieces that belong to one surface, then hands them to the fish"""
    group = [x for x in group if len(x[3].f)]
    g = join_(*[x[3] for x in group])
    lab = np.concatenate([np.full(len(x[3].f), i) for i, x in enumerate(group)])
    keys = {}
    ids = [keys.setdefault(x[:3], len(keys)) for x in group]
    g, lab = thin(g, np.array(ids)[lab], **kw)
    for (nm, col, mt), i in keys.items():
        if (lab == i).any():
            f.add(nm, Mesh(g.v, g.n, g.f[lab == i], g.uv), col, mt)


class Skin:
    """A fish body, s = 0 at the nose .. 1 where the tail fin starts. top / bot = height of the back and the belly line,
    wid = half width, mid = height of the widest line, all as [(s, value)]. nose = (length, power) of the rounding in
    front, bow = sideways curve of the body behind the head, square < 1 = fuller corners. cuts = the joints."""

    def __init__(self, L, top, bot, wid, mid=None, nose=(0.12, 0.5), cuts=(0.42, 0.72), bow=None, square=1.0):
        self.L, self.nose, self.cuts, self.square = L, nose, list(cuts), square
        self.y0 = L * 0.5
        g = self.g = np.linspace(0, 1, 1001)
        k = np.ones(41) / 41
        soft = lambda a: np.convolve(np.pad(a, 20, mode="reflect", reflect_type="odd"), k, "valid")
        t, b, w = (soft(pchip(q, g)) for q in (top, bot, wid))
        m = soft(pchip(mid, g)) if mid else (t + b) / 2
        self.pr = [m, t - m, m - b, w, pchip(bow, g) if bow else g * 0]
        self.names = ["Head"] + [f"Spine1_{i}" for i in range(len(self.cuts))]

    def prof(self, s):
        m, u, d, w, x = (np.interp(s, self.g, q) for q in self.pr)
        k = np.maximum(1 - np.maximum(1 - s / self.nose[0], 0) ** 2, 1e-6) ** self.nose[1]
        return m, u * k, d * k, w * k, x

    def P(self, s, a, shrink=1.0):
        s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float))
        m, u, d, w, x = self.prof(s)
        c, n = np.cos(np.radians(a)), np.sin(np.radians(a))
        c, n = np.sign(c) * np.abs(c) ** self.square, np.sign(n) * np.abs(n) ** self.square
        return np.stack([x + w * c * shrink, self.y0 - s * self.L, m + np.where(n > 0, u, d) * n * shrink], -1)

    def N(self, s, a):
        s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float))
        s = np.clip(s, 0.0012, 0.9988)
        n = np.cross(self.P(s, a + 1.0) - self.P(s, a - 1.0), self.P(s + 0.001, a) - self.P(s - 0.001, a))
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
        m, _, _, _, x = self.prof(s)
        o = self.P(s, a) - np.stack([x, self.y0 - s * self.L, m], -1)
        return n * np.where((n * o).sum(-1) < 0, -1.0, 1.0)[..., None]

    def s_of(self, y):
        return (self.y0 - y) / self.L

    def deg(self, s, z):
        """the angle on the right side at which the skin is at height z"""
        m, u, d, _, _ = self.prof(np.asarray(s, float))
        v = np.clip((z - m) / np.where(z > m, u, d), -1, 1)
        return np.degrees(np.arcsin(np.sign(v) * np.abs(v) ** (1 / self.square)))

    def seg(self, s):
        return int(np.searchsorted(self.cuts, s))

    def grid(self, ss, m, shrink=1.0):
        a = np.linspace(0, 360, m, endpoint=False) - 90
        sg, ag = np.meshgrid(ss, a, indexing="ij")
        sh = np.broadcast_to(np.asarray(shrink, float).reshape(-1, 1), sg.shape)
        m_, u, d, w, x = self.prof(sg)
        c, n = np.cos(np.radians(ag)), np.sin(np.radians(ag))
        p = self.P(sg, ag)
        mid = np.stack([x, self.y0 - sg * self.L, m_], -1)
        p = mid + (p - mid) * sh[..., None]
        e = np.degrees(np.arcsin(np.clip(n, -1, 1)))
        return Mesh(p.reshape(-1, 3), self.N(sg, ag).reshape(-1, 3), grid_faces(len(ss), m, True), np.stack([sg, e], -1).reshape(-1, 2))


FIN_TOL = 6e-8


def lay(f, b, g, base, layers=(), seg=None, name=None, mat="", into=None):
    """Colours a surface and hands it to the segments it lies on. layers = [(colour, test, test ...)]: the first layer whose
    tests are all positive wins. A test gets q with s, e (skin: degrees above the widest line), u, v (fin), x (away from
    the middle), y, z. seg = put everything on that segment; name = one part of that name instead."""
    pieces, group = [], [] if into is None else into
    if name:
        pieces = [(name, g)]
    elif seg is not None:
        pieces = [(b.names[seg], g)]
    else:
        rest = g
        for i, c in enumerate(b.cuts):
            front, rest = cut(rest, rest.v[:, 1] - (b.y0 - c * b.L))
            pieces.append((b.names[i], front))
        pieces.append((b.names[-1], rest))
    for nm, rest in pieces:
        for col, *tests in layers:
            left = []
            mt = mat
            if isinstance(col, tuple) and len(col) == 2:
                col, mt = col
            for t in tests:
                if not len(rest.f):
                    break
                s = b.s_of(rest.v[:, 1])
                q = SimpleNamespace(s=s, e=rest.uv[:, 1], u=rest.uv[:, 0], v=rest.uv[:, 1], x=np.abs(rest.v[:, 0] - np.interp(s, b.g, b.pr[4])), y=rest.v[:, 1], z=rest.v[:, 2], sx=rest.v[:, 0])
                rest, off = cut(rest, np.broadcast_to(t(q), s.shape))
                left.append(off)
            if len(rest.f):
                group.append((nm, col, mt, rest))
            left = [o for o in left if len(o.f)]
            if not left:
                rest = None
                break
            rest = left[0]
            for o in left[1:]:
                k = len(rest.v)
                rest = Mesh(np.concatenate([rest.v, o.v]), np.concatenate([rest.n, o.n]), np.concatenate([rest.f, o.f + k]), np.concatenate([rest.uv, o.uv]))
        if rest is not None and len(rest.f):
            group.append((nm, base, mat, rest))
    if into is None:
        settle(f, group, tol=FIN_TOL, keyed=True)


def skin(f, b, base, layers=(), m=20, rings=22, front=6):
    """the whole body: rings packed at the nose, exact rings at the joints, collars that hide the bend"""
    n = b.nose[0]
    ss = list(n * (1 - np.cos(np.linspace(0, math.pi / 2, front + 1))))
    ss += list(np.linspace(n, 1, rings - front + 1)[1:])
    step = (1 - n) / (rings - front)
    ss = [s for s in ss if all(abs(s - c) > step * 0.42 for c in b.cuts)] + b.cuts
    ss = np.array(sorted(ss))
    whole, inner = [], []
    lay_ = lambda g, seg, to: lay(f, b, g, base, layers, seg=seg, into=to)
    edges = [0.0] + b.cuts + [1.0]
    for k in range(len(edges) - 1):
        q = ss[(ss >= edges[k] - 1e-9) & (ss <= edges[k + 1] + 1e-9)]
        lay_(b.grid(q, m), k, whole)
        if k:  # reaches into the piece in front
            w = float(b.prof(edges[k])[3])
            d = max(0.75 * w, 0.05) / b.L
            lay_(b.grid(np.array([edges[k] - d, edges[k]]), m, np.array([0.90, 0.985])), k, inner)
    # a flat lid where the tail fin starts
    r = b.P(np.full(m, 1.0), np.linspace(0, 360, m, endpoint=False) - 90)
    c = r.mean(0)
    v = np.vstack([r, c - V(0, 0.01, 0)])
    lay_(Mesh(v, np.repeat(V(0, -1, 0)[None], m + 1, 0), [(i, (i + 1) % m, m) for i in range(m)], np.stack([np.ones(m + 1), np.append(np.degrees(np.arcsin(np.sin(np.linspace(0, TAU, m, endpoint=False) - math.pi / 2))), 0)], 1)), len(b.cuts), inner)
    have = {(x[0], x[1], x[2]) for x in whole if len(x[3].f)}
    settle(f, [x if x[:3] in have else (x[0], base, "", x[3]) for x in inner], tol=2e-7)
    f.whole = whole  # thinned last, when it is known how many triangles are left for it


# ------------------------------------------------------------------------------- fins
def web(B, Tp, n=9, rows=2, th=0.016, tilt=24, notch=0.965, bow=None, wave=None, lin=False):
    """A fin: n rays from the line B to the line Tp (points in order, smoothly joined), skin between them, a softly
    scalloped edge. rows = how many steps from B to Tp, or a list of them (0 .. 1). bow = sideways push of the middle of the rays (vector or one per ray), wave(u, v) = ripples out of
    the plane. The skin is shaded as if it bulged softly between the rays, by `tilt` degrees, so each ray is a fine crease."""
    c = 2 * n - 1
    u = np.linspace(0, 1, c)
    res = (lambda P: np.stack([np.interp(u, np.linspace(0, 1, len(P)), np.asarray(P, float)[:, k]) for k in range(3)], 1)) if lin else (lambda P: curve(P, c))
    B, Tp = res(B), res(Tp)
    odd = np.arange(c) % 2 == 1
    Tp = np.where(odd[:, None], B + (Tp - B) * notch, Tp)
    M = (B + Tp) / 2 + (0 if bow is None else np.asarray(bow(u) if callable(bow) else bow, float))
    v = np.linspace(0, 1, rows + 1) if isinstance(rows, int) else np.array(rows, float)
    rows = len(v) - 1
    Q = np.stack([B * (1 - x) ** 2 + 2 * M * x * (1 - x) + Tp * x * x for x in v], 1)

    def frame_(Q):
        tu, tv = np.gradient(Q, axis=0), np.gradient(Q, v, axis=1)
        tu[:, 0] = np.where(np.linalg.norm(tu[:, 0], axis=1, keepdims=True) < 1e-4, tu[:, 1], tu[:, 0])
        N = np.cross(tu, tv)
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        t = np.cross(tv, N)
        return N, t / np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-9)
    N, t = frame_(Q)
    if wave:
        Q = Q + N * wave(u[:, None], v[None, :])[..., None]
        N, t = frame_(Q)
    # the pleats run across the rays: t points along u
    t = t * np.sign((t * np.gradient(Q, axis=0)).sum(-1).sum() or 1)
    W = th * np.where(odd, 0.45, 1.0)[:, None] * (1 - 0.82 * v[None, :])
    W[0] *= 0.5
    W[-1] *= 0.5
    W = np.maximum(W, 0.0025)
    ca, sa = math.cos(rad(tilt)), math.sin(rad(tilt))
    vs, ns, uv, fs, k = [], [], [], [], 0
    for side in (1, -1):
        X = Q + N * W[..., None] * side
        for i in range(c - 1):
            g = 1 if i % 2 == 0 else -1
            vs.append(X[i:i + 2].reshape(-1, 3))
            lean = np.array([1.0, 0.0] if i % 2 == 0 else [0.0, 1.0])[:, None, None]  # full at the ray, none half way
            ns.append(unit_(N[i:i + 2] * side * (1 - (1 - ca) * lean) - t[i:i + 2] * sa * g * lean).reshape(-1, 3))
            uv.append(np.stack(np.meshgrid(u[i:i + 2], v, indexing="ij"), -1).reshape(-1, 2))
            fs.append(grid_faces(2, rows + 1, False) + k)
            k += 2 * (rows + 1)
    return Mesh(np.concatenate(vs), np.concatenate(ns), np.concatenate(fs), np.concatenate(uv))


def back_fin(b, pts, n=10, side=1, sink=0.035, bow=0.0, **kw):
    """a fin along the back (side = 1) or the belly (-1). pts = [(s, height, how far the tip leans back)]"""
    p = np.array(pts, float)
    foot = b.P(p[:, 0], 90.0 * side)
    x = np.linspace(0, 1, len(p))
    # the foot of the fin follows the outline of the body exactly
    c = 2 * n - 1
    ss = curve(np.stack([p[:, 0], x, x], 1), c)[:, 0]
    base = b.P(ss, 90.0 * side) - V(0, 0, sink * side)
    tip = curve(foot + np.stack([p[:, 0] * 0, -p[:, 2], p[:, 1] * side], 1), c)
    ln = np.linalg.norm(tip - base, axis=1)[:, None]
    return web(base, tip, n, bow=V(0, 0.16, 0.05 * side) * ln * (1 + bow), lin=True, **kw)


def tail(b, rays, n=11, root=0.8, s=0.965, tiltback=0.0, rows=3, curl=0.12, off=(0, 0, 0), dirs=None, **kw):
    """a tail fin: rays = [(angle above straight back, length)] from the top lobe to the bottom one"""
    r = np.array(rays, float)
    m, up, dn, _, x = b.prof(s)
    end = V(x, b.y0 - s * b.L, m)
    z = np.linspace(up * root, -dn * root, len(r))
    B = end + np.stack([z * 0, z * 0, z], 1)
    a = np.radians(r[:, 0])
    D = np.stack([a * 0, -np.cos(a), np.sin(a)], 1)
    if dirs is not None:
        D = dirs(D, r)
    Tp = B + D * r[:, 1:2] + np.asarray(off, float)
    ub = np.linspace(0, 1, 2 * n - 1)
    # rays start straight back and then spread
    ln = np.interp(ub, np.linspace(0, 1, len(r)), r[:, 1])
    an = np.interp(ub, np.linspace(0, 1, len(r)), a)
    bow = np.stack([ub * 0, -np.abs(np.sin(an)) * ln * curl, -np.sin(an) * ln * curl], 1)
    return web(B, Tp, n, rows=rows, bow=bow, **kw)


def paddle(root, a, c, rays, n=8, width=0.12, bow=(0, 0, 0), **kw):
    """a side fin: rays fan out from a short line through `root` along c; ray at angle g points along a cos g + c sin g"""
    root, a, c = np.asarray(root, float), unit(np.asarray(a, float)), np.asarray(c, float)
    c = unit(c - a * (a @ c))
    r = np.array(rays, float)
    g = np.radians(r[:, 0])
    B = root + c * (np.linspace(-0.5, 0.5, len(r)) * width)[:, None]
    Tp = B + (a * np.cos(g)[:, None] + c * np.sin(g)[:, None]) * r[:, 1:2]
    return web(B, Tp, n, bow=np.asarray(bow, float), **kw)


def pecs(f, b, s, z, rays, rgb, a=(0.55, -0.80, -0.10), c=(0.1, -0.2, -1), layers=(), one=True, sink=0.02, mat="", **kw):
    """the pair of fins behind the gills. one = both in one mesh per colour (saves parts; they row together)"""
    d = float(b.deg(s, z))
    root = b.P(s, d) - b.N(s, d) * sink
    g = paddle(root, a, c, rays, **kw)
    for m, tag in ((g, "R"), (g.mirror(), "L")):
        nm = "Fin_pectoral" if one else f"Fin_pectoral_{tag}"
        lay(f, b, m, rgb, layers, name=nm, mat=mat)
    if one:  # every colour gets a crumb inside the body, so that all of them hinge at the same place
        for key in [k for k in f.parts if k.startswith("Fin_pectoral__")]:
            v = np.concatenate([q.v for q in f.parts[key]])
            if v[:, 1].max() < root[1] - 0.02:
                p = root * V(1, 1, 1) - V(0.03, 0, 0)
                for sx in (1, -1):
                    q = p * V(sx, 1, 1)
                    f.parts[key].append(Geo(np.array([q, q + V(0, -0.03, 0), q + V(0, 0, 0.03)]), np.repeat(V(sx, 0, 0)[None], 3, 0), [(0, 1, 2)]))


def pelvics(f, b, s, d, rays, rgb, a=(0.22, -0.62, -0.75), c=(0.25, -0.75, 0.3), layers=(), seg=None, **kw):
    root = b.P(s, d) * V(0.9, 1, 1) + V(0, 0, 0.02)
    g = paddle(root, a, c, rays, **kw)
    for m in (g, g.mirror()):
        lay(f, b, m, rgb, layers, seg=b.seg(s) if seg is None else seg)


# ------------------------------------------------------------------------------- faces and fine lines
def strip(P, N, w, off=0.006, crest=None):
    """a flat ribbon on a surface along the points P with normals N, w = half width per point. crest = lift of its middle"""
    P, N = np.asarray(P, float), np.asarray(N, float)
    w = np.broadcast_to(np.asarray(w, float), (len(P),))
    t = np.gradient(P, axis=0)
    c = np.cross(N, t)
    c /= np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-9)
    rows = [P + c * w[:, None] + N * off, P - c * w[:, None] + N * off]
    nn = [N, N]
    if crest:
        rows.insert(1, P + N * (off + crest))
        nn = [unit_(N + c * 0.7), N, unit_(N - c * 0.7)]
    v = np.stack(rows, 1).reshape(-1, 3)
    return Geo(v, np.stack(nn, 1).reshape(-1, 3), grid_faces(len(P), len(rows), False))


def unit_(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def on_skin(b, pts, w, n=9, off=0.006, crest=None, both=True):
    """a ribbon through (s, degrees) points of the right side, and its twin on the left"""
    p = curve(np.array([(s, d, 0) for s, d in pts], float), n)
    out = []
    for sg in (1, -1) if both else (1,):
        a = p[:, 1] if sg > 0 else 180 - p[:, 1]
        out.append(strip(b.P(p[:, 0], a), b.N(p[:, 0], a), w, off, crest))
    return join(*out)


def spot(b, s, d, rs, rd, n=8, off=0.009, turn=0.0, pts=None):
    """a round (or any other) mark lying on the skin: rs = share of the length, rd = degrees round the body"""
    a = np.linspace(0, TAU, n, endpoint=False)
    k = np.ones(n) if pts is None else np.asarray(pts, float)
    x, y = np.cos(a) * k, np.sin(a) * k
    c, q = math.cos(rad(turn)), math.sin(rad(turn))
    ss, dd = np.append(s + (x * c - y * q) * rs, s), np.append(d + (x * q + y * c) * rd, d)
    N = b.N(ss, dd)
    return Geo(b.P(ss, dd) + N * off, N, [(i, (i + 1) % n, n) for i in range(n)])


def spots(b, ps, **kw):
    """both flanks: ps = [(s, degrees, rs, rd)]"""
    return join(*[spot(b, s, a, rs, rd, **kw) for s, d, rs, rd in ps for a in (d, 180 - d)])


def scale(b, s, e, ds=0.013, de=9, w=0.011):
    """the shining rear edge of one scale, on both flanks"""
    return on_skin(b, [(s - ds, e + de), (s + ds * .45, e + de * .55), (s + ds, e), (s + ds * .45, e - de * .55), (s - ds, e - de)], np.array([.001, w * .8, w, w * .8, .001]), 5, off=.008)


def gill(b, s0, bulge, w=0.016, e0=58, e1=-66, n=7):
    """the rear edge of the gill cover: a thin raised crescent"""
    e = np.linspace(e0, e1, n)
    x = (e - (e0 + e1) / 2) / ((e0 - e1) / 2)
    return on_skin(b, list(zip(s0 + bulge * (1 - x ** 2), e)), w * np.sqrt(np.maximum(1 - x ** 2, 0)) + 0.0015, n, off=0.006, crest=0.012)


def mouth(b, z0, slope, sc, n=11):
    """the line of the closed mouth: where the plane z = z0 + slope * (distance from the nose) meets the skin, back to
    s = sc on both sides. Returns points and normals from the right corner round the front to the left one."""
    s = np.linspace(0.0005, sc, 500)
    z = z0 + slope * s * b.L
    m, u, d, _, _ = b.prof(s)
    ok = np.abs((z - m) / np.where(z > m, u, d)) <= 1
    s, z = s[ok], z[ok]
    a = b.deg(s, z)
    ss, aa = np.concatenate([s[::-1], s]), np.concatenate([a[::-1], 180 - a])
    P = b.P(ss, aa)
    q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    x = np.linspace(0, q[-1], n)
    P = np.stack([np.interp(x, q, P[:, k]) for k in range(3)], 1)
    N = b.N(ss, aa)
    N = unit_(np.stack([np.interp(x, q, N[:, k]) for k in range(3)], 1))
    return P, N


def lips(f, b, z0, slope, sc, r, lip_rgb, dark, gap=0.012, n=9, upper=1.0, lower=1.1, piece="Head", seg=5, out=0.2):
    """a real mouth: a dark gap with an upper and a lower lip"""
    P, N = mouth(b, z0, slope, sc, n)
    x = np.linspace(-1, 1, n)
    k = np.sqrt(np.maximum(1 - x ** 2, 0))
    f.add(piece, strip(P, N, gap * k + 0.002, off=0.007), dark)
    t = np.gradient(P, axis=0)
    c = unit_(np.cross(N, t))
    c = c * np.where(c[:, 2:3] < 0, -1, 1)
    for sg, q in ((1, upper), (-1, lower)):
        if q:
            rr = r * q * (0.25 + 0.75 * k)
            f.add(piece, tube(P + c * (sg * (gap * k + rr * 0.75))[:, None] + N * (rr * out)[:, None], rr, seg, cap=True), lip_rgb)


def eye(f, b, s, z, r, iris, out=None, bulge=0.55, sink=0.30, pupil=31, ring=INK, look=(0.10, 0.0), iris2=None, split=None, pos=None, shine=1.0, seg=18, deep=False, turn=0.0, slit=1.0, rim=66):
    """A real fish eye: coloured iris, dark pupil with a thin dark rim, one large and one small highlight.
    deep = the ball is closed at the back too (eyes that stand out). iris2 + split(x, y) = a second colour in part of the iris (x forward, y up, in eye radii)"""
    d = float(b.deg(s, z))
    n = b.N(s, d)
    o = unit(np.asarray(out, float)) if out is not None else unit(n * V(1, 0.6, 0.5) + V(0.25, 0.10, 0.0))
    p = np.asarray(pos, float) if pos is not None else b.P(s, d) - o * r * bulge * sink
    E = frame(p, o) @ R("z", turn) @ S(r, r, r * bulge)
    g = unit(V(look[0], look[1], 1))  # (x points forward, y up)

    def zone(a0, a1, rr, rows, k, sq=1.0):
        a = np.linspace(0, TAU, k, endpoint=False)
        pts = np.array([[(math.sin(q) * math.cos(x) * sq, math.sin(q) * math.sin(x), math.cos(q)) for x in a] for q in np.radians(rows if isinstance(rows, tuple) else np.linspace(a0, a1, rows + 1))]).reshape(-1, 3)
        pts = unit_(pts)
        return Mesh(pts * rr, pts, grid_faces(len(pts) // k, k, True), pts[:, :2])
    G = frame((0, 0, 0), g, (0, 1, 0))
    ball = zone(0, 0, 1.0, (pupil - 8, 60, 92, 160) if deep else (pupil - 8, 66, 118), seg).xf(G)
    ball = Mesh(ball.v, ball.n, ball.f, ball.v[:, :2])
    white = [dome(unit(g + V(0.34, 0.40, 0)), 1.075, 12.5 * shine, 10, 1), dome(unit(g + V(-0.30, -0.30, 0)), 1.065, 6 * shine, 6, 1)]
    both_ = lambda q: join(q.xf(E), q.xf(E).mirror())
    if iris2:
        a_, c_ = cut(ball, split(ball.uv[:, 0], ball.uv[:, 1]))
        f.add("Eye", both_(a_), iris2), f.add("Eye", both_(c_), iris)
    else:
        f.add("Eye", both_(ball), iris)
    f.add("Pupil", both_(join(zone(0, pupil, 1.045, 1, 16, slit).xf(G), zone(rim, rim + 14, 1.018, 1, seg).xf(G))), ring)
    f.add("Eye_shine", both_(join(*white)), WHITE, "n")


def nostril(b, s, d, r=0.012):
    return spots(b, [(s, d, r / b.L, 5)], n=5, off=0.005)


def under(e0, end, wave=0.0, k=11.0, fade=260):
    """the pale belly: below e0 degrees, running out in a point towards s = end"""
    return lambda q: -q.e - e0 + wave * np.sin(q.s * k) - fade * np.maximum(q.s - end + .12, 0)


gauss = lambda x, c, w: np.exp(-((x - c) / w) ** 2)


# =============================================================================== the fish
@fish("Clownfish", cam=-58, tilt=12)
def clownfish(f):
    # Amphiprion percula: three white bars edged in black, the middle one bulging forward, black rims on round fins
    c1, c2, c3 = (255, 120, 20), (255, 255, 255), (25, 25, 25)
    belly = (255, 172, 70)
    b = Skin(2.05, [(0, .10), (.10, .27), (.28, .44), (.48, .49), (.70, .38), (.88, .21), (1, .19)], [(0, -.10), (.10, -.24), (.30, -.41), (.50, -.45), (.70, -.35), (.88, -.20), (1, -.19)],
             [(0, .15), (.10, .22), (.28, .30), (.48, .29), (.70, .19), (.88, .09), (1, .025)], nose=(.13, .5), cuts=(.40, .70))
    e1 = lambda q: q.s - (.262 + .022 * np.cos(np.radians(q.e * 1.3)))
    fr = lambda q: q.s - (.475 - .075 * gauss(q.e, 2, 26))
    bk = lambda q: .600 - q.s + .012 * gauss(q.e, 0, 30)
    tb = lambda q: q.s - .885 - .012 * np.cos(np.radians(q.e))
    w, k = .042, .017
    bars = [(c2, lambda q: e1(q) + w, lambda q: w - e1(q)), (c3, lambda q: e1(q) + w + k, lambda q: w + k - e1(q)), (c2, fr, bk), (c3, lambda q: fr(q) + k, lambda q: bk(q) + k), (c2, tb, lambda q: .050 - tb(q)), (c3, lambda q: tb(q) + k, lambda q: .050 + k - tb(q))]
    skin(f, b, c1, bars + [(belly, under(38, .60, 7, 14))], m=22, rings=26)
    rim = (c3, lambda q: q.v - .84)
    R2 = (0, .45, .84, 1)
    fr2 = lambda q: q.s - .475
    finbars = [rim, (c2, fr2, lambda q: .60 - q.s), (c3, lambda q: fr2(q) + k, lambda q: .60 + k - q.s)]
    lay(f, b, back_fin(b, [(.27, .05, .05), (.33, .19, .08), (.42, .24, .10), (.52, .21, .11), (.59, .20, .12), (.68, .32, .20), (.77, .31, .26), (.83, .12, .16)], 12, rows=R2), c1, finbars)
    lay(f, b, back_fin(b, [(.62, .06, .05), (.68, .27, .14), (.76, .29, .22), (.83, .12, .16)], 6, side=-1, rows=R2), c1, [rim])
    lay(f, b, tail(b, [(50, .36), (34, .50), (16, .57), (0, .59), (-16, .57), (-34, .50), (-50, .36)], 10, rows=R2), c1, [rim], seg=2)
    pecs(f, b, .335, -.10, [(-52, .29), (-28, .40), (0, .44), (28, .40), (56, .29)], c1, a=(.62, -.78, .02), layers=[(c3, lambda q: q.v - .84)], n=7, width=.16, rows=(0, .84, 1), tilt=22)
    pelvics(f, b, .36, -72, [(-26, .22), (0, .36), (26, .32), (48, .18)], c1, layers=[rim], rows=(0, .84, 1), seg=0, n=5, width=.12)
    lips(f, b, -.055, -.25, .075, .026, belly, c3, gap=.010)
    eye(f, b, .135, .105, .125, (226, 120, 40))


@fish("Goldfish", cam=-56, tilt=14)
def goldfish(f):
    # a fancy goldfish (ryukin): egg-shaped, high back, two flowing tails side by side
    c1, c2, c3 = (255, 165, 30), (255, 225, 130), (255, 120, 40)
    b = Skin(1.55, [(0, .06), (.10, .24), (.24, .40), (.40, .58), (.56, .60), (.76, .40), (.92, .23), (1, .21)], [(0, -.12), (.10, -.30), (.30, -.52), (.52, -.60), (.72, -.44), (.90, -.12), (1, -.03)],
             [(0, .16), (.12, .28), (.32, .42), (.52, .44), (.74, .27), (.92, .11), (1, .05)], nose=(.14, .5), cuts=(.46, .78))
    top = lambda q: q.e - 52 + 14 * np.cos(q.s * 7)
    skin(f, b, c1, [(c2, under(24, .84, -9, 9)), (c3, top, lambda q: q.s - .06)], m=22, rings=22)
    # rows of scales, each one a thin bright crescent
    sc = []
    for i in range(5):
        for d in range(-1, 2):
            s, e = .42 + .078 * i, d * 22 + (11 if i % 2 else 0) + 3
            sc.append(((s, e), i))
    for (s, e), i in sc:
        g = scale(b, s, e)
        f.add(b.names[b.seg(s)], g, c2)
    lay(f, b, back_fin(b, [(.36, .06, .02), (.41, .50, .10), (.48, .62, .24), (.57, .56, .34), (.67, .44, .38), (.76, .28, .34), (.80, .10, .20)], 11, rows=(0, .86, 1), wave=lambda u, v: .05 * np.sin(u * 7) * v ** 2), c3, [(c2, lambda q: q.v - .86)])
    # two tails: each a long forked veil that falls away to its own side
    for sg in (1, -1):
        g = tail(b, [(60, .50), (50, .86), (38, 1.06), (20, .92), (0, .80), (-20, 1.02), (-39, 1.26), (-54, 1.18), (-68, .80), (-80, .42)], 13, root=.75, s=.95, rows=(0, .42, .84, 1), curl=.10, tilt=17,
                 dirs=lambda D, r: unit_(D + V(.42, 0, 0) * (1 - .4 * np.linspace(0, 1, len(r)))[:, None]), wave=lambda u, v: .075 * np.sin(u * 9 + v * 2.5) * v ** 1.5)
        g = Mesh(g.v + V(.02, 0, 0), g.n, g.f, g.uv)
        lay(f, b, g if sg > 0 else g.mirror(), c3, [(c2, lambda q: q.v - .84)], seg=2)
    lay(f, b, join_(*[(lambda g: g if sg > 0 else g.mirror())(paddle((.07, b.y0 - .84 * b.L, -.24), (.24, -.75, -.62), (0, -.7, .5), [(-20, .20), (0, .36), (22, .30), (44, .16)], 4, .12, rows=1)) for sg in (1, -1)]), c3, seg=2)
    pecs(f, b, .34, -.24, [(-40, .22), (-18, .38), (6, .44), (32, .36), (56, .22)], c3, a=(.66, -.70, -.12), n=7, width=.12, rows=1)
    pelvics(f, b, .42, -64, [(-24, .24), (0, .42), (24, .38), (46, .22)], c3, a=(.35, -.55, -.75), seg=0, n=5, width=.12, rows=1)
    lips(f, b, -.13, -.30, .055, .030, c2, (150, 50, 20), gap=.012)
    f.add("Head", gill(b, .285, .045, w=.015, e0=52, e1=-58), c3)
    f.add("Head", nostril(b, .045, 40), (150, 50, 20))
    eye(f, b, .155, .06, .135, (255, 206, 70), sink=.2)


@fish("Sardine", cam=-62, tilt=12)
def sardine(f):
    # Sardina pilchardus: a rounded silver torpedo, blue-green back, a row of dark spots, jutting lower jaw
    c1, c2, c3 = (186, 198, 212), (60, 95, 150), (140, 160, 180)
    white = (244, 248, 252)
    b = Skin(2.55, [(0, .015), (.10, .13), (.26, .225), (.42, .245), (.64, .18), (.86, .085), (1, .075)], [(0, -.055), (.10, -.18), (.26, -.285), (.44, -.30), (.64, -.21), (.86, -.075), (1, -.065)],
             [(0, .06), (.10, .115), (.26, .165), (.42, .17), (.64, .12), (.86, .05), (1, .018)], nose=(.10, .55), cuts=(.36, .60, .82))
    back = lambda q: q.e - 27 - 3 * np.sin(q.s * 30)
    skin(f, b, c1, [(c2, back, lambda q: q.s - .015), (white, lambda q: -q.e - 34 - 3 * np.sin(q.s * 9))], m=18, rings=24)
    f.add("Head", spots(b, [(.315, 14, .017, 13)]), c2)
    for i, s in enumerate((.385, .45, .515, .58, .645, .71, .775)):
        f.add(b.names[b.seg(s)], spots(b, [(s, 13, .0125 - .0007 * i, 10)]), c2)
    lay(f, b, back_fin(b, [(.43, .03, .02), (.455, .24, .10), (.50, .20, .14), (.55, .12, .13), (.585, .05, .09)], 7, rows=1), c1)
    lay(f, b, back_fin(b, [(.77, .02, .02), (.79, .075, .05), (.84, .05, .06), (.895, .05, .07), (.92, .01, .04)], 5, side=-1, sink=.02, rows=1), c1)
    lay(f, b, tail(b, [(38, .58), (31, .52), (17, .29), (0, .20), (-17, .29), (-31, .52), (-38, .58)], 10, root=.9, rows=(0, .5, .84, 1)), c1, [(c2, lambda q: q.v - .84)], seg=3)
    pecs(f, b, .275, -.20, [(-12, .22), (4, .31), (20, .25), (38, .15)], c1, a=(.42, -.88, -.25), n=5, width=.07, rows=1)
    pelvics(f, b, .52, -68, [(-10, .10), (6, .17), (26, .12)], c1, n=4, width=.06, rows=1)
    lips(f, b, -.030, -.20, .085, .009, c1, c2, gap=.0045, upper=.8, lower=1.3)
    for i in range(8):
        for d in (-6, -24):
            s = .33 + .070 * i + (.035 if d < -10 else 0)
            f.add(b.names[b.seg(s)], scale(b, s, d, .011, 10, .010), white)
    f.add("Head", gill(b, .215, .022, w=.013, e0=40, e1=-66), c2)
    f.add("Head", on_skin(b, [(.175, 12), (.198, -10), (.185, -40)], [.002, .006, .008, .006, .002], 5, off=.008), c2)
    eye(f, b, .105, .035, .092, (232, 222, 170), sink=.15)


def join_(*gs):
    k, out = 0, []
    for g in gs:
        out.append(g.f + k)
        k += len(g.v)
    return Mesh(np.concatenate([g.v for g in gs]), np.concatenate([g.n for g in gs]), np.concatenate(out), np.concatenate([g.uv for g in gs]))


@fish("Guppy", cam=-64, tilt=12)
def guppy(f):
    # Poecilia reticulata, a show male: a slip of a body with an enormous patterned delta tail
    c1, c2, c3 = (90, 205, 190), (255, 80, 160), (255, 200, 60)
    dark = (44, 40, 92)
    b = Skin(1.50, [(0, .07), (.10, .13), (.26, .20), (.42, .22), (.62, .17), (.84, .115), (1, .115)], [(0, .02), (.08, -.10), (.24, -.21), (.38, -.235), (.56, -.15), (.84, -.105), (1, -.11)],
             [(0, .085), (.10, .13), (.28, .175), (.42, .165), (.62, .10), (.84, .055), (1, .02)], nose=(.10, .5), cuts=(.42, .74))
    pink = lambda q: 1 - np.hypot((q.s - .60) / .125, (q.e - 4) / 38)
    sp = lambda s, e, a, h: (lambda q: 1 - np.hypot((q.s - s) / a, (q.e - e) / h))
    skin(f, b, c1, [((232, 250, 240), under(30, .50)), (dark, sp(.555, 10, .040, 24)), (c2, pink), (c2, sp(.90, -20, .075, 34)), (dark, sp(.88, 40, .055, 26))], m=18, rings=22)
    # leopard spots: diamonds that sit on the rays, in two staggered rows
    n = 13
    ray = lambda q: q.u * (2 * n - 2)
    def leopard(v0, k, off):
        return lambda q: 1 - np.abs(((ray(q) - off + k / 2) % k) - k / 2) - np.abs(q.v - v0) / .155
    lay(f, b, tail(b, [(47, 1.22), (38, 1.30), (24, 1.24), (8, 1.18), (-8, 1.18), (-24, 1.24), (-38, 1.30), (-47, 1.22)], n, root=.95, rows=(0, .19, .345, .50, .655, .75, .89, 1), curl=.05, tilt=14, notch=.975, wave=lambda u, v: .10 * np.sin(u * 8 + 1 + v * 1.5) * v ** 1.6), c2,
        [(c3, lambda q: .19 - q.v), (dark, lambda q: q.v - .89), (c3, lambda q: q.v - .75), (dark, leopard(.345, 4, 2)), (dark, leopard(.50, 4, 4))], seg=2)
    lay(f, b, back_fin(b, [(.44, .10, .10), (.47, .34, .34), (.52, .36, .62), (.57, .26, .66), (.62, .10, .40)], 7, rows=(0, .3, .62, 1), wave=lambda u, v: .05 * np.sin(u * 5 + 1) * v), c3, [(c2, lambda q: q.v - .62)])
    lay(f, b, back_fin(b, [(.50, .05, .02), (.53, .19, .16), (.57, .14, .22), (.60, .04, .10)], 5, side=-1, rows=1), c2)
    pecs(f, b, .29, -.03, [(-34, .18), (-8, .27), (18, .25), (44, .16)], (190, 240, 230), a=(.60, -.78, -.05), n=5, width=.07, rows=1, mat="t30")
    lips(f, b, .035, -.10, .045, .012, c1, dark, gap=.005, lower=1.3)
    eye(f, b, .125, .045, .098, (255, 214, 90), sink=.2)


@fish("Blue Tang", cam=-62, tilt=10)
def blue_tang(f):
    # Paracanthurus hepatus: a thin blue disc with the black painter's palette and a yellow tail
    c1, c2, c3 = (30, 90, 225), (20, 20, 40), (255, 215, 30)
    b = Skin(2.0, [(0, -.03), (.06, .11), (.16, .33), (.32, .55), (.50, .60), (.70, .47), (.88, .17), (1, .125)], [(0, -.12), (.06, -.21), (.16, -.37), (.32, -.53), (.52, -.57), (.72, -.43), (.88, -.15), (1, -.115)],
             [(0, .07), (.10, .145), (.28, .22), (.50, .21), (.72, .14), (.88, .075), (1, .022)], nose=(.09, .55), cuts=(.44, .74))
    # the palette: a black band from the eye along the back to the tail, round an oval thumb hole of blue
    upper = lambda q: q.z - (.02 + .16 * gauss(q.s, .18, .10) + .05 * np.sin((q.s - .3) * 5) - .10 * gauss(q.s, .72, .14))
    crown = lambda q: .60 * np.interp(q.s, [.0, .12, .2, .32, .5, .7, .88, 1], [.0, .36, .60, .80, .85, .65, .30, .30]) - q.z
    hole = lambda q: np.hypot((q.s - .475) / .150, (q.z - .185) / .115) - 1
    skin(f, b, c1, [(c2, upper, crown, hole, lambda q: q.s - .115, lambda q: .985 - q.s), (c3, lambda q: q.s - .855 - .55 * np.abs(q.z)), (c2, lambda q: q.s - .84 - .55 * np.abs(q.z), lambda q: q.z - .0)], m=24, rings=28)
    lay(f, b, back_fin(b, [(.20, .04, .02), (.26, .13, .07), (.42, .16, .12), (.60, .17, .15), (.76, .17, .17), (.84, .12, .14), (.87, .03, .08)], 14, rows=(0, .4, .8, 1)), c1, [(c2, lambda q: q.v - .80)])
    lay(f, b, back_fin(b, [(.44, .04, .03), (.50, .13, .08), (.64, .16, .13), (.77, .17, .16), (.84, .11, .13), (.87, .03, .07)], 10, side=-1, rows=(0, .8, 1)), c1, [(c2, lambda q: q.v - .80)])
    lay(f, b, tail(b, [(46, .56), (34, .53), (18, .46), (0, .43), (-18, .46), (-34, .53), (-46, .56)], 11, root=.95, rows=2), c3, [(c2, lambda q: q.u - .915), (c2, lambda q: .085 - q.u)], seg=2)
    pecs(f, b, .285, -.09, [(-34, .26), (-10, .42), (14, .40), (40, .25)], c1, a=(.58, -.80, .06), layers=[(c3, lambda q: q.v - .55)], n=7, width=.13, rows=(0, .55, 1))
    pelvics(f, b, .33, -76, [(-14, .14), (4, .26), (24, .17)], c1, seg=0, n=4, width=.08, rows=1)
    lips(f, b, -.105, -.15, .038, .020, c1, c2, gap=.009)
    f.add("Head", gill(b, .225, .030, w=.012, e0=8, e1=-62), c2)
    f.add("Head", nostril(b, .085, 36), c2)
    eye(f, b, .135, .105, .098, (190, 150, 90), sink=.2)


@fish("Neon Tetra", cam=-62, tilt=10)
def neon_tetra(f):
    # Paracheirodon innesi: an electric stripe from the eye to the little adipose fin, red from the belly to the tail
    c1, c2, c3 = (46, 123, 255), (255, 48, 72), (159, 246, 255)
    olive, silver = (30, 52, 104), (226, 236, 246)
    b = Skin(1.95, [(0, .03), (.08, .15), (.22, .255), (.40, .295), (.60, .235), (.84, .115), (1, .105)], [(0, -.05), (.08, -.16), (.24, -.29), (.42, -.33), (.62, -.24), (.84, -.115), (1, -.105)],
             [(0, .085), (.10, .13), (.28, .175), (.44, .165), (.64, .11), (.84, .055), (1, .02)], nose=(.11, .5), cuts=(.42, .74))
    mid = lambda q: q.e - (20 + 10 * np.sin(q.s * 3.4))
    stripe = [((neon(c1), "n"), lambda q: 13 - np.abs(mid(q) - 0) - 60 * np.maximum(q.s - .74, 0), lambda q: q.s - .035)]
    skin(f, b, silver, [((neon((40, 170, 255)), "n"), lambda q: mid(q) + 13 - 70 * np.maximum(q.s - .72, 0), lambda q: 14 - mid(q) - 70 * np.maximum(q.s - .72, 0), lambda q: q.s - .03), (olive, lambda q: mid(q)),
                        (c2, lambda q: q.s - .40 - .10 * np.cos(np.radians(q.e + 35)) ** 2, lambda q: 5 - mid(q))], m=20, rings=24)
    clear = (206, 226, 246)
    lay(f, b, back_fin(b, [(.42, .05, .02), (.455, .31, .12), (.50, .29, .20), (.54, .18, .20), (.57, .06, .12)], 7, rows=1), clear, seg=1)
    lay(f, b, back_fin(b, [(.55, .05, .02), (.58, .25, .10), (.64, .15, .12), (.72, .11, .11), (.79, .09, .10), (.82, .03, .06)], 8, side=-1, rows=1), clear)
    lay(f, b, tail(b, [(42, .50), (34, .47), (18, .30), (0, .22), (-18, .30), (-34, .47), (-42, .50)], 10, rows=(0, .42, 1)), clear, [(c2, lambda q: .42 - q.v)], seg=2)
    pecs(f, b, .285, -.13, [(-22, .18), (2, .28), (26, .20)], clear, a=(.50, -.84, -.2), n=5, width=.07, rows=1, mat="t25")
    pelvics(f, b, .44, -66, [(-12, .12), (6, .21), (28, .14)], silver, seg=1, n=4, width=.07, rows=1)
    lips(f, b, -.02, -.32, .062, .009, silver, olive, gap=.005, lower=1.2)
    f.add("Head", gill(b, .235, .025, w=.012, e0=10, e1=-60), olive)
    eye(f, b, .125, .045, .125, (120, 220, 255), sink=.15)


def neon(c, k=0.65):
    m = max(c)
    return tuple(int(round(v * (k + (1 - k) * (v / m) ** 5))) for v in c)


@fish("Bubble Goby", cam=-52, tilt=16)
def bubble_goby(f):
    # a sand goby: broad blunt head, eyes on top, two back fins, a sucker of joined belly fins, brown saddles
    c1, c2, c3 = (242, 210, 122), (255, 255, 255), (107, 74, 42)
    b = Skin(2.15, [(0, .06), (.05, .15), (.13, .27), (.24, .29), (.42, .245), (.66, .185), (.88, .135), (1, .13)], [(0, -.08), (.06, -.17), (.16, -.22), (.30, -.235), (.46, -.215), (.70, -.145), (.88, -.105), (1, -.105)],
             [(0, .16), (.06, .25), (.16, .335), (.24, .33), (.40, .245), (.66, .155), (.88, .08), (1, .025)], nose=(.10, .5), cuts=(.40, .64, .85), square=.92)
    sad = lambda c, w, low: (lambda q: 1 - np.abs(q.s - c - .010 * np.sin(q.e * .09)) / (w * (.62 + .38 * np.sin(np.radians(q.e * 1.0)))) , lambda q: q.e - low)
    S_ = [(c3, *sad(c, w, lo)) for c, w, lo in ((.315, .038, 26), (.475, .042, 14), (.62, .038, 12), (.765, .034, 10), (.915, .032, -8))]
    blot = lambda c, e, a, h: (c3, lambda q: 1 - np.hypot((q.s - c) / a, (q.e - e) / h))
    skin(f, b, c1, S_ + [blot(.395, -4, .022, 13), blot(.545, -8, .022, 14), blot(.69, -8, .021, 16), blot(.84, -8, .018, 16), blot(.20, 52, .030, 14), (c2, lambda q: -q.e - 32)], m=22, rings=28)
    B3 = (0, .52, .68, 1)
    band = (c3, lambda q: .08 - np.abs(q.v - .60))
    lay(f, b, back_fin(b, [(.33, .06, .02), (.36, .33, .08), (.40, .36, .15), (.44, .30, .18), (.485, .16, .15), (.51, .04, .08)], 7, tilt=24, rows=B3), c2, [band])
    lay(f, b, back_fin(b, [(.55, .05, .02), (.58, .24, .08), (.66, .25, .14), (.75, .23, .18), (.82, .20, .22), (.845, .05, .10)], 8, tilt=24, rows=B3), c2, [band])
    lay(f, b, back_fin(b, [(.57, .04, .02), (.60, .15, .08), (.72, .15, .13), (.82, .13, .16), (.845, .03, .07)], 7, side=-1, rows=1), c2)
    lay(f, b, tail(b, [(44, .30), (26, .44), (0, .50), (-26, .44), (-44, .30)], 8, rows=B3), c2, [band], seg=3)
    pecs(f, b, .285, -.06, [(-46, .30), (-26, .41), (-8, .47), (20, .44), (48, .32)], c1, a=(.78, -.60, -.08), n=8, width=.20, tilt=24, rows=1)
    # the sucker disc it sits on
    lay(f, b, web([(.16, .43 * b.L + b.y0 - .73 * b.L, -.20), (.10, b.y0 - .27 * b.L, -.21), (0, b.y0 - .262 * b.L, -.215), (-.10, b.y0 - .27 * b.L, -.21), (-.16, b.y0 - .30 * b.L, -.20)],
                  [(.27, b.y0 - .36 * b.L, -.36), (.16, b.y0 - .43 * b.L, -.385), (0, b.y0 - .455 * b.L, -.39), (-.16, b.y0 - .43 * b.L, -.385), (-.27, b.y0 - .36 * b.L, -.36)], 7, 1), c2, seg=0)
    lips(f, b, -.055, -.20, .085, .036, c1, c3, gap=.013)
    f.add("Head", gill(b, .255, .020, w=.013, e0=26, e1=-50), c3)
    f.add("Head", nostril(b, .055, 58), c3)
    eye(f, b, .125, .20, .115, (120, 190, 200), out=(.72, .34, .60), sink=.05, bulge=.75, deep=True)


@fish("Pebble Blenny", cam=-48, tilt=14)
def pebble_blenny(f):
    # a rock blenny: steep forehead with branched tentacles, thick lips, one long wavy back fin, skin like gravel
    c1, c2, c3 = (140, 123, 106), (217, 203, 176), (58, 48, 41)
    b = Skin(2.45, [(0, .05), (.03, .19), (.08, .31), (.17, .35), (.32, .32), (.56, .225), (.80, .13), (1, .085)], [(0, -.09), (.05, -.20), (.14, -.265), (.28, -.285), (.42, -.245), (.62, -.165), (.82, -.10), (1, -.08)],
             [(0, .15), (.05, .225), (.13, .26), (.28, .235), (.50, .165), (.76, .085), (1, .022)], nose=(.065, .5), cuts=(.34, .56, .78), bow=[(0, 0), (.38, 0), (.62, .05), (.82, .01), (1, -.14)])
    skin(f, b, c1, [(c2, under(40, .42))], m=20, rings=30)
    # pebbles of two tones: ovals that follow the skin, each of its own size
    r = np.random.default_rng(8)
    for i, c in enumerate(np.arange(.265, .96, .074)):
        for j, e in enumerate((-24, 8, 42)):
            q = c + (.037 if j == 1 else 0) + r.uniform(-.006, .006)
            if q > .95 or min(abs(q - x) for x in b.cuts) < .020:
                continue
            big = .025 * r.uniform(.55, 1.25)
            g = spots(b, [(q, e + r.uniform(-4, 4), big, 13 * big / .025)], n=7, pts=r.uniform(.78, 1.22, 7), turn=float(r.uniform(-20, 20)), off=.011)
            f.add(b.names[b.seg(q)], g, c3 if (i + 2 * j) % 4 == 0 else c2)
    hh = [(.115, .04, .0), (.15, .20, .04), (.23, .23, .07), (.32, .22, .09), (.42, .17, .10), (.47, .13, .09), (.54, .22, .11), (.66, .23, .15), (.78, .21, .18), (.88, .16, .18), (.93, .04, .08)]
    lay(f, b, back_fin(b, hh, 14, tilt=24, rows=(0, .86, 1), wave=lambda u, v: .035 * np.sin(u * 19) * v), c1, [(c3, lambda q: 1 - np.abs(((q.u * 26 + 1) % 6) - 3)), (c2, lambda q: q.v - .86)])
    lay(f, b, back_fin(b, [(.46, .04, .02), (.50, .13, .05), (.66, .15, .10), (.82, .13, .13), (.90, .03, .06)], 9, side=-1, rows=(0, .74, 1)), c1, [(c3, lambda q: q.v - .74)])
    lay(f, b, tail(b, [(38, .26), (20, .38), (0, .42), (-20, .38), (-38, .26)], 7, rows=(0, .46, .64, 1)), c1, [(c3, lambda q: .09 - np.abs(q.v - .55))], seg=3)
    pecs(f, b, .235, -.12, [(-58, .28), (-34, .42), (-6, .50), (22, .50), (48, .38)], c2, a=(.74, -.52, -.36), n=8, rows=1, width=.19, tilt=26, bow=(.05, 0, .05))
    # two finger-like belly fins it stands on
    pelvics(f, b, .165, -62, [(-8, .24), (8, .28)], c2, a=(.35, .05, -.95), c=(.2, -1, 0), seg=0, n=3, width=.06, th=.022, rows=1)
    lips(f, b, -.075, -.10, .070, .042, c2, c3, gap=.012, upper=1.0, lower=1.0)
    f.add("Head", spots(b, [(.155, 28, .010, 6), (.195, 52, .013, 7), (.125, -2, .008, 5), (.165, -4, .011, 6)], n=7, off=.009), c3)
    # tentacles over the eyes, branched like little trees
    tw = []
    for p, q in (((0, 0, -.03), (.03, -.03, .17)), ((.006, -.006, .03), (.10, .0, .13)), ((.01, -.01, .05), (-.05, .02, .14))):
        o = V(.135, b.y0 - .095 * b.L, .355)
        tw.append(tube(curve([o + V(*p), o + (V(*p) + V(*q)) / 2 + V(.01, 0, .01), o + V(*q)], 3), [.020, .016, .004], 5))
    f.add("Head", fb.both(join(*tw)), c3)
    f.add("Head", gill(b, .20, .022, w=.012, e0=44, e1=-50), c3)
    eye(f, b, .075, .215, .112, (236, 150, 60), out=(.80, .50, .30), sink=.0, bulge=.72, deep=True)


@fish("Sunny Minnow", cam=-62, tilt=10)
def sunny_minnow(f):
    # a golden shiner: a thin blade with a deep keel, small upturned head, sagging side line, long sickle fins
    c1, c2, c3 = (255, 210, 60), (255, 244, 194), (255, 138, 32)
    deep = (226, 150, 24)
    b = Skin(2.2, [(0, .06), (.08, .13), (.20, .22), (.36, .33), (.50, .345), (.70, .22), (.88, .115), (1, .105)], [(0, .0), (.08, -.11), (.20, -.27), (.36, -.43), (.50, -.46), (.68, -.28), (.86, -.095), (1, -.09)],
             [(0, .065), (.10, .11), (.28, .155), (.48, .155), (.70, .095), (.88, .05), (1, .018)], mid=[(0, .03), (.3, -.02), (.6, -.03), (1, .01)], nose=(.09, .52), cuts=(.42, .73))
    skin(f, b, c1, [(c2, under(30, .97, -5, 12)), (deep, lambda q: q.e - 56)], m=20, rings=24)
    line = [(.24, 22), (.32, -4), (.44, -17), (.58, -18), (.74, -8), (.94, 0)]
    for a_, z_ in ((.24, .42), (.42, .73), (.73, .95)):
        ss = np.linspace(a_, z_, 6)
        f.add(b.names[b.seg((a_ + z_) / 2)], on_skin(b, list(zip(ss, pchip(line, ss))), .009, 6), deep)
    lay(f, b, back_fin(b, [(.49, .04, .02), (.52, .37, .14), (.56, .32, .22), (.61, .18, .22), (.64, .06, .14)], 8, rows=2), c3)
    lay(f, b, back_fin(b, [(.58, .05, .02), (.61, .34, .12), (.66, .21, .16), (.74, .12, .14), (.80, .08, .11), (.82, .02, .05)], 10, side=-1, rows=1), c3)
    lay(f, b, tail(b, [(44, .60), (36, .55), (18, .33), (0, .25), (-18, .33), (-36, .55), (-44, .60)], 11, root=.95, rows=(0, .34, 1)), c3, [(c1, lambda q: .34 - q.v)], seg=2)
    pecs(f, b, .245, -.18, [(-14, .20), (4, .30), (24, .24), (42, .14)], c3, a=(.46, -.86, -.22), n=6, width=.08, rows=1)
    pelvics(f, b, .42, -74, [(-12, .14), (4, .24), (26, .16)], c3, seg=1, n=5, width=.08, rows=1)
    lips(f, b, .055, -.55, .055, .010, c1, deep, gap=.005, lower=1.3)
    for i in range(7):
        for d in (12, 34):
            s, e = .28 + .078 * i, d + (11 if i % 2 else 0)
            if i == 0 and d == 12:  # the side line runs there
                continue
            f.add(b.names[b.seg(s)], scale(b, s, e), c2)
    f.add("Head", on_skin(b, [(.135, 4), (.158, -16), (.135, -44)], [.002, .006, .008, .006, .002], 5, off=.008), deep)
    f.add("Head", gill(b, .185, .030, w=.013, e0=36, e1=-64), deep)
    eye(f, b, .095, .045, .092, (255, 246, 200), sink=.2)


@fish("Cherry Barb", cam=-58, tilt=12)
def cherry_barb(f):
    # Puntius titteya, a courting male: deep red, a ragged dark stripe through the eye, two little barbels
    c1, c2, c3 = (232, 58, 58), (255, 176, 168), (138, 20, 20)
    b = Skin(2.0, [(0, .02), (.08, .14), (.22, .27), (.40, .355), (.58, .30), (.80, .175), (1, .14)], [(0, -.06), (.08, -.17), (.24, -.30), (.42, -.345), (.60, -.285), (.80, -.165), (1, -.14)],
             [(0, .10), (.10, .165), (.28, .225), (.46, .215), (.66, .15), (.84, .085), (1, .025)], nose=(.11, .52), cuts=(.42, .72))
    B3 = (0, .47, .63, 1)
    band = (c3, lambda q: .08 - np.abs(q.v - .55))
    skin(f, b, c1, [(c3, lambda q: q.e - 1, lambda q: 13 + 8 * np.abs(np.sin(q.s * 46)) * (q.s > .2) - q.e, lambda q: q.s - .02), (c2, lambda q: q.e - 1 - 13, lambda q: 27 - q.e, lambda q: q.s - .19, lambda q: .90 - q.s), (c2, under(42, .80))], m=20, rings=30)
    # big scales edged in dark red
    for i in range(7):
        for d in (-13, 40):
            s, e = .31 + .076 * i, d - (15 if i % 2 and d < 0 else -15 if i % 2 else 0)
            f.add(b.names[b.seg(s)], scale(b, s, e, w=.010), c3)
    lay(f, b, back_fin(b, [(.42, .06, .02), (.455, .36, .10), (.50, .38, .19), (.55, .30, .24), (.60, .16, .20), (.62, .05, .10)], 7, rows=B3), c1, [band])
    lay(f, b, back_fin(b, [(.66, .05, .02), (.69, .25, .09), (.74, .26, .15), (.79, .17, .16), (.815, .05, .08)], 6, side=-1, rows=B3), c1, [band])
    lay(f, b, tail(b, [(44, .48), (34, .52), (18, .40), (0, .33), (-18, .40), (-34, .52), (-44, .48)], 10, rows=2), c1, seg=2)
    pecs(f, b, .285, -.16, [(-24, .20), (0, .31), (24, .27), (44, .16)], c2, a=(.52, -.82, -.2), n=6, width=.09, rows=1)
    pelvics(f, b, .44, -66, [(-16, .16), (4, .28), (26, .22)], c1, seg=1, n=5, width=.09, rows=1)
    lips(f, b, -.045, -.25, .065, .016, c1, c3, gap=.008)
    p = b.P(.052, b.deg(.052, -.075))
    f.add("Head", fb.both(tube(curve([p * .95, p + V(.05, -.02, -.07), p + V(.075, -.09, -.13)], 5), [.013, .011, .009, .007, .003], 5)), c3)
    f.add("Head", gill(b, .235, .028, w=.014, e0=48, e1=-62), c3)
    eye(f, b, .130, .050, .115, (255, 190, 80), sink=.2, look=(.08, .02))


@fish("Zebra Danio", cam=-64, tilt=12)
def zebra_danio(f):
    # Danio rerio: slim and flat-backed, unbroken blue stripes that run on into the tail and the belly fin
    c1, c2, c3 = (216, 226, 240), (30, 42, 74), (143, 167, 208)
    b = Skin(2.45, [(0, .04), (.08, .11), (.20, .165), (.40, .20), (.60, .175), (.84, .11), (1, .10)], [(0, -.02), (.08, -.115), (.22, -.21), (.40, -.245), (.58, -.205), (.84, -.10), (1, -.095)],
             [(0, .065), (.10, .11), (.28, .145), (.46, .14), (.66, .10), (.84, .055), (1, .018)], nose=(.09, .5), cuts=(.36, .60, .82))
    cen = (52, 25, 0, -24)
    w = lambda s: np.interp(s, [.17, .24, .5, .9, 1], [.5, 6.5, 7.5, 9, 10])
    strp = [(c2, (lambda c: lambda q: w(q.s) - np.abs(q.e - c * (1 + .12 * np.sin(q.s * 3)) + 2))(c), lambda q: q.s - .185) for c in cen]
    skin(f, b, c1, strp + [(c2, lambda q: q.e - 74), ((255, 255, 255), lambda q: -q.e - 48)], m=24, rings=24)
    lay(f, b, back_fin(b, [(.55, .04, .02), (.58, .25, .11), (.63, .24, .17), (.68, .15, .17), (.70, .05, .10)], 7, rows=(0, .8, 1)), c1, [(c2, lambda q: q.v - .80)], seg=2)
    lay(f, b, back_fin(b, [(.52, .05, .02), (.55, .27, .10), (.62, .24, .15), (.71, .17, .16), (.78, .10, .13), (.80, .03, .06)], 9, side=-1, rows=(0, .30, .46, .62, .78, 1)), c1, [(c2, lambda q: .08 - np.abs(q.v - .38)), (c2, lambda q: .08 - np.abs(q.v - .70))])
    lay(f, b, tail(b, [(36, .50), (29, .50), (15, .38), (0, .31), (-15, .38), (-29, .50), (-36, .50)], 11, root=.95, rows=2), c1, [(c2, (lambda c: lambda q: .051 - np.abs(q.u - c))(c)) for c in (.10, .30, .50, .70, .90)], seg=3)
    pecs(f, b, .245, -.12, [(-12, .20), (6, .29), (26, .20)], c1, a=(.50, -.84, -.18), n=5, width=.06, rows=1)
    pelvics(f, b, .42, -66, [(-10, .10), (6, .18), (28, .12)], c1, seg=1, n=4, width=.06, rows=1)
    lips(f, b, .015, -.30, .050, .009, c1, c2, gap=.0045, lower=1.3)
    for q0, q1, q2 in (((.045, -.035), (.05, .02, -.07), (.09, -.05, -.13)), ((.022, -.01), (.05, .06, -.03), (.10, .07, -.09))):
        p = b.P(q0[0], b.deg(q0[0], q0[1]))
        f.add("Head", fb.both(tube(curve([p * V(.9, 1, 1), p + V(*q1), p + V(*q2)], 5), [.009, .008, .007, .005, .003], 4)), c2)
    f.add("Head", gill(b, .185, .024, w=.012, e0=40, e1=-60), c2)
    f.add("Head", spots(b, [(.150, -14, .016, 14)]), c2)
    eye(f, b, .100, .035, .088, (250, 226, 130), sink=.2)


@fish("Mudskipper", cam=-46, tilt=16)
def mudskipper(f):
    # Periophthalmus: periscope eyes, propped up on arm-like fins, the first back fin raised like a sail
    c1, c2, c3 = (122, 107, 74), (201, 185, 138), (59, 48, 32)
    b = Skin(2.5, [(0, .16), (.03, .27), (.09, .38), (.18, .40), (.32, .30), (.55, .15), (.80, .045), (1, .015)], [(0, .0), (.05, -.11), (.14, -.16), (.28, -.18), (.45, -.21), (.65, -.215), (.85, -.175), (1, -.165)],
             [(0, .18), (.05, .265), (.14, .31), (.24, .285), (.42, .205), (.66, .13), (.86, .07), (1, .022)], nose=(.075, .5), cuts=(.40, .70), square=.92, bow=[(0, 0), (.38, 0), (.65, -.05), (.85, 0), (1, .16)])
    sad = [(c3, (lambda c, w: lambda q: 1 - np.abs(q.s - c + .0011 * (q.e - 40)) / w)(c, w), (lambda lo: lambda q: q.e - lo)(lo)) for c, w, lo in ((.30, .026, -2), (.42, .030, -14), (.54, .028, -18), (.66, .027, -22), (.78, .026, -24), (.90, .024, -24))]
    skin(f, b, c1, sad + [(c2, lambda q: -q.e - 24 - 6 * np.sin(q.s * 26))], m=20, rings=30)
    sail = back_fin(b, [(.33, .10, -.02), (.355, .46, .02), (.39, .50, .12), (.43, .40, .20), (.475, .24, .20), (.505, .06, .10)], 8, tilt=24, rows=(0, .56, .72, .88, 1))
    lay(f, b, sail, c1, [((86, 176, 220), lambda q: .08 - np.abs(q.v - .80)), (c3, lambda q: q.v - .56)], seg=1)
    lay(f, b, back_fin(b, [(.57, .04, .02), (.60, .22, .06), (.70, .22, .11), (.80, .18, .15), (.84, .05, .08)], 7, tilt=24, rows=(0, .53, .71, 1)), c2, [(c3, lambda q: .09 - np.abs(q.v - .62))])
    lay(f, b, back_fin(b, [(.60, .03, .02), (.63, .09, .05), (.74, .09, .08), (.83, .03, .05)], 5, side=-1, rows=1), c2)
    lay(f, b, tail(b, [(44, .28), (22, .44), (0, .50), (-20, .46), (-40, .30)], 9, rows=(0, .43, .61, .85, 1)), c2, [(c3, lambda q: .09 - np.abs(q.v - .52)), (c3, lambda q: q.v - .85)], seg=2)
    # arms: a fleshy upper arm, an elbow, and a fan of a hand planted on the mud
    sh, el = V(.26, b.y0 - .275 * b.L, -.06), V(.47, b.y0 - .30 * b.L, -.20)
    arm = tube(curve([sh * V(.8, 1, 1), (sh + el) / 2 + V(0, .015, .02), el], 4), [.115, .108, .096, .075], 7)
    hand = paddle(el + V(-.01, 0, .02), (.45, .22, -.62), (.12, -1, -.05), [(-52, .26), (-28, .34), (0, .37), (28, .35), (54, .27)], 7, .13, tilt=26, rows=1, th=.022, bow=(.05, 0, .05))
    for sg, tag in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tag}", arm if sg > 0 else arm.mirror(), c1)
        lay(f, b, hand if sg > 0 else hand.mirror(), c1, name=f"Fin_pectoral_{tag}")
    pelvics(f, b, .20, -60, [(-20, .16), (0, .22), (24, .18)], c2, a=(.45, .1, -.85), c=(.4, -.9, 0), seg=0, n=5, width=.09, rows=1)
    lips(f, b, .045, -.14, .105, .034, c2, c3, gap=.012, upper=.9, lower=1.0)
    # eyes on turrets on top of the head
    f.add("Head", fb.both(ell((.125, b.y0 - .105 * b.L, .40), (.105, .125, .12), 10, 5)), c1)
    f.add("Head", gill(b, .235, .015, w=.012, e0=20, e1=-44), c3)
    f.add("Head", nostril(b, .035, 50), c3)
    eye(f, b, .1, .3, .122, (214, 160, 70), pos=(.155, b.y0 - .10 * b.L, .475), out=(.80, .42, .30), bulge=.85, pupil=30, deep=True)


@fish("Silver Smelt", cam=-64, tilt=12)
def silver_smelt(f):
    # Osmerus: a needle of a fish, big underslung mouth, mirror-bright side band, small fatty fin before the forked tail
    c1, c2, c3 = (178, 194, 212), (255, 255, 255), (90, 112, 144)  # c1 a little darker, so that the mirror band shines
    b = Skin(2.85, [(0, .035), (.10, .10), (.24, .155), (.44, .175), (.66, .145), (.88, .075), (1, .07)], [(0, -.02), (.09, -.105), (.24, -.17), (.44, -.185), (.66, -.14), (.88, -.07), (1, -.065)],
             [(0, .045), (.10, .085), (.26, .125), (.44, .13), (.66, .10), (.88, .045), (1, .016)], nose=(.13, .6), cuts=(.32, .56, .80), bow=[(0, 0), (.34, 0), (.6, -.045), (.82, -.01), (1, .11)])
    skin(f, b, c1, [(c3, lambda q: q.e - 30 - 3 * np.sin(q.s * 22), lambda q: q.s - .01), (c2, lambda q: 17 * np.minimum((q.s - .195) / .07, 1) - np.abs(q.e - 1), lambda q: q.s - .205), (c2, lambda q: -q.e - 46)], m=18, rings=26)
    lay(f, b, back_fin(b, [(.44, .03, .02), (.47, .32, .15), (.52, .25, .21), (.565, .11, .16), (.585, .03, .08)], 7, rows=1), c3, seg=2)
    lay(f, b, back_fin(b, [(.835, .02, .02), (.85, .09, .09), (.868, .07, .12), (.88, .01, .06)], 3, sink=.015, tilt=8, rows=1), c3)
    lay(f, b, back_fin(b, [(.65, .03, .02), (.675, .23, .10), (.74, .11, .10), (.82, .06, .09), (.84, .02, .04)], 7, side=-1, rows=1), c1)
    lay(f, b, tail(b, [(42, .68), (34, .60), (17, .31), (0, .19), (-17, .31), (-34, .60), (-42, .68)], 10, root=.95, rows=(0, .4, .78, 1)), c1, [(c3, lambda q: q.v - .78)], seg=3)
    pecs(f, b, .235, -.115, [(-10, .28), (8, .40), (28, .26)], c1, a=(.40, -.90, -.20), n=5, width=.06, rows=1)
    pelvics(f, b, .48, -62, [(-10, .14), (6, .22), (28, .15)], c1, seg=1, n=4, width=.06, rows=1)
    lips(f, b, .012, -.22, .125, .009, c1, c3, gap=.0045, upper=.7, lower=1.5)
    # dusky freckles between the back and the band, rows of scales under it
    for i in range(13):
        s = .235 + .054 * i
        f.add(b.names[b.seg(s)], spots(b, [(s, 24.5 + 2 * (i % 2), .0058, 3.8)], n=6), c3)
    for i in range(9):
        s = .25 + .066 * i
        f.add(b.names[b.seg(s)], scale(b, s, -28, .010, 10, .009), c2)
    f.add("Head", on_skin(b, [(.140, 10), (.158, -12), (.142, -38)], [.002, .006, .008, .006, .002], 5, off=.008), c3)
    f.add("Head", gill(b, .185, .018, w=.012, e0=34, e1=-64), c3)
    eye(f, b, .100, .030, .090, (240, 240, 226), sink=.2)


@fish("Lemon Tetra", cam=-62, tilt=10)
def lemon_tetra(f):
    # Hyphessobrycon pulchripinnis: a little lemon-yellow diamond with a blood-red eye and a long black-edged belly fin
    c1, c2, c3 = (255, 240, 96), (255, 255, 255), (240, 160, 32)
    black = (36, 32, 30)
    b = Skin(1.85, [(0, -.02), (.08, .13), (.22, .31), (.40, .43), (.54, .40), (.76, .22), (.90, .135), (1, .125)], [(0, -.10), (.08, -.21), (.24, -.38), (.42, -.47), (.56, -.42), (.78, -.19), (.90, -.125), (1, -.12)],
             [(0, .08), (.10, .13), (.28, .185), (.46, .175), (.68, .11), (.88, .055), (1, .02)], nose=(.10, .52), cuts=(.44, .74))
    skin(f, b, c1, [(c2, lambda q: 5.5 - np.abs(q.e - 9 + 10 * (q.s - .5)), lambda q: q.s - .28, lambda q: .735 - q.s), (c2, under(38, .52)), (c3, lambda q: q.e - 50, lambda q: q.s - .03)], m=20, rings=24)
    lay(f, b, back_fin(b, [(.44, .05, .02), (.475, .44, .12), (.52, .38, .22), (.565, .22, .22), (.59, .06, .12)], 7, rows=(0, .52, .88, 1)), c1, [(black, lambda q: q.v - .52, lambda q: .88 - q.v)], seg=1)
    lay(f, b, back_fin(b, [(.50, .05, .02), (.53, .36, .10), (.60, .27, .13), (.70, .22, .15), (.80, .18, .15), (.86, .13, .12), (.875, .03, .06)], 11, side=-1, rows=(0, .8, 1)), c1, [(black, lambda q: q.v - .80)])
    lay(f, b, tail(b, [(44, .50), (35, .48), (18, .33), (0, .26), (-18, .33), (-35, .48), (-44, .50)], 10, rows=(0, .5, .9, 1)), c1, [(black, lambda q: q.v - .90)], seg=2)
    lay(f, b, back_fin(b, [(.84, .02, .02), (.855, .075, .07), (.872, .06, .09), (.885, .01, .04)], 3, sink=.015, tilt=8, rows=1), c3, seg=2)
    pecs(f, b, .285, -.19, [(-22, .17), (2, .27), (26, .19)], c1, a=(.50, -.84, -.2), n=5, width=.07, rows=1)
    pelvics(f, b, .43, -74, [(-12, .15), (6, .28), (26, .18)], c1, layers=[(black, lambda q: q.v - .70)], seg=1, n=4, width=.08, rows=(0, .7, 1))
    lips(f, b, -.075, -.40, .055, .013, c1, c3, gap=.006, lower=1.2)
    f.add("Head", gill(b, .235, .028, w=.013, e0=30, e1=-62), c3)
    eye(f, b, .130, .055, .122, (255, 226, 120), iris2=(226, 24, 30), split=lambda x, y: y + .10, sink=.15)


@fish("Kelp Perch", cam=-60, tilt=12)
def kelp_perch(f):
    # Brachyistius frenatus: a copper surfperch with a sharp upturned snout, big scales, pale flecks, spiny back fin
    c1, c2, c3 = (138, 106, 48), (194, 160, 96), (63, 90, 32)
    b = Skin(2.1, [(0, .02), (.08, .11), (.20, .27), (.36, .44), (.50, .46), (.70, .31), (.88, .15), (1, .14)], [(0, -.05), (.08, -.16), (.22, -.31), (.40, -.43), (.54, -.43), (.74, -.27), (.88, -.14), (1, -.135)],
             [(0, .065), (.10, .14), (.28, .215), (.48, .21), (.70, .135), (.88, .07), (1, .022)], nose=(.085, .58), cuts=(.42, .72))
    bar = lambda q: np.sin((q.s + .0006 * q.e) * TAU / .145 + 1.0) - .52 - .012 * np.maximum(-q.e, 0)
    skin(f, b, c1, [(c2, under(24, 1.06)), (c3, bar, lambda q: q.s - .28, lambda q: q.e + 22), (c3, lambda q: q.e - 60)], m=20, rings=28)
    for i in range(8):
        for e in (-6, 14, 34):
            s = .32 + .073 * i + .012 * (e == 14)
            f.add(b.names[b.seg(s)], spots(b, [(s, e + (4 if i % 2 else 0), .0085, 5.5)], n=5), c2)
    lay(f, b, back_fin(b, [(.31, .05, .02), (.35, .20, .06), (.42, .29, .10), (.48, .31, .13), (.54, .26, .13), (.60, .27, .16), (.68, .22, .19), (.75, .12, .16), (.775, .03, .07)], 13, rows=(0, .8, 1), notch=.88, tilt=24), c1, [(c3, lambda q: q.v - .80)])
    lay(f, b, back_fin(b, [(.56, .05, .02), (.59, .20, .07), (.66, .20, .12), (.75, .15, .14), (.80, .03, .06)], 8, side=-1, rows=(0, .76, 1)), c1, [(c3, lambda q: q.v - .76)])
    lay(f, b, tail(b, [(42, .52), (34, .50), (18, .36), (0, .30), (-18, .36), (-34, .50), (-42, .52)], 10, rows=(0, .45, .84, 1)), c1, [(c3, lambda q: q.v - .84)], seg=2)
    pecs(f, b, .295, -.10, [(-30, .22), (-8, .38), (14, .38), (38, .24)], c2, a=(.56, -.80, -.06), n=7, width=.12, rows=1)
    pelvics(f, b, .35, -74, [(-14, .15), (4, .28), (26, .19)], c1, seg=0, n=5, width=.09, rows=1)
    lips(f, b, .000, -.42, .060, .014, c2, c3, gap=.006, lower=1.4)
    f.add("Head", gill(b, .235, .032, w=.015, e0=48, e1=-60), c3)
    eye(f, b, .130, .060, .118, (236, 170, 70), sink=.2)


@fish("Coral Chromis", cam=-60, tilt=10)
def coral_chromis(f):
    # Chromis viridis: a sea-green oval that shimmers, with a deep swallow tail; the fins blush coral pink
    c1, c2, c3 = (64, 208, 160), (160, 255, 224), (255, 112, 160)
    deep = (20, 140, 130)
    b = Skin(1.8, [(0, .0), (.07, .14), (.20, .33), (.38, .475), (.54, .46), (.74, .285), (.90, .15), (1, .14)], [(0, -.06), (.07, -.18), (.20, -.35), (.38, -.47), (.54, -.45), (.74, -.27), (.90, -.14), (1, -.13)],
             [(0, .09), (.10, .17), (.28, .245), (.48, .235), (.70, .15), (.88, .075), (1, .022)], nose=(.11, .5), cuts=(.42, .72))
    skin(f, b, c1, [(c2, under(22, 1.02, -4, 16)), (deep, lambda q: q.e - 54)], m=22, rings=24)
    # shimmering lines under the eye and rows of bright scales
    f.add("Head", on_skin(b, [(.03, 2), (.075, -14), (.14, -20), (.21, -12)], [.003, .009, .010, .008, .002], 5), c2)
    for i in range(6):
        for d in (-2, 22):
            s, e = .32 + .080 * i, d + (12 if i % 2 else 0)
            f.add(b.names[b.seg(s)], scale(b, s, e), c2)
    lay(f, b, back_fin(b, [(.27, .05, .02), (.31, .15, .06), (.42, .21, .10), (.54, .21, .13), (.62, .30, .20), (.70, .32, .36), (.75, .14, .28), (.78, .03, .08)], 12, rows=(0, .55, 1), notch=.92), c1, [(c3, lambda q: q.v - .55)])
    lay(f, b, back_fin(b, [(.52, .05, .02), (.56, .20, .08), (.64, .30, .22), (.71, .26, .34), (.76, .10, .20), (.78, .03, .06)], 8, side=-1, rows=(0, .55, 1)), c1, [(c3, lambda q: q.v - .55)])
    lay(f, b, tail(b, [(33, .98), (29, .78), (18, .44), (0, .26), (-18, .44), (-29, .78), (-33, .98)], 11, root=.95, rows=(0, .4, .74, 1), curl=.16), c1, [(c3, lambda q: q.u - .86), (c3, lambda q: .14 - q.u), (c3, lambda q: q.v - .74)], seg=2)
    pecs(f, b, .295, -.06, [(-34, .22), (-10, .38), (14, .36), (40, .22)], c2, a=(.58, -.80, .0), n=7, width=.12, rows=1, mat="t20")
    pelvics(f, b, .34, -74, [(-14, .15), (2, .40), (24, .20)], c3, seg=0, n=5, width=.09, rows=1)
    lips(f, b, -.045, -.25, .045, .014, c2, deep, gap=.006)
    f.add("Head", gill(b, .245, .030, w=.014, e0=44, e1=-58), deep)
    eye(f, b, .140, .070, .118, (200, 240, 120), sink=.2)


# =============================================================================== output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        LOD[0] = 1.0
        f = Fish(nm, **kw)
        fn(f)
        used = sum(len(g.f) for gs in f.parts.values() for g in gs)
        f.used = used
        settle(f, f.whole, target=max(MAXTRIS - 15 - used, 500), tol=1.0)
        f.done()
        f.parts = {n: clean(g) for n, g in f.parts.items()}
        out.append(f)
    return out


def swim(f, phase, amp=0.89, turn=0.0):
    """poses the parts the way src/client/Animator.luau does for the gaits "fish" and "eel" (and its side fins)"""
    A = {"c": {}, "h": {}}
    for nm, g in f.parts.items():
        lo, hi = g.v.min(0), g.v.max(0)
        A["c"][nm], A["h"][nm] = (lo + hi) / 2, (hi - lo) / 2
    seg = lambda nm: int(nm.split("__")[0].split("_")[1]) if nm.startswith("Spine") else None

    def box(nms):
        vol = {n: np.prod(A["h"][n]) for n in nms}
        nms = [n for n in nms if vol[n] >= 0.4 * max(vol.values())]
        lo, hi = np.min([A["c"][n] - A["h"][n] for n in nms], 0), np.max([A["c"][n] + A["h"][n] for n in nms], 0)
        return (lo + hi) / 2, (hi - lo) / 2
    n = 1 + max(seg(nm) for nm in f.parts if seg(nm) is not None)
    bx = [box([nm for nm in f.parts if nm.startswith("Head__")])] + [box([nm for nm in f.parts if seg(nm) == k]) for k in range(n)]
    meet = lambda a, b: (np.maximum(a[0] - a[1], b[0] - b[1]) + np.minimum(a[0] + a[1], b[0] + b[1])) / 2
    J = [meet(bx[k], bx[k + 1]) for k in range(n)]
    last = bx[-1]
    J.append(np.clip(last[0] * 2 - J[-1], last[0] - last[1], last[0] + last[1]))
    J.insert(0, V(J[0][0], bx[0][0][1] + bx[0][1][1], J[0][2]))
    N = len(J) - 1
    ln = [np.linalg.norm(J[i + 1] - J[i]) for i in range(N)]
    L = sum(ln)
    g = dict(k=8.2, a0=.02, a1=-.015, a2=.09) if n >= 7 else dict(k=5, a0=.024, a1=-.09, a2=.2)
    size = max(np.max([A["c"][q] + A["h"][q] for q in f.parts], 0) - np.min([A["c"][q] - A["h"][q] for q in f.parts], 0))
    s, amps, lags, bends = 0, [], [], []
    for i in range(N + 1):
        amps.append((g["a0"] + (g["a1"] + g["a2"] * s) * s) * L), lags.append(g["k"] * s)
        if i < N:
            bends.append(.35 - s - ln[i] / L / 2)
            s += ln[i] / L
    # Roblox x, y, z = Blender x, z, -y; a yaw about Roblox y is a yaw about Blender z
    rot = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    P = J[0] + V(amps[0] * amp * math.sin(phase), 0, 0)
    y0, ly, B = amps[0] * amp * math.sin(phase), 0, []
    for i in range(N):
        y1 = amps[i + 1] * amp * math.sin(phase - lags[i + 1])
        yaw = math.atan((y1 - y0) / ln[i]) + turn * bends[i]
        y0 = y1
        M = rot(yaw)
        if i:
            tuck = min(bx[i - 1][1][0], bx[i][1][0]) * .75
            d = yaw - ly
            P = P - M @ unit(J[i + 1] - J[i]) * tuck * d * d / (abs(d) + .05)
        ly = yaw
        B.append((M, P - M @ J[i]))
        P = M @ J[i + 1] + B[-1][1]
    out = Fish(f.name, f.view, f.cam, f.tilt)
    for nm, q in f.parts.items():
        k = 0 if seg(nm) is None else seg(nm) + 1
        M, t = B[k]
        v, nn = q.v, q.n
        if nm.startswith("Fin_pectoral"):
            c, h = A["c"][nm], A["h"][nm]
            one = abs(c[0]) <= h[0] * .5
            a = .28 * math.sin(phase) if one else .3 * math.sin(phase)
            piv = c + V(0, h[1] * .7, 0) if one else c + V(-np.sign(c[0]) * h[0], h[1] * .6, 0)
            Rm = R("x", math.degrees(a))[:3, :3] if one else R("y", -math.degrees(a) * np.sign(c[0]))[:3, :3]
            v, nn = (v - piv) @ Rm.T + piv, nn @ Rm.T
        out.parts[nm] = Geo(v @ M.T + t, nn @ M.T, q.f)
    return out


def picked():
    names = list(ALL)
    if arg("only"):
        want = arg("only").split(",")
        names = [n for n in names if n in want or n.replace(" ", "") in want]
    return names


VIEWS = {"s": (-90, 3), "f": (-6, 6), "t": (-70, 62), "b": (-135, 22), "q": (-40, 14)}


def tiles():
    import bpy
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (400, 300) if quick else (640, 480), 10 if quick else 32)
    bpy.context.scene.cycles.transparent_max_bounces = 16
    views = (arg("views") or "a").split("+")
    ph = arg("pose")
    for f in build(picked()):
        t0 = time.time()
        n, tr, lo, hi = stats(f)
        for v in views:
            q = swim(f, float(ph or 1.0), 1.1, .4) if ph or v == "p" else f
            objs = fc.to_scene(bpy, q)
            pts = np.concatenate([g.v for g in q.parts.values()])
            az, ti = (f.cam, f.tilt) if v == "a" else (-48, 48) if v == "p" else VIEWS.get(v, (f.cam, f.tilt))
            if v == "h":  # the head from close by
                front = pts[:, 1].max()
                pts = pts[(pts[:, 1] > front - (hi[1] - lo[1]) * .36) & (np.abs(pts[:, 2]) < .5)]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}{'' if v == 'a' else '_' + v}.png")
            bpy.ops.render.render(write_still=True)
            for o in objs:
                bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s" + ("   <<<<<< OVER" if n > MAXPARTS or tr > MAXTRIS else ""))


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        assert n <= MAXPARTS and tr <= MAXTRIS, (f.name, n, tr)
        fc.to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            tok = token(nm)
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok,
                         "material": {"n": "Neon"}.get(tok, "SmoothPlastic"), "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0,
                         "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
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
    for a, b in (("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8a.py (export). Puts the 16 rebuilt small ocean fish into the game."),
                 ("-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.", f"-- Run in Studio (Edit) after inserting the uploaded {NAME}.glb as ServerStorage.{NAME}Import."),
                 ("FishBatch4", NAME), ("Import fish batch 4", "Import fish batch 8a"),
                 ('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')):
        assert a in lua, a
        lua = lua.replace(a, b)
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def sheet():
    """puts the finished tiles together, 4 x 4 (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    w, h, top = 480, 360, 64
    W, H = w * 4, (h + top) * 4
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[86, 178, 214]]]) * (1 - t) + np.array([[[28, 100, 158]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(ALL):
        x, y = i % 4 * w, i // 4 * (h + top)
        a = Image.open(os.path.join(TILES, n.replace(" ", "") + ".png")).convert("RGBA").resize((w - 24, h - 18), Image.LANCZOS)
        im.alpha_composite(a, (x + 12, y + top + 2))
        d.text((x + w / 2, y + 24), n, font=font(26), fill="white", anchor="mm", stroke_width=2, stroke_fill=(10, 40, 66))
        d.text((x + w / 2, y + 50), RARITY[n], font=font(16), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(10, 40, 66))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    for mode in ("export", "tiles", "sheet"):  # "export tiles" does both in one run
        if mode in sys.argv[1:]:
            globals()[mode]()
