"""Fish batch 3: the 138 expansion fish (roster in fish_roster3.json). Run one chunk at a time:
    blender -b -P fish_batch3.py -- <chunk 1-4>
Each fish is built from an archetype (fish, shark, whale, eel, ray, puffer, jelly, octopus, crab,
lobster, star, seahorse, turtle). Its proportions, fins and skin pattern are seeded from its name,
so no two look the same. Exports assets/models/FishBatch3_<chunk>.glb and a labelled preview sheet
assets/previews/FishBatch3_<chunk>_sheet.png.
"""
import json
import math
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sflib as L

L.reset_scene()
import fishgen as G  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
CHUNK = int(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else 1
PER_CHUNK = 35
SPACING = 16.0
TAU = 2 * math.pi

roster = json.load(open(os.path.join(HERE, "fish_roster3.json")))
todo = roster[(CHUNK - 1) * PER_CHUNK: CHUNK * PER_CHUNK]
built = []


def hx(h):
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def eye_at(f, pos, out, size, white=(250, 250, 250), pupil=(20, 20, 25), neon=False):
    out = Vector(out).normalized()
    rot = out.to_track_quat("Z", "Y").to_matrix()
    pos = Vector(pos)
    f.add("Eye", L.ellipsoid("tmp", pos, (size, size, size * 0.55), G.GREY, segments=10, rings=6, rot=rot), white)
    f.add("Pupil", L.ellipsoid("tmp", pos + out * size * 0.42, (size * 0.6, size * 0.6, size * 0.3), G.GREY, segments=8, rings=5, rot=rot), pupil, neon=neon)


def chain_add(f, prefix, pts, radii, rgb, flat=1.0, segs=8):
    objs = L.chain("tmp", pts, radii, G.GREY, segments=segs, flat=flat)
    for k, o in enumerate(objs):
        f.add(f"{prefix}_{k}", o, rgb)


def profile(r, length, h, wr, peak=None, blunt=None):
    peak = peak if peak is not None else r.uniform(0.5, 0.68)
    blunt = blunt if blunt is not None else r.uniform(0.25, 0.5)
    w = h * wr
    return G.Body(length, [
        (0, 0.18 * h, 0.18 * w, 0),
        (0.15, 0.42 * h, 0.42 * w, 0),
        (peak - 0.18, 0.9 * h, 0.9 * w, 0.02 * h),
        (peak, h, w, 0.03 * h),
        (0.86, 0.75 * h, 0.75 * w, 0),
        (0.96, blunt * h, blunt * w, -0.03 * h),
        (1, 0.04, 0.04, -0.04 * h),
    ])


def pattern(f, r, b, kind, c2, c3):
    """Skin markings on a lofted body."""
    if kind == "bands":
        n = r.randint(2, 4)
        for i in range(n):
            t = 0.15 + (0.7 * (i + 0.5) / n)
            w = r.uniform(0.04, 0.08)
            G.band(f, b, t - w / 2 - 0.01, t + w / 2 + 0.01, shade(c3, 0.45), grow=1.02, segs=12)
            G.band(f, b, t - w / 2, t + w / 2, c3, grow=1.035, segs=12)
    elif kind == "spots":
        for i in range(r.randint(7, 13)):
            t = r.uniform(0.12, 0.85)
            a = r.uniform(0.2, math.pi - 0.2) * (1 if r.random() < 0.5 else -1) + (0 if r.random() < 0.7 else math.pi)
            p = b.point(t, a, 1.0)
            s = r.uniform(0.04, 0.08) * b.at(t)[0] / 0.3
            piece = G.seg_of(t, b)
            nm = f"{piece}_spots" if piece != "Head" else "HeadSpots"
            f.add(nm, L.ellipsoid("tmp", p, (s, s, s), G.GREY, segments=8, rings=5), c3)
    elif kind == "stripe":
        for a0, a1 in ((math.radians(-12), math.radians(12)), (math.radians(168), math.radians(192))):
            for t0, t1 in ((0.08, 0.38), (0.38, 0.58), (0.58, 0.9)):
                G.band(f, b, t0, t1, c3, grow=1.025, a0=a0, a1=a1, segs=3)
    elif kind == "saddle":
        for i in range(r.randint(2, 3)):
            t = 0.2 + i * 0.25 + r.uniform(-0.03, 0.03)
            G.band(f, b, t, t + 0.1, c3, grow=1.03, a0=math.radians(40), a1=math.radians(140), segs=6)
    elif kind == "mask":
        G.band(f, b, 0.8, 0.9, c3, grow=1.035, segs=12)
        G.band(f, b, 0.03, 0.12, c2, grow=1.03, segs=12)
    elif kind == "chevron":
        for i in range(5):
            t = 0.2 + i * 0.12
            G.band(f, b, t, t + 0.03, c3, grow=1.03, a0=math.radians(20), a1=math.radians(160), segs=6)


def fin_rgb(r, c1, c2, c3):
    return r.choice([c2, c3, mix(c1, c3, 0.5), shade(c1, 0.75)])


# ----------------------------------------------------------------------------- archetypes
def build_fish(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    tall = sp in ("Angelfish", "Blue Tang")
    length = r.uniform(1.6, 2.4) * (1.25 if sp in ("Swordfish", "Sardine") else 1)
    h = r.uniform(0.26, 0.42) * (1.5 if tall else 1) * (1.2 if sp in ("Giant Grouper", "Clockwork Carp") else 1)
    wr = r.uniform(0.45, 0.6) if tall else r.uniform(0.6, 0.85)
    b = profile(r, length, h, wr)
    two = r.random() < 0.55
    G.body_pieces(f, b, c1, c2 if two else None, segs=14)
    pattern(f, r, b, r.choice(["bands", "spots", "stripe", "saddle", "mask", "chevron", "spots", "bands"]), c2, c3)
    fr = fin_rgb(r, c1, c2, c3)
    tail = "fancy" if sp == "Goldfish" else r.choice(["fork", "round", "fan", "sickle", "fork"])
    G.tail_fin(f, b, fr, tail, r.uniform(0.4, 0.7) * length / 2, r.uniform(0.35, 0.6) * (1.3 if tall else 1))
    G.dorsal_fin(f, b, fr, r.uniform(0.25, 0.35), r.uniform(0.55, 0.65), h * r.uniform(0.6, 1.4) * (1.8 if tall else 1), r.choice(["round", "tall", "sail"]))
    G.anal_fin(f, b, fr, 0.22, 0.38, h * r.uniform(0.4, 0.8) * (1.8 if tall else 1), r.choice(["round", "tall"]))
    G.pectorals(f, b, fr, 0.66, r.uniform(0.22, 0.36), r.uniform(0.15, 0.24))
    glow = sp in ("Dragonfish", "Barreleye Fish", "Star Guppy", "Comet Minnow", "Glitch Fish") or d["world"] > 1
    G.eyes(f, b, 0.86, h * r.uniform(0.22, 0.32), zfrac=0.3, pupil=c3 if glow else (20, 20, 25))
    if sp == "Swordfish":
        nose = Vector((0, b.y(1.0), b.at(1.0)[2]))
        f.add("Sword", L.tube("tmp", nose - Vector((0, 0.1, 0)), nose + Vector((0, length * 0.45, 0)), 0.05, 0.008, G.GREY, segments=8, flat=0.55), shade(c1, 0.6))
    if sp == "Lionfish":
        for i in range(8):
            t = 0.3 + i * 0.06
            base = Vector((0, b.y(t), b.top(t) - 0.03))
            piece = G.seg_of(t, b)
            f.add(f"{piece}_rays" if piece != "Head" else "HeadRays", L.tube("tmp", base, base + Vector((0, -0.15, 0.6 - abs(i - 3) * 0.05)), 0.02, 0.005, G.GREY, segments=5), c3 if i % 2 else c2)
    if sp in ("Anglerfish", "Thousand-Eye Angler", "Dragonfish"):
        root = Vector((0, b.y(0.85), b.top(0.85)))
        tip = root + Vector((0, 0.45, 0.35))
        f.add("Lure", L.tube("tmp", root, tip, 0.025, 0.012, G.GREY, segments=5), shade(c1, 0.7))
        f.add("LureGlow", L.ellipsoid("tmp", tip, (0.08, 0.08, 0.08), G.GREY, segments=8, rings=5), c2, neon=True)
    if sp == "Giant Catfish":
        for side in (1, -1):
            p0 = Vector((side * 0.06, b.y(0.97), b.at(0.97)[2] - 0.03))
            f.add("Whiskers", L.tube("tmp", p0, p0 + Vector((side * 0.35, 0.15, -0.2)), 0.02, 0.006, G.GREY, segments=5), c3)
    if glow:
        for i in range(r.randint(4, 7)):
            t = 0.15 + i * 0.11
            p = b.point(t, math.radians(-30), 1.02)
            p2 = b.point(t, math.radians(210), 1.02)
            piece = G.seg_of(t, b)
            nm = f"{piece}_glow" if piece != "Head" else "HeadGlow"
            for q in (p, p2):
                f.add(nm, L.ellipsoid("tmp", q, (0.03, 0.04, 0.03), G.GREY, segments=6, rings=4), c2, neon=True)


def build_shark(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    length = r.uniform(2.6, 3.2)
    h = r.uniform(0.32, 0.42) * (1.25 if sp in ("Megamouth Shark", "Basking Shark") else 1)
    b = G.Body(length, [(0, 0.08, 0.07, 0), (0.15, 0.4 * h, 0.36 * h, 0), (0.45, h, 0.85 * h, 0.03), (0.7, h, 0.85 * h, 0.03), (0.88, 0.72 * h, 0.64 * h, 0), (1, r.uniform(0.06, 0.25) * h, 0.14 * h, 0.04)])
    G.body_pieces(f, b, c1, c2, segs=14)
    pattern(f, r, b, r.choice(["spots", "stripe", "saddle", "chevron", "bands"]), c2, c3)
    G.dorsal_fin(f, b, c1, 0.5, 0.66, r.uniform(0.6, 0.95), "tall", name="Head_dorsal")
    G.dorsal_fin(f, b, c1, 0.14, 0.2, 0.18, "tall")
    G.anal_fin(f, b, c1, 0.12, 0.2, 0.15, "tall")
    G.pectorals(f, b, c1, 0.66, r.uniform(0.55, 0.8), 0.28)
    G.tail_fin(f, b, c1, "shark", r.uniform(0.8, 1.1), r.uniform(0.7, 0.95))
    hh, hw, zc = b.at(0.87)
    for side in (1, -1):
        eye_at(f, (side * hw * 0.82, b.y(0.87), zc + hh * 0.3), (side, 0.2, 0), 0.055, white=(30, 30, 35), pupil=c3, neon=d["rarity"] in ("Mythic", "Secret"))
        for k in range(4):
            t = 0.73 - k * 0.025
            h2, w2, z2 = b.at(t)
            f.add("Gills", L.box("tmp", (side * w2 * 0.98, b.y(t), z2 - h2 * 0.05), (0.02, 0.025, h2 * 0.55), G.GREY), shade(c1, 0.55))
    mc = Vector((0, b.y(0.92), b.bottom(0.92) + 0.1))
    f.add("Mouth", L.ellipsoid("tmp", mc, (0.16, 0.08, 0.05), G.GREY, segments=10, rings=5), (60, 15, 20))
    if sp == "Hammerhead Shark":
        f.add("Hammer", L.ellipsoid("tmp", (0, b.y(1.0), b.at(0.97)[2]), (0.75, 0.15, 0.07), G.GREY, segments=16, rings=6), c1)
    if sp == "Goblin Shark":
        nose = Vector((0, b.y(1.0), b.at(1.0)[2] + 0.05))
        f.add("Snout", L.tube("tmp", nose - Vector((0, 0.1, 0)), nose + Vector((0, 0.55, 0.05)), 0.12, 0.03, G.GREY, segments=8, flat=0.5), c1)


def build_whale(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    length = r.uniform(2.6, 3.2)
    h = r.uniform(0.42, 0.55)
    b = G.Body(length, [(0, 0.06, 0.08, 0), (0.18, 0.4 * h, 0.4 * h, 0), (0.5, h, 0.95 * h, 0.02), (0.75, h, 0.95 * h, 0.04), (0.92, 0.75 * h, 0.75 * h, 0.04), (1, 0.35 * h, 0.35 * h, 0.02)], spine="SpineV1")
    G.body_pieces(f, b, c1, c2, segs=14)
    pattern(f, r, b, r.choice(["spots", "saddle", "mask", "chevron"]), c2, c3)
    G.flukes(f, b, c1, r.uniform(0.5, 0.7), r.uniform(1.1, 1.5))
    if sp != "Narwhal" or r.random() < 0.5:
        G.dorsal_fin(f, b, c1, 0.35, 0.48, r.uniform(0.15, 0.5), r.choice(["round", "tall"]))
    G.pectorals(f, b, c1, 0.72, r.uniform(0.4, 0.6), 0.22)
    hh, hw, zc = b.at(0.86)
    for side in (1, -1):
        eye_at(f, (side * hw * 0.85, b.y(0.86), zc - hh * 0.05), (side, 0.15, 0), 0.06, pupil=c3 if d["world"] > 1 else (20, 20, 25), neon=d["world"] > 1)
    if sp == "Narwhal":
        base = Vector((0, b.y(1.0) - 0.05, b.at(1.0)[2] + 0.05))
        f.add("Horn", L.tube("tmp", base, base + Vector((0, 1.2, 0.18)), 0.07, 0.008, G.GREY, segments=8), c3)
    if d["world"] > 1 or sp in ("Crystal Whale", "Galaxy Whale"):
        for i in range(14):
            t = r.uniform(0.15, 0.9)
            p = b.point(t, r.uniform(0.3, math.pi - 0.3), 1.01)
            piece = G.seg_of(t, b)
            f.add(f"{piece}_stars" if piece != "Head" else "HeadStars", L.ellipsoid("tmp", p, (0.035, 0.035, 0.035), G.GREY, segments=6, rings=4), c3, neon=True)


def build_eel(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    nseg = 9
    splits = [1.0] + [0.88 - i * (0.88 / nseg) for i in range(nseg)] + [0.0]
    splits = sorted(set(round(s, 4) for s in splits), reverse=True)
    length = r.uniform(3.2, 4.4)
    h = r.uniform(0.12, 0.2) * (1.3 if sp in ("Leviathan", "Koi Dragon", "Loch Ness Monster") else 1)
    b = G.Body(length, [(0, 0.04, 0.03, 0), (0.2, 0.7 * h, 0.6 * h, 0), (0.5, h, 0.85 * h, 0), (0.8, h, 0.85 * h, 0), (0.95, 0.85 * h, 0.8 * h, 0.01), (1, 0.3 * h, 0.3 * h, -0.01)], splits=splits)
    G.body_pieces(f, b, c1, c2, segs=12)
    kind = r.choice(["bands", "spots", "saddle", "chevron"])
    if kind == "bands":
        for i in range(r.randint(5, 9)):
            t = 0.08 + i * 0.09
            G.band(f, b, t, t + 0.03, c3, grow=1.03, segs=10)
    else:
        pattern(f, r, b, kind, c2, c3)
    cuts = sorted({0.04, 0.85, *[s for s in b.splits if 0.04 < s < 0.85]})
    finc = fin_rgb(r, c1, c2, c3)
    for t0, t1 in zip(cuts, cuts[1:]):
        G.dorsal_fin(f, b, finc, t0 + 0.004, t1 - 0.004, h * r.uniform(0.4, 0.8))
    G.tail_fin(f, b, finc, r.choice(["round", "fan"]), 0.3, 0.2)
    hh, hw, zc = b.at(0.94)
    glow = d["rarity"] in ("Legendary", "Mythic", "Secret") or d["world"] > 1
    for side in (1, -1):
        eye_at(f, (side * hw * 0.8, b.y(0.95), zc + hh * 0.35), (side, 0.3, 0.1), max(0.04, h * 0.3), pupil=c3 if glow else (20, 20, 25), neon=glow)
    if sp in ("Leviathan", "Koi Dragon") or d["rarity"] in ("Mythic", "Secret"):
        for side in (1, -1):
            root = Vector((side * hw * 0.6, b.y(0.92), zc + hh * 0.7))
            f.add("Horns", L.tube("tmp", root, root + Vector((side * 0.15, -0.4, 0.3)), 0.045, 0.006, G.GREY, segments=6), c3)
    if sp == "Koi Dragon":
        for side in (1, -1):
            p0 = Vector((side * 0.05, b.y(0.99), zc))
            f.add("Whiskers", L.tube("tmp", p0, p0 + Vector((side * 0.45, 0.1, -0.15)), 0.02, 0.006, G.GREY, segments=5), c3)
        G.pectorals(f, b, c3, 0.82, 0.3, 0.2)
    if sp == "Loch Ness Monster":
        for t in (0.75, 0.3):
            hh2, hw2, zc2 = b.at(t)
            for side in (1, -1):
                f.add("Fin_flipper", G.side_fin(Vector((side * hw2, b.y(t), zc2 - hh2 * 0.5)), 0.45, 0.25, math.radians(-20), math.radians(-15), side), shade(c1, 0.8))


def build_ray(f, r, d, c1, c2, c3):
    span = r.uniform(1.4, 2.0)
    length = r.uniform(1.0, 1.4)
    b = G.Body(length, [(0, 0.03, 0.08, 0), (0.3, 0.1, 0.3, 0), (0.6, 0.13, 0.35, 0), (0.9, 0.09, 0.25, 0), (1, 0.03, 0.08, 0)], splits=[1.0, 0.0])
    G.body_pieces(f, b, c1, c2, segs=12)
    for side, wid in ((1, 1), (-1, 2)):
        tipy = r.uniform(-0.25, 0.05)
        inner = [(side * 0.28, -0.35, 0), (side * 0.32, 0.4, 0), (side * span * 0.28, 0.2, 0), (side * span * 0.25, -0.25, 0)]
        outer = [(side * span * 0.25, -0.25, 0), (side * span * 0.28, 0.2, 0), (side * span * 0.5, tipy, 0), (side * span * 0.42, tipy - 0.08, 0)]
        f.add(f"Wing{wid}_0", L.plate("tmp", inner, 0.07, G.GREY), c1)
        f.add(f"Wing{wid}_1", L.plate("tmp", outer, 0.05, G.GREY), c1)
        for k in range(r.randint(2, 4)):
            p = (side * r.uniform(0.35, span * 0.4), r.uniform(-0.15, 0.2), 0.04)
            f.add(f"Wing{wid}_0" if abs(p[0]) < span * 0.25 else f"Wing{wid}_1", L.ellipsoid("tmp", p, (0.06, 0.06, 0.02), G.GREY, segments=8, rings=4), c3, neon=d["world"] > 1)
    f.add("Tail", L.tube("tmp", (0, b.y(0.02), 0), (0, b.y(0.02) - r.uniform(0.6, 1.1), 0), 0.04, 0.008, G.GREY, segments=6), shade(c1, 0.7))
    for side in (1, -1):
        eye_at(f, (side * 0.15, b.y(0.85), 0.08), (side * 0.5, 0.2, 1), 0.05)
    if d["sprite"] in ("Manta Ray", "Mirror Manta"):
        for side in (1, -1):
            f.add("Horns", L.tube("tmp", (side * 0.18, b.y(0.95), 0), (side * 0.2, b.y(1.0) + 0.25, -0.03), 0.05, 0.03, G.GREY, segments=6, flat=0.5), c1)


def build_puffer(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    rx, ry, rz = r.uniform(0.45, 0.6), r.uniform(0.5, 0.7), r.uniform(0.45, 0.6)
    if sp == "Cube Puffer":
        f.add("Head", L.box("tmp", (0, 0, 0), (rx * 1.6, ry * 1.8, rz * 1.6), G.GREY), c1)
    else:
        f.add("Head", L.ellipsoid("tmp", (0, 0, 0), (rx, ry, rz), G.GREY, segments=16, rings=10), c1)
        f.add("Belly", L.ellipsoid("tmp", (0, 0.03, -rz * 0.25), (rx * 0.92, ry * 0.9, rz * 0.8), G.GREY, segments=14, rings=8), c2)
    if sp == "Pufferfish":
        G.spikes(f, (0, 0, 0), (rx, ry, rz), c3, count=r.randint(28, 46), length=r.uniform(0.08, 0.15), rng=r)
    for i in range(r.randint(5, 10)):
        a, z = r.uniform(0, TAU), r.uniform(-0.3, 0.8)
        p = (math.cos(a) * rx * 0.97 * math.sqrt(1 - z * z), math.sin(a) * ry * 0.97 * math.sqrt(1 - z * z), z * rz)
        if p[1] < ry * 0.6:
            f.add("Spots", L.ellipsoid("tmp", p, (0.06, 0.06, 0.06), G.GREY, segments=6, rings=4), c3 if sp != "Pufferfish" else shade(c1, 0.6))
    tailc = fin_rgb(r, c1, c2, c3)
    f.add("Spine1_0", G.fin_plate([(-ry + 0.05, 0.05), (-ry - 0.35, 0.28), (-ry - 0.3, 0), (-ry - 0.35, -0.28), (-ry + 0.05, -0.05)]), tailc)
    G.dorsal_fin if False else None
    for side in (1, -1):
        f.add("Fin_pectoral", G.side_fin(Vector((side * rx * 0.9, ry * 0.2, -0.05)), 0.22, 0.18, math.radians(-35), math.radians(-20), side), tailc)
        if sp == "Cube Puffer":
            eye_at(f, (side * rx * 0.4, ry * 0.92, rz * 0.3), (side * 0.3, 1, 0.1), r.uniform(0.1, 0.14))
        else:
            eye_at(f, (side * rx * 0.6, ry * 0.75, rz * 0.35), (side * 0.6, 1, 0.2), r.uniform(0.09, 0.14))
    f.add("Mouth", L.ellipsoid("tmp", (0, ry * 0.98, -rz * 0.15), (0.07, 0.04, 0.05), G.GREY, segments=8, rings=4), shade(c1, 0.5))


def build_jelly(f, r, d, c1, c2, c3):
    R = r.uniform(0.6, 0.8)
    H = R * r.uniform(0.6, 1.0)
    prof = [(R * math.sin(a), H * math.cos(a)) for a in [math.radians(x) for x in range(0, 100, 10)]]
    f.add("Head", L.lathe("tmp", list(reversed([(0.001, H)] + prof[1:])), G.GREY, segments=16), c1, glass=True)
    f.add("Head", L.ellipsoid("tmp", (0, 0, H * 0.35), (R * 0.45, R * 0.45, H * 0.4), G.GREY, segments=12, rings=6), c2, neon=True)
    n = r.choice([5, 6, 7, 8])
    for i in range(n):
        a = TAU * i / n + r.uniform(-0.1, 0.1)
        x, y = math.cos(a) * R * 0.6, math.sin(a) * R * 0.6
        ln = r.uniform(1.0, 1.8)
        pts = [(x, y, 0.05)] + [(x * (1 - k * 0.1) + r.uniform(-0.08, 0.08), y * (1 - k * 0.1) + r.uniform(-0.08, 0.08), -ln * k / 4) for k in range(1, 5)]
        chain_add(f, f"Arm{i + 1}", pts, [0.05, 0.04, 0.03, 0.02, 0.008], c3 if i % 2 else c2, segs=6)
    for i in range(10):
        a = TAU * i / 10
        f.add("Rim", L.ellipsoid("tmp", (math.cos(a) * R * 0.98, math.sin(a) * R * 0.98, 0.04), (0.05, 0.05, 0.05), G.GREY, segments=6, rings=4), c3, neon=True)
    if d["sprite"] == "Eye of the Void":
        eye_at(f, (0, R * 0.55, H * 0.45), (0, 1, 0.3), R * 0.35, white=(255, 255, 255), pupil=c2, neon=True)


def build_octopus(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    squid = sp in ("Giant Squid", "Eyeball Squid", "Giant Cuttlefish")
    if squid:
        mant = r.uniform(0.9, 1.4)
        f.add("Head", L.ellipsoid("tmp", (0, 0, mant * 0.55), (0.35, 0.35, mant * 0.7), G.GREY, segments=14, rings=10), c1)
        for side in (1, -1):
            f.add("Fin_side", L.plate("tmp", [(side * 0.25, 0, mant * 1.0), (side * 0.6, 0, mant * 0.95), (side * 0.25, 0, mant * 0.5)], 0.04, G.GREY), c2)
        top = 0.0
    else:
        hr = r.uniform(0.45, 0.6)
        hz = hr * r.uniform(1.0, 1.3)
        f.add("Head", L.ellipsoid("tmp", (0, -0.05, 0.45), (hr, hr * 1.05, hz), G.GREY, segments=16, rings=10), c1)
        top = 0.0
    if squid:
        cx, cy, cz, ax, ay, az = 0, 0, mant * 0.55, 0.35, 0.35, mant * 0.7
    else:
        cx, cy, cz, ax, ay, az = 0, -0.05, 0.45, hr, hr * 1.05, hz
    for i in range(r.randint(6, 12)):
        a, el = r.uniform(0, TAU), r.uniform(-0.2, 1.1)
        p = (cx + math.cos(a) * math.cos(el) * ax, cy + math.sin(a) * math.cos(el) * ay, cz + math.sin(el) * az)
        f.add("HeadSpots", L.ellipsoid("tmp", p, (0.06, 0.06, 0.06), G.GREY, segments=6, rings=4), c3)
    n = 8
    for i in range(n):
        a = TAU * i / n + math.pi / 8
        ln = r.uniform(0.9, 1.3) * (1.3 if squid else 1)
        curl = r.uniform(0.2, 0.5)
        pts = []
        for k in range(5):
            u = k / 4
            rr = 0.25 + ln * u * (0.4 if squid else 0.85)
            pts.append((math.cos(a + curl * u) * rr, math.sin(a + curl * u) * rr, top - ln * u * (0.9 if squid else 0.35) + 0.05))
        chain_add(f, f"Arm{i + 1}", pts, [0.12, 0.09, 0.07, 0.045, 0.015], c1 if i % 2 else mix(c1, c2, 0.3), segs=7)
    eyesize = 0.22 if sp == "Eyeball Squid" else 0.11
    for side in (1, -1):
        eye_at(f, (side * 0.28, 0.33, 0.35 if squid else 0.4), (side * 0.7, 1, 0.1), eyesize, pupil=(20, 20, 25) if d["world"] == 1 else c3, neon=d["world"] > 1)


def build_crab(f, r, d, c1, c2, c3):
    sp = d["sprite"]
    bw, bl, bh = r.uniform(0.55, 0.75), r.uniform(0.4, 0.55), r.uniform(0.22, 0.32)
    if sp == "Giant Isopod":
        for k in range(7):
            y = 0.5 - k * 0.16
            f.add("Head" if k < 2 else f"Spine1_{min(3, (k - 2) // 2)}", L.ellipsoid("tmp", (0, y, 0.1), (0.45 - abs(k - 3) * 0.03, 0.11, 0.22), G.GREY, segments=12, rings=6), c1 if k % 2 else c2)
    else:
        f.add("Head", L.ellipsoid("tmp", (0, 0, 0.2), (bw, bl, bh), G.GREY, segments=16, rings=8), c1)
        for i in range(r.randint(3, 7)):
            f.add("Spots", L.ellipsoid("tmp", (r.uniform(-bw, bw) * 0.6, r.uniform(-bl, bl) * 0.6, 0.2 + bh * 0.9), (0.06, 0.06, 0.03), G.GREY, segments=6, rings=4), c3)
    legl = r.uniform(0.6, 0.8) * (1.8 if sp == "Japanese Spider Crab" else 1)
    for side in (1, -1):
        for k in range(3 if sp != "Giant Isopod" else 4):
            y = 0.2 - k * 0.22
            p0 = (side * bw * 0.85, y, 0.15)
            chain_add(f, f"Leg{(k + 1) + (0 if side > 0 else 4)}", [p0, (side * (bw + legl * 0.5), y - 0.05, 0.3), (side * (bw + legl), y - 0.1, -0.2)], [0.06, 0.045, 0.02], c2, segs=6)
        if sp != "Giant Isopod":
            sh = Vector((side * bw * 0.7, bl * 0.8, 0.2))
            el = sh + Vector((side * 0.3, 0.35, 0.05))
            f.add("Claw", L.tube("tmp", sh, el, 0.08, 0.07, G.GREY, segments=8), c1)
            cs = r.uniform(0.16, 0.24) * (1.4 if side > 0 and r.random() < 0.4 else 1)
            f.add("Claw", L.ellipsoid("tmp", el + Vector((0, cs * 0.8, 0)), (cs * 0.7, cs, cs * 0.55), G.GREY, segments=10, rings=6), c3)
            f.add("Eye", L.tube("tmp", (side * 0.15, bl * 0.8, 0.3), (side * 0.18, bl * 0.9, 0.55), 0.03, 0.03, G.GREY, segments=6), c1)
            eye_at(f, (side * 0.18, bl * 0.92, 0.58), (side * 0.3, 1, 0.3), 0.07)
        else:
            eye_at(f, (side * 0.3, 0.6, 0.2), (side, 0.5, 0.2), 0.06)


def build_lobster(f, r, d, c1, c2, c3):
    f.add("Head", L.ellipsoid("tmp", (0, 0.35, 0.15), (0.25, 0.45, 0.2), G.GREY, segments=14, rings=8), c1)
    for k in range(4):
        y = -0.15 - k * 0.2
        f.add(f"Spine1_{k}", L.ellipsoid("tmp", (0, y, 0.12 - k * 0.02), (0.22 - k * 0.03, 0.13, 0.15 - k * 0.02), G.GREY, segments=12, rings=6), c1 if k % 2 == 0 else mix(c1, c3, 0.4))
    f.add("Spine1_3", G.fin_plate([(-0.85, 0.05), (-1.2, 0.0), (-0.85, -0.05)], x=0).copy() if False else L.plate("tmp", [(-0.25, -0.85, 0.05), (0.25, -0.85, 0.05), (0.3, -1.15, 0.02), (-0.3, -1.15, 0.02)], 0.04, G.GREY), c2)
    for side in (1, -1):
        p0 = Vector((side * 0.12, 0.75, 0.2))
        f.add("Antenna", L.tube("tmp", p0, p0 + Vector((side * 0.5, 0.9, 0.3)), 0.025, 0.005, G.GREY, segments=5), c3)
        sh = Vector((side * 0.2, 0.55, 0.1))
        el = sh + Vector((side * 0.3, 0.35, 0))
        f.add("Claw", L.tube("tmp", sh, el, 0.07, 0.06, G.GREY, segments=8), c1)
        f.add("Claw", L.ellipsoid("tmp", el + Vector((side * 0.05, 0.25, 0)), (0.13, 0.25, 0.09), G.GREY, segments=10, rings=6), c3)
        for k in range(3):
            y = 0.3 - k * 0.15
            chain_add(f, f"Leg{k + 1 + (0 if side > 0 else 3)}", [(side * 0.2, y, 0.05), (side * 0.45, y, 0.0), (side * 0.55, y - 0.05, -0.25)], [0.035, 0.025, 0.012], c2, segs=5)
        eye_at(f, (side * 0.1, 0.8, 0.3), (side * 0.4, 1, 0.3), 0.06)


def build_star(f, r, d, c1, c2, c3):
    f.add("Head", L.ellipsoid("tmp", (0, 0, 0), (0.3, 0.3, 0.12), G.GREY, segments=14, rings=6), c1)
    arms = r.choice([5, 5, 6])
    ln = r.uniform(0.7, 1.0)
    for i in range(arms):
        a = TAU * i / arms + math.pi / 2
        pts = [(math.cos(a) * ln * u, math.sin(a) * ln * u, -0.02 * u) for u in (0, 0.35, 0.7, 1.0)]
        chain_add(f, f"Arm{i + 1}", pts, [0.22, 0.17, 0.11, 0.03], c1, flat=0.45, segs=8)
        for u in (0.3, 0.55, 0.8):
            f.add(f"Arm{i + 1}_dots", L.ellipsoid("tmp", (math.cos(a) * ln * u, math.sin(a) * ln * u, 0.08 - 0.04 * u), (0.04, 0.04, 0.03), G.GREY, segments=6, rings=4), c3)
    f.add("Head", L.ellipsoid("tmp", (0, 0, 0.1), (0.1, 0.1, 0.04), G.GREY, segments=8, rings=4), c2)
    for side in (1, -1):
        eye_at(f, (side * 0.09, 0.05, 0.12), (0, 0.2, 1), 0.06)


def build_seahorse(f, r, d, c1, c2, c3):
    curl = r.uniform(0.9, 1.2)
    pts = [(0, 0.0, 0.95), (0, -0.08, 0.7), (0, -0.06, 0.45), (0, 0.02, 0.22), (0, 0.06, 0.02)]
    for k in range(1, 5):  # tail curls forward under the belly
        a = k / 4 * math.pi * 1.3 * curl
        pts.append((0, 0.06 - math.sin(a) * 0.22, 0.02 - (1 - math.cos(a)) * 0.16))
    radii = [0.2, 0.24, 0.24, 0.19, 0.13, 0.09, 0.06, 0.04, 0.02]
    chain_add(f, "SpineV1", pts, radii, c1, segs=10)
    f.add("Head", L.ellipsoid("tmp", (0, 0.06, 1.05), (0.15, 0.2, 0.16), G.GREY, segments=12, rings=8), c1)
    f.add("Head", L.tube("tmp", (0, 0.18, 1.04), (0, 0.52, 0.98), 0.07, 0.05, G.GREY, segments=8), shade(c1, 0.85))
    for k in range(1, 4):
        x, y, z = pts[k]
        f.add("Belly", L.ellipsoid("tmp", (0, y + radii[k] * 0.75, z), (radii[k] * 0.75, 0.06, 0.07), G.GREY, segments=8, rings=4), c2)
    f.add("Fin_dorsal", G.fin_plate([(-0.2, 0.68), (-0.42, 0.72), (-0.44, 0.42), (-0.2, 0.36)]), c3)
    for k in range(4):
        f.add("Crest", L.tube("tmp", (0, -0.06 + k * 0.05, 1.15), (0, -0.1 + k * 0.05, 1.3 + r.uniform(0, 0.1)), 0.03, 0.005, G.GREY, segments=5), c3)
    for side in (1, -1):
        eye_at(f, (side * 0.13, 0.12, 1.1), (side, 0.3, 0.1), 0.06)


def build_turtle(f, r, d, c1, c2, c3):
    f.add("Head", L.ellipsoid("tmp", (0, 0, 0.15), (0.75, 0.9, 0.38), G.GREY, segments=18, rings=8), c1)
    f.add("Head", L.ellipsoid("tmp", (0, 0, 0.05), (0.72, 0.86, 0.12), G.GREY, segments=16, rings=6), c2)
    for i in range(7):
        a = TAU * i / 6
        p = (0, 0, 0.5) if i == 6 else (math.cos(a) * 0.4, math.sin(a) * 0.5, 0.42)
        f.add("Plates", L.ellipsoid("tmp", p, (0.18, 0.2, 0.05), G.GREY, segments=8, rings=4), c3)
    f.add("Neck", L.ellipsoid("tmp", (0, 1.0, 0.18), (0.22, 0.28, 0.2), G.GREY, segments=12, rings=8), c2)
    for side in (1, -1):
        eye_at(f, (side * 0.15, 1.15, 0.25), (side, 0.4, 0.1), 0.06)
        f.add(f"Flip{1 if side > 0 else 2}_0", G.side_fin(Vector((side * 0.65, 0.4, 0.05)), 0.75, 0.32, math.radians(-10), math.radians(0), side), c2)
        f.add(f"Flip{3 if side > 0 else 4}_0", G.side_fin(Vector((side * 0.55, -0.6, 0.05)), 0.4, 0.22, math.radians(-50), math.radians(0), side), c2)
    if d["sprite"] == "Saturn Turtle" or d["world"] > 1:
        f.add("Ring", L.ellipsoid("tmp", (0, 0, 0.2), (1.15, 1.25, 0.02), G.GREY, segments=20, rings=4), c3, neon=True)


BUILD = dict(fish=build_fish, shark=build_shark, whale=build_whale, eel=build_eel, ray=build_ray, puffer=build_puffer,
             jelly=build_jelly, octopus=build_octopus, crab=build_crab, lobster=build_lobster, star=build_star,
             seahorse=build_seahorse, turtle=build_turtle)


def colour_pass(f):
    for nm, objs in f.pending.items():
        hexs = nm.split("__c")[1][:6]
        rgb = tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(G.m(rgb, "__n" in nm))


for d in todo:
    f = G.Fish(d["name"], len(built) * SPACING)
    built.append(f)
    r = random.Random(zlib.crc32(d["name"].encode()))
    BUILD[d["arch"]](f, r, d, hx(d["c1"]), hx(d["c2"]), hx(d["c3"]))

for f in built:
    colour_pass(f)
    f.finish()

tris, per = L.triangle_count()
print("TRIANGLES", tris, "OBJECTS", len(per), "MAX", max(per.values()))
tag = f"FishBatch3_{CHUNK}"
L.export(os.path.join(ROOT, "models", tag + ".glb"), os.path.join(HERE, tag + ".blend"))

# per-fish previews, then one labelled sheet
tmp = os.path.join(os.environ.get("TEMP", "/tmp"), "fb3prev")
os.makedirs(tmp, exist_ok=True)
paths = []
for i, f in enumerate(built):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.startswith(f.name + "--")]
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    ctr = (lo + hi) / 2
    size = max(hi - lo)
    p = os.path.join(tmp, f"{CHUNK}_{i}.png")
    L.render_preview(p, target=tuple(ctr), distance=size * 1.35, height=size * 0.45, angle_deg=-58, res=220)
    paths.append((f.name, p))
json.dump(paths, open(os.path.join(tmp, f"{CHUNK}.json"), "w"))
print("DONE", len(built))
