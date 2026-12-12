# The Top Thief crown (replaces the pirate hat from LobbyService): our own pearl-and-coral crown in the
# blocky Sunset Lagoon style. Units = studs, Roblox axes in the comments (front = -Z), built round the
# origin with the band's bottom at y = 0. One mesh object per material group, so Roblox gets one
# MeshPart each and the server colours them: Band (gold), Coral (sunset coral), Pearls, Setting (gold
# claws round the gem), Gem (neon, with a light and sparkles added in Roblox).
#
#   blender --background --factory-startup --python make_crown.py -- "<assets folder>"
#
# Uploaded Roblox Model asset (user's account, 2026-12-12): TopThiefCrown.glb = 136519532788295; the place keeps it
# at ServerStorage.Cosmetics.TopThiefCrown (parts at the origin, front = -Z, band bottom at y = 0).
# Writes assets/models/TopThiefCrown.glb, assets/previews/Crown_Preview.png, assets/blender/Crown.blend.
import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

COLORS = {  # also set on the MeshParts in Roblox (LobbyService CROWN_COLORS)
    "Band": (255, 196, 64), "Coral": (255, 112, 96), "Pearls": (250, 244, 232),
    "Setting": (240, 170, 40), "Gem": (60, 235, 255),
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
        rot = (Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(roll, 3, "Z"))
        cx, cy, cz = centre
        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        for vert in ret["verts"]:
            p = Vector((vert.co.x * sx, vert.co.y * sy, vert.co.z * sz))
            p = rot @ p + Vector((cx, cy, cz))
            vert.co = v(*p)

    def gem(self, r, centre, h=1.0):
        """a chunky cut gem: an octahedron, a little taller than wide"""
        cx, cy, cz = centre
        ret = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=6, radius1=r, radius2=0, depth=r * h)
        for vert in ret["verts"]:
            vert.co = v(vert.co.x + cx, vert.co.z + cy + r * h / 2, -vert.co.y + cz)
        ret = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=6, radius1=r, radius2=0, depth=r * h * 1.2)
        for vert in ret["verts"]:
            vert.co = v(vert.co.x + cx, -vert.co.z + cy - r * h * 0.6, -vert.co.y + cz)

    def pearl(self, r, centre):
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=1, radius=r)
        for vert in ret["verts"]:
            vert.co = v(vert.co.x + centre[0], vert.co.z + centre[1], -vert.co.y + centre[2])

    def object(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for poly in me.polygons:
            poly.use_smooth = False
        mat = bpy.data.materials.new("M_" + self.name)
        c = COLORS[self.name]
        lin = tuple(((x / 255) ** 2.2) for x in c)
        mat.diffuse_color = (*lin, 1)
        try:
            mat.use_nodes = True
            bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = (*lin, 1)
            bsdf.inputs["Roughness"].default_value = 0.35 if self.name in ("Band", "Setting") else 0.6
            if self.name in ("Band", "Setting"):
                bsdf.inputs["Metallic"].default_value = 0.8
            if self.name == "Gem":
                bsdf.inputs["Emission Color"].default_value = (*lin, 1)
                bsdf.inputs["Emission Strength"].default_value = 3.0
        except Exception:
            pass
        me.materials.append(mat)
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def build():
    band, coral, pearls, setting, gem = (Group(n) for n in ("Band", "Coral", "Pearls", "Setting", "Gem"))
    N, R = 10, 0.86  # band segments round the head, band radius
    seg = 2 * R * math.tan(math.pi / N) + 0.04
    for k in range(N):
        a = math.tau * k / N  # k = 0 at the front (-Z)
        x, z = -math.sin(a) * R, -math.cos(a) * R
        yaw = a
        band.box((seg, 0.42, 0.16), (x, 0.21, z), yaw)  # the gold band
        band.box((seg, 0.08, 0.22), (x * 1.03, 0.04, z * 1.03), yaw)  # a lip round the bottom
        band.box((seg, 0.07, 0.2), (x * 1.02, 0.42, z * 1.02), yaw)  # and round the top
        # pearls along the band's middle, two per segment
        for off in (-0.25, 0.25):
            b = a + off * math.tau / N
            pearls.pearl(0.09, (-math.sin(b) * (R + 0.13), 0.22, -math.cos(b) * (R + 0.13)))
        if k == 0:
            continue  # the front point is the gem
        if k % 2 == 1:
            # tall coral branch: a stalk leaning out, two side twigs, round tips
            sx, sz = -math.sin(a) * (R - 0.02), -math.cos(a) * (R - 0.02)
            h = 0.75 if k in (3, 7) else 0.62
            coral.box((0.16, h, 0.16), (sx * 1.04, 0.45 + h / 2, sz * 1.04), yaw, tilt=-0.18)
            for side in (-1, 1):
                ty = 0.55 + h * (0.45 if side < 0 else 0.6)
                tx = sx + math.cos(a) * side * 0.15
                tz = sz - math.sin(a) * side * 0.15
                coral.box((0.12, 0.3, 0.12), (tx * 1.06, ty, tz * 1.06), yaw, roll=-side * 0.7)
                coral.box((0.14, 0.14, 0.14), (tx * 1.06 + math.cos(a) * side * 0.11, ty + 0.13, (tz * 1.06) - math.sin(a) * side * 0.11), yaw)
            coral.box((0.2, 0.2, 0.2), (sx * 1.07, 0.45 + h + 0.05, sz * 1.07), yaw)
        else:
            # short gold point topped with a big pearl
            band.box((0.18, 0.28, 0.14), (x, 0.58, z), yaw)
            band.box((0.1, 0.12, 0.1), (x, 0.76, z), yaw)
            pearls.pearl(0.13, (x * 1.01, 0.9, z * 1.01))
    # the front: a tall gold setting with claws, holding the glowing gem
    fz = -R - 0.05
    setting.box((0.62, 0.62, 0.12), (0, 0.62, fz + 0.04))  # back plate
    setting.box((0.16, 0.95, 0.14), (0, 0.48, fz + 0.06))  # spine up the band
    for (cx, cy) in ((-0.3, 0.92), (0.3, 0.92), (-0.3, 0.34), (0.3, 0.34)):  # four claws
        setting.box((0.12, 0.12, 0.22), (cx, cy, fz - 0.06))
    setting.box((0.14, 0.24, 0.14), (0, 1.15, fz))  # a little crest above the gem
    pearls.pearl(0.11, (0, 1.32, fz))
    gem.gem(0.3, (0, 0.62, fz - 0.14), h=1.25)
    # two small side gems, left and right
    for side in (-1, 1):
        a = side * math.tau * 2.5 / N
        gem.gem(0.11, (-math.sin(a) * (R + 0.1), 0.25, -math.cos(a) * (R + 0.1)), h=1.1)
    return [g.object() for g in (band, coral, pearls, setting, gem)]


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = build()
    empty = bpy.data.objects.new("TopThiefCrown", None)
    bpy.context.scene.collection.objects.link(empty)
    for o in objs:
        o.parent = empty
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [empty] + objs:
        o.select_set(True)
    path = os.path.join(ROOT, "models", "TopThiefCrown.glb")
    kw = dict(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", path)

    # preview: Eevee, on a blocky head, with a warm sunset light
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.use_bloom = True
    except Exception:
        pass
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.33, 0.45, 1)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = world
    head = bpy.data.meshes.new("Head")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = v(vert.co.x * 1.6, vert.co.y * 1.6 - 0.75, vert.co.z * 1.6)
    bm.to_mesh(head)
    bm.free()
    hm = bpy.data.materials.new("Skin")
    hm.diffuse_color = (0.95, 0.75, 0.25, 1)
    hm.use_nodes = True
    next(n for n in hm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.95, 0.75, 0.25, 1)
    head.materials.append(hm)
    ho = bpy.data.objects.new("PreviewHead", head)
    sc.collection.objects.link(ho)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = (1.0, 0.85, 0.7)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    glow = bpy.data.objects.new("GemGlow", bpy.data.lights.new("GemGlow", "POINT"))
    glow.data.energy = 25
    glow.data.color = (0.3, 0.9, 1.0)
    glow.location = v(0, 0.62, -1.3)
    sc.collection.objects.link(glow)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    files = []
    for name, pos in (("front", (2.0, 2.4, -4.6)), ("side", (-4.4, 3.2, -1.8))):
        cam.location = v(*pos)
        cam.rotation_euler = (v(0, 0.45, 0) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 800, 800
        f = os.path.join(ROOT, "previews", f"_crown_{name}.png")
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
    try:
        import numpy as np
        tiles = []
        for f in files:
            im = bpy.data.images.load(f)
            tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
        sheet = np.concatenate(tiles, axis=1)
        out = bpy.data.images.new("Sheet", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.ravel().tolist()
        out.filepath_raw = os.path.join(ROOT, "previews", "Crown_Preview.png")
        out.file_format = "PNG"
        out.save()
        for f in files:
            os.remove(f)
        print("SHEET", out.filepath_raw)
    except Exception as e:
        print("SHEET FAILED", e)
    bpy.data.objects.remove(ho, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Crown.blend"))
    print("SAVED")


main()
