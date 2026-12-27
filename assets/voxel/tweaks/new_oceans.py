"""Ten new fish of the oceans (worlds 1, 2 and 3), sculpted from an empty grid. 1 unit = 1 voxel, nose at +y, z up;
`both` copies the side x > 0 to the other side, `small` brings the finished fish to the usual size."""
import math
import re

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

Y, Z, X = (0, 1, 0), (0, 0, 1), (1, 0, 0)


# ------------------------------------------------------------------------------------------------ drawing tools
def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float) if isinstance(s, str) else np.asarray(s, float)


def mix(a, b, t):
    return hx(a) * (1 - t) + hx(b) * t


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


def socket(g, y, z, r, col, x0=1.0):
    """a darker ring where the eye will sit, so that it stands out from the head"""
    x, yy, zz = g.centres()
    g.fill(outer(g) & g.pick("^(Head|Spine|Snout)") & ((np.abs(yy - y) ** 2.5 + np.abs(zz - z) ** 2.5) ** 0.4 <= r + 1.45), col=col)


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


def tidy(g, least=6):
    """takes loose crumbs away"""
    lab, k = nd.label(g.id > 0, np.ones((3, 3, 3)))
    if k > 1:
        n = nd.sum(np.ones(g.shape), lab, range(1, k + 1))
        for i, s in enumerate(n):
            if s < least:
                g.clear(lab == i + 1)


def small(g, to=5.0):
    """back to the size of the other fish (a few units)"""
    ids = np.argwhere(g.id > 0)
    k = to / ((np.ptp(ids, 0).max() + 1) * g.h)
    g.h, g.lo = g.h * k, g.lo * k


def hand(view, lo, hi, paint, eye=None, last=None, res=None, **kw):
    """a fish made by hand, in cells"""
    ext = max(b - a for a, b in zip(lo, hi))

    def end(g):
        if last:
            last(g)
        tidy(g)
        small(g)
    return {"blank": (view, lo, hi), "res": res or ext, "paint": paint, "eye": eye, "last": end, **kw}


def globe(g, c, r, d, iris, white="FFFFFF", pupil="101018", piece="Eye", rim=None, wide=1.0):
    """a round eyeball that looks along d and can be read from every side; both sides"""
    x, y, z = g.centres()
    d = np.asarray(d, float) / np.linalg.norm(d)
    q = np.stack([x - c[0], y - c[1], z - c[2]], -1)
    n = np.linalg.norm(q, axis=-1)
    m = n <= r
    if rim is not None:
        g.fill((n <= r + 1.1) & (g.id == 0) & (q @ d < 0.15 * r), "Head_lid", rim)
    ca = (q @ d) / np.maximum(n, 1e-6)
    skin = m & ~nd.binary_erosion(m)
    g.fill(m, piece, white, flat=True, mat=0)
    g.fill(skin & (ca > 1 - 0.42 * wide), col=iris)
    g.fill(skin & (ca > 1 - 0.17 * wide), col=pupil)
    up = np.array([0.25, 0.35, 0.9])
    h = d + up * 0.62
    h /= np.linalg.norm(h)
    k = np.where(skin, q @ h / np.maximum(n, 1e-6), -9)
    b = np.unravel_index(np.argmax(k), k.shape)
    g.col[b] = (255, 255, 255)
    return m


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


def rope(g, pts, r, piece, col=None, over=True, wide=1.0, n=260, bent=True, **kw):
    """a tube along a round line through the points; r = radii from its start to its end; wide = how much wider in x.
    Returns mask, t = 0 .. 1 along it, s = -1 .. 1 across it in the y-z plane (+ = on the left when you walk along it)"""
    p = smooth(pts, 14) if bent else np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    u = np.linspace(0, d[-1], n)
    p = np.stack([np.interp(u, d, p[:, k]) for k in range(3)], 1)
    r = np.atleast_1d(np.asarray(r, float))
    rr = np.maximum(np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r) if len(r) > 1 else np.full(n, r[0]), 0.55 * g.h)
    tn = np.gradient(p, axis=0)
    nn = np.stack([np.zeros(n), -tn[:, 2], tn[:, 1]], 1)
    nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
    w = np.array([1 / wide, 1, 1])
    q = np.stack(g.centres(), -1)
    far = rr.max() + 1
    box = ((q >= p.min(0) - far * np.array([wide, 1, 1])) & (q <= p.max(0) + far * np.array([wide, 1, 1]))).all(-1)
    c = q[box]
    k = min(12, n)
    dist, i = cKDTree(p * w).query(c * w, k=k)
    best = np.argmin(dist / rr[i], 1)
    a = np.arange(len(c))
    dist, i = dist[a, best], i[a, best]
    ok = dist <= rr[i]
    ids = tuple(np.argwhere(box)[ok].T)
    m, t, s = np.zeros(g.shape, bool), np.zeros(g.shape), np.zeros(g.shape)
    m[ids], t[ids], s[ids] = True, i[ok] / (n - 1), ((c[ok] - p[i[ok]]) * nn[i[ok]]).sum(1) / rr[i[ok]]
    if not over:
        m &= g.id == 0
    g.fill(m, piece, col, **kw)
    return m, t, s


def art(g, rows, cols, at, face="side", lift=0, piece=None, pick=None, flat=True):
    """pixel art on the outside, one letter = one voxel, "." = leave. side: at = (y, z) of its first letter, letters run from
    the nose to the tail, on the side x > 0. front: at = (x, z) of the middle of the top row, left letter = +x. top: at = (x, y)"""
    solid = g.id > 0 if pick is None else g.pick(pick)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch not in cols:
                continue
            mid = (len(row) - 1) / 2
            if face == "side":
                _, j, k = g.at(0, at[0] - c * g.h, at[1] - r * g.h)
                ln, ax = [None, j, k], 0
            elif face == "front":
                i, _, k = g.at(at[0] + (mid - c) * g.h, 0, at[1] - r * g.h)
                ln, ax = [i, None, k], 1
            else:
                i, j, _ = g.at(at[0] + (mid - c) * g.h, at[1] - r * g.h, 0)
                ln, ax = [i, j, None], 2
            if any(v is not None and not 0 <= v < s for v, s in zip(ln, g.shape)):
                continue
            idx = tuple(slice(None) if v is None else v for v in ln)
            on = np.nonzero(solid[idx])[0]
            if not len(on):
                continue
            for up in range(lift + 1):
                ln[ax] = on.max() + up
                u = tuple(ln)
                if up or piece:
                    ln[ax] = on.max()
                    g.id[u] = g.piece(piece) if piece else g.id[tuple(ln)]
                g.col[u], g.flat[u], g.mat[u] = hx(cols[ch]), flat, 0


def eye2(x, y, z, r, way=(1, 0, 0), **kw):
    """two pixel eyes; r in voxels: 2.9, 3.4, 3.9, 4.6"""
    a = [((s * x, y, z), r, (s * way[0], way[1], way[2])) for s in (1, -1)]
    return {"at": a, "size": 1.0, "min": r, "max": r, "white": "FFFFFF", "bulge": 4, **kw}


def swap(word, n):
    """names of the limbs on the other side: Arm1_ .. Arm<n>_ get their twins <n+1> .. <2n>"""
    return tuple((f"{word}{i}_", f"{word}{i + n}_") for i in range(1, n + 1))


def steps(g, n=2):
    """z in steps of n voxels: a cape or a skirt in steps needs far fewer triangles"""
    k = np.arange(g.shape[2])
    return (g.lo[2] + ((k // n) * n + n / 2) * g.h)[None, None, :] + np.zeros(g.shape)


SOFT = {"scales": 0, "grain": 0.25, "grain1": 0.3, "dither": 0.3, "rays": 0}
CLEAN = {"scales": 0, "grain": 0, "dither": 0, "rays": 0}


# ------------------------------------------------------------------------------------------------ Moo-Moon Cowfish
def cowfish(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    NIGHT, STAR = "3F2F86", "FFF3A8"
    m, v = loft(g, [(-13, 0.4, 2.6, 3, 3), (-10, 0.2, 7.0, 7, 7), (-5, 0, 9.0, 9, 9), (4, 0, 9.4, 9.4, 9.4), (9.5, -0.2, 8.8, 8.8, 9), (12.6, -0.6, 7, 6.8, 8)], "Head", "FFFFFF", p=4)
    g.fill(m & (v < -0.55), col="DCD8F2")
    # patches of night sky with stars in them
    s = m & g.skin()
    for c, r in [((9, -5.4, 4.8), 4.6), ((8, -9, 1.6), 3.6), ((0, -2.4, 10), 4.4), ((3.4, -5.4, 9.4), 3.6), ((9.4, 1.6, -6), 4.2), ((9.4, -2.2, -8), 3.0), ((9, 8.8, 3.6), 7.2)]:
        w = 0.7 * np.sin(y * 1.3 + z * 0.9 + x)
        g.fill(s & (np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) < r + w), col=NIGHT)
    night = s & (g.col == hx(NIGHT)).all(-1)
    g.fill(night & nd.binary_dilation(s & ~night, np.ones((3, 3, 3))), col="2A1E62")
    cut(g, m, [1, -6])
    # soft muzzle
    mz, w = loft(g, [(9, -4, 5.6, 4.0, 4.4), (12.6, -4.2, 7.2, 4.6, 4.6), (16.2, -4.4, 6.8, 4.2, 4.2), (18.6, -4.6, 5, 2.8, 2.8)], "Head_muzzle", "FFB3CF", p=2.8)
    g.fill(mz & (w > 0.6), col="FFC9DE")
    g.fill(mz & (w < -0.45), col="F58FB6")
    # collar and golden bell
    t = y - (3.4 - 0.42 * z)
    col = m & g.skin() & (np.abs(t) < 1.1)
    g.fill(col, col="F0476E")
    g.fill(np.roll(col, -1, 2) & (g.id == 0) & (z < -8), "Head_collar", "F0476E")
    bl = (np.hypot(x, y - 8.2) < np.interp(z, [-15.4, -13.4, -11, -9.6], [4.0, 3.4, 3.0, 1.8])) & (z > -15.4) & (z < -9)
    g.fill(bl, "Head_bell", "FFC21E")
    g.fill(bl & (z < -14.2), col="FFE680")
    g.fill(bl & (z > -11), col="FFE680")
    g.ball((0, 8.2, -16), 1.4, "Head_bell", "7A4A18")
    # horns, ears and the moon between them
    rope(g, [(4.6, 6.6, 8), (8.2, 7, 10.6), (9.6, 7.6, 14), (8.6, 8.4, 17)], [2.3, 2.1, 1.5, 0.7], "Horn", "FFF0CC")
    g.fill(g.pick("^Horn") & (z > 14.2), col="7A56B8")
    fin(g, (8.4, 4.2, 6.6), (1, -0.25, -0.12), (0, 1, 0.25), [(-1, 1.4), (2.6, 3.2), (6, 2.4), (8.4, -0.4), (5.4, -2.6), (2, -2.4), (-1, -1.4)], "Head_ear", "FFB3CF", thick=2, rim="FFFFFF")
    a, b = y - 6.4, z - 14.9
    moon = (np.hypot(a, b) < 6.3) & (np.hypot(a - 3.0, b - 1.6) > 4.7)
    moon &= ax < 0.6 + 2.6 * np.clip(1 - np.hypot(a + 2.4, b + 1.2) / 7.4, 0, 1)
    g.fill(moon & (g.id == 0), "Head_moon", "FFE352", mat=1, flat=True)
    # tail: a cow's tail with a tuft, but it swims
    rope(g, [(0, -11.6, 0.6), (0, -16, 0.4), (0, -20, 3), (0, -22.4, 7)], [2.9, 2.1, 1.5, 1.4], "Spine1_2", "FFFFFF")
    upfin(g, -22, 6, [(2, 0.6), (1.6, 5), (-0.6, 10), (-2.4, 11), (-3, 8.4), (-5.4, 9), (-5.6, 5.4), (-7.6, 4), (-5.6, 0.6), (-3, -1.4)], "Spine1_2_tail", NIGHT, thick=3, rim="7A56B8", rays=5, raycol="2A1E62")
    # small fins
    upfin(g, -7, 9, [(3, -1), (1.4, 3), (-2, 4.4), (-4.4, 3), (-4, -1)], "Spine1_1_dorsal", "FFB3CF", thick=2, rim="FFE0EC")
    fin(g, (8.6, -2.6, -4.6), (0.55, -0.8, -0.35), Z, [(-1, 1.4), (2.6, 2.6), (6.4, 2.2), (8, 0.4), (5.4, -1.8), (2.6, -2.2), (-1, -1.4)], "Fin_pectoral_L", "FFB3CF", rim="FFE0EC", thick=2)
    both(g)
    for a, b, k in [(-5.4, 6, 1), (-8.4, 2.4, 0), (-3.4, 3, 0), (2.4, -5.4, 0), (-1.4, -7.4, 0)]:
        for sg in (1, -1):
            for da, db in [(0, 0)] + [(1, 0), (-1, 0), (0, 1), (0, -1)] * k:
                _, j, q = g.at(0, a + da, b + db)
                on = np.nonzero(g.id[:, j, q])[0]
                if len(on):
                    i = on.max() if sg > 0 else on.min()
                    g.col[i, j, q], g.flat[i, j, q] = hx(STAR), True


def cowfish_face(g):
    both_art = [(["dd", "dd"], {"d": "C2487E"}, (3.0, -2.6))]
    for rows, cols, at in both_art:
        for sg in (1, -1):
            art(g, rows, cols, (sg * at[0], at[1]), "front", pick="_muzzle")
    x, y, z = g.centres()
    zz = -6.6 + 0.018 * x * x + np.maximum(0, 16 - y) * 0.32
    g.fill(g.skin() & g.pick("_muzzle") & (y > 11.4) & (np.abs(z - zz) < 0.55), col="A83A6C", flat=True)


# ------------------------------------------------------------------------------------------------ Spyglass Squid
def spyglass(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    R = np.hypot(x, z)
    an = np.arctan2(z, ax)
    BR, LT, DK, LE = "D2953C", "F2C468", "9C6224", "7A3F26"

    def pipe(y0, y1, r, piece):
        m = (R <= r) & (y >= y0) & (y < y1)
        g.fill(m, piece, BR)
        g.fill(m & (z / r > 0.55), col=LT)
        g.fill(m & (z / r < -0.5), col=DK)
        return m

    def hoop(y0, y1, r, piece, col="FFD36A"):
        m = (R <= r) & (y >= y0) & (y < y1)
        g.fill(m, piece, col)
        g.fill(m & (z / r < -0.4), col="C88A34")
        g.fill(m & (z / r > 0.7), col="FFF0B8")

    pipe(1, 16, 9.2, "Head")
    pipe(-9, 1, 7.2, "Spine1_0")
    pipe(-19, -9, 5.4, "Spine1_1")
    pipe(-28, -19, 3.7, "Spine1_2")
    for a, r, p in [(0, 10.2, "Head"), (-10, 8.2, "Spine1_0"), (-20, 6.4, "Spine1_1")]:
        hoop(a, a + 2, r, p + "_hoop")
    hoop(-30, -27, 4.9, "Spine1_2_hoop")
    g.clear((R < 2.6) & (y < -28.6))
    g.fill((R < 2.8) & (y < -27.6) & (y > -29), col="2A2A55")
    # leather with stitches
    for a, b, r, p in [(3.4, 7.4, 9.8, "Head"), (-17, -13.6, 6.0, "Spine1_1")]:
        m = (R <= r) & (y >= a) & (y < b)
        g.fill(m, p + "_band", LE)
        g.fill(m & (z / r < -0.4), col="5E2C1C")
        g.fill(m & (np.abs(y - (a + b) / 2) < 0.6) & g.skin() & (np.floor(an * r / 2) % 2 == 0), col="E8B070")
    # engraved stars: a compass rose and a small constellation
    E_ = {"d": "7E4A18", "w": "FFF6D0"}
    art(g, ["..d..", "..d..", "ddwdd", "..d..", "..d.."], E_, (13.2, 4.2), pick="^Head$")
    art(g, ["w.......", ".d....w.", "..d..d..", "...wd..."], E_, (-0.6, 3.6), pick="^Spine1_0$")
    art(g, ["..w", ".d.", "w.."], E_, (-10.4, 2.4), pick="^Spine1_1$")
    # the lens: one giant glass eye in a brass ring
    rim = (R <= 11.2) & (y >= 14) & (y < 19)
    g.fill(rim, "Head_ring", "FFC84E")
    g.fill(rim & (R > 10.2), col="E0A03C")
    g.fill(rim & (y >= 18), col="FFE088")
    g.fill(rim & (y < 15), col="A86C28")
    g.fill(rim & (y >= 18) & (R > 10.2), col="C88A34")
    g.clear((R < 8.9) & (y > 16))
    lens = (R < 8.9) & (y > 14) & (y < 16.4 + 2.4 * np.sqrt(np.clip(1 - (R / 9.4) ** 2, 0, 1)))
    g.fill(lens, "Eye", "FFFFFF", flat=True)
    g.fill(lens & (R > 7.6), col="BFEFFC")
    g.fill(lens & (R < 6.4), col="2E8FD8")
    g.fill(lens & (R < 5.5), col="58D2FA")
    ang = np.arctan2(x, z)
    g.fill(lens & (R < 5.5) & (z < -1), col="9AF0FF")
    g.fill(lens & (R < 3.7), col="141433")
    # focus wheel on top
    w = (np.hypot(y - 11, z - 10.4) < 2.7) & (ax < 1.6)
    g.fill(w, "Head_wheel", "FFD36A")
    g.fill(w & (np.floor(np.arctan2(y - 11, z - 10.4) * 3) % 2 == 0) & (np.hypot(y - 11, z - 10.4) > 1.8), col=DK)
    # arms: two curl up beside the eye, two reach forward, three stand like a tripod
    IN, DI, PA = "4A5CC4", "34408E", "B4C0FF"
    for i, (P, r) in enumerate([
        ([(7.4, 15.4, 6.4), (12, 16.4, 9.6), (15.4, 19.6, 13.6), (14.4, 23.4, 17.4), (11, 23, 18.6)], [2.2, 2.1, 1.9, 1.5, 0.9]),
        ([(9.4, 15.6, -1), (14, 16.6, -2.6), (18.6, 20, -3), (20.4, 24.4, -0.4), (17.8, 26.4, 2.6)], [2.3, 2.2, 1.9, 1.5, 0.9]),
        ([(6.4, 12, -6.6), (10, 13, -12), (12.6, 14.6, -17), (15, 18, -20.4), (17.6, 20.4, -19)], [2.8, 2.7, 2.3, 1.9, 1.1]),
        ([(0, 9, -8), (0, 5.6, -13), (0, 1.6, -18), (0, -3, -20.6), (0, -5.6, -18.8)], [2.8, 2.7, 2.3, 1.9, 1.1]),
    ]):
        m, t, s = rope(g, P, r, f"Arm{i + 1}_0", IN, over=False)
        g.fill(m & (t > 0.55), f"Arm{i + 1}_1")
        g.fill(m & (t > 0.86), col=PA)
        ring = t < 0.0
        g.fill(m & (z < -4) & (x < np.interp(t, [0, 1], [5, 13])) & (i == 2), col=DI)
        # pale suckers below
        under = m & ~np.roll(m, 1, 2) if i in (1,) else m & (s * (-1 if i == 3 else 1) > 0.55) if i != 0 else m & ~np.roll(m, 1, 0)
        if i != 3:
            g.fill(under & g.skin(), col="8494F0")
    # arrow fins at the thin end
    fin(g, (2, -21.4, 0), X, Y, [(0, 6.4), (5, 3.4), (9.4, -2), (10, -5), (6, -5.4), (0, -4.4)], "Spine1_2_fin", IN, thick=2, rim=PA, rays=5, raycol=DI)
    both(g, (("Arm1_", "Arm5_"), ("Arm2_", "Arm6_"), ("Arm3_", "Arm7_")))


def spyglass_eye(g):
    x, y, z = g.centres()
    e = g.pick("^Eye$") & g.skin()
    for c, r in [((-1.5, 2.1), 1.05 * g.h), ((2.4, -2.6), 0.52 * g.h)]:
        g.fill(e & (np.abs(x - c[0]) < r) & (np.abs(z - c[1]) < r) & (y > 15.6), col="FFFFFF", flat=True)


# ------------------------------------------------------------------------------------------------ Pop-Pop Turtle
POP = [("FF5262", "FF8A8E", "C22A48"), ("FF9436", "FFC07A", "CC6218"), ("FFD83C", "FFF08C", "D89C14"), ("56D368", "A0F0A0", "2A9648"), ("3F9CF8", "90CCFF", "2466C0"), ("9C6CF4", "CBB0FF", "6A3CC0")]


def popturtle(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    MI, ML, MD = "8CEBC8", "C2F9E2", "5CCBA4"
    # head, neck
    rope(g, [(0, 7, 0), (0, 13, 1.4), (0, 17, 3)], [4.6, 4.4, 4.4], "Neck", MI, wide=1.1)
    hd = g.ball((0, 19.4, 4.4), (9.0, 8.4, 8.0), "Head", MI)
    bands(g, hd, (z - 4.4) / 8.0, [ML, MI, "A6F3D6"], [-0.45, 0.6])
    # belly plate and rim
    P = lambda k: (np.abs(x / (12.4 * k)) ** 2.2 + np.abs((y + 3.6) / (14.6 * k)) ** 2.2) < 1  # noqa: E731
    g.fill(P(0.92) & (np.abs(z + 1.4) < 1.6), "Head_belly", "FFF0C8")
    # its shell is a round popping toy that stands on its back: six rows of round buttons on both sides (counted in voxels)
    I, J, K = np.meshgrid(*[np.arange(k) for k in g.shape], indexing="ij")
    mid, j0, k0 = g.at(0, -4.0, 4.0)
    I = np.abs(I - mid)
    r0, hw = 15.0, max(int(round(4.2 / g.h)), 2)
    jc, kc = J - j0 + 0.5, K - (k0 + 15) + 0.5
    dd = np.hypot(jc, kc)
    disc = (dd < r0 + 2.4) & (I <= hw - (dd > r0 + 1.4)) & (z > -1)
    g.fill(disc, "Head_shell", "FF7FA6", flat=True)
    g.fill(disc & (dd > r0 + 0.6) & (I < 1), col="FFB4CA", flat=True)
    face = disc & (dd < r0 + 0.6)
    for i, (c, l, d) in enumerate(POP):
        g.fill(face & (kc < 15 - 5 * i) & (kc > 10 - 5 * i), col=mix(d, "20103A", 0.15), flat=True)
    out = {(1, 1), (2, 4), (3, 1), (4, 3), (0, 0)}
    for i, (c, l, d) in enumerate(POP):
        n = [3, 5, 6, 6, 5, 3][i]
        for j in range(n):
            u = J - (j0 + int(math.floor(-n * 2.5)) + 5 * (n - 1 - j)) - 0
            v = K - (k0 + 25 - 5 * i)
            on = (u >= 0) & (u < 4) & (v >= 0) & (v < 4) & ~(((u == 0) | (u == 3)) & ((v == 0) | (v == 3)))
            if (i, j) in out:  # pushed in
                g.clear(on & (I == hw) & disc)
                g.fill(on & (I == hw - 1), col=mix(d, "20103A", 0.55), flat=True)
                g.fill(on & (I == hw - 1) & (v == 0), col=d, flat=True)
            else:
                g.fill(on & (I >= hw) & (I <= hw + 1), "Head_shell", c, flat=True)
                g.fill(on & (I >= hw) & (I <= hw + 1) & ((v == 3) | ((v == 2) & (u == 3))), col=l, flat=True)
    # a soft saddle holds it
    ri = P(0.98) & ~P(0.55) & (np.abs(z - 1.0) < 2.2)
    g.fill(ri, "Head_rim", MI)
    g.fill(P(0.80) & (z > 1.0) & (z < 3.8) & (g.id == 0), "Head_rim", ML)
    g.fill(g.pick("_rim$") & (z > 2.0), col=ML)
    # soft paddles
    F1 = [(-2, 4), (5, 5.4), (11.6, 2.4), (14.6, -3.4), (13, -7.4), (8.6, -6.6), (4, -4.6), (-2, -4)]
    for th, c, sh_ in ((3, MI, 1.0), (4, MI, 0.8)):
        fin(g, (9.0, 6.4, -0.4), (0.94, 0.1, -0.3), Y, [(a * sh_, b * sh_) for a, b in F1], "Flip1_0", c, thick=th, rim=ML if th == 3 else None)
    fin(g, (7.6, -13, -1.0), (0.72, -0.66, -0.2), (0.6, 0.7, 0), [(-2, 3.4), (4, 4.4), (8.4, 2.4), (8.8, -1.6), (5, -4), (-2, -3.4)], "Flip3_0", MI, thick=3, rim=ML)
    rope(g, [(0, -16, 0), (0, -21.4, -0.6)], [2.4, 1.0], "Tail1_0", MI)
    # face
    mouth(g, 21, lambda t: 0.6 + max(0, 26 - t) * 0.42, "1F6A58")
    dots(g, g.pick("^Head$"), [(22.6, -0.4, 1.7)], "FF9EBE")
    for a, c in [(0, 14.6), (2.6, 17.6), (0, 20.4)]:
        g.fill(g.pick("^Head$") & upper(g) & (np.hypot(ax - a, y - c) < 1.2), col=MD)
    socket(g, 19.6, 5.4, 3.4 * g.h, MD)
    both(g, (("Flip1_", "Flip2_"), ("Flip3_", "Flip4_")))


# ------------------------------------------------------------------------------------------------ Umbrella Jelly
def umbrella(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    R, an = np.hypot(x, y), np.arctan2(x, y)
    RED, CRM = "E8453C", "FFF4E0"
    seg = (an / (math.pi / 3) + 0.5) % 1  # 0 and 1 = the ribs
    no = np.floor(an / (math.pi / 3) + 0.5).astype(int) % 6
    arch = 1 - (np.abs(seg - 0.5) * 2) ** 2  # 0 at a rib, 1 in the middle of a panel
    r1 = 20.5 - 1.5 * arch
    zz = 14.5 * np.sqrt(np.clip(1 - (R / r1) ** 2, 0, 1)) + 1.0 * arch * (R / r1) - 0.4
    low = 2.6 * arch * np.clip((R - 12) / 8, 0, 1)
    can = (R <= r1) & (z <= zz) & (z >= -1.4 + low)
    g.fill(can, "Head", CRM)
    red = no % 2 == 1
    g.fill(can & red, col=RED)
    g.fill(can & red & (z > 10.6), col="FF6A58")
    g.fill(can & red & (z < 3.4), col="C22E34")
    g.fill(can & ~red & (z < 3.4), col="F2D8BC")
    # hem and seams
    sk = can & g.skin() & (z > -1)
    hem = sk & (R > r1 - 1.6) & (z < 1.4 + low)
    g.fill(hem & red, col="FF8A78")
    g.fill(hem & ~red, col="FFFFFF")
    rib = np.minimum(seg, 1 - seg) * (math.pi / 3) * R < 0.62
    g.fill(sk & rib & (z < 13), col="A32230")
    # hollow below, with thin ribs
    hol = (R <= r1 - 2.0) & (z < 3.6) & can
    g.clear(hol)
    top = can & ~hol & np.roll(hol, 1, 2)
    g.fill(top, col="8E2434", flat=True)
    g.fill(top & rib, col="E8C27A", flat=True)
    for i in range(6):
        a = (i + 0.5) * math.pi / 3
        if math.sin(a) > -0.01:
            q = lambda r_, h: (r_ * math.sin(a), r_ * math.cos(a), h)  # noqa: E731
            g.tube([q(19.6, -0.4), q(20.4, -2.2)], 0.9, "Head_tip", "FFD36A")
    # the little spike on top
    g.fill((R < 2.9) & (z > 13) & (z < 15.4), "Head_top", "FFD36A")
    g.tube([(0, 0, 15), (0, 0, 21)], [1.5, 0.6], "Head_top", "E0A03C")
    # wooden handle with its hook
    P = [(0, 0, 4), (0, 0, -8), (0, 0, -20), (0, 0.8, -25), (0, 4, -27.6), (0, 7.4, -25.6), (0, 8, -22)]
    m, t, s = rope(g, P, 1.55, "Head_handle", "B87440")
    g.fill(m & (x > 0.6), col="D89A5C")
    g.fill(m & (z < -17), col="8A4A28")
    g.fill(m & (z < -17) & (x > 0.6), col="A8623A")
    g.fill(m & (np.abs(z + 16.6) < 1.1), col="FFD36A")
    # short curly tentacles that end in raindrops
    for i, (a, r_, L) in enumerate([(0.42, 13, 9), (1.18, 14.4, 13), (1.96, 14.4, 10), (2.72, 13, 14)]):
        q = lambda u, h, w=0.0: ((r_ + u) * math.sin(a + w), (r_ + u) * math.cos(a + w), h)  # noqa: E731
        m, t, s = rope(g, [q(0, 3), q(1.6, -2, 0.08), q(-1.4, -2 - L * 0.45, -0.08), q(1.0, -2 - L * 0.9)], [1.4, 1.3, 1.1, 0.8], f"Tentacle{i + 1}_0", "7CB8F8", over=False)
        g.fill(m & (np.floor(t * 9) % 2 == 0), col="A8D4FF")
        c = q(1.0, -4.4 - L * 0.9)
        d = np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2)
        dr = (d < np.interp(z - c[2], [-2.6, -1.4, 0.4, 3.4], [1.2, 2.3, 2.1, 0.6])) & (z > c[2] - 2.6) & (z < c[2] + 3.4)
        g.fill(dr, f"Tentacle{i + 1}_1", "3E7BE0")
        g.fill(dr & (z > c[2] + 1), col="7CB8F8")
        g.fill(dr & (np.abs(x - c[0] - 1) < 0.6) & (np.abs(z - c[2]) < 0.8) & (y > c[1]), col="FFFFFF")
    both(g, swap("Tentacle", 4))


def umbrella_face(g):
    x, y, z = g.centres()
    e = g.pick("^Eye$")
    t = z[e].max()
    g.fill(e & (z > t - 0.6 * g.h), "Head_lid", "4A2440", flat=True)  # heavy eyelids
    for s in (1, -1):
        q = np.argwhere(e & (x * s > 0))
        i0, i1, j, k = q[:, 0].min(), q[:, 0].max(), q[:, 1].max(), q[:, 2].max()
        for i in range(i0, i1 + 1):
            for up in (1, 2):
                if up == 2 and i in (i0, i1):
                    continue
                g.id[i, j, k + up], g.col[i, j, k + up], g.flat[i, j, k + up] = g.piece("Head_lid"), hx("FFC8A4"), True
        art(g, ["pp", "pp"], {"p": "FF9A9E"}, (s * 8.0, 2.6), "front", pick="^Head$")
    art(g, ["k..k", ".kk."], {"k": "4A2440"}, (0, 2.8), "front", pick="^Head$")


# ------------------------------------------------------------------------------------------------ Eclipse Penguin
def penguin(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    BL, B2, B3 = "1D1B38", "2E2B58", "12101F"
    CR, C1, C2 = "EEF0FF", "C4C6E4", "FFFFFF"
    # round body and head
    k = np.array([(-1, 8), (2, 12.6), (8, 15.4), (14, 15.6), (20, 13.8), (25, 11), (28, 9.6), (31, 9.6), (35, 9.2), (38, 7.4), (40.4, 3.4), (41, 1)], float)
    rad = PchipInterpolator(k[:, 0], k[:, 1])(np.clip(z, -1, 41))
    dp = np.interp(z, [0, 12, 26, 34], [0.86, 0.86, 0.92, 0.98])
    lean = np.interp(z, [0, 12, 28, 40], [0, 0.6, 0, 0.6])
    m = (z >= -1) & (z <= 41) & (x ** 2 + ((y - lean) / dp) ** 2 <= rad ** 2)
    g.fill(m, "Head", BL)
    fr = m & (y > 1.2)
    # the belly is a full moon
    bz, br = 13.4, 12.2
    d = np.hypot(x, z - bz)
    g.fill(fr & (d < br + 1.1), col=C2)
    g.fill(fr & (d < br - 0.4), col=CR)
    g.fill(fr & (np.hypot(x, z - bz - 1.6) > br - 0.6) & (d < br - 0.4) & (z < bz), col="D2D6F2")
    # orange neck and glowing cheeks
    hd = m & (z > 25.4)
    bib = hd & (y > 3) & (z < 28.4) & (ax < 7.4 - (28.4 - z) * 0.5)
    g.fill(bib, col="FFB04A")
    g.fill(bib & (z < 26.6), col="FFD98A")
    ch = hd & g.skin() & (((np.abs(ax - 8.0) / 2.2) ** 2 + ((z - 31.2) / 2.7) ** 2) < 1) & (y > 0)
    g.fill(ch, col="FF9A32", mat=1, flat=True)
    g.fill(hd & g.skin() & (y > 0) & (np.abs(ax - 8.6) < 1.0) & (np.abs(z - 27.6) < 1.2), col="FFB04A")
    g.fill(m & (z > 38.6), col=B2)
    g.fill(m & (y < -6) & (z < 24), col=B3)
    # stars on the dark sides
    s = m & g.skin()
    for a, b, c in [(14.6, 2, 16), (13, -4, 22), (14, -5, 9), (10.4, -3, 27), (8, -2, 37), (3.4, 2, 40), (6, -10, 17), (2, -11, 27)]:
        q = np.where(s, (ax - a) ** 2 + (y - b) ** 2 + (z - c) ** 2, 1e9)
        u = np.unravel_index(np.argmin(q), q.shape)
        g.col[u], g.flat[u] = hx("DCE6FF"), True
    # beak
    g.tube([(0, 8, 32.4), (0, 12, 32.4), (0, 14.6, 31.6)], [2.4, 1.8, 0.8], "Head_beak", "3C386E")
    g.fill(g.pick("_beak") & (z < 31.9), col="FF9A3C")
    # flippers with golden edges
    P = [(-1.6, 3.0), (5, 4.2), (12, 3.4), (18, 1.4), (20, -1.0), (17, -2.6), (10, -3.6), (3, -3.4), (-1.6, -2.6)]
    fin(g, (12.4, 0.6, 23.4), (0.50, 0.06, -0.86), (0.86, 0.1, 0.5), P, "Flip1_0", BL, thick=3, rim="FFB83C", rimw=1.05)
    # feet and tail
    for a in (-1, 0, 1):
        g.tube([(5.6, 7, -1.4), (5.6 + a * 2.6, 14.2 - abs(a) * 1.4, -2)], [1.9, 1.4], "Head_foot", "FF9A3C")
        g.ball((5.6 + a * 2.6, 14.6 - abs(a) * 1.4, -2.2), 1.0, "Head_foot", "7A3A1A")
    g.ball((0, -13, 1), (4.4, 4, 1.8), "Tail1_0", B2)
    # the sun behind it: a thin burning ring
    cz, cy = 20.6, -11.0
    q, an = np.hypot(x, z - cz), np.arctan2(ax, z - cz)
    ring = (np.abs(q - 24.0) < 1.15) & (np.abs(y - cy) < 1.05)
    g.fill(ring, "Head_sun", "FFD75E", mat=1, flat=True)
    n = 26
    f = np.abs((an / (2 * math.pi) * n + 0.5) % 1 - 0.5) * 2
    ln = np.where(np.floor(an / (2 * math.pi) * n + 0.5) % 2 == 0, 5.4, 3.0)
    h = (q - 25.1) / ln
    fl = (h > 0) & (h < 1) & (f < 0.86 * (1 - h)) & (np.abs(y - cy) < 0.6)
    g.fill(fl, "Head_flame", "FF9A32")
    g.fill(fl & (h > 0.5), col="FF5E32")
    inn = (q < 22.9) & (q > 21.9) & (np.abs(y - cy) < 0.6)
    g.fill(inn & (g.id == 0), "Head_flame", "FFA640")
    both(g, (("Flip1_", "Flip2_"),))
    fr = g.pick("^Head$") & g.skin() & (y > 1.2)
    for a, c, r in [(-5.4, 18.0, 2.5), (4.4, 9.0, 3.1), (6.0, 17.6, 1.5), (-5.0, 8.2, 1.7), (-0.2, 14.2, 1.3), (0.6, 21.6, 1.0)]:
        q = np.hypot(x - a, z - c)
        g.fill(fr & (q < r + 0.8) & (d < br - 0.4), col="FFFFFF")
        g.fill(fr & (q < r) & (d < br - 0.4), col="BEC2E2")
        g.fill(fr & (q < r) & (np.hypot(x - a + 0.7, z - c + 0.8) > r - 0.2) & (d < br - 0.4) & (r > 1.4), col="9A9ECC")


def penguin_face(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    # calm, slightly proud brows
    for a in np.arange(1.8, 6.6, 0.5 * g.h):
        for s in (1, -1):
            i, _, k = g.at(s * a, 0, 38.0 - 0.16 * (a - 1.8))
            on = np.nonzero(g.id[i, :, k])[0]
            if len(on):
                g.col[i, on.max(), k], g.flat[i, on.max(), k] = hx("FFC860"), True


# ------------------------------------------------------------------------------------------------ Vampire Squid
def vampire(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    R, an = np.hypot(x, y), np.arctan2(ax, y)
    RED, R2, R3, RL = "9A2740", "C23C54", "6C1830", "F07C86"
    INK = "24101F"
    AR = [0.62, 1.22, 1.88, 2.66]
    zs = steps(g, 3)
    # the cape: ribs where the arms are, the web hangs in arches between them
    near = np.minimum.reduce([np.abs(an - a) for a in AR])
    gap = np.clip(near / 0.33, 0, 1)
    rad = np.interp(zs, [-13, -9, -4, 2, 8], [17.6, 16.0, 13.6, 10.6, 7.4])
    rib = near * rad < 1.75
    curtain = np.interp(zs, [-13, 0, 7, 9], [AR[0], AR[0], 0.42, 0.0]) - 1.7 / rad
    hem = -12 + 3.6 * gap ** 1.4
    web = (R <= rad + 1.5 * rib) & (z >= hem) & (z < 10) & (an >= curtain)
    inner = (R <= rad - 3.2) & (z >= -10) & (z < 9)
    web &= ~inner
    for i in range(2):
        g.fill(web & ((an > 1.55) == (i == 1)), f"Arm{i + 1}_0", RED)
    g.fill(web & (gap > 0.6), col=R3)
    g.fill(web & rib, col=R2)
    g.fill(web & ~rib & (z < hem + 1.5), col=RL)
    # black lining with soft spikes
    for i in range(2):  # the same pieces as the web, or every face between them would count twice
        g.fill(inner & ((an > 1.55) == (i == 1)), f"Arm{i + 1}_0_black", INK, flat=True)
    ls = inner & g.skin() & (y > 3)
    for zz, xs in [(-7.4, (0, 5.0)), (-3.6, (2.8,)), (0.2, (0,))]:
        for a in xs:
            q = np.where(ls, (ax - a) ** 2 + (z - zz) ** 2 - y * 0.05, 1e9)
            c = g.pos(np.unravel_index(np.argmin(q), q.shape))
            g.tube([c, c + np.array([0.0, 2.6, -0.4])], [1.1, 0.6], "Arm1_0_soft", "F4B4C0")
    # curled arm tips with a cold blue light
    for i, a in enumerate(AR):
        q = lambda r_, h: (r_ * math.sin(a), r_ * math.cos(a), h)  # noqa: E731
        m, t, _ = rope(g, [q(17.4, -11), q(19.6, -13.6), q(22.6, -13), q(23.2, -9.6), q(21.4, -8.4)], [1.9, 1.8, 1.6, 1.3, 1.0], f"Arm{i // 2 + 1}_0", RL)
        g.fill(m & (t > 0.74), col="8FF0FF", mat=1, flat=True)
    # big soft head
    hd = g.ball((0, -0.4, 20.8), (12.4, 11.4, 11.4), "Head", RED)
    hd |= g.ball((0, -1.6, 30), (8.2, 7.6, 6.2), "Head", RED)
    g.fill(hd & (z < 13.4), col=R3)
    g.fill(hd & (z > 31), col=R2)
    g.fill(hd & g.skin() & (((ax - 4.6) / 2.2) ** 2 + ((z - 32.6) / 1.4) ** 2 < 1) & (y > 0), col=RL)
    # a high collar round the back, black inside, gold along the edge
    top = np.interp(an, [0.95, 1.16, 1.5, 2.2, math.pi], [15, 26.4, 21, 18, 20.6])
    cr = np.interp(zs, [6, 11, 19, 27], [8.8, 13.6, 17.2, 19.6])
    col = (an > 0.95) & (z > 5) & (z < top) & (R < cr + 1.7) & (R > cr - 1.7) & (g.id == 0)
    g.fill(col, "Head_collar", RED)
    g.fill(col & (R < cr), col=INK, flat=True)
    g.fill(col & (z > top - 1.6), col="F4B04A")
    # clasp with a blue stone
    g.ball((0, 7.6, 8.8), (4.4, 2.4, 1.7), "Head_clasp", "F4B04A")
    g.ball((0, 9.4, 8.8), (1.8, 1.6, 1.8), "Head_clasp", "8FF0FF")
    # bat wings for ears
    W = [(-1.4, 3.4), (4, 6.6), (12.6, 12.4), (11.0, 7.0), (15.4, 5.0), (11.4, 2.4), (12.6, -2.6), (7.6, -0.6), (5.0, -3.8), (2.6, -1.6), (-1.4, -2.4)]
    fin(g, (7.6, -2.4, 28), (0.97, -0.2, 0.12), (-0.1, 0, 0.99), W, "Fin_ear_L", R3, thick=2, rim=RL, round_=False)
    f = g.pick("^Head$") & g.skin() & (y > 3)
    g.fill(f & (np.hypot((ax - 9.0) * 0.8, z - 14.6) < 1.7), col="F06A80")
    for s_ in (1,):  # dark rings, so that both eyes stand alone
        g.fill(f & (np.hypot(ax - 5.7, z - 21) < 6.6), col="5A1228")
    both(g, swap("Arm", 2))


def vampire_face(g):
    art(g, ["k.....k", ".kkkkk.", ".w...w."], {"k": "2A0A18", "w": "FFFFFF"}, (0, 14.6), "front", pick="^Head$")
    x, y, z = g.centres()
    e = g.pick("^Eye$")
    if e.any():  # half a lid: polite, a little sleepy
        g.clear(e & (y < y[e].max() - 4.5 * g.h) & (np.abs(x) > 9))
        g.fill(e & (z > z[e].max() - 0.6 * g.h), "Head_lid", "C23C54", flat=True)


# ------------------------------------------------------------------------------------------------ Merry-Go-Seahorse
def carousel(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    W, WS, PK, MT, GO, RD = "FFFFFF", "DCDCF0", "FF7EB6", "6FE0C4", "F6BE3C", "E23A4E"
    # the twisted golden pole, from the ground to the roof
    R = np.hypot(x, y + 2)
    an = np.arctan2(x, y + 2)
    pole = (R < 1.75) & (z > -25) & (z < 27)
    g.fill(pole, "Head_pole", GO)
    g.fill(pole & (np.floor(an / (2 * math.pi) * 2 + z / 4.6) % 2 == 0), col="FFE796")
    g.fill((R < 3.4) & (z > -26) & (z < -23.4), "Head_pole", "D8952A")
    # body in a big S, belly to the front
    P = [(0, 3.0, 13), (0, -0.6, 9), (0, 0.4, 3), (0, 1.0, -3), (0, -1.6, -9), (0, -2.6, -14.4), (0, 0.4, -19.8), (0, 6.0, -22.4), (0, 11.4, -20), (0, 11.6, -14.8), (0, 7.8, -14.0)]
    m, t, s = rope(g, P, [4.8, 6.0, 8.0, 8.0, 6.4, 5.0, 4.0, 3.3, 2.7, 2.2, 1.6], "Body", W, wide=0.92)
    g.fill(m & (s * 1.0 > 0.66), col="FFD9E8")
    g.fill(m & (s < -0.5), col=WS)
    # rings of the armour
    g.fill(m & g.skin() & (np.floor(t * 21) % 2 == 0) & (s > 0.34), col="FFB6D4")
    g.fill(m & (t > 0.86), col=GO)
    g.fill(m & (t > 0.86) & (np.floor(t * 60) % 3 == 0), col="FFE796")
    for i, (a, b) in enumerate([(-1, 0.36), (0.36, 0.5), (0.5, 0.64), (0.64, 0.8), (0.8, 2)]):
        g.id[m & (t >= a) & (t < b)] = g.piece(f"SpineV1_{i}")
    # painted scrolls on its side
    sp = g.pick("^SpineV")
    for c, r0, sg, tu, col in [((2.4, -4.4), 3.7, 1, 8.0, PK), ((-2.4, -11.6), 2.5, -1, 6.4, MT)]:
        for q in np.linspace(0, 1, 60):
            a_, rr = sg * q * tu + 0.6, r0 * (1 - q * 0.92)
            dots(g, sp, [(c[0] + rr * math.cos(a_), c[1] + rr * math.sin(a_), 0.5)], col)
    dots(g, sp, [(4.4, 8.6, 1.3), (6.4, 4.8, 0.9)], MT)
    # neck and head
    rope(g, [(0, -0.4, 8), (0, 1.4, 12), (0, 4.6, 16)], [5.4, 4.6, 4.6], "Head", W, wide=0.92)
    hd = g.ball((0, 6.4, 17), (6.0, 6.8, 5.8), "Head", W)
    sn = g.tube([(0, 10, 15.4), (0, 15, 14.2), (0, 18.4, 13.8)], [3.6, 2.6, 2.9], "Head_snout", W)
    g.fill(sn & (y > 16.8), col=PK)
    g.fill(sn & (y > 18.4) & (np.abs(z - 13.8) < 0.9), col="8A2E5C")
    g.fill((hd | sn) & (z < 13.4), col=WS)
    dots(g, g.pick("^Head$"), [(8.6, 13.8, 1.4)], "FFB0CE")
    # bridle of red leather with gold studs, and a plume
    line(g, sn, [(13.2, 17.4), (13.2, 11)], RD, w=0.75, bent=False)
    g.fill(g.pick("^Head_snout$") & g.skin() & (np.abs(y - 13.2) < 0.8), col=RD)
    h1 = g.pick("^Head$")
    line(g, h1, [(12.6, 14.8), (9, 12.4), (4.2, 13), (2.0, 17.6)], RD, w=0.7)
    line(g, h1, [(2.4, 18.8), (6, 21.2)], RD, w=0.7)
    dots(g, g.pick("^Head"), [(13.2, 14.6, 0.7), (4.2, 13.0, 1.0)], "FFD75E", flat=True)
    g.ball((0, 10.4, 21.6), (1.8, 1.8, 1.3), "Head_plume", GO)
    for a, c in [((0, 18.4, 25.4), "FF7EB6"), ((0, 15.8, 28.6), "FFFFFF"), ((0, 12.2, 30.2), "6FE0C4")]:
        a = np.array(a, float)
        b = np.array([0, 10.6, 22])
        g.tube([b, a * 0.55 + b * 0.45, a], [0.8, 2.0, 1.1], "Head_plume", c)
    # roses down its mane
    for i, (a, b, r) in enumerate([(2.2, 20.6, 2.5), (-1.8, 17.2, 2.6), (-4.0, 12.8, 2.6)]):
        c = np.array([1.0, a, b])
        for sg in (1, -1):
            c[0] = sg
            q = np.sqrt((x - sg * 0.9) ** 2 + (y - a) ** 2 + (z - b) ** 2)
            o = (q < r) & (x * sg >= -0.1)
            g.fill(o, "Head_rose", [RD, PK, RD][i])
        an_ = np.arctan2(z - b, y - a)
        rr = np.hypot(y - a, z - b)
        ro = g.pick("_rose$") & (rr < r + 0.3) & g.skin()
        g.fill(ro & (((an_ / (2 * math.pi) + rr / 2.6) % 1) < 0.36), col=["A81E3C", "D84888", "A81E3C"][i])
    for a, b in [(0.4, 22.4), (-3.8, 15), (-5.8, 10.8)]:
        g.ball((0, a - 1.4, b - 0.4), (1.6, 1.4, 1.0), "Head_leaf", "4CC08A", over=False)
    # red saddle: a cloth with a golden fringe, a girth and a padded seat on its back
    qs = np.maximum(np.abs(y + 3.2) / 5.4, np.abs(z - 3.4) / 5.4) * 0.5 + np.hypot((y + 3.2) / 5.4, (z - 3.4) / 5.4) * 0.5
    bd = g.pick("^SpineV")
    sh = nd.binary_dilation(bd, np.ones((3, 3, 3))) & (g.id == 0) & (qs < 1)
    g.fill(sh, "SpineV1_0_saddle", RD)
    g.fill(sh & (qs > 0.74), col="FFD75E")
    g.fill(sh & (z < -0.2) & (np.floor(y / 1.1) % 2 == 0), col="E09A2A")
    g.fill(bd & g.skin() & (np.abs(z - 3.4) < 0.9), col=GO)
    g.ball((0, -8.2, 4.4), (4.4, 2.0, 4.2), "SpineV1_0_saddle", RD)
    g.ball((0, -9.4, 8.2), (3.6, 1.8, 1.2), "SpineV1_0_saddle", "FFD75E")
    g.ball((0, -9.0, 0.6), (3.6, 1.8, 1.2), "SpineV1_0_saddle", "FFD75E")
    q0 = sh & outer(g)
    g.fill(q0 & (np.abs(y + 3.0) + np.abs(z - 3.6) < 1.8), col="FFFFFF")
    # fins: back fin like a little fan, golden pectorals
    upfin(g, -6.8, -6.4, [(1.6, 3.4), (-2, 4.8), (-5.4, 3.4), (-6.4, 0), (-5, -3.6), (-1.6, -4.4), (1.6, -3)], "Fin_dorsal", MT, rim=W, rays=5, raycol="3CB89C", thick=1)
    # the little roof
    rz = np.interp(z, [22, 24, 25, 28, 32], [11.6, 11.6, 11.4, 6.4, 1.2])
    sec = np.floor(an / (2 * math.pi) * 8 + 0.5).astype(int) % 2
    roof = (R < rz) & (z > 23) & (z < 32)
    g.fill(roof, "Head_roof", W)
    g.fill(roof & (sec == 0), col=RD)
    lob = np.abs(((an / (2 * math.pi) * 8) % 1) - 0.5) * 2  # 1 in the middle of a stripe
    val = (R < 11.9) & (R > 10.2) & (z <= 24) & (z > 21.4 - 1.6 * (lob - 0.4))
    g.fill(val, "Head_roof", GO)
    g.fill(val & (z > 22.4), col="FFE796")
    g.clear((R < 10.0) & (R > 1.8) & (z < 24.6) & (z > 20) & g.pick("_roof$"))
    g.ball((0, -2, 33.4), 1.9, "Head_roof", "FFD75E")
    both(g)


# ------------------------------------------------------------------------------------------------ Nebula Dancer
def dancer(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    GO = "FFC46B"
    # three layers of ruffles, like the skirt of a flamenco dancer, longer at the back
    T = [  # middle y, half width, half length above and below, height above and below, folds, colours (crest, side, valley), hem, turn
        (-5.0, (13.0, 23.0), (13.0, 26.0), (1.5, -13.0), 7, ("4636B8", "2C2182", "1A1454"), "74B8FF", 0.3),
        (-2.6, (9.4, 17.4), (9.4, 18.4), (8.0, -5.0), 6, ("9C5CFF", "7A3CE4", "5226B4"), "D0A8FF", 0.9),
        (-0.8, (4.6, 12.0), (4.8, 12.6), (14.0, 2.6), 5, ("FF6CB4", "F0489A", "C42C80"), "FFC4E2", 0.0),
    ]
    zs = steps(g)
    for i, (yc, rx, ry, zz, n, (c1, c2, c3), hc, ph) in enumerate(T):
        t = np.clip((zz[0] - zs) / (zz[0] - zz[1]), 0, 1.15)
        a, b = [q[0] + (q[1] - q[0]) * t ** 1.35 for q in (rx, ry)]
        an = np.arctan2(ax / a, (y - yc) / b)
        w = np.cos(n * an + ph * math.pi)
        rho = np.hypot(x / a, (y - yc) / b)
        low = zz[1] + (0.8 if i == 0 else 1.4) * w * (rho > 0.7)
        lay = (rho <= 1 + 0.095 * w * t) & (z <= zz[0]) & (z >= low)
        g.fill(lay, "Spine1_0", c2)
        g.fill(lay & (w > 0.45), col=c1)
        g.fill(lay & (w < -0.45), col=c3)
        g.fill(lay & (z < low + 1.7) & (rho > 0.8), col=hc)
        # star dust: a gold point on every fold, a few stars on the cloth
        g.fill(lay & (z < low + 1.7) & (w > 0.93), col=GO, flat=True)
        s_ = lay & g.skin() & (rho > 0.9)
        r_ = np.random.RandomState(3 + i)
        for _ in range([9, 6, 3][i]):
            f, h = r_.uniform(0.1, 3.0), r_.uniform(0.35, 0.8)
            q = np.where(s_, np.abs(an - f) * 14 + np.abs(t - h) * 14, 1e9)
            u = np.unravel_index(np.argmin(q), q.shape)
            g.col[u], g.flat[u] = hx("FFF6D8"), True
    sk = g.pick("^Spine1_0$")
    g.fill(sk & (z < -11) & ~g.skin(), col="1A1454")
    cut(g, sk, [90, -5, -17])
    # slim body: a proud S out of the skirt, tail out behind
    body, t, s = rope(g, [(0, -1, 10), (0, -1.6, 15), (0, 0.6, 19.4), (0, 4, 23.6), (0, 6.6, 28)], [5.0, 4.6, 5.2, 4.3, 4.4], "Head_neck", "E0408A")
    g.fill(body & (s < -0.3), col="FFA6CE")
    g.fill(body & (s > 0.55), col="B82A78")
    g.id[body & (t < 0.35)] = g.piece("Spine1_0_body")
    tl, t, s = rope(g, [(0, -28, -9), (0, -33, -8), (0, -37, -4), (0, -39, 1)], [3.0, 2.8, 2.0, 0.8], "Spine1_2_tail", "35249C", over=False)
    g.fill(tl & (t > 0.6), col="74B8FF")
    # golden belt where the ruffles begin
    bl = body & g.skin() & (np.abs(z - 14.4) < 1.0)
    g.fill(bl, col=GO)
    # head, held high
    hd, v = loft(g, [(-0.4, 30, 3, 3, 3), (3, 30.4, 7.0, 6.4, 5.8), (8.4, 30.4, 8.6, 6.8, 6.0), (12.6, 29.8, 7.6, 5.4, 5.2), (15.4, 29.2, 5.2, 3.4, 3.8)], "Head", "E0408A", p=2.2)
    bands(g, hd, v, ["FFC4DE", "FF8CC0", "F0509C", "C83080"], [-0.45, -0.1, 0.66])
    # two frills by the mouth, like the edge of a sleeve
    fin(g, (4.4, 11.4, 25.8), (0.85, 0.45, -0.3), Z, [(-1, 1.2), (2.4, 2.2), (4.4, 1), (3.8, -1.4), (1.8, -2.0), (-1, -1.4)], "Head_frill", "FF8CC0", rim="FFD9A0", thick=2)
    # feathery horns that swing out and curl: soft barbs in rings round a dark stalk
    H = [(3.6, 7, 34.4), (6.0, 5.4, 39.0), (10.2, 4.0, 42.0), (14.8, 4.0, 41.6), (16.8, 4.6, 38.4), (15.0, 5.0, 36.6)]
    m, t, _ = rope(g, H, [1.3, 1.9, 2.5, 2.4, 1.9, 1.4], "Horn", "FF8CCB", over=False)
    g.fill(m & (np.floor(t * 17) % 2 == 0), col="8A34D8")
    g.fill(m & (t < 0.12), col="C83080")
    g.fill(m & (t > 0.86), col=GO)
    # a ruffled shawl over the shoulders
    S = [(-1, 2.2), (3, 4.6), (5.4, 3.0), (8.4, 4.4), (10.4, 2.2), (13.4, 2.4), (13.0, -1.2), (10.4, -1.4), (8.6, -4.2), (5.6, -2.8), (3, -5.0), (-1, -3.6)]
    fin(g, (3.4, 3.4, 18.4), (0.90, 0.10, 0.10), (-0.10, 0.25, 0.90), [(a * 0.8, b * 0.8) for a, b in S], "Head_neck_shawl", "9C5CFF", thick=2, rim="FFC4E2", rays=5, raycol="7A3CE4")
    # the rose on its back: three rings of petals, each with a light edge
    qv = np.stack([x, y, z], -1) - np.array([0, -8.6, 15.4])
    d = np.array([0, -0.34, 0.94])
    h = qv @ d
    e2 = np.array([0, 0.94, 0.34])
    a, b = qv[..., 0], qv @ e2
    r, an = np.hypot(a, b), np.arctan2(np.abs(a), b)
    for n, r0, r1, h0, h1, ph, c in [(5, 3.0, 10.0, -2, 4.4, 0.0, "D81E58"), (5, 2.6, 7.6, 0, 8.0, 0.5, "F03468"), (3, 1.6, 4.8, 2, 11.0, 0.2, "FF4E7C")]:
        w = np.cos(n * an + ph * 2 * math.pi)
        R_ = np.interp(h, [h0, h1 - 1.6, h1], [r0, r1, r1 + 0.3])
        pe = (h >= h0) & (h <= h1 + 0.7 * w) & (r <= R_ * (1 + 0.08 * w))
        g.fill(pe, "Spine1_0_rose", c)
        g.fill(pe & (h > h1 + 0.7 * w - 1.3) & (r > r1 - 1.6), col="FF94B4")
        g.fill(pe & (w < -0.9) & (r > r1 - 1.6), col="A81244")
    ro = g.pick("_rose$")
    g.fill(ro & (r < 1.7) & (h > 9.4), col=GO)
    lf = (r > 8.4) & (r < 12.4 - 5 * np.abs(((an / (2 * math.pi) * 5) % 1) - 0.5)) & (np.abs(h + 0.4) < 0.7) & (y < -8)
    g.fill(lf & (g.id == 0), "Spine1_0_rose", "3CC490")
    socket(g, 8.2, 30.8, 3.4 * g.h, "8A1E6C")
    both(g)


def dancer_face(g):
    mouth(g, 11.0, lambda t: 27.0 + max(0, 15 - t) * 0.5, "7A1450")
    dots(g, g.pick("^Head$"), [(12.8, 26.8, 1.4)], "FF4E92")
    x, y, z = g.centres()
    e = g.pick("^Eye$")
    q = np.argwhere(e & (x > 0))
    o = g.lo + (q.max(0) + 0.5) * g.h  # outer, front and upper edge of the eye
    b = g.lo[1] + (q[:, 1].min() + 0.5) * g.h
    for s in (1, -1):  # long lashes that sweep back
        for a, c in [((b + 1.6 * g.h, o[2] + g.h), (b - 0.6 * g.h, o[2] + 2 * g.h)), ((b, o[2]), (b - 2.4 * g.h, o[2] + 0.6 * g.h)), ((b - g.h, o[2] - 2 * g.h), (b - 2.4 * g.h, o[2] - 1.6 * g.h))]:
            g.tube([(s * o[0], a[0], a[1]), (s * o[0], c[0], c[1])], 0.5, "Head_lash", "2A0A3C", over=False)


# ------------------------------------------------------------------------------------------------ Storybook Ray
def card(g, rows, cols, yc, z0, piece, thick=1.0, over=False, xc=0.0, k_=1.0):
    """a paper card that stands across the fish: pixel art in x and z, z0 = its lower edge"""
    x, y, z = g.centres()
    H, W = len(rows), max(map(len, rows))
    c = np.floor((x - xc) / k_ + W / 2).astype(int)
    r = (H - 1 - np.floor((z - z0) / k_)).astype(int)
    ok = (np.abs(y - yc) <= max(thick / 2, 0.52 * g.h)) & (c >= 0) & (c < W) & (r >= 0) & (r < H)
    a = np.array([list(q.ljust(W, ".")) for q in rows])
    ch = np.full(g.shape, ".")
    ch[ok] = a[r[ok], c[ok]]
    for k, v in cols.items():
        m = ch == k
        if not over:
            m &= g.id == 0
        g.fill(m, piece, v, flat=True)


def quad(x, y, pts):
    """mask of an outline in the x-y plane"""
    m = np.zeros(x.shape, bool)
    o = np.asarray(pts, float)
    for (x1, y1), (x2, y2) in zip(o, np.roll(o, -1, 0)):
        if y1 != y2:
            m ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return m


def storybook(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    RED, R2, R3, GO = "B83246", "DC5060", "8A2036", "F2C04A"
    lift = 0.0105 * ax ** 2
    # red leather cover with golden corners
    cv = quad(ax, y, [(-1, 12.4), (8, 13.6), (26.4, 9.6), (30.6, -9.4), (9, -14), (-1, -13)])
    q = z - lift
    m = cv & (q > -1.6) & (q < 0.7)
    g.fill(m, "Head", RED)
    edge = cv & ~(nd.binary_erosion(cv, np.ones((3, 3, 1))))
    g.fill(m & edge, col=R2)
    for cx, cy in [(26.6, 9.6), (30.6, -9.4)]:
        g.fill(m & (np.abs(ax - cx) + np.abs(y - cy) < 6.4), col=GO)
        g.fill(m & (np.abs(ax - cx) + np.abs(y - cy) < 6.4) & edge, col="FFE48C")
    # the pages: five leaves, every one a little shorter than the one below, like a fan
    th = 0.0
    for i in range(5):
        k = i / 4
        lf = quad(ax, y, [(1.0, 11.4 - 0.3 * i), (8, 12.0 - 0.3 * i), (24.4 - 3.0 * i, 8.4 + 0.45 * i), (28.2 - 2.5 * i, -7.6 - 0.45 * i), (9, -12.0 + 0.3 * i), (1.0, -11.0 + 0.3 * i)])
        up = 0.7 + (i + 1) * np.interp(ax, [0.8, 2.2, 5, 12, 30], [0.25, 0.85, 1.15, 1.05, 1.0])
        lo = 0.7 + i * np.interp(ax, [0.8, 2.2, 5, 12, 30], [0.25, 0.85, 1.15, 1.05, 1.0])
        p = lf & (q > lo - 0.6) & (q <= up)
        g.fill(p, "Head_page", "FFF6E0")
        rim = lf & ~nd.binary_erosion(lf, np.ones((3, 3, 1)))
        g.fill(p & rim, col="E2C48E")
        g.fill(p & rim & (i == 4), col="F2DCAE")
    pg = g.pick("_page$")
    top = pg & upper(g)
    g.fill(top & (ax < 2.4), col="E8CFA0")
    # lines of tiny writing, a red first letter and a picture
    w = np.floor((ax * 1.0 + np.floor(y / 2) * 3.7)) % 7
    txt = top & (ax > 5) & (ax < 13.6) & (np.floor(y) % 2 == 0) & (w > 0.5) & ((y > 4) | (y < -5)) & (np.abs(y) < 9.6)
    g.fill(txt, col="B08C6C", flat=True)
    g.fill(top & (ax > 11) & (ax < 13.6) & (y > 7) & (y < 10), col="E23A4E", flat=True)
    for i in range(1, 4):  # writing on the lower leaves too
        pass
    # wings
    wing = g.pick("^Head(_page)?$")
    for nm in ("", "_page"):
        b = g.pick(f"^Head{nm}$")
        for a, (lo, hi) in enumerate([(6.4, 14), (14, 22), (22, 99)]):
            g.id[b & (ax >= lo) & (ax < hi)] = g.piece(f"Wing1_{a}{nm}")
    # rounded back of the book with golden bands
    bk = (np.hypot(x / 4.6, (z + 0.6) / 2.6) < 1) & (y > -14) & (y < 12) & (z < 0.8)
    g.fill(bk, "Head_back", R3)
    g.fill(bk & (np.abs(np.abs(y + 1) - 8) < 0.8), col=GO)
    # head: a red leather snout with a friendly paper-coloured chin
    hd, v = loft(g, [(8, 1.4, 6.0, 3.0, 3.0), (12, 2.0, 7.6, 4.0, 3.8), (16, 2.0, 7.4, 3.8, 3.8), (19.4, 1.6, 5.6, 2.8, 3.2), (21.6, 1.2, 3, 1.6, 2)], "Head_face", RED, p=2.3)
    g.fill(hd & (v > 0.55), col=R2)
    g.fill(hd & (v < -0.1), col="FFF0D0")
    g.fill(hd & (v < -0.72), col="E8CFA0")
    # pop-up scene: castle, island, two waves
    CA = {"r": "E23A4E", "R": "FF7A7A", "s": "C9D4F0", "S": "F4F7FF", "d": "7A86B8", "k": "3A3F78", "y": "FFE36A", "f": "F2C04A"}
    card(g, [
        ".......ff......",
        ".......fff.....",
        ".......f.......",
        ".......r.......",
        "......rrR......",
        ".....rrrRR.....",
        ".r...rrrRR...r.",
        "rrR...sSs...rrR",
        "rrR...sky...rrR",
        ".sS...sSs...sS.",
        ".sk.sdsSsds.kS.",
        ".sSssssSSsssSS.",
        ".sSsksskkssksS.",
        ".sSsssskksssSS.",
        ".sSsssskksssSS."], CA, -7.4, 5.6, "Head_popup", 3, k_=1.35)
    IS = {"g": "5CC870", "G": "9CE88C", "t": "2F9A5C", "b": "8A5A3C", "s": "F8DDA0"}
    card(g, [
        "..t.............t..",
        ".tGt...........tGt.",
        ".ttt...GGGGG...ttt.",
        "..b..GGgggggGG..b..",
        ".GGGGggggggggGGGGg.",
        "ggggggggsssggggggg.",
        "gggggggssssssgggggg"], IS, -3.2, 5.0, "Head_popup", 3, k_=1.15)
    WA = {"w": "FFFFFF", "b": "3E8CE8", "c": "7CC4FF"}
    card(g, [
        "..ww...ww...ww...ww..",
        ".wccw.wccw.wccw.wccw.",
        "wccccwccccwccccwccccw",
        "ccccccccccccccccccccc",
        "ccccccccccccccccccccc"], WA, 1.4, 6.6, "Head_popup", 2)
    card(g, [
        "..ww...ww...ww..",
        ".wbbw.wbbw.wbbw.",
        "wbbbbwbbbbwbbbbw",
        "bbbbbbbbbbbbbbbb",
        "bbbbbbbbbbbbbbbb"], WA, 6.0, 4.8, "Head_popup", 2)
    # a long ribbon for a tail
    P = smooth([(0, -11, 0.4), (0, -17, 1.6), (0, -23, -0.4), (0, -29, 1.4), (0, -36, 4.4)], 12)
    zc = np.interp(-y, -P[:, 1], P[:, 2])
    rb = (ax < 2.7) & (y < -11) & (y > -36 + 3.0 * (1 - ax / 2.7)) & (np.abs(z - zc) < 0.95)
    for a, (lo, hi) in enumerate([(-19, -11), (-27, -19), (-99, -27)]):
        g.fill(rb & (y >= lo) & (y < hi) & (g.id == 0), f"Tail1_{a}", "F03A54")
    t = g.pick("^Tail1")
    g.fill(t & (ax > 1.7), col="FF8A94")
    g.fill(t & (ax < 0.6) & (np.floor(y) % 4 == 0), col=GO)
    # eyes with round reading glasses
    d = np.array([0.42, 0.66, 0.62])
    d /= np.linalg.norm(d)
    c = np.array([4.9, 15.4, 5.4])
    globe(g, c, 3.5, d, "4A9AF0", rim=R3, wide=1.1)
    qv = np.stack([x, y, z], -1) - (c + d * 1.5)
    al = qv @ d
    rr = np.linalg.norm(qv - al[..., None] * d, axis=-1)
    g.fill((np.abs(rr - 4.1) < 0.62) & (np.abs(al) < 0.75) & (x > 0.2), "Head_glasses", "FFD45A")
    g.tube([(0, 18.4, 7.0), (1.6, 17.9, 6.8)], 0.7, "Head_glasses", "FFD45A")
    g.tube([(8.6, 13.4, 6.4), (8.8, 9.6, 5.6)], 0.7, "Head_glasses", "FFD45A", over=False)
    f = g.pick("_face$") & g.skin()
    g.fill(f & (y > 13) & (np.abs(z - (0.0 + 0.035 * x * x)) < 0.56) & (ax < 6), col="5A1426")
    g.fill(f & (np.hypot(ax - 6.2, (z - 0.2) * 1.1) < 1.3) & (y > 14), col="FF9CA4")
    both(g, (("Wing1_", "Wing2_"),))


# ------------------------------------------------------------------------------------------------ Mermaid Manatee
def manatee(g):
    x, y, z = g.centres()
    ax = np.abs(x)
    GR, G2, G3, GL = "9FA9B8", "B9C2CF", "7C879C", "D3D9E2"
    HA, H2, H3 = "FF6A44", "FF9A6A", "D63E30"
    TQ, T2, T3 = "2FC4A8", "8CF4DC", "178C8C"
    an = np.arctan2(x, y)
    R = np.hypot(x, y)
    # the rock
    zs = np.floor(z / 3) * 3 + 1.5
    rk = np.interp(zs, [-23, -17, -12, -8], [17.8, 17.4, 15.6, 12.4]) + 1.3 * np.cos(3 * an + 0.6 + zs * 0.13) + 0.9 * np.cos(7 * an + zs)
    m = (z > -22) & (z < -6) & (R < rk)
    g.fill(m, "Head_rock", "6E7488")
    g.fill(m & (z > zs + 0.5) & upper(g), col="8E95AA")
    g.fill(m & (z < -19), col="4A4E66")
    g.fill(m & (z > -9.4), col="7CC46A")
    g.fill(m & (z <= -9.4) & (z > -12) & (np.cos(9 * an) > 0.1), col="5AA858")
    # chubby body
    k = np.array([(-9, 10), (-5, 12.6), (1, 13.4), (7, 12.2), (12, 10.4), (17, 9)], float)
    rad = PchipInterpolator(k[:, 0], k[:, 1])(np.clip(z, -9, 17))
    bd = (z >= -9) & (z <= 17) & (x ** 2 + (y / 0.88) ** 2 <= rad ** 2)
    g.fill(bd, "Head_body", GR)
    g.fill(bd & (y > 0) & (np.hypot(x / 8.6, (z - 4) / 9) < 1), col=GL)
    g.fill(bd & (y > 0) & (np.hypot(x / 8.6, (z - 4) / 9) >= 0.86) & (np.hypot(x / 8.6, (z - 4) / 9) < 1), col=G2)
    # head with a big soft muzzle
    hd = g.ball((0, 1.0, 22.6), (10.2, 9.4, 9.0), "Head", GR)
    g.fill(hd & (z > 29), col=G2)
    lip = g.ball((0, 9.4, 13.8), (5.2, 4.2, 2.6), "Head_lip", "FF7F96")
    g.fill(lip & (z < 12.6), col="E05C78")
    mz = g.ball((4.3, 9.4, 18.0), (5.4, 5.0, 4.6), "Head_muzzle", GL)
    g.ball((0, 9.0, 20.2), (3.8, 4.4, 3.6), "Head_muzzle", GL)
    # hair: a cap with a parting, long waves down both sides
    qx = ((x / 12.4) ** 2 + ((y + 1.4) / 11.4) ** 2 + ((z - 24) / 11.4) ** 2 <= 1)
    face = (y > 0.5) & (z < 31.6 - 0.030 * x * x - np.where(ax < 1, 0, 0.0)) & (ax < 9.4)
    hc = qx & ~face & (z > 12)
    g.fill(hc & (g.id == 0) | (hc & hd & (z > 26) & ~face), "Head_hair", HA)
    for P, r, c in [
        ([(3, 5.4, 33), (8.4, 6.4, 30.6), (11.6, 6.4, 24), (11.0, 7.6, 17), (13.4, 7.6, 10.4), (11.8, 8.6, 4), (14.4, 7.0, -2.6), (13.4, 7.4, -8)], [2.6, 3.2, 3.6, 3.7, 3.7, 3.4, 2.8, 1.2], HA),
        ([(8, -2, 30), (13.6, -1, 24), (13, -1, 15), (16.4, -0.6, 7), (14.6, 0, -1), (17.6, 0, -8)], [3.8, 4.4, 4.6, 4.4, 3.8, 1.6], H3),
        ([(6, -8, 28), (9, -10, 16), (7.6, -11, 6), (9.4, -11, -6)], [4.6, 5.2, 5.0, 3.0], HA),
        ([(0, -8, 30), (0, -11, 16), (0, -11, 4), (0, -11, -7)], [5, 5.6, 5.4, 3.4], H3),
    ]:
        w, t, s = rope(g, P, r, "Head_hair", None, over=False)
        u = np.zeros(g.shape)
        lf = smooth(P, 14)
        px = np.interp(z, lf[::-1, 2], lf[::-1, 0])
        g.fill(w, col=c)
        g.fill(w & (np.abs(x - px + 1.0) < 1.1), col=H2)
        g.fill(w & (x - px > 1.8), col=H3 if c == HA else "B82E2C")
    ha = g.pick("_hair$")
    g.fill(ha & (z > 27) & (np.floor((ax + (z - 27) * 0.35) / 1.6) % 4 == 0), col=H3)
    g.fill(ha & (z > 27) & (np.floor((ax + (z - 27) * 0.35) / 1.6) % 4 == 2), col=H2)
    # string of pearls
    for f in np.linspace(0, 1.36, 6):
        c = (10.4 * math.sin(f), 9.6 * math.cos(f) + 0.2, 10.4 + 3.0 * (1 - math.cos(f)))
        b = g.ball(c, 1.45, "Head_pearl", "FFFFFF")
        g.fill(b & (z < c[2] - 0.5), col="D8C8E8")
    # little details of the face
    g.fill(g.pick("_muzzle$") & g.skin() & (np.hypot(ax - 1.7, (z - 22.0)) < 0.95) & (y > 9), col="4A5268")
    g.fill(g.pick("_muzzle$") & g.skin() & (ax < 0.6) & (y > 10) & (z < 19.6), col="98A2B4")
    for a, b in [(3.4, 19.6), (5.6, 18.4), (3.8, 16.8), (6.0, 16.2)]:
        q = np.where(g.pick("_muzzle$") & g.skin() & (y > 9), (ax - a) ** 2 + (z - b) ** 2, 1e9)
        g.fill(q == q.min(), col="66708A", flat=True)
    g.fill(hd & g.skin() & (np.hypot((ax - 8.0) * 0.9, z - 20.6) < 1.7) & (y > 2), col="FFA6B4")
    # kelp on the rock
    for a, L in [(1.15, 8), (1.5, 11)]:
        q = lambda r_, h, w=0.0: (r_ * math.sin(a + w), r_ * math.cos(a + w), h)  # noqa: E731
        rope(g, [q(18.4, -22), q(20.6, -18), q(18.8, -22 + L * 0.8, 0.05), q(21, -22 + L * 1.3)], [1.3, 1.3, 1.1, 0.6], "Head_kelp", "3EA860", over=False)
    both(g)
    # her tail, all to one side: turquoise scales and a wide round fin
    hips = bd & (z < 1.4 - 0.05 * ax ** 1.5)
    P = [(-1, 4.6, -5), (-8, 8.6, -9.0), (-14, 10, -11.4), (-20, 9.4, -9.6), (-24, 7.6, -4)]
    m, t, s = rope(g, P, [10.0, 8.2, 6.2, 4.4, 3.2], "Tail1_0", TQ)
    g.id[m & (t > 0.58)] = g.piece("Tail1_1")
    g.fill(hips, "Tail1_0", TQ)
    sc = m | hips
    a = np.where(m, t * 42, 0) + np.where(m, 0, (1.4 - z) * 1.0)
    # scales as rows of little arches, counted in voxels (seen from the front)
    I, _, K = np.meshgrid(*[np.arange(k) for k in g.shape], indexing="ij")
    row = K // 3
    u, v = (I + 2 * (row % 2)) % 4, K % 3
    g.fill(sc & (((v == 0) & (u % 3 > 0)) | ((v == 1) & (u % 3 == 0))), col="1FA391")
    g.fill(sc & (v == 1) & (u == 1) & (row % 3 == 0), col=T2)
    belt = g.skin() & hips & ~m & (z > -0.4 - 0.05 * ax ** 1.5)
    g.fill(belt, col="FFD45A")
    F = [(3, -1), (6, 5), (12, 9.4), (13, 15), (7, 16.4), (1.6, 13.4), (0, 10.6), (-1.6, 13.4), (-7, 16.4), (-13, 15), (-12, 9.4), (-6, 5), (-3, -1)]
    fin(g, (-23.6, 7.6, -5), (0.86, 0.1, 0.42), (-0.42, 0, 0.9), F, "Tail1_1_fin", TQ, thick=2, rim=T2, rays=11, raycol=T3)
    # one flipper on the hip, the other one holds a shell mirror
    rope(g, [(-10, 3, 12), (-16.4, 7, 7), (-14.4, 11, 1.6), (-9, 12.6, 0)], [3.6, 3.5, 3.0, 2.0], "Head_arm", GR)
    rope(g, [(10, 3, 12), (16, 8.4, 8), (20.6, 12, 11), (22, 13, 16)], [3.6, 3.5, 3.1, 2.4], "Head_arm", GR)
    for c in ((-9, 13.6, 1.2), (-7.6, 13.6, -0.6)):
        g.ball(c, 0.7, "Head_arm", GL)
    g.tube([(22, 14.4, 13), (22, 14.4, 20)], 1.1, "Head_mirror", "FFD45A")
    r, an2 = np.hypot(x - 22, z - 26.4), np.arctan2(x - 22, z - 26.4)
    sh = (np.abs(y - 14.4) < 1.3) & (r < 7.2 + 0.7 * np.cos(9 * an2)) & (z > 19.6)
    g.fill(sh, "Head_mirror", "FFB4C8")
    g.fill(sh & (np.cos(9 * an2) < -0.5), col="F082A4")
    gl = sh & (r < 4.7)
    g.fill(gl, col="A8E8FF", flat=True)
    g.fill(gl & (np.abs((x - 22) - (z - 26.4) - 1.0) < 1.0), col="FFFFFF", flat=True)
    g.fill(sh & (r >= 4.7) & (r < 5.7), col="FFD45A")
    # a starfish in her hair
    c = np.array([8.0, 8.4, 31.6])
    n = np.array([0.34, 0.8, 0.46])
    n /= np.linalg.norm(n)
    u = np.cross([0, 0, 1.0], n)
    u /= np.linalg.norm(u)
    w = np.cross(n, u)
    for i in range(5):
        f = i * 2 * math.pi / 5 + math.pi / 2
        g.tube([c, c + (u * math.cos(f) + w * math.sin(f)) * 5.0], [2.0, 0.8], "Head_star", "FFC83C")
    g.ball(c + n * 1.2, 1.3, "Head_star", "FFF0A0")


def manatee_face(g):
    x, y, z = g.centres()
    e = g.pick("^Eye$")
    if not e.any():
        return
    for s in (1, -1):
        q = np.argwhere(e & (x * s > 0))
        o = np.abs(g.lo[0] + (q[:, 0] + 0.5) * g.h).max()
        t, f = g.lo[2] + (q[:, 2].max() + 0.5) * g.h, g.lo[1] + (q[:, 1].max() + 0.5) * g.h
        for a, b in [((o - 1.6, t + 1), (o - 1.0, t + 2)), ((o + 0.4, t + 0.4), (o + 1.6, t + 1.4)), ((o + 1, t - 1), (o + 2.2, t - 0.4))]:
            g.tube([(s * a[0], f, a[1]), (s * b[0], f, b[1])], 0.52, "Head_lash", "2A2440")


TWEAKS = {
    "Moo-Moon Cowfish": hand("side", (-19, -31, -17), (19, 20, 23), cowfish, eye2(9, 8.6, 3.2, 3.9, iris="7A5AE0"), last=cowfish_face, tones=SOFT),
    "Spyglass Squid": hand("side", (-22, -31, -23), (22, 28, 21), spyglass, False, last=spyglass_eye, tones=CLEAN),
    "Pop-Pop Turtle": hand("side", (-26, -23, -8), (26, 29, 43), popturtle, eye2(8, 19.6, 5.4, 3.4, iris="3A5CC8"), res=50, tones=CLEAN),
    "Umbrella Jelly": hand("front", (-22, -22, -30), (22, 22, 22), umbrella, eye2(4.7, 17, 5.6, 2.9, (0, 1, 0), iris="4A9AF0", lid=0.5), last=umbrella_face, tones=CLEAN),
    "Eclipse Penguin": hand("front", (-31, -16, -10), (31, 18, 52), penguin, eye2(4.8, 9, 34.6, 3.4, (0, 1, 0), iris="3FA0F0"), last=penguin_face, res=62, tones=CLEAN),
    "Vampire Squid": hand("front", (-25, -25, -16), (25, 25, 42), vampire, eye2(5.8, 9, 21, 3.9, (0, 1, 0), iris="6FD8F0"), last=vampire_face, res=42, tones={**CLEAN, "crease": 0, "edge": 0, "light": 0.5}),
    "Merry-Go-Seahorse": hand("side", (-13, -16, -27), (13, 23, 36), carousel, eye2(5.6, 7.6, 17.6, 3.4, iris="FF6EB0"), res=63, tones=CLEAN),
    "Nebula Dancer": hand("side", (-24, -41, -16), (24, 18, 46), dancer, eye2(8, 8.2, 30.8, 3.4, iris="8A5CF8"), last=dancer_face, res=62, tones={**CLEAN, "crease": 0}),
    "Storybook Ray": hand("top", (-32, -38, -6), (32, 23, 26), storybook, False, res=64, tones=CLEAN),
    "Mermaid Manatee": hand("front", (-38, -17, -23), (38, 20, 39), manatee, eye2(6.8, 8, 25.0, 1.9, (0, 1, 0)), last=manatee_face, res=76, tones=CLEAN),
}
