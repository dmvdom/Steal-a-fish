"""Fish batch 8b: reef fish and hunters, 16 collectable fish rebuilt from scratch in the smooth, realistic style:
Damselfish, Sand Dollar Fish, Glass Shrimp Fry, Bluegill, Angelfish, Butterflyfish, Lionfish, Mandarin Dragonet,
Parrotfish, Triggerfish, Pufferfish, Porcupinefish, Sea Urchin Puff, Flounder, Barracuda, Swordfish.
Uses the toolkit of fish_batch4.py / 5c and their rules: objects are "<Fish>--<Piece>__c<RRGGBB>[__n|__tNN]", nose
toward +Y, Z up, Spine segments that the swim code bends. New here:
  * Hull: a body given by its real side-view outline (back line, belly line) and its width seen from above
  * Maker.put(): takes ANY piece of skin or fin, cuts it exactly at the joints of the spine and along the edges of its
    markings (exact curves, not triangles), and files the bits under the right segment and colour. So markings are the
    skin itself, fins cross joints without tearing, and everything of one colour in one segment is one part.
  * web(): fins with raised rays, thick where they grow out of the body and sharp at the edge
  * swim(): a copy of the spine part of client/Animator.luau, to look at the bent fish without Roblox

    python assets/blender/run_slot.py fish_batch8b.py export                 .glb, .blend, manifest, import script
    python assets/blender/run_slot.py fish_batch8b.py tiles [only=Lionfish,Barracuda] [quick] [views=a+s+f+t+k+m]   (k, m = swimming)
    python assets/blender/fish_batch8b.py sheet                              puts the tiles together (needs Pillow)
"""
import json
import math
import os
import random
import re
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fish_batch4 as fb  # noqa: E402
import fish_batch5c as fc  # noqa: E402
from fish_batch4 import INK, LOD, SPACING, T, TAU, V, WHITE, Fish, Geo, R, S, arg, dome, ell, frame, grid_faces, mix, rad, shade, smooth, stats, unit  # noqa: E402
from fish_batch5c import clean, token, wire  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
TILES = os.path.join(os.environ.get("FB8B_TMP") or os.path.join(os.environ.get("TEMP", "/tmp"), "fb8b"), "tiles")
NAME = "FishBatch8b"
LIMITS = {"Common": (16, 2500), "Uncommon": (20, 3000), "Rare": (26, 4000), "Epic": (32, 5000), "Legendary": (40, 7000)}
RARITY = {}
ALL = {}


def fish(name, rarity, **kw):
    def deco(fn):
        ALL[name] = (fn, kw)
        RARITY[name] = rarity
        return fn
    return deco


# ------------------------------------------------------------------------------- skin that can be cut
class Skin(Geo):
    """a Geo whose points also know where on a fin they are (uv = along the root, out to the edge)"""

    def __init__(self, v, n, f, uv=None):
        super().__init__(v, n, f)
        self.uv = np.zeros((len(self.v), 2)) if uv is None else np.asarray(uv, float).reshape(-1, 2)

    def xf(self, m):
        g = super().xf(m)
        return Skin(g.v, g.n, g.f, self.uv)


def as_skin(g):
    return g if isinstance(g, Skin) else Skin(g.v, g.n, g.f)


def join(*gs):
    gs = [as_skin(g) for g in gs]
    k = np.cumsum([0] + [len(g.v) for g in gs])
    return Skin(np.concatenate([g.v for g in gs]), np.concatenate([g.n for g in gs]), np.concatenate([g.f + o for g, o in zip(gs, k)]), np.concatenate([g.uv for g in gs]))


def both(g):
    return join(g, as_skin(g).mirror())


def cut(g, h, snap=0.10):
    """(where h > 0, the rest). h takes a namespace with x, y, z, u, w and should be roughly a distance.
    The edge follows h itself, not the triangles; it may move by `snap` of a triangle to run through its corners."""
    v, n, uv, f = g.v, g.n, g.uv, g.f

    def ev(p, q):
        return np.broadcast_to(np.asarray(h(SimpleNamespace(x=p[:, 0], y=p[:, 1], z=p[:, 2], u=q[:, 0], w=q[:, 1])), float), (len(p),)) + 1e-9
    H = ev(v, uv)
    sg = np.where(np.abs(H) < 1e-6, 0, np.sign(H))
    if snap:  # corners that lie almost on the edge count as on it
        near = np.zeros(len(v), bool)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = f[:, i], f[:, j]
            t = np.abs(H[a]) / np.maximum(np.abs(H[a]) + np.abs(H[b]), 1e-12)
            x = sg[a] != sg[b]
            near[a[x & (t < snap)]] = True
            near[b[x & (t > 1 - snap)]] = True
        # the same place must get the same answer in every triangle
        key = np.unique(np.round(v, 5), axis=0, return_inverse=True)[1].reshape(-1)
        hit = np.zeros(key.max() + 1, bool)
        hit[key[near]] = True
        sg = np.where(hit[key], 0, sg)
    s = sg[f]
    pos, neg = (s > 0).sum(1), (s < 0).sum(1)
    flat_ = (pos == 0) & (neg == 0)
    mid = ev(v[f].mean(1), uv[f].mean(1)) > 0
    on, off = [f[((neg == 0) & ~flat_) | (flat_ & mid)]], [f[((pos == 0) & ~flat_) | (flat_ & ~mid)]]

    def crossing(a, b):
        """new points where the edge of the marking crosses a..b (the same from both sides of an edge)"""
        nonlocal v, n, uv
        pa, pb = np.round(v[a], 6), np.round(v[b], 6)
        d = pa - pb
        k = np.argmax(d != 0, 1)
        turn = d[np.arange(len(a)), k] > 0
        a, b = np.where(turn, b, a), np.where(turn, a, b)
        up = sg[b] > 0
        lo, hi = np.zeros(len(a)), np.ones(len(a))
        for _ in range(10):
            x = (lo + hi) / 2
            q = (ev(v[a] + (v[b] - v[a]) * x[:, None], uv[a] + (uv[b] - uv[a]) * x[:, None]) > 0) == up
            lo, hi = np.where(q, lo, x), np.where(q, x, hi)
        x = np.clip((lo + hi) / 2, 0.03, 0.97)[:, None]
        at = len(v) + np.arange(len(a))
        v, uv = np.vstack([v, v[a] + (v[b] - v[a]) * x]), np.vstack([uv, uv[a] + (uv[b] - uv[a]) * x])
        q = n[a] * (1 - x) + n[b] * x
        n = np.vstack([n, q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)])
        return at
    t = f[(pos == 1) & (neg == 1)]  # one corner on the edge: two halves
    if len(t):
        k = np.argmax(sg[t] == 0, 1)
        i = np.arange(len(t))
        o, a, b = t[i, k], t[i, (k + 1) % 3], t[i, (k + 2) % 3]
        m = crossing(a, b)
        A, B = np.stack([o, a, m], 1), np.stack([o, m, b], 1)
        up = (sg[a] > 0)[:, None]
        on.append(np.where(up, A, B)), off.append(np.where(up, B, A))
    for one, lone, rest in ((1, on, off), (-1, off, on)):
        t = f[((pos == 1) & (neg == 2)) if one > 0 else ((neg == 1) & (pos == 2))]
        if not len(t):
            continue
        k = np.argmax(sg[t] == one, 1)  # the corner that is alone on its side
        i = np.arange(len(t))
        a, b, c = t[i, k], t[i, (k + 1) % 3], t[i, (k + 2) % 3]
        p, q = crossing(a, b), crossing(a, c)
        lone.append(np.stack([a, p, q], 1))
        rest += [np.stack([p, b, c], 1), np.stack([p, c, q], 1)]
    return Skin(v, n, np.vstack(on), uv), Skin(v, n, np.vstack(off), uv)


WALL = [40.0]  # how much the edge of a marking is worth when triangles are saved


def thin_out(v, n, f, label, goal):
    """Fewer triangles where the skin is flat: collapses edges (cheapest first, quadric error) until `goal` are left.
    Edges between two labels (colours, segments) only shrink along themselves, so markings and joints stay closed."""
    key = np.round(v, 5)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    nn = np.zeros((len(first), 3))
    np.add.at(nn, inv, n)
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
    v, f = v[first], inv[f]
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    f, label = f[ok], np.asarray(label)[ok]
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    bad = np.sum(fn * nn[f].sum(1), 1) < 0
    f[bad] = f[bad][:, ::-1]
    fn[bad] *= -1
    area = np.linalg.norm(fn, axis=1)
    fn /= np.maximum(area, 1e-12)[:, None]
    Q = np.zeros((len(v), 4, 4))
    pl = np.hstack([fn, -np.sum(fn * v[f[:, 0]], 1)[:, None]])
    K = pl[:, :, None] * pl[:, None, :] * (area > 1e-9)[:, None, None]
    for k in range(3):
        np.add.at(Q, f[:, k], K)
    F = {i: tuple(map(int, t)) for i, t in enumerate(f)}
    at = [set() for _ in v]
    for i, t in F.items():
        for a in t:
            at[a].add(i)

    def rim(u):
        """neighbours over an edge between two labels, or an open edge"""
        c = {}
        for i in at[u]:
            for w in F[i]:
                if w != u:
                    c.setdefault(w, []).append(label[i])
        return {w for w, l in c.items() if len(l) != 2 or l[0] != l[1]}, set(c)
    for i, t in F.items():  # walls along the edges of the markings, so they keep their shape
        for a, b, o in ((t[0], t[1], t[2]), (t[1], t[2], t[0]), (t[2], t[0], t[1])):
            sh = [label[j] for j in at[a] & at[b]]
            if len(sh) != 2 or sh[0] != sh[1]:
                m = np.cross(v[b] - v[a], fn[i])
                m /= max(np.linalg.norm(m), 1e-9)
                p = np.append(m, -m @ v[a])
                k = np.outer(p, p) * WALL[0]
                Q[a] += k
                Q[b] += k
    import heapq
    ver = [0] * len(v)
    heap = []

    def push(u):
        r, ring = rim(u)
        if len(r) not in (0, 2):
            return
        for w in (r or ring):
            p = np.append(v[w], 1)
            d = math.sqrt(max(p @ Q[u] @ p, 0)) + 0.012 * (1 - nn[u] @ nn[w]) + 0.006 * np.linalg.norm(v[u] - v[w]) ** 2
            heapq.heappush(heap, (d, u, w, ver[u], ver[w]))
    for u in range(len(v)):
        if at[u]:
            push(u)
    while len(F) > goal and heap:
        d, u, w, a, b = heapq.heappop(heap)
        if a != ver[u] or b != ver[w] or not at[u]:
            continue
        ru, ringu = rim(u)
        rw, ringw = rim(w)
        if ru and (ru - {w}) & rw:  # a small marking must not vanish
            continue
        shared = at[u] & at[w]
        if len(ringu & ringw) != len(shared) or len(shared) != 2:
            continue
        good = True
        for i in at[u] - shared:
            t = [w if x == u else x for x in F[i]]
            q = np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]])
            ln = np.linalg.norm(q)
            e = max(np.sum((v[t[0]] - v[t[1]]) ** 2), np.sum((v[t[1]] - v[t[2]]) ** 2), np.sum((v[t[2]] - v[t[0]]) ** 2))
            if ln < 0.09 * e:  # a sliver: only when it was no better before
                o = F[i]
                g0 = np.linalg.norm(np.cross(v[o[1]] - v[o[0]], v[o[2]] - v[o[0]])) / max(np.sum((v[o[0]] - v[o[1]]) ** 2), np.sum((v[o[1]] - v[o[2]]) ** 2), np.sum((v[o[2]] - v[o[0]]) ** 2))
                if ln < 0.02 * e or ln < 0.8 * g0 * e:
                    good = False
                    break
            if q @ (nn[t[0]] + nn[t[1]] + nn[t[2]]) < 0.72 * 3 * ln * 0.8:
                good = False
                break
        if not good:
            continue
        for i in shared:
            for x in F[i]:
                at[x].discard(i)
            del F[i]
        for i in list(at[u]):
            F[i] = tuple(w if x == u else x for x in F[i])
            at[w].add(i)
        at[u] = set()
        Q[w] += Q[u]
        ver[u] += 1
        ver[w] += 1
        push(w)
        for x in {x for i in at[w] for x in F[i]} - {w}:
            ver[x] += 1
            push(x)
    ids = sorted(F)
    return v, nn, np.array([F[i] for i in ids]), label[ids]


# where a marking lies: functions of a point, > 0 inside, seen from the side (y along the fish, z up)
def spl(pts, n=160):
    """a curve through the points (centripetal, so no loops between close points)"""
    p = np.asarray(pts, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    k = np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(p, axis=0), axis=1), 1e-6) ** 0.5)])
    out = []
    for i in range(1, len(p) - 2):
        t0, t1, t2, t3 = k[i - 1:i + 3]
        t = np.linspace(t1, t2, max(4, n // (len(p) - 3)))[:, None]
        a1, a2, a3 = ((t1 - t) * p[i - 1] + (t - t0) * p[i]) / (t1 - t0), ((t2 - t) * p[i] + (t - t1) * p[i + 1]) / (t2 - t1), ((t3 - t) * p[i + 1] + (t - t2) * p[i + 2]) / (t3 - t2)
        b1, b2 = ((t2 - t) * a1 + (t - t0) * a2) / (t2 - t0), ((t3 - t) * a2 + (t - t1) * a3) / (t3 - t1)
        q = ((t2 - t) * b1 + (t - t1) * b2) / (t2 - t1)
        out.append(q if i == 1 else q[1:])
    return np.vstack(out)


def even(p, n):
    """n points, evenly spread along a polyline"""
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    x = np.linspace(0, d[-1], n)
    return np.stack([np.interp(x, d, p[:, k]) for k in range(p.shape[1])], 1)


def table(pts, by=0):
    """a value looked up along a smooth curve; a plain number stays what it is"""
    if np.isscalar(pts):
        return lambda x: np.full(np.shape(x), float(pts))
    p = spl(pts)
    o = np.argsort(p[:, by], kind="stable")
    return lambda x: np.interp(x, p[o, by], p[o, 1 - by])


def over(pts):
    k = table(pts)
    return lambda P: P.z - k(P.y)


def under(pts):
    k = table(pts)
    return lambda P: k(P.y) - P.z


def bar(pts, w):
    """an upright band: its middle line as (y, z), half its width (or (half width, z) points)"""
    k = table(pts, 1) if not np.isscalar(pts) else (lambda z: z * 0 + pts)
    w = table(w, 1)
    return lambda P: w(P.z) - np.abs(P.y - k(P.z))


def oval(y, z, ry, rz, turn=0.0, wob=0.0, k=3, seed=0.0):
    c, s = math.cos(rad(turn)), math.sin(rad(turn))

    def h(P):
        a, b = ((P.y - y) * c + (P.z - z) * s) / ry, ((P.z - z) * c - (P.y - y) * s) / rz
        return (1 + wob * np.sin(k * np.arctan2(b, a) + seed) - np.hypot(a, b)) * min(ry, rz)
    return h


def trace(pts, w, smooth_=True):
    """a line of half width w (a number or one per point) along (y, z) points"""
    p = spl(pts, 60) if smooth_ else np.asarray(pts, float)
    ws = np.interp(np.linspace(0, 1, len(p) - 1), np.linspace(0, 1, len(np.atleast_1d(w))), np.atleast_1d(w))

    def h(P):
        q = np.stack([P.y, P.z], 1)
        best = np.full(len(q), -9.0)
        for a, b, r in zip(p[:-1], p[1:], ws):
            d = b - a
            t = np.clip((q - a) @ d / max(d @ d, 1e-12), 0, 1)
            best = np.maximum(best, r - np.linalg.norm(q - a - t[:, None] * d, axis=1))
        return best
    return h


def shape(pts, smooth_=True):
    """inside a closed outline of (y, z) points"""
    p = np.asarray(pts, float)
    p = spl(np.vstack([p, p[:1]]), 90) if smooth_ else np.vstack([p, p[:1]])

    def h(P):
        q = np.stack([P.y, P.z], 1)
        best, odd = np.full(len(q), 9.0), np.zeros(len(q), bool)
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            t = np.clip((q - a) @ d / max(d @ d, 1e-12), 0, 1)
            best = np.minimum(best, np.linalg.norm(q - a - t[:, None] * d, axis=1))
            hit = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                odd ^= hit & (q[:, 0] < (b[0] - a[0]) * (q[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
        return np.where(odd, best, -best)
    return h


def allof(*hs):
    return lambda P: np.min([h(P) for h in hs], 0)


def anyof(*hs):
    return lambda P: np.max([h(P) for h in hs], 0)


# ------------------------------------------------------------------------------- bodies
class Hull:
    """A fish body. top / bot = its back and belly line as (y, z) from the nose to the root of the tail, wid = half its
    width as (y, x); all three start in the tip of the nose. mid = how high its widest line lies (0 belly .. 1 back);
    p > 1 pinches the back and belly into a ridge, q < 1 makes the flanks fuller."""

    def __init__(self, top, bot, wid, mid=0.5, p=1.0, q=1.0):
        self.y0, self.y1 = top[0][0], top[-1][0]
        self.top, self.bot, self.wid = table(top), table(bot), table(wid)
        self.mid, self.p, self.q = table(mid), p, q

    def prof(self, y):
        y = np.asarray(y, float)
        a, b = self.top(y), self.bot(y)
        c = b + (a - b) * self.mid(y)
        return a, np.minimum(b, a), np.maximum(self.wid(y), 0), c

    def pt(self, y, deg, grow=1.0):
        y, deg = np.broadcast_arrays(np.asarray(y, float), np.asarray(deg, float))
        a, b, w, c = self.prof(y)
        cs, sn = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        z = np.sign(sn) * np.abs(sn) ** self.q
        return np.stack([np.sign(cs) * np.abs(cs) ** self.p * w * grow, y, c + z * np.where(z > 0, a - c, c - b) * grow], -1)

    def nrm(self, y, deg):
        y, deg = np.broadcast_arrays(np.asarray(y, float), np.asarray(deg, float))
        e = 0.012
        a = self.pt(np.minimum(y + e, self.y0 - 1e-4), deg) - self.pt(np.maximum(y - e, self.y1), deg)
        b = self.pt(y, deg + 3) - self.pt(y, deg - 3)
        n = np.cross(a, b)
        c = self.pt(y, deg) - np.stack([y * 0, y, self.prof(y)[3]], -1)
        n = n * np.where(np.sum(n * c, -1, keepdims=True) < 0, -1, 1)
        n = n + V(0, 1e-9, 0)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def deg(self, y, z):
        """the angle round the body at which the right flank is z high"""
        a, b, w, c = self.prof(y)
        r = np.where(z > c, (z - c) / np.maximum(a - c, 1e-6), (z - c) / np.maximum(c - b, 1e-6))
        r = np.clip(r, -1, 1)
        return np.degrees(np.arcsin(np.sign(r) * np.abs(r) ** (1 / self.q)))

    def side(self, y, z, lift=0.0):
        """the point of the right flank at (y, z), lifted off the skin"""
        y, z = np.broadcast_arrays(np.asarray(y, float), np.asarray(z, float))
        d = self.deg(y, z)
        return self.pt(y, d) + self.nrm(y, d) * np.asarray(lift, float)[..., None] if np.ndim(lift) else self.pt(y, d) + self.nrm(y, d) * lift

    def out(self, y, z):
        return self.nrm(y, self.deg(y, z))

    def rings(self, ya, yb, n):
        """n + 1 places from ya back to yb, closer together where the outline turns quickly"""
        x = np.linspace(0, 1, 500) ** 2
        ys = ya + (yb - ya) * x
        a, b, w, _ = self.prof(ys)
        d = np.sqrt(np.diff(ys) ** 2 * 0.9 + np.diff(a) ** 2 + np.diff(b) ** 2 + 1.6 * np.diff(w) ** 2)
        d = np.concatenate([[0], np.cumsum(d)])
        out = np.interp(np.linspace(0, d[-1], n + 1), d, ys)
        out[0], out[-1] = ya, yb
        return out


class Maker:
    """Builds one fish: knows where the joints are and files every bit under its segment and colour."""

    def __init__(self, f, h, joints, limb="Spine1", head="Head"):
        self.f, self.h, self.joints, self.limb, self.head = f, h, list(joints), limb, head

    def seg(self, k):
        return self.head if k == 0 else f"{self.limb}_{k - 1}"

    def put(self, g, rgb, marks=(), mat="", tag="", whole=None):
        """marks = [(where, colour)], later ones on top. whole = a segment number: don't cut at the joints"""
        g = as_skin(g)
        if whole is None:
            parts, rest = [], g
            for k, y in enumerate(self.joints):
                on, rest = cut(rest, lambda P, y=y: P.y - y)
                parts.append((k, on))
            parts.append((len(self.joints), rest))
        else:
            parts = [(whole, g)]
        for k, p in parts:
            if not len(p.f):
                continue
            bits = [(rgb, mat, p)]
            for m in marks:
                new = []
                for c, mt, b in bits:
                    on, off = cut(b, m[0])
                    new += [(m[1], m[2] if len(m) > 2 else mat, on), (c, mt, off)]
                bits = [x for x in new if len(x[2].f)]
            for c, mt, b in bits:
                self.f.add(self.seg(k) + tag, b, c, mt)

    def body(self, rgb, marks=(), rows=44, seg=36, collar=11, mat="", most=2000):
        """The whole skin in one go: a fine grid, the markings cut into it, then thinned out to what the rest of the
        fish leaves of its triangles. So it is made last, by build()."""
        self.f.jobs.append(lambda left: self._body(min(left, most), rgb, marks, rows, seg, collar, mat))

    def _body(self, tris, rgb, marks, rows, seg, collar, mat):
        h = self.h
        before = sum(len(g.f) for q in self.f.parts.values() for g in q)
        self._collars([h.y0] + self.joints + [h.y1], rgb, marks, collar, mat)
        tris -= sum(len(g.f) for q in self.f.parts.values() for g in q) - before
        ends = [h.y0] + self.joints + [h.y1]
        ln = [float(np.sum(np.linalg.norm(np.diff(np.stack(h.prof(np.linspace(a, b, 60))[:3] + (np.linspace(a, b, 60),), 1), axis=0), axis=1))) for a, b in zip(ends, ends[1:])]
        nr = [max(4, int(round(rows * x / sum(ln)))) for x in ln]
        ys = np.concatenate([h.rings(a, b, n)[(1 if k else 0):] for k, (a, b, n) in enumerate(zip(ends, ends[1:], nr))])
        ang = np.linspace(0, 360, seg, endpoint=False) + 90
        G = h.pt(ys[:, None], ang[None])
        c = np.stack([ys * 0, ys, h.prof(ys)[3]], 1)
        N = smooth(G.reshape(-1, 3), grid_faces(len(ys), seg, True), np.repeat(c, seg, 0))
        i, V_, N_, F_, L_, cols, k0 = 0, [], [], [], [], [(rgb, mat)] + [(m[1], m[2] if len(m) > 2 else mat) for m in marks], 0
        fs = grid_faces(len(ys), seg, True)
        own = np.repeat(np.repeat(np.arange(len(nr)), nr), 2 * seg)
        for k in range(len(nr)):
            bits = [(0, Skin(G.reshape(-1, 3), N, fs[own == k]))]
            for j, mk in enumerate(marks, 1):
                new = []
                for c_, b in bits:
                    on, off = cut(b, mk[0], 0)
                    new += [(j, on), (c_, off)]
                bits = [x for x in new if len(x[1].f)]
            for c_, b in bits:
                V_.append(b.v), N_.append(b.n), F_.append(b.f + k0), L_.append(np.full(len(b.f), k * 100 + cols.index(cols[c_])))
                k0 += len(b.v)
        v, n, f, lab = thin_out(np.vstack(V_), np.vstack(N_), np.vstack(F_), np.concatenate(L_), tris)
        for l_ in np.unique(lab):
            col, mt = cols[l_ % 100]
            self.f.add(self.seg(l_ // 100), Skin(v, n, f[lab == l_]), col, mt)

    def _collars(self, ends, rgb, marks, collar, mat):
        h = self.h
        for k in range(1, len(ends) - 1):  # the next piece reaches into the one before it, so a bend shows no gap
            y = ends[k]
            w = float(h.prof(y)[2])
            d = min(0.45 * w + 0.02, 0.6 * (ends[k - 1] - y))
            a2 = np.linspace(0, 360, collar, endpoint=False) + 90
            r1, r2 = h.pt(max(y - 0.012, h.y1), a2, 0.985), h.pt(y + d, a2, 0.82)
            e = V(0, y + d, float(h.prof(y + d)[3]))
            m = len(a2)
            self.put(Skin(np.vstack([r1, r2, e[None]]), np.vstack([h.nrm(y, a2), h.nrm(y + d, a2), V(0, 1, 0)[None]]), np.vstack([grid_faces(2, m, True), [(m + j, m + (j + 1) % m, 2 * m) for j in range(m)]])), rgb, marks, mat, whole=k)
        ring = h.pt(h.y1, np.linspace(0, 360, 8, endpoint=False))
        self.put(Skin(np.vstack([ring, ring.mean(0)[None]]), np.repeat(V(0, -1, 0)[None], 9, 0), [(j, (j + 1) % 8, 8) for j in range(8)]), rgb, marks, mat, whole=len(ends) - 2)


# ------------------------------------------------------------------------------- fins
def web(base, tip, nrm=(1, 0, 0), th=0.03, notch=0.04, rows=2, curl=0.0, bow=0.0, web_=0.30, edge=0.0025, stiff=None, vs=None):
    """A fin: ray i runs from base[i] to tip[i]. The rays stand out, the skin between them is thinner and its edge is
    drawn in by `notch` (a number or a function of 0..1 along the fin). curl bends the rays in the plane of the fin,
    bow out of it (a number or a function of u). stiff = extra thickness of a ray, a function of u."""
    base, tip, nrm = np.asarray(base, float), np.asarray(tip, float), unit(np.asarray(nrm, float))
    n = len(base)
    fn = lambda q: q if callable(q) else (lambda u: q)
    notch, curl, bow, stiff = fn(notch), fn(curl), fn(bow), fn(1.0 if stiff is None else stiff)
    cols = []
    for i in range(n):
        u = i / max(n - 1, 1)
        if i:
            pu = (i - 0.5) / max(n - 1, 1)
            b, t = (base[i - 1] + base[i]) / 2, (tip[i - 1] + tip[i]) / 2
            cols.append((b, b + (t - b) * (1 - notch(pu)), pu, web_))
        cols.append((base[i], tip[i], u, 1.0))
    vs = np.linspace(0, 1, rows + 1) if vs is None else np.asarray(vs, float)
    Q, W, UV = [], [], []
    for k, (b, t, u, r) in enumerate(cols):
        d = t - b
        L = np.linalg.norm(d)
        side = np.cross(nrm, d)
        m = (b + t) / 2 + side * curl(u) + nrm * bow(u) * L
        Q.append([b * (1 - v) ** 2 + 2 * m * v * (1 - v) + t * v * v + nrm * bow(u) * L * v * v * 0.8 for v in vs])
        last = k in (0, len(cols) - 1)
        W.append([edge if v >= 1 else max(edge, th * (1 - v) ** 0.75 * (r if v > 0 else 0.5 + 0.5 * r) * stiff(u) * (0.45 if last else 1)) for v in vs])
        UV.append([(u, v) for v in vs])
    Q, W, UV = np.array(Q), np.array(W)[..., None], np.array(UV)
    vv, nn, ff, uu = [], [], [], []
    for s in (1, -1):
        P = Q + nrm * W * s
        for c in range(len(cols) - 1):
            a, b = P[c], P[c + 1]
            q = np.cross(b[:-1] - a[:-1], a[1:] - a[:-1]) + np.cross(b[1:] - b[:-1], b[1:] - a[1:])
            ln = np.linalg.norm(q, axis=1, keepdims=True)
            q = np.where(ln > 1e-9, q / np.maximum(ln, 1e-9), nrm * s)
            q = q * np.where(q @ nrm * s < 0, -1, 1)[:, None] + nrm * s * 0.7  # soft, not like folded paper
            m = np.vstack([q[:1], q[:-1] + q[1:], q[-1:]])
            m /= np.linalg.norm(m, axis=1, keepdims=True)
            k = sum(len(x) for x in vv)
            r = len(vs)
            vv.append(np.vstack([a, b])), nn.append(np.vstack([m, m])), uu.append(np.vstack([UV[c], UV[c + 1]]))
            ff.append(np.array([t for j in range(r - 1) for t in ((k + j, k + r + j, k + r + j + 1), (k + j, k + r + j + 1, k + j + 1))]))
    return Skin(np.vstack(vv), np.vstack(nn), np.vstack(ff), np.vstack(uu))


def along_back(h, y0, y1, edge, n, sink=0.045, low=False, skew=1.0, **kw):
    """a fin along the back (low: the belly) from y0 to y1. edge = the tips of its rays as (y, height over the skin)"""
    line = h.bot if low else h.top
    s = -1 if low else 1
    ys = y0 + (y1 - y0) * np.linspace(0, 1, n) ** skew
    at = lambda y: line(np.clip(y, h.y1, h.y0 - 0.02))
    e = even(spl(edge), n)
    return web(np.stack([ys * 0, ys, at(ys) - s * sink], 1), np.stack([ys * 0, e[:, 0], at(e[:, 0]) + s * e[:, 1]], 1), **kw)


def caudal(h, edge, n=11, y=None, th=0.03, pinch=0.92, **kw):
    """a tail: the tips of its rays from top to bottom as (y, z)"""
    y = h.y1 + 0.05 if y is None else y
    a, b = float(h.top(y)), float(h.bot(y))
    m = (a + b) / 2
    e = even(spl(edge), n)
    z = m + (np.linspace(a, b, n) - m) * pinch
    return web(np.stack([z * 0, z * 0 + y, z], 1), np.stack([z * 0, e[:, 0], e[:, 1]], 1), th=th, **kw)


def paddle(root, a, b, outline, n=7, width=0.12, th=0.026, **kw):
    """a paired fin: a = the way it points, b = up along its root; outline = tips of the rays as (along a, along b)"""
    root, a = np.asarray(root, float), unit(np.asarray(a, float))
    b = np.asarray(b, float)
    b = unit(b - a * (a @ b))
    e = even(spl(outline), n)
    k = np.linspace(0.5, -0.5, n) * width
    return web(root + b * k[:, None], root + a * e[:, :1] + b * e[:, 1:], np.cross(a, b), th=th, **kw)


def pair(f, name, g, rgb, marks=(), mat=""):
    """a fin and its mirror image, each a part of its own, so both flap"""
    bits = [(rgb, mat, as_skin(g))]
    for m in marks:
        new = []
        for c, mt, b in bits:
            on, off = cut(b, m[0])
            new += [(m[1], m[2] if len(m) > 2 else mat, on), (c, mt, off)]
        bits = [x for x in new if len(x[2].f)]
    for c, mt, b in bits:
        f.add(name + "_R", b, c, mt), f.add(name + "_L", b.mirror(), c, mt)


def pectoral(f, h, y, z, outline, rgb, splay=0.55, lift=-0.05, tip=0.18, sink=0.03, name="Fin_pectoral", marks=(), mat="", **kw):
    """the fin behind the gills"""
    a = unit(V(splay, -1, lift))
    pair(f, name, paddle(h.side(y, z, -sink), a, V(0, -tip, 1), outline, **kw), rgb, marks, mat)


def feather(p, q, w, nrm, bend=(0, 0, 0), rows=5, th=0.02, tail=0.12):
    """one long banded ray with a strip of skin along it: 3 points across, pointed at the end"""
    p, q, nrm = np.asarray(p, float), np.asarray(q, float), unit(np.asarray(nrm, float))
    m = (p + q) / 2 + np.asarray(bend, float)
    vs = np.linspace(0, 1, rows + 1)
    C = np.array([p * (1 - v) ** 2 + 2 * m * v * (1 - v) + q * v * v for v in vs])
    d = np.gradient(C, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    s = np.cross(nrm, d)
    k = np.array([w * (1 - (1 - tail) * v ** 1.6) if v < 1 else 0.003 for v in vs])[:, None]
    A, B = C - s * k, C + s * k
    hgt = np.array([th * (1 - 0.8 * v) if v < 1 else 0.002 for v in vs])[:, None]
    out = []
    uv = np.stack([vs * 0, vs], 1)
    for sg in (1, -1):
        M = C + nrm * hgt * sg
        for e, t in ((A, -1), (B, 1)):
            nn = nrm * sg * 0.75 + s * t * 0.66
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            r = len(vs)
            out.append(Skin(np.vstack([M, e]), np.vstack([nn, nn]), [x for j in range(r - 1) for x in ((j, j + r, j + r + 1), (j, j + r + 1, j + 1))], np.vstack([uv, uv])))
    return join(*out)


# ------------------------------------------------------------------------------- things on the skin
def strip(h, pts, w, lift=0.009, n=None, step=0.09, taper=False, raw=False):
    """a line lying on the right flank along (y, z) points; w = half width (or one per point)"""
    p = np.asarray(pts, float) if raw else spl(pts, 100)
    L = np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1))
    n = n or max(3, int(round(L / step)) + 1)
    p = even(p, n)
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    c = np.stack([-d[:, 1], d[:, 0]], 1)
    w = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(np.atleast_1d(w))), np.atleast_1d(w))[:, None]
    if taper:
        w = w * np.sin(np.pi * (0.06 + 0.88 * np.linspace(0, 1, n)))[:, None] ** 0.7
    a, b = p + c * w, p - c * w
    A, B = h.side(a[:, 0], a[:, 1], lift), h.side(b[:, 0], b[:, 1], lift)
    nn = np.vstack([h.out(a[:, 0], a[:, 1]), h.out(b[:, 0], b[:, 1])])
    return Skin(np.vstack([A, B]), nn, [t for j in range(n - 1) for t in ((j, j + n, j + n + 1), (j, j + n + 1, j + 1))])


def spot(h, y, z, ry, rz=None, lift=0.009, n=9, turn=0.0, wob=0.0, seed=0.0):
    """a round mark lying on the right flank"""
    a = np.linspace(0, TAU, n, endpoint=False) + seed
    k = 1 + wob * np.sin(3 * a + seed * 5)
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    u, v = np.cos(a) * ry * k, np.sin(a) * (rz or ry) * k
    yy, zz = np.append(y + u * c - v * s, y), np.append(z + u * s + v * c, z)
    return Skin(h.side(yy, zz, lift), h.out(yy, zz), [(i, (i + 1) % n, n) for i in range(n)])


def gill(h, y, z0, z1, depth=0.20, bow=0.10, lift=0.028, n=8, slant=0.0):
    """the gill cover: a plate that lies flat in front and stands off the skin along its round rear edge"""
    s = np.linspace(-1, 1, n)
    z = (z0 + z1) / 2 + s * (z1 - z0) / 2
    back = y + bow * s ** 2 + slant * s
    rows = [(1.0, -0.004), (0.45, lift * 0.45), (0.0, lift), (-0.02, -0.006)]
    P = np.array([h.side(back + depth * k * (1 - s ** 2 * 0.75), z, (l * (1 - s ** 4 * 0.9)) if l > 0 else np.full(n, l)) for k, l in rows])
    v = P.reshape(-1, 3)
    fs = grid_faces(len(rows), n, False)
    c = np.repeat((h.side(y, (z0 + z1) / 2) - V(0.4, 0, 0))[None], len(v), 0)
    # the edge itself stays crisp: the last row is a face of its own
    top = Skin(v[:3 * n], smooth(v[:3 * n], fs[:2 * 2 * (n - 1)], c[:3 * n]), fs[:2 * 2 * (n - 1)])
    rim = v[2 * n:]
    q = np.repeat(unit(V(0.45, -1, 0))[None], 2 * n, 0)
    return join(top, Skin(rim, q, grid_faces(2, n, False)))


def round_path(h, pts, n, dz=0.0, lift=0.0):
    """a path on the skin from the right corner of the mouth round the tip of the nose to the left one"""
    p = spl(pts, 200)
    d = h.side(p[:, 0], p[:, 1] + dz, lift)
    e = even(d, n)
    e[-1, 0] = 0
    return np.vstack([e, (e * V(-1, 1, 1))[::-1][1:]])


def lips(m, pts, r=0.024, gap=0.018, rgb=None, dark=(70, 26, 34), n=4, low=1.15, lift=0.0, jut=0.0, seg=4, inside=1.0, tag="", up=1.0):
    """A small real mouth: two lips with a dark slit between. pts = from the corner to the tip of the nose, as (y, z)."""
    h, f = m.h, m.f
    k = np.sin(np.linspace(0, math.pi, 2 * n - 1))
    push = V(0, 1, 0) * (k ** 2)[:, None]
    mid = round_path(h, pts, n)
    A = mid + V(0, 0, 1) * (gap * (0.25 + 0.75 * k) + r * 0.3)[:, None] + push * (lift)
    B = mid - V(0, 0, 1) * (gap * (0.25 + 0.75 * k) + r * 0.3)[:, None] + push * (lift + jut)
    w = 0.45 + 0.55 * k
    f.add("Head" + tag, join(wire(A, r * w * up, seg), wire(B, r * w * low, seg)), rgb)
    if inside:
        f.add("Mouth", wire((A + B) / 2 + push * -0.004, (gap + 0.004) * inside * (0.35 + 0.65 * k), 3), dark)


def eyes(f, pos, out, size, iris, skin, pupil=37, look=(0.10, 0.0), bulge=0.50, rim=INK, sides=(1, -1), seg=14, ring=1.0, up=(0, 0, 1), piece="Head", pupil_rgb=INK, slit=1.0, mat="", skirt=False):
    """A fish's eye: a clear coloured iris, a round dark pupil with a dark edge round the iris, a wet highlight, and a
    ring of skin that holds it (skirt: it reaches deeper, for big eyes on a round head)."""
    E = frame(pos, out, up) @ S(size, size, size * bulge)
    g = unit(V(look[0], look[1], 1))
    p = dome((0, 0, 1), 1.035, pupil, seg, 1)
    if len(p.f):
        used, inv = np.unique(p.f, return_inverse=True)
        p = Geo(p.v[used], p.n[used], inv.reshape(-1, 3))
    if slit != 1.0:
        q = p.v * V(slit, 1.0, 1)
        q[:, 2] = np.sqrt(np.maximum(1.035 ** 2 - q[:, 0] ** 2 - q[:, 1] ** 2, 0))
        p = Geo(q, q, p.f)
    p = p.xf(frame((0, 0, 0), g))

    def hoop(rows, m=seg):
        a = np.linspace(0, TAU, m, endpoint=False)
        v = np.array([[(math.sin(rad(b)) * r * math.cos(x), math.sin(rad(b)) * r * math.sin(x), math.cos(rad(b)) * r) for x in a] for b, r in rows]).reshape(-1, 3)
        fs = grid_faces(len(rows), m, True)
        return Geo(v, smooth(v, fs, v * V(0.85, 0.85, 0) - V(0, 0, 0.3)), fs)
    ball = hoop([(pupil - 2, 1.0), (62, 1.0), (92, 1.0)])
    ball = Geo(ball.v, ball.v, ball.f).xf(frame((0, 0, 0), g))
    dark = join(p, hoop([(68, 1.018), (85, 1.03)]))
    sh = join(dome(g + V(0.27, 0.34, 0), 1.07, 12.5, 8, 1), dome(g + V(-0.28, -0.28, 0), 1.06, 6.5, 6, 1))
    for s in sides:
        for nm, q, col, mt in (("Eye", ball, iris, mat), ("Pupil", dark, pupil_rgb, ""), ("Eye_shine", sh, WHITE, "n"), (piece, hoop([(83, 1.03), (92, 1.03 + 0.13 * ring), (114, 1.10 + 0.10 * ring)] + ([(137, 1.50)] if skirt else [])) if ring else None, skin, "")):
            if q is not None:
                q = q.xf(E)
                f.add(nm, q if s > 0 else q.mirror(), col, mt)


def eye_on(m, y, z, size, iris, skin, fwd=0.35, sink=0.12, upw=0.10, **kw):
    """a pair of eyes at (y, z) on the flanks"""
    n = m.h.out(y, z)
    o = unit(n * V(1, 0.5, 0.6) + V(0, fwd, upw))
    eyes(m.f, m.h.side(y, z) - o * size * sink, o, size, iris, skin, **kw)


def quills(P, D, L, r, seg=4, back=0.0):
    """many spikes at once: feet P, directions D, lengths L"""
    P, D = np.asarray(P, float), np.asarray(D, float)
    L = np.broadcast_to(np.asarray(L, float), (len(P),))
    r = np.broadcast_to(np.asarray(r, float), (len(P),))
    vs, ns, fs = [], [], []
    a = np.linspace(0, TAU, seg, endpoint=False)
    for p, d, ln, q in zip(P, D, L, r):
        M = frame((0, 0, 0), d)[:3, :3]
        e = np.stack([np.cos(a), np.sin(a), a * 0], 1) @ M.T
        k = len(vs) * (seg + 1)
        vs.append(np.vstack([p + e * q, (p + unit(d) * ln)[None]])), ns.append(np.vstack([e + unit(d) * 0.15, unit(d)[None]]))
        fs += [(k + j, k + (j + 1) % seg, k + seg) for j in range(seg)]
    n = np.vstack(ns)
    return Skin(np.vstack(vs), n / np.linalg.norm(n, axis=1, keepdims=True), fs)


def spread(h, n, y0, y1, seed=1, relax=14, low=-90, high=90, keep=lambda y, d: True):
    """n places spread evenly over the right half of a body: arrays of (y, angle)"""
    r = np.random.default_rng(seed)
    many = 2600
    y = r.uniform(y1, y0, many)
    d = r.uniform(low, high, many)
    ok = np.array([keep(a, b) for a, b in zip(y, d)])
    y, d = y[ok], d[ok]
    P = h.pt(y, d)
    pick = [int(np.argmax(P[:, 0]))]
    dist = np.linalg.norm(P - P[pick[0]], axis=1)
    mir = np.linalg.norm(P - P[pick[0]] * V(-1, 1, 1), axis=1)
    dist = np.minimum(dist, mir * 1.6 + 1e-3)
    while len(pick) < n:
        i = int(np.argmax(np.minimum(dist, P[:, 0] * 2.2 + 0.02)))
        pick.append(i)
        dist = np.minimum(dist, np.linalg.norm(P - P[i], axis=1))
    return y[pick], d[pick]


# ------------------------------------------------------------------------------- Common
@fish("Damselfish", "Common", cam=-62, tilt=12)
def damsel(f):
    blue, yellow, navy = (32, 80, 208), (255, 208, 32), (16, 32, 74)
    h = Hull([(1.0, -0.04), (0.975, 0.03), (0.86, 0.17), (0.62, 0.35), (0.25, 0.47), (-0.15, 0.43), (-0.5, 0.25), (-0.80, 0.14)],
             [(1.0, -0.04), (0.975, -0.10), (0.86, -0.20), (0.62, -0.33), (0.25, -0.42), (-0.15, -0.37), (-0.5, -0.20), (-0.80, -0.12)],
             [(1.0, 0), (0.975, 0.07), (0.86, 0.15), (0.60, 0.225), (0.25, 0.245), (-0.15, 0.20), (-0.5, 0.11), (-0.80, 0.05)], p=1.15)
    m = Maker(f, h, [-0.005, -0.42])
    low = [(1.0, -0.36), (0.62, -0.29), (0.2, -0.20), (-0.15, -0.06), (-0.38, 0.03), (-0.50, 0.16), (-0.553, 0.40)]
    m.body(blue, [(under(low), yellow)])
    m.put(both(gill(h, 0.40, -0.24, 0.20, depth=0.22, bow=0.10)), blue, [(under(low), yellow)])
    # a pearl of navy on the upper scales
    m.put(both(join(*[spot(h, y, z, 0.026, n=6) for y, z in ((0.22, 0.27), (0.04, 0.28), (-0.14, 0.25), (0.13, 0.14), (-0.05, 0.13), (-0.23, 0.13))])), navy)
    m.put(along_back(h, 0.44, -0.62, [(0.38, 0.12), (0.22, 0.20), (-0.1, 0.20), (-0.38, 0.25), (-0.66, 0.30), (-0.84, 0.20)], 12, notch=lambda u: 0.26 if u < 0.6 else 0.05, vs=[0, 0.42, 0.82, 1]), blue, [(lambda P: P.w - 0.82, navy), (lambda P: -0.56 - P.y, yellow)])
    m.put(along_back(h, -0.04, -0.60, [(-0.12, 0.12), (-0.38, 0.22), (-0.66, 0.27), (-0.82, 0.18)], 7, low=True), yellow)
    m.put(caudal(h, [(-1.24, 0.40), (-1.16, 0.24), (-1.06, 0.07), (-1.06, -0.07), (-1.16, -0.24), (-1.24, -0.38)], 9, curl=lambda u: 0.14 * (0.5 - u)), yellow)
    m.put(both(paddle((0.10, 0.36, -0.36), (0.22, -0.8, -0.6), (0, -0.6, 0.8), [(0.22, 0.08), (0.40, 0.02), (0.22, -0.10)], 4, 0.10)), yellow, whole=0)
    pectoral(f, h, 0.32, -0.08, [(0.20, 0.17), (0.34, 0.12), (0.38, 0.0), (0.30, -0.13), (0.17, -0.16)], mix(yellow, blue, 0.0), n=6)
    lips(m, [(0.90, -0.085), (0.96, -0.06), (1.0, -0.04)], 0.020, 0.010, blue, navy)
    eye_on(m, 0.70, 0.115, 0.125, (255, 214, 84), blue, seg=12)


@fish("Sand Dollar Fish", "Common", cam=-66, tilt=12)
def sand_dollar(f):
    sand, cream, brown = (232, 211, 166), (255, 243, 214), (184, 148, 102)
    disc = lambda r, k: [(0.10 + r * math.cos(a), k * r * math.sin(a)) for a in np.linspace(0.42, 2.62, 9)]
    h = Hull([(1.0, -0.10), (0.985, -0.05), (0.90, 0.09)] + disc(0.80, 1)[1:] + [(-0.76, 0.17)],
             [(1.0, -0.10), (0.985, -0.15), (0.90, -0.23)] + disc(0.80, -1)[1:] + [(-0.76, -0.17)],
             [(1.0, 0), (0.985, 0.045), (0.90, 0.10), (0.55, 0.19), (0.1, 0.22), (-0.35, 0.16), (-0.60, 0.09), (-0.76, 0.05)], p=1.0, q=0.9)
    m = Maker(f, h, [-0.36, -0.60])
    rim = [(-0.8, -0.34), (-0.35, -0.44), (0.1, -0.47), (0.55, -0.42), (0.80, -0.26), (1.0, -0.20)]
    m.body(sand, [(under(rim), cream)])
    # the flower of a sand dollar: five petals, each a ring of little pores, and the star in the middle
    C = V(-0.02, 0.06)
    fill, ring = [], []
    for k in range(5):
        a = rad(90 + 72 * k + 6)
        d, s = V(math.cos(a), math.sin(a)), V(-math.sin(a), math.cos(a))
        t = np.linspace(0, 1, 5)
        w = 0.082 * np.sin(np.pi * t ** 0.8) ** 0.75
        fill.append(strip(h, [C + d * (0.09 + 0.36 * x) for x in t], np.maximum(w, 0.004), lift=0.008, n=5, raw=True))
        o = [C + d * (0.09 + 0.36 * x) + s * y for x, y in list(zip(t, w))[:-1]] + [C + d * 0.47] + [C + d * (0.09 + 0.36 * x) - s * y for x, y in list(zip(t, w))[:-1][::-1]]
        ring.append(strip(h, np.array(o), 0.0135, lift=0.014, n=11))
    m.put(both(join(*fill)), cream), m.put(both(join(*ring)), brown)
    m.put(both(spot(h, C[0], C[1], 0.040, n=5, lift=0.012, seed=0.3)), brown)
    kw = dict(notch=0.10, th=0.03, vs=[0, 0.70, 1])
    edge = [(lambda P: P.w - 0.70, brown)]
    m.put(along_back(h, 0.36, -0.66, [(0.30, 0.11), (0.0, 0.17), (-0.35, 0.24), (-0.66, 0.34), (-0.90, 0.30)], 12, **kw), sand, edge)
    m.put(along_back(h, 0.10, -0.66, [(0.02, 0.10), (-0.30, 0.20), (-0.66, 0.34), (-0.90, 0.30)], 10, low=True, **kw), sand, edge)
    m.put(caudal(h, [(-1.14, 0.36), (-1.24, 0.18), (-1.26, 0.0), (-1.24, -0.18), (-1.14, -0.36)], 8, vs=[0, 0.7, 1]), sand, edge)
    pectoral(f, h, 0.52, -0.27, [(0.14, 0.12), (0.23, 0.07), (0.24, -0.03), (0.17, -0.11)], sand, n=5, splay=0.8)
    lips(m, [(0.94, -0.135), (0.98, -0.115), (1.0, -0.10)], 0.026, 0.012, sand, (96, 62, 42))
    m.put(both(gill(h, 0.52, -0.36, 0.06, depth=0.18, bow=0.09, n=7)), sand)
    eye_on(m, 0.735, 0.055, 0.115, (236, 170, 60), sand, seg=12)


@fish("Bluegill", "Common", cam=-62, tilt=11)
def bluegill(f):
    blue, orange, navy, sky = (58, 106, 138), (255, 154, 48), (26, 42, 64), (104, 178, 206)
    h = Hull([(1.0, 0.0), (0.98, 0.06), (0.86, 0.17), (0.62, 0.37), (0.28, 0.53), (-0.08, 0.50), (-0.45, 0.30), (-0.66, 0.17), (-0.86, 0.15)],
             [(1.0, 0.0), (0.98, -0.07), (0.86, -0.17), (0.62, -0.33), (0.28, -0.46), (-0.08, -0.43), (-0.45, -0.25), (-0.66, -0.14), (-0.86, -0.13)],
             [(1.0, 0), (0.98, 0.07), (0.86, 0.13), (0.62, 0.20), (0.28, 0.235), (-0.08, 0.20), (-0.45, 0.11), (-0.66, 0.07), (-0.86, 0.045)], p=1.2)
    m = Maker(f, h, [0.05, -0.375])
    breast = [(1.0, -0.13), (0.80, -0.15), (0.56, -0.17), (0.2, -0.17), (-0.1, -0.20), (-0.4, -0.26), (-0.8, -0.30)]
    bars = anyof(*[allof(bar([(y + 0.05, -0.4), (y, 0.0), (y + 0.02, 0.5)], [(0.028 - 0.02, -0.40), (0.036, 0.1), (0.05, 0.5)]), over([(1, -0.05), (-0.9, -0.12)])) for y in (0.17, -0.07, -0.28, -0.47, -0.65)])
    skin = [(bars, navy), (under(breast), orange)]
    m.body(blue, skin)
    m.put(both(gill(h, 0.42, -0.30, 0.24, depth=0.24, bow=0.10)), blue, [(under(breast), orange)])
    m.put(both(join(*[strip(h, p, 0.017, taper=True, step=0.10) for p in ([(0.88, -0.10), (0.72, -0.09), (0.56, -0.04), (0.47, 0.01)], [(0.80, -0.155), (0.66, -0.15), (0.54, -0.11), (0.45, -0.07)])])), sky)
    # the ear flap it is known by
    m.put(both(spot(h, 0.375, 0.085, 0.085, 0.062, n=10, lift=0.034, turn=8)), navy, whole=0)
    m.put(along_back(h, 0.34, -0.58, [(0.32, 0.12), (0.16, 0.21), (-0.08, 0.20), (-0.20, 0.22), (-0.42, 0.38), (-0.68, 0.40), (-0.80, 0.22)], 12, notch=lambda u: 0.30 if u < 0.55 else 0.04), blue, [(oval(-0.60, 0.40, 0.10, 0.085), navy)])
    m.put(along_back(h, -0.10, -0.58, [(-0.16, 0.13), (-0.42, 0.28), (-0.68, 0.32), (-0.80, 0.18)], 7, low=True), blue)
    m.put(caudal(h, [(-1.30, 0.37), (-1.24, 0.18), (-1.17, 0.0), (-1.24, -0.18), (-1.30, -0.35)], 9, curl=lambda u: 0.10 * (0.5 - u)), blue)
    m.put(both(paddle((0.09, 0.36, -0.40), (0.20, -0.85, -0.5), (0, -0.5, 0.8), [(0.20, 0.08), (0.42, 0.02), (0.22, -0.10)], 4, 0.10)), orange, whole=0)
    pectoral(f, h, 0.30, -0.10, [(0.20, 0.12), (0.40, 0.10), (0.46, 0.0), (0.30, -0.11), (0.16, -0.13)], blue, n=6)
    lips(m, [(0.885, -0.075), (0.95, -0.04), (1.0, 0.0)], 0.022, 0.011, blue, navy, jut=0.012)
    eye_on(m, 0.70, 0.115, 0.125, (214, 92, 44), blue, seg=12)


# ------------------------------------------------------------------------------- Uncommon
@fish("Angelfish", "Uncommon", cam=-66, tilt=9)
def angelfish(f):
    white, black, gold, pale = (245, 245, 235), (30, 30, 30), (255, 210, 60), (222, 226, 226)
    h = Hull([(0.98, 0.0), (0.96, 0.05), (0.86, 0.14), (0.68, 0.29), (0.42, 0.46), (0.12, 0.53), (-0.18, 0.42), (-0.42, 0.22), (-0.60, 0.15)],
             [(0.98, 0.0), (0.96, -0.05), (0.86, -0.13), (0.68, -0.25), (0.42, -0.42), (0.12, -0.52), (-0.18, -0.42), (-0.42, -0.21), (-0.60, -0.13)],
             [(0.98, 0), (0.96, 0.05), (0.86, 0.09), (0.60, 0.14), (0.25, 0.16), (-0.1, 0.12), (-0.42, 0.065), (-0.60, 0.04)], p=1.15)
    m = Maker(f, h, [-0.10, -0.32, -0.50])
    eyebar = bar([(0.50, -0.55), (0.60, -0.25), (0.70, 0.06), (0.60, 0.30), (0.50, 0.55)], 0.036)
    mid = bar([(0.10, -0.6), (0.17, 0.0), (0.12, 0.6)], [(0.05, -0.6), (0.058, 0.0), (0.05, 0.6)])
    rear = bar([(-0.62, -1.6), (-0.40, -0.8), (-0.24, -0.3), (-0.22, 0.0), (-0.25, 0.35), (-0.42, 0.9), (-0.66, 1.7)], [(0.05, -1.6), (0.075, -0.4), (0.075, 0.4), (0.05, 1.7)])
    root = bar(-0.56, 0.036)
    thin = anyof(bar([(-0.03, -0.6), (0.0, 0.0), (-0.03, 0.6)], 0.012), bar([(0.33, -0.6), (0.37, 0.0), (0.33, 0.6)], 0.012))
    crown = allof(over([(1.0, 0.10), (0.72, 0.17), (0.45, 0.24), (0.25, 0.34), (0.1, 0.44)]), lambda P: P.y - 0.16)
    m.body(white, [(crown, gold), (thin, pale), (eyebar, black), (mid, black), (rear, black), (root, black)])
    m.put(both(gill(h, 0.46, -0.22, 0.17, depth=0.20, bow=0.09, n=7)), white, [(eyebar, black)])
    # the great swept sails, stiff rays in front and long trailing ones behind
    fan_ = [(rear, black)]
    m.put(along_back(h, 0.30, -0.46, [(0.26, 0.05), (0.08, 0.26), (-0.18, 0.60), (-0.52, 0.98), (-0.86, 1.22), (-0.80, 0.88), (-0.72, 0.52), (-0.66, 0.22)], 12, notch=lambda u: 0.10 if u < 0.5 else 0.03, rows=3, curl=0.05), white, fan_)
    m.put(along_back(h, 0.22, -0.46, [(0.18, 0.05), (0.02, 0.26), (-0.22, 0.60), (-0.56, 1.00), (-0.92, 1.30), (-0.84, 0.88), (-0.74, 0.52), (-0.66, 0.22)], 12, low=True, notch=lambda u: 0.08 if u < 0.4 else 0.03, rows=3, curl=-0.05), white, fan_)
    m.put(caudal(h, [(-1.32, 0.42), (-1.18, 0.30), (-1.14, 0.12), (-1.14, -0.12), (-1.18, -0.30), (-1.32, -0.42)], 10), white)
    for s in (1, -1):  # the two long feelers it carries for pelvic fins
        p = spl([(0.05 * s, 0.38, -0.40), (0.09 * s, 0.24, -0.72), (0.12 * s, 0.02, -1.10), (0.13 * s, -0.36, -1.52)], 40)
        f.add("Head", wire(even(p, 7), [0.030, 0.025, 0.020, 0.016, 0.013, 0.010, 0.005], 4), white)
    pectoral(f, h, 0.36, -0.06, [(0.18, 0.13), (0.34, 0.10), (0.38, 0.0), (0.24, -0.11)], pale, n=6, splay=0.8)
    lips(m, [(0.91, -0.05), (0.955, -0.025), (0.98, 0.0)], 0.020, 0.009, white, black)
    eye_on(m, 0.70, 0.07, 0.108, (240, 92, 44), black, sink=0.18, ring=0.8)


@fish("Butterflyfish", "Uncommon", cam=-64, tilt=10)
def butterfly(f):
    yellow, white, black, amber = (255, 224, 64), (255, 255, 255), (32, 32, 32), (255, 188, 30)
    h = Hull([(1.42, -0.09), (1.40, -0.065), (1.15, -0.04), (0.92, 0.0), (0.76, 0.10), (0.56, 0.31), (0.28, 0.50), (-0.06, 0.52), (-0.38, 0.33), (-0.56, 0.17), (-0.72, 0.14)],
             [(1.42, -0.09), (1.40, -0.12), (1.15, -0.15), (0.92, -0.20), (0.76, -0.27), (0.56, -0.38), (0.28, -0.50), (-0.06, -0.49), (-0.38, -0.29), (-0.56, -0.15), (-0.72, -0.13)],
             [(1.42, 0), (1.40, 0.022), (1.15, 0.040), (0.92, 0.075), (0.76, 0.12), (0.56, 0.16), (0.25, 0.18), (-0.1, 0.14), (-0.42, 0.07), (-0.72, 0.04)], p=1.15)
    m = Maker(f, h, [-0.10, -0.34, -0.55])
    # a black mask from the tip of the snout over the eye to the shoulder, the throat below it is white
    mask = shape([(1.60, -0.085), (1.15, -0.085), (0.90, -0.10), (0.70, -0.08), (0.50, -0.085), (0.34, -0.07), (0.36, 0.10), (0.30, 0.35), (0.26, 0.60), (0.70, 0.60), (1.2, 0.2)], False)
    throat = shape([(1.60, -0.085), (1.15, -0.085), (0.90, -0.10), (0.70, -0.08), (0.34, -0.07), (0.28, -0.20), (0.20, -0.34), (0.16, -0.60), (0.7, -0.6), (1.5, -0.3)], False)
    skin = [(throat, white), (mask, black)]
    m.body(yellow, skin)
    m.put(both(gill(h, 0.42, -0.30, 0.16, depth=0.20, bow=0.09, n=7)), yellow, skin)
    m.put(along_back(h, 0.34, -0.56, [(0.40, 0.20), (0.28, 0.36), (0.06, 0.42), (-0.20, 0.42), (-0.52, 0.44), (-0.78, 0.36), (-0.84, 0.20)], 14, notch=lambda u: 0.46 - 0.4 * u if u < 0.72 else 0.03, stiff=lambda u: 1.3 if u < 0.7 else 0.8), yellow, [(lambda P: np.minimum(P.w - 0.86, P.u - 0.70), amber)])
    m.put(along_back(h, 0.02, -0.56, [(0.02, 0.16), (-0.18, 0.28), (-0.50, 0.40), (-0.78, 0.38), (-0.84, 0.20)], 11, low=True, notch=lambda u: 0.30 if u < 0.3 else 0.03), yellow, [(oval(-0.55, -0.34, 0.095, 0.095), black), (lambda P: np.minimum(P.w - 0.86, P.u - 0.25), amber)])
    m.put(caudal(h, [(-1.10, 0.30), (-1.10, 0.14), (-1.08, 0.0), (-1.10, -0.14), (-1.10, -0.30)], 9), white)
    m.put(both(paddle((0.06, 0.26, -0.46), (0.16, -0.85, -0.5), (0, -0.5, 0.8), [(0.20, 0.07), (0.44, 0.01), (0.20, -0.09)], 4, 0.10)), yellow, whole=0)
    pectoral(f, h, 0.30, -0.12, [(0.16, 0.12), (0.34, 0.12), (0.36, 0.0), (0.22, -0.11)], amber, n=6, splay=0.75)
    lips(m, [(1.35, -0.085), (1.39, -0.087), (1.42, -0.09)], 0.014, 0.007, black, (90, 40, 40), n=4)
    eye_on(m, 0.70, 0.035, 0.108, (150, 96, 60), black, sink=0.18, ring=0.8)


@fish("Mandarin Dragonet", "Uncommon", cam=-54, tilt=20)
def mandarin(f):
    blue, orange, green, deep = (42, 96, 224), (255, 138, 32), (48, 224, 192), (22, 48, 150)
    h = Hull([(0.90, -0.05), (0.88, 0.0), (0.78, 0.10), (0.60, 0.21), (0.35, 0.27), (0.0, 0.26), (-0.4, 0.17), (-0.76, 0.10)],
             [(0.90, -0.05), (0.88, -0.09), (0.78, -0.15), (0.55, -0.21), (0.25, -0.24), (-0.1, -0.21), (-0.45, -0.14), (-0.76, -0.09)],
             [(0.90, 0), (0.88, 0.08), (0.78, 0.17), (0.55, 0.28), (0.30, 0.29), (0.0, 0.22), (-0.4, 0.12), (-0.76, 0.05)], mid=0.42)
    m = Maker(f, h, [0.02, -0.28, -0.54])
    low = [(1, -0.12), (0.5, -0.165), (0.0, -0.165), (-0.8, -0.10)]
    # its maze of ribbons: orange, every one of them with a thin green border
    P = [[(0.74, -0.07), (0.64, 0.0), (0.54, -0.08), (0.43, -0.02), (0.32, -0.11), (0.20, -0.03), (0.08, -0.11), (-0.05, -0.03), (-0.18, -0.09), (-0.32, -0.02), (-0.46, -0.075), (-0.60, -0.02), (-0.76, -0.03)],
         [(0.50, 0.26), (0.46, 0.14), (0.36, 0.10), (0.28, 0.16), (0.27, 0.27)], [(0.15, 0.28), (0.18, 0.15), (0.12, 0.075), (0.03, 0.10), (0.05, 0.19)],
         [(-0.06, 0.26), (-0.05, 0.13), (-0.14, 0.065), (-0.22, 0.12), (-0.20, 0.22)], [(-0.32, 0.20), (-0.30, 0.10), (-0.39, 0.05), (-0.46, 0.10), (-0.46, 0.17)], [(-0.58, 0.14), (-0.57, 0.07), (-0.66, 0.05), (-0.72, 0.10)]]
    m.body(blue, [(under(low), orange), (anyof(trace(P[0], 0.040), trace(P[1], 0.040), trace(P[3], 0.040)), green), (anyof(*[trace(p, 0.023) for p in P]), orange)], rows=64, seg=48)
    # the tall first sail of a male, with one long spine
    sail = web([(0, y, float(h.top(y)) - 0.04) for y in (0.30, 0.22, 0.14, 0.06)], [(0, 0.10, 1.02), (0, -0.04, 0.80), (0, -0.14, 0.62), (0, -0.16, 0.42)], th=0.032, notch=0.12, vs=[0, 0.32, 0.62, 1])
    m.put(sail, orange, [(lambda P: 0.15 - np.abs(P.w - 0.47), blue)], whole=0)
    m.put(along_back(h, 0.0, -0.58, [(-0.06, 0.26), (-0.20, 0.34), (-0.50, 0.36), (-0.82, 0.32), (-0.86, 0.16)], 9, notch=0.10, vs=[0, 0.5, 0.74, 1]), blue, [(lambda P: 0.12 - np.abs(P.w - 0.62), orange)])
    m.put(along_back(h, -0.10, -0.58, [(-0.18, 0.14), (-0.50, 0.20), (-0.80, 0.20), (-0.84, 0.10)], 7, low=True, notch=0.10, vs=[0, 0.62, 1]), blue, [(lambda P: P.w - 0.62, orange)])
    m.put(caudal(h, [(-1.12, 0.26), (-1.24, 0.17), (-1.29, 0.0), (-1.24, -0.17), (-1.12, -0.26)], 8, y=-0.70, vs=[0, 0.5, 0.80, 1]), orange, [(lambda P: P.w - 0.80, blue)])
    pectoral(f, h, 0.30, -0.06, [(0.26, 0.25), (0.42, 0.20), (0.50, 0.04), (0.44, -0.12), (0.26, -0.20)], orange, n=7, splay=1.05, lift=0.05, notch=0.05, vs=[0, 0.8, 1], marks=[(lambda P: P.w - 0.80, blue)])
    # wide pelvic fins it walks and hovers on
    m.put(both(paddle((0.13, 0.48, -0.17), (0.80, -0.35, -0.42), (0.1, 0.9, 0.0), [(0.26, 0.20), (0.44, 0.10), (0.48, -0.08), (0.36, -0.22), (0.2, -0.24)], 6, 0.16, notch=0.06, vs=[0, 0.55, 0.78, 1])), blue, [(lambda P: 0.115 - np.abs(P.w - 0.665), orange)], whole=0)
    lips(m, [(0.815, -0.085), (0.87, -0.07), (0.90, -0.05)], 0.026, 0.009, orange, deep)
    eyes(f, (0.160, 0.63, 0.165), (0.80, 0.34, 0.46), 0.118, (232, 70, 50), blue, bulge=0.72, look=(0.05, 0.0), skirt=True)


@fish("Lionfish", "Rare", cam=-52, tilt=14)
def lionfish(f):
    red, cream, dark = (205, 45, 40), (255, 240, 230), (120, 20, 20)
    h = Hull([(1.02, -0.04), (1.0, 0.03), (0.88, 0.11), (0.66, 0.23), (0.40, 0.33), (0.05, 0.33), (-0.35, 0.21), (-0.64, 0.12), (-0.84, 0.12)],
             [(1.02, -0.04), (1.0, -0.12), (0.88, -0.20), (0.62, -0.29), (0.30, -0.33), (-0.02, -0.28), (-0.35, -0.17), (-0.64, -0.10), (-0.84, -0.10)],
             [(1.02, 0), (1.0, 0.09), (0.88, 0.16), (0.60, 0.24), (0.30, 0.245), (-0.05, 0.19), (-0.4, 0.10), (-0.84, 0.045)], p=1.1)
    m = Maker(f, h, [0.02, -0.32, -0.60])
    pale = [bar([(y + 0.02, -0.4), (y + 0.03, 0.0), (y - 0.03, 0.4)], w) for y, w in ((0.27, 0.030), (0.155, 0.014), (0.05, 0.030), (-0.055, 0.013), (-0.16, 0.028), (-0.27, 0.013), (-0.38, 0.026), (-0.52, 0.022), (-0.65, 0.020), (-0.77, 0.018))]
    face = [bar([(0.36, -0.40), (0.42, -0.10), (0.40, 0.12), (0.44, 0.4)], 0.015), bar([(0.46, -0.4), (0.56, -0.12), (0.56, 0.12), (0.50, 0.4)], [(0.030, -0.4), (0.022, 0.0), (0.034, 0.4)]),
            trace([(0.98, -0.12), (0.86, -0.10), (0.72, -0.13), (0.60, -0.26)], 0.020), trace([(0.955, 0.045), (0.86, 0.065), (0.78, 0.09)], 0.016), trace([(0.80, -0.30), (0.86, -0.22), (0.93, -0.19)], 0.014)]
    m.body(red, [(anyof(*pale, *face), cream)], rows=64, seg=40)
    m.put(both(gill(h, 0.37, -0.22, 0.16, depth=0.20, bow=0.09, n=5)), red, [(anyof(*pale, *face), cream)])
    bands = lambda n: (lambda P: -np.sin(P.w * n * math.pi))
    two = [(lambda P: np.maximum(0.08 - np.abs(P.w - 0.36), 0.08 - np.abs(P.w - 0.76)), dark)]
    # thirteen poison spines, each with its own little flag
    fl = []
    for i, y in enumerate(np.linspace(0.42, -0.24, 10)):
        ln = 0.80 - 0.05 * abs(i - 4) ** 1.35
        q = V(0, y - 0.18 - 0.030 * i, float(h.top(y)) + ln)
        fl.append(feather((0, y, float(h.top(y)) - 0.05), q, 0.032, (1, 0, 0), bend=(0, 0.05, 0), rows=5, th=0.020))
    m.put(join(*fl), red, [(lambda P: -bands(5)(P), cream)])
    m.put(along_back(h, -0.26, -0.66, [(-0.36, 0.28), (-0.56, 0.36), (-0.80, 0.33), (-0.88, 0.18)], 6, notch=0.08, vs=[0, 0.28, 0.44, 0.68, 0.84, 1]), cream, two)
    m.put(along_back(h, -0.16, -0.62, [(-0.24, 0.22), (-0.48, 0.34), (-0.76, 0.32), (-0.84, 0.16)], 6, low=True, notch=0.08, vs=[0, 0.28, 0.44, 0.68, 0.84, 1]), cream, two)
    m.put(caudal(h, [(-1.26, 0.27), (-1.36, 0.17), (-1.40, 0.0), (-1.36, -0.17), (-1.26, -0.27)], 6, vs=[0, 0.28, 0.44, 0.68, 0.84, 1]), cream, two)
    # the great fans: long banded feathers, joined by skin near the body
    root = h.side(0.30, -0.08, -0.03)
    a, b = unit(V(0.72, -0.66, 0.02)), V(0.02, -0.10, 1)
    b = unit(b - a * (a @ b))
    nrm = np.cross(a, b)
    ang, lens = np.linspace(64, -84, 9), [0.88, 1.06, 1.12, 1.12, 1.07, 0.99, 0.89, 0.77, 0.62]
    fe, mem = [], []
    for i, (g, ln) in enumerate(zip(ang, lens)):
        d = a * math.cos(rad(g)) + b * math.sin(rad(g))
        r0 = root + b * (0.07 - 0.0175 * i)
        fe.append(feather(r0, r0 + d * ln + V(0.0, -0.12, 0), 0.036, nrm, rows=5, th=0.026))
        mem.append((r0, r0 + (d * ln + V(0, -0.12, 0)) * 0.52))
    skin_ = web([q[0] for q in mem], [q[1] for q in mem], nrm, th=0.012, notch=0.22, rows=1)
    pair(f, "Fin_pectoral", join(*fe), red, [(lambda P: -bands(5)(P), cream)])
    pair(f, "Fin_pectoral", skin_, dark, [])
    m.put(both(join(*[feather(h.side(0.34 - 0.05 * i, -0.24, -0.02), h.side(0.34, -0.24) + V(0.16 + 0.05 * i, -0.30 - 0.12 * i, -0.40 + 0.09 * i), 0.034, (0.9, 0.2, 0.4), rows=4) for i in range(2)])), red, [(bands(4), cream)], whole=0)
    # horns over the eyes and fringes on the chin
    m.put(both(join(feather((0.12, 0.66, 0.22), (0.22, 0.60, 0.52), 0.028, (0.3, 1, 0), rows=4), feather((0.10, 0.92, -0.17), (0.16, 0.98, -0.36), 0.022, (0.3, 1, 0), rows=2))), red, [(bands(2), cream)], whole=0)
    lips(m, [(0.86, -0.13), (0.95, -0.09), (1.02, -0.04)], 0.026, 0.014, red, dark, jut=0.02)
    eye_on(m, 0.70, 0.105, 0.115, (236, 176, 60), dark, sink=0.05, fwd=0.4, upw=0.2, seg=12)

# ------------------------------------------------------------------------------- more Rare ones
@fish("Parrotfish", "Rare", cam=-60, tilt=12)
def parrotfish(f):
    teal, pink, deep, mint, tooth = (48, 192, 160), (255, 128, 192), (26, 106, 128), (150, 236, 206), (236, 250, 240)
    h = Hull([(0.96, -0.05), (0.945, 0.04), (0.86, 0.17), (0.68, 0.32), (0.38, 0.43), (0.0, 0.42), (-0.4, 0.29), (-0.72, 0.17), (-0.96, 0.17)],
             [(0.96, -0.05), (0.945, -0.13), (0.86, -0.22), (0.66, -0.33), (0.36, -0.41), (-0.02, -0.39), (-0.4, -0.27), (-0.72, -0.16), (-0.96, -0.16)],
             [(0.96, 0), (0.945, 0.10), (0.86, 0.17), (0.62, 0.25), (0.30, 0.275), (-0.05, 0.235), (-0.45, 0.13), (-0.72, 0.075), (-0.96, 0.045)], p=1.05, q=0.95)
    m = Maker(f, h, [0.04, -0.34, -0.66])
    low = [(1.0, -0.16), (0.7, -0.22), (0.3, -0.24), (-0.2, -0.20), (-0.6, -0.12), (-1.0, -0.12)]
    cheek = [(trace([(0.93, 0.03), (0.83, 0.07), (0.74, 0.12)], 0.022), pink), (trace([(0.58, 0.16), (0.46, 0.14), (0.34, 0.18)], [0.028, 0.03, 0.006]), pink),
             (trace([(0.90, -0.15), (0.72, -0.08), (0.56, -0.05), (0.42, -0.08), (0.34, -0.16)], [0.012, 0.030, 0.030, 0.026, 0.006]), pink)]
    m.body(teal, [(under(low), mint)] + cheek)
    m.put(both(gill(h, 0.38, -0.27, 0.22, depth=0.22, bow=0.10)), teal, [(under(low), mint), cheek[1], cheek[2]])
    # every big scale on its flank has a pink edge
    sc = []
    for r_, z0 in enumerate((0.25, 0.135, 0.02, -0.095)):
        for k in range(7):
            y = 0.24 - 0.155 * k - (0.0775 if r_ % 2 else 0)
            z = z0 * (1 - 0.055 * k) + 0.0
            if y > -0.80 and z < float(h.top(y)) - 0.05 and z > np.interp(y, [p[0] for p in low[::-1]], [p[1] for p in low[::-1]]) + 0.03:
                q = 0.050 * (1 - 0.05 * k)
                sc.append(strip(h, [(y + 0.040, z + q * 1.1), (y - 0.004, z + q * 0.75), (y - 0.022, z), (y - 0.004, z - q * 0.75), (y + 0.040, z - q * 1.1)], [0.003, 0.012, 0.018, 0.012, 0.003], n=6))
    m.put(both(join(*sc)), pink)
    # the parrot's beak
    lips(m, [(0.84, -0.10), (0.92, -0.07), (0.96, -0.05)], 0.026, 0.042, pink, deep, inside=1.0, n=5)
    f.add("Teeth", join(ell((0, 0.915, 0.000), (0.120, 0.150, 0.066), 12, 7), ell((0, 0.900, -0.108), (0.108, 0.136, 0.056), 12, 7)), tooth)
    vs = [0, 0.38, 0.80, 1]
    mid = lambda P: np.minimum(P.w - 0.38, 0.80 - P.w)
    m.put(along_back(h, 0.44, -0.72, [(0.38, 0.15), (0.0, 0.20), (-0.45, 0.22), (-0.80, 0.24), (-0.92, 0.10)], 13, notch=lambda u: 0.14 if u < 0.6 else 0.04, vs=vs), teal, [(mid, pink), (lambda P: P.w - 0.80, deep)])
    m.put(along_back(h, -0.06, -0.72, [(-0.14, 0.14), (-0.50, 0.20), (-0.82, 0.22), (-0.92, 0.10)], 9, low=True, vs=vs), teal, [(mid, pink), (lambda P: P.w - 0.80, deep)])
    m.put(caudal(h, [(-1.50, 0.46), (-1.32, 0.30), (-1.22, 0.10), (-1.22, -0.10), (-1.32, -0.30), (-1.50, -0.44)], 11, curl=lambda u: 0.16 * (0.5 - u), vs=[0, 0.5, 0.86, 1]), teal,
          [(lambda P: np.minimum(np.abs(P.u - 0.5) - 0.29, 0.43 - np.abs(P.u - 0.5)), pink), (lambda P: np.minimum(P.w - 0.86, 0.29 - np.abs(P.u - 0.5)), pink), (lambda P: np.abs(P.u - 0.5) - 0.43, deep)])
    m.put(both(paddle((0.11, 0.34, -0.37), (0.22, -0.85, -0.42), (0, -0.5, 0.8), [(0.22, 0.08), (0.44, 0.02), (0.24, -0.10)], 4, 0.11)), pink, whole=0)
    pectoral(f, h, 0.31, -0.02, [(0.26, 0.18), (0.44, 0.14), (0.46, 0.0), (0.34, -0.12), (0.20, -0.16)], teal, n=8, vs=[0, 0.5, 0.82, 1], marks=[(lambda P: P.w - 0.82, deep)])
    eye_on(m, 0.665, 0.145, 0.110, (255, 176, 60), teal)


@fish("Triggerfish", "Rare", cam=-62, tilt=12)
def triggerfish(f):
    slate, yellow, blue, light = (58, 58, 80), (255, 224, 64), (64, 208, 255), (98, 100, 134)
    h = Hull([(1.0, -0.10), (0.985, -0.055), (0.88, 0.03), (0.66, 0.20), (0.40, 0.40), (0.16, 0.49), (-0.10, 0.46), (-0.44, 0.30), (-0.68, 0.14), (-0.90, 0.13)],
             [(1.0, -0.10), (0.985, -0.15), (0.88, -0.22), (0.66, -0.33), (0.36, -0.46), (0.10, -0.54), (-0.12, -0.46), (-0.44, -0.28), (-0.68, -0.13), (-0.90, -0.12)],
             [(1.0, 0), (0.985, 0.055), (0.88, 0.10), (0.60, 0.17), (0.25, 0.21), (-0.1, 0.18), (-0.44, 0.10), (-0.68, 0.06), (-0.90, 0.045)], p=1.15)
    m = Maker(f, h, [0.0, -0.34, -0.64])
    face = shape([(1.1, 0.02), (0.90, -0.02), (0.60, 0.0), (0.40, -0.04), (0.22, -0.18), (0.02, -0.34), (-0.05, -0.6), (0.5, -0.7), (1.1, -0.4)], False)
    lines = [strip(h, p, w, lift=0.010, step=0.085) for p, w in (([(0.90, 0.0), (0.72, -0.01), (0.55, -0.03), (0.40, -0.10), (0.28, -0.22)], [0.012, 0.022, 0.024, 0.022, 0.006]), ([(0.90, -0.115), (0.76, -0.11), (0.60, -0.135), (0.46, -0.21), (0.36, -0.32)], [0.012, 0.022, 0.024, 0.022, 0.006]))]
    lines += [strip(h, p, 0.012, lift=0.010, taper=True, step=0.10) for p in ([(0.60, 0.20), (0.62, 0.10), (0.57, 0.03)], [(0.47, 0.42), (0.36, 0.37), (0.26, 0.30)], [(0.30, 0.17), (0.18, 0.10), (0.06, 0.06)], [(0.285, 0.23), (0.16, 0.21), (0.04, 0.19)])]
    # rows of keeled scales on its flank, and a pale ring round the root of the tail
    keel = [bar([(y - 0.10, -0.5), (y, 0.0), (y - 0.06, 0.5)], [(0.010, -0.42), (0.018, -0.1), (0.018, 0.2), (0.010, 0.40)]) for y in (0.12, 0.0, -0.12, -0.24, -0.36, -0.48)]
    m.body(slate, [(anyof(*keel), light), (face, yellow), (bar(-0.78, 0.055), blue)], rows=60, seg=36)
    m.put(both(join(*lines)), blue)
    lips(m, [(0.915, -0.125), (0.965, -0.115), (1.0, -0.10)], 0.030, 0.020, blue, (40, 24, 40), n=5)
    f.add("Teeth", join(*[ell((x, 0.988 - abs(x) * 0.35, -0.10 + z), (0.017, 0.018, 0.022), 6, 4) for x in (-0.034, 0.0, 0.034) for z in (0.017, -0.019)]), WHITE)
    # the trigger: a thick first spine that locks, and two small ones behind it
    trig = web([(0, y, float(h.top(y)) - 0.05) for y in (0.36, 0.27, 0.18, 0.08)], [(0, 0.22, 0.86), (0, 0.09, 0.70), (0, 0.0, 0.58), (0, 0.0, 0.50)], th=0.05, notch=0.30, rows=3, stiff=lambda u: 1.5 if u < 0.2 else 0.8)
    m.put(trig, slate, [(lambda P: P.w - 0.72, blue)], whole=0)
    e = [(lambda P: P.w - 0.84, blue), (lambda P: np.minimum(P.w - 0.42, 0.58 - P.w), light)]
    vs = [0, 0.42, 0.58, 0.84, 1]
    m.put(along_back(h, -0.10, -0.68, [(-0.44, 0.56), (-0.46, 0.38), (-0.60, 0.29), (-0.78, 0.22), (-0.84, 0.10)], 10, notch=0.03, vs=vs, curl=0.05), slate, e)
    m.put(along_back(h, -0.10, -0.68, [(-0.38, 0.46), (-0.44, 0.34), (-0.60, 0.27), (-0.78, 0.21), (-0.84, 0.10)], 10, low=True, notch=0.03, vs=vs, curl=-0.05), slate, e)
    m.put(caudal(h, [(-1.70, 0.56), (-1.42, 0.36), (-1.24, 0.18), (-1.20, 0.0), (-1.24, -0.18), (-1.42, -0.36), (-1.70, -0.56)], 11, curl=lambda u: 0.20 * (0.5 - u), vs=[0, 0.45, 0.82, 1]), slate, [(lambda P: P.w - 0.82, blue), (lambda P: 0.09 - np.abs(np.abs(P.u - 0.5) - 0.41), blue)])
    m.put(both(gill(h, 0.30, -0.10, 0.10, depth=0.10, bow=0.03, lift=0.020, n=6)), slate, [(face, yellow)], whole=0)
    pectoral(f, h, 0.24, -0.04, [(0.18, 0.14), (0.27, 0.10), (0.29, 0.0), (0.24, -0.10), (0.15, -0.13)], yellow, n=7, splay=0.8)
    eye_on(m, 0.44, 0.235, 0.105, (255, 150, 50), slate)


# ------------------------------------------------------------------------------- the three round ones
@fish("Pufferfish", "Uncommon", cam=-48, tilt=16)
def pufferfish(f):
    yellow, cream, brown = (240, 205, 80), (255, 250, 225), (140, 100, 50)
    h = Hull([(0.80, 0.02), (0.785, 0.10), (0.70, 0.22), (0.52, 0.36), (0.22, 0.45), (-0.12, 0.42), (-0.45, 0.27), (-0.72, 0.15), (-0.90, 0.13)],
             [(0.80, 0.02), (0.785, -0.06), (0.72, -0.20), (0.55, -0.45), (0.22, -0.62), (-0.12, -0.58), (-0.42, -0.34), (-0.64, -0.12), (-0.90, -0.10)],
             [(0.80, 0), (0.785, 0.10), (0.70, 0.27), (0.50, 0.45), (0.20, 0.55), (-0.12, 0.49), (-0.45, 0.25), (-0.70, 0.10), (-0.90, 0.05)], mid=0.46, q=0.95)
    m = Maker(f, h, [-0.38, -0.62])
    low = [(0.85, -0.08), (0.6, -0.12), (0.3, -0.10), (0.0, -0.06), (-0.4, -0.05), (-0.95, -0.03)]
    # dark saddles over the back that break up into round spots, each one a little different
    r = random.Random(4)
    blobs = [oval(y, z, a, b_, turn=t, wob=0.07, k=3, seed=r.uniform(0, 6)) for y, z, a, b_, t in (
        (0.50, 0.36, 0.10, 0.10, -30), (0.22, 0.47, 0.13, 0.13, 0), (-0.12, 0.44, 0.13, 0.13, 10), (-0.46, 0.28, 0.09, 0.09, 20),
        (0.30, 0.22, 0.075, 0.07, 0), (0.07, 0.25, 0.075, 0.07, 0), (0.15, 0.07, 0.06, 0.055, 0), (0.36, 0.06, 0.05, 0.045, 0), (-0.26, 0.23, 0.075, 0.07, 0), (-0.05, 0.10, 0.062, 0.058, 0),
        (-0.22, 0.08, 0.06, 0.05, 0), (-0.40, 0.09, 0.06, 0.05, 0), (-0.60, 0.14, 0.055, 0.05, 0), (-0.76, 0.06, 0.045, 0.04, 0), (0.62, 0.17, 0.04, 0.035, 0))]
    m.body(yellow, [(anyof(*blobs), brown), (under(low), cream)], rows=54, seg=60)
    # short prickles on the blown-up belly
    y, d = spread(h, 24, 0.60, -0.34, seed=3, low=-88, high=-16)
    P, D = h.pt(y, d), h.nrm(y, d)
    m.put(both(quills(P - D * 0.01, D + V(0, -0.35, 0), 0.075, 0.020, 3)), cream)
    vs = [0, 0.6, 1]
    m.put(along_back(h, -0.40, -0.62, [(-0.52, 0.22), (-0.66, 0.26), (-0.76, 0.18), (-0.76, 0.08)], 7), yellow)
    m.put(along_back(h, -0.44, -0.64, [(-0.55, 0.18), (-0.68, 0.22), (-0.78, 0.14), (-0.77, 0.06)], 6, low=True), yellow)
    m.put(caudal(h, [(-1.24, 0.27), (-1.36, 0.15), (-1.40, 0.01), (-1.36, -0.13), (-1.24, -0.25)], 9, vs=[0, 0.40, 0.58, 0.84, 1]), yellow, [(lambda P: np.maximum(P.w - 0.84, np.minimum(P.w - 0.40, 0.58 - P.w)), brown)])
    pectoral(f, h, 0.06, -0.12, [(0.16, 0.19), (0.28, 0.17), (0.33, 0.02), (0.27, -0.14), (0.15, -0.18)], yellow, n=8, splay=1.2, width=0.20)
    # four fused teeth behind soft lips
    lips(m, [(0.783, 0.01), (0.793, 0.017), (0.80, 0.02)], 0.036, 0.024, yellow, (110, 50, 50), n=5)
    f.add("Teeth", join(ell((0, 0.800, 0.040), (0.062, 0.034, 0.024), 8, 5), ell((0, 0.797, 0.000), (0.056, 0.034, 0.024), 8, 5)), WHITE)
    eyes(f, h.side(0.52, 0.20, -0.02), (0.86, 0.42, 0.22), 0.155, (72, 176, 170), yellow, bulge=0.60, pupil=36, skirt=True)


@fish("Porcupinefish", "Uncommon", cam=-46, tilt=14)
def porcupine(f):
    sandy, cream, brown = (200, 176, 128), (255, 246, 220), (106, 74, 32)
    h = Hull([(0.98, -0.02), (0.965, 0.07), (0.88, 0.18), (0.70, 0.30), (0.40, 0.38), (0.0, 0.38), (-0.42, 0.26), (-0.76, 0.12), (-0.98, 0.11)],
             [(0.98, -0.02), (0.965, -0.11), (0.88, -0.22), (0.68, -0.34), (0.36, -0.42), (0.0, -0.40), (-0.42, -0.26), (-0.76, -0.10), (-0.98, -0.09)],
             [(0.98, 0), (0.965, 0.16), (0.88, 0.32), (0.68, 0.43), (0.38, 0.455), (0.0, 0.40), (-0.42, 0.24), (-0.76, 0.10), (-0.98, 0.045)], mid=0.48, q=0.9)
    m = Maker(f, h, [-0.40, -0.70])
    low = [(1.0, -0.13), (0.7, -0.17), (0.3, -0.17), (-0.1, -0.13), (-0.5, -0.08), (-1.0, -0.05)]
    # broad dusky saddles: over the eyes, behind the head, on the back
    sad = anyof(allof(bar([(0.72, -0.4), (0.68, 0.15), (0.70, 0.5)], [(0.006, -0.15), (0.05, 0.10), (0.085, 0.4)]), over([(1, -0.10), (0, -0.10)])),
                allof(oval(0.26, 0.42, 0.13, 0.25, wob=0.06, k=4)), oval(-0.16, 0.40, 0.13, 0.17, wob=0.06, k=3), oval(-0.52, 0.24, 0.09, 0.11), oval(0.14, 0.0, 0.05, 0.10, turn=10))
    m.body(sandy, [(sad, brown), (under(low), cream)], rows=40, seg=40)
    # long two-rooted quills, folded half back, each on its own dark spot of skin
    y, d = spread(h, 58, 0.60, -0.70, seed=5, low=-86, high=87, keep=lambda y, d: not (y > 0.44 and -14 < d < 50) and not (y < 0.22 and y > -0.02 and -32 < d < 8))
    P, D = h.pt(y, d), h.nrm(y, d)
    L = 0.34 * np.interp(y, [-0.70, -0.2, 0.3, 0.60], [0.55, 1.0, 1.0, 0.72])
    m.put(both(quills(P - D * 0.015, D * 0.78 + V(0, -0.72, 0), L, 0.024, 4)), cream)
    m.put(along_back(h, -0.52, -0.74, [(-0.62, 0.20), (-0.76, 0.26), (-0.88, 0.18), (-0.88, 0.08)], 6), sandy)
    m.put(along_back(h, -0.54, -0.74, [(-0.64, 0.17), (-0.78, 0.22), (-0.89, 0.14), (-0.88, 0.06)], 6, low=True), sandy)
    m.put(caudal(h, [(-1.26, 0.20), (-1.36, 0.12), (-1.40, 0.01), (-1.36, -0.10), (-1.26, -0.18)], 8), sandy)
    pectoral(f, h, 0.10, -0.12, [(0.18, 0.20), (0.32, 0.17), (0.36, 0.02), (0.29, -0.14), (0.16, -0.18)], sandy, n=8, splay=1.2, width=0.20)
    lips(m, [(0.958, -0.045), (0.972, -0.03), (0.98, -0.02)], 0.036, 0.020, sandy, (90, 44, 40), n=5)
    f.add("Teeth", join(ell((0, 0.985, -0.002), (0.078, 0.032, 0.022), 8, 5), ell((0, 0.980, -0.040), (0.070, 0.032, 0.022), 8, 5)), WHITE)
    eyes(f, h.side(0.70, 0.10, -0.035), (0.84, 0.50, 0.16), 0.205, (252, 214, 110), brown, bulge=0.62, pupil=42, look=(0.06, 0.02), seg=16, skirt=True)


@fish("Sea Urchin Puff", "Uncommon", cam=-36, tilt=14)
def urchin(f):
    violet, lilac, night = (74, 32, 96), (176, 112, 224), (26, 10, 32)
    R0 = 0.56
    ball = lambda s: [(0.10 + R0 * math.cos(x), s * R0 * math.sin(x)) for x in np.linspace(0.0, 2.55, 11)]
    h = Hull(ball(1) + [(-0.60, 0.15), (-0.76, 0.12)], [(p[0], p[1]) for p in ball(-1)] + [(-0.60, -0.15), (-0.76, -0.12)],
             [(p[0], p[1]) for p in ball(1)] + [(-0.60, 0.12), (-0.76, 0.05)])
    m = Maker(f, h, [-0.34, -0.55])
    # the bare face and belly are lilac; ten rows of tube feet run over the shell like on a real urchin
    face = lambda P: 0.42 - np.sqrt((P.x * 0.86) ** 2 + (P.z + 0.10) ** 2 + (np.minimum(P.y - 0.55, 0) * 1.2) ** 2)
    m.body(violet, [(face, lilac)], rows=36, seg=36)
    dots = []
    for dg in (62, 26, -10, -46, 84):
        for y in (0.30, 0.14, -0.02, -0.18):
            q = h.pt(y, dg)
            if 0.42 - math.sqrt((q[0] * 0.86) ** 2 + (q[2] + 0.10) ** 2 + (min(q[1] - 0.55, 0) * 1.2) ** 2) < -0.06:
                M = frame(q, h.nrm(y, dg))
                dots.append(dome((0, 0, 1), 0.032, 90, 5, 1).xf(M @ S(1, 1, 0.5)))
    m.put(both(join(*dots)), lilac)
    # spines everywhere, long ones and short ones, standing straight off the shell
    keep = lambda y, d: np.linalg.norm(h.pt(y, d) - h.side(0.52, 0.07)) > 0.24 and (lambda q: math.sqrt((q[0] * 0.86) ** 2 + (q[2] + 0.10) ** 2 + (min(q[1] - 0.55, 0) * 1.2) ** 2) > 0.47)(h.pt(y, d))
    y, d = spread(h, 78, 0.56, -0.44, seed=8, low=-89, high=89, keep=keep)
    P, D = h.pt(y, d), h.nrm(y, d)
    k = np.arange(len(y))
    L = np.where(k % 3 == 0, 0.62, np.where(k % 3 == 1, 0.48, 0.34)) * np.interp(y, [-0.44, -0.2, 0.3, 0.56], [0.75, 1, 1, 0.75])
    r = np.random.default_rng(2)
    D2 = D + r.normal(0, 0.09, D.shape)
    for own, col, q in ((k % 3 != 2, night, 0.027), (k % 3 == 2, lilac, 0.024)):  # the short ones are pale
        m.put(both(quills(P[own] - D[own] * 0.02, D2[own], L[own], q, 4)), col, whole=0)
    m.put(along_back(h, -0.42, -0.62, [(-0.56, 0.16), (-0.70, 0.22), (-0.80, 0.12)], 5), lilac)
    m.put(along_back(h, -0.42, -0.62, [(-0.56, 0.16), (-0.70, 0.22), (-0.80, 0.12)], 5, low=True), lilac)
    m.put(caudal(h, [(-1.06, 0.28), (-1.18, 0.15), (-1.22, 0.0), (-1.18, -0.15), (-1.06, -0.28)], 9, vs=[0, 0.7, 1]), lilac, [(lambda P: P.w - 0.70, violet)])
    pectoral(f, h, 0.20, -0.16, [(0.20, 0.18), (0.36, 0.14), (0.40, 0.0), (0.33, -0.14), (0.18, -0.17)], lilac, n=7, splay=1.6, width=0.16, vs=[0, 0.7, 1], marks=[(lambda P: P.w - 0.70, violet)])
    # a small round mouth with the beak showing
    q = np.linspace(0, TAU, 11)
    f.add("Head", wire(np.stack([np.cos(q) * 0.078, 0.655 - 0.35 * np.cos(q) ** 2 * 0.078, -0.165 + np.sin(q) * 0.050], 1), 0.024, 4), violet)
    f.add("Mouth", ell((0, 0.643, -0.165), (0.072, 0.014, 0.045), 9, 5), night)
    f.add("Teeth", ell((0, 0.650, -0.146), (0.046, 0.018, 0.024), 7, 5), WHITE)
    eyes(f, h.side(0.545, 0.055, -0.01), (0.62, 0.78, 0.10), 0.165, (255, 120, 190), violet, bulge=0.60, pupil=38, seg=16, skirt=True)


# ------------------------------------------------------------------------------- flat on the sand
@fish("Flounder", "Uncommon", view="top", cam=-52, tilt=42)
def flounder(f):
    brown, cream, dark, pale = (176, 154, 112), (230, 216, 184), (90, 74, 48), (230, 216, 184)
    # built like a tall fish seen from the side; at the end it lies down on its blind side
    h = Hull([(0.98, -0.03), (0.965, 0.03), (0.86, 0.15), (0.60, 0.36), (0.22, 0.52), (-0.12, 0.49), (-0.48, 0.29), (-0.72, 0.13), (-0.90, 0.12)],
             [(0.98, -0.03), (0.965, -0.09), (0.86, -0.18), (0.60, -0.35), (0.22, -0.51), (-0.12, -0.49), (-0.48, -0.29), (-0.72, -0.13), (-0.90, -0.12)],
             [(0.98, 0), (0.965, 0.045), (0.86, 0.085), (0.60, 0.125), (0.22, 0.14), (-0.12, 0.12), (-0.48, 0.075), (-0.72, 0.05), (-0.90, 0.04)], q=0.85)
    m = Maker(f, h, [0.08, -0.26, -0.58], limb="SpineV1")
    up = lambda g: lambda P: np.minimum(P.x - 0.004, g(P))
    r = random.Random(12)
    big = [(0.30, 0.24, 0.085), (0.02, 0.27, 0.08), (0.36, -0.22, 0.08), (0.06, -0.24, 0.09), (-0.28, 0.14, 0.07), (-0.26, -0.16, 0.07), (0.24, 0.42, 0.04), (0.20, -0.42, 0.04), (-0.12, 0.40, 0.035), (-0.14, -0.40, 0.035), (-0.42, -0.03, 0.03), (0.46, 0.33, 0.04), (0.50, -0.32, 0.04), (-0.78, 0.03, 0.04)]
    rings_ = [oval(y, z, q, q * 0.9, wob=0.05, k=3, seed=r.uniform(0, 6)) for y, z, q in big]
    eye_ = [oval(y, z, q * 0.46, q * 0.42) for y, z, q in big[:6]]
    m.body(brown, [(up(anyof(*rings_)), dark), (up(anyof(*eye_)), pale), (lambda P: -P.x - 0.004, cream)], rows=60, seg=56)
    m.put(gill(h, 0.38, -0.27, 0.16, depth=0.20, bow=0.10), brown, [(up(anyof(*rings_)), dark)])
    m.put(strip(h, [(0.40, 0.02), (0.33, 0.10), (0.22, 0.14), (0.11, 0.10), (0.03, 0.02), (-0.10, 0.0), (-0.5, 0.0), (-0.88, 0.0)], 0.008, lift=0.010, step=0.075), dark)
    # one long fin runs all round it, rippling
    wave = lambda k, s: (lambda u: s * 0.20 * math.sin(u * k * TAU + 0.6))
    frn = [(lambda P: np.minimum(0.17 - np.abs((P.u * 6) % 1 - 0.5), 0.75 - P.w) * 0.3, brown)]
    fr = lambda s: along_back(h, 0.80 if s > 0 else 0.60, -0.70, [(0.86 if s > 0 else 0.62, 0.06), (0.50, 0.13), (0.10, 0.20), (-0.30, 0.23), (-0.66, 0.20), (-0.82, 0.10)], 17, low=s < 0, notch=0.08, rows=2, bow=wave(2.2, 1), th=0.024)
    for s in (1, -1):
        m.put(fr(s), pale, frn)
    m.put(caudal(h, [(-1.18, 0.26), (-1.30, 0.16), (-1.34, 0.0), (-1.30, -0.16), (-1.18, -0.26)], 9, bow=0.05, vs=[0, 0.45, 0.62, 1]), pale, [(lambda P: np.minimum(P.w - 0.45, 0.62 - P.w), dark)])
    g = paddle(h.side(0.32, -0.06, -0.02), (0.45, -0.9, -0.1), (0, -0.1, 1), [(0.16, 0.12), (0.30, 0.09), (0.32, 0.0), (0.24, -0.09), (0.12, -0.10)], 6, 0.12, vs=[0, 0.45, 0.65, 1])
    on, off = cut(g, lambda P: 0.10 - np.abs(P.w - 0.55))
    f.add("Fin_pectoral", on, dark), f.add("Fin_pectoral", off, brown)
    f.add("Head", paddle((0.03, 0.56, -0.33), (0.1, -0.6, -0.8), (0, -0.8, 0.6), [(0.14, 0.05), (0.22, 0.0), (0.12, -0.06)], 4, 0.08), pale)
    # a crooked mouth, and both eyes on top, one a little ahead of the other
    lips(m, [(0.84, -0.115), (0.93, -0.085), (0.98, -0.03)], 0.022, 0.012, brown, (80, 40, 36), n=5)
    for y, z, q in ((0.74, 0.070, 0.105), (0.655, -0.125, 0.105)):
        p = h.side(y, z)
        f.add("Head", ell(p - V(0.03, 0, 0), (0.085, 0.125, 0.115), 12, 7), brown)
        eyes(f, p + V(0.035, 0, 0), (0.92, 0.34, 0.12 * (1 if z > 0 else -1)), q, (232, 170, 62), brown, sides=(1,), bulge=0.72, up=(0, 0, 1), look=(0.12, 0))
    f.last = R("y", -90)


# ------------------------------------------------------------------------------- hunters
def fangs(rows, r=0.012):
    """teeth: rows of (foot, tip)"""
    return quills([a for a, _ in rows], [np.subtract(b, a) for a, b in rows], [float(np.linalg.norm(np.subtract(b, a))) for a, b in rows], r, 4)


@fish("Barracuda", "Rare", cam=-62, tilt=12)
def barracuda(f):
    steel, silver, ink, back = (144, 160, 176), (224, 232, 240), (42, 58, 74), (96, 114, 132)
    # the head without its lower jaw; the jaw is a piece of its own that hangs open a little and juts out
    h = Hull([(1.60, 0.0), (1.585, 0.028), (1.42, 0.065), (1.12, 0.12), (0.80, 0.185), (0.40, 0.235), (0.0, 0.24), (-0.5, 0.205), (-0.95, 0.125), (-1.20, 0.10), (-1.38, 0.11)],
             [(1.60, 0.0), (1.585, -0.020), (1.42, -0.035), (1.14, -0.045), (1.00, -0.07), (0.86, -0.165), (0.40, -0.235), (0.0, -0.24), (-0.5, -0.20), (-0.95, -0.115), (-1.38, -0.09)],
             [(1.60, 0), (1.585, 0.030), (1.42, 0.058), (1.12, 0.10), (0.80, 0.15), (0.40, 0.185), (0.0, 0.185), (-0.5, 0.15), (-0.95, 0.085), (-1.38, 0.04)], q=0.9)
    m = Maker(f, h, [0.10, -0.42, -0.92])
    low = [(1.7, -0.01), (1.2, 0.0), (0.9, -0.03), (0.4, -0.05), (-0.4, -0.05), (-1.4, -0.03)]
    top = [(1.7, 0.045), (1.2, 0.085), (0.8, 0.125), (0.3, 0.155), (-0.4, 0.140), (-1.0, 0.075), (-1.4, 0.07)]
    bars = [allof(bar([(y - 0.02, -0.1), (y, 0.05), (y + 0.05, 0.25)], [(0.004, -0.03), (0.020, 0.06), (0.026, 0.24)]), over([(1, 0.0), (-1.4, 0.0)])) for y in np.linspace(0.62, -1.12, 14)]
    ink_ = [oval(y, z, a, a * 0.8, wob=0.15, seed=y * 9) for y, z, a in ((-0.52, -0.09, 0.040), (-0.74, -0.07, 0.034), (-0.30, -0.13, 0.026), (-0.88, -0.04, 0.026), (0.02, -0.12, 0.022))]
    m.body(steel, [(over(top), back), (under(low), silver), (anyof(*bars, *ink_), ink)], rows=64, seg=36)
    m.put(both(gill(h, 0.62, -0.17, 0.10, depth=0.26, bow=0.12, lift=0.022)), steel, [(over(top), back), (under(low), silver)])
    m.put(both(strip(h, [(0.56, 0.09), (0.2, 0.055), (-0.4, 0.045), (-1.0, 0.03), (-1.34, 0.01)], 0.008, lift=0.009, step=0.20)), ink)
    # lower jaw, longer than the upper one, with fangs you can see when it is shut too
    J = T(0, 0.96, -0.082) @ R("x", -4.5)
    j = Hull([(0.74, 0.0), (0.72, 0.018), (0.50, 0.012), (0.2, 0.0), (0.0, 0.03), (-0.16, 0.05)], [(0.74, 0.0), (0.72, -0.022), (0.50, -0.045), (0.2, -0.078), (0.0, -0.100), (-0.16, -0.095)], [(0.74, 0), (0.72, 0.026), (0.50, 0.050), (0.2, 0.088), (0.0, 0.118), (-0.16, 0.11)], mid=0.7)
    ys = j.rings(0.74, -0.16, 9)
    G = j.pt(ys[:, None], np.linspace(0, 360, 14, endpoint=False)[None])
    fs = grid_faces(10, 14, True)
    jaw = Skin(G.reshape(-1, 3), smooth(G.reshape(-1, 3), fs, np.repeat(np.stack([ys * 0, ys, j.prof(ys)[3]], 1), 14, 0)), fs)
    f.add("Head", jaw.xf(J), silver)
    f.add("Mouth", ell((0, 1.17, -0.052), (0.072, 0.34, 0.040), 12, 7, R("x", -3.5)), (150, 60, 70))
    te = []
    for s in (1, -1):
        for y, ln in ((1.55, 0.060), (1.44, 0.030), (1.34, 0.048), (1.23, 0.026), (1.12, 0.024)):
            x = float(h.prof(y)[2]) * 0.80
            te.append(((x * s, y, -0.012), (x * s * 1.02, y + 0.012, -0.030 - ln)))
        for y, ln in ((0.67, 0.070), (0.54, 0.034), (0.43, 0.046), (0.32, 0.028), (0.21, 0.022)):
            x = float(j.prof(y)[2]) * 0.78
            p, q = (J @ np.array([x * s, y, 0.0, 1]))[:3], (J @ np.array([x * s, y + 0.008, 0.012 + ln, 1]))[:3]
            te.append((p, q))
    f.add("Teeth", fangs(te, 0.016), WHITE)
    m.put(along_back(h, 0.18, -0.12, [(0.08, 0.17), (-0.04, 0.17), (-0.16, 0.11), (-0.22, 0.03)], 5, notch=0.16), back)
    m.put(along_back(h, -0.62, -0.90, [(-0.78, 0.23), (-0.86, 0.14), (-0.98, 0.08), (-1.06, 0.06)], 6, notch=0.03), back, [(lambda P: P.w - 0.68, ink)])
    m.put(along_back(h, -0.62, -0.90, [(-0.78, 0.22), (-0.86, 0.13), (-0.98, 0.07), (-1.06, 0.05)], 6, low=True, notch=0.03), back)
    m.put(caudal(h, [(-1.86, 0.46), (-1.68, 0.24), (-1.56, 0.03), (-1.68, -0.20), (-1.86, -0.42)], 11, curl=lambda u: 0.16 * (0.5 - u), vs=[0, 0.45, 0.86, 1]), back, [(lambda P: np.minimum(P.w - 0.45, 0.42 - np.abs(P.u - 0.5)), ink), (lambda P: np.minimum(P.w - 0.86, np.abs(P.u - 0.5) - 0.30), silver)])
    m.put(both(paddle((0.06, 0.10, -0.215), (0.22, -0.85, -0.5), (0, -0.5, 0.8), [(0.14, 0.05), (0.24, 0.01), (0.12, -0.06)], 4, 0.07)), silver)
    pectoral(f, h, 0.50, -0.07, [(0.18, 0.08), (0.30, 0.04), (0.26, -0.03), (0.14, -0.07)], back, n=5, width=0.08, splay=0.5)
    eye_on(m, 0.985, 0.058, 0.088, (246, 206, 70), steel, sink=0.05, fwd=0.35)


@fish("Swordfish", "Rare", cam=-58, tilt=13)
def swordfish(f):
    blue, silver, navy, gleam = (40, 80, 170), (205, 215, 235), (25, 45, 110), (96, 146, 224)
    h = Hull([(1.02, 0.02), (1.0, 0.055), (0.86, 0.13), (0.62, 0.235), (0.30, 0.31), (-0.05, 0.29), (-0.5, 0.19), (-0.95, 0.085), (-1.18, 0.060), (-1.30, 0.075)],
             [(1.02, 0.02), (1.0, -0.035), (0.86, -0.12), (0.62, -0.21), (0.28, -0.28), (-0.05, -0.27), (-0.5, -0.175), (-0.95, -0.075), (-1.18, -0.045), (-1.30, -0.06)],
             [(1.02, 0), (1.0, 0.055), (0.86, 0.125), (0.60, 0.20), (0.28, 0.235), (-0.05, 0.215), (-0.5, 0.14), (-0.95, 0.07), (-1.18, 0.055), (-1.30, 0.045)], q=0.95)
    m = Maker(f, h, [-0.02, -0.50, -0.94])
    low = [(1.1, -0.02), (0.8, -0.035), (0.4, -0.06), (-0.2, -0.07), (-0.8, -0.03), (-1.3, -0.01)]
    top = [(1.1, 0.065), (0.8, 0.12), (0.4, 0.175), (-0.1, 0.165), (-0.6, 0.095), (-1.3, 0.030)]
    shine = trace([(0.62, 0.095), (0.3, 0.115), (-0.1, 0.105), (-0.5, 0.060), (-1.0, 0.018)], [0.006, 0.022, 0.024, 0.018, 0.004])
    m.body(blue, [(over(top), navy), (under(low), silver), (shine, gleam)], rows=60, seg=40)
    m.put(both(gill(h, 0.42, -0.20, 0.15, depth=0.26, bow=0.12)), blue, [(over(top), navy), (under(low), silver)])
    # the sword: flat, sharp on both edges, a third of the whole fish
    y = np.array([0.90, 1.02, 1.14, 1.40, 1.80, 2.16, 2.24])
    w, t = np.array([0.110, 0.088, 0.074, 0.068, 0.056, 0.030, 0.003]), np.array([0.085, 0.054, 0.038, 0.032, 0.026, 0.016, 0.003])
    z = np.array([0.035, 0.030, 0.026, 0.024, 0.024, 0.024, 0.024])
    a = np.linspace(0, TAU, 10, endpoint=False)
    G = np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 1.1 * w[:, None], np.repeat(y[:, None], 10, 1), z[:, None] + np.sin(a) * t[:, None]], 2).reshape(-1, 3)
    fs = grid_faces(len(y), 10, True)
    bill = Skin(G, smooth(G, fs, np.repeat(np.stack([y * 0, y, z], 1), 10, 0)), fs)
    on, off = cut(bill, lambda P: P.z - np.interp(P.y, y, z) + 0.002)
    f.add("Head", on, navy), f.add("Head", off, silver)
    # short lower jaw, open a crack
    j = np.array([(0.80, 0.105, 0.060), (0.96, 0.080, 0.045), (1.10, 0.050, 0.030), (1.20, 0.024, 0.016), (1.235, 0.004, 0.004)])
    zc = np.array([-0.050, -0.045, -0.040, -0.034, -0.030])
    G = np.stack([np.cos(a) * j[:, 1:2], np.repeat(j[:, :1], 10, 1), zc[:, None] + np.sin(a) * j[:, 2:3]], 2).reshape(-1, 3)
    fs = grid_faces(5, 10, True)
    f.add("Head", Skin(G, smooth(G, fs, np.repeat(np.stack([zc * 0, j[:, 0], zc], 1), 10, 0)), fs), silver)
    f.add("Mouth", join(both(strip(h, [(1.0, -0.005), (0.90, -0.012), (0.78, -0.030), (0.72, -0.045)], [0.016, 0.014, 0.010, 0.004], lift=0.008)), ell((0, 1.05, 0.0), (0.050, 0.12, 0.016), 8, 5)), (56, 24, 46))
    # the tall sickle on its back, the tiny second one, the same two below
    lead, trail = spl([(0.42, 0.24), (0.22, 0.62), (0.02, 0.88), (-0.14, 1.00)], 60), spl([(-0.14, 1.00), (-0.03, 0.78), (0.02, 0.55), (0.04, 0.36), (-0.02, 0.24)], 60)
    m.put(sickle(lead, trail, 0.052, 9), navy)
    m.put(sickle(spl([(-0.52, -0.15), (-0.62, -0.32), (-0.76, -0.46)], 40), spl([(-0.76, -0.46), (-0.70, -0.32), (-0.72, -0.20), (-0.78, -0.09)], 40), 0.034, 6), navy)
    m.put(sickle(spl([(-1.00, 0.06), (-1.06, 0.13), (-1.16, 0.17)], 20), spl([(-1.16, 0.17), (-1.13, 0.10), (-1.16, 0.045)], 20), 0.022, 4), navy)
    m.put(sickle(spl([(-1.00, -0.05), (-1.06, -0.11), (-1.16, -0.15)], 20), spl([(-1.16, -0.15), (-1.13, -0.09), (-1.16, -0.03)], 20), 0.022, 4), navy)
    for s in (1, -1):
        m.put(sickle(spl([(-1.14, 0.02 * s), (-1.34, 0.30 * s), (-1.62, 0.62 * s), (-1.80, 0.74 * s)], 60), spl([(-1.80, 0.74 * s), (-1.62, 0.52 * s), (-1.48, 0.26 * s), (-1.43, 0.0)], 60), 0.050, 9), navy)
    # the broad keel on each side of the tail root
    m.put(both(sickle(spl([(-0.96, 0.050), (-1.10, 0.115), (-1.24, 0.120)], 20), spl([(-1.24, 0.120), (-1.36, 0.09), (-1.42, 0.01)], 20), 0.030, 5).xf(R("y", 90) @ T(0, 0, 0)).xf(T(0, 0, 0.010))), navy)
    root = h.side(0.36, -0.13, -0.03)
    g = sickle(spl([(0.0, 0.05), (0.26, 0.05), (0.52, -0.02), (0.66, -0.10)], 40), spl([(0.66, -0.10), (0.42, -0.09), (0.16, -0.07), (0.0, -0.05)], 40), 0.026, 7)
    pair(f, "Fin_pectoral", g.xf(frame_of(root, unit(V(0.50, -0.80, -0.36)), V(0.15, 0.2, 1))), navy)
    eye_on(m, 0.80, 0.055, 0.125, (70, 150, 235), blue, sink=0.10, fwd=0.3, pupil=40)


def frame_of(root, a, b):
    """puts a fin drawn in the (y, z) plane onto the body: its y runs along a, its z along b"""
    a = unit(np.asarray(a, float))
    b = unit(np.asarray(b, float) - a * (a @ np.asarray(b, float)))
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = np.cross(a, b), a, b, root
    return M


def sickle(lead, trail, th, n, cs=(0.0, 0.10, 0.34, 0.68, 1.0)):
    """a stiff fin like a wing: thick rounded front edge (lead), sharp back edge (trail); both start at the body and
    meet in the tip. Smooth, no rays. Points are (y, z)."""
    A, B = even(np.asarray(lead, float), n), even(np.asarray(trail, float)[::-1], n)
    s = np.linspace(0, 1, n)
    P, Q = [], []
    fat = np.interp(cs, [0, 0.06, 0.12, 0.34, 0.68, 1.0], [0.10, 0.75, 1.0, 0.95, 0.5, 0.05])
    for i in range(n):
        k = max(1 - s[i] ** 1.5, 0.06)
        for c, q in zip(cs, fat):
            y, z = A[i] + (B[i] - A[i]) * c
            P.append((th * q * k, y, z)), Q.append((0, y, z))
    P, Q = np.array(P), np.array(Q)
    m = len(cs)
    fs = grid_faces(n, m, False)
    out = []
    v = np.vstack([P, P * V(-1, 1, 1)])
    f_ = np.vstack([fs, fs + len(P), np.array([(i * m, (i + 1) * m, (i + 1) * m + len(P)) for i in range(n - 1)] + [(i * m, (i + 1) * m + len(P), i * m + len(P)) for i in range(n - 1)])])
    mid = Q + V(0, 0, 0)
    c0 = np.array([A[i] + (B[i] - A[i]) * 0.25 for i in range(n)])
    ref = np.repeat(np.stack([c0[:, 0] * 0, c0[:, 0], c0[:, 1]], 1), m, 0)
    side_ = smooth(P, fs, P * V(-1, 1, 1))
    # the front edge looks forward
    d = A - B
    d = np.stack([d[:, 0] * 0, d[:, 0], d[:, 1]], 1)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    side_ = side_.reshape(n, m, 3)
    side_[:, 0] = d
    side_[:, 1] = side_[:, 1] * 0.8 + d * 0.6
    side_ = side_.reshape(-1, 3)
    side_ /= np.maximum(np.linalg.norm(side_, axis=1, keepdims=True), 1e-9)
    return Skin(v, np.vstack([side_, side_ * V(-1, 1, 1)]), f_)


# ------------------------------------------------------------------------------- see-through
@fish("Glass Shrimp Fry", "Common", cam=-66, tilt=12)
def shrimp(f):
    glass, white, blue, amber = (216, 244, 255), (255, 255, 255), (138, 208, 255), (255, 158, 92)
    T_ = "t60"
    # carapace, then six tail rings bent like a real shrimp's; a path down the middle and a half height along it
    path = spl([(0.62, 0.10), (0.30, 0.14), (-0.04, 0.17), (-0.36, 0.13), (-0.64, -0.02), (-0.86, -0.24), (-1.00, -0.46)], 200)

    def tube_(y0, y1, prof, n, seg=16, flare=0.0):
        """a piece of shell: prof = (share, half width, up, down)"""
        p = path
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) / np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1))
        s = np.linspace(y0, y1, n)
        C = np.stack([np.interp(s, d, p[:, k]) for k in (0, 1)], 1)
        D = np.stack([np.interp(np.minimum(s + 0.01, 1), d, p[:, k]) - np.interp(np.maximum(s - 0.01, 0), d, p[:, k]) for k in (0, 1)], 1)
        D /= np.linalg.norm(D, axis=1, keepdims=True)
        U = np.stack([-D[:, 1], D[:, 0]], 1) * np.where(D[:, :1] < 0, -1, 1)
        pr = np.array(prof, float)
        W = [np.interp(s, pr[:, 0], pr[:, k]) for k in (1, 2, 3)]
        a = np.linspace(0, TAU, seg, endpoint=False)
        ca, sa = np.cos(a), np.sin(a)
        grow = 1 + flare * np.linspace(0, 1, n) ** 2
        G = np.array([[(ca[j] * W[0][i] * grow[i], *(C[i] + U[i] * sa[j] * (W[1][i] if sa[j] > 0 else W[2][i]) * grow[i])) for j in range(seg)] for i in range(n)])
        fs = grid_faces(n, seg, True)
        v = G.reshape(-1, 3)
        return Skin(v, smooth(v, fs, np.repeat(np.stack([C[:, 0] * 0, C[:, 0], C[:, 1]], 1), seg, 0)), fs)
    prof = [(0, 0.115, 0.13, 0.15), (0.06, 0.155, 0.17, 0.20), (0.18, 0.185, 0.215, 0.25), (0.34, 0.185, 0.225, 0.24), (0.42, 0.17, 0.215, 0.20), (0.60, 0.145, 0.185, 0.165), (0.80, 0.10, 0.125, 0.115), (1.0, 0.052, 0.062, 0.06)]
    cap = tube_(0.0, 0.40, prof, 8, 16, 0.03)
    nose = ell((0, 0.615, 0.095), (0.118, 0.10, 0.138), 14, 7)
    nose, _ = cut(as_skin(nose), lambda P: P.y - 0.615 + 0.02)
    f.add("Head", join(cap, nose), glass, T_)
    joints = [0.385, 0.50, 0.605, 0.705, 0.80, 0.89, 1.0]
    for k in range(6):
        g = tube_(joints[k] - 0.02, joints[k + 1] + 0.018, prof, 4, 14, 0.07)
        f.add(f"Spine1_{k // 2}", g, glass, T_)
    # what it had for lunch, its heart, and the dark thread of the gut all the way down
    at = lambda s: np.array([np.interp(s, np.linspace(0, 1, len(path)), path[:, k]) for k in (0, 1)])
    on_ = lambda s, dz=0.0: (0, at(s)[0], at(s)[1] + dz)
    f.add("Head_gut", join(ell(on_(0.13, 0.03), (0.070, 0.115, 0.085), 10, 7), ell(on_(0.26, -0.03), (0.085, 0.10, 0.10), 10, 7), wire([on_(s, 0.075) for s in np.linspace(0.26, 0.40, 4)], 0.018, 4)), amber)
    for k in range(3):
        f.add(f"Spine1_{k}_gut", wire([on_(s, 0.045) for s in np.linspace((0.385, 0.605, 0.80)[k], (0.605, 0.80, 0.97)[k], 5)], (0.018, 0.015, 0.012)[k], 4), amber)
    # rostrum: the toothed beak between the eyes
    ro = web([(0, 0.40, 0.33), (0, 0.50, 0.325), (0, 0.58, 0.31), (0, 0.66, 0.27)], [(0, 0.52, 0.43), (0, 0.66, 0.415), (0, 0.82, 0.41), (0, 1.02, 0.42)], th=0.020, notch=0.25, rows=2)
    f.add("Head_line", ro, blue)
    # long feelers, two short pairs and one pair that sweeps back over the whole body
    fe = []
    for s in (1, -1):
        fe += [wire(even(spl([(0.06 * s, 0.66, 0.10), (0.16 * s, 1.00, 0.24), (0.30 * s, 1.04, 0.56), (0.42 * s, 0.70, 0.80), (0.50 * s, 0.20, 0.86)]), 11), np.linspace(0.016, 0.006, 11), 3),
               wire(even(spl([(0.04 * s, 0.68, 0.14), (0.09 * s, 0.96, 0.20), (0.15 * s, 1.24, 0.14)]), 5), np.linspace(0.014, 0.006, 5), 3),
               ell((0.085 * s, 0.76, 0.03), (0.030, 0.14, 0.016), 7, 5)]
    f.add("Antenna", join(*fe), blue)
    # legs: five pairs, the first two with tiny pincers; each side is one part so they patter
    for s, nm in ((1, "Leg1_0"), (-1, "Leg2_0")):
        lg = []
        for i, (y, ty, tz) in enumerate(((0.50, 0.90, -0.34), (0.42, 0.66, -0.48), (0.32, 0.42, -0.54), (0.22, 0.16, -0.54), (0.12, -0.08, -0.50))):
            lg.append(wire(even(spl([(0.075 * s, y, -0.10), (0.17 * s, (y * 2 + ty) / 3, -0.26), (0.20 * s, ty * 0.85 + y * 0.15, tz * 0.72 - 0.04), (0.19 * s, ty, tz)]), 6), np.array([0.022, 0.019, 0.013, 0.015, 0.009, 0.005]) * (1.15 if i < 2 else 1), 4))
        f.add(nm, join(*lg), blue)
    # little paddles under the tail and the fan at its end
    for k, s0 in enumerate((0.44, 0.54, 0.65, 0.75)):
        c = at(s0)
        f.add(f"Spine1_{(0, 0, 1, 1)[k]}", both(ell((0.075, c[0] + 0.02, c[1] - (0.24, 0.22, 0.17, 0.14)[k]), (0.016, 0.042, 0.095), 6, 5, R("x", (-12, -4, 14, 30)[k]))), glass, T_)
    e, d = at(0.985), unit(np.append(0, at(1.0) - at(0.96)))
    up = np.cross(V(1, 0, 0), d)
    fan_ = []
    for ang, ln, w in ((0, 0.30, 0.050), (30, 0.36, 0.085), (-30, 0.36, 0.085), (62, 0.34, 0.085), (-62, 0.34, 0.085)):
        dd = d * math.cos(rad(ang)) + V(1, 0, 0) * math.sin(rad(ang)) + up * 0.22 * abs(math.sin(rad(ang)))
        fan_.append(feather(V(0, *e), V(0, *e) + dd * ln, w, up + V(math.sin(rad(ang)) * 0.8, 0, 0), rows=3, th=0.014, tail=0.75))
    f.add("Spine1_2_fan", join(*fan_), blue, "t25")
    eyes(f, (0.125, 0.665, 0.215), (0.80, 0.52, 0.18), 0.105, (52, 60, 84), glass, ring=0, bulge=0.95, pupil=40, rim=INK)
ORDER = ["Damselfish", "Sand Dollar Fish", "Glass Shrimp Fry", "Bluegill", "Angelfish", "Butterflyfish", "Lionfish", "Mandarin Dragonet",
         "Parrotfish", "Triggerfish", "Pufferfish", "Porcupinefish", "Sea Urchin Puff", "Flounder", "Barracuda", "Swordfish"]
ALL = {n: ALL[n] for n in ORDER if n in ALL}


# ------------------------------------------------------------------------------- output
def build(names):
    out = []
    for nm in names:
        fn, kw = ALL[nm]
        LOD[0] = 1.0
        f = Fish(nm, **kw)
        f.jobs, f.last = [], None
        fn(f)
        for job in f.jobs:
            job(LIMITS[RARITY[nm]][1] - 6 - sum(len(g.f) for q in f.parts.values() for g in q))
        if f.last is not None:
            f.parts = {k: [g.xf(f.last) for g in q] for k, q in f.parts.items()}
        for k in list(f.parts):
            f.parts[k] = [g for g in f.parts[k] if len(g.f)]
            if not f.parts[k]:
                del f.parts[k]
        out.append(f.done())
        f.parts = {n: clean(g) for n, g in f.parts.items()}
        f.parts = {n: g for n, g in f.parts.items() if len(g.f)}
    return out


HEADISH = re.compile("^(Head|Eye|Pupil|Horn|Whisker|Mouth|Antenna|Snout|Sword|Hammer|Teeth|Crown|Jewel|Lure|Lips|Crest|Claw|Neck)")
RB = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)  # Blender -> Roblox axes


def swim(f, ph, amp=1.0, turn=0.0, fin=1.0):
    """the fish in mid-stroke: client/Animator.luau for fish with a spine (gaits fish, stiff, whale, lobster), plus the
    flapping of the side fins"""
    P = {k: (g.v @ RB.T) for k, g in f.parts.items()}
    lo, hi = np.min([p.min(0) for p in P.values()], 0), np.max([p.max(0) for p in P.values()], 0)
    mid0 = (lo + hi) / 2
    P = {k: p - mid0 for k, p in P.items()}
    size = hi - lo
    box = {k: ((p.min(0) + p.max(0)) / 2, (p.max(0) - p.min(0)) / 2) for k, p in P.items()}
    piece = {k: k.split("__")[0] for k in P}

    def box_of(ks):
        big = max(np.prod(box[k][1]) for k in ks)
        ks = [k for k in ks if np.prod(box[k][1]) >= big * 0.4]
        a, b = np.min([box[k][0] - box[k][1] for k in ks], 0), np.max([box[k][0] + box[k][1] for k in ks], 0)
        return (a + b) / 2, (b - a) / 2
    heads = [k for k in P if piece[k] in ("Head", "Head_belly")]
    body = box_of(heads)
    limbs = {}
    for k in P:
        q = re.match(r"^([A-Za-z]+\d+)_(\d+)", piece[k])
        if q:
            limbs.setdefault(q[1], {}).setdefault(int(q[2]), []).append(k)
    nm = next(x for x in limbs if x.startswith("Spine"))
    segs = [limbs[nm][i] for i in sorted(limbs[nm])]
    n = len(segs)
    bx = [box_of(s) for s in segs]
    meet = lambda a, b: (np.maximum(a[0] - a[1], b[0] - b[1]) + np.minimum(a[0] + a[1], b[0] + b[1])) / 2
    into = lambda p, b: np.clip(p, b[0] - b[1], b[0] + b[1])
    J = [meet(body, bx[0])] + [meet(bx[i - 1], bx[i]) for i in range(1, n)]
    J.append(into(bx[-1][0] * 2 - J[-1], bx[-1]))
    legs = any(x.startswith("Leg") for x in limbs)
    gait = "lobster" if legs else "whale" if nm.startswith("SpineV") else "eel" if n >= 7 else "stiff" if n <= 1 or body[1][0] * 2 > size[2] * 0.55 or "puffer" in f.name.lower() else "fish"
    g = {"fish": (5, 0.024, -0.09, 0.2), "whale": (3.6, 0.014, -0.075, 0.165), "eel": (8.2, 0.02, -0.015, 0.09), "stiff": (1.6, -0.05, 0.64, 3), "lobster": (1.2, 0, 0.26, 2)}[gait]
    direct, vert = gait in ("stiff", "lobster"), gait in ("whale", "lobster")
    J = [V(J[0][0], J[0][1], min(body[0][2] - body[1][2], J[0][2] - 0.01))] + J
    halves = [None] + [np.minimum((bx[i - 1] if i else body)[1], bx[i][1]) for i in range(n)]
    ln = [max(np.linalg.norm(J[i + 1] - J[i]), 1e-3) for i in range(n + 1)]
    L = sum(ln)

    def ry(a):
        return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])

    def rx(a):
        return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])

    def rz(a):
        return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    soft = lambda d: d * d / (abs(d) + 0.05)
    at, s, y0, lw, lyaw, bones = J[0].copy(), 0.0, 0.0, 0.0, 0.0, []
    if not direct:
        y0 = g[1] * L * amp * math.sin(ph)
        at = at + (V(0, y0, 0) if vert else V(y0, 0, 0))
    for i in range(n + 1):
        ms = s + ln[i] / L / 2
        if direct:
            wave = (g[1] + g[2] * ms ** g[3]) * amp * math.sin(ph - g[0] * ms)
        else:
            s2 = s + ln[i] / L
            y1 = (g[1] + (g[2] + g[3] * s2) * s2) * L * amp * math.sin(ph - g[0] * s2)
            wave = math.atan((y1 - y0) / ln[i])
            y0 = y1
        yaw = turn * (0.35 - ms)
        if vert:
            M = ry(yaw) @ rx(-wave)
        else:
            yaw += wave
            M = ry(yaw)
        if i:
            d = soft(yaw - lyaw) + (soft(wave - lw) if vert else 0)
            at = at - M @ ((J[i + 1] - J[i]) / ln[i]) * ((halves[i][1] * 0.7 if vert else halves[i][0] * 0.75) * d)
        lw, lyaw = wave, yaw
        bones.append((M, at - M @ J[i]))
        at = M @ J[i + 1] + at - M @ J[i]
        s += ln[i] / L
    seg_of = {k: i + 1 for i, ks in enumerate(segs) for k in ks}

    def off(p, a, b):
        t = np.clip((p - a) @ (b - a) / max((b - a) @ (b - a), 1e-6), 0, 1)
        return np.linalg.norm(p - a - (b - a) * t)
    out = {}
    for k, p in P.items():
        c, hh = box[k]
        i = seg_of.get(k)
        q = p
        if i is None:
            i = 0 if HEADISH.match(piece[k]) or piece[k].startswith("Leg") else int(np.argmin([off(c, J[j], J[j + 1]) - 1e-3 * (j == 0) for j in range(n + 1)]))
            if piece[k].startswith("Fin") and abs(c[0]) > hh[0] * 0.5:
                sd = 1 if c[0] > 0 else -1
                pv = c - V(sd * hh[0], 0, hh[2] * 0.6)
                q = (p - pv) @ (rx(0.15 * fin * 0.6) @ rz(sd * 0.3 * fin * math.sin(ph * 1.7))).T + pv
        M, t = bones[i]
        q = q @ M.T + t
        nn = f.parts[k].n @ RB.T @ M.T
        out[k] = Geo((q + mid0) @ RB, nn @ RB, f.parts[k].f)
    f.gait = gait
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


VIEWS = {"s": (-90, 3), "f": (-4, 5), "t": (-70, 68), "b": (-140, 25), "u": (-60, -30), "k": (-62, 34), "m": (-90, 60)}
SWIM = {"k": 0.6, "m": 2.4}


def picked():
    return [n for n in ALL if not arg("only") or n.replace(" ", "") in arg("only").split(",")]


def tiles():
    import bpy
    fb.PREVIEW[0] = True
    os.makedirs(TILES, exist_ok=True)
    quick = "quick" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = fb.studio(bpy, (480, 360) if quick else (800, 600), 8 if quick else 24)
    bpy.context.scene.cycles.transparent_max_bounces = 24
    for f in build(picked()):
        t0 = time.time()
        n, tr, lo, hi = stats(f)
        for v in (arg("views") or "a").split("+"):
            g = f if v not in SWIM else SimpleNamespace(name=f.name, parts=swim(f, SWIM[v], 1.0, 0.3 if v == "m" else 0.0))
            objs = fc.to_scene(bpy, g)
            game_neon(bpy)
            pts = np.concatenate([x.v for x in g.parts.values()])
            az, ti = (f.cam, f.tilt) if v == "a" else VIEWS[v]
            fb.aim(bpy, cam, pts, az, ti, 4 / 3)
            bpy.context.scene.render.filepath = os.path.join(TILES, f"{f.name.replace(' ', '')}{'' if v == 'a' else '_' + v}.png")
            bpy.ops.render.render(write_still=True)
            for o in objs:
                bpy.data.objects.remove(o)
        P, Q = LIMITS[RARITY[f.name]]
        print(f"{f.name}: {n}/{P} parts, {tr}/{Q} triangles, size {np.round(hi - lo, 2)}, {time.time() - t0:.1f}s" + ("   <<<<<< OVER" if n > P or tr > Q else ""))
        if "list" in sys.argv:
            for nm, g in sorted(f.parts.items(), key=lambda x: x[0]):
                print("   ", nm, len(g.f), np.round(g.v.max(0) - g.v.min(0), 3))


def export():
    import bpy
    out = build(list(ALL))
    man = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in enumerate(out):
        n, tr, lo, hi = stats(f)
        P, Q = LIMITS[RARITY[f.name]]
        assert n <= P and tr <= Q, (f.name, n, tr)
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
        print(f"{f.name}: {n} parts, {tr} triangles, {f.view}")
    for m in bpy.data.materials:
        m.use_backface_culling = True
    assert sum(x["partCount"] for x in man.values()) <= 800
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
    swap("fish_batch4.py (export). Puts the 32 rebuilt fish into the game.", "fish_batch8b.py (export). Puts the 16 rebuilt reef fish and hunters into the game.")
    swap("FishBatch4", NAME)
    swap("Import fish batch 4", "Import fish batch 8b")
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
    W, top = 1920, 62
    w = W // 4
    h = w * 3 // 4
    H = (h + top) * 4
    t = np.linspace(0, 1, H)[:, None, None]
    im = np.array([[[108, 178, 206]]]) * (1 - t) + np.array([[[48, 104, 156]]]) * t
    im = Image.fromarray(np.repeat(im, W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)
    for i, n in enumerate(ALL):
        x, y = i % 4 * w, i // 4 * (h + top)
        a = Image.open(os.path.join(TILES, n.replace(" ", "") + ".png")).convert("RGBA").resize((w - 20, (w - 20) * 3 // 4), Image.LANCZOS)
        im.alpha_composite(a, (x + 10, y + top - 2))
        d.text((x + w / 2, y + 22), n, font=font(25), fill="white", anchor="mm", stroke_width=2, stroke_fill=(16, 44, 76))
        d.text((x + w / 2, y + 48), RARITY[n], font=font(16), fill=fc.GLOW[RARITY[n]], anchor="mm", stroke_width=2, stroke_fill=(16, 44, 76))
    path = os.path.join(ROOT, "previews", NAME + "_sheet.png")
    im.convert("RGB").save(path, optimize=True)
    print("sheet written to", path, im.size)


if __name__ == "__main__":
    mode = next((a for a in sys.argv[1:] if a in ("export", "tiles", "sheet")), None)
    if mode:
        globals()[mode]()
