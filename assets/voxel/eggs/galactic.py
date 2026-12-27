"""The Galactic Void's eggs (egg set 5). How it works: assets/voxel/EGG_GUIDE.md"""
import math

import numpy as np
from scipy import ndimage as nd

from voxegg import Egg

TAU = 2 * math.pi


def turn(a, b):
    """how far two angles are apart, with a sign"""
    return (a - b + math.pi) % TAU - math.pi


def way(a, r=1.0, z=0.0):
    """the place at angle a (0 = front), r from the axis"""
    return (math.sin(a) * r, math.cos(a) * r, z)


def disc(g, x, z, r, front=True):
    """a round spot as seen from the front (or from behind)"""
    return ((g.x - x) ** 2 + (g.z - z) ** 2 <= r * r) & ((g.y > 0) if front else (g.y < 0))


# ------------------------------------------------------------------------------------------------ Common
def slime(g):
    """Slime Egg: a violet egg that wears a melting hood of green goo. One big sleepy eye, a floppy feeler, a puddle"""
    goo, dark, light, eye = "Detail_goo", "4FBF12", "D2FF6A", "Detail_eye"
    g.egg("Shell", "7B3FC4", r=1.7, high=4.1, belly=0.4)
    g.fill(g.outer("Shell") & (g.z < 0.95), col="6A32B0")
    # the hood: fat drips of different length, round at the end
    drips = [(0.95, 1.2, 0.34), (1.9, 1.8, 0.3), (2.9, 0.95, 0.38), (3.9, 1.7, 0.32), (4.85, 1.05, 0.36)]
    low = np.full(g.shape, 2.75)
    for a, z, w in drips:
        d = np.abs(turn(g.a, a)) * 1.75
        low = np.minimum(low, np.where(d < w, z + 0.3 - np.sqrt(np.clip(w * w - d * d, 0, None)), np.where(d < w + 0.3, 2.75 - 0.5 * (1 - (d - w) / 0.3), 9)))
    big = g.egg("Detail_tmp", "FFFFFF", r=1.98, high=4.42, z=-0.05, belly=0.42, over=False)
    g.clear(g.pick("Detail_tmp") & ~(g.z > low))
    g.fill(g.pick("Detail_tmp"), goo, "86E81E")
    for a, z, w in drips:  # the drop at the end of each drip
        g.ball(way(a, 1.76, z + 0.22), (w + 0.05, w + 0.05, w + 0.12), goo, "86E81E")
    # the puddle
    edge = 2.4 + 0.48 * np.sin(3 * g.a + 0.9)
    g.form((g.r < edge) & (g.z < 0.32), goo, "6FD616", flat=True)
    g.form((g.r < edge - 0.34) & (g.z < 0.55), goo, "8FEE28", over=False, flat=True)
    # the feeler: flops over to one side with a heavy drop on it
    g.tube([(0.1, 0, 3.9), (0.25, 0, 4.6), (-0.3, 0, 4.98), (-1.1, 0, 4.85), (-1.75, 0, 4.4)], [0.75, 0.38, 0.27, 0.25, 0.3], goo, "86E81E")
    g.ball((-1.95, 0, 4.0), (0.52, 0.52, 0.6), goo, "B4F53C")
    # gleams
    for a, z, w, h in ((0.95, 3.5, 0.32, 0.2), (1.2, 3.1, 0.12, 0.12), (-2.4, 3.4, 0.3, 0.2)):
        g.fill(g.outer("goo") & (np.abs(turn(g.a, a)) * 1.7 < w) & (np.abs(g.z - z) < h), col="F2FFC4", flat=True)
    g.fill(g.outer("goo") & g.near((-1.8, 0.42, 4.25), 0.22), col="F2FFC4", flat=True)
    # the eye: half shut
    c = (0, 1.42, 2.3)
    g.ball(c, (1.08, 0.66, 1.08), goo, dark)
    g.ball((0, 1.62, 2.3), (0.92, 0.66, 0.92), eye, "FFFFFF", flat=True)
    e = g.outer("eye")
    g.fill(e & disc(g, 0, 2.18, 0.56), col="FF3FB4", flat=True)
    g.fill(e & disc(g, 0, 2.18, 0.3), col="1E0C2E", flat=True)
    g.fill(e & (np.abs(g.x - 0.27) < 0.13) & (np.abs(g.z - 2.38) < 0.11), col="FFFFFF", flat=True)
    lid = g.near((0, 1.5, 2.34), 1.06) & (g.z > 2.62) & (g.y > 1.0)
    g.form(lid, goo, "6FD616")
    # what the drips fell from: two bubbles in the goo behind
    g.ball(way(2.75, 1.35, 3.5), 0.36, goo, "B4F53C")


# ------------------------------------------------------------------------------------------------ Uncommon
def capsule(g):
    """Capsule Egg: an escape pod that has just landed on three legs; somebody looks out of the round window"""
    white, dark, pink = "E6ECF8", "4A5178", "FF2F9E"
    g.lathe([(0.75, 0.62), (1.0, 0.8), (0.8, 1.05), (1.4, 1.06), (1.6, 1.35), (1.6, 1.56)], "Shell", dark)
    g.lathe([(1.74, 1.56), (1.82, 2.2), (1.8, 2.8), (1.64, 3.4), (1.3, 3.95), (0.85, 4.35), (0.42, 4.55)], "Shell", white)
    s = g.outer("Shell")
    g.fill(s & (g.z > 3.98), col=pink)
    g.fill(s & (g.z > 1.56) & (g.z < 1.85), col=pink)
    # plates: thin dark seams, rivets
    seam = np.abs(turn(g.a * 6, math.pi)) * g.r / 6 < 0.075
    body = s & (g.z > 1.85) & (g.z < 3.98)
    g.fill(body & (seam | (np.abs(g.z - 3.42) < 0.07)), col="A9B4D2")
    g.fill(body & (np.floor(g.a / TAU * 12) % 4 == 1) & (g.z < 3.36), col="C9D2EA")
    # engine
    g.lathe([(0.55, 0.5), (0.7, 0.72)], "Detail_fire", "FFB02E", mat=0, flat=True)
    # legs: knee, foot plate, strut
    for a in (math.pi / 3, math.pi, -math.pi / 3):
        g.tube([way(a, 1.65, 1.95), way(a, 2.35, 1.5), way(a, 2.6, 0.2)], [0.24, 0.2, 0.17], "Detail_leg", "5B6390")
        g.tube([way(a, 1.2, 1.2), way(a, 2.5, 0.75)], 0.12, "Detail_leg", "8D97BE")
        g.ball(way(a, 2.35, 1.52), 0.3, "Detail_leg", pink)
        x, y, _ = way(a, 2.6)
        g.form((np.hypot(g.x - x, g.y - y) < 0.47) & (g.z < 0.26), "Detail_leg", dark)
    # the window: a thick ring, cyan light, and two curious eyes
    c = 2.72
    ring = disc(g, 0, c, 1.02) & (g.y < 2.02) & (g.y > 1.2)
    g.form(ring, "Detail_ring", "FFFFFF")
    g.clear(disc(g, 0, c, 0.76) & (g.y > 1.8))
    face = g.outer("ring") & disc(g, 0, c, 0.76)
    g.fill(face, "Detail_glass", "37E2FF", mat=1)
    g.fill(face & disc(g, 0, c - 0.45, 0.62), "Detail_pilot", "8BE84A", mat=0, flat=True)
    for sx in (-1, 1):
        g.fill(face & (((g.x - 0.27 * sx) / 0.17) ** 2 + ((g.z - c + 0.25) / 0.24) ** 2 < 1), "Detail_pilot", "14202E", mat=0, flat=True)
        g.fill(face & (np.abs(g.x - 0.27 * sx - 0.06) < 0.06) & (np.abs(g.z - c + 0.16) < 0.07), "Detail_pilot", "FFFFFF", mat=0, flat=True)
    for i in range(8):
        a = i * TAU / 8 + 0.39
        g.fill(g.outer("ring") & disc(g, 0.9 * math.cos(a), c + 0.9 * math.sin(a), 0.1), col="7F89B0", flat=True)
    # the hatch behind, with a wheel; side lamps
    h = disc(g, 0, 2.55, 9, False) & (np.abs(g.x) < 0.72) & (g.z > 1.98) & (g.z < 3.3)
    g.form(h & (g.r > 1.5) & (g.r < 2.0), "Detail_hatch", "8D97BE")
    h2 = g.outer("hatch") & (np.abs(g.x) < 0.52) & (g.z > 2.16) & (g.z < 3.12) & (g.y < 0)
    g.fill(h2, col=dark)
    w = np.hypot(g.x, g.z - 2.64)
    g.fill(h2 & (((w < 0.38) & (w > 0.24)) | ((w < 0.24) & ((np.abs(g.x) < 0.06) | (np.abs(g.z - 2.64) < 0.06)))), col="FFC23A", flat=True)
    # the beacon
    g.tube([(0, 0, 4.4), (0, 0, 4.95)], 0.13, "Detail_mast", "8D97BE")
    g.ball((0, 0, 5.0), 0.27, "Detail_lamp", "37E2FF", mat=1)
    g.tube([(0.62, -0.2, 4.2), (1.0, -0.3, 4.95)], 0.07, "Detail_mast", "8D97BE")


# ------------------------------------------------------------------------------------------------ Rare
def saucer(g):
    """Saucer Egg: a flying saucer hangs on its own light beam and pulls a little fish up. The pilot sits in an egg of glass"""
    g.egg("Shell_dome", "9CF0FF", r=1.62, high=3.3, z=1.65, belly=0.36, mat=2, flat=True)
    g.hollow(1.6)
    hull = [(1.0, 1.3), (1.0, 1.42), (1.9, 1.5), (1.9, 1.62), (2.6, 1.78), (2.98, 2.02), (2.98, 2.42), (2.6, 2.62), (1.95, 2.82), (1.78, 3.0)]
    m = g.lathe(hull, "Shell_hull", "8E97C6")
    g.clear(m & (g.r < 1.5) & (g.z > 2.45))
    s = g.outer("hull")
    g.fill(m, flat=True)
    g.fill(s & (g.z > 2.42), col="C4CCEC")
    g.fill(s & (g.z > 2.05) & (g.z < 2.42), col="59608E")
    g.fill(s & (g.z < 2.05), col="6F78AA")
    ray = np.abs(turn(g.a * 6, math.pi)) * g.r / 6 < 0.07
    g.fill(s & ray & (g.z > 2.42) & (g.r > 2.0) & (g.r < 2.85), col="8E97C6")
    g.fill(s & (g.r < 2.0) & (g.z > 2.6), "Detail_collar", "FF3FA8")
    # lamps all round the rim
    for i in range(12):
        a = i * TAU / 12
        t = np.abs(turn(g.a, a)) * g.r
        g.form((t < 0.24) & (g.r > 2.6) & (g.r < 3.0) & (g.z > 2.09) & (g.z < 2.4), "Detail_lamp", "B4FF2E" if i % 2 else "FF4FC0", mat=1)
    # the beam
    b = np.maximum(np.maximum(np.abs(g.x), np.abs(g.y)), (np.abs(g.x) + np.abs(g.y)) * 0.707)
    edge = 1.62 - 0.27 * np.floor(g.z / 0.48)
    g.form((b < edge) & (b > edge - 0.2) & (g.z > 0.2) & (g.z < 1.36), "Detail_beam", "C8FF6A", over=False, mat=2, flat=True)
    g.form((b < 1.9) & (g.z < 0.12), "Shell_floor", "C6FF3A", flat=True)
    fish(g, (0, 0, 0.78))
    # the pilot: a baby with big eyes, waving
    p = "Body_pilot"
    g.ball((0, 0, 3.52), (0.82, 0.68, 0.66), p, "7EE03A", flat=True)
    g.ball((0, 0, 2.75), (0.5, 0.42, 0.5), p, "5FBE28", flat=True)
    for sx in (-1, 1):
        g.fill(g.pick(p) & (((g.x - 0.38 * sx) / 0.27) ** 2 + ((g.z - 3.5) / 0.33) ** 2 < 1) & (g.y > 0.1), col="1A1230", flat=True)
        g.fill(g.pick(p) & (np.abs(g.x - 0.38 * sx - 0.1) < 0.09) & (np.abs(g.z - 3.65) < 0.09) & (g.y > 0.1), col="FFFFFF", flat=True)
        g.tube([(0.25 * sx, 0, 4.05), (0.42 * sx, 0, 4.4)], 0.09, p, "7EE03A", over=False, flat=(1, 1, 1))
    # gleam and the little aerial
    for a in (0.0, math.pi):
        d = np.abs(turn(g.a, a + 1.25))
        g.fill(g.outer("dome") & (d < 0.09) & (g.z > 3.4) & (g.z < 4.1), "Detail_gleam", "FFFFFF", mat=0)
    g.form((g.r < 0.5) & (g.z > 4.75) & (g.z < 5.02), "Detail_aerial", "FF3FA8")
    g.ball((0, 0, 5.12), 0.2, "Detail_aerial", "FF3FA8")


def fish(g, c, s=1.0):
    x, y, z = c
    b = "Detail_fish"
    g.ball(c, (0.55, 0.26, 0.36), b, "FF5FC4", flat=True)
    for k in (-1, 1):
        g.tube([(x - 0.45, y, z), (x - 0.85, y, z + 0.28 * k)], [0.1, 0.18], b, "7A3FE0", over=False)
        g.fill(g.pick(b) & (g.y * k > 0.05) & (np.abs(g.x - x - 0.3) < 0.11) & (np.abs(g.z - z - 0.08) < 0.11), col="1A1230", flat=True)
    g.fill(g.pick(b) & (g.z > z + 0.2), col="7A3FE0", flat=True)


# ------------------------------------------------------------------------------------------------ Epic
def planet(g):
    """Planet Egg: a tiny living planet asleep on a cloud: a snowy mountain, palms, a whale diving into its sea, and a moon"""
    g.egg("Shell", "2F8FF0", r=2.02, high=4.15, z=0.42, belly=0.48, tip=0.9)
    s = g.outer("Shell")
    p = np.stack([g.x / 2.02, g.y / 2.02, (g.z - 2.45) / 2.07], -1)
    p /= np.linalg.norm(p, axis=-1)[..., None] + 1e-9
    wob = 0.07 * np.sin(5 * g.a + 3 * g.z)

    def spot(a, up, size):
        c, q = math.radians(up), a
        v = np.array([math.sin(q) * math.cos(c), math.cos(q) * math.cos(c), math.sin(c)])
        return np.arccos(np.clip(p @ v, -1, 1)) + wob < size

    land = spot(0.5, 78, 0.62) | spot(1.55, 10, 0.5) | spot(1.9, -22, 0.42) | spot(-1.0, 38, 0.4) | spot(-2.5, 5, 0.6) | spot(2.9, 45, 0.36)
    g.fill(s & nd.binary_dilation(land & s, iterations=2), col="6CC6FF")
    g.fill(s, flat=False)
    beach = g.grow(s & land, 1, "Shell_land", "FFE08A")
    deep = nd.distance_transform_edt(land)
    g.fill(beach & (deep > 1.6), "Shell_land", "57C84D")
    # the mountain on top, with snow
    c = (0.35, -0.1)
    d = np.hypot(g.x - c[0], g.y - c[1])
    k = np.arctan2(g.x - c[0], g.y - c[1])
    peak = (1 - d / (1.0 + 0.1 * np.sin(4 * k))) * 1.45 + 4.1
    hill = g.form((g.z < peak) & (g.z > 3.9) & (g.z < 5.3), "Detail_hill", "8A6FB0", over=False)
    g.fill(hill & (g.z > 4.72 + 0.12 * np.sin(5 * k)), col="FFFFFF")
    # palms
    for a, z, b in ((1.75, 3.65, 0.3), (-2.45, 3.45, -0.2)):
        x0, x1, x2 = way(a, 1.7, z), way(a, 2.2, z + 0.5), way(a + b * 0.3, 2.3, z + 1.05)
        g.tube([x0, x1, x2], [0.17, 0.13, 0.12], "Detail_palm", "9A5B2E")
        for i in range(5):
            q = i * TAU / 5 + a
            e = (x2[0] + 0.62 * math.sin(q), x2[1] + 0.62 * math.cos(q), x2[2] - 0.12)
            m = (x2[0] + 0.35 * math.sin(q), x2[1] + 0.35 * math.cos(q), x2[2] + 0.18)
            g.tube([x2, m, e], [0.13, 0.15, 0.09], "Detail_palm", "2FA84A" if i % 2 else "49CC5C")
    # the whale: only its tail is out of the water
    a = -1.2
    root, top = np.array(way(a, 1.5, 3.35)), np.array((-2.02, 0.7, 4.5))
    g.tube([root, (root + top) / 2 + np.array([-0.12, 0, 0]), top], [0.46, 0.33, 0.2], "Detail_whale", "3A52A4")
    for q in (-1, 1):  # the flukes show their flat side to the front
        g.tube([top, top + np.array([0.42 * q, 0, 0.36]), top + np.array([0.82 * q, 0, 0.42])], [0.2, 0.27, 0.13], "Detail_whale", "3A52A4")
    foam = s & (np.linalg.norm(np.stack([g.x, g.y, g.z], -1) - np.array(way(a, 1.75, 3.3)), axis=-1) < 0.62)
    g.fill(foam & (g.id > 0) & g.pick("Shell"), "Detail_foam", "FFFFFF")
    # the sleeping face
    g.art(["K...K...K...K", "KKKKK...KKKKK", ".KKK.....KKK."], {"K": "14264F"}, z=2.62, px=0.125, flat=True)
    g.art(["K...K", ".KKK."], {"K": "14264F"}, z=2.05, px=0.125, flat=True)
    for sx in (-1, 1):
        g.fill(g.outer("Shell") & (((g.x - 1.12 * sx) / 0.24) ** 2 + ((g.z - 2.18) / 0.16) ** 2 < 1) & (g.y > 0), "Detail_cheek", "FF8FB8", flat=True)
    # the bed of cloud
    edge = 1.95 + 0.65 * np.abs(np.sin(3 * (g.a + 0.45))) ** 0.6
    g.form((g.r < edge) & (g.z < 0.62), "Detail_cloud", "FFFFFF", over=False, flat=True)
    g.form((g.r < edge - 0.3) & (g.z < 0.98), "Detail_cloud", "FFFFFF", over=False, flat=True)
    g.fill(g.pick("cloud") & (g.z < 0.24), col="C9DEFF")
    # two small clouds in its sky
    for a, z, w in ((2.55, 2.7, 0.62), (-0.95, 1.75, 0.5)):
        t = np.abs(turn(g.a, a)) * 2.05
        m = (g.r < 2.42) & (g.r > 1.7) & (((t < w) & (np.abs(g.z - z) < 0.14)) | ((t < w * 0.55) & (np.abs(g.z - z - 0.2) < 0.16)))
        g.form(m, "Detail_cloud", "FFFFFF", over=False, flat=True)
    # the moon
    n = Egg.axis(16, 60)
    u = np.cross(n, [0, 0, 1.0])
    u /= np.linalg.norm(u)
    at = np.array([0, 0, 2.45]) + 2.62 * (0.8 * u + 0.6 * np.cross(n, u))
    g.ball(at, 0.4, "Orbit1_moon", "FFF0B4", mat=1, flat=True)
    for q in ((0.2, 0.3, 0.18), (-0.22, 0.3, -0.16), (0.2, -0.32, 0.1), (-0.3, -0.2, -0.15)):
        g.fill(g.pick("moon") & g.near(at + np.array(q), 0.13), col="D9B65E", mat=0)


# ------------------------------------------------------------------------------------------------ Legendary
def alien(g):
    """Alien Egg: a plant from another sea: it stands on curling tentacles and opens a big sea-flower round a glowing seed"""
    skin, pink = "6231C0", "FF4FB8"
    g.lathe([(0.7, 0.75), (1.35, 1.05), (1.72, 1.55), (1.8, 2.05), (1.66, 2.6), (1.32, 3.1), (1.0, 3.45), (0.95, 3.75), (1.15, 3.95)], "Shell", skin)
    s = g.outer("Shell")
    # glowing spots in rows, bigger at the belly
    for row, (z, r) in enumerate(((1.45, 0.17), (2.05, 0.25), (2.7, 0.18))):
        for i in range(8):
            a = (i + 0.5 * (row % 2)) * TAU / 8
            q = (turn(g.a, a) * g.r) ** 2 + (g.z - z) ** 2
            g.fill(s & (q < (r + 0.12) ** 2), col="8A55EA")
            g.fill(s & (q < r * r), "Shell_spot", "2FF5E0", mat=1)
    # six tentacles, tips curled up
    for i in range(6):
        a = i * TAU / 6 + math.pi / 6
        w = 0.25 * (-1) ** i
        pts = [way(a, 1.15, 1.35), way(a, 1.8, 1.25), way(a + w * 0.3, 2.2, 0.6), way(a + w * 0.7, 2.55, 0.24), way(a + w, 2.8, 0.42), way(a + w * 0.95, 2.72, 0.85)]
        g.tube(pts, [0.42, 0.38, 0.32, 0.25, 0.19, 0.15], "Detail_leg", "9A62F2", flat=True)
        g.ball(way(a + w * 0.95, 2.7, 0.92), 0.21, "Detail_leg", "2FF5E0", mat=1)
    # the flower: six wide petals that bend out and down again
    for i in range(6):
        a = i * TAU / 6
        t = turn(g.a, a) * g.r
        half = np.interp(g.r, [0.7, 1.3, 2.1, 2.6, 2.95], [0.42, 0.72, 0.78, 0.5, 0.0])
        z = np.interp(g.r, [0.7, 1.2, 1.8, 2.4, 2.95], [3.75, 4.25, 4.62, 4.7, 4.42])
        z = np.round(z / (2 * g.h)) * 2 * g.h
        petal = (np.abs(t) < half) & (np.abs(g.z - z) < 0.16) & (g.r > 0.7)
        g.form(petal, "Detail_petal", pink if i % 2 == 0 else "E22F9C", over=False, flat=True)
        g.fill(g.pick("petal") & petal & (np.abs(t) < 0.13) & (g.r < 2.4) & (g.z > z), col="FFC1E6")
        g.fill(g.pick("petal") & petal & (g.r > 2.55), col="FFC1E6")
    # the seed in the middle
    g.form((g.r < 0.95) & (g.z > 3.9) & (g.z < 4.2), "Detail_heart", "8E1F86", over=False)
    g.ball((0, 0, 4.6), 0.68, "Detail_seed", "9CFF1E", mat=1)
    for x, y in ((0.42, 0.42), (-0.42, -0.42)):
        g.fill(g.pick("seed") & g.near((x, y, 4.94), 0.2), "Detail_gleam", "FFFFFF", mat=0, flat=True)


# ------------------------------------------------------------------------------------------------ Mythic
def galaxy(g):
    """Galaxy Egg: the night-sky egg has come apart in two halves, and a whole spiral galaxy turns in the gap"""
    n, mid = Egg.axis(*TILT), MID
    q = np.stack([g.x, g.y, g.z - mid], -1)
    up = q @ n
    flat = q - up[..., None] * n
    e1 = np.cross(n, [1.0, 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    u, v = flat @ e1, flat @ e2
    r, a = np.hypot(u, v), np.arctan2(v, u)
    g.egg("Shell", "21165E", r=1.58, high=5.3, belly=0.46, tip=1.05)
    s = g.outer("Shell")
    cloud = np.sin(2 * g.a + 1.7 * g.z)
    g.fill(s & (cloud > 0.72), col="5A2FB8")
    # stars: small ones and a few big ones with four points
    for i, (p, d) in enumerate(g.points(26, 7, 0.03, 0.97)):
        g.fill(s & g.near(p, g.h * (1.05 if i % 4 == 0 else 0.6)), col="FFF3C0" if i % 3 else "9FE8FF", flat=True)
    # the break: big jagged teeth
    jag = 0.2 * (4 * np.abs((g.a / TAU * 7) % 1 - 0.5) - 1) * (g.r > 1.1)
    g.clear((np.abs(up + jag) < 0.6) & (g.id > 0))
    g.fill(g.pick("Shell") & (np.abs(up + jag) < 0.6 + 1.6 * g.h), "Detail_rim", "F06BFF", flat=True)
    # the heart of the galaxy, still
    g.form((r / 0.95) ** 2 + (up / 0.66) ** 2 < 1, "Detail_core", "FFF2B0", mat=1)
    # two broad arms that end in a tip, pink inside and blue outside
    for k in range(2):
        off = turn(a, WIND * np.log(np.maximum(r, 0.3) / 0.6) + k * math.pi) * r / math.hypot(1, WIND)
        half = np.interp(r, [0.8, 1.6, 2.5, 3.04], [0.24, 0.33, 0.33, 0.12])
        arm = (np.abs(off) < half) & (r > 0.9) & (r < 3.04) & (np.abs(up) < np.interp(r, [0.9, 2.2, 3], [0.24, 0.22, 0.18]))
        g.form(arm, "Orbit1_arm", "FF4FC8", over=False, mat=1)
        g.fill(g.pick("arm") & arm & (r > 2.15), col="35D0FF")
        g.fill(g.pick("arm") & arm & (off < -half * 0.35), col="7A35F0", mat=0, flat=True)
    # suns riding on the arms
    for t, rr in enumerate((1.9, 2.3, 2.72)):
        for k in range(2):
            aa = WIND * math.log(rr / 0.6) + k * math.pi
            p = np.array([0, 0, mid]) + rr * (math.cos(aa) * e1 + math.sin(aa) * e2) + n * 0.15
            g.ball(p, 0.22 - 0.02 * t, "Orbit1_sun", "FFF2B0", mat=1)


TILT, MID, WIND = (20, 25), 2.72, 4.2


# ------------------------------------------------------------------------------------------------ Secret
def universe(g):
    """Universe Egg: a clockwork of the universe: a sun burns behind the windows of a midnight egg, on a golden stand;
    planets ride round it on two crossed hoops of light"""
    gold, deep = "FFC433", "18226E"
    mid = 2.72
    g.egg("Shell", deep, r=1.62, high=3.95, z=0.78, belly=0.46)
    s = g.outer("Shell")
    g.fill(s & (np.abs(turn(g.a * 4, math.pi)) < 0.5), col="3D3FC0")
    for i, (p, d) in enumerate(g.points(24, 3, 0.08, 0.92)):
        g.fill(s & g.near(p, g.h * 0.6), col="FFFFFF" if i % 2 else "8FF0FF", flat=True)
    # four round windows with golden frames
    for k in range(4):
        t = turn(g.a, k * math.pi / 2)
        x = np.sin(t) * g.r
        near = np.abs(t) < 0.78
        o = np.hypot(x / 0.92, g.z - mid)
        g.grow(s & near & (o < 1.12) & (o > 0.9), 1, "Detail_gold", gold)
        w = g.pick("Shell") & near & (o <= 0.92)
        g.fill(w, "Shell_glass", "BFEFFF", mat=2, flat=True)
    # a plain room inside, open to the windows
    X, Y, Z = np.abs(g.x), np.abs(g.y), np.abs(g.z - mid)
    room = (X < 1.0) & (Y < 1.0) & (Z < 1.05) | (np.minimum(X, Y) < 0.8) & (Z < 0.8)
    g.clear(room & (g.mat == 0) & ~g.outer("."))
    g.clear(room & (g.mat == 2) & ~g.outer("."))
    # the sun inside
    g.ball((0, 0, mid), 0.74, "Body_sun", "FFD84A", mat=1)
    for d in ((1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (0, 0, 1), (0, 0, -1)):
        d = np.array(d, float) / np.linalg.norm(d)
        g.crystal(np.array([0, 0, mid]) + d * 0.6, d, 0.5, 0.3, "Body_ray", "FF8A1E", sides=4, tip=0.9, mat=0)
    # the stand
    g.lathe([(1.25, 0), (1.25, 0.2), (0.95, 0.21), (0.95, 0.38), (0.5, 0.4), (0.42, 0.62), (0.7, 0.8), (1.05, 1.05)], "Detail_gold", gold, over=False)
    g.fill(g.pick("gold") & (g.z > 0.2) & (g.z < 0.38), col="C9831A")
    # the star on top
    g.form((g.r < 0.42) & (g.z > 4.55) & (g.z < 4.8), "Detail_gold", gold, over=False)
    star = (np.maximum(np.abs(g.x), np.abs(g.y)) + np.abs(g.z - 4.93) * 1.0 < 0.36)
    g.form(star, "Detail_star", "FFF6C8", mat=1)
    # the hoops
    hoops = (("Orbit1", 48, 35, "2FE0FF"), ("Orbit2", 48, 215, "FF4FD0"))
    for name, tilt, to, col in hoops:
        g.ring(2.52, name + "_hoop", col, z=mid, wide=0.17, thick=0.17, tilt=tilt, turn=to, mat=1)
    worlds = {
        "Orbit1": ((0.3, 0.5, "earth"), (2.4, 0.36, "red"), (4.4, 0.42, "band")),
        "Orbit2": ((1.2, 0.44, "ringed"), (3.4, 0.4, "ice"), (5.2, 0.34, "lime")),
    }
    for name, tilt, to, _ in hoops:
        n = Egg.axis(tilt, to)
        e1 = np.cross(n, [0, 0, 1.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        for a, r, kind in worlds[name]:
            p = np.array([0, 0, mid]) + 2.52 * (math.cos(a) * e1 + math.sin(a) * e2)
            world(g, name, p, r, kind)


def world(g, name, p, r, kind):
    x, y, z = g.x - p[0], g.y - p[1], g.z - p[2]
    b = f"{name}_{kind}"
    cols = {"earth": "2F7BFF", "red": "FF5A3C", "band": "FFB45A", "ringed": "B77CFF", "ice": "CFF4FF", "lime": "7BE03A"}
    m = g.ball(p, r, b, cols[kind], mat=0)
    if kind == "earth":
        g.fill(m & (np.sin(6 * x + 2) + np.sin(7 * z + 4 * y) > 0.45), col="4FD05A")
        g.fill(m & (np.abs(z) > r * 0.75), col="FFFFFF")
    elif kind == "band":
        g.fill(m & (np.abs(z) < 0.09), col="D9632A")
    elif kind == "ringed":
        g.form((np.hypot(x, y) < r + 0.14) & (np.abs(z) < g.h * 0.55), b, "FFE08A", mat=0)


EGGS = {
    "Common": {"paint": slime, "high": 5.25, "light": "AAFF46", "fx": ("drips", "8CFF46"), "inside": "C9A2F5"},
    "Uncommon": {"paint": capsule, "high": 5.25, "light": "5AE6FF", "fx": ("smoke", "DCE6F5"), "inside": "FFE2B8"},
    "Rare": {"paint": saucer, "high": 5.3, "light": "B4FF4B", "clear": 70, "fx": ("stardust", "FF78DC"), "inside": "D8F6FF"},
    "Epic": {
        "paint": planet, "tones": {"grain": 0, "light": 0.8, "edge": 0.6}, "high": 5.3, "light": "78C8FF", "fx": ("snow", "E6F5FF"), "inside": "FFC46A",
        "orbit": {"Orbit1": {"axis": Egg.axis(16, 60), "hub": (0, 0, 2.45), "turns": 0.08}},
    },
    "Legendary": {"paint": alien, "high": 5.2, "light": "50FFE6", "fx": ("stardust", "FF78DC"), "inside": "E59BF5"},
    "Mythic": {
        "paint": galaxy, "high": 5.3, "light": "BE6EFF", "fx": ("stardust", "FFAAF0"), "inside": "C08CFF", "cut": 0.6,
        "orbit": {"Orbit1": {"axis": Egg.axis(*TILT), "hub": (0, 0, 2.72), "turns": -0.07}},
    },
    "Secret": {
        "paint": universe, "high": 5.35, "light": "FFE182", "clear": 80, "fx": ("stardust", "FFE178"), "inside": "8C7CF0",
        "orbit": {
            "Orbit1": {"axis": Egg.axis(48, 35), "hub": (0, 0, 2.72), "turns": 0.07},
            "Orbit2": {"axis": Egg.axis(48, 215), "hub": (0, 0, 2.72), "turns": -0.05},
        },
    },
}
