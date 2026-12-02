# Giant Sea Turtle as a blocky box-mob (art pass proof, plan "Blender art pass" step 1).
# Our own design in a chunky box + pixel-art style. One headless run builds:
#   - the model: 9 boxes, each its own object with its origin at its joint (Body is the root,
#     everything else hangs off it), front = -Z in Roblox (+Y in Blender), 1 unit = 1 stud,
#     model pivot = (0, 0, 0) = under the belly
#   - pixel-art textures per box (generated at ~3 px per stud, then upscaled with nearest
#     neighbour to >= 512 px so Roblox doesn't blur them), for the Sea Turtle and the Astro Turtle
#   - animations keyed in Blender on one timeline (Swim, Chase, Idle, Sleep loops; Attack, Wake
#     once), sampled back out of Blender into src/shared/TurtleClips.luau
#   - assets/models/SeaTurtle.glb + AstroTurtle.glb (same boxes, different textures)
#   - previews: assets/previews/Turtle_BeforeAfter.png and Turtle_Poses.png
#
#   blender --background --factory-startup --python make_turtle.py -- "<assets folder>"
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TEX_DIR = os.path.join(ROOT, "models", "turtle_textures")
FPS = 30
PX_PER_STUD = 3
TAU = math.pi * 2

M = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox -> Blender rotation
MI = M.inverted()


def R2B(x, y, z):
    return M @ Vector((x, y, z))


def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------------------------------------------------------------------------------------------
# Palettes (Mobs.luau colours: c1 shell, c2 skin/light, c3 rim)
# ---------------------------------------------------------------------------------------------
PALETTES = {
    "SeaTurtle": {"c1": (70, 120, 60), "c2": (160, 180, 110), "c3": (90, 70, 40), "belly": (225, 210, 150), "eye": (255, 255, 255), "pupil": (20, 20, 25)},
    "AstroTurtle": {"c1": (90, 60, 160), "c2": (200, 180, 255), "c3": (255, 220, 120), "belly": (235, 225, 255), "eye": (255, 250, 200), "pupil": (40, 10, 70)},
}

# ---------------------------------------------------------------------------------------------
# Rig: box name -> size (x, y, z), joint (Roblox model space), parent, box offset from joint
# (where the box centre sits relative to its joint at rest)
# ---------------------------------------------------------------------------------------------
RIG = [
    # name        size              joint             parent    centre offset
    ("Body",     (8.0, 2.0, 9.6),  (0, 1.6, 0),      None,     (0, 0, 0)),
    ("ShellTop", (6.4, 1.4, 7.6),  (0, 2.6, 0.3),    "Body",   (0, 0.7, 0)),
    ("ShellCap", (3.6, 0.6, 4.0),  (0, 4.0, 0.4),    "Body",   (0, 0.3, 0)),
    ("Head",     (2.4, 2.0, 2.8),  (0, 1.9, -4.8),   "Body",   (0, 0.1, -1.3)),
    ("FlipperFL", (4.6, 0.45, 2.0), (-3.9, 1.3, -2.6), "Body",  (-2.2, 0, 0.35)),
    ("FlipperFR", (4.6, 0.45, 2.0), (3.9, 1.3, -2.6),  "Body",  (2.2, 0, 0.35)),
    ("FlipperBL", (2.6, 0.4, 1.6), (-3.7, 1.0, 3.6),  "Body",   (-1.1, 0, 0.6)),
    ("FlipperBR", (2.6, 0.4, 1.6), (3.7, 1.0, 3.6),   "Body",   (1.1, 0, 0.6)),
    ("Tail",     (0.9, 0.6, 1.6),  (0, 1.2, 4.8),    "Body",   (0, 0, 0.7)),
]
RIGD = {r[0]: r for r in RIG}

# ---------------------------------------------------------------------------------------------
# Pixel art: each face painted as a grid; (i, j) = column from the viewer's left, row from the top
# ---------------------------------------------------------------------------------------------
FACES = ("top", "bottom", "front", "back", "left", "right")


def face_dims(size, face):
    w, h, d = (max(2, round(s * PX_PER_STUD)) for s in size)
    return {"top": (w, d), "bottom": (w, d), "front": (w, h), "back": (w, h), "left": (d, h), "right": (d, h)}[face]


def mul(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def mix(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))


def paint(box, face, w, h, P, rnd):
    c1, c2, c3 = P["c1"], P["c2"], P["c3"]
    px = [[None] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def fill(c):
        for j in range(h):
            for i in range(w):
                px[j][i] = c

    if box in ("ShellTop", "ShellCap"):
        if face in ("top",):
            fill(c1)
            # scutes: big plates with light centres and dark seams
            sx, sy = (5, 5) if box == "ShellTop" else (4, 4)
            for j in range(h):
                for i in range(w):
                    ii, jj = (i + (j // sy % 2) * (sx // 2)), j
                    if ii % sx == 0 or jj % sy == 0:
                        px[j][i] = mul(c1, 0.55)
                    elif (ii % sx in (2, 3)) and (jj % sy in (2,)):
                        px[j][i] = mix(c1, c2, 0.45)
        else:
            fill(c1)
            for i in range(w):
                put(i, h - 1, mul(c1, 0.55))
                if i % 5 == 0:
                    for j in range(h):
                        put(i, j, mul(c1, 0.6))
            for i in range(w):
                put(i, 0, mix(c1, c2, 0.25))
    elif box == "Body":
        if face == "bottom":
            fill(P["belly"])
            for j in range(h):
                for i in range(w):
                    if i % 6 == 0 or j % 6 == 0:
                        px[j][i] = mul(P["belly"], 0.8)
        elif face == "top":
            fill(c1)
            for j in range(h):
                for i in range(w):
                    if i in (0, w - 1) or j in (0, h - 1):
                        px[j][i] = c3
        else:
            fill(c3)
            for i in range(w):
                put(i, 0, mix(c3, c1, 0.5))
                put(i, h - 1, mul(c3, 0.6))
                if i % 4 == 0:
                    put(i, h // 2, mul(c3, 0.7))
    elif box == "Head":
        fill(c2)
        for j in range(h):  # skin spots
            for i in range(w):
                if rnd.random() < 0.12:
                    px[j][i] = mul(c1, 0.95)
        if face == "front":
            mouth = h - 2
            for i in range(1, w - 1):
                put(i, mouth, mul(c1, 0.45))
            put(w // 2 - 1, 1, mul(c1, 0.4))
            put(w // 2 + 1, 1, mul(c1, 0.4))
            for i in range(1, w - 1):  # beak
                put(i, h - 1, mix(c2, c3, 0.5))
        elif face in ("left", "right"):
            # eye near the front: on the right (+X) face the front (-Z) is on the viewer's right,
            # on the left (-X) face it is on the viewer's left
            front_right = face == "right"
            ex = w - 3 if front_right else 1
            for (di, dj) in ((0, 0), (1, 0), (0, 1), (1, 1)):
                put(ex + di, 1 + dj, P["eye"])
            pupil = ex + 1 if front_right else ex
            put(pupil, 1, P["pupil"])
            put(pupil, 2, P["pupil"])
            for i in range(w):  # mouth line running back from the front
                if (front_right and i > w - 4) or (not front_right and i < 3):
                    put(i, h - 2, mul(c1, 0.45))
        elif face == "bottom":
            fill(P["belly"])
    elif box.startswith("Flipper"):
        fill(c2)
        for j in range(h):
            for i in range(w):
                if rnd.random() < 0.18:
                    px[j][i] = mul(c1, 0.9)
        if face in ("top", "bottom"):
            for i in range(w):
                put(i, h - 1, mul(c1, 0.6))  # trailing edge
            if face == "bottom":
                for j in range(h):
                    for i in range(w):
                        if px[j][i] == c2:
                            px[j][i] = mix(c2, P["belly"], 0.5)
    else:  # tail
        fill(c2)
        for i in range(w):
            put(i, h - 1, mul(c1, 0.7))
    # tiny per-pixel brightness noise, then the face shading baked in
    shade = {"top": 1.08, "bottom": 0.78, "front": 0.95, "back": 0.9, "left": 0.88, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            px[j][i] = mul(px[j][i], shade * rnd.uniform(0.94, 1.06))
    return px


def build_texture(box, size, P, variant):
    """Shelf-packs the 6 faces into one image, paints them, upscales with nearest neighbour."""
    rnd = random.Random(hash((box, variant)) & 0xFFFF)
    dims = {f: face_dims(size, f) for f in FACES}
    # layout: row 0 = top, bottom ; row 1 = front, back, left, right
    W = max(dims["top"][0] + dims["bottom"][0], dims["front"][0] + dims["back"][0] + dims["left"][0] + dims["right"][0])
    H = max(dims["top"][1], dims["bottom"][1]) + max(dims["front"][1], dims["left"][1])
    tiles, x = {}, 0
    for f in ("top", "bottom"):
        tiles[f] = (x, 0)
        x += dims[f][0]
    y1, x = max(dims["top"][1], dims["bottom"][1]), 0
    for f in ("front", "back", "left", "right"):
        tiles[f] = (x, y1)
        x += dims[f][0]
    grid = [[(0, 0, 0)] * W for _ in range(H)]
    for f in FACES:
        w, h = dims[f]
        px = paint(box, f, w, h, P, rnd)
        tx, ty = tiles[f]
        for j in range(h):
            for i in range(w):
                grid[ty + j][tx + i] = px[j][i]
    k = max(1, math.ceil(512 / max(W, H)))
    img = bpy.data.images.new(f"T_{variant}_{box}", W * k, H * k, alpha=False)
    flat = [0.0] * (W * k * H * k * 4)
    for yy in range(H * k):
        row = grid[H - 1 - yy // k]  # Blender images are stored bottom row first
        base = yy * W * k * 4
        for xx in range(W * k):
            c = row[xx // k]
            o = base + xx * 4
            flat[o], flat[o + 1], flat[o + 2], flat[o + 3] = c[0] / 255, c[1] / 255, c[2] / 255, 1.0
    img.pixels = flat
    os.makedirs(TEX_DIR, exist_ok=True)
    img.filepath_raw = os.path.join(TEX_DIR, f"{variant}_{box}.png")
    img.file_format = "PNG"
    img.save()
    uv_rects = {f: ((tiles[f][0]) / W, 1 - (tiles[f][1] + dims[f][1]) / H, (tiles[f][0] + dims[f][0]) / W, 1 - tiles[f][1] / H) for f in FACES}
    return img, uv_rects


def make_material(name, img):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.9
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


# ---------------------------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------------------------
def box_mesh(name, size, offset, uv_rects):
    sx, sy, sz = size
    ox, oy, oz = offset
    x0, x1, y0, y1, z0, z1 = ox - sx / 2, ox + sx / 2, oy - sy / 2, oy + sy / 2, oz - sz / 2, oz + sz / 2
    corners = {  # BL, BR, TR, TL as seen from outside (Roblox coords)
        "front": [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
        "back": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        "right": [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
        "left": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
        "top": [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
        "bottom": [(x1, y0, z1), (x0, y0, z1), (x0, y0, z0), (x1, y0, z0)],
    }
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in FACES:
        vs = [bm.verts.new(R2B(*c)) for c in corners[f]]
        face = bm.faces.new(vs)
        u0, v0, u1, v1 = uv_rects[f]
        for loop, (u, v) in zip(face.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            loop[uv].uv = (u, v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def build_variant(variant, P):
    empty = bpy.data.objects.new(variant, None)
    bpy.context.scene.collection.objects.link(empty)
    objs = {}
    for name, size, joint, parent, offset in RIG:
        img, rects = build_texture(name, size, P, variant)
        me = box_mesh(f"{variant}__{name}", size, offset, rects)
        me.materials.append(make_material(f"M_{variant}_{name}", img))
        obj = bpy.data.objects.new(f"{variant}__{name}", me)
        bpy.context.scene.collection.objects.link(obj)
        objs[name] = obj
    for name, size, joint, parent, offset in RIG:
        obj = objs[name]
        if parent:
            obj.parent = objs[parent]
            pj = RIGD[parent][2]
            obj.location = R2B(joint[0] - pj[0], joint[1] - pj[1], joint[2] - pj[2])
        else:
            obj.parent = empty
            obj.location = R2B(*joint)
        obj.rotation_mode = "QUATERNION"
    return empty, objs


# ---------------------------------------------------------------------------------------------
# Animation: poses written in Roblox terms (CFrame.Angles(x, y, z) at each joint; Root = Body
# moved x, y, z and turned), keyed onto the Blender objects, sampled back out for the clip table.
# ---------------------------------------------------------------------------------------------
def s(t, ph=0.0):
    return math.sin(TAU * t + ph)


def swim_pose(t, amp=1.0, head=0.0):
    a = 0.6 * amp
    pose = {
        "FlipperFL": (0, 0.35 * amp * math.cos(TAU * t), -a * s(t)),
        "FlipperFR": (0, -0.35 * amp * math.cos(TAU * t), a * s(t)),
        "FlipperBL": (0, -0.25 * amp * s(t, 1.2), -0.2 * amp * s(t, 2.0)),
        "FlipperBR": (0, 0.25 * amp * s(t, 1.2), 0.2 * amp * s(t, 2.0)),
        "Head": (head + 0.08 * amp * s(t, 0.6), 0, 0),
        "Tail": (0, 0.25 * s(t), 0),
    }
    root = (0, 0.25 * amp * s(t, -1.2), 0, 0.05 * amp * s(t, -0.4), 0, 0)
    return pose, root


def idle_pose(t):
    pose = {
        "FlipperFL": (0, 0.1 * s(t), -0.15 * s(t, 0.5) - 0.1),
        "FlipperFR": (0, -0.1 * s(t), 0.15 * s(t, 0.5) + 0.1),
        "FlipperBL": (0, -0.08 * s(t, 1), 0),
        "FlipperBR": (0, 0.08 * s(t, 1), 0),
        "Head": (0.06 * s(t, 1.0), 0.3 * s(t), 0),
        "Tail": (0, 0.12 * s(t, 2.0), 0),
    }
    return pose, (0, 0.12 * s(t), 0, 0, 0, 0)


SLEEP = {
    "FlipperFL": (0, 0.9, 0.2), "FlipperFR": (0, -0.9, -0.2),
    "FlipperBL": (0, 0.5, 0.1), "FlipperBR": (0, -0.5, -0.1),
    "Head": (-0.4, 0, 0), "Tail": (0, 0.3, 0),
}


def sleep_pose(t):
    pose = dict(SLEEP)
    pose["Head"] = (-0.4 + 0.03 * s(t), 0, 0)
    return pose, (0, -0.5 + 0.05 * s(t), 0, -0.04, 0, 0)


def lerp_pose(a, b, t):
    out = {}
    for k in set(a) | set(b):
        pa, pb = a.get(k, (0, 0, 0)), b.get(k, (0, 0, 0))
        out[k] = tuple(pa[i] + (pb[i] - pa[i]) * t for i in range(3))
    return out


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def wake_pose(t):  # t = seconds / duration
    sp, sr = sleep_pose(0)
    ip, ir = idle_pose(0)
    k = smooth(t / 0.6)
    pose = lerp_pose(sp, ip, k)
    root = tuple(sr[i] + (ir[i] - sr[i]) * k for i in range(6))
    if t > 0.55:  # shake the head awake
        w = (t - 0.55) / 0.45
        h = pose["Head"]
        pose["Head"] = (h[0], h[1] + 0.35 * math.sin(w * TAU * 2) * (1 - w), h[2])
    return pose, root


def attack_pose(t):  # wind up, lunge + snap at 0.5, recover
    if t < 0.35:
        k = smooth(t / 0.35)
        head = (0.35 * k, 0, 0)
        z = 0.7 * k
        flare = 0.5 * k
    elif t < 0.5:
        k = smooth((t - 0.35) / 0.15)
        head = (0.35 - 0.8 * k, 0, 0)
        z = 0.7 - 2.4 * k
        flare = 0.5
    else:
        k = smooth((t - 0.5) / 0.5)
        head = (-0.45 * (1 - k), 0, 0)
        z = -1.7 * (1 - k)
        flare = 0.5 * (1 - k)
    pose = {
        "FlipperFL": (0, -0.2 * flare, -flare), "FlipperFR": (0, 0.2 * flare, flare),
        "FlipperBL": (0, 0, -0.3 * flare), "FlipperBR": (0, 0, 0.3 * flare),
        "Head": head, "Tail": (0, 0, 0),
    }
    return pose, (0, 0.1 * flare, z, -0.08 * flare, 0, 0)


CLIPS = [  # name, kind, seconds, pose fn (t in 0..1)
    ("Swim", "cycle", 1.6, lambda t: swim_pose(t)),
    ("Chase", "cycle", 0.8, lambda t: swim_pose(t, 1.35, -0.15)),
    ("Idle", "cycle", 3.2, idle_pose),
    ("Sleep", "cycle", 4.0, sleep_pose),
    ("Attack", "once", 1.0, attack_pose),
    ("Wake", "once", 1.4, wake_pose),
]
HIT = {"Attack": 0.5}
BONES = ["Head", "FlipperFL", "FlipperFR", "FlipperBL", "FlipperBR", "Tail"]


def rot_quat(rx, ry, rz):
    """Roblox CFrame.Angles(rx, ry, rz) as a Blender quaternion."""
    R = Euler((rx, ry, rz), "ZYX").to_matrix()  # = Rx @ Ry @ Rz, like CFrame.Angles
    return (M @ R @ MI).to_quaternion()


def key_clips(objs, rest_locs):
    sc = bpy.context.scene
    sc.render.fps = FPS
    frame = 1
    ranges = {}
    for name, kind, secs, fn in CLIPS:
        n = round(secs * FPS)
        count = n if kind == "cycle" else n + 1
        ranges[name] = (frame, count, secs, kind)
        sc.timeline_markers.new(name, frame=frame)
        for f in range(count):
            t = f / n
            pose, root = fn(t)
            for b in BONES:
                o = objs[b]
                o.rotation_quaternion = rot_quat(*pose.get(b, (0, 0, 0)))
                o.keyframe_insert("rotation_quaternion", frame=frame + f)
            body = objs["Body"]
            body.location = rest_locs["Body"] + R2B(root[0], root[1], root[2])
            body.rotation_quaternion = rot_quat(root[3], root[4], root[5])
            body.keyframe_insert("location", frame=frame + f)
            body.keyframe_insert("rotation_quaternion", frame=frame + f)
        frame += count + 4
    sc.frame_start, sc.frame_end = 1, frame
    return ranges


def sample_clips(objs, rest_locs, ranges):
    """Reads the keyed animation back out of Blender, in Roblox terms."""
    sc = bpy.context.scene
    out = {}
    for name, (start, count, secs, kind) in ranges.items():
        bones = {b: [] for b in BONES}
        root = []
        for f in range(count):
            sc.frame_set(start + f)
            for b in BONES:
                Rr = MI @ objs[b].rotation_quaternion.to_matrix() @ M
                e = Rr.to_euler("ZYX")
                bones[b] += [e.x, e.y, e.z]
            body = objs["Body"]
            mv = MI @ (body.location - rest_locs["Body"])
            e = (MI @ body.rotation_quaternion.to_matrix() @ M).to_euler("ZYX")
            root += [mv.x, mv.y, mv.z, e.x, e.y, e.z]
        out[name] = {"kind": kind, "seconds": secs, "frames": count, "root": root, "bones": bones}
    return out


def fmt(vals):
    return "{ " + ", ".join(f"{v:.3f}" for v in vals) + " }"


def write_clips(clips, out_name="TurtleClips", header=None):
    header = header or [
        "-- Written by assets/blender/make_turtle.py from assets/blender/SeaTurtle.blend: don't edit by hand.",
        "-- The Giant Sea Turtle box-mob (also the Astro Turtle: same boxes, other textures).",
    ]
    L = header + [
        "-- Rig: each box's joint at rest (model space: pivot (0, 0, 0) under the belly, -Z = front), its parent,",
        "-- its size, and where its centre sits from its joint. Body is the root; every other box hangs off it.",
        "-- Bones: each box's turn at its joint (CFrame.Angles x, y, z, against its parent), three numbers per frame.",
        "-- Root: the Body's move (x, y, z, studs) then turn (x, y, z) against its rest joint, six numbers per frame.",
        "-- Cycles loop (Frames points through one cycle, Seconds long). Once plays once (Frames = steps + 1 points).",
        "-- Attack.Hit = seconds in when the bite lands. 30 frames a second.",
        "return {",
        "\tFps = 30,",
        "\tRig = {",
    ]
    for name, size, joint, parent, offset in RIG:
        pstr = '"' + parent + '"' if parent else 'nil'
        L.append(f"\t\t{name} = {{ Joint = {fmt(joint)}, Parent = {pstr}, Size = {fmt(size)}, Offset = {fmt(offset)} }},")
    L.append("\t},")
    for group, kind in (("Cycles", "cycle"), ("Once", "once")):
        L.append(f"\t{group} = {{")
        for name, c in clips.items():
            if c["kind"] != kind:
                continue
            extra = f", Hit = {HIT[name]:.3f}" if name in HIT else ""
            L.append(f"\t\t{name} = {{ Seconds = {c['seconds']:.3f}, Frames = {c['frames']}{extra},")
            L.append(f"\t\t\tRoot = {fmt(c['root'])},")
            L.append("\t\t\tBones = {")
            for b in BONES:
                L.append(f"\t\t\t\t{b} = {fmt(c['bones'][b])},")
            L.append("\t\t\t},")
            L.append("\t\t},")
        L.append("\t},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", out_name + ".luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


# ---------------------------------------------------------------------------------------------
# Old flat sprite (FishSprites "Sea Turtle") for the before/after picture
# ---------------------------------------------------------------------------------------------
OLD_ROWS = [
    "..............CCCCCCCC..............",
    "...........CCCAAACAAAACCC...........",
    ".........CCAAAAACAAAAACAAACC........",
    "........CAAAACCCCCCCCCCAAAAAC.......",
    ".......CAAAACAAAACAAAACAAAAAAC......",
    ".BBBB.CAAAAACAAAACAAAACAAAAAAAC.....",
    "BBEPBBCCCCCCCCCCCCCCCCCCCCCCCCCC.bb.",
    "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBbbb.",
    ".BKKB.....bbbbb..........bbbb.......",
    "........bbbbbbb.........bbbb........",
    ".......bbbbbb...........bbb.........",
    "......bbbb..........................",
]


def build_old_sprite(P, cell=0.4):
    cols = {"A": P["c1"], "B": P["c2"], "C": P["c3"], "b": P["c2"], "E": (255, 255, 255), "P": (20, 20, 25), "K": (20, 20, 25)}
    mats = {}
    bm_ = bmesh.new()
    objs = []
    rows = OLD_ROWS
    H, W = len(rows), len(rows[0])
    me = bpy.data.meshes.new("OldSprite")
    vid = []
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == ".":
                continue
            depth = 1 if ch.islower() else 3
            # side view: head at -Z (left of the sprite), y up
            z = -W / 2 * cell + i * cell
            y = (H - j) * cell
            mi = mats.setdefault(ch, len(mats))
            for k in range(depth):
                x = (k - (depth - 1) / 2) * cell
                tmp = bmesh.ops.create_cube(bm_, size=cell, matrix=Matrix.Translation(R2B(x, y, z)))
                for f in {f for v in tmp["verts"] for f in v.link_faces}:
                    f.material_index = mi
    bm_.to_mesh(me)
    bm_.free()
    for ch, mi in sorted(mats.items(), key=lambda kv: kv[1]):
        m = bpy.data.materials.new("M_old_" + ch)
        c = cols[ch]
        m.diffuse_color = (srgb_to_lin(c[0]), srgb_to_lin(c[1]), srgb_to_lin(c[2]), 1)
        me.materials.append(m)
    obj = bpy.data.objects.new("OldSprite", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------------------------
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "TEXTURE", True, False
    world = bpy.data.worlds.new("Sea")
    world.color = (0.32, 0.6, 0.85)
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def label(text, loc_r, size=1.0):
    cu = bpy.data.curves.new("L_" + text, "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.size = size
    m = bpy.data.materials.new("M_label")
    m.diffuse_color = (1, 1, 1, 1)
    cu.materials.append(m)
    t = bpy.data.objects.new("L_" + text, cu)
    bpy.context.scene.collection.objects.link(t)
    t.location = R2B(*loc_r)
    t.rotation_euler = (math.pi / 2, 0, math.pi)  # stand up, readable from the camera at -Z
    return t


def look(cam, pos_r, at_r):
    cam.location = R2B(*pos_r)
    cam.rotation_euler = (R2B(*at_r) - cam.location).to_track_quat("-Z", "Y").to_euler()


def render(path, w, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sea_empty, sea = build_variant("SeaTurtle", PALETTES["SeaTurtle"])
    rest_locs = {n: o.location.copy() for n, o in sea.items()}
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)

    # export the GLBs (rest pose, meshes only): Sea Turtle, then Astro Turtle
    def export(empty, path):
        bpy.ops.object.select_all(action="DESELECT")
        for o in [empty] + list(empty.children_recursive):
            o.select_set(True)
        kw = dict(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
        try:
            bpy.ops.export_scene.gltf(export_animations=False, **kw)
        except TypeError:
            bpy.ops.export_scene.gltf(**kw)
        print("EXPORTED", path)

    export(sea_empty, os.path.join(ROOT, "models", "SeaTurtle.glb"))
    astro_empty, astro = build_variant("AstroTurtle", PALETTES["AstroTurtle"])
    export(astro_empty, os.path.join(ROOT, "models", "AstroTurtle.glb"))

    # animations keyed on the Sea Turtle, sampled back out of Blender
    ranges = key_clips(sea, rest_locs)
    clips = sample_clips(sea, rest_locs, ranges)
    write_clips(clips)

    # previews
    cam = setup_render()
    prev = os.path.join(ROOT, "previews")
    astro_empty.location = R2B(0, 0, 400)  # out of shot
    for o in [astro_empty] + list(astro_empty.children_recursive):
        o.hide_render = True
    old = build_old_sprite(PALETTES["SeaTurtle"])
    old.location = R2B(10, 0, 0)  # +X shows on the left from a camera at -Z
    sea_empty.location = R2B(-10, 0, 0)
    sea_empty.rotation_euler = (0, 0, math.radians(30))
    bpy.context.scene.frame_set(ranges["Swim"][0] + 8)
    label("BEFORE: flat sprite", (10, -1.4, -6), 1.3)
    label("AFTER: box-mob", (-10, -1.4, -6), 1.3)
    look(cam, (0, 12, -46), (0, 2.0, 0))
    render(os.path.join(prev, "Turtle_BeforeAfter.png"), 1600, 800)

    # pose sheet: the six clips at a telling moment, rendered one by one and stitched
    for o in bpy.data.objects:
        if o.name.startswith("L_") or o.name == "OldSprite":
            o.hide_render = True
    sea_empty.location = R2B(0, 0, 0)
    sea_empty.rotation_euler = (0, 0, math.radians(-35))
    moments = [("Swim", 0.25), ("Chase", 0.3), ("Idle", 0.2), ("Attack", 0.48), ("Sleep", 0.0), ("Wake", 0.75)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        t = label(name, (0, -1.8, -5), 1.4)
        look(cam, (-14, 9, -18), (0, 2.0, 0))
        f = os.path.join(prev, f"_pose_{name}.png")
        render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    try:
        import numpy as np
        tiles = []
        for f in files:
            im = bpy.data.images.load(f)
            a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)
            tiles.append(a)
        top = np.concatenate(tiles[3:], axis=1)  # Blender rows are bottom-up
        bottom = np.concatenate(tiles[:3], axis=1)
        sheet = np.concatenate([top, bottom], axis=0)
        out = bpy.data.images.new("PoseSheet", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.ravel().tolist()
        out.filepath_raw = os.path.join(prev, "Turtle_Poses.png")
        out.file_format = "PNG"
        out.save()
        for f in files:
            os.remove(f)
        print("SHEET", out.filepath_raw)
    except Exception as e:
        print("POSE SHEET FAILED", e)

    # leave the .blend showing the turtle at rest with its keyed timeline
    for o in bpy.data.objects:
        o.hide_render = False
    sea_empty.rotation_euler = (0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "SeaTurtle.blend"))
    print("SAVED")


# make_nessie.py (and later box-mobs) import this file for its box-mob helpers
if __name__ == "__main__":
    main()
