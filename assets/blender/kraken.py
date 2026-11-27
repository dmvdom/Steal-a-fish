"""Kraken (Mythic fish): a giant squid with a towering pointed red mantle licked by yellow
flames, diamond side fins, a dark brow band with angry glowing eyes and eight thick
tentacles splayed out wide. Run:  blender -b -P kraken.py
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sflib as L
from mathutils import Euler, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
rng = random.Random(7)

L.reset_scene()
RED = L.mat("Kraken_Red", (225, 45, 40))
YELLOW = L.mat("Kraken_Yellow", (255, 205, 60))
ORANGE = L.mat("Kraken_Orange", (240, 105, 60))
DARK = L.mat("Kraken_Dark", (45, 25, 35), roughness=0.8)
EYE = L.mat("Kraken_Eye", (255, 215, 40), emission=2.0)
PUPIL = L.mat("Kraken_Pupil", (20, 10, 10))

# head
L.ellipsoid("Head", (0, 0.05, 1.0), (1.18, 1.22, 1.0), ORANGE, segments=22, rings=12)

# dark brow band
L.lathe("Band", [(1.1, 1.45), (1.16, 1.62), (1.17, 1.85), (1.1, 2.05)], DARK, segments=22)

# angry eyes on the band, angled with the head
for side in (1, -1):
    tag = "R" if side > 0 else "L"
    ang = math.radians(25) * side
    out = Vector((math.sin(ang), math.cos(ang), 0))
    pos = out * 1.19 + Vector((0, 0, 1.76))
    rot = Euler((0, 0, -ang)).to_matrix()
    L.ellipsoid(f"Eye_{tag}", pos, (0.3, 0.12, 0.19), EYE, segments=14, rings=8, rot=rot)
    # pupils sit toward the middle: a glare
    L.box(f"Pupil_{tag}", pos + out * 0.11 + Vector((-side * 0.08, 0, -0.04)), (0.13, 0.06, 0.2), PUPIL, rot=rot)
    # heavy brows slanting down toward the middle: a scowl
    bpos = out * 1.24 + Vector((0, 0, 1.98))
    L.box(f"Brow_{tag}", bpos, (0.62, 0.2, 0.15), YELLOW, rot=Euler((0, math.radians(-26) * side, -ang)).to_matrix())

# yellow rim where the mantle begins
L.lathe("Rim", [(1.08, 2.04), (1.26, 2.1), (1.28, 2.22), (1.1, 2.28)], YELLOW, segments=22)

# mantle
PROFILE = [(1.15, 2.2), (1.24, 2.55), (1.22, 3.05), (1.03, 3.65), (0.74, 4.25), (0.38, 4.75), (0.02, 5.15)]
L.lathe("Mantle", PROFILE, RED, segments=20)


def mantle_r(z):
    for (r0, z0), (r1, z1) in zip(PROFILE, PROFILE[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return PROFILE[-1][0]


# flame licks climbing up from the rim (a zig-zag collar hugging the mantle)
import bmesh

bm = bmesh.new()
N = 36
bottom, top = [], []
for s in range(N):
    a = 2 * math.pi * s / N
    zb = 2.26
    peak = s % 2 == 0
    h = (0.75 + rng.uniform(-0.2, 0.35)) if peak else (0.22 + rng.uniform(0, 0.12))
    zt = zb + h
    rb, rt = mantle_r(zb) + 0.07, mantle_r(zt) + 0.07
    bottom.append(bm.verts.new((math.cos(a) * rb, math.sin(a) * rb, zb)))
    top.append(bm.verts.new((math.cos(a) * rt, math.sin(a) * rt, zt)))
for s in range(N):
    bm.faces.new((bottom[s], bottom[(s + 1) % N], top[(s + 1) % N], top[s]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
L.from_bmesh(bm, "Flames", YELLOW)

# yellow spots on the mantle
for i in range(11):
    z = rng.uniform(3.0, 4.4)
    a = rng.uniform(0, 2 * math.pi)
    r = mantle_r(z)
    n = Vector((math.cos(a), math.sin(a), 0.35)).normalized()
    pos = Vector((math.cos(a) * r, math.sin(a) * r, z))
    s = rng.uniform(0.09, 0.15)
    L.ellipsoid(f"Spot{i}", pos, (s, s, 0.05), YELLOW, segments=8, rings=5, rot=n.to_track_quat("Z", "Y").to_matrix())

# diamond fins on both sides near the top
for side in (1, -1):
    pts = [(0.95 * side, 0, 2.95), (2.05 * side, 0, 3.8), (0.45 * side, 0, 4.65), (0.62 * side, 0, 3.75)]
    if side < 0:
        pts = list(reversed(pts))
    L.plate(f"Fin_{'R' if side > 0 else 'L'}", pts, 0.09, RED)

# eight thick tentacles, each split into segments so the game can curl them
SEGS = 6
for n in range(8):
    a = math.radians(22.5 + 45 * n)
    d = Vector((math.sin(a), math.cos(a), 0))
    back = n in (3, 4)
    step = 0.5 if back else 0.62
    lifts = [-0.2, -0.17, -0.08, 0.06, 0.24, 0.45]
    pts = [d * 0.7 + Vector((0, 0, 0.5))]
    for k in range(SEGS):
        pts.append(pts[-1] + d * step + Vector((0, 0, lifts[k])))
    radii = [0.42 - 0.055 * k for k in range(SEGS + 1)]
    L.chain(f"Tentacle{n}", pts, radii, ORANGE, segments=12, flat=0.82, weights=[(k + 1) / SEGS for k in range(SEGS)])

tris, per = L.triangle_count()
print("TRIANGLES", tris, "OBJECTS", len(per), "MAX", max(per.values()))
L.export(os.path.join(ROOT, "models", "Kraken.glb"), os.path.join(ROOT, "blender", "Kraken.blend"))
L.render_preview(os.path.join(ROOT, "previews", "Kraken.png"), target=(0, 0, 2.0), distance=11, height=2.5, angle_deg=-28)
print("DONE")
