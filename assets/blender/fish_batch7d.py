"""Fish batch 7d: five of the rarest fish made over into the stars of the collection:
Eye of the Void, The Dreamer, Abyssal Titan (Secret), Thousand-Eye Angler (Mythic), Mirror Manta (Legendary).
Uses the toolkits of fish_batch4.py and fish_batch5c.py and their rules: objects are
"<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward +Y, Z up, Spine/Arm/Wing/Tail/Lure segments that the swim code bends.
Colours of glowing parts are written here as they should LOOK; Star.add() stores them darker, because the game
draws neon about 1.6 times as bright, and the previews draw them the way the game does.

    python assets/blender/run_slot.py fish_batch7d.py export                      .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch7d.py tiles [only=TheDreamer] [quick] [views=a+e+s+f+t+b]   (e = eye close-up)
    python assets/blender/fish_batch7d.py sheet                                   puts the tiles together (needs Pillow)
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
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (INK, LOD, SPACING, T, TAU, V, WHITE, Ball, Body, Fish, Geo, R, S, annulus, arg, body, both, cone, curve,  # noqa: E402
                         crystal, cut_geo, dome, ell, eye, fan, fin, flat, frame, grid_faces, horn, join, loft, mix, rad, shade, smooth, star, stats, tube, unit)
from fish_batch5c import AHEAD, clean, lathe, line, slab, speck, swirl, token, torus, wire  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB7D_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb7d"), "tiles")
NAME = "FishBatch7d"
MAX_PARTS, MAX_TRIS = 45, 9000
RARITY, ALL = {}, {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


class Star(Fish):
    """a fish that also knows where its eye is (for the close-up)"""

    def __init__(self, name, close=None, **kw):
        super().__init__(name, **kw)
        self.close = close  # (point, radius shown, camera azimuth, tilt)

    def add(self, piece, geo, rgb, mat=""):
        if mat == "n":
            top = max(rgb)
            rgb = tuple(c if c == top else int(c * 0.65) for c in rgb)
        super().add(piece, geo, rgb, mat)


# ------------------------------------------------------------------------------- more shapes
def halfclip(poly, a, b, c):
    """the part of a 2D polygon where a x + b y + c >= 0"""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        hp, hq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if hp >= 0:
            out.append(p)
        if (hp >= 0) != (hq >= 0):
            u = hp / (hp - hq)
            out.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
    return out


def ball_points(n, seed, relax=6):
    """n points spread evenly but not regularly over a ball"""
    r = np.random.RandomState(seed)
    p = r.normal(size=(n, 3))
    p /= np.linalg.norm(p, axis=1, keepdims=True)
    q = r.normal(size=(4000, 3))
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    for _ in range(relax):
        own = np.argmax(q @ p.T, 1)
        for i in range(n):
            if (own == i).any():
                p[i] = unit(q[own == i].mean(0))
    return p


def shards(seeds, regions, r0, r1, gap=0.03, bevel=0.14, peak=0.03, least=3):
    """Cracked plates on a ball: the cells round the seeds, cut to the regions (lists of plane normals through
    the middle), each one a thick faceted chip. Returns a list of (middle direction, geo)."""
    out = []
    for i, s in enumerate(seeds):
        M = frame((0, 0, 0), s)[:3, :3]
        for reg in regions:
            poly = [(-2, -2), (2, -2), (2, 2), (-2, 2)]
            for n in [unit(s - o) for j, o in enumerate(seeds) if j != i and s @ o > -0.3] + [np.asarray(n, float) for n in reg]:
                poly = halfclip(poly, n @ M[:, 0], n @ M[:, 1], n @ s - gap)
                if len(poly) < least:
                    break
            if len(poly) < least:
                continue
            d = np.array([unit(M @ V(x, y, 1)) for x, y in poly])
            mid = unit(d.mean(0))
            size = np.linalg.norm(d - mid, axis=1).max()
            if size < 0.10:
                continue
            k = len(d)
            inn = d + (mid - d) * bevel
            v = np.concatenate([d * r0, inn * r1, [mid * (r1 + peak * min(1, size / 0.4) + r1 * size * size * 0.35)]])
            f = [t for a in range(k) for t in ((a, (a + 1) % k, k + (a + 1) % k), (a, k + (a + 1) % k, k + a), (k + a, k + (a + 1) % k, 2 * k))]
            out.append((mid, flat(v, f, centre=mid * r0 * 0.4)))
    return out


def arc(r, a0, a1, w, th, m=None, step=10, taper=0.0):
    """a piece of a flat metal ring in the XY plane (degrees), square cut, with bevelled faces"""
    n = max(2, int(math.ceil(abs(a1 - a0) / step)) + 1)
    a = np.radians(np.linspace(a0, a1, n))
    k = 1 - taper * np.abs(np.linspace(-1, 1, n)) ** 3
    ring = [(-w / 2, 0), (-w * 0.28, th / 2), (w * 0.28, th / 2), (w / 2, 0), (w * 0.28, -th / 2), (-w * 0.28, -th / 2)]
    G = np.array([[(math.cos(x) * (r + dx * q), math.sin(x) * (r + dx * q), dz) for dx, dz in ring] for x, q in zip(a, k)])
    mids = np.stack([np.cos(a) * r, np.sin(a) * r, a * 0], 1)
    fs = grid_faces(n, 6, True)
    p = G.reshape(-1, 3)[fs]
    c = np.repeat(mids, 6, 0)[fs].mean(1)
    g = [flat(G.reshape(-1, 3), fs, out=p.mean(1) - c)]
    for i, sg in ((0, -1), (-1, 1)):
        t = V(-math.sin(a[i]), math.cos(a[i]), 0) * sg * (1 if a1 > a0 else -1)
        g.append(flat(np.concatenate([G[i], mids[i:i + 1] if i == 0 else mids[-1:]]), [(j, (j + 1) % 6, 6) for j in range(6)], out=t))
    g = join(*g)
    return g if m is None else g.xf(m)


def chain(pts, link=0.16, th=0.03, seg=4, sides=9):
    """links of a chain along a curve, every other one turned"""
    P = curve(pts, 240)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(2, int(round(d[-1] / (link * 1.12))))
    a = np.linspace(0, TAU, sides + 1)
    loop = np.stack([np.cos(a) * link * 0.40, np.sin(a) * link * 0.72, a * 0], 1)
    out = []
    for i in range(n):
        s = d[-1] * (i + 0.5) / n
        p = V(*[np.interp(s, d, P[:, k]) for k in range(3)])
        q = V(*[np.interp(min(s + 0.03, d[-1]), d, P[:, k]) for k in range(3)])
        o = V(*[np.interp(max(s - 0.03, 0), d, P[:, k]) for k in range(3)])
        t = unit(q - o)
        x = unit(np.cross(t, V(1, 0, 0.01)) if abs(t[0]) < 0.9 else np.cross(t, V(0, 1, 0)))
        out.append(wire(loop, th, seg).xf(frame(p, x if i % 2 else np.cross(t, x), t)))
    return join(*out)


def surf(fn, us, vs, out, wrap=False):
    """a smooth sheet through fn(u, v); out = a direction or a function giving one per point"""
    G = np.array([[fn(u, v) for v in vs] for u in us])
    p = G.reshape(-1, 3)
    fs = grid_faces(len(us), len(vs), wrap)
    n = smooth(p, fs)
    o = np.asarray(out, float)
    return Geo(p, n if np.sum(n * o) > 0 else -n, fs)


def slitcap(k, deg, sx, sy=1.18, seg=14, rings=2):
    """a pupil: a patch of a ball of radius k, squeezed sideways but still lying on the ball"""
    p = dome((0, 0, 1), k, deg, seg, rings)
    q = p.v * V(sx, sy, 1)
    q[:, 2] = np.sqrt(np.maximum(k * k - q[:, 0] ** 2 - q[:, 1] ** 2, 0))
    return Geo(q, p.n, p.f)


def stub(w, d, h, m):
    """a plain block without a floor: 10 triangles"""
    x, y = w / 2, d / 2
    v = [(x, y, 0), (-x, y, 0), (-x, -y, 0), (x, -y, 0), (x, y, h), (-x, y, h), (-x, -y, h), (x, -y, h)]
    f = [(4, 5, 6), (4, 6, 7)] + [t for i in range(4) for t in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i))]
    return flat(v, f, centre=V(0, 0, h * 0.3)).xf(m)


def strip(c, side, w, th=0.018):
    """a twisting ribbon along the points c: side = its sideways direction at every point"""
    c, side = np.asarray(c, float), np.asarray(side, float)
    n = np.cross(np.gradient(c, axis=0), side)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    out = []
    for sg in (1, -1):
        G = np.stack([c - side * w[:, None], c + n * th * sg, c + side * w[:, None]], 1)
        out.append(Geo(G.reshape(-1, 3), np.repeat(n * sg, 3, 0), grid_faces(len(c), 3, False)))
    return join(*out)


def topz(g, x, y):
    """how high the skin g is above the point (x, y)"""
    p = g.v[g.f]
    a, b, c = p[:, 0], p[:, 1], p[:, 2]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    d = np.where(np.abs(d) < 1e-12, 1e9, d)
    u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (y - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
    w = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (b[:, 1] - a[:, 1]) * (x - a[:, 0])) / d
    on = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
    return float(np.max((a[:, 2] + u * (b[:, 2] - a[:, 2]) + w * (c[:, 2] - a[:, 2]))[on]))


def lidcap(edge, r=1.09, top=104, n=15, rows=5):
    """an eyelid: like lidgeo, but it slips under the skin of the eye at both corners"""
    P = []
    for e, k in zip([edge - 5] + list(np.linspace(edge, top, rows)), [r * 0.975] + [r] * rows):
        a = np.radians(np.linspace(-92, 92, n))
        q = k * (1 - 0.13 * np.abs(np.linspace(-1, 1, n)) ** 7)
        P.append(np.stack([np.sin(a) * q, np.cos(a) * math.sin(rad(e)) * q, np.cos(a) * math.cos(rad(e)) * q], 1))
    v = np.concatenate(P)
    fs = grid_faces(rows + 1, n, False)
    return Geo(v, smooth(v, fs, v * 0), fs)


def veil(c, w, fold=0.05, m=4, th=0.012, phase=0.0):
    """a soft cloth along the points c, half as wide as w, with folds that run down it"""
    x = np.linspace(-1, 1, m)
    out = []
    for sd in (1, -1):
        G = np.array([[p + V(q * k, fold * math.cos(q * 5 + phase) * min(1, k * 8) + sd * th, 0.12 * k * q * q) for q in x] for p, k in zip(c, w)])
        v = G.reshape(-1, 3)
        fs = grid_faces(len(c), m, False)
        n = smooth(v, fs)
        out.append(Geo(v, n if n[:, 1].sum() * sd > 0 else -n, fs))
    return join(*out)


def big_eye(f, E, rings, slit=0.55, pupil=30, white=(255, 250, 240), sides=(1,), shine=1.0, socket=None, seg=22, tag="", spark=None):
    """A layered eye for the close-up. E = frame with its scale; rings = [(degrees, colour, mat)] from the outside in."""
    g = {}
    parts = [("Eye", dome((0, 0, 1), 1, 104, seg, 7), white, "")]
    k = 1.0
    for i, (deg, col, mt) in enumerate(rings):
        k += 0.014
        parts.append(("Pupil" if col == INK else f"Eye_iris{'abcdef'[i]}", dome((0, 0, 1), k, deg, seg, 3), col, mt))
    k += 0.014
    parts.append(("Pupil", slitcap(k, pupil, slit, 1.18, seg, 3), INK, ""))
    if spark:  # light rays in the iris
        col, r0, r1, n = spark
        out = []
        for i in range(n):
            a = TAU * (i + 0.5) / n
            if abs(math.cos(a)) < 0.42:  # (the pupil is tall)
                continue
            d = lambda x, da: unit(V(math.sin(rad(x)) * math.cos(a + da), math.sin(rad(x)) * math.sin(a + da), math.cos(rad(x)))) * (k - 0.006)
            r1_ = r1 * (1 if i % 2 else 0.86)
            out.append(flat([d(r0, 0), d((r0 + r1_) / 2, 0.055), d(r1_, 0), d((r0 + r1_) / 2, -0.055), d((r0 + r1_) / 2, 0)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], out=V(0, 0, 1)))
        parts.append(("Eye_spark", join(*out), col, "n"))
    parts.append(("Eye_shine", join(dome(unit(V(0.30, 0.36, 1)), k + 0.02, 11 * shine, 19, 2), dome(unit(V(-0.26, -0.30, 1)), k + 0.016, 6 * shine, 13, 1)), WHITE, "n"))
    for nm, geo, col, mt in parts:
        for s in sides:
            h = geo.xf(E)
            f.add(nm + tag, h if s > 0 else h.mirror(), col, mt)


# ------------------------------------------------------------------------------- Eye of the Void
@fish("Eye of the Void", "Secret", view="front", cam=-24, tilt=8, lod=0.86, close=((0, 0.9, 0.02), 1.02, -14, 6))
def void_eye(f):
    night, plum, vio, mg, gold = (34, 12, 68), (70, 28, 128), (110, 40, 190), (255, 60, 200), (255, 200, 60)
    up, lo = 37, 34  # how far the lids are open above and below
    nu = V(0, -math.sin(rad(up)), math.cos(rad(up)))
    nl = V(0, -math.sin(rad(lo)), -math.cos(rad(lo)))
    # the eyeball: pale, with a hole in it where the iris falls away
    H, HI = 41, 33  # the white ends at H, the dark rim of the iris goes on to HI, there the well begins
    v = [[(math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)) for a in np.linspace(0, TAU, 32, endpoint=False)] for b in np.radians([H, 47, 56, 68, 82, 100])]
    v = np.array(v).reshape(-1, 3)
    f.add("Eye", Geo(v, v, grid_faces(6, 32, True)), (246, 232, 255))
    r = random.Random(3)
    vein = []
    for i, a0 in enumerate(np.radians([4, 24, 158, 176, 200, 338, 218, 320])):
        ln = r.uniform(0.7, 1)
        p = []
        for u in np.linspace(0, 1, 6):
            b = rad(76 - 25 * u * ln)
            a = a0 + 0.10 * math.sin(u * 7 + i)
            p.append(V(math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)) * 1.003)
        vein.append(wire(p, np.linspace(0.030, 0.006, 6), 3))
        q = p[2]
        a, b = a0 + 0.22 * (-1) ** i, rad(76 - 25 * 0.75 * ln)
        vein.append(wire([q, (q + V(math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a))) / 2 * 1.006, V(math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)) * 1.003], [0.018, 0.013, 0.005], 3))
    f.add("Eye_vein", join(*vein), (236, 70, 190))
    # the iris is a well that a galaxy is falling into
    R0, Y0 = math.sin(rad(HI)), math.cos(rad(HI))
    well = lambda q: Y0 - 0.36 * np.maximum(0, 1 - q / R0) ** 1.35  # depth at the distance q from the middle
    bowl = lambda qs, seg=32: surf(lambda q, a: (math.cos(a) * q, float(well(q)), math.sin(a) * q), qs, np.linspace(0, TAU, seg, endpoint=False), (0, 1, 0), True)
    v = np.array([[(math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)) for a in np.linspace(0, TAU, 32, endpoint=False)] for b in np.radians([H + 0.5, 37, HI])]).reshape(-1, 3) * 1.003
    f.add("Eye_limbus", join(Geo(v, v, grid_faces(3, 32, True)), bowl([R0 * 1.004, R0 * 0.93])), (16, 4, 40))
    f.add("Eye_irisa", bowl([R0 * 0.93, R0 * 0.72, R0 * 0.52]), (62, 14, 140))
    f.add("Eye_irisb", bowl([R0 * 0.52, R0 * 0.36, R0 * 0.16]), (128, 18, 150))
    fall = lambda g, d=0.012: Geo(np.stack([g.v[:, 0], well(np.hypot(g.v[:, 0], g.v[:, 1])) + g.v[:, 2] + d, g.v[:, 1]], 1), np.stack([g.n[:, 0], g.n[:, 2], g.n[:, 1]], 1), g.f)
    f.add("Eye_galaxy", fall(swirl(R0 * 0.93, 4, 0.60, 0.30, 0.078, 11, 5, 0.34, 0.3)), mg, "n")
    f.add("Eye_irisc", fall(swirl(R0 * 0.97, 4, 0.60, 0.26, 0.150, 10, 5, 0.10, 0.22), 0.006), (150, 44, 226))
    f.add("Eye_galaxyb", fall(swirl(R0 * 0.88, 2, 0.70, 0.34, 0.036, 13, 5, 0.40, 0.3 + math.pi / 4)), (120, 200, 255), "n")
    st = [fall(speck((math.cos(a) * q, math.sin(a) * q, 0.0), (0, 0, 1), w, 4)) for a, q, w in [(r.uniform(0, TAU), R0 * r.uniform(0.34, 0.93), r.choice((0.012, 0.016, 0.024))) for _ in range(30)]]
    st += [fall(star((math.cos(a) * q * R0, math.sin(a) * q * R0, 0.012), w, (0, 0, 1), up=(0, 1, 0), points=4, inner=0.28, thick=0.18)) for a, q, w in ((0.9, 0.70, 0.055), (2.5, 0.80, 0.045), (3.7, 0.62, 0.040), (4.6, 0.84, 0.060), (5.7, 0.74, 0.045))]
    ring = np.linspace(0, TAU, 25)
    f.add("Eye_star", join(*st, wire(np.stack([np.cos(ring) * R0 * 0.30, ring * 0 + well(R0 * 0.30) + 0.014, np.sin(ring) * R0 * 0.30], 1), 0.021, 5)), (255, 226, 110), "n")
    f.add("Pupil", ell((0, float(well(0.0)) + 0.045, 0), (R0 * 0.255, 0.075, R0 * 0.255), 18, 7), (2, 0, 6))
    f.add("Eye_lens", dome((0, 1, 0), 0.999, HI, 24, 4), (128, 90, 230), "t84")
    f.add("Eye_shine", join(dome((0.27, 1, 0.30), 1.012, 6.4, 14, 2), dome((-0.27, 1, -0.27), 1.012, 3.4, 10, 1), dome((0.13, 1, 0.38), 1.012, 2.4, 8, 1)), WHITE, "n")
    # lids of cracked obsidian, with the light of the void in the cracks
    seeds = ball_points(46, 11)
    chips = shards(seeds, [[nu], [nl, -nu]], 1.02, 1.15, 0.026, 0.15, 0.045)
    a, b = [], []
    for i, (mid, g) in enumerate(chips):
        (b if i % 3 == 0 else a).append(g)
    f.add("Head", join(*a), night), f.add("Head_plate", join(*b), plum)
    g = ell((0, 0, 0), 1.05, 20, 13)
    u, rest = cut_geo(g, lambda x, y, z: np.stack([x, y, z], 1) @ nu + 1e-6)
    d, _ = cut_geo(rest, lambda x, y, z: np.stack([x, y, z], 1) @ nl + 1e-6)
    f.add("Head_crack", join(u, d), mg, "n")
    edge = lambda e, sg, k, n=17: np.array([V(math.sin(x), math.cos(x) * math.cos(rad(e)), sg * math.cos(x) * math.sin(rad(e))) * k for x in np.radians(np.linspace(-88, 88, n))])
    w = 0.45 + 0.55 * np.sin(np.linspace(0.12, math.pi - 0.12, 17))
    f.add("Head", join(tube(edge(up + 2, 1, 1.07), 0.080 * w, 6), tube(edge(lo + 2, -1, 1.06), 0.070 * w, 6)), night)
    f.add("Crown", join(wire(edge(up - 2, 1, 1.075), 0.034 * w, 4), wire(edge(lo - 2, -1, 1.065), 0.030 * w, 4)), gold)
    # thorns for lashes
    th, tip = [], []
    for e, sg, xs, ln in ((up + 11, 1, (-66, -44, -22, 0, 22, 44, 66), 1.12), (lo + 9, -1, (-52, -26, 0, 26, 52), 0.62)):
        for x in xs:
            k = 1 - 0.40 * abs(x / 70) ** 1.5
            d = unit(V(math.sin(rad(x)), math.cos(rad(x)) * math.cos(rad(e)), sg * math.cos(rad(x)) * math.sin(rad(e))))
            o = unit(d * V(1.15, 0.30, 1.1) + V(0, 0.16, 0))
            p = curve([d * 1.06, d * 1.10 + o * ln * k * 0.45 + V(0, 0.10, 0), d * 1.06 + o * ln * k + V(0, 0.02, sg * 0.16 * k)], 7)
            rr = np.array([0.165, 0.145, 0.118, 0.090, 0.062, 0.034, 0.003]) * (0.55 + 0.45 * k)
            th.append(tube(p[:5], rr[:5], 5, cap=False)), tip.append(tube(p[4:], rr[4:], 5))
    f.add("Horns", join(*th), plum), f.add("Horns_tip", join(*tip), mg, "n")
    # a broken halo, small eyes set in it like jewels
    A = T(0, -0.42, 0.06) @ R("x", 90)
    parts = [arc(1.56, a0, a1, 0.24, 0.13, A @ T(dx, dz, dy), 14) for a0, a1, dx, dz, dy in ((22, 78, 0, 0, 0), (86, 146, 0.0, 0.0, 0.0), (153, 201, -0.07, 0.03, 0.03), (209, 252, -0.02, -0.02, 0.0), (262, 300, 0.04, -0.12, -0.04), (311, 372, 0.05, -0.01, 0.02))]
    parts += [arc(1.84, a0, a1, 0.07, 0.07, A @ T(0, 0, 0.12), 20) for a0, a1 in ((28, 100), (196, 246))]
    B = T(0, -0.16, 0) @ R("y", 16) @ R("x", 90 + 42)
    parts += [arc(1.98, a0, a1, 0.14, 0.10, B, 18) for a0, a1 in ((8, 74), (82, 150), (164, 214), (232, 290), (304, 350))]
    balls, irs, pup = [], [], []
    for a in (50, 116, 177, 230, 281, 342):
        q = 0.225 if a != 116 else 0.19
        c = (A @ V(math.cos(rad(a)) * 1.56, math.sin(rad(a)) * 1.56, 0, 1))[:3] + V(0, 0.06, 0)
        M = frame(c, unit(-c * V(0.25, 0, 0.25) + V(0, 1, 0))) @ S(q)
        parts.append(wire(np.stack([np.cos(ring[::2]), np.sin(ring[::2]), ring[::2] * 0], 1), 0.22, 4).xf(M))
        balls.append(dome((0, 0, 1), 1, 100, 12, 4).xf(M @ S(1, 1, 0.8)))
        irs.append(dome((0, 0, 1), 1.03, 42, 14, 2).xf(M @ S(1, 1, 0.8)))
        pup.append(slitcap(1.07, 28, 0.42, 1.3, 12, 2).xf(M @ S(1, 1, 0.8)))
    f.add("Crown", join(*parts), gold)
    f.add("Jewel_ball", join(*balls), (246, 232, 255)), f.add("Jewel_iris", join(*irs), mg, "n"), f.add("Pupil_small", join(*pup), INK)
    for a, k in ((90, 0.30), (18, 0.18), (152, 0.18), (204, 0.16), (306, 0.16)):
        c = (A @ V(math.cos(rad(a)) * 2.02, math.sin(rad(a)) * 2.02, 0, 1))[:3]
        d = unit(V(math.cos(rad(a)), 0, math.sin(rad(a))))
        f.add("Horns_tip", join(crystal(c, c + d * k, k * 0.30, 5, 0.35), crystal(c + d * 0.02, c - d * k * 0.5, k * 0.30, 5, 0.1)), mg, "n")
    # tendrils of the void, streaming away behind and below
    for i, (a, ln) in enumerate(((-150, 2.1), (-122, 2.6), (-96, 2.9), (-70, 2.7), (-34, 2.1), (150, 1.7), (26, 1.7))):
        d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        s = V(-d[2], 0, d[0])
        pt = []
        for u in np.linspace(0, 1, 13):
            pt.append(d * (0.62 + 0.62 * math.sin(min(1, u * 1.6) * 1.5) + 0.30 * u) + s * 0.24 * math.sin(u * 7 + i * 1.7) * u ** 0.6 + V(0, -0.45 - ln * 0.78 * u, -0.55 * u ** 1.5 * (1 if a < 0 else -0.5)))
        rr = np.interp(np.linspace(0, 1, 13), [0, 0.12, 0.5, 0.85, 1], [0.27, 0.24, 0.15, 0.07, 0.004])
        for k, col in enumerate((night, vio, (214, 44, 176))):
            i0 = max(k * 4 - 1, 0)
            q = rr[i0:k * 4 + 5].copy()
            if k:
                q[0] *= 0.7
            f.add(f"Arm{i + 1}_{k}", tube(np.array(pt)[i0:k * 4 + 5], q, 7, cap=k == 0), col)


# ------------------------------------------------------------------------------- The Dreamer
@fish("The Dreamer", "Secret", view="front", cam=-20, tilt=5, lod=0.80, close=((0.0, 0.8, 0.42), 0.86, -12, 4))
def dreamer(f):
    white, pearl, lilac, vio, deep, gold, moon = (255, 252, 255), (236, 226, 255), (196, 168, 255), (140, 100, 255), (78, 48, 178), (255, 198, 56), (255, 236, 150)
    HC, HR = V(0, 0.24, 0.40), V(0.74, 0.62, 0.66)
    h, hood = Ball(HR, 2.15), Ball(HR * V(1.085, 1.10, 1.10), 2.15)
    at = lambda x, z, k=1.0: HC + V(x, HR[1] * math.sqrt(max(0, 1 - abs(x / HR[0]) ** 2.15 - abs(z / HR[2]) ** 2.15)), z) * k
    f.add("Head", h.geo(22, 14).xf(T(*HC)), white)
    # a hood of night round a face like the moon
    fx, fz = 0.60, 0.50
    _, shell = cut_geo(hood.geo(25, 15), lambda x, y, z: np.where(y > 0, 1 - (x / fx) ** 2 - ((z + 0.03) / np.where(z > -0.03, fz * 1.02, fz)) ** 2, -1.0) + 1e-6)
    f.add("Head_hood", shell.xf(T(*HC)), vio)
    a = np.linspace(0, TAU, 27)
    rim = []
    for x in a:
        px, pz = math.cos(x) * fx * 0.985, math.sin(x) * fz * 0.985 - 0.03
        k = 1 - abs(px / hood.r[0]) ** 2.15 - abs(pz / hood.r[2]) ** 2.15
        rim.append(HC + V(px, hood.r[1] * math.sqrt(max(k, 0)) - 0.02, pz))
    f.add("Head_gold", tube(np.array(rim), 0.046 + 0.018 * np.sin(np.linspace(0, TAU, 27)), 5, cap=False), gold)
    r = random.Random(4)
    st = []
    while len(st) < 19:
        d = unit(V(r.uniform(-1, 1), r.uniform(-0.8, 0.8), r.uniform(-0.5, 1)))
        p = hood.one(d)
        if (p[0] / (fx + 0.09)) ** 2 + ((p[2] + 0.03) / (fz + 0.09)) ** 2 > 1 or p[1] < 0:
            st.append(speck(HC + p, d, r.choice((0.018, 0.026, 0.038)), 4))
    # eyes shut, dreaming: soft lids, a line of gold, long lashes that end in little stars
    for s in (1, -1):
        c, n = at(0.275 * s, 0.03), unit(V(0.30 * s, 1, 0.02))
        E = frame(c - n * 0.045, n)
        ball = dome((0, 0, 1), 1, 96, 20, 5).xf(S(0.232, 0.200, 0.115))
        f.add("Eye_lid", ball.xf(E), (232, 216, 255))
        shadow, _ = cut_geo(dome((0, 0, 1), 1, 96, 20, 5).xf(S(0.2345, 0.2025, 0.1175)), lambda x, y, z: -0.02 + 1.1 * x * x - y + 1e-6)
        f.add("Eye_shade", shadow.xf(E), (184, 150, 255))
        L = lambda t, q=1.0, out=0.0: (E @ np.append(V(math.cos(t) * 0.232 * q, math.sin(t) * 0.170 * q + 0.012, 0.115 * math.sqrt(max(0, 1 - math.cos(t) ** 2 - (math.sin(t) * 0.80) ** 2)) + 0.008 + out), 1))[:3]
        ts = np.linspace(math.pi * 0.985, TAU + 0.05, 11)
        f.add("Eye", tube(np.array([L(t) for t in ts]), 0.012 + 0.022 * np.sin(np.linspace(0.05, math.pi - 0.05, 11)), 5), gold)
        for j, t in enumerate(np.array([1.12, 1.27, 1.42, 1.57, 1.72, 1.87]) * math.pi):
            t = t if s > 0 else 3 * math.pi - t
            j2 = j / 5
            sd = V(0.13 * s * (0.1 + j2 * 1.3), 0, 0)
            p = [L(t), L(t, 1.30, 0.05) + sd * 0.35, L(t, 1.52 + 0.20 * j2, 0.09) + sd + V(0, 0, 0.060)]
            f.add("Eye", wire(curve(p, 5), [0.024, 0.021, 0.016, 0.011, 0.004], 3), gold)
            if j % 2:
                f.add("Eye_star", star(p[2], 0.040, n, points=4, inner=0.35), moon, "n")
        f.add("Mouth_blush", ell((0, 0, 0), (0.095, 0.055, 0.02), 12, 5).xf(frame(at(0.40 * s, -0.23), unit(V(0.6 * s, 1, -0.2)))), (255, 176, 226))
    sm = [at(x, -0.285 + 2.0 * x * x, 1.004) for x in np.linspace(-0.105, 0.105, 9)]
    f.add("Mouth", tube(np.array(sm), 0.0205 * np.array([0.4, 0.8, 1, 1, 1, 1, 1, 0.8, 0.4]), 6), (150, 84, 190))
    # brow jewel and drops of gold hanging from the hood
    jd = unit(V(0, 0.62, 0.70))
    q = frame(HC + hood.one(jd) - jd * 0.02, hood.nrm(jd))
    f.add("Jewel", crystal((0, 0, 0), (0, 0, 0.11), 0.082, 6, 0.3).xf(q @ S(1, 1.45, 1)), (255, 110, 220), "n")
    f.add("Head_gold", join(torus(0.094, 0.020, q @ S(1, 1.5, 1), 14, 5), *[join(wire([at(x, z, 1.006), at(x, z - ln, 1.006)], 0.007, 3), crystal(at(x, z - ln + 0.02, 1.02), at(x, z - ln - w * 1.6, 1.02), w * 0.8, 5, 0.4)) for x, z, ln, w in ((0.0, 0.42, 0.16, 0.034), (0.13, 0.42, 0.10, 0.022), (-0.13, 0.42, 0.10, 0.022))]), gold)
    # the moon it wears for a crown, a star asleep in it
    C = T(0, 0.10, 1.66)
    a = np.radians(np.linspace(158, 382, 19))
    k = np.sin(np.linspace(0.02, math.pi - 0.02, 19))
    f.add("Crown", tube(np.stack([np.cos(a) * (0.62 - 0.035 * k), a * 0, np.sin(a) * (0.62 - 0.035 * k)], 1), 0.175 * k ** 0.8 + 0.004, 8, side=(0, 1, 0)).xf(C), moon, "n")
    f.add("Crown", join(star((0, 0.02, 0.10), 0.27, (0, 1, 0), points=8, inner=0.40, thick=0.30).xf(C), *st), moon, "n")
    # a ruff of cloud
    cl = [ell((math.cos(a) * 0.70, 0.08 + math.sin(a) * 0.44, -0.24 + 0.06 * math.sin(a * 3)), (w, w * 0.95, w * 0.80), 8, 6) for a, w in [(math.radians(22 + i * 45), 0.31 + 0.05 * (i % 2)) for i in range(8)]]
    cl += [ell((x, 0.38, z), (w, w * 0.8, w), 10, 7) for x, z, w in ((0.0, -0.46, 0.24),)]
    f.add("Head_cloud", join(*cl), pearl)
    # feathers of a moth
    for s in (1, -1):
        rib = curve([(0.42, 0.10, 0.92), (0.72, 0.06, 1.34), (1.14, -0.02, 1.56), (1.52, -0.10, 1.46)], 8) * V(s, 1, 1)
        f.add("Head_gold", tube(rib, np.linspace(0.042, 0.012, 8), 5), gold)
        t = np.gradient(rib, axis=0)
        for sg in (1, -1):
            rays = []
            for i in range(8):
                d = unit(t[i])
                o = np.cross(d, V(0, 1, 0)) * sg
                rays.append((rib[i], rib[i] + unit(o + d * 0.9) * 0.29 * math.sin(math.pi * (0.12 + 0.80 * i / 7))))
            f.add("Antenna_feather", fin(rays, (0, 1, 0), th=0.022, notch=0.55, vs=1), pearl)
    # wings: moonlight at the root, evening at the edge, a sleeping moon in each
    def wing(root, t0, t1, prof, yb, waves, n=21):
        th = np.linspace(rad(t0), rad(t1), n)
        rr = np.array([np.interp((x - rad(t0)) / rad(t1 - t0), *zip(*prof)) for x in th])
        cusp = 1 + 0.055 * np.abs(np.cos(np.linspace(0, math.pi * waves, n))) - 0.03

        def P(s, i, side=0):
            q = rr[i] * s * (cusp[i] if s > 0.93 else 1)
            y = root[1] - yb * (s * rr[i]) ** 1.25 + 0.045 * math.sin(i / (n - 1) * waves * math.pi * 2) * s
            return V(root[0] + math.cos(th[i]) * q, y + side * 0.030 * (1 - s) ** 0.5 + side * 0.006, root[2] + math.sin(th[i]) * q)
        return P, n

    pu, nu_ = wing((0.34, -0.12, 0.05), -8, 82, ((0, 1.45), (0.16, 1.85), (0.36, 2.66), (0.46, 2.76), (0.62, 2.05), (0.82, 1.45), (1, 1.10)), 0.42, 6)
    pl, nl_ = wing((0.30, -0.16, -0.10), -80, 2, ((0, 0.95), (0.08, 1.55), (0.17, 2.72), (0.24, 2.30), (0.34, 1.80), (0.52, 1.66), (0.75, 1.52), (1, 1.36)), 0.38, 6)
    W = {}

    def put(piece, geo, col, mt=""):
        W.setdefault((piece, col, mt), []).append(geo)
    for P, n, shift in ((pu, nu_, 0), (pl, nl_, -0.10)):
        for ss, nm, col in (((0.02, 0.30, 0.54), "", white), ((0.54, 0.76), "_dusk", lilac), ((0.76, 0.90, 1.0), "_night", vio)):
            put(nm, surf(lambda s, i: P(s, int(i), 1) + V(0, shift, 0), ss, range(n), (0, 1, 0)), col)
        put("_night", surf(lambda s, i: P(s, int(i), -1) + V(0, shift, 0), (0.02, 0.5, 1.0), range(n), (0, -1, 0)), vio)
        put("_gold", wire([P(1.0, i) + V(0, shift, 0) for i in range(n)], 0.036, 3), gold)
        for i in range(2, n - 1, 4):  # golden ribs
            put("_gold", wire([P(s, i, 1) + V(0, shift + 0.004, 0) for s in np.linspace(0.16, 1.0, 4)], np.linspace(0.026, 0.013, 4), 3), gold)

    def onwing(P, n, s, i, w, shift):
        c = P(s, i, 1) + V(0, shift, 0)
        d1, d2 = P(s + 0.05, i) - P(s - 0.05, i), P(s, i + 2) - P(s, i - 2)
        nr = unit(np.cross(d1, d2))
        nr = nr if nr[1] > 0 else -nr
        return frame(c + nr * 0.105, nr) @ S(w)
    for M in (onwing(pu, nu_, 0.63, 8, 0.40, 0), onwing(pl, nl_, 0.66, 10, 0.28, -0.10)):
        put("_sky", flat([(math.cos(x), math.sin(x), 0) for x in np.linspace(0, TAU, 18, endpoint=False)] + [(0, 0, 0.05)], [(i, (i + 1) % 18, 18) for i in range(18)], out=V(0, 0, 1)).xf(M), deep)
        put("_gold", wire(np.stack([np.cos(np.linspace(0, TAU, 17)), np.sin(np.linspace(0, TAU, 17)), np.zeros(17)], 1), 0.110, 3).xf(M), gold)
        a = np.radians(np.linspace(-118, 118, 11))
        k = np.sin(np.linspace(0.02, math.pi - 0.02, 11))
        put("_moon", tube(np.stack([np.cos(a) * 0.56 - 0.10, np.sin(a) * 0.62, a * 0 + 0.10], 1), 0.20 * k + 0.004, 5, side=(0, 0, 1)).xf(M), moon, "n")
        put("_moon", join(star((-0.18, 0.10, 0.12), 0.25, (0, 0, 1), up=(0, 1, 0), points=4, inner=0.32, thick=0.25), *[speck((x, y, 0.09), (0, 0, 1), w, 4) for x, y, w in ((-0.55, 0.45, 0.10), (-0.50, -0.42, 0.12))]).xf(M), moon, "n")
    r = random.Random(8)
    for P, n, shift in ((pu, nu_, 0), (pl, nl_, -0.10)):
        for _ in range(7):
            i, s = r.randrange(2, n - 2), r.uniform(0.80, 0.92)
            put("_moon", speck(P(s, i, 1) + V(0, shift + 0.004, 0), (0, 1, 0), r.choice((0.024, 0.034, 0.046)), 4), moon, "n")
    for (nm, col, mt), gs in W.items():
        g = join(*gs)
        f.add("Wing1_0" + nm, g, col, mt), f.add("Wing2_0" + nm, g.mirror(), col, mt)
    # the body of a little cloud whale, curling forward; the phases of the moon run down its front
    b = Body([(0, 0.04, -0.30), (0, 0.06, -0.80), (0, -0.04, -1.30), (0, -0.10, -1.75), (0, 0.10, -2.15), (0, 0.42, -2.35)], [(0, 0.44, 0.38, 0.38), (0.2, 0.43, 0.38, 0.38), (0.45, 0.30, 0.27, 0.27), (0.75, 0.13, 0.13, 0.13), (1, 0.07, 0.06, 0.06)])
    cuts = [0, 0.36, 0.68, 1.0]
    body(f, b, cuts, lambda k: (white, (218, 200, 255), lilac)[k], None, limb="Tail1", rings=3, nb=8, nl=4)
    a2 = np.linspace(0, TAU, 13)
    front = 90 if b.up(0.3)[1] > 0 else -90
    for k, t, w, ph in ((0, 0.27, 0.120, 0), (1, 0.42, 0.105, 1), (1, 0.55, 0.085, 2), (2, 0.70, 0.066, 3)):
        M = frame(b.pt(t, front, 1.0), b.nrm(t, front), (0, 0, 1)) @ S(w)
        a = np.radians(np.linspace(-90, 90, 9))
        inner = (1, 0.35, -0.25, -0.72)[ph]
        lit = np.concatenate([np.stack([np.cos(a), np.sin(a), a * 0 + 0.16], 1), np.stack([-np.cos(a[::-1]) * inner, np.sin(a[::-1]), a * 0 + 0.16], 1)[1:-1]])
        mid = lit.mean(0) + V(0.0, 0, 0.12)
        f.add(f"Tail1_{k}_gold", join(wire(np.stack([np.cos(a2) * 1.12, np.sin(a2) * 1.12, a2 * 0], 1), 0.18, 3).xf(M), flat(np.vstack([lit, [mid]]), [(i, (i + 1) % len(lit), len(lit)) for i in range(len(lit))], out=V(0, 0, 1)).xf(M)), gold)
    e = b.c(0.96)
    g = fan(e, unit(V(0.95, 0.12, 0.10)), unit(V(-0.10, 0.25, -0.95)), np.linspace(-34, 70, 6), [1.12, 1.10, 0.86, 0.60, 0.42, 0.28], width=0.16, notch=0.94, th=0.045, web=0.8, split=0.84)
    f.add("Tail1_2", both(g[0]), lilac), f.add("Tail1_2_gold", both(g[1]), gold)
    # veils
    for i, (x0, dx, ln, nk) in enumerate(((0.46, 0.62, 1.95, 3), (-0.46, -0.62, 1.95, 3), (0.26, 0.14, 2.5, 2), (-0.26, -0.14, 2.5, 2))):
        s = 1 if x0 > 0 else -1
        n = nk * 4 + 1
        t = np.linspace(0, 1, n)
        c = np.stack([x0 + dx * t + s * 0.24 * np.sin(t * 7 + i // 2), -0.25 - 0.35 * t + 0.12 * np.sin(t * 5 + 1), -0.36 - ln * t], 1)
        w = np.interp(t, [0, 0.2, 0.6, 0.85, 1], [0.05, 0.08, 0.17, 0.24, 0.03])
        for k in range(nk):
            f.add(f"Arm{i + 1}_{k}", veil(c[k * 4:k * 4 + 5], w[k * 4:k * 4 + 5], phase=i), ((white, (214, 194, 255), (170, 134, 255)) if nk == 3 else ((214, 194, 255), vio))[k])
    dreams(f, gold, white, vio)


def dreams(f, gold, white, vio):
    """three bubbles with somebody's dream in each: a boat on a wave, a sleeping village, a whale among stars"""
    glass, shine, sc = [], [], {}
    put = lambda col, g: sc.setdefault(col, []).append(g)
    sea, leaf = (60, 150, 255), (90, 214, 130)
    for c, q, what in ((V(-2.02, 0.40, -1.62), 0.50, "boat"), (V(2.02, 0.40, -1.42), 0.45, "house"), (V(1.52, 0.55, -2.22), 0.34, "whale")):
        glass.append(ell(c, q, 13, 9))
        M = T(*c) @ S(q)
        d = unit(V(-0.35, 1, 0.45))
        shine.append(wire(np.array([c + unit(V(-0.62 + 0.10 * k, 0.72, 0.22 + 0.22 * k)) * q * 1.01 for k in range(4)]), np.array([0.012, 0.034, 0.034, 0.012]) * q / 0.4, 3))
        if what == "boat":
            g, _ = cut_geo(ell((0, 0, 0), 0.90, 14, 9), lambda x, y, z: -0.24 + 0.07 * np.sin(x * 7) - z + 1e-6)
            put(sea, g.xf(M))
            put(gold, loft([(-0.40, 0.03, 0.05, 0.02, 0.06), (-0.2, 0, 0.08, 0.16, 0.15), (0.2, 0, 0.08, 0.16, 0.15), (0.44, 0.05, 0.05, 0.02, 0.03)], 7, 10).xf(M @ T(0, 0.1, -0.16) @ R("z", 78) @ S(1.15)))
            put(white, join(slab([(0.02, 0), (0.42, 0.04), (0.02, 0.70)], 0.04), slab([(-0.05, 0.08), (-0.05, 0.62), (-0.32, 0.08)], 0.04)).xf(M @ T(0, 0.1, -0.06) @ R("x", 90) @ R("z", 0)))
        elif what == "house":
            g, _ = cut_geo(ell((0, 0, 0), 0.90, 14, 9), lambda x, y, z: -0.30 + 0.16 * np.cos(x * 2.4) - z + 1e-6)
            put(leaf, g.xf(M))
            for x, y, h_ in ((-0.22, 0.12, 0.34), (0.24, 0.05, 0.46)):
                put(white, fc.rbox((0.28, 0.26, h_), 0.02, M @ T(x, y, -0.18 + h_ / 2)))
                put(gold, flat([(-0.2, -0.18, 0), (0.2, -0.18, 0), (0.2, 0.18, 0), (-0.2, 0.18, 0), (0, 0, 0.26)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 1, 2), (0, 2, 3)]).xf(M @ T(x, y, -0.19 + h_)))
                put(gold, fc.pane(0.09, 0.12, 0.012, frame((M @ V(x, y + 0.13, -0.02, 1))[:3], (0, 1, 0)) @ S(q)))
        else:
            put(sea, loft([(-0.62, 0.10, 0.03, 0.03, 0.04), (-0.35, 0.04, 0.12, 0.10, 0.12), (0.05, 0, 0.27, 0.24, 0.27), (0.38, 0, 0.24, 0.22, 0.25), (0.56, 0, 0.05, 0.05, 0.06)], 8, 10).xf(M @ R("z", 62)))
            put(sea, join(*[ell((x, -0.70, 0.18), (0.17, 0.10, 0.04), 8, 5, R("z", x * 200)) for x in (0.12, -0.12)]).xf(M @ R("z", 62)))
            put(gold, join(*[star(p, w, (0, 1, 0), points=4, inner=0.35) for p, w in (((0.45, 0.2, 0.45), 0.16), ((-0.35, 0.3, 0.52), 0.12), ((0.30, 0.3, -0.52), 0.12), ((-0.60, 0.1, -0.30), 0.10))]).xf(M))
    f.add("Head_bubble", join(*glass), (222, 208, 255), "t72")
    f.add("Head_gleam", join(*shine), (255, 255, 255), "n")
    for col, gs in sc.items():
        f.add({gold: "Head_gold", white: "Head"}.get(col, "Head_dream" + "ab"[col == leaf]), join(*gs), col)


# ------------------------------------------------------------------------------- Abyssal Titan
def tower(p, up, r, h, lean=(0, 0, 0), windows=3, turn=0.0):
    """(stone, roof, lights) of a gothic tower"""
    M = frame(p, unit(np.asarray(up, float) + np.asarray(lean, float))) @ R("z", turn)
    a = np.linspace(0, TAU, 6, endpoint=False) + TAU / 12
    ring = lambda q, z: [(math.cos(x) * q, math.sin(x) * q, z) for x in a]
    rows = [ring(r * 1.25, -0.25 * r), ring(r * 1.05, h * 0.10), ring(r * 0.80, h * 0.62), ring(r * 1.18, h * 0.70), ring(r * 1.18, h * 0.80)]
    v = np.array(rows).reshape(-1, 3)
    fs = grid_faces(5, 6, True)
    stone = flat(v, fs, out=v[fs].mean(1) * V(1, 1, 0)).xf(M)
    # merlons round the top
    stone = join(stone, *[stub(r * 0.36, r * 0.52, h * 0.09, M @ R("z", math.degrees(x)) @ T(r * 0.94, 0, h * 0.79)) for x in a])
    roof = cone((0, 0, h * 0.78), (0, 0, h * 1.34), r * 0.98, 6, sharp=True).xf(M)
    li = []
    for i in range(windows):
        for x in (0, TAU / 2):
            z = h * (0.22 + 0.36 * (i % 3) / 2)
            q = r * np.interp(z / h, [0.1, 0.62], [1.05, 0.80]) * math.cos(TAU / 12)
            n = V(math.cos(x), math.sin(x), 0)
            li.append(fc.pane(r * 0.42, h * 0.125, 0.014, frame(n * (q + 0.004) + V(0, 0, z), n + V(0, 0, 0.5 * r / h), (0, 0, 1))).xf(M))
    return stone, roof, join(*li)


@fish("Abyssal Titan", "Secret", cam=-50, tilt=9, lod=0.80, close=((-0.92, 0.80, 0.42), 0.66, -62, 6))
def titan(f):
    hide, plate, steel, vio, mg, pale = (44, 30, 86), (76, 56, 146), (146, 136, 190), (150, 84, 255), (255, 64, 192), (255, 190, 240)
    b = Body([(0, 0.92, 0.02), (0, 0.3, 0.06), (0, -0.5, 0.10), (0, -1.3, 0.10), (0, -2.1, 0.22), (0, -2.75, 0.40)],
             [(0, 0.86, 0.90, 0.88), (0.15, 0.94, 1.00, 0.96), (0.35, 0.90, 0.96, 0.90), (0.55, 0.68, 0.74, 0.68), (0.78, 0.36, 0.44, 0.38), (1, 0.13, 0.20, 0.18)], square=0.86)
    cuts = [0, 0.24, 0.44, 0.63, 0.81, 1.0]
    arm = 0.075
    body(f, b, cuts, hide, None, rings=3, nb=15, nl=7, armor=arm, poke=0.0)

    def on(t, d, k=1.012):
        """a point on the flared plates"""
        i = b.seg(cuts, t)
        x = (t - cuts[i]) / (cuts[i + 1] - cuts[i])
        return b.pt(t, d, (1 + arm * (x - 0.5) * 2 * min(1, (1 - t) * 6)) * k)
    # the head is a gate: thick walls round a hall full of light
    st = [(0.50, 0.04, 0.78, 0.84, 0.80), (0.72, 0.04, 0.94, 0.98, 0.94), (1.00, 0.03, 1.02, 1.04, 1.04), (1.36, 0.0, 1.03, 0.96, 1.08), (1.62, -0.02, 0.97, 0.84, 1.03), (1.74, -0.03, 0.88, 0.75, 0.94)]
    inn = [(1.72, -0.03, 0.78, 0.66, 0.82), (1.50, -0.03, 0.70, 0.58, 0.74), (1.15, -0.02, 0.62, 0.50, 0.64)]

    def ring(y, zc, w, u, d, n=26, k=1.0):
        out = []
        for a in np.linspace(0, TAU, n, endpoint=False) + math.pi / 2:
            ca, sa = math.cos(a), math.sin(a)
            ca, sa = math.copysign(abs(ca) ** 0.80, ca), math.copysign(abs(sa) ** 0.80, sa)
            z = zc + sa * (u if sa > 0 else d) * k
            z += 0.10 * max(0, sa) ** 6 * min(1, max(0, (y - 1.0) / 0.5))  # a pointed arch
            gap = 0.68 * max(0.0, 1 - abs(z + 0.10) / 0.86) ** 1.15  # the corner of the mouth is cut far back, so the jaws gape from the side too
            out.append(V(ca * w * k, max(y - (0.24 * z + gap) * min(1, max(0, (y - 0.55) / 1.1)), min(y, 0.97)), z))  # the lower jaw juts out
        return out

    def skin(rows, col, piece, out, mt=""):
        G = np.array(rows)
        n = G.shape[1]
        v = G.reshape(-1, 3)
        fs = grid_faces(len(G), n, True)
        nr = smooth(v, fs)
        c = np.repeat(G.mean(1), n, 0)
        nr = nr if (np.sum(nr * (v - c)) > 0) == out else -nr
        f.add(piece, Geo(v, nr, fs), col, mt)
    skin([ring(*q) for q in st], hide, "Head", True)
    skin([ring(*q) for q in inn], (120, 30, 128), "Mouth", False)
    lip = [ring(1.73, -0.03, 0.83, 0.705, 0.88)]
    f.add("Head_gate", tube(np.array(lip[0] + lip[0][:1]), 0.095, 6, cap=False), plate)
    P = np.array(ring(1.20, -0.02, 0.64, 0.52, 0.66))
    disc = lambda k, dy: Geo(np.concatenate([(P - P.mean(0)) * k + P.mean(0) + V(0, dy, 0), [P.mean(0) + V(0, dy, 0)]]), np.repeat(V(0, 1, 0.3)[None], len(P) + 1, 0), [(i, (i + 1) % len(P), len(P)) for i in range(len(P))])
    f.add("Mouth_light", disc(1.0, 0), mg, "n")
    f.add("Mouth_core", ell((0, 0.98, 0.0), (0.44, 0.34, 0.40), 16, 9), pale, "n")  # a sun it has swallowed
    # portcullis teeth and two tusks
    tt = []
    N = len(lip[0])
    top = [p for p in lip[0] if p[2] > 0.06]
    bot = [p for p in lip[0] if p[2] < -0.30]
    for p in top:
        ln = (0.46 + 0.10 * math.cos(p[0] * 5)) * min(1, 0.35 + p[2])
        b_ = p * V(0.955, 1, 0.955) + V(0, 0.03, 0.03)
        tt.append(cone(b_, b_ + V(-p[0] * 0.03, 0.03, -ln - 0.03), 0.050 + 0.040 * min(1, max(0, p[2])), 5, sharp=True))
    for p in bot:
        if not 0.62 < abs(p[0]) < 0.86:  # (that is where the tusks grow)
            ln = (0.40 + 0.08 * math.cos(p[0] * 9)) * (1 if p[2] < -0.5 else 0.6)
            b_ = p * V(0.955, 1, 0.955) + V(0, 0.02, -0.03)
            tt.append(cone(b_, b_ + V(-p[0] * 0.03, 0.0, ln + 0.03), 0.080 if p[2] < -0.5 else 0.055, 5, sharp=True))
    f.add("Teeth", join(*tt), (244, 226, 255))
    f.add("Teeth", both(horn([(0.76, 1.70, -0.66), (1.04, 2.02, -0.42), (1.08, 2.10, 0.10), (0.92, 1.96, 0.62)], 0.180, 9, 7)), (244, 226, 255))
    # heavy brows, cheek plates, a chin of iron
    f.add("Head_gate", both(join(
        slab([(-0.42, 0.02), (-0.10, 0.26), (0.40, 0.22), (0.56, 0.0), (0.30, -0.10), (-0.20, -0.10)], 0.16, frame((1.00, 0.76, 0.80), (0.80, 0.18, 0.55), (0, 0, 1)) @ R("z", -16) @ S(1.12), 0.10),
        slab([(-0.36, 0.20), (0.34, 0.26), (0.44, -0.06), (0.14, -0.34), (-0.28, -0.24)], 0.13, frame((1.02, 0.74, -0.40), (1, 0.06, -0.12), (0, 0, 1)), 0.10))), plate)
    f.add("Head_gate", join(*[cone((x, y, -0.92 - 0.05 * (x == 0)), (x * 1.15, y + 0.12, z), 0.13, 5, sharp=True) for x, y, z in ((0, 1.68, -1.42), (0.36, 1.62, -1.28), (-0.36, 1.62, -1.28), (0.66, 1.46, -1.12), (-0.66, 1.46, -1.12))]), plate)
    f.add("Head_rivet", join(*[both(speck(p, (1, 0.02, -0.05), 0.075, 6, 0.6)) for p in ((1.09, 0.48, -0.24), (1.08, 1.02, -0.22), (1.05, 0.56, -0.58), (1.05, 0.92, -0.64))]), steel)
    # its eye: old, burning, ringed like a target
    ec, ed = (0.885, 0.76, 0.44), (0.93, 0.34, 0.12)
    E = frame(ec, ed) @ S(0.360, 0.360, 0.27)
    big_eye(f, E, [(62, (70, 16, 110), ""), (54, mg, "n"), (42, (255, 206, 90), "n")], slit=0.36, pupil=30, white=(26, 12, 48), sides=(1, -1), spark=((255, 90, 60), 24, 40, 14), seg=20)
    f.add("Head_gate", both(torus(0.395, 0.070, frame(V(*ec) + unit(V(*ed)) * 0.02, ed), 18, 6)), plate)
    # a drowned fortress on its back
    def put(k, g):
        pre = "Head" if k < 0 else f"Spine1_{k}"
        f.add(pre + "_tower", g[0], plate), f.add(pre + "_roof", g[1], vio), f.add(pre + "_rune", g[2], mg, "n")
    put(-1, tower((0, 1.05, 0.98), (0, 0.12, 1), 0.20, 0.72))
    for s in (1, -1):
        put(-1, tower((0.46 * s, 0.86, 0.84), (0.34 * s, 0.02, 1), 0.14, 0.52, windows=2))
    for t, d, r_, h_ in ((0.10, 90, 0.27, 1.30), (0.17, 58, 0.17, 0.80), (0.17, 122, 0.17, 0.80), (0.33, 90, 0.23, 1.06), (0.38, 60, 0.14, 0.62), (0.38, 120, 0.14, 0.62), (0.53, 90, 0.19, 0.80), (0.71, 90, 0.15, 0.56), (0.89, 90, 0.10, 0.36)):
        put(b.seg(cuts, t), tower(on(t, d, 0.97), b.nrm(t, d) + V(0, -0.35, 0), r_, h_, windows=3 if h_ > 0.6 else 2))
    # iron bands on the plate edges, and the runes
    for k in range(5):
        t = cuts[k + 1] - 0.012
        f.add(f"Spine1_{k}_tower", wire([on(t, d, 1.0) for d in np.linspace(0, 360, 20)], 0.052 * (1.1 - 0.12 * k), 3), plate)

    def rune(t, d, w, kind, s):
        """signs nobody can read any more"""
        q = lambda x, z: on(t + x * w / b.length, (d + z * 62 * w) if s > 0 else 180 - (d + z * 62 * w), 1.014)
        L = lambda *p: wire([q(*x) for x in p], 0.030, 3, cap=False)
        a = np.linspace(0, TAU, 13)
        O = lambda r_: wire([q(math.cos(x) * r_, math.sin(x) * r_) for x in a], 0.032, 3)
        if kind == 0:
            return join(O(1.0), O(0.42), *[L((math.cos(x) * 0.42, math.sin(x) * 0.42), (math.cos(x), math.sin(x))) for x in np.linspace(0, TAU, 6, endpoint=False) + 0.5], *[L((math.cos(x) * 1.12, math.sin(x) * 1.12), (math.cos(x) * 1.40, math.sin(x) * 1.40)) for x in np.linspace(0, TAU, 8, endpoint=False)])
        if kind == 1:
            return join(L((-0.6, 0.9), (0.1, 0), (-0.6, -0.9)), L((0.1, 0.9), (0.8, 0), (0.1, -0.9)), L((-0.9, 0), (-0.45, 0)))
        if kind == 2:
            return join(L((0, 1), (0, -1)), L((-0.6, 0.2), (0, 0.8), (0.6, 0.2)), L((-0.6, -0.8), (0, -0.2), (0.6, -0.8)))
        return join(O(0.55), L((0, 0.55), (0, 1.1)), L((0, -0.55), (0, -1.1)))
    for t, d, w, kind in ((0.335, 6, 0.335, 0), (0.535, 10, 0.23, 1), (0.715, 8, 0.17, 2)):
        for s in (1, -1):
            f.add(f"Spine1_{b.seg(cuts, t)}_rune", rune(t, d, w, kind, s), mg, "n")
    for i, t in enumerate((0.105, 0.150, 0.195)):  # gills with the same light behind them
        for s in (1, -1):
            f.add("Spine1_0_rune", wire([on(t + 0.012 * math.cos((d + 8) / 26), d if s > 0 else 180 - d, 1.012) for d in np.linspace(-26 + 5 * i, 12 - 4 * i, 5)], [0.012, 0.036, 0.042, 0.036, 0.012], 3), mg, "n")
    # gauntlet fins and an axe for a tail
    root = b.pt(0.20, -34, 0.90)
    a, c = unit(V(0.80, -0.35, -0.52)), unit(V(-0.10, -1, -0.10))
    g = fan(root, a, c, np.linspace(-8, 66, 6), [1.30, 1.38, 1.26, 1.06, 0.82, 0.58], width=0.55, curl=0.10, th=0.09, web=0.7, notch=0.80, split=0.72)
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tg}", g[0] if s > 0 else g[0].mirror(), plate), f.add(f"Fin_pectoraltip_{tg}", g[1] if s > 0 else g[1].mirror(), vio)
    e = b.c(0.95)
    g = fan(e, (0, -1, 0.10), (0, 0.10, 1), [-72, -52, -30, -8, 14, 36, 56, 74], [1.05, 1.16, 0.78, 0.56, 0.62, 0.96, 1.52, 1.40], width=0.30, th=0.09, web=0.7, notch=0.74, split=0.74, curl=-0.06)
    f.add("Spine1_4_tower", g[0], plate), f.add("Spine1_4_roof", g[1], vio)
    # the chain that once held it, and the anchor it tore out
    ch = [chain([(1.10 * s, 0.80, -0.52), (1.20 * s, 0.86, -1.02), (0.74 * s, 0.94, -1.46), (0.0, 1.00, -1.66)], 0.30, 0.054, 3, 7) for s in (1, -1)]
    ch += [both(torus(0.12, 0.045, frame((1.12, 0.80, -0.42), (1, 0.3, 0)), 12, 5))]
    f.add("Head_chain", join(*ch), steel)
    M = T(0, 1.00, -1.72) @ R("z", 62) @ S(1.05)
    a = np.radians(np.linspace(205, 335, 11))
    an = [torus(0.13, 0.045, M @ T(0, 0, 0) @ R("x", 90), 12, 5), tube(np.array([(0, 0, -0.12), (0, 0, -0.60), (0, 0, -1.16)]), [0.065, 0.075, 0.10], 6).xf(M), tube(np.array([(-0.32, 0, -0.30), (0, 0, -0.30), (0.32, 0, -0.30)]), 0.055, 6).xf(M)]
    an += [tube(np.stack([np.cos(a) * 0.62, a * 0, -0.56 + np.sin(a) * 0.62], 1), 0.05 + 0.055 * np.sin(np.linspace(0, math.pi, 11)), 6).xf(M)]
    for s in (1, -1):
        an.append(flat([(0.44 * s, 0, -0.86), (0.80 * s, 0, -0.80), (0.66 * s, 0, -0.42), (0.60 * s, 0.09, -0.74), (0.60 * s, -0.09, -0.74)], [(0, 1, 3), (1, 2, 3), (2, 0, 3), (0, 1, 4), (1, 2, 4), (2, 0, 4)], centre=V(0.6 * s, 0, -0.74)).xf(M))
    f.add("Head_anchor", join(*an), steel)


# ------------------------------------------------------------------------------- Thousand-Eye Angler
@fish("Thousand-Eye Angler", "Mythic", cam=-46, tilt=9, lod=0.80, close=((-0.72, 0.55, 0.38), 0.62, -52, 8))
def angler(f):
    plum, dark, pale, mg, ye = (112, 28, 84), (66, 14, 58), (186, 84, 140), (255, 70, 170), (255, 240, 80)
    cols = {"y": (255, 214, 40), "c": (40, 214, 255), "g": (120, 236, 70), "o": (255, 120, 40), "p": (190, 100, 255)}
    h = Ball((1.00, 1.02, 0.98), 2.15, tail=0.16)
    C = T(0, 0.12, 0)
    D = lambda az, el: V(math.sin(rad(az)) * math.cos(rad(el)), math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el)))
    on = lambda az, el, k=1.0: h.one(D(az, el), k) + V(0, 0.12, 0)
    # the grin: from ear to ear, and higher on one side
    A = 80
    mid = lambda az: -30 + 30 * (az / A) ** 2 + 7 * (az / A) + 3 * math.sin(az / 13)
    half = lambda az: 17 * math.sqrt(max(0, 1 - (az / A) ** 2)) ** 0.9 + 0.4
    g = h.geo(34, 23)

    def hole(x, y, z):
        az = np.degrees(np.arctan2(x, y))
        el = np.degrees(np.arcsin(np.clip(z / np.sqrt(x * x + y * y + z * z), -1, 1)))
        t = np.clip(az / A, -1, 1)
        m = -30 + 30 * t ** 2 + 7 * t + 3 * np.sin(az / 13)
        w = 17 * np.sqrt(1 - t ** 2) ** 0.9
        return np.where(np.abs(az) < A, w - np.abs(el - m), -5.0) + 1e-6
    _, shell = cut_geo(g, hole)
    low, top = cut_geo(shell, lambda x, y, z: -0.33 + 0.16 * np.clip(-y, 0, 1) - z + 1e-6)
    f.add("Head", top.xf(C), plum), f.add("Head_belly", low.xf(C), pale)
    bag = h.geo(20, 13)  # the inside of its head, seen through the grin
    _, bag = cut_geo(Geo(bag.v * 0.975, -bag.n, bag.f), hole)
    v = bag.v * np.where(bag.v[:, 1:2] < 0, V(1, 0.35, 1), 1)
    f.add("Mouth", Geo(v + V(0, 0.12, 0), bag.n, bag.f), (96, 10, 54))
    az = np.linspace(-A, A, 23)
    lips = np.array([on(a, mid(a) + half(a), 1.0) for a in az] + [on(a, mid(a) - half(a), 1.0) for a in az[::-1][1:]])
    f.add("Lips", tube(lips, 0.050, 6, cap=False), dark)
    r = random.Random(21)
    tt = []
    for sg, n, skip in ((1, 13, (4,)), (-1, 12, (8,))):
        for i, a in enumerate(np.linspace(-A * 0.86, A * 0.86, n)):
            if i in skip:
                continue
            a += r.uniform(-2, 2)
            hh = half(a)
            ln = hh * r.uniform(1.0, 1.55)
            p = on(a, mid(a) + sg * (hh - 0.5), 0.94)
            q = on(a + r.uniform(-5, 5), mid(a) + sg * (hh - ln), 1.03)
            tt.append(cone(p, q, 0.062 + 0.030 * r.random(), 5, sharp=True))
    f.add("Teeth", join(*tt), (255, 246, 214))
    # a tongue with an opinion of its own
    tg = curve([on(16, -36, 0.60), on(16, -42, 0.94), on(17, -50, 1.10), on(18, -64, 1.13)], 8)
    f.add("Mouth_tongue", tube(tg, [0.17, 0.18, 0.18, 0.175, 0.17, 0.16, 0.14, 0.09], 9, side=unit(V(1, -0.3, 0)), flatten=0.42), (240, 90, 140))
    # two great eyes that do not match
    lid = shade(plum, 0.80)
    pt = lambda a, e, q: frame(on(a, e, 1.0) - D(a, e) * q * 0.30, unit(D(a, e) + V(0, 0.45, 0.05))) @ S(q, q, q * 0.80)
    big_eye(f, pt(-50, 22, 0.40), [(56, (190, 110, 0), ""), (50, ye, "n")], slit=0.50, pupil=33, spark=((255, 130, 20), 26, 47, 14), seg=22)
    big_eye(f, pt(50, 24, 0.33), [(56, (190, 110, 0), ""), (50, ye, "n")], slit=0.50, pupil=36, spark=((255, 130, 20), 28, 47, 14), seg=20)
    f.add("Head_lid", lidcap(38, 1.10, 104, 15).xf(pt(-50, 22, 0.40) @ R("z", 14)), lid)
    f.add("Head_lid", join(lidcap(14, 1.165, 104, 13, 4), lidcap(40, 1.13, 100, 13, 3).xf(R("z", 180))).xf(pt(50, 24, 0.33) @ R("z", -10)), lid)
    # ... and all the others
    b = Body([(0, -0.40, 0.02), (0, -0.90, 0.04), (0, -1.40, 0.10), (0, -1.85, 0.16)], [(0, 0.70, 0.76, 0.68), (0.3, 0.52, 0.58, 0.52), (0.65, 0.27, 0.32, 0.28), (1, 0.12, 0.16, 0.14)])
    cuts = [0, 0.58, 0.80, 1.0]
    body(f, b, cuts, plum, pale, rings=3, nb=12, nl=6, low=210)

    def small(piece, M, col, shut, tilt=0.0, seg=10):
        """a small eye: ball, iris, pupil and a lid that is somewhere in a blink"""
        look = unit(V(r.uniform(-0.25, 0.25), r.uniform(-0.2, 0.2), 1))
        f.add(piece + "_eyes", dome((0, 0, 1), 1, 96, seg, 4 if seg > 10 else 3).xf(M), (255, 250, 236))
        if shut < 1:
            f.add(piece + "_iris" + col, dome(look, 1.05, 50, seg, 2).xf(M), cols[col])
            f.add("Pupil" if piece == "Head" else piece + "_pupil", slitcap(1.085, 31, 0.45 if col in "yg" else 1, 1.12 if col in "yg" else 1, seg, 1).xf(M @ frame((0, 0, 0), look)), INK)
            f.add(*(("Eye_shine",) if piece == "Head" else (piece + "_eyes",)), dome(unit(look + V(0.34, 0.36 if shut < 0.28 else -0.10, 0)), 1.10, 13, 6, 1).xf(M), *((WHITE, "n") if piece == "Head" else ((255, 250, 236),)))
        lg = []
        for e, sp in ((62 - 78 * shut, 0), (70 - 56 * shut, 180))[: 2 if seg > 10 or shut >= 1 else 1]:
            c, d = math.cos(rad(e)), math.sin(rad(e))  # (cut from a bigger copy of the ball, so the eye cannot poke through)
            lg.append(cut_geo(dome((0, 0, 1), 1.18, 100, seg, 3), lambda x, y, z: y * c - z * d + 1e-6)[0].xf(R("z", sp + tilt)))
        f.add(piece + "_lid", join(*lg).xf(M), lid)
    for a, e, q, c, sh, tl in ((-14, 34, 0.225, "c", 0.15, 8), (14, 22, 0.150, "o", 0.45, -14), (20, 46, 0.200, "g", 0.10, 10), (-6, 62, 0.150, "p", 0.55, 0), (-22, 8, 0.120, "g", 0.10, 0), (4, 6, 0.105, "y", 0.30, 0),
                               (-88, 2, 0.165, "p", 0.20, 10), (-96, 34, 0.200, "o", 0.35, -10), (-64, 58, 0.150, "g", 0.25, 0), (-78, -22, 0.115, "c", 0.1, 0), (-112, 12, 0.120, "y", 0.6, 0), (-30, 80, 0.110, "y", 0.2, 0),
                               (86, 4, 0.180, "c", 0.20, -10), (92, 36, 0.165, "y", 0.30, 10), (62, 58, 0.165, "o", 0.15, 0), (76, -20, 0.115, "g", 0.5, 0), (112, 14, 0.130, "p", 0.2, 0), (34, 2, 0.105, "c", 0.1, 0),
                               (-24, 22, 0.075, "o", 0.1, 0), (-68, -8, 0.080, "y", 0.1, 0), (66, -4, 0.080, "p", 0.1, 0), (-120, -16, 0.10, "c", 0.3, 0), (122, -14, 0.10, "o", 0.3, 0)):
        small("Head", frame(on(a, e, 1.0) - D(a, e) * q * 0.25, unit(D(a, e) + V(0, 0.18, 0))) @ S(q, q, q * 0.85), c, sh, tl, 12 if q > 0.16 else 10)
    # down each flank a row of eyes falls asleep, one after the other
    for s in (1, -1):
        for t, d, q, c, sh in ((0.250, 34, 0.160, "c", 0.05), (0.415, 25, 0.128, "y", 0.40), (0.545, 17, 0.098, "c", 1.0)):
            d = d if s > 0 else 180 - d
            small("Spine1_0", frame(b.pt(t, d, 1.0) - b.nrm(t, d) * q * 0.15, b.nrm(t, d) + V(0, 0.16, 0)) @ S(q, q, q * 0.85), c, sh, 0, 10)
    small("Head", frame((-0.10, -0.06, -0.24), (-0.30, 1, 0.05)) @ S(0.26), "o", 0.05, 0, 12)  # somebody is at home
    # the lure is an eye as well, and it is looking at you
    rod = curve([(0.0, 0.42, 0.92), (0.02, 0.30, 1.46), (0.0, 0.78, 1.92), (-0.04, 1.42, 1.86), (-0.06, 1.74, 1.50)], 13)
    w = np.linspace(0.085, 0.040, 13)
    for k in range(3):
        i0 = max(4 * k - 1, 0)
        f.add(f"Lure1_{k}", tube(rod[i0:4 * k + 5], w[i0:4 * k + 5] * np.append(0.75 if k else 1, np.ones(4 * k + 4 - i0)), 7), (dark, plum, pale)[k])
    q = 0.30
    LM = frame(rod[-1] + V(0, 0.02, -q * 0.80), (-0.42, 1, 0.05)) @ S(q)
    f.add("Lure1_2_ball", ell((0, 0, 0), 1, 16, 10).xf(LM), (255, 250, 236))
    f.add("Lure1_2_iris", dome((0, 0, 1), 1.02, 50, 18, 3).xf(LM), (60, 255, 200), "n")
    p = dome((0, 0, 1), 1.05, 27, 14, 2)
    f.add("Lure1_2_pupil", p.xf(LM), INK)
    f.add("Lure1_2_iris", join(dome(unit(V(0.32, 0.36, 1)), 1.08, 11, 9, 1), dome(unit(V(-0.26, -0.30, 1)), 1.07, 6, 7, 1)).xf(LM), WHITE)
    f.add("Lure1_2", join(lidcap(34, 1.09, 104, 13, 4), lidcap(48, 1.09, 104, 13, 3).xf(R("z", 180))).xf(LM), pale)
    f.add("Lure1_2", join(*[cone(LM[:3, :3] @ V(math.sin(rad(x)), math.cos(rad(x)) * 0.62, math.cos(rad(x)) * 0.86) + LM[:3, 3], LM[:3, :3] @ (V(math.sin(rad(x)) * 1.5, math.cos(rad(x)) * 1.42, math.cos(rad(x)) * 0.92)) + LM[:3, 3], 0.030, 4) for x in (-58, -30, 0, 30, 58)]), pale)
    # ragged fins
    rays = [(b.pt(t, 90, 0.9), b.pt(t, 90, 0.9) + V(0, -l_ * 0.62, l_)) for t, l_ in ((0.02, 0.62), (0.12, 0.86), (0.24, 0.74), (0.36, 0.60), (0.46, 0.38))]
    i, o = fin(rays, (1, 0, 0), th=0.05, notch=0.66, split=0.72)
    f.add("Fin_dorsal", i, dark), f.add("Fin_dorsaltip", o, mg)
    g = fan(h.one(D(100, -18), 0.93) + V(0, 0.12, 0), unit(V(0.86, -0.62, 0.10)), V(0, -0.30, -1), np.linspace(-44, 52, 6), [0.44, 0.62, 0.70, 0.66, 0.54, 0.40], width=0.26, th=0.045, notch=0.72, split=0.72)
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tg}", g[0] if s > 0 else g[0].mirror(), dark), f.add(f"Fin_pectoraltip_{tg}", g[1] if s > 0 else g[1].mirror(), mg)
    g = fan(b.c(0.96), (0, -1, 0.08), (0, 0.08, 1), [-62, -42, -22, 0, 22, 42, 62], [0.66, 0.90, 0.84, 0.98, 0.88, 1.0, 0.74], width=0.22, th=0.05, notch=0.66, split=0.74)
    f.add("Spine1_2_fin", g[0], dark), f.add("Spine1_2_tip", g[1], mg)


# ------------------------------------------------------------------------------- Mirror Manta
@fish("Mirror Manta", "Legendary", view="top", cam=-34, tilt=34, lod=0.84, close=((-0.44, 0.80, 0.22), 0.52, -50, 14))
def mirror_manta(f):
    """A living stained-glass window: a rose window in each raised wing, one streak of light lying across all the
    panes the way it lies across a mirror, and a sunburst hand mirror on its back."""
    silver, white, aqua, teal, lead, gold, glow = (186, 208, 236), (250, 253, 255), (70, 214, 240), (18, 128, 205), (50, 60, 122), (255, 200, 72), (120, 240, 255)
    SP = 2.62  # the length of a wing along its curve; it rises toward the tip, so it shows from the side as well
    ss = np.linspace(0, SP, 201)
    th_ = np.radians(3 + 68 * (ss / SP) ** 1.2)
    px = np.concatenate([[0], np.cumsum(np.cos(th_)[:-1] * np.diff(ss))])
    pz = np.concatenate([[0], np.cumsum(np.sin(th_)[:-1] * np.diff(ss))])
    front = lambda u: 0.62 + 0.30 * math.sin(math.pi * u * 0.92) - 1.12 * u ** 2.4 - 0.95 * max(0.0, 1 - (u - 0.076) / 0.36) ** 1.2
    rear = lambda u: -0.98 + 0.24 * math.sin(math.pi * u * 0.62) + 0.17 * u ** 5
    C = V(1.16, -0.06)  # the middle of the rose window (along the wing, forward)
    S0, RR = 0.20, 0.60
    us = np.linspace(S0 / SP, 1, 60)
    edge = np.array([(u * SP, front(u)) for u in us] + [(u * SP, rear(u)) for u in us[::-1]])
    # corners of the outer panes: evenly spaced round the edge, one of them exactly at the wing tip
    walk = lambda p, n: np.stack([np.interp(np.linspace(0, 1, n), np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) / np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), p[:, k]) for k in (0, 1)], 1)
    fr, bk = walk(edge[:60], 9), walk(edge[60:], 10)
    nodes = [V(*p) for p in fr] + [V(*p) for p in bk[1:]]
    nf = len(fr) - 1
    rimpts = []  # the edge itself: smooth in front, a row of points behind
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        if i < nf:
            q = [edge[np.argmin(np.linalg.norm(edge[:60] - (a + (b - a) * w), axis=1))] for w in (1 / 3, 2 / 3)]
            rimpts += [a, V(*q[0]), V(*q[1])]
        else:
            o = unit(V(-(b - a)[1], (b - a)[0]))
            o = o if o @ ((a + b) / 2 - C) > 0 else -o
            rimpts += [a + (C - a) * 0.03, (a + b) / 2 + o * 0.15 + (b - a) * -0.12]
    rimpts += [nodes[-1], nodes[0]]
    rim = np.array(rimpts)
    ang = np.arctan2(rim[:, 1] - C[1], rim[:, 0] - C[0])
    order = np.argsort(ang)
    aa, rr = ang[order], np.linalg.norm(rim - C, axis=1)[order]  # (the edge, seen from the middle of the rose)
    aa, rr = np.concatenate([aa - TAU, aa, aa + TAU]), np.tile(rr, 3)

    def at(s, y, side=1, up=0.0):
        """a point of the wing: s along its curve, y forward, `up` above the skin"""
        d = V(s, y) - C
        q = min(1.0, float(np.linalg.norm(d) / np.interp(math.atan2(d[1], d[0]), aa, rr)))
        t = np.interp(s, ss, th_)
        h = side * (0.052 * (1 - q * q) + 0.007 + up)
        return V(np.interp(s, ss, px) - math.sin(t) * h, y, np.interp(s, ss, pz) + math.cos(t) * h)
    B_ = [S0 - 1, 1.76, 2.20, SP + 1]
    W = {}

    def put(k, nm, g, col, mt=""):
        W.setdefault((k, nm, col, mt), []).append(g)
    streak = lambda x, y: 0.10 - np.abs(0.62 * y + 0.78 * x - 1.50)
    lift = lambda v, side, up: np.array([at(p[0], p[1], side, p[2] + up) for p in v])
    # the leads
    m = len(rim)
    for side in (1, -1):
        v = np.concatenate([[V(*C, 0)]] + [np.stack([C[0] + (rim[:, 0] - C[0]) * q, C[1] + (rim[:, 1] - C[1]) * q, rim[:, 0] * 0], 1) for q in (0.36, 0.70, 1.0)])
        fs = [(0, 1 + i, 2 + i) for i in range(m - 1)] + [(1 + m * r + a, 1 + m * r + b, 1 + m * (r + 1) + c) for r in (0, 1) for i in range(m - 1) for a, b, c in ((i, i + 1, i + 1), )] + [(1 + m * r + i, 1 + m * (r + 1) + i + 1, 1 + m * (r + 1) + i) for r in (0, 1) for i in range(m - 1)]
        g = Geo(v, np.repeat(V(0, 0, 1.0)[None], len(v), 0), fs)
        for k in range(3):
            q, _ = cut_geo(g, lambda x, y, z: x - B_[k] + (0.05 if k else 0))
            q, _ = cut_geo(q, lambda x, y, z: B_[k + 1] - x)
            p = lift(q.v * V(1, 1, 0), side, 0.0)
            t = np.interp(q.v[:, 0], ss, th_)
            put(k, "", Geo(p, np.stack([-np.sin(t), t * 0, np.cos(t)], 1) * side, q.f), lead)

    def pane(poly, col, gap=0.017, high=0.026, lit=True):
        """a piece of mirror between the leads, cut like a jewel above and flat below; where the streak of light crosses it, it is white"""
        for k in range(3):
            p = [tuple(q) for q in poly]
            for a, c in ((1, -B_[k] - (0.012 if k else 0)), (-1, B_[k + 1] - 0.012)):
                p = halfclip(p, a, 0, c) if len(p) > 2 else p
            if len(p) < 3:
                continue
            q = np.array(p)
            q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 0.012]
            if len(q) < 3:
                continue
            c = q.mean(0)
            size = np.linalg.norm(q - c, axis=1).mean()
            area = 0.5 * abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)))
            if area < 0.0035:
                continue
            g1 = min(gap / size * 1.3, 0.3)
            n = len(q)
            base, ring = q + (c - q) * g1, q + (c - q) * (g1 + 0.17)
            top = np.concatenate([np.c_[base, base[:, 0] * 0], np.c_[ring, ring[:, 0] * 0 + high], [[*(c + (q[0] - c) * 0.18), high + 0.022]]])
            fs = [t for a in range(n) for t in ((a, (a + 1) % n, n + (a + 1) % n), (a, n + (a + 1) % n, n + a), (n + a, n + (a + 1) % n, 2 * n))]
            low = np.concatenate([np.c_[base, base[:, 0] * 0 + 0.012], [[*c, 0.020]]])
            fl = [(a, (a + 1) % n, n) for a in range(n)]
            for side, v, fc_ in ((1, top, fs), (-1, low, fl)):
                raw = Geo(v, np.repeat(V(0, 0, 1.0)[None], len(v), 0), fc_)
                on, off = cut_geo(raw, lambda x, y, z: streak(x, y)) if lit else (None, raw)
                t = np.interp(c[0], ss, th_)
                for w, cc in ((on, ("_white", white)), (off, col)):
                    if w is not None and len(w.f):
                        put(k, cc[0], flat(lift(w.v, side, 0.0), w.f, out=V(-math.sin(t), 0, math.cos(t)) * side), cc[1])
    SI, AQ, TE, WH = ("_silver", silver), ("_aqua", aqua), ("_teal", teal), ("_white", white)
    pol = lambda r_, a: C + V(math.cos(a), math.sin(a)) * r_
    # the rose: eight petals, sapphire between them, a ring of sixteen
    for i in range(8):
        a, h = TAU * i / 8 + TAU / 16, TAU / 16
        pane([pol(0.150, a - h * 0.72), pol(0.150, a + h * 0.72), pol(0.285, a + h * 0.86), pol(0.415, a), pol(0.285, a - h * 0.86)], WH, 0.010, 0.036, False)
        pane([pol(0.415, a), pol(0.285, a + h * 0.95), pol(0.415, a + 2 * h), pol(0.440, a + h)], TE, 0.010, lit=False)
    for i in range(16):
        a, h = TAU * i / 16, TAU / 32
        pane([pol(0.455, a - h), pol(0.455, a + h), pol(RR - 0.012, a + h), pol(RR - 0.012, a - h)], AQ if i % 2 else SI, 0.011, lit=False)
    # rays from the rose to the edge
    k0 = lambda i: max(nodes[i][0], nodes[i + 1][0]) > B_[1]  # (sapphire only on the inner piece of the wing)
    for i in range(len(nodes) - 1):
        a, b = nodes[i] - C, nodes[i + 1] - C
        ra, rb = np.linalg.norm(a), np.linalg.norm(b)
        ia, ib = C + a * (RR + 0.03) / ra, C + b * (RR + 0.03) / rb
        oa, ob = C + a * 0.955, C + b * 0.955
        tip = [] if i < nf else [C + (rimpts[nf * 3 + 1 + 2 * (i - nf)] - C) * 0.945]
        if min(ra, rb) - RR < 0.20:
            pane([ia, ib, ob, *tip, oa] if min(ra, rb) > RR + 0.05 else [ib if rb > ra else ia, ob, *tip, oa], AQ if i % 2 or k0(i) else TE)
        else:
            w = 0.46 + 0.10 * (i % 2)
            ma, mb = ia + (oa - ia) * w, ib + (ob - ib) * w
            pane([ia, ib, mb, ma], (SI, AQ)[i % 2]), pane([ma, mb, ob, *tip, oa], AQ if i % 2 == 0 else SI if i % 4 == 1 or k0(i) else TE)
    a, b = nodes[-1] - C, nodes[0] - C
    pane([C + a * (RR + 0.03) / np.linalg.norm(a), C + b * (RR + 0.03) / np.linalg.norm(b), nodes[0], nodes[-1] + V(0, 0.05)], AQ, lit=False)
    # gold round the rose, a jewel in the middle, a bright frame
    a = np.linspace(0, TAU, 33)
    for r_, w in ((RR + 0.008, 0.030), (0.135, 0.020)):
        n = 23 if r_ > 0.3 else 9
        for side in (1, -1):
            put(0, "_gold", wire(np.array([at(*pol(r_, x), side, 0.018) for x in np.linspace(0, TAU, n)]), w, 3), gold)
    n = np.interp(C[0], ss, th_)
    n = V(-math.sin(n), 0, math.cos(n))
    put(0, "_glow", crystal((0, 0, 0), (0, 0, 0.085), 0.115, 8, 0.4).xf(frame(at(*C), n)), glow, "n")
    put(0, "_glow", crystal((0, 0, 0), (0, 0, 0.05), 0.115, 8, 0.4).xf(frame(at(*C, -1), -n)), glow, "n")
    put(0, "_glow", star(at(*pol(0.52, 2.2), 1, 0.07), 0.16, n, points=4, inner=0.20, thick=0.2, up=(0, 1, 0)), glow, "n")
    k = [min(2, sum(p[0] > b for b in B_[1:3])) for p in rim]
    for j in range(3):
        for lo_, hi_, w in ((0, nf * 3 + 1, 0.048), (nf * 3, m - 1, 0.032)):
            ids = [i for i in range(lo_, hi_) if k[i] == j]
            if ids:
                ids = ([ids[0] - 1] if ids[0] > lo_ else []) + ids + ([ids[-1] + 1] if ids[-1] + 1 < hi_ else [])
                put(j, "_white", wire(np.array([at(*rim[i]) for i in ids]), w * np.array([1 - 0.5 * rim[i][0] / SP for i in ids]), 4), white)
    for (j, nm, col, mt), gs in W.items():
        g = join(*gs)
        f.add(f"Wing1_{j}{nm}", g, col, mt), f.add(f"Wing2_{j}{nm}", g.mirror(), col, mt)
    # body
    st = [(-1.06, 0.0, 0.04, 0.04, 0.06), (-0.72, 0.02, 0.17, 0.12, 0.18), (-0.22, 0.03, 0.31, 0.20, 0.37), (0.26, 0.04, 0.36, 0.24, 0.45), (0.74, 0.03, 0.34, 0.25, 0.49), (1.00, 0.0, 0.21, 0.18, 0.40), (1.11, -0.02, 0.07, 0.07, 0.22)]
    top, low = loft(st, 13, 22, 1.0, low=(192, 348))
    f.add("Head", top, silver), f.add("Head_belly", low, white)
    # the scrolls of a picture frame where other mantas have paddles
    a = np.linspace(-0.5 * math.pi, 1.75 * math.pi, 13)
    r_ = np.linspace(0.245, 0.05, 13)
    sc = np.stack([0.33 + 0.10 * np.linspace(0, 1, 13), 1.31 + np.cos(a) * r_, 0.17 + np.sin(a) * r_], 1)
    path = np.vstack([curve([(0.30, 0.72, -0.02), (0.36, 0.98, -0.09), sc[0]], 5)[:-1], sc])
    f.add("Crown", both(join(tube(path, np.interp(np.linspace(0, 1, 17), [0, 0.25, 0.8, 1], [0.115, 0.105, 0.052, 0.045]), 7), ell(sc[-1], 0.085, 9, 6))), gold)
    # eyes like clear water
    E = frame((0.405, 0.72, 0.170), (0.80, 0.46, 0.38)) @ S(0.275, 0.275, 0.185)
    big_eye(f, E, [(57, INK, ""), (51, (40, 210, 255), "n")], slit=0.86, pupil=29, sides=(1, -1), spark=(WHITE, 25, 47, 14), shine=1.1, seg=20)
    f.add("Head", both(lidcap(50, 1.09, 104, 13, 4).xf(E @ R("z", 8))), silver)
    a = np.linspace(-84, 84, 10)
    f.add("Crown", both(wire(np.array([(math.sin(rad(x)), math.cos(rad(x)) * math.sin(rad(49)), math.cos(rad(x)) * math.cos(rad(49))) for x in a]) * 1.10, 0.055 * np.sin(np.linspace(0.25, math.pi - 0.25, 10)), 3).xf(E @ R("z", 8))), gold)
    f.add("Mouth", tube(np.array([(math.sin(t) * 0.25, 1.105 - 0.05 * math.sin(t) ** 2, -0.02 - 0.075 * math.cos(t)) for t in np.linspace(-1.3, 1.3, 11)]), 0.024, 5), lead)
    # a sunburst hand mirror on its back
    M = T(0, -0.10, 0.445) @ R("x", -13)
    a = np.linspace(0, TAU, 21)
    f.add("Crown", tube(np.stack([np.cos(a) * 0.285, np.sin(a) * 0.325, a * 0 + 0.015], 1), 0.050, 6, cap=False).xf(M), gold)
    f.add("Head_glass", dome((0, 0, 1), 1, 90, 24, 3).xf(T(0, 0, -0.01) @ S(0.285, 0.325, 0.055)).xf(M), glow, "n")
    f.add("Head_gleam", join(slab([(-0.17, -0.10), (-0.09, -0.18), (0.15, 0.13), (0.08, 0.22)], 0.02, M @ T(0, 0, 0.042)), slab([(-0.04, -0.23), (0.00, -0.25), (0.20, 0.03), (0.175, 0.08)], 0.02, M @ T(0, 0, 0.040))), WHITE, "n")
    f.add("Crown", tube(curve([(M @ V(0, -0.32, 0.0, 1))[:3], (0, -0.60, 0.36), (0, -0.80, 0.25), (0, -0.98, 0.14)], 8), [0.045, 0.075, 0.052, 0.050, 0.070, 0.056, 0.050, 0.060], 7), gold)
    sh = []
    for i, x in enumerate(np.linspace(-68, 248, 15)):
        d = V(math.cos(rad(x)), math.sin(rad(x)), 0)
        b, o = d * V(0.30, 0.34, 0), unit(d + V(0, 0, 0.95))
        k = 0.72 + 0.28 * math.cos(rad(x - 90)) ** 2
        if i % 2 == 0:
            f.add("Crown", cone(b, b + o * 0.46 * k, 0.058, 5, sharp=True).xf(M), gold)
        else:
            sh.append(crystal(b, b + o * 0.40 * k, 0.085, 5, 0.62).xf(M))
    f.add("Head_shard", join(*sh), aqua)
    f.add("Head_glass", join(*[speck(V(x, y, topz(top, x, y) + 0.004), (x * 0.8, 0.45, 1), w, 4, 0.45) for x, y, w in ((0, 0.70, 0.080), (0.115, 0.64, 0.050), (-0.115, 0.64, 0.050), (0, 0.85, 0.046))]), glow, "n")
    # two long ribbons for a tail, crossing as they go, a splinter of mirror on each
    n = 19
    t = np.linspace(0, 1, n)
    c = np.stack([0.05 + 0.50 * np.sin(t * 5.2) * t ** 0.7 + 0.16 * t, -0.96 - 2.35 * t, 0.02 + 0.42 * np.sin(t * 5.6 - 0.5) * t ** 0.6 + 0.10 * t], 1)
    w = np.interp(t, [0, 0.08, 0.7, 1], [0.045, 0.085, 0.150, 0.045])
    tw = 0.55 * np.sin(t * 8 + 0.4) + 0.5
    sd = np.stack([np.cos(tw), tw * 0, np.sin(tw)], 1)
    for j in range(3):
        g = strip(c[j * 6:j * 6 + 7], sd[j * 6:j * 6 + 7], w[j * 6:j * 6 + 7], 0.020)
        if j == 2:
            d = unit(c[-1] - c[-2])
            g = join(g, crystal(c[-1] - d * 0.05, c[-1] + d * 0.36, 0.10, 5, 0.35))
        f.add(f"Tail1_{j}", both(g), (white, aqua, teal)[j])


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 0.86)
        f = Star(nm, **kw)
        fn(f)
        out.append(f.done())
        f.parts = {n: clean(g) for n, g in f.parts.items()}
    LOD[0] = 1.0
    return out


def game_neon(bpy):
    """in the previews neon shines 1.6 times as bright as its colour, like in the game"""
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    for m in bpy.data.materials:
        if m.name.startswith("C") and m.name[7:8] == "n":
            p = m.node_tree.nodes["Principled BSDF"]
            c = [lin(min(1, int(m.name[i:i + 2], 16) / 255 * 1.6)) for i in (1, 3, 5)]
            p.inputs["Base Color"].default_value = (0, 0, 0, 1)
            p.inputs["Specular IOR Level"].default_value = 0
            p.inputs["Emission Color"].default_value = (*c, 1)
            p.inputs["Emission Strength"].default_value = 1.0


VIEWS = {"s": (-90, 4), "f": (0, 4), "t": (-30, 66), "b": (-140, 25), "r": (50, 10)}


def tiles():
    import bpy
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (480, 360) if quick else (800, 600), 10 if quick else 20)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    names = [n for n in ALL if not arg("only") or n.replace(" ", "").replace("-", "") in arg("only").split(",")]
    for f in build(names):
        t0 = time.time()
        objs = fc.to_scene(bpy, f)
        game_neon(bpy)
        n, tr, lo, hi = stats(f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in (arg("views") or "a+e").split("+"):
            if v == "e":
                c, q, az, ti = f.close
                fb.aim(bpy, cam, np.array(c, float) + q * np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * 0.62, az, ti, 4 / 3)
            else:
                az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
                fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}{'' if v == 'a' else '_' + v}.png")
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s" + ("   <<<<<< OVER" if n > MAX_PARTS or tr >= MAX_TRIS else ""))
        if "list" in sys.argv:
            for nm, g in sorted(f.parts.items(), key=lambda x: -len(x[1].f)):
                print("   ", nm, len(g.f))


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        assert n <= MAX_PARTS and tr < MAX_TRIS, (f.name, n, tr)
        fc.to_scene(bpy, f, k * SPACING)
        parts = {}
        for nm in sorted(f.parts):
            g = f.parts[nm]
            a, b = g.v.min(0), g.v.max(0)
            assert (b - a).min() >= 0.004, (f.name, nm, b - a)
            tok = token(nm)
            assert tok != "g", nm
            parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok, "material": "Neon" if tok == "n" else "SmoothPlastic",
                         "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0,
                         "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
        man[f.name] = {"rarity": RARITY[f.name], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n, "parts": parts}
        print(f"{f.name}: {n} parts, {tr} triangles")
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, NAME + ".glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    print(len(man), "fish,", sum(x["partCount"] for x in man.values()), "parts,", sum(x["tris"] for x in man.values()), "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, and the see-through token"""
    was = fb.IMPORT_LUAU
    lua = was

    def swap(a, b):
        nonlocal lua
        assert a in lua, a
        lua = lua.replace(a, b)
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch7d.py (export). Puts the five made-over stars into the game.")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 7d")
    swap('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def sheet():
    """puts the finished tiles together (plain Python with Pillow, not Blender)"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda k: ImageFont.truetype("arialbd.ttf", k)
    W, w1, w2, top = 1600, 960, 640, 58
    h = w1 * 3 // 4
    H = (h + top) * len(ALL)
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[70, 88, 150]]]) * (1 - t) + np.array([[[34, 26, 78]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(ALL):
        y = i * (h + top)
        load = lambda sfx, w: Image.open(os.path.join(TILES, n.replace(" ", "") + sfx + ".png")).convert("RGBA").resize((w, w * 3 // 4), Image.LANCZOS)
        im.alpha_composite(load("", w1), (0, y + top))
        box = Image.new("RGBA", (w2 - 24, 384), (46, 40, 96, 255))
        e = load("_e", 616)
        box.alpha_composite(e.crop((0, 39, 616, 423)))
        im.alpha_composite(box, (w1 + 4, y + top - 30))
        side = load("_s", 460)
        im.alpha_composite(side, (w1 + 86, y + top + 362))
        d.text((w1 / 2, y + 24), n, font=font(32), fill="white", anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
        d.text((w1 / 2, y + 54), RARITY[n], font=font(20), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
