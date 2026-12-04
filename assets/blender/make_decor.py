# Decor kit for base decorating: 8 Big Tank items + 8 deck items, in the same smooth low-poly
# style as the beach models (reuses build_models.py helpers).
#
#   blender --background --factory-startup --python make_decor.py -- "<assets folder>"
#
# Writes assets/models/DecorKit.glb, assets/models/DecorKit_manifest.json,
# assets/previews/Decor_<Item>.png + DecorSheet.png, assets/blender/DecorKit.blend and
# src/shared/DecorModels.luau.
#
# Conventions (same as build_models.py): geometry is written in Roblox coordinates, 1 unit = 1 stud,
# origin = bottom centre, front faces -Z in Roblox (+Y in Blender). Each item is an Empty
# "Decor<Item>" with one mesh per colour named "Decor<Item>__<Part>". The part named "Accent"
# takes the base's accent colour. Moving parts are their own objects: chest "Lid"/"LidTrim",
# torch "Flame", kelp segments "Kelp<limb>_<seg>" (Kraken naming), lantern "Glow".
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
ACCENT = (60, 150, 255)  # preview colour; the game swaps in each base's accent
rng = random.Random(21)

ITEMS = []  # (model, info dict for DecorModels.luau)


def item(name, zone, footprint, display, anim=None, mounts=None):
    m = bm.Model("Decor" + name, display)
    ITEMS.append((m, {"id": name, "zone": zone, "footprint": footprint, "display": display,
                      "anim": anim or {}, "mounts": mounts or {}}))
    return m


def accent(m, material="SmoothPlastic", transparency=0.0):
    return m.part("Accent", ACCENT, material, transparency, accent=True)


def ring(part, cx, cy, cz, R, r, segs=16, tube_segs=6, axis="y"):
    """Torus. axis = the ring's normal ('y' lies flat, 'z' stands facing -Z)."""
    pts = []
    for k in range(segs):
        a = TAU * k / segs
        if axis == "y":
            pts.append((cx + R * math.cos(a), cy, cz + R * math.sin(a)))
        else:
            pts.append((cx + R * math.cos(a), cy + R * math.sin(a), cz))
    part.tube(pts, r, segs=tube_segs, loop=True, up=(0, 1, 0) if axis == "y" else (0, 0, -1))


def disc(part, cx, y, cz, r, segs=16, thick=0.08):
    part.cyl((cx, y, cz), (cx, y + thick, cz), r, r, segs=segs)


# =============================================================================================
# TANK ITEMS (sit on the Big Tank sand)
# =============================================================================================
def chest():
    m = item("TreasureChest", "tank", [4, 3], "Sunken Treasure Chest",
             anim={"lid": {"parts": ["Lid", "LidTrim"], "hinge": [0, 1.9, 1.15], "axis": "X", "open": -70}})
    wood = m.part("Wood", (150, 95, 50), "Wood")
    acc = accent(m, "Metal")
    lid = m.part("Lid", (150, 95, 50), "Wood")
    trim = m.part("LidTrim", (240, 190, 70), "Metal")
    gold = m.part("Gold", (255, 205, 60), "Metal")
    wood.cbox(0, 0, 0, 3.4, 1.9, 2.3, cut=0.15, bevel=0.06)
    for x in (-1.2, 1.2):  # metal bands
        acc.cbox(x, -0.02, 0, 0.3, 1.96, 2.42, cut=0.05, bevel=0.03)
    acc.cbox(0, 1.1, -1.2, 0.6, 0.6, 0.15, cut=0.05, bevel=0.03)  # lock plate
    # domed lid: hinge along the back top edge (z = +1.15, y = 1.9)
    N = 8
    for i in range(N):
        a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
        z0, y0 = -1.15 * math.cos(a0), 1.9 + 0.75 * math.sin(a0)
        z1, y1 = -1.15 * math.cos(a1), 1.9 + 0.75 * math.sin(a1)
        lid.dquad((-1.7, y0, z0), (1.7, y0, z0), (1.7, y1, z1), (-1.7, y1, z1))
    for s in (-1, 1):  # lid end caps
        for i in range(N):
            a0, a1 = math.pi * i / N, math.pi * (i + 1) / N
            lid.dtri((s * 1.7, 1.9, 0), (s * 1.7, 1.9 + 0.75 * math.sin(a0), -1.15 * math.cos(a0)),
                     (s * 1.7, 1.9 + 0.75 * math.sin(a1), -1.15 * math.cos(a1)))
    for x in (-1.2, 1.2):
        pts = [(x, 1.9 + 0.8 * math.sin(math.pi * i / N), -1.2 * math.cos(math.pi * i / N)) for i in range(N + 1)]
        trim.tube(pts, 0.13, segs=5)
    trim.ico((0, 2.05, -1.25), 0.18, 1)
    # coins spilling out the front
    for _ in range(9):
        x, z = rng.uniform(-1.3, 1.3), rng.uniform(-1.45, -1.25)
        gold.cyl((x, 0.0, z), (x, 0.09, z), 0.22, 0.22, segs=8)
    gold.ico((0, 1.85, 0), 0.9, 2, scale=(1.6, 0.35, 1.1), jitter=0.1)


def coral_castle():
    m = item("CoralCastle", "tank", [4, 4], "Coral Castle")
    coral = m.part("Coral", (255, 130, 140), "SmoothPlastic")
    acc = accent(m)
    door = m.part("Door", (90, 40, 60), "SmoothPlastic")
    branch = m.part("Branches", (255, 175, 90), "SmoothPlastic")
    coral.cbox(0, 0, 0, 3.6, 0.4, 3.6, cut=0.6, bevel=0.1)
    coral.cbox(0, 0.4, 0.2, 2.2, 2.6, 2.2, cut=0.3, bevel=0.08)
    for k in range(4):  # crenellations on the keep
        x, z = bm.roty(0.8, 0.8, k * math.pi / 2)
        coral.cbox(x, 3.0, z + 0.2, 0.5, 0.45, 0.5, cut=0.08, bevel=0.05)
    for (x, z, h) in ((-1.35, -1.2, 3.6), (1.35, -1.2, 3.2), (-1.35, 1.35, 2.8), (1.35, 1.35, 3.9)):
        coral.cyl((x, 0.3, z), (x, h, z), 0.5, 0.42, segs=10)
        acc.cyl((x, h, z), (x, h + 1.1, z), 0.62, 0.02, segs=10)  # cone roofs
        for b in range(3):  # bumpy coral texture
            coral.ico((x + rng.uniform(-0.4, 0.4), rng.uniform(0.6, h - 0.3), z + rng.uniform(-0.4, 0.4)), 0.16, 1)
    acc.cyl((0, 3.45, 0.2), (0, 4.6, 0.2), 0.05, 0.05, segs=5)
    acc.dtri((0, 4.6, 0.2), (0, 4.15, 0.2), (0.7, 4.38, 0.2))  # flag
    door.cbox(0, 0.4, -0.95, 0.9, 1.3, 0.2, cut=0.3, bevel=0.0)
    door.ico((0, 1.7, -0.92), 0.45, 1, scale=(1, 0.6, 0.25))
    for (x, z) in ((-1.7, 0.2), (1.75, -0.1)):
        base = Vector((x, 0.3, z))
        top = base + Vector((0, 1.4, 0))
        branch.cyl(base, top, 0.14, 0.09, segs=6)
        for s in (-1, 1):
            branch.cyl(base + Vector((0, 0.7, 0)), base + Vector((s * 0.4, 1.3, 0)), 0.09, 0.05, segs=5)


def volcano():
    m = item("BubbleVolcano", "tank", [4, 4], "Bubble Volcano",
             anim={"bubbles": {"from": [0, 2.6, 0]}})
    rock = m.part("Rock", (95, 85, 95), "Slate")
    lava = m.part("Lava", (255, 120, 40), "Neon")
    acc = accent(m, "Glass", 0.1)
    # jagged cone: rings with jitter
    rings = [(1.9, 0.0), (1.5, 0.9), (1.05, 1.9), (0.7, 2.6)]
    segs = 11
    verts = []
    for r, y in rings:
        verts.append([rock.v(math.cos(TAU * k / segs) * r * rng.uniform(0.85, 1.1), y + rng.uniform(-0.08, 0.08),
                             math.sin(TAU * k / segs) * r * rng.uniform(0.85, 1.1)) for k in range(segs)])
    faces = []
    for a, b in zip(verts[:-1], verts[1:]):
        for k in range(segs):
            faces.append(rock.f([a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]]))
    crater = rock.v(0, 2.2, 0)
    for k in range(segs):
        faces.append(rock.f([verts[-1][k], verts[-1][(k + 1) % segs], crater]))
    faces.append(rock.f(list(reversed(verts[0]))))
    rock._closed(faces)
    lava.cyl((0, 2.25, 0), (0, 2.45, 0), 0.62, 0.6, segs=11)
    for k in range(4):  # lava drips
        a = TAU * k / 4 + 0.3
        lava.cyl((math.cos(a) * 0.72, 2.5, math.sin(a) * 0.72), (math.cos(a) * 1.2, 1.4 - k * 0.15, math.sin(a) * 1.2), 0.16, 0.08, segs=5)
    for k in range(5):  # crystals in the accent colour
        a = TAU * k / 5 + 0.6
        base = Vector((math.cos(a) * 1.55, 0.2, math.sin(a) * 1.55))
        acc.cyl(base, base + Vector((math.cos(a) * 0.3, 0.9 + rng.uniform(0, 0.4), math.sin(a) * 0.3)), 0.2, 0.02, segs=5)


def kelp():
    joints = {}
    m = item("KelpBunch", "tank", [3, 3], "Kelp Bunch", anim={"sway": {"limbs": {}}})
    acc = accent(m, "Slate")
    acc.ico((0, 0.25, 0), 1.2, 2, scale=(1, 0.35, 1), jitter=0.12)
    for limb, (bx, bz, h, ph) in enumerate(((-0.45, 0.2, 6.5, 0.0), (0.5, -0.3, 5.2, 1.3), (0.1, 0.55, 4.0, 2.4)), start=1):
        segs = 4
        pts = []
        for s in range(segs + 1):
            t = s / segs
            pts.append(Vector((bx + 0.35 * math.sin(ph + t * 4), 0.4 + h * t, bz + 0.2 * math.cos(ph + t * 3))))
        joints[f"Kelp{limb}"] = []
        for s in range(segs):
            col = (60, 170 - s * 8, 75) if limb != 2 else (110, 190, 70)
            seg = m.part(f"Kelp{limb}_{s + 1}", col, "SmoothPlastic")
            a, b = pts[s], pts[s + 1]
            seg.cyl(a, b, 0.16 - s * 0.025, 0.14 - s * 0.025, segs=6)
            joints[f"Kelp{limb}"].append([round(a.x, 3), round(a.y, 3), round(a.z, 3)])
            for side in (-1, 1):  # wavy leaf blades
                mid = a.lerp(b, 0.5)
                out = Vector((side * 0.9, 0.35, side * 0.25 * math.sin(ph)))
                seg.dquad(a.lerp(b, 0.2), mid + out * 0.55 + Vector((0, 0.1, 0)), mid + out + Vector((0, 0.5, 0)), a.lerp(b, 0.9))
    ITEMS[-1][1]["anim"]["sway"]["limbs"] = joints


def stone_arch():
    m = item("StoneArch", "tank", [6, 2], "Stone Arch")
    stone = m.part("Stone", (150, 145, 135), "Slate")
    moss = m.part("Moss", (90, 170, 80), "Grass")
    acc = accent(m, "Neon")
    N = 9
    for i in range(N):  # wedge-ish blocks around a half circle
        a = math.pi * (i + 0.5) / N
        x, y = -2.2 * math.cos(a), 0.4 + 2.6 * math.sin(a)
        s = 0.95 + rng.uniform(-0.08, 0.1)
        stone.cbox(x, y - s / 2, 0, s, s, 1.4, cut=0.15, bevel=0.1, rot=0)
    for x in (-2.2, 2.2):
        stone.cbox(x, 0, 0, 1.3, 0.7, 1.6, cut=0.2, bevel=0.1)
    acc.ico((0, 3.05, -0.72), 0.32, 1, scale=(1, 1.2, 0.5))  # glowing keystone gem
    for i in range(N):
        a = math.pi * (i + 0.5) / N
        if 2 <= i <= 6:
            moss.ico((-2.2 * math.cos(a), 0.4 + 2.6 * math.sin(a) + 0.45, rng.uniform(-0.3, 0.3)), 0.38, 1, scale=(1.2, 0.4, 1.3), jitter=0.15)
    for k in range(4):
        x = rng.choice((-1, 1)) * rng.uniform(1.0, 2.8)
        stone.ico((x, 0.1, rng.uniform(-0.8, 0.8)), 0.3, 1, scale=(1, 0.6, 1), jitter=0.2)


def anemone():
    m = item("GlowingAnemone", "tank", [3, 3], "Glowing Anemone", anim={"glow": {"parts": ["Accent", "Tips"]}})
    rock = m.part("Rock", (80, 75, 90), "Slate")
    acc = accent(m, "Neon")
    tips = m.part("Tips", (255, 255, 255), "Neon")
    body = m.part("Body", (255, 120, 170), "SmoothPlastic")
    rock.ico((0, 0.3, 0), 1.3, 2, scale=(1, 0.4, 1), jitter=0.12)
    body.cyl((0, 0.5, 0), (0, 1.3, 0), 0.75, 0.9, segs=10)
    for k in range(18):
        a = TAU * k / 18 + rng.uniform(-0.1, 0.1)
        r0 = 0.45 + (k % 3) * 0.15
        base = Vector((math.cos(a) * r0, 1.25, math.sin(a) * r0))
        lean = Vector((math.cos(a) * 0.5, 1.1 + rng.uniform(0, 0.5), math.sin(a) * 0.5))
        mid = base + lean * 0.55 + Vector((0, 0.05, 0))
        tip = base + lean + Vector((math.cos(a) * 0.25, -0.1, math.sin(a) * 0.25))
        acc.tube([base, mid, tip], [0.12, 0.09, 0.05], segs=5)
        tips.ico(tip, 0.09, 1)


def shipwreck():
    m = item("ShipwreckBow", "tank", [7, 4], "Shipwreck Bow")
    hull = m.part("Hull", (120, 80, 50), "Wood")
    OX = 1.0
    acc = accent(m, "Wood")
    mast = m.part("Mast", (95, 65, 40), "Wood")
    rope = m.part("Rope", (220, 195, 140), "Fabric")
    # prow points to -X, broken jagged end at +X; tilted slightly into the sand
    rows = 5
    for r in range(rows):
        y0 = 0.05 + r * 0.62
        width = 1.0 + r * 0.22
        L = 4.2 + r * 0.35
        x_tip = -2.6 - r * 0.15 + OX
        for s in (-1, 1):
            pts = []
            for i in range(7):
                t = i / 6
                x = x_tip + L * t
                z = s * width * math.sin(min(1, t * 1.6) * math.pi / 2)
                pts.append((x, y0, z))
            for i in range(6):
                (x0, _, z0), (x1, _, z1) = pts[i], pts[i + 1]
                cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
                L2 = math.hypot(x1 - x0, z1 - z0)
                rot = -math.atan2(z1 - z0, x1 - x0)
                part = acc if r == 3 else hull
                jag = rng.uniform(-0.25, 0.15) if i == 5 else 0
                part.cbox(cx + jag / 2, y0, cz, L2 + 0.05 + jag, 0.56, 0.18, cut=0.04, bevel=0.04, rot=rot)
    hull.cbox(-0.2 + OX, 0.0, 0, 4.0, 0.3, 1.6, cut=0.4, bevel=0.05)  # deck floor bit
    mast.cyl((0.6 + OX, 0.2, 0), (0.9 + OX, 4.6, 0.2), 0.22, 0.17, segs=8)
    mast.cbox(0.85 + OX, 3.2, 0.15, 0.2, 0.2, 2.6, cut=0.04, bevel=0.03)  # yard
    mast.cyl((-3.3 + OX, 2.6, 0), (-4.2 + OX, 3.2, 0), 0.14, 0.06, segs=6)  # bowsprit
    rope.tube([(0.85 + OX, 4.4, 0.15), (-1.5 + OX, 3.0, 0), (-4.1 + OX, 3.15, 0)], 0.05, segs=4)
    rope.tube([(0.85 + OX, 3.3, 1.4), (1.6 + OX, 1.6, 1.5), (2.0 + OX, 0.5, 1.2)], 0.05, segs=4)


def helmet():
    m = item("DiverHelmet", "tank", [3, 3], "Diver's Helmet", anim={"bubbles": {"from": [0, 2.6, 0]}})
    brass = m.part("Brass", (230, 175, 70), "Metal")
    glass = m.part("Glass", (150, 220, 255), "Glass", 0.25)
    acc = accent(m, "Metal")
    dark = m.part("Dark", (30, 35, 45), "SmoothPlastic")
    acc.cbox(0, 0, 0, 2.4, 0.5, 2.4, cut=0.6, bevel=0.1)  # collar plate
    brass.ico((0, 1.55, 0), 1.05, 2, scale=(1, 1.05, 1))
    for k in range(8):  # bolts round the collar
        a = TAU * k / 8
        brass.ico((math.cos(a) * 1.0, 0.5, math.sin(a) * 1.0), 0.1, 1)
    for (cx, cy, cz, r, nx, nz) in ((0, 1.55, -1.02, 0.5, 0, -1), (-1.02, 1.5, 0, 0.36, -1, 0), (1.02, 1.5, 0, 0.36, 1, 0)):
        pts = [(cx + (r * math.cos(TAU * k / 12) if nz else 0), cy + r * math.sin(TAU * k / 12), cz + (r * math.cos(TAU * k / 12) if nx else 0)) for k in range(12)]
        brass.tube(pts, 0.1, segs=5, loop=True, up=(nx, 0, nz))
        glass.cyl((cx, cy, cz), (cx + nx * 0.06, cy, cz + nz * 0.06), r, r, segs=12)
        dark.cyl((cx - nx * 0.05, cy, cz - nz * 0.05), (cx, cy, cz), r * 0.95, r * 0.95, segs=12)
    brass.cyl((0, 2.45, 0), (0, 2.75, 0), 0.25, 0.2, segs=8)  # air valve


# =============================================================================================
# DECK ITEMS
# =============================================================================================
def tiki_torch():
    m = item("TikiTorch", "deck", [1, 1], "Tiki Torch", anim={"flicker": {"parts": ["Flame"]}})
    bamboo = m.part("Bamboo", (215, 185, 110), "Wood")
    acc = accent(m, "Fabric")
    bowl = m.part("Bowl", (120, 85, 50), "Wood")
    flame = m.part("Flame", (255, 150, 40), "Neon")
    bamboo.cbox(0, 0, 0, 0.9, 0.2, 0.9, cut=0.25, bevel=0.05)
    y = 0.2
    while y < 5.4:
        bamboo.cyl((0, y, 0), (0, y + 1.0, 0), 0.14, 0.13, segs=7)
        bamboo.cyl((0, y + 0.95, 0), (0, y + 1.05, 0), 0.18, 0.18, segs=7)
        y += 1.0
    for yy in (1.6, 4.2):
        acc.cyl((0, yy, 0), (0, yy + 0.25, 0), 0.19, 0.19, segs=7)
    bowl.cyl((0, 5.3, 0), (0, 6.0, 0), 0.22, 0.42, segs=8)
    flame.ico((0, 6.3, 0), 0.32, 2, scale=(1, 1.4, 1), jitter=0.1)
    flame.cyl((0, 6.3, 0), (0.05, 7.1, 0), 0.22, 0.01, segs=6)


def umbrella():
    m = item("UmbrellaChair", "deck", [6, 6], "Beach Umbrella + Chair")
    pole = m.part("Pole", (245, 245, 245), "SmoothPlastic")
    acc = accent(m, "Fabric")
    white = m.part("Canopy", (250, 250, 250), "Fabric")
    frame = m.part("Frame", (170, 120, 70), "Wood")
    seat = m.part("Seat", (255, 210, 70), "Fabric")
    px, pz = 0.6, 0.3
    pole.cyl((px, 0, pz), (px, 7.0, pz), 0.12, 0.12, segs=6)
    pole.ico((px, 7.15, pz), 0.18, 1)
    N = 10
    for k in range(N):  # canopy panels, alternating colours, scalloped rim
        a0, a1 = TAU * k / N, TAU * (k + 1) / N
        part = acc if k % 2 == 0 else white
        top = (px, 7.05, pz)
        e0 = (px + 3.0 * math.cos(a0), 6.0, pz + 3.0 * math.sin(a0))
        e1 = (px + 3.0 * math.cos(a1), 6.0, pz + 3.0 * math.sin(a1))
        am = (a0 + a1) / 2
        mid = (px + 2.8 * math.cos(am), 5.75, pz + 2.8 * math.sin(am))
        part.dtri(top, e0, mid)
        part.dtri(top, mid, e1)
    # deck chair facing -Z, left of the pole
    cx, cz = -1.0, -0.4
    for s in (-1, 1):
        frame.cbox(cx + s * 0.75, 0, cz - 1.0, 0.15, 0.6, 0.15, cut=0.04, bevel=0.02)
        frame.cbox(cx + s * 0.75, 0, cz + 1.1, 0.15, 1.7, 0.15, cut=0.04, bevel=0.02)
        frame.cyl((cx + s * 0.75, 0.6, cz - 1.15), (cx + s * 0.75, 0.6, cz + 0.4), 0.07, 0.07, segs=5)
        frame.cyl((cx + s * 0.75, 0.6, cz + 0.4), (cx + s * 0.75, 1.75, cz + 1.25), 0.07, 0.07, segs=5)
    seat.dquad((cx - 0.7, 0.62, cz - 1.1), (cx + 0.7, 0.62, cz - 1.1), (cx + 0.7, 0.5, cz + 0.4), (cx - 0.7, 0.5, cz + 0.4))
    seat.dquad((cx - 0.7, 0.5, cz + 0.4), (cx + 0.7, 0.5, cz + 0.4), (cx + 0.7, 1.7, cz + 1.2), (cx - 0.7, 1.7, cz + 1.2))
    for k in range(4):  # stripes on the seat
        z = cz - 0.9 + k * 0.35
        acc.dquad((cx - 0.71, 0.64 - k * 0.03, z), (cx + 0.71, 0.64 - k * 0.03, z), (cx + 0.71, 0.63 - k * 0.03, z + 0.15), (cx - 0.71, 0.63 - k * 0.03, z + 0.15))


def palm_planter():
    m = item("PalmTree", "deck", [4, 4], "Palm Tree")
    trunk = m.part("Trunk", (165, 115, 65), "Wood")
    light = m.part("LeavesLight", (120, 210, 75), "SmoothPlastic")
    dark = m.part("LeavesDark", (50, 150, 65), "SmoothPlastic")
    coco = m.part("Coconuts", (110, 72, 40), "SmoothPlastic")
    acc = accent(m, "SmoothPlastic")
    soil = m.part("Soil", (110, 80, 55), "Ground")
    acc.cbox(0, 0, 0, 3.0, 1.4, 3.0, cut=0.4, bevel=0.12)
    soil.cbox(0, 1.25, 0, 2.6, 0.2, 2.6, cut=0.35, bevel=0.0)
    top = bm.palm_trunk(trunk, (0, 1.3, 0), (1.0, 10.5, 0.4), (0.3, 6, 0.0), 7, 0.6, 0.42)
    bm.palm_crown(m, light, dark, coco, top, 4, 5, 0.7, seed=9)


def fish_statue():
    m = item("FishStatue", "deck", [3, 3], "Fish Statue (plinth)", mounts={"fish": [0, 3.3, 0]})
    stone = m.part("Stone", (225, 220, 210), "Marble")
    acc = accent(m, "SmoothPlastic")
    gold = m.part("Gold", (255, 200, 60), "Metal")
    stone.cbox(0, 0, 0, 2.9, 0.35, 2.9, cut=0.3, bevel=0.08)
    stone.cbox(0, 0.35, 0, 2.4, 0.35, 2.4, cut=0.25, bevel=0.08)
    stone.cbox(0, 0.7, 0, 1.6, 2.1, 1.6, cut=0.25, bevel=0.06)
    stone.cbox(0, 2.8, 0, 2.2, 0.5, 2.2, cut=0.3, bevel=0.12)
    acc.cbox(0, 1.3, 0, 1.7, 0.45, 1.7, cut=0.27, bevel=0.0)  # coloured band
    gold.cbox(0, 1.8, -0.82, 1.1, 0.5, 0.06, cut=0.05, bevel=0.0)  # name plaque (front)
    for k in range(4):
        x, z = bm.roty(1.05, 1.05, k * math.pi / 2)
        gold.ico((x, 3.38, z), 0.13, 1)


def shell_fountain():
    m = item("ShellFountain", "deck", [5, 5], "Shell Fountain", anim={"water": {"from": [0, 3.7, -0.3]}})
    stone = m.part("Stone", (215, 210, 200), "Marble")
    acc = accent(m, "SmoothPlastic")
    water = m.part("Water", (90, 190, 240), "Glass", 0.3)
    shell = m.part("Shell", (255, 180, 170), "SmoothPlastic")
    pearl = m.part("Pearl", (250, 245, 255), "SmoothPlastic")
    stone.cyl((0, 0, 0), (0, 0.9, 0), 2.35, 2.2, segs=16)
    ring(acc, 0, 0.95, 0, 2.1, 0.22, segs=18)
    water.cyl((0, 0.7, 0), (0, 0.85, 0), 2.0, 2.0, segs=16)
    stone.cyl((0, 0.85, 0), (0, 2.0, 0), 0.35, 0.3, segs=8)
    bm.scallop_shell(shell, (0, 3.0, 0.1), (1, 0, 0), (0, 0, -1), size=1.6)
    pearl.ico((0, 2.25, -0.35), 0.38, 2)


def lantern_string():
    m = item("LanternString", "deck", [8, 1], "Lantern String", anim={"glow": {"parts": ["Glow"]}})
    wood = m.part("Posts", (130, 90, 55), "Wood")
    rope = m.part("Rope", (60, 50, 40), "Fabric")
    acc = accent(m, "SmoothPlastic")
    glow = m.part("Glow", (255, 215, 110), "Neon")
    for x in (-3.7, 3.7):
        wood.cbox(x, 0, 0, 0.5, 0.25, 0.5, cut=0.1, bevel=0.03)
        wood.cbox(x, 0.25, 0, 0.3, 5.0, 0.3, cut=0.07, bevel=0.05)
    pts = []
    for i in range(17):
        t = i / 16
        x = -3.7 + 7.4 * t
        pts.append((x, 5.1 - 1.1 * math.sin(math.pi * t), 0))
    rope.tube(pts, 0.04, segs=4)
    for k in range(5):
        t = (k + 1) / 6
        x = -3.7 + 7.4 * t
        y = 5.1 - 1.1 * math.sin(math.pi * t)
        rope.cyl((x, y, 0), (x, y - 0.35, 0), 0.02, 0.02, segs=4)
        acc.cyl((x, y - 0.35, 0), (x, y - 0.5, 0), 0.08, 0.28, segs=8)  # cap
        glow.ico((x, y - 0.85, 0), 0.33, 2, scale=(1, 1.15, 1))
        acc.cyl((x, y - 1.22, 0), (x, y - 1.3, 0), 0.2, 0.1, segs=8)


def surf_rack():
    m = item("SurfboardRack", "deck", [5, 2], "Surfboard Rack")
    wood = m.part("Rack", (150, 105, 65), "Wood")
    acc = accent(m, "SmoothPlastic")
    b2 = m.part("BoardRed", (255, 95, 85), "SmoothPlastic")
    b3 = m.part("BoardYellow", (255, 215, 80), "SmoothPlastic")
    stripe = m.part("Stripes", (255, 255, 255), "SmoothPlastic")
    for x in (-2.1, 2.1):  # A-frame ends
        wood.cyl((x, 0, -0.75), (x, 3.0, 0), 0.1, 0.1, segs=5)
        wood.cyl((x, 0, 0.75), (x, 3.0, 0), 0.1, 0.1, segs=5)
    wood.cyl((-2.2, 3.0, 0), (2.2, 3.0, 0), 0.09, 0.09, segs=6)
    wood.cyl((-2.2, 0.9, -0.55), (2.2, 0.9, -0.55), 0.08, 0.08, segs=6)
    for k, part in enumerate((acc, b2, b3)):
        x = -1.3 + k * 1.3
        # flat surfboard leaning on the rack: squashed ellipsoid
        part.ico((x, 1.85, -0.35 + k * 0.05), 1.0, 2, scale=(0.48, 1.85, 0.09))
        stripe.ico((x, 1.85, -0.43 + k * 0.05), 1.0, 1, scale=(0.08, 1.7, 0.03))


def ring_pool():
    m = item("RingPool", "deck", [6, 6], "Floating Ring Pool")
    acc = accent(m, "SmoothPlastic")
    stripes = m.part("Stripes", (255, 255, 255), "SmoothPlastic")
    water = m.part("Water", (80, 200, 245), "Glass", 0.25)
    duck = m.part("Duck", (255, 220, 60), "SmoothPlastic")
    beak = m.part("Beak", (255, 140, 40), "SmoothPlastic")
    ring(acc, 0, 0.55, 0, 2.4, 0.55, segs=20, tube_segs=8)
    for k in range(6):  # white bands round the ring
        a = TAU * k / 6
        c = Vector((math.cos(a) * 2.4, 0.55, math.sin(a) * 2.4))
        stripes.cyl(c - Vector((-math.sin(a), 0, math.cos(a))) * 0.15, c + Vector((-math.sin(a), 0, math.cos(a))) * 0.15, 0.58, 0.58, segs=8)
    water.cyl((0, 0.05, 0), (0, 0.75, 0), 2.1, 2.1, segs=18)
    duck.ico((0.6, 0.95, -0.3), 0.42, 2, scale=(1.2, 0.8, 1))
    duck.ico((0.25, 1.4, -0.3), 0.26, 2)
    beak.ico((-0.02, 1.36, -0.3), 0.12, 1, scale=(1.5, 0.6, 1))


# =============================================================================================
# SUNSET DECOR PACK (store pass, granted not bought): 6 glowing deck pieces in the sunset palette
# =============================================================================================
SUN_CORAL, SUN_ORANGE, SUN_CREAM, SUN_TEAL = (255, 122, 112), (255, 150, 70), (250, 236, 210), (40, 180, 175)
PASS_DECOR = "SunsetDecor"


def pass_item(name, footprint, display, glow_parts):
    m = item(name, "deck", footprint, display, anim={"glow": {"parts": glow_parts}})
    ITEMS[-1][1]["pass"] = PASS_DECOR
    return m


def lantern_arch():
    m = pass_item("LanternArch", [6, 2], "Lantern Arch", ["Glow"])
    wood = m.part("Wood", (150, 105, 70), "Wood")
    acc = accent(m, "SmoothPlastic")
    rope = m.part("Rope", (90, 70, 55), "Fabric")
    glow = m.part("Glow", (255, 170, 100), "Neon")
    for x in (-2.6, 2.6):
        wood.cbox(x, 0, 0, 0.7, 0.3, 0.7, cut=0.12, bevel=0.04)
        wood.cyl((x, 0.3, 0), (x, 4.6, 0), 0.22, 0.2, segs=8)
    pts = [(math.cos(math.pi * (1 - t / 12)) * 2.6, 4.6 + math.sin(math.pi * t / 12) * 1.3, 0) for t in range(13)]
    wood.tube(pts, 0.2, segs=8)
    acc.tube([(p[0], p[1] + 0.22, p[2]) for p in pts], 0.08, segs=5)
    for k in range(5):
        p = pts[2 + k * 2]
        rope.cyl(p, (p[0], p[1] - 0.6, 0), 0.02, 0.02, segs=4)
        glow.ico((p[0], p[1] - 1.0, 0), 0.32, 2, scale=(1, 1.25, 1))


def koi_pond():
    m = pass_item("KoiPond", [7, 6], "Koi Pond", ["Glow"])
    stone = m.part("Stones", (200, 160, 140), "Sandstone")
    acc = accent(m, "SmoothPlastic")
    water = m.part("Water", (60, 180, 200), "Glass", 0.3)
    koi = m.part("Koi", SUN_ORANGE, "SmoothPlastic")
    koiw = m.part("KoiWhite", (250, 245, 240), "SmoothPlastic")
    pads = m.part("LilyPads", (70, 160, 80), "SmoothPlastic")
    lotus = m.part("Lotus", (255, 170, 200), "SmoothPlastic")
    glow = m.part("Glow", (255, 200, 140), "Neon")
    rx, rz = 2.6, 2.1
    for k in range(16):
        a = TAU * k / 16
        stone.ico((math.cos(a) * rx, 0.3, math.sin(a) * rz), rng.uniform(0.45, 0.6), 1, scale=(1.3, 0.7, 1.0), jitter=0.12, rot=-a)
    acc.cyl((0, 0, 0), (0, 0.1, 0), rx - 0.2, rx - 0.2, segs=20)
    water.cyl((0, 0.1, 0), (0, 0.45, 0), rx - 0.25, rx - 0.25, segs=20)
    for k, (x, z, a) in enumerate(((-0.8, 0.3, 0.4), (0.7, -0.5, 2.6))):
        dx, dz = math.cos(a), math.sin(a)
        body = [(x + dx * t * 0.25, 0.32, z + dz * t * 0.25) for t in range(5)]
        koi.tube(body, [0.12, 0.2, 0.2, 0.15, 0.06], segs=6)
        koiw.ico((x + dx * 0.4, 0.4, z + dz * 0.4), 0.12, 1)
        koi.ico((x + dx * 1.15, 0.32, z + dz * 1.15), 0.14, 1, scale=(0.8, 0.3, 1.2))
    for x, z in ((1.2, 0.9), (-1.3, -0.8), (0.2, 1.3)):
        disc(pads, x, 0.46, z, 0.42, segs=10)
    for p in range(6):
        a = TAU * p / 6
        lotus.ico((1.2 + math.cos(a) * 0.15, 0.62, 0.9 + math.sin(a) * 0.15), 0.16, 1, scale=(0.6, 1.3, 0.6))
    for k in range(4):  # little glowing stones in the rim
        a = TAU * k / 4 + 0.4
        glow.ico((math.cos(a) * rx, 0.62, math.sin(a) * rz), 0.18, 1)


def pearl_lamp():
    m = pass_item("PearlLamp", [2, 2], "Pearl Lamp", ["Pearl"])
    stand = m.part("Stand", SUN_CREAM, "Marble")
    acc = accent(m, "SmoothPlastic")
    shell = m.part("Shell", (255, 190, 180), "SmoothPlastic")
    pearl = m.part("Pearl", (250, 240, 255), "Neon")
    stand.cyl((0, 0, 0), (0, 0.3, 0), 0.75, 0.7, segs=14)
    stand.cyl((0, 0.3, 0), (0, 2.9, 0), 0.16, 0.13, segs=10)
    acc.cyl((0, 1.4, 0), (0, 1.55, 0), 0.24, 0.24, segs=10)
    bm.scallop_shell(shell, (0, 3.0, 0.25), (1, 0, 0), (0, 0.4, 1), size=1.1)
    shell.ico((0, 3.0, 0), 0.75, 2, scale=(1.1, 0.25, 0.9))
    pearl.ico((0, 3.45, -0.05), 0.42, 2)


def sunset_gate():
    m = pass_item("SunsetGate", [6, 2], "Sunset Gate", ["Sun"])
    stone = m.part("Stone", (230, 150, 135), "Sandstone")
    cream = m.part("Trim", SUN_CREAM, "Limestone")
    acc = accent(m, "SmoothPlastic")
    sun = m.part("Sun", (255, 190, 100), "Neon")
    for x in (-2.5, 2.5):
        cream.cbox(x, 0, 0, 1.1, 0.4, 1.1, cut=0.15, bevel=0.05)
        y = 0.4
        for k in range(5):
            stone.cbox(x, y, 0, 0.85 - 0.03 * k, 0.85, 0.85 - 0.03 * k, cut=0.12, bevel=0.06)
            y += 0.88
        cream.cbox(x, y, 0, 1.1, 0.3, 1.1, cut=0.15, bevel=0.05)
    cream.cbox(0, 4.7, 0, 6.2, 0.4, 0.9, cut=0.15, bevel=0.08)
    acc.cbox(0, 5.1, 0, 5.8, 0.18, 0.7, cut=0.1, bevel=0.0)
    # rising half sun with rays on top of the beam
    pts = [(math.cos(math.pi * t / 16) * 1.5, 5.3 + math.sin(math.pi * t / 16) * 1.5, 0) for t in range(17)]
    sun.cyl((0, 5.3, -0.12), (0, 5.3, 0.12), 1.2, 1.2, segs=24)
    cream.cbox(0, 4.1, 0, 3.2, 1.2, 0.5, cut=0.05, bevel=0.0)  # hides the lower half of the disc behind the beam
    sun.tube(pts, 0.08, segs=4)
    for k in range(7):
        a = math.pi * (k + 0.5) / 7
        sun.cyl((math.cos(a) * 1.8, 5.3 + math.sin(a) * 1.8, 0), (math.cos(a) * 2.4, 5.3 + math.sin(a) * 2.4, 0), 0.12, 0.04, segs=4)


def jelly_lamp():
    m = pass_item("JellyLamp", [2, 2], "Jelly Lamp", ["Jelly"])
    base = m.part("Base", (40, 60, 110), "SmoothPlastic")
    acc = accent(m, "SmoothPlastic")
    jelly = m.part("Jelly", (255, 160, 225), "Neon")
    tent = m.part("Tentacles", (200, 230, 255), "Glass", 0.3)
    base.cyl((0, 0, 0), (0, 0.35, 0), 0.8, 0.7, segs=14)
    acc.cyl((0, 0.35, 0), (0, 0.45, 0), 0.72, 0.72, segs=14)
    base.cyl((0, 0.45, 0), (0, 1.5, 0), 0.06, 0.06, segs=6)
    jelly.ico((0, 3.0, 0), 0.9, 2, scale=(1, 0.7, 1))
    for t in range(6):
        a = TAU * t / 6
        pts = [(math.cos(a) * 0.55 + 0.12 * math.sin(i * 1.1 + t), 2.75 - i * 0.22, math.sin(a) * 0.55) for i in range(6)]
        tent.tube(pts, [0.07 - 0.008 * i for i in range(6)], segs=4)


def glow_shell_bench():
    m = pass_item("GlowShellBench", [5, 2], "Glow Shell Bench", ["Glow"])
    wood = m.part("Seat", (150, 105, 70), "Wood")
    shell = m.part("Shell", (255, 185, 170), "SmoothPlastic")
    acc = accent(m, "SmoothPlastic")
    glow = m.part("Glow", (255, 200, 140), "Neon")
    for x in (-1.9, 1.9):
        wood.cbox(x, 0, -0.1, 0.4, 1.0, 1.1, cut=0.08, bevel=0.04)
    for k in range(5):
        wood.cbox(0, 1.0, -0.55 + k * 0.24, 4.4, 0.16, 0.2, cut=0.04, bevel=0.03)
    # scallop-shell backrest: a fan of ribs
    for k in range(9):
        a = math.pi * (k + 0.5) / 9
        top = (math.cos(a) * 2.2, 1.2 + math.sin(a) * 1.9, 0.55)
        shell.tube([(0, 1.15, 0.5), top], [0.12, 0.28], segs=6)
    acc.cyl((0, 1.1, 0.45), (0, 1.1, 0.6), 0.35, 0.35, segs=10)
    glow.tube([(math.cos(math.pi * t / 14) * 2.25, 1.2 + math.sin(math.pi * t / 14) * 1.95, 0.6) for t in range(15)], 0.07, segs=4)
    glow.cbox(0, 0.9, -0.66, 4.2, 0.08, 0.06, cut=0.02, bevel=0.0)


# =============================================================================================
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
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons), **p.extra}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs],
                                          "parts": parts, **info}
        info["bboxMin"], info["bboxMax"], info["parts"] = mins, maxs, parts
        empty.location = bm.R2B(layout_x - mins[0], 0, 0)
        layout_x += maxs[0] - mins[0] + 3
        fw, fd = info["footprint"]
        over = max(abs(mins[0]), maxs[0]) - fw / 2, max(abs(mins[2]), maxs[2]) - fd / 2
        print("ITEM", model.name, info["footprint"], "bbox", [round(v, 2) for v in mins], [round(v, 2) for v in maxs],
              "overhang", [round(v, 2) for v in over], "tris", sum(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "DecorKit_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "DecorKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    write_luau()
    return manifest


def lua_vec(v):
    return "{ " + ", ".join(f"{x:g}" for x in v) + " }"


def lua_val(v, ind):
    pad = "\t" * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        inner = ",\n".join(f"{pad}\t{k} = {lua_val(x, ind + 1)}" for k, x in v.items())
        return "{\n" + inner + ",\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        if all(isinstance(x, (int, float)) for x in v):
            return lua_vec(v)
        return "{ " + ", ".join(lua_val(x, ind) for x in v) + " }"
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    return f"{v:g}"


def write_luau():
    lines = [
        "-- Written by assets/blender/make_decor.py: don't edit by hand, re-run the script.",
        "-- The Blender decor kit for base decorating (assets/models/DecorKit.glb).",
        "-- id -> { model = template name (\"Decor<Id>\"), display, zone = \"deck\" | \"tank\",",
        "--   footprint = { x, z } in whole studs (front faces -Z), size = bounding box in studs,",
        "--   parts = part names (\"Accent\" takes the base's accent colour),",
        "--   anim = moving parts: lid (hinge point + axis + open angle in degrees), flicker / glow",
        "--   (parts), sway (Kraken-style limbs: \"Kelp1_2\" = limb Kelp1 segment 2, joints = the",
        "--   bottom of each segment), bubbles / water (emitter point),",
        "--   mounts = attach points (the Fish Statue's fish goes at mounts.fish),",
        "--   pass = the Config.Store pass that grants it (Sunset Decor Pack items have no price) }.",
        "-- All points are relative to the model's pivot (bottom centre).",
        "-- In the place: templates are ReplicatedStorage.DecorTemplates.<model> (uploaded asset",
        "-- 100030623796718), pivot = bottom centre, parts with the Accent attribute take the base colour.",
        "return {",
    ]
    for model, info in ITEMS:
        mn, mx = info["bboxMin"], info["bboxMax"]
        entry = {
            "model": model.name, "display": info["display"], "zone": info["zone"],
            "footprint": info["footprint"],
            "size": [round(mx[0] - mn[0], 2), round(mx[1] - mn[1], 2), round(mx[2] - mn[2], 2)],
            "parts": list(info["parts"].keys()), "anim": info["anim"], "mounts": info["mounts"],
        }
        if info.get("pass"):
            entry["pass"] = info["pass"]  # granted by this Config.Store pass (no Config.Decor price)
        lines.append(f"\t{info['id']} = {lua_val(entry, 1)},")
    lines.append("}")
    path = os.path.join(PROJECT, "src", "shared", "DecorModels.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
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
    world.color = (0.55, 0.78, 0.95)
    sc.world = world
    out_dir = os.path.join(ROOT, "previews")
    # lay items out in a 4x4 grid with labels, tank row first
    empties = {o.name: o for o in bpy.data.objects if o.type == "EMPTY"}
    label_mat = bpy.data.materials.new("M_Label")
    label_mat.diffuse_color = (0.02, 0.05, 0.12, 1)
    cell = 11.0
    for idx, (model, info) in enumerate(ITEMS):
        col, row = idx % 4, idx // 4
        mn, mx = info["bboxMin"], info["bboxMax"]
        cx, cz = (3 - col) * cell, row * cell
        empties[model.name].location = bm.R2B(cx - (mn[0] + mx[0]) / 2, 0, cz - (mn[2] + mx[2]) / 2)
        cu = bpy.data.curves.new("L_" + info["id"], "FONT")
        cu.body = info["display"] + ("  [tank]" if info["zone"] == "tank" else "  [deck]")
        cu.align_x = "CENTER"
        cu.size = 0.75
        cu.materials.append(label_mat)
        txt = bpy.data.objects.new("L_" + info["id"], cu)
        sc.collection.objects.link(txt)
        txt.location = bm.R2B(cx, 0.02, cz - 4.6)
        txt.rotation_euler = (0, 0, math.pi)
    # ground plates
    ground = bpy.data.meshes.new("SheetGround")
    import bmesh
    g = bmesh.new()
    bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=30)
    g.to_mesh(ground)
    gobj = bpy.data.objects.new("SheetGround", ground)
    gm = bpy.data.materials.new("M_Ground")
    gm.diffuse_color = (0.85, 0.78, 0.6, 1)
    ground.materials.append(gm)
    sc.collection.objects.link(gobj)
    gobj.location = bm.R2B(1.5 * cell, -0.01, 2.5 * cell)
    gobj.scale = (1, 1.5, 1)
    cam_data = bpy.data.cameras.new("SheetCam")
    cam_data.lens = 40
    cam = bpy.data.objects.new("SheetCam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    rows = (len(ITEMS) + 3) // 4
    center = bm.R2B(1.5 * cell, 1.5, (rows - 1) / 2 * cell - 0.5)
    cam.location = center + bm.R2B(0, 44 * rows / 4, -38 * rows / 4)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_end = 400
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1500 + 380 * (rows - 4)
    sc.render.filepath = os.path.join(out_dir, "DecorSheet.png")
    bpy.ops.render.render(write_still=True)
    print("SHEET", sc.render.filepath)


def main():
    bm.clear_scene()
    for fn in (chest, coral_castle, volcano, kelp, stone_arch, anemone, shipwreck, helmet,
               tiki_torch, umbrella, fish_statue, shell_fountain, lantern_string, surf_rack, ring_pool, palm_planter,
               lantern_arch, koi_pond, pearl_lamp, sunset_gate, jelly_lamp, glow_shell_bench):
        fn()
    export_and_write()
    render_sheet()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "DecorKit.blend"))
    print("SAVED")


main()
