"""The 25 Mythic fish, each sculpted from nothing out of its own idea (no old shape files used).
Everything here is measured in pixels: one pixel is 0.05 shape units (U); a fish is about 70 long."""
import math

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

import voxfish as vf

U = 0.05
INK = "17131F"


def rgb(s):
    return vf.hexrgb(s).astype(float) if isinstance(s, str) else np.asarray(s, float)


def ramp(stops, t):
    """colours (n x 3) at t = 0 .. 1 along the stops"""
    c = np.array([vf.oklab(rgb(s)) for s in stops])
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), max(len(stops) - 2, 0))
    return vf.rgb(c[i] + (c[np.minimum(i + 1, len(stops) - 1)] - c[i]) * (t - i)[:, None])


def steps(stops, t):
    c = np.array([rgb(s) for s in stops])
    return c[np.clip((np.asarray(t) * len(stops)).astype(int), 0, len(stops) - 1)]


def curve(pts, n=200):
    """a smooth line through the points, evenly spaced"""
    p = np.asarray(pts, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    d = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1)))]
    q = CubicSpline(d, p)(np.linspace(0, d[-1], n * 4))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, q[:, k]) for k in range(q.shape[1])], 1)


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


def rounded(o, k=5):
    p = np.asarray(o, float)
    out = []
    for i in range(len(p)):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for t in np.arange(k) / k:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


class Px:
    """a sculptor: the grid of a fish, measured in pixels"""

    def __init__(self, g):
        self.g = g
        self.h = g.h / U
        self.X, self.Y, self.Z = [c / U for c in g.centres()]
        self.x = np.abs(self.X)
        self.q = np.stack([self.X, self.Y, self.Z], -1)

    # ---- the basics
    def put(self, m, piece, col, over=True, **kw):
        """fill; col: a colour, a list + `by` (0..1 field) for a ramp"""
        if not over:
            m = m & (self.g.id == 0)
        by, hard = kw.pop("by", None), kw.pop("hard", False)
        self.g.mat[m] = 0
        self.g.flat[m] = False
        self.g.fill(m, piece, **kw)
        if by is None:
            self.g.col[m] = rgb(col)
        else:
            self.g.col[m] = (steps if hard else ramp)(col, by[m])
        return m

    def dab(self, m, col, by=None, hard=False, **kw):
        """colour only what is there already"""
        m = m & (self.g.id > 0)
        self.g.mat[m] = 0
        self.g.fill(m, **kw)
        if col is not None:
            self.g.col[m] = rgb(col) if by is None else (steps if hard else ramp)(col, by[m])
        return m

    def on(self, rx):
        return self.g.pick(rx)

    def ball(self, c, r, piece, col, over=True, p=2.0, **kw):
        r = np.maximum(np.broadcast_to(np.asarray(r, float), 3), 0.5 * self.h)
        e = sum(np.abs((k - c[i]) / r[i]) ** p for i, k in enumerate((self.X, self.Y, self.Z)))
        return self.put(e <= 1, piece, col, over, **kw)

    def pair(self, c, r, piece, col, over=True, p=2.0, **kw):
        """the same ball on both sides"""
        r = np.maximum(np.broadcast_to(np.asarray(r, float), 3), 0.5 * self.h)
        e = sum(np.abs((k - c[i]) / r[i]) ** p for i, k in enumerate((self.x, self.Y, self.Z)))
        return self.put(e <= 1, piece, col, over, **kw)

    def worm(self, pts, r, piece, col, over=True, both=False, by=None, flat=None, n=140, **kw):
        """a tube along a smooth line; r = radii from start to end; piece = a name or a list (cut in even parts);
        both = on both sides (points with x > 0). Returns mask, t"""
        X = self.x if both else self.X
        q = np.stack([X, self.Y, self.Z], -1)
        line = curve(pts, n)
        r = np.atleast_1d(np.asarray(r, float))
        rr = np.maximum(np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r) if len(r) > 1 else np.full(n, r[0]), 0.56 * self.h)
        w = np.asarray(flat if flat is not None else (1, 1, 1), float)
        lo, hi = line.min(0) - rr.max() / w - 1, line.max(0) + rr.max() / w + 1
        box = ((q >= lo) & (q <= hi)).all(-1)
        c = q[box]
        d, i = cKDTree(line * w).query(c * w, k=8)
        d = d / rr[i]
        k = np.argmin(d, 1)
        best, bi = d[np.arange(len(c)), k], i[np.arange(len(c)), k]
        m, t = np.zeros(self.g.shape, bool), np.zeros(self.g.shape)
        m[box], t[box] = best <= 1, bi / (n - 1)
        self.off, self.rr = np.zeros(q.shape), rr
        self.off[box] = (c - line[bi]) / rr[bi][:, None]
        if not over:
            m &= self.g.id == 0
        names = [piece] if isinstance(piece, str) else piece
        k = np.minimum((t * len(names)).astype(int), len(names) - 1)
        for i, nm in enumerate(names):
            mm = m & (k == i)
            if isinstance(col, str):
                self.put(mm, nm, col, **kw)
            else:
                self.put(mm, nm, col, by=t, **kw)
        self.line = line
        return m, t

    def arm(self, i, j, pts, r, n, col, under=None, suck=None, ref=(0, 0, -1), dots=None, back=None, over=True, step=3.4):
        """a pair of arms Arm<i> (x > 0) and Arm<j>, or a single one when j is None. under = colour of the inside,
        suck = suckers on it, back = colour on the outside; ref = which way the inside faces where it grows"""
        X = self.x if j is not None else self.X
        m, t = self.worm(pts, r, [f"Arm{i}_{k}" for k in range(n)], col, both=j is not None, over=over)
        line = self.line
        T = np.gradient(line, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        N = np.zeros_like(T)
        v = np.asarray(ref, float)
        for q in range(len(T)):
            v = v - (v @ T[q]) * T[q]
            v /= max(np.linalg.norm(v), 1e-9)
            N[q] = v
        L = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        idx = np.round(t * (len(T) - 1)).astype(int)
        s = (self.off * N[idx]).sum(-1)
        if under:
            self.dab(m & (s > 0.42), under)
        if back:
            self.dab(m & (s < -0.62) & (((t * L / (step * 1.6)) % 1) < 0.5), back)
        if suck:
            self.dab(m & (s > 0.62) & (((t * L / step) % 1) < 0.52), suck)
        if j is not None:
            for k in range(n):
                self.g.id[m & (self.X < 0) & (self.g.id == self.g.piece(f"Arm{i}_{k}"))] = self.g.piece(f"Arm{j}_{k}")
        return m, t, s

    def ahead(self):
        """the foremost solid cell of every line along y"""
        s = self.g.id > 0
        return s & (np.cumsum(s[:, ::-1], 1)[:, ::-1] == 1)

    def maw(self, cz, w, h, deep, top=4, low=3, tooth="FFF4DC", dark="1C0614", gum="7A1236", bend=0.0, step=4.0, long=0.55, front=True):
        """a mouth cut into a face that looks forward: middle height cz, half width w, half height h"""
        zz = self.Z - cz - bend * (self.X / w) ** 2 * h
        el = (self.x / w) ** 2.4 + np.abs(zz / h) ** 2.4
        s = self.g.id > 0
        n = np.cumsum(s[:, ::-1], 1)[:, ::-1]
        k = int(round(deep / self.h))
        head = self.g.pick("^Head")
        cut = s & (n <= k) & (el < 1) & (self.Y > 0) & head
        wall = s & (n == k + 1) & (el < 1) & (self.Y > 0)
        lip = s & (n <= 1) & (el >= 1) & (el < 1.65) & (self.Y > 0) & head
        first = cut & (n <= 2)
        self.g.clear(cut)
        self.dab(wall, dark, flat=True)
        self.dab(lip, gum)
        f = np.abs(((self.X / step + 0.5) % 1) * 2 - 1)
        edge_ = h * np.clip(1 - (self.x / w) ** 2.4, 0, 1) ** (1 / 2.4)
        up = first & (zz > edge_ - 2 * h * long * f) & (f > 0.2)
        dn = first & (zz < -edge_ + 2 * h * long * 0.75 * (1 - f)) & (f < 0.8)
        self.put(up | dn, "Head_teeth", tooth, flat=True)
        return cut, wall

    def horn(self, pts, r, piece, col, band=None, bands=5, tip=None, both=True, over=True, **kw):
        m, t = self.worm(pts, r, piece, col, both=both, over=over, **kw)
        if band:
            self.dab(m & ((t * bands) % 1 < 0.42) & (t < 0.86), band)
        if tip:
            self.dab(m & (t > 0.80), tip)
        return m, t

    def fin(self, o, U_, V_, pts, piece, col, rim=None, ray=None, rays=5, thick=1, smooth=True, over=False, both=True, rimw=1.2, skip=0.35, hard=False, **kw):
        """a flat fin standing anywhere: o = where it grows, U_ and V_ = its two directions, pts = outline in (u, v).
        col: one colour or a ramp from o outward (hard = in steps); ray = colour of the bony lines"""
        U_ = np.asarray(U_, float) / np.linalg.norm(U_)
        V_ = np.asarray(V_, float) - (np.asarray(V_, float) @ U_) * U_
        V_ /= np.linalg.norm(V_)
        N = np.cross(U_, V_)
        q = (self.x if both else self.X) - o[0], self.Y - o[1], self.Z - o[2]
        line = rounded(pts) if smooth else np.asarray(pts, float)
        big = np.hypot(line[:, 0], line[:, 1]).max()
        n = q[0] * N[0] + q[1] * N[1] + q[2] * N[2]
        near = (np.abs(n) <= 0.5 * thick * self.h * np.abs(N).sum() + 1e-9) & (q[0] ** 2 + q[1] ** 2 + q[2] ** 2 < (big + 2) ** 2)
        if not over:
            near &= self.g.id == 0
        # only the cells near its plane are looked at from here on
        q = np.stack([k[near] for k in q], -1)
        a, b = q @ U_, q @ V_
        ok = inside(line, a, b)
        m = np.zeros(self.g.shape, bool)
        m[near] = ok
        a, b = a[ok], b[ok]
        far = np.hypot(a, b)
        if isinstance(piece, str) and piece.endswith("_L"):
            self.put(m & (self.X >= 0), piece, "FFFFFF", **kw)
            self.put(m & (self.X < 0), piece[:-2] + "_R", "FFFFFF", **kw)
        else:
            self.put(m, piece, "FFFFFF", **kw)
        c = np.repeat(rgb(col)[None], len(far), 0) if isinstance(col, str) else (steps if hard else ramp)(col, far / big * 0.999)
        if ray:
            an = np.arctan2(b, a)
            la = np.arctan2(line[:, 1], line[:, 0])[np.hypot(line[:, 0], line[:, 1]) > 0.4 * big]
            k = (an - la.min()) / max(np.ptp(la), 1e-6) * rays
            c[(k % 1 < 0.38) & (far > 0.12 * big)] = rgb(ray)
        if rim:
            c[(edge(line, a, b) < rimw * self.h) & (far > skip * big)] = rgb(rim)
        self.g.col[m] = c
        out = np.zeros(self.g.shape)
        out[m] = far / big
        return m, out

    def ring(self, c, axis, R, r, piece, col, over=True, **kw):
        A = np.asarray(axis, float) / np.linalg.norm(axis)
        q = self.q - np.asarray(c, float)
        al = q @ A
        d = np.linalg.norm(q - al[..., None] * A, axis=-1)
        r = np.maximum(np.broadcast_to(np.asarray(r, float), 2), 0.55 * self.h)
        return self.put(((d - R) / r[0]) ** 2 + (al / r[1]) ** 2 <= 1, piece, col, over, **kw)

    def zig(self, pts, r, piece, col, both=False, over=True, **kw):
        """straight pieces with corners: lightning"""
        q = np.stack([self.x if both else self.X, self.Y, self.Z], -1)
        p = np.asarray(pts, float)
        rr = np.broadcast_to(np.asarray(r, float), len(p)) if np.ndim(r) == 0 else np.asarray(r, float)
        m = np.zeros(self.g.shape, bool)
        for a, b, ra, rb in zip(p[:-1], p[1:], rr[:-1], rr[1:]):
            ab = b - a
            t = np.clip(((q - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            m |= np.linalg.norm(q - a - t[..., None] * ab, axis=-1) <= np.maximum(ra + (rb - ra) * t, 0.6 * self.h)
        return self.put(m, piece, col, over, **kw)

    def crumbs(self, most=8):
        """the last step: takes away bits that hang on nothing"""
        from scipy import ndimage as nd
        lab, k = nd.label(self.g.id > 0, np.ones((3, 3, 3)))
        for i, s in enumerate(nd.sum(np.ones(self.g.shape), lab, range(1, k + 1))):
            if s <= most:
                self.g.clear(lab == i + 1)
        # light that is buried costs triangles and nobody sees it
        self.g.mat[(self.g.mat == 1) & ~self.g.skin()] = 0

    def patch(self, art, axis, sign, at, pal, on=None, lift=0, both=False, mat=0, piece=None):
        """pixel art on the skin, seen along an axis; the left of the art is the nose (side) or its right (front)"""
        g = self.g
        a, b = [k for k in range(3) if k != axis]
        rows = art.strip("\n").split("\n")
        H, W = len(rows), max(map(len, rows))
        p = [0, 0, 0]
        p[a], p[b] = at[0] * U, at[1] * U
        c0 = g.at(*p)
        solid = g.id > 0 if on is None else g.pick(on)
        for sg in ((1, -1) if both else (sign,)):
            for r, row in enumerate(rows):
                for c, ch in enumerate(row):
                    if ch not in pal:
                        continue
                    i, j = c0[a] - (c - (W - 1) // 2), c0[b] + ((H - 1) // 2 - r)
                    if not (0 <= i < g.shape[a] and 0 <= j < g.shape[b]):
                        continue
                    ix = [0, 0, 0]
                    ix[a], ix[b] = i, j
                    ix[axis] = slice(None)
                    col = np.nonzero(solid[tuple(ix)])[0]
                    if not len(col):
                        continue
                    k = col.max() if sg > 0 else col.min()
                    for s in range(lift + 1):
                        ix[axis] = k
                        src = g.id[tuple(ix)]
                        ix[axis] = k + s * sg
                        u = tuple(ix)
                        g.id[u] = g.piece(piece) if piece else src
                        g.col[u], g.flat[u], g.mat[u] = rgb(pal[ch]), True, mat


class Serp:
    """a long body in the middle plane: pts = (y, z) from the head to the tail tip.
    fields for every cell: t 0..1 along it, s pixels along it, u height over the middle line (+ = back),
    v -1 belly .. 1 back (angle round the body), a = pixels round the body from its side line"""

    def __init__(self, P, pts, w, h, joints=7, p=2.2, limb="Spine1", first=0.0):
        self.P, self.p, self.limb = P, p, limb
        g = P.g
        n = 260
        line = curve(pts, n)
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        self.L = d[-1]
        tt = d / d[-1]
        f = lambda r: PchipInterpolator(np.linspace(0, 1, len(r)), r)(tt)  # noqa: E731
        self.wl, self.hl = f(w), f(h)
        T = np.gradient(line, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        N = np.stack([T[:, 1], -T[:, 0]], 1)
        self.line, self.T, self.N, self.tt = line, T, N, tt
        Y, Z = P.Y[0], P.Z[0]
        best, bi = np.full(Y.shape, 9e9), np.zeros(Y.shape, int)
        for i in range(n):
            dd = np.hypot(Y - line[i, 0], Z - line[i, 1]) - self.hl[i]
            k = dd < best
            best[k], bi[k] = dd[k], i
        cy, cz = Y - line[bi, 0], Z - line[bi, 1]
        up = lambda a: np.broadcast_to(a, g.shape)  # noqa: E731
        self.t, self.s = up(tt[bi]), up(d[bi])
        self.u = up(cy * N[bi, 0] + cz * N[bi, 1])
        self.e = up(cy * T[bi, 0] + cz * T[bi, 1])
        self.W, self.H = up(self.wl[bi]), up(self.hl[bi])
        an = np.arctan2(self.u / self.H, P.x / self.W)
        self.v = an / (math.pi / 2)
        self.a = an * (self.W + self.H) / 2
        self.cut = np.asarray(joints) if np.ndim(joints) else np.linspace(first, 1, joints + 1)[1:-1]
        self.k = np.zeros(g.shape, int)
        for c in self.cut:
            self.k += self.t > c

    def mask(self, grow=0.0):
        end = np.where((self.t <= 0) | (self.t >= 1), self.e, 0)
        w, h = np.maximum(self.W + grow, 0.55 * self.P.h), np.maximum(self.H + grow, 0.55 * self.P.h)
        return (self.P.x / w) ** self.p + (np.abs(self.u) / h) ** self.p + (end / h) ** 2 <= 1

    def put(self, m, tag, col, over=True, **kw):
        """like Px.put, with the names of the joints"""
        if not over:
            m = m & (self.P.g.id == 0)
        for k in np.unique(self.k[m]):
            self.P.put(m & (self.k == k), f"{self.limb}_{k}{tag}", col, **kw)
        return m

    def body(self, cols, grow=0.0, over=True):
        """cols: belly .. back, as a ramp by v"""
        return self.put(self.mask(grow), "", cols, over, by=(self.v + 1) / 2)

    def scales(self, m, dark, light=None, size=4.0, deep=0.30):
        size = size * self.P.h
        r = np.floor(self.a / size)
        q = (self.s / size + 0.5 * (r % 2)) % 1
        f = np.abs((self.a / size) % 1 - 0.5) * 2
        e = 1 - deep - 0.45 * f ** 2
        self.P.dab(m & (q > e) & (q <= e + deep), dark)
        if light:
            self.P.dab(m & (q > e + deep) & (f < 0.7), light)
        return m

    def belly(self, below, col, line, step=3.6, grow=0.0, light=None):
        """broad belly plates"""
        m = self.mask(grow) & (self.v < below)
        self.put(m, "", col)
        self.P.dab(m & ((self.s / (step * self.P.h)) % 1 < 0.30), line)
        if light:
            self.P.dab(m & ((self.s / (step * self.P.h)) % 1 > 0.72), light)
        return m

    def crest(self, height, tag, cols, thick=1.0, over=False, step=None, bite=0.45, lean=0.0, t0=0.0, t1=1.0, ray=None, rim=None, base=0.5, **kw):
        """a fin on the back: height(t) in pixels; step = pixels between its points, bite = how deep the gaps go"""
        d = self.u - self.H
        s = self.s + lean * np.maximum(d, 0)
        hh = np.array([height(k) for k in self.tt])
        top = np.interp(self.t, self.tt, hh)
        if step:
            f = (s / step) % 1
            top = top * (1 - bite * f)
        m = (P_x(self) <= 0.5 * thick * self.P.h) & (d <= top) & (self.u > 0) & (d > -2) & (self.t >= t0) & (self.t <= t1) & (np.abs(self.e) < 2 * self.P.h) & (top > 0.8)
        r = np.clip(d / np.maximum(top, 1e-6), 0, 1)
        m = m & (self.P.g.id == 0) if not over else m
        self.put(m, tag, cols, by=r, **kw)
        if step and ray:
            self.P.dab(m & (f < 0.28), ray)
        if rim:
            self.P.dab(m & (top - d < 1.3 * self.P.h) & (d > 0.35 * top), rim)
        return m, r

    def at(self, t, u=0.0, x=0.0):
        """the place (x, y, z) at t along the body, u pixels from its middle line toward the back"""
        i = int(np.argmin(np.abs(self.tt - t)))
        p = self.line[i] + self.N[i] * u
        return np.array([x, p[0], p[1]])

    def dirs(self, t):
        i = int(np.argmin(np.abs(self.tt - t)))
        return np.array([0, *self.T[i]]), np.array([0, *self.N[i]])

    def width(self, t):
        return float(np.interp(t, self.tt, self.wl)), float(np.interp(t, self.tt, self.hl))


def P_x(S):
    return S.P.x


class Sub(Px):
    """a smaller sculptor on both sides of the fish: its own middle (x0, y0, z0), size and turn to the side.
    Everything made with it comes twice, left and right"""

    def __init__(self, P, x0, y0, z0, size=1.0, yaw=0.0):
        self.g, self.h = P.g, P.h / size
        k = math.tan(math.radians(yaw))
        self.Y, self.Z = (P.Y - y0) / size, (P.Z - z0) / size
        self.X = (P.x - x0) / size - k * self.Y
        self.x = np.abs(self.X)
        self.q = np.stack([self.X, self.Y, self.Z], -1)


class Fr:
    """a tilted head: a = pixels toward the nose, b = up, from the place (y, z)"""

    def __init__(self, P, y, z, tilt=0.0):
        self.P, self.y, self.z, self.tilt = P, y, z, tilt
        c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        self.c, self.s_ = c, s
        dy, dz = P.Y - y, P.Z - z
        self.a, self.b = dy * c + dz * s, -dy * s + dz * c

    def at(self, x, a, b):
        return (x, self.y + a * self.c - b * self.s_, self.z + a * self.s_ + b * self.c)

    def pts(self, *p):
        return [self.at(*q) for q in p]

    def sub(self, a, b, turn):
        _, y, z = self.at(0, a, b)
        f = Fr(self.P, y, z, self.tilt + turn)
        return f

    def loft(self, rows, p=2.4, grow=0.0):
        """a rounded box along the nose: rows (a, half width, low, high). Returns (mask, w, lo, hi)"""
        r = np.array(sorted(rows), float)
        f = [PchipInterpolator(r[:, 0], r[:, k]) for k in (1, 2, 3)]
        a = np.clip(self.a, r[0, 0], r[-1, 0])
        w, lo, hi = f[0](a) + grow, f[1](a) - grow, f[2](a) + grow
        mid, hh = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-6)
        m = (self.P.x / np.maximum(w, 1e-6)) ** p + (np.abs(self.b - mid) / hh) ** p <= 1
        m &= (self.a >= r[0, 0] - grow) & (self.a <= r[-1, 0] + grow)
        return m, w, lo, hi

    def teeth(self, L, a0, a1, long, up=False, step=3.4, col="FFF8E8", piece="Head_teeth", turn=0.0, wide=1.5):
        """a row of pointed teeth on the edge of a jaw (L = its loft); up: from the lower jaw"""
        P = self.P
        m, w, lo, hi = L
        side = np.abs(P.x - (w - 0.9 * P.h)) <= 0.5 * wide * P.h
        f = np.abs((((self.a - a1) / step + turn) % 1) * 2 - 1)
        ln = long * f
        ok = side & (self.a >= a0) & (self.a <= a1) & (f > 0.25)
        k = ok & ((self.b <= hi + ln) & (self.b > hi - 1.2 * P.h) if up else (self.b >= lo - ln) & (self.b < lo + 1.2 * P.h))
        return P.put(k & (P.g.id == 0), piece, col, flat=True)

    def frill(self, a, b, R, lean, piece, cols, thick=1.3, n=9, bite=0.35, span=(-1.0, 1.0), ray=None, rim=None, over=False, turn=0.0, **kw):
        """a webbed fan round the neck, standing across it. R(angle) = its reach; angle 0 = straight up, +-1 = straight down"""
        P = self.P
        r = np.hypot(P.X, self.b - b)
        th = np.arctan2(P.X, self.b - b) / math.pi
        reach = np.interp(np.abs(th), np.linspace(0, 1, 41), [R(k) for k in np.linspace(0, 1, 41)])
        f = np.abs(((th * n + turn) % 1) * 2 - 1)  # 1 on a spine, 0 between
        top = reach * (1 - bite + bite * f ** 1.4)
        m = (r <= top) & (np.abs(self.a - (a - lean * r)) <= 0.5 * thick * P.h * (1 + abs(lean) * 0.5)) & (np.abs(th) >= max(span[0], 0)) & (np.abs(th) <= span[1])
        if not over:
            m &= P.g.id == 0
        k = np.clip(r / np.maximum(top, 1e-6), 0, 1)
        P.put(m, piece, cols, by=k, **kw)
        if rim:
            P.dab(m & (top - r < 1.6 * P.h), rim)
        if ray:
            P.dab(m & (f > 1 - 3.2 * n * P.h / np.maximum(2 * math.pi * r, 1)), ray)
        return m


def side_eyes(F, a, b, x):
    p = F.at(x, a, b)
    return [((p[0] * U, p[1] * U, p[2] * U), 0.15, (1, 0, 0)), ((-p[0] * U, p[1] * U, p[2] * U), 0.15, (-1, 0, 0))]


def eye(at, r=3.7, **kw):
    """eye settings with the radius in cells: 2.9 / 3.7 without iris, 3.85 with"""
    return {"at": at, "min": r, "max": r, "white": "FFFFFF", "bulge": 3, **kw}


def box(y0, y1, z0, z1, x):
    return ("side", (-x * U, y0 * U, z0 * U), (x * U, y1 * U, z1 * U))


def brow(F, a0, b0, a1, b1, x0, x1, r, col, piece="Head_brow"):
    """a heavy brow over each eye, from the front (a1, low) to the back (a0, high); painted after the eyes"""
    return F.P.worm(F.pts((x0, a0, b0), ((x0 + x1) / 2 + 0.6, (a0 + a1) / 2, (b0 + b1) / 2 + 0.4), (x1, a1, b1)), r, piece, col, both=True)


def jaws(F, up, low, open_, skin, chin, gum="8E1838", deep="2A0A1E", tongue="E8486A", hinge=(-2, -4), tooth="FFF8E8", long=(3.0, 2.4), a=(2, 20), step=3.6, p=2.5):
    """a skull and a lower jaw that is `open_` degrees down. skin / chin: ramps from low to high.
    Returns the two lofts and the frame of the jaw"""
    P = F.P
    J = F.sub(hinge[0], hinge[1], -open_)
    lj = J.loft([(q[0] - hinge[0], q[1], q[2] - hinge[1], q[3] - hinge[1]) for q in low], p)
    um = F.loft(up, p)
    P.put(lj[0], "Head_jaw", chin, by=(J.b - lj[2]) / np.maximum(lj[3] - lj[2], 1e-6))
    inner = lj[0] & (J.b > lj[3] - 1.5 * P.h) & (P.x < lj[1] - 1.3 * P.h)
    P.dab(inner, gum)
    # the wedge between the jaws at the back
    back = (F.b < um[2] + 1) & (J.b > lj[3] - 1) & (F.a > hinge[0] - 1) & (F.a < hinge[0] + (a[1] - hinge[0]) * 0.45) & (P.x < np.minimum(um[1], lj[1]) - 1.2 * P.h)
    P.put(back, "Head_throat", deep, over=False)
    m = P.put(um[0], "Head", skin, by=(F.b - um[2]) / np.maximum(um[3] - um[2], 1e-6))
    P.dab(um[0] & (F.b < um[2] + 1.4 * P.h) & (P.x < um[1] - 1.4 * P.h) & (F.a > hinge[0]), gum)
    if tongue:
        x1 = low[-1][0] - hinge[0]
        P.worm(J.pts((0, 2, 0.8 - 0.0), (0, x1 * 0.5, 2.0), (0, x1 * 0.86, 1.2)), [1.6, 2.0, 1.2], "Head_tongue", tongue, over=False, flat=(0.7, 1, 1.3))
    if long[0]:
        F.teeth(um, a[0], a[1], long[0], step=step, col=tooth)
    if long[1]:
        J.teeth(lj, a[0] - hinge[0], a[1] - hinge[0] - 1.5, long[1], up=True, step=step, turn=0.5, col=tooth)
    return um, lj, J, m


CLEAN = {"scales": 0, "grain": 0.35, "dither": 0.5, "rays": 0.4}


# ================================================================================================ serpents and dragons
def leviathan(g):
    # the old terror of the sea: armour plates, a webbed neck fan, a gaping mouth with a glowing throat
    P = Px(g)
    S = Serp(P, [(8, 13), (6, 3), (0, -7), (-11, -9), (-21, -1), (-31, 1), (-40, -6), (-47, -3)],
             [7.2, 8.6, 9.4, 8.6, 7.0, 5.0, 3.0, 1.6], [7.5, 9.0, 9.8, 8.6, 7.0, 5.2, 3.2, 1.8], 7)
    m = S.body(["9FE0D0", "2FB7B0", "10929C", "0C7886", "0A6070"])
    S.scales(m & (S.v > -0.4) & (S.v < 0.42), "0B6A78", "35C2BA", 4.0)
    S.belly(-0.38, "BDEFD8", "7CCDBE", 4.0, 0.7)
    # overlapping armour on the back
    f = (S.s / 7.0) % 1
    pl = S.mask(1.9) & (S.v > 0.36) & (f < 0.80)
    S.put(pl, "_plate", ["0A4654", "0D5B69", "137482"], by=f / 0.8)
    P.dab(pl & (f > 0.62), "2BA8AE")
    # glowing blades on the back
    S.crest(lambda t: 8.5 * math.sin(math.pi * min(1, t * 0.95 + 0.12)) ** 0.7, "_blade", ["0E6E7C", "18C8CC", "2FFFF0"], 1.6, step=7.0, bite=0.95, lean=0.45, t0=0.10, t1=0.9)
    # tail fluke
    T, N = S.dirs(0.985)
    o = S.at(0.97)
    for sg in (1, -1):
        P.fin(o, T, N * sg, [(-3, 0), (4, 6), (12, 15), (14, 13), (9, 5), (6, 0)], "Spine1_6_tail", ["0A6070", "14A0A8", "2FFFF0"], ray="0A5666", rays=4, thick=1.6, both=False, smooth=False)
    # arm fins
    P.fin((8, 1, -5), (0.75, -0.62, -0.25), (0.1, 0.6, -0.8), [(0, 3), (8, 4.5), (18, 0), (15, -3), (17, -7), (11, -7), (9, -9), (4, -6), (0, -3)], "Fin_pectoral_L", ["0C7886", "14A0A8", "2FE0DA"], ray="0A5666", rays=5, rim="7FF5E4", thick=1.6, smooth=False)
    F = Fr(P, 12, 17, 4)
    # neck fan
    F.frill(-5, -3, lambda t: 22 - 5 * t, 0.42, "Head_fan", ["0C7886", "14A0A8", "22CFCC"], n=11, bite=0.32, span=(0.08, 0.80), ray="BDEFD8", rim="4FF5E6", thick=1.5)
    up = [(-7, 7.5, -4, 7), (0, 8.6, -4, 9), (6, 8.0, -3.5, 8.5), (10, 6.4, -3.5, 5.6), (16, 5.6, -3.6, 4.4), (21, 5.0, -3.4, 4.6), (23.5, 3.4, -2.6, 2.6)]
    low = [(-6, 6.8, -10, -4), (2, 7.0, -10, -4), (10, 5.6, -8.4, -4), (18, 4.6, -7.6, -4), (21, 3.0, -6.6, -4.4)]
    um, lj, J, m = jaws(F, up, low, 24, ["1FA6A6", "10929C", "0C7886", "0A5666"], ["BDEFD8", "7CCDBE", "2FA8A6"], a=(3, 22), long=(4.4, 3.4), step=4.2)
    P.put((F.a > -2) & (F.a < 7) & (P.x < 4) & (np.abs(F.b + 5.5) < 1.6), "Head_glow", "2FFFF0", over=False, mat=1)
    # nose, cheek and brow plates
    P.dab(um[0] & (F.b > 2.5) & (F.a > 9) & (P.x < 2.2), "0A4654")
    for sx in (1,):
        P.worm(F.pts((2.6, 19, 4.6), (3.4, 21.5, 4.2)), 1.5, "Head_nose", "0D5B69", both=True)
        P.ball(F.at(0, 22, 0), 0.1, "Head", "0A5666", over=False)
    P.pair(F.at(3.0, 23.0, 3.2), 0.9, "Head_nostril", INK)
    # horns: two long ones, two small ones and spikes on the cheeks
    P.horn(F.pts((5.6, -2, 8), (8.5, -9, 13), (10.5, -18, 15), (11, -26, 21)), [3.0, 2.6, 1.8, 0.7], "Head_horn", ["C8E8DC", "EFFFF4"], band="8CC4BC", bands=9)
    P.horn(F.pts((8, -4, 1), (11.5, -9, 2), (13, -14, 5)), [2.0, 1.4, 0.6], "Head_horn", "DFF6EA")
    P.horn(F.pts((7, -5, -5), (10, -10, -7), (11, -14, -6)), [1.7, 1.2, 0.6], "Head_horn", "DFF6EA")
    P.horn(F.pts((0, 5, 8), (0, 1, 13), (0, -4, 15)), [1.8, 1.4, 0.6], "Head_horn", "2FFFF0", both=False)
    P.crumbs()


def leviathan_brow(g):
    P = Px(g)
    F = Fr(P, 12, 17, 4)
    lid(P, F, 0, 7.2, 10, 3.6, "0A4654")
    brow(F, -1.5, 7.6, 10.5, 3.6, 8.6, 7.2, [1.5, 1.7, 1.3], "0A4654")
    P.zig(F.pts((8.2, 1, -1.2), (7.6, 5, -2.8), (7, 8.5, -2.6)), 0.6, "Head_scar", "BDEFD8", both=True)


def koi_dragon(g):
    # a butterfly koi that leapt over the falls and grew antlers: white and red, silk fins, a pearl of light at its chin
    P = Px(g)
    S = Serp(P, [(10, 5), (2, 2), (-8, 5), (-18, 13), (-27, 11), (-33, 1), (-39, -4), (-44, 0)],
             [7.2, 8.4, 8.6, 7.4, 6.0, 4.4, 3.0, 1.8], [7.6, 9.2, 9.0, 7.4, 6.2, 4.8, 3.4, 2.0], 7)
    m = S.body(["FFF2DC", "FFF8EE", "FFFFFF", "FFFFFF", "FFFFFF"])
    S.scales(m & (S.v > -0.42), "E3DCE6", None, 3.6, 0.28)
    red = S.v > (0.02 + 0.55 * np.sin(S.s * 0.27 + 0.4) - 0.25 * np.sin(S.s * 0.11))
    red &= S.v > -0.30
    P.dab(m & red, "E8342C")
    S.scales(m & red, "B71F28", "FF6A48", 3.6, 0.28)
    S.belly(-0.45, "FFF4DA", "F2CFA0", 3.6, 0.5)
    S.crest(lambda t: 9.5 * math.sin(math.pi * min(1, t * 1.02 + 0.06)) ** 0.8, "_mane", ["D62A28", "FF5A34", "FFC23C"], 1.2, step=5.0, bite=0.42, lean=0.9, t0=0.05, t1=0.93, ray="FFD760")
    # silk tail and arm fins
    T, N = S.dirs(0.96)
    o = S.at(0.965)
    P.fin(o, T, N, [(-2, 0), (3, 5), (8, 16), (14, 24), (15, 15), (20, 12), (15, 5), (17, 0), (6, -2)], "Spine1_6_tail", ["E8342C", "FF6A48", "FFF2E0", "FFFFFF"], ray="E8342C", rays=6, rim="FFC23C", both=False, thick=1.3)
    P.fin(o, T, -N, [(-2, 0), (3, 3), (9, 9), (17, 13), (15, 6), (18, 2), (6, -2)], "Spine1_6_tail", ["E8342C", "FF6A48", "FFF2E0", "FFFFFF"], ray="E8342C", rays=5, rim="FFC23C", both=False, thick=1.3)
    P.fin((7.5, 3, -3), (0.72, -0.60, -0.35), (0.25, -0.45, -0.85), [(-1, -3), (6, -6), (14, -8), (23, -3), (18, 1), (22, 6), (14, 6), (13, 11), (6, 7), (-1, 3)], "Fin_pectoral_L", ["E8342C", "FF7A54", "FFF2E0", "FFFFFF"], ray="E8342C", rays=6, rim="FFC23C", thick=1.4)
    F = Fr(P, 14, 8, 0)
    # golden mane behind the cheeks
    F.frill(-3, 0, lambda t: 15.5 - 3 * t, 0.55, "Head_mane", ["C98A18", "F2AE28", "FFE070"], n=13, bite=0.42, span=(0.0, 0.78), ray="FFE88A", thick=1.8)
    up = [(-6, 7.2, -5, 7.4), (0, 8.4, -5, 8.6), (6, 8.0, -4.4, 8), (10, 6.6, -4, 5.4), (15, 6.0, -4, 4), (19, 5.6, -3.8, 4), (21.5, 4.0, -3, 2.4)]
    low = [(-5, 6.4, -9, -5), (4, 6.4, -9, -4.4), (12, 5.2, -7.8, -4), (17, 4.4, -7, -4), (19, 3.0, -6.2, -4.4)]
    um, lj, J, m = jaws(F, up, low, 9, ["FFF8EE", "FFFFFF", "FFFFFF"], ["FFF0D8", "FFFFFF"], a=(6, 20), long=(2.6, 0), step=5, tongue="F0607A")
    spot = um[0] & (F.b > 1.5) & ((P.x / 5.5) ** 2 + ((F.a + 0.5) / 7.5) ** 2 < 1)
    P.dab(spot, "E8342C")
    P.dab(um[0] & (F.a > 16.5) & (F.b > -1), "E8342C")
    P.pair(F.at(3.2, 20.2, 3.2), (1.9, 1.7, 1.6), "Head_nose", "F2AE28")
    P.pair(F.at(3.2, 21.8, 3.2), 0.8, "Head_nostril", INK)
    # antlers
    P.horn(F.pts((4.2, -1, 7), (6.5, -5, 13), (8, -11, 18), (9.5, -18, 23)), [2.0, 1.8, 1.5, 0.8], "Head_horn", ["D08A18", "FFC23C", "FFEB9A"])
    P.horn(F.pts((6.6, -5, 13), (9.5, -4, 17), (11, -3, 22)), [1.4, 1.2, 0.7], "Head_horn", ["F2AE28", "FFEB9A"])
    P.horn(F.pts((8, -11, 18), (7.0, -10, 22), (6.5, -9, 27)), [1.3, 1.1, 0.7], "Head_horn", ["F2AE28", "FFEB9A"])
    # whiskers that sweep back
    P.worm(F.pts((5.4, 19.5, 0.5), (9.5, 21, 3), (12, 15, 0), (13.5, 7, -5), (15.5, -1, -3)), [1.3, 1.1, 0.9, 0.7, 0.6], "Head_whisker", ["F2AE28", "FFE070"], both=True)
    # beard and pearl
    P.ball(J.at(0, 14, -9), 4.0, "Head_pearl", "FFE27A", mat=1)
    P.put(((P.X / 2.2) ** 2 + (J.a - 14) ** 2 / 14 + (J.b + 4.6) ** 2 / 9 < 1), "Head_beard", "F2AE28", over=False)
    P.crumbs()


def koi_brow(g):
    P = Px(g)
    F = Fr(P, 14, 8, 0)
    lid(P, F, 1, 7.4, 11, 4.4, "F2AE28")
    brow(F, 0, 7.6, 11, 4.4, 8.4, 6.6, [1.4, 1.6, 1.2], "F2AE28")


def galaxy_serpent(g):
    # a cobra whose hood is a window to a whole galaxy
    P = Px(g)
    S = Serp(P, [(10, 26), (3, 23), (0, 13), (3, 1), (-2, -10), (-14, -13), (-24, -7), (-33, -5), (-40, -10), (-46, -7)],
             [6.0, 6.6, 7.2, 8.0, 8.4, 7.6, 6.0, 4.4, 2.8, 1.2], [6.0, 6.2, 6.8, 7.8, 8.6, 7.8, 6.2, 4.6, 3.0, 1.2], 8)
    m = S.body(["3A2A78", "2E2070", "221858", "1A1248", "14103A"])
    S.belly(-0.40, "F0B848", "B87A20", 4.2, 0.8, "FFE08A")
    # clouds of stars along the sides
    n1 = np.sin(S.s * 0.33) + np.sin(S.a * 0.7 + S.s * 0.16)
    P.dab(m & (S.v > -0.36) & (n1 > 0.75), "4A2E9C")
    P.dab(m & (S.v > -0.36) & (n1 > 1.35), "7A48C8")
    k = np.random.RandomState(5).rand(*g.shape)
    P.dab(m & (S.v > -0.3) & (k > 0.975), "D8F0FF", flat=True)
    # gold diamonds down the back
    f = np.abs(((S.s / 9) % 1) * 2 - 1)
    P.dab(m & (S.v > 0.3) & (np.abs((1 - S.v) * 7 - f * 4.6) < 0.8), "FFC85A")
    S.crest(lambda t: 3.0 * (0.25 < t < 0.92), "_ridge", ["E0A030", "FFE08A"], 1.4, step=4.5, bite=1.0, lean=0.3)
    # the tail ends in a comet
    e = S.at(1.0)
    P.fin(S.at(0.985), (0, -1, 0.35), (0, 0.35, 1), [(-3, 0), (2, 3.4), (12, 7), (7, 2.4), (15, 0.5), (7, -2.2), (11, -6), (2, -3.4)], "Spine1_7_tail", ["78D2FF", "FFFFFF"], both=False, thick=2.4, smooth=False, mat=1)
    # the hood stands across the neck, wide open
    H = Fr(P, 3.5, 20, 0)
    w = lambda z: np.interp(z, [-20, -15, -6, 2, 8, 12, 15], [6, 11, 19, 21, 17, 10, 4])  # noqa: E731
    bend = 0.018 * P.x ** 2
    d = H.a + 1.5 - bend * 0.55 + 0.012 * (H.b + 3) ** 2
    hw = w(H.b)
    hood = (P.x <= hw) & (np.abs(d) <= 1.7 * P.h) & (H.b >= -20) & (H.b <= 15)
    hood = P.put(hood, "Spine1_0_hood", "1E1450", over=False)
    P.put(hood & (d < -0.4 * P.h), "Spine1_0_hood", "2A1C68")
    rim = hood & (hw - P.x < 1.6 * P.h)
    P.dab(rim, "FFC85A")
    P.dab(rim & ((H.b // (3 * P.h)) % 2 == 0), "D08E28")
    # a spiral galaxy on each half, seen from both sides
    r = np.hypot((P.x - 11.5) / 1.0, (H.b + 3) / 1.25)
    th = np.arctan2((H.b + 3) / 1.25, P.x - 11.5)
    arm = np.cos(2 * th - 2.6 * np.log(r + 0.6) * 1.55)
    gal = hood & ~rim & (r < 8.6)
    P.dab(gal, "4A2E9C")
    P.dab(gal & (arm > -0.1), "8A4AD0")
    P.dab(gal & (arm > 0.38), "78D2FF")
    P.dab(gal & (arm > 0.62) & (r > 2) & (r < 6.4), "78D2FF", mat=1)
    P.dab(gal & (r < 2.1), "FFF2C0", mat=1)
    F = Fr(P, 9, 29, -4)
    up = [(-7, 6.4, -4, 5), (-1, 8.2, -4, 7), (5, 8.0, -3.4, 7), (10, 6.6, -3, 4.8), (16, 5.6, -3, 3), (20, 4.4, -2.6, 2.4), (22, 2.8, -1.6, 1.4)]
    low = [(-6, 6.0, -8, -4), (3, 6.4, -8, -3.6), (11, 5.0, -6.8, -3.6), (17, 4.0, -6, -3.6), (19, 2.6, -5.4, -4)]
    um, lj, J, m = jaws(F, up, low, 20, ["3A2A78", "2A1C68", "1E1450", "14103A"], ["F0B848", "FFD678", "C88E30"], a=(8, 20), long=(0, 0), tongue=None)
    P.horn(F.pts((3.4, 17, -2), (3.6, 17.4, -6.5), (3.4, 16.2, -9)), [1.4, 1.2, 0.6], "Head_teeth", "FFFFFF")
    P.zig(J.pts((0, 8, 1.4), (0, 20, 2.2), (0, 24, 3.6)), [1.0, 0.7, 0.7], "Head_tongue", "FF5AC8", over=False)
    P.zig(J.pts((0, 22, 2.6), (2.6, 26, 2.0)), 0.7, "Head_tongue", "FF5AC8", both=True, over=False)
    # gold mask lines and a crown of three stars
    P.dab(um[0] & (P.x < 1.4) & (F.b > 0) & (F.a > 1), "FFC85A")
    P.dab(um[0] & (np.abs(F.b - um[2] - 0.8) < 1.0) & (F.a > 2), "FFC85A")
    P.pair(F.at(2.6, 20.2, 2.2), 1.0, "Head_nostril", INK)
    P.horn(F.pts((5.4, -2, 6), (8.2, -6, 10), (8.6, -9, 15), (6.6, -9, 20)), [2.2, 1.9, 1.3, 0.6], "Head_horn", ["D08E28", "FFC85A", "FFF0B0"])
    P.horn(F.pts((0, 2, 7), (0, -2, 11), (0, -3, 16)), [2.0, 1.5, 0.6], "Head_horn", ["D08E28", "FFC85A", "FFF0B0"], both=False)
    P.ball(F.at(0, 6.6, 7), 2.3, "Head_jewel", "78D2FF", mat=1)
    P.crumbs()


def galaxy_brow(g):
    P = Px(g)
    F = Fr(P, 9, 29, -4)
    lid(P, F, -1, 6.4, 9, 3.6, "FFC85A")
    brow(F, -2, 6.6, 9.6, 3.6, 8.6, 7.0, [1.3, 1.5, 1.1], "FFC85A")


def hydra_head(P, F, k, main):
    """one head of the hydra; k picks its small differences"""
    up = [(-6, 6.6, -4, 6), (0, 8.0, -4, 8), (6, 7.6, -3.6, 7.6), (10, 6.0, -3.4, 5.0), (15, 5.4, -3.4, 4.0), (19, 5.0, -3.2, 4.0), (21.5, 3.2, -2.4, 2.4)]
    low = [(-5, 6.2, -9, -4), (3, 6.4, -9, -4), (10, 5.2, -7.8, -4), (16, 4.4, -7.2, -4), (19.5, 3.0, -6.4, -4.4)]
    um, lj, J, m = jaws(F, up, low, 26 if main else 16, ["4FA84C", "2E8A48", "236E3C", "1A5630"], ["D8F5A8", "A8E070", "4FA84C"], a=(3, 20), long=(4.0, 3.0), step=4.0)
    f = (F.a / 3.6) % 1
    P.dab(um[0] & (F.b > 4.2) & (P.x < 4.6) & (f < 0.34), "123E22")
    P.dab(um[0] & (P.x < 1.3) & (F.b > 2) & (F.a > 7), "9CFF60")
    P.pair(F.at(3.0, 20.0, 3.6), (1.5, 1.8, 1.5), "Head_nose", "236E3C")
    P.pair(F.at(3.2, 21.7, 3.2), 0.9, "Head_nostril", INK)
    P.dab(lj[0] & (J.b < lj[2] + 1.6) & ((J.a / 3.4) % 1 < 0.3), "7CC24E")
    F.frill(-4, 0, lambda t: (19 if main else 16.5) - 5 * t, 0.6, "Head_fan", ["1A5630", "3FA048", "9CFF60"], n=9, bite=0.45, span=(0.0, 0.72), ray="C8FF90", thick=1.6)
    P.horn(F.pts((4.6, -2, 7), (7, -8, 11), (7.6, -15, 12), (6.6, -20, 17)), [2.4, 2.0, 1.4, 0.6], "Head_horn", ["5A4A2C", "B8A070", "F4E8C0"], band="4A3A22", bands=6)
    P.horn(F.pts((7, 0, -5), (9.5, -4, -7), (10, -8, -6)), [1.5, 1.1, 0.6], "Head_horn", "F4E8C0")
    return um


def hydra(g):
    # three heads, one temper: a fat swamp serpent with a lime sail
    P = Px(g)
    S = Serp(P, [(6, 0), (0, -9), (-10, -13), (-20, -7), (-29, -3), (-38, -8), (-45, -8), (-51, -2)],
             [11.5, 12.6, 11.4, 9.0, 6.8, 4.8, 3.0, 1.4], [10.0, 11.0, 10.4, 8.6, 6.6, 4.8, 3.0, 1.4], 6)
    # necks first, the body comes over their roots
    neck = ["D8F5A8", "6FBE58", "2E8A48", "236E3C", "1A5630"]
    m, t = P.worm([(0, 4, -2), (0, 3, 8), (0, -1, 18), (0, 3, 27)], [9.0, 7.4, 6.4, 6.2], "Head_neck", "2E8A48")
    front = lambda mm, y: np.clip(0.5 - (P.Y - y) / 13, 0, 1)  # noqa: E731
    yc = np.interp(P.Z, [-2, 8, 18, 27], [4, 3, -1, 3])
    P.dab(m, neck, by=front(m, yc))
    P.dab(m & (P.Y > yc + 3.2) & ((P.Z / 3.6) % 1 < 0.3), "8CCB62")
    back = m & (P.Y < yc + 2) & ((((P.Z / 4) % 1) < 0.28) ^ (((P.X + P.Y) / 4) % 1 < 0.22))
    P.dab(back, "1A5630")
    m, t = P.worm([(5, 4, -4), (12, 8, 0), (17, 7, 7), (17, 9, 13)], [8.0, 6.4, 5.6, 5.4], "Head_neck", "2E8A48", both=True)
    yc = np.interp(P.Z, [-4, 0, 7, 13], [4, 8, 7, 9])
    P.dab(m, neck, by=front(m, yc))
    P.dab(m & (P.Y > yc + 2.8) & ((P.Z / 3.6) % 1 < 0.3), "8CCB62")
    P.dab(m & (P.Y < yc + 1.5) & ((P.Z / 4) % 1 < 0.28), "1A5630")
    m = S.body(["D8F5A8", "8CCB62", "2E8A48", "236E3C", "1A5630"])
    S.scales(m & (S.v > -0.35), "164A2A", "4FA84C", 4.6)
    S.belly(-0.42, "E4F8B4", "9CCB68", 4.2, 0.7)
    S.crest(lambda t: 13 * math.sin(math.pi * min(1, t * 0.95 + 0.10)) ** 0.8, "_sail", ["1A5630", "3FA048", "9CFF60"], 1.3, step=6.0, bite=0.40, lean=0.5, t0=0.10, t1=0.95, ray="C8FF90")
    T, N = S.dirs(0.98)
    P.fin(S.at(0.96), T, N, [(-3, 0), (2, 6), (10, 13), (9, 6), (16, 3), (9, 0), (12, -9), (3, -5)], "Spine1_5_tail", ["236E3C", "3FA048", "9CFF60"], ray="C8FF90", rays=6, both=False, thick=1.5, smooth=False)
    P.fin((10, -2, -10), (0.70, -0.62, -0.35), (0.2, -0.5, -0.85), [(-1, -4), (8, -7), (17, -5), (13, -1), (18, 3), (11, 4), (11, 10), (4, 6), (-1, 4)], "Fin_pectoral_L", ["236E3C", "3FA048", "9CFF60"], ray="C8FF90", rays=6, thick=1.7, smooth=False)
    hydra_head(P, Fr(P, 5, 31, 2), 0, True)
    Q = Sub(P, 17.5, 12, 16, 0.84, 14)
    hydra_head(Q, Fr(Q, 0, 0, -6), 1, False)
    P.crumbs()


def hydra_brow(g):
    P = Px(g)
    lid(P, Fr(P, 5, 31, 2), 0, 7.0, 10, 3.4, "123E22")
    brow(Fr(P, 5, 31, 2), -1, 7.4, 10, 3.6, 8.2, 6.6, [1.5, 1.8, 1.2], "123E22")
    P.zig(Fr(P, 5, 31, 2).pts((7.8, 1, -1.6), (7.0, 7, -2.4)), 0.6, "Head_scar", "D8F5A8", both=True)
    Q = Sub(P, 17.5, 12, 16, 0.84, 14)
    brow(Fr(Q, 0, 0, -6), -1, 7.4, 10, 3.6, 8.2, 6.6, [1.6, 1.9, 1.3], "123E22")


def spiral(cy, cz, r0, r1, a0, turns, n=26):
    """points of a curl, from the outside in; a0 in degrees"""
    out = []
    for i in range(n):
        k = i / (n - 1)
        a = math.radians(a0) + k * turns * 2 * math.pi
        r = r0 + (r1 - r0) * k
        out.append((cy + r * math.cos(a), cz + r * math.sin(a)))
    return out


def jade_leviathan(g):
    # a temple treasure come alive: carved jade with gold bands, cloud curls and a collar of coins
    P = Px(g)
    S = Serp(P, [(10, 6), (3, 0), (-6, -8), (-15, -3), (-22, 8), (-31, 8), (-38, -2), (-46, -6), (-52, 1)],
             [7.6, 8.8, 9.0, 8.0, 7.2, 6.2, 5.0, 3.8, 2.6], [8.0, 9.4, 9.2, 8.0, 7.2, 6.2, 5.2, 4.0, 2.8], 7)
    m = S.body(["C8F5D4", "7FDDAA", "36B07E", "1E9468", "15795A"])
    S.scales(m & (S.v > -0.40) & (S.v < 0.62), "14735A", "62CFA0", 5.0, 0.26)
    S.belly(-0.42, "DDFBE4", "93D9B0", 4.4, 0.7)
    # gold bands
    f = S.s % 17.0
    b = S.mask(1.3) & (f < 3.4) & (S.s > 14) & (S.t < 0.93)
    S.put(b, "_band", "F2B838")
    P.dab(b & ((f < 0.95) | (f > 2.5)), "C07A18")
    P.dab(b & (f > 0.95) & (f < 2.5) & (np.abs(S.a % 6 - 3) < 1.0), "2FBF8A")
    # cloud curls along the back
    S.crest(lambda t: 6.5 * math.sin(math.pi * min(1, t * 0.95 + 0.08)) ** 0.6, "_mane", ["D08E20", "F2B838", "FFE28A"], 2.0, step=6.4, bite=0.62, lean=0.75, t0=0.05, t1=0.95)
    # the tail: a big cloud
    o = S.at(0.99)
    for (y, z, r) in ((-55, 5, 5.0), (-61, 9, 5.4), (-59, 1, 4.4), (-56, 12, 4.4), (-65, 3, 3.6)):
        P.ball((0, y, z), (1.7, r, r), "Spine1_6_tail", "36B07E")
    k = P.on("Spine1_6_tail")
    d = np.minimum.reduce([np.abs(np.hypot(P.Y - y, P.Z - z) - r * 0.62) for y, z, r in ((-55, 5, 5.0), (-61, 9, 5.4), (-59, 1, 4.4), (-56, 12, 4.4), (-65, 3, 3.6))])
    P.dab(k & (d < 0.75 * P.h), "C8F5D4")
    from scipy import ndimage as nd
    P.dab(k & ~nd.binary_erosion(k | (P.x > 0.6 * P.h), iterations=1), "F2B838")
    # fins like carved clouds
    P.fin((7.5, 1, -7), (0.72, -0.6, -0.35), (0.2, -0.5, -0.85), [(-1, -4), (6, -8), (14, -7), (19, -2), (17, 3), (12, 4), (13, 9), (7, 11), (1, 6)], "Fin_pectoral_L", ["1E9468", "4CC493", "C8F5D4"], ray="15795A", rays=5, rim="F2B838", thick=2.0)
    F = Fr(P, 14, 11, 0)
    # collar of coins
    for i in range(9):
        a = math.radians(-128 + 32 * i)
        if abs(a) > 2.4:
            continue
    F.frill(-5, -1, lambda t: 17 - 4 * t, 0.5, "Head_mane", ["15795A", "36B07E", "8CE8B8"], n=8, bite=0.22, span=(0.0, 0.70), ray="F2B838", rim="F2B838", thick=1.8, turn=0.5)
    up = [(-6, 7.4, -5, 7.4), (0, 8.8, -5, 9), (6, 8.6, -4.4, 8.6), (10, 7.2, -4, 5.4), (15, 6.6, -4, 4.2), (19, 6.2, -3.8, 4.6), (21.5, 4.4, -3, 3)]
    low = [(-5, 6.8, -10, -5), (4, 7.0, -10, -4.4), (12, 5.8, -8.6, -4), (17, 5.0, -7.8, -4), (19.5, 3.4, -6.8, -4.4)]
    um, lj, J, m = jaws(F, up, low, 15, ["36B07E", "1E9468", "15795A", "106048"], ["DDFBE4", "93D9B0", "4CC493"], a=(4, 20), long=(3.4, 2.6), step=4.4)
    # gold mask: nose line, lips and cheek curls
    P.dab(um[0] & (np.abs(F.b - um[2] - 1.0) < 0.95) & (F.a > 4), "F2B838")
    P.dab(um[0] & (P.x < 1.4) & (F.b > 2) & (F.a > 2), "F2B838")
    P.pair(F.at(3.6, 20.4, 3.6), (2.2, 1.9, 1.8), "Head_nose", "F2B838")
    P.pair(F.at(3.6, 22.0, 3.6), 0.9, "Head_nostril", INK)
    P.ball(F.at(0, 5, 9), (2.2, 2.6, 1.8), "Head_jewel", "F04A3C")
    # broad stag antlers
    P.horn(F.pts((4.6, -1, 7), (8, -4, 12), (11.5, -9, 15), (13, -16, 21)), [2.2, 2.0, 1.7, 0.9], "Head_horn", ["C07A18", "F2B838", "FFE9A0"])
    P.horn(F.pts((8, -4, 12), (10.5, -1, 17), (10, 1, 22)), [1.6, 1.4, 0.8], "Head_horn", ["F2B838", "FFE9A0"])
    P.horn(F.pts((11.5, -9, 15), (15, -8, 19), (16, -7, 23)), [1.5, 1.2, 0.8], "Head_horn", ["F2B838", "FFE9A0"])
    # curled whiskers and a long beard
    P.worm(F.pts((6, 19.5, 0), (10, 22, 2), (13, 20, 6), (14.5, 15, 6), (13.4, 13, 3)), [1.5, 1.3, 1.1, 1.0, 0.8], "Head_whisker", ["F2B838", "FFE28A"], both=True)
    P.worm(J.pts((0, 14, -4), (0, 13, -10), (0, 9, -15), (0, 9, -20)), [3.0, 2.8, 2.0, 0.8], "Head_beard", ["F2B838", "D08E20", "F2B838", "FFE28A"], over=False, flat=(0.8, 1, 1))
    P.worm(J.pts((3.0, 12, -4), (3.2, 10, -9), (3.4, 6, -12)), [1.8, 1.6, 0.8], "Head_beard", ["D08E20", "F2B838"], both=True, over=False)
    # the coin on its chest
    c = S.at(0.10, -9.0)
    q = (P.Y - c[1]) * 0.80 + (P.Z - c[2]) * 0.60
    r = np.hypot(P.X, -(P.Y - c[1]) * 0.60 + (P.Z - c[2]) * 0.80)
    coin = P.put((np.abs(q) < 1.6) & (r < 6.2), "Spine1_0_coin", "F2B838")
    P.dab(coin & (r > 4.9), "C07A18")
    P.dab(coin & (np.maximum(P.x, np.abs(-(P.Y - c[1]) * 0.60 + (P.Z - c[2]) * 0.80)) < 1.7), "106048")
    P.crumbs()


def jade_brow(g):
    P = Px(g)
    F = Fr(P, 14, 11, 0)
    P.worm(F.pts((8.6, -2, 7), (9.6, 5, 7.6), (7.6, 11, 5), (8.4, 13, 7)), [1.2, 1.8, 1.4, 0.8], "Head_brow", ["FFE28A", "F2B838"], both=True)


def celestial_dragon(g):
    # the night sky's own dragon: a golden halo of stars, crescent horns, constellations drawn on its sides
    P = Px(g)
    S = Serp(P, [(10, 4), (2, -2), (-8, -8), (-18, -5), (-27, 3), (-36, 6), (-44, 0), (-50, -6), (-56, -4)],
             [7.0, 8.0, 8.2, 7.4, 6.4, 5.2, 4.0, 2.8, 1.6], [7.4, 8.8, 8.8, 7.6, 6.4, 5.2, 4.0, 3.0, 1.8], 7)
    m = S.body(["8A9CF0", "4A58C0", "26309A", "1A2078", "14185A"])
    S.belly(-0.44, "B8C8FF", "7888E0", 4.2, 0.6)
    # constellations: gold stars joined by thin lines
    zz = np.interp((S.s / 11) % 4, [0, 1, 2, 3, 4], [-3.0, 3.0, -1.0, 5.0, -3.0])
    sk = m & (S.v > -0.36)
    P.dab(sk & (np.abs(S.a - zz) < 0.75 * P.h), "5A70D8")
    near = np.abs((S.s / 11) % 1 - np.round((S.s / 11) % 1)) * 11
    P.dab(sk & (np.abs(S.a - zz) + near < 2.1 * P.h), "FFE070")
    P.dab(sk & (np.abs(S.a - zz) + near < 0.8 * P.h), "FFFFFF", flat=True)
    # cyan veil on the back
    S.crest(lambda t: 11 * math.sin(math.pi * min(1, t * 0.98 + 0.05)) ** 0.75, "_veil", ["2A4CB8", "3FA8E0", "A8F4FF"], 1.2, step=5.6, bite=0.35, lean=0.7, t0=0.03, t1=0.95, rim="D8FCFF")
    # a crescent moon on the tail
    o = S.at(0.98)
    cy, cz = -61, 1
    r1, r2 = np.hypot(P.Y - cy, P.Z - cz), np.hypot(P.Y - cy + 4.6, P.Z - cz - 1.6)
    moon = P.put((r1 < 10) & (r2 > 7.6) & (P.x < 1.7 * P.h), "Spine1_6_moon", "FFE070")
    P.dab(moon & (r1 > 8.6), "FFF8D0")
    P.dab(moon & (r2 < 8.8), "D89A28")
    P.fin((7, 2, -4), (0.72, -0.62, -0.30), (0.2, -0.5, -0.85), [(-1, -3), (7, -6), (18, -7), (14, -2), (20, 2), (12, 4), (12, 10), (4, 6), (-1, 3)], "Fin_pectoral_L", ["2A4CB8", "3FA8E0", "A8F4FF"], rim="FFE070", thick=1.7, smooth=False)
    F = Fr(P, 14, 9, 0)
    # the halo behind its head
    hc = F.at(0, -8, 4)
    R = np.hypot(P.X, P.Z - hc[2])
    th = np.arctan2(P.X, P.Z - hc[2]) / math.pi
    d = np.abs(P.Y - hc[1])
    f = np.abs(((th * 5) % 1) * 2 - 1)
    big_ = np.where(np.round(th * 5) % 2 == 0, 9.0, 5.5)
    rays = (R > 18) & (R < 20 + big_ * np.clip((f - 0.40) / 0.60, 0, 1)) & (d < 0.9 * P.h) & (np.abs(th) < 0.93)
    P.put(rays, "Head_halo", ["FFD050", "FFF4B8"], by=np.clip((R - 18) / 10, 0, 1))
    halo = (np.abs(R - 18) < 2.3) & (d < 1.4 * P.h)
    P.put(halo, "Head_halo", "FFD050")
    P.dab(halo & (R < 17.2), "D89A28")
    P.dab(halo & (np.abs(((th * 5 + 0.5) % 1) - 0.5) < 0.09), "80F0FF")
    P.put((np.abs(R - 14.0) < 0.9) & (d < 0.8 * P.h), "Head_halo", "5A78E0", over=False)
    up = [(-6, 6.8, -4.6, 7), (0, 8.2, -4.6, 8.4), (6, 7.8, -4, 7.8), (10, 6.2, -3.6, 5), (16, 5.4, -3.6, 3.6), (20, 4.8, -3.2, 3.6), (22.5, 3.2, -2.4, 2)]
    low = [(-5, 6.2, -9, -4.6), (4, 6.4, -9, -4), (12, 5.0, -7.6, -3.6), (18, 4.0, -6.8, -3.6), (20, 2.6, -6, -4)]
    um, lj, J, m = jaws(F, up, low, 11, ["4A58C0", "26309A", "1A2078", "14185A"], ["B8C8FF", "7888E0"], a=(6, 21), long=(2.8, 2.0), step=4.4, tongue="FF7ACB")
    P.dab(um[0] & (np.abs(F.b - um[2] - 0.8) < 0.8) & (F.a > 5), "FFE070")
    st = np.abs(P.X) + np.abs(F.a - 5)
    P.dab(um[0] & (F.b > 4) & ((np.minimum(P.x, np.abs(F.a - 5)) < 0.7) & (st < 5) | (st < 2.4)), "FFE070")
    P.pair(F.at(3.2, 21.4, 3.0), 1.0, "Head_nostril", INK)
    # crescent horns
    m1, t1 = P.horn(F.pts((4.6, -2, 7), (9, -3, 11), (11.5, -4, 17), (9.5, -4, 23), (5.5, -4, 26)), [2.0, 2.5, 2.4, 1.7, 0.6], "Head_horn", ["3FA8E0", "80F0FF", "F0FFFF"])
    P.worm(F.pts((5.2, 20, 0), (9, 22, 2.5), (12, 17, 1), (14, 10, -3), (17, 6, -2)), [1.2, 1.0, 0.8, 0.7, 0.6], "Head_whisker", ["FFD050", "FFF4B8"], both=True)
    P.worm(J.pts((0, 15, -4), (0, 13, -9), (0, 9, -12)), [2.2, 1.8, 0.7], "Head_beard", ["3FA8E0", "A8F4FF"], over=False)
    P.crumbs()


def celestial_brow(g):
    P = Px(g)
    lid(P, Fr(P, 14, 9, 0), 0, 7.2, 10, 3.8, "FFD050")
    brow(Fr(P, 14, 9, 0), -1.5, 7.4, 10.5, 4.0, 8.4, 6.4, [1.2, 1.5, 1.0], "FFD050")


def solar_leviathan(g):
    # a sun with a body: a corona of flames for a mane, black crust over glowing magma
    P = Px(g)
    S = Serp(P, [(9, 6), (3, -4), (-5, -12), (-16, -10), (-26, -2), (-35, -1), (-43, -7), (-50, -4)],
             [8.4, 9.8, 10.2, 9.0, 7.4, 5.6, 3.8, 2.0], [8.6, 10.0, 10.4, 9.0, 7.4, 5.8, 4.0, 2.2], 7)
    m = S.body(["FFE070", "FFB030", "FF8A18", "F0641A", "D8441A"])
    S.belly(-0.42, "FFF0A0", "FFBE3C", 4.4, 0.5)
    # crust plates with bright cracks between
    sz = 8.5
    row = np.floor(S.a / sz)
    q = (S.s / (sz * 1.15) + 0.5 * (row % 2)) % 1
    e = np.minimum(np.minimum(q, 1 - q) * sz * 1.15, np.minimum((S.a / sz) % 1, 1 - (S.a / sz) % 1) * sz)
    pl = S.mask(1.2) & (S.v > -0.32) & (e > 0.75 * P.h)
    S.put(pl, "_crust", ["B8341A", "8A2418", "641A18"], by=np.clip((S.v + 0.3) / 1.2, 0, 1))
    P.dab(pl & (e > 2.6 * P.h) & (q > 0.5), "A02C1A")
    P.dab(S.mask() & (S.v > -0.32) & (e <= 0.75 * P.h), "FFC83C", flat=True)
    # flames on the back and the tail
    S.crest(lambda t: 10 * math.sin(math.pi * min(1, t * 0.95 + 0.10)) ** 0.8, "_blaze", ["FFE070", "FF9A20", "F0441A"], 2.0, step=6.6, bite=0.80, lean=0.8, t0=0.06, t1=0.95)
    T, N = S.dirs(0.985)
    P.fin(S.at(0.96), T, N, [(-3, 0), (1, 6), (8, 17), (8, 9), (17, 13), (12, 5), (22, 1), (12, -3), (16, -11), (7, -7), (3, -12), (0, -5)], "Spine1_6_blaze", ["FFF6B0", "FFD040", "FF8A18", "E8401A"], both=False, thick=2.2, smooth=False)
    P.fin((8, 0, -8), (0.72, -0.6, -0.35), (0.2, -0.5, -0.85), [(-1, -4), (8, -9), (20, -10), (13, -4), (23, 0), (13, 3), (17, 10), (8, 8), (4, 13), (0, 5)], "Fin_pectoral_L", ["FFF0A0", "FFC030", "FF8A18", "E8401A"], thick=1.9, smooth=False)
    F = Fr(P, 13, 13, 0)
    # the corona: three rings of rays
    F.frill(-8, 0, lambda t: 28 - 5 * t, 0.32, "Head_corona", ["B8341A", "E8401A", "FF7A1A"], n=8, bite=0.55, span=(0, 0.92), thick=2.0, turn=0.5)
    F.frill(-6, 0, lambda t: 23 - 4 * t, 0.30, "Head_corona", ["FF7A1A", "FF9A20", "FFC030"], n=8, bite=0.50, span=(0, 0.92), thick=2.0)
    F.frill(-4, 0, lambda t: 16.5 - 2.5 * t, 0.26, "Head_light", ["FFF6B0", "FFE860"], n=8, bite=0.30, span=(0, 0.90), thick=1.8, turn=0.5, mat=1)
    up = [(-6, 7.8, -5, 7.6), (0, 9.2, -5, 9), (6, 9.0, -4.4, 8.4), (10, 7.8, -4, 6), (14, 7.0, -4, 5), (18, 6.4, -3.8, 5), (20.5, 4.6, -3, 3.4)]
    low = [(-5, 7.2, -10.4, -5), (4, 7.4, -10.4, -4.4), (11, 6.2, -9, -4), (16, 5.4, -8.2, -4), (18.5, 3.6, -7, -4.6)]
    um, lj, J, m = jaws(F, up, low, 18, ["FF9A20", "FF8A18", "F0641A", "D8441A"], ["FFF0A0", "FFC850", "FF9A20"], a=(3, 19), long=(4.0, 3.2), step=4.4, gum="A01818", deep="5A0A10", tongue="FFD84A")
    # crust on the brow and nose
    P.dab(um[0] & (F.b > 5.4) & (P.x < 5.5) & (F.a < 8) & ((np.abs(P.x - 2.6) > 0.7) | (F.a < 1)), "8A2418")
    P.dab(um[0] & (P.x < 3.4) & (F.b > 2.6) & (F.a > 11) & ((F.a / 3.2) % 1 > 0.3), "8A2418")
    P.pair(F.at(3.6, 20.2, 3.2), 1.0, "Head_nostril", "3A0A10")
    P.horn(F.pts((6.4, 1, 7), (11, -1, 11), (13, 3, 15), (11.5, 8, 18)), [2.6, 2.3, 1.7, 0.7], "Head_horn", ["641A18", "8A2418", "FFC030", "FFF6B0"])
    P.horn(F.pts((8.6, 1, -6), (12, 0, -9), (12.5, 4, -12)), [1.9, 1.5, 0.7], "Head_horn", ["8A2418", "FFC030"])
    P.crumbs()


def solar_brow(g):
    P = Px(g)
    lid(P, Fr(P, 13, 13, 0), 0, 7.8, 10, 4.2, "641A18")
    brow(Fr(P, 13, 13, 0), -1, 8.2, 10.5, 4.4, 9.2, 7.6, [1.6, 2.0, 1.4], "641A18")


def dream_eater(g):
    # it vacuums up dreams: a trunk, a round belly where the swallowed dreams glow, a mane and tail of night clouds
    P = Px(g)
    S = Serp(P, [(9, 6), (2, 1), (-8, -4), (-20, -5), (-31, 1), (-39, 6), (-46, 5), (-52, 9)],
             [8.0, 10.6, 14.4, 14.0, 9.4, 6.0, 4.0, 2.4], [8.0, 10.6, 14.4, 14.0, 9.4, 6.0, 4.0, 2.4], 6, p=2.05)
    m = S.body(["C8A0F0", "9A62D8", "6A34AC", "4A2088", "34146A"])
    S.scales(m & (S.v > 0.12) & (S.t < 0.95), "2C1058", "6A3CB0", 5.0)
    # the glowing belly: a spiral of dreams seen through the skin on each side
    c = S.at(0.40, -1.5)
    r = np.hypot(P.Y - c[1], (P.Z - c[2]) * 1.05)
    an = np.arctan2(P.Z - c[2], P.Y - c[1])
    win = m & (r < 11.0) & (P.x > 6)
    P.dab(win, "7A2CB8")
    arm = np.cos(2 * an + r * 0.78)
    P.dab(win & (arm > 0.0), "E858D0")
    P.dab(win & (arm > 0.45) & (r < 9.4), "FF8AEC", mat=1)
    P.dab(win & (r < 1.9), "FFE070", mat=1)
    P.dab(m & (np.abs(r - 11.4) < 0.9) & (P.x > 5), "FFC94A")
    # stars it has not digested yet
    for dy, dz in ((-14.5, 5.5), (13, 8), (-13, -7), (10, -10.5)):
        P.dab(m & (P.x > 4) & (np.abs(P.Y - c[1] - dy) + np.abs(P.Z - c[2] - dz) < 2.3), "FFE070")
    # clouds: a mane, a ridge, the end of the tail
    def puff(cy, cz, rr, x, piece, seed):
        k = np.random.RandomState(seed)
        for i in range(len(x)):
            P.pair((x[i], cy[i], cz[i]), rr[i], piece, "D8BCF8" if i % 2 else "BC98EC", over=True)
    puff([4, 3, 2, 4, 6, 0], [20, 16, 9, 1, -5, 14], [5.4, 5.6, 5.6, 5.0, 4.2, 5.0], [0, 6.5, 10.4, 11, 8.6, 3], "Head_cloud", 1)
    for i, tt in enumerate((0.20, 0.33, 0.46, 0.60, 0.72, 0.84)):
        w, h = S.width(tt)
        o = S.at(tt, h + 0.6)
        kk = int((S.cut < tt).sum())
        P.ball(o, (3.6 - 0.25 * i, 4.4 - 0.35 * i, 3.8 - 0.3 * i), f"Spine1_{kk}_cloud", "D8BCF8" if i % 2 else "BC98EC", over=False)
    e = S.at(1.0)
    for dy, dz, rr, cc in ((-2, 2, 5.0, "BC98EC"), (-8, 6, 5.6, "D8BCF8"), (-6, -1, 4.2, "A884E0"), (-13, 3, 4.2, "BC98EC"), (-11, 11, 3.8, "F0E0FF")):
        P.ball(e + np.array([0, dy, dz]), (rr * 0.75, rr, rr), "Spine1_5_cloud", cc)
    P.fin((10, 5, -7), (0.80, -0.30, -0.50), (0.2, -0.6, -0.7), [(-1, -3), (6, -6), (13, -5), (16, 0), (12, 4), (6, 6), (0, 4)], "Fin_pectoral_L", ["6A34AC", "9A62D8", "E0B8FF"], ray="4A2088", rays=5, rim="FF8AEC", thick=2.0)
    F = Fr(P, 13, 12, 0)
    up = [(-6, 8.4, -4, 8), (0, 10, -4, 9.6), (6, 9.6, -3.8, 9), (11, 8.2, -3.6, 7), (15, 6.4, -3, 5.4), (17.5, 4, -1.6, 4)]
    low = [(-6, 8.0, -10.5, -4), (3, 9.4, -11, -4.4), (11, 8.0, -9.6, -4.2), (16, 5.6, -8.4, -4), (18.5, 3, -7, -4.6)]
    um, lj, J, _ = jaws(F, up, low, 20, ["7A48BC", "5A2C9C", "4A2088", "34146A"], ["E0B8FF", "B080E0", "7A48BC"], a=(3, 17), long=(4.2, 3.8), step=4.4, gum="FF5AD8", deep="FF5AD8", tongue=None, tooth="FFF6D8")
    P.dab(P.on("Head_throat"), "FF8AEC", mat=1)
    # a sleeping eye drawn on its brow, stars on the cheeks
    P.dab(um[0] & (F.b > 5) & (np.abs(np.hypot(P.X, F.a - 8) - 3.4) < 0.7 * P.h) & (F.a < 8), "FFC94A")
    P.dab(um[0] & (np.abs(F.a + 1) + np.abs(F.b - 1.5) < 2.0) & (P.x > 6), "FFE070")
    # trunk: reaches out and up, with rings and a glowing mouth
    m, t = P.worm(F.pts((0, 13, 2), (0, 20, 2.5), (0, 25, -3), (0, 30, -7), (0, 35, -3), (0, 35, 5)), [5.4, 5.0, 4.4, 4.0, 4.0, 5.6], "Head_trunk", ["5A2C9C", "4A2088", "5A2C9C"])
    P.dab(m & ((t * 11) % 1 < 0.28), "34146A")
    P.dab(m & (P.x > 2.6) & ((t * 11) % 1 > 0.5) & (t < 0.8), "8A58CC")
    P.put((np.abs(F.b - 5.6) < 1.6) & (np.hypot(P.X, F.a - 35) < 6.6), "Head_trunk", "FFC94A")
    P.put((F.b > 4) & (F.b < 8) & (np.hypot(P.X, F.a - 35) < 4.6), "Head_trunkmouth", "FF8AEC", mat=1)
    # crescent moon horns
    P.horn(F.pts((5, -1, 7), (10, -1, 11), (13, -1, 17), (11.5, 0, 23), (7.5, 1, 26)), [2.0, 2.8, 2.8, 2.0, 0.7], "Head_horn", ["D89A28", "FFC94A", "FFF0A8"])
    P.crumbs()


def dream_eater_last(g):
    P = Px(g)
    F = Fr(P, 13, 12, 0)
    lid(P, F, 0, 7.0, 10, 5.0, "34146A")
    brow(F, -1.5, 7.2, 10, 5.4, 9.8, 7.8, [1.6, 2.0, 1.4], "34146A")


def fever_dragon(g):
    # nothing about it makes sense: candy stripes, corkscrew horns, a lollipop tail and a party-horn tongue
    P = Px(g)
    pts = [(10, 8), (2, 0), (-5, -10), (-14, -8), (-19, 6), (-27, 14), (-34, 4), (-36, -7), (-43, -11), (-51, -6)]
    S = Serp(P, pts, [7.2, 8.2, 8.4, 7.8, 7.0, 6.4, 5.6, 4.8, 4.0, 3.2], [7.6, 8.8, 8.8, 7.8, 7.0, 6.4, 5.6, 4.8, 4.0, 3.2], 8)
    m = S.body(["7A3CF0", "7A3CF0"])
    # stripes that twist round the body
    k = ((S.s + 0.9 * S.a) / 14.0) % 1
    P.dab(m & (k < 0.36), "38E8D0")
    P.dab(m & (np.abs(k - 0.38) < 0.055), "FFFFFF")
    P.dab(m & ((k > 0.90) | (k < 0.03)), "FF4088")
    S.belly(-0.52, "C8FFF0", "7CE8D8", 3.8, 0.6)
    S.crest(lambda t: 8.5 * (0.6 + 0.4 * math.sin(t * 40)) * (t < 0.95), "_mane", ["FF4088", "FF7AB0", "FFE060"], 1.4, step=5.0, bite=0.55, lean=-0.5, t0=0.04, t1=0.96)
    # lollipop tail
    cy, cz, R = -58, 3, 11.0
    r, a = np.hypot(P.Y - cy, P.Z - cz), np.arctan2(P.Z - cz, P.Y - cy)
    disc = P.put((r < R) & (P.x < 2.6 * np.sqrt(np.clip(1 - (r / R) ** 4, 0, 1)) + 0.4), "Spine1_7_lolly", "FF4088")
    sw = ((a / (2 * math.pi) * 3 + r / 9.0)) % 1
    P.dab(disc & (sw < 0.36), "38E8D0")
    P.dab(disc & (sw >= 0.36) & (sw < 0.55), "FFF4FF")
    P.dab(disc & (r < 1.8), "FFE060")
    P.dab(disc & (r > R - 1.3), "C81868")
    P.fin((7.5, 1, -5), (0.72, -0.6, -0.3), (0.2, -0.5, -0.85), [(-1, -4), (7, -8), (15, -9), (16, -4), (21, -1), (17, 3), (17, 9), (9, 8), (4, 11), (0, 5)], "Fin_pectoral_L", ["FF4088", "FF4088", "FF90B8"], rim="FFE060", thick=1.8)
    F = Fr(P, 13, 13, 4)
    F.frill(-4, 1, lambda t: 19 - 5 * t, 0.45, "Head_petal", ["D02870", "FF4088", "FF4088"], n=7, bite=0.34, span=(0, 0.74), thick=1.8, rim="FFE060")
    up = [(-6, 7.2, -5, 7), (0, 8.8, -5, 9), (6, 8.4, -4.4, 8.4), (10, 6.8, -4, 5.4), (15, 6.0, -4, 4.4), (19, 5.8, -3.8, 5.2), (21.5, 4.2, -3, 3.4)]
    low = [(-5, 6.6, -9.4, -5), (4, 6.8, -9.4, -4.4), (12, 5.6, -8.2, -4), (17, 5.0, -7.6, -4), (19.5, 3.4, -6.6, -4.4)]
    um, lj, J, m = jaws(F, up, low, 20, ["A070FF", "7A3CF0", "5A24C8"], ["C8FFF0", "7CE8D8", "38E8D0"], a=(4, 20), long=(3.4, 2.6), step=4.4, tongue=None)
    k = (F.a + F.b * 0.8 + P.x * 0.6) / 9 % 1
    P.dab(um[0] & (F.b > 3) & (k < 0.4), "38E8D0")
    P.dab(um[0] & (F.a > 16.5) & (F.b > 0), "FF4088")
    P.pair(F.at(3.4, 21.0, 4.2), 1.1, "Head_nostril", "FFE060")
    # a rolled tongue
    q = J.at(0, 26, 1.5)
    P.worm(J.pts((0, 6, 1.4), (0, 14, 2.4), (0, 22, 3.2)), [2.0, 2.0, 1.8], "Head_tongue", "FF4088", over=False, flat=(0.65, 1, 1.2))
    r, a = np.hypot(P.Y - q[1], P.Z - q[2]), np.arctan2(P.Z - q[2], P.Y - q[1])
    roll = P.put((r < 5.6) & (P.x < 2.7), "Head_tongue", "FF4088")
    P.dab(roll & (((a / (2 * math.pi)) + r / 3.4) % 1 < 0.36), "FFB0D8")
    # corkscrew horns
    n = 40
    hp = []
    for i in range(n):
        t = i / (n - 1)
        hp.append(F.at(6 + 5 * t + 2.6 * math.cos(t * 15), -3 - 8 * t + 2.6 * math.sin(t * 15), 7 + 20 * t))
    P.horn(hp, [2.3, 2.0, 1.6, 0.8], "Head_horn", ["18B8A8", "38E8D0", "C8FFF0", "FFE060"])
    P.worm(F.pts((5.6, 19, 1), (10, 23, 3), (13, 20, 8), (12, 16, 9), (11.5, 18, 6)), [1.3, 1.2, 1.1, 1.0, 0.9], "Head_whisker", "FFE060", both=True)
    P.crumbs()


def fever_last(g):
    P = Px(g)
    F = Fr(P, 13, 13, 4)
    lid(P, F, 0, 9.2, 10, 6.8, "FF4088")
    brow(F, -1, 9.4, 10, 7.0, 8.4, 6.6, [1.2, 1.6, 1.1], "FF4088")


# ================================================================================================ krakens
def kraken(g):
    # the ship breaker: a scarred purple giant with green war paint that waves a mast and an anchor
    P = Px(g)
    P.ball((0, -6, 23), (18, 17, 19), "Head", "4A1A72", p=2.2)
    P.ball((0, -1, 6), (15.5, 14, 11), "Head", "4A1A72", p=2.3)
    P.ball((0, -16, 30), (12, 13, 13), "Head", "4A1A72")
    m = P.on("^Head$")
    P.dab(m, ["7A3CB0", "5A2490", "481A74", "34105A"], by=np.clip((P.Z + 5) / 46, 0, 1))
    # war paint that glows: ribs of light over the dome
    a = np.arctan2(P.X, P.Y + 6)
    ribs = m & (P.Z > 21) & (P.Z < 38) & (np.abs(((np.abs(a) / math.pi * 7 + 0.5) % 1) - 0.5) < 0.13 + 0.004 * (38 - P.Z))
    P.dab(ribs, "18E890")
    P.dab(ribs & ((P.Z // 4) % 3 < 1.2), "2C8A6A")
    P.dab(m & g.skin() & (((P.x - 6) / 2.2) ** 2 + ((P.Z - 21) / 1.8) ** 2 < 1) & (P.Y > 0), "18E890")
    # bone plates and horns on the brow
    P.pair((7.4, 10.5, 14.5), (7.4, 5.2, 3.6), "Head_browbone", "34105A")
    P.horn([(6, 8, 18), (9, 12, 24), (9, 10, 31), (7, 5, 36)], [3.2, 2.6, 1.8, 0.7], "Head_horn", ["A08C70", "E8DCC0", "FFFFF0"], band="8A7458", bands=7)
    P.horn([(13, 3, 17), (19, 5, 22), (22, 3, 29)], [2.8, 2.0, 0.7], "Head_horn", ["A08C70", "E8DCC0", "FFFFF0"], band="8A7458", bands=5)
    P.horn([(0, 10, 19), (0, 13, 24), (0, 11, 29)], [2.4, 1.8, 0.7], "Head_horn", ["A08C70", "E8DCC0", "FFFFF0"], both=False)
    # the maw
    P.maw(-1.0, 8.6, 4.6, 5, bend=0.5, step=4.4, long=0.42)
    # arms: two up, six on the ground
    A = dict(under="E8A8D8", suck="FFE8F8", back="7A3CB0")
    c = ["481A74", "5A2490", "8A44C0"]
    P.arm(1, 2, [(10, 6, -2), (20, 14, -11), (31, 13, -14), (36, 8, -7), (31, 8, -3)], [6, 5.2, 4, 3, 1.8], 4, c, ref=(0, 0.2, -1), **A)
    P.arm(3, 4, [(11, -5, -2), (22, -13, -10), (33, -21, -13), (39, -22, -6), (35, -18, -1)], [6, 5.2, 4, 3, 1.8], 4, c, ref=(0, 0, -1), **A)
    # the mast it tore off
    m1, t1, s1 = P.arm(7, None, [(12, 2, 0), (25, 3, 2), (32, 5, 12), (31, 9, 21), (36, 10, 26), (39, 5, 23)], [5.6, 5.0, 4.0, 3.2, 2.6, 1.6], 5, c, ref=(0, 0, -1), **A)
    P.worm([(35, 6.5, 4), (33.5, 6.5, 47)], [1.9, 1.5], "Arm7_4_mast", ["6A4022", "8A5A30"], over=False)
    P.worm([(24, 6.5, 40.5), (43, 6.5, 41.5)], 1.2, "Arm7_4_mast", "6A4022", over=False)
    zz = P.Z - 0.05 * (P.X - 33)
    billow = 7.6 + 2.6 * np.cos((zz - 31) / 9 * 1.5) * np.cos((P.X - 33.5) / 10 * 1.5)
    rag = 23.5 + 2.2 * np.abs(((P.X / 5) % 1) * 2 - 1) + 1.5 * np.sin(P.X * 0.9)
    sail = (np.abs(P.X - 33.5) < 9 - 0.10 * (41 - zz)) & (zz < 40.5) & (zz > rag) & (np.abs(P.Y - billow) < 0.75 * P.h)
    sail &= ~((np.hypot(P.X - 38, zz - 29) < 2.2))
    P.put(sail, "Arm7_4_mast", "F0E4C8", over=False)
    P.dab(sail & (((P.X - 24) / 6) % 1 < 0.40), "C83A48")
    P.put((np.abs(P.Y - 6.5) < 0.6 * P.h) & (P.X > 34) & (P.X < 44 - 0.4 * np.abs(P.Z - 46)) & (np.abs(P.Z - 46 - np.sin(P.X * 0.6)) < 2.6), "Arm7_4_mast", "18E890", over=False)
    # the anchor
    P.arm(8, None, [(-12, 2, 0), (-25, 4, 1), (-32, 6, 10), (-33, 9, 20), (-30, 10, 27), (-34, 9, 31), (-38, 7, 27)], [5.6, 5.0, 4.0, 3.2, 2.8, 2.2, 1.4], 5, c, ref=(0, 0, -1), **A)
    an = ("Arm8_4_anchor", "8A98A8")
    P.worm([(-34, 11.5, 34), (-34, 11.5, 12)], 1.7, *an, over=False)
    P.worm([(-40.5, 11.5, 31), (-27.5, 11.5, 31)], 1.4, *an, over=False)
    P.ring((-34, 11.5, 37), (0, 1, 0), 2.8, 1.1, *an, over=False)
    P.worm([(-44, 11.5, 20), (-41.5, 11.5, 14), (-34, 11.5, 11), (-26.5, 11.5, 14), (-24, 11.5, 20)], [1.0, 1.9, 2.3, 1.9, 1.0], *an, over=False)
    for sx in (-44, -24):
        P.ball((sx, 11.5, 19), (2.8, 1.6, 2.2), "Arm8_4_anchor", "B4C0CC")
    P.crumbs()


def kraken_last(g):
    P = Px(g)
    lid_front(P, 2, 9.4, 13, 13.6, "34105A")
    P.worm([(13.6, 11.0, 14.4), (8.4, 15.4, 12.6), (3.2, 15.8, 9.6)], [1.4, 2.0, 1.5], "Head_brow", "34105A", both=True)
    sk = P.ahead()
    P.dab(sk & P.on("^Head|^Eye") & (np.abs((P.X - 8.5) - (P.Z - 8) * 0.22) < 0.6 * P.h) & (((P.Z > 13.6) & (P.Z < 21)) | ((P.Z > -0.5) & (P.Z < 3.0))), "E8A8D8", flat=True)


def storm_kraken(g):
    # a squid that carries its own hurricane: one burning eye, a crown of thunderclouds, a bolt in each fist
    P = Px(g)
    P.ball((0, -2, 8), (15, 13.5, 15), "Head", "2A3A66", p=2.3)
    P.ball((0, -3, -5), (12, 11, 7), "Head", "2A3A66", p=2.3)
    m = P.on("^Head$")
    P.dab(m, ["4A64A0", "34487E", "263460", "1A2446"], by=np.clip((P.Z + 10) / 34, 0, 1))
    # veins of lightning down its cheeks
    P.zig([(14, 6, 20), (11, 11, 12), (14.6, 6, 8), (12.2, 8, 1), (13, 6, -6)], 1.0, "Head_vein", "80F0FF", both=True, mat=1)
    from scipy import ndimage as nd
    # storm: three flat spinning layers of cloud, dark below, white on top
    A = np.arctan2(P.X, P.Y + 3)
    R = np.hypot(P.X, P.Y + 3)
    for z0, hh, r0, cols, turn in ((21, 4.6, 21, ["3A4668", "5A6A94"], 0.0), (28, 4.2, 17.5, ["6A7CA8", "9AB0D4"], 0.9), (34, 4.0, 12.5, ["A8BCDC", "FFFFFF"], 1.8)):
        lump = r0 * (1 + 0.10 * np.cos(5 * A + turn + 0.10 * R * 1.2))
        cl = (R / lump) ** 2.6 + (np.abs(P.Z - z0) / hh) ** 2.2 <= 1
        P.put(cl, "Head_cloud", cols, by=np.clip((P.Z - z0 + hh) / (2 * hh), 0, 1))
        arm = np.cos(2 * A + R * 0.55 + turn) > 0.62
        P.dab(cl & arm & (P.Z > z0 + hh * 0.35), "FFFFFF" if z0 > 22 else "9AB0D4")
    # the eye of the storm on top: a spire of light
    P.zig([(0, -3, 36), (3, -3, 42), (-1.6, -3, 43.5), (1.6, -3, 53)], [2.4, 2.0, 2.0, 0.7], "Head_bolt", "80F0FF", mat=1)
    # bolts that strike down from the cloud
    P.zig([(17, 3, 17), (20, 4, 10), (17.4, 4, 9), (21, 4, -1)], [1.5, 1.3, 1.3, 0.7], "Head_bolt", "80F0FF", both=True, over=False, mat=1)
    # a heavy lid over the one eye
    P.ball((0, 9.5, 17), (10.5, 5.4, 3.8), "Head_lid", "1A2446")
    P.maw(-3.4, 6.6, 3.0, 4, bend=-0.5, step=3.8, long=0.45, gum="1A2446")
    c = ["263460", "34487E", "5A7ABC"]
    A_ = dict(under="B8D8F4", suck="FFFFFF", back="4A64A0")
    P.arm(1, 2, [(6, 5, -8), (12, 13, -18), (21, 16, -22), (27, 12, -17), (24, 9, -13)], [5.0, 4.4, 3.4, 2.6, 1.4], 4, c, **A_)
    P.arm(3, 4, [(9, -5, -8), (18, -11, -17), (29, -18, -21), (35, -19, -14), (32, -15, -9)], [5.0, 4.4, 3.4, 2.6, 1.4], 4, c, **A_)
    P.arm(7, 8, [(11, 1, -4), (24, 2, -6), (32, 4, 4), (32, 7, 14), (35, 9, 19), (38, 6, 16)], [5.0, 4.6, 3.8, 3.2, 2.6, 1.6], 4, c, **A_)
    # a bolt in each fist
    P.zig([(33, 10, 44), (30, 10, 30), (36.5, 10, 28), (32, 10, 14), (37, 10, 12), (34.5, 10, 1)], [0.7, 2.0, 2.0, 2.0, 1.8, 0.6], "Arm7_3_bolt", "FFF27A", both=True, over=False, mat=1)
    b = P.on("^Arm7_3_bolt")
    g.id[b & (P.X < 0)] = g.piece("Arm8_3_bolt")
    P.crumbs()


def storm_last(g):
    P = Px(g)
    P.worm([(-9.5, 11.4, 17.0), (0, 13.8, 14.0), (9.5, 11.4, 17.0)], [1.6, 2.6, 1.6], "Head_lid", "1A2446")
    P.dab(P.ahead() & P.on("Head_lid") & (np.abs(P.x - 4 - (P.Z - 16) * 0.8) < 0.7 * P.h), "80F0FF", flat=True)


def star_field(P, c, axis=1, points=5, inner=0.46, turn=0.0):
    """how far inside a star of radius 1 round c each cell is (in the plane across `axis`), and its angle"""
    o = []
    for k in range(points * 2):
        q = math.pi * k / points + turn
        r = 1 if k % 2 == 0 else inner
        o.append((math.sin(q) * r, math.cos(q) * r))
    return np.array(o)


def star_kraken(g):
    # a fallen star with arms: a pillowy five pointed head trimmed in gold, juggling the planets it has collected
    P = Px(g)
    o = star_field(P, None, inner=0.52) * 32
    o[:, 1] += 19
    # a plump star, seen from the front
    ins = inside(o, P.X, P.Z)
    d = edge(o, P.X, P.Z)
    r0 = np.hypot(P.X, P.Z - 17)
    th = np.minimum(3.0 + 1.05 * d, 12.5)
    star = ins & (np.abs(P.Y + 2) <= th)
    P.put(star, "Head", "2A1060")
    P.dab(star, ["8A3CC8", "5A24A0", "3A1678", "240C50"], by=np.clip(r0 / 26, 0, 1))
    trim = star & (d < 2.4)
    P.dab(trim, "FFD850")
    P.dab(trim & (d < 1.2 * P.h) & (np.abs(P.Y + 2) > 2.2), "FFF4B0")
    # gold lines run from the points to the middle, with a star stone on each
    for k in range(5):
        q = 2 * math.pi * k / 5
        ax, az = math.sin(q), math.cos(q)
        al, off = P.X * ax + (P.Z - 19) * az, np.abs(P.X * az - (P.Z - 19) * ax)
        P.dab(star & (al > 17) & (al < 29) & (off < 0.75 * P.h), "FFB040")
        e = np.abs(al - 19.5) + off
        P.dab(star & (e < 3.2), "FF80FF")
        P.dab(star & (e < 1.6), "FFFFFF", flat=True)
    rnd = np.random.RandomState(3).rand(*g.shape)
    P.dab(star & (d > 3.4) & (rnd > 0.972), "C8D8FF", flat=True)
    P.maw(9.0, 7.6, 3.8, 4, bend=0.75, step=4.2, long=0.45, gum="8A1C78")
    # cheeks
    P.dab(P.ahead() & star & (((P.x - 13) / 2.4) ** 2 + ((P.Z - 13.5) / 1.5) ** 2 < 1), "FF80FF")
    c = ["3A1678", "5A24A0", "A850E8"]
    A_ = dict(under="FFB0F0", suck="FFF0FF", back="8A3CC8")
    P.arm(1, 2, [(5, 3, -3), (8, 12, -13), (16, 18, -19), (24, 15, -16), (23, 12, -11)], [5.4, 4.6, 3.6, 2.6, 1.6], 4, c, **A_)
    P.arm(3, 4, [(8, -5, -3), (17, -11, -13), (27, -18, -19), (34, -19, -13), (31, -15, -7)], [5.4, 4.6, 3.6, 2.6, 1.6], 4, c, **A_)
    P.arm(7, 8, [(12, 0, 0), (25, 3, -6), (35, 5, -5), (38, 6, 2)], [4.6, 4.2, 3.4, 2.6], 4, c, **A_)
    # a ringed planet on one side, a banded one on the other, a small moon and a sun below
    q = ("Arm7_3_planet",)
    m = P.ball((37, 7, 9), 7.0, *q, "FF9A4A")
    P.dab(m & (np.abs(((P.Z + 0.2 * P.X) / 5.0) % 1 - 0.5) < 0.22), "FFD08A")
    A = np.array([0.35, 0.25, 0.9])
    A /= np.linalg.norm(A)
    v = P.q - np.array([37, 7, 9.0])
    al = v @ A
    dd = np.linalg.norm(v - al[..., None] * A, axis=-1)
    rg = P.put((np.abs(al) < 0.75 * P.h) & (dd > 8.6) & (dd < 11.6), *q, "FFE8A0", over=False)
    P.dab(rg & (dd > 9.4) & (dd < 10.4), "C88A3A")
    q = ("Arm8_3_planet",)
    m = P.ball((-37, 7, 9), 7.4, *q, "3A9AF0")
    n = np.sin(P.X * 0.55) + np.sin(P.Z * 0.6 + 1.0) + np.sin(P.Y * 0.5)
    P.dab(m & (n > 0.55), "58D878")
    P.dab(m & (P.Z > 13.6), "FFFFFF")
    P.crumbs()


def star_last(g):
    P = Px(g)
    lid_front(P, 2, 23.4, 13, 27.4, "FFD850")
    P.worm([(13.0, 9.0, 27.4), (8.4, 11.6, 26.2), (3.2, 12.2, 23.4)], [1.1, 1.6, 1.2], "Head_brow", "FFD850", both=True)


def mirror_kraken(g):
    # a kraken cut from mirrors: every face of the gem throws the light another way
    P = Px(g)

    def gem(c, planes, piece, over=True, glare=(1, 0, 1), bevel=0.42, X=None):
        """a cut stone: planes = [(normal, distance, colour)]"""
        q = np.stack([P.x if X is None else X, P.Y, P.Z], -1) - np.asarray(c, float)
        best, bi, second = np.full(g.shape, -9e9), np.zeros(g.shape, int), np.full(g.shape, -9e9)
        for i, (n, dist, _) in enumerate(planes):
            n = np.asarray(n, float) / np.linalg.norm(n)
            e = q @ n - dist
            up = e > best
            second = np.where(up, best, np.maximum(second, e))
            bi[up], best[up] = i, e[up]
        m = best <= 0
        if not over:
            m &= g.id == 0
        P.put(m, piece, "FFFFFF")
        for i, (_, _, col) in enumerate(planes):
            P.dab(m & (bi == i), col)
        P.dab(m & (best - second < bevel * P.h), "FFFFFF")
        gl = (q @ np.asarray(glare, float))
        P.dab(m & (best - second >= bevel * P.h) & (np.abs(gl - 5) < 1.2), "F8FCFF")
        return m, bi

    # the head: twelve faces on each side
    pl = []
    cols = ["C0D8FF", "8A9CC4", "D8C8FF", "7084AC", "B0F0F0", "A8B8DC", "6078A4", "C8B8F0"]
    for i, (a, el, d) in enumerate([(0, 38, 15.5), (45, 38, 15.0), (90, 38, 14.5), (135, 38, 15), (180, 38, 15.5), (22, -12, 14.6), (67, -12, 15.0), (112, -12, 15.0), (158, -12, 14.8)]):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        ce, se = math.cos(math.radians(el)), math.sin(math.radians(el))
        pl.append(((sa * ce, ca * ce, se), d, cols[i % 8]))
    pl += [((0, 0, -1), 13, "8898B8")]
    gem((0, -2, 13), pl, "Head")
    # a skirt under it in dark steel
    P.ball((0, -2, -1), (12.5, 12.5, 6), "Head_neck", "6A7898", p=2.6)
    # the crown of shards
    def shard(c, ax, long, wide, cols, piece, both=True):
        ax = np.asarray(ax, float) / np.linalg.norm(ax)
        q = np.stack([P.x if both else P.X, P.Y, P.Z], -1) - np.asarray(c, float)
        al = q @ ax
        s1 = np.cross(ax, (0, 1, 0.01))
        s1 /= np.linalg.norm(s1)
        s2 = np.cross(ax, s1)
        u, v = q @ s1, q @ s2
        w = wide * np.where(al < long * 0.3, 0.55 + 0.45 * np.clip(al, 0, None) / (long * 0.3), np.clip(1 - (al - long * 0.3) / (long * 0.7), 0, 1))
        m = (al > -3) & (al < long) & (np.abs(u) + np.abs(v) * 1.2 <= w)
        m = P.put(m, piece, cols[0], over=False)
        P.dab(m & (u > 0), cols[1])
        P.dab(m & (np.abs(u) < 0.7 * P.h), "FFFFFF")
        return m
    shard((0, -2, 27), (0, -0.12, 1), 25, 5.4, ("8898B8", "D8E8FF"), "Head_shard", both=False)
    shard((6.5, -3, 25), (0.42, -0.15, 1), 21, 4.6, ("A0B0D0", "E0D0F8"), "Head_shard")
    shard((11, -4, 21), (0.95, -0.2, 0.9), 18, 4.2, ("7888A8", "C8F0F4"), "Head_shard")
    shard((14, -5, 14), (1.0, -0.3, 0.30), 14, 3.6, ("A0B0D0", "FFE0F4"), "Head_shard")
    # a plain silver mask for the face
    f = P.on("^Head$") & (P.Y > 2) & (P.Z > 1) & (P.Z < 18) & (P.x < 12.5)
    P.dab(f & (P.Z < 16 - 0.35 * P.x), "C4D2E8")
    P.maw(3.4, 5.6, 2.8, 3, bend=0.6, step=3.6, long=0.5, gum="8898B8", tooth="FFFFFF", dark="28304A")
    # chrome arms: bright sky above, a dark horizon, light again below
    ch = ["8898B8", "A8B8D4"]
    def arm(i, j, pts, r, ref=(0, 0, -1)):
        m, t, s = P.arm(i, j, pts, r, 4, ch, ref=ref)
        P.dab(m, "A8B8D4")
        P.dab(m & (s < -0.30), "F4FAFF")
        P.dab(m & (s >= -0.05) & (s < 0.35), "58688C")
        P.dab(m & (s >= 0.35), "B8E8F0")
        P.dab(m & (s > 0.72), "FFFFFF")
    arm(1, 2, [(5, 4, -4), (10, 13, -14), (19, 17, -19), (26, 13, -15), (24, 10, -10)], [5.0, 4.4, 3.4, 2.6, 1.6])
    arm(3, 4, [(8, -5, -4), (17, -11, -14), (28, -18, -19), (35, -19, -13), (31, -15, -7)], [5.0, 4.4, 3.4, 2.6, 1.6])
    arm(7, 8, [(11, 0, -1), (24, 1, -4), (32, 4, 3), (32, 7, 11)], [5.0, 4.4, 3.6, 2.8])
    # a hand mirror in each raised arm
    for sg, nm in ((1, "Arm7_3_mirror"), (-1, "Arm8_3_mirror")):
        X = P.X * sg
        P.put((np.abs(X - 32) < 1.6) & (np.abs(P.Y - 9) < 1.6) & (P.Z > 4) & (P.Z < 17), nm, "E8C860", over=False)
        r = np.hypot((X - 32) / 0.88, P.Z - 25)
        fr = P.put((r < 10.6) & (np.abs(P.Y - 9) < 1.8), nm, "E8C860")
        P.dab(fr & (r > 9.6), "B08828")
        gl = fr & (r < 8.4)
        P.dab(gl, ["7AB8E0", "C8F0FF"], by=np.clip((P.Z - 16) / 18, 0, 1))
        k = (X - 32) + (P.Z - 25)
        P.dab(gl & ((np.abs(k - 1) < 1.6) | (np.abs(k - 5.6) < 0.8)), "FFFFFF")
        P.ball((sg * 32, 9, 36), 2.0, nm, "FF8AC8")
    P.crumbs()


def mirror_last(g):
    P = Px(g)
    lid_front(P, 2, 11.2, 12, 14.4, "58688C")
    P.worm([(12.0, 10.6, 14.6), (7.6, 13.6, 13.8), (2.8, 14.6, 11.4)], [1.2, 1.7, 1.2], "Head_brow", "58688C", both=True)


def front_eyes(x, y, z):
    return [((s * x * U, y * U, z * U), 0.15, (0, 1, 0)) for s in (1, -1)]


def fbox(x, y0, y1, z0, z1):
    return ("front", (-x * U, y0 * U, z0 * U), (x * U, y1 * U, z1 * U))


def _fr(y, z, tilt=0.0):
    """the numbers of a head frame without a grid, for the eyes"""
    class Q:
        pass
    q = Q()
    q.c, q.s_ = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    q.at = lambda x, a, b: (x, y + a * q.c - b * q.s_, z + a * q.s_ + b * q.c)
    return q


# ================================================================================================ the other giants
def rename(P, a, b, half=None):
    """gives the voxels of piece a another name (half: +1 / -1 = only that side)"""
    m = P.on("^" + a + "$")
    if half:
        m &= P.X * half > 0
    P.g.id[m] = P.g.piece(b)


def lid(P, F, a0, b0, a1, b1, col, piece="Head_brow"):
    """whatever part of an eye rises over the line from the back (a0, b0) to the front (a1, b1) becomes eyelid"""
    k = np.clip((F.a - a0) / (a1 - a0), -0.3, 1.3)
    m = P.on("^Eye") & (F.b > b0 + (b1 - b0) * k)
    P.put(m, piece, col)


def lid_front(P, x0, z0, x1, z1, col, piece="Head_brow"):
    """the same for a face that looks forward: from the inner end (x0, z0) to the outer end (x1, z1)"""
    k = np.clip((P.x - x0) / (x1 - x0), -0.3, 1.3)
    P.put(P.on("^Eye") & (P.Z > z0 + (z1 - z0) * k), piece, col)


def galaxy_whale(g):
    # a whole galaxy went for a swim: a spiral of stars on its side, a planet ring round its tail, a fountain of stardust
    P = Px(g)
    S = Serp(P, [(14, 0), (2, 0), (-12, 0), (-25, 3), (-36, 9), (-45, 17)], [15.5, 16.5, 15, 10, 5.6, 3.2], [13.5, 14.5, 13, 9, 5.6, 3.2], 4, p=2.3, limb="SpineV1")
    m = S.body(["9A68E8", "5A34C0", "33208E", "241668", "180E48"])
    F = Fr(P, 14, 0, 0)
    up = [(-3, 15.4, -13.4, 13.4), (6, 15.8, -14, 13.4), (14, 14.4, -13, 11.6), (21, 11.4, -10.6, 8.8), (26, 7.6, -7.4, 5.4), (28, 4.6, -4.6, 2.6)]
    L = F.loft(up, 2.4)
    P.put(L[0], "Head", ["9A68E8", "5A34C0", "33208E", "241668", "180E48"], by=(F.b - L[2]) / np.maximum(L[3] - L[2], 1e-6))
    body = m | L[0]
    # nebula clouds
    n = np.sin(P.Y * 0.23 + 1.2) + np.sin(P.Z * 0.31 + P.Y * 0.12) + 0.6 * np.sin(P.X * 0.4)
    P.dab(body & (P.Z > -3) & (n > 0.95), "5A2CA8")
    P.dab(body & (P.Z > -3) & (n > 1.6), "8A3CC4")
    # throat with pleats
    line = -4.5 + 0.10 * np.clip(14 - F.a, 0, 40)
    th = body & (P.Z < np.where(P.Y > 4, line, -4.5 - 0.24 * (4 - P.Y)))
    P.dab(th, "D8B8FF")
    P.dab(th & (((P.x + 0.4) / 3.6) % 1 < 0.30) & (P.Z < -6), "9A68E8")
    P.dab(g.skin() & (P.Y > 9) & (np.abs(P.Z - line - 0.5) < 0.62 * P.h) & L[0], "120A38", flat=True)
    # the spiral
    c = (-9.0, 2.5)
    r, a = np.hypot(P.Y - c[0], P.Z - c[1]), np.arctan2(P.Z - c[1], P.Y - c[0])
    sp = body & (P.x > 8) & (r < 12)
    arm = np.cos(2 * a - 4.2 * np.log(r + 1.2))
    P.dab(sp & (r < 11.4) & (arm > -0.15), "B03CD0")
    P.dab(sp & (r < 11.0) & (arm > 0.35), "FF64DC")
    P.dab(sp & (r > 2.6) & (r < 9.6) & (arm > 0.72), "FFFFFF", mat=1)
    P.dab(sp & (r < 2.7), "FFF2B0", mat=1)
    # stars: a few big ones, small ones between
    k = np.random.RandomState(11).rand(*g.shape)
    P.dab(body & ~th & (r > 12) & (k > 0.984), "FFFFFF", flat=True)
    for y, z in ((25, 9), (1, 10.5), (-24, 7), (-34, 12)):
        e = np.abs(P.Y - y) + np.abs(P.Z - z)
        P.dab(body & (P.x > 2) & (e < 2.6) & (np.minimum(np.abs(P.Y - y), np.abs(P.Z - z)) < 0.6 * P.h), "9AF0FF", flat=True)
    # fins
    P.fin((13, 10, -7), (0.80, -0.42, -0.44), (0.2, -0.5, -0.85), [(-1, -5), (10, -7), (22, -6), (30, 0), (24, 3), (15, 6), (7, 8), (0, 6)], "Fin_pectoral_L", ["33208E", "5A34C0", "FF64DC"], ray="241668", rays=5, rim="FFA8F0", thick=2.2)
    P.fin((0, -44, 16), (1, -0.05, 0.22), (0, -1, 0.40), [(-1, -5), (7, -4), (17, 0), (27, 11), (19, 9), (10, 9), (4, 12), (-1, 8)], "SpineV1_3_fluke", ["33208E", "7A3CC8", "FF64DC"], ray="241668", rays=5, rim="FFA8F0", thick=2.2)
    S.crest(lambda t: 11 * math.exp(-((t - 0.46) / 0.12) ** 2), "_sail", ["33208E", "B03CD0", "FF9AEC"], 2.2, lean=0.6, t0=0.25, t1=0.75, rim="FFC8F6")
    # the planet ring
    c = S.at(0.62)
    A = np.array([0.22, 0.62, 0.90])
    A /= np.linalg.norm(A)
    v = P.q - c
    al = v @ A
    d = np.linalg.norm(v - al[..., None] * A, axis=-1)
    ring = P.put((np.abs(al) < 0.85 * P.h) & (d > 14.5) & (d < 22), "SpineV1_2_ring", "FFB060", over=False)
    P.dab(ring & (d > 16.6) & (d < 18.0), "B06028")
    P.dab(ring & (d > 20.2), "FFE8B0")
    # stardust fountain
    P.worm([(0, 19, 11), (0, 19, 20)], [2.6, 2.0], "Head_dust", ["FF64DC", "9AF0FF"])
    P.worm([(0.5, 19, 19), (3.5, 19, 26), (9.5, 19, 27), (14, 19, 20)], [2.2, 2.8, 2.4, 1.2], "Head_dust", ["9AF0FF", "D8FAFF", "FFFFFF"], both=True)
    # brow plates of dark crystal
    P.pair(F.at(11.6, 14, 6.0), (3.0, 6.6, 2.2), "Head_browbone", "180E48")
    P.crumbs()


def galaxy_whale_last(g):
    P = Px(g)
    F = Fr(P, 14, 0, 0)
    lid(P, F, 8, 6.2, 20, 3.4, "180E48")


def eyelet(P, at, axis, iris, size=5, both=True, sign=1, lid_="3A0C28", on="^(Head|Spine|Fin)"):
    """a small whole eye on the skin: lid, white, iris, pupil"""
    art = {5: ".LLL.\nLWWWL\nWWIPW\nWWIPW\n.WWW.", 4: "LLLL\nWIPW\nWIPW\n.WW.", 3: "LLL\nWPW\nWIW", 6: ".LLLL.\nLWWWWL\nWWIIWW\nWIPPIW\nWIPPIW\n.WWWW."}[size]
    P.patch(art, axis, sign, at, {"L": lid_, "W": "FFFFFF", "I": iris, "P": INK}, on=on, lift=1, both=both)


def thousand_eye(g):
    # it sees you, it saw you, it will see you: eyes on stalks, eyes in rows, an eyeball for a lantern
    P = Px(g)
    S = Serp(P, [(6, 1), (-6, 1), (-18, 2), (-28, 4), (-35, 6)], [17, 15.5, 9.5, 5, 3], [16.5, 15, 9.5, 5.2, 3.4], 3, p=2.2)
    m = S.body(["C85A8A", "8A2A5E", "6A1A48", "521238", "3E0C2C"])
    F = Fr(P, 6, 0, 0)
    up = [(-6, 16, -4, 16.5), (2, 17, -4, 18), (9, 16, -3.4, 17), (15, 13, -2.6, 13.4), (19, 9, -1.4, 9), (21, 5, 0, 5)]
    low = [(-6, 15.5, -18, -5), (4, 16.5, -19.5, -5.4), (12, 15.4, -19, -5.4), (19, 12.6, -17.6, -5), (25, 8.4, -15.6, -4.6), (28, 4, -12.6, -5)]
    um, lj, J, _ = jaws(F, up, low, 7, ["8A2A5E", "6A1A48", "521238", "3E0C2C"], ["D86A98", "B0487A", "7A2454"], a=(2, 20), hinge=(-2, -4.6), long=(0, 0), gum="E0508A", deep="1E0414", tongue="FF6AA0")
    # needles: long from below, shorter from above
    for x, a, ln in ((4.5, 25, 11), (9.6, 21, 12.5), (13.0, 14, 7.5), (14.6, 7, 5), (0.0, 26.6, 8)):
        P.horn(J.pts((x, a, -1.5), (x + 0.9, a + 1.4, ln * 0.55), (x - 0.4, a - 0.4, ln)), [1.7, 1.3, 0.55], "Head_teeth", ["E8D8B0", "FFFCE8", "FFFFFF"], both=x > 0)
    for x, a, ln in ((6.6, 16.6, 7), (11.6, 12.5, 6)):
        P.horn(F.pts((x, a, -0.5), (x + 0.5, a + 0.6, -ln * 0.6), (x, a, -ln)), [1.5, 1.1, 0.55], "Head_teeth", ["E8D8B0", "FFFFFF"])
    # warts and dark blotches so the eyes sit in something
    n = np.sin(P.Y * 0.42 + 0.8) + np.sin(P.Z * 0.47) + np.sin(P.X * 0.35)
    P.dab((m | um[0]) & (n > 1.25) & (P.Z > -6), "8A2A5E")
    # eyes in rows that get smaller toward the tail
    Yc, Lm, Cy = "FFE83C", "8CF03C", "3CE0F0"
    for (y, z, c, s) in ((-6, 8, Lm, 5), (-3.5, -1.5, Cy, 5), (-15, 4, Yc, 4), (-24, 4.5, Lm, 3), (-13.5, -5, Lm, 3)):
        eyelet(P, (y, z), 0, c, s)
    for (x, z, c, s) in ((0, 9.5, Lm, 5),):
        eyelet(P, (x, z), 1, c, s, both=False)
    # a crown of eye stalks
    for x, y, z, tx, ty, tz, r, c in ((0, 4, 16, 0, 5, 27, 4.0, Yc), (6.5, 0, 15, 11, 0, 25, 3.7, Cy), (9, -8, 11, 16, -9, 19, 3.2, Lm), (0, -8, 14, 0, -11, 22.5, 3.2, Cy)):
        b = x > 0
        P.worm([(x, y, z), ((x + tx) / 2 + 0.6, (y + ty) / 2 - 1.5, (z + tz) / 2), (tx, ty, tz)], [2.4, 1.6, 1.5], "Head_stalk", ["521238", "A83C72"], both=b)
        fn = P.pair if b else P.ball
        fn((tx, ty, tz), r, "Head_stalk", "FFFFFF")
        q = (P.x if b else P.X) - tx, P.Y - ty, P.Z - tz
        ball = P.on("Head_stalk") & (np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2) < r + 0.6)
        P.dab(ball & (q[2] > 0.42 * r), "7A2454")
        for w in ([(0.35 if b else 0), 0.94, -0.05], [1, 0.1, -0.05]):
            d = (np.abs(q[0]) if not b else q[0]) * w[0] + q[1] * w[1] + q[2] * w[2]
            P.dab(ball & (d > 0.74 * r) & (q[2] <= 0.42 * r), c)
            P.dab(ball & (d > 0.92 * r) & (q[2] <= 0.42 * r), INK, flat=True)
    # the lantern
    P.worm([(0, 12, 14), (0, 15, 25), (0, 22, 33), (0, 31, 31), (0, 34, 24)], [2.6, 1.9, 1.6, 1.5, 1.5], "Lure1_0", ["3E0C2C", "8A2A5E", "C85A8A"], over=False)
    c = np.array([0, 34.5, 17.5])
    P.ball(c, 6.6, "Lure1_1", "FFFFFF")
    q = P.q - c
    b = P.on("^Lure1_1$")
    P.dab(b & (np.abs(np.sin(np.arctan2(q[..., 0], q[..., 2]) * 3 + q[..., 1] * 0.5)) < 0.20) & (q[..., 1] < 1.5), "FF6A8A")
    for w in ((0, 1, 0), (1, 0, 0), (-1, 0, 0)):
        d = q @ np.array(w, float)
        rr = np.sqrt(np.maximum((q ** 2).sum(-1) - d * d, 0))
        P.dab(b & (d > 0) & (rr < 4.4), "FFFF78", mat=1)
        P.dab(b & (d > 0) & (rr < 2.5), INK, flat=True)
    P.ball(c + np.array([0, 0, 5.6]), (4.4, 4.4, 2.0), "Lure1_1_cap", "521238")
    # torn fins
    T, N = S.dirs(0.98)
    P.fin(S.at(0.95), T, N, [(-3, 0), (2, 6), (10, 17), (11, 9), (17, 8), (13, 2), (18, -4), (11, -6), (9, -14), (2, -6)], "Spine1_2_tail", ["521238", "A83C72", "FF6AB0"], ray="3E0C2C", rays=6, both=False, thick=2.0, smooth=False)
    S.crest(lambda t: 13 * math.exp(-((t - 0.52) / 0.17) ** 2), "_sail", ["521238", "A83C72", "FF6AB0"], 2.0, step=5, bite=0.45, lean=0.6, t0=0.28, t1=0.9, ray="3E0C2C")
    P.fin((14, 0, -7), (0.70, -0.66, -0.20), (0.2, -0.3, -0.9), [(-1, -4), (8, -9), (14, -7), (12, -2), (18, 1), (12, 4), (13, 10), (5, 7), (-1, 4)], "Fin_pectoral_L", ["521238", "A83C72", "FF6AB0"], ray="3E0C2C", rays=6, thick=2.0, smooth=False)
    P.crumbs()


def thousand_eye_last(g):
    P = Px(g)
    F = Fr(P, 6, 0, 0)
    lid(P, F, 2, 14.2, 14, 9.6, "3E0C2C")
    P.worm(F.pts((15.6, 1, 13.4), (16.4, 8, 12.4), (13.2, 14.6, 9.4)), [1.5, 2.0, 1.4], "Head_brow", "3E0C2C", both=True)


def rock(P, m, seed, n, cols, crack, wide=0.9, glow=False):
    """splits a mass into boulders: every stone its own shade, with cracks between"""
    pts = P.q[m]
    rs = np.random.RandomState(seed)
    s = pts[rs.choice(len(pts), n, replace=False)]
    s[n // 2:] = s[:n - n // 2] * [-1, 1, 1]
    q = pts.copy()
    q[:, 0] = np.abs(q[:, 0])
    s[:, 0] = np.abs(s[:, 0])
    s = np.unique(np.round(s, 1), axis=0)
    d, i = cKDTree(s).query(q, k=2)
    c = np.array([rgb(k) for k in cols])[i[:, 0] % len(cols)]
    P.g.col[m] = c
    k = np.zeros(m.shape, bool)
    k[m] = (d[:, 1] ** 2 - d[:, 0] ** 2) / np.maximum(2 * np.linalg.norm(s[i[:, 0]] - s[i[:, 1]], axis=1), 1e-6) < 0.55 * wide * P.h
    P.dab(k, crack, **({"mat": 1} if glow else {}))
    return k


def coral_tree(P, at, up, size, piece, cols, seed, both=True, r=1.9):
    """a branching coral: a stem, three arms, each forking once"""
    rs = np.random.RandomState(seed)
    up = np.asarray(up, float) / np.linalg.norm(up)
    at = np.asarray(at, float)
    s1 = np.cross(up, (0.3, 1, 0.2))
    s1 /= np.linalg.norm(s1)
    s2 = np.cross(up, s1)
    top = at + up * size * 0.45
    P.worm([at, top], [r * 1.25, r], piece, [cols[0], cols[1]], both=both)
    for k in range(4):
        a = 2 * math.pi * k / 4 + rs.rand()
        dr = s1 * math.cos(a) + s2 * math.sin(a)
        mid = top + dr * size * 0.24 + up * size * 0.16
        end = mid + dr * size * 0.10 + up * size * (0.30 + 0.2 * rs.rand())
        P.worm([top - up * 1.5, mid, end], [r * 0.95, r * 0.9, r * 0.8], piece, [cols[1], cols[1], cols[2]], both=both)
        P.dab(P.on("^" + piece + "$") & (np.linalg.norm((np.stack([P.x if both else P.X, P.Y, P.Z], -1) - end), axis=-1) < r * 1.35), cols[3])


def coral_golem(g):
    # a reef that stood up: boulders of coral held together by turquoise light, a forest on its shoulders
    P = Px(g)
    pk = ["FF7088", "F05A78", "FF8A98", "E04C6C"]
    # torso: a hunched heap
    P.ball((0, -2, 8), (15.5, 13, 14), "Head", "FF6A80", p=3.0)
    P.ball((0, 3, 16), (12, 9, 7), "Head", "FF6A80", p=3.0)
    S = Serp(P, [(-8, 5), (-18, 0), (-28, -3), (-37, -1)], [12, 9.5, 6.5, 3.6], [11.5, 9.0, 6.5, 3.8], 3, p=2.8)
    bump = S.mask(1.4) & ((S.s % 9.7) < 7.6)
    S.put((S.mask(-0.4) | bump) & (g.id == 0), "", "FF6A80")
    t = P.on("^Spine1_\\d$")
    rock(P, t, 4, 16, pk, "2AC8B0", 0.8)
    P.dab(t & (S.v < -0.45), "FFD0A0")
    m = P.on("^Head$")
    rock(P, m, 9, 26, pk, "3CF0D0", 0.85, True)
    # the head sits low between the shoulders
    P.ball((0, 14, 11), (10, 9, 9), "Head_skull", "FF8A98", p=3.2)
    sk = P.on("Head_skull")
    P.dab(sk, ["E04C6C", "FF7088", "FF8A98"], by=np.clip((P.Z - 2) / 18, 0, 1))
    P.ball((0, 19.5, 3.6), (8.6, 5.4, 3.8), "Head_chin", "FFD0A0", p=3.2)
    ch = P.on("Head_chin")
    P.dab(ch & (P.Z > 5.0), "7A2038")
    P.dab(ch & (((P.x + 1.5) / 4) % 1 < 0.24), "D89A70")
    for x in (2.6, 6.8):
        P.put((np.abs(P.x - x) < 1.4) & (np.abs(P.Y - 22.5) < 1.8) & (P.Z > 5) & (P.Z < 9.2 - 0.25 * x), "Head_teeth", "FFF4DC")
    P.ball((0, 21.2, 17.4), (10.6, 4.6, 2.8), "Head_browbone", "FFD0A0", p=3.0)
    bb = P.on("Head_browbone")
    P.dab(bb & (P.Z < 16), "E0A878")
    P.dab(bb & (((P.x + 2) / 5) % 1 < 0.16), "D89A70")
    # shoulders, arms, fists
    A = P.pair((19, 0, 17), (9.6, 9.6, 9), "Leg1_0", "FF6A80", p=2.8)
    m, _ = P.worm([(21, 2, 12), (26, 5, 3), (25, 11, -6)], [6.6, 6.0, 6.0], "Leg1_0", "FF6A80", both=True, over=False)
    A = P.on("^Leg1_0$")
    rock(P, A, 21, 14, pk, "3CF0D0", 0.85, True)
    P.pair((24, 14, -13), (10.2, 10.5, 9.4), "Leg1_1", "FF6A80", p=3.4)
    f = P.on("^Leg1_1$")
    rock(P, f, 33, 10, pk, "2AC8B0", 0.8)
    for k, x in enumerate((17.5, 22, 26.6, 31)):
        P.pair((x, 23.6, -9.4), (2.5, 2.8, 3.2), "Leg1_1", "FFD0A0", p=3)
        P.pair((x, 23.2, -16), (2.3, 2.4, 2.8), "Leg1_1", "FFB890", p=3)
    # hind legs
    P.pair((13, -14, -6), (6.4, 7, 7.4), "Leg3_0", "FF6A80", p=2.8)
    P.pair((14.5, -12, -16), (6.8, 8, 6.4), "Leg3_1", "FF8A98", p=3.2)
    rock(P, P.on("^Leg3"), 7, 10, pk, "2AC8B0", 0.8)
    for k in (12, 17):
        P.pair((k, -4.8, -18.6), (2.1, 2, 2.6), "Leg3_1", "FFD0A0", p=3)
    # the forest
    cr, tq = ["E0A878", "FFD0A0", "FFE8C8", "3CF0D0"], ["18A08C", "30E0C0", "A8FFEC", "FFFFFF"]
    coral_tree(P, (19, -1, 24), (0.35, -0.1, 1), 19, "Leg1_0_coral", cr, 1)
    coral_tree(P, (7, -8, 19), (0.2, -0.4, 1), 17, "Head_coral", tq, 3)
    coral_tree(P, (0, -3, 21), (0, -0.1, 1), 22, "Head_coral", cr, 5, both=False, r=2.2)
    coral_tree(P, (25, -3, 20), (1, -0.3, 0.5), 12, "Leg1_0_coral", tq, 8, r=1.6)
    # tube sponges on the back, a brain coral on a shoulder, a starfish on the chest
    for y, z, h in ((-15, 9, 9), (-19, 6, 6.5), (-24, 3, 5)):
        P.worm([(3.4, y, z - 2), (4.2, y - 1.5, z + h)], [2.2, 2.6], "Spine1_1_tube" if y < -17 else "Spine1_0_tube", ["B04CD0", "D880F0"], both=True)
        P.pair((4.2, y - 1.5, z + h + 0.8), (1.5, 1.5, 0.9), "Spine1_1_tube" if y < -17 else "Spine1_0_tube", "5A1C78")
    # a fan of coral for a tail
    T, N = S.dirs(0.97)
    m, far = P.fin(S.at(0.95), T, N, [(-3, 0), (0, 8), (6, 17), (14, 19), (20, 11), (21, 1), (17, -9), (9, -13), (1, -7)], "Spine1_2_fan", ["18A08C", "30E0C0", "8CFFE8"], ray="FFE8C8", rays=8, both=False, thick=2.2, rim="FFE8C8")
    for a, b in (("Leg1", "Leg2"), ("Leg3", "Leg4")):
        for nm in [q for q in g.names if q.startswith(a + "_")]:
            rename(P, nm, nm.replace(a, b), -1)
    P.crumbs()


def coral_last(g):
    P = Px(g)
    lid_front(P, 1.5, 13.6, 9, 16.2, "FFD0A0")
    P.dab(P.on("Head_skull") & (P.ahead()) & (np.abs(P.x - 5.2) < 1.0) & (P.Z < 8.6) & (P.Z > 7), "E04C6C")


def thunder_ray(g):
    # a flying thunderstorm: swept wings with saw teeth, bolts burning across them, a bolt for a tail
    P = Px(g)
    x, y = P.x, P.Y
    lead = np.interp(x, [0, 8, 16, 30, 46], [15, 15, 9, -3, -23])
    saw = np.abs(((x + 2) / 9.2) % 1)
    trail = np.interp(x, [0, 10, 30, 46], [-20, -18, -17, -27]) - 8 * (1 - saw) * np.clip(x / 12, 0, 1) + 4
    ch = np.maximum(lead - trail, 0.1)
    f = np.clip((y - trail) / ch, 0, 1)
    th = (6.2 * np.clip(1 - x / 47, 0, 1) ** 0.9 + 0.9) * np.sqrt(np.clip(1 - (2 * np.clip(f, 0.12, 1) - 1) ** 2, 0, 1) * 0.9 + 0.1)
    zc = 0.0068 * x ** 2
    w = (x < 45.5) & (y < lead) & (y > trail) & (np.abs(P.Z - zc) <= np.maximum(th, 0.8 * P.h))
    for k in range(3):
        kk = w & (np.clip((x - 9) // 12.5, 0, 2) == k)
        P.put(kk & (P.X > 0), f"Wing1_{k}", "1A2A5A")
        P.put(kk & (P.X < 0), f"Wing2_{k}", "1A2A5A")
    top = w & (P.Z > zc - 0.3)
    P.dab(w, "8AA0D8")
    P.dab(top, ["2C468E", "223A7A", "1A2A5A", "142048"], by=np.clip(x / 46, 0, 1))
    P.dab(w & (lead - y < 2.2 * P.h) & (x > 8), "3A5CB0")
    P.dab(w & (y - trail < 1.7 * P.h) & (x > 8), "80F0FF")
    P.dab(w & (y - trail >= 1.7 * P.h) & (y - trail < 3.2 * P.h) & (x > 8), "3A7CD0")

    def bolt(pts, r, col, **kw):
        d = np.full(g.shape, 9e9)
        p = np.asarray(pts, float)
        for i, (a, b) in enumerate(zip(p[:-1], p[1:])):
            e = b - a
            q = np.clip(((x - a[0]) * e[0] + (y - a[1]) * e[1]) / (e @ e), 0, 1)
            d = np.minimum(d, np.hypot(x - a[0] - q * e[0], y - a[1] - q * e[1]) / (1 - 0.45 * (i + q) / (len(p) - 1)))
        return P.dab(top & (d < r * P.h), col, **kw)
    b1 = [(9, 7), (17, 0), (15, -4), (27, -8), (25, -12), (42, -23)]
    b2 = [(9, -4), (14, -9), (12.6, -12), (19, -18)]
    b3 = [(24, -9), (23, -15), (28.5, -21)]
    for b in (b1, b2, b3):
        bolt(b, 1.55, "FF9A1A")
    for b in (b1, b2, b3):
        bolt(b, 0.85, "FFF040", mat=1)
    # body
    P.ball((0, -2, 1), (12, 20, 7.6), "Head", "223A7A", p=2.3)
    m = P.on("^Head$")
    P.dab(m, ["A8BCEC", "6A84CC", "223A7A", "1A2A5A", "142048"], by=np.clip((P.Z + 7) / 15, 0, 1))
    # crystals down the back
    for k, (yy, s) in enumerate(((7, 5.6), (0, 7.4), (-7, 6.4), (-14, 4.6))):
        q = np.abs(P.X) / 2.4 + np.abs(P.Y - yy - 0.0 + 0.35 * (P.Z - 6)) / 3.2 + np.abs(P.Z - 6.5) / s
        c = P.put(q < 1, "Head_crystal", "80F0FF")
        P.dab(c & (P.X > 0.4), "3AA8E8")
        P.dab(c & (P.x < 0.55 * P.h), "E8FFFF")
    # yellow V on the head and gills
    P.dab(m & (P.Z > 2) & (np.abs(P.Y - 12 + 0.8 * x) < 0.9 * P.h) & (x > 1.5), "FFF040")
    for k in range(3):
        P.dab(m & (P.Z > 1) & (np.abs(P.Y + 5 + 4 * k - 0.4 * (x - 9)) < 0.7 * P.h) & (x > 6.5) & (x < 11), "80F0FF")
    # horns: two scoops in front, two long bolts swept back over the wings
    P.horn([(8, 13, 0), (11, 20, 0.5), (10, 27, 1.5), (6, 31, 2.5)], [3.6, 3.2, 2.4, 1.0], "Head_scoop", ["1A2A5A", "223A7A", "80F0FF"])
    P.horn([(6.5, 8, 6), (10, 4, 12), (13, -5, 17), (15, -15, 23)], [2.4, 2.1, 1.6, 0.7], "Head_horn", ["C8921A", "FFD83C", "FFFBC0"], band="8A5A10", bands=8)
    # eye turrets
    P.pair((10, 11, 4.6), (3.6, 5.6, 4.6), "Head_socket", "1A2A5A", p=2.4)
    # a grin in front
    P.dab(P.ahead() & P.on("^Head$") & (np.abs(P.Z + 1.2 - 0.018 * P.X ** 2) < 0.6 * P.h) & (x < 9), "0C1024", flat=True)
    # tail
    T1 = [(0, -19, 2), (0, -30, 1), (0, -40, 4), (0, -48, 9)]
    m, t = P.worm(T1, [3.6, 2.6, 2.0, 1.7], ["Tail1_0", "Tail1_1", "Tail1_2"], ["223A7A", "1A2A5A"], over=False)
    P.dab(m & ((t * 9) % 1 < 0.36), "FFF040")
    o = [(-44, 9), (-50, 22), (-56, 17), (-55, 29), (-70, 35), (-63, 21), (-58, 25), (-60, 11), (-53, 14), (-50, 4)]
    inn = inside(np.array(o, float), P.Y, P.Z)
    b = P.put(inn & (x < 1.6 * P.h), "Tail1_2_bolt", "FFF040")
    P.dab(b & (edge(np.array(o, float), P.Y, P.Z) < 1.0 * P.h), "FF9A1A")
    P.crumbs()


def thunder_ray_last(g):
    P = Px(g)
    P.worm([(9.0, 5, 10.4), (11.6, 10, 10.2), (10.4, 16.5, 7.2)], [1.4, 1.9, 1.3], "Head_brow", "FFD83C", both=True)
    F = Fr(P, 0, 0, 0)
    lid(P, F, 6, 9.4, 16, 6.8, "FFD83C")


def phoenix(g):
    # born from the wave that put out its fire: wings of flame that break into foam at the tips
    P = Px(g)
    S = Serp(P, [(9, 12), (4, 5), (-3, -3), (-13, -6), (-23, -2), (-31, 4)], [6.4, 8.2, 9.6, 8.4, 5.6, 3.4], [6.6, 8.6, 10.2, 9.0, 6.2, 3.8], 5, p=2.1)
    m = S.body(["FFF4D8", "FFE0A0", "FFA83C", "FF6A24", "E0401C"])
    S.scales(m & (S.v > -0.30), "F08030", None, 4.8)
    # wings
    def feathers(o, U_, V_, L, n, a0, a1, w, cols, piece, thick=1.7):
        """a wing of n long feathers fanned from a0 to a1 degrees (in the U-V plane)"""
        for k in range(n):
            q = k / (n - 1)
            a = math.radians(a0 + (a1 - a0) * q)
            ln = L * (1 - 0.42 * q ** 1.3)
            d = np.array([math.cos(a), math.sin(a)])
            s = np.array([-d[1], d[0]])
            pts = [d * 0 - s * w * 0.5, d * ln * 0.55 - s * w * 0.62, d * ln * 0.88 - s * w * 0.50, d * ln, d * ln * 0.90 + s * w * 0.40, d * ln * 0.55 + s * w * 0.55, d * 0 + s * w * 0.5]
            P.fin(o, U_, V_, pts, piece, cols, thick=thick, over=False, smooth=False, hard=True)
    U1, V1 = (0.44, -0.12, 0.88), (0.22, -1, -0.10)
    feathers((8.5, 1, 4), U1, V1, 21, 6, -8, 96, 6.4, ["FFF6B8", "FFE070", "FFC83C"], "Fin_wing_L", 1.6)
    feathers((7.5, 0, 3), U1, V1, 32, 6, -4, 92, 7.4, ["FFC83C", "FF9A2C", "FF6A24", "E0401C"], "Fin_wing_L", 1.6)
    feathers((6.5, -1.5, 2.5), U1, V1, 45, 7, 0, 90, 7.6, ["FF6A24", "E0401C", "E0401C", "3CB8F0", "A8F0FF", "FFFFFF"], "Fin_wing_L", 1.6)
    # tail plumes
    T, N = S.dirs(0.97)
    o = S.at(0.96)
    for a, L, xx in ((62, 25, 0), (34, 32, 5), (8, 35, 0), (-20, 31, 5), (-48, 24, 0)):
        d = T * math.cos(math.radians(a)) + N * math.sin(math.radians(a))
        sd = -T * math.sin(math.radians(a)) + N * math.cos(math.radians(a))
        X = np.array([xx / 30.0, 0, 0])
        p = [o - T * 2, o + (d + X * 0.5) * L * 0.45 + sd * 2.2, o + (d + X) * L * 0.8]
        P.worm(p, [2.4, 1.7, 1.4], "Spine1_4_tail", ["E0401C", "FF9A2C", "FFD85A"], both=xx > 0, over=False)
        c = o + (d + X) * L * 0.92
        q = np.stack([P.x if xx else P.X, P.Y, P.Z], -1) - c
        al, ac = q @ d, q @ sd
        r = np.sqrt((al / 1.35) ** 2 + ac ** 2)
        e = P.put((r < 4.8) & (np.abs(q[..., 0]) < 1.0 * P.h), "Spine1_4_tail", "FF6A24")
        P.dab(e & (r < 3.8), "FFE070")
        P.dab(e & (r < 2.7), "3CB8F0")
        P.dab(e & (r < 1.3), "FFFFFF")
    S.crest(lambda t: 6.0 * math.sin(math.pi * min(1, t + 0.08)), "_mane", ["E0401C", "FF9A2C", "FFE070"], 1.8, step=5, bite=0.7, lean=0.9, t0=0.1, t1=0.92)
    F = Fr(P, 12, 17, 4)
    # a ruff of sea foam
    F.frill(-5, -2, lambda t: 14 + 1.5 * t, 0.35, "Head_foam", ["3CB8F0", "A8F0FF", "FFFFFF"], n=8, bite=0.28, span=(0.24, 1.0), thick=2.6)
    rows = [(-7, 6.6, -6, 6.4), (-1, 8.2, -6.6, 8.2), (5, 8.0, -6, 8), (9, 6.4, -5, 6), (12, 4.6, -3.4, 4)]
    L = F.loft(rows, 2.2)
    P.put(L[0], "Head", ["FFE0A0", "FFA83C", "FF7A2C", "E8501C"], by=(F.b - L[2]) / np.maximum(L[3] - L[2], 1e-6))
    # beak
    bk = F.loft([(8, 4.8, -1.4, 4.6), (13, 4.0, -1.4, 4.0), (18, 2.8, -2.2, 2.4), (21, 1.8, -4.4, 0.0), (22, 1.1, -6, -2.6)], 2.2)
    P.put(bk[0], "Head_beak", ["D8901C", "FFC83C", "FFF0A0"], by=(F.b - bk[2]) / np.maximum(bk[3] - bk[2], 1e-6))
    J = F.sub(6, -2, -16)
    lb = J.loft([(1, 4.4, -2.6, -0.2), (7, 3.4, -2.6, -0.2), (11, 2.0, -2.2, -0.4)], 2.2)
    P.put(lb[0], "Head_beak", "D8901C")
    P.put((F.a > 7) & (F.a < 13) & (P.x < 2.8) & (F.b < -0.6) & (F.b > -4), "Head_mouth", "8A1420", over=False)
    P.pair(F.at(2.8, 14.5, 2.4), 0.9, "Head_nostril", "8A4A10")
    # a mask of white round the eyes and the crest
    P.dab(L[0] & (((F.a - 2.5) / 6.4) ** 2 + ((F.b - 0.6) / 5.4) ** 2 < 1) & (P.x > 4), "FFF4D8")
    for x, pts, c in ((0, [(0, 4, 7), (0, 1, 16), (0, -7, 22), (0, -15, 21)], 1), (2.6, [(2.6, 2, 7), (4, -3, 14), (5, -11, 17), (5.6, -18, 14)], 1), (4.6, [(4.6, 0, 5), (7, -6, 9), (8.6, -13, 9.6), (9, -19, 6)], 1)):
        m, t = P.worm(F.pts(*pts), [2.6, 2.3, 1.9, 0.9], "Head_plume", ["E0401C", "FF7A2C", "FFC83C", "FFF6B8"], both=x > 0)
        P.pair(F.at(*pts[-1]), 2.4, "Head_plume", "3CB8F0")
    P.crumbs()


def phoenix_last(g):
    P = Px(g)
    F = Fr(P, 12, 17, 4)
    lid(P, F, -2, 5.0, 8, 2.8, "C02C14")
    P.worm(F.pts((8.0, -3, 5.6), (8.8, 2.5, 5.4), (7.0, 8, 3.2)), [1.2, 1.5, 1.0], "Head_brow", "C02C14", both=True)


def sea_unicorn(g):
    # a hippocamp in moonlight: gold spiral horn, a mane like a breaking wave, pink running into sea blue
    P = Px(g)
    S = Serp(P, [(10, 25), (4, 16), (3, 5), (-2, -4), (-13, -9), (-25, -7), (-35, 1), (-43, 11), (-50, 13)],
             [5.0, 6.4, 9.0, 9.6, 8.6, 6.8, 5.0, 3.6, 2.4], [6.0, 7.4, 9.6, 10, 9, 7, 5.2, 3.8, 2.6], [0.30, 0.44, 0.57, 0.70, 0.84], p=2.1, limb="SpineV1")
    m = S.body(["FFFFFF", "FFF6FF"])
    P.dab(m, ["FFFFFF", "FFF4FF", "FFE0F8", "FFA8E8", "D09CF4", "90B8FF", "78E0FF"], by=S.t)
    sc = m & (S.t > 0.36) & (S.v > -0.40)
    S.scales(sc, "B878D8", "FFFFFF", 4.6)
    S.belly(-0.45, "FFFFFF", "F0C8F0", 4.4, 0.4)
    P.dab(S.mask(0.5) & (S.v < -0.45) & (S.t > 0.45), "D8F8FF")
    rename(P, "SpineV1_0", "Head_neck")
    # tail: a double silk fan, spread sideways as a whale's and upright as a fish's
    T, N = S.dirs(0.98)
    o = S.at(0.95)
    P.fin(o, T, N, [(-2, 0), (2, 6), (8, 17), (13, 21), (13, 12), (20, 10), (14, 3), (17, -6), (10, -6), (8, -15), (2, -6)], "SpineV1_5_tail", ["90B8FF", "78E0FF", "C8F4FF", "FFFFFF"], ray="FF90E0", rays=7, both=False, thick=1.8)
    P.fin(o, (0.85, -0.55, 0.25), (-0.3, -0.8, 0.5), [(-1, -3), (8, -5), (18, -2), (16, 3), (20, 8), (11, 7), (8, 12), (0, 4)], "SpineV1_5_tail", ["90B8FF", "78E0FF", "FFFFFF"], ray="FF90E0", rays=5, thick=1.8)
    S.crest(lambda t: 9 * math.sin(math.pi * np.clip((t - 0.36) / 0.55, 0, 1)) ** 0.7, "_sail", ["FF90E0", "FFC0F0", "FFFFFF"], 1.6, step=5.4, bite=0.40, lean=0.7, t0=0.36, t1=0.92, ray="C870E0")
    # hip fins
    P.fin((8, -3, -5), (0.66, -0.70, -0.25), (0.2, -0.3, -0.9), [(-1, -4), (8, -7), (17, -5), (14, -1), (19, 4), (11, 5), (9, 11), (2, 6)], "Fin_hip_L", ["FF90E0", "90E0FF", "FFFFFF"], ray="B878D8", rays=6, thick=1.7)
    # forelegs, prancing
    for i, (k1, k2, h) in ((1, ((7, 14, 1), (6.6, 20, -5), (6.4, 17, -13))),):
        m, t = P.worm([(5.6, 5, 2), k1, k2, h], [5.0, 3.8, 2.8, 2.4], ["Lure1_0", "Lure1_1"], ["FFF4FF", "FFFFFF", "FFFFFF"], both=True, over=False)
        P.pair((h[0], h[1] + 0.4, h[2] - 2), (3.0, 3.4, 2.3), "Lure1_1", "F2B838", p=2.6)
        P.fin((h[0], h[1] - 1.4, h[2] + 1.5), (0.15, -1, 0.35), (0, 0.3, 1), [(0, -2), (7, -4), (11, 1), (8, 5), (2, 4)], "Lure1_1_fin", ["78E0FF", "FFFFFF"], ray="FF90E0", rays=3, thick=1.5)
    for nm in ("Lure1_0", "Lure1_1", "Lure1_1_fin"):
        rename(P, nm, nm.replace("Lure1", "Lure2"), -1)
    F = Fr(P, 11, 30, -30)
    rows = [(-6, 5.0, -7, 5), (0, 6.4, -8, 6.2), (6, 5.8, -6.6, 5.2), (11, 4.4, -4.8, 3.8), (16, 4.2, -4.6, 3.4), (19.5, 3.4, -3.8, 2.4)]
    L = F.loft(rows, 2.3)
    P.put(L[0], "Head", ["F4D8F4", "FFF8FF", "FFFFFF"], by=(F.b - L[2]) / np.maximum(L[3] - L[2], 1e-6))
    P.dab(L[0] & (F.a > 14.6), "FFC0E8")
    P.dab(g.skin() & L[0] & (F.a > 13.4) & (np.abs(F.b + 2.4) < 0.55 * P.h), "9A3C88", flat=True)
    P.pair(F.at(3.4, 18.0, 0.8), 0.95, "Head_nostril", "9A3C88")
    P.dab(L[0] & (((F.a - 8) / 2.4) ** 2 + ((F.b + 3.2) / 1.5) ** 2 < 1), "FF9ADC")
    P.horn(F.pts((4.4, -2.5, 5), (6.4, -4, 10), (6.0, -4.5, 14)), [2.4, 2.0, 0.7], "Head_ear", ["FFFFFF", "FFFFFF"])
    P.dab(P.on("Head_ear") & (F.a > -2.7) & (F.b > 7), "FF90E0")
    # the horn
    m, t = P.worm(F.pts((0, 3.5, 5), (0, 14, 20), (0, 21, 31)), [3.0, 1.9, 0.6], "Head_horn", ["F2A828", "FFD85A", "FFF6C0"])
    an = np.arctan2(P.X, F.b - F.a)
    P.dab(m & ((t * 7.5 + an / (2 * math.pi)) % 1 < 0.30), "C07818")
    P.ball(F.at(0, 21, 31), 1.5, "Head_horn", "90F4FF", mat=1)
    # the mane: locks that roll like surf
    locks = [((0, 1, 6), (0, -5, 13), (0, -16, 13), (0, -24, 7), "FF90E0"), ((2.6, -2, 5), (5, -9, 9), (7, -18, 6), (8, -25, -1), "90E0FF"),
             ((0, -6, 3), (0, -14, 7), (0, -23, 2), (0, -29, -6), "FFC8F4"), ((4, -5, 2), (7, -12, 2), (9.4, -20, -4), (9, -26, -12), "FF90E0"),
             ((4.6, -8, -3), (8.4, -14, -5), (10.6, -20, -12), (9.6, -24, -20), "C8A0FF"), ((0, -12, -2), (0, -20, -2), (0, -27, -9), (0, -31, -18), "90E0FF")]
    for a, b, c, d, col in locks:
        m, t = P.worm(F.pts(a, b, c, d), [2.8, 3.8, 3.2, 1.2], "Head_mane", col, both=a[0] > 0)
        P.dab(m & (t > 0.86), "FFFFFF")
        P.dab(m & (np.abs(self_off(P, 2)) < 0.22) & (t < 0.86) & (t > 0.1), "FFFFFF" if col != "FFC8F4" else "FF90E0")
    m, t = P.worm(F.pts((1.2, 3, 6), (3.4, 6, 7.4), (4.8, 4, 5.4)), [2.0, 1.8, 0.8], "Head_mane", "FF90E0", both=True)
    # a gold collar with a pearl of light
    c = S.at(0.20)
    f = S.mask(1.3) & (np.abs(S.t - 0.235) < 0.020)
    P.put(f, "Head_collar", "F2B838")
    P.dab(f & (np.abs(S.a % 5 - 2.5) < 1), "FFF0A0")
    q = S.at(0.235, -9.0)
    P.ball(q, 2.6, "Head_pearl", "90F4FF")
    P.crumbs()


def self_off(P, k):
    return P.off[..., k]


def unicorn_last(g):
    P = Px(g)
    F = Fr(P, 11, 30, -30)
    P.worm(F.pts((6.4, -2.6, 4.2), (7.0, 2.4, 6.0), (6.2, 7.6, 4.6)), [0.9, 1.1, 0.8], "Head_lash", "6A2A7A", both=True)


def dragonfish(g):
    # the thing at the end of the dark: a jaw full of needles, a throat like a furnace, its own hot pink lights
    P = Px(g)
    S = Serp(P, [(6, 0), (-3, -5), (-14, -6), (-24, 2), (-32, 11), (-41, 12), (-50, 6), (-57, 8)],
             [7.6, 8.8, 7.8, 6.4, 5.0, 3.8, 2.6, 1.4], [8.6, 10.2, 9.4, 7.6, 5.8, 4.4, 3.0, 1.8], 7, p=2.0)
    m = S.body(["9A54BC", "6A3498", "4C2278", "361658", "260E40"])
    S.scales(m & (S.v > -0.1), "220C3A", None, 4.8)
    # rows of lamps
    f = (S.s % 6.0) - 3
    for v0, r in ((-0.30, 1.9),):
        e = np.hypot(f, S.a - v0 * (math.pi / 4) * (S.W + S.H))
        lamp = m & (S.s > 3) & (S.t < 0.93)
        P.dab(lamp & (e < r + 0.9), "120620")
        P.dab(lamp & (e < r), "FF3C90", mat=1)
    e = np.hypot((S.s % 6.0) - 3, S.a + 0.66 * (math.pi / 4) * (S.W + S.H))
    P.dab(m & (S.t < 0.9) & (e < 1.3), "FFB8DC")
    # ragged fins
    S.crest(lambda t: 13 * math.sin(math.pi * min(1, t * 0.95 + 0.06)) ** 0.7, "_rag", ["32144E", "B02C7C", "FF3C90", "FF7AB4"], 1.4, step=5.2, bite=0.72, lean=0.8, t0=0.05, t1=0.95, ray="6A1C64")
    d = -(S.u + S.H)
    hang = (P.x < 0.7 * P.h) & (S.u < 0) & (d > -1) & (d < 7 * np.sin(np.pi * np.clip((S.t - 0.35) / 0.6, 0, 1)) * (1 - 0.65 * ((S.s / 5.2) % 1))) & (S.t > 0.35) & (S.t < 0.95) & (g.id == 0)
    S.put(hang, "_rag", ["32144E", "B02C7C", "FF3C90", "FF7AB4"], by=np.clip(d / 7, 0, 1))
    T, N = S.dirs(0.985)
    P.fin(S.at(0.965), T, N, [(-3, 0), (2, 5), (7, 15), (8, 7), (17, 12), (12, 3), (20, 0), (11, -3), (14, -11), (6, -6), (4, -12), (0, -4)], "Spine1_6_tail", ["32144E", "B02C7C", "FF3C90", "FF7AB4"], ray="6A1C64", rays=6, both=False, thick=1.7, smooth=False)
    P.fin((7.5, 0, -4), (0.66, -0.70, -0.25), (0.2, -0.3, -0.9), [(-1, -4), (9, -9), (21, -10), (14, -4), (24, 0), (13, 2), (18, 9), (8, 7), (7, 14), (1, 5)], "Fin_side_L", ["32144E", "B02C7C", "FF3C90", "FF7AB4"], ray="6A1C64", rays=6, thick=1.7, smooth=False)
    F = Fr(P, 9, 5, 8)
    up = [(-7, 7.6, -3, 8), (0, 9.4, -3, 11), (6, 9.2, -2.6, 10.6), (12, 7.4, -2.2, 7), (19, 5.8, -1.6, 4.8), (25, 4.4, -1.0, 3.6), (28, 2.4, -0.4, 2)]
    low = [(-7, 7.6, -9.6, -3), (2, 8.6, -10, -3.4), (11, 7.8, -9.4, -3.4), (20, 6.2, -9, -3.4), (27, 4.6, -8.4, -3.2), (30, 2.8, -7.4, -3.6)]
    um, lj, J, _ = jaws(F, up, low, 42, ["4A2070", "32144E", "220C38", "180828"], ["7A3A9C", "4A2070", "32144E"], hinge=(-3, -3), long=(0, 0), gum="FF3C90", deep="5A0A3A", tongue=None)
    P.put((F.a > -2) & (F.a < 6) & (P.x < 5.5) & (F.b < -1) & (J.b > 0), "Head_throat", "FF3C90", over=False, mat=1)
    for x, a, ln in ((3.4, 27, 8), (5.6, 20, 10), (7.2, 13, 6)):
        P.horn(J.pts((x, a + 3, -0.6), (x + 0.4, a + 4.0, ln * 0.5), (x - 0.2, a + 5.0, ln)), [2.1, 1.6, 0.6], "Head_teeth", ["FFC8E0", "FFF4FA", "FFFFFF"], both=x > 0)
    for x, a, ln in ((3.4, 23, 8.5), (6.0, 15, 7)):
        P.horn(F.pts((x, a, 0), (x + 0.3, a + 0.4, -ln * 0.5), (x - 0.2, a + 1.0, -ln)), [2.1, 1.6, 0.6], "Head_teeth", ["FFC8E0", "FFF4FA", "FFFFFF"], both=True)
    # bony crown swept back
    P.horn(F.pts((4.6, 0, 9), (7.4, -8, 15), (9, -18, 18), (9.4, -28, 25)), [2.4, 2.0, 1.5, 0.6], "Head_horn", ["B85C94", "FFC8E0", "FFF0F8"])
    P.horn(F.pts((0, 5, 10), (0, 0, 16), (0, -7, 19), (0, -13, 24)), [2.0, 1.6, 1.1, 0.6], "Head_horn", ["8A2470", "FFC8E0", "FFF0F8"], both=False)
    P.horn(F.pts((8.6, -3, 2), (12, -9, 4), (13.4, -16, 9)), [2.0, 1.5, 0.6], "Head_horn", ["8A2470", "FFC8E0", "FFF0F8"])
    # cheek lamp under the eye
    P.dab(um[0] & (((F.a - 12.5) / 3.0) ** 2 + ((F.b - 0.6) / 1.4) ** 2 < 1), "FFB8DC")
    P.pair(F.at(2.4, 26.4, 2.0), 0.8, "Head_nostril", "120620")
    # chin lure
    m, t = P.worm(J.pts((0, 22, -8), (0, 24, -15), (0, 33, -17), (0, 40, -11)), [1.5, 1.2, 1.1, 1.1], "Lure_stalk", ["32144E", "8A2470"], over=False)
    c = J.at(0, 41, -7.5)
    P.ball(c, 4.8, "Lure_bulb", "FF3C90", mat=1)
    P.put((np.abs(P.x) < 5) & (np.hypot(P.Y - c[1], P.Z - c[2]) < 2.2) & P.on("Lure_bulb"), "Lure_bulb", "FFFFFF")
    P.put((np.hypot(P.X, P.Z - c[2]) < 2.2) & P.on("Lure_bulb"), "Lure_bulb", "FFFFFF")
    for sg in (1,):
        P.worm([(1, c[1], c[2] + 3.6), (3.4, c[1] + 3, c[2] + 7.4), (6.0, c[1] + 2, c[2] + 9)], [0.8, 0.7, 0.6], "Lure_bulb", "FF3C90", both=True, over=False)
    P.crumbs()


def dragonfish_last(g):
    P = Px(g)
    F = Fr(P, 9, 5, 8)
    lid(P, F, 1, 8.4, 11, 4.6, "120620")
    P.worm(F.pts((8.6, -1, 9.4), (9.8, 5, 7.6), (7.8, 11.5, 4.4)), [1.2, 1.6, 1.0], "Head_brow", "FF3C90", both=True)


def bone_shark(g):
    # the last pirate shark: all bones, a coal still burning in its ribs, and it kept the sail
    P = Px(g)
    S = Serp(P, [(6, 3), (-6, 4), (-18, 5), (-30, 5), (-42, 6), (-50, 8)], [10.5, 12.5, 11, 7, 4, 2.4], [11, 12.5, 11, 7.4, 4.4, 2.8], 5, p=2.1)
    B = ["C8BA9C", "E8DEC8", "F6F0E0"]
    # the dark inside
    S.put(S.mask(-2.4) & (S.t < 0.70), "", "3A0E16")
    glow = S.mask(-2.0) & (S.t < 0.42) & (S.v < 0.25) & (S.v > -0.62)
    P.dab(glow, "7A1218")
    c = S.at(0.22, -1.0)
    P.put((np.hypot(P.Y - c[1], P.Z - c[2]) < 6.4) & S.mask(-1.6) & (P.x > 4), "Spine1_1", "FF3030", mat=1)
    # ribs
    w = 6.0
    f = (S.s + 0.45 * np.abs(S.a)) % w
    rib = S.mask(0.4) & ~S.mask(-2.4) & (f < 2.9) & (S.t < 0.66) & (S.v > -0.80) & (S.s > 3)
    S.put(rib, "", B, by=(S.v + 1) / 2)
    P.dab(rib & (f > 1.9), "B8A888")
    # backbone: knuckles with a spike each
    up = S.H * 0.92
    k = (S.s % w) - w * 0.36
    r = np.interp(S.t, [0, 0.4, 1], [4.0, 3.6, 2.4])
    bone = (np.abs(S.e) < 1.5 * P.h) & (np.abs(k / (w * 0.44)) ** 2.4 + np.abs((S.u - np.where(S.t < 0.66, up, S.H * 0.30)) / r) ** 2.4 + (P.x / r) ** 2.4 < 1) & (S.t < 0.985)
    S.put(bone, "", B, by=np.clip((S.u - up + r) / (2 * r), 0, 1))
    thin = (np.abs(S.u - np.where(S.t < 0.66, up, S.H * 0.30)) < r * 0.55) & (P.x < r * 0.55) & (S.t < 0.99) & (np.abs(S.e) < 1.5 * P.h)
    S.put(thin & (g.id == 0), "", "A89878")
    sp = (np.abs(S.e) < 1.5 * P.h) & (P.x < 0.9 * P.h) & (np.abs(k + 0.25 * (S.u - up)) < 1.5) & (S.u > up) & (S.u < up + r + np.interp(S.t, [0, 0.3, 0.7, 1], [2, 5, 6, 2])) & (g.id == 0) & (S.t < 0.95)
    S.put(sp, "", "F6F0E0")
    # tail: long bones with torn cloth between
    T, N = S.dirs(0.97)
    o = S.at(0.97)
    for sg, L in ((1, 24), (-1, 17)):
        P.fin(o, T, N * sg, [(-2, 0), (3, 4), (6, L * 0.62), (11, L), (13, L * 0.80), (10, L * 0.62), (14, L * 0.52), (9, L * 0.36), (12, L * 0.24), (7, 3)], "Spine1_4_cloth", ["2A2430", "2A2430"], ray="D83038", rays=4, both=False, thick=1.5, smooth=False)
        P.worm([o, o + T * 5 + N * sg * L * 0.55, o + T * 12 + N * sg * L * 1.04], [2.2, 1.8, 0.8], "Spine1_4_cloth", ["E8DEC8", "FFFFFF"])
    # arm fins: finger bones with cloth
    U1, V1 = (0.76, -0.60, -0.26), (0.2, -0.5, -0.85)
    P.fin((10, 1, -5), U1, V1, [(-1, -4), (10, -7), (25, -8), (18, -3), (22, 1), (14, 3), (15, 8), (7, 7), (-1, 4)], "Fin_pectoral_L", ["2A2430", "2A2430"], ray="D83038", rays=4, thick=1.5, smooth=False)
    u1, v1 = np.array(U1) / np.linalg.norm(U1), np.array(V1)
    v1 = v1 - (v1 @ u1) * u1
    v1 /= np.linalg.norm(v1)
    for e, rr in (((26, -8), 1.9), ((22, 0.6), 1.5), ((15, 7.6), 1.4)):
        o1 = np.array([9.5, 1, -5.0])
        m, _ = P.worm([o1, o1 + u1 * e[0] * 0.55 + v1 * e[1] * 0.62, o1 + u1 * e[0] + v1 * e[1]], [rr, rr * 0.9, rr * 0.7], "Fin_pectoral_L", ["E8DEC8", "FFFFFF"], both=True)
    rename(P, "Fin_pectoral_L", "Fin_pectoral_R", -1)
    # the sail on its back
    a = S.at(0.24, 11)
    P.worm([(0, a[1], a[2] - 2), (0, a[1] - 5, a[2] + 33)], [2.0, 1.5], "Spine1_1_mast", ["6A4428", "8A5C34"])
    P.worm([(0, a[1] + 7, a[2] + 28), (0, a[1] - 18, a[2] + 24)], 1.3, "Spine1_1_mast", "8A5C34")
    o2 = np.array([(a[1] + 6, a[2] + 27), (a[1] - 17, a[2] + 23), (a[1] - 27, a[2] + 6), (a[1] - 22, a[2] + 8), (a[1] - 20, a[2] + 1), (a[1] - 14, a[2] + 6), (a[1] - 10, a[2] + 0), (a[1] - 5, a[2] + 5), (a[1] + 1, a[2] + 2)])
    sl = inside(o2, P.Y, P.Z) & (P.x < 0.8 * P.h) & (g.id == 0) & (np.hypot(P.Y - a[1] + 13, P.Z - a[2] - 11) > 2.0)
    P.put(sl, "Spine1_1_sail", "2A2430")
    P.dab(sl & (((P.Z - 0.3 * P.Y) / 7.0) % 1 < 0.40), "D83038")
    # skull
    F = Fr(P, 9, 4, 0)
    up_ = [(-6, 10, -3, 10), (2, 12, -3.4, 11.6), (9, 11.4, -3.2, 10.6), (16, 9.0, -2.6, 8.4), (22, 6.4, -1.4, 6.6), (26, 3.6, 0.2, 5)]
    low = [(-5, 10, -11, -4), (5, 10, -11.6, -4.6), (13, 8.2, -10.6, -4.6), (18, 6, -9.4, -4.8), (21, 3.6, -8.4, -5.2)]
    um, lj, J, _ = jaws(F, up_, low, 17, ["D8CCB0", "EEE6D2", "FBF7EC"], ["B8A888", "D8CCB0", "EEE6D2"], hinge=(-3, -4), long=(0, 0), gum="8A2020", deep="2A080C", tongue=None)
    F.teeth(um, 2, 23, 4.6, step=4.4, col="FFFFFF", wide=2.2)
    J.teeth(lj, 4, 22, 4.2, up=True, step=4.4, turn=0.5, col="FFFFFF", wide=2.2)
    # sockets, nose hole, cracks, cheek hollows
    P.dab(um[0] & (((F.a - 7) / 7.0) ** 2 + ((F.b - 3.6) / 6.0) ** 2 < 1) & (P.x > 6), "4A1218")
    P.pair(F.at(3.2, 23.0, 3.8), (1.7, 3.2, 2.0), "Head_nostril", "2A080C")
    P.dab(um[0] & (((F.a + 4.0) / 2.0) ** 2 + ((F.b - 1.5) / 4.0) ** 2 < 1) & (P.x > 6), "8A7A60")
    P.zig(F.pts((8.4, 16.5, 7.6), (6.4, 13.5, 8.6), (6.6, 11.6, 10.4)), 0.62, "Head_crack", "6A5A48", both=True)
    # red bandana with a knot
    bd = F.loft([(-7, 10.6, 4.2, 11.4), (2, 12.7, 5.6, 12.8), (9, 12.0, 7.4, 11.8), (12.5, 10.2, 8.4, 10.4)], 2.3)[0]
    P.put(bd & (F.b > 5.0 + 0.32 * (F.a + 4)), "Head_band", "D83038")
    b = P.on("Head_band")
    P.dab(b & (F.b < 6.8 + 0.32 * (F.a + 4)), "A01C28")
    P.dab(b & (F.b > 8.4) & (np.hypot((F.a % 6) - 3, ((P.X + 3 * ((F.a // 6) % 2)) % 6) - 3) < 1.25), "FFF4E4")
    P.worm(F.pts((10.6, -5, 7), (13.4, -9, 8), (14.6, -15, 5)), [2.4, 2.0, 1.2], "Head_band", ["A01C28", "D83038"], both=True)
    P.worm(F.pts((10.6, -5, 6), (13.0, -9, 3), (13.4, -14, -2)), [2.2, 1.8, 1.1], "Head_band", ["A01C28", "D83038"], both=True)
    P.crumbs()


def bone_last(g):
    P = Px(g)
    F = Fr(P, 9, 4, 0)
    lid(P, F, 2, 8.6, 12, 5.4, "B8A888")
    P.worm(F.pts((11.6, 0, 8.0), (12.2, 7, 7.0), (9.6, 13, 5.0)), [1.3, 1.8, 1.2], "Head_brow", "FBF7EC", both=True)


def skeleton_leviathan(g):
    # it died a thousand years ago and nobody told it: ram horns, open ribs and green ghost fire
    P = Px(g)
    S = Serp(P, [(9, 15), (3, 6), (-3, -5), (-13, -11), (-24, -6), (-33, 1), (-42, -1), (-50, -7), (-58, -5)],
             [4.6, 7.4, 10.4, 10.4, 8.4, 6.0, 4.2, 2.8, 1.6], [5.0, 7.8, 10.8, 10.8, 8.6, 6.2, 4.4, 3.0, 1.8], 7, p=2.0)
    B = ["A89A78", "DCD0B0", "F2EAD0"]
    core = S.mask(-2.6) & (S.t > 0.12) & (S.t < 0.74)
    S.put(core, "", "0E3A2C")
    wav = np.sin(S.s * 0.55 + S.u * 0.5) + np.sin(S.s * 0.23 - S.u * 0.35)
    P.dab(core & (wav > 0.35), "1C7A54")
    P.dab(core & (wav > 1.1), "3CE896")
    w = 7.6
    f = (S.s + 0.35 * np.abs(S.a)) % w
    rib = S.mask(0.3) & ~S.mask(-2.6) & (f < 3.4) & (S.t > 0.10) & (S.t < 0.74) & (S.v > -0.72)
    S.put(rib, "", B, by=np.clip((S.v + 1) / 1.6, 0, 1))
    P.dab(rib & (f > 2.4), "8A7C5E")
    tipr = rib & (S.v < -0.60)
    P.dab(tipr, "FFFFFF")
    # vertebrae along the back
    mid = np.interp(S.t, [0, 0.10, 0.18, 0.66, 0.76, 1], [0.1, 0.3, 0.86, 0.86, 0.2, 0]) * S.H
    r = np.interp(S.t, [0, 0.2, 0.6, 1], [3.6, 4.0, 3.4, 1.6])
    k = (S.s % w) - w * 0.36
    bone = (np.abs(S.e) < 1.5 * P.h) & (np.abs(k / (w * 0.45)) ** 2.4 + np.abs((S.u - mid) / r) ** 2.4 + (P.x / (r * 1.05)) ** 2.4 < 1)
    S.put(bone, "", B, by=np.clip((S.u - mid + r) / (2 * r), 0, 1))
    thin = (np.abs(S.u - mid) < r * 0.55) & (P.x < r * 0.55) & (S.t < 0.995) & (g.id == 0) & (np.abs(S.e) < 1.5 * P.h)
    S.put(thin, "", "8A7C5E")
    wing = (np.abs(S.e) < 1.5 * P.h) & (np.abs(k) < 1.3) & (P.x < r + 2.6) & (np.abs(S.u - mid + 0.4 * (P.x - r)) < 1.3) & ((S.t < 0.12) | (S.t > 0.74)) & (S.t < 0.93) & (g.id == 0)
    S.put(wing, "", "DCD0B0")
    h = np.interp(S.t, [0, 0.2, 0.5, 0.9, 1], [4, 9, 8, 4, 1])
    d = S.u - mid - r
    sp = (np.abs(S.e) < 1.5 * P.h) & (P.x < 0.9 * P.h) & (np.abs(k + 0.45 * d) < np.maximum(2.0 * (1 - d / h), 0.8)) & (d > -1) & (d < h) & (g.id == 0) & (S.t < 0.97)
    S.put(sp, "", B[1:], by=np.clip(d / h, 0, 1))
    # ghost fire: between the spikes and at the end of the tail
    fire = (np.abs(S.e) < 1.5 * P.h) & (P.x < 0.8 * P.h) & (S.u > mid) & (d < h * 0.62 * (0.45 + 0.55 * np.abs(np.sin(S.s * 0.49)))) & (g.id == 0) & (S.t > 0.08) & (S.t < 0.9)
    S.put(fire, "_fire", "3CE896", mat=1)
    T, N = S.dirs(0.985)
    P.fin(S.at(0.965), T, N, [(-3, 0), (1, 5), (4, 18), (7, 8), (14, 19), (12, 7), (24, 9), (13, 2), (23, -4), (11, -3), (13, -13), (5, -5), (1, -9), (-1, -3)], "Spine1_6_fire", ["1C7A54", "3CE896", "C8FFE0"], both=False, thick=2.0, smooth=False)
    # claws of bone
    for e in ((14, -10, -3), (17, -4, -8), (14, 4, -10)):
        o1 = np.array([9.5, -4, -8.0])
        P.worm([o1, o1 + np.array(e) * 0.5 + (1, 1, 0), o1 + np.array(e)], [1.9, 1.5, 0.7], "Fin_hand_L", ["DCD0B0", "FFFFFF"], both=True, over=False)
    P.worm([(8, -3, -3), (10.5, -4, -9)], [2.4, 2.4], "Fin_hand_L", "DCD0B0", both=True, over=False)
    rename(P, "Fin_hand_L", "Fin_hand_R", -1)
    F = Fr(P, 11, 19, 2)
    up = [(-6, 6.8, -3.4, 6.6), (0, 8.6, -4, 9), (6, 8.2, -3.6, 8.6), (10, 6.2, -3.2, 5.4), (16, 5.2, -3.2, 3.8), (21, 4.6, -3, 3.8), (23.5, 3.0, -2, 2.4)]
    low = [(-5, 6.4, -8.6, -4), (4, 6.4, -8.4, -4.2), (12, 5.0, -7.4, -4.2), (18, 4.2, -7, -4.2), (21, 2.8, -6.4, -4.6)]
    um, lj, J, _ = jaws(F, up, low, 28, ["C8BA94", "E6DCBE", "F6F0DC"], ["A89A78", "C8BA94", "E6DCBE"], a=(3, 22), long=(4.0, 3.4), step=4.0, tooth="FFFFFF", gum="5A4C38", deep="0E3A2C", tongue=None)
    P.put((F.a > -2) & (F.a < 6) & (P.x < 4) & (np.abs(F.b + 5.4) < 1.5), "Head_ghost", "3CE896", over=False, mat=1)
    P.dab(um[0] & (((F.a - 4.6) / 6.0) ** 2 + ((F.b - 3.0) / 5.2) ** 2 < 1) & (P.x > 4), "3A3024")
    P.pair(F.at(2.6, 20.6, 3.0), (1.4, 2.4, 1.6), "Head_nostril", "2A2018")
    P.dab(um[0] & (np.abs(F.a - 13 - 0.6 * (F.b - 2)) < 0.8) & (F.b > 0) & (P.x > 3), "A89A78")
    P.zig(F.pts((5.8, 4, 9), (4.2, 7, 7.6), (5.0, 9.4, 5.8)), 0.6, "Head_crack", "6A5C44", both=True)
    # ram horns that curl right round
    pts = [(6 + 9.5 * t, -2.0 - 9.6 * math.sin(t * 5.6), 3.0 + 10.0 * math.cos(t * 5.6)) for t in np.linspace(0, 1, 12)]
    P.horn(F.pts(*pts), [3.2, 3.2, 2.8, 2.2, 1.6, 0.8], "Head_horn", ["B09870", "D0BC90", "F4E8C8"], band="6E5C3E", bands=10)
    # a mane of ghost fire
    m = F.frill(-4, 1, lambda t: 19 - 8 * t, 0.75, "Head_flame", ["1C7A54", "3CE896", "C8FFE0"], n=9, bite=0.55, span=(0, 0.34), thick=2.4)
    P.crumbs()


def skeleton_last(g):
    P = Px(g)
    F = Fr(P, 11, 19, 2)
    lid(P, F, 0, 7.4, 9, 4.0, "A89A78")
    P.worm(F.pts((8.4, -1.4, 7.6), (9.0, 5, 6.4), (6.8, 10.4, 3.8)), [1.1, 1.6, 1.1], "Head_brow", "F6F0DC", both=True)


def thunder_drake(g):
    # born in a thunderhead: huge bat wings with bones of lightning, horns like bolts, claws that spark
    P = Px(g)
    S = Serp(P, [(9, 15), (4, 7), (-2, -2), (-11, -6), (-21, -3), (-30, 3), (-39, 3), (-47, -3)],
             [5.4, 7.2, 9.6, 9.0, 7.0, 5.0, 3.4, 1.8], [5.8, 7.8, 10.2, 9.4, 7.2, 5.2, 3.6, 2.0], 6, p=2.2)
    m = S.body(["C0DCFF", "5A74C8", "34429A", "283478", "1E2660"])
    S.scales(m & (S.v > -0.35) & (S.v < 0.5), "20296A", "4658B8", 4.4)
    S.belly(-0.42, "D8ECFF", "88B0F0", 4.0, 0.6)
    # one long bolt down each side
    z = np.interp((S.s / 6) % 2, [0, 1, 1.02, 2], [-3.2, 3.0, 3.0, -3.2])
    P.dab(m & (np.abs(S.a - z) < 1.5 * P.h) & (S.t > 0.1) & (S.t < 0.9) & (S.v > -0.35), "FF9A1A")
    P.dab(m & (np.abs(S.a - z) < 0.85 * P.h) & (S.t > 0.1) & (S.t < 0.9) & (S.v > -0.35), "FFE83C")
    # storm crystals on the back
    S.crest(lambda t: 9.5 * math.sin(math.pi * min(1, t * 0.95 + 0.10)) ** 0.8, "_crystal", ["3A6CD0", "78C8FF", "F0FCFF"], 2.4, step=6.2, bite=0.95, lean=0.6, t0=0.06, t1=0.94)
    # the wings
    U1, V1 = (0.46, -0.10, 0.90), (0.34, -1, -0.10)
    o = (6.5, 2, 5)
    wing = [(0, -4), (12, -8), (24, -9), (40, -4), (35, 2), (37, 10), (29, 12), (30, 21), (21, 20), (19, 29), (12, 23), (6, 25), (2, 12)]
    P.fin(o, U1, V1, wing, "Fin_wing_L", ["1E2660", "34429A", "4C78D8", "78C8FF"], thick=1.6, smooth=False)
    u = np.array(U1) / np.linalg.norm(U1)
    v = np.array(V1) - (np.array(V1) @ u) * u
    v /= np.linalg.norm(v)
    at = lambda a, b: np.array(o) + u * a + v * b  # noqa: E731
    P.zig([at(0, -3), at(12, -8), at(24, -9), at(41, -4)], [2.8, 2.6, 2.3, 1.2], "Fin_wing_L", "FFD83C", both=True)
    for e in ((37, 10), (19, 29), (6, 25)):
        a, b = np.array([23, -8.5]) * (1 if e[0] > 10 else 0.4), np.array(e, float)
        q = [a, a + (b - a) * 0.36 + (1.6, 0.6), a + (b - a) * 0.42 - (1.4, 0.8), a + (b - a) * 0.78 + (1.0, 0.2), b]
        P.zig([at(*w) for w in q], [2.4, 2.2, 2.2, 2.0, 1.6], "Fin_wing_L", "FFE83C", both=True)
    P.horn([at(24, -9), at(28, -15), at(33, -17)], [2.0, 1.5, 0.6], "Fin_wing_L", "FFFBD0")
    rename(P, "Fin_wing_L", "Fin_wing_R", -1)
    # forelegs with claws
    P.worm([(8, 1, -4), (12, 0, -10), (11.5, 7, -15)], [4.0, 3.0, 2.4], "Claw_leg", ["34429A", "283478"], both=True, over=False)
    for dx in (-2.6, 0.2, 3.0):
        P.worm([(11.5 + dx * 0.6, 7, -15), (11.5 + dx, 11, -15.4), (11.6 + dx * 1.1, 13, -18.4)], [1.5, 1.3, 0.7], "Claw_leg", "FFE83C", both=True, over=False)
    # a bolt for a tail
    e = S.at(0.97)
    o2 = np.array([(0, 2), (-7, 9), (-9, 6), (-13, 14), (-27, 17), (-20, 7), (-16, 9), (-15, 1), (-9, 2), (-3, -3)], float) + (e[1], e[2])
    b = P.put(inside(o2, P.Y, P.Z) & (P.x < 1.6 * P.h), "Spine1_5_bolt", "FFE83C")
    P.dab(b & (edge(o2, P.Y, P.Z) < 1.1 * P.h), "FF9A1A")
    F = Fr(P, 11, 19, 2)
    up = [(-7, 6.4, -4, 6.6), (0, 8.2, -4, 8.4), (6, 7.6, -3.6, 7.6), (11, 5.8, -3.4, 4.8), (17, 4.8, -3.2, 3.2), (22, 3.8, -3.0, 2.8), (25, 2.0, -2.8, 1.0)]
    low = [(-6, 6.0, -8.6, -4), (4, 6.2, -8.6, -4), (12, 4.8, -7.2, -3.8), (18, 3.6, -6.4, -3.8), (22, 2.2, -5.6, -4)]
    um, lj, J, _ = jaws(F, up, low, 24, ["4658B8", "34429A", "283478", "1E2660"], ["D8ECFF", "88B0F0", "5A74C8"], a=(4, 22), long=(3.6, 3.0), step=4.0, tongue="78C8FF")
    P.dab(um[0] & (F.b > 1.4) & (P.x < 1.6) & (F.a > 8), "FFE83C")
    P.dab(um[0] & (np.abs(F.b - um[2] - 0.8) < 0.9) & (F.a > 7), "20296A")
    P.pair(F.at(2.4, 23.0, 1.8), 0.8, "Head_nostril", INK)
    # a ball of sparks in its mouth
    P.ball(J.at(0, 13, 4.0), 2.8, "Head_spark", "9AF0FF", mat=1, over=False)
    # bolt horns
    P.zig(F.pts((5, -1, 7), (8.4, -8, 12), (7.4, -9.6, 14.6), (11, -17, 19), (10, -18.6, 21.6), (13, -26, 27)), [2.7, 2.5, 2.4, 1.9, 1.8, 0.6], "Head_horn", "FFE83C", both=True)
    m = P.on("Head_horn")
    P.dab(m & (F.a > -5), "FF9A1A")
    P.dab(m & (F.a < -21), "FFFBD0")
    P.zig(F.pts((7.8, -2, 0), (11, -8, 1), (10.4, -9, 3), (13.4, -15, 5)), [2.0, 1.7, 1.6, 0.6], "Head_horn", "78C8FF", both=True)
    P.horn(F.pts((0, 17, 3), (0, 19.5, 7), (0, 18.5, 11)), [1.9, 1.4, 0.6], "Head_horn", ["78C8FF", "F0FCFF"], both=False)
    P.horn(F.pts((6.4, 0, -6), (8.8, -5, -9), (9, -11, -9)), [1.8, 1.4, 0.6], "Head_horn", ["78C8FF", "F0FCFF"])
    P.crumbs()


def drake_last(g):
    P = Px(g)
    F = Fr(P, 11, 19, 2)
    lid(P, F, 0, 7.2, 10, 3.6, "1E2660")
    P.worm(F.pts((8.0, -2, 7.8), (9.0, 4.6, 6.2), (6.6, 11, 3.4)), [1.4, 1.9, 1.1], "Head_brow", "1E2660", both=True)


def atlantean(g):
    # guard of the sunken city: marble scales, a gold helmet with a teal brush, a trident at the end of its tail
    P = Px(g)
    S = Serp(P, [(8, 24), (1, 17), (0, 6), (3, -5), (-3, -15), (-15, -17), (-26, -9), (-36, -4), (-46, -7)],
             [6.2, 7.6, 9.6, 10.6, 9.8, 8.0, 6.0, 4.2, 2.8], [6.4, 7.8, 9.8, 10.8, 10.0, 8.2, 6.2, 4.4, 3.0], 7, p=2.3)
    m = S.body(["D8E8E4", "EFEBDF", "F6F2E6", "E8E2D0", "D6CEB8"])
    S.scales(m & (S.v > -0.40), "C8BEA0", None, 5.4)
    S.belly(-0.42, "48C8C8", "1E8A98", 4.4, 0.6, "9AF0E8")
    # golden armour: a breastplate and rings with a wave line
    br = S.mask(1.6) & (S.t > 0.16) & (S.t < 0.30)
    S.put(br, "_gold", "FFCC50")
    P.dab(br & ((S.t < 0.172) | (S.t > 0.288)), "B8821E")
    wave = np.abs((S.a + 40) % 6.0 - 3.0) - 1.5 + (S.t - 0.23) * 60
    P.dab(br & (np.abs(wave) < 0.75), "28AAB4")
    for tt in (0.48, 0.64, 0.80):
        b = S.mask(1.3) & (np.abs(S.t - tt) < 0.020)
        S.put(b, "_gold", "FFCC50")
        P.dab(b & (S.t > tt + 0.008), "B8821E")
    S.crest(lambda t: 9 * math.sin(math.pi * np.clip((t - 0.12) / 0.84, 0, 1)) ** 0.7, "_sail", ["1E8A98", "28AAB4", "7AE8E0"], 1.5, step=6.0, bite=0.36, lean=0.6, t0=0.12, t1=0.95, ray="FFCC50")
    # winglike fins with gold ribs
    P.fin((9, 0, 4), (0.74, -0.30, 0.60), (0.1, -0.9, -0.3), [(0, -4), (12, -7), (28, -10), (24, -2), (27, 4), (19, 6), (20, 14), (12, 13), (9, 19), (2, 9)], "Fin_wing_L", ["1E8A98", "28AAB4", "9AF0E8"], rim="FFCC50", thick=1.8, smooth=False)
    # trident
    T, N = S.dirs(0.985)
    e = S.at(0.99)
    nm = "Spine1_6_trident"
    T, N = np.array([0, -0.98, -0.17]), np.array([0, -0.17, 0.98])
    P.worm([e, e + T * 11], [2.8, 2.4], nm, "FFCC50")
    P.ball(e + T * 4, 3.8, nm, "E0A030")
    P.worm([e + T * 10 - N * 10, e + T * 10 + N * 10], 2.0, nm, "E0A030")
    for b, L in ((-9.6, 25), (0, 31), (9.6, 25)):
        P.worm([e + T * 10 + N * b, e + T * L + N * b], [1.9, 1.7], nm, ["FFCC50", "FFE48A"])
        tip = e + T * L + N * b
        q = P.q - tip
        al, ac = q @ T, q @ N
        P.put((P.x < 1.5 * P.h) & (al > -4.5) & (al < 5) & (np.abs(ac) < 0.9 + 0.50 * (5 - al) * (al > -4.5)), nm, "FFF4C0")
    F = Fr(P, 10, 29, -2)
    up = [(-6, 6.8, -5, 6.6), (0, 8.0, -5, 8), (6, 7.6, -4.4, 7.6), (10, 6.2, -4, 5), (15, 5.6, -3.8, 3.8), (19.5, 5.0, -3.4, 3.8), (22, 3.4, -2.6, 2.2)]
    low = [(-5, 6.2, -9, -5), (4, 6.4, -9, -4.4), (12, 5.0, -7.8, -4), (17, 4.2, -7.2, -4), (19.5, 2.8, -6.2, -4.4)]
    um, lj, J, _ = jaws(F, up, low, 12, ["E8E2D0", "F6F2E6", "FFFFFF"], ["9AF0E8", "D8E8E4", "EFEBDF"], a=(9, 20), long=(3.0, 2.2), step=4.2, tongue="F0607A")
    # helmet: dome, nose guard, cheek plates
    h = F.loft([(-8, 7.8, -7, 8.0), (0, 9.4, -7, 9.6), (6, 9.0, -6, 9.2), (9.6, 7.6, -5, 7.0)], 2.4)[0]
    eye_ = (((F.a - 5.6) / 6.6) ** 2 + ((F.b - 1.6) / 4.6) ** 2 < 1)
    he = P.put(h & ~eye_ & ~((F.a > 7) & (F.b < 3)), "Head_helm", "FFCC50")
    P.dab(he & (((F.a - 5.6) / 8.2) ** 2 + ((F.b - 1.6) / 6.2) ** 2 < 1), "FFF0A8")
    P.dab(he & (F.a < -6), "B8821E")
    P.dab(he & (np.abs(F.b + 0.4 * F.a - 8.5) < 0.7) & (P.x > 2), "D89A28")
    P.put((P.x < 1.7) & (F.a > 6) & (F.a < 17) & (F.b < 9.2 - 0.52 * (F.a - 6)) & (F.b > 2.5), "Head_helm", "FFCC50", over=False)
    P.dab(um[0] & (P.x < 1.6) & (F.b > 2) & (F.a < 17), "FFCC50")
    P.horn(F.pts((8.6, 6, -4), (9.0, 9, -8), (7.4, 11, -12)), [2.6, 2.2, 0.8], "Head_helm", ["FFCC50", "E0A030"])
    # the brush
    r = np.hypot(F.a + 1, F.b + 1)
    an = np.arctan2(F.b + 1, F.a + 1)
    cr = (P.x < 2.0) & (r > 9.4) & (r < 19.5 - 1.6 * np.cos(an * 14)) & (an > 0.55) | (P.x < 2.0) & (r > 9.4) & (r < 17) & (an < -2.6)
    cr = P.put(cr & (g.id == 0), "Head_crestbrush", ["1E8A98", "28AAB4", "7AE8E0"], by=np.clip((r - 9.4) / 10, 0, 1))
    P.dab(cr & (r < 11.2), "E0A030")
    P.dab(cr & ((an * 7) % 1 < 0.30) & (r > 11.2), "156878")
    # three points on the brow
    P.horn(F.pts((4.4, 7, 7.4), (8.6, 8, 12), (9.6, 9, 18)), [1.8, 1.6, 0.6], "Head_horn", ["E0A030", "FFCC50", "FFF4C0"])
    P.ball(F.at(0, 9.6, 6.6), 2.4, "Head_jewel", "40F0F0", mat=1)
    P.pair(F.at(3.0, 20.8, 3.0), 0.95, "Head_nostril", INK)
    # a curled beard
    for x, a, l_ in ((0, 15, 11), (3.4, 12, 9), (5.6, 7, 6.5)):
        P.worm(J.pts((x, a, -5), (x + 0.6, a - 1.5, -5 - l_ * 0.6), (x, a - 0.2, -5 - l_)), [2.3, 2.1, 1.2], "Head_beard", ["D8E8E4", "FFFFFF"], both=x > 0, over=False)
    b = P.on("Head_beard")
    P.dab(b & (((J.b + J.a * 0.5) / 3.4) % 1 < 0.28), "A8C4C4")
    P.crumbs()


def atlantean_last(g):
    P = Px(g)
    F = Fr(P, 10, 29, -2)
    lid(P, F, 0, 6.6, 10, 3.6, "D89A28")
    P.worm(F.pts((8.8, -1.4, 6.8), (9.4, 5, 5.8), (7.2, 11, 3.4)), [1.1, 1.5, 1.0], "Head_brow", "FFF0A8", both=True)


def antimatter(g):
    # matter turned inside out: black where it should be white, white where it should be black, magenta where the two meet
    P = Px(g)
    S = Serp(P, [(9, 11), (2, 3), (-7, -5), (-17, -4), (-25, 5), (-34, 9), (-43, 3), (-51, -3), (-58, -2)],
             [6.6, 8.6, 10.2, 9.2, 7.6, 6.0, 4.4, 2.8, 1.4], [6.8, 9.0, 10.6, 9.4, 7.8, 6.2, 4.6, 3.0, 1.6], 7, p=1.35)
    m = S.mask()
    S.put(m, "", "14121C")
    zz = np.abs(((S.s / 9.0) % 1) * 2 - 1) * 7.0 - 3.6
    low_ = S.a < zz
    P.dab(m & low_, "F5F5FF")
    P.dab(m & low_ & (S.a < zz - 7) & ((S.s / 5) % 1 < 0.28), "A8A8C4")
    P.dab(m & ~low_ & (S.a > zz + 5) & (((S.s - 0.8 * S.a) / 6) % 1 < 0.24), "38324E")
    seam = m & (np.abs(S.a - zz) < 1.1 * P.h)
    P.dab(seam, "FF32C8")
    # blades on the back, black and white in turn
    m2, r = S.crest(lambda t: 13 * math.sin(math.pi * min(1, t * 0.95 + 0.10)) ** 0.8, "_shard", ["14121C", "14121C"], 2.2, step=8.0, bite=1.0, lean=0.55, t0=0.05, t1=0.95)
    odd = np.floor((S.s + 0.55 * np.maximum(S.u - S.H, 0)) / 8.0) % 2 == 1
    P.dab(m2 & odd, "F5F5FF")
    P.dab(m2 & (r > 0.66), "FF32C8")
    # wings: five loose blades each, no skin between them
    U1, V1 = np.array((0.46, -0.06, 0.90)), np.array((0.30, -1, -0.05))
    u = U1 / np.linalg.norm(U1)
    v = V1 - (V1 @ u) * u
    v /= np.linalg.norm(v)
    o = np.array([6.5, -1, 4.0])
    for i, (a, L, w) in enumerate(((-14, 41, 4.6), (12, 40, 5.0), (36, 36, 5.0), (60, 30, 4.6))):
        d = math.radians(a)
        c, s = math.cos(d), math.sin(d)
        pts = [(x * c - y * s, x * s + y * c) for x, y in ((3, -0.8), (L * 0.34, -w), (L, 0), (L * 0.34, w * 0.8), (3, 0.8))]
        dark = i % 2 == 0
        mm, _ = P.fin(o, u, v, pts, "Fin_wing_L", "14121C" if dark else "F5F5FF", thick=2.0, smooth=False, rim="FF32C8" if dark else "9A98B8", rimw=1.0, skip=0.3)
        q3 = np.stack([P.x, P.Y, P.Z], -1) - o
        ax = q3 @ (u * c + v * s)
        ay = q3 @ (-u * s + v * c)
        P.dab(mm & (ay > 0.3) & (ax > 4) & (ay < w * 0.55 * (1 - ax / L)), "2E2A40" if dark else "FFFFFF")
    P.pair((7.5, -1, 5), (3.6, 4.4, 3.6), "Fin_wing_L", "2E2A40")
    rename(P, "Fin_wing_L", "Fin_wing_R", -1)
    # the tail breaks into blocks
    e = S.at(0.985)
    T, N = S.dirs(0.985)
    for i, (a, b, s, c) in enumerate(((2, 1, 6.0, "F5F5FF"), (6.5, -2.4, 5.6, "14121C"), (6.5, 4.4, 5.0, "FF32C8"), (11, 1.0, 5.6, "F5F5FF"), (13.5, -4.0, 4.4, "FF32C8"), (14, 5.4, 4.4, "14121C"), (16.5, 0.6, 4.0, "14121C"), (18, 7.4, 3.6, "F5F5FF"), (19.5, -1.4, 3.0, "FF32C8"))):
        p = e + T * a + N * b
        P.put((P.x < s / 2) & (np.abs(P.Y - p[1]) < s / 2) & (np.abs(P.Z - p[2]) < s / 2), "Spine1_6_blocks", c)
    F = Fr(P, 11, 15, 2)
    up = [(-7, 6.6, -4, 7), (0, 8.8, -4, 9.6), (6, 8.2, -3.6, 8.8), (10, 6.6, -3.4, 5.6), (17, 5.6, -3.2, 4.0), (23, 3.6, -2.8, 2.8), (26, 1.6, -2.6, 0.6)]
    low = [(-6, 6.4, -9.4, -4), (3, 6.8, -10, -4), (11, 5.6, -8.8, -3.8), (18, 4.2, -7.4, -3.8), (24, 2.0, -5.8, -4)]
    um, lj, J, _ = jaws(F, up, low, 24, ["14121C", "14121C"], ["C8C8DC", "F5F5FF"], a=(4, 23), long=(4.2, 3.6), step=4.4, p=1.6, gum="FF32C8", deep="FF32C8", tongue=None, tooth="FFFFFF")
    P.dab(P.on("Head_throat"), "FF32C8", mat=1)
    P.dab(um[0] & (F.b > 4.6 - 0.10 * F.a) & (P.x < 5.6) & (F.a > -7), "F5F5FF")
    P.dab(um[0] & (P.x < 1.4) & (F.b > 0), "FF32C8")
    P.dab(um[0] & (np.abs(F.b - um[2] - 0.8) < 0.8) & (F.a > 6), "F5F5FF")
    P.dab(lj[0] & (np.abs(J.a - 6 - 0.8 * (J.b + 4)) < 1.5), "14121C")
    # straight horns, black outside, white inside
    P.horn(F.pts((5.2, -2, 7), (8.6, -14, 15), (12, -27, 24)), [3.2, 2.4, 0.6], "Head_horn", "14121C")
    P.dab(P.on("Head_horn") & (F.a < -17), "FF32C8")
    P.horn(F.pts((2.4, 0, 9), (3.6, -9, 18), (4.6, -17, 28)), [2.6, 1.9, 0.6], "Head_horn", "F5F5FF")
    P.horn(F.pts((8, -3, 1), (13, -11, 3), (17, -20, 7)), [2.6, 1.9, 0.6], "Head_horn", "F5F5FF")
    P.horn(F.pts((6.6, 0, -7), (9.6, -8, -10), (12, -16, -11)), [2.2, 1.6, 0.6], "Head_horn", "14121C")
    P.pair(F.at(2.2, 23, 2.2), 0.8, "Head_nostril", "FF32C8")
    P.crumbs()


def antimatter_last(g):
    P = Px(g)
    F = Fr(P, 11, 15, 2)
    lid(P, F, 0, 7.6, 10, 3.6, "14121C")
    P.worm(F.pts((8.6, -2, 8.4), (9.4, 5, 6.4), (6.8, 11.6, 3.4)), [1.2, 1.7, 1.0], "Head_brow", "FF32C8", both=True)


SMOOTH = {"scales": 0, "grain": 0, "dither": 0.3, "rays": 0}


TWEAKS = {
    "Leviathan": {"res": 66, "blank": box(-62, 38, -22, 44, 26), "paint": leviathan, "last": leviathan_brow, "tones": CLEAN,
                  "eye": eye(side_eyes(_fr(12, 17, 4), 4.5, 3.2, 8.5), 3.85, iris="18E8DC", pupil="08202A", lid=0.4)},
    "Koi Dragon": {"res": 66, "blank": box(-62, 36, -22, 36, 27), "paint": koi_dragon, "last": koi_brow, "tones": CLEAN,
                   "eye": eye(side_eyes(_fr(14, 8, 0), 6, 2.8, 8), 3.85, iris="F2AE28", lid=0.2)},
    "Galaxy Serpent": {"res": 66, "blank": box(-62, 36, -24, 50, 24), "paint": galaxy_serpent, "last": galaxy_brow, "tones": CLEAN,
                       "eye": eye(side_eyes(_fr(9, 29, -4), 4, 2.4, 8), 3.85, iris="38B8F8", lid=0.35)},
    "Hydra Serpent": {"res": 58, "tris": 13000, "blank": box(-66, 36, -28, 56, 34), "paint": hydra, "last": hydra_brow, "tones": CLEAN,
                      "eye": eye(side_eyes(_fr(5, 31, 2), 4.5, 2.6, 8) + [((s * x * U, 15.4 * U, 17.4 * U), 0.15, (s * k, 0, 0)) for s in (1, -1) for x, k in ((25.0, 1), (12.6, -1))], 3.7, iris="F2D82C", lid=0.45)},
    "Jade Leviathan": {"res": 66, "blank": box(-70, 38, -26, 38, 26), "paint": jade_leviathan, "last": jade_brow, "tones": CLEAN,
                       "eye": eye(side_eyes(_fr(14, 11, 0), 6, 2.8, 8.4), 3.85, iris="F2B838", lid=0.2)},
    "Celestial Dragon": {"res": 66, "blank": box(-74, 38, -22, 44, 30), "paint": celestial_dragon, "last": celestial_brow, "tones": CLEAN,
                         "eye": eye(side_eyes(_fr(14, 9, 0), 5.5, 2.6, 8), 3.85, iris="FFD050", lid=0.3)},
    "Solar Leviathan": {"res": 66, "blank": box(-74, 36, -28, 44, 31), "paint": solar_leviathan, "last": solar_brow, "tones": CLEAN,
                        "eye": eye(side_eyes(_fr(13, 13, 0), 5.5, 2.8, 9), 3.85, iris="FF5A18", white="FFF6C0", lid=0.45)},
    "Dream Eater Leviathan": {"res": 66, "blank": box(-68, 50, -24, 42, 28), "paint": dream_eater, "last": dream_eater_last, "tones": CLEAN,
                              "eye": eye(side_eyes(_fr(13, 12, 0), 5, 2.0, 9), 3.85, iris="FF5AD8", lid=0.45)},
    "Fever Dream Dragon": {"res": 66, "blank": box(-72, 46, -24, 44, 28), "paint": fever_dragon, "last": fever_last, "tones": CLEAN,
                           "eye": eye(side_eyes(_fr(13, 13, 4), 5, 3.2, 8.4), 3.85, iris="FF4088", pupil="2A0A50")},
    "Kraken": {"res": 56, "tris": 15000, "blank": fbox(46, -36, 24, -22, 52), "paint": kraken, "last": kraken_last, "tones": CLEAN,
               "eye": eye(front_eyes(8.2, 13, 8.2), 3.85, iris="F2C81E", lid=0.35)},
    "Storm Kraken": {"res": 56, "tris": 15000, "blank": fbox(42, -32, 24, -28, 54), "paint": storm_kraken, "last": storm_last, "tones": CLEAN,
                     "eye": eye([((0, 12 * U, 8 * U), 0.3, (0, 1, 0))], 5.6, iris="30C8F8", lid=0.25)},
    "Star Kraken": {"res": 58, "tris": 14000, "blank": fbox(47, -26, 24, -24, 53), "paint": star_kraken, "last": star_last, "tones": CLEAN,
                    "eye": eye(front_eyes(7.8, 10, 20.4), 3.85, iris="FF58E0")},
    "Mirror Kraken": {"res": 58, "tris": 14000, "blank": fbox(44, -32, 24, -24, 54), "paint": mirror_kraken, "last": mirror_last, "tones": {"scales": 0, "grain": 0, "dither": 0.2, "rays": 0},
                      "eye": eye(front_eyes(7.0, 13, 10), 3.85, iris="58B8F0", lid=0.2)},
    "Galaxy Whale": {"res": 64, "tris": 13000, "blank": box(-62, 32, -22, 32, 42), "paint": galaxy_whale, "last": galaxy_whale_last, "tones": CLEAN,
                     "eye": eye(side_eyes(_fr(14, 0, 0), 14, 1.8, 14), 3.85, iris="FF64DC", pupil="120A38")},
    "Thousand-Eye Angler": {"res": 60, "blank": box(-54, 44, -24, 38, 32), "paint": thousand_eye, "last": thousand_eye_last, "tones": CLEAN,
                            "eye": eye(side_eyes(_fr(6, 0, 0), 8, 7.4, 16), 4.85, iris="FFC828")},
    "Coral Golem": {"res": 52, "tris": 14000, "blank": box(-60, 30, -26, 50, 40), "paint": coral_golem, "last": coral_last, "tones": CLEAN,
                    "eye": eye([((s * 5.2 * U, 22 * U, 12.2 * U), 0.15, (0, 1, 0)) for s in (1, -1)], 2.9, iris="18D8C0")},
    "Thunder Ray": {"res": 72, "blank": ("top", (-48 * U, -70 * U, -12 * U), (48 * U, 34 * U, 34 * U)), "paint": thunder_ray, "last": thunder_ray_last, "tones": CLEAN,
                    "eye": eye(side_eyes(_fr(0, 0, 0), 11.4, 4.8, 13), 2.9, iris="38C8F8", pupil="0C1024")},
    "Tidal Phoenix Fish": {"res": 64, "tris": 13000, "blank": box(-68, 38, -26, 46, 36), "paint": phoenix, "last": phoenix_last, "tones": CLEAN,
                           "eye": eye(side_eyes(_fr(12, 17, 4), 2.8, 0.8, 8), 3.7, iris="3CB8F0")},
    "Sea Unicorn": {"res": 66, "blank": box(-72, 48, -26, 66, 26), "paint": sea_unicorn, "last": unicorn_last, "tones": CLEAN,
                    "eye": eye(side_eyes(_fr(11, 30, -30), 3.0, 0.6, 6), 3.85, iris="C060F0", pupil="2A1040")},
    "Abyssal Dragonfish": {"res": 66, "blank": box(-78, 52, -44, 36, 30), "paint": dragonfish, "last": dragonfish_last, "tones": CLEAN,
                           "eye": eye(side_eyes(_fr(9, 5, 8), 5.6, 3.6, 9), 3.2, iris="FF3C90", white="FFF0F8")},
    "Bone Shark": {"res": 64, "blank": box(-66, 38, -24, 54, 34), "paint": bone_shark, "last": bone_last, "tones": CLEAN,
                   "eye": eye(side_eyes(_fr(9, 4, 0), 7, 3.4, 11), 3.2, iris="FF3030", white="FFF0D0")},
    "Skeleton Leviathan": {"res": 66, "blank": box(-82, 38, -26, 42, 28), "paint": skeleton_leviathan, "last": skeleton_last, "tones": CLEAN,
                           "eye": eye(side_eyes(_fr(11, 19, 2), 4.4, 2.6, 8), 3.2, iris="3CE896", white="E8FFF0")},
    "Thunder Drake": {"res": 66, "blank": box(-78, 38, -24, 50, 34), "paint": thunder_drake, "last": drake_last, "tones": CLEAN,
                      "eye": eye(side_eyes(_fr(11, 19, 2), 4.6, 2.2, 8), 3.7, iris="FFC81E", pupil="0C1024")},
    "Atlantean Sea Dragon": {"res": 66, "blank": box(-78, 36, -30, 52, 32), "paint": atlantean, "last": atlantean_last, "tones": CLEAN,
                             "eye": eye(side_eyes(_fr(10, 29, -2), 5.4, 1.6, 7.6), 3.7, iris="18B8C8")},
    "Antimatter Dragon": {"res": 66, "blank": box(-82, 40, -24, 48, 36), "paint": antimatter, "last": antimatter_last, "tones": SMOOTH,
                          "eye": eye(side_eyes(_fr(11, 15, 2), 5, 2.8, 8), 3.7, iris="FF32C8", pupil="14121C")},
}
