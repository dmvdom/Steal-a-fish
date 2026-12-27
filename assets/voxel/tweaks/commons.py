"""The Common fish. Most are drawn again from nothing with the small kit below (class F), in pixels: 16 pixels = 1 shape unit,
x = sideways (0 = middle), y = to the nose, z = up. The rest are small repairs of the automatic version."""
import math

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator

K = 16.0


# ------------------------------------------------------------------------------------------------ the kit
class F:
    def __init__(self, g):
        self.g = g
        self.x, self.y, self.z = [q * K for q in g.centres()]
        self.ax = np.abs(self.x)
        # whole pixel numbers, for patterns
        self.i, self.j, self.k = np.round(self.x).astype(int), np.floor(self.y + 0.02).astype(int), np.floor(self.z + 0.02).astype(int)
        self.chk = (self.j + self.k) % 2 == 0
        self.body_mask = np.zeros(g.shape, bool)

    # rows: (y, top, bottom, half width) from nose to tail; joints: where the head ends and the back bends
    def body(self, rows, joints, col, e=2.3, limb="Spine1"):
        r = np.array(sorted(rows), float)
        y = np.clip(self.y, r[0, 0], r[-1, 0])
        top, bot, wid = [PchipInterpolator(r[:, 0], r[:, c])(y) for c in (1, 2, 3)]
        self.mid, self.hh, self.wid = (top + bot) / 2, np.maximum((top - bot) / 2, 0.3), np.maximum(wid, 0.3)
        self.u = (self.z - self.mid) / self.hh  # -1 belly .. 1 back
        m = (np.abs(self.x / self.wid) ** e + np.abs(self.u) ** e <= 1) & (self.y >= r[0, 0]) & (self.y <= r[-1, 0])
        self.joints = joints
        n = np.zeros(self.g.shape, int)
        for q in joints:
            n += self.y < q
        for q in range(len(joints) + 1):
            self.g.fill(m & (n == q), "Head" if q == 0 else f"{limb}_{q - 1}", col)
        self.body_mask = m
        self.seg = n
        return m

    def paint(self, m, col, **kw):
        self.g.fill(m & self.body_mask, col=col, **kw)

    def poly(self, pts):
        """inside of an outline [(y, z), ...]"""
        a = np.zeros(self.g.shape, bool)
        o = np.asarray(pts, float)
        for (y1, z1), (y2, z2) in zip(o, np.roll(o, -1, 0)):
            if z1 != z2:
                a ^= ((z1 > self.z) != (z2 > self.z)) & (self.y < (y2 - y1) * (self.z - z1) / (z2 - z1) + y1)
        return a

    def name(self, y):
        q = sum(y < j for j in self.joints)
        return "Head" if q == 0 else f"Spine1_{q - 1}"

    def fin(self, pts, piece, col, rim=None, rays=None, nray=9, lean=0.0, at=0.0, thick=0.5, base=None, ray=None, wide=1):
        """flat fin. rim = colour of its free edge (`wide` pixels), rays = (y, z) where the rays start, lean = pixels outwards per pixel back"""
        g = self.g
        inside = self.poly(pts)
        front = max(p[0] for p in pts)
        side = at + lean * (front - self.y)
        near = np.abs(self.ax - side) <= max(thick, 0.5 + abs(lean) * 0.5) if lean or at else self.ax <= thick
        if lean or at:
            near &= self.x > 0 if at > 0.5 else True
        m = inside & near & (g.id == 0)
        g.fill(m, piece, col)
        flat = inside & near
        if base is not None:
            b, d = base
            g.fill(m & (np.hypot(self.y - rays[0], self.z - rays[1]) < d), col=b)
        if rays is not None:
            a = np.arctan2(self.z - rays[1], rays[0] - self.y)
            s = np.floor(a * nray).astype(int) % 2 == 0
            if ray:
                g.fill(m & s, col=ray)
            else:
                g.fill(m & s, tone=-0.55)
        if rim is not None:
            k = np.zeros((1, 3, 3), bool)
            k[0, 1, :] = k[0, :, 1] = True
            solid = inside | self.body_mask
            done = np.zeros(g.shape, bool)
            for c in [rim] * wide if isinstance(rim, str) else rim:
                solid2 = nd.binary_erosion(solid, k)
                g.fill(m & solid & ~solid2 & ~done, col=c, tone=0)
                done |= solid & ~solid2
                solid = solid2
        return m

    def paddle(self, root, along, up, size, piece, col, rim=None, thick=0.72, over=False, power=1.7, rays=True):
        """a leaf-shaped side fin on x > 0 (call mirror() afterwards): root (x, y, z), direction, width direction, (length, half width)"""
        a = np.asarray(along, float)
        a /= np.linalg.norm(a)
        b = np.asarray(up, float)
        b -= a * (b @ a)
        b /= np.linalg.norm(b)
        n = np.cross(a, b)
        d = [self.x - root[0], self.y - root[1], self.z - root[2]]
        s, t, q = [d[0] * v[0] + d[1] * v[1] + d[2] * v[2] for v in (a, b, n)]
        L, W = size
        half = W * np.clip(1 - np.abs(np.clip(s / L, 0, 1) * 1.55 - 0.85) ** power, 0.0, 1)
        m = (s >= -0.4) & (s <= L) & (np.abs(t) <= np.maximum(half, 0.6)) & (np.abs(q) <= thick) & (self.x > 0)
        if not over:
            m &= self.g.id == 0
        self.g.fill(m, piece, col)
        if rays:
            self.g.fill(m & (np.floor(t + 100) % 2 == 0) & (s > L * 0.25), tone=-0.5)
        if rim is not None:
            self.g.fill(m & ((s > L - 1.3) | (np.abs(t) > half - 0.9) & (s > L * 0.35)), col=rim, tone=0)
        return m

    def skin(self):
        """outside cells of the body, seen from the sides"""
        m = self.body_mask
        out = np.zeros_like(m)
        c = int(np.argmin(self.ax[:, 0, 0]))
        for sg in (1, -1):
            nxt = np.roll(m, -sg, 0)
            out |= m & ~nxt & ((self.x > 0) if sg > 0 else (self.x < 0))
        out[c] = m[c]
        return out

    def mouth(self, y, z, long=3, col="3A1420", smile=1, open=0):
        """a line from the nose back along both sides"""
        m = self.body_mask & (self.k == z) & (self.j >= y - long) & (self.j <= y + 9)
        if smile:
            m |= self.body_mask & (self.k == z + smile) & (self.j == y - long - 1)
        m &= self.skin() | ~nd.binary_erosion(self.body_mask)
        self.g.fill(m, col=col, flat=True)
        if open:
            q = self.body_mask & (self.k == z - 1) & (self.j >= y - long + 2)
            self.g.fill(q, col=open, flat=True)

    def gill(self, y, z, r, span=0.9, tone=-1.1, col=None):
        """a bow behind the cheek"""
        d = np.hypot(self.y - y, self.z - z)
        a = np.abs(np.arctan2(self.z - z, y - self.y))
        m = self.body_mask & (np.abs(d - r) <= 0.55) & (a < span)
        self.g.fill(m, tone=tone, col=col)

    def blush(self, y, z, col="FF9AA8", w=3, h=2):
        m = self.skin() & (self.j <= y) & (self.j > y - w) & (self.k <= z) & (self.k > z - h)
        self.g.fill(m, col=col, flat=True)

    def art(self, rows, y, z, key, both=True, glow=False, **kw):
        """a pixel drawing on both flanks. rows from top to bottom, letters look up `key`; y = its front column, z = its top row"""
        s = self.skin()
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch in key:
                    m = s & (self.j == y - c) & (self.k == z - r)
                    self.g.fill(m, col=key[ch], mat=1 if glow else None, **kw)


def drawn(fn, front, back, low, high, side, eye, tones=None, res=None, last=None):
    """a fish drawn from nothing in pixels: fn(F), box in pixels, eye = (x, y, z, r, extra settings)"""
    lo, hi = np.array([-side, back, low]) / K, np.array([side, front, high]) / K
    n = int(round(max(hi - lo) * K))
    x, y, z, r = eye[:4]
    at = [((s * x / K, y / K, z / K), r / K, (s, 0, 0)) for s in (1, -1)]

    def after(g):
        # the parts of an eye that slid far down a narrow snout are snout again
        eye = g.pick("^Eye$")
        if "at" not in (eye_more or {}):
            ax = np.abs(np.round(g.centres()[0] / g.h).astype(int))
            deep = eye & (ax < ax[eye].max() - 1)
            head = (g.id > 0) & ~eye
            near = nd.distance_transform_edt(~head, return_distances=False, return_indices=True)
            for a in (g.id, g.col, g.mat, g.tone):
                a[deep] = a[tuple(near)][deep]
            g.flat[deep] = False
        if last:
            last(F(g))

    eye_more = eye[4] if len(eye) > 4 else {}
    return {"last": after, "blank": ("side", tuple(lo), tuple(hi)), "res": res or n, "paint": lambda g: fn(F(g)),
            "eye": {"at": at, "size": 1.0, "min": r, "bulge": 3, **eye_more}, "tones": {"grain": 0.6, "dither": 0.7, **(tones or {})}}


# ------------------------------------------------------------------------------------------------ fish drawn from nothing
def sardine(f):
    g = f.g
    f.body([(21, 1.5, -0.5, 1.4), (19, 3.6, -2.6, 2.7), (14, 5.6, -4.8, 4.0), (6, 6.6, -6.4, 4.7), (-3, 5.8, -5.8, 4.3), (-11, 3.2, -3.0, 2.6), (-16, 1.9, -1.7, 1.5), (-18, 2.4, -2.2, 1.0)], (8, -2, -10), "C3CDD7")
    f.paint(f.u < -0.45, "F2F6FA")
    line = 2.0 + 0.0 * f.y
    f.paint(f.z > line - 1, "8FB4DC")
    f.paint((f.z > line) | ((f.k == 1) & f.chk), "3C64A8")
    f.paint(f.u > 0.72, "2A4780")
    for y in (5, 1, -3, -7, -11):
        f.paint((f.j <= y) & (f.j > y - 2) & (f.k <= 0) & (f.k > -2), "35517F")
    f.gill(13, 0.5, 6, 1.0)
    f.fin([(6, 5), (3, 11.5), (0, 11), (-3, 5)], "Spine1_0_fin", "B0CAE6", "5F7FAE", (6, 0), 7)
    f.fin([(-3, -4), (-6, -8.5), (-10, -6.5), (-12, -2)], "Spine1_1_fin", "B0CAE6", "5F7FAE", (0, 0), 7)
    f.fin([(-15, 1.6), (-20, 7.5), (-25, 10.5), (-23, 5), (-20.5, 0), (-23, -5), (-25, -10.5), (-20, -7.5), (-15, -1.6)], "Spine1_2_fin", "B0CAE6", "3C64A8", (-13, 0), 7, wide=1)
    f.paddle((3.6, 9, -3), (0.55, -1, -0.45), (0, 0.4, 1), (7, 2.2), "Fin_pectoral_L", "AFC0D2", "7F98B8")
    f.paddle((1.6, 0, -5.6), (0.4, -0.8, -0.8), (0, 1, -0.6), (4, 1.6), "Spine1_0_fin", "AFC0D2")
    f.mouth(19, -1, 2, "41506A", 0)
    g.mirror()


def smelt(f):
    g = f.g
    f.body([(22, 1.0, -1.6, 1.4), (20, 3.0, -3.2, 2.6), (15, 5.0, -4.6, 3.8), (7, 5.2, -5.0, 4.0), (-3, 4.5, -4.2, 3.6), (-12, 2.8, -2.4, 2.2), (-17, 1.9, -1.5, 1.3), (-19, 2.2, -1.8, 1.0)], (9, -2, -11), "C8D2DC")
    f.paint(f.u < -0.35, "F4F7FC")
    f.paint(f.z > 0.1, "FFFFFF")
    f.paint(f.z > 1.1, "9DB6D6")
    f.paint((f.z > 2.1) | ((f.k == 1) & f.chk), "5A7090")
    f.paint(f.u > 0.8, "3F5476")
    # a silver mirror stripe with little glints
    f.paint((f.k == 0) | (f.k == -1), "FFFFFF")
    f.paint((f.k == -2) & (f.y < 9), "A9C4E6")
    for y in (5, -1, -7, -12):
        f.art([".w", "w."], y, 0, {"w": "A8ECFF"}, flat=True)
    f.gill(14.5, 0, 5.5, 0.9)
    f.fin([(2, 4), (-1, 10), (-4, 9.5), (-6, 3)], "Spine1_1_fin", "B4CCE8", "5A7090", (3, 0), 7)
    f.fin([(-10, 2.6), (-12.5, 5.2), (-14, 5), (-13.5, 2)], "Spine1_2_fin", "B4CCE8")
    f.fin([(-4, -3.6), (-7, -7.5), (-13, -5), (-14, -1.6)], "Spine1_1_fin", "C2D0E0", "8AA0BE", (-1, 0), 7)
    f.fin([(-16, 1.6), (-21, 6.5), (-26, 9.5), (-23.5, 4), (-21.5, 0.2), (-23.5, -4), (-26, -9.5), (-21, -6.5), (-16, -1.4)], "Spine1_2_fin", "B4CCE8", "5A7090", (-14, 0), 7)
    f.paddle((3.0, 9, -2.4), (0.6, -1, -0.45), (0, 0.4, 1), (6.5, 2.0), "Fin_pectoral_L", "DCE6F2", "B4CCE8")
    f.paddle((1.6, 0, -4.2), (0.4, -0.8, -0.8), (0, 1, -0.6), (4, 1.6), "Spine1_0_fin", "DCE6F2")
    f.mouth(20, -1, 4, "3F5476", 1)
    g.mirror()


def danio(f):
    g = f.g
    f.body([(20, 1.8, -0.4, 1.4), (18, 3.6, -2.4, 2.6), (13, 5.6, -4.8, 4.0), (5, 6.4, -6.4, 4.7), (-4, 5.4, -5.4, 4.2), (-12, 3.2, -3.0, 2.6), (-17, 2.4, -2.2, 1.5), (-18, 2.6, -2.4, 1.1)], (7, -3, -11), "EAF0FA")
    f.paint(f.u < -0.55, "FFFFFF")
    f.paint(f.u > 0.72, "8F9A6E")
    dark, gold = "1E2F66", "FFE9A8"
    far = f.y < 11
    f.paint((f.k >= 0) & (f.k <= 1), gold)
    f.paint(((f.k == 3) | (f.k == 2)) & (f.y < 13), dark)
    f.paint(((f.k == -1) | (f.k == -2)) & far, dark)
    f.paint((f.k == -4) & (f.y < 8), "3E5AA8")
    f.paint(f.k == -3, "DCE8FF")
    f.gill(12.5, 0.5, 6, 1.0)
    f.fin([(0, 5), (-3, 11.5), (-6, 11), (-9, 4)], "Spine1_1_fin", "F4F0D0", "1E2F66", (2, 0), 7)
    a = f.fin([(-1, -5), (-4, -10.5), (-10, -8.5), (-14, -2)], "Spine1_1_fin", "EAF0FA", None, None)
    g.fill(a & ((f.k + (f.j + 40) // 3) % 3 == 0), col=dark)
    t = f.fin([(-16, 2.2), (-20, 7), (-25, 9.5), (-23.5, 4), (-22, 0), (-23.5, -4), (-25, -9.5), (-20, -7), (-16, -2)], "Spine1_2_fin", "EAF0FA", None, None)
    q = np.abs(f.z - 0.0) - np.clip(-17 - f.y, 0, 9) * 0.55
    g.fill(t & (np.floor(q + 30) % 3 == 0), col=dark)
    g.fill(t & (np.floor(q + 30) % 3 == 1), col="FFF4C8")
    f.paddle((3.6, 8, -2.6), (0.6, -1, -0.45), (0, 0.4, 1), (6.5, 2.1), "Fin_pectoral_L", "F2F0DC", "C8CFE0")
    f.paddle((1.6, 0, -5.6), (0.4, -0.8, -0.8), (0, 1, -0.6), (4, 1.6), "Spine1_0_fin", "F2F0DC")
    # two pairs of little whiskers
    g.tube(np.array([(1.4, 18.6, -1.6), (2.2, 19.4, -4.2)]) / K, 0.5 / K, "Whisker", "C9B46A")
    f.mouth(18, -1, 2, "3A2A40", 0)
    g.mirror()


def sunny(f):
    g = f.g
    f.body([(17, 1.6, -0.8, 1.6), (15, 4.4, -3.4, 3.2), (10, 7.0, -6.0, 4.9), (3, 8.4, -7.8, 5.6), (-5, 7.0, -6.6, 4.8), (-12, 3.6, -3.4, 2.8), (-16, 2.4, -2.2, 1.6), (-17, 2.6, -2.4, 1.2)], (5, -4, -11), "FFCC30")
    f.paint(f.u < -0.42, "FFF4C2")
    f.paint((f.u < -0.30) & f.chk & (f.u >= -0.42), "FFF4C2")
    f.paint(f.u > 0.62, "FFAE28")
    f.gill(10, 0.5, 6.5, 0.95)
    # a little sun on the side
    f.art(["....o....", ".o.....o.", "...ooo...", "..ooooo..", "o.ooooo.o", "..ooooo..", "...ooo...", ".o.....o.", "....o...."], 3, 4, {"o": "F87810", "y": "FFE070"})
    # fins like sun beams
    f.fin([(7, 7), (7.5, 11), (4.5, 10), (3.5, 15), (0.5, 11.5), (-2.5, 14.5), (-4, 10.5), (-8, 12), (-7.5, 5)], "Spine1_0_fin", "FFB02E", "FF8A20", (3, 0), 6)
    f.fin([(-2, -6), (-3, -11), (-6, -9), (-9.5, -11), (-10, -7), (-13.5, -7), (-13, -2)], "Spine1_1_fin", "FFB02E", "FF8A20", (-1, 0), 6)
    f.fin([(-15, 2.2), (-18, 5), (-20, 10), (-21.5, 6.5), (-25.5, 6.5), (-23, 3), (-26, 0), (-23, -3), (-25.5, -6.5), (-21.5, -6.5), (-20, -10), (-18, -5), (-15, -2)], "Spine1_2_fin", "FFC83A", "FF8A20", (-14, 0), 5, base=("FFE680", 6))
    f.paddle((4.8, 6, -2.8), (0.65, -1, -0.4), (0, 0.4, 1), (7, 2.7), "Fin_pectoral_L", "FFB02E", "FF8A20")
    f.paddle((1.8, 1, -7.2), (0.4, -0.8, -0.8), (0, 1, -0.6), (4.5, 1.8), "Spine1_0_fin", "FF9A28")
    f.mouth(15, -2, 2, "8A3A10", 1)
    f.blush(9, -2, "FF9A5A")
    g.mirror()


def neon(f):
    g = f.g
    f.body([(18, 1.8, -0.6, 1.6), (16, 4.0, -3.0, 3.0), (11, 6.4, -5.6, 4.4), (4, 7.4, -7.0, 5.0), (-5, 5.8, -5.4, 4.2), (-12, 3.4, -2.8, 2.6), (-17, 2.4, -2.0, 1.6), (-18, 2.6, -2.2, 1.2)], (6, -3, -11), "E2ECF6")
    f.paint(f.u < -0.6, "FFFFFF")
    red = (f.y < 3.5 - np.clip(-f.z, 0, 8) * 0.4) & (f.z < 1)
    f.paint(red, "F0304A")
    f.paint(red & (f.u < -0.62), "C01838")
    f.paint(f.z > 3.6, "22397A")
    f.paint(f.u > 0.7, "182858")
    band = (f.z > 0.6) & (f.z < 3.8) & (f.y > -14) & (f.y < 12)
    f.paint(band, "2E9BFF", mat=1)
    f.paint(band & (f.k == 3) & (f.y < 8), "22397A", mat=0)
    f.gill(11, 0.5, 6, 0.6)
    f.fin([(1, 6), (-1, 13), (-4, 13), (-7, 5)], "Spine1_0_fin", "D2E4F6", "F6FBFF", (3, 0), 7)
    f.fin([(-10, 3), (-12.5, 6), (-14, 5.6), (-14, 2.4)], "Spine1_2_fin", "D2E4F6")
    f.fin([(-3, -5), (-6, -10.5), (-9, -8), (-14, -2)], "Spine1_1_fin", "D2E4F6", "F6FBFF", (0, 0), 7)
    f.fin([(-16, 2), (-20, 7), (-25, 10), (-23, 4), (-21, 0), (-23, -4), (-25, -10), (-20, -7), (-16, -1.8)], "Spine1_2_fin", "D2E4F6", "F6FBFF", (-14, 0), 7, base=("FF8090", 4.5))
    f.paddle((4.0, 7, -3), (0.6, -1, -0.45), (0, 0.4, 1), (6.5, 2.2), "Fin_pectoral_L", "D2E4F6", "F6FBFF")
    f.paddle((1.6, 1, -6.4), (0.4, -0.8, -0.8), (0, 1, -0.6), (4.5, 1.7), "Spine1_0_fin", "D2E4F6")
    f.mouth(16, -2, 2, "33406A", 1)
    g.mirror()


def guppy(f):
    g = f.g
    f.body([(21, 2.2, 0.4, 1.4), (19, 3.8, -2.0, 2.6), (14, 5.2, -4.6, 3.9), (7, 5.6, -5.8, 4.4), (-1, 4.6, -4.2, 3.4), (-7, 3.4, -2.8, 2.4), (-10, 3.4, -3.0, 1.6)], (8, 0, -7), "5ACDBE")
    f.paint(f.u < -0.42, "E8FFF4")
    f.paint((f.u < -0.25) & (f.u >= -0.42) & f.chk, "E8FFF4")
    f.paint(f.u > 0.66, "2C9C98")
    f.gill(14, 0.5, 6, 0.9)
    # one eye spot and pink dots
    f.art([".kkk.", "kpppk", "kpppk", ".kkk."], 5, 2, {"k": "22204A", "p": "FF50A0"})
    f.art(["pp", "pp"], -2, 1, {"p": "FF50A0"})
    f.art(["yyy"], 3, -3, {"y": "FFC83C"})
    f.fin([(4, 5), (1, 11), (-4, 14), (-10, 14), (-8, 10), (-5, 4)], "Spine1_0_fin", "FF50A0", "FFC83C", (5, 0), 7)
    f.fin([(1, -4), (-1, -8), (-5, -9), (-4, -3.4)], "Spine1_1_fin", "FF50A0", "FFC83C", (4, 0), 7)
    t = f.fin([(-8.5, 3.2), (-12, 9), (-17, 14), (-21, 15.5), (-22.5, 8), (-23, 0), (-22.5, -8), (-21, -15.5), (-17, -14), (-12, -9), (-8.5, -2.8)], "Spine1_2_fin", "FF50A0", ["28245E", "28245E", "FFC83C", "FFC83C"], (-6, 0), 6, base=("FFC83C", 5.5))
    d = np.hypot(f.y + 6, f.z)
    a = np.floor(np.arctan2(f.z, -6 - f.y) * 7.0 + 0.5).astype(int)
    g.fill(t & (np.abs(d - 9.5) < 1.1) & (a % 2 == 0), col="28245E", tone=0)
    f.paddle((3.4, 8, -2.2), (0.6, -1, -0.45), (0, 0.4, 1), (6, 2.1), "Fin_pectoral_L", "B4F2E4", "5ACDBE")
    f.mouth(19, 0, 1, "1E5A60", 0)
    g.mirror()


def star_guppy(f):
    g = f.g
    f.body([(21, 2.0, 0.2, 1.5), (19, 4.2, -2.4, 2.9), (14, 6.0, -5.2, 4.3), (7, 6.4, -6.2, 4.8), (-1, 5.0, -4.6, 3.7), (-7, 3.2, -2.8, 2.4), (-10, 3.0, -2.8, 1.5)], (8, 0, -7), "4A34A8")
    f.paint(f.u < -0.42, "B49AF0")
    f.paint((f.u < -0.28) & (f.u >= -0.42) & f.chk, "B49AF0")
    f.paint(f.u > 0.62, "2E1C74")
    f.gill(14, 0.5, 6.5, 0.9)
    key = {"y": "FFF078"}
    f.art(["..y..", ".yyy.", "..y.."], 6, 3, key, flat=True)
    for y, z in ((1, 0), (4, -2), (-3, 2), (-5, -1), (9, 5), (0, 4)):
        f.art(["y"], y, z, key, flat=True)
    f.fin([(5, 5.5), (2, 12), (-3, 15), (-9, 15), (-7, 10), (-4, 4)], "Spine1_0_fin", "F078F0", "FFC0FF", (6, 0), 7)
    f.fin([(1, -4), (-1, -9), (-5, -10), (-4, -3.4)], "Spine1_1_fin", "F078F0", "FFC0FF", (4, 0), 7)
    # the tail is a star
    c, pts = (-16.5, 0), []
    for q in range(10):
        r = 12.5 if q % 2 == 0 else 5.6
        a = math.pi + q * math.pi / 5
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    t = f.fin(pts, "Spine1_2_fin", "FFF078", "FF78FF", c, 5 / math.pi, wide=1)
    in2 = f.poly([(c[0] + (p[0] - c[0]) * 0.48, p[1] * 0.48) for p in pts])
    g.fill(t & in2, col="FFFBD0", tone=0)
    f.paddle((3.8, 8, -2.4), (0.6, -1, -0.45), (0, 0.4, 1), (6.5, 2.3), "Fin_pectoral_L", "D8B8FF", "FFC0FF")
    f.mouth(19, -1, 2, "1A1048", 1)
    f.blush(11, -2, "FF78D8")
    g.mirror()


def plasma(f):
    g = f.g
    f.body([(21, 1.4, -0.8, 1.4), (19, 3.2, -2.6, 2.6), (14, 5.0, -4.6, 3.9), (6, 5.8, -5.6, 4.4), (-3, 5.0, -4.8, 3.9), (-11, 3.0, -2.6, 2.4), (-16, 2.0, -1.8, 1.5), (-18, 2.2, -2.0, 1.1)], (8, -2, -10), "A040FF")
    f.paint(f.u < -0.42, "FFC0FF")
    f.paint((f.u < -0.26) & (f.u >= -0.42) & f.chk, "FFC0FF")
    f.paint(f.u > 0.6, "6A1ED0")
    # a lightning bolt runs down each side, in one glowing colour
    zig = np.array([0, 1, 2, 3, 3, 2, 1, 0, -1, -1])
    q = zig[(f.j + 60) % 10]
    on = f.skin() & (f.y < 9) & (f.y > -15)
    f.paint(on & (np.abs(f.k - q) <= 1), "4A10A8")
    f.paint(on & (f.k == q), "40FFFF", mat=1)
    for y, z in ((3, 1), (-7, 0)):
        f.art(["g..", ".g.", "..g"], y - 3, z - 2, {"g": "40FFFF"}, glow=True)
    f.gill(13.5, 0.2, 5.8, 1.0)
    f.fin([(5, 5), (0, 13), (-4, 14.5), (-2.5, 9), (-3, 4)], "Spine1_0_fin", "7A2AE0", "E090FF", (6, 0), 7)
    f.fin([(-2, -4), (-6, -10), (-9, -10.5), (-8.5, -6), (-11, -2)], "Spine1_1_fin", "7A2AE0", "E090FF", (0, 0), 7)
    f.fin([(-15, 1.8), (-19, 7), (-25, 11.5), (-23, 5), (-20.5, 0), (-23, -5), (-25, -11.5), (-19, -7), (-15, -1.6)], "Spine1_2_fin", "7A2AE0", "E090FF", (-13, 0), 7)
    f.paddle((3.4, 9, -2.6), (0.6, -1, -0.45), (0, 0.4, 1), (7, 2.1), "Fin_pectoral_L", "C878FF", "FFC0FF")
    f.mouth(19, -1, 3, "3A0C80", 1)
    g.mirror()


def rocket(f):
    g = f.g
    f.body([(22, 0.9, -0.9, 0.9), (19, 3.2, -3.2, 3.2), (14, 5.4, -5.4, 5.0), (6, 6.4, -6.4, 5.8), (-4, 6.2, -6.2, 5.6), (-11, 4.6, -4.6, 4.2), (-14, 3.8, -3.8, 3.6)], (7, -2, -9), "E4E6F0", e=2.1)
    f.paint(f.y > 15.5, "FF4020")
    f.paint((f.j == 15), "FFD040")
    f.paint((f.u < -0.5) & (f.y <= 15), "B4BACC")
    f.paint(np.abs(f.j - 7) < 1, "8A90A8")  # plates and rivets
    f.paint((f.j == -3), "8A90A8")
    f.paint((f.j == 9) & (f.k % 3 == 0) | (f.j == -1) & (f.k % 3 == 0), "8A90A8")
    f.paint((f.y < -8) & (f.y > -11.5), "FF4020")
    f.paint(f.y < -11.5, "3A4054")
    f.art([".kkk.", "kbbbk", "kbwbk", "kbbbk", ".kkk."], 5, 3, {"k": "FFD040", "b": "48B8F0", "w": "D8F8FF"})
    f.art([".kk.", "kwbk", "kbbk", ".kk."], -4, 2, {"k": "FFD040", "b": "48B8F0", "w": "D8F8FF"})
    f.fin([(4, 6), (-1, 12), (-5, 14), (-7, 13), (-5, 6)], "Spine1_0_fin", "FF4020", "FF8A50", (6, 0), 6)
    f.fin([(-6, 5), (-11, 11), (-16, 13.5), (-17, 12), (-14, 3.6)], "Spine1_2_fin", "FF4020", "FF8A50", (-2, 0), 6)
    f.fin([(-6, -5), (-11, -11), (-16, -13.5), (-17, -12), (-14, -3.6)], "Spine1_2_fin", "FF4020", "FF8A50", (-2, 0), 6)
    # side fins of the rocket
    f.paddle((5.0, 6, -2.6), (0.9, -1, -0.3), (0, 0.5, 1), (8, 2.4), "Fin_pectoral_L", "FF4020", "FF8A50", thick=0.8)
    f.paddle((3.4, -8, 0), (0.8, -1, 0), (0.6, 0.7, 0), (9, 2.6), "Spine1_2_fin", "FF4020", "FF8A50", thick=0.7)
    # flame
    r = np.hypot(f.x, f.z)
    for a, c in ((3.4, "FF7A1C"), (2.0, "FFE070")):
        L = 11 if a > 3 else 8
        s = -14 - f.y
        m = (s > 0) & (s < L) & (r <= a * (1 - np.clip(s / L, 0, 1) ** 1.6) + 0.35 + 0.5 * ((f.j % 2) == 0) * (a > 3)) & (g.id == 0 if a > 3 else True)
        g.fill(m, "Spine1_2_flame", c, mat=1)
    f.mouth(13, -3, 2, "4A2030", 0)
    g.mirror()


def goldfish(f):
    g = f.g
    f.body([(16, 2.2, -1.6, 2.0), (14, 5.4, -4.4, 4.4), (9, 8.4, -7.4, 6.4), (2, 9.6, -9.0, 7.2), (-5, 7.2, -6.8, 5.6), (-10, 4.0, -3.4, 3.4), (-13, 3.0, -2.4, 2.0)], (5, -3, -9), "FF9A26")
    f.paint(f.u < -0.42, "FFE7A0")
    f.paint((f.u < -0.27) & (f.u >= -0.42) & f.chk, "FFE7A0")
    f.paint(f.u > 0.52, "FF7420")
    f.paint((f.u > 0.38) & (f.u <= 0.52) & f.chk, "FF7420")
    f.gill(9, 0.5, 7, 0.95)
    f.fin([(7, 8), (4, 14.5), (-1, 17), (-5, 16), (-7, 12), (-7, 6)], "Spine1_0_fin", "FF7420", ["FFE7A0", "FFB850"], (5, 0), 7)
    # a double veil tail
    for z in (1, -1):
        f.fin([(-11, 0), (-11, 3 * z), (-15, 8 * z), (-20, 12 * z), (-24, 12 * z), (-25.5, 8 * z), (-23, 4.5 * z), (-20, 1.5 * z), (-17, 0)], "Spine1_2_fin", "FF7420", ["FFE7A0", "FFB850"], (-9, 0), 5, lean=0.25, at=0.6)
    f.fin([(-4, -5), (-6, -11), (-10, -11), (-10, -3)], "Spine1_1_fin", "FF7420", "FFE7A0", (-3, 0), 7, lean=0.2, at=1.2)
    f.paddle((6.6, 5, -4), (0.75, -1, -0.45), (0, 0.4, 1), (8, 3), "Fin_pectoral_L", "FF8A30", "FFE7A0")
    f.paddle((3, 0, -8.6), (0.45, -0.7, -0.9), (0, 1, -0.6), (6, 2.2), "Spine1_0_fin", "FF7420", "FFE7A0")
    f.mouth(14, -2, 1, "8A2E10", 0)
    f.blush(8, -3, "FF8060")
    g.mirror()


def bubble_goby(f):
    g = f.g
    f.body([(19, 1.6, -3.0, 2.4), (17, 5.0, -5.0, 4.6), (12, 7.2, -6.2, 6.0), (5, 5.4, -5.8, 5.4), (-4, 3.6, -4.4, 4.0), (-13, 2.2, -2.6, 2.6), (-18, 2.2, -2.4, 1.6), (-19, 2.4, -2.6, 1.2)], (6, -3, -11), "F2D27A")
    f.paint(f.u < -0.4, "FFFFFF")
    f.paint((f.u < -0.22) & (f.u >= -0.4) & f.chk, "FFFFFF")
    f.paint(f.u > 0.7, "D8AE58")
    # brown saddles, and rows of little bubbles between them
    for y in (4, -4, -12):
        f.paint((np.abs(f.y - y) < 2.2 - (1 - f.u) * 0.9) & (f.u > -0.1), "8A5E34")
    for y, z in ((8, 1), (1, 0), (-7, 0)):
        f.art([".ww.", "wbbw", "wbbw", ".ww."], y, z, {"w": "FFFFFF", "b": "8ADCF4"})
    f.gill(13, 0, 6.2, 0.9)
    f.fin([(6, 4), (5, 11), (2, 11.5), (-1, 8), (-2, 3)], "Spine1_0_fin", "FFF6DC", ["FFFFFF", "8A5E34"], (4, 0), 7)
    f.fin([(-4, 3), (-5, 8), (-12, 7), (-15, 5.5), (-14, 2)], "Spine1_1_fin", "FFF6DC", ["FFFFFF", "8A5E34"], (0, -6), 9)
    f.fin([(-4, -4), (-6, -7), (-13, -6), (-14, -2)], "Spine1_1_fin", "FFF6DC", "FFFFFF", (0, 3), 9)
    f.fin([(-17, 2.4), (-20, 6), (-24, 6.4), (-26, 3), (-26.4, 0), (-26, -3), (-24, -6.4), (-20, -6), (-17, -2.4)], "Spine1_2_fin", "FFF6DC", ["FFFFFF", "8A5E34"], (-14, 0), 7, base=("F2D27A", 5))
    f.paddle((5, 6, -2.4), (0.8, -1, -0.5), (0, 0.3, 1), (8, 3.6), "Fin_pectoral_L", "F8DE98", "FFFFFF")
    f.paddle((2, 6, -5.6), (0.4, -0.5, -0.8), (0, 1, -0.6), (4.5, 2), "Spine1_0_fin", "FFF6DC")
    f.mouth(18, -2, 3, "6B4A2A", 1)
    f.blush(12, -2, "FFA890")
    g.mirror()


def bubble_goby_last(f):
    # the bubble it blows, on its lips
    g = f.g
    d = np.sqrt(f.x ** 2 + (f.y - 22.5) ** 2 + (f.z + 0.5) ** 2)
    m = (d <= 4.2) & (g.id == 0)
    g.fill(m, "Head_bubble", "BFF0FF", mat=2)
    for q in ((1, 25, 1.5), (2, 24, 2.5), (-1, 25, 1.5), (-2, 24, 2.5)):
        s = m & (f.i == q[0]) & (np.abs(f.y - q[1]) < 0.7) & (np.abs(f.z - q[2]) < 0.6)
        g.fill(s, "Head_bubble_shine", "FFFFFF", mat=0, flat=True)


def stones(f, seeds, sq=0.8, seed=5, low=2.6):
    """rounded stones over the body: number of the stone, and how near its edge each cell is"""
    # their middles lie on the skin, so the joints cut straight in
    rnd = np.random.RandomState(seed)
    shell = np.argwhere(f.body_mask & ~nd.binary_erosion(f.body_mask) & (f.x >= 0))
    pts = []
    for q in rnd.permutation(len(shell)):
        c = tuple(shell[q])
        p = np.array([f.ax[c], f.y[c], f.z[c]])
        if all(np.linalg.norm((p - o) * (sq, 1, 1)) > low for o in pts):
            pts.append(p)
        if len(pts) >= seeds:
            break
    d = np.stack([np.sqrt(((f.ax - p[0]) * sq) ** 2 + (f.y - p[1]) ** 2 + (f.z - p[2]) ** 2) for p in pts])
    o = np.argsort(d, 0)
    a, b = np.take_along_axis(d, o[:1], 0)[0], np.take_along_axis(d, o[1:2], 0)[0]
    return o[0], b - a


def blenny(f):
    g = f.g
    f.body([(17, 2.4, -3.4, 2.8), (15.5, 6.0, -5.0, 4.8), (11, 7.6, -6.4, 6.0), (4, 6.6, -6.2, 5.4), (-5, 5.0, -4.8, 4.2), (-14, 3.0, -2.8, 2.6), (-19, 2.2, -2.2, 1.6)], (6, -3, -11), "8C7B6A")
    n, e = stones(f, 400, low=4.2)
    pal = ["A08C76", "C4B090", "8C7B6A", "E4D6B4", "A8AAB2", "B8926E"]
    for q, c in enumerate(pal):
        f.paint(n % len(pal) == q, c)
    f.paint(e < 0.7, "6A584A")
    f.paint((e > 2.4) & (f.u > -0.5), None, tone=0.7)
    f.paint((f.u < -0.62) & (e >= 0.95), "D9CBB0")
    f.paint((f.y > 13) & (f.z < -1.5), "D9CBB0")
    f.gill(11, 0, 6.6, 0.9)
    f.fin([(7, 6), (5, 11.5), (0, 12), (-2, 9.5), (-5, 11), (-13, 9), (-17, 5), (-17, 2)], "Spine1_0_fin", "A8967E", ["E4D8BC", "6E6056"], (0, -8), 11)
    # the long back fin bends with the body
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-1, -5), (-3, -9), (-12, -7.5), (-16, -4), (-16, -2)], "Spine1_1_fin", "8C7B6A", ["E4D8BC", "6E6056"], (0, 6), 11)
    f.fin([(-18, 2.2), (-20, 5.6), (-24, 6), (-26, 3), (-26, -3), (-24, -6), (-20, -5.6), (-18, -2.2)], "Spine1_2_fin", "A8967E", ["E4D8BC", "6E6056"], (-15, 0), 7)
    f.paddle((5, 6, -3), (0.85, -1, -0.5), (0, 0.3, 1), (8, 4), "Fin_pectoral_L", "C4B396", "EFE4CA")
    f.paddle((2.4, 9, -5.8), (0.4, -0.3, -1), (0, 1, -0.2), (4.5, 1.2), "Head_foot", "C4B396")
    # the funny little trees above its eyes
    for a, b in (((3, 12, 7), (3.6, 12.4, 11.5)), ((3.5, 12.2, 9.4), (4.8, 10.8, 12.4)), ((3.5, 12.2, 9.4), (3.2, 14.2, 12))):
        g.tube(np.array([a, b]) / K, 0.62 / K, "Head_brow", "E08A4A")
    f.paint((f.y > 12) & (f.z > -6) & (f.z < -1), "E8DBBE")
    f.mouth(16, -4, 3, "3A2C26", 1)
    g.mirror()


def cut_fin(f, piece):
    """cut a long fin where the body bends"""
    m = f.g.pick("^" + piece + "$")
    for q in range(1, len(f.joints) + 1):
        f.g.fill(m & (f.seg == q), f"Spine1_{q - 1}_fin")


def sand_dollar(f):
    g = f.g
    f.body([(17, 0.8, -2.8, 1.3), (15.5, 4.5, -6.0, 2.4), (12, 9.6, -10.2, 4.0), (6, 13.2, -13.2, 5.2), (0, 14.2, -14.2, 5.6), (-6, 12.8, -12.8, 5.0), (-11, 8.6, -8.6, 3.6), (-14, 4.0, -4.0, 2.2), (-17, 3.0, -3.0, 1.4)], (6, -3, -10), "F0DCB2", e=2.0)
    f.paint(f.u < -0.78, "FFF8E4")
    d = np.hypot(f.y + 0.5, f.z)
    # five petals like on the shell, each an outline of little holes round a cream leaf
    s = f.skin()
    for q in range(5):
        a = math.pi / 2 + q * 2 * math.pi / 5
        t = (f.y + 0.5) * math.cos(a) + f.z * math.sin(a)
        w = np.abs(-(f.y + 0.5) * math.sin(a) + f.z * math.cos(a))
        half = 3.2 * np.sqrt(np.clip(1 - ((t - 6.0) / 4.4) ** 2, 0, 1))
        leaf = (np.abs(t - 6.0) < 4.4) & (w <= half)
        f.paint(s & leaf, "FFFFF2")
        f.paint(s & leaf & (w > half - 1.0), "A87C48")
    f.paint(s & (d < 1.6), "A87C48")
    f.gill(12.4, 1.5, 6.4, 0.7)
    # soft beaded fins all round
    f.fin([(11, 9), (7, 16), (0, 18.4), (-7, 17.4), (-13, 13), (-13.5, 5)], "Spine1_0_fin", "DDBE88", ["B8946A", "F6E6C2"], (0, 0), 9)
    f.fin([(9, -10), (6, -16), (0, -18.4), (-7, -17.4), (-13, -13), (-13.5, -5)], "Spine1_0_fin", "DDBE88", ["B8946A", "F6E6C2"], (0, 0), 9)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-15, 3), (-19, 7), (-23, 7.6), (-24.5, 4), (-24.5, -4), (-23, -7.6), (-19, -7), (-15, -3)], "Spine1_2_fin", "DDBE88", ["B8946A", "F6E6C2"], (-12, 0), 7)
    f.paddle((4.0, 8, -7), (0.8, -0.8, -0.5), (0, 0.2, 1), (6.5, 2.4), "Fin_pectoral_L", "F6E6C2", "B8946A")
    f.mouth(16, -2, 2, "7A5630", 1)
    f.blush(11, -3, "FFB08A")
    g.mirror()


def cherry(f):
    g = f.g
    f.body([(18, 1.6, -1.6, 1.8), (16, 4.2, -3.8, 3.4), (11, 7.0, -6.2, 5.0), (3, 8.2, -7.6, 5.6), (-5, 6.6, -6.0, 4.6), (-12, 3.8, -3.2, 2.8), (-16, 2.8, -2.4, 1.8), (-17, 3.0, -2.6, 1.3)], (6, -3, -11), "E83A3A")
    f.paint(f.u < -0.45, "FFB0A8")
    f.paint((f.u < -0.3) & (f.u >= -0.45) & f.chk, "FFB0A8")
    f.paint(f.u > 0.6, "B81E28")
    side = f.y < 8
    f.paint((f.k == 2) & side, "FF8C80")
    f.paint(((f.k == 1) | (f.k == 0)) & side, "7A1020")
    f.paint((f.k == -1) & ((f.j + 40) % 4 < 2) & side, "7A1020")
    f.paint((f.k == 2) & ((f.j + 40) % 4 < 2) & side, "7A1020")
    f.gill(11, 0.5, 6.4, 1.0)
    f.fin([(4, 7), (0, 14.5), (-4, 15), (-7, 11), (-7, 5)], "Spine1_0_fin", "F04848", ["FF9A8C", "9A1626"], (4, 0), 7)
    f.fin([(-4, -5), (-6, -10.5), (-10, -10), (-12, -2.6)], "Spine1_1_fin", "F04848", ["FF9A8C", "9A1626"], (0, 0), 7)
    f.fin([(-15, 2.6), (-19, 8), (-24.5, 10.5), (-24, 5), (-21.5, 0), (-24, -5), (-24.5, -10.5), (-19, -8), (-15, -2.4)], "Spine1_2_fin", "F04848", ["FF9A8C", "D02834"], (-13, 0), 7)
    f.paddle((4.6, 6, -3), (0.7, -1, -0.45), (0, 0.4, 1), (7, 2.6), "Fin_pectoral_L", "FF7A70", "FFB0A8")
    f.paddle((2, 0, -7), (0.4, -0.8, -0.8), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "F04848", "FFB0A8")
    f.mouth(16, -2, 2, "5A0C18", 1)
    g.mirror()


def mudskipper(f):
    g = f.g
    f.body([(19, 1.0, -4.6, 3.4), (17, 4.4, -6.6, 6.0), (12, 6.0, -7.4, 7.2), (6, 5.0, -6.8, 6.2), (-2, 3.6, -5.0, 4.4), (-11, 2.4, -3.2, 2.8), (-18, 2.0, -2.4, 1.8)], (6, -3, -11), "8A7850")
    f.paint(f.u < -0.35, "D8C898")
    f.paint((f.u < -0.18) & (f.u >= -0.35) & f.chk, "D8C898")
    f.paint(f.u > 0.6, "6A5A3A")
    for y in (3, -3, -9, -15):  # dark bars leaning forward, and blue freckles on the cheeks
        f.paint((np.abs(f.y - y - f.z * 0.5) < 1.1) & (f.u > -0.3), "4E4028")
    for y, z in ((10, 1), (8, -1), (11, -2), (6, 1), (0, 0), (-6, 0), (5, -3)):
        f.art(["b"], y, z, {"b": "7AE0F0"}, flat=True)
    # eyes stand on top of the head
    g.ball(np.array([3.2, 12.5, 7.6]) / K, 4.4 / K, "Head_eyes", "8A7850")
    g.fill(g.pick("Head_eyes") & (f.z > 9.4), col="E0A048")
    f.fin([(5, 4), (6, 10), (3, 15), (-1, 13.5), (-3, 8), (-3, 2)], "Spine1_0_fin", "B09A60", ["58D0F0", "3E3220"], (3, 0), 7)
    f.fin([(-5, 3), (-6, 9), (-13, 7.5), (-16, 4), (-16, 1)], "Spine1_1_fin", "B09A60", ["58D0F0", "3E3220"], (0, -8), 11)
    f.fin([(-17, 2), (-20, 6), (-24, 6), (-26, 2.5), (-26, -2.5), (-24, -5), (-20, -5), (-17, -2.2)], "Spine1_2_fin", "B09A60", ["D8C898", "4E4028"], (-14, 0), 7)
    f.fin([(-5, -4), (-7, -7), (-14, -5), (-15, -2.4)], "Spine1_1_fin", "D8C898", None, (0, 4), 9)
    # strong arms to skip with: an elbow and a wide hand
    g.tube(np.array([(5.4, 6, -4), (9, 4, -5.5)]) / K, np.array([2.0, 1.5]) / K, "Fin_pectoral_L", "8A7850")
    f.paddle((8.6, 4.6, -5), (0.75, 0.1, -0.75), (0, 1, 0), (6, 3.6), "Fin_pectoral_L", "B09A60", "D8C898", thick=0.8)
    f.mouth(18, -3, 6, "3A2A1C", 1)
    f.blush(11, -3, "E09878")
    g.mirror()


def shrimp(f):
    g = f.g
    rows = [(16, 3.0, -0.6, 1.2), (13, 5.4, -2.8, 3.0), (7, 7.4, -4.0, 4.4), (0, 7.4, -3.6, 4.6), (-6, 5.4, -4.4, 4.0), (-12, 1.2, -6.8, 3.2), (-16, -3.4, -9.4, 2.4), (-18.5, -6.8, -11, 1.8)]
    f.body(rows, (1, -6, -12), "DDF6FF")
    m = f.body_mask
    inner = (np.abs(f.x / f.wid) < 0.62) & (np.abs(f.u) < 0.62)
    # clear shell with solid light edges between the plates, orange lunch inside
    g.fill(m, mat=2)
    bow = f.y + f.u * 1.2
    ring = np.zeros_like(m)
    for y in (0, -5, -9.5, -13.5, -17):
        ring |= np.abs(bow - y) < 0.75
    g.fill(m & ring, col="A6E4FA", mat=0)
    g.fill(m & (f.u > 0.80), col="C4F0FF", mat=0)
    g.fill(m & inner & (f.y < 14) & (f.y > -15.5) & (f.u > -0.2), col="FF9A54", mat=0)
    g.fill(m & (f.y > 9) & (f.u < 0.75), col="CFF2FF", mat=0)
    g.fill(m & (np.abs(f.y - 9.5) < 0.6), col="8AD0FF", mat=0)
    for n in ("Head", "Spine1_0", "Spine1_1", "Spine1_2"):
        g.glass[n] = 35
    c = "6EC2F6"
    # saw on the nose, long feelers, legs, fan
    f.fin([(12, 5), (16, 6.4), (21, 8), (17, 4), (14, 3)], "Head_saw", "A6E4FA", c)
    g.tube(np.array([(1.6, 15, 3), (3, 20, 8), (4.4, 18, 14), (5.6, 11, 17), (6.4, 3, 17)]) / K, 0.62 / K, "Antenna", c)
    g.tube(np.array([(1.2, 15, 1.4), (2.6, 19.4, 1), (4, 22.6, 4)]) / K, 0.6 / K, "Antenna", "A6E4FA")
    for q, y in enumerate((11, 8, 5, 2)):
        g.tube(np.array([(2.0, y, -3), (4.8, y + 1.5, -6), (4.4, y + (3 if q == 0 else 0), -10)]) / K, 0.62 / K, "Leg1_0", c)
        if q == 0:
            g.ball(np.array([4.4, y + 4, -10.4]) / K, 1.3 / K, "Leg1_0", "A6E4FA")
    for y in (-3, -7, -11):
        z = float(np.interp(-y, [0, 6, 12], [-3.4, -4.2, -6.6]))
        g.tube(np.array([(1.8, y, z), (2.4, y - 1.4, z - 3.4)]) / K, 0.8 / K, f.name(y) + "_leg", c)
    f.paddle((0.8, -17.6, -9.4), (0.55, -0.8, -0.5), (1, 0.6, 0.1), (7, 2.4), "Spine1_2_fan", "A6E4FA", c, thick=0.8)
    f.fin([(-17, -7), (-23, -11), (-25, -14.5), (-22, -14.5), (-17.5, -11)], "Spine1_2_fan", "A6E4FA", c)
    g.fill(m & (f.k == 1) & (f.j >= 11) & (f.j <= 14) & f.skin(), col="4A88C0", mat=0, flat=True)
    f.blush(9, 1, "FFA0A8")
    g.mirror()


def kelp(f):
    g = f.g
    f.body([(18, 1.6, -1.8, 1.7), (16, 4.0, -3.8, 3.2), (11, 7.4, -6.6, 5.0), (3, 9.2, -8.2, 5.6), (-5, 7.4, -6.6, 4.6), (-12, 3.8, -3.4, 2.8), (-16, 2.6, -2.4, 1.8), (-17, 2.8, -2.6, 1.3)], (6, -3, -11), "B8863C")
    f.paint(f.u < -0.42, "EACB8A")
    f.paint((f.u < -0.27) & (f.u >= -0.42) & f.chk, "EACB8A")
    f.paint(f.u > 0.62, "7E5A24")
    # wavy kelp blades grow down its sides
    for q, y in enumerate((5, 0, -5, -10)):
        c = y + np.array([0, 0, 1, 1, 0, 0, -1, -1])[(f.k + q * 2) % 8]
        f.paint((f.j <= c) & (f.j > c - 2) & (f.u > -0.45 - 0.12 * (q % 2)), "4E8A2A")
        f.paint((f.j == c - 1) & (f.u > -0.45 - 0.12 * (q % 2)), "356A20")
    f.gill(11, 0.5, 6.6, 1.0)
    f.fin([(8, 7), (6.5, 13), (4, 12), (2.5, 16.5), (0, 13.5), (-2, 17), (-4, 13), (-6.5, 15), (-8, 10), (-11, 9), (-11, 3)], "Spine1_0_fin", "5E9A32", ["8CC850", "5E9A32"], (2, 0), 8, base=("B8863C", 10))
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-3, -6), (-5, -12), (-7, -10), (-10, -11), (-13, -5), (-13, -2.6)], "Spine1_1_fin", "5E9A32", ["8CC850", "5E9A32"], (0, 0), 7)
    f.fin([(-15, 2.4), (-19, 8), (-24.5, 11), (-24, 5), (-21.5, 0), (-24, -5), (-24.5, -11), (-19, -8), (-15, -2.2)], "Spine1_2_fin", "5E9A32", ["8CC850", "5E9A32"], (-13, 0), 7, base=("B8863C", 5))
    f.paddle((4.6, 6, -3), (0.7, -1, -0.45), (0, 0.4, 1), (7.5, 2.8), "Fin_pectoral_L", "EACB8A", "B8863C")
    f.paddle((2, 1, -7.4), (0.4, -0.8, -0.8), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "5E9A32", "8CC850")
    f.mouth(16, -2, 3, "4A2E12", 0)
    g.mirror()


def bluegill(f):
    g = f.g
    f.body([(18, 1.4, -2.0, 1.7), (16, 4.0, -4.4, 3.2), (11, 8.4, -7.8, 4.8), (3, 11.0, -10.2, 5.4), (-5, 9.0, -8.2, 4.6), (-11, 4.6, -4.4, 2.8), (-15, 3.0, -2.8, 1.8), (-17, 3.2, -3.0, 1.3)], (6, -3, -10), "4A86B0")
    f.paint(f.u > 0.45, "35648C")
    f.paint(f.u > 0.75, "274A70")
    chest = (f.y > -4) & (f.z < -3.5 - np.clip(3 - f.y, 0, 20) * 0.45)
    f.paint(chest, "FF9A30")
    f.paint(chest & (f.u < -0.72), "FFC060")
    f.paint((f.u < -0.6) & (f.y <= -4), "9CC4D8")
    for y in (5, 0, -5, -9.5):  # soft dark bars
        f.paint((np.abs(f.y - y) < 1.1) & (f.z > -2.5 + 0.2 * (5 - y)), "24466C")
    f.paint((f.y > 9) & (f.z < -1.5) & (f.k % 2 == 0) & ~chest, "74D8F0")  # bright lines on the cheek
    f.gill(11.5, 0.5, 6.4, 0.8)
    f.art([".kkk", "kkkk", ".kkk"], 6, 3, {"k": "101828"}, flat=True)
    f.fin([(8, 8), (7, 13.5), (5, 12.5), (4, 15.5), (2, 14), (0.5, 16.5), (-1.5, 14.5), (-6, 16), (-10, 13), (-11, 5)], "Spine1_0_fin", "4A86B0", ["8CC8E0", "35648C"], (2, 0), 8)
    f.art(["."], 0, 0, {})
    g.fill(g.pick("Spine1_0_fin") & (np.hypot(f.y + 7.5, f.z - 11.5) < 1.8), col="101828", tone=0)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-3, -8), (-5, -13), (-10, -11.5), (-12, -4)], "Spine1_1_fin", "4A86B0", ["8CC8E0", "35648C"], (0, 0), 7)
    f.fin([(-15, 2.8), (-19, 7), (-24, 9), (-23.5, 4), (-22, 0), (-23.5, -4), (-24, -9), (-19, -7), (-15, -2.8)], "Spine1_2_fin", "4A86B0", ["8CC8E0", "35648C"], (-13, 0), 7)
    f.paddle((4.4, 6, -3), (0.75, -1, -0.35), (0, 0.4, 1), (8, 2.8), "Fin_pectoral_L", "8CC8E0", "C4ECF8")
    f.paddle((2, 1, -9.4), (0.4, -0.8, -0.8), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "FF9A30", "FFC060")
    f.mouth(16, -2, 2, "14243C", 1)
    g.mirror()


def chromis(f):
    g = f.g
    f.body([(17, 1.8, -1.6, 1.8), (15, 4.6, -4.0, 3.4), (10, 8.0, -7.0, 5.0), (3, 9.4, -8.6, 5.6), (-4, 7.4, -6.8, 4.6), (-10, 4.0, -3.6, 2.8), (-14, 2.6, -2.4, 1.8), (-15, 2.8, -2.6, 1.3)], (5, -3, -9), "3ED0A0")
    f.paint(f.u < -0.4, "B8FFE8")
    f.paint((f.u < -0.25) & (f.u >= -0.4) & f.chk, "B8FFE8")
    f.paint(f.u > 0.58, "1E9C80")
    f.gill(10, 0.5, 6.4, 1.0)
    # a branch of pink coral on each side, and coral for a back fin
    f.art(["..p...p..", "p.p.p.p..", "ppp.ppp.p", "..ppp.ppp", "....ppp..", ".....p..."], 3, 3, {"p": "FF70A0"})
    top = [((5, 7), (4, 11), (6, 15)), ((4, 11), (1.5, 14), (2, 18)), ((1, 7), (-1, 11.5), (-3, 13.5), (-2.6, 17)), ((-3, 13.5), (-6.4, 15.4)), ((-4, 6), (-6, 9), (-9.5, 10.5), (-10.5, 13)), ((-9.5, 10.5), (-12, 9))]
    for line in top:
        g.tube(np.array([(0, y, z) for y, z in line]) / K, 1.05 / K, "Spine1_0_fin", "FF70A0", over=False, flat=(2, 1, 1))
        y, z = line[-1]
        g.ball(np.array([0, y, z]) / K, np.array([0.5, 1.25, 1.25]) / K, "Spine1_0_fin", "FFC0D4")
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-1, -7), (-4, -12.5), (-8, -12), (-11, -3)], "Spine1_1_fin", "FF70A0", "FFC0D4", (1, 0), 7)
    f.fin([(-13, 2.4), (-18, 8), (-25, 13), (-23, 6), (-19.5, 0), (-23, -6), (-25, -13), (-18, -8), (-13, -2.2)], "Spine1_2_fin", "3ED0A0", ["FFC0D4", "FF70A0"], (-11, 0), 7)
    f.paddle((4.6, 5, -3), (0.7, -1, -0.45), (0, 0.4, 1), (7, 2.7), "Fin_pectoral_L", "8CF0D0", "FF9CBC")
    f.paddle((2, 0, -7.8), (0.4, -0.8, -0.8), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "FF70A0", "FFC0D4")
    f.mouth(15, -2, 2, "0E5648", 1)
    f.blush(9, -3, "FF9CBC")
    g.mirror()


def clown(f):
    g = f.g
    f.body([(17, 1.6, -2.0, 2.0), (15, 4.8, -4.6, 4.2), (10, 8.2, -7.4, 6.2), (3, 9.6, -8.8, 6.8), (-5, 8.0, -7.4, 5.4), (-11, 5.0, -4.6, 3.4), (-14, 4.2, -3.8, 2.2), (-15, 4.4, -4.0, 1.6)], (3, -4, -10), "FF7A18")
    f.paint(f.u < -0.62, "FFA848")
    f.paint(f.u > 0.66, "EE5E10")
    for y, w, b in ((4.4, 1.9, 1.6), (-4.5, 2.2, 1.6), (-12.4, 1.2, 0.0)):
        d = np.abs(f.y - y - b * (1 - f.u ** 2) + b * 0.5)
        f.paint(d < w + 1, "1C1C22")
        f.paint(d < w, "FFFFFF")
    rim = ["1C1C22", "FF9A40"]
    f.fin([(7, 8), (4, 13), (-1, 13.5), (-4, 11), (-7, 13.5), (-11, 12), (-13, 8), (-12, 4)], "Spine1_0_fin", "FF7A18", rim, (0, -4), 9)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-5, -6), (-6, -12), (-10, -12), (-13, -8), (-12, -3)], "Spine1_1_fin", "FF7A18", rim, (-3, 0), 7)
    f.fin([(-13, 4), (-17, 8), (-21, 8.6), (-24, 6), (-25, 2), (-25, -2), (-24, -6), (-21, -8.6), (-17, -8), (-13, -3.6)], "Spine1_2_fin", "FF7A18", rim, (-10, 0), 7)
    f.paddle((6, 3, -2.5), (0.75, -1, -0.35), (0, 0.4, 1), (8, 4), "Fin_pectoral_L", "FF7A18", "1C1C22")
    f.paddle((2.4, 3, -8), (0.4, -0.6, -0.9), (0, 1, -0.6), (6, 2.6), "Spine1_0_fin", "FF7A18", "1C1C22")
    f.mouth(15, -2, 2, "6A2408", 1)
    g.mirror()


def tang(f):
    g = f.g
    f.body([(18, 0.6, -3.2, 1.7), (16, 3.8, -5.4, 3.0), (11, 8.6, -9.0, 4.6), (4, 11.2, -11.2, 5.4), (-4, 10.0, -10.0, 4.8), (-11, 5.6, -5.6, 3.2), (-15, 2.8, -2.8, 2.0), (-17, 2.8, -2.8, 1.4)], (6, -3, -11), "2464EC")
    f.paint(f.u > 0.6, "3C7CFF")
    f.paint(f.u < -0.6, "1A48C0")
    ell = lambda y, z, a, b: ((f.y - y) / a) ** 2 + ((f.z - z) / b) ** 2 <= 1  # noqa: E731
    black = ell(-3, 3.2, 14.5, 5.0) | (f.y < -9) & (np.abs(f.z) < 3.2)
    f.paint(black & (f.y < 12), "12121E")
    f.paint(ell(1.5, 0.2, 5.2, 2.6), "2464EC")
    f.paint((f.y < 13) & (f.y > 8) & (f.k >= 3) & (f.k <= 4), "12121E")
    f.fin([(11, 8), (7, 13), (0, 15), (-7, 14), (-12, 9), (-13, 4)], "Spine1_0_fin", "3C7CFF", ["12121E", "2464EC"], (0, -4), 12)
    f.fin([(6, -10), (0, -14.5), (-7, -13.6), (-12, -9), (-13, -4)], "Spine1_1_fin", "2464EC", ["12121E", "1A48C0"], (0, 4), 12)
    cut_fin(f, "Spine1_0_fin")
    t = f.fin([(-15, 2.8), (-19, 7), (-25, 11), (-24.4, 5), (-23.4, 0), (-24.4, -5), (-25, -11), (-19, -7), (-15, -2.8)], "Spine1_2_fin", "FFD820", None, (-10, 0), 8)
    g.fill(t & (np.abs(f.z) > 2.2 + (-15 - f.y) * 0.62), col="12121E", tone=0)
    f.paddle((4.6, 4, -3), (0.75, -1, -0.3), (0, 0.4, 1), (8.5, 3.2), "Fin_pectoral_L", "FFD820", "FFE978")
    f.mouth(17, -2, 1, "0C1C54", 0)
    g.mirror()


def damsel(f):
    g = f.g
    f.body([(17, 1.6, -2.0, 2.0), (15, 5.0, -4.6, 3.8), (10, 8.8, -7.8, 5.6), (3, 10.0, -9.2, 6.0), (-4, 8.0, -7.4, 5.0), (-10, 4.6, -4.2, 3.0), (-14, 3.2, -3.0, 2.0), (-15, 3.4, -3.2, 1.5)], (5, -3, -9), "2C62E8")
    f.paint(f.u > 0.6, "1E46B8")
    gold = f.z < -4.2 + np.clip(2 - f.y, 0, 30) * 0.62 - np.clip(f.y - 2, 0, 20) * 0.4
    f.paint(gold, "FFD020")
    edge = f.z < -3.2 + np.clip(2 - f.y, 0, 30) * 0.62 - np.clip(f.y - 2, 0, 20) * 0.4
    f.paint(edge & ~gold & f.chk, "FFD020")
    f.paint(gold & (f.u < -0.72), "FFE878")
    # sparkling blue scales
    s = f.skin() & ~edge & (f.y < 8) & (f.u < 0.7) & (f.z > -4)
    f.paint(s & (f.k % 3 == 0) & ((f.j + (f.k // 3 % 2) * 2) % 4 == 0), "6CB4FF")
    f.gill(10, 0.5, 6.4, 1.0)
    f.fin([(7, 9), (4, 13), (-2, 15), (-8, 14.5), (-11, 10), (-11, 3)], "Spine1_0_fin", "2C62E8", ["10204A", "1E46B8"], (0, -3), 9)
    m = g.pick("Spine1_0_fin")
    g.fill(m & (f.y < -4), col="FFD020")
    g.fill(m & (f.y < -8.5), col="FFE878")
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-3, -6), (-5, -13), (-9, -13), (-12, -8), (-11, -3)], "Spine1_1_fin", "FFD020", "FFE878", (0, 0), 7)
    f.fin([(-13, 3), (-17, 8), (-24, 11), (-22.6, 5), (-20.5, 0), (-22.6, -5), (-24, -11), (-17, -8), (-13, -3)], "Spine1_2_fin", "FFD020", ["FFE878", "FFD020"], (-11, 0), 7)
    f.paddle((5.2, 4, -3), (0.75, -1, -0.35), (0, 0.4, 1), (8, 3.2), "Fin_pectoral_L", "FFD020", "FFE878")
    f.paddle((2, 1, -8.4), (0.4, -0.7, -0.9), (0, 1, -0.6), (6, 2.2), "Spine1_0_fin", "FFD020", "FFE878")
    f.mouth(15, -2, 2, "0C1A50", 1)
    g.mirror()


def lemon(f):
    g = f.g
    f.body([(17, 1.8, -1.0, 1.8), (15, 4.6, -3.4, 3.2), (10, 7.8, -7.0, 4.6), (3, 9.0, -9.6, 5.2), (-5, 7.0, -7.4, 4.2), (-12, 3.6, -3.2, 2.6), (-16, 2.4, -2.2, 1.6), (-17, 2.6, -2.4, 1.2)], (5, -3, -11), "FFE838")
    f.paint(f.u < -0.5, "FFFFFF")
    f.paint((f.u < -0.36) & (f.u >= -0.5) & f.chk, "FFFFFF")
    f.paint(f.u > 0.58, "F8A420")
    f.paint((f.u > 0.44) & (f.u <= 0.58) & f.chk, "F8A420")
    f.paint((f.k == 1) & (f.y < 4), "FFFFA8")
    f.gill(10, 0.5, 6.4, 1.0)
    # it wears a slice of lemon on its side
    d = np.hypot(f.y + 1.5, f.z - 1)
    a = np.arctan2(f.z - 1, f.y + 1.5)
    s = f.skin()
    f.paint(s & (d < 4.4), "F0A020")
    f.paint(s & (d < 3.6), "FFFFD0")
    f.paint(s & (d < 2.9) & (np.floor(a / math.pi * 3 + 0.01) % 2 == 0), "FFD820")
    ink = "1E1A20"
    f.fin([(4, 8), (1, 15), (-3, 16), (-7, 12), (-7, 5)], "Spine1_0_fin", "FFE838", [ink, ink], (4, 0), 7)
    f.fin([(-10, 3.8), (-12.5, 6.4), (-14.4, 6), (-14.4, 2.6)], "Spine1_2_fin", "F8A420")
    f.fin([(-2, -8), (-4, -13.4), (-8, -11), (-14, -4), (-14, -2)], "Spine1_1_fin", "FFE838", [ink, "FFFFA8"], (0, 0), 7)
    f.fin([(-15, 2.2), (-19, 7), (-25, 10), (-23.6, 4.5), (-21.6, 0), (-23.6, -4.5), (-25, -10), (-19, -7), (-15, -2)], "Spine1_2_fin", "FFE838", [ink, "FFFFA8"], (-13, 0), 7)
    f.paddle((4.2, 6, -3), (0.7, -1, -0.4), (0, 0.4, 1), (7, 2.6), "Fin_pectoral_L", "FFF6A0", "F8C030")
    f.paddle((1.8, 2, -8.6), (0.4, -0.7, -0.9), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "FFE838", ink)
    f.mouth(15, -1, 2, "7A4A10", 1)
    g.mirror()


def meteor(f):
    g = f.g
    f.body([(17, 2.6, -2.6, 2.8), (15.5, 5.6, -5.6, 5.6), (11, 8.2, -8.2, 8.0), (5, 8.4, -8.4, 8.0), (0, 6.6, -6.6, 6.2), (-6, 4.6, -4.4, 4.2), (-12, 3.0, -2.8, 2.6), (-16, 2.0, -2.0, 1.6)], (3, -3, -9), "FF8A30", e=2.1)
    y = f.y + np.array([0, 1, 2, 1, 0, -1, -2, -1])[f.k % 8] * 0.9  # tongues of fire
    for a, c in ((4, "FFE9A8"), (0, "FFC04A"), (-4.5, "FF8A30"), (-9.5, "FF5A20"), (-14, "E03018")):
        f.paint(y < a, c)
    rock = f.y > 2.4 + np.array([0, 1, 2, 1, 0, -1, 0, 1])[(f.k + 3) % 8] * 0.7
    n, e = stones(f, 300, sq=0.9, seed=11, low=5.0)
    for q, c in enumerate(("5A4A4C", "6C5854", "4A3E44")):
        f.paint(rock & (n % 3 == q), c)
    f.paint(rock & (e > 2.6), None, tone=0.6)
    f.paint(rock & (e < 0.85) & (f.skin() | ~nd.binary_erosion(f.body_mask)), "FF7A20", mat=1)
    fire = ["E03018", "FF5A20"]
    f.fin([(3, 6), (0, 12), (-5, 15), (-5.5, 11), (-10, 12), (-9.5, 3)], "Spine1_0_fin", "FFB040", fire, (4, 0), 6)
    f.fin([(1, -6), (-3, -11), (-8, -13), (-9, -3)], "Spine1_1_fin", "FFB040", fire, (4, 0), 6)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-14, 2.6), (-18, 7), (-24, 10.4), (-21.6, 4), (-26, 0), (-21.6, -4), (-24, -10.4), (-18, -7), (-14, -2.6)], "Spine1_2_fin", "FFB040", fire, (-12, 0), 6)
    f.paddle((6.6, 4, -4), (0.8, -1, -0.3), (0, 0.4, 1), (8.5, 3), "Fin_pectoral_L", "FFB040", "E03018")
    f.mouth(15, -3, 3, "20141A", 1)
    g.mirror()


def krill(f):
    g = f.g
    f.body([(17, 4.4, 0.6, 2.0), (15.5, 6.4, -1.8, 4.0), (11, 8.2, -3.6, 5.4), (5, 7.6, -4.2, 5.2), (0, 7.4, -4.6, 5.4), (-6, 5.6, -5.2, 4.6), (-12, 2.0, -7.2, 3.6), (-17, -2.6, -9.6, 2.6), (-20, -6.4, -11.4, 1.8)], (2, -5, -12), "FF9CC4")
    f.paint(f.u < -0.4, "FFE4EE")
    f.paint(f.u > 0.5, "F0609C")
    bow = f.y + f.u * 1.4
    for y in (-2.5, -7, -11, -15, -18.5):  # plates with a white edge
        f.paint(np.abs(bow - y) < 0.6, "FFFFFF")
        f.paint((bow - y > 0.6) & (bow - y < 1.6), "D8407E")
    # rows of small lights, like real krill
    for y in (-4.6, -9, -13):
        z = float(np.interp(-y, [0, 6, 12, 17], [-2, -2.6, -4.6, -7.4]))
        f.paint(f.skin() & (np.abs(f.y - y) < 1.0) & (np.abs(f.z - z) < 1.0), "FFD85A", mat=1)
    for q, y in enumerate((1, -2, -5, -8)):
        z = float(np.interp(-y, [0, 6, 12], [-4.2, -5, -7]))
        g.tube(np.array([(2.6, y, z), (4.6, y + 1.4, z - 3), (4.2, y + 0.4, z - 6)]) / K, 0.85 / K, f.name(y) + "_leg", "F0609C")
    # two arms with tiny claws in front of the helmet
    g.tube(np.array([(4.6, 3, -4.4), (6.4, 9, -8), (4.6, 15, -8.4)]) / K, 1.0 / K, "Leg1_0", "F0609C")
    g.ball(np.array([4.4, 17, -8]) / K, np.array([1.5, 2.6, 2.0]) / K, "Leg1_0", "FF9CC4")
    f.paddle((0.8, -19, -9.6), (0.55, -0.8, -0.35), (1, 0.6, 0.1), (8, 2.8), "Spine1_2_fan", "F0609C", "FFFFFF", thick=0.8)
    f.fin([(-18, -7), (-24, -10), (-27, -14), (-23, -14.5), (-18.5, -11)], "Spine1_2_fan", "F0609C", "FFFFFF")
    f.mouth(16, 0, 2, "7A2048", 1)
    f.blush(9, 0, "FF70A0")
    g.mirror()


def krill_last(f):
    """the helmet comes after the eyes, so they look out from inside it"""
    g = f.g
    d = np.sqrt((f.x / 8.0) ** 2 + ((f.y - 11.0) / 9.4) ** 2 + ((f.z - 2.6) / 9.0) ** 2)
    near = (d <= 1) & (f.y > 3)
    g.fill(near & (g.id == 0), "Head_bowl", "D4F4FF", mat=2)
    g.glass["Head"] = 80
    # a round window in the glass on each side: nothing lies over the eyes
    hole = np.hypot(f.y - 11.5, f.z - 3.0)
    bowl = g.pick("Head_bowl") & (f.ax > 3.5)
    g.clear(bowl & (hole < 5.2))
    g.fill(bowl & (hole >= 5.2) & (hole < 6.3) & (f.ax > 4.5), "Head_window", "F2F6FF", mat=0)
    r = np.hypot(f.x, f.z - 1.8)
    g.fill((f.y > 1.6) & (f.y < 4) & (r <= 8.6) & (g.id == 0), "Head_collar", "F2F6FF")
    g.fill(g.pick("Head_collar") & (f.y > 1.6) & (f.y < 2.8), col="FFC83C")
    g.fill(g.pick("Head_bowl") & (f.i <= 0) & (f.i > -99) & (np.abs(f.y - 14) < 2.2) & (np.abs(f.z - 9.4 + (f.y - 14) * 0.5) < 0.9), "Head_bowl_shine", "FFFFFF", mat=0, flat=True)
    g.tube(np.array([(0, 6, 9), (0, 5, 15)]) / K, 0.55 / K, "Head_mast", "F2F6FF", over=False)
    g.ball(np.array([0, 5, 16.4]) / K, 1.6 / K, "Head_mast", "FFC83C")


def orbit(f):
    g = f.g
    f.body([(17, 2.0, -1.4, 1.9), (15, 4.8, -3.8, 3.4), (10, 7.4, -6.6, 5.2), (2, 8.2, -7.8, 5.8), (-5, 6.0, -5.4, 4.6), (-12, 3.4, -3.0, 2.6), (-16, 2.6, -2.4, 1.6)], (6, -4, -11), "2C54D0")
    f.paint(f.u < -0.42, "F2F6FF")
    f.paint((f.u < -0.27) & (f.u >= -0.42) & f.chk, "F2F6FF")
    f.paint(f.u > 0.6, "1C348C")
    band = (np.abs(f.z - 1.5) < 1.5) & (f.y < 7) & (f.y > -14)
    f.paint(band, "60E4FF", mat=1)
    f.gill(10, 0.5, 6.4, 0.6)
    for y, z in ((3, 5), (-3, 5), (-9, 3), (0, -3), (-7, -2), (11, 6)):
        f.art(["w"], y, z, {"w": "FFFFFF"}, flat=True)
    f.fin([(-5, 5), (-7, 11), (-11, 11.5), (-12.5, 3)], "Spine1_1_fin", "F2F6FF", "60D0F0", (-2, 0), 7)
    f.fin([(-5, -5), (-8, -10), (-12, -9.5), (-13, -2.8)], "Spine1_1_fin", "F2F6FF", "60D0F0", (-2, 0), 7)
    f.fin([(-15, 2.6), (-19, 7.5), (-25, 10.5), (-23, 4.5), (-21, 0), (-23, -4.5), (-25, -10.5), (-19, -7.5), (-15, -2.4)], "Spine1_2_fin", "F2F6FF", "60D0F0", (-13, 0), 7)
    # its own ring and moon
    c, tilt = (0, 0.5, 0.2), math.radians(27)
    v = f.z - c[2], f.y - c[1]
    q = v[1] * math.cos(tilt) + v[0] * math.sin(tilt)
    t = -v[1] * math.sin(tilt) + v[0] * math.cos(tilt)
    rad = np.hypot(f.x, t)
    m = (np.abs(q) <= 0.75) & (rad > 10.4) & (rad < 13.4)
    g.fill(m & (g.id == 0), "Spine1_0_ring", "80F0FF")
    g.fill(m & (rad < 11.4), col="38A8E0")
    g.fill(m & (rad >= 12.5), col="E4FDFF")
    f.paddle((4.8, 6, -3.4), (0.45, -1, -0.45), (0, 0.4, 1), (6, 2.4), "Fin_pectoral_L", "F2F6FF", "60D0F0")
    f.mouth(15, -2, 2, "101E58", 1)
    g.mirror()
    moon = np.array([0, 0.5 - 12.4 * math.sin(tilt), 0.2 + 12.4 * math.cos(tilt)])
    g.ball(moon / K, 3.0 / K, "Spine1_0_ring", "FFF8E0")
    g.fill(g.pick("Spine1_0_ring") & (np.abs(f.y - moon[1] - 1) < 0.8) & (np.abs(f.z - moon[2] - 0.6) < 0.8), col="D8CCB0")


def asteroid(f):
    g = f.g
    f.body([(18, 0.6, -5.0, 4.2), (16.5, 4.4, -6.6, 6.2), (11, 7.4, -7.6, 7.4), (4, 6.6, -7.0, 6.6), (-4, 5.4, -5.6, 5.0), (-12, 3.6, -3.8, 3.4), (-17, 2.8, -2.8, 2.2)], (6, -3, -11), "787882", e=2.5)
    f.paint(f.u < -0.45, "B4B4C0")
    f.paint((f.u < -0.28) & (f.u >= -0.45) & f.chk, "B4B4C0")
    f.paint(f.u > 0.6, "5C5C68")
    # craters: a hollow with a bright rim, and bits of gold
    s = f.skin() | ~nd.binary_erosion(f.body_mask)
    for x, y, z, r in ((6, 3, 2, 3.0), (5, -4.5, -0.5, 2.4), (3.4, -11, 1, 1.9), (2.6, 7, 7.5, 2.4), (2.4, -3, 5.6, 2.0), (6, 7.6, -5, 1.8)):
        d = np.sqrt((f.ax - x) ** 2 + (f.y - y) ** 2 + (f.z - z) ** 2)
        f.paint(s & (d < r + 1.1), "A8A8B6", tone=0.5)
        f.paint((d < r), "42424E", tone=0)
        g.clear(s & (d < r) & f.body_mask)
    f.body_mask &= g.id > 0
    s = f.skin()
    for y, z in ((0, -3), (-8, 3), (-14, 1)):
        f.art(["gG", "Gg"], y, z, {"g": "FFE48A", "G": "F0B030"})
    gold = ["FFD868", "D89A28"]
    f.fin([(6, 5), (5, 11), (3, 10), (1.5, 13), (-1, 10.5), (-3, 11), (-3, 4)], "Spine1_0_fin", "787882", gold, (4, 0), 7)
    f.fin([(-5, 4), (-6, 10), (-9, 8.4), (-12, 9.6), (-15, 6), (-16, 2.4)], "Spine1_1_fin", "787882", gold, (0, -8), 11)
    f.fin([(-5, -5), (-7, -9), (-10, -7.4), (-13, -8), (-16, -2.4)], "Spine1_1_fin", "787882", gold, (0, 6), 11)
    f.fin([(-16, 2.8), (-19, 7), (-22, 6.4), (-25, 7), (-25, 2.4), (-26.4, 0), (-25, -2.4), (-25, -7), (-22, -6.4), (-19, -7), (-16, -2.8)], "Spine1_2_fin", "787882", gold, (-13, 0), 7)
    f.paddle((6, 5, -4), (0.85, -1, -0.4), (0, 0.3, 1), (8, 3.8), "Fin_pectoral_L", "9A9AA6", "FFD868")
    f.mouth(17, -2, 5, "26262E", 1)
    g.mirror()


def star(y, z, big, small, turn=math.pi / 2):
    return [(y + (big if q % 2 == 0 else small) * math.cos(turn + q * math.pi / 5), z + (big if q % 2 == 0 else small) * math.sin(turn + q * math.pi / 5)) for q in range(10)]


def twinkle(f):
    g = f.g
    f.body([(16, 2.6, -2.6, 2.8), (14, 6.4, -6.0, 6.2), (8, 8.8, -8.0, 8.4), (2, 7.0, -7.0, 6.4), (-3, 4.0, -4.6, 3.6), (-9, 2.6, -2.4, 2.4), (-16, 1.6, -1.4, 1.5), (-20, 0.8, -0.8, 0.9)], (0, -6, -13), "FFDC50", e=2.1)
    f.paint(f.u < -0.42, "FFFADC")
    f.paint((f.u < -0.26) & (f.u >= -0.42) & f.chk, "FFFADC")
    f.paint(f.u > 0.62, "FFBE34")
    # a pink star shines on the forehead, glitter down the back
    f.fin(star(8, 13.2, 6.2, 2.9), "Head_star", "FF80F0", None, None, thick=1.5)
    g.fill(g.pick("Head_star") & f.poly(star(8, 13.2, 3.4, 1.7)), col="FFE8FF", flat=True)
    for y, z in ((-3, 2), (-8, 0), (-13, 0)):
        f.art([".w.", "www", ".w."] if y > -10 else ["w"], y + 1, z, {"w": "FFFFFF"}, flat=True)
    # a glowing tummy
    g.ball(np.array([0, 4, -6.4]) / K, np.array([4.4, 5.6, 4.6]) / K, "Head_yolk", "FFF0A0", over=False)
    y = g.pick("Head_yolk")
    g.fill(y & (f.z < -8), col="FFC838")
    g.fill(y & (np.abs(f.y - 6) < 1) & (np.abs(f.z + 8) < 1), col="FFFFFF", flat=True)
    w = ["FFFFFF", "FFF0C0"]
    f.fin([(-2, 3), (-6, 6), (-13, 7), (-20, 5.6), (-25, 1.6), (-26, 0), (-25, -1.6), (-20, -5.6), (-13, -7), (-6, -6), (-2, -4)], "Spine1_0_fin", "FFE99A", w, (4, 0), 8)
    cut_fin(f, "Spine1_0_fin")
    f.paddle((6, 3, -1.5), (0.85, -1, 0.1), (0, 0.2, 1), (7.5, 3.2), "Fin_pectoral_L", "FFF0B8", "FFFFFF")
    f.mouth(15, -3, 1, "B0681C", 1)
    f.blush(7, -3, "FF8AD0")
    g.mirror()


def amber(f):
    g = f.g
    f.body([(17, 2.0, -2.0, 2.0), (15, 5.4, -4.8, 4.2), (10, 9.0, -8.0, 6.2), (3, 10.4, -9.6, 7.0), (-4, 8.4, -8.0, 5.6), (-10, 4.8, -4.4, 3.4), (-14, 3.0, -2.8, 2.2), (-16, 3.2, -3.0, 1.5)], (5, -4, -10), "FFA628", e=2.0)
    n, e = stones(f, 90, seed=3, low=7.0)  # cut like a gem: large flat faces
    for q, c in enumerate(("FFA628", "FFB84A", "F58E1C", "FFC860")):
        f.paint(n % 4 == q, c)
    f.paint(e < 0.75, "FFD888")
    f.paint((f.u < -0.62), "FFDC90")
    s = f.skin()
    # an old gnat, asleep in the stone
    d = ((f.y + 1.5) / 7.4) ** 2 + ((f.z - 0.5) / 5.6) ** 2
    f.paint(s & (d < 1.35), "D87818", tone=0)
    f.paint(s & (d < 1.0), "FFDC78", tone=0)
    f.art(["...ww.ww...", "...wwww....", "kk.kk.kkkk.", "kkkkkkkkkkk", "kk.kk.kkkk.", "..k.k..k...", ".k..k...k.."], 4, 3, {"k": "5E3210", "w": "FFFBEA"}, flat=True)
    f.gill(10, 0.5, 6.4, 0.8)
    r = ["7A4418", "FFD070"]
    f.fin([(7, 9), (4, 14.5), (-2, 16), (-6, 13.5), (-9, 14), (-11, 9), (-11, 3)], "Spine1_0_fin", "F58E1C", r, (2, -2), 8)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-3, -7), (-5, -12.5), (-10, -11.5), (-12, -3)], "Spine1_1_fin", "F58E1C", r, (0, 0), 7)
    f.fin([(-14, 2.8), (-18, 7.6), (-23.6, 9.6), (-24.6, 5), (-22.4, 0), (-24.6, -5), (-23.6, -9.6), (-18, -7.6), (-14, -2.8)], "Spine1_2_fin", "F58E1C", r, (-12, 0), 7)
    f.paddle((5, 5, -6), (0.8, -0.8, -0.5), (0, 0.4, 1), (6.5, 2.4), "Fin_pectoral_L", "FFC860", "7A4418")
    f.art(["ww.", "w.w"], 3, 7, {"w": "FFF6D8"}, flat=True)
    f.mouth(15, -2, 3, "5A2C0C", 1)
    g.mirror()


def frond(f, line, long, piece, stem, leaf, step=2.0, over=False):
    """a fern leaf in the middle of the fish: a bent stem with leaflets on both sides, longest near its foot"""
    pts = np.asarray(line, float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    at = np.concatenate([[0], np.cumsum(seg)])
    n = int(at[-1] / step)
    for q in range(1, n + 1):
        t = q * step
        p = np.array([np.interp(t, at, pts[:, c]) for c in (0, 1)])
        k = min(np.searchsorted(at, t), len(seg)) - 1
        d = (pts[k + 1] - pts[k]) / max(seg[k], 1e-9)
        L = long * (1 - (t / at[-1]) ** 1.6) + 1.2
        for s in (1, -1):
            w = d * 0.62 + np.array([-d[1], d[0]]) * s * 0.8
            tip = p + w * L
            f.g.tube(np.array([(0, *p), (0, *tip)]) / K, 0.62 / K, piece, leaf if q % 2 else "A6D85C", over=over, flat=(2, 1, 1))
    f.g.tube(np.array([(0, *p) for p in pts]) / K, 0.75 / K, piece, stem, flat=(2, 1, 1), over=over)


def fern(f):
    g = f.g
    f.body([(18, 2.0, -1.6, 1.9), (16, 4.8, -4.0, 3.6), (11, 7.0, -6.2, 5.2), (4, 6.8, -6.6, 5.4), (-3, 5.0, -4.6, 4.0), (-9, 3.4, -3.0, 2.6), (-12, 2.4, -2.2, 1.8)], (6, -1, -7), "62B048")
    f.paint(f.u < -0.4, "DDF0A8")
    f.paint((f.u < -0.25) & (f.u >= -0.4) & f.chk, "DDF0A8")
    f.paint(f.u > 0.55, "3E8638")
    # a pale leaf along each side
    s = f.skin()
    f.paint(s & (f.k == 0) & (f.y < 5), "C8EC80")
    f.paint(s & (f.y < 4) & (f.y > -10) & ((f.j + np.abs(f.k)) % 3 == 0) & (np.abs(f.z) < 3.6), "C8EC80")
    f.gill(11, 0.5, 6.2, 0.8)
    frond(f, [(4, 6), (3, 11), (0, 15), (-5, 17), (-10, 16.5)], 5.0, "Spine1_0_fin", "2E6E30", "7CC650")
    frond(f, [(-11, 1), (-16, 5), (-20, 10), (-24, 13)], 5.0, "Spine1_2_fin", "2E6E30", "7CC650")
    frond(f, [(-11, -1), (-16, -5), (-20, -10), (-24, -13)], 5.0, "Spine1_2_fin", "2E6E30", "7CC650")
    frond(f, [(-11, 0), (-18, 0), (-26, 0)], 5.4, "Spine1_2_fin", "2E6E30", "7CC650")
    # a young leaf still rolled up, on its forehead
    curl = [(13, 6), (14, 10), (16, 12.6), (18.6, 12.6), (19.6, 10.6), (18.2, 9.2), (16.8, 10)]
    g.tube(np.array([(0, *p) for p in curl]) / K, 0.8 / K, "Head_curl", "8ED45A", flat=(1.3, 1, 1), over=False)
    f.paddle((4.6, 6, -3), (0.8, -1, -0.4), (0, 0.4, 1), (8, 3), "Fin_pectoral_L", "8ED45A", "3E8638")
    f.paddle((2, 1, -6), (0.4, -0.7, -0.9), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "7CC650", "3E8638")
    f.mouth(16, -1, 3, "1E4420", 1)
    f.blush(10, -3, "F0A878")
    g.mirror()


def snowflake(f):
    g = f.g
    f.body([(17, 2.0, -1.8, 2.0), (15, 5.0, -4.4, 3.8), (10, 8.0, -7.4, 5.6), (3, 8.6, -8.4, 6.0), (-4, 6.2, -5.8, 4.6), (-9, 3.4, -3.2, 2.8), (-12, 2.2, -2.2, 1.8)], (5, -2, -8), "5CB4FA")
    f.paint(f.u < -0.5, "F4FBFF")
    f.paint((f.u < -0.36) & (f.u >= -0.5) & f.chk, "F4FBFF")
    f.paint(f.u > 0.45, "3A78DC")
    # snow lies on its back, with a wavy edge
    edge = np.array([0, 0, 1, 2, 2, 1, 0, -1])[f.j % 8]
    f.paint(f.z > 6.6 + edge * 0.7 - np.clip(-f.y, 0, 30) * 0.42 - np.clip(f.y - 9, 0, 9) * 0.45, "FFFFFF")
    snow = nd.binary_dilation(f.body_mask, iterations=1) & (g.id == 0) & (f.z > 7.4 - np.clip(-f.y, 0, 30) * 0.42) & (f.y < 11) & (f.y > -8)
    for q, n in enumerate(("Head", "Spine1_0", "Spine1_1", "Spine1_2")):
        g.fill(snow & (f.seg == q), n + "_snow", "FFFFFF")
    f.art(["...w...", ".w.w.w.", "..www..", "wwwbwww", "..www..", ".w.w.w.", "...w..."], 3, 4, {"w": "FFFFFF", "b": "3C78DC"}, flat=True)
    f.gill(10, 0.5, 6.4, 0.7)
    # a snowflake for a tail
    c = np.array([-18.5, 0.0])
    for q in range(6):
        a = math.pi / 2 + q * math.pi / 3
        d = np.array([math.cos(a), math.sin(a)])
        end = c + d * 10.5
        for t in (5.0, 8.2):
            for s in (0.95, -0.95):
                b = np.array([math.cos(a + s), math.sin(a + s)])
                p = c + d * t
                g.tube(np.array([(0, *p), (0, *(p + b * (4.6 if t < 6 else 2.8)))]) / K, 0.7 / K, "Spine1_2_fin", "D8F2FF", flat=(2, 1, 1))
        g.tube(np.array([(0, *c), (0, *end)]) / K, 1.05 / K, "Spine1_2_fin", "FFFFFF", flat=(2, 1, 1))
    m = g.pick("Spine1_2_fin")
    g.fill(m & (np.hypot(f.y - c[0], f.z) < 3.0), col="6CD8FF")
    g.fill(m & (np.hypot(f.y - c[0], f.z) < 1.4), col="FFFFFF")
    f.fin([(0, -7), (-2, -13), (-5, -11), (-7, -13), (-8, -4)], "Spine1_1_fin", "BCE6FF", "FFFFFF", (2, 0), 7)
    f.fin([(2, 9), (0, 15), (-2.5, 12), (-5, 15.4), (-6.5, 11), (-9.5, 11), (-8, 4)], "Spine1_1_fin", "BCE6FF", "FFFFFF", (3, 0), 7)
    f.paddle((5, 5, -3), (0.8, -1, -0.4), (0, 0.4, 1), (7.5, 3), "Fin_pectoral_L", "BCE6FF", "FFFFFF")
    f.mouth(15, -2, 2, "1E3C80", 1)
    f.blush(9, -3, "FFA8C8")
    g.mirror()


def mosaic(f):
    g = f.g
    f.body([(18, 1.6, -3.2, 2.8), (16.5, 5.0, -5.4, 5.0), (11, 7.4, -7.0, 6.6), (4, 7.0, -7.0, 6.2), (-4, 5.4, -5.4, 4.8), (-11, 3.8, -3.8, 3.2), (-15, 3.0, -3.0, 2.0)], (6, -3, -10), "2EA4B0")
    f.paint(f.u < -0.45, "F4F0E4")
    # square tiles with dark joints, 4 pixels wide, in slanting rows of colour
    a, b = (f.j + 80) // 4, (f.k + 82) // 4
    joint = ((f.j + 80) % 4 == 0) | ((f.k + 82) % 4 == 0)
    tiles = f.y < 8
    pal = ("2EA4B0", "FFD66E", "2EA4B0", "F4F0E4", "58C8C8", "EE6A50")
    for q, c in enumerate(pal):
        f.paint(tiles & ((a + b * 2) % 6 == q), c)
    f.paint(tiles & joint, "17606E")
    f.paint(~tiles & (f.y < 9.2), "FFD66E")
    f.paint(~tiles & (f.u > 0.5) & (f.y >= 9.2), "1E8290")
    r = ["EE6A50", "FFD66E"]
    f.fin([(4, 6), (2, 12.5), (-2, 15), (-7, 14), (-11, 10), (-12, 3)], "Spine1_0_fin", "2EA4B0", r, None)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-4, -5), (-6, -10), (-11, -8.5), (-13, -3)], "Spine1_1_fin", "2EA4B0", r, None)
    t = f.fin([(-13, 3), (-17, 9), (-21, 11.4), (-24, 9), (-25.6, 4), (-26, 0), (-25.6, -4), (-24, -9), (-21, -11.4), (-17, -9), (-13, -3)], "Spine1_2_fin", "2EA4B0", r, None)
    # tiles in rings in the tail
    d, w = np.hypot(f.y + 11, f.z), np.arctan2(f.z, -11 - f.y)
    ring, spoke = np.floor(d / 3.4).astype(int), np.floor(w * 3.2 + 0.5).astype(int)
    inner = t & (g.col[..., 2] > 150)
    g.fill(inner & ((ring + spoke) % 2 == 0), col="F4F0E4")
    g.fill(inner & (np.floor((d + 1) / 3.4) != ring), col="17606E")
    f.paddle((5.8, 5, -3.4), (0.85, -1, -0.4), (0, 0.3, 1), (8.5, 3.8), "Fin_pectoral_L", "FFD66E", "EE6A50")
    f.mouth(17, -2, 4, "B8402C", 1)
    f.blush(12, -3, "FF9A80")
    g.mirror()


def wisp(f):
    g = f.g
    f.body([(16, 2.0, -2.6, 2.8), (14, 6.0, -6.0, 6.0), (8, 8.4, -8.2, 8.0), (1, 7.6, -7.2, 6.8), (-6, 7.0, -4.8, 5.0), (-12, 7.2, -1.6, 3.6), (-18, 8.6, 2.6, 2.4), (-23, 12.0, 8.0, 1.3)], (1, -6, -13), "B8F8D4", e=2.1)
    # pale ghost in front, green fire behind
    y = f.y + np.array([0, 1, 2, 3, 2, 1, 0, -1])[f.k % 8] * 0.9
    f.paint(f.u < -0.4, "F0FFF6")
    for a, c in ((-1, "88F0B0"), (-6, "4CDC8C"), (-12, "28B870"), (-18, "1C9060")):
        f.paint(y < a, c)
    s = f.skin()
    wave = np.round(1.2 * np.sin(f.y * 0.7)).astype(int)
    core = s & (np.abs(f.k - np.round(f.mid).astype(int) - wave) <= 0) & (f.y < 0) & (f.y > -20)
    f.paint(core, "D8FF60", mat=1)
    flame = ["1C9060", "4CDC8C"]
    f.fin([(-4, 6), (-8, 13), (-13, 16), (-13, 11.5), (-18, 14.5), (-17.5, 8), (-12, 5)], "Spine1_1_fin", "A8F8C0", flame, (0, 2), 6)
    f.fin([(-6, -4), (-11, -8), (-17, -7.4), (-15, -4), (-20, -1.6), (-16, 2)], "Spine1_1_fin", "A8F8C0", flame, (0, 2), 6)
    f.fin([(-17, 4), (-22, 5), (-26, 9), (-24.5, 11), (-27, 16), (-23.6, 15), (-22, 19), (-19.4, 13), (-18, 9)], "Spine1_2_fin", "A8F8C0", flame, (-14, 5), 6)
    cut_fin(f, "Spine1_1_fin")
    # a little flame on its head
    f.fin([(11, 6), (11.6, 10), (9, 12.5), (8.4, 17), (5, 13.6), (3, 15), (2.6, 10), (3.4, 7)], "Head_flame", "4CF09A", None, None, thick=1.5)
    g.fill(g.pick("Head_flame") & f.poly([(9.6, 7), (9.6, 10), (7.6, 13), (5, 10), (5, 7)]), col="D8FF60", mat=1)
    f.paddle((6.4, 3, -3), (0.9, -1, 0.1), (0, 0.2, 1), (7.5, 2.8), "Fin_pectoral_L", "88F0B0", "28B870")
    f.mouth(15, -3, 1, "0E4A34", 1)
    f.blush(6, -4, "7CE8A8")
    g.mirror()


def spark(f):
    g = f.g
    f.body([(20, 1.6, -1.2, 1.7), (18, 4.0, -3.4, 3.2), (13, 6.6, -6.0, 4.8), (5, 7.4, -7.2, 5.2), (-4, 5.8, -5.6, 4.2), (-11, 3.4, -3.2, 2.6), (-15, 2.4, -2.2, 1.6)], (7, -2, -9), "3C54B0")
    f.paint(f.u < -0.4, "BFE0FF")
    f.paint((f.u < -0.25) & (f.u >= -0.4) & f.chk, "BFE0FF")
    f.paint(f.u > 0.58, "283878")
    # one long lightning bolt, thick and glowing
    s = f.skin()
    bolt = [(9, 3), (0, 3.6), (1.4, 1.2), (-6, 1.6), (-5, -0.4), (-14, -0.8), (-3.4, -3), (-4, -1), (4, -1.6), (3, 0.6), (9, 0.4)]
    m = f.poly(bolt)
    k = np.zeros((1, 3, 3), bool)
    k[0, 1, :] = k[0, :, 1] = True
    f.paint(s & nd.binary_dilation(m, k), "1A2458")
    f.paint(s & m, "FFE63C", mat=1)
    r = ["78BEFF", "5078D8"]
    f.fin([(7, 7), (4, 14), (2, 10.5), (-1, 16), (-3, 11), (-6, 14), (-9, 8), (-9, 4)], "Spine1_0_fin", "3C54B0", r, (3, 0), 7)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-1, -6), (-4, -12), (-6, -8.4), (-9, -10), (-10, -3)], "Spine1_1_fin", "3C54B0", r, (1, 0), 7)
    # the tail: two bolts
    for z in (1, -1):
        f.fin([(-13, 0), (-13, 2 * z), (-18, 7 * z), (-17, 8 * z), (-26, 13 * z), (-21.6, 6.6 * z), (-23.4, 6 * z), (-18, 0)], "Spine1_2_fin", "FFE63C", ["F0A81C"], None)
    f.paddle((4.6, 7, -3.4), (0.7, -1, -0.45), (0, 0.4, 1), (7, 2.6), "Fin_pectoral_L", "78BEFF", "BFE0FF")
    f.paddle((2, 1, -6.8), (0.4, -0.8, -0.8), (0, 1, -0.6), (5, 2), "Spine1_0_fin", "3C54B0", "78BEFF")
    f.mouth(18, -2, 3, "141C48", 1)
    g.mirror()


def gloop(f):
    g = f.g
    f.body([(14, 5.0, -5.4, 5.4), (12.5, 8.0, -8.0, 8.0), (6, 10.6, -9.6, 10.0), (-1, 9.4, -8.6, 8.6), (-7, 5.6, -5.4, 5.0), (-12, 3.2, -3.2, 2.8), (-16, 2.6, -2.6, 1.8)], (2, -6, -11), "84E82C", e=2.2)
    f.paint(f.u < -0.45, "5CC020")
    f.paint((f.u < -0.3) & (f.u >= -0.45) & f.chk, "5CC020")
    f.paint(f.u > 0.6, "B4FF58")
    # slime runs down over a darker belly
    run = np.array([0, 1, 3, 4, 2, 0, -1, 1, 2, 5, 3, 1])[(f.j + 60) % 12]
    f.paint((f.z < -3.4 - run * 0.7) & (f.y < 13), "3E9A24")
    s = f.skin()
    for y, z, r in ((2, 3, 2.4), (-4, 1, 1.9), (5, -2, 1.5), (-9, 0, 1.2)):  # bubbles in the slime
        d = np.hypot(f.y - y, f.z - z)
        f.paint(s & (d < r + 0.5), "4CB01C")
        f.paint(s & (d < r - 0.4), "D8FF8C")
    # drops
    for x, y, L in ((6.5, 6, 4.4), (4.5, -1, 6), (5, 11, 3), (2.4, -7, 3.6)):
        z = -8.6 if y > 2 else -7.4 if y > -3 else -4.4
        g.tube(np.array([(x * 0.8, y, z + 2.4), (x * 0.8, y, z - L + 2)]) / K, 0.95 / K, f.name(y) + "_drop", "84E82C", over=False)
        g.ball(np.array([x * 0.8, y, z - L + 2]) / K, 1.7 / K, f.name(y) + "_drop", "B4FF58", over=False)
    # feelers
    for a, b in (((3, 6, 9), (4.4, 6.6, 14)), ((4.4, 6.6, 14), (5.6, 7.6, 16))):
        g.tube(np.array([a, b]) / K, 1.0 / K, "Antenna", "3E9A24", over=False)
    g.ball(np.array([5.8, 7.8, 17.4]) / K, 2.5 / K, "Antenna", "FF50C4")
    g.ball(np.array([6.4, 8.8, 18.4]) / K, 0.9 / K, "Antenna", "FFC8F0")
    f.fin([(-14, 2.6), (-18, 6), (-22, 10.6), (-25, 10.4), (-25, 7), (-22, 5), (-22.4, 2), (-26, 1.4), (-26, -1.6), (-22.4, -2), (-22, -5), (-25, -7), (-25, -10.4), (-22, -10.6), (-18, -6), (-14, -2.6)], "Spine1_2_fin", "84E82C", ["B4FF58", "5CC020"], (-12, 0), 6, thick=1.5)
    f.fin([(-2, 8), (-4, 13), (-7, 13.4), (-7.6, 10), (-11, 9.6), (-11, 3)], "Spine1_1_fin", "84E82C", ["B4FF58", "5CC020"], (0, 0), 6, thick=1.5)
    f.paddle((8, 1, -2), (0.9, -0.8, -0.35), (0, 0.3, 1), (6.5, 3), "Fin_pectoral_L", "84E82C", "B4FF58", thick=1.1)
    g.mirror()


def gloop_last(f):
    # a big grin under the eye, with two teeth
    g = f.g
    front = f.body_front = np.zeros(g.shape, bool)
    m = (g.id > 0) & (f.ax < 7.6) & (f.y > 6)
    last = m & ~(np.cumsum(m[:, ::-1], 1)[:, ::-1] > 1)
    front |= last
    z = np.where(f.ax < 3.5, -7, np.where(f.ax < 5.5, -6, -5))
    smile = front & (f.k == z) & (f.ax < 6.6) & ~g.pick("Eye")
    g.fill(smile, col="1E4A18", flat=True)
    g.fill(front & (f.k == z - 1) & (f.ax < 3.6), col="1E4A18", flat=True)
    g.fill(front & (f.k == -7) & (np.abs(f.ax - 2.0) < 0.6), col="FFFFFF", flat=True)


def jetpack(f):
    g = f.g
    f.body([(19, 2.0, -0.8, 1.9), (17, 4.4, -3.4, 3.4), (12, 6.2, -6.0, 5.2), (5, 5.8, -6.8, 5.6), (-2, 4.2, -5.0, 4.2), (-8, 3.0, -3.2, 2.8), (-11, 2.8, -2.8, 1.8)], (6, -1, -7), "FF9244")
    f.paint(f.u < -0.42, "FFE8C4")
    f.paint((f.u < -0.27) & (f.u >= -0.42) & f.chk, "FFE8C4")
    f.paint(f.u > 0.6, "EE6A24")
    f.gill(12, 0.5, 6.2, 0.7)
    # straps
    f.paint((np.abs(f.y - 4.4) < 1.0) | (np.abs(f.y + 1.6) < 0.6), "3A4258")
    f.art(["yy", "yy"], 5, 0, {"y": "FFD040"})
    # two tanks side by side
    p = "Spine1_0_jet"
    g.box(np.array([0, -4, 4]) / K, np.array([3.6, 5, 9]) / K, p, "6A7288", over=False)
    d = np.hypot(f.x - 4.0, f.z - 9.4)
    tank = (d <= 3.7) & (f.y > -7) & (f.y < 7) & (f.x > 0)
    g.fill(tank, p, "C8D2E0")
    g.fill(tank & (f.z > 10.6), p, "EEF4FC")
    g.fill(tank & ((f.j == 3) | (f.j == -5)), p, "8892A8")
    g.fill(tank & (np.abs(f.y + 1) < 1.2), p, "FF4A2C")
    nose = (np.sqrt(d ** 2 + ((f.y - 7) * 0.9) ** 2) <= 3.7) & (f.y >= 7) & (f.x > 0)
    g.fill(nose, p, "FF4A2C")
    noz = (d <= 2.6 + (-7 - f.y) * 0.35) & (f.y <= -7) & (f.y > -10) & (f.x > 0)
    g.fill(noz, p, "3A4258")
    for a, c, L in ((3.0, "FF7A1C", 11), (1.7, "FFE468", 7.5)):
        t = np.clip((-10 - f.y) / L, 0, 1)
        g.fill((f.y <= -10) & (f.y > -10 - L) & (f.x > 0) & (d <= a * (1 - t ** 1.5) + 0.3), p + "_fire", c, mat=1)
    g.ball(np.array([0, 1, 11.4]) / K, np.array([1.2, 1.6, 1.4]) / K, p, "60E078")
    r = ["FFD040", "FF5A28"]
    f.fin([(-9.5, 2.6), (-13, 5.4), (-18, 6), (-23, 4), (-24.6, -2), (-23, -9), (-19, -13), (-14, -10), (-9.5, -2.6)], "Spine1_2_fin", "FF9244", r, (-7, 0), 7, base=("FFC070", 6))
    f.fin([(0, -5), (-2, -10), (-6, -9.6), (-7, -3)], "Spine1_1_fin", "FF9244", r, (2, 0), 7)
    f.paddle((5, 6, -3.4), (0.8, -1, -0.45), (0, 0.4, 1), (7.5, 2.8), "Fin_pectoral_L", "FFB878", "FF5A28")
    f.mouth(17, -1, 3, "6A2410", 1)
    f.blush(10, -3, "FF7A60")
    g.mirror()


def tri_eye(f):
    g = f.g
    f.body([(16, 0.4, -4.4, 2.0), (14, 5.6, -6.2, 4.2), (10, 11.0, -8.6, 5.4), (4, 11.6, -11.0, 5.6), (-3, 8.6, -8.6, 4.6), (-9, 4.6, -4.6, 3.0), (-13, 2.8, -2.8, 1.8), (-14, 3.0, -3.0, 1.4)], (5, -2, -8), "FF50C0")
    f.paint(f.u < -0.5, "FFB4E6")
    f.paint((f.u < -0.36) & (f.u >= -0.5) & f.chk, "FFB4E6")
    for y, w in ((2.4, 1.5), (-4.6, 1.2)):
        d = np.abs(f.y - y - 1.5 * (1 - f.u ** 2))
        f.paint(d < w + 1, "5A24A0")
        f.paint(d < w, "78FFE6")
    g.ball(np.array([0, 9.4, 9.2]) / K, np.array([5.2, 5.0, 5.4]) / K, "Head_brow", "FF50C0", over=False)
    r = ["78FFE6", "FF50C0"]
    f.fin([(5, 10), (1, 16), (-6, 20), (-13, 21), (-10, 14), (-9, 8), (-9, 4)], "Spine1_0_fin", "5A24A0", r, (6, 0), 8)
    f.fin([(4, -10), (0, -15), (-6, -19), (-13, -20), (-10, -13), (-9, -8), (-9, -4)], "Spine1_1_fin", "5A24A0", r, (6, 0), 8)
    cut_fin(f, "Spine1_0_fin")
    f.fin([(-12.5, 3), (-16, 7), (-22, 9.6), (-21, 4.5), (-19.4, 0), (-21, -4.5), (-22, -9.6), (-16, -7), (-12.5, -3)], "Spine1_2_fin", "5A24A0", r, (-11, 0), 7)
    g.tube(np.array([(3, 8.6, 13), (4.6, 9.4, 17), (6.4, 11, 19)]) / K, 0.75 / K, "Antenna", "5A24A0", over=False)
    g.ball(np.array([6.8, 11.6, 20]) / K, 1.7 / K, "Antenna", "FFF05A", mat=1)
    f.paddle((4.8, 5, -4), (0.75, -1, -0.35), (0, 0.4, 1), (7, 2.8), "Fin_pectoral_L", "B050E0", "78FFE6")
    f.mouth(15, -4, 2, "3A1060", 1)
    g.mirror()




TWEAKS = {
    "Goldfish": drawn(goldfish, 16, -26, -15, 18, 13, (6, 9.5, 1.5, 3.5, {"iris": "FFC23C"}), {"scales": 0.3, "grain": 0.1, "dither": 0.2}),
    "Sardine": drawn(sardine, 21, -25, -11, 12, 9, (4, 14.0, 1.2, 3.5, {"iris": "F0D060"})),
    "Silver Smelt": drawn(smelt, 22, -26, -10, 11, 9, (4, 15, 0.8, 3.5, {"iris": "9FD8F0"})),
    "Zebra Danio": drawn(danio, 20, -25, -11, 12, 9, (4, 13, 1.2, 3.5, {"iris": "E8C050"})),
    "Sunny Minnow": drawn(sunny, 17, -26, -12, 15, 10, (4, 10.5, 1.4, 3.5, {"iris": "FF8A20"}), {"rays": 0.6, "scales": 0.35, "grain": 0.3}),
    "Neon Tetra": drawn(neon, 18, -25, -11, 13, 9, (4, 11.5, 1.4, 3.5, {"iris": "50C8FF"})),
    "Guppy": drawn(guppy, 21, -23, -16, 16, 9, (4, 14.5, 1.0, 3.5, {"iris": "FFB83C"})),
    "Star Guppy": drawn(star_guppy, 21, -29, -13, 15, 9, (4, 14.5, 1.4, 3.5, {"iris": "C060F0"})),
    "Plasma Smelt": drawn(plasma, 21, -25, -12, 15, 9, (4, 14, 0.8, 3.5, {"iris": "40D8F0"})),
    "Rocket Sardine": drawn(rocket, 22, -25, -14, 14, 13, (5, 11, 1.5, 3.0)),
    "Bubble Goby": drawn(bubble_goby, 27, -26, -11, 12, 12, (5, 12.0, 2.4, 3.5, {"iris": "50C0E0"}), last=bubble_goby_last),
    "Pebble Blenny": drawn(blenny, 18, -26, -11, 13, 12, (5, 11.5, 3.2, 3.5, {"iris": "F0A040"}), {"scales": 0}),
    "Sand Dollar Fish": drawn(sand_dollar, 17, -25, -18, 18, 11, (4, 10.8, 2.0, 3.5, {"iris": "B8843C"}), {"scales": 0.5}),
    "Cherry Barb": drawn(cherry, 18, -25, -12, 15, 11, (4, 11.5, 1.8, 3.5, {"iris": "FF9A8C"})),
    "Mudskipper": drawn(mudskipper, 19, -26, -12, 15, 15, (6, 12.5, 7.8, 3.5, {"iris": "F0B050", "bulge": 2}), {"scales": 0.6}),
    "Glass Shrimp Fry": drawn(shrimp, 23, -25, -15, 18, 9, (4, 12.4, 3.4, 3.0), {"scales": 0}),
    "Kelp Perch": drawn(kelp, 18, -25, -13, 17, 11, (4, 11.5, 1.8, 3.5, {"iris": "F0C050"})),
    "Bluegill": drawn(bluegill, 18, -24, -14, 17, 11, (4, 11.5, 1.8, 3.5, {"iris": "FF8A40"})),
    "Coral Chromis": drawn(chromis, 17, -25, -13, 19, 11, (4, 10.5, 1.8, 3.5, {"iris": "FF70A0"})),
    "Clownfish": drawn(clown, 17, -25, -14, 14, 13, (6, 10.8, 1.8, 3.5, {"iris": "F0A03C"}), {"scales": 0.7}),
    "Blue Tang": drawn(tang, 18, -25, -15, 15, 12, (4, 12.0, 1.0, 3.5, {"iris": "F0B040"})),
    "Damselfish": drawn(damsel, 17, -24, -14, 15, 12, (5, 10.5, 1.6, 3.5, {"iris": "FFD020"}), {"scales": 0.5}),
    "Lemon Tetra": drawn(lemon, 17, -25, -14, 16, 10, (4, 10.5, 1.8, 3.5, {"iris": "F04030"}), {"rays": 0.6, "scales": 0.6}),
    "Meteor Minnow": drawn(meteor, 17, -26, -14, 15, 14, (7, 10.0, 1.5, 3.5, {"iris": "FFD040"}), {"scales": 0, "grain": 0.2, "dither": 0.3, "rays": 0.5}),
    "Space Krill": drawn(krill, 21, -28, -16, 18, 11, (5, 11.5, 3.0, 3.5, {"iris": "C04088"}), {"scales": 0}, last=krill_last),
    "Orbit Tetra": drawn(orbit, 17, -25, -14, 15, 14, (4, 10.5, 1.8, 3.5, {"iris": "40C8F0"})),
    "Asteroid Goby": drawn(asteroid, 18, -26, -10, 13, 14, (6, 12, 1.8, 3.5, {"iris": "FFC83C"}), {"scales": 0}),
    "Twinkle Fry": drawn(twinkle, 16, -26, -12, 20, 14, (7, 8.6, 0.6, 4.5, {"iris": "E060E8"}), {"scales": 0.5}),
    "Amber Minnow": drawn(amber, 17, -25, -13, 16, 12, (5, 10.2, 1.6, 3.5, {"iris": "2EA8A0"}), {"scales": 0}),
    "Fern Guppy": drawn(fern, 21, -30, -17, 21, 12, (5, 11.5, 1.6, 3.5, {"iris": "F08A30"}), {"rays": 0.4, "scales": 0.5}),
    "Snowflake Tetra": drawn(snowflake, 17, -30, -13, 16, 12, (5, 10.2, 1.6, 3.5, {"iris": "2C68D8"}), {"scales": 0.6}),
    "Mosaic Goby": drawn(mosaic, 18, -26, -12, 15, 14, (6, 12, 1.6, 3.5, {"iris": "F09030"}), {"scales": 0, "grain": 0.2, "dither": 0.3}),
    "Wisp Fry": drawn(wisp, 16, -27, -10, 19, 14, (7, 8.5, 0.6, 4.5, {"iris": "1CA868"}), {"scales": 0}),
    "Spark Sardine": drawn(spark, 20, -26, -14, 16, 11, (4, 13, 1.6, 3.5, {"iris": "FFD83C"})),
    "Gloop Fry": drawn(gloop, 16, -26, -16, 20, 15, (0, 13.5, 2.2, 5.5, {"iris": "FF50C4", "at": [((0, 13.5 / K, 1.8 / K), 5.5 / K, (0, 1, 0))], "bulge": 3}), {"scales": 0}, last=gloop_last),
    "Jetpack Guppy": drawn(jetpack, 19, -25, -14, 14, 13, (5, 12, 1.0, 3.5, {"iris": "7C50D8"})),
    "Tri-Eye Tetra": drawn(tri_eye, 16, -23, -21, 22, 12, (5, 9.6, 0.6, 3.5, {"iris": "30C8B0", "at": [((5 / K, 9.6 / K, 0.0), 3.5 / K, (1, 0, 0)), ((-5 / K, 9.6 / K, 0.0), 3.5 / K, (-1, 0, 0)), ((0, 13.8 / K, 9.6 / K), 3.5 / K, (0, 1, 0))], "bulge": 2})),
}
