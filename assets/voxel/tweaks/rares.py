"""Rare fish, made or finished by hand (see ../GUIDE.md). Small sculpting helpers first, then one function per fish, TWEAKS at the end."""
import importlib.util
import math
import os

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline, PchipInterpolator


def _kit(name):
    s = importlib.util.spec_from_file_location("fish_kit" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


EY = _kit("_eyes")


# ------------------------------------------------------------------------------------------------ helpers
def rgbof(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


def cells(g):
    """cell numbers as three arrays; x counts from the middle (0 = middle)"""
    i, j, k = np.meshgrid(*[np.arange(s) for s in g.shape], indexing="ij")
    return i - int(g.at(0, 0, 0)[0]), j, k


def loft(g, keys, piece, col, pw=2.3):
    """a fish body: keys = [(y, z middle, half height up, half height down, half width), ...] from tail to nose.
    Returns the mask, and how high every cell sits in the body (-1 belly .. 1 back)"""
    k = np.array(sorted(keys), float)
    x, y, z = g.centres()
    f = [PchipInterpolator(k[:, 0], k[:, i]) for i in range(1, 5)]
    yy = np.clip(y, k[0, 0], k[-1, 0])
    mid, up, dn, wd = [np.maximum(q(yy), 1e-3) if n else q(yy) for n, q in enumerate(f)]
    dz = z - mid
    v = np.where(dz > 0, dz / np.maximum(up, 0.5 * g.h), dz / np.maximum(dn, 0.5 * g.h))
    m = (np.abs(x) / np.maximum(wd, 0.55 * g.h)) ** pw + np.abs(v) ** pw <= 1
    m &= (y >= k[0, 0]) & (y <= k[-1, 0])
    g.fill(m, piece, col)
    return m, v


def inside(a, b, outline):
    o = np.asarray(outline, float)
    m = np.zeros(a.shape, bool)
    for (a1, b1), (a2, b2) in zip(o, np.roll(o, -1, 0)):
        if b1 != b2:
            m ^= ((b1 > b) != (b2 > b)) & (a < (a2 - a1) * (b - b1) / (b2 - b1) + a1)
    return m


def plate(g, o, u, v, outline, piece, col, thick=1.0, over=False):
    """a flat fin in any direction: from o, outline = [(along u, along v), ...]. Returns mask, a, b"""
    u, v = np.asarray(u, float), np.asarray(v, float)
    u = u / np.linalg.norm(u)
    v = v - (v @ u) * u
    v = v / np.linalg.norm(v)
    n = np.cross(u, v)
    q = np.stack(g.centres(), -1) - np.asarray(o, float)
    a, b, d = q @ u, q @ v, q @ n
    m = (np.abs(d) <= thick * g.h * 0.5 * np.abs(n).sum() + 1e-9) & inside(a, b, outline)
    if not over:
        m &= g.id == 0
    g.fill(m, piece, col)
    return m, a, b


def bend(points, n=26):
    p = np.asarray(points, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t /= t[-1]
    return CubicSpline(t, p)(np.linspace(0, 1, n)) if len(p) > 2 else p


def limb(g, points, r, pieces, col, over=True, n=26, minr=0.62, squash=(1, 1, 1)):
    """a smooth tapered tube. r: radii along it. pieces: names from the root to the tip (equal lengths) or [(until, name)].
    Returns mask, t (0 root .. 1 tip), offset from the middle line / radius (…,3)"""
    p = bend(points, n)
    rr = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(r)), r)
    lo = np.maximum(g.at(*(p.min(0) - rr.max() - g.h)), 0)
    hi = np.minimum(g.at(*(p.max(0) + rr.max() + g.h)) + 1, g.shape)
    cut = tuple(slice(a, b) for a, b in zip(lo, hi))
    ax = [g.lo[k] + (np.arange(lo[k], hi[k]) + 0.5) * g.h for k in range(3)]
    q = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    w = np.asarray(squash, float)
    best = np.full(q.shape[:3], 9e9)
    t_ = np.zeros(q.shape[:3])
    off = np.zeros(q.shape)
    for i in range(len(p) - 1):
        ab = (p[i + 1] - p[i]) * w
        s = np.clip((((q - p[i]) * w) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        d = (q - p[i]) * w - s[..., None] * ab
        rad = np.maximum(rr[i] + (rr[i + 1] - rr[i]) * s, minr * g.h)
        e = np.linalg.norm(d, axis=-1) / rad
        b = e < best
        best[b], t_[b], off[b] = e[b], ((i + s) / (len(p) - 1))[b], (d / rad[..., None])[b]
    m, t, o = np.zeros(g.shape, bool), np.zeros(g.shape), np.zeros((*g.shape, 3))
    m[cut], t[cut], o[cut] = best <= 1, t_, off
    if not over:
        m &= g.id == 0
    if isinstance(pieces, str):
        pieces = [pieces]
    if isinstance(pieces[0], str):
        pieces = [((i + 1) / len(pieces), q) for i, q in enumerate(pieces)]
    a = -1
    for u, nm in pieces:
        g.fill(m & (t > a) & (t <= u + 1e-9), nm, col)
        a = u
    return m, t, o


def parts_of(g, mask, joints, suffix="", limb_="Spine1", head="Head"):
    """names by place: in front of joints[0] = head, then <limb>_0, _1 ..."""
    _, y, _ = g.centres()
    k = sum((y < j).astype(int) for j in joints)
    for s in range(len(joints) + 1):
        g.fill(mask & (k == s), (head if s == 0 else f"{limb_}_{s - 1}") + suffix)


def rim(g, mask, col, n=1, axes=(1, 2), away=None):
    """recolour the outer edge of a fin (cells of the mask with nothing next to them along these axes)"""
    s = g.id > 0
    e = np.zeros(g.shape, bool)
    for k in axes:
        for d in range(1, n + 1):
            e |= ~np.roll(s, d, k) | ~np.roll(s, -d, k)
    e &= mask
    if away is not None:
        e &= away
    g.fill(e, col=col)
    return e


def spots(g, mask, places, r, col, ring=None, axes=(1, 2), flat=False, mat=None, rin=0.5):
    """round spots at these places (two shape axes), through the whole mask: (a, b) or (a, b, size)"""
    q = g.centres()
    for p in places:
        rr = r * (p[2] if len(p) > 2 else 1)
        d = np.hypot(q[axes[0]] - p[0], q[axes[1]] - p[1])
        g.fill(mask & (d <= rr), col=ring or col, flat=flat or None, mat=mat if ring else None)
        if ring:
            g.fill(mask & (d <= rr * rin), col=col, mat=0)


def smile(g, y0, y1, z, col="3A1420", up=1, piece=None):
    """a mouth line on both sides of a side fish, from y0 (nose) back to y1, its end one cell higher"""
    _, j, k = cells(g)
    a, b = int(g.at(0, y0, z)[1]), int(g.at(0, y1, z)[1])
    kz = int(g.at(0, 0, z)[2])
    s = g.skin()
    m = s & (k == kz) & (j <= a) & (j >= b)
    m |= s & (k == kz + up) & (j == b - 1)
    g.fill(m, piece, col, flat=True)
    return m


def face(g, x0, z, col="3A1420", up=1, width=1):
    """a smile on the front (+y) of a round head: x0 half width in cells, corners one cell higher"""
    i, j, k = cells(g)
    kz = int(g.at(0, 0, z)[2])
    m = ((np.abs(i) <= x0 + 1) & (k <= kz) & (k > kz - width)) | ((np.abs(i) == x0 + 1) & (k == kz + up))
    return paint_front(g, m, col)


def paint_front(g, m, col, piece=None, flat=True):
    """colour the first solid cell seen from the front, for the columns (x, z) of m"""
    s = g.id > 0
    first = s & (np.cumsum(s[:, ::-1], 1)[:, ::-1] == 1)
    m = m & first
    g.fill(m, piece, col, flat=flat)
    return m


def ball_eye(g, c, r, look, iris="FFC43C", white="FFFFFF", pupil="101018", wide=0.80, mirror=True, line=None):
    """a whole round eye that reads from every side: r in cells"""
    x, y, z = g.centres()
    for sx in ((1, -1) if mirror else (1,)):
        cc = g.pos(g.at(c[0] * sx, c[1], c[2]))
        lk = np.array([look[0] * sx, look[1], look[2]], float)
        lk /= np.linalg.norm(lk)
        d = np.stack([x - cc[0], y - cc[1], z - cc[2]], -1) / g.h
        n = np.linalg.norm(d, axis=-1)
        m = n <= r
        cosv = (d @ lk) / np.maximum(n, 1e-6)
        if line:
            g.fill((n <= r + 1.3) & (g.id > 0), col=line)
        g.fill(m, "Eye", white, mat=0, flat=True)
        g.fill(m & (cosv > wide - 0.25), col=iris)
        g.fill(m & (cosv > wide), col=pupil)
        s = lk + np.array([0.0, 0.25, 0.55])
        s /= np.linalg.norm(s)
        e = np.where(m & g.skin(), (d @ s), -9)
        g.fill(e >= e.max() - 1e-6, col="FFFFFF")


EYES = {  # W white, i iris, p pupil, g light; front of the fish = left
    4: [".WW.", "WgpW", "WppW", ".WW."],
    5: [".WWW.", "WgppW", "WpppW", "WiiiW", ".WWW."],
    6: [".WWWW.", "WgppiW", "WpppiW", "WpppiW", "WiiiiW", ".WWWW."],
    7: ["..WWW..", ".WiiiW.", "WigppiW", "WipppiW", "WipppiW", ".WiiiW.", "..WWW.."],
    8: ["..WWWW..", ".WiiiiW.", "WiggppiW", "WiggppiW", "WippppiW", "WippppiW", ".WiiiiW.", "..WWWW.."],
    9: ["..WWWWW..", ".WiiiiiW.", "WiggpppiW", "WiggpppiW", "WipppppiW", "WipppppiW", "WiipppiiW", ".WiiiiiW.", "..WWWWW.."],
}


def pix_eye(g, c, r, look="x", iris="FFC43C", white="FFFFFF", pupil="101018", line=None, lid=0, lidcol=None, mirror=True, out=0, size=None, piece="Eye", up=0.82, brow=0):
    """a drawn pixel eye on the outside of the head: at c (shape units), r = half its size, look "x" (sides) or "y" (face).
    line = colour of a ring round it, lid = rows covered from above (in lidcol), brow = +1: the lid falls toward the nose, out = cells it stands out"""
    n = size or int(np.clip(round(2 * r / g.h), 4, 9))
    art = EYES[n]
    ax = 0 if look == "x" else 1
    solid = g.id > 0
    mid = int(g.at(0, 0, 0)[0])
    a0, b0 = (int(g.at(*c)[1]), int(g.at(*c)[2])) if ax == 0 else (int(g.at(*c)[0]) - mid, int(g.at(*c)[2]))
    near = int(g.at(*c)[ax])
    eid = g.piece(piece)
    ir = rgbof(iris)
    todo, ks = [], []
    for v in range(-1, n + 1):
        for u in range(-1, n + 1):
            ch = art[v][u] if 0 <= u < n and 0 <= v < n else "."
            if ch == ".":
                nb = [(u + 1, v), (u - 1, v), (u, v + 1), (u, v - 1)]
                if not (line and any(0 <= q < n and 0 <= w < n and art[w][q] != "." for q, w in nb)):
                    continue
                ch = "l"
            i, j = (a0 + n // 2 - u, b0 + n // 2 - v) if ax == 0 else (a0 - n // 2 + u, b0 + n // 2 - v)
            idx = (slice(None), i, j) if ax == 0 else (mid + i, slice(None), j)
            col = np.nonzero(solid[idx])[0]
            col = col[np.abs(col - near) < n + 3]
            k = int(col.max()) if len(col) else None
            if k is not None and ch != "l":
                ks.append(k)
            todo.append((ch, u, v, i, j, k))
    if not ks:
        return
    f = int(round(np.percentile(ks, 70))) + out
    for s in ((1, -1) if mirror else (1,)):
        for ch, u, v, i, j, k in todo:
            def cell(q):
                return (mid + s * (q - mid), i, j) if ax == 0 else (mid + s * i, q, j)
            if ch == "l":
                if k is not None and g.id[cell(k)] != eid:
                    g.col[cell(k)], g.flat[cell(k)], g.mat[cell(k)] = rgbof(line), True, 0
                continue
            base = k if k is not None else None
            for q in range(f + 1, f + 7):
                if 0 <= cell(q)[0] < g.shape[0] and q < g.shape[ax] and ch != "l":
                    g.id[cell(q)] = 0
            if base is not None and base < f:
                for q in range(base + 1, f):
                    if not g.id[cell(q)]:
                        g.id[cell(q)], g.col[cell(q)] = g.id[cell(base)], g.col[cell(base)]
            w = cell(f)
            drop = lid + (int(round((n - 1 - u) * 0.34 * brow)) if brow > 0 else int(round(u * 0.34 * -brow)))
            if ch != "." and v < drop:
                g.id[w], g.flat[w], g.mat[w], g.col[w] = eid, True, 0, rgbof(lidcol or line or "30303C")
                continue
            cc = {"W": rgbof(white), "i": ir * (up if v < n / 2 else 1.0), "p": rgbof(pupil), "g": np.array([255.0, 255, 255])}[ch]
            g.id[w], g.flat[w], g.mat[w], g.col[w] = eid, True, 0, cc


# ------------------------------------------------------------------------------------------------ octopuses
def octo(g, skin, dark, pale, head=1.0, reach=1.0, thick=0.17, lift=0.0, arms=None, squash=1.0, sucker=None):
    """head with a big soft mantle, and eight arms with a pale underside. Returns masks: mantle, arm, t, off, number of the arm"""
    x, y, z = g.centres()
    H = head
    z0 = 0.02
    m = g.ball((0, -0.24 * H, z0 + 0.92 * H), (0.54 * H, 0.58 * H, 0.56 * H * squash), "Head", skin)
    m |= g.ball((0, -0.06 * H, z0 + 0.56 * H), (0.45 * H, 0.46 * H, 0.42 * H), "Head", skin)
    m |= g.ball((0, 0, z0 + 0.14), (0.42 * H, 0.42 * H, 0.26), "Head", skin)
    for s in (1, -1):  # brows the eyes sit in
        m |= g.ball((0.29 * H * s, 0.27 * H, z0 + 0.62 * H), (0.23 * H, 0.18 * H, 0.23 * H), "Head", skin)
    A, T = np.zeros(g.shape, int), np.zeros(g.shape)
    O = np.zeros((*g.shape, 3))
    shape = arms or [(24, 1.02, 0.30, 24), (68, 1.12, 0.46, 18), (112, 1.12, 0.30, 26), (156, 1.05, 0.42, -22)]
    for a, (deg, far, tip, turn) in enumerate(shape):
        for s in (1, -1):
            pts = []
            for f, zz in ((0.20, 0.10), (0.48, -0.09), (0.80, -0.16), (1.02, -0.02), (1.06, 0.16 + tip * 0.5), (0.90, 0.20 + tip)):
                th = math.radians(deg + turn * f)
                rr = f * far * reach
                pts.append((math.sin(th) * rr * s, math.cos(th) * rr, zz * (1.0 if f < 0.9 else 1.0) + lift * f))
            n = 2 * a + (1 if s > 0 else 2)
            mm, t, o = limb(g, pts, [thick * 1.15, thick, thick * 0.80, thick * 0.55, thick * 0.38], [(0.42, f"Arm{n}_0"), (1, f"Arm{n}_1")], skin, over=False)
            A[mm], T[mm], O[mm] = n, t[mm], o[mm]
    arm = A > 0
    # pale underside: the side away from the middle at the curl, below elsewhere
    out = (O[..., 0] * x + O[..., 1] * y) / np.maximum(np.hypot(x, y), 1e-6)
    under = np.where(T > 0.62, out > 0.15, O[..., 2] < -0.25)
    g.fill(arm & under, col=pale)
    if sucker:
        _, j, k = cells(g)
        i = cells(g)[0]
        g.fill(arm & under & (T > 0.55) & ((k % 3) == 1) & (O[..., 2] ** 2 < 2), col=sucker)
    back = m & (z > z0 + 1.0 * H) & (y < 0.1 * H)
    g.fill(back, col=skin)
    return m, arm, T, O, A


def octopus(g):
    m, arm, T, O, A = octo(g, "9646CD", "6A2AA0", "E6B4FF", sucker="B46CE4")
    x, y, z = g.centres()
    g.gradient(m, 2, ["8238BC", "9646CD", "A855DE", "B868EA"])
    s = g.skin() & m
    for p in [(0.0, -0.05, 1.42, 1.0), (0.30, -0.10, 1.25, 0.8), (-0.30, -0.10, 1.25, 0.8), (0.46, -0.42, 1.10, 1.1), (-0.46, -0.42, 1.10, 1.1), (0.16, -0.55, 1.40, 1), (-0.16, -0.55, 1.40, 1), (0.40, -0.55, 0.75, 0.8), (-0.40, -0.55, 0.75, 0.8),
              (0.0, -0.8, 1.05, 1.2), (0.36, 0.12, 1.10, 0.55), (-0.36, 0.12, 1.10, 0.55)]:
        d = np.sqrt((x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2)
        g.fill(s & (d < 0.125 * p[3]), col="E6B4FF", flat=True)
    for a in range(1, 9):
        g.fill((A == a) & (O[..., 2] > 0.3) & (np.abs((T * 6) % 1 - 0.5) < 0.17) & (T < 0.75), col="7A34B4")
    face(g, 2, 0.27, "4A1468")
    i, j, k = cells(g)
    kz = int(g.at(0, 0, 0.36)[2])
    paint_front(g, (np.abs(np.abs(i) - 6.5) < 1.2) & (np.abs(k - kz) < 1), "FF8CC8")


def blue_ringed(g):
    m, arm, T, O, A = octo(g, "F0C85A", "7E4E22", "FFF2C4")
    x, y, z = g.centres()
    g.gradient(m, 2, ["E6B446", "F0C85A", "F8D870"])
    s = g.skin()
    for p in [(0.0, 0.18, 1.30), (0.42, -0.02, 1.10), (0.46, -0.50, 0.90), (0.27, -0.42, 1.42), (0.0, -0.82, 0.95), (0.40, -0.20, 0.42), (0.36, -0.72, 1.22), (0.0, -0.45, 1.50)]:
        for q in ((1, -1) if p[0] else (1,)):
            d = np.sqrt((x - p[0] * q) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2)
            g.fill(s & m & (d < 0.215), col="2050FF", mat=1, flat=True)
            g.fill(s & m & (d < 0.115), col="5A3414", mat=0, flat=True)
    for a in range(1, 9):  # rings round the arms
        u = (T * 5.2) % 1
        up = (A == a) & (O[..., 2] > -0.25)
        g.fill(up & (np.abs(u - 0.5) < 0.17) & (T < 0.86) & (T > 0.12), col="2050FF", flat=True)
    face(g, 1, 0.27, "7A3A10")


def mimic(g):
    sh = [(24, 1.05, 0.34, 20), (68, 1.10, 0.62, 14), (112, 1.12, 0.34, 26), (156, 1.02, 0.50, -22)]
    m, arm, T, O, A = octo(g, "FFF0D0", "3A2A20", "FFF8E8", arms=sh, thick=0.15, squash=0.92)
    x, y, z = g.centres()
    for a in range(1, 9):
        g.fill((A == a) & (((T * 4.4) % 1) < 0.48), col="3E2A1E")
    g.fill(m, col="C89A5C")
    # its mask: brown and cream bands over the head, a cream V between the eyes
    r = np.sqrt(x ** 2 + (y - 0.1) ** 2 + (z - 0.55) ** 2)
    g.fill(m & (r > 0.62) & (r < 0.74), col="FFF0D0")
    g.fill(m & (r > 0.80) & (r < 0.92), col="4A3222")
    g.fill(m & (r > 0.98), col="FFF0D0")
    g.fill(m & (z < 0.30), col="FFF0D0")
    g.fill(m & (z < 0.14), col="4A3222")
    face(g, 1, 0.31, "3A1E12")


# ------------------------------------------------------------------------------------------------ lionfishes
def lion(g, red, white, dark, fin, web, tip, glow=None):
    x, y, z = g.centres()
    J = [0.18, -0.22, -0.55]
    m, v = loft(g, [(-0.92, 0.0, 0.11, 0.11, 0.05), (-0.60, 0.0, 0.17, 0.17, 0.10), (-0.15, 0.02, 0.32, 0.32, 0.20), (0.25, 0.02, 0.38, 0.38, 0.27), (0.60, 0.02, 0.32, 0.33, 0.25), (0.88, -0.04, 0.17, 0.20, 0.18), (1.04, -0.08, 0.08, 0.11, 0.12)], "Head", red)
    parts_of(g, m, J)
    _, j, k = cells(g)
    j0 = int(g.at(0, 1.04, 0)[1])
    bow = np.round(1.6 * v ** 2).astype(int)
    b = (j0 - j - bow) % 7
    g.fill(m & np.isin(b, (0, 4)), col=white)
    g.fill(m & (b == 5), col=dark)
    g.fill(m & (v < -0.80), col=white)
    # back fin: tall banded spines with skin between them half way up
    n = 9
    for s in range(n):
        f = s / (n - 1)
        yb = 0.42 - 0.86 * f
        hgt = 0.66 + 0.28 * math.sin(math.pi * (0.15 + 0.75 * f)) - 0.18 * f
        lean = 0.10 + 0.30 * f
        zb = 0.30 - 0.10 * f
        top = (0, yb - lean, zb + hgt)
        nm = "Head_fin" if yb > J[0] else "Spine1_0_fin" if yb > J[1] else "Spine1_1_fin"
        if s < n - 1:
            f2 = (s + 1) / (n - 1)
            y2, z2, l2 = 0.42 - 0.86 * f2, 0.30 - 0.10 * f2, 0.10 + 0.30 * f2
            h2 = 0.66 + 0.28 * math.sin(math.pi * (0.15 + 0.75 * f2)) - 0.18 * f2
            q = 0.60
            w = g.sheet([(yb, zb - 0.15), (yb - lean * q, zb + hgt * q), ((yb + y2) / 2 - lean * q * 0.8, (zb + z2) / 2 + min(hgt, h2) * q * 0.72), (y2 - l2 * q, z2 + h2 * q), (y2, z2 - 0.15)], 0, nm, web)
        mm, t, o = limb(g, [(0, yb, zb), top], [0.02, 0.02], nm, fin, n=2)
        mm &= g.id == g.piece(nm)
        g.fill(mm & ((t * 5) % 1 < 0.45), col=white)
        if glow:
            g.ball(top, 0.062 if s % 2 == 0 else 0.02, nm + "_star", glow, mat=1, flat=True)
        else:
            g.fill(mm & (t > 0.88), col=tip)
    # soft fins at the back
    def soft(outline, nm):
        w = g.sheet(outline, 0, nm, web)
        g.fill(w & ((j + 2 * (k // 2 % 2)) % 4 == 0) & (k % 2 == 0), col=dark)
        rim(g, w, white if glow else fin)
        return w
    soft([(-0.40, 0.20), (-0.62, 0.62), (-0.86, 0.56), (-0.98, 0.30), (-0.80, 0.06)], "Spine1_2_fin")
    soft([(-0.40, -0.18), (-0.56, -0.60), (-0.82, -0.58), (-0.96, -0.30), (-0.80, -0.06)], "Spine1_2_fin")
    w = soft([(-0.86, 0.09), (-1.16, 0.36), (-1.42, 0.30), (-1.50, 0.0), (-1.42, -0.30), (-1.16, -0.36), (-0.86, -0.09)], "Spine1_2_tail")
    # belly fins
    for a, l in ((0.10, 0.50), (0.00, 0.56), (-0.10, 0.50)):
        mm, t, o = limb(g, [(0.12, 0.22, -0.28), (0.20, 0.22 + a * 2 - 0.12, -0.32 - l)], [0.025, 0.025], "Head_belly_fin", fin, n=2)
        g.fill(mm & (g.pick("belly_fin")) & ((t * 4) % 1 < 0.45), col=white)
    # the big fans at the sides: long spines, skin only near the body
    o = np.array([0.20, 0.10, -0.04])
    tips = []
    for s, deg in enumerate((78, 52, 27, 2, -23, -48, -72)):
        l = [0.62, 0.78, 0.88, 0.92, 0.90, 0.82, 0.68][s]
        th = math.radians(deg)
        d = np.array([0.74 * math.cos(th), -0.62 * math.cos(th) + 0.02, math.sin(th)])
        tips.append(o + d * l)
    for s in range(len(tips) - 1):
        a, b_ = tips[s] - o, tips[s + 1] - o
        u = a / np.linalg.norm(a)
        vv = b_ - (b_ @ u) * u
        lv = np.linalg.norm(vv)
        vv /= lv
        pt = lambda q: (q @ u, q @ vv)  # noqa: E731
        plate(g, o, u, vv, [(0, 0), pt(a * 0.62), pt((a + b_) * 0.27), pt(b_ * 0.62)], "Fin_pectoral_L", web)
    for s, tp in enumerate(tips):
        mm, t, _ = limb(g, [o, tp], [0.02, 0.02], "Fin_pectoral_L", fin, n=2)
        g.fill(mm & (((np.linalg.norm(tp - o) * t) * 6) % 1 < 0.45), col=white)
        if glow:
            g.ball(tp, 0.062 if s % 2 == 0 else 0.02, "Fin_pectoral_L__star", glow, mat=1, flat=True)
        else:
            g.fill(mm & (t > 0.88), col=tip)
    # little horn over the eye, whiskers at the chin
    limb(g, [(0.12, 0.62, 0.30), (0.17, 0.66, 0.46), (0.21, 0.60, 0.60)], [0.045, 0.03], "Head_horn", dark)
    g.fill(g.pick("Head_horn") & (z > 0.52), col=white)
    limb(g, [(0.08, 0.98, -0.16), (0.12, 1.06, -0.30)], [0.03, 0.03], "Head_whisker", white, n=2)
    smile(g, 1.05, 0.90, -0.10, "2A0A14")
    g.mirror()


def lionfish(g):
    lion(g, "D8342C", "FFF4EA", "7E1616", "C42A24", "FBCDB8", "FFFFFF")


def cosmic_lion(g):
    lion(g, "35155E", "FF86F4", "1C0A3A", "8A46D8", "6A2EB0", "FFFFFF", glow="FFE696")
    x, y, z = g.centres()
    b = g.pick(r"^(Head|Spine1_\d)$")
    i, j, k = cells(g)
    g.fill(b & g.skin() & ((j * 7 + k * 5 + np.abs(i)) % 23 == 0), col="FFFFFF", flat=True)


# ------------------------------------------------------------------------------------------------ long fast fish
def swordfish(g):
    J = [0.30, -0.35, -0.95]
    m, v = loft(g, [(-1.42, 0.0, 0.07, 0.07, 0.06), (-1.05, 0.0, 0.13, 0.13, 0.12), (-0.5, 0.0, 0.27, 0.28, 0.23), (0.10, 0.02, 0.38, 0.38, 0.31), (0.60, 0.0, 0.35, 0.33, 0.29), (0.95, -0.03, 0.21, 0.20, 0.20), (1.18, -0.05, 0.10, 0.10, 0.12)], "Head", "2C5CC0")
    parts_of(g, m, J)
    x, y, z = g.centres()
    _, j, k = cells(g)
    g.fill(m & (v > 0.30), col="1C3A8C")
    g.fill(m & (v > 0.72), col="142A6A")
    g.fill(m & (v <= -0.08), col="7FB2F0")
    g.fill(m & (v <= -0.30), col="E2ECFA")
    g.fill(m & (v > 0.30) & (v < 0.72) & (j % 5 == 0) & (y < 0.35), col="3F78DC")
    g.fill(m & (np.abs(y - 0.36 + 0.10 * v ** 2) < 0.55 * g.h) & (np.abs(v) < 0.62), col="142A6A")  # gill
    # sword: thick at the face, a bright edge below
    s, t, o = limb(g, [(0, 1.05, -0.03), (0, 1.55, 0.0), (0, 2.15, 0.05)], [0.095, 0.065, 0.03], "Sword", "1C3A8C", n=8)
    g.fill(s & (o[..., 2] < 0) & (y > 1.1), "Sword", "C8D8F0")
    g.fill(s & (y > 2.0), col="F4F8FF")
    f = g.sheet([(0.46, 0.28), (0.34, 0.80), (0.10, 1.08), (0.02, 1.06), (0.08, 0.72), (-0.06, 0.48), (-0.44, 0.36), (-0.62, 0.2)], 0, "Spine1_0_fin", "2A50B4")
    parts_of(g, f, J, "_fin")
    rim(g, f, "142A6A")
    g.sheet([(-0.98, 0.08), (-1.18, 0.28), (-1.24, 0.24), (-1.18, 0.05)], 0, "Spine1_2_fin", "142A6A")
    f = g.sheet([(-0.42, -0.22), (-0.72, -0.60), (-0.80, -0.56), (-0.76, -0.16)], 0, "Spine1_1_fin", "1C3A8C")
    f = g.sheet([(-1.32, 0.10), (-1.58, 0.46), (-1.92, 0.88), (-2.02, 0.86), (-1.84, 0.42), (-1.70, 0.0), (-1.84, -0.42), (-2.02, -0.86), (-1.92, -0.88), (-1.58, -0.46), (-1.32, -0.10)], 0, "Spine1_2_tail", "2A50B4", thick=1)
    rim(g, f, "142A6A")
    w, a, b = plate(g, (0.24, 0.30, -0.18), (0.50, -0.62, -0.42), (0.1, 0.9, -0.2), [(-0.05, 0.12), (0.35, 0.10), (0.78, -0.06), (0.40, -0.10), (-0.05, -0.08)], "Fin_pectoral_L", "2A50B4")
    g.fill(w & (b < -0.02) & (a > 0.1), col="142A6A")
    g.fill(m & (np.abs(x) > 0.1) & (np.abs(y + 1.25) < 0.10) & (np.abs(v) < 0.5), col="7FB2F0")
    smile(g, 1.20, 0.90, -0.12, "101C44")
    g.mirror()


def barracuda(g):
    J = [0.45, -0.20, -0.80]
    m, v = loft(g, [(-1.42, 0.02, 0.08, 0.08, 0.06), (-1.05, 0.02, 0.15, 0.15, 0.13), (-0.4, 0.01, 0.27, 0.27, 0.22), (0.25, 0.0, 0.31, 0.31, 0.25), (0.72, 0.0, 0.28, 0.30, 0.23), (1.10, -0.02, 0.17, 0.24, 0.19), (1.42, -0.05, 0.08, 0.17, 0.14)], "Head", "A8C0DA")
    # the longer lower jaw
    q = g.box((-0.12, 1.2, -0.23), (0.12, 1.58, -0.12), "Head_jaw", "E4ECF4")
    m |= q
    parts_of(g, m & ~q, J)
    x, y, z = g.centres()
    _, j, k = cells(g)
    g.fill(m & (v > 0.25), col="5C86B4")
    g.fill(m & (v > 0.66), col="38587E")
    g.fill(m & ~q & (v < -0.22), col="EEF4FA")
    bars = (j % 5 < 2) & (y < 0.55) & (v > 0.0)
    g.fill(m & ~q & bars, col="24364C")
    g.fill(m & ~q & (v > -0.30) & (v < -0.10) & (j % 5 == 3) & (y < 0.35), col="24364C")
    g.fill(m & ~q & (np.abs(y - 0.52 + 0.08 * v ** 2) < 0.55 * g.h) & (np.abs(v) < 0.6), col="3A4E66")
    def fin(o, nm):
        f = g.sheet(o, 0, nm, "5E7690")
        rim(g, f, "24364C")
        return f
    fin([(0.22, 0.24), (0.06, 0.60), (-0.10, 0.58), (-0.16, 0.22)], "Spine1_0_fin")
    fin([(-0.72, 0.18), (-0.86, 0.50), (-1.02, 0.46), (-1.02, 0.12)], "Spine1_1_fin")
    fin([(-0.72, -0.16), (-0.88, -0.48), (-1.04, -0.44), (-1.02, -0.10)], "Spine1_1_fin")
    f = fin([(-1.32, 0.11), (-1.55, 0.36), (-1.88, 0.66), (-1.98, 0.62), (-1.80, 0.26), (-1.70, 0.02), (-1.80, -0.22), (-1.98, -0.58), (-1.88, -0.62), (-1.55, -0.32), (-1.32, -0.07)], "Spine1_2_tail")
    g.fill(f & (np.abs(z - 0.02) > 0.52), col="F4F8FF")
    w, a, b = plate(g, (0.19, 0.42, -0.10), (0.55, -0.70, -0.30), (0.1, 0.5, -0.8), [(-0.05, -0.10), (0.30, -0.14), (0.40, 0.0), (0.30, 0.10), (-0.05, 0.10)], "Fin_pectoral_L", "5E7690")
    g.fill(w & (a > 0.30), col="24364C")
    # a long jaw line with teeth, the lower jaw sticks out with a fang
    kz = int(g.at(0, 0, -0.10)[2])
    s = g.skin()
    g.fill(m & ~q & (y > 1.0) & (k > kz), col="5C86B4")
    g.fill(m & ~q & (y > 1.0) & (k > kz + 2), col="38587E")
    g.fill(g.pick("jaw") & (y > 1.0), col="C4D2E0")
    mouth = s & (y > 0.92) & (y < 1.44)
    g.fill(mouth & ((k == kz) | (k == kz - 1)), col="4A1626", flat=True)
    g.fill(mouth & (k == kz) & (j % 2 == 0), col="FFFFFF", flat=True)
    g.fill(mouth & (k == kz - 1) & (j % 2 == 1), col="FFFFFF", flat=True)
    j1 = int(np.nonzero(g.pick("jaw").any((0, 2)))[0].max())
    i = cells(g)[0]
    g.fill((np.abs(i) == 1) & (k >= kz - 0) & (k <= kz + 1) & (j == j1), "Teeth", "FFFFFF", flat=True)
    g.mirror()


# ------------------------------------------------------------------------------------------------ jellyfish
def dome(g, r, z0, top, piece, col, pw=2.0, scallop=0.0, n=8, lobes=0.0):
    """a bell: radius r at z0, `top` high. Returns mask, angle (0 = front), height 0..1"""
    x, y, z = g.centres()
    th = np.arctan2(x, y)
    q = np.hypot(x, y) / (1 + lobes * np.abs(np.cos(th * n / 2)))
    h = (z - z0) / top
    m = ((q / r) ** pw + np.maximum(h, 0) ** pw <= 1) & (z >= z0 - scallop * np.abs(np.cos(th * n / 2)))
    g.fill(m, piece, col)
    return m, th, h


def jellyfish(g):
    m, th, h = dome(g, 0.86, 0.02, 0.86, "Head", "FF78DC", pw=2.2, scallop=0.17, n=12)
    x, y, z = g.centres()
    g.gradient(m, 2, ["E24CC0", "FF78DC", "FF9CE8", "FFC0F2"])
    q = np.hypot(x, y)
    rib = np.abs(np.cos(th * 6))
    g.fill(m & (rib < 0.20) & (h < 0.80) & (h > 0.10), col="D848B8")
    g.fill(m & (h < 0.09), col="FFD6F6")
    g.fill(m & (z < 0.02) & (rib > 0.93), col="FFFFFF", flat=True)
    # clover on top
    for a in range(4):
        t = math.radians(45 + 90 * a)
        d = np.hypot(x - 0.24 * math.sin(t), y - 0.24 * math.cos(t))
        g.fill(m & g.skin() & (z > 0.5) & (d < 0.16), col="C42CA4")
    g.clear(m & (q < 0.58) & (z < 0.0))
    # ruffled arms in the middle
    for a in range(4):
        t = math.radians(45 + 90 * a)
        c, s_ = math.sin(t), math.cos(t)
        pts = [(c * (0.24 + 0.07 * math.sin(2.2 * f + a)), s_ * (0.24 + 0.07 * math.sin(2.2 * f + a)), 0.1 - 0.29 * f) for f in range(6)]
        mm, u, o = limb(g, pts, [0.17, 0.17, 0.15, 0.12, 0.05], [f"Arm{a + 1}_{q_}" for q_ in range(3)], "FFF0FC", over=False)
        g.fill(mm & (np.abs((u * 7) % 1 - 0.5) < 0.2), col="FFB4EC")
    # long thin ones from the rim
    for a in range(8):
        t = math.radians(22.5 + 45 * a)
        c, s_ = math.sin(t), math.cos(t)
        ln = [1.5, 1.75, 1.55, 1.8][a % 4]
        pts = [((c * 0.76 + s_ * 0.07 * math.sin(f * 1.5 + a)), (s_ * 0.76 - c * 0.07 * math.sin(f * 1.5 + a)), 0.0 - ln * f / 5) for f in range(6)]
        mm, u, o = limb(g, pts, [0.055, 0.05, 0.04], [f"Arm{a + 5}_0", f"Arm{a + 5}_1"], "FF78DC", over=False, minr=0.75)
        g.fill(mm, flat=True)
        g.fill(mm & ((u * 5) % 1 < 0.4), col="C83CAC")
    face(g, 1, 0.15, "5A1048")
    i, j, k = cells(g)
    kz = int(g.at(0, 0, 0.17)[2])
    paint_front(g, (np.abs(np.abs(i) - 7) <= 1) & (np.abs(k - kz) < 1), "FF58B0")


def gumdrop(g):
    m, th, h = dome(g, 0.80, 0.0, 1.14, "Head", "FF5AA0", pw=3.0)
    x, y, z = g.centres()
    q = np.hypot(x, y)
    g.clear(m & (q > 0.80 - 0.26 * np.clip(h, 0, 1)))
    m &= g.id > 0
    g.gradient(m, 2, ["F03C88", "FF5AA0", "FF86BC", "FFA8D0"])
    i, j, k = cells(g)
    s = g.skin() & m
    g.fill(s & ((np.abs(i) * 3 + j * 5 + k * 7) % 19 == 0), col="FFFFFF", flat=True)
    g.fill(s & ((np.abs(i) * 3 + j * 5 + k * 7) % 19 == 9), col="FFC4E0")
    # mint icing round the foot, with drops
    r = g._put((q < 0.90) & (q > 0.4) & (z < 0.10 + 0.07 * np.cos(th * 9)) & (z > -0.10 - 0.04 * np.cos(th * 9)), "Head_rim", "9AFFDA")
    g.fill(r & (z > 0.07), col="D2FFF0")
    g.fill(r & (z < -0.05), col="5CDCB4")
    # a mint drop on top
    c = g.ball((0, 0, 1.17), (0.17, 0.17, 0.13), "Head_top", "9AFFDA")
    g.fill(c & (z > 1.22), col="E4FFF6")
    for a in range(6):
        t = math.radians(30 + 60 * a)
        c_, s_ = math.sin(t), math.cos(t)
        f = [(0.42, 0.0), (0.46, -0.28), (0.52, -0.55), (0.66, -0.76), (0.84, -0.74)]
        A, B = ("FF5AA0", "FFB4D6") if a % 2 == 0 else ("7CF0C8", "D2FFF0")
        mm, u, o = limb(g, [(c_ * r_, s_ * r_, zz) for r_, zz in f], [0.15, 0.13, 0.12, 0.13, 0.11], [f"Arm{a + 1}_{w}" for w in range(3)], A, over=False)
        g.fill(mm & ((u * 5) % 1 < 0.35), col=B)
        g.fill(mm & (u > 0.86), col="FFFFFF")
    face(g, 2, 0.28, "7A1440")
    kz = int(g.at(0, 0, 0.28)[2])
    paint_front(g, (np.abs(i) <= 1) & (k == kz - 1), "FF9CC0")
    paint_front(g, (np.abs(np.abs(i) - 8) <= 1) & (np.abs(k - kz - 1) < 1), "FF2C74")


def thundercloud(g):
    x, y, z = g.centres()
    puffs = [((0.0, 0.02, 0.30), (0.62, 0.56, 0.42)), ((0.60, 0.02, 0.24), (0.44, 0.46, 0.38)), ((-0.62, 0.0, 0.22), (0.46, 0.46, 0.36)), ((1.02, -0.08, 0.10), (0.24, 0.32, 0.22)), ((-1.02, -0.08, 0.10), (0.24, 0.32, 0.22)),
             ((0.32, -0.42, 0.24), (0.46, 0.40, 0.40)), ((-0.34, -0.42, 0.24), (0.46, 0.40, 0.40)), ((0.30, -0.06, 0.78), (0.44, 0.42, 0.42)), ((-0.40, -0.06, 0.62), (0.36, 0.38, 0.32)), ((0, 0.34, 0.24), (0.62, 0.34, 0.36)), ((0.80, -0.08, 0.52), (0.24, 0.28, 0.22)), ((-0.80, -0.08, 0.44), (0.22, 0.26, 0.20))]
    m = np.zeros(g.shape, bool)
    lit = np.zeros(g.shape)
    for c, r in puffs:
        q = g.ball(c, r, "Head", "5C6490")
        m |= q
        lit = np.where(q, np.maximum(lit, (z - c[2]) / r[2]), lit)
    flatb = m & (z < -0.12)
    g.clear(flatb)
    m &= ~flatb
    # every puff is lit from above by itself, that is what makes it a cloud
    face = (y > 0.45) & (np.abs(x) < 0.62) & (z < 0.62)
    for v, c in ((0.05, "6E7CB4"), (0.38, "93A2D4"), (0.66, "C6D2F2"), (0.86, "F2F6FF")):
        g.fill(m & (lit > v) & ~face, col=c)
    g.fill(m & (z < 0.08), col="444C78")
    g.fill(m & (z < -0.03), col="323862")
    # lightning
    for a, (bx, by, s_) in enumerate(((0.36, 0.22, 1), (-0.36, 0.22, -1), (0.72, -0.12, 1), (-0.72, -0.12, -1), (0.0, -0.34, 1))):
        L = [1.0, 1.0, 0.78, 0.78, 1.15][a]
        pts = [(bx, by, -0.05), (bx + 0.16 * s_, by, -0.05 - 0.36 * L), (bx - 0.04 * s_, by, -0.05 - 0.44 * L), (bx + 0.18 * s_, by, -0.05 - 0.80 * L), (bx + 0.02 * s_, by, -0.05 - 0.88 * L), (bx + 0.16 * s_, by, -0.05 - 1.25 * L)]
        for w, (p, q) in enumerate(zip(pts[:-1], pts[1:])):
            mm, _, _ = limb(g, [p, q], [0.105 - 0.015 * w, 0.09 - 0.015 * w], f"Arm{a + 1}_{min(w // 2, 1)}", "FFDC2E", over=False, n=2, minr=0.75)
            g.fill(mm, mat=1, flat=True)
    # rain
    for a, (bx, by, L) in enumerate(((0.12, 0.30, 0.55), (-0.12, 0.05, 0.75), (0.52, 0.02, 0.62), (-0.54, 0.02, 0.50))):
        mm, u, _ = limb(g, [(bx, by, -0.08), (bx, by, -0.12 - L)], [0.04, 0.04], f"Arm{a + 6}_0", "3C9CFF", over=False, n=2, minr=0.8)
        g.fill(mm, flat=True)
        g.fill(mm & ((u * 3) % 1 < 0.4), col="A8DCFF")
    # a grumpy mouth with one tooth, red cheeks
    i, j, k = cells(g)
    kz = int(g.at(0, 0, 0.09)[2])
    paint_front(g, ((np.abs(i) <= 2) & (k == kz)) | ((np.abs(i) == 3) & (k == kz - 1)), "181834")
    paint_front(g, (i == 1) & (k == kz - 1), "FFFFFF")
    paint_front(g, (np.abs(np.abs(i) - 8) <= 1) & (np.abs(k - kz - 1) < 1), "E070A0")


# ------------------------------------------------------------------------------------------------ rays
def ray(g, front_, back, span, thick, lift, col, under, cuts, tip=0.02, pw=1.3):
    """a flat fish: front_ / back = [(part of the span, y), ...], both wings alike. Returns mask, |x| / span, place front 1 .. back 0, over the middle?"""
    x, y, z = g.centres()
    f = np.abs(x) / span
    a, b = np.array(front_, float), np.array(back, float)
    ff = np.clip(f, 0, 1)
    yf, yb = PchipInterpolator(a[:, 0], a[:, 1])(ff), PchipInterpolator(b[:, 0], b[:, 1])(ff)
    u = (y - yb) / np.maximum(yf - yb, 1e-6)
    pr = np.clip(1 - np.abs(2 * u - 1.12) ** 2.4, 0, 1)
    zc = lift(ff)
    t = np.maximum(thick * (1 - ff ** pw) * np.sqrt(pr) + tip * 0, 0.55 * g.h)
    d = z - zc
    m = (f <= 1) & (u >= 0) & (u <= 1) & (d <= t) & (d >= -0.55 * t - 0.2 * g.h)
    g.fill(m, "Head", col)
    top = d > -0.2 * g.h
    g.fill(m & ~top, col=under)
    ax = np.abs(x)
    for q, c in enumerate(cuts):
        g.fill(m & (ax > c) & (x > 0), f"Wing1_{q}")
        g.fill(m & (ax > c) & (x < 0), f"Wing2_{q}")
    return m, f, u, top


def edge2(g, m, n=1):
    """the outline of a flat fish seen from above"""
    p = m.any(2)
    e = p & ~nd.binary_erosion(p, np.ones((3, 3)), iterations=n)
    return m & e[:, :, None]


def stingray(g):
    x, y, z = g.centres()
    m, f, u, top = ray(g, [(0, 1.02), (0.12, 0.98), (0.5, 0.62), (0.85, 0.14), (1, -0.18)], [(0, -0.98), (0.3, -0.92), (0.65, -0.66), (0.9, -0.38), (1, -0.24)], 1.34, 0.30, lambda q: 0.16 * q ** 2, "9A8064", "F2E8DA", [0.42, 0.90])
    g.fill(m & top & (np.abs(x) < 0.34 - 0.10 * y) & (y < 0.6), col="84694E")
    g.fill(edge2(g, m, 2) & top, col="B89C7C")
    g.fill(edge2(g, m) & top, col="F2E4CE")
    pl = []
    for (a, b, r) in ((0.0, -0.62, 1), (0.0, -0.18, 1), (0.26, -0.40, 1.1), (0.30, 0.06, 1.0), (0.52, -0.16, 1.15), (0.54, 0.30, 0.9), (0.55, -0.58, 0.9), (0.82, 0.02, 1.0), (0.80, -0.36, 1.0), (1.06, -0.18, 0.8), (0.17, 0.30, 0.7), (0.20, -0.80, 0.7)):
        pl += [(a, b, r)] + ([(-a, b, r)] if a else [])
    spots(g, m & top, pl, 0.10, "3C8CF0", ring="3A2E26", axes=(0, 1), rin=0.55)
    for s in (1, -1):
        g.ball((0.27 * s, 0.56, 0.24), (0.13, 0.20, 0.13), "Head_brow", "84694E")
    t, q, o = limb(g, [(0, -0.90, 0.06), (0.0, -1.35, 0.10), (0.10, -1.80, 0.26), (0.28, -2.25, 0.42)], [0.10, 0.07, 0.05, 0.035], ["Tail1_0", "Tail1_1"], "84694E", over=False)
    g.fill(t & ((q * 6) % 1 < 0.42) & (q > 0.3), col="F2E4CE")
    g.fill(t & (q > 0.9), col="2E2620")
    limb(g, [(0.0, -1.30, 0.16), (0.03, -1.62, 0.34)], [0.05, 0.02], "Tail1_0_barb", "FFFFFF", n=2)


def comet_ray(g):
    x, y, z = g.centres()
    m, f, u, top = ray(g, [(0, 1.28), (0.18, 1.14), (0.45, 0.66), (0.8, 0.0), (1, -0.62)], [(0, -0.42), (0.18, -0.36), (0.45, -0.24), (0.8, -0.70), (1, -0.98)], 1.30, 0.34, lambda q: 0.05 + 0.22 * q ** 2, "3A60C0", "A8E4FF", [0.42, 0.86])
    i, j, k = cells(g)
    d = np.hypot(x * 0.95, y - 1.0) + 0.05 * ((np.abs(i) + j) % 2)
    for lim, c in ((2.2, "23307C"), (1.62, "2E4AA8"), (1.22, "3A6CD8"), (0.92, "52A4F4"), (0.66, "96E4FF"), (0.42, "FFFFFF")):
        g.fill(m & top & (d < lim), col=c)
    g.fill(edge2(g, m) & top & (y < 0.55), col="96E4FF")
    # stars on the wings
    spots(g, m & top, [(0.62, 0.02), (-0.62, 0.02), (0.92, -0.36), (-0.92, -0.36), (0.36, -0.10), (-0.36, -0.10)], 0.055, "FFFFFF", axes=(0, 1), flat=True)
    # streams behind: long in the middle, shorter outside
    for a, (bx, by, bz, L, r) in enumerate(((0.0, -0.36, 0.06, 1.85, 0.17), (0.30, -0.24, 0.08, 1.25, 0.10), (0.62, -0.42, 0.12, 0.95, 0.085), (0.94, -0.76, 0.18, 0.72, 0.07))):
        for s in ((1, -1) if bx else (1,)):
            nm = ["Tail1_0", "Tail1_1"] if a < 2 else ([f"Wing{1 if s > 0 else 2}_{a - 2}_stream"])
            t, q, o = limb(g, [(bx * s, by + 0.12, bz), (bx * s * 1.03, by - L * 0.5, bz + 0.05), (bx * s * 1.10, by - L, bz + 0.02)], [r, r * 0.8, r * 0.25], nm, "96E4FF", over=False)
            g.fill(t & (q > 0.45), col="52A4F4")
            g.fill(t & (q > 0.75), col="3A6CD8")
            if a < 2:
                g.fill(t & (np.abs(o[..., 0]) < 0.45) & (o[..., 2] > 0) & (q < 0.85), col="F4FFFF", mat=1, flat=True)
    for s in (1, -1):
        g.ball((0.30 * s, 0.80, 0.20), (0.16, 0.21, 0.16), "Head_brow", "3A6CD8")


def paper_crane(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    i, j, k = cells(g)
    # wings: two folded faces each, going up to the tips
    f = ax / 1.66
    yf = 0.62 - 0.62 * f
    yb = -0.52 + 0.14 * f
    zc = 0.10 + 0.62 * f - 0.12 * np.sin(np.clip(f, 0, 1) * math.pi)
    ridge = 0.06 - 0.16 * f + 0.10
    m = (f <= 1) & (y <= yf) & (y >= yb) & (np.abs(z - zc - 0.10 * (1 - np.abs(y - ridge) / 0.6)) <= 0.72 * g.h + 0.05 * (1 - f))
    g.fill(m, "Wing1_0", "FFFFFF", flat=True)
    g.fill(m & (y > ridge), col="F8F8F2", flat=True)
    g.fill(m & (y <= ridge), col="D4DCEC", flat=True)
    g.fill(m & (np.abs(y - ridge) < 0.6 * g.h), col="FFFFFF", flat=True)
    fold = np.abs((ax * 0.8 + (y - ridge)) - 0.78) < 0.55 * g.h
    g.fill(m & fold & (y > ridge), col="C4CEE2", flat=True)
    g.fill(m & (np.abs((ax * 0.8 - (y - ridge)) - 0.78) < 0.55 * g.h) & (y <= ridge), col="B2BED6", flat=True)
    # red wing ends with a printed wave
    red = m & (f > 0.70)
    g.fill(red & (y > ridge), col="FF4848", flat=True)
    g.fill(red & (y <= ridge), col="D03038", flat=True)
    g.fill(m & (np.abs(f - 0.635) < 0.022), col="FF4848", flat=True)
    dots = (np.abs(f - 0.82) < 0.10) & ((i + j) % 3 == 0) & ((i - j) % 3 == 0)
    g.fill(red & dots, col="FFD8D8", flat=True)
    for q, c in enumerate((0.0, 0.58, 1.10)):
        g.fill(m & (ax > c) & (x > 0), f"Wing1_{q}")
        g.fill(m & (ax > c) & (x <= 0), f"Wing2_{q}")
    # the body: a folded boat, sharp below and above
    v = np.clip((y + 0.72) / 1.5, 0, 1)
    w = 0.30 * np.sin(v * math.pi) ** 0.8
    b = (y > -0.72) & (y < 0.78) & (ax <= np.minimum(w * np.clip(1 - (z - 0.16) / 0.42, 0, 1), w * np.clip((z + 0.30) / 0.36, 0, 1)) + 0.3 * g.h) & (z < 0.52) & (z > -0.30)
    g.fill(b, "Head", "FFFFFF", flat=True)
    g.fill(b & (z < 0.06), col="D4DCEC", flat=True)
    g.fill(b & (z < -0.10), col="B2BED6", flat=True)
    # neck and tail: folded strips
    def strip(pts, r, nm, a_, b_):
        mm, t, o = limb(g, pts, r, nm, a_, squash=(1.35, 1, 1), n=2 if len(pts) == 2 else 14)
        g.fill(mm, flat=True)
        g.fill(mm & (o[..., 2] - o[..., 1] * 0.3 < -0.1), col=b_, flat=True)
        return mm, t
    strip([(0, 0.62, 0.02), (0, 1.02, 0.36), (0, 1.26, 0.82)], [0.17, 0.14, 0.13], "Neck", "FFFFFF", "D4DCEC")
    t, q = strip([(0, -0.60, 0.05), (0, -1.10, 0.42), (0, -1.72, 0.92)], [0.17, 0.13, 0.03], ["Tail1_0", "Tail1_1"], "FFFFFF", "D4DCEC")
    g.fill(t & (q > 0.68), col="FF4848", flat=True)
    # head: a folded wedge with a red crown and a dark beak
    hx = np.clip(1 - (y - 1.20) / 0.42, 0, 1)
    hd = (y > 1.12) & (y < 1.52) & (ax < 0.21) & (np.abs(z - 0.94 + 0.10 * (y - 1.2)) < 0.21 * np.minimum(1, 0.35 + hx))
    g.fill(hd, "Head", "FFFFFF", flat=True)
    g.fill(hd & (z < 0.84), col="D4DCEC", flat=True)
    g.fill(hd & (z > 1.03) & (y > 1.24), col="FF4848", flat=True)
    bk, q, _ = limb(g, [(0, 1.48, 0.88), (0, 1.90, 0.76)], [0.085, 0.03], "Head_beak", "FFB43C", n=2)
    g.fill(bk, flat=True)
    g.fill(bk & (q > 0.6), col="3A3444", flat=True)


# ------------------------------------------------------------------------------------------------ eel round a black hole
def gravity_eel(g):
    x, y, z = g.centres()
    P = [(0.0, 1.30, 0.62), (0.0, 0.92, 0.70), (0.10, 0.40, 0.76), (0.17, -0.22, 0.70), (0.19, -0.70, 0.18), (0.10, -0.52, -0.48), (0.0, 0.0, -0.74), (-0.10, 0.52, -0.46), (-0.18, 0.72, 0.10), (-0.20, 0.36, 0.56), (-0.18, -0.20, 0.66), (-0.10, -0.75, 0.72), (0.0, -1.25, 0.66), (0.0, -1.75, 0.78)]
    m, t, o = limb(g, P, [0.24, 0.20, 0.19, 0.185, 0.18, 0.175, 0.17, 0.16, 0.15, 0.14, 0.13, 0.11, 0.08, 0.03], [(0.13, "Head")] + [(0.13 + 0.87 * (q + 1) / 7, f"Spine1_{q}") for q in range(7)], "4C34A0", n=60)
    r = np.hypot(y, z)
    out_ = np.where((t > 0.2) & (t < 0.80), (o[..., 1] * y + o[..., 2] * z) / np.maximum(r, 1e-6), o[..., 2])
    g.fill(m & (out_ < -0.35), col="C4A4FF")
    g.fill(m & (out_ > 0.45), col="301C70")
    band = np.abs((t * 9) % 1 - 0.5) < 0.13
    g.fill(m & band & (out_ > -0.35) & (t > 0.16), col="1C1040")
    i, j, k = cells(g)
    g.fill(m & g.skin() & ~band & (out_ > -0.2) & ((np.abs(i) * 5 + j * 3 + k * 7) % 29 == 0), col="FFFFFF", flat=True)
    # fin along the outside
    c = bend(P, 60)
    tt = np.linspace(0, 1, 60)
    rr = np.interp(tt, np.linspace(0, 1, 14), [0.24, 0.20, 0.19, 0.185, 0.18, 0.175, 0.17, 0.16, 0.15, 0.14, 0.13, 0.11, 0.08, 0.03])
    n_ = np.where(((tt > 0.2) & (tt < 0.80))[:, None], c * [0, 1, 1] / np.maximum(np.hypot(c[:, 1], c[:, 2]), 1e-6)[:, None], [0, 0, 1.0])
    e = c + n_ * (rr + 0.045)[:, None]
    for q in range(7):
        a, b = 0.13 + 0.87 * q / 7, 0.13 + 0.87 * (q + 1) / 7
        s = (tt >= a - 0.012) & (tt <= b + 0.012)
        f, u, _ = limb(g, e[s], [0.055, 0.055], f"Spine1_{q}_fin", "B878FF", over=False)
        g.fill(f & ((j + k) % 3 == 0), tone=-0.7)
    f = g.sheet([(-1.45, 0.62), (-1.72, 1.02), (-2.0, 1.06), (-1.86, 0.80), (-2.0, 0.52), (-1.66, 0.60)], 0, "Spine1_6_fin", "B878FF")
    rim(g, f, "E4C8FF")
    # head: broader, with a jaw
    h, v = loft(g, [(0.80, 0.70, 0.20, 0.20, 0.19), (1.08, 0.68, 0.30, 0.27, 0.27), (1.40, 0.62, 0.27, 0.25, 0.26), (1.66, 0.55, 0.15, 0.17, 0.18)], "Head", "4C34A0")
    g.fill(h & (v > 0.5), col="301C70")
    g.fill(h & (v < -0.25), col="C4A4FF")
    smile(g, 1.66, 1.30, 0.47, "12081E")
    for s in (1, -1):
        w, a, b = plate(g, (0.22 * s, 0.92, 0.60), (0.55 * s, -0.6, 0.1), (0, 0.3, 1), [(0, -0.12), (0.30, -0.16), (0.36, 0.05), (0.26, 0.20), (0, 0.12)], "Fin_pectoral_L" if s > 0 else "Fin_pectoral_R", "B878FF")
        g.fill(w & (a > 0.24), col="E4C8FF")
    # the hole and its burning ring
    g.ball((0, 0, 0), 0.25, "Core", "08040E", flat=True)
    tilt = z - 0.34 * x - 0.10 * y
    q = np.hypot(x, y)
    d = (np.abs(tilt) < 0.62 * g.h) & (q > 0.24) & (q < 0.47) & (g.id == 0)
    g.fill(d, "Core_disc", "FFC890", mat=1, flat=True)
    g.fill(d & (q > 0.37), col="A060FF", mat=0, flat=True)
    s = g.skin() & g.pick("^Core$")
    g.fill(s & (np.abs(np.hypot(y, z) - 0.24) < 0.03), col="5A3CB0")


# ------------------------------------------------------------------------------------------------ lobster
def spiny_lobster(g):
    x, y, z = g.centres()
    R, D, C, K = "D24A26", "9A2614", "FFC88C", "4A1414"
    m, v = loft(g, [(-0.14, 0.22, 0.27, 0.24, 0.30), (0.25, 0.22, 0.32, 0.25, 0.34), (0.62, 0.22, 0.27, 0.23, 0.30), (0.88, 0.20, 0.15, 0.17, 0.22)], "Head", R)
    g.fill(m & (v > 0.35), col=D)
    g.fill(m & (v < -0.35), col=C)
    g.fill(m & (np.abs(y - 0.22 - 0.16 * v) < 0.6 * g.h) & (v > -0.35), col=K)
    # tail: plates, each a step lower than the one before
    ys = [-0.12, -0.36, -0.60, -0.84, -1.06]
    for q in range(4):
        w, h_ = 0.29 - 0.035 * q, 0.23 - 0.025 * q
        zc = 0.20 - 0.035 * q ** 1.4
        s, u = loft(g, [(ys[q + 1] - 0.02, zc, h_ * 0.82, h_ * 0.8, w * 0.86), (ys[q] - 0.05, zc, h_ * 1.06, h_, w * 1.04), (ys[q], zc, h_ * 1.06, h_, w * 1.04)], f"Spine1_{q}", R)
        g.fill(s & (u > 0.35), col=D)
        g.fill(s & (y > ys[q] - 1.5 * g.h) & (u > -0.4), col=C)
        g.fill(s & (u < -0.4), col=C)
        for sx in (1, -1):  # side points
            limb(g, [(w * 0.95 * sx, ys[q] - 0.10, zc - 0.10), (w * 1.25 * sx, ys[q] - 0.20, zc - 0.22)], [0.06, 0.02], f"Spine1_{q}_side", D, n=2, over=False)
    # tail fan
    for deg, l, w in ((0, 0.56, 0.16), (34, 0.56, 0.16), (70, 0.52, 0.15)):
        for sx in ((1, -1) if deg else (1,)):
            th = math.radians(deg)
            mm, a, b = plate(g, (0.0 + 0.10 * sx * (deg > 0), -1.02, 0.09), (math.sin(th) * sx, -math.cos(th), -0.10), (math.cos(th) * sx, math.sin(th), 0), [(0, -0.07), (l * 0.6, -w), (l * 0.94, -w * 0.8), (l, 0), (l * 0.94, w * 0.8), (l * 0.6, w), (0, 0.07)], "Spine1_3_fan", R, over=False)
            g.fill(mm & (a > l * 0.84), col=C)
            g.fill(mm & (np.abs(b) < 0.6 * g.h), col=D)
    # legs
    for q, (yb, fw) in enumerate(((0.62, 0.42), (0.42, 0.22), (0.22, 0.02), (0.04, -0.18), (-0.10, -0.40))):
        for sx in (1, -1):
            mm, t, _ = limb(g, [(0.20 * sx, yb, 0.12), (0.62 * sx, yb + fw * 0.4, 0.26), (0.80 * sx, yb + fw * 0.7, -0.05), (0.84 * sx, yb + fw, -0.42)], [0.06, 0.055, 0.045, 0.035], f"Leg{q + 1 + (5 if sx < 0 else 0)}_0", "E8743C", over=False, minr=0.8)
            g.fill(mm & (np.abs(t - 0.45) < 0.06), col=C)
            g.fill(mm & (t > 0.86), col=K)
    # big whips, banded, sweeping up and back
    for sx in (1, -1):
        mm, t, _ = limb(g, [(0.15 * sx, 0.86, 0.26), (0.30 * sx, 1.16, 0.44), (0.50 * sx, 1.20, 0.86), (0.72 * sx, 0.72, 1.16), (0.92 * sx, 0.02, 1.20), (1.02 * sx, -0.60, 1.10)], [0.10, 0.09, 0.07, 0.055, 0.045, 0.035], "Antenna", R, minr=0.75)
        g.fill(mm & ((t * 8) % 1 < 0.36), col=C)
        g.fill(mm & (t < 0.10), col=D)
        limb(g, [(0.07 * sx, 0.90, 0.22), (0.12 * sx, 1.20, 0.34), (0.20 * sx, 1.40, 0.30)], [0.035, 0.03], "Antenna_small", "FFE8B8", n=8, minr=0.6)
        # horns over the eyes, thorns on the back
        limb(g, [(0.15 * sx, 0.70, 0.42), (0.20 * sx, 0.86, 0.62), (0.20 * sx, 1.02, 0.68)], [0.07, 0.03], "Head_horn", C, n=8)
        for a, b, c in ((0.16, 0.42, 0.50), (0.16, 0.12, 0.50), (0.30, 0.30, 0.36), (0.32, 0.02, 0.32)):
            limb(g, [(a * sx, b - 0.05, c - 0.02), (a * sx * 1.15, b + 0.08, c + 0.13)], [0.05, 0.02], "Head_thorn", C, n=2)
        g.ball((0.27 * sx, 0.76, 0.30), 0.08, "Head_stalk", D)
    # mouth parts
    for sx in (1, -1):
        limb(g, [(0.08 * sx, 0.86, 0.12), (0.10 * sx, 1.0, 0.02), (0.05 * sx, 1.0, -0.10)], [0.04, 0.03], "Mouth_feeler", C, n=6)


# ------------------------------------------------------------------------------------------------ fish that keep their shape
def no_eyes(parts):
    """the old eyes off, new ones are drawn in `last`"""
    return {k: v for k, v in parts.items() if not k.startswith(("Eye", "Pupil"))}


def grown(parts, where, c, f):
    """points where(x, y, z) says yes grow by f round c (a smooth change: where gives 0 .. 1)"""
    c = np.asarray(c, float)
    out = {}
    for k, (v, t) in parts.items():
        w = np.clip(where(v[:, 0], v[:, 1], v[:, 2]), 0, 1)[:, None]
        out[k] = (v + (v - c) * (f - 1) * w, t)
    return out


def plates(g, mask, pts, col, seam, light, w=1.1, axes=(0, 1), scale=(1, 1)):
    """plates like a turtle shell: every cell belongs to its nearest point, seams between them, a light middle"""
    q = g.centres()
    d = np.stack([np.hypot((q[axes[0]] - p[0]) * scale[0], (q[axes[1]] - p[1]) * scale[1]) for p in pts])
    d = np.sort(d, axis=0)
    g.fill(mask, col=col)
    g.fill(mask & (d[0] < 0.42 * (d[1])), col=light)
    g.fill(mask & (d[1] - d[0] < w * g.h), col=seam)


def body_of(g, extra=""):
    return g.pick(r"^(Head|Spine\d+_\d+)(__|$)" + extra)


def sea_turtle_shape(p):
    return grown(no_eyes(p), lambda x, y, z: (y - 0.95) / 0.2 * (np.abs(x) < 0.45), (0, 1.02, 0.20), 1.55)


def sea_turtle(g):
    x, y, z = g.centres()
    old = g.pick("(3C8C46|6E5028)") & (y < 0.98)
    r = (x / 0.86) ** 2 + ((y + 0.10) / 1.24) ** 2
    # a rounder, higher shell
    dome_ = (r <= 1) & (z > 0.10) & (z < 0.14 + 0.60 * np.sqrt(np.clip(1 - r, 0, 1)))
    g.fill(old | dome_, "Head_shell", "3F9A4C", flat=False)
    sh = (old | dome_) & (z > 0.05)
    pts = [(0, 0.86), (0, 0.42), (0, -0.04), (0, -0.50), (0, -0.96)]
    for a, b in ((0.50, 0.68), (0.56, 0.20), (0.56, -0.28), (0.46, -0.76)):
        pts += [(a, b), (-a, b)]
    plates(g, sh, pts, "3F9A4C", "24582E", "6CC45E", w=0.95)
    edge = sh & (r > 0.80)
    g.fill(edge, col="8A6034")
    i, j, k = cells(g)
    ang = np.arctan2(x / 0.86, (y + 0.1) / 1.24)
    g.fill(edge & (np.abs((ang * 11 / math.pi) % 1 - 0.5) < 0.18), col="5A3C1E")
    # flippers: dark scales with pale seams, pale edge
    f = g.pick("^Flip")
    g.fill(f, col="B8D88A")
    g.fill(f & g.skin() & ((i + 2 * (j // 2 % 2)) % 4 < 2) & (j % 2 == 0), col="5E8A44")
    h = g.pick("^Head__") & (y > 0.95)
    g.fill(h & (z > 0.30), col="8CB85C")
    g.fill(h & (z > 0.40) & ((np.abs(i) + 2 * (j // 2 % 2)) % 4 < 2) & (j % 2 == 0), col="4E7A3A")
    g.fill(h & (z < 0.10), col="F4ECBE")
    g.fill(h & (y > 1.72) & (z > 0.02) & (z < 0.26), col="D8B878")  # beak
    smile(g, 2.05, 1.70, 0.04, "6A4A28")


def cuttle(g):
    x, y, z = g.centres()
    b = body_of(g)
    ax = np.abs(x)
    top = b & (z > 0.02)
    g.fill(b, col="F2D8B0")
    g.fill(top, col="C8905E")
    wav = np.sin(y * 13 + 1.6 * np.sin(ax * 7 + 1.0))
    g.fill(top & (wav > 0.35) & (ax > 0.07), col="6A3A50")
    g.fill(top & (wav < -0.55) & (ax > 0.07), col="F0C890")
    g.fill(top & (ax < 0.07) & (y < 0.4), col="8A5058")
    sk = b & (ax > 0.47) & (y < 0.45)
    g.fill(sk, col="FFE8C8")
    i, j, k = cells(g)
    g.fill(sk & (j % 3 == 0), col="D49A78")
    arms = g.pick("^Arm")
    g.fill(arms & (j % 4 == 0), col="7A4458")


def parrot(g):
    b = body_of(g)
    x, y, z = g.centres()
    i, j, k = cells(g)
    mid = g.names
    pink = g.pick(r"^(Head|Spine\d_\d)__cFF80C0")
    g.fill(b & pink & (z < 0.40) & (z > -0.30), col="30C0A0")
    fl = b & (z < 0.34) & (z > -0.22) & (y < 0.40)
    row = (k // 2) % 2
    g.fill(fl & ((j + 2 * row) % 4 == 0), col="FF80C0")
    g.fill(fl & ((j + 2 * row) % 4 == 1) & (k % 2 == 1), col="6CE6C8")
    g.fill(b & (y < 0.42) & (z >= 0.34) & ((j + k) % 4 == 0), col="1F9AA0")
    # cheek bands
    for z0, sl in ((0.0, 0.25), (-0.16, 0.10)):
        g.fill(b & (np.abs(z - z0 - sl * (0.62 - y)) < 0.6 * g.h) & (y > 0.38) & (y < 0.90), col="FF80C0")


def moray(g):
    b = g.pick(r"^Spine1_\d(__|_mark)")
    x, y, z = g.centres()
    i, j, k = cells(g)
    m = g.pick("_mark")
    g.fill(m, col="6A9438")
    s = b & g.skin()
    g.fill(s & (((j + 3 * ((k // 3) % 2)) % 6) < 2) & (k % 3 != 0), col="E2EA84")
    h = g.pick("^Head__c689238") & g.skin() & (y < 0.0)
    g.fill(h & (((j + 3 * ((k // 3) % 2)) % 6) < 2) & (k % 3 != 0), col="E2EA84")


def trigger(g):
    b = body_of(g)
    x, y, z = g.centres()
    i, j, k = cells(g)
    d = g.pick(r"^(Head|Spine\d_\d)__c(3A3A50|626486)")
    g.fill(d, col="34344E")
    q = d & (y < 0.20)
    g.fill(q & (((j + k) % 5 == 0) | ((j - k) % 5 == 0)), col="565682")
    g.fill(q & ((j + k) % 5 == 0) & ((j - k) % 5 == 0), col="40D0FF")
    # a blue band from the eye to the fin, and a blue rim under it
    g.fill(b & (np.abs(z - 0.02 - 0.55 * (y - 0.62)) < 0.7 * g.h) & (y > 0.16) & (y < 0.62) & (z < 0.05), col="40D0FF")


def boxfish(g):
    x, y, z = g.centres()
    i, j, k = cells(g)
    b = g.pick(r"^Head(__|_spots)")
    old = g.pick("^Head_spots")
    g.fill(old & (np.abs(x) < 0.72) & (z > -0.35), col="3454BC")
    s = b & g.skin() & (z > -0.30)
    side = s & (np.abs(x) > 0.42) & (z < 0.52)
    top = s & ~side & (z > 0.3)
    dot = (((j + 3 * ((k // 4) % 2)) % 6) < 2) & (k % 4 < 2)
    g.fill(side & dot & (y < 0.50), col="FFFFFF", flat=True)
    dot = (((np.abs(i) + 3 * ((j // 4) % 2)) % 6) < 2) & (j % 4 < 2)
    g.fill(top & dot, col="FFFFFF", flat=True)


def aurora(g):
    w = g.pick("^Fin_dorsal")
    y, z = g.centres()[1:]
    g.fill(w, mat=0)
    g.gradient(w, 2, ["B45CFF", "6C8CFF", "3CD8E8", "5AFFBE"])
    j, k = cells(g)[1:]
    g.fill(w & ((j + k) % 4 == 0), col="B8F4FF")
    back = w & (np.cumsum(w, 1) <= 2) & (y < -0.5)
    g.fill(back, col="7CFFD0", mat=1, flat=True)
    # ribbons of light across the body instead of loose glowing bits
    b = g.pick("^SpineV1_") & ~g.pick("belly")
    g.fill(g.pick("^SpineV1_.*_glow"), mat=0, col="7C54F0")
    band = np.sin(z * 9 + y * 4)
    g.fill(b & (band > 0.72), col="8CFFD8")
    g.fill(b & (band > 0.35) & (band <= 0.72) & (z > -0.4), col="3CD8C8")


def pulsar(g):
    x, y, z = g.centres()
    i, j, k = cells(g)
    for q in ("halo", "beam"):
        g.clear(g.pick(q))
    m = g.pick("^Head_(glass|star|pulse|gland)")
    m = nd.binary_fill_holes(m | (g.pick("^Head") & (y < 0.3)))
    g.fill(m, "Head_mantle", "34187C", mat=0)
    r = np.hypot(x, z)
    g.gradient(m, 1, ["7A46E0", "4A249C", "34187C", "2A1460"])
    # pulses: rings, close together at the back, wide apart in front
    for n, (yy, w) in enumerate(((0.14, 1.3), (-0.28, 1.0), (-0.68, 1.0), (-1.08, 1.0))):
        ring = m & g.skin() & (np.abs(y - yy) < w * g.h * 0.55)
        g.fill(ring, col="60F0FF", mat=1, flat=True)
        g.fill(m & g.skin() & (np.abs(y - yy - (w + 1.0) * g.h * 0.55 - 0.2 * g.h) < 0.55 * g.h) & ~ring, col="6C4CE0")
    st = m & g.skin() & ~(g.mat == 1) & ((np.abs(i) * 5 + j * 3 + k * 7) % 29 == 0)
    g.fill(st, col="FFFFFF", flat=True)
    a = g.pick("^Arm")
    g.fill(a & (j % 4 == 0), col="A884FF")
    g.fill(g.pick("^Arm._1") & (y > 1.62), col="60F0FF")
    g.fill(g.pick("^Fin_rear"), col="7A46E0")


HEART = [".XX.XX.", "XWXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X..."]


def stamp(g, art, y, z, cols, mat=None):
    """a small picture on both flat sides, its middle at (y, z); cols = { letter: colour }"""
    i, j, k = cells(g)
    s = g.id > 0
    jy, kz = int(g.at(0, y, 0)[1]), int(g.at(0, 0, z)[2])
    side = ((np.cumsum(s[::-1], 0)[::-1] == 1) & (i > 0) | (np.cumsum(s, 0) == 1) & (i < 0)) & s
    for r_, row in enumerate(art):
        for c_, ch in enumerate(row):
            if ch in cols:
                g.fill(side & (j == jy + len(row) // 2 - c_) & (k == kz + len(art) // 2 - r_), col=cols[ch], mat=(mat or {}).get(ch, 0), flat=True)


def pixel_squid(g):
    """a squid out of blocks (every block 2 x 2 x 2 pixels) that falls apart into pixels at the back"""
    i, j, k = cells(g)
    j0, k0 = int(g.at(0, 0, 0)[1]), int(g.at(0, 0, 0)[2])
    bx, by, bz = (np.abs(i) + 1) // 2, (j - j0) // 2, np.floor_divide(k - k0, 2)
    bz2 = np.where(bz >= 0, bz + 1, -bz)  # 1, 2, 3 up and down alike
    hsh = (bx * 7 + by * 13 + bz * 5 + (bx * by) % 3 * 4) % 16
    # how thick the mantle is at each block along the body
    w = {1: 3, 0: 4, -1: 4, -2: 4, -3: 4, -4: 4, -5: 3, -6: 3, -7: 2, -8: 2, -9: 1, -10: 1}
    W = np.vectorize(lambda q: w.get(int(q), 0))(by)
    m = (bx <= W - 1) & (bz2 <= np.minimum(W, 4)) & (W > 0)
    m &= ~((bx == W - 1) & (bz2 == W) & (W > 2))
    g.fill(m, "Head_mantle", "2CD86C")
    t = np.clip((-by) / 10, 0, 1)
    g.fill(m & (hsh % 5 == 0), col="1EA854")
    g.fill(m & (hsh % 7 == 3), col="6CFF9C")
    g.fill(m & (bz2 == np.minimum(W, 4)) & (bz < 0), col="17804A")
    g.fill(m & (by == 1), col="17804A")
    # arrow fins at the back, the outer blocks come loose
    F = np.vectorize(lambda q: {-4: 5, -5: 6, -6: 7, -7: 7, -8: 5, -9: 3}.get(int(q), 0))(by)
    f = (bx <= F) & (F > 0) & (bz == 0) & (g.id == 0)
    f &= ~((bx + by) % 2 == 0) | (bx < F - 1)
    g.fill(f, "Head_fin", "22242C")
    g.fill(f & (bx >= F - 1), col="FF40FF")
    tail = ((by == -11) & (bx == 0) & (bz2 == 1)) | ((by == -12) & (bx == 0) & (bz == 0))
    g.fill(tail & (g.id == 0), "Head_mantle", "FF40FF")
    # dark head with a glass front
    h = (by >= 2) & (by <= 5) & (bx <= 3) & (bz2 <= 3) & ~((bx == 3) & (bz2 == 3))
    g.fill(h, "Head", "22242C")
    g.fill(h & (bz2 == 3) & (bz > 0), col="3C4052")
    g.fill(h & (by == 5) & (hsh % 3 == 0), col="3C4052")
    # eight arms: chains of blocks, dark and green in turn, pink ends
    arms = [(1, 0, 1, 8), (2, -1, 1, 6), (2, 1, -2, 7), (0, 1, -2, 5)]
    n = 0
    for (cx, dx, cz, ln) in arms:
        for sx in (1, -1):
            n += 1
            if cx == 0 and sx < 0:
                n -= 1
                continue
            bs = np.where(i * sx >= 0, bx, -bx) if cx else bx * 0 + np.where(bx == 0, 0, 99)
            for q in range(ln):
                step = (q + 1) // 3
                ox = cx + (step if dx > 0 else (step % 2) * dx if cx else 0)
                oz = cz + (step if cz > 0 else -step + (1 if step > 1 else 0))
                c = (bs == ox) & (by == 6 + q) & (bz == oz)
                if q and q % 3 == 2:
                    st = (q) // 3
                    ox0 = cx + (st if dx > 0 else (st % 2) * dx if cx else 0)
                    oz0 = cz + (st if cz > 0 else -st + (1 if st > 1 else 0))
                    c |= (by == 6 + q) & (bs >= min(ox, ox0)) & (bs <= max(ox, ox0)) & (bz >= min(oz, oz0)) & (bz <= max(oz, oz0))
                g.fill(c, f"Arm{n}_{0 if q < ln // 2 else 1}", "FF40FF" if q == ln - 1 else "2CD86C" if q % 2 else "3C4052")
    stamp(g, HEART, -0.17, 0.12, {"X": "FF40FF", "W": "FFFFFF"}, {"X": 1})


def marsh(g):
    x, y, z = g.centres()
    i, j, k = cells(g)
    p = g.pick("^Head_(puff|toast|puffb)")
    g.fill(p, col="FFFDFA")
    pts = [(0, 0.55), (0, 0.0), (0, -0.55), (0.52, 0.32), (-0.52, 0.32), (0.52, -0.28), (-0.52, -0.28), (0.36, -0.86), (-0.36, -0.86), (0.36, 0.86), (-0.36, 0.86)]
    d = np.sort(np.stack([np.hypot(x - a, y - b) for a, b in pts]), axis=0)
    t = p & (z > 0.45)
    g.fill(p & (d[1] - d[0] < 1.0 * g.h), col="FFC4DC")
    g.fill(t & (d[0] < 0.21), col="F0C890")
    g.fill(t & (d[0] < 0.12), col="C88C4C")
    f = g.pick("^Flip")
    g.fill(f, col="FFC2D6")
    g.fill(f & g.skin() & ((i + j) % 5 == 0) & ((i - j) % 5 == 0), col="FFFFFF")
    g.fill(edge2(g, f) & f, col="FF9CC0")


def marsh_last(g):
    pix_eye(g, (0.36, 1.68, 0.36), 0.22, iris="A8603C")
    i, j, k = cells(g)
    a = g.at(0, 1.44, 0.14)
    s = g.skin() & g.pick("^(Head|Neck)") & (np.abs(i) > 2)
    g.fill(s & (np.abs(j - a[1]) <= 1) & (np.abs(k - a[2]) < 1), col="FF7CAC", flat=True)


def betta(g):
    glow = g.mat == 1
    f = glow & ~g.pick("^(Head|Crown)")
    g.fill(f, mat=0, col="18D08C")
    s = g.id > 0
    lone = sum((~np.roll(s, d, k)).astype(int) for k in (1, 2) for d in (1, -1))
    g.fill(f & (lone >= 2), mat=1, col="50FFB0", flat=True)


def ufo_shape(p):
    return {k: v for k, v in no_eyes(p).items() if not k.startswith(("Head_dome", "Head_shine"))}


def ufo(g):
    x, y, z = g.centres()
    # the flounder looks out of the top of its own saucer, under a glass roof
    d = g.ball((0, -0.02, 0.16), (0.50, 0.52, 0.60), "Head_face", "FF9A4C", over=False)
    g.fill(d & (z < 0.40), col="FFC07A")
    spots(g, d, [(-0.34, 0.50), (-0.12, 0.62), (-0.40, 0.28)], 0.07, "FFD65A")
    q = ((x / 0.66) ** 2 + ((y + 0.02) / 0.68) ** 2 + ((z - 0.14) / 0.78) ** 2)
    roof = (q <= 1) & (z > 0.56) & (g.id == 0)
    g.glass["Head"] = 45
    g.fill(roof, "Head_dome", "A8F0FF", mat=2)
    i, j, k = cells(g)
    g.fill(roof & (np.abs(z - 0.56) < 1.1 * g.h), "Head_dome", "FFCE3C", mat=0)
    g.fill(g.pick("^Head_light"), flat=True)
    b = (g.mat == 2) & (z < -0.05)
    g.fill(b, col="82FF1E", flat=True)
    g.fill(b & (k // 2 % 2 == 0), col="C8FF7C")


def ufo_last(g):
    pix_eye(g, (0.34, 0.46, 0.46), 0.20, "y", "FF32B4", size=6)


def laser(g):
    x, y, z = g.centres()
    i, j, k = cells(g)
    b = g.pick(r"^(Head|Spine1_\d)__cEEF2FC")
    g.fill(b, col="E8ECF6")
    g.fill(b & (z > 0.30), col="C4CCE0")
    for a in (0.12, -0.28, -0.62):  # panel lines
        g.fill(b & (np.abs(y - a) < 0.55 * g.h), col="8A94B4")
    g.fill(g.pick("^Head_gillglow|_glow") & (y > -5), flat=True)


def lefty(g):
    """copy the side x < 0 over the other side"""
    g.id, g.col, g.tone, g.mat, g.flat = [a.copy() for a in (g.id, g.col, g.tone, g.mat, g.flat)]
    mid = int(g.at(0, 0, 0)[0])
    for i in range(1, min(mid + 1, g.shape[0] - mid)):
        for a in (g.id, g.col, g.tone, g.mat, g.flat):
            a[mid + i] = a[mid - i]


def ammonite(g):
    """the curl in the middle of the shell in the same two colours as the rest (it had six)"""
    for rx, col in (("^Head_shellb0", "FFE0A0"), ("^Head_shellb1", "C2481E"), ("^Head_shellc0", "FFF4D8"), ("^Head_shellc1", "E87A34")):
        g.fill(g.pick(rx), col=col)


def blorp(g):
    x, y, z = g.centres()
    b = g.pick(r"^Head__cD642FA")
    g.clear(b & (z > 0.80))
    g.fill(b | g.pick("cD642FA"), col="B45AFF")
    g.clear(b & (z > 0.45) & ((x / 0.82) ** 2 + ((y + 0.02) / 0.76) ** 2 + ((z - 0.16) / 0.74) ** 2 > 1) & (np.abs(x) > 0.2))
    g.ball((0, -0.02, 0.16), (0.80, 0.72, 0.72), "Head", "B45AFF", over=False)


TWEAKS = {
    "Octopus": {"blank": ("front", (-1.45, -1.3, -0.35), (1.45, 1.3, 1.55)), "paint": octopus, "last": lambda g: pix_eye(g, (0.29, 0.44, 0.64), 0.21, "y", "FFC43C"), "tones": {"grain": 0.5, "scales": 0}},
    "Blue-Ringed Octopus": {"blank": ("front", (-1.45, -1.3, -0.35), (1.45, 1.3, 1.55)), "paint": blue_ringed, "last": lambda g: pix_eye(g, (0.29, 0.44, 0.64), 0.21, "y", "3FA0FF"), "tones": {"grain": 0.4, "scales": 0}},
    "Mimic Octopus": {"blank": ("front", (-1.45, -1.3, -0.35), (1.45, 1.3, 1.5)), "paint": mimic, "last": lambda g: pix_eye(g, (0.29, 0.44, 0.64), 0.21, "y", "FFB43C"), "tones": {"grain": 0.4, "scales": 0}},
    "Lionfish": {"blank": ("side", (-1.0, -1.5, -0.95), (1.0, 1.1, 1.25)), "paint": lionfish, "last": lambda g: pix_eye(g, (0.25, 0.66, 0.10), 0.17, iris="FFB92E", line="7E1616"), "tones": {"grain": 0.3, "scales": 0, "rays": 0.4}},
    "Cosmic Lionfish": {"blank": ("side", (-1.0, -1.5, -0.95), (1.0, 1.1, 1.25)), "paint": cosmic_lion, "last": lambda g: pix_eye(g, (0.25, 0.66, 0.10), 0.17, iris="5CE0FF", line="FF86F4"), "tones": {"grain": 0.3, "scales": 0, "rays": 0.4}},
    "Swordfish": {"blank": ("side", (-0.8, -2.02, -0.9), (0.8, 2.15, 1.1)), "paint": swordfish, "res": 56, "last": lambda g: pix_eye(g, (0.27, 0.74, 0.05), 0.20, iris="4FB0FF", line="142A6A")},
    "Barracuda": {"blank": ("side", (-0.7, -2.0, -0.65), (0.7, 1.6, 0.65)), "paint": barracuda, "res": 54, "last": lambda g: pix_eye(g, (0.24, 0.70, 0.06), 0.19, iris="FFD040", line="24364C", lid=1, brow=1, up=1)},
    "Jellyfish": {"blank": ("front", (-0.95, -0.95, -1.85), (0.95, 0.95, 0.95)), "paint": jellyfish, "last": lambda g: pix_eye(g, (0.33, 0.72, 0.40), 0.20, "y", "8A3CF0"), "tones": {"grain": 0.3, "scales": 0, "dither": 0.5}},
    "Gumdrop Jelly": {"blank": ("front", (-1.0, -1.0, -0.95), (1.0, 1.0, 1.35)), "paint": gumdrop, "last": lambda g: pix_eye(g, (0.30, 0.66, 0.50), 0.19, "y", "3CBEA0"), "tones": {"grain": 0.2, "scales": 0, "dither": 0.5}},
    "Thundercloud Jelly": {"blank": ("front", (-1.25, -0.9, -1.45), (1.25, 0.9, 1.3)), "paint": thundercloud, "last": lambda g: pix_eye(g, (0.30, 0.60, 0.40), 0.20, "y", "FFC400", lid=1, lidcol="181834", brow=1), "tones": {"grain": 0.3, "scales": 0, "dither": 0.5, "glow": 0}},
    "Stingray": {"blank": ("top", (-1.36, -2.3, -0.2), (1.36, 1.05, 0.55)), "paint": stingray, "last": lambda g: EY.top_eyes(g, (0.33, 0.62, 0.27), 0.165, "FFC43C", line="84694E"), "tones": {"grain": 0.5, "scales": 0}},
    "Comet Ray": {"blank": ("top", (-1.4, -2.3, -0.2), (1.4, 1.3, 0.5)), "paint": comet_ray, "last": lambda g: EY.top_eyes(g, (0.37, 0.86, 0.23), 0.175, "3CA0FF", line="2E4AA8"), "tones": {"grain": 0.3, "scales": 0}},
    "Paper Crane Ray": {"blank": ("top", (-1.7, -1.8, -0.35), (1.7, 1.9, 1.25)), "paint": paper_crane, "last": lambda g: pix_eye(g, (0.2, 1.28, 0.93), 0.13, iris="3A3444", size=4), "tones": {"grain": 0}},
    "Gravity Eel": {"blank": ("side", (-0.7, -2.0, -0.98), (0.7, 1.75, 1.15)), "paint": gravity_eel, "last": lambda g: pix_eye(g, (0.27, 1.26, 0.70), 0.20, iris="B878FF", line="A060FF"), "tones": {"grain": 0.3, "scales": 0}},
    "Sea Turtle": {"shape": sea_turtle_shape, "pad": 2, "paint": sea_turtle, "eye": False, "last": lambda g: pix_eye(g, (0.30, 1.62, 0.26), 0.21, iris="A86A34"), "tones": {"grain": 0.4, "scales": 0}},
    "Marshmallow Turtle": {"shape": no_eyes, "paint": marsh, "eye": False, "last": marsh_last, "tones": {"grain": 0.3, "scales": 0}},
    "Cuttlefish": {"shape": no_eyes, "paint": cuttle, "eye": False, "last": lambda g: pix_eye(g, (0.36, 0.76, 0.06), 0.19, iris="FFC83C"), "tones": {"grain": 0.3, "scales": 0}},
    "Parrotfish": {"shape": no_eyes, "paint": parrot, "eye": False, "last": lambda g: pix_eye(g, (0.24, 0.66, 0.16), 0.15, iris="FFB03C", line="1A6A80"), "tones": {"grain": 0.3, "scales": 0}},
    "Moray Eel": {"shape": no_eyes, "paint": moray, "eye": False, "last": lambda g: pix_eye(g, (0.40, 0.38, 0.88), 0.27, iris="FFC428", line="344E1A"), "tones": {"grain": 0.4, "scales": 0}},
    "Triggerfish": {"shape": no_eyes, "paint": trigger, "eye": False, "last": lambda g: pix_eye(g, (0.17, 0.42, 0.24), 0.155, iris="FF9632", line="40D0FF"), "tones": {"grain": 0.2, "scales": 0}},
    "Spotted Boxfish": {"shape": no_eyes, "paint": boxfish, "eye": False, "last": lambda g: pix_eye(g, (0.55, 0.72, 0.14), 0.24, iris="FFB820", line="20347C"), "tones": {"grain": 0.3, "scales": 0}},
    "Pulsar Squid": {"shape": no_eyes, "paint": pulsar, "eye": False, "last": lambda g: pix_eye(g, (0.42, 0.62, 0.04), 0.21, iris="3CD0FF", size=6), "tones": {"grain": 0.3, "scales": 0, "glow": 0}},
    "Pixel Squid": {"blank": ("side", (-1.0, -1.55, -0.75), (1.0, 1.75, 0.75)), "paint": pixel_squid, "last": lambda g: stamp(g, ["WWWWWW", "WLLPMW", "WLLPMW", "WPPPMW", "WMMMMW", "WWWWWW"], 0.52, 0.03, {"W": "FFFFFF", "P": "101018", "M": "FF40FF", "L": "FFFFFF"}, None), "tones": {"grain": 0, "scales": 0, "dither": 0.3}},
    "Baby Ammonite": {"shape": no_eyes, "paint": ammonite, "eye": False, "last": lambda g: pix_eye(g, (0.34, 0.74, -0.06), 0.20, iris="FF961E"), "tones": {"grain": 0.4, "scales": 0}},
    "Centurion Crab": {"shape": no_eyes, "eye": False, "last": lambda g: pix_eye(g, (0.27, 0.62, 0.10), 0.22, "y", "FFB01E"), "tones": {"grain": 0, "scales": 0, "dither": 0.2}},
    "Blorp": {"res": 38, "shape": no_eyes, "paint": blorp, "eye": False, "last": lambda g: pix_eye(g, (0.34, 0.62, 0.50), 0.26, "y", "2CD0A0"), "tones": {"grain": 0.2, "scales": 0, "dither": 0.4}},
}
