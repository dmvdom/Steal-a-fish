"""Fish batch 2: big and long Ocean creatures (sharks, whales, eels, serpents, angler, axolotl).
Run:  blender -b -P fish_batch2.py   ->  assets/models/FishBatch2.glb + previews.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sflib as L

L.reset_scene()
import fishgen as G  # noqa: E402
from mathutils import Vector  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SPACING = 9.0
built = []


def new(name):
    f = G.Fish(name, len(built) * SPACING)
    built.append(f)
    return f


def colour_pass(f):
    for nm, objs in f.pending.items():
        hexs = nm.split("__c")[1][:6]
        rgb = tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(G.m(rgb, "__n" in nm))


def eye_at(f, pos, out, size, white=(250, 250, 250), pupil=(20, 20, 25), neon_pupil=False):
    out = Vector(out).normalized()
    rot = out.to_track_quat("Z", "Y").to_matrix()
    pos = Vector(pos)
    f.add("Eye", L.ellipsoid("tmp", pos, (size, size, size * 0.55), G.GREY, segments=12, rings=8, rot=rot), white)
    f.add("Pupil", L.ellipsoid("tmp", pos + out * size * 0.42, (size * 0.6, size * 0.6, size * 0.3), G.GREY, segments=10, rings=6, rot=rot), pupil, neon=neon_pupil)


def per_piece(body, t0, t1):
    """Splits [t0, t1] at the body's piece boundaries, so a long fin doesn't span pieces."""
    cuts = sorted({t0, t1, *[s for s in body.splits if t0 < s < t1]})
    return list(zip(cuts, cuts[1:]))


def teeth(f, centre, rx, rz, count, length, rgb, upper=True, piece="Teeth"):
    for i in range(count):
        a = math.pi * (i + 0.5) / count
        p = Vector(centre) + Vector((math.cos(a) * rx, 0.02, (rz if upper else -rz) * math.sin(a) * 0.15))
        d = Vector((0, 0, -1 if upper else 1))
        f.add(piece, L.tube("tmp", p, p + d * length, length * 0.35, 0.003, G.GREY, segments=5, smooth=False), rgb)


rng = random.Random(21)

# --- Hammerhead ------------------------------------------------------------
f = new("Hammerhead")
GREY_, WHITE, DARK = (120, 130, 145), (235, 235, 240), (25, 25, 25)
b = G.Body(2.6, [(0, 0.07, 0.06, 0), (0.15, 0.14, 0.12, 0), (0.45, 0.3, 0.26, 0.02), (0.7, 0.3, 0.25, 0.02), (0.9, 0.2, 0.18, 0), (1, 0.08, 0.12, 0)])
G.body_pieces(f, b, GREY_, WHITE)
ny = b.y(0.97)
f.add("Hammer", L.ellipsoid("tmp", (0, ny + 0.05, b.at(0.97)[2] + 0.02), (0.78, 0.17, 0.075), G.GREY, segments=20, rings=8), GREY_)
for side in (1, -1):
    eye_at(f, (side * 0.76, ny + 0.04, b.at(0.97)[2] + 0.03), (side, 0.3, 0.2), 0.07)
G.dorsal_fin(f, b, GREY_, 0.5, 0.64, 0.75, "tall", name="Head_dorsal")
G.dorsal_fin(f, b, GREY_, 0.14, 0.2, 0.18, "tall")
G.anal_fin(f, b, GREY_, 0.12, 0.2, 0.14, "tall")
G.pectorals(f, b, GREY_, 0.68, 0.55, 0.22)
G.tail_fin(f, b, GREY_, "shark", 0.8, 0.65)
f.add("Mouth", L.ellipsoid("tmp", (0, b.y(0.9), b.bottom(0.9) + 0.03), (0.13, 0.08, 0.02), G.GREY, segments=12, rings=6), (60, 40, 45))

# --- Megalodon -------------------------------------------------------------
f = new("Megalodon")
SLATE, BELLY, RED = (50, 55, 68), (205, 205, 215), (255, 30, 30)
b = G.Body(3.0, [(0, 0.08, 0.07, 0), (0.15, 0.17, 0.15, 0), (0.45, 0.42, 0.36, 0.03), (0.7, 0.43, 0.36, 0.03), (0.88, 0.3, 0.27, 0), (1, 0.06, 0.06, 0.04)])
G.body_pieces(f, b, SLATE, BELLY)
mt = 0.9
mc = Vector((0, b.y(mt) + 0.05, b.bottom(mt) + 0.14))
f.add("Mouth", L.ellipsoid("tmp", mc, (0.22, 0.12, 0.12), G.GREY, segments=14, rings=8), (60, 10, 15))
teeth(f, mc + Vector((0, 0.03, 0.08)), 0.2, 0.1, 9, 0.09, (250, 250, 245), True)
teeth(f, mc + Vector((0, 0.03, -0.08)), 0.18, 0.1, 8, 0.07, (250, 250, 245), False)
hh, hw, zc = b.at(0.86)
for side in (1, -1):
    eye_at(f, (side * hw * 0.8, b.y(0.86), zc + hh * 0.3), (side, 0.2, 0), 0.055, white=(40, 0, 0), pupil=RED, neon_pupil=True)
    for k in range(4):  # gill slits
        t = 0.72 - k * 0.025
        h2, w2, z2 = b.at(t)
        f.add("Gills", L.box("tmp", (side * w2 * 0.98, b.y(t), z2 - h2 * 0.05), (0.02, 0.025, h2 * 0.6), G.GREY), (25, 28, 35))
G.dorsal_fin(f, b, SLATE, 0.5, 0.66, 0.9, "tall", name="Head_dorsal")
G.dorsal_fin(f, b, SLATE, 0.14, 0.2, 0.2, "tall")
G.anal_fin(f, b, SLATE, 0.12, 0.2, 0.16, "tall")
G.pectorals(f, b, SLATE, 0.66, 0.75, 0.3)
G.tail_fin(f, b, SLATE, "shark", 1.0, 0.85)

# --- Orca ------------------------------------------------------------------
f = new("Orca")
INK, SNOW, SADDLE = (20, 20, 25), (245, 245, 245), (150, 155, 165)
b = G.Body(2.8, [(0, 0.06, 0.08, 0), (0.15, 0.16, 0.17, 0), (0.45, 0.4, 0.37, 0.02), (0.7, 0.4, 0.36, 0.02), (0.9, 0.28, 0.26, -0.02), (1, 0.06, 0.06, -0.05)], spine="SpineV1")
G.body_pieces(f, b, INK, SNOW)
for side in (1, -1):  # white eye patches
    t = 0.83
    hh, hw, zc = b.at(t)
    a = math.radians(25) if side > 0 else math.radians(155)
    p = b.point(t, a, 1.0)
    n = Vector((math.cos(a), 0.0, math.sin(a)))
    f.add("HeadPatch", L.ellipsoid("tmp", p, (0.2, 0.09, 0.025), G.GREY, segments=12, rings=6, rot=n.to_track_quat("Z", "Y").to_matrix()), SNOW)
G.band(f, b, 0.4, 0.5, SADDLE, grow=1.015, a0=math.radians(50), a1=math.radians(130), segs=6)
G.dorsal_fin(f, b, INK, 0.44, 0.57, 1.0, "tall")
G.pectorals(f, b, INK, 0.7, 0.45, 0.3)
G.flukes(f, b, INK, 0.6, 1.4)
G.eyes(f, b, 0.86, 0.06, zfrac=0.15, white=(250, 250, 250))

# --- Narwhal ---------------------------------------------------------------
f = new("Narwhal")
PALE, SPOT, IVORY = (200, 212, 225), (120, 130, 155), (255, 250, 230)
b = G.Body(2.6, [(0, 0.06, 0.07, 0), (0.15, 0.15, 0.16, 0), (0.45, 0.36, 0.34, 0.02), (0.7, 0.36, 0.33, 0.02), (0.9, 0.26, 0.24, 0), (1, 0.08, 0.08, -0.02)], spine="SpineV1")
G.body_pieces(f, b, PALE)
for i in range(26):
    t = rng.uniform(0.15, 0.88)
    a = rng.uniform(math.radians(20), math.radians(160))
    p = b.point(t, a, 1.005)
    n = Vector((math.cos(a), 0, math.sin(a)))
    piece = G.seg_of(t, b)
    f.add(f"{piece}_spots" if piece != "Head" else "HeadSpots", L.ellipsoid("tmp", p, (0.06, 0.08, 0.02), G.GREY, segments=8, rings=4, rot=n.to_track_quat("Z", "Y").to_matrix()), SPOT)
base = Vector((0.04, b.y(0.98), b.at(0.98)[2] + 0.04))
tip = base + Vector((0.05, 1.7, 0.18))
f.add("Horn", L.tube("tmp", base, tip, 0.07, 0.008, G.GREY, segments=10), IVORY)
for k in range(14):  # spiral ridge on the tusk
    u = (k + 0.5) / 14
    a = k * 1.3
    c = base + (tip - base) * u
    r = 0.07 * (1 - u) + 0.01
    f.add("Horn", L.ellipsoid("tmp", c + Vector((math.cos(a) * r, 0, math.sin(a) * r)), (0.02 + r * 0.25, 0.05, 0.02 + r * 0.25), G.GREY, segments=6, rings=4), IVORY)
G.pectorals(f, b, PALE, 0.72, 0.35, 0.22)
G.flukes(f, b, PALE, 0.55, 1.2)
G.eyes(f, b, 0.88, 0.06, zfrac=0.1)

# --- Crystal Whale ---------------------------------------------------------
f = new("Crystal Whale")
ICE, FROST, GLINT = (150, 230, 255), (220, 250, 255), (255, 255, 255)
b = G.Body(3.0, [(0, 0.07, 0.08, 0), (0.15, 0.18, 0.18, 0), (0.45, 0.44, 0.4, 0.02), (0.7, 0.45, 0.4, 0.02), (0.9, 0.32, 0.3, -0.02), (1, 0.08, 0.08, -0.04)], spine="SpineV1")
G.body_pieces(f, b, ICE, glass=True)
G.band(f, b, 0.15, 0.85, FROST, grow=1.01, a0=math.radians(200), a1=math.radians(340), segs=10)
for i in range(11):  # crystal shards along the back
    t = 0.22 + i * 0.06
    p = Vector((rng.uniform(-0.06, 0.06), b.y(t), b.top(t) - 0.04))
    h = 0.35 + 0.25 * math.sin(i / 10 * math.pi)
    piece = G.seg_of(t, b)
    nm = f"{piece}_shards" if piece != "Head" else "HeadShards"
    f.add(nm, L.tube("tmp", p, p + Vector((rng.uniform(-0.08, 0.08), -0.08, h)), 0.09, 0.01, G.GREY, segments=5, smooth=False), FROST, neon=True)
G.pectorals(f, b, ICE, 0.7, 0.5, 0.3)
G.flukes(f, b, FROST, 0.65, 1.5)
G.eyes(f, b, 0.86, 0.075, zfrac=0.15, pupil=(40, 90, 180))

# --- Anglerfish ------------------------------------------------------------
f = new("Anglerfish")
MURK, LURE, BONE = (45, 32, 65), (0, 255, 200), (240, 240, 240)
b = G.Body(1.9, [(0, 0.08, 0.06, 0), (0.15, 0.18, 0.14, 0), (0.4, 0.44, 0.4, 0), (0.7, 0.6, 0.55, 0), (0.9, 0.56, 0.52, 0), (1, 0.3, 0.36, -0.05)])
G.body_pieces(f, b, MURK)
mc = Vector((0, b.y(1.0) - 0.02, b.at(1.0)[2] - 0.12))
f.add("Mouth", L.ellipsoid("tmp", mc, (0.4, 0.1, 0.3), G.GREY, segments=16, rings=8), (20, 5, 12))
teeth(f, mc + Vector((0, 0.06, 0.2)), 0.36, 0.2, 11, 0.16, BONE, True)
teeth(f, mc + Vector((0, 0.06, -0.2)), 0.34, 0.2, 10, 0.14, BONE, False)
top = Vector((0, b.y(0.82), b.top(0.82) - 0.04))
pts = [top, top + Vector((0, 0.15, 0.35)), top + Vector((0, 0.45, 0.55)), top + Vector((0, 0.75, 0.42))]
G.L.chain("Lure1", pts, [0.035, 0.03, 0.025, 0.02], G.GREY, segments=8)
for k in range(3):
    o = G.bpy.data.objects.get(f"Lure1_{k}")
    o.name = f"tmpLure{k}"
    f.add(f"Lure1_{k}", o, MURK)
f.add("Lure1_2_bulb", L.ellipsoid("tmp", pts[-1] + Vector((0, 0.05, -0.06)), (0.11, 0.11, 0.11), G.GREY, segments=12, rings=8), LURE, neon=True)
G.eyes(f, b, 0.8, 0.07, zfrac=0.6, white=(200, 220, 210))
G.tail_fin(f, b, MURK, "round", 0.45, 0.35)
G.pectorals(f, b, MURK, 0.6, 0.3, 0.24)
G.dorsal_fin(f, b, MURK, 0.22, 0.36, 0.16)

# --- Axolotl Royale --------------------------------------------------------
f = new("Axolotl Royale")
BLUSH, GILL, CROWN = (255, 165, 195), (230, 60, 115), (255, 200, 40)
b = G.Body(2.2, [(0, 0.04, 0.03, 0), (0.2, 0.12, 0.1, 0), (0.45, 0.2, 0.2, 0), (0.65, 0.22, 0.24, 0), (0.8, 0.27, 0.36, 0.02), (0.95, 0.21, 0.31, 0.02), (1, 0.05, 0.08, 0)], splits=[1.0, 0.66, 0.48, 0.32, 0.16, 0.0])
G.body_pieces(f, b, BLUSH)
for t0, t1 in per_piece(b, 0.02, 0.6):  # tail ridge, top and bottom
    G.dorsal_fin(f, b, BLUSH, t0, t1, 0.14 * (1 - t1 * 0.6))
    if t1 < 0.33:
        G.anal_fin(f, b, BLUSH, t0, t1, 0.1)
hh, hw, zc = b.at(0.78)
for side in (1, -1):  # three frilly gill fronds per side
    for k in range(3):
        root = Vector((side * hw * 0.85, b.y(0.76), zc + hh * (0.2 + k * 0.35)))
        tip = root + Vector((side * 0.32, -0.22, 0.12 + k * 0.12))
        f.add("Gills", L.tube("tmp", root, tip, 0.035, 0.015, G.GREY, segments=6), GILL)
        for j in range(4):
            c = root + (tip - root) * (0.3 + j * 0.2)
            f.add("Gills", L.ellipsoid("tmp", c + Vector((0, 0, 0.03)), (0.03, 0.05, 0.035), G.GREY, segments=6, rings=4), GILL)
for t in (0.72, 0.38):  # stubby legs
    hh, hw, zc = b.at(t)
    piece = G.seg_of(t, b)
    for side in (1, -1):
        hip = Vector((side * hw * 0.8, b.y(t), zc - hh * 0.4))
        foot = hip + Vector((side * 0.16, 0.05, -0.18))
        nm = "Legs" if piece == "Head" else f"{piece}_legs"
        f.add(nm, L.tube("tmp", hip, foot, 0.05, 0.035, G.GREY, segments=6), BLUSH)
        f.add(nm, L.ellipsoid("tmp", foot, (0.06, 0.07, 0.025), G.GREY, segments=8, rings=4), BLUSH)
cz = b.top(0.86)
crown = L.lathe("tmp", [(0.13, 0), (0.14, 0.06), (0.15, 0.1)], G.GREY, segments=16, location=(0, b.y(0.86), cz - 0.02))
f.add("Crown", crown, CROWN)
for k in range(5):
    a = 2 * math.pi * k / 5
    p = Vector((math.cos(a) * 0.13, b.y(0.86) + math.sin(a) * 0.13, cz + 0.07))
    f.add("Crown", L.tube("tmp", p, p + Vector((0, 0, 0.12)), 0.035, 0.004, G.GREY, segments=5, smooth=False), CROWN)
    f.add("Jewels", L.ellipsoid("tmp", p + Vector((math.cos(a) * 0.015, math.sin(a) * 0.015, -0.02)), (0.022, 0.022, 0.022), G.GREY, segments=6, rings=4), (90, 160, 255) if k % 2 else (255, 60, 90))
G.eyes(f, b, 0.88, 0.05, zfrac=0.45, white=(30, 25, 35), pupil=(10, 10, 15), pupil_frac=0.4)

# --- Electric Eel ----------------------------------------------------------
f = new("Electric Eel")
COAL, AMBER, ZAP = (40, 40, 45), (255, 240, 0), (130, 255, 255)
splits = [1.0, 0.86, 0.75, 0.64, 0.53, 0.43, 0.33, 0.23, 0.12, 0.0]
b = G.Body(3.4, [(0, 0.04, 0.03, 0), (0.2, 0.11, 0.08, 0), (0.5, 0.15, 0.11, 0), (0.8, 0.15, 0.11, 0), (0.95, 0.12, 0.1, 0), (1, 0.04, 0.04, -0.01)], splits=splits)
G.body_pieces(f, b, COAL, AMBER, segs=14)
for t0, t1 in per_piece(b, 0.02, 0.8):
    G.anal_fin(f, b, AMBER, t0 + 0.005, t1 - 0.005, 0.06)
    tm = (t0 + t1) / 2
    piece = G.seg_of(tm, b)
    for side in (1, -1):
        p = b.point(tm, math.radians(10 if side > 0 else 170), 1.02)
        nm = f"{piece}_zap" if piece != "Head" else "HeadZap"
        f.add(nm, L.ellipsoid("tmp", p, (0.03, 0.05, 0.03), G.GREY, segments=6, rings=4), ZAP, neon=True)
G.tail_fin(f, b, AMBER, "round", 0.25, 0.14)
G.eyes(f, b, 0.93, 0.045, zfrac=0.3)

# --- Leviathan -------------------------------------------------------------
f = new("Leviathan")
TEAL, GLOW, DEEP = (0, 150, 160), (0, 255, 230), (0, 80, 90)
splits = [1.0, 0.88, 0.78, 0.68, 0.58, 0.48, 0.39, 0.3, 0.21, 0.12, 0.0]
b = G.Body(4.2, [(0, 0.05, 0.05, 0), (0.2, 0.15, 0.13, 0), (0.5, 0.22, 0.19, 0), (0.8, 0.22, 0.19, 0), (0.93, 0.2, 0.2, 0.02), (1, 0.07, 0.09, 0)], splits=splits)
G.body_pieces(f, b, TEAL, DEEP, segs=14)
for i in range(16):  # glowing spines down the back
    t = 0.08 + i * 0.053
    p = Vector((0, b.y(t), b.top(t) - 0.03))
    piece = G.seg_of(t, b)
    nm = f"{piece}_spines" if piece != "Head" else "HeadSpines"
    f.add(nm, L.tube("tmp", p, p + Vector((0, -0.12, 0.16 + 0.1 * math.sin(i / 15 * math.pi))), 0.05, 0.004, G.GREY, segments=5, smooth=False), GLOW, neon=True)
hh, hw, zc = b.at(0.93)
for side in (1, -1):
    root = Vector((side * hw * 0.6, b.y(0.92), zc + hh * 0.7))
    f.add("Horns", L.tube("tmp", root, root + Vector((side * 0.15, -0.45, 0.25)), 0.05, 0.006, G.GREY, segments=6), DEEP)
    eye_at(f, (side * hw * 0.85, b.y(0.95), zc + hh * 0.35), (side, 0.3, 0.1), 0.05, white=(0, 40, 45), pupil=GLOW, neon_pupil=True)
G.tail_fin(f, b, GLOW, "fan", 0.5, 0.4)
G.pectorals(f, b, TEAL, 0.84, 0.32, 0.2)

# --- Koi Dragon ------------------------------------------------------------
f = new("Koi Dragon")
PEARL, CRIMSON, GOLD = (248, 248, 248), (230, 40, 40), (255, 200, 40)
splits = [1.0, 0.87, 0.76, 0.65, 0.54, 0.44, 0.34, 0.24, 0.13, 0.0]
b = G.Body(3.8, [(0, 0.05, 0.05, 0), (0.2, 0.14, 0.12, 0), (0.5, 0.21, 0.18, 0), (0.8, 0.21, 0.18, 0), (0.93, 0.21, 0.2, 0.02), (1, 0.07, 0.1, -0.02)], splits=splits)
G.body_pieces(f, b, PEARL, segs=14)
for t0, t1 in per_piece(b, 0.06, 0.86):  # red koi patches
    if rng.random() < 0.75:
        a0 = rng.uniform(math.radians(20), math.radians(70))
        G.band(f, b, t0 + 0.01, t1 - 0.01, CRIMSON, grow=1.02, a0=a0, a1=a0 + math.radians(rng.uniform(70, 120)), segs=6)
    G.dorsal_fin(f, b, CRIMSON, t0 + 0.005, t1 - 0.005, 0.12)
hh, hw, zc = b.at(0.95)
for side in (1, -1):
    root = Vector((side * hw * 0.5, b.y(0.92), zc + hh * 0.8))
    f.add("Horns", L.tube("tmp", root, root + Vector((side * 0.12, -0.35, 0.35)), 0.04, 0.008, G.GREY, segments=6), GOLD)
    f.add("Horns", L.tube("tmp", root + Vector((side * 0.06, -0.2, 0.2)), root + Vector((side * 0.25, -0.3, 0.33)), 0.025, 0.006, G.GREY, segments=5), GOLD)
    w0 = Vector((side * hw * 0.5, b.y(0.995), zc - 0.02))  # whiskers trailing back
    pts = [w0, w0 + Vector((side * 0.25, -0.05, -0.05)), w0 + Vector((side * 0.45, -0.35, -0.12)), w0 + Vector((side * 0.5, -0.75, -0.05))]
    for k in range(3):
        f.add("Whiskers", L.tube("tmp", pts[k], pts[k + 1], 0.018 - k * 0.004, 0.012 - k * 0.004, G.GREY, segments=5), GOLD)
    eye_at(f, (side * hw * 0.85, b.y(0.94), zc + hh * 0.35), (side, 0.3, 0.1), 0.06, white=(255, 240, 200))
for i in range(9):  # golden mane down the neck
    t = 0.8 + i * 0.015
    p = Vector((0, b.y(t), b.top(t) - 0.02))
    f.add("Mane", L.tube("tmp", p, p + Vector((rng.uniform(-0.05, 0.05), -0.15, 0.14)), 0.04, 0.005, G.GREY, segments=5), GOLD)
G.tail_fin(f, b, CRIMSON, "fancy", 0.6, 0.45)
G.pectorals(f, b, GOLD, 0.8, 0.3, 0.22)

# ---------------------------------------------------------------------------
for f in built:
    colour_pass(f)
    f.finish()

tris, per = L.triangle_count()
print("TRIANGLES", tris, "OBJECTS", len(per), "MAX", max(per.values()))
L.export(os.path.join(ROOT, "models", "FishBatch2.glb"), os.path.join(ROOT, "blender", "FishBatch2.blend"))
for i, f in enumerate(built):
    x = i * SPACING
    L.render_preview(os.path.join(ROOT, "previews", f"{f.name.replace(' ', '')}.png"), target=(x, 0.2, 0), distance=6.5, height=1.6, angle_deg=-62, res=480)
print("DONE")
