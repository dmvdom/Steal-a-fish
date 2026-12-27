"""Detailed pixel fish: turns the shape of a fish (shapes.py) into small 3D pixels (voxels) with pixel-art shading.
Every fish in the game goes through this one file, so they all share one look.

    python assets/voxel/voxfish.py look Clownfish "Blue Tang" [out=look.png] [views=a,s,f,t] [n=44]   pictures, no Blender needed
    python assets/voxel/voxfish.py export A Clownfish "Blue Tang" ...                                  assets/voxel/out/VoxFishA.glb + .json

How a fish gets its look, in this order (`make`):
  1. shape     cache/<Fish>.npz, changed by TWEAKS[fish]["shape"] when there is one
  2. voxels    N along its longest side (more for rarer fish). x = 0 is the middle of a voxel, so back fins are one voxel thick
  3. paint     TWEAKS[fish]["paint"](g): add, remove or recolour voxels by hand (see Grid)
  4. eyes      big readable pixel eyes, stamped on the head
  5. tones     light from above, dark creases, bright edges, scale and ray patterns, in a few steps like pixel art
Colours come from one picture shared by all fish (atlas.png: 16 x 16 x 16 colours), so a fish is only a few meshes: one for
each piece that moves, plus one for each glowing colour. Golden, Diamond ... fish use the same mesh with another picture.
"""
import importlib.util
import json
import math
import os
import re
import struct
import sys
import zlib

import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixel_slots  # noqa: E402, F401  (low priority, 3 at a time)
import shapes  # noqa: E402

RES = {"Common": 42, "Uncommon": 45, "Rare": 49, "Epic": 54, "Legendary": 60, "Mythic": 70, "Secret": 76}
BUDGET = {"Common": 5200, "Uncommon": 5600, "Rare": 6200, "Epic": 7200, "Legendary": 9000, "Mythic": 12000, "Secret": 15000}  # triangles
HEADISH = ("Head", "Horn", "Whisker", "Mouth", "Antenna", "Snout", "Sword", "Hammer", "Teeth", "Crown", "Jewel", "Lure", "Lips", "Crest", "Claw", "Neck")
FINNY = re.compile(r"(fin|tip|sail|tail|dorsal|anal|ridge|crest|web|leaf|frill|flame|spike|ray|membrane|wing)", re.I)
INK = np.array([22, 20, 30])


# ------------------------------------------------------------------------------------------------ colours
def lin(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def oklab(c):
    r = lin(c) @ np.array([[0.4122214708, 0.2119034982, 0.0883024619], [0.5363325363, 0.6806995451, 0.2817188376], [0.0514459929, 0.1073969566, 0.6299787005]])
    return np.cbrt(r) @ np.array([[0.2104542553, 1.9779984951, 0.0259040371], [0.7936177850, -2.4285922050, 0.7827717662], [-0.0040720468, 0.4505937099, -0.8086757660]])


def rgb(lab):
    m = lab @ np.array([[1.0, 1.0, 1.0], [0.3963377774, -0.1055613458, -0.0894841775], [0.2158037573, -0.0638541728, -1.2914855480]])
    r = (m ** 3) @ np.array([[4.0767416621, -1.2684380046, -0.0041960863], [-3.3077115913, 2.6097574011, -0.7034186147], [0.2309699292, -0.3413193965, 1.7076147010]])
    r = np.clip(r, 0, 1)
    return np.where(r <= 0.0031308, r * 12.92, 1.055 * r ** (1 / 2.4) - 0.055) * 255


def lattice(c):
    """to one of the 4096 colours of the atlas"""
    return np.clip(np.round(np.asarray(c, float) / 17), 0, 15).astype(int)


def hexrgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)])


# ------------------------------------------------------------------------------------------------ the grid
def group_of(piece):
    """which moving mesh a piece belongs to"""
    b = piece.split("__")[0]
    if re.match(r"^(Eye|Pupil)", b):
        return "Eye"
    m = re.match(r"^([A-Za-z]+\d+_\d+)(.*)$", b)
    if m:
        return m.group(1) + ("_fin" if FINNY.search(m.group(2)) else "")
    if b.startswith(HEADISH):
        return "Head"
    m = re.match(r"^(Fin_[A-Za-z]+(_[LR])?)", b)
    return m.group(1) if m else b.split("_")[0]


class Grid:
    """The voxels of one fish. Arrays over [x, y, z]; x to its left, y to the nose, z up.
        id      0 = empty, else 1 + the number of the piece (self.names)
        col     r, g, b, before shading     tone   extra light (-1 .. 1), for your own shading
        mat     0 plain, 1 glows, 2 see-through     flat  1 = keep this colour exactly
    at(x, y, z) turns a place in the shape into cell numbers; pos(i) the other way round."""

    def __init__(self, name, view, h, lo, shape):
        self.name, self.view, self.h, self.lo, self.shape = name, view, h, np.asarray(lo, float), tuple(shape)
        self.id = np.zeros(shape, int)
        self.col = np.zeros((*shape, 3), float)
        self.tone = np.zeros(shape)
        self.mat = np.zeros(shape, np.uint8)
        self.flat = np.zeros(shape, bool)
        self.glass = {}  # see-through amount per group
        self.names = [""]
        self.eye_spots = []

    def at(self, *p):
        return np.floor((np.asarray(p, float) - self.lo) / self.h).astype(int)

    def pos(self, i):
        return self.lo + (np.asarray(i, float) + 0.5) * self.h

    def centres(self):
        """x, y, z of the middle of every cell, in shape units (three arrays)"""
        return np.meshgrid(*[self.lo[k] + (np.arange(self.shape[k]) + 0.5) * self.h for k in range(3)], indexing="ij")

    def piece(self, name):
        """the number of a piece (made when new), e.g. g.piece("Head_scar")"""
        if name not in self.names:
            self.names.append(name)
        return self.names.index(name)

    def pick(self, pattern):
        """mask of all voxels whose piece name matches"""
        rx = re.compile(pattern)
        ids = [i for i, n in enumerate(self.names) if i and rx.search(n)]
        return np.isin(self.id, ids)

    def fill(self, mask, piece=None, col=None, mat=None, flat=None, tone=None):
        """set voxels; without `piece` only cells that are already solid change"""
        mask = mask & (self.id > 0) if piece is None else mask
        if piece is not None:
            self.id[mask] = self.piece(piece)
        if col is not None:
            self.col[mask] = hexrgb(col) if isinstance(col, str) else col
        if mat is not None:
            self.mat[mask] = mat
        if flat is not None:
            self.flat[mask] = flat
        if tone is not None:
            self.tone[mask] = tone

    def clear(self, mask):
        self.id[mask] = 0
        self.mat[mask] = 0

    def skin(self):
        """mask of the solid voxels you can see"""
        s = self.id > 0
        return s & ~nd.binary_erosion(s, border_value=0)


    # ---- sculpting. Places and sizes in shape units (like pos / centres); every helper returns the mask it filled.
    # over=False: only empty cells are filled, so the new thing goes behind or around what is there.
    def _put(self, mask, piece, col, over=True, **kw):
        if not over:
            mask = mask & (self.id == 0)
        self.fill(mask, piece, col, **kw)
        return mask

    def ball(self, c, r, piece, col, over=True, **kw):
        """r: a number or (rx, ry, rz)"""
        x, y, z = self.centres()
        r = np.broadcast_to(np.asarray(r, float), 3)
        r = np.maximum(r, 0.5 * self.h)
        return self._put(((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2 <= 1, piece, col, over, **kw)

    def box(self, lo, hi, piece, col, over=True, **kw):
        q = self.centres()
        m = np.ones(self.shape, bool)
        for k in range(3):
            m &= (q[k] >= min(lo[k], hi[k]) - 1e-9) & (q[k] <= max(lo[k], hi[k]) + 1e-9)
        return self._put(m, piece, col, over, **kw)

    def tube(self, points, r, piece, col, over=True, flat=(1, 1, 1), **kw):
        """a bent tube through the points. r: a number, or one per point. flat: squash per axis, e.g. (4, 1, 1) = thin in x"""
        q = np.stack(self.centres(), -1)
        pts = np.asarray(points, float)
        rr = np.broadcast_to(np.asarray(r, float), len(pts))
        w = np.asarray(flat, float)
        m = np.zeros(self.shape, bool)
        for a, b, ra, rb in zip(pts[:-1], pts[1:], rr[:-1], rr[1:]):
            ab = (b - a) * w
            t = np.clip((((q - a) * w) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            d = np.linalg.norm((q - a) * w - t[..., None] * ab, axis=-1)
            m |= d <= np.maximum(ra + (rb - ra) * t, 0.55 * self.h)
        return self._put(m, piece, col, over, **kw)

    def sheet(self, outline, x, piece, col, thick=1, over=False, **kw):
        """a flat fin in the y-z plane: outline = [(y, z), ...], at x, `thick` cells wide"""
        _, y, z = self.centres()
        inside = np.zeros(self.shape, bool)
        o = np.asarray(outline, float)
        for (y1, z1), (y2, z2) in zip(o, np.roll(o, -1, 0)):
            if z1 != z2:
                inside ^= ((z1 > z) != (z2 > z)) & (y < (y2 - y1) * (z - z1) / (z2 - z1) + y1)
        i = int(self.at(x, 0, 0)[0])
        near = np.zeros(self.shape, bool)
        near[max(i - (thick - 1) // 2, 0):i + thick // 2 + 1] = True
        return self._put(inside & near, piece, col, over, **kw)

    def mirror(self):
        """copy the side x > 0 to the other side (names ending in _L become _R)"""
        mid = int(self.at(0, 0, 0)[0])
        for i in range(mid + 1, self.shape[0]):
            j = 2 * mid - i
            if j < 0:
                break
            for a in (self.id, self.col, self.tone, self.mat, self.flat):
                a[j] = a[i]
            for q in np.unique(self.id[j]):
                if q and re.search(r"_L(__|$)", self.names[q]):
                    other = self.piece(re.sub(r"_L(__|$)", r"_R\1", self.names[q]))
                    self.id[j][self.id[j] == q] = other

    def spine(self, pattern, joints, limb="Spine1"):
        """cut the pieces that match into bending parts <limb>_0, _1 ... at these y places (front to back)"""
        _, y, _ = self.centres()
        m = self.pick(pattern)
        k = np.zeros(self.shape, int)
        for j in sorted(joints, reverse=True):
            k += y < j
        old = [""] + [re.sub(r"^[A-Za-z]+\d*(_\d+)?", "", n) for n in self.names[1:]]
        for q in np.unique(self.id[m]):
            for s in np.unique(k[m & (self.id == q)]):
                here = m & (self.id == q) & (k == s)
                self.id[here] = self.piece(f"{limb}_{s}{old[q]}")

    def gradient(self, mask, axis, stops):
        """colours along an axis (0 x, 1 y, 2 z) over the mask: stops = ["112233", "445566", ...] from low to high"""
        m = mask & (self.id > 0)
        if not m.any():
            return
        v = self.centres()[axis][m]
        t = (v - v.min()) / max(np.ptp(v), 1e-9) * (len(stops) - 1)
        i = np.minimum(t.astype(int), len(stops) - 2)
        c = np.array([oklab(hexrgb(s)) for s in stops])
        self.col[m] = rgb(c[i] + (c[i + 1] - c[i]) * (t - i)[:, None])


def blank(name, view, lo, hi, n):
    """an empty grid to sculpt in"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    h = float((hi - lo).max()) / n
    side = math.ceil(max(-lo[0], hi[0]) / h - 0.5) + 2
    base = np.array([-(side + 0.5) * h, lo[1] - 2.02 * h, lo[2] - 2.02 * h])
    return Grid(name, view, h, base, (2 * side + 1, int((hi[1] - lo[1]) / h) + 6, int((hi[2] - lo[2]) / h) + 6))


def pad(g, k):
    """k empty cells more on every side, for things that stick out of the old shape"""
    out = Grid(g.name, g.view, g.h, g.lo - k * g.h, tuple(s + 2 * k for s in g.shape))
    c = tuple(slice(k, k + s) for s in g.shape)
    out.id[c], out.col[c], out.tone[c], out.mat[c], out.flat[c] = g.id, g.col, g.tone, g.mat, g.flat
    out.glass, out.names = g.glass, g.names
    return out


def voxels(name, view, parts, n):
    allv = np.concatenate([v for v, f in parts.values()])
    lo, hi = allv.min(0), allv.max(0)
    h = float((hi - lo).max()) / n
    # x = 0 in the middle of a cell
    left = math.ceil((-lo[0]) / h - 0.5) + 2
    right = math.ceil(hi[0] / h - 0.5) + 2
    base = np.array([-(left + 0.5) * h, lo[1] - 2.02 * h, lo[2] - 2.02 * h])
    size = (left + right + 1, int((hi[1] - lo[1]) / h) + 6, int((hi[2] - lo[2]) / h) + 6)
    g = Grid(name, view, h, base, size)
    total = int(np.prod(size))
    best = np.zeros(total)
    vid = np.zeros(total, int)
    any_part = {}
    for piece, (v, f) in parts.items():
        gid = g.piece(piece)
        if not len(f):
            continue
        p = v[f]
        e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
        nrm = np.cross(e1, e2)
        area = np.linalg.norm(nrm, axis=1) / 2
        ok = area > 1e-10
        p, e1, e2, nrm, area = p[ok], e1[ok], e2[ok], nrm[ok] / (2 * area[ok, None]), area[ok]
        # enough points that no cell is missed
        cnt = np.clip(np.ceil(area / (h * h) * 14), 3, 4000).astype(int)
        idx = np.repeat(np.arange(len(p)), cnt)
        k = np.concatenate([np.arange(c) for c in cnt]) + 0.5
        u, w = (k * 0.7548776662) % 1, (k * 0.5698402910) % 1
        sw = u + w > 1
        u[sw], w[sw] = 1 - u[sw], 1 - w[sw]
        q = p[idx, 0] + e1[idx] * u[:, None] + e2[idx] * w[:, None] - nrm[idx] * h * 0.36
        weight = (area / cnt)[idx]
        # small things (spots, eyes, stripes, lights) win against the big skin under them
        whole = area.sum() / (h * h)
        boost = 1 + 5 / (1 + whole / 30)
        if "__n" in piece or re.match(r"^(Eye|Pupil)", piece):
            boost *= 1.6
        c = np.floor((q - base) / h).astype(int)
        flat = np.ravel_multi_index(np.clip(c, 0, np.array(size) - 1).T, size)
        votes = np.bincount(flat, weight * boost, total)
        win = votes > best
        best[win], vid[win] = votes[win], gid
        any_part[gid] = votes
    # a cell that is only just touched stays empty, unless that would lose a thin part
    solid = best > 0.10 * h * h
    vid = np.where(solid, vid, 0).reshape(size)
    full = nd.binary_fill_holes(vid > 0)
    inner = full & (vid == 0)
    if inner.any():
        near = nd.distance_transform_edt(vid == 0, return_distances=False, return_indices=True)
        vid[inner] = vid[tuple(near)][inner]
    g.id = vid
    for i, nm in enumerate(g.names):
        if not i:
            continue
        m = vid == i
        bits = nm.split("__")
        cc = next((b[1:] for b in bits[1:] if re.fullmatch(r"c[0-9A-Fa-f]{6}", b)), "808080")
        g.col[m] = hexrgb(cc)
        g.mat[m] = 1 if "n" in bits[1:] else 2 if any(b == "g" or re.fullmatch(r"t\d+", b) for b in bits[1:]) else 0
        for b in bits[1:]:
            if b == "g" or re.fullmatch(r"t\d+", b):
                g.glass[group_of(nm)] = 25 if b == "g" else int(b[1:])
    # loose crumbs of one or two voxels come from slivers of the shape
    lab, k = nd.label(g.id > 0, np.ones((3, 3, 3)))
    if k > 1:
        sizes = nd.sum(np.ones(size), lab, range(1, k + 1))
        for i, s in enumerate(sizes):
            if s <= 2:
                g.clear(lab == i + 1)
    return g


# ------------------------------------------------------------------------------------------------ eyes
def find_eyes(parts):
    """[(centre, radius, look, white, iris, pupil, glows)] for each eye, from the pieces named Eye* and Pupil*"""
    pts = [(p, v[f].mean(1), v) for p, (v, f) in parts.items() if re.match(r"^(Eye|Pupil)", p) and len(f)]
    if not pts:
        return []
    ball = [(p, c) for p, c, v in pts if re.match(r"^Eye(?!_(shine|iris|lid|brow))", p)] or [(p, c) for p, c, v in pts]
    allc = np.concatenate([c for p, c in ball])
    # eyes = clumps of points
    h = max(np.ptp(np.concatenate([v for v, f in parts.values()]), axis=0)) / 60
    lo = allc.min(0) - 2 * h
    cell = np.floor((allc - lo) / h).astype(int)
    room = np.zeros(cell.max(0) + 3, bool)
    room[tuple(cell.T)] = True
    lab, n = nd.label(nd.binary_dilation(room, iterations=1), np.ones((3, 3, 3)))
    which = lab[tuple(cell.T)]
    out = []
    for i in range(1, n + 1):
        c = allc[which == i]
        lo_, hi_ = c.min(0), c.max(0)
        mid = (lo_ + hi_) / 2
        r = float(np.sort(hi_ - lo_)[1:].mean() / 2)
        out.append((mid, r))
    return out


def eye_colours(parts):
    def of(rx):
        best, size = None, 0
        for p, (v, f) in parts.items():
            if re.match(rx, p):
                a = len(f)
                if a > size:
                    best, size = p, a
        if not best:
            return None, False
        m = re.search(r"__c([0-9A-Fa-f]{6})", best)
        return (hexrgb(m.group(1)) if m else None), "__n" in best
    white, wg = of(r"^Eye(?!_)")
    iris, ig = of(r"^Eye_(iris|core|ring|glow)")
    pupil, _ = of(r"^(Pupil|Eye_pupil)")
    return white, iris, pupil, ig or wg


def stamp_eye(g, mid, r, look, white, iris, pupil, glow=False, minr=2.4, maxr=6.0, lid=0, bulge=1):
    """A pixel eye on the outside of the fish at `mid` (shape units), seen along `look`.
    lid: 0 round, 1 sleepy / angry flat top. Rings from outside in: dark rim, white, iris, pupil; one bright pixel."""
    ax = int(np.argmax(np.abs(look)))
    sg = 1 if look[ax] > 0 else -1
    a, b = [k for k in range(3) if k != ax]
    if ax == 0:
        a, b = 1, 2  # y along, z up
    rr = float(np.clip(r / g.h, minr, maxr))
    c = (mid - g.lo) / g.h - 0.5
    ca, cb = (round(c[a] * 2) / 2, round(c[b] * 2) / 2)
    # an even or an odd eye, whichever fits its size best
    if round(rr * 2) % 2 == 0:
        ca, cb = math.floor(c[a]) + 0.5, math.floor(c[b]) + 0.5
    else:
        ca, cb = round(c[a]), round(c[b])
    eid = g.piece("Eye")
    solid = g.id > 0
    near = c[ax]
    front = None
    cells = []
    for i in range(math.floor(ca - rr - 1), math.ceil(ca + rr + 1) + 1):
        for j in range(math.floor(cb - rr - 1), math.ceil(cb + rr + 1) + 1):
            d = (abs(i - ca) ** 2.5 + abs(j - cb) ** 2.5) ** 0.4  # (a little squarer than round: better at this size)
            if d > rr + 0.35 or (lid and j - cb > rr * (1 - 0.75 * lid)):
                continue
            if not (0 <= i < g.shape[a] and 0 <= j < g.shape[b]):
                continue
            line = [0, 0, 0]
            line[a], line[b] = i, j
            idx = list(line)
            idx[ax] = slice(None)
            col = np.nonzero(solid[tuple(idx)])[0]
            col = col[np.abs(col - near) < rr + 4]
            if not len(col):
                continue
            k = col.max() if sg > 0 else col.min()
            cells.append((i, j, d, k))
    if not cells:
        return
    # one flat face where the head is nearly flat there; further back the eye follows the head
    ks = np.array([c_[3] for c_ in cells]) * sg
    front = int(round(np.percentile(ks, 70))) * sg
    # rings: rim, white, iris, pupil with one or more bright pixels in its upper front corner
    wide = 2 * rr
    pr = max(wide * (0.60 if iris is None else 0.46), 2.0) / 2
    ir = wide * 0.40 if wide >= 5 else wide * 0.5
    ink = INK if pupil is None else pupil
    fr = 0.45 if a == 1 else -0.45  # the front is +y; on a face the light comes from its right
    si, sj = ca + pr * fr, cb + pr * 0.45
    sr = max(0.5, pr * 0.38)
    for i, j, d, k in cells:
        idx = [0, 0, 0]
        idx[a], idx[b] = i, j
        dp = max(abs(i - ca), abs(j - cb)) if pr < 1.8 else d  # a small pupil is a square, never a plus
        if dp <= pr + 0.12:
            c = np.asarray((250, 252, 255)) if max(abs(i - si), abs(j - sj)) <= sr and pr >= 1.25 else ink
        elif iris is not None and d <= ir + 0.15:
            c = rgb(oklab(iris) + np.array([0.07 if j < cb else -0.06, 0, 0]))
        elif white is not None:
            c = white
        else:
            c = np.asarray((245, 245, 245))
        gap = (front - k) * sg
        last = front if 0 < gap <= bulge else k
        for q in range(min(k, last), max(k, last) + 1):
            idx[ax] = q
            u = tuple(idx)
            if q == last:
                g.id[u], g.flat[u], g.mat[u], g.col[u] = eid, True, 0, c
            elif not g.id[u]:  # filling behind it, in the colour of the head
                idx[ax] = k
                g.id[u], g.col[u] = g.id[tuple(idx)], g.col[tuple(idx)]
        if gap < 0 and gap >= -bulge:  # a bit that sticks out in front of the eye
            for q in range(1, -gap + 1):
                idx[ax] = front + q * sg
                if g.id[tuple(idx)] != eid or q:
                    g.id[tuple(idx)] = 0
            idx[ax] = front
            u = tuple(idx)
            g.id[u], g.flat[u], g.mat[u], g.col[u] = eid, True, 0, c


def eyes(g, parts, tw):
    """tw: eye = { size = 1.0, min = 2.4, iris, white, pupil, lid, bulge = 1, at = [(centre, radius, look)] } or False for none (keep what the shape has)"""
    if tw is False:
        return
    tw = tw or {}
    white, iris, pupil, glow = eye_colours(parts)
    if not parts and not tw.get("at"):
        return
    white = hexrgb(tw["white"]) if tw.get("white") else white
    iris = hexrgb(tw["iris"]) if tw.get("iris") else iris
    pupil = hexrgb(tw["pupil"]) if tw.get("pupil") else pupil
    found = tw.get("at") or find_eyes(parts)
    if len(found) > tw.get("most", 6):
        return
    for e in found:
        mid, r = np.asarray(e[0], float), e[1]
        look = np.asarray(e[2], float) if len(e) > 2 else None
        if look is None:
            if g.view == "front" and abs(mid[0]) < 1e9:
                look = np.array([0, 1, 0.0])
            elif abs(mid[0]) > g.h * 0.6:
                look = np.array([math.copysign(1, mid[0]), 0, 0.0])
            else:
                look = np.array([0, 1, 0.0])
        stamp_eye(g, mid, r * tw.get("size", 1.12), look, white, iris, pupil, glow, tw.get("min", 2.4), tw.get("max", 6.0), tw.get("lid", 0), tw.get("bulge", 1))


# ------------------------------------------------------------------------------------------------ tones
def noise(shape, seed, clump=1):
    r = np.random.RandomState(seed)
    a = r.rand(*[s // clump + 2 for s in shape])
    for k in range(3):
        a = np.repeat(a, clump, axis=k)
    return a[:shape[0], :shape[1], :shape[2]]


def shade(g, tw):
    """tw: grain, scales, rays, glow, light, crease, edge, dither = strengths (1 = normal); `calm` 0..1 takes single pixels out"""
    tw = tw or {}
    calm = 1 - tw.get("calm", 0.0)
    s = lambda k: tw.get(k, 1.0) * (calm if k in ("grain1", "scales", "dither") else 1.0)  # noqa: E731
    solid = g.id > 0
    f = solid.astype(float)
    wide = nd.gaussian_filter(f, 2.2)
    near = nd.uniform_filter(f, 3)
    grad = [nd.sobel(nd.gaussian_filter(f, 1.0), k) for k in range(3)]
    ln = np.sqrt(sum(q * q for q in grad)) + 1e-6
    up = -grad[2] / ln
    seed = zlib.crc32(g.name.encode()) % 100000
    x, y, z = np.meshgrid(*[np.arange(k) for k in g.shape], indexing="ij")
    cx = np.abs(x - (0 - g.lo[0]) / g.h + 0.5)

    fin = g.pick("|".join([r"^Fin", r"_(fin|tip|sail|tail|dorsal|anal|web|frill|leaf)"]))
    thin = solid & (nd.distance_transform_cdt(nd.binary_dilation(solid) & solid, "chessboard") <= 1)
    across = np.minimum.reduce([sum(np.roll(solid, d, k) for d in (-2, -1, 1, 2)) for k in range(3)])
    thin &= across <= 1
    fin = fin | thin

    t = np.zeros(g.shape)
    t += 0.055 * s("light") * np.clip(up, -1, 1)
    t -= 0.16 * s("crease") * np.clip(wide - 0.52, 0, 0.4)  # corners between body and fins
    t += 0.13 * s("edge") * np.clip(0.52 - near, 0, 0.35) * ~fin  # corners that stick out
    # grain: a few lighter and darker pixels, in small clumps
    n1, n2 = noise(g.shape, seed), noise(g.shape, seed + 1, 2)
    cut = 0.07 * s("grain1")
    t += 0.036 * s("grain") * ((n1 > 1 - cut).astype(float) - (n1 < cut)) + 0.03 * s("grain") * ((n2 > 0.74).astype(float) - (n2 < 0.26))
    # scales: rows of little arcs, on the body only
    row = z + np.round(cx * 0.5).astype(int)
    arc = ((y + 2 * (row // 2 % 2)) % 4 == 0) & (row % 2 == 0)
    t -= 0.05 * s("scales") * (arc & ~fin)
    # rays in the fins, and a rim round them
    rays = ((y + z) % 3 == 0) if g.view != "top" else ((x + y) % 3 == 0)
    t -= 0.05 * s("rays") * (rays & fin)
    count = nd.convolve(f, np.ones((3, 3, 3)), mode="constant")
    t += 0.05 * s("rays") * (fin & (count <= 6))
    t += g.tone * 0.12
    t *= ~g.flat
    # few steps, with a dithered border between them: that is what makes it pixel art
    bayer = np.array([[0, 2], [3, 1]])[(y + x) % 2, z % 2] / 4 - 0.375
    step = 0.042
    q = np.round(t / step + bayer * 0.45 * s("dither"))
    q = np.clip(q, -4, 3) * step

    big = nd.uniform_filter((g.mat == 1).astype(float), 5) > 0.12
    lines = (g.mat == 1) & big & (((y + z) % 4 == 0) | (count <= 5)) & ~g.flat
    g.mat[lines] = 0
    q[lines] = -0.05 * s("glow")
    lab = oklab(g.col[solid])
    d = q[solid]
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    lab[:, 0] = np.clip(lab[:, 0] + d * (0.75 + 0.5 * lab[:, 0]), 0.02, 0.995)
    # shadows go toward blue, light toward yellow; both keep their strength
    lab[:, 2] += d * 0.28 * np.minimum(chroma * 6, 1)
    lab[:, 1:] *= (1 - np.abs(d) * 0.6)[:, None]
    out = g.col.copy()
    out[solid] = rgb(lab)
    keep = g.flat & solid
    out[keep] = g.col[keep]
    glow = g.mat == 1
    out[glow] = g.col[glow]
    g.out = lattice(out)
    return g


# ------------------------------------------------------------------------------------------------ a fish
def tweaks():
    """TWEAKS of every file in assets/voxel/tweaks: { fish name: { res, eye, tones, shape, paint, view } }"""
    out = {}
    folder = os.path.join(HERE, "tweaks")
    if os.path.isdir(folder):
        for f in sorted(os.listdir(folder)):
            if f.endswith(".py") and not f.startswith("_"):
                try:  # by path, under a name of its own: secrets.py is also the name of a module of Python itself
                    spec = importlib.util.spec_from_file_location("fish_tweaks_" + f[:-3], os.path.join(folder, f))
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    out.update(mod.TWEAKS)
                except Exception as e:  # someone else may be in the middle of an edit
                    print("tweaks/" + f, "does not load:", e, file=sys.stderr)
    return out


_rar = {}


def rarity(name):
    if not _rar:
        t = open(os.path.join(HERE, "..", "..", "src", "shared", "Config.luau"), encoding="utf8").read()
        for m in re.finditer(r'name = "([^"]+)",[^\n]*?rarity = "(\w+)"', t):
            _rar.setdefault(m.group(1), m.group(2))
        plan = os.path.join(HERE, "new_fish.json")  # fish that are planned but not in Config.luau yet
        if os.path.exists(plan):
            for f in json.load(open(plan, encoding="utf8")):
                _rar.setdefault(f["name"], f["rarity"])
    return _rar.get(name, "Common")


def three_joints(g):
    """a side fish swims with its head and at least three bending pieces: the longest piece is cut in two until it has them"""
    if g.view != "side":
        return
    here = {n for i, n in enumerate(g.names) if i and (g.id == i).any()}
    if not any(n.startswith("Head") for n in here) or any(re.match(r"(SpineV|Leg|Flip|Wing|Arm|Tentacle)", n) for n in here):
        return
    y = np.arange(g.shape[1])[None, :, None] + np.zeros(g.shape, int)
    while True:
        segs = sorted({int(m.group(1)) for m in (re.match(r"Spine1_(\d+)", n) for n in here) if m})
        if not segs or len(segs) >= 3:
            return
        span = {k: y[g.pick(rf"^Spine1_{k}(?!\d)")] for k in segs}
        k = max(segs, key=lambda q: np.ptp(span[q]))
        cut = (span[k].min() + span[k].max() + 1) / 2
        for i in range(len(g.names) - 1, 0, -1):  # what lies behind it moves up one number
            m = re.match(r"Spine1_(\d+)(.*)$", g.names[i])
            if m and int(m.group(1)) > k:
                g.names[i] = f"Spine1_{int(m.group(1)) + 1}{m.group(2)}"
        for i in range(1, len(g.names)):
            m = re.match(rf"Spine1_{k}(?!\d)(.*)$", g.names[i])
            back = (g.id == i) & (y < cut) if m else None
            if m and back.any():
                g.id[back] = g.piece(f"Spine1_{k + 1}{m.group(1)}")
        here = {n for i, n in enumerate(g.names) if i and (g.id == i).any()}


def make(name, tw=None, n=None):
    """the finished Grid of a fish, inside the triangle budget of its rarity"""
    tw = tw if tw is not None else tweaks().get(name, {})
    if tw.get("blank"):  # made by hand from nothing: blank = (view, lo, hi), then paint
        view, parts = tw["blank"][0], {}
    else:
        view, parts, _ = shapes.load(name)
    view = tw.get("view", view)
    if tw.get("shape"):
        parts = tw["shape"](dict(parts)) or parts
    want = tw.get("tris") or BUDGET[rarity(name)]
    n = n or tw.get("res") or RES[rarity(name)]
    tones = dict(tw.get("tones") or {})
    floor = min(n, 0.82 * RES[rarity(name)])  # never coarser than this, whatever it costs
    for go in range(7):
        g = blank(name, *tw["blank"], int(round(n))) if tw.get("blank") else voxels(name, view, parts, int(round(n)))
        if tw.get("pad"):
            g = pad(g, tw["pad"])
        if tw.get("paint"):
            tw["paint"](g)
        eyes(g, parts, tw.get("eye"))
        if tw.get("last"):
            tw["last"](g)
        three_joints(g)
        for calm in ([tones.get("calm", 0.0)] if go else sorted({tones.get("calm", 0.0), 0.5, 0.9})):
            shade(g, {**tones, "calm": calm})
            g.tris = sum(len(q) * 2 for q, _, _ in fish_meshes(g).values())
            if g.tris <= want or n <= floor:
                g.n = int(round(n))
                return g
        tones["calm"] = max(tones.get("calm", 0.0), 0.9)
        n = max(n * max(0.80, min(0.97, (want / g.tris) ** 0.55)), floor)
    g.n = int(round(n))
    return g


# ------------------------------------------------------------------------------------------------ meshes
DIRS = [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]


def groups(g):
    """{ mesh name: mask }. Mesh name = group, "__c<RRGGBB>__n" for a glowing colour, "__tNN" for see-through"""
    out = {}
    of = np.array([""] + [group_of(n) for n in g.names[1:]], dtype=object)[g.id]
    for grp in sorted({group_of(n) for n in g.names[1:]}):
        m = of == grp
        if not m.any():
            continue
        plain = m & (g.mat == 0)
        if plain.any():
            out[grp] = plain
        clear = m & (g.mat == 2)
        if clear.any():
            out[f"{grp}_clear__t{g.glass.get(grp, 25):02d}"] = clear
        glow = m & (g.mat == 1)
        if glow.any():
            cols = g.out[glow]
            for c in np.unique(cols, axis=0):
                out[f"{grp}_glow__c%02X%02X%02X__n" % tuple(int(v) * 17 for v in c)] = glow & (g.out == c).all(-1)
    return out


def mesh(g, mask, clear=False):
    """greedy quads: points (n,4,3), normals (n,3), colours (n,3 lattice). Faces against another piece are kept, so
    bending opens no holes; they share one colour, so they cost little."""
    ids = np.argwhere(mask)
    lo, hi = ids.min(0) - 1, ids.max(0) + 2  # there is always an empty border of one cell
    cut = tuple(slice(max(l, 0), h) for l, h in zip(lo, hi))
    lo = np.maximum(lo, 0)
    mask = mask[cut]
    solid = g.id[cut] > 0
    if not clear:
        solid = solid & (g.mat[cut] != 2)
    out = g.out[cut]
    key = out[..., 0] * 256 + out[..., 1] * 16 + out[..., 2] + 1
    quads, nrm, cols = [], [], []
    for ax, sg in DIRS:
        nb = np.roll(solid, -sg, ax)
        same = np.roll(mask, -sg, ax)
        show = mask & (~nb if clear else ~nb | ~same)
        if not show.any():
            continue
        hid = show & nb & ~same
        n = [0.0, 0.0, 0.0]
        n[ax] = float(sg)
        flip = (ax == 1) == (sg > 0)
        a, b = [k for k in range(3) if k != ax]
        full = np.moveaxis(np.where(show, np.where(hid, 4097, key), 0), ax, 0)
        backs = np.moveaxis(key, ax, 0)
        for s in np.nonzero(full.any((1, 2)))[0].tolist():
            m = full[s]
            todo = np.argwhere(m).tolist()
            m = m.tolist()
            at = s + (1 if sg > 0 else 0)
            for i, j in todo:
                row = m[i]
                k = row[j]
                if not k:
                    continue
                e = j + 1
                while e < len(row) and row[e] == k:
                    e += 1
                t = i + 1
                want = [k] * (e - j)
                while t < len(m) and m[t][j:e] == want:
                    t += 1
                zero = [0] * (e - j)
                for r in range(i, t):
                    m[r][j:e] = zero
                c = []
                for u, w in ((i, j), (t, j), (t, e), (i, e)):
                    pt = [0, 0, 0]
                    pt[ax], pt[a], pt[b] = at, u, w
                    c.append(pt)
                if flip:
                    c.reverse()
                if k == 4097:
                    k = int(backs[s, i, j])
                k -= 1
                quads.append(c)
                nrm.append(n)
                cols.append((k // 256, k // 16 % 16, k % 16))
    return (np.array(quads) + lo) * g.h + g.lo, np.array(nrm), np.array(cols)


# ------------------------------------------------------------------------------------------------ pictures
def picture(g, view="a", size=(460, 345), bg=((126, 200, 226), (40, 112, 168)), scale=None):
    """view: a = three quarters, s = side, f = front, t = top, b = behind, u = from below"""
    from PIL import Image, ImageDraw
    yaw, pitch = {"a": (-52, 20), "s": (-90, 4), "f": (0, 6), "t": (-90, 86), "b": (-140, 24), "u": (-60, -30), "q": (-28, 18)}[view]
    if g.view == "front" and view == "a":
        yaw, pitch = -24, 14
    if g.view == "top" and view == "a":
        yaw, pitch = -40, 48
    W, H = size[0] * 2, size[1] * 2
    solid = g.id > 0
    opaque = solid & (g.mat != 2)
    ya, pa = math.radians(yaw), math.radians(pitch)
    # the camera stands where it looks at: yaw 0 = in front of the nose (+y)
    to = np.array([math.sin(ya) * math.cos(pa), math.cos(ya) * math.cos(pa), math.sin(pa)])
    right = np.array([-math.cos(ya), math.sin(ya), 0.0])
    up = np.cross(to, right) * -1
    if up[2] < 0:
        up = -up
    sun = np.array([-0.35, 0.45, 0.82])
    sun /= np.linalg.norm(sun)
    faces, cols, alphas = [], [], []
    for ax, sg in DIRS:
        n = np.zeros(3)
        n[ax] = sg
        if n @ to <= 0.01:
            continue
        nb = np.roll(opaque, -sg, ax)
        nbs = np.roll(solid, -sg, ax)
        show = (opaque & ~nb) | (solid & ~opaque & ~nbs)
        c = np.argwhere(show)
        if not len(c):
            continue
        a, b = [k for k in range(3) if k != ax]
        q = np.repeat(c[:, None, :].astype(float), 4, 1)
        q[:, :, ax] += 1 if sg > 0 else 0
        q[:, 1, a] += 1
        q[:, 2, a] += 1
        q[:, 2, b] += 1
        q[:, 3, b] += 1
        light = 0.62 + 0.42 * max(0, n @ sun) + 0.10 * n[2]
        cc = g.out[show] * 17.0
        glow = g.mat[show] == 1
        cc = np.where(glow[:, None], np.minimum(cc * 1.18 + 12, 255), np.minimum(cc * light, 255))
        faces.append(q)
        cols.append(cc)
        alphas.append(np.where(g.mat[show] == 2, 1, 0))
    q, cc, al = np.concatenate(faces), np.concatenate(cols), np.concatenate(alphas)
    mid = np.array(g.shape) / 2
    ids = np.argwhere(solid)
    mid = (ids.min(0) + ids.max(0) + 1) / 2
    p = q - mid
    sx, sy, dp = p @ right, p @ up, (p.mean(1)) @ to
    k = scale or min(W * 0.9 / np.ptp(sx), H * 0.9 / np.ptp(sy))
    sx, sy = W / 2 + (sx - (sx.min() + sx.max()) / 2) * k, H / 2 - (sy - (sy.min() + sy.max()) / 2) * k  # all of it in the picture
    grad = np.linspace(0, 1, H)[:, None, None]
    im = Image.fromarray((np.array(bg[0]) * (1 - grad) + np.array(bg[1]) * grad).repeat(W, 1).astype(np.uint8))
    dr = ImageDraw.Draw(im, "RGBA")
    for i in np.argsort(dp):
        pts = [(sx[i, j], sy[i, j]) for j in range(4)]
        c = tuple(int(v) for v in cc[i])
        dr.polygon(pts, fill=(*c, 150 if al[i] else 255), outline=(*c, 150 if al[i] else 255))
    return im.resize(size, Image.LANCZOS)


def sheet(names, views=("a",), size=(460, 345), across=4, n=None, label=True, tw=None):
    from PIL import Image, ImageDraw, ImageFont
    cols = across if len(views) == 1 else max(1, across // len(views)) * len(views)
    cells = []
    for nm in names:
        try:
            g = make(nm, tw, n)
            ms = groups(g)
            info = f"{nm}  {rarity(nm)}  {g.n}px {len(ms)}p {g.tris}t"
            for v in views:
                cells.append((picture(g, v, size), info))
        except Exception as e:  # keep the others
            import traceback
            traceback.print_exc()
            for v in views:
                cells.append((Image.new("RGB", size, (120, 30, 30)), f"{nm}: {e}"[:60]))
    rows = math.ceil(len(cells) / cols)
    out = Image.new("RGB", (cols * size[0], rows * size[1]))
    dr = ImageDraw.Draw(out)
    try:
        font = ImageFont.truetype("arialbd.ttf", 17)
    except OSError:
        font = None
    for i, (im, info) in enumerate(cells):
        x, y = i % cols * size[0], i // cols * size[1]
        out.paste(im, (x, y))
        if label:
            dr.text((x + 8, y + 6), info, fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(20, 30, 50))
    return out


# ------------------------------------------------------------------------------------------------ files
CELL = 4  # pixels of the atlas for each colour


def cell_uv(c):
    """middle of a colour's square: r across in 4 x 4 blocks of g / b"""
    r, gg, b = c[:, 0], c[:, 1], c[:, 2]
    x = (r % 4) * 16 + gg
    y = (r // 4) * 16 + b
    return np.stack([(x + 0.5) / 64, (y + 0.5) / 64], 1)


def atlas(fn=None):
    """the shared picture; fn(colours 0..255 as an n x 3 array) -> colours, for Golden and the others"""
    from PIL import Image
    c = np.array([(r, g, b) for r in range(16) for g in range(16) for b in range(16)])
    v = c * 17.0
    if fn:
        v = np.clip(fn(v), 0, 255)
    im = np.zeros((64 * CELL, 64 * CELL, 3), np.uint8)
    for (r, g, b), k in zip(c, v):
        x, y = (r % 4) * 16 + g, (r // 4) * 16 + b
        im[y * CELL:(y + 1) * CELL, x * CELL:(x + 1) * CELL] = np.round(k)
    return Image.fromarray(im)


def png_bytes(im):
    import io
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def fish_meshes(g):
    """{ part name: mesh }. Every name carries the average colour of the piece (__cRRGGBB): the game shows it until the
    picture has loaded, and where a piece must have one plain colour"""
    out = {}
    skin = g.skin()
    for nm, m in groups(g).items():
        full = nm
        if "__c" not in nm:
            see = g.out[m & skin] if (m & skin).any() else g.out[m]
            mean = np.clip(rgb(oklab(see * 17.0).mean(0)[None])[0], 0, 255).round().astype(int)
            base, _, rest = nm.partition("__")
            full = base + "__c%02X%02X%02X" % tuple(mean) + ("__" + rest if rest else "")
        out[full] = mesh(g, m, "__t" in nm)
    return out


def write_glb(path, fish):
    """fish: { name: meshes }. Every mesh becomes a node "<Fish>--<Piece>" standing at its own middle."""
    blob = bytearray()
    views, accs, meshes, nodes = [], [], [], []

    def put(a, target, kind, comp, mm=False):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": len(a) if kind != "SCALAR" else a.size, "type": kind}
        if mm:
            acc["min"], acc["max"] = a.min(0).tolist(), a.max(0).tolist()
        accs.append(acc)
        return len(accs) - 1

    man = {}
    for name, ms in fish.items():
        man[name] = {}
        for piece, (q, n, c) in ms.items():
            v = np.stack([q[..., 0], q[..., 2], -q[..., 1]], -1).reshape(-1, 3)  # glTF: y up, nose to -z
            nn = np.stack([n[:, 0], n[:, 2], -n[:, 1]], -1).repeat(4, 0).astype(np.float32)
            mid = (v.min(0) + v.max(0)) / 2
            uv = cell_uv(c).repeat(4, 0).astype(np.float32)
            idx = (np.arange(len(q))[:, None] * 4 + np.array([0, 1, 2, 0, 2, 3])).ravel().astype(np.uint32)
            meshes.append({"name": f"{name}--{piece}", "primitives": [{"attributes": {"POSITION": put((v - mid).astype(np.float32), 34962, "VEC3", 5126, True), "NORMAL": put(nn, 34962, "VEC3", 5126), "TEXCOORD_0": put(uv, 34962, "VEC2", 5126)}, "indices": put(idx, 34963, "SCALAR", 5125), "material": 0}]})
            nodes.append({"name": f"{name}--{piece}", "mesh": len(meshes) - 1, "translation": mid.tolist()})
            man[name][piece] = {"size": np.ptp(v, axis=0).round(4).tolist(), "mid": mid.round(4).tolist(), "tris": len(q) * 2}
    png = png_bytes(atlas())
    while len(blob) % 4:
        blob.append(0)
    views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(png)})
    blob.extend(png)
    while len(blob) % 4:
        blob.append(0)
    j = {
        "asset": {"version": "2.0", "generator": "voxfish"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
        "materials": [{"name": "FishPixels", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}}],
        "textures": [{"source": 0, "sampler": 0}], "samplers": [{"magFilter": 9728, "minFilter": 9728}], "images": [{"bufferView": len(views) - 1, "mimeType": "image/png"}],
        "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(t) + 8 + len(blob)) + struct.pack("<I4s", len(t), b"JSON") + t + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    return man


def pack(name, ms):
    """a fish as short text, for the stand-ins in Studio (assets/voxel/standin.luau)"""
    out = []
    for piece, (q, n, c) in ms.items():
        lo = q.reshape(-1, 3).min(0)
        h = PACK_H[name]
        k = np.round((q - lo) / h).astype(int).reshape(len(q), 12)
        d = (np.abs(n).argmax(1) * 2 + (n.sum(1) < 0)).astype(int)
        rows = np.concatenate([k + 35, c + 35, d[:, None] + 35], 1).astype(np.uint8)
        out.append({"n": piece, "lo": lo.round(4).tolist(), "h": h, "q": rows.tobytes().decode("latin1")})
    return out


PACK_H = {}


def main():
    sys.modules.setdefault("voxfish", sys.modules[__name__])  # the tweaks files import voxfish: give them this one
    mode, rest = sys.argv[1], sys.argv[2:]
    opt = dict(a.split("=", 1) for a in rest if "=" in a)
    names = [a for a in rest if "=" not in a]
    if mode == "look":
        w = int(opt.get("w", 460))
        im = sheet(names, opt.get("views", "a").split(","), (w, w * 3 // 4), int(opt.get("across", 4)), int(opt["n"]) if "n" in opt else None)
        os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
        im.save(opt.get("out", os.path.join(HERE, "out", "look.png")))
    elif mode == "pack":  # text files for the stand-ins (standin.luau): pack <folder> <fish> ...
        all_tw = tweaks()
        os.makedirs(names[0], exist_ok=True)
        for nm in names[1:]:
            g = make(nm, all_tw.get(nm, {}))
            PACK_H[nm] = g.h
            parts = pack(nm, fish_meshes(g))
            head = json.dumps({"view": g.view, "parts": [{"n": p["n"], "lo": p["lo"], "h": p["h"], "len": len(p["q"])} for p in parts]})
            text = head + "\n" + "".join(p["q"] for p in parts)
            for i in range(0, len(text), 150000):
                open(os.path.join(names[0], f"{nm}~{i // 150000 + 1}.txt"), "w", encoding="latin1", newline="").write(text[i:i + 150000])
            print(nm, len(parts), g.tris, len(text))
    elif mode == "export":
        tag, names = names[0], names[1:]
        all_tw = tweaks()
        fish = {}
        for nm in names:
            fish[nm] = fish_meshes(make(nm, all_tw.get(nm, {})))
        out = os.path.join(HERE, "out")
        os.makedirs(out, exist_ok=True)
        man = write_glb(os.path.join(out, f"VoxFish{tag}.glb"), fish)
        json.dump(man, open(os.path.join(out, f"VoxFish{tag}.json"), "w"))
        for nm, m in man.items():
            print(nm, len(m), "parts", sum(p["tris"] for p in m.values()), "triangles")


if __name__ == "__main__":
    main()
