"""Dream group A: 16 fish sculpted by hand from nothing. Every place and size below is in "cells": 1 cell = 0.05 shape units,
which is one voxel at the normal detail of the fish."""
import math

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator

U = 0.05


class Clay:
    """a few more tools round a Grid, measured in cells"""

    def __init__(self, g):
        self.g = g
        self.x, self.y, self.z = [c / U for c in g.centres()]
        self.h = g.h / U
        self.ax = np.abs(self.x)
        self.rnd = np.random.RandomState(sum(map(ord, g.name)))

    def put(self, m, piece, col, over=True, **kw):
        return self.g._put(m, piece, col, over, **kw)

    def dye(self, m, col, **kw):
        self.g.fill(m, col=col, **kw)

    def pick(self, rx):
        return self.g.pick(rx)

    def solid(self):
        return self.g.id > 0

    # -- shapes
    def loft_mask(self, keys, p=2.0, y=None, z=None, grow=0.0):
        """a body along y: keys = [(y, middle z, half width, half height), ...] from tail to nose"""
        k = np.array(sorted(keys), float)
        y = self.y if y is None else y
        z = self.z if z is None else z
        t = np.clip(y, k[0, 0], k[-1, 0])
        zc, rx, rz = [PchipInterpolator(k[:, 0], k[:, i])(t) for i in (1, 2, 3)]
        rx, rz = np.maximum(rx + grow, 0.3), np.maximum(rz + grow, 0.3)
        return (y >= k[0, 0]) & (y <= k[-1, 0]) & ((self.ax / rx) ** p + (np.abs(z - zc) / rz) ** p <= 1)

    def loft(self, keys, piece, col, p=2.0, over=True, **kw):
        return self.put(self.loft_mask(keys, p), piece, col, over, **kw)

    def lathe_mask(self, keys, c=(0, 0), grow=0.0, step=0, p=2.0):
        """a round thing standing up: keys = [(z, radius), ...]; step = height of its steps (fewer triangles)"""
        k = np.array(sorted(keys), float)
        z = (np.floor(self.z / step) + 0.5) * step if step else self.z
        r = PchipInterpolator(k[:, 0], k[:, 1])(np.clip(z, k[0, 0], k[-1, 0])) + grow
        return (self.z >= k[0, 0]) & (self.z <= k[-1, 0]) & (np.abs(self.x - c[0]) ** p + np.abs(self.y - c[1]) ** p <= r ** p)

    def egg_mask(self, c, r, u=None, n=None, p=2.0):
        """an ellipsoid; r = (along u, across, along n). u = its long direction, n = the direction it is flat in"""
        if u is None:
            u, n = (1, 0, 0), (0, 0, 1)
            r = np.broadcast_to(np.asarray(r, float), 3)
        u = np.asarray(u, float) / np.linalg.norm(u)
        n = np.asarray(n, float)
        n = n - u * (n @ u)
        n /= np.linalg.norm(n)
        v = np.cross(n, u)
        d = np.stack([self.x - c[0], self.y - c[1], self.z - c[2]], -1)
        r = np.maximum(np.asarray(r, float), 0.56 * self.h)
        return np.abs((d @ u) / r[0]) ** p + np.abs((d @ v) / r[1]) ** p + np.abs((d @ n) / r[2]) ** p <= 1

    def egg(self, c, r, piece, col, u=None, n=None, over=True, p=2.0, **kw):
        return self.put(self.egg_mask(c, r, u, n, p), piece, col, over, **kw)

    def box(self, lo, hi, piece, col, over=True, **kw):
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        m = (self.x >= lo[0]) & (self.x <= hi[0]) & (self.y >= lo[1]) & (self.y <= hi[1]) & (self.z >= lo[2]) & (self.z <= hi[2])
        return self.put(m, piece, col, over, **kw)

    def tube(self, pts, r, piece, col, over=True, flat=(1, 1, 1), **kw):
        return self.g.tube(np.asarray(pts, float) * U, np.asarray(r, float) * U, piece, col, over, flat, **kw)

    def path(self, pts):
        """for every cell: how far along the line through the points its nearest place is, and how far away (in y, z)"""
        p = np.asarray(pts, float)
        best, s = np.full(self.x.shape, 1e9), np.zeros(self.x.shape)
        run = 0.0
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            n = np.hypot(*d)
            t = np.clip(((self.y - a[0]) * d[0] + (self.z - a[1]) * d[1]) / n ** 2, 0, 1)
            far = np.hypot(self.y - a[0] - t * d[0], self.z - a[1] - t * d[1])
            m = far < best
            best[m], s[m] = far[m], (run + t * n)[m]
            run += n
        return s, best, run

    def poly(self, pts, smooth=0):
        """mask of an outline in the y-z plane, for every x"""
        o = np.asarray(pts, float)
        for _ in range(smooth):  # rounder corners
            n = np.roll(o, -1, 0)
            o = np.stack([o * 0.75 + n * 0.25, o * 0.25 + n * 0.75], 1).reshape(-1, 2)
        m = np.zeros(self.x.shape, bool)
        for (y1, z1), (y2, z2) in zip(o, np.roll(o, -1, 0)):
            if z1 != z2:
                m ^= ((z1 > self.z) != (z2 > self.z)) & (self.y < (y2 - y1) * (self.z - z1) / (z2 - z1) + y1)
        return m

    def fin(self, pts, piece, col, rim=None, thick=0.6, smooth=1, over=False, base=None, ray=None, every=2):
        """a flat fin: outline in y-z, `thick` = half width in x. rim = colour of its edge. ray = colour of rays from the point base"""
        m = self.poly(pts, smooth)
        core = nd.binary_erosion(m, np.ones((1, 3, 3)))
        near = self.ax <= max(thick, 0.55 * self.h)
        if thick > 1:
            near = (self.ax <= 0.55 * self.h) | (near & core)
        a = self.put(m & near, piece, col, over)
        if ray:
            t = np.arctan2(self.z - base[1], self.y - base[0] + 1e-6)
            far = np.hypot(self.z - base[1], self.y - base[0])
            top = far[m].max()
            self.dye(a & (np.floor(t * top / every / 1.4) % 2 == 0), ray)
        if rim:
            self.dye(a & ~core, rim)
        return a

    def shell(self, m):
        return m & ~nd.binary_erosion(m, border_value=0)

    def spine(self, joints):
        """cut everything named Body... into Spine1_0, Spine1_1 ... at these y places"""
        self.g.spine("^Body", [j * U for j in joints])

    # -- little pictures on the outside. rows from top to bottom; "." = leave
    def stamp(self, rows, cols, at, face="side", lift=0, piece=None, both=True):
        """face side: at = (y, z) of the first letter, letters run from the nose to the tail, on both sides.
        face front: at = (x, z) of the middle of the first row; face top: at = (x, y) of the middle of the first row"""
        g = self.g
        solid = g.id > 0
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch in ". ":
                    continue
                mid = (len(row) - 1) / 2
                if face == "side":
                    _, j, k = g.at(0, (at[0] - c * self.h) * U, (at[1] - r * self.h) * U)
                    line, ax, ways = (slice(None), j, k), 0, ((1, -1) if both else (both or -1,))
                elif face == "front":
                    i, _, k = g.at((at[0] + (mid - c) * self.h) * U, 0, (at[1] - r * self.h) * U)
                    line, ax, ways = (i, slice(None), k), 1, (1,)
                else:
                    i, j, _ = g.at((at[0] + (mid - c) * self.h) * U, (at[1] - r * self.h) * U, 0)
                    line, ax, ways = (i, j, slice(None)), 2, (1,)
                if any(not isinstance(q, slice) and not 0 <= q < s for q, s in zip(line, g.shape)):
                    continue
                on = np.nonzero(solid[line])[0]
                if not len(on):
                    continue
                for w in ways:
                    q = on.max() if w > 0 else on.min()
                    u = list(line)
                    u[ax] = q
                    old = g.names[g.id[tuple(u)]]
                    for up in range(0, lift + 1):
                        u[ax] = q + w * up
                        t = tuple(u)
                        col, *more = (cols[ch],) if isinstance(cols[ch], str) else cols[ch]
                        if up or piece:
                            g.id[t] = g.piece(piece or old)
                        g.col[t] = [int(col[a:a + 2], 16) for a in (0, 2, 4)]
                        g.flat[t] = True
                        g.mat[t] = more[0] if more else 0


    def socket(self, mid, r, col, axis=0, ways=(1, -1), wide=1.0):
        """a ring of another colour round an eye of r voxels that comes later, so its white stays readable. mid in cells"""
        g = self.g
        a, b = [k for k in range(3) if k != axis]
        q = (np.asarray(mid, float) * U - g.lo) / g.h - 0.5
        ca, cb = (math.floor(q[a]) + 0.5, math.floor(q[b]) + 0.5) if round(r * 2) % 2 == 0 else (round(q[a]), round(q[b]))
        solid = g.id > 0
        for i in range(int(ca - r - 3), int(ca + r + 4)):
            for j in range(int(cb - r - 3), int(cb + r + 4)):
                if not (0 <= i < g.shape[a] and 0 <= j < g.shape[b]):
                    continue
                if (abs(i - ca) ** 2.5 + abs(j - cb) ** 2.5) ** 0.4 > r + 0.35 + wide:
                    continue
                line = [0, 0, 0]
                line[a], line[b], line[axis] = i, j, slice(None)
                on = np.nonzero(solid[tuple(line)])[0]
                if axis:
                    on = on[np.abs(on - q[axis]) < r + 4]
                if len(on):
                    for w in ways:
                        line[axis] = on.max() if w > 0 or axis else on.min()
                        g.col[tuple(line)] = [int(col[t:t + 2], 16) for t in (0, 2, 4)]
                        g.mat[tuple(line)] = 0


def look(y, z, x, r=1):
    """two eyes on the sides"""
    return [((s * x * U, y * U, z * U), r * U, (s, 0, 0)) for s in (1, -1)]


def face(x, z, y, r=1, way=(0, 1, 0)):
    return [((s * x * U, y * U, z * U), r * U, way) for s in (1, -1)]


def eye(at, r, iris=None, **kw):
    """r = exact half width in voxels. Good ones: 2.9, 3.4, 3.9 (8 wide), 4.6 (9 wide), 5.3"""
    iris = iris or "262634"
    e = {"at": at, "size": 1, "min": r, "max": r, "bulge": 2, "white": "FFFFFF", **kw}
    e["iris"] = iris
    return e


def eyeart(g, rows, cols):
    """paint the stamped side eyes by hand: rows from the top, first letter = toward the nose"""
    for side in (1, -1):
        m = g.pick("^Eye$") & ((g.centres()[0] > 0) == (side > 0))
        if not m.any():
            continue
        q = np.argwhere(m)
        top, front = q[:, 2].max(), q[:, 1].max()
        for i, j, k in q:
            r, c = top - k, front - j
            if r < len(rows) and c < len(rows[r]) and rows[r][c] in cols:
                h = cols[rows[r][c]]
                g.col[i, j, k] = [int(h[t:t + 2], 16) for t in (0, 2, 4)]


def room(view, x, y, z):
    return (view, (-x * U, y[0] * U, z[0] * U), (x * U, y[1] * U, z[1] * U))


TWEAKS = {}


# ------------------------------------------------------------------------------------------------ Sock Fish
def sock(g):
    c = Clay(g)
    red, white, blue = "FF6060", "FFFFFF", "4060FF"
    way = [(13.5, -3), (4, -2), (-5, -2.5), (-10, 4), (-13, 11), (-14.5, 18)]
    s, far, n = c.path(way)
    r = PchipInterpolator([0, 5, 12, 18.5, 23, 28, n - 6, n], [6.6, 7.2, 7.1, 7.4, 7.2, 6.4, 6.6, 6.8])(np.clip(s, 0, n))
    body = (far / r) ** 2.2 + (c.ax / (r * 0.95)) ** 2.2 <= 1
    end = (c.y + 14.5) * (-1.5) + (c.z - 18) * 7 > 0  # cut the leg straight
    c.put(body & ~end, "Body", red)
    c.dye(body & (((s + 1.5) % 5) < 2), white)
    # toe, heel
    c.dye(body & (s < 1) & (c.y > 14.6), blue)
    c.dye(c.egg_mask((0, -11.5, -8), (12, 8, 6.6)), blue)
    # cuff with ribs, open on top
    cuff = ((far <= r + 1) & (c.ax <= r * 0.95 + 1) & ((far / (r + 1.1)) ** 2.2 + (c.ax / (r * 0.95 + 1.1)) ** 2.2 <= 1)) & (s > n - 5.6) & ~end
    c.put(cuff, "Body_cuff", blue)
    ang = np.arctan2(c.x, (c.y - (-13.5)) * 1.0 + (c.z - 14) * 0.2)
    c.dye(cuff & (np.floor(ang * 3.6) % 2 == 0), "2E46C8")
    lip = cuff & (s > n - 1.3)
    c.dye(lip, "7F96FF")
    hole = (far <= r - 1.7) & (c.ax <= r * 0.95 - 1.7) & (s > n - 3.5)
    g.clear(hole)
    c.dye(nd.binary_dilation(hole) & body, "8C2A3C")
    # fins
    c.fin([(5, 3), (1.5, 9.5), (-3, 10.5), (-6.5, 8), (-5, 3)], "Body_fin", blue, rim="8FA4FF", thick=1.2, base=(1, 0), ray="3450DC")
    g.clear(c.pick("Body_fin") & (s > 21))
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 7.6, 1.5, -5.5), (4.6, 2.9, 0.9), f"Fin_pectoral_{q}", blue, u=(k * 0.75, -0.9, -0.35), n=(0.25 * k, -0.3, 1), over=False)
    c.socket((6, 9.0, -0.6), 3.9, "3A2A66")
    # a darned patch and a stitched smile
    c.stamp(["w.w.w.", ".yyyyw", "wyyyy.", ".yyyyw", "wyyyy.", ".w.w.w"], {"w": "2E46C8", "y": "FFD94A"}, (-9, 8.2))
    c.stamp([".....w", "...ww.", "www..."], {"w": "FFFFFF"}, (18.5, -4.4))
    c.stamp(["wwwwwwwww"], {"w": "FFFFFF"}, (0, -6.4), "front")
    c.stamp(["ppp", "ppp"], {"p": "FFB0B8"}, (7.5, -6.4))
    head = c.pick("^Body") & (c.y > 4) & (s < 14)
    ids = {"Body": "Head", "Body_fin": "Head_fin"}
    for a, b in ids.items():
        g.id[head & c.pick(f"^{a}$")] = g.piece(b)
    # bends along the leg
    m = c.pick("^Body")
    for i, (a, b) in enumerate([(0, 17), (17, 24.5), (24.5, n - 5.6), (n - 5.6, 99)]):
        for nm in ("", "_fin", "_cuff"):
            q = c.pick(f"^Body{nm}$") & m & (s >= a) & (s < b)
            if q.any():
                g.id[q] = g.piece(f"Spine1_{i}{nm}")


TWEAKS["Sock Fish"] = {
    "blank": room("side", 9, (-22, 20), (-11, 20)), "paint": sock,
    "eye": eye(look(9.0, -0.6, 6), 3.9, "38B0F0", bulge=3), "tones": {"scales": 0.4},
}


# ------------------------------------------------------------------------------------------------ Rubber Ducky Fish
def ducky(g):
    c = Clay(g)
    yel, org = "FFE030", "FF8A20"
    body = c.loft([(-19, 4.5, 0.5, 0.6), (-17, 3.2, 2.6, 2.2), (-13, 0, 6.2, 5), (-7, -3.5, 9.2, 7.6), (0, -5, 10.2, 8), (7, -4.8, 9.8, 8), (12, -3.8, 7.4, 6.6), (15, -3, 2.5, 3)], "Body", yel, p=2.2)
    c.egg((0, 8, 9), (8.6, 8.8, 8.4), "Head", yel)
    c.put(body & (c.y > 5), "Head", yel)
    c.dye(c.solid() & (c.z < -8.5), "F5C21C")
    c.dye(c.solid() & (c.z < -11), "E8AC18")
    # bill, a little open
    c.egg((0, 17.3, 8.2), (4.6, 4.8, 1.7), "Head_bill", org)
    c.egg((0, 20.2, 9.3), (3.6, 2.2, 1.0), "Head_bill", "FFA544")
    c.egg((0, 16.6, 5.6), (3.4, 3.6, 1.1), "Head_bill", "E06A14")
    c.stamp(["k.k"], {"k": "A84508"}, (0, 9.6), "front")
    # soap foam
    for x, y, z, r in ((-3.6, 4.6, 16.4, 3), (3.4, 3.6, 16.2, 3.2), (0, 1.0, 15.2, 3.4), (-5.6, 1.2, 13.8, 2.4), (5.8, 0.6, 13.4, 2.3), (0, 5.2, 17.6, 2.2)):
        m = c.egg((x, y, z), r, "Head_foam", "FFFFFF")
        c.dye(m & (c.z < z - r * 0.35), "C4E2FF")
    for x, y, z, r in ((-6.6, 4.6, 14.6, 1.7), (6.9, 3.6, 14.4, 1.6), (1.8, 7.2, 17.2, 1.5)):
        c.egg((x, y, z), r, "Head_foam", "A8DCFF")
    c.socket((7.5, 9.8, 9.6), 3.9, "E0A810")
    # wings: three feathers
    for k, q in ((1, "L"), (-1, "R")):
        for a, (dy, dz, col) in enumerate(((-1.8, -1.8, "D8960E"), (-0.8, 0.4, "F2BC1E"), (0.6, 2.6, "FFEE70"))):
            c.egg((k * 10.2, -3 + dy, -4 + dz), (6.8 - a * 0.9, 2.5, 1.5), f"Fin_pectoral_{q}", col, u=(k * 0.32, -1, 0.34), n=(1, k * 0.3, 0))
    # fish tail and back fin
    c.fin([(-15.5, 2), (-19, 10), (-24, 14.5), (-24.5, 9), (-22, 4), (-23.5, -1), (-23.5, -6.5), (-18.5, -3.5)], "Body_tail", org, rim="FFB45C", thick=1.2, base=(-13, 3), ray="EC7212")
    c.fin([(-0.5, 1.5), (-5, 8.5), (-10, 9.5), (-10.5, 5), (-12, 1.5)], "Body_dorsal", org, rim="FFB45C", thick=1.2, base=(-4, -4), ray="EC7212")
    c.stamp(["ww.", ".ww", "..w"], {"w": "FFFFFF"}, (8.2, -1.8))
    c.stamp([".pp.", "pppp", ".pp."], {"p": "FFB040"}, (9.8, 5.2))
    c.spine([-2, -9, -16])


TWEAKS["Rubber Ducky Fish"] = {
    "blank": room("side", 13, (-24.5, 21.5), (-13, 21)), "paint": ducky,
    "eye": eye(look(9.8, 9.6, 7.5), 3.9, bulge=4), "tones": {"scales": 0, "grain": 0.5, "grain1": 0.4},
}


# ------------------------------------------------------------------------------------------------ Pillow Puffer
def pillow(g):
    c = Clay(g)
    lav, wht = "C0B0FF", "FAF8FF"
    H = 15.5
    y, z = c.y + 1.5, c.z
    u, v = np.abs(y / H), np.abs(z / H)
    pull = 0.21  # the sides curve in, the corners reach out
    u2, v2 = u / (1 - pull * (1 - np.clip(v, 0, 1) ** 2)), v / (1 - pull * (1 - np.clip(u, 0, 1) ** 2))
    puff = 11 * np.clip((1 - np.clip(u2, 0, 1) ** 2.2) * (1 - np.clip(v2, 0, 1) ** 2.2), 0, 1) ** 0.44
    r = np.hypot(y + 4.5, z)
    puff = puff - 3.4 * np.exp(-(r / 2.4) ** 2)  # the button pulls it in
    inside = (u2 <= 1) & (v2 <= 1)
    m = inside & (c.ax <= np.maximum(puff, 1.2))
    c.put(m, "Body", wht)
    c.dye(m & (c.z < -4.5) & (c.ax < 9.5), "ECE6FF")
    # little diamonds, folds round the button
    d = (np.abs((y + 60) % 7 - 3.5) + np.abs((z + 3.5 * (np.floor((y + 60) / 7) % 2) + 60) % 7 - 3.5))
    c.dye(m & (d < 1.3) & (r > 6), "C3B4FF")
    c.dye(c.shell(m) & (r > 2) & (r < 6.6) & (np.abs(np.abs(z) - np.abs(y + 4.5)) < 0.8), "A998E4")
    # piping round the edge, tassels
    edge = inside & ((u2 > 1 - 1.5 / H) | (v2 > 1 - 1.5 / H))
    c.put(edge & (c.ax <= 1.6), "Body", lav)
    c.dye(edge & (c.ax > 0.9), "A898F4")
    for sy in (1, -1):
        for sz in (1, -1):
            p = np.array([-1.5 + sy * (H - 0.6), sz * (H - 0.6)])
            c.egg((0, *p), 2.2, "Body", "9080E8")
            c.egg((0, p[0] + sy * 1.9, p[1] + sz * 1.9), (2.6, 2.4, 2.2), "Body", lav, u=(0, sy, sz), n=(1, 0, 0))
    # button
    for k in (1, -1):
        c.egg((k * 6.8, -6, 0), (1.4, 2.4, 2.4), "Body", "8C78F0")
    # fins like little feathers
    c.fin([(-11, 3), (-17, 8.5), (-22, 7), (-20, 2.8), (-23, 0), (-20, -2.8), (-22, -7), (-17, -8.5), (-11, -3)], "Tail", lav, rim="F0EAFF", thick=1.2, base=(-9, 0), ray="AE9CF6")
    c.fin([(3, 9), (1, 16.5), (-3, 18.6), (-7, 17), (-6.5, 9)], "Body", lav, rim="F0EAFF", thick=1.2, base=(-1, 4), ray="AE9CF6")
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 11, -1.5, -6), (4.8, 3.2, 1.1), f"Fin_pectoral_{q}", lav, u=(k * 0.75, -0.8, -0.2), n=(k * 0.3, 0.2, 1), over=False)
    c.socket((8.5, 5.0, 3.0), 3.9, "A998E4")
    # a small mouth over the front seam
    c.egg((0, 11.2, -3.4), (2.6, 1.6, 1.7), "Head", "FF9EC4")
    c.stamp(["kkk"], {"k": "8A3560"}, (0, -3.2), "front")
    c.stamp([".pp.", "pppp", ".pp."], {"p": "FFB4D4"}, (6.8, -3.0))
    g.id[c.pick("^Body") & (c.y > 0.5)] = g.piece("Head")
    g.id[c.pick("^Body")] = g.piece("Spine1_0")
    t = c.pick("^Tail")
    g.id[t & (c.y > -16.5)] = g.piece("Spine1_1_fin")
    g.id[t & (c.y <= -16.5)] = g.piece("Spine1_2_fin")


TWEAKS["Pillow Puffer"] = {
    "blank": room("side", 14, (-22.5, 17.5), (-18.5, 18.5)), "paint": pillow, "res": 40,
    "eye": eye(look(5.0, 3.0, 8.5), 3.9, "7A64E8"), "tones": {"scales": 0, "grain": 0.4, "grain1": 0.3},
}


# ------------------------------------------------------------------------------------------------ Bubblegum Guppy
def gum(g):
    c = Clay(g)
    pk, cy = "FF90C0", "80E0FF"
    b = [(-9, 0.5, 2, 2.6), (-5, 0.2, 4, 4.8), (0, 0, 6.4, 7), (4, 0, 7, 7.4), (7.5, -0.3, 5.8, 6), (9.5, -0.8, 3, 3.2)]
    body = c.loft(b, "Body", pk, p=2.1)
    c.dye(body & (c.z < -2.5 + 0.12 * c.y), "FFC4DE")
    c.dye(body & (c.z > 4.6), "F56FAC")
    # gumballs in the gum
    for y, z, r, col in ((-4.4, 3.2, 1.3, "FFFFFF"), (-5, -0.4, 1.5, cy), (-1.2, -2.6, 1.5, cy), (1.4, 5.6, 1.2, cy)):
        c.dye(body & (np.hypot(c.y - y, c.z - z) <= r), col)
    # the bubble it blows
    c.egg((0, 9.6, -1), (2.3, 1.8, 2.1), "Head_lips", "E85A9C")
    q = c.egg((0, 15.2, -0.6), 6.4, "Head_bubble", "FFA8D4", over=False, mat=2)
    g.glass["Head"] = 35
    c.dye(q & (c.z < -3), "FF8CC4")
    # wrapper tail: a wide fan, twisted at the root
    c.egg((0, -9.4, 0.5), (2.3, 1.8, 2.8), "Body", "FFFFFF")
    c.dye(c.pick("^Body") & (np.abs(c.y + 9.4) < 1.8) & (np.floor((c.z + c.y) / 1.5) % 2 == 0), "4CBCE8")
    c.fin([(-9.5, 2.2), (-13, 9.5), (-18, 13.5), (-20.5, 11), (-19.4, 7.5), (-21, 4.2), (-19.6, 0.6), (-21, -3), (-19.4, -6.4), (-20.5, -10), (-18, -12.5), (-13, -8.5), (-9.5, -1.2)],
          "Body_tail", cy, rim="FFFFFF", thick=1.3, base=(-7.5, 0.5), ray="FF9CCB", every=3.4)
    c.fin([(2, 6), (-1, 12.2), (-6, 14), (-9, 12), (-7.5, 8), (-7, 4)], "Body_dorsal", cy, rim="FFFFFF", thick=1, base=(0, 0), ray="55C4EE", every=2.4)
    c.fin([(-1, -5.5), (-4, -10.5), (-8, -11.5), (-7.5, -7), (-6, -4)], "Body_anal", cy, rim="FFFFFF", thick=1, base=(0, 0), ray="55C4EE", every=2.4)
    for k, nm in ((1, "L"), (-1, "R")):
        c.egg((k * 8.0, 0.2, -3.2), (4.2, 2.6, 0.9), f"Fin_pectoral_{nm}", cy, u=(k * 0.6, -0.9, -0.3), n=(k * 0.5, 0.1, 1), over=False)
    g.id[c.pick("^Body$") & (c.y > 1)] = g.piece("Head")
    c.stamp(["ww.", "w.."], {"w": "FFFFFF"}, (18.8, 3.2), piece="Head_shine")
    c.stamp(["ppp", "ppp"], {"p": "FF6FA8"}, (6.6, -2.4))
    c.spine([-4, -8.2, -14])


TWEAKS["Bubblegum Guppy"] = {
    "blank": room("side", 11, (-20.8, 21.5), (-13, 14.5)), "paint": gum,
    "eye": eye(look(4.6, 1.8, 6.6), 3.9, "2FA8DC"), "tones": {"scales": 0, "grain": 0.5, "grain1": 0.4},
}


# ------------------------------------------------------------------------------------------------ Glitch Fish
def glitch(g):
    c = Clay(g)
    grn, mag, cya = "28FF78", "FF28C8", "28C8FF"
    # rows of the picture that slipped sideways
    slip = np.zeros(c.z.shape)
    for lo, hi, d in ((6.5, 9.5, 3), (3.5, 4.5, -2), (-1.5, 1.5, 0), (-4.5, -1.5, 3.4), (-7.5, -5.5, -3)):
        slip[(c.z > lo) & (c.z <= hi)] = d
    keys = [(-11, 0, 2.2, 3), (-7, 0, 4, 5.6), (-1, 0, 6.2, 9.2), (6, 0, 6.6, 9.8), (12, -0.4, 5.2, 7.2), (16, -0.8, 3, 4), (17.5, -0.8, 1.6, 2.4)]

    def at(d):
        return c.loft_mask(keys, 2.4, y=c.y - slip - d)

    def fins(d):
        y = c.y - slip - d
        out = np.zeros(c.y.shape, bool)
        old, c.y = c.y, y
        for p, t in (([(6, 7), (1, 14.5), (-5, 16), (-7, 12), (-8, 5)], 1), ([(-9, 2.5), (-14, 9.5), (-18, 11.5), (-17.5, 6), (-14.5, 0), (-17.5, -6), (-18, -11.5), (-14, -9.5), (-9, -2.5)], 1.1), ([(3, -8), (0, -13), (-5, -13.5), (-6, -5)], 1)):
            out |= c.poly(p) & (c.ax <= t)
        c.y = old
        return out

    body, fin = at(0), fins(0)
    c.put(at(1.4) & (c.ax <= 2.6), "Body", mag)
    c.put(at(-1.7) & (c.ax <= 2.6), "Body", cya)
    c.put(fins(1.4), "Body_fin", mag, over=False)
    c.put(fins(-1.4), "Body_fin", cya, over=False)
    c.put(fin, "Body_fin", "14B85A")
    c.put(body, "Body", grn)
    c.dye(body & (c.z < -4.6), "B4FFC8")
    c.dye(body & (c.z > 6.5), "12C860")
    row = np.floor(c.z + 0.5).astype(int)
    c.dye(body & (row % 4 == 0) & (np.abs(c.z) < 9), "18DC68")
    # torn blocks: dark holes in the picture with coloured bars
    c.stamp(["dddddd", "dmmmcc", "dddddd", "..dccd"], {"d": "10241C", "m": (mag, 1), "c": (cya, 1)}, (-1.5, 5.4))
    c.stamp(["dddd...", "cccdmmm", "..ddddd"], {"d": "10241C", "m": (mag, 1), "c": (cya, 1)}, (3.0, -3.4))
    c.stamp(["ww", "ww"], {"w": "E8FFF0"}, (-4.6, -0.4))
    c.stamp(["mm", "mm"], {"m": mag}, (11.5, -3.6))
    c.stamp(["cc"], {"c": cya}, (13.5, 5.6))
    # broken zigzag mouth
    c.stamp(["kk......", "..kk..kk", "....kk.."], {"k": "0C2018"}, (20.0, -2.6))
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 7.6, 0.5, -5.4), (4.4, 2.6, 0.9), f"Fin_pectoral_{q}", cya, u=(k * 0.7, -0.9, -0.3), n=(k * 0.3, 0, 1), over=False)
    c.socket((6, 9.6, 2.4), 3.9, "0E5A34")
    g.id[c.pick("^Body") & (c.y > 5.6)] = g.piece("Head")
    c.spine([0.5, -5, -10.5])


TWEAKS["Glitch Fish"] = {
    "blank": room("side", 9, (-20.5, 21.5), (-14, 16)), "paint": glitch,
    "eye": eye(look(9.6, 2.4, 6), 3.9, "FF28C8"), "tones": {"scales": 0, "grain": 0.3, "grain1": 0, "rays": 0.4},
}


# ------------------------------------------------------------------------------------------------ Static Minnow
def static(g):
    c = Clay(g)
    noise = c.rnd.rand(*g.shape)
    pal = np.array([[240, 242, 246], [176, 180, 188], [104, 108, 118], [40, 40, 48]], float)

    def snow(m, cut=(0.36, 0.62, 0.84)):
        i = np.digitize(noise, cut)
        g.col[m & (g.id > 0)] = pal[i][m & (g.id > 0)]

    # a slim little body behind the set
    b = c.loft([(-13, 0, 1.6, 1.8), (-9, 0, 2.6, 3), (-3, -0.3, 4.2, 5.2), (4, -0.5, 5, 6.4)], "Body", "9A9EA8", p=2.2)
    c.dye(b & (c.z < -1.6), "ECEEF2")
    c.dye(b & (c.z > 2.6), "6C7080")
    c.dye(b & (np.floor((c.y + 20) / 2.0) % 3 == 0) & (c.z > -1.6), "3C3C48")
    # the old television
    box = (np.abs((c.y - 10.5) / 8.7) ** 7 + np.abs((c.z - 0.4) / 9.2) ** 7 + np.abs(c.x / 7.4) ** 7) <= 1
    c.put(box, "Head", "5C5F70")
    c.dye(box & (c.z > 7.6), "7C8094")
    c.dye(box & (c.z < -6.8), "444656")
    y, z = np.abs(c.y - 10.7), np.abs(c.z - 0.6)
    fr = (y / 7.2) ** 5 + (z / 7) ** 5 <= 1
    sc = (y / 6.2) ** 5 + (z / 6) ** 5 <= 1
    c.dye(box & fr & (c.ax > 5.4), "20202A")
    g.clear(box & fr & ~sc & (c.ax > 6.6))
    face_ = box & sc & (c.ax > 5.4)
    snow(face_)
    c.dye(face_ & (np.floor(c.z + 0.5) % 4 == 1) & (noise < 0.75), "D8DCE4")
    # front: speaker slots for a mouth, knobs
    c.stamp(["wwwwwwwww", "wkkkkkkkw", "wkwkwkwkw", ".wkkkkkw.", "..wwwww.."], {"k": "181820", "w": "9CA0B0"}, (0, -1.4), "front")
    for zz, col in ((5.4, "FF5A50"), (2.4, "F0F2F6")):
        c.egg((0, 19.2, zz), (1.5, 1.2, 1.1), "Head_knob", col)
    # antenna ears, feet
    for k in (1, -1):
        c.tube([(k * 1.2, 9, 9), (k * 6.5, 7.5, 18)], 0.55, "Antenna", "C8CCD8")
        c.egg((k * 6.9, 7.4, 18.8), 1.35, "Antenna", "FFFFFF")
        for yy in (5, 16):
            c.box((k * 4 - 1.2, yy - 1.2, -11), (k * 4 + 1.2, yy + 1.2, -8), "Head", "303040")
    c.egg((0, 9, 9.3), (2.6, 2.4, 1.3), "Head", "303040")
    # fins of snow
    f1 = c.fin([(-12, 1.8), (-16, 7.5), (-21.5, 10.5), (-20.5, 5), (-17.5, 0), (-20.5, -5), (-21.5, -10.5), (-16, -7.5), (-12, -1.8)], "Body_tail", "808492", thick=1.2)
    f2 = c.fin([(0.5, 4), (-3, 10.5), (-7.5, 11.5), (-8, 7), (-9, 2)], "Body_dorsal", "808492", thick=0.6)
    f3 = c.fin([(-1.5, -4), (-4.5, -8.5), (-8.5, -8.5), (-8.5, -2)], "Body_anal", "808492", thick=0.6)
    snow(f1 | f2 | f3, (0.3, 0.55, 0.9))
    for f in (f1, f2, f3):
        c.dye(f & ~nd.binary_erosion(c.poly([(99, 99)] * 3) | f, np.ones((1, 3, 3))), "F4F6FA")
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 5.6, -1.6, -3.4), (4, 2.3, 0.8), f"Fin_pectoral_{q}", "D0D4DC", u=(k * 0.7, -0.9, -0.3), n=(k * 0.3, 0, 1), over=False)
    c.socket((7, 10.7, 0.6), 3.9, "20202A")
    c.spine([-3, -8, -12.5])


TWEAKS["Static Minnow"] = {
    "blank": room("side", 9, (-22, 20), (-11, 20)), "paint": static,
    "eye": eye(look(10.7, 0.6, 7), 3.9, "8890A4"), "tones": {"scales": 0.4, "grain": 0.4, "grain1": 0.2},
}


# ------------------------------------------------------------------------------------------------ Doodle Fish
def doodle(g):
    c = Clay(g)
    ink, red = "202020", "FF4040"
    wob = 0.55 * np.sin(c.y * 0.75) + 0.4 * np.sin(c.z * 0.9 + 1)

    def draw(m, half, piece, fill, line=1.0, over=False):
        """a drawing cut out of thick paper: ink along the edge on both faces, white paper between"""
        el = nd.binary_erosion(m, np.ones((1, 3, 3)))
        near = c.ax <= half
        a = c.put(m & near, piece, fill, over)
        out = c.ax > half - 1.05 * c.h
        c.dye(a & out & ~el, ink)
        return a, el

    body = (np.abs((c.y - 3.6 + wob * 0.6) / 14.6) ** 2.1 + np.abs((c.z + wob * 0.7) / 10.3) ** 2.1) <= 1
    draw(body, 5.2, "Body", "FFFFFF")
    # a softer second layer on top, so it is not a flat plate
    in2 = (np.abs((c.y - 3.6) / 11.6) ** 2.2 + np.abs(c.z / 7.6) ** 2.2) <= 1
    c.put(in2 & (c.ax <= 6.4), "Body", "FFFFFF")

    def crayon(m, col=red, gap=3, a=1):
        c.dye(m & (np.floor(c.z * a + c.y + 0.5 * wob + 200) % gap != 0), col)

    t, el = draw(c.poly([(-8, 2.5), (-14, 10.5), (-19.5, 13), (-20, 8), (-16.5, 1), (-20, -6), (-18.5, -11.5), (-13, -9), (-8, -2.5)], 1), 2.2, "Body_tail", "FFFFFF")
    crayon(t & el)
    t, el = draw(c.poly([(8, 7), (4, 14), (-1, 17), (-4.5, 13), (-6, 6)], 1), 1.4, "Body_dorsal", "FFFFFF")
    crayon(t & el)
    t, el = draw(c.poly([(3, -8), (1, -13), (-3.5, -14.5), (-5.5, -7)], 1), 1.4, "Body_anal", "FFFFFF")
    crayon(t & el)
    # doodled scales, a heart, a smile
    c.stamp(["k..k", ".kk.", "....", "k..k", ".kk."], {"k": ink}, (1.0, 6.4))
    c.stamp(["k..k", ".kk."], {"k": ink}, (-3.4, 4.4))
    c.stamp([".rr.rr.", "rrrrrrr", "rrrrrrr", ".rrrrr.", "..rrr..", "...r..."], {"r": red}, (0.6, -0.4))
    c.stamp(["......k", ".....k.", "kkkkk.."], {"k": ink}, (17.0, -2.2))
    c.stamp(["kkkkkkkkkkk"], {"k": ink}, (0, -4.2), "front")
    c.stamp(["r.r.", ".r.r", "r.r."], {"r": "FF8080"}, (8.4, -4.0))
    # three hairs
    for y, dy, h in ((9.5, 2.2, 5), (7.8, 0.4, 6.4), (6.2, -1.8, 5)):
        c.tube([(0, y, 8.5), (0, y + dy * 0.5, 9.6 + h * 0.5), (0, y + dy, 9 + h)], 0.6, "Head_hair", ink, over=False)
    for k, q in ((1, "L"), (-1, "R")):
        m = c.egg((k * 7.6, -0.6, -6.2), (3.8, 2.6, 1.0), f"Fin_pectoral_{q}", ink, u=(k * 0.7, -0.9, -0.3), n=(k * 0.3, 0, 1), over=False)
        c.dye(m & c.egg_mask((k * 7.6, -0.6, -6.2), (2.7, 1.5, 3), u=(k * 0.7, -0.9, -0.3), n=(k * 0.3, 0, 1)), red)
    c.socket((6.4, 10.4, 2.2), 3.9, ink)
    g.id[c.pick("^Body$") & (c.y > 5)] = g.piece("Head")
    c.spine([-1, -6.5, -11])


TWEAKS["Doodle Fish"] = {
    "blank": room("side", 9, (-21, 21), (-15, 17)), "paint": doodle,
    "eye": eye(look(10.4, 2.2, 6.4), 3.9, pupil="202020"), "tones": {"scales": 0, "grain": 0.3, "grain1": 0, "rays": 0, "light": 0.8},
}


# ------------------------------------------------------------------------------------------------ Daydream Tang
def cloud(c, balls, piece, top="FFFFFF", low="D4CCFF", x=0, sq=0.8, over=True):
    """a puffy cloud: balls = [(y, z, r), ...]"""
    m = np.zeros(c.x.shape, bool)
    for y, z, r in balls:
        q = c.egg_mask((x, y, z), (r * sq, r, r))
        a = c.put(q, piece, top, over)
        c.dye(a & (c.z < z - r * 0.4), low)
        m |= a
    return m


def daydream(g):
    c = Clay(g)
    lav, yel = "B0A0FF", "FFE060"
    body = (np.abs((c.y - 2) / 13.6) ** 2.1 + np.abs((c.z + 1.5) / 11.6) ** 2.1 + np.abs(c.x / 6.0) ** 2.1) <= 1
    nose = c.loft_mask([(8, -2.4, 4.6, 6), (13, -3, 3.6, 4), (17, -3.4, 2.4, 2.4), (18, -3.4, 1.2, 1.4)])
    root = c.loft_mask([(-15.5, -1.2, 1.6, 2), (-12, -1.2, 2.4, 3), (-8, -1.4, 4, 6)])
    a = c.put(body | nose | root, "Body", lav)
    g.gradient(a, 2, ["F2D8FF", "D8C4FF", "B4A4FF", "9C8CF4"])
    # small white clouds drift over its side
    c.stamp(["...www...", ".wwwwwww.", "wwwwwwwww", ".lllllll."], {"w": "FFFFFF", "l": "DCD2FF"}, (2.5, 3.8))
    c.stamp(["..ww..", "wwwwww", ".llll."], {"w": "FFFFFF", "l": "DCD2FF"}, (-3.0, -4.6))
    c.stamp([".y.", "yyy", ".y."], {"y": yel}, (-7.0, 1.4))
    c.stamp(["y"], {"y": yel}, (-1.5, -1.2))
    # cloud fins above and below
    cloud(c, [(6.5, 9.0, 2.6), (2, 11, 3.6), (-3.5, 11.2, 3.8), (-8.3, 8.6, 3.2), (-11.6, 5.4, 2.2)], "Body_dorsal", over=False)
    cloud(c, [(1.5, -13, 2.4), (-3, -13, 3.0), (-7.6, -10.6, 2.6), (-10.8, -7.4, 1.9)], "Body_anal", over=False)
    # the tail is a crescent moon
    moon = (np.hypot(c.y + 20.5, c.z + 1.2) <= 8.4) & (np.hypot(c.y + 25, c.z + 1.2) > 8.2) & (c.ax <= 1.6)
    c.put(moon & (c.y > -22.5), "Body_tail", yel, over=False)
    c.dye(moon & (c.pick("Body_tail")) & (np.hypot(c.y + 25, c.z + 1.2) < 9.6), "FFF3B0")
    c.stamp(["oo", "oo"], {"o": "F0C040"}, (-15.2, 2.4)); c.stamp(["o"], {"o": "F0C040"}, (-15.2, -3.6))
    # what it dreams of
    c.egg((0, 11.4, 9.8), 1.5, "Head_dream", "FFFFFF")
    c.egg((0, 12.4, 12.6), 1.9, "Head_dream", "FFFFFF")
    cloud(c, [(9.5, 19.4, 4.4), (15.5, 20.2, 5.2), (20.2, 18.6, 3.2), (13, 17.4, 3.2), (5.6, 18.4, 2.6)], "Head_dream", sq=0.7)
    c.stamp(["...y...", "...y...", "yyyyyyy", ".yyyyy.", ".yy.yy.", ".y...y."], {"y": "FFC928"}, (17.4, 22.6))
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 7.4, -1.6, -3.6), (4.2, 2.6, 1.1), f"Fin_pectoral_{q}", "FFFFFF", u=(k * 0.6, -1, 0.1), n=(k * 0.7, 0.2, 1), over=False)
    c.stamp(["ppp", "ppp"], {"p": "FFA8D0"}, (12.4, -5.2))
    c.stamp(["....k", "kkkk."], {"k": "5C4A9C"}, (17.0, -4.0))
    c.socket((5.5, 9.0, 0.6), 3.9, "7A68D8")
    lid = c.pick("^Body$") & (c.z > 2.4) & (c.z < 5.6) & (np.abs(c.y - 9) < 4)
    g.id[c.pick("^Body$") & (c.y > 4)] = g.piece("Head")
    g.id[c.pick("^Body_dorsal$") & (c.y > 4)] = g.piece("Head_cloud")
    c.spine([-2, -8, -13.5])


def dreamy(g):
    """looks up at its dream, with sparkles"""
    eyeart(g, ["..PPPP..", ".PssPPP.", "wPssPPPw", "wPPPPPPw", "wIPPPsIw", "wIIPPIIw", ".wIIIIw.", "..wwww.."],
           {"w": "FFFFFF", "P": "3A2872", "s": "FFFFFF", "I": "F6B42C"})


TWEAKS["Daydream Tang"] = {
    "blank": room("side", 8, (-22, 23), (-16, 26)), "paint": daydream, "last": dreamy, "res": 44,
    "eye": eye(look(9.0, 0.6, 5.5), 3.9, "F0B428"), "tones": {"scales": 0.3, "grain": 0.4, "grain1": 0.3},
}


# ------------------------------------------------------------------------------------------------ Lullaby Fry
def lullaby(g):
    c = Clay(g)
    blu, pnk, cream = "A0C0FF", "FFA8CC", "FFF0B0"
    body = c.loft([(-14, 1, 1.6, 2), (-10, 0.4, 3.4, 4), (-4, -0.6, 7.2, 8), (3, -1, 9.4, 10), (9, -1.4, 8.6, 9), (13, -2, 5.6, 6), (15, -2.4, 2.6, 3)], "Body", blu, p=2.1)
    c.dye(body & (c.z < -3.6 + 0.25 * np.abs(c.y - 4) * (c.y < 4)), "F4F8FF")
    c.dye(body & (c.z > 4), "86AAF6")
    # star freckles
    c.stamp([".s.", "sss", ".s."], {"s": cream}, (-3.0, 2.6)); c.stamp(["s"], {"s": cream}, (-7.4, 0.4)); c.stamp(["s"], {"s": cream}, (1.0, -0.6)); c.stamp(["ss", "ss"], {"s": cream}, (-9.4, 2.6))
    # nightcap: a band of wool, a long soft point that falls to the back, a pompom
    tilt = c.z - 0.28 * (c.y - 4)
    cap = c.loft_mask([(-4, -0.6, 7.2, 8), (3, -1, 9.4, 10), (9, -1.4, 8.6, 9), (13, -2, 5.6, 6)], 2.1, grow=1.0)
    c.put(cap & (tilt > 5.6) & (c.y > -5) & (c.y < 11.5), "Head_cap", pnk)
    c.tube([(0, 3, 5.5), (0, 0.5, 10.5), (0, -4, 14), (0, -9, 14), (0, -12, 10.5)], [7.4, 5.8, 4.0, 2.8, 2], "Head_cap", pnk)
    m = c.pick("Head_cap")
    s, far, n = c.path([(6, 2), (3, 6), (0.5, 10.5), (-4, 14), (-9, 14), (-12, 10.5)])
    c.dye(m & (np.floor((s + 1.4) / 1.9) % 3 == 0), "FFF4FA")
    band = c.loft_mask([(-7, -0.4, 6, 6.6), (-4, -0.6, 7.2, 8), (3, -1, 9.4, 10), (9, -1.4, 8.6, 9), (13, -2, 5.6, 6)], 2.1, grow=2.0)
    b = c.put(band & (tilt > 4.6) & (tilt < 7.0) & (c.y > -5.4) & (c.y < 12.4), "Head_cap", "FFFFFF")
    c.dye(b & (np.floor((np.abs(c.x) + c.y + 40) / 1.6) % 2 == 0), "E4ECFF")
    c.egg((0, -13, 8.4), 3.0, "Head_cap", "FFF6C8")
    c.dye(c.egg_mask((0, -13, 8.4), 3.2) & c.pick("Head_cap") & (c.z < 7.2), "F4DC90")
    # closed eyes with lashes, rosy cheeks
    c.stamp(["kk.....kk", ".kk...kk.", "..kkkkk..", ".k..k..k."], {"k": "2E3A78"}, (12.6, 1.6), piece="Eye")
    c.stamp([".pp.", "pppp", ".pp."], {"p": "FF9CC4"}, (9.0, -4.2))
    # a dummy (pacifier)
    c.egg((0, 14.8, -4.2), (3.8, 1.4, 2.9), "Head_dummy", "FF8CBC")
    c.egg((0, 16.2, -4.2), (1.6, 1.2, 1.6), "Head_dummy", "FFFFFF")
    ring = (np.abs(np.hypot(c.x, c.z + 6.4) - 2.5) <= 0.75) & (np.abs(c.y - 17.3) <= 0.7)
    c.put(ring, "Head_dummy", "FFD85C")
    # soft round fins
    c.fin([(-11.5, 2.6), (-15, 7.4), (-19.5, 8.6), (-22, 5), (-20.4, 1.2), (-22, -2.6), (-19.5, -6), (-15, -4.8), (-11.5, -0.6)], "Body_tail", "D4E2FF", rim="FFFFFF", thick=1.3, base=(-9, 1), ray="B4CCFF")
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 10.2, 0, -5), (4.6, 3, 1.1), f"Fin_pectoral_{q}", "D4E2FF", u=(k * 0.8, -0.7, -0.4), n=(k * 0.4, 0.1, 1), over=False)
    c.fin([(1, -9), (-2.5, -13.4), (-6.5, -13), (-7, -5)], "Body_anal", "D4E2FF", rim="FFFFFF", thick=1, base=(0, -4), ray="B4CCFF")
    g.id[c.pick("^Body$") & (c.y > 1)] = g.piece("Head")
    c.spine([-4, -8.5, -13])


TWEAKS["Lullaby Fry"] = {
    "blank": room("side", 13, (-22, 19), (-14, 19)), "paint": lullaby, "eye": False, "tones": {"scales": 0.3, "grain": 0.4, "grain1": 0.3},
}


# ------------------------------------------------------------------------------------------------ Melting Clockfish
def clock(g):
    c = Clay(g)
    sil, dark, pnk = "C0C8D0", "8A94A4", "FF60A0"
    head = c.loft([(3, -0.4, 5, 9), (9, -0.8, 5, 8.6), (14, -1.6, 4.2, 6.6), (18, -2.4, 2.8, 4), (20, -2.8, 1.2, 2)], "Head", sil, p=2.1)
    c.dye(head & (c.z < -4.4), "E8EEF4")
    c.dye(head & (c.z > 3.6), "A2ACBC")
    # the case, sagging toward the tail
    sag = 0.055 * np.clip(-c.y, 0, 20) ** 1.7
    y, z = c.y + 1.5, c.z + sag
    r = np.hypot(y, z)
    case = (r <= 12.4) & (c.ax <= 5.4 - 0.10 * np.clip(r - 8, 0, 9) ** 1.6)
    rim = (r <= 12.4) & (r > 10) & (c.ax <= 6)
    c.put(case, "Body", "FFFFFF")
    c.put(rim, "Body", sil)
    c.dye(rim & (r > 11.4), "98A2B2")
    c.dye(rim & (r <= 11) & (c.ax > 4), "E4EAF0")
    dial = case & (r <= 10) & ~rim
    c.dye(dial & (r > 8.9), "EEF0F6")
    # hour marks and bent hands
    ang = np.degrees(np.arctan2(z, y)) % 30
    big = np.degrees(np.arctan2(z, y)) % 90
    c.dye(dial & (r > 7.2) & (r < 9.2) & (np.minimum(ang, 30 - ang) * r / 57 < 0.62), dark)
    c.dye(dial & (r > 6.6) & (r < 9.4) & (np.minimum(big, 90 - big) * r / 57 < 0.9), "3C4458")
    for pts, w in (([(0, 0), (-2.6, 3), (-3.4, 6.6)], 0.9), ([(0, 0), (-3, -1), (-5.0, -3.0), (-5.6, -5.4)], 0.9)):
        s, far, n = c.path([(a - 1.5, b - 0.055 * max(1.5 - a, 0) ** 1.7) for a, b in pts])
        c.put(dial & (far <= w), "Body", pnk)
    c.dye(dial & (r < 1.7), "C83C78")
    # tail: melted silver with pink
    c.put(c.loft_mask([(-17, -5.5, 1.8, 2.4), (-13, -3.4, 3, 4.4), (-9, -2, 4, 7)]), "Body", sil, over=False)
    c.fin([(-15, -3), (-18.5, 3.5), (-23, 6), (-24, 1.5), (-21.6, -4), (-23.4, -9), (-22.4, -14.5), (-19.6, -13), (-17, -8.4)], "Body_tail", "D4DCE4", rim=pnk, thick=1.4, base=(-13, -4), ray="AEB8C6")
    c.fin([(-6, 8), (-9, 13.4), (-13.6, 13.8), (-14.8, 9.4), (-16.2, 5.4), (-12, 3)], "Body_dorsal", "D4DCE4", rim=pnk, thick=1.0, base=(-6, 2), ray="AEB8C6")
    # winding knob and ring
    c.box((-1.5, -1.6, 11.2), (1.5, 1.4, 14), "Spine1_0_knob", dark)
    c.box((-2.6, -2.8, 13.6), (2.6, 2.6, 16), "Spine1_0_knob", sil)
    c.dye(c.pick("knob") & (c.z > 13.6) & (np.floor((c.y + c.x + 40) / 1.2) % 2 == 0), "98A2B2")
    hoop = (np.abs(np.hypot(c.y + 0.1, c.z - 18.6) - 3) <= 0.8) & (c.ax <= 0.9)
    c.put(hoop, "Spine1_0_knob", pnk, over=False)
    # drips
    def drip(x, y, z, n, r=1.2, piece="Body", col="D4DCE4"):
        c.tube([(x, y, z + 1), (x, y, z - n * 0.5), (x, y, z - n)], [r * 1.9, r * 0.9, r * 0.8], piece, col, over=False)
        c.egg((x, y, z - n), (r * 1.25, r * 1.25, r * 1.5), piece, "F4F8FC" if col != pnk else "FF8CBC", over=False)
    for x, y, n in ((0, 2.4, 4.0), (3, -0.6, 7.0), (-3, -0.6, 7.0), (0, -4.6, 3.6), (2.6, -8, 5.6), (-2.6, -8, 5.6), (0, -12, 7)):
        drip(x, y, -11 - 0.055 * max(-y, 0) ** 1.7 + (1.5 if y < -8 else 0), n)
    drip(0, 9, -8.4, 3.4, piece="Head_drip"); drip(0, 13.4, -7, 2.2, 1, piece="Head_drip")
    drip(0, -19.6, -12, 2.6, 0.9, "Body_tail", pnk)
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 7.2, 5.4, -5.6), (4.2, 2.4, 1), f"Fin_pectoral_{q}", pnk, u=(k * 0.7, -0.7, -0.6), n=(k * 0.5, 0.1, 1), over=False)
    c.stamp(["....k", "kkkk."], {"k": "4A3048"}, (19.2, -4.0))
    c.stamp(["ppp", "ppp"], {"p": "FFA0C4"}, (13.6, -5.2))
    c.socket((5, 13, 0.4), 3.4, "707A8C")
    c.spine([-6, -11, -16])


TWEAKS["Melting Clockfish"] = {
    "blank": room("side", 9, (-24, 20.5), (-22, 22)), "paint": clock,
    "eye": eye(look(13, 0.4, 5), 3.4, "FF60A0"), "tones": {"scales": 0, "grain": 0.4, "grain1": 0.3},
}


# ------------------------------------------------------------------------------------------------ Teacup Crab
def teacup(g):
    c = Clay(g)
    wht, blu, gold = "FFFFFF", "80C0FF", "FFD040"
    # saucer
    sau = c.lathe_mask([(-6.6, 14.6), (-4.2, 14.6)], p=2.5)
    dish = c.lathe_mask([(-5.4, 12.2), (-3.8, 12.2)], p=2.5)
    c.put(sau & ~dish, "Head", wht)
    r = np.hypot(c.x, c.y)
    c.dye(sau & ~c.lathe_mask([(-7, 12.8), (-3, 12.8)], p=2.5), blu)
    # cup
    out = [(-6, 5.6), (-4, 6.8), (0, 9.6), (5, 11.4), (9, 12), (11.6, 12.6)]
    cup = c.lathe_mask(out, step=2.4, p=2.6)
    c.put(cup, "Head_cup", wht)
    g.clear(c.lathe_mask([(7.6, 10.4), (12.5, 10.4)], p=2.6))
    tea = c.lathe_mask([(4.6, 10.4), (8.6, 10.4)], p=2.6)
    c.dye(tea & c.pick("cup"), "B8702C")
    c.dye(tea & c.pick("cup") & (np.hypot(c.x + 3, c.y + 1) < 5) & (np.hypot(c.x + 3, c.y + 1) > 3.6), "DC9850")
    a = np.arctan2(c.x, c.y)
    skin = c.pick("cup") & (r > 5)
    c.dye(skin & (c.z > 10.6), gold)
    c.dye(skin & (c.z > 7.6) & (c.z < 9.2) & (r > 10.6), blu)
    c.dye(skin & (c.z > -1.6) & (c.z < 0.0) & (r > 7), blu)
    c.dye(skin & (c.z < -4), gold)
    # blue flowers round the cup, beside the face
    for t in (62, 118, -62, -118, 180):
        q = (((a - math.radians(t) + math.pi) % (2 * math.pi)) - math.pi) * 11
        d = np.hypot(q, c.z - 4)
        c.dye(skin & (r > 8) & (d < 2.6) & ((np.abs(q) < 1) | (np.abs(c.z - 4) < 1)), "4C94E8")
        c.dye(skin & (r > 8) & (d < 0.9), gold)
    c.stamp(["k.......k", ".k.....k.", "..kkkkk.."], {"k": "3A5078"}, (0, 5.0), "front")
    c.stamp(["rrr", ".r."], {"r": "FF7C98"}, (0, 2.6), "front")
    for k in (1, -1):
        c.stamp(["ppp", "ppp"], {"p": "FFB4C8"}, (k * 7, 4.6), "front")
    # handle on one side, like every cup
    far = np.hypot(c.x + 14.6, c.z - 4.6)
    c.put((np.abs(far - 4.2) <= 1.35) & (np.abs(c.y) <= 1.4) & (c.x < -10.4), "Head_handle", gold, over=False)
    # teabag label over the rim
    c.tube([(9.4, 8, 9), (10.0, 8.6, 12.6), (10.4, 9.2, 6)], 0.55, "Head_label", "F4F4F4", over=False)
    c.box((8.6, 9.0, 1.4), (12.8, 10.4, 6), "Head_label", gold)
    c.stamp(["rr", "rr"], {"r": "FF6C84"}, (10.7, 4.2), "front")
    # eyes on stalks out of the tea
    for k in (1, -1):
        c.tube([(k * 4.2, 6.6, 7), (k * 4.8, 7.4, 15)], [1.6, 1.5], "Head_stalk", blu)
        c.egg((k * 5, 7.8, 17.6), (4.3, 3.4, 4.3), "Head_stalk", blu, p=3.6)
        c.dye((c.z > 19.4) & c.pick("stalk"), "A8D8FF")
    # legs from under the saucer
    for k, base in ((1, 1), (-1, 5)):
        for i, (y0, y1) in enumerate(((3.5, 5.5), (-1.5, -2.5), (-6.5, -10.5))):
            m = f"Leg{base + i}"
            c.tube([(k * 7, y0, -7), (k * 15.5, y1, -5.6)], [1.7, 1.6], f"{m}_0", blu, over=False)
            c.tube([(k * 15.5, y1, -5.6), (k * 20.6, y1 * 1.25, -13)], [1.7, 0.8], f"{m}_1", "5CA4F0", over=False)
            c.egg((k * 20.6, y1 * 1.25, -13.4), (1, 1, 1.4), f"{m}_1", gold)
    # claws
    for k in (1, -1):
        c.tube([(k * 9, 8, -6), (k * 14.8, 12, -4.6), (k * 15.6, 15, -1)], [1.8, 1.6, 1.8], "Claw", blu, over=False)
        c.egg((k * 15.4, 17, 2.4), (4.2, 3.0, 4.8), "Claw", blu, p=3)
        c.dye(c.pick("Claw") & (c.z < 0.4) & (c.y > 15), "C4E4FF")
        cut = (np.abs(c.x - k * 14.8) < 1.1 * (c.z - 1.4) / 3.4) & (c.z > 1.4) & (c.y > 12)
        g.clear(cut & c.pick("Claw"))
        c.dye(c.pick("Claw") & (c.z > 5), gold)


TWEAKS["Teacup Crab"] = {
    "blank": room("front", 21.6, (-16, 20.5), (-15, 22.4)), "paint": teacup,
    "eye": eye([((k * 5 * U, 11 * U, 17.6 * U), 0.1, (0, 1, 0)) for k in (1, -1)], 3.4), "tones": {"scales": 0, "grain": 0, "dither": 0, "crease": 0, "edge": 0.5, "light": 0.8}, "tris": 6600,
}


# ------------------------------------------------------------------------------------------------ Paper Starfish
def paper(g):
    """a puffy star folded from paper; it stands up and shows its face"""
    c = Clay(g)
    ink = "A09080"
    x, y, z = c.x, c.y, c.z
    r = np.hypot(x, z)
    deg = np.degrees(np.arctan2(x, z)) % 360  # 0 = the arm that points up
    a = deg % 72
    which = (((deg + 36) % 360) // 72).astype(int)
    b = np.radians(np.minimum(a, 72 - a))
    R, q = 22.4, 11.4
    v = math.radians(36)
    # t: 0 in the middle, 1 on the outline of the star
    ex, ey = q * math.cos(v) - R, q * math.sin(v)
    t = r * (np.cos(b) * ey - np.sin(b) * ex) / (R * ey)
    thick = 1.0 + np.minimum(6.8 * (1 - t), 4.6)
    star = c.put((t <= 1) & (np.abs(y) <= thick), "Head", "FFFCF4")
    # every arm has two folded faces; how bright each is depends on where it looks (light from the upper left)
    arm = np.radians(np.where(a > 36, np.floor(deg / 72 + 1) * 72, np.floor(deg / 72) * 72))
    turn = np.where(a > 36, -1, 1) * math.atan2(-ex, ey) * 1.0
    way = arm + turn
    lit = np.sin(way) * 0.45 + np.cos(way) * 0.9
    for lo, col in ((-9, "C6B596"), (-0.45, "DCCDB0"), (0.1, "F0E6D0"), (0.55, "FFFDF6")):
        c.dye(star & (lit > lo), col)
    flat = star & (6.8 * (1 - t) >= 4.6)
    c.dye(flat, "FFFFFF")
    along = r * np.sin(b)
    c.dye(star & ~flat & (along < 0.6), "FFFFFF")  # the ridge of the arm
    c.dye(star & ~flat & (r * np.sin(v - b) < 0.6), ink)  # the valley between two arms
    c.dye(star & (t > 0.9) & (np.abs(y) < 1.0), ink)
    # lines of writing on the two lower arms and the upper one: it was a page of a book
    row = np.floor(r + 40.5).astype(int)
    c.dye(star & ~flat & (row % 3 == 0) & (along > 1.2) & (t < 0.84) & (r > 11.5) & (r < 18.5) & np.isin(which, (0, 2, 3)) & (a > 36), ink)
    # face
    c.stamp(["k.....k", ".kkkkk."], {"k": "5C4636"}, (0, -3.2), "front")
    for k in (1, -1):
        c.stamp(["ppp", "ppp"], {"p": "FFAAA4"}, (k * 7.2, -2.2), "front")
        c.socket((k * 5, 5, 2.2), 3.4, "D2C0A0", axis=1, wide=0.7)
    for i in range(5):
        for n, (lo, hi) in enumerate(((9.6, 14), (14, 18.4), (18.4, 99))):
            m = c.pick("^Head$") & (which == i) & (r >= lo) & (r < hi)
            g.id[m] = g.piece(f"Arm{i + 1}_{n}")


TWEAKS["Paper Starfish"] = {
    "blank": room("front", 21.6, (-6.5, 6.5), (-18.6, 22.8)), "paint": paper,
    "eye": eye([((k * 5 * U, 5 * U, 2.2 * U), 0.1, (0, 1, 0)) for k in (1, -1)], 3.4),
    "tones": {"scales": 0, "grain": 0.25, "grain1": 0, "rays": 0, "light": 0.4},
}


# ------------------------------------------------------------------------------------------------ Nebula Jelly
def nebula(g):
    c = Clay(g)
    vio, pnk, cya = "C85AFF", "FFA0E6", "78DCFF"
    n = nd.gaussian_filter(c.rnd.rand(*g.shape), 3.2 / c.h)
    n = (n - n.mean()) / n.std()
    a = np.arctan2(c.y, c.x)
    # the nebula: arms of gas that wind round and up
    bell = [(4, 13.2), (8, 14.0), (13, 13.2), (17.5, 10.6), (21, 6.8), (23.4, 2)]
    core = c.lathe_mask(bell)
    c.put(core, "Head", "34187C")
    f = np.sin(2 * a + 0.42 * c.z + 0.75 * n)
    for cut, col in ((-0.55, "5A2AB8"), (-0.05, "9A44E8"), (0.35, vio), (0.72, pnk), (0.95, "FFD8F6")):
        c.dye(core & (f > cut), col)
    c.dye(core & (n < -1.5), "22104E")
    # frilly rim
    r = np.hypot(c.x, c.y)
    wave = np.cos(8 * a)
    rim = (r <= 14.2 + 0.9 * wave) & (r > 8.5) & (c.z <= 6.6) & (c.z > 2.4 - 1.1 * wave)
    c.put(rim, "Head_rim", pnk)
    c.dye(rim & (c.z < 3.4 - 1.1 * wave), "FFD8F6")
    c.dye(rim & (c.z > 5.2), "E070E0")
    c.put((r <= 12) & (c.z <= 4) & (c.z > 2.8), "Head", "7A34CC", over=False)
    # stars
    stars = [((".s.", "sss", ".s."), 0.0, 20.0), (("s",), -7.0, 16.4), (("s",), 7.6, 17.6), (("s", "s"), 3.6, 16.2), (("s",), -3.4, 18.4)]
    for rows, x, z in stars:
        c.stamp(rows, {"s": ("F4FFFF", 1)}, (x, z), "front")
    for rows, y, z in (((".s.", "sss", ".s."), 3.0, 15.0), (("s",), -4.0, 18.2), (("s",), 7.4, 10.4), ((".s.", "sss", ".s."), -7.0, 10.4), (("s",), -1.2, 9.6)):
        c.stamp(rows, {"s": ("F4FFFF", 1)}, (y, z))
    # tentacles
    for i in range(6):
        t = math.radians(30 + 60 * i)
        nx, ny = math.sin(t), math.cos(t)
        pts, rr = [], []
        for k in range(13):
            u = k / 12
            sw = 1.7 * math.sin(u * 8.5 + i * 2.1) * (0.3 + u)
            out = 10.6 + 2.6 * math.sin(u * 3)
            pts.append((nx * out + ny * sw, ny * out - nx * sw, 3.4 - u * (27 if i % 2 else 23)))
            rr.append(1.55 - 0.8 * u)
        m = c.tube(pts, rr, f"Tentacle{i + 1}_0", vio, over=False)
        m = c.pick(f"^Tentacle{i + 1}_0")
        g.gradient(m, 2, [cya, "9C8CFF", vio, "9A44E8"])
        g.id[m & (c.z < -5)] = g.piece(f"Tentacle{i + 1}_1")
        g.id[m & (c.z < -13)] = g.piece(f"Tentacle{i + 1}_2")
        c.egg(pts[-1], 1.35, f"Tentacle{i + 1}_2", "C8F4FF")
    # frilly arms in the middle
    for i, (x, y) in enumerate(((0, 4.4), (4.4, -1.6), (-4.4, -1.6))):
        s = 1.2 * np.sin(c.z * 0.95 + i * 2)
        wide = np.interp(c.z, [-17, -13, -4, 4], [0.8, 2.2, 3.4, 3.0])
        d = np.hypot(c.x - x - s * 0.7, c.y - y + s * 0.7)
        m = c.put((d <= wide) & (c.z <= 3) & (c.z >= -17), f"Tentacle{i + 7}_0", pnk, over=False)
        g.gradient(m, 2, ["FFE4F8", pnk, "E070E0"])
        g.id[m & (c.z < -6)] = g.piece(f"Tentacle{i + 7}_1")
    for k in (1, -1):
        c.stamp(["ppp", "ppp"], {"p": "FF78C0"}, (k * 9.4, 6.4), "front")
        c.socket((k * 5.8, 13, 10.6), 3.4, "4A1C90", axis=1)
    c.stamp(["k.....k", ".kkkkk."], {"k": "4A1C90"}, (0, 4.2), "front")


TWEAKS["Nebula Jelly"] = {
    "blank": room("front", 15.4, (-15.4, 15.4), (-25, 24)), "paint": nebula,
    "eye": eye([((k * 5.8 * U, 13 * U, 10.6 * U), 0.1, (0, 1, 0)) for k in (1, -1)], 3.4, "28A8E8", bulge=4),
    "tones": {"scales": 0, "grain": 0, "grain1": 0.2, "dither": 0.3, "rays": 0.3}, "tris": 6800,
}


# ------------------------------------------------------------------------------------------------ Cube Puffer
def cube(g):
    c = Clay(g)
    yel, wht, org = "FFD23C", "FFFFFF", "FF7828"
    H = 12.4
    y, z = c.y - 3, c.z
    d = np.sort(np.abs(np.stack([c.x, y, z])), 0)
    body = (d[2] <= H) & (d[2] + d[1] <= 2 * H - 1.4)  # a cube with its edges cut off
    c.put(body, "Body", yel)
    # white belly with a border of steps
    q = np.floor((c.y + 40) / 3).astype(int) + np.floor((c.ax + 1.5) / 3).astype(int)
    c.dye(body & (z < -6.4 + 1.5 * (q % 2)), "FFF8E4")
    c.dye(body & (z < -11.4), "F4E6C4")
    c.dye(body & (z > 11.4), "FFE470")
    # stepped orange saddles that run over the top and down the sides, like stairs
    lvl = np.floor((H - z) / 3)
    for y0, deep in ((-6.6, 4), (0.4, 3)):
        m = body & (np.abs(c.y - y0 + lvl * 1.0) <= 2.6 - 0.55 * lvl) & (lvl < deep) & (z > -4)
        c.dye(m, org)
        c.dye(m & (lvl == 0), "FF9444")
    c.dye(body & (y > H - 1.6) & (np.abs(c.x) <= 6 - 3 * lvl) & (lvl < 2), org)

    def spike(x, y0, z0, s=1.6, piece="Body"):
        """a small cube with a smaller one on top"""
        w = np.sign([x, y0 - 3, z0]) * (np.abs([x, y0 - 3, z0]) > 4)
        p = np.array([x, y0, z0], float)
        c.box(p - s, p + s, piece, org)
        p2 = p + w * s * 0.95
        c.box(p2 - s * 0.6, p2 + s * 0.6, piece, "FFB070")

    for k in (1, -1):
        for a in (-1, 1):
            for b in (-1, 1):
                spike(k * H, 3 + a * H, b * H)
        spike(k * H, -2.6, H, 1.2); spike(k * H, -2.6, -H, 1.2); spike(k * H, 3 - H, 0, 1.2)
    # everything on it is made of cubes: fins like stairs
    def stairs(blocks, piece, half):
        for i, (y1, y2, z1, z2) in enumerate(blocks):
            c.box((-half + 0.3 * i, y1, z1), (half - 0.3 * i, y2, z2), piece, ("FF7828", "FF9444", "FFB468")[i % 3], over=False)
    stairs([(-3, 6, 12, 14.4), (-4.4, 4, 14.4, 16.8), (-5.8, 1, 16.8, 19.2)], "Body_dorsal", 1.8)
    c.box((-2.4, -13, -3), (2.4, -8, 3), "Tail", "FFC030", over=False)
    stairs([(-16, -12, -5, 5), (-19.4, -16, -8.4, 8.4), (-22.8, -19.4, 4, 10.6), (-22.8, -19.4, -10.6, -4)], "Tail_fin", 1.8)
    for k, q in ((1, "L"), (-1, "R")):
        for i, (x1, x2, a, b) in enumerate(((12, 15, 2.6, -1), (15, 18, 2, -3), (18, 20.6, 0.6, -4))):
            c.box((k * x1, b, -6.4 + i * 0.6), (k * x2, a + 0.4, -4.6 + i * 0.6), f"Fin_pectoral_{q}", ("FF7828", "FF9444", "FFB468")[i], over=False)
    # a stubby beak like a real puffer has
    c.box((-4.4, 14, -5.4), (4.4, 17, -0.6), "Head_beak", "FFB468")
    c.box((-3.4, 16, -4.4), (3.4, 18.4, -1.6), "Head_beak", "FFF8E4")
    c.stamp(["k.....k", ".kkkkk."], {"k": "7A3A14"}, (0, -2.2), "front")
    for k in (1, -1):
        c.stamp(["ppp", "ppp"], {"p": "FF9C8C"}, (k * 8.4, -1.4), "front")
    c.stamp(["ppp", "ppp"], {"p": "FF9C8C"}, (12.6, -3.0))
    c.socket((H, 8.2, 3.4), 4.6, "C07A10")
    g.id[c.pick("^Body$") & (c.y > 1)] = g.piece("Head")
    g.id[c.pick("^Body$")] = g.piece("Spine1_0")
    g.id[c.pick("^Body_dorsal$")] = g.piece("Fin_dorsal")
    g.id[c.pick("^Tail$")] = g.piece("Spine1_1")
    g.id[c.pick("^Tail_fin$")] = g.piece("Spine1_2_fin")


TWEAKS["Cube Puffer"] = {
    "blank": room("side", 21, (-23, 18.6), (-15.5, 19.4)), "paint": cube, "res": 42,
    "eye": eye(look(8.2, 3.4, 12.4), 4.6, "A8481C"), "tones": {"scales": 0, "grain": 0.25, "grain1": 0.3, "rays": 0},
}


# ------------------------------------------------------------------------------------------------ Starcrust Turtle
def starcrust(g):
    c = Clay(g)
    ind, gold, lav = "3A2A60", "FFE060", "A0A0FF"
    cy = -2.0
    X, Y = c.x / 13.6, (c.y - cy) / 15.6
    rho = np.hypot(X, Y)
    a = np.degrees(np.arctan2(X, Y)) % 72
    b = np.radians(np.minimum(a, 72 - a))
    dome = lambda up: (X * 13.6 / (13.6 + up)) ** 2 + (Y * 15.6 / (15.6 + up)) ** 2 + (c.z / (10.4 + up)) ** 2 <= 1  # noqa: E731
    shell = dome(0) & (c.z >= 0)
    c.put(shell, "Head_shell", ind)
    n = nd.gaussian_filter(c.rnd.rand(*g.shape), 1.6 / c.h)
    n = (n - n.mean()) / n.std()
    c.dye(shell & (n > 0.7), "4A3880")
    c.dye(shell & (c.z < 2.6), "2C2050")
    # a big gold star baked into the crust: light and dark half on every arm
    v = math.radians(36)
    R, q = 1.0, 0.40
    ex, ey = q * math.cos(v) - R, q * math.sin(v)
    t = rho * (np.cos(b) * ey - np.sin(b) * ex) / (R * ey)
    star = (t <= 1) & (c.z > 0.8)
    m = c.put(star & dome(1.5) & ~(dome(0)), "Head_star", gold, over=False)
    c.dye(m & (a > 36), "F0AC2C")
    c.dye(m & (rho * np.sin(b) < 0.035), "FFF8C0")
    # glowing cracks round it
    c.dye(shell & (t > 1) & (t < 1.13) & c.shell(shell) & (c.z > 1), "7C6CFF")
    # tiny stars between the arms
    sk = c.shell(shell)
    for k in range(5):
        for dw, rr, col in ((-13, 0.86, gold), (10, 0.92, "FFFFFF"), (3, 0.72, "FFFFFF"), (-3, 0.95, lav), (14, 0.76, lav)):
            w = math.radians(36 + 72 * k + dw)
            px, py = math.sin(w) * rr * 13.6, math.cos(w) * rr * 15.6 + cy
            c.dye(sk & (np.maximum(np.abs(c.x - px), np.abs(c.y - py)) < 0.56 * c.h) & (t > 1.13), col, mat=1 if col == "FFFFFF" else 0)
    # rim of plates, belly
    rim = ((c.x / 15.4) ** 2 + ((c.y - cy) / 17.4) ** 2 <= 1) & (np.abs(c.z + 0.2) <= 1.3)
    c.put(rim, "Head_shell_rim", lav, over=False)
    plate = np.floor((np.degrees(np.arctan2(X, Y)) + 360 + 9) / 18).astype(int)
    c.dye(rim & c.pick("rim") & (plate % 2 == 0), "7E78E8")
    c.dye(rim & c.pick("rim") & (rho > 1.05) & (c.z > 0.4), "C8C8FF")
    c.egg((0, cy, -1.4), (12.6, 14.6, 4.2), "Head_belly", "FFF0B8", over=False)
    c.dye(c.pick("belly") & (np.floor((c.y + 40) / 3.4) % 2 == 0), "F0DC98")
    # head
    skin, light = "8C88F4", "C4C2FF"
    h = c.loft([(9, -0.6, 3.6, 3.2), (13, 0.6, 4.2, 4), (17, 2, 5.6, 5.6), (21, 2, 5.2, 5.2), (24, 1.2, 3.4, 3.4), (25.4, 0.8, 1.6, 2)], "Head", skin, p=2.2, over=False)
    c.dye(h & (c.z < -0.2), light)
    c.dye(h & (c.z > 5.6), "726CE0")
    c.stamp([".s.", "sss", ".s."], {"s": gold}, (0, 20.0), "top")
    c.stamp(["....k", "kkkk."], {"k": "2A1C54"}, (24.6, 0.2))
    c.stamp(["kkkkk"], {"k": "2A1C54"}, (0, -0.4), "front")
    c.stamp(["pp", "pp"], {"p": "FF9CD8"}, (18.6, -0.4))
    c.socket((5.4, 20.2, 3.2), 3.4, "4A3CA8")
    # flippers with gold tips
    for k, f, r in ((1, "Flip1", "Flip3"), (-1, "Flip2", "Flip4")):
        c.egg((k * 14.6, 8.6, -1.4), (6.6, 4.0, 1.5), f"{f}_0", skin, u=(k, 0.1, -0.1), n=(0, 0, 1), over=False)
        c.egg((k * 20.2, 4.2, -2.4), (8.0, 3.6, 1.1), f"{f}_1", skin, u=(k * 0.75, -1, -0.12), n=(0, 0, 1), over=False)
        c.egg((k * 11.0, -14.6, -1.8), (6.4, 3.4, 1.2), f"{r}_0", skin, u=(k * 0.8, -1, -0.1), n=(0, 0, 1), over=False)
        fl = c.pick(f"^({f}|{r})_") & (c.x * k > 0)
        c.dye(fl & (np.floor((c.y + c.ax * 0.6 + 60) / 2.0) % 3 == 0) & (np.floor((c.y - c.ax + 60) / 2.0) % 2 == 0) & (c.ax < 21), light)
        c.dye(fl & c.pick(f"{f}") & (c.ax * 0.75 - c.y > 16.5), gold)
        c.dye(fl & c.pick(f"{r}") & (c.ax * 0.8 - c.y > 28), gold)
    c.egg((0, -20, -0.8), (3.4, 1.4, 1.1), "Head_tail", gold, u=(0, 1, 0), n=(0, 0, 1), over=False)


TWEAKS["Starcrust Turtle"] = {
    "blank": room("side", 25, (-23, 25.5), (-6, 13)), "paint": starcrust, "res": 52,
    "eye": eye(look(20.2, 3.2, 5.4), 3.4, "FFC83C"), "tones": {"scales": 0, "grain": 0.25, "grain1": 0.3},
}


# ------------------------------------------------------------------------------------------------ Upside-Down Shark
def topsy(g):
    c = Clay(g)
    blu, wht, pnk = "A0E0FF", "FFFFFF", "FF80C0"
    # made the right way up, turned over at the end
    body = [(-18, 1.8, 1.6, 2), (-14, 1.4, 2.6, 3), (-8, 0.6, 5, 5.6), (0, 0, 7.8, 8.6), (8, 0, 9, 9.6), (15, 0, 8, 8.6), (20, 0.4, 5.8, 6), (23, 0.6, 3.4, 3.6), (24.6, 0.8, 1.4, 1.6)]
    b = c.loft(body, "Body", blu, p=2.1)
    wave = 0.8 * np.sin(c.y * 0.55)
    c.dye(b & (c.z > 5), "7CC8F4")
    c.dye(b & (c.z < -1.6 + wave), wht)
    # pink tiger stripes over the back
    w = np.abs((c.y + 30 + 0.35 * c.z) % 5.4 - 2.7)
    c.dye(b & (c.y < 5) & (c.y > -17) & (c.z > 0.4) & (w < 0.4 + 0.12 * c.z), pnk)
    # fins
    c.fin([(6, 7), (1.5, 15), (-3.5, 20), (-5.4, 19), (-4.0, 13), (-4.4, 6)], "Body_dorsal", blu, rim="5CB0E8", thick=1.6, base=(2, 4), ray="8CD2FA")
    c.fin([(-15, 3), (-19, 11), (-23, 15.4), (-23.8, 12.4), (-21.2, 5), (-20.6, 0.8), (-22.4, -4.6), (-21.4, -6.6), (-17.6, -3), (-15, 0)], "Body_tail", blu, rim=pnk, thick=1.4, base=(-13, 2), ray="8CD2FA")
    for k, q in ((1, "L"), (-1, "R")):
        c.egg((k * 12.4, 2.6, -4.4), (7.8, 3.4, 1.2), f"Fin_pectoral_{q}", blu, u=(k, -0.75, -0.2), n=(k * 0.2, 0, 1), over=False)
        c.dye(c.pick(f"Fin_pectoral_{q}") & (c.ax > 15.6), pnk)
    # gills
    for y in (6.6, 4.4, 2.2):
        c.stamp(["g"] * 5, {"g": "5CA4D8"}, (y, 2.0))
    # a swimming ring that did not help
    far = np.hypot(np.maximum(np.hypot(c.x / 1.0, c.z - 0.6) - 7.0, -9), c.y + 8.4)
    ring = c.put(far <= 2.5, "Body_ring", pnk, over=False)
    c.put((far <= 2.5) & (np.hypot(c.x, c.z - 0.6) > 5.6), "Body_ring", pnk)
    c.dye(c.pick("ring") & (np.floor(np.degrees(np.arctan2(c.x, c.z - 0.6)) / 45 + 8.5) % 2 == 0), wht)
    # an open grin under the snout, teeth on both sides of it
    e = np.clip((c.y - 10.6) / 6, 0, 1) ** 0.7
    hi, lo_ = -1.2, -1.2 - 6.2 * e
    grin = c.shell(b) & (c.y > 10.6) & (c.z <= hi) & (c.z >= lo_) & (c.y < 24.2)
    c.dye(grin, "FF6CA8")
    c.dye(grin & (c.z < hi - 0.95) & (c.z > lo_ + 0.95), "6A1C3E", flat=True)
    saw = np.abs((c.y + c.ax + 60) % 3 - 1.5) * 1.4
    inner = grin & (c.z < hi - 0.95) & (c.z > lo_ + 0.95)
    c.dye(inner & ((c.z > hi - 1.3 - saw) | (c.z < lo_ + 1.3 + saw * 0.7)), wht, flat=True)
    # its tongue falls the wrong way, over the nose
    c.tube([(0, 21.4, -3.6), (0, 24.0, -3.2), (0, 26.0, -0.6), (0, 26.2, 2.4)], [1.1, 1.3, 1.3, 1.5], "Head_tongue", "FF5C9C", flat=(0.55, 1, 1), over=False)
    c.stamp(["ppp", "ppp"], {"p": "FFA8D0"}, (8.6, -3.4))
    g.id[c.pick("^Body$") & (c.y > 4)] = g.piece("Head")
    c.spine([-1, -11.4, -14.8])
    for q in (g.id, g.col, g.tone, g.mat, g.flat):
        q[:] = q[:, :, ::-1].copy()
    g.lo[2] = -(g.lo[2] + g.shape[2] * g.h)
    Clay(g).socket((8, 13.6, -3.0), 3.9, "3E88C4")


TWEAKS["Upside-Down Shark"] = {
    "blank": room("side", 18, (-24, 27.4), (-11, 20.4)), "paint": topsy, "res": 50,
    "eye": eye(look(13.6, -3.0, 7.8), 3.9, bulge=4), "tones": {"scales": 0, "grain": 0.5, "grain1": 0.4},
}
