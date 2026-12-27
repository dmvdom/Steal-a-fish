"""Prizes and scenery of the mini-game shows. How it works: voxmini.py"""
import math

import numpy as np

PI = math.pi
GOLD, GOLD2, GOLD3, PALE = "FFC52E", "EE9C18", "C9760F", "FFE988"


def boostring(g):
    """Boost Ring: swim or run through it. Opening 9.5 studs, the golden fins point where it shoots you (the front)"""
    a = np.arctan2(g.x, g.z)
    m = g.torus((0, 0, 0), 1, 5.75, 1.0, "Body", "1F6FE0", squash=1.25)
    band = np.floor((a + PI) / (PI / 8) + 0.5) % 2 == 0
    g.fill(m & band, col="F4FBFF")
    r = np.hypot(g.x, g.z)
    g.form((r > 4.75) & (r < 5.3) & (np.abs(g.y) < 0.62), "Body", "49F3FF", mat=1)
    for i in range(4):
        t = i * PI / 2 + PI / 4
        s, c = math.sin(t), math.cos(t)
        # a swept golden fin with a pearl
        u, v = g.x * s + g.z * c, np.abs(-g.x * c + g.z * s)
        g.form((u > 6.0) & (u < 9.0) & (v < 0.42) & (g.y < 2.6 - (u - 6) * 1.0) & (g.y > -2.4 - (u - 6) * 0.35), "Body_fin", GOLD, over=False)
        g.form((u > 5.2) & (u < 7.2) & (v < 1.1) & (np.abs(g.y) < 1.5), "Body_clasp", GOLD2)
        g.ball((6.5 * s, 1.55, 6.5 * c), 0.6, "Body_pearl", "FFFDF6")
        g.ball((6.5 * s, -1.55, 6.5 * c), 0.6, "Body_pearl", "FFFDF6")
    g.fill(g.pick("fin") & (r > 8.2), col=PALE)
    # arrows on the blue parts
    for i in range(8):
        t = i * PI / 4
        s, c = math.sin(t), math.cos(t)
        v = np.abs(-g.x * c + g.z * s)
        u = g.x * s + g.z * c
        g.fill(g.outer("^Body$") & (g.mat == 0) & (u > 5) & (v < 1.0) & (np.abs(g.y - 0.5 + v * 0.9) < 0.42), col="FFE14A", flat=True)


FONT = {"F": ["XXXX", "X...", "XXX.", "X...", "X..."], "I": ["XXX", ".X.", ".X.", ".X.", "XXX"], "N": ["X..X", "XX.X", "XXXX", "X.XX", "X..X"], "S": [".XXX", "X...", ".XX.", "...X", "XXX."], "H": ["X..X", "X..X", "XXXX", "X..X", "X..X"]}


def arch(g):
    """Finish Arch: 30 studs wide inside, FINISH on both sides, two little lighthouses for posts"""
    B = "Body"
    ax = np.abs(g.x)
    rr = np.hypot(ax - 17.4, g.y)
    # the posts: red and white like the lighthouse behind it
    post = g.form((rr < 2.35 - 0.012 * g.z) & (g.z < 25), B, "F7FAFC")
    g.fill(post & (np.floor((g.z - 1.5) / 3.6) % 2 == 0), col="E9413A")
    g.form((rr < 3.0) & (g.z < 1.6), B + "_foot", "5A7A94")
    g.form((rr < 2.8) & (g.z > 24.5) & (g.z < 25.6), B + "_foot", "3B5870")
    lamp = g.form((rr < 1.5) & (g.z >= 25.5) & (g.z < 28.6), B + "_lamp", "FFE869", mat=1)
    g.fill(lamp & (np.minimum(np.abs(ax - 17.4), np.abs(g.y)) < 0.3), B + "_foot", "3B5870", mat=0)
    g.form((rr < 2.6 - (g.z - 28.5) * 0.85) & (g.z >= 28.5) & (g.z < 31.4), B + "_roof", "E9413A")
    for sx in (1, -1):
        g.ball((sx * 17.4, 0, 31.7), 0.62, B + "_ball", GOLD)
    # the board, a bit bent up in the middle
    up = 1.6 * np.cos(np.clip(g.x / 15.5, -1, 1) * PI / 2)
    up = np.round(up / 0.5) * 0.5
    z = g.z - up
    g.form((ax < 16) & (np.abs(g.y) < 0.85) & (z > 17.2) & (z < 24.6), B + "_frame", GOLD, over=False)
    g.form((ax < 15.6) & (np.abs(g.y) < 1.4) & (z > 18.0) & (z < 23.8), B + "_board", "17408C", over=False, flat=True)
    # checks under it, like a flag
    ch = g.form((ax < 15.3) & (np.abs(g.y) < 0.6) & (z > 14.8 + 0.9 * np.abs((g.x / 3.0) % 2 - 1)) & (z <= 17.2), B + "_check", "FFFFFF", over=False, flat=True)
    g.fill(ch & ((np.floor(g.x / 1.5 + 100) + np.floor(z / 1.2)) % 2 == 0), col="1B1E2B", flat=True)
    word = [".".join(FONT[c][r] for c in "FINISH") for r in range(5)]
    w = len(word[0])
    t = np.array([[c == "X" for c in r] for r in word])
    for s in (1, -1):
        i = np.floor(-s * g.x / 1.0 + w / 2).astype(int)
        j = np.floor((20.9 + 2.5 - z) / 1.0).astype(int)
        ok = (i >= 0) & (i < w) & (j >= 0) & (j < 5)
        on = ok & t[np.clip(j, 0, 4), np.clip(i, 0, w - 1)]
        g.form(on & (g.y * s > 0.6) & (g.y * s < 1.9), B + "_word", "FFF3A8", flat=True)
    # a golden scallop with a star on top
    cz = 24.9
    a = np.arctan2(g.x, g.z - cz)
    r = np.hypot(g.x, g.z - cz)
    rib = np.abs(np.cos(a * 4.5))
    m = g.form((r < 6.6 * (0.9 + 0.1 * rib)) & (g.z > cz) & (np.abs(g.y) < 1.3 - 0.12 * r), B + "_shell", GOLD, over=False)
    g.fill(m & (rib < 0.42) & (r > 1.5), col=GOLD2)
    g.fill(m & (r > 5.4), col=PALE)
    st = np.hypot(g.x, g.z - 27.7) < 1.75 + 0.75 * np.cos(5 * np.arctan2(g.x, g.z - 27.7))
    g.form(st & (np.abs(g.y) < 1.75), B + "_star", "FF4F8B", flat=True)
    # coral and kelp round the feet
    for sx in (1, -1):
        for k, (dx, y, h, c) in enumerate(((2.6, 1.6, 4.6, "FF7A5C"), (3.0, -1.2, 3.4, "FFB03A"), (-1.6, 2.6, 3.0, "D45CE0"), (0.6, -2.9, 4.0, "FF5F9A"))):
            x = sx * (17.4 + dx)
            g.tube([(x, y, 0), (x + sx * 0.3, y, h * 0.55), (x + sx * 0.9, y * 1.1, h)], [0.85, 0.65, 0.5], B + "_coral", c, over=False)
            g.tube([(x, y, h * 0.4), (x - sx * 0.8, y * 1.2, h * 0.85)], [0.55, 0.45], B + "_coral", c, over=False)
        t_ = g.z * 0.55
        g.form((np.hypot(ax - 17.4 - 2.75 * np.cos(t_), g.y - 2.75 * np.sin(t_)) < 0.62) & (g.z < 15) & (g.x * sx > 0), B + "_kelp", "43B75A", over=False)
    g.clear(g.z < 0)


def cup(g):
    """Champion Cup: a golden shell cup with two seahorses for handles and a pearl on a splash of water"""
    B = "Body"
    # the foot: blue marble with a golden plate
    g.form((np.maximum(np.abs(g.x), np.abs(g.y)) < 1.75) & (np.abs(g.x) + np.abs(g.y) < 2.75) & (g.z > 0) & (g.z < 0.45), B + "_foot", "17346E")
    g.form((np.maximum(np.abs(g.x), np.abs(g.y)) < 1.5) & (np.abs(g.x) + np.abs(g.y) < 2.4) & (g.z > 0.4) & (g.z < 1.25), B + "_foot", "24509C")
    g.fill(g.pick("foot") & (np.abs((g.x + g.y * 0.6 + g.z * 1.3) % 1.4) < 0.16), col="6FA0E0")
    for s in (1, -1):
        g.box((-0.85, 1.4 * s, 0.55), (0.85, 1.66 * s, 1.15), B + "_plate", GOLD, flat=True)
        g.flatart(["..X..", ".XX..", "..X..", "..X..", ".XXX."], {"X": "7A3E08"}, (0, 0.85), 0.115, s)
    g.lathe([(1.3, 1.2), (1.25, 1.45), (0.75, 1.7), (0.42, 2.0), (0.36, 2.25), (0.75, 2.45), (0.78, 2.65), (0.42, 2.85), (0.6, 3.05)], B, GOLD)
    # the bowl, with flutes like a scallop
    rib = np.abs(np.cos(8 * g.a))
    prof = np.array([(0.55, 2.95), (1.15, 3.2), (1.65, 3.65), (1.92, 4.2), (2.0, 4.8), (2.08, 5.4), (2.3, 5.85)])
    rad = np.interp(g.z, prof[:, 1], prof[:, 0], left=-1, right=-1) * (0.95 + 0.06 * rib * (g.z < 5.3))
    bowl = g.form(g.r < rad, B, GOLD)
    g.fill(bowl & (rib < 0.35) & (g.z < 5.3), col=GOLD2)
    g.form((g.r < 2.5) & (g.z > 5.65) & (g.z < 6.0), B + "_rim", PALE)
    g.clear((g.r < np.where(g.z < 5.6, 1.62, 1.95)) & (g.z > 4.9) & (g.z < 6.2))
    g.fill(g.pick("^Body") & (np.abs(g.z - 5.35) < 0.13) & (g.r > 1.7), col=GOLD3, flat=True)
    for i in range(12):
        a = (i + 0.5) * PI / 6
        g.ball((2.42 * math.sin(a), 2.42 * math.cos(a), 5.82), 0.2, B + "_pearl", "FFFDF6" if i % 2 else "FF5F9A", flat=True)
    # an emblem on both sides: a star gem in a ring
    for s in (1, -1):
        q = np.hypot(g.x, g.z - 4.35)
        t = np.arctan2(g.x, g.z - 4.35)
        g.form((q < 0.98) & (g.y * s > 1.5) & (g.y * s < 2.16), B + "_seal", PALE)
        g.form((q < 0.76) & (g.y * s > 1.5) & (g.y * s < 2.2), B + "_seal", "C2204E", flat=True)
        g.form((q < 0.44 + 0.2 * np.cos(5 * t)) & (g.y * s > 1.5) & (g.y * s < 2.4), B + "_seal", "FFF3A8", flat=True)
    # the seahorses: belly out, tail curled to the stem, nose to the rim
    for sx in (1, -1):
        g.tube([(sx * 1.05, 0, 2.75), (sx * 1.35, 0, 2.45), (sx * 1.75, 0, 2.55), (sx * 1.8, 0, 2.95), (sx * 2.3, 0, 3.35), (sx * 3.0, 0, 3.95), (sx * 3.35, 0, 4.7), (sx * 3.05, 0, 5.45), (sx * 2.95, 0, 5.95)],
               [0.17, 0.19, 0.22, 0.25, 0.3, 0.42, 0.48, 0.38, 0.33], "Horses", GOLD2, over=False)
        g.ball((sx * 2.95, 0, 6.35), (0.5, 0.4, 0.45), "Horses", GOLD, over=True)
        g.tube([(sx * 2.7, 0, 6.3), (sx * 2.0, 0, 6.12)], [0.24, 0.2], "Horses", GOLD)
        for x, z, l in ((3.35, 6.7, 0.5), (3.65, 5.9, 0.45), (3.85, 5.1, 0.5), (3.85, 4.3, 0.45), (3.3, 3.55, 0.4), (3.0, 6.75, 0.55)):
            g.tube([(sx * (x - 0.35), 0, z - 0.15), (sx * x, 0, z + l * 0.3)], [0.24, 0.12], "Horses_mane", PALE, over=False)
        for s in (1, -1):
            g.fill(g.outer("^Horses$") & (np.abs(g.x - sx * 2.9) < 0.18) & (np.abs(g.z - 6.45) < 0.18) & (g.y * s > 0.1), col="1B1430", flat=True)
        f = g.pick("^Horses$") & (g.z < 5.6) & (g.z > 3)
        g.fill(f & (np.floor((g.z + 0.3 * np.abs(g.x)) / 0.17) % 3 == 0), col=GOLD3)
    # the water in it, a splash, and the pearl
    g.form((g.r < 1.64) & (g.z > 4.85) & (g.z < 5.25), B + "_water", "42D9FF", mat=1, over=False)
    for i in range(6):
        a = i * PI / 3 + 0.3
        g.tube([(1.0 * math.sin(a), 1.0 * math.cos(a), 5.2), (1.25 * math.sin(a), 1.25 * math.cos(a), 6.1), (1.62 * math.sin(a), 1.62 * math.cos(a), 6.6 + 0.35 * (i % 2))], [0.34, 0.24, 0.16], B + "_splash", "E9FBFF", over=False, flat=True)
    g.tube([(0, 0, 5.2), (0, 0, 6.2)], [0.9, 0.55], B + "_splash", "9DEBFF", over=False)
    g.ball((0, 0, 6.95), 0.95, "Pearl", "FFF4FA")
    p = g.pick("^Pearl")
    g.fill(p & (g.z < 6.75), col="FFD6EA")
    g.fill(p & (g.z < 6.4), col="D9CCFF")
    for s in (1, -1):
        g.fill(g.outer("^Pearl") & (np.abs(g.x + 0.35 * s) < 0.18) & (np.abs(g.z - 7.3) < 0.18) & (g.y * s > 0), col="FFFFFF", flat=True)


def statue(g):
    """Podium Statue: two golden dolphins that jump into a heart, a pearl between their noses"""
    B = "Body"
    path = [(0.9, 2.7), (1.9, 3.2), (3.1, 4.6), (3.75, 6.4), (3.55, 8.2), (2.75, 9.5), (1.75, 10.0), (0.95, 9.95)]
    size = [0.3, 0.48, 0.85, 1.12, 1.15, 1.0, 0.42, 0.3]
    P = np.array(path)
    # a smooth line through the points
    t = np.linspace(0, len(P) - 1, 29)
    smooth = np.stack([np.interp(t, range(len(P)), P[:, k]) for k in (0, 1)], 1)
    for _ in range(3):
        smooth[1:-1] = (smooth[:-2] + 2 * smooth[1:-1] + smooth[2:]) / 4
    rr = np.interp(t, range(len(P)), size)
    g.tube([(x, 0, z) for x, z in smooth], rr, B + "_dolphin", GOLD, flat=(1, 1.1, 1))
    d = g.pick("dolphin")
    dist = np.stack([np.hypot(g.x - x, g.z - z) for x, z in smooth])
    near = dist.argmin(0)
    tang = np.gradient(smooth, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    # the belly looks inwards (to the pearl), the back outwards
    side = (g.x - smooth[near, 0]) * tang[near, 1] - (g.z - smooth[near, 1]) * tang[near, 0]
    g.fill(d & (side < -0.28 * rr[near]), col=PALE)
    g.fill(d & (side > 0.5 * rr[near]), col=GOLD2)
    for s in (1, -1):
        g.fill(g.outer("dolphin") & (np.abs(g.x - 2.45) < 0.25) & (np.abs(g.z - 9.85) < 0.25) & (g.y * s > 0.2), col="2A1608", flat=True)
    # back fin, flippers, tail
    g.form((np.abs(g.y) < 0.3) & (g.x > 4.2) & (g.x < 6.0 - np.abs(g.z - 6.1) * 0.5) & (g.z < 8.3 - (g.x - 4.2) * 1.2) & (g.z > 6.9 - (g.x - 4.2) * 1.35), B + "_fin", GOLD2, over=False)
    for s in (1, -1):
        g.tube([(2.9, s * 0.8, 7.7), (2.5, s * 1.5, 6.9), (2.4, s * 1.9, 6.1)], [0.42, 0.36, 0.2], B + "_fin", GOLD2, over=False)
        g.tube([(1.1, s * 0.1, 2.75), (0.75, s * 0.9, 2.5), (0.95, s * 1.6, 2.35)], [0.34, 0.36, 0.2], B + "_fin", GOLD2, over=False)
    # the wave they jump out of
    for i in range(8):
        a = i * PI / 4 + 0.2
        s_, c = math.sin(a), math.cos(a)
        g.tube([(1.5 * s_, 1.5 * c, 1.9), (2.0 * s_, 2.0 * c, 2.9 + 0.5 * (i % 2)), (2.55 * s_, 2.55 * c, 3.1 + 0.5 * (i % 2)), (2.85 * s_, 2.85 * c, 2.75 + 0.5 * (i % 2))], [0.6, 0.45, 0.34, 0.24], B + "_wave", "35B8E8", over=False)
    g.fill(g.pick("wave") & (g.z > 2.9), col="F2FCFF", flat=True)
    g.mirror()
    # the plinth
    oct_ = np.maximum(np.maximum(np.abs(g.x), np.abs(g.y)), (np.abs(g.x) + np.abs(g.y)) * 0.72)
    g.form((oct_ < 3.4) & (g.z > 0) & (g.z < 0.55), B + "_plinth", "B9C6DC")
    p = g.form((oct_ < 2.9) & (g.z >= 0.5) & (g.z < 1.75), B + "_plinth", "EEF3FB")
    g.fill(p & ((g.x + g.y * 0.7 + g.z * 1.1 + 0.4 * np.sin(g.z * 4)) % 2.1 < 0.2), col="C3CFE6")
    g.form((oct_ < 3.2) & (g.z >= 1.7) & (g.z < 2.1), B + "_plinth", GOLD)
    for s in (1, -1):
        g.box((-1.3, 2.7 * s, 0.75), (1.3, 3.1 * s, 1.5), B + "_plate", GOLD2, flat=True)
        q = (np.abs(g.x) % 0.8 < 0.4)
        g.fill(g.pick("plate") & (g.y * s > 2.8) & q & (np.abs(g.z - 1.12) < 0.13) & (np.abs(g.x) < 1.1), col="7A3E08", flat=True)
    g.ball((0, 0, 9.5), 0.95, B + "_pearl", "FFF6FB")
    g.fill(g.pick("pearl") & (g.z < 9.25), col="FFD6EA")
    g.crystal((0, 0, 10.35), (0, 0, 1), 1.0, 0.45, B + "_top", GOLD, sides=4, tip=0.9)


def firework(g):
    """Firework Shell: a striped rocket with a shell for a nose and a burning fuse"""
    B = "Body"
    m = g.form((g.r < 0.72) & (np.abs(g.z) < 1.0), B, "FFFFFF", flat=True)
    v = g.a / (2 * PI) * 3 + g.z * 0.62
    g.fill(m & (v % 1 < 0.5), col="E8315A", flat=True)
    for z in (-1.0, 0.95):
        g.form((g.r < 0.88) & (np.abs(g.z - z) < 0.17), B + "_band", GOLD, flat=True)
    rib = np.abs(np.cos(5 * g.a))
    n = g.form((g.r < np.interp(g.z, [1.05, 1.4, 1.95, 2.35], [1.0, 0.85, 0.42, 0.08]) * (0.9 + 0.12 * rib)) & (g.z > 1.05) & (g.z < 2.35), B + "_nose", "2E7BE8", flat=True)
    g.fill(n & (rib < 0.42), col="1C54B4", flat=True)
    g.ball((0, 0, 2.4), 0.24, B + "_tip", "FFE869", mat=1)
    for i in range(4):
        a = i * PI / 2 + PI / 4
        s, c = math.sin(a), math.cos(a)
        u, w = g.x * s + g.y * c, np.abs(-g.x * c + g.y * s)
        f = g.form((u > 0.6) & (u < 1.55) & (w < 0.15) & (g.z < -0.1 - (u - 0.6) * 0.8) & (g.z > -1.15 - (u - 0.6) * 0.75), B + "_fin", "FFB52A", over=False, flat=True)
        g.fill(f & (u > 1.3), col="FFE988", flat=True)
    g.tube([(0, 0, -1.0), (0.1, 0, -1.5), (-0.12, 0, -1.9)], 0.14, B + "_fuse", "6B4A34", over=False)
    g.ball((-0.14, 0, -2.12), 0.3, B + "_spark", "FFE869", mat=1)
    for s in (1, -1):
        q = np.hypot(g.x, g.z + 0.02)
        t = np.arctan2(g.x, g.z + 0.02)
        g.form((q < 0.42 + 0.17 * np.cos(5 * t)) & (g.y * s > 0) & (np.abs(g.y) < 0.86) & (np.abs(g.y) > 0.6), B + "_star", "FFE14A", flat=True)


def bosscrown(g):
    """Boss Crown: heavy old gold from the deep, with sea spikes, red eyes of stone and barnacles"""
    B = "Body"
    R = 2.9
    ring = g.form((g.r > R - 0.55) & (g.r < R + 0.1) & (g.z > -1.6) & (g.z < 0.35), B, "D9962A")
    g.fill(ring & (g.z > -0.4), col="F2B53A")
    g.form((g.r > R - 0.7) & (g.r < R + 0.35) & (g.z > -1.75) & (g.z < -1.2), B + "_band", "A8661A")
    g.form((g.r > R - 0.7) & (g.r < R + 0.3) & (g.z > -0.15) & (g.z < 0.25), B + "_band", "FFD75A")
    for i in range(6):
        a = i * PI / 3
        s, c = math.sin(a), math.cos(a)
        g.crystal((R * 0.93 * s, R * 0.93 * c, 0.1), (0.3 * s, 0.3 * c, 1), 3.1 if i == 0 else 2.5, 0.8, B + "_spike", "F2B53A", sides=4, tip=0.95)
        q = R
        g.ball((q * s, q * c, -0.68), (0.8, 0.8, 0.75), B + "_set", "7A4310")
        g.ball((R * 1.13 * s, R * 1.13 * c, -0.68), 0.52, B + "_gem", "FF2E4C", mat=1)
        b = a + PI / 6
        s, c = math.sin(b), math.cos(b)
        g.crystal((R * 0.95 * s, R * 0.95 * c, 0.1), (0.42 * s, 0.42 * c, 1), 1.35, 0.42, B + "_thorn", "2F8F8A", sides=4, tip=0.95)
        g.ball((R * 1.05 * s, R * 1.05 * c, -0.72), 0.34, B + "_pearl", "CFF6EE", flat=True)
    sp = g.pick("spike")
    g.fill(sp & (g.z > 1.7), col="FFE07A")
    g.fill(sp & (g.r < R - 0.1), col="B87420")
    for p, r in (((2.7, 1.45, -1.2), 0.4), ((3.0, 0.8, -1.5), 0.3), ((-2.2, -2.2, -1.3), 0.42), ((-1.5, -2.8, -1.55), 0.3), ((-2.75, 1.35, 0.4), 0.34)):
        g.ball(p, r, B + "_barnacle", "E6DCC2", over=False)
        g.fill(g.outer("barnacle") & g.near((p[0] * 1.12, p[1] * 1.12, p[2] + 0.1), r * 0.6), col="6E6250", flat=True)
    # weed that still hangs on it
    for a, l in ((2.4, 1.3), (2.62, 0.8), (-1.2, 1.0)):
        g.tube([(3.1 * math.sin(a), 3.1 * math.cos(a), 0.2), (3.35 * math.sin(a), 3.35 * math.cos(a), -0.6), (3.3 * math.sin(a + 0.08), 3.3 * math.cos(a + 0.08), -0.6 - l)], 0.22, B + "_weed", "3E9F56", over=False)


def horn(g):
    """Victory Horn: a big sea snail shell with a golden mouthpiece; it blows to the front"""
    B = "Body"
    path = [(-2.6, 0.75), (-1.9, 0.6), (-1.1, 0.3), (-0.2, 0.05), (0.8, 0.0), (1.8, 0.25), (2.6, 0.6), (3.05, 0.8)]
    size = [0.34, 0.5, 0.78, 1.05, 1.2, 1.3, 1.6, 2.0]
    g.tube([(0, y, z) for y, z in path], size, B, "FFF0DC", flat=(1, 1, 1))
    m = g.pick("^Body$")
    g.clear(m & (g.y > 3.05))
    v = g.y * 1.15 + np.arctan2(g.x, g.z - 0.3) / (2 * PI)
    g.fill(m & (v % 1 < 0.42), col="FF9A6A")
    g.fill(m & (v % 1 < 0.14), col="D8543C")
    # knobs that run round in a spiral
    for i in range(13):
        t = i / 12
        y = -1.6 + 3.7 * t
        a = i * 2.05
        r = np.interp(y, [p[0] for p in path], size)
        z = np.interp(y, [p[0] for p in path], [p[1] for p in path])
        d = np.array([math.sin(a), 0, math.cos(a)])
        g.crystal((d[0] * r * 0.9, y, z + d[2] * r * 0.9), (d[0], -0.35, d[2]), 0.35 + 0.42 * t, 0.2 + 0.2 * t, B + "_knob", "FFFDF6", sides=4, tip=0.8)
    # the mouth of the shell: pink inside, gold round it
    q = np.hypot(g.x, g.z - 0.8)
    g.form((q < 2.15) & (q > 1.55) & (g.y > 2.6) & (g.y < 3.2), B + "_rim", GOLD)
    ys = [p[0] for p in path]
    q = np.hypot(g.x, g.z - np.interp(g.y, ys, [p[1] for p in path]))  # the hollow follows the bend, so the wall stays whole
    deep = (np.interp(g.y, ys, size) - 0.42) * np.clip((g.y - 0.7) / 1.2, 0, 1) ** 0.5
    g.clear((q < deep) & (g.y > 0.9))
    g.fill(g.pick("^Body$") & (q < deep + 0.25) & (g.y > 0.6), col="FF6FA0")
    g.fill(g.pick("^Body$") & (g.y > 0.5) & (g.y < 1.1) & (q < 0.7), col="8C1F52", flat=True)
    # mouthpiece
    g.tube([(0, -2.5, 0.75), (0, -3.3, 0.9)], [0.3, 0.24], B + "_pipe", GOLD)
    g.form((np.hypot(g.x, g.z - 0.92) < 0.5) & (np.abs(g.y + 3.4) < 0.2), B + "_pipe", PALE, flat=True)
    g.form((np.hypot(g.x, g.z - 0.68) < 0.66) & (np.abs(g.y + 2.25) < 0.2), B + "_pipe", GOLD)
    # the banner under it
    w = g.form((np.abs(g.x - 0.18 * np.sin(g.z * 2.2)) < 0.16) & (g.y > -1.75) & (g.y < 1.35) & (g.z < -0.4) & (g.z > -3.3 + 0.75 * np.abs((g.y + 0.2) / 1.55)), "Banner", "2458C8", over=False, flat=True)
    g.fill(w & ((g.y < -1.45) | (g.y > 1.05) | (g.z < -2.95 + 0.75 * np.abs((g.y + 0.2) / 1.55))), col=GOLD, flat=True)
    q = np.hypot(g.y + 0.2, g.z + 1.75)
    g.fill(w & (q < 0.6 + 0.28 * np.cos(5 * np.arctan2(g.y + 0.2, g.z + 1.75))), col="FFE14A", flat=True)
    g.tube([(0, -1.9, -0.45), (0, 1.5, -0.95)], 0.17, B + "_rod", GOLD)


MODELS = {
    "Boost Ring": {"paint": boostring, "h": 0.36, "lo": (-9.6, -4.2, -9.6), "hi": (9.6, 3, 9.6), "view": (30, 12), "tones": {"grain": 0.3}},
    "Finish Arch": {"paint": arch, "h": 0.5, "lo": (-23, -5, 0), "hi": (23, 5, 33), "view": (18, 6), "tones": {"grain": 0.3, "calm": 0.5}},
    "Champion Cup": {"paint": cup, "h": 0.145, "lo": (-4.6, -3, 0), "hi": (4.6, 3, 8.2), "view": (24, 14), "tris": 12000},
    "Podium Statue": {"paint": statue, "h": 0.25, "lo": (-6.4, -3.8, 0), "hi": (6.4, 3.8, 11.6), "view": (20, 8), "tones": {"grain": 0.4}},
    "Firework Shell": {"paint": firework, "h": 0.115, "lo": (-1.8, -1.8, -2.6), "hi": (1.8, 1.8, 2.8), "tones": {"calm": 0.8}, "tris": 4000},
    "Boss Crown": {"paint": bosscrown, "h": 0.2, "lo": (-4.6, -4.6, -2.4), "hi": (4.6, 4.6, 3.4), "view": (20, 18)},
    "Victory Horn": {"paint": horn, "h": 0.17, "lo": (-3, -4, -3.6), "hi": (3, 3.6, 3.4), "view": (58, 10), "joints": {"Banner": (0, 0, -0.7)}, "pose": {"Banner": ((0, 1, 0), 22)}},
}
