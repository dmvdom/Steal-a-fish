"""The Dream Rift's eggs (egg set 3). How it works: assets/voxel/EGG_GUIDE.md"""
import math

import numpy as np
from scipy import ndimage as nd

TAU = 2 * math.pi


def tri(v):
    """a zigzag from 0 to 1, once per 1"""
    return 1 - 2 * np.abs(v % 1 - 0.5)


def outline(t, r, belly=0.42):
    """the radius of an egg at the part t of its height"""
    u = np.where(t < belly, (belly - t) / belly, (t - belly) / (1 - belly))
    return np.where((t < 0) | (t > 1), -1, r * np.sqrt(np.clip(1 - u ** 2, 0, 1)))


def gumdrop(g):
    """Gumdrop Egg: a fat sugared gumdrop in a pleated paper cup, with a tiny gumdrop as a hat"""
    g.lathe([(2.05, 0.2), (2.05, 1.3), (1.95, 2.1), (1.8, 2.8), (1.6, 3.2), (1.25, 3.55), (0.8, 3.7)], "Shell", "FF6FB5")
    g.gradient(g.outer("Shell"), 2, ["E8388F", "FF5FAE", "FF8CCB", "FFB0DE"])
    # the paper cup: 12 pleats in four upright steps
    fold = tri(g.a / TAU * 12) > 0.5
    for low, high, r in ((0, 0.24, 2.1), (0.24, 0.48, 2.24), (0.48, 0.72, 2.38), (0.72, 0.9, 2.52)):
        top = high + 0.13 * fold * (low > 0.7)
        g.form((g.r < r + 0.2 * fold) & (g.z > low) & (g.z < top) & (g.r > 1.8), "Detail_cup", "FFF3D6", over=False, flat=True)
    g.fill(g.pick("cup") & ~fold, col="6FD3EE")
    # the hat
    lean = 0.35 * (g.z - 3.5)
    size = np.interp(g.z, [3.5, 4.05, 4.4, 4.62, 4.75], [0.95, 0.86, 0.72, 0.5, 0.3], left=-1, right=-1)
    g.form(np.hypot(g.x + lean, g.y) < size, "Detail_hat", "FFD23C")
    # sugar: chunky grains that stick out a little
    spots = [(np.asarray(p) + d * g.h * 0.6) for p, d in g.points(34, 4, 0.36, 0.93)]
    spots += [np.array([math.sin(a) * 0.8 - 0.35 * (z - 3.5), math.cos(a) * 0.8, z]) for a, z in ((0.6, 4.2), (2.6, 4.0), (-1.3, 4.3), (4.1, 3.9))]
    for q in spots:
        g.box(q - g.h * 1.01, q + g.h * 0.99, "Detail_sugar", "FFFFFF", over=False, flat=True)


def swirl(g):
    """Swirl Egg: three fat candy ropes twisted into an egg, their end curled over like a walking cane"""
    turn = 0.33 * g.z
    phase = g.a / TAU * 3 + turn * 3 * 0.62
    lobe = np.abs(np.sin(math.pi * phase)) ** 0.7  # 0 in the grooves
    base = np.interp(g.z, [0, 0.25, 0.8, 1.6, 2.3, 3.0, 3.6, 4.1, 4.35], [1.25, 1.6, 1.98, 2.14, 1.98, 1.55, 1.02, 0.62, 0.5], left=-1, right=-1)
    g.form(g.r < base * (0.80 + 0.24 * lobe), "Shell", "FFFFFF")
    # the hook
    c, R = np.array([0.85, 0, 4.25]), 0.82
    pts = [(0, 0, 3.9)] + [(c[0] - R * math.cos(t), 0, c[2] + R * 0.78 * math.sin(t)) for t in np.linspace(0, math.pi * 1.12, 12)]
    pts = np.array(pts)
    q = np.stack([g.x, g.y, g.z], -1)
    best, along, s0 = np.full(g.shape, 9.0), np.zeros(g.shape), 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        ab = b - a
        t = np.clip(((q - a) @ ab) / (ab @ ab), 0, 1)
        d = np.linalg.norm(q - a - t[..., None] * ab, axis=-1)
        n = d < best
        best[n], along[n] = d[n], (s0 + t * np.linalg.norm(ab))[n]
        s0 += np.linalg.norm(ab)
    hook = g.form((best < 0.44 - 0.03 * along) & (g.z > 3.9), "Shell", "FFFFFF")
    # colours: each rope is red, white between them, a thin green line in the groove
    skin = g.outer("Shell")
    v = phase % 1
    g.fill(skin & ~hook & (v > 0.18) & (v < 0.72), col="F0324B")
    g.fill(skin & ~hook & (v > 0.80) & (v < 0.94), col="3CCB6A")
    w = (along / 0.62 + np.arctan2(g.y, g.z - 4.2) / TAU) % 1
    g.fill(skin & hook & (w < 0.5), col="F0324B")


def candy(g):
    """Candy Shell: a wrapped sweet; the twisted ends of the wrapper open like two golden scallop shells"""
    z0, lean = 2.12, math.radians(16)
    u = g.x * math.cos(lean) + (g.z - z0) * math.sin(lean)
    v = -g.x * math.sin(lean) + (g.z - z0) * math.cos(lean)
    g.ball((0, 0, z0), (1.6, 1.62, 2.12), "Shell", "8A4DF0")
    # the pinwheel of the sweet, on the front and behind
    rad, ang = np.hypot(g.x, g.z - z0), np.arctan2(g.z - z0, g.x)
    skin = g.outer("Shell")
    wheel = (ang / TAU * 8 + 0.75 * rad) % 2
    g.fill(skin & (wheel < 0.85), col="FFFFFF")
    g.fill(skin & (wheel >= 0.85) & (wheel < 1.1), col="FF7AD1")
    knob = skin & (rad < 0.5)
    g.grow(knob, 1, "Detail_knob", "FFC928", flat=True)
    # the wrapper
    for k in (-1, 1):
        w = u * k
        n = w - 1.38
        far, an = np.hypot(n, v), np.arctan2(v, n)
        rays = an / math.radians(19)
        rib = np.abs((rays + 0.5) % 1 - 0.5) * 2  # 0 on a rib
        fan = (n > 0) & (np.abs(an) < math.radians(66)) & (far < 1.7 - 0.22 * rib ** 2) & (np.abs(g.y) < 0.16 + 0.2 * far * (rib < 0.55))
        fan &= g.r < 3.02
        m = g.form(fan, "Detail_wrap", "FFC928", over=False, flat=True)
        g.fill(m & (rib >= 0.55), col="F08A1E")
        g.fill(m & (far > 1.3), col="FFF0A0")
        # the twist, tied with a ribbon
        g.form((w > 1.2) & (w < 1.86) & (np.hypot(v, g.y) < 0.52 + 0.1 * np.cos(6 * np.arctan2(v, g.y))), "Detail_wrap", "FFC928", over=False, flat=True)
        g.form((w > 1.68) & (w < 1.92) & (np.hypot(v, g.y) < 0.66), "Detail_ribbon", "FF4FA8", flat=True)


def glitch(g):
    """Glitch Egg: the picture of a green egg that will not load. Two slices of it slipped sideways: one shows only the
    pink and black squares of a missing picture, the other its blue ghost. One corner fell off, black code glows in it"""
    h = g.h
    n = 3 * h  # everything is made of blocks of 3 voxels
    bx, by, bz = (n * (np.floor(c / n) + 0.5) for c in (g.x + n / 2, g.y + n / 2, g.z))
    bx, by = bx - n / 2, by - n / 2
    row = np.floor(g.z / n + 1e-6).astype(int)
    # rows of blocks: (first, last, slipped by so many voxels, kind)
    slabs = ((0, 4, 0, "egg"), (5, 7, 9, "missing"), (8, 9, 0, "egg"), (10, 11, -7, "ghost"), (12, 99, 0, "egg"))
    # the corner that is gone: three stairs, at the front on the right of the picture
    stairs = ((12, 0.0, 0.0), (13, -0.6, -0.6), (14, -0.9, -0.9))
    gone = np.zeros(g.shape, bool)
    for r, x, y in stairs:
        gone |= (row >= r) & (bx < -x - n) & (by > y + n)
    for lo, hi, dx, kind in slabs:
        here = (row >= lo) & (row <= hi)
        round_ = np.hypot(bx - dx * h, by)
        if kind == "egg":
            code = g.form(here & gone & (round_ < outline(bz / 4.95, 1.98) - 1.6 * n), "Shell", "15101F", flat=True)
            g.fill(code & (np.floor(g.z / h) % 3 == 1), col="4CFFA0", mat=1)
        m = g.form(here & ~gone & (round_ < outline(bz / 4.95, 1.98)), "Shell", "2BE57D", flat=True)
        if kind == "egg":
            g.fill(m & (np.floor(g.z / h) % 6 == 0), col="12A862")  # the lines of an old screen
            big = (np.floor((bx + 50 * n) / (2 * n)) + np.floor((by + 50 * n) / (2 * n)) + row // 2) % 11 == 0
            g.fill(m & big, col="8CFFB9")
        elif kind == "missing":
            odd = (np.floor((g.x - dx * h) / n + 0.5) + np.floor(g.y / n + 0.5) + row) % 2 == 0
            g.fill(m, col="FF2FC4")
            g.fill(m & odd, col="1E1030")
        else:
            g.fill(m, col="2CCBFF")
            g.fill(m & (np.floor(g.z / h) % 3 == 0), col="C2F6FF")
    # the blocks of the corner drift away
    for i, (a, z, s, r) in enumerate(((-0.75, 4.35, 0.32, 2.2), (-0.25, 4.75, 0.22, 1.9), (-1.35, 4.75, 0.22, 2.2), (2.5, 1.0, 0.24, 2.6), (1.4, 3.6, 0.24, 2.6))):
        p = np.array([r * math.sin(a), r * math.cos(a), z])
        g.box(p - s, p + s, "Orbit1_bit", ("2BE57D", "FF2FC4", "2CCBFF")[i % 3], flat=True)


CLAM = [
    "...#.#.#...",
    ".#########.",
    "###########",
    "###########",
    "###########",
    ".#########.",
    "..#######..",
    "..#######..",
    "...#####...",
    "....###....",
]


def pixelclam(g):
    """Pixel Clam: a clam out of an old arcade game, in huge pixels with a black outline and a rainbow on it, and light in its mouth"""
    P = 5  # voxels in one big pixel
    i, j, k = (np.round(g.x / g.h).astype(int), np.round(g.y / g.h).astype(int), np.floor(g.z / g.h + 1e-6).astype(int))
    X, Y, Z = np.floor((i + 2) / P).astype(int), np.abs(np.floor((j + 2) / P).astype(int)), np.floor(k / P).astype(int)
    pic = np.pad(np.array([[c == "#" for c in r] for r in CLAM[::-1]]), 3)
    cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
    small = [pic, pic & nd.binary_erosion(pic, cross)]
    small.append(nd.binary_erosion(small[1], cross))

    def of(p):
        a, b = Z + 3, X + 8
        ok = (a >= 0) & (a < p.shape[0]) & (b >= 0) & (b < p.shape[1])
        return ok & p[np.clip(a, 0, p.shape[0] - 1), np.clip(b, 0, p.shape[1] - 1)]

    edge = of(pic) & ~of(small[1])
    foot = of(pic) & (Z == 0) & (Y <= 1)
    wide = np.where(Z >= 6, 1, 0)  # the mouth is open at the top
    V = Y - wide
    body = (V == 1) & of(pic) | (V == 2) & of(small[1]) | (V == 3) & of(small[2]) | foot
    mouth = (V <= 0) & of(small[1]) & (Z > 0) & (Z < 8) & ~foot
    g.form(body, "Shell", "FFFFFF", flat=True)
    # the rainbow, in arcs round the hinge
    band = np.clip(np.round(np.hypot(X, (Z - 1) * 1.05) - 1.6), 0, 5).astype(int)
    hue = ["A45CFF", "3C9CFF", "36D86C", "FFE23C", "FF9A2E", "FF4058"]
    dark = ["7C38D8", "2478D8", "20AC50", "E8BC1C", "E0761A", "D02444"]
    # the bottom and the inner side of every big pixel are darker
    out_x = np.where(X >= 0, (i + 2) % P, P - 1 - (i + 2) % P)
    line = (k % P == 0) | (out_x == 0)
    for n in range(6):
        g.fill(body & (band == n), col=hue[n])
        g.fill(body & (band == n) & line, col=dark[n])
    g.fill(body & ((edge & (V == 1)) | foot & (np.abs(X) > 1)), col="241A38")
    g.fill(body & (V == 1) & edge & (k % P == P - 1), col="4A3A6C")
    # the shine, like in every old game
    for x, z in ((2, 7), (3, 6)):
        g.fill(body & (V >= 2) & (X * np.sign(g.y) == x) & (Z == z), col="FFFFFF")
    g.form(mouth, "Shell_light", "FFF6B0", mat=1)
    # the pearl that waits in it
    pearl = g.form((Y <= 1) & (np.abs(X) <= 1) & (Z >= 8) & (Z < 10) & ~((Z == 9) & (np.abs(X) == 1) & (Y == 1)), "Shell_pearl", "FFFFFF", flat=True)
    g.fill(pearl & line, col="C9D6F2")
    # sparkles
    for a, z, s in ((1.2, 3.4, 0.15), (2.4, 1.0, 0.1), (3.5, 1.7, 0.15), (4.6, 3.6, 0.1), (5.6, 1.2, 0.15)):
        p = np.array([2.55 * math.sin(a), 2.55 * math.cos(a), z])
        for ax in range(3):
            w = np.full(3, s)
            w[ax] = 3 * s
            g.box(p - w / 1.02, p + w / 1.02, "Orbit1_spark", "FFFFFF", mat=1)


def prism(g):
    """Prism Egg: a cut crystal that stands on its point; white light falls in at the top, and the rainbow hangs round it in six shards"""
    k = math.pi / 6
    hue = ["FF4468", "FF9A28", "FFE338", "3EE070", "38A4FF", "A856FF"]
    deep = ["C81450", "E05A10", "E8A810", "0FA050", "1660DC", "6A24D0"]
    down = g.z < 2.15
    turn = np.where(down, 0, k)  # the facets above are turned half a step
    ap = g.r * np.cos((g.a + turn + k) % (2 * k) - k)
    rad = np.interp(g.z, [0.0, 2.0, 2.3, 4.0, 5.3], [0.2, 1.78, 1.78, 1.08, 0.0], left=-1, right=-1)
    body = g.form(ap < rad, "Shell", "FFFFFF")
    side = np.floor((g.a + turn + k) / (2 * k)).astype(int) % 6
    for i in range(6):
        g.gradient(body & down & (side == i), 2, [deep[i], hue[i]])
        g.gradient(body & ~down & (side == i), 2, [hue[i], "FFFFFF", "FFFFFF"] if i % 2 else [hue[i], "E4F6FF", "D4EEFF"])
    g.fill(body & (np.abs(g.z - 2.15) < g.h * 1.1), col="FFFFFF", mat=1)
    for i in range(6):
        a = i * 2 * k + k
        x, y = 2.6 * math.sin(a), 2.6 * math.cos(a)
        z = 2.55 + (0.3 if i % 2 else -0.2)
        g.crystal((x, y, z), (0, 0, 1), 1.55, 0.36, "Orbit1_shard", hue[i], sides=4, tip=0.75)
        g.crystal((x, y, z), (0, 0, -1), 1.15, 0.36, "Orbit1_shard", deep[i], sides=4, tip=0.75)
    # what holds it: a ring of small clear crystals
    for i in range(6):
        a = i * 2 * k + k
        g.crystal((0.95 * math.sin(a), 0.95 * math.cos(a), 0), (0, 0, 1), (0.95, 0.65)[i % 2], 0.36, "Detail_base", "CFEEFF", sides=4, tip=0.6, flat=True)


def void(g):
    """Void Egg: a white egg that burst and stopped in time. Inside there is only the void: a black whirl that carries the cap,
    while the pieces of the shell go round it"""
    def teeth(a, n):
        return tri(a / TAU * n)

    rad = outline(g.z / 4.5, 2.05)
    low = 1.9 + 0.7 * teeth(g.a, 5) + 0.3 * teeth(g.a + 0.5, 3)
    bowl = (g.r < rad) & (g.z < low)
    # the cap hangs high above it, a little aslant
    x, y, z = g.x + 0.1, g.y - 0.1, g.z - 0.78 + 0.1 * g.x
    r2, a2 = np.hypot(x, y), np.arctan2(x, y)
    cap = (r2 < outline(z / 4.5, 2.0)) & (z > 2.95 + 0.65 * teeth(a2 + 0.6, 5))
    # both are hollow, dark violet inside
    hole = bowl & (g.r < outline((g.z - 0.36) / 3.8, 1.68)) | cap & (r2 < outline((z - 0.36) / 3.76, 1.63))
    # the void: a whirl that comes out of the bowl and spreads under the cap
    whirl = np.interp(g.z, [1.0, 1.5, 2.0, 2.5, 3.1, 3.6, 4.1, 4.7], [1.7, 1.4, 0.9, 0.58, 0.46, 0.62, 1.05, 1.5], left=9, right=9)
    g.form(bowl | cap, "Shell", "FFFFFF")
    lining = nd.binary_dilation(hole, iterations=1) & (bowl | cap)
    g.fill(lining & ~hole, col="3A1C66", flat=True)
    g.clear(hole)
    v = g.form((hole | (g.z > 1.0) & (g.z < 4.4)) & (g.r < whirl), "Shell_void", "120A20", over=False, flat=True)
    arms = (g.a / TAU * 3 + g.z * 0.6) % 1 < 0.28
    g.fill(v & arms, col="8A3CFF", mat=1)
    # static: black cracks that run down the shell from the notches
    skin = g.outer("Shell$") & (g.r > rad - 0.3) & bowl
    for i in range(5):
        a, end = (i + 0.5) * TAU / 5 + math.pi / 5 * (i % 2), (0.6, 1.2, 0.8, 1.4, 0.5)[i]
        zig = a + 0.2 * (2 * tri(g.z / 0.8 + 0.3 * i) - 1)
        far = np.abs((g.a - zig + math.pi) % TAU - math.pi) * g.r
        g.fill(skin & (far < 0.09 + 0.09 * np.clip(g.z - end, 0, 2)) & (g.z > end), col="120A20", flat=True)
    # the middle of the shell, in pieces
    for i, (a, mid, size) in enumerate(((0.9, 3.5, 0.3), (2.2, 2.75, 0.4), (3.9, 3.4, 0.36), (5.4, 2.9, 0.42))):
        d = (g.a - a + math.pi) % TAU - math.pi
        m = (g.r > 2.45) & (g.r < 2.75) & (np.abs(d) / size + np.abs(g.z - mid + 0.8 * d) / (1.6 * size) < 1)
        g.form(m, "Orbit1_shell", "FFFFFF", over=False, flat=True)
        g.fill(m & (g.r < 2.57), col="7E4FD8")


EGGS = {
    "Common": {"paint": gumdrop, "high": 4.8, "light": "FF96D2", "fx": ("stardust", "FFD9F0"), "inside": "FFD6EC", "tones": {"grain": 0}},
    "Uncommon": {"paint": swirl, "high": 5.3, "light": "FF788C", "fx": ("stardust", "FFFFFF"), "inside": "FFE6EA", "tones": {"grain": 0}},
    "Rare": {"paint": candy, "high": 4.4, "light": "BE8CFF", "fx": ("stardust", "FFE27A"), "inside": "E9D6FF", "tones": {"grain": 0}},
    "Epic": {"paint": glitch, "high": 4.75, "light": "78FFB4", "fx": ("sparks", "FF50DC"), "inside": "2A2140", "tones": {"grain": 0},
             "orbit": {"Orbit1": {"hub": (0, 0, 2.4), "turns": 0.06, "bob": 0.12, "skin": True}}},
    "Legendary": {"paint": pixelclam, "high": 5.0, "light": "FFF6B0", "fx": ("sparks", "FFC8FF"), "inside": "FFFFFF",
                  "orbit": {"Orbit1": {"hub": (0, 0, 2.6), "turns": 0.06, "bob": 0.15}}},
    "Mythic": {"paint": prism, "high": 5.3, "light": "E8F8FF", "fx": ("stardust", "FFFFFF"), "inside": "FFFFFF", "tones": {"grain": 0},
               "orbit": {"Orbit1": {"hub": (0, 0, 2.6), "turns": 0.05, "bob": 0.12}}},
    "Secret": {"paint": void, "high": 5.3, "tris": 11600, "light": "B77BFF", "fx": ("smoke", "14141A"), "inside": "3A2560",
               "orbit": {"Orbit1": {"hub": (0, 0, 2.9), "turns": 0.05, "bob": 0.12, "skin": True}}},
}
