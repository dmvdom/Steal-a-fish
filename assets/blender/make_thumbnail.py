# Steal a Fish store art (store chat): renders the game thumbnail options from our own Blender kits.
#   blender -b --factory-startup -P make_thumbnail.py -- <option> <out.png> [width height]
# option: shore | square | nessie
# Coordinates: Blender (x, y) = game (x, -z); the sea is +Y, the beach -Y, Shell Square at (0, -70).
# Everything here is original: our landmark, plaza and reef kits, our box-mob guardians and a
# generic blocky runner built from cubes. The title is added afterwards by thumb_post.py.
import bpy, sys, math, os
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]
OPTION = args[0] if args else "shore"
OUT = args[1] if len(args) > 1 and args[1] != "-" else os.path.join(HERE, "..", "store", "raw", "thumb_%s_raw.png" % OPTION)
LEGS = os.environ.get("THUMB_LEGS", "green")  # classic avatar legs: "green" or "blue" (args 2-3 are width, height)
W = int(args[2]) if len(args) > 2 else 1920
H = int(args[3]) if len(args) > 3 else 1080

scene = bpy.context.scene
for o in list(scene.objects):
    bpy.data.objects.remove(o, do_unlink=True)

def rgb(r, g, b):
    return (r / 255) ** 2.2, (g / 255) ** 2.2, (b / 255) ** 2.2, 1

def mat(name, color, rough=0.6, emit=None, strength=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = emit
        p.inputs["Emission Strength"].default_value = strength
    return m

# ---------------------------------------------------------------------------
# Kits: append a few roots (and all their children) from our .blend files
# ---------------------------------------------------------------------------
def append_roots(blend, wanted, offset=Vector((0, 0, 0)), skip=()):
    path = os.path.join(HERE, blend)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    keep = {}
    for o in dst.objects:
        if o is None:
            continue
        top = o
        while top.parent:
            top = top.parent
        wantit = any(top.name == w or top.name.startswith(w) for w in wanted) and not any(top.name.startswith(k) for k in skip)
        if wantit and o.type in ("MESH", "EMPTY", "CURVE"):
            scene.collection.objects.link(o)
            if o.parent is None:
                keep[o.name] = o
                o.location += offset
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    return keep

def place(root, loc, rot_z=0.0, scale=1.0):
    root.location = Vector(loc)
    root.rotation_euler = Euler((0, 0, math.radians(rot_z)))
    root.scale = (scale, scale, scale)

def instance(blend, root_name, copies):
    """Append one template root and duplicate it for each (loc, rot, scale)."""
    roots = append_roots(blend, [root_name])
    base = roots.get(root_name) or next(iter(roots.values()))
    out = []
    for i, (loc, rot, sc) in enumerate(copies):
        if i == 0:
            r = base
        else:
            r = base.copy()
            scene.collection.objects.link(r)
            # deep copy children
            def dup(src, parent):
                n = src.copy()
                scene.collection.objects.link(n)
                n.parent = parent
                n.matrix_parent_inverse = src.matrix_parent_inverse.copy()
                for ch in src.children:
                    dup(ch, n)
            for ch in base.children:
                dup(ch, r)
        place(r, loc, rot, sc)
        out.append(r)
    return out

# ---------------------------------------------------------------------------
# World: golden-hour gradient sky + a low sun disc, warm haze
# ---------------------------------------------------------------------------
PAL = {
    "shore": dict(horizon=rgb(255, 168, 112), mid=rgb(250, 120, 130), top=rgb(78, 70, 150), sun=(1.0, 0.62, 0.38)),
    "square": dict(horizon=rgb(255, 180, 120), mid=rgb(245, 130, 125), top=rgb(70, 80, 160), sun=(1.0, 0.66, 0.42)),
    "nessie": dict(horizon=rgb(255, 140, 120), mid=rgb(220, 90, 150), top=rgb(95, 60, 150), sun=(1.0, 0.55, 0.45)),
}[OPTION]

world = bpy.data.worlds.new("Sunset")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
bg = nt.nodes.new("ShaderNodeBackground")
outn = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], outn.inputs["Surface"])
els = ramp.color_ramp.elements
# Generated Z in a world is the view direction's height: 0 = horizon, 1 = straight up
els[0].position, els[0].color = 0.0, PAL["horizon"]
els[1].position, els[1].color = 0.42, PAL["top"]
mid = els.new(0.13)
mid.color = PAL["mid"]
bg.inputs["Strength"].default_value = 1.1

# ---------------------------------------------------------------------------
# Ground: sand and sea (our own materials so the sea reflects the sunset)
# ---------------------------------------------------------------------------
def plane(name, size, loc, material):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0], size[1], 1)
    o.data.materials.append(material)
    return o

sand = mat("Sand", rgb(250, 214, 160), rough=0.85)
sea = mat("Sea", rgb(20, 120, 135), rough=0.22)
p = sea.node_tree.nodes["Principled BSDF"]
noise = sea.node_tree.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 0.08
bump = sea.node_tree.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.25
sea.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
sea.node_tree.links.new(bump.outputs["Normal"], p.inputs["Normal"])
shallow = mat("Shallow", rgb(70, 205, 195), rough=0.25)
foam = mat("Foam", rgb(255, 245, 230), rough=0.5)

plane("Beach", (1600, 600), (0, -300, 0), sand)
plane("Sea", (3200, 3000), (0, 1500, -0.35), sea)
plane("Shallows", (1600, 26), (0, 13, -0.3), shallow)
plane("Foam", (1600, 1.6), (0, 0.8, -0.25), foam)

# ---------------------------------------------------------------------------
# Landmarks + Shell Square + reef pieces
# ---------------------------------------------------------------------------
SKIP = {"shore": ("P_LanternString_75",), "nessie": ("P_LanternString_-75",)}.get(OPTION, ())
append_roots("LandmarksKit.blend", ["P_CoralArch", "P_Lighthouse", "P_LanternString", "P_TidePool", "P_SeaStack"], skip=SKIP)
append_roots("PlazaKit.blend", ["P_"], offset=Vector((0, -70, 0)))

reef_spots = {
    "shore": [("ReefBranchCoral", (84, 6, -0.4), 20, 2.0), ("ReefFanCoral", (114, 9, -0.4), -30, 2.2), ("ReefBrainCoral", (90, 14, -0.4), 0, 2.4),
              ("ReefAnemone", (108, 3, -0.3), 0, 2.0), ("ReefTubeCoral", (72, -6, 0), 40, 1.6), ("ReefStarfish", (101, -30, 0.05), 30, 1.5)],
    "square": [("ReefBranchCoral", (38, 10, -0.4), 20, 2.0), ("ReefFanCoral", (52, 6, -0.4), -30, 2.2), ("ReefBrainCoral", (24, 14, -0.4), 0, 2.4),
               ("ReefAnemone", (46, 16, -0.3), 0, 2.0)],
    "nessie": [("ReefBranchCoral", (-116, 7, -0.4), 20, 2.2), ("ReefFanCoral", (-84, 8, -0.4), -30, 2.4), ("ReefCoralSpire", (-122, 18, -0.4), 0, 1.6),
               ("ReefAnemone", (-92, 3, -0.3), 0, 2.0), ("ReefTubeCoral", (-128, -8, 0), 40, 1.6), ("ReefStarfish", (-98, -30, 0.05), 30, 1.5)],
}[OPTION]
by_kind = {}
for kind, loc, rot, sc in reef_spots:
    by_kind.setdefault(kind, []).append((loc, rot, sc))
for kind, copies in by_kind.items():
    instance("ReefKit.blend", kind, copies)

# ---------------------------------------------------------------------------
# The runner: a generic blocky avatar carrying a glowing egg (built here, faces -Y)
# ---------------------------------------------------------------------------
def box(name, size, loc, material, parent, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = Euler(tuple(math.radians(a) for a in rot))
    bev = o.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.06
    bev.segments = 2
    o.data.materials.append(material)
    o.parent = parent
    return o

def runner(loc, heading_deg, scale):
    # The classic default Roblox look: blocky R6 body, yellow head and arms, blue torso,
    # green legs (or blue legs with LEGS = "blue"), simple smile face.
    root = bpy.data.objects.new("Runner", None)
    scene.collection.objects.link(root)
    skin = mat("Skin", rgb(245, 205, 48), 0.5)        # Bright yellow
    shirt = mat("Shirt", rgb(13, 105, 172), 0.5)      # Bright blue
    legs = mat("Legs", rgb(13, 105, 172) if LEGS == "blue" else rgb(105, 185, 60), 0.5)  # classic green, a touch stronger so it stays green in the sunset light
    dark = mat("Face", rgb(20, 20, 20), 0.4)
    # legs mid-stride (R6: 1 x 1 x 2, straight under the torso)
    box("LegL", (1.0, 1.0, 2.0), (-0.5, -0.5, 1.05), legs, root, (-28, 0, 0))
    box("LegR", (1.0, 1.0, 2.0), (0.5, 0.5, 1.05), legs, root, (28, 0, 0))
    # torso (2 x 1 x 2) leaning into the run
    box("Torso", (2.0, 1.0, 2.0), (0, -0.15, 3.05), shirt, root, (-10, 0, 0))
    # head: the classic rounded block, a little wider than tall
    head = box("Head", (1.25, 1.2, 1.15), (0, -0.35, 4.68), skin, root, (-8, 0, 0))
    head.modifiers["Bevel"].width = 0.28
    head.modifiers["Bevel"].segments = 4
    # default smile face: two tall oval eyes and a curved smile
    for sx in (-0.24, 0.24):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(sx, -1.0, 4.82))
        e = bpy.context.active_object
        e.scale = (0.75, 0.35, 1.5)
        e.data.materials.append(dark)
        e.parent = root
    for i in range(9):
        a = math.radians(-60 + i * 15)
        box("Smile", (0.09, 0.05, 0.07), (math.sin(a) * 0.36, -1.01, 4.62 - math.cos(a) * 0.2), dark, root, (0, -math.degrees(a), 0))
    # arms (1 x 1 x 2), one swinging back, one round the egg
    box("ArmL", (1.0, 1.0, 2.0), (-1.5, 0.35, 3.2), skin, root, (35, 0, 6))
    box("ArmR", (1.0, 1.0, 2.0), (1.35, -0.95, 3.15), skin, root, (-75, 0, -25))
    # the egg
    egg_m = mat("Egg", rgb(255, 214, 100), 0.25, emit=rgb(255, 196, 70), strength=9.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, segments=32, ring_count=16, location=(0.75, -1.6, 3.0))
    egg = bpy.context.active_object
    egg.name = "GlowEgg"
    egg.scale = (1.05, 1.05, 1.35)
    bpy.ops.object.shade_smooth()
    egg.data.materials.append(egg_m)
    egg.parent = root
    spots = mat("EggSpots", rgb(255, 140, 110), 0.3, emit=rgb(255, 120, 90), strength=2.0)
    for (x, z) in ((0.45, 3.35), (1.1, 2.75), (0.8, 3.75), (0.5, 2.55)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(x, -2.35, z))
        s = bpy.context.active_object
        s.scale = (1, 0.4, 1)
        s.data.materials.append(spots)
        s.parent = root
    light = bpy.data.lights.new("EggLight", "POINT")
    light.energy = 900
    light.color = (1.0, 0.78, 0.4)
    light.shadow_soft_size = 1.2
    lo = bpy.data.objects.new("EggLight", light)
    scene.collection.objects.link(lo)
    lo.location = (0.9, -2.8, 3.2)
    lo.parent = root
    place(root, loc, heading_deg, scale)
    return root

# ---------------------------------------------------------------------------
# Shots
# ---------------------------------------------------------------------------
def camera(loc, target, lens):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = lens
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

def sun(direction_from, strength, color):
    s = bpy.data.lights.new("Sun", "SUN")
    s.energy = strength
    s.color = color
    s.angle = math.radians(3)
    o = bpy.data.objects.new("Sun", s)
    scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(direction_from)).to_track_quat("-Z", "Y").to_euler()

def sun_disc(loc, radius):
    m = mat("SunDisc", rgb(255, 230, 170), emit=rgb(255, 220, 150), strength=12)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc)
    bpy.context.active_object.data.materials.append(m)

if OPTION == "shore":
    runner((96, -33, 0), 18, 1.6)
    t = append_roots("SeaTurtle.blend", ["SeaTurtle"])["SeaTurtle"]
    place(t, (105, -13, 0.2), 162, 2.5)
    camera((100, -58, 4.2), (101, -10, 10), 28)
    sun((0.8, -0.35, 0.2), 6.5, PAL["sun"])
    sun_disc((260, 1600, 70), 60)
elif OPTION == "square":
    # from the inland side of Shell Square, looking out over the plaza to the sunset sea
    runner((13, -58, 1.2), 12, 1.7)
    t = append_roots("SeaTurtle.blend", ["SeaTurtle"])["SeaTurtle"]
    place(t, (6, -34, 0.6), 170, 2.3)
    camera((22, -112, 20), (6, -34, 6), 34)
    sun((0.7, 0.6, 0.25), 5.5, PAL["sun"])
    sun_disc((-200, 1600, 60), 60)
elif OPTION == "nessie":
    runner((-104, -46, 0), -12, 1.6)
    n = append_roots("LochNess.blend", ["LochNess"])["LochNess"]
    place(n, (-96, -16, -2.5), 168, 1.7)
    n.rotation_euler = Euler((math.radians(-24), 0, math.radians(168)))  # lunging at the runner
    camera((-94, -76, 3.2), (-100, -14, 14), 30)
    sun((-0.8, -0.2, 0.16), 4.5, PAL["sun"])
    sun_disc((-300, 1600, 80), 70)

# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------
r = scene.render
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        r.engine = eng
        break
    except TypeError:
        pass
try:
    scene.eevee.taa_render_samples = 64
    scene.eevee.use_shadows = True
    scene.eevee.use_raytracing = True
except AttributeError:
    pass
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Punchy"
except TypeError:
    pass
r.resolution_x, r.resolution_y = W, H
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
r.filepath = os.path.abspath(OUT)
os.makedirs(os.path.dirname(r.filepath), exist_ok=True)
bpy.ops.render.render(write_still=True)
print("WROTE", r.filepath)
