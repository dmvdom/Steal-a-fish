"""The "ancients" of world 4: twelve new fish, each sculpted from an empty grid. Drawn in cells (1 unit = 1 voxel at normal detail) with
the kit of epics.py: nose at +y, z up, only the side x >= 0 first (`both` copies it over), lopsided things after that."""
import importlib.util
import math
import os

import numpy as np
from scipy import ndimage as nd


def kit(name):
    s = importlib.util.spec_from_file_location("fish_kit_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


E = kit("epics")
front_eyes = kit("_eyes").front_eyes
fin, loft, both, outer, upfin, dots, line, mouth, cut, bands, smooth, hand, eye, brow, globe = (
    E.fin, E.loft, E.both, E.outer, E.upfin, E.dots, E.line, E.mouth, E.cut, E.bands, E.smooth, E.hand, E.eye, E.brow, E.globe)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
CLEAN = {"grain": 0.4, "scales": 0.0, "rays": 0.7, "dither": 0.5}


def tri(t):
    """a zigzag between 0 and 1, one tooth per unit"""
    t = t % 1
    return np.where(t < 0.5, t * 2, 2 - t * 2)


def seg(y, joints, tail=""):
    """the name of the body part at this y"""
    k = sum(y < j for j in joints) - 1
    return ("Head" if k < 0 else f"Spine1_{k}") + tail


def ell(g, c, r, p=2.0):
    """1 on the skin of an egg shape; p > 2 = a little squarer, which needs fewer triangles"""
    x, y, z = g.centres()
    return np.abs((x - c[0]) / r[0]) ** p + np.abs((y - c[1]) / r[1]) ** p + np.abs((z - c[2]) / r[2]) ** p


def halo(g, y, z, r, wide, col):
    """a thin ring round the place of a side eye (only the ring: what is under the eye keeps its colour)"""
    _, a, b = g.centres()
    d = (np.abs(a - y) ** 2.5 + np.abs(b - z) ** 2.5) ** 0.4
    g.fill(outer(g) & g.pick("^(Head|Spine)") & (d > r) & (d <= r + wide), col=col)


def relief(g, outline, piece, col, rim=None, rimw=0.8, pick="^(Head|Spine)"):
    """lays a flat shape, outline = [(y, z), ...], on the side of the fish, one voxel high"""
    _, y, z = g.centres()
    y, z = y[0], z[0]
    pl = np.asarray(outline, float)
    ins, e = np.zeros(y.shape, bool), np.full(y.shape, 9e9)
    for (a1, b1), (a2, b2) in zip(pl, np.roll(pl, -1, 0)):
        if b1 != b2:
            ins ^= ((b1 > z) != (b2 > z)) & (y < (a2 - a1) * (z - b1) / (b2 - b1) + a1)
        da, db = a2 - a1, b2 - b1
        t = np.clip(((y - a1) * da + (z - b1) * db) / max(da * da + db * db, 1e-9), 0, 1)
        e = np.minimum(e, np.hypot(y - a1 - t * da, z - b1 - t * db))
    top = np.roll(outer(g) & g.pick(pick), 1, 0) & ins[None]
    g.fill(top, piece, col)
    if rim:
        g.fill(top & (e < rimw * g.h)[None], col=rim)


def cone(g, a, b, r, piece, cols, tip=0.5, over=True, **kw):
    """a spike from a to b; cols from its foot to its tip"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = g.tube([a, b], [r, tip], piece, cols[0], over, **kw)
    q = np.stack(g.centres(), -1) - a
    t = np.clip(q @ (b - a) / ((b - a) @ (b - a)), 0, 0.999)
    for i, c in enumerate(cols):
        g.fill(m & (np.floor(t * len(cols)) == i), col=c)
    return m


def stamp(g, rows, cols, c, mask, axis=0, flip=1):
    """a pixel drawing, whole voxels at any detail. c = (across, z) of its middle; axis 0: seen from the side (first letter = toward the
    nose), axis 1: seen from the front. Colours only the cells of `mask`."""
    k = 1 if axis == 0 else 0
    p = [0, 0, 0]
    p[k], p[2] = c
    j0, k0 = g.at(*p)[k], g.at(*p)[2]
    h, w = len(rows), len(rows[0])
    for r, row in enumerate(rows):
        for q, ch in enumerate(row):
            if ch not in cols:
                continue
            a, b = j0 + (w // 2 - q) * flip, k0 + h // 2 - r
            m = np.zeros(g.shape, bool)
            if axis == 0:
                m[:, a, b] = True
            else:
                m[a, :, b] = True
            col = cols[ch]
            g.fill(m & mask, col=col if isinstance(col, str) else col[0], flat=True, mat=None if isinstance(col, str) else 1)


def px_eye(at, r, iris, **kw):
    """eyes of exactly this size in voxels (good ones: 2.9, 3.4, 3.9, 4.6). at = [(place, look), ...]"""
    return {"at": [(c, r, d) for c, d in at], "size": 1.0, "min": r, "max": r, "bulge": 8, "iris": iris, **kw}


def side(y, z, r, iris, x=8, **kw):
    return px_eye([((x, y, z), (1, 0, 0)), ((-x, y, z), (-1, 0, 0))], r, iris, **kw)


FLAT = {"grain": 0.0, "scales": 0.0, "rays": 0.5, "dither": 0.0, "light": 0.55, "calm": 1.0}


# ------------------------------------------------------------------------------------------------ Eggshell Fry
def fry(g):
    x, y, z = g.centres()
    ang = np.arctan2(np.abs(x), y)
    mint, dark, pale = "8FE0A4", "4FAE7C", "DDF8D4"
    # tail first: it comes out of the back of the egg
    P = smooth([(0, -8, -3), (0, -14, -1.5), (0, -19, 1.5), (0, -22.5, 6)], 5)
    t = g.tube(P, np.linspace(4.6, 1.7, len(P)), "Spine1_0", mint)
    g.fill(t & (y < -15.5), "Spine1_1")
    g.fill(t & (y < -19.5), "Spine1_2")
    g.fill(t & (z < np.interp(y, [-23, -19, -14], [4, -0.4, -4])), col=pale)
    upfin(g, -21.5, 6, [(1.6, -1), (3.4, 4), (2.4, 8), (-0.6, 5.6), (-4, 6), (-5.4, 2.4), (-3.6, -1.4), (-1, -2)], "Spine1_2_fin", "F2A066", thick=2, rim="FFC890", rays=5, raycol="D97A44")
    for a, b, h in ((-14.6, 2.6, 3.6),):
        cone(g, (0, a, b), (0, a - 1.6, b + h), 1.5, seg(a, [0, -15.5, -19.5]), ("E08A5A", "FFC08A"))
    # the baby
    h = g._put(ell(g, (0, 0.4, 4), (9.8, 10.4, 9.8), 2.5) <= 1, "Head", mint)
    h |= g.ball((0, 8.6, 1.2), (7, 5, 5.2), "Head", mint)
    g.fill(h & (z < 0.6) & (y > 0), col=pale)
    g.fill(h & (z < 1.6) & (z > 0.5) & (y > 0) & ((np.floor(y) + np.floor(x)) % 2 == 0), col=pale)
    dots(g, h, [(-5.4, 6.4, 2.2), (-6.4, 1.4, 1.5), (-1.6, 10.4, 1.4)], dark)
    # the egg: jagged edge, a gap round the baby, cracks and brown spots
    e = ell(g, (0, -0.6, -5), (12.2, 12.8, 13.0), 2.4)
    rim = -2.6 + 4.6 * tri(ang / math.pi * 4.0 + 0.5)
    s = (e <= 1) & (z <= rim) & (z < 4)
    inner = ell(g, (0, -0.6, -5), (10.7, 11.3, 11.5), 2.4) <= 1
    shell = s & (~inner | (z < -6))
    g.fill(shell, "Head_shell", "FFF6DE")
    skin = shell & ~nd.binary_erosion(shell)
    g.fill(shell & (z > rim - 1.1), col="FFFFFF")
    g.fill(shell & inner & (z > -7), col="C9A06C")
    g.fill(skin & (z < -13), col="EFD6A8")
    q = np.stack([x, y + 0.6, (z + 5)], -1)
    q /= np.maximum(np.linalg.norm(q, axis=-1), 1e-6)[..., None]
    for a, b, r in ((0.62, -0.46, 2.3), (1.25, -0.9, 2.4), (2.3, -0.5, 2.3)):
        d = np.array([math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)])
        g.fill(skin & (z < rim - 1.4) & (np.linalg.norm(q - d, axis=-1) * 12.6 < r), col="E09A5A")
    out = outer(g) & shell
    line(g, out, [(3.0, -1.0), (1.2, -4.2), (3.4, -6.4)], "9A6E44", w=0.5, bent=False)
    g.fill(h & g.skin() & g.pick("^Head$") & (z > rim) & (z < rim + 1.3 * g.h) & (y < 7.5), col="3F9068")
    # the hat
    zz = z - 0.10 * y
    hat = (ell(g, (0, -1.0, 9.4), (9.4, 9.8, 10.0), 2.3) <= 1) & (zz >= 10.6 + 3.0 * tri(ang / math.pi * 4.0))
    g.fill(hat, "Head_hat", "FFF6DE")
    hs = hat & g.skin()
    for a, b, c, r in ((8.4, 1.5, 14.8, 2.2), (5, -5.4, 17, 2.2)):
        d = np.sqrt((x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2)
        g.fill(hs & (d < r), col="E09A5A")
    # fins through holes
    o = outer(g) & g.pick("shell")
    d = np.hypot(y + 3.5, z + 8.5)
    g.fill(o & (d < 3.4), col="9A6E44")
    g.fill(o & (d < 2.2), col="6A4428")
    fin(g, (10.6, -3.5, -8.5), (0.86, -0.42, 0.28), (0.1, 0.55, 0.83), [(0, 1.4), (3, 3.2), (6.4, 2.8), (7.2, 0), (5.6, -2.4), (2.6, -2.2), (0, -1.4)], "Fin_pectoral_L", mint, thick=2, rim="C4F4C8", rays=4, raycol=dark, over=True)
    # face
    g.fill(h & g.skin() & (np.abs(z - (0.4 - 0.12 * (4 - np.abs(x)).clip(0))) < 0.6) & (y > 9) & (np.abs(x) < 6), col="2C6A50")
    g.fill(h & g.skin() & (y > 9) & (np.abs(np.abs(x) - 1.6) < 0.6) & (np.abs(z - 4.0) < 0.6), col="2C6A50")
    g.fill(outer(g) & g.pick("^Head$") & (np.hypot((y - 10.0), (z - 0.9) * 1.4) < 1.5), col="FF9EA6")
    both(g)


# ------------------------------------------------------------------------------------------------ Snowball Blenny
def snowball(g):
    x, y, z = g.centres()
    white, lite, mid_, low = "FFFFFF", "EAF4FF", "C6DEF6", "9EC2EA"
    # tail of blue ice
    g.tube([(0, -9, 0), (0, -16, 0.5)], [5, 3], "Spine1_0", "9AD0F6")
    g.fill(g.pick("^Spine1_0$") & (y < -14), "Spine1_1")
    tl = upfin(g, -15.5, 0.5, [(0, 2.4), (-3, 7), (-8, 11.5), (-9.4, 6), (-7, 1.4), (-9, -3), (-8, -9), (-3.4, -6), (0, -2.4)], "Spine1_2_fin", "6CB4F0", thick=3, rim="D4F0FF", round_=False)
    g.fill(tl & (np.floor((y * 0.8 + np.abs(z - 0.5)) / 2.2) % 3 == 0), col="A8DCFF")
    b_ = g.ball((0, 0, 0), 12.6, "Head", lite)
    v = (z + 0.25 * y) / 12.6
    for a, c in ((-0.35, mid_), (-0.72, low)):
        g.fill(b_ & (v < a), col=c)
    g.fill(b_ & (v > 0.5), col=white)
    # pressed lumps
    s = b_ & g.skin()
    r = np.random.RandomState(3)
    for a, b, k in ((2.0, 0.1, 2.6), (2.5, -0.35, 2.4), (1.95, -0.62, 2.2), (2.75, 0.5, 2.2), (1.5, 0.95, 2.0), (0.9, -0.45, 1.7)):
        d = np.array([math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)]) * 12
        q = np.sqrt((x - d[0]) ** 2 + (y - d[1]) ** 2 + (z - d[2]) ** 2)
        g.fill(s & (np.abs(q - k) < 0.62) & (z < d[2] + 0.6), col=mid_ if b > -0.3 else low)
    # icicles along the back
    for i, a in enumerate((58, 80, 102, 124, 146)):
        t = math.radians(a)
        L = (5.4, 7.6, 8.4, 7.2, 5.0)[i]
        o = np.array((0, 11.6 * math.cos(t), 11.6 * math.sin(t)))
        d = np.array((0, math.cos(t + 0.3), math.sin(t + 0.3)))
        cone(g, o, o + d * L * 1.1, 2.7, "Fin_dorsal", ("E6F6FF", "A6DCFF", "6CBEF6", "3F96E4"), over=False)
    # twig arms
    for p, q in (([(11, -1, -1.5), (16, -2.4, 1.6), (20, -3, 6.4)], (1.15, 1.0, 0.8)), ([(16, -2.4, 1.6), (20.6, -3.2, 1.8)], (0.9, 0.75)), ([(17.8, -2.7, 3.7), (17.4, -3.4, 8.4)], (0.9, 0.75))):
        g.tube(p, q, "Fin_pectoral_L", "8A5A34", over=False)
    tw = g.pick("^Fin_pectoral")
    g.fill(tw & (np.floor(x + z) % 4 == 0), col="6A4226")
    # nose, mouth and buttons
    nose = cone(g, (0, 11, 2.0), (0, 20.5, 1.2), 2.7, "Head_nose", ("F28A3A", "FF9E48", "F28A3A", "FFB060"), tip=0.8)
    g.fill(nose & (np.floor(y) % 3 == 0) & (z < 1.8), col="C8641C")
    for a, c in ((0, -2.9), (2.3, -2.6), (4.5, -1.4), (6.2, 0.4)):
        yy = math.sqrt(max(12.6 ** 2 - a * a - c * c, 0)) - 0.6
        g.fill(s & (np.sqrt((x - a) ** 2 + (y - yy) ** 2 + (z - c) ** 2) < 1.25), col="2A2C3C", flat=True)
    for t in (-34, -58, -82):
        t = math.radians(t)
        g.ball((0, 12.5 * math.cos(t), 12.5 * math.sin(t)), 1.45, "Head_button", "34374A")
    dots(g, b_, [(8.6, -2.0, 1.4)], "FFA9BC")
    halo(g, 5.6, 4.4, 4.1, 1.15, "8DB9E8")
    both(g)


# ------------------------------------------------------------------------------------------------ Stego Snapper
def stego(g):
    x, y, z = g.centres()
    grn, dk, lt, bel = "6FB04A", "4A8238", "93CC62", "F6EBAE"
    J = [7, -3, -10, -16]
    m, v = loft(g, [(-21, 4.4, 1.7, 1.7, 1.7), (-15, 2.2, 3.8, 3.6, 3.6), (-7, 0.2, 7.8, 6.8, 7.4), (2, 0, 9.4, 7.8, 8.4), (9, 0.2, 8.8, 7.2, 7.2), (15, -0.8, 7, 5.6, 5.0), (19, -2.0, 4.6, 3.6, 3.0), (21, -2.6, 2.6, 2.0, 1.8)], "Head", grn, p=2.3)
    cut(g, m, J)
    bands(g, m, v, [bel, grn, lt], [-0.42, 0.62], 0.05, 0.8)
    g.fill(m & (np.abs(v + 0.34) < 0.09), col="A6C86A")
    # dark blotches on the flank
    dots(g, m & (v > -0.2), [(4, 1.5, 1.7), (-1, 3.6, 1.5), (-3, -0.4, 1.8), (-8, 2.4, 1.5), (-12.6, 1.4, 1.2), (-17, 4, 1.0), (1.5, -1.8, 1.0)], dk)
    # leaf-shaped plates in two rows
    for a, h, w in ((11.4, 6.4, 7.0), (4.8, 11.0, 8.8), (-2.8, 14.6, 10.2), (-10.0, 10.6, 8.2), (-15.6, 6.4, 5.8)):
        zc = np.interp(a, [-21, -15, -7, 2, 9, 15], [5.4, 4.8, 6.0, 6.8, 6.4, 3.8])
        o, U, V = (3.0 if h > 7 else 2.4, a, zc), (0, 1, 0), (0, -0.12, 1)
        poly = [(w * 0.26, 0), (w * 0.5, h * 0.34), (w * 0.34, h * 0.66), (0, h), (-w * 0.40, h * 0.62), (-w * 0.52, h * 0.32), (-w * 0.26, 0)]
        nm = seg(a, J, "_plate")
        fin(g, o, U, V, poly, nm, "F58A34", thick=2, rim="8E361C", rimw=0.72, over=True, round_=False)
        fin(g, (o[0], a - 0.2, zc), U, V, [(p * 0.45, q * 0.6) for p, q in poly], nm, "FFA94E", thick=2, over=True, round_=False)
    # tail: four cream spikes and a small fin
    upfin(g, -20.5, 4.4, [(0, 1.4), (-2.6, 4.6), (-5.4, 6.4), (-5.6, 2.2), (-4.4, -1.2), (-5.0, -4.6), (-2.2, -3.6), (0, -1.4)], "Spine1_3_fin", "F2883A", thick=2, rim="7A2E1C")
    for a, d in ((-16.4, 0), (-19.6, 0.4)):
        cone(g, (1.2, a, 5.0 + d), (7.0, a - 3.4, 9.6 + d), 1.7, "Spine1_3" if a < -16 else "Spine1_2", ("E4CF96", "FFF6D8", "FFFFFF"), tip=0.6)
    # stumpy leg fins
    for a, nm in ((6.0, "Fin_pectoral_L"), (-6.4, "Fin_pelvic_L")):
        L = g.tube([(6.4, a, -5.0), (9.4, a - 1.0, -8.4), (10.2, a - 0.4, -10.0)], [3.2, 2.9, 2.8], nm, grn)
        g.fill(L & (z < -10.0), col=dk)
        for k in (-1.8, 0.2, 2.2):
            g.ball((10.8 + 0.4, a - 0.6 + k + (1.2 if k > 0 else 0), -12.2), (1.0, 1.0, 1.0), nm, "FFF3C8")
    # beak
    bk = m & (y > 17.2)
    g.fill(bk, col="E8C878")
    g.fill(m & (y > 16.4) & (y <= 17.4), col="B8923E")
    mouth(g, 14.2, lambda t: -3.0 + max(0, 17 - t) * 0.5, "3A3018")
    g.fill(g.pick("^Head$") & g.skin() & (np.abs(y - 18.4) < 0.6) & (np.abs(z + 0.4) < 0.6) & (np.abs(x) > 1.6), col="6A4A1C")
    dots(g, m, [(10.4, -3.0, 1.3)], "FFA07A")
    E.socket(g, 12.2, 1.6, 3.4, "4A8238")
    both(g)


# ------------------------------------------------------------------------------------------------ Foghorn Fish
def foghorn(g):
    x, y, z = g.centres()
    J = [0, -7, -13]
    gr, dk, lt, pal = "5F8C8C", "3E6470", "86B2A8", "D6E6D8"
    brass, bd, bl = "DBA23C", "9A6420", "FFD87A"
    m, v = loft(g, [(-19, 1.6, 2.2, 2.6, 2.6), (-14, 0.8, 4.6, 4.8, 4.8), (-7, 0, 8.4, 7.6, 8.0), (0, 0, 10, 9.2, 9.0), (5, 0, 9.4, 8.6, 8.2), (9, 0, 6.8, 6.4, 6.4)], "Head", gr, p=2.3)
    cut(g, m, J)
    bands(g, m, v, [pal, gr, dk], [-0.45, 0.62], 0.05, 0.8)
    g.fill(m & (np.abs(v + 0.36) < 0.1), col=lt)
    dots(g, m & (v > -0.3), [(-4.5, 3.4, 1.6), (-9.5, 1.6, 1.4), (-7.4, 5.0, 1.0), (-13.4, 2.4, 1.0)], dk)
    # the horn
    R = np.interp(y, [6, 9, 13, 17, 19.5, 21.2, 22.5], [6.6, 5.6, 6.4, 9.0, 11.8, 14.0, 14.2])
    q = np.hypot(x, z)
    horn = (q <= R) & (y >= 7) & (y <= 22.6)
    g.fill(horn, "Head_horn", brass)
    hole = (q <= R - 1.9) & (y > 10.5)
    g.clear(hole & horn)
    wall = horn & ~hole
    inn = wall & nd.binary_dilation(hole, nd.generate_binary_structure(3, 1))
    g.fill(inn, col="B4741E")
    g.fill(inn & (y < 18.4), col="7A4616")
    g.fill(inn & (y < 14.4), col="3A2414")
    g.fill(wall & (y > 21), col=bl)
    g.fill(wall & (np.abs(y - 16.8) < 0.7) & ~inn, col=bd)
    for a, r in ((8.6, 7.8), (12.2, 7.4)):
        ring = (q <= r) & (np.abs(y - a) <= 1.0)
        g.fill(ring & ~hole, "Head_horn", bl if a < 9 else brass)
        an = np.arctan2(np.abs(x), z)
        g.fill(ring & (q > r - 1.2) & (np.abs(y - a) < 0.55 * g.h) & ((an / math.pi * 7 + 0.5) % 1 < 0.30), col=bd)
    # fins
    upfin(g, -2, 8, [(3.4, -1), (2.4, 4.6), (-0.8, 8.4), (-5.6, 9.0), (-5.6, 4.4), (-7.0, 0), (-7, -3)], "Fin_dorsal", gr, thick=2, rim=lt, rays=5, raycol=dk)
    upfin(g, -17.6, 1.6, [(0, 2.4), (-3.4, 6.4), (-7, 9.4), (-7.6, 4.4), (-6, 1), (-7.6, -3), (-7, -7.4), (-3.4, -5), (0, -2.4)], "Spine1_2_fin", gr, thick=2, rim=lt, rays=7, raycol=dk)
    fin(g, (9.0, -2.4, -3), (0.7, -0.66, -0.2), (0, 0.3, 0.95), [(0, 1.8), (3.6, 3.6), (7.6, 3.4), (9.4, 0.4), (8, -2.6), (4, -3.2), (0, -1.8)], "Fin_pectoral_L", gr, thick=2, rim=lt, rays=5, raycol=dk, over=True)
    # the pull chain with its wooden handle, on a brass arm at the back fin
    g.tube([(0, -7.4, 15.4), (0, -13.6, 16.0)], 0.9, "Fin_dorsal", bl, over=False)
    ch = g.tube([(0, -13.6, 15.4), (0, -13.6, 9.6)], 0.62, "Fin_dorsal", brass, over=False)
    g.fill(ch & (np.floor((z - g.lo[2]) / g.h).astype(int) % 2 == 0), col="7A4E18")
    g.tube([(0, -15.8, 8.6), (0, -11.4, 8.6)], 1.25, "Fin_dorsal", "A2622E", over=False)
    # a puff of fog at the tail
    for a, b_, c_, r in ((0, -21.5, 9.4, 3.6), (2.6, -23, 6.2, 2.8), (0, -24.5, 12.2, 2.2), (2.2, -19.6, 7.0, 2.4)):
        f = g.ball((a, b_, c_), r, "Spine1_2_fog", "F4FCF6")
        g.fill(f & (z < c_ - r * 0.3), col="CFE2DE")
    # cheeks and brow shadow
    line(g, m, [(-0.6, 5), (-1.8, 0), (-0.6, -5)], dk, w=0.6)
    dots(g, m, [(2.6, -2.6, 1.4)], "F0A488")
    E.socket(g, 3.6, 3.2, 3.9, dk)
    both(g)


# ------------------------------------------------------------------------------------------------ Toga Shrimp
def toga_last(g):
    front_eyes(g, (4.2, 8.2, 13.6), 3.2, "7A4CC0", line="D8604E")
    # very bushy brows, in front of the eyes
    for sx in (1, -1):
        for a, b, c, r in ((2.4, 9.2, 19.0, 1.5), (5.0, 9.0, 20.0, 2.0), (7.8, 7.6, 19.8, 2.1), (10.4, 6.2, 18.4, 1.6)):
            f = g.ball((sx * a, b, c), r, "Head_brow", "FFFFFF")
    f = g.pick("brow")
    g.fill(f & (np.floor(g.centres()[0] / 1.6).astype(int) % 2 == 0) & (g.centres()[2] < 18.6), col="C9C9DE")


def toga(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    ang = np.arctan2(x, y)
    pink, dk, lt = "FF9A7A", "D8604E", "FFC8AC"
    cloth, fold, hem, hem2 = "FCF8EE", "CFCBDC", "8A5FC0", "6A42A0"
    # the curved tail with its fan, under the cloth
    P = smooth([(0, -1.6, -8), (0, -2.0, -12), (0, 0.4, -15.4)], 6)
    t = g.tube(P, np.linspace(6.0, 4.0, len(P)), "SpineV1_2", pink)
    g.fill(t & (np.floor((z - g.lo[2]) / g.h).astype(int) % 3 == 0), col=dk)
    for a, L in ((74, 9.4), (38, 9.4), (0, 9.0)):
        t_ = math.radians(a)
        d = (math.sin(t_), 0.35, -math.cos(t_))
        fin(g, (1.4 * (a > 0), 1.2, -14.6), d, (math.cos(t_), 0, math.sin(t_)), [(0, 1.6), (L * 0.5, 2.9), (L * 0.9, 2.6), (L, 0), (L * 0.9, -2.6), (L * 0.5, -2.9), (0, -1.6)], "SpineV1_3_fan", pink if a != 38 else "F0806A", thick=2, rim=lt, over=True)
    # body and cloth: one shoulder stays bare
    R = np.interp(z, [-10, -5, 1, 6, 9], [10.2, 9.0, 7.8, 7.4, 6.4])
    torso = (np.hypot(x / 7.0, y / 6.0) <= 1) & (z > -6) & (z < 9)
    g.fill(torso, "SpineV1_0", pink)
    g.fill(torso & (np.floor((z - g.lo[2]) / g.h).astype(int) % 4 == 0), col=dk)
    top = 3.4 + 0.72 * x
    wave = 0.6 * np.cos(8 * ang) * np.clip((3 - z) / 10, 0, 1.4)
    robe = (np.hypot(x, y / 0.86) <= R + wave) & (z >= -10) & (z <= np.minimum(top, 9.4))
    g.fill(robe, "SpineV1_0_toga", cloth)
    g.fill(robe & (np.cos(8 * ang + 0.6) < -0.55) & (z < 1.0), col=fold)
    g.fill(robe & (z > top - 2.6), col=hem)
    g.fill(robe & (z < -7.6), col=hem)
    g.fill(robe & (z < -10 + 1.05 * g.h), col=cloth)
    g.fill(robe & (z < -4), "SpineV1_1_toga")
    # head
    h = g.ball((0, 0.6, 13.4), (8.6, 8.2, 7.8), "Head", pink)
    bands(g, h, (z - 13.4) / 7.6, [lt, pink, "F4846A"], [-0.35, 0.66])
    cone(g, (0, 1, 20), (0, 9.8, 22.4), 2.0, "Head_horn", (dk, "F4846A", lt), tip=0.7)
    for a in (-4.2, -0.6, 3.0):
        g.ball((0, a, 21.4 + (0.5 if a > 0 else 0)), (0.8, 1.3, 1.7), "Head_horn", dk)
    # moustache and a beard full of curls
    for a, b, c, r in ((0, 6.8, 6.8, 3.6), (3.4, 6.4, 7.4, 3.0), (6.6, 4.8, 9.2, 2.6), (1.8, 7.6, 4.2, 2.7), (0, 8.0, 1.2, 2.2), (0.6, 8.4, -1.4, 1.4)):
        g.ball((a, b, c), r, "Head_beard", "FFFFFF")
    for a, c, r in ((3.6, 5.6, 1.9), (6.8, 8.4, 1.6), (0.0, 2.2, 1.8)):
        bd = g.pick("beard") & g.skin() & (y > 3)
        d = np.hypot(ax - a, z - c)
        g.fill(bd & (np.abs(d - r) < 0.55 * g.h) & ~((ax < a) & (z > c)), col="B4B4D0")
    g.tube(smooth([(0.8, 10.6, 9.4), (3.2, 10.4, 8.8), (5.8, 9.2, 9.6), (7.4, 8.0, 11.2)], 4), 1.3, "Head_beard", "FFFFFF")
    g.fill(g.pick("^Head|beard") & g.skin() & (y > 7) & (ax < 1.8) & (np.abs(z - 7.0) < 0.6 * g.h), col="8A3440")
    # long feelers swept back
    P = smooth([(2.6, 5.4, 20), (5, 7, 24.4), (10, 3, 26.6), (15.6, -4, 24.0), (18.6, -9, 18.0), (19.4, -11, 12)], 6)
    f = g.tube(P, np.linspace(1.25, 0.7, len(P)), "Antenna", dk, over=False)
    g.fill(f & (np.floor((ax + 0.8 * (26 - z) * (ax > 12)) / 2.4) % 2 == 0), col=lt)
    both(g)
    # one claw lifted, a scroll under the other arm
    g.tube([(-6.6, 1.6, 3.4), (-12.0, 4.0, 2.0), (-14.4, 5.4, 6.4)], [2.2, 1.9, 1.7], "Arm1_0", pink)
    g.fill(g.pick("^Arm1_0") & (np.floor(x) % 4 == 0), col=dk)
    g.ball((-14.8, 5.6, 9.4), (2.7, 2.3, 3.0), "Arm1_1", pink)
    g.tube([(-16.2, 5.6, 10.6), (-17.0, 5.8, 14.4), (-15.4, 6.0, 16.6)], [1.7, 1.5, 0.8], "Arm1_1", pink)
    g.tube([(-13.2, 5.6, 11.0), (-12.4, 5.8, 14.6)], [1.3, 0.8], "Arm1_1", dk)
    g.fill(g.pick("^Arm1_1") & (z > 14), col=lt)
    sc = g.tube([(5.0, 8.6, -5.4), (14.6, 5.0, 2.8)], 2.7, "Arm2_0_scroll", "F2DFAE")
    d = (np.stack([x, y, z], -1) - np.array((5.0, 8.6, -5.4))) @ (np.array((9.6, -3.6, 8.2)) / np.linalg.norm((9.6, -3.6, 8.2)))
    g.fill(sc & (np.abs(d - 6.6) < 1.1), col="D8483C")
    g.fill(sc & ((d < 0.4) | (d > 12.8)), col="C09A58")
    g.tube([(3.6, 9.1, -6.6), (5.0, 8.6, -5.4)], 1.1, "Arm2_0_scroll", "8A5426")
    g.tube([(14.6, 5.0, 2.8), (16.4, 4.4, 4.2)], 1.1, "Arm2_0_scroll", "8A5426")
    g.tube([(7.0, 1.0, 3.6), (13.4, 1.6, 0.6), (13.0, 5.6, -3.0), (10.2, 8.8, -3.2)], [2.3, 2.0, 1.8, 1.8], "Arm2_0", pink)
    g.fill(g.pick("^Arm2_0$") & (np.floor(x + z) % 4 == 0), col=dk)
    # the cloth over the shoulder
    m = g.tube([(5.6, -4.4, 5.6), (7.0, 0, 8.4), (5.0, 4.8, 6.0)], [2.4, 2.7, 2.4], "SpineV1_0_toga", cloth, over=False)
    g.fill(m & (x > 8.0), col=hem)


# ------------------------------------------------------------------------------------------------ Igloo Snail
def igloo(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    blue, dk, lt, pale = "74BCEC", "4A8ED0", "A8DAF8", "DDF3FF"
    J = [10, -4, -15]
    # foot with a frill
    m, v = loft(g, [(-25, -10.4, 1.4, 1.2, 1.6), (-19, -9.6, 5.4, 2.8, 2.4), (-8, -9.0, 9.2, 4.0, 3.0), (4, -9.0, 9.4, 4.0, 3.0), (13, -8.6, 7.8, 4.2, 3.4), (19, -9.4, 5.0, 2.6, 2.6), (21, -10.2, 2.6, 1.4, 1.8)], "Head", blue)
    fr, _ = loft(g, [(-26.5, -11, 1.8, 0.9, 0.9), (-19, -11, 7.4, 0.9, 0.9), (-8, -11, 11.4, 0.9, 0.9), (4, -11, 11.4, 0.9, 0.9), (13, -11, 9.8, 0.9, 0.9), (19, -11, 7.0, 0.9, 0.9), (22, -11, 4.0, 0.9, 0.9)], "Head_frill", lt, over=False, p=2.6)
    k = np.floor((y + 0.6 * ax) / 1.0).astype(int)
    g.fill(fr & (k % 4 == 0), col="F4FCFF")
    g.clear(fr & (k % 4 == 2) & g.skin() & ~nd.binary_erosion(fr, np.ones((3, 3, 1))))
    # neck and head
    n = g.tube(smooth([(0, 9, -7), (0, 15, -4.4), (0, 17.4, 0.6)], 5), [6.2] * 6 + [5.6] * 5, "Head", blue)
    h = g.ball((0, 18, 2.2), (6.6, 6.2, 5.8), "Head", blue)
    g.fill((n | h) & (y > 17) & (z < 1.0), col=pale)
    g.fill(m & (v < -0.1), col=pale)
    dots(g, (n | h | m), [(12.6, -4.6, 1.5), (14.2, 2.4, 1.2)], dk)
    cut(g, m | fr, J)
    # igloo of snow bricks: rows of four voxels, laid like a wall
    c, r = np.array((0, -4.0, -8.0)), np.array((14.0, 14.4, 17.0))
    e = ell(g, c, r)
    dome = (e <= 1) & (z > -8.4)
    lev = np.floor((z + 8.4) / g.h + 1e-6).astype(int)
    row = lev // 4
    an = np.arctan2(ax, y - c[1])
    ringr = 14.4 * np.sqrt(np.clip(1 - ((row * 4 + 2) * g.h / 17) ** 2, 0.03, 1))
    cnt = np.maximum(np.round(ringr * math.pi / 7.4), 1)
    q = an / math.pi * cnt + 0.5 * (row % 2) + 0.25
    joint = ((q % 1) * ringr * math.pi / cnt < 1.02 * g.h) | (lev % 4 == 3)
    g.fill(dome, "Spine1_0_igloo", "FBFDFF")
    g.fill(dome & ((np.floor(q).astype(int) + row * 2) % 3 == 0), col="DDEEFB")
    g.fill(dome & joint, col="7DB4E6")
    # a soft cap of new snow
    sn = (ell(g, c, r + 1.1) <= 1) & (z > 6.2 + 1.7 * np.cos(an * 6))
    g.fill(sn, "Spine1_0_igloo", "FFFFFF")
    # tunnel with a door, on both sides
    cy, cz = -9.0, -7.0
    d = np.hypot(y - cy, np.maximum(z - cz, 0) * 0.95)
    tun = (d <= 6.4) & (z > -9.6) & (ax > 6) & (ax <= 15.6)
    g.fill(tun, "Spine1_0_igloo", "E2F0FC")
    a2 = np.arctan2(z - cz, y - cy)
    g.fill(tun & (d > 5.4), col="FFFFFF")
    g.fill(tun & (d > 4.4) & ((np.floor(a2 * 2.6) % 2 == 0) & (z > cz) | (z <= cz) & (np.abs(z + 8.2) < 0.6)), col="6FA8DC")
    g.clear(tun & (d <= 4.4) & (ax > 13.6))
    door = tun & (d <= 4.4) & (ax <= 13.6) & (ax > 12)
    g.fill(door, "Spine1_0_igloo", "A5683A")
    g.fill(door & (np.floor(y) % 3 == 0), col="7E4A26")
    g.fill(door & (d > 3.5), col="6A3C1E")
    g.fill(door & (np.abs(y - cy - 2.4) < 0.6) & (np.abs(z - cz - 0.6) < 0.6), col="FFD04A")
    # the warm window
    o = outer(g) & g.pick("igloo")
    wy, wz = 1.6, 0.6
    fy, fz = np.abs(y - wy), np.abs(z - wz)
    g.fill(o & (fy < 3.6) & (fz < 3.6), col="7E4A26")
    g.fill(o & (fy < 2.6) & (fz < 2.6), col="FFB24E", mat=1, flat=True)
    g.fill(o & ((fy < 0.55) & (fz < 2.6) | (fz < 0.55) & (fy < 2.6)), col="7E4A26", mat=0, flat=False)
    g.fill(o & (fy < 4.4) & (np.abs(z - wz + 4.0) < 0.6), col="FFFFFF")
    # eye stalks, round eyes, ear warmers
    g.tube(smooth([(2.8, 18.6, 6), (4.6, 19.6, 9), (5.2, 20, 12)], 4), 1.7, "Head_stalk", blue)
    globe(g, (5.3, 20.0, 14.4), 4.3, (0.62, 0.78, 0.0), "F08A2C", rim=lt, wide=1.05)
    f = g.ball((7.2, 15.6, 14.8), (3.2, 2.9, 3.6), "Head_muff", "FFFFFF")
    g.fill(f & (z < 13), col="D2E2F4")
    g.tube(smooth([(7.4, 15.8, 17.6), (5.0, 16.4, 20.0), (0, 17.0, 20.8)], 5), 0.95, "Head_muff", "E8604C")
    # face
    s = g.pick("^Head$") & g.skin() & (y > 18)
    g.fill(s & (np.abs(z - (0.0 + 0.09 * x * x)) < 0.6) & (ax < 4.4), col="235A94")
    g.fill(s & (np.hypot(ax - 5.0, z - 0.2) < 1.35), col="FF9CB4")
    both(g)
    # small crooked chimney
    ch = g.tube([(3.4, -10, 5), (3.6, -10.4, 10.6), (5.0, -11.4, 14.4)], [2.3, 2.1, 2.1], "Spine1_0_igloo", "B8583E", over=False)
    g.fill(ch & ((np.floor(z) % 3 == 0) | ((np.floor(x + y) + np.floor(z / 3)) % 3 == 0)), col="E39A78")
    top = g.ball((5.2, -11.5, 15.0), (3.0, 3.0, 1.1), "Spine1_0_igloo", "FFFFFF")
    g.fill(top & (np.hypot(x - 5.2, y + 11.5) < 1.4), col="4A3444")
    for a, b, c_, r_ in ((5.6, -12.4, 18.0, 1.9), (7.0, -14.6, 20.6, 1.5)):
        g.ball((a, b, c_), r_, "Spine1_0_igloo", "E6EEF8")


# ------------------------------------------------------------------------------------------------ Champion Discus
KEY = ("XXXXX", "X...X", "X.X.X", "X.XXX", "X....")


def discus(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    r = np.hypot(y, z)
    an = np.degrees(np.arctan2(z, y))
    br, dk, lt, gold, tq = "C98A3C", "8A5222", "E8B460", "FFE6A0", "3FC4B4"
    J = [4, -6, -13]
    face = np.clip((44 - np.abs(an + 2)) / 14, 0, 1) * np.clip((y - 4) / 5, 0, 1)
    T = np.where(r <= 13.2, 1.8 + 4.2 * np.sqrt(np.clip(1 - (r / 13.4) ** 2, 0, 1)), 1.6)
    T = np.where((r > 17.6) & (r <= 19.2), 2.6, T)
    full = 1.0 + 5.4 * np.sqrt(np.clip(1 - (r / 19.4) ** 2, 0, 1))
    T = T * (1 - face) + full * face
    m = (r <= 19.2) & (ax <= T)
    g.fill(m, "Head", br)
    band = m & (r > 12.6) & (face < 0.35)
    g.fill(band, col=gold)
    g.fill(m & (r > 17.6) & (face < 0.35), col=br)
    g.fill(m & (np.abs(r - 13.0) < 0.62) & (face < 0.35), col=dk)
    o = outer(g) & m
    # Greek key round the edge
    n = 11
    for i in range(n):
        a = math.radians(52 + i * (360 - 104 - 4) / (n - 1))
        cy, cz = 15.4 * math.cos(a), 15.4 * math.sin(a)
        j0, k0 = round(cy - 0.5), round(cz - 0.5)
        turn = int(((math.degrees(a) + 45) % 360) // 90)
        pat = np.rot90(np.array([list(q) for q in KEY]) == "X", turn - 1)
        for u in range(5):
            for w in range(5):
                if pat[u, w]:
                    hit = band & (np.abs(y - (j0 + 0.5 + 2 - w)) < 0.51 * max(g.h, 1)) & (np.abs(z - (k0 + 0.5 + 2 - u)) < 0.51 * max(g.h, 1)) & (r < 17.8) & (r > 13)
                    g.fill(hit, col=dk)
    # turquoise waves on the bronze
    inside = o & ((r < 12.6) | (face >= 0.35))
    g.fill(inside & (z < -8), col=lt)
    w = z - 0.9 * np.sin(y * 0.62)
    g.fill(inside & (np.abs((w + 2.0) % 5.2 - 2.6) < 1.25) & (y < 5.4) & (r < 12.2), col=tq)
    g.fill(inside & (np.abs((w + 2.0) % 5.2 - 2.6) < 1.25) & (y < 5.4) & (r < 12.2) & (np.abs((w + 2.0) % 5.2 - 3.2) < 0.62), col="8CEBD8")
    g.fill(inside & (y > 5) & (z < -3), col=lt)
    cut(g, m, J)
    # tail, long belly feelers, side fin
    upfin(g, -18.4, 0, [(0, 3.4), (-3, 5.4), (-7.6, 8.4), (-8.4, 3), (-7.8, 0), (-8.4, -3), (-7.6, -8.4), (-3, -5.4), (0, -3.4)], "Spine1_2_fin", tq, thick=2, rim=gold, rays=7, raycol="2A8E88")
    g.tube(smooth([(1.6, 5.6, -17.6), (2.2, 2.0, -21.4), (2.6, -4, -24.0)], 5), [1.3] * 6 + [0.7] * 5, "Fin_pelvic_L", tq, over=False)
    fin(g, (5.4, 1.4, -3.4), (0.5, -0.84, -0.1), (0, 0.2, 1), [(0, 1.6), (3, 3.2), (6.6, 3.2), (8, 0.2), (6.4, -2.8), (3, -3), (0, -1.6)], "Fin_pectoral_L", br, thick=2, rim=gold, rays=0, over=True)
    # headband with a knot, and the olive wreath on the brow
    hb = m & g.skin() & (np.abs(z - (9.0 - 0.10 * (y - 8))) < 1.25) & (y > 0.4)
    g.fill(hb, "Head_band", "FFFFFF")
    g.fill(hb & (z < 8.2 - 0.10 * (y - 8)), col="D6DCE8")
    g.ball((4.6, -0.4, 9.8), (1.5, 1.6, 1.6), "Head_band", "FFFFFF")
    for e_, f_ in (((5.4, -6.6, 12.0), 1.3), ((5.6, -6.4, 7.4), 1.2)):
        g.tube([(4.8, -0.8, 9.8), e_], [0.9, f_], "Head_band", "EEF1F8", flat=(1.6, 1, 1))
    # leaves in pairs along a twig, like a laurel: one points out of the disc, one lies on it
    g.tube(smooth([(0, 19.8 * math.cos(math.radians(a)), 19.8 * math.sin(math.radians(a))) for a in (30, 48, 66, 84, 102)], 4), 1.0, "Head_wreath", "3E7A2C")
    leaf = lambda L, w: np.array([(0, 0.5), (L * 0.32, w), (L * 0.66, w * 0.85), (L, 0), (L * 0.66, -w * 0.85), (L * 0.32, -w), (0, -0.5)])  # noqa: E731
    for i, a in enumerate((32, 52, 72, 92)):
        t = math.radians(a)
        d = np.array((0, math.cos(t + 0.8), math.sin(t + 0.8)))
        c = np.array((0, 19.0 * math.cos(t), 19.0 * math.sin(t)))
        fin(g, c, d, (0, -d[2], d[1]), leaf(7.0, 2.4), "Head_wreath", "8FCC4E", thick=2, rim="5A9636", rimw=0.6, over=True)
    for i, (a, b_, t) in enumerate(((15.6, 9.6, 112), (11.0, 10.0, 118), (6.4, 10.4, 124))):
        t = math.radians(t)
        o_ = leaf(7.2, 2.3) @ np.array(((math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t)))) + np.array((a, b_))
        relief(g, o_, "Head_wreath", "A4DC64", rim="4E8A34", rimw=0.6)
        g.ball((4.6 - i * 0.6, a - 2.4, b_ + 0.4), 1.3, "Head_wreath", "6A3F8C")
    # stern mouth, cheek
    g.ball((0, 19.2, -3.4), (2.4, 1.7, 1.9), "Head_lips", lt)
    g.fill(g.pick("lips|^Head$") & g.skin() & (y > 15.5) & (np.abs(z + 3.4 + 0.12 * (19 - y).clip(0) ** 1.4) < 0.6), col="5A2E12")
    line(g, m, [(5.6, 5), (4.0, 0), (5.4, -6.4)], dk, w=0.6)
    E.socket(g, 10.6, 2.4, 3.4, dk)
    both(g)


def discus_last(g):
    brow(g, 10.6, 2.2, 3.4, "7A4418", tilt=0.28, long=4.4, out=2, th=2)


# ------------------------------------------------------------------------------------------------ Peg-Fin Pirate
def pirate(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    J = [4, -4, -11]
    grn, gd, red, rd, yel = "25B58E", "148066", "E6483E", "AE2A30", "FFD257"
    m, v = loft(g, [(-17.5, 0.6, 2.0, 2.4, 2.4), (-11, 0.4, 4.4, 4.8, 4.8), (-3, 0, 7.2, 7.8, 8.2), (5, 0, 8.4, 8.4, 8.8), (11, -0.2, 7.8, 7.4, 7.6), (15, -0.6, 6.0, 5.4, 5.6), (17.4, -0.8, 3.6, 3.4, 3.6)], "Head", grn, p=2.2)
    cut(g, m, J)
    edge = 3.4 + 2.0 * np.cos(z * 0.42)
    g.fill(m & (y > edge), col=red)
    g.fill(m & (y > edge - 2.0) & (y <= edge), col=yel)
    g.fill(m & (v < -0.5) & (y <= edge - 2), col=yel)
    g.fill(m & (v < -0.42) & (v >= -0.5) & (y <= edge - 2) & ((np.floor(y) + np.floor(z)) % 2 == 0), col=yel)
    g.fill(m & (v < -0.62) & (y > edge), col="FF8A5E")
    # feather-shaped scales
    s = outer(g) & m & (y < edge - 2) & (v > -0.45)
    row = np.floor(z / 2).astype(int)
    a = (np.floor(y).astype(int) + 2 * (row % 2)) % 4
    g.fill(s & (a == 0) & (np.floor(z) % 2 == 0), col=gd)
    g.fill(s & (a == 1) & (np.floor(z) % 2 == 1), col="5CD8B0")
    # white face patch, hooked beak
    g.fill(outer(g) & m & (np.hypot((y - 10.6) * 0.9, z - 0.8) < 6.0), col="FFE9C4")
    E.socket(g, 10.4, 1.2, 4.6, rd)
    up = g.tube(smooth([(0, 14.6, 1.0), (0, 18.4, 1.2), (0, 21.0, -1.2), (0, 21.2, -4.4)], 4), [4.0, 3.9, 3.8, 3.7, 3.5, 3.3, 3.1, 2.8, 2.4, 2.0, 1.5, 1.1, 0.7], "Head_beak", "FFB93A")
    g.fill(up & (z > 2.6), col="FFDB78")
    g.fill(up & (y > 19.6) & (z < -1.6), col="7A3E18")
    lo_ = g.tube([(0, 14.0, -3.8), (0, 17.8, -4.6)], [2.9, 1.5], "Head_beak", "D98A20", over=False)
    g.fill(g.pick("beak") & g.skin() & (y > 14) & (np.abs(z + 2.4 - 0.12 * (18 - y)) < 0.55) & (y < 19.5), col="6A3010")
    g.fill(up & (ax > 1.2) & (np.abs(y - 17.4) < 0.6) & (np.abs(z - 2.0) < 0.6), col="7A3E18")
    # back fin and belly fin like feathers
    upfin(g, -4, 6.4, [(5.4, -2), (3.0, 4.6), (-0.6, 8.2), (-1.4, 5.2), (-5.4, 7.0), (-5.6, 3.6), (-9.4, 3.8), (-9.2, 0), (-8, -4)], "Fin_dorsal", red, thick=2, rim=yel, rays=6, raycol=rd, round_=False)
    upfin(g, -6, -6.4, [(3.4, 2), (1.4, -4.0), (-2.4, -5.6), (-6.4, -4.0), (-7, 2)], "Fin_anal", red, thick=2, rim=yel, rays=4, raycol=rd)
    # three-cornered hat: the brim is turned up between its corners
    c = np.array((0, 5.0, 7.2))
    rho, th = np.hypot(x, y - c[1]), np.arctan2(x, y - c[1])
    Rb = 11.2 + 2.6 * np.cos(3 * th)
    t = rho / Rb
    rise = 0.5 * (1 - np.cos(3 * th))
    zb = c[2] + 1.0 + np.clip((t - 0.56) / 0.44, 0, 1) ** 1.2 * (1.6 + 5.8 * rise)
    black, felt, gold = "23232F", "3A3A4E", "FFCB42"
    brim = (t <= 1) & (z <= zb) & (z >= zb - 1.7 - 1.6 * rise * (t > 0.6)) & (z > c[2] - 1.6)
    g.fill(brim, "Head_hat", black)
    g.fill(brim & (t > 0.885), col=gold)
    cr = g.ball((0, 4.4, 9.0), (6.4, 6.6, 7.4), "Head_hat", felt)
    g.fill(cr & (z < 13.0) & (z > 11.2), col=red)
    # a red feather
    P = [(0, 0), (2.4, 2.4), (6.4, 3.6), (11.6, 3.4), (15.0, 0.6), (12.0, 0.2), (13.0, -2.0), (8.4, -1.4), (3.6, -1.8)]
    both(g)
    fin(g, (-5.4, 2.0, 11.6), (-0.10, -0.62, 0.78), (0, 0.78, 0.62), P, "Head_feather", yel, thick=2, rim=red, over=True, grad=("FFE08A", "F2603C"))
    # small fish-bone badge on the turned-up side
    # patch with its band, on the left eye only
    s = g.skin() & g.pick("^(Head|Spine1_0)$")
    pz = 1.0 + (y - 10.4) * -0.36
    g.fill(s & (np.abs(z - pz - 0.6) < 0.75) & (x > 0) & (y < 14.4), col=black)
    d = np.hypot(y - 10.4, z - 1.2)
    pm = np.zeros(g.shape, bool)
    o = np.zeros(g.shape, bool)
    top = g.shape[0] - 1 - np.argmax((g.id > 0)[::-1], 0)
    jj, kk = np.nonzero(d[0] < 4.2)
    for j, k in zip(jj, kk):
        i = top[j, k]
        pm[i:i + 2, j, k] = True
    g.fill(pm, "Head_patch", black)
    g.fill(pm & (d > 3.2), col=felt)
    # right: a carved wooden peg. left: a fin with a golden hook
    pg = g.tube([(-7.2, 0.6, -4.6), (-10.4, -0.4, -9.4)], [3.0, 2.7], "Fin_pectoral_R", "B9793E")
    g.tube([(-10.4, -0.4, -9.4), (-12.6, -1.2, -16.0)], [1.7, 1.2], "Fin_pectoral_R", "D79A58")
    pr = g.pick("^Fin_pectoral_R")
    g.fill(pr & (np.abs(z + 9.6) < 0.8), col=gold)
    g.fill(pr & (np.abs(z + 12.8) < 0.6), col="8A5426")
    g.fill(pr & (z < -15.4), col="8A5426")
    g.fill(pr & (z > -8.6) & (np.floor(y - z * 0.4) % 3 == 0), col="8A5426")
    hf = g.tube([(7.0, 0.4, -4.0), (11.6, 0.2, -6.0)], [2.9, 2.4], "Fin_pectoral_L", grn)
    g.fill(hf & (x > 10.6), col=red)
    g.tube(smooth([(12.6, 0.2, -6.6), (14.6, 1.6, -8.0), (14.8, 4.8, -8.6), (13.8, 6.0, -6.0), (13.2, 4.4, -4.4)], 4), 1.15, "Fin_pectoral_L", gold)
    # the flag that is its tail
    g.tube([(0, -18.2, -9.6), (0, -18.2, 13.4)], 1.15, "Spine1_2", "8A5426")
    g.ball((0, -18.2, 14.2), 1.8, "Spine1_2", gold)
    wx = 1.7 * np.sin((y + 18) * 0.62)
    end = -30.4 + 2.4 * tri((z + 8) / 9.8)
    fl = (np.abs(x - wx) <= 1.0) & (y < -18.6) & (y > end) & (z > -7.6 + 0.10 * (y + 18)) & (z < 11.8 + 0.10 * (y + 18))
    g.fill(fl, "Spine1_3_fin", "FFF2DE", over=False) if False else g.fill(fl & (g.id == 0), "Spine1_3_fin", "FFF2DE")
    fm = g.pick("^Spine1_3")
    zf = z - 0.10 * (y + 18)
    g.fill(fm & (np.floor((zf + 7.6) / 3.25) % 2 == 0), col=red)
    for cy, cz, w, h, col, st in ((-23.4, 5.6, 2.6, 2.4, "3E7ED0", "FFF2DE"), (-26.2, -3.6, 2.2, 2.2, yel, "8A5426")):
        p = fm & (np.abs(y - cy) < w) & (np.abs(z - cz) < h)
        g.fill(p, col=col)
        g.fill(p & ((np.abs(y - cy) > w - 1) | (np.abs(z - cz) > h - 1)) & ((np.floor(y) + np.floor(z)) % 2 == 0), col=st)


# ------------------------------------------------------------------------------------------------ T-Rex Trout
def trex(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    rust, dk, lt, cream = "C85A2E", "5E2A24", "E8884A", "F8DDA8"
    J = [4, -5, -13, -20]
    m, v = loft(g, [(-25, 1.2, 2.6, 3.2, 3.2), (-19, 0.8, 4.2, 5.0, 5.0), (-10, 0, 7.4, 7.4, 7.6), (-1, 0, 9.0, 8.6, 9.0), (7, 1.6, 8.6, 8.4, 9.0)], "Head", rust, p=2.2)
    h, w = loft(g, [(2, 3.6, 7.4, 7.2, 8.4), (7, 4.4, 9.8, 9.4, 11.4), (14, 4.4, 10.0, 9.0, 12.6), (18, 3.6, 9.0, 7.4, 11.8), (25, 3.0, 8.4, 6.0, 11.0), (27.4, 2.6, 6.8, 4.6, 9.0)], "Head", rust, p=4.6)
    cut(g, m & ~h, J)
    b = m & ~h
    g.fill(b & (v < -0.42), col=cream)
    g.fill(b & (np.abs(v + 0.36) < 0.09), col=lt)
    g.fill(h & (z < -5.4), col=cream)
    g.fill(h & (z < -4.2) & (z >= -5.4), col=lt)
    g.fill(h & (z > 9), col="A8451F")
    # tiger bands
    for a in (-22.5, -17.4, -12.2, -6.8, -1.4):
        g.fill(b & (np.abs(y - a - 1.1 * np.sin(z * 0.75)) < 1.35 * np.clip(v + 0.55, 0, 1.0)), col=dk)
    for a, zz in ((4.2, 0.5), (8.4, 7.4)):
        g.fill(outer(g) & h & (np.abs(y - a - 0.9 * np.sin(z * 0.75)) < 1.0 * np.clip((z - zz) / 5, 0, 1)), col=dk)
    for a in (17.6, 21.6):
        g.fill(h & (z > 5) & (np.abs(y - a) < 0.9) & (ax < 4.6), col=dk)
    # the mouth: a straight, wide wedge with blunt teeth
    d = np.clip(0.42 * (y - 11.0), 0, 4.4)
    zz = -0.6 - 0.03 * (y - 11)
    wedge = h & (y > 11.0) & (np.abs(z - zz) <= d)
    st = nd.generate_binary_structure(3, 1)
    g.clear(wedge)
    g.fill(nd.binary_dilation(wedge, st) & h & (g.id > 0), col="8E2430")
    rim = wedge & ~nd.binary_erosion(h, np.ones((3, 3, 1)), iterations=1)
    i = np.floor((ax * 1.0 - y) / 1.0 + 40).astype(int) % 3
    g.fill(rim & (i < 2) & (z - zz >= d - 2.6) & (d > 1), "Teeth", "FFF6DE")
    g.fill(rim & (i > 0) & (z - zz <= -d + 1.7) & (d > 1), "Teeth", "FFF6DE")
    tg = g.ball((0, 18.5, -4.2), (4.4, 7.4, 1.4), "Head_tongue", "F07C88", over=False)
    g.clear(tg & ~h)
    # lips round the wedge
    lip = nd.binary_dilation(wedge, np.ones((1, 1, 3))) & h & (g.id > 0) & g.skin() & ~g.pick("Teeth|tongue")
    g.fill(outer(g) & lip, col=dk)
    # snout: nostrils and bumps, heavy brow
    g.fill(h & g.skin() & (np.abs(ax - 3.6) < 0.9) & (y > 25) & (np.abs(z - 6.2) < 0.8), col="3A1812")
    for a, zz_ in ((19, 10.8), (22, 10.0), (25, 8.8)):
        g.ball((4.6, a, zz_), (1.4, 1.2, 1.2), "Head", lt)
    g.ball((8.0, 13.4, 13.0), (2.8, 4.6, 2.0), "Head_ridge", "8E3A1E")
    g.ball((7.6, 9.0, 13.4), (1.8, 1.9, 2.2), "Head_ridge", lt)
    # crest of small feathers down the neck
    for k, (a, zc, L) in enumerate(((9.6, 12.0, 7.4), (5.4, 11.4, 8.6), (1.2, 9.4, 8.0), (-2.6, 7.8, 6.4))):
        t_ = math.radians(122 + 5 * k)
        d_ = (0, math.cos(t_), math.sin(t_))
        pl = [(0, 0.9), (L * 0.4, 2.0), (L * 0.8, 1.7), (L * 1.05, 0), (L * 0.8, -1.7), (L * 0.4, -2.0), (0, -0.9)]
        c_ = (0, a, zc - 1.0)
        nm = "Head_feather" if a > 4 else "Spine1_0_feather"
        fin(g, c_, d_, (0, -d_[2], d_[1]), pl, nm, "2FA79C", thick=3, over=True)
        f = g.pick("feather$") & (g.pick(nm))
        q_ = (y - c_[1]) * d_[1] + (z - c_[2]) * d_[2]
        p_ = (y - c_[1]) * -d_[2] + (z - c_[2]) * d_[1]
        here = f & (np.abs(p_) < 2.6) & (q_ > 0) & (q_ < L * 1.2)
        g.fill(here & (q_ > L * 0.74), col="FFE2A6")
        g.fill(here & (np.abs(p_) < 0.55) & (q_ < L * 0.74), col="16686E")
    # tiny arms, two fingers each
    g.tube([(8.2, 3.0, -6.4), (11.2, 4.4, -8.6)], [2.0, 1.6], "Fin_pectoral_L", lt)
    g.tube([(11.2, 4.4, -8.6), (12.0, 8.4, -7.6)], [1.5, 1.3], "Fin_pectoral_L", rust)
    for e_ in ((13.0, 10.6, -9.6), (11.0, 10.8, -9.6)):
        g.tube([(12.0, 8.8, -7.8), e_], [0.8, 0.6], "Fin_pectoral_L", "FFF6DE")
    # trout fins with dots
    upfin(g, -8, 6, [(5.4, -1), (3.0, 5.8), (-0.6, 8.6), (-5.0, 7.0), (-6.4, 3.4), (-7.0, -1)], "Fin_dorsal", lt, thick=2, rim=dk, rays=5, raycol="B24C26")
    upfin(g, -20, 4.4, [(1.4, 0), (-0.6, 3.6), (-3.4, 4.8), (-2.6, 1.6), (-2.4, -1)], "Spine1_2_fin", lt, thick=2, rim=dk)
    tl = upfin(g, -23.6, 1.2, [(0, 3.4), (-3.4, 7.4), (-8.8, 12.2), (-9.0, 6.4), (-7.0, 0), (-9.0, -6.4), (-8.8, -11.4), (-3.4, -7.0), (0, -3.4)], "Spine1_3_fin", lt, thick=3, rim=dk, rays=9, raycol="B24C26")
    for a, b_, nm in ((-3.6, 9.2, 0), (-28, 7.4, 1), (-27.6, -5.4, 1), (-30.0, 2.6, 1), (-29.6, 9.6, 1), (-29.8, -8.6, 1)):
        g.fill(g.pick("^Fin_dorsal|^Spine1_3_fin") & (np.hypot(y - a, z - b_) < 1.1), col=dk)
    fin(g, (4.6, -9.4, -6.2), (0.5, -0.5, -0.7), (0, 0.8, -0.5), [(0, 1.8), (3.6, 2.6), (7.0, 1.2), (6.4, -1.8), (3, -2.2), (0, -1.8)], "Fin_pelvic_L", lt, thick=2, rim=dk, rays=3, raycol="B24C26", over=True)
    upfin(g, -17, -3.6, [(2, 0), (0.6, -4.6), (-3.0, -6.0), (-4.4, -2.6), (-3.6, 0.6)], "Spine1_2_fin", lt, thick=2, rim=dk)
    dots(g, b, [(-4.2, -0.6, 1.0), (-9.4, 1.4, 1.0), (-14.8, 0.8, 0.9)], "FFD07A")
    both(g)


def trex_last(g):
    brow(g, 12.6, 7.4, 3.4, "8E3A1E", tilt=0.25, long=4.2, out=2, th=1)


# ------------------------------------------------------------------------------------------------ Storm Drummer
def drummer_last(g):
    x, y, z = g.centres()
    front_eyes(g, (4.9, 8.8, 10.4), 4.2, "FFC21E", line="33357E")
    for sx in (1, -1):
        for a, b_, c_, r_ in ((2.6, 9.2, 14.8, 1.7), (5.6, 8.8, 15.9, 2.2), (9.0, 7.0, 16.3, 2.3), (12.0, 4.8, 15.4, 1.6)):
            f = g.ball((sx * a, b_, c_), r_, "Head_brow", "F4F6FF")
            g.fill(f & (z < c_ - r_ * 0.35), col="C2C8EC")


def drummer(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    ind, dk, lt, cloud = "4E52B0", "33357E", "7E86DC", "F4F6FF"
    # seven drums on a hoop behind the head
    R, zc, yb = 18.6, 9.0, -8.5
    rr, an = np.hypot(x, z - zc), np.degrees(np.arctan2(z - zc, ax))
    g.tube([(5, -6, 12), (13.0, -8, 22.0)], 1.4, "Head_hoop", "6A3A2A")
    BOLT = ("..XX.", ".XX..", ".XXX.", "..XX.", "..X..")
    for a in (0, 30, 60, 90):
        t = math.radians(a)
        c = g.pos(g.at(R * math.cos(t), 0, zc + R * math.sin(t)))[[0, 2]]
        q = np.hypot(x - c[0], z - c[1])
        nm = "Head_drum"
        g.fill((q <= 5.4) & (y >= -9.6) & (y <= -5.0), nm, "A82F2C")
        rim = (q <= 5.4) & (q > 4.3) & (y > -6.0) & (y <= -4.0)
        g.fill(rim, nm, "E05A40")
        g.fill(rim & (y > -5.0) & (np.abs((np.degrees(np.arctan2(z - c[1], x - c[0])) + 360) % 45 - 22.5) < 7), col="FFD24A")
        skin = (q <= 4.3) & (y > -6.0) & (y <= -5.0)
        g.fill(skin, nm, "FFF3D6")
        stamp(g, BOLT, {"X": "F2A200"}, c, skin, axis=1)
    # head
    h = g._put(ell(g, (0, 0, 8.6), (10.4, 9.6, 10.8), 2.5) <= 1, "Head", ind)
    bands(g, h, (z - 8.6) / 11.0, [lt, ind, "43469C", dk], [-0.55, 0.42, 0.78], 0.05, 0.8)
    s = h & g.skin()
    for a, b_, r_ in ((7.6, 17.0, 1.4), (3.4, 18.6, 1.1), (9.8, 12.2, 1.2)):
        g.fill(s & (np.hypot(ax - a, z - b_) < r_) & (y < 6), col=lt)
    # arms: a web, then curls
    A = [0.42, 1.18, 1.95, 2.72]
    ang = np.arctan2(ax, y)
    rd = np.hypot(x, y)
    web = (rd < 11.0) & (np.abs(z - (-1.0 - np.clip(rd - 5, 0, 9) * 0.42)) < 1.6) & (rd > 3)
    k = np.clip(np.floor(ang / (math.pi / 4)).astype(int), 0, 3)
    for i in range(4):
        g.fill(web & (k == i) & (g.id == 0), f"Arm{i + 1}_0", ind)
    for i, a in enumerate(A):
        u, w = math.sin(a), math.cos(a)
        p = lambda q, zz: (q * u, q * w, zz)  # noqa: E731
        if i == 1:
            continue
        P = smooth([p(6, -1), p(10.5, -4.4), p(13.5, -9.4), p(17.4, -11.4), p(19.6, -8.8), p(18, -6.2)], 4)
        n = len(P) // 2
        rs = np.linspace(2.7, 1.5, len(P))
        g.tube(P[:n + 1], rs[:n + 1], f"Arm{i + 1}_0", ind)
        g.tube(P[n:], rs[n:], f"Arm{i + 1}_1", lt)
        t1 = g.pick(f"^Arm{i + 1}_1")
        g.fill(t1 & (z > -8.6), col=cloud)
    # the two that drum
    P = smooth([(6, 3, 0.6), (12, 7, -3.4), (17.4, 10, -2.0), (18.6, 11.4, 3.0)], 5)
    n = len(P) // 2
    rs = np.linspace(2.9, 1.8, len(P))
    g.tube(P[:n + 1], rs[:n + 1], "Arm2_0", ind)
    g.tube(P[n:], rs[n:], "Arm2_1", lt)
    g.ball((18.6, 11.6, 4.6), (2.6, 2.4, 2.4), "Arm2_1", lt)
    st = (np.array((21.4, 14.4, 1.0)), np.array((12.4, 7.4, 17.0)))
    st = (np.array((20.0, 13.0, 0.6)), np.array((15.8, 9.6, 15.0)))
    g.tube(st, 1.0, "Arm2_1", "F0D6A0")
    g.ball(st[1], 2.0, "Arm2_1_tip", "FFE14A", mat=1, flat=True)
    # face: cloud brows, round eyes, wild grin
    f = g.pick("^Head$") & g.skin() & (y > 4)
    g.fill(f & (z < 5.0) & (z > 1.6 + 0.16 * x * x) & (ax < 4.8), col="2A1030")
    g.fill(f & (z < 5.0) & (z > 5.0 - 1.05 * g.h) & (ax < 3.6), col="FFFFFF")
    g.fill(f & (np.hypot(ax - 7.6, z - 4.4) < 1.4), col="F07CA8")
    both(g, E.ARMS4)


# ------------------------------------------------------------------------------------------------ Woolly Mammoth Whale
def mammoth(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    J = [8, -2, -11, -18]
    wool, wd, wl, wt, bare = "A2622F", "74401F", "BE7A3C", "E8AE66", "4E5C86"
    rows = [(-26, 4.0, 2.2, 2.2, 2.2), (-19, 2.6, 4.6, 4.4, 4.4), (-10, 1, 10.4, 8.8, 9.0), (0, 0, 13.4, 11.4, 11), (10, 0, 13.6, 11.8, 11), (18, -0.4, 11.6, 10.0, 9.4), (23.5, -1.4, 8.0, 7.0, 7.0), (26, -2, 4.6, 4.4, 4.6)]
    m, v = loft(g, rows, "Head", bare, p=2.3)
    # the coat hangs in three tiers of long locks; every tier is wider at its lower edge, with a shadow under it
    n = 4
    run = np.floor((ax * np.clip((y - 14) / 8, 0, 1) - y + 60) / g.h).astype(int)
    lim = [5.6, -2.0, -9.8]
    coat = np.zeros(g.shape, bool)
    lift = np.interp(y, [-24, -12, 0, 14, 26], [6.4, 2.8, 0, 0, 1.0])
    r_ = np.array(sorted([(-23, 3.4, 3.2, 3.2, 3.2)] + [q for q in rows if q[0] > -20]), float)
    yy = np.clip(y, r_[0, 0], r_[-1, 0])
    zc_, w_, u_, d_ = [E.PchipInterpolator(r_[:, 0], r_[:, i])(yy) for i in range(1, 5)]
    rnd = np.random.RandomState(4).rand(3, 60)
    lock = [(run + 2 * k) // n for k in range(3)]
    pos = [(run + 2 * k) % n for k in range(3)]
    low = [lim[k] + lift + 1.0 - 3.6 * rnd[k][lock[k] % 60] + 1.3 * g.h * ((pos[k] == 0) | (pos[k] == n - 1)) for k in range(3)]
    for k in range(2, -1, -1):
        hi_ = 99 if k == 0 else low[k - 1] + 3.0
        top_ = np.minimum(hi_, 12.0)
        t = np.clip((top_ - z) / np.maximum(top_ - low[k], 1), 0, 1)
        gr = 0.2 + 3.0 * t if k else 0.2 + 2.6 * t ** 2
        p = 2.4 if k < 1 else 3.0
        dv = np.where(z >= zc_, (z - zc_) / (u_ + 0.8), (z - zc_) / (d_ + (2.6 if k < 2 else 1.6)))
        c = (y >= r_[0, 0]) & (y <= r_[-1, 0]) & ((ax / (w_ + gr)) ** p + np.abs(dv) ** p <= 1) & (z >= low[k]) & (z <= hi_)
        g.fill(c, "Head_wool", wool)
        g.fill(c & (lock[k] % 3 == 1), col=wl)
        g.fill(c & (lock[k] % 3 == 2), col="96582A")
        g.fill(c & (pos[k] == n - 1) & (z < low[k] + 6.5), col=wd)
        g.fill(c & (z < low[k] + 1.05 * g.h) & (pos[k] < n - 1), col=wt)
        if k:
            g.fill(c & (z > low[k - 1] - 1.2 * g.h), col="5E341C")
        coat |= c
    # a free face
    fc = (y > 15.6) & (z < 5.4) & (z > -9)
    g.clear(coat & fc & ~m & (y > 17))
    g.fill(g.pick("^Head") & fc & (y > 16.4), "Head", "D08C50")
    g.fill(g.pick("^Head$") & (y > 16.4) & (z < -5.0), col="F0C08A")
    # whale body under the coat gets its joints
    b_ = (g.id > 0)
    k_ = np.full(g.shape, -1)
    for j in J:
        k_ += y < j
    for s_ in range(4):
        g.id[b_ & (k_ == s_)] = g.piece(f"SpineV1_{s_}")
    # domed tuft of hair, falling over the brow in locks
    an = np.arctan2(ax, y - 13)
    e_ = ell(g, (0, 13.0, 9.6), (9.4, 9.6, 8.8))
    for low, shrink, c1 in ((6.4, 0.0, wool), (11.0, -0.9, wl)):
        jag = 3.6 * tri(an / math.pi * 7 + (0.5 if shrink else 0))
        tf = (e_ <= (1 - shrink * 0.12) ** 2) & (z > low - jag + 1.6)
        g.fill(tf, "Head_tuft", c1)
        g.fill(tf & (z < low - jag + 1.6 + 1.6 * g.h), col=wt)
    tf = g.pick("tuft")
    g.fill(tf & (e_ < 0.97) & (z < 9.0) & (z > 6.4) & g.skin(), col=wd)
    # snow on the back
    tz = np.max(np.where(g.id > 0, z, -99), axis=2)[:, :, None]
    edge = 0.62 + 0.10 * np.sin(y * 0.9) + 0.05 * np.sin(y * 2.1)
    wid = np.interp(y, [-21, -12, 0, 8, 12], [2.4, 6.0, 8.4, 7.0, 3.0]) + 1.3 * np.sin(y * 1.05) + 0.8 * np.sin(y * 2.3)
    sn = (y > -21) & (y < 11) & (ax < wid) & (z > tz - 1) & (z <= tz + 1.9 * np.sqrt(np.clip(1 - (ax / np.maximum(wid, 0.1)) ** 2, 0, 1)) + 0.4) & (tz > 0)
    for s_ in range(-1, 4):
        g.fill(sn & (k_ == s_), "Head_snow" if s_ < 0 else f"SpineV1_{s_}_snow", "FFFFFF")
    g.fill(sn & (ax > wid - 1.2), col="CFE6F8")
    sn2 = g.ball((0, 12.6, 18.4), (5.6, 5.4, 2.2), "Head_snow", "FFFFFF")
    # icicles on the fringe
    for a in (-15.5, -11.6, -7.8, -4.2, 0.0, 4.4, 8.4, 12.6):
        o = np.nonzero((np.abs(y[0, :, 0] - a) < 0.6))[0]
        if not len(o):
            continue
        j = o[0]
        q = np.argwhere(g.pick("^(Head|SpineV)")[:, j, :] & (x[:, j, :] > 5))
        if not len(q):
            continue
        i, kk = q[np.lexsort((-q[:, 0], q[:, 1]))[0]]
        px, pz = x[i, j, kk], z[i, j, kk]
        cone(g, (px, a, pz + 1), (px, a, pz - 4.6 - 1.2 * (abs(a) % 3 > 1.5)), 1.35, seg(a, J).replace("Spine1", "SpineV1"), ("E6F8FF", "9ED8F5", "9ED8F5", "D6F2FF"), tip=0.5, over=False)
    # trunk
    P = smooth([(0, 24, -1.6), (0, 29, -3.2), (0, 31.6, -8.0), (0, 32.6, -12.4), (0, 36.0, -13.6)], 5)
    t = g.tube(P, np.linspace(4.6, 2.3, len(P)), "Snout", "D08C50")
    sgm = np.zeros(g.shape)
    best = np.full(g.shape, 9e9)
    for i, p in enumerate(P):
        d = (y - p[1]) ** 2 + (z - p[2]) ** 2
        sgm[d < best] = i
        best = np.minimum(best, d)
    g.fill(t & (sgm % 3 == 0), col="A8652F")
    g.fill(t & (sgm >= len(P) - 2), col="F4B49A")
    # tusks
    P = smooth([(5.0, 21, -6.4), (7.6, 26.6, -10.6), (9.6, 33, -11.4), (10.0, 38.0, -7.4), (8.4, 38.6, -1.4), (6.4, 35.6, 1.6)], 5)
    t = g.tube(P, np.interp(np.arange(len(P)), [0, 8, len(P) - 1], [2.5, 2.3, 0.8]), "Horn_tusk", "F4EBD6")
    g.fill(t & (y < 24), col="D8C49C")
    g.fill(t & (y > 26) & (z < -11.4), col="DCCBA8")
    # flippers and flukes
    fin(g, (11, 3.4, -8.0), (0.82, -0.2, -0.54), Y, [(-2, 3.4), (4, 3.6), (9.6, 0.4), (12, -4.4), (9.6, -6.6), (4, -5.2), (-2, -3.4)], "Fin_pectoral_L", bare, thick=2, rim="BFE6F8", rimw=0.5, over=True)
    E.flukes(g, -24.5, 4.0, 15.5, 11, "SpineV1_4", bare, rim="D6F2FF", under="6C647C", thick=3)
    # face: smile, ears of wool
    mouth(g, 19.5, lambda t: -6.2 + max(0, 23 - t) * 0.5, "4A2A20")
    dots(g, g.pick("^Head$"), [(20.0, -3.4, 1.4)], "E8907A")
    e_ = g.ball((13.0, 11.6, 3.4), (2.4, 3.6, 5.0), "Head_ear", wl)
    g.fill(e_ & (z < 1.0), col=wt)
    both(g)


# ------------------------------------------------------------------------------------------------ Trojan Seahorse
def trojan(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    wood, wl, wd, line_ = "B87C44", "D6A262", "8E5A30", "5E3820"
    bz, bzl, bzd = "D29A3C", "FFD884", "8A5A20"
    # neck, chest and belly along a curve; square planks
    def along(pts, n=7):
        P = smooth([(0, a, b) for a, b in pts], n)[:, 1:]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        best, s, sd = np.full(y.shape[1:], 9e9), np.zeros(y.shape[1:]), np.zeros(y.shape[1:])
        yy, zz = y[0], z[0]
        for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
            d = b - a
            q = max(d @ d, 1e-9)
            t = np.clip(((yy - a[0]) * d[0] + (zz - a[1]) * d[1]) / q, 0, 1)
            e = np.hypot(yy - a[0] - t * d[0], zz - a[1] - t * d[1])
            c = e < best
            best[c], s[c] = e[c], (L[i] + t * (L[i + 1] - L[i]))[c]
            sd[c] = np.sign(d[0] * (zz - a[1]) - d[1] * (yy - a[0]))[c]
        return best[None] + 0 * x, s[None] + 0 * x, L[-1], sd[None] + 0 * x
    d, s, L, sd = along([(-0.5, 18), (-3.4, 11.5), (-2.4, 4), (-1.0, -3), (-2.6, -10), (-6.6, -15.0)])
    R = np.interp(s / L, [0, 0.2, 0.42, 0.62, 0.8, 1], [5.8, 5.8, 9.8, 10.8, 7.0, 4.2])
    W = np.interp(s / L, [0, 0.2, 0.42, 0.62, 0.8, 1], [5.0, 5.2, 8.8, 9.6, 6.4, 4.0])
    m = ((d / R) ** 5 + (ax / W) ** 5 <= 1) & (s < L - 0.01) & (s > 0.01)
    g.fill(m, "SpineV1_1", wood)
    lev = np.floor((z - g.lo[2]) / g.h).astype(int)
    for i, c in enumerate((wood, wl, "C48A4E")):
        g.fill(m & (lev // 4 % 3 == i), col=c)
    g.fill(m & (lev % 4 == 0), col=line_)
    o = outer(g) & m
    g.fill(o & (lev % 4 == 2) & (np.abs(d - (R - 2.0)) < 0.55 * g.h), col=bzl)
    g.fill(m & (s < L * 0.27), "SpineV1_0")
    # jointed rings of the tail
    P = [(-6.0, -13.6), (-7.4, -17.6), (-4.0, -20.0), (3, -20.2), (9.4, -18.4), (11.8, -13.6), (8.6, -10.0), (5.2, -12.6)]
    d2, s2, L2, _ = along(P)
    k = np.floor(s2 / 3.6).astype(int)
    r2 = np.interp(s2 / L2, [0, 0.5, 1], [4.2, 3.2, 2.0]) + np.where(s2 % 3.6 < 1.0, -1.1, 0.3)
    t = (np.hypot(d2, ax) <= r2) & (g.id == 0)
    g.fill(t, "SpineV1_2", wl)
    g.fill(t & (k % 2 == 0), col="E8BE80")
    g.fill(t & (s2 % 3.6 < 1.0), col=bzd)
    g.fill(t & (s2 > L2 * 0.55), "SpineV1_3")
    # platform on four wheels
    pf = g.box((-9.4, -15, -25.4), (9.4, 14.4, -22.6), "SpineV1_1_cart", "7E4C2A")
    g.fill(pf & (np.floor((y + 15) / 4.2) % 2 == 0), col="95603A")
    g.fill(pf & ((y + 15) % 4.2 < 0.9), col=line_)
    g.fill(pf & ((ax > 8.4) | (y < -14) | (y > 13.4)) & (np.abs(z + 24) < 0.6), col=bz)
    for wn, a in ((2, -9.6), (1, 9.0)):  # Wheel1 in front, Wheel2 behind: parts of their own, the Animator turns them
        q = np.hypot(y - a, z + 26.4)
        w = (q <= 5.5) & (ax >= 9.6) & (ax <= 12.6)
        g.fill(w, f"Wheel{wn}_0", wl)
        g.fill(w & (q > 4.3), col=bz)
        th = np.arctan2(z + 26.4, y - a)
        g.fill(w & (q < 4.3) & (np.abs(np.sin(2 * th)) > 0.62), col=wd)
        g.fill(w & (q < 4.3) & (np.abs(np.sin(2 * th)) > 0.92), col=line_)
        g.fill(w & (q < 1.6), col=bzl)
        g.fill((q < 1.5) & (ax > 12.6) & (ax < 13.7), f"Wheel{wn}_0", bz)
        g.fill((q < 1.2) & (ax < 9.6), "SpineV1_1_cart", wd)
    # head like a carved horse
    h, v = loft(g, [(-6, 22.0, 4.2, 4.6, 4.6), (-2, 22.6, 5.6, 5.8, 6.2), (4, 22.4, 5.6, 5.4, 6.0), (8, 21.0, 4.4, 4.0, 4.2), (13, 19.8, 3.2, 2.7, 2.8), (17, 19.6, 3.0, 2.5, 2.6)], "Head", wood, p=4)
    g.fill(h & (np.floor(z / 3.4) % 2 == 0), col=wl)
    g.fill(h & (z % 3.4 < 0.9) & (y < 9), col=line_)
    sn = h & (y > 8.6)
    g.fill(sn, col=wl)
    g.fill(sn & (np.floor(y) % 3 == 0), col=wood)
    tip = (y > 16.4) & (y < 19.4) & (np.maximum(ax, np.abs(z - 19.6)) < 3.8)
    g.fill(tip, "Snout_ring", bz)
    g.fill(tip & (y > 18.4) & (np.maximum(ax, np.abs(z - 19.6)) < 2.0), col="3A2214")
    g.fill(tip & (y < 17.6), col=bzl)
    jw = outer(g) & h
    g.fill(jw & (np.hypot(y + 2.6, z - 18.6) < 2.4), col=bz)
    g.fill(jw & (np.hypot(y + 2.6, z - 18.6) < 1.1), col=bzl)
    band = h & g.skin() & (np.abs(y - 8.2) < 0.9)
    g.fill(band, col=bz)
    # ears and a small bronze crown
    for a, b_, c in (((3.2, -1.8, 27.4), (4.6, -3.2, 33.0), 1.9),):
        cone(g, a, b_, c, "Head_ear", (wood, wl, bzl), tip=0.6)
    for a in (5.0, 2.0):
        cone(g, (0, a, 27), (0, a - 1.0, 31.6 if a > 3 else 33.6), 1.5, "Crown", (bz, bz, bzl), tip=0.6)
    # rope mane: thick twisted strands down the neck
    P = smooth([(0, -4.4, 28.4), (0, -7.6, 24), (0, -8.8, 18), (0, -10.4, 12), (0, -12.4, 7)], 3)
    for i, p in enumerate(P):
        nm = "Head_mane" if p[2] > 16 else "SpineV1_0_mane"
        g.ball(p, (3.0, 2.8, 2.1), nm, ("E6CC92", "B8935A")[i % 2])
        if i % 2 == 0:
            g.tube([p, p + np.array((2.8, -1.6, -3.2))], [1.3, 1.0], nm, "CDAE72" if i % 4 else "E6CC92")
    # teal banner over the back, with a golden hem and a wave on it
    tq, tqd = "2FA39B", "1C7A78"
    cl = nd.binary_dilation(m, np.ones((3, 3, 1)), iterations=1) & ~m & (y < -2.2 - 0.0 * z) & (z < 7.0) & (z > -8.6 + 2.6 * tri((y + 12) / 5.0)) & (g.id == 0)
    g.fill(cl, "SpineV1_1_banner", tq)
    g.fill(cl & (z < -7.0 + 2.6 * tri((y + 12) / 5.0)), col=bzl)
    g.fill(cl & (y > -3.4), col=bzl)
    g.fill(cl & (z > 5.6), col=bzl)
    oc = outer(g) & cl
    g.fill(oc & (np.abs(z - (0.2 + 1.3 * np.sin(y * 1.0))) < 0.7) & (y < -4), col="E8FFF4")
    f = fin(g, (0, -11.6, 3.4), (0, -1, 0.10), Z, [(0, 3.6), (4.2, 5.2), (8.4, 3.6), (13.0, 5.6), (10.0, 0.6), (12.6, -4.6), (8.2, -5.6), (4.0, -3.8), (0, -4.6)], "Fin_dorsal", tq, thick=2, rim=bzl, rays=0, over=False, round_=False)
    # hatch with eyes in the dark
    cy, cz = g.pos(g.at(0, 3.0, -2.6))[1:]
    fy, fz = np.abs(y - cy) / g.h, np.abs(z - cz) / g.h
    inside = (fy < 4.5) & (fz < 4.5)
    frame = (fy < 5.6) & (fz < 5.6) & (ax > 6) & (ax < 10.3)
    g.fill(frame, "SpineV1_1_hatch", bz)
    g.fill(frame & (fy > 4.6) & (fz > 4.6), col=bzl)
    g.clear(inside & (ax > 8.6))
    g.fill(inside & (ax <= 8.6) & (ax > 5.6), "SpineV1_1_hatch", "24141C")
    face = inside & (ax <= 8.6) & (ax > 8.6 - 1.05 * g.h)
    stamp(g, (".........", "...YY.YY.", "...YY.YY.", ".........", ".YY.YY...", ".YY.YY...", "........."), {"Y": ("FFF08A", 1), "K": "24141C"}, (cy, cz), face)
    # the red bow
    red, rd = "E63C46", "A81E34"
    nk = (nd.binary_dilation(m, np.ones((3, 3, 1))) & (np.abs(s - L * 0.17) < 1.7))
    g.fill(nk, "SpineV1_0_bow", red)
    c = (0, 5.4, 12.4)
    g.ball(c, (2.0, 2.0, 2.2), "SpineV1_0_bow", rd)
    lp = g.ball((5.2, 6.0, 14.0), (4.4, 1.7, 3.2), "SpineV1_0_bow", red)
    g.fill(lp & (((x - 5.4) / 2.4) ** 2 + ((z - 14.0) / 1.5) ** 2 < 1), col=rd)
    g.tube([(0.8, 6.2, 11.6), (3.4, 7.4, 6.4)], [1.1, 1.9], "SpineV1_0_bow", red, flat=(1, 1.4, 1))
    both(g)


TWEAKS = {
    "Eggshell Fry": hand("side", (-17, -27, -19), (17, 14, 21), fry, side(4.4, 5.0, 3.9, "3E9C6A"), tones=FLAT),
    "Snowball Blenny": hand("side", (-21, -25, -14), (21, 21, 21), snowball, side(5.6, 4.4, 3.9, "3C98E6"), res=44, tones=FLAT),
    "Stego Snapper": hand("side", (-14, -27, -13), (14, 21, 21), stego, side(12.2, 1.6, 3.4, "E8A020"), tones=CLEAN),
    "Foghorn Fish": hand("side", (-17, -27, -18), (17, 23, 18), foghorn, side(3.6, 3.2, 3.4, "E8B440"), tones=CLEAN),
    "Toga Shrimp": hand("front", (-20, -13, -24), (20, 15, 28), toga, False, last=toga_last, res=48, tones=FLAT),
    "Igloo Snail": hand("side", (-17, -28, -13), (17, 25, 23), igloo, False, tones=FLAT),
    "Champion Discus": hand("side", (-9, -28, -25), (9, 22, 27), discus, side(10.4, 2.0, 3.8, "3FA79A", x=5, lid=0.3), last=discus_last, tones=FLAT),
    "Peg-Fin Pirate": hand("side", (-16, -32, -18), (16, 22, 25), pirate, px_eye([((-8, 10.4, 1.2), (-1, 0, 0))], 3.4, "2E9E7C"), tones={**CLEAN, "grain": 0.0}),
    "T-Rex Trout": hand("side", (-14, -33, -14), (14, 28, 21), trex, side(12.6, 7.4, 3.4, "FFC22E", x=9), last=trex_last, tones=CLEAN),
    "Storm Drummer": hand("front", (-26, -21, -15), (26, 22, 34), drummer, False, last=drummer_last, tones={**FLAT, "light": 0.3, "crease": 0.35, "edge": 0.4, "rays": 0.0}),
    "Woolly Mammoth Whale": hand("side", (-19, -37, -19), (19, 41, 22), mammoth, side(19.6, 0.6, 3.9, "3E9BD8", x=10), res=66, tones=FLAT),
    "Trojan Seahorse": hand("side", (-14, -23, -32), (14, 21, 35), trojan, side(2.4, 22.8, 3.9, "2FA39B", x=6), res=64, tones=FLAT),
}
