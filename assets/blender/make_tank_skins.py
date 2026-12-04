# Big Tank skins (Base decorating plan, step 4b): ten semi-realistic Blender looks for the Big Tank
# at the back of every base, so players can flex. Each skin is one model with a frame, a stand,
# a back wall, sand, tinted glass and one signature detail.
#
#   blender --background --factory-startup --python make_tank_skins.py -- "<assets folder>"
#
# Writes assets/models/TankSkins.glb (+ TankSkins_manifest.json), src/shared/TankSkins.luau,
# assets/blender/TankSkins.blend and assets/previews/TankSkins.png (all ten on a sheet).
#
# Skin space (Roblox coords, 1 unit = 1 stud): origin = the plot floor top under the tank centre,
# i.e. plot-space (0, 0.8, 34.75) in src/server/Map/BigTank.luau. Front glass at z -8.25 (faces -Z,
# the base entrance), back wall at z +8.25, glass box x -25..25, sand top y 3.45, water top y 21.45.
# The game keeps its own Water, Header (with the Count text) and PromptPart; the skin gives glass
# (Glass, SideGlass), portholes (PortholeGlass) and a frame round the header (screen rect listed).
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(404)

X1 = 25.0
ZF, ZB = -8.25, 8.25
SAND = 3.45                  # sand top (plot FLOOR_Y 4.25 - floor 0.8)
TOP = SAND + 18.0            # water top
RIM = TOP                    # rim sits on top of the glass
HEADER = {"center": [0, TOP + 3.7, ZF - 0.05], "size": [30, 5]}

SKINS = []


def skin(id_, name, note, glass_tint, glass_t=0.65, sand=(240, 220, 170), sand_mat="Sand", glow=None, sparkle=None, trophy=None, default=False):
    m = bm.Model("TankSkin" + id_, note)
    info = {"id": id_, "name": name, "note": note, "glassTint": list(glass_tint), "glassTransparency": glass_t,
            "glow": glow or {}, "sparkle": sparkle or [], "header": HEADER}
    if trophy:
        info["trophy"] = trophy
    if default:
        info["default"] = True
    SKINS.append((m, info))
    # every skin: tinted glass + sand slab (separate named parts the game relies on)
    g = m.part("Glass", glass_tint, "Glass", glass_t, collide=True, fidelity="Box")
    g.cbox(0, SAND, ZF, 50.0, 18.0, 0.4, cut=0.02, bevel=0.0)
    sg = m.part("SideGlass", glass_tint, "Glass", glass_t, collide=True, fidelity="Default")
    for sx in (-1, 1):
        sg.cbox(sx * X1, SAND, 0, 0.4, 18.0, 16.5, cut=0.02, bevel=0.0)
    s = m.part("Sand", sand, sand_mat)
    sandbed(s)
    return m


# ---------------------------------------------------------------------------------------------
# shared shapes
# ---------------------------------------------------------------------------------------------
def sandbed(part):
    """Sand floor with gentle dunes, top around y 3.45."""
    n_x, n_z = 20, 7
    rows = []
    for i in range(n_x + 1):
        row = []
        for j in range(n_z + 1):
            x = -X1 + 0.2 + (2 * X1 - 0.4) * i / n_x
            z = ZF + 0.2 + (ZB - ZF - 0.4) * j / n_z
            y = SAND + 0.18 * math.sin(i * 0.9 + j * 0.6) + 0.1 * math.cos(i * 1.7 - j)
            if j == n_z:
                y += 0.35  # sand banks up against the back wall
            row.append(part.v(x, y, z))
        rows.append(row)
    bot = [[part.v(-X1 + 0.2 + (2 * X1 - 0.4) * i / n_x, SAND - 0.6, ZF + 0.2 + (ZB - ZF - 0.4) * j / n_z) for j in range(n_z + 1)] for i in range(n_x + 1)]
    faces = []
    for i in range(n_x):
        for j in range(n_z):
            faces.append(part.f([rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]))
    for i in range(n_x):  # front / back skirts
        faces.append(part.f([bot[i][0], bot[i + 1][0], rows[i + 1][0], rows[i][0]]))
        faces.append(part.f([rows[i][n_z], rows[i + 1][n_z], bot[i + 1][n_z], bot[i][n_z]]))
    for j in range(n_z):
        faces.append(part.f([rows[0][j], rows[0][j + 1], bot[0][j + 1], bot[0][j]]))
        faces.append(part.f([bot[n_x][j], bot[n_x][j + 1], rows[n_x][j + 1], rows[n_x][j]]))
    faces.append(part.f([bot[i][j] for i, j in [(0, 0), (0, n_z), (n_x, n_z), (n_x, 0)]]))
    part._closed(faces)


CORNERS = [(sx * X1, z) for sx in (-1, 1) for z in (ZF, ZB)]


def box_frame(pillar, rim, w=1.4, rim_h=1.0, bottom=True, bevel=0.12):
    for x, z in CORNERS:
        pillar.cbox(x, SAND - 0.3, z, w, 18.0 + 1.3, w, cut=0.18, bevel=bevel)
    for z in (ZF, ZB):
        rim.cbox(0, RIM, z, 2 * X1 + w, rim_h, w, cut=0.15, bevel=bevel)
    for sx in (-1, 1):
        rim.cbox(sx * X1, RIM, 0, w, rim_h, ZB - ZF, cut=0.15, bevel=bevel)
    if bottom:
        rim.cbox(0, SAND - 0.3, ZF, 2 * X1 + w, 0.8, w, cut=0.15, bevel=bevel)


def plank_stand(part, trim, y1=SAND - 0.4, inset=0.0, plank=1.1):
    """Stand under the tank, built from horizontal planks round a core."""
    w, d = 2 * X1 + 2 - inset, ZB - ZF + 2 - inset
    part.cbox(0, 0, 0, w - 0.4, y1, d - 0.4, cut=0.2, bevel=0.0)  # core
    y = 0.0
    k = 0
    while y < y1 - 0.05:
        h = min(plank, y1 - y)
        for z in (-d / 2, d / 2):
            part.cbox(0, y, z, w, h - 0.06, 0.35, cut=0.08, bevel=0.04)
        for sx in (-1, 1):
            part.cbox(sx * w / 2, y, 0, 0.35, h - 0.06, d, cut=0.08, bevel=0.04)
        y += h
        k += 1
    trim.cbox(0, y1, 0, w + 0.6, 0.45, d + 0.6, cut=0.2, bevel=0.1)


def back_panel(part, y0=SAND, y1=TOP + 0.5):
    part.cbox(0, y0, ZB + 0.35, 2 * X1, y1 - y0, 0.5, cut=0.05, bevel=0.0)


def header_frame(part, posts, thick=0.5):
    cx, cy, cz = HEADER["center"]
    w, h = HEADER["size"]
    part.cbox(cx, cy - h / 2 - thick, cz + 0.2, w + 2 * thick, thick, 0.8, cut=0.1, bevel=0.08)
    part.cbox(cx, cy + h / 2, cz + 0.2, w + 2 * thick, thick, 0.8, cut=0.1, bevel=0.08)
    for sx in (-1, 1):
        part.cbox(sx * (w / 2 + thick / 2), cy - h / 2, cz + 0.2, thick, h, 0.8, cut=0.1, bevel=0.06)
    part.cbox(cx, cy - h / 2, cz + 0.55, w, h, 0.25, cut=0.04, bevel=0.0)  # backing behind the Header part
    for sx in (-1, 1):
        posts.cbox(sx * 13, RIM + 0.9, ZF, 0.8, cy - h / 2 - thick - RIM - 0.9, 0.8, cut=0.12, bevel=0.06)


def blob(part, c, r, scale=(1, 1, 1), jitter=0.2, subdiv=2):
    part.ico(c, r, subdiv, scale=scale, jitter=jitter, rot=rng.uniform(0, TAU))


def crystal(part, base, height, radius, tilt=(0, 0)):
    b = Vector(base)
    d = Vector((tilt[0], 1, tilt[1])).normalized()
    top = b + d * height
    mid = b + d * height * 0.75
    part.cyl(tuple(b), tuple(mid), radius * 0.8, radius, segs=6, caps=True)
    part.cyl(tuple(mid), tuple(top), radius, 0.02, segs=6, caps=True)


def coral_branch(part, base, direction, length, radius, depth):
    d = Vector(direction).normalized()
    pts = [Vector(base)]
    for i in range(4):
        d = (d + Vector((rng.uniform(-0.25, 0.25), 0.2, rng.uniform(-0.25, 0.25)))).normalized()
        pts.append(pts[-1] + d * (length / 4))
    part.tube([tuple(p) for p in pts], [radius * (1 - 0.4 * i / 4) for i in range(5)], segs=6)
    part.ico(tuple(pts[-1]), radius * 0.55, 1)
    if depth > 0:
        for s in (-1, 1):
            nd = (d + Vector((s * 0.7, 0.1, s * rng.uniform(-0.5, 0.5)))).normalized()
            coral_branch(part, tuple(pts[-2]), nd, length * 0.62, radius * 0.7, depth - 1)


def rune_lines(part, cx, cy, z, size, seed, facing=-1):
    """A glowing rune: a few straight strokes on a vertical face (z = face plane)."""
    r = random.Random(seed)
    pts = [(cx + r.uniform(-1, 1) * size, cy + r.uniform(-1, 1) * size) for _ in range(4)]
    pts.append((cx, cy + size * 1.1))
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        part.cyl((ax, ay, z), (bx, by, z), 0.09, 0.09, segs=4)
    part.cyl((cx - size, cy - size * 1.1, z), (cx + size, cy - size * 1.1, z), 0.09, 0.09, segs=4)


def ring_rune(part, cx, cy, z, r_, segs=24):
    pts = [(cx + math.cos(TAU * k / segs) * r_, cy + math.sin(TAU * k / segs) * r_, z) for k in range(segs)]
    part.tube(pts, 0.14, segs=4, loop=True, up=(0, 0, 1))


def zigzag(part, x, y0, y1, z, w, steps, r_=0.18):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append((x + (w if i % 2 else -w) * (1 - t * 0.5), y0 + (y1 - y0) * t, z))
    for a, b in zip(pts[:-1], pts[1:]):
        part.cyl(a, b, r_ * 1.2, r_, segs=5)


def gem(part, c, r):
    part.ico(c, r, 0, scale=(1, 1.3, 1))


# ---------------------------------------------------------------------------------------------
# the ten skins
# ---------------------------------------------------------------------------------------------
def bamboo_hut():
    m = skin("BambooHut", "Bamboo Hut", "Default skin: bamboo frame with lashed joints, a woven reed back wall, a plank stand with rope and a thatch fringe along the front, with two tiki masks on the front pillars.",
             (170, 230, 245), default=True)
    bam = m.part("Bamboo", (205, 175, 100), "Wood", collide=True)
    node = m.part("BambooNodes", (160, 125, 65), "Wood")
    stand = m.part("Stand", (150, 105, 65), "WoodPlanks", collide=True, fidelity="Box")
    trim = m.part("StandTrim", (120, 85, 50), "Wood")
    rope = m.part("Rope", (220, 195, 140), "Fabric")
    reed = m.part("BackWall", (215, 190, 140), "Fabric")
    thatch = m.part("Thatch", (200, 165, 95), "Grass")
    tiki = m.part("Tiki", (130, 85, 50), "Wood")
    tikiAcc = m.part("TikiPaint", (255, 120, 80), "SmoothPlastic", accent=True)
    hdr = m.part("HeaderFrame", (150, 105, 65), "Wood")
    plank_stand(stand, trim)
    for x, z in CORNERS:
        bam.cyl((x, SAND - 0.3, z), (x, TOP + 1.2, z), 0.75, 0.7, segs=10)
        for k in range(5):
            y = SAND + 1.5 + k * 3.8
            node.cyl((x, y, z), (x, y + 0.35, z), 0.85, 0.85, segs=10)
    for z in (ZF, ZB):
        bam.cyl((-X1 - 0.6, RIM + 0.5, z), (X1 + 0.6, RIM + 0.5, z), 0.55, 0.55, segs=8)
    for sx in (-1, 1):
        bam.cyl((sx * X1, RIM + 0.5, ZF - 0.6), (sx * X1, RIM + 0.5, ZB + 0.6), 0.55, 0.55, segs=8)
    bam.cyl((-X1 - 0.6, SAND - 0.1, ZF), (X1 + 0.6, SAND - 0.1, ZF), 0.45, 0.45, segs=8)
    for x, z in CORNERS:  # rope lashings at the top corners
        for k in range(3):
            rope.cyl((x, RIM + 0.15 + k * 0.28, z), (x, RIM + 0.28 + k * 0.28, z), 0.82, 0.82, segs=10)
    # woven back wall: alternating strips
    reed.cbox(0, SAND, ZB + 0.55, 2 * X1, 18.5, 0.3, cut=0.05, bevel=0.0)
    for k in range(18):
        y = SAND + 0.5 + k * 1.0
        node.cbox(0, y, ZB + 0.3, 2 * X1 - 0.2, 0.35, 0.2, cut=0.05, bevel=0.0) if k % 2 else None
    # thatch fringe along the front rim
    for k in range(34):
        x = -X1 + 0.8 + k * (2 * X1 - 1.6) / 33
        thatch.cyl((x, RIM + 1.0, ZF - 0.6), (x + rng.uniform(-0.2, 0.2), RIM - 0.8 - rng.uniform(0, 0.5), ZF - 0.9), 0.55, 0.12, segs=4)
    # tiki masks on the front pillars
    for sx in (-1, 1):
        x = sx * X1
        tiki.cbox(x, SAND + 7.0, ZF - 0.9, 2.2, 3.4, 0.6, cut=0.25, bevel=0.15)
        for ex in (-0.5, 0.5):
            tikiAcc.cbox(x + ex, SAND + 9.0, ZF - 1.25, 0.5, 0.45, 0.2, cut=0.05, bevel=0.0)
        tikiAcc.cbox(x, SAND + 7.6, ZF - 1.25, 1.3, 0.35, 0.2, cut=0.05, bevel=0.0)
        tiki.cbox(x, SAND + 10.4, ZF - 0.9, 2.6, 0.5, 0.7, cut=0.2, bevel=0.1)
    header_frame(hdr, bam)


def coral_reef():
    m = skin("CoralReef", "Coral Reef", "Pillars of stacked pink coral rock, brain-coral bumps along the rim, branching coral bursting from the top corners, a reef-rock stand and a teal back wall with coral reliefs. Glowing anemones at the corners.",
             (150, 235, 230), sand=(250, 240, 220),
             glow={"parts": ["Glow"], "color": [90, 255, 220], "range": 8})
    rock = m.part("Frame", (230, 140, 135), "Sandstone", collide=True, fidelity="Default")
    brain = m.part("BrainCoral", (255, 170, 110), "SmoothPlastic", smooth=True)
    branch = m.part("Coral", (255, 110, 140), "SmoothPlastic", smooth=True)
    branch2 = m.part("CoralPurple", (180, 110, 255), "SmoothPlastic", smooth=True)
    stand = m.part("Stand", (150, 120, 120), "Sandstone", collide=True, fidelity="Box")
    trim = m.part("StandTrim", (120, 95, 100), "Sandstone")
    wall = m.part("BackWall", (30, 150, 160), "SmoothPlastic")
    relief = m.part("WallCoral", (40, 175, 175), "SmoothPlastic")
    glow = m.part("Glow", (90, 255, 220), "Neon")
    hdr = m.part("HeaderFrame", (230, 140, 135), "Sandstone")
    stand.cbox(0, 0, 0, 2 * X1 + 1.6, SAND - 0.4, ZB - ZF + 1.6, cut=0.6, bevel=0.3)
    for k in range(26):  # reef boulders round the stand
        a = TAU * k / 26
        x, z = math.cos(a) * (X1 + 0.8), math.sin(a) * (ZB + 0.8)
        x = max(-X1 - 0.8, min(X1 + 0.8, x * 1.2))
        blob(trim, (x, 1.2, z), rng.uniform(1.0, 1.6), scale=(1.3, 0.8, 1))
    for x, z in CORNERS:
        y = SAND - 0.3
        while y < TOP + 0.8:
            blob(rock, (x + rng.uniform(-0.2, 0.2), y + 0.8, z + rng.uniform(-0.2, 0.2)), 1.15, scale=(1, 0.8, 1), jitter=0.15)
            y += 1.3
    for z in (ZF, ZB):
        rock.cbox(0, RIM, z, 2 * X1 + 1.4, 1.0, 1.4, cut=0.3, bevel=0.3)
        for k in range(12):
            x = -X1 + 2 + k * 4.2
            brain.ico((x + rng.uniform(-0.5, 0.5), RIM + 1.0, z), rng.uniform(0.6, 0.9), 2, scale=(1, 0.65, 1), jitter=0.06)
    for sx in (-1, 1):
        rock.cbox(sx * X1, RIM, 0, 1.4, 1.0, ZB - ZF, cut=0.3, bevel=0.3)
    rock.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.4, cut=0.3, bevel=0.2)
    for x, z in CORNERS:
        for k in range(3):
            coral_branch(branch if k % 2 == 0 else branch2, (x, TOP + 1.5, z), (rng.uniform(-0.4, 0.4), 1, rng.uniform(-0.4, 0.4)), 3.2, 0.32, 2)
        for k in range(3):
            a = TAU * k / 3
            glow.ico((x + math.cos(a) * 1.0, SAND + 0.4, z + math.sin(a) * 1.0 - (0.8 if z < 0 else -0.8)), 0.35, 1)
    back_panel(wall)
    for k in range(9):
        coral_branch(relief, (-X1 + 3 + k * 5.5, SAND, ZB - 0.05), (0, 1, -0.05), rng.uniform(5, 9), 0.45, 2)
    header_frame(hdr, rock)


def pirate_galleon():
    m = skin("PirateGalleon", "Pirate Galleon", "A galleon: the stand is a curved wooden hull with brass portholes, the frame is dark ship timber with gold caps and rope rails, a plank back wall, and a mast with a skull flag at the back corner. Ship's wheel on the front of the hull.",
             (175, 220, 230))
    hull = m.part("Stand", (120, 75, 45), "WoodPlanks", collide=True, fidelity="Box")
    hullD = m.part("StandTrim", (85, 52, 32), "Wood")
    frame = m.part("Frame", (90, 58, 36), "Wood", collide=True)
    gold = m.part("Gold", (255, 196, 60), "Foil")
    rope = m.part("Rope", (220, 195, 140), "Fabric")
    wall = m.part("BackWall", (110, 72, 44), "WoodPlanks")
    brass = m.part("Brass", (205, 160, 70), "Metal")
    port = m.part("PortholeGlass", (120, 200, 230), "Glass", 0.3)
    sail = m.part("Flag", (25, 25, 30), "Fabric")
    skull = m.part("FlagSkull", (240, 236, 225), "SmoothPlastic")
    hdr = m.part("HeaderFrame", (90, 58, 36), "Wood")
    # hull: planks that bulge out at the middle
    for k in range(4):
        y0 = k * 0.78
        bulge = 0.5 * math.sin(math.pi * (k + 0.5) / 4)
        hull.cbox(0, y0, 0, 2 * X1 + 1.4 + bulge * 2, 0.74, ZB - ZF + 1.4 + bulge * 2, cut=1.2, bevel=0.08)
    hullD.cbox(0, SAND - 0.45, 0, 2 * X1 + 2.4, 0.5, ZB - ZF + 2.4, cut=1.2, bevel=0.12)
    for k in range(7):  # portholes on the front of the hull
        x = -X1 + 4 + k * 7.0
        if abs(x) < 3:
            continue
        brass.cyl((x, 1.6, ZF - 1.05), (x, 1.6, ZF - 1.35), 0.75, 0.75, segs=14)
        port.cyl((x, 1.6, ZF - 1.3), (x, 1.6, ZF - 1.4), 0.55, 0.55, segs=14)
    # ship's wheel at the front centre
    brass.cyl((0, 1.7, ZF - 1.2), (0, 1.7, ZF - 1.6), 0.3, 0.3, segs=10)
    wheel = [(math.cos(TAU * k / 20) * 1.3, 1.7 + math.sin(TAU * k / 20) * 1.3, ZF - 1.7) for k in range(20)]
    frame.tube(wheel, 0.12, segs=5, loop=True, up=(0, 0, 1))
    for k in range(8):
        a = TAU * k / 8
        frame.cyl((0, 1.7, ZF - 1.7), (math.cos(a) * 1.75, 1.7 + math.sin(a) * 1.75, ZF - 1.7), 0.09, 0.07, segs=5)
    box_frame(frame, frame, w=1.5, rim_h=1.1)
    for x, z in CORNERS:
        gold.cbox(x, TOP + 1.0, z, 1.9, 0.35, 1.9, cut=0.2, bevel=0.1)
        gold.ico((x, TOP + 1.65, z), 0.45, 1)
    # rope rail sagging between the front pillars
    for sx in (-1, 1):
        pts = [(sx * X1 * (1 - t), TOP - 0.5 - 1.6 * math.sin(math.pi * t / 2 + math.pi / 2 * 0) * math.sin(math.pi * t), ZF - 0.9) for t in [i / 10 for i in range(11)]]
        rope.tube(pts, 0.1, segs=5)
    back_panel(wall)
    for k in range(9):
        hullD.cbox(0, SAND + 1.0 + k * 2.0, ZB + 0.05, 2 * X1, 0.12, 0.1, cut=0.02, bevel=0.0)
    # mast + flag at the back-left corner
    mx, mz = -X1 + 1.5, ZB - 0.5
    frame.cyl((mx, TOP + 1.1, mz), (mx, TOP + 12, mz), 0.4, 0.3, segs=8)
    frame.cyl((mx - 3, TOP + 9.5, mz), (mx + 3, TOP + 9.5, mz), 0.18, 0.18, segs=6)
    sail.cbox(mx + 2.2, TOP + 8.3, mz, 4.0, 2.8, 0.08, cut=0.02, bevel=0.0)
    skull.ico((mx + 2.2, TOP + 9.9, mz - 0.1), 0.55, 1, scale=(1, 0.9, 0.3))
    skull.cbox(mx + 2.2, TOP + 8.9, mz - 0.1, 1.4, 0.25, 0.15, cut=0.03, bevel=0.0, rot=0.6)
    skull.cbox(mx + 2.2, TOP + 8.9, mz - 0.1, 1.4, 0.25, 0.15, cut=0.03, bevel=0.0, rot=-0.6)
    header_frame(hdr, frame)


def sunset_glass():
    m = skin("SunsetGlass", "Sunset Glass", "Matches the Sunset Lagoon look: a warm cream frame banded in coral and orange, pink-gold sand, warm glass, a back wall painted as a sunset sky with a glowing sun, and a string of lanterns along the front rim.",
             (255, 200, 170), glass_t=0.6, sand=(245, 200, 150),
             glow={"parts": ["Sun", "Lanterns"], "color": [255, 170, 110], "range": 10})
    frame = m.part("Frame", (250, 236, 210), "Limestone", collide=True)
    band = m.part("FrameBands", (255, 122, 112), "Limestone", accent=True)
    band2 = m.part("FrameOrange", (255, 150, 70), "Limestone")
    stand = m.part("Stand", (240, 220, 190), "Limestone", collide=True, fidelity="Box")
    trim = m.part("StandTrim", (255, 122, 112), "Limestone")
    sky = [m.part("WallSky1", (255, 160, 90), "SmoothPlastic"), m.part("WallSky2", (255, 120, 120), "SmoothPlastic"),
           m.part("WallSky3", (190, 100, 150), "SmoothPlastic"), m.part("WallSky4", (110, 80, 140), "SmoothPlastic")]
    sun = m.part("Sun", (255, 220, 140), "Neon")
    lant = m.part("Lanterns", (255, 170, 110), "Neon")
    rope = m.part("Rope", (90, 70, 55), "Fabric")
    hdr = m.part("HeaderFrame", (250, 236, 210), "Limestone")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.4, bevel=0.2)
    trim.cbox(0, SAND - 0.4, 0, 2 * X1 + 2.6, 0.45, ZB - ZF + 2.6, cut=0.3, bevel=0.12)
    for k in range(3):
        band2.cbox(0, 0.6 + k * 0.9, ZF - 1.02, 2 * X1 + 1.6, 0.2, 0.1, cut=0.02, bevel=0.0)
    for x, z in CORNERS:
        y, k = SAND - 0.3, 0
        while y < TOP + 0.9:
            h = min(2.4, TOP + 1.0 - y)
            (frame, band, frame, band2)[k % 4].cbox(x, y, z, 1.5, h, 1.5, cut=0.2, bevel=0.06)
            y += h
            k += 1
    for z in (ZF, ZB):
        frame.cbox(0, RIM, z, 2 * X1 + 1.5, 1.0, 1.5, cut=0.2, bevel=0.12)
        band.cbox(0, RIM + 1.0, z, 2 * X1 + 1.2, 0.25, 1.2, cut=0.15, bevel=0.05)
    for sx in (-1, 1):
        frame.cbox(sx * X1, RIM, 0, 1.5, 1.0, ZB - ZF, cut=0.2, bevel=0.12)
    frame.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.5, 0.8, 1.5, cut=0.2, bevel=0.1)
    # sunset sky back wall in four horizontal bands (orange at the bottom to purple at the top)
    hb = (TOP + 0.5 - SAND) / 4
    for k, part in enumerate(sky):
        part.cbox(0, SAND + k * hb, ZB + 0.35, 2 * X1, hb, 0.5, cut=0.05, bevel=0.0)
    sun.cyl((6, SAND + 6.0, ZB + 0.05), (6, SAND + 6.0, ZB + 0.1), 3.4, 3.4, segs=28)
    # lantern string along the front rim
    pts = [(-X1 + 1 + (2 * X1 - 2) * t, RIM - 0.2 - 1.2 * math.sin(math.pi * t * 4 % math.pi), ZF - 1.0) for t in [i / 40 for i in range(41)]]
    rope.tube(pts, 0.05, segs=4)
    for k in range(13):
        i = 1 + k * 3
        x, y, z = pts[i]
        lant.ico((x, y - 0.7, z), 0.38, 1, scale=(1, 1.3, 1))
    header_frame(hdr, frame)


def crystal_cavern():
    m = skin("CrystalCavern", "Crystal Cavern", "Dark cave-rock frame and stand overgrown with glowing violet and cyan crystal clusters, a rough cave back wall with crystals, and lilac sand.",
             (200, 180, 255), glass_t=0.62, sand=(185, 170, 205),
             glow={"parts": ["Crystals", "CrystalsCyan"], "color": [190, 120, 255], "range": 10})
    rock = m.part("Frame", (70, 62, 82), "Slate", collide=True, fidelity="Default")
    stand = m.part("Stand", (58, 52, 70), "Slate", collide=True, fidelity="Box")
    wall = m.part("BackWall", (45, 40, 58), "Slate")
    wallRock = m.part("WallRock", (62, 55, 75), "Slate")
    cry = m.part("Crystals", (190, 120, 255), "Neon")
    cry2 = m.part("CrystalsCyan", (110, 230, 255), "Neon")
    hdr = m.part("HeaderFrame", (70, 62, 82), "Slate")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.8, bevel=0.3)
    for k in range(22):
        x = -X1 - 0.5 + k * (2 * X1 + 1) / 21
        blob(stand, (x, 1.0 + rng.uniform(0, 1.2), ZF - 1.0), rng.uniform(0.9, 1.4), scale=(1.2, 0.9, 0.8))
    for x, z in CORNERS:
        y = SAND - 0.3
        while y < TOP + 0.6:
            blob(rock, (x + rng.uniform(-0.3, 0.3), y + 0.8, z + rng.uniform(-0.3, 0.3)), 1.2, scale=(1, 0.85, 1), jitter=0.25)
            y += 1.4
    for z in (ZF, ZB):
        rock.cbox(0, RIM, z, 2 * X1 + 1.4, 1.1, 1.5, cut=0.4, bevel=0.35)
    for sx in (-1, 1):
        rock.cbox(sx * X1, RIM, 0, 1.5, 1.1, ZB - ZF, cut=0.4, bevel=0.35)
    rock.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.5, cut=0.3, bevel=0.2)
    clusters = [(x, TOP + 1.3, z) for x, z in CORNERS] + [(x, SAND + 0.1, z - 0.9 if z < 0 else z) for x, z in CORNERS] + \
               [(-12, TOP + 1.1, ZF), (10, TOP + 1.1, ZF), (-X1 - 0.4, SAND + 9, ZF - 0.6), (X1 + 0.4, SAND + 13, ZF - 0.6)]
    for i, c in enumerate(clusters):
        for k in range(5):
            part = cry if (i + k) % 3 else cry2
            crystal(part, (c[0] + rng.uniform(-0.6, 0.6), c[1], c[2] + rng.uniform(-0.4, 0.4)), rng.uniform(1.2, 3.2), rng.uniform(0.25, 0.5),
                    (rng.uniform(-0.5, 0.5), rng.uniform(-0.4, 0.4)))
    back_panel(wall)
    for k in range(16):
        blob(wallRock, (rng.uniform(-X1 + 1, X1 - 1), rng.uniform(SAND, TOP), ZB - 0.2), rng.uniform(1.2, 2.6), scale=(1.2, 1, 0.4))
    for k in range(6):
        x = -X1 + 4 + k * 8.5
        for j in range(3):
            crystal(cry if k % 2 else cry2, (x + rng.uniform(-1, 1), SAND, ZB - 0.6), rng.uniform(1.5, 4.0), 0.4, (rng.uniform(-0.3, 0.3), -0.2))
    header_frame(hdr, rock)


def abyss_rune():
    m = skin("AbyssRune", "Abyss Rune", "Near-black obsidian frame and stand carved with glowing cyan runes, a deep-navy back wall with a glowing rune circle, and black sand.",
             (60, 120, 140), glass_t=0.55, sand=(45, 45, 55),
             glow={"parts": ["Runes"], "color": [90, 230, 255], "range": 9})
    obs = m.part("Frame", (28, 26, 36), "Basalt", collide=True)
    stand = m.part("Stand", (22, 20, 30), "Basalt", collide=True, fidelity="Box")
    trim = m.part("StandTrim", (45, 40, 60), "Basalt")
    wall = m.part("BackWall", (12, 20, 45), "SmoothPlastic")
    rune = m.part("Runes", (90, 230, 255), "Neon")
    hdr = m.part("HeaderFrame", (28, 26, 36), "Basalt")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.5, bevel=0.15)
    trim.cbox(0, SAND - 0.45, 0, 2 * X1 + 2.6, 0.5, ZB - ZF + 2.6, cut=0.4, bevel=0.1)
    for k in range(8):  # rune panels along the front of the stand
        x = -X1 + 3.5 + k * 6.2
        trim.cbox(x, 0.5, ZF - 1.05, 4.6, 2.2, 0.12, cut=0.1, bevel=0.0)
        rune_lines(rune, x, 1.6, ZF - 1.18, 0.7, k)
    for x, z in CORNERS:  # tapered obelisk pillars with a rune strip on the front
        obs.cbox(x, SAND - 0.3, z, 1.8, 2.0, 1.8, cut=0.3, bevel=0.1)
        obs.cbox(x, SAND + 1.7, z, 1.4, 17.0, 1.4, cut=0.25, bevel=0.0)
        obs.cyl((x, TOP + 0.9, z), (x, TOP + 2.6, z), 0.9, 0.05, segs=4, phase=math.pi / 4)
        if z < 0:
            for k in range(4):
                rune_lines(rune, x, SAND + 4 + k * 4, z - 0.75, 0.35, 10 + k + int(x))
    for z in (ZF, ZB):
        obs.cbox(0, RIM, z, 2 * X1 + 1.4, 1.0, 1.4, cut=0.2, bevel=0.1)
    for sx in (-1, 1):
        obs.cbox(sx * X1, RIM, 0, 1.4, 1.0, ZB - ZF, cut=0.2, bevel=0.1)
    obs.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.4, cut=0.2, bevel=0.1)
    rune.cbox(0, RIM + 0.35, ZF - 0.72, 2 * X1 - 2, 0.12, 0.06, cut=0.02, bevel=0.0)
    back_panel(wall)
    ring_rune(rune, 0, SAND + 9.5, ZB + 0.05, 6.0)
    ring_rune(rune, 0, SAND + 9.5, ZB + 0.05, 4.6)
    for k in range(8):
        a = TAU * k / 8
        rune_lines(rune, math.cos(a) * 5.3, SAND + 9.5 + math.sin(a) * 5.3, ZB + 0.05, 0.35, 30 + k)
    rune_lines(rune, 0, SAND + 9.5, ZB + 0.05, 1.6, 99)
    header_frame(hdr, obs)


def golden_throne():
    m = skin("GoldenThrone", "Golden Throne", "Royal: fluted gold columns with capitals and crowns on top, a red velvet stand trimmed in gold, a velvet back wall with a gold fish crest, and jewels set in the rim that sparkle.",
             (255, 235, 180), glass_t=0.62, sand=(255, 225, 150),
             sparkle=["Gems", "Gold"], glow={"parts": ["Gems"], "color": [255, 220, 140], "range": 6})
    gold = m.part("Gold", (255, 196, 60), "Foil", collide=True)
    goldD = m.part("GoldDark", (215, 150, 40), "Foil")
    velvet = m.part("Stand", (150, 25, 45), "Fabric", collide=True, fidelity="Box")
    wall = m.part("BackWall", (120, 20, 40), "Fabric")
    gems = m.part("Gems", (255, 60, 90), "Neon")
    gems2 = m.part("GemsBlue", (70, 140, 255), "Glass", 0.1)
    hdr = m.part("HeaderFrame", (255, 196, 60), "Foil")
    velvet.cbox(0, 0.3, 0, 2 * X1 + 1.6, SAND - 0.8, ZB - ZF + 1.6, cut=0.4, bevel=0.3)
    gold.cbox(0, 0, 0, 2 * X1 + 2.4, 0.4, ZB - ZF + 2.4, cut=0.4, bevel=0.1)
    gold.cbox(0, SAND - 0.5, 0, 2 * X1 + 2.4, 0.5, ZB - ZF + 2.4, cut=0.4, bevel=0.15)
    for k in range(9):  # gold studs on the velvet
        x = -X1 + 1 + k * 6.0
        goldD.ico((x, 1.7, ZF - 0.85), 0.28, 1)
    for x, z in CORNERS:
        gold.cyl((x, SAND - 0.3, z), (x, SAND + 0.5, z), 1.2, 1.1, segs=16)
        gold.cyl((x, SAND + 0.5, z), (x, TOP - 0.3, z), 0.75, 0.7, segs=16)
        for k in range(8):  # fluting
            a = TAU * k / 8
            goldD.cbox(x + math.cos(a) * 0.68, SAND + 0.8, z + math.sin(a) * 0.68, 0.16, 17.0, 0.16, cut=0.03, bevel=0.0, rot=-a)
        gold.cyl((x, TOP - 0.3, z), (x, TOP + 0.3, z), 0.75, 1.15, segs=16)
        # crown
        gold.cyl((x, TOP + 1.0, z), (x, TOP + 1.6, z), 0.9, 1.0, segs=16)
        for k in range(5):
            a = TAU * k / 5
            gold.cyl((x + math.cos(a) * 0.85, TOP + 1.6, z + math.sin(a) * 0.85), (x + math.cos(a) * 0.95, TOP + 2.6, z + math.sin(a) * 0.95), 0.22, 0.04, segs=4)
            gems.ico((x + math.cos(a) * 0.95, TOP + 1.3, z + math.sin(a) * 0.95), 0.16, 0)
    for z in (ZF, ZB):
        gold.cbox(0, RIM, z, 2 * X1 + 1.5, 1.0, 1.5, cut=0.2, bevel=0.2)
        for k in range(12):
            x = -X1 + 2.2 + k * 4.15
            (gems if k % 2 else gems2).ico((x, RIM + 0.5, z - 0.78 if z < 0 else z + 0.78), 0.32, 0, scale=(1, 1.3, 0.6))
    for sx in (-1, 1):
        gold.cbox(sx * X1, RIM, 0, 1.5, 1.0, ZB - ZF, cut=0.2, bevel=0.2)
    gold.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.5, 0.8, 1.5, cut=0.2, bevel=0.15)
    back_panel(wall)
    for k in range(10):  # velvet drape folds
        x = -X1 + 2.5 + k * 5.0
        wall.cyl((x, SAND, ZB + 0.05), (x, TOP + 0.4, ZB + 0.05), 0.5, 0.5, segs=8)
    # gold fish crest on the back wall
    goldD.ico((0, SAND + 10, ZB - 0.2), 3.0, 2, scale=(1.5, 0.9, 0.25))
    goldD.cbox(4.6, SAND + 8.2, ZB - 0.2, 2.2, 3.6, 0.4, cut=0.4, bevel=0.0)
    gems.ico((-2.6, SAND + 10.6, ZB - 0.5), 0.45, 1)
    header_frame(hdr, gold)
    gems.ico((0, HEADER["center"][1] + 3.3, ZF - 0.1), 0.6, 0, scale=(1, 1.4, 0.7))


def clamjaw_wreck():
    m = skin("ClamjawWreck", "Clamjaw's Wreck", "Boss trophy (beat Captain Clamjaw): a battered shipwreck frame of splintered planks with barnacles and chains, giant clam shells on the top corners, a rotten-hull back wall, and Clamjaw's huge claw mounted over the sign.",
             (160, 210, 200), glass_t=0.6, sand=(215, 200, 160), trophy="Captain Clamjaw")
    wood = m.part("Frame", (95, 72, 52), "Wood", collide=True)
    woodD = m.part("Splinters", (70, 52, 38), "Wood")
    stand = m.part("Stand", (85, 64, 46), "WoodPlanks", collide=True, fidelity="Box")
    barn = m.part("Barnacles", (200, 195, 180), "Slate")
    chain = m.part("Chain", (80, 78, 85), "CorrodedMetal")
    shell = m.part("ClamShells", (240, 215, 200), "Marble")
    pearl = m.part("Pearls", (250, 245, 255), "SmoothPlastic", smooth=True)
    wall = m.part("BackWall", (70, 60, 50), "WoodPlanks")
    claw = m.part("Claw", (235, 85, 60), "SmoothPlastic", smooth=True)
    clawT = m.part("ClawTips", (40, 30, 30), "SmoothPlastic")
    hdr = m.part("HeaderFrame", (95, 72, 52), "Wood")
    plank_stand(stand, woodD)
    for x, z in CORNERS:  # pillars: two leaning beams each
        wood.cbox(x, SAND - 0.3, z, 1.5, 19.2, 1.3, cut=0.2, bevel=0.05, rot=rng.uniform(-0.15, 0.15))
        woodD.cbox(x + rng.uniform(-0.3, 0.3), SAND + rng.uniform(6, 12), z, 1.9, 0.5, 1.7, cut=0.2, bevel=0.0, rot=0.3)
        for k in range(6):
            barn.ico((x + rng.uniform(-0.7, 0.7), SAND + rng.uniform(0, 8), z + (-0.75 if z < 0 else 0.75)), rng.uniform(0.15, 0.3), 1, scale=(1, 0.7, 1))
    for z in (ZF, ZB):  # broken rim planks with a gap
        wood.cbox(-X1 * 0.55, RIM, z, X1 * 0.95, 1.0, 1.4, cut=0.2, bevel=0.05, rot=0.0)
        wood.cbox(X1 * 0.55, RIM, z, X1 * 0.85, 1.0, 1.4, cut=0.2, bevel=0.05)
        woodD.cbox(0.8, RIM + 0.2, z, 4.0, 0.6, 1.0, cut=0.1, bevel=0.0, rot=0.25)
    for sx in (-1, 1):
        wood.cbox(sx * X1, RIM, 0, 1.4, 1.0, ZB - ZF, cut=0.2, bevel=0.05)
    wood.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.4, cut=0.2, bevel=0.05)
    # chains draped across the front
    for sx in (-1, 1):
        pts = [(sx * X1 * (1 - t), TOP - 0.3 - 2.5 * math.sin(math.pi * t), ZF - 0.9) for t in [i / 12 for i in range(13)]]
        for i in range(12):
            chain.tube([pts[i], pts[i + 1]], 0.13, segs=5)
    # giant clams on the top corners, open, with a pearl
    for x, z in CORNERS:
        c = (x, TOP + 1.2, z)
        shell.ico(c, 1.6, 2, scale=(1.2, 0.35, 1.0))
        shell.ico((c[0], c[1] + 0.9, c[2] + (0.9 if z < 0 else -0.9)), 1.6, 2, scale=(1.2, 0.35, 1.0), rot=0)
        pearl.ico((c[0], c[1] + 0.55, c[2]), 0.5, 2)
    back_panel(wall)
    for k in range(5):
        woodD.cbox(rng.uniform(-X1 + 3, X1 - 3), SAND + rng.uniform(2, 14), ZB + 0.05, rng.uniform(3, 6), 0.4, 0.15, cut=0.05, bevel=0.0, rot=rng.uniform(-0.4, 0.4))
    for k in range(30):
        barn.ico((rng.uniform(-X1 + 1, X1 - 1), SAND + rng.uniform(0, 6), ZB + 0.05), rng.uniform(0.2, 0.4), 1, scale=(1, 0.8, 0.6))
    header_frame(hdr, wood)
    # Clamjaw's claw mounted above the header
    cy = HEADER["center"][1] + HEADER["size"][1] / 2 + 1.2
    claw.ico((-1.5, cy + 1.0, ZF + 0.3), 2.0, 2, scale=(1.6, 1.0, 0.6))
    claw.ico((1.8, cy + 2.6, ZF + 0.3), 1.2, 2, scale=(1.7, 0.6, 0.5), rot=0.0)
    claw.ico((2.0, cy + 0.2, ZF + 0.3), 1.0, 2, scale=(1.6, 0.55, 0.5))
    clawT.cyl((4.0, cy + 2.6, ZF + 0.3), (5.0, cy + 2.2, ZF + 0.3), 0.3, 0.02, segs=6)
    clawT.cyl((3.6, cy + 0.2, ZF + 0.3), (4.6, cy + 0.6, ZF + 0.3), 0.3, 0.02, segs=6)
    wood.cbox(-1.5, cy - 1.0, ZF + 0.3, 3.0, 0.6, 1.0, cut=0.2, bevel=0.1)


def matriarch_lantern():
    m = skin("MatriarchLantern", "Matriarch's Lantern", "Boss trophy (beat the Lantern Matriarch): a deep-sea angler tank. Dark navy frame with glowing bioluminescent spots, a row of fangs along the top front, an abyss back wall full of glowing specks, and the Matriarch's lantern lure arching over the tank from the back.",
             (80, 120, 170), glass_t=0.55, sand=(60, 70, 95), trophy="The Lantern Matriarch",
             glow={"parts": ["Lure", "Spots"], "color": [120, 255, 230], "range": 14, "main": "Lure"})
    skinp = m.part("Frame", (35, 40, 80), "SmoothPlastic", collide=True)
    stand = m.part("Stand", (28, 30, 62), "Slate", collide=True, fidelity="Box")
    teeth = m.part("Fangs", (240, 238, 225), "SmoothPlastic")
    gum = m.part("Gums", (170, 50, 80), "SmoothPlastic")
    spots = m.part("Spots", (120, 255, 230), "Neon")
    wall = m.part("BackWall", (10, 14, 35), "SmoothPlastic")
    stalk = m.part("LureStalk", (45, 50, 95), "SmoothPlastic", smooth=True)
    lure = m.part("Lure", (140, 255, 235), "Neon")
    hdr = m.part("HeaderFrame", (35, 40, 80), "SmoothPlastic")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=1.0, bevel=0.4)
    for k in range(14):
        spots.ico((-X1 + 1 + k * 3.7, 1.6 + 0.5 * math.sin(k), ZF - 1.0), 0.22, 1)
    for x, z in CORNERS:
        skinp.cyl((x, SAND - 0.3, z), (x, TOP + 0.6, z), 0.95, 0.8, segs=12)
        for k in range(5):
            spots.ico((x + (0.0), SAND + 2 + k * 3.6, z + (-0.85 if z < 0 else 0.85)), 0.2, 1)
    for z in (ZF, ZB):
        skinp.cyl((-X1, RIM + 0.5, z), (X1, RIM + 0.5, z), 0.8, 0.8, segs=12)
    for sx in (-1, 1):
        skinp.cyl((sx * X1, RIM + 0.5, ZF), (sx * X1, RIM + 0.5, ZB), 0.8, 0.8, segs=12)
    skinp.cyl((-X1, SAND, ZF), (X1, SAND, ZF), 0.55, 0.55, segs=10)
    # fangs + gums along the top front
    gum.cbox(0, RIM - 0.6, ZF - 0.7, 2 * X1, 0.7, 0.5, cut=0.15, bevel=0.1)
    for k in range(22):
        x = -X1 + 1.5 + k * (2 * X1 - 3) / 21
        teeth.cyl((x, RIM - 0.5, ZF - 0.95), (x, RIM - 0.5 - rng.uniform(1.0, 2.0), ZF - 1.05), 0.32, 0.02, segs=5)
    back_panel(wall)
    for k in range(60):
        spots.ico((rng.uniform(-X1 + 0.5, X1 - 0.5), rng.uniform(SAND + 0.5, TOP), ZB + 0.05), rng.uniform(0.06, 0.16), 0)
    # the lure: a stalk from the back-centre arching forward over the tank, glowing bulb at the end
    pts = []
    for i in range(14):
        t = i / 13
        pts.append((0, RIM + 1.0 + 9.0 * math.sin(math.pi * t * 0.85), ZB + 0.5 - (ZB - ZF + 2) * t))
    stalk.tube(pts, [0.55 - 0.03 * i for i in range(14)], segs=8)
    tip = pts[-1]
    lure.ico((tip[0], tip[1] - 1.3, tip[2]), 1.1, 2, scale=(1, 1.15, 1))
    stalk.cyl(tip, (tip[0], tip[1] - 0.4, tip[2]), 0.3, 0.3, segs=6)
    header_frame(hdr, skinp)


def tidewyrm_storm():
    m = skin("TidewyrmStorm", "Tidewyrm's Storm", "Boss trophy (beat the Old Tidewyrm): weathered lighthouse-stone pillars with the Tidewyrm's scaly teal coils wrapped round them and its head rearing over the sign, foam-crested waves along the stand, and a storm-grey back wall split by glowing lightning.",
             (140, 190, 200), glass_t=0.6, sand=(170, 175, 180), trophy="Old Tidewyrm",
             glow={"parts": ["Lightning", "Eyes"], "color": [255, 240, 140], "range": 12})
    stone = m.part("Frame", (220, 215, 200), "Limestone", collide=True)
    stoneD = m.part("FrameDark", (150, 150, 145), "Limestone")
    stand = m.part("Stand", (90, 100, 110), "Slate", collide=True, fidelity="Box")
    foam = m.part("Foam", (235, 245, 250), "SmoothPlastic", smooth=True)
    wave = m.part("Waves", (40, 110, 130), "SmoothPlastic", smooth=True)
    coil = m.part("Coils", (40, 160, 150), "SmoothPlastic", smooth=True)
    belly = m.part("Fins", (220, 80, 70), "SmoothPlastic")
    eyes = m.part("Eyes", (255, 240, 140), "Neon")
    wall = m.part("BackWall", (70, 78, 90), "Slate")
    cloud = m.part("Clouds", (95, 102, 115), "SmoothPlastic", smooth=True)
    bolt = m.part("Lightning", (255, 240, 140), "Neon")
    hdr = m.part("HeaderFrame", (220, 215, 200), "Limestone")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.5, bevel=0.2)
    for k in range(18):  # waves with foam crests round the front of the stand
        x = -X1 - 0.5 + k * (2 * X1 + 1) / 17
        wave.ico((x, 1.4, ZF - 1.0), 1.5, 2, scale=(1.3, 0.9, 0.6))
        foam.ico((x + 0.6, 2.4, ZF - 1.2), 0.7, 1, scale=(1.4, 0.6, 0.7))
    for x, z in CORNERS:
        y, k = SAND - 0.3, 0
        while y < TOP + 0.9:
            h = min(1.6, TOP + 1.0 - y)
            (stone if k % 2 == 0 else stoneD).cbox(x, y, z, 1.6 - 0.02 * k, h - 0.05, 1.6 - 0.02 * k, cut=0.25, bevel=0.08)
            y += h
            k += 1
    for z in (ZF, ZB):
        stone.cbox(0, RIM, z, 2 * X1 + 1.6, 1.0, 1.6, cut=0.25, bevel=0.15)
    for sx in (-1, 1):
        stone.cbox(sx * X1, RIM, 0, 1.6, 1.0, ZB - ZF, cut=0.25, bevel=0.15)
    stone.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.6, 0.8, 1.6, cut=0.2, bevel=0.1)
    # serpent coils spiralling up the two front pillars, then along the front rim to the head
    for sx in (-1, 1):
        x = sx * X1
        pts = []
        for i in range(40):
            t = i / 39
            a = t * TAU * 2.5 + (0 if sx < 0 else math.pi)
            pts.append((x + math.cos(a) * 1.5, SAND + 0.5 + t * 17.5, ZF + math.sin(a) * 1.5))
        for i in range(12):
            t = (i + 1) / 12
            pts.append((x * (1 - t * 0.85), RIM + 1.2 + 0.8 * math.sin(t * TAU * 1.5), ZF - 0.4))
        coil.tube(pts, [0.75 + 0.15 * math.sin(i * 0.5) for i in range(len(pts))], segs=10)
        for i in range(2, len(pts) - 2, 4):  # red dorsal fins
            p = pts[i]
            belly.cbox(p[0], p[1] + 0.5, p[2], 0.5, 0.8, 0.12, cut=0.05, bevel=0.0)
    # the head rearing over the sign
    hy = HEADER["center"][1] + HEADER["size"][1] / 2 + 1.8
    coil.tube([(-3.8, RIM + 1.4, ZF - 0.4), (-2.5, hy - 1.5, ZF - 0.3), (-0.5, hy, ZF - 0.6)], [0.9, 0.85, 0.8], segs=10)
    coil.ico((0.8, hy + 0.4, ZF - 0.8), 1.5, 2, scale=(1.5, 0.9, 1.0))
    coil.cbox(2.6, hy - 0.4, ZF - 0.8, 2.0, 0.6, 1.4, cut=0.3, bevel=0.1)  # jaw
    belly.cbox(0.4, hy + 1.2, ZF - 0.8, 0.3, 1.4, 0.15, cut=0.05, bevel=0.0, rot=0.3)
    for dz in (-0.75, 0.75):
        eyes.ico((1.8, hy + 0.8, ZF - 0.8 + dz), 0.25, 1)
    back_panel(wall)
    for k in range(9):
        cloud.ico((rng.uniform(-X1 + 3, X1 - 3), rng.uniform(TOP - 5, TOP - 0.5), ZB - 0.1), rng.uniform(2.0, 3.5), 2, scale=(1.6, 0.8, 0.35))
    zigzag(bolt, -12, TOP - 2.0, SAND + 3, ZB - 0.15, 1.6, 6)
    zigzag(bolt, 14, TOP - 1.5, SAND + 6, ZB - 0.15, 1.2, 5)
    header_frame(hdr, stone)


# ---------------------------------------------------------------------------------------------
# Tide Glass Skins pass (store chat): three skins you can only get from the game pass
# ---------------------------------------------------------------------------------------------
def moonlit_pearl():
    m = skin("MoonlitPearl", "Moonlit Pearl", "Pass skin (Tide Glass Skins): pearly white frame with silver trim and pearl beads, a night-sky back wall with a glowing moon and stars, pale moon-sand, and a giant pearl in an open shell crowning the sign.",
             (215, 215, 255), glass_t=0.62, sand=(225, 225, 240),
             glow={"parts": ["Moon", "Stars", "Pearl"], "color": [210, 220, 255], "range": 12, "main": "Moon"}, sparkle=["Pearls"])
    nacre = m.part("Frame", (238, 236, 245), "Marble", collide=True)
    silver = m.part("Silver", (190, 195, 210), "Metal")
    beads = m.part("Pearls", (250, 245, 255), "SmoothPlastic", smooth=True)
    stand = m.part("Stand", (60, 62, 100), "Marble", collide=True, fidelity="Box")
    wall = m.part("BackWall", (20, 26, 60), "SmoothPlastic")
    moon = m.part("Moon", (230, 235, 255), "Neon")
    stars = m.part("Stars", (210, 220, 255), "Neon")
    shell = m.part("Shell", (245, 220, 230), "Marble", smooth=True)
    pearl = m.part("Pearl", (250, 248, 255), "Neon")
    hdr = m.part("HeaderFrame", (238, 236, 245), "Marble")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.5, bevel=0.2)
    silver.cbox(0, SAND - 0.45, 0, 2 * X1 + 2.6, 0.45, ZB - ZF + 2.6, cut=0.4, bevel=0.1)
    for k in range(17):
        beads.ico((-X1 + k * (2 * X1) / 16, 1.6, ZF - 1.05), 0.34, 2)
    for x, z in CORNERS:
        nacre.cyl((x, SAND - 0.3, z), (x, TOP + 0.4, z), 0.85, 0.8, segs=16)
        for k in range(6):
            beads.ico((x, SAND + 1 + k * 3.2, z + (-0.82 if z < 0 else 0.82)), 0.26, 1)
        silver.cyl((x, TOP + 0.4, z), (x, TOP + 0.9, z), 1.1, 1.1, segs=16)
        beads.ico((x, TOP + 1.5, z), 0.6, 2)
    for z in (ZF, ZB):
        nacre.cbox(0, RIM, z, 2 * X1 + 1.4, 1.0, 1.4, cut=0.3, bevel=0.25)
        silver.cbox(0, RIM + 1.0, z, 2 * X1 + 1.0, 0.18, 1.0, cut=0.1, bevel=0.0)
    for sx in (-1, 1):
        nacre.cbox(sx * X1, RIM, 0, 1.4, 1.0, ZB - ZF, cut=0.3, bevel=0.25)
    nacre.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.4, cut=0.2, bevel=0.15)
    back_panel(wall)
    moon.cyl((-10, SAND + 11, ZB + 0.05), (-10, SAND + 11, ZB + 0.1), 3.2, 3.2, segs=28)
    wall.cyl((-8.6, SAND + 11.8, ZB - 0.05), (-8.6, SAND + 11.8, ZB), 2.8, 2.8, segs=28)  # crescent shadow
    for k in range(40):
        stars.ico((rng.uniform(-X1 + 0.5, X1 - 0.5), rng.uniform(SAND + 3, TOP), ZB + 0.05), rng.uniform(0.08, 0.2), 0)
    header_frame(hdr, silver)
    cy = HEADER["center"][1] + HEADER["size"][1] / 2 + 0.6
    shell.ico((0, cy + 0.4, ZF + 0.3), 2.2, 2, scale=(1.2, 0.35, 0.9))
    shell.ico((0, cy + 2.3, ZF + 1.3), 2.2, 2, scale=(1.2, 0.35, 0.9))
    pearl.ico((0, cy + 1.4, ZF + 0.2), 1.0, 2)


def aurora_jelly():
    m = skin("AuroraJelly", "Aurora Jelly", "Pass skin (Tide Glass Skins): a frame of soft see-through jelly glass in pink and cyan, glowing jellyfish lamps drifting along the top with trailing tentacles, and an aurora of green, teal and violet ribbons across a deep-blue back wall.",
             (200, 235, 255), glass_t=0.6, sand=(205, 225, 240),
             glow={"parts": ["Jellies", "Aurora"], "color": [170, 255, 230], "range": 10, "main": "Jellies"})
    jp = m.part("Frame", (255, 150, 210), "Glass", 0.25, collide=True)
    jc = m.part("FrameCyan", (120, 230, 255), "Glass", 0.25)
    stand = m.part("Stand", (40, 60, 110), "SmoothPlastic", collide=True, fidelity="Box")
    trim = m.part("StandTrim", (120, 230, 255), "Glass", 0.2)
    wall = m.part("BackWall", (12, 24, 60), "SmoothPlastic")
    aur = m.part("Aurora", (120, 255, 190), "Neon")
    aur2 = m.part("AuroraViolet", (190, 130, 255), "Neon")
    jel = m.part("Jellies", (255, 170, 230), "Neon")
    tent = m.part("Tentacles", (200, 230, 255), "Glass", 0.3)
    hdr = m.part("HeaderFrame", (120, 230, 255), "Glass", 0.25)
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=1.0, bevel=0.4)
    trim.cbox(0, SAND - 0.5, 0, 2 * X1 + 2.6, 0.5, ZB - ZF + 2.6, cut=1.0, bevel=0.2)
    for x, z in CORNERS:  # wobbly jelly-glass columns of soft beads, pink and cyan in turn
        y, k = SAND - 0.3, 0
        while y < TOP + 0.5:
            (jp if k % 2 == 0 else jc).ico((x + 0.15 * math.sin(k), y + 0.6, z), 0.95, 2, scale=(1, 0.75, 1), jitter=0.03)
            y += 1.15
            k += 1
    for z in (ZF, ZB):
        jc.cyl((-X1, RIM + 0.5, z), (X1, RIM + 0.5, z), 0.7, 0.7, segs=12)
    for sx in (-1, 1):
        jp.cyl((sx * X1, RIM + 0.5, ZF), (sx * X1, RIM + 0.5, ZB), 0.7, 0.7, segs=12)
    jp.cyl((-X1, SAND, ZF), (X1, SAND, ZF), 0.5, 0.5, segs=10)
    for k in range(5):  # jellyfish lamps along the front rim
        x = -X1 + 5 + k * 10
        y = RIM + 2.6 + 0.6 * math.sin(k * 1.7)
        jel.ico((x, y, ZF - 0.6), 1.1, 2, scale=(1, 0.75, 1))
        for t in range(5):
            a = TAU * t / 5
            pts = [(x + math.cos(a) * 0.6 + 0.25 * math.sin(i * 0.9 + t), y - 0.4 - i * 0.55, ZF - 0.6 + math.sin(a) * 0.6) for i in range(7)]
            tent.tube(pts, [0.1 - 0.01 * i for i in range(7)], segs=4)
    back_panel(wall)
    for band, (part, y0, amp, ph) in enumerate(((aur, SAND + 12, 1.6, 0.0), (aur2, SAND + 9.5, 1.2, 1.3), (aur, SAND + 14.5, 1.0, 2.4))):
        pts = [(-X1 + 0.5 + t * (2 * X1 - 1) / 30, y0 + amp * math.sin(t * 0.45 + ph), ZB + 0.05) for t in range(31)]
        part.tube(pts, [0.25 + 0.15 * math.sin(t * 0.3 + band) for t in range(31)], segs=5, up=(0, 0, 1))
    header_frame(hdr, jc)


def sunset_koi():
    m = skin("SunsetKoi", "Sunset Koi", "Pass skin (Tide Glass Skins): glossy red-lacquer frame with black and gold caps, lily pads and lotus flowers along the rim, glowing paper lanterns on the corners, and orange-and-white koi swimming across a sunset back wall.",
             (255, 215, 180), glass_t=0.62, sand=(235, 205, 160),
             glow={"parts": ["Lanterns", "Sun"], "color": [255, 170, 100], "range": 10, "main": "Lanterns"})
    red = m.part("Frame", (200, 40, 40), "SmoothPlastic", collide=True)
    black = m.part("Lacquer", (30, 22, 24), "SmoothPlastic")
    gold = m.part("Gold", (255, 196, 60), "Foil")
    stand = m.part("Stand", (60, 30, 28), "Wood", collide=True, fidelity="Box")
    pads = m.part("LilyPads", (70, 160, 80), "SmoothPlastic")
    lotus = m.part("Lotus", (255, 170, 200), "SmoothPlastic", smooth=True)
    lant = m.part("Lanterns", (255, 160, 90), "Neon")
    sky1 = m.part("WallSky1", (255, 175, 100), "SmoothPlastic")
    sky2 = m.part("WallSky2", (240, 110, 110), "SmoothPlastic")
    sun = m.part("Sun", (255, 220, 140), "Neon")
    koi = m.part("Koi", (255, 120, 40), "SmoothPlastic", smooth=True)
    koiW = m.part("KoiWhite", (250, 245, 240), "SmoothPlastic", smooth=True)
    hdr = m.part("HeaderFrame", (30, 22, 24), "SmoothPlastic")
    stand.cbox(0, 0, 0, 2 * X1 + 2, SAND - 0.4, ZB - ZF + 2, cut=0.3, bevel=0.15)
    gold.cbox(0, SAND - 0.45, 0, 2 * X1 + 2.6, 0.45, ZB - ZF + 2.6, cut=0.3, bevel=0.1)
    for k in range(8):
        gold.cbox(-X1 + 3 + k * 6.3, 0.8, ZF - 1.02, 3.5, 0.15, 0.1, cut=0.02, bevel=0.0)
    for x, z in CORNERS:
        red.cbox(x, SAND - 0.3, z, 1.4, 19.2, 1.4, cut=0.2, bevel=0.1)
        black.cbox(x, SAND - 0.3, z, 1.8, 0.8, 1.8, cut=0.2, bevel=0.1)
        black.cbox(x, TOP + 0.9, z, 1.9, 0.5, 1.9, cut=0.2, bevel=0.1)
        gold.cyl((x, TOP + 1.4, z), (x, TOP + 2.0, z), 0.5, 0.2, segs=8)
        # paper lantern hanging off the front corners
        if z < 0:
            black.cyl((x, TOP + 0.2, z - 0.9), (x, TOP - 0.6, z - 0.9), 0.05, 0.05, segs=4)
            lant.ico((x, TOP - 1.6, z - 0.9), 0.75, 2, scale=(1, 1.25, 1))
            black.cyl((x, TOP - 0.75, z - 0.9), (x, TOP - 0.55, z - 0.9), 0.4, 0.4, segs=8)
            black.cyl((x, TOP - 2.65, z - 0.9), (x, TOP - 2.45, z - 0.9), 0.4, 0.4, segs=8)
    for z in (ZF, ZB):
        red.cbox(0, RIM, z, 2 * X1 + 1.4, 0.9, 1.4, cut=0.2, bevel=0.12)
        black.cbox(0, RIM + 0.9, z, 2 * X1 + 1.8, 0.3, 1.8, cut=0.2, bevel=0.08)
    for sx in (-1, 1):
        red.cbox(sx * X1, RIM, 0, 1.4, 0.9, ZB - ZF, cut=0.2, bevel=0.12)
    red.cbox(0, SAND - 0.3, ZF, 2 * X1 + 1.4, 0.8, 1.4, cut=0.2, bevel=0.1)
    for k in range(7):  # lily pads with a lotus on every other one
        x = -X1 + 4 + k * 7.0
        pads.cyl((x, RIM + 1.2, ZF), (x, RIM + 1.3, ZF), 0.9, 0.9, segs=12)
        if k % 2 == 0:
            for p in range(6):
                a = TAU * p / 6
                lotus.ico((x + math.cos(a) * 0.35, RIM + 1.55, ZF + math.sin(a) * 0.35), 0.35, 1, scale=(0.6, 1.3, 0.6), rot=-a)
            gold.ico((x, RIM + 1.65, ZF), 0.18, 1)
    sky1.cbox(0, SAND, ZB + 0.35, 2 * X1, 9.5, 0.5, cut=0.05, bevel=0.0)
    sky2.cbox(0, SAND + 9.5, ZB + 0.35, 2 * X1, TOP + 0.5 - SAND - 9.5, 0.5, cut=0.05, bevel=0.0)
    sun.cyl((12, SAND + 9.5, ZB + 0.05), (12, SAND + 9.5, ZB + 0.1), 3.6, 3.6, segs=28)
    for k, (kx, ky, flip) in enumerate(((-16, SAND + 6, 1), (-4, SAND + 12, -1), (6, SAND + 4.5, 1))):
        body = [(kx + flip * t * 1.1, ky + 0.6 * math.sin(t * 0.8), ZB - 0.2) for t in range(7)]
        koi.tube(body, [0.55, 0.85, 0.95, 0.9, 0.7, 0.45, 0.2], segs=8)
        koiW.ico((kx + flip * 2.2, ky + 0.55, ZB - 0.55), 0.45, 1, scale=(1.2, 0.8, 0.5))
        tail = body[-1]
        koi.ico((tail[0] + flip * 0.6, tail[1], ZB - 0.2), 0.7, 1, scale=(0.8, 1.2, 0.2))
    header_frame(hdr, red)


# ---------------------------------------------------------------------------------------------
def export_and_write():
    manifest = {"version": 1, "models": {}}
    layout = []
    for idx, (model, info) in enumerate(SKINS):
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a] = min(mins[a], q[a])
                    maxs[a] = max(maxs[a], q[a])
        parts = {}
        for p in model.parts:
            smooth = p.extra.pop("smooth", False)
            obj = p.finish(empty)
            if smooth:
                for poly in obj.data.polygons:
                    poly.use_smooth = True
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "collide": p.collide, "fidelity": p.fidelity, "smooth": smooth,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons), **p.extra}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts, **info}
        info["bboxMin"], info["bboxMax"], info["parts"], info["empty"] = mins, maxs, parts, empty
        col, row = idx % 5, idx // 5
        empty.location = bm.R2B(col * 62, 0, row * -40)
        tris = sum(v["tris"] for v in parts.values())
        print("SKIN", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)], "tris", tris,
              "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "TankSkins_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1, default=str)
    glb = os.path.join(models_dir, "TankSkins.glb")
    # export with every skin at the origin (positions only matter inside each model)
    saved = [(info["empty"], info["empty"].location.copy()) for _, info in SKINS]
    for e, _ in saved:
        e.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    for e, loc in saved:
        e.location = loc
    print("EXPORTED", glb)
    write_luau()


def lua_val(v, ind=1):
    pad = "\t" * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        return "{\n" + ",\n".join(f"{pad}\t{k} = {lua_val(x, ind + 1)}" for k, x in v.items()) + ",\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            return "{ " + ", ".join(f"{x:g}" for x in v) + " }"
        return "{ " + ", ".join(lua_val(x, ind) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v)
    if v is None:
        return "nil"
    return f"{v:g}"


def write_luau():
    L = [
        "-- Written by assets/blender/make_tank_skins.py: don't edit by hand, re-run the script.",
        "-- Big Tank skins (assets/models/TankSkins.glb). In the place: templates are ServerStorage.TankSkins.<model>.",
        "-- Skin space: origin = plot floor top under the tank centre = plot-space (0, 0.8, 34.75) in",
        "-- server/Map/BigTank.luau, front glass at z -8.25 (faces -Z), glass box x -25..25, sand top y 3.45.",
        "-- The game keeps its own Water, Header (Count text) and PromptPart: `header` is the rect the skin's",
        "-- HeaderFrame surrounds (model space). Glass / SideGlass / PortholeGlass are separate parts.",
        "-- id -> { model, name, note, parts, glassTint, glassTransparency, glow = { parts, color, range, main? }",
        "--   (Neon parts to light), sparkle = parts to give Sparkles, header, trophy = boss that unlocks it, default,",
        "--   pass = Config.Store pass that grants it (no gem/cash price) }.",
        "return {",
    ]
    for model, info in SKINS:
        entry = {"model": model.name, "name": info["name"], "note": info["note"], "parts": list(info["parts"].keys()),
                 "glassTint": info["glassTint"], "glassTransparency": info["glassTransparency"]}
        if info["glow"]:
            entry["glow"] = info["glow"]
        if info["sparkle"]:
            entry["sparkle"] = info["sparkle"]
        entry["header"] = info["header"]
        for k in ("trophy", "default", "pass"):
            if k in info:
                entry[k] = info[k]
        L.append(f"\t{info['id']} = {lua_val(entry, 1)},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", "TankSkins.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


def render_sheet():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sky")
    world.color = (0.55, 0.72, 0.85)
    sc.world = world
    for o in bpy.data.objects:  # the preview renderer draws glass solid: hide it so the insides show
        if o.name.endswith("__Glass") or o.name.endswith("__SideGlass"):
            o.hide_render = True
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_end = 2000
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 330
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    # front three-quarter view over the 5 x 2 grid
    target = bm.R2B(124, 10, -40)
    cam.location = bm.R2B(124 - 160, 150, -40 - 330)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 2400, 1300
    sc.render.filepath = os.path.join(ROOT, "previews", "TankSkins.png")
    bpy.ops.render.render(write_still=True)
    # close-ups: front view of each skin, two rows of five in one image would be small, so one per row
    for row in (0, 1, 2):
        target = bm.R2B(124, 12, row * -40)
        cam.location = bm.R2B(124, 30, row * -40 - 300)
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.ortho_scale = 320
        sc.render.resolution_x, sc.render.resolution_y = 2400, 560
        sc.render.filepath = os.path.join(ROOT, "previews", f"TankSkins_Row{row + 1}.png")
        bpy.ops.render.render(write_still=True)
    print("SHEET done")


def main():
    bm.clear_scene()
    bamboo_hut()
    coral_reef()
    pirate_galleon()
    sunset_glass()
    crystal_cavern()
    abyss_rune()
    golden_throne()
    clamjaw_wreck()
    matriarch_lantern()
    tidewyrm_storm()
    moonlit_pearl()
    SKINS[-1][1]["pass"] = "TideSkins"
    aurora_jelly()
    SKINS[-1][1]["pass"] = "TideSkins"
    sunset_koi()
    SKINS[-1][1]["pass"] = "TideSkins"
    export_and_write()
    render_sheet()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "TankSkins.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
