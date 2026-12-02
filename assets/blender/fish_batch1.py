"""Fish batch 1: the nine ordinary fish-shaped Ocean fish. Run:  blender -b -P fish_batch1.py
Exports assets/models/FishBatch1.glb (all nine, spaced along X) + previews per fish.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sflib as L

L.reset_scene()
import fishgen as G  # noqa: E402  (needs the fresh scene's materials)
from mathutils import Vector  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SPACING = 6.0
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
            o.data.materials.append(G.m(rgb, nm.endswith("__n")))


# --- Clownfish -------------------------------------------------------------
f = new("Clownfish")
ORANGE, WHITE, BLACK = (255, 120, 20), (255, 255, 255), (25, 25, 25)
b = G.Body(2.0, [(0, 0.09, 0.06, 0), (0.15, 0.17, 0.11, 0), (0.4, 0.37, 0.23, 0.02), (0.62, 0.41, 0.26, 0.02), (0.85, 0.31, 0.21, 0), (0.97, 0.15, 0.11, -0.02), (1, 0.03, 0.03, -0.03)])
G.body_pieces(f, b, ORANGE)
for t0, t1 in ((0.73, 0.83), (0.42, 0.53), (0.05, 0.13)):
    G.band(f, b, t0 - 0.012, t1 + 0.012, BLACK, grow=1.02)
    G.band(f, b, t0, t1, WHITE, grow=1.035)
G.tail_fin(f, b, ORANGE, "round", 0.5, 0.4)
G.dorsal_fin(f, b, ORANGE, 0.3, 0.56, 0.22)
G.dorsal_fin(f, b, ORANGE, 0.6, 0.72, 0.16, name="Head_dorsal")
G.anal_fin(f, b, ORANGE, 0.24, 0.37, 0.16)
G.pectorals(f, b, ORANGE, 0.66, 0.3, 0.22)
G.eyes(f, b, 0.86, 0.09)

# --- Goldfish --------------------------------------------------------------
f = new("Goldfish")
GOLD, PALE, DEEP = (255, 165, 30), (255, 225, 130), (255, 120, 40)
b = G.Body(1.9, [(0, 0.1, 0.07, 0), (0.15, 0.2, 0.13, 0), (0.42, 0.46, 0.31, 0.03), (0.62, 0.47, 0.31, 0.03), (0.85, 0.33, 0.24, 0), (0.97, 0.16, 0.12, -0.03), (1, 0.03, 0.03, -0.04)])
G.body_pieces(f, b, GOLD)
G.band(f, b, 0.1, 0.62, PALE, grow=1.012, a0=math.radians(200), a1=math.radians(340), segs=10)  # pale belly
G.tail_fin(f, b, DEEP, "fancy", 0.85, 0.6)
G.dorsal_fin(f, b, DEEP, 0.32, 0.56, 0.42, "sail")
G.anal_fin(f, b, DEEP, 0.22, 0.36, 0.22)
G.pectorals(f, b, DEEP, 0.66, 0.32, 0.24)
G.eyes(f, b, 0.85, 0.11, zfrac=0.35)

# --- Sardine ---------------------------------------------------------------
f = new("Sardine")
SILVER, NAVY, FIN = (195, 205, 215), (60, 95, 150), (140, 160, 180)
b = G.Body(2.2, [(0, 0.07, 0.05, 0), (0.15, 0.12, 0.09, 0), (0.45, 0.24, 0.16, 0.01), (0.7, 0.24, 0.16, 0.01), (0.9, 0.17, 0.12, 0), (1, 0.03, 0.03, -0.01)])
G.body_pieces(f, b, NAVY, SILVER)
for i, t in enumerate((0.72, 0.64, 0.56)):
    G.band(f, b, t, t + 0.025, (40, 60, 100), grow=1.02, a0=math.radians(10), a1=math.radians(40), segs=4)
G.tail_fin(f, b, FIN, "fork", 0.55, 0.45)
G.dorsal_fin(f, b, FIN, 0.42, 0.56, 0.16)
G.anal_fin(f, b, FIN, 0.22, 0.34, 0.08)
G.pectorals(f, b, FIN, 0.74, 0.22, 0.14)
G.eyes(f, b, 0.88, 0.07, zfrac=0.25)

# --- Guppy -----------------------------------------------------------------
f = new("Guppy")
TEAL, PINK, YEL = (90, 205, 190), (255, 80, 160), (255, 200, 60)
b = G.Body(1.6, [(0, 0.08, 0.05, 0), (0.15, 0.13, 0.09, 0), (0.45, 0.24, 0.15, 0.01), (0.7, 0.23, 0.15, 0.01), (0.9, 0.16, 0.11, 0), (1, 0.03, 0.03, -0.01)])
G.body_pieces(f, b, TEAL)
G.tail_fin(f, b, PINK, "fan", 1.0, 0.7)
G.dorsal_fin(f, b, YEL, 0.3, 0.5, 0.3, "sail")
G.anal_fin(f, b, PINK, 0.25, 0.36, 0.1)
G.pectorals(f, b, TEAL, 0.72, 0.18, 0.12)
G.eyes(f, b, 0.87, 0.075)
rng = random.Random(4)
y0 = b.y(0) - 0.25
for i in range(7):  # yellow spots on the tail
    p = Vector((0.03, y0 - rng.uniform(0, 0.6), rng.uniform(-0.45, 0.45)))
    f.add("Spine1_3_spots", L.ellipsoid("tmp", p, (0.025, 0.06, 0.06), G.GREY, segments=8, rings=4), YEL)

# --- Blue Tang -------------------------------------------------------------
f = new("Blue Tang")
BLUE, INK, LEMON = (30, 90, 225), (20, 20, 40), (255, 215, 30)
b = G.Body(1.9, [(0, 0.1, 0.05, 0), (0.12, 0.2, 0.08, 0), (0.4, 0.48, 0.17, 0.02), (0.65, 0.48, 0.17, 0.02), (0.88, 0.32, 0.13, -0.02), (1, 0.05, 0.04, -0.05)])
G.body_pieces(f, b, BLUE)
for a0, a1 in ((math.radians(15), math.radians(75)), (math.radians(105), math.radians(165))):
    for t0, t1 in ((0.22, 0.38), (0.38, 0.58), (0.58, 0.8)):
        G.band(f, b, t0, t1, INK, grow=1.02, a0=a0, a1=a1, segs=6)
G.tail_fin(f, b, LEMON, "fork", 0.48, 0.45)
G.dorsal_fin(f, b, BLUE, 0.2, 0.37, 0.16)
G.dorsal_fin(f, b, BLUE, 0.38, 0.57, 0.17)
G.dorsal_fin(f, b, BLUE, 0.58, 0.8, 0.14, name="Head_dorsal")
G.anal_fin(f, b, BLUE, 0.2, 0.37, 0.14)
G.anal_fin(f, b, BLUE, 0.38, 0.56, 0.14)
G.pectorals(f, b, LEMON, 0.7, 0.26, 0.2)
G.eyes(f, b, 0.86, 0.085, zfrac=0.2)

# --- Pufferfish ------------------------------------------------------------
f = new("Pufferfish")
SAND, CREAM, BROWN = (240, 205, 80), (255, 250, 225), (140, 100, 50)
b = G.Body(1.6, [(0, 0.08, 0.07, 0), (0.1, 0.3, 0.3, 0), (0.35, 0.6, 0.58, 0), (0.6, 0.63, 0.6, 0), (0.85, 0.48, 0.46, -0.02), (1, 0.06, 0.06, -0.05)])
G.body_pieces(f, b, SAND, CREAM)
rng = random.Random(9)
for i in range(70):
    k = i + 0.5
    phi = math.acos(1 - 2 * k / 70)
    theta = math.pi * (1 + 5 ** 0.5) * k
    d = Vector((math.cos(theta) * math.sin(phi), math.sin(theta) * math.sin(phi), math.cos(phi)))
    t = 0.5 + d.y * 0.45
    if t > 0.9 or t < 0.08:
        continue
    hh, hw, zc = b.at(t)
    a = math.atan2(d.z, d.x)
    p = b.point(t, a)
    n = Vector((math.cos(a), 0, math.sin(a)))
    piece = G.seg_of(t)
    col = BROWN if d.z > -0.3 else CREAM
    f.add(f"{piece}_spikes" if piece != "Head" else "HeadSpikes", L.tube("tmp", p - n * 0.02, p + n * 0.14, 0.045, 0.004, G.GREY, segments=6, smooth=False), col)
for i in range(14):  # brown spots on the back
    t = rng.uniform(0.25, 0.85)
    a = rng.uniform(math.radians(25), math.radians(155))
    p = b.point(t, a, 1.01)
    n = Vector((math.cos(a), 0, math.sin(a)))
    piece = G.seg_of(t)
    f.add(f"{piece}_spots" if piece != "Head" else "HeadSpots", L.ellipsoid("tmp", p, (0.07, 0.07, 0.02), G.GREY, segments=8, rings=4, rot=n.to_track_quat("Z", "Y").to_matrix()), BROWN)
G.tail_fin(f, b, SAND, "round", 0.4, 0.32)
G.dorsal_fin(f, b, SAND, 0.2, 0.34, 0.16)
G.pectorals(f, b, SAND, 0.7, 0.24, 0.2)
G.eyes(f, b, 0.82, 0.14, zfrac=0.35)
f.add("Lips", L.ellipsoid("tmp", (0, b.y(1.0) + 0.02, b.at(1.0)[2]), (0.09, 0.05, 0.06), G.GREY, segments=10, rings=6), (235, 140, 90))

# --- Angelfish -------------------------------------------------------------
f = new("Angelfish")
PEARL, BLK, YLW = (245, 245, 235), (30, 30, 30), (255, 210, 60)
b = G.Body(1.6, [(0, 0.08, 0.05, 0), (0.12, 0.2, 0.07, 0), (0.4, 0.56, 0.12, 0), (0.62, 0.55, 0.12, 0), (0.85, 0.36, 0.1, -0.03), (1, 0.05, 0.03, -0.08)])
G.body_pieces(f, b, PEARL)
for t0, t1 in ((0.7, 0.78), (0.44, 0.54), (0.2, 0.27)):
    G.band(f, b, t0, t1, BLK, grow=1.03)
G.band(f, b, 0.88, 1.0, YLW, grow=1.02)
G.tail_fin(f, b, BLK, "fan", 0.45, 0.35)
G.dorsal_fin(f, b, BLK, 0.24, 0.57, 0.95, "tall")
G.anal_fin(f, b, BLK, 0.24, 0.56, 0.95, "tall")
G.pectorals(f, b, PEARL, 0.68, 0.22, 0.16)
G.eyes(f, b, 0.82, 0.075, zfrac=0.3, white=(255, 220, 90))
for side in (1, -1):  # long trailing pelvic fins
    p0 = Vector((side * 0.08, b.y(0.62), b.bottom(0.62) + 0.05))
    f.add("Fin_pelvic", L.tube("tmp", p0, p0 + Vector((side * 0.05, -0.45, -0.75)), 0.025, 0.008, G.GREY, segments=6), BLK)

# --- Lionfish --------------------------------------------------------------
f = new("Lionfish")
RED, CRM, MAROON = (205, 45, 40), (255, 240, 230), (120, 20, 20)
b = G.Body(2.0, [(0, 0.08, 0.06, 0), (0.15, 0.15, 0.11, 0), (0.42, 0.33, 0.22, 0.02), (0.65, 0.36, 0.23, 0.02), (0.88, 0.27, 0.18, -0.02), (1, 0.06, 0.05, -0.05)])
G.body_pieces(f, b, RED)
for t in (0.06, 0.16, 0.26, 0.42, 0.5, 0.64, 0.74, 0.82):
    G.band(f, b, t, t + 0.035, CRM, grow=1.025)
# venomous dorsal spines with a low web between them
for i in range(9):
    t = 0.3 + i * 0.06
    base = Vector((0, b.y(t), b.top(t) - 0.03))
    h = 0.75 - abs(i - 3) * 0.06
    piece = G.seg_of(t)
    nm = f"{piece}_rays" if piece != "Head" else "HeadRays"
    f.add(nm, L.tube("tmp", base, base + Vector((0, -0.18, h)), 0.022, 0.006, G.GREY, segments=6), CRM if i % 2 == 0 else RED)
G.dorsal_fin(f, b, MAROON, 0.3, 0.56, 0.22)
G.dorsal_fin(f, b, MAROON, 0.58, 0.8, 0.2, name="Head_dorsal")
# huge feathery pectoral fans
for side in (1, -1):
    root = Vector((side * 0.2, b.y(0.66), b.bottom(0.66) + 0.12))
    for k in range(7):
        ang = math.radians(-60 + k * 20)
        tip = root + Vector((side * 0.55 * math.cos(math.radians(30)), -0.75 * math.cos(ang) - 0.1, 0.55 * math.sin(ang)))
        f.add("Fin_pectoral", L.tube("tmp", root, tip, 0.05, 0.012, G.GREY, segments=6, flat=0.4), CRM if k % 2 == 0 else RED)
G.tail_fin(f, b, RED, "round", 0.5, 0.38)
G.anal_fin(f, b, RED, 0.22, 0.36, 0.16)
G.eyes(f, b, 0.86, 0.08, zfrac=0.35, white=(255, 220, 200))

# --- Swordfish -------------------------------------------------------------
f = new("Swordfish")
NAVY2, SILV, DARK = (40, 80, 170), (205, 215, 235), (25, 45, 110)
b = G.Body(2.6, [(0, 0.07, 0.06, 0), (0.15, 0.13, 0.11, 0), (0.45, 0.27, 0.21, 0.01), (0.7, 0.27, 0.21, 0.01), (0.9, 0.18, 0.15, -0.01), (1, 0.05, 0.05, -0.02)])
G.body_pieces(f, b, NAVY2, SILV)
nose = Vector((0, b.y(1.0), b.at(1.0)[2]))
f.add("Sword", L.tube("tmp", nose - Vector((0, 0.15, 0)), nose + Vector((0, 1.15, 0)), 0.055, 0.008, G.GREY, segments=8, flat=0.55), DARK)
G.dorsal_fin(f, b, DARK, 0.58, 0.72, 0.6, "tall", name="Head_dorsal")
G.tail_fin(f, b, DARK, "sickle", 0.65, 0.7)
G.anal_fin(f, b, DARK, 0.2, 0.3, 0.18, "tall")
G.pectorals(f, b, DARK, 0.72, 0.45, 0.14)
G.eyes(f, b, 0.88, 0.085, zfrac=0.2)

# ---------------------------------------------------------------------------
for f in built:
    colour_pass(f)
    f.finish()

tris, per = L.triangle_count()
print("TRIANGLES", tris, "OBJECTS", len(per), "MAX", max(per.values()))
L.export(os.path.join(ROOT, "models", "FishBatch1.glb"), os.path.join(ROOT, "blender", "FishBatch1.blend"))
for i, f in enumerate(built):
    x = i * SPACING
    L.render_preview(os.path.join(ROOT, "previews", f"{f.name.replace(' ', '')}.png"), target=(x, 0, 0), distance=5.2, height=1.3, angle_deg=-62, res=480)
print("DONE")
