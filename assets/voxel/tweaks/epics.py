"""Epic and Legendary pixel fish. The hand-made ones are drawn in cells (1 unit = 1 voxel at normal detail), nose at +y,
only the side x >= 0 (`both` copies it over), and are shrunk to the usual size at the end (`small`)."""
import importlib.util
import math
import os
import re

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator


def _kit(name):
    s = importlib.util.spec_from_file_location("fish_kit" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


EY = _kit("_eyes")
WHITE = "F4F6FA"


def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float) if isinstance(s, str) else np.asarray(s, float)


def mix(a, b, t):
    return hx(a) * (1 - t) + hx(b) * t


# ------------------------------------------------------------------------------------------------ drawing tools
def loft(g, rows, piece, col, p=2.2, over=True):
    """a body from cross-sections: rows of (y, middle z, half width, height up, height down). Returns (mask, v) with
    v = -1 at the belly .. +1 on the back"""
    r = np.array(sorted(rows), float)
    f = [PchipInterpolator(r[:, 0], r[:, k]) for k in range(1, 5)]
    x, y, z = g.centres()
    yy = np.clip(y[0, :, 0], r[0, 0], r[-1, 0])
    zc, w, up, dn = [np.maximum(q(yy), 0.01 if k else -1e9)[None, :, None] for k, q in enumerate(f)]
    v = np.where(z >= zc, (z - zc) / up, (z - zc) / dn)
    inside = (y >= r[0, 0] - 0.01) & (y <= r[-1, 0] + 0.01)
    m = inside & ((np.abs(x) / w) ** p + np.abs(v) ** p <= 1)
    if not over:
        m &= g.id == 0
    g.fill(m, piece, col)
    return m, v


def cut(g, m, joints, limb="Spine1", tail=""):
    """in front of the first joint = Head, then <limb>_0, _1 ..."""
    y = g.centres()[1]
    k = np.full(g.shape, -1)
    for j in joints:
        k += y < j
    for s in np.unique(k[m]):
        g.id[m & (k == s)] = g.piece(("Head" if s < 0 else f"{limb}_{s}") + tail)


def bands(g, m, v, cols, cuts, wob=0.0, per=0.9):
    """colours from belly to back: len(cols) == len(cuts) + 1"""
    y = g.centres()[1]
    q = v + wob * np.sin(y * per / max(g.h, 1e-9) * g.h)
    k = np.digitize(q, cuts)
    for i, c in enumerate(cols):
        g.fill(m & (k == i), col=c)


def smooth(pts, n=5, closed=False):
    """a round line through the points"""
    p = np.asarray(pts, float)
    q = np.vstack([p[-1], p, p[0], p[1]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


def fin(g, o, U, V, poly, piece, col, thick=1, rim=None, rimw=1.0, rays=0, raycol=None, over=False, round_=True, grad=None, holes=None, **kw):
    """a flat fin in the plane o + a U + b V. poly = [(a, b), ...] from root to root: the closing edge is the root (no rim there).
    rays = how many lines fan out from the root; grad = (inner colour, outer colour)"""
    o, U, V = np.asarray(o, float), np.asarray(U, float), np.asarray(V, float)
    U = U / np.linalg.norm(U)
    n = np.cross(U, V)
    n /= np.linalg.norm(n)
    V = np.cross(n, U)
    poly = np.asarray(poly, float)
    pl = smooth(poly) if round_ else poly
    q = np.stack(g.centres(), -1) - o
    a, b, d = q @ U, q @ V, q @ n
    slab = np.abs(d) <= g.h * 0.5 * np.abs(n).sum() + (thick - 1) * 0.5
    ins = np.zeros(g.shape, bool)
    for (a1, b1), (a2, b2) in zip(pl, np.roll(pl, -1, 0)):
        if b1 != b2:
            ins ^= ((b1 > b) != (b2 > b)) & (a < (a2 - a1) * (b - b1) / (b2 - b1) + a1)
    m = slab & ins
    if not over:
        m &= g.id == 0
    g.fill(m, piece, col, **kw)
    root = (pl[0] + pl[-1]) / 2
    if grad is not None:
        t = np.hypot(a - root[0], b - root[1])
        t = np.clip(t / max(np.hypot(*(pl - root).T).max(), 1e-6), 0, 1)
        k = np.round(t * 4) / 4
        g.col[m] = hx(grad[0]) * (1 - k[m][:, None]) + hx(grad[1]) * k[m][:, None]
    if rays:
        back = root - (pl.mean(0) - root) * 0.35
        w = np.arctan2(b - back[1], a - back[0])
        ends = [math.atan2(*(e - back)[::-1]) for e in (pl[0], pl[-1])]
        lo, hi = min(ends), max(ends)
        if hi - lo > math.pi:  # over the +-180 degree line
            w = np.where(w < 0, w + 2 * math.pi, w)
            lo, hi = hi, lo + 2 * math.pi
        f = ((w - lo) / max(hi - lo, 1e-6) * rays) % 1
        g.fill(m & (f < 0.34), col=raycol if raycol is not None else mix(col, "000000", 0.22))
    if rim is not None:
        e = np.full(g.shape, 1e9)
        for (a1, b1), (a2, b2) in zip(pl[:-1], pl[1:]):
            da, db = a2 - a1, b2 - b1
            L = max(da * da + db * db, 1e-9)
            t = np.clip(((a - a1) * da + (b - b1) * db) / L, 0, 1)
            e = np.minimum(e, np.hypot(a - a1 - t * da, b - b1 - t * db))
        g.fill(m & (e <= rimw * max(g.h, 1)), col=rim)
    return m


Y, Z, X = (0, 1, 0), (0, 0, 1), (1, 0, 0)


def upfin(g, y, z, poly, piece, col, **kw):
    """a fin standing in the middle; poly in (y, z) from (y, z)"""
    return fin(g, (0, y, z), Y, Z, poly, piece, col, **kw)


def outer(g, side=1):
    """mask of the outermost solid cell on the side x > 0 of every (y, z) line"""
    s = g.id > 0
    mid = int(g.at(0, 0, 0)[0])
    top = g.shape[0] - 1 - np.argmax(s[::-1], 0)
    m = np.zeros(g.shape, bool)
    j, k = np.nonzero(s.any(0) & (top >= mid))
    m[top[j, k], j, k] = True
    return m


def upper(g):
    """the highest solid cell of every (x, y) column"""
    s = g.id > 0
    top = g.shape[2] - 1 - np.argmax(s[:, :, ::-1], 2)
    m = np.zeros(g.shape, bool)
    i, j = np.nonzero(s.any(2))
    m[i, j, top[i, j]] = True
    return m


def dots(g, m, pts, col, squeeze=1.0, **kw):
    """round spots on the side: pts = (y, z, r)"""
    x, y, z = g.centres()
    s = outer(g) & m
    for a, b, r in pts:
        g.fill(s & (((y - a) * squeeze) ** 2 + (z - b) ** 2 <= max(r, 0.5 * g.h) ** 2 + 0.1), col=col, **kw)


def line(g, m, pts, col, w=0.55, bent=True, **kw):
    """a painted line on the side of the fish, through (y, z) points"""
    x, y, z = g.centres()
    q = smooth(pts, 6) if bent else np.asarray(pts, float)
    d = np.full(g.shape, 1e9)
    for (a1, b1), (a2, b2) in zip(q[:-1], q[1:]):
        da, db = a2 - a1, b2 - b1
        t = np.clip(((y - a1) * da + (z - b1) * db) / max(da * da + db * db, 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(y - a1 - t * da, z - b1 - t * db))
    hit = outer(g) & m & (d <= max(w, 0.55 * g.h))
    g.fill(hit, col=col, **kw)
    return hit


def mouth(g, y0, zf, col, th=1, dent=0, pick=r"^Head"):
    """a mouth line round the snout for y >= y0: zf(y) = its height. dent = carve it that deep"""
    x, y, z = g.centres()
    zz = np.vectorize(zf)(y[0, :, 0])[None, :, None]
    m = g.skin() & g.pick(pick) & (y >= y0) & (z <= zz + 0.5 * g.h) & (z > zz + (0.5 - th) * g.h)
    g.fill(m, col=col)
    return m


def teeth(g, y0, zf, col="FFFFFF", step=2, off=0, pick=r"^Head"):
    """single white teeth on the row at height zf, all round the snout"""
    m = mouth(g, y0, zf, col, pick=pick)
    x, y, z = g.centres()
    i = np.floor((np.abs(x) - y) / g.h / step + off).astype(int)
    return m & (i % 2 == 0)


def socket(g, y, z, r, col, x0=1.0):
    """a darker ring where the eye will sit, so that it stands out from the head"""
    x, yy, zz = g.centres()
    g.fill(outer(g) & g.pick("^(Head|Spine|Snout)") & ((np.abs(yy - y) ** 2.5 + np.abs(zz - z) ** 2.5) ** 0.4 <= r + 1.45), col=col)


def gape(g, y0, zf, slope, inside, tooth="FFFFFF", upper_=2, lower_=2, pick="^Head", step=2, off=0.0, lip=None, most=99):
    """opens the mouth: a wedge from y0 to the nose, round zf(y), half as high as slope * (y - y0); teeth on its rim"""
    x, y, z = g.centres()
    zz = np.vectorize(zf)(y[0, :, 0])[None, :, None]
    hd = g.pick(pick)
    skin = hd & g.skin()
    d = np.minimum(slope * (y - y0), most)
    w = hd & (y > y0) & (np.abs(z - zz) <= d)
    g.clear(w)
    st = nd.generate_binary_structure(3, 1)
    inn = nd.binary_dilation(w, st) & (g.id > 0) & hd
    if lip:
        g.fill(nd.binary_dilation(w, st, iterations=2) & skin & ~w, col=lip)
    g.fill(inn & ~(skin & (g.skin())) | inn & ~skin, col=inside)
    i = np.floor((np.abs(x) - y) / g.h / step + off).astype(int) % 2 == 0
    rim = w & nd.binary_dilation(skin & ~w, st, iterations=1) | w & skin
    if tooth:
        g.fill(rim & w & i & (z - zz >= d - upper_ * g.h) & (d > 1), "Teeth", tooth)
        g.fill(rim & w & ~i & (z - zz <= -d + lower_ * g.h) & (d > 1), "Teeth", tooth)
    return w


def brow(g, y, z, r, col, tilt=0.0, long=None, out=1, piece="Head_brow", th=1):
    """a ridge over the eye at (y, z) with radius r. tilt > 0: lower at the front = fierce. Copied to both sides."""
    n = long or r + 1
    mid = int(g.at(0, 0, 0)[0])
    s = g.id > 0
    done = []
    for a in np.arange(-n, n + 0.01, 0.5 * g.h):
        zz = z + r + 0.7 * g.h - tilt * a
        for t in range(th):
            _, j, k = g.at(0, y + a, zz + t * g.h)
            if not (0 <= j < g.shape[1] and 0 <= k < g.shape[2]):
                continue
            q = np.nonzero(s[mid:, j, k])[0]
            e = np.nonzero(s[mid:, j, max(k - 1, 0)])[0]
            if not len(e):
                continue
            i = max(q.max() if len(q) else 0, e.max() if len(e) else 0) + (1 if out else 0)
            i = min(i, (e.max() if len(e) else i) + 1)
            done.append((i, j, k))
    p = g.piece(piece)
    c = hx(col)
    for i, j, k in set(done):
        for sg in (1, -1):
            q = [mid + sg * u for u in range(max(i - 1, 0), i + 1)]
            for u in q:
                if 0 <= u < g.shape[0]:
                    g.id[u, j, k], g.col[u, j, k], g.mat[u, j, k], g.flat[u, j, k] = p, c, 0, False


def both(g, swap=()):
    """x > 0 to the other side; swap = ((name start, its twin), ...)"""
    n0 = len(g.names)
    g.mirror()
    mid = int(g.at(0, 0, 0)[0])
    for i in range(1, n0):
        for a, b in swap:
            if g.names[i].startswith(a):
                other = g.piece(b + g.names[i][len(a):])
                left = np.zeros(g.shape, bool)
                left[:mid] = True
                g.id[left & (g.id == i)] = other


def eye(y, z, r, x=8, **kw):
    return {"at": [((x, y, z), r, (1, 0, 0)), ((-x, y, z), r, (-1, 0, 0))], "size": 1.0, **{"bulge": 8, **kw}}


def small(g, to=5.0):
    """back to the size of the other fish (a few units)"""
    ids = np.argwhere(g.id > 0)
    k = to / ((np.ptp(ids, 0).max() + 1) * g.h)
    g.h, g.lo = g.h * k, g.lo * k


def tidy(g, least=6):
    """takes loose crumbs away"""
    lab, k = nd.label(g.id > 0, np.ones((3, 3, 3)))
    if k > 1:
        n = nd.sum(np.ones(g.shape), lab, range(1, k + 1))
        for i, s in enumerate(n):
            if s < least:
                g.clear(lab == i + 1)


def hand(view, lo, hi, paint, eye=None, last=None, res=None, **kw):
    """a fish made by hand, in cells"""
    ext = max(b - a for a, b in zip(lo, hi))

    def end(g):
        if last:
            last(g)
        tidy(g)
        small(g)
    return {"blank": (view, lo, hi), "res": res or ext, "paint": paint, "eye": eye, "last": end, **kw}


CALM = {"grain": 0.55, "scales": 0.0, "rays": 0.8, "dither": 0.7}
SCALY = {"grain": 0.7, "scales": 1.0}


# ------------------------------------------------------------------------------------------------ whales
def flukes(g, y, z, w, l, piece, col, rim=None, under=None, thick=2, tilt=0.15):
    p = [(0, 1.5), (w * 0.35, 1.2), (w * 0.8, -l * 0.35), (w, -l * 0.95), (w * 0.72, -l * 0.86), (w * 0.35, -l * 0.62), (0, -l * 0.42)]
    m = fin(g, (0, y, z), X, (0, 1, -tilt), p, piece, col, thick=thick, rim=rim, over=True)
    if under:
        low = m & ~np.roll(m, 1, 2)
        g.fill(low, col=under)
    return m


def orca(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-25, 3.5, 1.6, 1.6, 1.6), (-18, 2.5, 3.6, 3.6, 3.6), (-9, 1, 7.2, 6.8, 7), (3, 0, 9.4, 8.6, 9), (13, 0, 9.4, 8.2, 8.6), (21, -0.6, 8, 6.8, 6.8), (26.5, -1.8, 5.8, 4.4, 4.4), (29.5, -2.6, 3, 2, 2.2)], "Head", "14161E", p=2.4)
    cut(g, m, [8, 0, -8, -15, -21], "SpineV1")
    # white chin and belly, narrow between the flippers, with an arm up the flank
    edge = np.interp(y, [-25, -20, -14, -4, 6, 12, 20, 30], [-2, -0.9, -0.62, -0.62, -0.72, -0.55, -0.42, -0.35])
    g.fill(m & (v < edge), col="F2F5FA")
    g.fill(m & (v < edge - 0.3), col="D9E2EE")
    arm = outer(g) & m & (np.abs(z - (-6.5 + (-3 - y) * 0.62)) < 1.9 - np.maximum(0, -y - 9) * 0.12) & (y < -2) & (y > -14)
    g.fill(arm, col="F2F5FA")
    # shine on the black back
    g.fill(m & (v > 0.62) & (np.abs(x) > 1.5), col="262B3C")
    g.fill(outer(g) & m & (v > 0.40) & (v < 0.56) & (y > -14) & (y < 9), col="323A52")
    # grey saddle behind the fin
    d = np.abs(x) * 0.8 + np.abs(y + 7.5) * 0.75
    g.fill(m & (v > 0.35) & (d < 6.5), col="8E9AB0")
    g.fill(m & (v > 0.35) & (d < 4.0), col="B4BFD0")
    upfin(g, 0, 7, [(5, -1), (3.4, 6), (0.8, 13), (-2.2, 17.5), (-3.6, 17), (-3.4, 11), (-4.4, 5), (-6, -1)], "SpineV1_1_fin", "1A1D28", thick=3, rim="353D55")
    fin(g, (8, 8, -4.5), (0.86, 0, -0.5), Y, [(-2, 3.2), (4, 3.4), (10, 0.5), (12.5, -4), (10.5, -7), (5, -6.4), (-2, -3.2)], "Fin_pectoral_L", "1A1D28", thick=2, rim="353D55")
    flukes(g, -23.5, 3.4, 14, 9, "SpineV1_4", "1A1D28", rim="353D55", under="E8EDF5")
    # the white patch behind and over the eye
    s = outer(g) & g.pick("^(Head|SpineV1_0)")
    u, w = (y - 12.4) * 0.96 + (z - 4.8) * -0.28, (z - 4.8) * 0.96 + (y - 12.4) * 0.28
    g.fill(s & ((u / 4.8) ** 2 + (w / 2.4) ** 2 <= 1), col="FFFFFF")
    mouth(g, 17, lambda t: -4.1 + max(0, 21 - t) * 0.55, "07080D")
    h = teeth(g, 18.5, lambda t: -5.1 + max(0, 21 - t) * 0.55, "F2F5FA")
    g.fill(h, col="FFFFFF")
    both(g)


def beluga(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-23, -1, 1.7, 1.6, 1.6), (-16, 0, 4.2, 3.8, 3.8), (-7, 0.5, 8, 7.4, 7.4), (4, 0, 9.6, 8.4, 8.8), (12, 0, 8.8, 7.8, 8), (17, 0.6, 7.8, 7, 7.6), (22, 0, 6.6, 5, 5.8), (26, -1, 5, 3, 4), (29, -1.4, 3.4, 2, 2.6)], "Head", "F3F8FD", p=2.3)
    cut(g, m, [10, 2, -6, -13, -19], "SpineV1")
    bands(g, m, v, ["BFD3EA", "D9E7F6", "F1F7FD", "FFFFFF"], [-0.72, -0.35, 0.45])
    # the big round melon on the forehead
    g.ball((0, 16.6, 4), (7.2, 7, 7), "Head", "FFFFFF")
    g.fill(g.pick("^Head$") & (z > 1) & (x > 5.5) & (y > 17), col="E8F1FA")
    line(g, g.pick("^Head"), [(14.6, 10), (13.4, 6.5), (13.8, 3.4)], "C7D8EC")
    # beak and smile
    mouth(g, 18.6, lambda t: -2.4 + max(0, 22.5 - t) * 0.6, "C2607E")
    dots(g, g.pick("^Head"), [(14.6, -1.6, 1.6)], "FFB9CC")
    # folds and a low ridge
    for a in (6, -1, -8):
        line(g, m, [(a, -2.5), (a - 1.2, -5), (a - 0.4, -7.5)], "B3C9E2")
    upfin(g, 0, 7, [(4, 0), (2, 1.6), (-6, 1.6), (-10, -1)], "SpineV1_1_ridge", "C7D8EC", thick=3)
    fin(g, (8, 5.5, -4.5), (0.86, 0, -0.5), Y, [(-2, 3), (4, 3.6), (8.5, 1), (9.6, -2.5), (7, -5), (2, -4.6), (-2, -3)], "Fin_pectoral_L", "E3EEFA", thick=2, rim="A9C1DC")
    flukes(g, -21.5, -1, 12, 8, "SpineV1_4", "E3EEFA", rim="A9C1DC")
    # he balances a beach ball on his nose
    q = [x, y - 28.4, z - 6.4]
    ball = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2) <= 5.0
    ax_ = q[2] * 0.9 + q[1] * 0.43
    k = np.floor((np.arctan2(q[1] * 0.9 - q[2] * 0.43, np.abs(q[0])) / math.pi + 0.5) * 3.999).astype(int)
    g.fill(ball & (g.id == 0), "Head_ball", "FFFFFF")
    ball &= g.pick("_ball$")
    for n, cc in enumerate(["FF4A55", "FFFFFF", "FFC928", "2F9BEF"]):
        g.fill(ball & (k == n), col=cc)
    g.fill(ball & (np.abs(ax_) > 4.3), col="FFFFFF")
    socket(g, 18.4, 1.6, 3.4, "BACEE6")
    both(g)


def narwhal(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-24, 1.6, 1.7, 1.7, 1.7), (-17, 0.6, 4, 3.8, 3.8), (-8, 0, 7.6, 7, 7.2), (2, 0, 9, 8, 8.4), (10, 0.4, 8.6, 7.8, 8), (16, 0.4, 7, 6.8, 6.8), (19, 0, 4.8, 5, 5), (20.5, 0, 2.6, 3, 2.8)], "Head", "C8D4E1", p=2.3)
    cut(g, m, [6, -1, -8, -14, -20], "SpineV1")
    bands(g, m, v, ["FFFFFF", "EAF1F9", "C3D1E3", "9FB1CC", "8598BB"], [-0.5, -0.12, 0.3, 0.72], 0.08, 0.7)
    # dapples: dark ones on the back, pale ones low on the side
    r = np.random.RandomState(4)
    for _ in range(30):
        a, b = r.uniform(-19, 13), r.uniform(0.15, 1.25)
        t = r.uniform(0, 1.25)
        sx, sz = 8.4 * math.sin(t), 7.5 * math.cos(t)
        if a > 9 and t > 0.8:
            continue
        near = (x - sx * np.interp(a, [-22, -8, 2, 14], [0.3, 0.85, 1, 0.9])) ** 2 + (y - a) ** 2 + (z - sz * np.interp(a, [-22, -8, 2, 14], [0.3, 0.85, 1, 0.9])) ** 2
        g.fill(near < (0.9 + b * 0.55) ** 2, col="5F7099")
    # the tusk: a twisted golden-white lance
    ty = np.clip((y - 19) / 25, 0, 1)
    rr = 2.4 * (1 - ty) + 0.6 * ty
    zz = 1.6 + ty * 4
    tusk = (y > 18.5) & (y < 44) & (np.hypot(x, z - zz) <= np.maximum(rr, 0.75))
    g.fill(tusk & (g.id == 0), "Horn", "FFF4D2")
    tw = (np.arctan2(z - zz, x) / (2 * math.pi) * 6 + y) % 6 < 2.2
    g.fill(tusk & g.pick("^Horn") & tw, col="D9A94E")
    g.fill(tusk & (y > 41) & g.pick("^Horn"), col="FFFFFF")
    mouth(g, 13.5, lambda t: -3.2 + max(0, 16 - t) * 0.6, "55618A")
    dots(g, g.pick("^Head"), [(9.6, -3.2, 1.5)], "F0B4C4")
    line(g, m, [(6.2, 3), (5, 0), (6, -3)], "7E8FAE")
    upfin(g, -4, 6.4, [(4, 0), (2, 1.8), (-7, 1.4), (-9, -1)], "SpineV1_1_ridge", "566691", thick=3)
    fin(g, (7.4, 2.5, -4.5), (0.84, 0, -0.54), Y, [(-2, 3), (4, 3.4), (8.6, 0.6), (9.8, -3), (7, -5), (2, -4.4), (-2, -3)], "Fin_pectoral_L", "8494B4", thick=2, rim="55618A")
    flukes(g, -22.5, 1.6, 12.5, 8, "SpineV1_4", "7E8FAE", rim="4B5A7D")
    both(g)


# ------------------------------------------------------------------------------------------------ sharks
def tailfin(g, y, z, piece, col, up=13, back=11, low=8, rim=None, thick=2, **kw):
    """the tail of a shark: long upper lobe, short lower one"""
    return upfin(g, y, z, [(3, 1), (-2, up * 0.45), (-back * 0.85, up), (-back * 1.05, up * 0.97), (-back * 0.62, up * 0.42), (-back * 0.42, 0), (-back * 0.62, -low * 0.72), (-back * 0.66, -low), (-back * 0.45, -low * 0.95), (0, -low * 0.4), (3, -1.2)], piece, col, rim=rim, thick=thick, **kw)


def gills(g, y, z, n, col, step=1.9, h=3, pick="^(Head|Spine1_0)"):
    for i in range(n):
        line(g, g.pick(pick), [(y - i * step, z + h - i * 0.2), (y - 0.7 - i * step, z), (y + 0.1 - i * step, z - h + i * 0.2)], col)


def hammerhead(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-22, 0.8, 1.3, 1.6, 1.4), (-15, 0.4, 3, 3.4, 3), (-5, 0, 6.2, 6.4, 5.8), (5, 0, 7.4, 7, 6.6), (13, 0, 6.6, 5.4, 5.4), (19, 0, 6, 3.6, 3.8), (22, 0, 5, 3, 3)], "Head", "6F86B4", p=2.3)
    cut(g, m, [9, 2, -5, -11, -17])
    # the hammer
    q = np.abs(x)
    front = 25.2 - (q / 15) ** 2 * 3.6 + 0.5 * np.cos(q * 0.75)
    back = 18.4 - (q / 15) ** 2 * 0.8
    thick = 3.1 - 0.05 * q
    t = np.abs(y - (front + back) / 2) / ((front - back) / 2)
    ham = (q <= 16.2) & (t ** 4 + (np.abs(z) / thick) ** 3 <= 1)
    ham |= ((q - 14.6) / 2.9) ** 2 + ((y - 20.2) / 3.4) ** 2 + (z / 3.3) ** 2 <= 1
    g.fill(ham, "Head", "6F86B4")
    al = m | ham
    vv = np.where(ham, z / 3, v)
    bands(g, al, vv, ["FFFFFF", "E2E8F2", "6F86B4", "40588C"], [-0.62, -0.2, 0.5], 0.05, 1.2)
    # paler front edge with a row of sensor pores
    lip = ham & g.skin() & (y > front - 1.2) & (z > 0)
    g.fill(lip, col="B7C3D6")
    g.fill(lip & (np.floor(q).astype(int) % 3 == 0) & (q > 2), col="26386A")
    # a stripe over the back
    g.fill(m & (v > 0.86) & (y < 14), col="26386A")
    wave = 1.3 * np.sin(y * 0.72)
    side = m & g.skin() & (y < 7) & (np.abs(v) < 0.75)
    g.fill(side & (np.abs(z - 0.6 - wave) < 1.5), col="38C8E8")
    g.fill(side & (np.abs(z - 0.6 - wave) < 0.55), col="D8FBFF")
    gills(g, 11.5, 0, 4, "3B4763")
    upfin(g, 1, 5.5, [(5, 0), (2.5, 6), (-2, 13), (-4.4, 14), (-4.4, 9), (-3.6, 4), (-5, 0)], "Spine1_1_fin", "4C64A0", thick=2, rim="38C8E8")
    upfin(g, -13.5, 3, [(2, 0), (-1.5, 3.4), (-3.4, 3.4), (-3, 0)], "Spine1_3_fin", "4C64A0", rim="38C8E8")
    upfin(g, -12.5, -3, [(2, 0), (-1.5, -3.4), (-3.4, -3.6), (-3, 0)], "Spine1_3_fin", "4C64A0", rim="38C8E8")
    fin(g, (5.5, 5.5, -3.2), (0.88, 0, -0.47), Y, [(-2, 3.4), (4, 1.6), (11, -5), (10.6, -7.4), (5, -5.6), (-2, -3.2)], "Fin_pectoral_L", "4C64A0", thick=2, rim="38C8E8")
    tailfin(g, -20, 0.6, "Spine1_4", "4C64A0", rim="38C8E8", up=14)
    # mouth under the hammer
    mo = g.skin() & g.pick("^Head$") & (z < -1) & (((x / 5.4) ** 2 + ((y - 16.6) / 3.2) ** 2) <= 1)
    g.fill(mo, col="8E2338")
    g.fill(mo & ((x / 5.4) ** 2 + ((y - 16.6) / 3.2) ** 2 > 0.55) & (np.floor(x + y).astype(int) % 2 == 0), col="FFFFFF")
    both(g)


def tiger(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-23, 1.6, 1.4, 1.7, 1.5), (-15, 1, 3.8, 4, 3.8), (-5, 0.4, 7.4, 7.6, 7.2), (6, 0, 9, 8.8, 8.2), (15, 0, 9, 7.6, 7.6), (21, -0.4, 8.2, 5.8, 6.2), (25, -0.8, 6.6, 3.8, 4.4), (26.5, -1, 4.6, 2.4, 3)], "Head", "7F8AA3", p=2.7)
    cut(g, m, [8, 0, -7, -13, -19])
    bands(g, m, v, ["FFFFFF", "DFE6F0", "8B98B2", "6C7995", "586582"], [-0.55, -0.22, 0.32, 0.76], 0.05, 1.1)
    # tiger stripes: long wedges from the back down the side
    sk = m & g.skin()
    for i, a in enumerate(np.arange(11, -22, -4)):
        low = -0.12 if i % 2 == 0 else 0.22
        bend = (1 - v) * 1.6
        w = 1.05 * np.clip((v - low) / 0.6, 0, 1) + 0.2
        g.fill(sk & (v > low - 0.05) & (np.abs(y - a + bend) < w + 0.8), col="FF9A3C")
        g.fill(sk & (v > low) & (np.abs(y - a + bend) < w), col="252A3C")
    gills(g, 13.4, -1.4, 4, "3A4460")
    upfin(g, 1, 7.4, [(6, -1), (3, 5.6), (-2.4, 12), (-5, 12.6), (-4.8, 8), (-4, 3.4), (-6, -1)], "Spine1_1_fin", "6C7995", thick=2, rim="333C56")
    upfin(g, -13.5, 4.2, [(2, 0), (-1.5, 3.4), (-3.4, 3.4), (-3, 0)], "Spine1_3_fin", "6C7995", rim="333C56")
    upfin(g, -12.5, -2.6, [(2, 0), (-1.5, -3.2), (-3.4, -3.4), (-3, 0)], "Spine1_3_fin", "6C7995", rim="333C56")
    fin(g, (7.4, 6.5, -4.4), (0.88, 0, -0.47), Y, [(-2, 3.6), (4, 1.6), (12, -5), (11.4, -7.6), (5, -6), (-2, -3.4)], "Fin_pectoral_L", "6C7995", thick=2, rim="333C56")
    tailfin(g, -21, 1.6, "Spine1_4", "6C7995", rim="333C56", up=15, back=12, low=9)
    # a big toothy grin
    zf = lambda t: -3.6 + max(0, 20.5 - t) * 0.5  # noqa: E731
    mouth(g, 15.5, zf, "FFFFFF")
    g.fill(mouth(g, 15, lambda t: zf(t) - 1, "7A1C30", th=2), col="7A1C30")
    g.fill(teeth(g, 16, lambda t: zf(t) - 1, "7A1C30"), col="FFFFFF")
    socket(g, 18.6, 1.8, 3.4, "586582")
    g.fill(outer(g) & g.pick("^Head") & (np.abs(y - 24) < 0.8) & (np.abs(z - 1.2) < 0.7), col="252A3C")
    both(g)


def whale_shark(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-26, 1.4, 1.6, 1.8, 1.6), (-18, 1, 4, 4, 3.8), (-7, 0.4, 8, 7.4, 7), (5, 0, 10.4, 8.4, 7.8), (15, 0, 11.4, 7.4, 7.4), (23, 0, 11.4, 5.6, 6), (27, 0, 10.4, 4.2, 4.8), (28.6, 0, 9, 3, 3.6)], "Head", "2A5288", p=2.9)
    cut(g, m, [9, 0, -8, -15, -21])
    bands(g, m, v, ["FFFFFF", "D7E6F6", "3E74B4", "2C5A98", "1F447C"], [-0.5, -0.16, 0.3, 0.74], 0.05, 1.0)
    sk = m & g.skin() & (v > -0.06)
    # checkerboard: pale lines across the back with a dot in every square
    bar = np.abs(((y + 60) % 6) - 3) < 0.5
    body = (y < 13)
    g.fill(sk & bar & body & (v > 0.02), col="A9CBEE")
    dx = np.abs(((np.abs(x) + 1.8) % 4.4) - 2.2)
    dz = np.abs(((z + 2.0) % 4.0) - 2.0)
    top = v > 0.72
    mid = np.abs(((y + 57) % 6) - 3) < 1.05
    g.fill(sk & body & mid & np.where(top, dx < 1.0, dz < 1.0), col="FFFFFF")
    # small dots on the head
    r = np.random.RandomState(7)
    up = upper(g) & g.pick("^Head$") & (y > 13)
    pts = []
    for _ in range(400):
        a, b = r.uniform(0, 10.5), r.uniform(13.5, 27)
        if all(math.hypot(a - c, b - d) > 2.9 for c, d in pts):
            pts.append((a, b))
    for a, b in pts:
        g.fill(up & (np.abs(x - a) < 0.55) & (np.abs(y - b) < 0.55), col="EAF4FF")
    gills(g, 13.8, -0.6, 4, "15305C", h=3.4)
    upfin(g, -6, 6, [(6, -1), (3, 5), (-2.4, 10), (-5, 10.4), (-4.4, 6), (-4, 3), (-5, -1)], "Spine1_2_fin", "2C5A98", thick=2, rim="9CC4EC")
    upfin(g, -16.5, 4, [(2, 0), (-1.5, 3.6), (-3.4, 3.4), (-3, 0)], "Spine1_3_fin", "2C5A98", rim="9CC4EC")
    f = fin(g, (9, 5.5, -4), (0.9, 0, -0.43), Y, [(-2, 4), (5, 2.4), (14, -5), (13.4, -8), (6, -6.4), (-2, -4)], "Fin_pectoral_L", "2C5A98", thick=2, rim="9CC4EC")
    g.fill(f & (np.floor(x).astype(int) % 4 == 1) & (np.floor(y).astype(int) % 4 == 1), col="FFFFFF")
    tailfin(g, -24, 1.4, "Spine1_4", "2C5A98", rim="9CC4EC", up=15, back=12, low=9)
    # the wide friendly mouth at the very front
    g.fill(g.skin() & g.pick("^Head$") & (y > 21) & (np.abs(z + 1.6) < 1.05), col="173056")
    g.fill(g.skin() & g.pick("^Head$") & (y > 27) & (np.abs(z + 1.6) < 1.05) & (np.abs(x) < 8.2), col="E07A92")
    g.fill(g.skin() & g.pick("^Head$") & (y > 26) & (np.abs(z - 1.5) < 0.6) & (np.abs(np.abs(x) - 5) < 0.9), col="15305C")
    both(g)



def sawfish(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-24, 0.8, 1.3, 1.6, 1.4), (-16, 0.5, 3.2, 3, 2.6), (-6, 0, 6.4, 5.4, 4), (3, 0, 9.4, 6.4, 4.2), (9, 0, 9, 6.4, 4), (14, -0.4, 6.6, 4.8, 3.4), (18, -1, 3.6, 2.6, 2.2)], "Head", "B8A070", p=2.4)
    cut(g, m, [6, -1, -8, -14, -20])
    bands(g, m, v, ["FFF6DC", "F0DDB0", "C49E62", "A67F48", "8A6636"], [-0.5, -0.12, 0.32, 0.74], 0.06, 0.9)
    # sandy spots on the back
    r = np.random.RandomState(3)
    up = m & g.skin() & (v > 0.35)
    for _ in range(26):
        a, b, c = r.uniform(0, 7), r.uniform(-19, 11), r.uniform(0.7, 1.25)
        g.fill(up & (np.hypot(x - a, y - b) < c), col="6B4B26")
    for a, b, c in [(8, -1.2, 1.5), (3.6, 0.6, 1.7), (-1, -0.9, 1.5), (-5.2, 0.5, 1.5), (-9.4, -0.6, 1.25), (-13, 0.4, 1.1)]:  # golden rings along the side
        d = np.hypot(y - a, z - b)
        side = m & g.skin() & (np.abs(v) < 0.8)
        g.fill(side & (d < c + 0.8), col="FFD24A")
        g.fill(side & (d < c - 0.4), col="7A4E22")
    for a in (11, 8.4, 5.8, 3.2, -6.4, -8.8):  # thorns down the back
        t = np.interp(a, [-24, -16, -6, 3, 9, 14], [2.4, 3.5, 5.4, 6.4, 6.4, 4.4])
        g.tube([(0, a, t - 0.6), (0, a - 1.2, t + 1.9)], [1.3, 0.5], "Head_thorn" if a > 6 else "Spine1_0_thorn" if a > 0 else "Spine1_1_thorn" if a > -8 else "Spine1_2_thorn", "FFF2D0")
    # the saw: a long flat blade with big white teeth
    t = np.clip((y - 15) / 24, 0, 1)
    w = 3.4 - 1.0 * t
    blade = (y > 15) & (y < 38.6) & (np.abs(z + 0.9) < 1.05) & (np.abs(x) <= np.where(y > 36.6, 1.6, w))
    g.fill(blade, "Snout", "D8BE8C")
    g.fill(blade & (np.abs(x) < 0.9), col="A67F48")
    g.fill(blade & (np.abs(x) >= w - 1), col="F0DDB0")
    g.fill(blade & (np.floor(y).astype(int) % 6 == 0), col="FFD24A")
    k = np.floor(y - 17).astype(int)
    tooth = (y > 17) & (y < 37) & (np.abs(z + 0.9) < 0.55) & (np.abs(x) > w - 0.6) & (np.abs(x) < w + np.where(k % 4 == 0, 4.6, np.where(k % 4 == 1, 3.4, 0)))
    g.fill(tooth & (g.id == 0), "Snout_teeth", "FFFFFF")
    upfin(g, -3, 4.6, [(4, 0), (1.8, 5), (-2, 9.6), (-4.4, 10), (-4, 5), (-4.4, 0)], "Spine1_1_fin", "B08A50", thick=2, rim="6B4B26")
    upfin(g, -14, 2.4, [(3, 0), (1, 4), (-2, 7), (-4, 7), (-3.4, 3), (-3.6, 0)], "Spine1_3_fin", "B08A50", thick=1, rim="6B4B26")
    # wide wings like a ray
    fin(g, (7.4, 4, -1.6), (0.97, 0, -0.24), Y, [(-2, 7), (4, 4.4), (9.4, -2), (9, -4.6), (4, -4.8), (-2, -5)], "Fin_pectoral_L", "B08A50", thick=2, rim="F0DDB0")
    fin(g, (4.4, -10, -1.6), (0.94, 0, -0.34), Y, [(-2, 3.4), (3, 1.4), (5.4, -3), (2, -3), (-2, -3)], "Spine1_2_fin", "B08A50", thick=2, rim="F0DDB0")
    tailfin(g, -21.5, 0.8, "Spine1_4", "B08A50", rim="6B4B26", up=12, back=10, low=5)
    gills(g, 5.4, -1.6, 3, "8A6636", h=1.8)
    mouth(g, 11.5, lambda t: -2.6 + max(0, 14 - t) * 0.5, "6B3A2C")
    socket(g, 11.2, 2.2, 3, "8A6636")
    both(g)


def frilled(g):
    x, y, z = g.centres()
    c = lambda t: 2.6 * np.sin((t + 6) * 0.115)  # noqa: E731
    rows = [(-33, 1.0, 1.2, 1.2), (-24, 2.6, 3, 2.8), (-12, 4.4, 4.6, 4.6), (2, 5.6, 5.4, 5.8), (12, 6, 5.4, 5.8), (18, 6.6, 5.8, 5.6), (24, 6.2, 5, 5), (28, 4.6, 3.6, 3.6), (30, 3, 2.4, 2.4)]
    m, v = loft(g, [(a, float(c(min(a, 14))), w, u, d) for a, w, u, d in rows], "Head", "6A4C44", p=2.4)
    cut(g, m, [11, 5, -1, -7, -13, -19, -25])
    h = float(c(14))
    bands(g, m, v, ["C9A68E", "A8806C", "7A564C", "5C3E3A", "452C2C"], [-0.62, -0.25, 0.3, 0.75], 0.07, 0.8)
    # saddle marks
    g.fill(m & g.skin() & (v > 0.05) & (np.abs(((y + 40) % 6) - 3) < 0.5 + 0.9 * np.clip(v, 0, 1)) & (y < 8), col="452C2C")
    # six ruffled red collars standing off the neck, each one over the next
    for i in range(6):
        a = 17.2 - i * 1.9
        ang = np.arctan2(np.abs(x), z - h)
        rr = np.sqrt((x / 6.4) ** 2 + ((z - h) / 5.9) ** 2)
        wave = 0.07 * np.sin(ang * 8 + i * 1.6)
        ring = (np.abs(y - a + (rr - 1) * 5) < 0.95) & (rr > 0.9) & (rr < 1.34 - i * 0.03 + wave - 0.08 * (i % 2)) & (ang > 0.5)
        g.fill(ring, "Head_frill", ["FF6E62", "B32A3C"][i % 2])
        g.fill(ring & (i % 2 == 0) & (rr > 1.24 - i * 0.03 + wave), col="FF9A88")
    # long low fins at the back
    pts = lambda s, k: [(-14, float(c(-14)) + s * 3), (-19, float(c(-19)) + s * k), (-26, float(c(-26)) + s * (k - 0.4)), (-29, float(c(-29)) + s * 1)]  # noqa: E731
    upfin(g, 0, 0, pts(1, 8), "Spine1_5_fin", "5C3E3A", rim="C96A5C")
    upfin(g, 0, 0, pts(-1, 7.6), "Spine1_5_fin", "5C3E3A", rim="C96A5C")
    upfin(g, -30, float(c(-30)), [(3, 1), (-2, 4), (-9, 5.6), (-10, 3), (-6, 0), (-7, -3), (-3, -3), (3, -1)], "Spine1_6", "5C3E3A", rim="C96A5C")
    fin(g, (5, 4, h - 4), (0.86, 0, -0.5), Y, [(-2, 3), (4, 2), (7.6, -1.6), (6, -4), (-2, -3)], "Fin_pectoral_L", "5C3E3A", thick=2, rim="C96A5C")
    # wide open mouth, full of needles
    gape(g, 19, lambda t: h - 1.6, 0.42, "8E1F33", "FFFFFF", 1, 1, lip="452C2C", most=2.8)
    socket(g, 21.4, h + 2.6, 3, "452C2C")
    both(g)


def ghost_shark(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-30, 4, 0.9, 1, 1), (-20, 1.4, 2.2, 2.4, 2.4), (-8, 0, 5, 5.2, 5), (4, 0, 7.8, 7.6, 7.2), (13, 0, 8.6, 8, 7.8), (19, -0.2, 7.6, 7, 7), (24, -1, 5, 4.6, 4.8), (27, -1.6, 2.8, 2.6, 2.6)], "Head", "DCE8F2", p=2.3)
    cut(g, m, [8, 1, -6, -12, -18, -24])
    bands(g, m, v, ["FFFFFF", "F4F9FF", "D3E4F2", "B4CCE2", "9DB9D6"], [-0.5, -0.05, 0.42, 0.8], 0.08, 0.7)
    # stitched seams that glow: the lateral line and loops on the face
    sk = outer(g) & m
    for p in ([(9, 2), (4, 3.4), (-2, 1.4), (-9, 1.2), (-17, 1.4), (-25, 2.6)], [(9, 2), (10.4, -2.2), (13.6, -5), (18.4, -5), (23, -3.2)], [(10, 5.4), (14.4, 7), (19, 6.4), (23.6, 3)]):
        q = line(g, m, p, "46C8F0", w=0.62)
        g.fill(q & (np.floor(y).astype(int) % 3 != 0), mat=1, flat=True)
        g.fill(q & (np.floor(y).astype(int) % 3 == 0), col="7FA9CC")
    # the tall ghostly fin with a white spine in front, wings and wispy tail: see-through at the ends
    glass = "8CE4FF"
    upfin(g, 3, 6.4, [(4, 0), (3.2, 7), (1.6, 14.4), (-3.6, 11), (-7, 7.6), (-6, 3), (-6, 0)], "Spine1_0_fin", glass, thick=1, mat=2, rim="D8F8FF", rays=6, raycol="5CC4EE")
    g.tube([(0, 6.8, 6), (0, 6.2, 13), (0, 4.4, 21)], [1.3, 1, 0.6], "Spine1_0_spine", "FFFFFF")
    f = fin(g, (7, 4, -3), (0.92, 0, -0.38), Y, [(-2, 4), (5, 4.4), (13, 0), (16, -5.4), (12, -8.4), (8, -6.4), (4, -8), (-2, -4)], "Fin_pectoral_L", glass, thick=1, rim="D8F8FF", rays=7, raycol="5CC4EE", mat=2)
    lo = lambda t: float(np.interp(t, [-30, -20, -8], [4, 1.4, 0]))  # noqa: E731
    upfin(g, 0, 0, [(-6, 3), (-10, 8), (-16, 6.6), (-22, 8.4), (-28, 8.6), (-37, 13), (-31, 5), (-30, 4)], "Spine1_3_fin", glass, mat=2, rim="D8F8FF", rays=0)
    upfin(g, 0, 0, [(-12, -2), (-15, -5), (-20, -3.4), (-26, -2), (-35, 2.4), (-30, 3.6)], "Spine1_4_fin", glass, mat=2, rim="D8F8FF")
    g.fill(g.pick("Spine1_[3-9]_fin$") & (y < -24), "Spine1_5_fin")
    for q in list(g.names):
        if q:
            g.glass[re.sub(r"_(spine|cloud)$", "", q)] = 35
    # a soft ghost smile
    mouth(g, 17, lambda t: -4.4 + max(0, 20.5 - t) * 0.6, "3E6E9E")
    dots(g, g.pick("^Head"), [(13.4, -3.6, 1.5)], "FFC4DA")
    g.fill(outer(g) & g.pick("^Head") & (np.abs(y - 24.6) < 0.8) & (np.abs(z + 0.4) < 0.7), col="3E6E9E")
    socket(g, 17, 1.4, 4, "7FA9CC")
    both(g)



# ------------------------------------------------------------------------------------------------ eels and other long fish
def snake(g, rows, c, piece, col, p=2.2):
    """a long body along the wave c(y): rows of (y, half width, up, down)"""
    r = np.array(sorted(rows), float)
    f = [PchipInterpolator(r[:, 0], r[:, k]) for k in (1, 2, 3)]
    ys = np.arange(r[0, 0], r[-1, 0] + 0.01, 1.0)
    return loft(g, [(t, float(c(t)), *[float(q(t)) for q in f]) for t in ys], piece, col, p)


def ribbon(g, c, y0, y1, base, high, limb, joints, col, rim=None, wave=0.0, per=3.0, thick=1, sg=1, tail="_edge", **kw):
    """a long low fin on the wave c(y) from y0 (front) back to y1; base and high = functions of y; belongs to the spine piece under it"""
    x, y, z = g.centres()
    t = y[0, :, 0]
    cc = np.array([float(c(a)) for a in t])[None, :, None]
    lo = np.array([float(base(a)) for a in t])[None, :, None]
    hi = np.array([float(high(a)) + wave * math.sin(a * 2 * math.pi / per) for a in t])[None, :, None]
    q = (z - cc) * sg
    m = (np.abs(x) <= (thick - 0.4) / 2 * g.h) & (y <= y0) & (y >= y1) & (q > lo) & (q <= hi) & (g.id == 0)
    g.fill(m, "Spine_tmp", col, **kw)
    if rim is not None:
        g.fill(m & (q > hi - 1.15), col=rim)
    cut(g, m, joints, limb, tail)
    return m


def electric_eel(g):
    x, y, z = g.centres()
    c = lambda t: 3.0 * np.sin((t - 6) * 0.13) * np.interp(t, [-30, 8, 20], [1, 1, 0])  # noqa: E731
    J = [11, 5, -1, -7, -13, -19, -25]
    m, v = snake(g, [(-32, 1, 1.4, 1.4), (-22, 2.8, 3.4, 3.2), (-8, 4.8, 5, 5), (6, 6, 5.6, 5.8), (14, 6.8, 6, 6.2), (22, 7.4, 6, 6), (27, 6.4, 4.4, 4.8), (30, 4.4, 2.6, 3.2)], c, "Head", "2E3244", p=2.6)
    cut(g, m, J)
    edge = -0.2 + 0.12 * np.sin(y * 0.8)
    bands(g, m, v, ["FFE94A", "FFC81E", "343A50", "272B3E", "1D2030"], [-0.6, -0.24, 0.35, 0.78], 0.1, 0.8)
    # wavy fin all along the belly, low one on the tail
    ribbon(g, c, 6, -31, lambda t: 0, lambda t: float(np.interp(t, [-32, -28, -10, 6], [3, 7, 8.6, 6])), "Spine1", J, "FFC81E", "FFF6A0", wave=0.7, per=4, sg=-1, thick=1)
    # a lightning bolt along each side
    pts = []
    for i, a in enumerate(np.arange(12, -31, -3.6)):
        pts += [(a, float(c(a)) + 2.9), (a - 1.6, float(c(a - 1.6)) - 0.2), (a - 0.9, float(c(a - 0.9)) + 1.0)] if i % 1 == 0 else []
    line(g, g.pick("^(Spine|Head)"), [(16.5, 2.0)] + pts, "4AF3FF", bent=False, w=0.6, mat=1, flat=True)
    # the tail is a bolt
    e = float(c(-31))
    bolt = [(3, 1.2), (-3, 6), (-3.5, 2.6), (-8, 7), (-7.4, 2.4), (-12, 3), (-6.5, -3.4), (-6, -0.6), (-3, -4), (-2, -1), (3, -1.2)]
    fin(g, (0, -31, e), Y, Z, bolt, "Spine1_6", "FFE23A", thick=3, round_=False, rim="FFF9B8")
    # spark horns and spots behind the mouth
    g.tube([(2.6, 21, 5), (4, 19.6, 8.4), (3, 17.4, 9.6), (4.4, 15.6, 13)], [1.1, 0.9, 0.8, 0.55], "Head_horn", "FFE23A")
    dots(g, g.pick("^Head"), [(14.4, -1.8, 1.7)], "4AF3FF", mat=1, flat=True)
    fin(g, (5.6, 9.6, -2.4), (0.8, 0, -0.6), Y, [(-2, 2.4), (3, 2.6), (6, -0.6), (5, -3.4), (-2, -2.6)], "Fin_pectoral_L", "FFC81E", thick=2, rim="FFF6A0")
    zf = lambda t: -1.6 + max(0, 21 - t) * 0.5  # noqa: E731
    mouth(g, 16.6, zf, "14151F")
    g.fill(teeth(g, 19, lambda t: zf(t) - 1, "FFC81E"), col="FFFFFF")
    socket(g, 20.4, 2, 3.4, "14151F")
    both(g)


def wolf_eel(g):
    x, y, z = g.centres()
    c = lambda t: 2.8 * np.sin((t - 4) * 0.12) * np.interp(t, [-30, 2, 12], [1, 1, 0])  # noqa: E731
    J = [6, 0, -6, -12, -18, -24, -29]
    m, v = snake(g, [(-34, 0.9, 1.4, 1.4), (-24, 2.4, 3, 3), (-10, 4.6, 4.8, 5), (2, 6.4, 6, 6.6), (8, 7.4, 6.6, 7), (12, 7.4, 6.4, 6.8)], c, "Head", "8E93A6", p=2.3)
    cut(g, m, J)
    # a big lumpy head: brow, cheeks, thick lips
    k = g.ball((0, 14.6, 1), (8.8, 8.6, 9), "Head", "9BA0B2")
    for q, r in [((5.4, 17.6, -3.2), (4.6, 4.2, 4.2)), ((0, 21, -1.4), (6.4, 3.6, 3.6)), ((0, 17, 7.6), (5, 5.4, 4)), ((0, 20, -6), (6, 4, 3))]:
        k |= g.ball(q, r, "Head", "9BA0B2")
    vv = np.where(k, (z - 0.5) / 9, v)
    al = m | k
    bands(g, al, vv, ["E8EAF2", "C9CDDA", "9CA1B5", "7F859C", "666C85"], [-0.62, -0.28, 0.34, 0.74], 0.08, 0.8)
    # ringed spots on the body, freckles on the head
    for a, b, r in [(4, 1.4, 1.9), (-1.8, -1, 1.6), (-3.6, 3, 1.6), (-8.4, 0.6, 1.7), (-13.6, 1, 1.5), (-18.4, 0.4, 1.3), (-23, 0.4, 1.1), (-27, 0.2, 0.8)]:
        zz = b + float(c(a))
        dots(g, m, [(a, zz, r + 1)], "D9DCE6")
        dots(g, m, [(a, zz, r)], "33374A")
    r = np.random.RandomState(9)
    hs = g.skin() & g.pick("^Head$")
    for _ in range(9):
        a, b = r.uniform(0, 5.5), r.uniform(9, 17)
        g.fill(hs & (z > 4) & (np.hypot(x - a, y - b) < r.uniform(0.7, 1.2)), col="4C5168")
    ribbon(g, c, 7, -33, lambda t: 0, lambda t: float(np.interp(t, [-34, -30, -6, 7], [3.4, 6.4, 10, 8.4])), "Spine1", J, "565C78", "2F3348", wave=0.8, per=5, thick=1)
    ribbon(g, c, -4, -33, lambda t: 0, lambda t: float(np.interp(t, [-34, -30, -6, -4], [3.4, 6, 8, 6])), "Spine1", J, "565C78", "2F3348", wave=0.7, per=5, thick=1, sg=-1)
    f = fin(g, (6.4, 8, -2.6), (0.74, -0.45, -0.5), (0.1, 0.55, 0.8), [(-1, 2.4), (3, 5), (7.4, 5), (9.6, 1), (8.4, -3.4), (4, -4.4), (-1, -2.4)], "Fin_pectoral_L", "7F859C", thick=2, rim="2F3348", rays=6, raycol="565C78")
    # the grumpy mouth with strong teeth
    zf = lambda t: -3.4 - max(0, 21.6 - t) * 0.34  # noqa: E731
    mouth(g, 13.4, lambda t: zf(t) + 1, "C9CDDA", th=4)
    mouth(g, 13.4, zf, "3A2030", th=2)
    g.fill(teeth(g, 15.4, zf, "3A2030"), col="FFFDF0")
    g.fill(teeth(g, 17, lambda t: zf(t) - 1, "3A2030", off=1), col="FFFDF0")
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(y - 22.4) < 0.9) & (np.abs(z - 0.9) < 0.6), col="33374A")
    socket(g, 16.6, 4, 3.4, "565C78")
    both(g)


def wolf_brow(g):
    brow(g, 16.6, 4, 3.5, "565C78", tilt=0.28, long=4.4, out=2)


def lava_eel(g):
    x, y, z = g.centres()
    c = lambda t: 4.2 * np.sin((t - 2) * 0.125) * np.interp(t, [-32, 0, 12], [1, 1, 0])  # noqa: E731
    J = [6, 0, -6, -12, -18, -24, -30]
    m, v = snake(g, [(-36, 0.9, 1.2, 1.2), (-26, 2.6, 3, 3), (-12, 4.6, 5, 5), (0, 6, 6, 6), (8, 7.2, 6.4, 6.6), (13, 8, 6.8, 7)], c, "Head", "3A1210", p=2.4)
    cut(g, m, J)
    # big jaws
    k = g.ball((0, 16, 2), (8.6, 8, 7.4), "Head", "3A1210")
    k |= g.ball((0, 22, 1.4), (7, 6.4, 5), "Head", "3A1210")
    k |= g.ball((0, 19.6, -4.4), (7.4, 8.4, 4), "Head", "3A1210")
    al = m | k
    # cooled plates with lava between them: cells round scattered points
    r = np.random.RandomState(12)
    P = []
    for _ in range(3000):
        t = r.uniform(-34, 28)
        w = r.uniform(0, math.pi)
        R = float(np.interp(t, [-36, -26, -12, 0, 8, 16, 28], [1, 2.8, 4.8, 6, 7, 8.4, 5]))
        q = (R * math.sin(w), t, float(c(min(t, 13))) + R * math.cos(w))
        if all((q[0] - e[0]) ** 2 + (q[1] - e[1]) ** 2 + (q[2] - e[2]) ** 2 > 17 for e in P):
            P.append(q)
    q = np.stack([np.abs(x), y, z], -1)[al]
    d = np.sort(np.linalg.norm(q[:, None, :] - np.array(P)[None], axis=-1), 1)
    gap = np.zeros(g.shape)
    gap[al] = d[:, 1] - d[:, 0]
    zz = np.where(k & ~m, z / 8, v)
    bands(g, al, zz, ["7A2412", "571A14", "3E1414", "2A0F14"], [-0.45, 0.1, 0.62])
    crack = al & (gap < 0.95)
    g.fill(crack, col="FF6A10")
    g.fill(crack & (zz < 0.0) & (gap < 0.8), col="FFB028")
    # a crest of flames down the whole back, small ones below
    fl = lambda t, a, b: float(np.interp(t, [-36, -30, -8, 6, 14, 18], [2, a, b, b + 1.5, b + 3, 8])) + 1.7 * ((-t * 0.21) % 1) * 2 - 1.2  # noqa: E731
    ribbon(g, c, 14, -35, lambda t: 0, lambda t: fl(t, 6, 9), "Spine1", J, "FF7A14", None, thick=1)
    ribbon(g, c, 14, -35, lambda t: 0, lambda t: fl(t, 6, 9) - 2.4, "Spine1", J, "FFC630", None, thick=3)
    ribbon(g, c, 2, -34, lambda t: 0, lambda t: fl(t, 4.4, 6.6) - 0.6, "Spine1", J, "FF7A14", None, thick=1, sg=-1)
    ti = g.pick("_edge$")
    top = ti & ~np.roll(g.id > 0, -1, 2)
    g.fill(top & (z > 0), col="FFE45A")
    # burning tail
    e = float(c(-35))
    fl2 = [(3, 1), (-2, 4), (-6, 9), (-6.4, 4.6), (-11, 6.4), (-9.6, 2), (-14, 0.4), (-9.6, -1.4), (-10.6, -5.4), (-6, -3.4), (-5, -7.4), (-2, -3.4), (3, -1)]
    fin(g, (0, -34.5, e), Y, Z, fl2, "Spine1_6_fire", "FF7A14", thick=1, round_=False, rim="FFE45A")
    fin(g, (0, -34.5, e), Y, Z, [(3, 1), (-3, 3.4), (-9, 1), (-3, -2.6), (3, -1)], "Spine1_6_fire", "FFF08A", thick=3, round_=False, over=True, mat=1, flat=True)
    # horns, fire in the mouth, fierce teeth
    g.tube([(4.6, 13, 7), (6.6, 10.4, 10.6), (7, 6.6, 12.4), (6, 3, 15)], [1.9, 1.5, 1.1, 0.5], "Horn", "3A1A1C")
    hz = g.pick("^Horn$")
    g.fill(hz & (y < 7), col="FF7A14")
    g.fill(hz & (y < 4.6), col="FFE45A")
    gape(g, 15, lambda t: -1.6, 0.46, "FF8A1C", "FFF6DC", 2, 2, lip="2A0F14", most=3.4)
    g.fill(g.pick("^Head$") & (np.abs(x) < 4.5) & (np.abs(z + 1.6) < 4) & (y > 14) & (y < 19) & nd.binary_dilation(g.id == 0), col="FFE45A", mat=1, flat=True)
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(y - 26) < 0.9) & (np.abs(z - 4) < 0.6), col="FFB028")
    socket(g, 19.4, 5, 3.2, "2A0F14")
    both(g)


def lava_brow(g):
    brow(g, 19.4, 5, 3.4, "571A14", tilt=0.42, long=4.4, out=2, th=2)


def hole_eel(g):
    x, y, z = g.centres()
    c = lambda t: 4.0 * np.sin((t - 0) * 0.125) * np.interp(t, [-32, -2, 8], [1, 1, 0])  # noqa: E731
    J = [2, -4, -10, -16, -22, -28]
    m, v = snake(g, [(-36, 0.8, 1, 1), (-26, 2.4, 2.8, 2.8), (-12, 4.6, 5, 5), (0, 6, 6, 6), (6, 7, 6.8, 6.8)], c, "Head", "1C0F33", p=2.2)
    cut(g, m, J)
    k = g.ball((0, 9, 0.6), (8.6, 9, 8.4), "Head", "1C0F33")
    k |= g.ball((0, 16, 0), (8, 6, 7.4), "Head", "1C0F33")
    al = m | k
    zz = np.where(k & ~m, z / 8, v)
    bands(g, al, zz, ["4C2A8A", "33206A", "22154A", "150C30"], [-0.5, -0.05, 0.6], 0.08, 0.8)
    # rings of light that get closer toward the tail, like things falling in
    a, step = -3.0, 5.2
    i = 0
    while a > -36:
        w = 0.62
        h = m & (np.abs(y - a - 0.9 * np.abs(v)) < w)
        g.fill(h, col=["C24BFF", "FF4FC0"][i % 2])
        a -= step
        step *= 0.9
        i += 1
    # stars on the dark skin
    r = np.random.RandomState(5)
    s = outer(g) & al
    for _ in range(26):
        t, b = r.uniform(-24, 12), r.uniform(-4.5, 5)
        dots(g, s, [(t, b + float(c(min(t, 6))), 0.45)], ["FFFFFF", "9FE8FF", "FFC0F0"][r.randint(3)])
    ribbon(g, c, 4, -36, lambda t: 0, lambda t: float(np.interp(t, [-36, -28, -8, 4], [3, 6.4, 9.4, 8])), "Spine1", J, "8A3CF0", "F09AFF", wave=0.8, per=6, thick=1)
    # the mouth is a black hole: a glowing disc of dust round pure black
    R = np.hypot(x, (z + 1.2) * 1.12)
    f = (y > 15.4) & (y < 24)
    g.clear(g.pick("^Head$") & f & (R < 4.9))
    g.fill(g.pick("^Head$") & nd.binary_dilation(g.id == 0, iterations=1) & (R < 6) & (y > 13.6), col="000000", flat=True)
    ring = (R > 4.4) & (R < 6.6) & (np.abs(y - 21.0) < 1.05)
    g.fill(ring, "Mouth", "FF8AE6", mat=1, flat=True)
    g.fill(ring & (R > 5.6), "Mouth", "C24BFF", mat=0, flat=False)
    # the big tilted disc round the neck
    t = z * 0.93 - (y - 1.0) * -0.36
    q = (y - 1.0) * 0.93 + z * -0.36
    D = np.hypot(x, t)
    disc = (np.abs(q) < 0.75) & (D > 9.2) & (D < 14.5)
    ang = np.arctan2(t, x)
    sw = (ang * 3 / math.pi * 2 + D * 0.55) % 2
    g.fill(disc & (g.id == 0), "Head_disc", "8A3CF0")
    disc &= g.pick("_disc")
    g.fill(disc & (sw < 1.0), col="C24BFF")
    g.fill(disc & (D > 11.2) & (D < 12.6), col="FF4FC0")
    g.fill(disc & (D < 10.3), col="FFE6FB")
    g.fill(disc & (D > 13.6) & (sw < 0.7), "Head_disc", "5A2AB8")
    spoke = (np.abs(q) < 0.75) & (D <= 9.4) & (np.minimum(np.abs(x), np.abs(t)) < 0.6)
    g.fill(spoke & (g.id == 0), "Head_disc", "FFE6FB")
    socket(g, 13, 4.6, 3.3, "8A3CF0")
    both(g)


def oarfish(g):
    x, y, z = g.centres()
    c = lambda t: 3.6 * np.sin((t - 2) * 0.12) * np.interp(t, [-34, 4, 14], [1.15, 1, 0])  # noqa: E731
    J = [10, 4, -2, -8, -14, -20, -26]
    m, v = snake(g, [(-36, 0.9, 1.4, 1.4), (-24, 2, 3.6, 3.6), (-8, 3.4, 5.6, 5.6), (8, 4.6, 6.8, 6.8), (16, 5.6, 7, 7), (22, 5.4, 5.8, 6.2), (26, 4.2, 3.6, 4.4), (28, 2.6, 2, 2.6)], c, "Head", "D8E0EA", p=2.5)
    cut(g, m, J)
    bands(g, m, v, ["FFFFFF", "EDF2F9", "CBD6E6", "A4B4CF", "7F92B6"], [-0.6, -0.1, 0.4, 0.8], 0.08, 0.7)
    # long silver rows and dark dashes that get finer toward the tail
    s = outer(g) & m
    cc = np.array([float(c(t)) for t in y[0, :, 0]])[None, :, None]
    for b in (-0.52, -0.1, 0.32):
        g.fill(s & (np.abs(v - b) < 0.07) & (y < 13), col="FFFFFF")
    dash = s & (y < 12) & (np.abs((y + z * 0.5) % 5.4) < 1.0) & (np.abs(v) < 0.72)
    g.fill(dash, col="51648F")
    g.fill(s & (y < 12) & (np.abs((y + z * 0.5 + 2.7) % 5.4) < 0.9) & (np.abs(v - 0.1) < 0.2), col="51648F")
    # red fin along the whole back, higher over the neck
    ribbon(g, c, 17, -36, lambda t: 0, lambda t: float(np.interp(t, [-37, -30, -6, 12, 17], [3.6, 7.4, 10.4, 12, 10])), "Spine1", J, "F03448", "FF8A7A", wave=0.9, per=4, thick=1)
    e = float(c(-35))
    fin(g, (0, -35, e), Y, Z, [(3, 1.2), (-2, 5), (-8, 7.6), (-7, 3), (-10, 0), (-7, -3), (-8, -7), (-2, -4.4), (3, -1.2)], "Spine1_6", "F03448", rim="FF8A7A", thick=2)
    # the crown: long plumes with leaf tips
    for i, (yy, zz, sw) in enumerate([(27, 21, 5), (22.6, 25, 3), (17, 26.6, 1), (11.6, 25, -1), (7, 21.4, -3)]):
        a = 21.4 - i * 1.9
        g.tube(smooth([(0, a, 5.2), (0, a + (yy - a) * 0.25, 5 + (zz - 5) * 0.45), (0, yy, zz)], 4), 0.7, "Crest", "D81E3A", over=False)
        leaf = (np.abs(y - yy - (z - zz) * sw * 0.08) / 2.2 + np.abs(z - zz) / 4.8 <= 1) & (np.abs(x) < 1.1)
        g.fill(leaf, "Crest", "FF4456")
        g.fill(leaf & (z > zz + 1.8), col="FFC9B8")
    # two long oars
    g.tube(smooth([(3.4, 12, -5), (7, 9, -10), (9.4, 3, -13.4), (10.4, -4, -14)], 5), 0.72, "Fin_oar_L", "D81E3A", over=False)
    g.ball((10.6, -6.4, -14), (1.5, 3.6, 1.8), "Fin_oar_L", "FF4456")
    g.ball((10.9, -6.4, -13.6), (1.6, 1.7, 0.9), "Fin_oar_L", "FFC9B8")
    fin(g, (4.4, 12.6, -1.6), (0.8, -0.5, 0.2), Z, [(-1, 2), (4, 2.6), (5, 0), (3.6, -2.4), (-1, -2)], "Fin_pectoral_L", "F03448", rim="FF8A7A")
    # face
    mouth(g, 22.6, lambda t: -1.8 - max(0, 26 - t) * 0.5, "8E1F33")
    g.fill(g.pick("^Head$") & g.skin() & (y > 26) & (z < -0.6) & (z > -4), col="F0A0A8")
    line(g, g.pick("^(Head|Spine1_0)"), [(14.8, 5), (13.4, 0), (14.6, -5)], "7F92B6")
    socket(g, 20, 1.6, 3.4, "51648F")
    both(g)



# ------------------------------------------------------------------------------------------------ other sea fish
def scales(g, m, dark, light, w=4, h=3, y0=0.0, z0=0.0):
    """big overlapping scales: a dark edge behind, a light front"""
    x, y, z = g.centres()
    s = m & g.skin()
    row = np.floor((z - z0) / h + 100).astype(int)
    k = np.floor((y - y0) + (row % 2) * (w / 2) + 400) % w
    e = np.floor(z - z0 + 100 * h) % h
    g.fill(s & ((k == 0) | ((e == 0) & (k <= 1))), col=dark)
    if light is not None:
        g.fill(s & (k == w - 1) & (e >= 1), col=light)


def arowana(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-24, 0.6, 1.5, 3.4, 3.2), (-16, 0, 3.4, 5.6, 5.6), (-4, 0, 5.8, 6.8, 8), (8, 0.4, 6.4, 6.6, 8.2), (16, 1, 5.8, 5.6, 7.4), (22, 1.8, 4.6, 4, 5.4), (26, 3, 3.2, 2.2, 3.4), (28, 3.8, 2, 1.2, 2)], "Head", "FFC830", p=2.4)
    cut(g, m, [10, 3, -4, -11, -18])
    bands(g, m, v, ["FFF8D0", "FFE884", "FFD23C", "FFC020", "E8A01C"], [-0.7, -0.4, 0.42, 0.82], 0.05, 0.8)
    b = m & (y < 10)
    scales(g, b & (v < 0.85), "C87812", "FFF8C4", 4, 3)
    # jewelled lines: turquoise pearls between the scales
    s = outer(g) & b
    g.fill(s & (np.abs(np.floor(z) - 1) < 0.5) & (np.floor(y) % 4 == 2), col="3FE0C8")
    # long back and belly fins close to the big tail
    kw = {"rim": "FFF0A0", "thick": 1, "rays": 9, "raycol": "E8941A"}
    upfin(g, -6, 5, [(5, 0), (2, 5), (-3, 8.4), (-11, 8), (-16.4, 5.4), (-14, 1), (-15, -1)], "Spine1_2_fin", "FFC42C", **kw)
    upfin(g, -5, -6, [(5, 0), (2, -5), (-4, -8.4), (-12, -7.4), (-17, -3.6), (-15, 1), (-14, 3)], "Spine1_2_fin", "FFC42C", **kw)
    g.fill(g.pick("Spine1_2_fin") & (y < -11), "Spine1_3_fin")
    upfin(g, -22, 0.6, [(3, 3), (-3, 8.4), (-9, 10.4), (-14, 7), (-15, 0), (-14, -7), (-9, -10), (-3, -8), (3, -3)], "Spine1_4", "FFC42C", rim="FFF0A0", thick=2, rays=11, raycol="E8941A")
    fin(g, (5.4, 7, -3.4), (0.8, -0.2, -0.56), Y, [(-1, 2.4), (5, 3), (12, -1), (14, -6), (9, -7), (4, -5), (-1, -2.6)], "Fin_pectoral_L", "FFC42C", thick=2, rim="FFF0A0", rays=5, raycol="E8941A")
    # two curled whiskers on the chin
    g.tube(smooth([(1.2, 27.4, 1.4), (2, 30.6, 0.8), (2.6, 33, 2.6), (3, 33.6, 5.4)], 5), 0.7, "Whisker", "FFF0A0")
    g.ball((3, 33.4, 5.8), 1.1, "Whisker", "3FE0C8")
    # small jewelled crown plate on the forehead
    up = upper(g) & g.pick("^Head$")
    g.fill(up & (y > 13) & (y < 21.4) & (np.abs(x) < 2.6 - np.abs(y - 17) * 0.45), col="E8383E")
    g.fill(up & (y > 14.4) & (y < 19.6) & (np.abs(x) < 1.3 - np.abs(y - 17) * 0.3), col="FF9A9A")
    # upturned mouth, gill plate, cheeks
    line(g, g.pick("^Head$"), [(28, 3.6), (25, 1.4), (22.4, -1)], "8E4A0C", w=0.6)
    line(g, g.pick("^Head$"), [(12.4, 6), (10.6, 1), (12, -5)], "B86A10", w=0.9)
    line(g, g.pick("^Head$"), [(14, 5), (12.4, 1), (13.4, -4)], "FFF6B8", w=0.6)
    dots(g, g.pick("^Head$"), [(16.4, -2.8, 1.5)], "FF9E5A")
    socket(g, 19.6, 2.4, 3.2, "C87E14")
    both(g)


def lobe(g, o, d, V, stalk, fan, piece, col, fincol, rim, ray, r=2.0):
    """a fin on a fleshy stalk, as old as the dinosaurs"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    o = np.asarray(o, float)
    e = o + d * stalk
    fin(g, e - d * 1.0, d, V, [(0, 1.6), (fan * 0.35, fan * 0.62), (fan * 0.85, fan * 0.5), (fan * 1.05, 0), (fan * 0.85, -fan * 0.5), (fan * 0.35, -fan * 0.62), (0, -1.6)], piece, fincol, thick=2, rim=rim, rays=7, raycol=ray)
    g.tube([o, e], [r, r * 0.8], piece, col)


def coelacanth(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-23, 0, 2, 4.2, 4.2), (-15, 0, 4.4, 7, 7), (-4, 0, 7.4, 9, 9), (7, 0, 8.6, 9, 9.4), (15, 0, 8.4, 7.8, 8.8), (21, -0.8, 7, 5.6, 7), (25, -1.6, 4.8, 3.4, 4.8), (26.6, -2, 3, 1.8, 3)], "Head", "2C5296", p=2.4)
    cut(g, m, [9, 2, -5, -12, -18])
    bands(g, m, v, ["9CC0EE", "4E7FC8", "2E569E", "24468A", "1C366E"], [-0.72, -0.42, 0.3, 0.74], 0.06, 0.8)
    scales(g, m & (y < 9) & (np.abs(v) < 0.8), "1C366E", None, 4, 3)
    # big white flecks, denser on the back half; a glittering blue one here and there
    r = np.random.RandomState(21)
    P = []
    for _ in range(900):
        a, c = r.uniform(-21, 19), r.uniform(-6.4, 7.4)
        h = float(np.interp(a, [-23, -4, 7, 20], [3.6, 8, 8.4, 5]))
        if abs(c) < h and all(math.hypot(a - e, c - f) > 3.9 for e, f in P) and math.hypot(a - 17, c - 2) > 6:
            P.append((a, c))
    for i, (a, c) in enumerate(P):
        s = 0.8 + (i * 7 % 5) * 0.17
        dots(g, m, [(a, c, s)], "FFFFFF" if i % 4 else "7FE4FF")
    kw = dict(col="2C5296", fincol="3F70BE", rim="BFDcFF".upper(), ray="24468A")
    up = lambda yy, zz, dd, st, fa, pc, **k: lobe(g, (0, yy, zz), dd, np.cross(np.asarray(dd, float), (1, 0, 0)), st, fa, pc, **{**kw, **k})  # noqa: E731
    upfin(g, 6, 7.4, [(4, 0), (3, 6), (0, 10), (-6, 9), (-8, 5), (-8, 0)], "Spine1_0_fin", "3F70BE", rim="BFDCFF", rays=7, raycol="24468A", thick=2)
    up(-9, 6, (0, -0.55, 0.85), 3.4, 7.6, "Spine1_2_fin")
    up(-10, -6, (0, -0.55, -0.85), 3.4, 7.4, "Spine1_2_fin")
    lobe(g, (6.4, 6.4, -4.6), (0.72, -0.35, -0.6), (0, 1, 0.1), 4.4, 8, "Fin_pectoral_L", **kw, r=2.4)
    lobe(g, (3.6, -1.8, -7), (0.5, -0.4, -0.77), (0, 1, 0), 3.4, 6.4, "Fin_pelvic_L", **kw)
    # the tail in three parts, with the small lobe in the middle
    upfin(g, -20, 0, [(2, 4), (-3, 9.4), (-9, 10), (-13, 6.4), (-14.4, 1.4), (-9, 1)], "Spine1_4", "3F70BE", rim="BFDCFF", rays=8, raycol="24468A", thick=2)
    upfin(g, -20, 0, [(2, -4), (-3, -9.4), (-9, -10), (-13, -6.4), (-14.4, -1.4), (-9, -1)], "Spine1_4", "3F70BE", rim="BFDCFF", rays=8, raycol="24468A", thick=2)
    upfin(g, -20, 0, [(2, 2), (-10, 1.6), (-15, 2.6), (-19, 1.8), (-19, -1.8), (-15, -2.6), (-10, -1.6), (2, -2)], "Spine1_4", "4E7FC8", rim="BFDCFF", thick=3, over=True)
    # face: armour plates, wide mouth
    line(g, g.pick("^Head$"), [(11.4, 7.4), (9.8, 0), (11.6, -7.6)], "14284F", w=0.8)
    line(g, g.pick("^Head$"), [(13, 6.6), (11.6, 0), (13, -6.6)], "6F9FE0", w=0.6)
    mouth(g, 15.4, lambda t: -3.6 + max(0, 20 - t) * 0.5, "10203F", th=2)
    g.fill(teeth(g, 18, lambda t: -3.6 + max(0, 20 - t) * 0.5, "10203F"), col="FFFFFF")
    socket(g, 17.6, 2.2, 3.4, "1C366E")
    both(g)


def grouper(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-21, 0.4, 2, 4.6, 4.4), (-14, 0.4, 4.6, 7, 6.6), (-4, 0, 8.6, 10, 9.6), (7, 0, 10.4, 10.6, 11), (15, -0.4, 10.2, 8.4, 10.4), (21, -1.4, 8.8, 5.4, 8), (24.6, -2.4, 6.6, 3.4, 5.4)], "Head", "8C7A48", p=2.5)
    cut(g, m, [8, 1, -6, -12, -17])
    bands(g, m, v, ["FFF0C0", "E0CB88", "B09A5A", "94804A", "786638"], [-0.66, -0.34, 0.3, 0.72], 0.08, 0.7)
    # dark camouflage blotches in rows, small spots between
    s = m & g.skin()
    for a, w in [(6.5, 2.3), (-0.8, 2.3), (-8, 2), (-14.4, 1.6)]:
        q = np.abs(y - a + 0.9 * np.sin(z * 0.8)) < w * (0.75 + 0.35 * np.sin(z * 0.55 + a))
        g.fill(s & q & (v > -0.3), col="54452A")
        g.fill(s & q & (v > -0.3) & (np.abs(y - a) < w * 0.35), col="463822")
    r = np.random.RandomState(2)
    for _ in range(24):
        a, c = r.uniform(-18, 20), r.uniform(-5, 7)
        dots(g, m, [(a, c, 0.5)], "3E3220")
    # spiny back fin, soft back part, fan tail
    sp = [(9, -1)]
    for i in range(6):
        sp += [(8.4 - i * 2.8, 4.6 + (i in (1, 2, 3)) * 1.4), (7 - i * 2.8, 2.6 + (i in (1, 2)) * 0.8)]
    upfin(g, 0, 8.6, sp + [(-9, -1)], "Spine1_0_fin", "7D6B3A", rim="D8C27C", round_=False, thick=2)
    g.fill(g.pick("Spine1_0_fin") & (y < 0), "Spine1_1_fin")
    upfin(g, -11, 5.4, [(3, 0), (1, 5.6), (-4, 7), (-7, 4), (-6, 0)], "Spine1_2_fin", "7D6B3A", rim="D8C27C", thick=2, rays=6, raycol="54452A")
    upfin(g, -10, -5.4, [(3, 0), (1, -5.6), (-4, -7), (-7, -4), (-6, 0)], "Spine1_2_fin", "7D6B3A", rim="D8C27C", thick=2, rays=6, raycol="54452A")
    upfin(g, -18, 0.4, [(1, 4), (-4, 8), (-9, 9), (-12, 5), (-12.6, 0), (-12, -5), (-9, -9), (-4, -8), (1, -4)], "Spine1_4", "7D6B3A", rim="D8C27C", thick=2, rays=9, raycol="54452A")
    fin(g, (9.4, 5, -4.4), (0.72, -0.5, -0.45), (0.1, 0.6, -0.8), [(-1, 2.6), (3, 5.6), (7.6, 5.6), (10.4, 1.4), (9.4, -3.6), (4.4, -5), (-1, -2.6)], "Fin_pectoral_L", "98854C", thick=2, rim="D8C27C", rays=7, raycol="54452A")
    fin(g, (4, 6, -9.6), (0.4, -0.5, -0.76), (0, 1, -0.3), [(-1, 2.4), (4, 2.6), (7.6, -0.6), (5, -3), (-1, -2.6)], "Fin_pelvic_L", "7D6B3A", thick=2, rim="D8C27C")
    # enormous lips and one gold tooth: he eats treasure
    zf = lambda t: -4.4 + max(0, 21 - t) * -0.32  # noqa: E731
    lip = g.pick("^Head$") & g.skin() & (y > 14) & (np.abs(z - np.vectorize(zf)(y)) < 2.9)
    g.id[lip] = g.piece("Head_lips")
    g.fill(lip, col="E8CF92")
    fat = nd.binary_dilation(lip & (y > 15), nd.generate_binary_structure(3, 1)) & (g.id == 0) & (y > 15) & (np.abs(z - np.vectorize(zf)(y)) < 2.4)
    g.fill(fat, "Head_lips", "E8CF92")
    mouth(g, 13.4, zf, "3A1E1C", th=2, pick="^Head")
    t = teeth(g, 17, zf, "3A1E1C", pick="^Head")
    g.fill(t, col="FFF8E4")
    g.fill(t & (y > 22) & (x > 1), col="FFC61E")
    line(g, g.pick("^Head$"), [(10, 8), (8.4, 0), (10.4, -8)], "3E3220", w=0.8)
    line(g, g.pick("^Head$"), [(16, -0.4), (12.6, -3.6)], "54452A", w=0.6)
    socket(g, 16.6, 2.6, 3.5, "54452A")
    both(g)


def grouper_brow(g):
    brow(g, 16.6, 2.6, 3.6, "62522C", tilt=0.12, long=4.2, out=1)


def barreleye(g):
    import voxfish as V
    x, y, z = g.centres()
    m, v = loft(g, [(-21, 0, 1.8, 3.2, 3.2), (-14, 0, 4, 5.6, 5.6), (-4, 0, 7, 7.6, 8), (5, 0, 8.4, 7.6, 9), (11, -2, 8.4, 4.4, 7), (17, -3.6, 7, 2.6, 5), (22, -4, 5, 2, 3.6), (25, -3.6, 3.4, 1.6, 2.2)], "Head", "33464E", p=2.4)
    cut(g, m, [4, -2, -8, -13, -18])
    bands(g, m, v, ["8FB4B8", "547078", "35505A", "294048", "1E3038"], [-0.66, -0.34, 0.3, 0.74], 0.06, 0.8)
    scales(g, m & (y < 4) & (np.abs(v) < 0.8), "1E3038", "4E6C76", 4, 3)
    # a row of lights along the belly
    s = outer(g) & m & (y < 3)
    g.fill(s & (np.abs(v + 0.5) < 0.11) & (np.floor(y + 60) % 3 != 0), col="9AFFE0", mat=1, flat=True)
    # inside the glass head: two barrels with green lenses that look up and forward
    g.ball((0, 13, -0.6), (6.4, 7, 2), "Head_brain", "E8F6F2")
    g.fill(g.pick("_brain") & (np.floor(x + 40) % 3 == 0), col="B8DCD6")
    lens = "3DF08C"
    A = np.array([3.6, 12.4, 0.6])
    D = np.array([0.0, 0.42, 0.9])
    g.tube([A, A + D * 4.6], [2.8, 3.2], "Head_barrel", "DCEBEE")
    g.tube([A + D * 1.4, A + D * 2.2], [3.3, 3.3], "Head_barrel", "8FA8B0")
    g.ball(A + D * 6.0, (3.5, 3.5, 2.8), "Head_lens", lens)
    g.fill(g.pick("_lens") & g.skin() & (z > 8), col="B8FFD6")
    # little nostrils, small mouth
    mouth(g, 18.4, lambda t: -4.4 + max(0, 21.4 - t) * 0.45, "101C22")
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(y - 22.4) < 0.9) & (np.abs(z + 2.6) < 0.6), col="101C22")
    # fins
    kw = {"rim": "9AFFE0", "rays": 7, "raycol": "294048", "thick": 2}
    upfin(g, -5, 6, [(4, 0), (2, 6.4), (-2, 9.4), (-6, 7), (-6, 0)], "Spine1_1_fin", "3F5C66", **kw)
    upfin(g, -8, -6, [(4, 0), (2, -5.4), (-3, -7.4), (-7, -5), (-6, 0)], "Spine1_2_fin", "3F5C66", **kw)
    upfin(g, -18.6, 0, [(2, 3), (-5, 8.4), (-12, 11.4), (-9, 5), (-7.4, 0), (-9, -5), (-12, -11.4), (-5, -8.4), (2, -3)], "Spine1_4", "3F5C66", **{**kw, "rays": 9})
    fin(g, (7.4, 2, -3.4), (0.76, -0.4, -0.5), (0.1, 0.8, -0.5), [(-1, 2.4), (4, 5.4), (9, 5), (12.4, 0.6), (10, -4), (5, -5), (-1, -2.6)], "Fin_pectoral_L", "3F5C66", **kw)
    fin(g, (4, -4, -6.6), (0.5, -0.5, -0.7), (0, 1, -0.3), [(-1, 2), (4, 2.6), (7, -0.6), (4.6, -3), (-1, -2)], "Fin_pelvic_L", "3F5C66", rim="9AFFE0", thick=2)
    both(g)
    # the dome
    out = ((x / 9.4) ** 2 + ((y - 12.4) / 11) ** 2 + ((z - 0.4) / 11.4) ** 2 <= 1) & (z > -2.4)
    inn = ((x / 8.4) ** 2 + ((y - 12.4) / 10) ** 2 + ((z - 0.4) / 10.4) ** 2 <= 1)
    shell = out & ~inn & (g.id == 0)
    g.fill(shell, "Head_dome", "C8FFF0", mat=2)
    hl = shell & (np.hypot(np.hypot(np.abs(x) - 4.6, y - 16.4), z - 8.6) < 2.6)
    g.fill(hl, col="FFFFFF")
    g.glass["Head"] = 62
    # the eyes look out through the sides of the glass
    for sg in (1, -1):
        for q in range(4):
            g.ball((sg * (6.2 + q * 0.8), 13.6, 3.0), (0.9, 3.5, 3.5), "Head_barrel", "8FA8B0")
        V.stamp_eye(g, np.array([sg * 9.0, 13.6, 3.0]), 4.0, np.array([sg, 0, 0.0]), V.hexrgb("FFFFFF"), V.hexrgb("1FC46A"), None, bulge=4)


def angler(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-19, 0, 2, 3, 3), (-12, 0, 4.6, 5.6, 5.6), (-3, 0, 9.6, 9.6, 10), (6, 0, 11.6, 11, 12), (13, -0.4, 11, 9.6, 11), (18, -1.4, 8.6, 6.4, 8), (20.6, -2.2, 5.4, 3.6, 5)], "Head", "46356A", p=2.2)
    cut(g, m, [-2, -7, -11, -15])
    bands(g, m, v, ["8A6CB4", "644A90", "4A3872", "39295C", "2B1E48"], [-0.66, -0.3, 0.3, 0.74], 0.08, 0.6)
    # bumpy skin
    r = np.random.RandomState(8)
    sk = np.argwhere(g.skin() & m & (x > 0.5))
    for i in r.choice(len(sk), 16, replace=False):
        q = g.pos(sk[i])
        if q[1] < 12 and abs(q[2]) < 9:
            g.ball(q, 1.15, "Head_wart" if q[1] > -2 else "Spine1_0_wart", "7A5CA8")
    # huge underbite
    gape(g, 5.4, lambda t: -3.0 + (t - 6) * 0.10, 0.52, "B8285A", None, lip="2B1E48", most=4.6)
    g.fill(g.pick("^Head$") & nd.binary_dilation(g.id == 0) & (y > 4) & (y < 9) & (np.abs(x) < 8) & (np.abs(z + 3) < 5), col="5E1038")
    g.ball((0, 11, -7.2), (4.6, 5.6, 1.6), "Mouth_tongue", "FF6E9A")
    T = [(9.9, 9.6), (8.2, 13.2), (5.4, 16.4), (1.9, 18.0)]
    for i, (a, c) in enumerate(T):
        lo = -3.0 + (c - 6) * 0.10
        d = min(0.52 * (c - 5.4), 4.6)
        L = [4.0, 5.4, 4.6, 6.0][i]
        g.tube([(a, c, lo + d + 0.8), (a + 0.3, c + 0.6, lo + d - L * 0.72)], [1.25, 0.5], "Teeth", "FFFBEA")
        a2, c2 = [(9.4, 11.6), (7.0, 15.2), (3.8, 17.8), (0.6, 18.6)][i]
        lo = -3.0 + (c2 - 6) * 0.10
        d = min(0.52 * (c2 - 5.4), 4.6)
        g.tube([(a2, c2, lo - d - 0.8), (a2 + 0.3, c2 + 0.9, lo - d + [4.4, 6.2, 4.8, 3.4][i] * 0.8)], [1.3, 0.5], "Teeth", "FFFBEA")
    # the lamp: a bent rod, a glowing drop, leaves round it
    g.tube(smooth([(0, 6, 9.6), (0, 8, 16), (0, 14, 20.4), (0, 21, 19.6), (0, 24.6, 15.6)], 5), 0.95, "Lure_rod", "644A90")
    g.ball((0, 25.2, 12.2), (3.4, 3.4, 3.8), "Lure_bulb", "22F0C4", mat=1, flat=True)
    g.fill(g.pick("_bulb") & (np.hypot(np.hypot(x - 1.4, y - 26.4), z - 13.6) < 1.9), col="E6FFF8")
    for a in range(5):
        t = a * 2 * math.pi / 5 + 0.6
        g.tube([(2.4 * math.cos(t), 25.2 + 2.4 * math.sin(t), 15), (4.2 * math.cos(t), 25.2 + 4.2 * math.sin(t), 13.6), (4.4 * math.cos(t), 25.2 + 4.4 * math.sin(t), 11.4)], [0.9, 0.8, 0.55], "Lure_leaf", "8A6CB4", over=False)
    # glowing dots along the side
    dots(g, g.pick("^(Head|Spine)"), [(1.4, 3.4, 0.9), (-2.4, 2.0, 0.9), (-6, 1.0, 0.8), (-9.6, 0.6, 0.8), (-13, 0.4, 0.7)], "22F0C4", mat=1, flat=True)
    kw = {"rim": "22C8B0", "rays": 7, "raycol": "2B1E48", "thick": 2}
    upfin(g, -7, 5.4, [(5, 0), (4, 6), (0, 9.6), (-3, 6.6), (-6, 7.4), (-6, 0)], "Spine1_0_fin", "7A5CA8", **kw)
    upfin(g, -9, -5, [(4, 0), (2, -5.4), (-2, -7.4), (-5, -4), (-5, 0)], "Spine1_1_fin", "7A5CA8", **kw)
    upfin(g, -17.4, 0, [(2, 2.6), (-3, 8), (-9, 10.4), (-8, 6), (-12, 4), (-9.6, 0), (-12, -4), (-8, -6), (-9, -10.4), (-3, -8), (2, -2.6)], "Spine1_3", "7A5CA8", **{**kw, "rays": 9})
    fin(g, (10, 0, -4), (0.72, -0.5, -0.4), (0.1, 0.5, -0.85), [(-1, 2.4), (3, 5.4), (7.6, 5), (9.6, 0.8), (8, -3.8), (4, -4.6), (-1, -2.4)], "Fin_pectoral_L", "7A5CA8", **kw)
    socket(g, 11, 6, 3.4, "2B1E48")
    both(g)


def angler_brow(g):
    brow(g, 11, 6, 3.5, "39295C", tilt=0.35, long=4.4, out=2, th=1)


def sunfish(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-13, 0, 2.6, 11.4, 11.4), (-9, 0, 4.4, 13.4, 13.4), (0, 0, 6.8, 14.4, 14.4), (8, 0, 7.4, 12.4, 12.8), (14, 0, 6.8, 9, 9.6), (18.4, -0.4, 5.4, 5.8, 6.4), (21, -0.8, 3.6, 3.4, 3.8)], "Head", "9AA8B8", p=2.1)
    cut(g, m, [2, -8])
    bands(g, m, v, ["FFFFFF", "E3EBF3", "B4C2D2", "8A9BB2", "6A7C98"], [-0.6, -0.15, 0.3, 0.66], 0.05, 0.6)
    # moon craters: pale rings with a grey middle
    s = m & g.skin()
    for a, c, r in [(-3.4, 6.4, 3.4), (5, 9, 2.0), (-7.4, -2.4, 2.4), (0, -5.6, 1.7), (-8, 11.4, 1.5)]:
        dots(g, s, [(a, c, r + 0.7)], "F4F8FC" if c > -2 else "FFFFFF")
        dots(g, s, [(a - 0.2, c - 0.2, r - 0.5)], "7D8FA8" if c > -2 else "B4C2D2")
    # scalloped rudder instead of a tail
    w = [(1, 12.6)]
    for i in range(6):
        c = 10.6 - i * 4.2
        w += [(-5.4 - 1.4 * math.sin((i + 0.5) / 6 * math.pi), c + 1), (-6.2 - 1.6 * math.sin((i + 0.5) / 6 * math.pi), c - 1), (-4.4 - 1.4 * math.sin((i + 0.5) / 6 * math.pi), c - 2.6)]
    upfin(g, -11, 0, w + [(1, -12.6)], "Spine1_1", "6A7C98", rim="3E4E6C", rays=12, raycol="566888", thick=3, round_=False)
    # two tall fins
    kw = {"rim": "3E4E6C", "rays": 6, "raycol": "566888", "thick": 3}
    upfin(g, -6, 11, [(5, 0), (3, 7), (-1, 16), (-5, 20), (-7, 19), (-6, 10), (-6, 0)], "Fin_dorsal", "7A8CA8", **kw)
    upfin(g, -6, -11, [(5, 0), (3, -7), (-1, -16), (-5, -20), (-7, -19), (-6, -10), (-6, 0)], "Fin_under", "7A8CA8", **kw)
    fin(g, (6.6, 4, -1), (0.62, -0.78, 0.1), Z, [(-1, 2.4), (3, 4.4), (6.4, 3), (7.4, 0), (6, -3), (3, -4), (-1, -2.4)], "Fin_pectoral_L", "6A7C98", rim="3E4E6C", rays=5, raycol="566888", thick=2)
    # a surprised little mouth
    g.ball((0, 21, -1.4), (3, 2.2, 2.8), "Head_lips", "F2B6C4")
    g.fill(g.pick("_lips") & g.skin() & (y > 21.6) & (np.hypot(x, z + 1.4) < 1.7), col="6B2C46")
    dots(g, g.pick("^Head$"), [(11.4, -2.6, 1.8)], "FFB9CC")
    line(g, m, [(6.6, 3), (5.8, 0), (6.6, -3)], "566888")
    socket(g, 13.6, 2.8, 3.4, "6A7C98")
    both(g)



# ------------------------------------------------------------------------------------------------ rays and mantas
def globe(g, c, r, d, iris, white="FFFFFF", pupil="101018", rim=None, wide=1.0):
    """square pixel eyes: on the upper corner of a bump for the rays, flat in front for all that look at you"""
    if g.view == "top":
        EY.top_eyes(g, (c[0], c[1], c[2]), r * 0.98, iris, white, pupil, rim)
    else:
        EY.front_eyes(g, (c[0], c[1] + r * 0.5, c[2] + r * 0.12), r * 0.86, iris, white, pupil, rim)


def wings(g, rows, low=0.75, joints=(9, 18), piece="Head", col="808080", names=("Wing1_0", "Wing1_1", "Wing1_2")):
    """a flat winged body: rows of (x, back y, front y, middle z, half thickness). Returns mask, v (-1 under .. 1 top), e = cells from the edge"""
    r = np.array(sorted(rows), float)
    x, y, z = g.centres()
    a = np.clip(np.abs(x[:, 0, 0]), r[0, 0], r[-1, 0])
    yb, yf, zc, t = [PchipInterpolator(r[:, 0], r[:, k])(a)[:, None, None] for k in range(1, 5)]
    mid, half = (yb + yf) / 2, np.maximum((yf - yb) / 2, 0.4)
    u = np.clip(np.abs(y - mid) / half, 0, 1)
    th = np.maximum(t * np.sqrt(1 - u ** 2.4), 0.52)
    q = z - zc
    ins = (np.abs(x) <= r[-1, 0]) & (np.abs(y - mid) <= half)
    m = ins & (q <= th) & (q >= -np.maximum(th * low, 0.52))
    g.fill(m, piece, col)
    v = np.where(q >= 0, q / th, q / np.maximum(th * low, 0.52))
    flat = nd.distance_transform_edt(ins)
    ax = np.abs(x)
    for i, n in enumerate(names):
        lo = joints[i] if i < len(joints) else 1e9
        prev = joints[i - 1] if i else -1
        if i == 0:
            continue
        g.id[m & (ax >= prev)] = g.piece(names[i])
    return m, v, flat, q


def wingnames(g, m, body, joints):
    """|x| < body = Head, then Wing1_0, Wing1_1 ... at the joints"""
    ax = np.abs(g.centres()[0])
    k = np.zeros(g.shape, int)
    for j in joints:
        k += ax >= j
    g.id[m & (ax < body)] = g.piece("Head")
    for s in np.unique(k[m & (ax >= body)]):
        g.id[m & (ax >= body) & (k == s)] = g.piece(f"Wing1_{s}")


MANTA = [(0, -12, 14.6, 0, 5.0), (4, -12.6, 15, 0, 4.9), (8, -11.4, 13.6, 0.3, 3.9), (14, -8, 8.6, 1.4, 2.7), (20, -6.4, 3.6, 3.4, 1.8), (26, -7.6, -1.6, 6.4, 1.1), (30, -9.6, -6.4, 9, 0.7)]


def topline(g, m, pts, col, w=0.6, bent=False, **kw):
    """a line on the back, through (x, y) points"""
    x, y, z = g.centres()
    q = smooth(pts, 6) if bent else np.asarray(pts, float)
    d = np.full(g.shape, 1e9)
    for (a1, b1), (a2, b2) in zip(q[:-1], q[1:]):
        da, db = a2 - a1, b2 - b1
        t = np.clip(((x - a1) * da + (y - b1) * db) / max(da * da + db * db, 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(x - a1 - t * da, y - b1 - t * db))
    hit = m & upper(g) & (d <= max(w, 0.55 * g.h))
    g.fill(hit, col=col, **kw)
    return hit


def horns(g, col, tip, l=8):
    """the two rolled lobes beside a manta's mouth"""
    g.tube(smooth([(5.6, 12.4, 0), (6.2, 16.4, -0.4), (5.6, 18 + l * 0.35, -1.8), (4.4, 15.6 + l * 0.6, -3.4)], 5), [2.2] * 5 + [1.9] * 5 + [1.6] * 5 + [1.2], "Head_lobe", col, over=False)
    x, y, z = g.centres()
    g.fill(g.pick("_lobe") & (y > 17.6), col=tip)


def raymouth(g, col="1A1430", lip=None, w=5.2, y0=11, z0=-1.2):
    x, y, z = g.centres()
    s = g.pick("^Head$") & g.skin() & (y > y0) & (np.abs(x) < w) & (np.abs(z - z0) < 1.05)
    if lip:
        g.fill(g.pick("^Head$") & g.skin() & (y > y0) & (np.abs(x) < w + 1) & (np.abs(z - z0) < 2.1), col=lip)
    g.fill(s, col=col)
    g.fill(outer(g) & (np.abs(x) >= w) & (np.abs(x) < w + 1.2) & (y > y0) & (np.abs(z - z0 - 1) < 0.6) & g.pick("^Head$"), col=col)


W2 = (("Wing1_", "Wing2_"),)


def manta(g):
    x, y, z = g.centres()
    m, v, e, q = wings(g, MANTA, names=())
    wingnames(g, m, 7.4, [14, 21])
    top = v > -0.05
    ax = np.abs(x)
    g.fill(m, col="F4F7FC")
    g.fill(m & (v < 0) & (e < 1.8), col="B9C6E0")
    g.fill(m & top, col="24346E")
    g.fill(m & top & (ax < 5.4) & (y < 9), col="1B2756")
    g.fill(m & top & (e < 3.2), col="33488C")
    g.fill(m & top & (e < 1.5), col="5A78C8")
    # white shoulder marks with a dark island, like a real one
    q1 = ax - 4.2
    sh = m & top & (y > 4.4 - 0.20 * q1) & (y < 9.4 - 0.52 * q1) & (ax > 4.2) & (ax < 15.6)
    g.fill(sh, col="FFFFFF")
    g.fill(m & top & (np.hypot((ax - 10.6) * 0.7, y - 3.6) < 1.3), col="FFFFFF")
    for a, c, r in [(13, -1.6, 0.9), (17.4, 0, 0.8), (9.6, -4.6, 0.8), (21, -3, 0.7), (6.4, -8.4, 0.7)]:
        g.fill(m & top & (np.hypot(ax - a, y - c) < r), col="9FB8EE")
    # gills below
    for i in range(4):
        g.fill(m & (v < 0) & (np.abs(y - 6 + i * 2.2 + (ax - 4) * 0.3) < 0.55) & (ax > 2.4) & (ax < 6), col="7286B4")
    horns(g, "24346E", "F4F7FC")
    raymouth(g, "10183A", "F4F7FC")
    upfin(g, -8.6, 3, [(3, 0), (0, 3.4), (-3, 3.4), (-3, 0)], "Head_fin", "33488C", rim="5A78C8")
    g.tube([(0, -11, 0), (0, -18, 0.6)], [1.3, 0.9], "Tail1_0", "24346E")
    g.tube([(0, -18, 0.6), (0, -25, 2), (0, -31, 4.4)], [0.9, 0.7, 0.5], "Tail1_1", "33488C")
    globe(g, (7.8, 11.2, 1.8), 3.3, (0.8, 0.42, 0.42), "4FC0FF", rim="1B2756")
    # a little pilot fish rides along on the back
    g.ball((0, -0.4, 7.4), (1.7, 4.6, 2.2), "Head_pilot", "FFD23C")
    pi = g.pick("_pilot")
    g.fill(pi & (np.floor(y + 40) % 3 == 0), col="2B3A78")
    g.fill(pi & (z < 6.2), col="FFF6D0")
    upfin(g, -4.6, 7.4, [(1, 1), (-3, 3), (-2.4, 0), (-3, -2.6), (1, -1)], "Head_pilot", "FFB01E", thick=1)
    g.fill(g.pick("_pilot") & (np.abs(y - 2.4) < 0.6) & (np.abs(z - 7.9) < 0.6), col="101018")
    both(g, W2)


def constellation(g):
    x, y, z = g.centres()
    m, v, e, q = wings(g, [(a, c - 1.4 * (a > 20), f, h, t) for a, c, f, h, t in MANTA], names=())
    wingnames(g, m, 7.4, [14, 21])
    ax = np.abs(x)
    top = v > -0.05
    # night sky: indigo with a violet milky way across
    way = np.abs((y + 1.4) - 0.16 * ax + 1.3 * np.sin(ax * 0.5))
    g.fill(m, col="1C1C66")
    g.fill(m & ~top, col="3A3C9E")
    g.fill(m & (way < 5.0) & top, col="2E2486")
    g.fill(m & (way < 2.9) & top, col="5038B4")
    g.fill(m & (way < 1.2) & top, col="8258DC")
    g.fill(m & (e < 1.5), col="7FA6FF")
    g.fill(m & (e >= 1.5) & (e < 2.8) & top, col="3E4CC0")
    r = np.random.RandomState(6)
    up = m & upper(g)
    cells = np.argwhere(up & (x > 0) & (e > 3))
    for i in r.choice(len(cells), 26, replace=False):
        g.col[tuple(cells[i])] = hx(["B8C8FF", "E0C8FF", "8FB4FF"][i % 3])
    # the star pictures: a swallow on each wing, a crown on the head
    W = [(8.6, 7.2), (12.4, 3.4), (17.4, 3.0), (22.4, -1.8), (27.4, -6.6)]
    W3 = [(12.4, 3.4), (12.8, -3.6), (18.6, -3.4), (17.4, 3.0)]
    H = [(0, 10.6), (3.8, 7.4), (3.2, 1.6), (0, -1.6), (0, -7.6)]
    for L in (W, W3, H):
        topline(g, m, L, "A8C4FF", w=0.55)
    for a, c in W + [(12.8, -3.6), (18.6, -3.4)] + H:
        big = 1.45 if (a, c) in (W[1], W[2], H[0], H[3], W[3]) else 0.9
        star = (np.abs(x - a) + np.abs(y - c) <= big + 0.25)
        hz = np.where(m & star, z, -99).max()
        g.fill(up & star, col="FFFFFF", mat=1, flat=True)
        if big > 1:
            i, j, _ = g.at(a, c, 0)
            k = np.nonzero(g.id[i, j] > 0)[0]
            if len(k):
                g.id[i, j, k.max() + 1], g.col[i, j, k.max() + 1], g.mat[i, j, k.max() + 1], g.flat[i, j, k.max() + 1] = g.id[i, j, k.max()], (255, 255, 255), 1, True
    horns(g, "1C1C66", "7FA6FF")
    raymouth(g, "0A0A30", "3A3C9E")
    for sg in (1,):
        g.tube(smooth([(1.4, -11, 0), (2.2, -17, 0.4)], 4), [1.4] * 4 + [1.1], "Tail1_0", "2E2486")
        g.tube(smooth([(2.2, -17, 0.4), (4.4, -23, 1.8), (4.6, -28, 4.4)], 5), 0.85, "Tail1_1", "5038B4")
        for d in ((3.4, 0, 0), (0, 0, 3.4), (0, 3.4, 0)):
            d = np.array(d)
            c = np.array([4.6, -29.4, 6])
            g.tube([c - d, c, c + d], [0.4, 1.5, 0.4], "Tail1_1_star", "FFF4B0", mat=1, flat=True)
    globe(g, (7.8, 11.2, 1.8), 3.3, (0.8, 0.42, 0.42), "8F7BFF", rim="0F0F48")
    both(g, W2)


def moon_ray(g):
    x, y, z = g.centres()
    m, v, e, q = wings(g, [(0, -7, 14, 0, 5.4), (4, -7.4, 14.2, 0, 5.2), (9, -7.6, 12.4, 0.4, 4.2), (15, -8.6, 8.4, 1.6, 3), (20, -11.4, 3, 3, 2.1), (25, -16.6, -5, 4.6, 1.3), (28, -21, -14, 5.8, 0.7)], names=())
    wingnames(g, m, 8, [14, 20])
    ax = np.abs(x)
    top = v > -0.05
    # lit from the front, in shadow at the back: a crescent moon
    f = e * 0
    for i in range(g.shape[0]):
        col = m[i].any(1)
        if col.any():
            j = np.nonzero(col)[0]
            f[i, j, :] = ((j - j.min()) / max(np.ptp(j), 1))[:, None]
    g.fill(m, col="A9B2C8")
    for t, c in [(0.0, "66708E"), (0.16, "7F89A6"), (0.32, "9BA5BE"), (0.5, "B8C0D2"), (0.70, "D4DAE8"), (0.88, "FFFFFF")]:
        g.fill(m & top & (f + 0.03 * np.sin(ax * 1.4) >= t), col=c)
    g.fill(m & ~top, col="8C96B2")
    # craters: a bright rim round a sunken floor
    s = m & upper(g)
    for a, c, r in [(0, 1.4, 3.4), (10, 4.2, 2.6), (7.4, -3.4, 2.0), (15.4, -0.6, 2.2), (19.6, -5.8, 1.8), (13.4, -5.4, 1.4), (5.0, 7.2, 1.3), (23.4, -11.4, 1.4), (17, 4.4, 1.0)]:
        d = np.hypot(ax - a, y - c)
        ring = s & (d < r + 0.75) & (d >= r - 0.4)
        g.fill(ring, col="FFFFFF", tone=0.6)
        g.fill(s & (d < r - 0.4), col="8790AC")
        g.fill(s & (d < r - 0.4) & ((y - c) < -0.2 * r), col="A4ADC6")
        if r > 1.6:
            low = s & (d < r - 0.4)
            i, j, k = np.nonzero(low)
            g.id[i, j, k] = 0
            g.fill(np.roll(low, -1, 2), col="5E6888")
            g.fill(np.roll(low, -1, 2) & ((y - c) < -0.2 * r), col="7F89A6")
    # tail with the full moon at its end
    g.tube([(0, -6, 0), (0, -13, 1)], [1.7, 1.2], "Tail1_0", "BCC4D6")
    g.tube([(0, -13, 1), (0, -19, 3), (0, -24, 6)], [1.2, 0.9, 0.8], "Tail1_1", "DCE1EC")
    g.ball((0, -27, 8.4), 4.4, "Tail1_1_moon", "FFF3B8")
    mo = g.pick("_moon$")
    g.fill(mo & g.skin() & (np.floor(y + 60) % 1 >= 0), col="FFF3B8", mat=1, flat=True)
    for a, b_, c, r in [(3, -25.4, 10.6, 1.4), (1.6, -29.8, 10.6, 1.3), (3.6, -28.4, 7, 1.1), (0, -26, 12.6, 1.1)]:
        g.fill(mo & (np.hypot(np.hypot(x - a, y - b_), z - c) < r), col="E4CE86", mat=0)
    g.fill(outer(g) & (np.abs(y - 11.2) < 0.1), col=None)
    raymouth(g, "4A5270", None, w=3.2, y0=10, z0=-0.6)
    dots(g, g.pick("^Head$"), [], "FFFFFF")
    globe(g, (6.6, 11.0, 3.0), 3.4, (0.62, 0.62, 0.48), "7F9BFF", rim="7F89A6")
    both(g, W2)


def electric_ray(g):
    x, y, z = g.centres()
    rows = [(0, -13, 14.6, 0, 4.8), (4, -13, 15.2, 0, 4.7), (9, -12, 14.4, 0, 4.1), (14, -8.6, 11.6, 0.3, 3.3), (18, -3.6, 7, 0.8, 2.2), (20, 0, 3.6, 1.2, 1.0)]
    m, v, e, q = wings(g, rows, names=())
    wingnames(g, m, 7, [14])
    ax = np.abs(x)
    top = v > -0.05
    g.fill(m, col="FFF4D8")
    g.fill(m & top, col="D8AE6C")
    g.fill(m & top & (e < 2.6), col="EFCF90")
    g.fill(m & (e < 1.3), col="FFF0C8")
    g.fill(m & top & (ax < 1.6) & (y < 6), col="C49652")
    # ringed eye-spots
    for a, c, r in [(3.4, -8, 1.8), (9, -7.6, 1.5), (14.4, -5.0, 1.1), (4.6, 1.4, 1.2)]:
        d = np.hypot(ax - a, y - c)
        s = m & upper(g)
        g.fill(s & (d < r + 0.8), col="FFF4D8")
        g.fill(s & (d < r), col="7A4E22")
        g.fill(s & (d < r * 0.45), col="4AB4FF")
    # the two batteries: raised yellow kidneys with a bolt in each
    k = (np.hypot((ax - 10) / 3.6, (y - 2.6) / 6.6) < 1) & (np.hypot((ax - 5.4) / 3.2, (y - 2.6) / 4.6) > 1)
    s = m & upper(g) & k
    g.fill(np.roll(s, 1, 2) & (g.id == 0), "Wing1_0_cell", "FFC81E")
    cel = g.pick("_cell")
    ek = nd.binary_erosion(cel, np.ones((3, 3, 1)))
    g.fill(cel & ~ek, col="E88A14")
    bolt = np.zeros(g.shape, bool)
    for (a1, b1), (a2, b2) in zip([(11.4, 7.4), (9.2, 3.2), (11.4, 2.8)], [(9.2, 3.2), (11.4, 2.8), (9.6, -2.2)]):
        da, db = a2 - a1, b2 - b1
        t = np.clip(((ax - a1) * da + (y - b1) * db) / (da * da + db * db), 0, 1)
        bolt |= np.hypot(ax - a1 - t * da, y - b1 - t * db) < 0.8
    g.fill(cel & bolt, col="FFFBC0", mat=1, flat=True)
    # thick tail with two fins and a fan
    g.tube([(0, -11, 0), (0, -19, 0)], [3.4, 2.4], "Tail1_0", "D8AE6C")
    g.tube([(0, -19, 0), (0, -27, 0)], [2.4, 1.6], "Tail1_1", "D8AE6C")
    g.fill(g.pick("^Tail") & (z < -0.6), col="FFF4D8")
    upfin(g, -15, 2, [(3, 0), (0, 5), (-3.4, 5), (-3, 0)], "Tail1_0_fin", "EFCF90", rim="7A4E22", thick=2)
    upfin(g, -21, 1.4, [(3, 0), (0, 4.4), (-3, 4.4), (-2.6, 0)], "Tail1_1_fin", "EFCF90", rim="7A4E22", thick=2)
    upfin(g, -26, 0, [(1, 1.4), (-3, 5), (-7.4, 5), (-8.4, 0), (-7.4, -4.4), (-3, -4), (1, -1.4)], "Tail1_1", "EFCF90", rim="7A4E22", thick=2, rays=6, raycol="C49652")
    fin(g, (3, -12, -0.8), (0.9, -0.3, -0.2), Y, [(-1, 3), (4, 2), (6, -2), (4, -4), (-1, -3)], "Tail1_0_low_fin", "EFCF90", rim="FFF0C8", thick=2)
    raymouth(g, "7A4E22", "FFF4D8", w=2.8, y0=11, z0=-1.2)
    globe(g, (4.4, 11.4, 5.0), 3.1, (0.45, 0.75, 0.5), "FFB01E", rim="C49652")
    both(g, W2)


def mirror_manta(g):
    x, y, z = g.centres()
    m, v, e, q = wings(g, [(a, c, f, h, t) for a, c, f, h, t in MANTA], names=())
    wingnames(g, m, 7.4, [14, 21])
    ax = np.abs(x)
    top = v > -0.05
    GOLD, DARK, PALE = "F6C23C", "C08A1E", "FFE99A"
    g.fill(m, col="DDE9F6")
    g.fill(m & top, col="F2F8FF")
    g.fill(m & top & (np.abs(np.sin((ax + y) * 0.42)) < 0.16), col="C6D8EC")
    g.fill(m & (e < 2.4), col=GOLD)
    g.fill(m & (e < 1.2), col=PALE)
    s = m & upper(g)

    def glass(a, c, rx, ry, turn, raised=True):
        """an oval mirror in a gold frame that shows the sky"""
        ca, sa = math.cos(turn), math.sin(turn)
        u, w = (ax - a) * ca + (y - c) * sa, -(ax - a) * sa + (y - c) * ca
        d = np.hypot(u / rx, w / ry)
        fr = s & (d < 1.0 + 1.9 / rx) & (d >= 1.0)
        g.fill(fr, col=GOLD)
        if raised:
            up_ = np.roll(fr, 1, 2) & (g.id == 0)
            i, j, k = np.nonzero(up_)
            g.id[i, j, k], g.col[i, j, k] = g.id[i, j, k - 1], hx(GOLD)
            g.fill(up_ & ((np.arctan2(w, u) * 8 / math.pi) % 2 < 0.8), col=PALE)
        gl = s & (d < 1.0)
        t = (w / ry + 1) / 2
        for lo, cc in [(0, "2F7FD8"), (0.25, "4FA8F0"), (0.5, "86CCFF"), (0.75, "C2ECFF")]:
            g.fill(gl & (t >= lo), col=cc, flat=True)
        k = u * 0.75 + w * 0.65
        g.fill(gl & (np.abs(k - 0.5) < 0.95), col="FFFFFF", flat=True)
        g.fill(gl & (np.abs(k - 2.6) < 0.5), col="FFFFFF", flat=True)

    glass(13.4, 0.2, 5.2, 4.4, -0.25)
    glass(0, -1.6, 4.0, 5.6, 0)
    glass(21.8, -3.2, 2.2, 1.9, -0.5, False)
    horns(g, "F2F8FF", GOLD)
    raymouth(g, "33486E", "DDE9F6")
    # crown on the forehead
    for a, h in [(0, 7.4), (3, 6.0)]:
        g.tube([(a, 9.4, 3.6), (a, 9.0, 4.2 + h * 0.62)], [1.35, 0.5], "Crown", GOLD)
        g.ball((a, 9.0, 4.6 + h * 0.66), 0.9, "Crown", "5FD8FF" if a == 0 else PALE)
    g.box((-4.4, 8.4, 3.4), (4.4, 10.2, 5.6), "Crown", GOLD)
    g.fill(g.pick("^Crown") & (z < 4.4) & (y > 9.4), col=DARK)
    # the tail is the handle of a hand mirror
    g.tube([(0, -11, 0), (0, -18, 0.6)], [1.5, 1.2], "Tail1_0", GOLD)
    g.tube([(0, -18, 0.6), (0, -24, 2)], [1.2, 1.2], "Tail1_1", GOLD)
    g.fill(g.pick("^Tail") & (np.floor(y + 60) % 3 == 0), col=PALE)
    d = np.hypot(x / 5.4, (y + 30) / 6.6)
    zt = 2 + (-24 - y) * 0.35
    disc = (np.abs(z - zt) <= 1.1) & (d < 1)
    g.fill(disc, "Tail1_1", GOLD)
    g.fill(disc & (d > 0.86), col=PALE)
    gl = disc & (d < 0.7)
    g.fill(gl, col="86CCFF", flat=True)
    g.fill(gl & (y < -31), col="4FA8F0")
    g.fill(gl & (np.abs(np.abs(x) * 0.7 + y * 0.7 + 21.4) < 0.9), col="FFFFFF")
    globe(g, (7.8, 11.2, 1.8), 3.3, (0.8, 0.42, 0.42), "2F9BE8", rim=GOLD)
    both(g, W2)


def stormwing(g):
    x, y, z = g.centres()
    m, v, e, q = wings(g, [(a, c - 0.8 - 1.7 * (0.5 + 0.5 * math.cos(a * 1.05)) * (a > 6), f, h * 1.1, t) for a, c, f, h, t in
                           [(t_, *[float(PchipInterpolator([r[0] for r in MANTA], [r[k] for r in MANTA])(t_)) for k in range(1, 5)]) for t_ in np.arange(0, 30.1, 1.5)]], names=())
    wingnames(g, m, 7.4, [14, 21])
    ax = np.abs(x)
    top = v > -0.05
    g.fill(m, col="6E86D8")
    g.fill(m & top, col="333E86")
    g.fill(m & top & (np.sin(ax * 0.5 + y * 0.35) > 0.45), col="414EA0")
    g.fill(m & top & (e < 3), col="28306E")
    g.fill(m & (e < 1.4), col="6FC4FF")
    s = m & upper(g)
    # a lightning bolt runs out along each wing: orange edge, yellow body, white core
    L = [(8.4, 6.6), (13.4, 1.4), (13.0, 4.4), (19.6, -1.8), (19.2, 0.8), (27.8, -6.4)]
    topline(g, m, L, "F08A1C", w=2.1)
    topline(g, m, L, "FFD91E", w=1.35)
    topline(g, m, L, "FFFFC8", w=0.5)
    L = [(8.6, -3.4), (12.4, -5), (12.2, -3.4), (17.4, -6.4)]
    topline(g, m, L, "F08A1C", w=1.4)
    topline(g, m, L, "FFD91E", w=0.75)
    # storm clouds on the back
    for a, c, h, r in [(0, 2, 5.4, 4.4), (4.4, 0, 4.4, 3.6), (0, -4, 5.4, 4.0), (3.8, -5.4, 4, 3), (4.4, 5, 3.8, 2.6), (0, 6.6, 4.4, 2.8), (0, -8.4, 3.6, 2.6)]:
        g.ball((a, c, h), (r, r, r * 0.8), "Head_cloud", "DCE4F6")
    cl = g.pick("_cloud")
    g.fill(cl & (z < 5.4), col="A4B2D8")
    g.fill(cl & (z < 4.0), col="7788BC")
    g.fill(cl & (z > 7.4), col="FFFFFF")
    # a bolt stands out of the cloud
    fin(g, (0, -1, 7), Y, Z, [(2.4, -1), (3.4, 6.4), (0.6, 6), (1, 13), (-3.4, 4.4), (-0.6, 4.6), (-1.4, -1)], "Head_bolt", "FFD91E", thick=3, round_=False, rim="F08A1C")
    horns(g, "333E86", "6FC4FF")
    raymouth(g, "141A44", "6E86D8")
    g.fill(teeth(g, 12, lambda t: -1.2, "FFFFFF", pick="^Head$") & (np.abs(x) < 4.6), col="FFFFFF")
    # the tail is a long bolt
    pts = [(1.4, -11), (-1.6, -17), (1.8, -17.4), (-1.0, -24), (2.2, -24.6), (0, -34)]
    zz = lambda t: 0.4 + max(0, -t - 14) * 0.22  # noqa: E731
    w = np.full(g.shape, 1e9)
    for (a1, b1), (a2, b2) in zip(pts[:-1], pts[1:]):
        da, db = a2 - a1, b2 - b1
        t = np.clip(((x - a1) * da + (y - b1) * db) / (da * da + db * db), 0, 1)
        w = np.minimum(w, np.hypot(x - a1 - t * da, y - b1 - t * db))
    bolt = (np.abs(z - (0.4 + np.maximum(0, -y - 14) * 0.22)) < 1.05) & (g.id == 0)
    g.fill(bolt & (w < 1.9), "Tail1_0", "F08A1C")
    g.fill(bolt & (w < 1.1), "Tail1_0", "FFD91E")
    t0 = g.pick("^Tail1_0$")
    g.fill(t0 & (y < -18), "Tail1_1")
    g.fill(t0 & (y < -26), "Tail1_2")
    tail = [a_.copy() for a_ in (g.id, g.col)]
    globe(g, (7.8, 11.2, 1.8), 3.3, (0.8, 0.42, 0.42), "FFD91E", rim="1C2458")
    both(g, W2)
    k = np.isin(tail[0], [i for i, n in enumerate(g.names) if n.startswith("Tail")])  # the bolt is not the same on both sides
    g.clear(g.pick("^Tail"))
    g.id[k], g.col[k] = tail[0][k], tail[1][k]



# ------------------------------------------------------------------------------------------------ octopus, squid, crabs, queen
def crystal(g, base, d, length, r, piece, cols, tip=0.32, over=True, **kw):
    """a six-sided crystal: cols = (light, middle, dark, edge)"""
    x, y, z = g.centres()
    d = np.asarray(d, float) / np.linalg.norm(d)
    u = np.cross(d, (0.3, 1, 0.1))
    u /= np.linalg.norm(u)
    w = np.cross(d, u)
    q = np.stack([x - base[0], y - base[1], z - base[2]], -1)
    h, a, b = q @ d, q @ u, q @ w
    R = np.where(h > length * (1 - tip), np.clip((length - h) / (length * tip), 0, 1), 1.0) * r
    ang = (np.arctan2(b, a) + 2 * math.pi) % (math.pi / 3) - math.pi / 6
    rad = np.hypot(a, b) * np.cos(ang) / math.cos(math.pi / 6)
    m = (h >= 0) & (h <= length) & (rad <= np.maximum(R, 0.6))
    if not over:
        m &= g.id == 0
    g.fill(m, piece, cols[1], **kw)
    f = np.floor((np.arctan2(b, a) + 2 * math.pi) / (math.pi / 3)).astype(int) % 6
    for i, c in enumerate([cols[0], cols[1], cols[2], cols[1], cols[0], cols[2]]):
        g.fill(m & (f == i), col=c)
    g.fill(m & (h > length - max(1.6, r * 0.7)), col=cols[3])
    return m


ARMS4 = (("Arm1_", "Arm5_"), ("Arm2_", "Arm6_"), ("Arm3_", "Arm7_"), ("Arm4_", "Arm8_"), ("Arm9_", "Arm10_"))
A4 = [math.radians(q) for q in (22.5, 67.5, 112.5, 157.5)]


def dumbo(g):
    x, y, z = g.centres()
    ang = np.arctan2(np.abs(x), y + 1)
    R = np.hypot(x, y + 1)
    # web between the arms: a skirt
    top = 2.0 - np.clip((R - 6) / 11, 0, 2) ** 1.25 * 10.5
    edge = 18.4 + 2.4 * np.cos(8 * (ang - A4[0]))
    web = (R <= edge) & (z <= top) & (z >= top - 2.3) & (R > 4)
    k = np.clip(np.floor(ang / (math.pi / 4)).astype(int), 0, 3)
    for i in range(4):
        g.fill(web & (k == i), f"Arm{i + 1}_0", "F784AA")
    g.fill(web & (z < top - 1.3), col="FFD6E4")
    g.fill(web & (R > edge - 1.4), col="FFC2D6")
    g.fill(web & (np.abs(R - 12.5) < 0.6) & (z >= top - 1.3), col="E86C98")
    for i, a in enumerate(A4):
        q = lambda r_, h: (r_ * math.sin(a), r_ * math.cos(a) - 1, h)  # noqa: E731
        g.tube(smooth([q(5, 3.4), q(10, 0.2), q(14, -4.6), q(17, -8.6)], 4), [2.2] * 4 + [2.0] * 4 + [1.8] * 5, f"Arm{i + 1}_0", "FFA9C6")
        g.tube(smooth([q(17, -8.6), q(20, -10.2), q(22.4, -8.0), q(21.6, -5.4)], 4), [1.9] * 4 + [1.7] * 4 + [1.5] * 4 + [1.2], f"Arm{i + 1}_1", "FFD6E4")
    # big soft head
    hd = g.ball((0, -1, 9.4), (11, 10.4, 11.4), "Head", "FF9ABA")
    vv = (z - 9.4) / 11.4
    bands(g, hd, vv, ["EE7BA4", "FF9ABA", "FFB4CC", "FFCADB"], [-0.45, 0.35, 0.78], 0.05, 0.8)
    r = np.random.RandomState(5)
    s = g.skin() & g.pick("^Head$")
    for _ in range(22):
        t, p = r.uniform(0.2, 2.9), r.uniform(0.1, 1.1)
        c = (11 * math.sin(t) * math.sin(p), -1 + 10.4 * math.cos(t) * math.sin(p), 9.4 + 11.4 * math.cos(p))
        g.fill(s & (np.hypot(np.hypot(x - c[0], y - c[1]), z - c[2]) < r.uniform(0.7, 1.3)), col="E86C98")
    # ears
    P = [(-2, 3), (3, 5.6), (9, 7.4), (14, 5.2), (15.4, 0.4), (12.4, -4.4), (6.4, -5), (-2, -3.2)]
    fin(g, (8.4, -2, 13), (0.86, -0.12, 0.5), (-0.5, 0, 0.86), P, "Fin_ear_L", "FF9ABA", thick=3, rim="D65A88")
    fin(g, (8.4, -0.4, 13), (0.86, -0.12, 0.5), (-0.5, 0, 0.86), [(a * 0.72 + 1.4, b_ * 0.62) for a, b_ in P], "Fin_ear_L", "FFDCE8", thick=2, rays=5, raycol="FFB4CC", over=True)
    # face
    globe(g, (5.4, 6.6, 7.4), 4.4, (0.36, 0.93, 0.02), "8A3CC0", wide=1.15)
    f = g.pick("^Head$") & g.skin() & (y > 4)
    g.fill(f & (np.abs(z - (2.4 + 0.10 * x * x)) < 0.62) & (np.abs(x) < 2.8), col="A8335E")
    g.fill(f & (np.hypot((np.abs(x) - 7.4) * 0.8, z - 1.6) < 1.5), col="FF6E9A")
    # a starfish as a hair clip
    for i in range(5):
        t = i * 2 * math.pi / 5 + math.pi / 2
        c = np.array([0, 5.0, 18.6])
        n = np.array([0.0, 0.6, 0.8])
        n /= np.linalg.norm(n)
        u = np.array([1.0, 0, 0])
        w = np.cross(n, u)
        g.tube([c, c + (u * math.cos(t) + w * math.sin(t)) * 4.4], [1.7, 0.7], "Head_star", "FFD23C")
    g.ball((0, 5.6, 19.4), 1.2, "Head_star", "FFF2A8")
    both(g, ARMS4)


def inkblot(g):
    x, y, z = g.centres()
    hd = g.ball((0, 0, 11), (10.4, 9.8, 11.6), "Head", "FFFFFF")
    hd |= g.ball((0, 0, 2), (7.4, 7.4, 5), "Head", "FFFFFF")
    ax = np.abs(x)
    g.fill(hd & (z < 1), col="E2E6EE")
    face = y > 2
    INKK = "14141C"
    # the blot: the same on both sides, like a folded page
    # (a butterfly on the forehead; the face stays white, or it looks like a skull)
    blot = (((ax - 5.0) * 0.86 + (z - 18.2) * 0.5) / 4.0) ** 2 + (((z - 18.2) * 0.86 - (ax - 5.0) * 0.5) / 2.5) ** 2 < 1
    blot |= np.hypot(ax - 2.8, z - 15.4) < 1.7
    blot |= (ax < 1.0) & (z > 13.4) & (z < 20.6)
    blot |= np.hypot(ax - 9.6, z - 14.6) < 1.1
    g.fill(hd & face & blot, col=INKK)
    g.fill(hd & face & nd.binary_dilation(blot) & ~blot & g.skin() & (np.sin(z * 2.3 + ax) > 0.35), col="8A90A0")
    back = (y < -3)
    for a, c, r in [(0, 14, 4.2), (4.6, 18.4, 2), (5.6, 10.6, 2.2), (2.6, 7, 1.4), (7.4, 14.4, 1.2)]:
        g.fill(hd & back & (np.hypot(ax - a, z - c) < r), col=INKK)
    g.fill(hd & back & (ax < 1.1) & (z > 1) & (z < 11), col=INKK)
    # arms dipped in ink
    for i, a in enumerate(A4):
        q = lambda r_, h: (r_ * math.sin(a), r_ * math.cos(a), h)  # noqa: E731
        g.tube(smooth([q(3.4, 1), q(9, -0.6), q(13, -5), q(15, -10)], 4), [3.4] * 4 + [2.9] * 4 + [2.5] * 5, f"Arm{i + 1}_0", "FFFFFF")
        g.tube(smooth([q(15, -10), q(17.4, -15), q(21.6, -15.4), q(23, -11.4), q(20.6, -10)], 4), [2.4] * 4 + [2.1] * 4 + [1.7] * 4 + [1.3] * 4 + [1.0], f"Arm{i + 1}_1", "FFFFFF")
    am = g.pick("^Arm")
    R = np.hypot(x, y)
    drip = 14.0 + 2.0 * np.sin(np.arctan2(x, y) * 23)
    ink = am & (R > drip)
    g.fill(ink, col=INKK)
    g.fill(ink & (np.floor(R + 40) % 4 == 0) & g.skin(), col="34364A")
    g.fill(am & ~ink & (z < -1), col="C9CEDA")
    low = am & ~np.roll(g.id > 0, 1, 2)
    g.fill(low & ink & (np.floor(R + 40) % 3 == 0), col="FFFFFF")
    # drops that fall from the arms
    for i, a in enumerate(A4[:3]):
        g.ball((17 * math.sin(a), 17 * math.cos(a), -18.4), (1.2, 1.2, 1.9), f"Arm{i + 1}_1", INKK)
    g.fill(hd & face & (np.hypot((ax - 8.0) * 0.8, z - 3.2) < 1.6), col="FF9CC4")
    globe(g, (4.9, 7.4, 8.6), 4.2, (0.34, 0.94, 0.02), "8A5CF0", rim="A9A0D8", wide=1.2)
    f = g.pick("^Head$") & g.skin() & (y > 3)
    g.fill(f & (np.abs(z - (3.0 + 0.16 * x * x)) < 0.62) & (ax < 2.4), col=INKK)
    both(g, ARMS4)


def squid(g):
    x, y, z = g.centres()
    m, v = loft(g, [(-31, 0, 0.8, 0.8, 0.8), (-25, 0, 3.4, 3.2, 3.2), (-14, 0, 6.8, 6.4, 6.4), (-3, 0, 8.6, 8, 8), (3, 0, 8.8, 8.2, 8.2)], "Spine1_0", "D8403C", p=2.1)
    cut(g, m, [90, -4, -12, -20])
    bands(g, m, v, ["FFD8C8", "FFA38E", "E2504A", "C8343A", "A3222E"], [-0.6, -0.3, 0.3, 0.74], 0.09, 0.8)
    r = np.random.RandomState(4)
    for _ in range(26):
        a, c = r.uniform(-25, 1), r.uniform(-2.4, 6)
        dots(g, m, [(a, c * np.interp(a, [-25, -3], [0.35, 1]), r.uniform(0.5, 1.3))], ["8A1A28", "FF8A72"][r.randint(2)])
    # collar
    c = (y > 2.2) & (y < 5) & (np.hypot(x / 9.8, z / 9.2) < 1)
    g.fill(c, "Spine1_0", "FFE8DC")
    g.fill(c & (np.floor(np.arctan2(x, z) * 7) % 2 == 0), col="FFB8A4")
    # arrow fins
    fin(g, (0, -20, 0.6), X, (0, 1, 0), [(0, 13), (5, 10.4), (11, 5), (16, -2.6), (12, -7.4), (6, -10.4), (0, -13)], "Fin_arrow_L", "F0685C", thick=2, rim="FFD8C8", rays=11, raycol="C8343A")
    # head with a golden brow band
    hd = g.ball((0, 9, 0), (8.2, 6.6, 7.4), "Head", "D8403C")
    bands(g, hd, z / 7.4, ["FFC0AC", "F0685C", "D8403C", "B42A34"], [-0.5, -0.1, 0.62])
    # eight arms
    for i, (a0, a1, up, L) in enumerate([(2.2, 5.0, 4.6, 21), (5.0, 11.4, 2.0, 22), (4.8, 10.4, -2.6, 23), (2.0, 4.4, -5, 21)]):
        s = 1 if up > 0 else -1
        P = smooth([(a0, 12, up * 0.6), (a0 * 0.5 + a1 * 0.5, 17, up * 1.0), (a1, L, up * 1.5), (a1 + 1.4, L + 4, up * 1.5 + s * 2.4), (a1 + 0.6, L + 4.4, up * 1.5 + s * 5.4)], 5)
        g.tube(P, np.linspace(2.5, 0.9, len(P)), f"Arm{i + 1}_0", "E2504A")
        t = g.pick(f"^Arm{i + 1}_0")
        g.fill(t & (np.abs(x) < np.interp(y, [12, 17, L, L + 5], [a0, (a0 + a1) / 2, a1, a1 + 1]) - 0.6), col="FFC0AC")
        g.fill(t & (np.floor(y + 40) % 3 == 0) & g.skin(), col="FF9A88")
        g.fill(t & (y > L + 2.4), col="FFD8C8")
    # two long tentacles with clubs, held up like a crane
    P = smooth([(3.6, 13, 1), (8, 19, 6), (13, 24, 13), (14.6, 21, 21), (11.4, 14.4, 24)], 6)
    n = len(P)
    g.tube(P[:n // 2 + 1], 1.35, "Arm9_0", "C8343A", over=False)
    g.tube(P[n // 2:], 1.35, "Arm9_1", "C8343A", over=False)
    q = [np.array((11.4, 14.4, 24.0)), np.array((8.6, 6.4, 24.6))]
    g.tube([q[0], (q[0] + q[1]) / 2, q[1]], [2.6, 3.1, 1.2], "Arm9_2", "E2504A")
    cl = g.pick("^Arm9_2")
    g.fill(cl & (z < 23.4), col="FFE8DC")
    g.fill(cl & (z < 23.4) & (np.floor(y + 40) % 2 == 0) & (np.floor(x + 40) % 2 == 0), col="F0685C")
    line(g, g.pick("^Head$"), [(13.6, -4.4), (11, -5.4), (8.6, -4.6)], "8A1A28", w=0.6)
    socket(g, 8.8, 0.8, 4.4, "8A1A28")
    both(g, ARMS4)


def squid_brow(g):
    brow(g, 8.8, 0.8, 4.5, "A3222E", tilt=0.2, long=4.6, out=2)


ICE = ("E8FCFF", "9AE4FF", "4FB6F0", "FFFFFF")
ICE2 = ("C8F4FF", "6FCDF8", "2F8FE0", "FFFFFF")


def leg(g, n, P, r, cols, piece="Leg", split=1):
    """a jointed leg: P = points, cut after point `split`"""
    g.tube(P[:split + 1], r[:split + 1], f"{piece}{n}_0", cols[0])
    g.tube(P[split:], r[split:], f"{piece}{n}_1", cols[1])
    g.ball(P[split], r[split] + 0.45, f"{piece}{n}_1", cols[2])


def crystal_crab(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    b_ = g.ball((0, 0, 0), (13.4, 9.6, 7.2), "Head", "6FCDF8")
    # cut like a gem: flat facets
    n = [(0, 0, 1), (0.6, 0, 0.8), (0, 0.65, 0.76), (0.55, 0.5, 0.67), (0.85, 0.35, 0.4), (0.95, 0, -0.3), (0, 0.96, 0.27), (0.5, 0.8, -0.3), (0.55, -0.6, 0.6), (0, -0.7, 0.7), (0.2, 0.5, -0.84), (0.6, 0.1, -0.8)]
    q = np.stack([ax / 13.4, y / 9.6, z / 7.2], -1)
    k = np.argmax(np.stack([q @ (np.array(t) / np.linalg.norm(t)) for t in n], -1), -1)
    cols = ["E8FCFF", "9AE4FF", "C8F4FF", "6FCDF8", "4FB6F0", "2F8FE0", "9AE4FF", "4FB6F0", "6FCDF8", "9AE4FF", "D8F0FF", "B8E0FA"]
    for i, c in enumerate(cols):
        g.fill(b_ & (k == i), col=c)
    edge = b_ & np.logical_or.reduce([(np.roll(k, 1, i) != k) & np.roll(b_, 1, i) for i in range(3)])
    g.fill(edge & g.skin(), col="F4FEFF")
    # crystals on the back
    for a, d, L, r, c in [((0, -3, 4), (0, -0.12, 1), 21, 4.4, ICE), ((5, -3, 3), (0.42, -0.1, 0.9), 15, 3.4, ICE2), ((9, -2, 2), (0.85, -0.05, 0.6), 10, 2.7, ICE), ((3, -7, 3), (0.25, -0.75, 0.65), 11, 2.9, ICE2), ((3.4, 1.4, 5), (0.22, 0.12, 1), 8.6, 2.3, ICE2)]:
        crystal(g, a, d, L, r, "Crest_crystal", c)
    # claws made of crystal
    g.tube([(11, 4, -0.4), (16, 8, -1)], [2.4, 2.2], "Claw", "2F8FE0")
    g.ball((17, 11, 1.4), (4.4, 4.6, 5), "Claw", "6FCDF8")
    c = g.pick("^Claw$")
    g.fill(c & (z > 3), col="C8F4FF")
    g.fill(c & (z < -1.6) & (y > 7), col="4FB6F0")
    crystal(g, (18.6, 12, 4), (0.12, 0.42, 1), 12, 2.9, "Claw", ICE, tip=0.5)
    crystal(g, (13.8, 13, 3.6), (0.1, 0.5, 1), 8.4, 2.1, "Claw", ICE2, tip=0.55)
    # legs
    for i in range(3):
        yy = 1.5 - i * 4.4
        leg(g, i + 1, [(11, yy, -2), (19, yy - 1 - i, 1.6), (23, yy - 1 - i * 2, -5.6), (24, yy - i * 2, -12)], [2.1, 1.9, 1.5, 0.7], ("2F8FE0", "9AE4FF", "E8FCFF"))
    # face
    globe(g, (4.7, 8.0, 5.6), 4.1, (0.3, 0.94, 0.12), "2F6FE8", rim="5CBCF4", wide=1.15)
    f = g.pick("^Head$") & g.skin() & (y > 4)
    g.fill(f & (np.abs(z - (-1.8 + 0.12 * x * x)) < 0.62) & (ax < 3), col="1C4C96")
    g.fill(f & (np.hypot((ax - 7.6) * 0.8, z + 0.6) < 1.4), col="FF9CC4")
    both(g, (("Leg1_", "Leg5_"), ("Leg2_", "Leg6_"), ("Leg3_", "Leg7_")))


def crab_king(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    b_ = g.ball((0, 0, 1), (9.6, 9.8, 7.4), "Head", "EE7434")
    b_ |= g.ball((0, 6.6, 0), (6.4, 5, 5.4), "Head", "EE7434")
    bands(g, b_, z / 7.4, ["FFE0C0", "FFB37A", "F07A38", "D8581E", "B8420F"], [-0.5, -0.12, 0.42, 0.86], 0.08, 1.0)
    # knobs and thorns on the shell
    r = np.random.RandomState(3)
    for a, c, h in [(5.6, 0, 6), (8.2, -3, 3.6), (3.4, -6, 6), (7.4, 3.4, 4), (6.4, -7.4, 1.8), (0, -8.6, 4), (9.2, 0.6, 1)]:
        o = np.array([a, c, h + 1.0])
        g.tube([o * 0.86, o * 1.34], [1.6, 0.5], "Head_thorn", "FFD0A0")
    s = b_ & g.skin() & (z > 0)
    for _ in range(26):
        a, c = r.uniform(0, 9), r.uniform(-9, 5)
        g.fill(s & (np.hypot(ax - a, y - c) < 0.75), col="FFC890")
    # the crown
    GOLD = "FFC930"
    ry = np.hypot(x, y + 2)
    g.fill((ry < 6.2) & (z > 7.4) & (z < 9.6), "Crown", "FFF2DC")
    g.fill((ry < 6.2) & (z > 7.4) & (z < 9.6) & (np.floor(np.arctan2(ax, y + 2) * 5) % 3 == 0), col="5A2A18")
    ring = (ry < 5.8) & (z > 9) & (z < 12.6)
    g.fill(ring, "Crown", GOLD)
    g.fill(ring & (z > 11.4), col="FFE884")
    aa = np.arctan2(ax, y + 2)
    k = np.abs((aa / (math.pi / 4) + 0.5) % 1 - 0.5) * 2
    pt = (ry < 5.8) & (ry > 4.0) & (z >= 12) & (z < 12 + 6.6 * (1 - k * 1.5))
    g.fill(pt, "Crown", GOLD)
    g.fill(pt & (z > 16.6), col="FFF6C0")
    g.fill((ry < 4.4) & (z > 12) & (z < 14.4 - ry * 0.2), "Crown", "D8243E")
    for i in range(5):
        t = i * math.pi / 4
        g.ball((5.6 * math.sin(t), -2 + 5.6 * math.cos(t), 10.9), 1.25, "Crown", ["FF3E5C", "3FD0FF", "4CE07A"][i % 3])
    # very long legs with bands
    for i in range(4):
        yy, sp = 6.0 - i * 4.2, 13.0 - i * 10.6
        P = [(8, yy, 0.6), (19, yy * 0.4 + sp * 0.7, 9.4), (25, sp * 1.0, 0.6), (26, sp * 1.1, -13)]
        leg(g, i + 1, P, [2.2, 1.7, 1.45, 0.6], ("EE7434", "E0602A", "FFD0A0"))
        l_ = g.pick(f"^Leg{i + 1}_")
        g.fill(l_ & (np.floor(ax + 60) % 7 == 1) & (ax < 20), col="FFE0C0")
        g.fill(l_ & (ax > 20) & (z < 5) & (z > 2.6), col="FFE0C0")
        g.fill(l_ & (z < -5), col="6A1E0E")
        g.fill(l_ & (z < -10.4), col="3E1008")
    # long arms with big pincers in front
    P = smooth([(8, 6, 0), (16.4, 9, 2.4), (20, 14.4, 1.4), (18.6, 18.6, 0)], 4)
    g.tube(P, np.linspace(2.0, 2.4, len(P)), "Claw", "E0602A")
    g.fill(g.pick("^Claw") & (np.floor(y + 60) % 5 == 0), col="FFD0A0")
    g.ball((18, 20.4, 0), (3.9, 4.2, 3.9), "Claw", "EE7434")
    g.tube(smooth([(19.6, 22, 1.6), (19.4, 26.6, 3.6), (15.8, 29.4, 2.8)], 4), np.linspace(2.4, 0.6, 9), "Claw", "FFE0C0")
    g.tube(smooth([(16.6, 22.4, -1), (14.4, 26, -2), (13.6, 28.4, 0)], 4), np.linspace(2.0, 0.6, 9), "Claw", "FFE0C0")
    # face
    globe(g, (4.7, 9.0, 4.8), 4.6, (0.30, 0.95, 0.04), "FFB01E", wide=1.15)
    f = g.pick("^Head$") & g.skin() & (y > 6)
    g.fill(f & (np.abs(z - (-2.0 + 0.10 * x * x)) < 1.05) & (ax < 3.4), col="5A1A10")
    g.fill(f & (np.abs(z - (-1.6 + 0.10 * x * x)) < 0.6) & (np.abs(ax - 1.6) < 0.6), col="FFFFFF")
    both(g, (("Leg1_", "Leg5_"), ("Leg2_", "Leg6_"), ("Leg3_", "Leg7_"), ("Leg4_", "Leg8_")))


def crab_brow(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    b_ = (np.abs(z - (10.6 + (ax - 4.4) * 0.34)) < 0.62) & (np.abs(ax - 4.6) < 3.6) & (y > 8.4) & (y < 12.4 - (ax - 4) ** 2 * 0.12)
    g.fill(b_ & ~g.pick("^Eye") | b_ & (y > 11), "Head_brow", "B8420F")


def alien_queen(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    R = np.hypot(x, y)
    ang = np.arctan2(ax, y)
    SKIN, GOLD, PINK, PUR = "5CE8C8", "FFC930", "FF5AD8", "7E40D8"
    # tentacles under the gown
    for i, a in enumerate([0.0, 0.8, 1.6, 2.4, 3.1416]):
        q = lambda r_, h, t=0.0: (r_ * math.sin(a + t), r_ * math.cos(a + t), h)  # noqa: E731
        c = [PINK, SKIN, "B07CFF", PINK, SKIN][i]
        P = smooth([q(7, -9), q(8.8, -12), q(8.4, -15, 0.2)], 4)
        P2 = smooth([q(8.4, -15, 0.2), q(10, -18, 0), q(13, -18.6, 0.1), q(14, -16, 0.1)], 4)
        n = i + 1
        g.tube(P, 2.2, f"Arm{n}_0", c)
        g.tube(P2, np.linspace(2.0, 0.9, len(P2)), f"Arm{n}_1", c)
        g.fill(g.pick(f"^Arm{n}_") & (np.floor(z + 60) % 4 == 0), col=mix(c, "FFFFFF", 0.55))
    # the bell is her gown, with folds and a golden hem
    hem = 15.6 + 1.0 * np.cos(ang * 10)
    rad = np.interp(z, [-12, -9, -4, 0, 3, 6], [1, 0.96, 0.80, 0.56, 0.40, 0.34]) * hem
    gown = (z > -12) & (z < 5.6) & (R <= rad) & ((R > rad - 2.6) | (z > -6))
    g.fill(gown, "Head_gown", PUR)
    fold = np.cos(ang * 10)
    g.fill(gown & (fold > 0.45), col="9A5CF0")
    g.fill(gown & (fold < -0.6), col="5E2AB4")
    g.fill(gown & (z < -9.4), col=GOLD)
    g.fill(gown & (z < -9.4) & (z > -10.6) & (np.floor(ang * 6.4) % 2 == 0), col="FFF2B0")
    g.fill(gown & (np.abs(z + 6) < 0.6) & (fold > 0.2) & g.skin(), col="7CFFF0", mat=1, flat=True)
    # body, belt, shoulders
    g.fill((R < 4.4) & (z > 4) & (z < 9), "Head_body", PUR)
    g.fill((R < 5.2) & (z > 4.4) & (z < 6.4), "Head_body", GOLD)
    g.ball((0, 4.6, 5.4), 1.7, "Jewel", PINK)
    # tall collar behind her head
    P = [(0, 0), (7, 1), (13, 5), (16.6, 12), (13.6, 12), (14.6, 18), (10.6, 17), (9, 21), (0, 21)]
    fin(g, (0, -4.4, 5), X, Z, P, "Crest_collar", PINK, thick=2, round_=False, rim=GOLD, rimw=1.2, rays=17, raycol="C42EA8")
    # the head: wide, with a long crown of a skull
    hd = g.ball((0, 0.4, 15.4), (9.4, 8.2, 8.2), "Head", SKIN)
    hd |= g.ball((0, -1.4, 20.6), (7.8, 7.4, 6.4), "Head", SKIN)
    bands(g, hd, (z - 16) / 9, ["34BFA4", "4CD8B8", "74F2D6", "A8FFEA"], [-0.62, -0.2, 0.5], 0.05, 1.0)
    for a, c, r in [(7.4, 20.4, 1.2), (5.6, 23.4, 0.9), (8.6, 17.4, 0.8)]:
        g.fill(hd & g.skin() & (np.hypot(ax - a, z - c) < r), col="2FA890")
    # crown
    ry = np.hypot(x / 8.0, (y + 1) / 7.6)
    ring = (ry < 1.04) & (ry > 0.6) & (z > 22) & (z < 24.8)
    g.fill(ring, "Crown", GOLD)
    aa = np.arctan2(ax, y + 1)
    k = np.abs((aa / (math.pi / 5) + 0.5) % 1 - 0.5) * 2
    hgt = np.where(aa < 0.3, 7.4, 5.0)
    pt = (ry < 1.04) & (ry > 0.72) & (z >= 24) & (z < 24 + hgt * (1 - k * 1.4))
    g.fill(pt, "Crown", GOLD)
    g.fill((g.pick("^Crown")) & (z > 23.8) & (z < 24.8), col="FFF2B0")
    for i in range(4):
        t = i * math.pi / 5
        g.ball((8.0 * math.sin(t), -1 + 7.8 * math.cos(t), 23.2), 1.35, "Crown_gem", [PINK, "7CFFF0"][i % 2])
        g.ball((7.0 * math.sin(t), -1 + 6.8 * math.cos(t), 24.4 + (7.0 if i == 0 else 4.6)), 1.3, "Crown_gem", ["7CFFF0", PINK][i % 2])
    # antennae
    g.tube(smooth([(5, -2, 23), (10, -1, 27), (13.4, 1, 27.6)], 5), 0.8, "Antenna", "34BFA4", over=False)
    g.ball((14.6, 1.4, 28.4), 2.0, "Antenna", "7CFFF0", mat=1, flat=True)
    # big proud eyes with lashes, lips
    globe(g, (4.9, 5.8, 15.6), 4.4, (0.32, 0.94, 0.02), "E030C8", wide=1.2)
    f = g.pick("^Head$") & g.skin() & (y > 4)
    g.fill(f & (((x / 2.4) ** 2 + ((z - 10.6) / 1.5) ** 2) < 1), col="FF3E9E")
    g.fill(f & (np.abs(z - 10.7) < 0.5) & (ax < 1.8), col="8A1460")
    g.fill(f & (np.hypot((ax - 7) * 0.8, z - 11) < 1.3), col="FF9CE4")
    # arms; one holds a sceptre
    g.tube(smooth([(4.6, 0, 7.4), (8.6, 2, 5), (11, 5.6, 5.4)], 4), 1.6, "Head_arm", "4CD8B8")
    g.ball((11.4, 6.4, 5.8), 1.8, "Head_arm", "74F2D6")
    g.fill(g.pick("_arm$") & (ax > 7.4) & (ax < 9), col=GOLD)
    both(g)
    g.tube([(-11.6, 7.6, -5), (-11.6, 7.6, 14)], 0.75, "Head_sceptre", GOLD, over=False)
    g.ball((-11.6, 7.6, 16.4), 2.5, "Head_sceptre", PINK)
    g.fill(g.pick("_sceptre") & (np.hypot(np.hypot(x + 12.4, y - 8.8), z - 17.6) < 1.2), col="FFFFFF")
    for d in ((2.6, 0), (-2.6, 0), (0, 2.6)):
        g.tube([(-11.6, 7.6, 13.4), (-11.6 + d[0], 7.6 + d[1], 15.4)], [1.2, 0.6], "Head_sceptre", GOLD, over=False)


def queen_lashes(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    for a in (0, 1, 2):
        c = np.array([6.4 + a * 1.4, 7.8 - a * 1.4, 19.4 - a * 1.5])
        for sg in (1, -1):
            e = c * np.array([sg, 1, 1])
            g.tube([e, e + np.array([sg * (0.9 + a * 0.5), 1.0, 1.9 - a * 0.4])], [0.7, 0.5], "Head_lash", "2A1450", over=False)



# ------------------------------------------------------------------------------------------------ turtles
FL = (("Flip1_", "Flip2_"), ("Flip3_", "Flip4_"))


def turtle(g, dark, mid_, light, belly, spots, zh=3.0):
    """body, head and four flippers; the thing on the back comes on top"""
    x, y, z = g.centres()
    ax = np.abs(x)
    b_ = g.ball((0, -2, 0), (12.6, 15, 4.6), "Head_body", mid_)
    g.fill(b_ & (z < -1), col=belly)
    g.fill(b_ & (z < -1) & (np.floor(y + 60) % 5 == 0), col=mix(belly, "000000", 0.18))
    g.tube([(0, 10, 0.6), (0, 17, zh - 0.6)], [4.6, 4.0], "Neck", mid_)
    hd = g.ball((0, 20.6, zh), (6.4, 7, 6), "Head", mid_)
    hd |= g.ball((0, 24.6, zh - 1.6), (4.6, 4, 3.6), "Head", mid_)
    bands(g, hd | g.pick("^Neck$"), (z - zh) / 6, [belly, light, mid_, dark], [-0.42, -0.02, 0.62], 0.05, 1.0)
    # front flippers, long and swept back
    P = [(-2, 4), (6, 5), (13, 1.6), (18.6, -5.4), (20, -10.4), (17.4, -10.6), (12, -7), (6, -5), (-2, -4)]
    fin(g, (9.4, 8, -0.4), (0.97, 0, -0.22), Y, P, "Flip1_0", mid_, thick=3, rim=light)
    g.fill(g.pick("^Flip1_0") & (ax > 19), "Flip1_1")
    fin(g, (7.6, -13, -0.8), (0.72, -0.66, -0.16), (0.6, 0.7, 0), [(-2, 3), (4, 4), (9.4, 2.4), (10, -1.6), (5, -4), (-2, -3)], "Flip3_0", mid_, thick=2, rim=light)
    g.tube([(0, -15, -0.6), (0, -20, -1)], [1.8, 0.7], "Tail1_0", mid_)
    r = np.random.RandomState(11)
    f = g.pick("^Flip") & upper(g)
    for _ in range(26):
        a, c = r.uniform(9, 30), r.uniform(-22, 13)
        g.fill(f & (np.hypot(ax - a, y - c) < r.uniform(0.7, 1.3)), col=spots)
    hs = g.pick("^Head$") & g.skin() & (z > zh + 1.6)
    for a, c, q in [(0, 21, 1.5), (2.6, 18.4, 1.1), (2.4, 24, 0.9), (4.6, 16.4, 0.9)]:
        g.fill(hs & (np.hypot(ax - a, y - c) < q), col=spots)
    mouth(g, 20.6, lambda t: zh - 2.4 + max(0, 24.4 - t) * 0.5, mix(dark, "000000", 0.45))
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(y - 26.8) < 0.7) & (np.abs(z - zh - 0.4) < 0.6), col=mix(dark, "000000", 0.45))
    socket(g, 20.4, zh + 1.4, 3.4, dark)


def saturn_turtle(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    turtle(g, "5A30A8", "8A52E0", "B98CFF", "FFE9B8", "FFE27A")
    # the planet
    c = (0, -3, 8.6)
    R = np.sqrt(((x - c[0]) / 11) ** 2 + ((y - c[1]) / 11.6) ** 2 + ((z - c[2]) / 10.6) ** 2)
    pl = (R <= 1) & (z > 1.6)
    tilt = 0.30
    hgt = (z - c[2]) - tilt * (y - c[1])
    g.fill(pl, "Head_planet", "E6BE78")
    wave = 0.5 * np.sin(np.arctan2(x, y - c[1]) * 6)
    for lo, cc in [(-99, "B8803C"), (-6, "D8A050"), (-3.4, "F2D08C"), (-1.6, "D8A050"), (0.6, "FFE9B8"), (3.0, "E8B866"), (5.0, "FFE9B8"), (7.0, "D8A050"), (8.6, "B98CFF")]:
        g.fill(pl & (hgt + wave >= lo), col=cc)
    storm = pl & g.skin() & (((ax - 7) / 2.6) ** 2 + ((hgt - 3.6) / 1.5) ** 2 < 1) & (y > -4)
    g.fill(storm, col="E8703C")
    g.fill(storm & (((ax - 7) / 1.3) ** 2 + ((hgt - 3.6) / 0.7) ** 2 < 1), col="FFC08A")
    # shell rim holds it
    rim = (np.hypot(x / 13.4, (y + 2) / 15.8) < 1) & (np.hypot(x / 10.6, (y + 2) / 12.6) > 1) & (np.abs(z - 2.2) < 1.3)
    g.fill(rim, "Head_shell", "FFC94A")
    g.fill(rim & (z > 2.6), col="FFE99A")
    g.fill(rim & (np.floor(np.arctan2(ax, y + 2) * 7) % 2 == 0), col="D8982A")
    # the rings, higher in front so that they pass over the head
    D = np.hypot(x, (y - c[1]) * math.hypot(1, tilt))
    ring = (np.abs(hgt) < 0.72) & (D > 14.4) & (D < 23.4) & (g.id == 0)
    g.fill(ring, "Head_ring", "B98CFF")
    ring &= g.pick("_ring$")
    for lo, cc in [(14.4, "FFE9B8"), (16.4, "E6BE78"), (17.6, "FFF6DC"), (19.0, "8A52E0"), (20.0, "B98CFF"), (21.8, "E2CCFF")]:
        g.fill(ring & (D >= lo), col=cc)
    # small moon on the ring
    g.ball((0, -3 - 22.4 / math.hypot(1, tilt), 8.6 - tilt * 21.6), 3.2, "Head_moon", "E8ECF6")
    mo = g.pick("_moon$")
    g.fill(mo & g.skin() & (np.hypot(ax - 1.6, z - 4.4) < 1.0), col="A8B0C8")
    g.fill(mo & (z < 1), col="B8C0D4")
    both(g, FL)


def treasure_turtle(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    turtle(g, "1E6E54", "3A9C78", "7AD0A4", "F0E2B0", "1E6E54")
    WOOD, DARK, GOLD, LIGHT = "9A5C2C", "6E3C1A", "FFC428", "FFE98A"
    x0, y0, y1, z0, z1 = 10.4, -14, 8, 2.4, 11.4
    box = (ax <= x0) & (y >= y0) & (y <= y1) & (z >= z0) & (z <= z1)
    g.fill(box, "Shell_wood", WOOD)
    g.fill(box & (np.floor(z - z0) % 3 == 2), col=DARK)
    g.fill(box & (np.floor(z - z0) % 3 == 0) & (np.floor(y * 1.0 + ax) % 7 == 0), col="B87440")
    inside = (ax <= x0 - 1.6) & (y >= y0 + 1.6) & (y <= y1 - 1.6) & (z > z0 + 4)
    g.clear(inside & box)
    # gold bands on the edges and across
    e = box & (g.id > 0)
    ends = ((ax > x0 - 2).astype(int) + (np.minimum(y - y0, y1 - y) < 2) + (np.minimum(z - z0, z1 - z) < 1.6))
    g.fill(e & (ends >= 2), col=GOLD)
    g.fill(e & (z > z1 - 1.6), col=GOLD)
    g.fill(e & (z > z1 - 0.9), col=LIGHT)
    g.fill(e & (np.abs(y + 3) < 1.1), col=GOLD)
    # the open lid leans back
    th = 1.75
    q = np.hypot(y + 14.0, (z - 12.0))
    aa = np.arctan2(z - 12.0, y + 14.0)
    u, w = (y + 14) * math.cos(th) + (z - 12) * math.sin(th), -(y + 14) * math.sin(th) + (z - 12) * math.cos(th)
    arch = np.hypot((u - 8) / 8.6, w / 5.4)
    lid = (ax <= x0) & (w >= -0.2) & (arch <= 1) & ((arch > 0.76) | (ax > x0 - 1.7))
    g.fill(lid, "Shell_lid", WOOD)
    lid &= g.pick("_lid$")
    g.fill(lid & (np.floor(np.arctan2(w, u - 8) * 6) % 2 == 0) & (arch > 0.76), col=DARK)
    g.fill(lid & (ax > x0 - 1.7), col=GOLD)
    g.fill(lid & (ax > x0 - 1.7) & (arch < 0.7), col=WOOD)
    g.fill(lid & (w < 1.0), col=GOLD)
    g.fill(lid & (ax < 1.6) & (arch > 0.76), col=GOLD)
    # heaps of coins
    heap = (((x) / 9.2) ** 2 + ((y + 3) / 9.8) ** 2 + ((z - 8) / 8.0) ** 2 <= 1 + 0.10 * np.sin(x * 1.3) * np.sin(y * 1.1)) & (z > 6) & (g.id == 0)
    g.fill(heap, "Shell_gold", GOLD)
    hs = g.pick("_gold$") & g.skin()
    k = (np.floor(ax / 2) + np.floor(y / 2) + np.floor(z)) % 3
    g.fill(hs & (k == 0), col=LIGHT)
    g.fill(hs & (k == 1) & (np.floor(ax + y) % 2 == 0), col="E89A14")
    # gems, a crown and a pearl string that hangs out
    for (c, r, cc, li) in [((4.4, 2.4, 14.0), 2.1, "F0284E", "FF9AAC"), ((7.0, -5, 13.0), 2.0, "28A0FF", "A8DEFF"), ((3.2, -8.6, 15.0), 1.8, "2CD66A", "B0FFC8"), ((7.4, 3.8, 11.8), 1.5, "2CD66A", "B0FFC8")]:
        o = np.abs(x - c[0]) + np.abs(y - c[1]) + np.abs(z - c[2]) <= r * 1.55
        g.fill(o, "Jewel", cc)
        g.fill(o & (x + y + z > sum(c) + r * 0.5), col=li)
    cr = (np.hypot(x, y + 2.6) < 4.0) & (np.hypot(x, y + 2.6) > 2.5) & (z > 14.6)
    t = np.abs((np.arctan2(ax, y + 2.6) / (math.pi / 3) + 0.5) % 1 - 0.5) * 2
    g.fill(cr & (z < 17), "Shell_crown", "FFD84A")
    g.fill(cr & (z >= 17) & (z < 17 + 4.4 * (1 - t)), "Shell_crown", LIGHT)
    g.fill(cr & (np.abs(z - 15.9) < 0.6) & (t < 0.4), "Shell_crown", "F0284E")
    P = smooth([(8.6, 5.4, 12.2), (11.4, 4.4, 11.4), (11.9, 1.4, 7.6), (11.9, -1.6, 9.6)], 5)
    for i in range(0, len(P), 2):
        g.ball(P[i], 1.05, "Shell_pearl", "FFFFFF")
    # lock and a gold collar with a key
    g.box((-2.2, 7.4, 4.6), (2.2, 9.4, 10), "Shell_lock", GOLD)
    g.fill(g.pick("_lock") & (y > 8.4) & (ax < 0.9) & (z > 5.8) & (z < 8.6), col="3A1E10")
    col_ = (np.hypot(x, z - 1.6) < 5.4) & (np.abs(y - 13.2) < 1.1)
    g.fill(col_, "Neck_collar", GOLD)
    g.fill(col_ & (np.floor(np.arctan2(x, z - 1.6) * 5) % 2 == 0), col=LIGHT)
    both(g, FL)


# ------------------------------------------------------------------------------------------------ axolotls
LG = (("Leg1_", "Leg2_"), ("Leg3_", "Leg4_"))


def axolotl(g, back, mid_, light, belly, foot, tailrim, spot):
    x, y, z = g.centres()
    m, v = loft(g, [(-14, 0.4, 2.2, 3, 3), (-8, 0, 4.6, 4.6, 4.6), (0, 0, 6.6, 6, 6), (8, 0, 7, 6.2, 6.2), (12, 0.4, 7, 6, 6)], "Spine1_0", mid_)
    t, tv = loft(g, [(-31, 1.6, 0.7, 0.9, 0.9), (-22, 1, 1.4, 1.8, 1.8), (-13, 0.4, 2.4, 3.2, 3.2)], "Spine1_2", mid_)
    al = m | t
    cut(g, al, [90, 3, -4, -12, -18, -24])
    hd = g.ball((0, 15.4, 1.4), (11.4, 9.4, 7.8), "Head", mid_)
    hd |= g.ball((0, 19.6, 0), (8.6, 7, 5.8), "Head", mid_)
    bands(g, al, np.where(t & ~m, tv, v), [belly, light, mid_, back], [-0.5, -0.1, 0.6], 0.06, 0.9)
    bands(g, hd, (z - 1) / 7.8, [belly, light, mid_, back], [-0.42, -0.02, 0.66], 0.05, 1.0)
    # the tail is one tall leaf
    up = [(-7, 5), (-13, 8.4), (-20, 10.4), (-27, 9), (-34, 4.4), (-37, 1.6), (-32, 0.6)]
    lo = [(-9, -3), (-15, -5), (-21, -6.4), (-27, -5), (-33, -1.4), (-37, 1.6), (-32, 2)]
    for q in (up, lo):
        fin(g, (0, 0, 0), Y, Z, q, "Spine_tmp", light, thick=1, rim=tailrim, rimw=1.2)
    tm = g.pick("^Spine_tmp")
    g.fill(tm & (np.floor(y * 1.0 + np.abs(z - 1) * 0.6 + 80) % 4 == 0), col=mid_)
    cut(g, tm, [90, 3, -4, -12, -18, -24], tail="_edge")
    # short legs with toes
    for n, yy, s in ((1, 7.4, 0.35), (3, -5.4, -0.45)):
        A, B, C = np.array((5.6, yy, -3.4)), np.array((10.4, yy + s * 3, -5.4)), np.array((12.4, yy + 1.6, -9.6))
        g.tube([A, B], [2.3, 2.0], f"Leg{n}_0", mid_)
        g.tube([B, C], [2.0, 1.7], f"Leg{n}_1", light)
        for d in ((1.9, 1.4), (0.4, 2.4), (-1.2, 1.8)):
            g.tube([C, C + np.array((d[0], d[1], -0.9))], [1.1, 0.7], f"Leg{n}_1", foot)
    s = upper(g) & (g.pick("^Head$"))
    for a, c, r in [(3, 17.4, 1.2), (6, 13, 1.0), (1.4, 21.4, 0.9), (0.6, 13.4, 1.0), (5.4, 20.6, 0.7)]:
        g.fill(s & (np.hypot(np.abs(x) - a, y - c) < r), col=spot)
    return al, hd


def axo_face(g, dark, blush, sock):
    mouth(g, 14.6, lambda t: -2.6 + max(0, 19.4 - t) * 0.42, dark)
    dots(g, g.pick("^Head$"), [(12.6, -1.8, 1.7)], blush)
    socket(g, 17.0, 3.0, 3.6, sock)


def gill(g, o, d, L, col, fringe, piece="Crest_gill", r=1.5):
    """one feathery gill: a stalk with fringes on both sides"""
    o, d = np.asarray(o, float), np.asarray(d, float) / np.linalg.norm(d)
    side = np.cross(d, (0, 1, 0))
    side /= np.linalg.norm(side)
    P = [o + d * L * t + np.array((0, -1, 0.6)) * (t ** 2) * L * 0.35 for t in np.linspace(0, 1, 6)]
    for i in range(1, 6):
        for sg in (1, -1):
            k = (3.6 - i * 0.35)
            g.tube([P[i], P[i] + side * sg * k + d * 1.6 + np.array((0, -1.4, 0))], [1.05, 0.6], piece, fringe)
    g.tube(P, np.linspace(r, 0.8, 6), piece, col)


def leaves(g, col, rim, vein, light):
    """three big leaf gills on each side"""
    x, y, z = g.centres()
    for d, o, L in [((0.62, -0.30, 0.78), (6.8, 9.4, 5), 15), ((0.97, -0.34, 0.24), (9.4, 9.4, 2), 14), ((0.90, -0.34, -0.40), (9, 9.6, -1.4), 11)]:
        d = np.array(d) / np.linalg.norm(d)
        up_ = np.array((-d[2], 0, d[0]))
        fin(g, o, d, up_, [(0, 1.4), (L * 0.35, 3.4), (L * 0.72, 2.9), (L, 0.2), (L * 0.72, -2.7), (L * 0.35, -3.2), (0, -1.4)], "Crest_gill", col, thick=2, rim=rim)
        gl = g.pick("_gill$")
        q = np.stack([x, y, z], -1) - np.array(o)
        h, w_ = q @ d, q @ up_
        near = gl & (h > 0) & (h < L) & (np.abs(w_) < 3.6) & (np.abs(q @ np.cross(d, up_)) < 1.8)
        g.fill(near & (np.abs(w_) < 0.8) & (h < L - 1.6), col=vein)
        g.fill(near & (np.abs(w_) >= 0.8) & (np.abs(w_) < 2.0) & (np.floor(h - np.abs(w_) + 40) % 3 == 0) & (h < L - 2), col=light)


def axolotl_royale(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    al, hd = axolotl(g, "FF8FB4", "FFA9C6", "FFC4D8", "FFE4EC", "FF7AA6", "E63C73", "F0709C")
    GOLD, LIGHT = "FFC828", "FFEC9A"
    leaves(g, "F0447E", GOLD, "A81850", "FF8FB4")
    # velvet cape with a fur edge and gold crosses
    R = np.sqrt((x / np.interp(y, [-13, -8, 0, 8, 12], [5.6, 6.8, 9.0, 9.0, 8.6])) ** 2 + (z / np.interp(y, [-13, -8, 0, 8, 12], [6, 6.8, 8.4, 8.4, 8])) ** 2)
    cape = (R <= 1) & (R > 0.72) & (y > -13) & (y < 9.4) & (z > -3.4 - (9 - y) * 0.06) & (g.id == 0)
    g.fill(cape, "Spine_tmp", "C81E50")
    g.fill(cape & (np.cos(np.arctan2(x, z) * 9) > 0.5), col="E63C73")
    fur = cape & ((y < -10.6) | (y > 7.4) | (z < -1.6 - (9 - y) * 0.06))
    g.fill(cape & (np.floor(y + 60) % 5 == 0) & (np.floor(ax * 1.0 + np.floor(y / 5) % 2 * 2.5) % 5 == 0) & ~fur, col=GOLD)
    g.fill(cape & nd.binary_dilation(fur, iterations=1) & ~fur, col=GOLD)
    g.fill(fur, col="FFFFFF")
    g.fill(fur & (np.floor(y * 0.8 + ax * 0.9 + z * 0.9 + 60) % 5 == 0) & (np.floor(ax - z + 60) % 3 == 0), col="1E1A24")
    cut(g, cape, [90, 3, -4, -12], tail="_cape")
    g.ball((0, 9.6, -5.6), 1.9, "Spine1_0_clasp", GOLD)
    # crown
    r_ = np.hypot(x, y - 14)
    g.fill((r_ < 6.2) & (z > 7.4) & (z < 10), "Crown", GOLD)
    g.fill((r_ < 6.2) & (z > 9) & (z < 10), "Crown", LIGHT)
    t = np.abs((np.arctan2(ax, y - 14) / (math.pi / 4) + 0.5) % 1 - 0.5) * 2
    pt = (r_ < 6.2) & (r_ > 4.4) & (z >= 10) & (z < 10 + 6.4 * (1 - t * 1.4))
    g.fill(pt, "Crown", GOLD)
    g.ball((0, 14, 9.6), (4.4, 4.4, 4.4), "Crown_velvet", "C81E50", over=False)
    for i in range(5):
        q = i * math.pi / 4
        c = (6 * math.sin(q), 14 + 6 * math.cos(q))
        g.ball((c[0], c[1], 8.8), 1.15, "Crown_jewel", ["3FD0FF", "FF4A78", "4CE08A"][i % 3])
        g.ball((c[0] * 0.92, 14 + 5.4 * math.cos(q), 16.4), 1.15, "Crown_jewel", "FFFFFF")
    axo_face(g, "A02858", "FF6E98", "D8527F")
    both(g, LG)


def glacier_axolotl(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    al, hd = axolotl(g, "6CBCF4", "9CD8FC", "C8ECFF", "FFFFFF", "FF9AC0", "3C9CF0", "5AB4F4")
    # frozen gills: long ice crystals with small ones beside them
    leaves(g, "3C9CF4", "F4FCFF", "1C5CC8", "9AE0FF")
    crystal(g, (6.4, 8.4, 5.4), (0.34, -0.5, 0.8), 9, 1.9, "Crest_ice", ICE, tip=0.6, over=False)
    # icebergs on the back, with snow on top
    for yy, L, r in [(6, 7.4, 2.6), (0.6, 10.4, 3.2), (-5.4, 8, 2.6), (-10.4, 5.6, 2.0)]:
        crystal(g, (0, yy, 3.4), (0, -0.28, 1), L, r, "Spine_tmp", ICE, over=False)
    crystal(g, (2.6, 3, 3), (0.5, -0.1, 0.9), 6.4, 1.8, "Spine_tmp", ICE2, over=False)
    crystal(g, (2.4, -4, 2.6), (0.55, -0.2, 0.85), 5.6, 1.6, "Spine_tmp", ICE2, over=False)
    cut(g, g.pick("^Spine_tmp"), [90, 3, -4, -12], tail="_ice")
    snow = g.id > 0
    cap = (np.hypot(x, y - 13) < 5.4 + 0.8 * np.sin(np.arctan2(x, y - 13) * 5)) & (z > 7.2) & (z < 9.8 - np.hypot(x, y - 13) * 0.18)
    g.fill(cap, "Head_snow", "FFFFFF")
    g.fill(cap & (z < 8.2), col="DDEFFC")
    # snowflake on the forehead and on the side
    s = outer(g) & al
    for yy, zz in ((3.6, 0.6),):
        d = np.minimum.reduce([np.abs((y - yy) * math.sin(t) - (z - zz) * math.cos(t)) for t in (0, math.pi / 3, 2 * math.pi / 3)])
        r = np.hypot(y - yy, z - zz)
        g.fill(s & (r < 3.6) & (d < 0.55), col="FFFFFF")
    axo_face(g, "2C6FB8", "FF9CC4", "4A9CE0")
    both(g, LG)


# ------------------------------------------------------------------------------------------------ puffers that are planets or gems
def puffer(g, r, col, fincol, rim, ray):
    x, y, z = g.centres()
    b_ = g.ball((0, 2, 0), r, "Head", col)
    g.tube([(0, 2 - r + 1.6, 0), (0, 2 - r - 3.6, 0)], [4.4, 2.6], "Spine1_0", col)
    upfin(g, 2 - r - 2.6, 0, [(1.4, 2), (-4, 7.4), (-9.4, 8.6), (-10.6, 3), (-8.8, 0), (-10.6, -3), (-9.4, -8.6), (-4, -7.4), (1.4, -2)], "Spine1_1", fincol, rim=rim, thick=3, rays=9, raycol=ray)
    fin(g, (r - 1.6, -1, -3.4), (0.72, -0.62, 0.12), (0, 0.2, 1), [(-1, 2.6), (3.4, 5.4), (7.6, 4.6), (9, 0.4), (7.6, -4), (3.4, -4.6), (-1, -2.6)], "Fin_pectoral_L", fincol, rim=rim, thick=3, rays=6, raycol=ray)
    return b_


def puff_face(g, r, lips, dark, blush, zf=-2.6):
    x, y, z = g.centres()
    yy = 2 + math.sqrt(max(r * r - zf * zf, 0))
    g.ball((0, yy - 0.2, zf), (3.0, 1.9, 2.0), "Head_lips", lips)
    g.fill(g.pick("_lips") & g.skin() & (np.abs(z - zf) < 0.6) & (np.abs(x) < 2.3) & (y > yy), col=dark)
    dots(g, g.pick("^Head$"), [(7.6, zf - 0.4, 1.8)], blush)


def tiny_planet(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    r = 13.6
    b_ = puffer(g, r, "2F86E8", "28B4B0", "A8F4E4", "1C8A90")
    n = np.stack([ax, y - 2, z], -1) / r
    # seas: deeper at the bottom
    g.fill(b_ & (z < -5), col="2470CC")
    g.fill(b_ & (np.sin(z * 1.9 + 1.4 * np.sin(y * 0.8)) > 0.88) & g.skin(), col="5AAEFF")
    # land in soft blobs with a beach round it
    L = [((0.15, -0.35, 0.95), 0.46), ((0.35, 0.05, 0.95), 0.30), ((0.88, -0.45, 0.1), 0.40), ((0.95, -0.15, -0.28), 0.27), ((0.3, 0.35, -0.9), 0.36), ((0.45, -0.75, -0.5), 0.26), ((0.6, -0.72, 0.45), 0.22)]
    f = np.max([rr - np.linalg.norm(n - np.array(c) / np.linalg.norm(c), axis=-1) for c, rr in L], 0) + 0.035 * np.sin(ax * 1.7) * np.sin(y * 1.5 + z)
    sk = b_ & nd.binary_dilation(~b_)
    g.fill(sk & (f > -0.07), col="F6DE9A")
    land = sk & (f > 0)
    g.fill(land, col="58C24A")
    g.fill(land & (f > 0.14), col="3E9E3C")
    low = nd.binary_dilation(land & (f > 0.05), np.ones((3, 3, 3))) & (g.id == 0) & (np.linalg.norm(n, axis=-1) < 1.09)
    g.fill(low, "Head_land", "6AD45A")
    g.fill(g.pick("_land") & (f > 0.16), col="4CB446")
    # snowy mountain, trees, a tiny lighthouse
    c = np.array((0, -3.4, 12.6))
    h = z - c[2]
    q = np.hypot(x, y - c[1])
    mt = (h > -1) & (h < 8.4) & (q < 5.0 * (1 - h / 8.8) + 0.5)
    g.fill(mt, "Head_rock", "8E7A6E")
    g.fill(mt & (np.floor(ax + y + z) % 3 == 0), col="75635A")
    g.fill(mt & (h > 4.6 + 0.7 * np.sin(np.arctan2(x, y - c[1]) * 5)), col="FFFFFF")
    for a, yy, zz in [(5.6, 0.6, 12.0), (7.0, -4.4, 10.2), (3.0, 4.4, 13.0), (12.8, -5.4, 2.4)]:
        d = np.array((a, yy - 2, zz)) / np.linalg.norm((a, yy - 2, zz))
        o = np.array((0, 2, 0)) + d * r
        g.tube([o, o + d * 2.4], 0.7, "Head_wood", "7A4E2A")
        g.tube([o + d * 1.6, o + d * 5.4], [2.0, 0.5], "Head_trees", "1F8A44")
        g.fill(g.pick("_trees") & (np.floor(np.linalg.norm(np.stack([ax, y - 2, z], -1), axis=-1)) % 2 == 0), col="2FAE58")
    # clouds just over the sea
    for c, s in [((0.86, 0.10, 0.52), 1.0), ((0.72, -0.05, -0.66), 0.9), ((0.30, 0.62, 0.72), 0.75), ((0.84, -0.62, 0.42), 0.75)]:
        d = np.array(c) / np.linalg.norm(c) * (r + 1.0) + np.array((0, 2, 0))
        for o, k in [((0, 0, 0), 2.2), ((0, 2.6, -0.4), 1.6), ((0, -2.6, -0.3), 1.7), ((0, 0.6, 1.2), 1.6)]:
            g.ball(d + np.array(o) * s, k * s, "Head_cloud", "FFFFFF")
    cl = g.pick("_cloud")
    g.fill(cl & np.roll(g.id == 0, 1, 2), col="D4E4F6")
    puff_face(g, r, "FF9CB4", "8A2E50", "FF8FB0")
    both(g)
    # the moon goes round on one side and up
    m = np.array((-13.4, -8.4, 14.4))
    g.ball(m, 3.7, "Head_moon", "E6E9F2")
    mo = g.pick("_moon")
    for d in ((1.4, 3, 1.6), (-3.4, 1, 0), (-1, -1, 3.4), (1, 2.6, -2.2)):
        g.fill(mo & (np.linalg.norm(np.stack([x, y, z], -1) - m - np.array(d), axis=-1) < 1.35), col="A6AEC4")
    g.fill(mo & (z < m[2] - 2), col="C4CADA")


def ringed_planet(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    r = 13.4
    b_ = puffer(g, r, "E0A060", "9A5CF0", "DCC0FF", "6A34C0")
    tl = -0.34  # the front of the ring hangs low, under the mouth
    h = z - tl * (y - 2)
    w = 0.6 * np.sin(np.arctan2(x, y - 2) * 5)
    for lo, cc in [(-99, "B87238"), (-8.4, "D08C4C"), (-5.0, "F2C88A"), (-2.8, "FFE9C0"), (0.6, "E0A060"), (3.4, "F2C88A"), (5.0, "D08C4C"), (7.0, "FFE0A4"), (9.6, "C47CFF"), (11.4, "A05CF0")]:
        g.fill(b_ & (h + w >= lo), col=cc)
    sk = b_ & g.skin()
    st = sk & (((y + 3.4) / 3.0) ** 2 + ((h - 4.4) / 1.8) ** 2 < 1)
    g.fill(st, col="E0603C")
    g.fill(st & (((y + 3.4) / 1.5) ** 2 + ((h - 4.4) / 0.8) ** 2 < 1), col="FFB48A")
    D = np.hypot(x, (y - 2) * math.hypot(1, tl))
    ring = (np.abs(h) < 0.74) & (D > 15.8) & (D < 25)
    ring &= g.id == 0
    g.fill(ring, "Head_ring", "FFE9C0")
    ring &= g.pick("_ring$")
    for lo, cc in [(15.8, "8A4CE8"), (17.4, "B07CFF"), (19.0, "FFF4D8"), (20.0, "F2C88A"), (21.4, "FFE9C0"), (22.6, "B07CFF"), (23.6, "E2CCFF")]:
        g.fill(ring & (D >= lo), col=cc)
    # stars that ride on the ring
    for t, cc in [(0.55, "FFF27A"), (1.35, "7CF0FF"), (2.2, "FFF27A"), (2.8, "FF9CE4")]:
        c = np.array((20.4 * math.sin(t), 2 + 20.4 * math.cos(t) / math.hypot(1, tl), 0))
        c[2] = tl * (c[1] - 2) + 1
        q = np.abs(x - c[0]) + np.abs(y - c[1]) + np.abs(z - c[2])
        g.fill((q < 2.7) & (g.id == 0), "Head_star", cc)
    upfin(g, 0, r - 1, [(4, 0), (3, 4.4), (-1, 7.4), (-6, 6.6), (-8, 2), (-7, -2)], "Fin_back", "9A5CF0", rim="DCC0FF", rays=6, raycol="6A34C0", thick=3)
    puff_face(g, r, "FF8E70", "7A2A2A", "FFA07A")
    both(g)


def prism_puffer(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    r = 13
    b_ = puffer(g, r, "9AF0FF", "FF8CF4", "FFFFFF", "D85AD8")
    # a cut gem: flat sides in rainbow pastels with white edges
    N = 22
    i = np.arange(N) + 0.5
    ph, th = np.arccos(1 - 2 * i / N), math.pi * (1 + 5 ** 0.5) * i
    D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
    n = np.stack([ax, y - 2, z], -1)
    q = n @ D.T
    k = np.argmax(q, -1)
    gem = b_ & (np.max(q, -1) < r * 0.93)
    g.clear(b_ & ~gem)
    pal = ["6CE6FF", "FF9CF4", "B894FF", "8CF8CC", "FFE07C", "FFA8CC", "84B4FF"]
    for j in range(N):
        hue = int((D[j, 2] + 1) * 3.4 + abs(D[j, 1]) * 2.2) % 7
        g.fill(gem & (k == j), col=mix(pal[hue], "FFFFFF", 0.12 if D[j, 2] > 0.3 else 0.0) if D[j, 2] > -0.4 else mix(pal[hue], "4A3C90", 0.14))
    e = gem & np.logical_or.reduce([(np.roll(k, 1, a) != k) & np.roll(gem, 1, a) for a in range(3)]) & g.skin()
    g.fill(e, col="FFFFFF")
    # rainbow crystal spines
    H = [("FF9AA8", "FF6A80", "D84468"), ("FFC890", "FFA24C", "E07C28"), ("FFF2A0", "FFDC50", "E0B020"), ("B4FFB8", "70E888", "3CB868"), ("A8F4FF", "5CD4FF", "2C9CE8"), ("D8C0FF", "AC84FF", "7C50E0")]
    S = [((0.0, -0.1, 1.0), 13, 3.1, 5), ((0.42, -0.10, 0.9), 9.4, 2.3, 4), ((0.75, -0.16, 0.62), 8.4, 2.1, 3), ((0.95, -0.36, 0.20), 7.4, 1.9, 2), ((0.86, -0.3, -0.5), 7.4, 1.9, 1), ((0.45, -0.1, -0.9), 7.4, 1.9, 0), ((0.0, -0.55, 0.85), 9.4, 2.4, 0), ((0.42, -0.68, 0.62), 8.4, 2.1, 5), ((0.62, -0.75, 0.05), 7.4, 1.8, 3), ((0.4, -0.7, -0.6), 7.4, 1.9, 4), ((0.0, 0.05, -1.0), 7, 1.9, 2)]
    for d, L, rr, h in S:
        d = np.array(d) / np.linalg.norm(d)
        crystal(g, np.array((0, 2, 0)) + d * (r - 2), d, L, rr, "Spikes", (*H[h], "FFFFFF"), tip=0.5, over=False)
    puff_face(g, r - 0.6, "FF7AB8", "8A2466", "FF9CD4")
    socket(g, 5.8, 2.8, 6.0, "84B4FF")
    both(g)



# ------------------------------------------------------------------------------------------------ half fossil, robot, dragon, koi, ship whales
def fossil(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    rows = [(-23, 0, 2, 4.2, 4.2), (-15, 0, 4.4, 7, 7), (-4, 0, 7.4, 9, 9), (7, 0, 8.8, 9, 9.4), (15, 0, 8.6, 7.8, 8.8), (21, -0.8, 7, 5.6, 7), (25, -1.6, 4.8, 3.4, 4.8), (26.6, -2, 3, 1.8, 3)]
    m, v = loft(g, rows, "Head", "46789A", p=2.4)
    BONE, SHADE, LIGHT = "E4D2A8", "B89C6C", "FFF4D6"
    # the living half ends in a jagged edge
    e = 2.0 + 1.7 * np.sign(np.sin(np.arctan2(ax, z) * 5.5)) + 0.9 * np.sin(z * 1.7)
    live = m & (y > e)
    dead = m & ~live
    bands(g, live, v, ["C4E6F4", "74B0D0", "4A86AC", "356C94", "24547C"], [-0.7, -0.4, 0.3, 0.74], 0.06, 0.8)
    scales(g, live & (y < 9) & (np.abs(v) < 0.8), "24547C", None, 4, 3)
    r = np.random.RandomState(4)
    for a, c in [(6.4, 4), (8.6, -1.4), (5, -4.6), (7.6, 6.6), (12, 5.6), (4.6, 1.2), (13.6, -4.4)]:
        dots(g, live, [(a, c, 0.95)], "E8F8FF")
    # amber glows where flesh turns to stone
    am = live & (y < e + 1.7)
    g.fill(am, col="FFB020")
    g.fill(am & (y < e + 0.9), col="FFE27A")
    inner = live & (y < e + 1.2) & (np.hypot(x / 8, z / 9) < 0.80)
    g.fill(inner, col="FF8A1C", mat=1, flat=True)
    # the other half: only bones
    lf = [PchipInterpolator([q[0] for q in rows], [q[k] for q in rows]) for k in range(1, 5)]
    W, U = lf[1](np.clip(y[0, :, 0], -23, 26))[None, :, None], lf[2](np.clip(y[0, :, 0], -23, 26))[None, :, None]
    rr = np.sqrt((x / W) ** 2 + (z / U) ** 2)
    g.clear(dead)
    rib = dead & (rr > 0.72) & (np.floor(y * 1.0 - np.abs(z) * 0.3 + 60) % 5 < 2) & (y > -18) & (ax > 0.8)
    g.fill(rib, "Spine_tmp", BONE)
    g.fill(rib & (z < -2.5), col=SHADE)
    g.fill(rib & (z > 4), col=LIGHT)
    vert = (y < 6) & (y > -25) & (np.hypot(x, z) < np.where(np.floor(y + 60) % 5 < 2, 2.8, 2.0))
    g.fill(vert & (g.id == 0), "Spine_tmp", LIGHT)
    g.fill(g.pick("_tmp") & vert & (np.floor(y + 60) % 5 >= 2), col=SHADE)
    sp = (ax < 1.1) & dead & (np.abs(z) > 1.5) & (np.floor(y - np.abs(z) * 0.3 + 60) % 5 < 2)
    g.fill(sp & (g.id == 0), "Spine_tmp", BONE)
    J = [9, 2, -5, -12, -18]
    cut(g, live, J)
    cut(g, g.pick("_tmp$"), J, tail="_bone")

    def bonefin(yy, zz, P, name, n):
        q = fin(g, (0, yy, zz), Y, Z, P, name, BONE, thick=2, rays=n, raycol=LIGHT, rim=SHADE)
        # gaps between the bones
        c = (np.array(P[0]) + np.array(P[-1])) / 2 + np.array((yy, zz))
        t = np.arctan2(z - c[1], y - c[0])
        d = np.hypot(y - c[0], z - c[1])
        g.clear(q & (np.cos(t * n * 1.5) > 0.35) & (d > 4.6))
    bonefin(-9, 7, [(4, -1), (3, 5), (0, 9.4), (-6, 9), (-8, 4), (-6, -1)], "Spine1_2_boneb", 6)
    bonefin(-10, -7, [(4, 1), (3, -5), (0, -9), (-6, -9), (-8, -4), (-6, 1)], "Spine1_2_boneb", 6)
    bonefin(-20, 0, [(2, 4), (-3, 9.4), (-9, 11), (-14, 8), (-16, 0), (-14, -8), (-9, -11), (-3, -9.4), (2, -4)], "Spine1_4_boneb", 6)
    g.tube([(0, -20, 0), (0, -36, 0)], [1.8, 0.9], "Spine1_4_boneb", LIGHT)
    upfin(g, 7, 7.4, [(4, 0), (3, 6), (0, 10), (-5, 9), (-5, 5), (-5, 0)], "Spine1_0_fin", "4A86AC", rim="C4E6F4", rays=7, raycol="24547C", thick=2)
    lobe(g, (6.4, 7.4, -4.6), (0.72, -0.35, -0.6), (0, 1, 0.1), 4.4, 8, "Fin_pectoral_L", "3F7CA4", "4A86AC", "C4E6F4", "24547C", r=2.4)
    lobe(g, (3.6, -3.4, -7), (0.5, -0.4, -0.77), (0, 1, 0), 3.4, 6.4, "Fin_pelvic_L", BONE, BONE, SHADE, LIGHT)
    line(g, g.pick("^Head$"), [(12.4, 7.4), (10.8, 0), (12.6, -7.6)], "183E60", w=0.8)
    mouth(g, 15.4, lambda t: -3.6 + max(0, 20 - t) * 0.5, "12304C", th=2)
    g.fill(teeth(g, 18, lambda t: -3.6 + max(0, 20 - t) * 0.5, "12304C"), col="FFFFFF")
    socket(g, 17.6, 2.2, 3.4, "24547C")
    both(g)


def robo(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    m, v = loft(g, [(-23, 1.2, 2.2, 2.4, 2.2), (-15, 0.8, 4.4, 4.6, 4.4), (-5, 0.4, 7.6, 7.6, 7.2), (6, 0, 9, 8.4, 8), (15, 0, 8.8, 7.4, 7.6), (22, -0.6, 7.2, 5, 6), (26, -1, 5, 3, 4)], "Head", "C2CCDC", p=3.4)
    J = [8, 1, -6, -12, -18]
    cut(g, m, J)
    bands(g, m, v, ["5A6078", "8A94AC", "C2CCDC", "DCE4F0", "F6FAFF"], [-0.55, -0.30, 0.3, 0.7])
    sk = m & g.skin()
    # panels: dark seams at the joints with a glowing slit in the middle, rivets beside them
    for j in J:
        g.fill(sk & (np.abs(y - j) < 1.0) & (v > -0.8), col="343A54")
        g.fill(sk & (np.abs(y - j - 0.5) < 0.6) & (v > -0.32) & (v < 0.62), col="42F0FF", mat=1, flat=True)
        g.fill(outer(g) & m & (np.abs(y - j - 2.5) < 0.6) & (np.floor(z + 60) % 4 == 0) & (np.abs(v) < 0.7), col="6C7690")
    g.fill(sk & (np.abs(v + 0.3) < 0.09), col="343A54")
    g.fill(outer(g) & m & (np.abs(z - 4.4) < 0.5) & (y < 7) & (y > -14), col="96A2BC")
    # dark visor over the top of the head
    vis = sk & g.pick("^Head$") & (v > 0.42) & (y > 11.4) & (y < 19.4)
    g.fill(vis, col="262C44")
    g.fill(vis & (np.abs(y - 13.4) < 0.6), col="42F0FF", mat=1, flat=True)
    g.fill(sk & g.pick("^Head$") & (v > 0.5) & (np.abs(y - 10.4) < 1), col="FF6A3C")
    # fins are steel blades with a hot edge
    kw = dict(thick=3, round_=False)
    for q in (1,):
        upfin(g, 0, 7, [(6, 0), (3, 7), (-2, 13), (-6, 13), (-4, 6), (-5, 0)], "Spine1_1_blade", "8A94AC", rim="343A54", **kw)
        upfin(g, -20, 1.4, [(3, 1.4), (-3, 8), (-9, 15), (-13, 15), (-8.6, 6), (-6.6, 0), (-9, -6), (-12, -9.4), (-7, -9), (-1, -4), (3, -1.4)], "Spine1_4_blade", "8A94AC", rim="343A54", **kw)
    bl = g.pick("_blade")
    g.fill(bl & (z > 16.4), col="FF6A3C")
    g.fill(bl & (y < -20) & (z > 12.4), col="FF6A3C")
    g.fill(bl & (z < -4.4), col="FF6A3C")
    g.fill(bl & (np.floor(z + 60) % 4 == 0) & (z < 16) & (ax < 1), col="6C7690")
    fin(g, (8, 5.5, -4.4), (0.9, 0, -0.42), Y, [(-2, 4), (4, 2.4), (13, -4.6), (13, -8.4), (6, -6.6), (-2, -4)], "Fin_pectoral_L", "8A94AC", rim="343A54", **kw)
    g.fill(g.pick("^Fin_pec") & (ax > 16), col="FF6A3C")
    # jets on both sides
    g.tube([(10.4, -1, 0), (10.4, -9, 0)], [2.9, 2.6], "Spine1_1_jet", "DCE4F0")
    jt = g.pick("_jet")
    g.fill(jt & (np.abs(y + 1) < 1.2), col="FF6A3C")
    g.fill(jt & (np.abs(y + 8.6) < 1.2), col="343A54")
    g.tube([(10.4, 1, 0), (10.4, 3.4, 0)], [2.4, 0.7], "Spine1_1_jet", "343A54")
    g.tube([(10.4, -11, 0), (10.4, -16.4, 0)], [2.2, 0.6], "Spine1_1_jetfire", "42F0FF", over=False, mat=1, flat=True)
    # steel jaw
    zf = lambda t: -2.8 + max(0, 21 - t) * 0.35  # noqa: E731
    mouth(g, 13.4, zf, "262C44", th=3)
    g.fill(teeth(g, 14.4, zf, "262C44"), col="FFFFFF")
    g.fill(teeth(g, 14.4, lambda t: zf(t) - 2, "262C44", off=1), col="FFFFFF")
    g.ball((8.6, 12.4, -3.4), (1.4, 1.7, 1.7), "Head_bolt", "FFC83C")
    g.tube([(0, 9, 7), (0, 7, 12.4)], 0.8, "Head_mast", "343A54")
    g.ball((0, 6.8, 13.4), 1.5, "Head_beacon", "FF6A3C")
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(y - 23.4) < 0.9) & (np.abs(z - 1) < 0.6), col="343A54")
    socket(g, 17.4, 2.2, 3.6, "262C44")
    both(g)


def frost_dragon(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    c = lambda t: float(np.interp(t, [-30, -24, -16, -8, 0], [13, 6.4, 1.4, -0.6, 0]))  # noqa: E731
    m, v = snake(g, [(-27, 1.2, 1.4, 1.4), (-20, 2.6, 2.8, 2.8), (-10, 5.6, 5.4, 5.6), (0, 7.8, 7, 7.4), (8, 7.4, 7, 7)], c, "Head", "82D6FF", p=2.2)
    J = [5, 0, -5, -10, -15, -20]
    cut(g, m, J)
    hd = g.ball((0, 13.4, 5), (9.8, 9.4, 9), "Head", "82D6FF")
    hd |= g.ball((0, 21, 1.8), (7.2, 7.4, 5.4), "Head", "82D6FF")
    bands(g, m, v, ["FFFFFF", "D4F0FF", "84D2FF", "549CF0", "5070DC"], [-0.62, -0.32, 0.3, 0.72], 0.08, 1.0)
    bands(g, hd, (z - 4) / 9, ["FFFFFF", "DCF4FF", "9ADEFF", "6CB8FA", "5480E8"], [-0.5, -0.24, 0.28, 0.74], 0.06, 1.0)
    # belly plates
    g.fill(m & (v < -0.32) & (np.floor(y + 60) % 3 == 0), col="A8D4F0")
    # ice horns, brows, a ruff of crystals behind the cheeks
    crystal(g, (5, 9.4, 12), (0.36, -0.5, 0.82), 15, 2.7, "Horn_ice", ICE, tip=0.7)
    crystal(g, (7.4, 7.4, 9), (0.72, -0.62, 0.42), 9.4, 2.1, "Horn_ice", ICE2, tip=0.6)
    # spikes down the back
    for yy, L in [(3, 6), (-3.6, 6), (-9.4, 5), (-14.6, 4)]:
        crystal(g, (0, yy, c(yy) + float(np.interp(yy, [-20, -10, 2], [2, 4.6, 6]))), (0, -0.4, 0.9), L, L * 0.30, "Spine_tmp", ICE2, tip=0.7, over=False)
    cut(g, g.pick("_tmp$"), J, tail="_ice")
    # wings: dark bones, pale skin
    o, U, V = (5.6, 0, 4.4), (0.66, -0.12, 0.75), (0.0, -1, 0.1)
    P = [(0, -2), (8, -3.4), (16, -3.6), (24, -1), (20.4, 4), (21, 9.6), (14.6, 9.6), (13, 15), (8, 11.6), (4, 14), (2.0, 8), (0, 4)]
    fin(g, o, U, V, P, "Fin_wing_L", "D4F2FF", thick=2, round_=False)
    U_ = np.array(U) / np.linalg.norm(U)
    n = np.cross(U_, V); n = n / np.linalg.norm(n); V_ = np.cross(n, U_)
    O = np.array(o)
    q = np.stack([x, y, z], -1) - O
    aa, bb = q @ U_, q @ V_
    w = g.pick("_wing")
    root = np.array((0, 0))
    for e in [(24, -1), (21, 9.6), (13, 15), (4, 14)]:
        L = np.hypot(*e)
        t = np.clip((aa * e[0] + bb * e[1]) / L ** 2, 0, 1)
        d = np.hypot(aa - t * e[0], bb - t * e[1])
        g.fill(w & (d < 0.9), col="4A64D8")
    g.tube([O, O + U_ * 16 + V_ * -3.4, O + U_ * 24 + V_ * -1], [1.9, 1.5, 0.9], "Fin_wing_L", "4A64D8")
    crystal(g, O + U_ * 16 - V_ * 3.4, U_ * 0.5 - V_ * 0.9, 5, 1.4, "Fin_wing_L", ICE)
    # snowflake at the tip of the tail
    C = np.array((0, -27.4, 14.6))
    rr = np.hypot(y - C[1], z - C[2])
    ang = np.arctan2(z - C[2], y - C[1])
    d = np.minimum.reduce([np.abs((y - C[1]) * math.sin(t) - (z - C[2]) * math.cos(t)) for t in (math.pi / 6, math.pi / 2, 5 * math.pi / 6)])
    k = np.abs((ang / (math.pi / 3) + 0.5) % 1 - 0.5) * math.pi / 3
    k2 = np.abs(((ang - math.pi / 6) / (math.pi / 3) + 0.5) % 1 - 0.5) * math.pi / 3
    fl = (rr < 8) & ((d < 0.85) | ((np.abs(rr * np.cos(k2) + rr * np.sin(k2) * 0.9 - 6.4) < 0.75) & (k2 < 0.42)) | (rr < 2.6)) & (ax < 1.6)
    g.fill(fl, "Spine1_5_flake", "FFFFFF")
    g.fill(fl & (rr < 4), col="A4E4FF")
    g.fill(fl & (rr < 1.8), col="38D8FF", mat=1, flat=True)
    # little paws with claws
    for yy, s_ in ((3.4, 1), (-7, -1)):
        nme = "Spine1_0_paw" if yy > 0 else "Spine1_2_paw"
        g.tube([(5, yy, -4 + c(yy)), (7.4, yy + 1.4, -8.4 + c(yy))], [2.6, 2.2], nme, "6CB8FA")
        for t in (-1.2, 0.8, 2.6):
            g.tube([(7.6, yy + 1.6 + t * 0.4, -9), (8 + abs(t) * 0.2, yy + 3.4 + t * 0.2, -9.8 + 0 * t)], [1.0, 0.6], nme, "FFFFFF")
    # snout: nostrils, fangs, a smile, blush
    zf = lambda t: -0.4 + max(0, 21.6 - t) * 0.36  # noqa: E731
    mouth(g, 12.6, zf, "2C3C98")
    f = teeth(g, 17, lambda t: zf(t) - 1, "FFFFFF")
    g.fill(outer(g) & g.pick("^Head$") & (np.abs(z - zf(18) + 1.4) < 1.1) & (np.abs(y - 18.4) < 0.7), col="FFFFFF")
    g.ball((3.0, 26.6, 4.4), (1.6, 1.4, 1.3), "Head_nose", "6CB8FA")
    g.fill(g.pick("^Head_nose") & (y > 27.2), col="2C3C98")
    dots(g, g.pick("^Head$"), [(9.4, 1.8, 1.7)], "FFB0DC")
    socket(g, 13.6, 7.0, 4.4, "4A64D8")
    both(g)


def frost_brow(g):
    brow(g, 13.6, 7.0, 4.7, "3C54C8", tilt=0.18, long=4.6, out=2)


def poseidon(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    m, v = loft(g, [(-19, 0.4, 2, 3.6, 3.6), (-12, 0.2, 4.8, 6, 6), (-3, 0, 7.8, 8.6, 8.4), (6, 0, 9.2, 9, 9), (14, 0, 9, 8, 8.2), (20, -0.6, 7.2, 5.8, 6.2), (24, -1, 4.8, 3.6, 4)], "Head", "FAFAF4", p=2.3)
    J = [8, 1.5, -4, -10, -15]
    cut(g, m, J)
    TEAL, DTEAL, GOLD, LIGHT, DGOLD = "2AA4B4", "14788C", "FFC83C", "FFF0A8", "D8941E"
    bands(g, m, v, ["DDE6EA", "F4F6F4", "FFFFFF"], [-0.6, -0.2])
    # koi patches in sea green with golden edges
    f = np.maximum.reduce([1 - np.hypot((y - a) / ry, (np.arctan2(ax, z) * 8 - t) / rt) for a, t, ry, rt in [(3, 2, 4.6, 7.4), (-7.4, 5, 4.4, 5.4), (-1.6, 14.4, 3.4, 4), (-14, 1, 3, 6), (5, 17.4, 2.4, 3.2)]]) + 0.10 * np.sin(y * 1.3 + z)
    g.fill(m & (y < 7.4) & (f > -0.12), col=GOLD)
    g.fill(m & (y < 7.4) & (f > 0.08), col=TEAL)
    g.fill(m & (y < 7.4) & (f > 0.45), col=DTEAL)
    b_ = m & (y < 7)
    s = b_ & g.skin()
    row = np.floor(z / 3 + 100).astype(int)
    g.col[s & (np.floor(y + (row % 2) * 2 + 400) % 4 == 0)] *= 0.90
    # flowing fins
    kw = dict(thick=2, rim=GOLD, rays=8, raycol=DTEAL)
    upfin(g, 0, 7, [(7, 0), (6, 6), (1, 12), (-7, 13), (-14, 9.4), (-11, 5), (-10, 0)], "Spine1_1_fin", TEAL, **kw)
    upfin(g, -9, -5, [(4, 0), (1, -5), (-5, -8.4), (-9, -6), (-5, 0)], "Spine1_2_fin", TEAL, **kw)
    fin(g, (8, 5, -4.4), (0.82, -0.34, -0.46), (0.1, 1, 0), [(-1, 3), (5, 4.6), (11.4, 2), (14.4, -3.4), (10, -5), (5, -4.4), (-1, -3)], "Fin_pectoral_L", TEAL, **kw)
    fin(g, (4, -4, -7), (0.44, -0.5, -0.74), (0, 1, -0.3), [(-1, 2), (4, 3), (8, -0.6), (5, -3), (-1, -2)], "Fin_pelvic_L", TEAL, **kw)
    # the tail is a golden trident on a teal veil
    upfin(g, -16.4, 0.4, [(2, 3), (-4, 8.4), (-11, 10.4), (-9.4, 4), (-8.6, 0), (-9.4, -4), (-11, -10.4), (-4, -8.4), (2, -3)], "Spine1_4", TEAL, thick=2, rays=9, raycol=DTEAL)
    T = "Spine1_4_trident"
    g.tube([(0, -15, 0.4), (0, -36, 0.4)], [1.5, 1.2], T, GOLD)
    for sg in (1, -1):
        g.tube(smooth([(0, -22, 0.4), (0, -23, 0.4 + sg * 6.4), (0, -27, 0.4 + sg * 9.6), (0, -34, 0.4 + sg * 9.6)], 5), 1.25, T, GOLD)
        g.sheet([(-32, 0.4 + sg * 9.6 + 2.6), (-39, 0.4 + sg * 9.6), (-32, 0.4 + sg * 9.6 - 2.6), (-33.4, 0.4 + sg * 9.6)], 0, T, LIGHT, thick=3, over=True)
    g.sheet([(-35, 3.6), (-43.4, 0.4), (-35, -2.8), (-36.6, 0.4)], 0, T, LIGHT, thick=3, over=True)
    g.fill(g.pick("_trident") & (ax < 0.6), col=LIGHT)
    g.ball((0, -22, 0.4), 2.3, T, "38E8FF")
    # golden helmet-crown and collar
    w = np.interp(y, [5, 8, 14, 20], [9.5, 9.6, 9.2, 7.4])
    h = np.interp(y, [5, 8, 14, 20], [9.3, 9.2, 8.2, 6])
    rr = np.hypot(x / (w + 1.1), z / (h + 1.1))
    col_ = (np.abs(y - 8.0) < 1.7) & (rr < 1)
    g.fill(col_, "Head_collar", GOLD)
    g.fill(col_ & (np.abs(y - 8.0) < 0.6), col=DTEAL)
    g.fill(col_ & (np.abs(y - 8.0) < 0.6) & (np.floor(np.arctan2(ax, z) * 5) % 2 == 0), col="7CF4FF")
    cap = (y > 9) & (y < 17.4 - ax * 0.35) & (z > 3.8 + ax * 0.30) & (rr < 1)
    g.fill(cap, "Crown_cap", GOLD)
    g.fill(cap & ((y > 16.2 - ax * 0.35) | (z < 4.9 + ax * 0.30)), col=LIGHT)
    g.fill(cap & (np.floor(ax + 0.5) % 4 == 2), col=DGOLD)
    for a, L in ((0, 8.4), (3.4, 6.4), (6.4, 4.4)):
        g.tube([(a, 11, 7.8 - a * 0.22), (a * 1.15, 9.4, 8.4 + L - a * 0.2)], [1.9, 0.6], "Crown", GOLD)
        g.ball((a * 1.15, 9.4, 9 + L - a * 0.2), 1.05, "Crown_jewel", "38E8FF" if a == 0 else LIGHT)
    g.ball((0, 16, 7.6), 1.9, "Jewel", "38E8FF")
    # beard of sea foam in three locks, moustache curls
    for a, L in ((0, 13), (3.0, 11), (5.6, 8.4)):
        P = smooth([(a, 20.4 - a * 0.5, -6.4), (a * 1.1, 22 - a * 0.6, -6.4 - L * 0.5), (a * 0.9, 19.6 - a * 0.5, -6.4 - L)], 5)
        g.tube(P, np.linspace(2.5, 0.8, len(P)), "Mouth_beard", "7CD4D8", over=False)
    bd = g.pick("_beard")
    g.fill(bd & (np.floor(ax * 1.0 + 0.4 * np.sin(z * 0.9) + 60) % 3 == 0), col="C4F4F2")
    g.fill(bd & (z < -13), col="FFFFFF")
    g.tube(smooth([(1.6, 25.0, -1.6), (4.8, 24.4, -2.6), (8.0, 22, -2.2), (9.4, 20.6, -0.6)], 5), np.linspace(1.5, 0.7, 16), "Whisker_foam", "7CD4D8")
    mouth(g, 19.4, lambda t: -3.9, "C0485C")
    g.fill(g.pick("^Head$") & g.skin() & (y > 21) & (np.abs(z) < 1.4) & (np.abs(ax - 2) < 0.6), col="14788C")
    dots(g, g.pick("^Head$"), [(12.4, -3.4, 1.5)], "FFB4A8")
    socket(g, 15.8, 0.4, 3.7, DTEAL)
    both(g)


def whalebody(g, J):
    m, v = loft(g, [(-24, 1.6, 1.8, 1.6, 1.6), (-17, 0.6, 4.6, 4, 4), (-8, 0, 8.8, 7.6, 7.6), (4, 0, 11.4, 9.4, 9.4), (14, 0, 11.4, 9.2, 9.4), (21, -0.4, 9.4, 7.4, 7.8), (25.4, -1, 6.4, 4.6, 5.4), (27, -1.4, 4, 2.4, 3.2)], "Head", "46827A", p=2.5)
    cut(g, m, J, "SpineV1")
    return m, v


def galleon(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    m, v = whalebody(g, [3, -5, -13, -19])
    GLOW = "5CFFB0"
    bands(g, m, v, ["CDF4DC", "8CCAB4", "4E9486", "3A7870", "285C5A"], [-0.6, -0.34, 0.3, 0.72], 0.05, 0.9)
    s = outer(g) & m
    # throat grooves, barnacles, old scars
    g.fill(m & g.skin() & (v < -0.42) & (y > -4) & (np.floor(ax + 0.5) % 3 == 0), col="6CAE9C")
    for a, c, r in [(9.4, 5, 1.2), (6.4, 6.8, 0.9), (23, 3.4, 1.0), (-9, 4.4, 1.0), (21, 5, 0.8)]:
        dots(g, m, [(a, c, r + 0.6)], "CDE8D0")
        dots(g, m, [(a, c, r - 0.5)], "4A6A60")
    # ghostly ribs shine through the side
    for a in (-2.4, -5.8, -9.2):
        q = line(g, g.pick("^(Head|Spine)"), [(a + 1.0, 3.4), (a - 0.6, 0), (a + 0.4, -4)], GLOW, w=0.62)
        g.fill(q, mat=1, flat=True)
    fin(g, (10, 6, -5), (0.86, -0.1, -0.5), Y, [(-2, 4), (5, 4), (11.4, -0.4), (13.4, -6), (8, -7), (3, -5.4), (-2, -4)], "Fin_pectoral_L", "3A7870", thick=2, rim=GLOW)
    flukes(g, -22, 1.6, 14.4, 10, "SpineV1_3", "3A7870", rim=GLOW, thick=2)
    # the wreck on the back: the hull follows the body
    WOOD, DARK, OLD = "7A5C42", "4E3828", "A08060"
    t = np.clip((y + 9.4) / 25, 0, 1)
    bw = np.where(y > 9, 7.4 * np.sqrt(np.clip(1 - ((y - 9) / 9.4) ** 2, 0, 1)), 7.4 - np.clip(-y - 5, 0, 9) * 0.25)
    top = 14.4 + np.where(y < -4, 4.6, 0) + np.where(y > 11, 1.6 + (y - 11) * 0.35, 0)
    hull = (y > -10.4) & (y < 18) & (z > 6) & (z < top) & (ax <= bw * np.interp(z, [6, 11, 15], [0.80, 1, 1.06])) & (g.id == 0)
    g.fill(hull, "Head_hull", WOOD)
    hull &= g.pick("_hull$")
    deck = hull & (ax < bw * 1.0 - 1.4) & (z > np.where(y < -4, 16.4, 12.0)) & (y < 15) & (y > -9)
    g.clear(deck)
    hs = hull & (g.id > 0)
    g.fill(hs & (np.floor(z + 60) % 3 == 0), col=DARK)
    g.fill(hs & (np.floor(y * 1.0 + np.floor(z / 3) * 3 + 60) % 9 == 0), col=DARK)
    g.fill(hs & (z > top - 1.3), col=OLD)
    g.fill(hs & (np.abs(z - 10.5) < 0.6), col="3E8A6C")
    for a in (8, 3.6, -0.8):
        g.fill(outer(g) & hs & (np.abs(y - a) < 1.1) & (np.abs(z - 9.4) < 1.1), col="1E1614")
    # holes with the ghost light in them, stern windows
    g.fill(hs & (np.abs(y + 7.4) < 1.2) & (np.abs(z - 14.6) < 1.1) & (ax > bw * 0.7), col=GLOW, mat=1, flat=True)
    g.fill(hs & (y < -9.4) & (np.abs(z - 14.6) < 1.1) & (np.abs(ax - 2.6) < 1.1), col=GLOW, mat=1, flat=True)
    # masts, yards, torn sails that you can see through
    g.tube([(0, 17, 14.6), (0, 27, 19.4)], [1.2, 0.7], "Head_mast", DARK)
    for yy, H, W in ((8.4, 33, 8.4), (-2, 38, 9.4)):
        g.tube([(0, yy, 11), (0, yy, H)], [1.2, 0.8], "Head_mast", DARK)
        for zz, ww in ((H - 4, W * 0.72), (H - 12.4, W)):
            g.tube([(-ww, yy + 0.8, zz), (ww, yy + 0.8, zz)], 0.75, "Head_mast", DARK)
            dn = 6.6
            belly = yy + 1.4 + 2.4 * np.sin(np.clip((zz - z) / dn, 0, 1) * math.pi) * (1 - (ax / (ww + 1)) ** 2)
            torn = zz - dn + 1.6 * np.sin(ax * 1.9 + yy) + (ax > ww - 2) * 1.6
            sail = (np.abs(y - belly) < 0.62) & (ax < ww - 0.4) & (z < zz - 0.4) & (z > torn) & (g.id == 0)
            sail &= ~(np.hypot(ax - ww * 0.45, (z - zz + 3.6)) < 1.25)
            g.fill(sail, "Head_sail", "BFEEDC")
            g.fill(sail & (np.floor(ax + 60) % 4 == 0), col="8CCAB4")
            g.fill(sail & (z > zz - 1.6), col="E4FFF4")
    # the ghost flag and a lantern at the back
    fg = (ax < 0.6) & (y < -2.6) & (y > -10) & (np.abs(z - 36.6 - 0.8 * np.sin(y * 0.9)) < 1.7 - (y < -8.6) * 0.8)
    g.fill(fg, "Head_flag", GLOW, mat=1, flat=True)
    g.tube([(0, -9.4, 18), (0, -11.4, 21.4)], 0.8, "Head_mast", DARK)
    g.ball((0, -11.6, 22.8), 1.7, "Head_lamp", GLOW, mat=1, flat=True)
    # anchor chain round the body
    ch = outer(g) & g.pick("^(Head|SpineV1_0)$") & (np.abs(y - 6.4) < 1.0) & (z < 7) & (z > -8)
    st = np.roll(ch, 1, 0) & (g.id == 0)
    g.fill(st, "Head_chain", "8E9AA4")
    g.fill(st & (np.floor(z + 60) % 3 == 0), col="5A6670")
    # face
    mouth(g, 14, lambda t_: -3.6 + max(0, 21 - t_) * 0.35, "143634", th=2)
    line(g, g.pick("^Head$"), [(21.4, 6), (19.6, 5.4), (18, 6.4)], "CDF4DC")
    socket(g, 16.4, 1.6, 3.8, "1E4C4A")
    both(g)


def starship(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    J = [3, -5, -12, -18]
    m, v = whalebody(g, J)
    ORANGE, CYAN, NAVY = "FF9632", "4CF4FF", "3C508C"
    bands(g, m, v, ["F4F6FC", "CDD6E6", "4C74C8", "3C5CA8", "2C4488"], [-0.62, -0.30, 0.25, 0.7], 0.0)
    g.fill(m & g.skin() & (v < -0.42) & (y > 6) & (np.floor(ax + 0.5) % 3 == 0), col="A8B4CC")
    # white armour from the neck back: plates with seams, orange trim, lit windows
    sk = m & g.skin()
    ar = m & (y < 8.4)
    g.fill(ar, col="E6EAF4")
    g.fill(ar & (v > 0.66), col="FFFFFF")
    g.fill(ar & (v < -0.4), col="B4BED2")
    for j in [8.4, *J]:
        g.fill(sk & (np.abs(y - j) < 0.62), col="8A96B0")
    g.fill(sk & (y > 6.6) & (y < 8.8), col=ORANGE)
    g.fill(sk & (y > 5.8) & (y < 6.6), col="C8641C")
    g.fill(ar & sk & (np.abs(v + 0.34) < 0.09), col=ORANGE)
    w = outer(g) & ar & (np.abs(z - 2.6 - np.interp(y, [-20, -8], [0.6, 0])) < 1.05) & (y < 4.8) & (y > -18)
    g.fill(w, col=NAVY)
    g.fill(w & (np.floor(y + 60) % 3 != 0), col="FFE45A")
    g.fill(outer(g) & ar & (np.abs(z - 5.6) < 0.6) & (np.floor(y + 60) % 4 == 0) & (y > -12), col="8A96B0")
    # bridge on the back with a glass band and a dish
    for lo, hi, a, bb, c in [(7, 10.6, 6.4, 9.4, "E6EAF4"), (10.6, 13.4, 5.2, 7.6, CYAN), (13.4, 15, 5.8, 8.4, ORANGE), (15, 17.4, 4.2, 6.4, "FFFFFF")]:
        q = (z > lo) & (z <= hi) & ((ax / a) ** 3 + (np.abs(y + 0.4) / bb) ** 3 < 1) & (g.id == 0)
        g.fill(q, "Head_bridge", c)
        if c == CYAN:
            g.fill(q & (np.floor(np.arctan2(ax, y + 0.4) * 5) % 3 == 0), col=NAVY)
            g.fill(q & (np.floor(np.arctan2(ax, y + 0.4) * 5) % 3 != 0), mat=1, flat=True)
    g.tube([(0, -3.4, 17), (0, -3.4, 23)], 0.9, "Head_mast", NAVY)
    g.ball((0, -3.4, 24), 1.4, "Head_navlight", "FF4A5C")
    di = (np.hypot(x, (z - 20.4)) < 4.4) & (np.abs(y - 3.0 - (x ** 2 + (z - 20.4) ** 2) * 0.09) < 0.8)
    g.fill(di, "Head_dish", "DCE2F0")
    g.fill(di & (np.hypot(x, (z - 20.4)) > 3.4), col=ORANGE)
    g.tube([(0, 3, 17), (0, 2.6, 20)], 1.0, "Head_dish", NAVY)
    g.tube([(0, 3.4, 20.4), (0, 6.6, 20.4)], 0.7, "Head_dish", ORANGE)
    # engines on both sides
    g.tube([(13.4, 2.4, -1.4), (13.4, -9.4, -1.4)], [3.6, 3.2], "Head_pod", "FFFFFF")
    pod = g.pick("_pod$")
    g.fill(pod & (z < -3), col="B4BED2")
    g.fill(pod & (np.abs(y + 0.4) < 1.2) | pod & (np.abs(y + 8.8) < 1.2), col=ORANGE)
    g.tube([(13.4, 4, -1.4), (13.4, 6.6, -1.4)], [3.0, 0.8], "Head_pod", ORANGE)
    g.tube([(13.4, -12, -1.4), (13.4, -14, -1.4)], [2.9, 3.3], "Head_pod", NAVY)
    g.tube([(13.4, -15.6, -1.4), (13.4, -23, -1.4)], [2.4, 0.6], "Head_thrust", CYAN, over=False, mat=1, flat=True)
    # flippers and flukes like wings
    fin(g, (10, 9, -6), (0.86, -0.1, -0.5), Y, [(-2, 4), (5, 3.4), (12, -2), (13.4, -7), (8, -7), (3, -5), (-2, -4)], "Fin_pectoral_L", "4C74C8", thick=2, rim=ORANGE)
    flukes(g, -22, 1.6, 14, 10, "SpineV1_3", "4C74C8", rim=ORANGE, thick=3)
    g.tube([(0, -22, 1.6), (0, -28, 1.6)], [2.7, 2.9], "SpineV1_3_engine", NAVY)
    g.tube([(0, -29.6, 1.6), (0, -36, 1.6)], [2.2, 0.6], "SpineV1_3_thrust", CYAN, over=False, mat=1, flat=True)
    # nose lamps and smile
    mouth(g, 14, lambda t_: -3.4 + max(0, 21 - t_) * 0.35, "1C2C60", th=2)
    dots(g, g.pick("^Head$"), [(11.4, -2.4, 1.6)], "FF9CB8")
    g.fill(upper(g) & g.pick("^Head$") & (ax < 1.1) & (np.abs(y - 13) < 1.1), col="1C2C60")
    socket(g, 16.4, 1.8, 3.8, "2C4488")
    both(g)


TWEAKS = {
    "Orca": hand("side", (-16, -33, -14), (16, 30, 26), orca, eye(20.4, 0.4, 3.5, iris="3FA8F0", white="FFFFFF"), res=60, tones=CALM),
    "Beluga": hand("side", (-14, -31, -12), (14, 32, 13), beluga, eye(18.4, 1.6, 3.5, iris="3F7FE0", white="FFFFFF"), res=60, tones=CALM),
    "Narwhal": hand("side", (-14, -32, -12), (14, 45, 11), narwhal, eye(12.2, 0.8, 3.5, iris="3F7FE0", white="FFFFFF"), res=72, tones=CALM),
    "Hammerhead": hand("side", (-18, -33, -11), (18, 27, 21), hammerhead, eye(20.4, 0.2, 3.4, x=17, iris="F0C040", white="FFFFFF"), res=60, tones=CALM),
    "Tiger Shark": hand("side", (-17, -34, -13), (17, 28, 21), tiger, eye(18.6, 1.8, 3.5, iris="F0C83A", white="FFFFFF", lid=0.3), res=60, tones=CALM),
    "Whale Shark": hand("side", (-22, -37, -12), (22, 30, 19), whale_shark, eye(20.6, 0.8, 3.5, x=11, iris="F0A04A", white="FFFFFF"), res=66, tones=CALM),
    "Sawfish": hand("side", (-18, -34, -10), (18, 39, 15), sawfish, eye(11.2, 2.2, 3, iris="F0A830", white="FFFFFF"), res=70, tones=CALM),
    "Frilled Shark": hand("side", (-13, -41, -10), (13, 31, 13), frilled, eye(21.4, 4.6, 3, x=6, iris="6FE08A", white="FFFFFF"), res=70, tones=CALM),
    "Ghost Shark": hand("side", (-22, -38, -11), (22, 28, 22), ghost_shark, eye(17, 1.4, 4.6, iris="1FB8E8", white="FFFFFF"), res=66, tones=CALM),
    "Electric Eel": hand("side", (-10, -45, -14), (10, 32, 16), electric_eel, eye(20.4, 2, 3.4, iris="35D8F0", white="FFFFFF"), res=70, tones=CALM),
    "Wolf Eel": hand("side", (-16, -37, -14), (16, 27, 14), wolf_eel, eye(16.6, 4, 3.5, iris="4FA8E8", white="FFFFFF", lid=0.35), last=wolf_brow, res=64, tones=CALM),
    "Lava Eel": hand("side", (-10, -49, -14), (10, 30, 20), lava_eel, eye(19.4, 5, 3.4, iris="FFD21E", white="FFF6DC", lid=0.45), last=lava_brow, res=72, tones=CALM),
    "Black Hole Eel": hand("side", (-16, -38, -17), (16, 24, 17), hole_eel, eye(13, 4.6, 3.4, iris="FF5AD0", white="FFFFFF"), res=62, tones=CALM),
    "Oarfish": hand("side", (-13, -46, -18), (13, 31, 32), oarfish, eye(20, 1.6, 3.5, iris="3F9BE8", white="FFFFFF"), res=76, tones=CALM),
    "Golden Arowana": hand("side", (-14, -38, -15), (14, 36, 14), arowana, eye(19.6, 2.4, 3.4, iris="E8383E", white="FFFFFF"), res=74, tones=CALM),
    "Coelacanth": hand("side", (-19, -40, -17), (19, 28, 19), coelacanth, eye(17.6, 2.2, 3.5, iris="5CE8B0", white="FFFFFF"), res=66, tones=CALM),
    "Giant Grouper": hand("side", (-20, -32, -19), (20, 28, 19), grouper, eye(16.6, 2.6, 3.5, x=10, iris="FFB52E", white="FFFFFF", bulge=8), last=grouper_brow, res=58, tones=CALM),
    "Barreleye": hand("side", (-19, -32, -16), (19, 27, 17), barreleye, False, res=58, tones=CALM),
    "Anglerfish": hand("side", (-20, -30, -15), (20, 31, 22), angler, eye(11, 6, 3.5, x=10, iris="22E0BC", white="FFFFFF", lid=0.35), last=angler_brow, res=60, tones=CALM),
    "Ocean Sunfish": hand("side", (-13, -21, -32), (13, 25, 32), sunfish, eye(13.6, 2.8, 3.5, iris="F2B632", white="FFFFFF"), res=60, tones=CALM),
    "Manta Ray": hand("top", (-31, -32, -6), (31, 23, 13), manta, False, res=62, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Constellation Manta": hand("top", (-31, -34, -6), (31, 23, 14), constellation, False, res=62, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Moon Ray": hand("top", (-29, -33, -6), (29, 17, 15), moon_ray, False, res=58, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Electric Ray": hand("top", (-22, -36, -6), (22, 17, 10), electric_ray, False, res=54, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Mirror Manta": hand("top", (-31, -38, -6), (31, 23, 14), mirror_manta, False, res=62, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Stormwing Ray": hand("top", (-31, -36, -6), (31, 23, 21), stormwing, False, res=62, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Dumbo Octopus": hand("front", (-24, -24, -13), (24, 23, 23), dumbo, False, res=48, tones={**CALM, "grain": 0.0, "dither": 0.0, "light": 0.5, "rays": 0.5, "calm": 1.0}),
    "Inkblot Octopus": hand("front", (-24, -24, -21), (24, 24, 24), inkblot, False, res=48, tones={**CALM, "grain": 0.3, "dither": 0.3}),
    "Giant Squid": hand("side", (-20, -33, -16), (20, 30, 29), squid, eye(8.8, 0.8, 4.5, iris="FFC22E", white="FFFFFF"), last=squid_brow, res=63, tones=CALM),
    "Crystal Crab": hand("front", (-26, -20, -14), (26, 21, 27), crystal_crab, False, res=52, tones={**CALM, "scales": 0.0, "rays": 0.0, "grain": 0.35}),
    "Spider Crab King": hand("front", (-30, -18, -15), (30, 34, 21), crab_king, False, last=crab_brow, res=60, tones=CALM),
    "Alien Queen Jelly": hand("front", (-18, -16, -21), (18, 17, 34), alien_queen, False, last=queen_lashes, res=55, tones=CALM),
    "Saturn Turtle": hand("side", (-32, -28, -6), (32, 29, 20), saturn_turtle, eye(20.4, 4.6, 4.6, iris="FFC22E", white="FFFFFF"), res=64, tones={**CALM, "grain": 0.3}),
    "Treasure Chest Turtle": hand("side", (-32, -23, -6), (32, 29, 31), treasure_turtle, eye(20.4, 4.6, 4.1, iris="F0A028", white="FFFFFF"), res=62, tones={**CALM, "grain": 0.3}),
    "Axolotl Royale": hand("side", (-24, -38, -12), (24, 28, 22), axolotl_royale, eye(17, 3.0, 4.6, x=11, iris="E8409C", white="FFFFFF"), res=66, tones=CALM),
    "Glacier Axolotl": hand("side", (-24, -38, -12), (24, 28, 20), glacier_axolotl, eye(17, 3.0, 4.6, x=11, iris="3F9BFF", white="FFFFFF"), res=66, tones=CALM),
    "Tiny Planet Puffer": hand("side", (-23, -25, -17), (23, 18, 23), tiny_planet, eye(8.2, 2.8, 5.2, x=12, bulge=8, iris="2FC46A", white="FFFFFF"), res=48, tones={**CALM, "grain": 0.25, "dither": 0.4}),
    "Ringed Planet Puffer": hand("side", (-26, -25, -15), (26, 27, 22), ringed_planet, eye(8.2, 3.6, 5.2, x=12, bulge=8, iris="A04CF0", white="FFFFFF"), res=52, tones={**CALM, "grain": 0.25, "dither": 0.4}),
    "Prism Puffer": hand("side", (-22, -25, -20), (22, 18, 26), prism_puffer, eye(5.8, 2.8, 5.1, x=12, bulge=8, iris="F04CC8", white="FFFFFF"), res=50, tones={**CALM, "grain": 0.2, "dither": 0.4}),
    "Fossil Coelacanth": hand("side", (-19, -38, -18), (19, 28, 19), fossil, eye(17.4, 2.6, 4.6, iris="34D88C", white="FFFFFF"), res=64, tones=CALM),
    "Robo Shark": hand("side", (-22, -35, -12), (22, 28, 21), robo, eye(17.4, 2.2, 3.5, iris="30D8FF", white="FFFFFF", lid=0.25), res=62, tones={**CALM, "grain": 0.2, "dither": 0.3}),
    "Frost Dragonet": hand("side", (-26, -37, -12), (26, 30, 28), frost_dragon, eye(13.6, 7.0, 4.6, x=9, iris="7A4CF0", white="FFFFFF"), last=frost_brow, res=66, tones=CALM),
    "Poseidon's Koi": hand("side", (-21, -45, -20), (21, 27, 20), poseidon, eye(15.8, 0.6, 4.4, x=9, iris="22B4C8", white="FFFFFF"), res=70, tones=CALM),
    "Ghost Galleon Whale": hand("side", (-23, -34, -13), (23, 30, 40), galleon, eye(16.4, 1.6, 3.8, x=11, iris="3CF09A", white="FFFFFF"), res=64, tones={**CALM, "grain": 0.35}),
    "Starship Whale": hand("side", (-23, -38, -14), (23, 29, 27), starship, eye(16.4, 1.8, 3.8, x=11, iris="38D8F8", white="FFFFFF"), res=66, tones={**CALM, "grain": 0.2, "dither": 0.4}),
}
