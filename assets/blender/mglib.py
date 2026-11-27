"""Mini-game toolkit for Blender (run headless: blender -b -P make_minigame_props.py).

Two kinds of things are authored here and exported straight into the game as Luau tables:

PROPS (make_minigame_props.py -> src/shared/BlenderProps.luau)
  * Voxel models built from boxes / balls / cylinders, 1 Blender unit = 1 stud, Z up, the prop's
    front faces -Y (what you see in Blender's Front view is what players see in Roblox).
  * Every prop is an empty named PROP_<Name> holding "group" empties; every voxel belongs to a
    group. Groups are what animate (location / rotation / scale keys, Bezier by default).
  * All clips of a prop sit one after another on the timeline. The root empty's "clips" property
    (JSON) and timeline markers "<Prop>:<Clip>" say where each starts and ends. Frame 0 is the
    rest pose. Edit a clip in Blender, then run export_minigame.py to re-export.

EMOTES (make_minigame_anims.py -> src/shared/BlenderAnims.luau)
  * A standard R15 block rig (proportions from ElementalCombatLibrary's rig.py), one bone per
    body part, posed with rotations about Roblox axes and exported as Motor6D Transforms.

Roblox axes (x right, y up, faces -z) <-> Blender (x right on screen, faces -y, z up):
  Roblox (x, y, z) = (-bx, bz, by); rotations are conjugated with the same matrix.
"""
import bpy
import bmesh
import json
import math
import os
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.abspath(os.path.join(HERE, "..", ".."))
FPS = 30

# v_blender = C @ v_roblox  (C is its own inverse)
C = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))
C_INV = C.inverted()


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start = 0
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    _mats.clear()
    _meshes.clear()


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------
_mats = {}
ROBLOX_MATS = {"plastic": "SmoothPlastic", "neon": "Neon", "glass": "Glass", "metal": "Metal", "wood": "WoodPlanks", "ice": "Ice", "foil": "Foil", "sand": "Sand", "slate": "Slate", "grass": "Grass", "field": "ForceField"}


def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mat(rgb, kind="plastic", alpha=1.0):
    key = (tuple(rgb), kind, alpha)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(f"{kind}_{rgb[0]}_{rgb[1]}_{rgb[2]}")
    m.use_nodes = True
    lin = tuple(_lin(c) for c in rgb) + (alpha,)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = lin
        bsdf.inputs["Roughness"].default_value = 0.25 if kind in ("glass", "ice", "metal", "foil") else 0.6
        if kind == "metal":
            bsdf.inputs["Metallic"].default_value = 0.8
        if kind == "neon":
            bsdf.inputs["Emission Color"].default_value = lin
            bsdf.inputs["Emission Strength"].default_value = 3.0
        if alpha < 1:
            bsdf.inputs["Alpha"].default_value = alpha
    m.diffuse_color = lin
    _mats[key] = m
    return m


# ---------------------------------------------------------------------------
# voxels
# ---------------------------------------------------------------------------
_meshes = {}


def _unit_mesh(shape):
    if shape in _meshes:
        return _meshes[shape]
    bm = bmesh.new()
    if shape == "box":
        bmesh.ops.create_cube(bm, size=1.0)
    elif shape == "ball":
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.5)
    elif shape == "cyl":  # axis along X, like a Roblox cylinder
        bmesh.ops.create_cone(bm, cap_ends=True, segments=18, radius1=0.5, radius2=0.5, depth=1.0)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "Y"))
    me = bpy.data.meshes.new("Unit_" + shape)
    bm.to_mesh(me)
    bm.free()
    if shape != "box":
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(None)
    _meshes[shape] = me
    return me


def empty(name, parent=None, loc=(0, 0, 0), display=0.4):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = display
    bpy.context.scene.collection.objects.link(e)
    if parent is not None:
        e.parent = parent
    e.location = loc
    return e


def vox(group, center, size, rgb, kind="plastic", shape="box", rot=(0, 0, 0), alpha=1.0, name=None):
    """A voxel (box / ball / cyl) in its group's space. center/size in studs, rot in degrees (XYZ)."""
    me = _unit_mesh(shape)
    n = name or f"{group.name}_v{len(group.children)}"
    o = bpy.data.objects.new(n, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = group
    o.location = center
    o.rotation_euler = Euler(tuple(math.radians(a) for a in rot), "XYZ")
    if shape == "ball":
        s = size if isinstance(size, (int, float)) else size[0]
        o.scale = (s, s, s)
    else:
        o.scale = size
    o.material_slots[0].link = "OBJECT"
    o.material_slots[0].material = mat(rgb, kind, alpha)
    o["rgb"] = list(rgb)
    o["mat"] = ROBLOX_MATS.get(kind, "SmoothPlastic")
    o["shape"] = shape
    if alpha < 1:
        o["transparency"] = round(1 - alpha, 3)
    return o


def sprite(group, rows, palette, vox_size, depth, origin=(0, 0, 0), kind_of=None, y=0.0, flat=False):
    """Pixel-art rows (top row first) extruded along Y into voxels; horizontal runs of the same
    colour merge into one box. `palette` maps letters to rgb; '.' is empty. Row 0 is the top.
    origin = where the bottom-left pixel's lower-left corner sits (x, z).
    flat=True lays it on the ground instead (row 0 = front, -Y), `depth` thick, at height origin z."""
    h = len(rows)
    out = []
    if flat:
        for r, row in enumerate(rows):
            yy = origin[1] + r * vox_size + vox_size / 2
            c = 0
            while c < len(row):
                ch = row[c]
                if ch in ". ":
                    c += 1
                    continue
                start = c
                while c < len(row) and row[c] == ch:
                    c += 1
                n = c - start
                kind = (kind_of or {}).get(ch, "plastic")
                out.append(vox(group, (origin[0] + (start + n / 2) * vox_size, yy, origin[2] + depth / 2), (n * vox_size, vox_size, depth), palette[ch], kind))
        return out
    for r, row in enumerate(rows):
        z = origin[2] + (h - 1 - r) * vox_size + vox_size / 2
        c = 0
        while c < len(row):
            ch = row[c]
            if ch == "." or ch == " ":
                c += 1
                continue
            start = c
            while c < len(row) and row[c] == ch:
                c += 1
            n = c - start
            x = origin[0] + (start + n / 2) * vox_size
            kind = (kind_of or {}).get(ch, "plastic")
            out.append(vox(group, (x, origin[1] + y, z), (n * vox_size, depth, vox_size), palette[ch], kind))
    return out


def ring(group, center, radius, thickness, height, rgb, kind="plastic", segments=16, z_rot=0.0):
    """A blocky ring of boxes lying flat (around Z)."""
    objs = []
    seg_len = 2 * math.pi * radius / segments * 1.08
    for i in range(segments):
        a = 2 * math.pi * i / segments + math.radians(z_rot)
        p = (center[0] + math.cos(a) * radius, center[1] + math.sin(a) * radius, center[2])
        objs.append(vox(group, p, (thickness, seg_len, height), rgb, kind, rot=(0, 0, math.degrees(a))))
    return objs


# ---------------------------------------------------------------------------
# clips (props)
# ---------------------------------------------------------------------------
def group(name, parent, loc=(0, 0, 0)):
    """An animatable group (empty). Its rest pose is `loc`, no rotation, scale 1."""
    g = empty(name, parent, loc, display=0.25)
    g["rest_loc"] = list(loc)
    return g


def key(obj, frame, off=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Key a group at `frame`: `off` = offset from its rest position, rot in degrees (XYZ),
    scale a number or (x, y, z). Every channel is keyed, so unlisted channels go back to rest."""
    r = obj.get("rest_loc", [0, 0, 0])
    obj.location = (r[0] + off[0], r[1] + off[1], r[2] + off[2])
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot), "XYZ")
    obj.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("rotation_euler", frame=frame)
    obj.keyframe_insert("scale", frame=frame)


def rest_key(*objs):
    for o in objs:
        key(o, 0)


def _fcurves(obj):
    ad = obj.animation_data
    if ad is None or ad.action is None:
        return []
    act = ad.action
    fcs = getattr(act, "fcurves", None)
    if fcs is not None:
        try:
            return list(fcs)
        except Exception:
            pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for cb in getattr(strip, "channelbags", []):
                out.extend(cb.fcurves)
    return out


def linear(obj, start, end, path="rotation_euler"):
    """Constant-speed interpolation for one channel between two frames (spins)."""
    n = 0
    for fc in _fcurves(obj):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                if start <= kp.co.x <= end:
                    kp.interpolation = "LINEAR"
                    n += 1
    return n


def declare_clips(root, clips):
    """clips = [(name, start, end, loop)]. Stored on the root + as timeline markers."""
    root["clips"] = json.dumps([{"name": n, "start": s, "end": e, "loop": bool(l)} for n, s, e, l in clips])
    pname = root.name[5:]
    for n, s, e, l in clips:
        bpy.context.scene.timeline_markers.new(f"{pname}:{n}", frame=s)


# ---------------------------------------------------------------------------
# export: props
# ---------------------------------------------------------------------------
def _euler_xyz(m):
    """x, y, z of CFrame.Angles(x, y, z) (= Rx @ Ry @ Rz) for a 3x3 rotation."""
    y = math.asin(max(-1.0, min(1.0, m[0][2])))
    x = math.atan2(-m[1][2], m[2][2])
    z = math.atan2(-m[0][1], m[0][0])
    return x, y, z


def _to_rbx(loc, rot3):
    p = C_INV @ Vector(loc)
    r = C_INV @ rot3 @ C
    return (p.x, p.y, p.z), _euler_xyz(r)


def _scale_rbx(s):
    return (s[0], s[2], s[1])


def _f(v, d=3):
    s = f"{v:.{d}f}"
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s


def _groups_of(root):
    out = []

    def walk(o):
        for c in sorted(o.children, key=lambda x: x.name):
            if c.type == "EMPTY":
                out.append(c)
                walk(c)

    walk(root)
    return out


def export_props(path):
    sc = bpy.context.scene
    roots = sorted([o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("PROP_")], key=lambda o: o.name)
    lines = [
        "-- Written by assets/blender/export_minigame.py from assets/blender/MiniGameProps.blend: don't edit by hand.",
        "-- Voxel props built in Blender. Groups = the parts that animate (Rest = their pose relative to the",
        "-- prop's pivot: x, y, z, rx, ry, rz). Parts = { group, sizeX, sizeY, sizeZ, x, y, z, rx, ry, rz, r, g, b,",
        "-- material, shape, transparency } relative to their group. Clips: per group, every frame's",
        "-- x, y, z, rx, ry, rz (+ sx, sy, sz when the clip scales that group). shared/PropKit.luau reads this.",
        "return {",
    ]
    for root in roots:
        name = root.name[5:]
        sc.frame_set(0)
        groups = _groups_of(root)
        gindex = {g.name: i + 1 for i, g in enumerate(groups)}
        rinv = root.matrix_world.inverted()
        lines.append(f"\t{name} = {{")
        lines.append("\t\tGroups = {")
        rest = {}
        for g in groups:
            m = rinv @ g.matrix_world
            loc, q, s = m.decompose()
            rest[g.name] = m
            (px, py, pz), (rx, ry, rz) = _to_rbx(loc, q.to_matrix())
            short = g.name.split("__", 1)[-1]
            lines.append(f'\t\t\t{{ Name = "{short}", Rest = {{ {_f(px)}, {_f(py)}, {_f(pz)}, {_f(rx, 4)}, {_f(ry, 4)}, {_f(rz, 4)} }} }},')
        lines.append("\t\t},")
        lines.append("\t\tParts = {")
        lo = Vector((1e9, 1e9, 1e9))
        hi = Vector((-1e9, -1e9, -1e9))
        for g in groups:
            ginv = g.matrix_world.inverted()
            for o in sorted(g.children, key=lambda x: x.name):
                if o.type != "MESH":
                    continue
                m = ginv @ o.matrix_world
                loc, q, s = m.decompose()
                (px, py, pz), (rx, ry, rz) = _to_rbx(loc, q.to_matrix())
                sx, sy, sz = _scale_rbx(s)
                rgb = o.get("rgb", [200, 200, 200])
                shape = o.get("shape", "box")
                shp = {"box": "Block", "ball": "Ball", "cyl": "Cylinder"}[shape]
                tr = o.get("transparency", 0)
                lines.append(
                    f'\t\t\t{{ {gindex[g.name]}, {_f(sx)}, {_f(sy)}, {_f(sz)}, {_f(px)}, {_f(py)}, {_f(pz)}, {_f(rx, 4)}, {_f(ry, 4)}, {_f(rz, 4)}, {int(rgb[0])}, {int(rgb[1])}, {int(rgb[2])}, "{o.get("mat", "SmoothPlastic")}", "{shp}", {_f(tr, 2)} }},'
                )
                for corner in o.bound_box:
                    w = rinv @ o.matrix_world @ Vector(corner)
                    lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
                    hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
        lines.append("\t\t},")
        size = hi - lo
        lines.append(f"\t\tSize = {{ {_f(size.x, 2)}, {_f(size.z, 2)}, {_f(size.y, 2)} }},")
        lines.append(f"\t\tBottom = {_f(lo.z, 2)},")
        clips = json.loads(root.get("clips", "[]"))
        lines.append("\t\tClips = {")
        for clip in clips:
            start, end = clip["start"], clip["end"]
            frames = end - start + (0 if clip["loop"] else 1)
            per = {g.name: [] for g in groups}
            scaled = {g.name: False for g in groups}
            moved = {g.name: False for g in groups}
            for f in range(start, start + frames):
                sc.frame_set(f)
                for g in groups:
                    m = rinv @ g.matrix_world
                    loc, q, s = m.decompose()
                    (px, py, pz), (rx, ry, rz) = _to_rbx(loc, q.to_matrix())
                    sx, sy, sz = _scale_rbx(s)
                    per[g.name].append((px, py, pz, rx, ry, rz, sx, sy, sz))
                    if abs(sx - 1) > 1e-3 or abs(sy - 1) > 1e-3 or abs(sz - 1) > 1e-3:
                        scaled[g.name] = True
                    if (m.to_translation() - rest[g.name].to_translation()).length > 1e-4 or (m.to_quaternion().rotation_difference(rest[g.name].to_quaternion()).angle > 1e-4):
                        moved[g.name] = True
            lines.append(f'\t\t\t{clip["name"]} = {{ Frames = {frames}, Fps = {FPS}, Loop = {"true" if clip["loop"] else "false"}, Groups = {{')
            for g in groups:
                if not (moved[g.name] or scaled[g.name]):
                    continue
                short = g.name.split("__", 1)[-1]
                vals = []
                for v in per[g.name]:
                    vals += [_f(v[0]), _f(v[1]), _f(v[2]), _f(v[3], 4), _f(v[4], 4), _f(v[5], 4)]
                    if scaled[g.name]:
                        vals += [_f(v[6]), _f(v[7]), _f(v[8])]
                lines.append(f'\t\t\t\t{short} = {{ Scaled = {"true" if scaled[g.name] else "false"}, ' + ", ".join(vals) + " },")
            lines.append("\t\t\t} },")
        lines.append("\t\t},")
        lines.append("\t},")
        sc.frame_set(0)
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("WROTE", path, len(roots), "props")


# ---------------------------------------------------------------------------
# R15 rig + emotes
# ---------------------------------------------------------------------------
# part, parent, Motor6D name (ElementalCombatLibrary/Tools/anim/rig.py)
R15 = [
    ("HumanoidRootPart", None, None),
    ("LowerTorso", "HumanoidRootPart", "Root"),
    ("UpperTorso", "LowerTorso", "Waist"),
    ("Head", "UpperTorso", "Neck"),
    ("RightUpperArm", "UpperTorso", "RightShoulder"),
    ("RightLowerArm", "RightUpperArm", "RightElbow"),
    ("RightHand", "RightLowerArm", "RightWrist"),
    ("LeftUpperArm", "UpperTorso", "LeftShoulder"),
    ("LeftLowerArm", "LeftUpperArm", "LeftElbow"),
    ("LeftHand", "LeftLowerArm", "LeftWrist"),
    ("RightUpperLeg", "LowerTorso", "RightHip"),
    ("RightLowerLeg", "RightUpperLeg", "RightKnee"),
    ("RightFoot", "RightLowerLeg", "RightAnkle"),
    ("LeftUpperLeg", "LowerTorso", "LeftHip"),
    ("LeftLowerLeg", "LeftUpperLeg", "LeftKnee"),
    ("LeftFoot", "LeftLowerLeg", "LeftAnkle"),
]
R15_PARTS = {
    "HumanoidRootPart": ((2, 2, 1), (0, 3, 0)),
    "LowerTorso": ((2, 0.4, 1), (0, 2.2, 0)),
    "UpperTorso": ((2, 1.6, 1), (0, 3.2, 0)),
    "Head": ((1.2, 1.2, 1.2), (0, 4.6, 0)),
    "RightUpperArm": ((1, 1.17, 1), (1.5, 3.37, 0)),
    "RightLowerArm": ((1, 1.05, 1), (1.5, 2.78, 0)),
    "RightHand": ((1, 0.3, 1), (1.5, 2.15, 0)),
    "LeftUpperArm": ((1, 1.17, 1), (-1.5, 3.37, 0)),
    "LeftLowerArm": ((1, 1.05, 1), (-1.5, 2.78, 0)),
    "LeftHand": ((1, 0.3, 1), (-1.5, 2.15, 0)),
    "RightUpperLeg": ((1, 1.22, 1), (0.5, 1.58, 0)),
    "RightLowerLeg": ((1, 1.19, 1), (0.5, 0.87, 0)),
    "RightFoot": ((1, 0.3, 1), (0.5, 0.2, 0)),
    "LeftUpperLeg": ((1, 1.22, 1), (-0.5, 1.58, 0)),
    "LeftLowerLeg": ((1, 1.19, 1), (-0.5, 0.87, 0)),
    "LeftFoot": ((1, 0.3, 1), (-0.5, 0.2, 0)),
}
R15_JOINT_AT = {
    "HumanoidRootPart": (0, 3, 0),
    "LowerTorso": (0, 2.0, 0),
    "UpperTorso": (0, 2.4, 0),
    "Head": (0, 4.0, 0),
    "RightUpperArm": (1.5, 3.76, 0),
    "RightLowerArm": (1.5, 3.04, 0),
    "RightHand": (1.5, 2.28, 0),
    "LeftUpperArm": (-1.5, 3.76, 0),
    "LeftLowerArm": (-1.5, 3.04, 0),
    "LeftHand": (-1.5, 2.28, 0),
    "RightUpperLeg": (0.5, 2.0, 0),
    "RightLowerLeg": (0.5, 1.17, 0),
    "RightFoot": (0.5, 0.33, 0),
    "LeftUpperLeg": (-0.5, 2.0, 0),
    "LeftLowerLeg": (-0.5, 1.17, 0),
    "LeftFoot": (-0.5, 0.33, 0),
}
MOTOR_OF = {p: m for p, _, m in R15 if m}
PART_OF = {m: p for p, _, m in R15 if m}


def rbx_to_bl(v):
    return C @ Vector(v)


def build_r15(name="R15", colors=None):
    """Armature with one bone per R15 part + block meshes bone-parented for previews."""
    colors = colors or {}
    arm_data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    for part, parent, _ in R15:
        b = eb.new(part)
        h = rbx_to_bl(R15_JOINT_AT[part])
        b.head = h
        b.tail = h + Vector((0, 0, 0.3))
        b.roll = 0
        if parent:
            b.parent = eb[parent]
            b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    skin = colors.get("skin", (255, 205, 150))
    shirt = colors.get("shirt", (40, 150, 230))
    pants = colors.get("pants", (40, 50, 90))
    tint = {
        "Head": skin, "UpperTorso": shirt, "LowerTorso": pants,
        "RightUpperArm": shirt, "LeftUpperArm": shirt, "RightLowerArm": skin, "LeftLowerArm": skin, "RightHand": skin, "LeftHand": skin,
        "RightUpperLeg": pants, "LeftUpperLeg": pants, "RightLowerLeg": pants, "LeftLowerLeg": pants, "RightFoot": (30, 30, 35), "LeftFoot": (30, 30, 35),
    }
    me = _unit_mesh("box")
    bpy.context.view_layer.update()
    for part, (size, center) in R15_PARTS.items():
        if part == "HumanoidRootPart":
            continue
        o = bpy.data.objects.new("Mesh_" + part, me)
        bpy.context.scene.collection.objects.link(o)
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = mat(tint[part])
        o.parent = arm
        o.parent_type = "BONE"
        o.parent_bone = part
        bone = arm_data.bones[part]
        # bone-parented objects sit at the bone's tail by default: place in world, then fix up
        world = Matrix.Translation(rbx_to_bl(center)) @ Matrix.Diagonal((size[0], size[2], size[1], 1))
        o.matrix_parent_inverse = (arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
        o.matrix_world = world
    # a face so the front is obvious in previews
    face = bpy.data.objects.new("Mesh_Face", me)
    bpy.context.scene.collection.objects.link(face)
    face.material_slots[0].link = "OBJECT"
    face.material_slots[0].material = mat((30, 30, 40))
    face.parent = arm
    face.parent_type = "BONE"
    face.parent_bone = "Head"
    bone = arm_data.bones["Head"]
    face.matrix_parent_inverse = (arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
    face.matrix_world = Matrix.Translation(rbx_to_bl((0, 4.75, -0.61))) @ Matrix.Diagonal((0.6, 0.04, 0.12, 1))
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm


def _rbx_rot(rx, ry, rz):
    """Roblox CFrame.Angles(rx, ry, rz) in degrees -> 3x3 (Rx @ Ry @ Rz)."""
    return Matrix.Rotation(math.radians(rx), 3, "X") @ Matrix.Rotation(math.radians(ry), 3, "Y") @ Matrix.Rotation(math.radians(rz), 3, "Z")


_last_q = {}


def pose(arm, frame, p):
    """p = { MotorName: (rx, ry, rz) degrees about Roblox axes in the parent part's space,
    "RootPos": (x, y, z) studs }. Joints not listed go back to rest. Keys every bone."""
    for pb in arm.pose.bones:
        if pb.name == "HumanoidRootPart":
            continue
        motor = MOTOR_OF[pb.name]
        rx, ry, rz = p.get(motor, (0, 0, 0))
        r_bl = C @ _rbx_rot(rx, ry, rz) @ C_INV
        B = pb.bone.matrix_local.to_3x3()
        q = (B.inverted() @ r_bl @ B).to_quaternion()
        prev = _last_q.get((arm.name, pb.name))
        if prev is not None and prev.dot(q) < 0:
            q = -q
        _last_q[(arm.name, pb.name)] = q.copy()
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        if motor == "Root":
            off = rbx_to_bl(p.get("RootPos", (0, 0, 0)))
            pb.location = B.inverted() @ off
            pb.keyframe_insert("location", frame=frame)


def export_anims(arm, clips, path):
    sc = bpy.context.scene
    lines = [
        "-- Written by assets/blender/export_minigame.py from assets/blender/MiniGameAnims.blend: don't edit by hand.",
        "-- Character emotes made on an R15 block rig in Blender. Joints = Motor6D names; each frame is the",
        "-- joint's rotation in its parent part's space (CFrame.Angles x, y, z, Roblox axes), Root adds",
        "-- x, y, z first. client/CharAnims.luau plays them on R15 and R6 characters.",
        "return {",
    ]
    for clip in clips:
        name, start, end, loop = clip["name"], clip["start"], clip["end"], clip["loop"]
        upper = clip.get("upper", False)
        frames = end - start + (0 if loop else 1)
        data = {m: [] for m in PART_OF}
        for f in range(start, start + frames):
            sc.frame_set(f)
            turn = {}
            for pb in arm.pose.bones:
                turn[pb.name] = pb.matrix.to_3x3().normalized() @ pb.bone.matrix_local.to_3x3().normalized().inverted()
            for pb in arm.pose.bones:
                if pb.name == "HumanoidRootPart":
                    continue
                parent = pb.parent.name
                rel = turn[parent].inverted() @ turn[pb.name]
                rx, ry, rz = _euler_xyz(C_INV @ rel @ C)
                motor = MOTOR_OF[pb.name]
                if motor == "Root":
                    d = C_INV @ (pb.head - pb.bone.head_local)
                    data[motor] += [d.x, d.y, d.z, rx, ry, rz]
                else:
                    data[motor] += [rx, ry, rz]
        lines.append(f'\t{name} = {{ Frames = {frames}, Fps = {FPS}, Loop = {"true" if loop else "false"}, Upper = {"true" if upper else "false"}, Joints = {{')
        for motor in PART_OF:
            vals = data[motor]
            if upper and motor in ("Root", "RightHip", "LeftHip", "RightKnee", "LeftKnee", "RightAnkle", "LeftAnkle"):
                continue
            if not any(abs(v) > 1e-4 for v in vals) and motor != "Root":
                continue
            lines.append(f"\t\t{motor} = {{ " + ", ".join(_f(v, 4) for v in vals) + " },")
        lines.append("\t} },")
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("WROTE", path, len(clips), "emotes")


# ---------------------------------------------------------------------------
# previews
# ---------------------------------------------------------------------------
def setup_render(res=(1280, 720)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    sh.show_object_outline = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.color = (0.32, 0.55, 0.82)
    cam = bpy.data.objects.get("PreviewCam")
    if cam is None:
        cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def aim(cam, target, eye, lens=50, ortho=None):
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens


def render(path, frame=0):
    sc = bpy.context.scene
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
