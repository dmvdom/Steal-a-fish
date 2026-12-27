"""Fish batch 5b: 15 fish of the Lost Dimension from Sunken City, Ghost Harbor, Thunder Reef and Dragon's Deep, up to
the Secret "Egg-Keeper Dragon". Uses the toolkit of fish_batch4.py and its rules: objects are
"<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine/Arm/Leg/Wing segments that the swim code bends.
  * "__tNN" = see-through SmoothPlastic, NN % transparent (ghosts, glass). Not the Glass material: Roblox hides glowing
    and see-through things behind Glass. The import script sets it; FishBuilder keeps it.

    python assets/blender/run_slot.py fish_batch5b.py export                      .glb (whole + split), .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch5b.py tiles [only=MosaicGoby,WispFry] [quick] [views=a+s+f+t+b]
    python assets/blender/fish_batch5b.py sheet                                   puts the tiles together (needs Pillow)
"""
import json
import math
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
from fish_batch4 import (BONE, INK, LOD, PREVIEW, SPACING, T, TAU, V, WHITE, Ball, Body, Fish, Geo, R, S, arg, band, body, both,  # noqa: E402
                         cone, crystal, curve, cut_geo, cuts_of, dome, dragon_head, ell, fan, few, fin, flat, frame, grid_faces, headmat, horn,
                         hump, hx, join, limb, loft, mix, patch, pincer, rad, ribbon, ridge, shade, side_fins, smooth, star, stalk_eyes, stats, tail_fan, tube, unit)

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB5B_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb5b"), "tiles")
NAME = "FishBatch5b"
RARITY = {}
ALL = {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


_eyes = fb.eyes


def eyes(*a, **k):
    """fb.eyes, but never so coarse that the white pokes through the iris (dragon_head uses it too)"""
    was, LOD[0] = LOD[0], max(LOD[0], 0.70)
    try:
        _eyes(*a, **k)
    finally:
        LOD[0] = was


fb.eyes = eyes


# ------------------------------------------------------------------------------- more shapes
def facet(g):
    """the same shape with a flat shade on every face (cut stone)"""
    p = g.v[g.f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    k = np.linalg.norm(n, axis=1) > 1e-9
    return flat(g.v, g.f[k], out=g.n[g.f[k]].sum(1))


def lathe(prof, seg=24, m=None, soft=42):
    """A turned shape round Z. prof = [(radius, z)] going UP along an outside (down along an inside);
    edges sharper than `soft` degrees stay crisp."""
    seg = max(5, seg)
    p = np.array(prof, float)
    d = np.diff(p, axis=0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    a = np.linspace(0, TAU, seg, endpoint=False)
    vs, ns, fs = [], [], []
    for i in range(len(d)):
        for e, j in ((i, i - 1), (i + 1, i + 1)):
            nn = n[i]
            if 0 <= j < len(d) and n[i] @ n[j] > math.cos(rad(soft)):
                nn = unit(n[i] + n[j])
            vs.append(np.stack([np.cos(a) * p[e][0], np.sin(a) * p[e][0], a * 0 + p[e][1]], 1))
            ns.append(np.stack([np.cos(a) * nn[0], np.sin(a) * nn[0], a * 0 + nn[1]], 1))
        fs.append(grid_faces(2, seg, True) + 2 * seg * i)
    g = Geo(np.concatenate(vs), np.concatenate(ns), np.concatenate(fs))
    return g if m is None else g.xf(m)


def box(x, y, z, m=None, taper=1.0):
    """a plain block round its middle; taper narrows the top"""
    v = [(sx * x / 2 * k, sy * y / 2 * k, h) for h, k in ((-z / 2, 1), (z / 2, taper)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2)]
    g = flat(v, f, centre=V(0, 0, 0))
    return g if m is None else g.xf(m)


def bar(p, q, r, r1=None, seg=4):
    """a straight stick with flat sides and closed ends"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    r1 = r if r1 is None else r1
    a = np.linspace(0, TAU, seg, endpoint=False) + math.pi / seg
    h = np.linalg.norm(q - p)
    v = [(math.cos(x) * k, math.sin(x) * k, z) for z, k in ((0, r), (h, r1)) for x in a]
    f = [t for i in range(seg) for t in ((i, (i + 1) % seg, seg + (i + 1) % seg), (i, seg + (i + 1) % seg, seg + i))]
    f += [(0, i + 1, i) for i in range(1, seg - 1)] + [(seg, seg + i, seg + i + 1) for i in range(1, seg - 1)]
    return flat(v, f, centre=V(0, 0, h / 2)).xf(frame(p, q - p))


def stick(path, r, seg=4, cap=False):
    """a tube with exactly `seg` sides (fb.tube never goes below 5)"""
    was, LOD[0] = LOD[0], 1.0
    try:
        return tube(np.asarray(path, float), r, seg, cap=cap)
    finally:
        LOD[0] = was


def ring(r, th, m=None, seg=26, n=7, squash=1.0):
    a = np.linspace(0, TAU, seg + 1)
    g = stick(np.stack([np.cos(a) * r, np.sin(a) * r * squash, a * 0], 1), th, n)
    return g if m is None else g.xf(m)


def line(pts, r=0.02, seg=5, cap=True):
    return tube(np.array(pts, float), r, seg, cap=cap)


def slab(pts, th, m=None, bevel=0.0):
    """a flat plate: outline in the XY plane (star-shaped round its middle), thickness th"""
    p = np.array(pts, float)
    c = p.mean(0)
    n = len(p)
    q = c + (p - c) * (1 - bevel)
    top, bot, mid = [[(x, y, z) for x, y in w] for w, z in ((q, th / 2), (q, -th / 2), (p, 0.0))]
    out = [flat(top + [(*c, th / 2)], [(i, (i + 1) % n, n) for i in range(n)], out=V(0, 0, 1)), flat(bot + [(*c, -th / 2)], [(i, (i + 1) % n, n) for i in range(n)], out=V(0, 0, -1))]
    for a, b in (((top, mid), (mid, bot)) if bevel else ((top, bot),)):
        out.append(flat(a + b, [t for i in range(n) for t in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))], centre=V(*c, 0)))
    g = join(*out)
    return g if m is None else g.xf(m)


def tile(q, n, h, inset=0.14):
    """a raised tile on four corners of a surface: a sloping edge and a flat top"""
    q = np.array(q, float)
    n = unit(np.asarray(n, float))
    c = q.mean(0)
    top = c + (q - c) * (1 - inset) + n * h
    v = np.concatenate([q - n * h * 0.6, top])
    f = [t for i in range(4) for t in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i))] + [(4, 5, 6), (4, 6, 7)]
    return flat(v, f, centre=c - n * 0.2)


def zigzag(n=3, amp=0.10, w=0.10, back=0.5, jog=0.06, taper=(1.0, 0.0), phase=1):
    """The two edges of a lightning bolt from u = 0 to u = 1, as lists of (u, v): long slanting strokes, each
    followed by a short jump back. taper = width at both ends (times w)."""
    L = (1 - jog * (n - 1)) / n
    mid, u = [], 0.0
    for i in range(n):
        mid += [(u, amp * phase), (u + L, -amp * phase)]
        u += L + jog
    mid[0], mid[-1] = (0.0, amp * phase * 0.5), (1.0, 0.0)
    mid = np.array(mid)
    k = w * (taper[0] + (taper[1] - taper[0]) * mid[:, 0] ** 1.5)[:, None] / 2
    s = np.array([[-back * phase, 1.0]]) * k
    return mid + s, mid - s


def bolt(p, q, w, nrm=(1, 0, 0), n=3, amp=0.10, th=0.35, **kw):
    """a solid lightning bolt from p to its point q, lying flat across nrm; w, amp = shares of its length"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    h = np.linalg.norm(q - p)
    d = (q - p) / h
    s = unit(np.cross(np.asarray(nrm, float), d))
    m = np.cross(d, s)
    A, B = zigzag(n, amp, w, **kw)
    P = lambda uv, z=0.0: p + d * (uv[0] * h) + s * (uv[1] * h) + m * z
    out = []
    for g in (1, -1):
        v = [P(a) for a in A] + [P(b) for b in B] + [P((a + b) / 2, g * np.linalg.norm(a - b) * h * th * 0.5) for a, b in zip(A, B)]
        k = len(A)
        f = [t for i in range(k - 1) for e in (0, k) for t in ((e + i, e + i + 1, 2 * k + i + 1), (e + i, 2 * k + i + 1, 2 * k + i))] + [(0, k, 2 * k)]
        out.append(flat(v, f, out=np.repeat((m * g)[None], len(f), 0)))
    return join(*out)


def bolt_on(f, at, name, rgb, mat="n", sub=3, own=None, rim=0.02, **kw):
    """A lightning bolt lying on a surface: at(u, v, lift) = the point; own(u) = the piece it belongs to there."""
    A, B = zigzag(**kw)
    rows = []
    for i in range(len(A) - 1):
        for x in np.linspace(0, 1, sub + 1)[:-1 if i < len(A) - 2 else None]:
            rows.append((A[i] + (A[i + 1] - A[i]) * x, B[i] + (B[i + 1] - B[i]) * x))
    G = []
    for a, b in rows:
        c = (a + b) / 2
        G.append([at(*(c + (a - c) * 1.12), -rim), at(*a, rim), at(*c, rim * 1.25), at(*b, rim), at(*(c + (b - c) * 1.12), -rim)])
    v = np.array(G)
    ns = []
    for i in range(len(rows)):
        c = (rows[i][0] + rows[i][1]) / 2
        ns.append(unit(at(*c, 0.3) - at(*c, 0.0)))
    fs = grid_faces(len(rows), 5, False)
    nn = np.repeat(np.array(ns)[:, None], 5, 1).reshape(-1, 3)
    names = [own((rows[i][0][0] + rows[i + 1][0][0]) / 2) if own else "" for i in range(len(rows) - 1)]
    for o in dict.fromkeys(names):
        sel = np.concatenate([fs[i * 8:(i + 1) * 8] for i in range(len(names)) if names[i] == o])
        f.add(o + name, Geo(v.reshape(-1, 3), nn, sel), rgb, mat)


def recut(f, start, height, piece, rgb, mat=""):
    """Gives the part of a skin where height(x, y, z) > 0 another colour, with a clean edge."""
    for nm in [n for n in f.parts if n.startswith(start)]:
        keep = []
        for g in f.parts[nm]:
            on, off = cut_geo(g, lambda x, y, z: height(x, y, z) + 1e-7)
            if len(off.f):
                keep.append(off)
            if len(on.f):
                f.add(piece, on, rgb, mat)
        if keep:
            f.parts[nm] = keep
        else:
            del f.parts[nm]


def remat(f, start, mat):
    """parts whose name starts like this get another material token (they had none)"""
    f.parts = {(nm + "__" + mat if nm.startswith(start) and not token(nm) else nm): g for nm, g in f.parts.items()}


def speck(p, n, r, sides=6, h=0.30):
    """a small round mark lying on a surface: a flat pyramid, one triangle per side"""
    v = [(math.cos(a) * r, math.sin(a) * r, -0.12 * r) for a in np.linspace(0, TAU, sides, endpoint=False)] + [(0, 0, r * h)]
    fs = [(i, (i + 1) % sides, sides) for i in range(sides)]
    return flat(v, fs, out=V(0, 0, 1)).xf(frame(p, n))


def anchor(f, name, rgb, p, mat=""):
    """The swim code hinges every fin part at the inner front of its own box. A crumb hidden inside the body,
    where the fin grows out, gives a part that starts further out the same hinge as the rest of the fin."""
    g = flat(fb.gem(1)[0] * 0.012, fb.gem(1)[1])
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"{name}_{tg}", g.xf(T(p[0] * s, p[1], p[2])), rgb, mat)


def pair(f, name, g, rgb, mat=""):
    """a right-hand part and its mirror image, one part each so they flap on their own"""
    f.add(name + "_R", g, rgb, mat), f.add(name + "_L", g.mirror(), rgb, mat)


def front(b, x, z, t1=0.45, grow=1.01):
    """the point on the front of a Body straight ahead of (x, z)"""
    best, dist = None, 9
    for t in np.linspace(0.002, t1, 60):
        w, hu, hd = b.get(b.prof, t)
        c = b.c(t)
        h = hu if z > c[2] else hd
        e = (x / max(w, 1e-3)) ** 2 + ((z - c[2]) / max(h, 1e-3)) ** 2
        if abs(e - 1) < dist:
            best, dist = V(x * grow, c[1] + 0.012, c[2] + (z - c[2]) * grow), abs(e - 1)
        if e < 1:
            break
    return best


def onball(b, x, z, grow=1.0):
    """the point of a Ball's front straight ahead of (x, z)"""
    k = b.k
    y = max(0.0, 1 - abs(x / b.r[0]) ** k - abs(z / b.r[2]) ** k) ** (1 / k) * b.r[1]
    return V(x, y, z) * grow


def smile(f, pt, x0, z0, up, r=0.022, rgb=(110, 30, 46), n=9, m=None):
    """a curved line for a mouth: pt(x, z) = the skin there"""
    g = line([pt(x, z0 + up * (x / x0) ** 2) for x in np.linspace(-x0, x0, n)], r, 5)
    f.add("Mouth", g if m is None else g.xf(m), rgb)


def blush(f, b, t, deg, rgb, size=(0.085, 0.06)):
    f.add("Mouth_blush", both(ell((0, 0, 0), (*size, 0.018), 10, 5).xf(frame(b.pt(t, deg, 1.0), b.nrm(t, deg)))), rgb)


def flame(pts, r, seg=7, n=9, fat=0.30, foot=0.55):
    """a tongue of fire along a path: fat near its foot, pointed at the end"""
    t = np.linspace(0, 1, n)
    rr = r * np.where(t < fat, foot + (1 - foot) * np.sin(t / fat * math.pi / 2), np.maximum(1 - (t - fat) / (1 - fat), 0) ** 0.85)
    rr[-1] = 0.003
    return tube(curve(pts, n), rr, seg)


def rag(root, a, b, angs, lens, width=0.12, tear=0.30, seed=1, bend=(0, 0, 0), split=None, th=0.02, vs=4, curl=0.10):
    """torn cloth: a fan whose rays are long and short by turns, cut deep between them"""
    r = random.Random(seed)
    A, L = [], []
    for i, (g, l_) in enumerate(zip(angs, lens)):
        A.append(g), L.append(l_ * r.uniform(0.94, 1.06))
        if i < len(angs) - 1:
            A.append(g + (angs[i + 1] - g) * r.uniform(0.38, 0.62)), L.append((l_ + lens[i + 1]) / 2 * (1 - tear * r.uniform(0.6, 1.25)))
    return fan(root, a, b, A, L, width=width, bend=bend, curl=curl, notch=0.80, vs=vs, th=th, split=split)


# ------------------------------------------------------------------------------- Common
def tilefan(add, root, a, b, angs, radii, cols, th=0.035, gap=0.10):
    """A fin laid out of tiles: cell (i, j) lies between two rays and two radii. add(colour, geo)"""
    root, a, b = (np.asarray(q, float) for q in (root, a, b))
    n = unit(np.cross(a, b))
    P = lambda g, r: root + (a * math.cos(rad(g)) + b * math.sin(rad(g))) * r
    for i in range(len(angs) - 1):
        for j in range(len(radii) - 1):
            bulge = 0.05 * radii[-1] if j == len(radii) - 2 else 0
            q = np.array([P(angs[i], radii[j]), P(angs[i + 1], radii[j]), P(angs[i + 1], radii[j + 1]), P((angs[i] + angs[i + 1]) / 2, radii[j + 1] + bulge), P(angs[i], radii[j + 1])])
            c = q.mean(0)
            q = c + (q - c) * (1 - gap)
            m = len(q)
            v = np.concatenate([c + (q - c) * 0.90 + n * th, c + (q - c) * 0.90 - n * th, q])
            f = [(0, k, k + 1) for k in range(1, m - 1)] + [(m, m + k, m + k + 1) for k in range(1, m - 1)]
            f += [t for k in range(m) for e in (0, m) for t in ((e + k, e + (k + 1) % m, 2 * m + (k + 1) % m), (e + k, 2 * m + (k + 1) % m, 2 * m + k))]
            add(cols(i, j), flat(v, f, centre=c))


@fish("Mosaic Goby", "Common", cam=-58, tilt=14, lod=0.95)
def mosaic(f):
    teal, aqua, gold, cream, coral, grout = (0, 128, 146), (52, 206, 200), (255, 186, 28), (255, 246, 222), (240, 84, 60), (16, 58, 78)
    b = Body([(0, 0.98, -0.08), (0, 0.45, -0.02), (0, -0.25, 0.02), (0, -0.98, 0.06)], [(0, 0.34, 0.24, 0.24), (0.13, 0.46, 0.42, 0.34), (0.32, 0.47, 0.48, 0.40), (0.60, 0.32, 0.36, 0.31), (0.85, 0.16, 0.21, 0.19), (1, 0.11, 0.16, 0.15)], nose=0.13)
    cuts = [0, 0.62, 0.745, 0.87, 1.0]
    body(f, b, cuts, lambda k: aqua if k == 0 else grout, cream, first="Head", rings=3, nb=14, nl=7, poke=0.0, rings0=12, low=208)
    f.parts = {(nm.replace("%02X%02X%02X" % cream, "%02X%02X%02X" % grout) if nm.startswith("Spine") else nm): g for nm, g in f.parts.items()}
    y0 = b.c(0.255)[1]
    recut(f, "Head", lambda x, y, z: y0 - y, "Head_grout", grout)
    # tiles laid ring by ring: sea above, a golden wave, a shell-white belly
    N, M = 16, 8
    ts = np.linspace(0.262, 0.985, M + 1)
    for i in range(M):
        wave = 2.2 + 1.35 * math.sin(i * 1.18 + 0.5)
        for j in range(N):
            dg = 90 + (j + 0.5) * 360 / N
            k = min(j + 0.5, N - j - 0.5)  # rows from the back down
            d = k - 0.5 - wave
            col = gold if abs(d) <= 0.62 else (coral if (i + int(k)) % 3 == 0 and d > 0 and k < 5 else cream) if d > 0 else (teal, aqua)[(i + int(k)) % 2]
            t0, t1, a0, a1 = ts[i] + 0.004, ts[i + 1] - 0.004, dg - 180 / N + 1.6, dg + 180 / N - 1.6
            q = [b.pt(t0, a0), b.pt(t0, a1), b.pt(t1, a1), b.pt(t1, a0)]
            tm = (t0 + t1) / 2
            f.add(f"{b.names[b.seg(cuts, tm)]}_tile", tile(q, b.nrm(tm, dg), 0.028), col)
    pal = (teal, gold, cream, coral)
    # fins like fans of a Roman floor
    e = b.c(0.97)
    f.add("Spine1_2_grout", fan(e, V(0, -1, 0), V(0, 0, 1), np.linspace(-58, 58, 7), [0.80] * 7, width=0.10, notch=1.0, th=0.02), grout)
    tilefan(lambda c, g: f.add("Spine1_2_tile", g, c), e + V(0, 0.03, 0), V(0, -1, 0), V(0, 0, 1), np.linspace(-60, 60, 7), [0.20, 0.40, 0.58, 0.74, 0.88], lambda i, j: (teal, aqua, gold, coral)[j] if j != 1 else (cream, aqua)[i % 2])
    p = b.pt(0.44, 90, 0.80)
    f.add("Head_fin", fan(p, V(0, -1, 0), V(0, 0, 1), np.linspace(20, 112, 6), [0.66, 0.70, 0.72, 0.70, 0.64, 0.56], width=0.12, notch=1.0, th=0.02), grout)
    tilefan(lambda c, g: f.add("Head_tile", g, c), p, V(0, -1, 0), V(0, 0, 1), np.linspace(18, 114, 6), [0.17, 0.36, 0.54, 0.70], lambda i, j: (teal, gold, coral)[j])
    p = b.pt(0.36, -18, 0.90)
    A, B = unit(V(0.86, -0.42, 0.10)), unit(V(-0.30, -0.70, -0.62))
    fin_ = {}
    tilefan(lambda c, g: fin_.setdefault(c, []).append(g), p, A, B, np.linspace(-34, 56, 5), [0.08, 0.27, 0.44, 0.60], lambda i, j: (aqua, cream, gold)[j])
    for c, g in fin_.items():
        pair(f, "Fin_pectoral", join(*g), c)
    pair(f, "Fin_pectoral", fan(p, A, B, np.linspace(-32, 54, 5), [0.54] * 5, width=0.05, notch=1.0, th=0.02), grout)
    # a goby's face: eyes on top, a wide mouth, chubby cheeks
    eyes(f, b.pt(0.155, 46, 0.90), (0.62, 0.62, 0.42), 0.215, iris=(255, 132, 26), lid=0.10, tilt=-6, lid_rgb=teal, look=(0.02, 0.0), pupil=33)
    f.add("Lips", line([front(b, x, -0.10 + 0.24 * abs(x) ** 1.6) for x in np.linspace(-0.27, 0.27, 11)], 0.040, 6), coral)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.075, 0.055, 0.018), 10, 5).xf(frame(b.pt(0.15, -10, 1.0), b.nrm(0.15, -10)))), (255, 150, 130))
    # one tile has worked loose: it wears it for a hat
    n = b.nrm(0.10, 90)
    f.add("Head_tile", tile(np.array([b.pt(0.115, 90, 1.03) + V(x, y, 0.03) for x, y in ((-0.10, -0.10), (0.10, -0.10), (0.10, 0.10), (-0.10, 0.10))]), n, 0.06, 0.08), gold)


@fish("Wisp Fry", "Common", cam=-56, tilt=10, lod=0.95)
def wisp(f):
    pale, deep, green, lime, haze = (222, 255, 236), (12, 74, 62), (18, 226, 104), (176, 255, 40), (60, 224, 150)
    b = Body([(0, 0.62, -0.06), (0, 0.10, -0.04), (0, -0.42, 0.06), (0, -0.80, 0.26)], [(0, 0.40, 0.38, 0.38), (0.22, 0.54, 0.53, 0.50), (0.52, 0.50, 0.50, 0.46), (0.80, 0.30, 0.31, 0.28), (1, 0.14, 0.15, 0.14)], nose=0.30)
    cuts = [0, 0.66, 1.0]
    body(f, b, cuts, lambda k: pale if k == 0 else (150, 250, 196), first="Head", rings=4, nb=18, nl=0, poke=0.0, rings0=12)
    # the tail is a flame that never sits still: haze outside, green fire, a hot lime heart
    e = b.c(0.90)
    P = [e + V(0, 0.16, -0.02), e + V(0, -0.34, 0.04), e + V(0, -0.78, 0.30), e + V(0, -1.05, 0.78), e + V(0, -0.98, 1.24)]
    c = curve(P, 25)
    rr = lambda k: k * np.interp(np.linspace(0, 1, 25), [0, 0.12, 0.34, 0.62, 0.85, 1], [0.24, 0.33, 0.36, 0.22, 0.09, 0.005])
    for lay, col, mt, nm, k0 in ((1.42, haze, "t55", "haze", 0), (1.0, green, "n", "glow", 0)):
        r_ = rr(lay)
        for s in range(3):
            i0, i1 = s * 8, s * 8 + 8
            f.add(f"Spine1_{s + 1}_{nm}", tube(c[i0:i1 + 1], r_[i0:i1 + 1], 9, cap=s == 0), col, mt)
    # tongues that lick away from it
    for s, (i, d, ln, r, side) in enumerate(((5, (0, -0.55, -0.62), 0.66, 0.15, 0), (9, (0, -1, -0.10), 0.74, 0.16, 0), (13, (0, -0.95, 0.55), 0.62, 0.13, 0), (6, (0.62, -0.62, 0.20), 0.58, 0.12, 1), (6, (-0.62, -0.62, 0.20), 0.58, 0.12, 1), (4, (0, -0.10, 1), 0.60, 0.13, 0))):
        d = unit(V(*d))
        p = c[i]
        up = V(0, 0, 0.26)
        g = flame([p, p + d * ln * 0.50 - up * 0.25, p + d * ln * 0.82 + up * 0.35, p + d * ln + up * 1.25], r, 7, 9)
        f.add(f"Spine1_{min(3, i // 8 + 1)}_glow", g, green, "n")
        f.add(f"Spine1_{min(3, i // 8 + 1)}_heart", g.xf(T(*p) @ S(1.09, 0.70, 0.70) @ T(*-p)), lime, "n")
    f.add("Spine1_1_heart", tube(c[4:9], rr(1.03)[4:9] * [0.3, 0.8, 1.0, 0.8, 0.2], 8), lime, "n")
    f.add("Spine1_2_heart", tube(c[8:17], rr(1.04)[8:17] * np.array([0.2, 0.7, 0.92, 1, 1, 1, 0.9, 0.7, 0.2]), 8), lime, "n")
    # a quiff of fire
    top = b.pt(0.30, 90, 0.86)
    for x, y, h, k, r in ((0, 0.0, 0.64, 1.0, 0.17), (0.17, -0.04, 0.42, 0.7, 0.12), (-0.17, -0.04, 0.42, 0.7, 0.12)):
        p = top + V(x, y, -0.06)
        f.add("CrestGlow", flame([p, p + V(x * 0.5, 0.10 * k, h * 0.42), p + V(x * 0.7, -0.04, h * 0.78), p + V(x * 0.9, -0.24 * k, h * 1.12)], r, 8, 10, 0.34, 0.7), green, "n")
    f.add("CrestHeart", flame([top + V(0, 0.055, 0.0), top + V(0, 0.150, 0.24), top + V(0, 0.05, 0.42), top + V(0, -0.08, 0.56)], 0.105, 7, 9, 0.34, 0.7), lime, "n")
    # little flames for fins
    p = b.pt(0.46, -14, 0.88)
    g = join(*[flame([p + V(0, 0.10 - 0.09 * i, 0), p + V(0.20, 0.06 - 0.16 * i, -0.06 - 0.04 * i), p + V(0.38, -0.12 - 0.16 * i, -0.04 - 0.05 * i), p + V(0.52 - 0.10 * i, -0.34 - 0.10 * i, 0.10 - 0.08 * i)], 0.105, 7, 8) for i in range(2)])
    pair(f, "Fin_pectoral", g, green, "n")
    # huge dark eyes: it is lost, and glad you found it
    eyes(f, b.pt(0.27, 13, 0.92), (0.66, 0.74, 0.12), 0.245, iris=(20, 190, 110), white=WHITE, lid=0.04, tilt=-12, lid_rgb=pale, look=(0.0, 0.02), pupil=42, iris_deg=58, pupil_rgb=deep)
    f.add("Mouth", ell((0, 0, 0), (0.070, 0.055, 0.03), 10, 6).xf(frame(front(b, 0, -0.17), (0, 1, -0.12))), deep)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.085, 0.055, 0.018), 10, 5).xf(frame(b.pt(0.24, -20, 1.0), b.nrm(0.24, -20)))), (110, 236, 176))
    # two sparks have hopped off
    for x, y, z, r in ((0.16, -1.62, 1.02, 0.075), (-0.10, -1.42, 1.44, 0.055)):
        f.add("Spine1_3_glow", flame([(x, y, z - r), (x, y, z + r * 0.4), (x, y - r * 0.3, z + r * 1.4), (x, y + r * 0.5, z + r * 2.8)], r, 6, 7, 0.4, 0.4), green, "n")


@fish("Spark Sardine", "Common", cam=-62, tilt=12, lod=0.95)
def spark(f):
    navy, silver, yellow, blue, deep = (44, 66, 186), (206, 226, 255), (255, 200, 0), (40, 160, 255), (24, 32, 104)
    b = Body([(0, 1.12, -0.02), (0, 0.5, 0.02), (0, -0.2, 0.02), (0, -0.98, 0.0)], [(0, 0.17, 0.17, 0.18), (0.14, 0.29, 0.33, 0.32), (0.38, 0.32, 0.43, 0.42), (0.68, 0.20, 0.27, 0.26), (0.9, 0.09, 0.13, 0.13), (1, 0.07, 0.11, 0.11)], nose=0.13)
    cuts = [0, 0.56, 0.71, 0.86, 1.0]
    body(f, b, cuts, lambda k: mix(navy, deep, k / 6), silver, first="Head", rings=3, nb=13, nl=8, poke=0.0, rings0=12, low=196)
    # THE bolt, from cheek to tail
    for s in (1, -1):
        at = lambda u, v, l, s=s: b.pt(0.27 + 0.72 * u, (10 + v) if s > 0 else 180 - (10 + v), 1.0 + l)
        bolt_on(f, at, "_bolt", yellow, n=4, amp=15, w=27, back=0.0008, jog=0.05, taper=(1.15, 0.25), own=lambda u: b.names[b.seg(cuts, 0.27 + 0.72 * u)], sub=2, rim=0.035)
    # the tail: two bolts, struck out of the sky
    e = b.c(0.985)
    for z in (1, -1):
        q = e + V(0, -0.98, 0.72 * z)
        f.add("Spine1_2_bolt", bolt(e + V(0, 0.06, 0.02 * z), q, 0.30, (z, 0, 0), n=2, amp=0.13, th=0.42, jog=0.10), yellow, "n")
        f.add("Spine1_2_blue", bolt(e + V(0, 0.02, -0.04 * z), e + V(0, -0.66, 0.24 * z), 0.26, (z, 0, 0), n=2, amp=0.12, th=0.36, jog=0.10), blue, "n")
    # everything stands on end
    for i, (t, h, ln) in enumerate(((0.20, 0.34, 0.30), (0.29, 0.50, 0.32), (0.39, 0.62, 0.36), (0.50, 0.48, 0.42), (0.60, 0.32, 0.40))):
        p = b.pt(t, 90, 0.90)
        n = unit(b.nrm(t, 90) + V(0, -0.10 - 0.22 * i, 0))
        nm = b.names[b.seg(cuts, t)]
        f.add(f"{nm}_spike", bolt(p, p + n * (h + 0.05), 0.40, (1, 0, 0), n=2, amp=0.13, th=0.5, jog=0.10), deep if i % 2 else (70, 110, 240))
    for t, h in ((0.52, 0.34), (0.66, 0.24)):
        p = b.pt(t, -90, 0.90)
        f.add(f"{b.names[b.seg(cuts, t)]}_spike", bolt(p, p + unit(V(0, -0.75, -1)) * h, 0.42, (1, 0, 0), n=2, amp=0.13, th=0.5, jog=0.10), deep)
    p = b.pt(0.40, -22, 0.86)
    g = join(*[bolt(p + V(0, -0.05 * i, 0), p + d, 0.24, (0.25, 0.3, 1), n=2, amp=0.12, th=0.4, jog=0.1) for i, d in enumerate((V(0.52, -0.16, -0.10), V(0.44, -0.42, -0.18), V(0.26, -0.56, -0.24)))])
    pair(f, "Fin_pectoral", g, (70, 110, 240))
    # wide awake, with a buzzing grin
    eyes(f, b.pt(0.185, 16, 0.88), (0.88, 0.46, 0.14), 0.205, iris=yellow, lid=0.0, tilt=0, lid_rgb=navy, look=(0.04, 0.0), pupil=22, iris_deg=44)
    pts = [front(b, x, -0.075 + 0.028 * (-1) ** i + 0.35 * abs(x) ** 1.5, grow=1.015) for i, x in enumerate(np.linspace(-0.17, 0.17, 9))]
    f.add("Mouth", stick(pts, 0.022, 5, cap=True), deep)
    blush(f, b, 0.17, -26, (255, 150, 170), (0.065, 0.045))
    f.add("Spine1_2_blue", join(*[star(e + V(x, y, z), r, (1, 0.2, 0.1), points=4, inner=0.28, thick=0.3) for x, y, z, r in ((0.12, -1.05, 0.06, 0.13), (-0.14, -0.62, 0.62, 0.10), (0.10, -0.80, -0.62, 0.09))]), blue, "n")




# ------------------------------------------------------------------------------- Uncommon
def stroke(at, path, w, lift=0.014, step=0.10):
    """A painted line on a surface. path = points (u, v), w = its half width (one number or one per point);
    at(u, v, lift) = the point of the surface there."""
    p = np.array(path, float)
    w = np.broadcast_to(np.asarray(w, float), (len(p),))
    q, r = [p[0]], [w[0]]
    for i in range(len(p) - 1):
        n = max(1, int(math.ceil(np.linalg.norm(p[i + 1] - p[i]) / step)))
        for k in range(1, n + 1):
            q.append(p[i] + (p[i + 1] - p[i]) * k / n), r.append(w[i] + (w[i + 1] - w[i]) * k / n)
    q, r = np.array(q), np.array(r)
    d = np.gradient(q, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    s = np.stack([-d[:, 1], d[:, 0]], 1) * r[:, None]
    v = np.array([[at(*(a + b), lift), at(*a, lift * 1.15), at(*(a - b), lift)] for a, b in zip(q, s)])
    n = np.array([[unit(at(*a, 0.3) - at(*a, 0.0))] * 3 for a in q])
    return Geo(v.reshape(-1, 3), n.reshape(-1, 3), grid_faces(len(q), 3, False))


def turned(prof, m=None):
    """the outside of a lathe as at(angle in degrees, z, lift)"""
    p = np.array(prof, float)

    def at(a, z, lift=0.0):
        r = np.interp(z, p[:, 1], p[:, 0])
        s = (np.interp(z + 0.02, p[:, 1], p[:, 0]) - np.interp(z - 0.02, p[:, 1], p[:, 0])) / 0.04
        k = lift / math.hypot(1, s)
        q = V(math.cos(rad(a)) * (r + k), math.sin(rad(a)) * (r + k), z - s * k)
        return q if m is None else m[:3, :3] @ q + m[:3, 3]
    return at


@fish("Vase Hermit", "Uncommon", view="front", cam=-40, tilt=12, lod=0.75)
def vase(f):
    clay, black, cream, gold = (226, 108, 46), (38, 32, 46), (255, 226, 170), (255, 196, 36)
    blue, light, dark = (44, 150, 226), (150, 226, 255), (22, 84, 160)
    # the amphora: its mouth looks forward and down, its pointed foot sticks up behind
    prof = [(0.17, 0.02), (0.20, 0.10), (0.13, 0.18), (0.22, 0.30), (0.43, 0.54), (0.62, 0.84), (0.69, 1.12), (0.64, 1.38), (0.47, 1.58), (0.385, 1.70), (0.385, 1.86), (0.47, 1.93)]
    M = T(0, -1.18, 1.34) @ R("x", -124)
    f.add("Head", lathe([(0, 0.0)] + prof + [(0.55, 1.97), (0.55, 2.06), (0.44, 2.06), (0.34, 1.86)], 26, M, soft=50), clay)
    at = turned(prof, M)
    au = lambda u, z, l=0.0: at(u * 87, z, l)  # u = the way round in units of length, at the belly
    ring_ = lambda z0, z1, n=3: lathe([(float(np.interp(z, [q[1] for q in prof], [q[0] for q in prof])) + (0.012 if 0 < i < n + 1 else -0.01), z) for i, z in enumerate([z0] + list(np.linspace(z0, z1, n)) + [z1])], 24, M, soft=80)
    f.add("Head_paint", join(ring_(0.0, 0.17, 2), ring_(0.30, 0.52), ring_(0.70, 0.745, 2), ring_(1.27, 1.315, 2), ring_(1.71, 1.85, 2)), black)
    f.add("Head_cream", join(ring_(0.565, 0.60, 2), ring_(1.60, 1.635, 2)), cream)
    # rays at the foot, a Greek key on the shoulder, dolphins and waves round the belly
    keys = []
    for i in range(11):
        s = 360 / 11
        a = i * s
        box_ = lambda a0, a1, z0, z1: Geo(np.array([at(a0, z0, 0.014), at(a1, z0, 0.014), at(a1, z1, 0.014), at(a0, z1, 0.014)]), np.repeat(unit(at((a0 + a1) / 2, (z0 + z1) / 2, 0.3) - at((a0 + a1) / 2, (z0 + z1) / 2, 0))[None], 4, 0), [(0, 1, 2), (0, 2, 3)])
        z = lambda k: 1.36 + 0.034 * k
        for a0, a1, z0, z1 in ((0.0, 0.16, 0, 5), (0.16, 0.86, 4, 5), (0.70, 0.86, 1, 4), (0.32, 0.70, 1, 2.1), (0.86, 1.0, 0, 1), (0.16, 0.0, 0, 0)):
            if a0 < a1:
                keys.append(box_(a + a0 * s, a + a1 * s, z(z0), z(z1)))
    f.add("Head_paint", join(*keys), black)
    dol = []
    for a in np.arange(4) * 90 + 45:  # a leaping dolphin on every side
        c = lambda u, v: (a / 87 + u, 1.0 + v)
        dol.append(stroke(au, [c(-0.46, 0.0), c(-0.38, 0.04), c(-0.32, 0.075), c(-0.22, 0.115), c(-0.08, 0.13), c(0.08, 0.10), c(0.22, 0.02), c(0.31, -0.08)], [0.012, 0.022, 0.062, 0.088, 0.100, 0.088, 0.055, 0.026], step=0.2))
        for q in ((0.33, -0.22), (0.46, -0.12)):
            dol.append(stroke(au, [c(0.30, -0.075), c((q[0] + 0.32) / 2, (q[1] - 0.08) / 2 - 0.02), c(*q)], [0.024, 0.036, 0.002], step=0.3))
        dol.append(stroke(au, [c(-0.03, 0.20), c(0.05, 0.26), c(0.14, 0.27)], [0.070, 0.040, 0.002], step=0.3))
        dol.append(stroke(au, [c(-0.14, 0.05), c(-0.09, -0.06), c(-0.01, -0.14)], [0.050, 0.036, 0.002], step=0.3))
    f.add("Head_paint", join(*dol), black)
    f.add("Head_cream", join(*[speck(at(a - 26, 1.125, 0.012), at(a - 26, 1.125, 0.3) - at(a - 26, 1.125), 0.026, 5) for a in np.arange(4) * 90 + 45]), cream)
    wav = []
    for i in range(12):
        a = i * 30 / 87
        wav.append(stroke(au, [(a, 0.775), (a + 0.12, 0.835), (a + 0.21, 0.845), (a + 0.25, 0.805), (a + 0.20, 0.79)], [0.014, 0.024, 0.020, 0.013, 0.003], step=0.5))
    f.add("Head_paint", join(*wav), black)
    # it fell once: mended with gold
    for pts in ([(-10, 1.55), (-4, 1.36), (-12, 1.20), (0, 1.02), (-8, 0.86), (2, 0.66), (-6, 0.50)], [(0, 1.02), (14, 0.94), (20, 0.80)], [(-12, 1.20), (-24, 1.12), (-30, 1.18)]):
        for a_ in (0, 180):
            f.add("Head_gold", line([at(a + a_, z, 0.006) for a, z in pts], 0.020, 4), gold)
    # two handles
    for s in (1, -1):
        h = curve([(0.36 * s, 0, 1.80), (0.62 * s, 0, 1.90), (0.86 * s, 0, 1.72), (0.86 * s, 0, 1.44), (0.60 * s, 0, 1.26)], 11)
        f.add("Head_paint", tube(h, 0.062, 7, side=(0, 1, 0)).xf(M), black)
    # who lives there: a small crab who is terribly pleased with it
    b = Ball((0.50, 0.40, 0.40), 2.4)
    o = V(0, 0.62, 0.16)
    B = T(*o)
    top, low = cut_geo(b.geo(20, 13), lambda x, y, z: z + 0.10)
    f.add("Head_crab", top.xf(B), blue), f.add("Head_belly", low.xf(B), light)
    stalk_eyes(f, (0.17, 0.80, 0.42), V(0.255, 0.94, 0.80), 0.235, (255, 176, 30), blue, r=0.062, lid=0.06, tilt=-10, look=(-0.02, 0.02), pupil=33)
    f.parts["Head_crab__c%02X%02X%02X" % blue] += f.parts.pop("Head__c%02X%02X%02X" % blue)
    pt = lambda x, z: onball(b, x, z, 1.02) + o
    f.add("Mouth", ell((0, 0, 0), (0.155, 0.100, 0.03), 12, 6).xf(frame(pt(0, -0.02), (0, 1, 0.05))), (96, 24, 48))
    f.add("Teeth", join(*[box(0.075, 0.03, 0.065, T(*(pt(x, 0.04) + V(0, 0.022, 0)))) for x in (-0.043, 0.043)]), WHITE)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.075, 0.055, 0.015), 8, 5).xf(frame(pt(0.30, 0.04), (0.62, 0.78, 0.05)))), (255, 150, 176))
    f.add("Horns", both(ribbon([(0.09, 0.94, 0.42), (0.10, 1.16, 0.62), (0.26, 1.34, 0.66), (0.44, 1.36, 0.50)], 0.024, 7, 5)), dark)
    # legs and claws: one of them is far too big
    for s in (1, -1):
        for k in range(3):
            d = unit(V(s, (0.55, -0.02, -0.62)[k], 0))
            hip = V(0.36 * s, (0.70, 0.56, 0.42)[k], 0.02)
            limb(f, f"Leg{k + 1 + (0 if s > 0 else 3)}", [hip, hip + d * 0.52 + V(0, 0, 0.20), hip + d * 0.90 + V(0, 0, -0.50)], [0.095, 0.080, 0.012], [blue, light], seg=7, per=3)
        size = 1.02 if s < 0 else 0.62
        sh, el, w = V(0.36 * s, 0.80, 0.0), V(0.84 * s, 1.00, -0.14), V(0.94 * s, 1.18, 0.0)
        f.add("Claw", tube(curve([sh, el, w], 6), 0.082, 7), blue)
        palm, tips, bumps = pincer(T(*w) @ R("z", 10 * s) @ R("x", 38) @ R("y", 16 * s), size, gape=34)
        f.add("Claw", palm, blue), f.add("Claw", join(tips, bumps), light)


@fish("Lantern Ghostfish", "Uncommon", cam=-50, tilt=8, lod=0.86)
def lantern(f):
    pale, shadow, belly, green, iron, haze, hair = (176, 222, 214), (96, 150, 150), (226, 250, 240), (20, 255, 110), (52, 56, 66), (150, 220, 206), (250, 255, 252)
    b = Body([(0, 0.92, -0.02), (0, 0.40, 0.02), (0, -0.20, 0.06), (0, -0.90, 0.04)], [(0, 0.52, 0.46, 0.50), (0.18, 0.66, 0.62, 0.62), (0.42, 0.62, 0.60, 0.56), (0.70, 0.36, 0.37, 0.33), (0.92, 0.17, 0.19, 0.17), (1, 0.13, 0.15, 0.13)], nose=0.24)
    cuts = [0, 0.62, 0.81, 1.0]
    body(f, b, cuts, lambda k: mix(pale, shadow, k * 0.22), belly, first="Head", rings=3, nb=14, nl=8, poke=0.0, rings0=13, low=205)
    # it frays into mist behind: rags, not fins
    e = b.c(0.94)
    f.add("Spine1_1_rag", rag(e, V(0, -1, 0), V(0, 0, 1), np.linspace(-62, 62, 7), [0.70, 0.98, 0.76, 1.10, 0.80, 1.02, 0.66], width=0.24, tear=0.42, seed=4, th=0.04, vs=3), shadow, "t30")
    f.add("Spine1_1_mist", rag(e + V(0, -0.02, 0), V(0, -1, 0), V(0, 0, 1), np.linspace(-50, 50, 5), [0.92, 1.26, 1.02, 1.34, 0.90], width=0.20, tear=0.5, seed=9, th=0.02, vs=3), haze, "t60")
    p = b.pt(0.44, 90, 0.90)
    f.add("Head_rag", rag(p, V(0, -1, 0), V(0, 0, 1), np.linspace(18, 86, 5), [0.92, 0.74, 0.84, 0.56, 0.44], width=0.10, tear=0.42, seed=2, th=0.04, vs=3), shadow, "t30")
    q = b.pt(0.40, -14, 0.90)
    A, B = unit(V(0.80, -0.62, -0.05)), unit(V(-0.25, -0.30, -0.92))
    pair(f, "Fin_pectoral", rag(q, A, B, np.linspace(-34, 58, 5), [0.58, 0.70, 0.56, 0.62, 0.40], width=0.22, tear=0.40, seed=6, th=0.035, vs=3), shadow, "t30")
    # an old night watchman's face: bushy brows, a proud moustache, tired kind eyes
    eyes(f, b.pt(0.155, 24, 0.90), (0.60, 0.78, 0.14), 0.235, iris=(20, 196, 110), lid=0.34, tilt=-14, lid_rgb=mix(pale, shadow, 0.35), low=0.02, look=(-0.03, 0.02), pupil=30)
    f.add("Crest_brow", both(tube(curve([b.pt(0.075, 62, 1.02), b.pt(0.11, 50, 1.14), b.pt(0.17, 34, 1.22), b.pt(0.25, 25, 1.12)], 8), np.array([0.03, 0.075, 0.092, 0.09, 0.08, 0.07, 0.05, 0.006]), 7)), hair)
    n0 = front(b, 0, -0.06)
    f.add("Head_nose", ell(n0 + V(0, 0.05, 0), (0.125, 0.12, 0.10), 12, 8), mix(pale, (255, 150, 150), 0.45))
    mo = []
    for k, (r_, z) in enumerate(((0.105, 0), (0.070, -0.075))):
        c = [front(b, 0.02, -0.16) + V(0, 0.05, z * 0.6), front(b, 0.18, -0.20) + V(0, 0.08, z), front(b, 0.36, -0.22) + V(0.03, 0.06, z), front(b, 0.44, -0.10) + V(0.18, 0.02, z), front(b, 0.44, 0.0) + V(0.27, 0.0, z * 0.2)]
        mo.append(tube(curve(c, 10), r_ * np.array([0.7, 0.95, 1.05, 1.05, 1, 0.9, 0.75, 0.56, 0.36, 0.03]), 7))
    f.add("Crest_brow", both(join(*mo)), hair)
    f.add("Mouth", ell((0, 0, 0), (0.115, 0.062, 0.03), 12, 6).xf(frame(front(b, 0, -0.34, grow=1.0), (0, 0.9, -0.45))), (34, 78, 80))
    # the rod, bent under the weight of the lamp
    r0 = b.pt(0.30, 90, 0.92)

    rod = curve([r0, r0 + V(0, -0.04, 0.50), r0 + V(0, 0.26, 0.98), V(0, 1.08, 1.70), V(0, 1.46, 1.58), V(0, 1.55, 1.38), V(0, 1.48, 1.30)], 18)
    f.add("Lure_rod", tube(rod, np.interp(np.linspace(0, 1, 18), [0, 0.1, 0.7, 1], [0.10, 0.066, 0.050, 0.034]), 7), (150, 104, 66))
    f.add("Lure_iron", join(*[ring(0.075, 0.022, T(0, 1.52, z) @ R("z", a) @ R("x", 90), 9, 4) for z, a in ((1.27, 0), (1.16, 90), (1.05, 0))]), iron)
    # a big ship's lantern with ghost light in it
    M = T(0, 1.52, 0.28) @ S(1.02)
    f.add("Lure_iron", lathe([(0, -0.40), (0.27, -0.40), (0.30, -0.36), (0.30, -0.28), (0.24, -0.25)], 12, M, soft=20), iron)
    f.add("Lure_iron", lathe([(0.24, 0.27), (0.32, 0.27), (0.32, 0.33), (0.20, 0.44), (0.10, 0.50), (0.10, 0.58), (0.0, 0.62)], 12, M, soft=20), iron)
    f.add("Lure_iron", join(*[bar((M @ V(math.cos(a) * 0.265, math.sin(a) * 0.265, -0.30, 1))[:3], (M @ V(math.cos(a) * 0.265, math.sin(a) * 0.265, 0.30, 1))[:3], 0.024) for a in np.arange(6) * TAU / 6], ring(0.27, 0.022, M, 18, 4)), iron)
    f.add("Lure_haze", lathe([(0.20, -0.28), (0.235, -0.12), (0.245, 0.05), (0.21, 0.28)], 12, M, soft=60), (120, 255, 170), "t60")
    f.add("Lure_glow", flame([(0, 0, -0.27), (0.02, 0, -0.10), (-0.02, 0, 0.08), (0.02, 0, 0.27)], 0.150, 9, 10, 0.36, 0.5).xf(M), green, "n")
    # and a tiny face in the flame, wide awake
    for a in (-52, 52):
        fc = M @ R("z", a)
        f.add("Pupil", join(*[ell((x, 0.150, -0.08), (0.026, 0.02, 0.040), 6, 5) for x in (-0.055, 0.055)], ell((0, 0.150, -0.16), (0.028, 0.02, 0.020), 6, 5)).xf(fc), (8, 60, 44))


@fish("Battery Blowfish", "Uncommon", cam=-46, tilt=14, lod=0.84)
def battery(f):
    navy, yellow, copper, chrome, green, belly = (44, 52, 92), (255, 196, 0), (232, 122, 62), (206, 216, 232), (60, 255, 70), (255, 226, 120)
    b = Ball((0.74, 0.86, 0.72), 3.1, taper=0.10, tail=0.10)
    g = b.geo(28, 21)
    yf, yb = 0.30, -0.52
    fr, rest = cut_geo(g, lambda x, y, z: y - yf)
    bk, mid = cut_geo(rest, lambda x, y, z: yb - y)
    f.add("Head", fr, yellow), f.add("Head_case", mid, navy), f.add("Head_cap", bk, copper)
    # rims where the parts of the case are clamped together
    for y, th in ((yf, 0.042), (yb, 0.042)):
        k = [b.one((math.cos(a), y / max(1e-6, 0.86) * 1.0, math.sin(a)), 1) for a in np.linspace(0, TAU, 27)]
        pts = []
        for a in np.linspace(0, TAU, 27):
            lo_, hi_ = 0.0, 1.4  # the point of the skin at this y
            d = V(math.cos(a), 0, math.sin(a))
            kk = max(0.0, 1 - abs(y / b.r[1]) ** b.k) / (abs(d[0] / b.r[0]) ** b.k + abs(d[2] / b.r[2]) ** b.k)
            s = 1 - (b.taper if y > 0 else b.tail) * (y / b.r[1]) ** 2
            pts.append(d * kk ** (1 / b.k) * s * 1.005 + V(0, y, 0))
        f.add("Head_metal", stick(pts, th, 6), chrome)

    def skin(y, a, lift=0.0):
        d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        kk = max(0.0, 1 - abs(y / b.r[1]) ** b.k) / (abs(d[0] / b.r[0]) ** b.k + abs(d[2] / b.r[2]) ** b.k)
        s = 1 - (b.taper if y > 0 else b.tail) * (y / b.r[1]) ** 2
        return d * (kk ** (1 / b.k) * s + lift) + V(0, y, 0)
    # how much is left in it: four bars, almost full
    for s in (1, -1):
        w = lambda a: a if s > 0 else 180 - a
        for i in range(4):
            y0 = 0.165 - 0.165 * i
            bars = stroke(lambda u, v, l: skin(v, w(u), l), [(-13, y0), (0, y0), (13, y0)], 0.055, 0.020, step=8)
            f.add("Head_glow" if i < 3 else "Head_off", bars, green if i < 3 else (24, 28, 52), "n" if i < 3 else "")
        fr_ = [stroke(lambda u, v, l: skin(v, w(u), l), p, 0.0 + q, 0.016, step=9) for p, q in (([(-19, 0.245), (19, 0.245)], 0.014), ([(-19, -0.42), (19, -0.42)], 0.014))]
        f.add("Head_metal", join(*fr_), chrome)
    # a plus on its forehead, and a spark that never stops between two rods
    c = b.frame((0, 0.76, 0.70))
    f.add("Head_case", join(box(0.30, 0.092, 0.06, c), box(0.092, 0.30, 0.06, c)), navy)
    tips = []
    for s in (1, -1):
        p = b.one((0.34 * s, 0.02, 1), 0.98)
        q = p + V(0.17 * s, 0.0, 0.40)
        tips.append(q)
        f.add("Horns", join(bar(p, q, 0.034, 0.026, 6), lathe([(0.10, -0.02), (0.10, 0.05), (0.06, 0.07), (0.06, 0.12), (0.085, 0.13), (0.085, 0.17), (0.04, 0.19)], 9, frame(p, q - p), soft=20), ell(q, 0.082, 10, 7)), chrome)
    zz = [tips[1] + (tips[0] - tips[1]) * u + V(0, 0.03 * (-1) ** i, 0.10 * (-1) ** i * (0 < i < 6) + 0.10 * math.sin(u * math.pi)) for i, u in enumerate(np.linspace(0.06, 0.94, 7))]
    f.add("CrestGlow", stick(zz, [0.03, 0.045, 0.05, 0.055, 0.05, 0.045, 0.03], 4), (60, 190, 255), "n")
    # blown up with voltage: every spine is a little contact
    sp, tp = [], []
    for y, n, off in ((0.10, 7, 0.5), (-0.20, 8, 0.0), (-0.42, 7, 0.5)):
        for i in range(n):
            a = 360 * (i + off) / n + 90
            aa = (a + 360) % 360
            if min(abs(aa - 0), abs(aa - 360)) < 24 or abs(aa - 180) < 24 or (y > 0 and abs(aa - 90) < 40):
                continue
            p = skin(y, a, -0.03)
            d = unit(V(math.cos(rad(a)), -0.30 + y * 0.3, math.sin(rad(a))))
            sp.append(cone(p, p + d * 0.27, 0.092, 6, sharp=True)), tp.append(ell(p + d * 0.27, 0.040, 6, 5))
    for d in ((0.62, -1, 0.62), (-0.62, -1, 0.62), (0.62, -1, -0.62), (-0.62, -1, -0.62)):
        p, n = b.one(d, 0.97), unit(V(*d))
        sp.append(cone(p, p + n * 0.25, 0.092, 6, sharp=True)), tp.append(ell(p + n * 0.25, 0.040, 6, 5))
    f.add("Spikes", join(*sp), yellow), f.add("Spikes_tip", join(*tp), chrome)
    # wide-eyed: somebody just plugged it in
    eyes(f, b.one((0.52, 0.80, 0.24), 0.95), (0.44, 0.88, 0.10), 0.245, iris=(40, 170, 255), look=(-0.05, 0.02), pupil=17, iris_deg=40)
    M = b.frame((0, 1, -0.33), sink=0.0)
    f.add("Mouth", ell((0, 0, 0), (0.25, 0.115, 0.03), 16, 6).xf(M), (70, 26, 40))
    tt = []
    for z, sg in ((0.048, 1), (-0.048, -1)):
        for i in range(4):
            x = -0.147 + 0.098 * i
            tt.append(box(0.086, 0.080 - 0.05 * abs(x) , 0.05, M @ T(x, z, 0.022)))
    f.add("Teeth", join(*tt), WHITE)
    f.add("Mouth_blush", both(b.spot((0.80, 0.78, -0.18), 0.085, seg=10, rings=1)), (255, 120, 80))
    # the tail is its cable, and a plug
    y = -0.84
    cab = curve([(0, y + 0.08, 0), (0, y - 0.20, -0.02), (0, y - 0.42, -0.16), (0, y - 0.58, 0.02), (0, y - 0.60, 0.30), (0, y - 0.84, 0.40)], 17)
    for k in range(2):
        f.add(f"Spine1_{k}", tube(cab[k * 8:k * 8 + 9], 0.058, 7), (30, 32, 48))
    f.add("Spine1_0_boot", lathe([(0.17, -0.04), (0.17, 0.05), (0.13, 0.08), (0.13, 0.13), (0.10, 0.16), (0.10, 0.21), (0.06, 0.24)], 10, frame((0, y + 0.02, 0), (0, -1, 0)), soft=20), chrome)
    P = frame(cab[-1], V(0, -1, 0.14))
    f.add("Spine1_1_plug", join(lathe([(0.07, -0.06), (0.15, 0.04), (0.20, 0.12), (0.20, 0.34), (0.0, 0.34)], 10, P @ S(1.15, 0.8, 1), soft=30)), yellow)
    f.add("Spine1_1_metal", join(*[box(0.045, 0.10, 0.26, P @ T(x, 0, 0.45)) for x in (-0.10, 0.10)]), chrome)
    # rubber-glove fins
    p = skin(0.16, -36, -0.04)
    g = fan(p, unit(V(0.80, -0.40, -0.44)), unit(V(-0.30, -0.70, -0.62)), np.linspace(-40, 50, 5), np.array([0.40, 0.50, 0.52, 0.46, 0.34]), width=0.22, notch=0.86, th=0.05)
    pair(f, "Fin_pectoral", g, copper)


# ------------------------------------------------------------------------------- Rare
def plate(at, us, vs, lift=0.02, sink=-0.01):
    """a raised patch of a surface at(u, v, lift): rows of points (us, vs = 2D arrays), its edge bent down to the skin"""
    us, vs = np.array(us, float), np.array(vs, float)
    n, m = us.shape
    G = np.array([[at(us[i, j], vs[i, j], sink if i in (0, n - 1) or j in (0, m - 1) else lift) for j in range(m)] for i in range(n)])
    v = G.reshape(-1, 3)
    fs = grid_faces(n, m, False)
    nn = smooth(v, fs)
    c = at(us[n // 2, m // 2], vs[n // 2, m // 2], 1.0) - at(us[n // 2, m // 2], vs[n // 2, m // 2], 0.0)
    return Geo(v, nn if np.sum(nn @ c) > 0 else -nn, fs)


@fish("Centurion Crab", "Rare", view="front", cam=-32, tilt=12, lod=0.76)
def centurion(f):
    red, dark, cream, gold, bronze = (226, 62, 44), (134, 24, 34), (255, 212, 168), (255, 194, 40), (196, 120, 34)
    plume, steel, wood = (255, 24, 40), (214, 224, 238), (120, 70, 40)
    b = Ball((0.78, 0.56, 0.50), 2.5)
    top, low = cut_geo(b.geo(28, 17), lambda x, y, z: z + 0.16)
    f.add("Head", top, red), f.add("Head_belly", low, cream)
    # legionary's plates across the shoulders
    pt = lambda x, z: onball(b, x, z, 1.0)
    for i, y in enumerate((-0.16, -0.34)):
        P = [V(math.sin(a) * 0.84 * (1 - 0.14 * i), y, math.cos(a) * 0.55 * (1 - 0.10 * i)) for a in np.linspace(-1.75, 1.75, 17)]
        f.add("Shell_gold", tube(np.array(P), 0.085, 6, side=(0, 1, 0), flatten=0.55), gold if i == 0 else bronze)
    # ---- the helmet: a size too big and very shiny
    H = T(0, 0.02, 0.38) @ R("x", 5)
    seg = 24
    f.add("Crown", lathe([(0.50, -0.05), (0.565, 0.0), (0.565, 0.09), (0.50, 0.11), (0.49, 0.24), (0.42, 0.40), (0.28, 0.52), (0.12, 0.575), (0, 0.58)], seg, H @ S(1, 0.98, 1), soft=34), gold)
    f.add("Crown_trim", lathe([(0.575, -0.015), (0.595, 0.015), (0.595, 0.055), (0.575, 0.085)], seg, H @ S(1, 0.98, 1), soft=60), bronze)
    # a visor over the eyes, a neck guard, cheek pieces
    a = np.linspace(-0.95, 0.95, 11)
    f.add("Crown", slab([(math.sin(t) * 0.52, math.cos(t) * 0.52) for t in a] + [(math.sin(t) * (0.60 + 0.02 * math.cos(t)), math.cos(t) * 0.76 + 0.0) for t in a[::-1]], 0.05, H @ T(0, 0, 0.03) @ R("x", 0), 0.02), gold)
    f.add("Crown", slab([(math.sin(t) * 0.52, -math.cos(t) * 0.52) for t in a] + [(math.sin(t) * 0.66, -math.cos(t) * 0.80) for t in a[::-1]], 0.05, H @ T(0, 0, -0.02) @ R("x", -12), 0.02), gold)
    for s in (1, -1):
        M = frame(V(0.60 * s, 0.30, 0.20), V(s, 0.42, -0.06))
        f.add("Crown", slab([(-0.15, 0.20), (0.15, 0.20), (0.17, 0.02), (0.08, -0.24), (-0.06, -0.24), (-0.16, -0.02)], 0.06, M, 0.06), gold)
        f.add("Crown_trim", ell((M @ V(0, 0.06, 0.03, 1))[:3], (0.050, 0.050, 0.050), 7, 5), bronze)
    # a shell for a badge
    B = H @ frame(V(0, 0.475, 0.20), V(0, 1, 0.42))
    f.add("Crown_trim", fan((B @ V(0, -0.09, 0.02, 1))[:3], B[:3, 1], B[:3, 0], np.linspace(-62, 62, 7), [0.17, 0.20, 0.215, 0.22, 0.215, 0.20, 0.17], width=0.05, notch=0.90, th=0.05, vs=2), bronze)
    # ---- the plume: taller than he is
    n = 15
    rays, rays2 = [], []
    for i in range(n):
        d = V(0, math.cos(rad(18 + 172 * i / (n - 1))), math.sin(rad(18 + 172 * i / (n - 1))))
        p = V(0, d[1] * 0.50, d[2] * 0.56 + 0.02)
        ln = 0.62 + 0.10 * math.sin(i / (n - 1) * math.pi) + 0.05 * (-1) ** i
        rays.append((p, p + d * ln + V(0, -0.10 - 0.012 * i, 0)))
    pin, pout = fin(rays, (1, 0, 0), th=0.115, notch=0.93, vs=3, web=0.72, split=0.72)
    f.add("Crest", pin.xf(H), (196, 14, 36)), f.add("Crest_top", pout.xf(H), plume)
    hold = np.array([V(0, math.cos(rad(q)) * 0.52, math.sin(rad(q)) * 0.60 + 0.02) for q in np.linspace(14, 192, 15)])
    f.add("Crown_trim", stick(hold, 0.062, 6, cap=True).xf(H), bronze)
    # ---- a very serious face
    eyes(f, pt(0.265, 0.10) * 0.97 + V(0, 0.02, 0), (0.22, 0.97, 0.06), 0.215, iris=(255, 176, 30), lid=0.36, tilt=22, lid_rgb=red, look=(-0.10, -0.02), pupil=30)
    f.add("Mouth", line([pt(x, -0.20 - 0.10 * (1 - (x / 0.2) ** 2) + 0.075) + V(0, 0.012, 0) for x in np.linspace(-0.17, 0.17, 7)], 0.024, 5), dark)
    f.add("Mouth", both(line([pt(0.17, -0.128) + V(0, 0.012, 0), pt(0.215, -0.155) + V(0, 0.012, 0)], 0.024, 5)), dark)
    # chin strap
    f.add("Strap", tube(np.array([pt(x, -0.30 - 0.05 * math.cos(x * 2.6)) * 1.02 for x in np.linspace(-0.58, 0.58, 11)]), 0.032, 5), wood)
    # ---- cape
    r0 = [V(x, -0.42 - 0.10 * math.cos(x * 2), 0.20) for x in np.linspace(-0.52, 0.52, 7)]
    f.add("Cape", fin([(p, V(p[0] * 1.62, -1.00 - 0.10 * (i % 2), -0.62), V(p[0] * 1.35, -0.98, 0.06)) for i, p in enumerate(r0)], (0, -1, 0.3), th=0.05, notch=0.97, vs=4, web=0.1), (186, 20, 40))
    # ---- legs with sandals: three pairs, marching
    for s in (1, -1):
        for k in range(3):
            d = unit(V(s, (0.42, -0.06, -0.60)[k], 0))
            hip = V(0.56 * s, (0.18, 0.0, -0.18)[k], -0.12)
            knee, foot = hip + d * 0.48 + V(0, 0, 0.16), hip + d * 0.72 + V(0, 0, -0.62)
            nm = f"Leg{k + 1 + (0 if s > 0 else 3)}"
            limb(f, nm, [hip, knee, foot], [0.115, 0.100, 0.035], [red, red], seg=8, per=3)
            c = lambda u: knee + (foot - knee) * u
            f.add(nm + "_1_greave", tube(np.array([c(0.16), c(0.55)]), [0.118, 0.088], 7), gold)
    # ---- arms: a proper short sword, and the smallest shield in the army
    for s in (1, -1):
        sh, el, w = V(0.60 * s, 0.26, -0.10), V(1.02 * s, 0.56, -0.20), V(1.08 * s, 0.78, 0.0)
        f.add("Claw", tube(curve([sh, el, w], 7), np.linspace(0.105, 0.09, 7), 8), red)
        M = T(*w) @ R("z", -4 * s) @ R("x", 38) @ R("y", 24 * s)
        if s < 0:
            M = T(*w) @ R("z", 20) @ R("x", 4) @ R("y", 80)
        palm, tips, bumps = pincer(M, 0.86 if s > 0 else 0.60, gape=22, teeth_n=2)
        f.add("Claw", palm, red), f.add("Claw", join(tips, bumps), cream)
    g = V(1.10, 1.22, 0.36)  # where the sword is held
    d = unit(V(0.16, 0.10, 1))
    G = frame(g, d, V(1, 0.3, 0))
    f.add("Claw_wood", join(bar(g - d * 0.16, g + d * 0.10, 0.045, seg=6)), wood)
    f.add("Claw_gold", join(ell(g - d * 0.20, 0.080, 8, 6), box(0.10, 0.32, 0.07, G @ T(0, 0, 0.13))), gold)
    f.add("Claw_steel", flat([(0, -0.095, 0.16), (0, 0.095, 0.16), (0, -0.085, 0.62), (0, 0.085, 0.62), (0, 0, 0.90), (0.032, 0, 0.16), (0.032, 0, 0.66), (-0.032, 0, 0.16), (-0.032, 0, 0.66)],
                             [t for e, m in ((5, 6), (7, 8)) for t in ((0, 2, m), (0, m, e), (1, 3, m), (1, m, e), (2, 4, m), (3, 4, m))]).xf(G), steel)
    P = frame(V(-1.34, 1.36, 0.02), V(-0.42, 1, 0.10))
    k = 0.36
    f.add("Claw_wood", lathe([(0, -0.03), (k, -0.03), (k + 0.02, 0.0), (k, 0.04), (k * 0.94, 0.05)], 16, P, soft=30), gold)
    f.add("Claw_shield", lathe([(k * 0.94, 0.045), (k * 0.62, 0.095), (0.11, 0.125)], 16, P, soft=80), plume)
    f.add("Claw_gold", join(lathe([(0.135, 0.10), (0.125, 0.16), (0.07, 0.205), (0, 0.215)], 10, P, soft=60), *[star((P @ V(math.cos(t) * 0.235, math.sin(t) * 0.235, 0.088, 1))[:3], 0.085, P[:3, :3] @ V(math.cos(t) * 0.16, math.sin(t) * 0.16, 1), points=4, inner=0.42, thick=0.25) for t in np.arange(6) * TAU / 6]), gold)


def bodymap(b, side=1):
    """a Body's skin as at(t * 100, degrees up from its flank, lift), on the right (1) or left (-1) side"""
    return lambda u, v, l=0.0: b.pt(u / 100, v if side > 0 else 180 - v) + b.nrm(u / 100, v if side > 0 else 180 - v) * l


@fish("Phantom Betta", "Rare", cam=-60, tilt=10, lod=0.86)
def phantom(f):
    ink, teal, glow, violet, mist, bone, gold = (26, 70, 84), (20, 150, 122), (0, 255, 130), (112, 60, 190), (70, 214, 160), (255, 250, 236), (255, 196, 50)
    b = Body([(0, 1.02, 0.02), (0, 0.55, 0.05), (0, -0.05, 0.05), (0, -0.80, 0.0)], [(0, 0.24, 0.22, 0.24), (0.16, 0.34, 0.36, 0.36), (0.42, 0.34, 0.42, 0.42), (0.75, 0.20, 0.27, 0.27), (1, 0.11, 0.17, 0.17)], nose=0.16)
    cuts = [0, 0.52, 0.76, 1.0]
    body(f, b, cuts, lambda k: mix((36, 104, 112), ink, k / 3), (120, 236, 190), first="Head", rings=3, nb=13, nl=6, poke=0.0, rings0=12, low=222)
    # ---- fins like a torn cloak: solid at the root, see-through in the middle, burning at the edge
    def cloak(root, a, c, angs, lens, piece, seed, width=0.16, bend=(0, 0, 0), curl=0.12, n=3, tear=0.34):
        root = np.asarray(root, float)
        for scale, col, mt, sp, th in ((1.0, teal, "t25", None, 0.045),):
            i, o = rag(root, V(*a), V(*c), angs, lens, width=width, tear=tear, seed=seed, bend=bend, split=0.80, th=th, vs=n, curl=curl)
            f.add(piece + "_veil", i, col, mt), f.add(piece + "_glow", o, glow, "n")
        # a darker, shorter layer in front of it gives it folds
        f.add(piece, rag(root, V(*a), V(*c), [g + 5 for g in angs[:-1]], [l_ * 0.56 for l_ in lens[:-1]], width=width, tear=0.40, seed=seed + 20, bend=bend, th=0.075, vs=2, curl=curl), violet)
    e = b.c(0.95)
    cloak(e, (0, -1, 0), (0, 0, 1), np.linspace(-82, 82, 9), [1.02, 1.36, 1.30, 1.62, 1.46, 1.66, 1.36, 1.44, 1.10], "Spine1_1", 3, 0.26, tear=0.36)
    cloak(b.pt(0.55, 90, 0.86), (0, -1, 0), (0, 0, 1), np.linspace(20, 108, 6), [1.02, 1.24, 1.36, 1.26, 1.06, 0.74], "Spine1_0", 5, 0.12, tear=0.32)
    cloak(b.pt(0.60, -90, 0.86), (0, -1, 0), (0, 0, -1), np.linspace(18, 104, 6), [1.16, 1.38, 1.40, 1.20, 0.96, 0.64], "Spine1_0", 8, 0.12, tear=0.32)
    # feelers
    q = b.pt(0.38, -70, 0.88)
    i, o = rag(q, V(0.10, -0.42, -1), V(0.25, -1, 0.3), [-10, 4, 18], [0.86, 1.10, 0.84], width=0.07, tear=0.5, seed=4, split=0.78, th=0.04, vs=3)
    pair(f, "Fin_pelvic", i, teal), pair(f, "Fin_pelvic_glow", o, glow, "n")
    q = b.pt(0.40, -10, 0.88)
    i, o = rag(q, unit(V(0.72, -0.72, 0.10)), unit(V(-0.2, -0.3, -0.92)), np.linspace(-38, 52, 5), [0.44, 0.56, 0.50, 0.54, 0.36], width=0.16, tear=0.36, seed=6, split=0.78, th=0.035, vs=3)
    pair(f, "Fin_pectoral", i, violet), pair(f, "Fin_pectoral_glow", o, glow, "n")
    # ---- the mask it never takes off
    N = 20
    for s in (1, -1):
        at = bodymap(b, s)
        rows = []
        cx, cy = 16.5, 28.0
        a = np.linspace(0, TAU, N, endpoint=False)
        # wide round the eye, a point that sweeps up behind, one that runs down the cheek
        r_ = 1 + 0.75 * np.maximum(0, np.cos(a - 0.50)) ** 7 + 0.34 * np.maximum(0, np.cos(a + 1.25)) ** 6 + 0.45 * np.maximum(0, np.cos(a - 1.9)) ** 4
        G, k_ = [], ((0.0, 0.040), (0.35, 0.040), (0.68, 0.040), (0.95, 0.036), (1.0, -0.02))
        for q_, l_ in k_:
            G.append([at(max(2.2, cx + math.cos(x) * 14.5 * r * q_), min(89.9, cy + math.sin(x) * 46 * r * q_), l_) for x, r in zip(a, r_)])
        v = np.array(G).reshape(-1, 3)
        fs = grid_faces(len(k_), N, True)
        nn = smooth(v, fs)
        nn = nn if np.sum(nn @ b.nrm(0.16, 27 if s > 0 else 153)) > 0 else -nn
        f.add("Head_mask", Geo(v, nn, fs), bone)
        ed = np.array([at(max(2.2, cx + math.cos(x) * 14.5 * r * 0.97), min(89.9, cy + math.sin(x) * 46 * r * 0.97), 0.034) for x, r in zip(np.append(a, a[0]), np.append(r_, r_[0]))])
        f.add("Head_gold", stick(ed, 0.020, 4), gold)
        f.add("Head_glow", ell((0, 0, 0), (0.030, 0.052, 0.018), 7, 5).xf(frame(at(16.5, -10, 0.045), b.nrm(0.165, -10 if s > 0 else 190))), glow, "n")  # one tear
    f.add("Crown_gem", ell(b.pt(0.075, 90, 1.03), (0.062, 0.05, 0.075), 8, 6), glow, "n")
    top = b.pt(0.11, 90, 0.98)
    for i, (x, d, ln) in enumerate(((0.0, (0, 0.10, 1), 0.74), (0.05, (0.16, -0.42, 1), 0.66), (-0.05, (-0.16, -0.42, 1), 0.66), (0.0, (0, -0.95, 0.72), 0.56))):
        d = unit(V(*d))
        p = top + V(x, -0.03 * i, -0.02)
        L = curve([p, p + d * ln * 0.5 + V(0, -0.02, 0), p + d * ln + V(0, -0.14, -0.02)], 7)
        s_ = unit(np.cross(d, V(1, 0, 0)))
        w_ = np.array([0.02, 0.055, 0.085, 0.100, 0.105, 0.085, 0.004])
        for q0, col in ((0, violet if i else bone),):
            f.add("Crown_feather", tube(L, w_, 6, side=s_, flatten=0.22), col)
        f.add("Crown_gem", ell(L[4] + V(0, 0, 0), (0.034, 0.045, 0.055), 7, 5), glow, "n")
    eyes(f, b.pt(0.155, 21, 0.95), (0.84, 0.50, 0.14), 0.165, iris=(0, 230, 130), white=(14, 34, 44), glow=True, lid=0.26, tilt=14, lid_rgb=bone, look=(0.05, 0.0), slit=0.8, pupil=24, iris_deg=54)
    f.add("Mouth", line([front(b, x, -0.095 + 0.03 * math.cos(x * 22)) for x in np.linspace(-0.11, 0.11, 9)], 0.020, 5), (12, 34, 44))


@fish("Thundercloud Jelly", "Rare", view="front", cam=-26, tilt=4, lod=0.72)
def thundercloud(f):
    dark, mid, light, yellow, blue, ink = (58, 66, 112), (92, 104, 158), (164, 178, 224), (255, 196, 0), (30, 150, 255), (24, 24, 52)
    # the cloud: big soft puffs, bright on top, dark and heavy below
    def puffs(L, piece, col, seg=13, rings=9):
        f.add(piece, join(*[ell(c, (r, r * 0.96, r * 0.90), seg, rings) for *c, r in L]), col)
    f.add("Head", Ball((0.86, 0.72, 0.52), 2.3).geo(26, 14).xf(T(0, 0, 0.30)), mid)
    puffs([(0.0, -0.05, 0.86, 0.46), (0.48, -0.02, 0.68, 0.38), (-0.50, 0.0, 0.66, 0.40), (0.16, -0.42, 0.66, 0.40), (-0.28, -0.40, 0.70, 0.36)], "Head_top", light)
    puffs([(0.86, 0.0, 0.32, 0.36), (-0.88, 0.02, 0.30, 0.36), (0.60, -0.46, 0.32, 0.38), (-0.62, -0.44, 0.32, 0.38), (0, -0.66, 0.34, 0.38)], "Head", mid, 12, 8)
    puffs([(0.66, 0.24, 0.02, 0.27), (-0.68, 0.24, 0.02, 0.27), (0.30, 0.42, -0.08, 0.24), (-0.30, 0.42, -0.08, 0.24), (0.46, -0.36, -0.04, 0.30), (-0.46, -0.36, -0.04, 0.30), (0, -0.52, -0.04, 0.28)], "Head_under", dark, 11, 8)
    # lightning trapped in its belly
    f.add("Head_glow", ell((0, 0, -0.06), (0.62, 0.50, 0.24), 16, 8), yellow, "n")
    # the worst mood in the ocean
    b = Ball((0.86, 0.72, 0.52), 2.3)
    pt = lambda x, z, l=1.0: onball(b, x, z - 0.30, l) + V(0, 0, 0.30)
    eyes(f, pt(0.30, 0.36) + V(0, -0.015, 0), (0.20, 0.97, 0.02), 0.225, iris=yellow, lid=0.42, tilt=24, lid_rgb=dark, look=(-0.06, -0.04), pupil=28)
    br = tube(curve([pt(0.06, 0.45) + V(0, 0.16, 0), pt(0.24, 0.57) + V(0, 0.18, 0), pt(0.44, 0.68) + V(0, 0.16, 0.02), pt(0.60, 0.67) + V(0, 0.06, 0)], 8), np.array([0.045, 0.080, 0.095, 0.10, 0.092, 0.075, 0.05, 0.01]), 7)
    f.add("Crest", both(br), ink)
    f.add("Mouth", line([pt(x, 0.045 + 0.075 * math.cos(x / 0.19 * 1.5)) + V(0, 0.015, 0) for x in np.linspace(-0.20, 0.20, 9)], 0.030, 6), ink)
    f.add("Teeth", cone(pt(0.10, 0.10) + V(0, 0.02, 0), pt(0.11, 0.20) + V(0, 0.05, 0), 0.036, 5, sharp=True), WHITE)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.095, 0.060, 0.02), 10, 5).xf(frame(pt(0.52, 0.16), (0.55, 0.83, 0)))), (236, 120, 160))
    # its little one thinks it is a lovely day
    B = V(0.44, 0.10, 1.26)
    f.add("Crown_baby", join(*[ell(B + V(*c), (r, r * 0.9, r * 0.9), 10, 7) for *c, r in ((0, 0, 0.02, 0.215), (0.20, -0.02, -0.03, 0.150), (-0.20, -0.02, -0.03, 0.155), (0.02, -0.04, 0.16, 0.155))]), WHITE)
    for s in (1, -1):
        f.add("Pupil", ell(B + V(0.075 * s, 0.186, 0.05), (0.028, 0.02, 0.040), 7, 5), ink)
    f.add("Pupil", line([B + V(x, 0.197, -0.035 + 5 * x * x) for x in np.linspace(-0.045, 0.045, 5)], 0.013, 5), ink)
    f.add("Mouth_blush", join(*[ell(B + V(0.135 * s, 0.165, 0.0), (0.035, 0.02, 0.022), 7, 5) for s in (1, -1)]), (255, 150, 180))
    # ---- tentacles: four strokes of lightning, and rain between them
    def stroke_(p, q, w0, w1, n=V(0, 1, 0)):
        d = unit(q - p)
        s = unit(np.cross(n, d))
        t0, t1 = V(0, 0, 0.5 * w0), V(0, 0, -0.5 * w1)
        a, b_, c, d_ = p - s * w0 + t0, p + s * w0 + t0 * 0, q + s * w1 + t1 * 0, q - s * w1 + t1
        m0, m1 = (a + b_) / 2, (c + d_) / 2
        v = [a, b_, c, d_, m0 + n * w0 * 0.55, m1 + n * w1 * 0.55, m0 - n * w0 * 0.55, m1 - n * w1 * 0.55]
        fs = [t for e, g in ((4, 5), (6, 7)) for t in ((0, 3, g), (0, g, e), (1, 2, g), (1, g, e))] + [(0, 4, 1), (0, 1, 6), (3, 5, 2), (3, 2, 7)]
        return flat(v, fs)
    for i, (x, y, ln, s) in enumerate(((-0.62, 0.16, 1.26, 1), (0.62, 0.16, 1.44, -1), (-0.20, -0.18, 1.66, 1), (0.22, 0.16, 1.20, -1))):
        z = -0.12
        X = x
        W = [0.132, 0.112, 0.090, 0.05]
        for k in range(3):
            L = ln * (0.36, 0.34, 0.36)[k]
            p, q = V(X + 0.10 * s, y, z), V(X - 0.17 * s + x * 0.12, y, z - L)
            f.add(f"Arm{i + 1}_{k}", stroke_(p, q, W[k], 0.004 if k == 2 else W[k] * 0.72), yellow, "n")
            X, z = q[0] + 0.08 * s, q[2] + 0.11
    for i, (x, y, ln) in enumerate(((-0.34, 0.34, 0.95), (0.33, -0.22, 1.10), (0.02, 0.36, 0.80), (0.74, -0.04, 0.86), (-0.76, -0.06, 0.92))):
        for k in range(3):
            z0 = -0.14 - ln * k / 3
            z1 = -0.14 - ln * (k + 1) / 3
            r_ = 0.052 + 0.012 * k
            f.add(f"Arm{i + 5}_{k}", join(stick([(x, y, z0 + 0.02), (x, y, z1)], 0.013, 4), lathe([(0, -r_), (r_ * 0.75, -r_ * 0.66), (r_, 0), (r_ * 0.7, r_ * 0.8), (0.0, r_ * 2.1)], 7, T(x, y, z1), soft=70)), blue)


# ------------------------------------------------------------------------------- Epic
def coin(m, r=0.10, th=0.035, seg=7):
    """a coin lying across local z: a face with a raised rim, a side; no bottom"""
    a = np.linspace(0, TAU, seg, endpoint=False)
    rg = lambda k, z: [(math.cos(x) * r * k, math.sin(x) * r * k, z) for x in a]
    v = rg(1, -th / 2) + rg(1, th / 2) + rg(0.72, th * 0.15) + [(0, 0, th * 0.15)]
    f = [t for i in range(seg) for t in ((i, (i + 1) % seg, seg + (i + 1) % seg), (i, seg + (i + 1) % seg, seg + i),
                                         (seg + i, seg + (i + 1) % seg, 2 * seg + (i + 1) % seg), (seg + i, 2 * seg + (i + 1) % seg, 2 * seg + i), (2 * seg + i, 2 * seg + (i + 1) % seg, 3 * seg))]
    return flat(v, f, centre=V(0, 0, -th)).xf(m)


@fish("Treasure Chest Turtle", "Epic", cam=-44, tilt=17, lod=0.73)
def chest(f):
    skin, spot, belly, wood, plank, iron = (60, 178, 130), (24, 120, 104), (246, 228, 160), (150, 84, 40), (112, 58, 30), (72, 72, 88)
    gold, amber, ruby, sapph, emer, pearl = (255, 200, 30), (255, 160, 16), (255, 24, 70), (20, 120, 255), (0, 220, 90), (255, 244, 236)
    # the turtle under it all
    f.add("Head_body", Ball((0.90, 1.16, 0.34), 2.4).geo(24, 11).xf(T(0, -0.02, -0.06)), skin)
    f.add("Head_belly", Ball((0.78, 1.04, 0.22), 2.6).geo(18, 8).xf(T(0, 0, -0.24)), belly)
    # ---- the chest
    X, Y, H, z0 = 0.80, 0.80, 0.62, 0.12  # half width, half length, height, floor
    C = T(0, -0.10, z0)
    wall = [(0.92, 0), (1.0, H)]
    for i in range(3):  # three planks high, every one a little proud of the next
        za, zb = H * i / 3, H * (i + 1) / 3 - 0.018
        k = lambda z: 0.93 + 0.07 * z / H
        for sx, sy, L in ((1, 0, Y), (-1, 0, Y), (0, 1, X), (0, -1, X)):
            n = V(sx, sy, 0)
            t = V(-sy, sx, 0)
            R0 = X if sx else Y
            q = []
            for z in (za, zb):
                for e in (-1, 1):
                    q.append(n * R0 * k(z) + t * e * L * k(z) + V(0, 0, z))
            inn = [p - n * 0.09 for p in q]
            v = q + inn
            f.add("Shell_wood", flat(v, [(0, 1, 3), (0, 3, 2), (4, 7, 5), (4, 6, 7), (2, 3, 7), (2, 7, 6), (0, 5, 1), (0, 4, 5)], centre=np.mean(v, 0)).xf(C), wood if i != 1 else mix(wood, plank, 0.35))
    # iron and gold fittings
    fit, fitg = [], []
    for sx in (1, -1):
        for sy in (1, -1):
            for z, k in ((0.0, 0.93), (H, 1.0)):
                pass
            fitg.append(bar((X * 0.93 * sx, Y * 0.93 * sy, -0.02), (X * 1.0 * sx, Y * 1.0 * sy, H + 0.02), 0.085, 0.090, 4))
    rim = lambda z, k, r: stick([(X * k, Y * k, z), (-X * k, Y * k, z), (-X * k, -Y * k, z), (X * k, -Y * k, z), (X * k, Y * k, z)], r, 4)
    fitg.append(join(*[bar(V(a[0] * X, a[1] * Y, H), V(b_[0] * X, b_[1] * Y, H), 0.062, seg=4) for a, b_ in zip(((1, 1), (-1, 1), (-1, -1), (1, -1)), ((-1, 1), (-1, -1), (1, -1), (1, 1)))]))
    for s in (1, -1):
        for y in (-0.34, 0.34):
            fit.append(box(0.05, 0.14, H + 0.02, T(X * 0.985 * s, y, H / 2) @ R("y", 5.2 * s)))
        a = np.linspace(0, math.pi, 8)
        fitg.append(stick([(X * 1.02 * s + 0.09 * s * math.sin(t), 0.17 * math.cos(t), 0.36 - 0.17 * math.sin(t)) for t in a], 0.036, 5))
    f.add("Shell_iron", join(*fit).xf(C), iron)
    # the lock, forced open
    fitg.append(box(0.34, 0.07, 0.34, T(0, Y * 1.01, H - 0.20) @ R("x", 5)))
    f.add("Pupil", join(ell((0, Y * 1.05, H - 0.16), (0.055, 0.03, 0.055), 8, 5), box(0.05, 0.05, 0.13, T(0, Y * 1.045, H - 0.24))).xf(C), INK)
    # the lid, thrown back
    M = C @ T(0, -Y * 0.98, H + 0.03) @ R("x", 66) @ T(0, Y, 0)
    n = 6
    arc = [(Y * 1.02 * math.cos(math.pi * i / n), 0.60 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for i in range(n):
        (y0, z0_), (y1, z1_) = arc[i], arc[i + 1]
        m0, m1 = (y0 * 0.90, z0_ * 0.88), (y1 * 0.90, z1_ * 0.88)
        v = [(x, *p) for x in (-X, X) for p in ((y0, z0_), (y1, z1_), m0, m1)]
        f.add("Shell_lid", flat(v, [(0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)], centre=np.mean(v, 0)).xf(M), wood if i % 2 else mix(wood, plank, 0.35))
    for s in (1, -1):
        v = [(X * s, y * 0.98, z * 0.98) for y, z in arc] + [(X * s * 0.90, y * 0.98, z * 0.98) for y, z in arc]
        k = n + 1
        f.add("Shell_lid", flat(v, [(0, i, i + 1) for i in range(1, n)] + [(k, k + i, k + i + 1) for i in range(1, n)] + [(0, n, k + n), (0, k + n, k)], centre=V(X * s * 0.95, 0, 0.2)).xf(M), plank)
    for x in (-X * 0.98, 0, X * 0.98):
        q = np.array([(x, y * 1.015, z * 1.025) for y, z in arc])
        fitg.append(stick(q, 0.060, 4).xf(np.linalg.inv(C) @ M))
    fitg.append(join(bar((-X, Y * 1.02, 0.0), (X, Y * 1.02, 0.0), 0.062, seg=4), bar((-X, -Y * 1.0, 0.0), (X, -Y * 1.0, 0.0), 0.05, seg=4)).xf(np.linalg.inv(C) @ M))
    f.add("Shell_gold", join(*fitg).xf(C), amber)
    # ---- what is in it
    hp = lambda x, y: 0.54 + 0.42 * max(0.0, 1 - (x / 0.86) ** 2 - ((y + 0.12) / 0.92) ** 2) ** 0.8
    heap = np.array([[(x, y, hp(x, y)) for x in np.linspace(-0.74, 0.74, 9)] for y in np.linspace(-0.74, 0.74, 9)])
    r = random.Random(12)
    heap[1:-1, 1:-1, 2] += np.array([[r.uniform(-0.035, 0.05) for _ in range(7)] for _ in range(7)])
    g = grid_faces(9, 9, False)
    f.add("Shell_treasure", flat(heap.reshape(-1, 3), g, out=np.repeat(V(0, 0, 1)[None], len(g), 0)).xf(C), gold)
    cs = []
    for i in range(30):
        q, a = math.sqrt((i + 0.5) / 30) * 0.70, i * 2.399963
        x, y = q * math.cos(a), q * math.sin(a)
        cs.append(coin(frame(V(x, y, hp(x, y) + 0.05), V(x * 0.9 + r.uniform(-0.5, 0.5), y * 0.9 + r.uniform(-0.5, 0.5) + 0.15, 0.9)), 0.105))
    # some of it falls out as it swims along
    for x, y, z, d in ((0.86, 0.30, 0.66, (0.8, 0.2, 0.5)), (-0.90, 0.44, 0.62, (-0.9, 0.2, 0.4)), (-0.93, 0.18, 0.30, (-1, 0.1, 0.1)), (0.26, 0.90, 0.68, (0.1, 0.8, 0.6)), (-0.34, 0.92, 0.66, (-0.2, 0.9, 0.5)), (-0.98, -0.05, 0.02, (-1, 0.1, 0.5)), (0.95, -0.2, 0.0, (1, 0.1, 0.6))):
        cs.append(coin(frame(V(x, y, z), V(*d)), 0.105))
    f.add("Shell_coins", join(*cs).xf(C), amber)
    gem_ = lambda x, y, h, r_, d=(0, 0, 1): crystal(V(x, y, hp(x, y) - 0.02), V(x, y, hp(x, y)) + unit(V(*d)) * h, r_, 6, 0.55)
    f.add("Jewel_ruby", join(gem_(-0.44, 0.26, 0.30, 0.125, (-0.5, 0.4, 1)), gem_(0.50, -0.20, 0.26, 0.10, (0.5, 0, 1))).xf(C), ruby, "n")
    f.add("Jewel_blue", join(gem_(0.38, 0.38, 0.28, 0.115, (0.3, 0.5, 1)), gem_(-0.58, -0.22, 0.26, 0.10, (-0.6, 0, 1))).xf(C), sapph, "n")
    f.add("Jewel_green", join(gem_(-0.04, 0.52, 0.24, 0.105, (0.0, 0.8, 1)), gem_(-0.20, -0.42, 0.44, 0.115, (-0.4, 0, 1))).xf(C), emer, "n")
    # a king's crown on top, a goblet, a string of pearls over the side
    K = C @ T(0.10, -0.02, 1.00) @ R("y", 12) @ R("x", -8)
    cr = [ring(0.235, 0.040, K, 16, 5), ring(0.24, 0.022, K @ T(0, 0, 0.10), 14, 4)]
    for i in range(6):
        a = TAU * i / 6 + math.pi / 2
        u, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        cr.append(flat([u * 0.235 - s * 0.115, u * 0.235 + s * 0.115, u * 0.29 + V(0, 0, 0.34), u * 0.20 + V(0, 0, 0.10)], [(0, 1, 2), (0, 2, 3), (1, 3, 2)], centre=u * 0.225 + V(0, 0, 0.10)).xf(K))
        cr.append(flat(fb.gem(0)[0] * 0.050, fb.gem(0)[1]).xf(K @ T(*(u * 0.295 + V(0, 0, 0.36)))))
    f.add("Shell_treasure", join(*cr), gold)
    f.add("Jewel_ruby", ell((0, 0, 0.13), (0.20, 0.20, 0.17), 10, 6).xf(K), ruby, "n")
    f.add("Shell_treasure", lathe([(0.10, 0), (0.03, 0.05), (0.03, 0.14), (0.10, 0.20), (0.13, 0.36), (0.10, 0.36), (0.0, 0.24)], 8, C @ T(-0.40, -0.30, 0.86) @ R("y", -24), soft=30), gold)
    pl = curve([(0.62, 0.30, 0.66), (0.80, 0.42, 0.72), (0.92, 0.48, 0.56), (0.95, 0.56, 0.34), (0.94, 0.50, 0.14)], 9)
    f.add("Shell_pearl", join(*[flat(fb.gem(1)[0] * 0.062, fb.gem(1)[1]) .xf(T(*p)) for q in (pl, pl * [-1, 1, 1] + V(0, -0.72, 0)) for p in q]).xf(C), pearl)
    # ---- the owner, who would like you to look but not touch
    nk = tube(curve([(0, 0.94, -0.06), (0, 1.22, 0.02), (0, 1.44, 0.18)], 6), [0.26, 0.24, 0.23, 0.23, 0.24, 0.24], 11)
    f.add("Neck", nk, skin)
    b = Ball((0.39, 0.44, 0.36), 2.3)
    O = T(0, 1.62, 0.36)
    top, low = cut_geo(b.geo(20, 13), lambda x, y, z: z + 0.12)
    f.add("Head", top.xf(O), skin), f.add("Head_belly", low.xf(O), belly)
    pt = lambda x, z, l=1.0: (O @ np.append(onball(b, x, z, l), 1))[:3]
    eyes(f, (0.235, 0.26, 0.135), (0.62, 0.78, 0.14), 0.190, iris=(255, 150, 20), lid=0.36, tilt=10, lid_rgb=spot, look=(-0.02, 0.0), pupil=31, m=O)
    f.add("Mouth", line([pt(x, -0.105 + 0.55 * x * x + 0.10 * x) + V(0, 0.014, 0) for x in np.linspace(-0.25, 0.25, 11)], 0.022, 5), (20, 74, 66))
    f.add("Teeth", box(0.075, 0.03, 0.085, T(*(pt(-0.09, -0.155) + V(0, 0.012, 0)))), gold)
    f.add("Head_spot", join(*[b.spot(d, q, seg=8, rings=1).xf(O) for d, q in (((0, 0.1, 1), 0.20), ((0.35, -0.35, 1), 0.13), ((-0.35, -0.35, 1), 0.13), ((0, -0.7, 0.9), 0.13))]), spot)
    f.add("Head_spot", both(ell((0.055, 0, 0), (0.018, 0.012, 0.018), 6, 5).xf(T(0, 1.62 + 0.437, 0.36 + 0.03))), spot)
    # the key hangs round its neck, in plain sight
    f.add("Neck_key", join(ring(0.262, 0.020, frame(V(0, 1.18, -0.02), V(0, 0.92, 0.30)), 14, 4), ring(0.075, 0.024, T(0, 1.40, -0.26) @ R("z", 60) @ R("x", 90), 9, 4), bar((0, 1.40, -0.33), (0, 1.40, -0.58), 0.026, seg=4),
                           box(0.03, 0.10, 0.045, T(0, 1.45, -0.55)), box(0.03, 0.08, 0.04, T(0, 1.44, -0.47))), gold)
    # flippers
    for i, (x, y, s_, sw, ln) in enumerate(((0.72, 0.72, 1, -20, 1.12), (-0.72, 0.72, -1, -20, 1.12), (0.68, -0.90, 1, -54, 0.70), (-0.68, -0.90, -1, -54, 0.70))):
        d = unit(V(math.cos(rad(sw)), math.sin(rad(sw)), -0.24))
        bk = unit(V(0, -1, 0) - d * (V(0, -1, 0) @ d))
        big = i < 2
        u = np.linspace(0, 1, 9 if big else 5)
        mid = np.array([V(abs(x), y, -0.10) + d * ln * q + bk * ln * 0.34 * q ** 2 for q in u])
        wd = ln * np.interp(u, np.linspace(0, 1, 9), [0.15, 0.20, 0.235, 0.24, 0.225, 0.19, 0.14, 0.085, 0.012])
        for k in range(2 if big else 1):
            a_, z_ = ((0, 5), (4, 9))[k] if big else (0, 5)
            g = tube(mid[a_:z_], wd[a_:z_], 9, side=bk, flatten=0.34)
            sp = join(*[speck(mid[j] + V(0, 0, wd[j] * 0.31) + bk * o * wd[j], V(0, 0, 1), 0.075 * ln ** 0.5, 6, 0.3) for j in range(max(1, a_), min(8 if big else 4, z_)) for o in ((-0.36, 0.36) if j < 6 and big else (0,)) if not (k == 0 and j == 4 and big)])
            f.add(f"Flip{i + 1}_{k}", g if s_ > 0 else g.mirror(), skin)
            f.add(f"Flip{i + 1}_{k}_spot", sp if s_ > 0 else sp.mirror(), spot)
    f.add("Tail1_0", cone((0, -1.08, -0.08), (0, -1.52, -0.16), 0.16, 8), skin)


@fish("Stormwing Ray", "Epic", view="top", cam=-38, tilt=40, lod=0.92)
def stormwing(f):
    navy, deep, under, yellow, blue, cloud, cloud2 = (52, 66, 168), (24, 26, 88), (150, 176, 246), (255, 196, 0), (20, 160, 255), (176, 188, 232), (110, 122, 184)
    W, N = 1.95, 4
    lead = lambda u: 0.52 + 0.16 * math.sin(u * math.pi) - 0.80 * u ** 2.0
    lift = lambda u: 0.26 * u ** 1.7
    x_ = lambda u: 0.20 + (W - 0.20) * u
    # the back edge is torn into lightning: every stretch of the wing runs back to a point, then jumps forward
    cut = [(-0.62, -1.02), (-0.50, -1.08), (-0.52, -1.02), (-0.56, -0.62)]

    def wing_pt(k, w, c, side):
        """k = the stretch, w = 0..1 along it, c = 0 front .. 1 back"""
        u = (k + w) / N
        y0, (t0, t1) = lead(u), cut[k]
        back = t0 + (t1 - t0) * w
        y = y0 + (back - y0) * c
        tip = max(0.0, 1 - u) ** 0.55
        th = 0.25 * tip * math.sin(math.pi * min(1, c * (0.62 - y0 - 0.0) / 1.2 * 0 + c) ** 0.72) ** 0.8 * (1 - 0.35 * u)
        return V(x_(u), y, lift(u) - 0.05 * c * u + side * th * (1 if side > 0 else 0.55))
    ws, cs = np.linspace(0, 1, 5), np.linspace(0, 1, 9)
    for k in range(N):
        for side, nm, col in ((1, "", mix(navy, deep, k / 5)), (-1, "_belly" if k < 2 else "", under if k < 2 else mix(navy, deep, k / 5))):
            G = np.array([[wing_pt(k, w, c, side) for c in cs] for w in ws])
            v = G.reshape(-1, 3)
            fs = grid_faces(5, 9, False)
            n = smooth(v, fs)
            n = n if n[:, 2].sum() * side > 0 else -n
            g = Geo(v, n, fs)
            f.add(f"Wing1_{k}{nm}", g, col), f.add(f"Wing2_{k}{nm}", g.mirror(), col)
        # close both ends of the stretch: the jumps would show its inside
        for w, sx in ((0, -1), (1, 1)):
            if (k == N - 1 and w == 1):
                continue
            a = [wing_pt(k, w, c, 1) for c in cs] + [wing_pt(k, w, c, -1) for c in cs]
            g = flat(a, [t for i in range(8) for t in ((i, i + 1, 10 + i), (i, 10 + i, 9 + i))], out=np.repeat(V(sx, 0, 0)[None], 16, 0))
            f.add(f"Wing1_{k}", g, mix(navy, deep, k / 5)), f.add(f"Wing2_{k}", g.mirror(), mix(navy, deep, k / 5))
        # the torn edge burns blue
        ed = [wing_pt(k, w, 1.0, 1) for w in (0, 0.5, 1)] + ([wing_pt(k, 1, 0.80, 1), wing_pt(k + 1, 0, 1.0, 1)] if k < N - 1 else [])
        g = stick(ed, [0.028, 0.034, 0.040, 0.034, 0.028][:len(ed)], 5)
        f.add(f"Wing1_{k}_edge", g, blue, "n"), f.add(f"Wing2_{k}_edge", g.mirror(), blue, "n")
    # one huge stroke of lightning down each wing

    def on(u, c, l=0.0):
        u = min(max(u, 0.0), 0.9999)
        k = int(u * N)
        t0, t1 = cut[k]
        tip = max(0.0, 1 - u) ** 0.55
        y0 = lead(u)
        y = y0 + (-0.55 - y0) * c  # (measured against a straight back edge, so it does not jump)
        cc = min(1.0, max(0.0, (y - y0) / ((t0 + (t1 - t0) * (u * N - k)) - y0)))
        th = 0.25 * tip * math.sin(math.pi * cc ** 0.72) ** 0.8 * (1 - 0.35 * u)
        return V(x_(u), y, lift(u) - 0.05 * cc * u + th + l)
    h = Fish("x")
    bolt_on(h, lambda u, v, l: on(0.03 + 0.93 * u, 0.42 + v, l + 0.006), "bolt", yellow, n=3, amp=0.17, w=0.36, back=0.10, jog=0.07, taper=(1.1, 0.16), sub=4, rim=0.022, own=lambda u: f"{min(3, int((0.03 + 0.93 * u) * N))}_")
    for nm, gs in h.parts.items():
        k = nm.split("_")[0]
        g = join(*gs)
        f.add(f"Wing1_{k}_bolt", g, yellow, "n"), f.add(f"Wing2_{k}_bolt", g.mirror(), yellow, "n")
    # ---- the body
    top, low = loft([(-0.92, 0.0, 0.03, 0.03, 0.05), (-0.62, 0.03, 0.17, 0.11, 0.18), (-0.20, 0.05, 0.32, 0.19, 0.34), (0.25, 0.05, 0.36, 0.21, 0.41), (0.58, 0.04, 0.28, 0.17, 0.39), (0.76, 0.02, 0.12, 0.09, 0.27), (0.80, 0.02, 0.03, 0.03, 0.14)], 15, 22, 1.0, low=(188, 352))
    f.add("Head", top, navy), f.add("Head_belly", low, under)
    f.add("Horns", both(tube(curve([(0.28, 0.62, 0.02), (0.36, 0.88, 0.0), (0.30, 1.12, -0.05), (0.15, 1.18, -0.05)], 8), [0.11, 0.115, 0.11, 0.10, 0.085, 0.065, 0.042, 0.01], 8, side=(1, 0, 0))), deep)
    # it drags a scrap of the storm along on its shoulders
    pf = [((0, -0.06, 0.44), 0.25), ((0.25, -0.02, 0.36), 0.20), ((-0.25, 0.0, 0.36), 0.20), ((0.14, -0.30, 0.38), 0.22), ((-0.16, -0.30, 0.37), 0.21), ((0.0, -0.54, 0.24), 0.19)]
    f.add("Head_cloud", join(*[ell(c, (r_, r_, r_ * 0.86), 12, 8) for c, r_ in pf[:3]]), cloud)
    f.add("Head_cloud", join(*[ell(c, (r_, r_, r_ * 0.86), 11, 7) for c, r_ in pf[3:]]), cloud2)
    f.add("Crest_bolt", join(bolt((0.02, -0.02, 0.60), (0.16, -0.20, 1.16), 0.34, (0.7, 1, 0), n=2, amp=0.13, th=0.5, jog=0.12), bolt((0.22, 0.04, 0.48), (0.52, -0.04, 0.80), 0.34, (0.7, 1, 0), n=2, amp=0.13, th=0.5, jog=0.12), bolt((-0.22, 0.02, 0.48), (-0.48, -0.12, 0.88), 0.34, (-0.7, 1, 0), n=2, amp=0.13, th=0.5, jog=0.12)), yellow, "n")
    eyes(f, (0.35, 0.50, 0.17), (0.80, 0.44, 0.50), 0.185, iris=yellow, glow=True, lid=0.32, tilt=18, lid_rgb=deep, look=(0.06, 0.0), pupil=27)
    f.add("Mouth", line([(math.sin(t) * 0.20, 0.765 - 0.02 * math.sin(t) ** 2, 0.025 - 0.055 * math.cos(t)) for t in np.linspace(-1.25, 1.25, 9)], 0.024, 5), deep)
    f.add("Teeth", both(cone((0.12, 0.775, -0.005), (0.125, 0.79, -0.085), 0.026, 5, sharp=True)), WHITE)
    # the tail is a whip of lightning
    P = [V(0, -0.86, 0.02), V(0.13, -1.22, 0.05), V(-0.10, -1.26, 0.07), V(0.10, -1.70, 0.12), V(-0.12, -1.74, 0.14), V(0.02, -2.40, 0.20)]
    wd = [0.085, 0.095, 0.085, 0.080, 0.085, 0.004]
    f.add("Tail1_0", tube(np.array([(0, -0.74, 0.0), (0, -0.92, 0.02), (0.03, -1.02, 0.03)]), [0.10, 0.075, 0.06], 7), deep)
    for k, (i, j) in enumerate(((0, 2), (2, 4), (4, 5))):
        g = []
        for q in range(i, j):
            g.append(tube(np.array([P[q], (P[q] + P[q + 1]) / 2, P[q + 1]]), [wd[q], (wd[q] + wd[q + 1]) / 2, wd[q + 1]], 5, side=(0, 0, 1), flatten=1.0))
        f.add(f"Tail1_{k}_bolt", join(*g), yellow, "n")


# ------------------------------------------------------------------------------- Legendary
@fish("Ghost Galleon Whale", "Legendary", cam=-52, tilt=15, lod=0.56)
def galleon(f):
    skin, deep, belly, glow, wood, plank, sail, iron, haze = (40, 122, 124), (18, 62, 78), (176, 240, 214), (20, 255, 120), (126, 100, 84), (88, 66, 60), (170, 255, 214), (58, 62, 76), (110, 255, 180)
    b = Body([(0, 1.78, -0.06), (0, 1.10, -0.02), (0, 0.30, 0.02), (0, -0.55, 0.0), (0, -1.25, 0.04), (0, -1.95, 0.30)],
             [(0, 0.60, 0.46, 0.50), (0.12, 0.70, 0.56, 0.62), (0.28, 0.84, 0.66, 0.74), (0.48, 0.80, 0.62, 0.70), (0.68, 0.50, 0.44, 0.44), (0.86, 0.20, 0.22, 0.20), (1, 0.09, 0.10, 0.09)], square=0.95, nose=0.10)
    cuts = [0, 0.57, 0.70, 0.84, 1.0]
    dusk = lambda k: mix(skin, deep, (0, 0.25, 0.55, 0.85)[k])
    body(f, b, cuts, dusk, belly, limb="SpineV1", first="Head", rings=4, nb=15, nl=7, low=200, poke=0.0, rings0=12)
    # ---- a face that has seen every storm there ever was
    f.add("Head_groove", join(*[stick([b.pt(t, d, 1.006) for t in np.linspace(0.05, 0.42, 6)], 0.017, 3) for d in (224, 250, 290, 316)]), (96, 176, 160))
    sm = [b.pt(t, 180 + 22 - 24 * math.sin(max(0, (t - 0.09)) * 7.5), 1.01) for t in np.linspace(0.19, 0.012, 8)]
    sm = sm + [V(-p[0], p[1], p[2]) for p in sm[::-1]]
    f.add("Mouth", stick(sm, 0.030, 5), (10, 44, 58))
    eyes(f, b.pt(0.185, 13, 0.94), (0.95, 0.30, 0.06), 0.200, iris=glow, glow=True, white=(14, 40, 48), lid=0.30, tilt=-12, lid_rgb=deep, look=(0.10, 0.02), pupil=24, iris_deg=52)
    # white scars and barnacles
    f.add("Head_scar", join(*[line([b.pt(0.10 + 0.02 * i, 150 - 9 * i, 1.004), b.pt(0.135 + 0.02 * i, 143 - 9 * i, 1.012), b.pt(0.17 + 0.02 * i, 141 - 9 * i, 1.004)], 0.016, 3) for i in range(3)]), belly)
    f.add("Head_scar", join(*[lathe([(q, -0.02), (q * 0.62, q * 0.8), (q * 0.36, q * 0.8), (0, q * 0.4)], 6, frame(b.pt(t, d, 1.0), b.nrm(t, d)), soft=20) for t, d, q in ((0.03, 66, 0.075), (0.055, 48, 0.055), (0.045, 88, 0.06), (0.24, 200, 0.07), (0.05, 122, 0.06))]), belly)
    # ghost fire shines out between its ribs
    for s in (0, 1):
        for i in range(5):
            t = 0.36 + 0.062 * i
            f.add(f"{b.names[b.seg(cuts, t)]}_glow", stroke(lambda u, v, l: b.pt(u, v if not s else 180 - v, 1.0) + b.nrm(u, v if not s else 180 - v) * l, [(t + 0.020 * math.sin(q * 3), 24 - 58 * q) for q in np.linspace(0, 1, 6)], np.array([0.002, 0.011, 0.014, 0.013, 0.009, 0.001]), 0.022, step=99), glow, "n")
    # ---- the galleon that never came home
    st = [(-0.62, 0.40, 1.50, 0.40), (-0.40, 0.45, 1.36, 0.36), (-0.12, 0.47, 1.14, 0.34), (0.25, 0.45, 1.10, 0.34), (0.62, 0.35, 1.16, 0.36), (0.92, 0.18, 1.28, 0.44), (1.10, 0.03, 1.40, 0.62)]
    lv = (1.0, 0.72, 0.42, 0.0)
    wl = (1.0, 1.06, 1.0, 0.62)
    hp = lambda i, j, s, g=1.0: V(s * st[i][1] * wl[j] * g, st[i][0], st[i][3] + (st[i][2] - st[i][3]) * lv[j])
    for j in range(3):
        for s in (1, -1):
            v = [hp(i, j, s) for i in range(7)] + [hp(i, j + 1, s) for i in range(7)]
            keep = [i for i in range(6) if not (j == 1 and s < 0 and i == 3) and not (j == 1 and s > 0 and i == 2)]  # (a plank is missing on either side)
            f.add("Head_hull", flat(v, [t for i in keep for t in ((i, i + 1, 8 + i), (i, 8 + i, 7 + i))], centre=V(0, 0.2, 0.8)), wood if j != 1 else plank)
    f.add("Head_hold", ell((0, 0.14, 0.76), (0.40, 0.52, 0.25), 12, 7), glow, "n")
    # deck, stern, rails
    dk = [hp(i, 0, s, 0.98) - V(0, 0, 0.10) for i in range(7) for s in (1, -1)]
    f.add("Head_hull", flat(dk, [t for i in range(6) for t in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))], out=np.repeat(V(0, 0, 1)[None], 12, 0)), plank)
    f.add("Head_hull", flat([hp(0, j, s) for j in range(4) for s in (1, -1)], [t for j in range(3) for t in ((2 * j, 2 * j + 1, 2 * j + 3), (2 * j, 2 * j + 3, 2 * j + 2))], out=np.repeat(V(0, -1, 0)[None], 6, 0)), wood)
    rail = []
    for s in (1, -1):
        rail.append(stick([hp(i, 0, s, 1.02) for i in range(7)], 0.036, 4))
        rail.append(stick([hp(i, 2, s, 1.03) for i in range(7)], 0.026, 4))
        rail += [bar(hp(i, 0, s) + V(0, 0, 0.0), hp(i, 0, s) + V(0, 0, 0.15), 0.020) for i in (0, 1)]
        rail.append(stick([hp(0, 0, s) + V(0, 0, 0.15), hp(1, 0, s) + V(0, 0, 0.15)], 0.024, 4))
    rail.append(stick([hp(0, 0, 1) + V(0, 0, 0.15), hp(0, 0, -1) + V(0, 0, 0.15)], 0.028, 4))
    f.add("Head_rail", join(*rail), plank)
    win = [box(0.13, 0.03, 0.16, T(x, -0.625 + 0.0, z)) for x in (-0.22, 0.0, 0.22) for z in (1.22,)] + [box(0.13, 0.03, 0.13, T(x, -0.622, 0.94)) for x in (-0.22, 0.0, 0.22)]
    win += [box(0.03, 0.13, 0.13, T(s * 0.435, -0.50, 1.24)) for s in (1, -1)]
    pc = [box(0.05, 0.12, 0.12, T(s * (0.478 if y < 0.4 else 0.40), y, z)) for s in (1, -1) for y, z in ((-0.30, 0.98), (0.02, 0.92), (0.48, 0.96)) if not (s < 0 and y == 0.48) and not (s > 0 and y == 0.02)]
    f.add("Head_window", join(*win, *pc), glow, "n")
    f.add("Head_iron", join(*[bar((s * 0.47, y, z), (s * 0.66, y, z + 0.01), 0.045, 0.040, 6) for s in (1, -1) for y, z in ((-0.30, 0.98), (0.02, 0.92)) if not (s > 0 and y == 0.02)]), iron)
    # masts, yards, bowsprit, crow's nest
    masts = [(0.62, 1.05, 2.30, 0.045), (0.08, 1.0, 2.72, 0.052), (-0.42, 1.2, 2.16, 0.040)]
    wd = [bar((0, y, z0), (0, y - 0.06, z1), r, r * 0.55, 6) for y, z0, z1, r in masts]
    wd.append(bar((0, 0.98, 1.28), (0, 1.62, 1.66), 0.048, 0.020, 6))
    wd.append(lathe([(0.07, 0), (0.13, 0.10), (0.10, 0.10), (0, 0.03)], 8, T(0, 0.03, 2.36), soft=20))
    sails = [(0.62, 2.12, 0.70, 0.62, 3), (0.08, 2.30, 0.92, 0.80, 7), (0.08, 2.64, 0.50, 0.26, 5), (-0.42, 2.04, 0.60, 0.52, 11)]
    for y, z, w, h, sd in sails:
        yy = y - 0.05
        wd.append(bar((-w / 2 - 0.06, yy + 0.05, z), (w / 2 + 0.06, yy + 0.05, z), 0.026, seg=5))
        r = random.Random(sd)
        nx = 9
        G = []
        hole = r.randrange(2, 6)
        for q in (0.0, 0.35, 0.70, 1.0):
            row = []
            for i in range(nx):
                u = i / (nx - 1) * 2 - 1
                ln = h * (1 if q < 0.99 else (0.80 + (0.26 if i % 2 == 0 else -0.10) + r.uniform(-0.08, 0.08)))
                row.append(V(u * w / 2 * (1 - 0.10 * math.sin(q * math.pi)), yy + 0.05 + 0.24 * math.sin(min(q, 0.9) / 0.9 * math.pi * 0.62) * (1 - 0.55 * u * u) * h ** 0.5, z - ln * q))
            G.append(row)
        G = np.array(G)
        fs = grid_faces(4, nx, False)
        fs = np.array([t for i, t in enumerate(fs) if i // 2 not in (8 + hole, 8 + hole + 1, 16 + (hole + 4) % 8)])  # (shot through)
        for sg in (1, -1):
            f.add("Head_sail", flat(G.reshape(-1, 3) + V(0, 0.010 * sg, 0), fs, out=np.repeat(V(0, sg, 0)[None], len(fs), 0)), sail, "t20")
    f.add("Head_rail", join(*wd), plank)
    # ropes, and a pennant with no country
    rp = [((0, 0.02, 2.62), (0, 1.58, 1.64)), ((0, 0.56, 2.26), (0, 1.40, 1.53)), ((0, 0.02, 2.62), (0, -0.60, 1.62))] + [((0, y - 0.05, z), (s * 0.44, y - 0.2, 1.16)) for s in (1, -1) for y, z in ((0.62, 2.20), (0.08, 2.36))]
    f.add("Head_iron", join(*[bar(p, q, 0.011, seg=3) for p, q in rp]), iron)
    f.add("Head_flag", rag((0, 0.02, 2.72), V(0, -1, 0.10), V(0, 0, 1), np.linspace(-16, 16, 3), [0.46, 0.34, 0.50], width=0.20, tear=0.3, seed=2, th=0.02, vs=3), glow, "n")

    # the stern lantern
    f.add("Head_iron", join(bar((0, -0.62, 1.60), (0, -0.74, 1.84), 0.022, seg=4), lathe([(0.08, 0), (0.08, 0.03), (0, 0.03)], 6, T(0, -0.76, 1.78), soft=10), lathe([(0.09, 0), (0, 0.08)], 6, T(0, -0.76, 1.99), soft=10)), iron)
    f.add("Head_window", ell((0, -0.76, 1.90), (0.065, 0.065, 0.10), 7, 5), glow, "n")
    # chains hold the two of them together, an anchor hangs down like an earring
    def link(m, r=0.080, w=0.052, th=0.030):
        """one link: a flat ring with six corners"""
        a = np.arange(6) * TAU / 6 + math.pi / 2
        v = [(math.cos(x) * w * k, math.sin(x) * r * k, z) for k, z in ((1.0, 0), (0.46, th), (0.46, -th)) for x in a]
        return flat(v, [t for q in range(3) for i in range(6) for t in ((q * 6 + i, q * 6 + (i + 1) % 6, (q + 1) % 3 * 6 + (i + 1) % 6), (q * 6 + i, (q + 1) % 3 * 6 + (i + 1) % 6, (q + 1) % 3 * 6 + i))],
                    out=np.repeat(np.array([(math.cos((i + 0.5) * TAU / 6 + math.pi / 2) * k, math.sin((i + 0.5) * TAU / 6 + math.pi / 2) * k, z) for k, z in ((0.5, 1), (-1, 0), (0.5, -1)) for i in range(6)]), 2, 0)).xf(m)

    def chain(P):
        d = np.gradient(P, axis=0)
        return [link(frame(p, unit(np.cross(q, V(0.3, 0.2, 1) if i % 2 else V(1, 0.3, 0.1))), q)) for i, (p, q) in enumerate(zip(P, d))]
    ch = []
    for t in (0.255, 0.475):
        for a0, a1 in ((50, -26), (130, 206)):
            ch += chain(np.array([b.pt(t, a, 1.035) for a in np.linspace(a0, a1, 5)]))
    A = b.pt(0.255, 206, 1.05)
    ch += chain(np.array([A + V(-0.02, 0, -0.10 - 0.13 * i) for i in range(3)]))
    f.add("Head_chain", join(*ch), (128, 140, 150))
    Z = A + V(-0.02, 0, -0.44)
    c = np.linspace(rad(205), rad(335), 9)
    f.add("Head_chain", join(ring(0.055, 0.02, T(*Z) @ R("y", 90), 8, 4), bar(Z - V(0, 0, 0.05), Z - V(0, 0, 0.50), 0.034, seg=5), bar(Z + V(0, -0.14, -0.13), Z + V(0, 0.14, -0.13), 0.026, seg=5),
                             stick([Z + V(0, math.cos(x) * 0.27, -0.28 + math.sin(x) * 0.25) for x in c], [0.012, 0.028, 0.036, 0.040, 0.042, 0.040, 0.036, 0.028, 0.012], 5),
                             *[cone(Z + V(0, s * 0.20, -0.37), Z + V(0, s * 0.27, -0.26), 0.065, 4, sharp=True) for s in (1, -1)]), (128, 140, 150))
    # torn flippers and flukes that fade into light
    q = b.pt(0.38, -26, 0.92)
    i, o = rag(q, unit(V(0.86, -0.42, -0.24)), unit(V(-0.30, -0.95, 0.0)), np.linspace(-10, 58, 5), [1.06, 1.10, 0.90, 0.80, 0.52], width=0.40, tear=0.24, seed=3, bend=(0, 0, -0.14), split=0.78, th=0.07, vs=2)
    pair(f, "Fin_pectoral", i, dusk(1)), pair(f, "Fin_pectoral_glow", o, glow, "n")
    e = b.c(0.97)
    i, o = rag(e, unit(V(0.76, -0.60, 0.16)), unit(V(-0.60, -0.74, 0.1)), np.linspace(-26, 46, 5), [1.14, 1.10, 0.86, 0.80, 0.50], width=0.18, tear=0.26, seed=5, split=0.76, th=0.06, vs=2)
    f.add("SpineV1_2", both(i), dusk(3)), f.add("SpineV1_2_glow", both(o), glow, "n")


# ------------------------------------------------------------------------------- Mythic
@fish("Thunder Drake", "Mythic", cam=-50, tilt=12, lod=0.62)
def drake(f):
    navy, deep, belly, yellow, blue, cloud, cloud2, steel = (54, 70, 170), (24, 26, 86), (156, 196, 255), (255, 196, 0), (20, 160, 255), (196, 206, 242), (120, 132, 194), (232, 238, 255)
    b = Body([(0, 0.16, 0.86), (0, -0.14, 0.56), (0, -0.46, 0.10), (0, -0.92, -0.18), (0, -1.48, -0.08), (0, -1.98, 0.26), (0, -2.46, 0.40), (0, -2.98, 0.14)],
             [(0, 0.29, 0.31, 0.29), (0.13, 0.33, 0.35, 0.34), (0.32, 0.42, 0.43, 0.42), (0.55, 0.34, 0.35, 0.33), (0.80, 0.19, 0.20, 0.19), (1, 0.08, 0.09, 0.08)])
    NS = 7
    cuts = cuts_of(NS)
    body(f, b, cuts, lambda k: mix(navy, deep, k / 8), belly, armor=0.05, nb=11, nl=5, rings=3)
    m = headmat(b, 2, 1.22)
    dragon_head(f, m, navy, belly, snout=1.0, wide=1.06, gape=20, iris=yellow, glow=True, eyesize=0.215, lid=0.40, tilt=20, slit=0.55, fang=1.3, ntooth=5, tooth=WHITE, mouth=(255, 190, 0), mouth_mat="n", nostril=blue, look=(0.10, 0.0))
    # horns: two strokes of lightning, straight out of the sky
    hz = V(0.24, -0.04, 0.34)
    f.add("Horns", both(join(ell(hz, (0.12, 0.12, 0.10), 8, 6), horn([(0.36, -0.10, 0.10), (0.56, -0.34, 0.06), (0.74, -0.44, 0.20)], 0.075, 5, 5))).xf(m), steel)
    f.add("CrestGlow", both(join(bolt(hz, (0.60, -0.70, 1.26), 0.235, (0.8, 0.9, 0.2), n=3, amp=0.12, th=0.5, jog=0.09), bolt((0.14, 0.10, 0.36), (0.20, -0.02, 0.76), 0.26, (0.7, 0.9, 0), n=2, amp=0.13, th=0.5, jog=0.1))).xf(m), yellow, "n")
    # a thunderhead for a mane
    pf = [((0.36, -0.20, 0.20), 0.21), ((0.20, -0.36, 0.42), 0.21), ((0.42, -0.38, -0.02), 0.20), ((0.36, -0.60, 0.26), 0.18), ((0.30, -0.26, -0.26), 0.18)]
    f.add("Crest", both(join(*[ell(c, (r, r * 1.1, r), 10, 7) for c, r in pf[:3]])).xf(m), cloud)
    f.add("Crest", both(join(*[ell(c, (r, r * 1.1, r), 10, 7) for c, r in pf[3:]])).xf(m), cloud)
    f.add("Whisker", both(stick([(0.20, 0.84, 0.05), (0.44, 0.96, 0.14), (0.40, 0.80, 0.16), (0.66, 0.74, 0.26), (0.62, 0.56, 0.26), (0.88, 0.40, 0.40)], [0.030, 0.034, 0.030, 0.028, 0.024, 0.004], 4)).xf(m), blue, "n")
    # lightning runs down both flanks
    for s in (1, -1):
        at = lambda u, v, l, s=s: b.pt(0.05 + 0.92 * u, (22 + v) if s > 0 else 180 - (22 + v), 1.02 + l)
        bolt_on(f, at, "_blue", blue, n=6, amp=20, w=30, back=0.0007, jog=0.025, taper=(1.0, 0.45), own=lambda u: b.names[b.seg(cuts, 0.05 + 0.92 * u)], sub=2, rim=0.10)
    # spines like splinters of the sky
    for i, t in enumerate((0.10, 0.205, 0.315, 0.43, 0.545, 0.66, 0.77, 0.88)):
        p = b.pt(t, 90, 0.86)
        n = unit(b.nrm(t, 90) + b.back(t) * 0.55)
        h = float(np.interp(t, [0, 0.3, 0.6, 1], [0.44, 0.66, 0.50, 0.26]))
        f.add(f"{b.names[b.seg(cuts, t)]}_blue", bolt(p, p + n * h, 0.42, (1, 0, 0), n=2, amp=0.13, th=0.5, jog=0.10), blue, "n")
    # wings: bones of light, with a sheet of rain between them
    root = b.pt(0.25, 34, 0.86)
    dirs = [((0.50, 0.02, 1.0), 2.15), ((0.78, -0.50, 0.96), 2.15), ((0.86, -0.95, 0.62), 1.95), ((0.76, -1.20, 0.22), 1.50)]
    rays, bones = [], []
    for i, (d, ln) in enumerate(dirs):
        d = unit(V(*d))
        p = root + V(0.02 * i, 0.10 - 0.13 * i, -0.03 * i)
        rays.append((p, p + d * ln, p + d * ln * 0.5 + V(0.03, 0.10, 0.12)))
    nw = unit(V(-0.35, 0.60, 0.72))
    w1, w2 = fin(rays, nw, th=0.02, notch=0.60, vs=5, web=0.5, split=0.78)
    for i, (p, q, c) in enumerate(rays):
        k = np.linspace(0, 1, 8)
        mid = np.array([p * (1 - x) ** 2 + 2 * c * x * (1 - x) + q * x * x for x in k])
        side = unit(np.cross(q - p, nw))
        P = [mid[0]]
        for j in range(1, 7):
            P.append(mid[j] + side * (0.095 if j % 2 else -0.095) + (q - p) * (0.035 if j % 2 else -0.035))
        P.append(q)
        if i:  # (only the leading edge is a bolt: behind the others lies the sheet)
            P = mid
        bones.append(stick(P, np.array([0.085, 0.085, 0.078, 0.070, 0.062, 0.052, 0.040, 0.004]) * (1.0 if i == 0 else 0.72), 4))
    pair(f, "Fin_wing", w1, (40, 74, 176)), pair(f, "Fin_wing_tip", w2, blue, "n")
    pair(f, "Fin_wing_bone", join(*bones), yellow, "n")
    # it carries its own thunderbolt
    for s in (1, -1):
        sh, el, w = b.pt(0.27, -30 if s > 0 else 210, 0.85), None, None
        el = sh + V(0.34 * s, 0.06, -0.26)
        w = el + V(0.10 * s, 0.42, 0.06)
        f.add("Claw", tube(curve([sh, el, w], 6), np.linspace(0.135, 0.085, 6), 7), navy)
        f.add("Claw", ell(w, 0.115, 8, 6), navy)
        f.add("Claw", join(*[horn([w + V(0.02 * s, 0.03, 0.02) + V(x, 0, 0), w + V(x * 1.6, 0.16, 0.07), w + V(x * 1.8, 0.20, -0.07)], 0.045, 5, 5) for x in (-0.07, 0.0, 0.07)]), steel)
    w = b.pt(0.27, 210, 0.85) + V(-0.44, 0.60, -0.20)
    f.add("Claw_bolt", bolt(w + V(-0.02, -0.72, 0.42), w + V(0.02, 0.98, -0.46), 0.26, (0.9, 0.3, 0.3), n=3, amp=0.10, th=0.6, jog=0.09, taper=(0.7, 0.0)), yellow, "n")
    # the tail splits like a strike
    e, d, up = b.c(0.985), b.back(0.98), b.up(0.98)
    for a, ln, col in ((36, 0.96, yellow), (-36, 0.96, yellow), (0, 0.74, blue)):
        q = e + (d * math.cos(rad(a)) + up * math.sin(rad(a))) * ln
        f.add("Spine1_6_" + ("bolt" if a else "blue"), bolt(e - d * 0.04, q, 0.30, (1 if a >= 0 else -1, 0, 0), n=2, amp=0.13, th=0.5, jog=0.10), col, "n")


def ribbon_on(at, pts, w):
    """a painted crack: every point of the line on the skin, w = half its width as a length"""
    p = np.array([at(*q, 0.0) for q in pts])
    n = np.array([unit(at(*q, 0.3) - at(*q, 0.0)) for q in pts])
    s = np.cross(n, np.gradient(p, axis=0))
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    w = np.array(w)[:, None]
    v = np.stack([p + s * w - n * 0.012, p + n * 0.026, p - s * w - n * 0.012], 1)
    return Geo(v.reshape(-1, 3), np.repeat(n, 3, 0), grid_faces(len(p), 3, False))


def scallop_fan(root, out, up, angs, lens, sub=4, dip=0.11, cup=0.16, rib=(0.046, 0.028), hem=(0.060, 0.030)):
    """A shell-like fin: a smooth skin with one round lobe per rib. Returns (skin, gold) = the two-sided skin, and its
    ribs with the hem that joins them. angs = degrees from `out` toward `up`; hem = (half width, half thickness)."""
    root, out = np.asarray(root, float), unit(np.asarray(out, float))
    up = np.asarray(up, float)
    up = unit(up - out * (out @ up))
    nrm = np.cross(out, up)
    n = len(angs)
    u = np.linspace(0, n - 1, (n - 1) * sub + 1)
    a = np.radians(np.interp(u, range(n), angs))
    ln = np.interp(u, range(n), lens) * (1 - dip * (2 * np.abs(u - np.round(u))) ** 2)
    d = out * np.cos(a)[:, None] + up * np.sin(a)[:, None]
    at = lambda i, q: root + d[i] * (ln[i] * q) - nrm * cup * (ln[i] * q) ** 2
    rows = (0.0, 0.55, 1.0)
    grid = np.array([[at(i, q) for i in range(len(u))] for q in rows]).reshape(-1, 3)
    fs = grid_faces(len(rows), len(u), False)
    skin = []
    for s in (1, -1):
        N = smooth(grid, fs)
        N *= np.where(N @ nrm * s < 0, -1.0, 1.0)[:, None]
        skin.append(Geo(grid + nrm * 0.008 * s, N, fs))

    def rod(p, wide, thick):  # four soft sides, broad in the plane of the fin and slim across it
        t = np.gradient(p, axis=0)
        w = np.cross(t, nrm)
        w /= np.linalg.norm(w, axis=1, keepdims=True)
        h = np.cross(w, t)
        h /= np.linalg.norm(h, axis=1, keepdims=True)
        wide, thick = (np.broadcast_to(np.asarray(k, float), len(p))[:, None] for k in (wide, thick))
        v = np.stack([p + w * wide, p + h * thick, p - w * wide, p - h * thick], 1).reshape(-1, 3)
        f = grid_faces(len(p), 4, True)
        return Geo(v, smooth(v, f, np.repeat(p, 4, 0)), f)
    ends = np.append(np.append(0.15, np.ones(len(u) - 2)), 0.15)  # (the hem closes to a point at both ends)
    gold = [rod(np.array([at(i, 0.985) for i in range(len(u))]), hem[0] * ends, hem[1] * ends)]
    for i in range(0, len(u), sub):
        k = np.array([rib[0], (rib[0] + rib[1]) / 2, rib[1]])
        gold.append(rod(np.array([at(i, q) for q in (0.0, 0.5, 0.97)]), k, k))
    return join(*skin), join(*gold)


@fish("Atlantean Sea Dragon", "Mythic", cam=-48, tilt=11, lod=0.47)
def atlantean(f):
    marble, shade_, gold, teal, aqua, deep, amber = (250, 247, 240), (206, 212, 226), (255, 194, 36), (0, 150, 166), (0, 224, 255), (0, 84, 112), (232, 150, 24)
    b = Body([(0, 0.18, 1.02), (0, -0.10, 0.74), (0, -0.34, 0.24), (0, -0.82, -0.20), (0, -1.42, -0.16), (0, -1.94, 0.22), (0, -2.42, 0.34), (0, -2.92, 0.02)],
             [(0, 0.28, 0.30, 0.28), (0.13, 0.31, 0.33, 0.32), (0.34, 0.41, 0.42, 0.41), (0.56, 0.34, 0.35, 0.33), (0.80, 0.20, 0.21, 0.20), (1, 0.10, 0.11, 0.10)])
    NS = 7
    cuts = cuts_of(NS)
    body(f, b, cuts, marble, teal, nb=11, nl=5, rings=3, low=208)
    # its belly is a mosaic: broad tiles in the colours of the old sea
    for k in range(NS):
        for i in range(3):
            t0, t1 = cuts[k] + (cuts[k + 1] - cuts[k]) * (i + 0.07) / 3, cuts[k] + (cuts[k + 1] - cuts[k]) * (i + 0.93) / 3
            for j, (a0, a1) in enumerate(((213, 250), (254, 286), (290, 327))):
                tm = (t0 + t1) / 2
                f.add(f"Spine1_{k}_" + ("gold" if (i + j + k) % 3 == 0 else "tile"), tile([b.pt(t0, a0), b.pt(t0, a1), b.pt(t1, a1), b.pt(t1, a0)], b.nrm(tm, (a0 + a1) / 2), 0.026), gold if (i + j + k) % 3 == 0 else (60, 214, 214))
    # one clean wave of gold inlay along each flank, unbroken from segment to segment
    tt = np.linspace(0, 1, 4 * NS + 1)
    for s in (1, -1):
        dg = [90 - s * (62 + 13 * math.sin(TAU * t * NS / 2)) for t in tt]
        p, nr = np.array([b.pt(t, a) for t, a in zip(tt, dg)]), np.array([b.nrm(t, a) for t, a in zip(tt, dg)])
        w = np.cross(nr, np.gradient(p, axis=0))
        w *= np.interp(tt, [0, 0.3, 1], [0.030, 0.036, 0.022])[:, None] / np.linalg.norm(w, axis=1, keepdims=True)
        v = np.stack([p + nr * 0.016 + w, p + nr * 0.016 - w], 1)
        for k in range(NS):
            q = slice(int(np.argmin(abs(tt - cuts[k]))), int(np.argmin(abs(tt - cuts[k + 1]))) + 1)
            f.add(f"Spine1_{k}_gold", Geo(v[q].reshape(-1, 3), np.repeat(nr[q], 2, 0), grid_faces(q.stop - q.start, 2, False)), gold)
    m = headmat(b, 0, 1.24)
    dragon_head(f, m, marble, shade_, snout=0.92, wide=1.02, gape=9, iris=aqua, glow=True, eyesize=0.215, lid=0.30, tilt=2, slit=0.75, fang=0.9, ntooth=3, tooth=gold, lid_rgb=shade_, nostril=gold, look=(0.10, 0.0))
    # horns: the scrolls of a temple column
    q = np.linspace(0, 1, 21)
    sc, sr = np.radians(72 + 600 * q), 0.245 * (1 - 0.86 * q ** 1.15)
    scroll = Geo(np.stack([np.cos(sc) * sr, np.sin(sc) * sr, 0.13 * q], 1), np.zeros((21, 3)), np.zeros((0, 3), int)).xf(frame(V(0.44, -0.03, 0.50), V(1, 0.45, 0.10), V(0, 0, 1))).v
    g = stick(np.vstack([[(0.11, 0.10, 0.32), (0.17, 0.13, 0.49), (0.28, 0.11, 0.64)], scroll]), np.append([0.074, 0.070, 0.066], 0.064 - 0.036 * q), 6)
    f.add("Horns", both(g).xf(m), gold)
    f.add("Jewel", both(ell(scroll[-1] + V(0.02, 0.01, 0.0), 0.066, 8, 6)).xf(m), aqua, "n")
    # behind the head a great scallop opens: the throne of the sea
    M = m @ T(0, -0.24, 0.10) @ R("x", 20)
    n = 11
    an = np.linspace(-28, 208, n)
    ln = 1.02 + 0.18 * np.sin(np.radians(np.linspace(0, 180, n)))
    i, o = fan((0, 0, 0), V(1, 0, 0), V(0, 0, 1), an, ln, width=0.0, bend=(0, 0.16, 0), notch=0.93, th=0.075, web=0.18, vs=2, split=0.80)
    i.v[np.hypot(i.v[:, 0], i.v[:, 2]) < 1e-6, 1] = 0  # the flutes meet in one point, so no gaps open between them
    i = facet(i)
    f.add("Crest", i.xf(M), marble), f.add("Horns", o.xf(M), gold)
    f.add("Jewel", join(*[octa((math.cos(rad(a)) * (l_ + 0.05), 0.16 * (l_ + 0.05) ** 2, math.sin(rad(a)) * (l_ + 0.05)), 0.09, 0.115) for a, l_ in zip(an, ln)]).xf(M), aqua, "n")
    # a statue's beard, curl by curl, and a laurel
    bd = []
    for x, y, z, l_ in ((0.0, 0.60, -0.27, 0.62), (0.13, 0.52, -0.27, 0.52), (0.24, 0.38, -0.25, 0.42)):
        c = curve([(x, y, z), (x * 1.3, y + 0.05, z - l_ * 0.45), (x * 1.4, y - 0.08, z - l_ * 0.85), (x * 1.4, y - 0.02, z - l_), (x * 1.4, y + 0.06, z - l_ * 0.90)], 7)
        g = stick(c, np.array([0.075, 0.088, 0.084, 0.074, 0.060, 0.045, 0.004]), 5)
        bd.append(g if x == 0 else both(g))
    f.add("Head_belly", join(*bd).xf(m), shade_)
    f.add("Horns", both(ribbon([(0.17, 0.78, 0.04), (0.42, 0.92, 0.10), (0.60, 0.68, -0.04), (0.78, 0.36, 0.06)], 0.036, 6, 5)).xf(m), gold)
    # collar: the capital of a column
    t = 0.085
    K = frame(b.c(t), b.back(t))
    f.add("Horns", ring(0.350, 0.055, K, 12, 5), gold)
    f.add("Jewel", crystal(b.pt(t, 270, 1.10) + V(0, 0, 0.0), b.pt(t, 270, 1.10) + unit(b.nrm(t, 270)) * 0.26, 0.10, 6, 0.4), aqua, "n")
    # a frieze of waves down its back
    for k in range(NS):
        for u in ((0.28, 0.78) if k < 6 else (0.35,)):
            t = cuts[k] + (cuts[k + 1] - cuts[k]) * u
            p, up, bk = b.pt(t, 90, 0.90), b.nrm(t, 90), b.back(t)
            h = float(np.interp(t, [0, 0.35, 0.7, 1], [0.24, 0.36, 0.28, 0.15]))
            c = [p + (up * z - bk * y) * h for y, z in ((-0.55, 0.0), (-0.40, 0.62), (0.05, 1.05), (0.46, 0.98), (0.56, 0.66), (0.34, 0.54))]
            f.add(f"Spine1_{k}_" + ("gold" if u < 0.5 else "tile"), tube(curve(c, 6), h * np.array([0.34, 0.33, 0.27, 0.20, 0.15, 0.01]), 5, side=(1, 0, 0), cap=False), gold if u < 0.5 else (60, 214, 214))
    # side fins like the crest: a marble shell on five gold ribs with a round gold hem, set on the shoulder with a gem
    t = 0.27
    root = b.pt(t, 8, 0.90)
    skin, rim = scallop_fan(root, (0.62, -0.74, 0.16), (-0.10, 0.10, 1), (-44, -19, 6, 31, 56), (0.88, 1.08, 1.16, 1.07, 0.86))
    for s, tag in ((1, "R"), (-1, "L")):
        for g, col in ((skin, marble), (rim, gold)):
            f.add(f"Fin_pectoral_{tag}", g if s > 0 else g.mirror(), col)
    f.add(f"Spine1_{b.seg(cuts, t)}_gem", both(octa(root + V(0.07, 0, 0.0), 0.12, 0.15)), aqua, "n")
    for a_, b_ in (("Head_lid", "Head_belly"), ("Teeth", "Horns"), ("Head_nostril", "Horns")):
        for k in [k for k in f.parts if k.startswith(a_)]:
            f.parts.setdefault(k.replace(a_, b_, 1), []).extend(f.parts.pop(k))
    # and at the end of it all, the trident
    e, d, up = b.c(0.985), b.back(0.985), b.up(0.985)
    P = lambda y, z, x=0.0: e + d * y + up * z + V(x, 0, 0)
    tr = [stick([P(-0.04, 0), P(0.42, 0)], [0.10, 0.060], 6), ell(P(0.40, 0), (0.12, 0.12, 0.12), 8, 6), stick([P(0.40, 0), P(0.74, 0)], [0.060, 0.050], 6), cone(P(0.72, 0), P(1.18, 0), 0.125, 4, sharp=True)]
    for s in (1, -1):
        tr += [stick(curve([P(0.40, 0), P(0.44, 0.20 * s), P(0.56, 0.36 * s), P(0.76, 0.36 * s)], 7), 0.052, 6), cone(P(0.72, 0.36 * s), P(1.06, 0.40 * s), 0.105, 4, sharp=True), cone(P(0.80, 0.42 * s), P(0.64, 0.56 * s), 0.055, 4, sharp=True)]
    f.add("Spine1_6_gold", join(*tr), gold)
    f.add("Spine1_6_gem", ell(P(0.40, 0), (0.15, 0.07, 0.07), 8, 6), aqua, "n")


# ------------------------------------------------------------------------------- Secret
def frames_(p):
    d = np.gradient(p, axis=0)
    return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)


def octa(p, x, z):
    """the smallest gem there is"""
    v = np.array([(x, 0, 0), (0, x, 0), (-x, 0, 0), (0, -x, 0), (0, 0, z), (0, 0, -z)]) + np.asarray(p, float)
    return flat(v, [(i, (i + 1) % 4, e) for i in range(4) for e in (4, 5)], centre=np.asarray(p, float))


def coil(path, r, k=60, seg=12, low=lambda t: (150, 285), wide=1.08):
    """A body lying in rings: a tube whose back stays on top. Returns (back, saddles, belly, at) with at(t, degrees, grow);
    90 = the ridge of the back, 0 = the outside of the ring. low = the degrees that belong to the belly."""
    P = curve(path, 300)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    ts = np.linspace(0, 1, 201)
    P = np.stack([np.interp(ts * d[-1], d, P[:, i]) for i in range(3)], 1)
    D = np.gradient(P, axis=0)
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    # the ridge points up where the body lies flat, and backwards where the neck stands up
    U = np.array([unit(V(0, 0, 1) * (1 - abs(q[2])) ** 0.7 + V(0, -1, 0.0) * abs(q[2]) ** 1.5 - 0 * q) for q in D])
    ke = np.ones(17) / 17
    U = np.stack([np.convolve(np.pad(U[:, i], 8, mode="edge"), ke, "valid") for i in range(3)], 1)
    U -= D * np.sum(U * D, 1)[:, None]
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    O = np.cross(U, D)
    rr = np.interp(ts, *zip(*r))

    def at(t, a, g=1.0):
        x = min(max(t, 0), 1) * 200
        i = min(int(x), 199)
        u = x - i
        L = lambda q: q[i] * (1 - u) + q[i + 1] * u
        return L(P) + (unit(L(U)) * math.sin(rad(a)) + unit(L(O)) * math.cos(rad(a)) * wide) * L(rr) * g
    ang = np.linspace(0, 360, seg, endpoint=False) + 90
    tt = np.linspace(0, 1, k)
    G = np.array([[at(t, a) for a in ang] for t in tt])
    N = smooth(G.reshape(-1, 3), grid_faces(k, seg, True), np.repeat(np.array([at(t, 0, 0) for t in tt]), seg, 0))
    fs = grid_faces(k, seg, True)
    col = np.array([c for i in range(k - 1) for c in range(seg) for _ in (0, 1)])
    mid = (ang[col] + 180 / seg) % 360
    row = np.repeat(np.arange(k - 1), 2 * seg)
    lim = np.array([low((i + 0.5) / (k - 1)) for i in range(k - 1)])
    b = (mid > lim[row, 0]) & (mid < lim[row, 1])
    off = np.abs((mid - 90 + 180) % 360 - 180)  # dark bands across the back
    d = ~b & (row % 4 == 2) & (off < 74)
    v = G.reshape(-1, 3)
    return Geo(v, N, fs[~b & ~d]), Geo(v, N, fs[d]), Geo(v, N, fs[b]), at


@fish("Egg-Keeper Dragon", "Secret", view="front", cam=-40, tilt=13, lod=0.44)
def keeper(f):
    jade, deep, belly, ink, gold = (34, 168, 112), (8, 86, 84), (255, 226, 156), (44, 38, 58), (255, 190, 40)
    fire, amber, shell, baby = (255, 104, 0), (255, 176, 20), (255, 216, 84), (120, 232, 150)
    # ---- she lies round it twice, and holds her head above it
    path = [(0, -0.10, 2.02), (0, -0.62, 2.02), (0, -1.10, 1.62), (-0.02, -1.32, 0.95), (-0.22, -1.30, 0.22), (-0.80, -1.02, -0.30), (-1.26, -0.20, -0.44), (-1.02, 0.78, -0.48), (-0.10, 1.24, -0.50), (0.86, 0.92, -0.50),
            (1.28, 0.05, -0.50), (1.06, -0.92, -0.52), (0.20, -1.72, -0.52), (-0.95, -1.70, -0.50), (-1.78, -0.92, -0.46), (-2.06, 0.05, -0.42)]
    back, sad, low, at = coil(path, [(0, 0.35), (0.12, 0.36), (0.26, 0.44), (0.38, 0.46), (0.60, 0.42), (0.80, 0.29), (1, 0.15)], 33, 9, lambda t: (np.interp(t, [0.16, 0.30], [208, 150]), np.interp(t, [0.16, 0.30], [332, 285])))
    f.add("Head", back, jade), f.add("Head_mark", sad, deep), f.add("Head_belly", low, belly)
    # scales catch the light of the egg; a crest of fins runs down her back
    sc = []
    for i in range(21):
        t = 0.05 + 0.93 * i / 20
        for a in ((52, 128) if i % 2 else (18,)):
            p, q = at(t, a, 1.0), at(t, a, 1.3)
            sc.append(speck(p, q - p, 0.085 * float(np.interp(t, [0, 0.4, 1], [1.0, 1.25, 0.6])), 4, 0.35))
    f.add("Head_scale", join(*sc), (110, 226, 150))
    fr = []
    for i in range(16):
        t = 0.055 + 0.90 * i / 15
        h = float(np.interp(t, [0, 0.12, 0.35, 0.7, 1], [0.26, 0.44, 0.40, 0.32, 0.16]))
        p, q, n = at(t, 90, 0.90), at(t + 0.030, 90, 0.90), unit(at(t, 90, 1.5) - at(t, 90, 1.0))
        d = unit(q - p)
        fr.append(flat([p - d * h * 0.35, p + d * h * 0.45, p + n * h * 1.20 + d * h * 0.75, p + np.cross(n, d) * 0.055 + n * h * 0.1, p - np.cross(n, d) * 0.055 + n * h * 0.1], [(0, 2, 3), (1, 2, 3), (0, 2, 4), (1, 2, 4)], centre=p))
    f.add("Head_crest", join(*fr), gold)
    # the end of her tail, with a burning fan
    e = np.array([at(1.0, 0, 0), at(1.0, 0, 0) + V(-0.18, 0.36, 0.06), at(1.0, 0, 0) + V(-0.42, 0.66, 0.30), at(1.0, 0, 0) + V(-0.50, 0.74, 0.72)])
    tl = curve(e, 9)
    f.add("Tail1_0", join(ell(tl[0], 0.158, 9, 7), tube(tl[:5], [0.158, 0.135, 0.115, 0.10, 0.085], 9)), jade), f.add("Tail1_1", tube(tl[4:], [0.085, 0.075, 0.066, 0.058, 0.05], 9), jade)
    i_, o_ = fan(tl[-1] - V(0, 0, 0.05), V(0, 0.22, 1), V(-1, 0.35, 0), np.linspace(-70, 70, 7), [0.46, 0.64, 0.74, 0.86, 0.74, 0.64, 0.46], width=0.10, notch=0.72, th=0.045, vs=2, split=0.66)
    f.add("Tail1_1", i_, deep), f.add("Tail1_1_glow", o_, fire, "n")
    # ---- a mother's face
    m = T(0, -0.02, 2.02) @ R("x", -17) @ S(1.36)
    dragon_head(f, m, jade, belly, snout=0.92, wide=1.04, gape=6, iris=(255, 140, 10), glow=True, eyesize=0.225, lid=0.30, tilt=-16, slit=0.78, fang=0.7, ntooth=3, look=(0.02, -0.16), nostril=deep)
    for k_ in [k_ for k_ in f.parts if k_.startswith("Horns")]:  # (the nostrils)
        f.parts.setdefault(k_.replace("Horns", "Head_mark", 1), []).extend(f.parts.pop(k_))
    # great horns that sweep back and up, ringed with gold
    H = curve([(0.23, -0.04, 0.34), (0.44, -0.34, 0.56), (0.62, -0.60, 0.90), (0.60, -0.62, 1.30), (0.44, -0.46, 1.60)], 10)
    hr = 0.125 * (1 - np.linspace(0, 1, 10)) ** 0.7
    hr[-1] = 0.004
    f.add("Horns", both(join(tube(H, hr, 8), horn([(0.52, -0.50, 0.74), (0.74, -0.58, 0.90), (0.90, -0.50, 1.14)], 0.060, 5, 5), horn([(0.38, -0.12, 0.10), (0.62, -0.34, 0.06), (0.80, -0.44, 0.22)], 0.070, 5, 5))).xf(m), ink)
    f.add("Head_crest", both(join(*[lathe([(hr[i] * 1.0, -0.055), (hr[i] * 1.34, 0.0), (hr[i] * 0.96, 0.055)], 6, frame(H[i], H[i + 1] - H[i - 1]), soft=60) for i in (2, 4, 6)])).xf(m), gold)
    # a mane of slow fire
    mn, mg = [], []
    for i, a in enumerate((-34, -8, 18, 46, 72)):
        d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        p = d * 0.33 + V(0, -0.12, 0)
        ln = (0.62, 0.78, 0.86, 0.80, 0.66)[i]
        c = [p, p + d * ln * 0.42 + V(0, -0.30, 0.02), p + d * ln * 0.66 + V(0, -0.62, 0.10), p + d * ln * 0.70 + V(0, -0.92, 0.28)]
        mn.append(tube(curve(c, 5), np.array([0.09, 0.145, 0.135, 0.085, 0.004]), 5, side=d, flatten=1.0))
        q, k_ = curve(c, 5), np.array([0.09, 0.145, 0.135, 0.085, 0.004])
        n_ = np.array([unit(d * 0.55 + V(0, 0.85, 0))] * 5)
        s_ = np.cross(n_, frames_(q))
        w_ = (k_ * np.array([0.30, 0.64, 0.74, 0.90, 1.0]))[:, None]
        o = q + n_ * (k_ * 0.80 + 0.012)[:, None]
        mg.append(Geo(np.stack([o - s_ * w_ - n_ * 0.02, o + n_ * (k_ * 0.36)[:, None], o + s_ * w_ - n_ * 0.02], 1).reshape(-1, 3), np.repeat(n_, 3, 0), grid_faces(5, 3, False)))
    f.add("Crest", both(join(*mn)).xf(m), deep), f.add("CrestGlow", both(join(*mg)).xf(m), fire, "n")
    f.add("Head_crest", both(join(ribbon([(0.17, 0.80, 0.04), (0.44, 0.92, 0.08), (0.62, 0.72, -0.10), (0.80, 0.50, 0.02)], 0.040, 5, 5), cone((0.13, 0.42, -0.24), (0.13, 0.26, -0.56), 0.062, 5, sharp=True))).xf(m), gold)
    # ---- wings, half open: a roof over the nest
    A, E, W_ = V(0.34, -1.12, 0.86), V(0.98, -1.42, 1.22), V(1.42, -1.10, 2.06)
    tips = [V(2.00, -0.30, 3.10), V(2.86, -0.10, 2.34), V(2.92, -0.12, 1.24), V(2.24, -0.50, 0.34), V(1.10, -1.20, 0.02)]
    base = [W_, W_ - V(0, 0, 0.02), W_ - V(0, 0, 0.05), E, A]
    rays = [(p, q, p + (q - p) * 0.52 + V(0.10, -0.24, 0.10)) for p, q in zip(base, tips)]
    nw = unit(V(-0.35, 1, 0.05))
    w1, w2 = fin(rays, nw, th=0.04, notch=0.74, vs=4, web=0.4, split=0.80)
    bz = lambda ry, k: np.array([ry[0] * (1 - x) ** 2 + 2 * ry[2] * x * (1 - x) + ry[1] * x * x for x in np.linspace(0, 1, k)])
    bo = join(tube(curve([A - V(0.10, 0, 0.12), E, W_], 6), np.linspace(0.155, 0.085, 6), 7), ell(W_, 0.12, 7, 5), cone(W_, W_ + V(0.02, 0.16, 0.42), 0.080, 6, sharp=True), *[tube(bz(ry, 4), np.array([0.078, 0.066, 0.046, 0.004]), 5) for ry in rays[:4]])
    for i, mr in ((1, lambda g: g), (2, lambda g: g.mirror())):
        f.add(f"Wing{i}_0", mr(w1), deep), f.add(f"Wing{i}_0_glow", mr(w2), fire, "n"), f.add(f"Wing{i}_0_bone", mr(bo), jade)
    # ---- the egg: scales of amber over a heart of fire
    eg = V(0, 0.02, 0.22)
    er = V(0.70, 0.70, 0.86)
    on = lambda th, a, g=1.0: eg + V(math.sin(rad(th)) * math.cos(rad(a)), math.sin(rad(th)) * math.sin(rad(a)), math.cos(rad(th)) * (1.0 if th > 90 else 1.08)) * er * g
    lit, _ = cut_geo(ell(eg, er * 0.965, 22, 13), lambda x, y, z: eg[2] + 0.50 - z + 0.02 * np.sin(np.arctan2(y, x) * 7))
    f.add("Head_eggfire", lit, fire, "n")
    pa, pb = [], []
    rows = [(57, 9), (79, 10), (101, 10)]
    for j, (th, n) in enumerate(rows):
        for i in range(n):
            a = 360 * (i + 0.5 * (j % 2)) / n
            w = 180 / n * 0.80
            up, dn = 10.5, 12.5
            q = [(th - up, a - w * 0.80), (th - up, a + w * 0.80), (th + dn * 0.35, a + w), (th + dn, a), (th + dn * 0.35, a - w)]
            c = on(th, a, 1.0)
            lo_ = [on(t_, x, 0.96) for t_, x in q]
            hi = [on(th + (t_ - th) * 0.80, a + (x - a) * 0.80, g) for (t_, x), g in zip(q, (1.01, 1.01, 1.045, 1.06, 1.045))]
            v = lo_ + hi
            (pa if (i + j) % 3 else pb).append(flat(v, [t_ for k in range(5) for t_ in ((k, (k + 1) % 5, 5 + (k + 1) % 5), (k, 5 + (k + 1) % 5, 5 + k))] + [(5, 6, 7), (5, 7, 9), (9, 7, 8)], centre=eg))
    f.add("Head_eggshell", join(*pa), shell), f.add("Head_eggshell", join(*pb), amber)
    # ---- and it has just opened its eyes
    bb = Ball((0.335, 0.33, 0.29), 2.3)
    B = T(0, 0.17, 0.98) @ R("x", 4)
    tp, lw = cut_geo(bb.geo(18, 12), lambda x, y, z: z + 0.07)
    f.add("Crest_baby", join(tp, both(ell((0.09, 0.325, 0.03), (0.035, 0.03, 0.025), 6, 5))).xf(B), baby), f.add("Head_belly", lw.xf(B), belly)
    was, LOD[0] = LOD[0], 0.66
    _eyes(f, (0.175, 0.225, 0.095), (0.50, 0.85, 0.14), 0.155, iris=(255, 140, 10), glow=True, look=(-0.02, 0.10), pupil=37, iris_deg=50, m=B)
    LOD[0] = was
    f.add("Mouth", ell((0, 0, 0), (0.060, 0.045, 0.02), 9, 5).xf(B @ frame(onball(bb, 0, -0.085, 1.0), (0, 1, -0.1))), (120, 30, 50))
    f.add("Mouth_blush", both(speck((0, 0, 0), (0, 0, 1), 0.046, 7, 0.3).xf(B @ frame(onball(bb, 0.235, -0.03, 1.0), (0.62, 0.78, 0)))), (255, 140, 150))
    f.add("Head_crest", both(horn([(0.15, -0.08, 0.24), (0.21, -0.17, 0.35), (0.20, -0.18, 0.46)], 0.045, 4, 5)).xf(B), gold)
    # with a piece of shell still on its head
    hat = []
    for i in range(6):
        a0, a1 = TAU * i / 6, TAU * (i + 1) / 6
        hat.append(flat([V(math.cos(a0) * 0.20, math.sin(a0) * 0.20, 0.02), V(math.cos(a1) * 0.20, math.sin(a1) * 0.20, 0.02), V(math.cos((a0 + a1) / 2) * 0.225, math.sin((a0 + a1) / 2) * 0.225, -0.07), V(0, 0, 0.17)], [(0, 1, 3), (0, 2, 1)], centre=V(0, 0, -0.1)))
    f.add("Head_eggshell", join(*hat).xf(B @ T(0.02, -0.02, 0.265) @ R("y", 12)), shell)
    for s in (1, -1):  # two small paws over the edge
        f.add("Crest_baby", ell((0.27 * s, 0.50, 0.80), (0.085, 0.075, 0.065), 8, 5), baby)
    # ---- her hands keep it warm
    for s in (1, -1):
        c = curve([(0.30 * s, -1.05, 0.62), (0.98 * s, -0.86, 0.46), (1.04 * s, -0.16, 0.22), (0.78 * s, 0.26, 0.24)], 6)
        f.add("Head", tube(c, np.linspace(0.185, 0.105, 6), 8), jade)
        h = V(0.76 * s, 0.28, 0.24)
        f.add("Head", ell(h, (0.13, 0.15, 0.14), 9, 6), jade)
        for k in range(3):
            z = 0.12 - 0.13 * k
            p, q = h + V(0, 0.06, z * 0.7), V(0.52 * s, 0.60, 0.24 + z * 1.6)
            q = eg + unit((q - eg) / er) * er * 1.10
            mid = eg + unit(((p + q) / 2 - eg) / er) * er * 1.18
            f.add("Head", tube(curve([p, mid, q], 3), [0.064, 0.062, 0.046], 5), jade)
            f.add("Horns", cone(q, eg + unit((q + V(-0.17 * s, 0.10, -0.03) - eg) / er) * er * 1.08, 0.046, 5, sharp=True), ink)
    # embers rise from the nest
    r = random.Random(7)
    em = []
    for i in range(6):
        a = i * 2.399963
        p = V(math.cos(a) * r.uniform(1.0, 1.7), math.sin(a) * r.uniform(0.9, 1.4) - 0.1, r.uniform(0.1, 2.3))
        k = r.uniform(0.045, 0.085)
        em.append(octa(p, k * 0.75, k * 1.5))
    f.add("CrestSpark", join(*em), amber, "n")
# ------------------------------------------------------------------------------- output
def token(nm):
    """the material token at the end of a part name: "", "n", "g" or "tNN" """
    last = nm.rsplit("__", 1)[-1]
    return last if last in ("n", "g") or (last[0] == "t" and last[1:].isdigit()) else ""


def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 0.86)
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
    LOD[0] = 1.0
    return out


def material(bpy, hexs, mt, cache={}):
    key = hexs + mt
    if key not in cache:
        m = fb.material(bpy, hexs, mt if mt in ("", "n", "g") else "")
        if mt[:1] == "t":  # see-through plastic (fb.material knows only solid, neon and glass)
            m = m.copy()
            m.name = "C" + key
            alpha = 1 - int(mt[1:]) / 100
            nt = m.node_tree
            nt.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
            for n in nt.nodes:
                if n.type == "MATH":
                    n.inputs[1].default_value, n.inputs[2].default_value = -alpha, alpha
        cache[key] = m
    return cache[key]


def to_scene(bpy, f, x=0.0):
    objs = []
    for nm, g in f.parts.items():
        full = f"{f.name}--{nm}"
        assert len(full) <= 63, full
        me = bpy.data.meshes.new(full)
        me.from_pydata((g.v + V(x, 0, 0)).tolist(), [], g.f.tolist())
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices(g.n.tolist())
        me.materials.append(material(bpy, nm.split("__c")[1][:6], token(nm)))
        o = bpy.data.objects.new(full, me)
        assert o.name == full, o.name
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    return objs


def picked():
    names = list(ALL)
    if arg("only"):
        want = arg("only").split(",")
        names = [n for n in names if n in want or n.replace(" ", "").replace("-", "") in want]
    return names


def tile_path(name, v="a"):
    return os.path.join(TILES, name.replace(" ", "").replace("-", "") + ("" if v == "a" else "_" + v) + ".png")


VIEWS = {"s": (-90, 4), "f": (-8, 6), "t": (-60, 55), "b": (-140, 25)}


def tiles():
    import bpy
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (384, 288) if quick else (720, 540), 8 if quick else 32)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    for f in build(picked()):
        t0 = time.time()
        objs = to_scene(bpy, f)
        n, tr, lo, hi = stats(f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "a").split("+"):
            az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = tile_path(f.name, v)
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s")


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        assert n <= 45 and tr < 6000, (f.name, n, tr)
        to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            tok = token(nm)
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok,
                         "material": {"n": "Neon", "g": "Glass"}.get(tok, "SmoothPlastic"), "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0.25 if tok == "g" else 0,
                         "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        man[f.name] = {"rarity": RARITY[f.name], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n, "parts": parts}
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    whole = os.path.join(models, NAME + ".glb")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=whole, export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    split(whole)
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "parts,", sum(x["tris"] for x in man.values()), "triangles")


def split(whole, files=2):
    """FishBatch5b_1.glb and _2.glb, about 300 meshes each: what Roblox takes without trouble"""
    import split_glb
    j, blob = split_glb.read(whole)
    groups = {}
    for i in j["scenes"][j.get("scene", 0)]["nodes"]:
        groups.setdefault(j["nodes"][i]["name"].split("--")[0], []).append(i)
    bins = [[] for _ in range(files)]
    for g in sorted(groups, key=lambda g: -len(groups[g])):
        min(bins, key=lambda b: sum(len(groups[x]) for x in b)).append(g)
    for k, b in enumerate(bins, 1):
        o, data = split_glb.pick(j, blob, [i for g in b for i in groups[g]])
        assert len(o["meshes"]) <= 750
        split_glb.write(f"{whole[:-4]}_{k}.glb", o, data)
        print(f"{NAME}_{k}.glb: {len(o['meshes'])} meshes, {', '.join(b)}")


def write_import(man, path):
    """fb.write_import with this batch's names, and the see-through token"""
    was = fb.IMPORT_LUAU
    lua = was

    def swap(a, b):
        nonlocal lua
        assert a in lua, a
        lua = lua.replace(a, b)
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch5b.py (export). Puts 15 fish of the Lost Dimension into the game.")
    swap("-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.",
         "-- Run in Studio (Edit) after inserting the uploaded FishBatch5b_1.glb / _2.glb (or FishBatch5b.glb) under\n-- ServerStorage.FishBatch5bImport (one model, or a folder with both).")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 5b")
    swap("fish replaced (the old ones are in ServerStorage.FishModelsOld)", "fish put into FishModels (replaced ones are in ServerStorage.FishModelsOld)")
    swap('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = if piece:find("__g", 1, true) then 0.25 else (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


GLOW = {"Common": (214, 226, 236), "Uncommon": (120, 226, 120), "Rare": (90, 170, 255), "Epic": (190, 110, 255), "Legendary": (255, 190, 50), "Mythic": (255, 90, 120), "Secret": (255, 250, 220)}


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    names = list(ALL)
    w, h, top, cols = 460, 345, 62, 4
    small, big = names[:-3], names[-3:]  # the last three, the grandest, share a row of bigger tiles
    W = w * cols
    rows = -(-len(small) // cols)
    bw = W // 3
    bh = bw * 3 // 4
    H = rows * (h + top) + bh + top
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[92, 160, 182]]]) * (1 - t) + np.array([[[26, 48, 84]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)

    def put(n, x, y, tw, th):
        a = Image.open(tile_path(n)).convert("RGBA").resize((tw, th), Image.LANCZOS)
        im.alpha_composite(a, (int(x), int(y + top - 4)))
        d.text((x + tw / 2, y + 22), n, font=font(24), fill="white", anchor="mm", stroke_width=2, stroke_fill=(12, 40, 60))
        d.text((x + tw / 2, y + 47), RARITY[n], font=font(16), fill=GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(12, 40, 60))
    for i, n in enumerate(small):
        put(n, (i % cols) * w, i // cols * (h + top), w, h)
    for i, n in enumerate(big):
        put(n, i * bw, rows * (h + top), bw, bh)
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
