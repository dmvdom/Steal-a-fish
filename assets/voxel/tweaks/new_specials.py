"""11 new Mythic and Secret fish, sculpted from nothing (1 shape unit = 1 voxel) with the tools of tweaks/secrets.py:
Planet Juggler, Shortcut Eel, Infinity Nautilus, Sabertooth Sea Lion, Dragonskull King, Nine-Comet Fox Shark,
Day and Night Koi, Rollercoaster Eel, Under-the-Bed Monster, Surf Stallion, Lighthouse Angler."""
import importlib.util
import math
import os
import re

import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import voxfish as vf

_spec = importlib.util.spec_from_file_location("fish_secrets_tools", os.path.join(os.path.dirname(os.path.abspath(__file__)), "secrets.py"))
_sec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sec)
S0, smooth, mixc, star2, rings = _sec.S, _sec.smooth, _sec.mixc, _sec.star2, _sec.rings


class S(S0):
    """the same tools, but thin things stay whole when a voxel is a little bigger than one unit"""

    def pad(self):
        return max(0.499, 0.501 * self.h)

    def box(self, lo, hi, *a, **kw):
        d = self.pad()
        return S0.box(self, [v - d for v in lo], [v + d for v in hi], *a, **kw)

    def disc(self, c, ax, r, th, *a, **kw):
        return S0.disc(self, c, ax, r, th + 2 * self.pad() - 0.02, *a, **kw)

    def path(self, pts, *a, **kw):
        return S0.path(self, [(x, y, z, max(r, 0.6 * self.h)) for x, y, z, r in pts], *a, **kw)

    def eye(self, y, z, r, *a, **kw):
        """an eye, without the odd pixels that miss a curved cheek and land far inside, on the brow"""
        g = self.g
        old = [v.copy() for v in (g.id, g.col, g.mat, g.flat, g.tone)]
        S0.eye(self, y, z, r, *a, **kw)
        e = self.pick("^Eye$") & (old[0] != g.piece("Eye"))
        n, ax = self.g.shape[0], 1 if kw.get("front") else 0
        i = np.indices(g.shape)[ax]
        for part in ((e,) if ax else (e & (i > self.mid), e & (i <= self.mid))):
            if part.any():
                k = i[part]
                far = part & ((i < k.max() - 3) if ax or k.max() > self.mid else (i > k.min() + 3))
                for new, was in zip((g.id, g.col, g.mat, g.flat, g.tone), old):
                    new[far] = was[far]

    def yz(self, poly, x0, x1, *a, **kw):
        d = self.pad()
        return S0.yz(self, poly, x0 - d, x1 + d, *a, **kw)


CALM = {"grain": 0.1, "scales": 0, "rays": 0, "dither": 0, "light": 0.7, "edge": 0.3, "crease": 0.7}
TWEAKS = {}


def fish(paint, lo, hi, tris, view="side", **kw):
    """a TWEAKS row: the voxel box lo .. hi (x is -hi .. hi), one voxel = one unit"""
    n = max(2 * hi[0], hi[1] - lo[1], hi[2] - lo[2])
    row = {"blank": (view, (-hi[0], lo[1], lo[2]), hi), "res": n, "eye": False, "tris": tris,
           "paint": lambda g: paint(S(g, (lo[1], lo[2]))), "tones": dict(CALM)}
    row.update(kw)
    return row


def nearest(s, pts, m, n=400):
    """for the cells in the mask: how far along the curve (0 .. 1) its nearest point is"""
    q = smooth(pts, n)
    out = np.zeros(s.g.shape)
    if m.any():
        c = np.stack([s.X[m], s.Y[m], s.Z[m]], 1)
        out[m] = cKDTree(q[:, :3]).query(c)[1] / (n - 1)
    return out


def chain(s, pts, joints, names="B", limb="Spine1", fixed=None):
    """pieces called B, B_x ... become <limb>_0, _1 ... along the curve pts. fixed = {"B_hut": 0.3}: things that stay on one piece"""
    g = s.g
    m = s.pick("^" + names + "(_|$)")
    T = nearest(s, pts, m)
    for nm, t in (fixed or {}).items():
        T[s.pick("^" + nm)] = t
    k = sum(((T > j).astype(int) for j in joints), np.zeros(s.g.shape, int))
    for q, nm in list(enumerate(g.names)):
        if q and re.match("^" + names + "(_|$)", nm):
            for i in np.unique(k[g.id == q]):
                g.id[(g.id == q) & (k == i)] = g.piece(f"{limb}_{i}{nm[len(names):]}")


def back_of(s, pts, n=400, up=1):
    """after s.path(pts, ...): 1 on the back .. -1 on the belly, for a body that lies in the y-z plane and runs to -y"""
    q = smooth(pts, n + 1)
    t = np.gradient(q[:, 1:3], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]
    i = np.clip((s.T * n).round().astype(int), 0, n)
    return (s.D[..., 1] * t[i, 1] - s.D[..., 2] * t[i, 0]) * up


def dots(s, m, places, col, ax=0, glow=False):
    """single bright pixels on the outside: places = [(y, z), ...]"""
    for y, z in places:
        s.decal(["#"], {"#": (col, "glow" if glow else "flat")}, (y, z), ax, only=m)


def sparkle(s, m, y, z, col, r=1, side=0):
    """a small four-pointed star drawn on the side"""
    rows = {1: [" # ", "###", " # "], 2: ["  #  ", "  #  ", "#####", "  #  ", "  #  "]}[r]
    s.decal(rows, {"#": (col, "flat")}, (y + r, z + r), 0, side, only=m)


# ================================================================================================ 1 Planet Juggler
def planet_juggler(s):
    X, Y, Z = s.X, s.Y, s.Z
    NAVY, DARK, LITE, SILVER, SHADE, GOLD, SUN, PINK, INK = "2A3A8C", "1A2260", "4A62C8", "E6ECFA", "B4C0E4", "FFC23C", "FFE896", "F26CA7", "10143A"
    # the big striped ball it stands on
    c = (0, 0, -23)
    b = s.ell(c, 13, "B_planet", "FF9A4A")
    lat = (Z - c[2]) * 0.94 + (Y - c[1]) * 0.34
    band = np.floor((lat + 13) / 26 * 8).astype(int)
    for i, col in enumerate(("B8407E", PINK, "FFD9A0", "FF9A4A", "FFF0C8", PINK, "FFD9A0", "B8407E")):
        s.paint(b & (band == i), col)
    # body in one S
    pts = [(0, 13, 19, 6), (0, 11, 11, 7.2), (0, 7, 3, 9), (0, -2, -1, 9.4), (0, -12, -1, 8), (0, -20, 3, 5.8), (0, -25, 10, 3.8), (0, -26.5, 16, 2.4)]
    m = s.path(pts, "B", NAVY, p=2.2)
    bk = back_of(s, pts)
    T = s.T.copy()
    s.paint(m & (bk > 0.62), DARK)
    zig = 0.10 * (np.floor(T * 34) % 2)
    s.paint(m & (bk < -0.12 - zig), SHADE)
    s.paint(m & (bk < -0.24 - zig), SILVER)
    s.paint(m & (bk > 0.18) & (bk < 0.34) & (T > 0.12) & (T < 0.9), LITE)
    # tail flippers, up in the air
    for a, L, w in ((1, 15, 3.6),):
        f = s.path([(1, -26, 14, 2.2), (6, -28, 21, 3.6), (11, -30, 27, 3), (14, -31, 30, 1.2)], "B_fin", NAVY, sq=(1, 2.4, 1), over=False)
        s.paint(f & s.pick("B_fin") & (s.T > 0.8), LITE)
        s.paint(f & s.pick("B_fin") & ((X - Z * 0.3) % 4 < 1.2) & (s.T > 0.3), DARK)
    # it stands on its front flippers
    f = s.path([(7, 8, 2, 3.6), (10, 9.6, -5, 3.2), (9.4, 7, -12, 2.8)], "B_arm", NAVY)
    s.paint(f & (X > 9) & (Z > -8), LITE)
    # a broad flipper lies on the ball like a hand
    dp = np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2)
    h = (dp > 13) & (dp <= 15.4) & (np.hypot((X - 9) / 5.4, (Y - 7) / 7) + 0.09 * np.cos(np.arctan2(X - 9, Y - 7) * 5) <= 1) & (Z > -24)
    s.put(h, "B_arm", NAVY)
    s.paint(h & ((X - 6) % 3 < 1) & (Y > 7), DARK)
    s.paint(s.rim(h), LITE)
    # gold ruff
    n = np.array([0, 0.30, 0.95])
    o = np.array([0, 11.6, 12.6])
    al = (Y - o[1]) * n[1] + (Z - o[2]) * n[2]
    v = -(Y - o[1]) * n[2] + (Z - o[2]) * n[1]
    r, a = np.hypot(X, v), np.arctan2(X, v)
    wave = 1.7 * np.cos(a * 9) * np.clip((r - 5) / 6, 0, 1)
    rf = (np.abs(al - wave - (r - 7) * 0.1) <= 1.6) & (r <= 13) & (r > 4)
    s.put(rf, "B_ruff", GOLD, over=False)
    rf &= s.pick("ruff")
    s.paint(rf & (np.cos(a * 9) < -0.2), "E09A28")
    s.paint(rf & (r > 11.6), SUN)
    # head, nose up
    hd = s.loft([(4, 21, 4.4, 4, 4.4), (8, 22, 8.4, 7.4, 7), (14, 22.6, 9.8, 8.8, 7.8), (20, 23, 9, 7, 7), (24, 24, 7, 4.8, 5.4), (27, 25, 4.6, 3, 3.8), (28, 25, 3.2, 2.4, 2.6)], "Head", NAVY, p=2.4)
    F = s.F.copy()
    s.paint(hd & (F > 0.7), DARK)
    s.paint(hd & (Y > 21) & (Z < 25.4), SILVER)
    s.paint(hd & (F < -0.45), SILVER)
    s.ell((3, 25.5, 22.5), (3, 3, 2.6), "Head", SILVER)
    s.ell((0, 29, 26.4), (2.4, 1.8, 1.8), "Head_nose", INK)
    s.line([(27, 21), (24, 19), (20, 19), (17, 21)], INK, only=s.pick("^Head"))
    for y, z in ((25, 23), (27, 22), (25, 21.4)):
        s.decal(["k"], {"k": ("7A88B8", "flat")}, (y, round(z)), only=s.pick("^Head"))
    s.eye(15, 24, 3.8, iris="FFB43C", pupil="0E1030")
    s.path([(6, 24.6, 22, 0.5), (11, 24, 22, 0.5), (15, 22, 24, 0.5)], "Whisker", "DCE6FF", over=False)
    s.path([(6, 24.4, 20, 0.5), (11, 23, 18, 0.5), (14, 21, 17, 0.5)], "Whisker", "DCE6FF", over=False)
    # stars on its flank
    bd = s.pick("^B$")
    for y, z, q in ((-3, 5, 2), (-14, 3, 1), (8, 7, 1), (-21, 8, 1)):
        sparkle(s, bd, y, z, SUN if q == 2 else "C8D4FF", q)
    dots(s, bd, ((3, 4), (-8, 2), (-10, 6), (-18, 1), (-24, 13), (4, 9)), "C8D4FF")
    s.mirror()
    # five little worlds on its nose
    P = "Head_worlds"
    W = [((0, 29.5, 33.6), 5.4), ((0, 32, 43.2), 4.8), ((0, 31.5, 51.8), 4.4), ((0, 28.5, 59.2), 4), ((0, 24, 65.4), 3.7)]
    q = []
    for c, r in W:
        q.append(s.ell(c, r, P, "FFFFFF"))
    x, y, z = [v - k for v, k in zip((X, Y, Z), W[0][0])]
    s.paint(q[0], "E8603A")
    s.paint(q[0] & (np.floor(z + 0.4 * np.sin(y)) % 4 == 0), "B83E2A")
    s.paint(q[0] & (z > 2.4), "FFA05A")
    x, y, z = [v - k for v, k in zip((X, Y, Z), W[1][0])]
    s.paint(q[1], "B8ECFF")
    s.paint(q[1] & (np.abs(z) > 2.6), "FFFFFF")
    s.paint(q[1] & (np.abs(z + y * 0.5) < 0.8), "6CC4F0")
    x, y, z = [v - k for v, k in zip((X, Y, Z), W[2][0])]
    s.paint(q[2], "2E8CF0")
    s.paint(q[2] & (np.sin(x * 0.9 + 1) + np.sin(z * 1.0) + np.sin(y * 0.8 + 2) > 0.5), "58D070")
    x, y, z = [v - k for v, k in zip((X, Y, Z), W[3][0])]
    s.paint(q[3], "FF8AC8")
    s.paint(q[3] & (((np.arctan2(y, x) / math.pi * 3 + z * 0.35) % 2) < 1), "FFFFFF")
    x, y, z = [v - k for v, k in zip((X, Y, Z), W[4][0])]
    s.paint(q[4], "A878FF")
    s.paint(q[4] & (z > 1), "D0B0FF")
    rr = np.hypot(X, y)
    s.put((rr <= 8.2) & (rr > 5.4) & (np.abs(z - np.round(y * 0.3)) <= 0.55 * s.h), P, "FFE24A", over=False)
    s.paint(s.pick(P) & (rr > 7.2) & (rr < 9) & (np.abs(z) < 3.2) & (np.abs(Y - (Y)) <= 0.51 * s.h) & s.pick(P) & ~q[4] & (Z > 60), "FFF6B0")
    chain(s, pts, (0.36, 0.62, 0.8), fixed={"B_planet": 0.1, "B_arm": 0.1, "B_ruff": 0.05})
    s.crumbs(4)


TWEAKS["Planet Juggler"] = fish(planet_juggler, (0, -34, -37), (20, 38, 72), 13000, res=95)


# ================================================================================================ 2 Shortcut Eel
def star_gate(s, c, R, glow, piece, seed):
    """a carved silver ring that stands across the y axis, full of turning night sky"""
    X, Y, Z = s.X, s.Y, s.Z
    r, a = np.hypot(X - c[0], Z - c[2]), np.arctan2(X - c[0], Z - c[2])
    y = Y - c[1]
    sky = (r <= R - 3) & (np.abs(y) <= 1)
    s.put(sky, piece, "1A1A4A")
    arm = ((a / (2 * math.pi)) * 3 + r * 0.075) % 1
    s.paint(sky & (arm < 0.42), "3A2A8E")
    s.paint(sky & (arm < 0.22), "7A4CE0")
    s.paint(sky & (arm < 0.09), glow)
    rnd = np.random.RandomState(seed)
    for k in range(10):
        t, q = rnd.rand() * 6.28, 3 + rnd.rand() * (R - 7)
        s.paint(sky & (np.abs(X - round(q * math.sin(t))) <= 0.55 * s.h) & (np.abs(Z - c[2] - round(q * math.cos(t))) <= 0.55 * s.h), "FFFFFF", flat=True)
    ring = (r > R - 3.6) & (r <= R) & (np.abs(y) <= 2)
    s.put(ring, piece, "C6CEE4")
    s.paint(ring & (np.abs(y) <= 1), "8C96B8")
    s.paint(ring & (r <= R - 2.6), "8C96B8")
    lit = (r > R - 3.6) & (r <= R - 2.6) & (np.abs(y) > 1.2) & (np.abs(y) < 2.6)
    s.paint(lit, glow, glow=True)
    # carved: notches and eight stones
    s.paint(ring & (r > R - 1.2) & (((a / (2 * math.pi)) * 32) % 1 < 0.4), "E8EEFF")
    for k in range(8):
        t = k * math.pi / 4
        x, z = c[0] + (R - 0.6) * math.sin(t), c[2] + (R - 0.6) * math.cos(t)
        m = s.box((x - 1.4, c[1] - 2.6, z - 1.4), (x + 1.4, c[1] + 2.6, z + 1.4), piece, "E8EEFF" if k % 2 == 0 else "AEB8D4")
        s.paint(m & (np.abs(X - round(x)) < 1) & (np.abs(Z - round(z)) < 1), glow if k % 2 == 0 else "5A6490", flat=True)


def shortcut_eel(s):
    X, Y, Z = s.X, s.Y, s.Z
    GREEN, LITE, DARK, BELLY, MID = "4CE888", "9CFFB8", "1C2350", "E4FFC8", "2AB46A"
    HOT, PINK = "78FF9C", "FF5CC8"
    star_gate(s, (0, 8, 0), 17, HOT, "B_gate", 3)
    star_gate(s, (0, -18, 6), 15, PINK, "C_gate", 8)
    front = [(0, 8, 0, 6.6), (0, 14, -2, 7), (0, 21, -3, 7), (0, 27, 1, 6.6), (0, 30, 8, 6.4), (0, 32, 13, 6)]
    rear = [(0, -18, 6, 6), (0, -24, 3, 6), (0, -31, 2, 5.4), (0, -38, 7, 4.6), (0, -41, 16, 3.8), (0, -39, 25, 2.8), (0, -36, 31, 1.6)]

    def skin(pts, nm, keep, sg):
        # a ribbon fin on the back, then the body over it
        s.path([(x, y, z, r + 4.4) for x, y, z, r in pts])
        bk = back_of(s, pts, up=sg)
        T2 = s.T
        m = (s.R <= 0.9 + 0.1 * (np.floor(T2 * 14) % 2)) & (np.abs(X) <= 0) & (bk > 0.3) & keep
        s.put(m, nm + "_fin", DARK, over=False)
        s.paint(m & s.pick(nm + "_fin") & (s.R > 0.82), PINK if nm == "C" else HOT)
        m = s.path(pts, p=2.2) & keep
        s.put(m, nm, GREEN)
        bk = back_of(s, pts, up=sg)
        T = s.T
        ln = sum(np.linalg.norm(np.diff(np.asarray(pts)[:, 1:3], axis=0), axis=1))
        tri = np.abs((T * ln / 9) % 1 - 0.5) * 2
        s.paint(m & (bk < -0.3), LITE)
        s.paint(m & (bk < -0.5), BELLY)
        s.paint(m & (bk < -0.5) & (np.floor(T * ln / 1.5) % 3 == 0), "B4EFA0")
        s.paint(m & (bk > 0.72 - 0.66 * tri), MID)
        s.paint(m & (bk > 0.86 - 0.66 * tri), DARK)
        return m, T

    m, T = skin(front, "B", Y > 9, -1)
    m, T = skin(rear, "C", Y < -19, 1)
    # tail fin: a leaf of light at the end
    f = s.path([(0, -38, 26, 2.6), (0, -35, 33, 5.6), (0, -31, 40, 3.4), (0, -28, 44, 0.8)], "C_fin", DARK, sq=(5, 1, 1), over=False)
    f &= s.pick("C_fin")
    s.paint(f & ((Y * 0.8 + Z) % 4 < 1.3), "3A4690")
    s.paint(f & s.edge2d(f, 0), PINK)
    # ripples where it goes through
    for c, y0, col in (((0, 8, 0), 10, HOT), ((0, -18, 6), -20, PINK)):
        r = np.hypot(X, Z - c[2] + (1 if y0 > 0 else 0.6))
        s.paint(s.pick("gate") & (r < 9) & (r > 6) & (np.abs(Y - (y0 - np.sign(y0))) <= 0.51 * s.h), "E0D0FF" if y0 < 0 else "D8FFE4", flat=True)
    # the head: broad, cheeky
    hd = s.loft([(24, 17, 5, 5, 5), (28, 18, 8, 7.4, 6.4), (33, 18.4, 9, 8, 7), (38, 17.6, 8.4, 6.2, 6.4), (43, 16.6, 6.8, 4, 5), (45.4, 16.2, 5, 2.8, 3.6)], "Head", GREEN, p=2.5)
    F = s.F.copy()
    s.paint(hd & (F > 0.55 + 0.25 * np.abs(((Y + 1) / 6) % 1 - 0.5) * 2), DARK)
    s.paint(hd & (F < -0.18), BELLY)
    s.paint(hd & (F < -0.18) & (F > -0.34) & (Y < 34), LITE)
    # a grin from cheek to cheek, one row of teeth
    P = [(46, 14), (43, 13.6), (39, 13), (35, 13.6), (32, 15.6), (30.4, 18)]
    s.lip(hd, P, "14183C", 0.6)
    s.lip(hd & (Y > 32), [(a, b - 1) for a, b in P], "FFFFFF", 0.5)
    s.lip(hd & (Y > 32), [(a, b - 2) for a, b in P], "14183C", 0.5)
    s.paint(hd & s.skin() & (np.abs(np.interp(Y, [q[0] for q in P[::-1]], [q[1] for q in P[::-1]]) - 1 - Z) <= 0.5) & (Y > 32) & ((Y + X * 0) % 3 == 0) & (np.abs(X) > 5), "B8C4DC")
    s.decal(["pp", "pp"], {"p": "FF8AB8"}, (33, 15), only=s.pick("^Head$"))
    s.decal(["k"], {"k": "14183C"}, (44, 18), only=s.pick("^Head$"))
    s.eye(35, 21.4, 4.1, iris="FF5CC8", pupil="141034")
    b = s.path([(9.4, 38.5, 26, 1), (9.8, 35, 27.4, 1), (9.4, 31.6, 26, 1)], "Head_brow", DARK)
    s.curl([(5, 44, 15.4, 1.3), (10, 48, 12, 1.1), (14, 48, 6, 1), (17, 44, 3, 0.8)], "Whisker", [DARK, "3A4690", PINK], joints=())
    s.curl([(3, 40, 24, 1.2), (6, 42, 30, 1), (10, 39, 35, 0.9), (13, 34, 35, 0.7)], "Whisker", [DARK, "3A4690", PINK], joints=())
    f = s.xy([(5, 20), (10, 21), (17, 16), (19, 11), (14, 13), (10, 12), (5, 14)], lambda x, y: -3 - (x - 5) * 0.5, 1.6, "B_fin", DARK, over=False)
    s.paint(f & s.pick("B_fin") & s.rim(f), HOT)
    s.mirror()
    chain(s, front, (), "B", "Spine1")
    k = {"C": (0.38, 0.66)}
    chain(s, rear, k["C"], "C", "SpineQ", fixed={"C_gate": 0.0})
    for i, nm in enumerate(s.g.names):
        m = re.match(r"SpineQ_(\d+)(.*)", nm)
        if m:
            s.g.names[i] = f"Spine1_{int(m.group(1)) + 1}{m.group(2)}"
    s.crumbs()


TWEAKS["Shortcut Eel"] = fish(shortcut_eel, (0, -48, -20), (21, 50, 46), 13000, res=95)


# ================================================================================================ 3 Infinity Nautilus
def scene(s, k, m, u, v, q, big):
    """one little world, painted upright into a chamber: u, v = -1 .. 1 across it, q = its half size in voxels"""
    p = 1 / q  # one voxel
    if k == "lava":
        s.paint(m, "7A1C2A")
        s.paint(m & (v > 0.35), "4A1230")
        s.paint(m & (v < 0.5 - np.abs(u + 0.1) * 1.5), "2E1622")
        s.paint(m & (np.abs(u + 0.1 + 0.18 * np.sin(v * 7)) < 1.6 * p) & (v < 0.5), "FF7A1E", glow=True)
        s.paint(m & (v < -0.62 + 0.1 * np.sin(u * 9)), "FF7A1E", glow=True)
        s.paint(m & (v < -0.62 - 2 * p + 0.1 * np.sin(u * 9)), "FFB43C")
        if big:
            for a, b in ((0.05, 0.75), (-0.35, 0.68), (0.45, 0.5)):
                s.paint(m & (np.abs(u - a) < p * 1.1) & (np.abs(v - b) < p * 1.1), "FFB43C")
    elif k == "ice":
        s.paint(m, "8ADCFF")
        s.paint(m & (v > 0.4), "5AB4F0")
        s.paint(m & (v < 0.55 - np.abs(u - 0.25) * 1.6), "D4F4FF")
        s.paint(m & (v < 0.30 - np.abs(u + 0.4) * 1.5), "B4E6FF")
        s.paint(m & (v < 0.55 - np.abs(u - 0.25) * 1.6) & (v > 0.12), "FFFFFF")
        s.paint(m & (v < -0.55), "FFFFFF")
    elif k == "jungle":
        s.paint(m, "9CE88C")
        s.paint(m & (v < 0.1 + 0.2 * np.sin(u * 5)), "3EB45C")
        s.paint(m & (np.abs(u - 0.1) < 1.6 * p) & (v < 0.3), "7A4A2A")
        s.paint(m & (((u - 0.1) / 0.75) ** 2 + ((v - 0.42) / 0.36) ** 2 < 1), "1F8A48")
        s.paint(m & (((u - 0.0) / 0.45) ** 2 + ((v - 0.52) / 0.2) ** 2 < 1), "58CC58")
        s.paint(m & (v < -0.5 + 0.12 * np.sin(u * 11)), "14683C")
        if big:
            for a, b in ((-0.45, -0.35), (0.5, -0.2)):
                s.paint(m & (np.abs(u - a) < p * 1.1) & (np.abs(v - b) < p * 1.1), "FF6CB0")
    elif k == "clouds":
        s.paint(m, "4AA4FF")
        s.paint(m & (v < -0.1), "86C8FF")
        for a, b, r in ((-0.35, -0.35, 0.42), (0.15, -0.25, 0.5), (0.6, -0.45, 0.36), (0.3, 0.55, 0.24), (0.0, 0.5, 0.18)):
            s.paint(m & (((u - a) / r) ** 2 + ((v - b) / (r * 0.7)) ** 2 < 1), "FFFFFF")
        s.paint(m & (v < -0.62), "D8ECFF")
    elif k == "desert":
        s.paint(m, "FFB85A")
        s.paint(m & (v > 0.45), "FF8A5A")
        s.paint(m & ((u - 0.35) ** 2 + (v - 0.4) ** 2 < 0.07), "FFF4B0")
        s.paint(m & (v < 0.25 - np.abs(u + 0.25) * 1.0) & (v > -0.5), "D87838")
        s.paint(m & (v < 0.25 - np.abs(u + 0.25) * 1.0) & (u > -0.25), "B45A30")
        s.paint(m & (v < -0.35 + 0.16 * np.sin(u * 4 + 1)), "FFE08A")
    elif k == "city":
        s.paint(m, "2A2468")
        s.paint(m & (v > 0.4), "1A1648")
        col = np.floor((u + 2) / (3 * p)).astype(int)
        top = np.array([0.5, -0.1, 0.25, 0.65, 0.05, 0.4, -0.2])[col % 7]
        m2 = m & (v < top)
        s.paint(m2, "141230")
        s.paint(m2 & (np.round((u + 2) / p) % 3 == 1) & (np.round((v + 2) / p) % 2 == 0), "FFE27A", glow=True)
        s.paint(m2 & (v < -0.7), "141230")


WORLDS = ["lava", "ice", "jungle", "clouds", "desert", "city"]


def infinity_nautilus(s):
    X, Y, Z = s.X, s.Y, s.Z
    VIO, DEEP, LITE, GOLD, SUN, DGOLD, PEARL, SHADE, INK = "5A3CC4", "3A2A8C", "8A6CF0", "FFC65A", "FFEBA8", "D08A34", "F4EEFF", "C8B8F0", "1E1446"
    cy, cz, R0, K, OFF, C0 = -8, 9, 44, 2.3, 10, 60.0
    r = np.maximum(np.hypot(Y - cy, Z - cz), 0.3)
    phi = (OFF - np.degrees(np.arctan2(Z - cz, Y - cy))) % 360
    u = np.log(R0 / r) / np.log(K) * 360
    n = np.floor((u - phi) / 360)
    A = phi + 360 * n  # how far along the spiral this place is
    ro = R0 * K ** (-A / 360)
    ri = ro / K
    f = (r - ri) / (ro - ri)
    ok = (n >= 0) & (A > 34 - 10 * f)
    hw = (3.4 + 0.30 * ro * 0.72) * np.clip(1 - np.abs(np.clip(f, 0.32, 1) * 1.47 - 0.47) ** 3.2, 0, 1) ** 0.42
    hw = np.minimum(hw, 13.4)
    rim = f > 0.84
    # ribs: from 80 degrees on, one every 46; closer together further in
    C1 = C0 + 47 * 6
    step = np.where(A < C1, 47.0, 40.0)
    base = np.where(A < C1, C0, C1)
    k = np.floor((A - base) / step)
    edge = np.minimum((A - base) % step, step - (A - base) % step) * math.pi / 180 * r
    rib = (A >= C0 - 2) & (edge < np.where(A < C1, 1.35, 0.8))
    core = A > C1 + 360
    wall = np.where(rim | rib, 0.6, -0.9)
    P = "Head_shell"
    sh = ok & (np.abs(X) <= hw + np.where(A < C0 - 2, 0.5, wall))
    sh &= ~((r > R0 * 1.01))
    s.put(sh, P, VIO)
    # the living room of the animal: violet with gold flames
    liv = sh & (A < C0)
    s.paint(liv & (f < 0.4), DEEP)
    s.paint(liv & (((A + 12 * np.sin(f * 7)) % 22) < 7) & (f > 0.25), GOLD)
    s.paint(liv & (((A + 12 * np.sin(f * 7)) % 22) < 2.5) & (f > 0.25), SUN)
    s.paint(liv & (A < 40 - 10 * f), SUN)
    # chambers
    ch = sh & (A >= C0 - 2) & ~core
    s.paint(ch, INK)
    for turn, num in ((0, 6), (1, 9)):
        for i in range(num):
            b0, st = ((C0, 47), (C1, 40))[turn]
            mid = b0 + st * (i + 0.5)
            R1 = R0 * K ** (-mid / 360)
            rm, q = R1 * (1 + 1 / K) / 2, R1 * (1 - 1 / K) / 2
            t = math.radians(OFF - mid)
            yc, zc = cy + rm * math.cos(t), cz + rm * math.sin(t)
            here = ch & (k == i) & ((A < C1) == (turn == 0)) & ~rim & ~rib
            scene(s, WORLDS[i % 6] if turn == 0 else WORLDS[(i + 3) % 6], here, -(Y - yc) / q, (Z - zc) / q, q, turn == 0)
    s.paint(ch & rib, GOLD)
    s.paint(sh & rim & (A >= C0 - 2), VIO)
    s.paint(sh & rim & (A >= C0 - 2) & (f < 0.90) & ~core, GOLD)
    s.paint(sh & (f > 0.9) & (A >= C0 - 2) & (A < 380) & ((A % 15.6) < 4) & (np.abs(X) < 5), LITE)
    # the smallest room holds a galaxy
    s.paint(sh & core, INK)
    a2 = np.arctan2(Z - cz, Y - cy)
    s.paint(sh & core & (((a2 / (2 * math.pi)) * 2 + r * 0.13) % 1 < 0.42), "8A6CF0")
    g0 = s.ell((0, cy, cz), (5.4, 2.6, 2.6), P, "FFFFFF", glow=True)
    # face (everything from here on sits 8 further back than its numbers)
    s.Y, s.lo = s.Y + 8, (s.lo[0] + 8, s.lo[1])
    Y = s.Y
    hd = s.loft([(20, 3, 9, 9, 10), (27, 3, 10.4, 11, 11.4), (33, 2.4, 10, 9.6, 10.6), (38, 1, 8, 7, 8), (41, 0, 5.6, 4.6, 5.4)], "Head", PEARL, p=2.5, over=False)
    hd = s.pick("^Head$")
    F = s.F.copy()
    s.paint(hd & (F < -0.35), SHADE)
    s.paint(hd & (np.abs(X) > 6) & (F < 0.1) & (F > -0.35) & ((Y + Z) % 5 < 1.2), "E0D2FA")
    # gold hood: a thick leather roof with a peak
    hood = s.loft([(16, 7, 9, 7, 3), (22, 7, 12, 8.6, 3), (29, 7, 12.6, 8.4, 2.6), (35, 6.4, 11.4, 6.2, 2), (41, 5.6, 8, 3.4, 1.6), (43, 5.2, 5, 1.8, 1.2)], "Head_hood", GOLD, p=2.4)
    s.paint(hood & (s.F > 0.78), "FFD988")
    s.paint(hood & (Z <= np.round(np.interp(Y, [17, 22, 29, 35, 41, 43], [4, 5, 5.4, 5.4, 5, 5]))), DGOLD)
    for y, z in ((23, 12), (28, 13), (33, 11)):
        s.decal(["##", "##"], {"#": VIO}, (y, z), only=s.pick("hood"))
    s.eye(32, 0, 4.6, iris="3CCCF0", pupil="1A1240", only=s.pick("^Head$"))
    ey = s.pick("^Eye$")
    s.paint(ey & (Z > 1.6), "B49CEC", flat=True)
    s.paint(ey & (Z > 0.6) & (Z <= 1.6), "5A3CA8", flat=True)
    s.line([(40, -4), (37, -5.4), (34, -5.6), (31, -4.6)], "7A5CC0", only=s.pick("^Head$"))
    s.decal(["pp", "pp"], {"p": "F0B8E8"}, (28, -5), only=s.pick("^Head$"))
    # tentacles, a fan of long pearls
    cols = [SHADE, PEARL, PEARL, PEARL, PEARL]
    TT = {1: [(3, 39, -3, 2.2), (4, 45, -4, 2), (5, 50, 0, 1.7), (4, 52, 5, 1.4), (2.4, 51, 8, 1.2)],
          3: [(6, 38, -4, 2.2), (11, 44, -7, 2), (15, 49, -6, 1.7), (17, 51, -1, 1.4), (15, 50, 2, 1)],
          5: [(3, 38, -6, 2.2), (5, 43, -12, 2), (6, 48, -17, 1.7), (7, 54, -18, 1.4), (7, 57, -14, 1)],
          7: [(7, 35, -6, 2.2), (11, 38, -13, 2), (14, 40, -20, 1.7), (17, 45, -23, 1.4), (18, 49, -21, 1)],
          9: [(4, 34, -7, 2.2), (5, 34, -15, 2), (6, 35, -22, 1.7), (8, 39, -27, 1.4), (9, 43, -27, 1)]}
    for i, p in TT.items():
        w = s.curl(p, f"Tentacle{i}", cols, joints=(0.5,), over=False)
        s.paint(w & (np.floor(s.T * 14) % 4 == 2), LITE if i % 4 == 1 else "A890F0")
        s.paint(w & (s.T > 0.9), GOLD)
    s.mirror({f"Tentacle{i}": f"Tentacle{i + 1}" for i in (1, 3, 5, 7, 9)})
    # the key between the two in front
    K_ = "Head_key"
    d = np.hypot(Y - 52, Z - 17)
    s.put((np.abs(X) <= 1) & (d <= 6) & (d > 2.6), K_, "FFE27A", glow=True)
    s.box((-1, 51, 0), (1, 53, 11), K_, "FFE27A", glow=True)
    s.box((-1, 54, 1), (1, 57, 2), K_, "FFE27A", glow=True)
    s.box((-1, 54, 5), (1, 56, 6), K_, "FFE27A", glow=True)
    s.box((-2, 50, 9), (2, 54, 10), K_, "FFFFFF")
    s.crumbs()


TWEAKS["Infinity Nautilus"] = fish(infinity_nautilus, (0, -39, -31), (21, 54, 35), 20000, res=90)


# ================================================================================================ 4 Sabertooth Sea Lion
def sabertooth(s):
    X, Y, Z = s.X, s.Y, s.Z
    GOLD, LITE, DARK, BROWN, CREAM, ICE, FROST, BLUE, INK = "E8A840", "FFCC6A", "B87428", "7A4620", "FBF4E4", "7CD4FA", "E4FAFF", "3E9CE0", "2A1810"
    pts = [(0, 10, 20, 9), (0, 9, 11, 11), (0, 5, 1, 12), (0, -5, -4, 11), (0, -16, -6, 8.6), (0, -26, -5, 5.8), (0, -33, -1, 3.8)]
    b = s.path(pts, "B", GOLD, p=2.2)
    bk, T = back_of(s, pts), s.T.copy()
    s.paint(b & (T > 0.66), DARK)
    s.paint(b & (T > 0.58) & (T <= 0.66) & ((np.floor(np.arctan2(X, bk) * 5)) % 2 == 0), DARK)
    s.paint(b & (T > 0.86), BROWN)
    s.paint(b & (bk < -0.4), "F6D898")
    s.paint(b & (bk > 0.70), "CC8A30")
    # snow lies on its shoulders and back
    sn = b & (bk > 0.52 + 0.12 * np.sin(X * 0.9) + 0.1 * np.sin(T * 40)) & (T > 0.42) & (T < 0.74)
    s.paint(sn, "FFFFFF")
    s.paint(sn & (bk < 0.66), "CFEaFA".upper())
    # tail flippers
    f = s.xy([(1, -30), (6, -33), (13, -40), (17, -47), (12, -47), (9, -50), (6, -45), (3, -44), (0, -36)], lambda x, y: -1 + (-30 - y) * 0.42, 2.6, "B_fin", BROWN, over=False)
    s.paint(f & ((X * 1.2 + Y * 0.6) % 4 < 1.2), DARK)
    s.paint(s.rim(f), "D89848")
    # front legs: strong, ending in wide paws like flippers
    a = s.path([(9.5, 7, 6, 5), (13, 9, -4, 4.4), (13.5, 12, -13, 3.6)], "B_arm", GOLD)
    s.paint(a & (X > 13) & (Z > -8), LITE)
    h = s.loft([(24, -15.6, 5, 1.6, 1.4), (20, -15, 7, 2.6, 2), (13, -14, 6, 3.6, 3), (8, -14, 3.6, 2.6, 3)]) if False else None
    p = s.ell((14.5, 17, -15.4), (6.6, 8.4, 2.6), "B_arm", DARK, p=2.6)
    s.paint(p & (Z > -15), GOLD)
    s.paint(p & (Z <= -16.6), BROWN)
    for x in (11, 15, 19):
        s.path([(x, 23, -14.4, 1.7), (x, 26.5, -16, 0.8)], "B_arm", FROST, over=False)
        s.paint(p & (np.abs(X - x - 2) <= 0.55 * s.h) & (Y > 18), BROWN)
    # the mane: two crowns of fur whose tips have frozen
    def tuft(ang, r0, L, y0, back, w, c0, c1):
        t = math.radians(ang)
        d = (math.sin(t), math.cos(t))
        m = s.path([(d[0] * r0, y0, 26 + d[1] * r0, w), (d[0] * (r0 + L * 0.5), y0 - back * 0.35, 26 + d[1] * (r0 + L * 0.5), w * 0.9), (d[0] * (r0 + L), y0 - back, 26 + d[1] * (r0 + L), 0.6)], over=False)
        m &= (s.g.id == 0)
        T = s.T
        s.put(m, "Head_mane", c0)
        s.paint(m & (T > 0.35) & (T <= 0.55 * s.h), c1)
        s.paint(m & (T >= 0.6), BLUE)
        s.paint(m & (T >= 0.68), ICE)
        s.paint(m & (T >= 0.84), FROST)
    for i in range(10):
        tuft(i * 20, 9, 17 if i % 2 == 0 else 14, 12, 9, 4.6, "C88230", GOLD)
    for i in range(9):
        tuft(10 + i * 20, 8, 12 if i % 2 else 9.5, 19, 4, 3.8, GOLD, LITE)
    s.ell((0, 10, 25), (15, 9, 16), "Head_mane", "B87428", over=False)
    # ears
    s.ell((8.5, 20, 37.4), (3.6, 2.2, 3.6), "Head", GOLD)
    s.ell((8.5, 21.8, 37.2), (2, 1.4, 2), "Head", "E89A80")
    # head: a broad cat face
    hd = s.loft([(12, 26, 9, 9, 9), (18, 27, 11.4, 11, 11), (24, 27, 11.4, 10.4, 11), (28, 26.6, 10, 8.4, 9.6), (30, 25, 7.6, 5.8, 8)], "Head", GOLD, p=2.6)
    s.paint(hd & (s.F > 0.55) & (np.abs(X) < 5.5) & (Y > 18), LITE)
    # muzzle
    mz = s.ell((3.4, 31, 21.6), (4.6, 5.4, 4), "Head", CREAM, p=2.4)
    s.ell((0, 30, 17.6), (4.2, 4, 2.8), "Head", CREAM)
    br = s.loft([(26, 28, 3.4, 4, 3), (34, 26, 3.4, 1.6, 3)], "Head", LITE, p=3)
    s.box((-3, 34, 25), (3, 36, 26), "Head", INK)
    s.box((-2, 34, 24), (2, 36, 24), "Head", INK)
    s.box((-2, 36, 26), (-1, 36, 26), "Head", "7A6A74")
    s.line([(0, 23), (0, 20)], INK, ax=1)
    s.line([(0, 19), (2, 18), (5, 18), (7, 20)], INK, ax=1)
    for x, z in ((3, 22), (5, 23), (5, 21)):
        s.decal(["k"], {"k": "B89A80"}, (x, z), ax=1)
    # saber teeth
    t = s.path([(4.8, 34, 18.4, 2.3), (5.4, 35.4, 11, 2), (5.6, 34, 5, 1.4), (5.4, 31.4, 1, 0.6)], "Teeth", "FFFCF0", p=2.4)
    s.paint(t & (s.D[..., 1] < -0.45), "E8DCB8")
    s.paint(t & (Z > 16), "E0C890")
    # eyes under a proud brow
    s.ball_eye((7, 27.4, 28.8), 4.9, (0.62, 0.78, 0.04), "Eye", "3EB4F4", BROWN, pupil="101020")
    s.path([(2.6, 32, 32.6, 1.3), (7, 31.6, 34.6, 1.5), (12.4, 27, 34.4, 1.3)], "Head", BROWN)
    for z0, z1 in ((22, 24), (20.6, 19)):
        s.path([(4, 30.4, z0 - 0.6, 0.5), (7, 32, z0, 0.5), (13, 34, (z0 + z1) / 2, 0.5), (18, 32, z1, 0.5)], "Whisker", "FFFFFF", over=False)
    s.mirror()
    # carved ice stone on its chest
    c = (0, 17.4, 6)
    r = np.abs(X) + np.abs(Z - c[2]) * 0.8
    o = (np.maximum(np.abs(X), np.abs(Z - c[2]) * 0.85) <= 5.4) & (r <= 7.4) & (Y >= 13) & (Y <= 20)
    s.put(o, "B_stone", "8C96B4")
    s.put(o & (r <= 5.6) & (Y <= 21), "B_stone", ICE)
    s.put((r <= 5.6) & (np.abs(Y - 21) <= 0.55 * s.h), "B_stone", ICE)
    s.decal(["  #  ", "  #  ", "## ##", "  #  ", "  #  "], {"#": ("E8FFFF", "glow")}, (-2 * s.h, 8.5), ax=1, only=s.pick("B_stone"))
    chain(s, pts, (0.45, 0.66, 0.84), fixed={"B_arm": 0.1, "B_stone": 0.1})
    s.crumbs()


TWEAKS["Sabertooth Sea Lion"] = fish(sabertooth, (0, -52, -19), (27, 40, 54), 13000, res=70)


# ================================================================================================ 5 Dragonskull King
def dragonskull_king(s):
    X, Y, Z = s.X, s.Y, s.Z
    BONE, LITE, SHADE, OLD, RED, CRIM, WINE, GOLD, SUN, MOSS, HOT, INK = "EADFC4", "FBF5E2", "C6B48C", "8A7350", "C23A2C", "E8604A", "7A1A24", "FFB82E", "FFE68A", "6E9A3A", "FF8E14", "24121A"
    # ---- the crab below: a broad armoured back
    cr = s.ell((0, -4, -7), (20, 15, 9), "Head_crab", WINE, p=2.4)
    s.paint(cr & (Z < -11), "A85A40")
    s.paint(cr & (Z > -8) & ((np.floor(np.hypot(X, Y + 4) / 4)) % 2 == 0), RED)
    # its face between the jaws
    fc = s.ell((0, 13, -1.6), (12, 10.4, 11), "Head_face", "E2553A", p=2.6)
    s.paint(fc & (Z > 5), CRIM)
    s.paint(fc & (Z < -5.4), "F7B07E")
    # ---- the skull: brow and cranium behind, a long snout lifted in front
    sk = s.loft([(-20, 24, 9, 7, 6), (-14, 25, 15, 12, 9), (-5, 26, 17.6, 14, 11), (3, 25, 16.6, 11.6, 9), (8, 23.4, 13, 9, 6), (15, 22.4, 11.4, 6.6, 5), (24, 22.4, 11.6, 5.4, 4.6), (30, 22.4, 10.4, 5, 4.4), (33, 22, 7, 3.4, 3.4)], "Head", BONE, p=2.7)
    F = s.F.copy()
    s.paint(sk & (F > 0.6), LITE)
    s.paint(sk & (F < -0.35), SHADE)
    s.paint(sk & (np.abs(X) < 1.2) & (F > 0.6) & (Y < 26), SHADE)
    # hollow under the snout
    s.cut(sk & (Y > 6) & (Y < 31) & (Z < 20) & (np.abs(X) < 8.6))
    # cheek bones reaching down to the hinge
    s.path([(15, 2, 20, 4), (17.4, -1, 11, 3.4), (16, 0, 2, 3), (14, 4, -8, 2.8)], "Head", SHADE)
    s.path([(16, 3, 21, 3.4), (18.6, 0, 12, 2.4)], "Head", BONE)
    # lower jaw: a bone horseshoe round the crab
    jaw = s.path([(15, 2, -9, 3.2), (15.4, 12, -14.4, 3), (13, 23, -16, 2.8), (6.8, 29, -16, 2.8), (0, 30.4, -16, 3)], "Head_jaw", BONE, p=2.6)
    s.paint(jaw & (Z < -17), SHADE)
    s.path([(0, 32, -17.4, 2.2), (0, 33, -21.4, 1)], "Head_jaw", SHADE)
    # brow ridges and eye holes full of fire
    s.path([(5, 9, 31, 2.6), (12, 7, 33.6, 3), (18.4, 0, 32, 2.6), (22, -7, 33, 1.2)], "Head", LITE)
    hole = ((X - 11.6) / 5.2) ** 2 + ((Z - 25) / 4.6) ** 2 <= 1
    front = s.outer(1, 1, s.pick("^Head$"))
    fr = np.arange(s.g.shape[1])[None, :, None] > front[:, None, :] - 6
    s.cut(hole & fr & s.pick("^Head$"))
    ok = front[:, None, :] <= s.cell(0, 12, 0)[1]
    hole = hole & ok
    deep = hole & (np.arange(s.g.shape[1])[None, :, None] <= front[:, None, :] - 5) & (np.arange(s.g.shape[1])[None, :, None] > front[:, None, :] - 9)
    s.put(deep & s.solid, "Head", INK)
    s.ell((11.6, 2.6, 24.6), (3.8, 4.6, 3.4), "Head_fire", HOT, glow=True, over=False)
    s.path([(11.6, 6, 26, 2.4), (13.4, 7, 30, 2), (12.4, 8, 35, 1.4), (14.4, 7.6, 40, 0.6)], "Head_fire", HOT, glow=True, over=False)
    s.path([(9.4, 8, 27, 1.6), (8.4, 10, 32, 1.2), (9.6, 10, 36, 0.6)], "Head_fire", HOT, glow=True, over=False)
    s.ell((11.6, 6.8, 24.4), (1.7, 1.8, 2.2), "Head_fire", "FFF0A0", flat=True)
    # nose holes
    s.cut(s.ell((3.6, 33, 24.4), (1.7, 5, 1.5)))
    s.put(s.ell((3.6, 29, 24.4), (2.2, 2, 2)) & s.solid, "Head", INK)
    # upper fangs, hanging from the rim, and the lower ones
    for x, y, L, w in ((9.8, 30, 9, 2.2), (11.8, 24, 4, 1.7), (12, 18, 8, 1.9), (12.6, 12.6, 5, 1.7)):
        t = s.path([(x, y, 19, w), (x, y + 0.6, 18.6 - L * 0.55, w * 0.8), (x, y, 18.6 - L, 0.5)], "Teeth", LITE, p=3)
        s.paint(t & (Z > 17), OLD)
    for x, y, L, w in ((11.4, 26.6, 7, 2.1), (14.8, 18, 6, 1.8)):
        t = s.path([(x, y, -14, w), (x, y + 0.6, -13.6 + L * 0.6, w * 0.8), (x, y, -12.6 + L, 0.5)], "Teeth", LITE, p=3)
        s.paint(t & (Z < -11.6), OLD)
    # horns
    def horn(p, P="Horns"):
        h = s.path(p, P, "B49A70", p=2.6)
        T = s.T
        s.paint(h & (T < 0.12), OLD)
        s.paint(h & (T > 0.35), "8E7048")
        s.paint(h & (T > 0.62), "5E442E")
        s.paint(h & (T > 0.84), "3A2820")
        s.paint(h & (np.floor(T * 22) % 4 == 0) & (T < 0.62), OLD)
    horn([(11, -8, 35, 5), (20, -12, 41, 4.4), (28, -13, 48, 3.5), (30, -10, 56, 2.4), (26, -6, 62, 0.8)])
    horn([(17, -6, 25, 4), (27, -9, 26, 3.2), (35, -7, 31, 2.2), (38, -3, 38, 0.8)])
    # moss in cracks
    hd = s.pick("^Head$")
    for p in ([(6, 30), (4, 27), (6, 24)], [(14, 34), (15, 30), (18, 28)]):
        s.line(p, OLD, ax=1, only=hd)
    top = s.pick("^Head$") & s.skin()
    z2 = s.top2d(s.pick("^Head$"))[:, :, None]
    for x, y, r in ((8, -10, 4.4), (4, 20, 2.6), (13, -2, 3), (2, -16, 4), (7, 12, 2)):
        m = top & (np.hypot(X - x, Y - y) < r + 0.8 * np.sin(X * 2 + Y * 3)) & (Z > z2 - 2)
        s.paint(m, MOSS)
    # ---- legs, three on a side
    def leg(n, p):
        w = s.path(p, p=2.8)
        w &= s.g.id == 0
        T = s.T
        s.put(w & (T <= 0.45), f"Leg{n}_0", WINE)
        s.put(w & (T > 0.45), f"Leg{n}_1", WINE)
        s.paint(w & (s.D[..., 2] > 0.1), RED)
        s.paint(w & (np.abs(T - 0.45) < 0.03), GOLD)
        s.paint(w & (T > 0.86), INK)
        k = smooth(p, 101)
        for t0, L in ((0.3, 5), (0.6, 5)):
            a = k[int(t0 * 100)]
            s.path([(a[0], a[1], a[2] + a[3] - 0.5, 1.6), (a[0] + 2.4, a[1], a[2] + a[3] + L, 0.5)], f"Leg{n}_{0 if t0 < 0.45 else 1}", "F0B080", over=False)
    leg(1, [(15, 2, -7, 4.6), (24, 1, 2, 4.6), (33, 0, -2, 4), (37, 0, -13, 3), (38, 0, -25, 1)])
    leg(3, [(15, -10, -7, 4.6), (25, -15, 3, 4.6), (34, -19, -2, 4), (38.6, -21, -13, 3), (40, -21, -25, 1)])
    # ---- two mighty claws in front
    w = s.path([(14, 10, -8, 4), (22, 19, -14, 4), (29, 24, -10, 4)], "Arm1_0", WINE, over=False, p=2.8)
    s.paint(w & (s.D[..., 2] > 0.3), RED)
    s.path([(28, 23.6, -11, 5), (29.4, 24.4, -8.4, 5)], "Arm1_1", GOLD, p=2.6)
    s.paint(s.pick("Arm1_1") & ((np.floor(np.arctan2(X - 29, Y - 24) * 3)) % 2 == 0), SUN)
    pm = s.ell((30, 26, 1), (7.4, 6, 8), "Arm1_1", RED, p=2.5)
    s.paint(pm & (X < 27), CRIM)
    s.paint(pm & (Z < -3), WINE)
    a = s.path([(33, 26, 6, 5), (38, 27, 13, 4.2), (36, 28, 21, 2.6), (31, 28, 25, 0.8)], "Arm1_1", RED, p=2.6)
    s.paint(a & (s.T > 0.55), "F0B080")
    s.paint(a & (s.T > 0.8), LITE)
    e = s.path([(26, 27, 6, 3.8), (23.6, 28.6, 12, 3), (26, 29, 18, 0.8)], "Arm1_1", CRIM, p=2.6)
    s.paint(e & (s.T > 0.6), LITE)
    for x, z in ((34, 14), (33.4, 18), (26.4, 12)):
        s.ell((x, 28, z), (1.4, 1.4, 1.2), "Arm1_1", LITE, over=False)
    for x, z in ((30, 3), (33, 1), (28, -1)):
        s.decal(["##", "##"], {"#": "F0B080"}, (x, z), ax=1, only=s.pick("Arm1_1"))
    s.mirror({"Leg1": "Leg2", "Leg3": "Leg4", "Arm1": "Arm2"})
    # the king's face
    f = s.pick("^Head_face$")
    for sd in (1, -1):
        s.eye(0, -0.8, 4.0, iris="FFB22E", pupil="1A0A10", front=True, x=5.4 * sd, only=f, bulge=2)
        s.path([(2 * sd, 24.6, 3.6, 1.1), (10 * sd, 22, 6, 1.1)], "Head_face", WINE)
    s.decal(["k           k", "kkwwkwwwkwwkk", " kkkkkkkkkkk "], {"k": (INK, "flat"), "w": ("FFFFFF", "flat")}, (-6, -8), ax=1, only=f)
    for x in range(-8, 9):
        h = {0: 6, 1: 4, 2: 1, 3: 0, 4: 0, 5: 2, 6: 5, 7: 3, 8: 0}[abs(x)]
        yy = 21 - abs(x) // 3
        s.box((x, yy - 3, 6.6), (x, yy, 9 + h), "Head_crown", GOLD)
    s.paint(s.pick("Head_crown") & (Z <= 9), "E08E1E")
    s.paint(s.pick("Head_crown") & (np.abs(Z - 10) <= 0.8 * s.h) & ((np.abs(X) < 1) | (np.abs(np.abs(X) - 6) < 1)), "3CD0F0", flat=True)
    # treasure between the horns: coins and one old sword
    rnd = np.random.RandomState(4)
    s.ell((0, -8, 38), (8, 7, 4), "Head_gold", GOLD, over=False)
    pile = s.pick("Head_gold")
    s.paint(pile & ((np.floor(X / 2) + np.floor(Y / 2) + np.round(Z)) % 3 == 0), "E08E1E")
    for x, y, z in ((7, -1, 38), (-8, -4, 38), (-5, 1, 37.4), (3, -3, 42), (-3, -12, 42)):
        s.disc((x, y, z), 1, 2.2, 1, "Head_gold", SUN)
        s.disc((x, y, z), 1, 1.2, 1, "Head_gold", GOLD)
    bl = s.path([(1, -7, 38, 1.6), (-3, -7, 57, 1.6)], "Head_sword", "D8E2F0", sq=(0.62, 1.6, 1), p=4, over=False)
    s.paint(bl & s.pick("Head_sword") & (s.D[..., 0] > 0.2), "9AA8C4")
    s.path([(-8, -7, 56.6, 1.2), (2, -7, 58.6, 1.2)], "Head_sword", GOLD)
    s.path([(-3, -7, 58, 1.1), (-4.2, -7, 64, 1.1)], "Head_sword", "7A3A2A")
    s.ell((-4.4, -7, 65.6), (1.9, 1.9, 1.9), "Head_sword", "FF4A5A")
    s.crumbs()


TWEAKS["Dragonskull King"] = fish(dragonskull_king, (0, -26, -27), (42, 36, 68), 20000, view="front", res=71)


# ================================================================================================ 6 Nine-Comet Fox Shark
def fox_shark(s):
    X, Y, Z = s.X, s.Y, s.Z
    FOX, DEEP, LITE, CREAM, SHADE, SOCK, SOCK2, ICE, INK = "FF7A35", "D8521E", "FFA45A", "FFF6E6", "F2D8BC", "3C2436", "5E3C54", "58D8FF", "1E1220"
    # nine comets for a tail
    root = (0, -13, 4)
    for i in range(9):
        a0, a1 = math.radians(-42 + i * 14.5), math.radians(-52 + i * 18.5)
        x = (0, 6, -6, 7, -7, 7, -7, 6, 0)[i]
        L = (34, 38, 41, 43, 44, 43, 41, 38, 34)[i]
        c = [(0, *root[1:], 2)]
        y, z = root[1:]
        for k in range(1, 7):
            a = a0 + (a1 - a0) * k / 6 + 0.16 * math.sin(k * 1.1)
            y -= math.cos(a) * L / 6
            z += math.sin(a) * L / 6
            c.append((x * min(1, k / 3.4), y, z, (0, 2.6, 3.2, 3.5, 3.3, 2.4, 0.6)[k]))
        m = s.path(c, p=2.3)
        m &= s.g.id == 0
        T, D = s.T, s.D
        s.put(m & (T <= 0.36), "T_0", FOX)
        s.put(m & (T > 0.36) & (T <= 0.70), "T_1", CREAM)
        s.put(m & (T > 0.70), "T_2", ICE, glow=True)
        s.paint(m & (T <= 0.40) & (D[..., 2] > 0.4), LITE)
        s.paint(m & (T <= 0.40) & (D[..., 2] < -0.5), DEEP)
        s.paint(m & (T > 0.36) & (T <= 0.40 + 0.05 * (np.floor(np.arctan2(D[..., 0], D[..., 2]) * 3) % 2)), LITE)
        s.paint(m & (T > 0.44) & (T <= 0.7) & (D[..., 2] < -0.4), SHADE)
        s.paint(m & (T > 0.62 + 0.04 * (np.floor(np.arctan2(D[..., 0], D[..., 2]) * 3) % 2)) & (T <= 0.7), "BDEFFF")
        s.paint(m & (T > 0.70) & (T < 0.80) & (np.abs(D[..., 2]) < 0.35), "E8FCFF", flat=True)
    # body
    b = s.loft([(33, 5, 7, 6.4, 5.6), (26, 5, 8.6, 7.8, 7), (16, 4, 8.6, 8.2, 7.8), (4, 3, 7.4, 7.2, 7), (-7, 3, 5.4, 5.4, 5.4), (-15, 4, 3.8, 3.8, 3.8), (-19, 4.4, 2.6, 2.6, 2.6)], "B", FOX, p=2.3)
    F = s.F.copy()
    jag = 0.10 * (np.floor(Y / 2) % 2)
    s.paint(b & (F > 0.72), DEEP)
    s.paint(b & (F > 0.28) & (F < 0.44) & (Y < 18), LITE)
    s.paint(b & (F < -0.22 - jag), SHADE)
    s.paint(b & (F < -0.36 - jag), CREAM)
    for i, y in enumerate((17, 14, 11)):
        s.line([(y, 6 - i), (y - 1.4, 3), (y, -i)], DEEP, only=s.pick("^B$"))
    # dorsal fin, back fins: dark like socks
    d = s.yz([(11, 9), (6, 17), (0, 24), (-4, 27), (-4, 22), (-3, 16), (-5, 9)], -1, 1, "B_fin", SOCK, over=False)
    s.cut(d & s.pick("B_fin") & (np.abs(X) > 0) & (s.edge2d(d, 0) | (Z > 20)))
    s.paint(d & s.pick("B_fin") & (Z < 13), DEEP)
    s.paint(d & s.pick("B_fin") & ((Y - Z * 0.5) % 4 < 1.2) & (Z > 13), SOCK2)
    w = s.xy([(6, 14), (12, 12), (19, 4), (25, -7), (25, -11), (18, -6), (12, -1), (6, 4)], lambda x, y: -1 - (x - 6) * 0.62, 2, "Fin_pectoral_L", FOX, over=False)
    s.paint(w & s.pick("pectoral") & (X > 10 + (Y % 3)), SOCK)
    s.paint(w & s.pick("pectoral") & (X > 12) & ((X + Y * 0.7) % 4 < 1.2), SOCK2)
    s.xy([(3, -6), (9, -11), (11, -16), (4, -13)], lambda x, y: -1 - (x - 3) * 0.7, 1, "B_fin", SOCK, over=False)
    # head
    hd = s.loft([(25, 5.4, 8.6, 8, 7), (30, 5.6, 9.2, 8.2, 6.8), (36, 5, 7.6, 6, 5.4), (41, 3.4, 4.8, 3.6, 3.8), (47, 2.2, 2.8, 2.2, 2.4), (50, 2, 1.6, 1.4, 1.4)], "Head", FOX, p=2.3)
    F = s.F.copy()
    line = np.interp(Y, [25, 31, 37, 43, 50], [3.4, 1.6, 2.6, 2, 1.4])
    s.paint(hd & (F > 0.74) & (Y < 40), DEEP)
    s.paint(hd & (Z < line), "FFFFFF")
    s.paint(hd & (Z < -1.4) & (Y < 34), CREAM)
    # cheek fur
    for z, L in ((2.4, 5), (-0.4, 5), (-2.8, 3)):
        s.path([(8.2, 29.6, z, 1.9), (9.2, 27 - L * 0.4, z - 0.6, 1.4), (9.4, 26 - L, z - 1.6, 0.6)], "Head", "FFFFFF", over=False)
    s.ell((0, 50.4, 2.6), (2, 1.7, 1.6), "Head", INK)
    s.line([(49, 0.6), (45, 0), (41, -0.6), (37, -0.4), (34.6, 1.4)], INK, only=s.pick("^Head$"))
    s.put((np.abs(Y - 42) <= 0.55 * s.h) & (Z <= -1) & (Z >= -3) & (np.abs(np.abs(X) - 4) <= 0.51 * s.h), "Teeth", "FFFFFF")
    s.eye(34, 6.4, 3.6, iris="FFC22E", pupil=INK, lid=0.34, only=s.pick("^Head$"))
    s.path([(7.8, 38.6, 7.4, 0.8), (9, 34, 9.6, 0.9), (9, 29.8, 9.8, 0.8)], "Head", SOCK)
    # ears: tall, dark tips, soft inside
    e = s.path([(5.8, 27, 9, 4.4), (6.6, 26, 15, 3.9), (7.6, 24.6, 22, 2.4), (8.2, 23, 28, 0.6)], "Head_ear", FOX, sq=(1, 1.35, 1), over=False)
    e &= s.pick("ear")
    s.cut(e & (s.D[..., 1] > 0.22) & (np.abs(s.D[..., 0]) < 0.55) & (Z < 22))
    e &= s.solid
    s.paint(e & (s.D[..., 1] > -0.1) & (np.abs(s.D[..., 0]) <= 0.55 * s.h) & (Z < 22), "FFDCC4")
    s.paint(e & (Z > 21), SOCK)
    s.mirror()
    # a small star on its brow
    s.decal(["  #  ", "  #  ", "## ##", "  #  ", "  #  "], {"#": ("FFF6B8", "flat")}, (-2, 39), ax=2, only=s.pick("^Head$"))
    s.decal(["#"], {"#": ("FFFFFF", "flat")}, (0, 37), ax=2, only=s.pick("^Head$"))
    s.seg([24, 9, -4], head="Head")
    for i in range(3):
        s.g.names = [f"Spine1_{3 + i}" + n[3:] if n.startswith(f"T_{i}") else n for n in s.g.names]
    s.crumbs()


TWEAKS["Nine-Comet Fox Shark"] = fish(fox_shark, (0, -58, -30), (27, 53, 48), 13000, res=93)


# ================================================================================================ 7 Day and Night Koi
def mirror_y(s, ren=None):
    """y > 0 to y < 0 (y = 0 is the middle layer)"""
    g = s.g
    j0 = int(2 - s.lo[0])
    for j in range(j0 + 1, g.shape[1]):
        k = 2 * j0 - j
        if k >= 0:
            for a in (g.id, g.col, g.tone, g.mat, g.flat):
                a[:, k] = a[:, j]


def day_and_night(s):
    X, Y, Z = s.X, s.Y, s.Z
    R0 = 28
    r, th = np.hypot(X, Z), np.arctan2(X, Z)
    q = r - R0
    ay = np.abs(Y)
    WHITE, GOLD, SUN, ORANGE, AMBER = "FFFBF0", "FFC040", "FFE98C", "FF9A3C", "E8781E"
    NIGHT, DEEP, SILVER, BLUE, MOON = "26307E", "161C54", "D4DEFA", "5470DC", "F4F6FF"
    Lx = [0, 2, 5, 10, 18, 29, 42, 53, 62, 67]
    H = [2.4, 4, 6, 7.8, 9.2, 9, 7, 4.6, 3.2, 2.8]
    W = [2.4, 3.8, 5.4, 6.8, 7.6, 7.2, 5.2, 3.2, 2, 1.4]
    for who, t0 in (("Day", math.radians(52)), ("Night", math.radians(232))):
        day = who == "Day"
        l = ((t0 - th) % (2 * math.pi)) * R0
        h, w = np.interp(l, Lx, H), np.interp(l, Lx, W)
        fin = who + "_fin"
        # ---- fins first: rays of the sun, sickles of the moon
        sail = np.zeros(s.g.shape, bool)
        if day:
            for c, L, hw in ((17, 11, 4), (24, 14, 4.2), (31, 13, 4), (37.4, 10, 3.4), (43, 7, 2.8)):
                k = (q - h * 0.7) / L
                sail |= (k > 0) & (k < 1) & (np.abs(l - c - k * 5) < hw * (1 - k)) & (ay <= 0)
        else:
            for c, L, hw in ((26, 17, 0),):
                d0 = np.hypot(l - 31, q - 4)
                d1 = np.hypot(l - 41, q - 3)
                sail |= (d0 < 17) & (d1 > 14) & (q > h * 0.6) & (l < 44) & (ay <= 0)
                sail |= (np.hypot(l - 49, q - 4) < 8) & (np.hypot(l - 54, q - 3.4) > 6.4) & (q > h * 0.6) & (l < 56) & (ay <= 0)
        s.put(sail, fin, GOLD if day else BLUE, over=False)
        # tail
        u = l - 61
        if day:
            tail = np.zeros(s.g.shape, bool)
            for a, L, hw in ((0, 21, 3.4), (24, 24, 3.8), (-24, 24, 3.8), (48, 21, 3.4), (-48, 19, 3.2)):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                p1, p2 = u * ca + q * sa, -u * sa + q * ca
                tail |= (p1 > 0) & (p1 < L) & (np.abs(p2) < np.maximum(hw * np.minimum(1, (L - p1) / (L * 0.55)), 0.5))
        else:
            tail = (np.hypot(u - 6, q) < 15) & (np.hypot(u - 14, q) > 12.6) & (u > -3)
            tail |= (np.abs(q) < 3.4) & (u > -4) & (u < 5)
        tail &= (ay <= 1) & (l < 87)
        tail &= (ay <= 0) | (u < 12)
        s.put(tail, fin, GOLD if day else BLUE, over=False)
        # side fin, lying on the flank
        off = np.interp(l, Lx, W)
        if day:
            sd = np.zeros(s.g.shape, bool)
            for a, L, hw in ((-20, 13, 2.2), (-46, 17, 2.4), (-72, 16, 2.4), (-98, 12, 2.2)):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                p1, p2 = (l - 18) * ca + (q + 2) * sa, -(l - 18) * sa + (q + 2) * ca
                sd |= (p1 > -1) & (p1 < L) & (np.abs(p2) < np.maximum(hw * np.minimum(1, (L - p1) / (L * 0.6)), 0.5))
        else:
            sd = (np.hypot(l - 23, q + 6) < 11) & (np.hypot(l - 30, q + 5) > 9.4) & (q < 2)
        lean = np.round(7.6 + np.clip(-(q + 2), 0, 16) * 0.16)
        sd &= (ay >= lean) & (ay <= lean + 1)
        s.put(sd, fin, GOLD if day else BLUE)
        # colours of the fins
        fm = s.pick("^" + fin)
        rim_ = np.zeros(s.g.shape, bool)
        for part in (sail | tail, sd):
            e = s.edge2d(part & fm, 1) if part is not sd else s.rim(part & fm, 1)
            rim_ |= e
        if day:
            s.paint(fm & (((l + np.abs(q)) % 5) < 1.6), ORANGE)
            s.paint(rim_, SUN)
        else:
            s.paint(fm & (((l + np.abs(q)) % 5) < 1.6), "3A4CB4")
            s.paint(rim_, SILVER)
        # ---- body
        b = (ay / w) ** 2.3 + (np.abs(q) / h) ** 2.3 <= 1
        b &= (l >= 0) & (l <= 67)
        s.put(b, who, WHITE if day else NIGHT)
        v = q / h
        row = np.floor(l / 4)
        sc = b & (l > 17) & (l < 56) & ((((l % 4) - 2) ** 2 / 4 + 0) < 0.0)
        a2 = np.floor((q + 30 + 1.5 * (row % 2)) / 3)
        edge = (l % 4 < 1) | ((q + 30 + 1.5 * (row % 2)) % 3 < 0.0)
        if day:
            s.paint(b & (v < -0.45), "FFE9C4")
            pat = (np.hypot((l - 24) / 6.4, (v - 0.8) / 0.7) < 1) | (np.hypot((l - 43) / 6.5, (v - 0.75) / 0.85) < 1) | (np.hypot((l - 59) / 3.6, (v - 0.4) / 0.9) < 1) | (np.hypot((l - 33.6) / 3, (v - 0.0) / 0.3) < 1)
            s.paint(b & pat, ORANGE)
            s.paint(b & pat & edge & (l > 16), GOLD)
            s.paint(b & ~pat & edge & (l > 17) & (v > -0.45), "FFDF9A")
            s.paint(b & ~pat & (l > 17) & (v > 0.5), "FFF0C0")
        else:
            s.paint(b & (v > 0.62), DEEP)
            s.paint(b & (v < -0.38), "8FA2E8")
            s.paint(b & (v < -0.55), SILVER)
            pat = (np.hypot((l - 30) / 8, (v - 0.55) / 0.55) < 1) | (np.hypot((l - 46) / 5.4, (v - 0.35) / 0.8) < 1)
            s.paint(b & pat, "3C4EB8")
            s.paint(b & edge & (l > 17) & (v > -0.38), "34429C")
            rnd = np.random.RandomState(5)
            for k in range(34):
                a, c = 18 + rnd.rand() * 44, -0.3 + rnd.rand() * 1.1
                x0, z0 = [(R0 + c * np.interp(a, Lx, H)) * f for f in (math.sin(t0 - a / R0), math.cos(t0 - a / R0))]
                s.paint(b & (np.abs(X - round(x0)) <= 0.55 * s.h) & (np.abs(Z - round(z0)) <= 0.55 * s.h), "FFFFFF" if k % 3 else SUN, flat=True)
        # head: cheek line, mouth, barbels
        s.paint(b & (np.abs(l - 15.6 + (v ** 2) * 3) < 0.8) & (np.abs(v) < 0.85), AMBER if day else BLUE)
        s.paint(b & (l < 15) & (v > 0.4), GOLD if day else DEEP)
        s.paint(b & (l < 1.6), "FFB8A0" if day else "A8B8F0")
        s.paint(b & (np.abs(q + 1.4) < 0.7) & (l < 5.5), "B0481E" if day else "0E1238")
        for a in ([(3, -3, 4), (4.4, -7, 5.6), (8.4, -10, 6.4), (13, -10.6, 6.4)],):
            p3 = [((R0 + d) * math.sin(t0 - c / R0), y, (R0 + d) * math.cos(t0 - c / R0), 0.7) for c, d, y in a]
            s.path(p3, who, SUN if day else SILVER, over=False)
        # eye
        le, qe = 8.6, 1.6
        x0, z0 = (R0 + qe) * math.sin(t0 - le / R0), (R0 + qe) * math.cos(t0 - le / R0)
        s.eye(0, z0, 3.7, iris="FF9A2E" if day else "9CC8FF", pupil="1A1020", front=True, x=x0, only=s.pick("^" + who + "$"), bulge=2, boss=4)
        # each wears the mark of the other
        lm, qm = 13.4, 6
        x0, z0 = (R0 + qm) * math.sin(t0 - lm / R0), (R0 + qm) * math.cos(t0 - lm / R0)
        d = np.hypot(X - x0, Z - z0)
        if day:
            mk = (d < 3.3) & ~(np.hypot(X - x0 + 1.6, Z - z0 - 0.6) < 2.5)
        else:
            mk = (d < 1.9) | ((d < 3.8) & (np.abs(np.arctan2(X - x0, Z - z0) / math.pi * 4 % 1 - 0.5) > 0.32))
        s.paint(b & mk & (ay > 1), "2A38A0" if day else GOLD, flat=True)
    # the ball between them: half sun, half moon
    d = math.radians(52)
    side = X * math.sin(d) + Z * math.cos(d)
    al = np.arctan2(X, Z)
    ray = (r < 9 + 5 * (1 - np.abs(((al / (2 * math.pi) * 12) % 1) - 0.5) * 2)) & (ay <= 1) & (side > 0.5)
    s.put(ray, "Head", ORANGE)
    halo = (r > 10) & (r < 12) & (ay <= 0) & (side < -0.5)
    o = s.ell((0, 0, 0), 8.6, "Head", SUN)
    s.paint(o & (side <= 0), "C4D0F4")
    s.paint(o & (side <= 0) & (np.hypot(X + 2, Z + 1) > 6), MOON)
    for x, z, k in ((-3, -3, 1.8), (-5.4, 0.6, 1.2), (0.6, -5.4, 1.3)):
        s.paint(o & (side <= -1) & (np.hypot(X - x, Z - z) < k), "93A4DC")
    s.paint(o & (side > 0) & (r < 6), "FFD04A", glow=True)
    s.paint(o & (np.abs(side) <= 0.55 * s.h), WHITE)
    mirror_y(s)
    s.crumbs()


TWEAKS["Day and Night Koi"] = fish(day_and_night, (0, -13, -46), (46, 13, 46), 20000, view="front")


# ================================================================================================ 8 Rollercoaster Eel
def rollercoaster_eel(s):
    X, Y, Z = s.X, s.Y, s.Z
    PINK, LITE, DARK, BELLY, RAIL, TIE, TEAL, AQUA, INK, WHITE = "FF4F9A", "FF8ABE", "D42E7C", "FFD4E6", "FFD23F", "FFF4C0", "26B4C8", "8CF0F0", "3A1230", "FFFFFF"
    # ---- the head first (it is the same on both sides), wide open with joy
    hd = s.loft([(29, 7, 5, 5, 5), (32, 9, 7.4, 7, 7), (37, 11, 9.4, 9, 7), (42, 11.6, 9.6, 8, 5), (47, 11.6, 8.4, 5.4, 3.6), (50, 11.4, 6, 3.2, 2.6)], "Head", PINK, p=2.5)
    F = s.F.copy()
    s.paint(hd & (F > 0.66), DARK)
    s.paint(hd & (F < -0.2) & (Y > 40), LITE)
    s.cut(hd & (Y > 37) & (Z < 9.4))
    jw = s.loft([(49, -1.4, 5, 2, 2.4), (45, -0.6, 7.4, 2.4, 3), (39, 1.4, 8.4, 3, 4), (34, 4, 7.4, 4, 5), (31, 5, 5.4, 3, 4)], "Head", BELLY, p=2.5, over=False)
    s.box((-9, 36, 0), (9, 38, 10), "Head", "8A1440", over=False)
    top = jw & (s.F > 0.2) & (Y > 38)
    s.paint(top, "8A1440")
    s.ell((0, 42, 2), (4.4, 5, 2), "Head", "FF7A9A", over=False)
    s.put((np.abs(Z - 8.6) <= 0.7) & (Y > 40) & hd, "Teeth", WHITE)
    s.eye(38.6, 14.6, 4, iris="3A78FF", pupil="1A1028", only=s.pick("^Head$"))
    # goggles: a turquoise ring round each eye and a strap
    ey = s.pick("^Eye")
    lo = np.hypot(Y - 38.6, Z - 14.6)
    o = s.outer(1, 0)
    ox = (o - s.mid)[:, :][None]
    s.put((lo > 4.6) & (lo <= 6.3) & (X <= 10.6) & (X >= 7), "Head_goggles", TEAL)
    s.put((lo > 4.6) & (lo <= 5.6) & (X <= 11.6) & (X > 10.4), "Head_goggles", AQUA)
    st = nd.binary_dilation(s.pick("^Head$")) & ~s.solid & (np.abs(Z - 14.6 - (38.6 - Y) * 0.1) <= 1.1) & (Y < 34)
    s.put(st, "Head_goggles", "1E7A90")
    s.put(nd.binary_dilation(s.pick("^Head$")) & ~s.solid & (np.abs(Y - 40) <= 1.1) & (Z > 16), "Head_goggles", TEAL)
    # hair blown back by the wind: three little fins
    for i, (x, z) in enumerate(((0, 20), (4, 19), (0, 16))):
        s.path([(x, 35 - i * 2, z - 1, 2), (x + 0.6, 29 - i * 2, z + 2, 1.7), (x + 1, 22 - i, z + 2 + i, 0.6)], "Head_crest", RAIL if i != 1 else "FFA83A", over=False)
    s.mirror()
    # ---- the body is the ride
    R, cz, xo, h = 21, 17, 5.6, s.h
    pts = [(0, 31, 6, 5), (2.6, 26, 0, 4.8), (5, 18, -3.6, 4.6), (xo, 9, -4.4, 4.3)]
    N = 12
    for k in range(N + 1):
        a = 2 * math.pi * k / N
        pts.append((xo - 2 * xo * k / N, -R * math.sin(a), cz - R * math.cos(a), 4.2))
    pts += [(-5, -9, -3.6, 4.2), (-4, -19, 2, 4.2), (-2.6, -27, 6, 4), (-1.2, -34, 1, 3.6), (0, -40, -6, 3), (0, -46, -9, 2.2)]
    q = smooth(pts, 1200)
    c = np.stack([X, Y, Z], -1).reshape(-1, 3)
    near = np.zeros(s.g.shape, bool)
    d, ix = cKDTree(q[:, :3]).query(c, distance_upper_bound=16)
    ix = np.minimum(ix, len(q) - 1).reshape(s.g.shape)
    d = d.reshape(s.g.shape)
    tan = np.gradient(q[:, :3], axis=0)
    ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q[:, :3], axis=0), axis=1))])
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    bn = np.stack([np.zeros(len(q)), tan[:, 2], -tan[:, 1]], 1)
    bn /= np.linalg.norm(bn, axis=1)[:, None]
    v = c.reshape(*s.g.shape, 3) - q[ix, :3]
    up = (v * bn[ix]).sum(-1)
    lat = np.sqrt(np.maximum((v ** 2).sum(-1) - up ** 2 - (v * tan[ix]).sum(-1) ** 2, 0))
    L = ln[ix]
    rad = q[ix, 3]
    b = (d <= rad) & (s.g.id == 0) & (Y < 34)
    s.put(b, "B", PINK)
    s.paint(b & (up < -0.3 * rad), LITE)
    s.paint(b & (up < -0.55 * rad), BELLY)
    s.paint(b & (up > 0.62 * rad), DARK)
    ok = (d < 12) & (L > 9) & (L < ln[-1] - 9)
    tie = ok & (up > 0.6 * rad) & (up <= rad + 1.2) & (lat <= 3.9) & (L % 6.5 < 2)
    s.put(tie, "B", TIE, over=False)
    rail = ok & (up > rad + 0.9) & (up <= rad + 2.4) & (lat > 2) & (lat <= 3.6)
    s.put(rail, "B", RAIL, over=False)
    # tail fin
    for a, LL in ((160, 14), (200, 14), (250, 9), (110, 9)):
        dy, dz = math.cos(math.radians(a)), math.sin(math.radians(a))
        f = s.path([(0, -45, -9, 2.4), (0, -45 + dy * LL * 0.6, -9 + dz * LL * 0.6, 3), (0, -45 + dy * LL, -9 + dz * LL, 0.8)], sq=(2.6, 1, 1)) & (s.g.id == 0)
        s.put(f, "B_fin", LITE)
        s.paint(f & (s.T > 0.7), RAIL)
    # the little train, half way round
    def car(k0, col, fc, fl, first=False):
        i = int(np.argmin(np.abs(ln - k0)))
        o, t, n = q[i, :3], tan[i], bn[i]
        w = np.stack([X - o[0], Y - o[1], Z - o[2]], -1)
        a, h = w @ t, w @ n - q[i, 3] - 2
        x = X - o[0]
        P = "B_train"
        body = (np.abs(a) <= 3.6) & (h > 0) & (h <= 4.6) & (np.abs(x) <= 3.7)
        s.put(body, P, col)
        s.paint(body & (h <= 1.4), "157A94")
        s.paint(body & (h > 3.4), AQUA)
        s.put(body & (np.abs(a) <= 2.2) & (np.abs(x) <= 2.3) & (h > 2.4), P, INK)
        if first:
            nose = (((a + 3.6) / 3) ** 2 + ((h - 2.2) / 2.4) ** 2 + (x / 3.4) ** 2 <= 1) & (a < -3.4)
            s.put(nose, P, RAIL)
        fish_ = (a / 2.6) ** 2 + ((h - 6) / 2.7) ** 2 + (x / 2.5) ** 2 <= 1
        s.put(fish_, P, fc)
        s.paint(fish_ & (a < -0.6) & (h < 5.6), "FFFFFF" if fc != "FFFFFF" else "FFD0E0")
        s.put((np.abs(a + 0.9) < 0.75) & (np.abs(h - 6.7) < 0.75) & (np.abs(x) >= 1.6) & (np.abs(x) <= 2.8), P, INK, flat=True)
        # fins in the air
        s.put((np.abs(np.abs(x) - 2.7 - (h - 6) * 0.3) < 0.8) & (h > 6.4) & (h < 10.2) & (np.abs(a - 0.6) < 0.9), P, fl)
        s.put((np.abs(x) <= 0.55 * s.h) & (h > 8) & (h < 10) & (np.abs(a - 0.4) < 1.3), P, fl)
    loop0 = ln[np.argmin(np.abs(q[:, 1]) + np.abs(q[:, 2] + 4) + np.abs(q[:, 0] - xo) * 2)]
    C = 2 * math.pi * R
    for f, col, fc, fl, first in ((0.24, TEAL, "FFA02E", "FFD88A", True), (0.375, "E8506A", "FFE24A", "FFFFFF", False), (0.51, "FFFFFF", "A06CFF", "E0C8FF", False)):
        car(loop0 + C * f, col, fc, fl, first)
    # striped posts
    for y, x in ((22, 4), (7, 6.4), (-8, -6), (-26, -2.8), (-37, -0.6)):
        o = s.outer(-1, 2, s.pick("^B$"))
        i = s.cell(x, y, 0)
        z = (o[i[0], i[1]] - 2) * h + s.lo[1]
        m = s.box((round(x) - 1.3, y - 1.3, -21), (round(x) + 1.3, y + 1.3, z), "B_post", WHITE, over=False)
        m &= s.pick("B_post")
        s.paint(m & ((Z + 40) % 6 < 3), "3C7CE8")
        s.box((round(x) - 3, y - 3, -22), (round(x) + 3, y + 3, -21), "B_post", RAIL, over=False)
    chain(s, pts, (0.10, 0.22, 0.34, 0.46, 0.58, 0.71, 0.85))
    s.crumbs()


TWEAKS["Rollercoaster Eel"] = fish(rollercoaster_eel, (0, -61, -24), (14, 52, 44), 13000, res=94)


# ================================================================================================ 9 Under-the-Bed Monster
def fur(s, pts, piece, joints, cols, n=5, deep=0.13, over=False, piece_of=None):
    """a shaggy limb: tufts that lie along it, darker between them"""
    s.path([(x, y, z, r * 1.12) for x, y, z, r in pts])
    T, D, R = s.T.copy(), s.D.copy(), s.R.copy()
    ang = np.arctan2(D[..., 0], D[..., 2] + 0.35 * D[..., 1])
    ln = np.linalg.norm(np.diff(np.asarray(pts)[:, :3], axis=0), axis=1).sum()
    row = T * ln / 7.0
    k = np.floor(row)
    t = np.abs(((ang / (2 * math.pi) * n + 0.5 * (k % 2)) % 1) - 0.5) * 2  # 0 .. 1 across a tuft
    ph = row % 1
    m = R <= 1 - deep * np.clip(t * 0.9 - (1 - ph) * 0.5, 0, 1) - deep * 0.4 * (1 - ph)
    if not over:
        m &= s.g.id == 0
    seg = sum(((T > j).astype(int) for j in joints), np.zeros(s.g.shape, int))
    for i in range(len(joints) + 1):
        s.put(m & (seg == i), f"{piece}_{i}" if joints or piece_of is None else piece_of, cols[1])
    s.paint(m & (ph > 0.62) & (t < 0.62), cols[2])
    s.paint(m & (ph < 0.26 + 0.2 * t), cols[0])
    return m, T, D


def moon(s, x, y, z, r, piece, col, ax=1, turn=0.6):
    """a crescent moon, three voxels thick"""
    u, v = (s.X - x, s.Z - z)
    m = (np.hypot(u, v) <= r) & (np.hypot(u - r * math.cos(turn) * 0.62, v - r * math.sin(turn) * 0.62) > r * 0.72) & (np.abs(s.Y - y) <= 1.6)
    return s.put(m, piece, col)


def bed_monster(s):
    X, Y, Z = s.X, s.Y, s.Z
    WOOD, WLIT, WDRK, GOLD, SUN = "9A5E38", "C08250", "5E3424", "FFC850", "FFE07A"
    VIO, VLIT, VDRK, NIGHT, PINK, INK, WHITE = "6A50CC", "9680F0", "44309C", "1C1440", "F3A6D0", "1A1028", "FFFFFF"
    B = "Head_bed"
    # ---- the monster under it
    m = ((np.abs(X) / 18.6) ** 3 + (np.abs(Y - 1) / 15) ** 3 + (np.abs(Z + 11) / 12.4) ** 3) <= 1
    s.put(m, "Head", VIO)
    # shaggy: rows of hanging tufts
    a = np.arctan2(X, Y - 1)
    row = np.floor((Z + 40) / 6)
    t = np.abs(((a / (2 * math.pi) * 24 + 0.5 * (row % 2)) % 1) - 0.5) * 2
    ph = ((Z + 40) / 6) % 1
    s.paint(m & (ph > 0.6 - 0.3 * t), VDRK)
    s.paint(m & (ph < 0.3) & (t <= 0.55 * s.h), VLIT)
    hem = (((np.abs(X) / 20) ** 3 + (np.abs(Y - 1) / 16.4) ** 3) <= 1) & (Z <= -15) & (Z >= -24 + 5 * t)
    s.put(hem, "Head", VDRK, over=False)
    s.paint(hem & (Z <= -22 + 5 * t), VIO)
    # ---- the bed
    s.box((-20, -20, 0), (20, 20, 5), B, WOOD)
    fr = s.box((-20, -20, 0), (20, 20, 5))
    s.paint(fr & (np.abs(Z - (5)) <= 0.51 * s.h), WLIT)
    s.paint(fr & (np.abs(Z - (0)) <= 0.51 * s.h), WDRK)
    s.paint(fr & (np.abs(Z - 2) <= 0.51 * s.h), WDRK)
    for px, py, z1 in ((20, 20, 21), (20, -20, 36)):
        p = s.box((px - 2, py - 2, -24), (px + 2, py + 2, z1), B, WOOD)
        s.paint(p & (np.abs(X - px) < 1), WLIT)
        for z in (-23, 2, z1 - 1):
            s.box((px - 3, py - 3, z - 1), (px + 3, py + 3, z + 1), B, WLIT)
            s.paint(s.box((px - 3, py - 3, z - 1), (px + 3, py + 3, z - 1)), WDRK)
        mm = moon(s, px + 0.4, py, z1 + 7, 6.4, B, GOLD, turn=0.6)
        s.box((px - 1, py - 1, z1), (px + 1, py + 1, z1 + 2), B, WDRK)
    # head board with an arch and a carved moon; low foot board
    hb = (np.abs(X) <= 18) & (np.abs(Y + 20) <= 1) & (Z > 5) & (Z <= 27 + 9 * np.sqrt(np.clip(1 - (X / 18.5) ** 2, 0, 1)))
    s.put(hb, B, WOOD)
    s.paint(hb & (np.round(X) % 6 == 0), WDRK)
    e = s.edge2d(hb, 1, 2)
    s.put(nd.binary_dilation(e & hb, np.ones((1, 3, 1))) & (Z > 26), B, WLIT)
    fb = (np.abs(X) <= 18) & (np.abs(Y - 20) <= 1) & (Z > 5) & (Z <= 9 + 3 * np.sqrt(np.clip(1 - (X / 18.5) ** 2, 0, 1)))
    s.put(fb, B, WOOD)
    s.paint(fb & s.edge2d(fb, 1, 1), WLIT)
    d = np.hypot(X, Z - 27)
    dm = np.hypot(X - 3, Z - 28.4)
    s.put((d <= 6) & (dm > 4.8) & (np.abs(Y + 18.6) <= 0.55 * s.h), B, GOLD)
    for x, z in ((3, 29), (-10, 26), (10, 24), (12, 30), (-12, 31)):
        s.put((np.abs(X - x) + np.abs(Z - z) <= 1) & (np.abs(Y + 18.6) <= 0.55 * s.h), B, SUN)
    # mattress and the fat quilt
    s.box((-17, -18, 6), (17, 18, 9), B, "F4ECFA")
    puff = 1.4 * (np.abs(np.sin((X + 21) * math.pi / 7)) * np.abs(np.sin((Y + 21) * math.pi / 7))) ** 0.6
    puff = np.where((((X + 35) % 7) < 1) | (((Y + 21) % 7) < 1), 0, 1.0)
    top = 13.2 + puff - 3.2 * np.clip((np.abs(X) - 14) / 6, 0, 1) ** 2 - 2 * np.clip((Y - 14) / 5, 0, 1) ** 2
    qz = (np.abs(X) <= 18) & (Y >= -8) & (Y <= 18) & (Z >= 6) & (Z <= top)
    s.put(qz, B, "F3A6D0")
    side = (np.abs(X) >= 18) & (np.abs(X) <= 19.5) & (Y >= -8) & (Y <= 17) & (Z >= 1 + 2 * np.abs(np.sin(Y * 0.45))) & (Z <= 11)
    s.put(side, B, "F3A6D0")
    qz |= side
    u = np.where(np.abs(X) > 18, 18 + (12 - Z), np.abs(X)) * np.sign(X + 0.01)
    cu, cv = np.floor((u + 35) / 7).astype(int), np.floor((Y + 21) / 7).astype(int)
    pal = ["F07AB4", "FFD873", "7AD4E0", "B49AF6", "FFF0DC", "FF9A7A", "8CDC9A"]
    n = (cu * 3 + cv * 5) % 7
    for i, c in enumerate(pal):
        s.paint(qz & (n == i), c)
    s.paint(qz & (n % 3 == 0) & (((u + 35) % 7 - 3.7) ** 2 + ((Y + 21) % 7 - 3.7) ** 2 < 2.4), WHITE)
    s.paint(qz & (((u + 35) % 7 < 1) | ((Y + 21) % 7 < 1)), "7A58B0")
    # turned down sheet and the pillow
    s.put((np.abs(X) <= 18) & (np.abs(Y + 9) <= 2) & (Z >= 10) & (Z <= 15), B, WHITE)
    s.paint((np.abs(X) <= 18) & (np.abs(Y + 9) <= 2) & (np.abs(Z - (12)) <= 0.51 * s.h), "D8CCF0")
    pl = ((np.abs(X) / 13) ** 3.4 + (np.abs(Y + 14.4) / 4) ** 2.4 + (np.abs(Z - 16) / 6) ** 2.6) <= 1
    s.put(pl, B, "FFF6E8", over=False)
    pl &= s.pick(B) & (Y > -19) & (Z > 9)
    s.paint(pl & (np.abs(X) > 10.4), "E0D0F0")
    # night lamp: a glowing mushroom of light (one corner), a teddy fish (the other)
    L = "Head_lamp"
    x, y = -12, 4
    s.disc((x, y, 15), 2, 3, 2, L, WDRK)
    s.disc((x, y, 18), 2, 1.2, 6, L, GOLD)
    sh = (np.hypot(X - x, Y - y) <= 6.4 - (Z - 21) * 0.44) & (Z >= 21) & (Z <= 29)
    s.put(sh, L, "FFE27A", glow=True)
    s.paint(sh & ((np.abs(Z - (21)) <= 0.51 * s.h) | (np.abs(Z - (29)) <= 0.51 * s.h)), GOLD)
    s.disc((x, y, 30), 2, 1, 2, L, GOLD)
    T_ = "Head_teddy"
    x, y = 9, 5
    b = s.ell((x, y, 19.8), (5.4, 6.6, 6.8), T_, "7CC8F0", over=False)
    s.paint(b & (Z < 19) & (Y > y), "E8F8FF")
    s.ell((x + 4, y, 26), (2.2, 1.6, 2.2), T_, "58A8E0")
    s.ell((x - 4, y, 26), (2.2, 1.6, 2.2), T_, "58A8E0")
    s.ell((x, y + 6, 19.4), (2.6, 1.6, 1.8), T_, "FFFFFF")
    s.ell((x, y - 7, 21), (1.2, 2.6, 4), T_, "FFB45A", over=False)
    for sd in (1, -1):
        s.ell((x + 5.6 * sd, y + 2, 18.6), (2, 1.8, 3), T_, "FFB45A", over=False)
        s.box((x + 2.6 * sd, y + 5, 21.4), (x + 2.6 * sd, y + 7, 21.8), T_, INK, flat=True)
    s.box((x, y + 7, 20), (x, y + 8, 20), T_, INK)
    s.path([(x - 3, y + 5.6, 15.8, 1), (x + 3, y + 5.6, 15.8, 1)], T_, "FF5A7A")
    # posts, boards: both sides the same
    g = s.g
    for i in range(s.mid + int(17 / s.h), g.shape[0]):
        j = 2 * s.mid - i
        for arr in (g.id, g.col, g.tone, g.mat, g.flat):
            arr[j] = arr[i]
    # ---- the shy face in the dark
    dark = s.pick("^Head$") & (Y > 8) & (Z > -21) & (((X / 16.4) ** 4 + ((Z + 10) / 9.4) ** 4) <= 1)
    s.paint(dark, NIGHT)
    s.paint(dark & (Z > -3), "0E0A24")
    fc = s.pick("^Head$")
    front = s.outer(1, 1, fc)
    for sd in (1, -1):
        c = (7.4 * sd, 13.4, -6.6)
        e = s.ell(c, (6, 4.4, 5.8), "Head_eyes", "FFE24A")
        r = np.hypot(X - c[0], Z - c[2])
        s.paint(e & (r > 4.7), "FFB02E")
        s.paint(e & (r < 2.7) & (Y > 14), INK, flat=True)
        s.paint(e & (np.abs(X - c[0] + 1) <= 0.55 * s.h) & (np.abs(Z - c[2] - 1) <= 0.55 * s.h) & (Y > 14), WHITE, flat=True)
        # worried brow of fur
        s.path([(2.6 * sd, 17.6, 0.6, 1.4), (8 * sd, 17.4, -0.2, 1.6), (14 * sd, 14.6, -3, 1.2)], "Head", VLIT)
    s.decal(["w                 w", "wkwkkwwkwwwkwwkkwkw"[:19], " wwkwwkwwwkwwkwwkw "[:19], "   wwkwwwwwkwwww   "[:19]], {"k": (INK, "flat"), "w": (WHITE, "flat")}, (-9, -14), ax=1, only=s.pick("^Head$"))
    for x in (-15, 13):
        s.decal(["pp", "pp"], {"p": ("C860B0", "flat")}, (x, -12), ax=1, only=s.pick("^Head$"))
    # ---- arms that come out on all sides
    cols = (VDRK, VIO, VLIT)

    def paw(c, look, piece, k=1.0):
        """an open paw at c whose pads look to `look`"""
        l = np.asarray(look, float) / np.linalg.norm(look)
        p = s.ell(c, 5.2 * k, piece, VIO)
        w = np.stack([X - c[0], Y - c[1], Z - c[2]], -1)
        side = np.cross(l, [0, 0, 1.0])
        side /= np.linalg.norm(side)
        up = np.cross(side, l)
        a, u, v = w @ l, w @ side, w @ up
        for i, (du, dv) in enumerate(((-4.4, 3), (0, 5.4), (4.4, 3))):
            t = np.asarray(c) + side * du * k + up * dv * k + l * 1.0
            s.ell(t, 2.7 * k, piece, VLIT)
            s.ell(t + l * 1.6 * k, 1.7 * k, piece, PINK)
        s.put((np.hypot(u, v + 1) < 3 * k) & (a > 2.6 * k) & (a < 5.8 * k), piece, PINK)

    fur(s, [(15, 8, -15, 5), (24, 16, -18, 5.4), (31, 20, -13, 5), (33, 21, -5, 4.6)], "Arm1", (0.5,), cols)
    paw((33, 22, 1), (-0.15, 1, 0.1), "Arm1_1")
    fur(s, [(16, -6, -13, 5), (27, -9, -14, 5.2), (34, -9, -4, 4.8), (34, -7, 7, 4.4), (29, -5, 14, 4)], "Arm3", (0.5,), cols)
    paw((25, -3.6, 16.5), (-0.4, 0.75, 0.3), "Arm3_1", 0.9)
    s.mirror({"Arm1": "Arm2", "Arm3": "Arm4"}) if False else None
    left = {}
    # the same arms on the other side
    am = s.pick("^Arm")
    for i in range(s.mid + 1, g.shape[0]):
        j = 2 * s.mid - i
        put = am[i] & (g.id[j] == 0)
        for arr in (g.id, g.col, g.tone, g.mat, g.flat):
            arr[j][put] = arr[i][put]
    lf = np.zeros(g.shape, bool)
    lf[:s.mid] = True
    for a_, b_ in (("Arm1", "Arm2"), ("Arm3", "Arm4")):
        for i in (0, 1):
            g.id[lf & s.pick(f"^{a_}_{i}$")] = g.piece(f"{b_}_{i}")
    # striped tail, up behind the bed
    tl = [(12, -14, -16, 5), (22, -24, -18, 5), (31, -27, -12, 4.8), (36, -27, 0, 4.4), (32, -26, 11, 4), (36, -26, 21, 3.6), (42, -26, 24, 2.4)]
    mt, T, D = fur(s, tl, "Tail1", (0.5,), (VDRK, VIO, VLIT))
    s.paint(mt & (np.floor(T * 11) % 2 == 1), PINK)
    s.paint(mt & (np.floor(T * 11) % 2 == 1) & (D[..., 2] < -0.3), "D07AB0")
    s.crumbs(5)


TWEAKS["Under-the-Bed Monster"] = fish(bed_monster, (0, -33, -25), (46, 30, 51), 20000, view="front", res=72)


# ================================================================================================ 10 Surf Stallion
def surf_stallion(s):
    X, Y, Z = s.X, s.Y, s.Z
    BLUE, DEEP, NAVY, LITE, AQUA, FOAM, SHADE, INK = "2C8FD6", "1A66B4", "134A8A", "5CBCEE", "8CF0E4", "FFFFFF", "BCE8F6", "0E2A4E"
    pts = [(0, 15, 34, 5), (0, 13, 26, 6), (0, 9, 17, 8), (0, 4, 7, 10), (0, -3, -4, 9.8), (0, -12, -13, 8.4), (0, -23, -18, 6.6), (0, -34, -16, 4.8), (0, -42, -8, 3.4), (0, -45, 1, 2.4)]
    b = s.path(pts, "B", BLUE, p=2.2)
    bk, T = back_of(s, pts), s.T.copy()
    s.paint(b & (bk > 0.5), DEEP)
    s.paint(b & (bk > 0.8), NAVY)
    s.paint(b & (bk < -0.35), LITE)
    s.paint(b & (bk < -0.62), AQUA)
    # the water runs along its flank in long lines
    fl = bk + 0.22 * np.sin(T * 24)
    s.paint(b & (np.abs(fl - 0.12) < 0.09) & (T > 0.2), LITE)
    s.paint(b & (np.abs(fl + 0.16) < 0.06) & (T > 0.3), "D8F8FF")
    s.paint(b & (T > 0.62) & (np.floor(T * 60) % 3 == 0) & (bk > -0.3) & (bk < 0.5) & ((np.floor(bk * 6 + 40 + 0.5 * (np.floor(T * 60) % 2)) % 2) == 0), DEEP)
    # head of a horse, chin drawn in
    hd = s.loft([(9, 38, 4.4, 4, 5), (14, 39, 6.2, 5.4, 7.4), (19, 38, 6, 5, 7), (25, 34.6, 4.6, 4, 4.8), (31, 31, 4, 3.6, 3.8), (35, 29, 4, 3.2, 3.4), (37, 28, 3, 2.2, 2.4)], "Head", BLUE, p=2.3)
    F = s.F.copy()
    s.paint(hd & (F > 0.6), LITE)
    s.paint(hd & (np.abs(X) < 1.6) & (F > 0.3) & (Y > 18), FOAM)
    s.paint(hd & (F < -0.55), DEEP)
    s.paint(hd & (Y > 31.5), "BFEFF8")
    s.decal(["kk", "kk"], {"k": INK}, (35, 30), only=s.pick("^Head$"))
    s.line([(37, 27), (34, 27), (31, 28.4)], INK, only=s.pick("^Head$"))
    s.line([(16, 33), (19, 33), (21, 35)], DEEP, only=s.pick("^Head$"))
    s.eye(20, 39.4, 3.3, iris="3CE0D8", pupil="0A1A38", only=s.pick("^Head$"))
    e = s.path([(3.6, 12, 43, 2.2), (4.6, 11.6, 48, 2), (4.4, 13, 53, 0.6)], "Head_ear", BLUE)
    s.paint(e & (s.D[..., 1] > 0.35), AQUA)
    # front legs, high in the air
    def leg(p, sd, up):
        m = s.path([(x * sd, y, z, r) for x, y, z, r in p], "B_legs", BLUE, p=2.3)
        T = s.T.copy()
        s.paint(m & (s.D[..., 1] < -0.3) & (T <= 0.55 * s.h), DEEP)
        s.paint(m & (s.D[..., 1] > 0.5) & (T <= 0.55 * s.h), LITE)
        x, y, z, r = p[-1]
        d = np.array(p[-1][:3], float) - np.array(p[-2][:3], float)
        d /= np.linalg.norm(d)
        q = np.array([x, y, z], float)
        # feathering of foam and a pearl hoof
        for a in range(6):
            t = a * math.pi / 3
            o = np.array([math.cos(t), math.sin(t) * -d[2], math.sin(t) * d[1]])
            k = q - d * 4 + o * 2.4
            w = s.path([((k[0]) * sd, k[1], k[2], 2), ((k[0] + o[0] * 2.4) * sd, k[1] + o[1] * 2.4 + d[1] * 2, k[2] + o[2] * 2.4 + d[2] * 2, 1.7), ((k[0] + o[0] * 3.2) * sd, k[1] + o[1] * 3.2 + d[1] * 4.6, k[2] + o[2] * 3.2 + d[2] * 4.6, 0.7)], "B_legs", FOAM)
            s.paint(w & (s.D[..., 2] < -0.4), SHADE)
        h = q + d * 2.6
        s.path([(q[0] * sd, *(q[1:] + d[1:] * 0.6), 2.6), (h[0] * sd, *h[1:], 3.4)], "B_legs", "F4E4F0", p=2.6)
        s.path([(h[0] * sd, *(h[1:] + d[1:] * 1.6), 3.3), (h[0] * sd, *(h[1:] + d[1:] * 2), 3.2)], "B_legs", "C8A8D0", p=2.6, over=False)
    leg([(7, 9, 12, 5), (8, 18, 15, 4.6), (8, 26, 18, 3.8), (8, 31, 12, 3.2), (8, 34, 5, 2.7)], -1, 1)
    leg([(7, 8, 8, 5), (8, 17, 7, 4.6), (8, 25, 7, 3.8), (8, 27, 0, 3.2), (8, 26, -7, 2.7)], 1, 0)

    # ---- surf: crests that rise and curl over
    def crest(y, z, a, L, w, piece, x=0.0, sg=1, half=2.4):
        """a tongue of foam from (y, z): it runs out along the angle a and curls over at its end"""
        p, t = [(x, y, z, w)], math.radians(a)
        n = 10
        for k in range(1, n + 1):
            f = k / n
            t += sg * math.radians(2 + 60 * f ** 2.4)
            y += math.cos(t) * L / n * (1.15 - 0.5 * f)
            z += math.sin(t) * L / n * (1.15 - 0.5 * f)
            p.append((x * (1 + 0.4 * f), y, z, w * (1 - 0.72 * f)))
        m = s.path(p, sq=(w / half, 1, 1)) & (s.g.id == 0)
        s.put(m, piece, FOAM)
        # the hollow side of the curl is clear water
        q = smooth(p, 201)
        tt = np.gradient(q[:, 1:3], axis=0)
        i = np.clip((s.T * 200).round().astype(int), 0, 200)
        inn = (-s.D[..., 1] * tt[i, 1] + s.D[..., 2] * tt[i, 0]) * sg / np.maximum(np.linalg.norm(tt[i], axis=-1), 1e-6)
        s.paint(m & (inn > 0.28), SHADE)
        s.paint(m & (inn > 0.6), AQUA)
        s.paint(m & (s.T < 0.22), SHADE)
        return m
    for i, (y, z, a, L, w, x) in enumerate(((17, 44, 120, 15, 3.4, 0), (12, 45, 142, 19, 4, 0), (8, 40, 158, 21, 4.4, 0), (6, 33, 166, 22, 4.6, 0), (3, 26, 172, 22, 4.6, 0), (0, 18, 178, 20, 4.2, 0), (-6, 8, 170, 15, 3.4, 0))):
        crest(y, z, a, L, w, "Head_mane" if i < 3 else "B_mane")
    for sd in (1, -1):
        crest(10, 38, 176, 14, 3, "Head_mane", x=3.6 * sd, half=1.7)
        crest(7, 28, 186, 14, 3, "B_mane", x=5 * sd, half=1.7)
    crest(18, 45, 60, 9, 2.6, "Head_mane", sg=-1, half=2)
    # tail: two breakers, one up, one back
    for a, L, w, sg in ((112, 26, 4.4, 1), (86, 22, 4, -1), (150, 22, 4.2, 1), (52, 15, 3, -1)):
        crest(-45, 1, a, L, w, "B_tailcrest", sg=sg, half=1.8)
    # small back fins of foam
    crest(-16, -5, 160, 12, 2.8, "B_mane", half=1.4)
    crest(-26, -12, 165, 9, 2.2, "B_mane", half=1.2)
    # spray
    # the pearl
    s.ell((0, 23.6, 41), (2.6, 2.4, 2.6), "Jewel", "FFF4FA", flat=True)
    s.ell((0, 25, 42), (1, 1.4, 1), "Jewel", "FFFFFF", glow=True)
    for sd in (1, -1):
        s.path([(1.6 * sd, 22.6, 42, 0.6), (4.6 * sd, 18, 44, 0.6)], "Jewel", "FFE08A", over=False)
    chain(s, pts, (0.36, 0.55, 0.70, 0.84), fixed={"B_legs": 0.1})
    s.crumbs()


TWEAKS["Surf Stallion"] = fish(surf_stallion, (0, -66, -28), (16, 44, 61), 13000, res=97)


# ================================================================================================ 11 Lighthouse Angler
def lighthouse_angler(s):
    X, Y, Z = s.X, s.Y, s.Z
    SLATE, DARK, LITE, BELLY, RED, WHITE, GRASS, GLIT, SAND, ROCK, RLIT, WOOD, LAMP, INK = "3C5A70", "27404F", "587C92", "9DB4B8", "E5483B", "FFF8EE", "5FAE4A", "98D862", "F2DCA0", "6E7480", "989EA8", "9A6438", "FFE28A", "141C26"
    # ---- the old giant
    b = s.loft([(30, -4, 15, 9, 9), (25, -3, 19.4, 13, 13), (14, -2, 22, 15.4, 17), (2, -2, 22, 16, 18), (-10, -1, 18.6, 15, 15), (-21, 0, 12, 11, 10), (-30, 1, 7, 7, 6.6), (-37, 2, 4.6, 5, 4.6)], "B", SLATE, p=2.4)
    F = s.F.copy()
    wav = 0.08 * (np.floor((Y + 60) / 3) % 2)
    s.paint(b & (F > 0.5), DARK)
    s.paint(b & (F < -0.25 - wav), LITE)
    s.paint(b & (F < -0.5 - wav), BELLY)
    # the mouth: a wide dark cave, the lower jaw sticks far out
    s.cut(b & (Y > 14) & (Z < 1 - (30 - Y) * 0.06) & (Z > -9))
    s.box((-17, 12, -10), (17, 14, 1), "B", "4A1626")
    cv = s.pick("^B$") & (Y > 13) & (Y < 16) & (Z < 1) & (Z > -10)
    s.paint(cv, "4A1626")
    lip = s.loft([(33, -0.6, 13, 2.2, 1.6), (30, 0, 16.4, 3, 2), (24, 0, 20.4, 3, 2), (17, -0.6, 22.6, 3, 2)], "B", LITE, p=3)
    s.cut(lip & (((np.abs(X) / np.maximum(s.W - 4, 1)) ** 3) + ((Y - 14) / 16) ** 4 < 1) & (Z < 0) & (Y > 16))
    jaw = s.loft([(42, -14.6, 11, 4, 4), (39, -14.6, 15.6, 4.4, 5.4), (32, -14, 20.4, 4.4, 7), (22, -12.6, 22.6, 4, 8), (12, -11.6, 22, 4, 9)], "Head_jaw", SLATE, p=2.8)
    s.paint(jaw & (s.F < -0.2), LITE)
    s.paint(jaw & (s.F < -0.55), BELLY)
    top = s.top2d(jaw)
    x2, y2 = X[:, :, 0], Y[:, :, 0]
    foot = nd.binary_fill_holes(~np.isnan(top)) & (y2 > 15)
    inn = nd.binary_erosion(foot | (y2 <= 15), iterations=4) & (y2 > 14)
    s.cut(jaw & inn[:, :, None] & (Z > -15))
    s.paint(s.pick("jaw") & inn[:, :, None] & (Z > -18), "7A2238")
    s.ell((0, 26, -14.6), (9, 11, 2.6), "Head_jaw", "D2586E", over=False)
    rim = rings(foot | (y2 <= 15), 2) & foot & (y2 > 17)
    s.paint(jaw & (Z >= np.nan_to_num(top)[:, :, None] - 1) & rings(foot | (y2 <= 15), 3)[:, :, None] & foot[:, :, None], LITE)
    # worn old teeth, no two the same
    tz = np.nan_to_num(top)
    TH = "F2E8CC"
    def tooth(x, y, L, w, up=1, broken=False):
        i = s.cell(x, y, 0)
        if up > 0:
            z = np.nanmax(top[max(i[0] - 2, 0):i[0] + 3, max(i[1] - 2, 0):i[1] + 3])
        else:
            z = -0.4
        t = s.path([(x, y, z - up, w), (x, y + 0.6, z + up * L * 0.6, w * 0.86), (x, y + 0.2, z + up * L, w * 0.7 if broken else 0.6)], "Head_teeth" if up > 0 else "B", TH, p=3)
        s.paint(t & ((Z - z) * up < 1.6), "C8B488")
        s.paint(t & ((Z - z) * up <= 0.55 * s.h), "9A8058")
    for x, y, L, w, br in ((3.6, 40, 6, 1.9, True), (10, 38.4, 13, 2.5, False), (15.6, 33.4, 6, 2, True), (19.4, 27.4, 11, 2.2, False), (21, 21, 5, 1.8, True)):
        tooth(x, y, L, w, 1, br)
    for x, y, L, w, br in ((5.6, 32, 6, 1.8, False), (12.6, 30, 5, 1.8, True), (17.6, 25, 7, 1.8, False)):
        tooth(x, y, L, w, -1, br)
    # warm golden eyes with heavy lids
    s.eye(22, 8, 5.2, iris="FFC23A", pupil="1A1410", lid=0.3, only=s.pick("^B$"), boss=5)
    br = s.path([(17, 29, 11.4, 2), (20, 23, 14.4, 2.4), (20.4, 16, 13.6, 2)], "B", DARK)
    s.line([(14, 2), (13, 5)], DARK)
    # barnacles, scars, weed
    def barnacle(x, y, z, r):
        m = s.ell((x, y, z), (r, r, r), "B", "D8D2C0", over=False)
        s.ell((x + r * 0.9, y, z), (0.8, 0.9, 0.9), "B", "7C7668")
    for y, z, r in ((8, 2, 2.4), (4, 5, 1.7), (-6, -4, 2.4), (-9, 0, 1.6), (-2, -7, 1.8), (-18, 3, 2), (33, -17, 1.8), (28, -19, 1.5)):
        i = s.cell(0, y, z)
        k = s.outer(1, 0)[i[1], i[2]]
        if k > 0:
            barnacle((k - s.mid) * s.h, y, z, r)
    s.line([(6, -6), (2, -3), (-2, -4)], "8AA6B0")
    s.line([(7, -9), (3, -6), (-1, -7)], "8AA6B0")
    # fins
    w = s.xy([(19, 6), (25, 6), (33, -2), (37, -12), (32, -14), (26, -12), (19, -6)], lambda x, y: -8 - (x - 19) * 0.5, 2.6, "Fin_pectoral_L", DARK, over=False)
    s.paint(w & s.pick("pectoral") & ((X * 0.7 + Y) % 5 < 1.8), LITE)
    s.paint(s.rim(w & s.pick("pectoral")), LITE)
    t = s.yz([(-35, 6), (-41, 13), (-49, 19), (-53, 16), (-51, 9), (-54, 3), (-51, -4), (-52, -11), (-47, -13), (-41, -7), (-35, -2)], -1, 1, "B_fin", DARK, over=False)
    t &= s.pick("B_fin")
    s.cut(t & s.edge2d(t, 0) & (np.abs(X) > 0))
    s.paint(t & ((np.degrees(np.arctan2(Z - 2, -(Y + 26))) % 11) < 4), LITE)
    s.paint(t & s.edge2d(t, 0) & (Y < -40), "7E9CA8")
    s.yz([(-14, -12), (-22, -20), (-28, -20), (-26, -10), (-24, -6)], 0, 0, "B_fin", DARK, over=False)
    s.mirror()

    # ---- the island on its back
    I = "Spine1_0_isle"
    cx, cy = 0, -4
    a = np.arctan2(X, Y - cy)
    er = np.hypot(X / 19.5, (Y - cy) / 21) + 0.05 * np.sin(a * 5 + 1) + 0.03 * np.sin(a * 9)
    s.put((er <= 1.04) & (Z >= 8) & (Z <= 12), I, ROCK, over=False)
    rk = s.pick(I)
    s.paint(rk & ((np.floor(X / 4) + np.floor(Y / 4) + np.floor(Z / 3)) % 4 == 0), RLIT)
    s.put((er <= 1.0) & (np.abs(Z - (13)) <= 0.51 * s.h), I, SAND, over=True)
    gr = (er <= 0.9 - 0.02 * (Z - 14)) & (Z >= 13) & (Z <= 14)
    s.put(gr, I, GRASS)
    hill = ((X - 2) / 13) ** 2 + ((Y + 8) / 12) ** 2 + ((Z - 13) / 6) ** 2 <= 1
    s.put(hill & (Z > 13), I, GRASS)
    gm = s.pick(I) & (Z >= 14) & s.skin()
    s.paint(gm & (np.sin(X * 0.7 + 1) + np.sin(Y * 0.8) > 0.8), GLIT)
    # lagoon with a pier and a tiny boat, on the side you see first
    lg = (np.hypot((X + 13) / 7, (Y - 5) / 9) <= 1) & (Z > 10.9)
    s.cut(lg & (Z > 12.6) & (Z < 15))
    s.put(lg & (Z > 10.9) & (Z <= 12.6), I, "3CA8E0")
    s.paint(lg & (Z > 10.9) & (Z <= 12.6) & (np.hypot((X + 13) / 7, (Y - 5) / 9) > 0.76), "8CE4F0")
    s.put((np.hypot((X + 13) / 7, (Y - 5) / 9) <= 1.05) & (Z >= 10) & (Z < 13), I, ROCK, over=False)
    P = s.box((-24, -1, 16), (-6, 2, 16), I, WOOD)
    s.paint(P & (np.round(X) % 3 == 0), "7A4A28")
    for x in (-23, -17, -11):
        for y in (-1, 2):
            s.box((x, y, 10 if x > -20 else 9), (x, y, 18), I, "7A4A28", over=False)
    bt = (np.abs(X + 15) <= 2.6 - 0.25 * np.clip(np.abs(Y - 8) - 2, 0, 9) ** 1.4) & (np.abs(Y - 8) <= 4.4) & (Z >= 12.6) & (Z <= 16)
    s.put(bt, I, RED)
    s.paint(bt & (Z > 14.8), WHITE)
    s.cut(bt & (Z > 14.8) & (np.abs(X + 15) <= 1) & (np.abs(Y - 8) <= 2.6))
    s.box((-15, 8, 16), (-15, 8, 23), I, WOOD)
    sl = s.inside([(8.6, 17), (13, 17), (8.6, 23)], Y - 0, Z) & (np.abs(X + 15) <= 0.55 * s.h)
    s.put(sl, I, WHITE, over=False)
    # the keeper's hut
    hx, hy, hz = 4, -11, 18
    h = s.box((hx - 6, hy - 5, hz - 3), (hx + 6, hy + 5, hz + 7), I, WHITE)
    s.paint(h & (Z <= hz + 1), RLIT)
    s.paint(h & ((np.abs(X - hx) >= 6) & (np.abs(Y - hy) >= 5)), WOOD)
    rf = (np.abs(X - hx) <= 8 - (Z - hz - 7) * 1.15) & (np.abs(Y - hy) <= 7) & (Z >= hz + 7) & (Z <= hz + 14)
    s.put(rf, I, RED)
    s.paint(rf & (((Y + 40) % 4 < 1) ^ (np.round(Z) % 2 == 0)), "B83228")
    s.paint(rf & (np.abs(Y - hy) >= 7), "FFD0B0")
    s.box((hx + 3, hy - 4, hz + 9), (hx + 5, hy - 2, hz + 17), I, ROCK)
    s.box((hx - 1, hy + 5, hz), (hx + 1, hy + 5.6, hz + 5), I, WOOD)
    win = s.pick(I)
    s.decal(["fff", "fyf", "fyf", "fff"], {"f": "7A4A28", "y": (LAMP, "glow")}, (hy + 1, hz + 6), 0, side=-1, only=win & (Z < hz + 7) & (np.abs(Y - hy) <= 5) & (np.abs(X - hx) <= 6))
    for x in (-4, 3):
        s.decal(["yy", "yy"], {"y": (LAMP, "glow")}, (hx + x, hz + 5), ax=1, only=h)
    # two trees bent by the wind
    for x, y, z, k in ((-7, -14, 15, 1.0), (10, 4, 15, 1.1), (-3, -19, 14, 0.8)):
        s.path([(x, y, z, 1.2), (x, y - 2, z + 7 * k, 1)], I, "7A4A28")
        s.ell((x, y - 3, z + 11 * k), (4.4 * k, 4.8 * k, 4 * k), I, "3C8A44")
        s.ell((x, y - 3.4, z + 12.6 * k), (3.4 * k, 3.6 * k, 3 * k), I, "5FB850")
    # ---- the stalk of rock and the lighthouse
    st = [(0, 17, 12, 5.4), (0, 21, 21, 4.8), (0, 28, 28, 4.2), (0, 36, 31, 4.4), (0, 41, 33, 5.4)]
    m = s.path(st, p=2.6)
    m &= (s.g.id == 0) | s.pick(I)
    T = s.T.copy()
    s.put(m & (T <= 0.5), "Lure1_0", ROCK)
    s.put(m & (T > 0.5), "Lure1_1", ROCK)
    lm = s.pick("^Lure")
    s.paint(lm & ((np.floor(X / 4) + np.floor(Y / 4) + np.floor(Z / 4)) % 4 == 0), RLIT)
    s.paint(lm & (s.D[..., 2] < -0.5), "4E5460")
    s.paint(lm & (s.D[..., 2] > 0.55) & (T > 0.5) & (np.sin(X + Y) > -0.2), GRASS)
    P = "Lure1_1"
    lx, ly = 0, 41
    s.disc((lx, ly, 38), 2, 7.4, 3, P, RLIT)
    s.disc((lx, ly, 39.4), 2, 6.4, 2, P, GRASS)
    d = np.hypot(X - lx, Y - ly)
    tw = (d <= 5.6 - (Z - 40) * 0.085) & (Z >= 40) & (Z <= 60)
    s.put(tw, P, WHITE)
    s.paint(tw & (np.floor((Z - 40) / 4) % 2 == 0), RED)
    s.box((lx - 1, ly + 4, 40), (lx + 1, ly + 6, 44), P, WOOD)
    for z, y in ((49, 0), (55, 0)):
        s.decal(["k", "k"], {"k": ("2A3A4E", "flat")}, (ly + y, z), 0, only=s.pick(P))
    s.disc((lx, ly, 61.5), 2, 6.4, 2, P, "2A3A4E")
    rl = (np.abs(d - 6) <= 0.55) & (Z >= 63) & (Z <= 65)
    s.put(rl & ((np.abs(Z - (65)) <= 0.51 * s.h) | ((np.round(X) + np.round(Y)) % 3 == 0)), P, "4A5E76")
    s.put((d <= 3.7) & (Z >= 63) & (Z <= 69), P, LAMP, glow=True)
    pil = (d <= 4.1) & (d > 3) & (Z >= 63) & (Z <= 69) & ((np.abs(X - lx) <= 0.55 * s.h) | (np.abs(Y - ly) <= 0.55 * s.h))
    s.put(pil, P, "2A3A4E")
    s.put((d <= 5.4 - (Z - 70) * 1.0) & (Z >= 70) & (Z <= 74), P, RED)
    s.put((d <= 5.4) & (np.abs(Z - (70)) <= 0.51 * s.h), P, "B83228")
    s.box((lx, ly, 74), (lx, ly, 77), P, "FFD060")
    # joints
    s.seg([14, -8, -20, -31], head="Head")
    s.crumbs()


TWEAKS["Lighthouse Angler"] = fish(lighthouse_angler, (0, -55, -24), (39, 50, 79), 20000, res=95)
