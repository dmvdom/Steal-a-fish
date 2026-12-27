"""Fish batch 5c: the 16 INTERGALACTIC fish of the Lost Dimension (aliens, robots, spaceships, living planets).
Uses the toolkit of fish_batch4.py and its rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose toward
+Y, Z up, Spine/Arm/Leg segments that the swim code bends. New here:
  * "__tNN" = see-through SmoothPlastic, NN % transparent (helmets, slime, light beams). Not Glass: Roblox hides
    glowing and see-through things behind Glass. The import script sets it; FishBuilder keeps it.

    python assets/blender/run_slot.py fish_batch5c.py export                      .glb (whole + split), .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch5c.py tiles [only=Blorp,GloopFry] [quick] [views=a+s+f+t+b]
    python assets/blender/fish_batch5c.py sheet                                   puts the tiles together (needs Pillow)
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
from fish_batch4 import (BONE, INK, LOD, MAW, PREVIEW, SPACING, STOUT, T, TAU, V, WHITE, Ball, Body, Fish, Geo, R, S,  # noqa: E402
                         annulus, arg, band, body, both, cone, crystal, curve, cut_geo, cuts_of, dome, dragon_head, ell, eyes, fan, few, fin, flat,
                         frame, grid_faces, headmat, horn, hump, hx, join, limb, loft, mix, patch, pincer, rad, ribbon, ridge, shade, side_fins,
                         smooth, snapper, star, stats, tail_fan, tube, unit)

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB5C_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb5c"), "tiles")
NAME = "FishBatch5c"
RARITY = {}
ALL = {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- more shapes
def lathe(prof, seg=24, m=None, soft=42):
    """A turned shape round Z. prof = [(radius, z)] going UP along an outside (down along an inside);
    edges sharper than `soft` degrees stay crisp."""
    seg = few(seg, 8)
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


AHEAD = R("x", -90)  # turns the Z of a lathe to +Y (the nose)


def torus(r, th, m=None, seg=26, ring=7, squash=1.0):
    a = np.linspace(0, TAU, few(seg, 10) + 1)
    g = tube(np.stack([np.cos(a) * r, np.sin(a) * r * squash, a * 0], 1), th, ring, cap=False)
    return g if m is None else g.xf(m)


def rbox(size, b=0.03, m=None):
    """a box with cut-off edges"""
    h = np.array(size, float) / 2
    b = min(b, h.min() * 0.9)
    v, at = [], {}
    sg = [(x, y, z) for x in (1, -1) for y in (1, -1) for z in (1, -1)]
    for s in sg:
        for k in range(3):
            p = np.array(s) * (h - b)
            p[k] += s[k] * b
            at[s, k] = len(v)
            v.append(p)
    f = [tuple(at[s, k] for k in range(3)) for s in sg]
    for k in range(3):
        i, j = [q for q in range(3) if q != k]
        for e in (1, -1):
            c = []
            for a, b_ in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                s = [0, 0, 0]
                s[k], s[i], s[j] = e, a, b_
                c.append(at[tuple(s), k])
            f += [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
        for a in (1, -1):
            for b_ in (1, -1):
                s, t = [0, 0, 0], [0, 0, 0]
                s[k], s[i], s[j] = 1, a, b_
                t[k], t[i], t[j] = -1, a, b_
                s, t = tuple(s), tuple(t)
                f += [(at[s, i], at[t, i], at[t, j]), (at[s, i], at[t, j], at[s, j])]
    g = flat(v, f, centre=V(0, 0, 0))
    return g if m is None else g.xf(m)


def coil(p, q, r, turns, th, seg=5, per=9):
    """a spring from p to q"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    M = frame(p, q - p)
    t = np.linspace(0, 1, int(turns * per) + 1)
    a = t * turns * TAU
    k = np.minimum(1, np.minimum(t, 1 - t) * turns * 1.2 + 0.35)
    loc = np.stack([np.cos(a) * r * k, np.sin(a) * r * k, t * np.linalg.norm(q - p)], 1)
    return tube(loc @ M[:3, :3].T + p, th, seg)


def speck(p, n, r, sides=5, h=0.5):
    """a tiny star lying on a surface: a flat pyramid, 5 triangles"""
    M = frame(p, n)
    v = [(math.cos(a) * r, math.sin(a) * r, -0.3 * r) for a in np.linspace(0, TAU, sides, endpoint=False)] + [(0, 0, r * h)]
    f = [(i, (i + 1) % sides, sides) for i in range(sides)]
    return flat(v, f, out=np.array([(math.cos((i + 0.5) * TAU / sides), math.sin((i + 0.5) * TAU / sides), 1) for i in range(sides)])).xf(M)


def swirl(rad_, arms=2, turns=0.75, r0=0.16, w=0.17, n=17, seg=6, thick=0.4, phase=0.0, hand=1):
    """the arms of a spiral galaxy, lying in the XY plane"""
    t = np.linspace(0, 1, n)
    out = []
    for k in range(arms):
        a = phase + k * TAU / arms + hand * t * turns * TAU
        r = rad_ * (r0 + (1 - r0) * t ** 0.92)
        rr = rad_ * w * np.sin(np.pi * np.clip(t * 0.90 + 0.10, 0, 1)) ** 0.8 * (1 - 0.35 * t) + 0.002
        out.append(tube(np.stack([np.cos(a) * r, np.sin(a) * r, a * 0], 1), rr, seg).xf(S(1, 1, thick)))
    return join(*out)


def wire(path, r, seg=3, cap=False, **kw):
    """a tube too thin for anybody to count its sides"""
    was, least = LOD[0], fb.few.__defaults__
    LOD[0], fb.few.__defaults__ = 1.0, (3,)
    try:
        return tube(np.asarray(path, float), r, seg, cap=cap, **kw)
    finally:
        LOD[0], fb.few.__defaults__ = was, least


def line(pts, r=0.02, seg=5, cap=True):
    return tube(np.array(pts, float), r, seg, cap=cap)


def pane(w, h, d, m):
    """a little window: a plate without a back"""
    a, b, c, e = w / 2, h / 2, w / 2 - d * 0.6, h / 2 - d * 0.6
    v = [(a, b, 0), (-a, b, 0), (-a, -b, 0), (a, -b, 0), (c, e, d), (-c, e, d), (-c, -e, d), (c, -e, d)]
    f = [(4, 5, 6), (4, 6, 7)] + [t for i in range(4) for t in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i))]
    return flat(v, f, centre=V(0, 0, -1)).xf(m)


def slab(pts, th, m=None, bevel=0.0):
    """a flat plate: outline in the XY plane (convex or star-shaped round its middle), thickness th"""
    p = np.array(pts, float)
    c = p.mean(0)
    n = len(p)
    q = c + (p - c) * (1 - bevel)
    top = [(x, y, th / 2) for x, y in q]
    bot = [(x, y, -th / 2) for x, y in q]
    out = [flat(top + [(*c, th / 2)], [(i, (i + 1) % n, n) for i in range(n)], out=V(0, 0, 1)),
           flat(bot + [(*c, -th / 2)], [(i, (i + 1) % n, n) for i in range(n)], out=V(0, 0, -1))]
    mid = [(x, y, 0) for x, y in p]
    for a, b in ((top, mid), (mid, bot)):
        out.append(flat(a + b, [t for i in range(n) for t in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))], centre=V(*c, 0)))
    g = join(*out)
    return g if m is None else g.xf(m)


def plume(p, q, r, bend=(0, 0, 0), seg=9, n=9, fat=0.28):
    """a flame or drop: round where it starts, pointed at the far end"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    path = curve([p, (p + q) / 2 + np.asarray(bend, float), q], n)
    t = np.linspace(0, 1, n)
    rr = r * np.where(t < fat, np.sqrt(np.maximum(1 - (1 - t / fat) ** 2 * 0.75, 0)), np.maximum(1 - (t - fat) / (1 - fat), 0) ** 0.85)
    rr[-1] = 0.003
    return tube(path, rr, seg)


def onball(b, x, z, grow=1.0):
    """the point of a Ball's front straight ahead of (x, z)"""
    k = b.k
    y = max(0.0, 1 - abs(x / b.r[0]) ** k - abs(z / b.r[2]) ** k) ** (1 / k) * b.r[1]
    return V(x, y, z) * grow


def round_end(b, q=0.12):
    """closes the far end of a Body like a ball"""
    tt = np.linspace(0, 1, 401)
    b.prof *= np.sqrt(np.maximum(1 - np.maximum(1 - (1 - tt) / q, 0) ** 2, 1e-4))[:, None]
    return b


def stalk(f, piece, pts, r, rgb, ball, brgb, bmat="n", n=9):
    p = curve(pts, n)
    f.add(piece, tube(p, np.linspace(r, r * 0.6, n), 6), rgb)
    f.add(piece + "_ball", ell(p[-1], ball, 10, 7), brgb, bmat)


# ------------------------------------------------------------------------------- Common
@fish("Gloop Fry", "Common", cam=-40, tilt=10, lod=0.95)
def gloop(f):
    c1, c2, c3 = (164, 255, 40), (40, 160, 40), (255, 60, 190)
    b = Ball((0.66, 0.68, 0.60), 2.1, tail=0.10)
    f.add("Head", b.geo(24, 15), (70, 214, 50), "t40")
    # what it swallowed is still floating inside: a fish bone and some bubbles
    M = T(-0.16, -0.16, -0.24) @ R("z", 14) @ R("x", 20) @ S(1.15)
    bone = [line([(0, 0.26, 0), (0, 0, 0), (0, -0.30, 0)], 0.028), ell((0, 0.31, 0), (0.05, 0.11, 0.10), 8, 6)]
    bone += [line([(0, y, -h), (0, y + 0.03, 0), (0, y, h)], 0.020) for y, h in ((0.12, 0.14), (0.0, 0.15), (-0.12, 0.12), (-0.30, 0.15))]
    f.add("Head_bone", join(*bone).xf(M), WHITE)
    f.add("Head_bubble", join(*[ell(p, r, 8, 6) for p, r in (((0.34, 0.10, -0.24), 0.075), ((-0.46, 0.14, -0.10), 0.07), ((0.30, -0.24, -0.26), 0.05), ((-0.10, 0.10, -0.44), 0.05), ((-0.36, 0.22, -0.32), 0.04))]), (236, 255, 90), "n")
    # a thick hood of slime running down over it, fat round drips at the end
    hood = Ball((0.70, 0.72, 0.645), 2.1, tail=0.10)
    a = np.linspace(0, TAU, 72, endpoint=False)
    edge = np.full(72, 0.20) + 0.03 * np.cos(a * 5)
    for d, ln, w in ((6, 0.36, 15), (40, 0.10, 13), (140, 0.12, 13), (174, 0.42, 15), (208, 0.18, 13), (240, 0.60, 16), (274, 0.30, 13), (304, 0.66, 16), (336, 0.26, 13)):
        u = np.abs((np.degrees(a) - d + 180) % 360 - 180) / w
        edge = np.minimum(edge, 0.20 - ln * np.sqrt(np.clip(1 - u ** 2, 0, 1)) ** 1.1 * (u < 1))
    rows = []
    for q, fat in ((0.0, 1.0), (0.45, 1.0), (0.75, 1.01), (0.90, 1.035), (0.97, 1.06), (1.0, 1.045), (1.01, 0.95)):
        z = np.cos(q * np.arccos(np.clip(edge / 0.645, -1, 1)))  # along the ball from the top to the edge
        k = np.sqrt(np.maximum(1 - z ** 2, 0))
        rows.append(hood.at(np.stack([np.cos(a) * k, np.sin(a) * k, z], 1), 1.0) * fat)
    v = np.concatenate(rows)
    fs = grid_faces(len(rows), 72, True)
    f.add("Head_hood", Geo(v, smooth(v, fs, v * 0), fs), c1)
    # ONE enormous eye
    eyes(f, (0, 0.52, 0.15), (0, 1, 0.12), 0.39, iris=c3, glow=True, lid=0.14, tilt=0, lid_rgb=c1, look=(-0.12, 0.0), pupil=30, sides=(1,), bulge=0.80)
    sm = [onball(b, x, -0.41 + 0.80 * x * x, 1.03) for x in np.linspace(-0.36, 0.36, 11)]
    f.add("Mouth", line(sm, 0.036, 6), (14, 84, 40))
    f.add("Teeth", rbox((0.13, 0.05, 0.13), 0.02, T(*(onball(b, 0.12, -0.45) + V(0, 0.03, 0)))), WHITE)
    for s in (1, -1):
        stalk(f, "Antenna", [(0.20 * s, 0.10, 0.60), (0.27 * s, 0.16, 0.86), (0.44 * s, 0.08, 1.00), (0.52 * s, 0.22, 1.12)] if s > 0 else [(0.20 * s, 0.10, 0.60), (0.24 * s, 0.10, 0.92), (0.36 * s, 0.22, 1.14), (0.30 * s, 0.34, 1.26)], 0.046, c2, 0.110, c3)
    # a runny fish tail with drops coming off it
    f.add("Spine1_0", tube(curve([(0, -0.44, 0.02), (0, -0.68, 0.0), (0, -0.88, 0.01)], 6), [0.46, 0.38, 0.30, 0.24, 0.20, 0.185], 12), c1)
    f.add("Spine1_1", ell((0, -0.94, 0.02), (0.18, 0.18, 0.20), 11, 8), c1)
    lobes = [ell((0, -1.10, 0.02), (0.13, 0.17, 0.20), 10, 7)]
    for z, y, rr in ((0.40, -1.36, 0.215), (-0.34, -1.32, 0.19)):
        p = curve([(0, -1.02, z * 0.12), (0, -1.16, z * 0.55), (0, y, z)], 5)
        lobes += [tube(p, np.linspace(0.16, rr * 0.86, 5), 9).xf(S(0.72, 1, 1)), ell((0, y, z), (rr * 0.74, rr, rr * 1.06), 11, 8)]
    f.add("Spine1_2", join(*lobes), c1)
    f.add("Spine1_2_drop", join(ell((0, -1.60, 0.70), 0.085, 8, 6), ell((0, -1.62, -0.10), 0.07, 8, 6), ell((0, -1.54, -0.62), 0.065, 8, 6), ell((0, -1.80, 0.86), 0.05, 7, 5)), c1)
    for s, tag in ((1, "R"), (-1, "L")):
        g = ell((0.80, -0.22, -0.16), (0.25, 0.15, 0.07), 12, 8, R("y", 22) @ R("z", -34))
        f.add(f"Fin_pectoral_{tag}", g if s > 0 else g.mirror(), c1)


@fish("Jetpack Guppy", "Common", cam=-52, tilt=16, lod=0.80)
def jetpack(f):
    c1, c2, c3 = (38, 206, 190), (255, 236, 176), (255, 122, 40)
    tin, red, gold, dark = (196, 206, 220), (238, 52, 58), (255, 200, 60), (62, 66, 84)
    b = Body([(0, 0.78, 0.0), (0, 0.3, 0.02), (0, -0.25, 0.02), (0, -0.80, 0.04)], [(0, 0.26, 0.24, 0.26), (0.14, 0.38, 0.38, 0.38), (0.42, 0.43, 0.46, 0.46), (0.70, 0.25, 0.29, 0.28), (1, 0.10, 0.15, 0.14)], nose=0.13)
    cuts = [0, 0.60, 0.74, 0.88, 1.0]
    body(f, b, cuts, c1, c2, first="Head", rings=4, nb=13, nl=7, poke=0.0, rings0=11)
    r = random.Random(5)
    f.add("Head_spots", join(*[ell((0, 0, 0), (q, q, 0.018), 9, 5).xf(frame(b.pt(t, d, 1.0), b.nrm(t, d))) for t, d, q in ((0.40, 6, 0.085), (0.50, 24, 0.06), (0.47, -14, 0.05), (0.40, 174, 0.085), (0.50, 156, 0.06), (0.47, 194, 0.05), (0.56, 0, 0.045), (0.56, 180, 0.045))]), (150, 90, 255))
    # racing goggles, teeth clenched
    p, o = b.pt(0.21, 26, 0.92), unit(V(0.72, 0.68, 0.24))
    eyes(f, p, o, 0.225, iris=(150, 90, 255), lid=0.02, tilt=-14, lid_rgb=c1, look=(0.05, 0.02), pupil=24)
    G = frame(p + o * 0.055, o)
    f.add("Head_goggle", both(torus(0.245, 0.052, G, 20, 7)), gold)
    f.add("Head_strap", both(tube(np.array([b.pt(t, d, 1.03) for t, d in ((0.30, 20), (0.36, 32), (0.40, 50), (0.42, 72), (0.42, 90))]), 0.040, 6, side=(1, 0, 0))), dark)
    f.add("Head_strap", line([(-0.09, 0.72, 0.17), (0, 0.75, 0.17), (0.09, 0.72, 0.17)], 0.035), gold)
    f.add("Mouth", ell((0, 0.735, -0.125), (0.19, 0.075, 0.095), 14, 8), (120, 26, 50))
    f.add("Teeth", join(*[rbox((0.078, 0.05, 0.062), 0.014, T(x, 0.792 - abs(x) * 0.13, z) @ R("z", -x * 60)) for x in (-0.125, -0.042, 0.042, 0.125) for z in (-0.088, -0.158)]), WHITE)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.08, 0.055, 0.018), 9, 5).xf(frame(b.pt(0.17, -20, 1.0), b.nrm(0.17, -20)))), (255, 140, 150))
    # the jetpack: two tin tanks, a pack with a dial, straps and far too much fire
    M = T(0, -0.16, 0.60) @ R("x", 9)
    for s in (1, -1):
        A = M @ T(0.235 * s, 0, 0.02) @ AHEAD
        f.add("Head_tank", lathe([(0.10, -0.50), (0.17, -0.49), (0.215, -0.42), (0.215, 0.24)], 16, A), tin)
        f.add("Head_nose", lathe([(0.235, 0.20), (0.235, 0.27), (0.20, 0.40), (0.12, 0.54), (0.05, 0.60), (0.001, 0.62)], 16, A), red)
        f.add("Head_goggle", join(torus(0.222, 0.030, A @ T(0, 0, -0.30), 16, 6), torus(0.222, 0.030, A @ T(0, 0, 0.02), 16, 6)), gold)
        f.add("Head_nozzle", lathe([(0.185, -0.72), (0.15, -0.62), (0.10, -0.52), (0.10, -0.46)], 14, A), dark)
        f.add("Head_flame", plume((0, 0, -0.64), (0.02 * s, 0.10, -1.62), 0.215, (0, -0.02, 0), 10, 9, 0.36).xf(A), (255, 96, 16), "t35")
        f.add("Head_fire", plume((0, 0, -0.64), (0.01 * s, 0.05, -1.24), 0.135, (0, 0, 0), 8, 7, 0.36).xf(A), (255, 190, 20), "n")
        w = slab([(0, 0), (0.42, -0.30), (0.42, -0.46), (0, -0.32)], 0.05, M @ T(0.42 * s, 0.10, 0.02) @ (S(1) if s > 0 else R("y", 180)), 0.06)
        f.add("Head_nose", w, red)
    f.add("Head_nose", rbox((0.24, 0.50, 0.26), 0.05, M @ T(0, 0.02, 0.05)), red)
    f.add("Head_dial", ell((0, 0, 0), (0.075, 0.075, 0.04), 12, 6).xf(M @ T(0, 0.04, 0.18)), (120, 255, 60), "n")
    for t in (0.36, 0.55):
        band(f, b, cuts, t - 0.026, t + 0.026, dark, grow=1.035, seg=18, tag="strap", n=1)
    # the guppy's grand tail, blown back
    tail_fan(f, b, cuts, [0.50, 0.62, 0.66, 0.70, 0.66, 0.62, 0.50], [-66, -44, -22, 0, 22, 44, 66], c3, width=0.18, tips=(255, 214, 70), tmat="", notch=0.9, th=0.035)
    g = fan(b.pt(0.44, -28, 0.9), unit(V(0.7, -0.70, -0.1)), V(0.1, -0.2, -1), np.linspace(-40, 40, 5), [0.30, 0.36, 0.38, 0.34, 0.26], width=0.2, notch=0.9)
    f.add("Fin_pectoral_R", g, c3), f.add("Fin_pectoral_L", g.mirror(), c3)
    for s in (1, -1):
        stalk(f, "Antenna", [(0.12 * s, 0.56, 0.34), (0.18 * s, 0.66, 0.54), (0.26 * s, 0.58, 0.72)], 0.026, c1, 0.062, (120, 255, 60), n=6)


@fish("Tri-Eye Tetra", "Common", cam=-46, tilt=10, lod=0.95)
def trieye(f):
    c1, c2, cy, mg, ye = (112, 48, 226), (226, 190, 255), (0, 240, 220), (255, 50, 180), (255, 214, 40)
    b = Body([(0, 0.76, -0.04), (0, 0.30, 0.0), (0, -0.25, 0.02), (0, -0.78, 0.04)], [(0, 0.22, 0.22, 0.24), (0.14, 0.33, 0.44, 0.40), (0.38, 0.36, 0.70, 0.62), (0.64, 0.25, 0.50, 0.44), (0.86, 0.12, 0.20, 0.19), (1, 0.08, 0.13, 0.13)], nose=0.12)
    cuts = [0, 0.52, 0.68, 0.84, 1.0]
    body(f, b, cuts, c1, c2, first="Head", rings=4, nb=13, nl=7, low=212, poke=0.0, rings0=11)
    # three eyes, three colours, and none of them agree where to look
    eyes(f, b.pt(0.19, 6, 0.88), (0.80, 0.60, 0.05), 0.215, iris=cy, glow=True, lid=0.16, tilt=8, lid_rgb=c1, look=(0.22, -0.10), pupil=26, sides=(1,))
    eyes(f, b.pt(0.19, 6, 0.88), (0.80, 0.60, 0.05), 0.215, iris=ye, glow=True, lid=0.10, tilt=8, lid_rgb=c1, look=(-0.05, 0.16), pupil=26, sides=(-1,))
    f.add("Head", ell(b.pt(0.23, 90, 0.86), (0.18, 0.18, 0.17), 12, 8), c1)
    eyes(f, b.pt(0.23, 90, 1.0) + V(0, 0.06, 0.10), (0, 0.90, 0.42), 0.275, iris=mg, glow=True, lid=0.20, tilt=0, lid_rgb=c1, look=(-0.18, 0.05), pupil=26, sides=(1,), bulge=0.8)
    sm = [(math.sin(a) * 0.15, 0.765 - 0.05 * math.sin(a) ** 2, -0.12 - 0.05 * math.cos(a)) for a in np.linspace(-1.3, 1.3, 9)]
    f.add("Mouth", line(sm, 0.024, 6), (60, 14, 110))
    f.add("Teeth", both(cone((0.07, 0.765, -0.155), (0.07, 0.785, -0.075), 0.028, 5, sharp=True)), WHITE)
    # light bent into arrows on its sides
    for k, (t, col, w) in enumerate(((0.36, cy, 0.042), (0.49, mg, 0.038), (0.62, cy, 0.034), (0.75, mg, 0.028))):
        for s in (1, -1):
            dg = lambda u: 90 - s * u
            pts = [b.pt(t + 0.075 * (1 - abs(u - 84) / 62.0) * -1 + 0.03, dg(u), 1.015) for u in np.linspace(22, 146, 11)]
            f.add(f"{b.names[b.seg(cuts, t)]}_stripe{'ab'[k % 2]}", tube(np.array(pts), w * np.array([0.3] + [1] * 9 + [0.3]), 6), col, "n")
    # swept fins like the wings of a star fighter
    for sg, nm in ((1, "Fin_dorsal"), (-1, "Fin_under")):
        rays = []
        for i, (t, ln, lean) in enumerate(((0.32, 0.26, 0.5), (0.38, 0.50, 0.85), (0.44, 0.72, 1.25), (0.50, 0.48, 1.3), (0.56, 0.32, 1.4), (0.62, 0.22, 1.5))):
            p = b.pt(t, 90 * sg, 0.9)
            q = p + V(0, -ln * lean, ln * sg)
            rays.append((p, q, (p + q) / 2 + V(0, 0.10 * ln, 0.06 * ln * sg)))
        a, o = fin(rays, V(1, 0, 0), th=0.04, notch=0.86, split=0.66)
        f.add(nm, a, c1), f.add(nm + "_tip", o, mg, "n")
    a, u = V(0, -1, 0), V(0, 0, 1)
    g = fan(b.c(0.98), a, u, [-52, -36, -14, 14, 36, 52], [0.62, 0.78, 0.34, 0.34, 0.78, 0.62], width=0.16, notch=0.84, split=0.62, th=0.035)
    f.add("Spine1_2_fin", g[0], c1), f.add("Spine1_2_tip", g[1], cy, "n")
    g = fan(b.pt(0.42, -24, 0.9), unit(V(0.75, -0.62, -0.15)), V(0, -0.25, -1), np.linspace(-34, 40, 5), [0.52, 0.46, 0.38, 0.30, 0.22], width=0.2, notch=0.86, split=0.66)
    for q, col, mt in ((g[0], c1, ""), (g[1], mg, "n")):
        f.add("Fin_pectoral_R", q, col, mt), f.add("Fin_pectoral_L", q.mirror(), col, mt)
    # feelers with a light on the end
    for s in (1, -1):
        stalk(f, "Whisker", [(0.10 * s, 0.70, -0.20), (0.20 * s, 0.86, -0.42), (0.26 * s, 0.76, -0.66), (0.34 * s, 0.86, -0.80)], 0.026, c1, 0.06, ye, n=8)


# ------------------------------------------------------------------------------- Uncommon
@fish("Helmet Goldfish", "Uncommon", cam=-44, tilt=10, lod=0.84)
def helmet(f):
    white, grey, org, gold = (240, 243, 250), (150, 158, 178), (255, 122, 26), (255, 196, 60)
    red = (255, 50, 50)
    C, RR = V(0, 0, 0.34), 0.80
    n = unit(V(0, 0.94, 0.30))
    s0 = -0.30
    b = ell(C, RR, 34, 23)
    vis, _ = cut_geo(b, lambda x, y, z: (x - C[0]) * n[0] + (y - C[1]) * n[1] + (z - C[2]) * n[2] - s0)
    f.add("Head_visor", vis, (190, 235, 255), "t80")
    b = ell(C, RR * 1.045, 34, 23)
    _, back = cut_geo(b, lambda x, y, z: (x - C[0]) * n[0] + (y - C[1]) * n[1] + (z - C[2]) * n[2] - s0)
    f.add("Head", back, white)
    inn = ell(C, RR * 0.99, 26, 17)
    _, inn = cut_geo(inn, lambda x, y, z: (x - C[0]) * n[0] + (y - C[1]) * n[1] + (z - C[2]) * n[2] - s0)
    f.add("Head_lining", Geo(inn.v, -inn.n, inn.f), (60, 170, 235))
    f.add("Head_rim", torus(math.sqrt((RR * 1.02) ** 2 - s0 ** 2), 0.062, frame(C + n * s0, n), 34, 8), org)
    # shine painted on the bubble
    gl = []
    for a0, a1, k in ((112, 158, 0.86), (166, 176, 0.86)):
        pts = []
        for a in np.linspace(a0, a1, 8 if a1 - a0 > 20 else 4):
            d = unit(n * 0.42 + V(math.cos(rad(a)), 0, math.sin(rad(a))) * k)
            pts.append(C + d * RR * 1.005)
        gl.append(tube(np.array(pts), 0.034, 6))
    f.add("Head_shine", join(*gl), WHITE)
    # collar, chest panel, backpack with a blinking mast
    M = T(0, 0, 0.34)
    f.add("Head_collar", lathe([(0.001, -0.86), (0.40, -0.86), (0.50, -0.80), (0.58, -0.68), (0.60, -0.58), (0.56, -0.50), (0.50, -0.48)], 26, M), white)
    f.add("Head_rim", torus(0.605, 0.048, M @ T(0, 0, -0.62), 28, 7), org)
    P = T(0, 0.585, -0.30) @ R("x", -14)
    f.add("Head_panel", rbox((0.46, 0.10, 0.22), 0.03, P), grey)
    for x, col in ((-0.14, red), (0.0, (255, 210, 30)), (0.14, (70, 240, 90))):
        f.add("Head_button", ell((x, 0.055, 0.0), (0.045, 0.035, 0.045), 8, 6).xf(P), col, "n")
    f.add("Head_pack", rbox((0.66, 0.30, 0.74), 0.07, T(0, -0.90, 0.22)), grey)
    f.add("Head_rim", both(tube(curve([(0.30, -0.95, -0.12), (0.62, -0.74, -0.34), (0.62, -0.30, -0.36)], 8), 0.055, 7)), org)
    f.add("Head", both(lathe([(0.10, -0.32), (0.13, -0.28), (0.13, 0.26), (0.08, 0.36), (0.001, 0.38)], 12, T(0.20, -1.06, 0.22))), white)
    f.add("Antenna", line([(0.22, -0.88, 0.56), (0.24, -0.90, 1.18), (0.25, -0.92, 1.40)], 0.026), grey)
    f.add("Antenna_ball", ell((0.25, -0.92, 1.44), 0.075, 10, 7), red, "n")
    # the pilot
    g = Body([(0, 0.52, 0.34), (0, 0.20, 0.34), (0, -0.12, 0.35), (0, -0.36, 0.37)], [(0, 0.19, 0.19, 0.20), (0.22, 0.30, 0.32, 0.32), (0.55, 0.28, 0.34, 0.31), (0.85, 0.12, 0.15, 0.14), (1, 0.06, 0.09, 0.09)], nose=0.18)
    body(f, g, [0, 1], org, (255, 206, 96), name="Head_fish", rings=10, nb=12, nl=6, poke=0.0)
    f.add("Head_fish", join(fan((0, -0.02, 0.62), V(0, -0.5, 0.86), V(0, -0.86, -0.5), np.linspace(-34, 40, 5), [0.18, 0.27, 0.30, 0.26, 0.18], width=0.26, notch=0.9),
                            both(fan((0.25, 0.06, 0.22), unit(V(0.75, -0.5, -0.3)), V(0, -0.4, -0.9), np.linspace(-34, 34, 4), [0.22, 0.27, 0.26, 0.20], width=0.10, notch=0.9)),
                            fan((0, -0.34, 0.37), V(0, -1, 0), V(0, 0, 1), np.linspace(-58, 58, 6), [0.32, 0.36, 0.26, 0.26, 0.36, 0.32], width=0.10, notch=0.9)), (255, 96, 20))
    eyes(f, (0.215, 0.335, 0.44), (0.74, 0.66, 0.16), 0.195, iris=(40, 130, 255), lid=0.0, tilt=-16, lid_rgb=org, look=(0.04, 0.04), pupil=32)
    a = np.linspace(0, TAU, 11)
    f.add("Lips", tube(np.stack([np.cos(a) * 0.07, 0.530 + a * 0, 0.27 + np.sin(a) * 0.065], 1), 0.034, 6, cap=False), (255, 150, 90))
    f.add("Mouth", ell((0, 0.523, 0.27), (0.065, 0.02, 0.06), 8, 5), (120, 30, 40))
    f.add("Head_bubble", join(*[ell(p, q, 8, 6) for p, q in (((0.05, 0.56, 0.50), 0.045), ((-0.04, 0.52, 0.66), 0.06), ((0.06, 0.42, 0.84), 0.04))]), WHITE, "t30")
    # and it walks
    for s in (1, -1):
        hip, knee, foot = V(0.27 * s, 0.0, -0.48), V(0.34 * s, 0.06, -0.80), V(0.34 * s, 0.02, -1.10)
        nm = f"Leg{1 if s > 0 else 2}"
        rings = [tube(np.array([hip + (knee - hip) * u for u in np.linspace(0, 1, 9)]), 0.15 * (1 + 0.10 * (np.arange(9) % 2)), 11)]
        f.add(nm + "_0", join(*rings), white)
        f.add(nm + "_1", join(tube(np.array([knee, (knee + foot) / 2, foot]), [0.15, 0.155, 0.17], 11), ell(foot + V(0.0, 0.10, -0.03), (0.20, 0.29, 0.13), 13, 8)), org)
        f.add(nm + "_1_sole", ell(foot + V(0.0, 0.10, -0.10), (0.215, 0.305, 0.085), 13, 6), grey)


@fish("Martian Crab", "Uncommon", view="front", cam=-20, tilt=10, lod=0.70)
def martian(f):
    red, pale, deep = (236, 46, 48), (255, 160, 110), (150, 20, 44)
    metal, dark, lime, ye = (150, 156, 196), (84, 78, 132), (130, 255, 30), (255, 206, 30)
    b = Ball((0.64, 0.50, 0.38), 2.5)
    top, low = cut_geo(b.geo(26, 16), lambda x, y, z: z + 0.16)
    M = T(0, 0.10, 0.02)
    f.add("Head", top.xf(M), red)
    f.add("Head_belly", low.xf(M), pale)
    # its shell is a flying saucer
    A = T(0, -0.30, 0.38) @ R("x", 12) @ S(0.90)
    f.add("Shell_under", lathe([(0.001, -0.16), (0.40, -0.15), (0.74, -0.06), (0.96, 0.02), (0.99, 0.04)], 30, A), dark)
    f.add("Shell", lathe([(0.99, 0.04), (1.02, 0.08), (0.98, 0.12), (0.74, 0.21), (0.52, 0.30), (0.48, 0.31)], 30, A), metal)
    f.add("Shell_ring", torus(0.49, 0.045, A @ T(0, 0, 0.31), 26, 7), ye)
    for k, col in enumerate((lime, (255, 60, 200))):
        f.add(f"Shell_light{k}", join(*[ell((math.cos(a) * 0.86, math.sin(a) * 0.86, 0.17), (0.075, 0.075, 0.055), 8, 6) for a in np.arange(k, 14, 2) * TAU / 14]).xf(A), col, "n")
    f.add("Shell_dome", lathe([(0.47, 0.30), (0.455, 0.42), (0.38, 0.56), (0.26, 0.66), (0.12, 0.71), (0.001, 0.725)], 24, A, 70), lime, "t60")
    # with a baby Martian at the wheel
    f.add("Shell_baby", join(ell((0, 0.02, 0.44), (0.19, 0.17, 0.17), 12, 8), both(line([(0.13, 0.08, 0.34), (0.26, 0.10, 0.44), (0.30, 0.10, 0.55)], 0.032))).xf(A), red)
    f.add("Shell_babyeye", both(ell((0.075, 0.165, 0.49), (0.062, 0.05, 0.068), 9, 6)).xf(A), WHITE)
    f.add("Pupil", both(ell((0.075, 0.212, 0.49), (0.028, 0.016, 0.032), 7, 5)).xf(A), INK)
    stalk(f, "Shell_mast", [(0, 0, 0.71), (0, 0, 0.82), (0, 0, 0.92)], 0.022, metal, 0.055, (255, 60, 200), n=3)

    # eyes on springs, one of them a bit too springy
    for s, tip, turns in ((1, V(0.40, 0.90, 1.16), 6.0), (-1, V(-0.44, 1.00, 0.84), 4.0)):
        base = V(0.24 * s, 0.60, 0.17)
        f.add("Antenna_spring", coil(base, tip - unit(tip - base) * 0.10, 0.10, turns, 0.026, 5, 8), (216, 222, 238))
        f.add("Head", ell(base, (0.13, 0.12, 0.08), 9, 6), red)
        eyes(f, V(abs(tip[0]), *tip[1:]), (0.06, 1, 0.08), 0.27 if s > 0 else 0.235, iris=lime, glow=True, lid=0.22 if s > 0 else 0.05, tilt=6, lid_rgb=red, look=(0.02 * s, -0.02), pupil=24, sides=(s,), bulge=0.9)
    # a grin with a gap in it
    pts = [onball(b, x, -0.10 + 0.55 * x * x) for x in np.linspace(-0.34, 0.34, 11)]
    f.add("Mouth", tube(np.array(pts), np.array([0.035] + [0.062] * 9 + [0.035]), 8, side=(0, 1, 0), flatten=1.15).xf(M), (110, 12, 34))
    f.add("Teeth", join(*[rbox((0.10, 0.05, 0.075), 0.016, T(*(onball(b, x, -0.060 + 0.55 * x * x) + V(0, 0.050, 0)))) for x in (-0.13, 0.13, 0.245)]).xf(M), WHITE)
    # legs and grabbers
    for s in (1, -1):
        for k in range(3):
            sw, y0 = [0.42, -0.06, -0.55][k], [0.26, 0.04, -0.18][k]
            hip = V(0.50 * s, y0, -0.08)
            d = unit(V(s, sw, 0))
            knee, foot = hip + d * 0.50 + V(0, 0, 0.10), hip + d * 0.78 + V(0, 0, -0.66)
            limb(f, f"Leg{k + 1 + (0 if s > 0 else 3)}", [hip, knee, foot], [0.10, 0.085, 0.015], [red, deep], seg=8, per=3)
        k = 1.22 if s < 0 else 1.0
        sh, el, w = V(0.50 * s, 0.34, -0.04), V(1.10 * s, 0.50, -0.20), V(1.28 * s, 0.72, -0.02)
        f.add("Claw", join(tube(curve([sh, el, w], 7), np.linspace(0.095, 0.085, 7), 8), ell(el, 0.115, 9, 7)), red)
        palm, tips, bumps = pincer(T(*w) @ R("z", 6 * s) @ R("x", 48) @ R("y", 24 * s), 0.86 * k)
        f.add("Claw", palm, red), f.add("Claw", tips, pale), f.add("Claw", bumps, WHITE)


# ------------------------------------------------------------------------------- Rare
@fish("UFO Flounder", "Rare", cam=-42, tilt=20, lod=0.86)
def ufo(f):
    chrome, dark, skin, spot = (176, 204, 226), (96, 70, 168), (255, 132, 66), (255, 214, 90)
    lime, mg, cy = (130, 255, 30), (255, 50, 180), (0, 220, 255)
    E = S(0.96, 1.06, 1)
    f.add("Head_hull", lathe([(1.0, 0.02), (0.98, 0.08), (0.80, 0.16), (0.60, 0.25), (0.54, 0.28)], 34, E), chrome)
    f.add("Head_under", lathe([(0.001, -0.30), (0.26, -0.29), (0.34, -0.25), (0.62, -0.17), (0.92, -0.06), (1.0, -0.02)], 34, E), dark)
    f.add("Head_rim", torus(1.0, 0.055, E, 36, 7), (255, 206, 60))
    for k, col in enumerate((lime, mg, cy)):
        f.add(f"Head_light{k}", join(*[ell((math.cos(a) * 0.80, math.sin(a) * 0.80, 0.165), (0.085, 0.085, 0.06), 9, 6) for a in (np.arange(k, 15, 3) + 0.25) * TAU / 15]).xf(E), col, "n")
    # the flounder in the cockpit: both eyes on top, one of them on its way over
    f.add("Head", ell((0, -0.02, 0.26), (0.46, 0.48, 0.22), 20, 10), skin)
    f.add("Head_spots", join(*[ell((0, 0, 0), (q, q, 0.02), 8, 5).xf(frame(V(x, y, 0.26 + 0.22 * math.sqrt(max(0, 1 - (x / 0.46) ** 2 - ((y + 0.02) / 0.48) ** 2))), (x, y, 0.5))) for x, y, q in ((0.28, -0.18, 0.06), (-0.26, -0.22, 0.07), (0.0, -0.34, 0.06), (-0.36, 0.02, 0.05), (0.36, 0.04, 0.045))]), spot)
    eyes(f, (0.17, 0.16, 0.50), (0.20, 0.96, 0.30), 0.225, iris=mg, glow=True, lid=0.18, tilt=0, lid_rgb=skin, look=(-0.05, 0.0), pupil=27, sides=(1,), bulge=0.85)
    eyes(f, (-0.20, 0.10, 0.44), (-0.34, 0.92, 0.26), 0.175, iris=mg, glow=True, lid=0.40, tilt=6, lid_rgb=skin, look=(0.05, 0.0), pupil=27, sides=(1,), bulge=0.85)
    f.add("Head_dome", lathe([(0.55, 0.26), (0.555, 0.40), (0.52, 0.56), (0.42, 0.71), (0.27, 0.80), (0.12, 0.84), (0.001, 0.85)], 28, E, 70), (140, 235, 255), "t80")
    f.add("Head_rim", torus(0.555, 0.045, T(0, 0, 0.27) @ E, 28, 7), (255, 206, 60))
    f.add("Head_shine", tube(np.array([(math.cos(a) * 0.40, math.sin(a) * 0.44, 0.715) for a in np.linspace(rad(150), rad(205), 7)]), 0.026, 6), WHITE)
    stalk(f, "Antenna", [(0, 0, 0.83), (0, 0, 0.98), (0, 0, 1.12)], 0.024, chrome, 0.07, lime, n=3)
    # big crooked lips on the bow
    a = np.linspace(0, TAU, 17)
    L = T(0.07, 1.07, -0.04) @ R("y", 9)
    f.add("Lips", tube(np.stack([np.cos(a) * 0.24, 0.02 - 0.05 * np.cos(a) ** 2, np.sin(a) * 0.085 + 0.045 * np.cos(2 * a)], 1), 0.066, 8, cap=False).xf(L), (255, 90, 130))
    f.add("Mouth", ell((0, 0.0, 0.0), (0.21, 0.05, 0.09), 12, 6).xf(L), (110, 16, 60))
    f.add("Teeth", rbox((0.10, 0.05, 0.09), 0.02, L @ T(-0.07, 0.045, 0.045)), WHITE)
    # the frill of a flounder all round the saucer
    for s, tag in ((1, "R"), (-1, "L")):
        ang = np.linspace(58, -70, 13)
        rays, ln = [], [0.12, 0.22, 0.28, 0.32, 0.36, 0.38, 0.38, 0.37, 0.35, 0.32, 0.28, 0.22, 0.14]
        for a_, l_ in zip(ang, ln):
            d = V(math.cos(rad(a_)) * 0.96, math.sin(rad(a_)) * 1.06, 0)
            d2 = unit(V(math.cos(rad(a_ - 16)), math.sin(rad(a_ - 16)), 0.10))
            rays.append((d * 0.97, d + d2 * l_, d + d2 * l_ * 0.5 + V(0, 0, 0.03)))
        g = fin(rays, V(0, 0, 1), th=0.04, notch=0.86, split=0.70)
        for q, col in ((g[0], skin), (g[1], spot)):
            f.add(f"Fin_frill_{tag}", q if s > 0 else q.mirror(), col)
    f.add("Spine1_0", tube(np.array([(0, -0.98, 0.0), (0, -1.14, 0.01), (0, -1.30, 0.02)]), [0.20, 0.14, 0.10], 10).xf(S(1, 1, 0.8)), skin)
    g = fan((0, -1.26, 0.02), V(0, -1, 0), V(0, 0, 1), np.linspace(-58, 58, 7), [0.44, 0.54, 0.52, 0.46, 0.52, 0.54, 0.44], width=0.14, notch=0.9, th=0.04, split=0.70)
    f.add("Spine1_1", g[0], skin), f.add("Spine1_1_tip", g[1], spot)
    # tractor beam
    f.add("Head_engine", torus(0.37, 0.05, T(0, 0, -0.26) @ E, 26, 7), lime, "n")
    f.add("Head_beam", lathe([(0.72, -0.92), (0.34, -0.27)], 26, E), lime, "t70")
    f.add("Head_beamcore", lathe([(0.40, -0.92), (0.17, -0.28)], 20, E), (190, 255, 60), "t60")


@fish("Laser Swordfish", "Rare", cam=-54, tilt=14, lod=0.92)
def laser(f):
    pearl, graph, hot, chrome, gold = (238, 242, 252), (62, 64, 96), (255, 24, 110), (170, 180, 204), (255, 200, 60)
    b = Body([(0, 1.02, 0.0), (0, 0.4, 0.02), (0, -0.4, 0.03), (0, -1.30, 0.06)], [(0, 0.16, 0.17, 0.16), (0.10, 0.31, 0.34, 0.30), (0.32, 0.42, 0.50, 0.44), (0.62, 0.25, 0.33, 0.29), (0.88, 0.10, 0.13, 0.12), (1, 0.07, 0.09, 0.09)], nose=0.07)
    cuts = [0, 0.44, 0.58, 0.72, 0.86, 1.0]
    body(f, b, cuts, pearl, graph, first="Head", rings=4, nb=12, nl=7, low=196, poke=0.0, rings0=11)
    # the hilt and the blade of light
    H = T(0, 0.96, 0.0) @ AHEAD
    f.add("Sword_hilt", join(lathe([(0.150, -0.08), (0.165, 0.0), (0.165, 0.06), (0.125, 0.09), (0.125, 0.22), (0.150, 0.25), (0.150, 0.32), (0.10, 0.34), (0.001, 0.345)], 16, H), *[torus(0.128, 0.016, H @ T(0, 0, z), 16, 5) for z in (0.13, 0.18)]), chrome)
    f.add("Sword_guard", both(horn([(0.10, 1.20, 0.0), (0.26, 1.24, 0.0), (0.31, 1.44, 0.0)], 0.055, 6, 6)), gold)
    q = S(0.42, 1, 1)
    f.add("Sword_core", crystal((0, 1.29, 0), (0, 2.46, 0), 0.115, 6, 0.86).xf(q), hot, "n")
    f.add("Sword_halo", crystal((0, 1.29, 0), (0, 2.62, 0), 0.205, 8, 0.86).xf(q), (255, 70, 160), "t62")
    f.add("Sword_core", both(crystal((0.31, 1.42, 0), (0.33, 1.72, 0), 0.028, 5, 0.6)), hot, "n")
    # face: calm, sure of itself
    eyes(f, b.pt(0.185, 20, 0.90), (0.84, 0.52, 0.18), 0.225, iris=hot, glow=True, lid=0.40, tilt=17, lid_rgb=pearl, look=(0.12, 0.0), pupil=26)
    f.add("Mouth", both(tube(np.array([b.pt(t, d, 1.01) for t, d in ((0.055, 206), (0.09, 200), (0.13, 193), (0.165, 183))]), 0.018, 5)), (30, 30, 52))
    # chrome gills with light behind them
    for k in range(3):
        t = 0.292 + 0.042 * k
        f.add("Head_gill", both(tube(np.array([b.pt(t + 0.016 * math.sin((d + 34) / 84 * math.pi), d, 1.012) for d in np.linspace(-34, 50, 8)]), 0.026, 6)), chrome)
        f.add("Head_gillglow", both(tube(np.array([b.pt(t + 0.019 + 0.016 * math.sin((d + 28) / 72 * math.pi), d, 1.004) for d in np.linspace(-28, 44, 7)]), 0.017, 5)), hot, "n")
    # one line of light from gill to tail
    for k in range(1, 5):
        c0, c1 = cuts[k] + 0.012, cuts[k + 1] - 0.012
        f.add(f"{b.names[k]}_glow", both(tube(np.array([b.pt(t, -4, 1.01) for t in np.linspace(c0, c1, 4)]), 0.020, 5)), hot, "n")
    # the sail: a hologram held up by chrome ribs
    top = [(0.22, 0.42, 0.10), (0.27, 0.86, 0.30), (0.34, 1.02, 0.44), (0.42, 0.94, 0.52), (0.50, 0.74, 0.54), (0.58, 0.50, 0.50), (0.66, 0.26, 0.42)]
    rays = [(b.pt(t, 90, 0.92), b.pt(t, 90, 0.92) + V(0, -h * lean, h)) for t, h, lean in top]
    f.add("Fin_dorsal", fin([(p, q_) for p, q_ in rays], V(1, 0, 0), th=0.024, notch=0.84), (255, 60, 150), "t40")
    f.add("Fin_dorsal_rib", join(*[tube(np.array([p, (p + q_) / 2, q_]), [0.030, 0.024, 0.012], 5) for p, q_ in rays]), chrome)
    f.add("Fin_dorsal_tip", join(*[ell(q_, 0.036, 7, 5) for _, q_ in rays[:-1]]), hot, "n")
    # wings, belly fin, moon of a tail
    for s, tag in ((1, "R"), (-1, "L")):
        g = fan(b.pt(0.36, -30, 0.9), unit(V(0.80, -0.55, -0.24)), unit(V(-0.3, -0.95, 0)), np.linspace(-10, 44, 5), [0.86, 0.72, 0.54, 0.40, 0.28], width=0.30, notch=0.94, th=0.05, web=0.7, split=0.74)
        for q_, col, mt in ((g[0], graph, ""), (g[1], hot, "n")):
            f.add(f"Fin_pectoral_{tag}", q_ if s > 0 else q_.mirror(), col, mt)
    ridge(f, b, cuts, hump((0.58, 0.0), (0.66, 0.24), (0.80, 0.06)), graph, per=4, lean=0.9, t0=0.59, t1=0.71, deg=270, notch=0.92, th=0.04)
    a_ = np.linspace(-1.25, 1.25, 11)
    rays = [((0, -1.22, 0.06 + 0.07 * math.sin(x)), (0, -1.30 - 0.62 * abs(math.sin(x)) ** 1.4, 0.06 + 0.86 * math.sin(x)), (0, -1.26 - 0.06 * abs(math.sin(x)), 0.06 + 0.46 * math.sin(x))) for x in a_]
    g = fin(rays, V(1, 0, 0), th=0.05, notch=0.97, web=0.8, split=0.74)
    f.add("Spine1_3_fin", g[0], graph), f.add("Spine1_3_tip", g[1], hot, "n")


@fish("Blorp", "Rare", cam=-30, tilt=8, lod=0.86)
def blorp(f):
    c1, c2, c3, lime, dk = (214, 66, 250), (255, 176, 240), (70, 255, 200), (150, 255, 40), (84, 14, 110)
    b = Ball((0.88, 0.76, 0.78), 2.35)
    zu = lambda x: -0.10 + 0.30 * np.abs(x / 0.66) ** 2.2
    zl = lambda x: -0.58 + 0.78 * np.abs(x / 0.66) ** 2.6
    W = 0.645
    g = b.geo(34, 22)
    hole = lambda x, y, z: np.where(y > 0, np.minimum(np.minimum(zu(x) - z, z - zl(x)), W - np.abs(x)), -1.0)
    _, skin = cut_geo(g, hole)
    top, low = cut_geo(skin, lambda x, y, z: z + 0.30 + 0.05 * np.sin(x * 9) - 0.10 * (y > 0) * 0)
    f.add("Head", top, c1), f.add("Head_belly", low, c2)
    # the smile: a real hole with a throat, a full row of teeth and a green tongue
    us, vs = np.linspace(-0.985, 0.985, 19), np.linspace(0, 1, 6)
    G = np.array([[onball(b, u * W, zl(u * W) + (zu(u * W) - zl(u * W)) * v) - V(0, 0.34 * math.sin(math.pi * v) ** 0.6 * (1 - u ** 4), 0) for v in vs] for u in us]).reshape(-1, 3)
    fs = grid_faces(19, 6, False)
    n = smooth(G, fs)
    f.add("Mouth", Geo(G, n if n[:, 1].sum() > 0 else -n, fs), dk)
    lip = [onball(b, u * W, zu(u * W), 1.0) for u in np.linspace(-1, 1, 19)] + [onball(b, u * W, zl(u * W), 1.0) for u in np.linspace(0.94, -0.94, 18)]
    f.add("Lips", tube(np.array(lip + lip[:1]), 0.048, 7, cap=False), (170, 30, 214))
    tt = []
    for i, x in enumerate((-0.44, -0.30, -0.155, 0.0, 0.155, 0.30, 0.44)):
        p, h = onball(b, x, zu(x) - 0.055), (0.13, 0.16, 0.18, 0.18, 0.18, 0.16, 0.13)[i]
        tt.append(rbox((0.128, 0.07, h), 0.028, T(*(p + V(0, -0.035, -h * 0.28))) @ R("z", -x * 62)))
    for x in (-0.24, 0.20):
        tt.append(rbox((0.12, 0.07, 0.13), 0.028, T(*(onball(b, x, zl(x) + 0.07) + V(0, -0.04, 0))) @ R("z", -x * 62)))
    f.add("Teeth", join(*tt), WHITE)
    f.add("Mouth_tongue", join(ell((0.02, 0.50, -0.44), (0.26, 0.26, 0.075), 14, 7), ell((0.05, 0.735, -0.50), (0.15, 0.08, 0.15), 12, 8)), lime)
    # two eyes that never agreed on a size
    for s, tip, sz, lid in ((1, V(0.40, 0.42, 0.92), 0.27, 0.06), (-1, V(-0.38, 0.48, 0.70), 0.20, 0.24)):
        f.add("Head", tube(np.array([V(0.32 * s, 0.24, 0.50), V(0.36 * s, 0.32, tip[2] - 0.16), tip - V(0, 0.06, 0.04)]), [0.17, 0.12, 0.13], 11), c1)
        eyes(f, V(abs(tip[0]), *tip[1:]), (0.12, 1, 0.06), sz, iris=c3, glow=True, lid=lid, tilt=-6, lid_rgb=c1, look=(-0.06, -0.03), pupil=29, sides=(s,), bulge=0.88)
    stalk(f, "Antenna", [(0, 0.10, 0.74), (0.02, 0.02, 1.02), (-0.10, 0.02, 1.22), (-0.24, 0.16, 1.20)], 0.050, c1, 0.105, lime, n=9)
    f.add("Head_spots", join(*[b.spot(d, q, seg=11, rings=1) for d, q in (((0.9, -0.15, 0.35), 0.17), ((0.8, -0.6, 0.0), 0.12), ((0.7, -0.4, 0.75), 0.11), ((-0.9, 0.0, 0.30), 0.15), ((-0.85, -0.5, 0.2), 0.18), ((-0.6, -0.4, 0.75), 0.13), ((0.15, -0.8, 0.6), 0.17), ((-0.25, -0.9, 0.05), 0.12), ((0.1, -0.25, 0.95), 0.12), ((0.95, 0.22, 0.05), 0.09), ((0.35, -0.95, 0.05), 0.09), ((-0.95, 0.30, 0.0), 0.08))]), c3)
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.095, 0.065, 0.02), 9, 5).xf(frame(onball(b, 0.70, 0.02, 1.0), b.nrm(onball(b, 0.70, 0.02))))), (255, 120, 170))
    # four stumpy legs with toes
    for s in (1, -1):
        for k, y in enumerate((0.36, -0.36)):
            hip, foot = V(0.46 * s, y, -0.46), V(0.54 * s, y * 1.08, -0.98)
            mid = (hip + foot) / 2
            nm = f"Leg{k + 1 + (0 if s > 0 else 2)}"
            f.add(nm + "_0", tube(np.array([hip, (hip + mid) / 2, mid]), [0.26, 0.235, 0.21], 12), c1)
            f.add(nm + "_1", join(tube(np.array([mid, (mid + foot) / 2, foot]), [0.205, 0.20, 0.215], 12), ell(foot + V(0, 0.05, 0), (0.23, 0.25, 0.10), 12, 6)), c1)
            f.add(nm + "_1_toes", join(*[ell(foot + V(x, 0.235 - abs(x) * 0.35, -0.01), (0.078, 0.085, 0.085), 8, 6) for x in (-0.15, 0, 0.15)]), c2)
    f.add("Tail1_0", tube(curve([(0, -0.66, -0.10), (0, -0.88, -0.10), (0, -1.02, 0.06)], 6), np.linspace(0.13, 0.085, 6), 9), c1)
    f.add("Tail1_1", join(tube(curve([(0, -1.00, 0.04), (0, -1.06, 0.20), (0, -0.98, 0.34)], 5), np.linspace(0.085, 0.05, 5), 9), ell((0, -0.97, 0.38), 0.10, 9, 7)), c3)


# ------------------------------------------------------------------------------- Epic
@fish("Tiny Planet Puffer", "Epic", cam=-36, tilt=16, lod=0.72)
def tiny_planet(f):
    sea, deep, land, sand, forest, snow = (24, 128, 244), (90, 200, 255), (96, 214, 62), (255, 224, 130), (28, 142, 62), (250, 252, 255)
    R0 = 0.80
    b = Ball((R0, R0, R0), 2.0)
    # continents: raised out of the sea, with a beach where they meet it; the face looks out over open water
    lobes = [((0.15, 0.10, 1.0), 0.50), ((-0.45, 0.15, 0.85), 0.34), ((0.62, -0.05, 0.62), 0.33), ((1.0, -0.35, 0.05), 0.40), ((0.85, -0.10, -0.55), 0.25), ((-0.95, -0.15, 0.12), 0.38), ((-0.75, -0.45, -0.50), 0.36),
             ((0.1, -1.0, 0.25), 0.46), ((0.45, -0.80, -0.55), 0.28), ((0.0, 0.62, -0.88), 0.30), ((-0.35, 0.35, -0.90), 0.22)]
    dirs = [(unit(V(*d)), w) for d, w in lobes]

    def height(p):
        p = p / np.linalg.norm(p, axis=1, keepdims=True)
        h = np.full(len(p), -1.0)
        for d, w in dirs:
            h = np.maximum(h, 1 - np.arccos(np.clip(p @ d, -1, 1)) / w)
        return h + 0.10 * np.sin(p[:, 0] * 9 + 1) * np.sin(p[:, 1] * 8) + 0.07 * np.sin(p[:, 2] * 13 + p[:, 0] * 5)
    g = ell((0, 0, 0), 1, 44, 30)
    h = height(g.v)
    up = np.clip((h + 0.02) / 0.10, 0, 1)
    v = g.v * (R0 * (1 + 0.050 * up * up * (3 - 2 * up)))[:, None]
    g = Geo(v, smooth(v, g.f, v * 0), g.f)
    dry, wet = cut_geo(g, lambda x, y, z: height(np.stack([x, y, z], 1)) - 0.0)
    shore, inland = None, None
    inland, shore = cut_geo(dry, lambda x, y, z: height(np.stack([x, y, z], 1)) - 0.10)
    f.add("Head", wet, sea), f.add("Head_beach", shore, sand), f.add("Head_land", inland, land)

    def ground(d, k=1.045):
        return unit(V(*d)) * R0 * k
    r = random.Random(4)
    rock, caps, pine, trunk, bush = [], [], [], [], []
    for d, h_, w in (((0.10, -0.05, 1.0), 0.40, 0.17), ((0.30, -0.14, 0.98), 0.27, 0.14), ((-0.10, -0.24, 0.98), 0.25, 0.13), ((1.0, -0.42, 0.12), 0.25, 0.13), ((0.98, -0.22, -0.02), 0.17, 0.10), ((-0.95, -0.28, 0.20), 0.24, 0.13), ((0.12, -1.0, 0.36), 0.24, 0.13)):
        d = unit(V(*d))
        p = ground(d, 1.03)
        rock.append(cone(p, p + d * h_, w, 7, sharp=True)), caps.append(cone(p + d * h_ * 0.60, p + d * (h_ * 1.02), w * 0.42, 7, sharp=True))
    for d in ((0.42, 0.16, 0.92), (0.24, 0.30, 0.95), (-0.42, 0.10, 0.92), (-0.60, 0.22, 0.80), (0.75, 0.02, 0.62), (0.62, -0.25, 0.72), (0.98, -0.52, -0.05), (-0.92, -0.02, 0.28), (-0.98, -0.12, -0.10), (0.32, -0.95, 0.10)):
        d = unit(V(*d))
        p = ground(d)
        k = r.uniform(0.85, 1.2)
        trunk.append(cone(p, p + d * 0.16 * k, 0.026, 5, sharp=True))
        if r.random() < 0.6:
            pine += [cone(p + d * 0.05 * k, p + d * 0.20 * k, 0.088 * k, 6, sharp=True), cone(p + d * 0.13 * k, p + d * 0.29 * k, 0.064 * k, 6, sharp=True)]
        else:
            bush.append(ell(p + d * 0.13 * k, 0.082 * k, 7, 5))
    f.add("Head_rock", join(*rock), (150, 122, 104)), f.add("Head_snow", join(*caps, b.spot((0.05, -0.1, -1), 0.40, grow=1.012, seg=14, ragged=0.2, rng=r)), snow)
    f.add("Head_trees", join(*pine, *bush), forest), f.add("Head_wood", join(*trunk), (134, 84, 46))
    # somebody has already landed
    d = unit(V(-0.22, 0.34, 0.92))
    M = frame(ground(d), d, (0, 1, 0)) @ S(0.92)
    f.add("Head_rocket", lathe([(0.05, 0.05), (0.085, 0.12), (0.092, 0.22), (0.07, 0.33)], 11, M), snow)
    f.add("Head_rocketred", join(lathe([(0.074, 0.32), (0.04, 0.42), (0.001, 0.47)], 11, M), *[slab([(0.05, 0.18), (0.16, 0.0), (0.16, -0.02), (0.05, 0.06)], 0.025, M @ R("z", a) @ R("x", 90)) for a in (0, 120, 240)]), (255, 62, 62))
    f.add("Head_light", join(ell((0, 0.088, 0.23), (0.036, 0.022, 0.036), 8, 5).xf(M), ell((0, -0.088, 0.23), (0.036, 0.022, 0.036), 8, 5).xf(M)), (90, 240, 255), "n")
    # weather
    cl = []
    for d, k, tw in (((0.80, 0.42, 0.42), 1.0, 20), ((-0.72, 0.52, 0.46), 0.85, -10), ((0.78, 0.10, -0.62), 0.9, 0), ((-0.75, 0.40, -0.50), 0.8, 10), ((0.55, -0.80, 0.32), 1.0, 0), ((-0.6, -0.78, 0.1), 0.95, 0)):
        M = frame(unit(V(*d)) * R0 * 1.20, d) @ R("z", tw) @ S(k)
        cl += [ell(c, q, 8, 5).xf(M) for c, q in (((0, 0, 0), (0.13, 0.09, 0.06)), ((0.12, -0.01, -0.01), (0.09, 0.07, 0.045)), ((-0.12, -0.015, -0.01), (0.085, 0.06, 0.045)))]
    f.add("Head_cloud", join(*cl), WHITE)
    # face
    eyes(f, b.one((0.44, 0.86, 0.10), 0.98), (0.44, 0.89, 0.06), 0.235, iris=(60, 220, 120), lid=0.06, tilt=-8, lid_rgb=deep, look=(0.03, 0.03), pupil=33)
    sm = [onball(b, x, -0.24 + 1.6 * x * x, 1.012) for x in np.linspace(-0.17, 0.17, 9)]
    f.add("Mouth", line(sm, 0.026, 6), (10, 50, 130))
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.085, 0.055, 0.016), 9, 5).xf(frame(onball(b, 0.50, -0.20), onball(b, 0.50, -0.20)))), (255, 140, 190))
    # its moon, asleep, on a thread of light
    M = R("y", 24) @ R("x", -6)
    a = np.radians(np.linspace(196, 352, 21))
    f.add("Head_orbit", tube(np.stack([np.cos(a) * 1.22, np.sin(a) * 1.22, a * 0], 1), np.linspace(0.028, 0.004, 21), 5).xf(M), (255, 200, 50), "n")
    c = (M @ V(1.22 * math.cos(rad(194)), 1.22 * math.sin(rad(194)), 0, 1))[:3]
    f.add("Head_moon", ell(c, 0.20, 14, 10), (226, 224, 238))
    L = Ball((0.20, 0.20, 0.20), 2.0)
    f.add("Head_crater", join(*[L.spot(d_, q, grow=1.03, seg=8, rings=1) for d_, q in (((-0.7, 0.3, 0.65), 0.34), ((-0.2, 0.0, 1.0), 0.24), ((-0.95, -0.2, 0.1), 0.26), ((0.4, 0.3, 0.8), 0.20))]).xf(T(*c)), (178, 174, 204))
    look = unit(V(-0.50, 0.86, 0.10))
    A = frame(c, look)
    f.add("Head_moonface", join(*[tube(np.array([(x + 0.045 * math.cos(q), 0.035 - 0.028 * math.sin(q), 0.197) for q in np.linspace(0, math.pi, 6)]), 0.013, 5).xf(A) for x in (0.075, -0.075)], ell((0, -0.055, 0.19), (0.022, 0.026, 0.014), 7, 5).xf(A)), (90, 84, 130))
    fb.puff_fins(f, b, (0, 200, 190), 0.92, stem_rgb=sea, tips=(255, 224, 130))


@fish("Robo Shark", "Epic", cam=-50, tilt=13, lod=0.86)
def robo(f):
    chrome, dark, steel, red, cy, gold = (208, 218, 236), (54, 58, 80), (120, 130, 158), (240, 50, 56), (0, 226, 255), (255, 196, 50)
    b = Body([(0, 0.62, 0.06), (0, 0.1, 0.06), (0, -0.7, 0.05), (0, -1.55, 0.12)], [(0, 0.44, 0.44, 0.40), (0.25, 0.47, 0.50, 0.44), (0.5, 0.37, 0.42, 0.36), (0.75, 0.22, 0.26, 0.23), (1, 0.09, 0.12, 0.11)], square=0.86)
    cuts = [0, 0.22, 0.42, 0.61, 0.80, 1.0]
    body(f, b, cuts, lambda k: chrome if k % 2 == 0 else mix(chrome, steel, 0.45), dark, armor=0.075, nb=12, nl=6, low=212, rings=3)
    for k in range(1, 5):
        band(f, b, cuts, cuts[k] + 0.004, cuts[k] + 0.030, cy, grow=0.985, seg=18, tag="seam", mat="n", n=1)
    ST = [(-0.40, 0.0, 0.42, 0.34, 0.43), (0.0, 0.04, 0.46, 0.24, 0.48), (0.34, 0.06, 0.40, 0.15, 0.45), (0.70, 0.05, 0.27, 0.12, 0.34), (1.00, 0.02, 0.15, 0.10, 0.20), (1.14, 0.0, 0.05, 0.05, 0.08)]
    m = T(0, 0.66, 0.05)
    j = snapper(f, m, chrome, dark, ST, [(-0.26, 0, 0.05, 0.22, 0.36), (0.10, 0, 0.04, 0.24, 0.42), (0.45, 0.0, 0.03, 0.17, 0.36), (0.74, 0.0, 0.03, 0.11, 0.23), (0.84, 0.0, 0.015, 0.03, 0.08)], gape=19, hinge=(0.0, -0.17), mouth=(255, 60, 30), mouth_mat="n", hole=(0.34, -0.17, 0.31, 0.44, 0.10), jaw_rgb=steel, square=0.80)
    st = np.array(ST)

    def skin(y, deg, k=1.0):
        cz, hu, hd, w = [np.interp(y, st[:, 0], st[:, c]) for c in (1, 2, 3, 4)]
        ca, sa = math.cos(rad(deg)), math.sin(rad(deg))
        ca, sa = math.copysign(abs(ca) ** 0.8, ca), math.copysign(abs(sa) ** 0.8, sa)
        return V(ca * w * k, y, cz + sa * (hu if sa > 0 else hd) * k)
    # a wrap-round screen for a face
    vs = [(y, *[float(np.interp(y, st[:, 0], st[:, c])) * q for c, q in ((1, 1), (2, 1.09), (3, 1.09), (4, 1.09))]) for y in (0.03, 0.18, 0.32, 0.46, 0.62)]
    vis, _ = loft([(vs[0][0] - 0.03, *[x * 0.9 for x in vs[0][1:]])] + vs + [(vs[-1][0] + 0.03, *[x * 0.9 for x in vs[-1][1:]])], 9, 22, 0.80, low=(186, 354))
    f.add("Eye_screen", vis.xf(m), (14, 16, 34))
    # pixel eyes: cross, but not very
    art = ["....##", "..####", "######", "#oo###", ".oo##."]
    for key, piece, col, mt in (("#", "Eye_pixels", cy, "n"), ("o", "Eye_pupil", (255, 255, 255), "n")):
        px = []
        for ry, row in enumerate(art):
            for rx, c in enumerate(row):
                if c == key:
                    y, z = 0.530 - rx * 0.069, 0.345 - ry * 0.062
                    # straight rows: the angle at which the visor is this high
                    dg = min(np.linspace(-10, 80, 91), key=lambda d: abs(skin(y, d, 1.10)[2] - z))
                    p = skin(y, dg, 1.10)
                    n = unit(np.cross(skin(y + 0.03, dg, 1.1) - skin(y - 0.03, dg, 1.1), skin(y, dg + 4, 1.1) - skin(y, dg - 4, 1.1)))
                    n = n if n[0] > 0 else -n
                    px.append(pane(0.060, 0.056, 0.022, frame(p - n * 0.004, n)))
        f.add(piece, both(join(*px)).xf(m), col, mt)
    # steel teeth, like a saw
    yy = np.linspace(0.26, 0.98, 6)
    wd = lambda y: float(np.interp(y, st[:, 0], st[:, 4]))
    f.add("Teeth", both(join(*[cone((wd(y) * 0.88, y, -0.05), (wd(y) * 0.90, y + 0.02, -0.21), 0.058, 4, sharp=True) for y in yy])).xf(m), WHITE)
    f.add("Teeth", both(join(*[cone((x, y, 0.0), (x * 1.02, y, 0.14), 0.050, 4, sharp=True) for x, y in ((0.33, 0.36), (0.28, 0.51), (0.22, 0.65), (0.10, 0.79))])).xf(j), WHITE)
    # hinge, pistons, bolts, exhaust
    f.add("Head_bolt", both(join(lathe([(0.13, 0), (0.13, 0.05), (0.09, 0.075), (0.001, 0.08)], 12, m @ T(0.42, 0.04, -0.17) @ R("y", 90)), *[ell(skin(y, d, 1.01), 0.030, 7, 5).xf(m) for y, d in ((-0.10, 50), (-0.10, 20), (-0.10, 78), (0.72, 40), (0.88, 40))])), gold)
    f.add("Head_piston", both(tube(np.array([(0.47, 0.12, -0.02), (0.45, 0.24, -0.16), (0.41, 0.34, -0.28)]), [0.036, 0.036, 0.036], 7)).xf(m), WHITE)
    f.add("Head_gill", both(join(*[tube(np.array([skin(-0.02 - 0.075 * k, d, 1.03) for d in (-14, 0, 16, 32)]), 0.022, 5) for k in range(3)])).xf(m), red, "n")
    # a jet pod on each side
    for s in (1, -1):
        A = T(0.52 * s, -0.42, -0.16) @ AHEAD
        f.add("Spine1_1_pod", lathe([(0.10, -0.34), (0.15, -0.26), (0.16, 0.10), (0.10, 0.26), (0.001, 0.30)], 14, A), red)
        f.add("Spine1_1_jet", plume((0, 0, -0.30), (0, 0, -0.86), 0.115, (0, 0, 0), 9, 7, 0.3).xf(A), cy, "n")
    # hard-edged plates for fins, red tips, a beacon and a dish
    side = T(0, 0, 0) @ R("y", 90) @ R("z", 90)  # plate drawing (x = forward, y = up) -> the middle plane
    P = lambda pts, th, m_: slab(pts, th, m_ @ np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]), 0.05)
    f.add("Fin_dorsal", P([(0.16, 0.40), (-0.30, 1.02), (-0.50, 1.05), (-0.44, 0.40)], 0.11, T(0, 0, 0)), steel)
    f.add("Fin_dorsal_tip", P([(-0.18, 0.90), (-0.32, 1.14), (-0.56, 1.18), (-0.51, 0.90)], 0.14, T(0, 0, 0)), red)
    f.add("Head_mast", line([(0, 0.06, 0.48), (0, 0.05, 0.72), (0, 0.04, 0.80)], 0.026), dark)
    f.add("Head_beacon", ell((0, 0.04, 0.86), (0.075, 0.075, 0.085), 10, 7), red, "n")
    pz = lambda M: T(0.40, -0.10, -0.16) @ R("y", 24) @ M
    for col, pts, th, nm in ((steel, [(0.0, 0.24), (0.72, -0.24), (0.78, -0.50), (0.0, -0.30)], 0.10, "Fin_pectoral"), (red, [(0.58, -0.12), (0.84, -0.30), (0.90, -0.60), (0.58, -0.47)], 0.13, "Fin_pectoral")):
        g = slab(pts, th, pz(np.eye(4)), 0.05)
        f.add(nm + "_R", g, col), f.add(nm + "_L", g.mirror(), col)
    f.add("Spine1_4_fin", join(P([(-1.46, 0.10), (-1.80, 0.86), (-2.02, 0.92), (-1.74, 0.12), (-1.62, 0.02)], 0.10, T(0, 0, 0)), P([(-1.46, 0.14), (-1.70, -0.36), (-1.86, -0.40), (-1.70, 0.10), (-1.60, 0.20)], 0.10, T(0, 0, 0))), steel)
    f.add("Spine1_4_tip", P([(-1.72, 0.70), (-1.82, 0.96), (-2.08, 1.02), (-1.95, 0.70)], 0.13, T(0, 0, 0)), red)


# ------------------------------------------------------------------------------- Legendary
@fish("Alien Queen Jelly", "Legendary", view="front", cam=-22, tilt=4, lod=0.66)
def queen(f):
    skin, pale, vio, mg, gold, cy, dk = (112, 240, 196), (206, 255, 236), (112, 36, 214), (255, 50, 190), (255, 204, 60), (0, 226, 255), (34, 8, 66)
    HM = T(0, 0, 0.46) @ S(1.42) @ T(0, 0, -0.50)

    def put(piece, geo, rgb, mat=""):
        f.add(piece, geo.xf(HM), rgb, mat)
    # a tall, swept-back skull that narrows to a small chin
    P = [(0, 0.10, 0.52), (0, 0.07, 0.72), (0, 0.0, 1.05), (0, -0.14, 1.42), (0, -0.36, 1.74), (0, -0.54, 1.90)]
    b = round_end(Body(P, [(0, 0.10, 0.10, 0.10), (0.12, 0.23, 0.20, 0.22), (0.30, 0.38, 0.30, 0.32), (0.52, 0.43, 0.36, 0.36), (0.75, 0.37, 0.32, 0.32), (0.92, 0.29, 0.25, 0.25), (1, 0.24, 0.20, 0.20)], nose=0.10))
    h = Fish("x")
    body(h, b, [0, 1], skin, None, name="Head", rings=11, nb=12, nl=7, poke=0.0)
    for gs in h.parts.values():
        put("Head", join(*gs), skin)
    f.add("Neck", tube(np.array([(0, 0.05, 0.62), (0, 0.0, 0.44), (0, 0, 0.22)]), [0.11, 0.10, 0.15], 11), skin)
    # huge dark eyes with light deep down in them, lashes, a small knowing smile
    e, o = V(0.212, 0.222, 0.99), unit(V(0.50, 0.86, 0.08))
    E = frame(e, o) @ R("z", -28) @ S(0.205, 0.205 * 0.84, 0.115)
    put("Eye", both(dome((0, 0, 1), 1, 100, 20, 6).xf(E)), dk)
    put("Eye_iris", both(dome(unit(V(0.0, -0.34, 1)), 1.018, 29, 16, 2).xf(E)), mg, "n")
    put("Pupil", both(dome(unit(V(0.0, -0.16, 1)), 1.040, 27, 14, 2).xf(E)), dk)
    put("Eye_shine", both(join(dome(unit(V(0.34, 0.44, 1)), 1.055, 14, 10, 2), dome(unit(V(-0.40, 0.16, 1)), 1.045, 7, 8, 1)).xf(E)), WHITE, "n")
    L = frame(e, o) @ R("z", -28)
    put("Pupil", both(join(*[horn([(-0.196 * math.cos(q), 0.165 * math.sin(q), 0.01), (-0.26 * math.cos(q), 0.23 * math.sin(q), 0.04), (-0.29 * math.cos(q) - 0.05, 0.26 * math.sin(q) + 0.06, 0.03)], 0.022, 4, 5) for q in (0.05, 0.45, 0.85)]).xf(L)), dk)
    put("Lips", tube(np.array([(x, 0.308 - 1.0 * x * x, 0.700 + 2.2 * x * x) for x in np.linspace(-0.085, 0.085, 9)]), np.array([0.008, 0.018, 0.027, 0.027, 0.022, 0.027, 0.027, 0.018, 0.008]), 7), mg)
    # freckles of light up the skull
    put("Head_freckle", join(*[ell((0, 0, 0), (q, q, 0.02), 7, 5).xf(frame(b.pt(t, d, 1.0), b.nrm(t, d))) for t, d, q in ((0.76, 90, 0.055), (0.715, 62, 0.034), (0.715, 118, 0.034), (0.82, 66, 0.030), (0.82, 114, 0.030))]), cy, "n")
    # the crown: a gold band with tall points, one great jewel, and gems that float above it
    t = 0.585
    M = frame(b.c(t), b.back(t), V(0, 1, 0))
    k = S(1.0, 0.86, 1)
    cr, gems = [torus(0.44, 0.048, M @ k, 24, 5), torus(0.43, 0.030, M @ T(0, 0, 0.11) @ k, 20, 5)], []
    for i in range(7):
        a = TAU * i / 7 + math.pi / 2
        u, s = V(math.cos(a), math.sin(a) * 0.86, 0), V(-math.sin(a), math.cos(a) * 0.86, 0)
        hh = 0.64 if i == 0 else 0.48 if i in (1, 6) else 0.38
        cr.append(fin([(u * 0.44 - s * 0.16, u * (0.50 + hh * 0.18) + V(0, 0, hh)), (u * 0.44, u * (0.505 + hh * 0.18) + V(0, 0, hh * 1.02)), (u * 0.44 + s * 0.16, u * (0.50 + hh * 0.18) + V(0, 0, hh))], u, th=0.045, notch=1.0, web=1, vs=2).xf(M))
        gems.append(crystal(u * (0.54 + hh * 0.18) + V(0, 0, hh + 0.04), u * (0.56 + hh * 0.20) + V(0, 0, hh + 0.20), 0.048, 5, 0.5).xf(M))
    put("Crown", join(*cr), gold)
    put("Crown_gems", join(*gems), cy, "n")
    put("Jewel", ell((0, 0.42, 0.07), (0.090, 0.05, 0.11), 12, 7).xf(M), mg, "n")
    # the collar: a fan of petals behind her head
    pt = []
    for a in np.linspace(-24, 204, 11):
        d = unit(V(math.cos(rad(a)), -0.42, math.sin(rad(a))))
        side = unit(np.cross(d, V(0, 1, 0)))
        p = V(0, -0.12, 0.40) + d * 0.10
        ln = 1.12 + 0.20 * math.sin(rad(a))
        pt.append([(p - side * 0.05, p + d * ln * 0.80 - side * 0.15, p + d * ln * 0.45 - side * 0.22), (p, p + d * ln, p + d * ln * 0.5 + V(0, -0.05, 0)), (p + side * 0.05, p + d * ln * 0.80 + side * 0.15, p + d * ln * 0.45 + side * 0.22)])
    ins = [fin(r_, V(0, 1, 0.2), th=0.04, notch=1.0, vs=3, split=0.72) for r_ in pt]
    f.add("Crest_collar", join(*[g[0] for g in ins]), vio)
    f.add("Crest_collartip", join(*[g[1] for g in ins]), mg, "n")
    f.add("Neck_jewels", join(torus(0.175, 0.045, T(0, 0, 0.38) @ R("x", -8), 15, 5), *[ell((math.sin(q) * 0.225, 0.03 + math.cos(q) * 0.215, 0.29), 0.052, 7, 5) for q in (-0.9, -0.45, 0, 0.45, 0.9)]), gold)
    # the gown is a jellyfish: a see-through bell over a glowing heart
    seg = 30
    a = np.arange(seg) / seg * TAU

    def bell(k, fl=0.05, z1=-0.62, nr=7):
        G = []
        for i, u in enumerate(np.linspace(0, 1, nr)):
            r_ = (0.14 + 0.82 * math.sin(u * math.pi / 2) ** 0.85) * k
            w = 1 + fl * u ** 4 * np.cos(a * 10)
            G.append(np.stack([np.cos(a) * r_ * w, np.sin(a) * r_ * w * 0.92, a * 0 + 0.32 + (z1 - 0.32) * u ** 1.5 + 0.045 * u ** 4 * np.cos(a * 10)], 1))
        v = np.concatenate(G)
        fs = grid_faces(nr, seg, True)
        return Geo(v, smooth(v, fs, np.repeat(V(0, 0, -0.5)[None], len(v), 0)), fs)
    f.add("Head_bell", bell(1.0), vio, "t35")
    inn = bell(0.93, nr=5)
    f.add("Head_bellin", Geo(inn.v, -inn.n, inn.f), (170, 50, 226))
    f.add("Head_heart", ell((0, 0, -0.24), (0.44, 0.42, 0.34), 14, 8), mg, "n")
    q = np.linspace(0, TAU, 31)
    f.add("Head_hem", tube(np.stack([np.cos(q) * 0.96 * (1 + 0.05 * np.cos(q * 10)), np.sin(q) * 0.96 * 0.92 * (1 + 0.05 * np.cos(q * 10)), -0.62 + 0.045 * np.cos(q * 10)], 1), 0.045, 5, cap=False), gold)  # (the hem)
    f.add("Head_pearl", join(*[crystal((math.cos(x) * 1.02, math.sin(x) * 0.94, -0.71), (math.cos(x) * 1.02, math.sin(x) * 0.94, -0.53), 0.072, 5, 0.5) for x in np.arange(10) * TAU / 10]), cy, "n")
    # one hand holds the sceptre, the other greets you
    f.add("Head_arm", join(tube(curve([(0.16, 0.05, 0.22), (0.58, 0.24, 0.06), (0.92, 0.52, 0.18), (1.00, 0.62, 0.42)], 8), np.linspace(0.088, 0.055, 8), 8), ell((1.00, 0.63, 0.44), (0.085, 0.08, 0.09), 9, 6)), skin)
    wave = curve([(-0.16, 0.05, 0.22), (-0.60, 0.20, 0.02), (-1.00, 0.38, 0.18), (-1.12, 0.42, 0.56)], 10)
    f.add("Head_arm", join(tube(wave, np.linspace(0.088, 0.055, 10), 8), *[horn([(-1.12, 0.42, 0.53), (-1.12 + x, 0.44, 0.70), (-1.12 + x * 1.6, 0.46, 0.80)], 0.040, 5, 5) for x in (-0.10, 0.0, 0.10)]), skin)
    f.add("Neck_jewels", join(torus(0.088, 0.028, frame(wave[6], wave[7] - wave[5]), 10, 5), line([(1.00, 0.66, -0.36), (1.00, 0.66, 0.50), (1.00, 0.66, 1.10)], 0.034, 7), torus(0.17, 0.030, T(1.00, 0.66, 1.28) @ R("x", 90), 15, 5)), gold)
    f.add("Jewel", star((1.00, 0.66, 1.28), 0.155, (-0.2, 1, 0), points=4, inner=0.42, thick=0.5), mg, "n")
    # a train of light: wide veils that turn from pink to gold and blue, and thin beaded threads
    for i in range(7):
        w = i % 2 == 0
        x = (-0.64, -0.42, -0.22, 0.0, 0.22, 0.42, 0.64)[i]
        y = 0.10 * math.cos(i * 2.2)
        ln = 1.35 - abs(x) * 0.5 if w else 1.05 - abs(x) * 0.4
        path = np.array([(x * (1 + 0.6 * u) + 0.10 * math.sin(u * 5 + i), y - 0.10 * u, -0.50 - ln * u) for u in np.linspace(0, 1, 13)])
        for k_ in range(3):
            s_ = path[k_ * 4:k_ * 4 + 5]
            if w:
                u0 = np.linspace(0, 1, 13)[k_ * 4:k_ * 4 + 5]
                wd = 0.20 * (1 - 0.45 * u0) * (1 + 0.22 * np.sin(u0 * 14 + i))
                v = np.concatenate([np.stack([s_[:, 0] + sx * wd, s_[:, 1] + 0.05 * abs(sx) * 2, s_[:, 2] - (0.10 * (1 - abs(sx)) if k_ == 2 else 0) * (u0 > 0.99)], 1) for sx in (-1, -0.33, 0.33, 1)])
                fs = np.array([t_ for c in range(3) for r_ in range(4) for t_ in ((c * 5 + r_, c * 5 + r_ + 1, c * 5 + r_ + 6), (c * 5 + r_, c * 5 + r_ + 6, c * 5 + r_ + 5))])
                n = np.repeat(V(0, 1, 0)[None], len(v), 0)
                end = (255, 160, 40) if i % 4 == 0 else cy
                f.add(f"Arm{i + 1}_{k_}", join(Geo(v, n, fs), Geo(v - V(0, 0.004, 0), -n, fs)), [mg, mix(mg, end, 0.5), end][k_], ["", "", "n"][k_])
            else:
                f.add(f"Arm{i + 1}_{k_}", join(tube(s_, 0.030, 5), ell(s_[-1], 0.056 if k_ < 2 else 0.08, 8, 6)), gold if k_ == 2 else pale)


@fish("Starship Whale", "Legendary", cam=-50, tilt=15, lod=0.64)
def starship(f):
    blue, belly, hull, trim, dark, win, cy, gold = (40, 120, 214), (214, 238, 255), (236, 240, 248), (255, 110, 36), (58, 62, 90), (255, 206, 50), (0, 220, 255), (190, 198, 216)
    b = Body([(0, 1.60, 0.0), (0, 1.0, 0.04), (0, 0.3, 0.08), (0, -0.5, 0.08), (0, -1.15, 0.12), (0, -1.72, 0.22)],
             [(0, 0.54, 0.44, 0.46), (0.12, 0.66, 0.55, 0.58), (0.28, 0.80, 0.68, 0.70), (0.45, 0.78, 0.68, 0.66), (0.65, 0.54, 0.50, 0.46), (0.85, 0.28, 0.30, 0.27), (1, 0.20, 0.22, 0.20)], square=0.95, nose=0.10)
    cuts = [0, 0.46, 0.60, 0.73, 0.86, 1.0]
    body(f, b, cuts, blue, belly, limb="SpineV1", first="Head", rings=2, nb=13, nl=7, low=198, poke=0.0, rings0=9)
    # throat grooves, a contented smile, a friendly eye
    f.add("Head_groove", join(*[wire(np.array([b.pt(t, d, 1.006) for t in np.linspace(0.06, 0.38, 7)]), 0.016) for d in (232, 256, 284, 308)]), (150, 196, 236))
    sm = [b.pt(t, 180 + 22 - 26 * math.sin(max(0, (t - 0.10)) * 7.5), 1.01) for t in np.linspace(0.19, 0.012, 8)]
    f.add("Mouth", tube(np.array(sm + [V(-p[0], p[1], p[2]) for p in sm[::-1]]), 0.027, 6), (16, 54, 120))
    eyes(f, b.pt(0.195, 10, 0.93), (0.96, 0.27, 0.05), 0.20, iris=cy, glow=True, lid=0.12, tilt=-10, lid_rgb=blue, look=(0.12, 0.02), pupil=32)
    # from the shoulders back it is a ship: hull plates that slide over each other
    for k in range(5):
        t0, t1 = (0.30 if k == 0 else cuts[k] - 0.012), cuts[k + 1] - 0.012
        ang = np.linspace(-6, 186, 16)
        ts = [t0, t0, (t0 + t1) / 2, t1, t1]
        gr = [0.96, 1.050, 1.060, 1.070, 0.96]
        G = np.array([[b.pt(t, a, g if 0 < i < 15 else 0.97) for i, a in enumerate(ang)] for t, g in zip(ts, gr)])
        v = G.reshape(-1, 3)
        g = flat(v, grid_faces(5, 16, False), out=None, centre=b.c((t0 + t1) / 2))
        n = smooth(v, grid_faces(5, 16, False), np.repeat(np.array([b.c(t) for t in ts]), 16, 0))
        nm = "Head" if k == 0 else f"SpineV1_{k - 1}"
        f.add(nm + "_hull", Geo(v, n, grid_faces(5, 16, False)), hull if k % 2 == 0 else (206, 214, 232))
        # a stripe of racing orange and a row of lit cabin windows
        if k:
            f.add(nm + "_trim", both(tube(np.array([b.pt(t, 4, 1.068) for t in np.linspace(t0 + 0.006, t1 - 0.004, 5)]), 0.032, 6)), trim)
        ws = []
        for t in np.arange(t0 + 0.028, t1 - 0.012, 0.037):
            for d in ((25, 42) if k < 3 else (30,)):
                ws.append(pane(0.070, 0.088 if d == 25 else 0.066, 0.020, frame(b.pt(t, d, 1.060), b.nrm(t, d), b.up(t))))
        f.add(nm + "_window", both(join(*ws)), win, "n")
    # the bridge
    B = T(0, 0.52, 0.72)
    f.add("Head_bridge", join(rbox((0.66, 0.86, 0.22), 0.06, B @ T(0, -0.04, 0.02)), rbox((0.50, 0.52, 0.16), 0.05, B @ T(0, -0.06, 0.36)), rbox((0.20, 0.30, 0.16), 0.04, B @ T(0, -0.16, 0.49))), hull)
    f.add("Head_glassband", rbox((0.54, 0.60, 0.145), 0.05, B @ T(0, -0.02, 0.205)), cy, "n")
    f.add("Head_trim", join(rbox((0.60, 0.68, 0.045), 0.02, B @ T(0, -0.04, 0.295))), trim)
    f.add("Head_mast", join(line([(0, 0.30, 1.28), (0, 0.29, 1.62), (0, 0.28, 1.72)], 0.024), line([(-0.15, 0.30, 1.52), (0, 0.30, 1.52), (0.15, 0.30, 1.52)], 0.016), line([(0.0, 0.66, 1.14), (0.0, 0.68, 1.22), (0, 0.70, 1.28)], 0.028)), dark)
    dish = [(0.001, 0.0), (0.09, 0.02), (0.16, 0.07), (0.20, 0.14), (0.185, 0.14), (0.14, 0.085), (0.001, 0.03)]
    f.add("Head_dish", lathe(dish, 14, T(0, 0.70, 1.28) @ R("x", -52) @ R("y", 14)), gold)
    f.add("Head_navlight", join(ell((0, 0.28, 1.75), 0.055, 8, 6), ell((0, 0.88, 1.43), 0.04, 8, 6)), (255, 40, 60), "n")
    # engines: one pod under each shoulder, three nozzles where a tail would do
    for s in (1, -1):
        A = T(0.98 * s, 0.04, 0.16) @ AHEAD
        f.add("Head_pod", lathe([(0.17, -0.46), (0.225, -0.36), (0.24, 0.10), (0.20, 0.30), (0.16, 0.36), (0.13, 0.30), (0.12, 0.20), (0.001, 0.18)], 16, A), hull)
        f.add("Head_trim", join(torus(0.235, 0.028, A @ T(0, 0, -0.18), 16, 5), torus(0.180, 0.034, A @ T(0, 0, 0.345), 16, 5)), trim)
        f.add("Head_mast", rbox((0.28, 0.34, 0.07), 0.02, T(0.76 * s, 0.02, 0.18)), dark)
        f.add("Head_thrust", plume((0, 0, -0.40), (0, 0, -1.02), 0.165, (0, 0, 0), 9, 7, 0.28).xf(A), cy, "n")
    e, bk = b.c(1.0), b.back(0.98)
    N = frame(e, bk, (0, 0, 1))
    f.add("SpineV1_3_engine", join(*[lathe([(0.12, -0.12), (0.155, 0.06), (0.17, 0.20), (0.15, 0.20), (0.10, 0.04)], 13, N @ T(x, y, 0)) for x, y in ((0.0, 0.10), (0.15, -0.12), (-0.15, -0.12))]), dark)
    f.add("SpineV1_3_thrust", join(*[plume((x, y, 0.08), (x * 1.3, y, 0.66 if x == 0 else 0.56), 0.115, (0, 0, 0), 8, 7, 0.28).xf(N) for x, y in ((0.0, 0.10), (0.15, -0.12), (-0.15, -0.12))]), cy, "n")
    # flippers and flukes: whale in front, wing at the tip, with navigation lights
    g = fan(b.pt(0.35, -30, 0.9), unit(V(0.86, -0.42, -0.30)), unit(V(-0.30, -0.95, 0.0)), np.linspace(-12, 54, 5), [1.0, 1.04, 0.90, 0.72, 0.52], width=0.42, bend=(0, 0, -0.10), notch=0.97, th=0.08, web=0.85, split=0.70)
    for s, tag in ((1, "R"), (-1, "L")):
        f.add(f"Fin_pectoral_{tag}", g[0] if s > 0 else g[0].mirror(), blue)
        f.add(f"Fin_pectoral_{tag}", g[1] if s > 0 else g[1].mirror(), trim)
    p = b.c(0.90)
    g = fan(p, unit(V(0.80, -0.52, 0.18)), unit(V(-0.55, -0.80, 0.0)), np.linspace(-20, 40, 5), [0.96, 1.02, 0.84, 0.64, 0.44], width=0.24, notch=0.96, th=0.07, web=0.85, split=0.72)
    f.add("SpineV1_3", both(g[0]), blue), f.add("SpineV1_3_trim", both(g[1]), trim)
    # landing lights under the chin
    f.add("Head_landing", both(join(*[ell((0, 0, 0), (0.075, 0.075, 0.035), 9, 5).xf(frame(b.pt(t, d, 1.0), b.nrm(t, d))) for t, d in ((0.09, 238), (0.20, 238), (0.31, 238))])), (255, 236, 120), "n")


# ------------------------------------------------------------------------------- Mythic
@fish("Galaxy Serpent", "Mythic", cam=-42, tilt=10, lod=0.62)
def galaxy(f):
    night, dusk, gold, mg, cy, glow = (40, 22, 116), (128, 44, 196), (255, 196, 48), (255, 50, 190), (0, 214, 255), (255, 236, 150)
    b = Body([(0, 0.26, 1.42), (0, -0.10, 1.30), (0, -0.30, 0.82), (0, -0.20, 0.28), (0, -0.26, -0.16), (0, -0.70, -0.46), (0, -1.22, -0.36), (0, -1.70, -0.02), (0, -2.18, 0.10), (0, -2.62, -0.12), (0, -2.98, 0.10)],
             [(0, 0.27, 0.29, 0.27), (0.12, 0.31, 0.33, 0.31), (0.32, 0.39, 0.41, 0.39), (0.55, 0.36, 0.37, 0.35), (0.8, 0.20, 0.21, 0.20), (1, 0.05, 0.06, 0.05)])
    cuts = cuts_of(7)
    body(f, b, cuts, lambda k: mix(night, (62, 24, 140), k / 7), gold, nb=12, nl=4, low=234, rings=4)
    r = random.Random(9)
    # the night sky is under its skin: clouds of dusk, then the stars
    paint_at = [(0.20, 30, 0.05, 45), (0.22, 150, 0.05, 45), (0.34, 95, 0.05, 50), (0.49, 25, 0.055, 45), (0.50, 160, 0.055, 45), (0.635, 80, 0.055, 60)]
    fb.paint(f, b, cuts, lambda k: mix(night, (62, 24, 140), k / 7), paint_at, dusk, tag="dusk")
    for k in range(7):
        st = []
        for i in range(14 if k < 5 else 10):
            t = cuts[k] + (cuts[k + 1] - cuts[k]) * r.uniform(0.06, 0.94)
            d = 90 + (-1) ** i * r.uniform(8, 132)
            st.append(speck(b.pt(t, d, 1.0), b.nrm(t, d), r.choice((0.020, 0.026, 0.034, 0.044)) * (1.0 if k < 5 else 0.75), 4))
        for sg in (1, -1) if k < 6 else ():
            t, d = cuts[k] + (cuts[k + 1] - cuts[k]) * (0.36 if sg > 0 else 0.70), 90 + sg * (58 + 34 * (k % 2))
            st.append(star(b.pt(t, d, 1.012), 0.120 - 0.008 * k, b.nrm(t, d), points=4, inner=0.26, thick=0.20))
        f.add(f"Spine1_{k}_star", join(*st), glow, "n")
        # the gold frame of the window
        c0, c1 = cuts[k] + 0.002, cuts[k + 1] - 0.002
        for d in (-55, 235):
            f.add(f"Spine1_{k}_belly", wire([b.pt(t, d, 1.0) for t in np.linspace(c0, c1, 4)], 0.044 if k < 5 else 0.030, 4), gold)
        for t in np.linspace(cuts[k], cuts[k + 1], 4)[:-1] + 0.02:
            if k < 4:
                f.add(f"Spine1_{k}_scute", wire([b.pt(t, d, 1.012) for d in (236, 258, 282, 304)], 0.019), (196, 120, 20))
    ridge(f, b, cuts, hump((0, 0.10), (0.25, 0.22), (0.6, 0.22), (1, 0.12)), gold, per=3, lean=0.9, notch=0.35, th=0.045, tag="belly", t0=0.14, vs=1)
    g = fan(b.c(0.985), b.back(0.98), b.up(0.98), [-58, -30, 0, 30, 58], [0.34, 0.52, 0.66, 0.52, 0.34], width=0.12, notch=0.6, th=0.04, split=0.68)
    f.add("Spine1_6_belly", g[0], gold), f.add("Spine1_6_tip", g[1], mg, "n")
    # the hood: a whole galaxy turning in a golden frame
    HM = T(0, -0.22, 0.98) @ R("x", -78)
    th = np.linspace(0, TAU, 25)[:-1]
    ox = np.cos(th) * 1.10 * (1 - 0.42 * np.maximum(0, -np.sin(th)) ** 1.6)
    oz = np.sin(th) * 0.98 - 0.10
    G = lambda ss, y0: np.concatenate([np.stack([ox * s, oz * s, y0 + 0 * ox + 0.30 * s ** 2.2 * np.abs(np.cos(th))], 1) for s in ss])
    fr = G((0.0, 0.35, 0.70, 1.0), 0.03)
    bk = G((0.0, 0.5, 1.0), -0.03)
    ff = grid_faces(4, 24, True)
    n = smooth(fr, ff)
    n = n if n[:, 2].sum() > 0 else -n
    f.add("Crest_hood", Geo(fr, n, ff).xf(HM), (30, 14, 92))
    fk = grid_faces(3, 24, True)
    n = smooth(bk, fk)
    n = n if n[:, 2].sum() < 0 else -n
    f.add("Crest_hood", Geo(bk, n, fk).xf(HM), (30, 14, 92))
    rim = np.stack([ox, oz, 0.30 * np.abs(np.cos(th))], 1)
    f.add("Horns", wire(np.vstack([rim, rim[:1]]), 0.066, 4).xf(HM), gold)
    f.add("Horns", join(*[cone(V(*rim[i]) * 1.0, V(rim[i][0] * 1.20, rim[i][1] * 1.20 + 0.03, rim[i][2] - 0.04), 0.085, 6) for i in (0, 2, 4, 8, 10, 12)]).xf(HM), gold)
    lift = lambda p: 0.045 + 0.30 * np.hypot(p[:, 0] / 1.10, p[:, 1] / 0.98) ** 2.2 * np.abs(p[:, 0]) / np.maximum(np.hypot(p[:, 0], p[:, 1]), 1e-6)

    def lay(g):
        v = g.v.copy()
        v[:, 2] += lift(v)
        return Geo(v, g.n, g.f).xf(HM)
    s1 = swirl(0.92, 2, 0.66, 0.20, 0.17, 12, 5, 0.30, phase=0.5).xf(S(1.06, 0.88, 1))
    s2 = swirl(0.90, 2, 0.60, 0.26, 0.11, 11, 5, 0.30, phase=0.5 + math.pi / 2).xf(S(1.06, 0.88, 1))
    f.add("Crest_swirl", lay(s1), mg, "n"), f.add("Crest_swirl", lay(s2), cy, "n")
    st = []
    for i in range(33):
        a, q = r.uniform(0, TAU), math.sqrt(r.uniform(0.10, 0.86))
        p = np.array([[math.cos(a) * q * 1.02 * (1 - 0.42 * max(0, -math.sin(a)) ** 1.6), math.sin(a) * q * 0.92 - 0.08, 0.0]])
        st.append(speck(V(p[0][0], p[0][1], lift(p)[0] - 0.012), (0, 0, 1), r.choice((0.022, 0.028, 0.044)), 4))
    f.add("Crest_star", join(*st).xf(HM), glow, "n")
    f.add("Crest_star", join(*[speck((math.cos(q) * w, math.sin(q) * w * 0.9 - 0.08, -0.025), (0, 0, -1), 0.045) for q, w in ((0.5, 0.7), (1.4, 0.5), (2.4, 0.75), (3.3, 0.55), (4.2, 0.6), (5.4, 0.62), (0.0, 0.35))]).xf(HM), glow, "n")
    # head: a crowned cobra
    m = headmat(b, -4, 1.16)
    ST = [(-0.34, 0, 0.27, 0.26, 0.26), (-0.08, 0.05, 0.34, 0.24, 0.38), (0.16, 0.06, 0.34, 0.15, 0.43), (0.40, 0.02, 0.24, 0.10, 0.36), (0.64, -0.01, 0.15, 0.08, 0.26), (0.80, -0.02, 0.10, 0.06, 0.16), (0.86, -0.02, 0.03, 0.03, 0.07)]
    j = snapper(f, m, night, gold, ST, [(-0.18, 0, 0.05, 0.16, 0.30), (0.12, -0.01, 0.04, 0.18, 0.37), (0.40, 0.0, 0.03, 0.12, 0.31), (0.66, 0.02, 0.03, 0.08, 0.20), (0.77, 0.03, 0.015, 0.03, 0.08)], gape=22, hinge=(0.0, -0.13), hole=(0.32, -0.14, 0.30, 0.40, 0.11), mouth=(200, 30, 130), jaw_rgb=gold)
    f.add("Teeth", both(cone((0.17, 0.66, -0.03), (0.165, 0.62, -0.34), 0.055, 7, bend=(0, 0.05, 0))).xf(m), WHITE)
    f.add("Teeth", both(join(*[cone((x, y, 0.0), (x, y, 0.12), 0.030, 5, sharp=True) for x, y in ((0.26, 0.42), (0.18, 0.60))])).xf(j), WHITE)
    tg = curve([(0, 0.30, 0.03), (0, 0.70, 0.08), (0, 0.98, 0.02), (0, 1.12, 0.08)], 8)
    f.add("Mouth_tongue", join(tube(tg, np.linspace(0.055, 0.032, 8), 6), both(horn([tuple(tg[-1]), (0.06, 1.22, 0.13), (0.13, 1.32, 0.12)], 0.030, 5, 5))).xf(j), mg, "n")
    eyes(f, (0.295, 0.28, 0.22), (0.78, 0.58, 0.26), 0.20, iris=cy, glow=True, lid=0.30, tilt=15, slit=0.55, lid_rgb=night, m=m, look=(0.08, 0.0))
    f.add("Horns", both(join(horn([(0.24, 0.40, 0.30), (0.34, 0.16, 0.45), (0.36, -0.16, 0.56), (0.30, -0.44, 0.76)], 0.075, 8, 7), horn([(0.36, 0.06, 0.18), (0.52, -0.10, 0.28), (0.58, -0.30, 0.44)], 0.060, 6, 6))).xf(m), gold)
    f.add("Horns", join(horn([(0, 0.18, 0.38), (0, 0.10, 0.62), (0, 0.18, 0.84)], 0.085, 6, 7), torus(0.115, 0.034, frame((0, 0.345, 0.285), (0, 0.5, 1)), 14, 5), both(ell((0.10, 0.76, 0.055), (0.045, 0.05, 0.035), 7, 5))).xf(m), gold)
    f.add("Jewel", ell((0, 0.345, 0.285), (0.095, 0.095, 0.07), 12, 7, None).xf(m), mg, "n")


@fish("Antimatter Dragon", "Mythic", cam=-52, tilt=15, lod=0.62)
def antimatter(f):
    black, white, mg = (18, 16, 26), (246, 246, 255), (255, 20, 170)
    A, B = (1, 1, 1), (2, 2, 2)  # A = the half's own colour, B = the colour of the other half
    b = Body([(0, 0.16, 0.92), (0, -0.16, 0.66), (0, -0.42, 0.18), (0, -0.86, -0.16), (0, -1.42, -0.10), (0, -1.90, 0.26), (0, -2.36, 0.46), (0, -2.84, 0.26)],
             [(0, 0.27, 0.29, 0.27), (0.14, 0.29, 0.31, 0.30), (0.34, 0.35, 0.36, 0.36), (0.55, 0.31, 0.32, 0.30), (0.80, 0.19, 0.20, 0.19), (1, 0.08, 0.09, 0.08)])
    NS = 7
    cuts = cuts_of(NS)
    h = Fish("x")
    body(h, b, cuts, A, None, nb=11, nl=5, rings=4)
    f_names = b.names
    ridge(h, b, cuts, hump((0, 0.20), (0.2, 0.46), (0.5, 0.42), (1, 0.18)), B, per=3, lean=0.8, notch=0.42, th=0.06, tag="fin")
    m = headmat(b, 0, 1.24)
    dragon_head(h, m, A, A, snout=0.94, wide=1.04, gape=16, mouth=mg, mouth_mat="n", fang=1.25, ntooth=5, eyesize=0.001, lid=0.0, tooth=B, nostril=B)
    for k in [k for k in h.parts if k.startswith(("Eye", "Pupil"))]:
        del h.parts[k]
    # horns like lightning, a mane of blades
    zig = lambda pts, r_: join(*[tube(np.array([pts[i], (V(*pts[i]) + V(*pts[i + 1])) / 2, V(*pts[i + 1])]), [r_ * (1 - i / (len(pts) - 1) * 0.8), r_ * (1 - (i + 0.5) / (len(pts) - 1) * 0.8), r_ * (1 - (i + 1) / (len(pts) - 1) * 0.92)], 6) for i in range(len(pts) - 1)])
    h.add("Horns", both(zig([(0.22, 0.02, 0.34), (0.34, -0.14, 0.58), (0.27, -0.32, 0.62), (0.42, -0.54, 0.88), (0.35, -0.70, 0.90), (0.46, -0.94, 1.10)], 0.098)).xf(m), B)
    blades = []
    for a in (-30, -4, 24, 54):
        d = V(math.cos(rad(a)), 0, math.sin(rad(a)))
        s = V(-math.sin(rad(a)), 0, math.cos(rad(a)))
        p, q = d * 0.32 + V(0, -0.06, 0), d * 0.80 + V(0, -0.66, 0)
        blades.append(fin([(p - s * 0.10, q, p - s * 0.12 + (q - p) * 0.4), (p, q, (p + q) / 2 + d * 0.05), (p + s * 0.10, q, p + s * 0.12 + (q - p) * 0.4)], d, th=0.06, notch=1.0, vs=2))
    h.add("Horns", both(join(*blades)).xf(m), B)
    # black meets white along a line that winds once round the body
    ts = np.linspace(0, 1, 161)
    cs, ups = np.array([b.c(t) for t in ts]), np.array([b.up(t) for t in ts])
    phi = lambda t: 330 * np.maximum(0, t - 0.03) ** 1.05
    jag = lambda t: 13 * (2 * np.abs(2 * ((t * 17) % 1) - 1) - 1)

    def side(x, y, z):
        p = np.stack([x, y, z], 1)
        i = np.argmin(((p[:, None] - cs[None]) ** 2).sum(2), 1)
        d = p - cs[i]
        a = np.degrees(np.arctan2((d * ups[i]).sum(1), d[:, 0]))
        t = ts[i]
        return np.cos(np.radians(a - phi(t) - jag(t) * (t > 0.02))) * np.linalg.norm(d, axis=1) + 1e-6
    for nm, gs in h.parts.items():
        piece, tok = nm.split("__c")
        g = join(*gs)
        if piece == "Mouth":
            f.add(piece, g, mg, "n")
            continue
        head = not piece.startswith("Spine")
        on, off = cut_geo(g, (lambda x, y, z: x + 1e-6) if head else side)
        own = tok.startswith("010101")
        piece = "Head" if piece in ("Head", "Head_belly") else "Horns" if head else piece.split("_fin")[0]
        for q, dark in ((on, True), (off, False)):  # the right half is black, the left half white
            if len(q.f):
                f.add(piece, q, (black if dark else white) if own else (white if dark else black))
    # the seam crackles
    for k in range(NS):
        for hs in (90, 270):
            pts = [b.pt(t, phi(t) + jag(t) + hs, 1.012) for t in np.linspace(cuts[k] + (0.03 if k == 0 else 0), cuts[k + 1], 8)]
            f.add(f"Spine1_{k}_glow", wire(pts, 0.040 if k < 5 else 0.030), mg, "n")
    hd = np.concatenate([join(*gs).v for nm, gs in h.parts.items() if nm.startswith("Head_") or nm.startswith("Head__")])
    loc = (hd - m[:3, 3]) @ np.linalg.inv(m[:3, :3]).T
    ys = np.linspace(-0.30, 0.86, 14)
    mid = loc[np.abs(loc[:, 0]) < 0.10]
    topz = [mid[np.abs(mid[:, 1] - y) < 0.09][:, 2].max() if (np.abs(mid[:, 1] - y) < 0.09).any() else 0.2 for y in ys]
    f.add("Head_glow", tube(np.array([(0.035 * (-1) ** i, y, z + 0.006) for i, (y, z) in enumerate(zip(ys, topz))]), 0.030, 5).xf(m), mg, "n")
    # each eye belongs to the other side
    for s, w, p in ((1, white, black), (-1, black, white)):
        eyes(f, (0.345, 0.20, 0.215), (0.84, 0.50, 0.22), 0.225, iris=mg, glow=True, white=w, pupil_rgb=p, lid=0.36, tilt=18, slit=0.6, lid_rgb=black if s > 0 else white, look=(0.10, 0.0), m=m, sides=(s,))
        # (at this level of detail the eyeball would poke through the iris, so everything on it moves out a little)
        out = m[:3, :3] @ unit(V(0.84 * s, 0.50, 0.22))
        for nm, d in (("Eye_iris__cFF14AA__n", 0.012), ("Pupil__c%02X%02X%02X" % p, 0.034), ("Eye_shine__cFFFFFF__n", 0.036), ("Head__c%02X%02X%02X" % (black if s > 0 else white), 0.040)):
            f.parts[nm][-1] = f.parts[nm][-1].xf(T(*(out * d)))
        if s < 0:  # white on white would only blur the pupil
            f.parts["Eye_shine__cFFFFFF__n"].pop()
    # wings that are coming apart
    root = b.pt(0.27, 24, 0.85)
    tipsets = [((0.62, -0.30, 1.0), 1.95), ((0.80, -0.80, 0.80), 1.85), ((0.80, -1.10, 0.42), 1.62), ((0.66, -1.20, 0.05), 1.25)]
    rays = []
    for (d, ln) in tipsets:
        d = unit(V(*d))
        rays.append((root + V(0, 0.10 - 0.12 * len(rays), 0), root + d * ln, root + d * ln * 0.5 + V(0.05, 0.12, 0.20)))
    w1, w2 = fin(rays, unit(V(-0.25, 0.60, 0.75)), th=0.07, notch=0.62, vs=4, web=0.35, split=0.80)
    lead = curve([rays[0][0], rays[0][2], rays[0][1]], 8)
    bits = []
    r = random.Random(3)
    for (d, ln) in tipsets:
        d = unit(V(*d))
        for q in (1.10, 1.24):
            c = root + d * ln * q + V(r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05))
            k = 0.10 / q ** 3
            bits.append(crystal(c - d * k, c + d * k * 1.3, k * 0.55, 4, 0.5))
    for s, tag, col, bone in ((1, "R", black, white), (-1, "L", white, black)):
        mr = (lambda g: g) if s > 0 else (lambda g: g.mirror())
        f.add(f"Fin_wing_{tag}", mr(w1), col)
        f.add(f"Fin_wing_{tag}", mr(tube(lead, np.linspace(0.085, 0.03, 8), 7)), bone)
        f.add(f"Fin_wing_{tag}_glow", mr(join(w2, *bits)), mg, "n")
    # the tail has already gone: shards of both kinds with sparks between them
    e, d = b.c(1.0), b.back(0.98)
    for k in range(2):
        sh = {True: [], False: []}
        sp = []
        for i in range(5):
            a = i * 2.4 + k
            q = 0.17 + 0.23 * i / 4 + 0.46 * k
            c = e + d * q + b.up(1) * math.sin(a) * (0.10 + 0.07 * i * 0.5 + 0.10 * k) + V(1, 0, 0) * math.cos(a) * (0.10 + 0.08 * k)
            v = unit(d + b.up(1) * math.sin(a) * 0.5 + V(math.cos(a) * 0.5, 0, 0))
            ln = (0.20 - 0.018 * i) * (1 - 0.25 * k)
            sh[i % 2 == 0].append(crystal(c - v * ln, c + v * ln * 1.2, ln * 0.42, 5, 0.5))
            sp.append(star(c + V(0.02, -0.06, 0.12 * (-1) ** i), 0.05, (-0.7, 0.6, 0.3), points=4, inner=0.3))
        f.add(f"Spine1_{NS + k}", join(*sh[True]), black), f.add(f"Spine1_{NS + k}", join(*sh[False]), white)
        f.add(f"Spine1_{NS + k}_glow", join(*sp), mg, "n")


# ------------------------------------------------------------------------------- Secret
@fish("Cosmic Overlord", "Secret", view="front", cam=-18, tilt=7, lod=0.62)
def overlord(f):
    skin, deep, pale, gold, crim, mg, cy, lining = (0, 190, 194), (0, 118, 150), (190, 255, 236), (255, 200, 50), (220, 20, 66), (255, 40, 180), (0, 220, 255), (52, 18, 120)
    # a mighty brain of a head over a stern little face
    b = round_end(Body([(0, 0.12, -0.34), (0, 0.08, 0.02), (0, 0.0, 0.42), (0, -0.08, 0.92), (0, -0.18, 1.34), (0, -0.24, 1.58)],
                       [(0, 0.30, 0.30, 0.34), (0.16, 0.56, 0.50, 0.44), (0.34, 0.70, 0.58, 0.54), (0.58, 1.00, 0.76, 0.76), (0.80, 0.98, 0.74, 0.74), (1, 0.70, 0.54, 0.54)]), 0.34)
    h = Fish("x")
    body(h, b, [0, 1], skin, None, name="Head", rings=11, nb=14, nl=6, poke=0.0)
    g = join(*[q for gs in h.parts.values() for q in gs])

    def lobes(p):
        """two halves of a brain: a deep furrow over the top and soft folds"""
        p = np.atleast_2d(np.asarray(p, float))
        c = V(0, -0.10, 0.86)
        up = np.clip((p[:, 2] - 0.70) / 0.40, 0, 1)
        k = 1 - up * (0.13 * np.exp(-(p[:, 0] / 0.13) ** 2))
        return c + (p - c) * np.where(p[:, 2] > 0.70, k, 1)[:, None]
    v = lobes(g.v)
    f.add("Head", Geo(v, smooth(v, g.f, np.stack([v[:, 0] * 0, v[:, 1] * 0, v[:, 2]], 1)), g.f), skin)
    F = lambda t, d, k=1.0: lobes(b.pt(t, 90 + d, k))[0]  # d = degrees away from the middle of the face
    vein = []
    for s in (1, -1):
        for ps, w in ([(0.62, 22), (0.72, 34), (0.82, 26), (0.91, 40)], 1.0), ([(0.72, 34), (0.76, 54), (0.86, 66)], 0.8), ([(0.55, 50), (0.63, 66), (0.73, 76), (0.80, 100)], 0.9), ([(0.63, 66), (0.60, 88), (0.66, 108)], 0.7):
            p = curve([F(t, d * s, 1.0) for t, d in ps], 7)
            vein.append(wire(p, np.interp(np.linspace(0, 1, 7), [0, 0.3, 1], [0.038, 0.054, 0.010]) * w))
    f.add("Head_vein", join(*vein), mg, "n")
    # two eyes that judge you and a third that already knows
    eyes(f, (0.300, 0.555, 0.33), (0.36, 0.93, 0.02), 0.250, iris=(255, 170, 20), glow=True, lid=0.40, tilt=20, slit=0.62, lid_rgb=deep, look=(0.0, 0.0), lidpart="Head_lid", bulge=0.72)
    p, n = F(0.575, 0, 0.955), b.nrm(0.575, 90)
    E = frame(p, n) @ S(0.200, 0.300, 0.150)
    f.add("Eye", dome((0, 0, 1), 1, 98, 18, 5).xf(E), WHITE)
    f.add("Eye_third", dome((0, 0, 1), 1.055, 50, 16, 2).xf(E), mg, "n")
    g = dome((0, 0, 1), 1.10, 31, 12, 2)
    f.add("Pupil", Geo(g.v * V(0.42, 1.2, 1), g.n, g.f).xf(E), INK)
    f.add("Eye_shine", dome(unit(V(0.26, 0.34, 1)), 1.12, 11, 9, 1).xf(E), WHITE, "n")
    q = np.linspace(0, TAU, 17)
    f.add("Crown", wire(np.stack([np.cos(q) * 1.08, np.sin(q) * 1.08 * (1 + 0.12 * np.sin(q) ** 4), 0.05 + 0 * q], 1), 0.19, 4).xf(E), gold)
    # a moustache to be proud of, and a smirk
    mus = curve([(0.03, 0.72, 0.03), (0.26, 0.78, -0.07), (0.56, 0.72, -0.07), (0.80, 0.64, 0.12), (0.78, 0.64, 0.32), (0.62, 0.68, 0.30), (0.62, 0.70, 0.19)], 12)
    f.add("Whisker", both(tube(mus, np.interp(np.linspace(0, 1, 12), [0, 0.15, 0.5, 1], [0.090, 0.130, 0.080, 0.020]), 8)), deep)
    f.add("Crown", both(torus(0.098, 0.028, frame(mus[5], mus[6] - mus[4]), 10, 5)), gold)
    f.add("Mouth", line([(-0.13, 0.615, -0.175), (-0.03, 0.645, -0.205), (0.08, 0.635, -0.190), (0.17, 0.595, -0.135)], 0.028, 5), (10, 50, 80))
    # the crown floats: too grand to touch anybody's head
    C = T(0.03, -0.16, 1.94) @ R("x", 5) @ R("y", 9) @ S(1.12)
    cr = [torus(0.46, 0.060, C, 19, 5)]
    jw = []
    for i in range(7):
        a = TAU * i / 7 + math.pi / 2
        u, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        hh = 0.62 if i == 0 else 0.48
        cr.append(fin([(u * 0.46 - s * 0.19, u * 0.56 + V(0, 0, hh)), (u * 0.46, u * 0.565 + V(0, 0, hh * 1.02)), (u * 0.46 + s * 0.19, u * 0.56 + V(0, 0, hh))], u, th=0.06, notch=1.0, web=1, vs=1).xf(C))
        jw.append(crystal(u * 0.565 + V(0, 0, hh - 0.04), u * 0.565 + V(0, 0, hh + 0.15), 0.075, 5, 0.5).xf(C)), jw.append(crystal(u * 0.50 + V(0, 0, -0.01), u * 0.50 + V(0, 0, 0.16), 0.055, 5, 0.5).xf(C))
    f.add("Crown", join(*cr), gold), f.add("Jewel", join(*jw), mg, "n")
    f.add("Crown_glow", torus(0.34, 0.034, C @ T(0, 0, -0.17), 14, 5), cy, "n")
    # robe: crimson outside, a night full of stars inside, a high collar, ermine round the neck
    na, nz = 21, 4
    an = np.linspace(rad(152), rad(388), na)

    def cloak(k):
        G = []
        for i, u in enumerate(np.linspace(0, 1, nz)):
            r_ = (0.52 + 1.28 * u ** 0.80) * k
            fold = 1 + 0.070 * u * np.cos(an * 11)
            G.append(np.stack([np.cos(an) * r_ * fold * 1.10, np.sin(an) * r_ * fold * 0.80 - 0.08, an * 0 - 0.10 - 1.40 * u ** 1.12], 1))
        return np.concatenate(G)

    def collar(k):
        G = []
        for u in np.linspace(0, 1, 3):
            wing = np.abs(np.cos(an)) ** 1.5  # two points beside the head, low behind it
            r_ = (0.56 + 0.80 * u) * (1 if k > 0 else 0.985)
            G.append(np.stack([np.cos(an) * r_ * 1.05, np.sin(an) * r_ * 0.74 - 0.10, an * 0 - 0.10 + u ** 0.9 * (0.30 + 0.92 * wing)], 1))
        return np.concatenate(G)
    fs = grid_faces(nz, na, False)
    fc = grid_faces(3, na, False)
    out = {}
    for k, col, nm in ((1.0, crim, "Head_robe"), (0.985, lining, "Head_lining")):
        v = cloak(k)
        n = smooth(v, fs)
        n = n if (np.sum(n * (v - V(0, 0, v[:, 2].mean()))) > 0) == (k == 1.0) else -n
        w = collar(1 if k == 1.0 else -1)
        m = smooth(w, fc)
        m = m if (np.sum(m * (w - V(0, 0, w[:, 2].mean()))) > 0) == (k == 1.0) else -m
        f.add(nm, join(Geo(v, n, fs), Geo(w, m, fc)), col)
        out[k] = v, n, w, m
    v, w = out[1.0][0], out[1.0][2]
    f.add("Crown", join(wire(v[-na:], 0.062), wire(v[::na], 0.050), wire(v[na - 1::na], 0.050), wire(w[-na:], 0.050), wire(w[::na], 0.046), wire(w[na - 1::na], 0.046)), gold)
    r = random.Random(12)
    st = []
    for (vi, ni), cnt in ((out[0.985][:2], 22), (out[0.985][2:], 8)):
        ok = [i for i in range(na, len(vi) - na) if 0 < i % na < na - 1]
        st += [speck(vi[i] + ni[i] * 0.01, ni[i], r.choice((0.030, 0.042, 0.060)), 4) for i in r.sample(ok, min(cnt, len(ok)))]
    a = np.linspace(rad(150), rad(390), 10)
    col = [V(math.cos(x) * 0.68, math.sin(x) * 0.54 - 0.02, -0.12 + 0.05 * math.sin(x * 2)) for x in a]
    fluff = np.linspace(rad(142), rad(398), 21)
    f.add("Head_ermine", tube(np.array([V(math.cos(x) * 0.68, math.sin(x) * 0.54 - 0.02, -0.12 + 0.05 * math.sin(x * 2)) for x in fluff]), np.where(np.arange(21) % 2, 0.195, 0.130), 9), WHITE)
    f.add("Pupil", join(*[speck(c + V(math.cos(x), math.sin(x) + 0.5 * dx, 0.35 + dx) * 0.165, (math.cos(x), math.sin(x) + 0.5 * dx, 0.35 + dx), 0.036) for i, (x, c) in enumerate(zip(a, col)) for dx in ((0.0, 0.8) if i % 2 else (0.4,))]), INK)
    # six arms to sit on
    for i, dg in enumerate((64, 16, -32, 116, 164, 212)):
        o, tn = V(math.cos(rad(dg)), math.sin(rad(dg)), 0), V(-math.sin(rad(dg)), math.cos(rad(dg)), 0) * (1 if i < 3 else -1)
        L = (0.80, 0.94, 0.68)[i % 3]
        up = (0.9, 1.25, 1.0)[i % 3]
        q = [o * 0.26 + V(0, 0.04, -0.20), o * 0.48 + V(0, 0, -0.66), o * (0.86 * L) + V(0, 0, -1.18), o * (1.30 * L) + tn * 0.05 + V(0, 0, -1.34), o * (1.68 * L) + tn * 0.10 + V(0, 0, -1.14), o * (1.74 * L) + tn * 0.14 + V(0, 0, -1.14 + 0.28 * up), o * (1.54 * L) + tn * 0.16 + V(0, 0, -1.14 + 0.36 * up), o * (1.44 * L) + tn * 0.16 + V(0, 0, -1.14 + 0.18 * up)]
        path = curve(q, 13)
        rr = np.interp(np.linspace(0, 1, 13), [0, 0.2, 0.55, 0.85, 1], [0.26, 0.225, 0.150, 0.080, 0.024])
        cut = (0, 4, 8, 12)
        for k in range(3):
            i0, i1 = max(cut[k] - 1, 0), cut[k + 1]
            f.add(f"Arm{i + 1}_{k}", tube(path[i0:i1 + 1], rr[i0:i1 + 1] * np.append(np.where(np.arange(i0, i1) < cut[k], 0.8, 1.0), 1.0), 8, cap=k in (0, 2)), skin if i % 2 == 0 else mix(skin, deep, 0.6))
    # raised arms: a galaxy to play with, and a planet on a fork
    f.add("Head_arm", tube(curve([(-0.42, 0.18, -0.22), (-0.96, 0.42, -0.46), (-1.44, 0.60, -0.22), (-1.60, 0.66, 0.14), (-1.50, 0.70, 0.36), (-1.36, 0.72, 0.28)], 11), np.interp(np.linspace(0, 1, 11), [0, 0.3, 0.8, 1], [0.20, 0.17, 0.10, 0.03]), 8), skin)
    grip = curve([(0.42, 0.18, -0.22), (0.92, 0.42, -0.50), (1.34, 0.64, -0.32), (1.50, 0.80, -0.04), (1.36, 0.88, 0.10), (1.26, 0.76, 0.06), (1.36, 0.68, -0.02)], 12)
    f.add("Head_arm", tube(grip, np.interp(np.linspace(0, 1, 12), [0, 0.3, 0.75, 1], [0.20, 0.17, 0.095, 0.03]), 8), skin)
    GM = T(-1.56, 0.70, 0.84) @ R("y", 20) @ R("x", -52)
    f.add("Jewel_galaxy", swirl(0.66, 2, 0.70, 0.20, 0.17, 12, 5, 0.40, 0.4).xf(GM), mg, "n")
    f.add("Jewel_galaxy", swirl(0.64, 2, 0.62, 0.26, 0.10, 11, 5, 0.40, 0.4 + math.pi / 2).xf(GM), cy, "n")
    st += [ell((0, 0, 0), (0.14, 0.14, 0.10), 10, 7).xf(GM)] + [speck((math.cos(x) * w_, math.sin(x) * w_, 0.03), (0, 0, 1), 0.034).xf(GM) for x, w_ in ((0.2, 0.42), (1.2, 0.58), (2.0, 0.36), (3.0, 0.60), (3.9, 0.46), (4.9, 0.55), (5.6, 0.62))]
    f.add("Head_star", join(*st), (255, 214, 80), "n")
    K = T(1.34, 0.78, -0.04) @ R("y", 7)
    f.add("Crown", join(wire([(0, 0, -0.86), (0, 0, 0.92)], 0.048, 5), ell((0, 0, -0.88), 0.075, 7, 5), wire([(-0.20, 0, 1.40), (-0.19, 0, 1.06), (0, 0, 0.90), (0.19, 0, 1.06), (0.20, 0, 1.40)], 0.040, 4), wire([(0, 0, 0.90), (0, 0, 1.44)], 0.040, 4)).xf(K), gold)
    f.add("Head_snack", ell((0, 0, 1.46), 0.27, 14, 9).xf(K), (255, 140, 50))
    f.add("Head_snackring", annulus(0.34, 0.50, 0.03, 13).xf(K @ T(0, 0, 1.46) @ R("x", 24) @ R("y", 16)), (255, 224, 150))


@fish("First Star", "Secret", view="front", cam=-12, tilt=5, lod=0.74)
def first_star(f):
    core, sun, amber, rose, gold, cy = (255, 236, 120), (255, 150, 10), (255, 74, 30), (255, 40, 150), (255, 196, 60), (60, 220, 255)
    # a soft five-pointed body, warm all through
    na, ns = 40, 6
    a = np.arange(na) / na * TAU
    c5 = (np.cos(5 * (a - math.pi / 2)) + 1) / 2
    ro = 0.62 + 0.52 * c5 ** 1.5
    ro = ro * (1 + 0.10 * np.exp(-((a - math.pi / 2) / 0.35) ** 2))
    D = 0.40
    rows = []
    for s in np.concatenate([np.linspace(0, 1, ns), np.linspace(1, 0, ns)[1:]]):
        rows.append(s)
    G, C_ = [], []
    for i, s in enumerate(rows):
        y = D * math.sqrt(max(0, 1 - s ** 2.6)) * (1 if i < ns else -1) * (0.62 + 0.38 * (0.56 / ro) ** 0.8)
        G.append(np.stack([np.cos(a) * ro * s, a * 0 + y, np.sin(a) * ro * s], 1)), C_.append(np.stack([np.cos(a) * ro * s * 0.6, a * 0, np.sin(a) * ro * s * 0.6], 1))
    v = np.concatenate(G)
    fs = grid_faces(len(rows), na, True)
    f.add("Head", Geo(v, smooth(v, fs, np.concatenate(C_)), fs), core)
    # its own light shines round the edge
    edge = lambda k, y: np.stack([np.cos(a) * (ro * k + 0.075 * (k > 1)), a * 0 + y, np.sin(a) * (ro * k + 0.075 * (k > 1))], 1)
    v = np.concatenate([edge(0.5, 0.0), edge(1.0001, -0.04), edge(0.5, -0.12)])
    fs = grid_faces(3, na, True)
    f.add("Head_halo", Geo(v, smooth(v, fs, v * V(1, 0, 1) * 0.5 + V(0, -0.04, 0)), fs), (255, 206, 40), "n")
    face = lambda x, z: V(x, D * math.sqrt(max(0, 1 - min(1, math.hypot(x, z) / 0.68) ** 2.6)) * 0.99, z)
    # happy, brand new, a little amazed
    eyes(f, face(0.262, 0.09), (0.22, 1, 0.06), 0.235, iris=amber, glow=True, lid=0.0, tilt=0, lid_rgb=core, look=(-0.02, 0.05), pupil=33, bulge=0.62)
    f.add("Eye_shine", both(star((0.306, 0.560, 0.168), 0.066, (0.15, 1, 0.1), points=4, inner=0.35)), WHITE, "n")
    x = np.linspace(-1, 1, 11)
    grin, _ = cut_geo(ell((0, 0, 0), (0.185, 0.060, 0.190), 16, 11), lambda x, y, z: 0.012 + 0.9 * x * x - z)
    f.add("Mouth", grin.xf(T(*face(0.0, -0.13))), (150, 40, 20))
    f.add("Mouth_tongue", ell(face(0.0, -0.245) + V(0, 0.038, 0), (0.090, 0.028, 0.048), 9, 5), (255, 110, 120))
    f.add("Mouth_blush", both(ell((0, 0, 0), (0.080, 0.050, 0.018), 9, 5).xf(frame(face(0.40, -0.10), (0.35, 1, -0.05)))), (255, 120, 90))
    f.add("Head_brow", both(tube(np.array([face(x_, z_) + V(0, 0.03, 0) for x_, z_ in ((0.13, 0.385), (0.23, 0.430), (0.33, 0.395))]), 0.022, 5)), amber)
    # rays: three rings of living flame, every one of them bending the same way
    def flames(n_, r0, r1, w, y, off, curl, alt=1.0, long=()):
        out = []
        for i in range(n_):
            t = TAU * (i + off) / n_
            R1 = r1 * (alt if i % 2 else 1.0)
            for tl, k in long:
                R1 *= 1 + k * math.exp(-((((t - tl + math.pi) % TAU) - math.pi) / 0.30) ** 2)
            pts, ws = [], []
            for u in np.linspace(0, 1, 5):
                q = r0 + (R1 - r0) * u
                z = t + curl * u ** 1.4 * (1 + 0.15 * math.sin(i * 2.1))
                pts.append(V(math.cos(z) * q, y - 0.10 * u, math.sin(z) * q))
                ws.append(w * (1 - u ** 1.6) * (0.75 + 0.5 * u) + 0.002)
            out.append(tube(np.array(pts), ws, 6, side=(0, 1, 0), flatten=1.0).xf(S(1, 0.45, 1) @ T(0, 0, 0)))
        return join(*out)
    f.add("Crest_flame", flames(13, 0.44, 1.36, 0.165, -0.16, 0.0, 0.36, 0.88), sun, "n")
    f.add("Crest_corona", flames(13, 0.52, 1.68, 0.155, -0.52, 0.5, 0.44, 0.86), amber, "n")
    f.add("Crest_rays", flames(10, 0.62, 2.12, 0.100, -0.88, 0.25, 0.48, 0.80), rose, "n")
    # small worlds going round it already
    pl = {"a": [], "b": [], "c": [], "d": []}
    rings = []
    for M, rr, ps in ((R("y", 17) @ R("x", -34), 1.62, ((-62, 0.165, "a"), (72, 0.12, "b"), (190, 0.145, "c"))), (R("y", -26) @ R("x", -50), 1.98, ((38, 0.15, "c"), (128, 0.19, "b"), (262, 0.13, "a")))):
        q = np.linspace(0, TAU, 45)
        rings.append(wire(np.stack([np.cos(q) * rr, np.sin(q) * rr, q * 0], 1), 0.022).xf(M))
        for dg, q, key in ps:
            c = (M @ V(math.cos(rad(dg)) * rr, math.sin(rad(dg)) * rr, 0, 1))[:3]
            pl[key].append(ell(c, q * 1.12, 11, 8))
            if key == "b":
                pl["d"].append(annulus(q * 1.45, q * 2.05, 0.018, 16).xf(T(*c) @ R("x", 30) @ R("y", -22)))
    f.add("Head_orbit", join(*rings), gold, "n")
    f.add("Head_planeta", join(*pl["a"]), (40, 150, 255)), f.add("Head_planetb", join(*pl["b"]), (190, 90, 255)), f.add("Head_planetc", join(*pl["c"]), (70, 214, 110)), f.add("Head_planetd", join(*pl["d"]), (255, 236, 190))
    # robes of light that trail away below
    for i in range(5):
        x0 = (-0.62, -0.32, 0.0, 0.32, 0.62)[i]
        ln = (1.35, 1.75, 2.05, 1.75, 1.35)[i]
        path = np.array([(x0 * (1 + 0.55 * u) + 0.13 * math.sin(u * 5.2 + i * 1.3) * u, -0.10 - 0.30 * u, -0.55 - ln * u) for u in np.linspace(0, 1, 13)])
        w = np.interp(np.linspace(0, 1, 13), [0, 0.25, 0.7, 1], [0.16, 0.19, 0.11, 0.004])
        for k in range(3):
            i0 = k * 4
            f.add(f"Arm{i + 1}_{k}", tube(path[i0:i0 + 5], w[i0:i0 + 5], 7, side=(1, 0, 0), flatten=0.42), (sun, amber, rose)[k], "n")
    f.add("Head_twinkle", join(*[star((x_, y_, z_), q, (0, 1, 0.1), points=4, inner=0.28, thick=0.3) for x_, y_, z_, q in ((-1.35, 0.2, 1.25, 0.14), (1.30, 0.1, 1.45, 0.11), (1.62, 0.3, -0.95, 0.12), (-1.55, 0.2, -1.05, 0.10), (0.15, 0.1, 2.30, 0.15))]), cy, "n")


# ------------------------------------------------------------------------------- output
def token(nm):
    """the material token at the end of a part name: "", "n", "g" or "tNN" """
    last = nm.rsplit("__", 1)[-1]
    return last if last in ("n", "g") or (last[0] == "t" and last[1:].isdigit()) else ""


def clean(g):
    """welding can collapse a thin triangle to a line, and Blender crashes on those"""
    a, b, c = g.f.T
    f = g.f[(a != b) & (b != c) & (a != c)]
    used, inv = np.unique(f, return_inverse=True)
    return Geo(g.v[used], g.n[used], inv.reshape(-1, 3))


def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        kw = dict(kw)
        LOD[0] = kw.pop("lod", 0.86)
        f = Fish(nm, **kw)
        fn(f)
        out.append(f.done())
        f.parts = {nm: clean(g) for nm, g in f.parts.items()}
    LOD[0] = 1.0
    return out


def material(bpy, hexs, mt, cache={}):
    key = hexs + mt
    if key not in cache:
        m = bpy.data.materials.new("C" + key)
        m.use_nodes = True
        p = m.node_tree.nodes["Principled BSDF"]
        lin = tuple((c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in hx(hexs)) + (1.0,)
        p.inputs["Base Color"].default_value = lin
        p.inputs["Roughness"].default_value = 0.40
        alpha = 1 - int(mt[1:]) / 100 if mt[:1] == "t" else 0.75 if mt == "g" else 1.0
        if mt == "n":  # the game draws neon about 1.6 times as bright as its colour
            p.inputs["Emission Color"].default_value = lin
            p.inputs["Emission Strength"].default_value = 0.95
        p.inputs["Alpha"].default_value = alpha
        m.diffuse_color = lin[:3] + (alpha,)
        if PREVIEW[0]:  # the game does not draw the back of a triangle, so neither do the previews
            nt = m.node_tree
            geo, mul = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY_ADD"
            mul.inputs[1].default_value, mul.inputs[2].default_value = -alpha, alpha
            nt.links.new(geo.outputs["Backfacing"], mul.inputs[0])
            nt.links.new(mul.outputs[0], p.inputs["Alpha"])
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
    if arg("part"):
        i, n = map(int, arg("part").split("/"))
        names = names[(i - 1) * len(names) // n: i * len(names) // n]
    return names


VIEWS = {"s": (-90, 4), "f": (-8, 6), "t": (-60, 55), "b": (-140, 25)}


def tiles():
    import bpy
    PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (384, 288) if quick else (640, 480), 8 if quick else 32)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    views = (arg("views") or "a").split("+")
    for f in build(picked()):
        t0 = time.time()
        objs = to_scene(bpy, f)
        n, tr, lo, hi = stats(f)
        pts = np.concatenate([g.v for g in f.parts.values()])
        for v in views:
            az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}{'' if v == 'a' else '_' + v}.png")
            bpy.ops.render.render(write_still=True)
        for o in objs:
            bpy.data.objects.remove(o)
        print(f"{f.name}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s" + ("   <<<<<< OVER" if n > 45 or tr >= 6000 else ""))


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
    """FishBatch5c_1.glb and _2.glb, about 300 meshes each: what Roblox takes without trouble"""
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
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch5c.py (export). Puts the 16 intergalactic fish of the Lost Dimension into the game.")
    swap("-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.",
         "-- Run in Studio (Edit) after inserting the uploaded FishBatch5c_1.glb / _2.glb (or FishBatch5c.glb) under\n-- ServerStorage.FishBatch5cImport (one model, or a folder with both).")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 5c")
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
    small, big = names[:-4], names[-4:]  # the Mythic and Secret ones get bigger tiles
    W, top = 1920, 64
    rows = [(small[i:i + 4], W // 4) for i in range(0, len(small), 4)] + [(big[i:i + 2], W // 2) for i in range(0, 4, 2)]
    H = sum(w * 3 // 4 + top for _, w in rows)
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[74, 62, 138]]]) * (1 - t) + np.array([[[30, 22, 70]]]) * t  # the two zones they live in
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    y = 0
    for ns, w in rows:
        h = w * 3 // 4
        for i, n in enumerate(ns):
            a = Image.open(os.path.join(TILES, n.replace(" ", "") + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS)
            im.alpha_composite(a, (i * w, y + top - 4))
            d.text((i * w + w / 2, y + 22), n, font=font(24), fill="white", anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
            d.text((i * w + w / 2, y + 47), RARITY[n], font=font(16), fill=GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(20, 14, 50))
        y += h + top
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
