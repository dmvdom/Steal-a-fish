# Old Tidewyrm (Boss Lagoon's third boss) as a blocky box-mob, in the approved turtle style.
# An ancient sea serpent coiled round a lighthouse in a storm: a square two-layer coil hugging the
# tower, a four-piece neck up to a horned, whiskered head, and a five-piece tail lying out across
# the rock (it sweeps the arena). In phase 2 the server lifts the whole serpent up the tower.
# Our own design. Reuses make_turtle.py's box-mob helpers, like make_clamjaw.py. One headless run:
#   - 24 boxes, each its own object pivoted at its joint (Body is the root, hidden in the tower),
#     pixel textures upscaled with nearest neighbour; pivot (0, 0, 0) = the lighthouse's foot
#   - clips sampled out to src/shared/TidewyrmClips.luau:
#       loops: Idle, Sweep, Stunned (head on the floor), Climb, High (tail hanging down the
#              tower), HighStunned (head drooped onto the gallery)
#       once:  Roar (Hit 0.9 s: the head slams, waves roll), Storm (calls lightning), Hurt, Defeat
#   - assets/models/Tidewyrm.glb, previews assets/previews/Tidewyrm_BeforeAfter.png + Tidewyrm_Poses.png
#
#   blender --background --factory-startup --python make_tidewyrm.py -- "<assets folder>"
import bpy, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, mul, mix = mt.s, mt.smooth, mt.mul, mt.mix

PAL = {
    "scale": (40, 110, 110), "scale_d": (22, 70, 75), "scale_l": (80, 160, 150), "belly": (215, 205, 160),
    "belly_d": (175, 160, 120), "fin": (200, 80, 60), "fin_d": (140, 50, 40), "horn": (235, 225, 200),
    "eye": (255, 220, 60), "pupil": (15, 15, 20), "barn": (225, 220, 205), "moss": (90, 130, 60),
    "mouth": (130, 40, 50), "tooth": (245, 245, 235),
}

NECK = ["Neck1", "Neck2", "Neck3", "Neck4"]
TAIL = ["Tail1", "Tail2", "Tail3", "Tail4", "Tail5"]
COIL = ["CoilF", "CoilB", "CoilL", "CoilR", "CoilF2", "CoilB2", "CoilL2", "CoilR2"]

RIG = [
    # name        size                 joint                 parent     centre offset
    ("Body",      (5.0, 2.0, 5.0),     (0, 1.0, 0),          None,      (0, 0, 0)),
    ("CoilF",     (17.0, 3.0, 3.0),    (0, 1.0, 0),          "Body",    (0, 0.5, -7.0)),
    ("CoilB",     (17.0, 3.0, 3.0),    (0, 1.0, 0),          "Body",    (0, 0.5, 7.0)),
    ("CoilL",     (3.0, 3.0, 11.0),    (0, 1.0, 0),          "Body",    (-7.0, 0.5, 0)),
    ("CoilR",     (3.0, 3.0, 11.0),    (0, 1.0, 0),          "Body",    (7.0, 0.5, 0)),
    ("CoilF2",    (13.0, 2.6, 2.6),    (0, 1.0, 0),          "Body",    (0, 3.3, -6.2)),
    ("CoilB2",    (13.0, 2.6, 2.6),    (0, 1.0, 0),          "Body",    (0, 3.3, 6.2)),
    ("CoilL2",    (2.6, 2.6, 9.8),     (0, 1.0, 0),          "Body",    (-6.2, 3.3, 0)),
    ("CoilR2",    (2.6, 2.6, 9.8),     (0, 1.0, 0),          "Body",    (6.2, 3.3, 0)),
    ("Neck1",     (3.2, 4.5, 3.2),     (0, 5.5, -7.5),       "Body",    (0, 2.25, 0)),
    ("Neck2",     (3.0, 4.5, 3.0),     (0, 10.0, -7.5),      "Neck1",   (0, 2.25, 0)),
    ("Neck3",     (2.8, 4.5, 2.8),     (0, 14.5, -7.5),      "Neck2",   (0, 2.25, 0)),
    ("Neck4",     (2.6, 4.5, 2.6),     (0, 19.0, -7.5),      "Neck3",   (0, 2.25, 0)),
    ("Head",      (4.0, 3.0, 6.0),     (0, 23.5, -7.5),      "Neck4",   (0, 0.5, -2.5)),
    ("Jaw",       (3.6, 1.2, 5.0),     (0, 23.2, -6.0),      "Head",    (0, -0.6, -2.5)),
    ("Horns",     (5.6, 1.4, 1.0),     (0, 25.0, -6.5),      "Head",    (0, 0.7, 0)),
    ("Crest",     (0.6, 2.4, 5.0),     (0, 25.0, -7.0),      "Head",    (0, 1.2, 1.0)),
    ("Frill",     (0.6, 3.0, 2.4),     (0, 14.5, -6.0),      "Neck3",   (0, 0, 1.2)),
    ("Tail1",     (3.0, 2.6, 6.0),     (0, 2.0, 8.5),        "Body",    (0, 0, 3.0)),
    ("Tail2",     (2.6, 2.2, 6.0),     (0, 2.0, 14.5),       "Tail1",   (0, 0, 3.0)),
    ("Tail3",     (2.2, 1.8, 6.0),     (0, 2.0, 20.5),       "Tail2",   (0, 0, 3.0)),
    ("Tail4",     (1.8, 1.4, 6.0),     (0, 2.0, 26.5),       "Tail3",   (0, 0, 3.0)),
    ("Tail5",     (1.4, 1.0, 6.0),     (0, 2.0, 32.5),       "Tail4",   (0, 0, 3.0)),
    ("TailFin",   (0.6, 4.0, 3.0),     (0, 2.0, 38.5),       "Tail5",   (0, 0.8, 1.5)),
]
BONES = [r[0] for r in RIG if r[0] != "Body"]


# ---------------------------------------------------------------------------------------------
# Pixel art
# ---------------------------------------------------------------------------------------------
def paint(box, face, w, h, P, rnd):
    sc, sd, sl = P["scale"], P["scale_d"], P["scale_l"]
    px = [[sc] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def fill(c):
        for j in range(h):
            for i in range(w):
                px[j][i] = c

    def scales():
        for j in range(h):
            for i in range(w):
                if (i + (j % 2) * 2) % 4 == 0 and j % 2 == 0:
                    px[j][i] = sd  # staggered scale rows
                elif rnd.random() < 0.04:
                    px[j][i] = sl

    def barnacles(n):
        for _ in range(n):
            ci, cj = rnd.randrange(w), rnd.randrange(h)
            put(ci, cj, P["barn"])
            put(ci + 1, cj, mul(P["barn"], 0.8))
            if rnd.random() < 0.5:
                put(ci, cj + 1, P["moss"])

    serpent = box.startswith("Coil") or box.startswith("Neck") or box.startswith("Tail") or box == "Body"
    if serpent and box != "TailFin":
        scales()
        if face == "bottom" or (box.startswith("Neck") and face == "front"):
            fill(P["belly"])
            for j in range(h):
                for i in range(w):
                    if j % 3 == 0:
                        px[j][i] = P["belly_d"]  # belly plates
        elif face == "top":
            mid = w // 2
            for j in range(h):  # a darker ridge down the back
                put(mid, j, sd)
                if j % 3 == 0:
                    put(mid, j, P["fin"])
        if box.startswith("Coil"):
            barnacles(5)
    elif box == "Head":
        scales()
        if face in ("left", "right"):
            ex = 1 if face == "left" else w - 4  # eyes near the front
            for di in range(3):
                for dj in range(2):
                    put(ex + di, 1 + dj, P["eye"])
            put(ex + 1, 1, P["pupil"])
            put(ex + 1, 2, P["pupil"])
            for di in range(-1, 4):
                put(ex + di, 0, sd)  # brow
            for i in range(w):
                put(i, h - 1, P["mouth"])
            # whisker hanging off the snout
            wx = 0 if face == "left" else w - 1
            for j in range(h - 3, h):
                put(wx, j, P["horn"])
        elif face == "front":
            put(w // 2 - 1, 1, sd)  # nostrils
            put(w // 2 + 1, 1, sd)
            for i in range(w):
                put(i, h - 1, P["tooth"] if i % 2 == 0 else P["mouth"])
        elif face == "bottom":
            fill(P["mouth"])
            for i in range(0, w, 2):
                put(i, 0, P["tooth"])
        elif face == "top":
            for j in range(h):
                put(w // 2, j, sd)
    elif box == "Jaw":
        fill(P["belly"])
        if face == "top":
            fill(P["mouth"])
            for i in range(0, w, 2):
                put(i, 0, P["tooth"])
        elif face in ("front", "left", "right"):
            for i in range(0, w, 2):
                put(i, 0, P["tooth"])
    elif box == "Horns":
        fill(P["horn"])
        for j in range(h):
            for i in range(w):
                if (i + j) % 3 == 0:
                    px[j][i] = mul(P["horn"], 0.8)  # ridged horns
    elif box in ("Crest", "Frill", "TailFin"):
        fill(P["fin"])
        for j in range(h):
            for i in range(w):
                if (j if face in ("left", "right") else i) % 3 == 0:
                    px[j][i] = P["fin_d"]  # fin rays
    shade = {"top": 1.08, "bottom": 0.78, "front": 0.95, "back": 0.9, "left": 0.88, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            c = px[j][i]
            if c == P["eye"]:
                continue
            px[j][i] = mul(c, shade * rnd.uniform(0.94, 1.06))
    return px


# ---------------------------------------------------------------------------------------------
# Poses: CFrame.Angles(x, y, z) at each joint against its parent; Root = Body move then turn.
# Neck: -x leans forward/down. Tail: +x bends it down, y swings it sideways.
# ---------------------------------------------------------------------------------------------
STUN_GROUND = [-0.081, -1.239, -1.031, -0.423, 0.08]  # neck1-4 + head: head on the floor in front (solved)
STUN_HIGH = [0.337, -0.191, -1.651, -1.062, -0.318]   # head drooped onto the gallery when lifted 25 (solved)


def neck(pose, angles, sway=(0, 0, 0, 0, 0)):
    for n, a, w in zip(NECK + ["Head"], angles, sway):
        pose[n] = (a, w, 0)


def base_pose(t, amp=0.3):
    pose = {c: (0, 0, 0) for c in COIL}
    neck(pose, [-0.05 + 0.04 * s(t), 0.05 * s(t, 0.5), 0.06 * s(t, 1.0), 0.05 * s(t, 1.5), 0.08 * s(t, 2.0)],
         [0.08 * s(t), 0.06 * s(t, 0.6), 0.05 * s(t, 1.2), 0.04 * s(t, 1.8), 0.12 * s(t, 2.4)])
    pose["Jaw"] = (-0.06 - 0.05 * max(0, s(t, 1)), 0, 0)
    pose["Horns"], pose["Crest"], pose["Frill"] = (0, 0, 0), (0.05 * s(t), 0, 0), (0, 0.15 * s(t, 1), 0)
    for k, n in enumerate(TAIL):
        pose[n] = (0, amp * 0.2 * s(t, -k * 0.8), 0)
    pose["TailFin"] = (0, amp * 0.4 * s(t, -4.5), 0)
    return pose


def idle_pose(t):
    return base_pose(t), (0, 0.15 * s(t), 0, 0, 0.02 * s(t), 0)


def sweep_pose(t):  # tail flat and stiff (the server spins the whole serpent), neck ducked low
    pose = base_pose(t * 2, 0.0)
    neck(pose, [-0.3, -0.25, -0.2, -0.1, 0.25])
    for k, n in enumerate(TAIL):
        pose[n] = (-0.04, 0.06 * s(t * 2, -k), 0)
    pose["Jaw"] = (-0.4, 0, 0)
    return pose, (0, -0.3, 0, 0, 0, 0.03 * s(t * 2))


def roar_pose(t):  # 1.2 s: rear back, then slam the head down at 0.9 s (the wave rings start)
    T = t * 1.2
    pose = base_pose(0.25, 0.4)
    if T < 0.7:
        k = smooth(T / 0.7)
        a = [0.25 * k, 0.2 * k, 0.15 * k, 0.1 * k, 0.3 * k]
        jaw = -0.8 * k
    elif T < 0.9:
        k = smooth((T - 0.7) / 0.2)
        a = [0.25 - 0.55 * k, 0.2 - 0.75 * k, 0.15 - 0.65 * k, 0.1 - 0.4 * k, 0.3 - 0.2 * k]
        jaw = -0.8 + 0.8 * k
    else:
        k = smooth((T - 0.9) / 0.3)
        a = [-0.3 * (1 - k), -0.55 * (1 - k), -0.5 * (1 - k), -0.3 * (1 - k), 0.1 * (1 - k)]
        jaw = 0.0
    neck(pose, a)
    pose["Jaw"] = (jaw, 0, 0)
    return pose, (0, 0, 0, 0, 0, 0)


def storm_pose(t):  # 1.4 s: head thrown up to the sky, roaring, the crest flaring
    T = t * 1.4
    pose = base_pose(T * 2, 0.6)
    up = math.sin(min(1.0, T / 1.3) * math.pi)
    neck(pose, [-0.05 * up, 0.05 * up, 0.1 * up, 0.15 * up, 0.75 * up])  # head up, neck clear of the tower
    pose["Jaw"] = (-0.9 * up, 0, 0)
    pose["Crest"] = (0.3 * up, 0, 0)
    pose["Frill"] = (0, 0.4 * up * s(T * 6), 0)
    return pose, (0, 0.5 * up, 0, 0, 0, 0)


def stunned_pose(t):  # head flat on the floor in front of the lighthouse, dazed
    pose = base_pose(t, 0.1)
    neck(pose, STUN_GROUND, [0, 0, 0, 0.03 * s(t), 0.1 * s(t)])
    pose["Jaw"] = (-0.3, 0, 0)
    for k, n in enumerate(TAIL):
        pose[n] = (0, 0.05 * s(t, -k), 0)
    return pose, (0, 0, 0, 0, 0, 0)


def climb_pose(t):  # writhing up the tower (the server lifts it), tail lashing
    pose = base_pose(t * 2, 1.0)
    neck(pose, [0.1, 0.15 + 0.1 * s(t * 2), 0.1, 0.05, 0.2], [0.2 * s(t * 2), 0.15 * s(t * 2, 1), 0.1 * s(t * 2, 2), 0, 0])
    pose["Tail1"] = (0.9 + 0.2 * s(t * 2), 0.3 * s(t * 2), 0)
    for k, n in enumerate(TAIL[1:]):
        pose[n] = (0.15, 0.3 * s(t * 2, -k), 0)
    return pose, (0.15 * s(t * 2), 0, 0, 0, 0.08 * s(t * 2), 0)


def high_pose(t):  # coiled at the top: the tail hangs down the tower
    pose = base_pose(t, 0.2)
    pose["Tail1"] = (1.25, 0.08 * s(t), 0)
    for k, n in enumerate(TAIL[1:]):
        pose[n] = (0.08, 0.12 * s(t, -k), 0)
    return pose, (0, 0.2 * s(t), 0, 0, 0.02 * s(t), 0)


def high_stunned_pose(t):
    pose, root = high_pose(t)
    neck(pose, STUN_HIGH, [0, 0, 0, 0.03 * s(t), 0.1 * s(t)])
    pose["Jaw"] = (-0.3, 0, 0)
    return pose, (0, 0, 0, 0, 0, 0)


def hurt_pose(t):  # 0.6 s: recoils with a hiss
    k = math.sin(min(1.0, t) * math.pi)
    pose = base_pose(0.25, 0.3)
    neck(pose, [0.15 * k, 0.15 * k, 0.1 * k, 0.1 * k, 0.3 * k])
    pose["Jaw"] = (-0.6 * k, 0, 0)
    return pose, (0, 0.3 * k, 0, 0, 0, 0)


def defeat_pose(t):  # 2.2 s: sways, then the neck collapses across the rock (holds the end)
    T = t * 2.2
    k = smooth(max(0.0, (T - 0.5) / 1.5))
    sway = (1 - k) * s(T * 2)
    pose = base_pose(T, 0.3 * (1 - k))
    neck(pose, [-0.3 * k, -0.5 * k, -0.6 * k, -0.4 * k, 0.2 * k], [0.15 * sway, 0.1 * sway, 0.1 * sway, 0, 0])
    pose["Neck1"] = (pose["Neck1"][0], pose["Neck1"][1], 0.5 * k)  # topples to the side
    pose["Jaw"] = (-0.5 * k, 0, 0)
    return pose, (0, -0.5 * k, 0, 0, 0, 0)


CLIPS = [
    ("Idle", "cycle", 3.0, idle_pose),
    ("Sweep", "cycle", 1.0, sweep_pose),
    ("Stunned", "cycle", 2.0, stunned_pose),
    ("Climb", "cycle", 1.0, climb_pose),
    ("High", "cycle", 3.0, high_pose),
    ("HighStunned", "cycle", 2.0, high_stunned_pose),
    ("Roar", "once", 1.2, roar_pose),
    ("Storm", "once", 1.4, storm_pose),
    ("Hurt", "once", 0.6, hurt_pose),
    ("Defeat", "once", 2.2, defeat_pose),
]
HIT = {"Roar": 0.9}


def build_greybox():  # the greybox Games/Boss.luau falls back to, for the before/after picture
    import bmesh
    from mathutils import Matrix
    boxes = [((0, 2, -7), (17, 3, 3), PAL["scale"]), ((0, 2, 7), (17, 3, 3), PAL["scale"]),
             ((-7, 2, 0), (3, 3, 11), PAL["scale"]), ((7, 2, 0), (3, 3, 11), PAL["scale"]),
             ((0, 14.5, -7.5), (3, 18, 3), PAL["scale"]), ((0, 24, -10), (4, 3, 6), PAL["scale_d"]),
             ((0, 2, 23), (2.4, 2, 30), PAL["scale"]), ((0, 16, 0), (8, 32, 8), (220, 220, 225))]
    bm_ = bmesh.new()
    me = bpy.data.meshes.new("Greybox")
    mats = {}
    for c, size, col in boxes:
        mi = mats.setdefault(col, len(mats))
        tmp = bmesh.ops.create_cube(bm_, size=1.0, matrix=Matrix.Translation(mt.R2B(*c)) @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
        for f in {f for v in tmp["verts"] for f in v.link_faces}:
            f.material_index = mi
    bm_.to_mesh(me)
    bm_.free()
    for col, mi in sorted(mats.items(), key=lambda kv: kv[1]):
        m = bpy.data.materials.new("M_grey")
        m.diffuse_color = (mt.srgb_to_lin(col[0]), mt.srgb_to_lin(col[1]), mt.srgb_to_lin(col[2]), 1)
        me.materials.append(m)
    obj = bpy.data.objects.new("OldSprite", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_tower():  # a plain lighthouse stand-in so the previews read (the game builds its own)
    import bmesh
    from mathutils import Matrix
    bm_ = bmesh.new()
    bmesh.ops.create_cone(bm_, cap_ends=True, segments=16, radius1=4, radius2=3.4, depth=32, matrix=Matrix.Translation(mt.R2B(0, 16, 0)))
    me = bpy.data.meshes.new("Tower")
    bm_.to_mesh(me)
    bm_.free()
    m = bpy.data.materials.new("M_tower")
    m.diffuse_color = (0.8, 0.8, 0.8, 1)
    me.materials.append(m)
    obj = bpy.data.objects.new("Tower", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def head_at(objs, frame):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    p = objs["Head"].matrix_world @ mt.R2B(0, 0.5, -2.5)
    r = mt.MI @ p
    return (round(r.x, 2), round(r.y, 2), round(r.z, 2))


def main():
    mt.RIG, mt.RIGD = RIG, {r[0]: r for r in RIG}
    mt.paint, mt.BONES, mt.CLIPS, mt.HIT = paint, BONES, CLIPS, HIT
    mt.PALETTES = {"Tidewyrm": PAL}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    empty, objs = mt.build_variant("Tidewyrm", PAL)
    rest = {n: o.location.copy() for n, o in objs.items()}
    bpy.ops.object.select_all(action="DESELECT")
    for o in [empty] + list(empty.children_recursive):
        o.select_set(True)
    glb = os.path.join(ROOT, "models", "Tidewyrm.glb")
    kw = dict(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", glb)

    ranges = mt.key_clips(objs, rest)
    clips = mt.sample_clips(objs, rest, ranges)
    mt.write_clips(clips, "TidewyrmClips", [
        "-- Written by assets/blender/make_tidewyrm.py from assets/blender/Tidewyrm.blend: don't edit by hand.",
        "-- Old Tidewyrm, Boss Lagoon's third boss, as a box-mob (client/BossMob plays it on the greybox's Core,",
        "-- which sits at the lighthouse's foot; phase 2 lifts the Core up the tower). Same format as TurtleClips.",
    ])
    print("HEAD_STUNNED", head_at(objs, ranges["Stunned"][0]))
    print("HEAD_HIGHSTUNNED", head_at(objs, ranges["HighStunned"][0]))

    cam = mt.setup_render()
    cam.data.lens = 40
    prev = os.path.join(ROOT, "previews")
    old = build_greybox()
    old.location = mt.R2B(30, 0, 0)
    empty.location = mt.R2B(-25, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(60))
    tower = build_tower()
    tower.location = mt.R2B(-25, 0, 0)
    bpy.context.scene.frame_set(ranges["Idle"][0] + 10)
    mt.label("BEFORE: greybox", (30, -3.5, -14), 3.0)
    mt.label("AFTER: box-mob boss", (-25, -3.5, -14), 3.0)
    mt.look(cam, (0, 30, -120), (0, 12, 0))
    mt.render(os.path.join(prev, "Tidewyrm_BeforeAfter.png"), 1600, 800)

    for o in bpy.data.objects:
        if o.name.startswith("L_") or o.name == "OldSprite":
            o.hide_render = True
    empty.location = mt.R2B(0, 0, 0)
    tower.location = mt.R2B(0, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(-50))
    moments = [("Idle", 0.25), ("Sweep", 0.3), ("Roar", 0.7), ("Storm", 0.5), ("Stunned", 0.2), ("Climb", 0.3),
               ("High", 0.25), ("HighStunned", 0.2), ("Defeat", 1.0)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        lift = 25 if name.startswith("High") else (12 if name == "Climb" else 0)
        empty.location = mt.R2B(0, lift, 0)
        t = mt.label(name, (0, -3.5, -18), 3.5)
        mt.look(cam, (-60, 30, -60), (0, 14 + lift * 0.5, 8))
        f = os.path.join(prev, f"_pose_{name}.png")
        mt.render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    empty.location = mt.R2B(0, 0, 0)
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
    rows = [np.concatenate(tiles[i:i + 3], axis=1) for i in (0, 3, 6)]
    sheet = np.concatenate(rows[::-1], axis=0)
    out = bpy.data.images.new("TidewyrmPoses", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(prev, "Tidewyrm_Poses.png")
    out.file_format = "PNG"
    out.save()
    for f in files:
        os.remove(f)
    print("SHEET", out.filepath_raw)

    bpy.data.objects.remove(tower, do_unlink=True)
    for o in bpy.data.objects:
        o.hide_render = False
    empty.rotation_euler = (0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Tidewyrm.blend"))
    print("SAVED")


main()
