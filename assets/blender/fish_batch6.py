"""Fish batch 6: ONE fish, the Chronosail (Secret), the star of the game. A clockwork sailfish built like an
antique ship's instrument: spyglass bill, scalloped gorget, moon-tide clock on both flanks, a double-lobed ship's
sail on rope ribs with pearl lanterns, a ship's wheel round the tail root, a crescent moon for a tail.
Uses the toolkit of fish_batch4.py / 5c and their rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose
toward +Y, Z up, Spine segments that the swim code bends. New here:
  * pieces a cutscene turns: Hand1 / Hand2 (right flank: minute, hour), Hand3 / Hand4 (left flank), Cog1 (the ship's
    wheel); Dial1 / Dial2 are the faces the hands turn on. Their box is balanced, so the part's own centre IS the axle;
    all of them turn round the fish's X axis.
  * the sail is cut by upright planes exactly at the joints of the spine, so it bends like cloth and never tears.
  * Rig: a small copy of client/Animator.luau for one spined fish, to look at the bent fish without Roblox.

    python assets/blender/run_slot.py fish_batch6.py export                 .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch6.py tiles [quick] [views=side+front+quarter+eye+clock+...] [pose=1.6]
    python assets/blender/fish_batch6.py sheet                              puts the tiles together (needs Pillow)
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import (INK, LOD, SPACING, TAU, V, WHITE, Body, Fish, Geo, R, S, T, arg, body, both, cone, curve, cut_geo, dome,  # noqa: E402
                         ell, fan, flat, frame, frames, grid_faces, join, rad, smooth, stats, tube, unit)
from fish_batch5c import AHEAD, clean, lathe, material, to_scene, token, torus  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB6_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb6"), "tiles")
NAME = "FishBatch6"
FISH = "Chronosail"
RARITY = {FISH: "Secret"}
MAXPARTS, MAXTRIS = 45, 9000

HULL, CLOTH, PLATE = (14, 84, 92), (22, 112, 116), (70, 190, 170)
COPPER = (224, 128, 84)
CORAL, LAMP = (255, 62, 78), (244, 160, 92)  # neon: the game draws these about 1.6 times as bright (coral pink, pearl)
NIGHT, PEARL = (12, 34, 62), (255, 232, 206)


# ------------------------------------------------------------------------------- shapes for this one
def rope(path, r, end=0.75, sides=4, twist=37):
    """a rope: a square cord twisted along the path, every face its own shade"""
    path = np.asarray(path, float)
    n = len(path)
    d, s, u = frames(path, side=(1, 0, 0))
    k = np.linspace(1, end, n) * r
    a = np.arange(sides) * TAU / sides
    G = np.array([[path[i] + (s[i] * math.cos(x + i * rad(twist)) + u[i] * math.sin(x + i * rad(twist))) * k[i] for x in a] for i in range(n)])
    f = [t for j in range(sides) for t in ((j, (j + 1) % sides, sides + (j + 1) % sides), (j, sides + (j + 1) % sides, sides + j))]
    return join(*[flat(np.concatenate([G[i], G[i + 1]]), f, centre=(path[i] + path[i + 1]) / 2) for i in range(n - 1)])


def plate(pts, z0, z1, m, inset=0.0):
    """a flat shape (outline star-shaped round its middle) standing z1 - z0 proud of a face; it has no back"""
    p = np.array(pts, float)
    n, c = len(p), p.mean(0)
    q = c + (p - c) * (1 - inset)
    top = [(x, y, z1) for x, y in q] + [(*c, z1)]
    wall = [(x, y, z1) for x, y in q] + [(x, y, z0) for x, y in p]
    return join(flat(top, [(i, (i + 1) % n, n) for i in range(n)], out=V(0, 0, 1)),
                flat(wall, [t for i in range(n) for t in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))], centre=V(*c, (z0 + z1) / 2))).xf(m)


def strip(lo, hi, z, m):
    """a flat band between two rows of points"""
    v = [(x, y, z) for x, y in lo] + [(x, y, z) for x, y in hi]
    n = len(lo)
    return flat(v, [t for i in range(n - 1) for t in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i))], out=V(0, 0, 1)).xf(m)


def moon(c, r, z, m, bite=0.62, turn=0.0, h=0.02, n=11):
    """a crescent with a ridge down the middle: horns at +-`turn`, `bite` = how much of it is eaten away"""
    a = np.linspace(-0.62 * math.pi, 0.62 * math.pi, n)
    out = np.stack([np.cos(a), np.sin(a)], 1)
    x0 = math.cos(a[-1])
    inn = np.stack([x0 + (np.cos(a) - x0) * (1 - bite), np.sin(a) * 0.985], 1)
    mid = (out + inn) / 2
    q = V(math.cos(rad(turn)), math.sin(rad(turn)), 0)
    put = lambda p, zz: np.stack([c[0] + r * (p[:, 0] * q[0] - p[:, 1] * q[1]), c[1] + r * (p[:, 0] * q[1] + p[:, 1] * q[0]), np.full(n, zz)], 1)
    hh = z + h * np.sin(np.linspace(0, math.pi, n))
    M = put(mid, 0)
    M[:, 2] = hh
    v = np.concatenate([put(out, z), M, put(inn, z)])
    f = [t for k in (0, n) for i in range(n - 1) for t in ((k + i, k + i + 1, k + n + i + 1), (k + i, k + n + i + 1, k + n + i))]
    return flat(v, f, out=V(0, 0, 1)).xf(m)


def ringdome(out, r, a0, a1, seg):
    """a thin ring lying on a ball"""
    a = np.linspace(0, TAU, seg, endpoint=False)
    p = np.concatenate([np.stack([np.cos(a) * math.sin(rad(q)), np.sin(a) * math.sin(rad(q)), a * 0 + math.cos(rad(q))], 1) for q in (a0, a1)])
    g = Geo(p, p, grid_faces(2, seg, True)).xf(frame((0, 0, 0), out))
    return Geo(g.v * r, g.n, g.f)


def speckles(lo, hi):
    """two triangles far too small to see that stretch a part's box to exactly lo .. hi"""
    e = 0.0012
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return join(flat([lo, lo + V(0, e, 0), lo + V(0, 0, e)], [(0, 1, 2)], out=V(1, 0, 0)), flat([hi, hi - V(0, e, 0), hi - V(0, 0, e)], [(0, 1, 2)], out=V(1, 0, 0)))


def balanced(g, c):
    """the same piece with its box centred on c in y and z: a part turns round the middle of its box"""
    a, b = g.v.min(0), g.v.max(0)
    h = np.maximum(b - c, c - a)
    return join(g, speckles((a[0], c[1] - h[1], c[2] - h[2]), (a[0], c[1] + h[1], c[2] + h[2])))


def samebox(*gs):
    """pieces that flap together need the same box (the swim code hinges a fin by its box)"""
    a, b = np.min([g.v.min(0) for g in gs], 0), np.max([g.v.max(0) for g in gs], 0)
    return [join(g, speckles(a, b)) for g in gs]


# ------------------------------------------------------------------------------- the swim code, copied
def rx(p):
    return np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)


class Rig:
    """client/Animator.luau for a fish with one spine: same boxes, joints, wave and fins"""

    def __init__(self, parts):
        P = {}
        for nm, g in parts.items():
            v = rx(g.v)
            P[nm] = ((v.min(0) + v.max(0)) / 2, (v.max(0) - v.min(0)) / 2)
        piece = lambda nm: nm.split("__")[0]

        def box(ns):
            big = max(np.prod(P[n][1]) for n in ns)
            ns = [n for n in ns if np.prod(P[n][1]) >= big * 0.4]
            lo, hi = np.min([P[n][0] - P[n][1] for n in ns], 0), np.max([P[n][0] + P[n][1] for n in ns], 0)
            return (lo + hi) / 2, (hi - lo) / 2
        lo, hi = np.min([c - h for c, h in P.values()], 0), np.max([c + h for c, h in P.values()], 0)
        head = box([n for n in P if piece(n) in ("Head", "Head_belly")])
        segs = {}
        for n in P:
            if piece(n).startswith("Spine1_"):
                segs.setdefault(int(piece(n).split("_")[1]), []).append(n)
        B = [box(segs[k]) for k in sorted(segs)]
        meet = lambda a, b: (np.maximum(a[0] - a[1], b[0] - b[1]) + np.minimum(a[0] + a[1], b[0] + b[1])) / 2
        J = [meet(head, B[0])] + [meet(B[i - 1], B[i]) for i in range(1, len(B))]
        J.append(np.clip(B[-1][0] * 2 - J[-1], B[-1][0] - B[-1][1], B[-1][0] + B[-1][1]))
        J.insert(0, V(J[0][0], J[0][1], min(head[0][2] - head[1][2], J[0][2] - 0.01)))
        self.J, self.n = J, len(J) - 1
        d = [J[i + 1] - J[i] for i in range(self.n)]
        self.len = [max(np.linalg.norm(x), 1e-3) for x in d]
        self.unit = [x / q for x, q in zip(d, self.len)]
        half = [V(0, 0, 0)] + [np.minimum(b[1], (B[i - 1] if i else head)[1]) for i, b in enumerate(B)]
        self.tuck = [h[0] * 0.75 for h in half]
        L = sum(self.len)
        s = np.concatenate([[0], np.cumsum(self.len)]) / L
        self.amps = [(0.024 + (-0.09 + 0.2 * x) * x) * L for x in s]
        self.lags = [5 * x for x in s]
        self.bends = [0.35 - (s[i] + s[i + 1]) / 2 for i in range(self.n)]
        self.bone, self.fins = {}, {}
        for n, (c, h) in P.items():
            p = piece(n)
            if p.startswith("Spine1_"):
                self.bone[n] = sorted(segs).index(int(p.split("_")[1])) + 1
            elif any(p.startswith(x) for x in ("Head", "Eye", "Pupil", "Mouth", "Teeth", "Sword", "Crest", "Horn")):
                self.bone[n] = 0
            else:
                off = []
                for i in range(self.n):
                    ab = J[i + 1] - J[i]
                    t = min(max((c - J[i]) @ ab / (ab @ ab), 0), 1)
                    off.append(np.linalg.norm(c - J[i] - ab * t))
                self.bone[n] = int(np.argmin(np.round(off, 3)))
                if p.startswith("Fin"):
                    sd = 1 if c[0] > 0 else -1
                    self.fins[n] = (sd, c - V(sd * h[0], 0, h[2] * 0.6))

    def pose(self, parts, ph, amp=0.9, bend=0.0, fin=0.8):
        yawm = lambda a: np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        M, last = [], 0
        y0 = self.amps[0] * amp * math.sin(ph)
        P = self.J[0] + V(y0, 0, 0)
        for i in range(self.n):
            y1 = self.amps[i + 1] * amp * math.sin(ph - self.lags[i + 1])
            yaw = bend * self.bends[i] + math.atan((y1 - y0) / self.len[i])
            y0 = y1
            Q = yawm(yaw)
            if i:
                d = yaw - last
                P = P - Q @ self.unit[i] * self.tuck[i] * d * d / (abs(d) + 0.05)
            last = yaw
            M.append((Q, P - Q @ self.J[i]))
            P = Q @ self.J[i + 1] + M[-1][1]
        out = {}
        C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)  # Blender -> Roblox
        for n, g in parts.items():
            Q, t = M[self.bone[n]]
            if n in self.fins:
                sd, p = self.fins[n]
                a, k = fin * 3, 1.2 - 0.55 * amp
                x, z = 0.15 * k * math.cos(a), sd * 0.3 * k * math.sin(a)
                F = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]]) @ np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
                t = Q @ (p - F @ p) + t
                Q = Q @ F
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = C.T @ Q @ C, C.T @ t
            out[n] = g.xf(m)
        return out


# ------------------------------------------------------------------------------- the fish
CLOCK = V(0, -0.075, 0.055)  # the axle of both clocks
WHEEL = V(0, -1.385, 0.012)  # the axle of the ship's wheel


def scales(b, t0, reach, n, grow, a0=0.0, wide=1.12):
    """a ring of round copper scales lying on the skin, lifting toward the back"""
    out = []
    x = np.linspace(-1, 1, 5)
    for i in range(n):
        dg = a0 + 360 * i / n
        w = 180 / n * wide
        edge = [(-1, 0.0)] + [(math.sin(q * math.pi / 2), 0.50 + 0.50 * math.cos(q * math.pi / 2)) for q in x] + [(1, 0.0)]
        rim = np.array([b.pt(t0 + reach * v, dg + u * w, 1.0 + (grow - 1.0) * (0.35 + 0.65 * v)) for u, v in edge])
        low = np.array([b.pt(t0 + reach * v, dg + u * w, 0.985) for u, v in edge])
        mid = b.pt(t0 + reach * 0.55, dg, 1.0 + (grow - 1.0) * 1.30)
        m, c = len(rim), b.c(t0 + reach * 0.4)
        nn = unit(b.nrm(t0 + reach / 2, dg) + b.back(t0) * 0.10)
        side = [unit(nn + 0.95 * unit(p - mid)) for p in rim]  # a soft swell toward a crisp rim
        out.append(Geo(np.vstack([rim, mid]), np.vstack([side, nn]), [(j, j + 1, m) for j in range(m - 1)] + [(m - 1, 0, m)]))
        out.append(flat(np.vstack([rim, low]), [t for j in range(1, m - 2) for t in ((j, j + 1, m + j + 1), (j, m + j + 1, m + j))], centre=(np.mean(rim, 0) + np.mean(low, 0)) / 2))
    return join(*out)


# the ribs of the sail: (share of the back it grows from, tip y, tip z, how far it bellies forward)
LOBES = [[(0.288, 0.36, 1.04, 0.08), (0.345, 0.20, 1.64, 0.15), (0.410, -0.24, 1.96, 0.20), (0.475, -0.76, 1.84, 0.20), (0.540, -1.10, 1.30, 0.14)],
         [(0.605, -1.27, 1.12, 0.08), (0.690, -1.60, 1.02, 0.09), (0.765, -1.66, 0.62, 0.05)]]


def bez(p, c, q, v):
    return p * (1 - v) ** 2 + c * 2 * v * (1 - v) + q * v * v


def build_lobe(b, rows, split=0.76, m=3):
    """one lobe: its ribs, the points of its edge, and the cloth as (lower part, border)"""
    ribs = []
    for t, y, z, lean in rows:
        p, q = b.pt(t, 90, 0.93), V(0, y, z)
        ribs.append((p, (p + q) / 2 + V(0, lean, 0.04), q, t))
    cols = []
    for i, r in enumerate(ribs):
        cols.append((r[0], r[1], r[2], 0.0))
        if i + 1 == len(ribs):
            break
        q = ribs[i + 1]
        d = q[2] - r[2]
        for u in np.arange(1, m) / m:  # the cloth swells out between two ribs, sideways and over the edge
            puff = math.sin(math.pi * u)
            cols.append((b.pt(r[3] + (q[3] - r[3]) * u, 90, 0.93), r[1] + (q[1] - r[1]) * u, r[2] + d * u + V(0, d[2], -d[1]) * puff * 0.15, puff))
    res = []
    for vs in ((0, 0.42, split), (split, 1.0)):
        side = []
        for sg in (1, -1):
            G = np.array([[bez(p, c, q, v) + V(sg * (0.012 + 0.052 * puff * math.sin(math.pi * min(1, v * 0.9 + 0.1)) ** 0.8), 0, 0) for v in vs] for p, c, q, puff in cols])
            v = G.reshape(-1, 3)
            fs = grid_faces(len(cols), len(vs), False)
            n = smooth(v, fs)
            side.append(Geo(v, n if n[:, 0].sum() * sg > 0 else -n, fs))
        res.append(join(*side))
    return ribs, [c[2] for c in cols], res


def chronosail(f):
    b = Body([(0, 1.10, 0.02), (0, 0.55, 0.055), (0, -0.25, 0.06), (0, -1.0, 0.02), (0, -1.55, 0.01)],
             [(0, 0.15, 0.14, 0.15), (0.07, 0.235, 0.245, 0.225), (0.18, 0.335, 0.375, 0.35), (0.34, 0.39, 0.465, 0.47), (0.48, 0.375, 0.435, 0.465),
              (0.64, 0.265, 0.315, 0.34), (0.78, 0.140, 0.19, 0.195), (0.86, 0.085, 0.13, 0.13), (0.92, 0.064, 0.10, 0.10), (1, 0.054, 0.085, 0.085)], nose=0.05)
    cuts = [0, 0.262, 0.60, 0.745, 0.875, 1.0]
    body(f, b, cuts, HULL, PLATE, first="Head", rings=3, nb=13, nl=7, low=205, poke=0.0, rings0=8)
    seg = lambda t: b.names[b.seg(cuts, t)]
    J = Rig(f.done_copy()).J  # where the swim code will bend it

    def spread(g, tag, rgb, mat=""):
        """hands a piece of the sail to the segments under it, cut upright at the joints"""
        for k in range(len(cuts) - 1):
            if 0 < k < len(cuts) - 2:
                y = -J[k + 1][2]
                on = cut_geo(g, lambda x_, y_, z_: y_ - y + 0.010)[0]  # (the pieces reach a hair into each other)
                g2 = cut_geo(g, lambda x_, y_, z_: y_ - y - 0.010)[1]
            else:
                on, g2 = (None, g) if k == 0 else (g, None)
            if on is not None and len(on.f):
                f.add(f"{b.names[k]}_{tag}", on, rgb, mat)
            g = g2
            if g is None or not len(g.f):
                break

    # ---- the sail: two lobes of cloth, rope ribs, a rope round the edge, a pearl lantern on every rib
    for lobe, rows in enumerate(LOBES):
        ribs, edge, (low, high) = build_lobe(b, rows)
        spread(low, "sail", CLOTH)
        spread(high, "belly", PLATE)
        spread(tube(np.array(edge), 0.021, 4, side=(1, 0, 0), cap=False), "trim", COPPER)
        k = 0.84 if lobe else 1.0
        for i, (p, c, q, _) in enumerate(ribs):
            ln = np.linalg.norm(q - p)
            spread(rope(np.array([bez(p, c, q, v) for v in np.linspace(0, 1, max(6, int(ln / 0.136)))]), 0.047), "trim", COPPER)
            d = unit(unit(q - c) + (V(0, 1.1, 0) if i == 0 and not lobe else V(0, -0.9, -0.2) if i + 1 == len(ribs) else V(0, 0, 0)))
            A = frame(q + d * 0.085 * k, d) @ S(k)
            spread(join(lathe([(0.060, 0.034), (0.001, 0.104)], 6, A), lathe([(0.018, -0.088), (0.052, -0.040)], 6, A)), "trim", COPPER)
            spread(ell(q + d * 0.085 * k, 0.066 * k, 7, 5), "lamp", LAMP, "n")
    # its sign: a copper moon
    spread(both(moon((-0.33, 1.32), 0.29, 0.050, frame((0, 0, 0), (1, 0, 0)), bite=0.60, turn=222, h=0.050, n=13)), "trim", COPPER)

    # ---- the hull: a copper rail where the plates begin, glowing portholes above it
    for k in range(1, len(cuts) - 2):
        t = np.linspace(cuts[k] - 0.012, min(cuts[k + 1], 0.86) - 0.012, 4)
        f.add(f"{b.names[k]}_trim", both(tube(np.array([b.pt(x, -25, 1.005) for x in t]), np.interp(t, [0.3, 0.95], [0.032, 0.015]), 4, cap=False)), COPPER)
    for t, r in ((0.632, 0.050), (0.678, 0.043), (0.719, 0.036)):
        M = frame(b.pt(t, 6, 1.0), b.nrm(t, 6))
        f.add(f"{seg(t)}_trim", both(lathe([(r * 1.36, -0.02), (r * 1.22, r * 0.34), (r * 0.80, r * 0.10)], 11, M, soft=80)), COPPER)
        f.add(f"{seg(t)}_glow", both(dome((0, 0, 1), 1, 60, 10, 1).xf(M @ S(r * 0.95, r * 0.95, r * 0.35))), CORAL, "n")

    # ---- the moon-tide clock, one on each flank: a brass drum through the hull
    clock(f, seg(0.44))

    # ---- the head
    face(f, b)

    # ---- the tail: a crescent moon behind a ship's wheel
    last = b.names[-1]
    s = np.concatenate([np.linspace(-1, -0.1, 7), np.linspace(0.1, 1, 7)])
    fr = np.stack([s * 0, -1.45 - 0.82 * np.abs(s) ** 1.9, 0.01 + 1.02 * np.sign(s) * np.abs(s) ** 0.92], 1)
    rr = np.stack([s * 0, -1.83 - 0.49 * np.abs(s) ** 2.8, 0.01 + 1.02 * np.sign(s) * np.abs(s) ** 1.12], 1)
    for (q0, q1, w0, w1), tag, col in (((0.0, 0.62, 0.030, 0.046), "tail", HULL), ((0.62, 1.0, 0.046, 0.0), "belly", PLATE)):
        for sg in (1, -1):
            G = np.array([[fr[i] + (rr[i] - fr[i]) * q + V(sg * w * (1 - abs(s[i]) ** 2) + sg * 0.002, 0, 0) for q, w in ((q0, w0), ((q0 + q1) / 2, (w0 + w1) / 2 + 0.006), (q1, w1))] for i in range(len(s))])
            v = G.reshape(-1, 3)
            fs = grid_faces(len(s), 3, False)
            n = smooth(v, fs)
            f.add(last if tag == "tail" else f"{last}_{tag}", Geo(v, n if n[:, 0].sum() * sg > 0 else -n, fs), col)
    f.add(f"{last}_trim", tube(fr, 0.056 * (1 - np.abs(s) ** 1.6 * 0.70), 5, side=(1, 0, 0)), COPPER)
    for e in (0, -1):
        d = unit(fr[e] - fr[1 if e == 0 else -2])
        f.add(f"{last}_glow", ell((0, 0, 0), (0.040, 0.040, 0.090), 6, 5).xf(frame(fr[e] + d * 0.05, d)), CORAL, "n")
    wheel(f)

    # ---- fins: oars for the sides, a keel behind the belly
    root = b.pt(0.355, -48, 0.90)
    out, back = unit(V(0.62, -0.62, -0.52)), unit(V(-0.10, -0.80, 0.55))
    g = fan(root, out, back, np.linspace(-6, 40, 5), [0.98, 0.92, 0.74, 0.55, 0.38], width=0.20, notch=0.97, th=0.040, web=0.6, curl=0.16)
    d = unit(out * math.cos(rad(-6)) + back * math.sin(rad(-6)))
    sd = -out * math.sin(rad(-6)) + back * math.cos(rad(-6))
    base = root - back * 0.10
    lead = tube(np.array([bez(base, base + d * 0.98 * 0.55 - sd * 0.16 * 0.98, base + d * 0.98, v) for v in np.linspace(0, 1, 6)]), np.linspace(0.044, 0.014, 6), 5)
    g, lead = samebox(g, lead)
    for x, col in ((g, PLATE), (lead, COPPER)):
        f.add("Fin_pectoral_R", x, col)
        f.add("Fin_pectoral_L", x.mirror(), col)
    k = [(b.pt(t, 270, 0.9), b.pt(t, 270, 0.9) + V(0, -h * 0.95, -h), None) for t, h in ((0.625, 0.40), (0.660, 0.33), (0.695, 0.22), (0.725, 0.12))]
    f.add(f"{seg(0.67)}_belly", fb.fin([(p, q) for p, q, _ in k], V(1, 0, 0), th=0.035, notch=0.95), PLATE)
    f.add(f"{seg(0.67)}_trim", tube(np.array([k[0][0], (k[0][0] + k[0][1]) / 2, k[0][1]]), [0.034, 0.028, 0.012], 6), COPPER)


def clock(f, nm):
    M = frame(CLOCK, (1, 0, 0))  # local x = toward the nose, y = up, z = out
    face_z = 0.392

    def disc(r, z, x=0, y=0, n=12, a0=0, a1=360):
        t = np.radians(np.linspace(a0, a1, n + 1))
        v = [(x, y, z)] + [(x + math.cos(q) * r, y + math.sin(q) * r, z) for q in t]
        return flat(v, [(0, i, i + 1) for i in range(1, n + 1)], out=V(0, 0, 1)).xf(M)
    f.add(f"{nm}_trim", both(lathe([(0.372, 0.17), (0.372, 0.388), (0.336, 0.436), (0.287, 0.388)], 36, M, soft=30)), COPPER)
    a = np.linspace(0, TAU, 33)
    ring = lambda r: np.stack([np.cos(a) * r, np.sin(a) * r], 1)
    f.add(f"{nm}_face", both(strip(ring(0.214), ring(0.292), face_z + 0.010, M)), PEARL)
    # the night sky is a part of its own on each side: the cutscene finds the axle of the hands by "Dial"
    sky = disc(0.224, face_z, 0, 0, 32)
    f.add(f"{nm}_trim", both(lathe([(0.230, face_z + 0.008), (0.208, face_z + 0.020)], 32, M)), COPPER)
    # twelve hours: bars, and the four quarters of the moon at 12, 3, 6 and 9
    marks = []
    for i in range(12):
        x = TAU * i / 12
        c = V(math.sin(x), math.cos(x)) * 0.254
        A = M @ T(c[0], c[1], 0) @ R("z", -math.degrees(x))
        if i % 3:
            marks.append(strip([(-0.010, -0.025), (0.010, -0.025)], [(-0.010, 0.025), (0.010, 0.025)], face_z + 0.019, A))
    f.add(f"{nm}_glow", both(join(*marks)), CORAL, "n")
    q4 = ((0, 0.254), (0.254, 0), (0, -0.254), (-0.254, 0))
    sky = join(sky, *[disc(0.030, face_z + 0.018, x, y) for x, y in q4])
    f.add("Dial1", sky, NIGHT)
    f.add("Dial2", sky.mirror(), NIGHT)
    f.add(f"{nm}_lamp", both(join(disc(0.022, face_z + 0.026, *q4[0]), disc(0.022, face_z + 0.026, *q4[1], 8, -90, 90), disc(0.022, face_z + 0.026, *q4[3], 8, 90, 270))), LAMP, "n")
    # the sea in the lower half, in two waves, with a line of foam
    x = np.linspace(-1, 1, 17)

    def sea(r, y0, amp, n, ph, z, tag, rgb, mat="", th=None):
        xx = x * math.sqrt(r * r - y0 * y0) * 0.995
        top = y0 + amp * np.sin(x * math.pi * n + ph) * (1 - x ** 6)
        lo = -np.sqrt(np.maximum(r * r - xx ** 2, 0)) if th is None else top - th
        f.add(f"{nm}_{tag}", both(strip(np.stack([xx, lo], 1), np.stack([xx, top], 1), z, M)), rgb, mat)
    sea(0.206, -0.015, 0.018, 2.5, 0.4, face_z + 0.007, "sail", CLOTH)
    sea(0.206, -0.075, 0.020, 2.0, 2.2, face_z + 0.014, "belly", PLATE)
    sea(0.206, -0.075, 0.020, 2.0, 2.2, face_z + 0.020, "face", PEARL, th=0.012)
    # the moon
    f.add(f"{nm}_lamp", both(moon((-0.046, 0.104), 0.090, face_z + 0.006, M, bite=0.70, turn=205, h=0.020)), LAMP, "n")
    # the hands: a long one with a ring in it, a short leaf
    def hand(ang, ln, w, hole):
        A = M @ R("z", -ang)
        z0, z1 = face_z + 0.026, face_z + 0.040
        p = [plate([(-w * 0.55, -0.055), (w * 0.55, -0.055), (w * 0.8, 0.0), (w * 0.5, ln * 0.62), (-w * 0.5, ln * 0.62), (-w * 0.8, 0.0)], z0, z1, A)]
        if hole:
            p += [torus(0.022, 0.0085, A @ T(0, ln * 0.62 + 0.020, (z0 + z1) / 2 + 0.002), 9, 4)]
            p += [plate([(-w * 0.75, ln * 0.62 + 0.040), (w * 0.75, ln * 0.62 + 0.040), (0, ln)], z0, z1, A)]
        else:
            p += [plate([(-w * 0.5, ln * 0.60), (w * 0.5, ln * 0.60), (w * 1.25, ln * 0.70), (w * 0.9, ln * 0.84), (0, ln * 1.04), (-w * 0.9, ln * 0.84), (-w * 1.25, ln * 0.70)], z0, z1, A)]
        return balanced(join(*p), CLOCK)
    for (ang, ln, w, hole), r_, l_ in (((58, 0.205, 0.020, True), "Hand1", "Hand3"), ((222, 0.150, 0.026, False), "Hand2", "Hand4")):
        g = hand(ang, ln, w, hole)
        f.add(r_, g, CORAL, "n")
        f.add(l_, g.mirror(), CORAL, "n")
    f.add(f"{nm}_trim", both(lathe([(0.030, face_z), (0.030, face_z + 0.044), (0.001, face_z + 0.057)], 10, M)), COPPER)


def wheel(f):
    M = frame(WHEEL, (1, 0, 0))
    w = 0.114
    p = [lathe([(0.205, -w), (0.248, -w), (0.268, 0), (0.248, w), (0.205, w), (0.205, -w)], 22, M, soft=20)]
    for i in range(8):
        A = M @ R("z", 45 * i)
        p.append(tube(np.array([(0.255, 0, 0), (0.300, 0, 0), (0.345, 0, 0), (0.380, 0, 0)]), [0.021, 0.023, 0.037, 0.004], 5, cap=False).xf(A))
        for s in (1, -1):
            p.append(tube(np.array([(0.05, 0, s * w * 0.80), (0.215, 0, s * w * 0.80)]), [0.022, 0.017], 4, cap=False).xf(A))
    for s in (M, M @ R("y", 180)):
        p.append(lathe([(0.075, 0.05), (0.075, w * 1.02), (0.001, w * 1.40)], 9, s))
    f.add("Cog1", balanced(join(*p), WHEEL), COPPER)


def face(f, b):
    # the spyglass bill: three brass-bound tubes that slide into each other
    H = T(0, 1.00, 0.055) @ R("x", 2.5) @ AHEAD
    f.add("Sword", join(lathe([(0.150, 0.0), (0.128, 0.16), (0.118, 0.44)], 14, H), lathe([(0.088, 0.44), (0.080, 0.76)], 12, H)), HULL)
    bands = [lathe([(0.118, z0), (r, z0 + 0.012), (r, z1 - 0.012), (r * 0.72, z1)], 12, H, soft=30) for r, z0, z1 in ((0.158, 0.12, 0.19), (0.146, 0.41, 0.48), (0.108, 0.72, 0.785))]
    f.add("Head_trim", join(*bands, lathe([(0.064, 0.74), (0.054, 0.95), (0.024, 1.24)], 10, H)), COPPER)
    f.add("Head_glow", lathe([(0.030, 1.225), (0.036, 1.245), (0.001, 1.40)], 8, H), CORAL, "n")
    # lower jaw and a small sure smile
    f.add("Head_belly", tube(curve([(0, 0.84, -0.17), (0, 1.12, -0.135), (0, 1.44, -0.076)], 7), [0.110, 0.158, 0.146, 0.118, 0.088, 0.052, 0.008], 8, side=(1, 0, 0), flatten=0.60), PLATE)
    sm = [V(-0.012, 1.44, -0.066), V(-0.082, 1.27, -0.060), V(-0.136, 1.12, -0.056), *[b.pt(t, d, 1.015) for t, d in ((0.045, 205), (0.090, 205), (0.135, 203), (0.170, 194))]]
    f.add("Mouth", both(tube(curve(sm, 10), 0.013, 4, cap=False)), INK)
    # eyes behind brass portholes: a coral iris round a pupil cut like a cog
    p, o = b.pt(0.135, 24, 0.88), unit(V(0.90, 0.38, 0.16))
    E = frame(p, o) @ S(0.170, 0.170, 0.120)
    g = V(0.06, 0.0, 1)
    cog = []
    for r in (0.0, 1.0):
        cog += [frame((0, 0, 0), g)[:3, :3] @ (V(math.sin(q) * math.cos(a), math.sin(q) * math.sin(a), math.cos(q)) * 1.045) for i, a in enumerate(np.arange(36) * TAU / 36) for q in (r * rad(29 if i % 4 in (0, 1) else 24.5),)]
    cog = np.array(cog)
    lid = fb.lidgeo(62 - 78 * 0.27, 100, 1.09).xf(R("z", -14))
    for piece, q, col, mt in (("Eye", join(ringdome((0, 0, 1), 0.992, 50, 65, 22), ringdome((0, 0, 1), 0.992, 65, 80, 22)), WHITE, ""), ("Eye_iris", join(dome(g, 1.018, 24, 24, 1), ringdome(g, 1.018, 24, 51, 24)), CORAL, "n"), ("Pupil", Geo(cog, cog, [(0, 36 + i, 36 + (i + 1) % 36) for i in range(36)]), INK, ""),
                              ("Pupil", ringdome(g, 1.032, 47.0, 52.5, 24), INK, ""), ("Eye_shine", join(dome(g + V(0.30, 0.36, 0), 1.065, 11.5, 12, 1), dome(g + V(-0.27, -0.29, 0), 1.060, 6, 8, 1)), WHITE, "n"), ("Head", lid, HULL, "")):
        f.add(piece, both(q.xf(E)), col, mt)
    G = frame(p + o * 0.030, o)
    f.add("Head_trim", both(lathe([(0.216, -0.120), (0.222, 0.010), (0.190, 0.036), (0.162, 0.018), (0.150, -0.030)], 24, G, soft=70)), COPPER)
    f.add("Head_trim", both(join(*[dome((0, 0, 1), 1, 80, 6, 1).xf(G @ T(math.cos(x) * 0.186, math.sin(x) * 0.186, 0.030) @ S(0.020)) for x in (np.arange(8) + 0.5) * TAU / 8])), COPPER)
    # the gorget: two rows of copper scales over the gills
    f.add("Head_trim", join(scales(b, 0.232, 0.062, 12, 1.075, 90 + 15), scales(b, 0.190, 0.062, 12, 1.115, 90)), COPPER)
    # light from inside shows between the last scales
    a = np.linspace(0, 360, 23)
    v = np.array([b.pt(t, q, g) for t, g in ((0.270, 1.035), (0.303, 1.014)) for q in a])
    fs = grid_faces(2, 23, False)
    f.add("Head_glow", Geo(v, smooth(v, fs, v * V(0, 1, 0) + V(0, 0, 0.05)), fs), CORAL, "n")


def done_copy(self):
    g = Fish(self.name)
    g.parts = {k: list(v) for k, v in self.parts.items()}
    return g.done().parts


Fish.done_copy = done_copy


# ------------------------------------------------------------------------------- output
def make():
    LOD[0] = 1.0
    fb.few.__defaults__ = (3,)  # thin things may have fewer sides here
    f = Fish(FISH, cam=-52, tilt=14)
    chronosail(f)
    f.done()
    f.parts = {nm: clean(g) for nm, g in f.parts.items()}
    return f


# name: (azimuth, tilt, width / height, middle, width in studs) - no middle = the whole fish
VIEWS = {"side": (-90, 3, 1.6), "front": (-8, 6, 0.8), "quarter": (-50, 16, 1.3), "back": (-140, 22, 1.3), "top": (-90, 80, 1.6), "left": (90, 3, 1.6),
         "eye": (-74, 5, 1.6, (0.3, 0.80, 0.12), 1.05), "clock": (-90, 2, 1.0, tuple(CLOCK), 0.92), "wheel": (-75, 12, 1.0, tuple(WHEEL), 1.2), "sailtop": (-80, 8, 1.4, (0, -0.2, 1.3), 1.9),
         "far": (-90, 3, 1.6)}


def tiles():
    import bpy
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (640, 480), 10 if quick else 20)
    cam.data.sensor_fit = "HORIZONTAL"
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 24
    f = make()
    report(f)
    suffix = ""
    rest = {k: Geo(g.v.copy(), g.n.copy(), g.f.copy()) for k, g in f.parts.items()}
    if arg("pose"):
        ph, _, bend = arg("pose").partition(",")
        f.parts = Rig(rest).pose(rest, float(ph), 0.9, float(bend or 0))
        suffix = "_pose" + (arg("tag") or "")
    to_scene(bpy, f)
    pts = np.concatenate([g.v for g in f.parts.values()])
    for v in (arg("views") or "side+front+quarter+eye+clock").split("+"):
        az, ti, asp, *close = VIEWS[v]
        w = int((640 if quick else 1300 if v == "side" else 1000) * min(1, asp / 1.3))
        sc.render.resolution_x, sc.render.resolution_y = w, int(w / asp)
        if v == "far":  # 150 studs away on a small screen
            sc.render.resolution_x, sc.render.resolution_y = 80, 50
        fb.aim(bpy, cam, pts, az, ti, asp)
        if close:
            from mathutils import Vector
            d = cam.rotation_euler.to_quaternion()
            cam.location = Vector(close[0]) + d @ Vector((0, 0, 60))
            cam.data.ortho_scale = close[1]
        sc.render.filepath = os.path.join(TILES, v + suffix + ".png")
        bpy.ops.render.render(write_still=True)


def report(f):
    n, tr, lo, hi = stats(f)
    print(f"{FISH}: {n} parts, {tr} triangles, size {np.round(hi - lo, 2)}" + ("   <<<<<< OVER" if n > MAXPARTS or tr >= MAXTRIS else ""))
    if "list" in sys.argv:
        for nm in sorted(f.parts, key=lambda k: -len(f.parts[k].f)):
            print(f"   {len(f.parts[nm].f):5d}  {nm}")
    r = Rig(f.parts)
    print("   joints at y:", [round(-float(j[2]), 3) for j in r.J])
    on = {k.split("__")[0]: v for k, v in r.bone.items()}
    print("   rides on bone:", {k: v for k, v in on.items() if k.startswith(("Hand", "Dial", "Cog", "Fin"))})
    assert all(on[k] == 1 for k in ("Hand1", "Hand2", "Hand3", "Hand4", "Dial1", "Dial2")) and on["Cog1"] == len(r.J) - 2, "a turning piece rides on the wrong segment"
    for nm, c in (("Hand1", CLOCK), ("Hand2", CLOCK), ("Hand3", CLOCK), ("Hand4", CLOCK), ("Dial1", CLOCK), ("Dial2", CLOCK), ("Cog1", WHEEL)):
        g = next(g for k, g in f.parts.items() if k.startswith(nm + "__"))
        off = ((g.v.min(0) + g.v.max(0)) / 2 - c)[1:]
        assert np.abs(off).max() < 1e-4, (nm, off)


def export():
    import bpy
    f = make()
    report(f)
    n, tr, lo, hi = stats(f)
    assert n <= MAXPARTS and tr < MAXTRIS, (n, tr)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    to_scene(bpy, f, 0.0)
    parts = {}
    for nm in sorted(f.parts):
        g = f.parts[nm]
        a, b = g.v.min(0), g.v.max(0)
        tok = token(nm)
        parts[nm] = {"piece": nm.split("__c")[0], "color": nm.split("__c")[1][:6], "token": tok, "material": {"n": "Neon", "g": "Glass"}.get(tok, "SmoothPlastic"),
                     "transparency": int(tok[1:]) / 100 if tok[:1] == "t" else 0.25 if tok == "g" else 0,
                     "at": fb.rbx((a + b) / 2), "size": [round(float(x), 4) for x in (b - a)[[0, 2, 1]]], "tris": len(g.f)}
    man = {FISH: {"rarity": RARITY[FISH], "view": f.view, "baseSize": 6, "bbox": {"min": fb.rbx((lo[0], hi[1], lo[2])), "max": fb.rbx((hi[0], lo[1], hi[2]))}, "tris": tr, "partCount": n,
                  "clock": {"right": ["Hand1", "Hand2"], "left": ["Hand3", "Hand4"], "dials": ["Dial1", "Dial2"], "axle": fb.rbx(CLOCK), "axis": "X"}, "cog": {"piece": "Cog1", "axle": fb.rbx(WHEEL), "axis": "X"}, "parts": parts}}
    for m in bpy.data.materials:
        m.use_backface_culling = True
    models = os.path.join(ROOT, "models")
    bpy.context.preferences.filepaths.save_version = 0
    # (one fish, 45 meshes: no need for the _1 / _2 files the bigger batches are split into)
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, NAME + ".glb"), export_format="GLB", export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, NAME + ".blend"), compress=True)
    note = "Roblox space (x, y up, nose toward -Z), every fish around its own origin; in the .glb fish number k (in this order) is moved k * spacing along x"
    with open(os.path.join(models, NAME + "_manifest.json"), "w", encoding="utf8", newline="\n") as h:
        json.dump({"note": note, "spacing": SPACING, "fish": man}, h, separators=(",", ":"))
    write_import(man, os.path.join(models, NAME + "_import.luau"))
    print("exported", n, "parts,", tr, "triangles")


def write_import(man, path):
    """fb.write_import with this batch's names, and the see-through token"""
    was = fb.IMPORT_LUAU
    lua = was

    def swap(a, b):
        nonlocal lua
        assert a in lua, a
        lua = lua.replace(a, b)
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch6.py (export). Puts the Chronosail into the game.")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 6")
    swap("fish replaced (the old ones are in ServerStorage.FishModelsOld)", "fish put into FishModels (a replaced one is in ServerStorage.FishModelsOld)")
    swap('np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0', 'np.Transparency = if piece:find("__g", 1, true) then 0.25 else (tonumber(piece:match("__t(%d+)$")) or 0) / 100 -- (__tNN = see-through plastic)')
    fb.IMPORT_LUAU = lua
    try:
        fb.write_import(man, path)
    finally:
        fb.IMPORT_LUAU = was


def sheet():
    """puts the finished tiles together on a dusk and a mid-blue background (plain Python with Pillow)"""
    from PIL import Image, ImageDraw, ImageFont
    dusk, blue = ((58, 28, 110), (236, 120, 70)), ((70, 160, 225), (24, 96, 170))
    W = 1920
    im = Image.new("RGB", (W, 1120 + 760 + 760 + 640))

    def put(name, x, y, w, h, bg, pad=0.04):
        t = np.linspace(0, 1, h)[:, None, None]
        p = np.repeat(np.array(bg[0])[None, None] * (1 - t) + np.array(bg[1])[None, None] * t, w, 1).astype("uint8")
        p = Image.fromarray(p).convert("RGBA")
        a = Image.open(os.path.join(TILES, name + ".png")).convert("RGBA")
        close = len(VIEWS[name]) > 3  # close-ups fill their frame, whole fish keep a margin
        k = max(w / a.width, h / a.height) if close else min(w * (1 - pad) / a.width, h * (1 - pad) / a.height)
        a = a.resize((round(a.width * k), round(a.height * k)), Image.LANCZOS)
        p.alpha_composite(a.crop((max(0, (a.width - w) // 2), max(0, (a.height - h) // 2), max(0, (a.width - w) // 2) + min(w, a.width), max(0, (a.height - h) // 2) + min(h, a.height))), (max(0, (w - a.width) // 2), max(0, (h - a.height) // 2)))
        im.paste(p.convert("RGB"), (x, y))
    put("side", 0, 0, 1920, 1120, dusk)
    put("quarter", 0, 1120, 1120, 760, blue)
    put("front", 1120, 1120, 800, 760, blue)
    put("eye", 0, 1880, 1160, 760, dusk)
    put("clock", 1160, 1880, 760, 760, blue)
    put("back", 0, 2640, 1000, 640, dusk)
    put("wheel", 1000, 2640, 920, 640, blue)
    ImageDraw.Draw(im).text((40, 30), FISH, font=ImageFont.truetype("arialbd.ttf", 44), fill="white", stroke_width=3, stroke_fill=(30, 14, 60))
    path = os.path.join(ROOT, "previews", f"{NAME}_{FISH}.png")
    im.save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
