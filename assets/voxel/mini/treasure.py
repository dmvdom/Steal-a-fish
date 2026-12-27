"""Pearls, gold and the ghost ship. How it works: voxmini.py"""
import math

import numpy as np

PI = math.pi


def heart(g):
    """Golden Heart: a fat golden heart with a warm light in it"""
    x, z = g.x / 1.5, (g.z - 0.12) / 1.5
    f = (x * x + z * z - 0.62) ** 3 - 1.5 * x * x * z ** 3
    deep = np.clip(-f, 0, 1)
    m = g.form((f < 0) & (np.abs(g.y) < 0.24 + 1.15 * deep ** 0.42), "Body", "FFC62B", flat=True)
    g.fill(m & (g.z < -0.55), col="EE9A16", flat=True)
    g.fill(m & (g.z > 0.72), col="FFE06A", flat=True)
    fi = (x / 0.62) ** 2
    zz = (g.z - 0.16) / 1.5 / 0.62
    inner = (fi + zz * zz - 0.62) ** 3 - 1.5 * fi * zz ** 3 < 0
    s = g.outer("^Body$") & inner
    g.fill(s, "Body", "FF5470", mat=1)
    for sg in (1, -1):
        g.fill(g.pick("^Body$") & (g.y * sg > 0.3) & g.skin() & (np.abs(g.x + sg * 0.62) < 0.2) & (np.abs(g.z - 0.55) < 0.2), "Body", "FFFFFF", mat=0, flat=True)


def pearl(g):
    """Giant Pearl: pink, white and sky blue bands, held by three golden waves"""
    R = 1.95
    m = g.ball((0, 0, 0), R, "Body", "FFF3F8")
    v = g.z + 0.35 * np.sin(g.a * 2 + 0.6) + 0.12 * np.sin(g.a * 5)
    g.fill(m & (v < 0.85), col="FFD9EA")
    g.fill(m & (v < 0.3), col="FFF6FB")
    g.fill(m & (v < -0.15), col="E6D4FF")
    g.fill(m & (v < -0.8), col="BFE2FF")
    s = g.outer("^Body$")
    for a in (0.0, PI):
        d = (g.a - a - 0.62 + PI) % (2 * PI) - PI
        g.fill(s & (np.abs(d) < 0.3) & (np.abs(g.z - 1.05) < 0.3), col="FFFFFF", flat=True)
        g.fill(s & (np.abs(d - 0.42) < 0.1) & (np.abs(g.z - 0.55) < 0.12), col="FFFFFF", flat=True)
    # the golden waves: they climb round the pearl and curl at the top
    for i in range(3):
        a0 = i * 2 * PI / 3 + PI / 3
        pts = []
        for k in range(9):
            t = k / 8
            el = -1.35 + 1.5 * t
            a = a0 + 0.95 * t
            r = R + 0.12
            pts.append((r * math.cos(el) * math.sin(a), r * math.cos(el) * math.cos(a), r * math.sin(el)))
        q = pts[-1]
        k = 1.22
        pts += [(q[0] * k, q[1] * k, q[2] + 0.12), (q[0] * k * 1.02, q[1] * k * 1.02, q[2] - 0.3)]
        g.tube(pts, [0.42, 0.4, 0.38, 0.36, 0.33, 0.3, 0.28, 0.26, 0.24, 0.2, 0.15], "Body_gold", "FFC42E")
    g.ball((0, 0, -2.0), (0.75, 0.75, 0.3), "Body_gold", "F0A21C")


def throne(g):
    """Pearl Throne: an open scallop with a cushion, on two steps. The middle of the pearl floats at z = 3.5"""
    B = "Body"
    lobe = 1
    g.form((g.r < 5.4 * lobe) & (g.z > 0) & (g.z < 0.5), B, "6FA6B8")
    g.form((g.r < 4.6 * lobe) & (g.z > 0.4) & (g.z < 0.95), B, "A9D5D8")
    s = g.outer("^Body$")
    g.fill(s & (np.abs(g.z - 0.45) < 0.12) & (g.r > 5.0), col="FFD23C", flat=True)
    # the shell behind it
    cz = 1.0
    ang = np.arctan2(g.x, g.z - cz)
    rr = np.hypot(g.x, g.z - cz)
    ribs = np.abs(np.cos(ang * 4.5))
    edge = 7.7 * (1 - 0.1 * np.abs(ang) / 1.7) * (0.93 + 0.08 * ribs)
    yc = -3.6 + 0.032 * rr ** 2 - 0.35 * (ribs < 0.45)
    m = g.form((rr < edge) & (np.abs(ang) < 1.72) & (np.abs(g.y - yc) < 0.5) & (g.z > 0.4), "Body_shell", "FF9DB8", over=False)
    g.fill(m & (rr > 2.6), col="FFB9CB")
    g.fill(m & (rr > 4.6), col="FFD9E0")
    g.fill(m & (ribs < 0.4), col="F27C9E")
    back = m & (g.y < yc - 0.02)
    g.fill(back, col="F7A23A")
    g.fill(back & (ribs < 0.45), col="C9701E")
    g.fill(m & (rr > edge - 0.75), "Body_rim", "FFD23C")
    for i in range(-4, 5):
        a = i * PI / 4.5 * 0.98 / 1.0
        if abs(a) > 1.75:
            continue
        r = 7.75 * (1 - 0.1 * abs(a) / 1.7)
        big = 0.62 if i % 2 else 0.8
        g.ball((r * math.sin(a), -3.6 + 0.032 * r * r, cz + r * math.cos(a)), big, "Body_pearl", "FFFDF6" if i % 2 == 0 else "8FF2F0")
    # the cushion
    g.loft(2, [(0.9, 0, 0.3, 2.9, 2.7), (1.15, 0, 0.3, 3.3, 3.0), (1.45, 0, 0.3, 3.25, 3.0), (1.75, 0, 0.3, 2.8, 2.6)], "Body_cushion", "8A3FD6", power=3.2)
    g.clear(g.near((0, 0.2, 3.5), 2.1) & g.pick("cushion"))
    c = g.pick("cushion")
    g.fill(c & (np.abs(g.z - 1.3) < 0.16) & g.outer("cushion") & (g.r > 2.7), col="FFD23C", flat=True)
    for sx in (1, -1):
        for y in (2.85, -2.0):
            g.ball((sx * 3.0, y, 1.3), 0.38, "Body_tassel", "FFD23C", over=False)
        # arms of coral with a pearl on top
        g.tube([(sx * 4.0, -1.2, 0.7), (sx * 4.5, -0.4, 2.4), (sx * 4.2, 0.9, 3.3), (sx * 3.9, 2.2, 2.9)], [0.72, 0.62, 0.55, 0.45], "Body_coral", "FF6B5A", over=False)
        g.tube([(sx * 4.4, -0.3, 2.3), (sx * 5.0, -0.1, 3.6)], [0.45, 0.32], "Body_coral", "FF6B5A", over=False)
        g.tube([(sx * 4.3, 0.6, 3.1), (sx * 4.9, 1.2, 4.3)], [0.42, 0.32], "Body_coral", "FF6B5A", over=False)
        g.fill(g.pick("coral") & (g.z > 3.7), col="FFC3A8")
        g.ball((sx * 3.8, 2.6, 2.95), 0.68, "Body_pearl", "FFFDF6")
        g.ball((sx * 3.4, 3.6, 0.95), (0.6, 0.6, 0.45), "Body_lamp", "6FF7FF", mat=1, over=False)


def galleon(g):
    """Ghost Galleon: a dead pirate ship that still sails, with green fire inside. Bow = +y, z = 0 is the water line"""
    B, WOOD, DARK, TRIM, FIRE = "Body", "34606A", "234650", "D8B25A", "5CFFC8"
    ys = np.array([[-27, 5.2, 16.5], [-17.2, 6.6, 15.2], [-17.0, 6.6, 9.4], [-5, 7.2, 8.2], [8, 6.8, 8.6], [14.8, 5.6, 9.6], [15.0, 5.6, 12.4], [19, 4.0, 13], [24, 1.5, 14], [26, 0.5, 14.4]])
    y2 = g.y + np.clip(11 - g.z, 0, 20) * 0.55 * (g.y > 0) * np.clip(g.y / 12, 0, 1)
    w = np.interp(y2, ys[:, 0], ys[:, 1], right=-1)
    top = np.interp(g.y, ys[:, 0], ys[:, 2])
    f = np.clip((g.z + 6.5) / 9.0, 0.02, 1) ** 0.5 * (1 - 0.012 * np.clip(g.z - 5, 0, 20))
    back = -27 + 0.18 * np.clip(6 - g.z, 0, 12)
    hull = g.form((np.abs(g.x) <= w * f) & (g.y > back) & (g.y < 26) & (g.z > -6) & (g.z < top), B, WOOD)
    plank = np.floor(g.z / 0.8).astype(int)
    g.fill(hull & (plank % 3 == 0), col=DARK)
    g.fill(hull & (g.z < -1.5), col="1C3A44")
    # decks behind a railing
    inside = hull & (np.abs(g.x) < w * f - 0.9) & (g.y > back + 0.9) & (y2 < 24)
    g.clear(inside & (g.z > top - 1.7))
    deck = inside & (g.z > top - 2.5) & (g.z <= top - 1.7)
    g.fill(deck, col="6F9A93")
    g.fill(deck & (np.floor(g.x / 0.8 + 0.5) % 3 == 0), col="5A857F")
    hull = g.pick("^Body$")
    skin = g.outer("^Body$")
    g.fill(hull & (g.z > top - 0.85), "Body_rail", TRIM, flat=True)
    g.fill(skin & (np.abs(g.z - np.interp(g.y, [-27, -5, 8, 26], [8.2, 6.2, 6.4, 10.6])) < 0.42) & (np.abs(g.x) > w * f - 0.95), "Body_rail", TRIM, flat=True)
    # gun ports with green light, and the guns
    for y in (-13, -7.4, -1.8, 9.4):
        for sx in (1, -1):
            g.fill(skin & (np.abs(g.y - y) < 1.25) & (np.abs(g.z - 3.6) < 1.25) & (g.x * sx > 0), "Body_port", FIRE, mat=1)
            g.fill(g.pick("port") & (np.abs(np.abs(g.y - y) - 1.2) < 0.4) & (g.x * sx > 0), "Body_port", TRIM, mat=0, flat=True)
            g.tube([(sx * 4, y, 3.6), (sx * 8.8, y, 3.9)], 0.78, "Body_gun", "20242E")
            g.fill(g.pick("gun") & (np.abs(g.x) > 8.1) & (np.abs(g.y - y) < 1.2), col="4A5262")
    # a hole in both sides: ribs and fire behind them
    hole = ((g.y - 4) / 2.9) ** 2 + ((g.z - 1.9) / 2.3) ** 2 < 1 + 0.3 * np.sin(np.arctan2(g.z - 1.9, g.y - 4) * 5)
    out = np.abs(g.x) > w * f - 1.7
    g.clear(g.pick("^Body$") & hole & out)
    g.fill(g.pick("^Body$") & hole & (np.abs(g.x) > w * f - 2.6), "Body_port", FIRE, mat=1)
    for y in (2.6, 5.2):
        g.form(hole & out & (np.abs(g.x) < w * f - 0.5) & (np.abs(g.y - y) < 0.42), "Body_rib", "E9E3C8", over=False)
    # the stern: a gallery of windows, two lanterns
    rear = g.outer("^Body") & (g.y < -25) & (g.z > 4)
    for x in (-3.2, 0, 3.2):
        for z in (8.2, 12.0):
            g.fill(rear & (np.abs(g.x - x) < 1.0) & (np.abs(g.z - z) < 1.25), "Body_port", FIRE, mat=1)
    g.fill(rear & (np.abs(g.z - 10.1) < 0.42), "Body_rail", TRIM, flat=True)
    for sx in (1, -1):
        g.tube([(sx * 4.6, -26, 15), (sx * 4.8, -27, 18.4)], 0.45, "Body_lamp", TRIM)
        g.ball((sx * 4.8, -27, 19.6), 1.25, "Body_lamp", FIRE, mat=1)
        g.box((sx * 4.8 - 0.9, -27.9, 20.6), (sx * 4.8 + 0.9, -26.1, 21.3), "Body_lamp", TRIM, flat=True)
    # the bowsprit and a fish of bones under it
    g.tube([(0, 20, 12.6), (0, 33.5, 18.6)], [0.95, 0.55], "Body_mast", "4A6B62")
    bone = "F1ECD2"
    g.ball((0, 27.2, 11.6), (1.7, 2.6, 2.0), "Body_skull", bone)
    g.clear(g.pick("skull") & (np.abs(g.z - 10.9 - (g.y - 27) * 0.12) < 0.42) & (g.y > 27))
    g.fill(g.outer("skull") & (((g.y - 27.6) / 0.9) ** 2 + ((g.z - 12.3) / 0.9) ** 2 < 1.2), "Body_port", FIRE, mat=1)
    for i in range(3):
        g.tube([(0, 24.6 - i * 1.7, 9.6 - i * 1.6), (0, 23.8 - i * 1.7, 7.0 - i * 1.2)], 0.4, "Body_skull", bone, over=False)
    # masts, yards, sails
    for i, (y, high, wide, lo1, hi1, lo2, hi2) in enumerate(((13, 36, 8.6, 15.5, 25.5, 27.5, 34), (-1.5, 44, 10.6, 13.2, 27.5, 29.6, 40), (-16.5, 35, 7.8, 19, 27, 28.8, 33.6)), 1):
        g.tube([(0, y, 5), (0, y, high)], [1.05, 0.6], "Body_mast", "4A6B62")
        for zt, k in ((hi1, 1.0), (hi2, 0.76)):
            g.tube([(-wide * k - 1, y + 0.8, zt + 0.3), (wide * k + 1, y + 0.8, zt + 0.3)], 0.52, "Body_mast", "4A6B62", over=False)
        nest = (np.hypot(g.x, g.y - y) < 2.0) & (np.abs(g.z - hi2 - 1.6) < 0.8)
        if i == 2:
            g.form(nest, "Body_mast", DARK)
            g.fill(nest & (g.z > hi2 + 1.6), "Body_rail", TRIM, flat=True)
        for lo, hi, k in ((lo1, hi1, 1.0), (lo2, hi2, 0.76)):
            half = wide * k * (1 - 0.1 * (g.z - lo) / (hi - lo))
            u = (g.z - lo) / (hi - lo)
            belly = y + 1.5 + 2.4 * np.cos(np.clip(g.x / half, -1, 1) * PI / 2) * np.sin(np.clip(u, 0, 1) * PI) ** 0.7
            torn = lo + 1.5 * np.abs(((g.x + i * 1.7) / 3.1) % 2 - 1) + 1.3 * (np.floor((g.x + 30) / 1.6 + i) % 3 == 0)
            s = g.form((np.abs(g.x) < half) & (g.z > torn) & (g.z < hi) & (np.abs(g.y - belly) < 0.44), f"Sail{i}", "C9FFEA", over=False, mat=2, flat=True)
            g.fill(s & (np.floor(g.x / 2.4 + 0.5) % 2 == 0), col="A4F2D8", flat=True)
            for hx, hz, r in ((half.max() * 0.55, lo + (hi - lo) * 0.55, 1.05), (-half.max() * 0.62, lo + (hi - lo) * 0.36, 0.85)):
                g.clear(s & ((g.x - hx) ** 2 + ((g.z - hz) * 0.8) ** 2 < r * r))
            if i == 2 and k == 1.0:  # a fish skull with crossed bones on the big sail
                art = ["..XXXXXX...", ".XXXXXXXX..", "XX..XX..XX.", "XX..XX..XX.", "XXXXXXXXXX.", ".XXX..XXX..", "..XXXXXX...", "..X.XX.X...", "...........", "X.........X", ".XXX...XXX.", "...XXXXX...", ".XXX...XXX.", "X.........X"]
                a = np.array([[c == "X" for c in r] for r in art])
                px = 0.8
                ii, jj = np.floor(g.x / px + a.shape[1] / 2).astype(int), np.floor((20.7 + a.shape[0] * px / 2 - g.z) / px).astype(int)
                ok = (ii >= 0) & (ii < a.shape[1]) & (jj >= 0) & (jj < a.shape[0])
                g.fill(s & ok & a[np.clip(jj, 0, a.shape[0] - 1), np.clip(ii, 0, a.shape[1] - 1)], col="1D5A58", flat=True)
    # the flag streams back from the main mast
    wave = 0.9 * np.sin((g.y + 2) * 0.8)
    fl = g.form((np.abs(g.x - wave * np.clip(-(g.y + 2) / 4, 0, 1)) < 0.44) & (g.y < -1.9) & (g.y > -10.5 + np.abs(g.z - 45.2) * 0.8) & (g.z > 43) & (g.z < 47.4), "Flag", "1F2B3A", over=False, flat=True)
    g.fill(fl & (np.abs(g.y + 5) < 1.3) & (np.abs(g.z - 45.2) < 1.3), col="5CFFC8", flat=True)
    g.tube([(0, -1.5, 43), (0, -1.5, 48)], 0.4, "Body_mast", TRIM)
    # ropes, weed that hangs from the rail, and mist round the keel
    for y0, z0, y1, z1 in ((31.5, 17.6, 13, 35), (13, 35, -1.5, 42.5), (-1.5, 42.5, -16.5, 34), (-16.5, 34, -26.4, 16.5)):
        g.tube([(0, y0, z0), (0, y1, z1)], 0.3, "Body_rope", "7C8F78", over=False)
    for i, y in enumerate((-21, -10, 0.6, 7, 12.6, 18)):
        for sx in (1, -1):
            g.form(nd_near(g, w * f, sx) & (np.abs(g.y - y) < 0.9) & (g.z < top - 0.8) & (g.z > top - 3.4 - (i % 3)), "Body_weed", "4FBF7A", over=False)
    edge = np.interp(g.y, [-30, -27, -18, 0, 12, 19, 23], [2, 7, 8.6, 9.2, 8.4, 5.4, 1])
    g.form((np.abs(g.x) < edge + 0.7 * np.sin(g.y * 0.9)) & (np.abs(g.x) > edge - 2.4) & (g.z > -6) & (g.z < -4.2 + 0.8 * np.sin(g.y * 0.55)) & (g.y > -29) & (g.y < 22), "Body_mist", "B8FFE6", over=False, mat=2, flat=True)


def nd_near(g, half, sx):
    """the layer of cells just outside the hull"""
    d = g.x * sx - half
    return (d > 0) & (d < 1.3 * g.h)


def chest(g, wood, wood2, trim, dark, inside, cursed):
    B = "Body"
    X, Y, H = 2.4, 1.6, 2.2
    b = g.box((-X, -Y, 0.2), (X, Y, H), B, wood)
    g.fill(b & (np.floor(g.z / 0.6) % 2 == 0), col=wood2)
    hole = (np.abs(g.x) < X - 0.4) & (np.abs(g.y) < Y - 0.4) & (g.z > 0.8)
    g.clear(b & hole)
    for x in (-1.5, 1.5):  # bands
        g.form((np.abs(g.x - x) < 0.32) & (np.abs(g.y) < Y + 0.2) & (g.z > 0) & (g.z < H) & ~hole, B + "_band", trim)
        for sg in (1, -1):
            for z in (0.7, 1.6):
                g.fill(g.outer("band") & (np.abs(g.x - x) < 0.12) & (np.abs(g.z - z) < 0.12) & (g.y * sg > 0), col=dark, flat=True)
    g.form((np.abs(g.x) < X + 0.2) & (np.abs(g.y) < Y + 0.2) & (g.z > 0) & (g.z < 0.4), B + "_band", trim)
    g.form((np.abs(g.x) < X + 0.1) & (np.abs(g.y) < Y + 0.1) & (g.z > H - 0.4) & (g.z < H) & ~hole, B + "_band", trim)
    for sx in (1, -1):
        g.tube([(sx * 2.5, -0.6, 1.5), (sx * 2.85, -0.5, 1.1), (sx * 2.85, 0.5, 1.1), (sx * 2.5, 0.6, 1.5)], 0.17, B + "_ring", dark, over=False)
    # the lid: half a barrel, hollow
    t = (g.y / Y) ** 2 + ((g.z - H) / 1.35) ** 2
    ti = (g.y / (Y - 0.4)) ** 2 + ((g.z - H) / 0.95) ** 2
    lid = g.form((np.abs(g.x) < X) & (g.z > H) & (t < 1) & ~((ti < 1) & (np.abs(g.x) < X - 0.4)), "Lid", wood)
    a = np.arctan2(g.z - H, g.y)
    g.fill(lid & (np.floor(a / (PI / 7)) % 2 == 0), col=wood2)
    to = (g.y / (Y + 0.2)) ** 2 + ((g.z - H) / 1.55) ** 2
    for x in (-1.5, 1.5):
        g.form((np.abs(g.x - x) < 0.32) & (g.z > H) & (to < 1) & (ti >= 1), "Lid_band", trim)
    g.form((np.abs(g.x) < X + 0.1) & (g.z > H) & (g.z < H + 0.4) & (np.abs(g.y) < Y + 0.1) & (ti >= 1) & ~((np.abs(g.x) < X - 0.4) & (np.abs(g.y) < Y - 0.4)), "Lid_band", trim)
    # what is in it
    g.form(hole & (g.z < 2.75 - 0.25 * g.y ** 2 - 0.12 * g.x ** 2 + 0.16 * np.sin(g.x * 5) * np.cos(g.y * 6)) & (g.z > 0.5) & (g.id == 0) & (ti < 0.9) , B + "_loot", inside)


def treasurechest(g):
    """Treasure Chest: warm wood, fat gold bands, a ruby lock, full of coins"""
    chest(g, "A85E2E", "8F4A22", "FFCB34", "B87414", "FFD84A", False)
    l = g.pick("loot")
    top = l & ~np.roll(g.id > 0, -1, 2)
    g.fill(l & (np.floor(g.x / 0.4 + np.floor(g.y / 0.4)) % 3 == 0), col="F2A81C")
    g.fill(top & (np.floor(g.x / 0.4 + 2 * np.floor(g.y / 0.4)) % 5 == 0), col="FFF3A0")
    for p, c in (((-1.1, 0.3, 2.45), "FF3F6E"), ((0.9, -0.3, 2.5), "36D3F0"), ((0.2, 0.7, 2.4), "57E07A")):
        g.ball(p, 0.34, "Body_gem", c, flat=True)
    g.ball((-0.3, -0.5, 2.6), 0.36, "Body_gem", "FFF8F2", flat=True)
    g.box((-0.6, 1.5, 1.2), (0.6, 2.05, 2.2), "Body_lock", "FFDE62")
    g.fill(g.pick("lock") & (np.abs(g.x) < 0.3) & (np.abs(g.z - 1.7) < 0.32), col="E8264F", flat=True)
    g.fill(g.pick("lock") & (np.abs(g.x - 0.1) < 0.1) & (np.abs(g.z - 1.9) < 0.1), col="FFD0DC", flat=True)
    g.box((-0.4, 1.5, 2.2), (0.4, 1.95, 2.8), "Lid_lock", "FFDE62")
    for x in (-0.0,):
        g.ball((x, 0, 3.72), (0.5, 0.4, 0.25), "Lid_gem", "FFDE62", over=False)


def cursedchest(g):
    """Cursed Chest: black wood, bones, green light in every crack. Should you open it?"""
    chest(g, "4B2F66", "3A2352", "D9D2B8", "8F8768", "7CFF5A", True)
    g.fill(g.pick("loot"), "Body_loot", "7CFF5A", mat=1)
    s = g.outer("^Body$")
    # cracks that glow
    for sg in (1, -1):
        v = g.x * sg
        for x0, z0, k in ((-0.75, 0.6, 1.4), (0.8, 0.7, -1.2), (2.1, 0.9, 1.6), (-2.1, 0.7, -1.5)):
            line = np.abs(v - x0 - (g.z - z0) / k * 0.5 - 0.15 * (np.floor(g.z / 0.4) % 2)) < 0.11
            g.fill(s & line & (g.y * sg > 1.3) & (np.abs(g.z - 1.2) < 0.7), "Body_crack", "7CFF5A", mat=1)
    # a fish skull for a lock
    g.ball((0, 1.75, 1.45), (0.85, 0.5, 0.78), "Body_skull", "F4EFD8")
    k = g.pick("skull")
    for sx in (1, -1):
        g.fill(g.outer("skull") & (np.abs(g.x - sx * 0.4) < 0.25) & (np.abs(g.z - 1.6) < 0.25) & (g.y > 1.6), "Body_eye", "7CFF5A", mat=1)
    g.fill(k & (g.z < 1.1) & (np.floor(g.x / 0.2 + 0.5) % 2 == 0) & (g.y > 1.6), col="3A2352", flat=True)
    # spines on the lid, and a chain across it
    for x, h in ((-2.0, 0.7), (-0.75, 1.0), (0, 1.25), (0.75, 1.0), (2.0, 0.7)):
        g.crystal((x, 0, 3.4), (x * 0.12, 0, 1), h, 0.3, "Lid_spine", "F4EFD8", sides=4, tip=0.9, over=False)
    a = np.arctan2(g.z - 2.2, g.y)
    to = (g.y / 1.95) ** 2 + ((g.z - 2.2) / 1.7) ** 2
    ti = (g.y / 1.6) ** 2 + ((g.z - 2.2) / 1.35) ** 2
    g.form((np.abs(g.x - 0.75 * np.cos(a)) < 0.21) & (g.z > 2.2) & (to < 1) & (ti >= 1) & (np.floor(a / 0.17) % 3 != 0), "Lid_chain", "9AA0B4")
    # something green has a hand out already
    for sx in (1, -1):
        g.tube([(sx * 2.3, 1.2, 0.3), (sx * 2.95, 1.7, 0.5), (sx * 3.2, 1.5, 1.2), (sx * 2.9, 1.7, 1.75)], [0.36, 0.32, 0.26, 0.2], "Body_arm", "3FA648", over=False)


COIN = [".....DDD....", "...DDLLLD..D", "..DLLLLLLDDD", ".DLKLLLLLLLD", ".DLLLLLLLLLD", "..DLLLLLLDDD", "...DDLLLD..D", ".....DDD...."]


def coin(g):
    """Gold Coin: a thick coin with a little fish on both sides"""
    r = np.hypot(g.x, g.z)
    m = g.form((r < 1.2) & (np.abs(g.y) < 0.12), "Body", "FFC531", flat=True)
    g.form((r < 1.22) & (r > 0.95) & (np.abs(g.y) < 0.24), "Body", "FFDB55", flat=True)
    g.fill(g.pick("Body") & (r > 1.08) & (np.floor((np.arctan2(g.x, g.z) + PI) / (PI / 12)) % 2 == 0), col="F0A41A", flat=True)
    for s in (1, -1):
        g.flatart(COIN, {"D": "C9780E", "L": "FFF0A0", "K": "6E3A08"}, (0, 0), 0.15, s)


def biggem(g):
    """Big Gem: a fat cut gem; every facet has its own light"""
    k = PI / 4
    a = np.arctan2(g.x, g.y)
    q = np.floor(a / k + 0.5).astype(int)
    d = g.r * np.cos(a - q * k)  # distance to the flat side
    prof = np.interp(g.z, [-1.5, 0.45, 0.75, 1.35], [0.05, 1.42, 1.42, 0.86], left=-1, right=-1)
    m = g.form(d <= prof, "Body", "FF4FA0", flat=True)
    light = np.cos(q * k - 0.55)
    low = ["C21A78", "DD2C8C", "F043A0"]
    high = ["F25BB0", "FF82C6", "FFB4E0"]
    for i, (lo, hi) in enumerate(((-2, -0.4), (-0.4, 0.45), (0.45, 2))):
        w = m & (light > lo) & (light <= hi)
        g.fill(w & (g.z < 0.45), col=low[i], flat=True)
        g.fill(w & (g.z >= 0.45), col=high[i], flat=True)
    g.fill(m & (g.z > 1.2), col="FFD6EE", flat=True)
    g.fill(m & (np.abs(g.z - 0.6) < 0.09), col="FFE3F4", flat=True)
    for s in (1, -1):
        g.fill(g.outer("^Body$") & (g.y * s > 0) & (np.abs(g.x + 0.45 * s) < 0.17) & (np.abs(g.z + 0.05) < 0.32), col="FFFFFF", flat=True)


CHEST = {"h": 0.2, "lo": (-3.6, -2.4, 0), "hi": (3.6, 2.8, 5.4), "joints": {"Lid": (0, -1.6, 2.2)}, "pose": {"Lid": ((1, 0, 0), 62)}, "view": (28, 20), "tones": {"grain": 0.5}}
MODELS = {
    "Golden Heart": {"paint": heart, "h": 0.115, "lo": (-1.8, -0.9, -1.8), "hi": (1.8, 0.9, 1.8), "tones": {"calm": 1}, "view": (24, 8)},
    "Giant Pearl": {"paint": pearl, "h": 0.165, "lo": (-2.8, -2.8, -2.6), "hi": (2.8, 2.8, 2.6), "tris": 5000},
    "Pearl Throne": {"paint": throne, "h": 0.3, "lo": (-9, -6, 0), "hi": (9, 6.4, 10.4), "view": (24, 14)},
    "Ghost Galleon": {
        "paint": galleon, "h": 0.8, "lo": (-13, -31, -6), "hi": (13, 35, 49), "clear": 35, "tris": 17800, "view": (62, 12), "tones": {"grain": 0.5},
        "joints": {"Sail1": (0, 13.8, 25.8), "Sail2": (0, -0.7, 27.8), "Sail3": (0, -15.7, 27.3), "Flag": (0, -1.5, 45.2)},
        "pose": {"Sail1": ((0, 0, 1), 14), "Sail2": ((0, 0, 1), 10), "Sail3": ((0, 0, 1), 14), "Flag": ((0, 0, 1), 20)},
    },
    "Cursed Chest": {**CHEST, "paint": cursedchest},
    "Treasure Chest": {**CHEST, "paint": treasurechest},
    "Gold Coin": {"paint": coin, "h": 0.1, "lo": (-1.4, -0.4, -1.4), "hi": (1.4, 0.4, 1.4), "tones": {"calm": 1}, "view": (28, 8)},
    "Big Gem": {"paint": biggem, "h": 0.15, "lo": (-1.6, -1.6, -1.6), "hi": (1.6, 1.6, 1.6), "tones": {"calm": 1}, "view": (20, 18)},
}
