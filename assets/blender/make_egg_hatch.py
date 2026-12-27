# Egg acting: every move the egg and the newborn creature make is keyed here on Blender objects, sampled
# back out at 30 frames a second and written for the game.
#   sh assets/blender/run.sh make_egg_hatch.py            everything
#   sh assets/blender/run.sh make_egg_hatch.py quick      clips + a small strip only (no .blend)
#   ... only=Cute,Rise                                    draws only these rows (never writes the .luau)
# Writes src/shared/HatchClips.luau (played by client/Roll.luau, client/EggLife.luau, client/HatchPanel.luau),
#        assets/blender/EggHatch.blend and assets/previews/mobs/EggHatch_strip.png
#
# SPACE: Roblox terms. The camera stands at -Z and looks at +Z, +Y is up. Egg: moves are in egg heights,
# the pivot is the spot it stands on. Creature: X / Y are shares of the screen's height from its middle
# (+X = right on the screen; while it climbs, Up = 1, Y + 0.22 is where its nose is), Size 1 = as big as its hero shot.
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJECT = os.path.dirname(ROOT)
STRIP = os.path.join(ROOT, "previews", "mobs", "EggHatch_strip.png")


def sheet(folder):
    """second half, run with plain python (Blender's own has no Pillow): puts the tiles together"""
    from PIL import Image, ImageDraw, ImageFont
    rows = json.load(open(os.path.join(folder, "rows.json")))
    w, h, side = rows["w"], rows["h"], 200
    cols = max(len(r["tiles"]) for r in rows["rows"])
    im = Image.new("RGB", (side + cols * w, len(rows["rows"]) * h), (12, 28, 54))
    d = ImageDraw.Draw(im)
    big, small = ImageFont.truetype("arialbd.ttf", 19), ImageFont.truetype("arial.ttf", 13)
    for j, r in enumerate(rows["rows"]):
        d.text((10, j * h + 12), r["name"], font=big, fill=(255, 226, 120))
        d.multiline_text((10, j * h + 38), r["note"], font=small, fill=(200, 222, 240))
        for i, (f, label) in enumerate(r["tiles"]):
            im.paste(Image.open(f).convert("RGB"), (side + i * w, j * h))
            d.text((side + i * w + 6, j * h + h - 19), label, font=small, fill="white", stroke_width=2, stroke_fill=(8, 20, 40))
        d.line((0, j * h, im.width, j * h), fill=(60, 100, 140))
    im.save(STRIP)
    print(STRIP, im.size)


if len(sys.argv) > 2 and sys.argv[1] == "sheet":
    sheet(sys.argv[2])
    sys.exit()

import bpy, bmesh, shutil, struct, subprocess, tempfile
import numpy as np
from mathutils import Vector, Matrix, Quaternion

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "quick" in ARGS
ONLY = next((a[5:].split(",") for a in ARGS if a.startswith("only=")), None)
FPS = 30
TAU = math.tau
M = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox -> Blender
MI = M.inverted()

# ------------------------------------------------------------------------------------------------ keys
# "into" = how the move arrives at a key: name = (interpolation, easing) of the stretch before it
INTO = {
    "ease": ("SINE", "EASE_IN_OUT"), "lin": ("LINEAR", "AUTO"), "fall": ("QUAD", "EASE_IN"), "rise": ("QUAD", "EASE_OUT"),
    "snap": ("CUBIC", "EASE_OUT"), "wind": ("CUBIC", "EASE_IN"), "back": ("BACK", "EASE_OUT"), "whip": ("CUBIC", "EASE_IN_OUT"),
}
EGG = ("X", "H", "Tall", "Wide", "Pitch", "Yaw", "Roll", "Glow", "Shiver")
SWIM = ("X", "Y", "Size", "Up", "Face", "Spin", "Turn", "Speed")


def wide(tall):
    """how wide an egg gets when it is squashed: it keeps its volume"""
    return 1 / math.sqrt(1 + tall) - 1


class Clip:
    def __init__(self, name, frames, kind="egg", loop=False, **events):
        self.name, self.frames, self.kind, self.loop, self.ev = name, frames, kind, loop, events
        self.K = {}
        self.lands, self.beats = [], []

    def k(self, ch, f, v, into="ease"):
        """one key. Keys of a channel have to come in order: two moves may never fight over it"""
        L = self.K.setdefault(ch, [])
        if L and f <= L[-1][0]:
            assert f == L[-1][0] and abs(v - L[-1][1]) < 1e-6, f"{self.name}.{ch}: key at {f} after {L[-1][0]}"
            return
        assert f <= self.frames, f"{self.name}.{ch}: key at {f} is past the end ({self.frames})"
        L.append((f, v, into))

    def keys(self, ch, *steps):
        for s in steps:
            self.k(ch, *s)

    def tall(self, f, v, into="ease"):
        self.k("Tall", f, v, into)
        self.k("Wide", f, wide(v), into)

    # ------------------------------------------------ the egg's vocabulary
    def drop(self, f, top=1.9, force=1.0, settle=True):
        """falls in stretched, hits the ground at frame f, flattens, springs back past its shape and settles"""
        self.keys("H", (0, top), (f, 0, "fall"))
        self.tall(0, 0.04)
        self.tall(f, 0.17, "fall")
        self.lands.append((f, force))
        self.tall(f + 2, -0.30 * force, "snap")
        if settle:
            self.tall(f + 5, 0.12 * force)
            self.tall(f + 8, -0.045 * force)
            self.tall(f + 11, 0)

    def bounce(self, f0, f1, high):
        """springs straight back up out of the landing squash"""
        self.keys("H", (f0, 0), ((f0 + f1) / 2, high, "rise"), (f1, 0, "fall"))
        self.tall(f0 + 2, 0.12, "snap")
        self.tall(f1, 0.07)

    def hop(self, f0, f1, high, twist=0.0, crouch=3):
        """crouch, spring off at f0, touch down at f1 (a crack() or a stamp follows on that frame)"""
        if crouch and f0 - crouch - 1 > self.K["Tall"][-1][0]:
            self.tall(f0 - crouch - 1, 0)
        self.tall(f0 - 1, -0.17)
        self.tall(f0 + 1, 0.15, "snap")
        self.tall(round((f0 + f1) / 2), 0.02)
        self.tall(f1, 0.12, "fall")
        self.keys("H", (f0, 0), ((f0 + f1) / 2, high, "rise"), (f1, 0, "fall"))
        if twist:
            y = self.last("Yaw")
            self.keys("Yaw", (f0 - 2, y), (f0, y - twist * 0.12), (f1, y + twist, "rise"))

    def last(self, ch):
        return self.K[ch][-1][1] if self.K.get(ch) else 0.0

    def crack(self, f, side, force, wind=3, settle=True, landing=False, short=False):
        """something kicks the shell from inside at frame f. The hit frame is the furthest pose: the game
        holds it for a moment while the cracks appear, then the egg swings back past its middle and settles
        (short = the next move takes over after half a swing)"""
        self.ev.setdefault("Cracks", []).append(f)
        r, p = 0.23 * force * side, -0.13 * force
        roll = self.K.get("Roll", [(0, 0)])[-1][0]
        if wind > 1 and roll < f - wind:
            self.k("Roll", f - wind, self.last("Roll"))
        self.keys("Roll", (f - 1, -r * 0.35), (f, r, "lin"), (f + 3, -r * 0.55, "whip"))
        self.keys("Pitch", *([(f - wind, 0)] if self.K.get("Pitch", [(-1, 0)])[-1][0] < f - wind else []), (f, p, "lin"), (f + 3, -p * 0.5, "whip"))
        self.keys("X", *([(f - 1, 0)] if self.K.get("X", [(-1, 0)])[-1][0] < f - 1 else []), (f, -r * 0.16, "lin"), (f + 3, 0 if short or f + 9 >= self.frames else r * 0.07, "whip"))
        if not short and f + 9 < self.frames:
            self.keys("Roll", (f + 6, r * 0.24, "whip"), (f + 9, 0))
            self.keys("Pitch", (f + 6, 0))
            self.keys("X", (f + 6, 0))
        if landing:  # it comes down on this frame and is squashed flat right after
            self.lands.append((f, force))
            self.tall(f + 1, -0.24 * force, "lin")
        else:
            if wind > 1 and self.K["Tall"][-1][0] < f - wind:
                self.tall(f - wind, 0)
            if self.K["Tall"][-1][0] < f - 1:
                self.tall(f - 1, -0.09 * force)
            self.tall(f, 0.15 * force, "lin")
            self.tall(f + 2, -0.17 * force, "snap")
        if settle and not (short and len(self.ev["Cracks"]) == 3):
            self.tall(f + 4, 0.08 * force)
            self.tall(f + 6, -0.025 * force)
            if not short:
                self.tall(f + 8, 0)

    def pop(self, f, puff):
        """a quick egg goes straight from its last recoil into the bulge"""
        self.keys("Roll", (f, 0))
        self.keys("Pitch", (f, 0))
        self.k("Tall", f, puff * 1.3, "wind")
        self.k("Wide", f, puff, "wind")

    def glance(self, f0, f1, to=0.55, tilt=0.10):
        """looks one way, waits, looks the other way: a little lean goes with it, like a tilted head"""
        n = f1 - f0
        y = self.last("Yaw")
        self.keys("Yaw", (f0, y), (f0 + n * 0.10, y - to * 0.12), (f0 + n * 0.34, y + to, "back"), (f0 + n * 0.50, y + to * 0.96), (f0 + n * 0.76, y - to * 0.7, "whip"), (f0 + n * 0.86, y - to * 0.68), (f1, y))
        self.keys("Roll", (f0, 0), (f0 + n * 0.34, tilt), (f0 + n * 0.50, tilt * 0.92), (f0 + n * 0.76, -tilt * 0.8, "whip"), (f1, 0))

    def heart(self, f, amt, glow=1.0, dim=0.2):
        """a double beat from inside: the whole shell swells, not only up"""
        self.beats.append(f)
        for at, k, g in ((0, 0, None), (2, 1, 1.0), (4, 0.1, 0.45), (6, 0.62, 0.8), (9, 0, 0.3)):
            into = "snap" if at in (2, 6) else "ease"
            self.k("Tall", f + at, amt * k, into)
            self.k("Wide", f + at, amt * k * 0.8, into)
            self.k("Glow", f + at, self.last("Glow") if g is None else max(dim, glow * g), into)

    def swell(self, f0, f1, puff):
        """the last breath in: pulls itself together, then bulges until it gives"""
        m = f0 + max(2, round((f1 - f0) * 0.4))
        if self.K["Tall"][-1][0] < f0:
            self.tall(f0, self.last("Tall"))
        self.tall(m, -0.2)
        self.k("Tall", f1, puff * 1.25, "wind")
        self.k("Wide", f1, puff, "wind")
        if self.K["Glow"][-1][0] < f0:
            self.k("Glow", f0, self.last("Glow"))
        self.k("Glow", f1, 1.0, "wind")
        for ch in ("Roll", "Pitch"):  # upright when it goes
            if self.K[ch][-1][0] < f1:
                self.k(ch, f1, 0)


def eggs():
    """one performance per rarity, quick and cute first, long and strange last"""
    out = []

    c = Clip("Cute", 34, Land=8, Burst=34)  # Common: plops in, bounces, two hiccups, pop
    c.keys("Shiver", (0, 0), (15, 0), (29, 0.35), (34, 0.9))
    c.keys("Glow", (0, 0), (15, 0.1), (28, 0.4), (34, 1, "wind"))
    c.drop(8, force=0.9, settle=False)
    c.bounce(10, 15, 0.13)
    c.crack(15, 1, 0.8, wind=2, landing=True, short=True)
    c.keys("H", (22, 0), (24, 0.05, "rise"), (26, 0, "fall"))
    c.crack(22, -1, 0.95, wind=1, short=True)
    c.crack(29, 1, 1.1, wind=1, short=True)
    c.pop(34, 0.13)
    out.append(c)

    c = Clip("Perky", 38, Land=8, Burst=38)  # Uncommon: lands, spins on the spot, hiccups, pop
    c.keys("Shiver", (0, 0), (16, 0), (33, 0.4), (38, 1))
    c.keys("Glow", (0, 0), (16, 0.1), (31, 0.45), (38, 1, "wind"))
    c.keys("Yaw", (0, 0), (9, 0), (10, -0.15), (17, 1.0, "rise"), (23, 0))
    c.drop(8, force=0.95, settle=False)
    c.bounce(10, 16, 0.17)
    c.crack(16, -1, 0.85, wind=2, landing=True, short=True)
    c.crack(25, 1, 1.0, wind=1, short=True)
    c.crack(33, -1, 1.15, wind=1, short=True)
    c.pop(38, 0.14)
    out.append(c)

    c = Clip("Eager", 57, Land=9, Burst=57)  # Rare: cannot wait, jumps round and lands the second crack
    c.keys("Shiver", (0, 0), (20, 0), (34, 0.2), (49, 0.65), (57, 1))
    c.keys("Glow", (0, 0), (20, 0.15), (36, 0.3))
    c.drop(9)
    c.crack(21, 1, 0.9, wind=2)
    c.hop(31, 38, 0.24, twist=1.2, crouch=1)
    c.crack(38, -1, 1.05, wind=1, landing=True)
    c.k("Yaw", 46, 0)
    c.crack(50, 1, 1.2, wind=2, settle=False)
    c.swell(52, 57, 0.15)
    out.append(c)

    c = Clip("Bold", 72, Land=10, Burst=72)  # Epic: looks round, stomps, a heart starts to beat
    c.keys("Shiver", (0, 0), (24, 0), (42, 0.2), (64, 0.7), (72, 1.05))
    c.keys("Glow", (0, 0), (24, 0.2), (40, 0.3))
    c.drop(10, force=1.05)
    c.keys("Yaw", (0, 0), (11, 0), (13, -0.08), (18, 0.5, "back"), (21, 0.48), (27, 0, "whip"))
    c.crack(24, 1, 0.95, wind=2)
    c.hop(34, 42, 0.28, crouch=1)
    c.crack(42, -1, 1.15, wind=1, landing=True)
    c.heart(51, 0.06)
    c.crack(64, 1, 1.3, wind=3, settle=False)
    c.swell(66, 72, 0.16)
    out.append(c)

    c = Clip("Royal", 87, Land=11, Burst=87)  # Legendary: heavy, slow, sure of itself
    c.keys("Shiver", (0, 0), (30, 0), (47, 0.2), (78, 0.8), (87, 1.1))
    c.keys("Glow", (0, 0), (30, 0.2), (46, 0.35))
    c.drop(11, force=1.15)
    c.keys("Yaw", (0, 0), (12, 0), (15, -0.1), (22, 0.6, "back"), (26, 0.58), (33, 0, "whip"))
    c.crack(29, 1, 1.0, wind=3)
    c.hop(40, 47, 0.2, crouch=2)
    c.crack(47, -1, 1.25, wind=1, landing=True)
    c.heart(56, 0.055)
    c.heart(66, 0.085)
    c.crack(79, 1, 1.4, wind=3, settle=False)
    c.swell(81, 87, 0.18)
    out.append(c)

    def limp(c, f, thump, burst, roll):
        """the fake-out: the light goes, it sags to one side and is still... one thump, then it blows"""
        c.ev["Still"], c.ev["Thump"] = f, thump
        c.tall(f + 4, -0.10, "ease")
        c.tall(f + 8, -0.06)
        c.tall(thump - 1, -0.07)
        c.keys("Roll", (f, 0), (f + 6, roll, "ease"), (thump - 1, roll * 1.1), (thump, -roll * 1.2, "lin"), (thump + 4, roll * 0.5, "whip"), (thump + 7, 0))
        c.tall(thump, 0.16, "lin")
        c.keys("H", (thump, 0), (thump + 3, 0.12, "rise"), (thump + 6, 0, "fall"))
        c.lands.append((thump + 6, 0.8))
        c.tall(thump + 3, 0.05)
        c.tall(thump + 6, 0.06)
        c.keys("Glow", (f, 0.6), (f + 2, 0, "snap"), (thump - 1, 0), (thump, 0.5, "lin"), (thump + 5, 0.15))
        c.keys("Shiver", (f, 1.0), (f + 1, 0, "lin"), (thump + 6, 0), (burst, 1.3, "wind"))
        c.swell(thump + 7, burst, 0.2)

    c = Clip("Fierce", 122, Land=11, Burst=122)  # Mythic: angry, stamps twice, then plays dead
    c.keys("Shiver", (0, 0), (26, 0.1), (48, 0.35), (84, 0.9))
    c.keys("Glow", (0, 0), (26, 0.25), (49, 0.4))
    c.drop(11, force=1.2)
    c.crack(26, -1, 1.15, wind=3)
    c.hop(36, 42, 0.17, crouch=1)
    c.lands.append((42, 0.9))
    c.tall(43, -0.2, "lin")
    c.hop(45, 52, 0.3, crouch=0)
    c.crack(52, 1, 1.35, wind=1, landing=True)
    c.heart(61, 0.06)
    c.heart(71, 0.10)
    c.crack(84, -1, 1.5, wind=3)
    c.keys("Glow", (84, 0.6))
    c.tall(94, 0)
    limp(c, 95, 108, 122, 0.13)
    out.append(c)

    c = Clip("Ancient", 135, Land=11, Burst=135)  # Secret: rises off the ground, turns once, comes down like a hammer
    c.keys("Shiver", (0, 0), (28, 0), (50, 0.25), (86, 0.8), (89, 1.0))
    c.keys("Glow", (0, 0), (28, 0.3), (51, 0.4))
    c.drop(11, force=1.25)
    c.keys("Yaw", (0, 0), (12, 0), (15, -0.12), (22, 0.7, "back"), (25, 0.68), (34, -0.5, "whip"), (38, -0.48), (47, 0))
    c.crack(28, 1, 1.05, wind=2)
    c.crack(48, -1, 1.25, wind=3)
    c.keys("H", (57, 0), (62, 0.04), (74, 0.2, "ease"), (84, 0.23), (88, 0, "fall"))
    c.keys("Yaw", (58, 0), (86, TAU, "whip"), (89, TAU))
    c.heart(61, 0.07)
    c.heart(72, 0.10)
    c.tall(84, 0.05)
    c.tall(88, 0.16, "fall")
    c.crack(88, 1, 1.5, wind=2, landing=True)
    c.keys("Glow", (89, 0.6))
    c.tall(101, 0)
    limp(c, 102, 121, 135, -0.14)
    out.append(c)
    return out


def swims():
    """the newborn: Up = nose to the surface, Face = nose to the camera, Spin = roll round its own length,
    Turn = heading. All at 0 with Size 1 it is in its hero pose. Word = the rarity slams in, Out = it leaves the shell"""
    a = Clip("Pop", 27, "swim", Word=5, Out=5, Shell=9)  # Common, Uncommon
    a.keys("Y", (0, -0.26), (5, 0.04, "snap"), (9, 0.14, "rise"), (15, 0.0), (20, -0.025), (27, 0))
    a.keys("Size", (0, 0.4), (5, 0.7, "snap"), (10, 0.95), (15, 1.0), (20, 1.07), (27, 1))
    a.keys("Up", (0, 1), (7, 1), (15, 0.08, "whip"), (20, 0))
    a.keys("Face", (0, 0), (8, 0), (15, 0.86, "whip"), (17, 0.86), (27, 0, "ease"))
    a.keys("Spin", (0, -0.5), (9, 0.35), (16, 0))
    a.keys("Speed", (0, 9), (15, 8), (27, 3.4))

    b = Clip("Leap", 42, "swim", Word=16, Out=16, Shell=21)  # Rare, Epic, Legendary: peeks out first
    b.keys("Y", (0, -0.28), (5, -0.05, "back"), (11, -0.055), (14, -0.19), (18, 0.13, "snap"), (22, 0.18, "rise"), (29, 0.0), (34, -0.03), (42, 0))
    b.keys("Size", (0, 0.36), (5, 0.55, "back"), (12, 0.55), (14, 0.5), (18, 0.9, "snap"), (23, 0.97), (29, 1.04), (34, 1.08), (42, 1))
    b.keys("Up", (0, 1), (20, 1), (29, 0.06, "whip"), (34, 0))
    b.keys("Face", (0, 0), (21, 0), (29, 0.95, "whip"), (32, 0.93), (42, 0, "ease"))
    b.keys("Spin", (0, 0), (3, 0), (6, 0.75, "back"), (8, 0.72), (11, -0.6, "whip"), (14, 0), (22, 0.6), (29, 0))
    b.keys("Speed", (0, 3), (13, 3), (16, 10), (29, 8), (42, 3.4))

    c = Clip("Rise", 62, "swim", Word=20, Out=20, Shell=27)  # Mythic, Secret: a slow look, a lap, then at you
    c.keys("Y", (0, -0.28), (7, -0.05, "back"), (15, -0.05), (18, -0.19), (22, 0.13, "snap"), (27, 0.18, "rise"), (36, 0.08), (47, 0.0), (52, -0.035), (62, 0))
    c.keys("X", (0, 0), (22, 0), (28, 0.2, "ease"), (35, 0.0, "ease"), (41, -0.17, "ease"), (48, 0, "ease"))
    c.keys("Size", (0, 0.34), (7, 0.55, "back"), (15, 0.56), (18, 0.5), (22, 0.85, "snap"), (28, 0.8), (35, 0.62), (41, 0.8), (48, 1.06), (53, 1.09), (62, 1))
    c.keys("Up", (0, 1), (23, 1), (31, 0.15, "whip"), (40, 0))
    c.keys("Turn", (0, 0), (24, 0), (44, TAU, "ease"))
    c.keys("Face", (0, 0), (40, 0), (48, 0.97, "whip"), (51, 0.95), (62, 0, "ease"))
    c.keys("Spin", (0, 0), (4, 0), (8, 0.8, "back"), (11, 0.77), (15, -0.7, "whip"), (18, 0), (30, TAU, "ease"), (31, TAU))
    c.keys("Speed", (0, 3), (17, 3), (20, 10), (48, 8.5), (62, 3.4))
    return [a, b, c]


def worlds():
    """eggs in the hatcheries. Idle is always on; the others are laid over it"""
    i = Clip("Idle", 120, loop=True)
    for f, v in ((0, 0), (30, 0.018), (60, 0), (90, 0.018), (120, 0)):
        i.k("Tall", f, v)
        i.k("Wide", f, -v * 0.55)
    i.keys("Roll", (0, -0.014), (60, 0.014), (120, -0.014))
    i.keys("Glow", (0, 0), (30, 0.25), (60, 0), (90, 0.25), (120, 0))

    g = Clip("Glance", 44)
    g.glance(0, 44, to=0.5, tilt=0.085)
    g.tall(0, 0)
    g.tall(15, 0.03)
    g.tall(33, 0.03)
    g.tall(44, 0)

    s = Clip("Shake", 27)  # nearly there: a kick from inside
    s.keys("Roll", (0, 0), (2, -0.05), (4, 0.17, "lin"), (7, -0.13, "whip"), (10, 0.10, "whip"), (13, -0.07, "whip"), (17, 0.045, "whip"), (21, -0.02), (27, 0))
    s.keys("Pitch", (0, 0), (4, -0.06), (8, 0.05, "whip"), (13, 0))
    s.keys("H", (0, 0), (3, 0), (5.5, 0.045, "rise"), (8, 0, "fall"))
    s.tall(0, 0)
    s.tall(2, -0.05)
    s.tall(4, 0.05, "lin")
    s.tall(8, 0.02)
    s.tall(10, -0.05, "snap")
    s.tall(14, 0.02)
    s.tall(19, 0)
    s.keys("Glow", (0, 0), (4, 1, "lin"), (12, 0.35), (16, 0.7), (27, 0))
    s.lands.append((8, 0.4))

    r = Clip("Ready", 78, loop=True)  # READY: hop, bigger hop with a twist, a wiggle, a breath
    r.tall(0, 0)
    r.tall(5, -0.13)
    r.tall(7, 0.1, "snap")
    r.tall(11, 0.01)
    r.tall(15, 0.08, "fall")
    r.tall(17, -0.17, "snap")
    r.tall(21, -0.12)
    r.tall(23, 0.13, "snap")
    r.tall(28, 0.0)
    r.tall(33, 0.1, "fall")
    r.tall(35, -0.2, "snap")
    r.tall(39, 0.08)
    r.tall(43, -0.03)
    r.tall(47, 0)
    r.keys("H", (0, 0), (6, 0), (10.5, 0.10, "rise"), (15, 0, "fall"), (22, 0), (27.5, 0.17, "rise"), (33, 0, "fall"), (78, 0))
    r.keys("Yaw", (0, 0), (20, 0), (22, -0.1), (33, 0.55, "rise"), (44, 0.55), (54, 0, "whip"), (78, 0))
    r.keys("Roll", (0, 0), (6, 0), (10, 0.07), (15, 0), (33, 0), (36, -0.1, "snap"), (39, 0.09, "whip"), (42, -0.06, "whip"), (46, 0.03, "whip"), (50, 0), (78, 0))
    r.keys("Glow", (0, 0.4), (15, 1, "wind"), (22, 0.5), (33, 1, "wind"), (50, 0.4), (58, 0.7), (62, 0.45), (66, 0.7), (78, 0.4))
    r.lands += [(15, 0.6), (33, 1.0)]
    return [i, g, s, r]


# ------------------------------------------------------------------------------- Blender: key, then sample
def props_of(kind):
    return ("Glow", "Shiver") if kind == "egg" else ("Size", "Up", "Face", "Spin", "Turn", "Speed")


def make_rig(name, kind):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_mode = "YZX"  # = the game's CFrame.Angles(pitch, yaw, roll) with Blender's axes
    for p in props_of(kind):
        o[p] = 0.0
    return o


def path_of(kind, ch):
    """channel -> (data path, index, sign)"""
    if kind == "egg":
        return {"X": ("location", 0, 1), "H": ("location", 2, 1), "Tall": ("scale", 2, 1), "Wide": ("scale", 0, 1),
                "Pitch": ("rotation_euler", 0, 1), "Yaw": ("rotation_euler", 2, 1), "Roll": ("rotation_euler", 1, -1)}.get(ch) or (f'["{ch}"]', -1, 1)
    return {"X": ("location", 0, 1), "Y": ("location", 2, 1)}.get(ch) or (f'["{ch}"]', -1, 1)


def curves_of(action):
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out


def key_clip(rig, clip):
    """puts the clip's keys on the rig as one Blender action"""
    ad = rig.animation_data_create()
    ad.action = bpy.data.actions.new(f"{'Egg' if clip.kind == 'egg' else 'Swim'}_{clip.name}")
    ad.action.use_fake_user = True
    rig.location, rig.rotation_euler, rig.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    chans = EGG if clip.kind == "egg" else SWIM
    eases = {}
    for ch in chans:
        path, idx, sign = path_of(clip.kind, ch)
        for f, v, into in clip.K.get(ch) or [(0, 1.0 if ch == "Size" else 0.0, "lin")]:
            v *= sign
            if path == "scale":
                v += 1
            if path.startswith("["):
                rig[ch] = float(v)
            else:
                getattr(rig, path)[idx] = v
            rig.keyframe_insert(path, index=idx, frame=f)
            eases.setdefault((path, max(idx, 0)), []).append((f, into))
            if ch == "Wide":
                rig.scale[1] = v
                rig.keyframe_insert(path, index=1, frame=f)
                eases.setdefault((path, 1), []).append((f, into))
    for fc in curves_of(ad.action):
        want = sorted(eases[(fc.data_path, fc.array_index)])
        pts = sorted(fc.keyframe_points, key=lambda p: p.co.x)
        assert len(pts) == len(want), (clip.name, fc.data_path, len(pts), len(want))
        for p, (_, into) in zip(pts, want[1:] + [(0, "lin")]):  # the stretch after a key belongs to the key
            p.interpolation, p.easing = INTO[into]
            if into == "back":
                p.back = 1.4
        fc.update()
    return ad.action


def sample_clip(rig, clip):
    sc = bpy.context.scene
    chans = EGG if clip.kind == "egg" else SWIM
    out = {c: [] for c in chans}
    for f in range(clip.frames + 1):
        sc.frame_set(f)
        if clip.kind == "egg":
            loc, rot, scale = rig.matrix_world.decompose()
            R = MI @ rot.to_matrix() @ M
            yaw = math.asin(max(-1, min(1, R[0][2])))
            if abs(R[0][2]) < 0.9999:
                pitch, roll = math.atan2(-R[1][2], R[2][2]), math.atan2(-R[0][1], R[0][0])
            else:
                pitch, roll = 0, 0
            e = rig.rotation_euler  # past a quarter turn the matrix alone can't tell which way it went
            if abs(e.z) > 1.2 or abs(yaw - e.z) > 0.02:
                pitch, yaw, roll = e.x, e.z, -e.y
            v = {"X": loc.x, "H": loc.z, "Tall": scale.z - 1, "Wide": scale.x - 1, "Pitch": pitch, "Yaw": yaw, "Roll": roll, "Glow": rig["Glow"], "Shiver": rig["Shiver"]}
        else:
            v = {"X": rig.location.x, "Y": rig.location.z, **{p: rig[p] for p in props_of("swim")}}
        for c in chans:
            out[c].append(v[c])
    return out


def check(clip, S):
    """the numbers have to be sound: loops close, nothing goes through the floor, beats sit on their poses"""
    n = clip.frames
    for c, L in S.items():
        assert len(L) == n + 1 and all(math.isfinite(v) for v in L), (clip.name, c)
        if clip.loop:
            assert abs(L[0] - L[-1]) < 0.004, f"{clip.name}.{c}: the loop jumps {L[0] - L[-1]:.3f}"
    if clip.kind == "egg":
        assert min(S["H"]) > -0.004, (clip.name, "under the floor", min(S["H"]))
        assert min(S["Tall"]) > -0.45 and max(S["Tall"]) < 0.35, (clip.name, min(S["Tall"]), max(S["Tall"]))
        for f, _ in clip.lands:
            assert abs(S["H"][f]) < 0.004, (clip.name, "in the air at its landing", f, S["H"][f])
        for f in clip.ev.get("Cracks", []):
            r = [abs(v) for v in S["Roll"]]
            assert r[f] >= max(r[max(0, f - 4):f + 4]) - 1e-3, (clip.name, "crack is not on the furthest pose", f, r[f - 3:f + 4])
        if "Burst" in clip.ev:
            assert clip.ev["Burst"] == n and len(clip.ev["Cracks"]) == 3 and S["Wide"][n] > 0.1 and S["Tall"][n] > 0.1
            quiet = max(abs(S["Roll"][n]), abs(S["Pitch"][n]), abs(S["H"][n]))
            assert quiet < 0.02, (clip.name, "not upright at the burst", quiet)
    else:
        end = {c: S[c][-1] for c in S}
        assert abs(end["Size"] - 1) < 1e-3 and all(abs(end[c]) < 1e-3 for c in ("X", "Y", "Up", "Face")), (clip.name, end)
        assert all(abs(end[c] / TAU - round(end[c] / TAU)) < 1e-3 for c in ("Spin", "Turn")), (clip.name, end)


# ------------------------------------------------------------------------------------------------ Luau
def write_luau(sets, samples, path):
    def nums(L):
        L = [round(v * 1000) for v in L]
        while len(L) > 1 and L[-1] == L[-2] == L[0] and all(v == L[0] for v in L):
            L = L[:1]
        return L

    def secs(f):
        return f"{f / FPS:.3f}".rstrip("0").rstrip(".")

    out = ["-- Written by assets/blender/make_egg_hatch.py (keyed in Blender, sampled back out): don't edit by hand.",
           "-- Eggs[level]: the egg in the opening show, one performance per rarity (0 Common .. 6 Secret, see client/Roll).",
           "--   Land, Cracks, Burst (and Still, Thump for the fake-out) = seconds; Lands = when it touches down and how hard;",
           "--   Beats = heartbeats. Moves are in egg heights, the pivot is the spot it stands on.",
           "-- Swims: the newborn from the shell to its hero pose (Word = the rarity slams in, Out = it is out, Shell = the",
           "--   lower shell drops away). World: eggs in the hatcheries (client/EggLife).",
           "-- Channels are thousandths, 30 a second; a channel with one number holds still, a missing one is 0.",
           "local Clips = {", f"\tFps = {FPS},"]
    for title, clips in sets:
        out.append(f"\t{title} = {{")
        for i, c in enumerate(clips):
            S = samples[c.name]
            key = f"[{i}]" if title == "Eggs" else c.name
            head = [f'Name = "{c.name}"', f"Seconds = {secs(c.frames)}", f"Frames = {c.frames}"]
            if c.loop:
                head.append("Loop = true")
            for e in ("Land", "Burst", "Still", "Thump", "Word", "Out", "Shell"):
                if e in c.ev:
                    head.append(f"{e} = {secs(c.ev[e])}")
            if "Cracks" in c.ev:
                head.append("Cracks = { " + ", ".join(secs(f) for f in c.ev["Cracks"]) + " }")
            if c.lands:
                head.append("Lands = { " + ", ".join(f"{{ {secs(f)}, {a:g} }}" for f, a in sorted(c.lands)) + " }")
            if c.beats:
                head.append("Beats = { " + ", ".join(secs(f) for f in c.beats) + " }")
            out.append(f"\t\t{key} = {{")
            out.append("\t\t\t" + ", ".join(head) + ",")
            for ch in (EGG if c.kind == "egg" else SWIM):
                L = nums(S[ch])
                if L != [0]:
                    out.append(f"\t\t\t{ch} = {{ " + ", ".join(map(str, L)) + " },")
            out.append("\t\t},")
        out.append("\t},")
    out += ["}", "", """-- one channel between frame i and the next one
local function at(channel: { number }?, i: number, k: number): number
	if not channel then
		return 0
	end
	local a = channel[i] or channel[#channel]
	local b = channel[i + 1] or a
	return (a + (b - a) * k) / 1000
end

local function place(clip: any, t: number): (number, number)
	local f = t * 30
	if clip.Loop then
		f %= clip.Frames
	else
		f = math.clamp(f, 0, clip.Frames)
	end
	local i = math.floor(f)
	return i + 1, f - i
end

-- An egg clip at t seconds: x, height, tall, wide (0 = its own shape), pitch, yaw, roll, glow, shiver
function Clips.egg(clip: any, t: number): (number, number, number, number, number, number, number, number, number)
	local i, k = place(clip, t)
	return at(clip.X, i, k), at(clip.H, i, k), at(clip.Tall, i, k), at(clip.Wide, i, k), at(clip.Pitch, i, k), at(clip.Yaw, i, k), at(clip.Roll, i, k), at(clip.Glow, i, k), at(clip.Shiver, i, k)
end

-- A newborn clip at t seconds: x, y, size, up, face, spin, turn, speed
function Clips.swim(clip: any, t: number): (number, number, number, number, number, number, number, number)
	local i, k = place(clip, t)
	return at(clip.X, i, k), at(clip.Y, i, k), at(clip.Size, i, k), at(clip.Up, i, k), at(clip.Face, i, k), at(clip.Spin, i, k), at(clip.Turn, i, k), at(clip.Speed, i, k)
end

return Clips
"""]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out))
    print("CLIPS", path, os.path.getsize(path) // 1024, "KB")


# --------------------------------------------------------------------------------------------- preview
def col(r, g, b):
    return (r / 255, g / 255, b / 255, 1)


# the game's egg designs, simplified (shared/ClamBuilder.luau): size, radius, shell colours
LOOKS = {
    "Cute": (9, 9, 3.3, 0.55, col(150, 225, 255), col(225, 248, 255), col(60, 40, 40)),
    "Perky": (9, 9, 3.3, 0.55, col(235, 230, 190), col(50, 140, 60), col(60, 40, 40)),
    "Eager": (9, 10, 3.6, 0.5, col(70, 150, 240), col(200, 230, 255), col(16, 34, 80)),
    "Bold": (11, 9, 3.2, 0.5, col(150, 80, 230), col(255, 120, 170), col(235, 200, 255)),
    "Royal": (11, 11, 3.9, 0.48, col(255, 200, 70), col(255, 235, 150), col(120, 50, 10)),
    "Fierce": (9, 10, 3.4, 0.55, col(42, 34, 46), col(255, 110, 20), col(255, 230, 160)),
    "Ancient": (11, 10, 3.4, 0.5, col(40, 26, 72), col(40, 255, 230), col(210, 255, 250)),
}
MATS = {}


def mat(c):
    key = tuple(round(v, 3) for v in c)
    if key not in MATS:
        m = bpy.data.materials.new(f"C{len(MATS)}")
        m.diffuse_color = c
        MATS[key] = m
    return MATS[key]


def mesh_obj(name, me, colors):
    for c in colors:
        me.materials.append(mat(c))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def cubes(name, cells, vox):
    """cells = [((x, y, z) in voxels, Roblox axes, colour)]"""
    bm = bmesh.new()
    cols = []
    for (x, y, z), c in cells:
        if c not in cols:
            cols.append(c)
        p = M @ Vector((x * vox, y * vox, z * vox))
        for f in {f for v in bmesh.ops.create_cube(bm, size=vox * 0.985, matrix=Matrix.Translation(p))["verts"] for f in v.link_faces}:
            f.material_index = cols.index(c)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return mesh_obj(name, me, cols)


def build_egg(look):
    """the shell in the pieces the game breaks it into: cap, five sides, the lower shell (bowl), crack cells"""
    nx, ny, R, vox, base, acc, hot = look
    c = (nx + 1) / 2

    def inside(i, j, k):
        if j < 1 or j > ny:
            return False
        u = (j - 0.5) / ny - 0.45
        v = 1 - (u / (0.45 if u < 0 else 0.55)) ** 2
        r = (R * math.sqrt(v) if v > 0 else 0) + 0.35
        return (i - c) ** 2 + (k - c) ** 2 <= r * r
    near = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    cells = [(i, j, k) for j in range(1, ny + 1) for i in range(1, nx + 1) for k in range(1, nx + 1) if inside(i, j, k)]
    piece = {}
    for i, j, k in cells:
        a = math.atan2(k - c, i - c)
        zig = 0.22 if j % 2 == 0 else -0.22
        piece[(i, j, k)] = 0 if j > ny * 0.62 + math.sin(a * 5) * 0.9 else math.floor((a + math.pi + zig) / TAU * 5) % 5 + 1
    groups, cracks = {}, []
    for q in cells:
        i, j, k = q
        surf = not all(inside(i + a, j + b, k + d) for a, b, d in near)
        if not surf:
            continue
        a = math.atan2(k - c, i - c)
        p = piece[q]
        crack = p != 0 and (piece.get((i, j + 1, k)) == 0 or any(piece.get((i + x, j, k + z), 0) > p for x, z in ((1, 0), (-1, 0), (0, 1), (0, -1))))
        paint = acc if (abs(math.sin(a * 3 + j * 1.1)) < 0.25 if look is LOOKS["Fierce"] else j in (3, 7) if look is LOOKS["Ancient"] else ((a / TAU) * 6 + j * 0.45) % 2 < 0.6) else base
        g = p if p == 0 or (j - 0.5) / ny >= 0.36 + 0.07 * math.sin(a * 5 + 1) else "bowl"
        at = (i - c, j - 0.5, k - c)
        groups.setdefault(g, []).append((at, paint))
        if crack:
            cracks.append((((ny - j) + math.hypot(i - c, k - c) * 0.5), at))
    cracks.sort(key=lambda v: v[0])
    obs = {g: cubes(f"Shell_{g}", L, vox) for g, L in groups.items()}
    third = len(cracks) / 3
    for n in range(3):
        L = [((x * 1.02, y, z * 1.02), hot) for _, (x, y, z) in cracks[round(third * n):round(third * (n + 1))]]
        obs[f"crack{n + 1}"] = cubes(f"Crack_{n + 1}", L, vox * 1.03)
    top = 0.37 * ny * vox
    pool = cubes("Pool", [((0, 0, 0), col(255, 252, 225))], 1)
    pool.scale = (R * vox * 1.55, R * vox * 1.55, vox * 0.6)
    pool.location = (0, 0, top)
    obs["pool"] = pool
    return obs, ny * vox


def creature(fish):
    """one of the game's fish, straight from its GLB: (points in Roblox axes centred on the body, faces, colour)"""
    for n in ("FishBatch1", "FishBatch2", "FishBatch3_1", "FishBatch3_2", "FishBatch3_3", "FishBatch3_4"):
        b = open(os.path.join(ROOT, "models", n + ".glb"), "rb").read()
        size = struct.unpack("<I", b[12:16])[0]
        j, data = json.loads(b[20:20 + size]), b[28 + size:]

        def acc(i):
            a = j["accessors"][i]
            v = j["bufferViews"][a["bufferView"]]
            dt = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]]
            k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
            return np.frombuffer(data, dt, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
        parts = []
        for nd in j["nodes"]:
            if nd.get("name", "").startswith(fish + "--"):
                h = nd["name"].split("__c")[1][:6]
                for pr in j["meshes"][nd["mesh"]]["primitives"]:
                    parts.append((acc(pr["attributes"]["POSITION"]) + np.array(nd.get("translation", (0, 0, 0))), acc(pr["indices"]).reshape(-1, 3), col(*(int(h[i:i + 2], 16) for i in (0, 2, 4)))))
        if parts:
            lo, hi = np.min([p[0].min(0) for p in parts], 0), np.max([p[0].max(0) for p in parts], 0)
            return [(v - (lo + hi) / 2, t, c) for v, t, c in parts], hi - lo
    raise KeyError(fish)


def rot(x=0, y=0, z=0):
    return Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(z, 3, "Z")


def bend_points(pts, size, t, n, amp=0.055, waves=0.95):
    """the S wave client/Roll lays over long bodies: every slice slides along n and turns with the curve"""
    L = size[2]
    u = pts[:, 2] / L + 0.5
    k = TAU * waves
    env, denv = 0.45 + 0.55 * u, 0.55
    ph = k * u - t * 5
    d, slope = amp * L * env * np.sin(ph), amp * (denv * np.sin(ph) + env * k * np.cos(ph))
    ang = np.arctan(slope)
    n = np.array(n)
    off = pts @ n
    side = pts - np.outer(off, n)
    side[:, 2] = 0
    z = np.outer(pts[:, 2] - off * np.sin(ang), (0, 0, 1))
    return side + z + np.outer(d + off * np.cos(ang), n)


def poses_for(size, kind):
    """hero, climb and dash turns, the same rules as client/Roll"""
    ratio = size[2] / max(size[0], size[1])
    long, slim = ratio > 3.4, max(0, min(1, (ratio - 3.4) / 3.6))
    if kind == "flat":
        return rot(math.radians(-56), math.radians(30), 0), rot(math.radians(-72), math.pi, 0), rot(math.radians(-18), 0, 0), False
    phi = math.radians(38 + 12 * slim if long else 28)
    hero = rot(0, math.radians(90) - phi, 0) @ rot(math.radians(8 if long else 5), 0, math.radians(-26 if long else -9))
    return hero, rot(0, 0, 0) @ rot(math.radians(90), 0, math.radians(90)), rot(math.radians(-7), 0, 0), long


TAN = math.tan(math.radians(20))


def fit(pts, R, w, h):
    """how far away it has to be to cover at most w x h of the screen (in screen heights), and then its
    middle (x, y) and its top, in studs from its own centre"""
    q = pts @ np.array(R).T
    lo, hi = -q[:, 2].min() + 0.4, 400.0
    for _ in range(24):
        D = (lo + hi) / 2
        k = 1 / (2 * TAN * (D + q[:, 2]))
        if np.ptp(q[:, 0] * k) > w or np.ptp(q[:, 1] * k) > h:
            lo = D
        else:
            hi = D
    k = 1 / (2 * TAN * (hi + q[:, 2]))
    x, y, u = q[:, 0] * k, q[:, 1] * k, 2 * TAN * hi
    return hi, (x.max() + x.min()) / 2 * u, (y.max() + y.min()) / 2 * u, y.max() * u


RIM, FLOOR = -0.04, -0.2  # the lower shell on the screen: its edge and its bottom


def main():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc.render.fps = FPS
    egg_rig, swim_rig = make_rig("EggRig", "egg"), make_rig("Swimmer", "swim")
    sets = [("Eggs", eggs()), ("Swims", swims()), ("World", worlds())]
    samples, actions = {}, {}
    for title, clips in sets:
        for c in clips:
            rig = egg_rig if c.kind == "egg" else swim_rig
            actions[c.name] = key_clip(rig, c)
            samples[c.name] = sample_clip(rig, c)
            check(c, samples[c.name])
            S = samples[c.name]
            print(f"{title:6s}{c.name:8s}{c.frames / FPS:6.2f}s", " ".join(f"{k}[{min(v):.2f} {max(v):.2f}]" for k, v in S.items() if max(v) - min(v) > 1e-4))
    if not ONLY:
        write_luau(sets, samples, os.path.join(PROJECT, "src", "shared", "HatchClips.luau"))

    # ---- the strip: what the game's camera sees
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.cavity_type = "STUDIO", "MATERIAL", True, "SCREEN"
    sh.show_shadows = False
    sc.display.render_aa = "8"
    w = bpy.data.worlds.new("Sea")
    w.color = (0.012, 0.07, 0.15)
    sc.world = w
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_fit, cam.data.angle, cam.data.clip_end = "VERTICAL", math.radians(40), 500
    TW, TH = (250, 215) if not QUICK else (200, 172)
    sc.render.resolution_x, sc.render.resolution_y = TW, TH
    tmp = tempfile.mkdtemp(prefix="egghatch")
    rows = []

    def look_from(d):
        p = M @ Vector((0, d * 0.1, -d))
        cam.location = p
        cam.rotation_euler = (-p).to_track_quat("-Z", "Y").to_euler()

    def shoot(row, label):
        f = os.path.join(tmp, f"{len(rows)}_{len(row)}.png")
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        row.append((f, label))

    ground = cubes("Shadow", [((0, 0, 0), col(6, 24, 48))], 1)

    def show_egg(obs, H, c, f, shown, width):
        """poses the shell like client/Roll does: moves in egg heights, turned 200 degrees"""
        S = samples[c.name]
        T = Matrix.Translation(M @ Vector((S["X"][f] * H, (S["H"][f] - 0.5) * H, 0))) @ (M @ rot(S["Pitch"][f], S["Yaw"][f], S["Roll"][f]) @ MI).to_4x4()
        T = T @ Matrix.Diagonal((1 + S["Wide"][f], 1 + S["Wide"][f], 1 + S["Tall"][f], 1)) @ (M @ rot(0, math.radians(200), 0) @ MI).to_4x4()
        for g, o in obs.items():
            o.hide_render = g == "pool" or (str(g).startswith("crack") and int(g[5]) > shown)
            if g != "pool":
                o.matrix_world = T
        k = 1 - 0.55 * min(1, max(0, S["H"][f]))
        ground.matrix_world = Matrix.Translation((0, 0, -H / 2 - 0.02)) @ Matrix.Diagonal((width * k * (1 + S["Wide"][f]), width * k, 0.02, 1))

    def tidy(obs):
        for o in obs.values():
            bpy.data.objects.remove(o)

    def want(name):
        return ONLY is None or name in ONLY

    pick = {"Cute", "Eager", "Royal", "Ancient"} if QUICK else {c.name for c in sets[0][1]}
    names = ("Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic", "Secret")
    for lv, c in enumerate(sets[0][1]):
        if not want(c.name) or (c.name not in pick and ONLY is None):
            continue
        obs, H = build_egg(LOOKS[c.name])
        width = LOOKS[c.name][2] * 2 * LOOKS[c.name][3]
        look_from((2.55 * H + 0.6) * 1.06)
        cr, ld = c.ev["Cracks"], c.ev["Land"]
        fr = [(ld - 3, "falls"), (ld, "touches"), (ld + 2, "squash"), (cr[0] - 1, "winds up"), (cr[0], "CRACK 1"), (cr[0] + 3, "recoil")]
        mid = max(range(cr[0] + 4, cr[1]), key=lambda f: samples[c.name]["H"][f] + samples[c.name]["Yaw"][f] * 0.1)
        fr += [(mid, "between")] if cr[1] - cr[0] > 8 else []
        fr += [(cr[1], "CRACK 2")]
        fr += [(c.beats[-1] + 2, "heartbeat")] if c.beats else []
        fr += [(cr[2], "CRACK 3")]
        if "Still" in c.ev:
            fr += [(c.ev["Still"] + 8, "goes still"), (c.ev["Thump"], "THUMP")]
        crouch = min(range(max(cr[2], c.ev.get("Thump", 0)) + 1, c.frames), key=lambda f: samples[c.name]["Tall"][f])
        fr += [(crouch, "breathes in"), (c.frames, "swells: BURST")]
        row = []
        for f, label in fr:
            show_egg(obs, H, c, f, sum(f >= q for q in cr), width)
            shoot(row, f"{f / FPS:.2f}s {label}")
        rows.append({"name": f"{names[lv]}: {c.name}", "note": f"{c.frames / FPS:.2f} s to the burst", "tiles": row})
        tidy(obs)

    # ---- hatching: the lower shell stays, the cap flips away, a real creature swims out
    for c, fish, kind, look in ((sets[1][1][0], "Clownfish", "side", "Cute"), (sets[1][1][1], "Moray Eel", "side", "Eager"), (sets[1][1][1], "Moon Jelly", "front", "Bold"), (sets[1][1][2], "Endless Serpent", "side", "Ancient"), (sets[1][1][2], "Stingray", "flat", "Fierce")):
        if not want(c.name) or (QUICK and ONLY is None and fish in ("Moon Jelly", "Stingray")):
            continue
        try:
            parts, size = creature(fish)
        except KeyError:
            print("no such fish:", fish)
            continue
        obs, H = build_egg(LOOKS[look])
        eggD = (2.55 * H + 0.6) * 0.95
        look_from(eggD)
        allp = np.concatenate([p[0] for p in parts])
        hero, climb, face, long = poses_for(size, kind)
        if kind == "front":
            hero, climb, face = rot(math.radians(-6), 0.2, 0), rot(math.radians(8), 0, 0), rot(math.radians(-14), 0, 0)
        asp = 16 / 9
        heroW = (0.6 if long else 0.52) * asp
        fc = fit(allp, climb, 0.44, 1.5 if long else 0.62)
        grow = eggD * 1.2 / fc[0]  # scaled so that it fits INTO the shell while it peeks out
        size = size * grow
        allp = allp * grow
        parts = [(v * grow, t, cc) for v, t, cc in parts]
        fh, fc, ff = fit(allp, hero, heroW, 0.56), fit(allp, climb, 0.44, 1.5 if long else 0.62), fit(allp, face, 0.95, 0.72)
        shift = 0.045 * asp if long else 0  # long ones start further left: the prize reel stands on the right
        objs = []
        for v, t, cc in parts:
            me = bpy.data.meshes.new("Part")
            me.from_pydata([tuple(M @ Vector(p.tolist())) for p in v], [], t.tolist())
            objs.append((mesh_obj("Creature", me, [cc]), v))
        S = samples[c.name]
        out, shell, word = c.ev["Out"], c.ev["Shell"], c.frames
        steps = [0, 2, 5] + ([9, 14] if out > 8 else []) + [out + 1, out + 4, shell + 3, round((shell + word) / 2), round(shell + (word - shell) * 0.68), word, word + 20]
        sc.render.resolution_x = TW
        row = []
        for f in steps:
            g = min(f, c.frames)
            s = {k: S[k][g] for k in SWIM}
            q = hero.to_quaternion().slerp(climb.to_quaternion(), s["Up"]).slerp(face.to_quaternion(), s["Face"])
            Rm = rot(0, s["Turn"], 0) @ q.to_matrix() @ rot(0, s["Spin"] if kind == "front" else 0, 0 if kind == "front" else s["Spin"])

            def mix(a, b, d):
                v = a + (b - a) * s["Up"]
                return v + (d - v) * s["Face"]
            D = 1 / (mix(1 / fh[0], 1 / fc[0], 1 / ff[0]) * s["Size"])
            unit = 2 * TAN * D
            calm = (1 - s["Up"]) * (1 - s["Face"])
            wx = (s["X"] - shift * calm) * unit + mix(fh[1], fc[1], ff[1])  # (+x of the world is the screen's left)
            wy = mix(s["Y"] * unit - fh[2], (s["Y"] + 0.22) * unit - fc[3], s["Y"] * unit - ff[2])
            eye, fwd = Vector((0, eggD * 0.1, -eggD)), Vector((0, -0.0995, 0.995))
            pos = eye + fwd * D - Vector((1, 0, 0)) * wx + Vector((0, 0.995, 0.0995)) * wy
            # while the shell still holds it, the rest of a long body stays coiled up inside
            bunch, free = 1.0, 0.0
            if s["Up"] > 0.02:
                free = max(0.02, s["Y"] + 0.22 - RIM) * unit
                room = (min(RIM, s["Y"] + 0.22) - FLOOR) * unit
                if size[2] > free + room:
                    bunch = 1 + (room / (size[2] - free) - 1) * s["Up"]
            axis = Rm @ Vector((0, 0, 1))
            nview = Vector((-axis.y, axis.x, 0))
            nview = nview.normalized() if nview.length > 0.05 else Vector((0, 1, 0))
            nl = Rm.transposed() @ nview
            nl.z = 0
            for o, v in objs:
                pts = v
                if bunch < 1:
                    pts = v.copy()
                    z = v[:, 2] + size[2] / 2
                    pts[:, 2] = np.where(z > free, free + (z - free) * bunch, z) - size[2] / 2
                pts = bend_points(pts, size, f / FPS, tuple(nl.normalized()), 0.07) if long else pts
                world = (pts @ np.array(Rm).T + np.array(pos)) @ np.array(M).T
                o.data.vertices.foreach_set("co", world.astype(np.float32).ravel())
                o.data.update()
            t = f / FPS
            for g2, o in obs.items():
                base = Matrix.Translation(M @ Vector((0, -H / 2, 0)))
                if g2 in ("bowl", "pool"):
                    down = max(0, t - shell / FPS)
                    kick = -0.16 * math.exp(-t * 7) * math.cos(t * 26)
                    o.hide_render = down > 0.7 or (g2 == "pool" and t > (shell + 4) / FPS)
                    o.matrix_world = Matrix.Translation(M @ Vector((0, -H / 2 - 13 * down * down * 1.6, 0))) @ (M @ rot(down * 0.8, 0, down * 0.5) @ MI).to_4x4() @ Matrix.Diagonal((1 - kick * 0.5, 1 - kick * 0.5, 1 + kick, 1)) @ (Matrix.Translation(o.location * 0) if g2 == "bowl" else Matrix.Translation((0, 0, H * 0.37)) @ Matrix.Diagonal((LOOKS[look][2] * LOOKS[look][3] * 1.5, LOOKS[look][2] * LOOKS[look][3] * 1.5, 0.3, 1)))
                elif str(g2).startswith("crack"):
                    o.hide_render = True
                else:
                    a = 0.6 if g2 == 0 else (g2 - 0.5) / 5 * TAU - math.pi
                    v0 = Vector((math.cos(a) * (0.5 if g2 == 0 else 2.0), 2.6 if g2 == 0 else 0.9, 0.9 if g2 == 0 else math.sin(a) * 0.9 + 0.7)) * H * 1.7
                    e = (1 - math.exp(-2.2 * t)) / 2.2
                    p = v0 * e + Vector((0, -16 * (t - e) / 2.2, 0))
                    o.matrix_world = base @ Matrix.Translation(M @ p) @ Matrix.Translation((0, 0, H * 0.6)) @ (M @ rot(t * (8 if g2 == 0 else 4), t * 3, t * 5 * (1 if g2 != 2 else -1)) @ MI).to_4x4() @ Matrix.Translation((0, 0, -H * 0.6))
                    o.hide_render = t > 0.95
            ground.hide_render = t > (shell + 6) / FPS
            ground.matrix_world = Matrix.Translation((0, 0, -H / 2 - 0.02)) @ Matrix.Diagonal((H, H * 0.9, 0.02, 1))
            shoot(row, f"{f / FPS:.2f}s" + (" OUT" if f == out + 1 else " hero" if f == word else ""))
        ground.hide_render = False
        rows.append({"name": f"{c.name}", "note": f"{fish}\nhatches in {c.frames / FPS:.2f} s", "tiles": row})
        tidy(obs)
        for o, _ in objs:
            bpy.data.objects.remove(o)

    # ---- in the hatchery
    if want("World"):
        idle, gl, sk, rd = sets[2][1]
        obs, H = build_egg(LOOKS["Eager"])
        look_from(2.9 * H)
        row = []
        for c, f, label, cracks in ((idle, 0, "breath out", 0), (idle, 30, "breath in", 0), (gl, 16, "glance", 0), (gl, 34, "glance back", 0), (sk, 4, "kick (near)", 1), (sk, 7, "", 2), (rd, 5, "READY: crouch", 3), (rd, 10, "hop", 3), (rd, 17, "lands", 3), (rd, 27, "big hop", 3), (rd, 35, "lands", 3), (rd, 39, "wiggle", 3)):
            show_egg(obs, H, c, f, cracks, H * 0.72)
            shoot(row, label or "rattle")
        rows.append({"name": "Hatchery", "note": "Idle, Glance,\nShake, Ready", "tiles": row})
        tidy(obs)

    json.dump({"w": TW, "h": TH, "rows": rows}, open(os.path.join(tmp, "rows.json"), "w"))
    if rows:
        print(subprocess.run(["python", os.path.abspath(__file__), "sheet", tmp], capture_output=True, text=True))
    shutil.rmtree(tmp, ignore_errors=True)

    if not QUICK and not ONLY:
        # the .blend: one voxel egg on its rig with every clip as an action
        obs, H = build_egg(LOOKS["Eager"])
        for g, o in obs.items():
            o.parent = egg_rig
            o.scale = tuple(v / H for v in o.scale)
            o.location = o.location / H
        egg_rig.animation_data.action = actions["Eager"]
        swim_rig.animation_data.action = actions["Leap"]
        bpy.data.objects.remove(ground)
        sc.frame_start, sc.frame_end = 0, 57
        look_from(3)
        cam.location.z += 0.5
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "EggHatch.blend"), compress=True)


main()
