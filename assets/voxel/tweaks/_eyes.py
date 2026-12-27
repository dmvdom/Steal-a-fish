"""Square pixel eyes for the heads where voxfish's own eyes do not fit (not a tweaks file: the name starts with _).
top_eyes: rays, seen from above and from the side. front_eyes: octopuses, crabs and others that look straight at you."""
import math

import numpy as np

INK = "101018"


def rgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float) if isinstance(s, str) else np.asarray(s, float)


def mix(a, b, t):
    return rgb(a) * (1 - t) + rgb(b) * t


def put(g, x, y, z, col, piece="Eye"):
    """one cell on both sides of the fish"""
    mid = int(g.at(0, 0, 0)[0])
    for i in {int(x), 2 * mid - int(x)}:
        if 0 <= i < g.shape[0] and 0 <= y < g.shape[1] and 0 <= z < g.shape[2]:
            g.id[i, y, z] = g.piece(piece)
            g.col[i, y, z], g.flat[i, y, z], g.mat[i, y, z], g.tone[i, y, z] = rgb(col), True, 0, 0


def wipe(g, x, y, z):
    mid = int(g.at(0, 0, 0)[0])
    for i in {int(x), 2 * mid - int(x)}:
        if 0 <= i < g.shape[0] and 0 <= y < g.shape[1] and 0 <= z < g.shape[2]:
            g.id[i, y, z] = 0
            g.mat[i, y, z] = 0


def top_eyes(g, c, r, iris, white="FFFFFF", pupil=INK, line=None, up=0):
    """an eye bump whose pupil sits on the corner that points up, forward and out, so it looks at you from above, from the front
    and from the side. c = middle of the bump on the side x > 0, r = half its size, both in shape units; up = cells higher"""
    n = max(int(round(2 * r / g.h)), 5)
    i0, j0, k0 = (int(math.floor((c[q] - g.lo[q]) / g.h - n / 2 + 0.5)) for q in range(3))
    k1 = k0 + n - 1 + up
    p = max(n // 2, 3)
    dark = mix(iris, "101020", 0.10)
    for a in range(n):
        for b in range(n):
            out, fore = n - 1 - a, n - 1 - b  # cells from the outer and from the front edge
            if out + fore == 0 or a + fore == 0 or out + b == 0 or a + b == 0:
                continue
            for q in range(1, 5):
                wipe(g, i0 + a, j0 + b, k1 + q)
            for q in range(n - 1 + up):
                x, y, z = i0 + a, j0 + b, k1 - q
                far = max(out, fore, q)
                low = q >= max(n - 2, 4)
                if low and g.id[x, y, z]:
                    continue
                put(g, x, y, z, line if low and line else pupil if far < p - 1 or far < 2 else iris if far < p and q else dark if far < p else white)
    put(g, i0 + n - p + 1, j0 + n - 2, k1, "FFFFFF")
    if p >= 5:
        put(g, i0 + n - p + 2, j0 + n - 2, k1, "FFFFFF")


def front_eyes(g, c, r, iris, white="FFFFFF", pupil=INK, line=None, lid=0, lidcol=None, look=0, n=None, back=4):
    """two flat square eyes on the front of a head (they look along +y). c, r in shape units, on the side x > 0.
    line = colour of a dark rim round the white; lid = rows that a lid hangs down; look = cells the pupils stand toward the middle"""
    n = n or max(int(round(2 * r / g.h)), 5)
    mid = int(g.at(0, 0, 0)[0])
    i0 = max(int(math.floor((c[0] - g.lo[0]) / g.h - n / 2 + 0.5)), mid + 1)
    k0 = int(math.floor((c[2] - g.lo[2]) / g.h - n / 2 + 0.5))
    j = int(math.floor((c[1] - g.lo[1]) / g.h))
    dark, light = mix(iris, "101020", 0.18), mix(iris, "FFFFFF", 0.20)
    p = {5: 2, 6: 3, 7: 3, 8: 4, 9: 4, 10: 5, 11: 5}.get(n, max(n // 2 - 1, 2))
    a0, b0 = (n - p) // 2, (n - p + 1) // 2
    if line:
        for a in range(-1, n + 1):
            for b in range(-1, n + 1):
                e = (a in (-1, n)) + (b in (-1, n))
                if e == 1 and i0 + a > mid - 1:
                    for q in range(0, back):
                        if q == 1 or g.id[i0 + a, j - q, k0 + b]:
                            put(g, i0 + a, j - q, k0 + b, line, "Head")
    for a in range(n):
        for b in range(n):
            if a in (0, n - 1) and b in (0, n - 1):
                continue
            col = white
            if 0 < a < n - 1 and 0 < b < n - 1:
                col = light if b <= max(1, (n - 2) // 3) else dark
            for s in (1, -1):  # the shine is on the same side in both eyes
                aa = a if s > 0 else n - 1 - a
                cc = col
                x0 = a0 - look * s
                if x0 <= aa < x0 + p and b0 <= b < b0 + p:
                    cc = pupil
                    w = 2 if p >= 4 else 1
                    if aa < x0 + w and b >= b0 + p - w:
                        cc = "FFFFFF"
                piece = "Eye"
                if b >= n - lid and lidcol:
                    cc, piece = lidcol, "Head_lid"
                i = i0 + a if s > 0 else 2 * mid - (i0 + a)
                for q in range(1, 7):
                    if j + q < g.shape[1]:
                        g.id[i, j + q, k0 + b] = 0
                        g.mat[i, j + q, k0 + b] = 0
                for q in range(back):
                    y = j - q
                    if q and g.id[i, y, k0 + b]:
                        break
                    g.id[i, y, k0 + b] = g.piece(piece)
                    g.col[i, y, k0 + b] = rgb(cc if q == 0 else (lidcol if piece != "Eye" else white))
                    g.flat[i, y, k0 + b], g.mat[i, y, k0 + b], g.tone[i, y, k0 + b] = True, 0, 0
