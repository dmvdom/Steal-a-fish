# Builds every Blender-made model for Steal a Fish, exports one GLB for Roblox, renders previews
# and saves a .blend you can open and tweak.
#
# Run (Blender doesn't need to be open):
#   blender --background --factory-startup --python build_models.py -- "<assets folder>"
#
# All geometry is written in ROBLOX coordinates (X right, Y up, -Z = towards the ocean) and
# converted to Blender's Z-up when vertices are created, so the glTF export (+Y up) lands in
# Roblox the right way round. 1 Blender unit = 1 stud.
#
# Each model is an Empty named after the model with one mesh child per colour, named
# "<Model>__<Part>". The Roblox side reads models_manifest.json for colours, materials and
# the bounding box of each model relative to its authored origin (bottom centre).
import bpy, bmesh, math, random, json, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DO_PREVIEW = "--no-preview" not in argv

TAU = math.pi * 2
rng = random.Random(7)


def R2B(x, y, z):
    return Vector((x, -z, y))


def B2R(v):
    return (v.x, v.z, -v.y)


def roty(x, z, a):
    c, s = math.cos(a), math.sin(a)
    return x * c + z * s, -x * s + z * c


def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------------------------------------------------------------------------------------------
# Model / part builders
# ---------------------------------------------------------------------------------------------
MODELS = []


class Model:
    def __init__(self, name, note=""):
        self.name, self.note, self.parts = name, note, []
        MODELS.append(self)

    def part(self, suffix, color, material="SmoothPlastic", transparency=0.0, collide=False, fidelity="Box", **extra):
        p = Part(self, suffix, color, material, transparency, collide, fidelity, extra)
        self.parts.append(p)
        return p


class Part:
    def __init__(self, model, suffix, color, material, transparency, collide, fidelity, extra):
        self.model, self.suffix = model, suffix
        self.color, self.material, self.transparency = color, material, transparency
        self.collide, self.fidelity, self.extra = collide, fidelity, extra
        self.bm = bmesh.new()
        self.closed = []  # faces of closed primitives; their normals get recalculated

    # -- raw geometry (Roblox coords)
    def v(self, x, y, z):
        return self.bm.verts.new(R2B(x, y, z))

    def vv(self, p):
        return self.bm.verts.new(R2B(p[0], p[1], p[2]))

    def f(self, verts):
        try:
            return self.bm.faces.new(verts)
        except ValueError:
            return None

    def dtri(self, a, b, c):
        """Double-sided triangle (separate verts per side, so both windings exist)."""
        self.f([self.vv(a), self.vv(b), self.vv(c)])
        self.f([self.vv(a), self.vv(c), self.vv(b)])

    def dquad(self, a, b, c, d):
        self.dtri(a, b, c)
        self.dtri(a, c, d)

    def _closed(self, faces):
        self.closed += [f for f in faces if f]

    # -- primitives
    def cbox(self, cx, y0, cz, sx, sy, sz, cut=0.12, bevel=0.06, rot=0.0):
        """Box with chamfered vertical edges and a bevelled top edge, bottom at y0."""
        hx, hz = sx / 2, sz / 2
        cut = max(0.02, min(cut, hx * 0.45, hz * 0.45))
        bevel = max(0.0, min(bevel, hx * 0.4, hz * 0.4, sy * 0.4))

        def ring(hx_, hz_, c_, y):
            pts = [(hx_ - c_, -hz_), (hx_, -hz_ + c_), (hx_, hz_ - c_), (hx_ - c_, hz_),
                   (-hx_ + c_, hz_), (-hx_, hz_ - c_), (-hx_, -hz_ + c_), (-hx_ + c_, -hz_)]
            out = []
            for px, pz in pts:
                rx, rz = roty(px, pz, rot)
                out.append(self.v(cx + rx, y, cz + rz))
            return out

        rings = [ring(hx, hz, cut, y0)]
        if bevel > 0:
            rings.append(ring(hx, hz, cut, y0 + sy - bevel))
            rings.append(ring(hx - bevel, hz - bevel, max(0.02, cut - bevel * 0.4), y0 + sy))
        else:
            rings.append(ring(hx, hz, cut, y0 + sy))
        faces = []
        for a, b in zip(rings[:-1], rings[1:]):
            n = len(a)
            for i in range(n):
                faces.append(self.f([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]))
        faces.append(self.f(list(reversed(rings[0]))))
        faces.append(self.f(rings[-1]))
        self._closed(faces)

    def cyl(self, p0, p1, r0, r1, segs=8, phase=0.0, caps=True):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        a = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        u = d.cross(a).normalized()
        w = d.cross(u).normalized()
        ra, rb = [], []
        for i in range(segs):
            t = phase + TAU * i / segs
            off = u * math.cos(t) + w * math.sin(t)
            ra.append(self.vv(p0 + off * r0))
            rb.append(self.vv(p1 + off * r1))
        faces = [self.f([ra[i], ra[(i + 1) % segs], rb[(i + 1) % segs], rb[i]]) for i in range(segs)]
        if caps:
            faces.append(self.f(list(reversed(ra))))
            faces.append(self.f(rb))
        self._closed(faces)

    def ico(self, c, r, subdiv=1, scale=(1, 1, 1), jitter=0.0, rot=0.0):
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
        mp = {}
        for vert in tmp.verts:
            x, y, z = vert.co
            j = 1 + rng.uniform(-jitter, jitter)
            lx, ly, lz = x * scale[0] * r * j, y * scale[1] * r * j, z * scale[2] * r * j
            lx, lz = roty(lx, lz, rot)
            mp[vert] = self.v(c[0] + lx, c[1] + ly, c[2] + lz)
        faces = [self.f([mp[q] for q in face.verts]) for face in tmp.faces]
        tmp.free()
        self._closed(faces)

    def tube(self, pts, radii, segs=6, loop=False, up=None, caps=True, phase=0.0):
        pts = [Vector(p) for p in pts]
        n = len(pts)
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * n
        tans = []
        for i in range(n):
            if loop:
                t = pts[(i + 1) % n] - pts[(i - 1) % n]
            elif i == 0:
                t = pts[1] - pts[0]
            elif i == n - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            tans.append(t.normalized())
        nrm = Vector(up) if up else (Vector((0, 1, 0)) if abs(tans[0].y) < 0.9 else Vector((1, 0, 0)))
        rings = []
        for i in range(n):
            t = tans[i]
            nrm = nrm - t * nrm.dot(t)
            if nrm.length < 1e-6:
                nrm = t.orthogonal()
            nrm.normalize()
            b = t.cross(nrm)
            ring = []
            for k in range(segs):
                a = phase + TAU * k / segs
                ring.append(self.vv(pts[i] + (nrm * math.cos(a) + b * math.sin(a)) * radii[i]))
            rings.append(ring)
        faces = []
        last = n if loop else n - 1
        for i in range(last):
            a, b = rings[i], rings[(i + 1) % n]
            for k in range(segs):
                faces.append(self.f([a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]]))
        if caps and not loop:
            faces.append(self.f(list(reversed(rings[0]))))
            faces.append(self.f(rings[-1]))
        self._closed(faces)

    # -- finish
    def finish(self, parent):
        if self.closed:
            bmesh.ops.recalc_face_normals(self.bm, faces=[f for f in self.closed if f.is_valid])
        name = f"{self.model.name}__{self.suffix}"
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for poly in me.polygons:
            poly.use_smooth = False
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        mat = bpy.data.materials.get("M_" + name) or bpy.data.materials.new("M_" + name)
        lin = [srgb_to_lin(c) for c in self.color]
        mat.diffuse_color = (lin[0], lin[1], lin[2], 1.0)
        try:
            mat.use_nodes = True
        except Exception:
            pass
        if mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    node.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
                    node.inputs["Roughness"].default_value = 0.7
        me.materials.append(mat)
        self.obj = obj
        return obj


# ---------------------------------------------------------------------------------------------
# Shared shapes
# ---------------------------------------------------------------------------------------------
def periodic_jitter(n, amount, seed):
    r = random.Random(seed)
    return [[r.uniform(-amount, amount) for _ in range(n)] for _ in range(n)]


def heightfield(part, size, n, hfun, zjit=0.0, xyjit=0.0, seed=1, y_off=0.0):
    """Tileable heightfield: edges line up with the next tile because hfun is periodic in u,v."""
    half = size / 2
    J = periodic_jitter(n, zjit, seed)
    r = random.Random(seed + 99)
    grid = []
    for i in range(n + 1):
        row = []
        for j in range(n + 1):
            u, v = i / n, j / n
            x, z = -half + size * u, -half + size * v
            if 0 < i < n and 0 < j < n and xyjit > 0:
                x += r.uniform(-xyjit, xyjit) * size / n
                z += r.uniform(-xyjit, xyjit) * size / n
            y = hfun(u % 1.0, v % 1.0) + J[i % n][j % n] + y_off
            row.append((x, y, z))
        grid.append(row)
    verts = [[part.v(*p) for p in row] for row in grid]
    tris = []
    for i in range(n):
        for j in range(n):
            v00, v01, v11, v10 = verts[i][j], verts[i][j + 1], verts[i + 1][j + 1], verts[i + 1][j]
            if (i + j) % 2 == 0:
                tris += [(v00, v01, v11), (v00, v11, v10)]
            else:
                tris += [(v00, v01, v10), (v01, v11, v10)]
    for t in tris:
        part.f(list(t))
    return grid


def scallop_shell(part, center, tangent, normal, size=0.85):
    """A ribbed scallop shell sheet (double-sided) standing on a wall."""
    up = Vector((0, 1, 0))
    c = Vector(center)
    t, n = Vector(tangent).normalized(), Vector(normal).normalized()

    def P(sx, sy, d):
        return c + t * (sx * size) + up * (sy * size) + n * d

    K = 14
    hinge = P(0, -0.55, 0.06)
    inner, outer = [], []
    for k in range(K + 1):
        a = math.radians(15 + 150 * k / K)
        rib = 1.0 if k % 2 == 0 else 0.9
        inner.append(P(0.5 * math.cos(a), -0.55 + 0.5 * math.sin(a), 0.22 + (0.03 if k % 2 == 0 else 0)))
        outer.append(P(rib * math.cos(a), -0.55 + rib * math.sin(a), 0.08 + (0.04 if k % 2 == 0 else 0)))
    for k in range(K):
        part.dtri(hinge, inner[k], inner[k + 1])
        part.dquad(inner[k], outer[k], outer[k + 1], inner[k + 1])
    # little hinge "ears"
    part.dquad(P(-0.3, -0.62, 0.05), P(0.3, -0.62, 0.05), P(0.22, -0.4, 0.1), P(-0.22, -0.4, 0.1))


def rope_loop(part, hx, hz, y, corner, r_lo=0.15, r_hi=0.19, step=0.22):
    """Twisted-looking rope around a rounded rectangle (alternating radius bumps)."""
    pts = []
    sides = [((hx - corner, -hz), (-hx + corner, -hz)), ((-hx, -hz + corner), (-hx, hz - corner)),
             ((-hx + corner, hz), (hx - corner, hz)), ((hx, hz - corner), (hx, -hz + corner))]
    centers = [(-hx + corner, -hz + corner), (-hx + corner, hz - corner), (hx - corner, hz - corner), (hx - corner, -hz + corner)]
    start_ang = [math.pi * 1.5, math.pi, math.pi * 0.5, 0.0]
    for s in range(4):
        (x0, z0), (x1, z1) = sides[s]
        L = math.hypot(x1 - x0, z1 - z0)
        k = max(1, int(L / step))
        for i in range(k):
            tt = i / k
            pts.append((x0 + (x1 - x0) * tt, y, z0 + (z1 - z0) * tt))
        cx, cz = centers[s]
        for i in range(4):
            a = start_ang[s] - (math.pi / 2) * i / 4
            pts.append((cx + corner * math.cos(a), y, cz + corner * math.sin(a)))
    radii = [r_hi if i % 2 == 0 else r_lo for i in range(len(pts))]
    part.tube(pts, radii, segs=6, loop=True, up=(0, 1, 0))


# ---------------------------------------------------------------------------------------------
# 1. Sand tile (90 x 90): dunes + sand ripples, faceted
# ---------------------------------------------------------------------------------------------
def build_sand():
    m = Model("SandTile", "Tileable 90x90 beach / sea floor surface. Scale X/Z to the area.")
    p = m.part("Sand", (240, 220, 165), "Sand")

    def h(u, v):
        dune = 0.16 * math.sin(TAU * (u + 2 * v)) * math.cos(TAU * (2 * u - v))
        warp = 0.9 * math.sin(TAU * (2 * u - v))
        ripple = ((math.sin(TAU * (5 * u + 3 * v) + warp) + 1) / 2) ** 3
        return 0.3 + dune + 0.24 * ripple

    heightfield(p, 90, 30, h, zjit=0.04, xyjit=0.28, seed=11)


# ---------------------------------------------------------------------------------------------
# 2. Water tile (120 x 120): cartoon waves, white foam caps on the crests, flat underside
# ---------------------------------------------------------------------------------------------
def build_water():
    m = Model("WaterTile", "Tileable 120x120 ocean surface centred on the water line. Foam = crest caps.")
    water = m.part("Water", (40, 160, 215), "Glass", transparency=0.45)
    foam = m.part("Foam", (245, 252, 255), "SmoothPlastic", transparency=0.1)

    def sharp(theta):
        return (((math.sin(theta) + 1) / 2) ** 1.6) * 2 - 0.8

    def h(u, v):
        return (0.30 * sharp(TAU * (2 * u + v))
                + 0.18 * sharp(TAU * (-u + 3 * v) + 1.3)
                + 0.08 * math.sin(TAU * (5 * u - 2 * v) + 0.7))

    grid = heightfield(water, 120, 40, h, zjit=0.03, xyjit=0.3, seed=21)
    n = 40
    # foam caps: copy crest triangles a little higher
    for i in range(n):
        for j in range(n):
            q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
            tris = [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if (i + j) % 2 == 0 else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
            for t in tris:
                if sum(p[1] for p in t) / 3 > 0.36:
                    foam.f([foam.v(p[0], p[1] + 0.07, p[2]) for p in t])
    # flat underside so the surface is visible from below the water
    y = -0.85
    a, b, c, d = water.v(-60, y, -60), water.v(60, y, -60), water.v(60, y, 60), water.v(-60, y, 60)
    water.f([a, b, c, d])


# ---------------------------------------------------------------------------------------------
# 3. Shore foam strip (60 long): scalloped edge facing the sea (-Z) + foam bubbles
# ---------------------------------------------------------------------------------------------
def build_shore_foam():
    m = Model("ShoreFoam", "Tileable along X every 60 studs. Scallops point to -Z (the sea).")
    p = m.part("Foam", (248, 253, 255), "SmoothPlastic", transparency=0.15)
    rows = []
    N = 120
    for i in range(N + 1):
        x = -30 + 60 * i / N
        cell = ((x + 30) % 10) - 5
        d = math.sqrt(max(0.0, 1 - (cell / 5) ** 2))
        z_sea = -0.8 - 1.7 * d
        z_mid = -0.2 - 0.9 * d
        z_shore = 1.2 + 0.25 * math.sin(TAU * (x + 30) / 20)
        rows.append([(x, 0.16, z_sea), (x, 0.32, z_mid), (x, 0.12, z_shore)])
    vs = [[p.v(*q) for q in r] for r in rows]
    for i in range(N):
        for k in range(2):
            p.f([vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]])
    r = random.Random(5)
    for _ in range(16):
        p.ico((r.uniform(-28, 28), 0.2, r.uniform(-2.6, 0.6)), r.uniform(0.18, 0.42), 1, scale=(1, 0.45, 1))


# ---------------------------------------------------------------------------------------------
# 4. Palm trees
# ---------------------------------------------------------------------------------------------
def bezier(p0, c, p2, t):
    return p0 * (1 - t) ** 2 + c * (2 * (1 - t) * t) + p2 * (t * t)


def palm_trunk(trunk, base, top, ctrl, segs, r0, r1, sides=7):
    base, top, ctrl = Vector(base), Vector(top), Vector(ctrl)
    rings = []  # (point, radius, phase)
    rings.append((base, r0 * 1.45, 0.0))
    rings.append((bezier(base, ctrl, top, 0.02), r0 * 1.05, 0.0))
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        r = r0 + (r1 - r0) * t0
        ph = i * 0.45
        rings.append((bezier(base, ctrl, top, max(t0, 0.025)), r * 0.82, ph))
        rings.append((bezier(base, ctrl, top, t1 - 0.012), r * 1.12, ph))
    rings.append((top, r1 * 0.8, segs * 0.45))
    # build rings perpendicular to the curve
    verts = []
    nrm = Vector((1, 0, 0))
    for idx, (pt, rad, ph) in enumerate(rings):
        if idx + 1 < len(rings):
            t = (rings[idx + 1][0] - pt)
        else:
            t = (pt - rings[idx - 1][0])
        if t.length < 1e-5:
            t = (top - base)
        t.normalize()
        nrm = nrm - t * nrm.dot(t)
        if nrm.length < 1e-6:
            nrm = t.orthogonal()
        nrm.normalize()
        b = t.cross(nrm)
        verts.append([trunk.vv(pt + (nrm * math.cos(ph + TAU * k / sides) + b * math.sin(ph + TAU * k / sides)) * rad) for k in range(sides)])
    faces = []
    for a, b in zip(verts[:-1], verts[1:]):
        for k in range(sides):
            faces.append(trunk.f([a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]]))
    faces.append(trunk.f(list(reversed(verts[0]))))
    faces.append(trunk.f(verts[-1]))
    trunk._closed(faces)
    return top


def frond(part, origin, ang, length, rise, droop, width, segs=10, fold=0.35, twist=0.0):
    o = Vector(origin)
    hdir = Vector((math.cos(ang), 0, math.sin(ang)))
    side = Vector((-math.sin(ang), 0, math.cos(ang)))
    mids, lefts, rights = [], [], []
    for j in range(segs + 1):
        t = j / segs
        y = rise * math.sin(math.pi * t * 0.8) - droop * t * t
        mid = o + hdir * (length * t) + Vector((0, y, 0))
        w = width * max(0.0, math.sin(math.pi * t)) ** 0.6
        if j % 2 == 1:
            w *= 0.5  # zig-zag leaflets
        dropL = fold * w + twist * t
        dropR = fold * w - twist * t
        lefts.append(mid - side * w - Vector((0, dropL, 0)) + hdir * (0.25 * w))
        rights.append(mid + side * w - Vector((0, dropR, 0)) + hdir * (0.25 * w))
        mids.append(mid)
    for j in range(segs):
        part.dquad(mids[j], lefts[j], lefts[j + 1], mids[j + 1])
        part.dquad(mids[j], mids[j + 1], rights[j + 1], rights[j])


def palm_crown(model, light, dark, coco, top, n_upper, n_lower, size=1.0, seed=0):
    r = random.Random(seed)
    top = Vector(top)
    dark.ico(top + Vector((0, 0.1, 0)), 0.75 * size, 1, scale=(1, 0.8, 1), jitter=0.08)
    base_ang = r.uniform(0, TAU)
    for k in range(n_upper):
        a = base_ang + TAU * k / n_upper + r.uniform(-0.15, 0.15)
        frond(light, top + Vector((0, 0.35 * size, 0)), a, r.uniform(6.5, 7.8) * size, 1.5 * size, r.uniform(1.6, 2.4) * size,
              1.55 * size, twist=r.uniform(-0.25, 0.25))
    for k in range(n_lower):
        a = base_ang + TAU * (k + 0.5) / n_lower + r.uniform(-0.15, 0.15)
        frond(dark, top, a, r.uniform(7.5, 8.8) * size, 0.7 * size, r.uniform(3.0, 3.8) * size, 1.7 * size,
              twist=r.uniform(-0.3, 0.3))
    for k in range(3):
        a = base_ang + TAU * k / 3 + 0.4
        coco.ico(top + Vector((math.cos(a) * 0.6 * size, -0.75 * size, math.sin(a) * 0.6 * size)), 0.5 * size, 1,
                 scale=(1, 1.1, 1), jitter=0.07)


def palm_parts(name, note):
    m = Model(name, note)
    trunk = m.part("Trunk", (165, 115, 65), "Wood", collide=True, fidelity="Hull")
    light = m.part("LeavesLight", (120, 210, 75), "SmoothPlastic")
    dark = m.part("LeavesDark", (50, 150, 65), "SmoothPlastic")
    coco = m.part("Coconuts", (110, 72, 40), "SmoothPlastic")
    mound = m.part("Mound", (240, 220, 165), "Sand")
    return m, trunk, light, dark, coco, mound


def sand_mound(mound, cx, cz, radius, seed):
    r = random.Random(seed)
    n = 11
    outer = [mound.v(cx + math.cos(TAU * k / n) * radius * r.uniform(0.85, 1.1), 0.02, cz + math.sin(TAU * k / n) * radius * r.uniform(0.85, 1.1)) for k in range(n)]
    inner = [mound.v(cx + math.cos(TAU * (k + 0.5) / n) * radius * 0.5, r.uniform(0.35, 0.5), cz + math.sin(TAU * (k + 0.5) / n) * radius * 0.5) for k in range(n)]
    top = mound.v(cx, 0.6, cz)
    bottom = mound.v(cx, 0.0, cz)
    faces = []
    for k in range(n):
        k1 = (k + 1) % n
        faces.append(mound.f([outer[k], outer[k1], inner[k]]))
        faces.append(mound.f([inner[k], outer[k1], inner[k1]]))
        faces.append(mound.f([inner[k], inner[k1], top]))
        faces.append(mound.f([outer[k1], outer[k], bottom]))
    mound._closed(faces)


def build_palms():
    # tall, gently curved
    m, trunk, light, dark, coco, mound = palm_parts("PalmTall", "Tall curved palm, ~20 studs.")
    top = palm_trunk(trunk, (0, 0, 0), (2.2, 19, 1.0), (-0.6, 10, 0.2), 10, 1.0, 0.65)
    palm_crown(m, light, dark, coco, top, 5, 5, 1.05, seed=1)
    sand_mound(mound, 0, 0, 2.6, 1)

    # classic beach lean
    m, trunk, light, dark, coco, mound = palm_parts("PalmLean", "Strongly leaning beach palm, ~15 studs.")
    top = palm_trunk(trunk, (0, 0, 0), (6.5, 14.5, -0.5), (4.5, 4.0, 0.0), 9, 1.05, 0.62)
    palm_crown(m, light, dark, coco, top, 4, 5, 1.0, seed=2)
    sand_mound(mound, 0.3, 0, 2.6, 2)

    # twin trunks from one base
    m, trunk, light, dark, coco, mound = palm_parts("PalmTwin", "Two trunks from one sandy base.")
    t1 = palm_trunk(trunk, (-0.6, 0, 0), (-4.0, 16.5, 0.8), (-0.8, 8, 0.4), 9, 0.95, 0.6)
    t2 = palm_trunk(trunk, (0.6, 0, 0.2), (3.6, 12.0, -1.2), (2.5, 4.5, 0.0), 7, 0.9, 0.58)
    palm_crown(m, light, dark, coco, t1, 4, 4, 0.95, seed=3)
    palm_crown(m, light, dark, coco, t2, 4, 4, 0.85, seed=4)
    sand_mound(mound, 0, 0.1, 3.0, 3)

    # short and chunky (cute)
    m, trunk, light, dark, coco, mound = palm_parts("PalmShort", "Short chunky palm, ~8 studs.")
    top = palm_trunk(trunk, (0, 0, 0), (0.8, 7.2, 0.3), (0.4, 3.6, 0.0), 5, 1.25, 0.95)
    palm_crown(m, light, dark, coco, top, 4, 4, 0.9, seed=5)
    sand_mound(mound, 0, 0, 2.6, 4)


# ---------------------------------------------------------------------------------------------
# 5. Hatchery tank stand (8 x 8, 3.25 tall): plank cabinet, rope band, scallop shells
#    Parts are named Base / BaseTrim so the game code keeps working.
# ---------------------------------------------------------------------------------------------
def build_tank_stand():
    m = Model("TankStand", "Stand under each hatchery tank. Origin = floor, top of trim at y 3.25.")
    wood = m.part("Base", (130, 90, 55), "Wood", collide=True)
    trim = m.part("BaseTrim", (60, 150, 255), "SmoothPlastic", collide=True, accent=True)
    rope = m.part("Rope", (225, 200, 140), "Fabric")
    shell = m.part("Shell", (255, 165, 160), "SmoothPlastic")
    r = random.Random(8)
    for sx in (-1, 1):
        for sz in (-1, 1):
            wood.cbox(sx * 3.2, 0, sz * 3.2, 1.3, 0.4, 1.3, cut=0.3, bevel=0.1)
            wood.cbox(sx * 3.45, 0.35, sz * 3.45, 1.0, 2.45, 1.0, cut=0.22, bevel=0.1)
    wood.cbox(0, 0.4, 0, 7.2, 2.35, 7.2, cut=0.3, bevel=0.0)
    for side in range(4):
        rot = side * math.pi / 2
        for k in range(5):
            u = -2.9 + 1.16 * (k + 0.5)
            px, pz = roty(u, -3.725, rot)
            top = 2.75 - r.uniform(0.0, 0.12)
            wood.cbox(px, 0.45, pz, 1.06, top - 0.45, 0.25, cut=0.05, bevel=0.05, rot=rot)
    trim.cbox(0, 2.75, 0, 8.4, 0.5, 8.4, cut=0.45, bevel=0.12)
    trim.cbox(0, 0.36, 0, 7.95, 0.24, 7.95, cut=0.35, bevel=0.04)
    rope_loop(rope, 4.1, 4.1, 1.6, 0.25)
    for side in range(4):
        rot = side * math.pi / 2
        nx, nz = roty(0, -1, rot)
        tx, tz = roty(1, 0, rot)
        scallop_shell(shell, (nx * 4.2, 1.62, nz * 4.2), (tx, 0, tz), (nx, 0, nz), size=0.8)


# ---------------------------------------------------------------------------------------------
# 6. Big Tank stand (52 x 18.5, 3.25 tall): ship-hull planks, brass portholes on the front (-Z)
# ---------------------------------------------------------------------------------------------
def build_big_stand():
    m = Model("BigStand", "Stand under the Big Tank. Portholes on the -Z (front) face.")
    wood = m.part("Stand", (130, 90, 55), "Wood", collide=True)
    trim = m.part("StandTrim", (60, 150, 255), "SmoothPlastic", collide=True, accent=True)
    rope = m.part("Rope", (225, 200, 140), "Fabric")
    brass = m.part("Brass", (240, 190, 70), "Metal")
    glass = m.part("Glass", (120, 215, 255), "Glass", transparency=0.15)
    r = random.Random(9)
    HX, HZ = 26.0, 9.25
    for x in (-23, 0, 23):
        for sz in (-1, 1):
            wood.cbox(x, 0, sz * 8.0, 1.6, 0.4, 1.4, cut=0.35, bevel=0.1)
    wood.cbox(0, 0.4, 0, 51.2, 2.35, 17.7, cut=0.3, bevel=0.0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            wood.cbox(sx * (HX - 0.5), 0.35, sz * (HZ - 0.5), 1.0, 2.45, 1.0, cut=0.22, bevel=0.1)
    # hull strakes along X on the front and back
    rows = [(0.45, 1.22), (1.27, 2.0), (2.05, 2.75)]
    for sz in (-1, 1):
        for ri, (y0, y1) in enumerate(rows):
            x = -25.0 + (ri * 2.3) % 4.6
            if x > -25.0:
                wood.cbox((-25.0 + x) / 2, y0, sz * 8.975, x + 25.0 - 0.08, y1 - y0, 0.25, cut=0.05, bevel=0.05)
            while x < 25.0:
                L = min(r.uniform(5.0, 9.0), 25.0 - x)
                wood.cbox(x + L / 2, y0, sz * 8.975, L - 0.08, y1 - y0, 0.25, cut=0.05, bevel=0.05)
                x += L
    # vertical planks on the ends
    for sx in (-1, 1):
        k = 0
        z = -8.25
        while z < 8.25 - 0.01:
            w = min(1.1, 8.25 - z)
            top = 2.75 - r.uniform(0.0, 0.1)
            wood.cbox(sx * 25.725, 0.45, z + w / 2, 0.25, top - 0.45, w - 0.08, cut=0.05, bevel=0.05)
            z += w
            k += 1
    trim.cbox(0, 2.75, 0, 52.6, 0.5, 19.1, cut=0.5, bevel=0.12)
    trim.cbox(0, 0.36, 0, 52.0, 0.24, 18.6, cut=0.35, bevel=0.04)
    rope_loop(rope, HX + 0.15, HZ + 0.15, 2.5, 0.25, r_lo=0.15, r_hi=0.2, step=0.3)
    # portholes along the front (-Z)
    zf = -9.1
    for x in (-20, -12, -4, 4, 12, 20):
        ring = [(x + 0.75 * math.cos(TAU * k / 14), 1.55 + 0.75 * math.sin(TAU * k / 14), zf - 0.12) for k in range(14)]
        brass.tube(ring, 0.16, segs=6, loop=True, up=(0, 0, -1))
        glass.cyl((x, 1.55, zf + 0.02), (x, 1.55, zf - 0.1), 0.66, 0.66, segs=14)
        for k in range(4):  # bolts
            a = TAU * k / 4 + math.pi / 4
            brass.ico((x + 1.02 * math.cos(a), 1.55 + 1.02 * math.sin(a), zf - 0.08), 0.1, 0)


# ---------------------------------------------------------------------------------------------
# 7. Sell stand: fish market stall. Customer side faces -X. Origin = counter bottom centre.
# ---------------------------------------------------------------------------------------------
def fish_shape(part, eyes, c, length, height, width, head_dir=(-1, 0, 0), up=(0, 1, 0), seed=0):
    """Low-poly cartoon fish: squashed body, fan tail, top fin, eyes on both sides."""
    c = Vector(c)
    fwd = Vector(head_dir).normalized()
    upv = Vector(up).normalized()
    side = fwd.cross(upv).normalized()
    # body: icosphere stretched along fwd
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
    mp = {}
    for vert in tmp.verts:
        x, y, z = vert.co
        pos = c + fwd * (x * length / 2) + upv * (z * height / 2) + side * (y * width / 2)
        mp[vert] = part.vv(pos)
    part._closed([part.f([mp[q] for q in f.verts]) for f in tmp.faces])
    tmp.free()
    # tail: closed wedge behind the body
    tb = c - fwd * (length * 0.42)
    tt = c - fwd * (length * 0.85)
    th = height * 0.75
    w = width * 0.18
    pts = [tb, tt + upv * th, tt - upv * th]
    A = [part.vv(p + side * w * (0.4 if i else 1.0)) for i, p in enumerate(pts)]
    B = [part.vv(p - side * w * (0.4 if i else 1.0)) for i, p in enumerate(pts)]
    faces = [part.f(A), part.f(list(reversed(B)))]
    for i in range(3):
        j = (i + 1) % 3
        faces.append(part.f([A[i], B[i], B[j], A[j]]))
    part._closed(faces)
    # top fin
    f0, f1, f2 = c + upv * (height * 0.45) + fwd * (length * 0.15), c + upv * (height * 0.45) - fwd * (length * 0.25), c + upv * (height * 0.8) - fwd * (length * 0.2)
    part.dtri(f0, f1, f2)
    for s in (-1, 1):
        eyes.ico(c + fwd * (length * 0.3) + upv * (height * 0.12) + side * (s * width * 0.42), max(0.07, height * 0.12), 1)


def build_sell_stand():
    m = Model("SellStand", "Fish market stall. Customer side is -X. Origin = counter bottom centre.")
    wood = m.part("Wood", (140, 95, 58), "Wood", collide=True)
    top = m.part("Top", (255, 205, 60), "SmoothPlastic", collide=True)
    bamboo = m.part("Bamboo", (215, 185, 110), "Wood")
    red = m.part("AwningRed", (240, 70, 70), "Fabric")
    white = m.part("AwningWhite", (250, 250, 250), "Fabric")
    board = m.part("SignBoard", (30, 110, 50), "SmoothPlastic")
    fishTop = m.part("FishTop", (255, 140, 50), "SmoothPlastic")
    dark = m.part("Dark", (25, 25, 35), "SmoothPlastic")
    ice = m.part("Ice", (205, 240, 255), "Ice")
    fishA = m.part("FishA", (255, 140, 60), "SmoothPlastic")
    fishB = m.part("FishB", (80, 170, 255), "SmoothPlastic")
    fishC = m.part("FishC", (255, 215, 80), "SmoothPlastic")
    gold = m.part("Gold", (255, 200, 50), "Metal")
    r = random.Random(12)

    # counter
    wood.cbox(0, 0, 0, 4.3, 0.35, 9.3, cut=0.15, bevel=0.06)
    wood.cbox(0, 0.35, 0, 3.7, 3.15, 8.7, cut=0.2, bevel=0.0)
    for k in range(8):
        z = -4.25 + 8.5 * (k + 0.5) / 8
        h = 3.5 - r.uniform(0, 0.1) - 0.35
        wood.cbox(-1.975, 0.35, z, 0.25, h, 8.5 / 8 - 0.09, cut=0.05, bevel=0.05)
    for sz in (-1, 1):
        for k in range(3):
            x = -1.6 + 3.2 * (k + 0.5) / 3
            wood.cbox(x, 0.35, sz * 4.475, 3.2 / 3 - 0.09, 3.1, 0.25, cut=0.05, bevel=0.05)
    top.cbox(0, 3.5, 0, 4.8, 0.4, 9.8, cut=0.3, bevel=0.1)

    # bamboo posts (front ones shorter so the awning slopes towards the customer)
    def bamboo_post(x, z, y0, y1):
        y = y0
        while y < y1 - 0.05:
            seg = min(1.2, y1 - y)
            bamboo.cyl((x, y, z), (x, y + seg, z), 0.22, 0.2, segs=8, phase=r.uniform(0, 1))
            bamboo.cyl((x, y + seg - 0.08, z), (x, y + seg + 0.06, z), 0.27, 0.27, segs=8)
            y += seg
    for sz in (-1, 1):
        bamboo_post(-2.2, sz * 4.6, 3.9, 8.45)
        bamboo_post(2.2, sz * 4.6, 3.9, 10.55)
    # awning frame
    wood.cyl((-2.2, 8.45, -4.9), (-2.2, 8.45, 4.9), 0.16, 0.16, segs=6)
    wood.cyl((2.2, 10.5, -4.9), (2.2, 10.5, 4.9), 0.16, 0.16, segs=6)

    # striped awning: back-top (x 2.6, y 10.7) down to the front (x -3.0, y 8.45)
    stripes = 8
    Z0, Z1 = -5.2, 5.2
    for s in range(stripes):
        part = red if s % 2 == 0 else white
        za, zb = Z0 + (Z1 - Z0) * s / stripes, Z0 + (Z1 - Z0) * (s + 1) / stripes
        nu, nv = 6, 3

        def P(u, v):
            x = 2.6 - 5.6 * u
            y = 10.75 - 2.3 * u - 0.18 * math.sin(math.pi * u) + 0.12 * math.sin(math.pi * v)
            return Vector((x, y, za + (zb - za) * v))
        for i in range(nu):
            for j in range(nv):
                part.dquad(P(i / nu, j / nv), P(i / nu, (j + 1) / nv), P((i + 1) / nu, (j + 1) / nv), P((i + 1) / nu, j / nv))
        # scalloped valance hanging at the front
        edge = [P(1, j / 6) for j in range(7)]
        drop = [0.3 + 0.45 * math.sqrt(max(0, 1 - (2 * (j / 6) - 1) ** 2)) for j in range(7)]
        low = [Vector((e.x - 0.08, e.y - d, e.z)) for e, d in zip(edge, drop)]
        for j in range(6):
            part.dquad(edge[j], edge[j + 1], low[j + 1], low[j])

    # sign board above the back of the awning, facing -X, with a wooden frame
    board.cbox(2.45, 10.9, 0, 0.3, 2.5, 7.2, cut=0.05, bevel=0.04)
    wood.cbox(2.45, 13.35, 0, 0.5, 0.32, 7.8, cut=0.1, bevel=0.06)
    wood.cbox(2.45, 10.68, 0, 0.5, 0.32, 7.8, cut=0.1, bevel=0.06)
    for sz in (-1, 1):
        wood.cbox(2.45, 10.68, sz * 3.75, 0.5, 2.99, 0.3, cut=0.08, bevel=0.06)
        wood.cbox(2.45, 10.2, sz * 3.0, 0.26, 0.55, 0.26, cut=0.05, bevel=0.0)
    # big cartoon fish on top of the sign
    fish_shape(fishTop, dark, (2.45, 14.35, -0.3), 3.2, 1.5, 0.45, head_dir=(0, 0, -1), up=(0, 1, 0))
    # bubbles above the fish
    for k, (dz, dy, rr) in enumerate([(-2.0, 0.6, 0.22), (-2.4, 1.2, 0.16), (-2.2, 1.7, 0.11)]):
        ice.ico((2.45, 14.35 + dy, dz), rr, 1)

    # ice bed with fish on the counter
    ice.cbox(-0.2, 3.9, -0.9, 2.9, 0.22, 5.8, cut=0.3, bevel=0.06)
    for _ in range(22):
        ice.ico((r.uniform(-1.5, 1.1), 4.12, r.uniform(-3.6, 1.8)), r.uniform(0.22, 0.38), 0, jitter=0.15, rot=r.uniform(0, 6))
    for part, z in ((fishA, -2.7), (fishB, -0.95), (fishC, 0.85)):
        fish_shape(part, dark, (-0.2, 4.45, z), 2.2, 0.6, 0.95, head_dir=(-1, 0, r.uniform(-0.15, 0.15)), up=(0, 1, 0))
    # coin stacks
    for (cx, cz, n) in ((0.9, 3.4, 6), (0.2, 3.9, 4), (1.2, 4.1, 3)):
        for k in range(n):
            ox, oz = r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05)
            gold.cyl((cx + ox, 3.9 + k * 0.13, cz + oz), (cx + ox, 3.9 + k * 0.13 + 0.11, cz + oz), 0.34, 0.34, segs=10)
    for _ in range(3):
        a = r.uniform(0, 1)
        gx, gz = r.uniform(-1.4, 1.4), r.uniform(2.6, 4.2)
        gold.cyl((gx, 3.91, gz), (gx, 4.0, gz), 0.3, 0.3, segs=10, phase=a)


# ---------------------------------------------------------------------------------------------
# 8. Beach / sea floor decor: starfish and conch shells
# ---------------------------------------------------------------------------------------------
def build_starfish():
    m = Model("Starfish", "Puffy starfish lying on the sand.")
    body = m.part("Body", (255, 120, 80), "SmoothPlastic")
    dots = m.part("Dots", (255, 235, 200), "SmoothPlastic")
    outline = []
    for k in range(10):
        a = TAU * k / 10
        rr = 1.0 if k % 2 == 0 else 0.42
        y = 0.1 if k % 2 == 0 else 0.06
        outline.append((math.cos(a) * rr, y, math.sin(a) * rr))
    ridge = []
    for k in range(5):
        a = TAU * k / 5
        ridge.append((math.cos(a) * 0.55, 0.28, math.sin(a) * 0.55))
    top = body.v(0, 0.4, 0)
    bot = body.v(0, 0.0, 0)
    O = [body.v(*p) for p in outline]
    Rv = [body.v(*p) for p in ridge]
    faces = []
    for k in range(10):
        k1 = (k + 1) % 10
        arm = (k // 2) if k % 2 == 0 else None
        # triangles from the outline up to the ridge / centre
        if k % 2 == 0:
            ri = k // 2
            faces.append(body.f([O[k], O[k1], Rv[ri]]))
            faces.append(body.f([O[k1], top, Rv[ri]]))
        else:
            ri = ((k + 1) // 2) % 5
            faces.append(body.f([O[k], O[k1], Rv[ri]]))
            faces.append(body.f([O[k], Rv[ri], top]))
        faces.append(body.f([O[k1], O[k], bot]))
    body._closed(faces)
    for k in range(5):
        a = TAU * k / 5
        for t in (0.3, 0.55, 0.78):
            dots.ico((math.cos(a) * t, 0.36 - 0.25 * t, math.sin(a) * t), 0.06, 0)


def build_conch():
    m = Model("Conch", "Spiral conch shell lying on its side.")
    shell = m.part("Shell", (255, 205, 185), "SmoothPlastic")
    inner = m.part("Inner", (255, 140, 160), "SmoothPlastic")
    pts, radii = [], []
    N = 26
    for i in range(N):
        t = i / (N - 1)
        th = t * 3.4 * math.pi
        sr = 0.85 * (1 - t) + 0.05
        # spiral axis along X, lying on the sand
        pts.append((t * 1.9 - 0.9, 0.6 + sr * math.sin(th) * 0.6, sr * math.cos(th) * 0.6))
        radii.append(0.62 * (1 - t) ** 1.1 + 0.04)
    shell.tube(pts, radii, segs=7)
    # spikes along the spiral
    for i in range(3, N - 4, 3):
        p = Vector(pts[i])
        shell.cyl(p, p + Vector((0, radii[i] + 0.25, 0)), 0.1, 0.01, segs=5)
    # pink opening
    inner.cyl((pts[0][0] - 0.02, pts[0][1], pts[0][2]), (pts[0][0] - 0.06, pts[0][1], pts[0][2]), radii[0] * 0.8, radii[0] * 0.8, segs=7)


# ---------------------------------------------------------------------------------------------
# Build, lay out, export
# ---------------------------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            coll.remove(d)


def main():
    clear_scene()
    for fn in (build_sand, build_water, build_shore_foam, build_palms, build_tank_stand, build_big_stand,
               build_sell_stand, build_starfish, build_conch):
        fn()

    manifest = {"version": 1, "studsPerUnit": 1, "models": {}}
    layout_x = 0.0
    tiles_x = 0.0
    total = 0
    for model in MODELS:
        empty = bpy.data.objects.new(model.name, None)
        empty.empty_display_type = "PLAIN_AXES"
        bpy.context.scene.collection.objects.link(empty)
        info = {"note": model.note, "parts": {}}
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = B2R(vert.co)
                for a in range(3):
                    mins[a] = min(mins[a], q[a])
                    maxs[a] = max(maxs[a], q[a])
        for p in model.parts:
            obj = p.finish(empty)
            tris = sum(len(poly.vertices) - 2 for poly in obj.data.polygons)
            total += tris
            info["parts"][p.suffix] = {
                "object": obj.name, "color": list(p.color), "material": p.material,
                "transparency": p.transparency, "collide": p.collide, "fidelity": p.fidelity,
                "tris": tris, **p.extra,
            }
        info["bboxMin"] = [round(v, 4) for v in mins]
        info["bboxMax"] = [round(v, 4) for v in maxs]
        manifest["models"][model.name] = info
        # lay models out in a row (tiles in their own row) so the .blend is easy to browse
        w = maxs[0] - mins[0]
        if model.name.endswith("Tile"):
            empty.location = R2B(tiles_x - mins[0], 0, 160)
            tiles_x += w + 20
        else:
            empty.location = R2B(layout_x - mins[0], 0, 0)
            layout_x += w + 6
    manifest["totalTris"] = total

    models_dir = os.path.join(ROOT, "models")
    os.makedirs(models_dir, exist_ok=True)
    with open(os.path.join(models_dir, "models_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "StealAFishModels.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb, "tris", total)
    for name, info in manifest["models"].items():
        print("MODEL", name, info["bboxMin"], info["bboxMax"], {k: v["tris"] for k, v in info["parts"].items()})

    if DO_PREVIEW:
        render_previews(manifest)
    blend = os.path.join(ROOT, "blender", "StealAFishModels.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("SAVED", blend)


def render_previews(manifest):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 900, 640
    sc.display_settings.display_device = "sRGB"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    world = bpy.data.worlds.new("Sky")
    world.color = (0.55, 0.78, 0.95)
    sc.world = world
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 45
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    out_dir = os.path.join(ROOT, "previews")
    os.makedirs(out_dir, exist_ok=True)
    empties = {o.name: o for o in bpy.data.objects if o.type == "EMPTY"}
    for name, info in manifest["models"].items():
        for o in bpy.data.objects:
            if o.type == "MESH":
                o.hide_render = o.parent is None or o.parent.name != name
        mn, mx = Vector(info["bboxMin"]), Vector(info["bboxMax"])
        c_r = (mn + mx) / 2
        center = empties[name].location + R2B(*c_r)
        radius = (mx - mn).length / 2
        tile = name.endswith("Tile") or name == "ShoreFoam"
        d = R2B(-1.0, 1.6 if tile else 0.75, -1.15).normalized()
        dist = radius / math.sin(math.radians(19)) * (0.55 if tile else 0.95)
        cam.location = center + d * dist
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_end = dist * 4
        sc.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
    for o in bpy.data.objects:
        o.hide_render = False


main()
