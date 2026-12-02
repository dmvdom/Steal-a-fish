# Captain Clamjaw (Boss Lagoon's first boss) as a blocky box-mob, in the approved turtle style.
# A giant hermit crab wearing a sunken ship's bow as its shell: portholes down the shell sides are
# its cannons, glowing barnacles cover its big right claw (the weak spot), and in phase 2 the
# cracked shell (the "Cracks" box, shown by the client) spins like a top.
# Our own design. Reuses make_turtle.py's box-mob helpers, like make_nessie.py. One headless run:
#   - 20 boxes, each its own object pivoted at its joint (Body is the root), pixel textures
#     upscaled with nearest neighbour; sizes match the greybox in Games/Boss.luau (same reach)
#   - clips keyed in Blender on one timeline, sampled out to src/shared/ClamjawClips.luau:
#       loops: Idle, Walk, Stuck (claw stuck in the sand), Spin (phase 2), Dizzy
#       once:  Slam (Hit 1.3 s), Cannon (Hit 1.05 s), Summon, Crack, Hurt, Defeat
#   - assets/models/Clamjaw.glb, previews assets/previews/Clamjaw_BeforeAfter.png + Clamjaw_Poses.png
#
#   blender --background --factory-startup --python make_clamjaw.py -- "<assets folder>"
import bpy, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_turtle as mt  # noqa: E402

ROOT = mt.ROOT
s, smooth, mul, mix = mt.s, mt.smooth, mt.mul, mt.mix

PAL = {
    "red": (215, 85, 45), "red_l": (255, 150, 100), "red_d": (150, 50, 30),
    "wood": (130, 85, 50), "wood_d": (90, 58, 34), "wood_l": (170, 120, 75),
    "brass": (230, 180, 70), "glass": (40, 45, 60), "algae": (80, 140, 80),
    "glow": (120, 255, 215), "barn": (230, 225, 205), "ember": (255, 140, 50),
    "eye": (250, 250, 245), "pupil": (15, 15, 20),
}

LEGS = []
for side, sname in ((-1, "L"), (1, "R")):
    for k, zz in enumerate((-2.5, 0.5, 3.5)):
        LEGS.append((f"Leg{sname}{k + 1}", side, zz))

RIG = [
    # name        size                 joint                  parent     centre offset
    ("Body",      (9.0, 3.6, 9.0),     (0, 4.2, 0),           None,      (0, 0, 0)),
    ("Head",      (6.0, 2.4, 2.4),     (0, 4.4, -4.5),        "Body",    (0, 0.4, -1.2)),
    ("Shell",     (11.0, 8.0, 10.0),   (0, 5.8, 2.5),         "Body",    (0, 4.0, 0)),
    ("Bow",       (7.5, 5.0, 3.0),     (0, 10.0, -2.5),       "Shell",   (0, 2.0, -1.0)),
    ("Mast",      (1.0, 3.2, 1.0),     (0, 13.8, 3.5),        "Shell",   (0, 1.6, 0)),
    ("Cracks",    (10.2, 6.6, 0.4),    (0, 5.8, 2.5),         "Shell",   (0, 4.0, 5.2)),
    ("StalkL",    (0.7, 3.0, 0.7),     (-1.8, 5.8, -6.0),     "Head",    (0, 1.5, 0)),
    ("StalkR",    (0.7, 3.0, 0.7),     (1.8, 5.8, -6.0),      "Head",    (0, 1.5, 0)),
    ("EyeL",      (1.4, 1.4, 1.4),     (-1.8, 8.6, -6.0),     "StalkL",  (0, 0.5, 0)),
    ("EyeR",      (1.4, 1.4, 1.4),     (1.8, 8.6, -6.0),      "StalkR",  (0, 0.5, 0)),
    ("ClawR",     (4.6, 3.6, 5.6),     (4.8, 4.0, -4.5),      "Body",    (1.8, -0.6, -3.0)),
    ("ClawRTip",  (4.0, 1.4, 4.6),     (6.6, 5.0, -5.4),      "ClawR",   (0, 0.6, -2.3)),
    ("ClawL",     (3.0, 2.4, 3.6),     (-4.6, 4.0, -4.5),     "Body",    (-1.6, -0.6, -2.0)),
    ("ClawLTip",  (2.6, 1.0, 3.0),     (-6.2, 4.6, -5.0),     "ClawL",   (0, 0.4, -1.5)),
] + [(name, (1.3, 3.8, 1.3), (side * 4.5, 3.6, zz), "Body", (side * 0.9, -1.8, 0)) for name, side, zz in LEGS]

LEG_NAMES = [l[0] for l in LEGS]
BONES = [r[0] for r in RIG if r[0] != "Body"]


# ---------------------------------------------------------------------------------------------
# Pixel art
# ---------------------------------------------------------------------------------------------
def paint(box, face, w, h, P, rnd):
    red, red_l, red_d = P["red"], P["red_l"], P["red_d"]
    wood, wood_d, wood_l = P["wood"], P["wood_d"], P["wood_l"]
    px = [[red] * w for _ in range(h)]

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

    def planks(horizontal=True):
        fill(wood)
        for j in range(h):
            for i in range(w):
                a, b = (j, i) if horizontal else (i, j)
                if a % 3 == 2:
                    px[j][i] = wood_d  # gap between planks
                elif (b + 5 * (a // 3)) % 9 == 0:
                    px[j][i] = wood_d  # staggered butt joints
                elif rnd.random() < 0.06:
                    px[j][i] = wood_l
        spots(P["algae"], 0.025)

    def porthole(ci, cj):
        for dj in range(-2, 3):
            for di in range(-2, 3):
                d = abs(di) + abs(dj)
                if d <= 3:
                    put(ci + di, cj + dj, P["brass"] if (d >= 2 or abs(di) == 2 or abs(dj) == 2) else P["glass"])
        put(ci - 1, cj - 1, (120, 140, 170))  # glint

    def barnacles(n, glow=True):
        for _ in range(n):
            ci, cj = rnd.randrange(w), rnd.randrange(h)
            put(ci, cj, P["barn"])
            put(ci + 1, cj, P["barn"])
            put(ci, cj + 1, P["barn"])
            put(ci + 1, cj + 1, P["glow"] if glow else mul(P["barn"], 0.7))

    if box == "Body":
        if face == "bottom":
            fill(red_l)
            for j in range(h):
                for i in range(w):
                    if j % 4 == 0:
                        px[j][i] = mul(red_l, 0.85)
        else:
            for j in range(h):
                for i in range(w):
                    if j % 4 == 3:
                        px[j][i] = red_d  # body segments
            spots(mul(red, 0.85), 0.08)
    elif box == "Head":
        spots(red_d, 0.06)
        if face == "front":
            mid = w // 2
            for j in range(h // 2, h):  # mandibles and mouth
                for i in range(mid - 3, mid + 3):
                    put(i, j, red_d)
            for i in range(mid - 3, mid + 3, 2):
                put(i, h - 1, P["barn"])
            put(mid - 5, h - 2, red_l)
            put(mid + 4, h - 2, red_l)
        elif face == "bottom":
            fill(red_l)
    elif box in ("Shell", "Bow"):
        planks(horizontal=True)
        if box == "Shell" and face in ("left", "right"):
            cj = int(h * 0.55)
            for k in range(3):
                porthole(int(w * (0.2 + 0.3 * k)), cj)  # the cannons
            for i in range(w):
                put(i, 1, P["brass"] if i % 2 == 0 else wood_d)  # brass rail along the top
        if box == "Shell" and face == "top":
            for j in range(h):  # deck planks run front to back
                for i in range(w):
                    px[j][i] = wood_d if i % 3 == 2 else (wood_l if rnd.random() < 0.05 else wood)
            for i in range(w):
                put(i, 0, P["brass"])
                put(i, h - 1, P["brass"])
            barnacles(4, glow=False)
        if box == "Shell" and face == "bottom":
            fill(red_d)
        if box == "Bow" and face == "front":
            mid = w // 2
            for j in range(h):  # the prow: a gold stripe and a painted anchor
                put(mid, j, P["brass"])
            for i in range(w):
                put(i, 1, P["brass"])
            aj = h // 2
            for di in range(-2, 3):
                put(mid + di, aj + 2, P["glass"])
            for dj in range(-1, 3):
                put(mid, aj + dj, P["glass"])
            put(mid - 1, aj - 1, P["glass"])
            put(mid + 1, aj - 1, P["glass"])
        barnacles(3, glow=False)
    elif box == "Mast":
        fill(wood_d)
        for j in range(0, h, 4):
            for i in range(w):
                put(i, j, P["barn"])  # rope rings
        if face == "top":
            fill(wood_l)  # snapped-off top
            put(w // 2, h // 2, wood)
    elif box == "Cracks":
        planks(horizontal=True)
        # glowing cracks wander down from the top
        for start in (w // 5, w // 2, 4 * w // 5):
            i = start
            for j in range(h):
                put(i, j, P["ember"])
                put(i, j + 1, mul(P["ember"], 0.7))
                i += rnd.choice((-1, 0, 0, 1))
    elif box.startswith("Stalk"):
        for j in range(0, h, 3):
            for i in range(w):
                put(i, j, red_d)
    elif box.startswith("Eye"):
        fill(P["eye"])
        if face in ("front", "left", "right", "top"):
            ci = w // 2 if face in ("front", "top") else (w - 2 if face == "right" else 1)
            for dj in (0, 1):
                for di in (0, 1):
                    put(ci - 1 + di, h // 2 - 1 + dj, P["pupil"])
        if face == "back":
            fill(mul(P["eye"], 0.85))
    elif box.startswith("Claw"):
        big = box.startswith("ClawR")
        if face == "bottom":
            fill(red_l)
        else:
            spots(red_d, 0.05)
        if box.endswith("Tip"):
            fill(red_l if face != "top" else red)
            if face in ("front", "left", "right", "bottom"):
                for i in range(0, w, 2):
                    put(i, h - 1, P["barn"])  # serrated pincer edge
        elif face in ("front",):
            for i in range(w):
                put(i, 0, red_d)
        if big and face in ("top", "right", "front", "left"):
            barnacles(7 if face == "top" else 4)  # the glowing weak spot
    else:  # legs
        for j in range(h):
            for i in range(w):
                if j % 4 == 0:
                    px[j][i] = red_d
        if face == "bottom":
            fill(red_d)
        for i in range(w):
            put(i, h - 1, mul(red_d, 0.7))
            put(i, h - 2, red_d)
    shade = {"top": 1.08, "bottom": 0.78, "front": 0.95, "back": 0.9, "left": 0.88, "right": 0.92}[face]
    for j in range(h):
        for i in range(w):
            px[j][i] = mul(px[j][i], shade * rnd.uniform(0.94, 1.06))
    return px


# ---------------------------------------------------------------------------------------------
# Poses: CFrame.Angles(x, y, z) at each joint against its parent; Root = Body move (x, y, z) then
# turn. +x on a claw lifts its front; +x on a leg swings its foot back; side * +z lifts a leg out.
# ---------------------------------------------------------------------------------------------
def legs(t, amp, lift=0.0, splay=0.0):
    pose = {}
    for name, side, zz in LEGS:
        k = int(name[-1]) - 1
        ph = (k % 2) * math.pi + (0 if side < 0 else math.pi)  # alternate like a real crab
        pose[name] = (0.35 * amp * s(t, ph), 0, side * (0.25 + splay + lift * max(0.0, s(t, ph + math.pi / 2)) * amp))
    return pose


def base_pose(t, amp=0.3):
    pose = legs(t, amp * 0.3)
    pose.update({
        "Head": (0.03 * s(t), 0, 0),
        "StalkL": (0.1 * s(t, 0.5), 0, 0.15 + 0.08 * s(t)),
        "StalkR": (0.1 * s(t, 1.5), 0, -0.15 - 0.08 * s(t, 0.7)),
        "EyeL": (0, 0.2 * s(t, 0.3), 0), "EyeR": (0, 0.2 * s(t, 1.1), 0),
        "ClawR": (0.12 + 0.06 * s(t), -0.1, 0), "ClawRTip": (0.12 + 0.1 * max(0, s(t, 2)), 0, 0),
        "ClawL": (0.1 + 0.08 * s(t, 1), 0.1, 0), "ClawLTip": (0.1 + 0.15 * max(0, s(t * 2)), 0, 0),
        "Shell": (0, 0, 0.015 * s(t)), "Bow": (0, 0, 0), "Mast": (0.04 * s(t, 1), 0, 0.05 * s(t)), "Cracks": (0, 0, 0),
    })
    return pose


def idle_pose(t):
    return base_pose(t), (0, 0.18 * s(t), 0, 0.015 * s(t, 1), 0, 0)


def walk_pose(t):
    pose = base_pose(t * 2)
    pose.update(legs(t, 1.0, lift=0.5))
    pose["ClawR"] = (0.25 + 0.08 * s(t, 1), -0.15, 0)
    pose["ClawL"] = (0.2 + 0.1 * s(t, 2), 0.15, 0)
    pose["Shell"] = (0, 0, 0.04 * s(t))
    pose["Mast"] = (0, 0, 0.12 * s(t, -0.6))
    return pose, (0.15 * s(t), 0.3 * abs(s(t)), 0, 0, 0.04 * s(t), 0.03 * s(t))


SLAM_UP, SLAM_DOWN = 1.25, -0.4


def slam_pose(t):  # 1.3 s: raise the big claw high, then smash it down at 1.3 s (the clip's end)
    T = t * 1.3
    pose = base_pose(0.25, 0.2)
    if T < 1.05:
        k = smooth(T / 1.05)
        claw, tip, lean, z, y = SLAM_UP * k, 0.6 * k, 0.18 * k, 0.4 * k, 0.6 * k
        shake = 0.04 * s(T * 6) * k
    else:
        k = smooth((T - 1.05) / 0.25)
        claw, tip, lean, z, y = SLAM_UP + (SLAM_DOWN - SLAM_UP) * k, 0.6 - 0.6 * k, 0.18 - 0.3 * k, 0.4 - 1.6 * k, 0.6 - 0.9 * k
        shake = 0
    pose["ClawR"] = (claw, -0.15 + shake, 0)
    pose["ClawRTip"] = (tip, 0, 0)
    pose["ClawL"] = (0.35, 0.3, 0)
    pose["StalkL"] = (-0.25, 0, 0.3)
    pose["StalkR"] = (-0.25, 0, -0.3)
    pose.update(legs(0.0, 0.0, splay=0.15))
    return pose, (0, y, z, lean, -0.12, 0)


def stuck_pose(t):  # the claw is wedged in the sand: tug, tug, tug (barnacles out)
    pose = base_pose(t, 0.4)
    tug = max(0.0, s(t * 2))
    pose["ClawR"] = (SLAM_DOWN + 0.1 * tug, -0.15 + 0.05 * s(t * 2, 1), 0)
    pose["ClawRTip"] = (0.05 * tug, 0, 0)
    pose["ClawL"] = (0.6 + 0.3 * s(t * 4), 0.4, 0.2 * s(t * 4))  # flails the small claw
    pose["ClawLTip"] = (0.4 + 0.3 * s(t * 8), 0, 0)
    pose["StalkL"] = (-0.3, 0.3 * s(t * 3), 0.4 + 0.2 * s(t * 3))
    pose["StalkR"] = (-0.3, -0.3 * s(t * 3, 1), -0.4 - 0.2 * s(t * 3, 1))
    pose.update(legs(t * 3, 0.9, lift=0.6, splay=0.1))
    return pose, (0.1 * s(t * 3), -0.3 + 0.15 * tug, -1.2 + 0.4 * tug, -0.12 + 0.05 * tug, -0.12, 0.04 * s(t * 3))


def cannon_pose(t):  # 1.5 s: brace, the portholes fire at 1.05 s (shell kicks), settle
    T = t * 1.5
    pose = base_pose(0.25, 0.2)
    brace = smooth(min(1.0, T / 0.6))
    kick = math.exp(-((T - 1.05) / 0.12) ** 2) if T > 0.9 else 0.0
    pose["ClawR"] = (0.5 * brace, -0.4 * brace, 0)
    pose["ClawL"] = (0.5 * brace, 0.4 * brace, 0)
    pose["Shell"] = (-0.12 * kick, 0, 0.06 * kick * s(T * 10))
    pose["Mast"] = (-0.3 * kick, 0, 0.2 * kick)
    pose["StalkL"] = (-0.6 * kick - 0.1 * brace, 0, 0.3)
    pose["StalkR"] = (-0.6 * kick - 0.1 * brace, 0, -0.3)
    pose.update(legs(0.0, 0.0, splay=0.2 * brace))
    return pose, (0, -0.4 * brace - 0.5 * kick, 0.6 * kick, -0.05 * kick, 0, 0)


def summon_pose(t):  # 1.6 s: both claws up, clack clack clack (the thief crabs come running)
    T = t * 1.6
    pose = base_pose(t, 0.3)
    up = smooth(min(1.0, T / 0.4)) * smooth(min(1.0, (1.6 - T) / 0.4))
    clack = max(0.0, s(T * 4))
    pose["ClawR"] = (1.1 * up, -0.5 * up, 0.2 * up)
    pose["ClawRTip"] = (0.5 * clack * up, 0, 0)
    pose["ClawL"] = (1.1 * up, 0.5 * up, -0.2 * up)
    pose["ClawLTip"] = (0.6 * clack * up, 0, 0)
    pose["StalkL"] = (0.3 * up, 0, 0.35)
    pose["StalkR"] = (0.3 * up, 0, -0.35)
    return pose, (0, 0.8 * up + 0.2 * clack * up, 0, 0.08 * up, 0, 0)


def crack_pose(t):  # 1.8 s: shudder, rear up as the shell splits, slam back down
    T = t * 1.8
    pose = base_pose(0.25, 0.2)
    shud = (1 - smooth(min(1.0, T / 0.8))) * s(T * 9)
    rear = math.sin(min(1.0, max(0.0, (T - 0.6) / 0.9)) * math.pi)
    pose["Shell"] = (0.08 * shud - 0.1 * rear, 0, 0.08 * shud)
    pose["Mast"] = (0.3 * rear, 0, 0.3 * shud)
    pose["ClawR"] = (0.9 * rear, -0.6 * rear, 0)
    pose["ClawL"] = (0.9 * rear, 0.6 * rear, 0)
    pose["ClawRTip"] = (0.5 * rear, 0, 0)
    pose["ClawLTip"] = (0.5 * rear, 0, 0)
    pose["StalkL"] = (0.4 * rear, 0, 0.5 * rear + 0.1)
    pose["StalkR"] = (0.4 * rear, 0, -0.5 * rear - 0.1)
    pose.update(legs(T, 0.5 * (1 - rear), splay=0.2 * rear))
    return pose, (0.15 * shud, 1.5 * rear, 0.5 * rear, 0.3 * rear, 0, 0.04 * shud)


def spin_pose(t):  # tucked up tight; the server spins the whole crab like a top
    pose = {n: (0, 0, side * 1.2) for n, side, zz in LEGS}
    pose.update({
        "Head": (0, 0, 0), "Shell": (0, 0, 0.03 * s(t)), "Bow": (0, 0, 0), "Mast": (0, 0, 0.15 * s(t * 2)), "Cracks": (0, 0, 0),
        "StalkL": (-1.3, 0, 0.2), "StalkR": (-1.3, 0, -0.2), "EyeL": (0, 0, 0), "EyeR": (0, 0, 0),
        "ClawR": (0.3, 0.9, 0), "ClawRTip": (0, 0, 0), "ClawL": (0.3, -0.9, 0), "ClawLTip": (0, 0, 0),
    })
    return pose, (0, -0.9 + 0.1 * s(t * 2), 0, 0, 0, 0.05 * s(t))


def dizzy_pose(t):  # wobbling, eyes rolling, barnacles on its back glowing (weak spot)
    pose = base_pose(t, 0.2)
    pose.update(legs(t, 0.4, splay=0.35))
    pose["StalkL"] = (0.3 * s(t * 2), 0, 0.4 + 0.3 * math.cos(math.tau * t * 2))
    pose["StalkR"] = (0.3 * s(t * 2, math.pi), 0, -0.4 - 0.3 * math.cos(math.tau * t * 2 + math.pi))
    pose["EyeL"] = (0, 2.0 * s(t), 0)
    pose["EyeR"] = (0, -2.0 * s(t), 0)
    pose["ClawR"] = (-0.3, -0.2, 0.15 * s(t))
    pose["ClawL"] = (-0.3, 0.2, -0.15 * s(t))
    return pose, (0.3 * s(t), -0.4, 0.3 * math.cos(math.tau * t), 0.06 * math.cos(math.tau * t), 0.1 * s(t), 0.1 * s(t))


def hurt_pose(t):  # 0.6 s: flinch back with the eyes squeezed down
    k = math.sin(min(1.0, t) * math.pi)
    pose = base_pose(0.25, 0.2)
    pose["StalkL"] = (-1.0 * k, 0, 0.2)
    pose["StalkR"] = (-1.0 * k, 0, -0.2)
    pose["ClawR"] = (0.6 * k, -0.3 * k, 0)
    pose["ClawL"] = (0.6 * k, 0.3 * k, 0)
    pose["ClawRTip"] = (0.5 * k, 0, 0)
    pose["ClawLTip"] = (0.5 * k, 0, 0)
    return pose, (0, 0.5 * k, 1.0 * k, 0.15 * k, 0, 0.05 * k)


def defeat_pose(t):  # 2.0 s: totters, flops down flat, legs splay, eyes droop (holds the end)
    T = t * 2.0
    tot = (1 - smooth(min(1.0, T / 0.9))) * s(T * 3)
    k = smooth(max(0.0, (T - 0.6) / 1.0))
    pose = {n: (0, 0, side * (0.25 + 1.0 * k)) for n, side, zz in LEGS}
    pose.update({
        "Head": (-0.15 * k, 0, 0), "Shell": (0, 0, 0.08 * k), "Bow": (0, 0, 0), "Mast": (0.2 * k, 0, 0.5 * k), "Cracks": (0, 0, 0),
        "StalkL": (-1.1 * k, 0, 0.4 + 0.2 * k), "StalkR": (-1.1 * k, 0, -0.4 - 0.2 * k),
        "EyeL": (0, 0, 0), "EyeR": (0, 0, 0),
        "ClawR": (-0.5 * k, -0.4 * k, 0.3 * k), "ClawRTip": (0.4 * k, 0, 0),
        "ClawL": (-0.5 * k, 0.4 * k, -0.3 * k), "ClawLTip": (0.4 * k, 0, 0),
    })
    return pose, (0.3 * tot, -2.2 * k, 0, 0.05 * tot, 0, 0.12 * tot + 0.15 * k)


CLIPS = [
    ("Idle", "cycle", 3.0, idle_pose),
    ("Walk", "cycle", 0.8, walk_pose),
    ("Stuck", "cycle", 1.0, stuck_pose),
    ("Spin", "cycle", 1.0, spin_pose),
    ("Dizzy", "cycle", 2.0, dizzy_pose),
    ("Slam", "once", 1.3, slam_pose),
    ("Cannon", "once", 1.5, cannon_pose),
    ("Summon", "once", 1.6, summon_pose),
    ("Crack", "once", 1.8, crack_pose),
    ("Hurt", "once", 0.6, hurt_pose),
    ("Defeat", "once", 2.0, defeat_pose),
]
HIT = {"Slam": 1.3, "Cannon": 1.05}


# the greybox (Games/Boss.luau clamjawBody) for the before/after picture
def build_greybox():
    boxes = []  # (centre, size, colour)
    for side in (-1, 1):
        for zz in (-3, 0, 3):
            boxes.append(((side * 5.4, 1.7, zz), (1.3, 3.4, 1.3), PAL["red"]))
        boxes.append(((side * 2, 7.5, -5.4), (0.6, 3, 0.6), PAL["red"]))
        boxes.append(((side * 2, 9.4, -5.4), (1.5, 1.5, 1.5), (255, 255, 255)))
        boxes.append(((side * 6.6, 3.2, -7.6), (4.2, 3.4, 5.2), PAL["red"]))
        boxes.append(((side * 6.6, 5.3, -7.8), (3.6, 1.2, 4.4), PAL["red_l"]))
    boxes += [((0, 4.2, 0), (9, 3.6, 9), PAL["red"]), ((0, 9.8, 2), (11, 8, 12), PAL["wood"]),
              ((0, 9.6, -5.5), (7.5, 7.5, 4), PAL["wood"]), ((0, 14, 2), (11.4, 0.8, 12.4), PAL["wood_d"]),
              ((0, 9.8, 0), (1.2, 8.4, 16.2), PAL["wood_d"])]
    import bmesh
    from mathutils import Matrix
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


def main():
    mt.RIG, mt.RIGD = RIG, {r[0]: r for r in RIG}
    mt.paint, mt.BONES, mt.CLIPS, mt.HIT = paint, BONES, CLIPS, HIT
    mt.PALETTES = {"Clamjaw": PAL}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    empty, objs = mt.build_variant("Clamjaw", PAL)
    rest = {n: o.location.copy() for n, o in objs.items()}
    bpy.ops.object.select_all(action="DESELECT")
    for o in [empty] + list(empty.children_recursive):
        o.select_set(True)
    glb = os.path.join(ROOT, "models", "Clamjaw.glb")
    kw = dict(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", glb)

    ranges = mt.key_clips(objs, rest)
    clips = mt.sample_clips(objs, rest, ranges)
    mt.write_clips(clips, "ClamjawClips", [
        "-- Written by assets/blender/make_clamjaw.py from assets/blender/Clamjaw.blend: don't edit by hand.",
        "-- Captain Clamjaw, Boss Lagoon's first boss, as a box-mob (client/ClamjawMob plays it on the greybox's",
        "-- Core). Same format as TurtleClips. Slam.Hit / Cannon.Hit = when the claw lands / the portholes fire.",
        "-- The Cracks box is the phase-2 cracked shell: the client hides it until the fight's phase 2.",
    ])

    cam = mt.setup_render()
    prev = os.path.join(ROOT, "previews")
    old = build_greybox()
    old.location = mt.R2B(13, 0, 0)
    empty.location = mt.R2B(-13, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(35))
    bpy.context.scene.frame_set(ranges["Idle"][0] + 10)
    mt.label("BEFORE: greybox", (13, -2.5, -10), 1.8)
    mt.label("AFTER: box-mob boss", (-13, -2.5, -10), 1.8)
    mt.look(cam, (0, 16, -62), (0, 6, 0))
    mt.render(os.path.join(prev, "Clamjaw_BeforeAfter.png"), 1600, 800)

    for o in bpy.data.objects:
        if o.name.startswith("L_") or o.name == "OldSprite":
            o.hide_render = True
    empty.location = mt.R2B(0, 0, 0)
    empty.rotation_euler = (0, 0, math.radians(-35))
    moments = [("Idle", 0.25), ("Walk", 0.3), ("Slam", 0.75), ("Stuck", 0.3), ("Cannon", 0.7), ("Summon", 0.45),
               ("Crack", 0.55), ("Spin", 0.0), ("Defeat", 1.0)]
    files = []
    for name, frac in moments:
        start, count, secs, kind = ranges[name]
        bpy.context.scene.frame_set(start + int(frac * (count - 1)))
        objs["Cracks"].hide_render = name not in ("Crack", "Spin", "Defeat")
        t = mt.label(name, (0, -2.5, -10), 2.4)
        mt.look(cam, (-30, 16, -34), (0, 6.0, 0))
        f = os.path.join(prev, f"_pose_{name}.png")
        mt.render(f, 640, 480)
        t.hide_render = True
        files.append(f)
    objs["Cracks"].hide_render = False
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
    rows = [np.concatenate(tiles[i:i + 3], axis=1) for i in (0, 3, 6)]
    sheet = np.concatenate(rows[::-1], axis=0)  # Blender rows are bottom-up
    out = bpy.data.images.new("ClamjawPoses", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(prev, "Clamjaw_Poses.png")
    out.file_format = "PNG"
    out.save()
    for f in files:
        os.remove(f)
    print("SHEET", out.filepath_raw)

    for o in bpy.data.objects:
        o.hide_render = False
    empty.rotation_euler = (0, 0, 0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Clamjaw.blend"))
    print("SAVED")


main()
