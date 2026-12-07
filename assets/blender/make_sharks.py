# The two thumbnail sharks as blocky box-mob guardians (store chat, after the Shark Chase thumbnail):
#   - "Shark": the first thumbnail shark (slate-blue back, white belly, red eyes) -> Great White Shark
#   - "Megalodon": the bigger, scarier one (charcoal hide, scars, red gills, angry brow, big teeth)
# Same boxes and clips for both (different pixel textures); the Megalodon is made bigger by its
# Mobs spec scale. Our own design. Reuses make_turtle.py's box-mob helpers. One headless run:
#   - 10 boxes pivoted at their joints (Body is the root); the lower Jaw hinges open
#   - clips keyed in Blender, sampled out to src/shared/SharkClips.luau:
#       loops: Swim, Chase, Idle, Sleep     once: Attack (Hit 0.5 s), Wake
#   - assets/models/Shark.glb + Megalodon.glb, previews assets/previews/Sharks_Lineup.png + Sharks_Poses.png
#
#   blender --background --factory-startup --python make_sharks.py -- "<assets folder>"
#
# Uploaded Roblox Model assets (user's account): Shark.glb = 136850783450981, Megalodon.glb = 91913425051224.
# Templates: ReplicatedStorage.MobModels.Shark / .Megalodon, one MeshPart per box named after it, at its
# rig centre (joint + offset), turned 180 degrees about Y (the GLB arrives facing +Z), pivot at the origin.
import bpy, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, mul, mix = mt.s, mt.smooth, mt.mul, mt.mix

PALETTES = {
    "Shark": {"top": (78, 96, 118), "top2": (64, 80, 100), "belly": (228, 232, 238), "mouth": (150, 28, 45),
              "tooth": (255, 255, 250), "eye": (255, 60, 45), "eye2": (255, 200, 170), "gill": (40, 50, 64),
              "scar": None, "brow": None},
    "Megalodon": {"top": (52, 60, 74), "top2": (40, 47, 60), "belly": (196, 200, 206), "mouth": (165, 18, 30),
                  "tooth": (255, 252, 236), "eye": (255, 30, 20), "eye2": (255, 210, 120), "gill": (150, 20, 30),
                  "scar": (165, 172, 180), "brow": (24, 28, 36)},
}

RIG = [
    # name        size               joint              parent      centre offset
    ("Body",     (4.4, 3.8, 6.0),   (0, 2.6, 0),       None,       (0, 0, 0)),
    ("Head",     (4.0, 2.5, 3.8),   (0, 3.1, -3.0),    "Body",     (0, 0.2, -1.9)),
    ("Jaw",      (3.6, 1.1, 3.4),   (0, 1.75, -3.0),   "Body",     (0, -0.05, -1.7)),
    ("Mid",      (3.6, 3.2, 3.6),   (0, 2.6, 3.0),     "Body",     (0, -0.1, 1.8)),
    ("TailBase", (2.2, 2.0, 3.0),   (0, 2.7, 6.6),     "Mid",      (0, 0.1, 1.5)),
    ("TailFin",  (0.6, 5.6, 2.2),   (0, 2.8, 9.4),     "TailBase", (0, 0.5, 0.7)),
    ("Dorsal",   (0.6, 3.2, 2.8),   (0, 4.5, 0.4),     "Body",     (0, 1.5, 0.5)),
    ("FinL",     (3.2, 0.4, 2.0),   (-2.2, 1.5, -1.0), "Body",     (-1.6, 0, 0.5)),
    ("FinR",     (3.2, 0.4, 2.0),   (2.2, 1.5, -1.0),  "Body",     (1.6, 0, 0.5)),
    ("Pelvic",   (2.6, 0.3, 1.2),   (0, 1.4, 4.2),     "Mid",      (0, 0, 0.4)),
]
BONES = [r[0] for r in RIG if r[0] != "Body"]


# ---------------------------------------------------------------------------------------------
# Pixel art. (i, j) = column from the viewer's left, row from the top. On side faces the front
# (-Z) is on the viewer's left for "left" (-X) and on the viewer's right for "right" (+X).
# Top/bottom faces: row 0 = the front.
# ---------------------------------------------------------------------------------------------
def paint(box, face, w, h, P, rnd):
    top, top2, belly, mouth, tooth = P["top"], P["top2"], P["belly"], P["mouth"], P["tooth"]
    mega = P["scar"] is not None
    px = [[top] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def fill(c):
        for j in range(h):
            for i in range(w):
                px[j][i] = c

    def fi(i):  # column counted from the front on a side face
        return i if face == "left" else w - 1 - i

    def countershade(split):
        """top colour above row `split`, belly below, a darker seam between"""
        for j in range(h):
            for i in range(w):
                px[j][i] = top if j < split else belly
        for i in range(w):
            put(i, split - 1, mix(top, top2, 0.6))
            if rnd.random() < 0.5:
                put(i, split, mix(top, belly, 0.5))

    side = face in ("left", "right")
    if box in ("Body", "Mid", "TailBase"):
        if face == "top":
            fill(top)
            for j in range(h):  # darker spine stripe
                put(w // 2, j, top2)
                put(w // 2 - 1, j, top2)
        elif face == "bottom":
            fill(belly)
        else:
            countershade(max(2, int(h * 0.6)))
        if box == "Body" and side:
            for k in range(5):  # gill slits near the front
                gi = fi(2 + k * 2)
                for j in range(int(h * 0.25), int(h * 0.75)):
                    put(gi, j, P["gill"])
        if mega and side and box != "Body":  # scars (the Body side is the gills)
            for (a, b, n) in ((2, 2, 4), (6, 1, 3), (1, 5, 3)):
                for k in range(n):
                    put(fi(a + k), b + k // 2, P["scar"])
    elif box == "Head":
        if face == "top":
            fill(top)
            for j in range(h):
                put(w // 2, j, top2)
            if mega:  # a scar across the snout
                for k in range(6):
                    put(2 + k, 3 + k // 2, P["scar"])
        elif face == "bottom":  # roof of the mouth, ringed with teeth on the front and sides
            fill(mouth)
            for j in range(h):
                for i in range(w):
                    if j == 0 or i in (0, w - 1):
                        if (i + j) % 2 == 0:
                            px[j][i] = tooth
                    elif mega and (j == 1 or i in (1, w - 2)) and (i + j) % 2 == 0:
                        px[j][i] = tooth  # a second row
        else:
            split = max(2, int(h * 0.72))
            countershade(split)
            # teeth along the bottom edge
            if face != "back":
                for i in range(w):
                    if i % 2 == 0 or mega:
                        put(i, h - 1, tooth)
                        if mega and i % 2 == 0:
                            put(i, h - 2, tooth)
            if face == "front":  # nostrils
                put(2, 2, top2)
                put(w - 3, 2, top2)
            if side:  # the eye near the front, with a bright pupil and (Megalodon) an angry brow
                ex = fi(3)
                ex2 = fi(4)
                for (ii, jj) in ((ex, 2), (ex2, 2), (ex, 3), (ex2, 3)):
                    put(ii, jj, P["eye"])
                put(ex, 2, P["eye2"])
                if mega:
                    put(fi(2), 1, P["brow"])
                    put(fi(3), 1, P["brow"])
                    put(fi(4), 0, P["brow"])
                    put(fi(5), 0, P["brow"])
                    put(fi(5), 2, P["eye"])
                    put(fi(5), 3, P["eye"])
    elif box == "Jaw":
        if face == "top":  # tongue, ringed with lower teeth
            fill(mouth)
            for j in range(h):
                for i in range(w):
                    if j == 0 or i in (0, w - 1):
                        if (i + j) % 2 == 1:
                            px[j][i] = tooth
                    elif mega and (j == 1 or i in (1, w - 2)) and (i + j) % 2 == 1:
                        px[j][i] = tooth  # a second row
        else:
            fill(belly)
            if face != "back" and face != "bottom":
                for i in range(w):
                    if i % 2 == 1:
                        put(i, 0, tooth)
            if face == "bottom":
                for j in range(h):
                    put(0, j, mul(belly, 0.9))
    elif box == "TailFin" or box == "Dorsal":
        fill(top)
        for j in range(h):
            for i in range(w):
                if (box == "Dorsal" and j < 2) or (box == "TailFin" and (j < 1 or j >= h - 1)):
                    px[j][i] = top2
        if mega and box == "Dorsal" and side:  # notch bitten out of the fin
            put(fi(w - 2), 1, P["mouth"])
            put(fi(w - 3), 2, P["mouth"])
    else:  # pectoral and pelvic fins
        fill(top if face != "bottom" else mix(top, belly, 0.6))
        for i in range(w):
            put(i, h - 1, top2)
    shade = {"top": 1.08, "bottom": 0.8, "front": 0.95, "back": 0.9, "left": 0.9, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            c = px[j][i]
            if c in (P["eye"], P["eye2"]):
                continue  # eyes stay bright
            px[j][i] = mul(c, shade * rnd.uniform(0.95, 1.05))
    return px


# ---------------------------------------------------------------------------------------------
# Animation (Roblox terms: CFrame.Angles at each joint; root = Body moved and turned)
# Jaw: negative x drops it open. Head: positive x lifts the snout. Tail: y swings side to side.
# ---------------------------------------------------------------------------------------------
def swim_pose(t, amp=1.0, jaw=0.06, snap=0.0):
    pose = {
        "Head": (0.03 * amp * s(t, 0.4), -0.05 * amp * s(t), 0),
        "Jaw": (-jaw - snap * (0.5 + 0.5 * s(2 * t)), 0, 0),
        "Mid": (0, 0.16 * amp * s(t, -0.6), 0),
        "TailBase": (0, 0.28 * amp * s(t, -1.4), 0),
        "TailFin": (0, 0.42 * amp * s(t, -2.2), 0),
        "Dorsal": (0, 0, 0.04 * amp * s(t, -0.3)),
        "FinL": (0.12 * amp * s(t, 0.8), 0, -0.12 * amp * s(t, 0.2)),
        "FinR": (0.12 * amp * s(t, 0.8), 0, 0.12 * amp * s(t, 0.2)),
        "Pelvic": (0.1 * amp * s(t, -1.0), 0, 0),
    }
    root = (0, 0.18 * amp * s(t, 1.0), 0, 0.03 * amp * s(t, 0.3), 0.06 * amp * s(t, 0.6), 0.03 * amp * s(t))
    return pose, root


def idle_pose(t):
    pose, root = swim_pose(t, 0.4, 0.1)
    pose["Jaw"] = (-0.1 - 0.08 * (0.5 + 0.5 * s(t, 1.0)), 0, 0)
    return pose, root


def sleep_pose(t):
    pose, root = swim_pose(t, 0.15, 0.0)
    pose["Jaw"] = (0, 0, 0)
    pose["FinL"] = (0, 0, 0.25)
    pose["FinR"] = (0, 0, -0.25)
    return pose, (0, -0.6 + 0.08 * s(t), 0, -0.05, 0, 0.08)


def wake_pose(t):  # 1.4 s: from sleep to idle, then a jaw-gaping shake
    sp, sr = sleep_pose(0)
    ip, ir = idle_pose(0)
    k = smooth(t / 0.45)
    pose = mt.lerp_pose(sp, ip, k)
    root = list(sr[i] + (ir[i] - sr[i]) * k for i in range(6))
    if t > 0.4:
        w = (t - 0.4) / 0.6
        gape = math.sin(min(1, w) * math.pi)
        pose["Jaw"] = (-0.1 - 0.65 * gape, 0, 0)
        pose["Head"] = (0.25 * gape, 0, 0)
        root[4] += 0.3 * math.sin(w * math.tau * 2) * (1 - w)  # thrash
        pose["TailFin"] = (0, 0.5 * math.sin(w * math.tau * 2), 0)
    return pose, tuple(root)


def attack_pose(t):  # 1.0 s: rear back gaping, lunge, jaws slam shut at 0.5, recover
    if t < 0.35:
        k = smooth(t / 0.35)
        jaw, head, z, tail = -0.8 * k, 0.3 * k, 1.0 * k, 0.5 * k
    elif t < 0.5:
        k = smooth((t - 0.35) / 0.15)
        jaw, head, z, tail = -0.8 * (1 - k), 0.3 * (1 - k), 1.0 - 3.6 * k, 0.5 - 1.0 * k
    else:
        k = smooth((t - 0.5) / 0.5)
        jaw, head, z, tail = -0.05 * k, -0.08 * (1 - k), -2.6 * (1 - k), -0.5 * (1 - k)
    pose = {
        "Head": (head, 0, 0), "Jaw": (jaw, 0, 0),
        "Mid": (0, 0.4 * tail, 0), "TailBase": (0, 0.6 * tail, 0), "TailFin": (0, 0.8 * tail, 0),
        "FinL": (0, 0, -0.3 * abs(tail)), "FinR": (0, 0, 0.3 * abs(tail)),
        "Dorsal": (0, 0, 0), "Pelvic": (0, 0, 0),
    }
    return pose, (0, 0.2 * head, z, 0.2 * head, 0, 0)


CLIPS = [
    ("Swim", "cycle", 1.4, lambda t: swim_pose(t)),
    ("Chase", "cycle", 0.7, lambda t: swim_pose(t, 1.5, 0.2, 0.25)),
    ("Idle", "cycle", 3.0, idle_pose),
    ("Sleep", "cycle", 4.0, sleep_pose),
    ("Attack", "once", 1.0, attack_pose),
    ("Wake", "once", 1.4, wake_pose),
]
HIT = {"Attack": 0.5}


def main():
    mt.RIG, mt.RIGD = RIG, {r[0]: r for r in RIG}
    mt.paint, mt.BONES, mt.CLIPS, mt.HIT = paint, BONES, CLIPS, HIT
    mt.PALETTES = PALETTES
    mt.TEX_DIR = os.path.join(ROOT, "models", "shark_textures")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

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

    shark_e, shark = mt.build_variant("Shark", PALETTES["Shark"])
    rest = {n: o.location.copy() for n, o in shark.items()}
    export(shark_e, os.path.join(ROOT, "models", "Shark.glb"))
    mega_e, mega = mt.build_variant("Megalodon", PALETTES["Megalodon"])
    export(mega_e, os.path.join(ROOT, "models", "Megalodon.glb"))

    ranges = mt.key_clips(shark, rest)
    clips = mt.sample_clips(shark, rest, ranges)
    mt.write_clips(clips, "SharkClips", [
        "-- Written by assets/blender/make_sharks.py from assets/blender/Sharks.blend: don't edit by hand.",
        "-- The thumbnail sharks as box-mobs: Shark (Great White Shark guardian) and Megalodon (same boxes,",
        "-- other textures, bigger by its Mobs spec scale). Jaw = the lower jaw, hinged at the back.",
    ])

    # previews: both sharks side by side at a Chase moment, then a pose sheet of the Megalodon
    cam = mt.setup_render()
    prev = os.path.join(ROOT, "previews")
    # key the same clips on the Megalodon so it poses in the previews too
    mt.key_clips(mega, {n: o.location.copy() for n, o in mega.items()})
    bpy.context.scene.frame_set(ranges["Chase"][0] + 5)
    shark_e.location = mt.R2B(9, 0, 0)
    mega_e.location = mt.R2B(-12, 0, 0)
    mega_e.scale = (1.55, 1.55, 1.55)  # about its in-game size against the Great White
    shark_e.rotation_euler = (0, 0, math.radians(-35))
    mega_e.rotation_euler = (0, 0, math.radians(-35))
    mt.label("Great White Shark", (9, -1.6, -8), 1.3)
    mt.label("Megalodon", (-12, -1.6, -10), 1.6)
    mt.look(cam, (-2, 20, -64), (-2, 2.5, 0))
    mt.render(os.path.join(prev, "Sharks_Lineup.png"), 1600, 800)

    for o in bpy.data.objects:
        if o.name.startswith("L_"):
            o.hide_render = True
    for o in [shark_e] + list(shark_e.children_recursive):
        o.hide_render = True
    mega_e.location = mt.R2B(0, 0, 0)
    mega_e.scale = (1, 1, 1)
    moments = [("Swim", 0.25), ("Chase", 0.3), ("Idle", 0.2), ("Attack", 0.3), ("Sleep", 0.0), ("Wake", 0.65)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        t = mt.label(name, (0, -1.8, -7), 1.4)
        mt.look(cam, (-20, 10, -20), (0, 2.5, 1))
        f = os.path.join(prev, f"_pose_{name}.png")
        mt.render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    try:
        import numpy as np
        tiles = []
        for f in files:
            im = bpy.data.images.load(f)
            tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
        sheet = np.concatenate([np.concatenate(tiles[3:], axis=1), np.concatenate(tiles[:3], axis=1)], axis=0)
        out = bpy.data.images.new("PoseSheet", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.ravel().tolist()
        out.filepath_raw = os.path.join(prev, "Sharks_Poses.png")
        out.file_format = "PNG"
        out.save()
        for f in files:
            os.remove(f)
        print("SHEET", out.filepath_raw)
    except Exception as e:
        print("POSE SHEET FAILED", e)

    for o in bpy.data.objects:
        o.hide_render = False
    shark_e.rotation_euler = (0, 0, 0)
    mega_e.rotation_euler = (0, 0, 0)
    mega_e.location = mt.R2B(-14, 0, 0)
    shark_e.location = mt.R2B(0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Sharks.blend"))
    print("SAVED")


main()
