# Living reefs kit (Living reefs plan, step 1): semi-realistic Blender coral reef pieces and a sea floor
# tile for the underwater zones. Every piece is one mesh per colour ROLE (Coral, CoralTip, Rock, ...),
# so the game recolours the same meshes per zone from a palette (src/shared/ReefModels.luau). The
# template colours are the Shallow Reef pink set.
#
#   blender --background --factory-startup --python make_reefs.py -- "<assets folder>"
#
# Writes assets/models/ReefKit.glb (+ ReefKit_manifest.json, ReefKit_import.luau for Studio),
# src/shared/ReefModels.luau, assets/blender/ReefKit.blend and previews: assets/previews/ReefKit.png
# (every piece in the two Shallow Reef sets + the mesh family recoloured for later zones) and
# assets/previews/ReefKit_Scene.png (a small reef on the floor tile).
# Conventions as build_models.py / make_landmarks.py: Roblox coordinates, 1 unit = 1 stud,
# origin = bottom centre, front = -Z. Nothing collides (scenery must never block a nest or a run).
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(23)
TILE = 60.0

# ---------------------------------------------------------------------------------------------
# palettes: role -> sRGB. Shallow Reef sets match the Sunset Lagoon palette (coral pink, sunset
# orange, teal, sand gold, warm cream). Later zones reuse the meshes with their own set.
# ---------------------------------------------------------------------------------------------
BASE = {
    "Coral": (255, 118, 140), "CoralDeep": (205, 72, 108), "CoralTip": (255, 206, 192),
    "Anemone": (255, 168, 120), "AnemoneBase": (200, 90, 110),
    "Grass": (96, 182, 132), "Star": (255, 122, 72), "StarDots": (255, 228, 190),
    "Shell": (244, 228, 206), "Mantle": (50, 196, 196), "Pearl": (255, 246, 236),
    "Rock": (198, 160, 138), "RockDark": (146, 110, 112), "Crust": (255, 150, 96), "Moss": (120, 176, 120),
    "Sand": (244, 226, 188), "SandPatch": (242, 196, 178), "Pebbles": (186, 166, 162),
    "Glass": (90, 216, 200), "GlassWarm": (255, 186, 106), "Rubble": (255, 196, 188), "ShellBits": (250, 240, 224),
}


def pal(**over):
    p = dict(BASE)
    neon = over.pop("neon", [])
    p.update(over)
    p["neon"] = neon
    return p


PALETTES = {
    "ShallowPink": pal(),
    "ShallowOrange": pal(Coral=(255, 146, 70), CoralDeep=(214, 96, 52), CoralTip=(255, 222, 162),
                         Anemone=(255, 130, 160), AnemoneBase=(190, 80, 120), Crust=(255, 110, 140),
                         Star=(255, 96, 120), Mantle=(70, 150, 230)),
    "KelpGreen": pal(Coral=(120, 176, 70), CoralDeep=(70, 120, 50), CoralTip=(232, 206, 92),
                     Anemone=(214, 196, 80), AnemoneBase=(80, 110, 60), Crust=(200, 170, 60),
                     Rock=(120, 128, 104), RockDark=(80, 88, 72), Moss=(70, 140, 70),
                     Sand=(150, 164, 112), SandPatch=(120, 140, 92), Pebbles=(110, 112, 100)),
    "KingdomViolet": pal(Coral=(176, 96, 236), CoralDeep=(120, 60, 180), CoralTip=(255, 220, 90),
                         Anemone=(80, 220, 230), AnemoneBase=(110, 70, 170), Crust=(255, 210, 70),
                         Sand=(246, 240, 244), SandPatch=(236, 214, 236)),
    "KingdomCyan": pal(Coral=(70, 214, 226), CoralDeep=(40, 140, 170), CoralTip=(255, 120, 200),
                       Anemone=(255, 220, 90), AnemoneBase=(40, 120, 150), Crust=(255, 120, 200),
                       Sand=(246, 240, 244), SandPatch=(214, 236, 240)),
    "WreckRed": pal(Coral=(206, 54, 54), CoralDeep=(140, 30, 40), CoralTip=(255, 140, 116),
                    Anemone=(255, 230, 200), AnemoneBase=(150, 40, 50), Crust=(230, 90, 60),
                    Rock=(120, 126, 136), RockDark=(80, 84, 96), Moss=(90, 120, 100),
                    Sand=(130, 136, 148), SandPatch=(110, 112, 126), Pebbles=(96, 98, 108)),
    "VentEmber": pal(Coral=(255, 94, 40), CoralDeep=(150, 40, 30), CoralTip=(255, 196, 60),
                     Anemone=(255, 150, 40), AnemoneBase=(90, 40, 40), Crust=(255, 120, 40),
                     Rock=(58, 50, 52), RockDark=(34, 30, 32), Moss=(90, 60, 50),
                     Sand=(62, 54, 54), SandPatch=(90, 60, 54), Pebbles=(40, 36, 38), neon=["CoralTip"]),
    "CrystalTeal": pal(Coral=(150, 90, 255), CoralDeep=(90, 50, 170), CoralTip=(70, 236, 222),
                       Anemone=(200, 140, 255), AnemoneBase=(70, 50, 120), Crust=(70, 236, 222),
                       Rock=(70, 64, 92), RockDark=(46, 42, 62), Moss=(80, 90, 130),
                       Sand=(64, 60, 82), SandPatch=(84, 74, 112), Pebbles=(54, 50, 70), neon=["CoralTip", "Crust"]),
    "AbyssGlow": pal(Coral=(40, 60, 120), CoralDeep=(24, 30, 70), CoralTip=(90, 255, 230),
                     Anemone=(120, 255, 200), AnemoneBase=(30, 40, 80), Crust=(160, 120, 255),
                     Rock=(40, 42, 64), RockDark=(24, 26, 42), Moss=(40, 70, 90),
                     Sand=(30, 32, 52), SandPatch=(40, 40, 70), Pebbles=(30, 30, 44), neon=["CoralTip", "Anemone", "Crust"]),
}

ZONES = {
    "Shallow Reef": ["ShallowPink", "ShallowOrange"],
    "Kelp Forest": ["KelpGreen"],
    "Coral Kingdom": ["KingdomViolet", "KingdomCyan", "ShallowPink"],
    "Sunken Ship": ["WreckRed"],
    "Volcanic Vents": ["VentEmber"],
    "Crystal Cave": ["CrystalTeal"],
    "Abyssal Trench": ["AbyssGlow"],
}

MATERIAL = {
    "Rock": "Rock", "RockDark": "Rock", "Sand": "Sand", "SandPatch": "Sand", "Pebbles": "Pebble",
    "Shell": "Marble", "ShellBits": "Marble", "Pearl": "Marble", "Moss": "Grass",
}
TRANSPARENCY = {"Glass": 0.25, "GlassWarm": 0.25}

ITEMS = []


def item(name, note, tall, sway=(), extra=None):
    m = bm.Model("Reef" + name, note)
    ITEMS.append((m, {"id": name, "note": note, "tall": tall, "sway": list(sway), "roles": {}, **(extra or {})}))
    return m


def part(m, suffix, role):
    info = next(i for mm, i in ITEMS if mm is m)
    info["roles"][suffix] = role
    return m.part(suffix, PALETTES["ShallowPink"][role], MATERIAL.get(role, "SmoothPlastic"), TRANSPARENCY.get(role, 0.0))


# ---------------------------------------------------------------------------------------------
# geometry helpers (Roblox coords)
# ---------------------------------------------------------------------------------------------
def blob(p, c, r, scale=(1, 1, 1), jitter=0.15, subdiv=2, floor=None, rot=0.0):
    import bmesh
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
    mp = {}
    for vert in tmp.verts:
        x, y, z = vert.co
        j = 1 + rng.uniform(-jitter, jitter)
        lx, ly, lz = x * scale[0] * r * j, y * scale[1] * r * j, z * scale[2] * r * j
        lx, lz = bm.roty(lx, lz, rot)
        yy = c[1] + ly
        if floor is not None:
            yy = max(yy, floor)
        mp[vert] = p.v(c[0] + lx, yy, c[2] + lz)
    faces = [p.f([mp[q] for q in face.verts]) for face in tmp.faces]
    tmp.free()
    p._closed(faces)


def up_face(p, pts):
    """Single face whose normal points up (+Y)."""
    a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[2])
    if (b - a).cross(c - a).y < 0:
        pts = list(reversed(pts))
    p.f([p.vv(q) for q in pts])


def grid_surface(p, fn, nu, nv, double=False):
    """Open surface through fn(u, v) -> point; double = both sides (thin shells, leaves)."""
    pts = [[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    sides = (False, True) if double else (False,)
    for flip in sides:
        vs = [[p.vv(q) for q in row] for row in pts]
        for i in range(nu):
            for j in range(nv):
                quad = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                p.f(list(reversed(quad)) if flip else quad)


def ribbon(p, pts, widths, side):
    """Double-sided flat strip along pts, `side` = horizontal direction of its width."""
    side = Vector(side).normalized()
    for flip in (False, True):
        L = [p.vv(Vector(q) - side * w / 2) for q, w in zip(pts, widths)]
        R = [p.vv(Vector(q) + side * w / 2) for q, w in zip(pts, widths)]
        for i in range(len(pts) - 1):
            quad = [L[i], R[i], R[i + 1], L[i + 1]]
            p.f(list(reversed(quad)) if flip else quad)


# ---------------------------------------------------------------------------------------------
# 1. Brain coral: a low dome covered in meandering ridges
# ---------------------------------------------------------------------------------------------
def brain_coral():
    m = item("BrainCoral", "Brain coral dome (about 4 wide, 1.3 tall) covered in meandering ridges. Scale 0.6-2.5.", False)
    body = part(m, "Body", "Coral")
    ridges = part(m, "Ridges", "CoralDeep")
    R, H, CY = 2.0, 1.6, -0.3
    blob(body, (0, CY, 0), 1.0, scale=(R, H, R), jitter=0.03, subdiv=3, floor=0.0)
    for _ in range(28):
        th, ph, hd = rng.uniform(0.05, 1.1), rng.uniform(0, TAU), rng.uniform(0, TAU)
        pts = []
        for _ in range(26):
            hd += rng.uniform(-0.7, 0.7)
            th = min(1.32, max(0.04, th + math.cos(hd) * 0.1))
            ph += math.sin(hd) * 0.1 / max(math.sin(th), 0.3)
            q = (R * 1.01 * math.sin(th) * math.cos(ph), CY + H * 1.01 * math.cos(th), R * 1.01 * math.sin(th) * math.sin(ph))
            if q[1] > 0.12:
                pts.append(q)
            elif len(pts) > 2:
                break
        if len(pts) > 2:
            ridges.tube(pts, 0.14, segs=5)


# ---------------------------------------------------------------------------------------------
# 2. Fan coral: a cupped fan of branches with a thin web between them
# ---------------------------------------------------------------------------------------------
def fan_coral():
    m = item("FanCoral", "Sea fan, about 8 wide and 6 tall: a cupped lattice of branches with a see-through web, on a "
             "little rock. Flat side faces -Z/+Z. Sways (Fan + Web).", True, sway=["Fan", "Web"])
    fan = part(m, "Fan", "Coral")
    web = part(m, "Web", "CoralTip")
    base = part(m, "Base", "Rock")

    def bend(x, y):
        return 0.08 * x * x + 0.04 * y

    def branch(x, y, ang, length, r, depth):
        pts = [(x, y, bend(x, y))]
        cx, cy, a = x, y, ang
        for _ in range(3):
            a += rng.uniform(-0.12, 0.12)
            cx += math.sin(a) * length / 3
            cy += math.cos(a) * length / 3
            pts.append((cx, cy, bend(cx, cy)))
        fan.tube(pts, [r, r * 0.9, r * 0.8, r * 0.72], segs=5)
        if depth > 0:
            for s in (-1, 1):
                branch(cx, cy, a + s * rng.uniform(0.32, 0.5), length * 0.72, r * 0.76, depth - 1)
        else:
            fan.ico(pts[-1], r * 0.9, 1)

    fan.tube([(0, 0.2, 0), (0.05, 0.8, bend(0, 0.8)), (0, 1.3, bend(0, 1.3))], [0.26, 0.24, 0.22], segs=6)
    for a in (-0.62, 0.0, 0.62):
        branch(0, 1.3, a + rng.uniform(-0.08, 0.08), 1.8, 0.17, 3)
    # web: a polar sheet behind the branches, inside the tips' reach
    def web_pt(u, v):
        a = -1.1 + 2.2 * v
        rr = (0.3 + 0.7 * u) * (3.7 + 0.35 * math.sin(5 * a + 0.7))
        x, y = math.sin(a) * rr, 1.3 + math.cos(a) * rr
        return (x, y, bend(x, y) + 0.02)
    grid_surface(web, web_pt, 4, 22, double=True)
    blob(base, (0, 0.1, 0), 0.75, scale=(1.2, 0.7, 1.0), jitter=0.2, subdiv=1, floor=0.0)


# ---------------------------------------------------------------------------------------------
# 3. Branching (staghorn) coral
# ---------------------------------------------------------------------------------------------
def branch_coral():
    m = item("BranchCoral", "Staghorn coral bush, about 6 wide and 5 tall: forked branches with pale tips on a coral foot.", True)
    br = part(m, "Branches", "Coral")
    tips = part(m, "Tips", "CoralTip")
    base = part(m, "Base", "CoralDeep")

    def grow(b, d, length, r, depth):
        d = Vector(d).normalized()
        pts = [Vector(b)]
        for _ in range(4):
            d = (d + Vector((rng.uniform(-0.18, 0.18), 0.2, rng.uniform(-0.18, 0.18)))).normalized()
            pts.append(pts[-1] + d * (length / 4))
        br.tube([tuple(p) for p in pts], [r * (1 - 0.4 * i / 4) for i in range(5)], segs=6)
        if depth > 0:
            for s in (-1, 1):
                side = Vector((d.z, 0, -d.x)) * s
                grow(tuple(pts[-2]), d + side * rng.uniform(0.5, 0.9), length * 0.66, r * 0.72, depth - 1)
        tips.ico(tuple(pts[-1]), r * 0.62, 1)

    blob(base, (0, 0.1, 0), 1.0, scale=(1.5, 0.7, 1.5), jitter=0.18, subdiv=2, floor=0.0)
    for k in range(6):
        a = TAU * k / 6 + rng.uniform(-0.3, 0.3)
        grow((math.cos(a) * 0.5, 0.45, math.sin(a) * 0.5), (math.cos(a) * 0.55, 1, math.sin(a) * 0.55), 2.2, 0.27, 2)


# ---------------------------------------------------------------------------------------------
# 4. Tube coral (organ-pipe sponge): open tubes with pale rims and dark insides
# ---------------------------------------------------------------------------------------------
def tube_coral():
    m = item("TubeCoral", "Cluster of open tube sponges, about 3 wide and 3.5 tall, pale rims and dark insides.", True)
    tubes = part(m, "Tubes", "Coral")
    rims = part(m, "Rims", "CoralTip")
    inside = part(m, "Inside", "CoralDeep")
    for k in range(7):
        a = TAU * k / 7 + rng.uniform(-0.3, 0.3)
        d = 0.0 if k == 0 else rng.uniform(0.55, 1.0)
        r = rng.uniform(0.34, 0.55)
        h = rng.uniform(1.4, 3.5) if k else 3.4
        p0 = Vector((math.cos(a) * d, 0, math.sin(a) * d))
        axis = Vector((math.cos(a) * d * 0.25, 1, math.sin(a) * d * 0.25)).normalized()
        p1 = p0 + axis * h
        tubes.cyl(tuple(p0), tuple(p1), r * 1.05, r, segs=10)
        rims.cyl(tuple(p1 - axis * 0.15), tuple(p1 + axis * 0.12), r * 1.12, r * 1.16, segs=10)
        inside.cyl(tuple(p1 - axis * 0.02), tuple(p1 + axis * 0.13), r * 0.8, r * 0.8, segs=10)


# ---------------------------------------------------------------------------------------------
# 5. Anemone: a column with three rings of curling tentacles
# ---------------------------------------------------------------------------------------------
def anemone():
    m = item("Anemone", "Sea anemone, about 3.5 wide and 2.4 tall, three rings of tentacles. Sways (Tentacles).", False, sway=["Tentacles"])
    col = part(m, "Column", "AnemoneBase")
    disc = part(m, "Disc", "CoralTip")
    ten = part(m, "Tentacles", "Anemone")
    col.cyl((0, 0, 0), (0, 0.9, 0), 0.72, 0.86, segs=12)
    blob(disc, (0, 0.9, 0), 0.75, scale=(1, 0.25, 1), jitter=0.04, subdiv=2)
    for ring, (count, rad) in enumerate(((10, 0.28), (13, 0.5), (16, 0.72))):
        for k in range(count):
            a = TAU * (k + 0.5 * ring) / count
            out = Vector((math.cos(a), 0, math.sin(a)))
            up = Vector((0, 1, 0))
            L = rng.uniform(1.1, 1.5) * (1.1 - 0.12 * ring)
            p0 = Vector((0, 0.92, 0)) + out * rad
            pts = [p0, p0 + (out * 0.25 + up * 0.5) * L, p0 + (out * 0.55 + up * 0.8) * L, p0 + (out * 0.95 + up * 0.88) * L]
            ten.tube([tuple(q) for q in pts], [0.11, 0.09, 0.07, 0.04], segs=5)


# ---------------------------------------------------------------------------------------------
# 6. Sea grass clump
# ---------------------------------------------------------------------------------------------
def sea_grass():
    m = item("SeaGrass", "Clump of sea grass blades, about 3 wide and 4 tall. Sways (Blades).", False, sway=["Blades"])
    bl = part(m, "Blades", "Grass")
    for _ in range(18):
        a, d = rng.uniform(0, TAU), rng.uniform(0, 0.7)
        bx, bz = math.cos(a) * d, math.sin(a) * d
        lean = rng.uniform(0, TAU)
        lx, lz = math.cos(lean), math.sin(lean)
        h = rng.uniform(2.2, 4.2)
        pts, ws = [], []
        for i in range(9):
            t = i / 8
            pts.append((bx + lx * h * t * t * 0.38, h * t * (1 - 0.12 * t), bz + lz * h * t * t * 0.38))
            ws.append(0.3 * (1 - t) + 0.04)
        ribbon(bl, pts, ws, (-lz, 0, lx))


# ---------------------------------------------------------------------------------------------
# 7. Starfish
# ---------------------------------------------------------------------------------------------
def starfish_item():
    m = item("Starfish", "Plump five-armed starfish, about 2.3 across, with pale dots. Lies on the floor.", False)
    body = part(m, "Body", "Star")
    dots = part(m, "Dots", "StarDots")
    R, N = 1.15, 60

    def rad(a):
        return R * (0.3 + 0.7 * abs(math.cos(2.5 * a)) ** 1.5)

    def top(t, a):
        return 0.06 + 0.4 * (1 - t * t) * (0.45 + 0.55 * rad(a) / R)

    ts = [0.25, 0.5, 0.75, 1.0]
    centre = body.v(0, top(0, 0), 0)
    rings = [[body.v(t * rad(TAU * k / N) * math.cos(TAU * k / N), top(t, TAU * k / N), t * rad(TAU * k / N) * math.sin(TAU * k / N)) for k in range(N)] for t in ts]
    bottom = [body.v(rad(TAU * k / N) * math.cos(TAU * k / N), 0, rad(TAU * k / N) * math.sin(TAU * k / N)) for k in range(N)]
    bc = body.v(0, 0, 0)
    faces = []
    for k in range(N):
        k2 = (k + 1) % N
        faces.append(body.f([centre, rings[0][k], rings[0][k2]]))
        for a, b in zip(rings[:-1], rings[1:]):
            faces.append(body.f([a[k], b[k], b[k2], a[k2]]))
        faces.append(body.f([rings[-1][k], bottom[k], bottom[k2], rings[-1][k2]]))
        faces.append(body.f([bc, bottom[k2], bottom[k]]))
    body._closed(faces)
    for k in range(5):
        a = TAU * k / 5
        for t in (0.3, 0.52, 0.74):
            r = rad(a) * t
            dots.ico((math.cos(a) * r, top(t, a) + 0.01, math.sin(a) * r), 0.075, 1)


# ---------------------------------------------------------------------------------------------
# 8. Giant clam
# ---------------------------------------------------------------------------------------------
def clam():
    m = item("Clam", "Giant clam, about 3.3 long and 2.4 tall, open with a bright wavy mantle and a pearl.", False)
    shell = part(m, "Shell", "Shell")
    mantle = part(m, "Mantle", "Mantle")
    pearl = part(m, "Pearl", "Pearl")
    L, W, D = 1.6, 1.1, 0.8

    def valve(sign, hinge_open):
        def fn(u, v):
            x = -L + 2 * L * u
            k = max(0.06, math.sqrt(max(0.0, 1 - (x / L) ** 2)))
            phi = math.pi * v
            rib = 1 + 0.06 * math.cos(v * math.pi * 14)
            y = D + sign * D * k * math.sin(phi) * rib
            z = W * k * math.cos(phi) * rib
            y += 0.12 * math.sin(8 * math.pi * u) * math.cos(phi) ** 2 * k
            if hinge_open:  # rotate about the hinge line (y = D, z = -W*k) by the open angle
                ang = math.radians(58)
                hz = -W * k
                dy, dz = y - D, z - hz
                y = D + dy * math.cos(ang) + dz * math.sin(ang)
                z = hz - dy * math.sin(ang) + dz * math.cos(ang)
            return (x, y, z)
        grid_surface(shell, fn, 20, 12, double=True)

    valve(-1, False)
    valve(1, True)
    blob(mantle, (0, D + 0.04, 0.05), 1.0, scale=(L * 0.9, 0.2, W * 0.84), jitter=0.08, subdiv=2)
    pearl.ico((0.35, D + 0.3, 0.25), 0.27, 2)


# ---------------------------------------------------------------------------------------------
# 9-10. Rock clusters with coral crust and moss
# ---------------------------------------------------------------------------------------------
def crust_and_moss(crust, moss, blobs, n_crust, n_moss):
    for _ in range(n_crust):
        c, r = rng.choice(blobs)
        a, el = rng.uniform(0, TAU), rng.uniform(0.35, 1.3)
        d = Vector((math.cos(a) * math.cos(el), math.sin(el) * 0.75, math.sin(a) * math.cos(el)))
        q = Vector(c) + d * r * 0.92
        if q.y > 0.3:
            blob(crust, tuple(q), rng.uniform(0.22, 0.45), scale=(1, 0.75, 1), jitter=0.08, subdiv=1)
    for _ in range(n_moss):
        c, r = rng.choice(blobs)
        a = rng.uniform(0, TAU)
        q = Vector(c) + Vector((math.cos(a) * 0.4, 0.72, math.sin(a) * 0.4)) * r
        blob(moss, tuple(q), rng.uniform(0.5, 0.8), scale=(1, 0.22, 1), jitter=0.2, subdiv=1)


def rock_cluster():
    m = item("RockCluster", "Low reef rock cluster, about 9 wide and 4 tall, with coral crust and sea moss. The anchor of a reef patch.", True)
    rock = part(m, "Rock", "Rock")
    dark = part(m, "RockDark", "RockDark")
    crust = part(m, "Crust", "Crust")
    moss = part(m, "Moss", "Moss")
    blobs = [((0, 1.2, 0), 2.4), ((2.3, 0.8, 0.6), 1.8), ((-2.1, 0.7, -0.5), 1.9), ((0.7, 0.6, -2.0), 1.5), ((-0.5, 2.4, 0.3), 1.4)]
    for c, r in blobs:
        blob(rock, c, r, scale=(1, 0.75, 1), jitter=0.12, subdiv=3, floor=0.0, rot=rng.uniform(0, TAU))
    for _ in range(7):
        a = rng.uniform(0, TAU)
        blob(dark, (math.cos(a) * 3.2, 0.2, math.sin(a) * 2.4), rng.uniform(0.45, 0.85), scale=(1, 0.7, 1), jitter=0.25, subdiv=1, floor=0.0)
    crust_and_moss(crust, moss, blobs, 16, 7)


def rock_spire():
    m = item("RockSpire", "Tall reef rock, about 5 wide and 7 tall, stacked ledges with coral crust and moss. For zone edges.", True)
    rock = part(m, "Rock", "Rock")
    dark = part(m, "RockDark", "RockDark")
    crust = part(m, "Crust", "Crust")
    moss = part(m, "Moss", "Moss")
    blobs = [((0, 1.0, 0), 2.0), ((0.4, 2.8, 0.2), 1.6), ((-0.2, 4.4, -0.2), 1.25), ((0.3, 5.8, 0.1), 0.9)]
    for c, r in blobs:
        blob(rock, c, r, scale=(1, 0.7, 1), jitter=0.12, subdiv=3, floor=0.0, rot=rng.uniform(0, TAU))
    for _ in range(5):
        a = rng.uniform(0, TAU)
        blob(dark, (math.cos(a) * 2.2, 0.2, math.sin(a) * 2.2), rng.uniform(0.4, 0.75), scale=(1, 0.7, 1), jitter=0.25, subdiv=1, floor=0.0)
    crust_and_moss(crust, moss, blobs, 14, 6)


# ---------------------------------------------------------------------------------------------
# 11. Sea floor tile (60 x 60, tileable): rippled sand, pink sand patches, shells, sea glass,
#     pebbles and coral rubble
# ---------------------------------------------------------------------------------------------
def sand_h(u, v):
    warp = 0.8 * math.sin(TAU * (2 * u + v))
    ripple = ((math.sin(TAU * (8 * u + 3 * v) + warp) + 1) / 2) ** 2
    dune = 0.12 * math.sin(TAU * (u + v)) * math.cos(TAU * (2 * u - v))
    return 0.14 + dune + 0.22 * ripple


def floor_y(x, z):
    return sand_h((x + TILE / 2) / TILE, (z + TILE / 2) / TILE)


def floor_tile():
    m = item("Floor", "Tileable 60x60 sea floor: rippled sand with pink coral-sand patches, shells, sea glass, pebbles and "
             "coral rubble. Lay it edge to edge over a zone's flat floor (heights 0-0.5).", False, extra={"tile": TILE})
    sand = part(m, "Sand", "Sand")
    patch = part(m, "Patches", "SandPatch")
    shells = part(m, "Shells", "ShellBits")
    pink = part(m, "Rubble", "Rubble")
    glass = part(m, "Glass", "Glass")
    warm = part(m, "GlassWarm", "GlassWarm")
    peb = part(m, "Pebbles", "Pebbles")
    bm.heightfield(sand, TILE, 48, sand_h, zjit=0.02, xyjit=0.2, seed=31)
    M = TILE / 2 - 2

    def rnd(margin=0.0):
        return rng.uniform(-M + margin, M - margin), rng.uniform(-M + margin, M - margin)

    # coral-sand patches (follow the ripples, lifted a little)
    for _ in range(5):
        r0 = rng.uniform(3.0, 6.5)
        cx, cz = rnd(r0)
        ph = [rng.uniform(0, TAU) for _ in range(3)]
        N, RINGS = 22, 3
        def pt(ring, k):
            a = TAU * k / N
            rr = r0 * (1 + 0.22 * math.sin(3 * a + ph[0]) + 0.12 * math.sin(5 * a + ph[1])) * ring / RINGS
            x, z = cx + math.cos(a) * rr, cz + math.sin(a) * rr
            return (x, floor_y(x, z) + 0.07, z)
        c = (cx, floor_y(cx, cz) + 0.07, cz)
        for k in range(N):
            up_face(patch, [c, pt(1, k), pt(1, k + 1)])
            for ring in range(1, RINGS):
                up_face(patch, [pt(ring, k), pt(ring + 1, k), pt(ring + 1, k + 1), pt(ring, k + 1)])

    def scallop(p, x, z, size, rot):
        y = floor_y(x, z)
        hinge = (x, y + 0.06, z)
        K = 8
        arc, mid = [], []
        for k in range(K + 1):
            a = rot + math.radians(-70 + 140 * k / K)
            rr = size * (1.0 if k % 2 == 0 else 0.92)
            arc.append((x + math.sin(a) * rr, y + 0.03, z + math.cos(a) * rr))
            mid.append((x + math.sin(a) * rr * 0.55, y + 0.13 + (0.03 if k % 2 == 0 else 0), z + math.cos(a) * rr * 0.55))
        for k in range(K):
            up_face(p, [hinge, mid[k], mid[k + 1]])
            up_face(p, [mid[k], arc[k], arc[k + 1], mid[k + 1]])

    for _ in range(14):
        x, z = rnd(1)
        scallop(shells, x, z, rng.uniform(0.35, 0.6), rng.uniform(0, TAU))
    for _ in range(7):
        x, z = rnd(1)
        scallop(pink, x, z, rng.uniform(0.3, 0.5), rng.uniform(0, TAU))
    for _ in range(7):  # cone shells lying on their side
        x, z = rnd(1)
        a = rng.uniform(0, TAU)
        y = floor_y(x, z) + 0.12
        L = rng.uniform(0.5, 0.8)
        shells.cyl((x, y, z), (x + math.cos(a) * L, y + 0.02, z + math.sin(a) * L), 0.2, 0.02, segs=7)
    for _ in range(10):  # coral rubble twigs
        x, z = rnd(1)
        a = rng.uniform(0, TAU)
        y = floor_y(x, z) + 0.06
        L = rng.uniform(0.6, 1.1)
        mx, mz = x + math.cos(a) * L / 2 + rng.uniform(-0.2, 0.2), z + math.sin(a) * L / 2 + rng.uniform(-0.2, 0.2)
        pink.tube([(x, y, z), (mx, y + 0.05, mz), (x + math.cos(a) * L, y, z + math.sin(a) * L)], [0.09, 0.08, 0.06], segs=5)
    for p, n in ((glass, 11), (warm, 6)):  # sea glass, half buried
        for _ in range(n):
            x, z = rnd(1)
            p.cbox(x, floor_y(x, z) - 0.04, z, rng.uniform(0.35, 0.55), 0.16, rng.uniform(0.25, 0.4), cut=0.08, bevel=0.05, rot=rng.uniform(0, TAU))
    for _ in range(9):  # pebble groups
        gx, gz = rnd(2)
        for _ in range(rng.randint(2, 5)):
            x, z = gx + rng.uniform(-1, 1), gz + rng.uniform(-1, 1)
            blob(peb, (x, floor_y(x, z), z), rng.uniform(0.16, 0.34), scale=(1, 0.55, 1), jitter=0.15, subdiv=1)


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------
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
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "collide": False, "role": info["roles"][p.suffix],
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons)}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts}
        info["bboxMin"], info["bboxMax"], info["parts"], info["empty"] = mins, maxs, parts, empty
        empty.location = bm.R2B(layout_x - mins[0], 0, -400)
        layout_x += maxs[0] - mins[0] + 4
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)],
              "tris", sum(v["tris"] for v in parts.values()), "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "ReefKit_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "ReefKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    write_import(manifest)
    write_luau()


def write_import(manifest):
    """Studio import script (run with execute_luau in Edit after inserting the uploaded asset as
    ServerStorage.ReefKitImport): rebuilds clean templates into ServerStorage.ReefKit."""
    rows = []
    for name, mi in manifest["models"].items():
        ps = ",".join(f'["{s}"]={{c={{{d["color"][0]},{d["color"][1]},{d["color"][2]}}},m="{d["material"]}",t={d["transparency"]}}}'
                      for s, d in mi["parts"].items())
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        rows.append(f"  {name}={{min={{{mn[0]},{mn[1]},{mn[2]}}},max={{{mx[0]},{mx[1]},{mx[2]}}},parts={{{ps}}}}},")
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reef_import_body.luau")).read()
    with open(os.path.join(ROOT, "models", "ReefKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_reefs.py. Set ASSET below to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + "\n}\n" + body)


def lua_val(v, ind=1):
    pad = "\t" * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        keys = list(v.keys())
        def key(k):
            return k if k.isidentifier() else f'["{k}"]'
        return "{\n" + ",\n".join(f"{pad}\t{key(k)} = {lua_val(v[k], ind + 1)}" for k in keys) + ",\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        if not v:
            return "{}"
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            return "{ " + ", ".join(f"{x:g}" for x in v) + " }"
        return "{ " + ", ".join(lua_val(x, ind) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v)
    return f"{v:g}"


def write_luau():
    models = {}
    for model, info in ITEMS:
        mn, mx = info["bboxMin"], info["bboxMax"]
        e = {"model": model.name, "note": info["note"], "size": [round(mx[a] - mn[a], 2) for a in range(3)],
             "parts": info["roles"], "tall": info["tall"]}
        if info["sway"]:
            e["sway"] = info["sway"]
        if "tile" in info:
            e["tile"] = info["tile"]
        models[info["id"]] = e
    pals = {}
    for name, p in PALETTES.items():
        d = {k: list(v) for k, v in p.items() if k != "neon"}
        if p["neon"]:
            d["neon"] = p["neon"]
        pals[name] = d
    L = [
        "-- Written by assets/blender/make_reefs.py: don't edit by hand, re-run the script.",
        "-- Living reefs kit: semi-realistic Blender coral reef pieces + a sea floor tile (assets/models/ReefKit.glb).",
        "-- In the place: templates are ServerStorage.ReefKit.<model> (pivot = bottom centre, nothing collides).",
        "-- Models: name -> { model, note, size (studs), parts = part name -> colour role, tall (keep away from",
        "--   nests and runs), sway = parts that sway (moving life, later step), tile = floor tile size }.",
        "-- Palettes: set name -> role -> { r, g, b } (+ neon = roles drawn as Neon). The templates carry ShallowPink.",
        "-- Zones: Config.Biomes name -> the palette sets that zone picks from (same meshes, recoloured).",
        "return {",
        f"\tModels = {lua_val(models, 1)},",
        f"\tPalettes = {lua_val(pals, 1)},",
        f"\tZones = {lua_val(ZONES, 1)},",
        "}",
    ]
    path = os.path.join(PROJECT, "src", "shared", "ReefModels.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


# ---------------------------------------------------------------------------------------------
# previews
# ---------------------------------------------------------------------------------------------
_pmats = {}


def pmat(color):
    key = tuple(color)
    if key not in _pmats:
        m = bpy.data.materials.new("P_%d_%d_%d" % key)
        m.diffuse_color = (bm.srgb_to_lin(key[0]), bm.srgb_to_lin(key[1]), bm.srgb_to_lin(key[2]), 1)
        _pmats[key] = m
    return _pmats[key]


def place(name, x, y, z, yaw_deg=0.0, scale=1.0, palette="ShallowPink"):
    info = next(i for m, i in ITEMS if i["id"] == name)
    e = bpy.data.objects.new(f"P_{name}_{x:.1f}_{z:.1f}", None)
    bpy.context.scene.collection.objects.link(e)
    pl = PALETTES[palette]
    for ch in info["empty"].children:
        c = ch.copy()
        c.data = ch.data.copy()
        suffix = ch.name.split("__", 1)[1]
        c.data.materials.clear()
        c.data.materials.append(pmat(pl[info["roles"][suffix]]))
        bpy.context.scene.collection.objects.link(c)
        c.parent = e
        c.location = (0, 0, 0)
        c.hide_render = False
    e.location = bm.R2B(x, y, z)
    e.rotation_euler = (0, 0, math.radians(-yaw_deg))
    e.scale = (scale, scale, scale)
    return e


def shoot(cam, cam_data, frm, to, lens, path, w=1800, h=1000):
    sc = bpy.context.scene
    target = bm.R2B(*to)
    cam.location = bm.R2B(*frm)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_previews():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sea")
    world.color = (bm.srgb_to_lin(70), bm.srgb_to_lin(170), bm.srgb_to_lin(180))
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_end = 2000
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    for _, info in ITEMS:
        for ch in info["empty"].children:
            ch.hide_render = True
    previews = os.path.join(ROOT, "previews")
    # 1. the sheet: rows on floor tiles. Row A = ShallowPink, row B = ShallowOrange (every piece),
    #    row C = coral family recoloured for the later zones.
    pieces = ["BrainCoral", "FanCoral", "BranchCoral", "TubeCoral", "Anemone", "SeaGrass", "Starfish", "Clam", "RockCluster", "RockSpire"]
    for tx in range(-1, 2):
        for tz in range(0, 2):
            place("Floor", tx * TILE, 0, -tz * TILE)
    for row, palette in ((0, "ShallowPink"), (1, "ShallowOrange")):
        x = -36.0
        for name in pieces:
            info = next(i for m, i in ITEMS if i["id"] == name)
            w = info["bboxMax"][0] - info["bboxMin"][0]
            place(name, x + w / 2, 0, -8 - row * 14, 0, 1.0, palette)
            x += w + 2.5
    x = -50.0
    for palette in ("KelpGreen", "KingdomViolet", "KingdomCyan", "WreckRed", "VentEmber", "CrystalTeal", "AbyssGlow"):
        for name, dx in (("BrainCoral", 0), ("FanCoral", 4.5), ("BranchCoral", 10.5)):
            place(name, x + dx, 0, -40, 0, 0.8, palette)
        x += 15.5
    shoot(cam, cam_data, (0, 52, 50), (0, 0, -24), 28, os.path.join(previews, "ReefKit.png"), 2000, 1200)
    # 2. a small reef scene on its own tiles (far away from the sheet)
    for o in list(bpy.data.objects):
        if o.name.startswith("P_"):
            o.hide_render = True
            for ch in o.children:
                ch.hide_render = True
    OX = 400
    for tx in range(-1, 2):
        for tz in range(-1, 2):
            place("Floor", OX + tx * TILE, 0, tz * TILE)
    S = random.Random(5)
    place("RockSpire", OX - 14, 0, -10, 20, 1.6)
    place("RockCluster", OX + 4, 0, -16, 60, 1.4, "ShallowOrange")
    place("FanCoral", OX - 6, 0, -18, 10, 1.3)
    place("FanCoral", OX + 14, 0, -20, -25, 1.0, "ShallowOrange")
    place("BranchCoral", OX - 20, 0, -3, 0, 1.2, "ShallowOrange")
    place("BranchCoral", OX + 12, 0, -9, 40, 0.9)
    place("TubeCoral", OX - 9, 0, -6, 0, 1.1, "ShallowOrange")
    place("TubeCoral", OX + 20, 0, -12, 0, 0.9)
    place("BrainCoral", OX - 2, 0, -6, 0, 1.3)
    place("BrainCoral", OX + 8, 0, -2, 0, 0.8, "ShallowOrange")
    place("Anemone", OX + 2, 0, 2, 0, 1.0)
    place("Anemone", OX - 13, 0, 3, 0, 0.8, "ShallowOrange")
    place("Clam", OX + 6, 0, 6, -30, 1.2)
    for k in range(6):
        place("SeaGrass", OX + S.uniform(-24, 24), 0, S.uniform(-22, 4), S.uniform(0, 360), S.uniform(0.8, 1.2))
    for k in range(4):
        place("Starfish", OX + S.uniform(-15, 15), 0, S.uniform(0, 12), S.uniform(0, 360), S.uniform(0.7, 1.1), S.choice(["ShallowPink", "ShallowOrange"]))
    shoot(cam, cam_data, (OX + 6, 13, 30), (OX, 2.5, -8), 28, os.path.join(previews, "ReefKit_Scene.png"), 1800, 1000)
    print("PREVIEWS done")


def main():
    bm.clear_scene()
    brain_coral()
    fan_coral()
    branch_coral()
    tube_coral()
    anemone()
    sea_grass()
    starfish_item()
    clam()
    rock_cluster()
    rock_spire()
    floor_tile()
    export_and_write()
    render_previews()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "ReefKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
