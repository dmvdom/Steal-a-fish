"""New alien fish: 17 sculpted by hand from nothing. Everything is drawn in cells (1 unit = 1 voxel at the normal detail),
nose at +y, up at +z, x sideways; mostly only the side x >= 0 is drawn and `g.mirror()` copies it over."""
import math

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

import voxfish as vf

INK = "1A1626"
Y, Z, X = (0, 1, 0), (0, 0, 1), (1, 0, 0)


# ------------------------------------------------------------------------------------------------ helpers
def C(g):
    if not hasattr(g, "_c"):
        g._c = g.centres()
        g._q = np.stack(g._c, -1)
    return g._c


def rgb(s):
    return vf.hexrgb(s).astype(float)


def ramp(stops, t):
    """colours (n x 3) at t = 0 .. 1 along the stops"""
    c = np.array([vf.oklab(rgb(s)) for s in stops])
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    return vf.rgb(c[i] + (c[i + 1] - c[i]) * (t - i)[:, None])


def step(stops, t):
    """the same in hard steps"""
    c = np.array([rgb(s) for s in stops])
    return c[np.clip((t * len(stops)).astype(int), 0, len(stops) - 1)]


class Body:
    """a rounded body along y: rows (y, half width, low z, high z)"""

    def __init__(self, rows, nose=0.0, tail=0.0, straight=False):
        r = np.array(sorted(rows), float)
        f = (lambda a: (lambda y: np.interp(y, r[:, 0], a))) if straight else (lambda a: PchipInterpolator(r[:, 0], a))
        self.y0, self.y1 = r[0, 0], r[-1, 0]
        self.w, self.lo, self.hi = f(r[:, 1]), f(r[:, 2]), f(r[:, 3])
        self.nose, self.tail = nose, tail

    def cut(self, y):
        k = np.ones_like(y)
        for end, r, s in ((self.y1, self.nose, 1), (self.y0, self.tail, -1)):
            if r:
                d = (end - y) * s
                k = np.where(d < r, np.sqrt(np.clip(1 - ((r - d) / r) ** 2, 0, 1)), k)
        return k

    def fill(self, g, piece, col, p=2.0, grow=0.0, over=True, y=None, **kw):
        """returns mask, v = -1 at the belly .. 1 on the back"""
        X, Y, Z = C(g)
        yy = np.clip(Y, self.y0, self.y1)
        k = self.cut(yy)
        w, lo, hi = self.w(yy) * k + grow, self.lo(yy), self.hi(yy)
        mid, hh = (lo + hi) / 2, (hi - lo) / 2 * k + grow
        w, hh = np.maximum(w, 1e-6), np.maximum(hh, 1e-6)
        v = (Z - mid) / hh
        m = (np.abs(X / w) ** p + np.abs(v) ** p <= 1) & (Y >= self.y0) & (Y <= self.y1)
        if y:
            m &= (Y >= y[0]) & (Y <= y[1])
        return g._put(m, piece, col, over, **kw), v


def curve(pts, n=160):
    """a smooth line through the points, evenly spaced"""
    p = np.asarray(pts, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = PchipInterpolator(d, p)(np.linspace(0, d[-1], n * 4))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, q[:, k]) for k in range(q.shape[1])], 1)


def worm(g, pts, r, piece, col, over=True, flat=(1, 1, 1), n=160, **kw):
    """a tube along a smooth line. r: radii from start to end. piece: a name, or a list (cut in even parts).
    col: a colour or a list (ramp along it). Returns mask, t (0..1 along it), up (height over its middle line)"""
    C(g)
    w = np.asarray(flat, float)
    line = curve(pts, n)
    r = np.atleast_1d(np.asarray(r, float))
    rr = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r) if len(r) > 1 else np.full(n, r[0])
    rr = np.maximum(rr, 0.52 * g.h)
    lo, hi = line.min(0) - rr.max() - g.h, line.max(0) + rr.max() + g.h
    box = ((g._q >= lo) & (g._q <= hi)).all(-1)
    ids = np.argwhere(box)
    q = g._q[box]
    d, i = cKDTree(line * w).query(q * w, k=min(6, n))
    best = np.argmin(d - rr[i], 1)
    a = np.arange(len(q))
    d, i = d[a, best], i[a, best]
    ok = d <= rr[i]
    ids, i, q = ids[ok], i[ok], q[ok]
    m = np.zeros(g.shape, bool)
    t = np.zeros(g.shape)
    up = np.zeros(g.shape)
    u = tuple(ids.T)
    m[u], t[u], up[u] = True, i / (n - 1), (q[:, 2] - line[i, 2]) / rr[i]
    if not over:
        m &= g.id == 0
    names = [piece] if isinstance(piece, str) else piece
    for k, nm in enumerate(names):
        g.fill(m & (np.minimum((t * len(names)).astype(int), len(names) - 1) == k), nm, **kw)
    g.col[m] = rgb(col) if isinstance(col, str) else ramp(col, t[m])
    return m, t, up


def inside(o, a, b):
    m = np.zeros(a.shape, bool)
    for (a1, b1), (a2, b2) in zip(o, np.roll(o, -1, 0)):
        if b1 != b2:
            m ^= ((b1 > b) != (b2 > b)) & (a < (a2 - a1) * (b - b1) / (b2 - b1) + a1)
    return m


def edge(o, a, b):
    d = np.full(a.shape, 9e9)
    for p, q in zip(o, np.roll(o, -1, 0)):
        e = q - p
        t = np.clip(((a - p[0]) * e[0] + (b - p[1]) * e[1]) / max(e @ e, 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(a - p[0] - t * e[0], b - p[1] - t * e[1]))
    return d


def rounded(o, k=6):
    """closed smooth outline through the points"""
    p = np.asarray(o, float)
    out = []
    for i in range(len(p)):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for t in np.arange(k) / k:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def fin(g, o, U, V, pts, piece, col, rim=None, ray=None, rays=5, thick=1, smooth=True, over=False, rimw=1.15, skip=0.3, **kw):
    """a flat fin standing anywhere: o = where it grows, U and V = its two directions, pts = outline in (u, v).
    rim = colour of its outer edge, ray = colour of lines fanning out from o; col may be a list (from o outward)"""
    C(g)
    U = np.asarray(U, float) / np.linalg.norm(U)
    V = np.asarray(V, float) - (np.asarray(V, float) @ U) * U
    V /= np.linalg.norm(V)
    N = np.cross(U, V)
    q = g._q - np.asarray(o, float)
    a, b, n = q @ U, q @ V, q @ N
    line = rounded(pts) if smooth else np.asarray(pts, float)
    m = inside(line, a, b) & (np.abs(n) <= 0.5 * thick * g.h * np.abs(N).sum() + 1e-9)
    if not over:
        m &= g.id == 0
    if isinstance(piece, str):
        g.fill(m, piece, **kw)
    far = np.hypot(a, b)
    big = np.hypot(line[:, 0], line[:, 1]).max()
    g.col[m] = rgb(col) if isinstance(col, str) else ramp(col, far[m] / big)
    if ray:
        an = np.arctan2(b, a)
        la = np.arctan2(line[:, 1], line[:, 0])[np.hypot(line[:, 0], line[:, 1]) > 0.4 * big]
        k = (an - la.min()) / max(np.ptp(la), 1e-6) * rays
        g.col[m & (k % 1 < 0.38) & (far > 0.12 * big)] = rgb(ray)
    if rim:
        g.col[m & (edge(line, a, b) < rimw * g.h) & (far > skip * big)] = rgb(rim)
    return m


def ring(g, c, axis, R, r, piece, col, over=True, **kw):
    """a hoop of radius R round `axis`, r thick (r may be (out, along))"""
    C(g)
    A = np.asarray(axis, float) / np.linalg.norm(axis)
    q = g._q - np.asarray(c, float)
    al = q @ A
    d = np.linalg.norm(q - al[..., None] * A, axis=-1)
    r = np.broadcast_to(np.asarray(r, float), 2)
    r = np.maximum(r, 0.55 * g.h)
    return g._put(((d - R) / r[0]) ** 2 + (al / r[1]) ** 2 <= 1, piece, col, over, **kw)


def dab(g, m, col, **kw):
    """colour what is already there; what glowed stops glowing, unless mat says so"""
    if col is not None and "mat" not in kw:
        g.mat[m & (g.id > 0) & (g.mat == 1)] = 0
    g.fill(m & (g.id > 0), col=col, **kw)


def smile(g, y0, y1, z, up, col=INK, wide=0.55, bend=2.0, piece=None):
    """a mouth line round the front of the head: height z at the nose (y1), rising by `up` to its corners at y0"""
    X, Y, Z = C(g)
    t = np.clip((y1 - Y) / (y1 - y0), 0, 1.0)
    m = g.skin() & g.pick("^(Head|Mouth|Body)$") & (Y >= y0) & (np.abs(Z - z - up * t ** bend) <= wide * g.h)
    g.fill(m, piece, col=col, flat=True)
    return m


def decal(g, art, axis, sign, at, pal, piece=None, lift=0, on=None, flat=True, mat=None):
    """pixel art on the skin, seen along an axis. at = (a, b) middle: axis 0 -> (y, z), 1 -> (x, z), 2 -> (x, y).
    On a side the left of the art is the nose; on top the upper row is the nose. lift = cells it stands out"""
    a, b = [k for k in range(3) if k != axis]
    rows = art.strip("\n").split("\n")
    H, W = len(rows), max(map(len, rows))
    p = [0, 0, 0]
    p[a], p[b] = at
    q = g.at(*p)
    solid = g.id > 0 if on is None else g.pick(on)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch not in pal:
                continue
            i, j = q[a] - (c - (W - 1) // 2), q[b] + ((H - 1) // 2 - r)
            if not (0 <= i < g.shape[a] and 0 <= j < g.shape[b]):
                continue
            idx = [0, 0, 0]
            idx[a], idx[b] = i, j
            idx[axis] = slice(None)
            col = np.nonzero(solid[tuple(idx)])[0]
            if not len(col):
                continue
            k = col.max() if sign > 0 else col.min()
            for s in range(lift + 1):
                idx[axis] = k + s * sign
                u = tuple(idx)
                if g.id[u] == 0:
                    idx[axis] = k
                    g.id[u] = g.id[tuple(idx)]
                if piece:
                    g.id[u] = g.piece(piece)
                g.col[u], g.flat[u] = rgb(pal[ch]), flat
                if mat is not None:
                    g.mat[u] = mat


def parts(g, limb, joints, head="Head"):
    """names the pieces "Body..." after the joint they are in: in front of joints[0] = head, then limb_0, limb_1 ..."""
    _, Y, _ = C(g)
    k = np.zeros(g.shape, int)
    for j in sorted(joints, reverse=True):
        k += Y < j
    for q in [i for i, n in enumerate(g.names) if n.startswith("Body")]:
        rest = g.names[q][4:]
        for s in np.unique(k[g.id == q]):
            g.id[(g.id == q) & (k == s)] = g.piece((head if s == 0 else f"{limb}_{s - 1}") + rest)


def crumbs(g, most=6):
    """takes away bits that hang on nothing"""
    from scipy import ndimage as nd
    lab, k = nd.label(g.id > 0, np.ones((3, 3, 3)))
    for i, s in enumerate(nd.sum(np.ones(g.shape), lab, range(1, k + 1))):
        if s <= most:
            g.clear(lab == i + 1)


def front_skin(g):
    """the foremost solid cell of every line along y"""
    s = g.id > 0
    ahead = np.cumsum(s[:, ::-1], 1)[:, ::-1]
    return s & (ahead == 1)


def side_skin(g):
    """the outermost solid cell of every line along x, on the side x >= 0"""
    s = g.id > 0
    ahead = np.cumsum(s[::-1], 0)[::-1]
    X, _, _ = C(g)
    return s & (ahead == 1) & (X > 0)


def star(g, c, r, axis, thick, piece, col, edgecol=None, points=5, inner=0.45, turn=0.0, **kw):
    """a flat star that faces along `axis`"""
    X = C(g)
    a, b = [k for k in range(3) if k != axis]
    o = []
    for k in range(points * 2):
        q = math.pi * k / points + turn
        s = r if k % 2 == 0 else r * inner
        o.append((math.sin(q) * s, math.cos(q) * s))
    o = np.array(o)
    u, v = X[a] - c[a], X[b] - c[b]
    m = inside(o, u, v) & (np.abs(X[axis] - c[axis]) <= max(thick / 2, 0.5 * g.h))
    g.fill(m, piece, col, **kw)
    if edgecol:
        g.fill(m & (edge(o, u, v) < 0.9 * g.h), piece, edgecol, **kw)
    return m


def upper_skin(g):
    """the highest solid cell of every (x, y) column"""
    s = g.id > 0
    above = np.cumsum(s[:, :, ::-1], 2)[:, :, ::-1]
    return s & (above == 1)


def upfin(g, y, z, pts, piece, col, **kw):
    """a fin standing in the middle, pts in (y, z) from (y, z)"""
    return fin(g, (0, y, z), Y, Z, pts, piece, col, **kw)


def lathe(g, keys, c, piece, col, p=2.0, over=True, **kw):
    """a round thing standing up: keys = [(z, radius), ...], c = (x, y) of its middle"""
    x, y, z = C(g)
    k = np.array(sorted(keys), float)
    r = np.interp(z, k[:, 0], k[:, 1])
    m = (z >= k[0, 0]) & (z <= k[-1, 0]) & (np.abs(x - c[0]) ** p + np.abs(y - c[1]) ** p <= np.maximum(r, 0.5 * g.h) ** p)
    return g._put(m, piece, col, over, **kw)


def side_eyes(y, z, x):
    return [((x, y, z), 1, (1, 0, 0)), ((-x, y, z), 1, (-1, 0, 0))]


def front_eyes(x, y, z):
    return [((x, y, z), 1, (0, 1, 0)), ((-x, y, z), 1, (0, 1, 0))]


def eye(at, r, iris, **kw):
    """r = half width in voxels. Good ones: 2.9, 3.35, 3.85, 4.6"""
    return {"at": at, "size": 1, "min": r, "max": r, "white": "FFFFFF", "iris": iris, "bulge": 3, **kw}


def small(g, to=5.0):
    """to the size of the other fish (a few units)"""
    ids = np.argwhere(g.id > 0)
    k = to / ((np.ptp(ids, 0).max() + 1) * g.h)
    g.h, g.lo = g.h * k, g.lo * k


def cells(view, lo, hi, paint, eye=False, last=None, res=None, least=4, **kw):
    def end(g):
        if last:
            last(g)
        crumbs(g, least)
        small(g)
    return {"blank": (view, lo, hi), "res": res or max(b - a for a, b in zip(lo, hi)), "paint": paint, "eye": eye, "last": end, **kw}


SOFT = {"scales": 0, "grain": 0.5, "dither": 0.6}
CLEAN = {"scales": 0, "grain": 0.15, "dither": 0.3, "rays": 0.6}
TWEAKS = {}


# ------------------------------------------------------------------------------------------------ Mooncheese Minnow
def mooncheese(g):
    x, y, z = C(g)
    ax = np.abs(x)
    t = np.clip((y + 13) / 33, 0, 1)  # 0 at the rind, 1 at the nose
    top, bot, w = 14.5 - 13.0 * t, -11 + 4 * t, 10 - 6.4 * t
    end = -13 - 4 * (1 - (ax / 12) ** 2)  # the rind end is round
    body = (y >= end) & (y <= 20.5) & (z <= top) & (z >= bot) & (ax <= w + 0.2)
    g.fill(body, "Body", "FFD84A")
    v = (z - bot) / (top - bot)
    g.fill(body & (v < 0.34), col="FFEA94")
    g.fill(body & (v > 0.66), col="FFC62E")
    rind = body & ((z > top - 2.2) | (y < end + 3) | (y < -13))
    g.fill(rind, col="E8942A")
    g.fill(body & (z > top - 1.1) & (ax < w - 1.5), col="F6AC44")
    g.fill(body & (y < -13) & (z < top - 5) & (np.floor(z) % 5 == 0), col="CC7A1C")
    # holes: one goes right through, the others are bites
    for a, b, r, deep in ((-5.5, 1.5, 4.3, 99), (-8.5, -7.0, 2.2, 2.6), (0.5, -7.2, 1.5, 2.2), (12.0, 3.0, 1.0, 1.6)):
        d = np.hypot(y - a, z - b)
        hole = body & (d <= r) & (ax > w - deep)
        g.clear(hole)
        s = g.id > 0
        g.fill(s & body & (d <= r + 1.3) & (d > r) & (ax < w - 0.9) | s & body & (d <= r) , col="D98A1E")
        g.fill(side_skin(g) & body & (d <= r + 1.25) & (d > r) & (z < b), col="FFFBE0")
        g.fill(side_skin(g) & body & (d <= r + 1.0) & (d > r) & (z > b), col="F0B43C")
    d = np.hypot(ax - 3.5, y + 9.5)
    g.clear(body & (d < 1.9) & (z > top - 1.6))
    g.fill(body & (d < 1.9) & (z > top - 2.8), col="B86A14")
    smile(g, 14.4, 20.6, -4.4, 2.6, col="8A4A10", bend=2.6)
    g.fill(side_skin(g) & (np.abs(y - 10.2) < 1.6) & (np.abs(z + 6.4) < 1.05), col="FF9E7A", flat=True)
    upfin(g, -4, 9, [(5, -1), (2, 5), (-3, 8), (-5, 6.5), (-5.5, 0)], "Body_fin", "FFCF40", rim="E8942A", ray="F0B43C", rays=5)
    upfin(g, -15.5, 0, [(1, 2), (-4, 6.5), (-8, 8), (-6.8, 3), (-6, 0), (-6.8, -3), (-8, -7.5), (-4, -6), (1, -2)], "Body_tail", "FFCF40", rim="E8942A", ray="F0B43C", rays=7)
    fin(g, (6, 0.5, -4), (0.35, -1, -0.45), (0, -0.4, 1), [(-1, 2), (3, 3.6), (7, 2), (7.4, -1.5), (3.6, -3.2), (-1, -2)], "Fin_pectoral_L", "FFCF40", rim="E8942A")
    parts(g, "Spine1", [3, -5, -13.4])
    g.mirror()


TWEAKS["Mooncheese Minnow"] = cells("side", (-12, -24, -13), (12, 21, 18), mooncheese, eye(side_eyes(7.6, -1.3, 5.5), 3.85, "4A9BE8", lid=0.25), tones=SOFT)


# ------------------------------------------------------------------------------------------------ Spudnik
def spudnik(g):
    x, y, z = C(g)
    # a lumpy ball
    a, b = np.arctan2(z, x), y / 13
    bump = 1 + 0.055 * np.sin(3 * a + 2.2 * b) + 0.05 * np.cos(2 * a - 5 * b) + 0.04 * np.sin(5.5 * b + 1)
    q = np.sqrt((x / 10.2) ** 2 + (y / 13) ** 2 + (z / 10) ** 2) / bump
    m = q <= 1
    # flat places for the eyes, so that they do not run round the lumps
    m |= (np.hypot(y - 4.4, z - 2.4) < 5.6) & (np.abs(x) < 9.2)
    g.fill(m, "Body", "D09850")
    zz = z + 1.6 * np.sin(y * 0.55)
    g.fill(m & (zz < -2.5), col="E6BC7C")
    g.fill(m & (zz < -5), col="F8DCA6")
    g.fill(m & (zz > 5.5), col="B87E40")
    # the eyes of a potato: dimples with a light edge below
    for p, s, u in ((-3, 1, 3), (-8, 1, -1.5), (2.5, 1, 6.6), (-4.6, 1, -4.6), (-1.5, 1, -0.4), (6, 2, 3.4), (-6, 2, 4), (0, 2, 2.6), (11, 2, 4.2)):
        if s == 1:
            k = side_skin(g) & m
            g.fill(k & (np.abs(y - p) < 1.6) & (np.abs(z - u) < 0.6), col="7E5228")
            g.fill(k & (np.abs(y - p + 0.3) < 1.1) & (np.abs(z - u + 1) < 0.6), col="E2B87C")
        else:
            k = upper_skin(g) & m
            g.fill(k & (np.abs(y - p) < 0.6) & (np.abs(x - u) < 1.6), col="7E5228")
            g.fill(k & (np.abs(y - p - 1) < 0.6) & (np.abs(x - u) < 1.1), col="CE9A5C")
    # four long rods sweep back
    for sy, z0, z1 in ((5.5, 5.5, 14), (7.0, -4.5, -10)):
        o = np.array([sy, -6.5, z0])
        e = np.array([sy + 6.5, -31, z1])
        d = e - o
        g.tube([o, o + d * 0.12], 1.7, "Body_rod", "8E9AAC", over=False)
        g.tube([o, e], 0.76, "Body_rod", "D4DCE8", over=False)
        g.fill(g.pick("_rod$") & (np.floor(-y) % 6 == 0) & (y < -14) & (y > -28), col="8E9AAC")
        g.ball(e, 1.75, "Body_rod", "8CE04A")
        g.fill(g.pick("_rod$") & (((x - e[0]) ** 2 + (y - e[1]) ** 2 + (z - e[2]) ** 2) < 3.2) & (z > e[2] + 0.4), col="C8FF7A")
    # a sprout on its head
    g.tube([(0, 1.5, 9), (0, 1.0, 13)], 0.7, "Head_sprout", "6CB83A")
    fin(g, (0, 1.0, 12.6), (0.6, 0.65, 0.5), (0, -0.7, 0.7), [(-0.5, 0), (2, 1.9), (5, 1.2), (6, 0), (5, -1.2), (2, -1.9)], "Head_sprout", "8CE04A", rim="C8FF7A")
    # stubby fins
    fin(g, (9.0, 1, -3.6), (0.75, -0.75, -0.25), (0, 0.5, -1), [(-2, 2.4), (3, 3.6), (6.4, 2.2), (7, -0.6), (4, -3), (-2, -2.4)], "Fin_pectoral_L", "A87440", rim="D6AC72", thick=2, ray="8E602E", rays=4)
    # hopeful smile
    m2 = front_skin(g) & (np.abs(x) < 3.4) & (np.abs(z - (-3.9 + 0.16 * x * x)) < 0.62)
    g.fill(m2, col="4A2A12", flat=True)
    g.fill(front_skin(g) & (np.abs(x) < 1.4) & (np.abs(z + 4.9) < 0.6), col="F08A7A", flat=True)
    g.fill(side_skin(g) & (np.abs(y - 4.4) < 1.6) & (np.abs(z + 4.2) < 1.05), col="F29A78", flat=True)
    # raised brows
    parts(g, "Spine1", [1, -5, -9.5])
    g.mirror()


TWEAKS["Spudnik"] = cells("side", (-14, -32, -13), (14, 15, 18), spudnik, eye(side_eyes(4.4, 2.4, 9), 4.6, "5CA83A", bulge=4), tones=SOFT)


# ------------------------------------------------------------------------------------------------ Wi-Fish
def wifish(g):
    x, y, z = C(g)
    b = Body([(20, 3.4, -3.2, 2.4), (15, 5.2, -5.2, 5), (6, 5.8, -6, 6.4), (-4, 5.2, -5.2, 5.8), (-12, 3.4, -3.2, 3.8), (-17, 1.9, -1.7, 2)], nose=2)
    m, v = b.fill(g, "Body", "F4F7FB", p=3.0)
    g.fill(m & (v < -0.45), col="D3DDEC")
    g.fill(m & (v > 0.72), col="FFFFFF")
    # a dark band with a row of little lamps, like the front of a router
    s = side_skin(g) & m
    band = s & (np.abs(z + 0.4) < 1.6) & (y < 6.6) & (y > -13)
    g.fill(band, col="2B3A67", flat=True)
    for i, c in enumerate(("6CFF8A", "35B6FF", "6CFF8A", "FFC83C", "35B6FF", "6CFF8A")):
        g.fill(band & (np.abs(y - (4.5 - i * 3)) < 1.05) & (np.abs(z + 0.4) < 0.6), col=c, flat=True)
    # vents on the back, seam behind the head
    u = upper_skin(g) & m
    g.fill(u & (np.abs(x) < 2.6) & (y < -2) & (y > -12) & (np.floor(y) % 2 == 0), col="9FB0CC")
    g.fill(m & g.skin() & (np.abs(y - 8) < 0.5) & (v > -0.9), col="B9C6DC")
    # three arcs stand over it, and the point they come from
    o = (4.5, 8.5)
    d, a = np.hypot(y - o[0], z - o[1]), np.arctan2(y - o[0], z - o[1])
    g.ball((0, o[0], o[1]), 1.7, "Head_arc", "35B6FF", mat=1, flat=True)
    for i, r in enumerate((5.5, 10.3, 15.1)):
        k = (np.abs(d - r) <= 1.1) & (np.abs(a) < 0.80) & (np.abs(x) < 1.2)
        g.fill(k, "Head_arc", "35B6FF", mat=1, flat=True)
        g.fill(k & (d > r + 0.35), "Head_arc", "BDEBFF", mat=0)
    # tail: cable and plug
    worm(g, [(0, -16, 0.2), (0, -19, 0.6), (0, -22, 0.2)], [1.5, 1.4, 1.4], "Body_cord", "2B3A67")
    g.box((-2.4, -28.5, -3.6), (2.4, -22, 3.9), "Body_plug", "F4F7FB")
    p = g.pick("_plug$")
    g.fill(p & (y > -23.6), col="35B6FF")
    g.fill(p & g.skin() & (np.floor(y) % 2 == 0) & (y < -24.4) & (np.abs(z) < 2.2), col="B9C6DC")
    g.clear(p & (np.abs(np.abs(z - 0.2) - 3.5) < 0.7) & (y < -27.6))
    for q in (-2, 2.4):
        g.box((-0.6, -33, q - 0.8), (0.6, -28.4, q + 0.8), "Body_plug", "C9A24A")
        g.fill((np.abs(x) < 0.7) & (np.abs(z - q) < 0.9) & (y < -31.6), col="F2D67A")
    fin(g, (4.6, 5, -3), (0.55, -1, -0.45), (0, -0.4, 1), [(-1, 1.8), (4, 3), (9, 1.4), (9.4, -1.6), (4, -2.6), (-1, -1.8)], "Fin_pectoral_L", "F4F7FB", rim="35B6FF")
    upfin(g, -4, -4.4, [(3, 0), (-1, -4), (-5, -4.6), (-4.6, -1.6), (-5, 1)], "Body_fin", "F4F7FB", rim="35B6FF")
    smile(g, 15.5, 20.5, -1.6, 1.6, col="2B3A67")
    g.fill(side_skin(g) & (np.abs(y - 10) < 1.1) & (np.abs(z + 3.6) < 0.6), col="FFA8BE", flat=True)
    parts(g, "Spine1", [2.5, -6, -15, -21.8])
    g.mirror()


TWEAKS["Wi-Fish"] = cells("side", (-12, -33, -11), (12, 21, 25), wifish, eye(side_eyes(12.6, 1.1, 5), 3.35, "35B6FF", pupil="16224A"), tones=CLEAN)


# ------------------------------------------------------------------------------------------------ Toaster Tetra
def toaster(g):
    x, y, z = C(g)
    ax = np.abs(x)
    hx, hy = 9.4, 11.5
    # rounded box
    q = np.maximum(ax - (hx - 3), 0) ** 2 + np.maximum(np.abs(y) - (hy - 3), 0) ** 2
    m = (q <= 9.5) & (z > -9) & (z < 8.5)
    m &= ~((z > 7.2) & ((ax > hx - 1.6) | (np.abs(y) > hy - 1.6)))
    g.fill(m, "Body", "CBD5E2")
    # chrome: bright band on top, dark reflection, light again
    for lo, hi, c in ((6, 9, "F4F8FC"), (2.4, 6, "DCE4EE"), (-0.4, 2.4, "AAB8CC"), (-3.5, -0.4, "C3CEDD"), (-7, -3.5, "DCE4EE"), (-9, -7, "4A5570")):
        g.fill(m & (z >= lo + 0.35 * np.sin(y * 0.4)) & (z < hi + 0.35 * np.sin(y * 0.4)) if lo > -7 else m & (z < hi), col=c)
    s = side_skin(g) & m & (z > -6.8)
    g.fill(s & (np.abs(y - z * 0.7 + 7.6) < 1.1), col="FFFFFF")
    g.fill(s & (np.abs(y - z * 0.7 + 4.4) < 0.55), col="FFFFFF")
    # feet
    for b in (-7.5, 7.5):
        g.box((5, b - 1.6, -11), (8, b + 1.6, -9), "Body_foot", "3A4058")
    # two slots with a glow, and toast in them
    for c in (4,):
        slot = m & (np.abs(ax - c) < 2.1) & (np.abs(y) < 9.4)
        g.fill(slot & (z > 6.8), col="5A6478")
        g.clear(slot & (np.abs(ax - c) < 1.6) & (np.abs(y) < 8.6) & (z > 5.4))
        g.fill(slot & (np.abs(ax - c) < 1.6) & (np.abs(y) < 8.6) & (z > 4) & (z < 5.8), col="FF8A28", mat=1, flat=True)
        yy, zz = y + 0.5, z
        loaf = (np.abs(ax - c) < 1.2) & (np.abs(yy) < 7) & (zz > 4) & (zz < 13.6)
        loaf |= (np.abs(ax - c) < 1.2) & (zz >= 11) & ((np.abs(yy) - 3.6) ** 2 / 4.6 ** 2 + (zz - 13.4) ** 2 / 4.2 ** 2 < 1)
        g.fill(loaf, "Body_toast", "FFCB74")
        core = nd.binary_erosion(loaf.any(0), np.ones((3, 3)))[None]
        g.fill(loaf & ~core, col="B86A28")
        g.fill(loaf & core & (np.hypot(yy + 1.5, zz - 11.5) < 2.3), col="FFE6A4")
        g.fill(loaf & core & (np.hypot(yy - 2.6, zz - 9.8) < 1.3), col="D8964A")
    # lever = side fin, with its rail and a dial
    r = side_skin(g) & (np.abs(y + 1) < 0.6) & (z > -4.5) & (z < 4.4)
    g.fill(r, col="3A4058", flat=True)
    g.box((9, -1.9, 0.4), (11, -0.1, 2), "Fin_pectoral_L", "8E9AB0")
    g.box((10.6, -5, -0.2), (12.8, 3, 2.6), "Fin_pectoral_L", "FF5A4A")
    g.fill(g.pick("^Fin_pec") & (x > 10.4) & (z > 1.6), col="FF9484")
    d = np.hypot(y - 5.4, z + 3.6)
    # curly cable and plug
    w = np.linspace(0, 1, 60)
    pts = np.stack([0 * w, -9.5 - 14.5 * w, -1 + 2.7 * np.cos(w * 4 * math.pi)], 1)  # a flat wave: the halves of a spiral would not meet after the mirror
    k, tt, _ = worm(g, pts, 0.95, "Body_cord", "3A4058", over=False)
    g.fill(k & (np.floor(tt * 60) % 4 == 0), col="6A7490")
    g.box((-2, -29, -2.8), (2, -23.6, 3.2), "Body_plug", "FF5A4A")
    g.fill(g.pick("_plug$") & (y > -25), col="D83A34")
    for q in (-1.4, 1.8):
        g.box((-0.6, -33, q - 0.6), (0.6, -29, q + 0.6), "Body_plug", "E8C050")
    # face on the front plate
    f = front_skin(g) & (y > 8)
    g.fill(f & (np.abs(z - (-4.6 + 0.12 * x * x)) < 0.62) & (ax < 3.4), col="2A2E44", flat=True)
    g.fill(f & (np.abs(z + 5.6) < 0.6) & (ax < 1.4), col="FF6A5A", flat=True)
    g.fill(f & (np.hypot((ax - 7.2) * 0.8, z + 3.4) < 1.3), col="FFA29A", flat=True)
    parts(g, "Spine1", [2, -11.6, -17, -23.4])
    g.mirror()


TWEAKS["Toaster Tetra"] = cells("side", (-13, -33, -11), (13, 13, 18), toaster, eye(front_eyes(4.2, 11, 1.4), 3.85, "2FA6E8", bulge=2), tones=CLEAN)


# ------------------------------------------------------------------------------------------------ Pickle Jar Alien
def pickle_jar(g):
    x, y, z = C(g)
    R = np.hypot(x, y)
    # glass: a solid round jar with a shoulder, everything inside is put in later
    jar = [(-18, 11), (-17, 12.2), (-16, 12.6), (8, 12.6), (10, 11.6), (11.5, 10.2), (14.5, 10.2)]
    glass = lathe(g, jar, (0, 0), "Head", "C4F0F4", mat=2, flat=True)
    g.fill(glass & (z < -16.6), col="8CD0DC")
    g.fill(glass & (z > 10.6), col="E8FCFF")
    g.fill(glass & (R > 11.4) & (np.abs(np.arctan2(x, y) - 0.86) < 0.09) & (z > -9) & (z < 7), col="FFFFFF")
    g.fill(glass & (R > 11.4) & (np.abs(np.arctan2(x, y) + 0.98) < 0.06) & (z > -2) & (z < 7), col="FFFFFF")
    # the lid: golden, ribbed, a bit too big, like a hat
    lid = lathe(g, [(13.6, 11.8), (18.4, 11.8), (19.6, 11)], (0, 0), "Head_lid", "E8B43C")
    a = np.arctan2(x, y)
    g.fill(lid & (z < 18.4) & (np.floor((a / (2 * math.pi) + 0.5) * 28) % 2 == 0), col="B8801E")
    g.fill(lid & (z < 14.6), col="FFDC74")
    g.fill(lid & (z > 18.4), col="FFD25A")
    g.fill(lid & (z > 18.4) & (np.abs(R - 8) < 0.8), col="C8922A")
    # the alien: a gherkin with warts, pressed against the front
    q = np.sqrt((x / 9.2) ** 2 + ((y - 2.4) / 9.4) ** 2) ** 2.4 + np.abs((z + 3.2) / 13.2) ** 2.8
    pk = (q <= 1) & glass
    g.fill(pk, "Head_pickle", "5CB41E", mat=0)
    g.fill(pk & (np.abs(((a / (2 * math.pi)) * 11) % 1 - 0.5) < 0.17), col="2E7A10")
    g.fill(pk & (z < -11), col="7CD030")
    rs = np.random.RandomState(6)
    for _ in range(34):
        t, h = rs.uniform(-1.9, 1.9), rs.uniform(-13, 7)
        w = 9.2 * max(1 - (abs(h + 3.2) / 13.2) ** 2.8, 0.05) ** (1 / 2.4)
        c = (w * math.sin(t), 2.4 + w * math.cos(t), h)
        if abs(c[0]) < 7.4 and c[1] > 0 and -9 < h < 8:
            continue
        g.fill(pk & ((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - h) ** 2 < 2.0), col="B4F050")
    # where face, tummy and hands touch the glass there is no glass over them: they stay clear to see
    f = front_skin(g) & (y > 0)
    touch = np.zeros(g.shape, bool)
    touch |= (x / 7.8) ** 2 + ((z - 1.2) / 7.0) ** 2 < 1
    face = glass & touch & (y > 6)
    g.fill(face, "Head_pickle", "8AD644", mat=0)
    g.fill(face & ((x / 7.8) ** 2 + ((z - 1.2) / 7.0) ** 2 > 0.80), col="5CA42A")
    for s in (1, -1):
        for dx, dz, r in ((0, 0, 2.1), (-2.0, 1.7, 1.05), (0, 2.6, 1.05), (2.0, 1.7, 1.05)):
            h = glass & ((x - s * 8.6 - dx) ** 2 + (z + 7.2 - dz) ** 2 < r * r + 0.1) & (y > 4)
            g.fill(h, "Head_pickle", "B4EC68", mat=0)
        g.fill(front_skin(g) & g.pick("_pickle$") & (np.hypot(x - s * 8.6, z + 7.4) < 1.1), col="7CC83C")
    g.fill(front_skin(g) & (np.abs(x) < 3) & (np.abs(z - (-5.1 + 0.14 * x * x)) < 0.6) & (y > 8), col="245014", flat=True)
    # the label with a star
    lab = (R > 11.5) & (R < 13.4) & (np.abs(x) < 5.6) & (y > 0) & (z > -15.4) & (z < -8.4)
    g.fill(lab, "Head_label", "FFF4D4", mat=0)
    g.fill(lab & ((np.abs(x) > 4.6) | (z < -14.4) | (z > -9.4)), col="E05A4A")
    decal(g, "..#..\n#####\n.###.\n.#.#.", 1, 1, (0, -12.0), {"#": "F0A020"}, on="_label$")
    # fins through the glass, a tail behind
    fin(g, (11.6, -1, -1), (1, -0.25, 0.1), (0, 0, 1), [(-1, 2.6), (3, 5.6), (7.4, 6.4), (6.2, 2.4), (7.6, -0.6), (5.4, -3.2), (2.4, -4), (-1, -2.6)], "Fin_pectoral_L", "8AD644", rim="C8F47C", ray="5CA42A", rays=5, thick=2)
    m = g.pick("^Fin_pec")
    g.id[m & (x < 0)] = g.piece("Fin_pectoral_R")
    q = g.pick("^Fin_pectoral_L")
    mid = int(g.at(0, 0, 0)[0])
    lr = np.zeros(g.shape, bool)
    for i in range(mid + 1, g.shape[0]):
        j = 2 * mid - i
        lr[j] = q[i]
        for arr in (g.col, g.mat, g.flat):
            arr[j][q[i]] = arr[i][q[i]]
    g.id[lr] = g.piece("Fin_pectoral_R")
    g.glass["Head"] = 62


TWEAKS["Pickle Jar Alien"] = cells("front", (-20, -13, -18), (20, 14, 20), pickle_jar, eye([((0, 12, 2.2), 1, (0, 1, 0))], 4.6, "E8622A", bulge=4), res=42, tones=SOFT)


# ------------------------------------------------------------------------------------------------ Wingnut Snail
def wingnut_snail(g):
    x, y, z = C(g)
    ax = np.abs(x)
    # the snail: a long foot, a neck and a round head
    m, t, _ = worm(g, [(0, -22, -11.6), (0, -14, -10.6), (0, -4, -10), (0, 6, -9.6), (0, 11.5, -6), (0, 13.5, -1.5)], [0.8, 3.2, 4.6, 5, 5.0, 5.2], "Body", "F08A3C")
    g.clear(m & (z < -13))
    h = g.ball((0, 14.2, 0.4), (5.8, 5.8, 5.4), "Body", "F59A4A")
    m |= h
    sole = (ax < np.interp(y, [-24, -14, 4, 11, 14], [0.6, 5.4, 7.2, 6, 1])) & (y > -24) & (y < 13.6) & (z > -14) & (z < -11.8)
    g.fill(sole, "Body", "FFD2A0")
    g.fill(sole & (z > -12.9), col="FFBE84")
    g.fill(side_skin(g) & sole & (np.floor(y) % 4 == 0), col="E88A4A")
    body = m & g.pick("^Body$") & ~sole
    g.fill(body & (y > 9) & (z < -2.2), col="FFC890")
    g.fill(side_skin(g) & body & (np.abs((y * 0.8 + z) % 4) < 1) & (y < 9), col="D8702A")
    # the shell: a steel nut that stands on its edge
    c = (-5.5, 3.2)
    u, w = y - c[0], z - c[1]
    R = 13.2
    hexa = np.maximum.reduce([np.abs(u * math.cos(k * math.pi / 3 + math.pi / 6) + w * math.sin(k * math.pi / 3 + math.pi / 6)) for k in range(3)])
    d = np.hypot(u, w)
    T = 7.2 - 0.9 * np.clip(d - 11.4, 0, 9)  # the corners are turned off
    nut = (hexa < R * 0.93) & (ax < T) & (d > 5.4)
    g.clear((d <= 5.4) & (ax < 8) & g.pick("^Body$") & (z > -6))
    g.fill(nut, "Shell", "AEB9C8")
    sec = np.floor((np.arctan2(w, u) + math.pi / 6 * 0) / (math.pi / 3)).astype(int) % 6
    rim = nut & ~(ax < T - 1.3)
    for k, col in enumerate(("C6D0DC", "D8E0EA", "C6D0DC", "9AA6B8", "8A96AA", "9AA6B8")):
        g.fill(rim & (sec == k), col=col)
        g.fill(nut & ~rim & (sec == k), col=("B4C0CE", "CCD6E2", "A8B4C4", "8A96AA", "76829A", "8A96AA")[k])
    g.fill(rim & (d < 7.4), col="F2F6FA")
    g.fill(rim & (d > 11.6), col="8A96AA")
    # the thread in the hole
    inn = nut & (d < 6.9) & (ax < 6)
    g.fill(inn, col="7A869C")
    g.fill(inn & ((x + np.arctan2(w, u) / (2 * math.pi) * 3) % 3 < 1.3), col="4A5268")
    # rust
    ru = nut & (np.hypot(u + 8.4, w + 5.2) + 1.2 * np.sin(u * 1.7) * np.cos(w * 1.3) < 3.8)
    g.fill(ru, col="C06A34")
    g.fill(ru & ((np.floor(y) + np.floor(z)) % 3 == 0), col="8E4420")
    # ears of a wingnut
    for s in (-1, 1):
        q = [(s * 2.2, 10.4), (s * 6.4, 10), (s * 10.8, 15), (s * 12, 20.4), (s * 9, 22.6), (s * 5, 20), (s * 2.6, 15)]
        f = upfin(g, c[0], c[1], q, "Shell_ear", "C6D0DC", rim="F2F6FA", thick=4, skip=0.0)
        g.fill(f & (np.hypot(u - s * 7.9, w - 17.4) < 2.0), col="8A96AA")
    # eye stalks: little bolts
    g.tube([(3.2, 14, 4), (4.4, 14.6, 10.4)], 1.35, "Head_bolt", "AEB9C8")
    b = g.pick("_bolt$")
    g.fill(b & (np.floor(z) % 2 == 0), col="6C7890")
    g.ball((5.0, 14.8, 13.0), (3.4, 4.2, 4.0), "Head_eye", "F59A4A")
    cap = (np.maximum(np.abs(y - 14.8), np.abs(x - 4.8) * 0.9 + np.abs(y - 14.8) * 0.5) < 4.0) & (z > 16.2) & (z < 19)
    g.fill(cap, "Head_bolt", "C6D0DC")
    g.fill(cap & (z > 18), col="F2F6FA")
    g.fill(cap & (z > 18) & (np.abs(y - 14.8) < 0.6) & (np.abs(x - 4.8) < 2.2), col="6C7890")
    # face
    m2 = g.skin() & g.pick("^Body$") & (y > 14) & (ax < 4.6) & (np.abs(z - (-1.6 + 0.10 * x * x)) < 0.62)
    g.fill(m2, col="7A2E10", flat=True)
    g.fill(side_skin(g) & g.pick("^Body$") & (np.abs(y - 15.6) < 1.5) & (np.abs(z - 1.0) < 1.05), col="FF7A6A", flat=True)
    parts(g, "Spine1", [8.4, -7, -15])
    for n in ("Shell", "Shell_ear"):
        g.id[g.pick(f"^{n}$")] = g.piece("Spine1_0_" + n.lower())
    g.mirror()


TWEAKS["Wingnut Snail"] = cells("side", (-10, -24, -14), (10, 21, 26), wingnut_snail, eye(side_eyes(14.8, 13.0, 8), 3.35, "3A8FD8", bulge=3), res=45, tones=SOFT)


# ------------------------------------------------------------------------------------------------ Vacuum Catfish
def vacuum(g):
    x, y, z = C(g)
    ax = np.abs(x)
    q = (ax / 9.6) ** 2.3 + (np.abs(y + 1) / 13) ** 2.3 + (np.abs(z - 1) / np.where(z > 1, 9.6, 8.6)) ** 2.3
    m = q <= 1
    g.fill(m, "Body", "E0404A")
    g.fill(m & (z > 6.6), col="FF6A66")
    g.fill(m & (z < -3), col="B82A3C")
    g.fill(m & g.skin() & (np.abs(z + 1.6) < 0.6), col="3A3F55")
    s = side_skin(g) & m
    g.fill(s & (np.abs(y + 6.4) < 2.6) & (np.abs(z - 3.4) < 2.6) & (np.floor(z) % 2 == 0), col="7E1C30")
    g.fill(s & (np.hypot(y + 6.4, z - 3.4) > 99), col="FFFFFF")
    # the dust bag: puffy, buttoned
    b = ((ax / 8.0) ** 2.2 + (np.abs(y + 5) / 10.4) ** 2.2 + (np.abs(z + 6.4) / 7.2) ** 2.2 <= 1) & (g.id == 0)
    g.fill(b, "Body_bag", "F6D044")
    g.fill(b & (z < -9.6), col="FFE88A")
    g.fill(b & (np.abs((y + 5) % 5.2 - 2.6) < 0.55), col="D8A426")
    g.fill(side_skin(g) & b & (np.abs(y + 2.4) < 1.6) & (np.abs(z + 7.6) < 1.6), col="FFFFFF", flat=True)
    g.fill(side_skin(g) & b & (np.abs(y + 2.4) < 0.6) & (np.abs(z + 7.6) < 0.6), col="E0404A", flat=True)
    # wheels
    for yy, r in ((5.2, 3.6), (-13.0, 0)):
        if not r:
            continue
        d = np.hypot(y - yy, z + 8.4)
        w = (d < r + 0.2) & (ax > 5.6) & (ax < 9.2)
        g.fill(w, "Wheel1_0", "3A3F55")  # a part of its own: the Animator turns it
        g.fill(w & (d < 2.1) & (ax > 8), col="C8D2E0")
        g.fill(w & (d < 0.8) & (ax > 8), col="E0404A")
        g.box((0, yy - 1, -9), (6, yy + 1, -5), "Body_axle", "3A3F55", over=False)
    # handle = back fin
    upfin(g, -2, 9, [(7, 0), (6, 6), (2, 8.6), (-6, 8), (-9, 4.4), (-8.6, -1), (-6, -1), (-5.6, 3.4), (-3, 5.4), (1.4, 5.6), (3.4, 3.4), (4, -1)], "Body_handle", "3A3F55", rim="6A7294", thick=3, smooth=False, skip=0.0)
    # hose: up from the nose, over, down to the nozzle
    line = [(0, 9, 2.0), (0, 14.5, 4.2), (0, 20, 4.4), (0, 24.4, 0.6), (0, 26, -5.5)]
    h, t, _ = worm(g, line, 2.5, "Head_hose", "4A506C", over=False)
    g.fill(h & ((t * 11) % 1 < 0.42), "Head_hose", "A4B0C8")
    ring(g, (0, 11.2, 2.9), (0, 1, 0.35), 2.6, (1.6, 1.2), "Head_hose", "FFD84A")
    noz = (ax < 9.4 - 0.12 * np.clip(z + 9, 0, 9) ** 2 * 1.6) & (np.abs(y - 26.6) < 2.6 - 0.25 * np.clip(z + 8, 0, 9)) & (z > -11) & (z < -4.6)
    g.fill(noz, "Head_nozzle", "E0404A")
    g.fill(noz & (z < -8.6), col="3A3F55")
    g.fill(noz & (z < -10), col="A4B0C8")
    g.fill(noz & (z > -7) & (z < -6), col="FF8A84")
    # whiskers
    for z0, dz, dy in ((-0.6, 3.0, 3.0), (-2.4, -1.6, 4.4), (-4.2, -5, 2.6)):
        g.tube([(3.6, 7.4, z0), (7.0, 9.6, z0), (10.4, 11 + dy * 0.4, z0 + dz * 0.3), (14, 10.6 + dy, z0 + dz)], 0.72, "Whisker", "FFD84A", over=False)
    smile(g, 8.4, 12.4, -4.2, 2.0, col="4A1020")
    g.fill(s & (np.abs(y - 3.4) < 1.6) & (np.abs(z + 0.1) < 1.05), col="FF9A9A", flat=True)
    # cable and plug
    k, t, _ = worm(g, [(0, -13, 1), (0, -17.5, -1.4), (0, -22, -2), (0, -25, 2.4), (0, -25.6, 6)], 1.05, "Body_cord", "3A3F55", over=False)
    g.box((-2.6, -28.6, 6), (2.6, -22.4, 11.4), "Body_plug", "F6D044")
    g.fill(g.pick("_plug$") & (z < 7.4), col="D8A426")
    for a in (-27.2, -23.8):
        g.box((-0.6, a - 0.7, 11.2), (0.6, a + 0.7, 15.4), "Body_plug", "C8D2E0")
    parts(g, "Spine1", [1, -7, -13.6, -20.6])
    g.mirror()


TWEAKS["Vacuum Catfish"] = cells("side", (-15, -29, -14), (15, 30, 19), vacuum, eye(side_eyes(6.2, 4.4, 8), 3.85, "FFB92E", bulge=4), res=54, tones={**SOFT, "grain": 0.0, "dither": 0.0, "calm": 0.9})


# ------------------------------------------------------------------------------------------------ Boing Eel
def boing(g):
    x, y, z = C(g)
    # five loops of spring
    R, n, y0, pitch = 7.4, 5, 9.5, 8.0
    a = np.linspace(0, 1, 420)
    grow = np.clip(a * n / 0.5, 0.0, 1) * np.clip((1 - a) * n / 0.5, 0.0, 1)
    an = a * n * 2 * math.pi - math.pi / 2
    line = np.stack([R * np.cos(an) * grow, y0 - a * n * pitch, R * np.sin(an) * grow + 0.0], 1)
    C(g)
    d, i = cKDTree(line * (1, 0.72, 1)).query(g._q * (1, 0.72, 1))
    m = d < 1.36
    t = a[i]
    k = np.minimum((t * n).astype(int), n - 1)
    cols = ["6C5CFF", "8A5EFF", "B062FA", "DA68EC", "FF7AD9"]
    lite = ["A498FF", "B898FF", "D4A0FF", "F0A4F8", "FFB8EC"]
    dark = ["4638C8", "5E3AC8", "8038C0", "A83CB4", "D048A8"]
    RR = np.hypot(x, z)
    for j in range(n):
        q = m & (k == j)
        g.fill(q, f"Spine1_{j}", cols[j])
        g.fill(q & (z > 4.6), col=lite[j])
        g.fill(q & (RR < R - 0.55) | q & (z < -5.5), col=dark[j])
    # end caps
    g.tube([(0, 10.8, 0), (0, 8.6, 0)], [6.0, 5.4], f"Head_cap", "FFE45C")
    cap = g.pick("_cap$")
    g.fill(cap & (y < 9.4), col="E8B42E")
    yb = y0 - n * pitch
    g.tube([(0, yb + 1.2, 0), (0, yb - 0.6, 0)], [4.4, 5.0], f"Spine1_{n}", "FFE45C")
    g.fill(g.pick(f"^Spine1_{n}$") & (y > yb + 0.6), col="E8B42E")
    # head
    h = g.ball((0, 16.6, 0.4), (7.6, 7.4, 7.6), "Head", "6C5CFF")
    g.fill(h & (z < -2.8), col="C8C0FF")
    g.fill(h & (z > 5.2), col="8E80FF")
    smile(g, 15.6, 24.2, -2.4, 2.8, col="2A1C70", wide=0.6)
    g.fill(front_skin(g) & h & (np.abs(x) < 2.6) & (z < -2.6) & (z > -4.6 + 0.2 * x * x), col="FF7AA8", flat=True)
    g.fill(side_skin(g) & h & (np.abs(y - 14.8) < 1.6) & (np.abs(z + 2.2) < 1.05), col="FF8ACB", flat=True)
    # a small spring curl on its head
    w = np.linspace(0, 1, 60)
    pts = np.stack([1.7 * np.sin(w * 5 * math.pi), 14.5 + 1.7 * np.cos(w * 5 * math.pi), 7.2 + 5.4 * w], 1)
    worm(g, pts, 0.7, "Head_curl", "FF7AD9", over=False)
    g.ball((0, 14.5, 13.8), 1.7, "Head_curl", "FFE45C")
    # little fins at the cap, a flat foot of a tail
    fin(g, (6.6, 11.5, -2.2), (0.8, -0.6, -0.2), (0, -0.4, 1), [(-1, 2), (3, 3.4), (6.4, 1.8), (6.4, -1.4), (3, -2.8), (-1, -2)], "Fin_pectoral_L", "FF7AD9", rim="FFC2F0", ray="D048A8", rays=4)
    upfin(g, yb - 0.6, 0, [(1.4, 3), (-3, 8), (-7, 10.4), (-9, 9), (-7.6, 4), (-7.4, 0), (-7.6, -4), (-9, -9), (-7, -10.4), (-3, -8), (1.4, -3)], f"Spine1_{n}_fin", "FF7AD9", rim="FFE45C", ray="D048A8", rays=9, thick=2)
    # the fin to the other side (the spring itself is not the same left and right)
    q = g.pick("^Fin_pectoral_L")
    mid = int(g.at(0, 0, 0)[0])
    for i in range(mid + 1, g.shape[0]):
        j = 2 * mid - i
        w = q[i] & (g.id[j] == 0)
        g.id[j][w], g.col[j][w] = g.piece("Fin_pectoral_R"), g.col[i][w]


TWEAKS["Boing Eel"] = cells("side", (-12, -41, -12), (12, 25, 17), boing, eye(side_eyes(17.2, 2.2, 7), 3.85, "FF5AC0", pupil="1C1248", bulge=4), res=65, tones={**SOFT, "grain": 0.0, "dither": 0.0, "calm": 0.9})


# ------------------------------------------------------------------------------------------------ Two-Way Tuna
def two_way(g):
    x, y, z = C(g)
    s = np.abs(y)
    b = Body([(-25, 1.6, -2.2, 1.4), (-21, 4.0, -4.6, 3.8), (-14, 6.2, -7.0, 6.6), (-6, 6.0, -6.6, 6.6), (0, 5.4, -5.8, 6.0), (6, 6.0, -6.6, 6.6), (14, 6.2, -7.0, 6.6), (21, 4.0, -4.6, 3.8), (25, 1.6, -2.2, 1.4)], nose=1.5, tail=1.5)
    m, v = b.fill(g, "Body", "3F7BE0", p=2.2)
    zig = 2.6 * (2 * np.abs((z / 5.0 + 0.25) % 1 - 0.5) - 0.5) * 2
    blue = y > zig
    for q, c in ((blue, ("F4F8FF", "BCD6FA", "3F7BE0", "2A56B8", "1E3E94")), (~blue, ("FFF6E0", "FFDC9C", "FF9E30", "E87A1C", "C05A12"))):
        for i, (lo, hi) in enumerate(((-9, -0.62), (-0.62, -0.22), (-0.22, 0.30), (0.30, 0.72), (0.72, 9))):
            g.fill(m & q & (v >= lo) & (v < hi), col=c[i])
    g.fill(m & g.skin() & (np.abs(y - zig) < 1.0), col="FFFFFF")
    # gills and tuna stripes
    k = side_skin(g) & m
    for q in (1, -1):
        e = y * q
        g.fill(k & (np.abs(e - 9.4 + 0.10 * (z + 0.5) ** 2) < 0.6) & (np.abs(z + 0.5) < 4), col="1E3E94" if q > 0 else "A8480E")
        for a in (3.6, 6.4):
            g.fill(k & (e > 0) & (np.abs(e - a - z * 0.3) < 0.55) & (z > 1.6) & (np.abs(y - zig) > 1), col="1E3E94" if q > 0 else "B8520E")
    # two tall fins lean away from each other, little yellow finlets between
    for q, c, rm, ry in ((1, "2F66CC", "8FC0FF", "1E3E94"), (-1, "F08A24", "FFD890", "B8520E")):
        nm = "Body_fin" if q > 0 else "Rear_fin"
        upfin(g, q * 3.0, 5.0, [(-q * 1.6, 0), (q * 0.6, 7), (q * 5.4, 14.5), (q * 9, 18), (q * 8.6, 13), (q * 6.6, 6), (q * 6.4, 0)], nm, c, rim=rm, ray=ry, rays=5)
        upfin(g, q * 3.0, -5.4, [(-q * 1.0, 0), (q * 1.0, -4), (q * 4.6, -7.4), (q * 5.4, -5), (q * 4.4, 0)], nm, c, rim=rm)
        fin(g, (5.6, q * 7.6, -2.6), (0.62, -q * 1.0, -0.35), (0, -q * 0.3, 1), [(-1, 1.8), (4, 2.8), (9.4, 0.6), (9.8, -1.6), (4, -2.4), (-1, -1.8)], "Fin_pectoral_L" if q > 0 else "Fin_rear_L", c, rim=rm)
    for a in (-1.4, 1.4):
        g.box((-0.6, a - 0.6, 5.5), (0.6, a + 0.6, 8.4), "Body_let", "FFE45C", over=False)
    # mouths: a grin in front, a pout at the back
    t = np.clip((s - 17.5) / 7, 0, 1)
    sk = g.skin() & g.pick("^Body$")
    g.fill(sk & (y > 17.5) & (np.abs(z - (0.4 - 3.0 * t ** 0.7)) < 0.6), col="12265E", flat=True)
    g.fill(sk & (y > 20.4) & (np.abs(z - (0.4 - 3.0 * t ** 0.7) + 1) < 0.6), col="FF8AA0", flat=True)
    g.fill(sk & (y < -17.5) & (np.abs(z - (-3.4 + 2.6 * t ** 0.8)) < 0.6), col="6A2408", flat=True)
    g.fill(k & (np.abs(y - 11.2) < 1.1) & (np.abs(z + 2.4) < 1.05), col="FFA4C0", flat=True)
    parts(g, "Spine1", [8, 0, -8])
    for a, n in (("Rear_fin", "Spine1_1_fin"),):
        g.id[g.pick(f"^{a}$")] = g.piece(n)
    # everything of the hind head moves together
    g.mirror()


def two_way_brows(g):
    x, y, z = C(g)
    # the hind eye is another colour and frowns; the front one lifts its brow
    e = g.pick("^Eye$")
    iris = e & (y < 0) & (np.abs(g.col - rgb("2FB8FF")).sum(-1) < 150)
    g.col[iris] = rgb("FF5A3C")
    mid = int(g.at(0, 0, 0)[0])
    top = np.nonzero((e & (y > 0)).any((0, 1)))[0].max()
    for side, yy, f in ((1, 15.4, lambda a: 1.6 - 0.10 * a * a), (-1, -15.4, lambda a: 0.2 + 0.4 * a)):
        for a in range(-4, 5):
            j = int(g.at(0, yy + a * g.h, 0)[1])
            kz = int(round(top + 0.6 + (f(a) if side > 0 else f(a) - 0.6)))
            for dz in (0,) if side > 0 else (0, 1):
                for w in (1, -1):
                    col = np.nonzero(e[:, :, top - 2].any(1) & ((np.arange(g.shape[0]) - mid) * w > 0))[0]
                    if not len(col):
                        continue
                    out = (col.max() if w > 0 else col.min())
                    for i in (out - 2 * w, out - w, out, out + w):
                        u = (i, j, kz + dz)
                        if True:
                            g.id[u] = g.piece("Head_brow" if side > 0 else "Spine1_2_brow")
                            g.col[u], g.flat[u], g.mat[u] = rgb("1E3E94" if side > 0 else "A8480E"), False, 0


TWEAKS["Two-Way Tuna"] = cells("side", (-13, -26, -13), (13, 26, 24), two_way, eye(side_eyes(15.4, 1.6, 6) + side_eyes(-15.4, 1.6, 6), 3.35, "2FB8FF"), last=two_way_brows, res=54, tones=SOFT)


# ------------------------------------------------------------------------------------------------ Big-Brain Blobfish
def big_brain(g):
    x, y, z = C(g)
    ax = np.abs(x)
    # droopy body: wide at the bottom, sagging cheeks
    q = (ax / (11.6 - 0.12 * (z + 8))) ** 2.3 + (np.abs(y) / (9.8 + 0.0 * z)) ** 2.3 + (np.abs(z + 9) / 8.6) ** 2.6
    m = q <= 1
    m |= ((ax - 7.6) / 6.0) ** 2 + ((y - 2.6) / 6.4) ** 2 + ((z + 12.8) / 4.4) ** 2 <= 1
    g.fill(m, "Head", "F2A7B5")
    g.fill(m & (z < -13), col="FFD0D4")
    g.fill(m & (z > -5.5), col="E88CA2")
    # nose: a big sad drop
    n = (ax / (2.4 + 1.3 * np.clip((-6 - z) / 5, 0, 1))) ** 2 + ((y - 10.4) / 4.2) ** 2 + ((z + 9.4) / 4.4) ** 2 <= 1
    g.fill(n, "Head_nose", "FF9CB0")
    g.fill(n & (z < -11), col="E87C98")
    g.fill(n & front_skin(g) & (np.abs(x - 0.9) < 0.7) & (np.abs(z + 8) < 1.1), col="FFD8DC")
    # flat sulky mouth with a lower lip
    f = front_skin(g) & g.pick("^Head$")
    mz = -14.4 - 0.030 * x * x
    g.fill(f & (ax < 7.4) & (np.abs(z - mz) < 0.75), col="7E2A48", flat=True)
    g.fill(f & (ax < 5.0) & (np.abs(z - mz + 1.4) < 0.75), col="FF8EA6")
    # collar with two lamps
    R = np.hypot(x, y)
    for r0, r1, c, z0, z1 in ((14.0, 0, "C8D2E0", -2.6, 0.2), (14.8, 0, "8E9AB0", -1.8, -0.6)):
        g.fill((R < r0) & (z > z0) & (z < z1), "Head_collar", c)
    col = g.pick("_collar$")
    g.fill(col & (z > -0.8) & (R < 14.1), col="F0F4FA")
    g.fill(col & (R > 14.1) & (np.floor(np.arctan2(x, y) / math.pi * 12) % 2 == 0), col="5A6684")
    g.ball((9.6, 11.0, -1.0), 2.0, "Head_lamp", "8CFFF0", mat=1, flat=True)
    g.fill((np.hypot(x - 9.6, z + 1.0) < 3.0) & (np.hypot(x - 9.6, z + 1.0) > 1.9) & (y > 9) & (y < 12.2), "Head_collar", "8E9AB0", mat=0)
    # dome, and the brain in it
    zc = 9.0
    zs = np.floor(z / 2) * 2 + 1  # in steps of two: fewer triangles
    dome = (x / 15.6) ** 2 + (y / 15.0) ** 2 + ((zs - zc) / 14.6) ** 2 <= 1
    dome &= z > 0
    g.fill(dome, "Head", "C8F4FF", mat=2, flat=True)
    sh = dome & ((x / 14.4) ** 2 + (y / 13.8) ** 2 + ((z - zc) / 13.4) ** 2 > 1)
    g.fill(sh & (((x - 7.4) / 1.6) ** 2 + ((z - 15.4) / 3.2) ** 2 < 1) & (y > 0), col="FFFFFF")
    g.fill(sh & (z > 21.4), col="FFFFFF")
    gap = 0.9
    lobe = ((ax - 5.6) / 7.0) ** 2 + ((y - 0.0) / 11.4) ** 2 + ((zs - 10.2) / 9.2) ** 2 <= 1
    lobe &= dome
    stem = (R < 6) & (z > -1) & (z < 6)
    g.fill(stem & dome, "Head_brain", "E0508A", mat=0)
    g.fill(lobe, "Head_brain", "FF5C9C", mat=0)
    # wrinkles: winding furrows
    br = g.pick("_brain$")
    a2, y2 = np.floor(ax / 2) * 2 + 1, np.floor(y / 2) * 2 + 1
    w = np.sin(a2 * 0.62 + 1.5 * np.sin(zs * 0.42 + 0.4) + 0.25 * y2) + np.sin(zs * 0.72 + 1.4 * np.sin(a2 * 0.36 + y2 * 0.28))
    g.fill(br & (np.abs(w) < 0.36), col="7E0E48")
    g.fill(br & (ax < 0.7), col="5E0838")
    g.flat[br] = True
    # side fins, a small sad tail behind
    fin(g, (11, -1, -9), (0.9, -0.3, -0.55), (0, 0, 1), [(-1, 2.4), (3.4, 3.8), (7.6, 2.4), (8.4, -1), (6, -3.6), (2.6, -3.2), (-1, -2.4)], "Fin_pectoral_L", "FF9CB0", rim="FFD0D4", ray="D87090", rays=4, thick=2)
    upfin(g, -8.6, -10, [(1, 2), (-4, 4), (-7, 3), (-8, -2), (-6.4, -5), (-3, -4), (1, -2)], "Head_tail", "FF9CB0", rim="FFD0D4", ray="D87090", rays=5, thick=2)
    g.fill(front_skin(g) & g.pick("^Head$") & (np.hypot((ax - 10.2) * 0.8, z + 10.4) < 1.5) & (y > 0), col="FF7E98", flat=True)
    g.glass["Head"] = 68
    g.mirror()


def sleepy(g):
    # heavy lids: a fold over each eye
    x, y, z = C(g)
    e = g.pick("^Eye$")
    if e.any():
        top = z[e].max()
        lid = e & (z > top - 2.4 * g.h)
        g.fill(lid, "Head", "E88CA2", flat=False)
        g.fill(e & (z > top - 3.4 * g.h) & (z < top - 2.4 * g.h), "Eye", "9A3A5C", flat=True)


TWEAKS["Big-Brain Blobfish"] = cells("front", (-20, -17, -19), (20, 16, 24), big_brain, eye(front_eyes(6.0, 8.6, -7.4), 3.35, "7A5CE0", bulge=5), last=sleepy, res=44, tones={"scales": 0, "grain": 0.0, "dither": 0.0, "calm": 0.9, "light": 0.45, "edge": 0.2, "crease": 0.5, "rays": 0.4})


# ------------------------------------------------------------------------------------------------ Rover Lobster
def rover(g):
    x, y, z = C(g)
    ax = np.abs(x)
    # the body: a white box with cut edges
    def hull(y0, y1, w, z0, z1, piece, c, cut=2.0):
        k = (y > y0) & (y < y1) & (ax < w) & (z > z0) & (z < z1) & (ax + (z - z1) < w - cut) & (ax - (z - z0) < w - cut * 0.5)
        k &= (ax + np.maximum(y - y1, y0 - y) < w - cut * 0.8)
        g.fill(k, piece, c)
        return k
    a = hull(-9, 14, 7.6, -4, 5, "Body", "F2F5FA")
    g.fill(a & (z < -1.8), col="BCC6D8")
    # foil panels: quilted gold
    s = side_skin(g) & a
    foil = (s & (z > -1.2) & (z < 3.2) & (np.abs((y + 60.5) % 7.6 - 3.8) < 3.0)) | (upper_skin(g) & a & (ax < 4.8) & (y < 5) & (y > -8))
    g.fill(foil, col="F2A83A")
    g.fill(foil & ((np.floor(y) + np.floor(z) + np.floor(ax)) % 4 == 0), col="FFDC7A")
    g.fill(foil & ((np.floor(y) - np.floor(z) - np.floor(ax)) % 5 == 0), col="C87A1E")
    # nose with a smile, lamps
    n = hull(12, 17, 5.6, -3, 3, "Body", "F2F5FA", 1.4)
    g.fill(n & (z < -1.4), col="BCC6D8")
    f = front_skin(g) & (y > 14)
    g.fill(f & (ax < 4.0) & (np.abs(z - (-1.4 + 0.14 * x * x)) < 0.75), col="27407E", flat=True)
    g.fill(f & (np.hypot(ax - 4.4, z + 0.4) < 0.9), col="FFA08A", flat=True)
    # tail: plates that get smaller, then the fan of solar cells
    for i, (y0, y1, w, h) in enumerate(((-13.4, -9, 6.6, 4.2), (-17.4, -13.6, 5.6, 3.6), (-21, -17.6, 4.6, 3.0))):
        t = hull(y0, y1, w, -h, h * 0.9, f"Spine1_{i + 1}", "F2F5FA", 1.6)
        g.fill(t & (y > y1 - 1.1), col="F2A83A")
        g.fill(t & (z < -h * 0.45), col="BCC6D8")
        g.box((-w * 0.6, y1 - 0.4, -h * 0.6), (w * 0.6, y1 + 0.6, h * 0.5), f"Spine1_{i + 1}", "5A6684", over=False)
    for turn, L, w in ((0, 13, 3.4), (32, 13, 3.2), (64, 11.6, 3.0)):
        t = math.radians(turn)
        U = np.array([math.sin(t), -math.cos(t), 0.5])
        o = np.array([1.0 * math.sin(t), -20.4, 0.4])
        V = np.array([math.cos(t), math.sin(t), 0])
        k = fin(g, o, U, V, [(2, -w * 0.7), (L - 1, -w), (L, -w + 1), (L, w - 1), (L - 1, w), (2, w * 0.7)], "Spine1_3_fan", "2F55B4", smooth=False, thick=1.2, rim="E4EAF4", skip=0.0, rimw=0.95)
        p = g._q - o
        U = U / np.linalg.norm(U)
        u, vv = p @ U, p @ V
        g.fill(k & (np.floor(u) % 4 == 0) & (np.abs(vv) < w - 1.1) & (u < L - 1.1), col="152A66")
    # wheels: six, with treads and gold hubs
    for i, yy in enumerate((10.6, 1.2, -8.2)):
        d = np.hypot(y - yy, z + 7.6)
        an = np.arctan2(y - yy, z + 7.6)
        w = (ax > 7.4) & (ax < 12.4) & (d < 4.5)
        nm = f"Wheel{i + 1}_0"  # one part for each axle: the Animator turns it
        g.fill(w, nm, "3E4660")
        g.fill(w & (d > 3.5) & (np.floor((an / (2 * math.pi) + 0.5) * 12) % 2 == 0), col="6C7694")
        g.fill(w & (d < 2.6) & (ax > 11), col="E4EAF4")
        g.fill(w & (d < 1.3) & (ax > 11), col="F2A83A")
        g.tube([(4, yy * 0.8, -3), (8, yy, -7.6)], 1.1, "Body_axle", "8E9AB0", over=False)
    # the mast forks like the eye stalks of a lobster: a round camera on each branch, an aerial dish between
    g.tube([(0, 8.0, 4), (0, 8.0, 11.5)], 1.5, "Head_mast", "8E9AB0")
    g.fill(g.pick("_mast$") & (np.floor(z) % 3 == 0), col="F2A83A")
    g.tube([(0, 8.0, 11.5), (6.4, 8.6, 15.4)], 1.4, "Head_mast", "8E9AB0", over=False)
    r_ = np.hypot(x - 7.2, z - 19.4)
    cam = (r_ < 5.0) & (y > 5) & (y < 13)
    g.fill(cam, "Head_cam", "F2F5FA")
    g.fill(cam & (z < 16.6), col="BCC6D8")
    g.fill(cam & (y > 9.6) & (y < 11.2), col="F2A83A")
    g.ball((7.2, 5.4, 19.4), (4.2, 2.6, 4.2), "Head_cam", "BCC6D8", over=False)
    ds = (np.hypot(x, y - 6.6) < 1.6 + 0.9 * (z - 16)) & (z > 16) & (z < 19)
    g.tube([(0, 7.6, 11), (0, 6.6, 16.4)], 0.9, "Head_dish", "8E9AB0")
    g.fill(ds, "Head_dish", "F2F5FA")
    g.fill(ds & (z > 18), col="F2A83A")
    g.ball((0, 6.6, 20), 1.3, "Head_dish", "FF5A4A")
    # two feelers sweep back over the body
    g.tube([(3.4, 12, 4.4), (7.6, 6, 9.4), (9.6, -4, 10.4), (10.4, -12, 8)], [0.9, 0.8, 0.8, 0.8], "Antenna", "FF6A4A", over=False)
    # claws: strong arms with grabbers
    g.tube([(6, 13, 0), (11.6, 16.5, 1), (12.6, 21, 2)], [1.6, 1.5, 1.6], "Arm1_0", "8E9AB0", over=False)
    g.ball((11.6, 16.5, 1), 2.2, "Arm1_0", "F2A83A")
    c = ((x - 12.6) / 5.4) ** 2 + ((y - 26.4) / 6.8) ** 2 + ((z - 3.0) / 4.0) ** 2 <= 1
    slit = (np.abs(x - 12.0) < 0.35 + 0.22 * np.clip(y - 25, 0, 9)) & (y > 25)
    g.fill(c & ~slit, "Arm1_1", "F2F5FA")
    g.fill(c & ~slit & (y > 28.4), col="F2A83A")
    g.fill(c & ~slit & (y < 22.6), col="F2A83A")
    g.fill(c & ~slit & (z < 1.0), col="BCC6D8")
    parts(g, "Spine1", [3.4])
    g.mirror()
    swap(g, {"Arm1": "Arm2"})


def swap(g, twins):
    """the copies on the side x < 0 get names of their own: {"Arm1": "Arm2"}"""
    mid = int(g.at(0, 0, 0)[0])
    left = np.zeros(g.shape, bool)
    left[:mid] = True
    for i in range(1, len(g.names)):
        for a, b in twins.items():
            if g.names[i].startswith(a + "_"):
                g.id[left & (g.id == i)] = g.piece(b + g.names[i][len(a):])


TWEAKS["Rover Lobster"] = cells("side", (-18, -34, -13), (18, 33, 30), rover, eye(front_eyes(7.2, 12.6, 19.4), 3.35, "2FA6F0", pupil="101A3C"), res=62, tones=CLEAN)


# ------------------------------------------------------------------------------------------------ Disco Jelly
def disco(g):
    x, y, z = C(g)
    R, zc = 14.2, 6.0
    d = np.sqrt(x ** 2 + y ** 2 + (z - zc) ** 2)
    m = (d <= R) & (z > -5)
    g.fill(m, "Head", "C9D4E8")
    # mirror tiles: rows round the ball, dark joints between
    lat = np.arcsin(np.clip((z - zc) / np.maximum(d, 1), -1, 1))
    n = 9
    row = np.floor((lat / math.pi + 0.5) * n)
    mid = ((row + 0.5) / n - 0.5) * math.pi
    cnt = np.maximum(np.round(2 * n * np.cos(mid)), 3)
    lon = (np.arctan2(x, y) / (2 * math.pi) + 0.5) * cnt + 0.5
    col = np.floor(lon)
    f1, f2 = lon % 1, ((lat / math.pi + 0.5) * n) % 1
    h = (np.sin(row * 12.9898 + col * 78.233) * 43758.5453) % 1
    pal = ["F4F8FF", "DDE6F4", "C9D4E8", "A8B6D2", "FF6ED0", "5AE4FF", "FFE45C"]
    pick = np.digitize(h, [0.24, 0.46, 0.60, 0.70, 0.81, 0.92])
    for i, c in enumerate(pal):
        g.fill(m & (pick == i), col=c)
    seam = (f2 < 0.22) | (f1 * np.cos(mid) * 2 * math.pi * R / cnt < 1.05)
    g.fill(m & g.skin() & seam, col="8E9CC0")
    g.flat[m] = True
    # lower rim, cap and ring
    g.fill((np.hypot(x, y) < 11.2) & (z > -6) & (z < -3.6), "Head_trim", "F2C23E")
    g.fill(g.pick("_trim$") & (z < -5), col="C8901E")
    lathe(g, [(18.6, 6), (20.4, 6), (21.6, 4.6), (22.4, 3)], (0, 0), "Head_cap", "F2C23E")
    g.fill(g.pick("_cap$") & (z < 19.8), col="C8901E")
    ring(g, (0, 0, 25), (0, 1, 0), 2.8, 1.0, "Head_cap", "FFE48A")
    # star glasses
    for s in (1, -1):
        c = (s * 6.2, 13.0, 6.6)
        for r, y0, y1, cc in ((6.9, 9, 14.2, "FF4FC8"), (4.9, 13, 15.2, "1E1840")):
            o = []
            for k in range(10):
                a = math.pi * k / 5
                rr = r if k % 2 == 0 else r * 0.56
                o.append((math.sin(a) * rr, math.cos(a) * rr))
            k = inside(np.array(o), x - c[0], z - c[2]) & (y > y0) & (y < y1)
            g.fill(k, "Head_glasses", cc)
        q = g.pick("_glasses$") & front_skin(g)
        g.fill(q & (np.abs((x - c[0]) - (z - c[2] - 1.2)) < 0.6) & (np.hypot(x - c[0], z - c[2] - 1) < 1.9), col="7CF0FF", flat=True)
        g.fill(q & (np.abs(x - c[0] - 1.0) < 0.6) & (np.abs(z - c[2] - 2.0) < 0.6), col="FFFFFF", flat=True)
    g.box((-1.6, 12.6, 6.4), (1.6, 14.4, 8.2), "Head_glasses", "FF4FC8", over=False)
    f = front_skin(g) & (y > 6)
    g.fill(f & (np.abs(x) < 5.6) & (z > -3.4) & (z < 0.2 + 0.03 * x * x) & (z > -3.4 + 0.14 * x * x), col="5A1440", flat=True)
    g.fill(f & (np.abs(x) < 1.6) & (np.abs(z + 2.0) < 0.6), col="FF7AA8", flat=True)
    # strings of party lights
    bulbs = ["FF4FC8", "FFE45C", "45E0FF", "8CFF6A", "FF8A3C"]
    for k in range(6):
        a = math.radians((28, 90, 150, 210, 270, 332)[k])
        ox, oy = 8.4 * math.sin(a), 8.0 * math.cos(a)
        L = (15.5, 18, 14, 14, 18, 15.5)[k]
        sg = 1 if ox > 0 else -1
        pts = [(ox, oy, -5), (ox + sg * 2.4, oy * 1.1, -5 - L * 0.33), (ox - sg * 0.8, oy * 1.1, -5 - L * 0.66), (ox + sg * 2.0, oy * 1.2, -5 - L)]
        worm(g, pts, 0.72, [f"Arm{k + 1}_{i}" for i in range(3)], "3A3466", over=False)
        ln = curve(pts, 50)
        for i, u in enumerate((9, 22, 35, 49)):
            c = ln[u]
            last = i == 3
            b = g.ball(c, 1.75 if last else 1.5, f"Arm{k + 1}_{min(int(u / 50 * 3), 2)}", bulbs[(i + (k if k < 3 else 5 - k)) % 5], flat=True)


TWEAKS["Disco Jelly"] = cells("front", (-15, -15, -24), (15, 16, 29), disco, res=52, tones={**CLEAN, "grain": 0.0, "dither": 0.0})


# ------------------------------------------------------------------------------------------------ Star-Cracker Otter
def otter(g):
    x, y, z = C(g)
    ax = np.abs(x)
    FUR, LIGHT, DARK, PALE = "3E3890", "5A50B8", "2C2768", "CBB8FF"
    # it lies on its back, feet to us, head up
    m, t, up = worm(g, [(0, -9, 3), (0, -2, -3), (0, 8, -7.5), (0, 19, -10)], [11.5, 13.2, 12.8, 8.4], "Head_body", FUR, flat=(1, 1, 1.08))
    g.fill(m & (z < -13), col=DARK)
    tummy = m & (up > 0.36) & (ax < 9.4 - 0.10 * np.abs(y - 6))
    g.fill(tummy, col="8E7CE4")
    g.fill(tummy & (ax < 7.0 - 0.10 * np.abs(y - 6)), col="B4A2F6")
    # head
    h = ((ax / 12.4) ** 2.3 + (np.abs(y + 8.5) / 10) ** 2.3 + (np.abs(z - 16) / 10.4) ** 2.3) <= 1
    g.fill(h, "Head", FUR)
    g.fill(h & (z > 23.5), col=LIGHT)
    f = front_skin(g) & h | h & g.skin() & (y > -7)
    face = f & ((ax / 10.6) ** 2 + ((z - 14.0) / 7.8) ** 2 < 1)
    g.fill(face, col=PALE)
    g.fill(face & (z < 10), col="E4DAFF")
    g.fill(f & (ax < 1.6 + 0.0 * z) & (z > 19) & (z < 23), col=PALE)
    g.ball((8.8, -8, 25), (3.2, 2.2, 3.0), "Head_ear", FUR)
    g.fill(g.pick("_ear$") & (y > -7.6) & (np.hypot(ax - 8.8, z - 25) < 1.7), col="E08AC8")
    mz = g.ball((3.0, 0.8, 11.2), (4.2, 3.6, 3.5), "Head_muzzle", "F2ECFF")
    g.ball((0, 3.2, 14.0), (2.7, 1.9, 1.8), "Head_nose", "241C48")
    g.fill(g.pick("_nose$") & front_skin(g) & (np.abs(x - 0.9) < 0.8) & (z > 14.2), col="9A90D8", flat=True)
    q = front_skin(g) & (y > -1)
    g.fill(q & (ax < 0.6) & (z > 10) & (z < 12.6), col="4A3A80", flat=True)
    g.fill(q & (ax < 4.0) & (np.abs(z - (9.4 + 0.10 * x * x)) < 0.6), col="4A3A80", flat=True)
    g.fill(q & (ax < 1.7) & (np.abs(z - 8.4) < 0.6), col="FF8AA8", flat=True)
    g.fill(front_skin(g) & face & (np.hypot((ax - 8.6) * 0.8, z - 10.8) < 1.4), col="FF9CC8", flat=True)
    for z1, z0 in ((13.4, 11.2), (6.0, 9.6)):
        g.tube([(3.0, 1.0, 11.2), (6.0, 2.4, z0), (11.5, 3.6, (z0 + z1) / 2 + 0.4), (17.5, 2.2, z1)], 0.98, "Whisker", "FFFFFF", over=False)
    # stars in the fur
    rs = np.random.RandomState(12)
    fur = g.skin() & g.pick("^Head(_body)?$") & (np.abs(g.col - rgb(FUR)).sum(-1) < 90)
    ids = np.argwhere(fur & (x >= 0))
    for k in rs.permutation(len(ids))[:24]:
        i = tuple(ids[k])
        g.col[i], g.flat[i] = rgb(["FFF6C8", "C8C0FF", "8E84F0"][k % 3]), True
    # the moon rock in both paws
    rock = g.ball((0, 9.6, 6.6), (5.6, 5.2, 4.9), "Head_rock", "C4C8DA")
    g.fill(rock & (z < 5), col="9498B4")
    g.fill(rock & (z > 10.6), col="E8EAF6")
    for a, b, r in ((1.6, 7.8, 1.5), (-2.4, 5.4, 1.2), (2.8, 4.4, 0.9)):
        g.fill(front_skin(g) & rock & (np.hypot(x - a, z - b) < r), col="7C80A0")
    g.tube([(11.2, -3.5, 4.6), (13.4, 3.4, 3.4), (8.0, 9.4, 6.6)], [3.6, 3.3, 2.9], "Head_paw", LIGHT, over=False)
    g.fill(g.pick("_paw$") & (ax < 9.4) & (y > 6), col=PALE)
    g.fill(g.pick("_paw$") & front_skin(g) & (ax < 8.8) & (y > 9) & (np.abs(z - 6) < 0.6), col="8E7CE4")
    # the star on its belly: a shell of light with a crack
    c, U, V = np.array([0, 21.0, -2.6]), (1, 0, 0), (0, -0.55, 1)
    o = []
    for k in range(10):
        a, r = math.pi * k / 5, (8.4 if k % 2 == 0 else 4.4)
        o.append((math.sin(a) * r, math.cos(a) * r))
    for sc, th, cc, mt in ((1.0, 4.4, "FFB92E", 0), (0.80, 5.6, "FFE27A", 0), (0.46, 6.6, "FFF6C0", 1)):
        s_ = fin(g, c, U, V, [(a * sc, b * sc) for a, b in o], "Head_star", cc, smooth=False, thick=th, over=True)
        g.mat[s_], g.flat[s_] = mt, bool(mt)
    # feet up: broad paddles with toes
    fin(g, (8.6, 20, -8), (0.32, 0.30, 1), (1, 0, 0), [(-2, -2.6), (4, -4.2), (10, -4.6), (12.4, -2.8), (11.4, -1.4), (13.0, 0), (11.4, 1.4), (12.2, 3.0), (9.6, 4.6), (4, 3.8), (-2, 2.4)], "Fin_feet_L", LIGHT, thick=3.2, ray=FUR, rays=5, smooth=False)
    k = g.pick("^Fin_feet")
    pad = front_skin(g) & k
    g.fill(pad & (np.hypot(ax - 10.0, (z + 3.4)) < 2.2), col="E08AC8")
    # the tail, a thick rudder
    worm(g, [(0, 17, -14), (0, 24, -17.4), (0, 31, -17), (0, 35, -14.6)], [4.0, 4.6, 4.2, 1.6], ["Tail1_0", "Tail1_1"], FUR, over=False, flat=(0.8, 1, 1.7))
    tl = g.pick("^Tail1")
    g.fill(tl & upper_skin(g) & (ax < 3) & (np.floor(y) % 3 == 0), col=LIGHT)
    g.fill(tl & (y > 32.6), col=PALE)
    g.mirror()


TWEAKS["Star-Cracker Otter"] = cells("front", (-18, -19, -21), (18, 36, 29), otter, eye(front_eyes(5.6, 1.5, 17.4), 3.85, "7A5CF0", pupil="1A1440", bulge=4), res=54, tones={"scales": 0, "grain": 0.0, "dither": 0.0, "calm": 0.9, "light": 0.45, "edge": 0.2, "crease": 0.5, "rays": 0.4})


# ------------------------------------------------------------------------------------------------ Arcade Hermit
def arcade(g):
    x, y, z = C(g)
    ax = np.abs(x)
    side = [(7.5, -8), (7.5, 4), (11.5, 5.6), (11.5, 8.4), (5.6, 10.6), (2.0, 25.6), (6.6, 27.0), (6.6, 35), (4, 36.6), (-10, 36.6), (-10, -8)]
    o = np.array(side, float)
    prof = inside(o, y, z)
    core = prof & (ax < 9.6)
    g.fill(core, "Head", "3B2F72")
    # side boards: a little bigger than the rest, dark with a bright edge and stripes
    big = nd.binary_dilation(prof, np.ones((1, 3, 3))) & (z > -8.2)
    sb = big & (ax > 9.4) & (ax < 11.4)
    g.fill(sb, "Head_board", "43358A")
    e = sb & ~nd.binary_erosion(big, np.ones((1, 3, 3)))
    g.fill(e, col="FF4F9A")
    s = side_skin(g) & sb & ~e
    w = y * 0.7 + z
    for a, c in ((8, "FF4F7B"), (11.2, "FFE45C"), (14.4, "2AD4E8")):
        g.fill(s & (np.abs(w - a) < 1.25), col=c)
    g.fill(s & (np.hypot(y + 2.6, z - 27) < 4.0), col="2AD4E8")
    g.fill(s & (np.hypot(y + 2.6, z - 27) < 2.4), col="FFE45C")
    # the lit sign with a zigzag
    f = front_skin(g) & core
    sign = f & (z > 27.2) & (z < 35) & (ax < 8.8)
    g.fill(sign, "Head_sign", "FFF0A0", mat=1, flat=True)
    zig = 31.1 + 2.1 * (2 * np.abs(((x + 60) / 7.2) % 1 - 0.5) - 0.5) * 2
    g.fill(sign & (np.abs(z - zig) < 1.0), "Head_sign", "FF4F7B", mat=0, flat=True)
    g.fill(sign & ((z < 28) | (z > 34)), "Head_sign", "FF4F7B", mat=0)
    # the slanted screen with its frame
    scr = f & (z > 10.8) & (z < 25.4) & (ax < 9)
    g.fill(scr, col="14102C")
    g.fill(scr & ((ax > 8) | (z < 11.8) | (z > 24.6)), col="6A58B8")
    inn = scr & (ax < 8) & (z > 11.8) & (z < 24.6)
    g.fill(inn, "Head_screen", "15304E", flat=True)
    g.fill(inn & (np.floor(z) % 2 == 0), "Head_screen", "1B3C60", flat=True)
    eye_ = inn & (np.abs(ax - 4.0) < 1.6) & (z > 17.4) & (z < 22.6)
    g.fill(eye_, "Head_screen", "5CF4FF", mat=1, flat=True)
    g.fill(inn & (x - np.where(x > 0, 4.0, -4.0) > 0.4) & eye_ & (z > 20.6), "Head_screen", "FFFFFF", mat=0, flat=True)
    sm = inn & (ax < 3.6) & (np.abs(z - (13.4 + 0.12 * x * x)) < 0.75)
    g.fill(sm, "Head_screen", "5CF4FF", mat=1, flat=True)
    g.fill(inn & (np.abs(ax - 6.6) < 0.7) & (np.abs(z - 15.6) < 0.7), "Head_screen", "FF6AA0", mat=0, flat=True)
    # control board: stick and three buttons
    u = upper_skin(g) & core & (z < 11.5) & (y > 5)
    g.fill(u, col="FF4F9A")
    g.fill(u & (y > 10.6), col="FFA0CC")
    g.tube([(4.8, 8.6, 9), (4.8, 9.2, 13)], 0.8, "Head_stick", "C8D2E0")
    g.ball((4.8, 9.3, 14), 2.0, "Head_stick", "FF3A3A")
    for a, c in ((0.2, "FFE45C"), (-3.4, "2AD4E8"), (-7.0, "8CFF6A")):
        g.fill((np.hypot(x - a, y - 8.6) < 1.5) & (z > 8) & (z < 11.4), "Head_button", c)
    # coin door
    d = f & (z < 3) & (z > -6) & (ax < 5)
    g.fill(d, col="5A4AA8")
    g.fill(d & (ax < 4) & (z < 2) & (z > -5), col="2A2154")
    g.fill(d & (np.abs(ax - 2) < 0.6) & (z > -2.4) & (z < 1), col="FFB93C", flat=True)
    # the crab below
    b = (ax / 11.4) ** 2.4 + (np.abs(y - 0.6) / 11.6) ** 2.4 + (np.abs(z + 9.6) / 4.6) ** 2.4 <= 1
    b &= g.id == 0
    g.fill(b, "Head_crab", "FF7AA8")
    g.fill(b & (z < -11.4), col="FFC0D4")
    for i in range(3):
        yy = 6.0 - i * 6
        n = f"Leg{i + 1}"
        P = [(9, yy, -9.4), (17.4, yy * 1.25, -5.0), (21.6, yy * 1.4, -11.4), (22.4, yy * 1.5, -18)]
        g.tube(P[:2], [2.1, 2.0], n + "_0", "FF5C92", over=False)
        g.tube(P[1:], [2.0, 1.6, 0.7], n + "_1", "FF7AA8", over=False)
        g.ball(P[1], 2.4, n + "_1", "FFA0C4")
        g.fill(g.pick(f"^{n}_1") & (z < -15.4), col="8E2458")
    # the small claw (x > 0) and the big one with the red ball
    g.tube([(10, 7, -8), (16.4, 11.4, -3.6), (16.8, 13, 0.6)], [1.8, 1.8, 1.8], "Arm1_0", "FF5C92", over=False)
    c = ((x - 17) / 3.8) ** 2 + ((y - 13.4) / 3.0) ** 2 + ((z - 5) / 5.4) ** 2 <= 1
    c &= ~((np.abs(x - 17.4) < 0.3 + 0.3 * (z - 5)) & (z > 5))
    g.fill(c, "Arm1_0", "FF7AA8")
    g.fill(c & (z > 7.6), col="FFC0D4")
    g.mirror()
    swap(g, {"Arm1": "Arm2", "Leg1": "Leg4", "Leg2": "Leg5", "Leg3": "Leg6"})
    # what is not the same on both sides: the stick stands left, buttons right; a big claw
    g.clear(g.pick("^Head_(stick|button)$"))
    g.fill(u & ((x < 0) | (x > 0)) & (g.id == 0), "Head", "FF4F9A")
    g.tube([(5.2, 8.6, 9), (5.2, 9.2, 13)], 0.8, "Head_stick", "C8D2E0")
    g.ball((5.2, 9.3, 14), 2.0, "Head_stick", "FF3A3A")
    for a, c in ((0.4, "FFE45C"), (-3.2, "2AD4E8"), (-6.8, "8CFF6A")):
        g.fill((np.hypot(x - a, y - 8.6) < 1.5) & (z > 8) & (z < 11.4), "Head_button", c)
    g.clear(g.pick("^Arm2_0"))
    g.tube([(-10, 7, -8), (-18, 11, -4), (-20, 12.6, 3)], [2.3, 2.5, 2.5], "Arm2_0", "FF5C92", over=False)
    c = ((x + 20) / 7.2) ** 2 + ((y - 13) / 4.6) ** 2 + ((z - 11) / 8.6) ** 2 <= 1
    c &= ~((np.abs(x + 19.0) < 0.5 + 0.34 * (z - 11)) & (z > 11))
    g.fill(c, "Arm2_1", "FF7AA8")
    g.fill(c & (z > 15), col="FFC0D4")
    g.fill(c & (z < 6), col="FF5C92")
    g.fill(c & front_skin(g) & (np.hypot(x + 22, z - 9) < 1.3), col="FFC0D4")
    g.tube([(-20, 13, 12), (-19.4, 13, 21)], 0.95, "Arm2_1", "C8D2E0")
    g.ball((-19.4, 13, 23), 3.3, "Arm2_1", "FF3A3A")
    g.fill(g.pick("^Arm2_1") & (np.hypot(np.hypot(x + 18.6, y - 15), z - 24.4) < 1.5), col="FFFFFF", flat=True)


TWEAKS["Arcade Hermit"] = cells("front", (-28, -13, -19), (28, 18, 38), arcade, False, res=57, tones=CLEAN)


# ------------------------------------------------------------------------------------------------ Solar Sailfish
def solar_sail(g):
    x, y, z = C(g)
    ax = np.abs(x)
    b = Body([(17, 1.8, -2.0, 1.4), (13, 3.6, -3.8, 3.4), (6, 4.8, -5.4, 4.8), (-4, 4.6, -5.0, 4.6), (-14, 3.0, -3.2, 3.2), (-22, 1.5, -1.5, 1.7)], tail=1)
    m, v = b.fill(g, "Body", "2A3E8C", p=2.2)
    for lo, hi, c in ((-9, -0.55, "FFFFFF"), (-0.55, -0.2, "D4DEF4"), (0.35, 0.75, "21306F"), (0.75, 9, "182456")):
        g.fill(m & (v >= lo) & (v < hi), col=c)
    g.fill(side_skin(g) & m & (np.abs(z - 0.2 - 0.03 * y) < 0.6) & (y < 6), col="F2C23E")
    k = side_skin(g) & m & (v > -0.1) & (y < 4)
    g.fill(k & (np.floor(y) % 5 == 0) & (z > 0.8), col="4A66C8")
    # the bill: a long needle
    g.tube([(0, 15, -0.2), (0, 24, 0.8), (0, 36, 2.0)], [2.0, 1.2, 0.6], "Snout", "2A3E8C", over=False)
    s = g.pick("^Snout")
    g.fill(s & (y > 31), col="FFE27A")
    g.fill(s & (np.floor(y) % 4 == 0) & (y < 31), col="4A66C8")
    g.tube([(0, 14, -2.4), (0, 21, -1.4)], [1.4, 0.6], "Snout", "D4DEF4", over=False)
    # the sail: panels of gold foil between dark masts, taller than anything else
    top = np.interp(y, [-21, -19.5, -8, 3, 10.4, 12.6], [15, 17, 28, 35, 33, 22])
    base = np.interp(y, [-22, -14, 0, 8, 14], [1, 2.6, 4, 4, 2.6])
    ed = (y > -21) & (y < 12.6)
    foil = ed & (z > base) & (z < top) & (ax < 0.6)
    pu, pv = (y + 21) / 4.8, (z + 1.5 * np.sin(y * 0.1)) / 5.0
    iu, iv = np.floor(pu), np.floor(pv)
    fu, fv = pu % 1, pv % 1
    g.fill(foil, "Body_sail", "F2C040")
    tone = (iu * 3 + iv * 5) % 7
    for i, c in enumerate(("F6BC34", "FFCB48", "EAA428", "FFD052", "F8C03C", "DE9420", "FFD866")):
        g.fill(foil & (tone == i), col=c)
    g.fill(foil & (fu + fv > 1.05) & (fu + fv < 1.36), col="FFEC94")
    g.fill(foil & (fv < 0.2), col="A86A18")
    # a streak of sun runs over it
    g.fill(foil & (np.abs((z - 21) - (y - 0) * 0.9) < 1.3) & (fv > 0.2), mat=1, col="FFF8D0", flat=True)
    mast = ed & (fu < 0.21) & (z > base - 1) & (z < top + 2.2) & (ax < 1.6)
    g.fill(mast & ((ax < 0.6) | (np.floor(z) % 5 != 4)), "Body_sail", "2B2F52", mat=0, flat=False)
    g.fill(foil & (z > top - 1.2) & ~mast, "Body_sail", "FFF0B8", mat=0, flat=False)
    # crescent tail with gold edges
    for q in (1, -1):
        upfin(g, -20.5, 0, [(1.4, 0), (-1, q * 3.4), (-6, q * 9), (-12, q * 14.6), (-15.4, q * 16), (-11.4, q * 9.4), (-8.4, q * 4), (-7.6, 0)], "Spine1_3_fin", "2A3E8C", rim="F2C23E", rimw=1.3, thick=2, skip=0.2, over=True)
    fin(g, (4.2, 7, -3), (0.55, -1, -0.5), (0, -0.4, 1), [(-1, 1.6), (4, 2.6), (12, 0.6), (13.4, -1.2), (5, -2), (-1, -1.6)], "Fin_pectoral_L", "2A3E8C", rim="F2C23E")
    g.tube([(1.6, 5.4, -5), (2.6, 0, -10), (3.0, -6, -13.4)], [0.9, 0.8, 0.7], "Body_keel", "F2C23E", over=False)
    upfin(g, -12, -2.4, [(2, 0), (-1, -4), (-5, -6.4), (-5, -3), (-4.4, 0)], "Body_analfin", "2A3E8C", rim="F2C23E")
    smile(g, 11.6, 18, -2.0, 1.2, col="101A44")
    g.fill(side_skin(g) & m & (np.abs(y - 5.4 + 0.07 * z * z) < 0.6) & (np.abs(z) < 4), col="101A44")
    parts(g, "Spine1", [4.6, -5, -14])
    g.mirror()


TWEAKS["Solar Sailfish"] = cells("side", (-14, -37, -18), (14, 37, 38), solar_sail, eye(side_eyes(10.4, 0.7, 4), 3.35, "FFC42E", pupil="0E1436", bulge=3), res=68, tones={**CLEAN, "rays": 0.0, "edge": 0.4})


# ------------------------------------------------------------------------------------------------ Knockout Shrimp
def knockout(g):
    x, y, z = C(g)
    ax = np.abs(x)
    TEAL, GREEN, ORANGE, GOLD = "18B89A", "7FD84A", "FF7A30", "FFD24A"
    # plates one over the other, each flares out at its lower edge
    a = np.arctan2(x, y)
    def plate(z0, z1, r0, r1, cy, piece, c, edgec, dep=0.86):
        t = np.clip((z1 - z) / (z1 - z0), 0, 1)
        r = r0 + (r1 - r0) * t ** 0.7
        k = (z > z0) & (z <= z1) & ((ax / r) ** 2.2 + (np.abs(y - cy) / (r * dep)) ** 2.2 <= 1)
        g.fill(k, piece, c)
        g.fill(k & (z < z0 + 1.1), col=edgec)
        # pale belly plates in front
        g.fill(k & (y > cy) & (ax < r * 0.40), col="FFE0A0")
        g.fill(k & (y > cy) & (ax < r * 0.40) & (z < z0 + 1.1), col="F0B05C")
        return k
    plate(7.5, 14, 9.6, 12.6, 0, "SpineV1_0", TEAL, GREEN)
    plate(2.0, 7.5, 10.2, 11.6, 0, "SpineV1_0", TEAL, GREEN)
    plate(-9.4, -4.0, 8.4, 9.4, -0.6, "SpineV1_1", TEAL, ORANGE)
    plate(-14.0, -9.4, 7.2, 8.2, -1.6, "SpineV1_2", GREEN, ORANGE)
    plate(-18.2, -14.0, 5.8, 6.8, -3.0, "SpineV1_2", TEAL, ORANGE)
    plate(-22.0, -18.2, 4.4, 5.4, -4.6, "SpineV1_3", GREEN, ORANGE)
    # champion belt
    for r, lo, hi, c in ((10.2, -4.2, 2.2, "E8303A"), (10.9, -4.2, -3.0, GOLD), (10.9, 1.0, 2.2, GOLD)):
        g.fill((z > lo) & (z <= hi) & ((ax / r) ** 2.2 + (np.abs(y + 0.2) / (r * 0.9)) ** 2.2 <= 1), "SpineV1_1_belt", c)
    pl = (y > 6) & (y < 11.8) & (np.hypot(x, (z + 1) * 1.05) < 6.6)
    g.fill(pl, "SpineV1_1_belt", GOLD)
    g.fill(pl & (np.hypot(x, (z + 1) * 1.05) < 5.2) & front_skin(g), col="E8303A")
    star(g, (0, 11.8, -1.0), 5.2, 1, 2.6, "SpineV1_1_belt", "FFFFFF", inner=0.5)
    g.box((8.4, 5.0, -3), (10.6, 8.0, 1), "SpineV1_1_belt", GOLD, over=False)
    # head
    h = ((ax / 10.8) ** 2.4 + (np.abs(y - 1) / 9.6) ** 2.4 + (np.abs(z - 18.6) / 7.6) ** 2.4) <= 1
    g.fill(h, "Head", TEAL)
    g.fill(h & (z > 22.4), col="4ADCB8")
    g.fill(h & (z < 17.6) & (y > 1), col="FFE0A0")
    # headband with two long feelers that stream away like ribbons
    hb = ((ax / 11) ** 2.3 + (np.abs(y - 1) / 10) ** 2.3 <= 1) & (z > 22.4) & (z < 24.6)
    g.fill(hb, "Head_band", "E8303A")
    g.fill(hb & (z > 23.6), col="FF6A60")
    g.ball((0, 10.4, 23), (2.0, 1.4, 2.0), "Head_band", GOLD)
    worm(g, [(8.6, -3, 23), (15, -8, 27), (20, -9, 24.6), (25, -11, 30)], [1.3, 1.2, 1.1, 0.8], "Antenna", ["E8303A", "FF6A60", GOLD], over=False)
    # crest between the eyes
    upfin(g, -1, 24, [(4, 0), (3, 5), (0, 8), (-4, 9), (-3, 4), (-5, 0)], "Crest", ORANGE, rim=GOLD, thick=3)
    # eyes on stalks
    g.tube([(5, 2.4, 23.5), (6.8, 3.4, 28)], 2.0, "Head_stalk", GREEN)
    g.ball((7.2, 3.4, 31.4), (5.4, 5.0, 5.2), "Head_stalk", TEAL)
    g.fill(g.pick("_stalk$") & (z > 34.6), col=ORANGE)
    # a sure smile, mouth legs like a moustache
    f = front_skin(g) & h
    g.fill(f & (ax < 5.0) & (z < 17.8 + 0.04 * x * x) & (z > 14.4 + 0.16 * x * x), col="5A1420", flat=True)
    g.fill(f & (ax < 3.6) & (z > 16.6) & (z < 17.8), col="FFFFFF", flat=True)
    g.fill(front_skin(g) & h & (np.hypot((ax - 7.6) * 0.8, z - 18.0) < 1.5), col="FF8A6A", flat=True)
    # small walking legs on both sides of the tail
    for i, zz in enumerate((-7.4, -12)):
        g.tube([(6.6 - i, 5.4 - i, zz), (10.4 - i, 8.4 - i, zz - 2.4), (10.4 - i, 8.0 - i, zz - 6)], [1.2, 1.1, 0.7], f"SpineV1_{i + 1}", ORANGE, over=False)
    # arms and the meteor gloves
    g.tube([(9.4, 1, 10), (15.6, 0.4, 5.4)], [3.0, 2.8], "Arm1_0", GREEN, over=False)
    g.tube([(15.6, 0.4, 5.4), (17.6, 6.4, 8.4)], [3.0, 3.0], "Arm1_0", TEAL, over=False)
    g.ball((15.6, 0.0, 5.4), 3.5, "Arm1_0", ORANGE)
    c = np.array([20.0, 12.6, 11.4])
    u = np.stack([x - c[0], y - c[1], z - c[2]], -1)
    d = np.linalg.norm(u, axis=-1)
    n = u / np.maximum(d[..., None], 1e-6)
    lump = 9.0 + 0.55 * np.sin(5 * n[..., 0] + 2) + 0.5 * np.sin(6 * n[..., 2] + 4 * n[..., 1])
    gl = d < lump
    g.fill(gl, "Arm1_1", "4A4152")
    g.fill(gl & (n[..., 2] > 0.55), col="665A70")
    g.fill(gl & (n[..., 2] < -0.5), col="342C3E")
    # cracks: the borders between a few cells on the ball
    seeds = np.random.RandomState(9).normal(size=(9, 3))
    seeds /= np.linalg.norm(seeds, axis=1)[:, None]
    dd = np.sort(np.arccos(np.clip(n @ seeds.T, -1, 1)), -1)
    crack = gl & g.skin() & (dd[..., 1] - dd[..., 0] < 0.075)
    g.fill(crack, "Arm1_1", "FF8A2A", mat=1, flat=True)
    g.fill(gl & g.skin() & (dd[..., 1] - dd[..., 0] < 0.17) & ~crack, col="8E3A2A")
    ring(g, (17.8, 6.2, 8.6), (0.12, 0.8, 0.5), 3.4, (1.5, 1.3), "Arm1_1", GOLD, over=False)
    # the fan tail, spread wide behind
    for t, L, w, cc in ((0, 15, 4.2, TEAL), (42, 18, 4.6, GREEN), (80, 18, 4.4, ORANGE)):
        t = math.radians(t)
        U, V = (math.sin(t), -0.35, -math.cos(t) * 0.75), (math.cos(t), 0, math.sin(t))
        fin(g, (0.6 * math.sin(t), -5.4, -20.4), U, V, [(1, -1.6), (L * 0.6, -w), (L * 0.92, -w * 0.8), (L, 0), (L * 0.92, w * 0.8), (L * 0.6, w), (1, 1.6)], "SpineV1_3_fin", cc, rim=GOLD, thick=1.6)
    g.mirror()
    swap(g, {"Arm1": "Arm2"})


TWEAKS["Knockout Shrimp"] = cells("front", (-30, -20, -36), (30, 23, 38), knockout, eye(front_eyes(7.4, 7.6, 31.4), 3.85, "FF5630", pupil="101820", bulge=4, lid=0.2), res=64, tones={**SOFT, "grain": 0.0, "dither": 0.0, "calm": 0.9})


# ------------------------------------------------------------------------------------------------ Fake-Out Shark
def fake_out(g):
    x, y, z = C(g)
    ax = np.abs(x)
    LINE, MID, DEEP, PALE = "8CF0FF", "43D9FF", "2AA6E8", "D8FCFF"
    b = Body([(33, 5.0, 1, 6), (27, 8.6, -7, 9.4), (17, 11, -11, 12.4), (5, 11, -11, 13), (-8, 8.4, -8, 11), (-20, 4.6, -3, 7.6), (-28, 2.2, 0.6, 4.8)], straight=True)
    m, v = b.fill(g, "Body", MID, p=3.6, mat=2)
    lower = m & (y > 27) & (z < -3)
    # the mouth: jaws wide open
    k = np.clip((y - 13) / 18, 0, 1)
    zu, zl = 0.6 + 2.2 * k, -0.4 - 9.4 * k
    jaw = (y > 12) & (y < 32 - 1.5 * (ax / 9) ** 2) & (z > zl - 3.4) & (z <= zl) & (ax < 9.2 - 3.4 * k ** 2)
    g.clear(m & (y > 13) & (z < zu))
    g.fill(jaw, "Body", MID, mat=2)
    hole = (y > 11) & (y < 14.5) & (z < 1) & (z > -8) & (ax < 8.4) & (g.id > 0)
    g.fill(hole & (np.abs(z + 1.5) < 4 + (y - 11)), col="1450A8")
    g.fill((ax < 4.4) & (y > 13) & (y < 26) & (z < zu) & (z > zl) & (g.id == 0), "Body", "0C3C98", mat=0)
    tg = (((ax / 4.6) ** 2 + ((y - 20) / 7.5) ** 2) < 1) & (np.abs(z - zl - 0.9) < 1.1)
    g.fill(tg, "Body", "FF9AD0", mat=2)
    # belly pale, back deep, bright scan lines
    al = g.pick("^Body$")
    g.fill(al & (z > 7.4), col=DEEP)
    g.fill(al & (v < -0.5) & (y < 14), col=PALE)
    g.fill(jaw, col=DEEP)
    fins = []
    fins.append(upfin(g, 3, 9, [(8, 0), (3, 8), (-3, 16), (-7, 17.4), (-6.6, 9), (-5, 4), (-7, 0)], "Body_fin", DEEP, thick=2, smooth=False, mat=2))
    for q, L in ((1, 19), (-1, 12)):
        fins.append(upfin(g, -26, 2.6, [(2, 0), (-1.5, q * 4), (-7, q * L * 0.8), (-10, q * L), (-11, q * L * 0.86), (-7, q * 5), (-6, 0)], "Body_tailfin", DEEP, thick=2, smooth=False, mat=2, over=True))
    fins.append(fin(g, (9.4, 8, -6), (0.85, -0.5, -0.30), (0, -1, 0), [(-1, -4), (6, -2), (14, 4), (15, 8), (8, 6), (-1, 5)], "Fin_pectoral_L", DEEP, thick=2, smooth=False, mat=2))
    fins.append(upfin(g, -15, -3.4, [(2, 1), (-1, -4), (-5, -6), (-5, 1)], "Body_fin", DEEP, thick=2, smooth=False, mat=2))
    allm = g.pick("^(Body|Fin)")
    g.fill(allm & (np.floor(z / 1.0) % 4 == 0), col=LINE)
    g.fill(allm & g.skin() & (np.floor(z) % 12 == 4), col="E8FFFF")
    # gills
    for a in (9.4, 6.8, 4.2):
        g.fill(side_skin(g) & al & (np.abs(y - a) < 0.6) & (np.abs(z - 0.6) < 3.6), col="1C7CC8")
    # silly big teeth
    for i, yy in enumerate((15.8, 21.6, 27.4)):
        kk = np.clip((yy - 13) / 18, 0, 1)
        w = np.interp(yy, [16, 24, 29, 33], [10.2, 9.0, 7.4, 5.2])
        z0, L = 0.6 + 2.2 * kk, (4.4, 7.2, 7.6)[i]
        t = (z0 + 0.6 - z) / L
        g.fill((t > 0) & (t < 1) & (np.abs(y - yy) < 2.5 * (1 - t) + 0.35) & (np.abs(ax - w + 1.4) < 1.3), "Teeth", "F4FFFF", mat=0)
        z1, L = -0.4 - 9.4 * np.clip((yy + 2.9 - 13) / 18, 0, 1), (2.6, 4.6, 5.0)[i]
        t = (z - z1 + 0.6) / L
        g.fill((t > 0) & (t < 1) & (np.abs(y - yy - 2.9) < 1.9 * (1 - t) + 0.35) & (np.abs(ax - w + 3.0) < 1.2), "Teeth", "F4FFFF", mat=0)
    for a in (2.4,):
        t = (3.0 + 0.6 - z) / 7.0
        g.fill((t > 0) & (t < 1) & (np.abs(ax - a) < 2.0 * (1 - t) + 0.35) & (np.abs(y - 31.4) < 1.2), "Teeth", "F4FFFF", mat=0)
        t = (z + 9.6) / 4.6
        g.fill((t > 0) & (t < 1) & (np.abs(ax - a) < 1.8 * (1 - t) + 0.35) & (np.abs(y - 30.0) < 1.2), "Teeth", "F4FFFF", mat=0)
    # its edges fall apart into pixels
    r = np.random.RandomState(5)
    for a in ((0, -39.4, 20.4, 1), (0, -41, 14, 0.8), (0, -38.6, 9, 1.2), (0, -40.6, -5, 1), (0, -38, -10.6, 0.8), (0, -34, 4.4, 1.2), (0, -8.4, 25, 1), (0, -11, 20.4, 1.2), (0, -7.4, 15, 0.8)):
        g.box((a[0] - a[3], a[1] - a[3], a[2] - a[3]), (a[0] + a[3], a[1] + a[3], a[2] + a[3]), "Spine1_3_bit" if a[1] < -20 else "Spine1_1_bit", ("8CF0FF", "43D9FF", "D8FCFF")[r.randint(3)], over=False, mat=2)
    bite = r.rand(*g.shape)
    for f_ in fins[:3]:
        e = f_ & ((np.roll(g.id, 1, 1) == 0) & (np.floor(z / 2) % 3 == 0))
        g.clear(e | (np.roll(e, 1, 1) & f_))
    parts(g, "Spine1", [11, 0, -11, -22])
    # ---------------- the truth: a very small shrimp with a projector
    P = (0, 3.0, -21.0)
    cone = (z > P[2]) & (z < -8) & (np.hypot(x, (y - P[1]) * 0.8) < 1.6 + (z - P[2]) * 0.62) & (g.id == 0)
    g.fill(cone, "Spine1_0_ray", "D8FCFF", mat=2)
    n0 = "Spine1_0_shrimp"
    s, t, up = worm(g, [(0, 11.4, -28.4), (0, 6, -27.6), (0, 0, -27.4), (0, -5, -29.4), (0, -7.4, -33.4)], [3.0, 3.9, 3.8, 3.0, 2.0], n0, "FF8A3C")
    g.ball((0, 11.6, -28.2), (4.0, 4.4, 3.8), n0, "FF9A48")
    g.fill(s & (up < -0.4), col="FFD2A0")
    g.fill(s & (np.floor(t * 22) % 3 == 0) & (t > 0.3), col="E05A20")
    g.fill(s & (up > 0.55) & (t < 0.3), col="FFA85C")
    fin(g, (0, -7.4, -33.6), (0, -0.7, -0.8), (1, 0, 0), [(0, -1.4), (3, -3.6), (6, -4.2), (5.2, 0), (6, 4.2), (3, 3.6), (0, 1.4)], n0, "FF8A3C", rim="FFD2A0", smooth=False, thick=1.6)
    for a in (6.4, 3.0, -0.4):
        g.tube([(2.2, a, -30.4), (3.4, a - 0.6, -34)], 0.75, n0, "E05A20", over=False)
    worm(g, [(1.6, 13.4, -26.6), (3.4, 17.6, -24), (5.0, 21, -25.4)], 0.62, n0, "E05A20", over=False)
    # projector
    lathe(g, [(-24.4, 3.6), (-21.8, 3.6)], (0, 3.0), n0, "3A4264")
    lathe(g, [(-22.4, 2.8), (-20.6, 2.8)], (0, 3.0), n0, "8E9AB8", over=False)
    g.fill((z > -21.4) & (z < -20) & (np.hypot(x, y - 3) < 1.8), n0, "E8FFFF", mat=1, flat=True)
    g.mirror()
    # one claw holds the remote, the other one is empty
    for w, h in ((1, 0), (-1, -4.6)):
        g.tube([(w * 2.4, 9.6, -30), (w * 6.4, 13.0, -30.4), (w * 7.4, 15.0, -26.4 + h)], [1.1, 1.0, 1.0], n0, "FF8A3C", over=False)
        g.ball((w * 7.4, 15.4, -25.6 + h), (1.9, 1.9, 1.7), n0, "FFA85C")
    g.box((5.8, 14.0, -25), (9.0, 17.0, -18.6), n0, "2A3052")
    g.fill((x > 5) & g.pick("shrimp$") & (np.abs(z + 20.4) < 0.9) & (np.abs(x - 7.4) < 0.9) & (y > 13.8), col="FF3A3A", flat=True)
    g.fill((x > 5) & g.pick("shrimp$") & (np.abs(z + 22.8) < 0.6) & (y > 13.8) & (z > -24), col="8CF0FF", flat=True)
    # its little face
    k = g.pick("shrimp$")
    for w in (1, -1):
        g.box((w * 2.4, 10.4, -29.4), (w * 4.9, 14.4, -25.4), n0, "FFFFFF", flat=True)
        g.box((w * 3.4, 11.4, -28.4), (w * 4.9, 14.4, -26.2), n0, "14182C", flat=True)
        g.box((w * 3.4, 13.4, -27.2), (w * 4.9, 14.4, -26.2), n0, "FFFFFF", flat=True)
    g.glass.update({"Head": 40, "Spine1_0": 40, "Spine1_1": 40, "Spine1_2": 40, "Spine1_3": 40, "Spine1_0_fin": 78, "Spine1_1_fin": 45, "Spine1_2_fin": 45, "Spine1_3_fin": 45, "Fin_pectoral_L": 45, "Fin_pectoral_R": 45})


TWEAKS["Fake-Out Shark"] = cells("side", (-24, -43, -39), (24, 34, 28), fake_out, eye(side_eyes(21.5, 6.6, 10), 3.85, "FF4A6A", bulge=4, lid=0.3), res=76, least=1, tones={**CLEAN, "grain": 0.0, "dither": 0.0, "light": 0.5})
