"""Fish the art director drew again, with the kits of the Common (commons.py, pixels: 16 = 1 shape unit) and Uncommon (uncommons.py, shape units) artists."""
import importlib.util
import math
import os

import numpy as np


def kit(name):
    s = importlib.util.spec_from_file_location("fish_kit_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C, U = kit("commons"), kit("uncommons")
F, drawn, K = C.F, C.drawn, C.K


def px(*p):
    return tuple(q / K for q in p)


def rod(g, pts, r, name, col, **kw):
    """U.rod in pixels"""
    return U.rod(g, [px(*p) for p in pts], np.asarray(r, float) / K, name, col, **kw)


def edge_glow(g, m, col):
    """the outermost pixels of a flat fin shine"""
    s = g.id > 0
    e = np.zeros(g.shape, bool)
    for k in (1, 2):
        e |= ~np.roll(s, 1, k) | ~np.roll(s, -1, k)
    g.fill(m & e, col=col, mat=1, flat=True)


# ------------------------------------------------------------------------------------------------ Phantom Betta
def phantom_betta(f):
    g = f.g
    f.body([(19, 1.6, -1.0, 1.7), (17, 4.2, -3.6, 3.3), (12, 6.8, -5.8, 4.5), (4, 7.0, -6.4, 4.7), (-4, 5.2, -4.8, 3.7), (-10, 3.2, -2.8, 2.3), (-13, 2.8, -2.6, 1.5)], (7, -1, -8), "7FE6BE")
    f.paint(f.u > 0.30, "4FB89A")
    f.paint(f.u > 0.68, "2F7F76")
    f.paint(f.u < -0.42, "EFFFF8")
    f.paint((f.u < -0.26) & (f.u >= -0.42) & f.chk, "EFFFF8")
    scale = ((f.j + 2 * (f.k // 2 % 2)) % 4 == 0) & (f.k % 2 == 0) & (f.y < 6)
    f.paint(scale & (f.u > -0.3), None, tone=-0.9)
    # veils: dark at the root, pale at the tips, with a shining edge
    veil = [([(5, 6), (4, 13), (1, 20), (-3, 24), (-3.5, 18), (-8, 23), (-9, 16.5), (-14, 20), (-13, 13), (-18, 13), (-13, 6), (-8, 3.6)], "Spine1_0_fin", (1, 2)),
            ([(4, -6), (2, -13), (-1, -21), (-4, -16), (-7, -23), (-10, -16), (-14, -21), (-14, -13), (-19, -14), (-14, -6), (-8, -3)], "Spine1_1_fin", (1, -2)),
            ([(-11, 2.6), (-15, 9), (-20, 14), (-25, 17), (-24.5, 11), (-31, 12), (-28, 6), (-35, 4), (-30, 0), (-35, -5), (-28, -7), (-31, -13), (-24.5, -11), (-24, -17), (-20, -14), (-15, -9), (-11, -2.4)], "Spine1_2_fin", (-7, 0))]
    for o, name, c in veil:
        m = f.fin(o, name, "2C6E70")
        d = np.hypot(f.y - c[0], f.z - c[1])
        for q, col in ((9.0, "338E84"), (12.5, "46BE9C"), (16.0, "7FE6BE"), (20.0, "BEFFE6")):
            g.fill(m & (d + 0.8 * f.chk > q), col=col)
        a = np.floor(np.arctan2(f.z - c[1], c[0] - f.y) * 9).astype(int)
        g.fill(m & (a % 3 == 0), tone=-0.9)
        edge_glow(g, m, "8CFFDC")
    # a golden mask with a plume
    q = ((f.y - 11.0) / 7.0) ** 2 + ((f.z - 1.4) / 6.0) ** 2
    f.paint((q < 1) & f.skin(), "FFC83C")
    f.paint((q < 1) & (q > 0.8) & f.skin(), "C8861E")
    f.paddle((1.2, 7, 6.2), (0.25, -0.75, 1), (0, 1, 0.75), (10, 2.6), "Head_plume", "8A4CD8", "C79BFF", over=False)
    rod(g, [(2.6, 5, -5.6), (3.4, 2, -11), (3.0, -2, -17)], [0.8, 0.7, 0.6], "Spine1_0_feeler", "BEFFE6", over=False)
    f.paddle((4.4, 5, -2.6), (0.7, -1, -0.3), (0, 0.4, 1), (8, 2.8), "Fin_pectoral_L", "7FE6BE", "D8FFF0")
    f.mouth(17, -2, 2, "1E4A4C", 1)
    g.mirror()


# ------------------------------------------------------------------------------------------------ Laser Swordfish
def laser_swordfish(f):
    g = f.g
    red, dark, steel = "FF3C50", "343A56", "C4CEE2"
    f.body([(17, 2.4, -1.8, 2.2), (14, 4.8, -3.8, 3.7), (8, 6.8, -5.6, 4.8), (-2, 6.2, -5.4, 4.5), (-11, 4.0, -3.4, 2.9), (-17, 2.3, -2.1, 1.7), (-20, 2.6, -2.4, 1.2)], (5, -4, -12), "F2F5FC")
    f.paint(f.u < -0.55, steel)
    f.paint(f.z > 1, dark)
    f.paint(f.u > 0.72, "4C5478")
    # a line of light from the gill to the tail
    f.paint((f.k == 1) & (f.y < 4) & (f.y > -19), red, mat=1, flat=True)
    for y in (4, -5, -13):  # joints between the steel plates
        f.paint((f.j == y) & (f.k != 1), None, tone=-1.6)
    for y in (1, -8):
        f.art(["s"], y, -2, {"s": "8E9ABC"}, flat=True)
        f.art(["s"], y, 4, {"s": "8E9ABC"}, flat=True)
    f.paint((f.y > 12.5) & (f.z > -0.5) & (f.z < 2), steel)
    # the handle and the blade of light
    r = np.hypot(f.x, f.z - 0.5)
    for a, b, w, col in ((16, 19, 2.6, "5C6688"), (19, 20, 3.4, "FFC83C"), (20, 23, 2.1, "8E9ABC"), (23, 24.5, 2.9, "5C6688")):
        g.fill((f.y >= a) & (f.y < b) & (r <= w) & (f.u * 0 == 0), "Sword", col)
    blade = (f.y >= 24.5) & (f.y < 44) & (r <= np.where(f.y > 42.5, 0.9, 1.6))
    g.fill(blade, "Sword", red, mat=1, flat=True)
    sail = f.fin([(6, 6), (5, 14), (2, 20), (-2, 20.5), (-6, 16), (-10, 10), (-15, 7), (-15, 3)], "Spine1_0_fin", "4C5478", None, (6, -2), 7, ray="343A56")
    edge_glow(g, sail & (f.z > 8), red)
    t = f.fin([(-18, 2.2), (-22, 8), (-30, 16), (-27.5, 7), (-25, 0), (-27.5, -7), (-30, -16), (-22, -8), (-18, -2.2)], "Spine1_2_fin", "4C5478", None, (-14, 0), 6, ray="343A56")
    edge_glow(g, t & (f.y < -22), red)
    f.fin([(-8, -4), (-11, -10), (-14, -8), (-15, -2.6)], "Spine1_1_fin", "4C5478", "8E9ABC", (-6, 0), 7)
    f.paddle((4.2, 6, -3.4), (0.8, -1, -0.5), (0, 0.5, 1), (10, 2.4), "Fin_pectoral_L", "4C5478", red)
    f.mouth(17, -1, 5, "1C2036", 1)
    g.mirror()


# ------------------------------------------------------------------------------------------------ UFO Flounder
def ufo_flounder(g):
    f = F(g)
    x, y, z = f.x, f.y, f.z
    r = np.hypot(x, y / 0.94)
    th = np.arctan2(x, y)
    # underneath: a steel saucer
    low = (r <= 22) & (z <= 0) & (z > -7 * np.sqrt(np.clip(1 - (r / 22) ** 2, 0, 1)) - 0.4)
    g.fill(low, "Head", "8C98B8")
    g.fill(low & (z < -3), col="6C7698")
    g.fill(low & (np.floor(th / math.pi * 8 + 0.5 + 16) != np.floor(th / math.pi * 8 + 0.5 + 16 - 0.10)), tone=-1.2)
    # on top: the flounder, sandy with ringed spots
    up = (r <= 21) & (z > 0) & (z <= 8.2 * np.clip(1 - (r / 21.5) ** 2.2, 0, 1) + 0.6)
    g.fill(up, "Head", "F2B466")
    g.fill(up & (r > 16.5), col="FFD898")
    for a, b, s in ((9, -7, 3.0), (14, 1, 2.4), (4, -15, 2.6), (13, -11, 1.8), (16.5, 7, 1.8)):
        d = np.hypot(f.ax - a, y - b)
        g.fill(up & (d < s), col="B8702E")
        g.fill(up & (d < s * 0.45), col="FFE6B0")
    # a frill of fin all round, and the band with the lamps
    frill = (r > 21) & (r <= 25.4 - 0.9 * (np.floor(th * 14) % 2 == 0)) & (np.abs(z - 0.5) < 1) & (y < 15)
    g.fill(frill & (g.id == 0), "Head_frill", "E08A3C")
    g.fill(frill & (np.floor(th * 14) % 2 == 0), tone=-0.8)
    band = (r > 19.4) & (r <= 22.6) & (z > -3.2) & (z <= 1)
    g.fill(band, "Head", "D6DEEE")
    n = th / math.pi * 8
    lamp = band & (r > 21) & (np.abs(n - np.round(n)) < 0.24) & (np.abs(z + 1.2) < 1.6)
    g.fill(lamp, "Head", "96FF46", mat=1, flat=True)
    g.fill(lamp & (np.round(n).astype(int) % 2 == 0), "Head", "FF5CD0", mat=1, flat=True)
    # the glass roof with an aerial
    q = (x / 9.6) ** 2 + ((y + 5) / 9.0) ** 2 + ((z - 7.0) / 9.0) ** 2
    g.fill((q <= 1) & (z > 7) & (g.id == 0), "Head_dome", "B4F4FF", mat=2)
    g.glass["Head"] = 45
    ring = (np.abs(np.hypot(x / 9.6, (y + 5) / 9.0) - 1.02) < 0.10) & (np.abs(z - 7.5) < 1.1)
    g.fill(ring, "Head", "D6DEEE", mat=0)
    rod(g, [(0, -5, 15.5), (0, -5, 20)], 0.6, "Head_aerial", "8C98B8")
    g.ball(px(0, -5, 21), 1.7 / K, "Head_aerial", "96FF46", mat=1, flat=True)
    # two eyes on bumps, the way a flounder has them
    for s in (1, -1):
        g.ball(px(6.0 * s, 8.6, 9.0), px(5.2, 5.4, 5.4), "Head", "F2B466")
    g.fill(g.pick("^Head$") & (z > 12.4) & (y > 3), col="D08E42")
    # mouth
    fr = g.pick("^Head$") & ~np.roll(g.id > 0, -1, 1) & (y > 8)
    g.fill(fr & (f.k == 2) & (f.ax < 4.6), col="7A2E1E", flat=True)
    g.fill(fr & (f.k == 3) & (np.abs(f.ax - 5) < 0.6), col="7A2E1E", flat=True)
    g.fill(fr & (f.k == 3) & (np.abs(f.ax - 9) < 1.6), col="FF9A7A", flat=True)
    # tail
    for i, (a, b, w, h) in enumerate(((-20, -25, 3.6, 2.6), (-25, -29, 2.6, 2.2))):
        g.fill((y <= a) & (y > b) & ((x / w) ** 2 + ((z - 1) / h) ** 2 <= 1) & (g.id == 0), f"Spine1_{i}", "F2B466")
    f.fin([(-28, 3), (-33, 8), (-39, 9.5), (-37, 1), (-39, -7.5), (-33, -6), (-28, -1)], "Spine1_2_fin", "F2B466", "E08A3C", (-24, 1), 7, thick=1.1)
    # the beam it stands on
    R = 7 + (-5 - z) * 0.55
    beam = (z < -5) & (z > -17) & (np.hypot(x, y) <= R) & (g.id == 0)
    g.fill(beam, "Head_beam", "A8FF5A", mat=2, flat=True)
    g.fill((np.abs(np.hypot(x, y) - 7.4) < 1.0) & (z > -8) & (z < -4.4), "Head", "D6DEEE", mat=0)
    g.mirror()


# ------------------------------------------------------------------------------------------------ seahorses
def side_fin(g, cols, rim):
    U.plate(g, (0.18, -0.08, 0.84), (0.42, -0.8, 0.1), (0, 0, 1), [(0, 0.08), (0.14, 0.17), (0.28, 0.14), (0.32, 0.0), (0.24, -0.14), (0.1, -0.14), (0, -0.08)], "Fin_pectoral_L", cols, root=(-0.12, 0), rim=rim, rays=2.6)


def aurora_seahorse(g):
    x, y, z = g.centres()
    w = U.seahorse_body(g, "30DCA0", "1E9C84", "F0FFF8", snout="A4FFD8")
    for i, c in enumerate(["30E0A0", "2CCCB4", "38A8D8", "5C84EC", "8468F4", "A862FF"]):
        s = w.m & (w.k == i) & ~w.belly
        g.fill(s & ~w.ring, col=c)
        g.fill(s & w.ring, col=U.mix(c, "142048", 0.28))
    veil = ["2FD69C", "46E6C0", "62C8F4", "8C8CFF", "B476FF"]
    # curtains of northern light: from the back, the head and the tail
    for name, o, c in (("Fin_dorsal", [(-0.16, 0.46), (-0.5, 0.72), (-0.98, 1.12), (-0.88, 0.66), (-1.2, 0.62), (-0.95, 0.28), (-1.18, 0.0), (-0.8, -0.08), (-0.86, -0.4), (-0.46, -0.28), (-0.14, -0.3)], (0.0, 0.1)),
                       ("Head_crest", [(0.18, 1.14), (0.24, 1.46), (0.1, 1.86), (-0.02, 1.52), (-0.24, 1.84), (-0.26, 1.46), (-0.62, 1.6), (-0.44, 1.2), (-0.2, 0.94)], (0.02, 0.94))):
        m = U.fin(g, o, name, veil, root=c, rays=2.6, tone=-0.8)
        edge_glow(g, m & (np.hypot(y - c[0], z - c[1]) > 0.42), "D8B0FF")
    side_fin(g, ["46E6C0", "8C8CFF"], "D8B0FF")
    sk = g.skin() & g.pick("^SpineV") & (np.abs(x) > 0.02)
    for a, b in ((-0.2, 0.5), (0.02, 0.2), (-0.14, -0.1), (-0.06, -0.42), (-0.2, -0.66), (-0.1, -0.98), (0.18, -1.16)):
        U.pix(g, sk, 1, 2, a, b, 1, "FFFFFF", flat=True)
    U.socket(g, (0.25, 0.1, 1.0), 0.19, "Head", "1E9C84", 0.25)
    g.mirror()


def icicle_seahorse(g):
    x, y, z = g.centres()
    w = U.seahorse_body(g, "5AB4F4", "3470D4", "EEFAFF", snout="A8E0FF")
    for i, c in enumerate(["6CC4FA", "5AB4F4", "4AA0EE", "3E8CE6", "3478DC", "2C64CC"]):
        g.fill(w.m & (w.k == i) & ~w.belly & ~w.ring, col=c)
    # snow on everything that looks up
    snow = "FFFFFF"
    hd = g.pick("^Head$")
    g.fill(hd & (z > 1.12 + 0.03 * np.sign(np.sin(y * 34))) & (y < 0.4), col=snow)
    g.fill(hd & U.tops(g) & (y > 0.4) & (y < 0.7), col=snow)
    # an ice crown and icicles that hang from the back, the nose and the belly
    ice = lambda pts, r, name: (rod2(g, pts, r, name, "BEEBFF"))  # noqa: E731
    for a, b, h, r in ((0.16, 0.26, 1.52, 0.075), (-0.04, -0.04, 1.8, 0.10), (-0.24, -0.38, 1.56, 0.08)):
        m = ice([(0, a, 1.14), (0, b, h)], [r, 0.03], "Head_crown")
        g.fill(m & (z > h - 0.16), col="FFFFFF")
        g.fill(m & (z < 1.3), col="7ACBFA")
    for sx in (0.13,):
        ice([(sx, -0.02, 1.12), (sx + 0.13, -0.08, 1.48)], [0.07, 0.03], "Head_crown")
    for a, b, L in ((-0.2, 0.62, 0.56), (-0.26, 0.32, 0.78), (-0.26, 0.0, 0.70), (-0.2, -0.32, 0.46)):
        m = ice([(0, a + 0.12, b), (0, a - L * 0.45, b + 0.02), (0, a - L, b - 0.20)], [0.13, 0.095, 0.02], "Fin_dorsal")
        g.fill(m & U.tops(g), col=snow)
        g.fill(m & (y < a - L * 0.62), col="8AF0FF", mat=1, flat=True)
    for a, L in ((0.42, 0.18), (0.56, 0.3), (0.70, 0.16)):
        ice([(0, a, 0.84), (0, a, 0.80 - L)], [0.05, 0.02], "Head_ice")
    side_fin(g, ["7ACBFA", "E4F8FF"], "FFFFFF")
    U.socket(g, (0.25, 0.1, 1.0), 0.20, "Head", "2458B8", 0.25)
    g.mirror()


def rod2(g, pts, r, name, col):
    return U.rod(g, pts, r, name, col)


# ------------------------------------------------------------------------------------------------ Spiny Lobster
def spiny_lobster(f):
    g = f.g
    red, dark, pale, tip = "E65A2C", "B4361C", "FFCB90", "5A1818"
    f.body([(18, 5.0, -0.5, 3.2), (15, 7.6, -3.0, 5.4), (9, 9.4, -4.6, 6.8), (2, 9.0, -5.0, 6.8), (-1, 8.2, -5.0, 6.0), (-8, 6.6, -4.8, 5.6), (-15, 4.8, -4.4, 4.8), (-21, 2.8, -3.8, 3.8), (-24, 1.4, -3.2, 3.0)], (0, -7, -13, -19), red)
    f.paint(f.u > 0.45, dark)
    f.paint(f.u < -0.40, "FFE0B4")
    f.paint((np.abs(f.y - 4.5 - 1.5 * f.u) < 0.6) & (f.u > -0.4), None, tone=-2.2)
    for a in (0, -7, -13, -19):  # each tail plate ends in a pale rim
        lip = (f.y < a) & (f.y > a - 1.4)
        m = f.body_mask & lip & (f.u > -0.4)
        g.fill(m, col=pale)
        f.paint((f.j == a) & (f.u > -0.4), "8A2414")
    # tail fan
    for deg, L in ((0, 11), (38, 10.5), (74, 9.5)):
        t = math.radians(deg)
        m = U.plate(g, px(1.6 * (deg > 0), -22, -1), (math.sin(t), -math.cos(t), -0.05), (math.cos(t), math.sin(t), 0), [px(0, -1.4), px(L * 0.55, -3.0), px(L * 0.95, -2.4), px(L, 0), px(L * 0.95, 2.4), px(L * 0.55, 3.0), px(0, 1.4)], "Spine1_3_fan", [red, red, red, pale], rays=2.6, thick=1.6)
        g.fill(m & (f.x < 0), "Spine1_3_fan")
    # legs
    for q, (a, d) in enumerate(((8, 4.5), (4.5, 1), (1, -2.5), (-2.5, -6))):
        m = rod(g, [(5, a, -2.6), (11.5, a + d * 0.5, 0.6), (15, a + d * 0.8, -5), (15.6, a + d, -13)], [1.5, 1.4, 1.15, 0.9], f"Leg{q + 1}_0", "F2843E", over=False)
        g.fill(m & (np.abs(f.z + 6.5) < 0.8), col=pale)
        g.fill(m & (f.z < -9.6), col=tip)
    # the two great feelers
    p = U.smooth([px(3.6, 15.5, 6), px(6.5, 21, 9), px(10.5, 22.5, 16), px(14, 16, 22), px(17, 5, 24.5), px(19.5, -8, 23.5)], 6, False)
    m = U.rod(g, p, np.linspace(2.1, 0.9, len(p)) / K, "Antenna", red)
    s = np.full(g.shape, 9e9)
    along = np.zeros(g.shape)
    L = 0.0
    for a, b in zip(p[:-1], p[1:]):
        d = np.sqrt((f.x / K - a[0]) ** 2 + (f.y / K - a[1]) ** 2 + (f.z / K - a[2]) ** 2)
        along[d < s] = L * K
        s = np.minimum(s, d)
        L += np.linalg.norm(b - a)
    g.fill(m & (np.floor(along / 4.5) % 2 == 1), col=pale)
    rod(g, [(1.6, 17, 4), (2.4, 21, 5.5), (3, 25, 4)], [0.7, 0.6, 0.55], "Antenna_small", pale, over=False)
    # two horns over the eyes and a few thorns along the back
    rod(g, [(3.6, 13, 9), (4.2, 15.5, 12.5), (4.4, 18.5, 13.5)], [1.7, 1.2, 0.6], "Head_horn", pale)
    for a, b, c in ((3.6, 8, 8.8), (3.8, 2, 8.4)):
        rod(g, [(a, b, c), (a + 0.5, b + 1.4, c + 2.6)], [1.2, 0.56], "Head_thorn", pale)
    f.mouth(18, 0, 5, "6A1A14", 1)
    f.blush(10, 0, "FF9A7A")
    g.mirror()
    U.limbs(g, {f"Leg{q}": f"Leg{q + 4}" for q in (1, 2, 3, 4)})


def horse(paint, iris, top):
    e = {"at": U.two(0.27, 0.1, 1.0, 0.19), "iris": iris}
    return {"res": 58, "blank": ("side", (-0.62, -1.3, -1.36), (0.62, 0.95, top)), "paint": paint, "eye": False, "last": lambda g: U.paint_eyes(g, e), "tones": U.CLEAN}


TWEAKS = {
    "Phantom Betta": drawn(phantom_betta, 20, -36, -24, 25, 10, (4.4, 11.5, 1.2, 3.5, {"iris": "18C88C"}), {"scales": 0, "grain": 0.3, "glow": 0}, res=52),
    "Laser Swordfish": drawn(laser_swordfish, 45, -31, -17, 21, 13, (4.6, 9.5, 0.6, 3.5, {"iris": "FF3C50"}), {"scales": 0, "grain": 0.2, "glow": 0}, res=66),
    "UFO Flounder": {"blank": ("side", px(-26, -40, -17), px(26, 24, 23)), "res": 54, "paint": ufo_flounder, "eye": False, "tris": 8000,
                     "last": lambda g: U.paint_eyes(g, {"at": [(px(6.4 * s, 13.4, 9.6), 0.235, (0, 1, 0)) for s in (1, -1)], "iris": "FF46C8"}), "tones": {"scales": 0, "grain": 0.3, "glow": 0, "dither": 0.5}},
    "Aurora Seahorse": horse(aurora_seahorse, "A060FF", 1.9),
    "Icicle Seahorse": horse(icicle_seahorse, "3C9CFF", 1.86),
    "Spiny Lobster": {"blank": ("side", px(-21, -34, -15), px(21, 26, 27)), "res": 56, "tris": 7600, "paint": lambda g: spiny_lobster(F(g)), "eye": False, "tones": {"scales": 0, "grain": 0.4},
                      "last": lambda g: U.paint_eyes(g, {"at": [(px(7.0 * s, 11.5, 5.0), 0.22, (s, 0, 0)) for s in (1, -1)], "iris": "FFC43C"})},
}
