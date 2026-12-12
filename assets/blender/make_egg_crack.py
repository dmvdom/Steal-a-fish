# Egg crack preview: voxel eggs (same egg silhouette as ClamBuilder) split into a top cap +
# 5 side pieces, rendered as a shape sheet and a crack strip (wobble -> cracks -> burst -> fish).
# Run: blender -b -P make_egg_crack.py
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TAU = math.pi * 2
random.seed(3)


def egg_radius(t, R):
    u = t - 0.45
    h = 0.45 if u < 0 else 0.55
    v = 1 - (u / h) ** 2
    return R * math.sqrt(v) if v > 0 else 0


def egg_cells(nx, ny, R):
    c = (nx + 1) / 2
    def inside(i, j, k):
        if j < 1 or j > ny:
            return False
        r = egg_radius((j - 0.5) / ny, R) + 0.35
        return (i - c) ** 2 + (k - c) ** 2 <= r * r
    cells = {}
    for j in range(1, ny + 1):
        for i in range(1, nx + 1):
            for k in range(1, nx + 1):
                if inside(i, j, k):
                    surf = not all(inside(i + a, j + b, k + d) for a, b, d in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)))
                    cells[(i, j, k)] = surf
    return cells, c


def rgb(r, g, b):
    return (r / 255, g / 255, b / 255, 1)

# (name, nx, ny, R, base, accent, pattern)
EGGS = [
    ("Bubble", 9, 9, 3.3, rgb(150, 225, 255), rgb(210, 245, 255), "dots"),
    ("Kelp", 9, 9, 3.3, rgb(235, 230, 190), rgb(50, 140, 60), "spiral"),
    ("Coral", 11, 9, 3.2, rgb(150, 80, 230), rgb(255, 120, 170), "dots"),
    ("Magma", 9, 10, 3.4, rgb(30, 25, 35), rgb(255, 110, 20), "crack"),
    ("Abyss", 13, 10, 3.4, rgb(25, 15, 45), rgb(40, 255, 230), "bands"),
    ("Stardust", 9, 9, 3.3, rgb(30, 40, 110), rgb(255, 255, 255), "dots"),
    ("Comet", 9, 10, 3.3, rgb(220, 240, 255), rgb(90, 220, 255), "spiral"),
    ("Moon", 11, 10, 4.1, rgb(185, 185, 195), rgb(120, 120, 135), "dots"),
    ("Nebula", 11, 10, 3.9, rgb(70, 30, 130), rgb(255, 90, 200), "spiral"),
    ("Gumdrop", 9, 9, 3.3, rgb(255, 130, 190), rgb(255, 255, 255), "dots"),
    ("Swirl", 9, 10, 3.3, rgb(255, 255, 255), rgb(240, 50, 70), "spiral"),
    ("Prism", 11, 11, 3.9, rgb(230, 245, 255), rgb(200, 110, 255), "bands"),
]


def color_of(egg, i, j, k, surf, c):
    _, nx, ny, R, base, acc, pat = egg
    if not surf:
        return base
    a = math.atan2(k - c, i - c)
    if pat == "dots" and (i * 73 + j * 151 + k * 211) % 7 == 0:
        return acc
    if pat == "spiral" and ((a / TAU) * 3 + j * 0.2) % 1 < 0.3:
        return acc
    if pat == "crack" and abs(math.sin(a * 3 + j * 1.1)) < 0.22:
        return acc
    if pat == "bands" and j in (3, 7):
        return acc
    return base


def piece_of(i, j, k, c, ny):
    a = math.atan2(k - c, i - c)
    if j > ny * 0.62 + math.sin(a * 5) * 0.9:
        return 0
    zig = 0.22 if j % 2 == 0 else -0.22
    return int(math.floor((a + math.pi + zig) / TAU * 5)) % 5 + 1


MATS = {}
def mat(col):
    key = tuple(round(x, 3) for x in col)
    if key not in MATS:
        m = bpy.data.materials.new("C%d" % len(MATS))
        m.diffuse_color = col
        MATS[key] = m
    return MATS[key]


def voxel_obj(name, cells, vox=0.5):
    """cells: list of ((x,y,z) centre in voxel units, color)"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    mats = []
    for (x, y, z), col in cells:
        m = mat(col)
        if m not in mats:
            mats.append(m)
        res = bmesh.ops.create_cube(bm, size=vox * 0.98, matrix=Matrix.Translation((x * vox, z * vox, y * vox)))
        idx = mats.index(m)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = idx
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def build_egg(egg, crack_frac=0.0, crack_col=None, burst=0.0, origin=Vector()):
    _, nx, ny, R = egg[:4]
    cells, c = egg_cells(nx, ny, R)
    pieces = {p: piece_of(*p, c, ny) for p in cells}
    def is_crack(p):
        q0 = pieces[p]
        for o in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            n = (p[0] + o[0], p[1] + o[1], p[2] + o[2])
            q = pieces.get(n)
            if q is not None and q != q0 and (q == 0 or (q0 != 0 and q > q0)):
                return True
        return False
    cracks = sorted([p for p in cells if is_crack(p) and cells[p]], key=lambda p: (ny - p[1]) + math.hypot(p[0] - c, p[2] - c) * 0.5)
    shown = set(cracks[: int(len(cracks) * crack_frac)])
    groups = {}
    for p, surf in cells.items():
        col = crack_col if p in shown else color_of(egg, *p, surf, c)
        groups.setdefault(pieces[p], []).append(((p[0] - c, p[1] - 0.5, p[2] - c), col))
    obs = []
    for pid, lst in groups.items():
        ob = voxel_obj("%s_%d" % (egg[0], pid), lst)
        cen = sum((Vector(x) for x, _ in lst), Vector()) / len(lst)
        if burst > 0:
            out = Vector((cen.x, cen.z, 0))
            out = out.normalized() if out.length > 0.05 else Vector()
            up = 1.4 if pid == 0 else 0.4
            ob.location = (out * 2.2 + Vector((0, 0, up))) * burst
            ob.rotation_euler = (out.y * 0.8 * burst, -out.x * 0.8 * burst, random.uniform(-0.5, 0.5) * burst)
        ob.location += origin
        obs.append(ob)
    return obs


def fish(origin):
    body = []
    orange, white, black = rgb(255, 140, 40), rgb(255, 255, 255), rgb(20, 20, 25)
    for x in range(-3, 4):
        h = 2 if abs(x) < 2 else 1
        for y in range(-h + 1, h + 1):
            col = white if x == 0 else orange
            if x == 2 and y == 1:
                col = black
            body.append(((x, y + 4, 0), col))
    for y in (-1, 0, 1, 2):
        body.append(((-4, y + 4, 0), orange))
    ob = voxel_obj("Fish", body)
    ob.location = origin
    ob.scale = (1.3, 1.3, 1.3)
    return ob


def setup(w, h, cam_loc, cam_target, ortho):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_shadows = True
    sc.display.shading.background_type = "VIEWPORT"
    sc.display.shading.background_color = (0.03, 0.09, 0.2)
    sc.render.film_transparent = False
    sc.render.resolution_x, sc.render.resolution_y = w, h
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho
    cam.location = cam_loc
    d = Vector(cam_target) - Vector(cam_loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", path)


out = os.path.join(ROOT, "previews")
# 1) shape sheet: 2 rows of 6
clear()
for n, egg in enumerate(EGGS):
    col, row = n % 6, n // 6
    for ob in build_egg(egg, origin=Vector((col * 7.5, 0, -row * 7.5))):
        ob.rotation_euler.z += 0.35
setup(2400, 900, (18.75, -60, -1.5), (18.75, 0, -1.5), 48)
render(os.path.join(out, "EggShapes_Sheet.png"))

# 2) crack strip: wobble, half cracked, fully cracked, burst, fish
clear()
glow = rgb(255, 230, 120)
mag = EGGS[3]
stages = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.25), (0.5, 0.0, -0.2), (1.0, 0.0, 0.1), (1.0, 1.0, 0.0)]
for s, (cf, b, tilt) in enumerate(stages):
    o = Vector((s * 9, 0, 0))
    for ob in build_egg(mag, cf, glow, b, o):
        if b == 0:
            ob.rotation_euler.y = tilt
            ob.location = o + Matrix.Rotation(tilt, 3, "Y") @ (ob.location - o)
fish(Vector((5 * 9, 0, 0)))
setup(2700, 650, (22.5, -60, 2.5), (22.5, 0, 2.5), 50)
render(os.path.join(out, "EggCrack_Strip.png"))
