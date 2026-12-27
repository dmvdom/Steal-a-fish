"""Fish batch 5a: 13 ancient fish of the Lost Sea (Fossil Lagoon, Frostbite Bay, Sunken City, Ghost Harbor and the
Secret "Ancient One"). Uses the toolkit of fish_batch4.py and its rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]",
nose toward +Y, Z up, Spine/Arm/Leg/Flip segments that the swim code bends.
  * "__tNN" = see-through SmoothPlastic, NN % transparent (the amber). Not Glass: Roblox hides glowing and see-through
    things behind Glass. The import script sets it; FishBuilder keeps it.

    python assets/blender/run_slot.py fish_batch5a.py export                      .glb (whole + split), .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch5a.py tiles [only=AmberMinnow,FernGuppy] [quick] [views=a+s+f+t+b]
    python assets/blender/fish_batch5a.py sheet                                   puts the tiles together (needs Pillow)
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
                         cone, crystal, curve, cut_geo, cuts_of, dome, dragon_head, ell, eyes, fan, few, fin, flat, frame, grid_faces, headmat, horn,
                         hump, hx, join, limb, loft, mix, patch, rad, ribbon, ridge, shade, side_fins, smooth, star, stats, tail_fan, tube, unit)

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB5A_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb5a"), "tiles")
NAME = "FishBatch5a"
RARITY = {}
ALL = {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- more shapes
def facet(g):
    """the same shape with a flat shade on every face (cut stone, ice)"""
    p = g.v[g.f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    k = np.linalg.norm(n, axis=1) > 1e-9
    return flat(g.v, g.f[k], out=g.n[g.f[k]].sum(1))


def refacet(f, *starts):
    """facets every part whose name starts like this"""
    for nm in f.parts:
        if nm.startswith(starts):
            f.parts[nm] = [facet(g) for g in f.parts[nm]]


def lathe(prof, seg=24, m=None, soft=42):
    """A turned shape round Z. prof = [(radius, z)] going UP along an outside; edges sharper than `soft` stay crisp."""
    seg = max(6, seg)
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
    """a plain block, base in the middle of its floor"""
    v = [(sx * x / 2 * k, sy * y / 2 * k, h) for h, k in ((0, 1), (z, taper)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]  # (no floor: it always stands on something)
    g = flat(v, f, centre=V(0, 0, z / 2))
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


def stick(path, r, seg=4):
    """a tube with exactly `seg` sides (fb.tube never goes below 5)"""
    was, LOD[0] = LOD[0], 1.0
    try:
        return tube(np.asarray(path, float), r, seg, cap=False)
    finally:
        LOD[0] = was


def pane(p, n, w, h):
    """a lit window: just the side you can see"""
    v = [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, h, 0), (-w / 2, h, 0)]
    return flat(v, [(0, 1, 2), (0, 2, 3)], out=V(0, 0, 1)).xf(frame(p, n))


def line(pts, r=0.02, seg=5, cap=True):
    return tube(np.array(pts, float), r, seg, cap=cap)


def blade(p, d, nrm, ln, wd, th=0.018, at=0.45):
    """a small leaf or feather: a flat diamond with a ridge, 8 triangles"""
    p, d, nrm = np.asarray(p, float), unit(np.asarray(d, float)), unit(np.asarray(nrm, float))
    s = unit(np.cross(d, nrm))
    nrm = np.cross(s, d)
    m = p + d * ln * at
    v = np.array([p, m - s * wd, p + d * ln, m + s * wd, m + nrm * th, m - nrm * th])
    return join(flat(v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], out=nrm), flat(v, [(0, 1, 5), (1, 2, 5), (2, 3, 5), (3, 0, 5)], out=-nrm))


def frond(pts, nrm, ln, k=8, r=0.03, wd=0.052, n=9, r1=0.3, lean=0.75, start=0.14):
    """A fern leaf along a path: returns (stem, leaflets). ln = length of the longest leaflet."""
    p = curve(pts, 40)
    d = np.gradient(p, axis=0)
    st = tube(curve(pts, n), np.linspace(r, r * r1, n), 5)
    out = []
    for i in range(k):
        t = start + (0.97 - start) * i / (k - 1)
        j = min(39, int(t * 39))
        dd = unit(d[j])
        s = unit(np.cross(dd, np.asarray(nrm, float)))
        l_ = ln * (math.sin(math.pi * min(1, (t * 0.86 + 0.14)) ** 0.8) * 0.92 + 0.12)
        for g in (1, -1):
            out.append(blade(p[j], dd * lean + s * g, nrm, l_, wd * (0.55 + 0.45 * l_ / ln), th=0.014))
    out.append(blade(p[-2], d[-1], nrm, ln * 0.5, wd * 0.7, th=0.014))
    return st, join(*out)


def lane(f, b, cuts, t0, t1, deg, half, rgb, tag="mark", mat="", grow=1.02, n=4, sides=(1, -1)):
    """A stripe lying on the skin along the body: deg = where on the right side, half(u) = half its width in degrees."""
    for k in range(len(cuts) - 1):
        a, c = max(cuts[k], t0), min(cuts[k + 1], t1)
        if c - a < 0.004:
            continue
        for s in sides:
            G = []
            for t in np.linspace(a, c, n + 1):
                u = (t - t0) / (t1 - t0)
                h = half(u) if callable(half) else half
                dg = deg(u) if callable(deg) else deg
                G.append([b.pt(t, (dg + o * h) if s > 0 else 180 - (dg + o * h), g) for o, g in ((-1.04, 0.975), (-1, grow), (0, grow * 1.004), (1, grow), (1.04, 0.975))])
            v = np.array(G).reshape(-1, 3)
            fs = grid_faces(n + 1, 5, False)
            f.add(f"{b.names[k]}_{tag}", Geo(v, smooth(v, fs, np.repeat(np.array([b.c(t) for t in np.linspace(a, c, n + 1)]), 5, 0)), fs), rgb, mat)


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


def speck(p, n, r, sides=6, h=0.30):
    """a small round mark lying on a surface: a flat pyramid, one triangle per side"""
    v = [(math.cos(a) * r, math.sin(a) * r, -0.12 * r) for a in np.linspace(0, TAU, sides, endpoint=False)] + [(0, 0, r * h)]
    fs = [(i, (i + 1) % sides, sides) for i in range(sides)]
    return flat(v, fs, out=V(0, 0, 1)).xf(frame(p, n))


def anchor(f, name, rgb, p, mat=""):
    """The swim code hinges every fin part at the inner front of its own box. A crumb hidden inside the body,
    where the fin grows out, gives a tip that starts further out the same hinge as the rest of the fin."""
    g = flat(fb.gem(1)[0] * 0.012, fb.gem(1)[1])
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"{name}_{tg}", g.xf(T(p[0] * s, p[1], p[2])), rgb, mat)


def smile(f, pt, x0, z0, up, r=0.022, rgb=(110, 30, 46), n=9, m=None):
    """a curved line for a mouth: pt(x, z) = the skin there"""
    g = line([pt(x, z0 + up * (x / x0) ** 2) for x in np.linspace(-x0, x0, n)], r, 5)
    f.add("Mouth", g if m is None else g.xf(m), rgb)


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


def blush(f, b, t, deg, rgb, size=(0.085, 0.06), m=None):
    g = both(ell((0, 0, 0), (*size, 0.018), 10, 5).xf(frame(b.pt(t, deg, 1.0), b.nrm(t, deg))))
    f.add("Mouth_blush", g if m is None else g.xf(m), rgb)


# ------------------------------------------------------------------------------- Common
@fish("Amber Minnow", "Common", cam=-62, tilt=12, lod=1.0)
def amber(f):
    c1, c2, c3 = (255, 128, 0), (255, 184, 40), (44, 10, 2)
    prof = [(0, 0.24, 0.26, 0.26), (0.15, 0.36, 0.44, 0.40), (0.42, 0.40, 0.58, 0.54), (0.70, 0.25, 0.36, 0.32), (0.88, 0.12, 0.16, 0.15), (1, 0.08, 0.12, 0.11)]
    path = [(0, 0.92, -0.02), (0, 0.35, 0.02), (0, -0.30, 0.03), (0, -0.95, 0.06)]
    b = Body(path, prof, nose=0.13)
    cuts = [0, 0.75, 0.84, 0.92, 1.0]
    body(f, b, cuts, lambda k: c1 if k == 0 else mix(c1, (240, 96, 6), k / 3), first="Head", rings=3, nb=20, nl=0, poke=0.0, rings0=12)
    f.parts = {(nm + "__t50" if nm.startswith("Head__") else nm): g for nm, g in f.parts.items()}
    # a sheet of light down the middle, as big as the fish, and in front of it something that got stuck 50 million years ago
    core = Body(path, [(t, 0.05, u * 0.965, d * 0.965) for t, _, u, d in prof], nose=0.13)
    g = Fish("tmp")
    body(g, core, [0, 0.76], c1, name="Head", rings=8, nb=12, nl=0, poke=0.0)
    f.add("Head_glow", join(*[x for v in g.parts.values() for x in v]), (255, 178, 10), "n")
    M = T(0, -0.10, 0.04) @ R("x", 16) @ S(1.14)
    bug = [ell((0, 0.21, 0.02), (0.12, 0.095, 0.095), 10, 7), ell((0, 0.05, 0.02), (0.135, 0.12, 0.115), 10, 7), ell((0, -0.20, -0.02), (0.15, 0.19, 0.135), 11, 8)]
    for s in (1, -1):
        for y0, y1, y2 in ((0.10, 0.26, 0.22), (0.03, 0.04, 0.10), (-0.04, -0.20, -0.16)):
            bug.append(line([(0.11 * s, y0, -0.03), (0.15 * s, (y0 + y1) / 2 + 0.02, -0.18), (0.14 * s, y1, -0.22), (0.13 * s, y2, -0.32)], 0.022, 5))
        bug.append(line([(0.07 * s, 0.27, 0.08), (0.10 * s, 0.33, 0.18), (0.12 * s, 0.42, 0.20)], 0.017, 5))
    f.add("Head_bug", join(*bug).xf(M), c3)
    f.add("Head_wing", both(join(blade((0.13, 0.06, 0.10), (0.10, -0.75, 0.62), (1, 0, 0), 0.33, 0.085, 0.03, 0.6), blade((0.13, 0.02, 0.08), (0.10, -1, 0.22), (1, 0, 0), 0.30, 0.07, 0.03, 0.6))).xf(M), (255, 240, 190))
    f.add("Head_bugeye", both(ell((0.10, 0.265, 0.05), (0.035, 0.044, 0.046), 8, 6)).xf(M), WHITE)
    eyes(f, b.pt(0.17, 22, 0.93), (0.80, 0.58, 0.18), 0.195, iris=(24, 170, 166), lid=0.10, tilt=-8, lid_rgb=c2, look=(0.06, 0.02), pupil=34)
    smile(f, lambda x, z: front(b, x, z), 0.15, -0.155, 0.055, 0.022, c3)
    blush(f, b, 0.15, -26, (255, 84, 50))
    # a drip of resin for a quiff, more under the belly
    f.add("Crest", tube(curve([(0, 0.44, 0.44), (0, 0.42, 0.60), (0, 0.30, 0.72), (0, 0.15, 0.71), (0, 0.13, 0.62)], 10), [0.15, 0.115, 0.092, 0.08, 0.07, 0.066, 0.066, 0.066, 0.06, 0.03], 9), c2)
    for y, l_, r in ((0.20, 0.17, 0.075), (-0.02, 0.28, 0.095), (-0.25, 0.14, 0.065)):
        t = (0.92 - y) / 1.87
        p = b.pt(t, -90, 0.93)
        f.add("Head_drip", tube(np.array([p, p - V(0, 0, l_ * 0.35), p - V(0, 0, l_ * 0.75), p - V(0, 0, l_)]), [r * 1.5, r * 0.66, r * 0.86, r * 0.5], 9), c2)
    ridge(f, b, cuts, hump((0.42, 0.06), (0.52, 0.32), (0.66, 0.24), (0.80, 0.06)), c2, per=5, lean=0.75, notch=0.90, th=0.045, t0=0.46, t1=0.80, tips=(255, 104, 0), tmat="")
    side_fins(f, b, 0.40, 0.46, c2, n=5, a0=-2, a1=66, deg=-30, width=0.18, droop=-0.22, notch=0.92, th=0.04)
    tail_fan(f, b, cuts, [0.50, 0.62, 0.50, 0.38, 0.50, 0.62, 0.50], [-62, -42, -20, 0, 20, 42, 62], c2, tips=(255, 110, 0), tmat="n", notch=0.92, th=0.04, width=0.16)


@fish("Fern Guppy", "Common", cam=-62, tilt=12, lod=0.95)
def fern(f):
    c1, c2, c3 = (58, 158, 66), (250, 240, 176), (24, 92, 52)
    lime, rust = (168, 232, 60), (255, 128, 34)
    b = Body([(0, 0.80, 0.0), (0, 0.3, 0.02), (0, -0.25, 0.02), (0, -0.72, 0.05)], [(0, 0.26, 0.24, 0.26), (0.15, 0.37, 0.37, 0.38), (0.42, 0.40, 0.44, 0.46), (0.70, 0.23, 0.27, 0.26), (1, 0.09, 0.14, 0.13)], nose=0.13)
    cuts = [0, 0.60, 0.74, 0.87, 1.0]
    body(f, b, cuts, lambda k: mix(c1, (40, 128, 60), k / 4), c2, first="Head", rings=3, nb=13, nl=7, poke=0.0, rings0=11, low=208)
    # the tail: a peacock's fan of ferns
    root = b.c(0.98)
    for i, a in enumerate((-66, -33, 0, 33, 66)):
        x = 0.07 * (-1) ** i
        d, e = V(0, -math.cos(rad(a)), math.sin(rad(a))), V(0, math.sin(rad(a)), math.cos(rad(a)))
        ln = (0.98, 1.16, 1.26, 1.16, 0.98)[i]
        s = 1 if a > 0 else -1 if a < 0 else 0
        st, lv = frond([root, root + d * ln * 0.4 + V(x, 0, 0) - e * 0.02 * s, root + d * ln * 0.78 + V(x, 0, 0) + e * 0.04 * s, root + d * ln * 0.96 + V(x, 0, 0) + e * 0.20 * s], (1, 0, 0), 0.30, k=8, r=0.040, wd=0.082, n=6)
        f.add("Spine1_2_stem", st, c3)
        f.add("Spine1_2_leaf", lv, lime if i % 2 == 0 else (110, 206, 60))
    # ferns carry orange dots
    f.add("Spine1_2_spore", join(*[ell(root + V(0, -math.cos(rad(a)) * q, math.sin(rad(a)) * q), 0.075, 8, 6) for a in (-50, -17, 17, 50) for q in (0.66,)]), rust)
    st, lv = frond([b.pt(0.42, 90, 0.95), b.pt(0.42, 90) + V(0, -0.10, 0.34), b.pt(0.42, 90) + V(0, -0.40, 0.58), b.pt(0.42, 90) + V(0, -0.74, 0.50)], (1, 0, 0), 0.25, k=7, r=0.034, wd=0.074, n=6)
    f.add("Fin_dorsal", st, c3), f.add("Fin_dorsal", lv, lime)
    p = b.pt(0.42, -20, 0.9)
    st, lv = frond([p, p + V(0.24, -0.12, -0.05), p + V(0.44, -0.34, -0.14), p + V(0.50, -0.58, -0.26)], unit(V(0.5, 0.35, 1)), 0.22, k=6, r=0.030, wd=0.07, n=5)
    for s, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tg}", st if s > 0 else st.mirror(), c3)
        f.add(f"Fin_pectoral_{tg}", lv if s > 0 else lv.mirror(), lime)
    # a young curled-up frond for a quiff
    for x, k, y in ((0, 1.0, 0.26), (0.16, 0.62, 0.20), (-0.16, 0.62, 0.20)):
        a = np.linspace(0, TAU * 1.45, 17)
        q = 0.215 * (1 - a / a[-1] * 0.80)
        sp = np.stack([0 * a, 0.02 + np.cos(a + math.pi) * -q - 0.215 + 0.215, 0.52 + np.sin(a) * q], 1)
        stem = curve([(0, -0.03, -0.12), (0, 0.06, 0.10), (0, 0.17, 0.32), tuple(sp[0])], 6)[:-1]
        g = tube(np.concatenate([stem, sp]), np.concatenate([np.linspace(0.080, 0.070, 5), np.linspace(0.070, 0.040, 17)]), 6)
        f.add("Crest", g.xf(T(x, y, b.pt((0.8 - y) / 1.55, 90)[2] - 0.02) @ R("y", 60 * x) @ S(k)), lime if k == 1 else (110, 206, 60))
    f.add("Head_spots", join(*[ell((0, 0, 0), (q, q, 0.02), 9, 5).xf(frame(b.pt(t, d, 1.0), b.nrm(t, d))) for t, d0, q in ((0.42, 30, 0.062), (0.50, 10, 0.05), (0.52, 44, 0.045), (0.40, 58, 0.045)) for d in (d0, 180 - d0)]), rust)
    eyes(f, b.pt(0.20, 18, 0.93), (0.84, 0.52, 0.16), 0.205, iris=rust, lid=0.10, tilt=-8, lid_rgb=c1, look=(0.08, 0.02), pupil=33)
    smile(f, lambda x, z: front(b, x, z), 0.14, -0.135, 0.05, 0.020, c3)
    blush(f, b, 0.16, -24, (255, 150, 120))


def flake(R0, r=0.05, seg=4, branch=((0.42, 0.30), (0.70, 0.22)), arms=range(6), tip=True):
    """a snowflake in the XY plane; core = the lines that glow"""
    out, core = [], []
    if len(arms) == 6:
        out.append(crystal((0, 0, -r * 1.3), (0, 0, r * 1.3), R0 * 0.22, 6, 0.999))
    for i in arms:
        a = TAU * i / 6
        d = V(math.cos(a), math.sin(a), 0)
        out.append(bar((0, 0, 0), d * R0 * (0.86 if tip else 1), r, r * 0.8, seg))
        if tip:
            out.append(blade(d * R0 * 0.74, d, (0, 0, 1), R0 * 0.34, r * 2.1, r * 1.1, 0.42))
        core.append(bar(d * R0 * 0.10, d * R0 * 0.80, r * 0.50, seg=4))
        for u, l_ in branch:
            for s in (1, -1):
                e = V(math.cos(a + s * rad(58)), math.sin(a + s * rad(58)), 0)
                out.append(bar(d * R0 * u, d * R0 * u + e * R0 * l_, r * 0.80, r * 0.55, seg))
    return join(*out), join(*[g.xf(T(0, 0, s * r * 0.62)) for g in core for s in (1, -1)])


@fish("Snowflake Tetra", "Common", cam=-64, tilt=12, lod=0.95)
def snow(f):
    c1, c2, c3 = (74, 160, 255), (236, 248, 255), (28, 92, 214)
    b = Body([(0, 0.86, -0.02), (0, 0.35, 0.0), (0, -0.25, 0.02), (0, -0.80, 0.03)], [(0, 0.22, 0.22, 0.22), (0.14, 0.31, 0.38, 0.36), (0.44, 0.36, 0.62, 0.58), (0.72, 0.20, 0.32, 0.30), (1, 0.08, 0.14, 0.13)], nose=0.12)
    cuts = [0, 0.60, 0.74, 0.87, 1.0]
    body(f, b, cuts, lambda k: mix(c1, c3, k / 4), c2, first="Head", rings=3, nb=15, nl=7, poke=0.0, rings0=12, low=212)
    lane(f, b, cuts, 0.31, 0.985, lambda u: 8 - 8 * u, lambda u: 1.0 + 13 * math.sin(math.pi * min(1, u * 1.02) ** 0.62) ** 0.8, (20, 210, 255), tag="glow", mat="n", n=7)
    # it wears the snow it swam through
    wave = lambda x, y, z: z - 0.20 - 0.075 * np.sin(y * 15 + 0.7) - 0.45 * np.abs(y - 0.16) ** 1.6 - 0.05 * np.sin(x * 14)
    recut(f, "Head__", wave, "Head_snow", WHITE)
    f.add("Head_snow", join(ell((0, 0.38, 0.47), (0.21, 0.23, 0.15), 12, 8), ell((0.02, 0.16, 0.60), (0.22, 0.24, 0.17), 12, 8), ell((-0.02, -0.08, 0.60), (0.17, 0.20, 0.13), 11, 7), ell((0.05, 0.22, 0.75), (0.13, 0.14, 0.11), 10, 7)), WHITE)
    # the tail is one great snowflake
    g, core = flake(0.72, 0.052)
    M = T(0, -1.40, 0.03) @ R("y", 90) @ R("z", 0)
    f.add("Spine1_2_flake", g.xf(M), WHITE)
    f.add("Spine1_2_glow", core.xf(M), (30, 190, 255), "n")
    # half flakes for the other fins
    for s, z in ((1, 0.62), (-1, -0.54)):
        rays = [join(bar((0, 0, 0), V(0, -math.cos(rad(q)), s * math.sin(rad(q))) * l_, 0.040, 0.022), blade(V(0, -math.cos(rad(q)), s * math.sin(rad(q))) * l_ * 0.78, V(0, -math.cos(rad(q)), s * math.sin(rad(q))), (1, 0, 0), 0.16, 0.065, 0.04, 0.45),
                     *[bar(V(0, -math.cos(rad(q)), s * math.sin(rad(q))) * l_ * 0.55, V(0, -math.cos(rad(q)), s * math.sin(rad(q))) * l_ * 0.55 + V(0, -math.cos(rad(q + e)), s * math.sin(rad(q + e))) * 0.14, 0.030, 0.018) for e in (56, -56)]) for q, l_ in ((78, 0.40), (42, 0.46), (8, 0.36))]
        f.add("Fin_back" if s > 0 else "Fin_under", join(*rays).xf(T(0, -0.16 if s > 0 else -0.04, z - 0.10 * s)), c2 if s < 0 else (150, 214, 255))
    side_fins(f, b, 0.44, 0.44, c2, n=5, a0=-6, a1=66, deg=-14, width=0.18, droop=-0.08, notch=0.62, th=0.04)
    eyes(f, b.pt(0.20, 12, 0.92), (0.86, 0.50, 0.12), 0.215, iris=(30, 110, 235), lid=0.08, tilt=-6, lid_rgb=c1, look=(0.08, 0.02), pupil=33)
    smile(f, lambda x, z: front(b, x, z), 0.12, -0.145, 0.05, 0.020, (28, 60, 130))
    blush(f, b, 0.17, -28, (255, 160, 200))


# ------------------------------------------------------------------------------- Uncommon
@fish("Trilobite Pup", "Uncommon", cam=-42, tilt=13, lod=0.89)
def pup(f):
    c1, c2, c3 = (196, 118, 50), (255, 228, 174), (100, 48, 24)
    red, gold = (232, 44, 52), (255, 204, 56)
    # head: a cream face under a cap of shell
    M = T(0, 0.56, 0.44)
    fb_ = Ball((0.53, 0.46, 0.46), 2.3)
    f.add("Head_face", fb_.geo(18, 11).xf(M), c2)
    hb = Ball((0.61, 0.54, 0.53), 2.2)
    rim = lambda x, y, z: z - 0.235 - 0.55 * np.minimum(y - 0.12, 0) + 0.075 * np.cos(x * 9.0) * (y > 0)
    top, _ = cut_geo(hb.geo(22, 13), rim)
    f.add("Head", top.xf(M), c1)
    edge = []
    for q in np.linspace(0, TAU, 27):
        lo, hi = -1.6, 1.6
        for _ in range(16):
            mid = (lo + hi) / 2
            p = hb.one((math.cos(q), math.sin(q), mid))
            lo, hi = (mid, hi) if rim(*[np.array([w]) for w in p])[0] < 0 else (lo, mid)
        edge.append(hb.one((math.cos(q), math.sin(q), lo), 0.985))
    f.add("Head_rim", tube(np.array(edge), 0.052, 6, cap=False).xf(M), c3)
    # the bumpy middle of a trilobite's head
    f.add("Head_rim", join(ell((0, 0.10, 0.48), (0.17, 0.28, 0.12), 12, 7), both(join(*[ell((0.24, y, 0.44 - 0.04 * i), (0.07, 0.08, 0.055), 7, 5) for i, y in enumerate((0.12, -0.06, -0.22))]))).xf(M), c3)
    # cheek spines, hanging like a puppy's ears
    ear = tube(curve([(0.44, -0.02, 0.24), (0.66, -0.04, 0.24), (0.80, -0.08, 0.02), (0.82, -0.14, -0.26), (0.80, -0.20, -0.46)], 8), [0.08, 0.15, 0.20, 0.225, 0.22, 0.18, 0.11, 0.02], 8, side=(0.25, 1, 0), flatten=0.42)
    f.add("Horns", both(ear).xf(M), c3)
    # muzzle, nose, tongue
    f.add("Head_face", join(both(ell((0.12, 0.42, -0.15), (0.165, 0.135, 0.12), 11, 7)), ell((0, 0.36, -0.27), (0.15, 0.12, 0.08), 10, 6)).xf(M), (255, 244, 216))
    f.add("Snout", ell((0, 0.555, -0.045), (0.105, 0.066, 0.074), 11, 8).xf(M), INK)
    f.add("Eye_shine", ell((-0.035, 0.605, -0.012), (0.030, 0.018, 0.020), 7, 5).xf(M), WHITE, "n")
    f.add("Mouth", line([(-0.22, 0.45, -0.17), (-0.14, 0.53, -0.235), (0, 0.555, -0.17), (0.14, 0.53, -0.235), (0.22, 0.45, -0.17)], 0.018, 5).xf(M), c3)
    f.add("Mouth_tongue", tube(curve([(0.03, 0.44, -0.22), (0.04, 0.56, -0.27), (0.05, 0.585, -0.38), (0.05, 0.56, -0.47)], 6), [0.055, 0.08, 0.09, 0.09, 0.075, 0.03], 8, side=(1, 0, 0), flatten=0.35).xf(M), (255, 104, 134))
    f.add("Head", fb_.spot((-0.50, 0.86, 0.14), 0.36, grow=1.02, seg=14).xf(M), c1)
    eyes(f, V(0.245, 0.385, 0.085) + V(0, 0.56, 0.44), (0.42, 1, 0.10), 0.180, iris=(150, 78, 26), lid=0.10, tilt=-16, lid_rgb=c1, look=(0.0, 0.05), pupil=36, iris_deg=52)
    # collar with an ammonite tag
    f.add("Neck", tube(np.array([(math.cos(q) * 0.45, 0.14 + 0.06 * math.sin(q), 0.31 + math.sin(q) * 0.40) for q in np.linspace(0, TAU, 21)]), 0.070, 6, cap=False), red)
    f.add("Jewel", join(ell((0, 0.52, -0.09), (0.125, 0.045, 0.125), 12, 7), line([(math.cos(q) * (0.092 - q * 0.0085), 0.566, -0.09 + math.sin(q) * (0.092 - q * 0.0085)) for q in np.linspace(0, 8.5, 16)], 0.015, 4)), gold)
    # body: three lobes, plate by plate, then a tail that never stops wagging
    n = 4
    for k in range(n):
        y, sc = 0.0 - k * 0.265, 1 - 0.115 * k
        A = T(0, y, 0.24) @ R("x", 10)
        up, _ = cut_geo(Ball((0.58 * sc, 0.19, 0.37 * sc), 2.4).geo(16, 9), lambda x, y_, z: z + 0.08)
        f.add(f"Spine1_{k}", up.xf(A), c1 if k % 2 == 0 else (222, 148, 72))
        f.add(f"Spine1_{k}_belly", Ball((0.45 * sc, 0.17, 0.31 * sc), 2.2).geo(10, 6).xf(A @ T(0, 0, -0.06)), c2)
        f.add(f"Spine1_{k}_ridge", join(ell((0, 0, 0.36 * sc), (0.17 * sc, 0.145, 0.085), 9, 6), both(cone((0.53 * sc, 0, -0.02), (0.74 * sc, -0.15, -0.12), 0.095, 6, sharp=True))).xf(A), c3)
    A = T(0, -n * 0.265 + 0.02, 0.24)
    f.add(f"Spine1_{n}", Ball((0.32, 0.20, 0.20), 2.2).geo(12, 8).xf(A), c1)
    f.add(f"Spine1_{n}_ridge", tube(curve([(0, -0.10, 0.08), (0, -0.30, 0.16), (0, -0.44, 0.36), (0, -0.40, 0.60), (0, -0.24, 0.72)], 9), [0.10, 0.10, 0.095, 0.09, 0.082, 0.07, 0.055, 0.036, 0.01], 7).xf(A), c3)
    for s in (1, -1):
        for k in range(3):
            y = 0.10 - k * 0.36
            hip = V((0.33 - 0.03 * k) * s, y, 0.10)
            knee, foot = hip + V(0.15 * s, 0.03, -0.12), hip + V(0.17 * s, 0.05, -0.34)
            nm = f"Leg{k + 1 + (0 if s > 0 else 3)}"
            limb(f, nm, [hip, knee, foot], [0.115, 0.10, 0.09], [c1, c2], seg=6, per=2)
            f.add(nm + "_1", ell(foot + V(0, 0.05, 0.0), (0.12, 0.155, 0.080), 8, 6), c2)


@fish("Penguin Puffer", "Uncommon", cam=-34, tilt=10, lod=0.95)
def penguin(f):
    c1, c2, c3 = (34, 46, 92), (250, 252, 255), (255, 146, 26)
    red, dark = (236, 40, 62), (20, 28, 60)
    b = Ball((0.84, 0.78, 0.84), 2.15)

    def bib(x, y, z):
        two = np.maximum(1 - np.hypot((x - 0.27) / 0.37, (z - 0.24) / 0.37), 1 - np.hypot((x + 0.27) / 0.37, (z - 0.24) / 0.37))
        return np.where(y > 0, np.maximum(two, 1 - np.hypot(x / 0.62, (z + 0.42) / 0.62)), -1.0)
    on, off = cut_geo(b.geo(32, 21), lambda x, y, z: bib(x, y, z) + 1e-6)
    f.add("Head", off, c1), f.add("Head_belly", on, c2)
    eyes(f, b.one((0.40, 0.84, 0.30), 0.965), (0.40, 0.88, 0.20), 0.205, iris=(40, 130, 240), lid=0.10, tilt=-8, lid_rgb=c2, look=(-0.04, 0.02), pupil=36, iris_deg=50)
    # an open, happy beak
    P = T(*b.one((0, 1, 0.10), 0.96))
    up = loft([(-0.04, 0.0, 0.10, 0.02, 0.20), (0.08, 0.0, 0.095, 0.02, 0.175), (0.20, -0.015, 0.06, 0.02, 0.10), (0.27, -0.04, 0.02, 0.02, 0.025)], 8, 14)
    lo = loft([(-0.04, 0.0, 0.02, 0.06, 0.16), (0.07, 0.0, 0.02, 0.06, 0.13), (0.17, 0.01, 0.015, 0.03, 0.05)], 7, 12)
    f.add("Snout", join(up, lo.xf(T(0, 0, -0.045) @ R("x", -24))).xf(P), c3)
    f.add("Mouth", ell((0, 0.045, -0.035), (0.135, 0.09, 0.045), 11, 6, R("x", -12)).xf(P), (190, 36, 60))
    f.add("Mouth_blush", both(b.spot((0.62, 0.78, 0.02), 0.115, seg=11, rings=1, grow=1.012)), (255, 150, 170))
    # the scarf goes once round, just under the beak, and streams out behind
    pal = (red, (255, 244, 236))
    N = 18
    ring = lambda q: b.one((math.cos(q), math.sin(q), -0.17 - 0.10 * math.sin(q)), 1.0)
    for i in range(N):
        q = np.linspace(TAU * i / N, TAU * (i + 1) / N, 3)
        f.add("Head_scarf" if i % 3 else "Head_scarf_stripe", tube(np.array([ring(x) for x in q]), 0.125, 7, cap=False), pal[0 if i % 3 else 1])
    kn = ring(rad(152)) * 1.05
    f.add("Head_scarf", ell(kn, (0.13, 0.15, 0.16), 11, 8), red)
    for j, (z1, ln) in enumerate(((0.34, 1.0), (-0.16, 0.86)), 1):
        path = curve([kn, kn + V(-0.20, -0.24, z1 * 0.4 + 0.02), kn + V(-0.18, -0.58 * ln, z1 * 0.75 - 0.06), kn + V(-0.28, -0.98 * ln, z1 + 0.06)], 13)
        w = np.linspace(0.10, 0.17, 13)
        for a_, z_, col, k in ((0, 5, red, 0), (4, 9, red, 1), (8, 11, pal[1], 1), (10, 13, red, 1)):
            f.add(f"Tail{j}_{k}" + ("_stripe" if col is pal[1] else ""), tube(path[a_:z_], w[a_:z_], 8, side=(0.15, 0, 1), flatten=0.26), col)
        e, dd = path[-1], unit(path[-1] - path[-2])
        for o in (-0.12, -0.04, 0.04, 0.12):
            f.add(f"Tail{j}_1_stripe", bar(e + V(0, 0, o), e + V(0, 0, o * 1.25) + dd * 0.13, 0.030, 0.022), pal[1])
    # flippers held out, feet paddling, a tuft and a few soft spikes
    fl = Ball((0.34, 0.17, 0.065), 2.2).geo(16, 9)
    F = T(0.78, -0.02, -0.12) @ R("z", -16) @ R("y", 24) @ T(0.24, 0, 0)
    t_, l_ = cut_geo(fl, lambda x, y, z: z + 0.004)
    for s, tg in ((1, "R"), (-1, "L")):
        for g, col in ((t_, c1), (l_, c2)):
            g = g.xf(F)
            f.add(f"Fin_pectoral_{tg}", g if s > 0 else g.mirror(), col)
    feet = []
    for s in (1, -1):
        A = T(0.31 * s, 0.10, -0.80) @ R("z", -14 * s) @ R("x", -12)
        feet += [ell((0.105 * i, 0.16 - 0.03 * abs(i), 0), (0.068, 0.155, 0.055), 9, 6, R("z", -20 * i)).xf(A) for i in (-1, 0, 1)] + [ell((0, 0.02, 0.01), (0.15, 0.12, 0.07), 10, 6).xf(A)]
    f.add("Head_feet", join(*feet), c3)
    top = b.one((0, 0.06, 1))
    f.add("Crest", join(*[horn([top - V(0, 0, 0.05), top + V(x * 0.5, 0.06, h * 0.6), top + V(x, 0.12 - abs(x) * 0.4, h)], 0.062, 6, 6) for x, h in ((0, 0.34), (0.15, 0.25), (-0.15, 0.25))]), c1)
    sp = []
    for i in range(44):
        z = 1 - 2 * (i + 0.5) / 44
        t, q = i * 2.399963, math.sqrt(1 - z * z)
        d = V(math.cos(t) * q, math.sin(t) * q, z)
        if d[1] > 0.22 or d[1] < -0.93 or -0.50 < d[2] < 0.04:
            continue
        p = b.one(d)
        sp.append(cone(p - d * 0.03, p + unit(d + V(0, -0.35, 0)) * 0.16, 0.066, 6, sharp=True))
    f.add("Spikes", join(*sp), (92, 122, 196))
    y = -0.74
    f.add("Spine1_0", tube(np.array([(0, y + 0.10, 0.0), (0, y - 0.12, 0.02), (0, y - 0.26, 0.04)]), [0.26, 0.16, 0.10], 10), c1)
    f.add("Spine1_1", fan((0, y - 0.20, 0.04), V(0, -1, 0.05), V(0, 0, 1), np.linspace(-54, 54, 7), [0.36, 0.44, 0.40, 0.34, 0.40, 0.44, 0.36], width=0.16, notch=0.93, th=0.045), c3)


# ------------------------------------------------------------------------------- Rare
@fish("Baby Ammonite", "Rare", cam=-66, tilt=10, lod=0.87)
def ammonite(f):
    skin, tip, c3 = (34, 186, 178), (186, 255, 226), (18, 104, 116)
    pal = [((255, 238, 204), (222, 92, 38)), ((255, 206, 116), (226, 58, 84)), ((112, 232, 206), (124, 76, 214))]
    # the shell: a coil of ribs, sandy outside, opal toward the middle
    C, ap, R1, shrink, turns = V(0, -0.30, 0.36), rad(-48), 0.76, math.log(1 / 0.47), 2.45
    ribs = 40
    ph = np.linspace(0, turns * TAU, ribs + 1)
    # ribs get narrower toward the middle, so they are spread along the curve of the shell, not by angle
    dens = np.exp(-shrink * ph / TAU * 0.55)
    cum = np.concatenate([[0], np.cumsum((dens[1:] + dens[:-1]) / 2)])
    ph = np.interp(np.linspace(0, cum[-1], ribs + 1), cum, ph)

    def at(p, k=1.0):
        q = R1 * math.exp(-shrink * p / TAU)
        a = ap - p
        return C + V(0, math.cos(a), math.sin(a)) * q, 0.44 * q * k
    for i in range(ribs):
        w = ph[i + 1] - ph[i]
        us = ph[i] + w * np.array([-0.10, 0.22, 0.78, 1.10])
        pt, rr = zip(*[at(max(0, u), k) for u, k in zip(us, (0.92, 1.08, 1.08, 0.92))])
        g = tube(np.array(pt), np.array(rr) * 1.22, 12 if i < 16 else 9, side=(1, 0, 0), flatten=1 / 1.22, cap=False)
        z = min(2, int(ph[i] / TAU / turns * 3.2))
        f.add(f"Head_shell{'abc'[z]}{i % 2}", g, pal[z][i % 2])
    e, q = at(ph[-1])
    f.add("Head_gem", ell(e + V(0, 0.015, 0.02), (0.105, 0.105, 0.105), 11, 8), (255, 160, 20), "n")
    f.add("Head_shellc1", ell(e + V(0, 0.015, 0.02), (0.050, 0.20, 0.20), 14, 7), pal[2][1])
    mouth, q = at(0)
    d = unit(V(0, -math.sin(ap), math.cos(ap)))
    f.add("Head_shella0", tube(np.array([mouth + V(math.cos(a) * q * 1.24, 0, 0) + np.cross(d, V(1, 0, 0)) * math.sin(a) * q * 1.05 for a in np.linspace(0, TAU, 21)]), 0.062, 6, cap=False), pal[0][0])
    # the little one inside
    H = mouth + d * 0.10 + V(0, 0.21, -0.02)
    b = Ball((0.45, 0.40, 0.41), 2.1)
    A = T(*H)
    f.add("Head", join(b.geo(20, 13).xf(A), tube(np.array([mouth - d * 0.18, mouth, H]), [0.27, 0.32, 0.32], 12, side=(1, 0, 0))), skin)
    hood = Ball((0.40, 0.40, 0.42), 2.1)
    cap, _ = cut_geo(hood.geo(20, 11).xf(T(0, -0.05, 0.075)), lambda x, y, z: z - 0.17 - 0.30 * np.abs(x) - 0.35 * np.minimum(y, 0) + 0.10 * (y > 0) * y * 4)
    f.add("Crest", cap.xf(A), pal[0][1])
    eyes(f, V(0.255, 0.245, 0.09) + H, (0.66, 0.80, 0.14), 0.205, iris=(255, 150, 30), lid=0.06, tilt=-10, lid_rgb=skin, look=(-0.02, 0.03), pupil=35, iris_deg=49)
    smile(f, lambda x, z: b.one((x, 0.40, z), 1.01) + H, 0.075, -0.075, 0.026, 0.018, (12, 62, 74))
    f.add("Mouth_blush", both(b.spot((0.66, 0.74, -0.16), 0.13, seg=10, rings=1, grow=1.012)).xf(A), (255, 140, 150))
    f.add("Head_spots", both(join(*[b.spot(p, r, seg=8, rings=1, grow=1.014) for p, r in (((0.90, 0.10, 0.34), 0.13), ((0.95, 0.16, -0.02), 0.09), ((0.84, 0.30, -0.36), 0.075))])).xf(A), c3)
    # stubby arms round the mouth, all different, tips lit up
    D = unit(V(0, 0.62, -0.80))
    U = np.cross(V(1, 0, 0), D)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        o = V(1, 0, 0) * math.cos(a) + U * math.sin(a)
        p = H + b.one(unit(D * 1.0 + o * 0.52), 0.90)
        ln = 0.44 + 0.08 * math.sin(i * 2.3)
        c = curve([p, p + D * ln * 0.40 + o * ln * 0.34, p + D * ln * 0.62 + o * ln * 0.80, p + D * ln * 0.46 + o * ln * 1.14], 11)
        r = np.linspace(0.105, 0.050, 11)
        f.add(f"Arm{i + 1}_0", tube(c[:6], r[:6], 7), skin)
        f.add(f"Arm{i + 1}_1", join(tube(c[5:], r[5:], 7), ell(c[-1], 0.066, 7, 5)), tip)


@fish("Icicle Seahorse", "Rare", cam=-62, tilt=8, lod=0.80)
def icicle(f):
    c1, c2, c3 = (62, 150, 255), (222, 246, 255), (28, 84, 214)
    glow, ice = (24, 176, 255), (156, 220, 255)
    b, cuts, m = fb.seahorse(f, lambda k: mix(c1, c3, k / 9), c2, ice, (30, 120, 240), girth=1.10, eyesize=0.20, armor=0.10, lid=0.08, blush=(255, 168, 214), dorsal=0.3)
    for nm in [n for n in f.parts if n.startswith("Fin_")]:
        del f.parts[nm]
    refacet(f, "SpineV1")
    down = lambda p, l_, r, lean=(0, -0.22, 0): crystal(np.asarray(p, float) + V(0, 0, 0.05), np.asarray(p, float) + np.asarray(lean, float) * l_ + V(0, 0, -l_), r, 5, 0.18)
    f.parts = {(nm.replace("__c781E36", "__c1C3C9C") if nm.startswith("Mouth__") else nm): g for nm, g in f.parts.items()}
    # it stood under a frozen waterfall: a ledge of snow down its back, hung with icicles
    for k, t, l_ in ((0, 0.045, 0.62), (1, 0.13, 0.86), (2, 0.215, 1.00), (3, 0.305, 0.98), (4, 0.40, 0.74), (5, 0.50, 0.50)):
        n = b.nrm(t, 90)
        for x, q, o in ((0, 1.0, 0.17), (0.155, 0.70, 0.06), (-0.155, 0.70, 0.06)):
            p = b.pt(t, 90, 0.95) + n * o + V(x, 0, 0)
            f.add(f"SpineV1_{k}_ice", down(p, l_ * q, (0.085 + 0.055 * l_) * (0.45 + 0.55 * q), (0, -0.40, 0)), (124, 208, 255) if k % 2 == 0 else (196, 238, 255))
        f.add(f"SpineV1_{k}_snow", ell(b.pt(t, 90, 0.96) + n * 0.10 + V(0, 0, 0.06), (0.25, 0.20, 0.13), 9, 6), WHITE)
    # icicles under the chin and the snout, snow on top
    f.add("Snout", join(*[down((x, y, -0.10 - 0.03 * (y < 0.3)), l_, r, (0, 0.05, 0)) for x, y, l_, r in ((0, 0.70, 0.24, 0.045), (0.03, 0.56, 0.17, 0.038), (-0.02, 0.45, 0.30, 0.045), (0.09, 0.16, 0.20, 0.045), (-0.09, 0.16, 0.20, 0.045))]).xf(m), c2)
    f.add("Head_snow", join(ell((0, -0.02, 0.33), (0.23, 0.26, 0.11), 12, 7), ell((0, 0.20, 0.22), (0.14, 0.16, 0.08), 10, 6), ell((0, 0.60, 0.06), (0.08, 0.15, 0.045), 9, 6), both(ell((0.17, -0.06, 0.28), (0.12, 0.17, 0.09), 9, 6))).xf(m), WHITE)
    # a crown of ice, lit from inside
    f.add("Crown", join(crystal((0, 0.02, 0.32), (0, 0.06, 1.06), 0.125, 6, 0.66), both(crystal((0.12, -0.02, 0.32), (0.36, -0.04, 0.84), 0.105, 6, 0.66)), crystal((0, -0.18, 0.28), (0, -0.40, 0.78), 0.088, 6, 0.66)).xf(m), ice)
    f.add("CrownGlow", join(both(crystal((0.07, 0.10, 0.32), (0.16, 0.22, 0.68), 0.056, 5, 0.6)), both(crystal((0.10, -0.12, 0.32), (0.24, -0.24, 0.66), 0.056, 5, 0.6))).xf(m), glow, "n")
    # ears: little fans of crystals
    ear = join(*[crystal((0.22, -0.18, 0.0), V(0.22, -0.18, 0) + V(0.62 * math.cos(rad(a)) * l_, -0.72 * math.cos(rad(a)) * l_, math.sin(rad(a)) * l_), 0.050, 5, 0.6) for a, l_ in ((-32, 0.30), (2, 0.40), (36, 0.34))]).xf(m)
    f.add("Fin_pectoral_R", ear, ice), f.add("Fin_pectoral_L", ear.mirror(), ice)
    e = b.c(1.0)
    f.add("SpineV1_8_glow", join(*[crystal(e, e + unit(V(x, y, z)) * 0.20, 0.050, 5, 0.5) for x, y, z in ((0, 0.4, -1), (0, -0.8, -0.8), (0.9, 0, -0.5), (-0.9, 0, -0.5), (0, -0.7, 0.5))]), glow, "n")


# ------------------------------------------------------------------------------- Epic
@fish("Fossil Coelacanth", "Epic", cam=-66, tilt=12, lod=0.88)
def fossil(f):
    c1, c2, c3 = (24, 104, 204), (150, 214, 255), (12, 50, 128)
    rock, dark, bone, glow = (206, 164, 104), (150, 106, 62), (255, 244, 212), (255, 150, 16)
    path = [(0, 1.28, -0.02), (0, 0.6, 0.02), (0, -0.2, 0.04), (0, -0.9, 0.04), (0, -1.42, 0.06)]
    prof = np.array([(0, 0.28, 0.24, 0.30), (0.10, 0.40, 0.40, 0.44), (0.34, 0.46, 0.54, 0.54), (0.60, 0.38, 0.46, 0.44), (0.85, 0.22, 0.28, 0.27), (1, 0.11, 0.16, 0.15)])
    b = Body(path, prof, nose=0.10)
    big = Body(path, prof * np.array([1, 1.12, 1.12, 1.12]), nose=0.10)
    cuts = [0, 0.40, 0.52, 0.64, 0.76, 0.88, 1.0]
    # one half is alive, the other half still stone; the crack between them runs in a zigzag
    zig = lambda a: 0.26 * (np.abs(((a / TAU * 7) % 1) - 0.5) * 2 - 0.5)  # 7 teeth all the way round
    split = lambda x, z: -0.02 + zig(np.arctan2(z - 0.03, x) + 0.35) + 0.16 * z
    body(f, b, cuts, c1, c2, first="Head", rings=3, nb=13, nl=6, poke=0.0, rings0=10, low=212)
    for nm in list(f.parts):
        keep = [k for k in (cut_geo(g, lambda x, y, z: y - split(x, z))[0] for g in f.parts[nm]) if len(k.f)]
        if keep:
            f.parts[nm] = keep
        else:
            del f.parts[nm]
    g = Fish("stone")
    body(g, big, cuts, rock, None, first="Head", rings=2, nb=11, nl=0, poke=0.0)
    for nm, gs in g.parts.items():
        for q in gs:
            q = cut_geo(q, lambda x, y, z: split(x, z) - y)[0]
            if len(q.f):
                v = q.v + 0.030 * np.stack([np.sin(q.v[:, 1] * 9 + q.v[:, 2] * 7), 0 * q.v[:, 0], np.sin(q.v[:, 1] * 11 + q.v[:, 0] * 8)], 1)
                f.add(nm.split("__c")[0] + ("_rock" if nm.startswith("Head") else ""), facet(Geo(v, q.n, q.f)), rock)
    crack = []
    for a in np.linspace(0, TAU, 43):
        y = 0.0
        for _ in range(8):
            p = big.pt(min(1, max(0, (1.28 - y) / 2.70)), math.degrees(a), 0.99)
            y = split(p[0], p[2])
        crack.append((p[0], y, p[2]))
    f.add("Spine1_0_glow", tube(np.array(crack), 0.052, 5, cap=False), glow, "n")
    # its own bones showing in the stone: backbone, ribs
    names = b.names
    for s in (1, -1):
        dg = lambda d: d if s > 0 else 180 - d
        for t in np.linspace(0.56, 0.985, 12):
            k = b.seg(cuts, t)
            sz = 0.066 * (1.25 - 0.55 * t)
            f.add(f"{names[k]}_bone", flat(fb.gem(1)[0] * V(sz, sz * 1.25, 0.060), fb.gem(1)[1]).xf(frame(big.pt(t, dg(6), 1.0), big.nrm(t, dg(6)), big.back(t))), bone)
        for t in np.linspace(0.575, 0.86, 6):
            k = b.seg(cuts, t)
            for a0, a1 in ((14, 62), (-2, -56)):
                pts = [big.pt(t + 0.055 * u ** 1.3, dg(a0 + (a1 - a0) * u), 1.015) for u in np.linspace(0, 1, 4)]
                f.add(f"{names[k]}_bone", tube(np.array(pts), [0.030, 0.036, 0.030, 0.006], 4, cap=False), bone)
    # tail with three lobes, the famous one
    e = b.c(0.97)
    for a0, a1, l_, n in ((22, 82, 0.62, 5), (-82, -22, 0.62, 5), (-13, 13, 0.92, 3)):
        an = np.linspace(a0, a1, n)
        x = np.linspace(-1, 1, n)
        ln = l_ * (1 - 0.16 * x ** 2)
        f.add("Spine1_4_tail", fan(e, V(0, -1, 0.02), V(0, 0, 1), an, ln, width=0.24 if n > 3 else 0.12, th=0.085, web=0.75, notch=0.93), rock)
        for a, l2, i in zip(an, ln, range(n)):
            d = V(0, -math.cos(rad(a)), math.sin(rad(a)))
            o = e + V(0, 0, (0.24 if n > 3 else 0.12) * (i / (n - 1) - 0.5))
            f.add("Spine1_4_bone", both(bar(o + d * 0.14 + V(0.080, 0, 0), o + d * l2 * 0.90 + V(0.030, 0, 0), 0.030, 0.016)), bone)
    # lobed fins: fleshy stalk and a fan; the living ones in front, the stone ones behind
    def lobe(p, d, up, l_, sz, rgb, edge, nm, stone=False, two=False):
        p, d = np.asarray(p, float), unit(np.asarray(d, float))
        st = tube(np.array([p, p + d * l_ * 0.45, p + d * l_]), [sz * 0.62, sz * 0.60, sz * 0.42], 7)
        g = fan(p + d * l_ * 0.72, d, up, np.linspace(-58, 58, 6), np.array([0.8, 0.98, 1.05, 1.05, 0.98, 0.8]) * sz * 2.5, width=sz * 0.9, notch=0.88, th=0.055 if stone else 0.04, split=None if stone else 0.66)
        for sd, tg in (((1, "R"), (-1, "L")) if two else ((1, ""),)):
            m = (lambda q: q) if sd > 0 else (lambda q: q.mirror())
            nn = nm + ("_" + tg if two and not stone else "")
            if stone:
                f.add(nn, m(join(facet(st), g)), rgb)
            else:
                f.add(nn, m(join(st, g[0])), rgb), f.add(nn, m(g[1]), edge)
    lobe(b.pt(0.36, -22, 0.86), (0.80, -0.42, -0.34), unit(V(-0.30, -0.72, -0.62)), 0.26, 0.17, c1, c2, "Fin_pectoral", two=True)
    anchor(f, "Fin_pectoral", c2, b.pt(0.36, -22, 0.80))
    f.add("Head_fin", fan(b.pt(0.32, 90, 0.92), V(0, -0.5, 0.86), V(0, -0.86, -0.5), np.linspace(-46, 38, 7), [0.36, 0.50, 0.56, 0.56, 0.50, 0.40, 0.28], width=0.40, notch=0.70, th=0.05), c3)
    lobe(big.pt(0.70, 90, 0.92), (0, -0.62, 0.78), V(0, -0.78, -0.62), 0.20, 0.15, rock, bone, "Spine1_2_fin", stone=True)
    lobe(big.pt(0.74, -90, 0.92), (0, -0.62, -0.78), V(0, -0.78, 0.62), 0.20, 0.15, rock, bone, "Spine1_2_fin", stone=True)
    lobe(big.pt(0.56, -58, 0.90), (0.40, -0.55, -0.74), unit(V(-0.1, -0.80, 0.55)), 0.20, 0.14, rock, bone, "Spine1_1_fin", stone=True, two=True)
    # white flecks, a living eye, a stubborn smile
    r = random.Random(9)
    for i in range(20):
        t, d = 0.17 + 0.235 * ((i * 0.618) % 1), 78 - 118 * ((i + 0.5) / 20)
        if t < 0.27 and -20 < d < 50:
            continue
        for s in (1, -1):
            dd = d if s > 0 else 180 - d
            f.add(f"{b.names[b.seg(cuts, t)]}_fleck", speck(b.pt(t, dd, 1.0), b.nrm(t, dd), r.uniform(0.036, 0.060), 7), WHITE)
    eyes(f, b.pt(0.165, 20, 0.93), (0.86, 0.48, 0.16), 0.225, iris=(60, 255, 170), glow=True, lid=0.14, tilt=2, lid_rgb=c1, look=(0.08, 0.02), pupil=31)
    sm = [b.pt(t, 180 + 28 - 14 * math.sin(max(0, t - 0.03) * 14), 1.012) for t in np.linspace(0.135, 0.008, 8)]
    f.add("Mouth", tube(np.array(sm + [V(-p[0], p[1], p[2]) for p in sm[::-1]]), 0.026, 5), c3)
    # chips breaking off
    for i, (t, d, k, o) in enumerate(((0.40, 58, 0.085, 0.10), (0.43, 118, 0.07, 0.16), (0.40, -30, 0.075, 0.12), (0.41, 208, 0.075, 0.12), (0.36, 30, 0.05, 0.14), (0.37, 152, 0.05, 0.14))):
        v, fs = fb.gem(1)
        f.add("Spine1_0_chip", flat(v * V(k, k * 1.25, k * 0.8), fs).xf(T(*(b.pt(t, d) + b.nrm(t, d) * o)) @ R("x", 40 * i)), rock if i % 2 else dark)


@fish("Glacier Axolotl", "Epic", cam=-40, tilt=16, lod=0.80)
def glacier(f):
    c1, c2, c3 = (176, 222, 255), (255, 255, 255), (70, 146, 250)
    ice, deep, glow, pink = (112, 204, 255), (34, 104, 240), (16, 170, 255), (255, 142, 178)
    b = Body([(0, 0.42, 0.02), (0, 0.0, 0.0), (0, -0.55, 0.0), (0, -1.10, 0.05), (0, -1.65, 0.16)], [(0, 0.34, 0.31, 0.30), (0.18, 0.40, 0.36, 0.34), (0.42, 0.37, 0.33, 0.31), (0.66, 0.20, 0.22, 0.20), (0.86, 0.10, 0.13, 0.12), (1, 0.04, 0.05, 0.05)])
    cuts = [0, 0.20, 0.38, 0.55, 0.70, 0.85, 1.0]
    body(f, b, cuts, lambda k: mix(c1, c3, k / 5), c2, rings=3, nb=11, nl=5, low=212)
    M = T(0, 0.62, 0.10)
    top, bot = loft([(-0.42, 0.0, 0.26, 0.24, 0.28), (-0.20, 0.03, 0.40, 0.32, 0.50), (0.08, 0.03, 0.42, 0.33, 0.62), (0.32, 0.0, 0.33, 0.28, 0.58), (0.50, -0.03, 0.20, 0.19, 0.40), (0.58, -0.04, 0.06, 0.06, 0.16)], 15, 24, 0.95, low=(196, 344))
    f.add("Head", top.xf(M), c1), f.add("Head_belly", bot.xf(M), c2)
    eyes(f, V(0.415, 0.26, 0.17) + V(0, 0.62, 0.10), (0.66, 0.78, 0.24), 0.185, iris=deep, lid=0.06, tilt=-8, lid_rgb=c1, look=(0.0, 0.03), pupil=36, iris_deg=50)
    sm = [(0.50 * math.sin(a), 0.10 + 0.485 * math.cos(a) ** 0.9 if math.cos(a) > 0 else 0.10, -0.075 + 0.115 * math.sin(a) ** 2) for a in np.linspace(-1.12, 1.12, 13)]
    f.add("Mouth", tube(np.array(sm), 0.024, 5).xf(M), (52, 92, 190))
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.095, 0.062, 0.02), 10, 5).xf(frame((0.545, 0.30, -0.02), (0.80, 0.58, -0.05)))).xf(M), pink)
    # gills of ice: three branches a side, each a big crystal with smaller ones growing off it
    for i, (d, l_, w) in enumerate((((0.62, -0.42, 0.95), 0.98, 0.125), ((0.98, -0.50, 0.42), 0.98, 0.125), ((0.98, -0.52, -0.12), 0.74, 0.105))):
        d = unit(V(*d))
        p = V(0.40 + 0.06 * i, -0.18, [0.26, 0.12, -0.02][i])
        ax = unit(np.cross(d, V(0.25, 1, 0.1)))
        tw = unit(np.cross(d, ax))
        big, small, lit = [crystal(p, p + d * l_, w, 6, 0.72)], [], []
        for u, s, h in ((0.30, 1, 0.36), (0.30, -1, 0.36), (0.55, 1, 0.30), (0.55, -1, 0.30)):
            small.append(crystal(p + d * l_ * u, p + d * l_ * u + unit(d * 0.75 + ax * s) * h, 0.062, 5, 0.6))
        for u, h in ((0.16, 0.30), (0.42, 0.30), (0.66, 0.26)):
            lit.append(crystal(p + d * l_ * u, p + d * l_ * u + unit(d * 0.9 + tw * 0.8) * h, 0.052, 5, 0.5))
            lit.append(crystal(p + d * l_ * u, p + d * l_ * u + unit(d * 0.9 - tw * 0.8) * h, 0.052, 5, 0.5))
        f.add("Crest", both(join(*big)).xf(M), deep)
        f.add("CrestLight", both(join(*small)).xf(M), (214, 242, 255))
        f.add("CrestGlow", both(join(*lit)).xf(M), glow, "n")
    # a glacier down its back: cliffs with snow on them
    for k, rows in enumerate((((0.05, 0, 0.62, 0.17), (0.12, 0.16, 0.42, 0.13), (0.10, -0.17, 0.36, 0.13)), ((0.25, 0.03, 0.72, 0.185), (0.31, -0.16, 0.46, 0.14), (0.28, 0.18, 0.36, 0.12)), ((0.43, -0.02, 0.56, 0.155), (0.50, 0.12, 0.34, 0.115), (0.48, -0.13, 0.30, 0.11)), ((0.60, 0.0, 0.40, 0.115), (0.66, 0.02, 0.26, 0.085)), ((0.76, 0.0, 0.26, 0.075),))):
        for j, (t, x, h, w) in enumerate(rows):
            p = b.pt(t, 90, 0.80) + V(x, 0, -abs(x) * 0.35)
            d = unit(V(x * 1.3, -0.30, 1))
            f.add(f"Spine1_{k}_ice", crystal(p, p + d * h, w, 6, 0.70), ice)
            if j < 2 and k < 4:
                q = p + d * h
                f.add(f"Spine1_{k}_snow", crystal(q - d * h * 0.36, q + d * 0.035, w * 0.94, 6, 0.30), WHITE)
        if k < 4:
            t = rows[0][0]
            f.add(f"Spine1_{k}_snow", join(ell(b.pt(t + 0.05, 62, 0.96), (0.17 - 0.03 * k, 0.15, 0.085), 9, 6), ell(b.pt(t + 0.03, 122, 0.96), (0.16 - 0.03 * k, 0.15, 0.08), 9, 6)), WHITE)
    # tail fin like a sheet of ice
    ridge(f, b, cuts, hump((0.66, 0.05), (0.78, 0.22), (0.90, 0.30), (1, 0.18)), ice, per=3, lean=0.6, notch=0.80, th=0.03, t0=0.80, tips=glow, tmat="n", tag="ice")
    ridge(f, b, cuts, hump((0.55, 0.03), (0.72, 0.16), (0.90, 0.26), (1, 0.16)), ice, per=3, lean=0.6, notch=0.80, th=0.03, t0=0.60, deg=270, tag="ice")
    f.add("Spine1_5_ice", fan(b.c(0.98), b.back(0.98), b.up(0.98), np.linspace(-40, 40, 5), [0.26, 0.34, 0.40, 0.34, 0.26], width=0.08, notch=0.8), ice)
    f.add("Head_spots", both(join(*[ell((0, 0, 0), (q, q, 0.014), 8, 5).xf(frame(V(x, y, z), n)) for x, y, z, q, n in ((0.16, 0.30, 0.335, 0.045, (0.2, 0.5, 1)), (0.29, 0.14, 0.375, 0.038, (0.4, 0.2, 1)), (0.09, 0.10, 0.445, 0.034, (0.1, 0.1, 1)))])).xf(M), c3)
    # four chubby legs with toes
    for s in (1, -1):
        for k, (t, reach) in enumerate(((0.14, 1.0), (0.50, 0.86))):
            hip = b.pt(t, -24 if s > 0 else 204, 0.80)
            knee = hip + V(0.27 * s, 0.10 - 0.16 * k, -0.10) * reach
            foot = knee + V(0.10 * s, 0.09, -0.24) * reach
            nm = f"Leg{k + 1 + (0 if s > 0 else 2)}"
            f.add(nm + "_0", join(tube(np.array([hip, (hip + knee) / 2, knee]), np.array([0.13, 0.115, 0.105]) * reach, 8), ell(knee, 0.112 * reach, 8, 6), tube(np.array([knee, foot]), np.array([0.105, 0.085]) * reach, 8)), c1 if k == 0 else mix(c1, c3, 0.4))
            f.add(nm + "_1", join(*[ell(foot + V(math.sin(a) * 0.10, math.cos(a) * 0.10, -0.01), 0.056 * reach + 0.006, 7, 5) for a in (s * -0.7, s * 0.05, s * 0.8, s * 1.55)], ell(foot, (0.085, 0.085, 0.05), 8, 5)), pink)


# ------------------------------------------------------------------------------- Legendary
def gemstar(p, r, n=12, w=0.05, seed=1):
    """a burst of crystals in every direction"""
    out = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        t, q = i * 2.399963 + seed, math.sqrt(1 - z * z)
        d = V(math.cos(t) * q, math.sin(t) * q, z)
        out.append(crystal(p + d * r * 0.1, p + d * r * (0.78 + 0.22 * (i % 2)), w, 5, 0.45))
    return join(*out)


@fish("Frost Dragonet", "Legendary", cam=-50, tilt=12, lod=0.80)
def dragonet(f):
    c1, c2, c3 = (74, 178, 255), (240, 251, 255), (52, 84, 224)
    ice, glow = (188, 238, 255), (20, 176, 255)
    b = Body([(0, 0.20, 0.34), (0, -0.06, 0.06), (0, -0.48, -0.14), (0, -0.98, -0.10), (0, -1.45, 0.16), (0, -1.78, 0.54), (0, -1.74, 0.92)],
             [(0, 0.27, 0.28, 0.27), (0.14, 0.38, 0.36, 0.38), (0.34, 0.47, 0.42, 0.47), (0.52, 0.34, 0.33, 0.33), (0.70, 0.19, 0.20, 0.19), (0.88, 0.11, 0.115, 0.11), (1, 0.07, 0.07, 0.07)])
    cuts = [0, 0.16, 0.31, 0.46, 0.60, 0.74, 0.87, 1.0]
    body(f, b, cuts, lambda k: mix(c1, c3, k / 6), c2, rings=3, nb=11, nl=6, low=214)
    # big round baby head
    m = headmat(b, 0, 1.30)
    dragon_head(f, m, c1, c2, snout=0.60, wide=1.12, gape=9, iris=(120, 70, 255), eyesize=0.265, lid=0.10, tilt=-10, slit=1.0, fang=0.35, ntooth=3, tongue=(255, 120, 160), look=(0.06, 0.03), eye_at=(0.335, 0.17, 0.20), nostril=c3)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.075, 0.052, 0.02), 9, 5).xf(frame((0.415, 0.33, 0.0), (0.88, 0.45, 0.0)))).xf(m), (255, 150, 200))
    # horns and cheek frills of ice
    f.add("Crest", both(join(crystal((0.19, -0.04, 0.32), (0.40, -0.50, 0.92), 0.105, 6, 0.42), crystal((0.33, -0.10, 0.16), (0.66, -0.44, 0.40), 0.078, 6, 0.42), crystal((0.36, -0.14, -0.04), (0.68, -0.46, 0.0), 0.066, 6, 0.42))).xf(m), c2)
    f.add("HornsGlow", both(join(crystal((0.28, -0.10, 0.26), (0.52, -0.46, 0.60), 0.052, 5, 0.42), crystal((0.36, -0.14, 0.06), (0.66, -0.44, 0.18), 0.046, 5, 0.42), crystal((0.10, -0.08, 0.36), (0.16, -0.42, 0.72), 0.050, 5, 0.42))).xf(m), glow, "n")
    f.add("Crest", join(crystal((0, 0.10, 0.36), (0, -0.06, 0.70), 0.080, 6, 0.42), ell((0, 0.02, 0.38), (0.17, 0.22, 0.08), 10, 6)).xf(m), c2)
    # it is blowing its first snowflakes
    g, core = flake(0.30, 0.030, seg=3, branch=((0.52, 0.32),))
    A = m @ T(0.60, 1.00, 0.02) @ R("z", 24) @ R("x", 78)
    f.add("Lure_flake", g.xf(A), WHITE), f.add("Lure_glow", core.xf(A), glow, "n")
    g2, _ = flake(0.15, 0.026, seg=3, branch=(), tip=True)
    f.add("Lure_flake", join(g2.xf(T(0.80, 0.98, 0.42) @ R("z", 30) @ R("x", 74)), g2.xf(T(0.30, 1.10, -0.34) @ R("z", 40) @ R("x", 80))).xf(m), WHITE)
    # wings: blue bones, a skin of ice, icicles along the edge
    S0, W = V(0.26, -0.30, 0.26), V(0.74, -0.20, 1.02)
    tips = [V(1.34, -0.30, 1.66), V(1.52, -0.80, 1.16), V(1.32, -1.16, 0.62), V(0.86, -1.24, 0.20)]
    nrm = unit(np.cross(tips[0] - W, tips[3] - W))
    rays = [(W, tips[0], (W + tips[0]) / 2 + V(-0.05, 0.02, 0.10))] + [(W - V(0, 0.01, 0.03) * i, t, (W + t) / 2 + V(0.05, 0.0, 0.06)) for i, t in enumerate(tips[1:], 1)] + [(S0 + V(-0.10, -0.10, 0), V(0.36, -0.98, 0.0)), (S0 - V(0.12, 0, 0), V(0.30, -0.62, 0.02))]
    skin = fin(rays, nrm, th=0.035, notch=0.80, vs=4, web=0.35)
    bones = [tube(np.array([S0 - V(0.12, 0, 0.10), S0, (S0 + W) / 2 + V(0.02, 0.05, 0.02), W]), [0.10, 0.095, 0.075, 0.07], 7), ell(W, 0.088, 8, 6), crystal(W, W + V(0.02, 0.16, 0.26), 0.052, 5, 0.3)]
    bones += [tube(curve([W, (W + t) / 2 + V(0.02, 0.01, 0.07), W + (t - W) * 0.97], 5), [0.055, 0.046, 0.036, 0.026, 0.012], 5) for t in tips]
    drips = [crystal(p + V(0, 0, 0.03), p + V(0, -0.02, -l_), r, 5, 0.2) for p, l_, r in ((tips[1], 0.26, 0.045), (tips[2], 0.32, 0.050), (tips[3], 0.26, 0.045), ((tips[1] + tips[2]) / 2 * 0.985, 0.18, 0.038), ((tips[2] + tips[3]) / 2 * 0.97, 0.20, 0.038))]
    for sd, tg in ((1, "R"), (-1, "L")):
        for g, col in ((join(skin, *drips), ice), (join(*bones), c3)):
            f.add(f"Fin_wing_{tg}", g if sd > 0 else g.mirror(), col)
    # little paws, folded
    for k, y0, z0, r in ((1, 0.16, 0.20, 0.115), (3, 0.10, 0.22, 0.13)):
        t = (cuts[k] + cuts[k + 1]) / 2
        p = b.pt(t, -30, 0.86)
        q = p + V(0.12, y0, -z0)
        leg = join(tube(np.array([p, (p + q) / 2 + V(0.05, -0.02, 0), q]), [r * 1.2, r, r * 0.82], 8), ell(q + V(0, 0.05, -0.02), (r, r * 1.25, r * 0.72), 9, 6))
        L_ = T(2 * b.c(t)[0])
        f.add(b.names[k], join(leg, leg.mirror().xf(L_)), mix(c1, c3, k / 6))
        cl = join(*[cone(q + V(x, 0.13, -0.03), q + V(x * 1.2, 0.24, -0.08), 0.030, 5, sharp=True) for x in (-0.065, 0, 0.065)])
        f.add(f"Spine1_{k}_ice", join(cl, cl.mirror()), c2)
    # a row of crystals down the back, and a frozen star for a tail tip
    for k in range(7):
        n = 2 if k < 5 else 1
        for i in range(n):
            t = cuts[k] + (cuts[k + 1] - cuts[k]) * (i + 0.5) / n
            h = float(np.interp(t, [0, 0.15, 0.45, 1], [0.26, 0.36, 0.32, 0.13]))
            p = b.pt(t, 90, 0.88)
            f.add(f"Spine1_{k}_ice", crystal(p, p + unit(b.nrm(t, 90) + b.back(t) * 0.55) * h, h * 0.26, 5, 0.4), c2)
    e = b.c(1.0) + V(0, 0.02, 0.12)
    f.add("Spine1_6_ice", gemstar(e, 0.40, 14, 0.066), c2)
    f.add("Spine1_6_glow", gemstar(e, 0.30, 10, 0.060, 2.5), glow, "n")


@fish("Poseidon's Koi", "Legendary", cam=-60, tilt=12, lod=0.86)
def poseidon(f):
    c1, gold, teal = (252, 252, 246), (255, 190, 30), (0, 146, 170)
    amber_, aqua, deep = (255, 146, 20), (20, 226, 255), (0, 96, 128)
    b = Body([(0, 1.30, -0.06), (0, 0.70, 0.0), (0, 0.0, 0.06), (0, -0.70, 0.04), (0, -1.30, 0.10)], [(0, 0.33, 0.28, 0.30), (0.10, 0.47, 0.46, 0.43), (0.32, 0.58, 0.66, 0.60), (0.58, 0.50, 0.60, 0.54), (0.80, 0.28, 0.35, 0.32), (1, 0.12, 0.18, 0.17)], nose=0.10)
    cuts = [0, 0.38, 0.51, 0.64, 0.77, 0.89, 1.0]
    body(f, b, cuts, c1, (214, 244, 244), first="Head", rings=3, nb=14, nl=6, poke=0.0, rings0=10, low=214)
    # koi markings, gold and the green of the sea
    fb.paint(f, b, cuts, c1, [(0.52, 62, 0.10, 46), (0.76, 118, 0.085, 60)], gold, tag="gold")
    fb.paint(f, b, cuts, c1, [(0.50, 134, 0.085, 34), (0.71, 36, 0.080, 40), (0.13, 90, 0.045, 32)], teal, tag="teal")
    # THE TRIDENT
    e = b.c(1.0)
    z0, y1 = e[2], e[1] - 0.22
    tri = [lathe([(0.0, -0.12), (0.18, -0.08), (0.215, 0.02), (0.15, 0.12), (0.10, 0.20)], 10, T(*e) @ R("x", 90)), tube(np.array([e, (0, y1 - 0.55, z0)]), 0.085, 7)]
    for s in (1, -1):
        tri.append(tube(curve([(0, y1, z0), (0, y1 - 0.01, z0 + 0.32 * s), (0, y1 - 0.12, z0 + 0.58 * s), (0, y1 - 0.40, z0 + 0.64 * s)], 7), np.linspace(0.088, 0.070, 7), 7))
        tri.append(tube(curve([(0, y1 + 0.04, z0 + 0.12 * s), (0, y1 + 0.19, z0 + 0.30 * s), (0, y1 + 0.10, z0 + 0.48 * s), (0, y1 - 0.03, z0 + 0.38 * s)], 7), np.linspace(0.052, 0.030, 7), 5))
    for z, y, k in ((0.63, y1 - 0.36, 1.0), (-0.63, y1 - 0.36, 1.0), (0.0, y1 - 0.50, 1.25)):
        head = [(0, y - 0.60 * k), (0.235 * k, y + 0.12), (0.08, y + 0.0), (-0.08, y + 0.0), (-0.235 * k, y + 0.12)]
        v = [V(0, yy, z0 + z + zz) for zz, yy in head] + [V(0.10, y - 0.10, z0 + z), V(-0.10, y - 0.10, z0 + z)]
        tri.append(flat(v, [(i, (i + 1) % 5, 5) for i in range(5)] + [(i, (i + 1) % 5, 6) for i in range(5)]))
    f.add("Spine1_4_trident", join(*tri), gold)
    f.add("Spine1_4_glow", ell((0, y1, z0), (0.145, 0.13, 0.13), 10, 7), aqua, "n")
    # a laurel wreath, open at the brow: big leaves in pairs, berries between them
    lv = []
    A = T(*b.c(0.245)) @ T(0, 0, 0.05) @ R("x", -24)
    q = [V(math.cos(a) * 0.575, 0.0, math.sin(a) * 0.655) for a in np.linspace(rad(-16), rad(74), 7)]
    for i in range(1, 7):
        d, n = unit(q[i] - q[i - 1]), unit(V(q[i][0], 0, q[i][2]))
        for y in (0.80, -0.80):
            lv.append(both(blade(q[i] - d * 0.04, d * 0.95 + V(0, y, 0) + n * 0.42, n, 0.34, 0.075, 0.034, 0.5)))
    f.add("Crown", join(*lv, both(tube(np.array(q), 0.030, 5))).xf(A), gold)
    f.add("Jewel", both(join(*[flat(fb.gem(1)[0] * 0.062, fb.gem(1)[1]).xf(T(*(q[i] * 1.07))) for i in (2, 4)])).xf(A), aqua, "n")
    # eyes, a noble smile, and the beard and moustache of a god of the sea
    eyes(f, b.pt(0.135, 22, 0.92), (0.80, 0.58, 0.18), 0.255, iris=(0, 176, 190), lid=0.16, tilt=4, lid_rgb=c1, look=(0.08, 0.0), pupil=32)
    smile(f, lambda x, z: front(b, x, z), 0.15, -0.17, 0.05, 0.022, deep)
    foam = (128, 224, 236)
    hair = [both(ribbon([(0.07, 1.25, -0.17), (0.24, 1.33, -0.16), (0.44, 1.22, -0.24), (0.66, 1.00, -0.16), (0.76, 0.80, 0.02), (0.68, 0.72, 0.12)], 0.085, 9, 6))]
    lock = lambda p, l_, x1, r, n=9: tube(curve([p, V(p[0] + x1 * 0.25, p[1] + 0.12, p[2] - l_ * 0.35), V(p[0] + x1 * 0.6, p[1] - 0.02, p[2] - l_ * 0.78), V(p[0] + x1, p[1] + 0.10, p[2] - l_ * 1.02), V(p[0] + x1 * 1.05, p[1] + 0.20, p[2] - l_ * 0.86)], n), r * np.array([0.85, 1.05, 1.05, 0.95, 0.85, 0.72, 0.58, 0.40, 0.05]), 7)
    hair += [lock(V(0, 1.12, -0.24), 0.78, 0.0, 0.17), both(lock(V(0.16, 1.06, -0.22), 0.62, 0.10, 0.15)), both(lock(V(0.30, 0.92, -0.20), 0.46, 0.14, 0.13))]
    f.add("Mouth_beard", join(*hair), foam)
    # a collar with a wave pattern
    band(f, b, cuts, 0.335, 0.375, teal, grow=1.03, seg=18, tag="collar", n=1)
    for t in (0.333, 0.377):
        f.add("Head_collar_rim", tube(np.array([b.pt(t, a, 1.03) for a in np.linspace(0, 360, 21)]), 0.026, 4, cap=False), gold)
    # flowing fins with golden tips
    ridge(f, b, cuts, hump((0.36, 0.20), (0.48, 0.62), (0.62, 0.50), (0.80, 0.22)), teal, per=4, lean=0.95, notch=0.80, th=0.045, t0=0.39, t1=0.77, tips=gold, tmat="")
    side_fins(f, b, 0.40, 0.98, teal, n=7, a0=0, a1=62, deg=-30, width=0.30, droop=-0.24, notch=0.88, th=0.045, tips=gold, tmat="")
    anchor(f, "Fin_pectoral", gold, b.pt(0.36, -30, 0.80))
    g = fan(b.pt(0.66, -58, 0.9), unit(V(0.45, -0.70, -0.55)), unit(V(-0.1, -0.70, 0.60)), np.linspace(-20, 56, 4), [0.52, 0.60, 0.52, 0.36], width=0.2, notch=0.86, th=0.04)
    f.add("Spine1_2_fin", both(g), teal)
    # veils that stream along the trident
    for s in (1, -1):
        g = fan(b.pt(0.93, 90 * s, 0.8), V(0, -0.86, 0.50 * s), V(0, -0.50, -0.86 * s), np.linspace(-24, 24, 4), [0.50, 0.62, 0.56, 0.42], width=0.16, notch=0.86, th=0.035)
        f.add("Spine1_4_fin", g, teal)


# ------------------------------------------------------------------------------- Mythic
def tongue_(p, q, r, bend=(0, 0, 0), seg=6, n=6):
    """a flame: fat near its foot, pointed at the end"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    t = np.linspace(0, 1, n)
    return (stick if seg == 4 else tube)(curve([p, (p + q) / 2 + np.asarray(bend, float), q], n), r * np.where(t < 0.3, 0.62 + 0.38 * t / 0.3, np.maximum(1 - (t - 0.3) / 0.7, 0.01) ** 0.8), seg)


@fish("Skeleton Leviathan", "Mythic", cam=-56, tilt=11, lod=0.74)
def skeleton(f):
    bone, old, dark = (250, 236, 202), (204, 176, 126), (30, 40, 44)
    fire, core = (26, 236, 112), (150, 255, 60)
    b = Body([(0, 0.04, 1.00), (0, -0.26, 0.62), (0, -0.60, 0.10), (0, -1.10, -0.20), (0, -1.68, 0.06), (0, -2.22, 0.46), (0, -2.78, 0.34), (0, -3.24, -0.04), (0, -3.72, 0.02), (0, -4.06, 0.36)],
             [(0, 0.24, 0.22, 0.24), (0.15, 0.40, 0.32, 0.46), (0.32, 0.60, 0.40, 0.74), (0.50, 0.52, 0.36, 0.62), (0.70, 0.33, 0.25, 0.40), (0.88, 0.17, 0.15, 0.19), (1, 0.07, 0.06, 0.07)])
    n = 10
    cuts = cuts_of(n)
    b.names = [f"Spine1_{k}" for k in range(n)]
    for k in range(n):
        nm = b.names[k]
        for i in (0, 1):
            t = cuts[k] + (i + 0.5) / 2 * (cuts[1] - cuts[0])
            c, u, bk = b.c(t), b.up(t), b.back(t)
            z = float(np.interp(t, [0, 0.3, 0.6, 1], [0.140, 0.190, 0.155, 0.075]))
            M = frame(c, bk, u)
            # one bone of the back: a spool, a tall thorn, two little side wings
            f.add(nm, lathe([(0.0, -z * 1.45), (z * 1.02, -z * 1.22), (z * 0.60, 0), (z * 1.02, z * 1.22), (0, z * 1.45)], 6, M, soft=20), bone)
            h = float(np.interp(t, [0, 0.12, 0.35, 0.7, 1], [0.30, 0.46, 0.58, 0.38, 0.12]))
            f.add(nm, fin([(c + u * z * 0.5 - bk * z * 0.8, c + u * h * 0.72 + bk * h * 0.40), (c + u * z * 0.5 + bk * z * 0.8, c + u * h + bk * h * 0.72)], V(1, 0, 0), th=z * 0.42, notch=0.98, vs=2, web=1.0), bone if i else old)
            # ribs, open below, so the fire shows
            if 0.06 < t < 0.80:
                w, hu, hd = b.get(b.prof, t)
                rib = [b.c(t) + V(1, 0, 0) * x * w + u * y * hd + bk * q * w for x, y, q in ((0.10, 0.10, 0), (0.80, 0.16, 0.10), (1.08, -0.38, 0.34), (0.74, -0.98, 0.52), (0.28, -1.12, 0.50))]
                r = 0.070 * (1.15 - 0.55 * t)
                f.add(nm, both(stick(curve(rib, 5), r * np.array([1.25, 1.3, 1.2, 1.0, 0.15]))), bone)
    # ghost fire: a long flame inside the ribs, licking out between the thorns
    ft = np.linspace(0.0, 0.80, 33)
    fp = np.array([b.c(t) - b.up(t) * (0.42 * b.get(b.prof, t)[2]) + V(0.05 * math.sin(t * 40), 0, 0) for t in ft])
    fr = np.array([b.get(b.prof, t)[2] * (0.46 + 0.10 * math.sin(t * 58)) for t in ft])
    for k in range(8):
        i0, i1 = k * 4, k * 4 + 4
        f.add(f"Spine1_{k}_glow", tube(fp[i0:i1 + 1], fr[i0:i1 + 1], 8, side=(1, 0, 0)), fire, "n")
        if k in (1, 2, 3, 4, 5, 6):
            t = (cuts[k] + cuts[k + 1]) / 2
            c, u, bk = b.c(t), b.up(t), b.back(t)
            h = float(np.interp(t, [0.1, 0.35, 0.7], [0.42, 0.62, 0.36]))
            f.add(f"Spine1_{k}_glow", both(tongue_(c + V(0.10, 0, 0), c + V(0.24, 0, 0) + u * h + bk * h * 0.75, 0.095, (0.10, 0, 0), 4, 5)), fire, "n")
    # the skull
    m = headmat(b, 2, 1.42)
    f.add("Head", loft([(-0.38, 0.04, 0.10, 0.16, 0.16), (-0.24, 0.08, 0.30, 0.20, 0.33), (0.02, 0.10, 0.36, 0.18, 0.40), (0.20, 0.08, 0.31, 0.12, 0.38), (0.36, 0.03, 0.20, 0.08, 0.27), (0.62, 0.0, 0.17, 0.07, 0.22), (0.84, 0.0, 0.17, 0.06, 0.20), (0.96, -0.02, 0.05, 0.03, 0.10)], 14, 16, 0.86).xf(m), bone)
    j = m @ T(0, -0.02, -0.12) @ R("x", -20)
    f.add("Head_belly", join(both(tube(curve([(0.30, -0.14, 0.02), (0.31, 0.16, -0.06), (0.24, 0.50, -0.05), (0.13, 0.82, 0.0), (0.0, 0.90, 0.02)], 7), [0.075, 0.095, 0.085, 0.078, 0.075, 0.07, 0.07], 6)), both(ell((0.31, -0.10, 0.04), (0.07, 0.11, 0.13), 9, 6))).xf(j), old)
    f.add("Mouth", join(tongue_((0, 0.02, -0.06), (0, 0.74, -0.10), 0.20, (0, 0, -0.04), 7, 6), tongue_((0.03, 0.40, -0.10), (0.10, 1.02, -0.12), 0.08, (0.03, 0, 0.05), 5)).xf(m), fire, "n")
    up_, dn = [], []
    for i, (x, y) in enumerate(((0.215, 0.40), (0.205, 0.54), (0.20, 0.68), (0.18, 0.82), (0.09, 0.91))):
        l_ = (0.10, 0.12, 0.13, 0.22, 0.13)[i]
        up_.append(cone((x, y, -0.03), (x * 1.04, y + 0.02, -0.05 - l_), 0.042 if i != 3 else 0.055, 5, sharp=True))
        if i < 4:
            dn.append(cone((x * 0.98 - 0.01, y - 0.03, 0.02), (x, y - 0.02, 0.05 + 0.11), 0.038, 5, sharp=True))
    f.add("Teeth", join(both(join(*up_)).xf(m), both(join(*dn)).xf(j)), WHITE)
    # two warm lights deep in the sockets
    eyes(f, (0.305, 0.17, 0.215), (0.84, 0.50, 0.20), 0.205, iris=core, white=dark, glow=True, lid=0.30, tilt=14, lid_rgb=bone, m=m, look=(0.08, 0.0), pupil=20, iris_deg=44)
    f.add("Head_nostril", both(flat(fb.gem(1)[0] * V(0.040, 0.075, 0.055), fb.gem(1)[1]).xf(T(0.075, 0.845, 0.125) @ R("z", 14))).xf(m), dark)
    f.add("Horns", both(join(horn([(0.20, -0.16, 0.36), (0.40, -0.42, 0.62), (0.52, -0.84, 0.70), (0.44, -1.20, 0.52), (0.34, -1.30, 0.34)], 0.120, 9, 6, 0.10), horn([(0.34, -0.20, 0.14), (0.56, -0.44, 0.16), (0.62, -0.72, 0.02)], 0.075, 6, 6), horn([(0.18, 0.28, 0.32), (0.22, 0.20, 0.46), (0.22, 0.06, 0.54)], 0.055, 4, 5))).xf(m), old)
    f.add("Crest", join(*[cone((0, y, z), (0, y - 0.12, z + h), 0.055, 5, sharp=True) for y, z, h in ((0.22, 0.36, 0.14), (0.06, 0.43, 0.20), (-0.12, 0.42, 0.24), (0.76, 0.15, 0.10))]).xf(m), old)
    f.add("CrestGlow", both(join(tongue_((0.34, 0.10, 0.36), (0.50, -0.30, 0.86), 0.095, (0.04, 0.0, 0.10), 4), tongue_((0.24, -0.20, 0.30), (0.30, -0.62, 0.92), 0.115, (0.03, 0.02, 0.06), 4))).xf(m), fire, "n")
    # hands of bone for fins, with rags of ghost skin between the fingers; a tail to match
    p = b.pt(0.20, -12, 0.9)
    w = p + V(0.34, 0.02, -0.16)
    fingers = [w + V(*d) for d in ((0.62, 0.10, -0.24), (0.68, -0.28, -0.30), (0.56, -0.62, -0.32), (0.32, -0.84, -0.30))]
    arm = [tube(np.array([p, (p + w) / 2, w]), [0.075, 0.050, 0.075], 6)]
    for q in fingers:
        k_ = (w + q) / 2 + V(0, 0, 0.09)
        arm.append(stick([w, k_, (k_ + q) / 2, q], [0.056, 0.058, 0.040, 0.006]))
    rag = fin([(w, w + (q - w) * 0.90, (w + q) / 2 + V(0, 0, 0.08)) for q in fingers], unit(np.cross(fingers[0] - w, fingers[3] - w)), th=0.02, notch=0.66, vs=2)
    for sd, tg in ((1, "R"), (-1, "L")):
        f.add(f"Fin_hand_{tg}", join(*arm) if sd > 0 else join(*arm).mirror(), bone)
        f.add(f"Fin_hand_{tg}", rag if sd > 0 else rag.mirror(), fire, "n")
    anchor(f, "Fin_hand", fire, p, "n")
    e, bk, u = b.c(0.985), b.back(0.985), b.up(0.985)
    an, ln = [-64, -34, 0, 34, 64], [0.80, 1.10, 0.84, 1.10, 0.80]
    tips = [e + (bk * math.cos(rad(a)) + u * math.sin(rad(a))) * l_ for a, l_ in zip(an, ln)]
    f.add("Spine1_9", join(*[stick(curve([e, (e + q) / 2 + bk * 0.07, q], 4), [0.080, 0.068, 0.052, 0.006]) for q in tips]), bone)
    f.add("Spine1_9_glow", fin([(e, e + (q - e) * 0.86, (e + q) / 2 + bk * 0.07) for q in tips], V(1, 0, 0), th=0.02, notch=0.62, vs=2), fire, "n")


# ------------------------------------------------------------------------------- Secret
@fish("Ancient One", "Secret", cam=-54, tilt=16, lod=0.66)
def ancient(f):
    skin, deep, belly = (58, 158, 120), (22, 92, 84), (240, 220, 158)
    rock, moss, stone, shadow, gold = (92, 78, 66), (122, 176, 48), (246, 228, 186), (196, 164, 116), (255, 194, 40)
    glow, aqua = (255, 136, 10), (0, 190, 232)
    # the shell: a hill of old rock, moss on some of it, light in the cracks between
    sh = Ball((1.30, 1.54, 1.04), 2.15)
    Z = T(0, 0, 0.10)
    top = lambda x, y, k=1.0: float(sh.r[2] * max(0.0, 1 - abs(x / sh.r[0]) ** 2.15 - abs(y / sh.r[1]) ** 2.15) ** (1 / 2.15)) * k + 0.10
    on = lambda th, a, g: sh.one((math.sin(rad(th)) * math.cos(rad(a)) * 1.30, math.sin(rad(th)) * math.sin(rad(a)) * 1.54, math.cos(rad(th)) * 1.04), g)
    G = np.array([[on(th, a, 1.0) for a in np.arange(22) * 360 / 22] for th in (34, 56, 74, 91)])
    fs = grid_faces(4, 22, True)
    f.add("Head_seams", Geo(G.reshape(-1, 3), smooth(G.reshape(-1, 3), fs, G.reshape(-1, 3) * 0), fs).xf(Z), glow, "n")
    pl, pm = [], []
    for t0, t1, n, g, off in ((36, 62, 11, 1.10, 0.0), (65.5, 94, 15, 1.12, 9.0)):
        for i in range(n):
            a0, a1 = off + 360 * i / n + 1.6, off + 360 * (i + 1) / n - 1.6
            tm, am = (t0 + t1) / 2, (a0 + a1) / 2
            c = [(t0, a0), (t0, a1), (t1, a1), (t1, a0)]
            low = [on(th, a, 0.97) for th, a in c]
            hi = [on(th + (tm - th) * 0.16, a + (am - a) * 0.16, g + 0.02 * ((i * 7) % 3)) for th, a in c]
            v = low + hi + [on(tm, am, g + 0.05)]
            fc = [t for q in range(4) for t in ((q, (q + 1) % 4, 4 + (q + 1) % 4), (q, 4 + (q + 1) % 4, 4 + q), (4 + q, 4 + (q + 1) % 4, 8))]
            (pm if (i * 5 + n) % 4 == 0 else pl).append(flat(v, fc, centre=on(tm, am, 0.5)))
    f.add("Head_shell", join(*pl).xf(Z), rock), f.add("Head_moss", join(*pm).xf(Z), moss)
    a = np.linspace(0, TAU, 21)
    f.add("Head", tube(np.stack([np.cos(a) * 1.31, np.sin(a) * 1.55, a * 0 + 0.04], 1), 0.150, 7, cap=False, flatten=0.8), deep)
    f.add("Head_belly", Ball((1.18, 1.42, 0.44), 2.4).geo(18, 8).xf(T(0, 0, -0.02)), belly)
    # ---- the city that was lost
    st, sd, gd, wn, wt, gr, fo = [], [], [], [], [], [], []

    def disc(x, y, z, r, h, seg=12, to=None, k=1.0):
        (to if to is not None else st).append(lathe([(r * 1.04, 0), (r * 1.04, h * 0.7), (r, h * 0.72), (r, h), (0, h)], seg, T(x, y, z) @ S(1, k, 1), soft=20))

    def column(x, y, z, h, r=0.036, cap=True):
        st.append(stick([(x, y, z), (x, y, z + h)], [r * 1.1, r * 0.95], 5))
        if cap:
            st.append(box(r * 3, r * 3, r * 1.1, T(x, y, z + h)))

    def windows(x, y, z, r, n, h, w, a0=0.0, k=1.0):
        for i in range(n):
            t = a0 + TAU * i / n
            wn.append(pane((x + math.cos(t) * (r + 0.02), y + math.sin(t) * (r + 0.02) * k, z), unit(V(math.cos(t), math.sin(t) / k, 0)), w, h))

    def tower(x, y, h, r, roof="gold", seg=6, z=None):
        z = top(x, y) - 0.06 if z is None else z
        st.append(lathe([(r * 1.14, 0), (r * 0.96, h), (r * 1.24, h + 0.03), (r * 1.24, h + 0.10), (0, h + 0.10)], seg, T(x, y, z), soft=20))
        windows(x, y, z + h * 0.52, r * 0.97, 4, 0.13, r * 0.62, 0.5)
        if h > 0.55:
            windows(x, y, z + h * 0.16, r * 1.03, 4, 0.11, r * 0.55, 1.2)
        if roof == "gold":
            gd.append(ell((x, y, z + h + 0.10), (r * 1.08, r * 1.08, r * 1.25), 9, 7))
            gd.append(cone((x, y, z + h + 0.08 + r), (x, y, z + h + 0.34 + r), 0.032, 5, sharp=True))
        elif roof == "spire":
            gd.append(cone((x, y, z + h + 0.08), (x, y, z + h + 0.08 + r * 3.6), r * 1.20, 7, sharp=True))
        else:  # broken off
            for i in range(5):
                t = TAU * i / 5
                st.append(box(r * 0.60, r * 0.34, (0.16, 0.05, 0.22, 0.10, 0.03)[i] + 0.02, T(x + math.cos(t) * r * 0.95, y + math.sin(t) * r * 0.95, z + h + 0.08) @ R("z", math.degrees(t) + 90)))

    # three terraces climb to the temple
    zc = 0.84
    disc(0, -0.02, zc, 0.80, 0.24, 14, sd, 1.12)
    windows(0, -0.02, zc + 0.05, 0.835, 16, 0.12, 0.10, 0.1, 1.12)
    disc(0, -0.04, zc + 0.24, 0.56, 0.24, 12, st, 1.10)
    windows(0, -0.04, zc + 0.29, 0.585, 12, 0.12, 0.09, 0.3, 1.10)
    disc(0, -0.06, zc + 0.48, 0.38, 0.14, 10, sd)
    zt = zc + 0.62
    for i in range(8):
        t = TAU * (i + 0.5) / 8
        column(math.cos(t) * 0.29, -0.06 + math.sin(t) * 0.29, zt, 0.46, 0.042, False)
    disc(0, -0.06, zt + 0.46, 0.37, 0.09, 12)
    dm, _ = cut_geo(ell((0, -0.06, zt + 0.54), (0.34, 0.34, 0.38), 14, 10), lambda x, y, z: z - zt - 0.54)
    gd += [dm, cone((0, -0.06, zt + 0.89), (0, -0.06, zt + 1.26), 0.050, 6, sharp=True)]
    # the light in the temple, and the water that runs from it
    wt.append(crystal((0, -0.06, zt + 0.00), (0, -0.06, zt + 0.46), 0.155, 6, 0.6))
    step = lambda q: zc + 0.62 if q < 0.36 else zc + 0.50 if q < 0.58 else zc + 0.26 if q < 0.86 else 0.0
    for sgn in (1, -1):
        c = []
        for q in (0.30, 0.42, 0.55, 0.62, 0.82, 0.90, 1.08, 1.27, 1.45):
            x, y = sgn * q * 0.97, 0.10 - q * 0.10
            c.append((x, y, max(step(q), (top(x / 1.19, y / 1.19) - 0.10) * 1.19 + 0.10)))  # (over the plates, which stand 10 to 17 % off the hill)
        x, y = 1.54 * sgn, -0.05
        c += [(x, y, 0.16), (x * 1.03, y, -0.12), (x * 1.04, y, -0.40)]
        w = np.interp(np.linspace(0, 1, 12), [0, 0.6, 0.85, 1], [0.050, 0.085, 0.115, 0.135])
        wt.append(stick(c, w, 4))
        fo += [flat(fb.gem(1)[0] * r, fb.gem(1)[1]).xf(T(x * 1.04 + a_, y + b_, -0.42 + c_)) for a_, b_, c_, r in ((0.04 * sgn, 0.09, 0, 0.11), (0.0, -0.09, -0.02, 0.12))]
    # stairs up the front
    for i in range(6):
        u = i / 5
        st.append(box(0.26, 0.15, 0.15, T(0, 1.20 - 0.82 * u, top(0, 1.20) - 0.06 + (zc + 0.42 - top(0, 1.20)) * u)))
    # towers, broken walls, an arch, trees
    tower(0.62, 0.30, 0.62, 0.120, "gold")
    tower(-0.64, 0.24, 0.78, 0.125, "spire")
    tower(0.58, -0.52, 0.86, 0.130, "spire")
    tower(-0.56, -0.58, 0.60, 0.135, "gold")
    tower(0.0, -0.86, 0.50, 0.150, "broken")
    tower(-0.92, -0.18, 0.40, 0.105, "broken")
    tower(0.94, -0.10, 0.36, 0.100, "gold")
    for x, y, h in ((-0.40, 0.92, 0.34), (-0.62, 0.78, 0.46), (0.42, 0.92, 0.40), (0.62, 0.78, 0.24), (0.36, -1.10, 0.30), (-0.34, -1.12, 0.38)):
        z = top(x, y) - 0.05
        sd.append(box(0.13, 0.13, 0.09, T(x, y, z)))
        column(x, y, z + 0.08, h, 0.045, h > 0.32)
    z = top(-0.51, 0.85) + 0.42
    st.append(bar((-0.38, 0.94, z - 0.06), (-0.66, 0.74, z + 0.06), 0.052))
    for x, y, r in ((0.84, -0.42, 0.125), (0.80, 0.56, 0.11), (-0.80, 0.56, 0.125), (-0.84, -0.52, 0.12), (-0.20, -1.16, 0.11), (0.66, -0.90, 0.10)):
        z = top(x, y)
        gr.append(flat(fb.gem(1)[0] * V(r, r, r * 1.2), fb.gem(1)[1]).xf(T(x, y, z + r * 1.1)))
        if r > 0.115:
            gr.append(flat(fb.gem(1)[0] * r * 0.74, fb.gem(1)[1]).xf(T(x + r * 0.8, y - r * 0.5, z + r * 0.6)))
    f.add("Head_city", join(*st), stone), f.add("Head_city_low", join(*sd), shadow), f.add("Head_gold", join(*gd), gold)
    f.add("Head_windows", join(*wn), glow, "n"), f.add("Head_water", join(*wt), aqua, "n"), f.add("Head_foam", join(*fo), (214, 250, 255)), f.add("Head_moss", join(*gr), moss)
    # ---- the dragon: an old, kind face at the end of a long neck
    nb_ = Body([(0, 2.24, 0.92), (0, 2.12, 0.50), (0, 1.86, 0.08), (0, 1.48, -0.08), (0, 1.02, -0.02)], [(0, 0.27, 0.28, 0.27), (0.3, 0.32, 0.33, 0.32), (0.7, 0.44, 0.40, 0.42), (1, 0.54, 0.44, 0.44)])
    body(f, nb_, [0, 1], skin, belly, name="Neck", rings=6, nb=9, nl=4, low=212)
    m = headmat(nb_, -2, 1.20)
    face = Fish("face")
    dragon_head(face, m, skin, belly, snout=0.92, wide=1.04, gape=8, iris=(255, 176, 30), glow=True, eyesize=0.215, lid=0.38, tilt=-8, slit=0.8, fang=0.7, ntooth=4, look=(0.08, 0.0), nostril=deep)
    for nm, gs in face.parts.items():
        f.parts[nm.replace("Head", "Neck_head", 1) if nm.startswith("Head") else nm] = gs
    f.add("Horns", both(join(antler_((0.19, -0.02, 0.36)), horn([(0.36, -0.10, 0.14), (0.58, -0.32, 0.12), (0.70, -0.60, 0.24)], 0.070, 5, 5))).xf(m), gold)
    # brows, whiskers and beard of moss, older than anybody
    f.add("Crest", both(join(tube(curve([(0.17, 0.42, 0.40), (0.33, 0.30, 0.47), (0.47, 0.10, 0.45), (0.58, -0.12, 0.28)], 6), [0.055, 0.085, 0.09, 0.08, 0.06, 0.01], 5), ribbon([(0.17, 0.82, 0.02), (0.36, 0.92, -0.04), (0.48, 0.78, -0.26), (0.46, 0.66, -0.56), (0.36, 0.66, -0.68)], 0.058, 7, 5))).xf(m), (206, 232, 150))
    beard = [stick(curve([(x, y, -0.26), (x * 1.2, y + 0.03, -0.26 - l_ * 0.5), (x * 1.1, y - 0.16, -0.26 - l_)], 5), np.array([0.09, 0.11, 0.09, 0.055, 0.005]), 5) for x, y, l_ in ((0, 0.60, 0.66), (0.12, 0.50, 0.52), (-0.12, 0.50, 0.52), (0.21, 0.34, 0.40), (-0.21, 0.34, 0.40))]
    f.add("Crest", join(*beard).xf(m), (206, 232, 150))
    ear_ = fan((0.36, -0.10, 0.0), unit(V(0.75, -0.62, 0.1)), V(0, 0, 1), np.linspace(-40, 40, 4), [0.32, 0.44, 0.44, 0.32], width=0.22, notch=0.8, vs=2)
    f.add("Horns_ear", both(ear_).xf(m), deep)
    ns = [nb_.pt(t, 90, 0.92) for t in (0.16, 0.42, 0.68)]
    f.add("Neck_crest", join(*[fin([(p + V(0, 0.10, 0.06), p + V(0, 0.02, 0.30)), (p + V(0, -0.12, -0.06), p + V(0, -0.26, 0.26))], V(1, 0, 0), th=0.05, notch=0.95, vs=2, web=1.0) for p in ns]), gold)
    # flippers: great oars with a glowing pattern
    for i, (x, y, s_, sw, ln) in enumerate(((1.02, 0.84, 1, -24, 1.55), (-1.02, 0.84, -1, -24, 1.55), (0.96, -1.02, 1, -56, 1.0), (-0.96, -1.02, -1, -56, 1.0))):
        d = unit(V(math.cos(rad(sw)), math.sin(rad(sw)), -0.20))
        bk = unit(V(0, -1, 0) - d * (V(0, -1, 0) @ d))
        u = np.linspace(0, 1, 9)[:: 1 if i < 2 else 2]
        mid = np.array([V(abs(x), y, -0.02) + d * ln * q + bk * ln * 0.30 * q ** 2 for q in u])
        wd = ln * np.array([0.13, 0.20, 0.235, 0.235, 0.215, 0.18, 0.135, 0.08, 0.012])[:: 1 if i < 2 else 2]
        nseg = 2 if i < 2 else 1
        for k in range(nseg):
            a_, z_ = (0, 5) if nseg == 1 else ((0, 5), (4, 9))[k]
            g = tube(mid[a_:z_], wd[a_:z_], 9, side=bk, flatten=0.32)
            sp = join(*[speck(mid[j] + V(0, 0, wd[j] * 0.30) + bk * o * wd[j], unit(V(0, 0, 1)), 0.060 * ln ** 0.5, 5, 0.4) for j in range(max(1, a_), min(8 if i < 2 else 4, z_)) for o in ((-0.35, 0.35) if j < 6 and i < 2 else (0,)) if not (k == 0 and j == 4 and nseg == 2)])
            f.add(f"Flip{i + 1}_{k}", g if s_ > 0 else g.mirror(), skin if k == 0 else mix(skin, deep, 0.5))
            f.add(f"Flip{i + 1}_{k}_glow", sp if s_ > 0 else sp.mirror(), aqua, "n")
    # a dragon's tail
    tl = curve([(0, -1.36, -0.02), (0, -1.72, -0.02), (0, -2.02, 0.10), (0, -2.24, 0.36)], 9)
    for k in range(2):
        f.add(f"Tail1_{k}", tube(tl[k * 4:k * 4 + 5], np.linspace(0.27, 0.075, 9)[k * 4:k * 4 + 5], 9), mix(skin, deep, k * 0.5))
        f.add(f"Tail1_{k}_crest", join(*[fin([(p + V(0, 0.08, 0.05), p + V(0, 0.0, 0.36 - 0.10 * k)), (p + V(0, -0.10, 0.05), p + V(0, -0.24, 0.32 - 0.10 * k))], V(1, 0, 0), th=0.045, notch=0.95, vs=2, web=1.0) for p in (tl[k * 4 + 1], tl[k * 4 + 3])]), gold)
    f.add("Tail1_1_crest", fan(tl[-1], V(0, -0.72, 0.70), V(0, 0.70, 0.72), np.linspace(-62, 62, 5), [0.40, 0.52, 0.60, 0.52, 0.40], width=0.10, notch=0.82, th=0.045, vs=2), gold)


def antler_(root):
    """a short mossy antler, thicker than fb.antler so it reads from far away"""
    p = lambda x, y, z: np.asarray(root, float) + V(x, y, z)
    return join(horn([root, p(0.10, -0.20, 0.24), p(0.26, -0.46, 0.44), p(0.30, -0.74, 0.76)], 0.095, 6, 5), horn([p(0.11, -0.22, 0.26), p(0.26, -0.12, 0.46), p(0.28, -0.06, 0.64)], 0.062, 4, 5), horn([p(0.24, -0.44, 0.42), p(0.46, -0.58, 0.46), p(0.58, -0.70, 0.60)], 0.055, 4, 5))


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
            p = nt.nodes["Principled BSDF"]
            p.inputs["Alpha"].default_value = alpha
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
        names = [n for n in names if n in want or n.replace(" ", "").replace("'", "") in want]
    return names


def tile(name, v="a"):
    return os.path.join(TILES, name.replace(" ", "").replace("'", "") + ("" if v == "a" else "_" + v) + ".png")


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
            bpy.context.scene.render.filepath = tile(f.name, v)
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
    """FishBatch5a_1.glb and _2.glb, about 300 meshes each: what Roblox takes without trouble"""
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
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch5a.py (export). Puts the 13 ancient fish of the Lost Sea into the game.")
    swap("-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.",
         "-- Run in Studio (Edit) after inserting the uploaded FishBatch5a_1.glb / _2.glb (or FishBatch5a.glb) under\n-- ServerStorage.FishBatch5aImport (one model, or a folder with both).")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 5a")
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
    # the last three, the grandest, share a row of bigger tiles
    small, big = names[:-3], names[-3:]
    W = w * cols
    rows = -(-len(small) // cols)
    bw = W // 3
    bh = bw * 3 // 4
    H = rows * (h + top) + bh + top
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[112, 190, 206]]]) * (1 - t) + np.array([[[30, 76, 104]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)

    def put(n, x, y, tw, th):
        a = Image.open(tile(n)).convert("RGBA").resize((tw, th), Image.LANCZOS)
        im.alpha_composite(a, (int(x), int(y + top - 4)))
        d.text((x + tw / 2, y + 22), n, font=font(24), fill="white", anchor="mm", stroke_width=2, stroke_fill=(12, 40, 60))
        d.text((x + tw / 2, y + 47), RARITY[n], font=font(16), fill=GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(12, 40, 60))
    for i, n in enumerate(small):
        r = i // cols
        inrow = min(cols, len(small) - r * cols)
        put(n, (W - inrow * w) / 2 + (i % cols) * w, r * (h + top), w, h)
    for i, n in enumerate(big):
        put(n, i * bw, rows * (h + top), bw, bh)
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
