"""The Ocean's eggs (egg set 1). How it works: assets/voxel/EGG_GUIDE.md
Sizes are studs, so the eggs keep their shape when the number of voxels changes."""
import contextlib
import math

import numpy as np
from scipy import ndimage as nd

from voxegg import Egg

TAU = 2 * math.pi


# ------------------------------------------------------------------------------------------------ small tools
def at(a, r, z):
    """a place: a = angle round the egg (0 = front, + = towards +x), r = distance from the axis"""
    return np.array([r * math.sin(a), r * math.cos(a), z])


def turn(v):
    """an angle back between -pi and pi"""
    return (v + math.pi) % TAU - math.pi


def curve(points, n=5):
    """a smooth line through the points (n steps between two of them)"""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = p[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


@contextlib.contextmanager
def steps(g, n=2):
    """shapes made in here are the same over n voxels of height: clean pixel steps, and half the triangles for slanted things"""
    z, own = g.z, g.centres
    low = z[0, 0, 0] - g.h / 2
    g.z = (np.floor((z - low) / (n * g.h) + 1e-6) + 0.5) * n * g.h + low
    g.centres = lambda: (g.x, g.y, g.z)
    try:
        yield
    finally:
        g.z, g.centres = z, own


def shard(g, p, d, long, r, piece, col, **kw):
    """a square splinter of glass from p along d"""
    with steps(g):
        return g.crystal(p, d, long, r, piece, col, sides=4, tip=0.8, over=False, **kw)


# ------------------------------------------------------------------------------------------------ Common
def bubble(g):
    """Bubble Egg: a big soap bubble with small ones climbing off it and a baby fish inside, blown out of a heap of foam"""
    g.egg("Shell", "86DBFF", r=2.0, high=3.85, z=0.4, belly=0.48, mat=2, flat=True)
    small = [((1.35, 0.3, 4.1), 0.72), ((0.75, 0.3, 4.92), 0.36)]
    with steps(g):
        for p, r in small:
            g.ball(p, r, "Shell_small", "A6E6FF", over=False, mat=2, flat=True)
    # the heap of foam: fat round bubbles
    g.form((g.r < 1.8) & (g.z < 0.6), "Detail_foam", "BDEBFF", flat=True)
    for i in range(7):
        big = i % 2 == 0
        with steps(g):
            g.ball(at(TAU * i / 7 + 0.35, 1.95, 0.5 if big else 0.32), 0.76 if big else 0.62, "Detail_foam", "FFFFFF" if big else "A8E2FF", flat=True)
    g.hollow(2)
    g.form((g.r < 1.45) & (g.z > 0.5) & (g.z < 0.95), "Detail_sand", "FFDD94", over=False, flat=True)
    # the shine of soap: a white window high up and a pink bow low down, on both sides
    skin = g.outer("^Shell$")
    for a in (0.0, math.pi):
        d = turn(g.a - a - 1.2)
        g.fill(skin & (np.abs(d) < 0.3) & (np.abs(g.z - 3.72) < 0.22), "Detail_gleam", "FFFFFF", mat=0, flat=True)
        g.fill(skin & (np.abs(d - 0.42) < 0.09) & (np.abs(g.z - 3.2) < 0.2), "Detail_gleam", "FFFFFF", mat=0, flat=True)
        d = turn(g.a - a + 1.1)
        g.fill(skin & (np.abs(d) < 0.09) & (np.abs(g.z - 2.35) < 0.6), "Detail_gleam", "FF9BE0", mat=0, flat=True)
        g.fill(skin & (np.abs(d - 0.18) < 0.09) & (np.abs(g.z - 1.8) < 0.4), "Detail_gleam", "FF9BE0", mat=0, flat=True)
    for p, r in small:
        g.fill(g.outer("Shell_small") & g.near(np.array(p) + r * np.array([0.35, 0.6, 0.6]), r * 0.42), "Detail_gleam", "FFFFFF", mat=0, flat=True)
    babyfish(g, 0.1, 0.0, 2.25)
    for x, y, high, c in ((-1.15, 0.35, 2.1, "35B85C"), (1.2, -0.35, 1.8, "6BDB6A")):
        g.tube([(x, y, 0.9), (x, y, high)], 0.13, "Body_weed", c, over=False, flat=True)


def babyfish(g, x, y, z):
    """a round baby fish, looking to +x: sunny yellow with big raspberry dots, a violet back and violet fins"""
    b, sun, dot, fin = "Body_fish", "FFD632", "FF4F9A", "7A3FE0"
    g.ball((x, y, z), (0.92, 0.5, 0.72), b, sun, flat=True)
    g.fill(g.pick(b) & (g.z < z - 0.38), col="FFF3A8")
    g.fill(g.pick(b) & (g.z > z + 0.36 + 0.12 * np.sin(5 * (g.x - x))), col=fin)
    for dx, dz, r in ((-0.12, 0.05, 0.17), (-0.5, 0.12, 0.15), (-0.36, -0.28, 0.15)):
        g.fill(g.pick(b) & (np.hypot(g.x - x - dx, g.z - z - dz) < r), col=dot)
    for s in (-1, 1):
        g.tube([(x - 0.8, y, z), (x - 1.3, y, z + 0.42 * s)], [0.16, 0.27], b, fin, flat=(1, 1.4, 1))
    g.tube([(x - 0.35, y, z + 0.66), (x + 0.2, y, z + 0.92)], [0.12, 0.2], b, dot, flat=(1, 1.4, 1))
    fish = nd.binary_dilation(g.id == 0) & g.pick(b)
    for s in (-1, 1):
        side = fish & ((g.y - y) * s > 0.12)
        for ex, half, col in ((0.46, 0.3, "FFFFFF"), (0.54, 0.17, "141420")):
            g.fill(side & (np.abs(g.x - x - ex) < half) & (np.abs(g.z - z - 0.1) < half), col=col)
        g.fill(side & (np.abs(g.x - x - 0.62) < 0.1) & (np.abs(g.z - z - 0.2) < 0.08), col="FFFFFF")
        g.ball((x + 0.02, y + 0.52 * s, z - 0.2), (0.24, 0.1, 0.15), b, fin, flat=True)


# ------------------------------------------------------------------------------------------------ Uncommon
def kelp(g):
    """Kelp Egg: a speckled egg in the arms of a kelp plant: it stands on the roots, and long wavy leaves close round it and stream up"""
    g.egg("Shell", "F6EDC8", r=1.45, high=3.5, z=0.6, belly=0.45)
    for p, _ in g.points(22, 4, 0.2):
        g.fill(g.outer("Shell") & g.near(p, 0.19), col="C2A568")
    # roots: a claw that lifts the egg off the ground
    for i in range(6):
        a = TAU * i / 6 + 0.25
        with steps(g):
            g.tube(curve([at(a, 0.8, 1.0), at(a, 1.5, 0.85), at(a + 0.12, 2.0, 0.35), at(a + 0.3, 2.65, 0.15)], 3), np.linspace(0.32, 0.17, 10), "Detail_root", "94702F")
    g.form((g.r < 1.2) & (g.z < 0.9), "Detail_root", "7A5A24", over=False)
    # leaves: ribbons that lie on the egg, lean all the same way, and stream up above it to a soft point.
    # A light rib runs up the middle, one half is in the shade, and the edges are frilled
    path = np.array([(0.95, 0.6), (1.35, 1.2), (1.57, 1.9), (1.6, 2.5), (1.62, 3.1), (1.78, 3.7), (2.05, 4.3), (2.42, 4.85), (2.6, 5.3)])
    for i in range(6):
        tall = i % 2 == 0
        top = 5.22 if tall else 4.2
        a0 = TAU * i / 6
        t = np.clip((g.z - 0.7) / (top - 0.7), 0, 1)
        far = np.interp(g.z if tall else g.z * 1.1 - 0.05, path[:, 1], path[:, 0])
        off = turn(g.a - a0 - 0.95 * t - 0.16 * np.sin(g.z * 2.3)) * far
        w = (0.7 if tall else 0.56) * np.sin(math.pi * t ** 0.75) ** 0.75
        w = w * (1 + 0.16 * np.sign(np.sin(g.z * TAU / 0.62 + i)))  # the frill
        leaf = (np.abs(g.r - far) < 0.15) & (np.abs(off) < np.maximum(w, 0.1)) & (g.z > 0.7) & (g.z < top)
        light, mid, dark = ("3FAE4A", "9BE86A", "237A3E") if tall else ("8FE05A", "D6F78E", "58B546")
        m = g.form(leaf, "Detail_leaf", light, over=tall, flat=True)
        g.fill(m & (off < -0.1), col=dark)
        g.fill(m & (np.abs(off) < 0.1) & (t < 0.86), col=mid)
        if tall:
            g.ball(at(a0 - 0.35, 1.5, 1.12), 0.36, "Detail_bulb", "F2C93C")
            g.fill(g.pick("bulb") & g.near(at(a0 - 0.35, 1.72, 1.3), 0.17), col="FFF0A0", flat=True)


# ------------------------------------------------------------------------------------------------ Rare
def conch(g):
    """Conch Shell: a big blue sea snail shell, with a winding spire, a crown of knobs and a wide pink mouth"""
    lean = 0.0
    x = g.x * math.cos(lean) - (g.z - 2.2) * math.sin(lean)
    z = g.x * math.sin(lean) + (g.z - 2.2) * math.cos(lean) + 2.2
    r, a = np.hypot(x, g.y), np.arctan2(x, g.y)
    env = np.array([(0.5, -0.4), (0.75, 0.4), (1.25, 1.1), (1.65, 1.8), (1.85, 2.4), (1.72, 2.9), (1.32, 3.5), (0.9, 4.15), (0.52, 4.75), (0.16, 5.32)])
    rad = np.interp(z, env[:, 1], env[:, 0], left=-1, right=-1)
    # the winding: one groove that climbs to the tip, the whorls get lower and lower
    wind = np.log(np.maximum(6.3 - z, 0.4)) / math.log(1.42) + a / TAU
    f = wind % 1
    high = np.clip((z - 2.0) / 0.7, 0, 1)
    bulge = np.interp(f, [0, 0.12, 0.35, 0.6, 1], [-0.16, 0.0, 0.17, 0.15, -0.2])
    g.form(r <= rad * (1 + bulge * high), "Shell", "3F86E8")
    skin = g.outer("Shell")
    g.fill(skin & (f > 0.72) & (z > 2.1), col="235BBE")
    g.fill(skin & (f > 0.12) & (f < 0.32) & (z > 2.1), col="CFE9FF")
    low = skin & (z <= 2.1)
    g.fill(low & (np.abs(z - 1.75) < 0.13), col="CFE9FF")
    g.fill(low & (z < 1.0), col="235BBE")
    # the crown of knobs on the widest whorl
    for i in range(7):
        b = 1.05 + i * 0.74
        p = at(b, 1.8, 2.72 + 0.13 * i)
        p[0] += 0.08
        d = at(b, 1, 0.7)
        shard(g, p - d * 0.3, d, 1.15 - 0.05 * i, 0.42, "Detail_knob", "FFF1D6", flat=True)
    # the mouth: a wide ear of shell at the front, bent open to the right
    n = np.array([0.0, 1.0, 0.0])
    n /= np.linalg.norm(n)
    s = np.array([-n[1], n[0], 0.0])
    c = np.array([-0.72, 1.12, 1.95])
    u = (g.x - c[0]) * s[0] + (g.y - c[1]) * s[1]
    v = g.z - c[2]
    w = (g.x - c[0]) * n[0] + (g.y - c[1]) * n[1]
    flare = 1 + 0.18 * np.clip(w / 0.5, -1, 1)
    # round at the outer side, pulled into a point above and into a spout below
    slim = np.interp(v, [-1.9, -1.2, -0.35, 0.35, 0.9, 1.75], [0.5, 0.82, 1.0, 1.0, 0.86, 0.3])
    ear = np.maximum(np.abs(u - 0.16 * v) / (1.36 * flare * slim * np.sqrt(np.clip(1.02 - (v / 1.95) ** 4, 1e-3, 1))), np.abs(v) / 1.95)
    g.form((ear < 1) & (w > -1.3) & (w < 0.42), "Shell_ear", "3F86E8", over=False)
    g.form((ear < 1) & (w > 0.1) & (w < 0.55), "Shell_lip", "FFC2D6")
    hole = np.hypot((u - 0.16 * v) / (1.0 * slim), v / 1.45) ** 2 + ((w - 0.55) / 1.15) ** 2
    g.clear(hole < 1)
    mouth = nd.binary_dilation(hole < 1, iterations=2) & (g.id > 0) & ~g.pick("lip") & (w < 0.6)
    g.fill(mouth, "Detail_mouth", "FF7FAE")
    g.fill(mouth & (w < -0.15), col="E84F8C")
    g.fill(mouth & (w < -0.42), col="A82A66")
    # no lonely blue pixels on the rim of the lip
    pink = nd.uniform_filter((g.pick("lip|mouth")).astype(float), 3) * 27
    blue = g.pick("^Shell$|^Shell_ear") & g.outer(".") & (g.y > 0)
    g.fill(blue & (pink >= 6) & (nd.uniform_filter(g.pick("^Shell$|^Shell_ear").astype(float), 3) * 27 <= 9), "Shell_lip", "FFC2D6")
    # a bed of sand
    sand = 1.75 + 0.22 * np.sin(3 * g.a + 1) + 0.1 * np.sin(5 * g.a)
    g.form((g.r < sand) & (g.z < 0.26), "Detail_sand", "FFE0A0", over=False)
    g.form((g.r < sand - 0.5) & (g.z < 0.52), "Detail_sand", "FFE0A0", over=False)


# ------------------------------------------------------------------------------------------------ Epic
def coral(g):
    """Coral Egg: a squat purple egg that carries a whole coral bush on its head like antlers, with glowing tips"""
    g.egg("Shell", "8D4BE0", r=2.05, high=3.1, z=0.2, belly=0.45, tip=0.8)
    for p, _ in g.points(24, 6, 0.1, 0.9):  # polyps: light rings with a dark middle
        g.fill(g.outer("Shell") & g.near(p, 0.25), col="C79BFF")
        g.fill(g.outer("Shell") & g.near(p, 0.1), col="5A25A8")
    tips = []

    def branch(points, r, col="FF6FA6"):
        with steps(g):
            g.tube(curve(points, 4), np.linspace(r, r * 0.72, (len(points) - 1) * 4 + 1), "Detail_coral", col)
        tips.append(np.asarray(points[-1], float))

    for i, (a, lean, top) in enumerate(((1.35, 2.3, 4.85), (-1.45, 2.35, 4.6), (0.15, 0.95, 4.95), (2.9, 1.5, 4.5))):
        root, knee, end = at(a, 0.75, 2.7), at(a, lean * 0.68, 3.65), at(a, lean, top)
        branch([root, knee, end], 0.3)
        side = np.array([math.cos(a), -math.sin(a), 0])
        branch([knee, knee + side * 0.45 + [0, 0, 0.45], knee + side * 0.62 + [0, 0, 1.05]], 0.23)
        mid = (knee + end) / 2
        branch([mid, mid - side * 0.42 + [0, 0, 0.2], mid - side * 0.6 + [0, 0, 0.62]], 0.21)
        if lean > 2:
            out = at(a, 1, 0)
            branch([knee, knee + out * 0.6 + [0, 0, 0.02], knee + out * 1.15 + [0, 0, 0.32]], 0.22)
    for p in tips:
        g.ball(p + [0, 0, 0.06], 0.24, "Detail_tip", "FFC23A", mat=1)
    # a starfish that sits on it
    star = turn(g.a - 0.55) * 1.95
    v = g.z - 1.75
    arm = 0.27 + 0.42 * np.clip(np.cos(5 * np.arctan2(star, v)), 0, 1) ** 1.5
    m = g.grow(g.outer("Shell") & (np.hypot(star, v) < arm) & (g.y > 0), 2, "Detail_star", "FFD23F", flat=True)
    g.fill(m & (np.hypot(star, v) < 0.15), col="FF9A2E")
    # the foot: a ring of round coral stones, pink and orange tubes
    g.form((g.r < 1.7) & (g.z < 0.5), "Detail_foot", "FF9A5A", over=False)
    for i in range(8):
        a = TAU * i / 8 + 0.1
        r = 0.5 if i % 2 else 0.4
        z = 0.95 if i % 2 else 0.6
        m = g.form((np.hypot(g.x - 2.05 * math.sin(a), g.y - 2.05 * math.cos(a)) < r) & (g.z < z), "Detail_foot", "FF9A5A" if i % 2 else "FF6FA6")
        if i % 2:
            hole = (np.hypot(g.x - 2.05 * math.sin(a), g.y - 2.05 * math.cos(a)) < r - 0.2) & (g.z > z - 0.3) & m
            g.clear(hole)
            g.fill(nd.binary_dilation(hole) & m, col="B8492A")


# ------------------------------------------------------------------------------------------------ Legendary
def clam(g):
    """Pearl Clam: a golden giant clam stands wide open, on its blue lips lies a pearl as big as an egg, small pearls circle it"""
    half = 2.6

    def stripes(m, a):
        wave = np.cos(a * 11)
        g.fill(m & (wave > 0.25), col="FFDD6B")
        g.fill(m & (wave < -0.6), col="D98A1C")

    # the lower half: a wide bowl with a wavy lip
    a = np.arctan2(g.x, g.y + 2.9)
    wave = np.cos(a * 11)
    q = np.hypot(g.x / half, (g.y - 0.25) / 2.36) / (1 + 0.06 * wave)
    with steps(g):
        bowl = (q < np.sqrt(np.clip(1 - np.clip((1.3 - g.z) / 1.45, 0, 1) ** 2, 0, 1)))
    low = g.form(bowl & (g.z < 1.3 + 0.24 * np.sign(wave) * (np.abs(wave) > 0.3)), "Shell_low", "F7B52E", flat=True)
    stripes(low, a)
    # the lips: soft blue flesh with a violet hem
    g.clear(low & (q < 0.88) & (g.z > 1.02))
    g.form((q < 0.88) & (g.z > 0.78) & (g.z < 1.02 + 0.2 * (q > 0.72)), "Detail_lip", "7A4BE0", flat=True)
    g.fill(g.pick("lip") & (q < 0.72), col="1FB6C9")
    g.fill(g.pick("lip") & (q < 0.66) & (q > 0.56) & (wave > 0.2), col="9FF5EC")
    # the upper half stands open behind it: ribs spread like a fan, wavy at the top
    with steps(g, 3):
        back = -1.62 + 0.27 * (g.z - 1.3)  # it leans over the pearl a little
    b = np.arctan2(g.x, g.z - 0.1)
    wide = -np.cos(b * 13)
    f = np.hypot(g.x / 2.4, (g.z - 3.1) / 2.03) / (1 + 0.07 * wide)
    bulge = np.round(0.9 * np.sqrt(np.clip(1 - f ** 2.6, 0, 1)) / (2 * g.h)) * 2 * g.h
    in_ = back - g.y  # how far behind the opening
    fan = (f < 1) & (g.z > 1.0) & (in_ > -0.12) & (in_ < bulge + 0.2)
    cup = fan & (f < 0.87) & (in_ < bulge - 0.15)
    fan = g.form(fan & ~cup, "Shell_up", "F7B52E", over=False, flat=True)
    g.fill(fan & (wide > 0.25), col="FFDD6B")
    g.fill(fan & (wide < -0.6), col="D98A1C")
    pink = fan & nd.binary_dilation(cup, iterations=1) & (f < 0.9) & (in_ < bulge)
    g.fill(pink, col="FFD3E6")
    g.fill(pink & (f < 0.6), col="FFEFF6")
    # the pearl
    g.egg("Shell", "FFF6EC", r=1.32, high=2.75, z=0.85, belly=0.46, over=True)
    pearl = g.outer("^Shell$")
    g.fill(pearl, flat=True)
    g.gradient(pearl, 2, ["D9B3F0", "F6CCE6", "FFE8E6", "FFF8EE", "FFFFFF"])
    g.fill(pearl & (np.abs(turn(g.a - 0.6)) < 0.25) & (np.abs(g.z - 2.7) < 0.28), col="FFFFFF", flat=True)
    # small pearls that circle it
    for i in range(3):
        p = at(TAU * i / 3 + 0.9, 1.2, 4.05) + [0, 0.45, 0]
        g.ball(p, 0.3 - 0.05 * i, "Orbit1_pearl", "8FF5E6", mat=1)


# ------------------------------------------------------------------------------------------------ Mythic
def magma(g):
    """Magma Egg: a volcano in the shape of an egg: black plates that float on lava, the top blown open into a crown of black glass"""
    g.egg("Shell", "2C2733", r=2.0, high=4.9, z=0.0, belly=0.36, tip=1.1)
    # the crater: the top is gone, lava boils in it
    g.clear(g.z > 3.7)
    g.clear((g.r < 1.1) & (g.z > 3.3))
    # plates with lava between them
    _, line = g.cells(14, 5, 0.12, low=0.02, high=0.95)
    skin = g.outer("Shell")
    seam = skin & line & (g.z < 3.5) & (g.r > 1.12)
    plates = skin & ~nd.binary_dilation(seam) & (g.z < 3.6) & (g.r > 1.2)
    g.grow(plates, 1, "Shell", "3A3342")
    g.fill(seam, "Shell_lava", "FF6A12", mat=1)
    g.form((g.r < 1.2) & (g.z > 3.0) & (g.z < 3.5), "Detail_lava", "FFC22E", mat=1)
    # the crown: big shards of black glass bent outwards, with room for the streams
    for i, (long, w) in enumerate(((1.75, 0.5), (1.25, 0.42), (1.8, 0.52), (1.3, 0.44), (1.7, 0.5), (1.35, 0.44), (1.55, 0.46))):
        a = TAU * i / 7 + 0.85
        shard(g, at(a, 1.35, 3.3), at(a, 0.42, 1), long, w, "Detail_glass", "4E4166")
    # streams that run down between them: yellow in the middle, orange at the sides
    for a, low, w in ((0.4, 1.5, 0.36), (2.2, 2.1, 0.32), (-1.84, 1.75, 0.34)):
        off = np.abs(turn(g.a - a)) * g.r
        m = g.outer("Shell|glass") & (off < w) & (g.z > low + 0.6 * off) & (g.z < 3.9) & (g.r > 0.9)
        m = g.grow(m, 2, "Detail_lava", "FF6A12", mat=1)
        g.fill(m & (off < w * 0.45) & (g.z > low + 0.35), col="FFC22E")
    # the splash
    g.tube([(0, 0, 3.4), (0.05, 0, 4.2), (0.12, 0.05, 4.75)], [0.6, 0.3, 0.2], "Detail_lava", "FFC22E", mat=1)
    g.ball((0.15, 0.05, 4.85), 0.33, "Detail_lava", "FFC22E", mat=1)
    # more glass at the foot
    for i in range(6):
        a = TAU * i / 6 + 0.1
        shard(g, at(a, 1.75, 0.1), at(a, 0.62, 1.0), 1.8 if i % 2 else 1.25, 0.5, "Detail_glass", "4E4166")
    g.form((g.r < 1.9) & (g.z < 0.22), "Detail_glass", "2C2733", over=False)
    # rocks in the air
    for i in range(3):
        p = at(TAU * i / 3 + 1.2, 2.6, 3.1)
        s = 0.34 - 0.05 * i
        g.box(p - [s, s, s * 0.6], p + [s, s, s * 0.6], "Orbit1_rock", "4E4166")
        g.box(p - [s * 0.6, s * 0.6, s * 1.1], p + [s * 0.6, s * 0.6, s * 1.1], "Orbit1_rock", "3A3342")
        g.fill(g.pick("Orbit1") & (g.z < p[2] - s * 0.5) & g.near(p, 1), col="FF6A12", mat=1)


# ------------------------------------------------------------------------------------------------ Secret
RUNES = [
    ["XXX", "X.X", "X.X", "..X", "XXX"],
    ["X.X", "X.X", "XXX", ".X.", ".X."],
    ["XX.", "..X", ".X.", "X..", ".XX"],
]


def abyss(g):
    """Abyss Egg: the egg from the bottom of the sea. Long arms hold it up, one glowing eye is already awake, rune stones circle it"""
    g.egg("Shell", "231A4A", r=1.65, high=3.95, z=0.7, belly=0.46, tip=1.1)
    skin = g.outer("Shell")
    g.gradient(skin, 2, ["140F30", "2A1F5E", "3D2B86", "5B3FB8"])
    # the eye
    n = np.abs(g.x) / (0.78 * np.sqrt(np.clip(1 - (np.abs(g.z - 2.7) / 1.05) ** 2, 1e-6, 1)))
    inz = np.abs(g.z - 2.7) < 1.05
    front = g.y > 0
    lid = np.abs(g.x) / (1.12 * np.sqrt(np.clip(1 - (np.abs(g.z - 2.7) / 1.4) ** 2, 1e-6, 1)))
    g.grow(skin & front & (lid < 1) & (np.abs(g.z - 2.7) < 1.4) & ~((n < 1) & inz), 2, "Shell_lid", "6D48D8")
    eye = g.outer("Shell") & front & (n < 1) & inz
    g.fill(eye, "Detail_eye", "2BFFE0", mat=1)
    g.fill(eye & (np.abs(g.x) < 0.2 * np.sqrt(np.clip(1 - (np.abs(g.z - 2.7) / 0.85) ** 2, 0, 1))), "Detail_eye", "0A0820", mat=0, flat=True)
    # runes on the other sides
    for i, a in enumerate((1.75, math.pi, -1.75)):
        g.art(RUNES[i], {"X": "2BFFE0"}, a=a, z=2.7, px=0.24, piece="Detail_rune", mat=1)
    # the arms
    for a, s, big in ((1.15, 1, 1), (-1.15, -1, 1), (2.45, 1, 1), (-2.45, -1, 1), (0.3, 1, 0), (-0.4, -1, 0), (1.85, -1, 0), (-1.9, 1, 0)):
        if big:  # up along the egg, the tip rolls outwards
            line = [at(a, 0.6, 0.7), at(a, 1.5, 0.35), at(a + 0.1 * s, 2.15, 0.9), at(a + 0.25 * s, 2.1, 1.9), at(a + 0.3 * s, 2.3, 2.65), at(a + 0.25 * s, 2.72, 2.75), at(a + 0.2 * s, 2.72, 2.35)]
        else:  # flat on the ground, the tip rolls up
            line = [at(a, 0.6, 0.7), at(a, 1.4, 0.35), at(a + 0.15 * s, 2.2, 0.25), at(a + 0.35 * s, 2.72, 0.45), at(a + 0.45 * s, 2.75, 1.0), at(a + 0.4 * s, 2.35, 1.15)]
        p = curve(line, 4)
        r = np.linspace(0.42, 0.17, len(p))
        with steps(g):
            g.tube(p, r, "Detail_arm", "4B2F9E", over=False)
        for j in range(9, len(p) - 1, 5):  # suckers glow on the outside
            o = np.array([p[j][0], p[j][1], 0]) / np.hypot(p[j][0], p[j][1])
            g.fill(g.outer("Detail_arm") & g.near(p[j] + o * r[j], 0.2), "Detail_sucker", "FF5AD8", mat=1)
    # a crown of crystal, the middle one has a light in its tip
    for x, y, long in ((0, 0, 1.05), (0.62, 0.1, 1.15), (-0.62, 0.1, 1.15)):
        m = shard(g, (x, y, 4.2), (x * 1.0, y, 1), long, 0.36, "Detail_crown", "6D48D8")
        if not x and not y:
            g.fill(m & (g.z > 4.85), col="2BFFE0", mat=1)
    # rune stones that circle it: pointed above and below
    for i in range(5):
        p = at(TAU * i / 5 + 0.63, 2.5, 4.2)
        for up in (1, -1):
            g.crystal(p, (0, 0, up), 0.55, 0.3, "Orbit1_stone", "6D48D8", sides=4, tip=0.75, flat=True)
        g.fill(g.pick("Orbit1") & g.near(p, 0.6) & (np.abs(g.z - p[2]) < 0.1), col="2BFFE0", mat=1)


EGGS = {
    "Common": {"high": 5.2, "paint": bubble, "clear": 72, "tris": 5300, "light": "96E1FF", "fx": ("bubbles", "D2F5FF")},
    "Uncommon": {"high": 5.25, "tris": 6900, "paint": kelp, "light": "8CF07A", "inside": "FFF6D8", "fx": ("bubbles", "C8FFB4")},
    "Rare": {"high": 5.3, "paint": conch, "light": "78C8FF", "inside": "FFD3E2", "fx": ("bubbles", "FFBEDC")},
    "Epic": {"high": 5.3, "paint": coral, "light": "FF9AD0", "fx": ("bubbles", "FFD98A")},
    "Legendary": {"high": 5.3, "paint": clam, "cut": 0.62, "light": "FFE9A8", "inside": "FFF6E0", "fx": ("stardust", "FFF0B4"),
                  "orbit": {"Orbit1": {"axis": (0, 0, 1), "hub": (0, 0.45, 4.05), "turns": 0.08, "bob": 0.08}}},
    "Mythic": {"high": 5.25, "tris": 11600, "paint": magma, "light": "FF8A1E", "inside": "FFB03A", "fx": ("embers", "FF8C28"),
               "orbit": {"Orbit1": {"axis": Egg.axis(6, 30), "hub": (0, 0, 3.1), "turns": 0.06, "bob": 0.08}}},
    "Secret": {"high": 5.2, "paint": abyss, "light": "3CFFE6", "inside": "7A5CFF", "fx": ("stardust", "A0FFFF"),
               "orbit": {"Orbit1": {"axis": Egg.axis(4, 60), "hub": (0, 0, 4.2), "turns": -0.05, "bob": 0.08}}},
}
