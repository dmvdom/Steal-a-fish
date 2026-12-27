# Store art: renders the real in-game pixel fish, eggs and a scared blocky player as cut-out pictures.
#   blender -b -P assets/store/render_actors.py -- NAME [NAME ...]     -> assets/store/actors/NAME.png
# make_thumbs.py puts the cut-outs together. The meshes come from assets/voxel/out (voxfish.py / voxegg.py exports).
import math, os, pickle, sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
VOX = os.path.join(HERE, "..", "voxel", "out")
FISH = lambda n: os.path.join(VOX, "meshes", n + ".pkl")
EGG = lambda n: os.path.join(VOX, "eggmeshes", n + ".pkl")

# name: what, yaw (0 = nose at the camera, + = nose to the left), pitch (camera above), roll, lens (short = dramatic), rim colour, size
SHOTS = {
    "megalodon": dict(src=FISH("Megalodon"), yaw=34, pitch=-7, lens=20, rim=(0.25, 0.75, 1.0), size=(1500, 1200)),
    "kraken": dict(src=FISH("Kraken"), yaw=10, pitch=2, lens=22, rim=(0.85, 0.3, 1.0), size=(1700, 1300)),
    "rainbow": dict(src=FISH("Rainbow Leviathan"), yaw=36, pitch=4, lens=24, rim=(1.0, 0.9, 0.5), size=(1300, 1100)),
    "koi": dict(src=FISH("Koi Dragon"), yaw=40, pitch=4, lens=26, rim=(1.0, 0.85, 0.4), size=(1100, 900)),
    "whale": dict(src=FISH("Crystal Whale"), yaw=-42, pitch=4, lens=26, rim=(0.7, 0.9, 1.0), size=(1100, 900)),
    "clown": dict(src=FISH("Clownfish"), yaw=48, pitch=6, lens=35, rim=(1.0, 0.9, 0.6), size=(700, 560)),
    "tang": dict(src=FISH("Blue Tang"), yaw=-48, pitch=6, lens=35, rim=(1.0, 0.9, 0.6), size=(700, 560)),
    "puffer": dict(src=FISH("Pufferfish"), yaw=-30, pitch=6, lens=35, rim=(1.0, 0.9, 0.6), size=(700, 560)),
    "egg": dict(src=EGG("4_Secret"), yaw=0, pitch=4, lens=40, rim=(1.0, 0.85, 0.4), size=(1000, 1000)),
    "player": dict(player=EGG("4_Secret"), yaw=-14, pitch=-4, roll=-14, lens=24, rim=(1.0, 0.85, 0.4), size=(1000, 1300)),
    "player2": dict(player=EGG("1_Legendary"), yaw=24, pitch=8, roll=12, lens=26, rim=(1.0, 0.6, 1.0), size=(1000, 1300)),
}


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def material(kind, alpha=1.0):
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(a.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = {"plain": 0.16, "glow": 1.5, "clear": 0.3}[kind]
    p.inputs["Roughness"].default_value = 0.55
    p.inputs["Alpha"].default_value = alpha
    return m


def load(path, parent):
    mats = {"plain": material("plain"), "glow": material("glow")}
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for name, (q, n, c) in pickle.load(open(path, "rb"))["meshes"].items():
        q = np.asarray(q, float)
        if not len(q):
            continue
        lo, hi = np.minimum(lo, q.min((0, 1))), np.maximum(hi, q.max((0, 1)))
        me = bpy.data.meshes.new(name)
        me.from_pydata(q.reshape(-1, 3).tolist(), [], np.arange(len(q) * 4).reshape(-1, 4).tolist())
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        rgba = np.ones((len(q) * 4, 4))
        rgba[:, :3] = np.repeat(lin(np.asarray(c) * 17 / 255), 4, 0)
        col.data.foreach_set("color", rgba.ravel())
        kind = "glow" if name.endswith("__n") else "plain"
        if "__t" in name:
            me.materials.append(material("clear", 0.45))
        else:
            me.materials.append(mats[kind])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = parent
    return lo, hi


def flat(rgb, glow=0.22):
    m = bpy.data.materials.new("flat")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    c = (*lin(np.array(rgb) / 255), 1)
    p.inputs["Base Color"].default_value = c
    p.inputs["Emission Color"].default_value = c
    p.inputs["Emission Strength"].default_value = glow
    p.inputs["Roughness"].default_value = 0.45
    return m


def box(size, at, m, parent, rot=(0, 0, 0), bevel=0.07):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.location = at
    o.rotation_euler = Euler([math.radians(a) for a in rot])
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = bevel, 3
    o.data.materials.append(m)
    o.parent = parent
    return o


def pivot(at, rot, parent):
    e = bpy.data.objects.new("p", None)
    bpy.context.scene.collection.objects.link(e)
    e.location, e.rotation_euler, e.parent = at, Euler([math.radians(a) for a in rot]), parent
    return e


def player(root, egg):
    """classic blocky player facing +y, egg held up over the head, legs kicking, scared face"""
    skin, shirt, legs = flat((255, 208, 40)), flat((20, 120, 235)), flat((90, 205, 60))
    white, ink, red = flat((255, 255, 255), 0.5), flat((24, 16, 30), 0), flat((220, 50, 70), 0.3)
    box((2, 1, 2), (0, 0, 0), shirt, root)
    head = pivot((0, 0.1, 1.0), (-6, 0, 0), root)
    box((1.3, 1.25, 1.2), (0, 0, 0.62), skin, head, bevel=0.24)
    for s in (-1, 1):
        box((0.34, 0.06, 0.44), (s * 0.27, 0.62, 0.78), white, head, bevel=0.1)
        box((0.15, 0.06, 0.2), (s * 0.24, 0.66, 0.76), ink, head, bevel=0.05)
        box((0.36, 0.06, 0.08), (s * 0.29, 0.64, 1.1), ink, head, (0, s * 18, 0), 0.02)
        arm = pivot((s * 1.42, 0, 0.7), (8, s * -9, 0), root)
        box((0.92, 0.95, 2), (0, 0, 0.8), skin, arm)
        leg = pivot((s * 0.5, 0, -1), (38 if s > 0 else -42, 0, 0), root)
        box((0.95, 0.95, 2), (0, 0, -0.95), legs, leg)
    box((0.5, 0.06, 0.3), (0, 0.63, 0.3), ink, head, bevel=0.12)
    box((0.28, 0.06, 0.1), (0, 0.66, 0.22), red, head, bevel=0.04)
    hold = pivot((0, 0.1, 2.75), (0, 0, 0), root)
    lo, hi = load(egg, hold)
    k = 3.5 / max(hi - lo)
    hold.scale = (k, k, k)
    hold.location = Vector((0, 0.1, 2.7)) - Vector(((lo[0] + hi[0]) / 2 * k, (lo[1] + hi[1]) / 2 * k, lo[2] * k))


def light(kind, energy, colour, direction):
    d = bpy.data.lights.new(kind, "SUN")
    d.energy, d.color, d.angle = energy, colour, 0.12
    o = bpy.data.objects.new(kind, d)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()


def render(name):
    s = SHOTS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    root = pivot((0, 0, 0), (0, 0, 0), None)
    player(root, s["player"]) if "player" in s else load(s["src"], root)
    bpy.context.view_layer.update()
    pts = np.array([o.matrix_world @ Vector(c) for o in sc.objects if o.type == "MESH" for c in o.bound_box])
    mid = Vector((pts.min(0) + pts.max(0)) / 2)
    ya, pa = math.radians(s["yaw"]), math.radians(s["pitch"])
    to = Vector((math.sin(ya) * math.cos(pa), math.cos(ya) * math.cos(pa), math.sin(pa)))
    side = Vector((0, 0, 1)).cross(to).normalized()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = s["lens"]
    W, H = s["size"]
    sc.render.resolution_x, sc.render.resolution_y = W, H
    # step back until every point is in the picture, turned so the subject sits in the middle
    cam.rotation_euler = (-to).to_track_quat("-Z", "Y").to_euler()
    R = np.array(cam.rotation_euler.to_matrix())
    allp = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices][:: max(1, len(o.data.vertices) // 400)]) for o in sc.objects if o.type == "MESH"])
    loc = (allp - np.array(mid)) @ R
    f = s["lens"] / 36 * max(W, H)
    d = loc[:, 2].max() + 0.05
    for _ in range(600):
        z = d - loc[:, 2]
        x, y = loc[:, 0] / z * f, loc[:, 1] / z * f
        if np.ptp(x) < W * 0.93 and np.ptp(y) < H * 0.93:
            break
        d *= 1.02
    cam.location = mid + to * d
    cam.data.shift_x, cam.data.shift_y = (x.min() + x.max()) / 2 / max(W, H), (y.min() + y.max()) / 2 / max(W, H)
    up = Vector((0, 0, 1))
    light("key", 3.6, (1, 0.96, 0.88), to * 0.8 + side * 0.7 + up * 1.0)
    light("fill", 0.9, (0.6, 0.8, 1.0), to * 1.0 - side * 1.0 - up * 0.3)
    light("rim", 6.0, s["rim"], -to * 1.0 - side * 0.8 + up * 0.7)
    light("rim2", 4.0, s["rim"], -to * 1.0 + side * 1.0 + up * 0.1)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.5, 0.75, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 48
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = os.path.join(HERE, "actors", name + ".png")
    bpy.ops.render.render(write_still=True)
    print("ACTOR", name)


for n in sys.argv[sys.argv.index("--") + 1:]:
    render(n)
