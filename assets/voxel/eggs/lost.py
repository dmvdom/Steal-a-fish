"""The Lost Dimension's eggs (egg set 4). How it works: assets/voxel/EGG_GUIDE.md

Every egg has its own outline: a drop on a branch, a rib cage, a block of ice, a vase, four chained pillars, a tornado, wings."""
import math

import numpy as np
from scipy import ndimage as nd

from voxegg import Egg

PI = math.pi


def turn(g, a):
    """how far round the egg from the angle a, -pi .. pi"""
    return (g.a - a + PI) % (2 * PI) - PI


def at(a, r, z):
    """a place r studs from the axis, at the angle a (0 = front)"""
    return (r * math.sin(a), r * math.cos(a), z)


def edged(g, sides, off=0.0):
    """distance from the axis, but for a shape with so many flat sides"""
    k = PI / sides
    return g.r * np.cos((g.a + off + k) % (2 * k) - k)


def stair(g, n):
    """the height, in steps of n voxels: shapes made with it have fewer and bolder steps"""
    return (np.floor(g.z / (n * g.h) + 1e-6) + 0.5) * n * g.h


def sweep(g):
    """takes away crumbs that touch nothing"""
    lab, n = nd.label(g.id > 0, np.ones((3, 3, 3)))
    size = np.bincount(lab.ravel())
    g.clear((size[lab] < 6) & (lab > 0))


# ------------------------------------------------------------------------------------------------ Common
def amber(g):
    """Amber Egg: a fat drop of golden resin that hangs from an old branch; an ancient dragonfly is caught in it"""
    prof = np.array([(1.0, 0.3), (1.6, 0.7), (1.92, 1.3), (2.0, 1.9), (1.88, 2.45), (1.55, 3.0), (1.12, 3.5), (0.72, 4.0), (0.45, 4.5), (0.36, 4.95)])
    honey, bark, dark = "FF9E14", "7A4524", "552D17"
    z = stair(g, 2)
    g.form((g.r < np.interp(z, prof[:, 1], prof[:, 0])) & (g.z > 0.3) & (g.z < 4.6), "Shell", honey, mat=2, flat=True)
    g.hollow(2)
    # the branch: out of the root on one side, over the top, with a leaf at its end
    g.tube([(-1.9, 0, 0.2), (-2.6, 0, 0.9), (-2.72, 0, 2.0), (-2.6, 0, 3.2), (-2.05, 0, 4.2), (-1.1, 0, 4.72), (0.1, 0, 4.86), (1.5, 0, 4.7)],
           [0.42, 0.34, 0.3, 0.3, 0.32, 0.32, 0.3, 0.2], "Detail_bark", bark, flat=True)
    g.fill(g.pick("bark") & (g.y < -0.12), col=dark)
    g.box((1.4, -0.36, 4.1), (1.95, 0.36, 4.95), "Detail_leaf", "5FC43A", flat=True)
    g.box((1.55, -0.2, 3.75), (1.82, 0.2, 4.1), "Detail_leaf", "5FC43A", flat=True)
    # the root it stands on, with a pool of resin
    ridge = np.sin(5 * g.a + 0.6) > 0
    g.form((g.r < np.where(ridge, 2.35, 1.95)) & (g.z < 0.36), "Detail_bark", bark, flat=True)
    g.fill(g.pick("bark") & ~ridge & (g.z < 0.36), col=dark)
    g.form((g.r < 1.62) & (g.z < 0.5), "Detail_resin", "FFB52E", over=False, flat=True)
    # a slice of the branch counts as shell: so the root stays standing and the branch breaks off with the egg
    g.fill(g.pick("bark") & (g.z > 0.36) & (g.z < 0.64), "Shell_knot")
    # a gleam on the shoulder
    for a in (0.0, PI):
        g.fill(g.outer("^Shell") & (np.abs(turn(g, a + 0.8)) < 0.2) & (np.abs(g.z - 3.0) < 0.3), "Detail_gleam", "FFF6D2", mat=0)
    # the dragonfly, the same from the front and from behind
    b, z = "Body_fly", 2.0
    thin = np.abs(g.y) < 0.19
    for s in (-1, 1):
        for x0, z0, x1, z1, w in ((0.15, 0.36, 1.5, 0.66, 0.27), (0.15, 0.0, 1.4, -0.42, 0.25)):
            t = np.clip((np.round(s * g.x / (3 * g.h)) * 3 * g.h - x0) / (x1 - x0), 0, 1)
            g.form((s * g.x > x0) & (s * g.x < x1) & thin & (np.abs(g.z - z - z0 - t * (z1 - z0)) < w * (0.6 + 0.4 * t)), b, "FFFBE6", flat=True)
    g.box((-0.18, -0.24, z - 1.2), (0.18, 0.24, z + 0.1), b, "B03A12", flat=True)
    g.fill(g.pick(b) & (np.abs(g.x) < 0.2) & (g.z < z - 0.2) & ((np.floor((g.z - z) / (2 * g.h)) % 2) == 0), col="4A160A")
    g.box((-0.27, -0.3, z), (0.27, 0.3, z + 0.55), b, "4A160A", flat=True)
    g.box((-0.38, -0.3, z + 0.55), (0.38, 0.3, z + 0.92), b, "4A160A", flat=True)
    for s in (-1, 1):
        g.box((s * 0.29 - 0.15, -0.36, z + 0.6), (s * 0.29 + 0.15, 0.36, z + 0.92), b, "2FD873", flat=True)


# ------------------------------------------------------------------------------------------------ Uncommon
def fossil(g):
    """Fossil Egg: a sandstone egg that still lies between the ribs of an old sea beast, with an ammonite in the stone"""
    g.egg("Shell", "DDB06E", r=1.6, high=3.6, z=0.3, belly=0.45, tip=0.9, flat=True)
    # layers of sand
    lay = g.z + 0.115 * np.round(1.4 * np.sin(2 * g.a + 1))
    s = g.pick("^Shell")
    for lo, hi, c in ((0, 0.95, "A8693A"), (0.95, 1.3, "F0D29A"), (2.45, 2.8, "C08348"), (3.2, 9, "C08348")):
        g.fill(s & (lay >= lo) & (lay < hi), col=c)
    # the rock it was dug out of
    g.form((edged(g, 7) < 2.5) & (g.z < 0.36), "Detail_rock", "8F5730", flat=True)
    g.form((edged(g, 6, 0.4) < 2.0) & (g.z < 0.66), "Detail_rock", "B5763F", flat=True)
    bone, dark = "FFF6DC", "DCC08E"
    # ribs: arches that stand in a row from the front to the back, open below, with thin ends
    for y, w, top in ((1.35, 2.2, 4.15), (0.45, 2.6, 4.5), (-0.45, 2.6, 4.5), (-1.35, 2.2, 4.15)):
        mid = 2.0
        e = np.hypot(g.x / w, (g.z - mid) / (top - mid))
        thick = np.interp(g.z, [0.3, 1.2, 3.0], [0.2, 0.3, 0.36])
        g.form((e < 1) & (e > 1 - thick / w) & (np.abs(g.y - y) < 0.19), "Detail_rib", bone, flat=True)
        g.fill(g.pick("rib") & (g.z < 0.9), col=dark)
    # the backbone on top, with a spike on every bone; it bends down a little behind
    back = ((1.35, 4.12, 0.34), (0.45, 4.48, 0.4), (-0.45, 4.48, 0.4), (-1.35, 4.12, 0.36), (-2.0, 3.62, 0.3), (-2.45, 3.0, 0.22))
    for i, (y, z, w) in enumerate(back):
        g.box((-w, y - 0.3, z - 0.24), (w, y + 0.3, z + 0.22), "Detail_spine", bone, flat=True)
        if i < 5:
            g.box((-0.13, y - 0.2, z + 0.2), (0.13, y + 0.2, z + 0.56), "Detail_spine", dark, flat=True)
    g.tube([(0, y, z) for y, z, _ in back], 0.17, "Detail_spine", dark, over=False, flat=True)
    # its head, with a long beak, keeps watch in front
    g.box((-0.52, 1.5, 3.72), (0.52, 2.2, 4.5), "Detail_skull", bone, flat=True)
    g.box((-0.3, 2.2, 3.86), (0.3, 2.95, 4.14), "Detail_skull", bone, flat=True)
    g.box((-0.3, 2.1, 3.6), (0.3, 2.75, 3.74), "Detail_skull", dark, flat=True)
    g.fill(g.pick("skull") & (np.abs(g.x) > 0.24) & (np.abs(g.y - 1.93) < 0.2) & (np.abs(g.z - 4.16) < 0.18), col="4A2A18")
    g.fill(g.pick("skull") & (np.abs(np.abs(g.x) - 0.36) < 0.13) & (g.y > 2.05) & (np.abs(g.z - 4.24) < 0.13), col="4A2A18")
    ammonite(g, 1.95, 1.08)
    ammonite(g, 1.95, 1.0, -1)


def ammonite(g, z, size, side=1):
    u, v = -g.x * side, g.z - z
    q, a = np.hypot(u, v), np.arctan2(v, u)
    f = (a + 0.6) % (2 * PI) / (2 * PI)
    rim = size * (0.74 + 0.26 * f)  # it grows once round
    m = g.grow(g.outer("^Shell") & (q < rim) & (g.y * side > 0), 2, "Detail_ammonite", "E8743A", flat=True)
    # the groove winds in: one arm of a spiral; little ribs on the outer round only
    pitch = 0.43 * size
    groove = (q / pitch - f) % 1 < 0.36
    g.fill(m & (np.sin(a * 9) > 0.2) & (q > rim - 0.25), col="FFB878")
    g.fill(m & groove & (q < rim - 0.2), col="5E2010")


# ------------------------------------------------------------------------------------------------ Rare
def frost(g):
    """Frost Egg: a blue egg frozen into a big block of clear ice, with snow piled up on it and icicles at its edges"""
    half, low, top = 1.98, 0.3, 4.2
    X, Y = np.abs(g.x), np.abs(g.y)
    # the block: straight walls, the upright corners cut off, and two big chips knocked out of it
    block = (np.maximum(X, Y) < half) & (X + Y < 2 * half - 0.55) & (g.z > low) & (g.z < top)
    chip = (g.x + g.y - 0.75 * (g.z - 1.2) > 2.75) & (g.z < 2.6) & (g.z > low) | (-g.x - g.y + 0.8 * (g.z - 2.7) > 3.0) & (g.z > 2.2)
    g.form(block & ~chip, "Shell", "7CC8FF", mat=2, flat=True)
    g.hollow(2)
    # what waits in it: an egg with a snowflake
    g.egg("Body_egg", "3E8EF0", r=1.24, high=3.0, z=0.72, belly=0.42)
    egg = g.pick("Body_egg")
    flake = ["#..#..#", ".#.#.#.", "..###..", "#######", "..###..", ".#.#.#.", "#..#..#"]
    px = 0.24
    for i, row in enumerate(flake):
        for j, c in enumerate(row):
            if c == "#":
                g.fill(egg & (np.abs(g.x - (j - 3) * px) < px / 2) & (np.abs(g.z - 2.05 - (3 - i) * px) < px / 2) & (Y > 0.4), col="FFFFFF", flat=True)
    band = 0.12 * np.sign(np.sin(6 * g.a))
    g.fill(egg & (g.z > 3.05 + band), col="BFE6FF")
    g.fill(egg & (g.z < 1.1 + band), col="2462C8")
    # frost on the walls: slanting gleams at the top left and white corners low down
    skin = g.outer("^Shell")
    for wall, u in ((Y > half - 0.2, g.x * np.sign(g.y)), (X > half - 0.2, -g.y * np.sign(g.x))):
        d = u - 0.5 * (g.z - 2.9)
        g.fill(skin & wall & (g.z > 2.3) & (g.z < 3.6) & (np.abs(d - 1.35) < 0.13), "Detail_gleam", "FFFFFF", mat=0, flat=True)
        g.fill(skin & wall & (g.z > 2.6) & (g.z < 3.3) & (np.abs(d - 1.0) < 0.07), "Detail_gleam", "FFFFFF", mat=0, flat=True)
        g.fill(skin & wall & (np.round(-u / 0.24) * 0.24 + np.round((1.0 - g.z) / 0.24) * 0.24 > 1.0), "Detail_rime", "E6F7FF", mat=0, flat=True)
    # the snow on top: a soft heap that hangs over the edge, longer in some places, with icicles
    m = np.maximum(X, Y)
    a4 = np.where(X > Y, g.y, g.x)  # how far along a wall
    hang = 3.92 - 0.26 * np.round(1.3 * np.sin(2.6 * a4 + 1.1 * np.sign(g.x + g.y)))
    g.form((m < half + 0.2) & (X + Y < 2 * half - 0.2) & (g.z > hang) & (g.z < top + 0.24), "Detail_snow", "FFFFFF", over=False)
    g.form((np.hypot(g.x + 0.25, g.y) < 1.75) & (g.z > top) & (g.z < top + 0.5), "Detail_snow", "FFFFFF", over=False)
    g.form((np.hypot(g.x + 0.4, g.y) < 1.15) & (g.z > top) & (g.z < top + 0.78), "Detail_snow", "FFFFFF", over=False)
    for x, y, long in ((1.75, 2.08, 1.0), (1.1, 2.08, 0.6), (-1.5, 2.08, 0.75), (-2.08, 1.4, 1.05), (-2.08, -0.7, 0.7), (2.08, -1.5, 1.0), (2.08, 0.5, 0.65), (-1.2, -2.08, 0.95), (0.9, -2.08, 0.65)):
        g.crystal((x, y, 4.0), (0, 0, -1), long + 0.35, 0.24, "Detail_icicle", "BDEBFF", sides=4, tip=0.8, flat=True)
    # the snow it stands in, with little crystals that glow
    g.form((g.r < 2.62 + 0.24 * np.sign(np.sin(5 * g.a + 0.5))) & (g.z < 0.34), "Detail_snow", "FFFFFF", over=False)
    g.form((m < half + 0.22) & (X + Y < 2 * half - 0.2) & (g.z < 0.6), "Detail_snow", "FFFFFF", over=False)
    for a, long in ((0.72, 1.0), (0.98, 0.65), (2.5, 0.8), (3.95, 1.0), (4.2, 0.65), (5.6, 0.8)):
        g.crystal(at(a, 2.55, 0.2), (0.3 * math.sin(a), 0.3 * math.cos(a), 1), long, 0.25, "Detail_glow", "50E6FF", sides=4, tip=0.6, mat=1)
    sweep(g)


# ------------------------------------------------------------------------------------------------ Epic
def mosaic(g):
    """Mosaic Egg: an egg shaped vase from the sunken city, laid with tiles: a violet fish with golden stripes over the waves; gold foot and handles"""
    p = np.array([(0.75, 0.6), (1.2, 0.95), (1.62, 1.5), (1.9, 2.1), (1.98, 2.65), (1.88, 3.15), (1.6, 3.6), (1.15, 4.0), (0.85, 4.2)])
    gold, deep = "FFC832", "D98E14"
    # the wall goes up in rows of tiles, three voxels each
    n = 28
    g.form((g.r < np.interp(stair(g, 3), p[:, 1], p[:, 0])) & (g.z > 0.6) & (g.z < 4.2), "Shell", "FBF3DF", flat=True)
    g.lathe([(1.4, 0), (1.4, 0.22), (1.1, 0.23), (1.1, 0.42), (0.62, 0.43), (0.62, 0.7)], "Detail_gold", gold, flat=True)
    row = np.floor(g.z / (3 * g.h) + 1e-6).astype(int)
    col = np.floor((g.a + PI) / (2 * PI) * n).astype(int) % n
    dice = np.random.RandomState(4).randint(0, 60, (30, n))[np.clip(row, 0, 29), col]
    skin = g.outer("^Shell")

    def tiles(mask, cols):
        for i, c in enumerate(cols):
            g.fill(skin & mask & (dice % len(cols) == i), col=c)

    crest = np.array([5, 6, 6, 5, 4, 4, 5])[col % 7] if n % 7 == 0 else 5
    tiles(row >= 0, ["FFF8E8", "FFF8E8", "F0DFB8"])
    tiles(row <= crest, ["8CF0E2", "5CD6CE"])
    tiles(row < crest, ["1FA3AE", "127A8C", "35C2C4"])
    tiles(row <= 2, [gold, deep])
    g.fill(skin & (row == 11) & (col % 2 == 0), col="E2552F")
    g.fill(skin & (row == 11) & (col % 2 == 1), col="1FA3AE")
    tiles(row == 10, [gold])
    # studs that glow in the gold band
    g.fill(skin & (row == 10) & (col % 4 == 1), "Detail_stud", "7CFFF0", mat=1)
    fish = [
        "...rrr.....",
        "..ooooo...o",
        ".owwoogo.oo",
        "oowkoogoooo",
        ".oooggoo.oo",
        "..ooooo...o",
        "....rr.....",
    ]
    for a in (0, PI):
        g.art(fish, {"o": "8A3FD6", "r": "E23F8E", "g": "FFC832", "w": "FFFFFF", "k": "1B2440"}, a=a, z=2.85, px=2 * g.h, flat=True)
    # neck, lid and the pearl on it
    g.lathe([(0.85, 4.1), (0.8, 4.4), (1.12, 4.41), (1.12, 4.6)], "Detail_gold", gold, flat=True)
    g.lathe([(0.9, 4.6), (0.82, 4.78), (0.5, 4.95)], "Detail_lid", "127A8C", flat=True)
    g.ball((0, 0, 5.05), 0.27, "Detail_pearl", "7CFFF0", mat=1)
    # handles, curled at both ends
    for s in (-1, 1):
        g.tube([(s * 0.8, 0, 4.2), (s * 1.5, 0, 4.42), (s * 2.2, 0, 4.4), (s * 2.68, 0, 3.95), (s * 2.68, 0, 3.4), (s * 2.35, 0, 2.95), (s * 1.8, 0, 2.7)], 0.2, "Detail_gold", gold, over=False, flat=True)
        g.tube([(s * 2.68, 0, 3.95), (s * 2.8, 0, 4.5), (s * 2.5, 0, 4.85)], [0.2, 0.17, 0.14], "Detail_gold", deep, over=False, flat=True)


# ------------------------------------------------------------------------------------------------ Legendary
def cursed(g):
    """Cursed Egg: a black egg with a burning skull, chained up between four rune stones"""
    slab = np.maximum(np.abs(g.x), np.abs(g.y))
    g.form((slab < 2.1) & (g.r < 2.95) & (g.z < 0.32), "Detail_slab", "4A4560", flat=True)
    g.form((g.r < 1.5) & (g.z < 0.56), "Detail_slab", "6A6488", flat=True)
    g.egg("Shell", "221A30", r=1.66, high=4.0, z=0.45, belly=0.47)
    green = "3CFF7E"
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cx, cy, top = sx * 1.93, sy * 1.93, (3.5, 4.0, 4.5, 4.0)[i]
        q = np.maximum(np.abs(g.x - cx), np.abs(g.y - cy))
        w = np.where(g.z < 0.65, 0.42, np.where(g.z < top - 0.45, 0.31, 0.31 * (top - g.z) / 0.45))
        g.form((q < w) & (g.z < top) & (g.r < 3.05), "Detail_stone", "6A6488")
        # a rune on the two outer sides
        for z in (1.35, 2.35) if top < 4.4 else (1.2, 2.2, 3.2):
            r = (np.abs(g.z - z) < 0.33) & g.outer("stone")
            for u, face in ((g.x - cx, (g.y - cy) * sy > 0.2), (g.y - cy, (g.x - cx) * sx > 0.2)):
                g.fill(r & face & ((np.abs(u) < 0.06) | ((np.abs(u) < 0.2) & (np.abs(np.abs(g.z - z) - 0.18) < 0.06))), "Detail_rune", green, mat=1)
        # its chain, from the top of the stone down to the egg
        a = math.atan2(sx, sy)
        chain(g, at(a, 2.5, top - 0.75), at(a, 1.68, 2.0), 5)
    # the chain round the egg, with the lock in front
    hoop = g.outer("^Shell") & (np.abs(g.z - 1.62) < 0.17)
    m = g.grow(hoop, 2, "Detail_chain", "AEB6CC", flat=True)
    g.fill(m & (np.floor(g.a / (2 * PI) * 20 + 0.5) % 2 == 0), col="6E7690")
    y = 1.72
    g.box((-0.42, y, 0.85), (0.42, y + 0.42, 1.55), "Detail_lock", "F0A830", flat=True)
    g.box((-0.12, y + 0.36, 1.0), (0.12, y + 0.44, 1.36), "Detail_lock", "2A1A10", flat=True)
    skull = ["..#######..", ".#########.", "###########", "#...###...#", "#...###...#", "##..#.#..##", ".####.####.", "..#######..", "..#.#.#.#..", "..#.#.#.#.."]
    for a in (0, PI):
        g.art(skull, {"#": green}, a=a, z=3.0, px=0.212, piece="Shell_skull", mat=1)
    # ghost fire: three tongues, and two lost souls that fly round it
    for x, y, r, top in ((0, 0, 0.56, 5.3), (0.5, 0.2, 0.3, 4.95), (-0.48, -0.2, 0.32, 5.05)):
        t = np.clip((g.z - 4.1) / (top - 4.1), 0, 1)
        q = np.hypot(g.x - x - 0.13 * np.sin(6 * g.z + 2), g.y - y)
        g.form((q < r * (1 - t) ** 0.8 * (0.8 + 0.8 * t)) & (g.z > 4.0) & (g.z < top), "Detail_fire", green, over=False, mat=1)
    for i in range(2):
        a = i * PI + PI / 2
        for k, r, up in ((0, 0.27, 0), (0.24, 0.2, 0.08), (0.42, 0.12, 0.16)):
            g.ball(at(a - k, 1.45, 4.72 + up), r, "Orbit1_soul", green, over=False, mat=1)
    sweep(g)


def chain(g, p, q, n):
    """n links from p to q, flat and upright in turn"""
    p, q = np.array(p), np.array(q)
    for i in range(n):
        c = p + (q - p) * (i + 0.5) / n
        w = 0.2 if i % 2 else 0.13
        g.box(c - (w, w, 0.17), c + (w, w, 0.17), "Detail_chain", "AEB6CC" if i % 2 else "6E7690", flat=True, over=False)


# ------------------------------------------------------------------------------------------------ Mythic
def storm(g):
    """Storm Egg: a tornado that carries the egg, with a thunder cloud on its head and little storms flying round it"""
    prof = np.array([(0.45, 0), (0.32, 0.4), (0.48, 0.9), (0.8, 1.5), (1.15, 2.0), (1.45, 2.5), (1.56, 3.1), (1.42, 3.8), (1.08, 4.45), (0.62, 4.95), (0.2, 5.25)])
    wind = (g.a / (2 * PI) * 2 + g.z * 0.8) % 1
    rad = np.interp(stair(g, 2), prof[:, 1], prof[:, 0]) + 0.17 * (wind < 0.5)
    g.form((g.r < rad) & (g.z < 5.25), "Shell", "22337C", flat=True)
    s = g.pick("^Shell")
    g.fill(s & (wind < 0.5), col="3D5CC4")
    g.fill(s & (wind < 0.13), col="8FC4FF")
    # dust at the foot
    for r, z, c in ((1.25, 0.22, "8E9CCB"), (0.8, 0.42, "C9D4F2")):
        g.form((g.r < r + 0.2 * np.sign(np.sin(5 * g.a + z * 4))) & (g.z < z), "Detail_dust", c, flat=True, over=False)
    # the thunder cloud it sits in
    for i in range(7):
        a = i * 2 * PI / 7 + 0.45
        flat_ball(g, at(a, 1.5, 2.3 + 0.12 * (i % 2)), (0.82, 0.7)[i % 2], 0.72, "Detail_cloud", "F2F5FF")
    c = g.pick("cloud")
    g.fill(c & (g.z < 2.38), col="B4BEE0")
    g.fill(c & (g.z < 2.06), col="6573B0")
    # lightning: out of the cloud, and one on the egg in front and behind
    yellow = "FFE128"
    for i in range(3):
        a = i * 2 * PI / 3 + PI / 3
        for r, da, z0, z1 in ((1.7, 0.16, 1.45, 1.95), (1.7, 0.0, 1.2, 1.55), (1.7, -0.16, 0.95, 1.3), (1.7, 0.1, 0.72, 1.05), (1.7, -0.06, 0.4, 0.82)):
            p = at(a + da, r, 0)
            g.box((p[0] - 0.14, p[1] - 0.14, z0), (p[0] + 0.14, p[1] + 0.14, z1), "Detail_bolt", yellow, mat=1, over=False)
    bolt = ["....#", "...##", "..##.", ".####", "...#.", "..##.", ".##..", ".#...", "#...."]
    for a in (0, PI):
        g.art(bolt, {"#": yellow}, a=a, z=3.75, px=2 * g.h, raised=1, piece="Detail_bolt", mat=1)
    # three little storms
    for i in range(3):
        a = i * 2 * PI / 3 + 0.9
        p = np.array(at(a, 2.36, 4.0))
        tx, ty = math.cos(a), -math.sin(a)
        for k, r, up in ((0, 0.46, 0.08), (-0.45, 0.32, 0), (0.45, 0.34, 0)):
            flat_ball(g, p + (tx * k, ty * k, up), r, 0.85, "Orbit1_cloud", "F2F5FF")
        g.fill(g.pick("Orbit1_cloud") & (g.z < 3.95), col="8E9CCB")
        for k, z0, z1 in ((0.16, 3.5, 3.85), (-0.02, 3.3, 3.6), (0.14, 3.08, 3.38)):
            q = p + (tx * k, ty * k, 0)
            g.box((q[0] - 0.12, q[1] - 0.12, z0), (q[0] + 0.12, q[1] + 0.12, z1), "Orbit1_bolt", yellow, mat=1, over=False)
    sweep(g)


def flat_ball(g, p, r, tall, piece, col, **kw):
    """a puff of cloud: a ball in three steps, flat below"""
    d = np.hypot(g.x - p[0], g.y - p[1])
    v = (g.z - p[2]) / (r * tall)
    m = ((d < r) & (v > -0.55) & (v < 0.45)) | ((d < r * 0.76) & (v > -0.8) & (v < 0.82)) | ((d < r * 0.42) & (v >= 0.8) & (v < 1.0))
    return g.form(m, piece, col, over=False, flat=True, **kw)


# ------------------------------------------------------------------------------------------------ Secret
def dragon(g):
    """Dragon Egg: jade scales with molten gold under them, wings, horns, talons that hold it and the dragon's pearl over it"""
    prof = [(0.85, 0.35), (1.2, 0.75), (1.42, 1.35), (1.5, 1.95), (1.44, 2.6), (1.24, 3.2), (0.92, 3.75), (0.5, 4.2), (0.1, 4.4)]
    p = np.array(prof)
    molten = "FF8A14"
    g.lathe(prof, "Shell", molten, mat=1)
    # rows of scales like roof tiles: each row stands out more at its lower edge
    step, z0 = 0.66, 0.3
    row = np.floor((g.z - z0) / step).astype(int)
    v = (g.z - z0) / step - row  # 0 = lower edge
    n = np.array([8, 9, 9, 9, 8, 6, 5, 5, 5])[np.clip(row, 0, 8)]
    u = g.a / (2 * PI) * n + (row % 2) * 0.5
    off = np.abs(u % 1 - 0.5)
    tongue = off < np.interp(v, [0, 0.3, 0.6, 1], [0.05, 0.27, 0.44, 0.45])
    rad = np.interp(stair(g, 2), p[:, 1], p[:, 0], left=-1, right=-1) + 0.2
    m = g.form(tongue & (g.r < rad) & (rad > 0.3) & (g.r > rad - 0.5), "Shell_scale", "1FA06C", flat=True)
    for i, (c, lip) in enumerate((("232A40", "4C6A8A"), ("14504A", "3C9A86"), ("15704F", "4CC48E"), ("1B8C5C", "6CE0A4"), ("22A66C", "8CF5BC"), ("30BE7C", "B4FFD4"), ("30BE7C", "B4FFD4"))):
        g.fill(m & (row == i), col=c)
        g.fill(m & (row == i) & (v < 0.26), col=lip)
    ivory, gold = "FFE9B8", "F2AE2C"
    # talons
    for i in range(4):
        a = i * PI / 2 + PI / 4
        g.tube([at(a, 1.2, 0.15), at(a, 1.9, 0.3), at(a, 2.08, 0.8), at(a, 1.92, 1.3), at(a, 1.68, 1.7)], [0.26, 0.32, 0.28, 0.2, 0.08], "Detail_claw", ivory)
        g.fill(g.pick("claw") & (g.z < 0.75), col=gold)
    # horns
    for s in (-1, 1):
        g.tube([(s * 0.6, 0, 3.7), (s * 1.15, 0, 4.0), (s * 1.42, -0.05, 4.45), (s * 1.3, -0.1, 4.95), (s * 1.05, -0.1, 5.2)], [0.34, 0.31, 0.25, 0.17, 0.07], "Detail_horn", ivory)
        g.fill(g.pick("horn") & (np.hypot(g.x - s * 0.6, g.z - 3.7) < 0.62) & (g.x * s > 0), col=gold)
    for s in (-1, 1):
        wing(g, s)
    # the pearl between the horns, and fire round the foot
    g.ball((0, 0, 4.88), 0.34, "Orbit2_pearl", "FFF3A0", mat=1, over=False)
    for i in range(3):
        a = i * 2 * PI / 3 + 0.3
        for k, r, up in ((0, 0.27, 0), (0.12, 0.2, 0.14), (0.21, 0.12, 0.3)):
            g.ball(at(a - k, 2.74, 0.5 + up), r, "Orbit1_fire", molten, over=False, mat=1)
    sweep(g)


def wing(g, s):
    X = g.x * s
    back = -1.0 + 0.5 * (X - 1.0)  # where the wing is: it comes forward to its end
    near = np.abs(g.y - back)
    hub = np.array([1.05, 2.75])
    tips = [np.array(t) for t in ((2.3, 5.0), (2.95, 3.65), (2.8, 2.2), (1.9, 1.25))]
    skin = np.zeros(g.shape, bool)
    for a, b in zip(tips, tips[1:]):  # skin between two fingers, hollowed at its edge
        ab, hb = a - hub, b - hub
        det = ab[0] * hb[1] - ab[1] * hb[0]
        qx, qz = X - hub[0], g.z - hub[1]
        i, j = (qx * hb[1] - qz * hb[0]) / det, (ab[0] * qz - ab[1] * qx) / det
        skin |= (i >= -0.02) & (j >= -0.02) & (i + j < 1 - 0.75 * i * j)
    g.form(skin & (near < 0.13) & (g.r < 3.05), "Detail_wing", "E0561E", over=False, flat=True)
    g.fill(g.pick("wing") & (np.hypot(X - hub[0], g.z - hub[1]) > 1.35) & (g.x * s > 0), col="FF9A2E")
    for t in tips:
        a = np.array([s * hub[0], -1.0, hub[1]])
        b = np.array([s * t[0], -1.0 + 0.5 * (t[0] - 1.0), t[1]])
        g.tube([a, (a + b) / 2, b], [0.2, 0.17, 0.12], "Detail_bone", "15704F")


EGGS = {
    "Common": {"paint": amber, "high": 4.95, "clear": 38, "inside": "FFD98A", "light": "FFB43C", "fx": ("sparks", "FFD98A")},
    "Uncommon": {"paint": fossil, "high": 4.8, "light": "FFD28C", "fx": ("none", "")},
    "Rare": {"paint": frost, "high": 5.0, "clear": 58, "light": "82DCFF", "fx": ("snow", "EBFAFF"), "inside": "D8F3FF"},
    "Epic": {"paint": mosaic, "high": 5.3, "light": "FFD778", "fx": ("bubbles", "BFFFF4"), "tones": {"grain": 0}},
    "Legendary": {"paint": cursed, "high": 5.3, "light": "5AFF96", "fx": ("smoke", "6EFFA0"), "inside": "7A5AA8",
                  "orbit": {"Orbit1": {"axis": (0, 0, 1), "hub": (0, 0, 4.7), "turns": 0.08, "bob": 0.08}}},
    "Mythic": {"paint": storm, "high": 5.25, "light": "FFE65A", "fx": ("sparks", "8CC8FF"),
               "orbit": {"Orbit1": {"axis": (0, 0, 1), "hub": (0, 0, 4.0), "turns": 0.1, "bob": 0.12}}},
    "Secret": {"paint": dragon, "high": 5.3, "light": "FFB43C", "fx": ("embers", "FFAA28"), "inside": "FFC45A",
               "orbit": {"Orbit1": {"axis": (0, 0, 1), "hub": (0, 0, 0.7), "turns": 0.12, "bob": 0.12},
                         "Orbit2": {"axis": Egg.axis(20), "hub": (0, 0, 4.88), "turns": 0.12, "bob": 0.08}}},
}
