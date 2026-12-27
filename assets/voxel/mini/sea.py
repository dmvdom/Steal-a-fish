"""The creatures of the mini-games. How it works: voxmini.py"""
import math

import numpy as np

PI = math.pi


def mouth(g, body, jaw, y0, y1, line, red="8E1730", tongue="FF7D92", tooth="FFFFFF", step=None, tall=2):
    """cuts a lower jaw off a head along the height `line` (an array), with teeth on both edges and a red inside"""
    h = g.h
    step = step or 2 * h
    head = g.pick(f"^{body}")
    low = head & (g.y > y0) & (g.z < line)
    g.clear(low & (g.y > y1))
    low &= g.y <= y1
    g.fill(low, jaw)
    skin = g.skin()
    along = np.floor((np.abs(g.x) * 0.8 - g.y) / (step / 2)).astype(int) % 2 == 0
    up = g.pick(f"^{body}") & (g.y > y0 - h) & (g.y < y1 + 2 * h) & (g.z >= line) & (g.z < line + tall * h)
    down = g.pick(f"^{jaw}") & (g.z < line) & (g.z >= line - tall * h)
    for m, edge in ((up, g.z < line + h), (down, g.z >= line - h)):
        g.fill(m & ~skin, col=red, flat=True)
        g.fill(m & skin, col=tooth, flat=True)
        g.fill(m & skin & edge & along, col="5A0E22", flat=True)
    g.fill(down & ~skin & (np.abs(g.x) < 0.35 * np.abs(g.x[down]).max()) & (g.y < y1 - 3 * h), col=tongue, flat=True)


def shark(g):
    """Slam Shark: a chubby torpedo with a red crash nose and racing stripes. It comes down nose first"""
    B, BACK, BELLY, RED = "Body", "2F78B8", "EEF6FA", "EE4030"
    g.loft(1, [(-7.4, 0, 0.35, 0.6, 0.9), (-5.2, 0, 0.25, 1.1, 1.35), (-2, 0, 0.05, 2.5, 2.7), (1.5, 0, 0, 3.4, 3.5), (4.5, 0, 0.1, 3.25, 3.3), (7, 0, 0.35, 2.35, 2.4),
               (8.4, 0, 0.5, 1.35, 1.35), (9, 0, 0.5, 0.7, 0.7)], B, BACK)
    body = g.pick(B)
    g.fill(body & (g.z > 1.9), col="255F9C")
    g.fill(body & (g.z < -0.35 + 0.35 * np.sin(g.y * 0.9)), col=BELLY)
    # racing stripes, then the crash nose with a bolted rim
    g.fill(body & (np.abs(np.abs(g.x) - 0.95) < 0.34) & (g.z > 0.6) & (g.y > -5), col="FFFFFF")
    g.fill(body & (g.y > 6.9), col=RED)
    g.fill(body & (np.abs(g.y - 6.75) < 0.36), col="FFD23C")
    line = np.where(g.y < 4.0, -0.85 + 0.75 * np.clip((4.0 - g.y) / 1.5, 0, 1), -0.85)
    mouth(g, B, "Jaw", 2.5, 6.6, line)
    # gills
    s = g.outer("^Body")
    for y in (1.5, 0.75, 0.0):
        g.fill(s & (np.abs(g.y - y) < 0.17) & (np.abs(g.z - 0.25) < 1.1), col="173F70", flat=True)
    for sx, n in ((1, "R"), (-1, "L")):
        g.eye((sx * 3.0, 4.7, 1.25), 1.05, (sx, 0, 0), B, iris="FFC22E")
        g.tube([(sx * 2.45, 6.05, 1.8), (sx * 2.85, 4.7, 2.35), (sx * 2.7, 3.3, 2.7)], 0.42, "Body_brow", "17406F")
        g.fin((sx * 2.5, 0.9, -1.1), (sx, -0.42), 5.0, (-1.9, 1.4), (-3.9, -2.6), (1.0, 0.36), "Fin" + n, "2F78B8", bend=1.3, rim="255F9C")
        g.fill(g.pick("^Fin" + n) & (np.abs(g.x) > 5.9), col="FFFFFF")
        g.fin((sx * 1.6, -3.4, -1.4), (sx, -0.7), 1.5, (-1.0, 0.8), (-1.6, -0.9), (0.7, 0.36), "Body_pelvic", "255F9C")
    g.fin((0, -0.2, 2.9), (0, 1), 3.9, (-2.3, 2.2), (-3.7, -2.6), (1.1, 0.36), "Body_dorsal", "2F78B8", bend=1.25, rim="255F9C")
    g.fill(g.pick("dorsal") & (g.z > 5.5), col="FFFFFF")
    # a bite out of the dorsal fin, and a plaster on the cheek
    g.clear(g.pick("dorsal") & g.near((0, -3.2, 4.7), 0.6))
    for sx in (1, -1):
        s = g.outer("^Body") & (g.x * sx > 0)
        a, b = (g.y + 2.6), (g.z - 0.9)
        g.fill(s & (np.abs(a - b) < 0.5) & (np.abs(a + b) < 1.5), col="FFC9A0", flat=True)
        g.fill(s & (np.abs(a - b) < 0.5) & (np.abs(a + b) < 0.5), col="E8956A", flat=True)
    g.fill(g.pick("^Body") & (g.y < -5.2) & (np.abs(g.x) < 2), "Tail")
    g.fin((0, -6.2, 0.3), (0, 1), 4.6, (-1.1, 1.3), (-3.6, -2.4), (0.9, 0.36), "Tail_up", "2F78B8", bend=1.2, rim="255F9C")
    g.fin((0, -6.2, 0.3), (0, -1), 3.4, (-1.1, 1.2), (-2.9, -1.9), (0.9, 0.36), "Tail_down", "2F78B8", bend=1.2, rim="255F9C")
    g.fill(g.pick("^Tail") & ((g.z > 3.7) | (g.z < -2.1)), col="FFFFFF")


def megajaw(g):
    """Mega Jaw: the head of a giant old shark that stands up out of the ground, mouth open to the sky. z = 0 is the water line"""
    B, BACK, SIDE = "Body", "35455F", "4B6180"
    zs = [(4, 0, -1.5, 14.6, 12.6), (8, 0, -4, 14, 10.5), (16, 0, -7.4, 12.6, 8.4), (25, 0, -9.4, 9.6, 6.6), (31, 0, -10.2, 6.4, 4.6), (34.5, 0, -10.5, 2.6, 2.2)]
    g.loft(2, [(-12, 0, 0, 13.5, 12), (-3, 0, 0, 15, 13), (4.1, 0, 0, 14.8, 13)], B, SIDE)
    g.loft(2, zs, B, SIDE)
    t = np.array(zs)
    cy = np.interp(g.z, t[:, 0], t[:, 2])
    cut = cy + 1.4  # the roof of the mouth is flat here
    up = g.pick(B) & (g.z > 4.1)
    g.clear(up & (g.y > cut))
    g.clear(g.pick(B) & (((g.x / 11.0) ** 2 + ((g.y - 3.2) / 8.4) ** 2 + ((g.z - 6) / 9) ** 2) < 1))  # the throat
    b = g.pick(B)
    g.fill(b & (g.y < cy - 3.5), col=BACK)
    g.fill(b & (g.z < 4) & (g.y > 3 + 0.06 * g.x ** 2 * 0.3), col="C3D0DA")
    # scars on the back
    s = g.outer("^Body")
    for x, z, k in ((-5, 20, 0.6), (-3, 20.5, 0.6), (-1, 21, 0.6), (6, 9, -0.5), (8, 9, -0.5)):
        g.fill(s & (g.y < cy) & (np.abs(g.x - x - (g.z - z) * k) < 0.55) & (np.abs(g.z - z) < 3.4), col="8CA0B8", flat=True)
    # the lower jaw, thrown open to the front
    js = [(-1, 0, 8.5, 12.5, 5.6), (4, 0, 11.4, 13, 6), (12, 0, 15.8, 11.4, 5.4), (20, 0, 18.4, 8.4, 4.4), (25, 0, 19.2, 5, 3.2), (27.5, 0, 19.4, 2, 1.6)]
    J = np.array(js)
    jy = np.interp(g.z, J[:, 0], J[:, 2]) - 0.9
    m = g.loft(2, js, "Jaw", "C3D0DA", over=False)
    g.clear(m & (g.y < jy))
    jaw = g.pick("^Jaw")
    g.fill(jaw & (np.abs(g.x) > np.interp(g.z, J[:, 0], J[:, 3]) * 0.72), col=SIDE)
    # the inside: red, with ridges and a tongue
    body = g.pick(B)
    inner = body & (((g.z > 4.1) & (g.y > cut - 1.6)) | (((g.x / 12.0) ** 2 + ((g.y - 3.2) / 9.4) ** 2 + ((g.z - 6) / 10) ** 2) < 1))
    g.fill(inner, "Mouth", "B22A42")
    g.fill(inner & (g.z > 9) & (np.floor(g.z / 1.5 - np.abs(g.x) * 0.12) % 3 == 0), col="8C1C34")
    g.fill(inner & (g.z < 5), col="5E0F24")
    g.fill(inner & (g.z < 0.5), col="2A0612", flat=True)
    half = np.interp(g.z, t[:, 0], t[:, 3])
    body = g.pick("^(Body|Mouth)")
    gum = body & (g.z > 5) & (g.y > cut - 1.6) & ((np.abs(g.x) > half - 2.6) | (g.z > 31))
    g.fill(gum, "Mouth", "F07A88")
    jaw = g.pick("^Jaw")
    g.fill(jaw & (g.y < jy + 1.5), col="B22A42")
    jh = np.interp(g.z, J[:, 0], J[:, 3])
    g.fill(jaw & (g.y < jy + 1.5) & ((np.abs(g.x) > jh - 2.4) | (g.z > 24.5)), col="F07A88")
    g.loft(2, [(1, 0, 10, 3.2, 2.0), (8, 0, 12.6, 4.6, 2.2), (15, 0, 15.4, 4.2, 2.0), (19, 0, 16.6, 2.2, 1.2)], "Jaw_tongue", "FF8FA6", over=False)
    g.fill(g.pick("tongue") & (np.abs(g.x) < 0.6), col="DB6480")
    # teeth: big ones all along both edges
    def row(table, z0, z1, n, d, piece, big):
        for i in range(n):
            f = (i + 0.5) / n
            z = z0 + (z1 - z0) * f
            x = np.interp(z, table[:, 0], table[:, 3]) - 1.35
            y = np.interp(z, table[:, 0], table[:, 2])
            for sx in (1, -1):
                k = big * (1.0 - 0.25 * f) * (0.8 if i % 2 else 1.05)
                g.crystal((sx * x, y + (1.2 if d > 0 else -0.6), z), (-sx * 0.16, d, 0.25), k, k * 0.36, piece, "FFF8E2", sides=4, tip=0.9, flat=True)
    row(t, 8.5, 31.5, 7, 1, "Mouth_teeth", 6.0)
    row(J, 6, 24.5, 6, -1, "Jaw_teeth", 5.4)
    for x in (-2.4, 0, 2.4):
        g.crystal((x, -9.2, 32.6), (0, 1, 0.3), 4.6, 1.5, "Mouth_teeth", "FFF8E2", sides=4, tip=0.9, flat=True)
        g.crystal((x * 0.8, 18.8, 25.8), (0, -1, 0.3), 4.0, 1.3, "Jaw_teeth", "FFF8E2", sides=4, tip=0.9, flat=True)
    # small burning eyes under heavy brows
    for sx in (1, -1):
        g.eye((sx * 12.0, -7.6, 16.5), 3.0, (sx, 0, 0), B, white="FFE27A", iris="FF8A1E", minr=3.6, bulge=3)
        g.tube([(sx * 11.6, -4.2, 18.2), (sx * 12.4, -7.4, 20.6), (sx * 11.4, -11.5, 21.6)], 1.15, "Body_brow", "5F7AA0")
        for i in range(4):  # gills
            z = -9 + i * 2.7
            g.fill(g.outer("^Body") & (np.abs(g.z - z - 0.12 * g.y) < 0.55) & (g.x * sx > 9) & (g.y > -8) & (g.y < 6), col="1E2A40", flat=True)
    # barnacles, and an old anchor that got stuck in its nose
    for p, r in (((-12.4, -7, 5), 1.7), ((-13.2, -4, 3), 1.3), ((9.2, -14.0, 12), 1.6), ((7.4, -15.6, 10), 1.2), ((-6.8, -14.6, 24), 1.3)):
        g.ball(p, r, "Body_barnacle", "E6DCC2", over=False)
        g.fill(g.pick("barnacle") & g.near((p[0] * 1.09, p[1] * 1.09, p[2]), r * 0.55), col="6E6250", flat=True)
    g.tube([(3, -15.4, 27.2), (3, -20.5, 25.4)], 0.62, "Body_anchor", "C98A3C")
    g.tube([(0.4, -18.4, 28.6), (1.2, -20.2, 26.4), (3, -21.0, 25.0), (4.8, -20.2, 25.0), (6.0, -18.4, 26.4)], 0.62, "Body_anchor", "C98A3C")


def crab(g):
    """Thief Crab: a striped burglar shirt, a black mask, and a sack with somebody's pearl"""
    B, RED = "Body", "F0562F"
    g.ball((0, 0, 2.1), (2.5, 1.8, 1.45), B, RED)
    b = g.pick(B)
    g.fill(b & (g.z > 3.0), col="FF7A48")
    low = b & (g.z < 1.75)
    g.fill(low, col="F6F6F6")
    g.fill(low & (np.floor(g.z / 0.4) % 2 == 0), col="26283A")
    # the mask, all round, with a knot behind
    g.fill(g.outer("^Body") & (g.z > 1.9) & (g.z < 3.1), "Body_mask", "1E2030")
    for sx in (1, -1):
        g.eye((sx * 1.05, 1.55, 2.5), 0.5, (0, 1, 0), B, minr=2.0, maxr=2.0)
        g.tube([(sx * 0.35, -1.75, 2.5), (sx * 1.2, -2.3, 2.1), (sx * 1.5, -2.5, 1.5)], 0.22, "Body_knot", "1E2030", over=False)
        g.tube([(sx * 0.5, 1.45, 3.2), (sx * 1.7, 1.2, 3.55)], 0.2, "Body_brow", "A82A16")
    g.fill(g.outer("^Body") & (g.y > 1) & (np.abs(g.x - 0.3) < 0.75) & (np.abs(g.z - 1.75 - np.where(g.x > 0.6, 0.2, 0)) < 0.12), col="5A1008", flat=True)
    # the sack on its back
    g.ball((0, -1.5, 3.95), (1.45, 1.2, 1.25), "Body_sack", "C99A5B")
    g.ball((0, -1.5, 5.15), (0.62, 0.62, 0.3), "Body_sack", "E0B878")
    g.fill(g.pick("sack") & (np.abs(g.z - 4.95) < 0.13), col="8A4B2A")
    g.fill(g.pick("sack") & (g.x > 0.35) & (g.z < 3.9) & (g.x < 1.05) & (g.z > 3.3), col="7FA4C9", flat=True)
    g.ball((-0.1, -1.4, 5.35), 0.42, "Body_pearl", "FFF0F6", flat=True)
    # claws and legs
    for sx, n in ((1, "R"), (-1, "L")):
        c = "Claw" + n
        g.tube([(sx * 2.1, 0.9, 1.9), (sx * 3.2, 1.3, 1.7), (sx * 3.4, 1.9, 2.3)], [0.32, 0.36, 0.4], c, "D8431F", over=False)
        big = 1.15 if sx > 0 else 0.95
        o = (sx * 3.3, 2.6, 3.1)
        g.ball(o, (0.95 * big, 0.62 * big, 1.05 * big), c, RED, over=False)
        g.clear(g.pick("^" + c) & (g.z > o[2]) & (np.abs(g.x - o[0]) < (g.z - o[2]) * 0.42 + 0.08))
        g.fill(g.pick("^" + c) & (g.z > o[2] + 0.55 * big), col="FFB27A")
        for i, y in enumerate((0.7, -0.2, -1.1)):
            g.tube([(sx * 1.7, y, 1.25), (sx * 2.9, y * 1.5 - 0.1, 1.55), (sx * 3.3, y * 1.9 - 0.2, 0.15)], [0.3, 0.28, 0.2], f"Leg{i + 1 if sx > 0 else i + 4}", "D8431F", over=False)
    g.clear(g.z < 0)


def queen(g):
    """Queen Jelly: a crowned jellyfish as big as a house. The bell is on top, eight arms hang down"""
    B = "Body"
    dome = [(12.2, 0), (12.6, 1.5), (12.4, 3), (11.6, 5), (10.0, 7.5), (7.8, 9.6), (5.0, 11.2), (2.5, 12), (0.6, 12.3)]
    p = np.array(dome)
    rad = np.interp(g.z, p[:, 1], p[:, 0], left=-1, right=-1)
    rib = np.abs(np.cos(8 * g.a))
    g.form(g.r <= rad, B, "B347E0")
    b = g.pick(B)
    g.gradient(b, 2, ["6A2BD0", "8E38DC", "C24FE6", "F07CEB", "FFB3EE"])
    g.fill(b & (rib < 0.24) & (g.z < 10.5), col="5520A8")
    # the hollow underneath, dark violet
    g.clear(b & (g.r < np.interp(g.z, [0, 3, 5.5, 7], [10.4, 9.6, 6.5, 0], right=-1)))
    g.fill(g.pick(B) & (g.r < np.interp(g.z, [0, 3, 5.5, 8.2], [11.1, 10.6, 7.8, 0], right=-1)), col="43188C")
    # a golden hem with lappets like petals, and pearls between them
    hem = g.form((g.r > 10.8) & (g.r < 13.1) & (g.z >= -0.5) & (g.z < 1.0), "Body_hem", "FFC93C")
    g.fill(hem & (g.z < 0), col="E09A20")
    low = -3.6 * np.abs(np.cos(4 * g.a)) ** 0.7
    lap = g.form((g.r > 11.0) & (g.r < 12.4) & (g.z < -0.5) & (g.z > low), "Body_lappet", "FF8FE0", over=False)
    g.fill(lap & (g.z < low + 1.1), col="FFE0F7")
    for i in range(8):
        a = (i + 0.5) * PI / 4
        g.ball((12.5 * math.sin(a), 12.5 * math.cos(a), -1.1), 0.95, "Body_pearl", "FFFDF4", flat=True)
    # glowing drops on the bell, not on the face
    for i in range(1, 8):
        a = i * PI / 4
        d = np.abs((g.a - a + PI) % (2 * PI) - PI) * g.r
        z = g.z - 4.9
        g.fill(g.outer("^Body$") & (d < np.where(z > 0, 1.35 - z * 0.62, np.sqrt(np.clip(1.9 - z * z, 0, 9)))) & (z > -1.4) & (z < 2.2), "Body_drop", "7DF9FF", mat=1)
    # the face
    for sx in (1, -1):
        g.eye((sx * 3.7, 11.4, 4.7), 1.75, (0, 1, 0), B, iris="7A2BE0", minr=3.4, bulge=2)
        for k, (dx, dz) in enumerate(((2.0, 1.5), (2.5, 0.4))):
            g.tube([(sx * (3.7 + dx * 0.8), 10.9, 5.0 + dz), (sx * (3.7 + dx * 1.3), 10.9, 5.6 + dz)], 0.3, "Body_lash", "2A0F55")
        g.tube([(sx * 2.4, 10.9, 6.9), (sx * 3.9, 10.4, 7.5), (sx * 5.4, 9.6, 7.1)], 0.42, "Body_brow", "4A1A96")
        s = g.outer("^Body$") & (g.y > 0)
        g.fill(s & (((g.x - sx * 6.0) / 1.0) ** 2 + ((g.z - 2.9) / 0.7) ** 2 < 1), col="FF6FB5", flat=True)
    s = g.outer("^Body$") & (g.y > 0)
    g.fill(s & (np.abs(g.x) < 1.6) & (np.abs(g.z - 2.6 - 0.28 * g.x ** 2) < 0.4), col="4A0F5E", flat=True)
    g.fill(s & (np.abs(g.x) < 0.8) & (np.abs(g.z - 2.1) < 0.3), col="FF5F8F", flat=True)
    # the crown
    ring = g.form((g.r > 4.3) & (g.r < 6.0) & (g.z > 9.6) & (g.z < 12.2), "Crown", "FFD23C")
    g.fill(ring & ((g.z < 10.7) | (g.z > 11.6)), col="F2A71E")
    for i in range(8):
        a = i * PI / 4
        s_, c = math.sin(a), math.cos(a)
        long = 5.2 if i % 2 == 0 else 2.6
        g.crystal((5.1 * s_, 5.1 * c, 12.0), (0.22 * s_, 0.22 * c, 1), long, 1.55 if i % 2 == 0 else 1.1, "Crown", "FFD23C", sides=4, tip=0.95)
        q = 1 + 0.045 * long
        g.ball((5.1 * s_ * q, 5.1 * c * q, 12.2 + long), 0.9 if i % 2 == 0 else 0.7, "Crown_orb", "FF4F8B" if i % 2 == 0 else "FFFDF4", flat=True)
        if i % 2 == 0:
            g.ball((5.9 * s_, 5.9 * c, 11.2), 0.7, "Crown_orb", "38E0E8", flat=True)
    # a thin veil and the frilly mouth arms
    g.form((np.abs(g.r - 9.7) < 0.36) & (g.z < 0) & (g.z > -5.5 - 1.4 * np.cos(8 * g.a)), "Body_veil", "FFC4F4", over=False, mat=2, flat=True)
    for i in range(3):
        a = i * PI * 2 / 3 + PI / 6
        pts, n = [], 13
        for k in range(n):
            f = k / (n - 1)
            w = 2.3 + 0.75 * math.sin(k * 1.35 + i * 1.6)
            pts.append((w * math.sin(a + 0.35 * f), w * math.cos(a + 0.35 * f), 6 - 21 * f))
        g.tube(pts, [1.55 - 0.95 * k / (n - 1) for k in range(n)], "Frill", "FFA6E6")
    f = g.pick("^Frill")
    g.gradient(f, 2, ["FFF3FC", "FFC4F0", "F58ADF", "B04AD0"])
    g.fill(f & g.outer("^Frill") & (np.floor(g.z / 1.86) % 3 == 0), col="FFFFFF")
    # one arm; the game gets eight of it
    n = 14
    pts = [(0.0, 8.3 + 0.95 * math.sin(k * 0.85) * min(1, k / 4), 1.5 - 25.5 * k / (n - 1)) for k in range(n)]
    g.tube(pts, [1.05 - 0.5 * k / (n - 1) for k in range(n)], "Arm1", "9A3FE0", over=False)
    m = g.pick("^Arm1")
    g.gradient(m, 2, ["7DF9FF", "C78BFF", "A548E8", "7A2FD0", "6A2BD0"])
    g.fill(m & (g.z < -6) & (np.floor(g.z / 1.86) % 3 == 0), col="F3D6FF")
    at = np.interp(-g.z, [-q[2] for q in pts], [q[1] for q in pts])
    band = (np.hypot(g.x, g.y - at) < 1.5) & (np.abs(g.z + 4.75) < 0.8)
    g.form(band, "Arm1_bangle", "FFC93C")


def jellystar(g):
    """Jelly Star: a wobbly pink star with a face; one saving bounce"""
    a = np.arctan2(g.x, g.z)
    r = np.hypot(g.x, g.z)
    edge = 1.12 + 0.44 * np.cos(5 * a)
    m = g.form((r < edge) & (np.abs(g.y) < 0.52 * np.sqrt(np.clip(1.08 - (r / edge) ** 2.4, 0, 1)) + 0.02), "Body", "FF5FB0", flat=True)
    g.fill(m & (r > edge - 0.17), "Body", "FFE76A", mat=1)
    g.fill(m & (g.z > 0.55) & (r < edge - 0.17) & (g.mat == 0), col="FF9CD2", flat=True)
    for sx in (1, -1):
        g.fill(g.outer("^Body$") & (g.mat == 0) & (g.y > 0) & (np.abs(g.x - sx * 0.36) < 0.13) & (np.abs(g.z - 0.12) < 0.24), col="2A1040", flat=True)
        g.fill(g.outer("^Body$") & (g.mat == 0) & (g.y > 0) & (np.abs(g.x - sx * 0.36 + 0.06) < 0.07) & (np.abs(g.z - 0.26) < 0.09), col="FFFFFF", flat=True)
    s = g.outer("^Body$") & (g.mat == 0) & (g.y > 0)
    g.fill(s & (np.abs(g.x) < 0.2) & (np.abs(g.z + 0.24 - np.abs(g.x) * 0.6) < 0.08), col="8C1458", flat=True)
    for sx in (1, -1):
        g.fill(s & (np.abs(g.x - sx * 0.62) < 0.1) & (np.abs(g.z + 0.17) < 0.07), col="FFB3D9", flat=True)


def serpent(g):
    """Current Serpent: the current itself with a head. Head, one body piece (the game gets eight) and a tail"""
    BACK, DARK, BELLY, FOAM, LIT = "12809E", "0C5674", "D4F7EA", "FFFFFF", "3FE3F2"

    def skin(m, y0):
        g.fill(m, col=BACK)
        g.fill(m & (g.z > 2.0), col=DARK)
        swirl = (g.y - y0 + 0.55 * g.z + 0.9 * np.sin(g.z * 1.1)) % 7.2
        g.fill(m & (swirl < 1.5) & (g.z > -1.7), col=LIT)
        g.fill(m & (swirl < 0.5) & (g.z > -1.7), col=FOAM)
        belly = m & (g.z < -1.55)
        g.fill(belly, col=BELLY)
        g.fill(belly & ((g.y - y0) % 1.8 < 0.46), col="8FD6CC")

    g.loft(1, [(0, 0, 0, 3.3, 3.3), (3, 0, 0.3, 4.7, 4.3), (6, 0, 0.5, 5.2, 4.3), (8.6, 0, 0.1, 4.0, 3.1), (11, 0, -0.2, 3.5, 2.5), (13, 0, -0.3, 2.8, 1.9), (13.9, 0, -0.3, 1.8, 1.2)], "Head", BACK)
    m = g.pick("Head")
    g.fill(m & (g.z > 2.4), col=DARK)
    g.fill(m & (g.z < -1.1), col=BELLY)
    g.fill(m & (np.abs(g.x) < 0.9) & (g.z > 0) & (g.y > 6), col=LIT)
    line = np.where(g.y < 6.0, -0.9 + 1.0 * np.clip((6.0 - g.y) / 2.4, 0, 1), -0.9)
    mouth(g, "Head", "Jaw", 3.4, 13.0, line, step=4 * g.h, tall=2)
    for sx, n in ((1, "R"), (-1, "L")):
        g.eye((sx * 4.5, 6.3, 2.1), 1.35, (sx, 0, 0), "Head", white="F4FFE0", iris="FFD21E", minr=2.8, bulge=2)
        g.tube([(sx * 3.4, 9.0, 2.7), (sx * 4.7, 7.2, 3.7), (sx * 4.7, 4.6, 4.5)], [0.7, 0.75, 0.55], "Head_brow", DARK)
        g.tube([(sx * 2.4, 3.6, 4.0), (sx * 3.5, 0.6, 6.4), (sx * 3.6, -2.6, 7.4), (sx * 3.2, -5.0, 7.2)], [0.95, 0.75, 0.55, 0.3], "Head_horn", "FFE9B0", over=False)
        g.fill(g.pick("horn") & (np.floor((g.y + 9) / 0.9) % 3 == 0), col="E0B660")
        g.ball((sx * 1.5, 12.7, 1.35), (0.75, 0.9, 0.6), "Head_nose", BACK, over=False)
        g.fill(g.outer("Head_nose") & g.near((sx * 1.6, 13.5, 1.5), 0.45), col="06303F", flat=True)
        g.fin((sx * 4.2, 2.3, 0.4), (sx, 0.55), 5.6, (-1.7, 1.7), (-6.2, -3.4), (0.8, 0.45), "Fin" + n, LIT, bend=1.0)
        f = g.pick("^Fin" + n)
        k = (g.y - 2.3) + (np.abs(g.x) - 4.2) * 0.75
        g.fill(f & (np.floor(k / 0.9 + 40) % 2 == 0), col=BACK)
        g.fill(f & (np.abs(g.x) > 8.4), col=FOAM)
        g.tube([(sx * 2.4, 11.8, -0.4), (sx * 4.6, 12.4, -1.4), (sx * 5.6, 10.6, -2.4), (sx * 6.2, 8.6, -2.0)], [0.4, 0.36, 0.3, 0.25], "Head_whisker", FOAM, over=False)
    for y, long in ((7.4, 2.0), (5.2, 2.9), (3.0, 3.6), (0.9, 3.2)):  # a comb of spray
        g.crystal((0, y, 3.7), (0, -0.75, 1), long, 0.8, "Head_comb", FOAM, sides=4, tip=0.9, over=False)
        g.fill(g.pick("comb") & (g.z < 5.1), col=LIT)
    # the body piece: from y = -10 to -19, it turns about y = -11
    g.loft(1, [(-19.4, 0, 0, 2.5, 2.5), (-18.4, 0, 0, 3.1, 3.1), (-15, 0, 0, 3.5, 3.5), (-11.4, 0, 0, 3.2, 3.2), (-10, 0, 0, 2.5, 2.5)], "Seg1", BACK)
    skin(g.pick("Seg1"), -19.4)
    g.fin((0, -14.6, 3.1), (0, 1), 3.4, (-2.6, 1.8), (-4.0, -2.9), (0.9, 0.45), "Seg1_fin", LIT, rim=FOAM)
    for sx in (1, -1):
        g.fin((sx * 3.1, -14.6, -0.9), (sx, -0.5), 1.9, (-1.4, 1.0), (-2.6, -1.6), (0.7, 0.45), "Seg1_side", DARK, rim=LIT)
    # the tail: from y = -22, it turns about y = -23
    g.loft(1, [(-38, 0, 0.6, 0.6, 0.8), (-34, 0, 0.3, 1.5, 1.7), (-28, 0, 0, 2.5, 2.6), (-23.4, 0, 0, 3.2, 3.2), (-22, 0, 0, 2.5, 2.5)], "Tail", BACK)
    skin(g.pick("Tail"), -22)
    g.fin((0, -27, 2.4), (0, 1), 2.4, (-2.2, 1.6), (-3.6, -2.4), (0.9, 0.45), "Tail_fin", LIT, rim=FOAM)
    for d in (1, -1):
        g.fin((0, -36.4, 0.5), (0, d), 6.0, (-1.8, 2.0), (-6.6, -4.6), (0.9, 0.45), "Tail_fluke", LIT, bend=1.2)
    f = g.pick("fluke")
    g.fill(f & (np.floor((g.y + np.abs(g.z - 0.5) * 0.8) / 0.9) % 3 == 0), col=BACK)
    g.fill(f & (np.abs(g.z - 0.5) > 4.6), col=FOAM)


SEG = 7.6  # studs from joint to joint
_place = {f"Seg{i}": ("Seg1", (0, 11 + 0.6 - (i - 1) * SEG, 0), 0) for i in range(1, 9)}
_place["Tail"] = ("Tail", (0, 23 + 0.6 - 8 * SEG, 0), 0)


def _wave(i):
    """how far the chain of the serpent swings in the picture"""
    a, x, y = 0.0, 0.0, 0.6
    for k in range(1, i + 1):
        a = 30 * math.sin(k * 0.9)
        if k < i:
            x += SEG * math.sin(math.radians(a))
            y -= SEG * math.cos(math.radians(a))
    rest = 0.6 - (i - 1) * SEG
    return a, (x, y - rest, 0)


_pose = {"Jaw": ((1, 0, 0), -24), "FinL": ((0, 1, 0), 20), "FinR": ((0, 1, 0), -20)}
for _i in range(1, 10):
    _a, _d = _wave(_i)
    _pose[f"Seg{_i}" if _i < 9 else "Tail"] = ((0, 0, 1), _a, _d)

MODELS = {
    "Slam Shark": {
        "paint": shark, "h": 0.32, "lo": (-8, -11, -6), "hi": (8, 9.4, 8), "view": (52, 12),
        "joints": {"Jaw": (0, 2.6, -0.7), "FinL": (-2.7, 0.8, -1.1), "FinR": (2.7, 0.8, -1.1), "Tail": (0, -5.2, 0.3)},
        "pose": {"Jaw": ((1, 0, 0), -28), "FinL": ((0, 1, 0), 28), "FinR": ((0, 1, 0), -28), "Tail": ((0, 0, 1), 26)},
    },
    "Mega Jaw": {
        "paint": megajaw, "h": 0.72, "lo": (-17, -23, -12), "hi": (17, 22, 38), "view": (38, 16),
        "joints": {"Jaw": (0, 10, 1)}, "pose": {"Jaw": ((1, 0, 0), 24)}, "tris": 17500,
    },
    "Thief Crab": {
        "paint": crab, "h": 0.2, "lo": (-5, -4, 0), "hi": (5, 4, 6.4), "pivot": (0, 0, 2), "tris": 6000, "view": (24, 16),
        "joints": {"ClawL": (-2.1, 0.9, 1.9), "ClawR": (2.1, 0.9, 1.9), **{f"Leg{i + 1}": (1.8, y, 1.3) for i, y in enumerate((0.7, -0.2, -1.1))}, **{f"Leg{i + 4}": (-1.8, y, 1.3) for i, y in enumerate((0.7, -0.2, -1.1))}},
        "pose": {"ClawL": ((0, 1, 0), -30), "ClawR": ((0, 1, 0), 30), "Leg2": ((0, 1, 0), -25), "Leg4": ((0, 1, 0), 25), "Leg6": ((0, 1, 0), 25)},
    },
    "Queen Jelly": {
        "paint": queen, "h": 0.62, "lo": (-14, -14, -25), "hi": (14, 14, 18.5), "clear": 45, "tris": 17500, "view": (22, 6),
        "joints": {"Arm1": (0, 8.3, 0.5)}, "place": {f"Arm{i + 1}": ("Arm1", (0, 0, 0), 22.5 + 45 * i) for i in range(8)},
        "pose": {f"Arm{i + 1}": ((1, 0, 0), 32 if i % 2 else 14) for i in range(8)}, "tones": {"grain": 0.4},
    },
    "Jelly Star": {"paint": jellystar, "h": 0.105, "lo": (-1.8, -0.8, -1.8), "hi": (1.8, 0.8, 1.8), "tones": {"calm": 0.8}, "view": (20, 8)},
    "Current Serpent": {
        "paint": serpent, "h": 0.45, "lo": (-11, -45, -7), "hi": (11, 14.5, 9), "tris": 17500, "view": (52, 24), "place": _place,
        "joints": {"Head": (0, 0, 0), "Jaw": (0, 3.6, -0.6), "FinL": (-4.2, 2.3, 0.4), "FinR": (4.2, 2.3, 0.4), "Seg1": (0, -11, 0), "Tail": (0, -23, 0)}, "pose": _pose, "pose_view": (40, 34),
    },
}
