# Old Barnacle, the fisherman shopkeeper, and his Tackle & Trinkets stall for Shell Square (our own
# character, blocky voxel style). Units = studs, Roblox axes in the comments (front = -Z), each model
# built round its own origin with its bottom at y = 0. One mesh object per material group, so Roblox
# gets one MeshPart each, named after the group (the game colours nothing: the colours are baked in).
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --factory-startup \
#       --python make_fisherman.py -- "<assets folder>"
#
# Writes assets/models/FishermanKit.glb (two models: FishermanStall, Fisherman),
# assets/previews/Fisherman_Preview.png and assets/blender/Fisherman.blend.
# In the place: ServerStorage.FishermanKit.<model>; server/Map/Plaza.luau places them (falls back to
# plain parts when the kit is missing).
import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

COLORS = {
    # stall
    "Wood": (190, 140, 90), "WoodDark": (130, 90, 55), "AwningRed": (235, 85, 75), "AwningWhite": (250, 244, 232),
    "SignBoard": (40, 90, 150), "Rope": (225, 200, 150), "Net": (90, 160, 150), "Ice": (200, 235, 250),
    "FishBlue": (70, 150, 230), "FishOrange": (255, 150, 60), "Flipper": (60, 200, 170), "Brass": (240, 180, 60),
    # fisherman
    "Coat": (255, 205, 50), "Overalls": (60, 95, 160), "Boots": (55, 60, 70), "Skin": (240, 190, 150),
    "Beard": (235, 235, 230), "Hat": (255, 205, 50), "Eyes": (30, 30, 40), "Rod": (120, 80, 50),
    "Line": (225, 200, 150), "Catch": (255, 150, 60),
}
R2B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox (x, y, z) -> Blender


def v(x, y, z):
    return R2B @ Vector((x, y, z))


class Group:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()

    def box(self, size, centre, yaw=0.0, tilt=0.0, roll=0.0):
        sx, sy, sz = size
        rot = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(roll, 3, "Z")
        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        for vert in ret["verts"]:
            p = rot @ Vector((vert.co.x * sx, vert.co.y * sy, vert.co.z * sz)) + Vector(centre)
            vert.co = v(*p)

    def empty(self):
        return len(self.bm.verts) == 0

    def object(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        mat = bpy.data.materials.new("M_" + self.name)
        lin = tuple((x / 255) ** 2.2 for x in COLORS[self.name])
        mat.diffuse_color = (*lin, 1)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*lin, 1)
        bsdf.inputs["Roughness"].default_value = 0.35 if self.name in ("Brass", "Ice") else 0.75
        if self.name == "Brass":
            bsdf.inputs["Metallic"].default_value = 0.8
        me.materials.append(mat)
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def groups(names):
    return {n: Group(n) for n in names}


def fish(g, fin, x, y, z, yaw, s=1.0):
    """a blocky fish lying on its side: body, tail, a fin"""
    g.box((1.2 * s, 0.35 * s, 0.5 * s), (x, y, z), yaw)
    fin.box((0.35 * s, 0.3 * s, 0.55 * s), (x + math.cos(yaw) * 0.72 * s, y, z - math.sin(yaw) * 0.72 * s), yaw)


def build_stall():
    G = groups(["Wood", "WoodDark", "AwningRed", "AwningWhite", "SignBoard", "Rope", "Net", "Ice",
                "FishBlue", "FishOrange", "Flipper", "Brass"])
    W, D = 12.0, 6.0  # footprint: the counter faces -Z (the customers), the fisherman stands behind it
    # floor boards
    for i in range(6):
        G["Wood" if i % 2 == 0 else "WoodDark"].box((W, 0.3, D / 6 - 0.04), (0, 0.15, -D / 2 + D / 12 + i * D / 6))
    # four posts + top beams
    for sx in (-1, 1):
        for sz in (-1, 1):
            G["WoodDark"].box((0.6, 9.0, 0.6), (sx * (W / 2 - 0.4), 4.5, sz * (D / 2 - 0.4)))
    for sz in (-1, 1):
        G["WoodDark"].box((W, 0.5, 0.5), (0, 8.8, sz * (D / 2 - 0.4)))
    # the counter at the front: planks, a darker top, a rope trim
    cz = -D / 2 + 1.0
    G["Wood"].box((W - 1.4, 3.0, 1.2), (0, 1.8, cz))
    for k in range(6):
        G["WoodDark"].box((0.12, 2.8, 0.1), (-W / 2 + 1.7 + k * 1.75, 1.8, cz - 0.62))
    G["WoodDark"].box((W - 1.0, 0.35, 1.6), (0, 3.45, cz))
    G["Rope"].box((W - 1.0, 0.18, 0.12), (0, 3.15, cz - 0.82))
    # ice tray on the counter with fish
    G["Brass"].box((4.4, 0.3, 1.3), (-3.0, 3.75, cz))
    G["Ice"].box((4.1, 0.2, 1.1), (-3.0, 3.9, cz))
    for k, (cx, col) in enumerate(((-4.4, "FishBlue"), (-3.4, "FishOrange"), (-2.4, "FishBlue"), (-1.5, "FishOrange"))):
        fish(G[col], G["Flipper" if col == "FishBlue" else "FishOrange"], cx, 4.15, cz + (0.15 if k % 2 else -0.15), math.radians(90 + (k % 2) * 20), 0.75)
    # a pair of flippers and a little propeller on the right of the counter (the gear he sells)
    for sx in (0, 1):
        G["Flipper"].box((0.9, 0.2, 1.6), (1.6 + sx * 1.1, 3.75, cz), yaw=math.radians(-10 + sx * 20))
        G["Flipper"].box((0.6, 0.35, 0.5), (1.6 + sx * 1.1, 3.9, cz + 0.5), yaw=math.radians(-10 + sx * 20))
    G["Brass"].box((0.4, 0.4, 0.4), (4.4, 4.1, cz))
    for k in range(3):
        G["Brass"].box((0.3, 1.5, 0.12), (4.4, 4.1, cz - 0.15), roll=math.radians(k * 120))
    # awning: red/white stripes sloping down to the front
    n = 8
    for k in range(n):
        x = -W / 2 - 0.5 + (k + 0.5) * (W + 1) / n
        col = "AwningRed" if k % 2 == 0 else "AwningWhite"
        G[col].box(((W + 1) / n, 0.25, D + 1.4), (x, 9.6, -0.3), tilt=math.radians(-12))
        # scalloped flap at the front edge
        G[col].box(((W + 1) / n - 0.15, 0.9, 0.2), (x, 8.6, -D / 2 - 1.15))
    # sign board on top of the awning: the text is a SurfaceGui on the SignBoard part in Roblox
    G["WoodDark"].box((7.6, 2.6, 0.4), (0, 11.8, -1.8))
    G["SignBoard"].box((7.0, 2.0, 0.2), (0, 11.8, -2.05))
    G["Brass"].box((0.5, 0.5, 0.25), (-3.5, 11.8, -2.1))
    G["Brass"].box((0.5, 0.5, 0.25), (3.5, 11.8, -2.1))
    # side: barrel, crates, a hanging net with floats, a coiled rope
    G["WoodDark"].box((1.8, 2.4, 1.8), (W / 2 + 1.2, 1.2, 0.8))
    G["Brass"].box((1.9, 0.2, 1.9), (W / 2 + 1.2, 0.5, 0.8))
    G["Brass"].box((1.9, 0.2, 1.9), (W / 2 + 1.2, 1.9, 0.8))
    G["Wood"].box((2.0, 1.6, 2.0), (-W / 2 - 1.3, 0.8, 0.6))
    G["Wood"].box((1.6, 1.3, 1.6), (-W / 2 - 1.2, 2.25, 0.8), yaw=math.radians(15))
    fish(G["FishOrange"], G["FishOrange"], -W / 2 - 1.2, 3.05, 0.8, math.radians(40), 0.7)
    for k in range(5):  # net mesh hanging on the back wall
        G["Net"].box((0.1, 4.0, 0.08), (-4.0 + k * 2.0, 6.0, D / 2 - 0.5))
        G["Net"].box((8.2, 0.1, 0.08), (0, 4.2 + k * 0.9, D / 2 - 0.5))
    for k in range(4):
        G["AwningRed" if k % 2 else "AwningWhite"].box((0.5, 0.5, 0.5), (-3.0 + k * 2.0, 7.9, D / 2 - 0.6))
    for k in range(4):
        G["Rope"].box((1.6 - k * 0.25, 0.22, 1.6 - k * 0.25), (W / 2 - 1.5, 0.45 + k * 0.22, 1.8), yaw=math.radians(k * 20))
    return [g.object() for g in G.values() if not g.empty()]


def build_fisherman():
    G = groups(["Coat", "Overalls", "Boots", "Skin", "Beard", "Hat", "Eyes", "Rod", "Line", "Catch"])
    # boots + legs (overalls)
    for sx in (-1, 1):
        G["Boots"].box((0.9, 1.1, 1.2), (sx * 0.5, 0.55, -0.1))
        G["Overalls"].box((0.8, 1.6, 0.8), (sx * 0.5, 1.9, 0))
    # body: yellow raincoat, overall bib + straps in front
    G["Coat"].box((2.2, 2.4, 1.3), (0, 3.9, 0))
    G["Coat"].box((2.4, 0.5, 1.4), (0, 2.85, 0))  # coat hem
    G["Overalls"].box((1.2, 1.3, 0.1), (0, 3.5, -0.68))
    for sx in (-1, 1):
        G["Overalls"].box((0.22, 1.2, 0.1), (sx * 0.5, 4.5, -0.68))
        G["Line"].box((0.18, 0.18, 0.12), (sx * 0.5, 4.0, -0.74))  # buttons
    # arms: left rests on the counter, right holds a fishing rod up
    G["Coat"].box((0.7, 2.0, 0.7), (-1.45, 3.9, -0.3), tilt=math.radians(30))
    G["Skin"].box((0.55, 0.55, 0.55), (-1.45, 2.95, -0.85))
    G["Coat"].box((0.7, 2.0, 0.7), (1.45, 4.2, -0.3), tilt=math.radians(-35))
    G["Skin"].box((0.55, 0.55, 0.55), (1.45, 4.95, -0.95))
    G["Rod"].box((0.15, 7.0, 0.15), (1.45, 7.0, -0.2), tilt=math.radians(-8))
    G["Line"].box((0.04, 2.0, 0.04), (1.45, 9.4, -1.4))
    G["Catch"].box((0.4, 0.6, 0.25), (1.45, 8.3, -1.4))
    # head: square face, bushy white beard + moustache, little eyes, a red nose
    G["Skin"].box((1.7, 1.7, 1.5), (0, 5.95, 0))
    G["Beard"].box((1.8, 1.0, 0.5), (0, 5.4, -0.7))
    G["Beard"].box((1.2, 0.5, 0.45), (0, 4.8, -0.65))
    G["Beard"].box((1.3, 0.28, 0.3), (0, 5.95, -0.85))  # moustache
    G["Beard"].box((0.5, 0.25, 0.2), (-0.55, 6.55, -0.8))  # eyebrows
    G["Beard"].box((0.5, 0.25, 0.2), (0.55, 6.55, -0.8))
    for sx in (-1, 1):
        G["Eyes"].box((0.22, 0.3, 0.1), (sx * 0.4, 6.3, -0.78))
        G["Beard"].box((0.25, 0.6, 1.0), (sx * 0.9, 5.8, 0.1))  # sideburns
    G["Catch"].box((0.35, 0.3, 0.25), (0, 6.15, -0.85))  # nose
    # sou'wester rain hat: crown + wide brim, longer at the back
    G["Hat"].box((1.9, 0.8, 1.7), (0, 7.1, 0.05))
    G["Hat"].box((2.6, 0.2, 2.4), (0, 6.75, 0.2))
    G["Hat"].box((2.2, 0.15, 0.8), (0, 6.6, 1.3), tilt=math.radians(15))
    return [g.object() for g in G.values() if not g.empty()]


def wrap(name, objs, offset_x):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in objs:
        o.name = name + "_" + o.name if False else o.name
        o.parent = root
    root.location = v(offset_x, 0, 0)
    return root


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    stall = build_stall()
    man = build_fisherman()
    rs = wrap("FishermanStall", stall, 0)
    rm = wrap("Fisherman", man, 0)
    rm.location = v(0, 0.3, 1.2)  # behind the counter, on the stall floor (preview layout only)
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    # export at the origin each, so every model's pivot is its bottom centre
    rm_loc = rm.location.copy()
    rm.location = v(0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rs, rm] + stall + man:
        o.select_set(True)
    path = os.path.join(ROOT, "models", "FishermanKit.glb")
    kw = dict(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", path)
    rm.location = rm_loc

    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.45, 0.7, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = (1.0, 0.92, 0.8)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    files = []
    for name, pos, look, lens in (("front", (9, 9, -22), (0, 5, 0), 40), ("close", (3, 7, -9), (0.3, 6, 1.2), 45)):
        cam.location = v(*pos)
        cam.data.lens = lens
        cam.rotation_euler = (v(*look) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 800, 800
        f = os.path.join(ROOT, "previews", f"_fisher_{name}.png")
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
    sheet = np.concatenate(tiles, axis=1)
    out = bpy.data.images.new("Sheet", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(ROOT, "previews", "Fisherman_Preview.png")
    out.file_format = "PNG"
    out.save()
    for f in files:
        os.remove(f)
    print("SHEET", out.filepath_raw)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Fisherman.blend"))
    print("SAVED")


main()
