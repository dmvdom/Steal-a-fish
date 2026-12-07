# Boat kit (2026-12-04): the seven boat hulls you sail to the nests (one per Speed tier), the claw
# crane + claw head that grabs eggs from the surface, and the Boat Workshop that replaces the
# Current Treadmill (runway you run on + a paddle wheel it turns + a cradle showing your boat).
# Sunset Lagoon look: warm driftwood, sand cream, coral pink, sea-glass teal, brushed metal, with
# box-mob touches (big blocky eyes on every bow).
#
#   blender --background --factory-startup --python make_boats.py -- "<assets folder>"
#
# Writes assets/models/BoatKit.glb (+ BoatKit_manifest.json, BoatKit_import.luau for Studio),
# src/shared/BoatKit.luau, assets/blender/BoatKit.blend and previews assets/previews/BoatKit*.png.
# Same conventions as make_base_props.py: Roblox coordinates, 1 unit = 1 stud, origin = bottom
# centre, front (bow) = -Z. Skins recolour the parts named Hull, Trim and Accent at runtime.
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(1205)

# Sunset Lagoon palette
DRIFT = (168, 128, 96)
DRIFT_D = (118, 84, 62)
CREAM = (250, 236, 210)
TEAL = (40, 180, 175)
TEAL_D = (25, 120, 125)
SEAGLASS = (130, 225, 205)
CORAL = (255, 122, 112)
CORAL_D = (220, 88, 96)
ROPE = (226, 200, 146)
TEAK = (176, 122, 80)
METAL = (196, 200, 206)
RUBBER = (44, 46, 54)
DARK = (52, 48, 60)
GLOW = (90, 255, 220)
SUN = (255, 196, 92)
WHITE = (250, 250, 246)

ITEMS = []


def item(name, note, extra=None):
    m = bm.Model(name, note)
    ITEMS.append((m, {"id": name, "note": note, "spots": {}, **(extra or {})}))
    return m


def spot(key, p):
    ITEMS[-1][1]["spots"][key] = [float(p[0]), float(p[1]), float(p[2])]


def obox(part, c, ax, ay, az):
    """Oriented box: centre c and three half-axis vectors (Roblox coords)."""
    c, ax, ay, az = Vector(c), Vector(ax), Vector(ay), Vector(az)
    vs = {}
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                vs[(i, j, k)] = part.vv(c + ax * i + ay * j + az * k)
    quads = [((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)),
             ((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)),
             ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1))]
    part._closed([part.f([vs[q] for q in quad]) for quad in quads])


# ---------------------------------------------------------------------------------------------
# Hull loft: U-shaped sections from the stern (t = 0, +Z) to the bow (t = 1, -Z)
# ---------------------------------------------------------------------------------------------
class HullShape:
    def __init__(self, L, B, D, rise=0.5, y0=0.0, bow_t=0.42, stern_w=0.86, side=0.55, belly=0.7, keel_rise=0.6, sharp=1.0):
        self.L, self.B, self.D, self.rise, self.y0 = L, B, D, rise, y0
        self.bow_t, self.stern_w, self.side, self.belly, self.keel_rise, self.sharp = bow_t, stern_w, side, belly, keel_rise, sharp

    def z(self, t):
        return self.L / 2 - t * self.L

    def hw(self, t):
        if t < self.bow_t:
            return self.B / 2 * (self.stern_w + (1 - self.stern_w) * (t / self.bow_t) ** 0.5)
        u = (t - self.bow_t) / (1 - self.bow_t)
        return self.B / 2 * max(0.035, (1 - u ** (2.0 / self.sharp)) ** 0.5)

    def top(self, t):
        return self.y0 + self.D + self.rise * max(0.0, (t - 0.45) / 0.55) ** 2

    def bottom(self, t):
        return self.y0 + self.D * self.keel_rise * max(0.0, (t - 0.55) / 0.45) ** 1.6

    def point(self, t, th):
        c, s = math.cos(th), math.sin(th)
        x = self.hw(t) * math.copysign(abs(c) ** self.side, c)
        y = self.top(t) - (self.top(t) - self.bottom(t)) * abs(s) ** self.belly
        return (x, y, self.z(t))

    def build(self, part, stations=16, n=12):
        rings = []
        for i in range(stations + 1):
            t = i / stations
            rings.append([part.vv(self.point(t, math.pi * k / n)) for k in range(n + 1)])
        faces = []
        for a, b in zip(rings[:-1], rings[1:]):
            m = len(a)
            for k in range(m):
                faces.append(part.f([a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]]))
        faces.append(part.f(list(reversed(rings[0]))))
        faces.append(part.f(rings[-1]))
        part._closed(faces)

    def rail(self, part, r=0.13, side=1, t0=0.0, t1=1.0, drop=0.0, n=14):
        pts = []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            x = side * (self.hw(t) + r * 0.3)
            pts.append((x, self.top(t) - drop, self.z(t)))
        part.tube(pts, r, segs=6)

    def side_at(self, t, h):
        """Point on the hull side at height fraction h (0 = top, 1 = keel) plus the outward normal."""
        th = math.asin(min(0.999, h ** (1 / self.belly)))  # invert the belly curve roughly
        p = Vector(self.point(t, th))
        dt = 0.02
        q = Vector(self.point(min(1, t + dt), th))
        tang = (q - p).normalized()
        nrm = Vector((1, 0, 0)) - tang * tang.x
        return p, nrm.normalized(), tang


def bow_eyes(white, dark, hs, t=0.74, h=0.38, size=0.42):
    """Box-mob eyes: a white block with a dark pupil on each side of the bow."""
    size *= 1.35
    for side in (-1, 1):
        p, nrm, tang = hs.side_at(t, h)
        p = Vector((p.x * side, p.y, p.z))
        nrm = Vector((nrm.x * side, nrm.y, nrm.z))
        tang = Vector((tang.x * side, tang.y, tang.z))
        up = nrm.cross(tang).normalized()
        if up.y < 0:
            up = -up
        obox(white, p + nrm * 0.05, tang * size, up * size * 1.05, nrm * 0.08)
        obox(dark, p + nrm * 0.14 - tang * size * 0.28 + up * size * 0.05, tang * size * 0.42, up * size * 0.5, nrm * 0.06)


def outboard(m, x, y, z, scale=1.0, cowl_part=None):
    def get(suffix, color, mat):
        return next((p for p in m.parts if p.suffix == suffix), None) or m.part(suffix, color, mat)
    dark = cowl_part or get("Motor", DARK, "SmoothPlastic")
    metal = get("MotorMetal", METAL, "Metal")  # one part per model, even with twin outboards
    s = scale
    dark.cbox(x, y + 0.2 * s, z + 0.35 * s, 0.75 * s, 0.95 * s, 0.9 * s, cut=0.15 * s, bevel=0.12 * s)
    metal.cyl((x, y + 0.25 * s, z + 0.45 * s), (x, y - 1.0 * s, z + 0.45 * s), 0.13 * s, 0.13 * s, segs=8)
    metal.cyl((x, y - 1.0 * s, z + 0.35 * s), (x, y - 1.0 * s, z + 0.75 * s), 0.18 * s, 0.12 * s, segs=8)
    for k in range(3):
        a = TAU * k / 3
        metal.cbox(x + math.cos(a) * 0.22 * s, y - 1.2 * s + math.sin(a) * 0.22 * s - 0.1 * s, z + 0.78 * s, 0.14 * s, 0.25 * s, 0.06 * s, cut=0.02, bevel=0.01)


def seat_block(part, x, y, z, w=1.4, d=1.2, back=True, cushion=None):
    part.cbox(x, y, z, w, 0.45, d, cut=0.12, bevel=0.08)
    if back:
        part.cbox(x, y + 0.45, z + d / 2 - 0.12, w, 0.9, 0.24, cut=0.08, bevel=0.06)
    if cushion:
        cushion.cbox(x, y + 0.45, z - 0.05, w - 0.2, 0.12, d - 0.4, cut=0.08, bevel=0.04)


def windscreen(glass, frame, x, y, z, w, h, lean=0.35):
    c = Vector((x, y + h / 2, z))
    up = Vector((0, h / 2, lean * h / 2))
    obox(glass, c, (w / 2, 0, 0), up, (0, 0, 0.05))
    frame.tube([(x - w / 2, y, z - lean * h / 2), (x - w / 2, y + h, z + lean * h / 2), (x + w / 2, y + h, z + lean * h / 2), (x + w / 2, y, z - lean * h / 2)], 0.07, segs=5)


def pennant(pole, flag, x, y, z, h=1.6):
    pole.cyl((x, y, z), (x, y + h, z), 0.05, 0.04, segs=6)
    flag.dtri((x, y + h - 0.05, z), (x, y + h - 0.6, z), (x, y + h - 0.35, z + 0.8))


# ---------------------------------------------------------------------------------------------
# Hulls
# ---------------------------------------------------------------------------------------------
def raft():
    m = item("Raft", "Tier 1: driftwood log raft with a rope-lashed crate seat and a little sail")
    logs = m.part("Hull", DRIFT, "Wood")
    rope = m.part("Trim", ROPE, "Fabric")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    sail = m.part("Accent", CREAM, "Fabric")
    mast = m.part("Mast", DRIFT_D, "Wood")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    L = 7.0
    for k, x in enumerate((-2.0, -1.0, 0.0, 1.0, 2.0)):
        ext = rng.uniform(-0.25, 0.25)
        r = 0.48 + rng.uniform(-0.04, 0.04)
        logs.cyl((x, r, L / 2 + ext), (x, r, -L / 2 + ext - (0.4 if k == 2 else 0)), r, r * 0.95, segs=9, phase=rng.uniform(0, 1))
        for zz in (L / 2 + ext, -L / 2 + ext - (0.4 if k == 2 else 0)):
            logs.ico((x, r, zz), r * 0.92, 1, scale=(1, 1, 0.35))
    for zc in (2.4, -2.2):
        pts = [(-2.55, 0.5, zc), (-2.3, 1.02, zc), (2.3, 1.02, zc), (2.55, 0.5, zc), (2.3, -0.02, zc), (-2.3, -0.02, zc)]
        rope.tube(pts, 0.08, segs=5, loop=True)
    deck.cbox(0, 0.9, 1.2, 1.7, 0.75, 1.5, cut=0.1, bevel=0.06)
    rope.tube([(-0.86, 1.3, 0.45), (-0.86, 1.3, 1.95)], 0.06, segs=5)
    rope.tube([(0.86, 1.3, 0.45), (0.86, 1.3, 1.95)], 0.06, segs=5)
    mast.cyl((0, 0.9, -1.6), (0, 5.0, -1.6), 0.13, 0.1, segs=7)
    mast.cyl((-1.2, 1.9, -1.6), (1.2, 1.9, -1.6), 0.07, 0.07, segs=6)
    sail.dquad((-1.15, 1.95, -1.55), (1.15, 1.95, -1.55), (0.9, 4.7, -1.62), (-0.9, 4.7, -1.62))
    sail.dtri((-0.15, 5.0, -1.6), (-0.15, 4.55, -1.6), (-0.15, 4.8, -2.4))
    # box-mob eyes on the front log ends
    for sx in (-0.55, 0.55):
        obox(white, (sx, 0.95, -3.95), (0.28, 0, 0), (0, 0.3, 0), (0, 0, 0.06))
        obox(pupil, (sx + (0.06 if sx > 0 else -0.06), 0.97, -4.03), (0.13, 0, 0), (0, 0.15, 0), (0, 0, 0.05))
    spot("seat", (0, 1.65, 1.2))
    spot("crane", (1.9, 1.0, 2.7))
    spot("cargo", (-1.3, 1.0, 1.6))
    ITEMS[-1][1]["waterline"] = 0.55


def dinghy():
    m = item("Dinghy", "Tier 2: little round-bellied rowing dinghy with an outboard")
    hull = m.part("Hull", CORAL, "SmoothPlastic")
    trim = m.part("Trim", CREAM, "SmoothPlastic")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    acc = m.part("Accent", SUN, "Fabric")
    metal = m.part("Metal", METAL, "Metal")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    hs = HullShape(8.0, 3.6, 1.5, rise=0.45, side=0.7, belly=0.85, keel_rise=0.55)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(trim, 0.14, s, 0.02, 0.98)
    for zc, w in ((1.4, 3.1), (-1.0, 3.2)):
        deck.cbox(0, hs.D + 0.02, zc, w, 0.22, 0.9, cut=0.08, bevel=0.04)
    deck.cbox(0, hs.D - 0.04, 3.2, 2.9, 0.2, 1.0, cut=0.08, bevel=0.04)
    for s in (-1, 1):
        metal.cyl((s * 1.75, hs.D + 0.05, 0.4), (s * 1.75, hs.D + 0.45, 0.4), 0.06, 0.06, segs=6)
        deck.cyl((s * 1.75, hs.D + 0.4, 0.4), (s * 2.4, hs.D - 0.4, 2.6), 0.07, 0.07, segs=6)
        deck.cbox(s * 2.45, hs.D - 0.6, 2.9, 0.12, 0.08, 0.7, cut=0.02, bevel=0.01, rot=0)
    outboard(m, 0, hs.D, 3.95, 0.9)
    pennant(metal, acc, 0, hs.top(1.0) - 0.1, -3.75, 1.4)
    bow_eyes(white, pupil, hs, 0.74, 0.32, 0.36)
    spot("seat", (0, hs.D + 0.24, 1.4))
    spot("crane", (1.4, hs.D, 2.9))
    spot("cargo", (0, hs.D + 0.24, -1.0))
    ITEMS[-1][1]["waterline"] = 0.7


def skiff():
    m = item("Skiff", "Tier 3: flat-bottomed fishing skiff with a centre console")
    hull = m.part("Hull", TEAL, "SmoothPlastic")
    trim = m.part("Trim", CREAM, "SmoothPlastic")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    acc = m.part("Accent", CORAL, "SmoothPlastic")
    glass = m.part("Glass", SEAGLASS, "Glass", transparency=0.35)
    metal = m.part("Metal", METAL, "Metal")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    hs = HullShape(10.0, 4.2, 1.6, rise=0.5, side=0.4, belly=0.45, keel_rise=0.7, bow_t=0.45)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(trim, 0.14, s, 0.02, 0.98)
        hs.rail(acc, 0.1, s, 0.05, 0.85, drop=0.55)
    deck.cbox(0, hs.D, 0.6, 3.6, 0.1, 7.2, cut=0.3, bevel=0.03)
    deck.cbox(0, hs.D + 0.1, -0.4, 1.5, 1.2, 1.1, cut=0.12, bevel=0.08)  # console
    dark.cbox(0, hs.D + 1.3, -0.55, 1.3, 0.12, 0.7, cut=0.06, bevel=0.03)
    metal.cyl((0, hs.D + 1.35, -0.1), (0, hs.D + 1.55, 0.05), 0.06, 0.06, segs=6)
    metal.tube([(0.3 * math.cos(a), hs.D + 1.6 + 0.3 * math.sin(a) * 0.4, 0.1 + 0.3 * math.sin(a) * 0.9) for a in [TAU * k / 10 for k in range(10)]], 0.05, segs=5, loop=True)
    windscreen(glass, metal, 0, hs.D + 1.35, -0.85, 1.5, 0.7)
    seat_block(dark, 0, hs.D + 0.1, 1.2, w=1.5, d=1.1, back=True)
    outboard(m, 0, hs.D, 4.95, 1.05, cowl_part=dark)
    bow_eyes(white, pupil, hs, 0.76, 0.3, 0.38)
    spot("seat", (0, hs.D + 0.55, 1.2))
    spot("crane", (1.6, hs.D + 0.1, 3.4))
    spot("cargo", (0, hs.D + 0.1, -2.4))
    ITEMS[-1][1]["waterline"] = 0.65


def speedboat():
    m = item("Speedboat", "Tier 4: sleek runabout with a wraparound windscreen and racing stripe")
    hull = m.part("Hull", CREAM, "SmoothPlastic")
    trim = m.part("Trim", CORAL, "SmoothPlastic")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    acc = m.part("Accent", TEAL, "SmoothPlastic")
    glass = m.part("Glass", SEAGLASS, "Glass", transparency=0.35)
    metal = m.part("Metal", METAL, "Metal")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    hs = HullShape(12.0, 4.8, 1.75, rise=0.4, side=0.6, belly=0.6, keel_rise=0.65, bow_t=0.38, sharp=1.4)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(metal, 0.1, s, 0.02, 0.97)
        hs.rail(trim, 0.17, s, 0.03, 0.92, drop=0.45)
        hs.rail(acc, 0.09, s, 0.05, 0.8, drop=0.85)
    deck.cbox(0, hs.D, -3.2, 3.2, 0.12, 4.2, cut=0.5, bevel=0.03)  # teak foredeck
    deck.cbox(0, hs.D, 4.6, 4.0, 0.12, 1.6, cut=0.3, bevel=0.03)
    trim.cbox(0, hs.D, 4.6, 3.0, 0.55, 1.1, cut=0.3, bevel=0.15)  # engine hatch
    windscreen(glass, metal, 0, hs.D, -0.7, 3.6, 0.85, 0.45)
    seat_block(dark, -0.85, hs.D, 1.5, w=1.3, d=1.2, back=True, cushion=acc)
    seat_block(dark, 0.85, hs.D, 1.5, w=1.3, d=1.2, back=True, cushion=acc)
    dark.cbox(-0.85, hs.D, -0.1, 1.0, 0.9, 0.5, cut=0.08, bevel=0.06)
    metal.tube([(-0.85 + 0.32 * math.cos(a), hs.D + 1.05 + 0.32 * math.sin(a) * 0.5, 0.25 + 0.32 * math.sin(a) * 0.85) for a in [TAU * k / 10 for k in range(10)]], 0.05, segs=5, loop=True)
    for s in (-1, 1):
        metal.cyl((s * 0.9, 0.35, 6.0), (s * 0.9, 0.35, 6.35), 0.22, 0.2, segs=8)
    bow_eyes(white, pupil, hs, 0.72, 0.34, 0.42)
    spot("seat", (-0.85, hs.D + 0.45, 1.5))
    spot("crane", (1.9, hs.D, 3.3))
    spot("cargo", (0.85, hs.D + 0.45, 1.5))
    ITEMS[-1][1]["waterline"] = 0.75


def hydrofoil():
    m = item("Hydrofoil", "Tier 5: lifts out of the water on metal foils, glowing trim strips")
    hull = m.part("Hull", TEAL_D, "SmoothPlastic")
    trim = m.part("Trim", SUN, "SmoothPlastic")
    acc = m.part("Accent", GLOW, "Neon")
    glass = m.part("Glass", SEAGLASS, "Glass", transparency=0.3)
    metal = m.part("Metal", METAL, "Metal")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    lift = 1.5
    hs = HullShape(12.0, 4.4, 1.5, rise=0.35, y0=lift, side=0.55, belly=0.7, keel_rise=0.6, bow_t=0.4, sharp=1.6)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(trim, 0.15, s, 0.02, 0.95)
        hs.rail(acc, 0.07, s, 0.06, 0.88, drop=0.6)
    # struts + foils
    for zc, span in ((-3.2, 4.6), (3.6, 5.6)):
        for s in (-1, 1):
            metal.cbox(s * 1.1, 0.2, zc, 0.22, lift + 0.3, 0.8, cut=0.08, bevel=0.0, rot=0)
        obox(metal, (0, 0.25, zc), (span / 2, 0, 0), (0, 0.09, 0), (0, 0, 0.55))
        for s in (-1, 1):
            obox(acc, (s * span / 2, 0.28, zc), (0.08, 0, 0), (0, 0.1, 0), (0, 0, 0.5))
    # canopy cockpit
    glass.ico((0, hs.top(0.5) + 0.25, 0.4), 1.0, 2, scale=(1.25, 0.8, 1.9))
    dark.cbox(0, hs.top(0.5) - 0.1, 0.6, 2.4, 0.4, 3.6, cut=0.5, bevel=0.15)
    seat_block(dark, 0, hs.top(0.5) - 0.1, 2.4, w=1.5, d=1.2, back=True, cushion=trim)
    trim.cbox(0, hs.D + lift - 0.05, 5.0, 3.4, 0.5, 1.4, cut=0.3, bevel=0.15)
    metal.cyl((0, hs.D + lift + 0.2, 5.9), (0, hs.D + lift + 0.2, 6.3), 0.3, 0.26, segs=10)
    acc.cyl((0, hs.D + lift + 0.2, 6.25), (0, hs.D + lift + 0.2, 6.35), 0.2, 0.2, segs=10)
    bow_eyes(white, pupil, hs, 0.74, 0.3, 0.4)
    spot("seat", (0, hs.top(0.5) + 0.35, 2.4))
    spot("crane", (1.9, hs.D + lift, 4.2))
    spot("cargo", (0, hs.D + lift, -2.6))
    ITEMS[-1][1]["waterline"] = 0.3


def jetboat():
    m = item("JetBoat", "Tier 6: twin-jet racer with a bubble canopy and tail fins")
    hull = m.part("Hull", CORAL_D, "SmoothPlastic")
    trim = m.part("Trim", CREAM, "SmoothPlastic")
    acc = m.part("Accent", SUN, "Neon")
    glass = m.part("Glass", SEAGLASS, "Glass", transparency=0.3)
    metal = m.part("Metal", METAL, "Metal")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    hs = HullShape(13.0, 5.0, 1.8, rise=0.3, side=0.5, belly=0.55, keel_rise=0.7, bow_t=0.36, sharp=1.8)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(trim, 0.18, s, 0.02, 0.96)
        hs.rail(acc, 0.08, s, 0.08, 0.9, drop=0.7)
    trim.cbox(0, hs.D, -3.0, 2.6, 0.35, 5.0, cut=0.9, bevel=0.15)
    glass.ico((0, hs.D + 0.5, 0.6), 1.0, 2, scale=(1.3, 0.85, 2.0))
    dark.cbox(0, hs.D - 0.05, 0.8, 2.6, 0.35, 3.8, cut=0.5, bevel=0.12)
    seat_block(dark, 0, hs.D, 2.0, w=1.5, d=1.2, back=True, cushion=trim)
    for s in (-1, 1):
        metal.cyl((s * 1.1, 0.9, 5.4), (s * 1.1, 0.9, 7.0), 0.55, 0.42, segs=12)
        acc.cyl((s * 1.1, 0.9, 6.95), (s * 1.1, 0.9, 7.1), 0.36, 0.36, segs=12)
        trim.dquad((s * 1.9, hs.D, 4.2), (s * 1.9, hs.D, 6.2), (s * 2.0, hs.D + 1.6, 6.6), (s * 2.0, hs.D + 1.6, 5.6))
    bow_eyes(white, pupil, hs, 0.72, 0.32, 0.45)
    spot("seat", (0, hs.D + 0.45, 2.0))
    spot("crane", (2.1, hs.D, 3.7))
    spot("cargo", (0, hs.D + 0.35, -3.0))
    ITEMS[-1][1]["waterline"] = 0.8


def storm_cruiser():
    m = item("StormCruiser", "Tier 7: big storm cruiser with a cabin, radar mast and light bar")
    hull = m.part("Hull", RUBBER, "SmoothPlastic")
    trim = m.part("Trim", TEAL, "SmoothPlastic")
    acc = m.part("Accent", GLOW, "Neon")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    cabin = m.part("Cabin", CREAM, "SmoothPlastic")
    glass = m.part("Glass", SEAGLASS, "Glass", transparency=0.3)
    metal = m.part("Metal", METAL, "Metal")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    white = m.part("EyeWhite", WHITE, "SmoothPlastic")
    pupil = m.part("Pupil", RUBBER, "SmoothPlastic")
    hs = HullShape(15.0, 5.6, 2.0, rise=0.7, side=0.5, belly=0.6, keel_rise=0.6, bow_t=0.4, sharp=1.3)
    hs.build(hull)
    for s in (-1, 1):
        hs.rail(metal, 0.1, s, 0.02, 0.98)
        hs.rail(trim, 0.2, s, 0.03, 0.95, drop=0.5)
        hs.rail(acc, 0.07, s, 0.05, 0.9, drop=1.0)
    deck.cbox(0, hs.D, 1.0, 4.8, 0.12, 10.5, cut=0.6, bevel=0.03)
    cabin.cbox(0, hs.D + 0.1, -1.4, 3.8, 1.9, 4.2, cut=0.4, bevel=0.2)
    trim.cbox(0, hs.D + 1.95, -1.4, 4.0, 0.25, 4.5, cut=0.45, bevel=0.08)
    for s in (-1, 1):
        obox(glass, (s * 1.92, hs.D + 1.25, -1.3), (0, 0, 1.6), (0, 0.42, 0), (0.05, 0, 0))
    obox(glass, (0, hs.D + 1.3, -3.52), (1.5, 0, 0), (0, 0.45, -0.12), (0, 0, 0.05))
    metal.cyl((0, hs.D + 2.15, -1.0), (0, hs.D + 3.8, -1.0), 0.09, 0.07, segs=7)
    metal.cbox(0, hs.D + 3.6, -1.0, 1.6, 0.12, 0.25, cut=0.04, bevel=0.02)
    acc.cbox(0, hs.D + 2.2, -3.15, 3.2, 0.2, 0.3, cut=0.06, bevel=0.03)
    seat_block(dark, 0, hs.D + 0.1, 2.2, w=1.6, d=1.2, back=True, cushion=trim)
    dark.cbox(0, hs.D + 0.1, 1.0, 1.4, 1.0, 0.6, cut=0.08, bevel=0.06)
    metal.tube([(0.36 * math.cos(a), hs.D + 1.25 + 0.36 * math.sin(a) * 0.5, 1.35 + 0.36 * math.sin(a) * 0.85) for a in [TAU * k / 10 for k in range(10)]], 0.05, segs=5, loop=True)
    for s in (-1, 1):
        outboard(m, s * 1.2, hs.D, 7.45, 1.2, cowl_part=dark)
    bow_eyes(white, pupil, hs, 0.76, 0.3, 0.5)
    spot("seat", (0, hs.D + 0.65, 2.2))
    spot("crane", (2.4, hs.D + 0.1, 5.0))
    spot("cargo", (0, hs.D + 0.1, 4.6))
    ITEMS[-1][1]["waterline"] = 0.85


# ---------------------------------------------------------------------------------------------
# Claw crane + claw head
# ---------------------------------------------------------------------------------------------
def claw_crane():
    m = item("ClawCrane", "Little deck crane: arm reaches out over +X, the claw hangs from `tip`")
    metal = m.part("Metal", METAL, "Metal")
    arm = m.part("Arm", SUN, "SmoothPlastic")
    dark = m.part("Dark", DARK, "SmoothPlastic")
    rope = m.part("Rope", ROPE, "Fabric")
    metal.cyl((0, 0, 0), (0, 0.35, 0), 0.55, 0.5, segs=12)
    dark.cyl((0, 0.35, 0), (0, 2.4, 0), 0.22, 0.2, segs=10)
    arm.tube([(0, 2.3, 0), (0.7, 2.85, 0), (1.55, 3.15, 0)], [0.2, 0.17, 0.14], segs=8)
    arm.tube([(0, 1.4, 0), (0.9, 2.65, 0)], 0.09, segs=6)
    metal.cyl((1.6, 3.15, -0.2), (1.6, 3.15, 0.2), 0.24, 0.24, segs=10)
    dark.cbox(-0.25, 0.9, 0, 0.5, 0.6, 0.55, cut=0.08, bevel=0.05)  # winch
    rope.cyl((-0.25, 1.2, -0.3), (-0.25, 1.2, 0.3), 0.2, 0.2, segs=10)
    spot("tip", (1.6, 2.9, 0))


def claw_head():
    m = item("ClawHead", "Three-finger grabber; hangs from its top centre (the rope attaches there)")
    metal = m.part("Metal", METAL, "Metal")
    finger = m.part("Fingers", DARK, "SmoothPlastic")
    tips = m.part("Tips", CORAL, "SmoothPlastic")
    glow = m.part("Glow", GLOW, "Neon")
    top = 2.2
    metal.cyl((0, top, 0), (0, top - 0.25, 0), 0.18, 0.18, segs=8)
    metal.cyl((0, top - 0.25, 0), (0, top - 0.85, 0), 0.62, 0.5, segs=12)
    glow.ico((0, top - 0.95, 0), 0.3, 1)
    for k in range(3):
        a = TAU * k / 3 + 0.3
        ca, sa = math.cos(a), math.sin(a)
        pts = [(ca * 0.45, top - 0.75, sa * 0.45), (ca * 0.85, top - 1.2, sa * 0.85), (ca * 0.8, top - 1.75, sa * 0.8), (ca * 0.45, top - 2.1, sa * 0.45)]
        finger.tube(pts, [0.15, 0.14, 0.12, 0.1], segs=7)
        tips.ico((ca * 0.42, top - 2.1, sa * 0.42), 0.15, 1)
    spot("hook", (0, top, 0))


# ---------------------------------------------------------------------------------------------
# Boat Workshop (replaces the treadmill): runway + helm + paddle wheel axle + cradle + sign arch
# ---------------------------------------------------------------------------------------------
def workshop():
    m = item("Workshop", "Boat Workshop: run on the paddle runway (left) to tune your boat; the cradle (right) shows it")
    floor = m.part("Floor", TEAK, "WoodPlanks")
    posts = m.part("Posts", DRIFT, "Wood")
    slats = m.part("Slats", DRIFT_D, "WoodPlanks")
    lips = m.part("Lips", TEAL, "SmoothPlastic")
    belt = m.part("BeltSkin", RUBBER, "Rubber")
    metal = m.part("Metal", METAL, "Metal")
    pads = m.part("Pads", CORAL, "SmoothPlastic")
    panel = m.part("Panel", CREAM, "SmoothPlastic")
    frame = m.part("Frame", TEAL, "SmoothPlastic")
    rope = m.part("Rope", ROPE, "Fabric")
    glow = m.part("Glow", GLOW, "Neon")
    crate = m.part("Crates", DRIFT_D, "WoodPlanks")
    # floor platform 12 x 17
    for k in range(8):
        floor.cbox(0, 0, -8.0 + k * 2.125 + 1.06, 12.0, 0.3, 2.05, cut=0.05, bevel=0.04)
    # runway on the left, centre x = -3.2, along Z
    bx, blen, bw = -3.2, 9.0, 3.5
    lips.cbox(bx, 0.3, -0.5, bw + 0.9, 0.35, blen + 0.6, cut=0.15, bevel=0.06)
    belt.cbox(bx, 0.62, -0.5, bw, 0.08, blen, cut=0.1, bevel=0.02)
    for k in range(12):
        slats.cbox(bx, 0.68, -0.5 - blen / 2 + 0.375 + k * 0.75, bw - 0.2, 0.06, 0.5, cut=0.04, bevel=0.02)
    ITEMS[-1][1]["belt"] = {"center": [bx, 0.75, -0.5], "size": [bw, 0.4, blen]}
    # helm at the front of the runway: two posts + a ship's wheel facing the runner
    hz = -0.5 - blen / 2 - 0.45
    for s in (-1, 1):
        posts.cyl((bx + s * 1.4, 0.3, hz), (bx + s * 1.4, 3.3, hz), 0.17, 0.15, segs=8)
        rope.tube([(bx + s * 1.4 + 0.2 * math.cos(a), 2.6, hz + 0.2 * math.sin(a)) for a in [TAU * k / 8 for k in range(8)]], 0.05, segs=5, loop=True)
    posts.cbox(bx, 3.1, hz, 3.2, 0.35, 0.4, cut=0.08, bevel=0.06)
    wc = Vector((bx, 2.35, hz + 0.35))
    posts.tube([(wc.x + 0.8 * math.cos(a), wc.y + 0.8 * math.sin(a), wc.z) for a in [TAU * k / 16 for k in range(16)]], 0.08, segs=6, loop=True)
    for k in range(8):
        a = TAU * k / 8
        posts.cyl((wc.x, wc.y, wc.z), (wc.x + 1.05 * math.cos(a), wc.y + 1.05 * math.sin(a), wc.z), 0.05, 0.07, segs=6)
    metal.cyl((wc.x, wc.y, wc.z - 0.35), (wc.x, wc.y, wc.z + 0.12), 0.16, 0.16, segs=8)
    glow.cbox(bx, 3.45, hz, 1.2, 0.12, 0.2, cut=0.04, bevel=0.02)
    # paddle wheel axle stands on the outer side of the runway
    wx, wy = -5.55, 2.45
    for zz in (-1.2, 1.2):
        posts.cyl((wx, 0.3, -0.5 + zz), (wx, wy + 0.3, -0.5 + zz), 0.15, 0.13, segs=8)
    metal.cyl((wx, wy, -1.9), (wx, wy, 0.9), 0.1, 0.1, segs=8)
    spot("wheel", (wx, wy, -0.5))
    # cradle on the right: two V stands holding the boat (bow towards -Z)
    cx = 2.7
    for zz in (-3.5, 3.0):
        for s in (-1, 1):
            posts.cyl((cx + s * 1.5, 0.3, zz), (cx + s * 0.75, 1.5, zz), 0.16, 0.14, segs=7)
            pads.cbox(cx + s * 0.75, 1.4, zz, 0.6, 0.25, 0.7, cut=0.08, bevel=0.06)
        posts.cbox(cx, 0.3, zz, 3.4, 0.3, 0.5, cut=0.06, bevel=0.04)
        metal.cyl((cx - 1.6, 0.6, zz), (cx + 1.6, 0.6, zz), 0.04, 0.04, segs=5)
    spot("cradle", (cx, 1.55, -0.2))
    # sign arch behind the cradle (text faces -Z, the front of the base)
    az = 7.5
    for s in (-1, 1):
        posts.cyl((cx + s * 3.0, 0.3, az), (cx + s * 3.0, 7.3, az), 0.24, 0.2, segs=8)
        glow.ico((cx + s * 3.0, 7.55, az), 0.32, 1)
    posts.cbox(cx, 6.6, az, 6.8, 0.45, 0.5, cut=0.08, bevel=0.06)
    sw, sh, sy = 5.2, 1.8, 4.6
    slats.cbox(cx, sy, az, sw + 0.4, sh + 0.4, 0.3, cut=0.08, bevel=0.06)
    fz = az - 0.17
    obox(panel, (cx, sy + sh / 2 + 0.2, fz - 0.03), (sw / 2 - 0.15, 0, 0), (0, sh / 2 - 0.15, 0), (0, 0, 0.03))
    t = 0.16
    for yy in (sy + 0.2 - 0.02, sy + sh + 0.2 + 0.02):
        obox(frame, (cx, yy, fz - 0.06), (sw / 2, 0, 0), (0, t / 2, 0), (0, 0, 0.06))
    for xx in (cx - sw / 2, cx + sw / 2):
        obox(frame, (xx, sy + sh / 2 + 0.2, fz - 0.06), (t / 2, 0, 0), (0, sh / 2 + t / 2, 0), (0, 0, 0.06))
    rope.tube([(cx - 2.6, 6.55, az - 0.3), (cx - 1.3, 6.2, az - 0.32), (cx, 6.05, az - 0.33), (cx + 1.3, 6.2, az - 0.32), (cx + 2.6, 6.55, az - 0.3)], 0.06, segs=5)
    ITEMS[-1][1]["face"] = {"center": [cx, sy + sh / 2 + 0.2, fz - 0.07], "size": [sw - 0.3, sh - 0.3]}
    # clutter: crates, a rope coil, a lantern
    crate.cbox(5.2, 0.3, -6.6, 1.3, 1.1, 1.3, cut=0.08, bevel=0.06)
    crate.cbox(5.25, 1.4, -6.55, 0.95, 0.8, 0.95, cut=0.06, bevel=0.05, rot=0.4)
    for k in range(4):
        rope.tube([(-0.6 + (0.55 - k * 0.07) * math.cos(a), 0.4 + k * 0.13, -7.0 + (0.55 - k * 0.07) * math.sin(a)) for a in [TAU * j / 10 for j in range(10)]], 0.08, segs=5, loop=True)
    posts.cyl((5.4, 0.3, 6.2), (5.4, 2.6, 6.2), 0.08, 0.08, segs=6)
    glow.ico((5.4, 2.85, 6.2), 0.25, 1)
    metal.cyl((5.4, 2.6, 6.2), (5.4, 3.15, 6.2), 0.3, 0.2, segs=8, caps=True)


def paddle_wheel():
    m = item("PaddleWheel", "Spins while you run (axle along X through its centre)")
    rim = m.part("Rim", TEAK, "Wood")
    paddles = m.part("Paddles", CORAL, "SmoothPlastic")
    hub = m.part("Hub", METAL, "Metal")
    R = 2.1
    for x in (-0.45, 0.45):
        rim.tube([(x, R + R * math.cos(a), R * math.sin(a)) for a in [TAU * k / 20 for k in range(20)]], 0.1, segs=6, loop=True)
        for k in range(8):
            a = TAU * k / 8
            rim.cyl((x, R, 0), (x, R + R * math.cos(a), R * math.sin(a)), 0.06, 0.06, segs=5)
    for k in range(8):
        a = TAU * k / 8 + TAU / 16
        c = Vector((0, R + (R - 0.25) * math.cos(a), (R - 0.25) * math.sin(a)))
        radial = Vector((0, math.cos(a), math.sin(a)))
        obox(paddles, c, (0.55, 0, 0), radial * 0.45, Vector((0, -math.sin(a), math.cos(a))) * 0.05)
    hub.cyl((-0.6, R, 0), (0.6, R, 0), 0.28, 0.28, segs=10)


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------
def shift(v, off):
    return [round(v[a] + off[a], 4) for a in range(len(v))]


def export_and_write():
    manifest = {"version": 1, "models": {}}
    layout_x = 0.0
    for model, info in ITEMS:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a] = min(mins[a], q[a])
                    maxs[a] = max(maxs[a], q[a])
        off = [-(mins[0] + maxs[0]) / 2, -mins[1], -(mins[2] + maxs[2]) / 2]
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                vert.co = bm.R2B(q[0] + off[0], q[1] + off[1], q[2] + off[2])
        mins = [mins[a] + off[a] for a in range(3)]
        maxs = [maxs[a] + off[a] for a in range(3)]
        for key in ("face", "belt"):
            if key in info:
                info[key]["center"] = shift(info[key]["center"], off)
        spots = {k: shift(v, off) for k, v in info["spots"].items()}
        if "waterline" in info:
            info["waterline"] = round(info["waterline"] + off[1], 4)
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons)}
        mi = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts, "spots": spots}
        for k in ("face", "belt", "waterline"):
            if k in info:
                mi[k] = info[k]
        manifest["models"][model.name] = mi
        info["bboxMin"], info["bboxMax"], info["parts"], info["empty"] = mins, maxs, parts, empty
        empty.location = bm.R2B(layout_x - mins[0], 0, 0)
        layout_x += maxs[0] - mins[0] + 3
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)],
              "tris", sum(v["tris"] for v in parts.values()), "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "BoatKit_manifest.json"), "w", newline="\n") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "BoatKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    write_import(manifest)
    write_luau(manifest)


ASSET_ID = 120580021748231  # uploaded 2026-12-04 with the user's OK


def write_import(manifest):
    """Studio import script (run with execute_luau in Edit after inserting the uploaded asset as
    ServerStorage.BoatKitImport): rebuilds clean templates into ServerStorage.BoatKit."""
    rows = []
    for name, mi in manifest["models"].items():
        ps = ",".join(f'["{s}"]={{c={{{d["color"][0]},{d["color"][1]},{d["color"][2]}}},m="{d["material"]}",t={d["transparency"]}}}'
                      for s, d in mi["parts"].items())
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        rows.append(f"  {name}={{min={{{mn[0]},{mn[1]},{mn[2]}}},max={{{mx[0]},{mx[1]},{mx[2]}}},parts={{{ps}}}}},")
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reef_import_body.luau")).read()
    first, rest = body.split("\n", 1)
    first = f'local KIT, IMPORT, ASSET = "BoatKit", "BoatKitImport", {ASSET_ID}'
    rest = rest.replace('name ~= "ReefFloor"', "true").replace("Build ReefKit templates", "Build BoatKit templates")
    with open(os.path.join(ROOT, "models", "BoatKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_boats.py. Set ASSET_ID in the script to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + "\n}\n" + first + "\n" + rest)


def lua_num(x):
    return f"{x:g}"


def lua_vec(v):
    return "{ " + ", ".join(lua_num(round(c, 3)) for c in v) + " }"


def write_luau(manifest):
    L = [
        "-- Written by assets/blender/make_boats.py: don't edit by hand, re-run the script.",
        "-- Boat kit (assets/models/BoatKit.glb). Templates are ServerStorage.BoatKit.<name> (pivot = bottom",
        "-- centre, bow / front = -Z). size = bounding box in studs; spots are model-space points measured",
        "-- from that pivot: seat (where the driver sits), crane (deck spot for the ClawCrane), cargo (where",
        "-- a stolen egg rides), tip (crane: where the claw rope hangs from), hook (claw: rope attach point),",
        "-- wheel (workshop: paddle wheel axle centre), cradle (workshop: where the boat's bottom rests).",
        "-- waterline = height above the bottom that sits at the water surface. Skins recolour Hull/Trim/Accent.",
        "return {",
    ]
    for name, mi in manifest["models"].items():
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        L.append(f"\t{name} = {{")
        L.append(f"\t\tsize = {lua_vec([mx[a] - mn[a] for a in range(3)])},")
        L.append(f"\t\tparts = {{ {', '.join(json.dumps(s) for s in mi['parts'])} }},")
        if mi["spots"]:
            L.append("\t\tspots = { " + ", ".join(f"{k} = {lua_vec(v)}" for k, v in mi["spots"].items()) + " },")
        if "waterline" in mi:
            L.append(f"\t\twaterline = {lua_num(mi['waterline'])},")
        for key in ("face", "belt"):
            if key in mi:
                d = mi[key]
                L.append(f"\t\t{key} = {{ center = {lua_vec(d['center'])}, size = {lua_vec(d['size'])} }},")
        L.append("\t},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", "BoatKit.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


def render_preview():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sunset")
    world.color = (bm.srgb_to_lin(255) * 0.95, bm.srgb_to_lin(176), bm.srgb_to_lin(140))
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1800, 900

    def shoot(ids, path, height=9, back=-20, lens=30):
        sel = [i for _, i in ITEMS if i["id"] in ids]
        x0 = min(i["empty"].location.x + i["bboxMin"][0] for i in sel)
        x1 = max(i["empty"].location.x + i["bboxMax"][0] for i in sel)
        mid = (x0 + x1) / 2
        target = bm.R2B(mid, 2.0, 0)
        cam.location = bm.R2B(mid - (x1 - x0) * 0.12, height, back - (x1 - x0) * 0.42)
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens
        sc.render.filepath = os.path.join(ROOT, "previews", path)
        bpy.ops.render.render(write_still=True)

    shoot({"Raft", "Dinghy", "Skiff", "Speedboat"}, "BoatKit_Hulls1.png")
    shoot({"Hydrofoil", "JetBoat", "StormCruiser", "ClawCrane", "ClawHead"}, "BoatKit_Hulls2.png")
    shoot({"Workshop", "PaddleWheel"}, "BoatKit_Workshop.png", height=12, back=-16)
    print("PREVIEWS done")


def main():
    bm.clear_scene()
    raft()
    dinghy()
    skiff()
    speedboat()
    hydrofoil()
    jetboat()
    storm_cruiser()
    claw_crane()
    claw_head()
    workshop()
    paddle_wheel()
    export_and_write()
    render_preview()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "BoatKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
