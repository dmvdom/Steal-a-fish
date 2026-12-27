"""The 19 Secret fish, sculpted by hand voxel by voxel (all from "blank", 1 shape unit = 1 voxel).
NOTE: Python has its own module called `secrets`; load this file by path, as voxfish.tweaks() does."""
import importlib.util
import math
import os
import re

import numpy as np
from scipy import ndimage as nd

import voxfish as vf


def _kit(name):
    s = importlib.util.spec_from_file_location("fish_kit" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


EY = _kit("_eyes")


def mixc(a, b, t):
    """a colour between two, in steps the eye sees as even"""
    q = vf.rgb(vf.oklab(vf.hexrgb(a)) * (1 - t) + vf.oklab(vf.hexrgb(b)) * t)
    return "%02X%02X%02X" % tuple(int(round(float(v))) for v in np.clip(q, 0, 255))


def smooth(pts, n):
    """n points on a smooth curve through pts (every column)"""
    p = np.asarray(pts, float)
    d = np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1), 1e-6))])
    t = np.linspace(0, d[-1], n)
    if len(p) < 3:
        return np.stack([np.interp(t, d, p[:, k]) for k in range(p.shape[1])], 1)
    from scipy.interpolate import PchipInterpolator, CubicSpline
    out = [CubicSpline(d, p[:, k])(t) if k < 3 else PchipInterpolator(d, p[:, k])(t) for k in range(p.shape[1])]
    return np.stack(out, 1)


class S:
    """sculpting in whole voxels: X = 0 in the middle, Y to the nose, Z up"""

    def __init__(self, g, lo):
        self.g = g
        self.mid = (g.shape[0] - 1) // 2
        i, j, k = np.meshgrid(*[np.arange(n) for n in g.shape], indexing="ij")
        self.o = np.array([self.mid, 2 - lo[0], 2 - lo[1]])
        h = self.h = g.h
        self.X, self.Y, self.Z = (i - self.mid) * h, (j - 2) * h + lo[0], (k - 2) * h + lo[1]
        self.X, self.Y, self.Z = [v.astype(np.float32) for v in (self.X, self.Y, self.Z)]
        self.lo = lo

    # ---- basics
    def cell(self, x, y, z):
        return np.array([round(x / self.h) + self.mid, round((y - self.lo[0]) / self.h) + 2, round((z - self.lo[1]) / self.h) + 2])

    @property
    def solid(self):
        return self.g.id > 0

    def put(self, m, piece, col, over=True, glow=False, clear=False, flat=False, tone=None):
        g = self.g
        if not over:
            m = m & (g.id == 0)
        g.id[m] = g.piece(piece)
        g.col[m] = vf.hexrgb(col) if isinstance(col, str) else col
        g.mat[m] = 1 if glow else 2 if clear else 0
        g.flat[m] = bool(flat or glow)
        g.tone[m] = 0 if tone is None else tone
        return m

    def paint(self, m, col, glow=False, flat=False, tone=None):
        g = self.g
        m = m & (g.id > 0)
        if glow:  # light only on the skin: buried light would cost hidden faces
            m = m & g.skin()
        g.col[m] = vf.hexrgb(col) if isinstance(col, str) else col
        g.mat[m] = 1 if glow else 0
        g.flat[m] = bool(flat or glow)
        if tone is not None:
            g.tone[m] = tone
        return m

    def cut(self, m):
        self.g.clear(m)
        self.g.flat[m] = False

    def pick(self, rx):
        return self.g.pick(rx)

    def skin(self):
        return self.g.skin()

    # ---- forms
    def ell(self, c, r, piece=None, col=None, p=2.0, **kw):
        r = np.broadcast_to(np.asarray(r, float), 3)
        m = np.abs((self.X - c[0]) / r[0]) ** p + np.abs((self.Y - c[1]) / r[1]) ** p + np.abs((self.Z - c[2]) / r[2]) ** p <= 1
        return self.put(m, piece, col, **kw) if piece else m

    def box(self, lo, hi, piece=None, col=None, **kw):
        m = (self.X >= lo[0]) & (self.X <= hi[0]) & (self.Y >= lo[1]) & (self.Y <= hi[1]) & (self.Z >= lo[2]) & (self.Z <= hi[2])
        return self.put(m, piece, col, **kw) if piece else m

    def path(self, pts, piece=None, col=None, p=2.0, sq=(1, 1, 1), step=0.5, **kw):
        """a smooth bent tube; pts = [(x, y, z, r), ...]. Keeps self.T (0 .. 1 along it) and self.D (offset from its middle line)"""
        a = np.asarray(pts, float)
        ln = np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1).sum()
        q = smooth(a, max(int(ln / step), 2))
        best = np.full(self.g.shape, 9.0)
        T = np.zeros(self.g.shape)
        D = np.zeros((*self.g.shape, 3))
        sq = np.asarray(sq, float)
        for i, (x, y, z, r) in enumerate(q):
            r = max(r, 0.55)
            c = np.array([x / self.h + self.mid, (y - self.lo[0]) / self.h + 2, (z - self.lo[1]) / self.h + 2])
            R = r / sq / self.h + 1
            l = np.maximum(np.floor(c - R), 0).astype(int)
            u = np.minimum(np.ceil(c + R) + 1, self.g.shape).astype(int)
            if (u <= l).any():
                continue
            s = tuple(slice(*v) for v in zip(l, u))
            dx, dy, dz = self.X[s] - x, self.Y[s] - y, self.Z[s] - z
            d = (np.abs(dx * sq[0]) ** p + np.abs(dy * sq[1]) ** p + np.abs(dz * sq[2]) ** p) ** (1 / p) / r
            w = d < best[s]
            best[s] = np.where(w, d, best[s])
            T[s] = np.where(w, i / (len(q) - 1), T[s])
            for k, v in enumerate((dx, dy, dz)):
                D[s][..., k] = np.where(w, v / r, D[s][..., k])
        m = best <= 1
        self.T, self.D, self.R = T, D, best
        return self.put(m, piece, col, **kw) if piece else m

    def loft(self, st, piece=None, col=None, p=2.4, **kw):
        """a body from slices: st = [(y, middle z, half width, up, down), ...] nose first or last.
        Keeps self.F: -1 at the belly line .. 1 at the back, and self.W: half width there"""
        from scipy.interpolate import PchipInterpolator
        a = np.asarray(sorted(st), float)
        y = np.clip(self.Y, a[0, 0], a[-1, 0])
        c, w, u, d = [PchipInterpolator(a[:, 0], a[:, k])(y) for k in (1, 2, 3, 4)]
        dz = self.Z - c
        v = np.where(dz > 0, dz / np.maximum(u, 0.3), dz / np.maximum(d, 0.3))
        m = (np.abs(self.X) / np.maximum(w, 0.3)) ** p + np.abs(v) ** p <= 1
        m &= (self.Y >= a[0, 0] - 0.01) & (self.Y <= a[-1, 0] + 0.01)
        self.F, self.W, self.C = v, w, c
        return self.put(m, piece, col, **kw) if piece else m

    def inside(self, poly, U, V):
        o = np.asarray(poly, float) + 1e-4
        r = np.zeros(self.g.shape, bool)
        for (a, b), (c, d) in zip(o, np.roll(o, -1, 0)):
            if b != d:
                r ^= ((b > V) != (d > V)) & (U < (c - a) * (V - b) / (d - b) + a)
        return r

    def curl(self, pts, piece, cols, names=None, joints=(0.33, 0.66), tip=None, tipglow=False, under=None, p=2.0, over=False, **kw):
        """an arm: a tube with its colours from root to tip, cut into <piece>_0, _1, _2. under: colour of its lower side"""
        m = self.path(pts, p=p, **kw)
        if not over:
            m &= self.g.id == 0
        T = self.T
        k = np.clip((T * len(cols)).astype(int), 0, len(cols) - 1)
        s = sum((T > j).astype(int) for j in joints)
        for i, c in enumerate(cols):
            for q in range(len(joints) + 1):
                self.put(m & (k == i) & (s == q), f"{piece}_{q}", c)
        if under:
            self.paint(m & (self.D[..., 2] < -0.35), under)
        if tip:
            self.paint(m & (T > 1 - tip[1]), tip[0], glow=tipglow)
        return m

    def yz(self, poly, x0, x1, piece=None, col=None, **kw):
        m = self.inside(poly, self.Y, self.Z) & (self.X >= x0) & (self.X <= x1)
        return self.put(m, piece, col, **kw) if piece else m

    def xz(self, poly, y0, y1, piece=None, col=None, **kw):
        poly = [(-0.6 if u == 0 else u, v) for u, v in poly]  # the middle column belongs to it
        m = self.inside(poly, self.X, self.Z) & (self.Y >= y0) & (self.Y <= y1)
        return self.put(m, piece, col, **kw) if piece else m

    def xy(self, poly, zf, th, piece=None, col=None, **kw):
        """a flat fin seen from above, th thick, lying at the height zf(X, Y)"""
        z = zf(self.X, self.Y) if callable(zf) else zf
        d = self.Z - np.round(z)
        poly = [(-0.6 if u == 0 else u, v) for u, v in poly]
        m = self.inside(poly, self.X, self.Y) & (d >= 0) & (d < th)
        return self.put(m, piece, col, **kw) if piece else m

    def disc(self, c, ax, r, th, piece=None, col=None, r0=-1, **kw):
        q = [self.X - c[0], self.Y - c[1], self.Z - c[2]]
        n = q.pop(ax)
        d = np.hypot(*q)
        m = (d <= r + 0.35) & (d > r0 + 0.35 if r0 >= 0 else True) & (np.abs(n) <= (th - 1) / 2 + 0.01)
        return self.put(m, piece, col, **kw) if piece else m

    def gear(self, c, ax, r, teeth, th, piece=None, col=None, turn=0.0, r0=-1, tooth=2.0, **kw):
        q = [self.X - c[0], self.Y - c[1], self.Z - c[2]]
        n = q.pop(ax)
        d, a = np.hypot(*q), np.arctan2(q[1], q[0]) + turn
        rr = np.where((a / (2 * math.pi) * teeth) % 1 < 0.5, r + tooth, r)
        m = (d <= rr + 0.35) & (d > r0 + 0.35 if r0 >= 0 else True) & (np.abs(n) <= (th - 1) / 2 + 0.01)
        return self.put(m, piece, col, **kw) if piece else m

    def crystal(self, c, to, r, piece, light="FFFFFF", main="80D0F0", dark="4080C0", tip=0.35, glow=False, clear=False, over=False, sides=6):
        """a cut crystal from c to `to`, r thick, each face its own shade"""
        c, to = np.asarray(c, float), np.asarray(to, float)
        ax = to - c
        L = np.linalg.norm(ax)
        ax = ax / L
        q = [self.X - c[0], self.Y - c[1], self.Z - c[2]]
        a = sum(v * k for v, k in zip(q, ax))
        e1 = np.cross(ax, [0.0, 0.05, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        u, w = sum(v * k for v, k in zip(q, e1)), sum(v * k for v, k in zip(q, e2))
        ang = np.arctan2(w, u)
        s = 2 * math.pi / sides
        near = (np.round(ang / s)) * s
        d = np.hypot(u, w) * np.cos(ang - near)
        lim = r * np.clip((L - a) / (L * tip), 0, 1)
        m = (a >= -0.5) & (a <= L) & (d <= np.maximum(lim, 0.5))
        nz = np.cos(near) * e1[2] + np.sin(near) * e2[2] + 0.6 * (np.cos(near) * e1[1] + np.sin(near) * e2[1]) + 0.25 * np.abs(np.cos(near) * e1[0] + np.sin(near) * e2[0])
        if not over:
            m &= self.g.id == 0
        for col, k in ((main, nz == nz), (light, nz > 0.45), (dark, nz < -0.25)):
            self.put(m & k, piece, col, glow=glow, clear=clear)
        return m

    # ---- surface
    def edge2d(self, m, ax, n=1):
        """the rim of a flat thing, seen along axis ax"""
        st = nd.generate_binary_structure(3, 1)
        st[tuple(slice(None, None, 2) if k == ax else slice(None) for k in range(3))] = False
        return m & ~nd.binary_erosion(m, st, iterations=n)

    def rim(self, m, ax=2, n=1):
        """the rim of a slanting fin, as seen along ax"""
        p = m.any(ax)
        return m & np.expand_dims(p & ~nd.binary_erosion(p, iterations=n), ax)

    def outer(self, side=1, ax=0, only=None):
        """2D array: the cell number of the outermost solid voxel along ax (-1 = none)"""
        q = self.solid if only is None else only
        n = q.shape[ax]
        any_ = q.any(ax)
        k = (n - 1 - np.argmax(np.flip(q, ax), ax)) if side > 0 else np.argmax(q, ax)
        return np.where(any_, k, -1)

    def decal(self, rows, pal, at, ax=0, side=0, raise_=0, only=None, piece=None):
        """pixel art on the outside. rows: strings, top first; pal: {letter: colour or (colour, "glow"|"flat")}.
        ax=0: at = (y of the first letter, z of the first row), letters run from the nose BACK (to -y), on both sides (side=0) or one.
        ax=1: at = (x, z) on the front, letters run to +x. ax=2: at = (x, y) on top, rows run back"""
        g = self.g
        for sd in ((1, -1) if side == 0 and ax == 0 else (side or 1,)):
            o = self.outer(sd, ax, only)
            for r, row in enumerate(rows):
                for c, ch in enumerate(row):
                    if ch in " .":
                        continue
                    if ax == 0:
                        i = self.cell(0, at[0] - c, at[1] - r)
                        a, b = i[1], i[2]
                    elif ax == 1:
                        i = self.cell(at[0] + c, 0, at[1] - r)
                        a, b = i[0], i[2]
                    else:
                        i = self.cell(at[0] + c, at[1] - r, 0)
                        a, b = i[0], i[1]
                    if not (0 <= a < o.shape[0] and 0 <= b < o.shape[1]) or o[a, b] < 0:
                        continue
                    col = pal[ch]
                    how = ""
                    if isinstance(col, tuple):
                        col, how = col
                    for up in range(raise_ + 1) if raise_ >= 0 else (0,):
                        u = [a, b]
                        u.insert(ax, int(o[a, b]) + sd * up)
                        u = tuple(u)
                        if not all(0 <= v < n for v, n in zip(u, g.shape)):
                            continue
                        if up or piece:
                            old = g.id[u[:ax] + (int(o[a, b]),) + u[ax + 1:]]
                            g.id[u] = g.piece(piece) if piece else old
                        g.col[u] = vf.hexrgb(col)
                        g.mat[u] = 1 if how == "glow" else 0
                        g.flat[u] = how in ("glow", "flat")

    def line(self, pts, col, ax=0, side=0, glow=False, wide=1, only=None):
        """a crack or stripe drawn on the outside: pts = [(y, z), ...] for ax 0, (x, z) for ax 1, (x, y) for ax 2"""
        cells = set()
        for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
            n = int(max(abs(c - a), abs(d - b)) * 2) + 1
            for t in np.linspace(0, 1, n + 1):
                u, v = a + (c - a) * t, b + (d - b) * t
                for i in range(wide):
                    cells.add((round(u), round(v) + i))
        for u, v in cells:
            if ax == 0:
                self.decal(["#"], {"#": (col, "glow" if glow else "")}, (u, v), 0, side, only=only)
            else:
                self.decal(["#"], {"#": (col, "glow" if glow else "")}, (u, v), ax, side or 1, only=only)

    def lip(self, m, pts, col, wide=0.5):
        """a mouth line all the way round the front of the head: pts = [(y, z), ...] from the nose back"""
        q = sorted(pts)
        y, z = [p[0] for p in q], [p[1] for p in q]
        f = np.interp(self.Y, y, z)
        g = np.abs(np.interp(self.Y + 0.5, y, z) - np.interp(self.Y - 0.5, y, z)) / 2
        return self.paint(m & self.skin() & (self.Y >= y[0]) & (np.abs(self.Z - f) <= np.maximum(wide, g)), col)

    def ball_eye(self, c, r, look, piece, iris, back, white="FFFFFF", pupil="101018"):
        """a round eyeball that looks to `look`, readable from the side and from above"""
        m = self.ell(c, r, piece, back)
        d = np.stack([self.X - c[0], self.Y - c[1], self.Z - c[2]], -1)
        n = np.maximum(np.linalg.norm(d, axis=-1), 1e-6)
        l = np.asarray(look, float)
        l /= np.linalg.norm(l)
        a = np.degrees(np.arccos(np.clip(d @ l / n, -1, 1)))
        m &= n > r * 0.5
        for lim, col in ((66, white), (48, iris), (27, pupil)):
            self.paint(m & (a < lim), col, flat=True)
        h = l + np.array([0.0, 0.28, 0.34])
        h /= np.linalg.norm(h)
        self.paint(m & (np.degrees(np.arccos(np.clip(d @ h / n, -1, 1))) < 11), "FFFFFF", flat=True)
        return m

    def teeth(self, rim, z0, sgn, H, every=4, piece="Teeth", col="F6F0E0", root="D8CDB4"):
        """pointed teeth on the rim (2D mask over x, y) from the heights z0 (2D), sgn -1 down / +1 up, one every few voxels along the lip"""
        x, y = self.X[:, :, 0], self.Y[:, :, 0]
        out = np.zeros(rim.shape, bool)  # is there nothing within two cells further out to the side?
        for d in (1, 2):
            for sd in (1, -1):
                out |= rim & (x * sd > 0) & ~np.roll(rim, -d * sd, 0) & ~np.roll(rim, -(d + 1) * sd, 0)
        ah = np.roll(rim, -1, 1) | np.roll(rim, -2, 1) | np.roll(rim, -3, 1)  # the lip goes on in front of it: a side
        u = np.where(out & ah, y, np.abs(x))
        k = np.abs((u + every // 2) % every - every // 2)
        h = np.where(rim & (k < 1.5), np.round(H - k * H * 0.5), 0)
        d = (self.Z - z0[:, :, None]) * sgn
        m = (d > 0) & (d <= h[:, :, None]) & rim[:, :, None]
        self.put(m, piece, col, over=False)
        self.paint(m & (d <= 1.01), root)
        return m

    def eye(self, y, z, r, iris="FF3030", white="FFFFFF", pupil="101018", lid=0, bulge=1, side=0, front=False, x=0, glow=False, only=None, boss=3):
        g = self.g
        for sd in ((x,) if front else (1, -1) if side == 0 else (side,)):
            if front:
                i = self.cell(sd, 0, z)
                o = self.outer(1, 1, only)
                c = np.array([i[0], o[i[0], i[2]], i[2]], float)
                look = np.array([0, 1.0, 0])
            else:
                i = self.cell(0, y, z)
                o = self.outer(sd, 0, only)
                c = np.array([o[i[1], i[2]], i[1], i[2]], float)
                look = np.array([sd, 0.0, 0])
            # a flat round seat for the eye, so it is whole from every side
            ax = 1 if front else 0
            sg = 1 if front else sd
            a, b = (c[0], c[2]) if front else (c[1], c[2])
            lo_a, hi_a, lo_b, hi_b = int(a - r - 1), int(a + r + 2), int(b - r - 1), int(b + r + 2)
            sq = [(p, q) for p in range(lo_a, hi_a) for q in range(lo_b, hi_b) if np.hypot(p - a, q - b) <= r + 0.6 and o[p, q] >= 0]
            top = max(sg * int(o[p, q]) for p, q in sq if np.hypot(p - a, q - b) <= r * 0.75) * sg
            for p, q in sq:
                k = int(o[p, q])
                if boss and 0 < (top - k) * sg <= boss + 3:
                    for w in range(k, top + sg, sg):
                        u = (p, w, q) if ax else (w, p, q)
                        v = (p, k, q) if ax else (k, p, q)
                        g.id[u], g.col[u], g.mat[u], g.flat[u], g.tone[u] = g.id[v], g.col[v], 0, False, 0
            c[ax] = top
            hx = lambda q: None if q is None else vf.hexrgb(q)  # noqa: E731
            vf.stamp_eye(g, g.pos(c), r * g.h, look, hx(white), hx(iris), hx(pupil), glow, 1.5, 14, lid, bulge)

    # ---- finishing
    def mirror(self, ren=None):
        """x > 0 to x < 0. ren: {"Arm1": "Arm2"}: other names on the other side (_L becomes _R by itself)"""
        g = self.g
        for i in range(self.mid + 1, g.shape[0]):
            j = 2 * self.mid - i
            for a in (g.id, g.col, g.tone, g.mat, g.flat):
                a[j] = a[i]
        left = np.zeros(g.shape, bool)
        left[:self.mid] = True
        for q in np.unique(g.id[:self.mid]):
            if not q:
                continue
            nm = g.names[q]
            new = re.sub(r"_L$", "_R", nm)
            for a, b in (ren or {}).items():
                new = re.sub("^" + a + "(?=_)", b, new)
            if new != nm:
                g.id[left & (g.id == q)] = g.piece(new)

    def seg(self, joints, limb="Spine1", names="B", by=None, head="Head"):
        """pieces called B, B_fin ... -> Head (in front of the first joint), then <limb>_0, _1 ... by Y (or by another array, falling)"""
        g = self.g
        v = self.Y if by is None else by
        for q, nm in list(enumerate(g.names)):
            if q and re.match("^" + names + "(_|$)", nm):
                rest = nm[len(names):]
                m = g.id == q
                k = np.zeros(g.shape, int)
                for j in joints:
                    k += v < j
                for s in np.unique(k[m]):
                    g.id[m & (k == s)] = g.piece((head + rest) if s == 0 and head else f"{limb}_{s - 1 if head else s}{rest}")

    def crumbs(self, n=6):
        """take away loose bits smaller than n voxels"""
        lab, k = nd.label(self.solid, np.ones((3, 3, 3)))
        size = nd.sum(np.ones(lab.shape), lab, range(1, k + 1))
        for i, s in enumerate(size):
            if s < n:
                self.cut(lab == i + 1)

    def top2d(self, m, side=1):
        """heights (Z) of the top (or bottom) of a mask, per x, y; nan where there is none"""
        k = self.outer(side, 2, m)
        return np.where(k >= 0, (k - 2) * self.h + self.lo[1], np.nan)


def fish(paint, lo, hi, res=None, view="side", **kw):  # (res: only for a box that is not the real size)
    """a TWEAKS row for a fish made from nothing in the voxel box lo .. hi (x is -hi .. hi)"""
    n = max(2 * hi[0], hi[1] - lo[1], hi[2] - lo[2])
    row = {"blank": (view, (-hi[0], lo[1], lo[2]), hi), "res": res or n, "eye": False, "tris": 20000,
           "paint": lambda g: paint(S(g, (lo[1], lo[2]))), "tones": {"grain": 0.5, "scales": 0.6}}
    row.update(kw)
    return row


def rings(m2, k=1):
    return m2 & ~nd.binary_erosion(m2, iterations=k)


TWEAKS = {}


# ================================================================================================ 1 Megalodon
def megalodon(s):
    X, Y, Z = s.X, s.Y, s.Z
    BACK, DARK, MID, BELLY, RED, HOT = "343A48", "26233A", "4C5466", "D2D2DC", "FF2A1E", "FF8A2A"
    # upper jaw and body in one; the lower jaw hangs open
    body = s.loft([(37, 9, 4, 2.5, 2), (34, 8.6, 7.5, 4.5, 3.2), (27, 7.6, 11, 7, 4.2), (19, 5, 13, 10.5, 5), (13, 3, 14, 13, 12), (4, 2, 14, 14, 13), (-7, 2, 11, 12, 11),
                   (-18, 3, 7, 8, 7), (-26, 4, 4, 5, 4), (-31, 5, 2.6, 4, 3)], "B", BACK, p=2.6)
    F = s.F.copy()
    wav = 0.10 * (((Y // 2) % 3 == 0) * 1.0 - 0.5)
    s.paint(body & (F < 0.28 + wav), MID)
    s.paint(body & (F < -0.12 + wav), BELLY)
    s.paint(body & (F > 0.80), DARK)
    s.cut((Y > 15) & (Z < 5 - (Y - 15) * 0.02) & s.solid)
    # mouth: dark red walls, a glowing throat
    jaw = s.loft([(33, -12, 5, 2.2, 2.4), (30, -12, 8.6, 2.4, 3.4), (22, -9.6, 11, 2.6, 4.6), (14, -6.8, 12.5, 4, 5.6), (10, -5, 12, 4, 5)], "Head_jaw", BELLY, p=2.8)
    s.paint(jaw & (s.F > -0.25), MID)
    top = s.top2d(jaw)
    y2, x2 = Y[:, :, 0], X[:, :, 0]
    foot = nd.binary_fill_holes(~np.isnan(top)) & (y2 > 14)
    inn = nd.binary_erosion(foot, iterations=2)
    s.paint(jaw & inn[:, :, None] & (s.F > 0), "7A1420")
    s.box((-5, 14, -9), (5, 27, -5.5), "Head_tongue", "D2485A", over=False)
    s.cut(s.box((-5, 14, -5.2), (5, 40, 4)) & s.pick("tongue"))
    s.ell((0, 13.5, -1.5), (9.5, 3, 6.5), "Head_throat", "6A0E1A")
    s.ell((0, 15.2, -1.5), (6, 2, 4.4), "Head_throat", RED, glow=True)
    s.ell((0, 16, -1.5), (3, 2, 2.2), "Head_throat", HOT, glow=True)
    # gums and two rows of teeth
    up = s.outer(-1, 2, body & (Y > 14))
    uz = np.where(up >= 0, (up - 2) * s.h + s.lo[1], 0)
    ufoot = (up >= 0) & (y2 > 15)
    s.paint(body & (Z == uz[:, :, None]) & ufoot[:, :, None], "8E1A28")
    rim = rings(ufoot | (y2 <= 15), 2) & ufoot
    s.teeth(rim, uz, -1, 6, 5)
    s.teeth(rings(ufoot | (y2 <= 15), 4) & ufoot & ~rings(ufoot | (y2 <= 15), 3), uz, -1, 3, 5, col="D8CDB4")
    rimj = rings(foot | (y2 <= 15), 2) & foot & (y2 > 15)
    s.teeth(rimj, np.nan_to_num(top), 1, 5, 5)
    # fins
    d = s.yz([(9, 13), (2, 20), (-7, 30), (-10, 31), (-9, 26), (-6, 24), (-8, 21), (-5, 19), (-8, 15), (-9, 11), (0, 8)], -1, 1, "B_fin", BACK, over=False)
    s.cut(d & (np.abs(X) > 0) & ((s.edge2d(d, 0)) | (Z > 27)))
    s.paint(d & ((Y - Z * 0.62) % 4 < 1.2), MID)
    s.paint(s.pick("B_fin") & s.edge2d(d, 0, 1), DARK)
    t = s.yz([(-24, 8), (-30, 13), (-36, 27), (-40, 31), (-40, 24), (-38, 14), (-36, 6), (-36, 1), (-39, -5), (-40, -11), (-35, -9), (-29, -1), (-24, 2)], -1, 1, "B_fin", BACK, over=False)
    e = s.edge2d(t, 0)
    s.cut(t & e & (np.abs(X) > 0))
    s.paint(t & ((Y * 0.7 + np.abs(Z - 5)) % 4 < 1.2), MID)
    s.paint(t & e, DARK)
    s.yz([(-14, 9), (-19, 14), (-21, 14), (-20, 8)], 0, 0, "B_fin", DARK, over=False)
    s.yz([(-15, -4), (-21, -9), (-23, -9), (-21, -2)], 0, 0, "B_fin", DARK, over=False)
    w = s.xy([(9, 11), (16, 6), (24, -4), (28, -13), (26, -14), (20, -9), (13, -3), (8, -2)], lambda x, y: -5 - (x - 9) * 0.62, 2, "Fin_pectoral_L", BACK, over=False)
    s.paint(w & ((X + Y * 0.6) % 4 < 1.2), MID)
    s.paint(s.rim(w), DARK)
    s.xy([(4, -10), (10, -16), (11, -20), (5, -17)], lambda x, y: -6 - (x - 4) * 0.7, 1, "B_fin", DARK, over=False)
    # gills and lava cracks
    for i, y in enumerate((12, 9, 6, 3)):
        s.line([(y, 6 - i), (y - 1, 1), (y, -4 + i)], "FF2A1E", glow=True)
        s.line([(y + 1, 6 - i), (y, 1), (y + 1, -4 + i)], "14121C")
    for c in ([(0, 12), (-2, 9), (-1, 7), (-5, 4), (-9, 5), (-12, 3), (-16, 5), (-20, 4), (-25, 5)], [(-5, 4), (-7, 0), (-6, -2)], [(-9, 5), (-11, 9), (-10, 11)], [(-16, 5), (-18, 8)]):
        s.line([(a, b - 1) for a, b in c], "14121C")
        s.line(c, RED, glow=True)
    # nostril, scars over the snout, old barnacles
    s.decal(["k", "k"], {"k": "0E0E16"}, (33, 10))
    s.line([(15, 13), (17, 9), (16, 6), (18, 3)], "A9AEBE", wide=2)
    s.eye(22, 11, 3.4, iris="FF2A1E", lid=0.55, pupil="120608")
    s.mirror()
    ey = s.pick("^Eye$")
    # heavy brow over each eye
    for sd in (1, -1):
        o = s.outer(sd, 0, s.pick("^B$"))
        for y in range(17, 28):
            z = 14 - (y - 17) // 4
            i = s.cell(0, y, z)
            if o[i[1], i[2]] >= 0:
                k = o[i[1], i[2]]
                for q in (k, k + sd, k + 2 * sd):
                    s.g.id[q, i[1], i[2]] = s.g.piece("B")
                    s.g.col[q, i[1], i[2]] = vf.hexrgb(DARK)
    # harpoons and rope from hunters who tried
    s.path([(5, 1, 12, 0.6), (13, -5, 26, 0.6)], "B_harpoon", "8A5A30", over=False)
    s.path([(5, 1, 12, 0.9), (7, -0.5, 15.5, 0.9)], "B_harpoon", "B8C0CC", over=False)
    s.path([(12, -4, 24, 0.6), (15, -9, 23, 0.6), (13, -13, 17, 0.6), (11, -16, 12, 0.6), (13, -18, 7, 0.6)], "B_harpoon", "E0C48A", over=False)
    s.path([(-6, -9, 10, 0.6), (-13, -14, 21, 0.6)], "B_harpoon", "8A5A30", over=False)
    s.path([(-6, -9, 10, 0.9), (-8, -10.5, 13.5, 0.9)], "B_harpoon", "B8C0CC", over=False)
    s.seg([9, -3, -13, -22, -29])
    s.crumbs()


TWEAKS["Megalodon"] = fish(megalodon, (0, -40, -20), (28, 38, 32))


# ================================================================================================ 2 Crystal Whale
def crystal_whale(s):
    X, Y, Z = s.X, s.Y, s.Z
    DEEP, BACK, MID, BELLY = "1C3F9C", "2A66C8", "4FA6EC", "E6F6FF"
    ICE = dict(light="FFFFFF", main="9FE8FF", dark="4FB4EE")
    VIO = dict(light="F0DCFF", main="B79BFF", dark="6F5AE0")
    body = s.loft([(37, 1, 4, 4, 5), (35, 1, 8, 7, 8), (29, 0, 12, 10, 11), (20, 0, 14, 12, 12), (8, 0, 14, 12.5, 12), (-4, 1, 12, 11, 11), (-15, 3, 8.6, 8, 8), (-24, 6, 5, 5, 5), (-31, 9, 3, 3, 3), (-35, 10.5, 2, 2, 2)], "B", BACK, p=2.5)
    F = s.F.copy()
    wav = 0.12 * (((Y // 2) % 3 == 0) * 1.0 - 0.5)
    s.paint(body & (F > 0.72 + wav), DEEP)
    s.paint(body & (F < 0.12 + wav), MID)
    low = body & (F < -0.22 + wav) & (Y > -14)
    s.paint(low, BELLY)
    s.paint(low & (np.round(np.abs(X) * 0.8 + (Z + 30) * 0.8) % 3 < 1) & (Y > -8), "9CCBF2")
    # smile
    s.lip(body, [(37, -1.6), (32, -3), (26, -5), (21, -5), (18, -3), (16, -1)], "16307E")
    # freckles of frost
    for y, z in ((33, 5), (30, 7), (31, 3), (-14, 5), (-18, 7), (-20, 5), (-12, 8)):
        s.decal(["w"], {"w": "BFEFFF"}, (y, z))
    s.eye(23, 1, 3.5, iris="2FB4FF", pupil="0A1440")
    s.line([(28, 6), (25, 7), (21, 7), (18, 5)], DEEP, wide=2)
    # the geode in its side: a cut stone full of crystals
    gx = (Y + 2) / 11.5
    gz = (Z - 1.5 - (Y + 2) * -0.12) / 6.6
    o = np.abs(gx) ** 2.2 + np.abs(gz) ** 2.2
    side = body & s.skin()
    deepin = body & (np.abs(X) > s.W * 0.55)
    s.paint(side & (o < 1.32), "FFFFFF")
    s.paint(side & (o < 1.08), "8FD4FF")
    s.cut(deepin & (o < 0.84) & (np.abs(X) > s.W * 0.72 + o * 1.5))
    ins = s.solid & (o < 0.84) & body
    s.paint(ins, "5B3FC8")
    s.paint(ins & (o < 0.45), "3A249C")
    for (y, z, r, L, k) in ((-2, 1, 2.6, 7, 2), (4, 3, 1.8, 6, 0), (3, -1.5, 1.8, 5, 1), (-7, 3.5, 1.9, 6, 0), (-7, -1, 1.8, 5, 1), (0.5, 5, 1.5, 5, 1), (-3, -3, 1.5, 5, 0)):
        kw = (ICE, VIO, dict(light="FFFFFF", main="7DF6FF", dark="7DF6FF", glow=True))[k]
        s.crystal((6, y, z), (6 + L + 4, y + (y + 2) * 0.35, z + 2 + (z - 1) * 0.3), r, "B_geode", over=True, tip=0.5, **kw)
    # flukes with frozen tips, flippers
    fl = s.xy([(0, -28), (4, -31), (11, -35), (19, -38), (22, -42), (14, -42), (7, -40.5), (2, -38), (0, -37)], lambda x, y: 10.5 + x * 0.35, 2, "B_fin", BACK, over=False)
    s.paint(fl & (X > 13), "7CCBFF")
    s.paint(fl & (X > 17), "E6F6FF")
    s.paint(s.rim(fl), "BFEFFF")
    for a, b, r in (((17, -40, 17), (25, -45, 22), 1.8), ((12, -39, 15), (17, -45, 19), 1.5)):
        s.crystal(a, b, r, "B_fin", **ICE)
    w = s.xy([(10, 13), (17, 9), (25, 0), (30, -10), (28, -13), (21, -8), (14, -1), (9, 3)], lambda x, y: -5 - (x - 10) * 0.42, 2, "Fin_pectoral_L", BACK, over=False)
    s.paint(w & ((X + Y) % 5 < 1.2), MID)
    s.paint(w & (X > 23), "7CCBFF")
    s.paint(s.rim(w), "BFEFFF")
    s.crystal((25, -5, -12), (32, -16, -14), 1.8, "Fin_pectoral_L", **ICE)
    # the mountain of crystals on its back
    big = [((0, 5, 8), (0, 8, 35), 4.6, 0), ((5, 11, 8), (11, 18, 27), 3.4, 1), ((6, 1, 8), (15, -2, 26), 3.4, 0), ((5, -7, 8), (9, -17, 25), 3, 1), ((0, -5, 9), (0, -13, 30), 3.6, 0),
           ((0, 15, 9), (0, 23, 25), 3, 0), ((3, 20, 8), (6, 28, 18), 2, 1), ((9, 7, 6), (18, 9, 17), 2.2, 0), ((9, -3, 6), (17, -9, 15), 2, 1), ((0, -13, 9), (0, -22, 20), 2.2, 1), ((2, 27, 8), (3, 33, 14), 1.4, 0)]
    for a, b, r, k in big:
        s.crystal(a, b, r, "SpineV1_0_crystal", **(ICE, VIO)[k])
    glow = [((3, 9, 9), (5, 13, 21), 1.6), ((3, -1, 9), (6, -5, 22), 1.6), ((2, 17, 9), (4, 20, 17), 1.3)]
    for a, b, r in glow:
        s.crystal(a, b, r, "SpineV1_0_crystal", light="5CF4FF", main="5CF4FF", dark="5CF4FF", glow=True)
    s.mirror()
    s.seg([14, -5, -16, -26], limb="SpineV1")
    s.crumbs()


TWEAKS["Crystal Whale"] = fish(crystal_whale, (0, -46, -18), (33, 38, 37), res=84, tones={"grain": 0.15, "scales": 0, "rays": 0.2})


# ================================================================================================ 3 Chronosail
def chronosail(s):
    X, Y, Z = s.X, s.Y, s.Z
    TEAL, DARK, LITE, BRASS, GOLD, UMBER, RED, FACE, INK = "17808A", "0E4A58", "35B3AE", "D98A4E", "FFC878", "8A4A2C", "FF3E56", "FFF2D4", "2A1E2E"
    body = s.loft([(22, 0, 2.6, 2.4, 2.2), (18, 0.4, 5, 5.4, 4.4), (11, 0, 7, 7, 6.6), (2, 0, 8, 8.4, 8), (-8, 0.4, 7, 7.6, 7), (-18, 1, 4.6, 5, 4.6), (-27, 1.6, 2.6, 3, 2.8), (-32, 2, 2, 2.4, 2.4)], "B", TEAL, p=2.8)
    F = s.F.copy()
    s.paint(body & (F > 0.45), DARK)
    s.paint(body & (F < -0.35), BRASS)
    s.paint(body & (F < -0.8), UMBER)
    s.paint(body & (np.abs(F - 0.05) < 0.09) & (Y < 8), LITE)
    # riveted brass bands
    for y in (10, -7, -18, -27):
        m = body & (np.abs(Y - y) <= 1)
        s.paint(m, BRASS)
        s.paint(m & (np.abs(Y - y) < 1) & ((Z + np.abs(X)) % 3 < 1), GOLD)
        s.paint(body & (Y == y - 2), "0A3040")
    # brass bill, a drill with a crimson point
    s.path([(0, 20, 0, 2.4), (0, 30, 1, 1.7), (0, 42, 2, 0.8)], "Sword", BRASS, p=3, over=False)
    b = s.pick("^Sword")
    s.paint(b & ((Y + Z + X) % 4 < 1.1), UMBER)
    s.paint(b & (Y > 37), RED, glow=True)
    for y in (22, 27):
        s.path([(0, y, 0.5, 3.4 - (y - 22) * 0.16), (0, y + 0.6, 0.5, 3.4 - (y - 22) * 0.16)], "Sword", GOLD, p=3, step=1)
    s.line([(21, -2), (17, -3), (13, -3), (11, -2)], INK)
    s.line([(9, 5), (8, 0), (9, -5)], RED, glow=True)
    # a window in its side with the works turning behind it
    s.disc((8, -0.5, 0), 0, 6, 3, "B", BRASS)
    s.disc((8, -0.5, 0), 0, 4.6, 3, "B", "14283C")
    glass = s.disc((8, -0.5, 0), 0, 4.6, 3)
    for col, m in ((GOLD, s.gear((8, -0.5, 0), 0, 2.6, 8, 5, tooth=1.5, turn=0.2)), (UMBER, s.disc((8, -0.5, 0), 0, 1.6, 5)), (RED, s.disc((8, -0.5, 0), 0, 0.7, 5))):
        s.paint(m & glass, col, flat=True)
    for a in range(8):
        s.decal(["w"], {"w": "FFE8B8"}, (-0.5 - 5.6 * math.cos(a * math.pi / 4), 5.6 * math.sin(a * math.pi / 4)))
    # the sail: teal skin between brass rays that stick out of its top like a comb
    P = [(14, 5), (18, 16), (18, 28), (14, 38), (6, 45), (-4, 46), (-12, 42), (-17, 36), (-23, 34), (-28, 27), (-30, 18), (-28, 9), (-23, 3), (0, 5)]
    sail = s.yz(P, 0, 0, "B_sail", TEAL, over=False)
    ed = s.edge2d(sail, 0, 1) & (Z > 7)
    s.paint(sail & (np.hypot(Y + 1, Z) % 9 < 3), DARK)
    s.paint(sail & (np.hypot(Y + 1, Z) % 9 >= 7.5), LITE)
    for a in range(-24, 72, 12):
        d = np.array([-math.sin(math.radians(a)), math.cos(math.radians(a))])
        u, v = (Y + 1) * d[0] + Z * d[1], (Y + 1) * d[1] - Z * d[0]
        ray = (u > 0) & (np.abs(v) <= 0.62)
        s.put(ray & sail, "B_sail", BRASS)
        far = u * (ray & sail)
        tip = ray & (u > far.max() - 1) & (u < far.max() + 2.6) & (np.abs(X) <= 1)
        s.put(tip, "B_sail", GOLD)
    s.put(nd.binary_dilation(ed, np.ones((3, 1, 1), bool)) & (s.g.id == 0) | ed, "B_sail", BRASS)
    # two clocks in the sail, each a toothed wheel with a white face
    def clock(y, z, r, teeth, hands):
        s.gear((0, y, z), 0, r, teeth, 3, "B_sail", BRASS, tooth=1.8, turn=0.1)
        s.disc((0, y, z), 0, r - 0.4, 5, "B_sail", UMBER, r0=r - 1.6)
        f = s.disc((0, y, z), 0, r - 1.6, 5, "B_sail", FACE)
        s.g.flat[f] = True
        for k in range(12):
            a = k * math.pi / 6
            q = r - 2.6 if r > 8 else r - 2.4
            if r > 8 or k % 3 == 0:
                s.decal(["#"], {"#": (INK if k % 3 == 0 else "B98A5A", "flat")}, (y - q * math.sin(a), z + q * math.cos(a)))
                if k % 3 == 0 and r > 8:
                    s.decal(["#"], {"#": (INK, "flat")}, (y - (q - 1) * math.sin(a), z + (q - 1) * math.cos(a)))
        for a, L, wd in hands:
            for t in np.arange(0, L, 0.4):
                for e in range(wd):
                    s.decal(["#"], {"#": (RED, "flat")}, (y - t * math.sin(a) - e * abs(math.cos(a)), z + t * math.cos(a) - e * abs(math.sin(a))), raise_=1 if False else 0)
        s.disc((0, y, z), 0, 1.0, 7, "B_sail", GOLD)
    clock(1, 27, 10, 14, [(math.radians(-60), 4.6, 2), (math.radians(60), 7, 1)])
    clock(-19, 19, 6, 10, [(math.radians(0), 3.6, 1), (math.radians(120), 2.6, 1)])
    # little cogs between them
    s.gear((0, -11, 10), 0, 2.6, 7, 3, "B_sail", GOLD, tooth=1.4)
    s.disc((0, -11, 10), 0, 0.9, 5, "B_sail", RED)
    s.gear((0, 13, 13), 0, 2.4, 7, 3, "B_sail", GOLD, tooth=1.4)
    s.disc((0, 13, 13), 0, 0.9, 5, "B_sail", UMBER)
    # tail: a brass crescent with teal between, round a cog
    t = s.yz([(-29, 5), (-33, 10), (-38, 20), (-43, 25), (-41, 15), (-38, 7), (-37, 2), (-38, -3), (-41, -11), (-43, -21), (-38, -16), (-33, -6), (-29, -1)], -1, 1, "B_fin", TEAL, over=False)
    e = s.edge2d(t, 0, 1)
    s.cut(t & ~e & (np.abs(X) > 0))
    s.paint(t & ((np.degrees(np.arctan2(Z - 2, -(Y + 26))) % 12) < 4), DARK)
    s.paint(t & e, BRASS)
    s.paint(t & (np.abs(Z - 2) > 20), RED, glow=True)
    s.gear((0, -32, 2), 0, 4, 9, 5, "B_fin", BRASS, tooth=1.4)
    s.disc((0, -32, 2), 0, 2, 7, "B_fin", GOLD)
    s.disc((0, -32, 2), 0, 0.8, 7, "B_fin", INK)
    # fins
    w = s.xy([(6, 7), (11, 4), (17, -5), (20, -14), (15, -10), (10, -5), (5, -2)], lambda x, y: -4 - (x - 6) * 0.7, 1, "Fin_pectoral_L", TEAL, over=False)
    s.paint(w & ((X * 1.4 + Y) % 5 < 1.6), BRASS)
    s.paint(s.rim(w), GOLD)
    s.yz([(-9, -6), (-13, -14), (-17, -17), (-17, -10), (-19, -4)], 0, 0, "B_fin", TEAL, over=False)
    a = s.yz([(-9, -6), (-13, -14), (-17, -17), (-17, -10), (-19, -4)], 0, 0)
    s.paint(a & s.edge2d(a, 0) & s.pick("B_fin"), BRASS)
    s.eye(15, 1.6, 3.4, iris=RED, pupil="1A0A12")
    s.mirror()
    s.seg([10, -7, -18, -27])
    s.crumbs()


TWEAKS["Chronosail"] = fish(chronosail, (0, -44, -23), (21, 43, 49), res=87, tones={"grain": 0.3, "scales": 0, "rays": 0.3})


# ================================================================================================ 4 Phantom Megalodon
def phantom_megalodon(s):
    X, Y, Z = s.X, s.Y, s.Z
    g = s.g
    MIST, PALE, BONE, SHADE, GLOW, DARK = "8FC8F4", "C8ECFF", "DCEBFA", "8FB2D6", "35EEFF", "182452"
    st = [(37, 9, 4, 2.5, 2), (34, 8.6, 7.5, 4.5, 3.2), (27, 7.6, 11, 7, 4.2), (19, 5, 13, 10.5, 5), (13, 3, 13, 12, 11), (4, 2, 13, 13, 12), (-7, 2, 11, 12, 11), (-18, 3, 7, 8, 7), (-26, 4, 4, 5, 4), (-31, 5, 2.6, 4, 3)]
    body = s.loft(st, p=2.6)
    F, W = s.F.copy(), s.W.copy()
    body &= ~((Y > 15) & (Z < 5))
    ghost = body & (Y <= 13)
    s.put(ghost, "B", MIST, clear=True)
    s.paint(ghost & (F < -0.3), PALE)
    s.g.mat[ghost] = 2
    # skeleton inside
    R = (np.abs(X) / np.maximum(W, 0.3)) ** 2.6 + np.abs(F) ** 2.6
    ribs = ghost & (Y % 5 < 2) & (Y > -16) & (R > 0.62) & (F > -0.75) & (Z < 11)
    s.put(ribs, "B", BONE)
    for y in range(-30, 14, 4):
        zc = float(np.interp(y, [-31, -18, 4, 14], [5, 5, 9, 9]))
        k = 1.2 if y < -20 else 2
        s.box((-k, y, zc - k), (k, y + 2, zc + k), "B", BONE)
        s.box((0, y, zc + k), (0, y + 1, zc + k + 3), "B", SHADE)
    # its soul burns behind the ribs
    s.ell((0, 5, -1), (5, 6, 5.5), "B", GLOW, glow=True)
    # an anchor it swallowed long ago
    A = "E8B84A"
    s.box((-1, -13, -5), (1, -12, 6), "B", A)
    s.box((-1, -16, 3), (1, -9, 4), "B", A)
    s.path([(0, -18, 0, 1.0), (0, -16, -4, 1.1), (0, -12.5, -5.5, 1.1), (0, -9, -4, 1.1), (0, -7, 0, 1.0)], "B", A)
    # skull
    sk = body & (Y > 13)
    s.put(sk, "Head", BONE)
    s.paint(sk & (F < 0.2), "C2D8EE")
    s.paint(sk & (F > 0.86), SHADE)
    cheek = s.loft([(20, 3, 13.4, 8, 5), (14, 1, 13.6, 10, 9), (11, 0, 13.4, 10, 9)], p=2.8)
    s.put(cheek & (np.abs(X) > 8) & (Z < 6), "Head", BONE)
    jaw = s.loft([(33, -13, 5, 2.2, 2), (30, -13, 8.6, 2.4, 3), (22, -10.6, 11, 2.6, 4), (14, -7.4, 12.5, 4, 4.6), (11, -5, 12, 4, 4)], "Head_jaw", BONE, p=2.8)
    s.paint(jaw & (s.F < -0.4), SHADE)
    y2, x2 = Y[:, :, 0], X[:, :, 0]
    top = s.top2d(jaw)
    foot = nd.binary_fill_holes(~np.isnan(top)) & (y2 > 14)
    s.cut(jaw & nd.binary_erosion(foot, iterations=3)[:, :, None] & (Y > 17))
    foot = foot & rings(foot | (y2 <= 15), 3)
    s.ell((0, 12.6, -1), (8.5, 3, 6), "Head_throat", DARK)
    s.ell((0, 14.4, -1), (5, 2, 3.6), "Head_throat", GLOW, glow=True)
    up = s.outer(-1, 2, s.pick("^Head$") & (Y > 14) & (Z > 3))
    uz = np.where(up >= 0, (up - 2) + s.lo[1], 0)
    uf = (up >= 0) & (y2 > 15)
    s.teeth(rings(uf | (y2 <= 15), 2) & uf, uz, -1, 6, 5, col="FFFFFF", root=SHADE)
    s.teeth(rings(foot | (y2 <= 15), 2) & foot & (y2 > 15), np.nan_to_num(top), 1, 5, 5, col="FFFFFF", root=SHADE)
    # nose holes, cracks, eye sockets
    s.decal(["kk ", "kkk", " kk"], {"k": DARK}, (35, 10))
    s.line([(14, 13), (17, 14), (19, 17)], "7FA6C8")
    s.line([(30, 13), (28, 11), (29, 9)], "7FA6C8")
    s.decal(["  kkkkkkkk  ", " kkkkkkkkkk ", "kkkkkkkkkkkk", "kkkkkkkkkkkk", "kkkkkkkkkkkk", "kkkkkkkkkkkk", "kkkkkkkkkkkk", " kkkkkkkkkk ", "  kkkkkkkk  "], {"k": DARK}, (28, 14))
    s.eye(22, 10, 4, iris=GLOW, white="FFFFFF", pupil="0A1440")
    # fins of mist on rays of bone, burning at the edges
    def mist(poly, piece, ray):
        m = s.yz(poly, 0, 0, piece, MIST, over=False, clear=True)
        s.g.mat[m & s.pick(piece)] = 2
        r = m & ray & s.pick(piece)
        s.put(r, piece, BONE)
        e = m & s.edge2d(m, 0) & s.pick(piece)
        s.put(e & (Z > 17) | e & (Y < -33), piece, GLOW, glow=True)
    d = [(9, 13), (3, 22), (-4, 29), (-13, 33), (-9, 27), (-16, 28), (-11, 22), (-17, 21), (-11, 16), (-12, 11), (0, 9)]
    mist(d, "B_fin", (Y - Z * 0.6) % 5 < 1.4)
    t = [(-25, 8), (-30, 13), (-35, 25), (-43, 33), (-40, 24), (-46, 22), (-39, 15), (-43, 11), (-37, 7), (-43, 3), (-37, 0), (-43, -4), (-39, -7), (-41, -14), (-35, -9), (-29, -1), (-25, 2)]
    mist(t, "B_fin", np.degrees(np.arctan2(Z - 5, -(Y + 22))) % 17 < 5)
    w = s.xy([(9, 11), (16, 6), (24, -4), (30, -15), (25, -12), (25, -17), (19, -10), (16, -11), (13, -3), (8, -2)], lambda x, y: -5 - (x - 9) * 0.55, 2, "Fin_pectoral_L", MIST, over=False, clear=True)
    s.put(w & s.pick("Fin_pect") & ((X + Y * 0.6) % 5 < 1.5), "Fin_pectoral_L", BONE)
    s.put(w & s.pick("Fin_pect") & s.edge2d(w, 2) & (Y < -4), "Fin_pectoral_L", GLOW, glow=True)
    s.mirror()
    s.seg([9, -3, -13, -22, -29])
    for q in range(5):
        g.glass[f"Spine1_{q}"] = g.glass[f"Spine1_{q}_fin"] = 45
    g.glass["Head"] = g.glass["Fin_pectoral_L"] = g.glass["Fin_pectoral_R"] = 45
    s.crumbs()


TWEAKS["Phantom Megalodon"] = fish(phantom_megalodon, (0, -46, -20), (31, 38, 34), res=84, tones={"grain": 0.3, "scales": 0})


# ================================================================================================ 5 Eye of the Void
def eye_of_the_void(s):
    X, Y, Z = s.X, s.Y, s.Z
    NIGHT, PLUM, VIOLET, PINK, GOLD, DGOLD, INK = "2C1450", "4A2288", "7A3CD0", "FF3CC8", "FFD23C", "B8862A", "120620"
    orb = s.ell((0, 0, 0), (15.4, 13.4, 15.4), "Head", NIGHT, p=2.3)
    lon, lat = np.degrees(np.arctan2(X, -Y)), np.degrees(np.arcsin(np.clip(Z / 15.5, -1, 1)))
    row = np.floor((lat + 90) / 26)
    cellx = ((np.abs(lon) + 16 * (row % 2)) / 32) % 1
    celly = ((lat + 90) / 26) % 1
    s.paint(orb & (celly > 0.72), PLUM)
    s.paint(orb & (cellx < 0.12) | orb & (celly < 0.14), INK)
    # the eye itself, on one flat face: white, a pink and violet iris like a galaxy, a black hole with a golden edge
    f = s.disc((0, 13, 0), 1, 13, 3, "Head", DGOLD)
    s.disc((0, 14, 0), 1, 12, 3, "Head", GOLD)
    r, a = np.hypot(X, Z), np.arctan2(Z, X)
    face = s.disc((0, 14, 0), 1, 11, 5, "Eye", "FFF4FF")
    s.paint(face & (r > 9.6) & (Z > 0), "D8B8EE")
    ir = s.disc((0, 15, 0), 1, 8.6, 5, "Eye", "5A1E9E")
    s.paint(ir & (r > 7.9), "35106A")
    sw = (a / (2 * math.pi) * 4 + r * 0.17) % 1
    s.paint(ir & (sw < 0.55) & (r < 7.9), "B050F0")
    s.paint(ir & (sw < 0.27) & (r < 7.9), PINK, glow=True)
    s.paint(ir & (r < 5.1), GOLD, glow=True)
    p = s.disc((0, 16, 0), 1, 3.8, 5, "Pupil", INK)
    s.g.flat[face | ir | p] = True
    # heavy lids of shell above and below
    for sg in (1, -1):
        lid = s.ell((0, 1, 0), (16.6, 15.2, 16.6), p=2.3) & (Z * sg > (7.4 if sg > 0 else 9.4) - np.abs(X) * 0.18) & (Y > 2)
        s.put(lid, "Head", PLUM)
        s.paint(lid & (Z * sg < (9 if sg > 0 else 11) - np.abs(X) * 0.18), GOLD)
        s.paint(lid & (np.abs(X) % 6 < 1) & (Z * sg > 10), NIGHT)
    # crown of horns
    for x, h, r0 in ((0, 14, 2.6), (6.5, 11, 2.2), (12, 7, 1.9)):
        z0 = 14.5 - x * x * 0.045
        m = s.path([(x, 2, z0, r0), (x * 1.18, 0, z0 + h * 0.5, r0 * 0.75), (x * 1.3, 2.5, z0 + h, 0.6)], "Horns", VIOLET, over=False)
        s.paint(m & (s.T % 0.24 < 0.08), PLUM)
        s.paint(m & (s.T > 0.72), PINK, glow=True)
    # an old golden machine that tries to hold it: two rings, runes, four stones
    ring = s.disc((0, -3, 0), 1, 25, 3, "Head_ring", GOLD, r0=22.4, over=False)
    s.paint(ring & (np.hypot(X, Z) < 23.4), DGOLD)
    aa = np.degrees(a)
    s.paint(ring & ((np.abs(aa) % 15) < 3.2) & (np.hypot(X, Z) > 23.2) & (np.hypot(X, Z) < 24.8), INK)
    for x, z in ((17.4, 16.4), (17.4, -16.4)):
        s.box((x - 3, -6, z - 3), (x + 3, 0, z + 3), "Head_ring", DGOLD)
        s.box((x - 2, -7, z - 2), (x + 2, 1, z + 2), "Head_ring", GOLD)
        s.ell((x, 1.6, z), (2, 1.6, 2), "Head_ring", PINK, glow=True)
    # a heavy golden lid that hangs over the eye
    lid = (r <= 13.4) & (Z >= 7.5 - np.abs(X) * 0.12) & (Y >= 10) & (Y <= 18)
    s.put(lid, "Head", PLUM)
    s.paint(lid & (Z < 9.4 - np.abs(X) * 0.12), GOLD)
    s.paint(lid & (np.abs(X) % 5 < 1) & (Z > 9.4), NIGHT)
    for x in (22, 26):
        s.box((14, -4, -1), (23, -2, 1), "Head_ring", DGOLD, over=False)
    # arms of the void
    for n, pts in ((1, [(6, 2, -13, 3), (9, 4, -21, 2.6), (15, 6, -27, 2), (21, 6, -27, 1.5), (22, 6, -23, 1)]), (3, [(9, -5, -11, 3), (15, -10, -20, 2.6), (20, -14, -29, 2), (16, -17, -34, 1.5), (12, -17, -31, 1)]),
                   (5, [(3, -7, -12, 3), (4, -13, -23, 2.6), (7, -18, -33, 2), (12, -18, -37, 1.4), (15, -18, -34, 1)])):
        m = s.curl(pts, f"Arm{n}", [PLUM, PLUM, VIOLET, VIOLET, "B050F0"], tip=(PINK, 0.16), tipglow=True)
        s.paint(m & (s.T % 0.12 < 0.035) & (s.T < 0.8), NIGHT)
    s.mirror({"Arm1": "Arm2", "Arm3": "Arm4", "Arm5": "Arm6"})
    s.paint(p & (X >= -2) & (X <= -1) & (Z >= 1) & (Z <= 2), "FFFFFF", flat=True)
    for x, z in ((-5, 4), (-6, 4), (-5, 5), (5, -5), (4, 6), (-4, -6)):
        s.paint(ir & (X == x) & (Z == z), "FFFFFF", flat=True)
    s.crumbs()


TWEAKS["Eye of the Void"] = fish(eye_of_the_void, (0, -21, -39), (27, 18, 32), res=71, view="front", tones={"grain": 0.25, "scales": 0, "rays": 0})


# ================================================================================================ 6 The Dreamer
def the_dreamer(s):
    X, Y, Z = s.X, s.Y, s.Z
    FUR, SHADE, GOLD, DGOLD, LILAC, VIOLET, NIGHT, STAR = "FAF6FF", "D6C8F4", "FFD24A", "D08A2C", "B79CFF", "7E5CE6", "3A2A8C", "FFF3A0"
    # wings like a night sky: a violet edge, a dark middle, a golden moon in each
    def wing(poly, piece, yb, moon, r):
        yy = np.round(yb - X * 0.22)
        m = s.inside(poly, X, Z) & (Y >= yy - 1) & (Y <= yy) & (X > 0)
        s.put(m, piece, NIGHT, over=False)
        m &= s.pick(piece)
        p2 = m.any(1)
        dist = nd.distance_transform_edt(p2)[:, None, :] * np.ones(s.g.shape)
        s.paint(m & (dist < 11), "4E38B0")
        s.paint(m & (dist < 7.5), VIOLET)
        s.paint(m & (dist < 4.2), LILAC)
        s.paint(m & (dist < 1.6), GOLD)
        ang = np.degrees(np.arctan2(Z - 2, X))
        s.paint(m & (dist >= 1.6) & (dist < 7.5) & (np.abs(ang) % 9 < 1.8), "5A3EC0")
        x, z = moon
        d = np.hypot(X - x, Z - z)
        s.paint(m & (d < r + 2.4), DGOLD)
        s.paint(m & (d < r + 1.2), "1E1650", flat=True)
        cres = m & (d < r) & (np.hypot(X - x - r * 0.55, Z - z - r * 0.35) > r * 0.85)
        s.paint(cres, STAR, glow=True)
        s.paint(m & (np.abs(X - x - r * 0.45) + np.abs(Z - z - r * 0.25) < 1.2), "FFFFFF", flat=True)
        return m
    up = [(4, 4), (8, 16), (17, 27), (28, 34), (38, 35), (42, 30), (39, 21), (34, 13), (31, 5), (24, 0), (12, -3), (4, -3)]
    lo = [(4, -2), (14, -3), (25, -1), (31, -6), (30, -15), (33, -24), (27, -23), (24, -31), (18, -25), (11, -20), (6, -10)]
    wing(lo, "Wing1_1", -5, (21, -12.5), 4.6)
    w = wing(up, "Wing1_0", -2, (27, 20), 6.4)
    for x, z in ((14, 13), (17, 8), (36, 28), (22, 7), (13, 19), (19, 25)):
        for q in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            s.paint(w & (X == x + q[0]) & (Z == z + q[1]), "FFFFFF" if q == (0, 0) else "9C84FF", flat=True)
    # body: a robe of night with a hem of cloud, arms, a big fluffy collar
    robe = s.path([(0, 0, 2, 6), (0, 0, -8, 7), (0, -1, -18, 5.6), (0, -3, -26, 3.4), (0, -6, -32, 1.6), (0, -3, -36, 1)], "Tail1_0", VIOLET, over=True)
    s.put(robe & (s.T > 0.5), "Tail1_1", VIOLET)
    s.paint(robe & (s.T > 0.30), "5A3EC0")
    s.paint(robe & (s.T > 0.52), NIGHT)
    s.paint(robe & (s.T % 0.17 < 0.035), GOLD)
    s.paint(robe & (s.T > 0.9), STAR, glow=True)
    for x, z in ((3, -5), (0, -10), (4, -14), (1, -19), (2, -25)):
        o = s.outer(1, 1, robe)
        i = s.cell(x, 0, z)
        if o[i[0], i[2]] > 0:
            s.g.col[i[0], o[i[0], i[2]], i[2]] = vf.hexrgb("FFFFFF")
    for a in range(0, 360, 36):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
        s.ell((c * 6.5, d * 5.4, 2.5 + (a // 36 % 2)), (3.1, 3.1, 2.8), "Head_fur", FUR if a // 36 % 2 else SHADE)
    # head
    s.ell((0, 1, 14), (12.6, 10, 11), "Head", FUR, p=2.1)
    h = s.pick("^Head$")
    s.paint(h & (Z < 7), SHADE)
    s.ell((9.5, 2, 6.5), (3.4, 4, 3), "Head_fur", FUR)
    s.ell((0, 9, 23), (2.4, 2.4, 2), "Head_fur", FUR)
    s.path([(3, 7, 23, 2), (6.5, 6, 22.5, 1.6), (9, 4, 21, 1)], "Head_fur", FUR)
    # antennae like golden feathers
    m = s.path([(5, 1, 23, 1.2), (8, 1, 30, 1), (14, 1, 35, 0.8), (19, 1, 34, 0.7)], "Antenna", DGOLD)
    for t in np.arange(0.25, 1.0, 0.13):
        q = smooth([(5, 1, 23, 1.2), (8, 1, 30, 1), (14, 1, 35, 0.8), (19, 1, 34, 0.7)], 101)[int(t * 100)]
        s.path([(q[0], 1, q[2], 0.6), (q[0] - 1.5 + 2 * t, 1, q[2] + 3.6 - 2 * t, 0.6)], "Antenna", GOLD, over=False)
        s.path([(q[0], 1, q[2], 0.6), (q[0] + 2.6, 1, q[2] - 2.6 + t, 0.6)], "Antenna", GOLD, over=False)
    # a crescent moon stands on its brow
    d1, d2 = np.hypot(X, Z - 30), np.hypot(X, Z - 33.5)
    moon = (d1 <= 7) & (d2 > 6.2) & (np.abs(Y - 3) <= 1)
    s.put(moon, "Crown", GOLD)
    s.paint(moon & (d1 > 6), DGOLD)
    s.ell((0, 3, 30), (1.7, 1.7, 2.6), "Crown", STAR, glow=True, p=1.2)
    # arms round a dream
    s.curl([(7, 2, 0, 2.2), (11, 7, -4, 2), (9, 12, -7, 1.8), (6, 13, -7.5, 1.6)], "Arm1", [FUR, FUR, SHADE, FUR], joints=(0.5,), over=True)
    s.mirror({"Wing1": "Wing2", "Arm1": "Arm2"})
    s.ell((0, 12.5, -5), (5.6, 5.6, 5.6), "Jewel", "A58CFF", clear=True, over=False)
    s.g.glass["Head"] = 45
    st = np.abs(X) ** 0.62 + np.abs(Z + 5) ** 0.62 <= 4.6 ** 0.62
    s.put(st & (Y > 11) & (Y <= 18.6), "Jewel", STAR, glow=True)
    # dreaming eyes: half closed, a star in each
    fc = s.pick("^Head$")
    for sd in (1, -1):
        s.eye(0, 14, 4.5, iris="7A4AF0", pupil="24146A", front=True, x=6 * sd, only=fc, bulge=2)
        on = s.pick("^(Eye|Head)")
        pal = {"L": ("C8B2FF", "flat"), "k": ("4A2E9A", "flat"), "g": ("FFE45A", "flat")}
        s.decal(["  LLLLL  ", " LLLLLLL ", "LkkkkkkkL", "k       k"], pal, (6 * sd - 4, 20), ax=1, only=on)  # a soft lid, a round lash line
        s.decal(["k"], pal, (11 * sd, 18), ax=1, only=on)
        s.decal([" g ", "ggg", " g "], pal, (6 * sd - 1, 14), ax=1, only=on)
    s.decal(["k     k", " kk kk ", "  kkk  "], {"k": ("4A2E9A", "flat")}, (-3, 9), ax=1, only=fc)
    s.decal(["pp"], {"p": ("FFB4E0", "flat")}, (-10, 8), ax=1, only=fc)
    s.decal(["pp"], {"p": ("FFB4E0", "flat")}, (9, 8), ax=1, only=fc)
    s.crumbs()


TWEAKS["The Dreamer"] = fish(the_dreamer, (0, -16, -38), (43, 20, 39), res=62 * 86 // 62, view="front", tones={"grain": 0.25, "scales": 0, "rays": 0.4})


# ================================================================================================ 7 Abyssal Titan
def abyssal_titan(s):
    X, Y, Z = s.X, s.Y, s.Z
    SKIN, DARK, LITE, STONE, STONED, ROOF, PINK, BONE = "3A2870", "221848", "5C44A8", "6C6490", "463E6C", "8C4CFF", "FF40C0", "E6DCF4"
    body = s.loft([(37, 4, 6, 3, 3), (34, 4, 10, 6, 6), (26, 2, 14, 10, 10), (14, 0, 15.4, 12, 13), (2, 0, 14.6, 12, 13), (-10, 0.6, 11.6, 10, 11), (-21, 2, 7.6, 7, 7.4), (-30, 3.6, 4, 4.4, 4.4), (-36, 4.6, 2.4, 3.6, 3.6)], "B", SKIN, p=2.7)
    F = s.F.copy()
    s.paint(body & (F > 0.7), DARK)
    s.paint(body & (F < -0.45), LITE)
    s.paint(body & (F < -0.45) & (Z % 3 < 1), SKIN)
    # armour plates along the side, each with a bright upper edge
    pl = (Y + 60 + np.abs(F) * 3) % 9
    s.paint(body & (np.abs(F) < 0.62) & (pl < 1), DARK)
    s.paint(body & (np.abs(F) < 0.62) & (pl >= 8), LITE)
    # the mouth is a gate: open, with a portcullis of teeth and light behind it
    s.cut(body & (Y > 17) & (Z < 2) & (Z > -5 - (Y - 17) * 0.12))
    y2 = Y[:, :, 0]
    s.ell((0, 17, -2.5), (12.6, 2, 5), "Head_gate", "2A0E3E")
    s.ell((0, 19, -2.5), (7, 1.6, 2.6), "Head_gate", PINK, glow=True)
    jaw = s.loft([(39, -7, 7, 3, 3), (36, -7.6, 10.6, 3.6, 4), (28, -9, 14.4, 5, 5), (18, -8.4, 15, 5, 5)], p=2.8)
    s.put(jaw & (Z < -4.5), "B", SKIN)
    jaw &= s.solid & (Z < -4.5) & (Y > 17)
    s.paint(jaw & (Z > -7), LITE)
    jt = s.top2d(jaw)
    jf = nd.binary_fill_holes(~np.isnan(jt)) & (y2 > 18)
    s.paint(jaw & nd.binary_erosion(jf, iterations=2)[:, :, None] & (Z > -6), "7A2058")
    s.teeth(rings(jf | (y2 <= 18), 2) & jf & (y2 > 19), np.nan_to_num(jt), 1, 4, 5, col=BONE, root="A898CC")
    up = s.outer(-1, 2, body & s.solid & (Y > 17) & (Z > 1))
    uz = np.where(up >= 0, (up - 2) + s.lo[1], 0)
    uf = (up >= 0) & (y2 > 18)
    s.teeth(rings(uf | (y2 <= 18), 2) & uf, uz, -1, 4, 5, col=BONE, root="A898CC")
    # two tusks from the lower jaw
    s.path([(12.5, 32, -7, 2.4), (14.5, 37, -2, 2), (13.5, 39.5, 5, 1.5), (11.5, 39.5, 10, 0.7)], "Teeth", BONE)
    s.paint(s.pick("Teeth") & (np.abs(X) > 11) & (Z < -4), "A898CC")
    # runes on its side
    R = [["  p  ", " p p ", "p p p", " p p ", "  p  "], ["p   p", " p p ", "  p  ", "ppppp"], [" ppp ", "p   p", "  p  ", "p   p", " ppp "], ["  p  ", " ppp ", "p p p", "  p  "], ["p p", " p ", "p p"]]
    for i, y in enumerate((13, 6, -1, -8, -15)):
        s.decal(R[i], {"p": (PINK, "glow")}, (y, 3 - (i > 2)))
    # the drowned castle on its back
    def wall(y0, y1, z1, hw, piece="Spine1_0_keep"):
        w = s.box((-hw, y0, 4), (hw, y1, z1), piece, STONE, over=False)
        s.box((-hw - 1, y0 - 1, z1), (hw + 1, y1 + 1, z1 + 1), piece, STONED, over=False)
        t = s.box((-hw - 1, y0 - 1, z1 + 2), (hw + 1, y1 + 1, z1 + 3), over=False)
        t &= (np.abs(X) >= hw) | (Y <= y0) | (Y >= y1)
        s.put(t & (((np.abs(X) // 2 + (Y - y0) // 2) % 2) == 0), piece, STONE, over=False)
        s.paint(w & (Z % 4 == 0), STONED)
        s.paint(w & (Z % 4 != 0) & (((Y + X + (Z // 4) * 3) % 6) == 0), STONED)
        return w
    def tower(x, y, r, z0, z1, h, piece):
        q = np.maximum(np.abs(X - x), np.abs(Y - y)) + 0.45 * np.minimum(np.abs(X - x), np.abs(Y - y))
        c = (q <= r * 1.15) & (Z >= z0) & (Z <= z1)
        s.put(c, piece, STONE, over=False)
        s.paint(c & s.pick(piece) & (Z % 5 == 0), STONED)
        s.put((q <= (r + 1) * 1.15) & (Z > z1) & (Z <= z1 + 1), piece, STONED, over=False)
        rr = (r + 1.8) * (1 - (Z - z1 - 2) / h)
        k = (q <= rr * 1.15) & (Z >= z1 + 2) & (Z <= z1 + 2 + h)
        s.put(k, piece, ROOF, over=False)
        s.paint(k & s.pick(piece) & ((Z - z1) % 3 == 0), "5A28C0")
        s.box((round(x), round(y), z1 + h), (round(x), round(y), z1 + h + 3), piece, "FFD070", over=False)
        for z in range(int(z0) + 5, int(z1) - 1, 7):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + dx * r) < 0 and x > 0 and False:
                    continue
                a = np.abs((X - x) * dx + (Y - y) * dy - r) < 1.2
                b = np.abs((X - x) * dy + (Y - y) * dx) < 0.6
                s.paint(c & a & b & (Z >= z) & (Z <= z + 2), PINK, glow=True)
    P0, P1 = "Spine1_0_keep", "Spine1_2_keep"
    wall(-8, 14, 16, 8)
    tower(0, 3, 5, 14, 29, 12, P0)
    tower(8.5, 13, 3, 6, 20, 9, P0)
    tower(8.5, -7, 3, 6, 22, 9, P0)
    for y in (-3, 2, 7):
        for z in (10,):
            m = s.pick("keep") & (np.abs(Y - y) <= 1) & (Z >= z) & (Z <= z + 3) & (np.abs(X) > 7) & (np.abs(X) < 9)
            s.paint(m, PINK, glow=True)
    m = s.pick("keep") & (Y > 13) & (np.abs(X) <= 2) & (Z <= 15)
    s.paint(m, "160C30")
    s.box((-4, -19, 5), (4, -13, 12), P1, STONE, over=False)
    tower(0, -17, 3, 10, 17, 8, P1)
    # weed and coral on the stones
    for x, y, z, h in ((9, 4, 15, 5), (9, -2, 14, 4), (6, 15, 15, 5)):
        for k in range(h):
            s.box((x + (k // 2 % 2), y, z - k), (x + (k // 2 % 2), y + (k % 2), z - k), P0, "3CC8A0", over=False)
    # brow, eye
    s.eye(24, 7, 3.8, iris=PINK, pupil="160A24", lid=0.3)
    # tail and fins: ragged sheets with bright rays
    t = s.yz([(-33, 9), (-38, 18), (-44, 26), (-42, 16), (-45, 14), (-41, 8), (-45, 3), (-41, 1), (-45, -6), (-42, -8), (-44, -17), (-38, -10), (-33, 0)], -1, 1, "B_fin", SKIN, over=False)
    s.cut(t & s.edge2d(t, 0) & (np.abs(X) > 0))
    s.paint(t & (np.degrees(np.arctan2(Z - 4, -(Y + 28))) % 13 < 4), LITE)
    s.paint(t & s.edge2d(t, 0), ROOF)
    w = s.xy([(12, 12), (19, 8), (26, -2), (31, -14), (25, -10), (23, -14), (18, -7), (15, -9), (11, 0)], lambda x, y: -8 - (x - 12) * 0.5, 2, "Fin_pectoral_L", SKIN, over=False)
    s.paint(w & ((X + Y * 0.7) % 5 < 1.6), LITE)
    s.paint(s.rim(w), ROOF)
    s.mirror()
    # its chain broke long ago; the anchor still hangs from its lip
    for i in range(6):
        a = (0, 33 - i * 0.5, -12 - i * 2.4)
        a = [round(v) for v in a]
        s.box((-1 if i % 2 else 0, a[1] - (0 if i % 2 else 1), a[2] - 1), (1 if i % 2 else 0, a[1] + (0 if i % 2 else 1), a[2] + 1), "Head_chain", "9A92B8", over=False)
    A = "B8B0D4"
    s.box((-1, 29, -36), (1, 31, -26), "Head_chain", A)
    s.box((-1, 26, -28), (1, 34, -27), "Head_chain", A)
    s.path([(0, 23, -31, 1), (0, 25.5, -35, 1.4), (0, 30, -37, 1.4), (0, 34.5, -35, 1.4), (0, 37, -31, 1)], "Head_chain", A)
    s.seg([14, -10, -18, -26, -33])
    s.crumbs()


TWEAKS["Abyssal Titan"] = fish(abyssal_titan, (0, -46, -40), (32, 42, 48), res=88, tones={"grain": 0.15, "scales": 0, "rays": 0.2, "dither": 0, "light": 0.8, "edge": 0.6})


# ================================================================================================ 8 Rainbow Leviathan
RAINBOW = ["FF3E8E", "FF5A4A", "FF962E", "FFD63C", "7EE04A", "2CD0A0", "34C8FF", "4A82FF", "8A5CFF", "D452F0"]


def rainbow_leviathan(s):
    X, Y, Z = s.X, s.Y, s.Z
    GOLD, DGOLD, CREAM = "FFD84A", "D8922C", "FFF6DC"
    pts = [(0, 20, 15, 6), (0, 14, 7, 6.6), (0, 9, -3, 7.4), (0, 0, -10, 8), (0, -10, -7, 7.6), (0, -16, 3, 7), (0, -23, 9, 6.2), (0, -31, 5, 5.2), (0, -36, -4, 4.4), (0, -43, -8, 3.4), (0, -50, -4, 2.4)]
    # the frill first (thin, behind everything), then the body over it
    big = [(x, y, z, r + 6.5 - 3 * (i / 10)) for i, (x, y, z, r) in enumerate(pts)]
    s.path(big)
    T = s.T
    q = smooth(pts, 201)
    tan = np.gradient(q[:, 1:3], axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    ix = np.clip((T * 200).round().astype(int), 0, 200)
    upy, upz = tan[ix, 1], -tan[ix, 0]  # to the back side of the path (it runs to -y)
    back = s.D[..., 1] * upy + s.D[..., 2] * upz
    # frill
    m = (s.R <= 1) & (np.abs(X) <= 0) & (back > 0.35)
    wavy = s.R < 0.9 + 0.1 * np.sin(T * 130)
    s.put(m & wavy, "B_fin", "FFFFFF")
    n = len(RAINBOW)
    def bow(mask, T, dark=0.0, light=0.0, off=0.0):
        k = np.clip(((T + off) * n * 1.0), 0, n - 0.01)
        for i in range(n):
            c = RAINBOW[i]
            c = mixc(c, "1A1040", dark) if dark else mixc(c, "FFFFFF", light) if light else c
            s.paint(mask & (k.astype(int) == i), c)
    fr = s.pick("B_fin")
    bow(fr, T, light=0.35)
    bow(fr & ((T * 60) % 1 < 0.4), T, light=0.0)
    s.paint(fr & (s.R > 0.86), GOLD)
    b = s.path(pts, "B", "FFFFFF", p=2.3)
    T = s.T.copy()
    D = s.D
    ix = np.clip((T * 200).round().astype(int), 0, 200)
    back = D[..., 1] * tan[ix, 1] - D[..., 2] * tan[ix, 0]
    ring = (T * 62) % 1
    row = np.floor(T * 62)
    around = np.arctan2(np.abs(D[..., 0]), back)
    bow(b, T)
    sc = ((around * 2.6 + 0.5 * (row % 2)) % 1)
    bow(b & (ring < 0.34) & (sc > 0.25), T, dark=0.16)
    bow(b & (ring > 0.7) & (sc < 0.7), T, light=0.18)
    bel = b & (back < -0.42)
    s.paint(bel, CREAM)
    s.paint(bel & (ring < 0.3), "F0CFA0")
    s.paint(b & (np.abs(back + 0.42) < 0.09), GOLD)
    # tail: a peacock fan
    tc = (Y + 48, Z + 4)
    r, a = np.hypot(*tc), np.degrees(np.arctan2(tc[1], -tc[0]))
    fan = (np.abs(X) <= 0) & (np.abs(a - 8) < 82) & (r < 17.5 - 1.6 * ((a + 90) % 16 < 4)) & (r > 1)
    s.put(fan, "B_fin", "FFFFFF", over=False)
    fan &= s.pick("B_fin") & (Y < -45)
    k = np.clip(((a + 74) / 164 * n).astype(int), 0, n - 1)
    for i in range(n):
        s.paint(fan & (k == i), RAINBOW[i])
        s.paint(fan & (k == i) & (r > 11), mixc(RAINBOW[i], "FFFFFF", 0.4))
    s.paint(fan & (np.abs(((a + 90) % 16) - 1.6) * np.pi / 180 * r < 0.6) & (r > 5), GOLD)
    s.paint(fan & s.edge2d(fan, 0) & (r > 8), GOLD)
    # head: a sea dragon
    hd = s.loft([(43, 17, 4.4, 2.6, 2.4), (40, 17, 6, 4, 3.4), (34, 17.6, 6.6, 5, 4), (29, 18.6, 8.4, 8, 5.4), (22, 19, 9, 9, 7.6), (16, 18, 7, 7, 7.4), (13, 16, 5.6, 5.4, 6)], "Head", RAINBOW[0], p=2.7)
    F = s.F.copy()
    s.paint(hd & (F > 0.55), "D8246E")
    s.paint(hd & (F < -0.05) & (Y > 24), CREAM)
    s.paint(hd & (Y < 18) & ((Y + Z) % 4 < 1.5), "FF7A6A")
    s.ell((3.2, 41, 20.4), (2, 2, 1.4), "Head", "FF7AB2")
    s.decal(["k"], {"k": "5A0E30"}, (43, 20), only=s.solid)
    # open mouth with small teeth
    s.cut(hd & (Y > 28) & (Z < 15.6) & (Z > 13.4 - (Y - 28) * 0.25))
    jw = s.loft([(41, 11, 3.8, 1.6, 1.8), (36, 11.6, 5.4, 1.8, 2.4), (28, 13, 6.4, 2, 3), (22, 14, 6, 2, 3)], "Head", CREAM, over=False)
    s.paint(jw & (s.F > 0.1), "C83060")
    for y in (40, 37, 34, 31):
        for z in (14.6, 13.6):
            m2 = (np.abs(Y - y) <= 0.6) & (np.abs(Z - z) <= 0.6) & (np.abs(np.abs(X) - 4.87) < 0.6)
            s.put(m2, "Teeth", "FFFFFF")
    s.eye(27, 20.5, 4.87, iris="34C8FF", pupil="140A28")
    # golden horns, whiskers, mane of flames
    h = s.path([(4, 22, 26, 2.2), (6, 17, 32, 1.9), (9, 14, 38, 1.4), (8, 15, 44, 0.8)], "Horns", GOLD)
    s.paint(h & (s.T % 0.2 < 0.07), DGOLD)
    s.path([(7.4, 15, 34, 1.3), (11, 10, 37, 1), (13, 9, 41, 0.6)], "Horns", GOLD, over=False)
    s.crystal((0, 30, 25), (0, 32, 33), 2.4, "Crown", light="66F4FF", main="66F4FF", dark="66F4FF", glow=True)
    s.ell((0, 30, 26), (3, 3, 1.6), "Crown", GOLD)
    w = s.curl([(5, 40, 17, 1.3), (10, 42, 15, 1.2), (14, 38, 14, 1), (16, 32, 17, 0.8)], "Whisker", ["34C8FF", "A8ECFF"], joints=())
    for i, (x, y, z, dy, dz) in enumerate(((4, 16, 27, -14, 8), (6.5, 15, 22, -16, 5), (7.5, 14, 17, -15, 1), (6.5, 14, 12, -13, -3))):
        c = RAINBOW[(2, 3, 5, 6)[i]]
        m = s.path([(x, y + 2, z, 2.6), (x + 3, y + dy * 0.5, z + dz * 0.4, 2.4), (x + 4, y + dy, z + dz, 0.7)], "Head_mane", c, over=False)
        s.paint(m & (s.T > 0.55), mixc(c, "FFFFFF", 0.45))
        s.paint(m & (s.D[..., 2] > 0.5), mixc(c, "FFFFFF", 0.25))
    # wide wings of fins
    P = [(6, 8), (13, 8), (22, 3), (31, -6), (27, -7), (28, -12), (22, -10), (21, -15), (16, -11), (13, -13), (7, -3)]
    zf = lambda x, y: -4 + (x - 6) * 0.8  # noqa: E731
    f = s.xy(P, zf, 2.4, "Fin_pectoral_L", "34C8FF", over=False)
    a = np.degrees(np.arctan2(X - 6, Y + 40 * 0 + 60 - 60 + 4 + 0 * X))
    a = np.degrees(np.arctan2(-(Y - 6), X - 4))
    k = np.clip((a / 80 * 7).astype(int), 0, 6)
    for i in range(7):
        s.paint(f & (k == i), RAINBOW[2 + i])
    s.paint(f & ((a / 80 * 7) % 1 < 0.22), GOLD)
    s.paint(s.rim(f), GOLD)
    s.mirror()
    # cut into joints along the body
    s.seg([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2], by=1 - T, head=None)
    # the tail fan stays "Spine1_0_fin" (FishMoves gives it the last piece of the spine); the bits of the back crest that got
    # the same name go to the piece of the body they sit on
    g = s.g
    stray = s.pick("^Spine1_0_fin$") & ~fan
    near = nd.distance_transform_edt(~s.pick(r"^Spine1_\d+$"), return_distances=False, return_indices=True)
    g.id[stray] = g.id[tuple(near)][stray]
    s.crumbs()


TWEAKS["Rainbow Leviathan"] = fish(rainbow_leviathan, (0, -67, -24), (32, 45, 46), res=92, tones={"grain": 0.15, "scales": 0, "rays": 0.4})


# ================================================================================================ 9 Nessie
def nessie(s):
    X, Y, Z = s.X, s.Y, s.Z
    SKIN, DARK, LITE, BELLY, MOSS, STONE, STONED, RUNE = "3E8E66", "22483C", "63B083", "C4E8BC", "7CB83C", "8E98A0", "5E6874", "8CFFE6"
    pts = [(0, 21, 36, 4), (0, 20, 27, 4.2), (0, 18, 17, 5.4), (0, 12, 8, 8), (0, 2, 3, 11.4), (0, -10, 2.4, 12), (0, -21, 3, 8.6), (0, -31, 5, 5), (0, -41, 10, 2.8), (0, -48, 16, 1.4)]
    b = s.path(pts, "B", SKIN, p=2.2)
    T = s.T.copy()
    q = smooth(pts, 201)
    tan = np.gradient(q[:, 1:3], axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    ix = np.clip((T * 200).round().astype(int), 0, 200)
    back = s.D[..., 2] * -tan[ix, 0] + s.D[..., 1] * tan[ix, 1]
    ring = np.floor(T * 74)
    s.paint(b & (back > 0.72), DARK)
    wav = 0.08 * ((ring // 2) % 2)
    s.paint(b & (back < -0.22 - wav), LITE)
    bel = b & (back < -0.42 - wav)
    s.paint(bel, BELLY)
    s.paint(bel & (ring % 3 == 0), "9CCB9C")
    # old spots on the flank, two sizes
    for y, z, r in ((8, 6, 2.2), (2, 8, 3), (-6, 6, 2.4), (-13, 8, 3), (-20, 5, 2), (-26, 6, 1.6), (17, 14, 1.6), (18.5, 21, 1.4), (-2, 2, 1.4), (-10, 1, 1.6)):
        d = np.hypot(Y - y, Z - z)
        s.paint(b & (d < r + 0.9) & (np.abs(X) > 3), LITE)
        s.paint(b & (d < r) & (np.abs(X) > 3), DARK)
    # fin down the neck and on the tail
    s.path([(x, y, z, r + 4.2) for x, y, z, r in pts])
    fr = (s.R <= 0.88 + 0.12 * ((np.floor(T * 0 + s.T * 40)) % 2)) & (np.abs(X) <= 0) & (s.D[..., 2] * -tan[np.clip((s.T * 200).astype(int), 0, 200), 0] + s.D[..., 1] * tan[np.clip((s.T * 200).astype(int), 0, 200), 1] > 0.35)
    fr &= (s.T < 0.36) | (s.T > 0.74)
    TT = np.where(b, T, s.T)
    s.put(fr, "B_fin", MOSS, over=False)
    s.paint(s.pick("B_fin") & (s.R > 0.8), "C8E86A")
    # head
    hd = s.loft([(39, 36.5, 3.4, 2, 2.4), (36, 37, 4.6, 3, 3), (31, 38, 5, 3.6, 3.6), (27, 39.6, 7, 6, 4.8), (22, 40, 7.6, 6.6, 6), (17, 39, 6, 5.6, 6), (14, 38, 3.4, 4, 4.6)], "Head", SKIN, p=2.5)
    F = s.F.copy()
    s.paint(hd & (F > 0.72), DARK)
    s.paint(hd & (F < -0.3), BELLY)
    s.line([(39, 36), (35, 35), (31, 35), (28, 36), (26, 38)], "1C3A30")
    s.decal(["k"], {"k": "1C3A30"}, (38, 39))
    s.decal(["pp"], {"p": "F08A9A"}, (28, 37))
    s.eye(25, 41, 3.5, iris="FFB62E", pupil="14201A")
    s.path([(3, 21, 46, 1.5), (4, 19, 50, 1.2), (4, 19.5, 53, 0.8)], "Horns", "EAD9A8", over=False)
    e = s.yz([(18, 41), (12, 48), (7, 49), (9, 44), (6, 42), (10, 39), (9, 35), (16, 36)], 7, 7, "Head_ear", MOSS, over=False)
    s.paint(e & s.edge2d(e, 0), "C8E86A")
    s.box((4, 16, 38), (7, 18, 41), "Head_ear", SKIN, over=False)
    # flippers
    for nm, P, z0 in (("Fin_flipperF_L", [(9, 8), (15, 6), (24, -2), (29, -12), (24, -12), (17, -7), (9, -3)], -4), ("Fin_flipperB_L", [(8, -14), (14, -16), (20, -23), (22, -31), (17, -29), (12, -23), (7, -21)], -4)):
        w = s.xy(P, lambda x, y: z0 - (x - 9) * 0.42, 3 if "F_" in nm else 2, nm, SKIN, over=False)
        s.paint(w & ((X + Y * 0.5) % 5 < 1.3), DARK)
        s.paint(s.rim(w), LITE)
    # an old ring of stones has grown onto its back, its runes still awake
    P = "B_stone"
    s.paint(b & (Z > 11) & (Y < 12) & (Y > -22) & ((np.floor(X / 2) + np.floor(Y / 2)) % 3 > 0), MOSS)
    def stone(x, y, h, w=1.5, l=2, z=11):
        m = s.box((x - w, y - l, z), (x + w, y + l, z + h), P, STONE, over=False)
        s.paint(m & ((Y - y >= l) | (Z == z + 7)), STONED)
        s.paint(m & (Z >= z + h), MOSS)
        return m
    stone(5, 6, 14)
    stone(5, -4, 14)
    lid = s.box((3, -7, 26), (7, 9, 28), P, STONED, over=False)
    s.paint(lid & (Z == 28), MOSS)
    stone(5.5, -14, 10)
    stone(0, -20, 8, w=2)
    for y, z in ((6, 21), (-4, 21), (-14, 18)):
        s.decal([" r ", "r r", "rrr", " r "], {"r": (RUNE, "glow")}, (y + 1, z), only=s.pick("stone"))
    s.box((-1, -8, 14), (1, -6, 17), P, STONE, over=False)
    for x, y in ((7, 1), (4, -9), (8, -9), (2, 10), (3, -17)):
        o = s.top2d(s.pick("^B$"))
        i = s.cell(x, y, 0)
        z = o[i[0], i[1]]
        s.box((x, y, z + 1), (x, y, z + 2), P, "3E8A3A", over=False)
        s.box((x, y, z + 3), (x, y, z + 3), P, "C878E8", over=False)
    # a scarf somebody knitted for it
    sc = s.path([(x, y, z, r + 1.3) for x, y, z, r in pts])
    m = sc & (s.T > 0.10) & (s.T < 0.155)
    s.put(m, "B_scarf", "D8324A")
    s.path([(4.5, 21, 24, 1.8), (6, 22, 18, 1.8), (6.4, 21, 12, 1.8)], "B_scarf2", "D8324A", over=False)
    a = np.arctan2(np.abs(X), Y - 20)
    sm = s.pick("scarf")
    s.paint(sm & (((a * 5) % 2 < 0.5) | (Z % 5 == 0)), "7E1834")
    s.paint(sm & (((a * 5 + 1) % 2 < 0.3) | (Z % 5 == 2)) & ~(((a * 5) % 2 < 0.5) | (Z % 5 == 0)), "FFD890")
    s.paint(s.pick("scarf2") & (Z < 12) & (Y % 2 == 0), "FFF0D0")
    s.mirror()
    m2 = s.pick("scarf2") & (X < 0)
    s.cut(m2)
    TT = np.where(s.pick("stone"), 0.0, TT)
    # joints follow the body line; stones and moss stay on the part they stand on
    s.path([(x, y, z, r + 22) for x, y, z, r in pts])
    G = np.where(b, T, s.T)
    st = s.pick("stone")
    G = np.where(st, np.interp(Y, [-24, -20, -10, 2, 12], [0.66, 0.62, 0.52, 0.42, 0.36]), G)
    G = np.where(st & (Y > -11), 0.45, G)
    s.seg([1 - v for v in (0.08, 0.2, 0.31, 0.52, 0.64, 0.74, 0.86)], by=1 - G, head="Head")
    s.crumbs()


TWEAKS["Nessie"] = fish(nessie, (0, -51, -20), (31, 41, 55), res=92, tones={"grain": 0.35, "scales": 0.5, "rays": 0.4})


# ================================================================================================ 10 Sunken Sun Turtle
def sunken_sun_turtle(s):
    X, Y, Z = s.X, s.Y, s.Z
    GOLD, LITE, AMBER, RED, BROWN, JADE, HOT, SKIN, SKIND = "FFB92E", "FFF0A6", "F0861E", "D8421A", "8A3A14", "1FA890", "FFE24A", "F08A34", "B8501E"
    cy, cz = -4, 6
    r, a = np.hypot(Y - cy, Z - cz), np.degrees(np.arctan2(Z - cz, Y - cy))
    up = Z > -5
    # the shell: a sun of stepped rings, thick in the middle, thin at the rim
    for R, hw, col in ((21, 3, BROWN), (20, 4, AMBER), (17, 7, RED), (15.4, 8, GOLD), (11, 11, BROWN), (10, 12, LITE), (7, 13, AMBER), (5.6, 14, HOT)):
        m = (r <= R + 0.35) & (np.abs(X) <= hw) & up
        s.put(m, "Head_shell", col)
    sh = s.pick("shell")
    s.paint(sh & (r > 17.4) & (r <= 20.35) & ((a % 15) < 5), LITE)
    s.paint(sh & (r > 11.4) & (r <= 15.75) & ((a % 30) < 3), BROWN)
    s.paint(sh & (r > 12.4) & (r <= 14.4) & (np.abs((a % 30) - 16.5) < 6), JADE)
    s.paint(sh & (r > 13) & (r <= 14) & (np.abs((a % 30) - 16.5) < 2.4), "8CF0D0")
    s.paint(sh & (r > 7.4) & (r <= 10.35) & ((a % 45) < 9), AMBER)
    core = sh & (r <= 5.95)
    s.paint(core, "FF7A1E", glow=True)
    s.paint(sh & (r <= 7.4) & (r > 5.95), BROWN)
    star = (np.abs(Y - cy) ** 0.7 + np.abs(Z - cz) ** 0.7) <= 5 ** 0.7
    s.paint(core & star, "FFFFB0", glow=True)
    # rays: long gold ones, short red ones between
    for k in range(16):
        t = math.radians(k * 22.5 + 0.01)
        if math.sin(t) * 24 + cz < -4:
            continue
        L, w = (31, 3.4) if k % 2 == 0 else (27, 2.6)
        u, v = (Y - cy) * math.cos(t) + (Z - cz) * math.sin(t), -(Y - cy) * math.sin(t) + (Z - cz) * math.cos(t)
        lim = w * (L - u) / (L - 20)
        m = (u > 19) & (u <= L) & (np.abs(v) <= np.maximum(lim, 0.5)) & (np.abs(X) <= (2 if k % 2 == 0 else 1)) & (Z > -4)
        s.put(m, "Head_shell", GOLD if k % 2 == 0 else RED, over=False)
        if k % 2 == 0:
            s.paint(m & (v > lim * 0.2), LITE)
        else:
            s.paint(m & (v > lim * 0.2), AMBER)
    # belly plate and rim
    s.loft([(18, -7, 6, 2, 3), (12, -7, 13, 3, 4), (-4, -7, 16, 3, 5), (-18, -7, 13, 3, 4), (-26, -7, 5, 2, 3)], "Head_plate", LITE, p=2.6, over=False)
    pl = s.pick("plate")
    s.paint(pl & (Z > -8), BROWN)
    s.paint(pl & (Z > -7) & ((np.floor((np.degrees(np.arctan2(X, Y - cy)) + 360) / 14)) % 2 == 0), GOLD)
    s.paint(pl & (Z < -9) & ((Y % 6 < 1) | (np.abs(X) < 1)), AMBER)
    # neck and head with a golden mask
    n = s.path([(0, 13, -5, 6), (0, 20, -1, 5.6), (0, 26, 3, 5.6)], "Neck", SKIN, over=False)
    s.paint(n & (s.D[..., 2] < -0.3), LITE)
    s.paint(n & (np.floor(s.T * 9) % 3 == 0), SKIND)
    s.put(s.path([(0, 16, -3.4, 7.2), (0, 18, -2.4, 7)], p=2.4), "Neck_ring", GOLD, over=False)
    s.paint(s.pick("Neck_ring") & ((np.degrees(np.arctan2(X, Z)) % 40) < 14), JADE)
    hd = s.loft([(43, 2, 3.2, 2, 3), (40, 3, 5.4, 4, 4.4), (35, 5, 8, 7, 6.4), (28, 6, 9.4, 8, 7.6), (22, 6, 7, 6.6, 6.4)], "Head", SKIN, p=2.6)
    F = s.F.copy()
    s.paint(hd & (F < -0.35), LITE)
    s.paint(hd & (F < -0.2) & (F > -0.45) & ((Y + Z) % 3 < 1), SKIND)
    s.paint(hd & (Y > 38), BROWN)
    s.paint(hd & (Y > 40) & (Z > 1), GOLD)
    s.line([(40, 0), (36, -1), (32, 0), (29, 2)], "6A1E10")
    s.eye(33, 6, 3.7, iris="18C0B0", pupil="201010")
    mk = hd & (F > 0.42)
    s.paint(mk, GOLD)
    s.paint(mk & (F < 0.58), BROWN)
    s.paint(mk & (np.abs(X) < 1.5), LITE)
    # a small sun on its brow
    for k in range(5):
        t = math.radians(30 + 30 * k)
        s.path([(math.cos(t) * 3, 31, 14 + math.sin(t) * 3, 1.3), (math.cos(t) * 8, 30, 14 + math.sin(t) * (10 if k == 2 else 8), 0.7)], "Crown", GOLD if k % 2 == 0 else RED, over=False)
    s.ell((0, 32, 14.5), (3.4, 2.4, 3.4), "Crown", GOLD)
    s.ell((0, 33.4, 14.5), (1.6, 2.2, 1.6), "Crown", "FF7A1E", glow=True)
    # flippers with gold edges and bands
    def flip(nm, P, z0, sl, cutx):
        w = s.xy(P, lambda x, y: z0 - (x - 11) * sl, 3, nm + "_0", SKIN, over=False)
        s.put(w & s.pick(nm) & (X > cutx), nm + "_1", SKIN)
        w &= s.pick(nm)
        s.paint(w & (((X - Y) % 7) < 2) & (((X + Y) % 6) < 3), SKIND)
        s.paint(w & (np.abs(X - cutx + 4) < 1.6), GOLD)
        s.paint(w & (np.abs(X - cutx + 4) < 0.6), JADE)
        s.paint(s.rim(w, 2, 2), GOLD)
        s.paint(s.rim(w), LITE)
    flip("Flip1", [(11, 12), (17, 15), (25, 13), (33, 5), (39, -7), (37, -10), (30, -4), (23, 0), (12, 0)], -7, 0.18, 25)
    flip("Flip3", [(10, -15), (16, -17), (22, -23), (25, -31), (21, -33), (15, -29), (8, -23)], -8, 0.12, 30)
    s.path([(0, -26, -7, 2.4), (0, -34, -8, 0.8)], "Tail1_0", SKIN, over=False)
    # weed of the deep, corals
    for x, y, z, h in ((13, 4, 3, 7), (13, -13, 1, 6), (5, 13, 7, 6)):
        for k in range(h):
            s.box((x + (k // 2) % 2, y - 1 + (k % 3 == 0), z - k), (x + 1 + (k // 2) % 2, y + 1 - (k % 2), z - k), "Head_weed", "3FA648" if k % 2 else "7CCB50", over=False)
    s.mirror({"Flip1": "Flip2", "Flip3": "Flip4"})
    s.crumbs()


TWEAKS["Sunken Sun Turtle"] = fish(sunken_sun_turtle, (0, -37, -16), (41, 45, 39), res=82, tones={"grain": 0.3, "scales": 0, "rays": 0.2})


# ================================================================================================ 11 Golden Kraken
def golden_kraken(s):
    X, Y, Z = s.X, s.Y, s.Z
    GOLD, LITE, DEEP, UMBER, CREAM, RUBY, INK = "F0B428", "FFE070", "C07A18", "7E4410", "FFF4CC", "FF3050", "2A1408"
    hd = s.loft([(0, 0, 1, 1, 1), (1, 0, 1, 1, 1)])
    # mantle: a tall golden dome leaning back, with ribs
    m = s.path([(0, 0, -5, 11.5), (0, 1, 3, 13), (0, -2, 13, 13.6), (0, -6, 24, 10.5), (0, -11, 33, 5), (0, -14, 38, 1.4)], "Head", GOLD, p=2.8)
    T = s.T.copy()
    ang = np.degrees(np.arctan2(X, Y + 2 + np.maximum(Z - 8, 0) * 0.35))
    rib = np.abs(ang) % 30
    s.paint(m & (Z > 9) & (rib < 4), DEEP)
    s.paint(m & (Z > 9) & (rib >= 4) & (rib < 9), LITE)
    band = m & (np.abs(Z - 10.5 + np.abs(X) * 0.12) <= 1.6)
    s.paint(band, UMBER)
    s.paint(band & (np.abs(Z - 10.5 + np.abs(X) * 0.12) <= 0.7), LITE)
    for a0 in (-60, -30, 30, 60):
        s.paint(band & (np.abs(ang - a0) < 6), "38B8FF" if abs(a0) == 30 else "3CE0A0")
    s.paint(m & (Z < -4), DEEP)
    # ruby in a golden sun on its brow
    s.gear((0, 12, 17), 1, 4.2, 8, 5, "Head_gem", GOLD, tooth=1.8)
    s.disc((0, 13, 17), 1, 3.4, 5, "Head_gem", UMBER)
    s.crystal((0, 13, 17), (0, 18, 17), 2.8, "Head_gem", light=RUBY, main=RUBY, dark=RUBY, glow=True, over=True, tip=0.6)
    # side fins like fans of coin gold
    f = s.xz([(9, 16), (16, 20), (22, 27), (23, 33), (18, 34), (12, 35), (6, 33)], -8, -7, "Fin_mantle_L", LITE, over=False)
    s.paint(f & (np.degrees(np.arctan2(Z - 18, X - 4)) % 14 < 5), DEEP)
    s.paint(f & s.edge2d(f, 1), CREAM)
    # arms
    cols = [GOLD, GOLD, GOLD, "F8C848", LITE]
    def arm(n, pts):
        w = s.curl(pts, f"Arm{n}", cols, over=False, p=3.4)
        Tt, D = s.T, s.D
        s.paint(w & (np.floor(Tt * 20) % 5 == 0) & (D[..., 2] > 0.1), DEEP)
        return w, Tt, D
    A = {1: [(9, 6, -7, 4), (18, 9, -13, 3.6), (28, 9, -9, 3.1), (31, 8, 1, 2.6), (27, 7, 8, 2), (22, 7, 6, 1.4)], 3: [(10, 0, -9, 4), (20, -1, -16, 3.5), (30, -2, -19, 3), (38, -2, -14, 2.3), (38, -2, -8, 1.7), (34, -2, -7, 1.2)],
         5: [(5, 7, -9, 4), (9, 14, -17, 3.4), (16, 19, -20, 2.8), (23, 20, -17, 2.2), (23, 20, -12, 1.6), (19, 20, -11, 1.1)], 7: [(7, -8, -8, 4), (15, -14, -16, 3.4), (26, -18, -19, 2.8), (31, -19, -13, 2), (28, -19, -9, 1.4)]}
    for n, pts in A.items():
        w, Tt, D = arm(n, pts)
        q = smooth(pts, 201)
        low = {1: D[..., 0] * -0.2 - D[..., 2] * 0.4 + D[..., 1], 3: D[..., 1], 5: D[..., 1] * 0.7 + D[..., 2] * 0.0, 7: -D[..., 2]}[n]
        s.paint(w & (low > 0.62), CREAM)
        s.paint(w & (low > 0.80) & (np.floor(Tt * 20) % 4 == 2), "E89A50")
    s.mirror({"Arm1": "Arm2", "Arm3": "Arm4", "Arm5": "Arm6", "Arm7": "Arm8"})
    # face: two big clever eyes under golden brows
    fc = s.pick("^Head$")
    for sd in (1, -1):
        s.eye(0, 3, 4.5, iris="FF7A1E", pupil=INK, front=True, x=6 * sd, only=fc)
    for sd in (1, -1):
        for x in range(1, 12):
            z = 7.6 + (x - 1) * 0.2
            o = s.outer(1, 1)
            i = s.cell(sd * x, 0, z)
            y = o[i[0], i[2]]
            for k in range(2):
                for d in (0, 1):
                    u = (i[0], y + d, i[2] + k)
                    s.g.id[u] = s.g.piece("Head")
                    s.g.col[u] = vf.hexrgb(UMBER if k == 0 else LITE)
                    s.g.flat[u] = False
    s.decal(["k       k", "kk     kk", " kkkkkkk "], {"k": (UMBER, "flat")}, (-4, -2), ax=1, only=s.pick("^Head$"))
    # the ship it plucked from the waves (right), a chest it keeps (left)
    W, WD, SAIL = "9A5A2E", "6A3818", "FFF6E0"
    bx, by, bz = 27, 8, 11
    for k, (w0, w1) in enumerate(((-4, 4), (-6, 6), (-7, 8), (-7, 9))):
        s.box((bx + w0, by - 2 - (k > 0), bz + k), (bx + w1, by + 2 + (k > 0), bz + k), "Arm1_2_ship", W if k % 2 else WD)
    s.box((bx - 8, by - 3, bz + 4), (bx - 4, by + 3, bz + 6), "Arm1_2_ship", W)
    s.box((bx - 8, by - 3, bz + 7), (bx - 4, by + 3, bz + 7), "Arm1_2_ship", LITE)
    s.box((bx - 6, by + 3, bz + 5), (bx - 6, by + 3, bz + 5), "Arm1_2_ship", RUBY)
    s.path([(bx + 8, by, bz + 4, 0.6), (bx + 13, by, bz + 7, 0.6)], "Arm1_2_ship", WD)
    for mx, h in ((bx + 4, 17), (bx - 2, 20)):
        s.box((mx, by, bz + 4), (mx, by, bz + h), "Arm1_2_ship", WD, over=False)
        for z0, z1, hw in ((bz + 7, bz + 11, 4), (bz + 13, bz + h - 2, 3)):
            sl = (np.abs(Z - (z0 + z1) / 2) <= (z1 - z0) / 2) & (Y >= by - hw) & (Y <= by + hw) & (np.abs(X - mx - 1) < 0.6)
            s.put(sl, "Arm1_2_ship", SAIL, over=True)
            s.paint(sl & (Z % 3 == 0), "E8D4B0")
    s.box((bx - 6, by, bz + 19), (bx - 3, by, bz + 21), "Arm1_2_ship", RUBY)
    cx, cyy, cz = -27, 8, 10
    s.box((cx - 6, cyy - 4, cz), (cx + 6, cyy + 4, cz + 6), "Arm2_2_chest", W)
    ch = s.pick("chest")
    s.paint(ch & ((np.abs(X - cx) >= 6) | (np.abs(X - cx) == 3) | (Z == cz) | (Z == cz + 6)), LITE)
    s.ell((cx, cyy, cz + 6), (5.4, 3.4, 4), "Arm2_2_chest", LITE, over=False)
    pile = s.pick("chest") & (Z > cz + 6)
    s.paint(pile & ((X + Y * 2 + Z) % 7 == 0), GOLD)
    for x, y, z, c in ((-2, 2, 9, RUBY), (3, 1, 9, "38B8FF"), (0, -1, 10, "3CE0A0")):
        s.ell((cx + x, cyy + y, cz + z), (1.2, 1.2, 1.2), "Arm2_2_chest", c)
    s.box((cx - 6, cyy - 6, cz + 6), (cx + 6, cyy - 5, cz + 13), "Arm2_2_chest", W)
    lid = s.box((cx - 6, cyy - 6, cz + 6), (cx + 6, cyy - 5, cz + 13))
    s.paint(lid & ((np.abs(X - cx) >= 6) | (Z == cz + 13) | (np.abs(X - cx) == 3)), LITE)
    s.box((cx - 1, cyy + 4, cz + 3), (cx + 1, cyy + 5, cz + 6), "Arm2_2_chest", LITE)
    s.crumbs()


TWEAKS["Golden Kraken"] = fish(golden_kraken, (0, -23, -25), (42, 26, 41), res=84, view="front", tones={"grain": 0.1, "scales": 0, "rays": 0, "dither": 0})


# ================================================================================================ 12 Big Bang Whale
def big_bang_whale(s):
    X, Y, Z = s.X, s.Y, s.Z
    WHITE, SUN, GOLD, PINK, MAG, VIO, NIGHT = "FFFBE8", "FFF0B0", "FFC24A", "FF6EC0", "D038A8", "7A34C4", "281660"
    body = s.loft([(35, 0, 4, 5, 5), (33, 0, 9, 8.6, 9), (27, 0, 13.4, 12, 12), (17, 0, 15, 13.6, 13), (5, 0, 14.4, 13, 12.6), (-6, 1, 12, 11, 11), (-16, 3, 8.6, 8, 8), (-25, 7, 5, 5, 5), (-32, 11, 3, 3, 3), (-36, 13, 2.2, 2.4, 2.4)], "B", SUN, p=2.4)
    F = s.F.copy()
    # from white heat at the nose to the night at the tail
    v = Y + F * 4 + 1.6 * (((X + Z) % 4 < 2) - 0.5)
    for lim, c in ((23, "FFE08A"), (15, GOLD), (8, "FF9A6A"), (2, PINK), (-5, MAG), (-11, VIO), (-17, "4A2496"), (-24, NIGHT)):
        s.paint(body & (v < lim), c)
    low = body & (F < -0.25)
    s.paint(low & (v >= 2), WHITE)
    s.paint(low & (v < 2) & (v >= -8), "FFD0EC")
    s.paint(low & (v < -8) & (v >= -18), "B48CF0")
    s.paint(low & (v > -12) & (np.round(np.abs(X) * 0.8 + (Z + 30) * 0.8) % 3 < 1) & (Y < 32), "FFB0A0")
    # stars in the dark half, a little galaxy on each side
    for y, z in ((-14, 8), (-18, 4), (-21, 8), (-25, 5), (-29, 10), (-13, -3), (-23, 10), (-33, 12), (-17, 10)):
        s.decal(["w"], {"w": ("FFFFFF", "flat")}, (y, z), only=body)
    gy, gz = -4, 2.5
    r, a = np.hypot((Y - gy), (Z - gz) * 1.25), np.arctan2((Z - gz) * 1.25, Y - gy)
    skin = body & s.skin() & (np.abs(X) > 5)
    sw = ((a / (2 * math.pi)) * 2 + r * 0.16) % 1
    s.paint(skin & (r < 8.6), "3A1C84")
    s.paint(skin & (r < 8.2) & (sw < 0.46), PINK)
    s.paint(skin & (r < 8.2) & (sw < 0.24), "FFE6F4")
    s.paint(skin & (r < 2.6), SUN, glow=True)
    # smile, cheek, eye
    s.lip(body, [(36, -3), (31, -5), (26, -6), (21, -6), (17, -4), (15, -1)], "B02A6A")
    s.decal([" pp ", "pppp"], {"p": "FF9CC0"}, (18, -1))
    s.eye(23, 1.5, 4, iris="FF4AA8", pupil="2A0A3C")
    # flippers and flukes: night with burning edges
    w = s.xy([(11, 12), (17, 9), (25, 0), (30, -11), (26, -12), (20, -8), (14, -2), (10, 3)], lambda x, y: -6 - (x - 10) * 0.42, 2, "Fin_pectoral_L", GOLD, over=False)
    s.paint(w & (X > 15), PINK)
    s.paint(w & (X > 20), MAG)
    s.paint(w & (X > 25), VIO)
    s.paint(s.rim(w), SUN)
    fl = s.xy([(0, -30), (4, -33), (12, -36), (20, -39), (24, -45), (15, -44), (8, -42), (3, -40), (0, -39)], lambda x, y: 13 + x * 0.32, 2, "B_fin", NIGHT, over=False)
    s.paint(fl & (X > 9), VIO)
    s.paint(fl & (X > 15), MAG)
    s.paint(s.rim(fl), PINK)
    for x, y in ((6, -37), (11, -40), (15, -41)):
        s.paint(fl & (X == x) & (Y == y), "FFFFFF", flat=True)
    # the bang: fire out of the blowhole, rays, a ring of new worlds
    P = "CrestBang"
    ox, oy, oz = 0, 14, 12
    rr = np.hypot(X, Y - oy)
    fire = (rr <= np.interp(Z, [oz - 2, oz + 2, oz + 5, oz + 8, oz + 12, oz + 15, oz + 16], [5.6, 4.2, 5.4, 7.2, 6.8, 4, 0])) & (Z >= oz - 2) & (Z <= oz + 16)
    s.put(fire, P, "FF8A34", over=False)
    fire &= s.pick(P)
    h = Z - oz - 3.4 * np.abs(((np.degrees(np.arctan2(X, Y - oy)) + 360) % 40) / 20 - 1)
    s.paint(fire & (h < 1), MAG)
    s.paint(fire & (h > 4), GOLD)
    s.paint(fire & (h > 7), SUN, glow=True)
    k = 0
    for el, n, L in ((88, 1, 26), (52, 6, 22), (14, 8, 15)):
        for i in range(n):
            az = math.radians(i * 360 / n + (0 if n == 6 else 22.5))
            e = math.radians(el)
            d = np.array([math.cos(e) * math.sin(az), math.cos(e) * math.cos(az), math.sin(e)])
            if d[0] < -0.01:
                continue
            c = [(GOLD, "FFF6C8", "FF9A3C"), (PINK, "FFC0E4", MAG)][(i + n // 8) % 2]
            o = np.array([0, oy, oz + 9.0])
            s.crystal(o, o + d * (L if (i + n // 8) % 2 == 0 else L - 4), 3.6, P, light=c[1], main=c[0], dark=c[2], tip=0.75, sides=4)
            k += 1
    ring = s.disc((0, oy, oz + 10), 2, 19, 1, P, PINK, r0=17.6, over=False)
    s.paint(ring & ((np.degrees(np.arctan2(X, Y - oy)) % 24) < 12), "FFD0EC")
    s.ell((13, oy + 13, oz + 10), 3.2, P, "4AB8F4")
    pb = s.ell((13, oy + 13, oz + 10), 3.3)
    s.paint(pb & s.pick(P) & ((Z + X) % 4 < 1.4) & (X > 9), "4CD08A")
    s.ell((16, oy - 9, oz + 10), 2.5, P, "FF8A3C")
    s.paint(s.ell((16, oy - 9, oz + 10), 2.6) & s.pick(P) & (Z % 3 == 0) & (X > 13), "FFD890")
    s.mirror()
    s.seg([12, -4, -14, -25], limb="SpineV1")
    s.crumbs()


TWEAKS["Big Bang Whale"] = fish(big_bang_whale, (0, -47, -17), (32, 37, 47), res=84, tones={"grain": 0.3, "scales": 0, "rays": 0.3})


# ================================================================================================ 13 Starmaker Ray
def star2(u, v, r, inner=0.42, turn=0.0, n=5):
    """inside a star of n points with the outer radius r (first point toward +v)"""
    a = (np.arctan2(u, v) + turn) % (2 * math.pi / n)
    a = np.abs(a - math.pi / n)  # 0 between two points, pi / n at a point
    d = np.hypot(u, v)
    p = np.array([math.cos(math.pi / n), math.sin(math.pi / n)]) * r
    q = np.array([inner * r, 0.0])
    x, y = d * np.cos(a), d * np.sin(a)
    e = p - q
    return (x - q[0]) * e[1] - (y - q[1]) * e[0] <= 0.35 * np.hypot(*e)


def starmaker_ray(s):
    X, Y, Z = s.X, s.Y, s.Z
    NIGHT, BLUE, VIO, LILAC, GOLD, SUN, WHITE = "2C1470", "3C22A0", "6A3CD8", "B094FF", "FFCC3E", "FFE87A", "FFFFFF"
    P = [(-1, 21), (7, 20), (13, 15), (24, 10), (34, 4), (41, -5), (44, -15), (38, -11), (31, -11), (24, -13), (16, -17), (9, -23), (-1, -25)]
    m2 = s.inside(P, np.abs(X), Y)[:, :, 0]
    full = m2 | m2[::-1]
    dist = nd.distance_transform_edt(full)[:, :, None]
    ax = np.abs(X)
    zc = 0.0095 * ax ** 2 - 0.10 * np.clip(ax - 30, 0, 99)
    th = np.maximum(1.0, 6.5 * np.sqrt(np.clip(1 - (ax / 19) ** 2, 0, 1)) * np.clip(dist / 7, 0.25, 1) ** 0.6)
    d = Z - np.round(zc)
    body = full[:, :, None] & (d <= th) & (d >= -np.maximum(th * 0.7, 0.4))
    s.put(body, "Head", NIGHT)
    top = body & (d > -0.5)
    s.paint(body & ~top, LILAC)
    band = dist + 1.2 * ((X + Y) % 4 < 2)
    s.paint(top & (band < 9) & (ax > 8), BLUE)
    s.paint(top & (band < 5.4), VIO)
    s.paint(top & (dist < 2.3), GOLD)
    s.paint(top & (dist < 1.2), SUN)
    s.paint(top & (dist >= 2.3) & (dist < 8) & (ax > 12) & (((np.degrees(np.arctan2(Y - 22, ax)) + 180) % 9) < 1.6), "4A2CB8")
    # constellations: stars on fine lines
    def con(pts, big=()):
        for (a, b), (c, e) in zip(pts[:-1], pts[1:]):
            s.line([(a, b), (c, e)], LILAC, ax=2)
        for i, (a, b) in enumerate(pts):
            if i in big:
                s.decal([" g ", "gwg", " g "], {"g": (SUN, "glow"), "w": (WHITE, "flat")}, (a - 1, b + 1), ax=2)
            else:
                s.decal(["g"], {"g": (SUN, "glow")}, (a, b), ax=2)
    con([(14, 6), (18, -1), (24, 1), (29, -4), (35, -3)], (1, 3))
    con([(18, -1), (17, -8), (22, -8)], (2,))
    con([(24, 1), (27, 5)], ())
    # the forge: a white ring on its back with a new star half out of the dark
    r = np.hypot(X, Y + 3)
    o = s.top2d(body)
    hi = 7
    s.put((r <= 11.4) & (r > 8.4) & (Z >= 4) & (Z <= hi + 1), "Head_ring", WHITE, over=False)
    rg = s.pick("ring")
    s.paint(rg & (Z <= hi), "C9B8F4")
    s.paint(rg & (Z > hi) & ((np.degrees(np.arctan2(X, Y + 3)) + 360 + 15) % 60 < 14), GOLD)
    s.put((r <= 8.4) & (Z >= 4) & (Z <= hi - 1), "Head_ring", "140838")
    s.paint(s.pick("ring") & (r <= 8.4) & (Z == hi - 1) & ((X * 3 + Y * 5) % 11 == 0), LILAC, flat=True)
    st = star2(X, Y + 3, 8.4)
    s.put(st & (Z >= hi) & (Z <= hi + 2), "Head_star", GOLD, glow=False)
    s.put(star2(X, Y + 3, 6.2) & (Z > hi + 2) & (Z <= hi + 4), "Head_star", SUN, glow=True)
    # horns that scoop up stardust, eyes on both sides of the head
    h = s.path([(6, 17, 0, 3), (9, 24, -1, 2.6), (8, 30, -2, 2.1), (4.5, 33, -2, 1.4)], "Horns", BLUE)
    s.paint(h & (s.T > 0.55), VIO)
    s.paint(h & (s.T > 0.85), GOLD)
    s.ell((10, 17, 3), 5.4, "Head", VIO)
    # tail: beads of light, the newest star at its end
    t = s.path([(0, -22, 1, 2.6), (0, -34, 2, 1.8), (0, -46, 5, 1.2), (0, -54, 9, 1.1)], "Tail1_0", NIGHT, over=False)
    T = s.T.copy()
    s.paint(t & (T % 0.125 < 0.05), GOLD)
    for a, b, n in ((0.36, 0.7, 1), (0.7, 1.1, 2)):
        s.put(t & s.pick("Tail1_0") & (T >= a) & (T < b), f"Tail1_{n}", NIGHT)
    s.paint(t & s.pick("Tail1") & (T % 0.125 < 0.05), GOLD)
    big = star2(X, Y + 58, 8.5, turn=math.pi) & (np.abs(Z - 10) <= 1)
    s.put(big, "Tail1_2_star", GOLD)
    s.put(star2(X, Y + 58, 6, turn=math.pi) & (np.abs(Z - 10) <= 2), "Tail1_2_star", SUN, glow=True)
    s.mirror()
    # wings in four parts a side
    b = s.pick("^Head$") & full[:, :, None] & (Y < 14.5 + 0 * X)
    for k, (a, c) in enumerate(((13, 20), (20, 28), (28, 36), (36, 60))):
        s.g.id[b & (X >= a) & (X < c)] = s.g.piece(f"Wing1_{k}")
        s.g.id[b & (-X >= a) & (-X < c)] = s.g.piece(f"Wing2_{k}")
    s.crumbs()
    EY.top_eyes(s.g, (11.5, 18, 5), 4.4, GOLD, pupil="140838", line=VIO)


TWEAKS["Starmaker Ray"] = fish(starmaker_ray, (0, -68, -9), (45, 36, 20), res=104, view="top", tones={"grain": 0.25, "scales": 0, "rays": 0.2})


# ================================================================================================ 14 The Sleepwalker
def the_sleepwalker(s):
    X, Y, Z = s.X, s.Y, s.Z
    BELL, SHADE, VIO, DEEP, GOLD, SUN, PINK, WHITE = "F2ECFF", "CDBEF6", "8A68FF", "5236C4", "FFC83E", "FFE98A", "FFA8D8", "FFFFFF"
    # bell
    b = s.loft([(16, 0, 3, 3, 3), (-16, 0, 3, 3, 3)]) & False
    dome = (np.abs(X / 17) ** 2.3 + np.abs(Y / 15) ** 2.3 + np.abs(np.where(Z > 2, (Z - 2) / 17, (Z - 2) / 9)) ** 2.3) <= 1
    dome &= Z > -4
    s.put(dome, "Head", BELL)
    ang = np.degrees(np.arctan2(X, Y))
    s.paint(dome & (Z < 2), SHADE)
    lob = np.abs(((ang + 360) / 22.5) % 1 - 0.5)
    r = np.hypot(X / 17, Y / 15)
    fr = (r <= 1.04) & (r > 0.72) & (Z <= -3) & (Z >= -6 + 5 * lob - 0.5)
    s.put(fr, "Head_rim", VIO, over=False)
    s.paint(s.pick("rim") & (Z <= -4.5 + 5 * lob), GOLD)
    s.paint(dome & (np.abs(Z + 2.5) <= 0.6), VIO)
    s.cut(dome & (Z < -2) & (r < 0.7))
    # soft moons and stars printed on the bell, at the sides and behind
    for a0, z0 in ((58, 10), (100, 6), (140, 11), (80, 1.5), (120, 0.5), (165, 5)):
        for sd in (1, -1):
            da = (ang - sd * a0 + 180) % 360 - 180
            u = np.radians(da) * 15
            s.paint(dome & (np.abs(u) + np.abs(Z - z0) < 1.9), "B9A2FF")
    # night cap
    br = s.path([(0, 13, 13.6, 2.6), (11, 7.5, 13.6, 2.6), (13.5, -1, 13.8, 2.6), (9, -9, 14.4, 2.6), (0, -12, 14.8, 2.6)], "Crest_trim", WHITE)
    s.paint(br & ((np.floor(X / 2) + np.floor(Y / 2) + np.floor(Z / 2)) % 3 == 0), "DCD2F6")
    s.mirror()
    cap = s.path([(0, 0, 14, 12.6), (0, 0, 20, 11), (2, -1, 27, 8.6), (7, -1, 33, 6), (14, 0, 34, 4.4), (20, 1, 29, 3), (22, 2, 22, 1.8)], "Crest", VIO, over=False)
    T = s.T.copy()
    s.paint(cap & (np.floor(T * 9) % 2 == 1), DEEP)
    for t0, a0 in ((0.10, 35), (0.10, -30), (0.10, 110), (0.10, -110), (0.31, 0), (0.31, 70), (0.31, -75), (0.55, 20)):
        q = smooth([(0, 0, 14, 12.6), (0, 0, 20, 11), (2, -1, 27, 8.6), (7, -1, 33, 6), (14, 0, 34, 4.4), (20, 1, 29, 3), (22, 2, 22, 1.8)], 101)[int(t0 * 100)]
        x, y = q[0] + q[3] * math.sin(math.radians(a0)), q[1] + q[3] * math.cos(math.radians(a0))
        s.paint(cap & ((X - x) ** 2 + (Y - y) ** 2 + (Z - q[2]) ** 2 < 3.4), SUN)
    st = star2(X - 22, Z - 16.5, 6.2) & (np.abs(Y - 2) <= 1.1)
    s.put(st, "Crest_moon", GOLD)
    s.put(star2(X - 22, Z - 16.5, 4.2) & (np.abs(Y - 2) <= 2.1), "Crest_moon", SUN, glow=True)
    # a sleeping face: long lashes, rosy cheeks, a small open mouth with a snore bubble
    fc = s.pick("^Head$")
    E = ["k         k", "kk       kk", " kk     kk ", "  kkkkkkk  ", " k  k k  k ", "k   k k   k"]
    pal = {"k": ("3A2496", "flat")}
    s.decal([q[::-1] for q in E], pal, (-13, 8), ax=1, only=fc)
    s.decal(E, pal, (3, 8), ax=1, only=fc)
    for x in (-13, 10):
        s.decal([" ppp ", "ppppp"], {"p": (PINK, "flat")}, (x - (x < 0), 0), ax=1, only=fc)
    s.decal([" kk ", "krrk", "krrk", " kk "], {"k": ("3A2496", "flat"), "r": ("FF7AA8", "flat")}, (-1, 2), ax=1, only=fc)
    s.ell((4.5, 18, 1.5), (3.4, 3.4, 3.4), "Mouth_bubble", "BFE8FF", clear=True, over=False)
    s.box((5, 20, 3), (6, 21, 4), "Mouth_bubble", WHITE)
    # arms held out in front, the way sleepwalkers do: a candle in one, a plush fish in the other
    s.curl([(14, 5, -3, 2.6), (17, 12, -4, 2.3), (15, 21, -3, 2.1), (13, 26, -3, 2)], "Arm1", [VIO, VIO, "A98CFF", "C8B4FF"], joints=(0.35, 0.7))
    s.curl([(-14, 5, -3, 2.6), (-17, 12, -4, 2.3), (-15, 20, -4, 2.1), (-13, 24, -5, 2)], "Arm2", [VIO, VIO, "A98CFF", "C8B4FF"], joints=(0.35, 0.7))
    c = "Arm1_2_candle"
    s.disc((13, 26, 0), 2, 5, 1, c, GOLD)
    s.disc((13, 26, 1), 2, 5, 1, c, "D8922C", r0=3.6)
    s.disc((13, 26, 3), 2, 1.8, 6, c, "FFF8E8")
    s.box((14, 27, 3), (14, 28, 5), c, "E8DCC0")
    s.box((13, 26, 6), (13, 26, 7), c, "3A2496")
    s.ell((13, 26, 10.5), (1.9, 1.9, 3), c, "FFD84A", glow=True)
    p = "Arm2_2_plush"
    s.ell((-13, 25, -11), (4.2, 5.6, 4.6), p, "7AD0FF", over=False)
    s.paint(s.pick("plush") & (Z < -12), "E6F8FF")
    s.box((-14, 17, -14), (-12, 19, -7), p, "FFB84A", over=False)
    s.box((-13, 24, -7), (-13, 27, -6), p, "FFB84A", over=False)
    for sd in (1, -1):
        s.decal(["kk", "kk"], {"k": ("2A1C5C", "flat")}, (28, -10), side=sd, only=s.pick("plush"))
    # legs that walk in slippers, soft ribbons between them
    for n, x, pts, foot in ((3, 8, [(8, 2, -4, 3), (8, 5, -12, 2.5), (8, 9, -20, 2.2), (8, 10, -27, 2.2)], 12), (4, -8, [(-8, 0, -4, 3), (-8, -2, -12, 2.5), (-8, -6, -20, 2.2), (-8, -8, -25, 2.2)], -6)):
        s.curl(pts, f"Arm{n}", [VIO, "A98CFF", "C8B4FF"], joints=(0.4, 0.75))
        z = -29 if n == 3 else -27
        f = f"Arm{n}_2_shoe"
        s.ell((x, foot, z), (4.4, 6.6, 3), f, PINK, p=2.6)
        s.box((x - 5, foot - 7, z - 3), (x + 5, foot + 7, z - 3), f, "F27AB8", over=False) if False else None
        s.ell((x, foot - 2, z + 2.4), (3.8, 3.6, 1.6), f, WHITE)
        for e in (-2, 2):
            s.box((x + e - (e > 0), foot + 3, z + 2), (x + e + (e < 0), foot + 4, z + 6), f, PINK)
            s.box((x + e, foot + 4, z + 3), (x + e, foot + 4, z + 5), f, WHITE)
        s.box((x - 2, foot + 7, z), (x - 2, foot + 7, z + 1), f, "3A2496")
        s.box((x + 2, foot + 7, z), (x + 2, foot + 7, z + 1), f, "3A2496")
    k = 5
    for x, y, L in ((3, -4, 22), (-3, 4, 18), (12, -5, 17), (-12, -7, 20)):
        s.curl([(x, y, -3, 2), (x + 2, y - 1, -3 - L * 0.4, 1.8), (x - 2, y - 2, -3 - L * 0.75, 1.5), (x + 1, y - 3, -3 - L, 1)], f"Arm{k}", ["FFD0EC", PINK, "D8A0FF", "B9A2FF"], joints=(0.35, 0.7))
        k += 1
    # Z z
    def zed(x, z, n):
        s.put((np.abs(Y - 6) <= 0.5) & (np.abs(X - x) <= n) & (np.abs(Z - z) <= n) & ((np.abs(Z - z) > n - 1.1) | (np.abs((X - x) - (Z - z)) < 0.9)), "Head_z", SUN, glow=True, over=False)
    zed(-20, 24, 3)
    zed(-27, 34, 4)
    s.crumbs(4)


TWEAKS["The Sleepwalker"] = fish(the_sleepwalker, (0, -18, -33), (32, 33, 41), res=74, view="front", tones={"grain": 0, "scales": 0, "rays": 0, "dither": 0})


# ================================================================================================ 15 Endless Serpent
def endless_serpent(s):
    X, Y, Z = s.X, s.Y, s.Z
    WHITE, PEARL, GOLD, DGOLD, VIO, DEEP, SUN = "FFFFFF", "D8CCF6", "FFCB42", "D08A28", "8A62FF", "5232C0", "FFF0A0"
    pts = [(0, 33, 15, 5.4), (1, 24, 16, 5.8), (3, 13, 9, 6), (5, 1, 0, 6), (4, -11, -10, 6), (2, -23, -14, 6), (0, -34, -8, 6), (-1, -37, 3, 5.9), (-2, -30, 13, 5.7), (-4, -18, 13, 5.5), (-5.5, -6, 5, 5.2), (-5, 5, -4, 4.8), (-3, 15, -12, 4.3), (0, 26, -14, 3.7), (1, 35, -9, 3), (1, 41, -1, 2.2)]
    q = smooth(pts, 401)
    tan = np.gradient(q[:, :3], axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    # the outside of the bend: away from the middle of the loop it is in, mane there
    s.path([(x, y, z, r + 4.6) for x, y, z, r in pts], step=0.7)
    ix = np.clip((s.T * 400).round().astype(int), 0, 400)
    def outside(D, ix):
        """1 = the back of the serpent (it always lies on the same side of its path)"""
        ny, nz = tan[ix, 2], -tan[ix, 1]
        # going to -y the back is up
        return D[..., 1] * ny + D[..., 2] * nz
    T2, R2 = s.T.copy(), s.R.copy()
    bk = outside(s.D, ix)
    mid = np.abs(s.D[..., 0]) * 9 < 0.95
    comb = R2 <= 0.98
    fr = comb & mid & (bk > 0.4) & (T2 > 0.03)
    s.put(fr, "B_fin", VIO)
    s.paint(s.pick("B_fin") & (R2 > 0.86), "C8B0FF")
    b = s.path(pts, "B", WHITE, p=4)
    T, D = s.T.copy(), s.D
    ix = np.clip((T * 400).round().astype(int), 0, 400)
    bk = outside(D, ix)
    seg = T * 64
    row = np.floor(seg)
    ph = seg % 1
    s.paint(b & (ph < 0.5) & (row % 4 == 2), PEARL)
    s.paint(b & (bk > 0.62), VIO)
    s.paint(b & (np.abs(bk - 0.56) < 0.1), GOLD)
    s.paint(b & (bk < -0.5), GOLD)
    # rings of gold and, between them, the endless sign, glowing
    s.paint(b & (row % 8 == 0) & (np.abs(bk) < 0.75), GOLD)
    inf = ["  ##   ##  ", " #  # #  # ", " #   #   # ", " #  # #  # ", "  ##   ##  "]
    for t0, sd in ((0.18, 1), (0.40, 1), (0.40, -1), (0.62, -1), (0.8, -1)):
        c = q[int(t0 * 400)]
        for yy, zz in ((-2, 1), (-3, 0), (-2, -1), (2, 1), (3, 0), (2, -1), (0, 0), (-1, 1) if False else (0, 0)):
            pass
        ty, tz = tan[int(t0 * 400), 1:]
        for a in np.linspace(0, 2 * math.pi, 60):
            u, v = 4.2 * math.sin(a), 2.0 * math.sin(2 * a)
            y, z = c[1] + u * ty - v * tz, c[2] + u * tz + v * ty
            i = s.cell(0, y, z)
            o = s.outer(sd, 0, b & (np.abs(T - t0) < 0.06))
            if o[i[1], i[2]] >= 0:
                j = (o[i[1], i[2]], i[1], i[2])
                s.g.col[j], s.g.mat[j], s.g.flat[j] = vf.hexrgb("FFD23C"), 1, True
    # tail: a violet flame, right under its own jaw
    for a, L in ((60, 11), (95, 13), (130, 10), (20, 8)):
        d = (math.cos(math.radians(a)), math.sin(math.radians(a)))
        m = s.path([(1, 41, -1, 2.2), (1, 41 + d[0] * L * 0.5 + 1, -1 + d[1] * L * 0.5, 1.9), (1, 41 + d[0] * L, -1 + d[1] * L, 0.6)], "Btail_fin", VIO, sq=(1.6, 1, 1), over=False)
        s.paint(m & s.pick("Btail") & (s.T > 0.5), "C8B0FF")
        s.paint(m & s.pick("Btail") & (s.T > 0.8), SUN)
    # head
    hd = s.loft([(56, 17, 3.6, 2.4, 2), (53, 17, 5.4, 3.4, 3), (47, 17.6, 6.4, 4.4, 3.6), (42, 18.6, 8.2, 7.6, 5.2), (35, 19, 8.8, 8.6, 7.2), (30, 17, 6.4, 6.4, 6.6), (27, 16, 5, 5, 5.4)], "Head", WHITE, p=2.6)
    F = s.F.copy()
    s.paint(hd & (F > 0.62), VIO)
    s.paint(hd & (F > 0.5) & (F <= 0.62), GOLD)
    s.paint(hd & (F < -0.05) & (Y > 40), PEARL)
    s.paint(hd & (Y < 32), PEARL)
    s.cut(hd & (Y > 42) & (Z < 16) & (Z > 14.2 - (Y - 42) * 0.2))
    jw = s.loft([(54, 11.4, 3.6, 1.6, 1.8), (49, 12, 5, 1.8, 2.2), (41, 13, 6, 2, 3), (36, 14, 5, 2, 3)], "Head", GOLD, over=False)
    s.paint(jw & s.pick("^Head$") & (s.F > 0.2), "C83A78")
    for y in (53, 50, 47, 44):
        m2 = (Y == y) & (Z >= 14) & (Z <= 15) & (np.abs(X) == round(float(np.interp(y, [44, 54], [5, 4]))))
        s.put(m2, "Teeth", "FFF6D8")
    s.decal(["k"], {"k": DEEP}, (55, 18), only=s.pick("^Head$"))
    s.eye(41, 21, 3.7, iris=VIO, pupil="1C0E4A")
    h = s.path([(4, 35, 26, 2.1), (6, 30, 33, 1.8), (8, 24, 37, 1.3), (8, 18, 37, 0.7)], "Horns", GOLD, p=4)
    s.paint(h & (s.T % 0.22 < 0.08), DGOLD)
    s.path([(7, 28, 34, 1.2), (10, 26, 40, 0.7)], "Horns", GOLD, over=False)
    for i, (x, y, z, dy, dz) in enumerate(((3, 30, 26, -13, 5), (7, 29, 21, -14, 5), (7.5, 29, 15, -13, 0), (6.5, 30, 10, -10, -4))):
        m = s.path([(x, y + 2, z, 2.4), (x + 2.4, y + dy * 0.5, z + dz * 0.4, 2.2), (x + 3, y + dy, z + dz, 0.7)], "Head_mane", (VIO, "A888FF")[i % 2], p=4, over=False)
        s.paint(m & s.pick("mane") & (s.T > 0.6), "D8C8FF")
    s.curl([(4.6, 53, 17, 1.1), (9, 56, 13, 1), (13, 53, 8, 0.9), (16, 47, 8, 0.7)], "Whisker", [GOLD, SUN], joints=(), p=4)
    s.crystal((0, 43, 24), (0, 45, 31), 2, "Crown", light=SUN, main=SUN, dark=SUN, glow=True)
    # the head and its beard are the same on both sides; the body is not (it crosses itself)
    g = s.g
    hm = s.pick("^(Head|Teeth|Eye|Horns|Whisker|Crown)")
    for i in range(s.mid + 1, g.shape[0]):
        j = 2 * s.mid - i
        if j < 0:
            break
        put = hm[i] & ((g.id[j] == 0) | hm[j])
        gone = hm[j] & ~hm[i]
        for a in (g.id, g.col, g.tone, g.mat, g.flat):
            a[j][put] = a[i][put]
        g.id[j][gone] = 0
        g.mat[j][gone] = 0
    G = np.where(b, T, T2)
    G = np.where(s.pick("Btail"), 1.0, G)
    s.g.id[s.pick("Btail_fin")] = g.piece("B_fin")
    s.seg([1 - v for v in (0.14, 0.28, 0.42, 0.57, 0.71, 0.86)], by=1 - G, head=None)
    s.crumbs()


TWEAKS["Endless Serpent"] = fish(endless_serpent, (0, -48, -26), (22, 60, 43), res=108, tones={"grain": 0, "scales": 0, "rays": 0, "dither": 0, "light": 0.7, "edge": 0.3, "crease": 0.7})


# ================================================================================================ 16 Ancient One
def ancient_one(s):
    X, Y, Z = s.X, s.Y, s.Z
    SKIN, DARK, LITE, BELLY, ROCK, ROCKD, STONE, STONED, MOSS, MOSSL, GOLD, DGOLD, GLOW, WATER = "3E8A62", "245A48", "6CB884", "E4D8A4", "7A6A54", "54463A", "D8CCA8", "A89878", "5E9A34", "9CCC4A", "FFC048", "C07E28", "FFB030", "4CD8F4"
    # an island for a shell
    sh = s.loft([(17, -2, 9, 5, 5), (13, -2, 16, 9, 6), (2, -2, 21, 12, 7), (-14, -2, 21, 12, 7), (-26, -2, 15, 9, 6), (-32, -2, 8, 5, 5)], "Head_shell", ROCK, p=4)
    F = s.F.copy()
    pl = ((Y + 60 + np.floor((F + 1) * 2.6) * 4) % 9 < 1) | (np.abs(((F + 1) * 2.6) % 1) < 0.14)
    s.paint(sh & pl, ROCKD)
    s.paint(sh & ~pl & (((Y + 60 + np.floor((F + 1) * 2.6) * 4) % 9 > 7)), "94836A")
    s.paint(sh & (F < -0.55), BELLY)
    s.paint(sh & (F < -0.55) & (Y % 5 < 1), "C0AE7C")
    s.paint(sh & (F > 0.72 + 0.1 * (((np.floor(Y / 2) + np.floor(X / 2)) % 3) - 1)), MOSS)
    s.paint(sh & (F > 0.9) & ((np.floor(X / 2) + np.floor(Y / 2)) % 3 == 0), MOSSL)
    rim = sh & (np.abs(F + 0.42) < 0.16)
    s.paint(rim, ROCKD)
    s.paint(rim & (Y % 6 < 2), GOLD)
    # the lost temple: steps, doors, lights, a golden roof
    cy = -6
    P = "Head_city"
    def tier(hw, hl, z0, z1):
        m = s.box((-hw, cy - hl, z0), (hw, cy + hl, z1), P, STONE)
        s.paint(m & (Z == z1), "F0E6C4")
        s.paint(m & (Z == z1 - 1), STONED)
        s.paint(m & (Z < z1 - 1) & (((Y + X + (Z // 2) * 2) % 5) == 0), STONED)
    tier(13, 15, 7, 13)
    tier(9, 11, 14, 19)
    tier(6, 7, 20, 25)
    # stairs up both sides, doors with light in them
    for i in range(18):
        s.box((14 - i // 2 * 1.0 - 1, cy - 2, 8 + i), (15 - i // 2, cy + 2, 8 + i), P, "F0E6C4" if i % 2 else STONED) if 14 - i // 2 > 6 else None
    for hw, z, ys in ((13, 9, (-12, -7, 7, 12)), (9, 15, (-8, 8)), (6, 21, (0,))):
        for y in ys:
            d = (np.abs(np.abs(X) - hw) < 0.6) & (np.abs(Y - cy - y) <= 1) & (Z >= z) & (Z <= z + 2)
            s.paint(d, GLOW, glow=True)
    for hl, z, xs in ((15, 9, (-8, 0, 8)), (11, 15, (-5, 5)), (7, 21, (0,))):
        for x in xs:
            d = (np.abs(np.abs(Y - cy) - hl) < 0.6) & (np.abs(X - x) <= 1) & (Z >= z) & (Z <= z + 2)
            s.paint(d, GLOW, glow=True)
    for x in (-5, 0, 5):
        for y in (-6, 0, 6):
            if x or y:
                s.box((x - (x > 0), cy + y - 1 * (y > 0), 26), (x + (x < 0), cy + y + 1 * (y < 0), 30), P, STONE)
    s.box((-2, cy - 2, 26), (2, cy + 2, 29), P, GLOW, glow=True)
    for k in range(9):
        w = 8.4 - k * 0.95 - (k > 2) * 0.6
        m = s.box((-w, cy - w - 1, 31 + k), (w, cy + w + 1, 31 + k), P, GOLD)
        if k in (0, 3, 6):
            s.paint(m, DGOLD)
    s.box((0, cy, 40), (0, cy, 44), P, GOLD)
    s.ell((0, cy, 43), (1.6, 1.6, 1.6), P, GLOW, glow=True)
    # broken pillars in front, a great old tree behind
    for x, y, h in ((6, 12, 9), (11, 8, 5)):
        m = s.box((x - 1, y - 1, 6), (x + 1, y + 1, 8 + h), P, STONE, over=False)
        s.paint(m & (Z % 3 == 0), STONED)
        s.box((x - 2, y - 2, 9 + h), (x + 2, y + 2, 9 + h), P, "F0E6C4") if h > 6 else None
    s.path([(0, -24, 6, 3), (1, -25, 14, 2.2), (0, -28, 21, 2)], "Head_tree", "7A4E2C", over=False)
    for x, y, z, r in ((0, -29, 27, 7), (6, -27, 23, 5), (0, -35, 23, 5.4), (4, -31, 31, 4.6)):
        c = s.ell((x, y, z), (r, r, r * 0.72), "Head_tree", MOSS, over=False, p=3)
        t = s.pick("tree") & c
        s.paint(t & (Z > z + r * 0.2), MOSSL)
        s.paint(t & (Z < z - r * 0.25), "3C7030")
    # water falls from the first step, over the edge of the world
    wa = s.box((14, -20, 4), (15, -17, 11), P, WATER)
    o = s.outer(1, 0, s.pick("shell"))
    for y in range(-20, -16):
        for z in range(-6, 9):
            i = s.cell(0, y, z)
            k = o[i[1], i[2]]
            if k >= 0:
                for q in (k, k + 1):
                    u = (q, i[1], i[2])
                    s.g.id[u], s.g.mat[u] = s.g.piece(P), 0
                    s.g.col[u] = vf.hexrgb(WATER if (y + z // 3) % 3 else "D8FAFF")
    s.ell((21, -18.5, -7), (2.4, 3.4, 1.5), P, "F0FFFF")
    s.paint(s.pick("shell") & (X > 8) & (Y <= -16) & (Y >= -21) & (Z > 7), WATER)
    # neck and the face of something very old
    n = s.path([(0, 12, -4, 8), (0, 20, -2, 7), (0, 27, 4, 6.4), (0, 32, 9, 6)], "Neck", SKIN, over=False, p=3)
    ns = s.pick("^Neck$")
    s.paint(ns & (s.D[..., 2] < -0.35), BELLY)
    s.paint(ns & (np.floor(s.T * 12) % 3 == 0), DARK)
    hd = s.loft([(51, 9, 4, 2.6, 3), (48, 9.4, 6.6, 4, 4.4), (42, 10.6, 8.6, 6, 5.6), (36, 12, 9.8, 8, 7), (30, 12, 8, 7, 6.6), (27, 11, 5, 5, 5)], "Head", SKIN, p=2.6)
    F = s.F.copy()
    s.paint(hd & (F > 0.7), DARK)
    s.paint(hd & (F < -0.35), BELLY)
    s.paint(hd & (np.abs(F - 0.62) < 0.07) & (Y < 46), GOLD)
    s.line([(50, 7), (46, 6), (41, 6), (37, 8)], "163C30")
    s.decal(["k", "k"], {"k": "163C30"}, (50, 11))
    s.decal(["##", "#"], {"#": LITE}, (34, 6))
    s.eye(39, 13, 3.5, iris=GOLD, pupil="1C1810", lid=0.2)
    # bushy brows and a long beard of moss
    s.path([(8, 45, 17.6, 1.3), (10, 40, 18.6, 1.7), (11, 34, 17.6, 1.5), (13, 30, 15, 0.8)], "Head_brow", MOSSL)
    for x, y, z, L in ((0, 48, 5, 13), (3, 45, 4, 15), (6, 41, 4, 12), (7.5, 36, 5, 9)):
        m = s.path([(x, y, z, 1.9), (x + 0.6, y - 2, z - L * 0.5, 1.7), (x, y - 1, z - L, 0.7)], "Head_beard", MOSSL if x in (0, 6) else "C4E07C", over=False)
    s.curl([(5, 49, 8, 1.2), (10, 52, 6, 1.1), (14, 49, 1, 1), (15, 43, -4, 0.8)], "Whisker", ["C4E07C", MOSSL], joints=())
    # antlers, half gold, half branch
    a = s.path([(4, 33, 19, 2), (7, 29, 26, 1.8), (12, 28, 32, 1.5), (13, 31, 39, 0.8)], "Horns", GOLD)
    s.paint(a & (s.T < 0.2), DGOLD)
    for p, q in (((7, 29, 26), (5, 35, 31)), ((10, 28, 30), (17, 24, 34)), ((12.6, 29, 35), (9, 25, 41))):
        s.path([(*p, 1.3), (*q, 0.7)], "Horns", GOLD, over=False)
        s.ell((q[0], q[1], q[2]), (1.5, 1.5, 1.2), "Horns", MOSSL, over=False)
    # flippers, rough as rocks
    def flip(nm, P2, z0, sl, cutx):
        w = s.xy(P2, lambda x, y: z0 - (x - 11) * sl, 3, nm + "_0", SKIN, over=False)
        w &= s.pick(nm)
        s.put(w & (X > cutx), nm + "_1", SKIN)
        s.paint(w & (((X - Y) % 7) < 2) & (((X + Y) % 6) < 3), DARK)
        s.paint(s.rim(w), LITE)
        s.paint(w & (np.abs(X - cutx + 3) < 1), GOLD)
    flip("Flip1", [(13, 11), (20, 14), (28, 10), (35, 0), (39, -12), (35, -13), (29, -5), (22, -2), (14, 0)], -5, 0.2, 27)
    flip("Flip3", [(12, -20), (19, -23), (25, -30), (27, -38), (22, -39), (16, -34), (9, -28)], -6, 0.12, 40)
    s.path([(0, -30, -4, 4), (0, -38, -4, 2.6), (0, -45, 0, 1.4)], "Tail1_0", SKIN, over=False)
    s.paint(s.pick("Tail1") & (Y % 4 < 1.5), DARK)
    s.mirror({"Flip1": "Flip2", "Flip3": "Flip4"})
    s.crumbs()


TWEAKS["Ancient One"] = fish(ancient_one, (0, -47, -16), (41, 53, 46), res=100, tones={"grain": 0.1, "scales": 0, "rays": 0, "dither": 0})


# ================================================================================================ 17 Egg-Keeper Dragon
def egg_keeper_dragon(s):
    X, Y, Z = s.X, s.Y, s.Z
    SKIN, DARK, LITE, BELLY, FIRE, FLAME, EMBER, COAL, ASH, EGG, HOT = "2E9E72", "1C6450", "5CCB94", "FFE2A0", "FF9430", "FFD060", "D8541E", "2C2838", "565066", "FFF4DC", "FFB62A"
    # wings: dark skin between bones, burning along the edge
    P = [(6, 6), (12, 20), (20, 33), (24, 42), (28, 35), (38, 36), (47, 30), (43, 24), (47, 14), (40, 12), (39, 1), (31, 3), (26, -6), (19, 0), (9, -4)]
    yy = np.round(-9 - np.abs(X) * 0.16)
    w = s.inside(P, X, Z) & (Y <= yy) & (Y > yy - 2)
    s.put(w, "Wing1_0", "1E5A5E", over=False)
    dist = nd.distance_transform_edt(w.any(1))[:, None, :] * np.ones(s.g.shape)
    s.paint(w & (dist < 6), "2C7A70")
    s.paint(w & (dist < 2.4), "F07A2C")
    s.paint(w & (dist < 1.2), FLAME)
    for tip in ((24, 42), (47, 30), (47, 14), (39, 1), (26, -6)):
        a, b = np.array([10.0, 8.0]), np.array(tip, float)
        t = np.clip(((X - a[0]) * (b - a)[0] + (Z - a[1]) * (b - a)[1]) / ((b - a) @ (b - a)), 0, 1)
        d = np.hypot(X - a[0] - t * (b - a)[0], Z - a[1] - t * (b - a)[1])
        s.put((d < 1.5 - 0.7 * t) & (Y <= yy + 1) & (Y > yy - 2) & (t > 0.02), "Wing1_0", SKIN)
        s.paint((d < 1.5 - 0.7 * t) & (Y <= yy + 1) & (Y > yy - 2) & (t > 0.9), COAL)
    # body with belly plates
    b = s.path([(0, -6, -15, 11.5), (0, -7, -6, 11), (0, -6, 4, 9), (0, -4, 14, 7.4), (0, -2, 21, 7)], "Head_body", SKIN, p=3.6)
    s.paint(b & (Y > -4) & (np.abs(X) < 6), BELLY)
    s.paint(b & (Y > -4) & (np.abs(X) < 6) & (Z % 4 < 1), FIRE)
    # the egg it guards: hot cracks, and somebody is coming out
    e = s.ell((0, 9, -8), (10.4, 9, 12), "Head_egg", EGG)
    for x, y, z, r in ((6, 15, -3, 2.4), (-7, 14, -10, 2.8), (3, 17, -14, 2), (8.5, 11, -12, 2), (-4, 17, -1, 1.7), (-9, 10, -2, 2)):
        s.paint(e & ((X - x) ** 2 + (Y - y) ** 2 + (Z - z) ** 2 < r * r), FLAME)
    s.cut(e & (Z > 0 + 1.5 * (np.abs(((X + 40) % 5) - 2.5) - 1.2)))
    e &= s.solid
    s.paint(e & (Z > -1 + 1.5 * (np.abs(((X + 40) % 5) - 2.5) - 1.2)), "FFFFFF")
    for pts in ([(-1, 0), (1, -4), (-2, -7), (1, -11), (0, -14)], [(1, -4), (5, -6), (6, -9)], [(-2, -7), (-6, -6), (-8, -3)]):
        s.line(pts, HOT, ax=1, glow=True, only=s.pick("egg"))
    s.disc((0, 9, -1), 2, 8, 1, "Head_egg", HOT, glow=True, over=False)
    by = s.ell((0, 10.5, 4), (6.6, 6, 6), "Crest_baby", "8CE07C", p=2.3, over=False)
    s.paint(by & (Z < 2) & (Y > 11), "FFF3B0")
    s.ell((0, 16, 2), (2.6, 2, 1.8), "Crest_baby", "A8EE90")
    s.path([(3, 8, 9, 1.2), (4, 6, 12.5, 0.6)], "Crest_baby", FIRE, over=False)
    cap = (((X / 6.9) ** 2 + ((Y - 9.5) / 6.4) ** 2 + ((Z - 5) / 6.8) ** 2) <= 1.1) & (Z > 8 + 1.2 * (np.abs(((X + 40) % 4) - 2) - 1)) & False
    # arms round the egg, black claws
    s.curl([(10, -4, 6, 4), (15, 4, 0, 3.4), (13, 13, -5, 3), (9.5, 17, -8, 2.6)], "Head_arm", [SKIN], joints=(), over=True, p=4)
    for dz in (-2, 0.4, 2.8):
        s.path([(8.5, 18, -8 + dz, 1.2), (5.4, 19, -8.6 + dz, 0.7)], "Head_arm", COAL)
    # mane: flames that stand round its head like a sun
    for k in range(7):
        a = math.radians(-14 + k * 17.4)
        L = 25 if k % 2 == 0 else 20
        d = (math.cos(a), math.sin(a))
        m = s.path([(d[0] * 6, -6, 27 + d[1] * 6, 3), (d[0] * L * 0.65, -8, 27 + d[1] * L * 0.62, 2.4), (d[0] * L, -9, 27 + d[1] * L * 0.86, 0.6)], "Head_mane", FIRE if k % 2 == 0 else EMBER, over=False, p=4)
        s.paint(m & s.pick("mane") & (s.T > 0.62), FLAME if k % 2 == 0 else FIRE)
    # head
    hd = s.loft([(19, 21, 4, 2.4, 2.4), (16, 21.4, 6, 3.8, 3), (9, 23.4, 7.4, 5.6, 4.4), (4, 26, 10.6, 8.4, 6.6), (-3, 27, 11, 9.4, 8), (-9, 26, 7, 6, 7)], "Head", SKIN, p=2.6)
    F = s.F.copy()
    s.paint(hd & (F > 0.7), DARK)
    s.paint(hd & (F < -0.2) & (Y > 8), BELLY)
    s.paint(hd & (np.abs(X) < 1.2) & (F > 0.5) & (Y > 0), FIRE)
    s.decal(["k"], {"k": "123A30"}, (2, 23), ax=1, only=s.solid)
    s.path([(1.6, 17, 24.6, 1.4), (3, 16, 25.4, 1.2)], "Head", LITE)
    s.line([(19, 20), (14, 19), (9, 19), (5, 21)], "123A30")
    for y, z in ((17, 18), (13, 17)):
        x = round(float(np.interp(y, [9, 16, 19], [6.6, 5.4, 3.6])))
        s.put((X == x) & (Y == y) & (Z <= z + 1) & (Z >= z - 1), "Teeth", "FFFFFF", over=True)
    # horns of coal with glowing rings, cheek spikes
    h = s.path([(6, -2, 34, 2.8), (10, -4, 41, 2.4), (10, -5, 48, 1.8), (6, -4, 53, 0.8)], "Horns", COAL, p=3)
    s.paint(h & (s.T % 0.26 < 0.07), FIRE)
    s.path([(10, 0, 28, 2.2), (17, -3, 31, 1.4), (20, -3, 33, 0.7)], "Head_ear", LITE, over=False)
    s.mirror({"Wing1": "Wing2"} if True else None)
    # its tail lies round the nest
    c = [(16 * math.sin(t), 1 + 15 * math.cos(t), -22 + 0.6 * k, 5.4 - 0.26 * k) for k, t in enumerate(np.radians(np.arange(150, 520, 28)))]
    c += [(17, 14, -13, 1.8), (22, 14, -8, 1.3)]
    t = s.path(c, "Tail1_0", SKIN, p=4, over=False)
    t &= s.pick("Tail1_0")
    T, D = s.T.copy(), s.D
    s.put(t & (T > 0.55), "Tail1_1", SKIN)
    out = np.hypot(X, Y - 1)
    s.paint(t & (D[..., 2] > 0.6), DARK)
    s.paint(t & (np.floor(T * 22) % 2 == 0) & (D[..., 2] > 0.6), FIRE)
    s.paint(t & (D[..., 2] < -0.4), BELLY)
    for a, L in ((100, 9), (70, 11), (40, 9)):
        m = s.path([(22, 14, -8, 1.8), (22 + math.cos(math.radians(a)) * L, 14, -8 + math.sin(math.radians(a)) * L, 0.7)], "Tail1_1", FIRE, over=False)
        s.paint(m & (s.T > 0.55), FLAME)
    fc = s.pick("^Head$")
    for sd in (1, -1):
        s.eye(0, 28.5, 3.5, iris=FIRE, pupil="1A1010", front=True, x=7 * sd, only=fc, bulge=3)
        i = s.outer(1, 1)
        for x in range(3, 12):
            z = 32 + (x - 3) // 4
            c = s.cell(sd * x, 0, z)
            y = i[c[0], c[2]]
            for k in (0, 1):
                u = (c[0], y + 1, c[2] + k)
                s.g.id[u], s.g.flat[u], s.g.mat[u] = s.g.piece("Head"), False, 0
                s.g.col[u] = vf.hexrgb(DARK)
    bb = s.pick("^Crest_baby$")
    for sd in (1, -1):
        s.decal([" www ", "wkkkw", "wkwkw", "wkkkw", " www "], {"w": ("FFFFFF", "flat"), "k": ("1A1010", "flat")}, (3 * sd - 2, 8), ax=1, only=bb)
    s.decal(["k k", " k "], {"k": ("2A5A2A", "flat")}, (-1, 3), ax=1, only=bb)
    # two smaller eggs in the nest
    for x, y, z, c, d in ((-14, 14, -13, "8CC8FF", "FFFFFF"), (13, 16, -15, "FF9CC8", "FFF0A8")):
        m = s.ell((x, y, z), (4.4, 4, 5.2), "Head_egg2", c, over=False)
        s.paint(m & s.pick("egg2") & ((np.floor((X - x + 20) / 2) + np.floor((Z - z + 20) / 2)) % 4 == 0), d)
    s.crumbs()


TWEAKS["Egg-Keeper Dragon"] = fish(egg_keeper_dragon, (0, -21, -29), (49, 23, 56), res=98, view="front", tones={"grain": 0.1, "scales": 0, "rays": 0, "dither": 0, "light": 0.7, "edge": 0.3, "crease": 0.7})


# ================================================================================================ 18 Cosmic Overlord
def cosmic_overlord(s):
    X, Y, Z = s.X, s.Y, s.Z
    SKIN, DARK, LITE, MINT, TEAL, GOLD, DGOLD, NIGHT, ROBE, WHITE, INK = "7A3CD8", "4C2090", "A874FF", "6EFFDC", "28B8A0", "FFC83E", "C07E22", "1C1048", "C0245E", "FFF6FF", "1A0C30"
    # a planet it sits on
    pl = s.ell((0, 0, -20), (12, 12, 12), "Head_planet", "2E8CC8", p=3)
    s.paint(pl & (np.sin(X * 0.45 + 1) + np.sin(Z * 0.6 + Y * 0.3) + np.sin(Y * 0.5 - X * 0.2) > 0.75), "5CC86A")
    s.paint(pl & (Z < -28), WHITE)
    # cape behind it: stars inside, white fur at the edge
    P = [(-1, 16), (12, 14), (19, 4), (24, -10), (29, -24), (30, -30), (20, -33), (10, -31), (-1, -33)]
    yy = np.round(-11 - (20 - np.abs(Z + 8) * 0.3) * 0.16 + np.abs(X) * 0.10)
    cp = s.inside(P, np.abs(X), Z) & (Y <= yy) & (Y > yy - 2)
    cp |= cp[::-1]
    s.put(cp, "Head_robe", ROBE, over=False)
    s.paint(s.pick("robe") & (Y > yy - 1), NIGHT)
    d = nd.distance_transform_edt(cp.any(1))[:, None, :] * np.ones(s.g.shape)
    s.paint(s.pick("robe") & (d < 4), GOLD)
    s.paint(s.pick("robe") & (d < 2.9), WHITE)
    s.paint(s.pick("robe") & (d < 2.9) & (X % 5 < 1) & (Z % 6 < 2), INK)
    # head: a great brain of a dome with bright veins
    hd = s.path([(0, 0, -5, 10), (0, 0, 3, 11.6), (0, -1, 13, 14), (0, -2, 18, 13)], "Head", SKIN, p=3.2)
    s.paint(hd & (Z < 0), DARK)
    ang = np.degrees(np.arctan2(X, Y + 1))
    vein = np.abs(np.abs(ang) - 48 - 9 * np.sin(Z * 0.7)) < 4
    vein |= np.abs(np.abs(ang) - 92 - 9 * np.sin(Z * 0.6 + 2)) < 4
    vein |= np.abs(np.abs(ang) - 138 - 9 * np.sin(Z * 0.7 + 1)) < 5
    s.paint(hd & (Z > 12) & vein, MINT, glow=True)
    # a fur collar with a jewel
    q, sl = np.hypot(X / 1.08, Y), np.round(-0.2 * Y)
    co = (q <= 13.4) & (np.abs(Z + 1 - sl) <= 1.1) | (q <= 14.6 + 0.0 * X) & (Z + 3 - sl <= 0) & (Z + 3 - sl >= -2 - 2 * (np.abs(((np.degrees(np.arctan2(X, Y)) + 360 + 15) % 30) - 15) < 8))
    s.put(co & (Y > -10), "Head_collar", WHITE)
    co &= s.pick("collar")
    s.paint(co & (np.abs(((np.degrees(np.arctan2(X, Y)) + 360) % 30) - 15) < 3) & (np.abs(Z + 4 - sl) < 0.6), INK)
    # crown
    cr = s.disc((0, -1, 26), 2, 10, 4, "Crown", GOLD)
    s.paint(cr & (Z == 24), DGOLD)
    s.cut(cr & (np.hypot(X, Y + 1) < 8) & (Z > 26))
    r, a = np.hypot(X, Y + 1), np.degrees(np.arctan2(X, Y + 1))
    k = np.abs(((a + 360 + 30) % 60) - 30) / 30
    pk = (r <= 10.35) & (r > 7.7) & (Z >= 27) & (Z <= 36 - k * 12)
    s.put(pk, "Crown", GOLD)
    s.paint(pk & (Z > 35 - k * 12), "FFF0A8")
    s.paint(cr & (Z >= 25) & (Z <= 26) & (k < 0.16), "FF3C8C")
    for t in range(6):
        q = math.radians(t * 60)
        s.ell((9 * math.sin(q), -1 + 9 * math.cos(q), 37), (1.5, 1.5, 1.5), "Crown", MINT, glow=True)
    # arms: four that hold the planet, two that hold its treasures
    cols = [SKIN, SKIN, SKIN, LITE, LITE]
    A = {1: [(9, 4, -4, 3.8), (19, 8, -8, 3.4), (28, 9, -3, 2.8), (31, 9, 6, 2.2), (28, 10, 11, 1.8)], 3: [(6, 7, -7, 3.8), (10, 11, -12, 3.4), (13, 11, -20, 2.8), (15, 11, -28, 2.1), (20, 12, -30, 1.4)], 5: [(9, -2, -7, 3.8), (16, -1, -15, 3.4), (18, 1, -24, 2.7), (25, 3, -29, 2), (31, 4, -26, 1.3)]}
    for n, pts in A.items():
        w = s.curl(pts, f"Arm{n}", cols, p=4)
        s.paint(w & s.pick(f"^Arm{n}_") & (np.floor(s.T * 16) % 4 == 0), DARK)
        su = {1: s.D[..., 1], 3: s.D[..., 0] * 0.8 + s.D[..., 1] * 0.3, 5: s.D[..., 1]}[n]
        s.paint(w & s.pick(f"^Arm{n}_") & (su > 0.68), "D8B8FF")
    s.mirror({"Arm1": "Arm2", "Arm3": "Arm4", "Arm5": "Arm6"})
    # face: one ruling eye, two that agree with it, a stern little beard of tentacles
    fc = s.pick("^Head$")
    s.eye(0, 13, 5.5, iris=GOLD, pupil=INK, front=True, x=0, only=fc, bulge=2)
    for sd in (1, -1):
        s.eye(0, 7.5, 3.5, iris=TEAL, pupil=INK, front=True, x=8 * sd, only=fc, bulge=2)
    o = s.outer(1, 1)
    for sd in (1, -1):
        for x in range(0, 13):
            z = round(17.4 - (4 if x < 5 else 0) * 0 + (x * 0.0) - 0) if x < 5 else round(11 + (x - 5) * 0.35)
            i = s.cell(sd * x, 0, z)
            y = o[i[0], i[2]]
            for k2 in (0, 1):
                u = (i[0], y + 1, i[2] + k2)
                s.g.id[u], s.g.flat[u], s.g.mat[u] = s.g.piece("Head"), False, 0
                s.g.col[u] = vf.hexrgb(DARK)
    s.decal(["k       k", "kkwkkkwkk", " kkkkkkk "], {"k": (INK, "flat"), "w": (WHITE, "flat")}, (-4, 3), ax=1, only=fc)
    s.gear((0, 12.5, -4), 1, 2.6, 8, 3, "Head_collar", GOLD, tooth=1.2)
    s.ell((0, 14, -4), (1.6, 1.4, 1.6), "Head_collar", MINT, glow=True)
    # sceptre (its left): a ringed world; its right hand: a small galaxy
    x0, y0 = 29, 11
    st = s.path([(x0, y0, -16, 1), (x0, y0, 24, 1)], "Arm1_2_staff", GOLD)
    s.paint(st & (Z % 8 < 2), DGOLD)
    s.gear((x0, y0, 23), 2, 2.4, 6, 2, "Arm1_2_staff", GOLD, tooth=1)
    s.ell((x0, y0, 30), (5, 5, 5), "Arm1_2_staff", "FF6EA8")
    w = s.pick("staff") & (Z > 24)
    s.paint(w & (np.floor(Z + X * 0.3) % 4 == 0), "FFB4D0")
    ring = (np.hypot(X - x0, (Y - y0)) <= 8.6) & (np.hypot(X - x0, Y - y0) > 6.2) & (np.abs(Z - 30 - np.round((X - x0) * 0.3)) < 0.6)
    s.put(ring, "Arm1_2_staff", GOLD)
    x0, z0 = -28, 20
    rr, aa = np.hypot(X - x0, Z - z0), np.arctan2(Z - z0, X - x0)
    sw = (aa / (2 * math.pi) * 2 + rr * 0.11) % 1
    gal = (rr <= 9.4) & (np.abs(Y - 11) <= 1) & ((sw < 0.62) | (rr < 4))
    s.put(gal, "Arm2_2_galaxy", "5A34C8")
    s.paint(gal & (sw < 0.40), "FF5CC0")
    s.paint(gal & (sw < 0.18), "FFE0F4")
    s.ell((x0, 11, z0), (2.6, 2.6, 2.6), "Arm2_2_galaxy", "FFF6C0", glow=True)
    s.crumbs()


TWEAKS["Cosmic Overlord"] = fish(cosmic_overlord, (0, -19, -37), (40, 19, 41), res=80, view="front", tones={"grain": 0.1, "scales": 0, "rays": 0, "dither": 0, "light": 0.7, "edge": 0.3, "crease": 0.7})


# ================================================================================================ 19 First Star
def first_star(s):
    X, Y, Z = s.X, s.Y, s.Z
    CREAM, SUN, GOLD, ORANGE, RED, PINK, WHITE, INK = "FFFBE0", "FFE680", "FFC63C", "FF8A34", "F0502E", "FF5CA0", "FFFFFF", "3A1420"
    r, a = np.hypot(X, Z), np.arctan2(X, Z)
    # corona: three crowns of flame, one behind the other
    def flames(n, r0, r1, turn, y0, y1, bend, cols, piece):
        t = ((a + turn + bend * (r - r0) / r0) / (2 * math.pi) * n) % 1
        lim = r0 + (r1 - r0) * (1 - np.abs(t - 0.5) * 2) ** 0.8 * (1 - 0.22 * ((np.floor(((a + turn) / (2 * math.pi) * n) % n)) % 2))
        m = (r <= lim) & (Y >= y0) & (Y <= y1) & (r > 10)
        s.put(m, piece, cols[0], over=False)
        m &= s.pick(piece)
        s.paint(m & (lim - r < 5), cols[1])
        s.paint(m & (lim - r < 1.6), cols[2])
        return m
    flames(14, 25, 40, 0.0, -7, -6, 0.5, ("A81E58", "D83A78", PINK), "Crest_corona")
    flames(12, 23, 34, 0.26, -5, -4, 0.45, ("D8401E", "F0602A", ORANGE), "Crest_flame")
    # the star: bevelled like a cut stone, light on the upper side of every ray
    pn = np.floor((a / (2 * math.pi) * 10) % 10)
    for R, h, c in ((31, 2, "F0A028"), (28, 4, GOLD), (23, 6, SUN), (13.4, 8, CREAM)):
        m = (star2(X, Z, R, inner=0.5) if h < 8 else r <= R) & (np.abs(Y) <= h)
        s.put(m, "Head", c)
        if h > 2:
            half = (np.floor(((a % (2 * math.pi)) / (2 * math.pi) * 10)) % 2 == 0)
            s.paint(m & half & (np.abs(Y) >= h - 1), {GOLD: "FFD45C", SUN: "FFF0A8", CREAM: CREAM}[c])
    body = s.pick("^Head$")
    s.paint(body & (np.abs(Y) <= 0) & ~star2(X, Z, 29.4, inner=0.5), WHITE, glow=True)
    # old freckles of light
    for x, z in ((17, 5), (15, 7), (19, 7), (0, 21), (-2, 18), (2, 17), (11, -15), (13, -17), (12, -12)):
        for sd in (1, -1):
            s.paint(body & (X == sd * x) & (Z == z), WHITE, flat=True)
    # face
    fc = s.pick("^Head$")
    for sd in (1, -1):
        s.eye(0, 2, 4.5, iris=ORANGE, pupil=INK, front=True, x=6 * sd, only=fc, bulge=3)
    s.decal(["k       k", "kk     kk", " kkkkkkk ", "  krrrk  ", "   kkk   "], {"k": (INK, "flat"), "r": ("FF6A7A", "flat")}, (-4, -4), ax=1, only=fc)
    for x in (-12, 9):
        s.decal([" pp ", "pppp", " pp "], {"p": ("FFA08A", "flat")}, (x, -4), ax=1, only=fc)
    o = s.outer(1, 1)
    for sd in (1, -1):
        for x in range(3, 12):
            i = s.cell(sd * x, 0, 8 + (x < 9) * (x > 3))
            y = o[i[0], i[2]]
            u = (i[0], y + 1, i[2])
            s.g.id[u], s.g.flat[u], s.g.mat[u] = s.g.piece("Head"), False, 0
            s.g.col[u] = vf.hexrgb(ORANGE)
    # behind: a spiral of young fire
    bk = s.pick("^Head$") & (Y < -7) & (r <= 13.6)
    s.paint(bk, "A81E58")
    s.paint(bk & (((a / (2 * math.pi)) * 5 + r * 0.13) % 1 < 0.5), "FF8A34")
    s.paint(bk & (((a / (2 * math.pi)) * 5 + r * 0.13) % 1 < 0.22), "FFE680")
    s.paint(bk & (r < 3.4), "FFFBE0")
    # a crown of light on the top ray
    for x, h in ((0, 11), (5, 7), (-5, 7)):
        s.crystal((x, 0, 27 - 1.5 * abs(x)), (x * 2, 0, 29 + h), 2, "Crown", light=WHITE, main=SUN, dark=GOLD, tip=0.6, sides=4)
    # the first worlds go round it on one golden path
    R = 37
    ti, ro = math.radians(66), math.radians(-24)
    def orb(t):
        x, y, z = R * math.cos(t), R * 0.62 * math.sin(t) * math.sin(ti), -R * 0.9 * math.sin(t) * math.cos(ti)
        return np.array([x * math.cos(ro) - z * math.sin(ro), y, x * math.sin(ro) + z * math.cos(ro)])
    ring = s.path([(*orb(t), 0.9) for t in np.linspace(0, 2 * math.pi, 49)], "Head_orbit", GOLD, over=False)
    s.paint(ring & s.pick("orbit") & (np.floor(s.T * 60) % 3 == 0), "FFF0B0")
    def world(t, rad, c1, c2, fn):
        c = orb(t)
        m = s.ell(c, (rad, rad, rad), "Head_orbit", c1)
        s.paint(m & fn(X - c[0], Y - c[1], Z - c[2]), c2)
        return c
    world(math.radians(8), 5, "3C9CF0", "5CD07A", lambda x, y, z: np.sin(x * 0.9 + 1) + np.sin(z * 1.1) + np.sin(y) > 0.5)
    c = world(math.radians(196), 4.2, "E8A0FF", "FFE0FF", lambda x, y, z: np.floor(z + 20) % 3 == 0)
    q = np.hypot(X - c[0], Y - c[1])
    s.put((q <= 7.4) & (q > 5.4) & (np.abs(Z - c[2] - np.round((X - c[0]) * 0.35)) < 0.6), "Head_orbit", SUN)
    world(math.radians(118), 3.2, "FF6A4A", "FFB08A", lambda x, y, z: (np.floor(x + 20) + np.floor(z + 20)) % 4 == 0)
    world(math.radians(305), 3, "6EF0E0", "FFFFFF", lambda x, y, z: z > 1)
    # five rays are its arms
    b = s.pick("^Head$")
    k = np.floor(((a / (2 * math.pi) * 5) + 0.5) % 5)
    for n in range(5):
        s.g.id[b & (k == n) & (r > 14)] = s.g.piece(f"Arm{n + 1}_0")
        s.g.id[b & (k == n) & (r > 20)] = s.g.piece(f"Arm{n + 1}_1")
    s.crumbs()


TWEAKS["First Star"] = fish(first_star, (0, -24, -41), (45, 24, 43), res=90, view="front", tones={"grain": 0.2, "scales": 0, "rays": 0.2, "edge": 0.6})


