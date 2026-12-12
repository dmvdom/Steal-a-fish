# Decor kit 2: 16 voxel sea decor items in 4 zone sets (Shoreline, Reef, Shipwreck, Abyss).
#
#   blender --background --factory-startup --python make_decor2.py -- "<assets folder>"
#
# Writes assets/models/DecorKit2.glb + DecorKit2_manifest.json, assets/previews/DecorKit2_Sheet.png
# and assets/blender/DecorKit2.blend. Same conventions as make_decor.py (Roblox coords, 1 unit =
# 1 stud, origin bottom centre, front -Z, Empty "Decor<Item>", meshes "Decor<Item>__<Part>",
# "Accent" = base accent colour, "Glow" parts are Neon and pulse in game).
# The Luau model list (DecorModels) is NOT written yet: that waits for the user's OK.
import bpy, math, random, json, os, sys
import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TAU = math.pi * 2
ACCENT = (60, 150, 255)
rng = random.Random(42)
ITEMS = []


def item(name, zone, footprint, display, theme, glow=None):
    m = bm.Model("Decor" + name, display)
    ITEMS.append((m, {"id": name, "zone": zone, "footprint": footprint, "display": display, "set": theme,
                      "anim": {"glow": {"parts": glow}} if glow else {}}))
    return m


def vox(p, x, y, z, s=1.0, sy=None):
    """One voxel block, bottom at y."""
    p.cbox(x, y, z, s, sy or s, s, cut=0.06 * s, bevel=0.04 * s)


# ============================== SHORELINE (deck) ==============================
def sandcastle():
    m = item("SandcastleKeep", "deck", [4, 4], "Sandcastle Keep", "Shoreline")
    sand = m.part("Sand", (235, 205, 140), "Sand")
    dark = m.part("SandDark", (205, 170, 110), "Sand")
    acc = m.part("Accent", ACCENT, accent=True)
    for x in range(-1, 2):
        for z in range(-1, 2):
            vox(sand, x * 1.1, 0, z * 1.1, 1.1, 1.0)
    for x, z in ((-1.1, -1.1), (1.1, -1.1), (-1.1, 1.1), (1.1, 1.1)):
        vox(dark, x, 1.0, z, 0.9, 1.6)
        vox(sand, x, 2.6, z, 0.5, 0.4)
    vox(dark, 0, 1.0, 0, 1.4, 2.4)
    for k in range(4):
        x, z = bm.roty(0.5, 0.5, k * math.pi / 2)
        vox(sand, x, 3.4, z, 0.4, 0.4)
    acc.cyl((0, 3.4, 0), (0, 4.8, 0), 0.05, 0.05, segs=5)
    acc.dtri((0, 4.8, 0), (0, 4.3, 0), (0.8, 4.55, 0))
    dark.cbox(0, 0, -1.7, 0.7, 1.0, 0.3, cut=0.05, bevel=0)


def beach_lantern():
    m = item("TideLantern", "deck", [2, 2], "Tide Lantern", "Shoreline", glow=["Glow"])
    wood = m.part("Wood", (140, 95, 60), "Wood")
    acc = m.part("Accent", ACCENT, accent=True)
    glow = m.part("Glow", (255, 200, 110), "Neon")
    vox(wood, 0, 0, 0, 1.0, 0.4)
    wood.cbox(0, 0.4, 0, 0.3, 3.2, 0.3, cut=0.04, bevel=0.02)
    acc.cbox(0, 3.6, 0, 1.0, 0.2, 1.0, cut=0.05, bevel=0.02)
    glow.cbox(0, 3.8, 0, 0.75, 0.9, 0.75, cut=0.05, bevel=0.03)
    acc.cbox(0, 4.7, 0, 1.0, 0.25, 1.0, cut=0.05, bevel=0.02)
    vox(wood, 0, 4.95, 0, 0.4, 0.3)


def treasure_pile():
    m = item("GoldHeap", "deck", [3, 3], "Gold Heap", "Shoreline")
    gold = m.part("Gold", (255, 205, 60), "Metal")
    gem = m.part("Gems", (120, 230, 255), "Glass")
    ruby = m.part("Ruby", (240, 60, 90), "Glass")
    layers = [(3, 0), (2, 0.6), (1, 1.2)]
    for n, y in layers:
        for x in range(n):
            for z in range(n):
                vox(gold, (x - (n - 1) / 2) * 0.8, y, (z - (n - 1) / 2) * 0.8, 0.75, 0.6)
    vox(gem, 0.3, 1.8, 0.1, 0.4)
    vox(ruby, -0.8, 0.6, -0.8, 0.35)
    vox(gem, 0.9, 0.6, -0.7, 0.3)
    for _ in range(6):
        x, z = rng.uniform(-1.4, 1.4), rng.uniform(-1.5, -1.2)
        gold.cyl((x, 0, z), (x, 0.08, z), 0.2, 0.2, segs=6)


def lifebuoy_post():
    m = item("RescuePost", "deck", [2, 2], "Rescue Ring Post", "Shoreline")
    wood = m.part("Wood", (160, 115, 75), "Wood")
    red = m.part("Ring", (235, 60, 50))
    white = m.part("White", (245, 245, 245))
    vox(wood, 0, 0, 0, 0.5, 3.4)
    for k in range(8):
        a = TAU * k / 8
        x, y = math.cos(a) * 0.9, 2.0 + math.sin(a) * 0.9
        (red if k % 2 else white).cbox(x, y - 0.2, -0.35, 0.45, 0.45, 0.3, cut=0.05, bevel=0.03)


# ============================== REEF (tank) ==============================
def brain_coral():
    m = item("BrainCoral", "tank", [3, 3], "Brain Coral", "Reef")
    c = m.part("Coral", (240, 140, 170))
    d = m.part("Ridges", (200, 90, 130))
    for x in range(-1, 2):
        for z in range(-1, 2):
            h = 0.9 if (x == 0 and z == 0) else 0.6
            vox(c, x * 0.8, 0, z * 0.8, 0.8, h)
    vox(c, 0, 0.9, 0, 1.2, 0.5)
    for k in range(5):
        d.cbox(-0.8 + k * 0.4, 0.6 if k % 4 else 0.0, 0, 0.12, 0.85 if k % 4 else 0.7, 2.0, cut=0.02, bevel=0.02)


def staghorn():
    m = item("StaghornCoral", "tank", [3, 3], "Staghorn Coral", "Reef")
    c = m.part("Coral", (255, 170, 90))
    tip = m.part("Tips", (255, 230, 150))
    vox(c, 0, 0, 0, 1.2, 0.5)
    for k in range(5):
        a = TAU * k / 5 + 0.3
        x, z = 0.0, 0.0
        y = 0.5
        for s in range(4):
            x += math.cos(a) * 0.35
            z += math.sin(a) * 0.35
            vox(c, x, y, z, 0.35, 0.55)
            y += 0.55
        vox(tip, x, y, z, 0.3, 0.3)


def sea_fans():
    m = item("SeaFanTrio", "tank", [3, 2], "Sea Fan Trio", "Reef")
    cols = [(160, 90, 220), (255, 110, 140), (90, 200, 220)]
    rock = m.part("Rock", (110, 100, 95), "Slate")
    vox(rock, 0, 0, 0, 2.6, 0.4)
    for i, x in enumerate((-0.9, 0.0, 0.9)):
        p = m.part("Fan%d" % i, cols[i])
        h = 3 + (i == 1)
        for row in range(h):
            w = min(row + 1, h - row + 1, 3)
            for j in range(w):
                p.cbox(x + (j - (w - 1) / 2) * 0.32, 0.4 + row * 0.55, 0, 0.3, 0.5, 0.12, cut=0.02, bevel=0.02)


def jelly_cluster():
    m = item("GlowJellies", "tank", [3, 3], "Glow Jelly Cluster", "Reef", glow=["Glow", "Glow2"])
    base = m.part("Rock", (70, 70, 90), "Slate")
    g = m.part("Glow", (255, 150, 230), "Neon")
    g2 = m.part("Glow2", (130, 230, 255), "Neon")
    tent = m.part("Tentacles", (220, 230, 255), "Glass", 0.3)
    vox(base, 0, 0, 0, 1.6, 0.5)
    for (x, y, z, s, p) in ((-0.6, 2.4, 0.2, 0.9, g), (0.7, 3.4, -0.2, 0.7, g2), (0.1, 4.4, 0.4, 0.55, g)):
        p.cbox(x, y, z, s, s * 0.6, s, cut=0.1 * s, bevel=0.08 * s)
        p.cbox(x, y + s * 0.6, z, s * 0.6, s * 0.3, s * 0.6, cut=0.05, bevel=0.03)
        for k in range(4):
            tx, tz = bm.roty(s * 0.3, 0, k * math.pi / 2)
            tent.cbox(x + tx, y - 0.9, z + tz, 0.1, 0.9, 0.1, cut=0.02, bevel=0)
        tent.cbox(x, 0.5, z, 0.08, y - 1.4, 0.08, cut=0.01, bevel=0)  # glass tether to the rock


# ============================== SHIPWRECK (tank) ==============================
def cannon():
    m = item("SunkenCannon", "tank", [4, 2], "Sunken Cannon", "Shipwreck")
    wood = m.part("Wood", (110, 75, 45), "Wood")
    iron = m.part("Iron", (60, 65, 70), "Metal")
    moss = m.part("Moss", (90, 150, 90))
    vox(wood, 0, 0, 0, 1.4, 0.6)
    for x in (-0.6, 0.6):
        iron.cyl((x, 0.3, -0.75), (x, 0.3, 0.75), 0.35, 0.35, segs=8)
    iron.cyl((-0.2, 0.9, 0), (2.0, 1.2, 0), 0.45, 0.32, segs=8)
    iron.cyl((-0.7, 0.9, 0), (-0.2, 0.9, 0), 0.5, 0.5, segs=8)
    vox(moss, 0.6, 1.25, 0, 0.35, 0.2)
    for x in (-1.6, -1.2):
        iron.ico((x, 0.2, -0.5), 0.22, 1)


def anchor():
    m = item("AnchorStatue", "tank", [3, 2], "Old Anchor", "Shipwreck")
    iron = m.part("Iron", (80, 85, 95), "Metal")
    rust = m.part("Rust", (170, 90, 50), "Metal")
    vox(iron, 0, 0, 0, 0.4, 3.6)
    iron.cbox(0, 3.0, 0, 1.4, 0.3, 0.35, cut=0.04, bevel=0.02)
    for x in range(-3, 4):
        y = 0.3 + 0.12 * x * x
        vox(iron, x * 0.32, y, 0, 0.35)
    for s in (-1, 1):
        vox(iron, s * 1.0, 1.6, 0, 0.35, 0.4)
        rust.cbox(s * 1.0, 2.0, 0, 0.5, 0.25, 0.4, cut=0.05, bevel=0)
    rust.cyl((0, 3.85, 0.0), (0, 3.85, 0.01), 0.3, 0.3, segs=8)
    bm_ring = [(math.cos(TAU * k / 10) * 0.32, 3.95 + math.sin(TAU * k / 10) * 0.32, 0) for k in range(10)]
    rust.tube(bm_ring, 0.08, segs=4, loop=True, up=(0, 0, -1))


def barrels():
    m = item("BarrelStack", "tank", [3, 3], "Barnacle Barrels", "Shipwreck")
    wood = m.part("Wood", (150, 100, 60), "Wood")
    band = m.part("Bands", (70, 70, 75), "Metal")
    barn = m.part("Barnacles", (225, 220, 200))
    for (x, y, z) in ((-0.65, 0, 0), (0.65, 0, 0), (0, 1.4, 0)):
        wood.cyl((x, y, z), (x, y + 1.35, z), 0.6, 0.6, segs=8)
        for yy in (0.2, 1.05):
            band.cyl((x, y + yy, z), (x, y + yy + 0.1, z), 0.63, 0.63, segs=8)
        vox(barn, x + 0.4, y + 0.6, z - 0.4, 0.18)
    vox(barn, -0.2, 2.75, 0.1, 0.2)


def wreck_lantern():
    m = item("WreckLantern", "tank", [2, 2], "Drowned Ship Lantern", "Shipwreck", glow=["Glow"])
    iron = m.part("Iron", (55, 60, 65), "Metal")
    glow = m.part("Glow", (120, 255, 200), "Neon")
    wood = m.part("Wood", (100, 70, 45), "Wood")
    vox(wood, 0, 0, 0, 1.2, 0.5)
    vox(wood, 0.25, 0.5, 0.1, 0.5, 0.3)
    iron.cbox(0, 0.5, 0, 0.9, 0.2, 0.9, cut=0.05, bevel=0.02)
    glow.cbox(0, 0.7, 0, 0.65, 1.0, 0.65, cut=0.05, bevel=0.03)
    for x, z in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)):
        iron.cbox(x, 0.7, z, 0.1, 1.0, 0.1, cut=0.02, bevel=0)
    iron.cbox(0, 1.7, 0, 0.95, 0.25, 0.95, cut=0.1, bevel=0.03)
    vox(iron, 0, 1.95, 0, 0.35, 0.2)


# ============================== ABYSS (tank) ==============================
def guardian_statue():
    m = item("TurtleIdol", "tank", [3, 3], "Ancient Turtle Idol", "Abyss", glow=["Glow"])
    stone = m.part("Stone", (120, 130, 140), "Slate")
    dark = m.part("StoneDark", (80, 88, 100), "Slate")
    glow = m.part("Glow", (90, 255, 220), "Neon")
    vox(dark, 0, 0, 0, 2.4, 0.6)
    vox(stone, 0, 0.6, 0, 1.8, 0.8)
    vox(stone, 0, 1.4, 0, 1.2, 0.5)
    vox(stone, 0, 1.0, -1.15, 0.6, 0.6)  # head
    for x, z in ((-0.9, -0.7), (0.9, -0.7), (-0.9, 0.7), (0.9, 0.7)):
        vox(dark, x, 0.6, z, 0.4, 0.3)
    for x in (-0.15, 0.15):
        glow.cbox(x, 1.35, -1.46, 0.1, 0.1, 0.04, cut=0.01, bevel=0)
    glow.cbox(0, 1.9, 0, 0.4, 0.1, 0.4, cut=0.03, bevel=0)


def angler_post():
    m = item("AnglerLamp", "tank", [2, 2], "Angler Lamp Post", "Abyss", glow=["Glow"])
    rock = m.part("Rock", (50, 55, 75), "Slate")
    stalk = m.part("Stalk", (90, 70, 110))
    glow = m.part("Glow", (255, 240, 140), "Neon")
    vox(rock, 0, 0, 0, 1.3, 0.5)
    pts = [(0, 0.5, 0), (0, 2.0, 0), (0.3, 3.2, 0), (0.9, 3.8, 0), (1.3, 3.5, 0)]
    stalk.tube(pts, [0.16, 0.14, 0.11, 0.09, 0.07], segs=5)
    glow.cbox(1.3, 2.75, 0, 0.55, 0.55, 0.55, cut=0.08, bevel=0.05)


def crystal_spire():
    m = item("CrystalSpire", "tank", [3, 3], "Abyss Crystal Spire", "Abyss", glow=["Glow"])
    rock = m.part("Rock", (45, 45, 60), "Slate")
    glow = m.part("Glow", (170, 110, 255), "Neon")
    cry = m.part("Crystal", (210, 190, 255), "Glass", 0.2)
    vox(rock, 0, 0, 0, 2.2, 0.5)
    for (x, z, h, w, p) in ((0, 0, 3.6, 0.6, glow), (-0.6, 0.4, 2.0, 0.4, cry), (0.6, -0.3, 2.4, 0.45, cry), (0.3, 0.6, 1.4, 0.35, glow)):
        p.cbox(x, 0.5, z, w, h, w, cut=0.08, bevel=0.02)
        p.cyl((x, 0.5 + h, z), (x, 0.5 + h + w * 1.2, z), w * 0.7, 0.02, segs=4, phase=math.pi / 4)


def abyss_hoard():
    m = item("SunkenHoard", "tank", [4, 3], "Sunken King's Hoard", "Abyss", glow=["Glow"])
    gold = m.part("Gold", (255, 205, 60), "Metal")
    dark = m.part("Chest", (60, 40, 70), "Wood")
    glow = m.part("Glow", (255, 120, 220), "Neon")
    acc = m.part("Accent", ACCENT, "Metal", accent=True)
    dark.cbox(0.6, 0, 0.3, 1.8, 1.2, 1.3, cut=0.08, bevel=0.04)
    acc.cbox(0.6, 1.2, 0.3, 1.9, 0.25, 1.4, cut=0.08, bevel=0.03)
    for x, z, n in ((-1.1, -0.3, 2), (0.6, -0.9, 1), (-0.5, 0.7, 1)):
        for y in range(n):
            vox(gold, x, y * 0.5, z, 0.9 - y * 0.3, 0.5)
    gold.cbox(-1.1, 1.0, -0.3, 0.6, 0.3, 0.6, cut=0.1, bevel=0.03)  # crown band
    for k in range(4):
        x, z = bm.roty(0.25, 0.25, k * math.pi / 2)
        vox(gold, -1.1 + x, 1.3, -0.3 + z, 0.14, 0.25)
    glow.cbox(0.6, 1.45, 0.3, 0.45, 0.45, 0.45, cut=0.06, bevel=0.03)


# ============================== export + sheet ==============================
def export():
    manifest = {"version": 1, "models": {}}
    lx = 0.0
    for model, info in ITEMS:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                for a in range(3):
                    mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "tris": sum(len(f.vertices) - 2 for f in obj.data.polygons), **p.extra}
        info["bboxMin"], info["bboxMax"] = mins, maxs
        manifest["models"][model.name] = {**info, "parts": parts}
        empty.location = bm.R2B(lx - mins[0], 0, 0)
        lx += maxs[0] - mins[0] + 3
        print("ITEM", model.name, "tris", sum(v["tris"] for v in parts.values()))
    md = os.path.join(ROOT, "models")
    with open(os.path.join(md, "DecorKit2_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    bpy.ops.export_scene.gltf(filepath=os.path.join(md, "DecorKit2.glb"), export_format="GLB",
                              export_yup=True, export_apply=True, use_selection=False)


def sheet():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    w = bpy.data.worlds.new("Sky")
    w.color = (0.35, 0.62, 0.85)
    sc.world = w
    empties = {o.name: o for o in bpy.data.objects if o.type == "EMPTY"}
    lm = bpy.data.materials.new("M_Label")
    lm.diffuse_color = (0.02, 0.05, 0.12, 1)
    cell = 8.0
    for idx, (model, info) in enumerate(ITEMS):
        col, row = idx % 4, idx // 4
        mn, mx = info["bboxMin"], info["bboxMax"]
        cx, cz = (3 - col) * cell, row * cell
        empties[model.name].location = bm.R2B(cx - (mn[0] + mx[0]) / 2, 0, cz - (mn[2] + mx[2]) / 2)
        cu = bpy.data.curves.new("L" + info["id"], "FONT")
        cu.body = info["display"] + (" *" if info["anim"] else "")
        cu.align_x, cu.size = "CENTER", 0.55
        cu.materials.append(lm)
        t = bpy.data.objects.new("L" + info["id"], cu)
        sc.collection.objects.link(t)
        t.location = bm.R2B(cx, 0.02, cz - 3.2)
        t.rotation_euler = (0, 0, math.pi)
        if col == 0:
            cu2 = bpy.data.curves.new("S" + info["set"], "FONT")
            cu2.body = info["set"].upper()
            cu2.align_x, cu2.size = "RIGHT", 0.9
            cu2.materials.append(lm)
            t2 = bpy.data.objects.new("S" + info["set"], cu2)
            sc.collection.objects.link(t2)
            t2.location = bm.R2B(3 * cell + 4.0, 0.02, cz)
            t2.rotation_euler = (0, 0, math.pi)
    me = bpy.data.meshes.new("G")
    g = bmesh.new()
    bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=24)
    g.to_mesh(me)
    go = bpy.data.objects.new("G", me)
    gm = bpy.data.materials.new("M_G")
    gm.diffuse_color = (0.85, 0.78, 0.6, 1)
    me.materials.append(gm)
    sc.collection.objects.link(go)
    go.location = bm.R2B(1.5 * cell, -0.01, 1.5 * cell)
    cd = bpy.data.cameras.new("Cam")
    cd.lens, cd.clip_end = 40, 400
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    c = bm.R2B(1.5 * cell - 1.0, 1.0, 1.5 * cell - 1.0)
    cam.location = c + bm.R2B(0, 40, -24)
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1400
    sc.render.filepath = os.path.join(ROOT, "previews", "DecorKit2_Sheet.png")
    bpy.ops.render.render(write_still=True)
    print("SHEET", sc.render.filepath)


bm.clear_scene()
for fn in (sandcastle, beach_lantern, treasure_pile, lifebuoy_post, brain_coral, staghorn, sea_fans, jelly_cluster,
           cannon, anchor, barrels, wreck_lantern, guardian_statue, angler_post, crystal_spire, abyss_hoard):
    fn()
export()
sheet()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "DecorKit2.blend"))
print("DONE")
