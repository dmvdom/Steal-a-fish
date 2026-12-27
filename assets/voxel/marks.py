"""Markings that make every hatched fish its own: for each pixel fish a few patterns that lie on its skin.
    python assets/voxel/marks.py make <i> <of>    patterns of every <of>th fish -> out/marks/<Fish>.json (run a few side by side)
    python assets/voxel/marks_pack.py             out/marks -> src/shared/FishMarks/A.luau, B.luau ...
A pattern is a list of boxes, 7 letters each (letter code - 35): the piece it rides on, then low corner and size in the
two directions of the skin, then low and high end through the body. In voxels, from the low corner of the fish.
Side fish: one box goes right through the body and shows on both sides. Fish seen from the front or the top: one skin."""
import json
import os
import re
import sys
import zlib

import numpy as np
from scipy import ndimage as nd

import voxfish as vf
from export_all import names

OUT = os.path.join(vf.HERE, "out", "marks")
PATTERNS = ["spots", "stripes", "band", "saddle", "freckles", "mask", "patches", "chevrons", "barnacles"]
MOST = 15  # boxes in a pattern


def skin(g):
    """maps over the two directions of the skin: piece number (0 = nothing), low and high end; all in game directions"""
    # game directions: x, y up, z tail (nose at low z)
    turn = lambda a: np.flip(np.moveaxis(a, 2, 1), 2)  # noqa: E731
    solid = turn(g.id > 0)
    at = np.argwhere(solid)
    lo, hi = at.min(0), at.max(0) + 1
    cut = tuple(slice(a, b) for a, b in zip(lo, hi))
    solid = solid[cut]
    names_ = [""] + [vf.group_of(n) for n in g.names[1:]]
    grp = sorted(set(names_[1:]))
    num = np.array([0] + [grp.index(n) + 1 for n in names_[1:]])
    gid = turn(num[g.id])[cut]
    plain = turn((g.id > 0) & (g.mat == 0))[cut]
    col = np.stack([turn(g.out[..., k])[cut] for k in range(3)], -1)
    view = {"side": 0, "top": 1, "front": 2}[g.view]
    if view == 0:
        ax, first, last = 0, True, True
    elif view == 1:
        ax, first, last = 1, False, True  # the back
    else:
        ax, first, last = 2, True, False  # the face
    s = np.moveaxis(solid, ax, 0)
    G, P, C = np.moveaxis(gid, ax, 0), np.moveaxis(plain, ax, 0), np.moveaxis(col, ax, 0)
    n = s.shape[0]
    any_ = s.any(0)
    low = np.where(any_, s.argmax(0), 0)
    high = np.where(any_, n - s[::-1].argmax(0), 0)
    i, j = np.indices(any_.shape)
    end = np.clip(high - 1, 0, n - 1) if last else low
    piece, ok = G[end, i, j], P[end, i, j] & any_
    colour = C[end, i, j]
    if first and last:
        ok &= G[low, i, j] == piece  # the same piece on both sides
    elif last:
        low = high - 2
    else:
        high = low + 2
    low = np.maximum(low, 0)
    eye = np.isin(piece, [k + 1 for k, nm in enumerate(grp) if nm == "Eye"])
    # the eye can lie under the outline: look at every layer
    eye |= (G == (grp.index("Eye") + 1 if "Eye" in grp else -1)).any(0)
    ok &= ~nd.binary_dilation(eye, np.ones((3, 3)), 1)
    fin = np.isin(piece, [k + 1 for k, nm in enumerate(grp) if nm.endswith("_fin") or nm.startswith("Fin")])
    return grp, piece, low, high, ok, fin, colour, solid.shape


def boxes(mask, piece, low, high, most=MOST, tol=1):
    """covers the mask with few boxes: one piece each, the skin inside at most `tol` deep"""
    left = mask.copy()
    out = []
    while left.any() and len(out) < most:
        best = None
        for i, j in np.argwhere(left):
            if best is not None and best[0] >= left[i:, j:].sum():
                continue
            wide = left.shape[1] - j
            p, l0, l1, h0, h1 = piece[i, j], low[i, j], low[i, j], high[i, j], high[i, j]
            for t in range(i, min(left.shape[0], i + 40)):
                w = 0
                a0, a1, b0, b1 = l0, l1, h0, h1
                while w < wide and left[t, j + w] and piece[t, j + w] == p:
                    c0, c1 = min(a0, low[t, j + w]), max(a1, low[t, j + w])
                    d0, d1 = min(b0, high[t, j + w]), max(b1, high[t, j + w])
                    if c1 - c0 > tol or d1 - d0 > tol:
                        break
                    a0, a1, b0, b1 = c0, c1, d0, d1
                    w += 1
                if not w:
                    break
                wide = w
                l0, l1, h0, h1 = a0, a1, b0, b1
                size = wide * (t - i + 1)
                if best is None or size > best[0]:
                    best = (size, i, j, t - i + 1, wide)
        _, i, j, a, b = best
        out.append([int(piece[i, j]) - 1, int(i), int(j), int(a), int(b), int(low[i:i + a, j:j + b].min()), int(high[i:i + a, j:j + b].max())])
        left[i:i + a, j:j + b] = False
    return out


def any_of(piece):
    return piece > 0


def patterns(g):
    grp, piece, low, high, ok, fin, colour, shape = skin(g)
    rng = np.random.default_rng(zlib.crc32(g.name.encode()))
    body = ok & ~fin
    if body.sum() < 60:
        body = ok
    if body.sum() < 12:
        return None
    H, W = body.shape
    inside = nd.binary_erosion(body, np.ones((3, 3)))
    if inside.sum() < 25:
        inside = body
    y, z = np.indices(body.shape)
    yy, zz = np.nonzero(body)
    z0, z1, y0, y1 = zz.min(), zz.max() + 1, yy.min(), yy.max() + 1
    long = z1 - z0
    # 0 at the belly, 1 on the back, column by column
    col = [np.nonzero(body[:, k])[0] for k in range(W)]
    base = np.array([c.min() if len(c) else 0 for c in col])
    tall = np.array([np.ptp(c) + 1 if len(c) else 1 for c in col])
    up = (y - base[None]) / tall[None]
    unit = max(1, round(max(H, W) / 44))
    out = {}

    def pts(k, gap, where):
        c = np.argwhere(where)
        c = c[rng.permutation(len(c))]
        got = []
        for p in c:
            if all(np.hypot(*(p - q)) >= gap for q in got):
                got.append(p)
                if len(got) == k:
                    break
        return got

    m = np.zeros_like(body)
    for k, (a, b) in enumerate(pts(8, 5 * unit, inside)):
        r = unit * (1.6 if k % 3 == 0 else 1.05)
        m |= (y - a) ** 2 + (z - b) ** 2 <= r * r
    out["spots"] = m
    m = np.zeros_like(body)
    n = 5 if long > 26 else 4
    for k in range(n):
        at = z0 + long * (k + 0.75) / (n + 0.4)
        m |= (np.abs(z + 0.5 - at) <= 0.55 * unit + (0.5 if k % 2 == 0 else 0)) & (up > 0.24)
    out["stripes"] = m
    m = (np.abs(up - 0.56) <= max(0.075, 0.6 / tall.max())) & (z > z0 + 0.16 * long)
    out["band"] = m
    m = np.zeros_like(body)
    for k, at in enumerate((0.26, 0.55, 0.82)):
        r = long * (0.095, 0.11, 0.075)[k]
        m |= (np.abs(z - (z0 + at * long)) <= r * np.clip((up - 0.38) / 0.4, 0, 1)) & (up > 0.42)
    out["saddle"] = m
    m = np.zeros_like(body)
    for a, b in pts(13, 2.6 * unit, inside & (up > 0.3)):
        m[a:a + unit, b:b + unit] = True
    out["freckles"] = m
    out["mask"] = (z < z0 + 0.2 * long) & (up > 0.36) | (z > z0 + 0.86 * long)
    wild = nd.gaussian_filter(rng.random(body.shape), 3.0 * unit)
    out["patches"] = wild > np.quantile(wild[body], 0.7)
    slope = np.abs(up - 0.5) * tall[None] * 0.8
    m = np.zeros_like(body)
    for k in range(4):
        m |= np.abs(z + 0.5 - slope - (z0 + long * (k + 0.55) / 4.4)) <= 0.6 * unit
    out["chevrons"] = m & (up > 0.12) & (up < 0.9)
    m = np.zeros_like(body)
    for a, b in pts(8, 6 * unit, inside & (up > 0.45)) or pts(8, 4 * unit, body):
        m[a:a + unit + 1, b:b + unit + 1] = True
    out["barnacles"] = m
    pat = {k: boxes(v & body, piece, low, high, tol={"spots": 1, "freckles": 1, "barnacles": 1}.get(k, 3)) for k, v in out.items()}

    # colours that show up on this skin, darkest contrast first
    see = vf.oklab(colour[body] * 17.0)
    mean = see.mean(0)
    light, a, b = mean
    want = []
    for lab in ([light - 0.3, a * 0.9, b * 0.9], [light + 0.27, a * 0.45, b * 0.45]):
        want.append(lab)
    chroma, hue = max(np.hypot(a, b), 0.11), np.arctan2(b, a)
    for turn_, dl in ((np.pi, 0.1), (2.1, 0.12), (-2.1, 0.12), (0.8, -0.16), (-0.8, 0.2)):
        l2 = light + dl if light < 0.72 else light - 0.16
        want.append([l2, 1.15 * chroma * np.cos(hue + turn_), 1.15 * chroma * np.sin(hue + turn_)])
    want = np.array(want)
    want[:, 0] = np.clip(want[:, 0], 0.16, 0.95)
    cols = ["%02X%02X%02X" % tuple(np.clip(c, 0, 255).round().astype(int)) for c in vf.rgb(want)]
    return {"view": g.view, "groups": grp, "size": [int(s) for s in shape], "pat": pat, "colours": cols, "_see": (colour, any_of(piece))}


def make(i, of):
    os.makedirs(OUT, exist_ok=True)
    tw = vf.tweaks()
    for nm in names()[i::of]:
        try:
            d = patterns(vf.make(nm, tw.get(nm, {})))
            if d:
                d.pop("_see")
            text = json.dumps(d)
            with open(os.path.join(OUT, nm + ".json"), "w") as f:
                f.write(text)
        except Exception as e:
            print("FAILED", nm, repr(e), flush=True)
    print("made", i, "of", of, flush=True)


if __name__ == "__main__":
    make(int(sys.argv[2]), int(sys.argv[3]))
