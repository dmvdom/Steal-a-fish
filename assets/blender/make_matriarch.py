# The Lantern Matriarch (Boss Lagoon's second boss) as a blocky box-mob, in the approved turtle
# style. A huge deep-sea angler queen: a boxy underbite jaw full of fangs, glowing eyes, a little
# gold crown, and a glowing lure on a two-piece jointed stalk (players throw lantern jellies into
# it to stun her; stunned, the lure droops to the floor and becomes the weak spot).
# Our own design. Reuses make_turtle.py's box-mob helpers, like make_clamjaw.py. One headless run:
#   - 15 boxes, each its own object pivoted at its joint (Body is the root), pixel textures
#     upscaled with nearest neighbour; she floats with her belly ~3 studs off the floor
#   - clips sampled out to src/shared/MatriarchClips.luau:
#       loops: Idle, Swim, Stunned
#       once:  Pulse (Hit 1.2 s), Lunge (Hit 0.45 s), Summon, Rage, Hurt, Defeat
#   - prints where the lure sits at rest and when stunned (Games/Boss.luau uses both)
#   - assets/models/Matriarch.glb, previews assets/previews/Matriarch_BeforeAfter.png + Matriarch_Poses.png
#
#   blender --background --factory-startup --python make_matriarch.py -- "<assets folder>"
import bpy, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, mul, mix = mt.s, mt.smooth, mt.mul, mt.mix

PAL = {
    "skin": (40, 36, 70), "skin_d": (24, 20, 45), "skin_l": (75, 65, 115), "belly": (95, 80, 120),
    "spot": (90, 200, 255), "tooth": (240, 240, 230), "mouth": (120, 30, 60), "eye": (255, 245, 150),
    "pupil": (20, 15, 30), "gold": (255, 200, 60), "gold_d": (190, 130, 30), "glow": (150, 255, 240),
    "glow_d": (60, 200, 220), "fin": (70, 60, 120),
}

RIG = [
    # name         size                 joint                parent        centre offset
    ("Body",       (10.0, 9.0, 13.0),   (0, 7.5, 0),         None,         (0, 0, 0)),
    ("Snout",      (9.0, 3.0, 3.0),     (0, 9.5, -6.5),      "Body",       (0, 0, -1.5)),
    ("Jaw",        (9.6, 2.6, 7.0),     (0, 5.0, -3.5),      "Body",       (0, -0.4, -3.4)),
    ("EyeL",       (1.6, 1.6, 1.6),     (-4.9, 10.6, -5.2),  "Body",       (0, 0, 0)),
    ("EyeR",       (1.6, 1.6, 1.6),     (4.9, 10.6, -5.2),   "Body",       (0, 0, 0)),
    ("Crown",      (5.0, 1.4, 4.0),     (0, 12.0, -1.5),     "Body",       (0, 0.7, 0)),
    ("Stalk1",     (0.8, 4.0, 0.8),     (0, 12.0, -4.0),     "Body",       (0, 2.0, 0)),
    ("Stalk2",     (0.7, 0.7, 4.0),     (0, 16.0, -4.0),     "Stalk1",     (0, 0, -2.0)),
    ("Lure",       (2.2, 2.2, 2.2),     (0, 16.0, -8.0),     "Stalk2",     (0, -1.4, 0)),
    ("PecL",       (4.0, 0.5, 3.0),     (-5.0, 6.5, -1.0),   "Body",       (-2.0, 0, 0.8)),
    ("PecR",       (4.0, 0.5, 3.0),     (5.0, 6.5, -1.0),    "Body",       (2.0, 0, 0.8)),
    ("Dorsal",     (0.6, 3.0, 5.0),     (0, 12.0, 2.0),      "Body",       (0, 1.5, 0.5)),
    ("Tail",       (6.0, 6.0, 4.0),     (0, 7.5, 6.5),       "Body",       (0, 0, 2.0)),
    ("TailFin",    (0.8, 8.0, 5.0),     (0, 7.5, 10.5),      "Tail",       (0, 0, 2.5)),
    ("Belly",      (8.0, 0.6, 9.0),     (0, 3.0, 0.5),       "Body",       (0, -0.3, 0)),
]
BONES = [r[0] for r in RIG if r[0] != "Body"]


# ---------------------------------------------------------------------------------------------
# Pixel art
# ---------------------------------------------------------------------------------------------
def paint(box, face, w, h, P, rnd):
    skin, skin_d, skin_l = P["skin"], P["skin_d"], P["skin_l"]
    px = [[skin] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def fill(c):
        for j in range(h):
            for i in range(w):
                px[j][i] = c

    def spots(c, p):
        for j in range(h):
            for i in range(w):
                if rnd.random() < p:
                    px[j][i] = c

    def glowdots(n):  # bioluminescent freckles
        for _ in range(n):
            put(rnd.randrange(w), rnd.randrange(h), P["spot"])

    if box == "Body":
        if face == "bottom":
            fill(P["belly"])
        else:
            for j in range(h):
                t = j / max(1, h - 1)
                for i in range(w):
                    px[j][i] = skin_d if t < 0.25 else (skin if t < 0.75 else mix(skin, P["belly"], (t - 0.75) / 0.25))
            spots(skin_l, 0.05)
            glowdots(10 if face in ("left", "right") else 6)
            if face in ("left", "right"):  # gill slits
                for k in range(3):
                    gi = (w - 6 - 2 * k) if face == "right" else (5 + 2 * k)
                    for j in range(h // 3, h // 3 + 6):
                        put(gi, j, skin_d)
            if face == "front":  # inside of the mouth below the snout
                for j in range(h // 3, h):
                    for i in range(1, w - 1):
                        put(i, j, P["mouth"])
    elif box == "Snout":
        spots(skin_l, 0.05)
        glowdots(3)
        if face in ("front", "left", "right"):
            for i in range(w):  # fangs hanging down along the bottom edge
                if i % 3 == 1:
                    put(i, h - 1, P["tooth"])
                    put(i, h - 2, P["tooth"])
        if face == "bottom":
            fill(P["mouth"])
            for i in range(0, w, 3):
                put(i, 0, P["tooth"])
    elif box == "Jaw":
        spots(skin_l, 0.05)
        if face == "top":  # inside of the mouth, fangs round the rim
            fill(P["mouth"])
            for i in range(w):
                if i % 2 == 0:
                    put(i, 0, P["tooth"])
            for j in range(h):
                if j % 2 == 0:
                    put(0, j, P["tooth"])
                    put(w - 1, j, P["tooth"])
        elif face in ("front", "left", "right"):
            for i in range(w):  # big underbite fangs pointing up
                if i % 3 == 0:
                    put(i, 0, P["tooth"])
                    put(i, 1, P["tooth"])
        elif face == "bottom":
            fill(P["belly"])
    elif box.startswith("Eye"):
        fill(P["eye"])
        ci = w // 2
        for di in (-1, 0):
            for dj in (-1, 0):
                put(ci + di, h // 2 + dj, P["pupil"])
        if face in ("top", "bottom", "back"):
            fill(mul(P["eye"], 0.75))
    elif box == "Crown":
        fill(P["gold"])
        if face in ("front", "back", "left", "right"):
            for i in range(w):  # zig-zag points along the top
                if i % 3 != 1:
                    put(i, 0, skin_d)  # notches between the points
            for i in range(1, w, 3):
                put(i, h // 2, (255, 80, 120))  # gems
            for i in range(w):
                put(i, h - 1, P["gold_d"])
        if face == "top":
            for j in range(h):
                for i in range(w):
                    if (i + j) % 4 == 0:
                        px[j][i] = P["gold_d"]
    elif box.startswith("Stalk"):
        fill(skin_l)
        for j in range(0, h, 3):
            for i in range(w):
                put(i, j, P["glow_d"] if box == "Stalk2" else skin)
        if box == "Stalk2" and face in ("top", "bottom", "left", "right"):
            for i in range(0, w, 3):
                for j in range(h):
                    put(i, j, P["glow_d"])
    elif box == "Lure":
        fill(P["glow"])
        for j in range(h):
            for i in range(w):
                d = abs(i - (w - 1) / 2) + abs(j - (h - 1) / 2)
                if d > (w + h) / 3:
                    px[j][i] = P["glow_d"]
                elif d < 1.5:
                    px[j][i] = (255, 255, 255)
    elif box in ("PecL", "PecR", "Dorsal", "TailFin"):
        fill(P["fin"])
        for j in range(h):
            for i in range(w):
                if (i if face in ("top", "bottom") else j) % 3 == 0:
                    px[j][i] = mul(P["fin"], 0.75)  # fin rays
        if box == "Dorsal":
            for i in range(w):
                put(i, 0, P["glow_d"])
        glowdots(2)
    elif box == "Tail":
        spots(skin_l, 0.06)
        glowdots(5)
        if face == "bottom":
            fill(P["belly"])
    else:  # Belly
        fill(P["belly"])
        for j in range(h):
            for i in range(w):
                if j % 3 == 0:
                    px[j][i] = mul(P["belly"], 0.85)
    shade = {"top": 1.08, "bottom": 0.78, "front": 0.95, "back": 0.9, "left": 0.88, "right": 0.92}[face]
    glowing = box in ("Lure", "EyeL", "EyeR")
    for j in range(h):
        for i in range(w):
            c = px[j][i]
            if c == P["spot"] or glowing:
                continue  # bioluminescence doesn't take shading
            px[j][i] = mul(c, shade * rnd.uniform(0.94, 1.06))
    return px


# ---------------------------------------------------------------------------------------------
# Poses: CFrame.Angles(x, y, z) at each joint against its parent; Root = Body move then turn.
# +x lifts a box's front (Jaw: -x opens it); Stalk1 +x leans the lure back, -x forward/down.
# ---------------------------------------------------------------------------------------------
def fins(t, amp):
    return {
        "PecL": (0, 0.25 * amp * math.cos(mt.TAU * t), -0.45 * amp * s(t)),
        "PecR": (0, -0.25 * amp * math.cos(mt.TAU * t), 0.45 * amp * s(t)),
        "Dorsal": (0, 0, 0.12 * amp * s(t, 0.6)),
    }


def base_pose(t, amp=0.3):
    pose = fins(t, amp)
    pose.update({
        "Snout": (0, 0, 0), "Jaw": (-0.08 - 0.06 * max(0, s(t)), 0, 0),
        "EyeL": (0, 0, 0), "EyeR": (0, 0, 0), "Crown": (0, 0, 0), "Belly": (0, 0, 0),
        "Stalk1": (0.08 * s(t, 0.3), 0, 0.12 * s(t, 1.2)), "Stalk2": (0.1 * s(t, 0.9), 0.1 * s(t), 0),
        "Lure": (0.2 * s(t, 1.5), 0, 0.2 * s(t, 0.4)),
        "Tail": (0, 0.15 * amp * s(t, -0.8), 0), "TailFin": (0, 0.25 * amp * s(t, -1.6), 0),
    })
    return pose


def idle_pose(t):
    return base_pose(t), (0, 0.5 * s(t), 0, 0.03 * s(t, 1), 0, 0.02 * s(t))


def swim_pose(t):
    pose = base_pose(t, 1.0)
    pose["Tail"] = (0, 0.35 * s(t, -0.8), 0)
    pose["TailFin"] = (0, 0.5 * s(t, -1.8), 0)
    pose["Stalk1"] = (0.25 + 0.06 * s(t), 0, 0.05 * s(t))  # streams back when swimming
    return pose, (0.2 * s(t, -0.4), 0.4 * s(t * 2), 0, -0.05, 0.06 * s(t, -0.4), 0.04 * s(t))


def pulse_pose(t):  # 1.4 s: lure swings up and blazes, jaw gapes, she rears; pulse lands at 1.2 s
    T = t * 1.4
    pose = base_pose(0.25, 0.4)
    up = smooth(min(1.0, T / 0.9))
    beat = math.exp(-((T - 1.2) / 0.1) ** 2)
    pose["Stalk1"] = (0.5 * up - 0.6 * beat, 0, 0)
    pose["Stalk2"] = (0.4 * up - 0.3 * beat, 0, 0)
    pose["Lure"] = (0.6 * beat, 0, 0)
    pose["Jaw"] = (-0.75 * up, 0, 0)
    pose["PecL"] = (0, 0, -0.6 * up)
    pose["PecR"] = (0, 0, 0.6 * up)
    return pose, (0, 1.2 * up - 0.8 * beat, 0.6 * up, 0.18 * up - 0.15 * beat, 0, 0)


def lunge_pose(t):  # 0.9 s: coil back, then a snapping surge forward (bite at 0.45 s)
    T = t * 0.9
    pose = base_pose(0.25, 0.5)
    if T < 0.3:
        k = smooth(T / 0.3)
        jaw, z, rx = -0.9 * k, 2.0 * k, 0.12 * k
    elif T < 0.45:
        k = smooth((T - 0.3) / 0.15)
        jaw, z, rx = -0.9 + 0.9 * k, 2.0 - 6.0 * k, 0.12 - 0.22 * k
    else:
        k = smooth((T - 0.45) / 0.45)
        jaw, z, rx = 0.0, -4.0 + 4.0 * k, -0.1 + 0.1 * k
    pose["Jaw"] = (jaw, 0, 0)
    pose["Stalk1"] = (0.5, 0, 0)
    pose["Tail"] = (0, 0.4 * s(T * 2), 0)
    pose["TailFin"] = (0, 0.6 * s(T * 2, -1), 0)
    return pose, (0, 0, z, rx, 0, 0)


def summon_pose(t):  # 1.6 s: fins flutter, jaw opens wide, tiny fry pour out
    T = t * 1.6
    pose = base_pose(t * 3, 1.3)
    open_ = smooth(min(1.0, T / 0.4)) * smooth(min(1.0, (1.6 - T) / 0.4))
    pose["Jaw"] = (-0.8 * open_, 0, 0)
    pose["Stalk1"] = (-0.2 * open_, 0, 0.2 * s(T * 3))
    return pose, (0, 0.6 * open_, 0, 0.1 * open_, 0, 0.04 * s(T * 4))


def stunned_pose(t):  # sunk to the floor, lure drooped in front of her jaw (the weak spot)
    pose = base_pose(t, 0.15)
    pose["Stalk1"] = (-1.6 + 0.03 * s(t), 0, 0)  # angles solved so the lure hangs ~3.6 up, ~11.6 in front
    pose["Stalk2"] = (1.0, 0, 0)
    pose["Lure"] = (0.0, 0, 0.15 * s(t))
    pose["Jaw"] = (-0.5, 0, 0)
    pose["EyeL"] = (0, 0, 0.6 * s(t))
    pose["EyeR"] = (0, 0, -0.6 * s(t))
    pose["PecL"] = (0, 0, 0.5)
    pose["PecR"] = (0, 0, -0.5)
    return pose, (0.15 * s(t), -2.8, -1.0, -0.2, 0.05 * s(t), 0.05 * s(t))


def rage_pose(t):  # 1.8 s: phase 2: thrashes, rears up and roars, lure flaring
    T = t * 1.8
    pose = base_pose(T * 2, 1.2)
    r = math.sin(min(1.0, T / 1.6) * math.pi)
    shake = s(T * 7) * (1 - r)
    pose["Jaw"] = (-1.0 * r, 0, 0)
    pose["Stalk1"] = (0.6 * r, 0, 0.3 * shake)
    pose["Tail"] = (0, 0.6 * s(T * 3), 0)
    return pose, (0.3 * shake, 2.5 * r, 1.0 * r, 0.35 * r, 0, 0.08 * shake)


def hurt_pose(t):  # 0.6 s
    k = math.sin(min(1.0, t) * math.pi)
    pose = base_pose(0.25, 0.3)
    pose["Jaw"] = (-0.6 * k, 0, 0)
    pose["EyeL"] = (0, 0, 0.4 * k)
    pose["EyeR"] = (0, 0, -0.4 * k)
    return pose, (0, 0.6 * k, 1.2 * k, 0.15 * k, 0, 0.06 * k)


def defeat_pose(t):  # 2.2 s: flails, rolls belly-up and sinks; the lure goes limp (holds the end)
    T = t * 2.2
    k = smooth(max(0.0, (T - 0.4) / 1.6))
    flail = (1 - k) * s(T * 4)
    pose = base_pose(T, 0.5 * (1 - k))
    pose["Jaw"] = (-0.7 * k, 0, 0)
    pose["Stalk1"] = (-0.8 * k, 0, 0.6 * k)
    pose["Stalk2"] = (-0.5 * k, 0, 0)
    return pose, (0.3 * flail, -2.5 * k, 0, 0.1 * flail, 0, math.pi * 0.9 * k)


CLIPS = [
    ("Idle", "cycle", 3.0, idle_pose),
    ("Swim", "cycle", 1.2, swim_pose),
    ("Stunned", "cycle", 2.0, stunned_pose),
    ("Pulse", "once", 1.4, pulse_pose),
    ("Lunge", "once", 0.9, lunge_pose),
    ("Summon", "once", 1.6, summon_pose),
    ("Rage", "once", 1.8, rage_pose),
    ("Hurt", "once", 0.6, hurt_pose),
    ("Defeat", "once", 2.2, defeat_pose),
]
HIT = {"Pulse": 1.2, "Lunge": 0.45}


def build_greybox():  # the greybox body Games/Boss.luau falls back to, for the before/after picture
    import bmesh
    from mathutils import Matrix
    boxes = [((0, 7.5, 0), (10, 9, 13), PAL["skin"]), ((0, 4.6, -6.9), (9.6, 2.6, 7), PAL["skin_d"]),
             ((0, 14, -4), (0.8, 4, 0.8), PAL["skin_l"]), ((0, 16, -6), (0.7, 0.7, 4), PAL["skin_l"]),
             ((0, 14.6, -8), (2.2, 2.2, 2.2), PAL["glow"]), ((0, 7.5, 9.5), (0.8, 8, 5), PAL["fin"]),
             ((-7, 6.5, 0), (4, 0.5, 3), PAL["fin"]), ((7, 6.5, 0), (4, 0.5, 3), PAL["fin"])]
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


def lure_at(objs, frame):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    lure = objs["Lure"]
    rest_off = mt.R2B(0, -1.4, 0)  # the box centre sits below the lure joint
    p = lure.matrix_world @ rest_off
    r = mt.MI @ p
    return (round(r.x, 2), round(r.y, 2), round(r.z, 2))


def main():
    mt.RIG, mt.RIGD = RIG, {r[0]: r for r in RIG}
    mt.paint, mt.BONES, mt.CLIPS, mt.HIT = paint, BONES, CLIPS, HIT
    mt.PALETTES = {"Matriarch": PAL}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    empty, objs = mt.build_variant("Matriarch", PAL)
    rest = {n: o.location.copy() for n, o in objs.items()}
    bpy.ops.object.select_all(action="DESELECT")
    for o in [empty] + list(empty.children_recursive):
        o.select_set(True)
    glb = os.path.join(ROOT, "models", "Matriarch.glb")
    kw = dict(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", glb)

    ranges = mt.key_clips(objs, rest)
    clips = mt.sample_clips(objs, rest, ranges)
    mt.write_clips(clips, "MatriarchClips", [
        "-- Written by assets/blender/make_matriarch.py from assets/blender/Matriarch.blend: don't edit by hand.",
        "-- The Lantern Matriarch, Boss Lagoon's second boss, as a box-mob (client/BossMob plays it on the",
        "-- greybox's Core). Same format as TurtleClips. Pulse.Hit / Lunge.Hit = when the pulse / bite lands.",
    ])
    print("LURE_REST", lure_at(objs, ranges["Idle"][0]))
    print("LURE_STUNNED", lure_at(objs, ranges["Stunned"][0]))

    cam = mt.setup_render()
    prev = os.path.join(ROOT, "previews")
    old = build_greybox()
    old.location = mt.R2B(15, 0, 0)
    empty.location = mt.R2B(-15, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(35))
    bpy.context.scene.frame_set(ranges["Idle"][0] + 10)
    mt.label("BEFORE: greybox", (15, -2.5, -12), 2.0)
    mt.label("AFTER: box-mob boss", (-15, -2.5, -12), 2.0)
    mt.look(cam, (0, 18, -70), (0, 8, 0))
    mt.render(os.path.join(prev, "Matriarch_BeforeAfter.png"), 1600, 800)

    for o in bpy.data.objects:
        if o.name.startswith("L_") or o.name == "OldSprite":
            o.hide_render = True
    empty.location = mt.R2B(0, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(-40))
    moments = [("Idle", 0.25), ("Swim", 0.3), ("Pulse", 0.65), ("Lunge", 0.5), ("Summon", 0.45), ("Stunned", 0.2),
               ("Rage", 0.5), ("Hurt", 0.5), ("Defeat", 1.0)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        t = mt.label(name, (0, -2.5, -13), 2.6)
        mt.look(cam, (-36, 18, -40), (0, 8.0, 0))
        f = os.path.join(prev, f"_pose_{name}.png")
        mt.render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
    rows = [np.concatenate(tiles[i:i + 3], axis=1) for i in (0, 3, 6)]
    sheet = np.concatenate(rows[::-1], axis=0)
    out = bpy.data.images.new("MatriarchPoses", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(prev, "Matriarch_Poses.png")
    out.file_format = "PNG"
    out.save()
    for f in files:
        os.remove(f)
    print("SHEET", out.filepath_raw)

    for o in bpy.data.objects:
        o.hide_render = False
    empty.rotation_euler = (0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Matriarch.blend"))
    print("SAVED")


main()
