"""Character emotes for the mini-games, keyed on an R15 block rig and exported as Motor6D Transforms.

    blender -b -P assets/blender/make_minigame_anims.py

Saves assets/blender/MiniGameAnims.blend (one armature "R15", every emote one after another on the
timeline, markers "R15:<Emote>"), renders assets/previews/MiniGameEmotes.png and writes
src/shared/BlenderAnims.luau.

Rig proportions come from ElementalCombatLibrary/Tools/anim/rig.py; the posing follows its style
guide: an anticipation key before every big move, overshoot past the pose, then a settle.

Angles are degrees about Roblox axes in the parent part's space (x = right, y = up, faces -z):
  shoulder (0, 0, +a) raises the right arm out sideways (left arm: -a); (+a, 0, 0) raises it forward
  hip (+a, 0, 0) swings the leg forward; knee (-a, 0, 0) bends it; waist (-a, 0, 0) leans forward
  (0, +a, 0) turns left.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mglib as L

bpy = L.bpy
L.reset()
arm = L.build_r15("R15")
CLIPS = []


def clip(name, start, end, loop, upper=False):
    CLIPS.append({"name": name, "start": start, "end": end, "loop": loop, "upper": upper})
    bpy.context.scene.timeline_markers.new(f"R15:{name}", frame=start)


def P(frame, **joints):
    L.pose(arm, frame, joints)


L.pose(arm, 0, {})  # rest

# ---------------------------------------------------------------------------
# Victory (loop): crouch, leap with both fists up, land, two fist pumps
# ---------------------------------------------------------------------------
s = 10
STAND = dict(RightShoulder=(0, 0, 10), LeftShoulder=(0, 0, -10))
P(s, **STAND)
P(s + 6, RootPos=(0, -0.55, 0), RightHip=(38, 0, 0), LeftHip=(38, 0, 0), RightKnee=(-65, 0, 0), LeftKnee=(-65, 0, 0), RightAnkle=(27, 0, 0), LeftAnkle=(27, 0, 0), Waist=(-18, 0, 0), RightShoulder=(-35, 0, 18), LeftShoulder=(-35, 0, -18), RightElbow=(25, 0, 0), LeftElbow=(25, 0, 0))
P(s + 12, RootPos=(0, 2.3, 0), RightHip=(55, 0, 6), LeftHip=(48, 0, -6), RightKnee=(-85, 0, 0), LeftKnee=(-75, 0, 0), Waist=(10, 0, 0), Neck=(16, 0, 0), RightShoulder=(0, 0, 158), LeftShoulder=(0, 0, -158), RightElbow=(12, 0, 0), LeftElbow=(12, 0, 0))
P(s + 18, RootPos=(0, 0.9, 0), RightHip=(22, 0, 0), LeftHip=(18, 0, 0), RightKnee=(-30, 0, 0), LeftKnee=(-26, 0, 0), Waist=(6, 0, 0), Neck=(10, 0, 0), RightShoulder=(0, 0, 150), LeftShoulder=(0, 0, -150))
P(s + 22, RootPos=(0, -0.6, 0), RightHip=(42, 0, 0), LeftHip=(42, 0, 0), RightKnee=(-72, 0, 0), LeftKnee=(-72, 0, 0), RightAnkle=(30, 0, 0), LeftAnkle=(30, 0, 0), Waist=(-12, 0, 0), RightShoulder=(0, 0, 138), LeftShoulder=(0, 0, -138))
P(s + 28, RightShoulder=(0, 0, 168), RightElbow=(30, 0, 0), LeftShoulder=(0, 0, -40), LeftElbow=(0, 0, -70), Neck=(8, 8, 0))
P(s + 32, RootPos=(0, -0.15, 0), RightHip=(10, 0, 0), LeftHip=(10, 0, 0), RightKnee=(-18, 0, 0), LeftKnee=(-18, 0, 0), RightShoulder=(45, 0, 105), RightElbow=(115, 0, 0), LeftShoulder=(0, 0, -40), LeftElbow=(0, 0, -70), Waist=(-10, -8, 0), Neck=(-6, 8, 0))
P(s + 37, RightShoulder=(0, 0, 168), RightElbow=(25, 0, 0), LeftShoulder=(0, 0, -40), LeftElbow=(0, 0, -70), Neck=(10, 8, 0))
P(s + 42, RootPos=(0, -0.15, 0), RightHip=(10, 0, 0), LeftHip=(10, 0, 0), RightKnee=(-18, 0, 0), LeftKnee=(-18, 0, 0), RightShoulder=(45, 0, 105), RightElbow=(115, 0, 0), LeftShoulder=(0, 0, -40), LeftElbow=(0, 0, -70), Waist=(-10, -8, 0), Neck=(-6, 8, 0))
P(s + 48, **STAND)
clip("Victory", s, s + 48, True)

# ---------------------------------------------------------------------------
# Cheer (loop): clapping with a little bounce
# ---------------------------------------------------------------------------
s = 80
APART = dict(RightShoulder=(62, 0, 28), LeftShoulder=(62, 0, -28), RightElbow=(48, 0, 0), LeftElbow=(48, 0, 0))
CLAP = dict(RightShoulder=(68, 0, 4), LeftShoulder=(68, 0, -4), RightElbow=(62, 0, 0), LeftElbow=(62, 0, 0))
BOUNCE = dict(RootPos=(0, -0.25, 0), RightHip=(12, 0, 0), LeftHip=(12, 0, 0), RightKnee=(-24, 0, 0), LeftKnee=(-24, 0, 0), RightAnkle=(12, 0, 0), LeftAnkle=(12, 0, 0))
P(s, Neck=(6, 0, 0), Waist=(0, 5, 0), **APART)
P(s + 6, Neck=(-6, 0, 0), Waist=(-4, 0, 0), **CLAP, **BOUNCE)
P(s + 12, RootPos=(0, 0.18, 0), Neck=(6, 0, 0), Waist=(0, -5, 0), **APART)
P(s + 18, Neck=(-6, 0, 0), Waist=(-4, 0, 0), **CLAP, **BOUNCE)
P(s + 24, Neck=(6, 0, 0), Waist=(0, 5, 0), **APART)
clip("Cheer", s, s + 24, True)

# ---------------------------------------------------------------------------
# Dizzy (loop): head and hips going round in circles, arms dangling
# ---------------------------------------------------------------------------
s = 130
KNEES = dict(RightHip=(14, 0, 0), LeftHip=(14, 0, 0), RightKnee=(-22, 0, 0), LeftKnee=(-22, 0, 0))
ring = [(0, 9), (9, 0), (0, -9), (-9, 0)]
for i in range(5):
    rx, rz = ring[i % 4]
    P(s + i * 10, RootPos=(rz * 0.025, -0.2, rx * 0.02), Waist=(rx, 0, rz), Neck=(-rx * 1.8, 0, -rz * 1.8),
      RightShoulder=(-rx * 1.5, 0, 22 + rz), LeftShoulder=(-rx * 1.5, 0, -22 + rz), RightElbow=(20, 0, 0), LeftElbow=(20, 0, 0), **KNEES)
clip("Dizzy", s, s + 40, True)

# ---------------------------------------------------------------------------
# PearlCarry (loop, upper body): the pearl held up over the head with both hands
# ---------------------------------------------------------------------------
s = 190
P(s, Waist=(6, 0, 0), Neck=(12, 0, 0), RightShoulder=(0, 0, 146), LeftShoulder=(0, 0, -146), RightElbow=(0, 0, -58), LeftElbow=(0, 0, 58))
P(s + 15, Waist=(3, 0, 0), Neck=(8, 0, 0), RightShoulder=(0, 0, 152), LeftShoulder=(0, 0, -152), RightElbow=(0, 0, -50), LeftElbow=(0, 0, 50))
P(s + 30, Waist=(6, 0, 0), Neck=(12, 0, 0), RightShoulder=(0, 0, 146), LeftShoulder=(0, 0, -146), RightElbow=(0, 0, -58), LeftElbow=(0, 0, 58))
clip("PearlCarry", s, s + 30, True, upper=True)

# ---------------------------------------------------------------------------
# Flip (once): front flip off a jump pad
# ---------------------------------------------------------------------------
s = 240
TUCK = dict(RightHip=(95, 0, 0), LeftHip=(95, 0, 0), RightKnee=(-125, 0, 0), LeftKnee=(-125, 0, 0), RightShoulder=(75, 0, 12), LeftShoulder=(75, 0, -12), RightElbow=(70, 0, 0), LeftElbow=(70, 0, 0), Neck=(-20, 0, 0))
P(s, RootPos=(0, 0.3, 0), RightShoulder=(0, 0, 150), LeftShoulder=(0, 0, -150))
P(s + 4, RootPos=(0, 1.4, 0), Root=(-90, 0, 0), **TUCK)
P(s + 8, RootPos=(0, 2.0, 0), Root=(-180, 0, 0), **TUCK)
P(s + 12, RootPos=(0, 1.5, 0), Root=(-270, 0, 0), **TUCK)
P(s + 16, RootPos=(0, 0.5, 0), Root=(-360, 0, 0), RightHip=(30, 0, 0), LeftHip=(30, 0, 0), RightKnee=(-40, 0, 0), LeftKnee=(-40, 0, 0), RightShoulder=(0, 0, 85), LeftShoulder=(0, 0, -85))
P(s + 22, Root=(-360, 0, 0))
clip("Flip", s, s + 22, False)

# ---------------------------------------------------------------------------
# PowerUp (once): grab it, double-biceps flex
# ---------------------------------------------------------------------------
s = 290
P(s)
P(s + 5, RootPos=(0, -0.35, 0), RightHip=(18, 0, 0), LeftHip=(18, 0, 0), RightKnee=(-34, 0, 0), LeftKnee=(-34, 0, 0), RightAnkle=(16, 0, 0), LeftAnkle=(16, 0, 0), Waist=(-14, 0, 0), RightShoulder=(25, 0, 30), LeftShoulder=(25, 0, -30), RightElbow=(95, 0, 0), LeftElbow=(95, 0, 0))
FLEX = dict(Waist=(9, 0, 0), Neck=(12, 0, 0), RightShoulder=(0, 0, 92), LeftShoulder=(0, 0, -92), RightElbow=(0, 0, 96), LeftElbow=(0, 0, -96))
P(s + 10, RootPos=(0, 0.35, 0), **FLEX)
P(s + 14, RootPos=(0, 0.2, 0), **FLEX)
P(s + 18, RootPos=(0, 0.25, 0), Waist=(10, 6, 0), Neck=(12, 10, 0), RightShoulder=(0, 0, 96), LeftShoulder=(0, 0, -90), RightElbow=(0, 0, 102), LeftElbow=(0, 0, -92))
P(s + 26)
clip("PowerUp", s, s + 26, False)

# ---------------------------------------------------------------------------
# Flail (loop): falling, arms windmilling, legs kicking
# ---------------------------------------------------------------------------
s = 340
P(s, Waist=(10, 0, 0), Neck=(18, 0, 0), RightShoulder=(0, 0, 155), LeftShoulder=(0, 0, -100), RightHip=(35, 0, 0), LeftHip=(-15, 0, 0), RightKnee=(-40, 0, 0), LeftKnee=(-10, 0, 0))
P(s + 4, Waist=(8, 0, 0), Neck=(18, 0, 0), RightShoulder=(70, 0, 120), LeftShoulder=(-60, 0, -130), RightHip=(10, 0, 0), LeftHip=(10, 0, 0), RightKnee=(-25, 0, 0), LeftKnee=(-25, 0, 0))
P(s + 8, Waist=(10, 0, 0), Neck=(18, 0, 0), RightShoulder=(0, 0, 100), LeftShoulder=(0, 0, -155), RightHip=(-15, 0, 0), LeftHip=(35, 0, 0), RightKnee=(-10, 0, 0), LeftKnee=(-40, 0, 0))
P(s + 12, Waist=(8, 0, 0), Neck=(18, 0, 0), RightShoulder=(-60, 0, 130), LeftShoulder=(70, 0, -120), RightHip=(10, 0, 0), LeftHip=(10, 0, 0), RightKnee=(-25, 0, 0), LeftKnee=(-25, 0, 0))
P(s + 16, Waist=(10, 0, 0), Neck=(18, 0, 0), RightShoulder=(0, 0, 155), LeftShoulder=(0, 0, -100), RightHip=(35, 0, 0), LeftHip=(-15, 0, 0), RightKnee=(-40, 0, 0), LeftKnee=(-10, 0, 0))
clip("Flail", s, s + 16, True)

arm["clips"] = json.dumps(CLIPS)
sc = bpy.context.scene
sc.frame_end = 360
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(L.HERE, "MiniGameAnims.blend"))
L.export_anims(arm, CLIPS, os.path.join(L.GAME, "src", "shared", "BlenderAnims.luau"))

# preview sheet: 4 moments of every emote, front 3/4 view
prev = os.path.join(L.GAME, "assets", "previews")
cam = L.setup_render((360, 420))
L.aim(cam, (0, 0, 3.2), (-6.5, -11, 5.5), ortho=8.5)
files = []
for c in CLIPS:
    n = c["end"] - c["start"]
    for k in range(4):
        f = c["start"] + round(n * k / 4)
        p = os.path.join(prev, f"emote_{len(files):02d}.png")
        L.render(p, f)
        files.append(p)
print("FRAMES", len(files))
print("DONE")
