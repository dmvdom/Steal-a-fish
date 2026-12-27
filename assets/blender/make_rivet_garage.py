# Rivet's Boat Garage: the boat-customization stand of Rivet, the penguin mechanic, for Shell Square. It stands
# opposite Old Barnacle's Tackle & Trinkets (make_fisherman.py) and is built as its sibling: same size, same open
# stall with a striped awning, but with a little teal boat on the roof that peeks over the sign.
#
#   python assets/blender/run_slot.py make_rivet_garage.py                       full export + the three pictures
#   python assets/blender/run_slot.py make_rivet_garage.py quick out=<dir> [views=Front,Back]    pictures only
#
# Writes assets/models/RivetKit.glb, RivetKit_manifest.json, RivetKit_import.luau, assets/blender/RivetKit.blend and
# assets/previews/RivetKit_Front.png, _ThreeQuarter.png, _Back.png. Conventions of the LostSeaKit files: Roblox
# coordinates, 1 unit = 1 stud, origin = bottom centre, front (customers) = -Z, mesh objects "RivetGarage__<Part>",
# one part = one colour + material, neon parts start with "Glow".
#
# Kept free for Rivet: x -3.9..3.9, z -0.9..2.85, from the floor (0.35) up to y 8. He stands at (0, 0.35, 1.15).
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import make_lostsea_b as kb  # noqa: E402  (its helpers: box, beam, extrude, moved, xform)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "quick" in ARGS
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
ROOT = os.path.abspath(os.path.join(HERE, ".."))
KIT, NAME = "RivetKit", "RivetGarage"
TAU = math.tau
box, beam, extrude, moved, xform = kb.box, kb.beam, kb.extrude, kb.moved, kb.xform

FLOOR = 0.35  # top of the floor slab
TOP = 3.2  # top of the counter
CZ = -2.6  # front of the counter
WX = 6.0  # posts at x = +-WX
RIVET_AT = (0.0, FLOOR, 1.15)
SIGN_AT, SIGN_SIZE = (0.0, 10.2, -4.32), (7.4, 2.0, 0.2)

# name: colour, material, collides, collision shape
PARTS = {
    "Floor": ((196, 146, 96), "WoodPlanks", True, "Box"),
    "Posts": ((122, 82, 54), "Wood", True, "PreciseConvexDecomposition"),
    "Frame": ((122, 82, 54), "Wood", False, "Box"),  # beams, edges, stands
    "Wall": ((176, 122, 80), "WoodPlanks", True, "Box"),
    "Counter": ((34, 150, 148), "Wood", True, "Box"),
    "CounterTop": ((226, 178, 120), "Wood", True, "PreciseConvexDecomposition"),
    "LightWood": ((226, 178, 120), "WoodPlanks", False, "Box"),  # crate, shelf, oars, boat deck
    "Pegboard": ((246, 224, 184), "SmoothPlastic", False, "Box"),
    "AwningTeal": ((40, 180, 175), "Fabric", False, "Box"),
    "AwningCream": ((252, 240, 216), "Fabric", False, "Box"),
    "SignFrame": ((150, 100, 62), "Wood", False, "Box"),
    "SignBoard": ((24, 34, 66), "SmoothPlastic", False, "Box"),
    "Hull": ((40, 180, 175), "SmoothPlastic", False, "Box"),
    "Cream": ((250, 236, 210), "SmoothPlastic", False, "Box"),
    "Coral": ((255, 112, 100), "SmoothPlastic", False, "Box"),
    "Brass": ((240, 180, 60), "Metal", False, "Box"),
    "Propeller": ((250, 190, 66), "Metal", False, "Box"),  # its middle is the hub: the game can spin it about Z
    "Steel": ((192, 200, 210), "Metal", False, "Box"),
    "Dark": ((44, 46, 56), "SmoothPlastic", False, "Box"),
    "Tyres": ((52, 54, 64), "SmoothPlastic", True, "Default"),
    "EyeWhite": ((252, 252, 248), "SmoothPlastic", False, "Box"),
    "Sun": ((255, 204, 64), "SmoothPlastic", False, "Box"),
    "Blue": ((66, 130, 226), "SmoothPlastic", False, "Box"),
    "Violet": ((150, 96, 226), "SmoothPlastic", False, "Box"),
    "GlowLamps": ((255, 214, 130), "Neon", False, "Box"),
}


class Kit:
    """The parts by name: g.Coral, g.Steel ... (made on first use, so nothing empty is exported)"""

    def __init__(self):
        self.model = bm.Model(NAME, "Rivet's Boat Garage: boat-customization stand with a teal boat on its striped roof")
        self.parts = self.model.parts

    def __getattr__(self, name):
        if name not in PARTS:
            raise AttributeError(name)
        color, material, collide, fidelity = PARTS[name]
        p = self.model.part(name, color, material, collide=collide, fidelity=fidelity)
        setattr(self, name, p)
        return p


def at(p, r=(0, 0, 0), s=1.0):
    """Builds round (0,0,0), then turns (degrees), scales and moves to p."""
    return xform((0, 0, 0), r, p, s)


def slab(part, outline, t0, t1):
    """Flat piece in the XY plane, from z = t0 to z = t1."""
    extrude(part, outline, t0, t1, lambda u, v, w: (u, v, w))


def disc(part, c, r, h, n=10, axis="y"):
    d = {"x": (h, 0, 0), "y": (0, h, 0), "z": (0, 0, h)}[axis]
    a = Vector(c)
    part.cyl(a, a + Vector(d), r, r, segs=n)


def torus(part, r, tube, n=12, k=6, squash=1.0, a0=0.0, a1=TAU):
    """Ring in the XY plane round (0,0,0); a0..a1 = a piece of it (the painted bands of a life ring)."""
    full = a1 - a0 > TAU - 0.01
    steps = n if full else max(1, round(n * (a1 - a0) / TAU))
    rows = []
    for i in range(steps if full else steps + 1):
        a = a0 + (a1 - a0) * i / steps
        rows.append([part.v((r + tube * math.cos(b)) * math.cos(a), (r + tube * math.cos(b)) * math.sin(a), tube * squash * math.sin(b))
                     for b in (TAU * (j + 0.5) / k for j in range(k))])
    pairs = list(zip(rows, rows[1:] + rows[:1])) if full else list(zip(rows[:-1], rows[1:]))
    faces = [part.f([a[j], a[(j + 1) % k], b[(j + 1) % k], b[j]]) for a, b in pairs for j in range(k)]
    if not full:
        faces += [part.f(list(reversed(rows[0]))), part.f(rows[-1])]
    part._closed(faces)


def obox(part, c, ax, ay, az):
    """Box from its centre and three half-axis vectors."""
    c, ax, ay, az = Vector(c), Vector(ax), Vector(ay), Vector(az)
    kb.solid(part, [c + ax * i + ay * j + az * k for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], kb.CUBE)


# ------------------------------------------------------------------------------------------ small things
def wrench(part, length, w=0.24, thick=0.12, ring_end=False):
    """Open-ended wrench standing along Y, middle at (0,0,0)."""
    R = w * 1.55
    y1, y0 = length / 2 - R, -length / 2 + R
    n = 4

    def jaw(cy, up):
        # the open mouth points away from the handle and leans a little, like a real one
        lean = 0.26
        pts = []
        a0, a1 = -math.pi / 2 + math.asin(w / 2 / R), math.pi / 2 - 0.62
        for i in range(n):
            a = a0 + (a1 - a0) * i / (n - 1)
            pts.append((R * math.cos(a), R * math.sin(a)))
        pts += [(R * 0.42, R * 0.18), (-R * 0.42, R * 0.18)]
        pts += [(-x, y) for x, y in pts[:n][::-1]]
        out = []
        for x, y in pts:
            t = lean * max(0.0, min(1.0, (y + R) / R))
            out.append(((x * math.cos(t) - y * math.sin(t)) * up, cy + (x * math.sin(t) + y * math.cos(t)) * up))
        return out

    slab(part, jaw(y1, 1) + jaw(y0, -1), -thick / 2, thick / 2)


def gear(part, r, h, teeth=8):
    """Flat gear lying in the XZ plane, bottom at y = 0."""
    pts = []
    for i in range(teeth):
        a = TAU * i / teeth
        s = TAU / teeth
        for da, rr in ((-0.3, 0.76), (-0.18, 1.0), (0.18, 1.0), (0.3, 0.76)):
            pts.append((r * rr * math.cos(a + da * s), r * rr * math.sin(a + da * s)))
    extrude(part, pts, 0, h, lambda u, v, w: (u, w, v))


def life_ring(g, r, tube, squash):
    """White ring with four coral bands, in the XY plane."""
    torus(g.EyeWhite, r, tube, 12, 6, squash)
    for a in range(4):
        m = math.radians(45 + 90 * a)
        torus(g.Coral, r + 0.004, tube * 1.09, 12, 6, squash, m - TAU / 24, m + TAU / 24)


def paint_can(g, x, y, z, paint, s=1.0, drip=0.0):
    n = 8 if s > 0.9 else 6
    r = 0.36 * s
    g.Steel.cyl((x, y, z), (x, y + 0.66 * s, z), r, r, segs=n)
    if s > 0.9:
        g.Cream.cyl((x, y + 0.14 * s, z), (x, y + 0.46 * s, z), r * 1.04, r * 1.04, segs=n)  # label
    paint.cyl((x, y + 0.6 * s, z), (x, y + 0.71 * s, z), r * 0.86, r * 0.86, segs=n)
    if drip:  # paint that ran down the front
        box(paint, (x + 0.1 * s, y + (0.71 - drip / 2) * s, z - r), (0.16 * s, drip * s, 0.1 * s))
        box(paint, (x - 0.09 * s, y + (0.71 - drip / 3) * s, z - r), (0.13 * s, drip * 0.66 * s, 0.09 * s))


def brush(g, paint, s=1.0):
    """Paint brush along Y, bristles down, middle of the ferrule at (0,0,0)."""
    box(g.Coral, (0, 0.62 * s, 0), (0.13 * s, 0.9 * s, 0.09 * s))
    box(g.Steel, (0, 0.06 * s, 0), (0.32 * s, 0.26 * s, 0.13 * s))
    box(paint, (0, -0.22 * s, 0), (0.3 * s, 0.34 * s, 0.11 * s))


def roller(g, paint):
    """Paint roller hanging on the wall, flat against it (XY plane)."""
    paint.cyl((-0.48, 0, 0.05), (0.48, 0, 0.05), 0.15, 0.15, segs=6)
    g.Steel.tube([(0.48, 0, 0), (0.62, 0, 0), (0.62, -0.42, 0), (0, -0.55, 0), (0, -0.95, 0)], 0.04, segs=4)
    box(g.Dark, (0, -1.3, 0), (0.17, 0.75, 0.13))


def shark_fin(part, s=1.0, t=0.2):
    """Shark fin standing up in the XY plane, base on y = 0, leaning back towards +X."""
    pts = [(-0.95, 0), (0.75, 0), (0.62, 0.35), (0.72, 0.85), (1.05, 1.42), (0.42, 1.3), (-0.1, 0.98), (-0.55, 0.52)]
    slab(part, [(x * s, y * s) for x, y in pts], -t / 2, t / 2)


# ------------------------------------------------------------------------------------------ boats
class Boat:
    """Hull shape: U-shaped sections from the stern (t = 0, +Z) to a raked bow (t = 1, -Z)."""

    def __init__(self, L, B, D, rise, y0, z0=0.0, keel=0.52, rake=0.5):
        self.L, self.B, self.D, self.rise, self.y0, self.z0, self.keel, self.rake = L, B, D, rise, y0, z0, keel, rake

    def hw(self, t):
        if t < 0.42:
            return self.B / 2 * (0.84 + 0.16 * (t / 0.42) ** 0.5)
        return self.B / 2 * max(0.03, 1 - ((t - 0.42) / 0.58) ** 2.1) ** 0.62

    def top(self, t):
        return self.y0 + self.D + self.rise * max(0.0, (t - 0.35) / 0.65) ** 2

    def bottom(self, t):
        return self.y0 + self.D * self.keel * max(0.0, (t - 0.5) / 0.5) ** 1.7

    def point(self, t, h, side=1, out=0.0):
        """h = 0 at the rail, 1 at the keel; out = this far outside the planks (sideways)"""
        yt, yb = self.top(t), self.bottom(t)
        w = self.hw(t) * (1 - h ** 2.6) ** 0.62 * (1 - 0.1 * h)
        z = self.z0 + self.L / 2 - t * self.L - self.rake * max(0.0, (t - 0.5) / 0.5) ** 1.5 * (1 - h)
        return Vector((side * (w + out), yt - (yt - yb) * h, z))

    def hull(self, part, n=11, hs=(0, 0.3, 0.58, 0.8, 0.93)):
        rings = []
        for i in range(n + 1):
            t = i / n
            rings.append([self.point(t, h) for h in hs] + [self.point(t, 1)] + [self.point(t, h, -1) for h in reversed(hs)])
        kb.loft(part, rings)

    def rail(self, part, r, t0=0.0, t1=1.0, h=0.0, n=10, segs=5):
        for s in (-1, 1):
            part.tube([self.point(t0 + (t1 - t0) * i / n, h, s, r * 0.25) for i in range(n + 1)], r, segs=segs)

    def eyes(self, white, dark, t=0.8, h=0.34, size=0.56, ahead=0.4):
        """ahead = how far they turn from the planks towards the bow (0..1), so you see both from the front"""
        for s in (-1, 1):
            p = self.point(t, h, s)
            along = (self.point(t + 0.03, h, s) - self.point(t - 0.03, h, s)).normalized()
            up = Vector((0, 1, 0))
            nrm = Vector((along.z, 0, -along.x)).normalized()
            if nrm.x * s < 0:
                nrm = -nrm
            nrm = (nrm * (1 - ahead) + Vector((0, 0, -1)) * ahead).normalized()
            along = Vector((-nrm.z, 0, nrm.x))
            if along.z > 0:
                along = -along
            # far enough out that no plank pokes through the eye
            near = [self.point(t + dt / 40, h + dh / 12, s) - p for dt in range(-7, 7) for dh in range(-5, 7) if t + dt / 40 <= 1 and 0 <= h + dh / 12 <= 1]
            out = max([q.dot(nrm) for q in near if abs(q.dot(along)) < size * 1.05 and abs(q.y) < size * 1.1] or [0]) + size * 0.08
            obox(white, p + nrm * (out - size * 0.55), along * size, up * size * 1.08, nrm * size * 0.55)
            q = p + nrm * (out + 0.04) + along * size * 0.26 - up * size * 0.06
            obox(dark, q, along * size * 0.5, up * size * 0.62, nrm * 0.05)
            obox(white, q + nrm * 0.06 + up * size * 0.3 - along * size * 0.2, along * size * 0.17, up * size * 0.17, nrm * 0.03)


def outboard(g, cowl):
    """Outboard engine, 3 studs high, clamp at (0,0,0), propeller towards +Z."""
    cowl.cbox(0, 0.15, 0.25, 0.95, 0.95, 1.3, cut=0.18, bevel=0.16)
    g.Cream.cbox(0, 0.3, 0.25, 1.01, 0.2, 1.36, cut=0.19, bevel=0)
    g.Dark.cbox(0, -0.05, 0.25, 0.8, 0.22, 1.1, cut=0.12, bevel=0)
    box(g.Steel, (0, -0.75, 0.35), (0.26, 1.5, 0.5))
    box(g.Steel, (0, -1.38, 0.45), (0.5, 0.08, 0.95))
    g.Steel.cyl((0, -1.72, 0.0), (0, -1.72, 0.85), 0.2, 0.15, segs=6)
    for k in range(3):
        with moved(g, at((0, -1.72, 0.9), (0, 0, 120 * k))):
            box(g.Brass, (0, 0.3, 0), (0.26, 0.5, 0.07), r=(0, 28, 0))
    box(g.Steel, (0, -0.1, -0.35), (0.6, 0.55, 0.14))


# ------------------------------------------------------------------------------------------ the stand
def shell(g):
    """floor, posts, back wall, awning"""
    n = 7
    for i in range(n):  # floor boards
        box(g.Floor, (0, FLOOR / 2, -3.5 + (i + 0.5)), (12.7, FLOOR, 0.95))
    for s in (-1, 1):
        box(g.Frame, (s * 6.42, 0.17, 0), (0.2, 0.34, 7.0))
    # posts on little feet, beams, braces
    for s in (-1, 1):
        for z, h in ((-3.0, 9.05), (3.1, 9.8)):
            g.Posts.cbox(s * WX, FLOOR, z, 0.5, h - FLOOR, 0.5, cut=0.08, bevel=0)
            box(g.Posts, (s * WX, FLOOR + 0.25, z), (0.78, 0.5, 0.78))
        beam(g.Frame, (s * WX, 8.75, -3.2), (s * WX, 9.5, 3.3), 0.36, 0.4)
        beam(g.Frame, (s * WX, 7.6, -2.9), (s * (WX - 1.1), 8.72, -2.9), 0.28, 0.28)
    box(g.Frame, (0, 8.78, -3.0), (12.0, 0.42, 0.4))
    # back wall with battens (seen from behind) and the pegboard on the inside
    for i in range(6):
        box(g.Wall, (-5.0 + 2.0 * i, (FLOOR + 9.75) / 2, 3.24 + 0.04 * (i % 2)), (2.0, 9.75 - FLOOR, 0.2))
    for y in (1.2, 8.9):
        box(g.Frame, (0, y, 3.42), (12.3, 0.42, 0.18))
    box(g.Pegboard, (0, 5.75, 3.1), (10.7, 4.5, 0.1))
    for y, h in ((3.42, 0.2), (8.08, 0.2)):
        box(g.Frame, (0, y, 3.06), (11.0, h, 0.2))
    for x, y in ((-5.0, 4.4), (-4.1, 4.4), (-3.2, 4.4), (-2.3, 4.4), (2.3, 4.4), (3.2, 4.4), (2.3, 5.4), (4.1, 5.4), (-3.2, 5.0), (-5.05, 7.6), (0.9, 7.6), (-0.9, 7.6)):  # peg holes
        box(g.Frame, (x, y, 3.045), (0.12, 0.12, 0.03))
    # striped awning, high at the back, with a scalloped flap at the front
    k, W, y0, z0, z1, tilt = 9, 13.4, 9.12, -4.12, 3.85, 0.118
    for i in range(k):
        part = g.AwningTeal if i % 2 == 0 else g.AwningCream
        w = W / k
        x = -W / 2 + (i + 0.5) * w
        a, b = x - w / 2, x + w / 2
        vs = [(u, y0 + (z - z0) * tilt + d, z) for u in (a, b) for d in (-0.11, 0.11) for z in (z0, z1)]
        kb.solid(part, vs, kb.CUBE)
        c = w / 2 - 0.03
        flap = [(x - c, 9.2), (x - c, 8.52), (x - c * 0.7, 8.33), (x - c * 0.28, 8.24), (x + c * 0.28, 8.24), (x + c * 0.7, 8.33), (x + c, 8.52), (x + c, 9.2)]
        slab(part, flap, z0 - 0.09, z0 + 0.09)
    # string of lamps along the flap: one between every two scallops
    pts = []
    for i in range(k + 1):
        x = -W / 2 + i * W / k
        x = max(-6.6, min(6.6, x))
        pts.append((x, 8.72, z0 - 0.17))
        if i < k:
            pts.append((x + W / k / 2, 8.6, z0 - 0.17))
        g.Dark.cyl((x, 8.72, z0 - 0.2), (x, 8.55, z0 - 0.2), 0.08, 0.1, segs=4)
        g.GlowLamps.ico((x, 8.42, z0 - 0.2), 0.17, 1, scale=(1, 1.2, 1))
    g.Dark.tube(pts, 0.03, segs=3)


def counter(g):
    """the counter looks like the side of a boat: lapped teal planks, cream rub rail, brass portholes"""
    x1 = 5.68
    for i, (y0, y1) in enumerate(((FLOOR, 1.18), (1.08, 1.98), (1.88, 2.9))):
        out = 0.07 * i
        vs = [(x, y, z) for x in (-x1, x1) for y, zf in ((y0, CZ + 0.14 - out), (y1, CZ + 0.08 - out)) for z in (zf, -1.3)]
        kb.solid(g.Counter, vs, kb.CUBE)
    box(g.Cream, (0, 2.62, CZ - 0.09), (2 * x1, 0.2, 0.14))
    box(g.Coral, (0, 0.62, CZ + 0.05), (2 * x1, 0.24, 0.14))
    g.CounterTop.cbox(0, 2.9, -1.83, 11.5, TOP - 2.9, 1.7, cut=0.1, bevel=0.06)
    # work bench along the right-hand side (seen from Rivet: his left, x < 0)
    g.CounterTop.cbox(-5.0, 2.9, 0.62, 1.7, TOP - 2.9, 3.2, cut=0.08, bevel=0.06)
    for z in (0.2, 2.0):
        for x in (-5.7, -4.35):
            box(g.Frame, (x, 1.62, z), (0.24, 2.56, 0.24))
    box(g.Frame, (-5.0, 1.0, 1.1), (1.5, 0.14, 2.1))
    # portholes
    for x in (-1.75, 0.0, 1.75):
        with moved(g, at((x, 1.62, CZ - 0.02))):
            disc(g.Brass, (0, 0, -0.1), 0.56, 0.16, 10, "z")
            disc(g.Blue, (0, 0, -0.14), 0.41, 0.1, 10, "z")
            box(g.EyeWhite, (0.12, 0.13, -0.15), (0.09, 0.3, 0.04), r=(0, 0, -40))
    # life ring hanging on the front
    with moved(g, at((4.15, 1.62, CZ - 0.28))):
        life_ring(g, 0.72, 0.25, 0.8)
    box(g.Brass, (4.15, 2.62, CZ - 0.24), (0.16, 0.3, 0.26))


def counter_goods(g):
    """tall things stand beside Rivet (|x| > 3.9); in front of him everything stays under y 3.4"""
    paint_can(g, 5.1, TOP, -1.45, g.Violet, 1.05)
    paint_can(g, 4.3, TOP, -1.75, g.Sun, 1.05, 0.5)
    paint_can(g, 5.05, TOP, -2.25, g.Coral, 1.05, 0.62)
    with moved(g, at((4.98, TOP + 1.0, -1.5), (14, 0, -20))):
        brush(g, g.Violet, 1.15)
    # paint that ran over the edge of the counter
    for x, h, p in ((5.18, 0.95, g.Coral), (4.98, 0.55, g.Coral), (4.35, 0.42, g.Sun)):
        box(p, (x, TOP + 0.02 - h / 2, -2.7), (0.17, h, 0.08))
        box(p, (x, TOP + 0.02, -2.6), (0.17, 0.05, 0.26))
    # gears, a wrench and a fan of colour cards, all flat
    for x, z, r, h, y, p in ((2.75, -1.75, 0.5, 0.11, 0, g.Brass), (3.05, -2.0, 0.36, 0.08, 0.11, g.Steel)):
        with moved(g, at((x, TOP + y, z), (0, x * 40, 0))):
            gear(p, r, h, 7 if r > 0.4 else 6)
            disc(g.Dark, (0, h - 0.02, 0), r * 0.28, 0.03, 6)
    with moved(g, at((1.15, TOP + 0.06, -2.05), (90, 68, 0))):
        wrench(g.Steel, 1.7, 0.22, 0.1)
    for i, p in enumerate((g.Coral, g.Sun, g.Hull, g.Blue, g.Violet)):
        with moved(g, at((-1.6, TOP, -1.3), (0, 44 - 22 * i, 0))):
            box(p, (0, 0.02 + 0.012 * i, -0.66), (0.34, 0.03, 0.86))
    disc(g.Brass, (-1.6, TOP, -1.3), 0.12, 0.12, 6)
    # model boat with shark fins on a little stand, at the corner of the bench
    with moved(g, at((-4.85, TOP + 0.24, -1.5), (0, -58, 0), 0.265)):
        b = Boat(6.4, 3.0, 1.7, 0.9, 0.35)
        b.hull(g.Coral, 7, (0, 0.45, 0.8))
        b.rail(g.Cream, 0.22, n=5, segs=4)
        b.eyes(g.EyeWhite, g.Dark, 0.8, 0.4, 0.5, 0.25)
        with moved(g, at((0, 2.0, 0.6), (0, -90, 0))):
            shark_fin(g.Blue, 1.35, 0.4)
        for s in (-1, 1):
            with moved(g, at((s * 1.4, 1.3, 0.5), (0, -90, 0))):
                with moved(g, xform((0, 0, 0), (62 * s, 0, 0))):
                    shark_fin(g.Blue, 0.9, 0.34)
    with moved(g, at((-4.85, TOP, -1.5), (0, -58, 0))):
        for z in (-0.4, 0.5):
            box(g.Frame, (0, 0.16, z), (0.6, 0.32, 0.12))
    # vice and a tin on the bench
    with moved(g, at((-5.0, TOP, 1.35))):
        box(g.Dark, (0, 0.12, 0), (0.7, 0.24, 0.6))
        box(g.Blue, (0, 0.45, 0.2), (0.6, 0.5, 0.24))
        box(g.Blue, (0, 0.45, -0.22), (0.6, 0.5, 0.2))
        g.Steel.cyl((0, 0.42, -0.3), (0, 0.42, -0.75), 0.07, 0.07, segs=6)
        g.Steel.cyl((-0.3, 0.42, -0.7), (0.3, 0.42, -0.7), 0.045, 0.045, segs=5)


def tool_wall(g):
    """on the pegboard: wrenches by size, saw, hammer, rollers; a shelf with paint at each end"""
    zf = 2.96
    for x, y, L, grip in ((-2.35, 6.15, 2.7, g.Coral), (-3.05, 6.4, 2.2, g.Sun), (-3.65, 6.6, 1.8, g.Hull)):
        with moved(g, at((x, y, zf))):
            wrench(g.Steel, L, 0.1 + 0.075 * L, 0.12)
            box(grip, (0, 0, 0), (0.18 + 0.075 * L, L * 0.38, 0.18))
    # saw, handle up
    with moved(g, at((-4.65, 6.3, zf))):
        teeth = []
        for i in range(6):
            teeth += [(0.42 - 0.035 * i, 0.75 - 0.37 * i), (0.3 - 0.035 * i, 0.58 - 0.37 * i)]
        slab(g.Steel, [(-0.3, 0.9), (0.42, 0.9)] + teeth + [(0.06, -1.55), (-0.3, -1.55)], -0.04, 0.04)
        g.Coral.tube([(-0.28, 0.85, 0), (-0.32, 1.35, 0), (0.05, 1.55, 0), (0.42, 1.3, 0), (0.42, 0.85, 0)], 0.12, segs=4, loop=True)
    with moved(g, at((2.35, 7.35, zf))):
        roller(g, g.Coral)
    with moved(g, at((3.65, 7.35, zf))):
        roller(g, g.Sun)
    with moved(g, at((4.85, 6.5, zf))):  # mallet
        box(g.LightWood, (0, -0.3, 0), (0.18, 1.9, 0.12))
        box(g.Dark, (0, 0.75, 0), (0.95, 0.5, 0.16))
    # shelf with tins, right end
    g.LightWood.cbox(4.75, 4.2, 2.72, 1.5, 0.14, 0.72, cut=0.04, bevel=0)
    paint_can(g, 4.4, 4.34, 2.7, g.Blue, 0.75)
    paint_can(g, 5.08, 4.34, 2.7, g.Hull, 0.75)
    # work lamps over both ends of the counter
    for x in (-4.75, 4.75):
        g.Dark.cyl((x, 8.65, -2.4), (x, 7.95, -2.4), 0.035, 0.035, segs=4)
        g.Coral.cyl((x, 7.55, -2.4), (x, 7.98, -2.4), 0.54, 0.16, segs=6)
        g.GlowLamps.ico((x, 7.52, -2.4), 0.24, 1)


def roof(g):
    """sign, the boat that peeks over it, propeller and crossed wrenches"""
    sx, sy, sz = SIGN_AT
    box(g.SignBoard, SIGN_AT, SIGN_SIZE)
    back = sz + 0.14
    box(g.SignFrame, (sx, sy, back + 0.02), (7.8, 2.4, 0.24))
    for s in (-1, 1):
        box(g.SignFrame, (sx, sy + s * 1.13, sz - 0.02), (8.0, 0.26, 0.42))
        box(g.SignFrame, (sx + s * 3.87, sy, sz - 0.02), (0.26, 2.0, 0.42))
        for t in (-1, 1):
            box(g.Brass, (sx + s * 3.9, sy + t * 1.18, sz - 0.2), (0.34, 0.34, 0.14))
        beam(g.Frame, (s * 2.9, 9.3, back + 0.2), (s * 2.9, 11.2, back + 0.2), 0.26, 0.2, up=(1, 0, 0))
        beam(g.Frame, (s * 2.9, 10.9, back + 0.2), (s * 2.9, 9.75, -2.3), 0.2, 0.2)
    # the boat: teal like the hulls you can buy, cream rail, coral stripe, big eyes
    b = Boat(7.7, 5.0, 2.4, 0.85, 10.62, -0.15, keel=0.5, rake=0.75)
    b.hull(g.Hull)
    b.rail(g.Cream, 0.18, n=9, segs=5)
    b.rail(g.Coral, 0.1, 0.0, 0.58, 0.36, 4, 4)
    b.eyes(g.EyeWhite, g.Dark, 0.83, 0.42, 0.64, 0.42)
    tip = b.point(1, 0)
    g.Cream.cbox(0, tip.y - 0.14, tip.z + 0.12, 0.8, 0.4, 0.62, cut=0.1, bevel=0.08)
    top = b.top(0)
    box(g.LightWood, (0, top + 0.03, 2.0), (4.0, 0.1, 3.2))  # deck boards
    box(g.LightWood, (0, top + 0.05, -0.9), (4.0, 0.1, 1.9))
    with moved(g, at((0, top + 0.05, 0.9), (0, -90, 0))):  # shark fin, the first boat part he sells
        shark_fin(g.Blue, 1.2, 0.34)
    with moved(g, at((0, top - 0.1, 3.95), (0, 0, 0), 0.8)):
        outboard(g, g.Coral)
    for z in (-1.7, 1.9):  # cradle
        y = 9.12 + (z + 4.12) * 0.118
        box(g.Frame, (0, y + 0.32, z), (3.0, 0.7, 0.4))
        for s in (-1, 1):
            beam(g.Frame, (s * 1.4, y + 0.3, z), (s * 2.3, y + 1.95, z), 0.36, 0.3)
    # left: propeller on a bracket. Right: crossed wrenches on a round plaque
    px, py, pz = 5.3, 10.72, -3.5
    with moved(g, at((px, py, pz))):
        for k in range(4):
            with moved(g, at((0, 0, 0), (0, 0, 90 * k))):
                blade = [(-0.12, 0.2), (0.16, 0.2), (0.5, 0.62), (0.52, 1.02), (0.2, 1.32), (-0.18, 1.2), (-0.3, 0.75)]
                extrude(g.Propeller, blade, -0.05, 0.05, lambda u, v, w: (u, v, w + u * 0.42))
        g.Propeller.cyl((0, 0, 0.3), (0, 0, -0.3), 0.3, 0.3, segs=8)
        g.Coral.cyl((0, 0, -0.3), (0, 0, -0.62), 0.26, 0.08, segs=8)
        g.Dark.cyl((0, 0, 0.3), (0, 0, 0.62), 0.12, 0.12, segs=6)
    beam(g.Frame, (px, 9.2, pz + 0.7), (px, 11.1, pz + 0.7), 0.4, 0.26, up=(1, 0, 0))
    with moved(g, at((-px, py, pz + 0.2))):
        disc(g.Hull, (0, 0, 0.0), 1.2, 0.2, 12, "z")
        torus(g.Coral, 1.2, 0.14, 12, 4)
        for s in (-1, 1):
            with moved(g, at((0, 0, -0.09 if s > 0 else -0.21), (0, 0, 45 * s))):
                wrench(g.Steel, 3.0, 0.24, 0.12)
        g.Brass.cyl((0, 0, -0.1), (0, 0, -0.38), 0.27, 0.2, segs=6)
    beam(g.Frame, (-px, 9.2, pz + 0.55), (-px, 11.1, pz + 0.55), 0.4, 0.26, up=(1, 0, 0))


def parts_for_sale(g):
    """beside the counter: outboard on a stand (x > 0), tyres with a dragon bow on a crate (x < 0), a shark fin"""
    ex, ez = 7.4, -2.0
    for s in (-1, 1):
        beam(g.Frame, (ex + s * 0.62, 0.05, ez - 0.55), (ex + s * 0.1, 2.35, ez), 0.18, 0.18)
        beam(g.Frame, (ex + s * 0.62, 0.05, ez + 0.55), (ex + s * 0.1, 2.35, ez), 0.18, 0.18)
        beam(g.Frame, (ex + s * 0.47, 0.6, ez - 0.45), (ex + s * 0.47, 0.6, ez + 0.45), 0.12, 0.12)
    box(g.Frame, (ex, 2.3, ez), (0.9, 0.7, 0.24))
    with moved(g, at((ex, 2.5, ez - 0.45), (0, 180, 0), 0.92)):
        outboard(g, g.Sun)
    # tyre bumpers
    for x, y, z, r in ((-7.35, 0.33, -1.75, (90, 0, 0)), (-7.24, 0.99, -1.62, (84, 0, 5))):
        with moved(g, at((x, y, z), r)):
            torus(g.Tyres, 0.62, 0.36, 10, 6, 0.92)
    # dragon bow on a crate
    with moved(g, at((-7.3, 0, 0.75), (0, 24, 0))):
        g.LightWood.cbox(0, 0, 0, 1.5, 1.2, 1.5, cut=0.04, bevel=0)
        for y in (0.14, 1.06):
            box(g.Frame, (0, y, 0), (1.58, 0.22, 1.58))
        dragon(g)
    # shark fin leaning on the counter, with a price tag
    with moved(g, at((-4.1, FLOOR, CZ - 0.62), (12, 0, 0), 1.22)):
        shark_fin(g.Blue, 1.12, 0.2)
        box(g.Cream, (-0.11, 0.1, 0), (2.1, 0.24, 0.3))
        for x in (-0.7, 0.55):
            box(g.Brass, (x, 0.12, 0), (0.13, 0.13, 0.36))


def dragon(g):
    """blocky dragon figurehead, neck up from y = 1.2, looking to -Z"""
    v = g.Violet
    for y, z, w, d, rx in ((1.45, 0.3, 0.85, 0.95, 12), (1.95, 0.16, 0.76, 0.82, 18), (2.45, 0.1, 0.68, 0.72, 0), (2.92, 0.12, 0.66, 0.7, -10)):
        box(v, (0, y, z), (w, 0.62, d), r=(rx, 0, 0))
        box(g.Sun, (0, y - 0.02, z - d / 2 - 0.02), (w * 0.6, 0.42, 0.12), r=(rx, 0, 0))
        box(g.Coral, (0, y + 0.1, z + d / 2 + 0.06), (0.14, 0.4, 0.34), r=(rx + 30, 0, 0))
    box(v, (0, 3.5, -0.05), (0.95, 0.8, 0.95))
    box(v, (0, 3.42, -0.85), (0.7, 0.4, 0.8), taper=0.86)
    box(v, (0, 3.1, -0.72), (0.6, 0.16, 0.8), r=(-10, 0, 0))
    for s in (-1, 1):
        box(g.EyeWhite, (s * 0.46, 3.62, -0.3), (0.12, 0.36, 0.36))
        box(g.Dark, (s * 0.51, 3.61, -0.36), (0.08, 0.2, 0.17))
        box(g.Sun, (s * 0.3, 4.12, 0.3), (0.18, 0.7, 0.2), r=(38, 0, -10 * s), taper=0.4)
        box(g.EyeWhite, (s * 0.25, 3.2, -1.1), (0.1, 0.2, 0.1))
        box(g.Coral, (s * 0.62, 3.35, 0.3), (0.12, 0.5, 0.5), r=(0, -30 * s, 0))


def behind(g):
    """the back of the wall: crossed oars and a life ring, so it looks finished from behind"""
    for s in (-1, 1):
        with moved(g, at((0, 5.0, 3.5 + (0.1 if s > 0 else 0.24)), (0, 0, 52 * s))):
            box(g.LightWood, (0, 0, 0), (0.22, 5.6, 0.12))
            slab(g.Coral if s > 0 else g.Hull, [(-0.2, 2.7), (0.2, 2.7), (0.42, 3.2), (0.42, 4.3), (0.25, 4.5), (-0.25, 4.5), (-0.42, 4.3), (-0.42, 3.2)], -0.07, 0.07)
            box(g.Cream, (0, 3.95, 0), (0.86, 0.24, 0.16))
    with moved(g, at((0, 5.0, 3.78))):
        life_ring(g, 1.05, 0.31, 0.7)


# ------------------------------------------------------------------------------------------ finish, checks, export
def finish(g):
    empty = bpy.data.objects.new(NAME, None)
    bpy.context.scene.collection.objects.link(empty)
    lo, hi = [1e9] * 3, [-1e9] * 3
    parts = {}
    order = list(PARTS)
    for p in sorted(g.parts, key=lambda q: order.index(q.suffix)):
        pts = [bm.B2R(v.co) for v in p.bm.verts]
        a, b = [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]
        lo, hi = [min(x, y) for x, y in zip(lo, a)], [max(x, y) for x, y in zip(hi, b)]
        obj = p.finish(empty)
        kb.preview_material(obj, p)
        if p.material == "Metal":  # a little shine in the pictures
            s = next(n for n in obj.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            s.inputs["Roughness"].default_value, s.inputs["Specular IOR Level"].default_value = 0.4, 0.5
        parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": 0.0, "collide": p.collide, "fidelity": p.fidelity,
                           "smooth": False, "tris": sum(len(f.vertices) - 2 for f in obj.data.polygons),
                           "size": [round(y - x, 3) for x, y in zip(a, b)], "center": [round((x + y) / 2, 3) for x, y in zip(a, b)]}
    tris = sum(p["tris"] for p in parts.values())
    print("ITEM", NAME, "tris", tris, "parts", len(parts), "box", [round(v, 2) for v in lo], [round(v, 2) for v in hi])
    for n, p in parts.items():
        print("  ", n, p["tris"], p["size"], "at", p["center"])
    problems = check(empty)
    if tris > 7000:
        problems.append("TOO MANY TRIANGLES")
    if len(parts) > 26:
        problems.append("TOO MANY PARTS")
    print("CHECK", problems or "clean")
    info = {"bboxMin": [round(v, 4) for v in lo], "bboxMax": [round(v, 4) for v in hi], "parts": parts, "id": NAME, "note": g.model.note,
            "kind": "stand", "front": "-Z", "spots": {"Rivet": list(RIVET_AT), "Sign": list(SIGN_AT), "Prompt": [0, 4, -3.6]},
            "sign": {"part": "SignBoard", "center": list(SIGN_AT), "size": list(SIGN_SIZE)}, "glow": {"parts": ["GlowLamps"], "color": list(PARTS["GlowLamps"][0])}}
    return empty, info, problems


def check(empty):
    """every piece closed and facing outwards; nothing in Rivet's space, in front of him or in front of the sign"""
    import bmesh
    from mathutils.bvhtree import BVHTree
    bad = []
    for o in empty.children:
        part = o.name.split("__")[1]
        me = bmesh.new()
        me.from_mesh(o.data)
        seen = set()
        for f in me.faces:
            if f in seen:
                continue
            todo, piece = [f], []
            seen.add(f)
            while todo:
                q = todo.pop()
                piece.append(q)
                for e in q.edges:
                    if len(e.link_faces) != 2:
                        bad.append(f"OPEN {part}")
                    for r in e.link_faces:
                        if r not in seen:
                            seen.add(r)
                            todo.append(r)
            mid = sum((q.calc_center_median() for q in piece), Vector()) / len(piece)
            vol = 0.0
            for q in piece:
                vs = [v.co - mid for v in q.verts]
                vol += sum(vs[0].dot(vs[i].cross(vs[i + 1])) for i in range(1, len(vs) - 1)) / 6
            if vol <= 1e-7:
                bad.append(f"INSIDE OUT {part} {vol:.6f} at {[round(c, 1) for c in bm.B2R(mid)]}")
        me.free()
        tree = BVHTree.FromPolygons([v.co for v in o.data.vertices], [list(p.vertices) for p in o.data.polygons])
        # rays from the customers' side: to Rivet's face and body, and to the sign
        for x0, x1, y0, y1, z_to, what in ((-3.85, 3.85, 3.43, 8.18, 2.8, "RIVET"), (-3.68, 3.68, 9.22, 11.18, SIGN_AT[2] - 0.11, "SIGN")):
            for i in range(41):
                for j in range(25):
                    x, y = x0 + (x1 - x0) * i / 40, y0 + (y1 - y0) * j / 24
                    hit = tree.ray_cast(bm.R2B(x, y, -30), bm.R2B(0, 0, 1), 30 + z_to)
                    if hit[0]:
                        bad.append(f"{what} hidden by {part} at {x:.1f}, {y:.1f}")
        # his own space, looked through from above and from the side
        for i in range(27):
            for j in range(16):
                hit = tree.ray_cast(bm.R2B(-3.9 + 0.3 * i, 8.0, -0.9 + 0.25 * j), bm.R2B(0, -1, 0), 8.0 - FLOOR - 0.02)
                if hit[0]:
                    bad.append(f"SPACE taken by {part} at {[round(c, 1) for c in bm.B2R(hit[0])]}")
    return sorted(set(bad))


LUAU = r'''-- Written by assets/blender/make_rivet_garage.py. Run in Studio (Edit) after inserting the uploaded RivetKit.glb as
-- ServerStorage.RivetKitImport. Safe to run again: it replaces only ServerStorage.RivetKit.%(name)s.
-- The finished template: pivot = bottom centre, FRONT (counter, sign, customers) = -Z of the pivot, so
-- template:PivotTo(spot) with a spot that looks at the customers is right WITHOUT an extra half turn.
-- (Unlike the older ServerStorage.FishermanKit, whose stall faces +Z.) The mesh parts themselves keep the importer's
-- half turn, so the customers' side of SignBoard is its Back face: use the attribute SignFace for the SurfaceGui.
-- one line: name|box min|box max|part=r,g,b,material,transparency,collide(0/1),fidelity,centre x,y,z;...
local MANIFEST = [==[
%(row)s
]==]
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild("RivetKitImport")
assert(src, "RivetKitImport missing")
local folder = SS:FindFirstChild("RivetKit")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "RivetKit"
	folder.Parent = SS
end
local found = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local part = d.Name:match("^%(name)s__(.+)$")
		if part then
			found[part] = d
		end
	end
end
local FLIP = CFrame.Angles(0, math.pi, 0) -- the importer hands meshes over turned half round
local report, bad = {}, 0
local function v3(a, b, c)
	return Vector3.new(tonumber(a), tonumber(b), tonumber(c))
end
local name, lo, hi, list = MANIFEST:match("([^|\n]+)|([^|]+)|([^|]+)|([^\n]+)")
local lowest, highest = v3(table.unpack(lo:split(","))), v3(table.unpack(hi:split(",")))
local tpl = Instance.new("Model")
tpl.Name = name
local ref, want, count = nil, {}, 0
for item in list:gmatch("[^;]+") do
	local part, spec = item:match("^(.-)=(.+)$")
	local s = spec:split(",")
	local p = found[part]
	if not p then
		table.insert(report, "NO PART " .. part)
		bad += 1
		continue
	end
	count += 1
	want[part] = v3(s[8], s[9], s[10])
	ref = ref or p.CFrame
	local np = p:Clone()
	for _, c in np:GetChildren() do
		c:Destroy()
	end
	np.Name = part
	np.CFrame = FLIP * ref:ToObjectSpace(p.CFrame)
	np.Color = Color3.fromRGB(tonumber(s[1]), tonumber(s[2]), tonumber(s[3]))
	np.Material = (Enum.Material :: any)[s[4]]
	np.Transparency = tonumber(s[5])
	np.CastShadow = np.Transparency == 0 and np.Material ~= Enum.Material.Neon
	np.Anchored = true
	np.CanTouch = false
	np.CanCollide = s[6] == "1"
	np.CanQuery = np.CanCollide
	pcall(function()
		np.CollisionFidelity = if np.CanCollide then (Enum.CollisionFidelity :: any)[s[7]] else Enum.CollisionFidelity.Box
	end)
	np.Parent = tpl
end
assert(count > 0, "RivetKitImport holds no %(name)s__ meshes")
-- the pivot goes back to the middle of the floor
local mn, mx = Vector3.one * math.huge, -Vector3.one * math.huge
for _, p in tpl:GetChildren() do
	local h = p.Size / 2
	for k = 0, 7 do
		local c = p.CFrame:PointToWorldSpace(Vector3.new(if k %% 2 == 0 then h.X else -h.X, if k // 2 %% 2 == 0 then h.Y else -h.Y, if k // 4 == 0 then h.Z else -h.Z))
		mn, mx = mn:Min(c), mx:Max(c)
	end
end
for _, p in tpl:GetChildren() do
	p.CFrame = p.CFrame - (mn - lowest)
end
tpl.WorldPivot = CFrame.new()
-- checks: whole size, and every part where Blender had it (this also catches a stand that faces the wrong way)
if ((mx - mn) - (highest - lowest)).Magnitude > 0.2 then
	table.insert(report, ("SIZE is %%s, should be %%s"):format(tostring(mx - mn), tostring(highest - lowest)))
	bad += 1
end
for _, p in tpl:GetChildren() do
	local off = (p.Position - want[p.Name]).Magnitude
	if off > 0.15 then
		table.insert(report, ("%%s is %%.2f studs off"):format(p.Name, off))
		bad += 1
	end
end
local sign = tpl:FindFirstChild("SignBoard")
if sign then
	-- which face of the part looks at the customers (-Z)
	local front = if sign.CFrame.LookVector.Z < -0.9 then "Front" elseif sign.CFrame.LookVector.Z > 0.9 then "Back" else "?"
	sign:SetAttribute("SignFace", front)
	table.insert(report, ("SignBoard at %%s, customers see its %%s face"):format(tostring(sign.Position), front))
	if sign.Position.Z > 0 or front == "?" then
		table.insert(report, "FACES THE WRONG WAY")
		bad += 1
	end
end
tpl:SetAttribute("RivetAt", Vector3.new(%(rivet)s)) -- his feet, from the pivot; he looks to -Z
local was = folder:FindFirstChild(name)
if was then
	was:Destroy()
end
tpl.Parent = folder
if bad == 0 then
	src:Destroy()
end
table.insert(report, ("RivetKit.%%s: %%d parts, %%s, front = -Z of the pivot"):format(name, count, if bad == 0 then "clean" else bad .. " problems (RivetKitImport kept)"))
local text = table.concat(report, "\n")
print(text)
return text
'''


def export(empty, info):
    models = os.path.join(ROOT, "models")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (empty, *empty.children):
        ob.select_set(True)
    glb = os.path.join(models, KIT + ".glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=True, export_animations=False)
    with open(os.path.join(models, KIT + "_manifest.json"), "w", newline="\n") as fh:
        json.dump({"version": 1, "models": {NAME: info}}, fh, indent=1)
    rows = ["%s=%d,%d,%d,%s,%g,%d,%s,%s" % (n, *p["color"], p["material"], p["transparency"], p["collide"], p["fidelity"], ",".join("%.3f" % c for c in p["center"]))
            for n, p in info["parts"].items()]
    line = "|".join([NAME] + [",".join("%.3f" % v for v in info[k]) for k in ("bboxMin", "bboxMax")] + [";".join(rows)])
    with open(os.path.join(models, KIT + "_import.luau"), "w", newline="\n") as fh:
        fh.write(LUAU % {"row": line, "name": NAME, "rivet": ", ".join("%g" % v for v in RIVET_AT)})
    print("EXPORTED", glb, os.path.getsize(glb))


# ------------------------------------------------------------------------------------------ previews
def stand_in():
    """a plain blue and black block penguin of Rivet's size, for the pictures only (never exported)"""
    m = bm.Model("RivetStandIn")
    bm.MODELS.pop()
    black, blue, white, orange, steel = (m.part(n, c) for n, c in (("Black", (38, 46, 66)), ("Blue", (48, 110, 205)), ("White", (240, 245, 250)), ("Orange", (240, 150, 50)), ("Steel", (150, 180, 205))))
    orange.cbox(0, 0, -0.6, 2.1, 0.3, 1.1)
    blue.cbox(0, 0.3, 0, 3.1, 2.1, 2.9, cut=0.7, bevel=0.1)
    black.cbox(0, 2.4, 0.1, 3.0, 2.6, 2.6, cut=0.7, bevel=0.3)
    black.cbox(0, 4.9, 0.1, 2.2, 2.25, 2.1, cut=0.4, bevel=0.3)
    blue.cbox(0, 2.4, -1.25, 1.5, 1.5, 0.3)
    white.cbox(0, 3.9, -1.0, 1.4, 1.9, 0.5)
    orange.cbox(0, 5.1, -1.4, 0.7, 0.4, 1.0)
    steel.cbox(0, 6.0, -1.05, 1.5, 0.6, 0.3)
    beam(black, (-1.4, 4.6, 0), (-2.1, 2.5, -0.3), 0.8, 0.35)
    beam(black, (1.4, 4.3, 0), (2.3, 5.0, -0.7), 0.8, 0.35)
    beam(steel, (1.3, 3.0, -0.9), (3.0, 6.0, -0.5), 0.35, 0.25)
    box(steel, (3.2, 6.35, -0.45), (1.0, 0.9, 0.35), r=(0, 0, -30))
    root = bpy.data.objects.new("RivetStandIn", None)
    bpy.context.scene.collection.objects.link(root)
    for p in m.parts:
        kb.preview_material(p.finish(root), p)
    root.location = bm.R2B(*RIVET_AT)
    return root


VIEWS = {  # camera, target, lens
    "Front": ((0, 7.5, -31), (0, 7.2, 0), 58),
    "ThreeQuarter": ((-17, 9.5, -25), (0, 6.7, -0.4), 55),
    "Other": ((17, 9.5, -25), (0, 6.7, -0.4), 55),
    "Back": ((13, 10, 27), (0, 6.9, 0), 55),
    "Player": ((3, 6.5, -15), (0, 6.6, 0), 32),
    "Goods": ((-1.5, 7.0, -11), (-3.4, 3.2, -1.5), 45),
    "Goods2": ((2.5, 6.5, -11), (4.6, 3.2, -1.5), 45),
    "Roof": ((-4, 12.5, -18), (0, 11.3, -2), 60),
}


def previews(out, names):
    st = kb.Studio()
    st.person.location = (0, 0, -500)
    st.sky.inputs["Color"].default_value = (*[bm.srgb_to_lin(c) for c in (150, 208, 246)], 1)
    st.fill.inputs["Color"].default_value = (0.74, 0.84, 1.0, 1)
    st.fill.inputs["Strength"].default_value = 0.75
    st.sun.data.energy, st.sun.data.color = 2.9, (1.0, 0.95, 0.86)
    st.sun.rotation_euler = (-bm.R2B(-0.55, 1.0, -0.8)).to_track_quat("-Z", "Y").to_euler()
    st.rim.data.energy, st.rim.data.color = 0.5, (0.85, 0.92, 1.0)
    st.floor.data.materials.append(kb.simple_mat("PlazaFloor", (206, 176, 138)))
    st.sc.eevee.taa_render_samples = 16 if QUICK else 48
    res = int(OPT.get("res", "800" if QUICK else "1200"))
    for n in names:
        cam, to, lens = VIEWS[n]
        st.shoot(cam, to, lens, os.path.join(out, f"{KIT}_{n}.png"), res, res)
        print("PICTURE", n)


def main():
    bm.clear_scene()
    g = Kit()
    for build in (shell, counter, counter_goods, tool_wall, roof, parts_for_sale, behind):
        build(g)
    bm.MODELS.clear()
    empty, info, problems = finish(g)
    out = OPT.get("out") or os.path.join(ROOT, "previews")
    os.makedirs(out, exist_ok=True)
    if not QUICK:
        if problems:
            sys.exit("not exported: " + "; ".join(problems[:20]))
        export(empty, info)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", KIT + ".blend"), compress=True)
    stand_in()
    previews(out, OPT["views"].split(",") if "views" in OPT else ["Front", "ThreeQuarter", "Back"])


if __name__ == "__main__":
    main()
