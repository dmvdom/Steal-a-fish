# Steal a Fish store art (store chat): the underwater chase thumbnail.
#   blender -b -P make_thumbnail_shark.py -- [out.png] [width height]
# A classic blocky Roblox-style avatar swims up toward the light with the glowing egg while a
# giant blocky shark lunges after it. All original: the shark and avatar are built here from
# boxes, the reef pieces come from our own ReefKit. The title is added by thumb_post.py.
import bpy, sys, math, os, random
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RAW_NAME = "thumb_greatwhite_raw.png" if os.environ.get("THUMB_SHOT") == "greatwhite" else "thumb_shark_raw.png"
OUT = args[0] if args and args[0] != "-" else os.path.join(HERE, "..", "store", "raw", RAW_NAME)
W = int(args[1]) if len(args) > 1 else 1920
H = int(args[2]) if len(args) > 2 else 1080
random.seed(7)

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

def box(name, size, loc, material, parent, rot=(0, 0, 0), bevel=0.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = Euler(tuple(math.radians(a) for a in rot))
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
    o.data.materials.append(material)
    o.parent = parent
    return o

def empty(name):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    return e

# ---------------------------------------------------------------------------
# Reef kit pieces (same loader as make_thumbnail.py)
# ---------------------------------------------------------------------------
def append_roots(blend, wanted):
    with bpy.data.libraries.load(os.path.join(HERE, blend), link=False) as (src, dst):
        dst.objects = list(src.objects)
    keep = {}
    for o in dst.objects:
        if o is None:
            continue
        top = o
        while top.parent:
            top = top.parent
        if any(top.name == w for w in wanted) and o.type in ("MESH", "EMPTY", "CURVE"):
            scene.collection.objects.link(o)
            if o.parent is None:
                keep[o.name] = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    return keep

def instance(root, copies):
    def dup(src, parent):
        n = src.copy()
        scene.collection.objects.link(n)
        n.parent = parent
        n.matrix_parent_inverse = src.matrix_parent_inverse.copy()
        for ch in src.children:
            dup(ch, n)
        return n
    for i, (loc, rot, sc) in enumerate(copies):
        r = root if i == 0 else dup(root, None)
        r.location = Vector(loc)
        r.rotation_euler = Euler((0, 0, math.radians(rot)))
        r.scale = (sc, sc, sc)

# ---------------------------------------------------------------------------
# Water: deep-blue gradient, a bright surface overhead, blue haze, light shafts
# ---------------------------------------------------------------------------
world = bpy.data.worlds.new("Underwater")
scene.world = world
world.use_nodes = True
nt = world.node_tree
bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
half = nt.nodes.new("ShaderNodeMapRange")
half.inputs["From Min"].default_value = -1.0
nt.links.new(sep.outputs["Z"], half.inputs["Value"])
nt.links.new(half.outputs["Result"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
cr = ramp.color_ramp
cr.elements[0].position = 0.0
cr.elements[0].color = rgb(4, 22, 48)
cr.elements[1].position = 0.5
cr.elements[1].color = rgb(25, 125, 155)
e = cr.elements.new(0.82)
e.color = rgb(130, 225, 238)
bg.inputs["Strength"].default_value = 1.0

# surface seen from below: bright, rippled
surf = mat("Surface", rgb(160, 240, 245), 0.1, emit=rgb(170, 245, 250), strength=3.0)
sp = surf.node_tree.nodes["Principled BSDF"]
noise = surf.node_tree.nodes.new("ShaderNodeTexVoronoi")
noise.inputs["Scale"].default_value = 500  # generated coords span the whole plane: ~40-stud ripples
rm = surf.node_tree.nodes.new("ShaderNodeValToRGB")
rm.color_ramp.elements[0].color = rgb(60, 170, 195)
rm.color_ramp.elements[1].color = rgb(220, 255, 255)
surf.node_tree.links.new(noise.outputs["Distance"], rm.inputs["Fac"])
# toward the horizon the surface fades into the same teal as the water below it, so the
# plane's vanishing line never shows
sn = surf.node_tree
lwf = sn.nodes.new("ShaderNodeLayerWeight")
lwf.inputs["Blend"].default_value = 0.5
pf = sn.nodes.new("ShaderNodeMath")
pf.operation = "POWER"
pf.inputs[1].default_value = 3.0
sn.links.new(lwf.outputs["Facing"], pf.inputs[0])
mixc = sn.nodes.new("ShaderNodeMix")
mixc.data_type = "RGBA"
sn.links.new(pf.outputs[0], mixc.inputs["Factor"])
sn.links.new(rm.outputs["Color"], mixc.inputs[6])
mixc.inputs[7].default_value = rgb(25, 125, 155)
sn.links.new(mixc.outputs[2], sp.inputs["Emission Color"])
sp.inputs["Base Color"].default_value = (0, 0, 0, 1)
sp.inputs["Emission Strength"].default_value = 1.0
bpy.ops.mesh.primitive_plane_add(size=20000, location=(0, 0, 46))  # huge, so its far edge never shows as a line
bpy.context.active_object.data.materials.append(surf)

# sand floor far below
# (no floor: the camera looks up toward the light, and a floor edge shows as a band)

# blue haze so distance fades to deep water
haze = bpy.data.materials.new("Haze")
haze.use_nodes = True
hn = haze.node_tree
for n in list(hn.nodes):
    if n.type != "OUTPUT_MATERIAL":
        hn.nodes.remove(n)
vol = hn.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Color"].default_value = rgb(40, 170, 190)
vol.inputs["Density"].default_value = 0.0045
vol.inputs["Anisotropy"].default_value = 0.55
vol.inputs["Absorption Color"].default_value = rgb(20, 110, 150)
hn.links.new(vol.outputs["Volume"], hn.nodes["Material Output"].inputs["Volume"])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -60))
hz = bpy.context.active_object
hz.scale = (500, 500, 212)  # reaches far below the camera so the fog never ends in view
hz.data.materials.append(haze)

# light shafts: soft additive beams angled down from the surface
beam = bpy.data.materials.new("Beam")
beam.use_nodes = True
bn = beam.node_tree
for n in list(bn.nodes):
    if n.type != "OUTPUT_MATERIAL":
        bn.nodes.remove(n)
btc = bn.nodes.new("ShaderNodeTexCoord")
bsep = bn.nodes.new("ShaderNodeSeparateXYZ")
bramp = bn.nodes.new("ShaderNodeValToRGB")
bramp.color_ramp.elements[0].color = (0, 0, 0, 1)
bramp.color_ramp.elements[1].position = 0.5
bramp.color_ramp.elements[1].color = (1, 1, 1, 1)
fade = bramp.color_ramp.elements.new(0.72)  # fades out before the cone meets the surface
fade.color = (0, 0, 0, 1)
emis = bn.nodes.new("ShaderNodeEmission")
emis.inputs["Color"].default_value = rgb(190, 250, 255)
emis.inputs["Strength"].default_value = 0.55
transp = bn.nodes.new("ShaderNodeBsdfTransparent")
add = bn.nodes.new("ShaderNodeAddShader")
mul = bn.nodes.new("ShaderNodeMath")
mul.operation = "MULTIPLY"
bn.links.new(btc.outputs["Generated"], bsep.inputs[0])
bn.links.new(bsep.outputs["Z"], bramp.inputs["Fac"])
bn.links.new(bramp.outputs["Color"], mul.inputs[0])
mul.inputs[1].default_value = 0.8
lw = bn.nodes.new("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.5
inv = bn.nodes.new("ShaderNodeMath")
inv.operation = "SUBTRACT"
inv.inputs[0].default_value = 1.0
bn.links.new(lw.outputs["Facing"], inv.inputs[1])
pw = bn.nodes.new("ShaderNodeMath")
pw.operation = "POWER"
pw.inputs[1].default_value = 3.0
bn.links.new(inv.outputs[0], pw.inputs[0])
mul2 = bn.nodes.new("ShaderNodeMath")
mul2.operation = "MULTIPLY"
bn.links.new(mul.outputs[0], mul2.inputs[0])
bn.links.new(pw.outputs[0], mul2.inputs[1])
bn.links.new(mul2.outputs[0], emis.inputs["Strength"])
bn.links.new(emis.outputs[0], add.inputs[0])
bn.links.new(transp.outputs[0], add.inputs[1])
bn.links.new(add.outputs[0], bn.nodes["Material Output"].inputs["Surface"])
try:
    beam.surface_render_method = "BLENDED"
except AttributeError:
    beam.blend_method = "BLEND"
# all behind the action (y > 35) so they never wash over the avatar; tops hidden above the surface
for (x, y, w, tilt) in ((-46, 50, 6, 14), (-24, 62, 4, 12), (-6, 48, 7, 16), (16, 70, 5, 13), (34, 52, 7, 18), (58, 66, 6, 15), (-64, 74, 5, 12)):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=w * 1.8, radius2=w * 0.6, depth=150, location=(x, y, 10))
    c = bpy.context.active_object
    c.rotation_euler = Euler((math.radians(-tilt * 0.4), math.radians(tilt), 0))
    c.data.materials.append(beam)

# ---------------------------------------------------------------------------
# The swimmer: classic blocky avatar (yellow head and arms, blue torso, green legs)
# built upright, then tipped forward into a swim toward the light
# ---------------------------------------------------------------------------
def swimmer(loc, pitch, heading, scale):
    root = empty("Swimmer")
    # a little self-glow keeps the classic colours from going khaki in the blue water
    skin = mat("Skin", rgb(250, 205, 30), 0.5, emit=rgb(250, 200, 30), strength=0.35)
    shirt = mat("Shirt", rgb(13, 105, 172), 0.5, emit=rgb(13, 105, 190), strength=0.25)
    legs = mat("Legs", rgb(95, 190, 55), 0.5, emit=rgb(95, 190, 55), strength=0.3)
    dark = mat("Face", rgb(20, 20, 20), 0.4)
    box("LegL", (1.0, 1.0, 2.0), (-0.5, -0.35, 1.05), legs, root, (-22, 0, 0))
    box("LegR", (1.0, 1.0, 2.0), (0.5, 0.35, 1.0), legs, root, (24, 0, 0))
    box("Torso", (2.0, 1.0, 2.0), (0, 0, 3.05), shirt, root)
    head = box("Head", (1.25, 1.2, 1.15), (0, -0.15, 4.68), skin, root, (-22, 0, 0))
    head.modifiers["Bevel"].width = 0.28
    head.modifiers["Bevel"].segments = 4
    # face tipped up (head tilted back) so it looks ahead of the swim
    face = empty("Face")
    face.parent = root
    face.location = (0, -0.15, 4.68)
    face.rotation_euler = Euler((math.radians(-22), 0, 0))
    for sx in (-0.24, 0.24):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(sx, -0.62, 0.14))
        ey = bpy.context.active_object
        ey.scale = (0.75, 0.35, 1.5)
        ey.data.materials.append(dark)
        ey.parent = face
    for i in range(9):
        a = math.radians(-60 + i * 15)
        box("Smile", (0.09, 0.05, 0.07), (math.sin(a) * 0.36, -0.63, -0.06 - math.cos(a) * 0.2), dark, face, (0, -math.degrees(a), 0), bevel=0)
    # one arm reaching forward (up, before the tip), one hugging the egg
    box("ArmL", (1.0, 1.0, 2.0), (-1.5, -0.25, 5.0), skin, root, (12, 0, -8))
    box("ArmR", (1.0, 1.0, 2.0), (1.35, -0.95, 3.15), skin, root, (-75, 0, -25))
    egg_m = mat("Egg", rgb(255, 214, 100), 0.25, emit=rgb(255, 196, 70), strength=16.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, segments=32, ring_count=16, location=(0.75, -1.6, 3.0))
    egg = bpy.context.active_object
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
    light.energy = 1400
    light.color = (1.0, 0.78, 0.4)
    light.shadow_soft_size = 1.2
    lo = bpy.data.objects.new("EggLight", light)
    scene.collection.objects.link(lo)
    lo.location = (0.9, -2.8, 3.2)
    lo.parent = root
    root.location = Vector(loc)
    root.rotation_euler = Euler((math.radians(pitch), 0, math.radians(heading)))
    root.scale = (scale, scale, scale)
    return root

# ---------------------------------------------------------------------------
# The giant shark: blocky voxel style, mouth wide open. Built nose at x=0 facing -X.
# ---------------------------------------------------------------------------
def shark(loc, heading, pitch, scale, mega=False):
    """mega=True is the bigger, scarier Megalodon: charcoal hide with scars, a wider gape, two rows
    of big jagged teeth, an angry brow over larger glowing eyes and a red glow from the throat."""
    root = empty("Shark")
    if mega:
        top = mat("SharkTop", rgb(52, 60, 74), 0.6)
        top2 = mat("SharkTop2", rgb(40, 47, 60), 0.6)
        belly = mat("SharkBelly", rgb(196, 200, 206), 0.6)
        mouth = mat("SharkMouth", rgb(150, 18, 30), 0.7, emit=rgb(200, 20, 30), strength=2.2)
        tooth = mat("Tooth", rgb(255, 252, 236), 0.3, emit=rgb(255, 250, 230), strength=0.25)
        eye = mat("SharkEye", rgb(255, 30, 20), 0.3, emit=rgb(255, 30, 20), strength=22.0)
        gill = mat("Gill", rgb(120, 20, 30), 0.6, emit=rgb(150, 15, 25), strength=0.8)
        scar = mat("Scar", rgb(170, 175, 180), 0.7)
    else:
        top = mat("SharkTop", rgb(78, 96, 118), 0.55)
        top2 = mat("SharkTop2", rgb(64, 80, 100), 0.55)
        belly = mat("SharkBelly", rgb(228, 232, 238), 0.55)
        mouth = mat("SharkMouth", rgb(150, 28, 45), 0.7, emit=rgb(120, 10, 25), strength=0.6)
        tooth = mat("Tooth", rgb(255, 255, 250), 0.3)
        eye = mat("SharkEye", rgb(255, 40, 30), 0.3, emit=rgb(255, 40, 30), strength=8.0)
        gill = mat("Gill", rgb(40, 50, 64), 0.6)
    # jaws, hinged near x=8
    upper = empty("Upper")
    upper.parent = root
    upper.location = (8, 0, 0.6)
    upper.rotation_euler = Euler((0, math.radians(32 if mega else 26), 0))  # snout lifts
    box("Snout", (8.5, 7.4, 3.4), (-4.2, 0, 1.7), top, upper)
    box("SnoutBelly", (8.0, 7.0, 0.9), (-4.0, 0, 0.2), belly, upper)
    box("SnoutTip", (2.0, 5.4, 2.6), (-8.9, 0, 1.6), top, upper)
    lower = empty("Lower")
    lower.parent = root
    lower.location = (8, 0, -0.6)
    lower.rotation_euler = Euler((0, math.radians(-38 if mega else -30), 0))  # jaw drops
    if mega:
        # angry brow ridges slanting down toward the snout, over bigger eyes
        for side in (-1, 1):
            box("Brow", (3.2, 1.2, 0.9), (-3.4, side * 3.4, 3.55), top2, upper, (side * 10, -18, 0))
            box("EyeRing", (1.9, 0.25, 1.5), (-3.5, side * 3.7, 2.35), mouth, upper, bevel=0.03)
            box("Eye", (1.5, 0.35, 1.1), (-3.5, side * 3.8, 2.3), eye, upper, bevel=0.03)
        # throat glow so the open mouth reads as a red cave
        gl = bpy.data.lights.new("Throat", "POINT")
        gl.energy = 2500
        gl.color = (1.0, 0.15, 0.1)
        go = bpy.data.objects.new("Throat", gl)
        scene.collection.objects.link(go)
        go.parent = root
        go.location = (5.5, 0, 0)
        # scars across the snout and flank
        for (x, z, ry) in ((-5.5, 3.45, 30), (-2.0, 3.45, -25)):
            box("Scar", (2.6, 0.35, 0.15), (x, 0.8, z), scar, upper, (0, 0, ry), bevel=0)
        for side in (-1, 1):
            for (x, z, rx) in ((14, 2.0, 35), (16, 1.0, 35), (22, 2.4, -30)):
                box("Scar", (3.0, 0.15, 0.32), (x, side * 4.58, z), scar, root, (rx, 0, 0), bevel=0)
    box("Jaw", (7.6, 6.6, 2.0), (-3.8, 0, -1.0), belly, lower)
    box("JawTop", (7.2, 6.0, 0.4), (-3.6, 0, 0.1), mouth, lower)
    # gullet behind the jaws
    box("Gullet", (3.0, 6.2, 4.4), (8.2, 0, -0.1), mouth, root)
    # teeth: upper row along the snout's underside, lower row along the jaw rim
    if mega:  # two rows of big jagged teeth, uneven lengths, the front ones longest
        for i in range(6):
            x = -7.4 + i * 1.25
            ln = 2.4 - i * 0.12 + (0.35 if i % 2 else 0)
            for side in (-1, 1):
                box("ToothU", (0.85, 0.85, ln), (x, side * 3.2, -ln * 0.5), tooth, upper, (0, 0, 45), bevel=0.04)
                box("ToothL", (0.8, 0.8, ln * 0.85), (x + 0.4, side * 2.8, 0.2 + ln * 0.42), tooth, lower, (0, 0, 45), bevel=0.04)
            fl = 2.6 if i in (1, 5) else 2.0
            box("ToothFront", (0.85, 0.85, fl), (-8.1, (i - 3) * 0.75, -fl * 0.5), tooth, upper, (0, 0, 45), bevel=0.04)
            box("ToothFrontL", (0.75, 0.75, fl * 0.8), (-7.0, (i - 3) * 0.7, 0.2 + fl * 0.4), tooth, lower, (0, 0, 45), bevel=0.04)
    else:
        for i in range(7):
            x = -7.4 + i * 1.05
            for side in (-1, 1):
                box("ToothU", (0.65, 0.65, 1.5), (x, side * 3.2, -0.75), tooth, upper, (0, 0, 45), bevel=0.04)
                box("ToothL", (0.6, 0.6, 1.3), (x + 0.4, side * 2.8, 0.85), tooth, lower, (0, 0, 45), bevel=0.04)
            box("ToothFront", (0.65, 0.65, 1.5), (-8.1, (i - 3) * 0.75, -0.75), tooth, upper, (0, 0, 45), bevel=0.04)
        for side in (-1, 1):
            box("Eye", (1.1, 0.3, 0.9), (-3.6, side * 3.72, 2.3), eye, upper, bevel=0.03)
    # body: tapering blocks
    for (x, ln, wd, ht, m) in ((12.5, 7, 9.0, 8.4, top), (19, 7, 8.6, 7.8, top2), (25.5, 7, 7.2, 6.4, top), (31.5, 6, 5.4, 4.8, top2), (36.5, 5, 3.6, 3.2, top)):
        box("Body", (ln, wd, ht * 0.62), (x, 0, ht * 0.19), m, root)
        box("Belly", (ln - 0.2, wd - 0.3, ht * 0.4), (x, 0, -ht * 0.3), belly, root)
    for i in range(4):
        for side in (-1, 1):
            box("Gill", (0.3, 0.2, 3.0), (10.0 + i * 0.9, side * 4.52, 0.6), gill, root, bevel=0)
    # fins
    if mega:  # taller, notched dorsal
        box("Dorsal", (7.0, 1.3, 11.0), (19, 0, 8.6), top, root, (0, 34, 0))
        box("DorsalNotch", (2.0, 1.5, 2.0), (22.6, 0, 13.4), top2, root, (0, 34, 0))
    else:
        box("Dorsal", (6.5, 1.2, 8.5), (19, 0, 7.6), top, root, (0, 32, 0))
    for side in (-1, 1):
        box("Pectoral", (5.0, 7.0, 0.8), (16, side * 7.4, -2.6), top2, root, (side * -24, 18, side * -18))
    box("TailUp", (3.0, 1.1, 10.0), (41.5, 0, 4.4), top, root, (0, 38, 0))
    box("TailDown", (2.6, 1.0, 6.5), (40.8, 0, -3.0), top, root, (0, -40, 0))
    box("TailBase", (3.0, 2.4, 2.4), (39.5, 0, 0.4), top2, root)
    root.location = Vector(loc)
    root.rotation_euler = Euler((0, math.radians(pitch), math.radians(heading)), "YXZ")
    root.scale = (scale, scale, scale)
    return root

# ---------------------------------------------------------------------------
# Bubbles
# ---------------------------------------------------------------------------
bub = mat("Bubble", rgb(220, 250, 255), 0.05, emit=rgb(200, 245, 255), strength=1.2)
bp = bub.node_tree.nodes["Principled BSDF"]
try:
    bp.inputs["Transmission Weight"].default_value = 0.85
except KeyError:
    pass
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=8)
bubble_src = bpy.context.active_object
bubble_src.data.materials.append(bub)
bpy.ops.object.shade_smooth()

def bubbles(start, direction, count, spread, size):
    d = Vector(direction)
    for i in range(count):
        t = random.random()
        p = Vector(start) + d * t + Vector((random.gauss(0, spread), random.gauss(0, spread), random.gauss(0, spread) + t * 2))
        b = bubble_src.copy()
        scene.collection.objects.link(b)
        b.location = p
        r = size * (0.35 + random.random() * 0.8)
        b.scale = (r, r, r)

# ---------------------------------------------------------------------------
# Shot
# ---------------------------------------------------------------------------
def envv(name, default):
    return tuple(float(v) for v in os.environ.get(name, default).split(","))

SHOT = os.environ.get("THUMB_SHOT", "mega")
if SHOT == "greatwhite":  # Thumbnail_5_GreatWhite: the Great White guardian lunges, jaws wide, at the avatar
    SW = swimmer(envv("THUMB_SW_LOC", "-9,0,6"), *envv("THUMB_SW_ROT", "52,-30"), 2.0)
    SH = shark(envv("THUMB_SHARK_LOC", "3,-4,-6"), float(os.environ.get("THUMB_SHARK_HEAD", "40")), -14,
               float(os.environ.get("THUMB_SHARK_SCALE", "1.9")))
else:
    SW = swimmer((-4.5, -10, -1.0), 52, -38, 2.0)
# THUMB_SHARK=classic renders the first (smaller) shark; the default is the Megalodon
if SHOT == "greatwhite":
    pass
elif os.environ.get("THUMB_SHARK") == "classic":
    SH = shark((3, 4, -2.5), 48, -10, 1.55)
else:
    SH = shark(tuple(float(v) for v in os.environ.get("THUMB_SHARK_LOC", "6,10,1").split(",")),
               float(os.environ.get("THUMB_SHARK_HEAD", "48")), -10, float(os.environ.get("THUMB_SHARK_SCALE", "2.2")), mega=True)
bubbles((-5, -3, 1), (6, 8, -3), 34, 0.9, 0.3)      # trail behind the swimmer's kicks
bubbles((0, 0, -1), (-3, -3, 8), 20, 1.8, 0.4)       # churn from the shark's mouth
bubbles((-20, -10, -14), (6, 4, 40), 26, 6.0, 0.28)    # loose bubbles rising
bpy.data.objects.remove(bubble_src, do_unlink=True)

# reef below for depth
reefs = [("ReefKelpTall", [((-26, -4, -26), 0, 3.2), ((-34, 6, -26), 40, 3.6), ((30, 2, -26), 10, 3.4), ((42, 20, -26), 70, 3.8), ((-16, 18, -26), 20, 3.0)]),
         ("ReefBranchCoral", [((-22, 4, -26), 15, 3.2), ((22, 10, -26), -40, 3.4)]),
         ("ReefFanCoral", [((-10, 12, -26), 30, 3.6), ((34, -2, -26), -20, 3.2)]),
         ("ReefBrainCoral", [((4, 8, -26), 0, 3.4), ((-30, 16, -26), 0, 3.0)]),
         ("ReefRockSpire", [((48, 40, -26), 0, 3.6), ((-46, 30, -26), 30, 3.4)])]
if os.environ.get("THUMB_REEF"):  # off: out of frame when the camera looks up
    for name, copies in reefs:
        roots = append_roots("ReefKit.blend", [name])
        if roots:
            instance(next(iter(roots.values())), copies)

# light from above (cool) and a soft teal fill from below
s = bpy.data.lights.new("Sun", "SUN")
s.energy = 4.5
s.color = (0.82, 0.97, 1.0)
s.angle = math.radians(4)
so = bpy.data.objects.new("Sun", s)
scene.collection.objects.link(so)
so.rotation_euler = Euler((math.radians(18), math.radians(-12), 0))
f = bpy.data.lights.new("Fill", "AREA")
f.energy = 6000
f.size = 60
f.color = (0.4, 0.85, 0.95)
fo = bpy.data.objects.new("Fill", f)
scene.collection.objects.link(fo)
fo.location = (0, -30, -24)
fo.rotation_euler = (Vector((4, 8, 0)) - fo.location).to_track_quat("-Z", "Y").to_euler()

k = bpy.data.lights.new("Key", "AREA")
k.energy = 22000
k.size = 20
k.color = (1.0, 0.95, 0.85)
ko = bpy.data.objects.new("Key", k)
scene.collection.objects.link(ko)
ko.location = (-20, -34, 10)
ko.rotation_euler = (Vector((0, 2, 0)) - ko.location).to_track_quat("-Z", "Y").to_euler()
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 24
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = Vector((-2, -38, -5))
cam.rotation_euler = (Vector((3, 6, 9.5)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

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
ee = scene.eevee
for attr, val in (("taa_render_samples", 64), ("use_shadows", True), ("use_raytracing", True),
                  ("volumetric_tile_size", "4"), ("volumetric_samples", 64), ("use_volumetric_shadows", True),
                  ("volumetric_end", 220.0)):
    try:
        setattr(ee, attr, val)
    except (AttributeError, TypeError):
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
