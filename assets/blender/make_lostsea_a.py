# The Lost Sea scenery kit A: Dragonbone Beach + Fossil Lagoon + Frostbite Bay (semi-realistic low-poly).
#
#   python assets/blender/run_slot.py make_lostsea_a.py                 full run: glb + manifest + blend + sheets
#   python assets/blender/run_slot.py make_lostsea_a.py quick only=DragonSkull,IceArch out=<folder>
#                                                                       test renders only (writes nothing in the project)
#
# Same conventions as build_models.py / make_landmarks.py: Roblox coordinates, 1 unit = 1 stud, front = -Z,
# origin = bottom centre at floor level (y 0). Feet and roots reach about 1 stud below 0, so bboxMin y is about -1
# and the import has to place models with bboxMin (the ReefKit import does). Parts whose name starts with "Glow" are Neon.
import bpy, bmesh, math, random, json, os, sys
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv = sys.argv
sys.argv = _argv[:_argv.index("--")] if "--" in _argv else _argv  # the toolkits read argv[0] as their assets folder
import build_models as bm  # noqa: E402
import make_landmarks as lm  # noqa: E402
sys.argv = _argv

ARGS = _argv[_argv.index("--") + 1:] if "--" in _argv else []
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
QUICK = "quick" in ARGS
ONLY = [s for s in OPT.get("only", "").split(",") if s]
KIT = "LostSeaKit_A"
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = OPT.get("out", os.path.join(ROOT, "previews"))
TAU = math.pi * 2
R = random.Random(1)

# palette ---------------------------------------------------------------------------------------
BONE = (234, 220, 186)
BONE_D = (150, 126, 96)
TOOTH = (255, 247, 222)
HORN = (112, 84, 66)
MOSS = (112, 156, 54)
VINE = (58, 116, 52)
BLOOM = (255, 104, 72)
BASALT = (66, 58, 66)
STONE = (128, 130, 122)
STONE_D = (78, 80, 80)
STONE_L = (176, 174, 156)
FERN = (74, 150, 62)
FERN_L = (150, 204, 76)
BARK = (104, 72, 50)
DEAD = (166, 118, 62)
AMBER = (255, 158, 36)
G_AMBER = (255, 140, 16)
G_FLAME = (255, 96, 12)
WOOD = (158, 108, 66)
WOOD_D = (98, 64, 42)
SANDSTONE = (182, 146, 100)
SANDSTONE_D = (128, 98, 70)
ICE = (138, 208, 242)
ICE_D = (44, 128, 200)
SNOW = (246, 251, 255)
G_ICE = (30, 200, 255)
GOLD = (255, 190, 60)

ITEMS = []      # (model, info)
BUILD = []      # (name, zone, budget, size, fn)


def item(name, zone, budget, size):
    def wrap(fn):
        BUILD.append((name, zone, budget, size, fn))
        return fn
    return wrap


# geometry helpers (Roblox coordinates) ---------------------------------------------------------
def V(*a):
    return Vector(a if len(a) == 3 else a[0])


def lerp(a, b, t):
    return a + (b - a) * t


def nz(x, y=0.0, z=0.0, s=1.0, seed=0.0):
    return noise.noise(Vector((x * s + seed * 7.31, y * s - seed * 3.7, z * s + seed * 1.9)))


def spline(pts, n):
    """Catmull-Rom through pts (tuples of any length), n + 1 samples."""
    m = len(pts) - 1
    out = []
    for i in range(n + 1):
        t = i / n * m
        k = min(int(t), m - 1)
        f = t - k
        p0, p1, p2, p3 = pts[max(k - 1, 0)], pts[k], pts[k + 1], pts[min(k + 2, m)]
        out.append(tuple(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def etube(part, pts, rs, segs=6, up=(0, 1, 0), caps=True, phase=0.0, fixed=False):
    """Tube with an elliptical section. rs = (radius along `up`, radius sideways) or one number, per point.
    A zero radius at an end makes a clean point."""
    pts = [V(p) for p in pts]
    n = len(pts)
    if not isinstance(rs, list):
        rs = [rs] * n
    rs = [(r, r) if isinstance(r, (int, float)) else r for r in rs]
    nrm = V(up)
    rings = []
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if fixed:
            nrm = V(up)
        nrm = nrm - t * nrm.dot(t)
        if nrm.length < 1e-5:
            nrm = t.orthogonal()
        nrm = nrm.normalized()
        b = t.cross(nrm)
        if max(rs[i]) < 1e-4:
            rings.append([part.vv(pts[i])])
            continue
        ring = []
        for k in range(segs):
            a = phase + TAU * k / segs
            ring.append(part.vv(pts[i] + nrm * (math.cos(a) * rs[i][0]) + b * (math.sin(a) * rs[i][1])))
        rings.append(ring)
    skin(part, rings, caps)
    return rings


def skin(part, rings, caps=True):
    faces = []
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        n = max(len(a), len(b))
        for k in range(n):
            q = (k + 1) % n
            if len(a) == 1:
                faces.append(part.f([a[0], b[q], b[k]]))
            elif len(b) == 1:
                faces.append(part.f([a[k], a[q], b[0]]))
            else:
                faces.append(part.f([a[k], a[q], b[q], b[k]]))
    if caps:
        if len(rings[0]) > 2:
            faces.append(part.f(list(reversed(rings[0]))))
        if len(rings[-1]) > 2:
            faces.append(part.f(rings[-1]))
    part._closed(faces)


def hull(part, pts):
    """Convex hull of points."""
    t = bmesh.new()
    vs = [t.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(t, input=vs, use_existing_faces=False)
    mp, faces = {}, []
    for f in [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]:
        loop = []
        for v in f.verts:
            if v not in mp:
                mp[v] = part.vv(v.co)
            loop.append(mp[v])
        faces.append(part.f(loop))
    t.free()
    part._closed(faces)


def euler(yaw=0.0, pitch=0.0, roll=0.0):
    """Rotation matrix, degrees: roll about Z, then pitch about X, then yaw about Y."""
    return Matrix.Rotation(math.radians(yaw), 3, "Y") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Z")


def rock(part, c, size, n=16, boxy=0.45, jit=0.16, rot=None, zmax=None, ymin=None):
    """Chunky chiselled boulder: hull of a jittered point ball, squared off by `boxy`."""
    rot = rot or euler(R.uniform(0, 360))
    pts = []
    off = R.random() * 9
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(max(0, 1 - y * y))
        a = off + i * 2.39996
        d = [math.cos(a) * r, y, math.sin(a) * r]
        d = [math.copysign(abs(q) ** (1 - boxy), q) * (1 + R.uniform(-jit, jit)) for q in d]
        p = V(c) + rot @ V(d[0] * size[0] / 2, d[1] * size[1] / 2, d[2] * size[2] / 2)
        if zmax is not None:
            p.z = min(p.z, zmax)
        if ymin is not None:
            p.y = max(p.y, ymin)
        pts.append(p)
    hull(part, pts)


def block(part, c, size, rot=None, ch=0.18, jit=0.06, top=1.0, topz=None):
    """Hand-cut stone block (chamfered corners, a little crooked). c = centre; top = width factor of the top face."""
    rot = rot or Matrix.Identity(3)
    topz = top if topz is None else topz
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                j = V(R.uniform(-jit, jit), R.uniform(-jit, jit), R.uniform(-jit, jit))
                k, kz = (top, topz) if sy > 0 else (1.0, 1.0)
                h = V(sx * size[0] / 2 * k, sy * size[1] / 2, sz * size[2] / 2 * kz) + j
                if ch <= 0:
                    pts.append(V(c) + rot @ h)
                    continue
                for ax in range(3):
                    q = h.copy()
                    q[ax] -= math.copysign(ch, h[ax])
                    pts.append(V(c) + rot @ q)
    hull(part, pts)


def prism(part, pts, off, back=True):
    """Closed prism: polygon pts (any winding) pushed along off. back=False: the pushed cap is buried in something, drop it."""
    a = [part.vv(p) for p in pts]
    b = [part.vv(V(p) + V(off)) for p in pts]
    n = len(a)
    faces = [part.f([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]) for i in range(n)]
    faces += [part.f(list(reversed(a))), part.f(b)]
    part._closed(faces)
    if not back:
        part.buried = getattr(part, "buried", []) + [faces[-1]]


def spike(part, base, tip, r, segs=5, bend=(0, 0, 0), rings=3, flat=1.0, up=(0, 1, 0)):
    """Curved cone: tooth, claw, thorn, icicle."""
    base, tip, bend = V(base), V(tip), V(bend)
    pts, rs = [], []
    for i in range(rings + 1):
        t = i / rings
        pts.append(base.lerp(tip, t) + bend * (4 * t * (1 - t)))
        rr = r * (1 - t) ** 0.75
        rs.append((rr, rr * flat))
    rs[-1] = (0, 0)
    etube(part, pts, rs, segs, up=up)


def leaf(part, a, tip, side, w, sag=(0, 0, 0)):
    """Kite-shaped leaf, both sides, folded along the middle."""
    a, tip, side = V(a), V(tip), V(side)
    m = a.lerp(tip, 0.42) + V(sag)
    l, r = m + side * w / 2, m - side * w / 2
    part.dtri(a, l, tip)
    part.dtri(a, tip, r)


def frond(part, base, yaw, length, rise=60, droop=50, pairs=10, lw=1.6, stem=0.12, segs=6, start=0.12, stem_part=None, fold=0.2,
          tri=False):
    """Fern frond arching out at `yaw` (degrees): rises at `rise` degrees, ends hanging `droop` degrees below level."""
    y = math.radians(yaw)
    d, side, up = V(math.cos(y), 0, math.sin(y)), V(-math.sin(y), 0, math.cos(y)), V(0, 1, 0)
    pts = [V(base)]
    for i in range(segs):
        a = math.radians(lerp(rise, -droop, ((i + 0.5) / segs) ** 0.9))
        pts.append(pts[-1] + (d * math.cos(a) + up * math.sin(a)) * (length / segs))
    etube(stem_part or part, pts, [stem * (1 - 0.8 * i / segs) for i in range(segs + 1)], 3, up=side, caps=False)

    def at(t):
        f = min(t * segs, segs - 1e-4)
        k = int(f)
        return pts[k].lerp(pts[k + 1], f - k), (pts[k + 1] - pts[k]).normalized()

    gap = length * (1 - start) / pairs
    for j in range(pairs):
        t = start + (1 - start) * (j + 0.3) / pairs
        p, tan = at(t)
        n = side.cross(tan)
        n = n if n.y > 0 else -n
        prof = (0.55 + 1.5 * t if t < 0.3 else 1.0 - 0.82 * ((t - 0.3) / 0.7) ** 1.3)
        for s in (-1, 1):
            dirn = (side * s + tan * 0.55 - n * fold).normalized()
            tip = p + dirn * lw * prof
            if tri:
                part.dtri(p - tan * gap * 0.42, p + tan * gap * 0.5, tip)
            else:
                leaf(part, p, tip, tan, gap * 0.98, n * 0.05 * lw)
    p, tan = at(1.0)
    leaf(part, p - tan * 0.1, p + tan * lw * 0.45, side, gap * 0.6)
    return pts


def fiddlehead(part, base, h, r, yaw=0, thick=0.16, segs=4):
    """Young fern shoot, rolled up like a snail."""
    y = math.radians(yaw)
    d = V(math.cos(y), 0, math.sin(y))
    pts, rs = [V(base)], [thick]
    for i in range(1, 4):
        pts.append(V(base) + V(0, h * i / 4, 0) + d * (0.12 * h * math.sin(i / 4 * math.pi)))
        rs.append(thick)
    c = V(base) + V(0, h, 0) + d * r
    for i in range(9):
        a = math.pi - i * 0.72
        q = r * (1 - i * 0.09)
        pts.append(c + d * (math.cos(a) * q) + V(0, math.sin(a) * q, 0))
        rs.append(thick * (1 - 0.06 * i))
    etube(part, pts, rs, segs, up=(-math.sin(y), 0, math.cos(y)))


def vine(part, top, length, sway=0.5, w=0.13, leaves=6, lsize=0.9, seed=None):
    s = R.uniform(0, 9) if seed is None else seed
    n = max(3, int(length / 2))
    pts = [V(top) + V(math.sin(i / n * 4 + s) * sway * i / n, -length * i / n, math.cos(i / n * 3 + s) * sway * 0.7 * i / n) for i in range(n + 1)]
    etube(part, pts, [w * (1 - 0.6 * i / n) for i in range(n + 1)], 3, up=(1, 0, 0), caps=False)
    for j in range(leaves):
        t = (j + 0.8) / (leaves + 0.3)
        f = min(t * n, n - 1e-4)
        p = pts[int(f)].lerp(pts[int(f) + 1], f - int(f))
        a = s + j * 2.4
        d = V(math.cos(a), -0.75, math.sin(a))
        leaf(part, p, p + d * lsize * R.uniform(0.8, 1.2), V(-math.sin(a), 0, math.cos(a)), lsize * 0.7)


def fix_normals(part):
    if part.closed:
        bmesh.ops.recalc_face_normals(part.bm, faces=[f for f in part.closed if f.is_valid])
        part.closed = []
    part.bm.normal_update()


def cover(dst, srcs, thick=0.35, up=0.6, lip=0.5, keep=None, occl=None, cell=0):
    """Moss or snow lying on everything in srcs that faces up: a thick skin over the faces, with a dripping edge.
    keep(x, y, z) -> bool picks the patches; cell = cut the faces to about this size first, for a natural outline."""
    for part in srcs + (occl or []):
        fix_normals(part)
    trees = [BVHTree.FromBMesh(p.bm) for p in srcs + (occl or [])]
    zup = Vector((0, 0, 1))
    for part in srcs:
        t = part.bm.copy()
        t.normal_update()
        bmesh.ops.delete(t, geom=[f for f in t.faces if f.normal.z < up], context="FACES")
        for _ in range(4 if cell else 0):
            bmesh.ops.triangulate(t, faces=t.faces[:])
            long = [e for e in t.edges if e.calc_length() > cell * 1.35]
            if not long:
                break
            bmesh.ops.subdivide_edges(t, edges=long, cuts=1)
        t.normal_update()
        chosen = []
        for f in t.faces:
            c = f.calc_center_median()
            if keep and not keep(*bm.B2R(c)):
                continue
            if any(tr.ray_cast(c + f.normal * 0.03, zup, 60)[0] is not None for tr in trees):
                continue
            chosen.append(f)
        ids = set(chosen)
        nv, tops, lows = {}, {}, {}
        for f in chosen:
            for v in f.verts:
                nv[v] = nv.get(v, Vector()) + f.normal
        for v, n in nv.items():
            n = n.normalized()
            inner = all(f in ids for f in v.link_faces) and not v.is_boundary
            tops[v] = dst.bm.verts.new(v.co + n * thick * R.uniform(0.75, 1.25) * (1.25 if inner else 0.85))
            h = Vector((n.x, n.y, 0))
            lows[v] = dst.bm.verts.new(v.co + h * 0.1 - zup * lip * R.uniform(0.15, 1.5))
        for f in chosen:
            dst.f([tops[v] for v in f.verts])
            for lp in f.loops:
                if any(g in ids and g is not f for g in lp.edge.link_faces):
                    continue
                a, b = lp.vert, lp.link_loop_next.vert
                dst.f([tops[b], tops[a], lows[a], lows[b]])
        t.free()


def carve(part, inner, build):
    """Cuts the shape made by build(tmp_part) out of part; the walls of the hole go to `inner` (its own colour)."""
    cut = bm.Part(part.model, "_cut", (0, 0, 0), "SmoothPlastic", 0, False, "Box", {})
    build(cut)
    objs = []
    for i, p in enumerate((part, cut)):
        fix_normals(p)
        me = bpy.data.meshes.new("tmp")
        p.bm.to_mesh(me)
        for k in range(2):
            me.materials.append(bpy.data.materials.get(f"cut{k}") or bpy.data.materials.new(f"cut{k}"))
        for poly in me.polygons:
            poly.material_index = i
        o = bpy.data.objects.new("tmp", me)
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    md = objs[0].modifiers.new("b", "BOOLEAN")
    md.operation, md.object, md.solver = "DIFFERENCE", objs[1], "EXACT"
    md.use_self = True
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(objs[0].evaluated_get(bpy.context.evaluated_depsgraph_get()))
    part.bm.free()
    part.bm, part.closed = bmesh.new(), []
    vmap = {}
    for poly in me.polygons:
        dst = inner if poly.material_index == 1 else part
        loop = []
        for vi in poly.vertices:
            key = (dst.suffix, vi)
            if key not in vmap:
                vmap[key] = dst.bm.verts.new(me.vertices[vi].co)
            loop.append(vmap[key])
        dst.f(loop)
    for p in (part, inner):
        big = [f for f in p.bm.faces if len(f.verts) > 4]
        if big:
            bmesh.ops.triangulate(p.bm, faces=big)
    cut.bm.free()
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


def _slice(part, co, no):
    fix_normals(part)
    bmesh.ops.bisect_plane(part.bm, geom=part.bm.verts[:] + part.bm.edges[:] + part.bm.faces[:], dist=1e-4, plane_co=bm.R2B(*co), plane_no=bm.R2B(*no))


def stripe(parts, dst, y, no, thick, where=None):
    """A band of `dst` colour running straight through the ice, like the blue layers in real icebergs.
    y = height of the band on the Y axis, no = which way it is tilted."""
    no = V(no).normalized()
    for part in parts:
        for q in (y, y + thick):
            _slice(part, (0, q, 0), no)
        mp, gone = {}, []
        for f in part.bm.faces:
            d = (V(bm.B2R(f.calc_center_median())) - V(0, y, 0)).dot(no)
            if 0 < d < thick * no.y and (where is None or where(*bm.B2R(f.calc_center_median()))):
                gone.append(f)
                dst.f([mp.setdefault(v, None) or mp.__setitem__(v, dst.bm.verts.new(v.co)) or mp[v] for v in f.verts])
        bmesh.ops.delete(part.bm, geom=gone, context="FACES")


def cut_floor(part, y=-1.0):
    """Slices off whatever is under the floor."""
    _slice(part, (0, y, 0), (0, 1, 0))
    bmesh.ops.delete(part.bm, geom=[f for f in part.bm.faces if bm.B2R(f.calc_center_median())[1] < y], context="FACES")


def bone_shaft(part, a, b, r, knob=1.5, segs=6, bend=(0, 0, 0)):
    """Limb bone with knobbly ends."""
    a, b = V(a), V(b)
    ts = [0, 0.06, 0.2, 0.5, 0.8, 0.94, 1]
    ks = [0.8, knob, 1.0, 0.8, 1.0, knob, 0.8]
    etube(part, [a.lerp(b, t) + V(bend) * (4 * t * (1 - t)) for t in ts], [r * k for k in ks], segs)


# =================================================================================================
# Dragonbone Beach
# =================================================================================================
def patches(scale, seed, thr=0.0, ymin=-99.0):
    """keep() for cover(): noise patches above a height."""
    return lambda x, y, z: y > ymin and nz(x, y * 0.5, z, scale, seed) > thr


def bloom(part, p, r=0.42):
    for k in range(5):
        a = TAU * k / 5
        d = V(math.cos(a), 0.45, math.sin(a))
        leaf(part, p, V(p) + d * r * 1.5, V(-math.sin(a), 0, math.cos(a)), r * 1.1)


@item("DragonRibs", "beach", 4500, (46, 36, 72))
def dragon_ribs(m):
    left = m.part("RibsLeft", BONE, "Limestone", collide=True, fidelity="Default")
    right = m.part("RibsRight", BONE, "Limestone", collide=True, fidelity="Default")
    spine = m.part("Spine", BONE, "Limestone")
    dark = m.part("BoneDark", BONE_D, "Limestone")
    moss = m.part("Moss", MOSS, "Grass")
    vines = m.part("Vines", VINE, "SmoothPlastic")
    blooms = m.part("Blooms", BLOOM, "SmoothPlastic")
    path = spline([(-1.5, 20.5, -36), (-0.5, 25, -29), (0, 28.6, -18), (0, 29.8, -6), (0, 28.4, 6), (1, 24.4, 16), (4.5, 17.5, 24.0),
                   (9.5, 8.6, 30), (14, -0.6, 34.5)], 80)

    def at_z(z):
        for a, b in zip(path[:-1], path[1:]):
            if a[2] <= z <= b[2]:
                f = (z - a[2]) / (b[2] - a[2])
                return V(a).lerp(V(b), f)
        return V(path[-1])

    # vertebrae: spool-shaped bodies with a raked fin on top, getting smaller towards the tail
    n = 15
    for i in range(n):
        t = (i + 0.5) / n
        f = t * 80
        p, q = V(path[int(f)]), V(path[min(int(f) + 1, 80)])
        c = p.lerp(q, f - int(f))
        tan = (V(path[min(int(f) + 2, 80)]) - V(path[max(int(f) - 2, 0)])).normalized()
        s = 1.0 if t < 0.55 else lerp(1.0, 0.4, (t - 0.55) / 0.45)
        if t < 0.2:
            s = lerp(0.72, 1.0, t / 0.2)
        L = 2.4 * lerp(1, s, 0.4)
        etube(spine, [c - tan * L, c - tan * L * 0.25, c + tan * L * 0.25, c + tan * L],
              [(2.3 * s, 2.7 * s), (1.5 * s, 1.7 * s), (1.5 * s, 1.7 * s), (2.3 * s, 2.7 * s)], 6)
        upv = (V(0, 1, 0) - tan * tan.y).normalized()
        h = (6.2 if t < 0.6 else 6.2 * s) * R.uniform(0.85, 1.08) * (0.7 if t < 0.12 else 1)
        b0 = c + upv * 1.0 * s
        etube(spine, [b0, b0 + upv * h * 0.55 + tan * 0.7 * s, b0 + upv * h + tan * 2.1 * s],
              [(1.7 * s, 0.7 * s), (1.15 * s, 0.5 * s), (0, 0)], 4, up=tan)
        if i < n - 1:
            k = int((i + 1) / n * 80)
            d0, d1 = V(path[k - 1]), V(path[min(k + 1, 80)])
            etube(dark, [d0, d1], 1.35 * s, 6, caps=False)
    # ribs
    zs = [-29.5, -20.5, -11.5, -2.5, 6.5, 14.5, 21.5]
    ws = [15.5, 19.5, 21.8, 22.2, 20.6, 17.0, 12.5]
    for i, (z, w) in enumerate(zip(zs, ws)):
        c = at_z(z)
        k = [0.8, 0.95, 1.05, 1.1, 1.0, 0.88, 0.7][i]
        for s in (-1, 1):
            part = left if s < 0 else right
            h = c.y
            lean = 1.2 + 0.5 * i * 0.4
            pts = [(c.x + s * 0.8, h - 0.4, z), (c.x + s * w * 0.38, h + 0.6, z + 0.2), (c.x + s * w * 0.8, h * 0.84, z + 0.6), (s * w, h * 0.55, z + 1.0),
                   (s * w * 0.99, h * 0.27, z + 1.0 + lean * 0.3), (s * w * 0.8, -1.1, z + 1.0 + lean)]
            rr = [(1.15, 0.95), (1.55, 1.05), (1.75, 1.1), (1.7, 1.05), (1.45, 0.95), (1.0, 0.8)]
            if i == 0:  # the front pair ends in points above the sand, like open pincers
                pts = pts[:4] + [(s * w * 0.95, h * 0.33, z - 0.5), (s * w * 0.62, h * 0.13, z - 2.2)]
                rr[-1] = (0.12, 0.12)
            sm = [tuple(a) for a in spline([p + r for p, r in zip(pts, rr)], 9)]
            if (i, s) == (4, -1):  # snapped rib: a splintered end, the rest lies on the sand
                sm = sm[:6]
            etube(part, [q[:3] for q in sm], [(q[3] * k, q[4] * k) for q in sm], 6, up=(0, 0, 1), fixed=True, phase=TAU / 12)
            if (i, s) == (4, -1):
                e, e2 = V(sm[-1][:3]), V(sm[-2][:3])
                d = (e - e2).normalized()
                for q in range(4):
                    a = TAU * q / 4 + 0.4
                    o = V(math.sin(a) * 0.5, 0, math.cos(a) * 0.85)
                    spike(dark, e + o - d * 0.5, e + o + d * R.uniform(0.9, 2.2), 0.6, 4, rings=1)
                etube(part, [(-19.8, 0.9, 1.4), (-20.6, 0.6, 5), (-20.4, 0.4, 9.5), (-18.2, 0.3, 13.2)],
                      [(1.0, 1.3), (1.1, 1.4), (1.0, 1.25), (0.5, 0.7)], 6)
                for q in range(3):
                    spike(dark, (-19.8 + (q - 1) * 0.6, 0.9, 1.7), (-19.6 + (q - 1) * 0.8, 1.0 + q * 0.3, 0.1), 0.55, 4, rings=1)
    cover(moss, [spine, left, right], 0.42, 0.6, 1.2, patches(0.3, 3, 0.14, 10), cell=2.6)
    # vines: curtains near the shoulders of the ribs, clear of the walkway
    spots = [(0, 1, 0.62, 9), (1, -1, 0.7, 13), (2, 1, 0.78, 12), (2, -1, 0.5, 8), (3, -1, 0.8, 14), (3, 1, 0.55, 9), (4, 1, 0.8, 11), (5, -1, 0.7, 9), (6, 1, 0.75, 7)]
    for i, s, f, ln in spots:
        c = at_z(zs[i])
        x = c.x + s * ws[i] * f
        y = c.y * (1.0 if f < 0.65 else 0.88) - 0.9
        vine(vines, (x, y, zs[i] + 0.5), ln, 0.9, 0.2, 7, 1.7)
        bloom(blooms, (x + 0.3, y - 0.2, zs[i] - 1.2), 0.85)


@item("DragonSkull", "beach", 4500, (36, 28, 46))
def dragon_skull(m):
    bone = m.part("Bone", BONE, "Limestone", collide=True, fidelity="Default")
    jaws = m.part("Jaw", BONE, "Limestone", collide=True, fidelity="Default")
    horn = dark = m.part("Horns", HORN, "Slate")      # horns, and the dark insides of the holes
    teeth = m.part("Teeth", TOOTH, "SmoothPlastic")
    eyes = m.part("GlowEyes", G_AMBER, "Neon")
    moss = m.part("Moss", MOSS, "Grass")
    vines = m.part("Vines", VINE, "SmoothPlastic")
    tilt = math.radians(8)

    def P(x, y, z):  # the upper skull is tipped back round its jaw hinge
        dy, dz = y - 8, z - 14
        return V(x, 8 + dy * math.cos(tilt) - dz * math.sin(tilt), 14 + dz * math.cos(tilt) + dy * math.sin(tilt))

    #  z     top        ridge/brow      upper side     cheek          tooth line    palate      centre
    T = [(-23.4, (0, 15.2), (1.4, 15.0), (2.6, 14.4), (3.4, 13.6), (3.6, 12.9), (3.2, 12.2), (2.0, 12.2), (0, 12.4)),
         (-21.4, (0, 18.0), (1.8, 18.0), (4.0, 17.4), (5.6, 16.0), (6.2, 14.2), (6.2, 11.8), (5.0, 12.2), (0, 12.6)),
         (-18.0, (0, 18.9), (2.0, 19.0), (4.8, 18.6), (7.0, 17.0), (8.0, 14.4), (8.2, 11.4), (6.9, 12.0), (0, 12.8)),
         (-13.6, (0, 17.4), (1.8, 17.7), (4.6, 17.1), (6.6, 15.8), (7.9, 13.9), (8.3, 11.4), (7.1, 12.0), (0, 13.2)),
         (-9.0, (0, 17.3), (1.8, 17.7), (4.8, 17.2), (7.0, 15.9), (8.5, 13.9), (8.8, 11.4), (7.2, 12.0), (0, 13.4)),
         (-5.0, (0, 19.2), (2.4, 19.3), (5.4, 18.7), (7.4, 16.6), (8.9, 14.0), (9.2, 11.3), (7.4, 12.0), (0, 13.4)),
         (-1.0, (0, 21.8), (3.4, 21.9), (8.6, 21.4), (10.4, 18.2), (10.9, 14.4), (10.5, 11.0), (7.6, 12.0), (0, 13.4)),
         (3.5, (0, 23.8), (4.2, 23.9), (12.2, 23.0), (13.6, 18.8), (13.0, 13.8), (11.9, 10.4), (8.0, 12.0), (0, 13.4)),
         (8.0, (0, 24.2), (4.2, 23.9), (11.4, 22.4), (13.0, 18.4), (12.8, 13.2), (12.1, 9.0), (8.6, 11.6), (0, 13.2)),
         (13.0, (0, 22.4), (3.4, 22.0), (8.4, 20.0), (10.2, 17.2), (10.4, 13.8), (9.6, 11.0), (7.0, 12.0), (0, 13.0)),
         (18.0, (0, 17.6), (1.8, 17.6), (4.4, 16.8), (5.4, 15.6), (5.4, 14.4), (4.8, 13.0), (3.4, 12.8), (0, 12.8))]
    N = 14
    pos = []
    for z, *half in T:
        ring = [(x, y) for x, y in half] + [(-x, y) for x, y in half[6:0:-1]]
        pos.append([P(x + R.uniform(-0.12, 0.12), y + R.uniform(-0.12, 0.12), z) for x, y in ring])
    verts = [[bone.vv(p) for p in ring] for ring in pos]
    holes = {(5, 2): 0, (5, 3): 0, (6, 2): 0, (6, 3): 0, (1, 2): 1, (3, 3): 2, (8, 3): 3}  # (station, segment) -> which hole
    faces = []
    for s in range(len(T) - 1):
        for k in range(N):
            if (s, k) in holes or (s, N - 1 - k) in holes:
                continue
            a, b, c, d = verts[s][k], verts[s][(k + 1) % N], verts[s + 1][(k + 1) % N], verts[s + 1][k]
            faces.append(bone.f([a, b, c, d]))
    faces += [bone.f(verts[0]), bone.f(verts[-1])]
    bone._closed(faces)

    def socket(s0, s1, k0, k1, inw, fill, turn, depths, rim, glow=None):
        """Round hole in the side of the skull: a bone plate fills the corners, a dark funnel goes in, a rim runs round it."""
        loop = [(s, k0) for s in range(s0, s1)] + [(s1, k) for k in range(k0, k1)] + [(s, k1) for s in range(s1, s0, -1)] + [(s0, k) for k in range(k1, k0, -1)]
        for side in (1, -1):
            L = [pos[s][k if side > 0 else (N - k) % N] for s, k in loop]
            C = sum(L, V(0, 0, 0)) / len(L)
            iw = V(inw[0] * side, inw[1], inw[2]).normalized()
            u = (V(0, 1, 0).cross(iw)).normalized() * side       # towards the back of the skull
            u = u if u.z > 0 else -u
            v = iw.cross(u).normalized()
            v = v if v.y > 0 else -v
            A, B = max(abs((p - C).dot(u)) for p in L), max(abs((p - C).dot(v)) for p in L)
            E = []
            for p in L:
                q = math.atan2((p - C).dot(v) / B, (p - C).dot(u) / A)
                x, y = math.cos(q) * A * fill, math.sin(q) * B * fill
                E.append(C - iw * 0.25 + u * (x * math.cos(turn) - y * math.sin(turn)) + v * (x * math.sin(turn) + y * math.cos(turn)))
            n = len(L)

            def bridge(part, a, b):
                for i in range(n):
                    q = [a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]
                    part.f(q if side > 0 else q[::-1])
            bridge(bone, [bone.vv(p) for p in L], [bone.vv(p) for p in E])
            vs = [[dark.vv(p) for p in E]] + [[dark.vv(C + (p - C) * f + iw * d) for p in E] for f, d in depths]
            for a, b in zip(vs[:-1], vs[1:]):
                bridge(dark, a, b)
            dark.f(vs[-1] if side > 0 else vs[-1][::-1])
            if rim:
                bone.tube([tuple(p) for p in E], rim, segs=5, loop=True, up=tuple(iw))
            if glow:
                r, d = glow
                q = C + iw * d
                eyes.ico(tuple(q), r, 2, scale=(0.95, 0.95, 0.95), jitter=0.015)
                f = q - iw * (r * 0.9)      # slit pupil
                prism(horn, [f + v * r * 0.74, f + u * 0.42, f - v * r * 0.74, f - u * 0.42], -iw * 0.2)
    socket(5, 7, 2, 4, (-0.8, 0.02, 0.6), 0.86, 0.22, [(0.86, 0.9), (0.7, 3.2)], 0.62, (2.75, 1.55))
    socket(1, 2, 2, 3, (-0.85, -0.3, 0.2), 0.92, 0.0, [(0.7, 0.8), (0.4, 1.8)], 0.4)
    socket(3, 4, 3, 4, (-1, 0, 0.1), 0.95, 0.0, [(0.8, 0.7), (0.55, 1.6)], None)
    socket(8, 9, 3, 4, (-0.8, 0, -0.5), 0.95, 0.0, [(0.8, 0.9), (0.5, 2.2)], None)
    brow = {}
    for s in (-1, 1):      # angry brow plates over the sockets
        brow[s] = [P(s * 3.6, 18.3, -9.8), P(s * 6.8, 19.3, -6.4), P(s * 10.7, 21.0, -2.0), P(s * 14.0, 23.3, 3.2), P(s * 13.2, 23.9, 8.8)]
        etube(bone, brow[s], [(0.5, 0.8), (0.95, 1.4), (1.15, 1.75), (1.1, 1.6), (0.4, 0.7)], 6)
        # cheek arch down to the jaw hinge
        etube(jaws, [P(s * 11.6, 13.0, 4.5), P(s * 12.4, 9.6, 9.0), V(s * 12.0, 6.4, 13.6), V(s * 11.6, 2.8, 14.6)],
              [(1.5, 1.1), (1.9, 1.25), (1.9, 1.3), (1.5, 1.1)], 6, up=(0, 0, 1))
        # lower jaw: a bar on each side that dives into the sand at the chin, so you can walk in
        etube(jaws, [(s * 11.4, 4.4, 17.0), (s * 11.7, 3.6, 12.0), (s * 11.0, 2.6, 5.0), (s * 9.9, 2.0, -4.0), (s * 9.0, 1.5, -12.0), (s * 8.4, 0.9, -17.5), (s * 6.6, -0.5, -21.6), (s * 4.0, -1.4, -23.0)],
              [(1.0, 0.8), (2.5, 1.3), (2.5, 1.45), (2.2, 1.45), (2.0, 1.4), (1.8, 1.4), (1.3, 1.2), (0.6, 0.8)], 7)
        spike(jaws, (s * 11.6, 4.4, 9.5), (s * 11.7, 9.4, 13.0), 1.5, 5, (0, 0.4, -0.8), flat=0.6)
    # teeth
    def jaw(z):
        for a, b in zip(T[:-1], T[1:]):
            if a[0] <= z <= b[0]:
                f = (z - a[0]) / (b[0] - a[0])
                return lerp(a[6][0], b[6][0], f), lerp(a[6][1], b[6][1], f)
    for z, ln in ((-22.6, 2.6), (-20.6, 3.2), (-17.6, 7.6), (-14.6, 3.2), (-12.2, 2.6), (-9.6, 5.2), (-7.0, 3.0), (-4.6, 2.4), (-2.2, 3.0), (0.2, 2.2)):
        x, y = jaw(z)
        for s in (-1, 1):
            r = 0.36 + 0.17 * ln
            b = P(s * (x - 0.1), y + 0.9, z)
            spike(teeth, b, b + V(s * 0.25, -ln - 0.6, 0.35 * ln * 0.6), r, 6, (0, 0, -0.10 * ln), 3)
    for z, x, y, ln in ((-18.8, 8.0, 1.2, 5.4), (-15.4, 8.6, 2.6, 2.4), (-12.6, 9.0, 3.0, 2.8), (-9.6, 9.3, 3.4, 3.6), (-6.4, 9.7, 3.6, 2.4), (-3.4, 10.0, 3.9, 2.8), (-0.4, 10.3, 4.2, 2.0)):
        for s in (-1, 1):
            r = 0.34 + 0.16 * ln
            spike(teeth, (s * x, y - 0.3, z), (s * (x + 0.45), y + ln, z + 0.3 * ln * 0.5), r, 6, (0, 0, -0.10 * ln), 3)
    # horns: a great ridged pair, a cheek pair, a nose horn, brow and crest spikes
    hc = {}
    for s in (-1, 1):
        def big_horn(ctrl, r0, n, segs):
            cs = spline(ctrl, n)
            rs = [r0 * (1 - i / n) ** 0.8 * (1.0 if i % 2 else 1 + 0.2 * (1 - i / n)) + 0.02 for i in range(n + 1)]
            rs[-1] = 0
            etube(horn, cs, rs, segs)
            return cs, rs
        hc[s] = big_horn([tuple(P(s * 7.4, 21.4, 8.6)), (s * 9.8, 25.4, 12.6), (s * 13.2, 27.6, 16.8), (s * 16.4, 28.6, 20.8), (s * 18.2, 30.8, 25.0)], 2.9, 14, 7)
        big_horn([tuple(P(s * 11.8, 14.6, 10.5)), (s * 14.8, 13.4, 15.6), (s * 17.0, 12.2, 19.4), (s * 18.2, 13.4, 23.2)], 1.7, 8, 6)
        for x, y, z, ln in ((11.4, 23.2, 1.2, 3.0), (13.2, 24.2, 5.0, 3.8), (8.0, 21.2, -3.4, 2.2)):
            b = P(s * x, y, z)
            spike(horn, b, b + V(s * 1.1, ln * 0.8, ln * 0.75), 0.75, 5, (0, -0.25, 0.1))
    b = P(0, 18.2, -17.2)
    spike(horn, b, b + V(0, 5.0, 2.6), 1.5, 6, (0, -0.4, 0.5), 4)
    for z, y, ln in ((-8.5, 17.0, 2.0), (-3.5, 18.6, 2.6), (2.5, 21.0, 3.2), (8.5, 22.2, 3.4), (13.5, 20.6, 2.8)):
        b = P(0, y, z)
        spike(bone, b, b + V(0, ln * 0.8, ln * 0.9), 0.9, 4, (0, -0.3, 0.2), flat=0.6)
    cover(moss, [bone, jaws], 0.38, 0.6, 0.9, patches(0.22, 11, 0.12, 13), cell=2.4)
    for s, i, ln in ((1, 5, 9), (1, 8, 12), (-1, 6, 13), (-1, 9, 8)):      # vines from the horns, the cheeks and one nostril
        vine(vines, V(hc[s][0][i]) - V(0, hc[s][1][i] * 0.7, 0), ln, 0.7, 0.18, 7, 1.35)
    for s, x, y, z, ln in ((1, 13.0, 17.0, 8.4, 9), (-1, 13.2, 19.0, 7.4, 11), (-1, 8.6, 14.0, -11.5, 4)):
        vine(vines, P(s * x, y, z) if z < 12 else (s * x, y, z), ln, 0.5, 0.17, 6, 1.2)


@item("TikiHead", "beach", 2200, (10, 18, 10))
def tiki_head(m):
    st = m.part("Stone", STONE, "Slate", collide=True, fidelity="Default")
    dk = m.part("StoneDark", STONE_D, "Slate")
    lt = m.part("StoneLight", STONE_L, "Slate")
    eyes = m.part("GlowEyes", G_AMBER, "Neon")
    moss = m.part("Moss", MOSS, "Grass")
    vines = m.part("Vines", VINE, "SmoothPlastic")
    j = 0.09
    # skull core: dark, so everything that is set back reads as a carved hollow
    block(dk, (0, 7.6, 0.6), (7.0, 13.4, 6.6), ch=0.6, jit=0.1, top=0.9)
    # jaw, cheeks, brow, nose: big carved masses in front of the core
    block(st, (0, 1.4, 0.3), (8.6, 4.4, 8.2), ch=0.7, jit=0.2, top=0.93)                       # chin and neck
    for s in (-1, 1):
        block(st, (s * 3.35, 5.0, 0.3), (1.9, 3.4, 7.8), euler(0, 0, s * -3), 0.45, j)        # mouth corners
        block(st, (s * 2.75, 8.2, -0.2), (3.3, 2.9, 7.6), euler(s * 8, 0, s * -6), 0.6, j, 0.86)   # cheeks
        block(st, (s * 3.3, 11.0, 1.0), (1.7, 3.4, 6.6), None, 0.4, j)                         # temples
        block(st, (s * 2.05, 12.35, -0.55), (4.7, 1.7, 8.0), euler(s * 6, 0, s * 15), 0.45, j, 0.9)   # frowning brow
        # eyes: slanted half moons in deep sockets
        a = [(-1.35, 0.15), (-0.9, -0.75), (0.1, -1.05), (1.05, -0.6), (1.4, 0.55), (0.0, 0.4)]
        prism(eyes, [(s * (2.1 + x), 10.55 + y + x * 0.12, -3.15) for x, y in a], (0, 0, 0.8))
        # fin-shaped ears: carved webbed fans
        for a0, ln in ((52, 2.3), (14, 2.45), (-26, 2.0)):
            q = math.radians(a0)
            b = V(s * 3.3, 9.3, 1.0)
            tip = b + V(s * math.cos(q) * ln, math.sin(q) * ln * 1.25, 0.2)
            etube(lt, [b, b.lerp(tip, 0.55), tip], [(0.34, 0.5), (0.3, 0.4), (0.12, 0.16)], 4)
        fan = [(3.4, 7.3), (4.9, 7.5), (5.35, 8.5), (5.9, 9.0), (5.75, 10.1), (5.75, 11.3), (5.0, 11.6), (4.3, 12.6), (3.4, 12.2)]
        prism(st, [(s * (x - 0.3), y, 1.1) for x, y in fan], (0, 0, 0.85))
    block(st, (0, 9.2, -3.2), (1.7, 5.2, 2.4), euler(0, -7, 0), 0.35, 0.05, 0.62, 0.7)        # nose
    block(st, (0, 7.25, -3.75), (3.0, 1.3, 1.9), None, 0.4, 0.06, 0.7)                        # nostrils
    # grin: two rows of square teeth with fangs
    block(st, (0, 6.95, -3.0), (6.4, 0.75, 2.6), None, 0.25, 0.05)
    for k in range(5):
        x = (k - 2) * 1.06
        up = 1.5 if k in (0, 4) else 1.0
        block(lt, (x, 6.65 - up / 2, -3.35), (0.95, up, 0.9), None, 0.12, 0.03, 1.0 if k in (0, 4) else 1.0)
    for k in range(4):
        block(lt, ((k - 1.5) * 1.12, 4.1, -3.35), (0.98, 0.95, 0.9), None, 0.12, 0.03)
    # the back is finished too: a slab with the coil sign
    block(st, (0, 8.6, 3.3), (5.4, 9.2, 1.5), None, 0.45, j, 0.92)
    strokes(lt, 0, 9.2, 4.12, 1.9, GLYPHS[4], -0.3, 0.2)
    # headband with carved shells, and a crown of stone fins like a breaking wave
    block(st, (0, 13.95, 0.2), (8.2, 1.5, 7.6), None, 0.35, 0.1, 0.96)
    for x in (-2.7, 0, 2.7):
        q = [(math.cos(a) * 0.95 * (1 if k % 2 else 0.86), math.sin(a) * 0.95 * (1 if k % 2 else 0.86)) for k, a in enumerate([math.radians(8 + 164 * i / 6) for i in range(7)])]
        prism(lt, [(x - 0.3, 13.45, -3.95)] + [(x + u, 13.6 + v, -3.95) for u, v in q] + [(x + 0.3, 13.45, -3.95)], (0, 0, 0.6))
    for k, (x, h, w, r) in enumerate(((-3.3, 2.2, 1.7, 22), (-1.75, 3.1, 1.8, 10), (0, 3.9, 2.1, 0), (1.75, 3.1, 1.8, -10), (3.3, 1.5, 1.6, -22))):
        rot = euler(0, 0, r)
        shape = [(-w * 0.42, 0), (-w * 0.55, h * 0.5), (-w * 0.12, h), (w * 0.12, h), (w * 0.55, h * 0.5), (w * 0.42, 0)]
        if k == 4:  # broken off
            shape = [(-w * 0.42, 0), (-w * 0.55, h * 0.8), (-w * 0.1, h * 0.55), (w * 0.25, h), (w * 0.5, h * 0.6), (w * 0.42, 0)]
        prism(st, [V(x, 14.4, -2.6) + rot @ V(u, v, 0) for u, v in shape], (0, -0.0, 1.5))
        if k != 4:
            prism(lt, [V(x, 14.4, -2.8) + rot @ V(u * 0.42, 0.45 + v * 0.7, 0) for u, v in shape], (0, 0, 0.4))
    for k in range(6):
        a = TAU * k / 6 + 0.3
        rock(dk, (math.cos(a) * 4.3, 0.2, math.sin(a) * 4.1), (R.uniform(1.8, 2.8), R.uniform(1.6, 2.4), R.uniform(1.8, 2.6)), 12)
    cover(moss, [st, lt], 0.3, 0.6, 1.0, patches(0.33, 5, -0.05, 1.5), cell=2.2)
    vine(vines, (-4.1, 14.2, -3.2), 7.5, 0.4, 0.14, 7, 1.0)
    vine(vines, (4.25, 14.6, -3.0), 5.0, 0.3, 0.14, 5, 0.95)
    vine(vines, (3.9, 14.0, 2.0), 8, 0.5, 0.12, 5, 0.8)


def strokes(part, x, y, z, s, lines, dz, w=0.17):
    """Glowing carved lines ((x, y), (x, y)) on a face looking to -Z (dz > 0) or +Z (dz < 0)."""
    for (a, b), (c, d) in lines:
        p, q = V(a, b, 0) * s, V(c, d, 0) * s
        t = (q - p).normalized()
        n = V(-t.y, t.x, 0) * w * s
        p, q = p - t * w * 0.6 * s, q + t * w * 0.6 * s
        prism(part, [V(x, y, z) + v for v in (p - n, q - n, q + n, p + n)], (0, 0, dz), back=False)


# sea-dragon signs: wave, fang, eye, claw, coil, trident
GLYPHS = [[((-1, -0.5), (-0.35, 0.5)), ((-0.35, 0.5), (0.35, -0.5)), ((0.35, -0.5), (1, 0.5))],
          [((-0.9, 0.9), (0, -1)), ((0, -1), (0.9, 0.9)), ((-0.45, 0.9), (0.45, 0.9))],
          [((-1, 0), (0, 0.75)), ((0, 0.75), (1, 0)), ((1, 0), (0, -0.75)), ((0, -0.75), (-1, 0))],
          [((-0.8, 1), (-0.8, -0.4)), ((0, 1), (0, -0.9)), ((0.8, 1), (0.8, -0.4))],
          [((0.9, 0.9), (-0.8, 0.9)), ((-0.8, 0.9), (-0.8, -0.8)), ((-0.8, -0.8), (0.7, -0.8)), ((0.7, -0.8), (0.7, 0.15))],
          [((-0.9, 0.9), (-0.9, 0)), ((0.9, 0.9), (0.9, 0)), ((-0.9, 0), (0.9, 0)), ((0, 0.9), (0, -1))]]


def glyph(part, x, y, z, s, kind, dz=0.22):
    strokes(part, x, y, z, s, GLYPHS[kind % 6], dz)


@item("RuinGate", "beach", 2200, (24, 24, 7))
def ruin_gate(m):
    st = m.part("Stone", STONE, "Slate", collide=True, fidelity="Default")
    dk = m.part("StoneDark", STONE_D, "Slate")
    lt = m.part("StoneLight", STONE_L, "Slate")
    runes = m.part("GlowRunes", G_AMBER, "Neon")
    moss = m.part("Moss", MOSS, "Grass")
    vines = m.part("Vines", VINE, "SmoothPlastic")
    for s in (-1, 1):
        block(dk, (s * 8.62, 0.0, 0), (6.0, 2.4, 6.1), None, 0.35, 0.05)                         # foot
        y = 1.2
        for k, (h, w) in enumerate(((3.9, 5.6), (3.5, 5.3), (3.5, 5.5))):                        # three great blocks
            block(st, (s * (5.72 + w / 2), y + h / 2, R.uniform(-0.12, 0.12)), (w, h - 0.08, 5.7), euler(R.uniform(-1.5, 1.5)), 0.3, 0.07)
            glyph(runes, s * (5.72 + w / 2), y + h / 2, -3.02, 1.05, k + (3 if s > 0 else 0), 0.35)
            glyph(runes, s * (5.72 + w / 2), y + h / 2, 3.02, 1.05, k + (0 if s > 0 else 3), -0.35)
            y += h
        # dragon horns sweeping up from the shoulders of the gate
        etube(lt, spline([(s * 8.7, 15.2, 0), (s * 10.9, 16.6, 0), (s * 11.1, 20.0, 0), (s * 9.5, 23.6, 0)], 6), [1.9, 1.9, 1.65, 1.3, 0.95, 0.55, 0], 6)
    # lintel in three pieces, stepped cap above
    block(st, (0, 13.75, 0), (9.4, 3.3, 5.9), None, 0.3, 0.06)
    for s in (-1, 1):
        block(st, (s * 8.1, 13.7, 0), (6.8, 3.2, 6.0), euler(0, 0, s * -1.2), 0.3, 0.08)
    block(dk, (0, 15.9, 0), (18.0, 1.3, 6.4), None, 0.3, 0.06)
    for s in (-1, 1):
        block(st, (s * 5.6, 17.5, 0), (4.6, 2.4, 5.0), euler(0, 0, s * -2), 0.35, 0.1, 0.86)
    # the keystone: a dragon mask that looks out both ways
    block(st, (0, 18.6, 0), (6.6, 5.0, 5.0), None, 0.6, 0.06, 0.78)
    for f in (-1, 1):
        block(lt, (0, 16.9, f * 2.6), (3.6, 1.9, 1.5), None, 0.4, 0.04, 0.8)                      # snout
        for s in (-1, 1):
            block(lt, (s * 1.75, 19.9, f * 2.45), (3.2, 0.95, 1.2), euler(0, 0, s * 20), 0, 0.08)   # brows
            prism(runes, [(s * 0.75, 18.35, f * 2.35), (s * 2.6, 18.55, f * 2.35), (s * 2.7, 19.4, f * 2.35), (s * 1.5, 19.0, f * 2.35)], (0, 0, f * 0.45))
            spike(lt, (s * 1.45, 16.3, f * 3.1), (s * 1.5, 14.7, f * 3.25), 0.42, 4, rings=2)          # fangs
            block(dk, (s * 0.7, 17.35, f * 3.3), (0.6, 0.45, 0.3), None, 0, 0.02)
    for x, h in ((-1.7, 2.0), (0, 2.9), (1.7, 2.0)):
        spike(lt, (x, 20.6, 0), (x * 1.35, 20.9 + h, 0), 0.95, 5, flat=0.7)
    for f in (-1, 1):  # a wave band over the opening
        w = [(-3.6 + 0.9 * i, 0.45 if i % 2 else -0.45) for i in range(9)]
        prism(runes, [(x, 13.65 + y + 0.17, f * 3.2) for x, y in w] + [(x, 13.65 + y - 0.17, f * 3.2) for x, y in w[::-1]], (0, 0, f * -0.3), back=False)
    cover(moss, [st, dk], 0.32, 0.7, 0.9, patches(0.3, 8, 0.0, 2.0), occl=[lt], cell=3.4)
    for x, y, z, ln in ((-6.2, 15.0, -3.2, 5), (-10.9, 15.2, -3.0, 9), (10.9, 15.4, -3.0, 6), (10.8, 15.0, 3.0, 8), (-6.2, 15.2, 3.2, 6)):
        vine(vines, (x, y, z * 0.95), ln, 0.2, 0.15, 6, 0.85)


@item("JungleFall", "beach", 4500, (64, 36, 18))
def jungle_fall(m):
    cliff = m.part("Cliff", BASALT, "Slate", collide=True, fidelity="Default")
    face = m.part("Carving", STONE, "Slate")
    eyes = m.part("GlowEyes", G_AMBER, "Neon")
    water = m.part("Water", (70, 196, 214), "SmoothPlastic", 0.18)
    foam = m.part("Foam", (238, 252, 250), "SmoothPlastic")
    moss = m.part("Moss", MOSS, "Grass")
    ferns = m.part("Ferns", FERN, "SmoothPlastic")
    BACK = 9.0

    def crag(x, w, y0, h, d, n=7, lean=0.0):
        """Upright slab of cliff with a flat back; d = how far it sticks out towards -Z."""
        pts = []
        for y, k in ((y0, 1.06), (y0 + h * R.uniform(0.45, 0.65), 1.0), (y0 + h, R.uniform(0.72, 0.86))):
            for i in range(n):
                a = TAU * (i + R.uniform(-0.25, 0.25)) / n
                px = x + math.cos(a) * w / 2 * k * R.uniform(0.86, 1.1)
                pz = BACK - d / 2 + math.sin(a) * d / 2 * k * R.uniform(0.86, 1.1) + lean * (y - y0) / h
                pts.append((px, y + (R.uniform(-0.6, 0.6) if y > y0 else 0), BACK if pz > BACK - d * 0.42 else pz))
        hull(cliff, pts)
    # stepped wall: tall in the middle, falling away to both sides
    for x, w, h, d in ((-28.5, 7.5, 9, 8.5), (-23.5, 8.5, 16, 10), (-17.5, 9.0, 23, 10.5), (-12.0, 8.0, 28.5, 11), (-5.5, 9.0, 33.5, 10.5), (1.0, 9.0, 35.2, 10.0),
                       (7.5, 9.0, 32.5, 11), (13.0, 8.0, 26.5, 10.5), (18.5, 9.0, 21, 11), (24.0, 8.0, 13.5, 9.5), (28.8, 7.0, 7.5, 8.0)):
        crag(x, w, -1.0, h + 1, d)
    for x, w, h, d in ((-26, 7, 5.5, 13), (-20.5, 7, 11, 13.5), (-14.5, 6, 15.5, 13.8), (15.0, 6.5, 13.5, 14), (21.0, 7.0, 8.0, 13.5), (26.5, 5.5, 4.0, 12)):
        crag(x, w, -1.0, h + 1, d, 6)
    # colossal stone dragon face in the cliff; the river comes out of its mouth
    j = 0.12
    block(face, (0, 27.6, 1.0), (15.5, 7.2, 8.0), None, 1.3, j, 0.74, 0.9)             # forehead
    block(face, (0, 22.6, -1.6), (6.2, 8.6, 6.5), euler(0, -10, 0), 0.9, j, 0.6, 0.7)     # nose bridge
    block(face, (0, 19.6, -3.4), (8.6, 3.2, 6.0), None, 0.8, j, 0.8)                     # nostrils
    for s in (-1, 1):
        block(face, (s * 4.7, 25.9, -2.6), (8.6, 2.2, 4.6), euler(s * -8, 0, s * 17), 0.6, j)     # brows
        block(face, (s * 6.9, 19.4, 0.6), (5.2, 5.6, 7.2), euler(0, 0, s * 5), 0.9, j, 0.85)      # cheeks
        block(face, (s * 6.4, 13.6, 0.4), (3.4, 8.2, 7.2), euler(0, 0, s * -4), 0.8, j)           # sides of the mouth
        prism(eyes, [(s * a, b, -2.2) for a, b in ((2.9, 22.7), (4.2, 21.9), (6.3, 22.2), (7.4, 23.8), (5.2, 23.9))], (0, 0, 1.4))
        spike(face, (s * 3.9, 18.4, -4.4), (s * 4.1, 13.6, -5.0), 1.0, 5, (0, 0, -0.5))            # fangs
        etube(face, [(s * 6.8, 29.0, 1.0), (s * 9.8, 31.4, 1.5), (s * 11.6, 34.6, 2.2), (s * 11.2, 37.0, 2.6)], [(1.6, 1.6), (1.35, 1.35), (0.8, 0.8), (0, 0)], 6)
        block(cliff, (s * 1.7, 20.1, -6.1), (1.5, 1.0, 0.7), None, 0.2, 0.05)                        # nostril holes
    block(face, (0, 9.6, 0.4), (13.0, 3.0, 8.4), None, 0.8, j)                           # lower lip
    # water: over the lip, down to the pool
    def sheet(cx, w, path, wob, seed):
        rows = []
        for i, (y, z) in enumerate(path):
            ring = []
            for k in range(5):
                u = k / 4 - 0.5
                ww = w * (1 + 0.05 * i)
                ring.append((cx + u * ww + nz(i, k, 0, 0.9, seed) * 0.5, y, z + (0.35 if k % 2 else -0.25) * wob + abs(u) * 0.9))
            rows.append(ring + [(cx + (0.5 - k / 1) * w * 0.96, y - 0.3, z + 1.5) for k in range(2)])
        lm.loft(water, rows)
    sheet(0, 8.6, [(12.3, 3.0), (12.2, -2.0), (11.6, -4.6), (9.6, -5.9), (6.0, -6.5), (2.6, -6.9), (0.4, -7.1)], 1.0, 2)
    for x, y0, w in ((-14.6, 15.7, 2.6), (14.9, 13.7, 2.3)):   # two thin side falls slide over their ledges
        sheet(x, w, [(y0, 0.5), (y0 - 0.15, -4.4), (y0 - 1.3, -5.7), (y0 * 0.5, -6.3), (0.4, -6.6)], 0.5, x)
        for dx in (-0.6, 0.5):
            etube(foam, [(x + dx, y0 + 0.1, -3.4), (x + dx, y0 - 0.9, -6.1), (x + dx, y0 * 0.5, -6.8), (x + dx, y0 * 0.2, -7.0)], [(0.1, 0.14), (0.2, 0.2), (0.2, 0.2), (0.05, 0.08)], 4, up=(0, 0, 1))
    ring = [(math.cos(TAU * k / 18) * 15.5 * (1 + 0.07 * math.sin(k * 2.1)), 0, -3.4 + math.sin(TAU * k / 18) * 5.4) for k in range(18)]
    lm.loft(water, [[(x, -0.6, z) for x, _, z in ring], [(x, 0.75, z) for x, _, z in ring]])
    for k in range(9):    # white streaks on the falls
        x = (k - 4) * 1.02 + R.uniform(-0.25, 0.25)
        a, b = R.uniform(0, 0.35), R.uniform(0.7, 1.0)
        ln = [(12.55, 0.5), (12.2, -3.2), (11.3, -5.35), (8.8, -6.5), (5.4, -7.0), (1.2, -7.6)]
        pts = [(x * (1 + 0.02 * i), y, z) for i, (y, z) in enumerate(spline(ln, 7)) if a <= i / 7 <= b]
        if len(pts) > 1:
            etube(foam, pts, [(0.22, 0.3)] * (len(pts) - 1) + [(0.05, 0.08)], 4, up=(0, 0, 1))
    for cx, cz, w in ((0, -7.2, 5.2), (-14.6, -6.0, 1.7), (14.9, -6.2, 1.5)):               # splash
        for k in range(int(4 + w)):
            rock(foam, (cx + R.uniform(-1, 1) * w, 0.8, cz + R.uniform(-1.0, 0.7)), (R.uniform(1.4, 2.6), R.uniform(1.0, 2.2), R.uniform(1.2, 1.8)), 9, 0.1)
    for k in range(15):     # rim of the pool
        a = math.pi + math.pi * (k + 0.5) / 15
        rock(cliff, (math.cos(a) * 16.6, 0.3, -3.2 + math.sin(a) * 5.0), (R.uniform(2.0, 3.8), R.uniform(1.8, 3.0), R.uniform(1.8, 2.4)), 10)
    cover(moss, [cliff, face], 0.45, 0.62, 1.8, patches(0.13, 4, -0.1, 3.0), cell=3.6)
    for x, y, z, ln in ((-24, 14.5, -0.8, 8), (-18, 21.5, -1.6, 10), (-11.4, 26, -2.2, 10), (-9.2, 30.5, -1.2, 9), (9.4, 30.0, -1.2, 10), (12.6, 25, -2.0, 9), (18.6, 19.5, -2.2, 8), (24.4, 12, -0.6, 6)):
        vine(ferns, (x, y, z), ln, 0.8, 0.2, 5, 1.6)
    for x, y, z in ((-26, 5.6, -2.5), (-20.6, 11.6, -2.4), (-5.6, 34.2, 3), (6.4, 33, 3), (16.4, 14.2, -3.2), (22, 8.6, -2.6)):
        for k in range(4):
            frond(ferns, (x, y, z), -90 + (k - 1.5) * 56 + R.uniform(-9, 9), R.uniform(3.6, 5.0), 62, 38, 5, 1.5, 0.12, 4, tri=True)


@item("TreeFern", "beach", 2200, (14, 24, 14))
def tree_fern(m):
    trunk = m.part("Trunk", BARK, "Wood", collide=True, fidelity="Hull")
    fr = m.part("Fronds", FERN, "SmoothPlastic")
    young = m.part("FrondsYoung", FERN_L, "SmoothPlastic")
    dead = m.part("DeadFronds", DEAD, "SmoothPlastic")
    path = spline([(1.6, -1.0, 0.6), (1.3, 2.5, 0.4), (0.2, 8, 0), (-0.5, 13.5, -0.2), (0, 19.0, 0)], 11)
    rs = [1.8, 1.15] + [0.8 * (1.16 if i % 2 else 0.86) for i in range(2, 11)] + [0.65]
    etube(trunk, path, rs, 7)
    for i in range(14):      # old leaf scars
        t = 0.22 + 0.72 * i / 14
        p = V(path[int(t * 11)]).lerp(V(path[min(int(t * 11) + 1, 11)]), t * 11 % 1)
        a = i * 2.4
        d = V(math.cos(a), 0, math.sin(a))
        spike(trunk, p + d * 0.45 - V(0, 0.2, 0), p + d * 1.35 + V(0, 0.75, 0), 0.4, 3, rings=1)
    for k in range(4):       # roots
        a = TAU * k / 4 + 0.5
        spike(trunk, (1.5 + math.cos(a) * 0.9, 1.6, 0.6 + math.sin(a) * 0.9), (1.5 + math.cos(a) * 3.2, -0.9, 0.6 + math.sin(a) * 3.2), 0.75, 5, (0, 0.5, 0), 2)
    top = (0, 18.8, 0)
    for k in range(9):
        frond(fr, top, k * 40 + R.uniform(-7, 7), R.uniform(9.4, 10.1), 77, 76, 9, 3.4, 0.2, 7, 0.14)
    for k in range(5):
        frond(young, top, k * 72 + 20 + R.uniform(-9, 9), 8.4, 92, 30, 8, 2.6, 0.17, 5, 0.18, tri=True)
    for k in range(3):
        fiddlehead(young, (math.cos(k * 2.1 + 1) * 0.5, 18.9, math.sin(k * 2.1 + 1) * 0.5), 3.4 + 0.5 * k, 0.75, k * 120 + 60, 0.26, 3)
    for k in range(5):       # skirt of dead fronds
        frond(dead, (0, 18.3, 0), k * 72 + 18 + R.uniform(-10, 10), 6.6, 8, 88, 5, 1.5, 0.14, 4, 0.3, tri=True)


@item("FernBush", "beach", 900, (9, 6, 9))
def fern_bush(m):
    fr = m.part("Fronds", FERN, "SmoothPlastic")
    young = m.part("FrondsYoung", FERN_L, "SmoothPlastic")
    base = m.part("Base", BARK, "Grass")
    rock(base, (0, 0.05, 0), (2.4, 1.4, 2.4), 10)
    for k in range(8):
        frond(fr, (0, 0.5, 0), k * 45 + R.uniform(-7, 7), R.uniform(5.8, 6.4), 86, 62, 8, 1.9, 0.13, 5, 0.14, tri=True)
    for k in range(4):
        frond(young, (0, 0.6, 0), k * 90 + 25, 5.0, 92, 4, 6, 1.3, 0.12, 3, 0.2, tri=True)
    for k in range(2):
        a = k * 2.9 + 0.4
        fiddlehead(young, (math.cos(a) * 0.4, 0.5, math.sin(a) * 0.4), 3.9 + 0.6 * k, 0.6, k * 120 + 40, 0.2, 3)


def gem(part, base, d, ln, r, segs=6, taper=0.82, tip=0.3, twist=None):
    """Crystal: a prism that leans along d, with an off-centre point."""
    base, d = V(base), V(d).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    ph = R.uniform(0, TAU) if twist is None else twist
    rk = [R.uniform(0.86, 1.14) for _ in range(segs)]

    def ring(t, k):
        return [part.vv(base + d * (ln * t + (R.uniform(-0.03, 0.03) * ln if 0 < t < 1 else 0)) + (u * math.cos(ph + TAU * i / segs) + w * math.sin(ph + TAU * i / segs)) * r * k * rk[i])
                for i in range(segs)]
    apex = part.vv(base + d * ln + (u * R.uniform(-0.3, 0.3) + w * R.uniform(-0.3, 0.3)) * r)
    skin(part, [ring(0, taper), ring(1 - tip, 1.0), [apex]])


@item("AmberCluster", "beach", 900, (8, 8, 8))
def amber_cluster(m):
    rk = m.part("Rock", BASALT, "Slate")
    amber = m.part("Amber", AMBER, "SmoothPlastic", 0.28)
    glow = m.part("GlowAmber", G_AMBER, "Neon")
    for k in range(7):
        a = TAU * k / 7
        rock(rk, (math.cos(a) * 2.5, 0.25, math.sin(a) * 2.5), (R.uniform(2.2, 3.2), R.uniform(1.8, 2.8), R.uniform(2.0, 2.8)), 12)
    rock(rk, (0, 0.2, 0), (4, 2.6, 4), 12)
    for x, z, dx, dz, ln, r in ((0, 0, 0.10, -0.05, 8.0, 1.45), (-1.4, -0.7, -0.42, -0.2, 5.6, 1.05), (1.5, -0.5, 0.5, -0.28, 5.0, 1.0), (0.4, 1.4, 0.15, 0.5, 5.2, 1.0),
                                (-1.0, 1.1, -0.55, 0.45, 3.8, 0.75), (0.5, -1.7, 0.12, -0.75, 3.6, 0.8), (2.0, 1.0, 0.95, 0.35, 3.2, 0.6), (-2.1, -0.2, -1.1, 0.1, 3.0, 0.55)):
        d = V(dx, 1, dz)
        tw = R.uniform(0, TAU)
        gem(amber, (x, 0.2, z), d, ln, r, 6, 0.8, 0.28, tw)
        gem(glow, V(x, 0.3, z), d, ln * 0.72, r * 0.52, 5, 0.9, 0.4, tw)


@item("StoneTorch", "beach", 900, (3, 9, 3))
def stone_torch(m):
    st = m.part("Stone", STONE, "Slate", collide=True, fidelity="Box")
    lt = m.part("StoneLight", STONE_L, "Slate")
    fl = m.part("GlowFlame", G_FLAME, "Neon")
    core = m.part("GlowFlameCore", (255, 176, 24), "Neon")
    moss = m.part("Moss", MOSS, "Grass")
    block(st, (0, 0.1, 0), (2.7, 1.9, 2.7), euler(8), 0.3, 0.08, 0.86)
    etube(st, [(0, 0.9, 0), (0.05, 2.4, 0), (0, 3.9, 0), (0, 5.0, 0)], [0.95, 0.72, 0.66, 0.8], 6)
    etube(lt, [(0, 2.9, 0), (0, 3.35, 0)], 0.92, 6)
    etube(st, [(0, 4.9, 0), (0, 5.5, 0), (0, 6.0, 0)], [0.7, 1.15, 1.2], 8)
    for k in range(4):       # dragon claws hold the fire bowl
        a = TAU * k / 4 + math.pi / 4
        d = V(math.cos(a), 0, math.sin(a))
        cs = spline([d * 0.7 + V(0, 4.3, 0), d * 1.42 + V(0, 5.0, 0), d * 1.55 + V(0, 6.0, 0), d * 1.05 + V(0, 6.95, 0)], 5)
        etube(lt, cs, [0.34, 0.36, 0.32, 0.26, 0.16, 0], 5)
    for k in range(5):
        a = TAU * k / 5
        d = V(math.cos(a), 0, math.sin(a))
        spike(fl, d * 0.5 + V(0, 5.8, 0), d * 0.45 + V(math.sin(a * 2) * 0.35, 7.6 + 0.5 * (k % 2), 0.2), 0.5, 5, d * 0.35, 3)
    spike(fl, (0, 5.8, 0), (0.15, 8.9, 0.1), 0.85, 6, (-0.35, 0, 0.1), 4)
    for s in (-1, 1):
        spike(core, (0.0, 5.9, s * 0.62), (0.05, 7.7, s * 0.52), 0.42, 5, (0, 0, s * 0.35), 3)
        spike(core, (s * 0.62, 5.9, 0.0), (s * 0.5, 7.3, 0.0), 0.36, 5, (s * 0.35, 0, 0), 3)
    cover(moss, [st], 0.16, 0.7, 0.5, lambda x, y, z: y < 2 and x + 0.5 * z < 0.6, cell=0.9)


@item("ExplorerCamp", "beach", 2200, (24, 11, 18))
def explorer_camp(m):
    canvas = m.part("Canvas", (236, 214, 164), "Fabric", collide=True, fidelity="Default")
    red = m.part("Red", (206, 62, 52), "Fabric")
    wood = m.part("Wood", WOOD, "Wood")
    woodd = m.part("WoodDark", WOOD_D, "Wood")
    brass = m.part("Brass", GOLD, "Metal")
    paper = m.part("Map", (255, 236, 188), "SmoothPlastic")
    glow = m.part("GlowLantern", G_AMBER, "Neon")
    # A-frame tent on the left, open to -Z, with a sagging ridge
    tx, zf, zb, hw, h = -5.4, -5.0, 8.0, 5.8, 8.6
    th = 0.28
    prof = [(-1.0, 0.0), (-0.62, 0.42), (-0.24, 0.8), (0, 1.0), (0.24, 0.8), (0.62, 0.42), (1.0, 0.0)]
    rows_o, rows_i = [], []
    for i in range(6):
        t = i / 5
        z = lerp(zf, zb, t)
        sag = 0.5 * math.sin(t * math.pi)
        k = 1.0 - 0.05 * (i % 2)
        rows_o.append([(tx + a * hw * k, b * (h - sag), z) for a, b in prof])
        rows_i.append([(tx + a * (hw * k - th), b * (h - sag - th * 1.6), z) for a, b in prof])
    for rows, flip in ((rows_o, False), (rows_i, True)):
        vs = [[canvas.vv(p) for p in r] for r in rows]
        for a, b in zip(vs[:-1], vs[1:]):
            for k in range(6):
                q = [a[k], a[k + 1], b[k + 1], b[k]]
                canvas.f(q[::-1] if flip else q)
    for i, sgn in ((0, 1), (5, -1)):
        a, b = [canvas.vv(p) for p in rows_o[i]], [canvas.vv(p) for p in rows_i[i]]
        for k in range(6):
            q = [a[k], b[k], b[k + 1], a[k + 1]]
            canvas.f(q if sgn > 0 else q[::-1])
    prism(canvas, [(tx - hw * 0.93, 0, zb - 0.6), (tx + hw * 0.93, 0, zb - 0.6), (tx, h * 0.93, zb - 0.6)], (0, 0, 0.3))
    for s in (-1, 1):          # flaps tied back
        prism(canvas, [(tx + s * hw * 0.98, 0.1, zf), (tx + s * hw * 0.60, 0.15, zf - 1.7), (tx + s * hw * 0.38, 3.4, zf - 1.2), (tx + s * 0.35, h * 0.93, zf - 0.05)], (s * 0.1, 0, 0.3))
    for t0, t1 in ((0.12, 0.27), (0.73, 0.88)):      # red stripes over the roof
        rr = []
        for t in (t0, t1):
            z = lerp(zf, zb, t)
            sg = 0.5 * math.sin(t * math.pi)
            rr.append([V(tx + a * hw * 1.02, b * (h - sg) + 0.12, z) for a, b in prof])
        for k in range(6):
            red.dquad(rr[0][k], rr[0][k + 1], rr[1][k + 1], rr[1][k])
    for z in (zf - 0.3, zb + 0.1):      # crossed poles
        for s in (-1, 1):
            etube(wood, [(tx + s * hw * 1.02, -0.6, z), (tx - s * 0.7, h + 1.0, z)], 0.2, 5)
    etube(wood, [(tx, h - 0.1, zf - 0.9), (tx, h - 0.1, zb + 0.9)], 0.2, 5)
    etube(wood, [(tx, h, zf - 0.3), (tx + 0.1, h + 2.6, zf - 0.3)], 0.1, 4)
    prism(red, [(tx + 0.1, h + 2.55, zf - 0.35), (tx + 3.2, h + 2.0, zf - 0.5), (tx + 0.1, h + 1.2, zf - 0.35)], (0, 0, 0.12))
    # bedroll
    etube(red, [(tx - 1.6, 0.55, -1.6), (tx - 1.6, 0.55, 3.6)], [(0.5, 1.5), (0.5, 1.5)], 8)
    etube(paper, [(tx - 1.6, 1.0, 2.2), (tx - 1.6, 1.0, 3.5)], [(0.4, 1.2), (0.4, 1.2)], 7)
    # map table
    cx, cz = 5.4, -4.6
    block(wood, (cx, 3.0, cz), (6.2, 0.35, 4.0), euler(6), 0.08, 0.03)
    for sx in (-1, 1):
        for sz in (-1, 1):
            etube(woodd, [(cx + sx * 2.3, 2.9, cz + sz * 1.3), (cx + sx * 2.8, -0.5, cz + sz * 1.7)], 0.2, 4)
    prism(paper, [V(cx, 3.2, cz) + euler(-5) @ V(a, 0, b) for a, b in ((-2.5, -1.5), (2.3, -1.6), (2.5, 1.4), (-2.3, 1.5))], (0, 0.1, 0))
    etube(paper, [(cx - 2.6, 3.42, cz - 1.7), (cx - 2.4, 3.42, cz + 1.6)], 0.26, 6)
    for a, b, c, d in ((-1.6, -0.6, -0.7, 0.3), (-0.4, 0.45, 0.3, -0.1), (0.6, -0.3, 1.3, -0.7)):       # dotted route and its cross
        prism(red, [V(cx, 3.31, cz) + V(a, 0, b), V(cx, 3.31, cz) + V(c, 0, d), V(cx, 3.31, cz) + V(c, 0, d + 0.16), V(cx, 3.31, cz) + V(a, 0, b + 0.16)], (0, 0.03, 0))
    for s in (-1, 1):
        prism(red, [V(cx + 1.7, 3.31, cz - 0.85) + V(q * 0.42 + p * 0.1, 0, s * q * 0.42 - s * p * 0.1) for q, p in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, 0.03, 0))
    etube(brass, [(cx + 1.2, 3.3, cz + 0.8), (cx + 1.2, 3.55, cz + 0.8)], 0.5, 10)
    etube(brass, spline([(cx - 1.4, 3.45, cz + 1.0), (cx - 0.2, 3.45, cz + 1.25)], 1), [0.12, 0.26], 6)
    # crates and barrel
    def crate(c, s, yaw):
        rot = euler(yaw)
        block(wood, c, (s, s, s), rot, 0.0, 0.0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                block(woodd, V(c) + rot @ V(sx * s * 0.44, 0, sz * s * 0.44), (s * 0.17, s * 1.05, s * 0.17), rot, 0, 0)
        for sy in (-1, 1):
            for sz in (-1, 1):
                block(woodd, V(c) + rot @ V(0, sy * s * 0.45, sz * s * 0.47), (s * 0.95, s * 0.16, s * 0.12), rot, 0, 0)
                block(woodd, V(c) + rot @ V(sz * s * 0.47, sy * s * 0.45, 0), (s * 0.12, s * 0.16, s * 0.95), rot, 0, 0)
    crate((6.8, 1.5, 4.6), 3.2, 12)
    crate((10.0, 1.15, 3.2), 2.5, -20)
    crate((7.0, 4.2, 4.7), 2.3, 32)
    etube(wood, [(3.4, 0, 5.4), (3.4, 0.9, 5.4), (3.4, 1.8, 5.4), (3.4, 2.9, 5.4)], [0.95, 1.2, 1.2, 0.95], 9)
    for y in (0.75, 2.1):
        etube(brass, [(3.4, y - 0.13, 5.4), (3.4, y + 0.13, 5.4)], 1.24, 9)
    # lanterns: one on a bent pole, one on the table
    etube(woodd, spline([(10.6, -0.8, -2.4), (10.7, 4.0, -2.4), (10.4, 7.4, -2.6), (8.7, 8.0, -3.0)], 6), [0.26, 0.24, 0.22, 0.2, 0.18, 0.16, 0.12], 5)
    for x, y, z, k in ((8.8, 5.9, -3.0, 1.0), (cx - 1.9, 3.35, cz + 0.55, 0.7)):
        etube(glow, [(x, y + 0.2 * k, z), (x, y + 0.75 * k, z), (x, y + 1.3 * k, z)], [0.42 * k, 0.56 * k, 0.42 * k], 6)
        etube(brass, [(x, y - 0.05 * k, z), (x, y + 0.2 * k, z)], 0.6 * k, 6)
        etube(brass, [(x, y + 1.3 * k, z), (x, y + 1.5 * k, z), (x, y + 1.95 * k, z)], [0.62 * k, 0.55 * k, 0.1 * k], 6)
    # dragon tooth find on the crate
    spike(paper, (7.0, 5.3, 4.7), (7.4, 8.0, 4.4), 0.65, 6, (-0.35, 0, 0))
    # log seats round a ring of fire stones
    for x, z, yaw in ((3.0, 0.6, 20), (8.6, 0.0, -35)):
        d = euler(yaw) @ V(1.5, 0, 0)
        etube(wood, [V(x, 0.55, z) - d, V(x, 0.55, z) + d], 0.62, 7)
    # cooking tripod with a pot
    for k in range(3):
        a = TAU * k / 3 + 0.5
        etube(woodd, [(11.0 + math.cos(a) * 1.3, -0.5, 7.4 + math.sin(a) * 1.3), (11.0 - math.cos(a) * 0.15, 3.9, 7.4 - math.sin(a) * 0.15)], 0.13, 4)
    etube(brass, [(11.0, 0.9, 7.4), (11.0, 1.2, 7.4), (11.0, 2.1, 7.4), (11.0, 2.3, 7.4)], [0.45, 0.85, 0.85, 0.7], 8)


# =================================================================================================
# Fossil Lagoon
# =================================================================================================
@item("AmmoniteFossil", "fossil", 2200, (14, 14, 5))
def ammonite_fossil(m):
    slab = m.part("Slab", SANDSTONE, "Sandstone", collide=True, fidelity="Hull")
    dk = m.part("SlabDark", SANDSTONE_D, "Sandstone")
    shell = m.part("Shell", (222, 112, 44), "SmoothPlastic")
    inner = m.part("ShellInner", (38, 142, 128), "SmoothPlastic")
    ribs = m.part("Ribs", (255, 186, 98), "SmoothPlastic")
    moss = m.part("Moss", MOSS, "Grass")
    tilt = euler(0, 3.5, 0)

    def P(x, y, z):     # the slab leans back a little
        return tilt @ V(x, y, z)
    edge = [(-6.6, -1), (-6.9, 3.2), (-6.2, 7.6), (-6.5, 10.2), (-4.2, 12.6), (-1.0, 13.2), (1.6, 14.0), (4.8, 12.2), (6.4, 9.0), (6.0, 5.2), (6.9, 2.0), (6.6, -1)]
    fr = [P(x * 0.93, y * 0.96, -0.6) for x, y in edge]
    md = [P(x, y, 0.4 + R.uniform(-0.2, 0.2)) for x, y in edge]
    bk = [P(x * 0.9, y * 0.94, 1.15) for x, y in edge]
    skin(slab, [[slab.vv(p) for p in r] for r in (fr, md, bk)])
    # broken layers: a darker bed shows round the shell
    hole = [(-5.9, 2.2), (-6.1, 6.0), (-5.3, 9.4), (-3.4, 11.7), (-0.6, 12.4), (1.9, 13.0), (4.6, 11.3), (5.7, 8.4), (5.2, 5.4), (5.9, 2.6), (3.6, 0.6), (-0.4, 1.0), (-3.6, 0.3)]
    prism(dk, [P(x, y, -0.85) for x, y in hole], (0, 0, 0.6), back=False)
    # the spiral: every ring grows by the same factor, and the big end opens low on the +X side
    c, b, turns, per = V(-0.55, 7.0, -1.35), 0.135, 2.7, 16
    n = int(turns * per)

    def at(i):
        th = i / per * TAU
        k = math.exp(b * (th - turns * TAU))
        a = math.radians(-52) - (turns * TAU - th)
        return k, a, V(math.cos(a), math.sin(a), 0)
    pts, rs = [], []
    for i in range(n + 1):
        k, a, d = at(i)
        pts.append(P(*(c + d * 5.0 * k + V(0, 0, -0.3 * (1 - k)))))
        rs.append((1.75 * k, 2.12 * k))
    split = int(1.3 * per)
    for part, i0, i1 in ((inner, 0, split), (shell, split, n)):
        etube(part, pts[i0:i1 + 1], rs[i0:i1 + 1], 7, up=(0, 0, 1), fixed=True)
    inner.ico(tuple(P(*(c + V(0, 0, -0.4)))), 0.5, 1)
    i = per * 0.62
    while i < n - 0.3:        # fine raised ribs that sweep forward over the back of the shell
        k, a, d = at(i)
        ce = c + d * 5.0 * k + V(0, 0, -0.3 * (1 - k))
        arc = []
        for q in range(6):
            f = math.radians(-70 + 155 * q / 5)
            t = V(-d.y, d.x, 0)
            arc.append(P(*(ce + (d * math.sin(f) * 2.07 + V(0, 0, -math.cos(f)) * 1.72) * k + t * 0.55 * k * math.sin(max(0, f)))))
        etube(ribs, arc, [w * k + 0.02 for w in (0.1, 0.17, 0.19, 0.19, 0.17, 0.08)], 3)
        i += 1.05 if i > per * 1.7 else 1.4
    k, a, d = at(n)
    ce, t = pts[-1], V(d.y, -d.x, 0)          # flared mouth of the shell
    ring = [ce + (tilt @ (d * math.cos(q) * 2.3 + V(0, 0, 1) * math.sin(q) * 1.95)) for q in [TAU * j / 10 for j in range(10)]]
    ribs.tube([tuple(p) for p in ring], 0.3, segs=5, loop=True, up=(0, 0, 1))
    tn = (pts[-1] - pts[-2]).normalized()
    prism(dk, [ce + (p - ce) * 0.9 + tn * 0.12 for p in ring], tn * 0.12)
    # small company: a trilobite
    tc = V(3.9, 10.0, -0.95)
    for i in range(6):
        w = [0.95, 0.9, 0.82, 0.7, 0.55, 0.35][i]
        block(ribs, P(*(tc + euler(0, 0, 24) @ V(0, 0.9 - i * 0.36, 0))), (w * 2, 0.32, 0.6), euler(0, 0, 24), 0, 0.03, 0.9, 0.5)
    for x, z, s in ((-5.8, -1.4, 2.2), (-3.0, -1.7, 1.7), (1.2, -1.7, 1.5), (3.4, -1.6, 1.4), (6.0, -1.0, 2.0), (-5.0, 1.4, 2.2), (4.6, 1.2, 2.4)):
        rock(slab if s > 1.8 else dk, (x, 0.15, z * 0.6 + 0.2), (s * 1.3, s, s * 0.9), 11)
    cover(moss, [slab], 0.25, 0.55, 0.8, lambda x, y, z: y > 9 and nz(x, 0, z, 0.35, 9) > -0.25, cell=1.8)


def limb(part, a, b, c, w, seg=3):
    """Paddle of a sea reptile: upper bone from a to b, then finger bones fanning out to c."""
    a, b, c = V(a), V(b), V(c)
    bone_shaft(part, a, b, 0.62, 1.55, 5)
    d = (c - b).normalized()
    side = d.cross(V(0, 1, 0)).normalized()
    ln = (c - b).length
    for k in range(4):
        u = (k - 1.5) / 1.5
        p0 = b + side * u * w * 0.35 + d * 0.5
        p1 = b + d * ln * (1 - 0.13 * u * u - 0.05 * k) + side * u * w + V(0, -0.25, 0)
        pts = [p0.lerp(p1, t) for t in (0, 0.3, 0.36, 0.62, 0.68, 1.0)]
        r = 0.42
        etube(part, pts, [r, r * 0.95, r * 0.55, r * 0.85, r * 0.5, 0.12], 4)


@item("SeaDinoSkeleton", "fossil", 4500, (40, 14, 18))
def sea_dino(m):
    bone = m.part("Bone", BONE, "Limestone", collide=True, fidelity="Default")
    dark = m.part("BoneDark", BONE_D, "Limestone")
    teeth = m.part("Teeth", TOOTH, "SmoothPlastic")
    sand = m.part("Sand", (196, 160, 104), "Sand")
    fern = m.part("Ferns", FERN, "SmoothPlastic")
    amber = m.part("GlowAmber", G_AMBER, "Neon")
    path = spline([(-15.4, 9.0, -3.2), (-14.2, 11.4, -2.6), (-11.0, 12.9, -1.6), (-6.8, 11.4, -0.6), (-3.2, 8.6, 0), (0.5, 7.2, 0.2), (5.0, 7.4, 0.2), (9.4, 6.2, 0.2),
                   (13.2, 3.6, 0.8), (16.6, 1.4, 2.0), (19.8, -0.6, 4.0)], 120)
    # step along the curve so the vertebrae stay evenly spaced
    d = [0.0]
    for a, b in zip(path[:-1], path[1:]):
        d.append(d[-1] + (V(b) - V(a)).length)

    def at(s):
        s = max(0, min(s, d[-1] - 1e-3))
        i = max(k for k in range(len(d)) if d[k] <= s)
        i = min(i, len(d) - 2)
        f = (s - d[i]) / (d[i + 1] - d[i])
        return V(path[i]).lerp(V(path[i + 1]), f), (V(path[min(i + 2, 120)]) - V(path[max(i - 1, 0)])).normalized()
    n = 25
    etube(dark, [at(d[-1] * i / 18)[0] for i in range(19)], [0.3 + 0.32 * math.sin(math.pi * min(1, i / 18 * 1.15 + 0.06)) for i in range(19)], 5)
    for i in range(n):
        t = (i + 0.5) / n
        c, tan = at(t * d[-1])
        s = 0.62 + 0.62 * math.exp(-((t - 0.52) / 0.22) ** 2)
        if t > 0.8:
            s *= lerp(1, 0.55, (t - 0.8) / 0.2)
        L = 0.56
        etube(bone, [c - tan * L, c, c + tan * L], [(0.95 * s, 1.0 * s), (0.72 * s, 0.76 * s), (0.95 * s, 1.0 * s)], 6)
        upv = (V(0, 1, 0) - tan * tan.y).normalized()
        h = 1.5 * s * (1.35 if 0.38 < t < 0.68 else 1.0)
        etube(bone, [c + upv * 0.5 * s, c + upv * (0.6 * s + h) + tan * 0.45], [(0.55 * s, 0.22), (0.3 * s, 0.12)], 4, up=tan)
        if t < 0.36 or t > 0.72:
            sd = tan.cross(upv).normalized()
            for q in (-1, 1):
                spike(bone, c + sd * q * 0.5 * s, c + sd * q * 1.75 * s - upv * 0.45 * s + tan * 0.3, 0.32 * s, 4, rings=1)
    # rib basket, open below, its tips in the sand
    for i, (x, w) in enumerate(((-1.6, 3.4), (0.4, 4.6), (2.4, 5.2), (4.4, 5.3), (6.4, 4.9), (8.3, 4.0))):
        p = min((V(q) for q in path), key=lambda q: abs(q.x - x) + (0 if q.x > -4 else 99))
        for s in (-1, 1):
            broken = (i, s) == (4, -1)
            pts = spline([(p.x, p.y, p.z + s * 0.5), (p.x + 0.2, p.y + 0.35, p.z + s * w * 0.5), (p.x + 0.5, p.y * 0.72, p.z + s * w * 0.95), (p.x + 0.8, p.y * 0.34, p.z + s * w),
                          (p.x + 1.0, -0.6, p.z + s * w * 0.72)], 7)
            rs = [(0.34, 0.34), (0.46, 0.4), (0.52, 0.42), (0.52, 0.42), (0.5, 0.4), (0.46, 0.36), (0.38, 0.3), (0.26, 0.22)]
            k = 4 if broken else 8
            etube(bone, pts[:k], [(a * 1.12, b) for a, b in rs[:k]], 5, up=(1, 0, 0), fixed=True)
    # paddles, lying as if it were still swimming
    limb(bone, (0.8, 5.4, -2.6), (-1.6, 1.6, -5.4), (-6.6, 0.6, -8.8), 1.9)
    limb(bone, (0.8, 5.4, 3.0), (-1.0, 1.6, 5.8), (-4.8, 0.6, 9.0), 1.8)
    limb(bone, (9.2, 4.2, -2.0), (10.6, 1.4, -4.6), (14.4, 0.5, -8.0), 1.6)
    limb(bone, (9.2, 4.2, 2.2), (10.8, 1.4, 4.8), (14.0, 0.5, 8.4), 1.6)
    # the head: long jaws full of needles, looking out over the water
    hc, rot = V(-15.6, 9.2, -3.3), euler(-24, 0, 14)

    def H(x, y, z):     # head space: -x = forwards
        return hc + rot @ (V(x, y, z) * 1.12)
    T = [(1.0, 0.45, 0.5, -0.35), (0.2, 1.25, 1.15, -0.5), (-1.3, 1.35, 1.35, -0.5), (-2.6, 0.95, 0.75, -0.45), (-4.0, 0.62, 0.42, -0.42), (-5.4, 0.42, 0.2, -0.4)]
    rings = []
    for x, w, top, bot in T:
        rings.append([bone.vv(H(x, y, z)) for y, z in ((top, 0), (top * 0.8, w * 0.62), (bot * 0.2, w), (bot, w * 0.8), (bot, -w * 0.8), (bot * 0.2, -w), (top * 0.8, -w * 0.62))])
    skin(bone, rings)
    etube(bone, [H(0.8, -0.5, 1.0), H(-0.6, -1.5, 1.0), H(-3.0, -2.0, 0.65), H(-5.0, -2.1, 0.0)], [(0.42, 0.24), (0.4, 0.26), (0.32, 0.26), (0.24, 0.3)], 5)
    etube(bone, [H(0.8, -0.5, -1.0), H(-0.6, -1.5, -1.0), H(-3.0, -2.0, -0.65), H(-5.0, -2.1, 0.0)], [(0.42, 0.24), (0.4, 0.26), (0.32, 0.26), (0.24, 0.3)], 5)
    for s in (-1, 1):
        e = H(-1.0, 0.62, s * 1.02)
        q = rot @ V(0, 0.25, s)
        dark.ico(tuple(e), 0.62, 1, scale=(1, 0.9, 1))
        amber.ico(tuple(e + q * 0.34), 0.36, 1)
        for i in range(6):
            x = -1.6 - i * 0.68
            w = 0.95 - i * 0.1
            ln = 0.95 if i % 2 else 0.65
            spike(teeth, H(x, -0.3, s * w * 0.85), H(x - 0.15, -0.35 - ln, s * w * 1.0), 0.17, 4, rings=1)
            spike(teeth, H(x + 0.2, -1.72 - i * 0.05, s * (0.88 - i * 0.12)), H(x + 0.05, -1.72 + ln * 0.85, s * (0.96 - i * 0.12)), 0.15, 4, rings=1)
    # drifts of sand the bones are sinking into
    for x, z, sx, sz, h in ((4.5, 0.2, 15, 9, 1.5), (16.5, 2.6, 9, 6, 1.1), (-5.8, -8.2, 5, 2.6, 0.7), (13.6, -7.4, 5, 2.8, 0.7), (-4.2, 8.6, 5, 2.4, 0.7), (13.2, 7.8, 5, 2.8, 0.7)):
        ring = [(math.cos(TAU * k / 10), math.sin(TAU * k / 10), R.uniform(0.85, 1.12)) for k in range(10)]
        rows = [[sand.v(x + a * sx / 2 * q * f, y, z + b * sz / 2 * q * f) for a, b, q in ring] for f, y in ((1.0, -0.6), (0.72, h * 0.62), (0.38, h))]
        skin(sand, rows, caps=False)
        sand.f(rows[-1])
    for x, z in ((8.4, -6.0), (-8.6, 5.0)):
        for k in range(5):
            frond(fern, (x, -0.1, z), k * 72 + R.uniform(-9, 9), R.uniform(3.2, 4.2), 76, 45, 5, 1.3, 0.09, 4, tri=True)


@item("AmberPillar", "fossil", 2200, (8, 16, 8))
def amber_pillar(m):
    rk = m.part("Rock", SANDSTONE_D, "Sandstone", collide=True, fidelity="Hull")
    amber = m.part("Amber", AMBER, "SmoothPlastic", 0.5, collide=True, fidelity="Hull")
    glow = m.part("GlowCore", G_AMBER, "Neon")
    bug = m.part("Bug", (58, 34, 26), "SmoothPlastic")
    wing = m.part("Wings", (120, 58, 22), "SmoothPlastic")
    moss = m.part("Moss", MOSS, "Grass")
    ph = (1.1, 4.0, 2.2)
    rows = []
    for y, r, dx, dz in ((-0.6, 3.3, 0, 0), (1.5, 3.05, 0, 0), (3.5, 3.2, 0.05, 0), (6.5, 3.45, 0.1, 0), (9.5, 3.4, 0.05, 0.05), (12.0, 2.9, -0.1, 0.1), (14.0, 2.0, -0.2, 0.15), (15.4, 1.0, -0.3, 0.2), (15.95, 0.35, -0.3, 0.2)):
        rows.append(lm.noise_ring(dx, y, dz, r, 11, ph, 0.12))
    lm.loft(amber, rows)
    for a, y, h, r in ((-125, 5.6, 5.5, 0.95), (-28, 8.6, 5.0, 0.8), (75, 7.6, 6.5, 0.95), (170, 6.0, 4.6, 0.8)):     # runs of resin
        q = math.radians(a)
        x, z = math.cos(q) * 3.2, math.sin(q) * 3.2
        etube(amber, [(x * 0.8, y + h / 2, z * 0.8), (x * 1.02, y + h * 0.25, z * 1.02), (x * 1.05, y - h * 0.28, z * 1.05), (x * 1.0, y - h * 0.5, z * 1.0)],
              [r * 0.4, r * 0.75, r, r * 0.45], 6)
    # a giant dragonfly, wings spread, facing the front
    rot = euler(0, -8, -16)

    def B(x, y, z):
        return V(0, 9.2, -0.7) + rot @ V(x, y, z)
    etube(bug, [B(0, 1.55, 0), B(0, 1.2, -0.05), B(0, 0.5, 0), B(0, 0.0, 0)], [0.25, 0.52, 0.6, 0.35], 7)
    etube(bug, [B(0, 0.1 - 0.52 * i, 0.03 * i * i) for i in range(10)], [0.34 if i % 2 else 0.22 for i in range(9)] + [0.05], 6)
    bug.ico(tuple(B(0, 1.95, -0.05)), 0.4, 1)
    for s in (-1, 1):
        wing.ico(tuple(B(s * 0.36, 2.1, -0.18)), 0.33, 1)
        for y0, y1, ln, w in ((1.0, 1.75, 2.75, 0.95), (0.55, -0.35, 2.55, 1.05)):
            a, t = B(s * 0.3, y0, 0.1), B(s * ln, y1, 0.25)
            up = (rot @ V(0, 1, 0))
            l1, l2 = a.lerp(t, 0.45), a.lerp(t, 0.85)
            poly = [a + up * 0.12, l1 + up * w * 0.42, l2 + up * w * 0.42, t, l2 - up * w * 0.4, l1 - up * w * 0.38, a - up * 0.12]
            prism(wing, poly, (0, 0, 0.07))
        for i, (y, ex, ey) in enumerate(((1.2, 1.15, 2.2), (0.8, 1.3, 0.2), (0.3, 1.0, -1.0))):
            etube(bug, [B(s * 0.35, y, -0.3), B(s * ex, (y + ey) / 2 + 0.25, -0.85), B(s * (ex + 0.05), ey, -0.75)], [0.09, 0.08, 0.04], 3)
    # light: a drop of living amber behind it, and bubbles rising through the resin
    etube(glow, [(0.1, 2.0, 1.3), (0.1, 3.6, 1.3), (0, 7.6, 1.3), (-0.1, 11.0, 1.2), (-0.2, 13.2, 1.0)], [0.3, 1.25, 1.55, 0.9, 0], 7)
    for x, y, z, r in ((-1.7, 4.2, -1.2, 0.34), (1.5, 5.6, -1.3, 0.24), (1.9, 12.0, -0.3, 0.26), (-1.3, 12.6, -0.6, 0.2), (0.6, 3.2, -1.7, 0.22), (-1.9, 7.2, -1.0, 0.18)):
        glow.ico((x, y, z), r, 1)
    for k in range(9):
        a = TAU * k / 9
        rock(rk, (math.cos(a) * 3.1, 0.4, math.sin(a) * 3.1), (R.uniform(2.0, 2.9), R.uniform(2.0, 3.4), R.uniform(1.8, 2.4)), 12)
    cover(moss, [rk], 0.22, 0.6, 0.6, patches(0.5, 7, 0.0), cell=1.4)


@item("Horsetail", "fossil", 2200, (8, 18, 8))
def horsetail(m):
    stem = m.part("Stems", (86, 150, 74), "SmoothPlastic")
    band = m.part("Bands", (70, 52, 44), "SmoothPlastic")
    leafs = m.part("Needles", (148, 206, 84), "SmoothPlastic")
    cone = m.part("Cones", (226, 132, 56), "SmoothPlastic")
    for x, z, h, r, lx, lz in ((0.3, 0.4, 15.2, 0.72, -0.2, 0.2), (-1.4, -1.0, 11.0, 0.58, -0.6, -0.7), (1.45, -0.9, 7.6, 0.5, 0.55, -0.6)):
        n = round(h / 2.1)
        prev = V(x, -0.8, z)
        for i in range(n):
            t = (i + 1) / n
            top = V(x + lx * t * t * 1.6, h * t, z + lz * t * t * 1.6)
            rr = r * (1 - 0.5 * i / n)
            etube(stem, [prev, prev.lerp(top, 0.12), prev.lerp(top, 0.88), top], [rr * 0.86, rr, rr * 0.94, rr * 0.84], 6, caps=False)
            d = (top - prev).normalized()
            etube(band, [top - d * 0.16, top + d * 0.24], [rr * 1.08, rr * 1.25], 6)
            # whorl of long needles, curving up like an umbrella blown inside out
            ln = lerp(3.0, 1.8, t) * (0.68 + 0.32 * r / 0.72) * (0.8 if i == 0 else 1)
            k = 9 if r > 0.55 else 8
            for q in range(k):
                a = TAU * (q + 0.5 * (i % 2)) / k
                e = V(math.cos(a), 0, math.sin(a))
                b = top + e * rr * 0.8 + d * 0.05
                leaf(leafs, b, b + e * ln + V(0, ln * 0.34, 0), V(-math.sin(a), 0, math.cos(a)), 0.16 + 0.15 * ln, (0, -0.12 * ln, 0))
            prev = top
        c = prev
        etube(cone, [c, c + V(0, 0.5, 0), c + V(0, 1.4, 0), c + V(0, 2.2, 0), c + V(0, 2.7, 0)], [r * 0.4, r * 1.05, r * 1.15, r * 0.75, 0.08], 7)
        for i in range(3):
            etube(band, [c + V(0, 0.55 + i * 0.6, 0), c + V(0, 0.67 + i * 0.6, 0)], r * (1.2 - 0.1 * i), 7, caps=False)
    for k in range(3):
        a = k * 2.1
        x, z = math.cos(a) * 2.6, math.sin(a) * 2.6
        etube(stem, [(x, -0.8, z), (x * 1.04, 1.4, z * 1.04)], [0.4, 0.34], 6)
        etube(cone, [(x * 1.04, 1.4, z * 1.04), (x * 1.05, 1.9, z * 1.05), (x * 1.06, 2.9, z * 1.06)], [0.36, 0.5, 0], 6)


def egg_shape(part, c, h, r, rot, segs=10, rings=7, cut=None, inside=None):
    """Egg standing on its round end; cut = height share where it is broken off, with a jagged rim."""
    c, rows = V(c), []
    top = cut or 1.0

    def pt(t, a, k=1.0):
        y = -math.cos(math.pi * t)
        rad = math.sin(math.pi * t) * (1 - 0.16 * y) * r * k
        return c + rot @ V(math.cos(a) * rad, y * h / 2 * (1 if k == 1 else 0.96), math.sin(a) * rad)
    ts = [top * i / rings for i in range(rings + 1)]
    for i, t in enumerate(ts):
        if i == 0 or (i == rings and not cut):
            rows.append([part.vv(pt(t, 0))])
            continue
        jag = lambda k: (0.075 if k % 2 else -0.04) if cut and i == rings else 0
        rows.append([part.vv(pt(t + jag(k), TAU * k / segs)) for k in range(segs)])
    skin(part, rows, caps=False)
    if cut:
        lip = [pt(top + (0.075 if k % 2 else -0.04), TAU * k / segs, 0.9) for k in range(segs)]
        low = [pt(top * 0.62, TAU * k / segs, 0.88) for k in range(segs)]
        rim = [part.vv(p) for p in lip]
        outer = [part.vv(pt(top + (0.075 if k % 2 else -0.04), TAU * k / segs)) for k in range(segs)]
        for k in range(segs):
            q = (k + 1) % segs
            part.f([outer[k], rim[k], rim[q], outer[q]])
        a, b = [inside.vv(p) for p in lip], [inside.vv(p) for p in low]
        for k in range(segs):
            q = (k + 1) % segs
            inside.f([a[k], b[k], b[q], a[q]])
        inside.f(b[::-1])
    return pt


@item("DinoNest", "fossil", 2200, (14, 6, 14))
def dino_nest(m):
    mud = m.part("Nest", (120, 86, 56), "Mud", collide=True, fidelity="Default")
    twig = m.part("Twigs", (176, 128, 78), "Wood")
    eggs = m.part("Eggs", (252, 240, 212), "SmoothPlastic")
    spots = m.part("Spots", (40, 158, 150), "SmoothPlastic")
    ferns = m.part("Ferns", FERN, "SmoothPlastic")
    baby = m.part("Baby", (126, 200, 74), "SmoothPlastic")
    dark = m.part("Dark", (44, 34, 34), "SmoothPlastic")
    seg = 16
    rows = []
    for r, y in ((6.7, -0.8), (6.5, 0.8), (5.7, 2.1), (4.8, 2.4), (4.0, 1.7), (3.0, 0.8)):
        rows.append([mud.v(math.cos(TAU * k / seg) * r * (1 + 0.05 * math.sin(k * 2.7)), y + (R.uniform(-0.25, 0.25) if y > 0.5 else 0), math.sin(TAU * k / seg) * r * (1 + 0.05 * math.sin(k * 2.7)))
                     for k in range(seg)])
    skin(mud, rows)
    for i in range(18):       # woven sticks round the rim
        a = TAU * i / 18 + R.uniform(-0.1, 0.1)
        r, y = R.uniform(5.2, 6.1), R.uniform(1.0, 2.6)
        t = V(-math.sin(a), R.uniform(-0.16, 0.22), math.cos(a)) * R.uniform(1.6, 2.4)
        c = V(math.cos(a) * r, y, math.sin(a) * r)
        etube(twig, [c - t, c + V(math.cos(a), 0.1, math.sin(a)) * 0.35, c + t], [0.12, 0.22, 0.1], 4)
    for k in range(7):
        a = TAU * k / 7 + 0.35
        frond(ferns, (math.cos(a) * 3.6, 1.5, math.sin(a) * 3.6), math.degrees(a), R.uniform(3.8, 4.4), 42, 58, 5, 1.5, 0.1, 4, tri=True)

    def spot(pt, t, a, s):
        """Painted spot: a round patch that follows the shell; s = its radius as an angle."""
        def on(d, k):
            return pt(math.acos(max(-1, min(1, -d.y))) / math.pi, math.atan2(d.z, d.x), k)
        y, r = -math.cos(math.pi * t), math.sin(math.pi * t)
        d = V(math.cos(a) * r, y, math.sin(a) * r)
        u = d.orthogonal().normalized()
        w = d.cross(u)
        cc = spots.vv(on(d, 1.035))
        vs = [spots.vv(on((d + (u * math.cos(q) + w * math.sin(q)) * math.tan(s)).normalized(), 1.022)) for q in [TAU * j / 7 for j in range(7)]]
        for j in range(7):
            f = spots.f([cc, vs[j], vs[(j + 1) % 7]])
            f.normal_update()
            if V(bm.B2R(f.normal)).dot(V(bm.B2R(f.calc_center_median())) - ce) < 0:
                f.normal_flip()
    for c, h, r, rot, sp in (((-1.7, 3.2, 1.2), 5.0, 1.85, euler(0, 10, 14), 8), ((1.9, 3.3, 1.5), 5.4, 1.95, euler(0, 8, -12), 8), ((-2.0, 2.7, -1.7), 4.4, 1.7, euler(0, -16, 20), 8)):
        ce = V(c)
        pt = egg_shape(eggs, c, h, r, rot)
        for i in range(sp):
            spot(pt, 0.34 + 0.5 * ((i * 0.618) % 1), i * 2.4 + R.uniform(-0.3, 0.3), R.uniform(0.22, 0.4))
    # the one that is hatching: a baby long-neck looks out, a bit of shell still on its head
    c, rot = (1.5, 2.6, -1.9), euler(0, -6, -6)
    ce = V(c)
    pt = egg_shape(eggs, c, 4.6, 1.85, rot, 10, 5, 0.55, dark)
    for i in range(5):
        spot(pt, 0.26 + 0.05 * (i % 3), i * 1.26 + 0.2, 0.26)
    etube(baby, [(1.5, 2.0, -1.7), (1.5, 3.2, -1.8), (1.45, 4.0, -2.0)], [0.75, 0.62, 0.6], 7)
    baby.ico((1.42, 4.55, -2.2), 0.98, 2, scale=(1.0, 0.85, 1.0))
    baby.ico((1.40, 4.3, -3.0), 0.66, 2, scale=(1.05, 0.72, 0.95))
    for s in (-1, 1):
        eggs.ico((1.42 + s * 0.62, 4.85, -2.75), 0.47, 2, scale=(0.8, 1.05, 0.7))
        dark.ico((1.42 + s * 0.66, 4.87, -3.02), 0.27, 1, scale=(0.8, 1.15, 0.6))
        dark.cbox(1.4 + s * 0.22, 4.42, -3.62, 0.12, 0.12, 0.1, 0.02, 0)
        rock(baby, (1.5 + s * 1.25, 3.05, -3.1), (0.5, 0.42, 0.7), 8, 0.1, 0.05)
    cap = egg_shape(eggs, (1.45, 5.05, -2.05), 1.9, 1.05, euler(0, 172, 8), 8, 3, 0.42, dark)
    for a, q in ((-0.75, 0.5), (-1.35, 2.0), (-2.2, 3.6)):       # bits of shell on the rim
        x, z = math.cos(a) * 5.0, math.sin(a) * 5.0
        prism(eggs, [(x + math.cos(q + e) * 0.6 * w, 2.42 + 0.3 * math.sin(q + e), z + math.sin(q + e) * 0.6 * w) for e, w in ((0, 1), (1.3, 0.8), (2.6, 1.1), (4.2, 0.9))], (0, 0.16, 0))


# =================================================================================================
# Frostbite Bay
# =================================================================================================
def ice_peak(part, c, rx, rz, h, lean=(0, 0), n=7, shoulder=0.62, ridge=2.0, y0=-1.0, tilt=0.0, wid=0.62):
    """Big faceted chunk of ice: hull of a foot, a waist, a shoulder and a short sharp ridge."""
    pts = []
    for y, k in ((y0, 1.0), (h * 0.32, 0.93), (h * shoulder, wid)):
        f = y / h
        for i in range(n):
            a = TAU * (i + R.uniform(-0.22, 0.22)) / n
            q = k * R.uniform(0.86, 1.08)
            pts.append((c[0] + math.cos(a) * rx * q + lean[0] * f * f, y + (R.uniform(-0.06, 0.06) * h if y > 0 else 0), c[1] + math.sin(a) * rz * q + lean[1] * f * f))
    for s in (-1, 1):
        pts.append((c[0] + lean[0] + s * ridge, h - (0.0 if s < 0 else tilt * h), c[1] + lean[1] + s * ridge * 0.25))
    hull(part, pts)


def icicle(part, p, ln, r=0.45):
    spike(part, V(p) + V(0, 0.4, 0), V(p) - V(0, ln, 0), r, 5, rings=2)


def frozen_wave(part, path, n=9, jit=0.09):
    """A swell of ice that curls over. path = (x, y, z, radius along the wave, radius across); the last point is the tip."""
    rings = []
    for i, (x, y, z, rx, rz) in enumerate(path):
        p, q = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = V(q[0] - p[0], q[1] - p[1], q[2] - p[2]).normalized()
        if i == 0:
            t = V(0, 1, 0)
        b = V(0, 0, 1)
        b = (b - t * b.dot(t)).normalized()
        nn = b.cross(t).normalized()
        if rx < 0.05:
            rings.append([part.v(x, y, z)])
            continue
        row = []
        for k in range(n):
            a = TAU * (k + (R.uniform(-0.2, 0.2) if i else 0) + 0.35 * (i % 2)) / n
            j = R.uniform(1 - jit, 1 + jit)
            row.append(part.vv(V(x, y, z) + nn * math.cos(a) * rx * j + b * math.sin(a) * rz * j))
        rings.append(row)
    skin(part, rings)


@item("Iceberg", "frost", 4500, (44, 46, 36))
def iceberg(m):
    ice = m.part("Ice", ICE, "Ice", collide=True, fidelity="Default")
    deep = m.part("IceDeep", ICE_D, "Ice")
    snow = m.part("Snow", SNOW, "Snow")
    glow = m.part("GlowIce", G_ICE, "Neon")
    # a giant breaking wave that froze solid, a smaller one riding in front of it
    frozen_wave(ice, [(4.5, -1.0, 5.0, 16.0, 11.5), (5.5, 8.0, 5.0, 14.2, 10.8), (6.5, 18.0, 5.0, 11.4, 9.6), (5.5, 28.0, 4.6, 8.6, 8.0), (1.5, 37.0, 4.0, 6.4, 6.2), (-5.5, 42.2, 3.4, 4.6, 4.4),
                      (-13.0, 41.6, 3.0, 2.8, 2.6), (-17.6, 37.2, 2.8, 0, 0)], 10)
    frozen_wave(ice, [(-10.0, -1.0, 4.0, 10.5, 10.0), (-9.6, 6.5, 3.6, 8.8, 8.8), (-10.4, 14.0, 3.0, 6.2, 6.6), (-13.6, 20.2, 2.6, 4.2, 4.4), (-18.4, 22.4, 2.2, 2.4, 2.4), (-21.8, 19.6, 2.0, 0, 0)], 8)
    ice_peak(ice, (15.5, -3.0), 6.6, 7.5, 19, (-4.0, 0.5), 7, 0.62, 1.4, tilt=0.12, wid=0.62)
    ice_peak(ice, (-9.5, -7.0), 7.5, 6.5, 11.5, (-1.0, 1.0), 7, 0.72, 2.2, tilt=0.2, wid=0.74)
    ice_peak(ice, (1.0, -6.0), 10.0, 7.5, 17.0, (1.5, 3.0), 9, 0.74, 3.5, tilt=0.12, wid=0.74)
    ice_peak(ice, (3.0, 13.0), 13, 5.0, 14, (-2, -1), 8, 0.7, 3.0, tilt=0.1, wid=0.7)

    def cave(p):      # a blue grotto at the front, cut right into the ice
        rows = []
        for z, k in ((-20, 1.12), (-13, 1.02), (-8, 0.95), (-2, 0.72), (2.5, 0.35)):
            rows.append([p.v(1.0 + math.cos(a) * 6.4 * k, -2.0 + max(0, math.sin(a)) * 12.6 * k, z) for a in [math.radians(q) for q in (0, 30, 58, 82, 104, 128, 154, 180)]])
        skin(p, rows)
    carve(ice, deep, cave)
    stripe([ice], deep, 23.5, (0.42, 1, 0.12), 1.3)
    stripe([ice], deep, 27.2, (0.42, 1, 0.12), 0.6)
    stripe([ice], deep, 14.6, (-0.24, 1, 0.1), 0.8)
    for x, z, dx, dz, ln, r in ((1.2, -5.2, 0.05, -0.1, 6.2, 1.05), (-1.4, -5.8, -0.4, -0.2, 4.4, 0.8), (3.8, -6.0, 0.45, -0.2, 4.8, 0.85), (0.0, -8.2, -0.2, -0.6, 2.9, 0.6), (3.0, -8.4, 0.5, -0.6, 2.6, 0.55)):
        gem(glow, (x, -0.6, z), (dx, 1, dz), ln, r, 5, 0.85, 0.35)
    for x, y, ln in ((-3.6, 7.2, 1.8), (-2.2, 9.0, 3.0), (-0.6, 10.0, 2.2), (1.0, 10.3, 3.6), (2.8, 10.0, 2.4), (4.4, 8.8, 3.2), (5.7, 7.0, 1.8)):     # teeth of ice over the mouth
        icicle(ice, (x, y, -11.4 + abs(x - 1.0) * 0.2), ln, 0.62)
    for x, y, z, ln in ((-0.5, 33.0, 2.4, 4.6), (-3.8, 36.8, 4.6, 6.6), (-6.6, 38.0, 2.6, 5.0), (-9.4, 38.6, 3.6, 7.0), (-12.2, 38.8, 2.4, 4.4), (-14.6, 38.2, 3.2, 3.4),
                        (-15.0, 18.6, 3.2, 3.4), (-17.2, 19.8, 2.0, 4.2), (-19.2, 19.8, 2.6, 2.4)):       # icicles under the curl
        icicle(ice, (x, y, z), ln, 0.75)
    # splinters round the foot
    for x, z, h, lx, lz in ((-18.6, -4.0, 9, -2.0, -1), (-14.6, -12.5, 7, -1.0, -1.6), (19.0, -8.5, 8, 1.6, -1.5), (9.6, -13.0, 6.5, 0.8, -1.5), (19.4, 5.0, 11, 1.5, 0.5), (-17.5, 11.0, 8, -1.5, 1.5)):
        ice_peak(deep if abs(x) < 15 else ice, (x, z), 2.7, 2.4, h, (lx, lz), 6, 0.62, 0.3, wid=0.6)
    cover(snow, [ice, deep], 0.7, 0.5, 1.6, lambda x, y, z: y > 4 and (y > 15 or nz(x, 0, z, 0.2, 2) > -0.3), cell=4.0)


def zig(part, pts, w, seed=0, n=3):
    """Glowing crack: a flat zig-zag thread that lies half inside a crystal."""
    etube(part, pts, [0.02] + [w] * (len(pts) - 2) + [0.02], n)


@item("IceArch", "frost", 4500, (42, 26, 14))
def ice_arch(m):
    left = m.part("IceLeft", ICE, "Ice", collide=True, fidelity="Default")
    right = m.part("IceRight", ICE, "Ice", collide=True, fidelity="Default")
    deep = m.part("IceDeep", ICE_D, "Ice")
    snow = m.part("Snow", SNOW, "Snow")
    #        x      y     half across, half deep
    P = [(-16.4, -1.0, 4.6, 6.4), (-16.3, 5.0, 4.4, 5.8), (-16.4, 11.0, 4.3, 5.2), (-15.9, 17.0, 3.7, 4.9), (-12.6, 20.8, 3.2, 4.8), (-6.6, 21.6, 3.0, 4.5), (0.0, 21.9, 2.7, 4.3),
         (6.6, 21.5, 2.9, 4.4), (12.7, 20.2, 3.2, 4.7), (15.9, 16.4, 3.5, 4.7), (16.1, 10.5, 3.9, 5.0), (16.2, 5.0, 4.2, 5.6), (16.6, -1.0, 4.6, 6.2)]
    for i in range(len(P) - 1):      # a chain of split blocks, each one hull, so the facets stay big
        a, b = P[i], P[i + 1]
        t = (V(b[0], b[1], 0) - V(a[0], a[1], 0)).normalized()
        nn = V(-t.y, t.x, 0)
        pts = []
        for q, e in ((a, -0.35), (b, 0.35)):
            g = R.uniform(0.9, 1.06) if 0 < i < 11 else 1.0
            for k in range(7):
                an = TAU * (k + R.uniform(-0.2, 0.2)) / 7
                r = R.uniform(0.92, 1.06) * g
                pts.append(V(q[0], q[1], 0) + nn * math.cos(an) * q[2] * r + V(0, 0, math.sin(an) * q[3] * r) + t * (e + R.uniform(-0.5, 0.5)))
        hull(left if (a[0] + b[0]) / 2 < 0 else right, pts)
    # blue layers run slantwise through the whole arch; splinters at the feet and on the shoulders
    stripe([left, right], deep, 9.0, (0.30, 1, 0.15), 1.0)
    stripe([left, right], deep, 11.2, (0.30, 1, 0.15), 0.45)
    stripe([left, right], deep, 24.8, (0.9, 1, 0.2), 1.5, lambda x, y, z: abs(x) < 11.5)
    stripe([left, right], deep, 17.2, (0.9, 1, 0.2), 0.7, lambda x, y, z: abs(x) < 11.5)
    for x, z, h, r, lx, lz in ((-18.6, -4.6, 9.5, 2.3, -1.2, -1.4), (-14.6, -5.0, 5.0, 1.8, 0.2, -1.4), (-19.0, 4.0, 7, 2.0, -1.0, 1.2), (18.6, -4.2, 7.5, 2.0, 1.2, -1.4), (15.0, -5.2, 4.2, 1.6, 0.3, -1.2),
                               (18.8, 4.2, 9.5, 2.2, 1.0, 1.0)):
        ice_peak(deep if h > 9 else (left if x < 0 else right), (x, z), r, r, h, (lx, lz), 6, 0.62, 0.25, wid=0.62)
    for s, x, y, dx in ((left, -13.8, 21.5, -0.7), (left, -9.4, 24.0, -0.45), (right, 9.2, 23.4, 0.5), (right, 14.2, 19.6, 0.9)):
        gem(s, (x, y - 1.0, R.uniform(-1.5, 1.5)), (dx, 1, R.uniform(-0.3, 0.3)), 3.4 if abs(x) < 10 else 4.8, 0.95, 6, 0.9, 0.4)
    for i in range(14):      # icicles under the span stop above the free opening; longer ones hang from its two faces
        x = -8.6 + 17.2 * i / 13
        y = 19.4 - 0.02 * x * x
        icicle(left if x < 0 else right, (x, y, (-1) ** i * R.uniform(0.4, 2.4)), min(R.uniform(1.4, 3.0), y - 16.3), 0.42)
    for x, y, z, ln in ((-13.4, 17.2, -4.3, 3.6), (-11.8, 17.9, -4.2, 2.4), (13.2, 16.8, -4.2, 3.8), (11.9, 17.5, -4.1, 2.2), (-12.6, 17.4, 4.3, 3.0), (12.8, 17.0, 4.2, 3.2)):
        icicle(left if x < 0 else right, (x, y, z), ln, 0.5)
    cover(snow, [left, right, deep], 0.75, 0.55, 1.7, lambda x, y, z: y > 1.5, cell=3.2)


@item("IceSpikes", "frost", 2200, (14, 14, 14))
def ice_spikes(m):
    ice = m.part("Ice", ICE, "Ice", collide=True, fidelity="Default")
    deep = m.part("IceDeep", ICE_D, "Ice")
    glow = m.part("GlowIce", G_ICE, "Neon")
    snow = m.part("Snow", SNOW, "Snow")
    L = [(0.2, 0.3, 0.06, 0.02, 14.0, 1.9, 0), (-2.3, -0.8, -0.36, -0.12, 10.4, 1.45, 0), (2.4, -0.5, 0.42, -0.16, 9.2, 1.4, 0), (0.7, -2.3, 0.14, -0.52, 7.0, 1.15, 0), (-0.7, 2.6, -0.12, 0.5, 8.4, 1.3, 0),
         (-3.4, 1.4, -0.75, 0.32, 6.4, 1.0, 1), (3.3, 1.9, 0.72, 0.5, 6.8, 1.05, 1), (-1.8, -2.8, -0.5, -0.82, 4.8, 0.85, 1), (3.3, -2.3, 0.85, -0.7, 4.6, 0.8, 1), (-4.0, -0.9, -1.1, -0.28, 4.2, 0.7, 0)]
    for x, z, dx, dz, ln, r, dk in L:
        d = V(dx, 1, dz).normalized()
        b = V(x, -0.9, z)
        gem(deep if dk else ice, b, d, ln + 0.6, r, 6, 0.92, 0.34)
        if r > 1.1:       # lightning-shaped veins on the faces you see
            u = d.orthogonal().normalized()
            w = d.cross(u)
            for a0 in ([0.5, 2.6, 4.7] if r > 1.8 else [0.6, 3.4]):
                pts = []
                for i in range(6):
                    t = 0.12 + 0.56 * i / 5
                    a = a0 + (0.26 if i % 2 else -0.26)
                    pts.append(b + d * (ln * t) + (u * math.cos(a) + w * math.sin(a)) * r * lerp(0.9, 0.98, t))
                zig(glow, pts, 0.24 if r > 1.8 else 0.19)
    for k in range(9):
        a = TAU * k / 9
        rock(snow, (math.cos(a) * 4.3, 0.1, math.sin(a) * 4.3), (R.uniform(3.2, 4.6), R.uniform(1.6, 2.4), R.uniform(3.0, 3.8)), 13, 0.15, 0.08)
    rock(snow, (0, 0.3, 0), (7.5, 2.4, 7.5), 16, 0.15, 0.06)


@item("FrozenShip", "frost", 4500, (42, 30, 20))
def frozen_ship(m):
    hullp = m.part("Hull", (112, 70, 48), "WoodPlanks", collide=True, fidelity="Default")
    trim = m.part("Trim", (196, 66, 56), "Wood")
    gold = m.part("Gold", GOLD, "Metal")
    sail = m.part("Sail", (232, 226, 208), "Fabric")
    ice = m.part("Ice", ICE, "SmoothPlastic", 0.22, collide=True, fidelity="Default")
    snow = m.part("Snow", SNOW, "Snow")
    lamp = m.part("GlowLantern", G_AMBER, "Neon")
    # ship space: x runs from the bow (0) back into the ice, y up from the keel; then the whole bow is reared up and rolled to the front
    rot = euler(0, -8, -19)

    def S(x, y, z):
        return V(-13.0, 9.4, -0.4) + rot @ V(x, y - 4, z)
    #      x     beam   rail  mid-beam  bilge  keel
    T = [(0.0, 0.35, 12.6, 0.30, 0.25, 3.4), (2.2, 2.4, 11.9, 1.5, 0.8, 1.6), (5.5, 4.4, 11.0, 3.3, 1.9, 0.4), (10.0, 5.8, 10.2, 5.0, 3.0, -0.4), (16.0, 6.5, 9.8, 6.0, 3.8, -0.8), (23.0, 6.6, 9.8, 6.1, 3.8, -0.8),
         (30.0, 6.2, 10.4, 5.6, 3.4, -0.6)]
    rake = lambda i, y: [0.42, 0.25, 0.1, 0, 0, 0, 0][i] * (7.0 - y)      # the stem leans forward
    rings = []
    for i, (x, bw, ry, mw, bb, ky) in enumerate(T):
        my, by = lerp(ky, ry, 0.55), lerp(ky, ry, 0.2)
        half = [(bw, ry), (mw, my), (bb, by)]
        dk = ry - 1.7
        ring = [(y, z) for z, y in half] + [(ky, 0)] + [(y, -z) for z, y in half[::-1]] + [(dk, -max(0.1, bw - 0.5)), (dk, max(0.1, bw - 0.5))]
        rings.append([hullp.vv(S(x + rake(i, y), y, z)) for y, z in ring])
    skin(hullp, rings)

    def line(part, f, dy, out, r, i1=6, segs=5):       # a timber that follows the side of the ship at share f of its height
        for s in (-1, 1):
            pts = []
            for i, (x, bw, ry, mw, bb, ky) in enumerate(T[:i1]):
                y = lerp(ky, ry, f) + dy
                w = lerp(mw, bw, (f - 0.55) / 0.45) if f > 0.55 else lerp(bb, mw, (f - 0.2) / 0.35)
                pts.append(S(x + rake(i, y) - (0.15 if i == 0 else 0), y, s * (w + out)))
            etube(part, pts, r, segs)
    line(trim, 1.0, 0.1, 0.05, (0.42, 0.42))
    line(trim, 0.72, 0, 0.12, (0.5, 0.28))
    line(gold, 0.86, 0, 0.1, (0.2, 0.2), segs=4)
    etube(trim, [S(rake(0, y) - 0.25, y, 0) for y in (3.2, 6, 9, 12, 13.6)] + [S(-4.0, 15.2, 0)], [(0.5, 0.45)] * 5 + [(0.35, 0.35)], 6)
    # figurehead: a golden sea-dragon rearing off the stem
    neck = spline([S(-1.6, 9.0, 0), S(-3.6, 10.4, 0), S(-4.4, 12.9, 0), S(-4.0, 15.4, 0), S(-5.6, 16.9, 0)], 8)
    etube(gold, neck, [0.95, 0.95, 0.9, 0.85, 0.8, 0.78, 0.75, 0.72, 0.62], 7)
    hd = S(-6.5, 16.9, 0)
    block(gold, hd + rot @ V(0.2, 0.15, 0), (2.4, 1.5, 1.7), rot, 0.3, 0.03)
    block(gold, hd + rot @ V(-1.6, -0.15, 0), (2.2, 0.9, 1.2), rot, 0.25, 0.03, 0.85)
    block(gold, hd + rot @ V(-1.2, -0.95, 0), (2.4, 0.4, 0.95), rot @ euler(0, 0, 12), 0.1, 0.03)
    for s in (-1, 1):
        spike(gold, hd + rot @ V(0.6, 0.6, s * 0.5), hd + rot @ V(3.1, 2.3, s * 1.1), 0.42, 5, (0, 0.4, 0))
        spike(trim, hd + rot @ V(0.4, 0.0, s * 0.7), hd + rot @ V(1.9, 0.2, s * 2.2), 0.55, 4, flat=0.4)
        lamp.ico(tuple(hd + rot @ V(-0.5, 0.5, s * 0.75)), 0.3, 1)
    for i in range(1, 7):
        a = V(neck[i])
        spike(trim, a + rot @ V(0.5, 0.2, 0), a + rot @ V(1.7, 0.9, 0), 0.42, 4, rings=1, flat=0.4)
    # bowsprit, broken mast, yard and a frozen, torn sail
    etube(hullp, [S(4, 11.0, 0), S(-7.0, 19.5, 0)], [0.55, 0.3], 6)
    etube(gold, [S(-6.4, 19.0, 0), S(-7.2, 19.65, 0)], [0.42, 0.42], 6)
    etube(hullp, [S(14.0, 8, 0), S(14.0, 17, 0), S(14.2, 24.6, 0)], [0.95, 0.85, 0.7], 7)
    for k in range(4):
        a = k * 1.57
        spike(hullp, S(14.2 + math.cos(a) * 0.35, 24.4, math.sin(a) * 0.35), S(14.2 + math.cos(a) * 0.5, 26.0 + 0.6 * (k % 2), math.sin(a) * 0.5), 0.34, 4, rings=1)
    yard = V(0.72, 0.06, 0.69)      # the yard has swung round, so the sail shows from the front

    def Y(z, dx, dy):
        return S(13.0, 22.4, 0) + V(yard.x * z, yard.y * z, yard.z * z) + V(-0.69, 0, 0.72) * -dx + V(0, dy, 0)
    etube(hullp, [Y(-8.8, 0, -0.3), Y(0, 0, 0), Y(8.4, 0, -0.3)], [0.25, 0.42, 0.25], 6)
    cols = 9
    top, mid, low = [], [], []
    for k in range(cols):
        u = k / (cols - 1)
        z = lerp(-8.0, 7.4, u)
        belly = math.sin(u * math.pi)
        ln = [9.6, 11.2, 8.0, 10.6, 12.0, 7.4, 10.4, 5.2, 7.6][k]
        top.append(Y(z, 0.4, 0.05 * belly))
        mid.append(Y(z * 0.98, 0.5 + 2.4 * belly, -ln * 0.5))
        low.append(Y(z * 0.94, 0.4 + 1.5 * belly, -ln))
    for r0, r1 in ((top, mid), (mid, low)):
        for k in range(cols - 1):
            if r0 is mid and k in (2, 6):       # tears
                sail.dtri(r0[k], r0[k + 1], r1[k])
                continue
            sail.dquad(r0[k], r0[k + 1], r1[k + 1], r1[k])
    for a, b in ((S(14.1, 24.0, 0), S(-6.4, 19.2, 0)), (S(14.1, 24.0, 0.4), S(3.0, 11.8, 2.9)), (S(14.1, 24.0, -0.4), S(3.0, 11.8, -2.9)), (S(14.1, 23.8, -0.4), S(11, 10.3, -6.0))):
        etube(gold if False else trim, [a, a.lerp(b, 0.5) - V(0, 0.8, 0), b], 0.1, 3)
    # lantern at the bow, still burning after all these years
    lp = S(-3.4, 15.6, -1.4) + V(0, -2.6, -0.6)
    etube(trim, [S(-2.6, 16.1, 0), S(-3.2, 16.0, -1.6), lp + V(0, 1.5, 0)], 0.13, 4)
    etube(lamp, [lp + V(0, -0.85, 0), lp + V(0, 0, 0), lp + V(0, 0.75, 0)], [0.55, 0.78, 0.55], 6)
    etube(gold, [lp + V(0, -1.05, 0), lp + V(0, -0.8, 0)], 0.75, 6)
    etube(gold, [lp + V(0, 0.75, 0), lp + V(0, 1.0, 0), lp + V(0, 1.6, 0)], [0.8, 0.7, 0.1], 6)
    # hawse hole, gun ports
    for x in (8.6, 12.6):
        for s in (-1, 1):
            block(gold, S(x, 5.6 if x < 9 else 5.4, s * (4.25 if x < 9 else 5.35)), (1.8, 1.8, 0.9), rot, 0, 0)
            block(hullp, S(x, 5.6 if x < 9 else 5.4, s * (4.37 if x < 9 else 5.47)), (1.2, 1.2, 0.9), rot, 0, 0)
    for p in (hullp, trim, gold):
        cut_floor(p)
    # the ice: a frozen breaker that swallowed the stern, more of it under the keel, splinters all round
    frozen_wave(ice, [(12.5, -1.0, 0.5, 9.6, 9.6), (13.2, 6.0, 0.8, 8.6, 8.8), (14.6, 13.0, 1.2, 6.8, 7.4), (16.4, 19.0, 1.4, 4.6, 5.0), (19.2, 23.4, 1.4, 2.4, 2.6), (21.8, 25.0, 1.2, 0, 0)], 9)
    ice_peak(ice, (3.0, -0.4), 9.5, 8.6, 9.8, (1.5, 0.5), 9, 0.7, 3.6, wid=0.78)
    ice_peak(ice, (-7.5, -0.4), 7.6, 7.2, 8.2, (1.2, 0), 8, 0.7, 2.6, wid=0.68)
    for x, z, h, r, lx, lz in ((8.5, -8.0, 9.5, 2.4, 1.0, -1.4), (18.6, -6.0, 11.5, 2.4, 1.4, -1.2), (-14.2, -4.4, 7.5, 2.0, -1.8, -1.2), (-15.4, 3.8, 9.0, 2.2, -2.2, 1.2), (-3.5, -7.6, 6.4, 1.9, -0.8, -1.2),
                               (0.0, 7.8, 8.0, 2.2, -0.4, 1.4)):
        ice_peak(ice, (x, z), r, r, h, (lx, lz), 6, 0.62, 0.3, wid=0.6)
    for x, s, ln in ((1.5, -1, 1.8), (3.5, -1, 2.8), (5.6, -1, 1.7), (7.8, -1, 2.4), (10.0, -1, 1.6), (3.0, 1, 2.2), (6.4, 1, 2.6)):
        k = min(i for i in range(1, 7) if T[i][0] >= x)
        a, b = T[k - 1], T[k]
        f = (x - a[0]) / (b[0] - a[0])
        icicle(ice, S(x, lerp(a[2], b[2], f) - 0.2, s * (lerp(a[1], b[1], f) + 0.3)), ln, 0.36)
    for t, ln in ((0.25, 1.4), (0.45, 2.4), (0.62, 1.6), (0.8, 2.0)):
        icicle(ice, S(4, 11.0, 0).lerp(S(-7.0, 19.5, 0), t) - V(0, 0.4, 0), ln, 0.3)
    for z, ln in ((-7.4, 1.8), (-4.0, 1.2), (6.6, 1.8)):
        icicle(ice, Y(z, 0, -0.5), ln, 0.3)
    cover(snow, [ice, hullp], 0.5, 0.5, 1.2, lambda x, y, z: y > 2.5 and (y < 23 or x > 13), cell=3.2)


@item("SnowMound", "frost", 2200, (20, 5, 18))
def snow_mound(m):
    snow = m.part("Snow", SNOW, "Snow", collide=True, fidelity="Default")
    shade = m.part("SnowBlue", (190, 224, 246), "Snow")
    ice = m.part("Ice", ICE, "Ice")

    def h(x, z):       # wind-blown drifts: long soft backs with a sharp crest
        out = 0.0
        for cx, cz, yaw, w, d, hh in ((-1.5, 1.0, 18, 7.5, 4.6, 4.7), (4.2, -2.6, -24, 5.6, 3.6, 3.0), (-5.2, -4.0, 8, 4.4, 3.0, 2.0)):
            a, b = bm.roty(x - cx, z - cz, math.radians(yaw))
            crest = 0.9 * math.sin(a * 0.35)
            q = b - crest
            side = max(0.0, 1 - abs(q) / (d * (1.3 if q > 0 else 0.62)))
            along = max(0.0, 1 - (a / w) ** 2)
            out = max(out, hh * along * side ** 1.15)
        return out
    rows = []
    N, M = 26, 8
    for i in range(M, 0, -1):
        f = i / M
        row = []
        for k in range(N):
            a = TAU * k / N
            e = 1 + 0.06 * math.sin(a * 3 + 1) + 0.04 * math.sin(a * 5)
            x, z = math.cos(a) * 10 * f * e, math.sin(a) * 9 * f * e
            row.append(snow.v(x, -0.7 if i == M else 0.25 + h(x, z), z))
        rows.append(row)
    rows.append([snow.v(0, 0.25 + h(0, 0), 0)])
    skin(snow, rows)
    for x, z, s, hh in ((8.0, 3.0, 2.8, 1.6), (-8.2, 1.2, 2.4, 1.4), (1.0, -7.4, 3.2, 1.5), (6.8, -6.0, 2.0, 1.2)):
        rock(shade, (x, 0.1, z), (s * 1.4, hh, s), 14, 0.15, 0.08)
    for x, z, dx, dz, ln, r in ((6.4, 3.4, 0.4, 0.2, 3.8, 0.75), (7.4, 2.4, 0.9, -0.2, 2.6, 0.55), (5.6, 4.6, 0.1, 0.7, 2.4, 0.5), (-7.0, -1.0, -0.6, -0.3, 2.6, 0.55)):
        gem(ice, (x, -0.5, z), (dx, 1, dz), ln, r, 6, 0.9, 0.36)


# export ------------------------------------------------------------------------------------------
ZONES = {
    "beach": {"floor": (70, 62, 66), "water": (255, 196, 128), "sun": (255, 238, 214), "title": "Dragonbone Beach"},
    "fossil": {"floor": (196, 160, 104), "water": (96, 176, 120), "sun": (255, 240, 200), "title": "Fossil Lagoon"},
    "frost": {"floor": (226, 240, 250), "water": (110, 190, 235), "sun": (240, 248, 255), "light": (2.1, 0.5), "title": "Frostbite Bay"},
}


def build_all():
    for name, zone, budget, size, fn in BUILD:
        if ONLY and name not in ONLY:
            continue
        for g in (R, lm.rng, bm.rng):
            g.seed(sum(ord(ch) * (i + 3) for i, ch in enumerate(name)))
        m = bm.Model(name)
        fn(m)
        ITEMS.append((m, {"zone": zone, "budget": budget, "want": size}))


# openings that must stay free: model -> (half width, from y, to y, z range)
CLEAR = {"DragonSkull": (7.0, 1.6, 12.0, -60, 60), "RuinGate": (5.5, 0.4, 12.0, -60, 60), "IceArch": (11.0, 0.4, 16.0, -60, 60),
         "DragonRibs": (9.0, 0.4, 14.0, -60, 26)}


def check_clear(model):
    """Samples every triangle of the model and lists what reaches into the opening."""
    hw, y0, y1, z0, z1 = CLEAR[model.name]
    bad = {}
    for p in model.parts:
        for f in p.bm.faces:
            q = [V(bm.B2R(v.co)) for v in f.verts]
            for i in range(1, len(q) - 1):
                a, b, c = q[0], q[i], q[i + 1]
                n = max(2, int(max((b - a).length, (c - a).length, (c - b).length) / 0.3))
                for u in range(n + 1):
                    for w in range(n + 1 - u):
                        r = a + (b - a) * (u / n) + (c - a) * (w / n)
                        if abs(r.x) < hw and y0 < r.y < y1 and z0 < r.z < z1:
                            bad.setdefault(p.suffix, []).append(tuple(round(e, 1) for e in r))
    print("CLEAR", model.name, "free" if not bad else {k: (len(v), "nearest", min(v, key=lambda e: abs(e[0])), "lowest", min(v, key=lambda e: e[1])) for k, v in bad.items()})


def finish_all():
    manifest = {"version": 1, "models": {}}
    layout_x = 0.0
    for model, info in ITEMS:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs, parts = [1e9] * 3, [-1e9] * 3, {}
        for p in model.parts:
            fix_normals(p)
            if p is model.parts[0] and model.name in CLEAR:
                check_clear(model)
            bmesh.ops.delete(p.bm, geom=[f for f in getattr(p, "buried", []) if f and f.is_valid], context="FACES_ONLY")
            for vert in p.bm.verts:
                if not vert.link_faces:
                    continue
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
            loose = [v for v in p.bm.verts if not v.link_faces]
            bmesh.ops.delete(p.bm, geom=loose, context="VERTS")
            smooth = p.extra.pop("smooth", False)
            obj = p.finish(empty)
            if smooth:
                for poly in obj.data.polygons:
                    poly.use_smooth = True
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "collide": p.collide, "fidelity": p.fidelity, "smooth": smooth,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons), **p.extra}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts}
        info.update(min=mins, max=maxs, parts=parts, empty=empty)
        empty.location = bm.R2B(layout_x - mins[0], 0, -400)
        layout_x += maxs[0] - mins[0] + 8
        tris = sum(v["tris"] for v in parts.values())
        size = [maxs[a] - mins[a] for a in range(3)]
        flags = []
        if tris > info["budget"]:
            flags.append(f"OVER BUDGET {info['budget']}")
        if len(parts) > 7:
            flags.append("TOO MANY PARTS")
        if any(v["tris"] == 0 for v in parts.values()):
            flags.append("EMPTY PART")
        for a, w in enumerate(info["want"]):
            got = maxs[1] if a == 1 else size[a]
            if abs(got - w) > max(0.15 * w, 0.25):
                flags.append(f"size {'WHD'[a]} {got:.1f} want {w}")
        print("ITEM", model.name, "x".join(f"{s:.1f}" for s in size), f"ymin {mins[1]:.1f}", "tris", tris,
              {k: v["tris"] for k, v in parts.items()}, " ".join(flags))
    return manifest


def export(manifest):
    models = os.path.join(ROOT, "models")
    with open(os.path.join(models, KIT + "_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    bpy.ops.export_scene.gltf(filepath=os.path.join(models, KIT + ".glb"), export_format="GLB", export_yup=True, export_apply=True,
                              use_selection=False)
    print("EXPORTED", os.path.join(models, KIT + ".glb"))


# previews ------------------------------------------------------------------------------------------
def lin(c, a=1.0):
    return tuple(bm.srgb_to_lin(q) for q in c) + (a,)


def dress_materials():
    for model, info in ITEMS:
        for p in model.parts:
            mat = p.obj.data.materials[0]
            mat.use_backface_culling = True  # like Roblox: shows wrong normals as holes
            b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Roughness"].default_value = 0.45 if p.material in ("Ice", "Metal", "Foil") else 0.85
            if p.material == "Neon":
                b.inputs["Base Color"].default_value = (0, 0, 0, 1)
                b.inputs["Emission Color"].default_value = lin(p.color)
                b.inputs["Emission Strength"].default_value = 1.6
            if p.transparency > 0:
                b.inputs["Alpha"].default_value = 1 - p.transparency
                mat.surface_render_method = "BLENDED"


def flat_mat(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = 0.95
    return mat


class Studio:
    def __init__(self):
        sc = self.sc = bpy.context.scene
        for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                sc.render.engine = e
                break
            except TypeError:
                pass
        sc.eevee.taa_render_samples = 12
        sc.view_settings.view_transform = "Standard"
        sc.render.image_settings.file_format = "PNG"
        w = self.world = bpy.data.worlds.new("Sea")
        sc.world = w
        w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        out, mix, lp = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeLightPath")
        self.amb, self.bg = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeBackground")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(self.amb.outputs[0], mix.inputs[1])
        nt.links.new(self.bg.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        sd = self.sun = bpy.data.lights.new("Sun", "SUN")
        sd.energy, sd.angle = 3.1, 0.05
        so = bpy.data.objects.new("Sun", sd)
        so.rotation_euler = (-bm.R2B(-0.55, 1.0, -0.75)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(so)
        self.cd = bpy.data.cameras.new("Cam")
        self.cd.clip_end = 3000
        self.cam = bpy.data.objects.new("Cam", self.cd)
        sc.collection.objects.link(self.cam)
        sc.camera = self.cam
        me = bpy.data.meshes.new("floor")
        t = bmesh.new()
        bmesh.ops.create_grid(t, x_segments=1, y_segments=1, size=600)
        t.to_mesh(me)
        self.floor = bpy.data.objects.new("floor", me)
        sc.collection.objects.link(self.floor)
        self.fmat = flat_mat("floor", (200, 200, 200))
        me.materials.append(self.fmat)
        # a 5-stud person made of blocks, for scale
        t = bmesh.new()
        for c, s in (((0, 0, 1), (1.9, 0.9, 2)), ((0, 0, 2.95), (1.9, 0.95, 1.9)), ((0, 0, 4.45), (1.1, 1.1, 1.1))):
            bmesh.ops.create_cube(t, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
        me = bpy.data.meshes.new("man")
        t.to_mesh(me)
        me.materials.append(flat_mat("man", (70, 120, 235)))
        self.man = bpy.data.objects.new("man", me)
        sc.collection.objects.link(self.man)
        self.show([])

    def zone(self, z):
        z = ZONES[z]
        self.bg.inputs[0].default_value = lin(z["water"])
        amb = [lerp(c, 235, 0.55) for c in z["water"]]
        self.amb.inputs[0].default_value = lin(amb)
        self.sun.energy, self.amb.inputs[1].default_value = z.get("light", (2.8, 0.7))
        self.sun.color = lin(z["sun"])[:3]
        next(n for n in self.fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = lin(z["floor"])

    def show(self, empties):
        for _, info in ITEMS:
            on = info["empty"] in empties
            for ch in info["empty"].children:
                ch.hide_render = not on

    def shoot(self, frm, to, lens, path, w, h):
        self.cam.location = bm.R2B(*frm)
        self.cam.rotation_euler = (bm.R2B(*to) - self.cam.location).to_track_quat("-Z", "Y").to_euler()
        self.cd.lens = lens
        self.sc.render.resolution_x, self.sc.render.resolution_y = w, h
        self.sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def portrait(self, info, path, yaw=-28, pitch=11, w=900, h=700, man=True, zoom=1.0):
        """One model alone, framed; yaw 0 = from the front (-Z), positive = from its +X side."""
        self.zone(info["zone"])
        self.show([info["empty"]])
        info["empty"].location = (0, 0, 0)
        mn, mx = info["min"], info["max"]
        self.man.hide_render = not man
        self.man.location = bm.R2B(mn[0] - 1.8 if yaw <= 0 else mx[0] + 1.8, 0, (mn[2] + mx[2]) / 2 - 1)
        c = V((mn[0] + mx[0]) / 2, mx[1] * 0.47, (mn[2] + mx[2]) / 2)
        y, p = math.radians(yaw), math.radians(pitch)
        d = V(math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p))
        right = V(math.cos(y), 0, math.sin(y))
        upv = right.cross(d)
        upv = upv if upv.y > 0 else -upv
        lens = 50
        th, tv = 36 / lens / 2, 36 / lens / 2 * h / w
        need = 0
        for ix in (mn[0], mx[0]):
            for iy in (0, mx[1]):
                for iz in (mn[2], mx[2]):
                    q = V(ix, iy, iz) - c
                    need = max(need, abs(q.dot(right)) / th + q.dot(d), abs(q.dot(upv)) / tv + q.dot(d))
        self.shoot(tuple(c + d * need * 1.02 / zoom), tuple(c), lens, path, w, h)


def contact(paths, cols, out, gap=6):
    """Glues equally big PNGs into one sheet."""
    import numpy as np
    ims = []
    for p in paths:
        im = bpy.data.images.load(p)
        a = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(a)
        ims.append(a.reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
    h, w = ims[0].shape[:2]
    rows = -(-len(ims) // cols)
    sheet = np.ones((rows * h + (rows - 1) * gap, cols * w + (cols - 1) * gap, 4), dtype=np.float32)
    for i, a in enumerate(ims):
        r, c = rows - 1 - i // cols, i % cols
        sheet[r * (h + gap):r * (h + gap) + h, c * (w + gap):c * (w + gap) + w] = a
    im = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw, im.file_format = out, "PNG"
    im.save()
    print("SHEET", out)


def quick_previews():
    st = Studio()
    dress_materials()
    os.makedirs(OUT, exist_ok=True)
    if "scenes" in ARGS:
        scenes(st, OUT, OPT.get("zone"))
        return
    views = [tuple(float(q) for q in v.split(":")) for v in OPT.get("views", "-28:11,35:14").split(",")]
    w, h = (int(q) for q in OPT.get("res", "800x640").split("x"))
    shots = []
    for model, info in ITEMS:
        for k, (yaw, pitch) in enumerate(views):
            p = os.path.join(OUT, f"_{model.name}_{k}.png")
            st.portrait(info, p, yaw, pitch, w, h, zoom=float(OPT.get("zoom", 1)))
            shots.append(p)
    contact(shots, int(OPT.get("cols", len(views) if len(ITEMS) < 3 else 2 * len(views))), os.path.join(OUT, OPT.get("name", "quick") + ".png"))


# where things stand in the three little scenes: (name, x, z, turn in degrees, size); the camera looks along +Z
SCENES = {
    "beach": ([("JungleFall", 8, 92, 0, 1), ("DragonSkull", 44, 36, -30, 1), ("DragonRibs", -48, 62, 28, 1), ("RuinGate", -4, 30, 8, 1), ("TikiHead", -20, 24, 16, 1), ("StoneTorch", -10, 17, 0, 1), ("StoneTorch", 7, 18, 0, 1),
               ("ExplorerCamp", -33, 9, 22, 1), ("TreeFern", -50, 26, 40, 1.05), ("TreeFern", 57, 36, 100, 1.1), ("TreeFern", 22, 62, 200, 1.0), ("TreeFern", -20, 72, 10, 1.15), ("TreeFern", 64, 12, 10, 0.85),
               ("FernBush", -15, 13, 0, 1), ("FernBush", 13, 14, 50, 0.9), ("FernBush", -48, 12, 80, 1.1), ("FernBush", 52, 14, 20, 1), ("AmberCluster", 18, 8, 0, 0.9), ("AmberCluster", -13, 42, 90, 1.2)],
              (0, 11, -46), (0, 13, 30), 27),
    "fossil": ([("SeaDinoSkeleton", 14, 22, -14, 1), ("AmmoniteFossil", -24, 20, 18, 1), ("AmberPillar", -8, 34, 0, 1.1), ("AmberPillar", 42, 40, 60, 1.25), ("DinoNest", -11, 5, 10, 1), ("AmmoniteFossil", 38, 62, -20, 1.4),
                ("Horsetail", -38, 34, 0, 1.1), ("Horsetail", -44, 26, 80, 0.9), ("Horsetail", 42, 24, 30, 1.0), ("Horsetail", 48, 14, 110, 0.8), ("Horsetail", 2, 58, 30, 1.3), ("Horsetail", -20, 60, 70, 1.4), ("Horsetail", 20, 66, 190, 1.1),
                ("TreeFern", -52, 50, 0, 1.2), ("TreeFern", 60, 50, 50, 1.2), ("FernBush", 25, 4, 0, 1), ("FernBush", -33, 9, 40, 1.1), ("FernBush", 5, 40, 10, 1), ("AmberCluster", 33, 11, 0, 0.8), ("SeaDinoSkeleton", -8, 88, 200, 1.2)],
               (2, 10, -32), (2, 9, 22), 27),
    "frost": ([("Iceberg", 34, 66, 0, 1), ("FrozenShip", -30, 44, 8, 1), ("IceArch", 12, 26, -8, 1), ("IceSpikes", -14, 14, 0, 0.9), ("IceSpikes", 44, 22, 90, 1), ("IceSpikes", -52, 22, 200, 1.1), ("SnowMound", -30, 10, 0, 1),
               ("SnowMound", 38, 6, 130, 0.9), ("SnowMound", 4, 58, 60, 1.2), ("IceArch", -22, 98, 20, 1.3), ("Iceberg", -72, 92, 30, 1.0), ("IceSpikes", 8, 70, 40, 1.2)],
              (-2, 10, -40), (0, 13, 30), 27),
}


def scenes(st, folder, only=None):
    done = []
    for zone, (spots, frm, to, lens) in SCENES.items():
        if only and zone != only:
            continue
        st.zone(zone)
        st.show([])
        temp = []
        for name, x, z, yaw, size in spots:
            info = next((i for m, i in ITEMS if m.name == name), None)
            if not info:
                continue
            e = bpy.data.objects.new("spot", None)
            st.sc.collection.objects.link(e)
            e.location, e.rotation_euler, e.scale = bm.R2B(x, 0, z), (0, 0, math.radians(yaw)), (size,) * 3
            temp.append(e)
            for ch in info["empty"].children:
                c = ch.copy()
                c.hide_render, c.parent = False, e
                st.sc.collection.objects.link(c)
                temp.append(c)
        st.man.hide_render = False
        st.man.location = bm.R2B(2, 0, 6)
        st.shoot(frm, to, lens, os.path.join(folder, f"{KIT}_Scene_{zone.title()}.png"), 1800, 1000)
        for o in reversed(temp):
            bpy.data.objects.remove(o, do_unlink=True)
        done.append(zone)
    print("SCENES", done)


def full_previews():
    """One sheet per zone (every piece alone, with its name and size) and one little scene per zone."""
    import tempfile
    st = Studio()
    dress_materials()
    cu = bpy.data.curves.new("label", "FONT")
    cu.size = 0.055
    lab = bpy.data.objects.new("label", cu)
    mat = flat_mat("label", (30, 30, 40))
    cu.materials.append(mat)
    lab.parent = st.cam
    st.sc.collection.objects.link(lab)
    lab.visible_shadow = False
    tmp = tempfile.mkdtemp(prefix="lostsea_a_")
    out = os.path.join(ROOT, "previews")
    w, h = 800, 640
    lab.location = (-0.36 * 2 + 0.03, -0.36 * 2 * h / w + 0.035, -2.0)
    for zone, z in ZONES.items():
        shots = []
        for model, info in ITEMS:
            if info["zone"] != zone:
                continue
            mn, mx = info["min"], info["max"]
            cu.body = f"{model.name}   {mx[0] - mn[0]:.0f} x {mx[1]:.0f} x {mx[2] - mn[2]:.0f}   {sum(p['tris'] for p in info['parts'].values())} tris"
            for k, (yaw, pitch) in enumerate(((-28, 11), (24, 5))):
                p = os.path.join(tmp, f"{model.name}_{k}.png")
                st.portrait(info, p, yaw, pitch, w, h)
                shots.append(p)
                info["empty"].location = (0, 0, 0)
        contact(shots, 4, os.path.join(out, f"{KIT}_{zone.title()}.png"))
    lab.hide_render = True
    scenes(st, out)
    # back to a tidy row for the .blend
    x = 0.0
    for _, info in ITEMS:
        info["empty"].location = bm.R2B(x - info["min"][0], 0, -400)
        x += info["max"][0] - info["min"][0] + 8
        for ch in info["empty"].children:
            ch.hide_render = False


def main():
    bm.clear_scene()
    build_all()
    manifest = finish_all()
    if QUICK:
        quick_previews()
        return
    export(manifest)
    full_previews()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", KIT + ".blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
