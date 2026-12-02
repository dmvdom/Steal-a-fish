# Shell Square lobby kit: semi-realistic models for the plaza at spawn (Fun lobby plan, step 7).
# Places and props only (creatures stay box-mobs). Bevelled stone blocks, separate wood planks,
# carved mouldings and a smooth polished Golden Egg, finished in game with Roblox's realistic
# materials (Wood, Limestone, Marble, Metal, Foil, Glass, Fabric).
#
#   blender --background --factory-startup --python make_plaza.py -- "<assets folder>"
#
# Writes assets/models/PlazaKit.glb (+ PlazaKit_manifest.json), src/shared/PlazaModels.luau,
# assets/blender/PlazaKit.blend and assets/previews/PlazaKit.png (the whole kit laid out on the
# real HubLayout spots). Same conventions as build_models.py: Roblox coordinates, 1 unit = 1 stud,
# origin = bottom centre, front = -Z (the side that faces the fountain / the sea in HubLayout).
# Text, screens and live displays stay as Roblox parts: the kit gives their frames and lists the
# screen rectangles in PlazaModels.luau.
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(33)
ACCENT = (40, 150, 220)

# HubLayout numbers (src/shared/HubLayout.luau)
R_DECK, DECK_TOP = 34.0, 1.25  # deckTop 0.75 + groundLift 0.5
FOUNTAIN_R = 8.0
ARCH_HALF, ARCH_H = 13.0, 18.0

WOOD = (176, 128, 82)
WOOD_D = (130, 88, 52)
STONE = (222, 210, 182)
STONE_D = (185, 172, 145)
WHITE = (240, 238, 230)
IRON = (45, 48, 55)
GOLD = (255, 196, 60)
BRASS = (205, 160, 70)

ITEMS = []


def item(name, spot, note, screen=None, extra=None):
    m = bm.Model("Plaza" + name, note)
    ITEMS.append((m, {"id": name, "spot": spot, "note": note, "screen": screen, **(extra or {})}))
    return m


def smooth_part(model, suffix, color, material, transparency=0.0):
    return model.part(suffix, color, material, transparency, smooth=True)


# ---------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------
def sector(part, r0, r1, a0, a1, y0, y1, segs=2, bevel=0.0):
    """Closed curved plank / block between radii r0..r1 and angles a0..a1 (top optionally bevelled)."""
    def ring(r, y):
        return [part.v(math.cos(a0 + (a1 - a0) * s / segs) * r, y, math.sin(a0 + (a1 - a0) * s / segs) * r) for s in range(segs + 1)]
    yb = y1 - bevel
    outer_b, inner_b = ring(r1, y0), ring(r0, y0)
    outer_t, inner_t = ring(r1, yb), ring(r0, yb)
    if bevel > 0:
        outer_tt, inner_tt = ring(r1 - bevel, y1), ring(r0 + bevel, y1)
    else:
        outer_tt, inner_tt = outer_t, inner_t
    faces = []
    for s in range(segs):
        faces.append(part.f([outer_b[s], outer_b[s + 1], outer_t[s + 1], outer_t[s]]))
        faces.append(part.f([inner_b[s + 1], inner_b[s], inner_t[s], inner_t[s + 1]]))
        faces.append(part.f([inner_b[s], inner_b[s + 1], outer_b[s + 1], outer_b[s]]))
        if bevel > 0:
            faces.append(part.f([outer_t[s], outer_t[s + 1], outer_tt[s + 1], outer_tt[s]]))
            faces.append(part.f([inner_tt[s], inner_tt[s + 1], inner_t[s + 1], inner_t[s]]))
        faces.append(part.f([outer_tt[s], outer_tt[s + 1], inner_tt[s + 1], inner_tt[s]]))
    for idx in (0, segs):
        faces.append(part.f([inner_b[idx], outer_b[idx], outer_t[idx], outer_tt[idx], inner_tt[idx], inner_t[idx]] if bevel > 0 else [inner_b[idx], outer_b[idx], outer_t[idx], inner_t[idx]]))
    part._closed(faces)


def stack(part, x, z, layers, segs=16):
    """Turned/carved column: layers = [(y0, y1, r0, r1), ...]."""
    for y0, y1, r0, r1 in layers:
        part.cyl((x, y0, z), (x, y1, z), r0, r1, segs=segs)


def plank_ring(part, r0, r1, y0, y1, width=1.35, gap=0.08, stagger=0.0):
    n = max(8, int(TAU * (r0 + r1) / 2 / width))
    for k in range(n):
        a0 = TAU * k / n + stagger + gap / ((r0 + r1) / 2) / 2
        a1 = TAU * (k + 1) / n + stagger - gap / ((r0 + r1) / 2) / 2
        top = y1 - rng.uniform(0, 0.03)
        sector(part, r0, r1, a0, a1, y0, top, segs=1, bevel=0.05)


def egg_surface(part, cx, y0, cz, height, radius, segs=24, rings=18):
    """Smooth egg (wider low down), closed."""
    pts = []
    for r in range(rings + 1):
        t = r / rings
        y = y0 + height * (1 - math.cos(math.pi * t)) / 2
        u = (y - y0) / height
        rad = radius * math.sin(math.pi * t) * (1.0 - 0.18 * u)
        pts.append((y, rad))
    rows = []
    for (y, rad) in pts:
        rows.append([part.v(cx + math.cos(TAU * s / segs) * rad, y, cz + math.sin(TAU * s / segs) * rad) for s in range(segs)])
    faces = []
    for a, b in zip(rows[:-1], rows[1:]):
        for s in range(segs):
            faces.append(part.f([a[s], a[(s + 1) % segs], b[(s + 1) % segs], b[s]]))
    part._closed(faces)


# ---------------------------------------------------------------------------------------------
# 1. Deck + kerb
# ---------------------------------------------------------------------------------------------
def deck():
    m = item("Deck", "center", "Round boardwalk deck, radius 34, top at y 1.25, with the white stone kerb.",
             extra={"deckTop": DECK_TOP})
    base = m.part("Base", (70, 50, 35), "Wood", collide=True, fidelity="Box")
    light = m.part("Planks", WOOD, "Wood")
    dark = m.part("PlanksDark", WOOD_D, "Wood")
    kerb = m.part("Kerb", WHITE, "Marble", collide=True)
    base.cyl((0, 0, 0), (0, DECK_TOP - 0.25, 0), R_DECK, R_DECK, segs=48)
    # plank rings: dark inner ring round the fountain, light middle, light outer (staggered)
    plank_ring(dark, FOUNTAIN_R + 0.2, 14.0, DECK_TOP - 0.3, DECK_TOP, width=1.2)
    plank_ring(light, 14.0, 24.0, DECK_TOP - 0.3, DECK_TOP, width=1.4, stagger=0.02)
    plank_ring(dark, 24.0, 25.2, DECK_TOP - 0.3, DECK_TOP + 0.02, width=1.6)  # trim band
    plank_ring(light, 25.2, R_DECK, DECK_TOP - 0.3, DECK_TOP, width=1.5, stagger=0.05)
    # white kerb: bevelled stone blocks round the edge
    n = 56
    for k in range(n):
        a0, a1 = TAU * k / n + 0.004, TAU * (k + 1) / n - 0.004
        sector(kerb, R_DECK - 0.1, R_DECK + 1.2, a0, a1, 0, DECK_TOP + 0.35, segs=2, bevel=0.15)


# ---------------------------------------------------------------------------------------------
# 2. Fountain basin + Golden Egg statue
# ---------------------------------------------------------------------------------------------
def fountain():
    m = item("Fountain", "fountain", "Stone fountain basin, radius 8, 2.4 tall, with water, a carved centre pedestal and shell spouts. Sits on the deck top.",
             extra={"eggMount": [0, 8.8, 0], "water": "Water"})
    stone = m.part("Stone", STONE, "Limestone", collide=True, fidelity="Default")
    trim = m.part("Trim", STONE_D, "Limestone")
    water = m.part("Water", (70, 175, 230), "Glass", 0.3)
    shell = m.part("Shells", (255, 200, 185), "Marble")
    spray = m.part("Spray", (190, 235, 255), "Glass", 0.45)
    # basin wall from stone blocks, plinth and coping
    stone.cyl((0, 0, 0), (0, 0.45, 0), FOUNTAIN_R + 0.5, FOUNTAIN_R + 0.4, segs=40)
    n = 28
    for k in range(n):
        a0, a1 = TAU * k / n + 0.006, TAU * (k + 1) / n - 0.006
        sector(stone, FOUNTAIN_R - 1.0, FOUNTAIN_R, a0, a1, 0.45, 2.0, segs=2, bevel=0.06)
    for k in range(n):
        a0, a1 = TAU * (k + 0.5) / n + 0.006, TAU * (k + 1.5) / n - 0.006
        sector(trim, FOUNTAIN_R - 1.25, FOUNTAIN_R + 0.35, a0, a1, 2.0, 2.4, segs=2, bevel=0.12)
    stone.cyl((0, 0.45, 0), (0, 1.3, 0), FOUNTAIN_R - 1.0, FOUNTAIN_R - 1.0, segs=40)  # basin floor
    water.cyl((0, 1.3, 0), (0, 2.05, 0), FOUNTAIN_R - 1.05, FOUNTAIN_R - 1.05, segs=40)
    # carved centre pedestal up to the egg (y 8.8)
    stack(stone, 0, 0, [(1.3, 2.2, 2.6, 2.6), (2.2, 2.6, 2.6, 2.2), (2.6, 7.6, 1.6, 1.4), (7.6, 8.1, 1.4, 2.1), (8.1, 8.8, 2.3, 2.3)], segs=20)
    for k in range(8):  # fluting on the column
        a = TAU * k / 8
        trim.cbox(math.cos(a) * 1.5, 2.7, math.sin(a) * 1.5, 0.35, 4.8, 0.35, cut=0.08, bevel=0.05, rot=-a)
    for k in range(4):  # scallop shells spouting water into the basin
        a = TAU * k / 4 + math.pi / 4
        nx, nz = math.cos(a), math.sin(a)
        bm.scallop_shell(shell, (nx * 1.75, 5.0, nz * 1.75), (-nz, 0, nx), (nx, 0, nz), size=0.9)
        pts = [(nx * (2.1 + d * 3.2), 5.0 + 0.6 * d - 3.6 * d * d, nz * (2.1 + d * 3.2)) for d in [i / 8 for i in range(9)]]
        spray.tube(pts, [0.22 - 0.012 * i for i in range(9)], segs=6)


def golden_egg():
    m = item("GoldenEgg", "fountain", "The polished Golden Egg that sits on the fountain pedestal (eggMount). 4.8 wide, 7.6 tall.")
    gold = smooth_part(m, "Gold", GOLD, "Foil")
    band = m.part("Band", (255, 235, 150), "Neon")
    egg_surface(gold, 0, 0, 0, 7.6, 2.4, segs=32, rings=22)
    ring_pts = [(math.cos(TAU * k / 32) * 2.36, 3.0, math.sin(TAU * k / 32) * 2.36) for k in range(32)]
    band.tube(ring_pts, 0.09, segs=5, loop=True, up=(0, 1, 0))


# ---------------------------------------------------------------------------------------------
# 3. STEAL A FISH arch
# ---------------------------------------------------------------------------------------------
def arch():
    m = item("Arch", "arch", "Seaward entrance arch: painted striped posts at x +-13, sign beam frame at y 18. The text panel stays a part (screen).",
             screen={"center": [0, ARCH_H + 1.0, -0.75], "size": [ARCH_HALF * 2 + 2, 3.6]})
    cream = m.part("Posts", (242, 230, 200), "Wood", collide=True)
    acc = m.part("Accent", ACCENT, "Wood", accent=True)
    wood = m.part("Frame", WOOD_D, "Wood")
    stone = m.part("Footings", STONE_D, "Limestone", collide=True)
    gold = m.part("Gold", GOLD, "Foil")
    rope = m.part("Rope", (215, 190, 135), "Fabric")
    floats = m.part("Floats", (240, 70, 60), "SmoothPlastic")
    for sx in (-1, 1):
        x = sx * ARCH_HALF
        stone.cbox(x, 0, 0, 4.2, 1.0, 4.2, cut=0.5, bevel=0.15)
        stone.cbox(x, 1.0, 0, 3.6, 0.5, 3.6, cut=0.45, bevel=0.12)
        y = 1.5
        k = 0
        while y < ARCH_H - 0.1:  # painted bands
            h = min(2.6, ARCH_H - y)
            (cream if k % 2 == 0 else acc).cbox(x, y, 0, 2.6, h, 2.6, cut=0.3, bevel=0.06 if k % 2 == 0 else 0.0)
            y += h
            k += 1
        wood.cbox(x, ARCH_H, 0, 3.4, 0.6, 3.4, cut=0.4, bevel=0.15)
        gold.ico((x, ARCH_H + 4.9, 0), 0.9, 2)
        wood.cbox(x, ARCH_H + 3.2, 0, 2.6, 0.9, 2.6, cut=0.3, bevel=0.15)
        gold.cyl((x, ARCH_H + 4.1, 0), (x, ARCH_H + 4.1 + 0.3, 0), 0.5, 0.6, segs=12)
    # sign beam: a moulded frame around the text panel (panel = a Roblox part)
    W = ARCH_HALF * 2 + 4
    wood.cbox(0, ARCH_H - 1.0, 0, W, 0.7, 1.6, cut=0.2, bevel=0.12)
    wood.cbox(0, ARCH_H + 2.95, 0, W, 0.7, 1.6, cut=0.2, bevel=0.12)
    wood.cbox(0, ARCH_H - 0.4, 0.4, W - 0.4, 3.4, 0.6, cut=0.05, bevel=0.0)  # backing behind the panel
    for sx in (-1, 1):
        wood.cbox(sx * (W / 2 - 0.35), ARCH_H - 0.4, 0, 0.7, 3.4, 1.6, cut=0.15, bevel=0.1)
    # draped rope with fishing floats under the beam
    for sx in (-1, 1):
        pts = []
        for i in range(13):
            t = i / 12
            x = sx * (ARCH_HALF - 1.4) * (1 - t)
            pts.append((x, ARCH_H - 1.2 - 1.6 * math.sin(math.pi * t) * (1 - t * 0.2), -0.9))
        rope.tube(pts, 0.08, segs=5)
        for t in (0.3, 0.6):
            i = int(t * 12)
            floats.ico(pts[i], 0.35, 2, scale=(1, 1.25, 1))


# ---------------------------------------------------------------------------------------------
# 4. Lamp post, signpost, board frames
# ---------------------------------------------------------------------------------------------
def lamp():
    m = item("LampPost", "lamps", "Cast-iron lamp post, 7.8 tall, lantern glass + glowing bulb (put the PointLight in Bulb).")
    iron = m.part("Iron", IRON, "Metal", collide=True, fidelity="Box")
    glass = m.part("Glass", (255, 245, 210), "Glass", 0.35)
    bulb = m.part("Bulb", (255, 232, 165), "Neon")
    brass = m.part("Brass", BRASS, "Metal")
    stack(iron, 0, 0, [(0, 0.3, 0.7, 0.7), (0.3, 0.7, 0.62, 0.38), (0.7, 5.6, 0.2, 0.15), (5.6, 5.9, 0.26, 0.26)], segs=10)
    for k in range(6):  # fluting
        a = TAU * k / 6
        iron.cbox(math.cos(a) * 0.19, 0.8, math.sin(a) * 0.19, 0.08, 4.4, 0.08, cut=0.02, bevel=0.0, rot=-a)
    brass.cyl((0, 1.0, 0), (0, 1.2, 0), 0.3, 0.3, segs=10)
    brass.cyl((0, 5.9, 0), (0, 6.1, 0), 0.36, 0.36, segs=10)
    # lantern: frame, four glass panes, pointed cap
    iron.cbox(0, 6.1, 0, 0.9, 0.12, 0.9, cut=0.12, bevel=0.0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            iron.cbox(sx * 0.42, 6.2, sz * 0.42, 0.08, 1.1, 0.08, cut=0.02, bevel=0.0)
    glass.cbox(0, 6.2, 0, 0.78, 1.1, 0.78, cut=0.1, bevel=0.0)
    bulb.ico((0, 6.75, 0), 0.25, 2)
    iron.cyl((0, 7.3, 0), (0, 7.75, 0), 0.62, 0.05, segs=4, phase=math.pi / 4)
    brass.ico((0, 7.8, 0), 0.1, 1)


def signpost():
    m = item("Signpost", "signposts", "Wooden signpost, 12 tall, with three arrow boards behind the text signs (text signs stay parts, 11 x 1.8, at y 10.5 / 8.3 / 6.1, front face at z -0.15).",
             screen={"center": [0, 10.5, -0.2], "size": [11, 1.8], "rows": 3, "rowStep": -2.2})
    post = m.part("Post", WOOD_D, "Wood", collide=True, fidelity="Box")
    boards = m.part("Boards", (205, 160, 105), "Wood")
    cap = m.part("Cap", GOLD, "Foil")
    post.cbox(0, 0, 0, 0.9, 12.0, 0.9, cut=0.15, bevel=0.1)
    post.cbox(0, 0, 0, 1.5, 0.6, 1.5, cut=0.3, bevel=0.1)
    cap.ico((0, 12.35, 0), 0.5, 2)
    for row, y in enumerate((10.5, 8.3, 6.1)):
        d = 1 if row % 2 == 0 else -1  # arrows alternate left / right
        L, H, T = 12.0, 2.2, 0.25
        z0, z1 = 0.05, 0.05 + T
        x0, x1 = -L / 2, L / 2
        tip = x1 + 1.0 if d > 0 else x0 - 1.0
        pts = ([(x0, y - H / 2), (x1, y - H / 2), (tip, y), (x1, y + H / 2), (x0, y + H / 2)] if d > 0
               else [(x1, y - H / 2), (x1, y + H / 2), (x0, y + H / 2), (tip, y), (x0, y - H / 2)])
        front = [boards.v(px, py, z0) for px, py in pts]
        back = [boards.v(px, py, z1) for px, py in pts]
        faces = [boards.f(list(reversed(front))), boards.f(back)]
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            faces.append(boards.f([front[i], front[j], back[j], back[i]]))
        boards._closed(faces)
        for sx in (-1, 1):  # nails
            cap.ico((sx * 5.4, y, z0 - 0.02), 0.08, 1)


def board_frame(name, spot, screen_w, screen_h, note):
    m = item(name, spot, note, screen={"center": [0, 1.4 + 0.8 + screen_h / 2, -0.35], "size": [screen_w, screen_h]})
    wood = m.part("Frame", WOOD_D, "Wood", collide=True, fidelity="Box")
    trim = m.part("Trim", WOOD, "Wood")
    acc = m.part("Accent", ACCENT, "SmoothPlastic", accent=True)
    gold = m.part("Gold", GOLD, "Foil")
    stone = m.part("Footings", STONE_D, "Limestone")
    W, H = screen_w + 1.6, screen_h + 1.6
    y0 = 1.4
    for sx in (-1, 1):  # carved posts on stone footings
        x = sx * (W / 2 + 0.4)
        stone.cbox(x, 0, 0, 1.6, 0.6, 1.6, cut=0.3, bevel=0.1)
        wood.cbox(x, 0.6, 0, 1.0, y0 + H + 0.4, 1.0, cut=0.2, bevel=0.1)
        gold.ico((x, y0 + H + 1.25, 0), 0.4, 2)
    wood.cbox(0, y0, 0.1, W, H, 0.5, cut=0.1, bevel=0.0)  # back panel
    trim.cbox(0, y0, -0.25, W, 0.6, 0.4, cut=0.1, bevel=0.1)  # frame mouldings round the screen
    trim.cbox(0, y0 + H - 0.6, -0.25, W, 0.6, 0.4, cut=0.1, bevel=0.1)
    for sx in (-1, 1):
        trim.cbox(sx * (W / 2 - 0.3), y0 + 0.6, -0.25, 0.6, H - 1.2, 0.4, cut=0.1, bevel=0.1)
    # little roof with a coloured pediment
    acc.cbox(0, y0 + H, 0, W + 1.6, 0.35, 1.6, cut=0.2, bevel=0.1)
    for s in range(4):
        w = W + 1.2 - s * (W / 4)
        trim.cbox(0, y0 + H + 0.35 + s * 0.3, 0, max(1.0, w), 0.3, 1.2, cut=0.15, bevel=0.06)


# ---------------------------------------------------------------------------------------------
# 5. Huts, Daily Chest dock, Rebirth Statue, portal frame
# ---------------------------------------------------------------------------------------------
def hut(name, spot, roof):
    m = item(name, spot, f"Beach hut shop, 8 x 7 footprint, counter on the front (-Z, faces the fountain). Sign panel over the counter stays a part.",
             screen={"center": [0, 6.0, -3.55], "size": [5.6, 1.2]})
    floor = m.part("Floor", WOOD_D, "Wood", collide=True, fidelity="Box")
    wood = m.part("Walls", WOOD, "Wood", collide=True, fidelity="Box")
    posts = m.part("Posts", (150, 110, 70), "Wood")
    counter = m.part("Counter", (232, 214, 170), "Wood", collide=True)
    sign = m.part("SignFrame", WOOD_D, "Wood")
    for x in (-3.4, -1.1, 1.1, 3.4):  # stilts + floor planks
        for z in (-2.9, 2.9):
            floor.cbox(x, 0, z, 0.5, 0.5, 0.5, cut=0.1, bevel=0.05)
    for k in range(8):
        floor.cbox(-3.5 + k * 1.0 + 0.5 - 0.5, 0.5, 0, 0.94, 0.25, 7.0, cut=0.05, bevel=0.04)
    for sx in (-1, 1):
        for sz in (-1, 1):
            posts.cbox(sx * 3.7, 0.75, sz * 3.2, 0.5, 5.0, 0.5, cut=0.1, bevel=0.05)
    # back + side walls of vertical planks (front open behind the counter)
    for k in range(14):
        x = -3.45 + k * 0.53
        wood.cbox(x, 0.75, 3.2, 0.5, 4.6 + rng.uniform(-0.05, 0.05), 0.18, cut=0.04, bevel=0.03)
    for sx in (-1, 1):
        for k in range(11):
            z = -2.65 + k * 0.53
            wood.cbox(sx * 3.75, 0.75, z, 0.18, 2.4, 0.5, cut=0.04, bevel=0.03)
    counter.cbox(0, 0.75, -3.0, 7.4, 2.2, 0.9, cut=0.1, bevel=0.05)
    counter.cbox(0, 2.95, -3.05, 7.8, 0.25, 1.2, cut=0.15, bevel=0.08)
    sign.cbox(0, 5.25, -3.45, 6.4, 1.6, 0.2, cut=0.05, bevel=0.0)
    if roof == "thatch":
        th = m.part("Thatch", (205, 170, 100), "Grass")
        # layered thatch fringes stepping up into a pyramid
        for s in range(5):
            w, d = 9.6 - s * 1.7, 8.6 - s * 1.6
            th.cbox(0, 5.75 + s * 0.55, 0, max(1.2, w), 0.6, max(1.2, d), cut=0.5, bevel=0.2)
        for k in range(36):  # ragged fringe tufts round the bottom edge
            t = k / 36
            per = 2 * (9.6 + 8.6)
            dpos = t * per
            if dpos < 9.6:
                x, z = -4.8 + dpos, -4.3
            elif dpos < 9.6 + 8.6:
                x, z = 4.8, -4.3 + (dpos - 9.6)
            elif dpos < 2 * 9.6 + 8.6:
                x, z = 4.8 - (dpos - 9.6 - 8.6), 4.3
            else:
                x, z = -4.8, 4.3 - (dpos - 2 * 9.6 - 8.6)
            th.cyl((x, 5.85, z), (x * 1.04, 5.25 - rng.uniform(0, 0.3), z * 1.04), 0.32, 0.05, segs=4)
        th.cyl((0, 8.5, 0), (0, 9.4, 0), 0.6, 0.05, segs=6)
    else:
        acc = m.part("Accent", ACCENT, "Fabric", accent=True)
        white = m.part("Canvas", (250, 248, 240), "Fabric")
        stripes = 8
        for sidx in range(stripes):
            part = acc if sidx % 2 == 0 else white
            x0, x1 = -4.6 + 9.2 * sidx / stripes, -4.6 + 9.2 * (sidx + 1) / stripes
            # gable roof: front slope + back slope, gently billowed
            for zs, ze, ys, ye in ((-4.6, 0, 5.75, 8.4), (0, 4.2, 8.4, 5.9)):
                for i in range(4):
                    ta, tb = i / 4, (i + 1) / 4
                    za, zb = zs + (ze - zs) * ta, zs + (ze - zs) * tb
                    ya, yb = ys + (ye - ys) * ta, ys + (ye - ys) * tb
                    part.dquad((x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb))
            for j in range(4):  # scalloped valance on the front edge
                xa, xb = x0 + (x1 - x0) * j / 4, x0 + (x1 - x0) * (j + 1) / 4
                drop = 0.35 + 0.3 * math.sin(math.pi * (j + 0.5) / 4)
                part.dquad((xa, 5.75, -4.6), (xb, 5.75, -4.6), (xb, 5.75 - drop, -4.62), (xa, 5.75 - drop, -4.62))
        for sx in (-1, 1):  # gable ends
            white.dtri((sx * 4.6, 5.75, -4.6), (sx * 4.6, 8.4, 0), (sx * 4.6, 5.9, 4.2))
        posts.cyl((0, 8.4, -0.05), (0, 9.6, -0.05), 0.08, 0.08, segs=5)
        acc.dtri((0, 9.6, -0.05), (0, 9.0, -0.05), (0.9, 9.3, -0.05))


def chest_dock():
    m = item("DailyChestDock", "DailyChest", "Little wooden dock on posts with the Daily Chest (lid = Lid/LidTrim, hinge at the back top edge). Stands on the sand, not the deck.",
             extra={"lid": {"parts": ["Lid", "LidTrim"], "hinge": [0, 3.0, 1.9], "axis": "X"}})
    deck = m.part("Deck", WOOD, "Wood", collide=True, fidelity="Box")
    posts = m.part("Posts", WOOD_D, "Wood", collide=True, fidelity="Box")
    rope = m.part("Rope", (215, 190, 135), "Fabric")
    chest = m.part("Chest", (140, 85, 45), "Wood", collide=True)
    metal = m.part("Bands", GOLD, "Foil")
    lid = m.part("Lid", (140, 85, 45), "Wood")
    trim = m.part("LidTrim", GOLD, "Foil")
    for sx in (-1, 1):
        for sz in (-1, 0, 1):
            posts.cyl((sx * 3.6, -0.4, sz * 3.4), (sx * 3.6, 1.6, sz * 3.4), 0.3, 0.28, segs=8)
    for k in range(9):
        deck.cbox(-3.8 + k * 0.95 + 0.4, 0.95, 0, 0.88, 0.25, 8.0, cut=0.05, bevel=0.04)
    for sz in (-1, 1):
        deck.cbox(0, 0.7, sz * 3.6, 8.0, 0.25, 0.4, cut=0.05, bevel=0.03)
    for sx in (-1, 1):  # rope rail along the sides
        for sz in (-1, 0, 1):
            posts.cyl((sx * 3.6, 1.2, sz * 3.4), (sx * 3.6, 2.6, sz * 3.4), 0.18, 0.16, segs=8)
        pts = []
        for i in range(17):
            t = i / 16
            z = -3.4 + 6.8 * t
            pts.append((sx * 3.6, 2.4 - 0.35 * math.sin(math.pi * ((t * 2) % 1)), z))
        rope.tube(pts, 0.07, segs=5)
    # the chest (bigger, finer than the decor one)
    cy = 1.2
    chest.cbox(0, cy, 0.3, 4.2, 1.8, 3.2, cut=0.2, bevel=0.08)
    for x in (-1.5, 0, 1.5):
        metal.cbox(x, cy - 0.02, 0.3, 0.3, 1.86, 3.32, cut=0.05, bevel=0.03)
    metal.cbox(0, cy + 0.9, -1.33, 0.7, 0.7, 0.12, cut=0.08, bevel=0.03)
    N = 10
    for i in range(N):  # domed lid, hinge along the back top edge (y 3.0, z 1.9)
        a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
        z0, y0 = 0.3 - 1.6 * math.cos(a0), cy + 1.8 + 0.9 * math.sin(a0)
        z1, y1 = 0.3 - 1.6 * math.cos(a1), cy + 1.8 + 0.9 * math.sin(a1)
        lid.dquad((-2.1, y0, z0), (2.1, y0, z0), (2.1, y1, z1), (-2.1, y1, z1))
    for sx in (-1, 1):
        for i in range(N):
            a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
            lid.dtri((sx * 2.1, cy + 1.8, 0.3), (sx * 2.1, cy + 1.8 + 0.9 * math.sin(a0), 0.3 - 1.6 * math.cos(a0)),
                     (sx * 2.1, cy + 1.8 + 0.9 * math.sin(a1), 0.3 - 1.6 * math.cos(a1)))
    for x in (-1.5, 0, 1.5):
        pts = [(x, cy + 1.8 + 0.95 * math.sin(math.pi * i / N), 0.3 - 1.66 * math.cos(math.pi * i / N)) for i in range(N + 1)]
        trim.tube(pts, 0.14, segs=5)


def rebirth_statue():
    m = item("RebirthStatue", "RebirthStatue", "Marble fish statue on a stepped plinth, 6 x 6 footprint, about 10 tall. Plaque on the front stays a part.",
             screen={"center": [0, 2.3, -1.66], "size": [2.6, 0.8]})
    stone = m.part("Plinth", STONE, "Limestone", collide=True, fidelity="Box")
    marble = smooth_part(m, "Fish", (245, 244, 240), "Marble")
    gold = m.part("Gold", GOLD, "Foil")
    acc = m.part("Accent", ACCENT, "SmoothPlastic", accent=True)
    stone.cbox(0, 0, 0, 5.8, 0.5, 5.8, cut=0.6, bevel=0.12)
    stone.cbox(0, 0.5, 0, 4.6, 0.5, 4.6, cut=0.5, bevel=0.12)
    stone.cbox(0, 1.0, 0, 3.2, 2.6, 3.2, cut=0.4, bevel=0.1)
    stone.cbox(0, 3.6, 0, 3.8, 0.5, 3.8, cut=0.5, bevel=0.15)
    acc.cbox(0, 1.3, 0, 3.3, 0.3, 3.3, cut=0.42, bevel=0.0)
    gold.cbox(0, 1.85, -1.62, 2.8, 0.9, 0.06, cut=0.05, bevel=0.0)
    # the fish leaping out of a wave of marble: smooth body, tail, fins
    body_c = Vector((0, 7.2, 0))
    marble.ico(body_c, 1.0, 3, scale=(1.0, 2.4, 1.15))  # body standing on its tail, nose up
    marble.ico(body_c + Vector((0, 2.2, -0.2)), 0.75, 3, scale=(0.8, 1.0, 0.9))  # head
    marble.ico(body_c + Vector((0, -2.6, 0)), 0.55, 2, scale=(0.6, 1.2, 0.7))  # tail root
    for sz in (-1, 1):  # tail fan
        marble.dtri((0, 4.2, 0), (0, 3.95, sz * 1.5), (0, 5.0, sz * 0.9))
    marble.dtri((0, 7.0, 1.0), (0, 8.4, 1.15), (0, 7.6, 2.0))  # dorsal fin
    for sx in (-1, 1):
        marble.dtri((sx * 0.9, 7.6, -0.2), (sx * 1.9, 7.0, 0.3), (sx * 0.9, 6.8, 0.5))
    marble.ico(Vector((0, 4.35, 0)), 1.6, 2, scale=(1.2, 0.5, 1.2), jitter=0.12)  # wave base
    for sx in (-1, 1):  # eyes
        gold.ico(body_c + Vector((sx * 0.62, 2.45, -0.55)), 0.13, 1)


def portal_frame():
    m = item("PortalFrame", "portals", "Stone portal arch, 10 x 3 footprint, opening 8 wide x 11 tall for the glowing PortalCore (a part). Accent = rune stones, tint per destination.",
             screen={"center": [0, 6.5, 0], "size": [8, 11]})
    stone = m.part("Stone", (175, 168, 155), "Limestone", collide=True, fidelity="Default")
    dark = m.part("StoneDark", (120, 112, 100), "Limestone", collide=True)
    acc = m.part("Accent", ACCENT, "Neon", accent=True)
    moss = m.part("Moss", (90, 150, 80), "Grass")
    for sx in (-1, 1):
        x = sx * 4.9
        dark.cbox(x, 0, 0, 2.6, 0.8, 3.0, cut=0.3, bevel=0.12)
        y = 0.8
        k = 0
        while y < 10.6:  # stacked blocks
            h = 1.6 if k % 2 == 0 else 1.2
            (stone if k % 2 == 0 else dark).cbox(x + rng.uniform(-0.05, 0.05), y, 0, 1.9 - (k % 2) * 0.15, h, 2.4, cut=0.15, bevel=0.1)
            if k in (1, 3, 5):
                acc.cbox(x, y + h * 0.35, -1.22, 0.6, h * 0.3, 0.08, cut=0.05, bevel=0.0)
            y += h
            k += 1
    N = 13
    for i in range(N):  # half-round arch of voussoir blocks
        a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
        am = (a0 + a1) / 2
        x, y = -4.9 * math.cos(am), 10.6 + 4.9 * math.sin(am) * 0.7
        rot = -(am - math.pi / 2)
        part = acc if i == N // 2 else (stone if i % 2 == 0 else dark)
        part.cbox(x, y - 0.65, 0, 1.35, 1.4, 2.4 if part is not acc else 2.6, cut=0.12, bevel=0.1, rot=0)
    for k in range(6):
        moss.ico((rng.choice((-1, 1)) * 4.9 + rng.uniform(-0.6, 0.6), rng.uniform(1.5, 11), rng.uniform(-1.2, 1.2)), 0.4, 1, scale=(1.2, 0.5, 1.0), jitter=0.2)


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
        info["bboxMin"], info["bboxMax"], info["parts"] = mins, maxs, parts
        info["empty"] = empty
        empty.location = bm.R2B(layout_x - mins[0], 0, -120)
        layout_x += maxs[0] - mins[0] + 4
        tris = sum(v["tris"] for v in parts.values())
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)], "tris", tris,
              "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "PlazaKit_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1, default=str)
    glb = os.path.join(models_dir, "PlazaKit.glb")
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
        "-- Written by assets/blender/make_plaza.py: don't edit by hand, re-run the script.",
        "-- Shell Square lobby kit: semi-realistic Blender models for the plaza (assets/models/PlazaKit.glb).",
        "-- In the place: templates are ServerStorage.PlazaKit.<model> (pivot = bottom centre, front = -Z, which",
        "-- faces the fountain on rim spots and the sea for the arch). Parts with the Accent attribute take a tint.",
        "-- name -> { model, spot = which HubLayout spot it fills (\"center\", \"fountain\", \"arch\", \"lamps\",",
        "--   \"signposts\", \"portals\", or a HubLayout.spots key), size = bounding box in studs, parts,",
        "--   tint = parts to recolour, screen = { center, size } of the live text / screen part the builder",
        "--   still places (model space), plus extras: deckTop, eggMount, lid hinge }.",
        "-- Everything on the deck sits on the deck top (HubLayout.deckTop + groundLift = 1.25); the Daily Chest",
        "-- dock and the portal frames stand on the sand.",
        "return {",
    ]
    for model, info in ITEMS:
        mn, mx = info["bboxMin"], info["bboxMax"]
        entry = {"model": model.name, "spot": info["spot"], "note": info["note"],
                 "size": [round(mx[a] - mn[a], 2) for a in range(3)],
                 "parts": list(info["parts"].keys()),
                 "tint": [k for k, v in info["parts"].items() if v.get("accent")]}
        if info.get("screen"):
            entry["screen"] = info["screen"]
        for k in ("deckTop", "eggMount", "lid", "water"):
            if k in info:
                entry[k] = info[k]
        L.append(f"\t{info['id']} = {lua_val(entry, 1)},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", "PlazaModels.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


def place(name, x, y, z, yaw_deg=0.0):
    """Puts a copy of a kit item into the preview scene at a HubLayout-style spot (Roblox coords)."""
    info = next(i for m, i in ITEMS if i["id"] == name)
    src = info["empty"]
    e = bpy.data.objects.new(f"P_{name}_{x:.0f}_{z:.0f}", None)
    bpy.context.scene.collection.objects.link(e)
    for ch in src.children:
        c = ch.copy()
        bpy.context.scene.collection.objects.link(c)
        c.parent = e
        c.hide_render = False
    e.location = bm.R2B(x, y, z)
    e.rotation_euler = (0, 0, math.radians(yaw_deg))
    return e


def look_yaw(px, pz, tx, tz):
    """Blender Z rotation that turns a model's front (-Z Roblox, +Y Blender) from (px, pz) to (tx, tz)."""
    v = bm.R2B(tx - px, 0, tz - pz)
    return math.degrees(math.atan2(-v.x, v.y))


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
    world.color = (0.55, 0.78, 0.95)
    sc.world = world
    for _, info in ITEMS:  # hide the source row
        for ch in info["empty"].children:
            ch.hide_render = True
    # sand under the plaza
    import bmesh
    g = bmesh.new()
    bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=70)
    me = bpy.data.meshes.new("Sand")
    g.to_mesh(me)
    sand = bpy.data.objects.new("Sand", me)
    mat = bpy.data.materials.new("M_Sand")
    mat.diffuse_color = (bm.srgb_to_lin(240), bm.srgb_to_lin(222), bm.srgb_to_lin(170), 1)
    me.materials.append(mat)
    sc.collection.objects.link(sand)
    sand.location = bm.R2B(0, -0.01, -10)
    # the real HubLayout spots, plaza centre moved to (0, 0)
    y = DECK_TOP
    place("Deck", 0, 0, 0)
    place("Fountain", 0, y, 2)
    place("GoldenEgg", 0, y + 8.8, 2)
    place("Arch", 0, y, -33, look_yaw(0, -33, 0, -43))
    for sx in (-1, 1):
        place("Signpost", sx * 19, y, -27, look_yaw(sx * 19, -27, sx * 19, -17))
    for k in range(12):
        a = math.radians(k * 30 + 15)
        px, pz = math.cos(a) * (R_DECK - 1.2), math.sin(a) * (R_DECK - 1.2)
        place("LampPost", px, y, pz)

    def rim(angle, r=30.0):
        a = math.radians(angle)
        return math.cos(a) * r, math.sin(a) * r
    for name, ang, r in (("Leaderboard", 150, 30), ("Leaderboard", 172, 30), ("Leaderboard", 194, 30), ("WhatsOnBoard", 30, 30),
                         ("OddsWallFrame", 6, 30), ("GemHut", 58, 30), ("DecorHut", 122, 30), ("RebirthStatue", -24, 29)):
        px, pz = rim(ang, r)
        place(name, px, y, pz, look_yaw(px, pz, 0, 0))
    place("DailyChestDock", -31, 0, -46, look_yaw(-31, -46, -31, -10))
    for i in range(4):
        x = -27 + i * 18
        place("PortalFrame", x, 0, -46, look_yaw(x, -46, x, -10))
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 30
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    target = bm.R2B(0, 4, -8)
    cam.location = bm.R2B(-42, 46, -88)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_end = 600
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1100
    sc.render.filepath = os.path.join(ROOT, "previews", "PlazaKit.png")
    bpy.ops.render.render(write_still=True)
    # a close look at the fountain + arch
    target = bm.R2B(0, 7, 2)
    cam.location = bm.R2B(20, 11, -14)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 35
    sc.render.filepath = os.path.join(ROOT, "previews", "PlazaKit_Close.png")
    bpy.ops.render.render(write_still=True)
    print("SHEET done")


def main():
    bm.clear_scene()
    deck()
    fountain()
    golden_egg()
    arch()
    lamp()
    signpost()
    board_frame("Leaderboard", "LeaderThieves / LeaderRich / LeaderFast", 7.0, 9.0, "Leaderboard frame: carved posts, moulded frame, small roof. Screen 7 x 9 stays a part.")
    board_frame("WhatsOnBoard", "WhatsOn", 8.0, 6.0, "What's On board frame. Screen 8 x 6 stays a part.")
    board_frame("OddsWallFrame", "OddsWall", 11.0, 6.5, "Egg Odds Wall frame. Screen 11 x 6.5 stays a part.")
    hut("GemHut", "GemHut", "thatch")
    hut("DecorHut", "DecorHut", "awning")
    chest_dock()
    rebirth_statue()
    portal_frame()
    export_and_write()
    render_sheet()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "PlazaKit.blend"))
    print("SAVED")


main()
