# Small ambient fish kit (Living reefs chat): little Blender reef fish that swim in schools round the
# ocean zones (client only, src/client/Reefs.luau). Every fish is 4 mesh parts:
#   Body   (tinted per zone)   Accent (stripes / belly / fins, second tint)
#   Eyes   (fixed dark)        Tail   (tinted like Body, wiggles about its hinge in game)
# All fish are 2 studs long at scale 1, centred on the body, nose to -Z (Roblox front).
#
#   blender --background --factory-startup --python make_small_fish.py -- "<assets folder>"
#
# Writes assets/models/SmallFishKit.glb, assets/models/SmallFishKit_import.luau (Studio import:
# builds ReplicatedStorage.SmallFishKit) and assets/previews/SmallFishKit.png.
import bpy, math, os, sys, random
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TAU = math.pi * 2
rng = random.Random(41)

BODY = (255, 150, 90)
ACCENT = (255, 246, 236)
EYE = (22, 22, 30)
L = 2.0  # body + tail length

FISH = []  # (model, hinge z, note)


# ---------------------------------------------------------------------------------------------
# helpers (Roblox coords: nose at -Z, up +Y, side X)
# ---------------------------------------------------------------------------------------------
def face_out(p, pts, centre):
    """Quad/tri whose normal points away from `centre` (open shells keep the right side visible)."""
    a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[2])
    n = (b - a).cross(c - a)
    mid = sum((Vector(q) for q in pts), Vector()) / len(pts)
    if n.dot(mid - Vector(centre)) < 0:
        pts = list(reversed(pts))
    p.f([p.vv(q) for q in pts])


class Shape:
    """Fish body as a profile along z: radius(t) for t 0 (nose) .. 1 (tail root), separate height/width."""

    def __init__(self, length, height, width, z0=-1.0, belly=0.0, hump=0.0, nose=0.5):
        self.len, self.h, self.w, self.z0 = length, height, width, z0
        self.belly, self.hump, self.nose = belly, hump, nose

    def r(self, t):
        # rounded nose, fattest near 35 %, narrows to a wrist at the tail root
        if t <= 0:
            return 0.0
        k = math.sin(math.pi * min(1.0, t) ** 0.8) ** self.nose
        return max(0.0, k * (1 - 0.55 * t ** 2.2))

    def pt(self, t, a, grow=1.0):
        z = self.z0 + t * self.len
        r = self.r(t) * grow
        y_off = self.hump * math.sin(math.pi * t) * 0.15 - self.belly * 0.05
        x = self.w / 2 * r * math.cos(a)
        y = self.h / 2 * r * math.sin(a)
        if y < 0:
            y *= 1 + self.belly * 0.3
        return (x, y + y_off * self.h, z)

    def centre(self, t):
        return (0.0, 0.0, self.z0 + t * self.len)

    def surface(self, p, nu=12, nv=12, keep=None, grow=1.0, t0=0.0, t1=1.0):
        """Closed body (keep None) or an open patch of it (keep(t, a) -> bool), slightly grown."""
        ts = [t0 + (t1 - t0) * i / nu for i in range(nu + 1)]
        As = [TAU * j / nv for j in range(nv + 1)]
        pts = [[self.pt(t, a, grow) for a in As] for t in ts]
        for i in range(nu):
            for j in range(nv):
                tm, am = (ts[i] + ts[i + 1]) / 2, (As[j] + As[j + 1]) / 2
                if keep and not keep(tm, am):
                    continue
                quad = [pts[i][j], pts[i + 1][j], pts[i + 1][j + 1], pts[i][j + 1]]
                cz = self.centre(tm)
                if (Vector(quad[0]) - Vector(quad[2])).length < 1e-5 or (Vector(quad[1]) - Vector(quad[3])).length < 1e-5:
                    tri = [q for k, q in enumerate(quad) if k == 0 or (Vector(q) - Vector(quad[k - 1])).length > 1e-5]
                    if len(tri) >= 3:
                        face_out(p, tri[:3], cz)
                    continue
                face_out(p, quad, cz)


def prism(p, outline, x_half):
    """Thin closed fin: outline = list of (y, z) in the x=0 plane, thickness 2*x_half."""
    A = [p.v(x_half, y, z) for y, z in outline]
    B = [p.v(-x_half, y, z) for y, z in outline]
    faces = [p.f(A), p.f(list(reversed(B)))]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        faces.append(p.f([A[i], A[j], B[j], B[i]]))
    p._closed(faces)


def eyes(p, s, t, a_up=0.25, size=0.11):
    for sgn in (-1, 1):
        x, y, z = s.pt(t, a_up if sgn > 0 else math.pi - a_up, 1.0)
        p.ico((x * 1.02, y, z), size, 1)


def fish(name, note):
    m = bm.Model("SmallFish" + name, note)
    parts = {
        "Body": m.part("Body", BODY),
        "Accent": m.part("Accent", ACCENT),
        "Eyes": m.part("Eyes", EYE),
        "Tail": m.part("Tail", BODY),
    }
    return m, parts


def forked_tail(p, z, h, depth, fork=0.45, th=0.045):
    prism(p, [(0.06, z - 0.04), (h, z + depth), (h * 0.35, z + depth * (1 - fork)), (0.0, z + depth * (1 - fork) * 0.8),
              (-h * 0.35, z + depth * (1 - fork)), (-h, z + depth), (-0.06, z - 0.04)], th)


def fan_tail(p, z, h, depth, th=0.045):
    prism(p, [(0.08, z - 0.04), (h, z + depth * 0.85), (h * 0.5, z + depth), (0, z + depth * 0.95),
              (-h * 0.5, z + depth), (-h, z + depth * 0.85), (-0.08, z - 0.04)], th)


# ---------------------------------------------------------------------------------------------
# species
# ---------------------------------------------------------------------------------------------
def minnow():
    m, P = fish("Minnow", "Slim schooling minnow: shiny belly, stripe down each side, forked tail.")
    s = Shape(1.5, 0.42, 0.3, z0=-1.0, nose=0.45)
    s.surface(P["Body"])
    s.surface(P["Accent"], keep=lambda t, a: math.sin(a) < -0.45 and 0.08 < t < 0.95, grow=1.03)
    s.surface(P["Accent"], keep=lambda t, a: abs(math.sin(a)) < 0.16 and 0.2 < t < 0.95, grow=1.04)
    prism(P["Body"], [(0.17, -0.3), (0.34, -0.05), (0.17, 0.05)], 0.025)
    eyes(P["Eyes"], s, 0.12, 0.3, 0.07)
    hinge = s.z0 + s.len - 0.04
    forked_tail(P["Tail"], hinge, 0.28, 0.5, fork=0.5)
    FISH.append((m, hinge))


def tang():
    m, P = fish("Tang", "Tall oval tang: pale fin rims top and bottom, fan tail.")
    s = Shape(1.45, 0.95, 0.28, z0=-1.0, nose=0.6, hump=0.4)
    s.surface(P["Body"])
    prism(P["Accent"], [(0.32, -0.55), (0.55, -0.25), (0.56, 0.2), (0.3, 0.38)], 0.03)
    prism(P["Accent"], [(-0.26, -0.3), (-0.46, -0.05), (-0.42, 0.25), (-0.18, 0.38)], 0.03)
    s.surface(P["Accent"], keep=lambda t, a: 0.78 < t < 0.9, grow=1.04)
    eyes(P["Eyes"], s, 0.15, 0.35, 0.08)
    hinge = s.z0 + s.len - 0.04
    fan_tail(P["Tail"], hinge, 0.32, 0.5)
    FISH.append((m, hinge))


def angel():
    m, P = fish("Angel", "Angelfish: tall body, long swept fins and two pale bands.")
    s = Shape(1.2, 0.95, 0.24, z0=-0.85, nose=0.55)
    s.surface(P["Body"])
    s.surface(P["Accent"], keep=lambda t, a: 0.3 < t < 0.4 or 0.62 < t < 0.72, grow=1.04)
    prism(P["Accent"], [(0.36, -0.35), (0.82, 0.3), (0.74, 0.46), (0.3, 0.3)], 0.025)
    prism(P["Accent"], [(-0.33, -0.3), (-0.8, 0.3), (-0.72, 0.46), (-0.28, 0.3)], 0.025)
    eyes(P["Eyes"], s, 0.15, 0.35, 0.08)
    hinge = s.z0 + s.len - 0.04
    fan_tail(P["Tail"], hinge, 0.3, 0.55)
    FISH.append((m, hinge))


def banded():
    m, P = fish("Banded", "Little round reef fish with three pale bands (clownfish-like), round fins.")
    s = Shape(1.35, 0.68, 0.42, z0=-0.95, nose=0.55)
    s.surface(P["Body"])
    for lo, hi in ((0.2, 0.3), (0.5, 0.6), (0.8, 0.88)):
        s.surface(P["Accent"], keep=lambda t, a, lo=lo, hi=hi: lo < t < hi, grow=1.04)
    prism(P["Body"], [(0.25, -0.25), (0.48, -0.05), (0.46, 0.2), (0.22, 0.3)], 0.03)
    eyes(P["Eyes"], s, 0.13, 0.35, 0.09)
    hinge = s.z0 + s.len - 0.04
    fan_tail(P["Tail"], hinge, 0.3, 0.5)
    FISH.append((m, hinge))


def puffer():
    m, P = fish("Puffer", "Chubby puffer: pale belly with spots on the back, tiny stubby tail.")
    s = Shape(1.35, 0.95, 0.9, z0=-0.85, nose=0.4, belly=0.5)
    s.surface(P["Body"], nu=12, nv=14)
    s.surface(P["Accent"], keep=lambda t, a: math.sin(a) < -0.35 and 0.1 < t < 0.9, nu=12, nv=14, grow=1.03)
    for _ in range(9):
        t, a = rng.uniform(0.2, 0.8), rng.uniform(0.6, math.pi - 0.6)
        x, y, z = s.pt(t, a, 1.0)
        P["Accent"].ico((x, y, z), 0.06, 1, scale=(1, 0.6, 1))
    eyes(P["Eyes"], s, 0.16, 0.45, 0.1)
    hinge = s.z0 + s.len - 0.06
    fan_tail(P["Tail"], hinge, 0.24, 0.4)
    FISH.append((m, hinge))


def butterfly():
    m, P = fish("Butterfly", "Butterflyfish: round disc, pale face mask and a soft dorsal frill.")
    s = Shape(1.3, 1.0, 0.24, z0=-0.95, nose=0.7, hump=0.2)
    s.surface(P["Body"])
    s.surface(P["Accent"], keep=lambda t, a: 0.06 < t < 0.22, grow=1.04)
    prism(P["Accent"], [(0.4, -0.45), (0.62, -0.15), (0.6, 0.25), (0.25, 0.36)], 0.025)
    prism(P["Body"], [(-0.3, -0.2), (-0.5, 0.05), (-0.44, 0.3), (-0.16, 0.36)], 0.025)
    eyes(P["Eyes"], s, 0.24, 0.3, 0.08)
    hinge = s.z0 + s.len - 0.04
    fan_tail(P["Tail"], hinge, 0.28, 0.45)
    FISH.append((m, hinge))


def needle():
    m, P = fish("Needle", "Needlefish: long thin darter with a pointed snout and a pale belly line.")
    s = Shape(1.65, 0.24, 0.2, z0=-1.05, nose=0.3)
    s.surface(P["Body"], nu=14, nv=10)
    s.surface(P["Accent"], keep=lambda t, a: math.sin(a) < -0.3 and 0.05 < t < 0.95, nu=14, nv=10, grow=1.04)
    eyes(P["Eyes"], s, 0.1, 0.3, 0.05)
    hinge = s.z0 + s.len - 0.03
    forked_tail(P["Tail"], hinge, 0.2, 0.38, fork=0.55)
    FISH.append((m, hinge))


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------
def export():
    rows = []
    x = 0.0
    for model, hinge in FISH:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        tris = 0
        for p in model.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                for a in range(3):
                    mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
        for p in model.parts:
            obj = p.finish(empty)
            tris += sum(len(poly.vertices) - 2 for poly in obj.data.polygons)
        empty.location = bm.R2B(x, 0, -200)
        x += 4
        model.empty, model.bmin, model.bmax = empty, mins, maxs
        print("FISH", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)], "tris", tris, "hinge", round(hinge, 3))
        rows.append(f'  {model.name}={{hinge={hinge:.4f},min={{{mins[0]:.4f},{mins[1]:.4f},{mins[2]:.4f}}},max={{{maxs[0]:.4f},{maxs[1]:.4f},{maxs[2]:.4f}}}}},')
    glb = os.path.join(ROOT, "models", "SmallFishKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "small_fish_import_body.luau")).read()
    with open(os.path.join(ROOT, "models", "SmallFishKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_small_fish.py. Set ASSET below to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + "\n}\n" + body)


def preview():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", False, True
    world = bpy.data.worlds.new("Sea")
    world.color = (bm.srgb_to_lin(60), bm.srgb_to_lin(150), bm.srgb_to_lin(170))
    sc.world = world
    tints = [((255, 150, 90), (255, 246, 236)), ((90, 200, 230), (255, 230, 120)), ((176, 96, 236), (255, 220, 90))]
    mats = {}

    def mat(c):
        if c not in mats:
            mm = bpy.data.materials.new("PV_%d_%d_%d" % c)
            mm.diffuse_color = (bm.srgb_to_lin(c[0]), bm.srgb_to_lin(c[1]), bm.srgb_to_lin(c[2]), 1)
            mats[c] = mm
        return mats[c]

    for model, _ in FISH:
        for ch in model.empty.children:
            ch.hide_render = True
    for row, (b, a) in enumerate(tints):
        for col, (model, _) in enumerate(FISH):
            e = bpy.data.objects.new(f"PV{row}_{col}", None)
            sc.collection.objects.link(e)
            for ch in model.empty.children:
                c = ch.copy()
                c.data = ch.data.copy()
                suffix = ch.name.split("__", 1)[1]
                c.data.materials.clear()
                c.data.materials.append(mat({"Body": b, "Tail": b, "Accent": a, "Eyes": EYE}[suffix]))
                sc.collection.objects.link(c)
                c.parent = e
                c.location = (0, 0, 0)
                c.hide_render = False
            e.location = bm.R2B(col * 2.7 - 8.1, -row * 1.9, 0)
            e.rotation_euler = (0, 0, math.radians(-90 + 20))
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    target = bm.R2B(0, -1.6, 0)
    cam.location = bm.R2B(0, 3, -21)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 38
    sc.render.resolution_x, sc.render.resolution_y = 1800, 900
    sc.render.filepath = os.path.join(ROOT, "previews", "SmallFishKit.png")
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", sc.render.filepath)


def main():
    bm.clear_scene()
    for build in (minnow, tang, angel, banded, puffer, butterfly, needle):
        build()
    export()
    preview()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "SmallFishKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
