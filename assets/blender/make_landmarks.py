# Sunset Lagoon landmarks kit (Sunset Lagoon look plan, step 3): semi-realistic Blender models
# that give the home beach its own silhouette at golden hour. Places and props only (creatures stay
# box-mobs). Sunset palette: coral pink, sunset orange, teal, sand gold, warm cream, purple shadows.
#
#   blender --background --factory-startup --python make_landmarks.py -- "<assets folder>"
#
# Writes assets/models/LandmarksKit.glb (+ LandmarksKit_manifest.json), src/shared/LandmarkModels.luau,
# assets/blender/LandmarksKit.blend and two previews: assets/previews/LandmarksKit.png (every piece in a
# row) and assets/previews/LandmarksKit_Beach.png (the home beach with the suggested spots).
# Same conventions as build_models.py / make_plaza.py: Roblox coordinates, 1 unit = 1 stud,
# origin = bottom centre, front = -Z (the sea side). Glowing parts are Neon and are listed under
# `glow` in LandmarkModels.luau so the game can add PointLights and switch them on at sunset.
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(71)

# Sunset Lagoon palette
CORAL = (255, 122, 112)
CORAL_D = (220, 88, 96)
ORANGE = (255, 150, 70)
TEAL = (40, 180, 175)
TEAL_D = (25, 120, 125)
SAND_GOLD = (232, 196, 120)
CREAM = (250, 236, 210)
ROCK = (196, 142, 120)        # warm sandstone, lit by the low sun
ROCK_D = (150, 100, 98)
STACK = (112, 86, 108)        # sea stacks: purple-grey so they read as silhouettes
STACK_L = (140, 106, 112)
WOOD = (150, 105, 70)
WOOD_D = (110, 75, 50)
IRON = (52, 46, 58)
GOLD = (255, 196, 60)
GLOW_WARM = (255, 200, 120)
GLOW_PINK = (255, 140, 170)
GLOW_ORANGE = (255, 160, 70)
GLOW_TEAL = (90, 255, 220)

ITEMS = []


def item(name, note, spots, glow=None, extra=None):
    m = bm.Model("Landmark" + name, note)
    ITEMS.append((m, {"id": name, "note": note, "spots": spots, "glow": glow or {}, **(extra or {})}))
    return m


def spot(x, z, yaw=0, y=0):
    return {"x": x, "y": y, "z": z, "yaw": yaw}


# ---------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------
def blob(part, c, r, scale=(1, 1, 1), jitter=0.22, subdiv=2):
    part.ico(c, r, subdiv, scale=scale, jitter=jitter, rot=rng.uniform(0, TAU))


def loft(part, rings):
    """Closed surface through rings of points (same count each), bottom and top capped."""
    vs = [[part.vv(p) for p in ring] for ring in rings]
    n = len(rings[0])
    faces = []
    for a, b in zip(vs[:-1], vs[1:]):
        for k in range(n):
            faces.append(part.f([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]))
    faces.append(part.f(list(reversed(vs[0]))))
    faces.append(part.f(vs[-1]))
    part._closed(faces)


def noise_ring(cx, y, cz, r, n, phases, amp, sx=1.0, sz=1.0):
    pts = []
    for k in range(n):
        a = TAU * k / n
        w = 1 + amp * (math.sin(a * 3 + phases[0]) * 0.5 + math.sin(a * 5 + phases[1]) * 0.3 + math.sin(a * 7 + phases[2]) * 0.2)
        pts.append((cx + math.cos(a) * r * w * sx, y, cz + math.sin(a) * r * w * sz))
    return pts


def coral_branch(part, base, direction, length, radius, depth, spread=0.6):
    """Branching coral: a tube that forks `depth` times, tips curling up."""
    d = Vector(direction).normalized()
    pts = [Vector(base)]
    segs = 4
    for i in range(1, segs + 1):
        d = (d + Vector((rng.uniform(-0.2, 0.2), 0.18, rng.uniform(-0.2, 0.2)))).normalized()
        pts.append(pts[-1] + d * (length / segs))
    part.tube([tuple(p) for p in pts], [radius * (1 - 0.45 * i / segs) for i in range(segs + 1)], segs=6)
    part.ico(tuple(pts[-1]), radius * 0.6, 1)
    if depth > 0:
        for s in (-1, 1):
            nd = (d + Vector((s * spread * rng.uniform(0.6, 1.2), 0.1, s * spread * rng.uniform(-0.6, 0.6)))).normalized()
            coral_branch(part, tuple(pts[-2]), nd, length * 0.65, radius * 0.7, depth - 1, spread)


def brain_coral(part, c, r):
    part.ico(c, r, 2, scale=(1, 0.7, 1), jitter=0.06)


def kelp_drape(part, top, length, sway, width=0.18):
    pts = []
    for i in range(10):
        t = i / 9
        pts.append((top[0] + math.sin(t * 5 + sway) * 0.5, top[1] - length * t, top[2] + math.cos(t * 4 + sway) * 0.3))
    part.tube(pts, [width * (1 - 0.5 * i / 9) for i in range(10)], segs=5)


def anemone(glow, stem, c, r):
    stem.cyl((c[0], c[1], c[2]), (c[0], c[1] + r * 0.8, c[2]), r * 0.55, r * 0.7, segs=8)
    for k in range(7):
        a = TAU * k / 7
        tip = (c[0] + math.cos(a) * r * 0.9, c[1] + r * 1.5, c[2] + math.sin(a) * r * 0.9)
        glow.tube([(c[0] + math.cos(a) * r * 0.4, c[1] + r * 0.75, c[2] + math.sin(a) * r * 0.4), tip], [r * 0.16, r * 0.08], segs=4)
    glow.ico((c[0], c[1] + r * 0.85, c[2]), r * 0.35, 1)


def starfish(part, c, r, rot):
    for k in range(5):
        a = rot + TAU * k / 5
        part.cbox(c[0] + math.cos(a) * r * 0.45, c[1], c[2] + math.sin(a) * r * 0.45, r * 0.9, 0.18, r * 0.28, cut=0.08, bevel=0.05, rot=-a)
    part.cyl((c[0], c[1], c[2]), (c[0], c[1] + 0.2, c[2]), r * 0.25, r * 0.2, segs=10)


# ---------------------------------------------------------------------------------------------
# 1. Coral-rock archway over the shoreline
# ---------------------------------------------------------------------------------------------
ARCH_R, ARCH_CY, SINK = 16.0, 12.0, 2.0


def coral_arch():
    m = item("CoralArch", "Big coral-rock archway that stands over the shoreline (walk through it from the beach to the sea, "
             "openings face -Z/+Z). About 22 studs clear between the legs and 19+ studs headroom. Sinks 2 studs into the sand.",
             [spot(100, 4), spot(-100, 4)],
             glow={"parts": ["Glow"], "color": list(GLOW_TEAL), "range": 14},
             extra={"sink": SINK})
    rock = m.part("Rock", ROCK, "Sandstone", collide=True, fidelity="Default")
    pink = m.part("RockPink", (226, 150, 132), "Sandstone", collide=True, fidelity="Default")
    dark = m.part("RockDark", ROCK_D, "Sandstone")
    coral = m.part("Coral", CORAL, "SmoothPlastic", smooth=True)
    orange = m.part("CoralOrange", ORANGE, "SmoothPlastic", smooth=True)
    crust = m.part("CoralCrust", (238, 112, 108), "SmoothPlastic", smooth=True)
    kelp = m.part("Kelp", TEAL, "SmoothPlastic")
    glow = m.part("Glow", GLOW_TEAL, "Neon")
    stem = m.part("Stems", TEAL_D, "SmoothPlastic")
    y0 = 0.0
    # legs: stacked boulders, wider at the bottom
    for sx in (-1, 1):
        y = y0
        while y < ARCH_CY + 1:
            t = y / ARCH_CY
            r = 5.2 - 1.6 * t
            c = (sx * (ARCH_R + rng.uniform(-0.6, 0.6)), y + r * 0.6, rng.uniform(-0.8, 0.8))
            blob(pink if int(y) % 3 == 1 else rock, c, r, scale=(1.0, 0.75, 1.25), jitter=0.2)
            # encrusting coral patches on the sea and beach faces
            for dz in (-1, 1):
                if rng.random() < 0.6:
                    crust.ico((c[0] + rng.uniform(-1.5, 1.5), c[1] + rng.uniform(-0.8, 0.8), c[2] + dz * r * 1.12), rng.uniform(1.4, 2.2), 2,
                              scale=(1.3, 0.9, 0.16), jitter=0.12)
            y += r * 0.9
        for k in range(5):  # boulders at the foot
            a = rng.uniform(0, TAU)
            blob(dark, (sx * ARCH_R + math.cos(a) * 5.5, y0 + 1.2, math.sin(a) * 5.0), rng.uniform(1.4, 2.4), scale=(1, 0.7, 1), jitter=0.25)
    # the span: boulders along a half circle
    n = 13
    for i in range(n + 1):
        a = math.pi * i / n
        x, y = math.cos(a) * ARCH_R, ARCH_CY + SINK + math.sin(a) * (ARCH_R - 2.0)
        blob(pink if i % 3 == 1 else rock, (x, y, rng.uniform(-0.5, 0.5)), 3.4 + 0.4 * math.sin(a), scale=(1.15, 0.9, 1.25), jitter=0.18)
        for dz in (-1, 1):
            if rng.random() < 0.5:
                crust.ico((x, y + rng.uniform(-1, 1), dz * 4.0), rng.uniform(1.5, 2.3), 2, scale=(1.3, 0.9, 0.16), jitter=0.12)
        if i % 2 == 0:
            blob(dark, (x * 1.04, y + 1.8, rng.uniform(-2.0, 2.0)), 1.6, scale=(1, 0.6, 1), jitter=0.3)
    # corals on the crown and shoulders
    for i in range(1, n):
        a = math.pi * i / n
        x, y = math.cos(a) * ARCH_R, ARCH_CY + SINK + math.sin(a) * (ARCH_R - 2.0) + 2.8
        part = coral if i % 3 else orange
        if i % 2:
            for _ in range(2):
                coral_branch(part, (x + rng.uniform(-1, 1), y - 0.4, rng.uniform(-2, 2)), (rng.uniform(-0.3, 0.3), 1, rng.uniform(-0.3, 0.3)), 5.0, 0.5, 2)
        else:
            brain_coral(part, (x, y - 0.4, rng.uniform(-2, 2)), 2.1)
            brain_coral(orange if part is coral else coral, (x + 1.5, y - 0.8, rng.uniform(-2, 2)), 1.3)
    # kelp hanging from the underside of the span
    for i in range(2, n - 1, 2):
        a = math.pi * i / n
        x, y = math.cos(a) * (ARCH_R - 0.5), ARCH_CY + SINK + math.sin(a) * (ARCH_R - 2.0) - 2.8
        for dz in (-2.2, 2.2):
            kelp_drape(kelp, (x, y, dz), rng.uniform(3, 6), rng.uniform(0, TAU))
    # glowing anemones round the feet
    for sx in (-1, 1):
        for k in range(4):
            a = rng.uniform(0, TAU)
            anemone(glow, stem, (sx * ARCH_R + math.cos(a) * 4.6, y0 + 1.6 + rng.uniform(0, 1.5), math.sin(a) * 4.2), rng.uniform(0.5, 0.8))


# ---------------------------------------------------------------------------------------------
# 2. Lantern lighthouse (replaces the plain red/white block tower in HubDecor)
# ---------------------------------------------------------------------------------------------
LH_TOP = 31.0


def lighthouse():
    m = item("Lighthouse", "Lantern lighthouse, about 42 tall: cream stone tower with coral-pink bands on a rock plinth, "
             "door and lit windows facing the sea (-Z), a railed gallery and a glass lantern room with a glowing lamp "
             "(put the big PointLight / SpotLight in Lamp), teal copper roof with a fish weathervane.",
             [spot(320, 60, 0)],
             glow={"parts": ["Lamp", "Windows"], "color": list(GLOW_WARM), "range": 60, "main": "Lamp"},
             extra={"lamp": [0, LH_TOP + 3.0, 0]})
    stone = m.part("Stone", CREAM, "Limestone", collide=True, fidelity="Default")
    band = m.part("Bands", CORAL, "Limestone")
    rock = m.part("Rock", ROCK, "Sandstone", collide=True, fidelity="Default")
    wood = m.part("Door", WOOD_D, "Wood")
    win = m.part("Windows", GLOW_WARM, "Neon")
    iron = m.part("Iron", IRON, "Metal")
    glass = m.part("Glass", (255, 236, 200), "Glass", 0.4)
    lamp = m.part("Lamp", GLOW_WARM, "Neon")
    roof = m.part("Roof", TEAL, "Metal")
    gold = m.part("Gold", GOLD, "Foil")
    # rock plinth
    for k in range(9):
        a = TAU * k / 9 + rng.uniform(-0.1, 0.1)
        blob(rock, (math.cos(a) * 7.0, 1.4, math.sin(a) * 7.0), rng.uniform(2.2, 3.0), scale=(1.1, 0.7, 1.1))
    rock.cyl((0, 0, 0), (0, 2.6, 0), 7.6, 7.2, segs=18)
    # tower: courses, every third one a coral band, with a small lip between
    y, k = 2.6, 0
    while y < LH_TOP - 0.1:
        h = 2.0
        t0, t1 = (y - 2.6) / (LH_TOP - 2.6), (y + h - 2.6) / (LH_TOP - 2.6)
        r0, r1 = 5.6 - 1.7 * t0, 5.6 - 1.7 * t1
        (band if k % 3 == 2 else stone).cyl((0, y, 0), (0, y + h, 0), r0, r1, segs=20)
        if k % 3 == 2:
            stone.cyl((0, y + h - 0.12, 0), (0, y + h + 0.12, 0), r1 + 0.2, r1 + 0.2, segs=20)
        y += h
        k += 1
    # door + lit windows facing the sea
    wood.cbox(0, 2.6, -5.35, 2.4, 3.6, 0.8, cut=0.1, bevel=0.05)
    stone.cbox(0, 6.2, -5.4, 3.0, 0.5, 1.0, cut=0.1, bevel=0.1)
    for wy, wz in ((11.0, 1), (18.0, -1), (24.0, 1)):
        rr = 5.6 - 1.7 * ((wy - 2.6) / (LH_TOP - 2.6))
        a = -math.pi / 2 + wz * 0.6
        win.cbox(math.cos(a) * rr, wy, math.sin(a) * rr, 1.0, 1.7, 0.5, cut=0.05, bevel=0.0, rot=-(a + math.pi / 2))
        stone.cbox(math.cos(a) * (rr + 0.1), wy + 1.7, math.sin(a) * (rr + 0.1), 1.5, 0.3, 0.6, cut=0.05, bevel=0.05, rot=-(a + math.pi / 2))
    # gallery deck + railing
    stone.cyl((0, LH_TOP, 0), (0, LH_TOP + 0.6, 0), 5.4, 5.4, segs=24)
    band.cyl((0, LH_TOP - 0.7, 0), (0, LH_TOP, 0), 4.0, 5.2, segs=24)
    for k in range(16):
        a = TAU * k / 16
        iron.cyl((math.cos(a) * 5.0, LH_TOP + 0.6, math.sin(a) * 5.0), (math.cos(a) * 5.0, LH_TOP + 2.0, math.sin(a) * 5.0), 0.08, 0.08, segs=4)
    iron.tube([(math.cos(TAU * k / 24) * 5.0, LH_TOP + 2.0, math.sin(TAU * k / 24) * 5.0) for k in range(24)], 0.1, segs=4, loop=True)
    # lantern room
    iron.cyl((0, LH_TOP + 0.6, 0), (0, LH_TOP + 1.0, 0), 3.2, 3.2, segs=16)
    for k in range(8):
        a = TAU * k / 8
        iron.cyl((math.cos(a) * 3.0, LH_TOP + 1.0, math.sin(a) * 3.0), (math.cos(a) * 3.0, LH_TOP + 5.6, math.sin(a) * 3.0), 0.12, 0.12, segs=4)
    glass.cyl((0, LH_TOP + 1.0, 0), (0, LH_TOP + 5.6, 0), 2.9, 2.9, segs=16)
    lamp.ico((0, LH_TOP + 3.0, 0), 1.3, 2)
    lamp.cyl((0, LH_TOP + 1.0, 0), (0, LH_TOP + 2.0, 0), 0.5, 0.7, segs=8)
    # roof, finial, fish weathervane
    roof.cyl((0, LH_TOP + 5.6, 0), (0, LH_TOP + 6.0, 0), 3.6, 3.6, segs=16)
    roof.cyl((0, LH_TOP + 6.0, 0), (0, LH_TOP + 9.4, 0), 3.5, 0.4, segs=16)
    gold.ico((0, LH_TOP + 9.6, 0), 0.4, 1)
    iron.cyl((0, LH_TOP + 9.6, 0), (0, LH_TOP + 11.2, 0), 0.06, 0.06, segs=4)
    gold.ico((0, LH_TOP + 11.0, 0), 0.5, 2, scale=(2.2, 0.8, 0.25))
    gold.cbox(1.4, LH_TOP + 10.6, 0, 0.7, 0.8, 0.12, cut=0.03, bevel=0.0)


# ---------------------------------------------------------------------------------------------
# 3. Lantern string between two driftwood poles
# ---------------------------------------------------------------------------------------------
STRING_HALF = 12.0


def lantern_string():
    m = item("LanternString", "Glowing paper-lantern string between two driftwood poles 24 studs apart (poles at x +-12, "
             "10 tall). Seven lanterns in orange / pink / cream hang along a sagging rope. Line several up across the beach.",
             [spot(-75, 42, 0), spot(75, 42, 0), spot(-200, 42, 0), spot(200, 42, 0), spot(-120, 100, 90), spot(120, 100, 90)],
             glow={"parts": ["GlowOrange", "GlowPink", "GlowCream"], "color": list(GLOW_ORANGE), "range": 10})
    wood = m.part("Poles", WOOD, "Wood", collide=True, fidelity="Box")
    rope = m.part("Rope", (90, 70, 55), "Fabric")
    caps = m.part("Caps", WOOD_D, "Wood")
    glows = [m.part("GlowOrange", GLOW_ORANGE, "Neon"), m.part("GlowPink", GLOW_PINK, "Neon"), m.part("GlowCream", GLOW_WARM, "Neon")]
    top = 9.4
    for sx in (-1, 1):
        x = sx * STRING_HALF
        pts = [(x + math.sin(t * 2.0) * 0.25, t * 10.0, math.cos(t * 3) * 0.15) for t in [i / 6 for i in range(7)]]
        wood.tube(pts, [0.42, 0.38, 0.36, 0.34, 0.32, 0.3, 0.28], segs=7)
        wood.cyl((x, 0, 0), (x, 0.4, 0), 0.9, 0.7, segs=8)  # footing
        wood.cyl((x - sx * 0.1, top + 0.2, 0), (x - sx * 1.2, top + 0.2, 0), 0.16, 0.14, segs=5)  # arm
    # sagging rope
    n = 25
    rpts = []
    for i in range(n):
        t = i / (n - 1)
        x = -STRING_HALF + 1.2 + (2 * STRING_HALF - 2.4) * t
        rpts.append((x, top - 2.2 * math.sin(math.pi * t), 0))
    rope.tube(rpts, 0.06, segs=4)
    for j in range(7):
        t = (j + 1) / 8
        x = -STRING_HALF + 1.2 + (2 * STRING_HALF - 2.4) * t
        yr = top - 2.2 * math.sin(math.pi * t)
        drop = 0.6 + 0.3 * (j % 2)
        rope.cyl((x, yr, 0), (x, yr - drop, 0), 0.03, 0.03, segs=4)
        cy = yr - drop - 0.7
        g = glows[j % 3]
        g.ico((x, cy, 0), 0.55, 2, scale=(1, 1.25, 1))
        caps.cyl((x, cy + 0.6, 0), (x, cy + 0.78, 0), 0.32, 0.26, segs=8)
        caps.cyl((x, cy - 0.78, 0), (x, cy - 0.6, 0), 0.26, 0.32, segs=8)
        caps.cyl((x, cy - 0.78, 0), (x, cy - 1.1, 0), 0.05, 0.02, segs=4)  # tassel


# ---------------------------------------------------------------------------------------------
# 4. Tide pools
# ---------------------------------------------------------------------------------------------
def tide_pool(name, rx, rz, n_rocks, spots_):
    m = item(name, f"Rocky tide pool about {rx * 2:.0f} x {rz * 2:.0f} studs: a ring of sandstone rocks round shallow "
             "teal water, with coral, a starfish, shells and glowing anemones. Flat bottom: sit it on the sand.",
             spots_, glow={"parts": ["Glow"], "color": list(GLOW_TEAL), "range": 8})
    rock = m.part("Rock", ROCK, "Sandstone", collide=True, fidelity="Default")
    dark = m.part("RockDark", ROCK_D, "Sandstone")
    floor = m.part("Floor", (200, 168, 110), "Sand")
    water = m.part("Water", (70, 200, 200), "Glass", 0.35)
    coral = m.part("Coral", CORAL, "SmoothPlastic", smooth=True)
    star = m.part("Starfish", ORANGE, "SmoothPlastic")
    shells = m.part("Shells", CREAM, "Marble")
    glow = m.part("Glow", GLOW_TEAL, "Neon")
    stem = m.part("Stems", TEAL_D, "SmoothPlastic")
    ph = [rng.uniform(0, TAU) for _ in range(3)]
    loft(floor, [noise_ring(0, 0, 0, 1.0, 24, ph, 0.12, rx, rz), noise_ring(0, 0.25, 0, 1.0, 24, ph, 0.12, rx, rz)])
    loft(water, [noise_ring(0, 0.25, 0, 0.98, 24, ph, 0.12, rx, rz), noise_ring(0, 0.7, 0, 0.98, 24, ph, 0.12, rx, rz)])
    for k in range(n_rocks):
        a = TAU * k / n_rocks + rng.uniform(-0.12, 0.12)
        r = rng.uniform(1.1, 1.9) * (rx + rz) / 10
        (rock if k % 3 else dark).ico((math.cos(a) * rx * 1.02, r * 0.45, math.sin(a) * rz * 1.02), r, 2,
                                      scale=(1.2, 0.65, 1.0), jitter=0.22, rot=-a)
    coral_branch(coral, (rx * 0.35, 0.3, -rz * 0.2), (0.2, 1, 0), 1.6, 0.18, 2, 0.8)
    brain_coral(coral, (-rx * 0.4, 0.3, rz * 0.25), 0.7)
    starfish(star, (-rx * 0.1, 0.32, -rz * 0.35), 0.9, rng.uniform(0, TAU))
    bm.scallop_shell(shells, (rx * 0.1, 0.3, rz * 0.45), (1, 0, 0), (0, 1, 0), size=0.5)
    bm.scallop_shell(shells, (rx * 0.7, 0.8, rz * 0.6), (0, 0, 1), (0, 1, 0), size=0.45)
    for k in range(3):
        a = rng.uniform(0, TAU)
        anemone(glow, stem, (math.cos(a) * rx * 0.55, 0.25, math.sin(a) * rz * 0.55), rng.uniform(0.35, 0.5))


# ---------------------------------------------------------------------------------------------
# 5. Sea stacks on the horizon
# ---------------------------------------------------------------------------------------------
def rock_column(part, band, cx, cz, height, r_base, r_top, seed, layers=18, n=12):
    r = random.Random(seed)
    ph = [r.uniform(0, TAU) for _ in range(3)]
    rings, drift = [], [0.0, 0.0]
    for i in range(layers + 1):
        t = i / layers
        y = height * t
        rad = r_base + (r_top - r_base) * t ** 0.8
        if 0 < i < layers and r.random() < 0.25:
            rad *= 1.15  # ledge
        drift[0] += r.uniform(-0.6, 0.6)
        drift[1] += r.uniform(-0.6, 0.6)
        phs = [p + i * 0.35 for p in ph]
        rings.append(noise_ring(cx + drift[0], y, cz + drift[1], rad, n, phs, 0.22))
        if 0 < i < layers and i % 4 == 0:  # paler strata band
            band.loftring = True
            loft(band, [noise_ring(cx + drift[0], y - 0.4, cz + drift[1], rad * 1.04, n, phs, 0.22),
                        noise_ring(cx + drift[0], y + 0.4, cz + drift[1], rad * 1.04, n, phs, 0.22)])
    loft(part, rings)
    return rings[-1][0][1], (cx + drift[0], cz + drift[1])


def sea_stack(name, spires, spots_, note):
    m = item(name, note, spots_, extra={"horizon": True})
    rock = m.part("Rock", STACK, "Slate", collide=True, fidelity="Box")
    band = m.part("Strata", STACK_L, "Slate")
    grass = m.part("Grass", (90, 120, 70), "Grass")
    rubble = m.part("Rubble", STACK, "Slate")
    for (sx, sz, h, rb, rt, seed) in spires:
        top_y, (tx, tz) = rock_column(rock, band, sx, sz, h, rb, rt, seed)
        for k in range(6):  # tufts of grass on top
            a = TAU * k / 6
            grass.cyl((tx + math.cos(a) * rt * 0.5, top_y - 0.5, tz + math.sin(a) * rt * 0.5),
                      (tx + math.cos(a) * rt * 0.55, top_y + 1.4, tz + math.sin(a) * rt * 0.55), rt * 0.35, 0.1, segs=5)
        for k in range(7):  # fallen rocks round the foot
            a = rng.uniform(0, TAU)
            blob(rubble, (sx + math.cos(a) * rb * 1.2, 1.0, sz + math.sin(a) * rb * 1.2), rng.uniform(2.0, 4.0), scale=(1, 0.6, 1))


# ---------------------------------------------------------------------------------------------
def export_and_write():
    manifest = {"version": 1, "models": {}}
    layout_x = 0.0
    for model, info in ITEMS:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a] = min(mins[a], q[a])
                    maxs[a] = max(maxs[a], q[a])
        # origin = bottom centre: shift every part so the bbox bottom sits at y 0 and x/z are centred
        off = [-(mins[0] + maxs[0]) / 2, -mins[1], -(mins[2] + maxs[2]) / 2]
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                vert.co = bm.R2B(q[0] + off[0], q[1] + off[1], q[2] + off[2])
        mins = [mins[a] + off[a] for a in range(3)]
        maxs = [maxs[a] + off[a] for a in range(3)]
        info["offset"] = off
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
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts,
                                          **{k: v for k, v in info.items() if k != "offset"}}
        info["bboxMin"], info["bboxMax"], info["parts"] = mins, maxs, parts
        info["empty"] = empty
        empty.location = bm.R2B(layout_x - mins[0], 0, -400)
        layout_x += maxs[0] - mins[0] + 8
        tris = sum(v["tris"] for v in parts.values())
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)], "tris", tris,
              "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "LandmarksKit_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1, default=str)
    glb = os.path.join(models_dir, "LandmarksKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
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
        "-- Written by assets/blender/make_landmarks.py: don't edit by hand, re-run the script.",
        "-- Sunset Lagoon landmarks kit: semi-realistic Blender landmarks for the home beach (assets/models/LandmarksKit.glb).",
        "-- In the place: templates are ServerStorage.LandmarksKit.<model> (pivot = bottom centre, front = -Z = the sea side).",
        "-- name -> { model, note, size = bounding box in studs, parts, spots = suggested world spots",
        "--   { x, y, z, yaw (degrees, 0 = front faces the sea) }, glow = { parts = Neon parts to light, color, range",
        "--   (PointLight range), main = the part for the big light }, plus extras: sink (studs to sink into the",
        "--   sand), lamp (lighthouse lamp centre, model space), horizon (place far out as a silhouette) }.",
        "return {",
    ]
    for model, info in ITEMS:
        mn, mx = info["bboxMin"], info["bboxMax"]
        entry = {"model": model.name, "note": info["note"],
                 "size": [round(mx[a] - mn[a], 2) for a in range(3)],
                 "parts": list(info["parts"].keys()),
                 "spots": info["spots"]}
        if info["glow"]:
            entry["glow"] = info["glow"]
        for k in ("sink", "horizon"):
            if k in info:
                entry[k] = info[k]
        if "lamp" in info:
            o = info["offset"]
            entry["lamp"] = [round(info["lamp"][a] + o[a], 2) for a in range(3)]
        L.append(f"\t{info['id']} = {lua_val(entry, 1)},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", "LandmarkModels.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


# ---------------------------------------------------------------------------------------------
# previews
# ---------------------------------------------------------------------------------------------
def place(name, x, y, z, yaw_deg=0.0, scale=1.0):
    info = next(i for m, i in ITEMS if i["id"] == name)
    e = bpy.data.objects.new(f"P_{name}_{x:.0f}_{z:.0f}", None)
    bpy.context.scene.collection.objects.link(e)
    for ch in info["empty"].children:
        c = ch.copy()
        bpy.context.scene.collection.objects.link(c)
        c.parent = e
        c.hide_render = False
    e.location = bm.R2B(x, y, z)
    e.rotation_euler = (0, 0, math.radians(-yaw_deg))
    e.scale = (scale, scale, scale)
    return e


def flat(name, color, x, z, sx, sz, y=0.0):
    import bmesh
    g = bmesh.new()
    bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=1)
    me = bpy.data.meshes.new(name)
    g.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    mat = bpy.data.materials.new("M_" + name)
    mat.diffuse_color = (bm.srgb_to_lin(color[0]), bm.srgb_to_lin(color[1]), bm.srgb_to_lin(color[2]), 1)
    me.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    o.location = bm.R2B(x, y, z)
    o.scale = (sx / 2, sz / 2, 1)
    return o


def shoot(cam, cam_data, frm, to, lens, path, w=1800, h=1000):
    sc = bpy.context.scene
    target = bm.R2B(*to)
    cam.location = bm.R2B(*frm)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_previews():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sunset")
    world.color = (bm.srgb_to_lin(255) * 0.95, bm.srgb_to_lin(170), bm.srgb_to_lin(140))
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_end = 3000
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    previews = os.path.join(ROOT, "previews")
    # 1. the row of source models
    row_w = sum(i["bboxMax"][0] - i["bboxMin"][0] + 8 for _, i in ITEMS)
    flat("RowSand", SAND_GOLD, row_w / 2, -400, row_w + 40, 80)
    shoot(cam, cam_data, (row_w * 0.42, 70, -400 - 170), (row_w * 0.42, 22, -400), 26, os.path.join(previews, "LandmarksKit.png"))
    for _, info in ITEMS:
        for ch in info["empty"].children:
            ch.hide_render = True
    # 2. the home beach with the suggested spots (beach z > 0, sea z < 0)
    bpy.data.objects["RowSand"].hide_render = True
    flat("Beach", (250, 220, 160), 0, 140, 800, 280, -0.02)
    flat("Sea", (40, 150, 170), 0, -700, 3000, 1400, -0.4)
    for name in ("CoralArch", "Lighthouse", "LanternString", "TidePool", "TidePoolSmall"):
        info = next(i for m, i in ITEMS if i["id"] == name)
        for s in info["spots"]:
            place(name, s["x"], s["y"] - info.get("sink", 0), s["z"], s["yaw"])
    for name in ("SeaStackTall", "SeaStackTwin"):
        info = next(i for m, i in ITEMS if i["id"] == name)
        for s in info["spots"]:
            place(name, s["x"], s["y"], s["z"], s["yaw"])
    shoot(cam, cam_data, (130, 40, 135), (230, 14, -30), 22, os.path.join(previews, "LandmarksKit_Beach.png"))
    shoot(cam, cam_data, (128, 9, 34), (100, 14, 0), 26, os.path.join(previews, "LandmarksKit_Arch.png"), 1400, 900)
    print("PREVIEWS done")


def main():
    bm.clear_scene()
    coral_arch()
    lighthouse()
    lantern_string()
    tide_pool("TidePool", 7.0, 5.0, 14, [spot(80, 18), spot(-215, 20, 30), spot(300, 22, -20)])
    tide_pool("TidePoolSmall", 4.0, 3.2, 10, [spot(92, 26, 60), spot(-80, 20), spot(-300, 18, 15)])
    sea_stack("SeaStackTall", [(0, 0, 105, 14, 7, 5)],
              [spot(-420, -380, 20), spot(460, -620, -35)],
              "Tall sea stack, about 105 studs high: a weathered purple-grey rock spire with paler strata and grass on top. "
              "Stand it far out (a few hundred studs past the shore, beyond the map's sides) so it reads as a dark silhouette "
              "against the sunset.")
    sea_stack("SeaStackTwin", [(-14, 0, 88, 12, 6, 9), (16, 6, 62, 10, 5, 13)],
              [spot(380, -300, 10), spot(-520, -700, -20)],
              "Pair of sea stacks (88 and 62 studs) on a shared rubble foot, for the horizon. Same look as SeaStackTall.")
    export_and_write()
    render_previews()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "LandmarksKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
