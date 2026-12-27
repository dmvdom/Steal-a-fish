"""Dream and space fish, group B: each one sculpted from nothing out of its own idea (no old shape files used)."""
import math

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

import voxfish as vf

INK = "1A1626"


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
    m = g.skin() & g.pick("^Head|^Mouth") & (Y >= y0) & (np.abs(Z - z - up * t ** bend) <= wide * g.h)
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


def plate(g, art, at, pal, piece, thick=1):
    """pixel art as a thin upright board in the y-z plane, left = nose side"""
    rows = art.strip("\n").split("\n")
    q = g.at(*at)
    H, W = len(rows), max(map(len, rows))
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch in pal:
                j, k = q[1] - (c - W // 2), q[2] + (H // 2 - r)
                for s in range(thick):
                    i = q[0] - (thick - 1) // 2 + s
                    if 0 <= i < g.shape[0] and 0 <= j < g.shape[1] and 0 <= k < g.shape[2]:
                        g.id[i, j, k], g.col[i, j, k] = g.piece(piece), rgb(pal[ch])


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


def side_eyes(y, z, x, r):
    return [((x, y, z), r, (1, 0, 0)), ((-x, y, z), r, (-1, 0, 0))]


def front_eyes(x, y, z, r):
    return [((x, y, z), r, (0, 1, 0)), ((-x, y, z), r, (0, 1, 0))]


def eye(at, r=2.9, **kw):
    """eye settings with the radius in pixels: 2.9 and 3.7 give clean pupils without iris, 3.85 with iris"""
    return {"at": at, "min": r, "max": r, "white": "FFFFFF", "bulge": 3, **kw}


SOFT = {"scales": 0, "grain": 0.6}


# ------------------------------------------------------------------------------------------------ jellies
def limbs(name, n):
    return [f"{name}_{i}" for i in range(n)]


def jelly_lamp(g):
    # a bedside lamp: pleated shade with a face, tassels, a warm bulb, a pull chain and a plug on its cord
    X, Y, Z = C(g)
    R, A = np.hypot(X, Y), np.arctan2(X, Y)
    t = np.clip((Z - 0.02) / 0.80, 0, 1)
    rad = 0.86 - 0.36 * t
    shade = (Z >= 0.0) & (Z <= 0.84) & (R <= rad)
    g.fill(shade, "Head", "FFE060")
    g.clear((R < rad - 0.16) & (Z < 0.5))
    m = g.pick("^Head$")
    g.col[m] = ramp(["FFF6A8", "FFE95C", "FFDC48", "FFC53A"], t[m] * 0.95)
    pleat = np.floor((A / (2 * math.pi) * 28 + 0.5)) % 2 == 0
    g.col[m & pleat] *= (0.97, 0.90, 0.72)
    g.fill((np.abs(Z - 0.03) < 0.075) & (R <= 0.92) & (R > 0.66), "Head_trim", "F08A3C")
    g.fill((np.abs(Z - 0.03) < 0.03) & (R <= 0.92) & (R > 0.86), "Head_trim", "FFC46A")
    g.fill((np.abs(Z - 0.85) < 0.06) & (R <= 0.49), "Head_trim", "F08A3C")
    # tassels all round
    for k in range(20):
        a = 2 * math.pi * (k + 0.5) / 20
        x, y = 0.86 * math.sin(a), 0.86 * math.cos(a)
        g.tube([(x, y, -0.02), (x, y, -0.17)], 0.03, "Head_fringe", "FFF4C8" if k % 2 else "FFC46A")
    # top knob
    g.tube([(0, 0, 0.88), (0, 0, 1.0)], 0.07, "Head_knob", "C8863A")
    g.ball((0, 0, 1.07), 0.11, "Head_knob", "FFE9A0")
    # bulb
    g.tube([(0, 0, 0.5), (0, 0, 0.1)], 0.15, "Head_socket", "C8863A")
    g.ball((0, 0, -0.10), (0.27, 0.27, 0.27), "Head_bulb", "FFF3A0", mat=1)
    # face
    smile2(g, 0.24, 0.15, 0.07)
    for s in (-1, 1):
        dab(g, (((X - s * 0.47) / 0.10) ** 2 + ((Z - 0.25) / 0.06) ** 2 <= 1) & (Y > 0) & g.skin(), "FF9A5C", flat=True)
    # tentacles
    k = 0
    for s in (1, -1):
        for y, x, zz in ((0.32, 0.52, -1.28), (-0.38, 0.40, -1.05)):
            k += 1
            pts = [(s * x, y, 0.06), (s * (x + 0.10), y, -0.30), (s * (x - 0.06), y, -0.62), (s * (x + 0.10), y, -0.95), (s * (x - 0.02), y + 0.02, zz)]
            m, t, _ = worm(g, pts, [0.085, 0.08, 0.06, 0.05], limbs(f"Arm{k}", 4), ["FFB83C", "FFDC5A", "FFF6B0"], over=False)
            g.ball((s * (x - 0.02), y + 0.02, zz), 0.085, f"Arm{k}_3", "F9A94A")
    # pull chain with a star, in front
    m, t, _ = worm(g, [(0, 0.74, 0.02), (0, 0.74, -0.82)], 0.03, limbs("Arm5", 2), "E8E8F4", over=False)
    dab(g, m & ((t * 7) % 1 < 0.45), "9AA2C8")
    star(g, (0, 0.74, -0.95), 0.19, 1, 0.10, "Arm5_2", "FFFFFF", "FFC93C")
    # the cord at the back, with a plug
    worm(g, [(0, -0.74, 0.02), (0.0, -0.70, -0.45), (0.0, -0.40, -0.85), (0, -0.52, -1.18)], 0.05, limbs("Arm6", 3), "8A5A3A")
    g.box((-0.12, -0.62, -1.38), (0.12, -0.42, -1.18), "Arm6_2_plug", "A86E44")
    for s in (-1, 1):
        g.tube([(s * 0.07, -0.52, -1.38), (s * 0.07, -0.52, -1.50)], 0.03, "Arm6_2_plug", "E8E8F4")


def smile2(g, z, w, up, col=INK, y=0.0, thick=0.55):
    """a smile on a face that looks forward: |x| up to w, its corners `up` higher"""
    X, Y, Z = C(g)
    m = front_skin(g) & (np.abs(X) <= w) & (np.abs(Z - z - up * (X / w) ** 2) <= thick * g.h) & (Y > y)
    dab(g, m, col, flat=True)
    return m


def front_skin(g):
    """the foremost solid cell of every line along y"""
    s = g.id > 0
    ahead = np.cumsum(s[:, ::-1], 1)[:, ::-1]
    return s & (ahead == 1)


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


def supernova(g):
    # an exploding star with a face; flames for tentacles; the shock wave runs round it as a ring
    X, Y, Z = C(g)
    c = np.array([0, 0, 0.35])
    hot = ["FFF08C", "FFE868", "FFDC3C", "FFA628", "FF6A20", "E23A20"]
    # rays: long and short ones, all round
    for k in range(16):
        a = 2 * math.pi * k / 16
        if k in (7, 8, 9):
            continue
        L, r = (1.20, 0.17) if k % 4 == 0 else (1.05, 0.15) if k % 2 == 0 else (0.80, 0.12)
        v = np.array([math.sin(a), 0, math.cos(a)])
        worm(g, [c + v * 0.35, c + v * L], [r, r * 0.72, 0.02], "Head_ray", "FF5A20")
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        v = np.array([math.sin(a) * 0.72, -0.70, math.cos(a) * 0.72])
        worm(g, [c + v * 0.3, c + v * 0.98], [0.16, 0.11, 0.02], "Head_ray", "FF5A20")
    worm(g, [c, c + (0, -1.0, 0)], [0.25, 0.18, 0.02], "Head_ray", "FF5A20")
    g.ball(c, (0.56, 0.52, 0.56), "Head", "FFD23C")
    m = g.pick("^Head")
    a = np.arctan2(X, Z - c[2])
    far = np.hypot(X, Z - c[2]) + 0.55 * np.clip(-Y, 0, 1) + 0.045 * np.sin(8 * a)
    g.col[m] = step(hot, np.clip(far[m] / 1.14, 0, 0.999))
    # shock wave: a tilted ring, low in front, high behind
    ax = np.array([0.0, 0.40, 1.0])
    o = c + (0, 0, -0.16)
    ring(g, o, ax, 0.99, (0.05, 0.03), "Head_ring", "FFF2A0", over=False, mat=1)
    ring(g, o, ax, 0.89, (0.05, 0.03), "Head_ring", "FF8A28", over=False)
    # face
    smile2(g, 0.12, 0.14, 0.07, col="8A1C20")
    for s in (-1, 1):
        dab(g, (((X - s * 0.38) / 0.085) ** 2 + ((Z - 0.17) / 0.055) ** 2 <= 1) & (Y > 0) & g.skin() & g.pick("^Head$"), "FF7A5C", flat=True)
    # flames
    k = 0
    for s in (1, -1):
        for x, y, z1, b in ((0.17, 0.20, -1.22, 0.10), (0.42, -0.10, -0.98, 0.16), (0.15, -0.34, -1.42, -0.12)):
            k += 1
            pts = [(s * x, y, -0.05), (s * (x + b), y, -0.35), (s * (x - b * 0.5), y, -0.65), (s * (x + b), y, z1)]
            worm(g, pts, [0.09, 0.115, 0.085, 0.02], limbs(f"Arm{k}", 3), ["FFF2A0", "FFDC3C", "FFA628", "FF6A20", "E23A20"], over=False)


def moonbeam(g):
    # a crescent moon is the bell; beams of moonlight hang from it, a star swings in the middle
    X, Y, Z = C(g)
    c1, r1, c2, r2 = 0.05, 1.0, -0.50, 0.92
    q1 = np.hypot(X, Z - c1) / r1
    q2 = np.hypot(X, Z - c2) / r2
    out, inn = (1 - q1) * r1, (q2 - 1) * r2
    d = np.minimum(out, inn)  # how deep inside the crescent
    moon = (d > 0) & (Z > -0.66) & (np.abs(Y) <= 0.44 * np.sqrt(np.clip(d / 0.24, 0, 1)) + 0.02)
    g.fill(moon, "Head", "E6ECFF")
    m = g.pick("^Head$")
    g.col[m] = step(["9DB2FF", "BCCBFF", "DCE5FF", "FFFFFF"], np.clip(0.18 + 0.5 * (Z[m] + 0.5) / 1.5 + 0.9 * out[m] * 0 + 0.25 * (inn[m] > 0.30), 0, 0.999))
    dab(g, m & (out < 1.3 * g.h) & (Z > -0.35), "FFE468")
    # craters
    for x, y, z, r in ((-0.62, 0.3, 0.50, 0.13), (0.70, 0.3, 0.42, 0.10), (0.44, 0.3, 0.76, 0.09), (-0.30, 0.3, 0.86, 0.07), (-0.84, 0.2, 0.08, 0.08), (0.88, 0.2, 0.05, 0.07)):
        for s in (1, -1):
            k = np.hypot(X - x, Z - z)
            sk = g.skin() & m & (Y * s > 0)
            dab(g, sk & (k < r + 0.9 * g.h) & (Z < z), "FFFFFF")
            dab(g, sk & (k < r), "8EA6F8")
            dab(g, sk & (k < r) & (Z > z + r * 0.3), "7088E4")
    # face
    smile2(g, 0.555, 0.12, 0.05)
    for s in (-1, 1):
        dab(g, (((X - s * 0.42) / 0.09) ** 2 + ((Z - 0.58) / 0.055) ** 2 <= 1) & (Y > 0) & g.skin(), "FF9FC0", flat=True)
    # nightlight star
    g.tube([(0, 0, 0.50), (0, 0, -0.10)], 0.02, "Head_string", "FFF3BF")
    star(g, (0, 0, -0.36), 0.27, 1, 0.16, "Head_star", "FFE060", "FFC93C")
    star(g, (0, 0, -0.36), 0.13, 1, 0.22, "Head_star", "FFF9D0", mat=1)
    # beams
    k = 0
    for s in (1, -1):
        for x, y, L, b in ((0.90, 0.0, 1.05, 0.10), (0.62, 0.16, 1.45, -0.10), (0.32, -0.14, 1.72, 0.10)):
            k += 1
            z0 = {0.90: -0.30, 0.62: 0.15, 0.32: 0.35}[x]
            z1 = -L
            pts = [(s * x, y, z0), (s * (x + b), y, z0 + (z1 - z0) * 0.35), (s * (x - b * 0.7), y, z0 + (z1 - z0) * 0.7), (s * (x + b * 0.4), y, z1)]
            worm(g, pts, [0.05, 0.08, 0.11, 0.12], limbs(f"Arm{k}", 4), ["FFE468", "FFFBE0", "D2DFFF", "8FABFF"], over=False, flat=(1, 1.7, 1))
            star(g, (s * (x + b * 0.4), y, z1 - 0.05), 0.16, 1, 0.14, f"Arm{k}_3", "FFE868", "FFC93C")


def cloud_whale(g):
    # puffs of cloud, flat blue-grey underneath, a rainbow for a spout and a little rain
    X, Y, Z = C(g)
    P = [  # x, y, z, r, piece
        (0, 0.70, 0.02, 0.52, "Head"), (0.25, 0.92, -0.04, 0.35, "Head"), (0.38, 0.62, 0.02, 0.38, "Head"), (0.0, 1.00, 0.22, 0.27, "Head"), (0, 0.70, 0.42, 0.33, "Head"), (0.26, 0.56, 0.36, 0.28, "Head"),
        (0, 0.12, 0.08, 0.56, "SpineV1_0"), (0.40, 0.20, 0.06, 0.36, "SpineV1_0"), (0.42, -0.12, -0.02, 0.33, "SpineV1_0"), (0.20, 0.22, 0.48, 0.28, "SpineV1_0"), (0, 0.02, 0.62, 0.28, "SpineV1_0"), (0.20, -0.18, 0.44, 0.27, "SpineV1_0"),
        (0, -0.46, 0.10, 0.44, "SpineV1_1"), (0.28, -0.46, 0.02, 0.30, "SpineV1_1"), (0, -0.40, 0.50, 0.24, "SpineV1_1"), (0.16, -0.66, 0.34, 0.22, "SpineV1_1"),
        (0, -0.90, 0.16, 0.31, "SpineV1_2"), (0.17, -0.88, 0.16, 0.22, "SpineV1_2"), (0, -0.92, 0.38, 0.17, "SpineV1_2"),
        (0, -1.22, 0.32, 0.22, "SpineV1_3"),
        (0.13, -1.46, 0.50, 0.20, "SpineV1_4"), (0.37, -1.58, 0.60, 0.21, "SpineV1_4"), (0.62, -1.76, 0.64, 0.17, "SpineV1_4"), (0.38, -1.80, 0.60, 0.15, "SpineV1_4"),
    ]
    best = np.full(g.shape, 9e9)
    next_ = np.full(g.shape, 9e9)
    lv = np.zeros(g.shape)
    for x, y, z, r, nm in P:
        for s in ((1, -1) if x else (1,)):
            d = np.sqrt((X - s * x) ** 2 + (Y - y) ** 2 + (Z - z) ** 2)
            q = d - r
            m = (q <= 0) & (Z > z - r * 0.80)
            new = m & (q < best)
            next_ = np.where(new, best, np.where(m & (q < next_), q, next_))
            g.fill(new, nm, "FFFFFF")
            best[new], lv[new] = q[new], ((Z - z) / r)[new]
    m = g.id > 0
    under = Z < -0.26 + 0.42 * np.clip((-0.6 - Y) / 1.0, 0, 1)
    seam = (next_ - best < 0.035) & (next_ < 1)
    k = np.select([under, lv < -0.35, seam, lv < 0.05], [0.0, 0.3, 0.3, 0.6], 0.9)
    g.col[m] = step(["7FA2EE", "AECAFF", "D9E6FF", "FFFFFF"], k[m])
    # flippers: two puffs
    for i, (x, y, z, r) in enumerate(((0.70, 0.30, -0.30, 0.20), (0.88, 0.16, -0.40, 0.17), (1.02, 0.0, -0.48, 0.12))):
        b = g.ball((x, y, z), (r * 1.1, r * 1.25, r * 0.75), "Fin_pectoral_L", "FFFFFF", over=False)
        dab(g, b & (Z < z - r * 0.15), "B9CFFB")
    # mouth and cheeks
    smile(g, 0.70, 1.27, -0.17, 0.10, col="3E5CB0", wide=0.6)
    ch = (((Y - 0.56) / 0.11) ** 2 + ((Z + 0.0) / 0.07) ** 2 <= 1) & (np.abs(X) > 0.3) & g.skin()
    dab(g, ch, "FFB3CC", flat=True)
    # rainbow spout: out of the blow hole, over, into a small cloud
    band = ["FF6B7A", "FFB04A", "FFE45C", "6FE08A", "5BB8FF"]
    yc, zc = 0.14, 0.88
    d = np.hypot(Y - yc, Z - zc)
    for i, col in enumerate(band):
        ri = 0.56 - i * 1.0 * g.h
        g.fill((np.abs(d - ri) <= 0.5 * g.h) & (Z >= zc - 0.16) & (np.abs(X) <= 1.6 * g.h) & (Y > yc - 0.60) & (g.id == 0), "Head_rainbow", col)
    for y, r, z in ((yc - 0.44, 0.17, 0.72), (yc - 0.60, 0.13, 0.68), (yc - 0.28, 0.13, 0.68)):
        b = g.ball((0, y, z), (r * 1.3, r, r), "Head_puff", "FFFFFF")
        dab(g, b & (Z < z - 0.05), "B9CFFB")
    # rain
    for i, (x, y) in enumerate(((0.0, 0.62), (0.34, 0.50), (0.18, 0.24), (0.0, -0.05), (0.40, 0.02), (0.22, -0.30), (0.0, -0.52), (0.26, -0.62))):
        z = -0.70 - 0.13 * (i % 3)
        nm = "Head_drop" if y > 0.35 else "SpineV1_0_drop" if y > -0.35 else "SpineV1_1_drop"
        g.tube([(x, y, z), (x, y, z - 0.12)], 0.02, nm, "5BB8FF")
        g.ball((x, y, z - 0.14), 0.045, nm, "8FD4FF")
    g.mirror()



# ------------------------------------------------------------------------------------------------ Echo Eel, Clockwork Carp, Nova Hammerhead, Astro Orca
def flukes(g, o, size, piece, col, rim=None, lift=0.25, thick=2, ray=None):
    """a whale's tail, lying flat: both halves come from the mirror"""
    k = size
    return fin(g, o, (1, 0, 0.12), (0, -1, lift), [(-0.10 * k, -0.24 * k), (0.22 * k, -0.12 * k), (0.52 * k, 0.06 * k), (0.86 * k, 0.40 * k), (0.62 * k, 0.40 * k), (0.32 * k, 0.32 * k), (0.06 * k, 0.24 * k), (-0.10 * k, 0.26 * k)], piece, col, rim=rim, ray=ray, thick=thick, over=True)


def gear(g, c, axis, R, teeth, thick, piece, col, dark, hole=0.3, turn=0.0, over=True):
    X = C(g)
    a, b = [k for k in range(3) if k != axis]
    u, v = X[a] - c[a], X[b] - c[b]
    d, an = np.hypot(u, v), np.arctan2(u, v) + turn
    out = np.where((an / (2 * math.pi) * teeth) % 1 < 0.5, R, R * 0.78)
    m = (d <= out) & (d >= R * hole) & (np.abs(X[axis] - c[axis]) <= max(thick / 2, 0.5 * g.h))
    m = g._put(m, piece, col, over)
    g.col[m & (d < R * 0.62) & (d > R * 0.46)] = rgb(dark)
    return m


def specks(g, m, spots, col, r=1):
    """little stars on the side: r = 1 one pixel, 2 a plus"""
    X, Y, Z = C(g)
    s = side_skin(g) & m
    for y, z, k in spots:
        j = g.at(0, y, z)
        dy, dz = np.abs(np.arange(g.shape[1]) - j[1])[None, :, None], np.abs(np.arange(g.shape[2]) - j[2])[None, None, :]
        dab(g, s & (dy + dz < k), col, flat=True)


def side_skin(g):
    """the outermost solid cell of every line along x, on the side x >= 0"""
    s = g.id > 0
    ahead = np.cumsum(s[::-1], 0)[::-1]
    X, _, _ = C(g)
    return s & (ahead == 1) & (X > 0)


def echo_eel(g):
    # it sings: sound waves leave its open mouth, its ears are dishes, and its body is a wave that fades like an echo
    X, Y, Z = C(g)
    n = 7
    ys = np.linspace(0.95, -1.80, 40)
    fall = np.linspace(1, 0.75, 40)
    zs = 0.27 * np.sin((0.95 - ys) * 3.9) * fall - 0.02
    zs[:4] = zs[:4] * np.linspace(0, 1, 4)
    pts = np.stack([ys * 0, ys, zs], 1)
    fade = ["5A35B4", "6D48C8", "8763DC", "A583F0", "C3A6FF", "DCCBFF", "F6F0FF"]
    m, t, up = worm(g, pts, [0.27, 0.27, 0.26, 0.24, 0.21, 0.17, 0.12, 0.05], [f"Spine1_{i}" for i in range(n)], fade)
    k = np.minimum((t * n).astype(int), n - 1)
    g.col[m] = np.array([rgb(c) for c in fade])[k[m]]
    dab(g, m & (up < -0.35), "E2D2FF")
    # a raised hoop of sound where the pieces meet
    f = (t * n) % 1
    line = curve(pts, 160)
    for i in range(1, n):
        a = int(i / n * 159)
        d = line[min(a + 2, 159)] - line[a - 2]
        r = np.interp(i / n, np.linspace(0, 1, 8), [0.27, 0.27, 0.26, 0.24, 0.21, 0.17, 0.12, 0.05])
        ring(g, line[a], d, r + 0.05, (0.07, 0.04), f"Spine1_{i}", "FFFFFF" if i > 2 else "C9AEFF")
    # low frill along the back
    m2, t2, _ = worm(g, pts + (0, 0, 0.24), [0.12, 0.13, 0.12, 0.10, 0.07, 0.04], [f"Spine1_{i}_fin" for i in range(n)], "B08CFF", over=False, flat=(5, 1, 1))
    dab(g, m2 & (np.floor(t2 * 40) % 2 == 0), "E9DCFF")
    # head
    g.ball((0, 1.02, 0.02), (0.37, 0.42, 0.35), "Head", "5A35B4")
    h = g.pick("^Head$")
    dab(g, h & (Z < -0.12), "E2D2FF")
    # singing mouth
    c = (0, 1.36, -0.07)
    ring(g, c, (0, 1, 0), 0.13, (0.06, 0.08), "Head_lips", "FF8AC4")
    g.ball((0, 1.38, -0.07), (0.10, 0.12, 0.10), "Head_lips", "3A1040")
    dab(g, (np.hypot(X, Z + 0.13) < 0.06) & (Y > 1.2) & g.pick("lips") & (Z < -0.09), "FF5C8A")
    # sound waves
    for i, (R, w) in enumerate(((0.30, 0.62), (0.53, 0.70), (0.76, 0.74))):
        d, an = np.hypot(Y - 1.30, Z + 0.05), np.arctan2(Z + 0.05, Y - 1.30)
        g.fill((np.abs(d - R) < 0.62 * g.h) & (np.abs(an) < w) & (np.abs(X) < 0.6 * g.h), "Head_wave", ("FFFFFF", "D9C6FF", "B08CFF")[i])
    # dish ears
    for s in (1,):
        o, ax = np.array([0.38, 0.80, 0.42]), np.array([0.62, 0.62, 0.35])
        for R, col, dp in ((0.37, "5A35B4", -0.05), (0.37, "C9AEFF", 0.0)):
            C(g)
            A = ax / np.linalg.norm(ax)
            q = g._q - (o + A * dp)
            al = q @ A
            d = np.linalg.norm(q - al[..., None] * A, axis=-1)
            e = (d < R) & (np.abs(al) < 0.72 * g.h)
            g.fill(e, "Head_ear", col)
            if dp == 0:
                g.col[e] = np.array([rgb(c) for c in ("FF8AC4", "FF8AC4", "8A5CE0", "8A5CE0", "F4ECFF")])[np.minimum((d[e] / R * 5).astype(int), 4)]
    g.mirror()


def clockwork_carp(g):
    # a brass toy: riveted plates, a clock in each side, a wind-up key on its back, cog wheels poking out
    X, Y, Z = C(g)
    b = Body([(1.18, 0.20, -0.20, 0.12), (0.92, 0.33, -0.38, 0.34), (0.45, 0.45, -0.56, 0.60), (-0.05, 0.47, -0.60, 0.66), (-0.50, 0.38, -0.48, 0.54), (-0.90, 0.22, -0.24, 0.32), (-1.15, 0.13, -0.14, 0.20)], nose=0.16)
    m, v = b.fill(g, "Body", "D29A3C", p=2.3)
    parts(g, "Spine1", [0.48, -0.42, -0.86])
    g.col[m] = step(["FFE9A8", "F6CF72", "D99E3E", "B97A2A"], np.clip((v[m] + 1.0) / 2 + 0.06, 0, 0.999))
    # plate seams and rivets
    for y0 in (0.48, -0.42, -0.86):
        q = g.skin() & m & (np.abs(Y - y0) < 0.5 * g.h)
        dab(g, q, "7A4E1E", flat=True)
        an = np.arctan2(Z, X)
        dab(g, g.skin() & m & (np.abs(Y - y0 + 2 * g.h) < 0.5 * g.h) & ((an * 5.5) % 1 < 0.33), "FFF3C4", flat=True)
    # clock
    c = (0.0, 0.02, 0.03)
    d = np.hypot(Y - c[1], Z - c[2])
    R = 0.41
    for r, x1, col in ((R + 0.075, 0.50, "8A5A22"), (R + 0.03, 0.53, "FFD868"), (R - 0.03, 0.53, "FFF8DC")):
        g.fill((d < r) & (X > 0.1) & (X < x1), "Spine1_0_clock", col)
    g.clear((d < R - 0.03) & (X > 0.53 - 1.0 * g.h))
    dial = g.pick("clock") & side_skin(g) & (d < R - 0.03)
    g.fill(dial, col="FFF8DC", flat=True)
    for k in range(12):
        a = math.pi * k / 6
        L = 0.30
        y, z = c[1] + math.sin(a) * L, c[2] + math.cos(a) * L
        dab(g, dial & (np.maximum(np.abs(Y - y), np.abs(Z - z)) < (0.95 if k % 3 == 0 else 0.55) * g.h), "7A4E1E", flat=True)
    for a, L, w in ((0.95, 0.24, 0.62), (-0.95, 0.17, 0.75)):
        u, w_ = (Y - c[1]) * math.sin(a) + (Z - c[2]) * math.cos(a), (Y - c[1]) * math.cos(a) - (Z - c[2]) * math.sin(a)
        dab(g, dial & (u > -0.02) & (u < L) & (np.abs(w_) < w * g.h), "2A2438", flat=True)
    dab(g, dial & (d < 1.2 * g.h), "E0503C", flat=True)
    # head: brow plate, gill, lips, whiskers
    dab(g, g.pick("^Head$") & (v > 0.35) & (Y < 1.0), "B97A2A")
    ring(g, (0.36, 0.80, 0.12), (1, 0, 0), 0.215, (0.05, 0.09), "Head_port", "FFE48A")
    ring(g, (0, 1.17, -0.06), (0, 1, 0), 0.12, (0.055, 0.06), "Head_lips", "E8B04C")
    dab(g, (np.abs(X) < 0.09) & (Y > 1.05) & (np.abs(Z + 0.06) < 0.06) & g.pick("^Head$"), "5A3414")
    worm(g, [(0.12, 1.10, -0.18), (0.24, 1.18, -0.32), (0.22, 1.10, -0.48)], [0.04, 0.03], "Head_barbel", "8A5A22")
    # wind-up key
    g.tube([(0, 0.02, 0.60), (0, 0.02, 0.92)], 0.055, "Spine1_0_key", "9A9AB0")
    for s in (-1, 1):
        ring(g, (0, 0.02 + s * 0.20, 1.06), (1, 0, 0), 0.155, (0.06, 0.05), "Spine1_0_key", "FFD868")
    g.ball((0, 0.02, 0.98), (0.09, 0.09, 0.09), "Spine1_0_key", "E8A93C")
    ring(g, (0, 0.02, 0.68), (0, 0, 1), 0.10, (0.06, 0.04), "Spine1_0_key", "FFE48A")
    # cog wheels
    gear(g, (0, -0.60, -0.42), 0, 0.34, 9, 0.12, "Spine1_1_cog", "A8ACC4", "6A6E88", over=False)
    gear(g, (0, -0.70, 0.44), 0, 0.30, 9, 0.10, "Spine1_1_cog", "E8A93C", "8A5A22", over=False, turn=0.3)
    # fins of beaten brass
    fin(g, (0, -1.08, 0.03), (0, -1, 0), (0, 0, 1), [(-0.05, 0.16), (0.16, 0.30), (0.40, 0.62), (0.66, 0.72), (0.60, 0.40), (0.46, 0.0), (0.60, -0.40), (0.66, -0.70), (0.40, -0.60), (0.16, -0.28), (-0.05, -0.16)], "Spine1_3_fin", ["C98B32", "FFE08A"], rim="8A5A22", ray="B0742A", rays=9)
    gear(g, (0, -1.12, 0.03), 0, 0.20, 8, 0.26, "Spine1_2_cog", "FFD868", "8A5A22", hole=0.0)
    fin(g, (0.40, 0.42, -0.34), (0.55, -0.70, -0.45), (0.0, -0.4, -1), [(-0.05, -0.10), (0.20, -0.17), (0.46, -0.10), (0.50, 0.10), (0.34, 0.22), (0.12, 0.16), (-0.05, 0.08)], "Fin_pectoral_L", ["C98B32", "FFE08A"], rim="8A5A22", ray="B0742A", rays=5)
    g.mirror()


def nova_hammerhead(g):
    # a star has just burst on its brow: gold rays shoot over the hammer and down the back, the tail is the blast
    X, Y, Z = C(g)
    navy = ["FFF6DC", "FFE9B0", "3E3E96", "30307C", "24245E"]
    b = Body([(1.05, 0.30, -0.24, 0.24), (0.70, 0.40, -0.36, 0.38), (0.20, 0.47, -0.44, 0.50), (-0.35, 0.39, -0.36, 0.46), (-0.85, 0.22, -0.16, 0.34), (-1.25, 0.10, 0.0, 0.24)], nose=0.1)
    m, v = b.fill(g, "Body", "30307C", p=2.2)
    parts(g, "Spine1", [0.45, 0.02, -0.42, -0.85])
    g.col[m] = step(navy, np.clip((v[m] + 1.0) / 2, 0, 0.999))
    # the hammer
    ax = np.abs(X)
    w = np.clip(1 - (ax / 1.06) ** 6, 0, 1) ** 0.5
    yc, ry, rz = 1.02 - 0.20 * ax ** 1.5, (0.27 + 0.05 * ax) * w, (0.22 + 0.05 * ax) * w
    vz = (Z - 0.03) / np.maximum(rz, 1e-6)
    ham = (np.abs((Y - yc) / np.maximum(ry, 1e-6)) ** 2.4 + np.abs(vz) ** 2.4 <= 1) & (ax < 1.06)
    g.fill(ham, "Head", "30307C")
    g.col[ham] = step(navy, np.clip((vz[ham] + 1.0) / 2 + 0.02, 0, 0.999))
    # gold rays over the hammer, out of the star
    top = ham & (vz > -0.25) & g.skin()
    an = np.arctan2(X, Y - 0.80)
    dab(g, top & (np.abs(((np.abs(an) / (math.pi / 2)) * 2.5) % 1 - 0.5) < 0.15) & (np.hypot(X, Y - 0.80) > 0.2), "FFD040")
    # star on the brow, standing up
    o = np.array([0, 0.84, 0.44])
    for k in range(8):
        a = math.pi * k / 4
        L = 0.50 if k % 2 == 0 else 0.36
        for d in ((math.sin(a), 0, math.cos(a)), (0, math.sin(a), math.cos(a))):
            worm(g, [o, o + np.array(d) * L], [0.15, 0.03], "Head_nova", ["FFF6C8", "FFD040", "FF9A28"])
    for d in ((0.7, 0.7, 0), (0.7, -0.7, 0)):
        worm(g, [o, o + np.array(d) * 0.36], [0.13, 0.03], "Head_nova", ["FFF6C8", "FFD040", "FF9A28"])
    g.ball(o, 0.17, "Head_nova", "FFFBE0", mat=1)
    # a gold streak down the flank, ragged like fire
    body = g.pick("^(Spine|Head$)") & m & ~ham
    wave = 0.07 * np.abs(((Y * 3.2) % 1) - 0.5) * 2
    dab(g, body & (np.abs(v - 0.02 - wave) < 0.13) & g.skin(), "FFD040")
    dab(g, body & (v - wave > 0.13) & (v - wave < 0.23) & g.skin(), "FF9A28")
    for q in (0.44, 0.31, 0.18):
        dab(g, side_skin(g) & body & (np.abs(Y - q) < 0.5 * g.h) & (Z > -0.18) & (Z < 0.16), "1A1A46")
    specks(g, body, [(0.10, 0.34, 2), (-0.22, 0.26, 1), (-0.50, 0.32, 2), (0.56, 0.30, 1), (-0.05, 0.42, 1)], "FFFFFF")
    # mouth, nostrils
    smile(g, 1.02, 1.30, -0.09, 0.0, col="1A1A46", wide=0.5)
    dab(g, ham & g.skin() & (np.abs(Z + 0.04) < 0.05) & (np.abs(ax - 0.50) < 0.05) & (Y > yc), "1A1A46")
    # dorsal fin: three sharp rays
    for y0, z1, y1 in ((0.10, 1.02, -0.38), (-0.10, 0.80, -0.58), (-0.24, 0.62, -0.72)):
        fin(g, (0, y0, 0.36), (0, 0, 1), (0, -1, 0), [(0, -0.20), (z1 - 0.36, y0 - y1), (0, 0.24)], "Spine1_1_fin", ["30307C", "4A4AB0", "FFD040"], rim="FFD040", smooth=False, over=True, skip=0.45)
    # tail: the blast
    for a, L in ((68, 0.98), (44, 0.70), (22, 0.60), (0, 0.50), (-22, 0.56), (-46, 0.70)):
        a = math.radians(a)
        d = np.array([0, -math.cos(a), math.sin(a)])
        o = np.array([0, -1.12, 0.12])
        worm(g, [o, o + d * L * 0.5, o + d * L], [0.12, 0.11, 0.02], "Spine1_4_fin", ["30307C", "4A4AB0", "FFD040", "FFF6C8"], flat=(2.6, 1, 1))
    fin(g, (0.38, 0.30, -0.22), (0.80, -0.45, -0.30), (0, -1, 0), [(-0.05, -0.18), (0.30, -0.06), (0.80, 0.34), (0.42, 0.26), (0.0, 0.20)], "Fin_pectoral_L", ["30307C", "3E3E96", "FFD040"], rim="FFD040", thick=2, skip=0.6)
    fin(g, (0, -0.72, -0.10), (0, -0.5, -1), (0, -1, 0), [(0, -0.12), (0.34, 0.10), (0.05, 0.16)], "Spine1_3_fin", ["30307C", "FFD040"], smooth=False)
    g.mirror()


def astro_orca(g):
    # an orca on a space walk: helmet with the visor up, suit, air tanks, stars on its black back
    X, Y, Z = C(g)
    b = Body([(1.26, 0.38, -0.34, 0.26), (0.90, 0.52, -0.50, 0.46), (0.30, 0.60, -0.58, 0.60), (-0.30, 0.52, -0.50, 0.58), (-0.85, 0.32, -0.24, 0.46), (-1.35, 0.13, 0.10, 0.36)], nose=0.30)
    m, v = b.fill(g, "Body", "1C1C48", p=2.2)
    parts(g, "SpineV1", [0.42, -0.10, -0.55, -0.98])
    g.col[m] = rgb("1E1E50")
    dab(g, m & (v < -0.30 + 0.12 * np.sin(Y * 5)), "F0F4FF")
    # suit
    suit, vs = b.fill(g, "Body_suit", "EEF2FF", p=2.2, grow=0.055, y=(-0.55, 0.42))
    parts(g, "SpineV1", [0.42, -0.10, -0.55, -0.98])
    dab(g, suit & (vs < -0.45), "C2CCEE")
    for y0, col in ((-0.26, "A9B6E0"),):
        dab(g, suit & g.skin() & (np.abs(Y - y0) < 0.5 * g.h) & (vs < 0.75), col)
    r1, _ = b.fill(g, "SpineV1_1_ring", "58D8F0", p=2.2, grow=0.10, y=(-0.62, -0.50))
    # helmet: a thick shell, open in front
    hel, vh = b.fill(g, "Head_helmet", "F6F8FF", p=2.2, grow=0.15, y=(0.40, 0.80))
    dab(g, hel & (vh < -0.5), "C2CCEE")
    b.fill(g, "Head_helmet", "58D8F0", p=2.2, grow=0.16, y=(0.78, 0.84))
    b.fill(g, "Head_helmet", "A9B6E0", p=2.2, grow=0.12, y=(0.36, 0.42))
    # visor, flipped up
    vis, vv = b.fill(g, "Head_visor", "2C8FD8", p=2.2, grow=0.25, y=(0.52, 1.06), over=False)
    g.clear(vis & ((vv < 0.60) | (np.abs(X) > 0.40)))
    vis = g.pick("visor")
    dab(g, vis & (Y > 0.98), "FFD75A")
    dab(g, vis & ((np.abs(X - 0.18 - (Y - 0.8) * 0.5) < 0.055)), "BFF6FF")
    # ear pieces and aerials
    g.fill((np.hypot(Y - 0.60, Z - 0.06) < 0.17) & (X > 0.4) & (X < 0.80), "Head_ear", "58D8F0")
    g.fill((np.hypot(Y - 0.60, Z - 0.06) < 0.09) & (X > 0.4) & (X < 0.86), "Head_ear", "F6F8FF")
    worm(g, [(0.74, 0.60, 0.12), (0.76, 0.56, 0.50), (0.72, 0.50, 0.84)], 0.03, "Head_aerial", "8E9CD0")
    g.ball((0.72, 0.50, 0.90), 0.085, "Head_aerial", "80F0FF", mat=1)
    # face: white patch over the eye, chin, smile
    f = g.pick("^Head$")
    dab(g, f & (v < -0.12), "F0F4FF")
    smile(g, 0.88, 1.26, -0.17, 0.08, col="0E0E28", wide=0.6)
    # tanks left and right of the back fin
    worm(g, [(0.25, 0.24, 0.70), (0.25, -0.34, 0.68)], 0.155, "SpineV1_0_tank", "D3DCF8")
    for y in (0.12, -0.20):
        ring(g, (0.25, y, 0.69), (0, 1, 0), 0.15, (0.04, 0.04), "SpineV1_0_tank", "58D8F0")
    g.ball((0.25, 0.30, 0.70), (0.07, 0.10, 0.07), "SpineV1_0_tank", "FFD75A")
    # badge
    decal(g, "...#...\n...#...\n#######\n.#####.\n..###..\n.##.##.\n.#...#.", 0, 1, (0.02, 0.10), {"#": "FFB93C"}, on="_suit$")
    # fins
    fin(g, (0, -0.10, 0.55), (0, -0.25, 1), (0, -1, 0), [(-0.05, -0.32), (0.30, -0.16), (0.62, 0.10), (0.78, 0.30), (0.40, 0.26), (0.10, 0.30), (-0.05, 0.36)], "SpineV1_0_fin", "26265E", rim="58D8F0", thick=2, rimw=0.8, skip=0.5)
    fl = fin(g, (0.50, 0.32, -0.32), (0.75, -0.50, -0.45), (0, -1, 0.1), [(-0.08, -0.17), (0.30, -0.20), (0.66, -0.02), (0.74, 0.18), (0.40, 0.26), (-0.05, 0.18)], "Fin_pectoral_L", "EEF2FF", thick=2)
    far = np.linalg.norm(g._q - (0.50, 0.32, -0.32), axis=-1)
    dab(g, fl & (far > 0.42), "26265E")
    dab(g, fl & (far > 0.34) & (far <= 0.42), "58D8F0")
    flukes(g, (0, -1.34, 0.24), 0.86, "SpineV1_4", "26265E", rim="58D8F0")
    back = g.pick("^SpineV1_[123]$") & (v > 0)
    specks(g, back, [(-0.72, 0.34, 2), (-0.92, 0.18, 1), (-1.05, 0.34, 1), (-0.66, 0.12, 1), (-1.18, 0.28, 2)], "FFFFFF")
    g.mirror()


# ------------------------------------------------------------------------------------------------ Wormhole Angler, Nightmare Angler, Kaleidoscope Koi, Snoozing Orca
def swirl(r, a, arms=2, tight=2.2, turn=0.0):
    """0 .. 1 across the arms of a spiral"""
    return (a / (2 * math.pi) * arms + np.log(np.maximum(r, 1e-3)) * tight / 2 + turn) % 1


def wormhole_angler(g):
    # its mouth is the way in: a spiral that falls into the dark. A second portal lies round its tail
    X, Y, Z = C(g)
    b = Body([(1.05, 0.60, -0.62, 0.60), (0.70, 0.67, -0.70, 0.70), (0.20, 0.61, -0.62, 0.66), (-0.30, 0.42, -0.42, 0.50), (-0.72, 0.22, -0.18, 0.28), (-1.10, 0.13, -0.08, 0.18)])
    m, v = b.fill(g, "Body", "3A1878")
    parts(g, "Spine1", [0.30, -0.22, -0.72])
    g.col[m] = step(["8A50D8", "5E2EA8", "44208A", "32146A"], np.clip((v[m] + 1) / 2, 0, 0.999))
    a = np.arctan2(X, Z)
    tw = (np.abs(a) / math.pi * 1.5 + Y * 1.15) % 1  # the body is twisted by the pull
    dab(g, m & (tw < 0.24) & (Y < 0.85), "FF58F0")
    dab(g, m & (tw >= 0.24) & (tw < 0.40) & (Y < 0.85), "B038D8")
    # the portal
    r, an = np.hypot(X, Z), np.arctan2(X, Z)
    bowl = 1.10 - 0.34 * np.clip(1 - (r / 0.50) ** 2, 0, 1)
    g.clear((r < 0.50) & (Y > bowl))
    ring(g, (0, 1.05, 0), (0, 1, 0), 0.56, (0.12, 0.13), "Head_lips", "FF58F0")
    dab(g, g.pick("lips") & (r > 0.60), "B038D8")
    # teeth: they grow out of the rim, forward and in
    for k in range(8):
        q = 2 * math.pi * (k + 0.5) / 8
        d = np.array([math.sin(q), 0, math.cos(q)])
        worm(g, [d * 0.57 + (0, 1.10, 0), d * 0.55 + (0, 1.22, 0), d * 0.45 + (0, 1.30, 0)], [0.07, 0.05, 0.02], "Teeth", "FFFFFF")
    # lure: a tiny portal of its own
    worm(g, [(0, 0.55, 0.62), (0, 0.50, 1.02), (0, 0.85, 1.28), (0, 1.22, 1.16)], [0.075, 0.055, 0.045], "Lure_stalk", ["44208A", "8A50D8", "FF58F0"])
    c = (0, 1.42, 1.02)
    ring(g, c, (1, 0, 0), 0.19, (0.055, 0.08), "Lure_ring", "FF58F0", mat=1)
    d = np.hypot(Y - c[1], Z - c[2])
    disc = (d < 0.17) & (np.abs(X) < 1.1 * g.h)
    g.fill(disc, "Lure_disc", "1E0A48", mat=0)
    dab(g, disc & (swirl(d, np.arctan2(Y - c[1], Z - c[2]), 2, 1.6) < 0.45), "FFB8FF")
    # the other portal
    c = (0, -0.74, 0.05)
    d, an = np.hypot(X, Z - c[2]), np.arctan2(X, Z - c[2])
    disc = (np.abs(Y - c[1]) < 1.1 * g.h) & (d < 0.50)
    g.fill(disc, "Spine1_2_portal", "1E0A48")
    ring(g, c, (0, 1, 0), 0.51, (0.05, 0.08), "Spine1_2_portal", "FF58F0")
    # fins
    fin(g, (0, 0.05, 0.60), (0, -0.55, 1), (0, -1, 0), [(-0.05, -0.20), (0.30, -0.16), (0.52, 0.0), (0.46, 0.20), (0.24, 0.28), (-0.05, 0.30)], "Spine1_0_fin", ["44208A", "8A50D8", "FF58F0"], rim="FF9CF8", ray="5E2EA8", rays=6)
    fin(g, (0, -1.02, 0.05), (0, -1, 0), (0, 0, 1), [(-0.05, 0.12), (0.22, 0.34), (0.52, 0.62), (0.60, 0.36), (0.52, 0.0), (0.60, -0.36), (0.52, -0.58), (0.22, -0.30), (-0.05, -0.12)], "Spine1_3_fin", ["44208A", "8A50D8", "FF58F0"], rim="FF9CF8", ray="5E2EA8", rays=9)
    fin(g, (0.56, 0.25, -0.18), (0.75, -0.75, -0.1), (0, 0, 1), [(-0.05, -0.12), (0.20, -0.24), (0.44, -0.20), (0.50, 0.04), (0.40, 0.24), (0.16, 0.18), (-0.05, 0.10)], "Fin_pectoral_L", ["44208A", "8A50D8", "FF58F0"], rim="FF9CF8", ray="5E2EA8", rays=6)
    g.mirror()
    # the spirals turn one way, so they come after the mirror
    pal = np.array([rgb(q) for q in ("FF58F0", "FF58F0", "8A2AD8", "1E0A48", "1E0A48", "1E0A48")])
    hole = (r < 0.50) & (Y > bowl - 2.2 * g.h) & (Y <= bowl) & g.pick("^Head$")
    g.fill(hole, "Head_hole", flat=True)
    g.col[hole] = pal[(swirl(r, np.arctan2(X, Z), 2, 1.5)[hole] * 6).astype(int)]
    dab(g, hole & (r < 0.13), "FFFFFF", flat=False, mat=1)
    disc = g.pick("_portal$") & (d < 0.45)
    g.col[disc] = pal[(swirl(d, an, 2, 1.5)[disc] * 6).astype(int)]


def grin(g, zc, rise, y0, smax, half, teeth, tooth="FFF6E8", gum="8A1030", deep="1E0410", depth=2, top="^Head$", long=1.0, turn=0.5):
    """a toothy mouth round the front of the head. zc: height in the middle, rise: how much higher its corners are,
    y0: the point (0, y0) the mouth goes round, smax: how far round (radians), half: half its height, teeth: per side"""
    from scipy import ndimage as nd
    X, Y, Z = C(g)
    s = np.arctan2(np.abs(X), Y - y0) / smax
    mid = zc + rise * np.clip(s, 0, 1) ** 1.8
    hh = half * np.sqrt(np.clip(1 - s ** 3, 0, 1))
    k = nd.distance_transform_cdt(nd.binary_fill_holes(g.id > 0), "taxicab")
    band = (s < 1) & (np.abs(Z - mid) < hh) & g.pick(top)
    tri = np.abs(((s * teeth + 0.0) % 1) - 0.5) * 2  # 1 between two teeth, 0 at the middle of a tooth
    tr2 = np.abs(((s * teeth + turn) % 1) - 0.5) * 2
    up = Z > mid + hh - 1.45 * long * half * (1 - tri) ** 0.8
    dn = Z < mid - hh + 1.25 * long * half * (1 - tr2) ** 0.8
    t = band & (up | dn) & (k <= depth + 1)
    g.clear(band & ~t & (k <= depth))
    dab(g, band & ~t, deep, flat=True)
    g.fill(t & (g.id > 0), "Teeth", tooth)
    lip = (s < 1.04) & (np.abs(Z - mid) < hh + 1.0 * g.h) & ~band & g.pick(top) & (k <= 1)
    dab(g, lip, gum)


def nightmare_angler(g):
    # the thing under the bed: a grin round its whole head, horns, bat wings, a tail of shadow, and a blood moon for bait
    X, Y, Z = C(g)
    b = Body([(1.00, 0.52, -0.62, 0.36), (0.62, 0.69, -0.78, 0.62), (0.10, 0.64, -0.70, 0.72), (-0.38, 0.45, -0.44, 0.56), (-0.80, 0.24, -0.16, 0.34), (-1.08, 0.14, -0.04, 0.22)], nose=0.18)
    m, v = b.fill(g, "Body", "3E0C28", p=2.2)
    parts(g, "Spine1", [0.08, -0.36, -0.78])
    dark = ["7A1C40", "541434", "3E0C28", "2A0A20"]
    g.col[m] = step(dark, np.clip((v[m] + 1) / 2 + 0.03 * np.sin(Y[m] * 9), 0, 0.999))
    # ribs of shadow on the flanks
    rib = (np.abs(((Y * 4.2 + np.abs(v) * 0.7) % 1) - 0.5) < 0.12) & (Y < 0.10) & (Y > -0.85) & (np.abs(v) < 0.62)
    dab(g, m & rib & g.skin(), "FF2040")
    grin(g, -0.27, 0.26, 0.10, 1.80, 0.31, 3.5, long=0.80)
    # brow ridges
    worm(g, [(0.30, 0.98, 0.36), (0.55, 0.78, 0.44), (0.66, 0.50, 0.60)], [0.09, 0.10, 0.06], "Head_brow", "2A0A20")
    # horns
    worm(g, [(0.34, 0.42, 0.62), (0.52, 0.36, 0.86), (0.58, 0.50, 1.06), (0.52, 0.66, 1.16)], [0.13, 0.11, 0.07, 0.02], "Horn", ["541434", "C08A80", "FFF0DC"])
    # spikes down the back
    for i, (y, z, L) in enumerate(((0.18, 0.66, 0.40), (-0.12, 0.62, 0.36), (-0.40, 0.50, 0.30), (-0.66, 0.36, 0.22))):
        nm = ("Head_spine", "Spine1_0_spike", "Spine1_1_spike", "Spine1_1_spike")[i]
        worm(g, [(0, y, z), (0, y - 0.10, z + L * 0.6), (0, y - 0.26, z + L)], [0.12, 0.07, 0.02], nm, ["2A0A20", "7A1C40", "FF2040"], flat=(1.6, 1, 1))
    # bat wings
    fin(g, (0.52, 0.12, -0.05), (0.78, -0.45, 0.35), (0, -0.8, -0.6), [(-0.05, -0.06), (0.42, -0.20), (0.92, -0.10), (0.74, 0.12), (0.80, 0.36), (0.52, 0.28), (0.46, 0.52), (0.24, 0.34), (-0.05, 0.20)], "Fin_pectoral_L", ["541434", "9A1E44", "FF2040"], rim="2A0A20", ray="2A0A20", rays=4, smooth=False, skip=0.1)
    # a tail of shadow
    for pts, r in (([(0, -0.95, 0.09), (0, -1.25, 0.16), (0, -1.50, 0.42), (0, -1.46, 0.72), (0, -1.28, 0.74)], [0.15, 0.15, 0.12, 0.07, 0.03]),
                   ([(0, -0.95, 0.05), (0, -1.30, 0.00), (0, -1.62, -0.02), (0, -1.86, 0.16)], [0.14, 0.13, 0.08, 0.02]),
                   ([(0, -0.95, 0.02), (0, -1.22, -0.18), (0, -1.46, -0.42), (0, -1.38, -0.68), (0, -1.20, -0.66)], [0.14, 0.13, 0.11, 0.06, 0.03])):
        worm(g, pts, r, "Spine1_3_tail", ["3E0C28", "7A1C40", "C81E44", "FF4A5C"], flat=(1.8, 1, 1), over=False)
    # the moon it hangs out
    worm(g, [(0, 0.52, 0.66), (0, 0.62, 1.10), (0, 0.98, 1.26), (0, 1.26, 1.06), (0, 1.28, 0.94)], [0.07, 0.05, 0.04], "Lure_stalk", ["2A0A20", "7A1C40"])
    c = (0, 1.30, 0.74)
    d1, d2 = np.hypot(Y - c[1], Z - c[2]), np.hypot(Y - c[1] - 0.12, Z - c[2] - 0.06)
    g.fill((d1 < 0.25) & (d2 > 0.17) & (np.abs(X) < 1.6 * g.h), "Lure_moon", "FF2040", mat=1)
    g.fill((d1 < 0.25) & (d2 > 0.17) & (d1 > 0.19) & (np.abs(X) < 1.6 * g.h), "Lure_moon", "FF8A8A", mat=0)
    g.mirror()


KAL = ["FFE040", "FF40A0", "FFFFFF", "40E8D0", "8A4AE0", "FF40A0", "FFE040", "40E8D0"]


def mandala(y, z, wide, off=0.0, fold=6):
    """colours of a kaleidoscope picture round (0, 0)"""
    r, a = np.hypot(y, z), np.arctan2(z, y)
    f = np.abs(((a / (2 * math.pi) * fold) % 1) - 0.5) * 2
    k = np.floor(r / wide * (0.70 + 0.45 * f) + off)
    return np.array([rgb(c) for c in KAL])[k.astype(int) % len(KAL)]


def kaleidoscope_koi(g):
    # every fin and flank is one turning kaleidoscope picture
    X, Y, Z = C(g)
    b = Body([(1.16, 0.20, -0.20, 0.10), (0.86, 0.36, -0.40, 0.36), (0.35, 0.46, -0.54, 0.58), (-0.20, 0.41, -0.48, 0.55), (-0.68, 0.23, -0.24, 0.33), (-0.98, 0.13, -0.11, 0.19)], nose=0.18)
    m, v = b.fill(g, "Body", "FFFFFF", p=2.2)
    parts(g, "Spine1", [0.44, -0.14, -0.62])
    g.col[m] = mandala(Y[m] + 0.10, Z[m] - 0.03, 0.135)
    # head: pink with a yellow crown and a white chin
    h = g.pick("^Head$")
    dab(g, h, "FF4AA6")
    dab(g, h & (v < -0.30), "FFFFFF")
    dab(g, h & (v > 0.62), "FFE040")
    dab(g, h & (Y < 0.52), "FFE040")
    dab(g, h & (Y < 0.47), "8A4AE0")
    smile(g, 0.92, 1.16, -0.13, 0.07, col="7A1A5A")
    worm(g, [(0.10, 1.10, -0.18), (0.24, 1.22, -0.30), (0.30, 1.18, -0.44)], [0.04, 0.03], "Whisker", "FFE040")

    def disc(o, U, V, R, piece, wide, off, thick=1, lo=-4.0, hi=4.0, petals=12, over=False, inner=0.0):
        """a round fin cut like a rose window; lo .. hi = the angles it covers"""
        U, V = np.asarray(U, float), np.asarray(V, float)
        U = U / np.linalg.norm(U)
        V = V - (V @ U) * U
        V /= np.linalg.norm(V)
        N = np.cross(U, V)
        q = g._q - np.asarray(o, float)
        y, z, n = q @ U, q @ V, q @ N
        r, a = np.hypot(y, z), np.arctan2(z, y)
        out = R * (0.90 + 0.10 * np.abs(np.cos(a * petals / 2)))
        d = (r < out) & (a > lo) & (a < hi) & (np.abs(n) <= 0.5 * thick * g.h * np.abs(N).sum()) & (r >= inner)
        if not over:
            d &= g.id == 0
        g.fill(d, piece, "FFFFFF")
        g.col[d] = mandala(y[d], z[d], wide, off, 12 if petals > 9 else 6)
        g.col[d & (r > out - 1.1 * g.h)] = rgb("8A4AE0")

    disc((0, -1.42, 0.04), (0, -1, 0), (0, 0, 1), 0.68, "Spine1_3_tail", 0.135, 0, thick=2)
    disc((0, 0.02, 0.46), (0, -0.45, 1), (0, -1, 0), 0.56, "Spine1_0_fin", 0.14, 1, lo=-1.0, hi=1.25)
    disc((0, -0.42, -0.34), (0, -0.7, -1), (0, -1, 0), 0.36, "Spine1_1_fin", 0.13, 1, lo=-1.0, hi=1.0)
    disc((0.40, 0.34, -0.26), (0.72, -0.62, -0.40), (0, 0.35, -1), 0.50, "Fin_pectoral_L", 0.13, 1, lo=-1.05, hi=1.05)
    g.mirror()


def snoozing_orca(g):
    # sound asleep: night cap, quilt, a pillow under its chin and three Zs
    X, Y, Z = C(g)
    b = Body([(1.22, 0.40, -0.34, 0.26), (0.85, 0.54, -0.50, 0.46), (0.25, 0.62, -0.58, 0.58), (-0.35, 0.53, -0.52, 0.54), (-0.90, 0.31, -0.32, 0.34), (-1.38, 0.14, -0.10, 0.14)], nose=0.32)
    m, v = b.fill(g, "Body", "4A3690", p=2.2)
    parts(g, "SpineV1", [0.36, -0.14, -0.60, -1.02])
    g.col[m] = step(["4A3690", "4A3690", "3E2C7C", "34246C"], np.clip((v[m] + 1) / 2, 0, 0.999))
    dab(g, m & (v < -0.28 + 0.10 * np.sin(Y * 5 + 1)), "EDE6FF")
    dab(g, m & (v < -0.72), "CFC2F6")
    # white patch with a closed eye in it
    patch = (((Y - 0.72) / 0.37) ** 2 + ((Z - 0.07) / 0.27) ** 2 <= 1) & (np.abs(X) > 0.38)
    dab(g, g.pick("^Head$") & patch, "FFFFFF")
    decal(g, "d.....d\nd.....d\n.ddddd.", 0, 1, (0.74, 0.10), {"d": "1E1440"}, on="^Head$")
    dab(g, g.pick("^Head$") & g.skin() & (((Y - 0.56) / 0.09) ** 2 + ((Z + 0.17) / 0.06) ** 2 <= 1) & (np.abs(X) > 0.25), "FFA8C8", flat=True)
    smile(g, 0.98, 1.22, -0.16, 0.07, col="1E1440", wide=0.6)
    # pillow
    q = (np.abs(X) / 0.62) ** 4 + (np.abs(Y - 0.92) / 0.44) ** 4 + (np.abs(Z + 0.62) / (0.20 - 0.10 * np.clip(np.maximum(np.abs(X) / 0.62, np.abs(Y - 0.92) / 0.44), 0, 1) ** 3)) ** 2
    pil = (q <= 1) & (g.id == 0)
    g.fill(pil, "Head_pillow", "FFFFFF")
    dab(g, pil & ((np.floor((X + 3) / 0.16) % 2) == 0), "BFD4FF")
    for y in (1.34, 0.50):
        g.ball((0.60, y, -0.62), 0.075, "Head_pillow", "FFE060")
    # night cap
    pts = [(0, 0.72, 0.40), (0, 0.64, 0.78), (0, 0.40, 1.08), (0, 0.08, 1.12), (0, -0.10, 0.94)]
    cap, t, _ = worm(g, pts, [0.40, 0.33, 0.24, 0.15, 0.07], "Head_cap", "7C62D8", over=False)
    dab(g, cap & ((t * 5.5) % 1 < 0.42), "FFFFFF")
    ring(g, (0, 0.74, 0.44), (0, 0.32, 1), 0.38, (0.10, 0.09), "Head_brim", "FFFFFF")
    dab(g, g.pick("brim") & (Z < 0.42), "D8CEF8")
    star(g, (0, -0.12, 0.80), 0.20, 0, 0.16, "Head_bobble", "FFE060", "FFB93C")
    # quilt
    quilt, vq = b.fill(g, "Body_quilt", "8E78E8", p=2.2, grow=0.075, y=(-0.72, 0.28))
    low = -0.30 + 0.05 * np.sin(Y * 14)
    g.clear(quilt & (vq < low) & (g.pick("quilt")) & ~(b.fill(g, "Body_quilt", None, p=2.2, grow=0.0, y=(-0.72, 0.28))[0]))
    inner, vi = b.fill(g, "Body_quilt", "EDE6FF", p=2.2, y=(-0.72, 0.28))
    dab(g, inner & (vi < -0.72), "CFC2F6")
    parts(g, "SpineV1", [0.36, -0.14, -0.60, -1.02])
    qm = quilt & ~inner & (vq >= low)
    iy, iw = np.floor((Y + 0.72) / 0.25), np.floor((np.arctan2(X, Z) / 1.95) * 4)
    pal = np.array([rgb(c) for c in ("FF9CC8", "8E78E8", "9CC8FF", "FFE88A")])
    g.col[qm] = pal[((iy + 2 * iw)[qm] % 4).astype(int)]
    dab(g, qm & ((vq < low + 0.16) | (Y > 0.22) | (Y < -0.66)), "FFFFFF")
    # fins
    fin(g, (0, -0.36, 0.52), (0, -0.40, 1), (0, -1, 0), [(-0.05, -0.26), (0.26, -0.16), (0.50, 0.04), (0.56, 0.30), (0.34, 0.38), (0.14, 0.28), (-0.05, 0.30)], "SpineV1_1_fin", "4A3690", rim="34246C", thick=2, over=False)
    fin(g, (0.52, 0.40, -0.36), (0.55, 0.40, -0.42), (0, 1, 0.1), [(-0.08, -0.18), (0.24, -0.20), (0.50, 0.0), (0.52, 0.20), (0.26, 0.20), (-0.05, 0.16)], "Fin_pectoral_L", "4A3690", rim="34246C", thick=2)
    flukes(g, (0, -1.38, 0.02), 0.84, "SpineV1_4", "4A3690", rim="8E78E8", lift=-0.15)
    # Zs, growing as they rise
    plate(g, "####\n..#.\n.#..\n####", (0, -1.02, 0.90), {"#": "FFFFFF"}, "SpineV1_2_z", 2)
    plate(g, "#####\n...#.\n..#..\n.#...\n#####", (0, -1.36, 1.25), {"#": "FFF0A0"}, "SpineV1_2_z", 2)
    plate(g, "#######\n#######\n....##.\n..##...\n.##....\n#######\n#######", (0, -1.68, 1.68), {"#": "FFE060"}, "SpineV1_3_z", 2)
    g.mirror()


# ------------------------------------------------------------------------------------------------ Origami Swordfish, Comet Narwhal, Starforged Shark, Hourglass Narwhal
def paper(g, pts, piece, cols, over=True, crease=None):
    """a folded piece of paper: the hull of the points. Every flat side gets one plain colour of `cols`, dark .. light"""
    from scipy.spatial import ConvexHull
    C(g)
    e = np.unique(ConvexHull(np.asarray(pts, float)).equations.round(5), axis=0)
    q = g._q @ e[:, :3].T + e[:, 3]
    m = (q <= 0.3 * g.h).all(-1)
    if not over:
        m &= g.id == 0
    g.fill(m, piece)
    lit = e[:, :3] @ np.array([0.0, 0.30, 0.95])
    face = np.argmax(q, -1)
    c = np.array([rgb(s) for s in cols])
    k = np.clip(((lit + 1) / 2 * len(cols)).astype(int), 0, len(cols) - 1)
    g.col[m] = c[k[face[m]]]
    if crease:
        two = np.sort(q, -1)[..., -2:]
        g.col[m & (two[..., 1] - two[..., 0] < 0.30 * g.h)] = rgb(crease)
    return m


def origami_swordfish(g):
    # one sheet of white paper with a red and a blue side: flat folds, sharp creases, a sail pleated like a fan
    X, Y, Z = C(g)
    white = ["FF6060", "FF7A72", "C9D2F2", "E6EAF8", "FFFFFF"]
    sec = [(0.80, 0.34, -0.32, 0.36), (0.30, 0.48, -0.52, 0.54), (-0.25, 0.41, -0.44, 0.50), (-0.75, 0.23, -0.22, 0.30), (-1.20, 0.10, -0.05, 0.13)]

    def cut(y, w, lo, hi):
        return [(w, y, 0.04), (-w, y, 0.04), (0.02, y, lo), (0.02, y, hi)]
    paper(g, [(0, 1.24, -0.02), (0.05, 1.20, 0.0), (-0.05, 1.20, 0.0)] + cut(*sec[0]), "Head", white)
    paper(g, cut(*sec[0]) + cut(*sec[1]), "Head", white)
    for i in range(3):
        paper(g, cut(*sec[i + 1]) + cut(*sec[i + 2]), f"Spine1_{i}", white)
    # crease lines: the back fold, the side fold, and where the sheets meet
    m = g.pick("^(Head|Spine1_.)$")
    sk = g.skin() & m
    dab(g, sk & (np.abs(Z - 0.04) < 0.5 * g.h), "9DB0F0")
    for y in (0.30, -0.25, -0.75):
        dab(g, sk & (np.abs(Y - y) < 0.5 * g.h), "9DB0F0")
    # washi print on the red side
    dot = (np.floor((Y + 5) / g.h) % 4 == 1) & (np.floor((Z + 5) / g.h + 2 * (np.floor((Y + 5) / g.h) // 4 % 2)) % 4 == 1)
    dab(g, sk & (Z < -0.02) & dot, "FFD8D0")
    # gill flap: a folded corner in blue
    paper(g, [(0.36, 0.42, 0.34), (0.46, 0.06, 0.04), (0.34, 0.42, -0.26), (0.58, 0.18, 0.04), (0.34, 0.36, 0.04)], "Head_flap", ["3050E0", "4060FF", "6C88FF"])
    # sword: one long fold, white above, red below
    paper(g, [(0.10, 1.05, 0.02), (-0.10, 1.05, 0.02), (0, 1.05, 0.12), (0, 1.05, -0.07), (0, 2.05, 0.10)], "Sword", ["FF6060", "FF6060", "C9D2F2", "FFFFFF", "FFFFFF"])
    # the sail: pleats, each one its own colour and a step to the side
    y0, n, w = 0.62, 9, 0.135
    for i in range(n):
        a, b = y0 - i * w, y0 - (i + 1) * w
        top = [0.78, 1.10, 1.20, 1.14, 1.04, 0.92, 0.80, 0.68, 0.56][i]
        nx = [0.78, 1.10, 1.20, 1.14, 1.04, 0.92, 0.80, 0.68, 0.56, 0.44][i + 1]
        col = ("4060FF", "8CA4FF")[i % 2]
        lean = 0.10
        g.sheet([(a, 0.22), (a - lean, top), (b - lean, nx - 0.06), (b, 0.18)], 0, "Spine1_0_fin" if i < 7 else "Spine1_1_fin", col, thick=1 if i % 2 else 3)
        g.sheet([(a - lean + 0.01, top - 0.10), (a - lean, top), (b - lean, nx - 0.06), (b - lean + 0.01, nx - 0.16)], 0, "Spine1_0_fin" if i < 7 else "Spine1_1_fin", "FFFFFF", thick=1 if i % 2 else 3, over=True)
    # tail: two long triangles, folded once
    for s, col, c2 in ((1, "4060FF", "8CA4FF"), (-1, "FF6060", "FF9C90")):
        g.sheet([(-1.02, 0.04), (-1.72, 0.04 + s * 0.90), (-1.42, 0.04 + s * 0.12)], 0, "Spine1_3_tail", col, thick=3, over=True)
        g.sheet([(-1.20, 0.04 + s * 0.05), (-1.72, 0.04 + s * 0.90), (-1.42, 0.04 + s * 0.12)], 0, "Spine1_3_tail", c2, thick=3, over=True)
    paper(g, cut(*sec[4]) + [(0.10, -1.10, 0.04), (-0.10, -1.10, 0.04), (0, -1.46, 0.04)], "Spine1_3", white)
    # side fins and belly fin
    for pts, col in (([(0, -0.16), (0.78, 0.22), (0.12, 0.14)], "FF6060"), ([(0, -0.16), (0.78, 0.22), (0.30, -0.10)], "FF9C90")):
        fin(g, (0.30, 0.42, -0.12), (0.72, -0.62, -0.55), (0, -1, 0.2), pts, "Fin_pectoral_L", col, smooth=False, over=True, thick=1.4)
    g.sheet([(-0.10, -0.34), (-0.52, -0.84), (-0.44, -0.22)], 0, "Spine1_1_fin", "4060FF", thick=3)
    g.sheet([(-0.28, -0.38), (-0.52, -0.84), (-0.44, -0.22)], 0, "Spine1_1_fin", "8CA4FF", thick=3, over=True)
    crumbs(g)
    smile(g, 0.86, 1.16, -0.08, 0.05, col="3A4270", wide=0.5)
    g.mirror()


def comet_narwhal(g):
    # an icy head that burns up as it flies: white hot in front, blue flames streaming back past its tail
    X, Y, Z = C(g)
    b = Body([(1.05, 0.42, -0.44, 0.30), (0.70, 0.59, -0.60, 0.50), (0.20, 0.61, -0.60, 0.60), (-0.35, 0.47, -0.42, 0.58), (-0.85, 0.27, -0.14, 0.50), (-1.28, 0.13, 0.16, 0.44)], nose=0.36)
    m, v = b.fill(g, "Body", "1E3478", p=2.15)
    parts(g, "SpineV1", [0.36, -0.12, -0.56, -0.96])
    g.col[m] = step(["9CF2FF", "6CD8F8", "2A4CA8", "223C8C", "1A2A60"], np.clip((v[m] + 1) / 2 + 0.02 * np.sin(Y[m] * 8), 0, 0.999))
    # frost over the face, ending in tongues of flame
    a = np.arctan2(np.abs(X), Z)
    lick = 0.14 * np.abs(((a / math.pi * 5) % 1) - 0.5) * 2
    e = Y - (0.38 + lick)
    f = g.pick("^(Head|SpineV1_0)$")
    dab(g, f & (e > -0.10), "3C78DC")
    dab(g, f & (e > 0.0), "80F0FF")
    dab(g, f & (e > 0.10), "C8FAFF")
    dab(g, f & (e > 0.22), "FFFFFF")
    dab(g, f & (e > 0.22) & (v < -0.55), "C8FAFF")
    smile(g, 0.76, 1.05, -0.22, 0.08, col="1A2A60", wide=0.6)
    dab(g, g.pick("^Head$") & g.skin() & (((Y - 0.62) / 0.10) ** 2 + ((Z + 0.10) / 0.06) ** 2 <= 1) & (np.abs(X) > 0.3), "80C8FF", flat=True)
    # horn, wound like a drill
    hm, t, _ = worm(g, [(0, 0.90, 0.24), (0, 1.40, 0.46), (0, 1.95, 0.72)], [0.12, 0.09, 0.02], "Horn", "FFFFFF")
    an = np.arctan2(X, Z - (0.24 + (Y - 0.9) * 0.45))
    dab(g, hm & (((t * 6 + an / (2 * math.pi)) % 1) < 0.40), "4CC8F0")
    g.ball((0, 1.95, 0.72), 0.06, "Horn_tip", "80F0FF", mat=1)
    # streaming flames
    hair = ["FFFFFF", "C8FAFF", "80F0FF", "3CA0F0", "2A58C8"]
    for pts, r in (
        ([(0, 0.55, 0.52), (0, 0.10, 0.80), (0, -0.45, 0.92), (0, -1.05, 1.22)], [0.16, 0.18, 0.12, 0.02]),
        ([(0.26, 0.48, 0.46), (0.40, 0.02, 0.66), (0.38, -0.55, 0.74), (0.50, -1.10, 0.98)], [0.13, 0.15, 0.10, 0.02]),
        ([(0.52, 0.42, 0.22), (0.68, -0.05, 0.30), (0.60, -0.62, 0.32), (0.74, -1.20, 0.46)], [0.12, 0.14, 0.09, 0.02]),
        ([(0.56, 0.40, -0.14), (0.68, -0.05, -0.14), (0.56, -0.55, -0.12), (0.66, -0.98, -0.06)], [0.11, 0.12, 0.08, 0.02]),
        ([(0.30, 0.38, -0.52), (0.34, -0.10, -0.56), (0.26, -0.60, -0.42), (0.32, -1.02, -0.42)], [0.09, 0.10, 0.07, 0.02]),
    ):
        worm(g, pts, r, "Body_flame", hair, over=False)
    parts(g, "SpineV1", [0.36, -0.12, -0.56, -0.96])
    # flippers and flukes
    fin(g, (0.50, 0.44, -0.40), (0.72, -0.50, -0.42), (0, -1, 0.1), [(-0.08, -0.15), (0.28, -0.18), (0.58, 0.0), (0.64, 0.18), (0.34, 0.22), (-0.05, 0.15)], "Fin_pectoral_L", ["223C8C", "3C78DC", "80F0FF"], rim="80F0FF", thick=2, skip=0.6)
    for pts, r in (([(0.04, -1.25, 0.30), (0.34, -1.42, 0.40), (0.66, -1.72, 0.56), (0.84, -2.02, 0.72)], [0.14, 0.16, 0.11, 0.02]),
                   ([(0.04, -1.30, 0.30), (0.20, -1.62, 0.40), (0.34, -1.92, 0.54)], [0.14, 0.12, 0.02]),
                   ([(0.0, -1.28, 0.34), (0.0, -1.56, 0.52), (0.0, -1.80, 0.80)], [0.12, 0.10, 0.02])):
        worm(g, pts, r, "SpineV1_4_tail", ["2A4CA8", "3C78DC", "80F0FF", "FFFFFF"], flat=(1, 1, 1.5))
    back = (g.pick("^SpineV1_[0123]$")) & (v > 0)
    specks(g, back, [(-0.20, 0.10, 2), (-0.46, 0.20, 1), (-0.70, 0.26, 2), (-0.98, 0.32, 1), (0.05, 0.12, 1)], "FFFFFF")
    g.mirror()


def starforged_shark(g):
    # hammered out of star iron: black plates with gold rims, molten light in the joints, fins like blades fresh from the fire
    X, Y, Z = C(g)
    b = Body([(1.30, 0.24, -0.10, 0.16), (1.00, 0.42, -0.36, 0.38), (0.50, 0.55, -0.54, 0.56), (-0.05, 0.52, -0.50, 0.60), (-0.60, 0.34, -0.28, 0.46), (-1.15, 0.15, -0.04, 0.26)], nose=0.16)
    m, v = b.fill(g, "Body", "34344F", p=2.3)
    cuts = [0.36, -0.08, -0.48, -0.86]
    parts(g, "Spine1", cuts)
    g.col[m] = step(["FFD868", "E8A83C", "4A4A6E", "3C3C5C", "2C2C46"], np.clip((v[m] + 1) / 2 + 0.03, 0, 0.999))
    # plates: raised, each lies over the next, gold rim, molten seam
    for i, y in enumerate(cuts):
        slope = Y - (y + 0.10 * (1 - v ** 2))
        body = m & (v > -0.42)
        seam = body & g.skin() & (np.abs(slope) < 0.55 * g.h)
        dab(g, seam, "FF6A20", mat=1)
        dab(g, body & g.skin() & (np.abs(slope - 1.05 * g.h) < 0.52 * g.h), "FFC94C")
    # brow plate with a gold edge
    hd = g.pick("^Head$")
    # gills: molten slits
    for q in (0.60, 0.51):
        dab(g, side_skin(g) & hd & (np.abs(Y - q) < 0.5 * g.h) & (np.abs(Z + 0.04) < 0.16), "FF6A20", mat=1)
    grin(g, -0.17, 0.12, 0.62, 1.55, 0.17, 3.5, tooth="FFF0C0", gum="B06A20", deep="FF6A20", top="^Head$", long=0.85)
    # the star that made it, burning in its side
    d = np.hypot(Y - 0.14, Z - 0.10)
    g.fill((d < 0.31) & (X > 0.3) & (X < 0.60), "Spine1_0_forge", "FFC94C")
    g.fill((d < 0.25) & (X > 0.3) & (X < 0.60), "Spine1_0_forge", "5A1E14")
    decal(g, "...#...\n..###..\n#######\n.#####.\n..###..\n.##.##.\n.#...#.", 0, 1, (0.14, 0.10), {"#": "FFF0B0"}, on="forge")
    # helmet crest
    worm(g, [(0, 1.18, 0.20), (0, 0.92, 0.42), (0, 0.55, 0.62), (0, 0.30, 0.74)], [0.05, 0.07, 0.07, 0.03], "Head_crest", "FFC94C")
    worm(g, [(0.20, 1.12, 0.14), (0.40, 0.92, 0.27), (0.52, 0.64, 0.30)], [0.05, 0.06, 0.05], "Head_brow", "FFC94C")
    # rivets
    for y, z in ((0.26, 0.40), (-0.18, 0.40), (-0.56, 0.32), (-0.18, -0.12), (-0.56, -0.02), (0.44, 0.40)):
        j = g.at(0, y, z)
        dab(g, side_skin(g) & (np.arange(g.shape[1])[None, :, None] == j[1]) & (np.arange(g.shape[2])[None, None, :] == j[2]), "FFE9A0", flat=True)
    hot = ["34344F", "34344F", "7A2A20", "FF6A20", "FFC94C"]

    def blade(o, U, V, pts, piece, thick=1):
        k = fin(g, o, U, V, pts, piece, "34344F", smooth=False, thick=thick, over=False)
        U = np.asarray(U, float) / np.linalg.norm(U)
        V = np.asarray(V, float) - (np.asarray(V, float) @ U) * U
        V /= np.linalg.norm(V)
        q = g._q - np.asarray(o, float)
        d = edge(np.asarray(pts, float), q @ U, q @ V)
        base = np.hypot(q @ U, q @ V)
        big = max(np.hypot(*p) for p in pts)
        e = d / g.h
        far = base > 0.30 * big
        for lim, col in ((3.6, "7A2A20"), (2.5, "FF6A20"), (1.2, "FFE08A")):
            g.col[k & far & (e < lim)] = rgb(col)
        g.col[k & ~far] = rgb("FFC94C")
        g.col[k & (base < 0.22 * big)] = rgb("34344F")
    blade((0, -0.02, 0.50), (0, -0.35, 1), (0, -1, 0), [(-0.05, -0.30), (0.45, -0.24), (0.98, 0.18), (0.40, 0.14), (0.28, 0.30), (-0.05, 0.34)], "Spine1_0_fin", 3)
    blade((0, -1.06, 0.12), (0, -0.62, 1), (0, -1, -0.4), [(-0.05, -0.14), (0.50, -0.20), (1.20, 0.10), (0.55, 0.16), (0.30, 0.26), (0.0, 0.22)], "Spine1_3_fin", 3)
    blade((0, -1.06, 0.08), (0, -0.70, -1), (0, -1, 0.4), [(-0.05, -0.12), (0.36, -0.16), (0.86, 0.08), (0.36, 0.16), (0.0, 0.24)], "Spine1_3_fin", 3)
    blade((0.42, 0.34, -0.28), (0.85, -0.45, -0.35), (0, -1, 0), [(-0.05, -0.20), (0.36, -0.14), (0.98, 0.36), (0.44, 0.24), (0.30, 0.34), (0.0, 0.26)], "Fin_pectoral_L", 2)
    blade((0, -0.66, -0.16), (0, -0.6, -1), (0, -1, 0), [(-0.05, -0.12), (0.42, 0.10), (0.0, 0.18)], "Spine1_2_fin", 3)
    g.mirror()


def hourglass_narwhal(g):
    # an hourglass that swims: two glass bulbs with running sand between violet caps, narwhal at both ends
    X, Y, Z = C(g)
    R = np.hypot(X, Z)
    # head
    b = Body([(1.36, 0.36, -0.36, 0.26), (1.05, 0.50, -0.50, 0.42), (0.70, 0.52, -0.52, 0.50), (0.60, 0.50, -0.50, 0.50)], nose=0.30)
    m, v = b.fill(g, "Head", "EAC888", p=2.15)
    g.col[m] = step(["FFF6D8", "FFEEC4", "EEC988", "E0B46C", "D09E54"], np.clip((v[m] + 1) / 2, 0, 0.999))
    # glass bulbs
    prof = PchipInterpolator([-1.02, -0.90, -0.70, -0.48, -0.32, -0.20, -0.08, 0.08, 0.28, 0.46, 0.58], [0.34, 0.45, 0.49, 0.36, 0.17, 0.09, 0.17, 0.38, 0.52, 0.48, 0.36])
    inn = (Y > -1.02) & (Y < 0.58)
    rad = np.where(inn, prof(np.clip(Y, -1.02, 0.58)), 0)
    bulb = inn & (R <= rad)
    core = inn & (R <= rad - 1.15 * g.h)
    g.fill(bulb, "Body_glass", "CFEFFF", mat=2)
    g.clear(core)
    level = np.where(Y > -0.20, -0.02 - 0.45 * np.abs(Y - 0.25), 0.08 - 0.62 * np.abs(Y + 0.62))
    sand = inn & (R <= rad - 0.05 * g.h) & (Z < level)
    sand |= (R < 0.085) & (Y > -0.62) & (Y < 0.22)
    g.fill(sand, "Body_sand", "F0C46A", mat=0)
    top = sand & (Z > level - 1.1 * g.h) & (Y != 0)
    dab(g, top, "FFE9A0")
    dab(g, sand & (Z < level - 0.26), "DDA64E")
    n = vf.noise(g.shape, 11)
    dab(g, sand & (n > 0.93), "FFF6D0")
    # shine on the glass
    dab(g, bulb & ~sand & (np.abs(np.arctan2(X, Z) - 0.75) < 0.16) & ((np.abs(Y - 0.28) < 0.14) | (np.abs(Y + 0.70) < 0.13)), "FFFFFF")
    # caps with gold rims, posts
    for y, r in ((0.62, 0.62), (-1.05, 0.58)):
        g.fill((np.abs(Y - y) < 0.075) & (R <= r), "Body_cap", "7A5AF8")
        g.fill((np.abs(Y - y) < 0.075) & (R <= r) & (R > r - 0.07), "Body_cap", "FFC94C")
        g.fill((np.abs(Y - y) < 0.03) & (R <= r + 0.045) & (R > r - 0.07), "Body_cap", "FFE9A0")
    for a in (45, 135):
        x, z = 0.55 * math.sin(math.radians(a)), 0.55 * math.cos(math.radians(a))
        worm(g, [(x, 0.58, z), (x, 0.40, z * 1.02), (x, -0.80, z * 1.02), (x, -1.0, z)], 0.035, "Body_rod", "8060FF")
        for y in (-0.20,):
            g.ball((x, y, z * 1.02), 0.075, "Body_rod", "FFC94C")
    ring(g, (0, -0.20, 0), (0, 1, 0), 0.10, (0.04, 0.045), "Body_neck", "FFC94C")
    # tail
    t = Body([(-1.05, 0.42, -0.36, 0.40), (-1.30, 0.28, -0.18, 0.36), (-1.62, 0.13, 0.08, 0.34)])
    tm, tv = t.fill(g, "Body_stock", "EAC888", p=2.1, over=False)
    g.col[tm] = step(["FFF6D8", "FFEEC4", "EEC988", "E0B46C", "D09E54"], np.clip((tv[tm] + 1) / 2, 0, 0.999))
    parts(g, "SpineV1", [0.70, -0.20, -0.97, -1.34])
    flukes(g, (0, -1.60, 0.22), 0.88, "SpineV1_3_tail", ["E0B46C", "EEC988", "FFE9A0"], rim="8060FF", lift=0.35)
    fin(g, (0.46, 0.92, -0.36), (0.68, -0.60, -0.42), (0, -1, 0.1), [(-0.08, -0.14), (0.24, -0.18), (0.50, 0.0), (0.56, 0.18), (0.28, 0.20), (-0.05, 0.14)], "Fin_pectoral_L", ["E0B46C", "EEC988", "FFE9A0"], rim="8060FF", thick=2, skip=0.6)
    # violet freckles, smile, horn
    specks(g, g.pick("^Head$"), [(0.84, 0.30, 2), (0.98, 0.40, 1), (0.78, 0.12, 1)], "8060FF")
    smile(g, 1.05, 1.36, -0.20, 0.08, col="5A3A2A", wide=0.6)
    dab(g, g.pick("^Head$") & g.skin() & (((Y - 0.90) / 0.09) ** 2 + ((Z + 0.14) / 0.055) ** 2 <= 1) & (np.abs(X) > 0.25), "FFA08C", flat=True)
    hm, t, _ = worm(g, [(0, 1.18, 0.24), (0, 1.55, 0.46), (0, 2.02, 0.76)], [0.115, 0.09, 0.02], "Horn", "FFF0C0")
    an = np.arctan2(X, Z - (0.24 + (Y - 1.18) * 0.6))
    dab(g, hm & (((t * 6 + an / (2 * math.pi)) % 1) < 0.42), "8060FF")
    g.glass = {"SpineV1_0": 45, "SpineV1_1": 45, "Head": 45}
    g.mirror()


TWEAKS = {
    "Jelly Lamp": {"blank": ("front", (-0.95, -0.95, -1.52), (0.95, 0.95, 1.2)), "paint": jelly_lamp, "tones": SOFT,
                   "eye": eye(front_eyes(0.29, 0.7, 0.44, 0.14), 3.35, bulge=4, iris="C8641E")},
    "Supernova Jelly": {"blank": ("front", (-1.25, -1.1, -1.45), (1.25, 1.05, 1.58)), "paint": supernova, "tones": SOFT,
                        "eye": eye(front_eyes(0.30, 0.5, 0.40, 0.15), 3.35, bulge=4, iris="F0641E")},
    "Moonbeam Jelly": {"blank": ("front", (-1.15, -0.5, -1.95), (1.15, 0.5, 1.1)), "paint": moonbeam, "tones": SOFT,
                       "eye": eye(front_eyes(0.25, 0.4, 0.75, 0.13), 3.35, pupil="26305E", bulge=4, iris="6C8CFF")},
    "Cloud Whale": {"blank": ("side", (-1.15, -2.0, -1.15), (1.15, 1.3, 1.5)), "paint": cloud_whale, "tones": SOFT,
                    "eye": eye(side_eyes(0.80, 0.17, 0.6, 0.18), 3.85, pupil="16265E", bulge=4, iris="4FA8FF")},
    "Echo Eel": {"blank": ("side", (-0.75, -1.95, -0.62), (0.80, 2.08, 0.92)), "paint": echo_eel, "tones": SOFT,
                 "eye": eye(side_eyes(1.12, 0.10, 0.36, 0.15), 3.35, bulge=6, iris="C03CF0")},
    "Clockwork Carp": {"blank": ("side", (-0.95, -1.82, -0.85), (0.95, 1.30, 1.28)), "paint": clockwork_carp, "tones": {"scales": 0.6, "grain": 0.6},
                       "eye": eye(side_eyes(0.80, 0.12, 0.40, 0.17), 3.85, iris="3FA9A0")},
    "Nova Hammerhead": {"blank": ("side", (-1.15, -1.75, -0.75), (1.15, 1.35, 1.1)), "paint": nova_hammerhead, "tones": SOFT,
                        "eye": eye(side_eyes(0.80, 0.04, 1.04, 0.17), 3.85, iris="FFB420")},
    "Astro Orca": {"blank": ("side", (-1.1, -1.8, -0.9), (1.1, 1.35, 1.4)), "paint": astro_orca, "tones": SOFT,
                   "eye": eye(side_eyes(0.99, 0.04, 0.45, 0.15), 3.35, iris="28C8DC")},
    "Wormhole Angler": {"blank": ("side", (-0.95, -1.70, -0.85), (0.95, 1.68, 1.42)), "paint": wormhole_angler, "tones": SOFT,
                        "eye": eye(side_eyes(0.62, 0.30, 0.6, 0.18), 3.85, bulge=6, iris="F040E0")},
    "Nightmare Angler": {"blank": ("side", (-1.30, -1.95, -0.88), (1.30, 1.62, 1.42)), "paint": nightmare_angler, "tones": SOFT,
                         "eye": eye(side_eyes(0.60, 0.26, 0.6, 0.18), 3.7, white="FF3A50", pupil="140008", lid=0.35)},
    "Kaleidoscope Koi": {"res": 60, "blank": ("side", (-0.95, -2.12, -0.75), (0.95, 1.30, 1.15)), "paint": kaleidoscope_koi, "tones": {"scales": 0, "grain": 0.2, "rays": 0.4},
                         "eye": eye(side_eyes(0.80, 0.07, 0.4, 0.17), 3.35, iris="20C0A0")},
    "Snoozing Orca": {"blank": ("side", (-1.05, -1.85, -0.85), (1.05, 1.45, 1.92)), "paint": snoozing_orca, "tones": SOFT, "eye": False},
    "Origami Swordfish": {"res": 66, "blank": ("side", (-0.95, -1.78, -0.92), (0.95, 2.08, 1.24)), "paint": origami_swordfish, "tones": {"scales": 0, "grain": 0, "rays": 0, "dither": 0, "light": 0.7},
                          "eye": eye(side_eyes(0.62, 0.12, 0.3, 0.17), 3.85, pupil="26305E", bulge=4, iris="3C6CFF")},
    "Comet Narwhal": {"blank": ("side", (-1.05, -2.08, -0.82), (1.05, 2.02, 1.28)), "paint": comet_narwhal, "tones": SOFT,
                      "eye": eye(side_eyes(0.67, 0.06, 0.55, 0.17), 3.85, pupil="142050", bulge=4, iris="30B4FF")},
    "Starforged Shark": {"blank": ("side", (-1.30, -1.95, -0.98), (1.30, 1.36, 1.55)), "paint": starforged_shark, "tones": {"scales": 0, "grain": 0.5, "rays": 0},
                         "eye": eye(side_eyes(0.84, 0.12, 0.45, 0.17), 3.85, white="FFF0C0", pupil="1A1026", lid=0.35, iris="FF7A1E")},
    "Hourglass Narwhal": {"blank": ("side", (-0.95, -2.02, -0.75), (0.95, 2.08, 0.92)), "paint": hourglass_narwhal, "tones": SOFT,
                          "eye": eye(side_eyes(1.00, 0.06, 0.5, 0.17), 3.35, bulge=4, iris="8060FF")},
}
