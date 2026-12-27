"""The Uncommon fish, sculpted by hand from voxels (all but the four odd ones of World 3).

First a small kit (loft, plate, rod, studs, cut ...), then one function per fish, TWEAKS at the end.
A fish is built from pieces called Body and BodyFin; `cut` turns those into Head, Spine1_0, Spine1_1 ... from nose to tail."""
import math
import re

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator

INK = "14121E"
WHITE = "FFFFFF"


# ------------------------------------------------------------------------------------------------ kit
def rgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


def mix(a, b, t):
    c = rgb(a) + (rgb(b) - rgb(a)) * t
    return "%02X%02X%02X" % tuple(int(round(v)) for v in c)


def idx(g):
    return np.meshgrid(*[np.arange(s) for s in g.shape], indexing="ij")


class Body:
    pass


def loft(g, keys, name="Body", col="888888", p=2.3, x0=0.0):
    """a body along y. keys: (y, middle z, up, down, half width) from tail to nose or the other way round.
    gives back m = mask, v = height on the body (-1 belly .. 1 back), s = how far sideways (0 .. 1)"""
    k = np.array(sorted(keys), float)
    x, y, z = g.centres()
    yy = y[0, :, 0]
    f = [PchipInterpolator(k[:, 0], k[:, i])(np.clip(yy, k[0, 0], k[-1, 0]))[None, :, None] for i in range(1, 5)]
    dz = z - f[0]
    b = Body()
    b.v = dz / np.maximum(np.where(dz > 0, f[1], f[2]), 1e-6)
    b.s = np.abs(x - x0) / np.maximum(f[3], 1e-6)
    b.m = (b.s ** p + np.abs(b.v) ** p <= 1) & (y >= k[0, 0]) & (y <= k[-1, 0])
    g.fill(b.m, name, col)
    return b


def smooth(pts, n=6, closed=True):
    """rounds an outline or a path (Catmull-Rom)"""
    p = np.asarray(pts, float)
    out = []
    N = len(p)
    for i in range(N if closed else N - 1):
        if closed:
            a, b, c, d = p[i - 1], p[i], p[(i + 1) % N], p[(i + 2) % N]
        else:
            a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, N - 1)]
        for t in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


def inside(u, v, o):
    m = np.zeros(u.shape, bool)
    for (a1, b1), (a2, b2) in zip(o, np.roll(o, -1, 0)):
        if b1 != b2:
            m ^= ((b1 > v) != (b2 > v)) & (u < (a2 - a1) * (v - b1) / (b2 - b1) + a1)
    return m


def plate(g, at, u, v, outline, name, cols, thick=1.0, rays=3.2, rim=None, root=(0, 0), round_=True, over=False, ray=None, tone=-0.5, start=0.3, **kw):
    """a thin fin in any plane: outline in (u, v) from the point `at`. Its colours run from the root to the tip (cols),
    with rays that fan out from `root` and a rim along the outer edge."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    u = u / np.linalg.norm(u)
    v = v - u * (u @ v)
    v = v / np.linalg.norm(v)
    n = np.cross(u, v)
    q = np.stack(g.centres(), -1) - np.asarray(at, float)
    a, b, c = q @ u, q @ v, q @ n
    o = smooth(outline) if round_ else np.asarray(outline, float)
    m = inside(a, b, o) & (np.abs(c) <= g.h * 0.5 * thick * np.abs(n).sum() + 1e-9)
    if not over:
        m &= g.id == 0
    if not m.any():
        return m
    da, db = a - root[0], b - root[1]
    d = np.hypot(da, db)
    lo, hi = d[m].min(), d[m].max()
    t = np.clip((d - lo) / max(hi - lo, 1e-9), 0, 1)
    cols = [cols] if isinstance(cols, str) else cols
    g.fill(m, name, cols[0], mat=0, tone=0, flat=False, **{k: w for k, w in kw.items() if k not in ("mat", "flat", "tone")})
    for i, cc in enumerate(cols):
        g.fill(m & (t >= i / len(cols)), name, cc)
    if kw.get("mat"):
        g.fill(m, name, mat=kw["mat"])
    if rays:
        ang = np.arctan2(db, da)
        mid = np.arctan2(db[m].mean(), da[m].mean())
        ang = (ang - mid + math.pi) % (2 * math.pi) - math.pi
        k = ang * (lo + 0.65 * (hi - lo)) / (rays * g.h)
        r = m & (np.floor(k * 1.0 + 0.5) != np.floor(k + 0.5 - 1 / rays)) & (t > 0.08)
        if ray:
            g.fill(r, name, ray)
        else:
            g.tone[r] = tone
    if rim:
        f = m | (g.id > 0)
        k = np.ones((3, 3, 3))
        full = nd.convolve(f.astype(float), k, mode="constant")
        edge = inside(a, b, o) & ~inside(a + da / np.maximum(d, 1e-9) * g.h * 1.15, b + db / np.maximum(d, 1e-9) * g.h * 1.15, o)
        g.fill(m & edge & (t > start), name, rim, tone=0)
        del full
    return m


def fin(g, outline, name, cols, x=0.0, **kw):
    """a fin in the middle plane: outline in (y, z)"""
    r = kw.pop("root", None)
    if r is None:
        r = np.asarray(outline, float).mean(0)
    return plate(g, (x, 0, 0), (0, 1, 0), (0, 0, 1), outline, name, cols, root=r, **kw)


def rod(g, pts, r, name, col, over=True, caps=None, **kw):
    """a tube, quick also when there are many. r: a number or one per point. caps: colour of the last part"""
    p = np.asarray(pts, float)
    rr = np.maximum(np.broadcast_to(np.asarray(r, float), len(p)), 0.56 * g.h)
    lo = np.maximum(g.at(*(p.min(0) - rr.max())) - 1, 0)
    hi = np.minimum(g.at(*(p.max(0) + rr.max())) + 2, g.shape)
    if (hi <= lo).any():
        return np.zeros(g.shape, bool)
    ax = [g.lo[k] + (np.arange(lo[k], hi[k]) + 0.5) * g.h for k in range(3)]
    q = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    m = np.zeros(q.shape[:3], bool)
    for a, b, ra, rb in zip(p[:-1], p[1:], rr[:-1], rr[1:]):
        if max(ra, rb) < 0.62 * g.h:
            continue
        ab = b - a
        t = np.clip(((q - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        m |= np.linalg.norm(q - a - t[..., None] * ab, axis=-1) <= ra + (rb - ra) * t
    out = np.zeros(g.shape, bool)
    out[tuple(slice(l, h) for l, h in zip(lo, hi))] = m
    # the middle line, pixel by pixel and face to face, so a thin rod never falls apart
    last = None
    for a, b in zip(p[:-1], p[1:]):
        for t in np.linspace(0, 1, max(int(np.linalg.norm(b - a) / g.h * 4), 1) + 1):
            c = np.floor((a + (b - a) * t - g.lo) / g.h).astype(int)
            if (c < 0).any() or (c >= g.shape).any():
                last = None
                continue
            if last is not None:
                q = last.copy()
                for k in np.argsort(-np.abs(b - a)):
                    q[k] = c[k]
                    out[tuple(q)] = True
            out[tuple(c)] = True
            last = c
    if not over:
        out &= g.id == 0
    if name:
        g.fill(out, name, col, mat=kw.get("mat", 0), flat=kw.get("flat", False), tone=kw.get("tone", 0))
    return out


def fib(n):
    """n directions, evenly spread over a ball"""
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    a = i * math.pi * (3 - math.sqrt(5))
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), z, r * np.sin(a)], 1)


def surface(g, c, d, far=3.0):
    """where a line from c along d leaves the solid"""
    c, d = np.asarray(c, float), np.asarray(d, float) / np.linalg.norm(d)
    t = np.arange(0, far, g.h * 0.5)
    i = g.at(0, 0, 0)
    p = c + t[:, None] * d
    i = np.floor((p - g.lo) / g.h).astype(int)
    ok = ((i >= 0) & (i < np.array(g.shape))).all(1)
    s = np.zeros(len(t), bool)
    s[ok] = g.id[tuple(i[ok].T)] > 0
    k = np.nonzero(s)[0]
    return p[k.max()] if len(k) else c


def cut(g, joints, limb="Spine1", names="Body"):
    """Body and BodyFin become Head, Spine1_0, Spine1_1 ... at these y places"""
    y = g.centres()[1]
    j = sorted(joints, reverse=True)
    k = np.zeros(g.shape, int)
    for q in j:
        k += y < q
    for suffix, tail in (("", ""), ("Fin", "_fin")):
        m = g.pick(f"^{names}{suffix}$")
        for s in np.unique(k[m]):
            g.fill(m & (k == s), "Head" + ("_skin" if not tail else "_fin") if s == 0 else f"{limb}_{s - 1}{tail}")


def tops(g):
    """solid voxels with nothing above them"""
    s = g.id > 0
    return s & ~np.roll(s, -1, 2)


def scale_rows(g, m, tone=-0.45, sy=5, sz=3):
    """little arcs in rows, like roof tiles"""
    i, j, k = idx(g)
    row = k // sz
    a = (j + (row % 2) * (sy // 2) + (k % sz == 0)) % sy
    g.tone[m & (a == 0)] += tone


def dots(g, m, centres, r, col, tone=None, **kw):
    """round spots on the skin; r: a number or one per spot"""
    x, y, z = g.centres()
    for i, c in enumerate(centres):
        q = r[i] if hasattr(r, "__len__") else r
        g.fill(m & ((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2 <= q * q), col=col, tone=tone, **kw)


def spots_on(g, m, c, dirs, r, col, **kw):
    dots(g, m, [surface(g, c, d) for d in dirs], r, col, **kw)


def socket(g, c, r, name, col, depth=0.3, **kw):
    """a flat round patch on the side of the head for an eye (x > 0, mirror later)"""
    x, y, z = g.centres()
    d = (np.abs(y - c[1]) ** 2.5 + np.abs(z - c[2]) ** 2.5) ** 0.4
    m = (d <= r) & (x <= c[0]) & (x >= c[0] - depth)
    g.fill(m, name, col, **kw)
    g.clear((d <= r) & (x > c[0]) & (x < c[0] + depth) & (g.id > 0))
    return m


def two(x, y, z, r):
    return [((x, y, z), r, (1, 0, 0)), ((-x, y, z), r, (-1, 0, 0))]


def sprite(n):
    """one eye, n x n pixels: [row from below][column from the back]. 0 nothing, 1 white, 2 iris, 3 lower iris, 4 pupil, 5 shine"""
    e = np.ones((n, n), int)
    for u in (0, n - 1):
        for v in (0, n - 1):
            e[u, v] = 0
    if n >= 9:
        for u, v in ((0, 1), (1, 0)):
            for q in (e, e[::-1], e[:, ::-1], e[::-1, ::-1]):
                q[u, v] = 0
    e[1:-1, 1:-1] = 2
    e[1:1 + max((n - 2) // 3, 1), 1:-1] = 3
    if n >= 8:
        for u in (1, n - 2):
            for v in (1, n - 2):
                e[u, v] = 1
    p = {4: 2, 5: 2, 6: 3, 7: 3, 8: 4, 9: 5, 10: 5, 11: 6}.get(n, max(n // 2, 1))
    lo = (n - p + 1) // 2
    e[lo:lo + p, lo:lo + p] = 4
    if p >= 5:
        for u in (lo, lo + p - 1):
            for v in (lo, lo + p - 1):
                e[u, v] = 2 if u > lo else 3
    w = 2 if n >= 8 else 1
    at = lo + p - w - (1 if p >= 5 else 0)
    e[at:at + w, at:at + w] = 5
    return e


def paint_eyes(g, tw):
    """stamps the eyes of `tw` = {at: [(middle, radius, look)], iris, white, pupil, lid: (rows, colour)} as neat pixel sprites.
    Eyes on the side go round the corner, so the fish also looks at you from the front."""
    eid = g.piece("Eye")
    mid = int(g.at(0, 0, 0)[0])
    for n_, (c, r, look) in enumerate(tw["at"]):
        ax = int(np.argmax(np.abs(look)))
        sg = 1 if look[ax] > 0 else -1
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        c = np.array(c, float)
        flip = c[0] < 0
        cc = np.abs(c) * [1, 0, 0] + c * [0, 1, 1]  # worked out on the side x > 0, so both sides are equal
        iris = tw["iris"][n_] if isinstance(tw["iris"], (list, tuple)) else tw["iris"]
        n = max(int(round(2.16 * r / g.h)), 4)
        e = sprite(n)
        lid, lidcol = tw.get("lid", (0, None))
        pal = {1: rgb(tw.get("white", WHITE)), 2: rgb(mix(iris, "101020", 0.22)), 3: rgb(mix(iris, "FFFFFF", 0.16)), 4: rgb(tw.get("pupil", INK)), 5: rgb(WHITE)}
        sa = math.floor((cc[a] - g.lo[a]) / g.h - n / 2 + 0.5)
        sb = math.floor((cc[b] - g.lo[b]) / g.h - n / 2 + 0.5)
        plane = int(np.floor((cc[ax] - g.lo[ax]) / g.h))
        for u in range(n):
            for v in range(n):
                k = e[u, v]
                if not k:
                    continue
                w = [0, 0, 0]
                w[a], w[b] = sa + v, (sb + u if ax != 2 else sb + n - 1 - u)
                if ax != 0 and flip:  # same picture on both sides, only moved
                    w[0] = 2 * mid - (sa + n - 1) + v
                if ax == 0:
                    pl, step = (2 * mid - plane, -1) if flip else (plane, 1)
                else:
                    pl, step = plane, sg
                col = pal[k]
                hide = u >= n - lid * n
                if hide and lidcol:
                    col = rgb(lidcol)
                for q in range(-4, 5):  # clear what stands in front, fill what is missing behind
                    t = list(w)
                    t[ax] = pl + q * step
                    if not (0 <= t[ax] < g.shape[ax]):
                        continue
                    t = tuple(t)
                    if q > 0:
                        g.id[t] = 0
                        g.mat[t] = 0
                    elif q == 0:
                        g.id[t], g.col[t], g.flat[t], g.mat[t], g.tone[t] = eid, col, True, 0, 0
                    elif q >= -2 and ax == 0 and v == max(i for i in range(n) if e[u, i]) and not g.id[t[0], t[1] + 1, t[2]] and tw.get("wrap", True):
                        row = max((x for x in e[u] if x != 5), key=lambda x: x)
                        g.id[t], g.col[t], g.flat[t], g.mat[t], g.tone[t] = eid, pal[row] if not (hide and lidcol) else col, True, 0, 0
                    elif not g.id[t] and q >= (-2 if ax == 0 else -1):
                        g.id[t], g.col[t], g.flat[t], g.mat[t], g.tone[t] = eid, pal[1], True, 0, 0


def pix(g, m, a, b, ca, cb, n, col, **kw):
    """a neat pixel spot, n cells across, on the axes a and b (0 x, 1 y, 2 z)"""
    i = idx(g)
    sa = math.floor((ca - g.lo[a]) / g.h - n / 2 + 0.5)
    sb = math.floor((cb - g.lo[b]) / g.h - n / 2 + 0.5)
    da, db = i[a] - sa, i[b] - sb
    q = (da >= 0) & (da < n) & (db >= 0) & (db < n)
    if n >= 4:
        q &= ~(((da == 0) | (da == n - 1)) & ((db == 0) | (db == n - 1)))
    g.fill(m & q, col=col, **kw)


def shell(g, m, k=1):
    """the empty cells right around a mask"""
    return nd.binary_dilation(m, iterations=k) & (g.id == 0)


def smile(g, y0, z0, wide, up=0.06, col="5A1E2A", thick=0.5, name=r"^(Body|Head)"):
    """a mouth line round the front of the face: skin in front of y0, near height z0, corners `up` higher"""
    x, y, z = g.centres()
    m = g.pick(name) & g.skin() & (y > y0) & (np.abs(x) <= wide)
    g.fill(m & (np.abs(z - (z0 + up * (x / max(wide, 1e-6)) ** 2)) <= g.h * thick), col=col, flat=True)


def cheeks(g, x0, y0, z0, r, col="FF8FA0"):
    x, y, z = g.centres()
    g.fill(g.pick("^(Body|Head)") & g.skin() & ((np.abs(x) - x0) ** 2 + (y - y0) ** 2 + (z - z0) ** 2 <= r * r), col=col, tone=0)


CLEAN = {"grain": 0.35, "scales": 0, "rays": 0, "dither": 0.35, "light": 1.25, "calm": 0.9}


# ------------------------------------------------------------------------------------------------ puffers
def round_body(r, L, tail=-1.0, dn=1.0, stalk=0.13):
    """keys for loft: a ball of a fish with a tail stalk. r = half height, L = half length"""
    k = []
    for t in np.linspace(-0.93, 1, 12):
        q = math.sqrt(max(1 - t * t, 0.0))
        k.append((t * L, 0, r * q + 0.02, r * q * dn + 0.02, r * q + 0.02))
    k[0] = (k[0][0], 0.02, max(k[0][2], stalk * 1.6), max(k[0][3], stalk * 1.6), max(k[0][4], stalk * 1.4))
    k.append((tail, 0.04, stalk, stalk, stalk * 0.8))
    return k


def pufferfish(g):
    x, y, z = g.centres()
    b = loft(g, round_body(0.62, 0.74, -1.0, 1.08), col="FFC62E")
    sk = b.m
    g.fill(sk & (b.v > 0.45), col="F2A81E")
    g.fill(sk & (b.v < -0.12), col="FFF6DA")
    g.fill(sk & (np.abs(b.v + 0.12) < 0.07), col="FFE28A")
    # brown spots on the back, in rows
    back = sk & (b.v > 0.05)
    spots = [(0.0, 0.12, 1.0), (0.0, -0.45, 1.0), (0.55, 0.0, 1.0), (0.5, -0.62, 0.8), (1.0, -0.25, 0.5), (0.28, 0.6, 0.95), (1.0, -0.75, 0.25), (0.0, -1.2, 0.8)]
    pts = [surface(g, (0, 0, 0), d) for d in spots]
    dots(g, back, pts, [0.13, 0.12, 0.13, 0.11, 0.12, 0.09, 0.09, 0.11], "8A5524")
    for d in fib(64):
        p = surface(g, (0, 0, 0), d)
        if p[1] < -0.66 or (p[1] > 0.3 and p[2] > -0.32) or d[0] < -0.02:
            continue
        rod(g, [p, p + d * 0.085], 0.01, "Body", "FFFFFF" if p[2] < -0.05 else "FFE07A", tone=0.4)
    fin(g, [(-0.42, 0.42), (-0.62, 0.86), (-0.86, 0.92), (-0.98, 0.72), (-0.86, 0.2)], "BodyFin", ["EE8A1A", "FFA826", "FFC040"], rim="8A5524", root=(-0.4, 0.1), thick=1)
    fin(g, [(-0.5, -0.4), (-0.68, -0.72), (-0.9, -0.74), (-0.96, -0.5), (-0.84, -0.1)], "BodyFin", ["EE8A1A", "FFA826", "FFC040"], rim="8A5524", root=(-0.45, -0.05))
    fin(g, [(-0.94, 0.12), (-1.2, 0.36), (-1.48, 0.44), (-1.56, 0.04), (-1.48, -0.36), (-1.2, -0.28), (-0.94, -0.06)], "BodyFin", ["EE8A1A", "FFA826", "FFC040"], rim="8A5524", root=(-0.75, 0.04), thick=2.2)
    plate(g, (0.52, -0.06, -0.12), (0.62, -0.62, 0.0), (0.0, 0.0, 1), [(-0.05, 0.12), (0.2, 0.28), (0.42, 0.22), (0.48, 0.0), (0.4, -0.2), (0.18, -0.22), (-0.05, -0.1)], "Fin_pectoral_L", ["EE8A1A", "FFA826", "FFC040"], rim="8A5524", root=(-0.2, 0), thick=1.4)
    # a pouting beak
    g.ball((0, 0.76, -0.1), (0.2, 0.12, 0.13), "Body", "FF9C7A")
    g.box((-0.1, 0.8, -0.13), (0.1, 0.93, -0.03), "Body", "FFFFFF", flat=True)
    g.box((-0.012, 0.8, -0.13), (0.012, 0.93, -0.03), "Body", "B9B2A8", flat=True)
    socket(g, (0.5, 0.44, 0.18), 0.23, "Body", "FFD95E", 0.4)
    cheeks(g, 0.42, 0.55, -0.12, 0.12, "FF9C7A")
    g.mirror()
    cut(g, [-0.62, -0.82, -1.04])


def porcupinefish(g):
    b = loft(g, [(-1.05, 0.04, 0.1, 0.1, 0.08), (-0.8, 0.03, 0.17, 0.16, 0.15), (-0.55, 0.0, 0.34, 0.34, 0.34), (-0.2, 0, 0.5, 0.54, 0.52), (0.15, 0, 0.55, 0.58, 0.57), (0.5, 0.02, 0.48, 0.48, 0.52), (0.75, 0.0, 0.32, 0.34, 0.4), (0.88, -0.04, 0.17, 0.19, 0.24), (0.94, -0.04, 0.05, 0.05, 0.08)], col="C89C5C")
    m = b.m
    x, y, z = g.centres()
    g.fill(m & (b.v > 0.5), col="A87A40")
    g.fill(m & (b.v < -0.2), col="FFF4DC")
    g.fill(m & (np.abs(b.v + 0.22) < 0.08), col="E6CB9A")
    # dark saddles
    pts = [surface(g, (0, 0, 0), d) for d in [(0, 0.05, 1), (0.9, 0.05, 0.55), (0, -0.75, 1), (0.75, -0.75, 0.35)]]
    dots(g, m & (b.v > -0.1), pts, [0.2, 0.15, 0.14, 0.11], "6A4420")
    dots(g, m & (b.v > 0), [(0, 0.6, 0.45)], 0.16, "6A4420")
    n = 0
    for d in fib(120):
        q = surface(g, (0, d[1] * 0.45, 0), d)
        if d[0] < -0.03 or q[1] < -0.6 or (q[1] > 0.36 and q[2] > -0.26) or q[1] > 0.6:
            continue
        w = d * np.array([1, 0.4, 1]) + np.array([0, -0.75, 0])
        w /= np.linalg.norm(w)
        rod(g, [q, q + w * 0.2], [0.02, 0.01], "Body", "FFF9E8" if q[2] > -0.1 else "D9BC8A", tone=0.3)
        n += 1
    c = ["C89C5C", "D9B47A", "E8CC98"]
    fin(g, [(-0.6, 0.25), (-0.72, 0.56), (-0.94, 0.62), (-1.04, 0.42), (-0.9, 0.1)], "BodyFin", c, rim="6A4420", root=(-0.55, 0.0))
    fin(g, [(-0.62, -0.25), (-0.74, -0.5), (-0.94, -0.54), (-1.02, -0.36), (-0.9, -0.05)], "BodyFin", c, rim="6A4420", root=(-0.55, 0.0))
    fin(g, [(-1.0, 0.13), (-1.2, 0.3), (-1.46, 0.36), (-1.54, 0.04), (-1.46, -0.28), (-1.2, -0.22), (-1.0, -0.06)], "BodyFin", c, rim="6A4420", root=(-0.85, 0.04), thick=2.2)
    plate(g, (0.48, 0.12, -0.12), (0.62, -0.7, 0.0), (0.0, 0.0, 1), [(-0.05, 0.1), (0.2, 0.25), (0.42, 0.2), (0.48, 0.0), (0.4, -0.18), (0.18, -0.2), (-0.05, -0.1)], "Fin_pectoral_L", c, rim="6A4420", root=(-0.2, 0), thick=1.4)
    g.ball((0, 0.92, -0.08), (0.17, 0.08, 0.1), "Body", "E8A08A")
    g.box((-0.12, 0.8, -0.1), (0.12, 1.1, -0.06), "Body", "5A2A22", flat=True)
    socket(g, (0.48, 0.55, 0.14), 0.24, "Body", "E6CB9A", 0.4)
    g.mirror()
    cut(g, [-0.6, -0.84, -1.06])


def urchin_puff(g):
    x, y, z = g.centres()
    b = loft(g, round_body(0.56, 0.6, -0.9, 1, 0.14), col="8A4CC0")
    m = b.m
    g.fill(m & (b.v > 0.4), col="6E36A2")
    g.fill(m & (b.v < -0.3), col="B486E8")
    face = m & (y > 0.3)
    g.fill(face, col="B486E8")
    g.fill(face & (z > 0.3), col="8A4CC0")
    for d in fib(60):
        q = surface(g, (0, 0, 0), d)
        if d[0] < -0.03 or (q[1] > 0.12 and abs(q[2] - 0.05) < 0.36) or q[1] < -0.5:
            continue
        L = 0.5 if q[1] < 0.3 else 0.3
        w = d + np.array([0, -0.15, 0])
        w /= np.linalg.norm(w)
        rod(g, [q - w * 0.04, q + w * L * 0.7], [0.07, 0.03], "Body", "3E1A5C")
        rod(g, [q + w * L * 0.7, q + w * L], [0.03, 0.01], "Body", "D79CFF")
    c = ["6E36A2", "9A5AD6", "C68CFF"]
    fin(g, [(-0.85, 0.13), (-1.05, 0.34), (-1.34, 0.42), (-1.26, 0.02), (-1.34, -0.38), (-1.05, -0.3), (-0.85, -0.1)], "BodyFin", c, rim="F0C8FF", root=(-0.7, 0.02), thick=2.2)
    plate(g, (0.45, 0.16, -0.2), (0.75, -0.5, -0.1), (0.1, 0.0, 1), [(0, 0.09), (0.2, 0.2), (0.42, 0.16), (0.48, 0.0), (0.4, -0.16), (0.2, -0.16), (0, -0.08)], "Fin_pectoral_L", c, rim="F0C8FF", root=(-0.2, 0), thick=1.4)
    socket(g, (0.44, 0.4, 0.08), 0.27, "Body", "D8B4FF", 0.4)
    smile(g, 0.45, -0.17, 0.13, 0.05, "33164A")
    cheeks(g, 0.32, 0.5, -0.2, 0.1, "FF8AD0")
    g.mirror()
    cut(g, [-0.5, -0.72, -0.96])


def voronoi(g, n, wide=1.0, seed=0, c=(0, 0, 0)):
    """plates on a ball: number of the plate and True on the cracks between them"""
    q = np.stack(g.centres(), -1) - np.asarray(c, float)
    q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-9)
    r = np.random.RandomState(seed)
    p = fib(n) + r.normal(0, 0.45 / math.sqrt(n), (n, 3))
    p[:, 0] = np.abs(p[:, 0])
    p = p[p[:, 0] > 0.02]
    p = np.concatenate([p, p * [-1, 1, 1]])
    p /= np.linalg.norm(p, axis=1, keepdims=True)
    d = np.arccos(np.clip(q @ p.T, -1, 1))
    k = d.argmin(-1)
    line = np.zeros(k.shape, bool)
    for ax in range(3):
        line |= (k != np.roll(k, 1, ax))
    return k % (len(p) // 2), line


def meteor_puffer(g):
    x, y, z = g.centres()
    b = loft(g, round_body(0.66, 0.72, -0.95, 1, 0.16), col="6A5660", p=2.6)
    m = b.m
    k, line = voronoi(g, 19, seed=8)
    g.fill(m & (k % 2 == 1), col="7A6470")
    g.fill(m & (b.v < -0.5), col="8C7680")
    r = np.sqrt((x / 0.66) ** 2 + (y / 0.72) ** 2 + (z / 0.66) ** 2)
    g.fill(m & g.skin() & line & (y < 0.3) & (y > -0.66), col="FF7A20", mat=1)
    # craters
    for d in [(0.7, -0.1, 0.75), (0.0, 0.62, 0.9), (0.8, 0.1, -0.8)]:
        q = surface(g, (0, 0, 0), d)
        e = np.sqrt((x - q[0]) ** 2 + (y - q[1]) ** 2 + (z - q[2]) ** 2)
        g.fill((g.id > 0) & (e < 0.19), col="9A848C", mat=0)
        g.fill((g.id == 0) & (e < 0.19) & (r < 1.0), "Body", "9A848C", mat=0)
        g.clear((e < 0.12) & (r > 0.9))
        g.fill((g.id > 0) & (e < 0.13), col="42323C", mat=0)
    # flames instead of fins
    f = ["FF4A12", "FF8A1E", "FFC93A", "FFF08A"]
    fin(g, [(-0.8, 0.2), (-1.1, 0.5), (-1.62, 0.66), (-1.36, 0.36), (-1.8, 0.2), (-1.42, 0.05), (-1.86, -0.2), (-1.3, -0.24), (-1.5, -0.56), (-1.05, -0.42), (-0.8, -0.14)], "BodyFin", f, root=(-0.6, 0.02), thick=2.6, round_=False, rays=0)
    fin(g, [(0.05, 0.6), (-0.3, 1.02), (-0.34, 0.8), (-0.72, 1.08), (-0.68, 0.74), (-1.02, 0.8), (-0.75, 0.3)], "BodyFin", f, root=(-0.2, 0.2), thick=2, round_=False, rays=0)
    fin(g, [(-0.2, -0.6), (-0.6, -0.92), (-0.62, -0.7), (-0.95, -0.72), (-0.72, -0.25)], "BodyFin", f, root=(-0.25, -0.2), thick=2, round_=False, rays=0)
    plate(g, (0.56, 0.02, -0.16), (0.7, -0.6, 0.0), (0.0, 0.0, 1), [(-0.05, 0.14), (0.25, 0.32), (0.3, 0.16), (0.62, 0.2), (0.38, 0.0), (0.56, -0.16), (0.2, -0.24), (-0.05, -0.12)], "Fin_pectoral_L", f[:3], root=(-0.2, 0), thick=1.5, round_=False, rays=0)
    socket(g, (0.52, 0.46, 0.16), 0.24, "Body", "8C7680", 0.4)
    g.ball((0, 0.7, -0.16), (0.24, 0.08, 0.13), "Body", "8C7680")
    smile(g, 0.6, -0.16, 0.18, 0.04, "2A1C24")
    g.mirror()
    cut(g, [-0.6, -0.8, -1.05])


def penguin_puffer(g):
    x, y, z = g.centres()
    b = loft(g, round_body(0.68, 0.66, -0.9, 1.04, 0.16), col="44588C")
    m = b.m
    g.fill(m & (b.v > 0.55), col="36487A")
    g.fill(m & (y < -0.35), col="36487A")
    # white belly and a heart shaped face
    r = np.hypot(np.abs(x) - 0.24, z - 0.14)
    face = (y > 0.12) & ((r < 0.33) | ((np.abs(x) < 0.5) & (z < 0.14) & (z > -0.3)))
    belly = (z < -0.1) & (np.abs(x) < 0.56 - 0.1 * (z + 0.1)) & (y > -0.42)
    g.fill(m & (face | belly), col="FFFFFF")
    g.fill(m & belly & (z < -0.42), col="DCE6F6")
    # tuft
    for a, h in ((0.12, 0.3), (-0.02, 0.36), (-0.16, 0.26)):
        rod(g, [(0, a, 0.6), (0, a - 0.1, 0.62 + h)], [0.08, 0.02], "Body", "44588C")
    # frosty puffer spikes
    for d in [(1, 0.05, 0.75), (1, -0.6, 0.6), (0.45, -0.35, 1), (1, -0.75, -0.05), (0.5, -1, 0.6), (0.35, 0.35, 1)]:
        q = surface(g, (0, 0, 0), d)
        w = np.asarray(d) / np.linalg.norm(d)
        rod(g, [q - w * 0.03, q + w * 0.08, q + w * 0.17], [0.065, 0.045, 0.01], "Body", "9CC8F4")
    # beak
    g.ball((0, 0.68, 0.0), (0.13, 0.2, 0.085), "Body", "FFA032")
    g.ball((0, 0.64, -0.1), (0.1, 0.14, 0.05), "Body", "E0741A")
    # scarf
    band = nd.binary_dilation(b.m, iterations=1) & ~nd.binary_erosion(b.m, iterations=2) & (np.abs(z + 0.3 - 0.1 * y) < 0.1) & (y > -0.6)
    g.fill(band, "Body", "EE3048", tone=0)
    g.fill(band & (np.floor(np.arctan2(np.abs(x), y) / 0.36) % 2 == 1), col="FFFFFF")
    rod(g, [(0.42, 0.52, -0.3), (0.46, 0.54, -0.42), (0.44, 0.5, -0.66)], [0.09, 0.085, 0.1], "Body", "EE3048")
    g.fill(g.pick("^Body$") & (np.abs(z + 0.56) < 0.035) & (x > 0.33) & (y > 0.38), col="FFFFFF")
    # flippers, feet, tail
    plate(g, (0.62, -0.02, -0.02), (0.72, -0.3, -0.62), (0.2, -1, 0.2), [(-0.05, 0.16), (0.2, 0.2), (0.44, 0.13), (0.52, 0.0), (0.4, -0.12), (0.2, -0.16), (-0.05, -0.14)], "Fin_pectoral_L", ["44588C", "44588C", "36487A"], root=(-0.3, 0), thick=2.4, rays=0)
    g.ball((0.25, 0.16, -0.72), (0.15, 0.22, 0.07), "Body", "FFA032")
    g.ball((0.25, 0.3, -0.72), (0.18, 0.1, 0.05), "Body", "E0741A")
    fin(g, [(-0.84, 0.14), (-1.04, 0.36), (-1.36, 0.42), (-1.26, 0.03), (-1.36, -0.36), (-1.04, -0.28), (-0.84, -0.08)], "BodyFin", ["E0741A", "FFA032", "FFBE54"], rim="E0741A", root=(-0.68, 0.03), thick=2.2)
    scarf = g.pick("^Body$") & (g.col[..., 0] > 230) & (g.col[..., 1] < 60)
    keep = (g.id.copy(), g.col.copy())
    g.mirror()
    # the end of the scarf hangs on one side only
    x_ = (x < -0.3) & (y > 0.36) & (z < -0.42) & (z > -0.8)
    for a, k in zip((g.id, g.col), keep):
        a[x_] = k[x_]
    del scarf
    cut(g, [-0.56, -0.76, -1.0])


def battery_blowfish(g):
    x, y, z = g.centres()
    r = np.hypot(x, z)
    # the battery lies along the fish: face, silver ring, dark cell, copper end
    b = loft(g, [(0.1, 0, 0.62, 0.62, 0.62), (0.4, 0, 0.6, 0.6, 0.6), (0.62, 0, 0.5, 0.5, 0.5), (0.78, 0, 0.34, 0.34, 0.36), (0.88, 0, 0.12, 0.12, 0.14)], col="FFC81E", p=2.2)
    g.fill(b.m & (b.v > 0.55), col="F0A81A")
    g.fill(b.m & (b.v < -0.5), col="FFE27A")
    g.fill((r < 0.6) & (y <= 0.1) & (y > -0.66), "Body", "3E4668")
    g.fill((r < 0.6) & (y <= -0.5) & (y > -0.66), "Body", "D8783C")
    for a in (0.1, -0.5, -0.66):
        g.fill((r < 0.66) & (np.abs(y - a) < 0.045), "Body", "DCE4F0")
    g.fill((r < 0.5) & (y <= -0.66) & (y > -0.8), "Body", "B05E2C")
    i = g.pick("^Body$")
    # lightning on the side, charge lamps under it
    side = np.abs(x) > 0.3
    zig = smooth([(0, 0)], 1) if False else np.array([(-0.08, 0.4), (-0.34, -0.02), (-0.2, -0.02), (-0.3, -0.36), (-0.02, 0.08), (-0.16, 0.08), (0.0, 0.4)])
    g.fill(i & side & (r > 0.52) & inside(y, z, zig), col="FFE650", mat=1)
    # plus pole on top
    g.fill((np.hypot(x, y + 0.2) < 0.2) & (z > 0.5) & (z < 0.7), "Body", "DCE4F0")
    g.fill((np.hypot(x, y + 0.2) < 0.12) & (z >= 0.7) & (z < 0.84), "Body", "B4BED0")
    # metal spikes
    for a in (0.45, 1.05, 2.1, 2.7):
        for yy in (-0.05, -0.36):
            d = np.array([math.sin(a), 0, math.cos(a)])
            q = np.array([0, yy, 0]) + d * 0.6
            rod(g, [q, q + d * 0.17], [0.06, 0.012], "Body", "DCE4F0")
    # a cable tail with a plug
    path = smooth([(0, -0.78, 0), (0, -0.98, -0.1), (0, -1.16, 0.0), (0, -1.3, 0.06)], 5, False)
    rod(g, path, 0.065, "Body", "2A2E44")
    g.box((-0.11, -1.62, -0.12), (0.11, -1.28, 0.24), "BodyFin", "FFC81E")
    g.box((-0.11, -1.36, -0.12), (0.11, -1.28, 0.24), "BodyFin", "F0A81A")
    for c in (-0.05, 0.17):
        g.box((-0.045, -1.84, c - 0.04), (0.045, -1.6, c + 0.04), "BodyFin", "DCE4F0")
    plate(g, (0.5, -0.02, -0.36), (0.8, -0.5, -0.3), (0.1, 0.0, 1), [(0, 0.13), (0.24, 0.24), (0.42, 0.18), (0.48, 0.0), (0.4, -0.16), (0.2, -0.18), (0, -0.1)], "Fin_pectoral_L", ["B05E2C", "D8783C", "F09A5A"], rim="FFD0A0", root=(-0.2, 0), thick=1.4)
    socket(g, (0.5, 0.46, 0.13), 0.25, "Body", "FFE27A", 0.4)
    smile(g, 0.6, -0.17, 0.2, 0.07, "4A2412")
    cheeks(g, 0.38, 0.62, -0.2, 0.1, "FF9A5A")
    g.mirror()
    cut(g, [-0.72, -0.98, -1.26])


def boxfish(g):
    x, y, z = g.centres()
    k = [(-1.12, 0, 0.1, 0.1, 0.09), (-0.88, 0, 0.13, 0.13, 0.11), (-0.7, 0, 0.32, 0.3, 0.3), (-0.58, 0, 0.5, 0.46, 0.5), (-0.3, 0, 0.56, 0.52, 0.56), (0.3, 0, 0.54, 0.52, 0.55), (0.55, -0.02, 0.44, 0.44, 0.5), (0.72, -0.08, 0.28, 0.3, 0.36), (0.84, -0.12, 0.14, 0.16, 0.18)]
    b = loft(g, k, col="FFCB20", p=5.5)
    m = b.m
    g.fill(m & (b.v < -0.72), col="FFF2C4")
    g.fill(m & (b.v > 0.86), col="FFDE4A")
    edge = m & (np.abs(b.v) > 0.8) & (b.s > 0.8) & (y > -0.6) & (y < 0.5)
    g.fill(edge, col="F09A14")
    # black spots with a light rim, in rows like on the real one
    sk = m & g.skin()
    side = [(-0.42, 0.3), (-0.42, -0.02), (-0.42, -0.32), (-0.14, 0.14), (-0.14, -0.2), (0.14, 0.34), (0.16, -0.32), (-0.16, 0.42)]
    for yy, zz in side[:7]:
        pix(g, sk & (np.abs(x) > 0.42), 1, 2, yy, zz, 3, "2A2630")
    for yy, xx in ((-0.42, 0.26), (-0.14, 0.0), (-0.14, 0.42), (0.14, 0.24), (0.42, 0.0)):
        for q in (xx, -xx):
            pix(g, sk & (z > 0.36), 1, 0, yy, q, 3, "2A2630")
    c = ["EE7E14", "FF9E22", "FFB83A"]
    fin(g, [(-0.4, 0.5), (-0.56, 0.86), (-0.8, 0.96), (-0.94, 0.76), (-0.72, 0.3)], "BodyFin", c, rim="C8600C", root=(-0.4, 0.2), thick=1.4)
    fin(g, [(-0.42, -0.45), (-0.58, -0.78), (-0.8, -0.86), (-0.92, -0.66), (-0.72, -0.26)], "BodyFin", c, rim="C8600C", root=(-0.4, -0.2), thick=1.4)
    fin(g, [(-1.05, 0.1), (-1.22, 0.36), (-1.5, 0.42), (-1.58, 0.0), (-1.5, -0.42), (-1.22, -0.36), (-1.05, -0.1)], "BodyFin", c, rim="C8600C", root=(-0.9, 0), thick=2.2)
    plate(g, (0.54, 0.05, -0.12), (0.66, -0.66, 0.0), (0.0, 0.0, 1), [(0, 0.1), (0.2, 0.27), (0.4, 0.22), (0.46, 0.0), (0.38, -0.2), (0.18, -0.22), (0, -0.1)], "Fin_pectoral_L", c, rim="C8600C", root=(-0.2, 0), thick=1.4)
    # kissing lips
    g.ball((0, 0.86, -0.08), (0.14, 0.12, 0.075), "Body", "FF7E92")
    g.ball((0, 0.84, -0.2), (0.12, 0.1, 0.065), "Body", "E85E78")
    socket(g, (0.55, 0.42, 0.14), 0.23, "Body", "FFDE4A", 0.4)
    cheeks(g, 0.48, 0.6, -0.18, 0.1, "FF9E5E")
    g.mirror()
    cut(g, [-0.72, -0.92, -1.12])


# ------------------------------------------------------------------------------------------------ tall and slim fish
def streamer(g, pts, r, name, cols, **kw):
    """a rod whose colours change along the way"""
    p = smooth(pts, 5, False)
    n = len(p)
    rr = np.interp(np.arange(n), np.linspace(0, n - 1, len(r)), r)
    for i in range(n - 1):
        rod(g, p[i:i + 2], rr[i:i + 2], name, cols[min(int(i / (n - 1) * len(cols)), len(cols) - 1)], **kw)


def angelfish(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.86, 0, 0.13, 0.13, 0.07), (-0.7, 0, 0.22, 0.22, 0.1), (-0.4, 0, 0.56, 0.56, 0.17), (0.0, 0, 0.72, 0.72, 0.22), (0.35, 0, 0.56, 0.58, 0.22), (0.62, 0.02, 0.32, 0.34, 0.17), (0.8, 0.03, 0.15, 0.17, 0.1), (0.9, 0.03, 0.07, 0.08, 0.06)], col="F6F6F0", p=2)
    m = b.m
    c = ["E8ECF2", "FFFFFF", "D6E2F0"]
    fin(g, [(0.2, 0.5), (-0.12, 0.92), (-0.42, 1.46), (-0.78, 1.72), (-0.72, 1.2), (-0.62, 0.8), (-0.74, 0.2), (-0.3, 0.3)], "BodyFin", c, root=(0.3, -0.2), rays=3.4, thick=1)
    fin(g, [(0.2, -0.5), (-0.12, -0.9), (-0.42, -1.4), (-0.78, -1.66), (-0.72, -1.16), (-0.62, -0.78), (-0.74, -0.2), (-0.3, -0.3)], "BodyFin", c, root=(0.3, 0.2), rays=3.4, thick=1)
    fin(g, [(-0.82, 0.1), (-1.02, 0.3), (-1.36, 0.56), (-1.3, 0.2), (-1.28, 0.0), (-1.3, -0.2), (-1.36, -0.56), (-1.02, -0.3), (-0.82, -0.1)], "BodyFin", c, rim="B8CCE4", root=(-0.6, 0), thick=1)
    # gold crown, silver belly, blue shine
    al = g.pick("^Body")
    g.fill(m & (b.v > 0.55) & (y > -0.05), col="FFC636")
    g.fill(m & (b.v > 0.3) & (y > 0.3), col="FFD65E")
    g.fill(m & (b.v < -0.5), col="DCE6F4")
    scale_rows(g, m & (b.s > 0.3) & (y < 0.3), -0.4, 4, 3)
    # the black bars run on through the fins
    k = y + 0.12 * np.abs(z) ** 1.4
    for a, w in ((0.0, 0.075), (-0.52, 0.095)):
        g.fill(al & (np.abs(k - a) < w), col="23212E", tone=0)
    g.fill(al & (np.abs(y + 0.88) < 0.05), col="23212E", tone=0)
    g.fill(al & (np.abs(y - 0.52 + 0.1 * np.abs(z - 0.08)) < 0.06) & (np.abs(z - 0.06) > 0.15), col="23212E", tone=0)
    # two long feelers
    streamer(g, [(0.1, 0.3, -0.52), (0.13, 0.18, -0.86), (0.13, -0.08, -1.2), (0.12, -0.22, -1.5)], [0.05, 0.035, 0.03], "Head_feeler", ["FFFFFF", "E8ECF2", "FFC636"])
    plate(g, (0.2, 0.14, -0.1), (0.6, -0.7, -0.1), (0, 0, 1), [(0, 0.08), (0.2, 0.2), (0.36, 0.14), (0.38, -0.02), (0.24, -0.14), (0, -0.08)], "Fin_pectoral_L", ["FFFFFF", "D6E2F0"], root=(-0.2, 0), rim="B8CCE4")
    g.box((-0.06, 0.84, 0.0), (0.06, 0.96, 0.03), "Body", "C85A5A", flat=True)
    socket(g, (0.2, 0.5, 0.07), 0.2, "Body", "FFD65E", 0.2)
    g.mirror()
    cut(g, [-0.12, -0.42, -0.72])


def butterflyfish(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.9, -0.02, 0.12, 0.12, 0.08), (-0.72, -0.02, 0.24, 0.24, 0.12), (-0.45, 0, 0.52, 0.5, 0.19), (-0.05, 0, 0.66, 0.6, 0.25), (0.3, -0.02, 0.52, 0.5, 0.25), (0.55, -0.08, 0.32, 0.32, 0.2), (0.74, -0.14, 0.16, 0.17, 0.12), (0.88, -0.18, 0.09, 0.09, 0.075), (1.14, -0.21, 0.065, 0.065, 0.06)], col="FFC81E", p=2.1)
    m = b.m
    fin(g, [(0.3, 0.42), (0.1, 0.78), (-0.2, 0.98), (-0.55, 0.92), (-0.86, 0.66), (-0.94, 0.3), (-0.8, 0.1), (-0.3, 0.3)], "BodyFin", ["FFB41A", "FFC82E", "FFDC5A"], rim="F08A1E", root=(0.0, 0.0), rays=3.6)
    # spines along the front of the back fin
    for a, h in ((0.24, 0.72), (0.08, 0.9), (-0.09, 1.02), (-0.27, 1.06)):
        rod(g, [(0, a - 0.02, h - 0.22), (0, a - 0.06, h)], 0.01, "BodyFin", "FFE68A")
    fin(g, [(0.0, -0.48), (-0.24, -0.76), (-0.56, -0.8), (-0.84, -0.58), (-0.94, -0.28), (-0.8, -0.1), (-0.3, -0.3)], "BodyFin", ["FFB41A", "FFC82E", "FFDC5A"], rim="F08A1E", root=(0.0, 0.0), rays=3.6)
    fin(g, [(-0.86, 0.1), (-1.02, 0.3), (-1.32, 0.38), (-1.26, 0.0), (-1.32, -0.4), (-1.02, -0.32), (-0.86, -0.12)], "BodyFin", ["FFC82E", "FFFFFF", "E4ECF6"], root=(-0.7, 0), rim="FFFFFF")
    fin(g, [(0.2, -0.46), (0.02, -0.84), (-0.12, -0.92), (-0.1, -0.46)], "Head_fin", ["FFC82E", "FFDC5A"], x=0.0, rim="F08A1E", root=(0.2, -0.3))
    # body: thin slanted lines, white chest, black mask that ends over the snout
    g.fill(m & (((np.round((y + z * 0.8) / g.h)).astype(int) % 5) == 0) & (y < 0.22) & (b.v > -0.75), col="F2A014")
    q = y - 0.1 * z
    g.fill(m & (q > 0.3), col="FFFFFF")
    g.fill(m & (b.v < -0.35) & (y > 0.05), col="FFFFFF")
    line = z - (-0.16 - 0.06 * (y - 0.9))
    g.fill(m & (q > 0.3) & (line > 0), col="26232E")
    g.fill(m & (np.abs(q - 0.27) < 0.045), col="FFFFFF")
    g.fill(m & (y > 1.06), col="E2574C")
    g.box((-0.08, 1.0, -0.225), (0.08, 1.2, -0.2), "Body", "26232E", flat=True)
    # the false eye that fools hunters
    for w, cc in ((0.19, "FFFFFF"), (0.14, "2A2A3A"), (0.062, "5AA8F0")):
        g.fill(g.pick("^Body") & (np.hypot(y + 0.6, z - 0.34) < w), col=cc, tone=0)
    plate(g, (0.22, 0.12, -0.1), (0.6, -0.7, -0.05), (0, 0, 1), [(0, 0.08), (0.2, 0.2), (0.38, 0.15), (0.4, -0.03), (0.24, -0.15), (0, -0.08)], "Fin_pectoral_L", ["FFB41A", "FFDC5A"], root=(-0.2, 0), rim="F08A1E")
    socket(g, (0.21, 0.52, 0.03), 0.17, "Body", "26232E", 0.2)
    g.mirror()
    cut(g, [-0.1, -0.4, -0.72])


def quasar_angelfish(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.8, 0, 0.12, 0.12, 0.07), (-0.62, 0, 0.24, 0.24, 0.12), (-0.35, 0, 0.5, 0.5, 0.2), (0.0, 0, 0.6, 0.6, 0.25), (0.35, 0, 0.46, 0.46, 0.24), (0.6, 0, 0.27, 0.27, 0.17), (0.76, 0, 0.1, 0.1, 0.08)], col="5A36BC", p=2)
    m = b.m
    g.fill(m & (b.v > 0.55), col="42289A")
    g.fill(m & (b.v < -0.5), col="7C58E0")
    c = ["4A2C9C", "6A3CC0", "9A44D8"]
    for s in (1, -1):
        fin(g, [(0.1, 0.42 * s), (-0.16, 0.86 * s), (-0.4, 1.36 * s), (-0.8, 1.66 * s), (-0.72, 1.2 * s), (-0.66, 0.8 * s), (-0.74, 0.2 * s), (-0.3, 0.2 * s)], "BodyFin", c, rim="FF60E0", root=(0.25, -0.2 * s), rays=3.4)
        # the two jets of the quasar shoot out of its middle, up and down through the fins
        k = y + 0.05 + 0.36 * np.maximum(np.abs(z) - 0.35, 0)
        jet = g.pick("^BodyFin$") & (z * s > 0.3) & (np.abs(k) < 0.055)
        g.fill(jet, col="7CF0FF", mat=1)
    fin(g, [(-0.76, 0.09), (-0.98, 0.28), (-1.36, 0.6), (-1.24, 0.2), (-1.18, 0.0), (-1.24, -0.2), (-1.36, -0.6), (-0.98, -0.28), (-0.76, -0.09)], "BodyFin", c, rim="FF60E0", root=(-0.55, 0))
    # a tilted spiral of light around the bright middle
    dy, dz = y + 0.2, z - 0.02
    u, w = dy * 0.94 + dz * 0.34, (-dy * 0.34 + dz * 0.94) * 1.35
    r, a = np.hypot(u, w), np.arctan2(w, u)
    sp = np.cos(2 * a + 12 * r)
    sk = m & (r < 0.45) & (np.abs(x) > 0.06)
    g.fill(sk, col="3A1E8C")
    g.fill(sk & (sp > 0.1), col="FF60E0")
    g.fill(sk & (sp > 0.1) & (r > 0.33), col="C050F0")
    g.fill(sk & (r < 0.15), col="FFC8F8")
    g.fill(sk & (r < 0.09) & g.skin(), col="7CF0FF", mat=1)
    for yy, zz in ((0.12, 0.42), (-0.36, 0.36), (0.26, -0.3), (-0.44, -0.24), (-0.05, -0.48)):
        pix(g, m & g.skin(), 1, 2, yy, zz, 1, "FFFFFF")
    streamer(g, [(0.1, 0.32, -0.42), (0.13, 0.2, -0.8), (0.13, -0.04, -1.16), (0.12, -0.16, -1.46)], [0.05, 0.035, 0.03], "Head_feeler", ["9A44D8", "FF60E0", "FFB8F4"])
    plate(g, (0.2, 0.26, -0.24), (0.7, -0.5, -0.4), (0, 0, 1), [(0, 0.06), (0.16, 0.13), (0.28, 0.08), (0.3, -0.04), (0.18, -0.12), (0, -0.07)], "Fin_pectoral_L", ["6A3CC0", "9A44D8"], root=(-0.2, 0), rim="FF60E0")
    smile(g, 0.6, -0.06, 0.09, 0.03, "170C38")
    socket(g, (0.2, 0.46, 0.06), 0.18, "Body", "6A48C8", 0.2)
    g.mirror()
    cut(g, [-0.2, -0.46, -0.72])


def comet_minnow(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.75, 0.06, 0.12, 0.12, 0.1), (-0.5, 0.04, 0.2, 0.2, 0.17), (-0.1, 0.0, 0.33, 0.33, 0.28), (0.3, 0, 0.4, 0.4, 0.36), (0.62, 0.0, 0.36, 0.36, 0.34), (0.84, -0.02, 0.24, 0.24, 0.24), (0.96, -0.03, 0.1, 0.1, 0.12)], col="78C8FF")
    m = b.m
    # white hot in front, blue behind, with pixel tongues between the colours
    j = np.floor(z / g.h).astype(int) + np.floor(np.abs(x) / g.h).astype(int)
    t = y + g.h * np.where(j % 4 == 0, 3, np.where(j % 2 == 0, 1, 0))
    for q, cc in ((-0.62, "3C6CF0"), (-0.42, "4C94FF"), (-0.2, "78C8FF"), (0.04, "A4DCFF")):
        g.fill(m & (t > q), col=cc)
    g.fill(m & (t <= -0.62), col="2E54D8")
    g.fill(m & (t > 0.26), col="FFFFFF")
    g.fill(m & (b.v < -0.45) & (t < 0.26) & (t > -0.42), col="DCF4FF")
    # little ice craters on the forehead
    for q, w in (((0.0, 0.5, 0.42), 0.1), ((0.24, 0.24, 0.36), 0.085)):
        dots(g, m & (b.v > 0.2), [q], w, "A8D4F4")
    # the tail of the comet: three long streaks
    f = ["3C6CF0", "4C94FF", "78C8FF", "C8F0FF"]
    fin(g, [(-0.66, 0.16), (-0.98, 0.42), (-1.44, 0.62), (-2.05, 0.94), (-1.7, 0.5), (-1.5, 0.3), (-1.2, 0.12)], "BodyFin", f, root=(-0.4, 0.0), round_=False, thick=2.2)
    fin(g, [(-0.7, 0.14), (-1.2, 0.2), (-1.7, 0.22), (-2.3, 0.1), (-1.7, 0.0), (-1.2, -0.04), (-0.7, -0.04)], "BodyFin", ["4C94FF", "78C8FF", "C8F0FF", "FFFFFF"], root=(-0.3, 0.05), round_=False, thick=3.2)
    fin(g, [(-0.66, -0.04), (-0.98, -0.3), (-1.4, -0.48), (-1.95, -0.76), (-1.62, -0.34), (-1.44, -0.18), (-1.2, 0.0)], "BodyFin", f, root=(-0.4, 0.1), round_=False, thick=2.2)
    fin(g, [(0.3, 0.32), (-0.1, 0.62), (-0.56, 0.78), (-0.4, 0.46), (-0.62, 0.32), (-0.3, 0.1)], "BodyFin", ["4C94FF", "78C8FF", "C8F0FF"], root=(0.2, 0.1), round_=False, thick=1.4)
    fin(g, [(0.0, -0.28), (-0.28, -0.52), (-0.6, -0.56), (-0.46, -0.32), (-0.3, -0.1)], "BodyFin", ["4C94FF", "78C8FF", "C8F0FF"], root=(0.1, -0.1), round_=False)
    plate(g, (0.3, 0.12, -0.12), (0.62, -0.78, -0.1), (0, 0, 1), [(0, 0.09), (0.26, 0.2), (0.56, 0.16), (0.42, 0.0), (0.26, -0.12), (0, -0.09)], "Fin_pectoral_L", ["78C8FF", "C8F0FF"], root=(-0.3, 0), round_=False, thick=1.3)
    for yy, zz in ((-1.02, 0.3), (-1.5, 0.58), (-1.36, 0.1), (-1.22, -0.3)):
        pix(g, g.pick("^BodyFin$"), 1, 2, yy, zz, 1, "FFFFC8", mat=1)
    smile(g, 0.7, -0.16, 0.15, 0.07, "2A4C9A")
    socket(g, (0.35, 0.56, 0.05), 0.2, "Body", "FFFFFF", 0.3)
    cheeks(g, 0.3, 0.72, -0.12, 0.08, "9CD0FF")
    g.mirror()
    cut(g, [-0.02, -0.4, -0.72, -1.25])


def solar_flare_fish(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.84, 0.03, 0.16, 0.16, 0.12), (-0.6, 0.02, 0.28, 0.28, 0.25), (-0.25, 0, 0.48, 0.5, 0.42), (0.1, 0, 0.54, 0.56, 0.48), (0.45, 0, 0.46, 0.48, 0.44), (0.7, -0.01, 0.3, 0.32, 0.31), (0.84, -0.03, 0.14, 0.15, 0.16)], col="FF7A1C")
    m = b.m
    g.fill(m & (b.v > 0.5), col="F2540E")
    g.fill(m & (b.v < -0.3), col="FFB52E")
    g.fill(m & (b.v < -0.62), col="FFE07A")
    scale_rows(g, m & (y < 0.12) & (b.v > -0.6), -0.7, 5, 3)
    # sun spots on the back
    dots(g, m, [surface(g, (0, 0, 0), d) for d in ((0.5, -0.35, 0.8), (0.75, -0.9, 0.25))], 0.1, "FFD23E")
    # a crown of flares stands round the head like the edge of the sun
    f = ["F2540E", "FF8A1C", "FFC02E", "FFF0A0"]
    n = 14
    th = np.arctan2(x, z)
    rr = np.hypot(x / 0.92, z)
    k = (th / (2 * math.pi) * n + 0.5) % 1 - 0.5
    long = np.where(np.round(th / (2 * math.pi) * n).astype(int) % 2 == 0, 1.0, 0.7)
    h = 0.40 * long * np.clip(1 - np.abs(k) * 2.1, 0, 1) + 0.07
    e = (rr - 0.5) / h
    lean = y - 0.1 + 0.5 * np.maximum(rr - 0.5, 0)
    ring = (rr > 0.44) & (rr < 0.5 + h) & (np.abs(lean) < 0.055) & ~m
    g.fill(ring, "Head_mane", "FF8A1C")
    g.fill(ring & (rr < 0.58), col="F2540E")
    g.fill(ring & (rr > 0.66), col="FFC02E")
    g.fill(ring & (rr > 0.76), col="FFF0A0")
    del e
    fin(g, [(-0.76, 0.16), (-1.02, 0.5), (-1.62, 0.78), (-1.34, 0.42), (-1.78, 0.34), (-1.4, 0.1), (-1.86, -0.12), (-1.36, -0.16), (-1.6, -0.6), (-1.0, -0.4), (-0.76, -0.12)], "BodyFin", f, root=(-0.55, 0.02), round_=False, thick=2.4)
    fin(g, [(-0.12, 0.44), (-0.42, 0.86), (-0.48, 0.64), (-0.82, 0.84), (-0.76, 0.52), (-1.0, 0.44), (-0.7, 0.1)], "BodyFin", f, root=(-0.2, 0.15), round_=False, thick=1.6)
    fin(g, [(-0.2, -0.46), (-0.5, -0.82), (-0.58, -0.58), (-0.86, -0.62), (-0.7, -0.14)], "BodyFin", f, root=(-0.25, -0.15), round_=False, thick=1.6)
    smile(g, 0.6, -0.15, 0.17, 0.06, "7A1E08")
    socket(g, (0.42, 0.46, 0.1), 0.21, "Body", "FFA22A", 0.3)
    cheeks(g, 0.34, 0.6, -0.16, 0.1, "FFD23E")
    g.mirror()
    cut(g, [-0.28, -0.56, -0.84])


def mandarin_dragonet(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.95, 0.0, 0.13, 0.13, 0.11), (-0.7, 0.0, 0.19, 0.18, 0.17), (-0.3, 0.0, 0.27, 0.25, 0.26), (0.1, 0.0, 0.33, 0.29, 0.34), (0.45, 0.0, 0.33, 0.29, 0.37), (0.68, -0.02, 0.24, 0.24, 0.3), (0.84, -0.05, 0.13, 0.15, 0.17)], col="2C6CF0")
    m = b.m
    # the maze: wavy orange bands, each with a dark blue edge, on blue
    w = np.sin(y * 9.5 + 1.6 * np.sin(z * 9 + 0.6) + 1.3 * np.sin(np.abs(x) * 7))
    g.fill(m & (np.abs(w) < 0.62), col="1A3CB4")
    g.fill(m & (np.abs(w) < 0.4), col="FF8A20")
    g.fill(m & (b.v < -0.5), col="30D8C0")
    g.fill(m & (np.abs(b.v + 0.5) < 0.12), col="1A3CB4")
    face = m & (y > 0.42)
    g.fill(face, col="30D8C0")
    g.fill(face & (b.v > 0.25), col="2C6CF0")
    for k in (0.5, 0.68):
        g.fill(face & (np.abs(y - k - 0.25 * z) < 0.035) & (b.v < 0.5), col="FF8A20")
    g.fill(face & (y > 0.76), col="FF8A20")
    c = ["2C6CF0", "FF8A20", "FFA83A"]
    # tall first fin with a long thread
    fin(g, [(0.34, 0.24), (0.3, 0.62), (0.22, 1.16), (0.12, 0.9), (0.04, 0.66), (-0.1, 0.46), (-0.12, 0.2)], "BodyFin", ["2C6CF0", "FF8A20", "FFB84A"], root=(0.2, 0.0), rim="1A3CB4", thick=1)
    fin(g, [(-0.16, 0.2), (-0.22, 0.56), (-0.42, 0.68), (-0.68, 0.6), (-0.84, 0.36), (-0.8, 0.1)], "BodyFin", ["2C6CF0", "FF8A20", "2C6CF0"], root=(-0.4, -0.1), rim="30D8C0")
    fin(g, [(-0.2, -0.18), (-0.36, -0.42), (-0.66, -0.44), (-0.84, -0.24), (-0.8, -0.05)], "BodyFin", ["2C6CF0", "FF8A20"], root=(-0.4, 0.1), rim="30D8C0")
    fin(g, [(-0.9, 0.12), (-1.08, 0.32), (-1.36, 0.36), (-1.5, 0.0), (-1.36, -0.36), (-1.08, -0.32), (-0.9, -0.12)], "BodyFin", ["2C6CF0", "FF8A20", "FFA83A"], root=(-0.75, 0), rim="1A3CB4", thick=2)
    # big fans at the sides, and walking fins under the chest
    plate(g, (0.28, 0.1, -0.06), (0.72, -0.6, 0.05), (0.0, 0, 1), [(-0.02, 0.1), (0.2, 0.33), (0.46, 0.36), (0.62, 0.14), (0.6, -0.12), (0.42, -0.26), (0.18, -0.22), (-0.02, -0.1)], "Fin_pectoral_L", ["FF8A20", "2C6CF0", "30D8C0"], root=(-0.12, 0), rim="1A3CB4", ray="FFA83A")
    plate(g, (0.16, 0.42, -0.24), (0.55, -0.1, -0.7), (0, 1, 0), [(-0.05, 0.12), (0.14, 0.2), (0.34, 0.12), (0.34, -0.14), (0.14, -0.2), (-0.05, -0.12)], "Head_fin", ["FF8A20", "2C6CF0"], root=(-0.15, 0), rim="30D8C0", rays=0, thick=1.3)
    g.box((-0.12, 0.72, -0.1), (0.12, 0.95, -0.07), "Body", "8A2A10", flat=True)
    # eyes sit high, on two bumps
    g.ball((0.24, 0.5, 0.25), (0.15, 0.19, 0.17), "Body", "2C6CF0")
    socket(g, (0.36, 0.5, 0.25), 0.18, "Body", "2C6CF0", 0.25)
    g.mirror()
    cut(g, [-0.12, -0.42, -0.72])


def lantern_ghostfish(g):
    x, y, z = g.centres()
    b = loft(g, [(-0.72, 0.1, 0.2, 0.2, 0.2), (-0.4, 0.04, 0.42, 0.44, 0.4), (0.0, 0, 0.58, 0.58, 0.52), (0.38, 0, 0.56, 0.56, 0.52), (0.66, 0, 0.4, 0.42, 0.4), (0.8, 0, 0.2, 0.22, 0.22)], col="CFF4E6")
    m = b.m
    g.fill(m & (b.v > 0.45), col="E8FFF6")
    g.fill(m & (b.v < -0.25), col="A6DCCC")
    # it fades into wisps below and behind
    for i, (a, L) in enumerate(((0.5, 0.2), (0.24, 0.34), (-0.02, 0.24), (-0.28, 0.4), (-0.52, 0.26))):
        for xx in ((0.0, 0.32) if i % 2 else (0.18,)):
            rod(g, [(xx, a, -0.3), (xx, a - 0.03, -0.55), (xx * 1.05, a - 0.14, -0.5 - L)], [0.13, 0.1, 0.03], "Body", "A6DCCC", over=False)
    low = g.pick("^Body$") & (z < -0.5)
    g.fill(low, col="86C6B8")
    c = ["A6DCCC", "86C6B8", "6AAEA4"]
    fin(g, [(-0.6, 0.26), (-1.0, 0.56), (-1.62, 0.8), (-1.36, 0.42), (-1.7, 0.22), (-1.34, 0.04), (-1.6, -0.24), (-1.12, -0.2), (-1.24, -0.52), (-0.8, -0.3), (-0.6, -0.08)], "BodyFin", c, root=(-0.35, 0.1), round_=False, thick=2.4)
    fin(g, [(0.1, 0.5), (-0.26, 0.94), (-0.34, 0.72), (-0.66, 0.9), (-0.62, 0.6), (-0.9, 0.56), (-0.6, 0.2)], "BodyFin", c, root=(-0.1, 0.2), round_=False, thick=1.4)
    plate(g, (0.46, -0.02, -0.1), (0.66, -0.7, 0.0), (0, 0, 1), [(0, 0.1), (0.2, 0.26), (0.52, 0.3), (0.36, 0.1), (0.56, -0.04), (0.32, -0.1), (0.36, -0.28), (0, -0.12)], "Fin_pectoral_L", c, root=(-0.2, 0), round_=False, thick=1.4)
    # the lantern on its rod
    streamer(g, [(0, 0.2, 0.5), (0, 0.24, 0.9), (0, 0.5, 1.16), (0, 0.84, 1.14), (0, 1.03, 0.98), (0, 1.06, 0.8)], [0.06, 0.05, 0.045], "Head_lure", ["7A5230", "94683E"])
    cx, cz = 1.06, 0.5
    q = np.maximum(np.abs(x), np.abs(y - cx))
    def slab(z0, z1, r, col, **kw):
        g.fill((q <= r) & (z >= z0) & (z <= z1), "Head_lure", col, **kw)
    slab(cz + 0.27, cz + 0.33, 0.1, "2E2C3C")
    slab(cz + 0.2, cz + 0.27, 0.17, "4A485C")
    slab(cz + 0.14, cz + 0.2, 0.24, "2E2C3C")
    slab(cz - 0.2, cz + 0.14, 0.15, "5AFFA0", mat=1)
    slab(cz - 0.28, cz - 0.2, 0.24, "2E2C3C")
    slab(cz - 0.34, cz - 0.28, 0.17, "4A485C")
    post = (np.abs(np.abs(x) - 0.2) < 0.045) & (np.abs(np.abs(y - cx) - 0.2) < 0.045) & (np.abs(z - cz) < 0.24)
    g.fill(post, "Head_lure", "2E2C3C", mat=0)
    # light falls on the face
    g.fill(g.pick("^Body$") & (y > 0.55) & (z > 0.05), col="D8FFD8")
    # a wide grin with little teeth
    fr = g.pick("^Body$") & g.skin() & (y > 0.4)
    zz = z - (-0.2 + 0.5 * x * x)
    g.fill(fr & (np.abs(zz) < 0.075) & (np.abs(x) < 0.38), col="1E4A44", flat=True)
    xi = idx(g)[0] - g.at(0, 0, 0)[0]
    g.fill(fr & (zz > 0.01) & (zz < 0.075) & (np.abs(x) < 0.34) & (np.abs(xi) % 3 == 1), col="FFFFFF", flat=True)
    socket(g, (0.48, 0.42, 0.14), 0.22, "Body", "86C6B8", 0.35)
    g.mirror()
    cut(g, [-0.3, -0.58, -0.9])


def helmet_goldfish(g):
    x, y, z = g.centres()
    O, Y = "FF8A1E", "FFC04A"
    # a white space suit, with the orange tail sticking out
    b = loft(g, [(-0.92, 0.02, 0.15, 0.15, 0.12), (-0.74, 0.02, 0.26, 0.26, 0.23), (-0.45, 0, 0.42, 0.44, 0.38), (-0.12, 0, 0.5, 0.52, 0.46), (0.06, 0, 0.5, 0.5, 0.46)], col="F2F6FC")
    m = b.m
    g.fill(m & (b.v < -0.4), col="C8D4E6")
    g.fill(m & (y < -0.74), col=O)
    for a, cc in ((-0.72, "5AC8FF"), (-0.4, "B4C2D8")):
        g.fill(m & (np.abs(y - a) < 0.04), col=cc)
    # a patch and buttons
    side = m & (np.abs(x) > 0.25)
    pix(g, side, 1, 2, -0.24, 0.12, 4, "2C5AC8")
    pix(g, side, 1, 2, -0.24, 0.12, 2, "FFD040")
    # the head inside
    h = loft(g, [(0.0, 0, 0.4, 0.4, 0.36), (0.3, 0, 0.46, 0.46, 0.42), (0.58, -0.01, 0.38, 0.38, 0.36), (0.74, -0.03, 0.24, 0.24, 0.24), (0.83, -0.05, 0.1, 0.1, 0.12)], col=O)
    g.fill(h.m & (h.v > 0.45), col="F26A12")
    g.fill(h.m & (h.v < -0.3), col="FFD88A")
    # the helmet: a white shell with one wide window from cheek to cheek, some glass left at its top
    ring = np.hypot(x, z)
    q = np.sqrt(x ** 2 + ((y - 0.3) * 1.02) ** 2 + z ** 2)
    ball = (q < 0.6) & (y > 0.0)
    hollow = nd.binary_erosion(ball, iterations=2)
    sh = ball & ~hollow & (y > 0.02)
    win = (((y - 0.52) / 0.42) ** 4 + ((z - 0.02) / 0.34) ** 4 < 1) & (y > 0.02)
    rim = (((y - 0.52) / 0.5) ** 4 + ((z - 0.02) / 0.42) ** 4 < 1) & ~win
    g.clear(ball & win & ~h.m)
    g.fill(sh & ~win, "Body", "F2F6FC")
    g.fill(sh & rim, "Body", "5AC8FF")
    g.fill(sh & ~win & ~rim & (z < -0.42), col="C8D4E6")
    glass = sh & win & (z > 0.02 + 0.2) & (g.id == 0) & nd.binary_dilation(~ball, iterations=1)
    g.fill(glass, "Head_glass", "BFEFFF", mat=2)
    g.glass["Head"] = 60
    g.fill((ring < 0.62) & (np.abs(y - 0.0) < 0.05), "Body", "8A98B4")
    g.fill((ring < 0.56) & (np.abs(y + 0.08) < 0.045), "Body", "5AC8FF")
    c = ["F26A12", O, Y]
    fin(g, [(-0.86, 0.13), (-1.06, 0.42), (-1.5, 0.66), (-1.62, 0.3), (-1.38, 0.04), (-1.62, -0.26), (-1.5, -0.6), (-1.06, -0.36), (-0.86, -0.1)], "BodyFin", c, root=(-0.65, 0.02), rim="FFE2A0", thick=2.2)
    plate(g, (0.44, -0.18, -0.16), (0.66, -0.66, -0.1), (0, 0, 1), [(0, 0.1), (0.2, 0.24), (0.42, 0.2), (0.46, 0.0), (0.36, -0.18), (0.18, -0.2), (0, -0.1)], "Fin_pectoral_L", c, root=(-0.2, 0), rim="FFE2A0", thick=1.4)
    fin(g, [(-0.3, -0.44), (-0.46, -0.76), (-0.72, -0.78), (-0.74, -0.3)], "BodyFin", c, root=(-0.35, -0.2), rim="FFE2A0")
    # air tanks and an antenna
    for a in (0.15,):
        rod(g, [(a, -0.58, 0.52), (a, -0.16, 0.6)], 0.13, "Body", "8A98B4")
        rod(g, [(a, -0.22, 0.6), (a, -0.1, 0.6)], 0.09, "Body", "F2554A")
    rod(g, [(0, -0.02, 0.6), (0, -0.02, 0.94)], 0.01, "Head_antenna", "8A98B4")
    g.ball((0, -0.02, 0.98), 0.075, "Head_antenna", "FF4A4A", mat=1)
    smile(g, 0.55, -0.17, 0.15, 0.06, "7A2A10", name="^Body")
    socket(g, (0.44, 0.42, 0.06), 0.2, "Body", "FFA83E", 0.3)
    cheeks(g, 0.32, 0.56, -0.16, 0.09, "FF6A5A")
    g.mirror()
    cut(g, [-0.18, -0.46, -0.76])


# ------------------------------------------------------------------------------------------------ flat on the sand
def flounder(g):
    x, y, z = g.centres()
    k = [(-0.9, 0, 0.1, 0.06, 0.13), (-0.7, 0, 0.13, 0.08, 0.22), (-0.35, 0, 0.17, 0.1, 0.46), (0.05, 0, 0.2, 0.12, 0.58), (0.45, 0, 0.21, 0.12, 0.52), (0.75, 0, 0.18, 0.12, 0.34), (0.92, 0, 0.12, 0.1, 0.18)]
    b = loft(g, k, col="C8A874", p=2.2)
    m = b.m
    g.fill(m & (z < -0.03), col="F4E8CC")
    top = m & (z > -0.03)
    g.fill(top, col="B48C56")
    g.fill(top & (b.s > 0.8), col="96703E")
    # sandy camouflage: ringed spots on both sides of the back line
    for yy, xx, n in ((0.2, 0.32, 4), (-0.14, 0.36, 4), (-0.44, 0.2, 3), (0.08, 0.0, 3), (-0.26, 0.0, 3), (-0.64, 0.0, 2)):
        for s in ((1, -1) if xx else (1,)):
            pix(g, top & g.skin(), 1, 0, yy, xx * s, n + 2, "EBCF94")
            pix(g, top & g.skin(), 1, 0, yy, xx * s, n, "6E5030")
    # the frill all round, a clear band with rays
    edge = np.interp(y, [-0.9, -0.7, -0.35, 0.05, 0.45, 0.72], [0.1, 0.22, 0.46, 0.58, 0.52, 0.34])
    wide = 0.23 * np.clip(1 - ((y + 0.05) / 0.72) ** 4, 0, 1)
    f = (np.abs(x) > edge - 0.08) & (np.abs(x) < edge + wide) & (y > -0.72) & (y < 0.64) & (np.abs(z - 0.0) < g.h * 0.9) & (g.id == 0)
    dd = (np.abs(x) - edge) / np.maximum(wide, 0.03)
    g.fill(f, "BodyFin", "F2DCAC")
    g.fill(f & (np.floor(y / g.h).astype(int) % 3 == 0), col="C49C62")
    g.fill(f & (dd > 0.7), col="FFF0CC")
    # tail: flat, like a paddle
    plate(g, (0, -0.86, 0.02), (0, -1, 0), (1, 0, 0), [(0, 0.12), (0.2, 0.26), (0.5, 0.36), (0.6, 0.0), (0.5, -0.36), (0.2, -0.26), (0, -0.12)], "BodyFin", ["B08E5A", "D8B882", "E8D09C"], root=(-0.2, 0), rim="7A5C36", thick=2)
    # crooked little mouth at the front
    g.fill(g.pick("^Body$") & (y > 0.86) & (np.abs(z - 0.03) < g.h * 0.6), col="8A3A34", flat=True)
    # both eyes look up from bumps
    for xx, yy_ in ((-0.21, 0.5), (0.2, 0.62)):
        g.ball((xx, yy_, 0.16), (0.21, 0.21, 0.17), "Body", "B08E5A")
    plate(g, (0.34, 0.12, 0.1), (0.75, -0.5, 0.5), (0.4, 1, 0), [(0, 0.08), (0.18, 0.13), (0.3, 0.06), (0.3, -0.08), (0.15, -0.13), (0, -0.08)], "Fin_pectoral", ["D8B882", "F0DCB0"], root=(-0.15, 0), rim="7A5C36", thick=1.2)
    cut(g, [0.12, -0.24, -0.58], limb="SpineV1")


# ------------------------------------------------------------------------------------------------ seahorses
class Path:
    """a bent body along a line in the middle plane: t = how far along (0 .. 1), side = -1 back .. 1 front, m = mask"""


def worm(g, pts, radii, flat=1.0, x0=None):
    """pts: (y, z) or (x, y, z). Every cell gets its place on the line"""
    p = np.array([(0, *q) if len(q) == 2 else q for q in pts], float)
    n = 14
    p2 = smooth(p, n, False)
    r = PchipInterpolator(np.linspace(0, 1, len(radii)), radii)(np.linspace(0, 1, len(p2)))
    q = np.stack(g.centres(), -1)
    best = np.full(g.shape, 9.0)
    t = np.zeros(g.shape)
    side = np.zeros(g.shape)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p2, axis=0), axis=1))])
    for k in range(len(p2)):
        a, b = p2[max(k - 1, 0)], p2[min(k + 1, len(p2) - 1)]
        d = (b - a) / np.linalg.norm(b - a)
        v = q - p2[k]
        e = np.sqrt((v[..., 0] / flat) ** 2 + v[..., 1] ** 2 + v[..., 2] ** 2) / r[k]
        w = e < best
        best[w] = e[w]
        t[w] = L[k] / L[-1]
        front = np.array([0, -d[2], d[1]])  # to the front when the line runs down
        side[w] = (v[w] @ front) / r[k]
    o = Path()
    o.t, o.side, o.e, o.m, o.L, o.p = t, side, best, best <= 1, L[-1], p2
    return o


HORSE = [(-0.04, 0.86), (-0.12, 0.6), (-0.04, 0.3), (0.04, 0.0), (-0.02, -0.32), (-0.14, -0.62), (-0.14, -0.9), (0.0, -1.12), (0.22, -1.18), (0.4, -1.04), (0.4, -0.84), (0.25, -0.8)]
HORSE_R = [0.2, 0.2, 0.29, 0.34, 0.26, 0.19, 0.16, 0.14, 0.12, 0.105, 0.09, 0.075]


def seahorse_body(g, col, ridge, belly, cut_at=(0.2, 0.36, 0.5, 0.64, 0.8), snout=None, head=None):
    w = worm(g, HORSE, HORSE_R, 0.92)
    # bony rings: every fourth pixel stands out
    step = 4 * g.h / w.L
    ring = (w.t / step) % 1 < 0.27
    big = w.e <= 1 + 0.9 * g.h / 0.22
    m = w.m | (big & ring & (w.side < 0.55))
    k = np.zeros(g.shape, int)
    for c in cut_at:
        k += w.t > c
    for i in range(len(cut_at) + 1):
        g.fill(m & (k == i), f"SpineV1_{i}", col)
    g.fill(m & ring, col=ridge)
    b = m & (w.side > 0.42) & (np.abs(g.centres()[0]) < 0.15 + 0.1 * w.side) & (w.t < 0.62) & (w.t > 0.08)
    g.fill(b, col=belly)
    g.fill(b & ring, col=mix(belly, ridge, 0.35))
    # head: round, with a long nose
    h = head or col
    g.ball((0, 0.06, 0.98), (0.26, 0.3, 0.27), "Head", h)
    g.ball((0, 0.0, 0.8), (0.21, 0.23, 0.2), "Head", h)
    rod(g, [(0, 0.26, 0.92), (0, 0.6, 0.87), (0, 0.78, 0.86)], [0.13, 0.085, 0.1], "Head", snout or belly)
    g.fill(g.pick("^Head$") & (g.centres()[1] > 0.8), col=ridge)
    w.ring, w.k, w.m, w.belly = ring, k, m, b
    return w


def horse_fins(g, w, back, side, rim=None, moon=False):
    fin(g, [(-0.26, 0.28), (-0.52, 0.36), (-0.66, 0.1), (-0.6, -0.16), (-0.36, -0.3), (-0.16, -0.24), (-0.14, 0.1)], "Fin_dorsal", back, root=(0.0, 0.02), rim=rim, rays=2.6)
    plate(g, (0.18, -0.08, 0.84), (0.42, -0.8, 0.1), (0, 0, 1), [(0, 0.08), (0.14, 0.17), (0.28, 0.14), (0.32, 0.0), (0.24, -0.14), (0.1, -0.14), (0, -0.08)], "Fin_pectoral_L", side, root=(-0.12, 0), rim=rim, rays=2.6)


def seahorse(g):
    x, y, z = g.centres()
    w = seahorse_body(g, "FF8A26", "D9601A", "FFE2A8")
    # pale saddles on the back, freckles on the cheeks
    for t in (0.22, 0.42, 0.6, 0.78, 0.93):
        g.fill(w.m & (np.abs(w.t - t) < 0.025) & (w.side < 0.3), col="FFC46A")
    horse_fins(g, w, ["FF8A26", "FFB24A", "FFD88A"], ["FF8A26", "FFC46A"], "D9601A")
    # a crown of little horns
    for a, h, b in ((0.16, 1.36, 0.0), (0.0, 1.46, 0.0), (-0.16, 1.36, -0.02), (-0.27, 1.18, -0.06)):
        rod(g, [(0, a * 0.8, 1.12), (0, a + b, h)], [0.075, 0.035], "Head_crown", "FF8A26")
        g.ball((0, a + b, h), 0.045, "Head_crown", "FFE2A8")
    for q in ((0.24, 0.24, 0.8), (0.24, 0.12, 0.74)):
        g.ball(q, 0.02, "Head", "D9601A", over=True)
    socket(g, (0.25, 0.1, 1.0), 0.18, "Head", "FFA244", 0.25)
    g.mirror()


def leaf(g, at, d, L, W, name, cols, x=0.0, vein="4E7A1C"):
    """a leaf in the y-z plane, pointing along d = (y, z), leaning sideways by x"""
    u = np.array([x, d[0], d[1]], float)
    o = [(0, 0.03), (0.3 * L, 0.5 * W), (0.62 * L, 0.42 * W), (L, 0.0), (0.62 * L, -0.42 * W), (0.3 * L, -0.5 * W), (0, -0.03)]
    v = np.array([0, -d[1], d[0]], float)
    m = plate(g, at, u, v, o, name, cols, root=(-0.1, 0), rays=0, thick=1.2)
    rod(g, [at, np.asarray(at) + u / np.linalg.norm(u) * L * 0.62], 0.01, None, None)
    p = rod(g, [at, np.asarray(at) + u / np.linalg.norm(u) * L * 0.66], 0.01, None, None)
    g.fill(p & m, col=vein)
    return m


def leafy_seahorse(g):
    w = seahorse_body(g, "9CC83C", "6E9A28", "F0F4A4")
    horse_fins(g, w, ["8AB834", "B8DC5A", "E0F090"], ["9CC83C", "E0F090"], "5E8A22")
    c = ["7EB02E", "A4D044", "D4EC7A"]
    # leaves from the back, the belly, the tail and the head
    leaf(g, (0, -0.1, 1.16), (-0.35, 1), 0.5, 0.3, "Head_leaf", c)
    leaf(g, (0, 0.06, 1.18), (0.45, 1), 0.36, 0.24, "Head_leaf", c)
    leaf(g, (0, -0.2, 1.0), (-1, 0.35), 0.42, 0.26, "Head_leaf", c)
    leaf(g, (0, 0.5, 0.8), (0.35, -1), 0.26, 0.18, "Head_leaf", c)
    leaf(g, (0.1, -0.26, 0.52), (-1, 0.55), 0.5, 0.3, "SpineV1_0_leaf", c, 0.5)
    leaf(g, (0.12, 0.24, 0.36), (1, 0.25), 0.4, 0.24, "SpineV1_1_leaf", c, 0.45)
    leaf(g, (0.1, 0.24, -0.16), (1, -0.35), 0.44, 0.26, "SpineV1_2_leaf", c, 0.45)
    leaf(g, (0.08, -0.26, -0.5), (-1, 0.1), 0.5, 0.3, "SpineV1_3_leaf", c, 0.5)
    leaf(g, (0.05, -0.27, -0.84), (-1, -0.45), 0.42, 0.26, "SpineV1_3_leaf", c, 0.4)
    leaf(g, (0, 0.1, -1.24), (0.3, -1), 0.3, 0.22, "SpineV1_4_leaf", c)
    leaf(g, (0, 0.46, -1.04), (1, 0.1), 0.3, 0.2, "SpineV1_5_leaf", c)
    socket(g, (0.25, 0.1, 1.0), 0.18, "Head", "B8DC5A", 0.25)
    g.mirror()


def starlight_seahorse(g):
    x, y, z = g.centres()
    w = seahorse_body(g, "3E54C4", "2A3A96", "A8BCFF", snout="8AA4FF")
    # dusk colours: blue on top, violet in the tail
    for i, cc in enumerate(["3E54C4", "4C54D0", "6250D8", "7C54E0", "9860E8", "B874F0"]):
        sel = w.m & (w.k == i) & ~w.belly
        g.fill(sel & ~w.ring, col=cc)
        g.fill(sel & w.ring, col=mix(cc, "101040", 0.3))
    # the back fin is a crescent moon
    r1, r2 = np.hypot(y + 0.28, z - 0.02), np.hypot(y + 0.12, z - 0.02)
    moon = (r1 < 0.42) & (r2 > 0.4) & (np.abs(x) < g.h * 1.1) & (g.id == 0)
    g.fill(moon, "Fin_dorsal", "FFF0A0")
    g.fill(moon & (r1 > 0.42 - 1.2 * g.h), "Fin_dorsal", "FFD860")
    for q in ((-0.6, 0.12), (-0.62, -0.1)):
        pix(g, moon, 1, 2, q[0], q[1], 1, "FFD860")
    plate(g, (0.18, -0.08, 0.84), (0.42, -0.8, 0.1), (0, 0, 1), [(0, 0.08), (0.14, 0.17), (0.28, 0.14), (0.32, 0.0), (0.24, -0.14), (0.1, -0.14), (0, -0.08)], "Fin_pectoral_L", ["8AA4FF", "D8E0FF"], root=(-0.12, 0), rim="FFFFFF", rays=2.6)
    # stars on the body: plus signs and single points
    sk = g.skin()
    for q, n in (((-0.18, 0.5), 1), ((0.0, 0.24), 3), ((-0.12, -0.14), 1), ((-0.1, -0.44), 3), ((-0.2, -0.78), 1), ((0.12, -1.16), 1)):
        side = g.pick("^SpineV") & sk & (np.abs(x) > 0.02)
        pix(g, side, 1, 2, q[0], q[1], 1, "FFF6B0", flat=True)
        if n == 3:
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                pix(g, side, 1, 2, q[0] + a * g.h, q[1] + b * g.h, 1, "FFE46A", flat=True)
    # a star for a crown
    rod(g, [(0, -0.02, 1.2), (0, -0.04, 1.36)], 0.05, "Head_crown", "2A3A96")
    o = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        q = 0.33 if i % 2 == 0 else 0.15
        o.append((-0.04 + q * math.cos(a), 1.54 + q * math.sin(a)))
    fin(g, o, "Head_crown", ["FFE24A"], root=(-0.04, 1.54), rays=0, round_=False, thick=3)
    fin(g, [(-0.04 + (a - -0.04) * 0.5, 1.54 + (b - 1.54) * 0.5) for a, b in o], "Head_crown", ["FFFBD0"], root=(-0.04, 1.54), rays=0, round_=False, thick=3, over=True, mat=1)
    socket(g, (0.25, 0.1, 1.0), 0.18, "Head", "5A74E8", 0.25)
    g.mirror()


def mismatched_seahorse(g):
    x, y, z = g.centres()
    pal = ["40E0A0", "FF60E0", "FFE040", "4AA8FF", "FF8A3A", "9A6AF0"]
    w = seahorse_body(g, pal[0], pal[0], "FFF2D8", cut_at=(0.16, 0.32, 0.48, 0.64, 0.82), snout="FFE040", head="40E0A0")
    order = [1, 2, 3, 0, 4, 5]
    for i in range(6):
        for s in (1, -1):  # another colour on either side
            c = pal[(order[i] + (0 if s > 0 else 3)) % 6]
            sel = w.m & (w.k == i) & (x * s >= (0 if s > 0 else 1e-6)) & ~w.belly
            g.fill(sel & ~w.ring, col=c)
            g.fill(sel & w.ring, col=mix(c, "20204A", 0.22))
    # patches sewn on with dark thread
    sk = g.skin()
    side = g.pick("^(SpineV|Head)") & sk
    for t in (0.16, 0.32, 0.48, 0.64, 0.82):
        g.fill(side & (np.abs(w.t - t) < 0.62 * g.h / w.L) & (idx(g)[0] % 2 == 0) & ~g.pick("^Head"), col="33284E", flat=True)
    g.fill(g.pick("^Head$") & (y < -0.02) & (z > 0.94), col="FF60E0")
    g.fill(g.pick("^Head$") & (np.abs(y + 0.02) < 0.6 * g.h) & (z > 0.94) & (idx(g)[0] % 2 == 0) & sk, col="33284E", flat=True)
    # one antler, one button on a spring
    rod(g, [(0.1, 0.0, 1.16), (0.17, -0.02, 1.38), (0.12, 0.0, 1.62)], [0.06, 0.05, 0.035], "Head_horn", "9A6AF0")
    rod(g, [(0.16, -0.02, 1.36), (0.32, 0.02, 1.52)], [0.045, 0.03], "Head_horn", "9A6AF0")
    rod(g, [(-0.1, 0.0, 1.1), (-0.16, 0.0, 1.46)], 0.045, "Head_crown", "8A94A8")
    g.ball((-0.17, 0.0, 1.5), 0.125, "Head_crown", "FFE040")
    g.fill(g.pick("^Head_crown") & (np.abs(z - 1.5) < 0.6 * g.h) & (y > 0.05), col="B07A10")
    fin(g, [(-0.26, 0.28), (-0.52, 0.36), (-0.66, 0.1), (-0.6, -0.16), (-0.36, -0.3), (-0.16, -0.24), (-0.14, 0.1)], "Fin_dorsal", ["4AA8FF", "8ACCFF", "FFFFFF"], root=(0.0, 0.02), rim="FF8A3A", rays=2.6)
    o = [(0, 0.08), (0.14, 0.17), (0.28, 0.14), (0.32, 0.0), (0.24, -0.14), (0.1, -0.14), (0, -0.08)]
    plate(g, (0.18, -0.08, 0.84), (0.42, -0.8, 0.1), (0, 0, 1), o, "Fin_pectoral_L", ["FF8A3A", "FFC46A"], root=(-0.12, 0), rim="B0501A", rays=2.6)
    plate(g, (-0.18, -0.08, 0.84), (-0.42, -0.8, 0.1), (0, 0, 1), [(a * 1.35, b * 1.35) for a, b in o], "Fin_pectoral_R", ["9A6AF0", "D0B0FF"], root=(-0.12, 0), rim="5A34B0", rays=2.6)
    m = socket(g, (0.25, 0.1, 1.0), 0.21, "Head", "8AF0C8", 0.25)
    j = 2 * int(g.at(0, 0, 0)[0]) - idx(g)[0]
    g.fill(m[np.clip(j, 0, g.shape[0] - 1), idx(g)[1], idx(g)[2]], "Head", "FFA0EC")


# ------------------------------------------------------------------------------------------------ stars
ARM_AT = [-math.pi / 2 + i * 2 * math.pi / 5 for i in range(5)]  # the first arm points away from you, so the star stands upright on its two legs


def star(g, R_, w0, w1, H0, H1, col, soft=0.12, pieces=True):
    """a starfish lying flat. gives u = along the arm, v = across it (-1 .. 1), a = arm number, top = height of its back"""
    x, y, z = g.centres()
    o = Path()
    best = np.zeros(g.shape)
    o.u, o.v, o.a = np.zeros(g.shape), np.zeros(g.shape), np.zeros(g.shape, int)
    first = np.full(g.shape, -9.0)
    for i, a in enumerate(ARM_AT):
        u = x * math.cos(a) + y * math.sin(a)
        v = -x * math.sin(a) + y * math.cos(a)
        t = np.clip(u / R_, 0, 1)
        w = w0 + (w1 - w0) * t ** 0.8
        end = np.clip((u - (R_ - w1)) / w1, 0, 1)
        back = np.clip(-u / w0, 0, 1)
        e = (v / w) ** 2 + end ** 2 + back ** 2
        h = (H0 + (H1 - H0) * t) * np.sqrt(np.clip(1 - e, 0, 1))
        best = np.maximum(best, h) + soft * np.minimum(np.minimum(best, h), 0.2)
        k = u > first
        first[k] = u[k]
        o.u[k], o.v[k], o.a[k] = (u / R_)[k], (v / w)[k], i
    o.top = best
    o.m = (z < best) & (z > -best * 0.35) & (best > 0.25 * g.h)
    g.fill(o.m, "Head", col)
    if pieces:
        for i in range(5):
            g.fill(o.m & (o.a == i) & (o.u > 0.42), f"Arm{i + 1}_0")
            g.fill(o.m & (o.a == i) & (o.u > 0.72), f"Arm{i + 1}_1")
    o.skin = o.m & (z > best - 1.5 * g.h) & (z > 0)
    return o


def star_face(g, o, y0, wide, col, up=0.05):
    """a smile on the back of a star, seen from the front"""
    x, y, z = g.centres()
    tops_ = g.pick("^(Head|Arm)") & ~np.roll(g.id > 0, -1, 2)
    g.fill(tops_ & (np.abs(x) < wide) & (np.abs(y - (y0 - up * (x / wide) ** 2)) < 0.62 * g.h), col=col, flat=True)


def flat_eye(g, c, r, col, top):
    """a round step for an eye on a star"""
    x, y, z = g.centres()
    m = (np.abs(x - c[0]) ** 2.5 + np.abs(y - c[1]) ** 2.5) ** 0.4 <= r
    g.fill(m & (z > 0) & (z < top), "Head", col)


def starfish(g):
    x, y, z = g.centres()
    o = star(g, 1.12, 0.44, 0.17, 0.42, 0.2, "FF6E9A")
    sk = o.skin
    g.fill(o.m & (z < 0.03), col="D84878")
    g.fill(sk & (np.abs(o.v) > 0.62) & (o.u > 0.3), col="E8507E")
    g.fill(sk & (o.u > 0.86), col="FFB0C6")
    # beads: a row along every arm, smaller ones on both sides
    n = 0
    for i, a in enumerate(ARM_AT):
        for q in (0.46, 0.62, 0.78):
            pix(g, sk & (o.a == i), 0, 1, 1.12 * q * math.cos(a), 1.12 * q * math.sin(a), 2, "FFE4EC")
        for q in (0.4, 0.56, 0.72):
            for s in (1, -1):
                b = 0.17 - 0.08 * q
                cx, cy = 1.12 * q * math.cos(a) - s * b * math.sin(a), 1.12 * q * math.sin(a) + s * b * math.cos(a)
                pix(g, sk & (o.a == i), 0, 1, cx, cy, 1, "FFC4D4")
    for xx in (0.19, -0.19):
        flat_eye(g, (xx, -0.02), 0.2, "FF86AC", 0.42)
    star_face(g, o, 0.3, 0.13, "8A1E48")
    ch = g.pick("^Head") & (np.hypot(np.abs(x) - 0.33, y - 0.22) < 0.075) & ~np.roll(g.id > 0, -1, 2)
    g.fill(ch, col="FF3E74")


def cushion_star(g):
    x, y, z = g.centres()
    # a puffy pentagon
    a = np.arctan2(y, x)
    k = np.cos((a + math.pi / 2 + math.pi / 5) % (2 * math.pi / 5) - math.pi / 5)
    r = np.hypot(x, y)
    c5 = np.cos(5 * (a + math.pi / 2))
    R_ = 0.88 + 0.15 * c5
    e = r / R_
    top = 0.56 * np.clip(1 - e ** 2.6, 0, 1) ** 0.5
    m = (e < 1) & (z < top) & (z > -0.08 - 0.05 * (1 - e))
    del k
    g.fill(m, "Head", "FF9A30")
    sk = m & (z > top - 1.6 * g.h)
    # soft and light in the middle, a row of red buttons down every arm
    g.fill(sk & (e < 0.86), col="FFAE42")
    g.fill(sk & (e < 0.62), col="FFC05A")
    for i, b in enumerate(ARM_AT):
        for q, n in ((0.7, 3), (0.5, 3)):
            pix(g, sk, 0, 1, q * math.cos(b), q * math.sin(b), n + 2, "FFE0A0")
            pix(g, sk, 0, 1, q * math.cos(b), q * math.sin(b), n, "D8501E")
    # the hem: blocks all round, light and dark
    hem = m & (e > 0.85)
    g.fill(hem, col="FFD890")
    g.fill(hem & (np.floor((a + math.pi / 2 + math.pi / 35) / (2 * math.pi / 35)) % 2 == 0), col="F08A28")
    g.fill(m & (z < 0), col="FFE8C0")
    for i, b in enumerate(ARM_AT):
        g.fill(m & (x * math.cos(b) + y * math.sin(b) > 0.66), f"Arm{i + 1}_0")
    for xx in (0.21, -0.21):
        flat_eye(g, (xx, 0.1), 0.21, "FFC468", 0.6)
    tops_ = g.pick("^(Head|Arm)") & ~np.roll(g.id > 0, -1, 2)
    g.fill(tops_ & (np.abs(x) < 0.13) & (np.abs(y - (0.42 - 0.06 * (x / 0.13) ** 2)) < 0.62 * g.h), col="7A2A10", flat=True)
    g.fill(tops_ & (np.hypot(np.abs(x) - 0.36, y - 0.36) < 0.08), col="FF6A50")


def lunar_star(g):
    x, y, z = g.centres()
    o = star(g, 1.14, 0.46, 0.2, 0.42, 0.24, "DCDEEA")
    sk = o.skin
    # day side and night side, like the moon in its phases
    night = o.m & (np.hypot(x + 0.62, y + 0.1) > 1.02) & (x > 0)
    g.fill(o.m & (z < 0.03), col="A4A8BC")
    g.fill(night, col="9CA2C0")
    g.fill(night & (z < 0.03), col="747A9C")
    # craters: a dark bowl with a bright rim
    for q, n in (((0.62, 0.0), 4), ((-0.66, -0.16), 4), ((0.44, 0.7), 4), ((-0.5, 0.58), 3), ((-0.9, -0.3), 3), ((0.9, -0.3), 3), ((-0.6, 0.84), 2), ((0.36, -0.34), 3)):
        c = sk & ~g.pick("Hat")
        f = night
        for nn, day, dark in ((n + 2, "FFFFFF", "B8BEDA"), (n, "9498B4", "6A7096")):
            pix(g, c & ~f, 0, 1, q[0], q[1], nn, day)
            pix(g, c & f, 0, 1, q[0], q[1], nn, dark)
    # the arm at the top wears a nightcap
    cap = (o.a == 0) & (o.u > 0.5)
    ex = nd.binary_dilation(o.m & cap, iterations=1) & cap
    g.fill(ex, "Arm1_0_hat", "3A56B8")
    g.fill(ex & (o.u > 0.72), "Arm1_1_hat")
    g.fill(ex & (np.floor(o.u * 1.14 / (3.2 * g.h)) % 2 == 0), col="2C4496")
    brim = nd.binary_dilation(o.m, iterations=2) & (o.a == 0) & (np.abs(o.u - 0.47) < 0.05) & (z > -0.1)
    g.fill(brim, "Arm1_0_hat", "FFFFFF", tone=0)
    g.ball((0.0, -1.2, 0.12), 0.15, "Arm1_1_hat", "FFF0A8")
    for q in ((0.07, -0.72), (-0.08, -0.9)):
        pix(g, ex & (z > 0.1), 0, 1, q[0], q[1], 1, "FFF0A8", flat=True)
    for xx in (0.2, -0.2):
        flat_eye(g, (xx, 0.02), 0.2, "D4D8E8", 0.42)
    star_face(g, o, 0.33, 0.09, "4A5078", 0.04)
    g.fill(g.pick("^Head") & (np.hypot(np.abs(x) - 0.33, y - 0.26) < 0.07) & ~np.roll(g.id > 0, -1, 2), col="F4B4CC")


# ------------------------------------------------------------------------------------------------ crabs
def turn(g, prof, name, cols, at=(0, 0), hollow=None, over=True, lean=(0, 0)):
    """something round turned on a wheel: prof = [(z, radius), ...] from below, colours one per step between them.
    lean = how far the axis moves in x and y per unit of height"""
    x, y, z = g.centres()
    p = np.array(prof, float)
    cols = [cols] * (len(p) - 1) if isinstance(cols, str) else cols
    dz = z - p[0, 0]
    r = np.hypot(x - at[0] - lean[0] * dz, y - at[1] - lean[1] * dz)
    m = np.zeros(g.shape, bool)
    for (a, ra), (b, rb), c in zip(p[:-1], p[1:], cols):
        k = (z >= a - 1e-9) & (z < b) & (r <= ra + (rb - ra) * (z - a) / (b - a))
        if not over:
            k &= g.id == 0
        g.fill(k, name, c, mat=0, tone=0)
        m |= k
    return m, r


def limbs(g, pairs):
    """after mirror: the limbs on the other side get their own number"""
    x = g.centres()[0]
    for a, b in pairs.items():
        for i, n in enumerate(list(g.names)):
            if i and re.match(a + r"_", n):
                m = (g.id == i) & (x < -0.4 * g.h)
                if m.any():
                    g.fill(m, re.sub("^" + a, b, n))


def crab_base(g, col, dark, belly, tip, claw=None, w=0.68, d=0.52, h=0.36, legs=3, claws=True, top=None):
    """body, legs and raised claws; the face looks to +y. Only x > 0 matters: mirror later"""
    x, y, z = g.centres()
    e = (np.abs(x) / w) ** 2.6 + (np.abs(y) / d) ** 2.6 + (np.abs(z) / np.where(z > 0, h, h * 0.8)) ** 2.4
    m = e <= 1
    for i in range(legs):
        yy = 0.18 - 0.24 * i
        k = f"Leg{i + 1}"
        out = 1.02 - 0.05 * abs(i - 1)
        rod(g, [(0.5, yy, -0.06), (0.8, yy * 1.35, 0.12), (out, yy * 1.6, -0.08)], [0.1, 0.085, 0.07], k + "_0", col)
        rod(g, [(out, yy * 1.6, -0.08), (out + 0.05, yy * 1.7, -0.46)], [0.07, 0.03], k + "_0", dark)
        g.fill(g.pick(f"^{k}_") & (z < -0.36), col=tip)
    g.fill(m, "Head", col)
    g.fill(m & (z < -0.1), col=belly)
    g.fill(m & (np.abs(z + 0.1) < 0.6 * g.h), col=dark)
    if claws:
        c = claw or col
        rod(g, [(0.5, 0.3, -0.02), (0.82, 0.5, 0.0), (0.86, 0.58, 0.18)], [0.1, 0.09, 0.09], "Arm1_0", dark)
        a = (np.abs((x - 0.86) / 0.24) ** 2.2 + np.abs((y - 0.6) / 0.17) ** 2.2 + np.abs((z - 0.42) / 0.33) ** 2.2) <= 1
        slit = (np.abs(x - 0.82 - 0.1 * (z - 0.4)) < 0.05 + 0.12 * np.clip(z - 0.5, 0, 1)) & (z > 0.42)
        g.fill(a & ~slit, "Arm1_0", c)
        g.fill(a & ~slit & (z > 0.62), col=tip)
        g.fill(a & ~slit & (z < 0.26), col=mix(c, dark, 0.5))
        g.clear(a & slit)
    return m, e


def stalks(g, col, x0=0.22, y0=0.34, z0=0.62, r=0.2, foot=0.2, ball=None):
    rod(g, [(x0 * 0.9, y0 - 0.06, foot), (x0, y0, z0)], [0.09, 0.08], "Head", col)
    g.ball((x0, y0, z0), (r, r * 0.8, r), "Head", ball or col)


def eyes_front(x0, y0, z0, r):
    return [((x0, y0, z0), r, (0, 1, 0)), ((-x0, y0, z0), r, (0, 1, 0))]


CRAB_LIMBS = {"Leg1": "Leg4", "Leg2": "Leg5", "Leg3": "Leg6", "Arm1": "Arm2"}


def grin(g, y0, z0, wide, up, col="6A1420", inside="FF9AA8", deep=0.07, teeth=False):
    """an open smiling mouth on a face that looks to +y"""
    x, y, z = g.centres()
    f = g.pick("^Head") & (y > y0) & ~np.roll(g.id > 0, -1, 1)
    c = z0 + up * (x / wide) ** 2
    m = f & (np.abs(x) < wide) & (z < c + 0.4 * g.h) & (z > z0 - deep + (deep + up) * (x / wide) ** 2 - 0.4 * g.h)
    g.fill(m, col=col, flat=True)
    if inside:
        g.fill(m & (z < z0 - deep * 0.55) & (np.abs(x) < wide * 0.5), col=inside, flat=True)
    if teeth:
        g.fill(m & (z > c - 0.8 * g.h) & (np.abs(np.abs(x) - 0.09) < 0.7 * g.h), col=WHITE, flat=True)


def crab(g):
    x, y, z = g.centres()
    m, e = crab_base(g, "F0402E", "B8242A", "FFB49A", "3A1A22")
    # lighter shell with a scalloped edge and freckles
    up = m & (z > 0.02)
    g.fill(up & (z > 0.2), col="FF5A3E")
    g.fill(up & (np.abs(z - 0.05) < 0.05) & (np.floor(np.arctan2(y, x) / 0.24) % 2 == 0), col="FF8A66")
    for q in ((0.0, -0.1, 4), (0.32, -0.12, 3), (0.2, -0.34, 2), (0.0, 0.18, 2)):
        pix(g, tops(g) & m & (z > 0), 0, 1, q[0], q[1], q[2], "FFA070")
    stalks(g, "F0402E")
    grin(g, 0.2, 0.06, 0.18, 0.05)
    cheeks(g, 0.36, 0.45, 0.04, 0.09, "FF8A8A")
    g.mirror()
    limbs(g, CRAB_LIMBS)


def hermit_crab(g):
    x, y, z = g.centres()
    crab_base(g, "EE7A3C", "B84E22", "FFDCB0", "FFE8C8", claw="F48A48", w=0.56, d=0.46, h=0.32)
    stalks(g, "EE7A3C", 0.2, 0.36, 0.52, 0.19)
    g.ball((0.0, 0.3, 0.05), (0.42, 0.22, 0.26), "Head", "F48A48")
    grin(g, 0.2, 0.06, 0.14, 0.04)
    cheeks(g, 0.28, 0.48, 0.06, 0.07, "FF6A5A")
    g.mirror()
    limbs(g, CRAB_LIMBS)
    # the shell: four whorls that lean over, cream with brown flames
    for i, (c, r) in enumerate((((0.0, -0.4, 0.42), 0.6), ((0.1, -0.5, 0.86), 0.43), ((0.2, -0.58, 1.2), 0.28), ((0.28, -0.64, 1.44), 0.16))):
        v = [(x - c[0]) / r, (y - c[1]) / r, (z - c[2]) / (r * 0.72)]
        d = np.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
        m = (d <= 1) & ~((g.pick("^Head_shell")) & False)
        front = g.pick("^(Head|Eye)$") & (y > 0.08)
        m &= ~front
        g.fill(m, "Head_shell", "FFEBC4", tone=0)
        a = np.arctan2(v[0], v[1])
        fl = np.floor((a + 0.5 * v[2] + i * 0.35) / (2 * math.pi) * (9 - i)) % 3 == 0
        g.fill(m & fl, col="A85A2C")
        g.fill(m & (v[2] > 0.62), col="FFF6E0")
        g.fill(m & (v[2] < -0.55), col="E0B47C")
        g.fill(m & (v[2] < -0.55) & fl, col="7C3E1E")
    # the rim of the door
    q = np.hypot(x / 0.5, (z - 0.3) / 0.46)
    g.fill((np.abs(q - 1) < 0.13) & (np.abs(y + 0.0) < 0.09) & (z > 0.05) & ~g.pick("^(Arm|Leg)"), "Head_shell", "FFF6E0", tone=0)


def satellite_crab(g):
    x, y, z = g.centres()
    m, e = crab_base(g, "D4DCE8", "8E9AB0", "FFC83A", "5A6680", claw="E8EEF6")
    # panels, rivets and gold foil
    g.fill(m & (z > 0.22), col="F0F4FA")
    g.fill(m & (z > -0.1) & (np.abs(np.abs(x) - 0.42) < 0.6 * g.h), col="9AA6BC")
    foil = m & (z < -0.1)
    g.fill(foil & ((idx(g)[0] + idx(g)[1] + idx(g)[2]) % 4 == 0), col="FFE27A")
    # solar wings: a frame of blue cells on either side
    rod(g, [(0.4, -0.34, 0.2), (0.6, -0.36, 0.74), (0.84, -0.36, 0.74)], 0.05, "Head", "8E9AB0")
    X, Z = idx(g)[0] - int(g.at(0.66, 0, 0)[0]), idx(g)[2] - int(g.at(0, 0, 0.54)[2])
    n = int(round(0.7 / g.h / 4)) * 4 + 1
    pan = (X >= 0) & (X < n) & (Z >= 0) & (Z < 9) & (np.abs(y + 0.36) < 0.9 * g.h)
    g.fill(pan, "Head_panel", "3E92FF", tone=0)
    g.fill(pan & ((X + Z) % 8 < 3), col="7CC0FF")
    g.fill(pan & ((X % 4 == 0) | (Z % 4 == 0)), col="1C4CB0")
    g.fill(pan & ((X == 0) | (X == n - 1) | (Z == 0) | (Z == 8)), col="F0F4FA")
    # a dish on its back that listens to the front, and a lamp
    rod(g, [(0, -0.3, 0.3), (0, -0.32, 0.92)], 0.07, "Head_dish", "8E9AB0")
    r = np.hypot(x, z - 0.98)
    deep = y + 0.36 - 1.6 * r ** 2
    dish = (r < 0.37) & (np.abs(deep) < 0.95 * g.h)
    g.fill(dish, "Head_dish", "F4F8FF", tone=0)
    g.fill(dish & (r < 0.29), col="AEBEDA")
    g.fill(dish & (np.abs(r - 0.17) < 0.6 * g.h), col="8E9AB0")
    rod(g, [(0, -0.34, 0.98), (0, -0.04, 0.98)], 0.045, "Head_dish", "FFC83A")
    g.ball((0, -0.02, 0.98), 0.075, "Head_dish", "FF5040", mat=1)
    stalks(g, "8E9AB0", 0.21, 0.36, 0.44, 0.2, ball="F0F4FA")
    grin(g, 0.2, 0.05, 0.19, 0.0, col="24324E", inside="58C8FF", deep=0.1)
    g.mirror()
    limbs(g, CRAB_LIMBS)


KEY = ["11111110", "10000010", "10111010", "10101010", "10001010", "11111011"]  # a Greek key, from above, repeats sideways


def vase_hermit(g):
    x, y, z = g.centres()
    crab_base(g, "58B4F0", "2E78C4", "D4F0FF", "2A5AA0", claw="74C6F8", w=0.56, d=0.46, h=0.32)
    stalks(g, "58B4F0", 0.21, 0.4, 0.5, 0.2)
    g.ball((0.0, 0.32, 0.05), (0.42, 0.2, 0.26), "Head", "74C6F8")
    grin(g, 0.2, 0.06, 0.15, 0.04)
    cheeks(g, 0.29, 0.48, 0.06, 0.07, "FF8AB0")
    # an old Greek jar on its back
    T, K, C = "D8703A", "2A2430", "FAD696"
    at = (0, -0.34)
    prof = [(-0.12, 0.2), (0.0, 0.3), (0.22, 0.5), (0.5, 0.58), (0.72, 0.55), (0.9, 0.4), (1.02, 0.25), (1.12, 0.2), (1.3, 0.2), (1.36, 0.27), (1.48, 0.29)]
    p = np.array(prof)
    r = np.hypot(x - at[0], y - at[1])
    rr = np.interp(z, p[:, 0], p[:, 1])
    v = (z >= p[0, 0]) & (z <= p[-1, 0]) & (r <= rr)
    v &= ~(g.pick("^(Head|Arm|Leg)") & (y > 0.1))
    g.fill(v, "Head_vase", T)
    g.fill(v & (z > 1.0), col=K)
    g.fill(v & (z > 1.36), col=T)
    g.fill(v & (z < 0.06), col=K)
    g.clear(v & (r < 0.17) & (z > 1.36))
    g.fill(v & (np.abs(z - 0.96) < 0.8 * g.h), col=C)
    # the key pattern runs round the widest part
    a = np.floor(np.arctan2(x, y + 0.34) * 0.56 / g.h + 0.5).astype(int)
    z0 = int(g.at(0, 0, 0.42)[2])
    row = idx(g)[2] - z0
    key = np.array([[c == "1" for c in q] for q in KEY[::-1]])
    band = v & (row >= -1) & (row <= 6)
    g.fill(band, col=C)
    inn = v & (row >= 0) & (row < 6)
    g.fill(inn & key[np.clip(row, 0, 5), a % 8], col=K)
    g.fill(v & ((row == -2) | (row == 7)), col=K)
    # rays round the foot, leaves on the shoulder
    g.fill(v & (z > 0.06) & (row < -3) & (np.abs((a % 6) - 2.5) < 1.1), col=K)
    g.fill(v & (row > 8) & (z < 0.9) & (a % 4 < 2), col=K)
    # two handles
    rod(g, smooth([(0.2, -0.34, 1.24), (0.46, -0.34, 1.26), (0.6, -0.34, 1.02), (0.5, -0.34, 0.8)], 5, False), 0.055, "Head_vase", K, over=False)
    g.mirror()
    limbs(g, CRAB_LIMBS)


def martian_crab(g):
    x, y, z = g.centres()
    m, e = crab_base(g, "EC4438", "A82030", "FFAE84", "5A1426", claw="F2584A")
    for q in ((0.4, 0.3, 2), (0.56, 0.06, 2)):
        pix(g, tops(g) & m, 0, 1, q[0], q[1], q[2], "FF8A6A")
    # the saucer it lives in
    at = (0, -0.3)
    turn(g, [(0.2, 0.34), (0.32, 0.5), (0.42, 0.84), (0.5, 0.88), (0.56, 0.84), (0.66, 0.56), (0.74, 0.48)], "Head_ufo", ["6A7090", "7E86A8", "C8D0E4", "E4EAF6", "B0B8D0", "9AA2C0"], at=at)
    r = np.hypot(x - at[0], y - at[1])
    a = np.arctan2(x - at[0], y - at[1])
    k = (a / (2 * math.pi) * 14) % 1
    u = g.pick("^Head_ufo")
    g.fill(u & (np.abs(z - 0.5) < 1.1 * g.h) & (r > 0.78) & (np.abs(k - 0.5) < 0.19), col="A8FF50", mat=1)
    g.fill(u & (z > 0.56) & (z < 0.68) & (np.abs(((a / (2 * math.pi) * 10) % 1) - 0.5) < 0.12), col="8088A8")
    # glass dome with the pilot inside
    dome = np.sqrt(((x - at[0]) / 0.46) ** 2 + ((y - at[1]) / 0.46) ** 2 + ((z - 0.7) / 0.46) ** 2)
    g.ball((0, -0.3, 0.86), (0.2, 0.17, 0.2), "Head_pilot", "8CE848")
    g.ball((0, -0.3, 0.68), (0.13, 0.12, 0.12), "Head_pilot", "5CB02E")
    f = g.pick("^Head_pilot")
    g.fill(f & (np.hypot((np.abs(x) - 0.1) / 1.0, (z - 0.88)) < 0.065) & (y > -0.24), col="16122A", flat=True)
    gl = (dome <= 1) & (dome > 1 - 1.5 * g.h / 0.46) & (z > 0.72) & (g.id == 0) & (y < -0.1)
    g.fill(gl, "Head_glass", "C8FF9A", mat=2)
    g.glass["Head"] = 60
    ring = (dome <= 1.02) & (dome > 1 - 1.6 * g.h / 0.46) & (np.abs(y + 0.1) < 0.7 * g.h) & (z > 0.7)
    g.fill(ring, "Head_ufo", "E4EAF6", mat=0)
    # eyes on long green stalks
    rod(g, [(0.2, 0.34, 0.2), (0.26, 0.42, 0.4), (0.26, 0.42, 0.6)], [0.085, 0.075, 0.075], "Head", "8CE848")
    g.ball((0.27, 0.42, 0.66), (0.21, 0.16, 0.21), "Head", "EC4438")
    grin(g, 0.2, 0.05, 0.2, 0.0, deep=0.11, teeth=True)
    g.mirror()
    limbs(g, CRAB_LIMBS)


# ------------------------------------------------------------------------------------------------ all the others
def eyeball_squid(g):
    x, y, z = g.centres()
    c = np.array([0, 0.25, 0.0])
    R_ = 0.66
    # arms first, so the body goes over their roots
    n = 8
    for i in range(n):
        a = (i + 0.5) * 2 * math.pi / n
        if math.sin(a) < 0:
            continue
        dx, dz = math.sin(a), math.cos(a)
        sw = 0.12 if i % 2 else -0.05
        pts = smooth([(dx * 0.22, -0.55, dz * 0.24), (dx * 0.4, -0.95, dz * 0.42), (dx * (0.52 + sw), -1.35, dz * (0.5 + sw)), (dx * 0.86, -1.62 - sw, dz * 0.82), (dx * 1.0, -1.42, dz * 1.0)], 4, False)
        k = f"Arm{i + 1}"
        h = len(pts) // 2
        rr = np.linspace(0.13, 0.05, len(pts))
        rod(g, pts[:h + 1], rr[:h + 1], k + "_0", "F0648C")
        rod(g, pts[h:], rr[h:], k + "_1", "F0648C")
        # suckers inside
        for j in range(2, len(pts), 2):
            q = pts[j] - np.array([dx, 0, dz]) * rr[j] * 0.8
            g.fill(rod(g, [q, q + [0, 0.001, 0]], 0.03, None, None) & g.pick("^" + k), col="FFD0DC")
        g.fill(g.pick("^" + k + "_1") & (y > -1.52) & (np.hypot(x, z) > 0.86), col="C83E70")
    # mantle behind the ball
    b = loft(g, [(-0.82, 0, 0.24, 0.24, 0.24), (-0.6, 0, 0.36, 0.36, 0.36), (-0.3, 0, 0.56, 0.56, 0.56), (0.0, 0, 0.7, 0.7, 0.7), (0.2, 0, 0.72, 0.72, 0.72)], "Head", "F0648C", p=2)
    ragged = 0.08 + 0.09 * np.sin(6 * np.arctan2(x, z) + math.pi / 2)
    g.clear(b.m & (y > ragged + 0.08) & (np.sqrt(x ** 2 + z ** 2 + (y - 0.25) ** 2) > R_))
    g.fill(b.m & (z > 0.3), col="FF86A8")
    g.fill(b.m & (z < -0.3), col="D84C7A")
    for q, m_ in (((-0.12, 0.2), 4), ((-0.42, 0.02), 3), ((-0.2, -0.28), 3), ((-0.55, 0.22), 2)):
        pix(g, g.pick("^Head$") & g.skin() & (np.abs(x) > 0.2), 1, 2, q[0], q[1], m_, "C83E70")
    # the eyeball
    d = np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2)
    ball = (d <= R_) & (y > ragged - 0.05)
    th = np.arccos(np.clip((y - c[1]) / np.maximum(d, 1e-6), -1, 1))
    ph = np.arctan2(z, x)
    g.fill(ball, "Head_ball", "FFFFFF", tone=0)
    g.fill(ball & (z < -0.36), col="E2E6F4")
    cornea = (d <= R_ + 0.075) & (th < 0.74)
    g.fill(cornea, "Head_ball", "FFFFFF")
    g.fill(cornea & (th < 0.74), col="4A1430", flat=True)
    iris = cornea & (th < 0.64)
    g.fill(iris, col="C02C6A", flat=True)
    g.fill(iris & (np.floor((ph + math.pi) / (2 * math.pi) * 22) % 2 == 0), col="E8508E", flat=True)
    g.fill(iris & (th < 0.44), col="FF9ABC", flat=True)
    g.fill(iris & (th < 0.36), col=INK, flat=True)
    # veins
    for a0, th1 in ((0.5, 0.9), (1.7, 0.98), (2.7, 0.9), (3.7, 0.95), (4.7, 1.0), (5.6, 0.92)):
        w = a0 + 0.16 * np.sin(th * 11 + a0)
        dd = np.abs((ph - w + math.pi) % (2 * math.pi) - math.pi) * np.sin(th) * R_
        g.fill(g.pick("^Head_ball") & (th > th1) & (dd < 0.55 * g.h), col="F0506A")
    # fins like ears
    plate(g, (0.42, -0.42, 0.18), (0.9, -0.3, 0.42), (0, -1, 0.1), [(0, -0.2), (0.2, -0.24), (0.46, -0.06), (0.52, 0.16), (0.3, 0.26), (0, 0.26)], "Head_fin", ["F0648C", "FF86A8", "FFB4C8"], root=(-0.2, 0.05), rim="C83E70", thick=1.6)
    # a heavy upper lid
    lid = (d > R_ - 0.02) & (d < R_ + 0.13) & (np.abs(y - 0.5 + 0.34 * (0.6 - z)) < 0.075) & (z > 0.12)
    g.fill(lid & (g.id == 0), "Head_lid", "FF86A8")
    keep = {i: (g.id == g.piece(f"Arm{i}_0"), g.id == g.piece(f"Arm{i}_1")) for i in range(1, 5)}
    g.mirror()
    limbs(g, {f"Arm{i}": f"Arm{9 - i}" for i in range(1, 5)})
    del keep


def squid_shine(g):
    """lights in the big eye, on the same side of it"""
    x, y, z = g.centres()
    f = g.pick("^Head_ball") & ~np.roll(g.id > 0, -1, 1)
    pix(g, f & (y > 0.5), 0, 2, 0.12, 0.14, 4, "FFFFFF", flat=True)
    pix(g, f & (y > 0.5), 0, 2, -0.13, -0.13, 2, "FFFFFF", flat=True)


def sea_bunny(g):
    x, y, z = g.centres()
    k = [(-0.82, 0.12, 0.1, 0.2, 0.2), (-0.68, 0.14, 0.24, 0.26, 0.4), (-0.35, 0.16, 0.4, 0.28, 0.54), (0.05, 0.18, 0.46, 0.3, 0.58), (0.4, 0.2, 0.44, 0.32, 0.55), (0.66, 0.2, 0.34, 0.32, 0.45), (0.8, 0.18, 0.22, 0.26, 0.32), (0.88, 0.16, 0.08, 0.1, 0.16)]
    b = loft(g, k, col="FFFFFF", p=2.4)
    m = b.m
    # wavy pink skirt
    e = np.interp(y, [q[0] for q in k], [q[4] for q in k])
    wave = 0.05 * np.sin(np.arctan2(y, x) * 14)
    sk = (np.abs(x) < e + 0.09 + wave) & (np.abs(y) < 0.92 + wave) & (z > -0.17) & (z < -0.04)
    g.fill(sk & (np.hypot(x / 0.68, y / 0.98) < 1.02), "Body", "FFC4DA")
    g.fill(g.pick("^Body$") & (z <= -0.105), col="FF9EC2")
    # fur: little tufts in rows, every third one black
    s = g.skin() & m & (z > 0.05)
    i, j, q = idx(g)
    row = q // 3
    tuft = s & (q % 3 == 1) & ((j + 2 * (row % 3) + (np.abs(x) / g.h).astype(int) // 3) % 6 == 0) & (y < 0.62)
    out = shell(g, tuft) & (np.abs(x) > 0.05)
    del out
    g.tone[tuft] = -0.9
    for yy, zz, n in ((0.3, 0.36, 2), (0.06, 0.16, 2), (0.1, 0.5, 2), (-0.2, 0.34, 3), (-0.44, 0.12, 2), (-0.5, 0.36, 2), (-0.12, 0.04, 2), (0.36, 0.06, 2)):
        pix(g, s & (np.abs(x) > 0.2), 1, 2, yy, zz, n, "2A2632")
    for yy, xx, n in ((0.2, 0.0, 2), (-0.1, 0.2, 2), (-0.3, 0.0, 3), (-0.52, 0.16, 2)):
        pix(g, s & (z > 0.45), 1, 0, yy, xx, n, "2A2632")
    # two big soft ears with black tips
    ear = [(0.2, 0.42, 0.54), (0.25, 0.36, 0.82), (0.33, 0.28, 1.12), (0.36, 0.24, 1.26)]
    rod(g, ear, [0.12, 0.16, 0.14, 0.08], "Head_ear", "FFFFFF")
    en = g.pick("^Head_ear")
    g.fill(en & ~np.roll(g.id > 0, -1, 1) & (z > 0.68) & (z < 1.06) & (np.abs(x - 0.26 - 0.2 * (z - 0.8)) < 0.075), col="FFA8C8")
    g.fill(en & (z > 1.02), col="2A2632")
    # a fluffy tail with dark tips
    for d in fib(20):
        if d[2] < -0.1 or d[0] < -0.05:
            continue
        a = np.array([0, -0.72, 0.36]) + d * 0.12
        rod(g, [np.array([0, -0.68, 0.34]), a + d * 0.14], [0.1, 0.07], "BodyFin", "FFE4EE")
        g.ball(a + d * 0.2, 0.045, "BodyFin", "2A2632")
    # nose, mouth, cheeks
    g.ball((0, 0.86, 0.2), (0.09, 0.07, 0.06), "Body", "FF7AA8")
    f = g.pick("^Body$") & g.skin() & (y > 0.6)
    g.fill(f & (np.abs(z - 0.03 - 0.8 * np.abs(np.abs(x) - 0.09)) < 0.62 * g.h) & (np.abs(x) < 0.19), col="4A3040", flat=True)
    g.fill(f & (np.abs(x) < 0.6 * g.h) & (z > 0.06) & (z < 0.16), col="4A3040", flat=True)
    cheeks(g, 0.32, 0.72, 0.1, 0.1, "FFB0CC")
    socket(g, (0.42, 0.62, 0.28), 0.17, "Body", "FFFFFF", 0.3)
    g.mirror()
    cut(g, [0.28, -0.14, -0.5])


def candy_shrimp(g):
    x, y, z = g.centres()
    P, W, D = "FF6FA8", "FFFFFF", "FF2D6A"
    w = worm(g, [(0.62, 0.3), (0.3, 0.4), (-0.05, 0.42), (-0.4, 0.3), (-0.66, 0.06), (-0.78, -0.24), (-0.7, -0.5)], [0.24, 0.31, 0.33, 0.29, 0.23, 0.17, 0.12], 0.85)
    ns = (0.36, 0.52, 0.68, 0.84)
    k = np.zeros(g.shape, int)
    for c in ns:
        k += w.t > c
    # rings of candy cane: pink, white, pink, white, each with a darker front edge that laps over the next
    st = (w.t - 0.36) * w.L / 0.42
    lap = ((st * 2) % 1) < 1.1 * g.h / 0.21
    m = w.m | ((w.e < 1 + 0.9 * g.h / 0.26) & lap & (w.t > 0.36))
    for i in range(5):
        g.fill(m & (k == i), "Head" if i == 0 else f"Spine1_{i - 1}", W)
    pink = m & (st % 1 < 0.5)
    g.fill(pink, col=P)
    g.fill(pink & lap, col=D)
    # head plate: pink with a pale belly and one white band behind the cheeks
    h = m & (w.t < 0.36)
    g.fill(h, col=P)
    g.fill(h & (w.side < -0.62), col="FF8FBC")
    g.fill(h & (w.side > 0.5), col="FFD0E0")
    band = np.abs(y - 0.16 - 0.35 * (z - 0.4))
    g.fill(h & (band < 0.085), col=W)
    g.fill(h & (np.abs(band - 0.085) < 0.5 * g.h) & (y < 0.2 + 0.35 * (z - 0.4)), col=D)
    # horn, feelers like twisted candy
    rod(g, [(0, 0.6, 0.5), (0, 0.98, 0.66)], [0.08, 0.015], "Head_horn", D)
    streamer(g, [(0.1, 0.78, 0.42), (0.22, 1.02, 0.62), (0.32, 0.98, 0.94), (0.4, 0.66, 1.06), (0.44, 0.4, 0.98)], [0.05, 0.045, 0.045], "Head_antenna", [D, W] * 4)
    streamer(g, [(0.08, 0.8, 0.24), (0.16, 1.08, 0.2), (0.2, 1.22, 0.36)], [0.05, 0.045], "Head_antenna", [D, W, D])
    # small claws
    rod(g, [(0.2, 0.56, 0.14), (0.3, 0.8, 0.0), (0.28, 0.98, 0.04)], [0.06, 0.055, 0.07], "Head_claw", P)
    rod(g, [(0.24, 1.0, 0.08), (0.2, 1.16, 0.12)], [0.05, 0.02], "Head_claw", D)
    rod(g, [(0.32, 1.0, 0.02), (0.32, 1.16, 0.02)], [0.05, 0.02], "Head_claw", D)
    for i, yy in enumerate((0.36, 0.16, -0.04)):
        rod(g, [(0.16, yy, 0.16), (0.34, yy + 0.02, -0.04), (0.38, yy - 0.05, -0.36)], [0.06, 0.05, 0.045], f"Leg{i + 1}_0", P)
        g.fill(g.pick(f"^Leg{i + 1}_") & (z < -0.2), col=D)
    # little paddles under the tail
    for t0, q in ((1, (-0.3, 0.02)), (2, (-0.52, -0.14))):
        rod(g, [(0.12, q[0], q[1]), (0.17, q[0] + 0.1, q[1] - 0.16)], [0.05, 0.03], f"Spine1_{t0}", "FFC8DC")
    # tail fan
    for dx, c in ((0.0, W), (0.55, P), (1.0, W)):
        plate(g, (0.0 + dx * 0.05, -0.68, -0.46), (dx, 0.35, -1), (1, 0, dx), [(0, -0.05), (0.2, -0.12), (0.4, -0.1), (0.44, 0.0), (0.4, 0.1), (0.2, 0.12), (0, 0.05)], "Spine1_3_fin", [c], root=(-0.2, 0), rim=D, rays=0, thick=1.6)
    socket(g, (0.24, 0.62, 0.42), 0.17, "Head", P, 0.2)
    g.fill(g.pick("^Head$") & g.skin() & (np.abs(z - 0.16) < 0.6 * g.h) & (y > 0.68), col="8A1444", flat=True)
    g.mirror()
    limbs(g, {"Leg1": "Leg4", "Leg2": "Leg5", "Leg3": "Leg6"})


def banded_sea_snake(g):
    x, y, z = g.centres()
    pts = [(0.0, 0.84, 0.66), (0.0, 0.7, 0.46), (0.02, 0.54, 0.18), (0.2, 0.36, 0.02), (0.36, 0.1, 0.0), (0.2, -0.16, 0.0), (-0.1, -0.34, 0.0), (-0.32, -0.58, 0.0), (-0.2, -0.86, 0.02), (0.02, -1.02, 0.05), (0.05, -1.2, 0.08)]
    w = worm(g, pts, [0.18, 0.19, 0.21, 0.235, 0.25, 0.25, 0.24, 0.22, 0.18, 0.14, 0.12])
    seg = np.clip((w.t * 8).astype(int), 0, 7)
    m = w.m
    B, L, Y = "262A44", "E6F2FF", "FFE88A"
    for i in range(8):
        g.fill(m & (seg == i), "Head_neck" if i == 0 else f"Spine1_{i - 1}", L)
    n = 10
    bandk = (w.t * n) % 1
    lowz = np.interp(w.t, np.linspace(0, 1, len(w.p)), w.p[:, 2])
    under = m & (z < lowz - 0.11) & (w.t > 0.2)
    g.fill(m & (np.abs(bandk - 0.5) < 0.26), col=B)
    g.fill(m & (np.abs(bandk - 0.5) < 0.1) & (z > lowz + 0.1), col="3C4468")
    g.fill(under, col=Y)
    g.fill(under & (np.abs(bandk - 0.5) < 0.2), col="5A5E78")
    # a line of light scales on the back
    # tail like an oar
    fin(g, [(-1.06, 0.14), (-1.2, 0.36), (-1.52, 0.42), (-1.68, 0.1), (-1.54, -0.2), (-1.2, -0.16), (-1.06, 0.0)], "Spine1_6_fin", [L], x=0.05, root=(-1.0, 0.06), rays=0, thick=2.4)
    t = g.pick("^Spine1_6_fin")
    g.fill(t & (np.abs(y + 1.28) < 0.07), col=B)
    g.fill(t & (y < -1.5), col=B)
    # head
    e = (np.abs(x / 0.3) ** 2.3 + np.abs((y - 0.98) / 0.4) ** 2.3 + np.abs((z - 0.72) / 0.27) ** 2.3) <= 1
    g.fill(e, "Head", B, tone=0)
    g.fill(e & (z < 0.64), col=Y)
    g.fill(e & (y > 1.2), col=Y)
    g.fill(e & (np.abs(y - 0.72 - 0.3 * np.abs(x)) < 0.055) & (z > 0.62), col=Y)
    g.fill(e & g.skin() & (np.abs(z - 0.62) < 0.55 * g.h) & (y > 0.86), col="5A2A30", flat=True)
    for s in (1, -1):
        g.fill(e & (np.hypot(x - 0.09 * s, z - 0.78) < 0.6 * g.h) & (y > 1.2), col="5A2A30", flat=True)
    rod(g, [(0, 1.34, 0.62), (0, 1.52, 0.6)], 0.03, "Head_mouth", "F0486A")
    for s in (1, -1):
        rod(g, [(0, 1.52, 0.6), (0.08 * s, 1.62, 0.63)], 0.03, "Head_mouth", "F0486A")
    d = (np.abs(y - 1.0) ** 2.5 + np.abs(z - 0.78) ** 2.5) ** 0.4
    g.fill((d <= 0.18) & (np.abs(x) > 0.1) & (np.abs(x) < 0.29), "Head", B)


def moon_jelly(g):
    x, y, z = g.centres()
    r = np.hypot(x, y)
    zz = z - 0.12
    d = np.sqrt((r / 0.98) ** 2 + (np.maximum(zz, 0) / 0.8) ** 2 + (np.minimum(zz, 0) / 0.26) ** 2)
    a = np.arctan2(x, y)
    bell = (d <= 1) & ~((r < 0.74) & (zz < -0.06 + 0.2 * (0.74 - r)))
    g.fill(bell, "Head_bell", "C4DEFF", mat=2, flat=True)
    g.fill(bell & (zz > 0.62), col="E4F2FF")
    g.glass["Head"] = 35
    # everything you see through the bell
    # (in steps of two pixels: it is hidden behind the glass, and that saves many triangles)
    two_ = [(np.floor(q / 2) * 2 + 0.5) * g.h for q in (np.abs(idx(g)[0] - int(g.at(0, 0, 0)[0])), idx(g)[1] - int(g.at(0, 0, 0)[1]), idx(g)[2] - int(g.at(0, 0, 0.12)[2]))]
    core = np.sqrt((np.hypot(two_[0], two_[1]) / 0.8) ** 2 + (two_[2] / 0.62) ** 2) <= 1
    core &= zz > 0.0
    g.fill(core, "Head", "DCEBFF", mat=0, flat=True)
    g.fill(core & (zz < 0.12), col="B0C8F8")
    # its four moons: rings of violet
    moons = np.zeros(g.shape, bool)
    for i in range(4):
        b = math.pi / 4 + i * math.pi / 2
        cx, cy = 0.4 * math.sin(b), 0.4 * math.cos(b)
        n = np.array([cx, cy, 0.52])
        n /= np.linalg.norm(n)
        q = np.stack([x, y, zz], -1)
        s = q - n * (q @ n)[..., None]
        rr = np.linalg.norm(s, axis=-1)
        ok = (q @ n > 0) & core
        moons |= ok & (rr < 0.27)
        g.fill(ok & (rr < 0.27), col="F2D8FF")
        g.fill(ok & (rr < 0.27) & (rr > 0.13), col="B070F0")
    # bright hem, short fringe
    hem = (d > 0.93) & (d < 1.06) & (np.abs(zz + 0.02) < 0.07) & (r > 0.8)
    g.fill(hem, "Head", "FFFFFF", mat=0)
    g.fill(hem & (np.floor(a / (2 * math.pi) * 24) % 2 == 0), col="9AB8FF")
    for i in range(24):
        b = (i + 0.5) / 24 * 2 * math.pi
        if math.sin(b) < 0:
            continue
        h = 0.34 if i % 2 else 0.22
        q = np.array([0.88 * math.sin(b), 0.88 * math.cos(b)])
        rod(g, [(q[0], q[1], 0.06), (q[0] * 1.02, q[1] * 1.02, 0.06 - h)], 0.01, "Head_fringe", "E4F0FF" if i % 2 else "9AB8FF")
    # four long arms with a frill on both edges
    for i, b in enumerate((math.pi / 4, 3 * math.pi / 4)):
        q = np.array([math.sin(b), math.cos(b)])
        n_ = np.array([q[1], -q[0]])
        zs = np.arange(0.12, -1.02, -0.8 * g.h)
        for j, zz_ in enumerate(zs):
            t = j / len(zs)
            c = q * (0.24 + 0.2 * t + 0.07 * math.sin(t * 9))
            k = f"Arm{i + 1}_{min(int(t * 3), 2)}"
            rod(g, [(c[0], c[1], zz_), (c[0], c[1], zz_ - 0.01)], 0.075 - 0.03 * t, k, "F4F8FF", over=False)
            for s in (1, -1):
                w_ = (0.13 - 0.05 * t) if (j // 2 + (s > 0)) % 2 else 0.07
                e = c + n_ * s * w_
                rod(g, [(c[0], c[1], zz_), (e[0], e[1], zz_)], 0.03, k, "D4A8FF", over=False)
    # a sleepy sweet face
    fy = g.pick("^Head_bell") & (y > 0.4) & (np.abs(x) < 0.12) & ~np.roll(g.id > 0, -1, 1)
    g.fill(fy & (np.abs(z - 0.25 - 3 * x * x) < 0.62 * g.h), "Head", "5A5AA8", mat=0, flat=True)
    ck = g.pick("^Head_bell") & (y > 0.4) & (np.hypot(np.abs(x) - 0.47, z - 0.3) < 0.075) & g.skin()
    g.fill(ck, "Head", "FFB4DC", mat=0)
    g.mirror()
    limbs(g, {"Arm1": "Arm4", "Arm2": "Arm3"})


def balloon_octopus(g):
    x, y, z = g.centres()
    R1, P1 = "FF3E62", "FFA0B2"
    # the big balloon
    e = np.sqrt((x / 0.62) ** 2 + (y / 0.6) ** 2 + ((z - 0.62) / np.where(z > 0.62, 0.62, 0.7)) ** 2)
    m = e <= 1
    g.fill(m, "Head", R1)
    g.fill(m & (z < 0.2), col="D82A50")
    g.fill(m & (z > 1.0), col="FF5E7C")
    # knot, ribbon
    g.ball((0, 0, 1.28), (0.09, 0.09, 0.07), "Head_knot", "D82A50")
    turn(g, [(1.32, 0.07), (1.46, 0.18)], "Head_knot", ["FF3E62"])
    # arms: balloon sausages twisted together
    for i in range(8):
        a = (i + 0.5) * math.pi / 4
        if math.sin(a) < 0:
            continue
        q = np.array([math.sin(a), math.cos(a), 0])
        c = R1 if i % 2 else P1
        lift = 0.1 if i % 2 else 0.0
        p = [np.array([0, 0, -0.02]) + q * 0.3, q * 0.74 + [0, 0, -0.26 + lift], q * 1.12 + [0, 0, -0.16 + lift], q * 1.24 + [0, 0, 0.2 + lift]]
        for j in range(3):
            u, v = p[j], p[j + 1]
            L = np.linalg.norm(v - u)
            d = (v - u) / L
            w = np.stack([x, y, z], -1) - (u + v) / 2
            al = w @ d
            r = np.linalg.norm(w - al[..., None] * d, axis=-1)
            cj = c if j % 2 == 0 else (P1 if c == R1 else R1)
            rr = (0.17 - 0.012 * j) * np.sqrt(np.clip(1 - np.abs(al / (L / 2 + 0.01)) ** 2.4, 0, 1))
            k = (r <= rr) & (g.id == 0)
            g.fill(k, f"Arm{i + 1}_{min(j, 1)}", cj)
            rod(g, [v, v + d * 0.01], 0.055, f"Arm{i + 1}_{min(j, 1)}", "A01C44", over=False)
            # a shine on every sausage
            t = k & (j == 1) & ~np.roll(g.id > 0, -1, 2) & (np.abs(al + 0.04) < 0.08) & (r > rr - 1.6 * g.h)
            g.fill(t & (np.abs(w[..., 0] * d[1] - w[..., 1] * d[0]) < 0.6 * g.h), col=WHITE)
        g.ball(p[3] + [0, 0, 0.06], 0.05, f"Arm{i + 1}_1", mix(c, "801030", 0.4))
    grin(g, 0.2, 0.36, 0.14, 0.05)
    f = g.pick("^Head$") & g.skin() & (y > 0.2)
    g.fill(f & (np.hypot(np.abs(x) - 0.4, z - 0.38) < 0.085), col="FF92A8")
    g.mirror()
    limbs(g, {f"Arm{i}": f"Arm{9 - i}" for i in range(1, 5)})


def balloon_shine(g):
    """window light on the big balloon, on one side only"""
    x, y, z = g.centres()
    sk = g.pick("^Head$") & g.skin()
    d = np.hypot((np.arctan2(x, y) + 0.62) * 1.0, (z - 0.98) * 1.5)
    g.fill(sk & (d < 0.24) & (d > 0.0), col=WHITE, tone=0)
    d = np.hypot(np.arctan2(x, y) + 0.98, (z - 0.72) * 1.3)
    g.fill(sk & (d < 0.1), col=WHITE, tone=0)


def trilobite_pup(g):
    x, y, z = g.centres()
    A, C, K = "A8743E", "E8C48A", "5A3A24"
    # a body of plates with three lobes
    n = 6
    y0, y1 = 0.12, -0.98
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        t = (i + 0.5) / n
        w, h = 0.6 - 0.26 * t ** 1.6, 0.4 - 0.16 * t
        sel = (y <= a) & (y > b)
        f = (a - y) / (a - b)
        gr = 1 + 0.1 * (1 - f)  # each plate is a bit wider in front
        side = ((np.abs(x) / (w * gr)) ** 2.4 + (np.maximum(z - 0.02, 0) / (h * gr)) ** 2.4 <= 1) & (z > -0.1)
        ax = ((x / (0.22 * (1 - 0.3 * t))) ** 2 + ((z - 0.02) / ((h + 0.09) * gr)) ** 2 <= 1) & (z > 0)
        g.fill(sel & side, f"Spine1_{min(i, 4)}", A)
        g.fill(sel & side & (f < 0.34), col="7E522C")
        g.fill(sel & ax, f"Spine1_{min(i, 4)}", "C8924E")
        g.fill(sel & ax & (f < 0.34), col=A)
        g.fill(sel & side & (z < -0.0), col=C)
        # points at the sides
        rod(g, [(w * 0.92, (a + b) / 2, 0.0), (w + 0.12, b, -0.04)], [0.06, 0.02], f"Spine1_{min(i, 4)}", K)
    # wagging tail
    rod(g, smooth([(0, -0.94, 0.12), (0, -1.16, 0.26), (0, -1.24, 0.5), (0, -1.14, 0.72)], 4, False), [0.1] * 6 + [0.085] * 7, "Spine1_5", A)
    g.fill(g.pick("^Spine1_5") & (z > 0.52), col=C)
    for i, yy in enumerate((0.0, -0.34, -0.68)):
        k = f"Leg{i + 1}_0"
        q = 0.42 - 0.07 * i
        rod(g, [(q, yy, 0.0), (q + 0.03, yy, -0.26)], [0.11, 0.1], k, C)
        g.ball((q + 0.03, yy + 0.05, -0.3), (0.115, 0.15, 0.075), k, "FFF0D0")
    # head shield, round in front, with a dog's face
    e = (np.abs(x) / 0.58) ** 2.3 + ((y - 0.3) / 0.36) ** 2 + (np.abs(z - 0.34) / np.where(z > 0.34, 0.4, 0.44)) ** 2.3
    m = e <= 1
    g.fill(m, "Head", "C8924E", tone=0)
    g.fill(m & (z > 0.56) & (np.abs(x) > 0.12), col=A)
    g.fill(m & (np.abs(x) < 0.12) & (z > 0.3), col="FFE8C0")
    g.fill(m & (z < 0.16), col="FFE8C0")
    # muzzle, nose, tongue
    g.ball((0, 0.66, 0.16), (0.26, 0.2, 0.16), "Head", "FFF0D0")
    g.ball((0, 0.84, 0.25), (0.1, 0.07, 0.07), "Head_nose", "2A1E24")
    mu = g.pick("^Head$") & ~np.roll(g.id > 0, -1, 1) & (y > 0.6)
    g.fill(mu & (np.abs(z - 0.1 - 0.5 * np.abs(np.abs(x) - 0.09)) < 0.6 * g.h) & (np.abs(x) < 0.2), col="5A3A30", flat=True)
    g.box((-0.07, 0.72, -0.1), (0.07, 0.86, 0.07), "Head_mouth", "FF7A96")
    for q in ((0.16, 0.18), (0.2, 0.12)):
        pix(g, mu, 0, 2, q[0], q[1], 1, "C8924E")
    # the long cheek points of a trilobite hang down as ears
    rod(g, smooth([(0.44, 0.24, 0.64), (0.62, 0.24, 0.52), (0.7, 0.18, 0.24), (0.7, 0.08, -0.02)], 4, False), np.interp(np.arange(13), [0, 3, 8, 12], [0.1, 0.13, 0.15, 0.09]), "Head_ear", "7E4A28")
    g.fill(g.pick("^Head_ear") & (z < 0.1), col=K)
    # brows
    g.box((0.16, 0.48, 0.66), (0.34, 0.66, 0.72), "Head", "FFE8C0", over=False)
    # collar with a shell
    c = (np.abs(y - 0.1) < 0.055) & ((np.abs(x) / 0.6) ** 2.3 + (np.maximum(z, 0) / 0.5) ** 2.3 <= 1) & (z > -0.12)
    g.fill(c, "Head_collar", "E8343E", tone=0)
    g.ball((0, 0.5, -0.12), (0.085, 0.06, 0.085), "Head_collar", "FFD040")
    g.fill(g.pick("^Head$") & (z < -0.02) & (y > 0.2), "Head_collar", "E8343E")
    g.mirror()
    limbs(g, {"Leg1": "Leg4", "Leg2": "Leg5", "Leg3": "Leg6"})


TWEAKS = {
    "Pufferfish": {"blank": ("side", (-0.95, -1.62, -0.78), (0.95, 0.95, 1.0)), "paint": pufferfish, "eye": {"at": two(0.52, 0.44, 0.18, 0.21), "iris": "2FB4B0"}, "tones": CLEAN},
    "Porcupinefish": {"blank": ("side", (-0.9, -1.6, -0.75), (0.9, 1.05, 0.8)), "paint": porcupinefish, "eye": {"at": two(0.5, 0.55, 0.14, 0.22), "iris": "4A9AD0"}, "tones": CLEAN},
    "Sea Urchin Puff": {"blank": ("side", (-1.1, -1.4, -1.1), (1.1, 0.85, 1.1)), "paint": urchin_puff, "eye": {"at": two(0.46, 0.4, 0.08, 0.235), "iris": "F03CA8"}, "tones": CLEAN},
    "Meteor Puffer": {"blank": ("side", (-1.05, -1.9, -1.0), (1.05, 0.85, 1.12)), "paint": meteor_puffer, "eye": {"at": two(0.54, 0.46, 0.16, 0.22), "iris": "FFB020"}, "tones": CLEAN},
    "Penguin Puffer": {"blank": ("side", (-1.15, -1.42, -0.85), (1.15, 0.95, 1.05)), "paint": penguin_puffer, "eye": {"at": [((0.29, 0.6, 0.2), 0.19, (0, 1, 0)), ((-0.29, 0.6, 0.2), 0.19, (0, 1, 0))], "iris": "3BA7D8"}, "tones": CLEAN},
    "Battery Blowfish": {"blank": ("side", (-1.0, -1.9, -0.9), (1.0, 0.95, 0.9)), "paint": battery_blowfish, "eye": {"at": two(0.52, 0.46, 0.13, 0.22), "iris": "35B0F0"}, "tones": CLEAN},
    "Boxfish": {"blank": ("side", (-1.0, -1.65, -0.92), (1.0, 1.0, 1.0)), "paint": boxfish, "eye": {"at": two(0.57, 0.42, 0.14, 0.21), "iris": "3BA7E8"}, "tones": CLEAN},
    "Angelfish": {"res": 58, "blank": ("side", (-0.55, -1.42, -1.72), (0.55, 1.0, 1.76)), "paint": angelfish, "eye": {"at": two(0.21, 0.5, 0.07, 0.19), "iris": "E8442E"}, "tones": CLEAN},
    "Butterflyfish": {"res": 52, "blank": ("side", (-0.6, -1.38, -0.96), (0.6, 1.2, 1.1)), "paint": butterflyfish, "eye": {"at": two(0.22, 0.52, 0.03, 0.155), "iris": "C06A2A"}, "tones": CLEAN},
    "Quasar Angelfish": {"res": 58, "blank": ("side", (-0.55, -1.42, -1.7), (0.55, 0.85, 1.7)), "paint": quasar_angelfish, "eye": {"at": two(0.21, 0.46, 0.06, 0.165), "iris": "46C8FF"}, "tones": CLEAN},
    "Comet Minnow": {"res": 54, "blank": ("side", (-0.75, -2.3, -0.85), (0.75, 1.0, 1.0)), "paint": comet_minnow, "eye": {"at": two(0.36, 0.56, 0.05, 0.19), "iris": "3C8CFF", "white": "D4ECFF"}, "tones": CLEAN},
    "Solar Flare Fish": {"blank": ("side", (-1.0, -1.88, -1.0), (1.0, 0.9, 1.05)), "paint": solar_flare_fish, "eye": {"at": two(0.43, 0.46, 0.1, 0.2), "iris": "FF5A1E"}, "tones": CLEAN},
    "Mandarin Dragonet": {"blank": ("side", (-0.85, -1.52, -0.72), (0.85, 0.92, 1.2)), "paint": mandarin_dragonet, "eye": {"at": two(0.38, 0.5, 0.25, 0.165), "iris": "F0483A"}, "tones": CLEAN},
    "Lantern Ghostfish": {"blank": ("side", (-1.0, -1.72, -0.95), (1.0, 1.32, 1.22)), "paint": lantern_ghostfish, "eye": {"at": two(0.5, 0.42, 0.14, 0.21), "iris": "2CC878", "white": "F0FFF4"}, "tones": CLEAN},
    "Helmet Goldfish": {"blank": ("side", (-0.95, -1.64, -0.85), (0.95, 1.08, 1.08)), "paint": helmet_goldfish, "eye": {"at": two(0.47, 0.42, 0.06, 0.19), "iris": "3BA7E8"}, "tones": CLEAN},
    "Flounder": {"blank": ("top", (-0.85, -1.48, -0.2), (0.85, 0.98, 0.5)), "paint": flounder, "eye": {"at": [((-0.21, 0.5, 0.3), 0.165, (0, 0, 1)), ((0.2, 0.62, 0.3), 0.165, (0, 0, 1))], "iris": "F0A030", "bulge": 1}, "tones": CLEAN},
    "Seahorse": {"res": 54, "blank": ("side", (-0.62, -0.8, -1.36), (0.62, 0.95, 1.56)), "paint": seahorse, "eye": {"at": two(0.27, 0.1, 1.0, 0.18), "iris": "8A4A1E"}, "tones": CLEAN},
    "Leafy Seahorse": {"res": 56, "blank": ("side", (-0.75, -0.95, -1.62), (0.75, 0.95, 1.72)), "paint": leafy_seahorse, "eye": {"at": two(0.27, 0.1, 1.0, 0.19), "iris": "F0A020"}, "tones": CLEAN},
    "Starlight Seahorse": {"res": 56, "blank": ("side", (-0.62, -0.8, -1.36), (0.62, 0.95, 1.9)), "paint": starlight_seahorse, "eye": {"at": two(0.27, 0.1, 1.0, 0.19), "iris": "FFC83A"}, "tones": CLEAN},
    "Mismatched Seahorse": {"res": 54, "blank": ("side", (-0.72, -0.8, -1.36), (0.72, 0.95, 1.72)), "paint": mismatched_seahorse, "eye": {"at": [((0.27, 0.1, 1.0), 0.2, (1, 0, 0)), ((-0.27, 0.1, 1.0), 0.2, (-1, 0, 0))], "iris": ["FF60E0", "FF9A20"]}, "tones": CLEAN},
    "Starfish": {"blank": ("top", (-1.15, -1.18, -0.2), (1.15, 1.0, 0.6)), "paint": starfish, "eye": {"at": [((0.19, -0.02, 0.44), 0.165, (0, 0, 1)), ((-0.19, -0.02, 0.44), 0.165, (0, 0, 1))], "iris": "A0306A"}, "tones": CLEAN},
    "Cushion Star": {"blank": ("top", (-1.05, -1.08, -0.2), (1.05, 0.95, 0.75)), "paint": cushion_star, "eye": {"at": [((0.21, 0.1, 0.62), 0.165, (0, 0, 1)), ((-0.21, 0.1, 0.62), 0.165, (0, 0, 1))], "iris": "3BA070"}, "tones": CLEAN},
    "Lunar Star": {"blank": ("top", (-1.2, -1.38, -0.2), (1.2, 1.02, 0.6)), "paint": lunar_star, "eye": {"at": [((0.2, 0.02, 0.44), 0.165, (0, 0, 1)), ((-0.2, 0.02, 0.44), 0.165, (0, 0, 1))], "iris": "5A8AF0", "lid": (0.36, "C0C6DE")}, "tones": CLEAN},
    "Crab": {"blank": ("front", (-1.16, -0.66, -0.52), (1.16, 0.82, 0.88)), "paint": crab, "eye": {"at": eyes_front(0.22, 0.52, 0.62, 0.165), "iris": "FFC23A"}, "tones": CLEAN},
    "Hermit Crab": {"blank": ("front", (-1.16, -1.06, -0.52), (1.16, 0.82, 1.62)), "paint": hermit_crab, "eye": {"at": eyes_front(0.2, 0.52, 0.52, 0.165), "iris": "3CB4C8"}, "tones": CLEAN},
    "Satellite Crab": {"blank": ("front", (-1.5, -0.66, -0.52), (1.5, 0.82, 1.32)), "paint": satellite_crab, "eye": {"at": eyes_front(0.21, 0.54, 0.44, 0.17), "iris": "2E9CFF"}, "tones": CLEAN},
    "Vase Hermit": {"blank": ("front", (-1.16, -0.98, -0.52), (1.16, 0.82, 1.54)), "paint": vase_hermit, "eye": {"at": eyes_front(0.21, 0.56, 0.5, 0.17), "iris": "FFA83A"}, "tones": CLEAN},
    "Martian Crab": {"blank": ("front", (-1.16, -1.22, -0.52), (1.16, 0.82, 1.2)), "paint": martian_crab, "eye": {"at": eyes_front(0.27, 0.57, 0.66, 0.18), "iris": "6AD82E"}, "tones": CLEAN},
    "Eyeball Squid": {"blank": ("side", (-1.12, -1.75, -1.1), (1.12, 1.05, 1.1)), "paint": eyeball_squid, "last": squid_shine, "eye": False, "tones": CLEAN},
    "Sea Bunny": {"blank": ("side", (-0.75, -1.12, -0.2), (0.75, 0.98, 1.38)), "paint": sea_bunny, "eye": {"at": two(0.45, 0.62, 0.28, 0.17), "iris": "F0609C", "white": "FFB8D0"}, "tones": CLEAN},
    "Candy Shrimp": {"res": 50, "blank": ("side", (-0.62, -0.98, -0.95), (0.62, 1.3, 1.2)), "paint": candy_shrimp, "eye": {"at": two(0.27, 0.62, 0.42, 0.16), "iris": "5A2AC0"}, "tones": CLEAN},
    "Banded Sea Snake": {"res": 58, "blank": ("side", (-0.62, -1.7, -0.28), (0.62, 1.64, 1.02)), "paint": banded_sea_snake, "eye": {"at": two(0.31, 1.0, 0.78, 0.155), "iris": "FFB020"}, "tones": CLEAN},
    "Moon Jelly": {"blank": ("front", (-1.05, -1.05, -1.06), (1.05, 1.05, 0.96)), "paint": moon_jelly, "eye": {"at": eyes_front(0.25, 0.86, 0.42, 0.165), "iris": "6A7AF0"}, "tones": CLEAN},
    "Balloon Octopus": {"blank": ("front", (-1.36, -1.36, -0.46), (1.36, 1.36, 1.5)), "paint": balloon_octopus, "last": balloon_shine, "eye": {"at": eyes_front(0.24, 0.58, 0.62, 0.19), "iris": "5A2A8A"}, "tones": CLEAN},
    "Trilobite Pup": {"blank": ("side", (-0.88, -1.36, -0.4), (0.88, 0.95, 0.85)), "paint": trilobite_pup, "eye": {"at": eyes_front(0.27, 0.62, 0.45, 0.165), "iris": "8A5020"}, "tones": CLEAN},
}


def _eyes(e, more):
    def last(g):
        paint_eyes(g, e)
        if more:
            more(g)
    return last


for _t in TWEAKS.values():
    if _t.get("eye"):
        _t["last"] = _eyes(_t["eye"], _t.get("last"))
        _t["eye"] = False
