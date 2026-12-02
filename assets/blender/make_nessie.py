# Loch Ness Monster boss as a blocky box-mob, in the approved turtle style (reuses make_turtle.py).
# Final egg boss of The Ocean: it guards the boss lair at the deep end of the Abyssal Trench.
# One headless run builds the boxes (each pivoted at its joint; the long neck and the tail are
# Kraken-style chains "Neck1_1".."Neck1_4", "Tail1_1".."Tail1_3"), pixel textures upscaled with
# nearest neighbour, the clips keyed in Blender (Swim, Chase, Idle, Sleep loops; Attack, Wake once)
# sampled out to src/shared/NessieClips.luau, assets/models/LochNess.glb and two previews.
#
#   blender --background --factory-startup --python make_nessie.py -- "<assets folder>"
import bpy, bmesh, math, os, sys
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, lerp_pose, mul, mix = mt.s, mt.smooth, mt.lerp_pose, mt.mul, mt.mix

PAL = {"c1": (60, 125, 105), "c2": (150, 195, 145), "c3": (25, 60, 50), "belly": (175, 210, 160),
       "eye": (255, 215, 70), "pupil": (15, 15, 20)}

RIG = [
    # name        size                 joint                 parent      centre offset
    ("Body",      (7.0, 5.0, 12.0),    (0, 3.5, 0),          None,       (0, 0, 0)),
    ("Hump1",     (5.0, 2.4, 3.4),     (0, 6.0, 1.2),        "Body",     (0, 1.2, 0)),
    ("Hump2",     (3.6, 1.8, 2.6),     (0, 6.0, 5.0),        "Body",     (0, 0.9, 0)),
    ("Neck1_1",   (2.6, 3.6, 2.6),     (0, 5.0, -5.2),       "Body",     (0, 1.8, -0.3)),
    ("Neck1_2",   (2.4, 3.4, 2.4),     (0, 8.4, -5.8),       "Neck1_1",  (0, 1.7, -0.3)),
    ("Neck1_3",   (2.2, 3.2, 2.2),     (0, 11.6, -6.4),      "Neck1_2",  (0, 1.6, -0.3)),
    ("Neck1_4",   (2.0, 2.8, 2.0),     (0, 14.6, -7.0),      "Neck1_3",  (0, 1.4, -0.2)),
    ("Head",      (2.8, 2.2, 4.4),     (0, 17.0, -7.2),      "Neck1_4",  (0, 0.6, -1.6)),
    ("Jaw",       (2.4, 0.8, 3.6),     (0, 16.4, -6.4),      "Head",     (0, -0.1, -1.9)),
    ("FlipperFL", (5.0, 0.6, 2.6),     (-3.5, 2.2, -3.5),    "Body",     (-2.4, 0, 0.4)),
    ("FlipperFR", (5.0, 0.6, 2.6),     (3.5, 2.2, -3.5),     "Body",     (2.4, 0, 0.4)),
    ("FlipperBL", (3.8, 0.5, 2.2),     (-3.4, 2.0, 3.8),     "Body",     (-1.7, 0, 0.6)),
    ("FlipperBR", (3.8, 0.5, 2.2),     (3.4, 2.0, 3.8),      "Body",     (1.7, 0, 0.6)),
    ("Tail1_1",   (3.4, 2.6, 4.0),     (0, 3.2, 6.0),        "Body",     (0, 0, 2.0)),
    ("Tail1_2",   (2.4, 1.8, 3.8),     (0, 3.0, 10.0),       "Tail1_1",  (0, 0, 1.9)),
    ("Tail1_3",   (1.4, 1.2, 3.4),     (0, 2.8, 13.8),       "Tail1_2",  (0, 0, 1.7)),
]
NECK = ["Neck1_1", "Neck1_2", "Neck1_3", "Neck1_4"]
TAIL = ["Tail1_1", "Tail1_2", "Tail1_3"]
FLIP = ["FlipperFL", "FlipperFR", "FlipperBL", "FlipperBR"]
BONES = NECK + ["Head", "Jaw"] + FLIP + TAIL


def paint(box, face, w, h, P, rnd):
    c1, c2, c3, belly = P["c1"], P["c2"], P["c3"], P["belly"]
    px = [[c1] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def spots(c, p):
        for j in range(h):
            for i in range(w):
                if rnd.random() < p:
                    px[j][i] = c

    if box == "Body":
        if face == "bottom":
            px = [[belly] * w for _ in range(h)]
            for j in range(h):
                for i in range(w):
                    if (i + j) % 5 == 0:
                        px[j][i] = mul(belly, 0.85)
        elif face == "top":
            for j in range(h):
                for i in range(w):
                    if (i + 2 * j) % 6 == 0:  # diagonal scale rows
                        px[j][i] = mul(c1, 0.7)
            spots(mix(c1, c2, 0.35), 0.06)
        else:  # sides: dark back fading to a light belly with spots
            for j in range(h):
                t = j / max(1, h - 1)
                base = c1 if t < 0.55 else mix(c1, belly, (t - 0.55) / 0.45)
                for i in range(w):
                    px[j][i] = base
            spots(c3, 0.08)
    elif box.startswith("Hump"):
        spots(mix(c1, c2, 0.35), 0.1)
        if face == "top":
            mid = w // 2
            for j in range(h):
                put(mid, j, c3)
                if j % 2 == 0:
                    put(mid - 1, j, c3)
        else:
            for i in range(w):
                put(i, 0, mul(c1, 0.75))
    elif box.startswith("Neck"):
        spots(c3, 0.08)
        if face == "front":
            px = [[c2] * w for _ in range(h)]
            for j in range(0, h, 3):
                for i in range(w):
                    put(i, j, mul(c2, 0.85))
        elif face == "back":
            mid = w // 2
            for j in range(0, h, 2):
                put(mid, j, c3)
    elif box == "Head":
        spots(c3, 0.06)
        if face == "top":
            put(w // 2 - 1, 1, c3)  # nostrils near the front (image top = front)
            put(w // 2 + 1, 1, c3)
            for j in range(h):
                put(w // 2, j, mul(c1, 0.8))
        elif face in ("left", "right"):
            front_right = face == "right"
            ex = w - 4 if front_right else 1
            for (di, dj) in ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)):
                put(ex + di, 1 + dj, P["eye"])
            pupil = ex + 1
            put(pupil, 1, P["pupil"])
            put(pupil, 2, P["pupil"])
            for i in range(w):
                put(i, h - 1, mul(c1, 0.5))  # mouth line
            # brow ridge over the eye
            for di in range(-1, 4):
                put(ex + di, 0, c3)
        elif face == "front":
            for i in range(w):
                put(i, h - 1, mul(c1, 0.5))
        elif face == "bottom":
            px = [[c2] * w for _ in range(h)]
    elif box == "Jaw":
        px = [[c2] * w for _ in range(h)]
        if face in ("front", "left", "right"):
            for i in range(w):  # teeth along the top edge
                put(i, 0, (245, 245, 235) if i % 2 == 0 else mul(c2, 0.6))
        if face == "top":  # inside of the mouth
            px = [[(150, 50, 60)] * w for _ in range(h)]
            for i in range(w):
                put(i, 0, (245, 245, 235))
    elif box.startswith("Flipper"):
        spots(mix(c1, c2, 0.3), 0.12)
        if face == "bottom":
            px = [[belly] * w for _ in range(h)]
        if face in ("top", "bottom"):
            for i in range(w):
                put(i, h - 1, c3)  # trailing edge
    else:  # tail
        spots(c3, 0.1)
        if face == "bottom":
            px = [[belly] * w for _ in range(h)]
        if face == "top":
            mid = w // 2
            for j in range(0, h, 2):
                put(mid, j, c3)
    shade = {"top": 1.08, "bottom": 0.78, "front": 0.95, "back": 0.9, "left": 0.88, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            px[j][i] = mul(px[j][i], shade * rnd.uniform(0.94, 1.06))
    return px


# ---------------------------------------------------------------------------------------------
# Poses (CFrame.Angles at each joint, against its parent; Root = Body move then turn)
# ---------------------------------------------------------------------------------------------
def flippers(t, amp):
    a = 0.5 * amp
    return {
        "FlipperFL": (0, 0.3 * amp * math.cos(mt.TAU * t), -a * s(t)),
        "FlipperFR": (0, -0.3 * amp * math.cos(mt.TAU * t), a * s(t)),
        "FlipperBL": (0, -0.2 * amp * s(t, 1.2), -0.2 * amp * s(t, 2.0)),
        "FlipperBR": (0, 0.2 * amp * s(t, 1.2), 0.2 * amp * s(t, 2.0)),
    }


def swim_pose(t, amp=1.0, lean=0.0):
    pose = flippers(t, amp)
    for k, n in enumerate(NECK):
        pose[n] = (0.07 * amp * s(t, -k * 0.6) + (lean if k == 0 else lean * 0.5 if k == 1 else 0), 0.04 * s(t, -k * 0.5), 0)
    pose["Head"] = (-0.1 * amp * s(t, -2.4) - lean * 1.2, 0, 0)
    pose["Jaw"] = (-0.05 * amp, 0, 0)
    for k, n in enumerate(TAIL):
        pose[n] = (0, 0.18 * amp * s(t, -k * 0.9), 0)
    return pose, (0, 0.4 * amp * s(t, -1.2), 0, 0.03 * amp * s(t, -0.4), 0, 0)


def idle_pose(t):
    pose = flippers(t, 0.25)
    pose["Neck1_1"] = (0.03 * s(t), 0.25 * s(t), 0)
    pose["Neck1_2"] = (0.03 * s(t, 0.5), 0.08 * s(t, -0.5), 0)
    pose["Neck1_3"] = (0.02 * s(t, 1.0), 0.15 * s(t, -1.0), 0)
    pose["Neck1_4"] = (0, 0.05 * s(t, -1.2), 0)
    pose["Head"] = (0.05 * s(t, 2), 0.3 * s(t, -1.5), 0)
    pose["Jaw"] = (-0.06 - 0.04 * s(t, 3), 0, 0)
    for k, n in enumerate(TAIL):
        pose[n] = (0, 0.1 * s(t, -k * 0.8), 0)
    return pose, (0, 0.15 * s(t), 0, 0, 0, 0)


SLEEP = {
    "Neck1_1": (-0.35, 0.15, 0), "Neck1_2": (-0.45, 0.1, 0), "Neck1_3": (-0.45, 0.1, 0), "Neck1_4": (-0.3, 0, 0),
    "Head": (-0.2, 0.2, 0), "Jaw": (0, 0, 0),
    "FlipperFL": (0, 0.8, 0.2), "FlipperFR": (0, -0.8, -0.2), "FlipperBL": (0, 0.5, 0.1), "FlipperBR": (0, -0.5, -0.1),
    "Tail1_1": (0, 0.4, 0), "Tail1_2": (0, 0.5, 0), "Tail1_3": (0, 0.5, 0),
}


def sleep_pose(t):
    pose = dict(SLEEP)
    pose["Neck1_1"] = (-0.35 + 0.03 * s(t), 0.15, 0)
    return pose, (0, -0.8 + 0.08 * s(t), 0, -0.03, 0, 0)


def wake_pose(t):
    sp, sr = sleep_pose(0)
    ip, ir = idle_pose(0)
    k = smooth(t / 0.55)
    pose = lerp_pose(sp, ip, k)
    root = tuple(sr[i] + (ir[i] - sr[i]) * k for i in range(6))
    if 0.55 < t < 0.95:  # rear up and roar
        r = math.sin((t - 0.55) / 0.4 * math.pi)
        pose["Neck1_1"] = (pose["Neck1_1"][0] + 0.2 * r, pose["Neck1_1"][1], 0)
        pose["Head"] = (pose["Head"][0] + 0.45 * r, pose["Head"][1], 0)
        pose["Jaw"] = (-0.75 * r, 0, 0)
    return pose, root


def attack_pose(t):  # rear back, strike with the jaws open, snap shut at 0.55 s, recover
    T = t * 1.2
    if T < 0.4:
        k = smooth(T / 0.4)
        neck = (0.3 * k, 0.25 * k, 0.1 * k, 0.0)
        head, jaw, z = 0.25 * k, -0.6 * k, 0.8 * k
    elif T < 0.55:
        k = smooth((T - 0.4) / 0.15)
        neck = (0.3 - 0.9 * k, 0.25 - 0.75 * k, 0.1 - 0.4 * k, -0.15 * k)
        head, jaw, z = 0.25 - 0.3 * k, -0.6 + 0.6 * smooth((T - 0.5) / 0.05), 0.8 - 2.4 * k
    else:
        k = smooth((T - 0.55) / 0.65)
        neck = (-0.6 * (1 - k), -0.5 * (1 - k), -0.3 * (1 - k), -0.15 * (1 - k))
        head, jaw, z = -0.05 * (1 - k), 0.0, -1.6 * (1 - k)
    pose = flippers(0.25, 0.6)
    for n, v in zip(NECK, neck):
        pose[n] = (v, 0, 0)
    pose["Head"], pose["Jaw"] = (head, 0, 0), (jaw, 0, 0)
    for n in TAIL:
        pose[n] = (0, 0, 0)
    return pose, (0, 0, z, -0.05 * abs(z) / 1.6, 0, 0)


CLIPS = [
    ("Swim", "cycle", 2.0, lambda t: swim_pose(t)),
    ("Chase", "cycle", 1.0, lambda t: swim_pose(t, 1.4, -0.25)),
    ("Idle", "cycle", 4.0, idle_pose),
    ("Sleep", "cycle", 5.0, sleep_pose),
    ("Attack", "once", 1.2, attack_pose),
    ("Wake", "once", 1.6, wake_pose),
]

# the old in-game voxel sprite (MobSprites/Bosses.luau) for the before/after picture
OLD_ROWS = [l.split('"')[1] for l in open(os.path.join(mt.PROJECT, "src", "shared", "MobSprites", "Bosses.luau")).read().splitlines() if l.strip().startswith('"')]


def build_old_sprite(P, cell=0.5):
    cols = {"A": P["c1"], "B": P["c2"], "C": P["c3"], "a": P["c2"], "E": (255, 255, 255), "P": (20, 20, 25),
            "K": (20, 20, 25), "W": (245, 245, 235)}
    bm_ = bmesh.new()
    mats = {}
    H, W = len(OLD_ROWS), len(OLD_ROWS[0])
    for j, row in enumerate(OLD_ROWS):
        for i, ch in enumerate(row):
            if ch == ".":
                continue
            depth = 1 if ch.islower() else 3
            z, y = -W / 2 * cell + i * cell, (H - j) * cell
            mi = mats.setdefault(ch, len(mats))
            for k in range(depth):
                x = (k - (depth - 1) / 2) * cell
                tmp = bmesh.ops.create_cube(bm_, size=cell, matrix=Matrix.Translation(mt.R2B(x, y, z)))
                for f in {f for v in tmp["verts"] for f in v.link_faces}:
                    f.material_index = mi
    me = bpy.data.meshes.new("OldSprite")
    bm_.to_mesh(me)
    bm_.free()
    for ch, mi in sorted(mats.items(), key=lambda kv: kv[1]):
        m = bpy.data.materials.new("M_old_" + ch)
        c = cols.get(ch, (200, 200, 200))
        m.diffuse_color = (mt.srgb_to_lin(c[0]), mt.srgb_to_lin(c[1]), mt.srgb_to_lin(c[2]), 1)
        me.materials.append(m)
    obj = bpy.data.objects.new("OldSprite", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    # point the shared box-mob helpers at Nessie
    mt.RIG, mt.RIGD = RIG, {r[0]: r for r in RIG}
    mt.paint, mt.BONES, mt.CLIPS, mt.HIT = paint, BONES, CLIPS, {"Attack": 0.55}
    mt.PALETTES = {"LochNess": PAL}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    empty, objs = mt.build_variant("LochNess", PAL)
    rest = {n: o.location.copy() for n, o in objs.items()}
    bpy.ops.object.select_all(action="DESELECT")
    for o in [empty] + list(empty.children_recursive):
        o.select_set(True)
    glb = os.path.join(ROOT, "models", "LochNess.glb")
    kw = dict(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", glb)

    ranges = mt.key_clips(objs, rest)
    clips = mt.sample_clips(objs, rest, ranges)
    mt.write_clips(clips, "NessieClips", [
        "-- Written by assets/blender/make_nessie.py from assets/blender/LochNess.blend: don't edit by hand.",
        "-- The Loch Ness Monster boss box-mob (final egg boss of The Ocean, Mobs.Bosses[7]). Same format as",
        "-- TurtleClips: the neck and tail are chains (Neck1_1..4, Tail1_1..3, each turning against the one before).",
    ])

    cam = mt.setup_render()
    prev = os.path.join(ROOT, "previews")
    old = build_old_sprite(PAL)
    old.location = mt.R2B(20, 0, 0)
    empty.location = mt.R2B(-16, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(35))
    bpy.context.scene.frame_set(ranges["Idle"][0] + 10)
    mt.label("BEFORE: flat sprite", (20, -3.0, -10), 2.2)
    mt.label("AFTER: box-mob boss", (-16, -3.0, -10), 2.2)
    mt.look(cam, (0, 20, -95), (0, 7, 0))
    mt.render(os.path.join(prev, "Nessie_BeforeAfter.png"), 1600, 800)

    for o in bpy.data.objects:
        if o.name.startswith("L_") or o.name == "OldSprite":
            o.hide_render = True
    empty.location = mt.R2B(0, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(-40))
    moments = [("Swim", 0.25), ("Chase", 0.3), ("Idle", 0.25), ("Attack", 0.4), ("Sleep", 0.0), ("Wake", 0.72)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        t = mt.label(name, (0, -2.5, -12), 3.0)
        mt.look(cam, (-38, 18, -46), (0, 7.0, 0))
        f = os.path.join(prev, f"_pose_{name}.png")
        mt.render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
    sheet = np.concatenate([np.concatenate(tiles[3:], axis=1), np.concatenate(tiles[:3], axis=1)], axis=0)
    out = bpy.data.images.new("NessiePoses", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(prev, "Nessie_Poses.png")
    out.file_format = "PNG"
    out.save()
    for f in files:
        os.remove(f)
    print("SHEET", out.filepath_raw)

    for o in bpy.data.objects:
        o.hide_render = False
    empty.rotation_euler = (0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "LochNess.blend"))
    print("SAVED")


main()
