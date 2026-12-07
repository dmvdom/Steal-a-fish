# The crab guardians as blocky box-mobs (thick 3D boxes instead of the old flat voxel sprite).
# Our own designs, same pipeline as make_sharks.py / make_turtle.py (reuses make_turtle's helpers).
# Two rigs, two colourways each:
#   - "Crab" rig (stocky, big claws, 3 leg pairs) -> CrabClips: CoconutCrab, NebulaCrab
#   - "SpiderCrab" rig (small body, very long legs, 4 leg pairs, long thin arms) -> SpiderCrabClips:
#     SpiderCrab (Japanese Spider Crab), SprinkleCrab
# Boxes: Body (root), Eyes (the eye-stalk bar: the eyes are its left/right faces, so the sleeping
# eyelids in client/Guardians.luau cover them), ArmL/R -> ClawL/R -> PincerL/R (the lower finger
# that hinges open), LegLn/LegRn (upper, sideways) -> FootLn/FootRn (lower, down to the floor).
# Clips: loops Swim (a scuttle), Chase, Idle, Sleep; once Attack (Hit 0.5 s), Wake.
#
#   blender --background --factory-startup --python make_crabs.py -- "<assets folder>"
#
# Writes src/shared/CrabClips.luau + SpiderCrabClips.luau, assets/models/<Name>.glb (4), previews
# assets/previews/Crabs_Lineup.png + Crabs_Poses.png, and assets/blender/Crabs.blend.
# Uploaded Roblox Model assets (user's account, 2026-12-07): CoconutCrab = 121451910783336,
# NebulaCrab = 127897393654622, SpiderCrab = 75675457435007, SprinkleCrab = 78847119793037.
# Templates: ReplicatedStorage.MobModels.<Name>, one MeshPart per box named after it, at its rig centre
# (joint + offset), turned 180 degrees about Y (the GLB arrives facing +Z), pivot at the origin.
import bpy, math, os, sys, random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, mul, mix = mt.s, mt.smooth, mt.mul, mt.mix
TAU = math.tau

EYE, GLINT = (18, 18, 24), (255, 255, 255)
PALETTES = {
    "CoconutCrab": {"shell": (120, 75, 165), "shell2": (86, 50, 126), "under": (200, 160, 230), "dark": (34, 22, 46),
                    "spot": (150, 108, 200), "style": "coconut"},
    "NebulaCrab": {"shell": (200, 90, 255), "shell2": (130, 50, 190), "under": (255, 170, 240), "dark": (40, 20, 60),
                   "spot": (255, 255, 255), "spots": [(255, 255, 255), (255, 200, 255), (150, 230, 255), (255, 240, 150)],
                   "style": "nebula"},
    "SpiderCrab": {"shell": (230, 110, 50), "shell2": (178, 72, 30), "under": (255, 200, 150), "dark": (66, 32, 20),
                   "spot": (255, 236, 214), "style": "spider"},
    "SprinkleCrab": {"shell": (255, 160, 220), "shell2": (226, 112, 184), "under": (255, 250, 252), "dark": (90, 210, 200),
                     "spot": (255, 255, 255),
                     "spots": [(120, 255, 230), (255, 240, 90), (255, 255, 255), (140, 170, 255), (255, 90, 120)],
                     "style": "sprinkle"},
}


# ---------------------------------------------------------------------------------------------
# Rigs
# ---------------------------------------------------------------------------------------------
def make_rig(kind):
    if kind == "Crab":
        body, by = (4.6, 2.0, 3.6), 2.2
        leg_y, leg_x, leg_z = 2.0, 2.1, (-0.75, 0.4, 1.45)
        upper, lower = (1.7, 0.6, 0.6), (0.6, 2.4, 0.6)
        eyes = ((2.6, 1.0, 0.7), (0, 3.2, -1.3), (0, 0.5, 0))
        arm = ((1.0, 1.0, 1.6), (1.7, 2.0, -1.6), (0.3, 0, -0.8))
        claw = ((1.8, 1.5, 2.0), (2.0, 2.15, -3.0), (0, 0.15, -1.0))
        pincer = ((1.2, 0.55, 1.5), (2.0, 1.45, -3.3), (0, -0.25, -0.75))
        extra = []
    else:
        body, by = (3.2, 1.8, 3.2), 4.4
        leg_y, leg_x, leg_z = 4.2, 1.5, (-1.05, -0.3, 0.45, 1.2)
        upper, lower = (3.2, 0.5, 0.5), (0.5, 4.7, 0.5)
        eyes = ((1.8, 1.0, 0.7), (0, 5.3, -1.2), (0, 0.5, 0))
        arm = ((0.6, 0.6, 2.6), (1.2, 4.2, -1.5), (0.2, 0, -1.3))
        claw = ((0.9, 0.9, 1.4), (1.4, 4.25, -4.0), (0, 0.1, -0.7))
        pincer = ((0.6, 0.4, 1.1), (1.4, 3.8, -4.2), (0, -0.1, -0.55))
        extra = [("Rostrum", (0.8, 0.6, 1.0), (0, 4.8, -1.6), "Body", (0, 0, -0.5))]
    rig = [("Body", body, (0, by, 0), None, (0, 0, 0)),
           ("Eyes", eyes[0], eyes[1], "Body", eyes[2])] + extra
    for side, sd in (("L", -1), ("R", 1)):
        sz, j, o = arm
        rig.append(("Arm" + side, sz, (sd * j[0], j[1], j[2]), "Body", (sd * o[0], o[1], o[2])))
        sz, j, o = claw
        rig.append(("Claw" + side, sz, (sd * j[0], j[1], j[2]), "Arm" + side, (sd * o[0], o[1], o[2])))
        sz, j, o = pincer
        rig.append(("Pincer" + side, sz, (sd * j[0], j[1], j[2]), "Claw" + side, (sd * o[0], o[1], o[2])))
    legs = []
    for side, sd in (("L", -1), ("R", 1)):
        for n, z in enumerate(leg_z, 1):
            leg, foot = f"Leg{side}{n}", f"Foot{side}{n}"
            rig.append((leg, upper, (sd * leg_x, leg_y, z), "Body", (sd * upper[0] / 2, 0, 0)))
            rig.append((foot, lower, (sd * (leg_x + upper[0] - lower[0] / 2), leg_y, z), leg,
                        (0, -lower[1] / 2 + 0.3, 0)))
            legs.append((leg, foot, sd, n, len(leg_z)))
    return rig, legs


# ---------------------------------------------------------------------------------------------
# Pixel art. (i, j) = column from the viewer's left, row from the top. Side faces: the front (-Z)
# is on the viewer's left for "left" (-X) and on the right for "right" (+X). Top/bottom: row 0 = front.
# ---------------------------------------------------------------------------------------------
def paint(box, face, w, h, P, rnd):
    shell, shell2, under, dark, style = P["shell"], P["shell2"], P["under"], P["dark"], P["style"]
    px = [[shell] * w for _ in range(h)]

    def put(i, j, c):
        if 0 <= i < w and 0 <= j < h:
            px[j][i] = c

    def fill(c):
        for j in range(h):
            for i in range(w):
                px[j][i] = c

    def fi(i):  # column counted from the front on a side face
        return i if face == "left" else w - 1 - i

    def speckle(rate, protect=()):
        for j in range(h):
            for i in range(w):
                if px[j][i] in protect:
                    continue
                if rnd.random() < rate:
                    if style in ("nebula", "sprinkle"):
                        px[j][i] = rnd.choice(P["spots"])
                    else:
                        px[j][i] = P["spot"]

    side = face in ("left", "right")
    keep = set()  # pixels that skip the face shading (eyes)
    if box == "Body":
        if face == "bottom":
            fill(under)
            for j in range(1, h - 1):  # the belly flap down the middle
                put(w // 2, j, mul(under, 0.85))
                put(w // 2 - 1, j, mul(under, 0.85))
        else:
            fill(shell)
            if face == "top":
                for i in range(w):
                    put(i, 0, shell2)
                    put(i, h - 1, shell2)
                for j in range(h):
                    put(0, j, shell2)
                    put(w - 1, j, shell2)
                if style == "coconut":  # grooves across the shell
                    for j in range(2, h - 2):
                        put(w // 3, j, shell2)
                        put(w - 1 - w // 3, j, shell2)
                    for i in range(w // 3, w - w // 3):
                        put(i, h // 2, shell2)
                    speckle(0.05)
                elif style == "spider":  # knobbly bumps and a heart-shaped ridge
                    for j in range(2, h - 2):
                        put(w // 2, j, shell2)
                    speckle(0.12)
                    for _ in range(6):
                        put(rnd.randrange(1, w - 1), rnd.randrange(1, h - 1), dark)
                else:
                    speckle(0.12 if style == "sprinkle" else 0.09)
            else:
                split = max(1, int(h * 0.7))
                for j in range(split, h):
                    for i in range(w):
                        px[j][i] = under
                for i in range(w):
                    put(i, 0, shell2)
                    put(i, split - 1, mix(shell, shell2, 0.5))
                if style in ("nebula", "sprinkle", "spider"):
                    for j in range(1, split - 1):
                        for i in range(w):
                            if rnd.random() < 0.08:
                                px[j][i] = rnd.choice(P["spots"]) if "spots" in P else P["spot"]
                if face == "front":  # mouth: dark slot with little mouthparts
                    my = split
                    for i in range(w // 2 - 3, w // 2 + 3):
                        put(i, my, dark)
                        put(i, my - 1, dark if (i % 2) else under)
    elif box == "Eyes":
        fill(shell)
        if side:  # the eye: the top two rows of the stalk's end, dark with a glint at the top front
            for j in range(2):
                for i in range(w):
                    put(i, j, EYE)
            put(fi(0), 0, GLINT)
            keep.update((EYE, GLINT))
        elif face == "front":  # eye bulbs at both ends, a groove between
            for i in (0, w - 1):
                put(i, 0, shell2)
                put(i, 1, shell2)
            for i in range(2, w - 2):
                put(i, 0, mix(shell, shell2, 0.5))
        elif face == "top":
            for i in range(w):
                put(i, h - 1, shell2)
    elif box == "Rostrum":
        fill(shell2)
        if face in ("top", "bottom"):
            for i in range(w):
                put(i, 0, dark)
        elif side:
            put(fi(0), 0, dark)
            put(fi(0), h - 1, dark)
    elif box.startswith("Arm"):
        fill(under if face == "bottom" else shell)
        if face != "bottom":
            speckle(0.1 if style != "coconut" else 0.06)
    elif box.startswith("Claw"):
        fill(under if face == "bottom" else shell)
        if face == "front":  # shell with a dark tip along the top and a pale gap where the pincer meets
            for i in range(w):
                put(i, 0, dark)
                put(i, h - 1, under)
            for j in range(h):
                put(0, j, shell2)
                put(w - 1, j, shell2)
        elif face in ("top", "left", "right"):
            if face == "top":
                for i in range(w):
                    put(i, 0, dark)
            else:
                for j in range(h):
                    put(fi(0), j, dark if j < h // 2 else shell2)
            speckle(0.08, protect=(dark, mix(shell, dark, 0.5)))
            if face == "top" and style in ("coconut", "spider"):  # a pale knuckle stripe
                for i in range(w):
                    put(i, h - 1, under)
    elif box.startswith("Pincer"):
        fill(shell2)
        if face == "top":  # the biting edge, toothed
            fill(under)
            for j in range(h):
                if j % 2 == 0:
                    put(0, j, shell2)
                    put(w - 1, j, shell2)
        if face == "front":
            for i in range(w):
                put(i, h - 1, dark)
        elif side:
            put(fi(0), 0, dark)
            put(fi(0), h - 1, dark)
            put(fi(1), h - 1, dark)
    elif box.startswith("Leg"):
        fill(under if face == "bottom" else shell)
        if style == "spider" and face != "bottom":  # pale mottled bands along the long legs
            for i in range(w):
                if (i // 2) % 3 == 0:
                    for j in range(h):
                        if rnd.random() < 0.7:
                            put(i, j, P["spot"])
        elif style in ("nebula", "sprinkle"):
            speckle(0.1)
        if face in ("front", "back", "top", "bottom"):  # darker knee at the outer end
            put(w - 1 if box[3] == "R" else 0, 0, shell2)
    elif box.startswith("Foot"):
        fill(shell)
        if face == "bottom":
            fill(dark)
        else:
            for j in range(max(0, h - 2), h):
                for i in range(w):
                    put(i, j, dark)
            for i in range(w):
                put(i, 0, shell2)
            if style == "spider":
                for j in range(1, h - 2):
                    if (j // 2) % 3 == 0:
                        for i in range(w):
                            if rnd.random() < 0.7:
                                put(i, j, P["spot"])
            elif style in ("nebula", "sprinkle"):
                for j in range(1, h - 2):
                    for i in range(w):
                        if rnd.random() < 0.1:
                            put(i, j, rnd.choice(P["spots"]))
    shade = {"top": 1.08, "bottom": 0.8, "front": 0.95, "back": 0.9, "left": 0.9, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            c = px[j][i]
            if c in keep:
                continue
            px[j][i] = mul(c, shade * rnd.uniform(0.95, 1.05))
    return px


# ---------------------------------------------------------------------------------------------
# Animation (Roblox terms: CFrame.Angles at each joint; root = Body moved and turned).
#   Leg z turn: sd * a lifts the leg (sd = -1 left, +1 right). Leg y turn: -sd * a swings it back.
#   Foot z turn: sd * b kicks the foot out. Arm x: + raises the claw. Arm y: -sd * a spreads it out.
#   Pincer x: - opens the lower finger. Eyes x: - tips the eye stalks down.
# ---------------------------------------------------------------------------------------------
def make_clips(legs, spider):
    fan = 0.16 if not spider else 0.24  # front legs reach forward, back legs back
    rest_lift = 0.0 if not spider else 0.18  # spider crab knees ride high
    rest_foot = 0.12 if not spider else 0.32

    def base_leg(sd, n, count):
        mid = (count + 1) / 2
        return -sd * fan * (n - mid), rest_lift, rest_foot

    def arm(pose, raise_, spread, claw=0.0, pinch=0.0):
        for side, sd in (("L", -1), ("R", 1)):
            pose["Arm" + side] = (raise_, -sd * spread, 0)
            pose["Claw" + side] = (claw, 0, 0)
            pose["Pincer" + side] = (-pinch, 0, 0)

    def walk(t, amp=1.0, claws=0.0, snap=0.0):
        pose = {}
        for leg, foot, sd, n, count in legs:
            yaw0, lift0, foot0 = base_leg(sd, n, count)
            tri = (n % 2 == 0) != (sd > 0)
            ph = TAU * t + (math.pi if tri else 0.0)
            back = 0.32 * amp * math.sin(ph)
            lift = 0.32 * amp * max(0.0, -math.cos(ph))
            pose[leg] = (0, yaw0 - sd * back, sd * (lift0 + lift))
            pose[foot] = (0, 0, sd * (foot0 - 0.6 * lift))
        arm(pose, 0.15 + claws + 0.05 * amp * s(t, 0.5), 0.1 + 0.04 * s(t),
            -0.1 * claws, snap * (0.5 + 0.5 * s(2 * t)))
        pose["Eyes"] = (0, 0.08 * amp * s(t, 0.3), 0)
        root = (0.05 * amp * s(t, 1.0), 0.12 * amp * abs(s(t)), 0, 0.02 * amp * s(2 * t), 0.04 * amp * s(t), 0.04 * amp * s(t, 1.2))
        return pose, root

    def idle(t):
        pose, root = walk(0, 0)
        o = 0.5 + 0.5 * s(2 * t, -1.2)  # claws open and shut twice
        arm(pose, 0.15 + 0.06 * s(t), 0.12, 0, 0.35 * o)
        pose["Eyes"] = (0.05 * s(t, 0.5), 0.35 * s(t), 0)
        return pose, (0, 0.06 * s(2 * t), 0, 0, 0, 0)

    def sleep(t):
        pose = {}
        drop = 0.7 if not spider else 2.2
        for leg, foot, sd, n, count in legs:
            yaw0, lift0, foot0 = base_leg(sd, n, count)
            L = 1.7 if not spider else 3.2
            a = math.asin(min(0.95, drop / L))
            pose[leg] = (0, yaw0 * 1.3, sd * (lift0 + a))
            pose[foot] = (0, 0, sd * (foot0 + 0.25 - a))
        arm(pose, -0.2, -0.45, 0.25, 0)  # claws folded in front of the face
        pose["Eyes"] = (-0.45, 0, 0)
        return pose, (0, -drop + 0.05 * s(t), 0, -0.04, 0, 0)

    def wake(t):  # 1.4 s: rise out of the crouch, then a claws-up threat display with two snaps
        sp, sr = sleep(0)
        ip, ir = idle(0)
        k = smooth(t / 0.35)
        pose = mt.lerp_pose(sp, ip, k)
        root = [sr[i] + (ir[i] - sr[i]) * k for i in range(6)]
        if t > 0.3:
            w = min(1.0, (t - 0.3) / 0.6)
            up = math.sin(w * math.pi)
            arm(pose, 0.15 + 0.85 * up, 0.12 + 0.55 * up, -0.2 * up, 0.6 * up * (0.5 + 0.5 * math.cos(w * TAU * 2)))
            root[3] += 0.12 * up
            root[1] += 0.25 * up
        return pose, tuple(root)

    def attack(t):  # 1.0 s: rear up claws open, slam down and snap shut at 0.5, recover
        if t < 0.35:
            k = smooth(t / 0.35)
            raise_, pinch, pitch, z, y = 1.0 * k, 0.75 * k, 0.22 * k, 0.6 * k, 0.4 * k
        elif t < 0.5:
            k = smooth((t - 0.35) / 0.15)
            raise_, pinch, pitch, z, y = 1.0 - 1.35 * k, 0.75 * (1 - k), 0.22 - 0.34 * k, 0.6 - 2.8 * k, 0.4 - 0.5 * k
        else:
            k = smooth((t - 0.5) / 0.5)
            raise_, pinch, pitch, z, y = -0.35 * (1 - k) + 0.15 * k, 0.0, -0.12 * (1 - k), -2.2 * (1 - k), -0.1 * (1 - k)
        pose, _ = walk(0, 0)
        arm(pose, raise_, 0.3, -0.2 * max(0, raise_), pinch)
        return pose, (0, y, z, pitch, 0, 0)

    clips = [
        ("Swim", "cycle", 0.9, lambda t: walk(t)),
        ("Chase", "cycle", 0.5, lambda t: walk(t, 1.35, 0.45, 0.55)),
        ("Idle", "cycle", 3.0, idle),
        ("Sleep", "cycle", 4.0, sleep),
        ("Attack", "once", 1.0, attack),
        ("Wake", "once", 1.4, wake),
    ]
    return clips


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    mt.paint, mt.HIT, mt.PALETTES = paint, {"Attack": 0.5}, PALETTES
    mt.TEX_DIR = os.path.join(ROOT, "models", "crab_textures")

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

    built = {}  # variant -> (empty, objs, ranges)
    for kind, variants, clips_name in (("Crab", ("CoconutCrab", "NebulaCrab"), "CrabClips"),
                                       ("SpiderCrab", ("SpiderCrab", "SprinkleCrab"), "SpiderCrabClips")):
        rig, legs = make_rig(kind)
        mt.RIG, mt.RIGD = rig, {r[0]: r for r in rig}
        mt.BONES = [r[0] for r in rig if r[0] != "Body"]
        mt.CLIPS = make_clips(legs, kind == "SpiderCrab")
        first = None
        for v in variants:
            e, objs = mt.build_variant(v, PALETTES[v])
            export(e, os.path.join(ROOT, "models", v + ".glb"))
            rest = {n: o.location.copy() for n, o in objs.items()}
            ranges = mt.key_clips(objs, rest)
            built[v] = (e, objs, ranges)
            if first is None:
                first = (objs, rest, ranges)
        objs, rest, ranges = first
        clips = mt.sample_clips(objs, rest, ranges)
        mt.write_clips(clips, clips_name, [
            "-- Written by assets/blender/make_crabs.py from assets/blender/Crabs.blend: don't edit by hand.",
            f"-- The {kind} box-mob rig ({', '.join(variants)}: same boxes, other textures).",
            "-- Eyes = the eye-stalk bar (eyes on its left/right faces). Pincer = the claw's lower finger.",
        ])

    # previews
    cam = mt.setup_render()
    prev = os.path.join(ROOT, "previews")
    sc = bpy.context.scene
    place = {"CoconutCrab": (-15, 2.0), "NebulaCrab": (-5, 2.0), "SpiderCrab": (6, 2.2), "SprinkleCrab": (18, 2.2)}
    names = {"CoconutCrab": "Coconut Crab", "NebulaCrab": "Nebula Crab", "SpiderCrab": "Japanese Spider Crab",
             "SprinkleCrab": "Sprinkle Crab"}
    r = built["CoconutCrab"][2]
    sc.frame_set(r["Swim"][0] + 7)
    for v, (x, k) in place.items():
        e = built[v][0]
        e.location = mt.R2B(x, 0, 0)
        e.scale = (k / 2, k / 2, k / 2)
        e.rotation_euler = (0, 0, math.radians(-30))
        mt.label(names[v], (x, -1.6, -8), 1.0)
    mt.look(cam, (2, 24, -56), (2, 2.5, 0))
    mt.render(os.path.join(prev, "Crabs_Lineup.png"), 1800, 800)

    # pose sheet: Coconut Crab (top) and Japanese Spider Crab (bottom)
    for o in bpy.data.objects:
        if o.name.startswith("L_"):
            o.hide_render = True
    files = []
    moments = [("Swim", 0.25), ("Chase", 0.3), ("Idle", 0.2), ("Attack", 0.3), ("Sleep", 0.0), ("Wake", 0.55)]
    for v in ("CoconutCrab", "SpiderCrab"):
        for w, (e, _, _) in built.items():
            for o in [e] + list(e.children_recursive):
                o.hide_render = w != v
        e, objs, ranges = built[v]
        e.location = mt.R2B(0, 0, 0)
        e.scale = (1, 1, 1)
        e.rotation_euler = (0, 0, 0)
        for name, frac in moments:
            start, count, secs, kind = ranges[name]
            sc.frame_set(start + int(frac * (count - 1)))
            t = mt.label(name, (0, -1.8, -7), 1.2)
            if v == "CoconutCrab":
                mt.look(cam, (-14, 9, -14), (0, 2.0, 0))
            else:
                mt.look(cam, (-18, 13, -18), (0, 3.2, 0))
            f = os.path.join(prev, f"_pose_{v}_{name}.png")
            mt.render(f, 560, 420)
            t.hide_render = True
            files.append(f)
    try:
        import numpy as np
        tiles = []
        for f in files:
            im = bpy.data.images.load(f)
            tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
        rows = [np.concatenate(tiles[i * 6:(i + 1) * 6], axis=1) for i in range(2)]
        sheet = np.concatenate([rows[1], rows[0]], axis=0)  # Blender images are bottom-up
        out = bpy.data.images.new("PoseSheet", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.ravel().tolist()
        out.filepath_raw = os.path.join(prev, "Crabs_Poses.png")
        out.file_format = "PNG"
        out.save()
        for f in files:
            os.remove(f)
        print("SHEET", out.filepath_raw)
    except Exception as e:
        print("POSE SHEET FAILED", e)

    for o in bpy.data.objects:
        o.hide_render = False
    for v, (x, k) in place.items():
        built[v][0].location = mt.R2B(x, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Crabs.blend"))
    print("SAVED")


main()
