# The Lost Dimension scenery kit D: Starship Graveyard (crashed saucers, freighters, robots, goo) and Galaxy's Edge
# (star gates, little planets, cosmic trees), plus the two bodies that hang in the sky over the beach.
# Same conventions as make_landmarks.py: Roblox coordinates, 1 unit = 1 stud, origin = bottom centre where the piece
# meets the floor (feet and sand heaps go 1 stud below it), front = -Z, one mesh per colour named "<Model>__<Part>",
# glowing parts are Neon and start with "Glow" (the first one gives the colour of the lamp in the game).
#
#   python assets/blender/run_slot.py make_lostsea_d.py                      full export + preview sheets
#   python assets/blender/run_slot.py make_lostsea_d.py quick out=<folder> [only=StarGate,RobotHead] [views=fsb]
#                                                                            pictures only (front / side / back / top / near)
#
# Writes assets/models/LostSeaKit_D.glb + LostSeaKit_D_manifest.json, assets/blender/LostSeaKit_D.blend and
# assets/previews/LostSeaKit_D_*.png.
import bpy, bmesh, math, random, json, os, sys, time, zlib
from contextlib import contextmanager
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import make_landmarks as lm  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = os.path.dirname(HERE)
KIT = "LostSeaKit_D"
QUICK = "quick" in ARGS
TAU, PI = math.pi * 2, math.pi
rng = random.Random(1)
bm.rng = lm.rng = rng  # one seeded generator for every helper


def arg(k, d=None):
    for a in ARGS:
        if a.startswith(k + "="):
            return a.split("=", 1)[1]
    return d


# --- colours. Neon is drawn about 1.6x brighter in the game, so glows keep their weak channels low.
N_LIME = (104, 240, 16)
N_PINK = (255, 34, 156)
N_CYAN = (10, 178, 255)
N_BLUE = (56, 66, 255)
N_GOLD = (255, 170, 14)
SILVER = (206, 210, 232)
WHITE = (240, 238, 244)
METAL = (150, 152, 186)
DARK = (56, 50, 88)
SAND = (112, 98, 146)
STONE = (176, 158, 230)
STONE_D = (92, 74, 164)
GOLD = (255, 200, 72)
INK = (34, 26, 66)

BUILD = []


def model(zone, size, limit):
    """registers a builder: @model(zone, (w, h, d), triangle limit); it gets the empty Model"""
    def deco(fn):
        name = "".join(w.capitalize() for w in fn.__name__.split("_"))
        BUILD.append((name, zone, size, limit, fn))
        return fn
    return deco


# ---------------------------------------------------------------------------------------------
# toolkit
# ---------------------------------------------------------------------------------------------
XF = [Matrix.Identity(4)]


def _vv(self, p):
    return self.bm.verts.new(bm.R2B(*(XF[-1] @ Vector((p[0], p[1], p[2])))))


bm.Part.vv = _vv
bm.Part.v = lambda self, x, y, z: _vv(self, (x, y, z))


@contextmanager
def at(m):
    """everything built inside goes through the matrix m (on top of the current one)"""
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def mat(pos=(0, 0, 0), yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    s = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    return (Matrix.Translation(Vector(pos)) @ Matrix.Rotation(math.radians(yaw), 4, "Y") @ Matrix.Rotation(math.radians(pitch), 4, "X")
            @ Matrix.Rotation(math.radians(roll), 4, "Z") @ Matrix.Diagonal((s[0], s[1], s[2], 1)))


def look(pos, forward, up=(0, 1, 0), scale=1.0):
    """local -Z points along forward, local +Y as near to up as it can"""
    z = -Vector(forward).normalized()
    if abs(Vector(up).normalized().dot(z)) > 0.999:
        up = (0, 0, 1)
    x = Vector(up).cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(Vector(pos)) @ m @ Matrix.Scale(scale, 4)


def onring(a, r, cy, z=0.0):
    """frame on an upright ring (angle in degrees): local Y = outwards, X = along the ring, Z = through it"""
    t = math.radians(a)
    return Matrix.Translation((math.cos(t) * r, cy + math.sin(t) * r, z)) @ Matrix.Rotation(t - PI / 2, 4, "Z")


def U(a, b):
    return rng.uniform(a, b)


def lerp(a, b, t):
    return a + (b - a) * t


def pol(a, r, y=0.0):
    """point at angle a (degrees) round the Y axis"""
    return (math.cos(math.radians(a)) * r, y, math.sin(math.radians(a)) * r)


def spline(pts, n):
    """n points along a Catmull-Rom curve, evenly spaced; works for points of any length"""
    P = [np.array(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    fine = []
    for i in range(1, len(P) - 2):
        for k in range(24):
            t = k / 24
            a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
            fine.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    fine.append(P[-2])
    fine = np.array(fine)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine[:, :3], axis=0), axis=1))])
    return [tuple(np.array([np.interp(s, L, fine[:, k]) for k in range(fine.shape[1])])) for s in np.linspace(0, L[-1], n)]


def mesh(part, P, F, out):
    """shared points + faces, every face turned towards out (a vector, or a function of the face centre)"""
    P = [Vector(p) for p in P]
    V = {i: part.vv(P[i]) for i in sorted({i for f in F for i in f})}
    neg = XF[-1].to_3x3().determinant() < 0
    for f in F:
        q = [P[i] for i in f]
        n = (q[2] - q[0]).cross(q[3] - q[1]) if len(q) == 4 else (q[1] - q[0]).cross(q[2] - q[0])
        c = sum(q, Vector()) / len(q)
        o = out(c) if callable(out) else Vector(out)
        g = f if (n.dot(o) >= 0) != neg else f[::-1]
        part.f([V[i] for i in g])


def hull(part, pts):
    """convex block round the points. part may be a list of parts: then its facets are shared out between them by
    direction, which gives glowing crystals visible facets (neon has no shading of its own)"""
    t = bmesh.new()
    vs = [t.verts.new(Vector(p)) for p in pts]
    bmesh.ops.convex_hull(t, input=vs)
    c = sum((Vector(p) for p in pts), Vector()) / len(pts)
    many = part if isinstance(part, (list, tuple)) else [part]
    groups = [[] for _ in many]
    for f in t.faces:
        f.normal_update()
        n = f.normal if f.normal.dot(f.calc_center_median() - c) > 0 else -f.normal
        k = 0
        if len(many) > 1:
            n = XF[-1].to_3x3() @ n
            s = 0.5 + 0.34 * math.sin(2 * math.atan2(n.z, n.x) + 0.9) + 0.3 * n.y
            k = min(len(many) - 1, max(0, int((1 - s) * len(many))))
        groups[k].append((f, n))
    for p, g in zip(many, groups):
        if not g:
            continue
        mp = {}
        for f, n in g:
            for v in f.verts:
                if v not in mp:
                    mp[v] = p.vv(v.co)
        if len(many) == 1:
            p._closed([p.f([mp[v] for v in f.verts]) for f, n in g])
        else:
            for f, n in g:
                q = [v for v in f.verts]
                if (q[1].co - q[0].co).cross(q[2].co - q[0].co).dot(f.calc_center_median() - c) < 0:
                    q = q[::-1]
                p.f([mp[v] for v in q])
    t.free()


def ring(c, r, n, jit=0.0, axis=(0, 1, 0), phase=0.0, sq=1.0, ref=(1, 0, 0.001)):
    """n jittered points in the plane across axis; sq squashes the second direction"""
    a = Vector(axis).normalized()
    if abs(a.dot(Vector(ref).normalized())) > 0.95:
        ref = (0, 0, 1)
    u = (Vector(ref) - a * Vector(ref).dot(a)).normalized()
    w = a.cross(u)
    out = []
    for k in range(n):
        t = phase + TAU * k / n
        rr = r * (1 + U(-jit, jit))
        out.append(Vector(c) + u * math.cos(t) * rr + w * math.sin(t) * rr * sq)
    return out


def shard(part, base, tip, r, n=5, belly=0.45, top=0.55, jit=0.12, sq=1.0):
    """pointed crystal / splinter: widest a bit up from the base, chisel tip"""
    b, t = Vector(base), Vector(tip)
    d = t - b
    ph = U(0, TAU)
    hull(part, ring(b, r * 0.8, n, jit, d, ph, sq) + ring(b + d * belly, r, n, jit, d, ph, sq) + ring(b + d * 0.82, r * top, n, jit, d, ph, sq) + [t])


def rock(part, c, r, scale=(1, 1, 1), n=13):
    pts = []
    for k in range(n):
        y = 1 - 2 * (k + 0.5) / n
        a = k * 2.39996 + U(-0.35, 0.35)
        q = math.sqrt(1 - y * y)
        s = r * U(0.84, 1.08)
        pts.append((c[0] + math.cos(a) * q * s * scale[0], c[1] + y * s * scale[1], c[2] + math.sin(a) * q * s * scale[2]))
    hull(part, pts)


def rbox(part, c, s, r):
    """box with round edges"""
    k = 0.7071
    pts = []
    for a in (-1, 1):
        for b in (-1, 1):
            for d in (-1, 1):
                o = (c[0] + a * (s[0] / 2 - r), c[1] + b * (s[1] / 2 - r), c[2] + d * (s[2] / 2 - r))
                for x, y, z in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (k, k, 0), (k, 0, k), (0, k, k), (0.577, 0.577, 0.577)):
                    pts.append((o[0] + a * x * r, o[1] + b * y * r, o[2] + d * z * r))
    hull(part, pts)


def box(part, c, s, bev=0.12):
    """plain box round its centre with a small bevel on the top and bottom edges"""
    x, y, z = s[0] / 2, s[1] / 2, s[2] / 2
    b = min(bev, x * 0.5, y * 0.5, z * 0.5)
    rings = [[(c[0] + sx * hx, c[1] + h, c[2] + sz * hz) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
             for hx, hz, h in ((x - b, z - b, -y), (x, z, -y + b), (x, z, y - b), (x - b, z - b, y))]
    lm.loft(part, rings)


def lathe(part, prof, n=12, c=(0, 0, 0), axis=(0, 1, 0), phase=0.0, sq=1.0):
    """closed turned shape: prof = [(radius, height along axis)] bottom to top"""
    a = Vector(axis).normalized()
    lm.loft(part, [[tuple(p) for p in ring(Vector(c) + a * h, max(r, 0.01), n, 0, a, phase, sq)] for r, h in prof])


def torus(part, c, R, r, axis=(0, 1, 0), n=12, m=4, arc=TAU, start=0.0):
    a = Vector(axis).normalized()
    ref = (1, 0, 0.001) if abs(a.x) < 0.9 else (0, 0, 1)
    u = (Vector(ref) - a * Vector(ref).dot(a)).normalized()
    w = a.cross(u)
    full = arc >= TAU - 1e-6
    k = n if full else n + 1
    pts = [Vector(c) + u * math.cos(start + arc * i / n) * R + w * math.sin(start + arc * i / n) * R for i in range(k)]
    part.tube(pts, r, segs=m, loop=full, up=tuple(a), phase=PI / m)


def cone(part, base, tip, r, n=4, sq=1.0):
    b, t = Vector(base), Vector(tip)
    pts = [part.vv(p) for p in ring(b, r, n, 0, t - b, PI / n, sq)]
    e = part.vv(t)
    part._closed([part.f([pts[i], pts[(i + 1) % n], e]) for i in range(n)] + [part.f(list(reversed(pts)))])


def cable(part, pts, r, n=10, segs=4):
    part.tube(spline(pts, n), r, segs=segs)


def sweep(part, pts, secs, side, segs=8):
    """tube with an oval section: secs = (half width along side, half height) per point"""
    P = [Vector(p[:3]) for p in pts]
    rings = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        s = Vector(side)
        s = (s - t * s.dot(t)).normalized()
        n = s.cross(t)
        w, h = secs[i]
        rings.append([tuple(p + n * h * math.cos(TAU * k / segs) + s * w * math.sin(TAU * k / segs)) for k in range(segs)])
    lm.loft(part, rings)


def loop_loft(part, rings):
    """closed tube through rings that come back to the first one"""
    vs = [[part.vv(p) for p in r] for r in rings]
    n, m = len(vs), len(vs[0])
    part._closed([part.f([vs[i][k], vs[i][(k + 1) % m], vs[(i + 1) % n][(k + 1) % m], vs[(i + 1) % n][k]]) for i in range(n) for k in range(m)])


# -- skins: a surface S(i, k) through rings of points, and raised plates / signs lying on it
def surf(rings, loop=False):
    """S(i, k) -> (point, outward normal): i runs along the rings, k round each ring (both can be fractions)"""
    R = [[Vector(p) for p in r] for r in rings]
    C = [sum(r, Vector()) / len(r) for r in R]
    n, m = len(R), len(R[0])

    def at_(i, k):
        a = int(math.floor(i))
        a = a % n if loop else min(max(a, 0), n - 2)
        t = i - math.floor(i) if loop else i - a
        b = (a + 1) % n
        j = int(math.floor(k))
        u = k - j
        j, l = j % m, (j + 1) % m
        return (R[a][j].lerp(R[a][l], u)).lerp(R[b][j].lerp(R[b][l], u), t), C[a].lerp(C[b], t)

    def S(i, k):
        e = 0.02
        p, c = at_(i, k)
        di = at_(i + e, k)[0] - at_(i - e, k)[0]
        dk = at_(i, k + e)[0] - at_(i, k - e)[0]
        nn = di.cross(dk).normalized()
        return p, (nn if nn.dot(p - c) >= 0 else -nn)
    return S


def plate(part, S, i0, i1, k0, k1, gap=0.18, h=0.32, ni=1, nk=1, bev=0.14, sink=0.2):
    """raised panel over one patch of the surface S, with a gap round it (gap, height and bevel in studs)"""
    im, km = (i0 + i1) / 2, (k0 + k1) / 2
    li = max((S(i1, km)[0] - S(i0, km)[0]).length, 1e-3)
    lk = max((S(im, k1)[0] - S(im, k0)[0]).length, 1e-3)

    def grid(inset, lift):
        a, b = min(inset / li, 0.4), min(inset / lk, 0.4)
        g = []
        for x in range(ni + 1):
            row = []
            for y in range(nk + 1):
                i, k = lerp(i0, i1, lerp(a, 1 - a, x / ni)), lerp(k0, k1, lerp(b, 1 - b, y / nk))
                p, n = S(i, k)
                if ni == 1 and nk == 1:
                    n = S(im, km)[1]
                row.append(p + n * lift)
            g.append(row)
        return g

    top, low = grid(gap + bev, h), grid(gap, -sink)
    n = S(im, km)[1]
    loop = [(x, 0) for x in range(ni)] + [(ni, y) for y in range(nk)] + [(x, nk) for x in range(ni, 0, -1)] + [(0, y) for y in range(nk, 0, -1)]
    a, b, c = top[0][0], top[ni][0], top[ni][nk]
    if (b - a).cross(c - a).dot(n) < 0:
        loop = loop[::-1]
    V = [[part.vv(p) for p in r] for r in top]
    B = {q: part.vv(low[q[0]][q[1]]) for q in loop}
    for x in range(ni):
        for y in range(nk):
            q = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
            pts = [top[i][j] for i, j in q]
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(n) < 0:
                q = q[::-1]
            part.f([V[i][j] for i, j in q])
    for q, r in zip(loop, loop[1:] + loop[:1]):
        part.f([B[q], B[r], V[r[0]][r[1]], V[q[0]][q[1]]])


def flat_map(m):
    """map (x, y) onto the plane of the frame m; it faces the frame's -Z"""
    def f(x, y):
        return m @ Vector((x, y, 0)), (m.to_3x3() @ Vector((0, 0, -1))).normalized()
    return f


def ball_map(c, r, facing=(0, 0, -1), up=(0, 1, 0)):
    """map (x, y) in studs onto a ball, (0, 0) = the point that faces `facing`"""
    m = look((0, 0, 0), facing, up).to_3x3()

    def f(x, y):
        a, b = x / r, y / r
        d = (m @ Vector((math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b)))).normalized()
        return Vector(c) + d * r, d
    return f


def decal(part, fmap, pts, lift=0.25, sink=0.2, dome=0.0, skirt=True):
    """filled shape lying on a surface: pts = its outline (star-shaped round the middle)"""
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    c, n = fmap(cx, cy)
    P = [c + n * (lift + dome)]
    rim, low = [], []
    for x, y in pts:
        p, q = fmap(x, y)
        rim.append(p + q * lift)
        low.append(p - q * sink)
    k = len(pts)
    P += rim + low
    a = (rim[1] - rim[0]).cross(P[0] - rim[0]).dot(n) > 0
    F = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)]
    mesh(part, P, F, n)
    if not skirt:
        return
    V = [part.vv(p) for p in rim + low]
    for i in range(k):
        j = (i + 1) % k
        q = [V[k + i], V[k + j], V[j], V[i]]
        part.f(q if a else q[::-1])


def stroke(part, fmap, pts, w, lift=0.22, sink=0.12, closed=False, step=None, taper=False):
    """raised line on a surface; w = half width (one number)"""
    P = [np.array(p, float) for p in pts]
    if step:
        Q = []
        for a, b in zip(P, (P[1:] + P[:1]) if closed else P[1:]):
            k = max(1, int(np.linalg.norm(b - a) / step))
            Q += [a + (b - a) * i / k for i in range(k)]
        P = Q if closed else Q + [P[-1]]
    n = len(P)
    rows = []
    for i, p in enumerate(P):
        d0 = p - P[i - 1] if (i or closed) else P[1] - p
        d1 = P[(i + 1) % n] - p if (i < n - 1 or closed) else d0
        s0 = np.array((-d0[1], d0[0])) / (np.linalg.norm(d0) + 1e-9)
        s1 = np.array((-d1[1], d1[0])) / (np.linalg.norm(d1) + 1e-9)
        m = s0 + s1
        m = m / (np.linalg.norm(m) + 1e-9)
        m = m / max(0.5, float(m @ s0))
        ww = w * (max(0.25, math.sin(PI * i / (n - 1)) ** 0.5) if taper else 1)
        (l, ln), (c, cn), (r, rn) = fmap(*(p + m * ww)), fmap(*p), fmap(*(p - m * ww))
        rows.append((l - ln * sink, c + cn * lift, r - rn * sink, cn))
    for i in range(n if closed else n - 1):
        a, b = rows[i], rows[(i + 1) % n]
        mesh(part, [a[0], b[0], b[1], a[1]], [(0, 1, 2, 3)], a[3] + b[3])
        mesh(part, [a[1], b[1], b[2], a[2]], [(0, 1, 2, 3)], a[3] + b[3])


def oval(cx, cy, rx, ry, n=12, rot=0.0, a0=0.0, a1=360.0):
    full = abs(a1 - a0) >= 360
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for k in range(n if full else n + 1):
        t = math.radians(a0 + (a1 - a0) * k / n)
        x, y = math.cos(t) * rx, math.sin(t) * ry
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def star(part, c, R, r=None, th=0.4, n=5, facing=(0, 0, -1), roll=0.0):
    """solid star: n points, thicker in the middle"""
    r = r or R * 0.45
    with at(look(c, facing) @ Matrix.Rotation(math.radians(roll), 4, "Z")):
        P = [(0, 0, -th), (0, 0, th)]
        for k in range(2 * n):
            a = PI / 2 + PI * k / n
            q = R if k % 2 == 0 else r
            P.append((math.cos(a) * q, math.sin(a) * q, 0))
        F = []
        for k in range(2 * n):
            i, j = 2 + k, 2 + (k + 1) % (2 * n)
            F += [(0, i, j), (1, i, j)]
        mesh(part, P, F, lambda c_: Vector((c_.x * 0.05, c_.y * 0.05, c_.z)))


def galaxy(arms, m, R, turns=0.62, n=12, w=0.15, th=0.09, count=2, start=0.0, r0=0.14):
    """spiral arms (parts in `arms` take turns) in the XZ plane of the frame m"""
    with at(m):
        for a in range(count):
            rings = []
            for i in range(n + 1):
                t = i / n
                r = R * (r0 + (1 - r0) * t)
                g = math.radians(start) + TAU * a / count + turns * TAU * t
                f = max(0.04, math.sin(PI * min(1, t * 0.86 + 0.14)) ** 0.8)
                p, o = Vector((math.cos(g) * r, 0, math.sin(g) * r)), Vector((math.cos(g), 0, math.sin(g)))
                hw, ht = R * w * f, R * th * f
                rings.append([tuple(p - o * hw), (p.x, ht, p.z), tuple(p + o * hw), (p.x, -ht, p.z)])
            lm.loft(arms[a % len(arms)], rings)


def mound(part, cx, cz, rx, rz, h, n=13, yaw=0.0, jit=0.1, rows=((1.0, -1.0), (0.93, 0.12), (0.66, 0.62), (0.34, 0.93))):
    """heap of sand; its foot goes 1 stud into the floor"""
    with at(mat((cx, 0, cz), yaw=yaw)):
        P, F = [], []
        for t, y in rows:
            for k in range(n):
                a = TAU * k / n
                q = t * (1 + U(-jit, jit))
                P.append((math.cos(a) * rx * q, -1.0 if y < 0 else h * y * (1 + U(-jit, jit) * 0.6), math.sin(a) * rz * q))
        P.append((0, h, 0))
        for i in range(len(rows) - 1):
            for k in range(n):
                l = (k + 1) % n
                F.append((i * n + k, i * n + l, (i + 1) * n + l, (i + 1) * n + k))
        i = (len(rows) - 1) * n
        F += [(i + k, i + (k + 1) % n, len(P) - 1) for k in range(n)]
        mesh(part, P, F, lambda c: Vector((c.x / rx ** 2, 0.35 / max(h, 0.5), c.z / rz ** 2)))


def globe(bands, c, r, borders, nu=24, step=9.0, wob=0.0, seed=0.0, tilt=None):
    """banded ball: bands = parts from the south pole up, borders = latitudes between them (degrees)"""
    B = [-90] + list(borders) + [90]
    with at((tilt or Matrix.Identity(4))):
        for b, part in enumerate(bands):
            lo, hi = B[b], B[b + 1]
            rows = max(1, round((hi - lo) / step))

            def edge(i, u):
                if i in (0, len(B) - 1):
                    return B[i]
                g = u * TAU / nu
                return B[i] + wob * (math.sin(2 * g + i * 1.7 + seed) * 0.6 + math.sin(3 * g + i * 2.9 + seed) * 0.4)
            P, F = [], []
            for j in range(rows + 1):
                for u in range(nu):
                    la = math.radians(lerp(edge(b, u), edge(b + 1, u), j / rows))
                    lo_ = TAU * u / nu
                    P.append((c[0] + math.cos(la) * math.cos(lo_) * r, c[1] + math.sin(la) * r, c[2] + math.cos(la) * math.sin(lo_) * r))
            for j in range(rows):
                for u in range(nu):
                    v = (u + 1) % nu
                    q = (j * nu + u, j * nu + v, (j + 1) * nu + v, (j + 1) * nu + u)
                    if B[b] == -90 and j == 0:
                        q = (0, nu + v, nu + u)
                    elif B[b + 1] == 90 and j == rows - 1:
                        q = (j * nu + u, j * nu + v, (j + 1) * nu)
                    F.append(q)
            mesh(part, P, F, lambda p: p - Vector(c))


def disc_ring(part, c, r0, r1, th, n=32, m=None):
    """flat washer (planet rings)"""
    with at((m or Matrix.Identity(4))):
        rings = []
        for k in range(n):
            a = TAU * k / n
            x, z = math.cos(a), math.sin(a)
            rings.append([(c[0] + x * r0, c[1] - th / 2, c[2] + z * r0), (c[0] + x * r1, c[1] - th / 2, c[2] + z * r1),
                          (c[0] + x * r1, c[1] + th / 2, c[2] + z * r1), (c[0] + x * r0, c[1] + th / 2, c[2] + z * r0)])
        loop_loft(part, rings)


def ball(part, c, r, sub=2, scale=(1, 1, 1)):
    part.ico(c, r, sub, scale=scale)


# little signs in a -1..1 box: (lines, dots); a line is (points, closed)
def _c(cx, cy, rx, ry, n=8, a0=0, a1=360):
    return oval(cx, cy, rx, ry, n, 0, a0, a1)


GLYPHS = {
    "planet": ([(_c(0, 0, 0.55, 0.55), True), ([(-1, -0.45), (1, 0.45)], False)], []),
    "eye": ([([(-1, 0), (-0.45, 0.55), (0.45, 0.55), (1, 0), (0.45, -0.55), (-0.45, -0.55)], True)], [(0, 0, 0.3)]),
    "fish": ([([(-1, 0.5), (0.1, -0.5), (0.9, 0), (0.1, 0.5), (-1, -0.5)], False)], [(0.35, 0.08, 0.16)]),
    "spiral": ([([(math.cos(t * 0.62) * (0.1 + t * 0.09), math.sin(t * 0.62) * (0.1 + t * 0.09)) for t in range(0, 11)], False)], []),
    "squid": ([([(-0.6, -0.1), (-0.5, 0.6), (0, 0.95), (0.5, 0.6), (0.6, -0.1)], True), ([(-0.4, -0.2), (-0.6, -1)], False), ([(0, -0.2), (0, -1)], False),
               ([(0.4, -0.2), (0.6, -1)], False)], [(0, 0.35, 0.2)]),
    "saucer": ([([(-1, 0), (-0.4, 0.25), (0.4, 0.25), (1, 0), (0.4, -0.3), (-0.4, -0.3)], True), (_c(0, 0.25, 0.42, 0.5, 5, 0, 180), False)], [(0, -0.75, 0.16), (-0.5, -0.65, 0.14), (0.5, -0.65, 0.14)]),
    "bolt": ([([(0.35, 1), (-0.45, 0.1), (0.35, 0.05), (-0.35, -1)], False)], []),
    "moon": ([([(0.35, 0.95), (-0.45, 0.7), (-0.8, 0), (-0.45, -0.7), (0.35, -0.95), (-0.1, -0.4), (-0.2, 0), (-0.1, 0.4)], True)], [(0.55, 0.1, 0.2)]),
    "crown": ([([(-0.9, -0.6), (-0.9, 0.5), (-0.4, 0), (0, 0.8), (0.4, 0), (0.9, 0.5), (0.9, -0.6)], True)], []),
}


def glyph(part, fmap, name, s, w=0.16, lift=0.22):
    lines, dots = GLYPHS[name]
    for pts, closed in lines:
        stroke(part, fmap, [(x * s, y * s) for x, y in pts], w, lift, closed=closed)
    for x, y, r in dots:
        decal(part, fmap, oval(x * s, y * s, r * s, r * s, 6), lift, 0.1)


# ---------------------------------------------------------------------------------------------
# STARSHIP GRAVEYARD
# ---------------------------------------------------------------------------------------------
def rnd(r, y, n, sq=1.0):
    return [(math.cos(TAU * k / n) * r, y, math.sin(TAU * k / n) * r * sq) for k in range(n)]


def bulb(part, c, r, h, axis, n=6):
    """half-round lamp glass"""
    lathe(part, [(r, -r * 0.4), (r, h * 0.35), (r * 0.55, h)], n, c, axis)


@model("Starship Graveyard", (46, 24, 46), 4500)
def crashed_saucer(m):
    """An alien saucer rammed into the sand at a tilt, a piece torn out of its rim, its dizzy pilot still under the dome."""
    glow = m.part("GlowLights", N_LIME, "Neon")
    pink = m.part("GlowPink", N_PINK, "Neon")
    hull_ = m.part("Hull", SILVER, collide=True, fidelity="Default")
    dark = m.part("HullDark", DARK)
    trim = m.part("AlienGreen", (128, 216, 74))
    dome = m.part("Dome", (150, 236, 255), transparency=0.76, smooth=60)
    sand = m.part("Sand", SAND, "Sand")
    N, TORN = 24, 4
    with at(mat((0, 7.6, 1.2), yaw=0, pitch=-24, roll=-5)):
        # body: a dark core, and a dark outer ring that stops where the rim was torn away
        lm.loft(dark, [rnd(5.4, -6.9, N), rnd(6.8, -4.9, N), rnd(14.6, -3.2, N), rnd(14.6, 3.1, N), rnd(9.4, 4.8, N), rnd(8.7, 6.0, N)])
        secs = []
        for k in range(TORN, N + 1):
            a = TAU * k / N
            secs.append([(math.cos(a) * r, y, math.sin(a) * r) for r, y in ((14.4, 3.1), (21.2, 1.15), (22, 0), (21.4, -1.05), (14.4, -3.2))])
        lm.loft(dark, secs)
        up = surf([rnd(21.2, 1.15, N), rnd(14.6, 3.1, N)])
        low = surf([rnd(21.4, -1.05, N), rnd(14.6, -3.2, N)])
        for k in range(TORN, N):
            plate(trim if k % 4 == 1 else hull_, up, 0, 1, k, k + 1, 0.16, 0.42)
            plate(hull_, low, 0, 1, k, k + 1, 0.16, 0.3)
        inner, under = surf([rnd(14.5, 3.15, N), rnd(9.5, 4.8, N)]), surf([rnd(14.5, -3.2, N), rnd(7.0, -4.9, N)])
        for k in range(0, N, 2):
            plate(hull_, inner, 0, 1, k, k + 2, 0.2, 0.35, nk=2)
            plate(hull_, under, 0, 1, k + 1, k + 3, 0.2, 0.3, nk=2)
        # lights round the rim, some of them dead
        for k in range(TORN, N):
            a = 360 * (k + 0.5) / N
            c = pol(a, 21.7, 0.05)
            bulb(dark if k in (9, 14, 20) else (glow if k % 2 else pink), c, 1.15, 1.2, pol(a, 1), 6)
        torus(hull_, (0, 5.9, 0), 8.5, 0.75, n=N, m=5)
        for k in range(8):
            a = 45 * k + 12
            bulb(glow, pol(a, 10.6, 4.65), 0.7, 0.9, (math.cos(math.radians(a)) * 0.35, 1, math.sin(math.radians(a)) * 0.35), 5)
        lathe(pink, [(4.6, -7.6), (5.0, -6.6)], 12)
        # glass dome with its two hoops and an aerial
        lathe(dome, [(8.0, 5.7), (7.9, 7.6), (7.2, 9.8), (5.8, 11.8), (3.6, 13.2), (0.4, 13.9)], 18)
        for w in (0, PI / 2):
            arc = [(math.cos(t) * 8.15 * math.cos(w), 5.9 + math.sin(t) * 8.2, math.cos(t) * 8.15 * math.sin(w)) for t in np.linspace(0, PI, 11)]
            hull_.tube(arc, 0.24, segs=4)
        hull_.tube([(0, 13.8, 0), (0.3, 16.4, 0)], [0.3, 0.16], segs=5)
        ball(pink, (0.35, 16.8, 0), 0.75, 2)
        # the pilot: big head, crossed eyes, antennae, stars going round
        PILOT = mat((0, 5.6, -0.3), scale=1.24) @ Matrix.Translation((0, -5.8, 0))
        XF.append(XF[-1] @ PILOT)
        trim.tube([(0, 5.8, 0.4), (0, 7.0, 0.2), (0, 7.9, 0)], [2.3, 1.7, 0.9], segs=8)
        ball(trim, (0, 9.3, -0.2), 2.6, 2, (1.22, 0.92, 1.0))
        face = ball_map((0, 9.3, -0.2), 2.72, (0, 0.12, -1))
        for s in (-1, 1):
            decal(dark, face, oval(s * 1.35, 0.35, 1.0, 1.35, 10, s * 24), 0.32, 0.5, 0.12)
            for q in (45, -45):
                t = math.radians(q)
                stroke(glow, face, [(s * 1.35 - math.cos(t) * 0.55, 0.35 - math.sin(t) * 0.55), (s * 1.35 + math.cos(t) * 0.55, 0.35 + math.sin(t) * 0.55)], 0.16, 0.55, 0)
            trim.tube([(s * 1.1, 11.2, 0), (s * 1.8, 12.0, -0.3), (s * 2.5, 11.6, -0.6)], [0.22, 0.18, 0.14], segs=4)
            trim.tube([(s * 1.4, 7.6, -0.2), (s * 2.8, 7.4, -1.8), (s * 1.9, 7.3, -3.6)], [0.5, 0.42, 0.5], segs=5)
        stroke(dark, face, [(-0.8, -1.15), (-0.4, -0.95), (0, -1.2), (0.4, -0.95), (0.8, -1.15)], 0.15, 0.3)
        hull_.tube([(-2.4, 7.3, -3.7), (0, 7.0, -4.3), (2.4, 7.3, -3.7)], 0.3, segs=5)
        for k in range(3):
            star(pink, pol(120 * k + 40, 3.2, 11.9), 0.7, th=0.3, facing=(0, 0.3, -1), roll=k * 20)
        XF.pop()
        # the tear: bent ribs, hot wires, one plate hanging on
        for k, (r, dy) in enumerate(((20.5, 1.6), (18.6, -1.8), (21.0, 3.0), (17.8, 0.6))):
            a = 360 * (k * 0.98 + 0.52) / N
            hull_.tube([pol(a, 14.4, 0.4), pol(a + 1, 17, 0.5), pol(a + 3, r, dy)], [0.65, 0.55, 0.28], segs=4)
            decal(pink, lambda x, y, a=a: (Vector(pol(a, 14.5)) + Vector((-math.sin(math.radians(a)) * x, y, math.cos(math.radians(a)) * x)), Vector(pol(a, 1))),
                  [(-0.9, -1.6), (0.9, -1.6), (0.9, 1.6), (-0.9, 1.6)], 0.15)
        for a, y, e in ((9, 1.8, (19.4, -2.6)), (31, -1.6, (17.6, -4.6)), (46, 1.9, (19.6, -1.2))):
            p = [pol(a, 14.5, y), pol(a + 3, 17, y + 0.9), pol(a + 5, e[0], e[1])]
            cable(trim, p, 0.24, 6)
            ball(glow, p[-1], 0.55, 1)
        for a, lean, r in ((63, 24, 15.6), (-3, -30, 15.4)):
            with at(mat(pol(a, r, 3.2), yaw=-a, roll=lean)):
                hull(hull_, [(0, 0, -2.2), (0, 0, 1.8), (5.2, 0.5, -1.2), (4.4, 0.8, 2.0), (0, 0.5, -2.2), (0, 0.5, 1.8), (5.2, 0.9, -1.2), (4.4, 1.2, 2.0)])
        # landing legs that never got to land
        for a in (92, 212, 330):
            hull_.tube([pol(a, 9.5, -4.4), pol(a, 13.2, -8.6)], [0.75, 0.55], segs=6)
            lathe(dark, [(1.9, -0.4), (2.1, 0.2), (0.9, 0.7)], 8, pol(a, 13.3, -8.9), (math.cos(math.radians(a)) * -0.3, 1, math.sin(math.radians(a)) * -0.3))
    # the sand it ploughed up, and the lost bit of rim stuck in it
    mound(sand, 0, -18.5, 15, 6.6, 3.6)
    mound(sand, -14.5, -12.5, 8, 6, 3.2, yaw=35)
    mound(sand, 14, -13, 8.5, 6, 3.0, yaw=-35)
    mound(sand, 4, 9, 9, 6, 1.5)
    with at(mat((19.4, 1.4, 5.5), yaw=-62, pitch=62, roll=16)):
        sec = [[(math.cos(t) * r - 18, y, math.sin(t) * r) for r, y in ((14.6, 2.7), (21.2, 1.15), (22, 0), (21.4, -1.05), (14.8, -2.6))] for t in (-0.2, 0, 0.2)]
        lm.loft(dark, sec)
        tops = surf([[(p[0], p[1], p[2]) for p in s] for s in sec])
        for i in range(2):
            plate(hull_ if i else trim, tops, i, i + 1, 0, 1, 0.15, 0.4)
        bulb(glow, (4, 0, 0.1), 1.1, 1.2, (1, 0, 0), 6)


@model("Starship Graveyard", (70, 34, 28), 4500)
def star_freighter(m):
    """A star freighter that snapped in two: you sail through the gap between its halves. The bow still grins."""
    lamp = m.part("GlowEngines", N_PINK, "Neon")
    win = m.part("GlowWindows", N_LIME, "Neon")
    hull_ = m.part("Hull", WHITE, collide=True, fidelity="Default")
    dark = m.part("HullDark", DARK, collide=True, fidelity="Default")
    red = m.part("Stripe", (255, 104, 62))
    teal = m.part("Cargo", (54, 178, 176))
    sand = m.part("Sand", SAND, "Sand")
    BASE = [(10.8, 5.0), (10.8, 14.6), (7.0, 19.6), (-7.0, 19.6), (-10.8, 14.6), (-10.8, 5.0), (-7.4, 0), (7.4, 0)]  # (z, y)

    def sec(x, s=1.0, yo=0.0, zs=1.0):
        return [(x, yo + (y - 9) * s + 9, z * s * zs) for z, y in BASE]

    def torn(x0, sg, sd):
        """what sticks out where the hull broke: jagged skin, floors, pipes, a lit corridor"""
        r = random.Random(sd)
        ends = [r.uniform(0.4, 3.2) for _ in range(8)]
        ring0, ring1 = sec(x0, 1.0), sec(x0, 0.93)
        for k in range(8):
            l = (k + 1) % 8
            mid = r.uniform(0.2, 3.4)
            pts = []
            for rg in (ring0, ring1):
                a, b = Vector(rg[k]), Vector(rg[l])
                pts += [a, b, a + Vector((sg * ends[k], 0, 0)), b + Vector((sg * ends[l], 0, 0)), a.lerp(b, 0.5) + Vector((sg * mid, 0, 0))]
            hull(hull_ if k not in (0, 4) else red, pts)
        for y, w, d in ((6.4, 18.6, 2.0), (12.8, 18.8, 2.7)):
            box(teal, (x0 + sg * d / 2, y, 0), (d, 0.7, w), 0.1)
        for z in (-6.5, 0, 6.5):
            box(win, (x0 + sg * 0.12, 9.4 if z else 15.6, z), (0.5, 3.6 if z else 2.2, 3.0), 0.1)
        for y, z, d in ((3.2, -5, 2.6), (3.0, 4.4, 1.9), (16.6, -4.6, 3.0)):
            dark.tube([(x0, y, z), (x0 + sg * d, y - 0.2, z)], 0.6, segs=6)

    # --- bow (lies towards -X): cockpit windows, a painted grin with teeth, sleepy eyes
    with at(mat((-9.9, -1.0, 0), roll=4)):
        R = [sec(-3), sec(-12), sec(-18, 0.93, -0.3), sec(-22.6, 0.74, -1.3), sec(-25.6, 0.46, -2.6)]
        lm.loft(dark, R)
        S = surf(R)
        for i0, i1 in ((0, 0.5), (0.5, 1), (1, 2), (2, 3), (3, 4)):
            for k in range(8):
                if k in (0, 4):
                    f = (lambda v: v) if k == 0 else (lambda v: 5 - v)
                    if i1 <= 1:
                        plate(hull_, S, i0, i1, f(0.0), f(0.42), 0.16, 0.3)
                        plate(red, S, i0, i1, f(0.42), f(0.66), 0.1, 0.3)
                        plate(hull_, S, i0, i1, f(0.66), f(1.0), 0.16, 0.3)
                    else:
                        plate(hull_, S, i0, i1, k, k + 1, 0.12, 0.3)
                elif not (i0 >= 2 and k in (1, 2, 3)):
                    plate(hull_, S, i0, i1, k, k + 1, 0.16, 0.3)
        for k in (1, 2, 3):
            plate(win, S, 2.12, 3.25, k + (0.08 if k == 2 else 0), k + (0.48 if k == 2 else 0.94), 0.25, 0.28)
            if k == 2:
                plate(win, S, 2.12, 3.25, 2.52, 2.92, 0.25, 0.28)
            plate(hull_, S, 3.35, 4, k, k + 1, 0.12, 0.3)
        for sd in (0, 1):
            def side(x, y, sd=sd):  # x: 0 = behind the eye, 1 = the tip of the nose; y over the flank
                p, n = S(1 + 2.9 * x, y if sd == 0 else 5 - y)
                return p + n * 0.3, n
            upper = [(0.02, 0.62), (0.2, 0.42), (0.45, 0.33), (0.72, 0.33), (0.99, 0.42)]
            lower = [(0.99, 0.3), (0.75, 0.1), (0.5, 0.06), (0.25, 0.14), (0.1, 0.36)]
            # the hull bends at x = 0.345 and 0.69: the mouth is a strip that bends with it, eye and teeth stay between the bends
            yu = lambda x: float(np.interp(x, [p[0] for p in upper], [p[1] for p in upper]))
            yl = lambda x: float(np.interp(x, [p[0] for p in lower][::-1], [p[1] for p in lower][::-1]))
            cols = [0.02, 0.1, 0.2225, 0.345, 0.5, 0.69, 0.85, 0.99]
            P, n0 = [], side(0.5, 0.3)[1]
            for li in (0.2, -0.3):
                for x in cols:
                    for y in (yu(x), max(yl(x), 0.02) if x > 0.1 else yu(x) - (0.03 if x < 0.05 else 0.17)):
                        p, n = side(x, y)
                        P.append(p + n * li)
            c, q = len(cols), lambda i, k, l=0: l * 2 * c + 2 * i + k
            mesh(red, P, [(q(i, 0), q(i + 1, 0), q(i + 1, 1), q(i, 1)) for i in range(c - 1)], n0)
            for k in (0, 1):
                mesh(red, P, [(q(i, k), q(i + 1, k), q(i + 1, k, 1), q(i, k, 1)) for i in range(c - 1)], (0, 1 if k == 0 else -1, 0))
            ts = [0.1, 0.2225, 0.345, 0.46, 0.575, 0.69, 0.84, 0.985]
            for u0, u1 in zip(ts, ts[1:]):
                um = (u0 + u1) / 2
                decal(hull_, side, [(u0 + 0.006, yu(u0)), (u1 - 0.006, yu(u1)), (um, yu(um) - 0.6 * (yu(um) - yl(um)))], 0.36, 0.2, skirt=False)
            decal(hull_, side, oval(0.517, 0.72, 0.155, 0.21, 12), 0.26, 0.3)
            decal(dark, side, oval(0.56, 0.68, 0.08, 0.135, 10), 0.46, 0.3)
            decal(red, side, [(0.355, 0.78), (0.68, 0.86), (0.67, 1.0), (0.365, 1.0)], 0.52, 0.4)
        torus(red, (-25.7, 6.2, 0), 3.9, 0.7, (1, 0, 0), 10, 5)
        torn(-3.0, 1, 5)
        cable(dark, [(-20, 17, 5), (-21, 20, 5.4), (-23, 23, 6)], 0.2, 5)
        ball(lamp, (-23, 23.3, 6), 0.6, 1)
    # --- stern: engine block with three bells, a tail fin with a dish, cargo still strapped on
    with at(mat((9.9, -0.8, 0), roll=3, pitch=-4)):
        R = [sec(3), sec(9.5), sec(12.5, 1.06), sec(19, 1.06), sec(20.6, 0.9)]
        lm.loft(dark, R)
        S = surf(R)
        for i0, i1 in ((0, 1), (1, 2), (2, 3), (3, 4)):
            for k in range(8):
                if k in (0, 4):
                    f = (lambda v: v) if k == 0 else (lambda v: 5 - v)
                    plate(hull_, S, i0, i1, f(0.0), f(0.42), 0.16, 0.3)
                    plate(red, S, i0, i1, f(0.42), f(0.66), 0.1, 0.3)
                    plate(hull_, S, i0, i1, f(0.66), f(1.0), 0.16, 0.3)
                else:
                    plate(teal if i0 == 2 and k in (1, 3) else hull_, S, i0, i1, k, k + 1, 0.16, 0.3)
        for y, z, r in ((6.2, 5.4, 1.0), (6.2, -5.4, 1.0), (14.6, 0, 0.92)):
            lathe(hull_, [(2.8 * r, 0), (3.3 * r, 1.2), (4.2 * r, 3.2), (5.0 * r, 5.8), (4.3 * r, 5.8), (3.0 * r, 3.0)], 12, (19.6, y, z), (1, 0, 0))
            torus(red, (19.6 + 4.0, y, z), 4.62 * r, 0.45, (1, 0, 0), 12, 3)
            lathe(lamp, [(3.5 * r, 3.9), (2.6 * r, 5.0), (0.3, 6.6)], 10, (19.6, y, z), (1, 0, 0))
        hull(red, [(4, 19.4, -0.9), (4, 19.4, 0.9), (15.6, 19.8, -0.9), (15.6, 19.8, 0.9), (13, 29.5, -0.4), (13, 29.5, 0.4), (17.6, 29.5, -0.4), (17.6, 29.5, 0.4)])
        box(hull_, (15.4, 29.9, 0), (5.4, 0.9, 1.6), 0.2)
        dark.tube([(15, 30, 0), (14.6, 31.4, -0.3)], 0.35, segs=5)
        with at(look((14.4, 32.2, -0.7), (-0.5, 0.35, -1))):
            lathe(hull_, [(0.5, -0.1), (2.2, 0.5), (3.1, 1.5), (2.8, 1.6), (1.9, 0.9), (0.1, 0.5)], 12, (0, 0, 0), (0, 0, -1))
            dark.tube([(0, 0, -0.5), (0, 0, -2.3)], 0.14, segs=4)
            ball(lamp, (0, 0, -2.5), 0.5, 1)
        torn(3.0, -1, 9)
        for x, y in ((6.5, 16.6), (11, 16.6)):
            box(win, (x, y - 5.3, -11.3), (2.4, 1.3, 0.9), 0.2)
            box(win, (x, y - 5.3, 11.3), (2.4, 1.3, 0.9), 0.2)
    # the backbone that still ties them together, above the gap
    a, b = [(-13.2, 19.4, -1.8), (-6, 20.4, -1.6), (0, 19.8, -1.5), (6.5, 20.8, -1.6), (13.4, 20.2, -1.8)], []
    b = [(x, y + 0.2, -z) for x, y, z in a]
    top = [(x, y + 2.1, 0) for x, y, z in a]
    for line in (a, b, top):
        hull_.tube(line, 0.36, segs=4)
    for i in range(4):
        for l in (a, b):
            red.tube([l[i], top[i + 1]], 0.24, segs=3, caps=False)
            red.tube([l[i], top[i]], 0.24, segs=3, caps=False)
    for x, z, y in ((-9.6, -7, 13.5), (-9.4, 6, 15), (9.7, -6, 14.2)):
        cable(dark, [(x * 1.25, 18.4, z), (x, 17.2, z), (x * 1.02, y, z + 0.4)], 0.22, 6)
        ball(lamp, (x * 1.02, y - 0.3, z + 0.4), 0.5, 1)
    # spilled cargo
    for x, y, z, yaw, c in ((-15.4, 1.4, -13.2, 18, teal), (14.4, 1.7, -13.2, -10, teal), (13.8, 5.8, -13.0, 9, red), (13.4, 1.5, 12.9, 24, teal)):
        with at(mat((x, y, z), yaw=yaw)):
            box(c, (0, 0, 0), (6.2, 4.2, 4.0), 0.3)
            for s in (-1, 1):
                box(dark, (s * 1.9, 0, 0), (0.6, 4.6, 4.4), 0.1)
            box(win, (0, 0.5, -2.05), (1.3, 1.3, 0.3), 0.1)
    mound(sand, -29.5, -1, 8.5, 12.5, 3.6)
    mound(sand, 25, 0, 9.5, 12.6, 2.6)
    mound(sand, -15, 10.5, 6, 4, 2.6)


@model("Starship Graveyard", (42, 36, 14), 4500)
def engine_ring(m):
    """The drive ring of some gigantic ship, standing upright in the sand: sail through it."""
    glow = m.part("GlowRing", N_LIME, "Neon")
    jet = m.part("GlowJets", N_PINK, "Neon")
    yellow = m.part("Paint", (255, 190, 54), collide=True, fidelity="Default")
    white = m.part("Panel", WHITE)
    dark = m.part("Frame", DARK, collide=True, fidelity="Default")
    metal = m.part("Metal", METAL)
    sand = m.part("Sand", SAND, "Sand")
    CY, A0, A1, N = 12.4, -56, 236, 30
    PROF = [(15.7, -4.6), (17.4, -6.6), (20.0, -6.0), (21.3, -2.6), (20.9, 3.2), (19.2, 6.4), (16.9, 6.4), (15.7, 4.6)]

    def P(a, r, z):
        t = math.radians(a)
        return (math.cos(t) * r, CY + math.sin(t) * r, z)

    rings = [[P(lerp(A0, A1, i / N), r, z) for r, z in PROF] for i in range(N + 1)]
    lm.loft(dark, rings)
    S = surf(rings)
    bare = (18, 19, 20)  # the torn stretch, upper left as you come in
    for i in range(0, N, 2):
        hazard = i % 10 == 4
        for k, part in ((2, white), (3, yellow), (4, white if hazard else yellow)):
            if i in bare and k != 4 or i + 1 in bare and k == 3:
                continue
            plate(part, S, i, i + 2, k, k + 1, 0.2, 0.42, ni=2)
        plate(metal, S, i, i + 2, 0, 1, 0.12, 0.3, ni=2)
        plate(metal, S, i, i + 2, 5.1, 5.9, 0.12, 0.3, ni=2)
        plate(yellow, S, i, i + 2, 6, 7, 0.12, 0.3, ni=2)
        plate(glow, S, i, i + 2, 7.22, 7.78, 0.5, 0.18, ni=2, bev=0.3)
        plate(glow, S, i, i + 2, 1.3, 1.72, 0.0, 0.16, ni=2, bev=0.1)
        if i not in bare:
            with at(onring(lerp(A0, A1, i / N), 18.7, CY, -6.35)):
                box(metal, (0, 0, -0.2), (1.1, 3.4, 1.1), 0.2)
    # bones of the torn stretch
    for i in (18.3, 19.1, 20, 20.8, 21.5):
        a = lerp(A0, A1, i / N)
        metal.tube([P(a, 20.0, -5.6), P(a, 21.9 + (0.9 if i == 20 else 0), -2.4), P(a, 21.2, 2.6)], 0.38, segs=4)
    a = lerp(A0, A1, 19.4 / N)
    for da, r, z, e in ((-4, 21.5, -3, 24.6), (2, 21.6, 0, 25.4), (7, 21.4, -2.5, 23.8)):
        cable(metal, [P(a + da, r - 1.4, z), P(a + da + 1, r + 1.2, z - 0.4), P(a + da + 5, e, z - 1.8)], 0.2, 6)
        ball(jet, P(a + da + 5, e, z - 1.8), 0.55, 1)
    with at(onring(a + 14, 21.8, CY, -2.0) @ Matrix.Rotation(math.radians(-38), 4, "Z")):
        hull(yellow, [(-2.6, 0, -2.2), (2.8, 0.3, -2.6), (2.2, 0, 2.4), (-2.0, 0.2, 2.8), (-2.6, 0.5, -2.2), (2.8, 0.8, -2.6), (2.2, 0.5, 2.4), (-2.0, 0.7, 2.8)])
    # thruster pods
    for a in (12, 78, 168):
        with at(onring(a, 20.9, CY, 0.2) @ Matrix.Scale(0.88 if a != 78 else 1.0, 4)):
            box(dark, (0, 0.3, 0), (3.6, 1.6, 5.0), 0.3)
            lathe(white, [(1.0, -5.0), (2.0, -4.0), (2.3, -1.6), (2.2, 2.0), (1.7, 3.4)], 10, (0, 1.7, 0), (0, 0, 1))
            lathe(yellow, [(2.42, -2.6), (2.55, -2.2), (2.55, -1.0), (2.42, -0.6)], 10, (0, 1.7, 0), (0, 0, 1))
            lathe(metal, [(1.3, 3.2), (2.3, 5.8), (1.9, 5.8), (0.1, 4.2)], 10, (0, 1.7, 0), (0, 0, 1))
            lathe(jet, [(1.75, 5.2), (1.1, 6.0), (0.1, 7.0)], 8, (0, 1.7, 0), (0, 0, 1))
    mound(sand, -17.3, -0.2, 6.2, 7.4, 3.4)
    mound(sand, 17.3, 0.2, 6.2, 7.4, 2.6)
    for x, z, yaw in ((-19, -5.4, 30), (18.4, -5.2, -40)):
        with at(mat((x, 1.6, z), yaw=yaw, pitch=-28, roll=14)):
            hull(yellow if x < 0 else white, [(-2, -2, 0), (2.2, -2.2, 0), (1.7, 2.4, 0.2), (-1.4, 1.8, 0.2), (-2, -2, 0.5), (2.2, -2.2, 0.5), (1.7, 2.4, 0.7), (-1.4, 1.8, 0.7)])


@model("Starship Graveyard", (22, 24, 20), 2200)
def robot_head(m):
    """The head of a friendly giant robot, asleep in the sand with one eye still on; something small lives on top."""
    eye = m.part("GlowEye", N_CYAN, "Neon")
    glow = m.part("GlowBulb", N_LIME, "Neon")
    shell = m.part("Shell", (255, 128, 92), collide=True, fidelity="Default", smooth=40)
    face_ = m.part("Face", (246, 232, 214), smooth=40)
    dark = m.part("Dark", INK)
    metal = m.part("Metal", METAL)
    sand = m.part("Sand", SAND, "Sand")
    with at(mat((0.4, 7.6, 1.6), yaw=8, pitch=-7, roll=-9)):
        rbox(shell, (0, 0.6, 0), (17, 18.4, 14.5), 3.6)
        rbox(face_, (0, 0.6, -6.3), (14.6, 15.2, 3.4), 1.6)
        front = flat_map(Matrix.Translation((0, 0, -8.0)))
        # eyes: one on, one with its shutter half down
        for s in (-1, 1):
            c = (s * 3.65, 3.3, -8.0)
            lathe(metal, [(3.5, -0.3), (3.5, 0.7), (2.9, 1.2), (2.7, 0.5)], 16, c, (0, 0, -1))
            lathe(dark, [(2.8, 0.2), (2.8, 0.62)], 16, c, (0, 0, -1))
            e = flat_map(Matrix.Translation((c[0], c[1], -8.6)))
            if s < 0:
                decal(eye, e, oval(0, 0, 2.35, 2.35, 16), 0.2, 0.1, 0.5)
                decal(dark, e, oval(0.25, -0.15, 1.05, 1.25, 12), 0.62, 0.3, 0.12)
                decal(face_, e, oval(-0.75, 0.85, 0.55, 0.55, 8), 0.95, 0.5)
            else:
                stroke(eye, e, [(-1.7, -1.1), (-0.9, -1.55), (0, -1.7), (0.9, -1.55), (1.7, -1.1)], 0.34, 0.3)
                decal(shell, e, oval(0, -0.25, 2.85, 3.0, 12, 0, 0, 180), 0.75, 0.6, 0.5)
        # brows, cheeks, a grin of piano keys
        with at(mat((-3.8, 8.0, -8.0), roll=-13)):
            box(shell, (0, 0, -0.3), (5.6, 1.2, 1.5), 0.3)
        with at(mat((3.7, 7.1, -8.0), roll=-4)):
            box(shell, (0, 0, -0.3), (5.6, 1.2, 1.5), 0.3)
        smile = lambda x, y: (x, -3.7 + 0.042 * x * x + y * (1 - 0.008 * x * x))
        decal(dark, front, [smile(x, 1.15) for x in np.linspace(-5.9, 5.9, 9)] + [smile(x, -1.75) for x in np.linspace(5.3, -5.3, 9)], 0.16, 0.2)
        for k in range(8):
            x0 = -5.1 + k * 1.3
            if k == 5:
                continue
            decal(face_, front, [smile(x0 + 0.08, 0.8), smile(x0 + 1.16, 0.8), smile(x0 + 1.14, -1.35), smile(x0 + 0.1, -1.35)], 0.42, 0.3)
        # ears like headphones, rivets
        for s in (-1, 1):
            lathe(metal, [(3.6, 0), (3.6, 1.0), (2.9, 1.6)], 12, (s * 8.2, 2.4, 0.3), (s, 0, 0))
            lathe(shell, [(2.2, 1.4), (2.2, 2.2), (1.5, 2.6)], 10, (s * 8.2, 2.4, 0.3), (s, 0, 0))
            for y in (-5.0, 6.6):
                lathe(metal, [(0.62, 0), (0.4, 0.4)], 6, (s * 6.1, y + 0.4, -8.0), (0, 0, -1))
        # spring aerial with a bulb
        pts = [(math.cos(t * 1.55) * 0.75 - 4.4 - t * 0.02, 9.6 + t * 0.19, math.sin(t * 1.55) * 0.75) for t in range(0, 19)]
        metal.tube(pts, 0.2, segs=4)
        lathe(metal, [(1.7, -0.3), (1.4, 0.5)], 8, (-4.4, 9.7, 0))
        ball(glow, (-4.8, 14.3, 0), 1.35, 2)
        # a small tenant with one eye, sitting on the head
        ball(sand, (3.6, 9.9, -2.4), 2.3, 2, (1, 0.35, 1))
        ball(glow, (3.6, 11.4, -2.6), 1.45, 2, (1, 0.95, 1))
        tm = ball_map((3.6, 11.4, -2.6), 1.45, (0.12, 0.1, -1))
        decal(face_, tm, oval(0, 0.25, 0.8, 0.8, 10), 0.14, 0.3, 0.1)
        decal(dark, tm, oval(0.08, 0.2, 0.38, 0.45, 8), 0.3, 0.3)
        for s in (-1, 1):
            shell.tube([(3.6 + s * 0.6, 12.6, -2.6), (3.6 + s * 1.0, 13.5, -2.7)], [0.16, 0.1], segs=4)
            ball(shell, (3.6 + s * 1.05, 13.7, -2.7), 0.36, 1)
    mound(sand, 0, 0.6, 11.2, 9.6, 2.5, rows=((1.0, -1.0), (0.93, 0.15), (0.72, 0.75), (0.4, 1.0)))
    mound(sand, 6.5, -5.6, 4.4, 3.2, 1.7)


def gourd(parts, m, prof, lobes=6, sub=2, amp=0.1, twist=0.0):
    """ribbed pod: prof = [(radius, height)]; the parts share its stripes"""
    n = lobes * sub
    with at(m):
        for q, part in enumerate(parts):
            P, F = [], []
            for i, (r, y) in enumerate(prof):
                for k in range(n):
                    a = TAU * k / n + twist * i
                    w = r * (1 + amp * (1 if k % sub else -1))
                    P.append((math.cos(a) * w, y, math.sin(a) * w))
            for i in range(len(prof) - 1):
                for k in range(n):
                    if (k // sub) % len(parts) == q:
                        l = (k + 1) % n
                        F.append((i * n + k, i * n + l, (i + 1) * n + l, (i + 1) * n + k))
            mid = sum(y for r, y in prof) / len(prof)
            mesh(part, P, F, lambda c: Vector((c.x, (c.y - mid) * 0.3, c.z)))


@model("Starship Graveyard", (14, 15, 12), 2200)
def alien_pods(m):
    """A family of leathery pods with curly tops; one has popped open and somebody is having a look."""
    goo = m.part("GlowGoo", N_LIME, "Neon", smooth=60)
    skin = m.part("Skin", (168, 58, 156), collide=True, fidelity="Default", smooth=50)
    light = m.part("SkinLight", (240, 128, 190), smooth=50)
    root = m.part("Roots", (74, 46, 116))
    white = m.part("Eye", (250, 248, 252), smooth=60)
    ink = m.part("Pupil", INK)
    for x, z, h, w, lean, yaw in ((2.4, 2.6, 13.6, 3.1, 6, 20), (-3.5, 2.4, 10.2, 2.7, -8, 140), (4.8, -1.6, 6.6, 2.0, 12, 250), (-4.9, -2.0, 5.0, 1.6, -11, 80)):
        mt = mat((x, 0, z), roll=-lean) @ Matrix.Rotation(math.radians(yaw), 4, "Y")
        gourd((skin, light), mt, [(w * 0.5, 0.0), (w * 0.95, h * 0.12), (w * 1.08, h * 0.3), (w * 0.9, h * 0.5), (w * 0.5, h * 0.68), (w * 0.2, h * 0.8)], 6, 2, 0.05, 0.1)
        with at(mt):
            q = h * 0.08
            pts = [(0, h * 0.78, 0), (0.05 * h, h * 0.88, 0)] + [(0.05 * h + q * 1.15 + math.cos(t) * q * (1.15 - 0.11 * i), h * 0.92 + math.sin(t) * q * (1.15 - 0.11 * i), 0)
                                                                for i, t in enumerate(np.linspace(PI, -PI * 0.75, 7))]
            skin.tube(pts, [w * 0.24 * (1 - 0.085 * i) for i in range(len(pts))], segs=5)
        for k in range(3):
            a = 120 * k + yaw
            p = Vector((x, 0, z))
            root.tube([p + Vector(pol(a, w * 0.6, 1.1)), p + Vector(pol(a + 14, w * 1.25, 0.5)), p + Vector(pol(a + 34, w * 1.6, -0.6))], [0.55, 0.4, 0.14], segs=4)
    # the open one: a purse-mouthed pod, the lid thrown back
    c = Vector((-0.4, 0, -2.6))
    with at(mat(c, pitch=0)):
        cup = [(1.7, -0.6), (3.0, 0.7), (3.45, 2.2), (3.2, 3.5)]
        gourd((skin, light), Matrix.Identity(4), cup, 8, 2, 0.04)
        torus(light, (0, 3.55, 0), 3.05, 0.5, n=14, m=4)
        lathe(goo, [(2.9, 2.9), (2.7, 3.7), (0.2, 3.95)], 14)
        with at(mat((0, 3.6, 2.7), pitch=62)):
            gourd((skin, light), Matrix.Identity(4), [(3.1, 0.0), (2.9, 1.2), (2.1, 2.5), (0.9, 3.4), (0.1, 3.6)], 8, 2, 0.04)
            lathe(root, [(2.95, 0.12), (0.2, 0.3)], 14)
            torus(light, (0, 0, 0), 3.05, 0.45, n=14, m=4)
        # the baby: goo head, one enormous eye, two fingers over the edge
        ball(goo, (0, 4.6, -0.3), 1.95, 2, (1.05, 0.95, 1))
        bm_ = ball_map((0, 4.6, -0.3), 1.98, (0.1, 0.12, -1))
        decal(white, bm_, oval(0, 0.25, 1.15, 1.15, 12), 0.2, 0.4, 0.22)
        decal(ink, bm_, oval(0.12, 0.2, 0.58, 0.68, 10), 0.46, 0.4, 0.08)
        decal(white, bm_, oval(-0.12, 0.5, 0.18, 0.18, 6), 0.68, 0.3)
        for s in (-1, 1):
            goo.tube([(s * 0.7, 6.2, -0.3), (s * 1.0, 7.1, -0.5)], [0.2, 0.14], segs=4)
            ball(goo, (s * 1.05, 7.35, -0.5), 0.38, 1)
            for f in (0, 0.62):
                goo.tube([(s * (1.7 + f), 3.6, -2.3 + f * 0.6), (s * (1.75 + f), 4.2, -2.75 + f * 0.6), (s * (1.8 + f), 3.5, -3.2 + f * 0.6)], [0.24, 0.27, 0.22], segs=4)
        # drips over the lip, and the puddle they made
        for a, l in ((-116, 1.7), (-70, 2.5), (-24, 1.4), (196, 2.1)):
            p = [Vector(pol(a, r, y)) for r, y in ((2.9, 3.9), (3.55, 3.85), (3.72, 3.2), (3.66, 3.3 - l))]
            goo.tube(p, [0.34, 0.42, 0.34, 0.5], segs=5)
    decal(goo, lambda x, y: (Vector((x, 0, y)), Vector((0, 1, 0))), [(-0.4 + math.cos(t) * (4.6 + 0.8 * math.sin(3 * t)), -3.7 + math.sin(t) * (2.2 + 0.4 * math.sin(4 * t + 1))) for t in np.linspace(0, TAU, 16, False)], 0.2, 0.5, 0.05)


def leaf(part, pts, w, side, curl=0.25, n=6):
    """thick pointed leaf along a path: two raised halves"""
    P = [Vector(p[:3]) for p in spline(pts, n)]
    rings = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        s = Vector(side)
        s = (s - t * s.dot(t)).normalized()
        u = s.cross(t)
        if u.y < 0:
            u = -u
        f = max(0.05, math.sin(PI * (0.1 + 0.9 * i / (n - 1))) ** 0.75) * w
        rings.append([tuple(p - s * f + u * f * curl), tuple(p + u * 0.1), tuple(p + s * f + u * f * curl), tuple(p - u * 0.24)])
    lm.loft(part, rings)


def dish_flower(stem, cup, inner, glow, tip, facing, r):
    """satellite dish that is a flower: a scalloped bowl, three stamens holding a glowing receiver"""
    with at(look(tip, facing)):
        z = lambda q: -0.46 * r * (q ** 2)
        n = 16
        rim = [(math.cos(TAU * k / n) * r * (1.07 if k % 2 else 0.88), math.sin(TAU * k / n) * r * (1.07 if k % 2 else 0.88)) for k in range(n)]

        def bowl(part, rows, sign):
            P = [(x * q, y * q, z(q) + dz) for q, dz in rows for x, y in rim] + [(0, 0, z(rows[-1][0]) + rows[-1][1])]
            F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rows) - 1) for k in range(n)]
            b = (len(rows) - 1) * n
            mesh(part, P, F + [(b + k, b + (k + 1) % n, len(P) - 1) for k in range(n)], lambda c: Vector((c.x, c.y, sign * r * (4 if sign < 0 else 0.6))))
        bowl(cup, [(0.8, -0.03), (1.0, -0.1), (1.0, 0.14), (0.3, 0.46)], 1)
        bowl(inner, [(0.8, -0.03), (0.42, -0.06), (0.1, -0.02)], -1)
        for k in range(3):
            a = TAU * k / 3 + 0.5
            stem.tube([(math.cos(a) * r * 0.6, math.sin(a) * r * 0.6, z(0.6)), (0, 0, -r * 0.98)], 0.045 * r + 0.05, segs=3)
        ball(glow, (0, 0, -r * 1.02), 0.27 * r, 2)


@model("Starship Graveyard", (9, 21, 9), 2200)
def antenna_plant(m):
    """An alien plant that grew satellite dishes for flowers. It is listening."""
    glow = m.part("GlowBulbs", N_LIME, "Neon", smooth=60)
    stem = m.part("Stem", (40, 142, 132), smooth=50)
    leaf_ = m.part("Leaf", (110, 206, 120))
    cup = m.part("Dish", (246, 236, 224), smooth=50)
    inner = m.part("DishInner", (255, 108, 168), smooth=50)
    metal = m.part("Metal", METAL)
    main = spline([(0.3, -0.8, 0.4, 1.0), (-0.9, 4, 0.2, 0.8), (0.9, 9, 0.6, 0.62), (-0.4, 13.6, 0.4, 0.5), (0.2, 16.6, 0.0, 0.42)], 13)
    stem.tube([p[:3] for p in main], [p[3] for p in main], segs=7)
    dish_flower(metal, cup, inner, glow, (0.15, 17.3, -0.2), (0.15, 0.62, -1), 3.5)
    arms = [((-0.8, 6.0, 0.3), (-2.2, 7.4, -0.4), (-2.6, 9.4, -0.9), (-0.7, 0.45, -0.8), 2.0), ((0.8, 9.6, 0.6), (2.3, 10.6, 0.2), (2.6, 12.4, -0.2), (0.65, 0.4, -0.8), 2.1),
            ((0.0, 11.6, 0.6), (-0.6, 12.6, 2.2), (-1.0, 14.0, 2.7), (-0.4, 0.4, 1), 1.9)]
    for a, b, c, f, r in arms:
        stem.tube([p for p in spline([a, b, c], 6)], [0.4, 0.36, 0.32, 0.29, 0.26, 0.24], segs=6)
        dish_flower(metal, cup, inner, glow, Vector(c) + Vector(f) * 0.3, f, r)
    for i in (3, 7, 10):
        p, q = Vector(main[i][:3]), Vector(main[i + 1][:3])
        lathe(metal, [(main[i][3] * 1.25, -0.25), (main[i][3] * 1.5, 0), (main[i][3] * 1.25, 0.25)], 8, p, q - p)
    # curly feelers with lights
    for a, y, r in ((200, 3.4, 2.8), (20, 5.0, 3.0), (100, 8.6, 2.6)):
        o = Vector(pol(a, 0.3, y))
        d = Vector(pol(a, 1))
        pts = [o, o + d * r * 0.6 + Vector((0, 0.9, 0)), o + d * r + Vector((0, 0.7, 0)), o + d * r * 1.18 + Vector((0, 0.0, 0)), o + d * r * 0.98 + Vector((0, -0.35, 0))]
        stem.tube(spline(pts, 7), [0.24, 0.21, 0.18, 0.16, 0.14, 0.13, 0.12], segs=4)
        ball(glow, tuple(o + d * r * 0.95 + Vector((0, -0.5, 0))), 0.42, 1)
    for k in range(6):
        a = 60 * k + 18
        t = math.radians(a)
        l = 4.1 if k % 2 else 3.5
        leaf(leaf_, [pol(a, 0.6, -0.4), pol(a, l * 0.45, 1.9 + (k % 3) * 0.3), pol(a, l * 0.85, 1.7), pol(a, l * 1.06, 0.2)], 1.15, (-math.sin(t), 0, math.cos(t)))


@model("Starship Graveyard", (22, 0.7, 18), 2200)
def goo_pool(m):
    """A puddle of bubbling goo that looks back at you."""
    goo = m.part("GlowGoo", N_LIME, "Neon", smooth=50)
    hot = m.part("GlowSwirl", (214, 240, 10), "Neon")
    rim = m.part("Rim", (52, 138, 60), smooth=50)
    white = m.part("Eye", (250, 248, 252), smooth=60)
    ink = m.part("Pupil", INK)
    floor = lambda x, y: (Vector((x, 0, y)), Vector((0, 1, 0)))
    edge = lambda t: 1 + 0.12 * math.sin(3 * t + 0.6) + 0.07 * math.sin(5 * t + 2) + 0.04 * math.sin(8 * t)
    T = list(np.linspace(0, TAU, 40, False))
    P, F = [], []
    for q, y in ((1.0, -0.3), (0.985, 0.1), (0.945, 0.26), (0.9, 0.12)):
        P += [(math.cos(t) * 10.4 * edge(t) * q, y, math.sin(t) * 8.6 * edge(t) * q) for t in T]
    for i in range(3):
        F += [(i * 40 + k, i * 40 + (k + 1) % 40, (i + 1) * 40 + (k + 1) % 40, (i + 1) * 40 + k) for k in range(40)]
    mesh(rim, P, F, (0, 1, 0))
    decal(goo, floor, [(math.cos(t) * 10.4 * edge(t) * 0.925, math.sin(t) * 8.6 * edge(t) * 0.925) for t in T], 0.16, 0.2, 0.08)
    for cx, cz, r, a0 in ((-4.6, 2.6, 2.6, 20), (5.4, -2.6, 2.2, 200), (3.6, 4.2, 1.6, 100)):
        pts = [(cx + math.cos(math.radians(a0) + t * 0.62) * r * (1 - t * 0.072), cz + math.sin(math.radians(a0) + t * 0.62) * r * (1 - t * 0.072)) for t in range(12)]
        stroke(hot, floor, pts, 0.24, 0.32, 0.0, taper=True)
    for x, z, r in ((-7.2, -1.6, 0.9), (-2.2, 5.6, 0.75), (7.6, 1.4, 0.95), (6.2, 3.3, 0.5), (1.0, -5.9, 0.7), (-5.6, -3.9, 0.55), (0.6, 2.6, 0.6), (-8.2, 1.0, 0.45), (8.4, -1.6, 0.4)):
        lathe(goo, [(r * 1.04, 0.1), (r * 0.94, 0.42), (r * 0.6, 0.66), (0.05, 0.76)], 9, (x, 0, z))
        decal(hot, lambda a, b, r=r: (Vector((a, 0.64 if r > 0.5 else 0.6, b)), Vector((0, 1, 0))), oval(x - r * 0.3, z - r * 0.3, r * 0.26, r * 0.26, 6), 0.12, 0.2)
    # two eyes and a smile floating in it
    for s in (-1, 1):
        lathe(white, [(1.35, 0.1), (1.25, 0.42), (0.85, 0.6), (0.1, 0.66)], 12, (s * 1.75, 0, -1.7))
        decal(ink, lambda x, y: (Vector((x, 0.56, y)), Vector((0, 1, 0))), oval(s * 1.55, -1.95, 0.62, 0.66, 10), 0.16, 0.3)
    stroke(ink, floor, [(x, -3.7 - 0.9 * math.cos(x * 0.72)) for x in np.linspace(-1.9, 1.9, 8)], 0.26, 0.34, 0.0, taper=True)


@model("Starship Graveyard", (11, 10, 14), 2200)
def escape_pod(m):
    """An escape pod sitting on its own rubber ring; somebody inside is pressed against the porthole."""
    port = m.part("GlowPorthole", N_CYAN, "Neon")
    lamp = m.part("GlowBeacon", N_PINK, "Neon")
    white = m.part("Hull", WHITE, collide=True, fidelity="Default")
    red = m.part("Paint", (255, 96, 74), smooth=50)
    dark = m.part("Dark", INK)
    metal = m.part("Metal", METAL)
    sand = m.part("Sand", SAND, "Sand")
    # the rubber ring, striped
    with at(mat((0, 1.5, 0.2), pitch=5, scale=(1, 1, 1.2))):
        n, m_ = 24, 8
        rings = [[((4.0 + math.cos(TAU * j / m_) * 1.45) * math.cos(TAU * i / n), math.sin(TAU * j / m_) * 1.45, (4.0 + math.cos(TAU * j / m_) * 1.45) * math.sin(TAU * i / n)) for j in range(m_)] for i in range(n)]
        for q, part in enumerate((red, white)):
            P = [p for r in rings for p in r]
            F = [(i * m_ + j, i * m_ + (j + 1) % m_, ((i + 1) % n) * m_ + (j + 1) % m_, ((i + 1) % n) * m_ + j) for i in range(n) if (i // 3) % 2 == q for j in range(m_)]
            mesh(part, P, F, lambda c: c - Vector((c.x, 0, c.z)).normalized() * 4.0)
    with at(mat((0, 5.0, 0.3), pitch=9)):
        # local axis: the nose (with the porthole) looks to -Z
        N = 12
        prof = [(2.6, 5.6), (3.5, 4.6), (4.1, 1.6), (4.1, -2.2), (3.7, -4.2), (3.0, -5.4)]
        rings = [[(math.cos(TAU * (k + 0.5) / N) * r, math.sin(TAU * (k + 0.5) / N) * r, z) for k in range(N)] for r, z in prof]
        lm.loft(dark, rings)
        S = surf(rings)
        for k in range(0, N, 2):
            plate(white, S, 1, 2, k, k + 2, 0.12, 0.28, nk=2)
            plate(red if k % 4 == 0 else white, S, 2, 3, k, k + 2, 0.12, 0.28, nk=2)
            plate(white, S, 3, 4, k, k + 2, 0.12, 0.28, nk=2)
        # porthole
        lathe(metal, [(3.3, 5.0), (3.4, 5.7), (2.9, 6.2), (2.5, 5.9)], 14, (0, 0, 0), (0, 0, -1))
        lathe(port, [(2.65, 5.5), (2.5, 5.95), (0.2, 6.3)], 14, (0, 0, 0), (0, 0, -1))
        w = flat_map(Matrix.Translation((0, 0, -6.0)))
        for k in range(6):
            a = 60 * k + 30
            lathe(red, [(0.34, 0), (0.24, 0.35)], 5, (math.cos(math.radians(a)) * 3.05, math.sin(math.radians(a)) * 3.05, -5.95), (0, 0, -1))
        # who is that? big ears, two round eyes, both hands on the glass
        decal(dark, w, [(-1.35, -1.75), (1.35, -1.75), (1.5, -0.6), (1.35, 0.35), (1.75, 1.45), (0.65, 0.85), (-0.65, 0.85), (-1.75, 1.45), (-1.35, 0.35), (-1.5, -0.6)], 0.34, 0.1)
        for s in (-1, 1):
            decal(white, w, oval(s * 0.62, -0.25, 0.46, 0.52, 9), 0.52, 0.2)
            decal(dark, w, oval(s * 0.5, -0.3, 0.2, 0.26, 7), 0.62, 0.2)
        # engine end, fins, a hatch, a beacon
        lathe(metal, [(1.4, 5.4), (2.4, 7.2), (2.0, 7.2), (0.2, 6.0)], 10, (0, 0, 0), (0, 0, 1))
        lathe(lamp, [(1.7, 6.5), (0.9, 7.0), (0.1, 7.3)], 8, (0, 0, 0), (0, 0, 1))
        for a in (90, 210, 330):
            with at(Matrix.Rotation(math.radians(a - 90), 4, "Z")):
                hull(red, [(-0.25, 3.6, 0.8), (0.25, 3.6, 0.8), (-0.25, 3.0, 5.4), (0.25, 3.0, 5.4), (-0.15, 5.0 if a != 90 else 5.4, 6.4), (0.15, 5.0 if a != 90 else 5.4, 6.4), (-0.15, 4.4, 4.0), (0.15, 4.4, 4.0)])
        lathe(metal, [(0.8, 3.9), (0.6, 4.5)], 8, (0, 0, -1.6))
        ball(lamp, (0, 4.75, -1.6), 0.62, 2, (1, 1.1, 1))
        for s in (-1, 1):
            lathe(metal, [(1.35, 3.9), (1.35, 4.35), (1.0, 4.55)], 8, (0, 0, -0.3), (s, 0, 0))
            lathe(port, [(0.9, 4.4), (0.7, 4.68)], 8, (0, 0, -0.3), (s, 0, 0))
    mound(sand, 0, 4.4, 5.2, 3.0, 1.5)
    mound(sand, -3.6, -3.4, 2.4, 2.2, 0.8, n=9)


@model("Starship Graveyard", (9, 9, 7), 900)
def power_cells(m):
    """Three giant alien batteries: one full, one nearly empty, one cracked and leaking."""
    cell = m.part("GlowCells", N_LIME, "Neon")
    low = m.part("GlowLow", N_PINK, "Neon")
    case = m.part("Case", (76, 68, 122), collide=True, fidelity="Default")
    metal = m.part("Metal", SILVER)
    yellow = m.part("Band", (255, 190, 54))

    def battery(mt, h, bars, glow, r=1.9, cracked=False):
        with at(mt):
            n = 8
            lathe(case, [(r * 0.94, 0.5), (r * 0.94, h - 0.5)], n, phase=PI / 8)
            lathe(metal, [(r * 1.1, 0), (r * 1.1, 0.7), (r * 0.96, 0.9)], n, phase=PI / 8)
            lathe(metal, [(r * 0.96, h - 0.9), (r * 1.1, h - 0.7), (r * 1.1, h - 0.15), (r * 0.98, h)], n, phase=PI / 8)
            lathe(metal, [(0.75, h), (0.6, h + 0.65)], 5)
            lathe(yellow, [(r * 1.0, h * 0.7), (r * 1.0, h * 0.7 + 0.7)], n, phase=PI / 8)
            top = h * 0.66
            for k in range(4):
                y = 1.25 + k * (top - 1.25) / 4
                hh = (top - 1.25) / 4 - 0.22
                if k < bars:
                    box(glow, (0, y + hh / 2, -r * 0.9), (1.25, hh, 0.5), 0.08)
                    lm.loft(glow, [[(sx * 0.6, yy, r * 0.9 + sz * 0.25) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for yy in (y, y + hh)])
            if cracked:
                f = lambda x, y: (Vector((r * 0.88, y, x)), Vector((1, 0, 0)))
                stroke(glow, f, [(0.1, 5.4), (-0.4, 4.4), (0.35, 3.6), (-0.3, 2.6), (0.2, 1.6)], 0.24, 0.16)
    battery(mat((-1.5, -0.6, 0.9), roll=-4, yaw=8), 8.6, 4, cell)
    battery(mat((2.7, -0.4, 0.2), roll=24, pitch=6, yaw=-12), 6.6, 1, low, 1.7)
    battery(mat((-3.6, 1.0, -2.2), yaw=6, roll=-90) @ Matrix.Rotation(math.radians(200), 4, "Y"), 6.2, 2, cell, 1.55, cracked=True)
    fl = lambda x, y: (Vector((x, 0, y)), Vector((0, 1, 0)))
    decal(cell, fl, [(1.9 + math.cos(t) * (2.2 + 0.4 * math.sin(3 * t)), -2.4 + math.sin(t) * (1.1 + 0.2 * math.sin(2 * t))) for t in np.linspace(0, TAU, 8, False)], 0.16, 0.3, 0.06)
    cable(yellow, [(-1.0, 8.3, 0.9), (-2.6, 8.9, 0.7), (-4.0, 6.6, 0.4), (-4.4, 2.4, 0.2), (-4.9, 0.3, -1.0), (-4.8, 0.3, -2.6)], 0.2, 7, 3)
    lm.loft(metal, [[(-4.8 + sx * 0.42, 0.3 + sy * 0.32, z_) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z_ in (-2.5, -3.5)])


# ---------------------------------------------------------------------------------------------
# GALAXY'S EDGE
# ---------------------------------------------------------------------------------------------
@model("Galaxy's Edge", (48, 42, 12), 4500)
def star_gate(m):
    """A round gateway held up by two pairs of stone tusks, with an eye that is also a star on top."""
    glow = m.part("GlowSymbols", N_CYAN, "Neon")
    gem = m.part("GlowGems", N_PINK, "Neon")
    stone = m.part("Stone", STONE, collide=True, fidelity="Default")
    dark = m.part("StoneDark", STONE_D, collide=True, fidelity="Default")
    gold = m.part("Gold", GOLD)
    ink = m.part("Pupil", INK)
    CY, A0, A1, N = 13.2, -54, 234, 32

    def P(a, r, z):
        t = math.radians(a)
        return (math.cos(t) * r, CY + math.sin(t) * r, z)

    def band(part, prof, n=N, a0=A0, a1=A1):
        lm.loft(part, [[P(lerp(a0, a1, i / n), r, z) for r, z in prof] for i in range(n + 1)])
    band(dark, [(17.6, -2.1), (18.3, -2.5), (21.2, -2.5), (21.9, -2.0), (21.9, 2.0), (21.2, 2.5), (18.3, 2.5), (17.6, 2.1)])
    band(gold, [(17.1, -3.1), (18.0, -3.1), (18.0, 3.1), (17.1, 3.1)])
    band(gem, [(17.0, -0.7), (17.3, -1.0), (17.3, 1.0), (17.0, 0.7)])
    # carved blocks with alien signs, front and back
    names = ["fish", "saucer", "spiral", "eye", "planet", "squid", "bolt", "crown", "moon", "planet", "saucer", "eye"]
    step = 21.0
    for i in range(12):
        a = 90 + (i - 5.5) * step
        for s in (-1, 1):
            secs = []
            for q in (-1, 0, 1):
                aa = a + q * step * 0.42
                inset = 0.0 if abs(q) < 1 else 0.12
                secs.append([P(aa, 18.35 + inset, s * 2.4), P(aa, 21.5 - inset, s * 2.4), P(aa, 21.3 - inset, s * 3.05), P(aa, 18.55 + inset, s * 3.05)])
            lm.loft(stone, secs)
            with_ = onring(a, 19.95, CY, s * 3.03) @ (Matrix.Identity(4) if s < 0 else Matrix.Rotation(PI, 4, "Y"))
            glyph(glow, flat_map(with_), names[i], 1.3, 0.28, 0.2)
    # golden arrows clasping the rim, a gem in each
    for i in range(1, 12):
        a = 90 + (i - 6) * step
        if i == 6:
            continue
        with at(onring(a, 21.7, CY)):
            for s in (-1, 1):
                hull(gold, [(-1.9, 1.5, s * 2.6), (1.9, 1.5, s * 2.6), (1.15, -1.3, s * 2.6), (-1.15, -1.3, s * 2.6), (0, -3.5, s * 2.9), (-1.4, 1.3, s * 3.9), (1.4, 1.3, s * 3.9), (0, -2.5, s * 3.7)])
                hull(gem, [(-0.62, 0.75, s * 3.8), (0.62, 0.75, s * 3.8), (0, -1.5, s * 3.7), (0, 0.1, s * 4.35)])
            hull(gold, [(x * 1.8, y, z * 2.8) for x in (-1, 1) for y in (0.45, 1.65) for z in (-1, 1)])
    # the star eye
    with at(mat((0, 37.4, 0))):
        star(gold, (0, 0, 0), 5.0, 2.7, 1.5, 8)
        hull(gold, [(-3.4, -2.4, -2.2), (3.4, -2.4, -2.2), (-3.4, -2.4, 2.2), (3.4, -2.4, 2.2), (-1.6, -4.6, -3.2), (1.6, -4.6, -3.2), (-1.6, -4.6, 3.2), (1.6, -4.6, 3.2), (0, 0.4, -1), (0, 0.4, 1)])
        for s in (-1, 1):
            f = flat_map(mat((0, 0, s * 1.05), yaw=0 if s < 0 else 180))
            decal(ink, f, [(-2.7, 0), (-1.3, 1.25), (0, 1.6), (1.3, 1.25), (2.7, 0), (1.3, -1.25), (0, -1.6), (-1.3, -1.25)], 0.55, 0.5)
            decal(gem, f, oval(0, 0, 1.25, 1.25, 12), 0.75, 0.3, 0.25)
            decal(ink, f, oval(0, 0, 0.32, 0.95, 8), 1.1, 0.3)
            decal(glow, f, oval(0.5, 0.5, 0.22, 0.22, 6), 1.2, 0.3)
    # pylons: stacked stone feet, and a pair of tusks each that curl over the ring
    for s in (-1, 1):
        for y0, y1, x0, x1, d0, d1, part in ((-1, 3.4, 15.6, 24.0, 6.0, 5.6, stone), (3.4, 4.6, 16.0, 23.4, 5.0, 5.0, gold), (4.6, 9.2, 16.2, 23.4, 5.2, 4.4, stone), (9.2, 13.0, 17.0, 23.3, 3.9, 3.5, dark)):
            if y0 < 0:
                hull(part, [(s * x, y, z * d) for x, d, y in ((x0, d0, y0), (x1, d0, y0), (x0 + 0.3, d1, y1), (x1 - 0.4, d1, y1)) for z in (-1, 1)] + [(s * (x0 - 0.3), 1.2, z * (d0 - 1.5)) for z in (-1, 1)])
            else:
                hull(part, [(s * x, y, z * d) for x, d, y in ((x0, d0, y0), (x1, d0, y0), (x0 + 0.3, d1, y1), (x1 - 0.3, d1, y1)) for z in (-1, 1)])
        for z in (-1, 1):
            path = spline([(s * 21.2, 8.0, z * 4.3), (s * 23.0, 14.0, z * 4.9), (s * 22.6, 20.0, z * 5.0), (s * 19.6, 25.2, z * 4.6), (s * 16.8, 27.2, z * 4.2)], 9)
            sweep(stone, path, [(lerp(1.7, 0.12, (i / 8) ** 1.4), lerp(1.5, 0.12, (i / 8) ** 1.4)) for i in range(9)], (0, 0, 1), 6)
            for i in (2, 4):
                p, q = Vector(path[i]), Vector(path[i + 1])
                r = lerp(1.75, 0.12, (i / 8) ** 1.4)
                lathe(gold, [(r * 1.0, -0.35), (r * 1.2, -0.2), (r * 1.2, 0.2), (r * 1.0, 0.35)], 6, p, q - p)
            f = flat_map(mat((s * 18.35, 6.8, z * 4.8), yaw=0 if z < 0 else 180, pitch=-10))
            glyph(glow, f, "crown" if s > 0 else "squid", 1.3, 0.27, 0.24)
            f = flat_map(mat((s * 19.8, 1.4, z * 5.85), yaw=0 if z < 0 else 180, pitch=-5))
            stroke(gem, f, [(-2.6, 0), (-1.3, 0.75), (0, 0), (1.3, 0.75), (2.6, 0)], 0.24, 0.24)


@model("Galaxy's Edge", (34, 24, 34), 4500)
def ring_planet(m):
    """A small striped planet with a tilted ring, a proud moon and one big curious storm."""
    ring_ = m.part("GlowRing", N_PINK, "Neon")
    deep = m.part("BandDeep", (44, 96, 190), collide=True, fidelity="Default", smooth=60)
    teal = m.part("BandTeal", (54, 196, 204), smooth=60)
    mint = m.part("BandMint", (176, 246, 214), smooth=60)
    ice = m.part("RingIce", (206, 176, 250))
    ice2 = m.part("RingDust", (132, 96, 214))
    storm = m.part("Storm", (255, 146, 160), smooth=60)
    C = (0, 11.4, 0)
    T = Matrix.Translation(C) @ Matrix.Rotation(math.radians(25), 4, "X") @ Matrix.Rotation(math.radians(22), 4, "Z")
    globe([deep, teal, mint, teal, deep, mint, teal, deep], (0, 0, 0), 10.6, [-58, -40, -22, -4, 15, 30, 56], 28, 9, 5.5, 0.6, T)
    with at(T):
        f = ball_map((0, 0, 0), 10.6, (0.22, -0.42, -1))
        decal(mint, f, oval(0, 0, 3.7, 2.5, 16, -8), 0.14, 0.4, 0.1)
        decal(storm, f, oval(0, 0, 3.0, 1.95, 16, -8), 0.28, 0.4, 0.12)
        pts = [(math.cos(t * 0.6) * (0.2 + t * 0.2) * 1.0, math.sin(t * 0.6) * (0.2 + t * 0.2) * 0.62) for t in range(0, 13)]
        stroke(mint, f, pts, 0.2, 0.52, -0.2, taper=True)
        f2 = ball_map((0, 0, 0), 10.6, (-0.5, 0.2, 1))
        decal(storm, f2, oval(0, 0, 2.4, 1.5, 14, 10), 0.2, 0.4, 0.1)
        decal(mint, f2, oval(4.4, -2.4, 1.3, 0.8, 10, 10), 0.2, 0.4, 0.1)
        disc_ring(ice, (0, 0, 0), 12.4, 14.1, 0.34, 40)
        disc_ring(ring_, (0, 0, 0), 14.45, 14.95, 0.42, 40)
        disc_ring(ice2, (0, 0, 0), 15.3, 17.0, 0.34, 40)
        for k in range(16):  # boulders riding on the ring
            a = 360 * k / 16 + U(-8, 8)
            r = U(12.8, 16.6)
            rock(ice if r > 15.2 else ice2, pol(a, r, U(0.1, 0.4)), U(0.45, 0.95), n=8)
        ball(mint, pol(-62, 16.1, 1.5), 1.5, 2)
        ball(storm, pol(-50, 16.1, 0.9), 0.7, 2)


@model("Galaxy's Edge", (22, 22, 22), 2200)
def living_planet(m):
    """A tiny planet having a nap: seas, hills, trees, one lit cottage, clouds for a blanket."""
    lamp = m.part("GlowWindows", N_GOLD, "Neon")
    sea = m.part("Sea", (46, 146, 236), collide=True, fidelity="Default", smooth=60)
    land = m.part("Land", (104, 214, 92), smooth=28)
    hill = m.part("Hills", (146, 104, 190))
    white = m.part("Clouds", (250, 252, 255), smooth=60)
    face = m.part("Face", (24, 40, 104))
    cheek = m.part("Cheeks", (255, 136, 160), smooth=60)
    R, C = 9.0, Vector((0, 10.6, 0))
    ball(sea, tuple(C), R, 3)
    # land: the same ball with its continents pushed out through the sea
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=3, radius=1.0)
    seeds = [((-0.15, 1, -0.1), 0.62), ((1, 0.1, 0.1), 0.5), ((-1, -0.15, 0.25), 0.52), ((0.1, 0.1, 1), 0.6), ((0.1, -1, 0.25), 0.5), ((0.65, 0.6, 0.6), 0.34), ((-0.55, 0.45, 0.75), 0.36), ((-0.75, -0.7, -0.35), 0.24), ((0.85, -0.6, -0.45), 0.26)]
    H = {}
    for v in t.verts:
        d = v.co.normalized()
        h = max(rr - d.angle(Vector(s).normalized()) + 0.09 * math.sin(d.x * 9 + d.y * 7) + 0.07 * math.sin(d.z * 11 - d.y * 5) for s, rr in seeds)
        H[v] = max(-1.0, min(0.62, h * 5.5))
    vs = {}
    for f in t.faces:
        if any(H[v] > 0.12 for v in f.verts):
            for v in f.verts:
                if v not in vs:
                    vs[v] = land.vv(C + v.co.normalized() * (R + H[v] * 0.95 - 0.06))
            land.f([vs[v] for v in f.verts])
    t.free()

    def up(d, h=0.0):
        d = Vector(d).normalized()
        return C + d * (R + 0.45 + h), d
    # hills with snow, trees, the cottage
    for d, h, r in (((-0.32, 1, 0.2), 2.6, 1.7), ((0.06, 1, 0.42), 1.9, 1.35), ((1, 0.35, 0.22), 2.1, 1.4), ((-1, 0.1, 0.5), 2.0, 1.3), ((0.15, 0.32, 1), 2.4, 1.6), ((-0.25, 0.1, 1), 1.6, 1.2)):
        p, n = up(d, -0.35)
        lm.loft(hill, [[tuple(q) for q in ring(p + n * h * y, r * (1 - y * 0.86), 6, 0.08, n)] for y in (0, 0.62)])
        lm.loft(white, [[tuple(q) for q in ring(p + n * h * y, r * w, 6, 0.0, n)] for y, w in ((0.6, 0.55), (0.82, 0.3), (1.12, 0.03))])
    for d in ((0.28, 1, -0.28), (0.45, 1, -0.05), (0.32, 1, 0.12), (-0.55, 1, -0.3), (1, -0.12, 0.25), (1, 0.05, -0.12), (-1, -0.35, 0.1), (-1, -0.2, 0.42), (0.35, -0.05, 1), (0.5, 0.12, 1)):
        p, n = up(d, -0.1)
        hill.tube([p, p + n * 0.7], 0.16, segs=4)
        cone(land, p + n * 0.5, p + n * 2.0, 0.72, 6)
    p, n = up((-0.12, 1, -0.42), -0.15)
    with at(look(p, (0.1, 0, -1), n)):
        box(white, (0, 0.7, 0), (1.7, 1.5, 1.5), 0.05)
        hull(cheek, [(-1.1, 1.4, -1.0), (1.1, 1.4, -1.0), (-1.1, 1.4, 1.0), (1.1, 1.4, 1.0), (-0.9, 2.4, 0), (0.9, 2.4, 0)])
        box(lamp, (0.32, 0.85, -0.76), (0.5, 0.55, 0.16), 0.02)
        box(face, (-0.38, 0.5, -0.76), (0.42, 0.9, 0.14), 0.02)
    # the face, asleep
    f = ball_map(tuple(C), R + 0.05, (0, 0.1, -1))
    for s in (-1, 1):
        stroke(face, f, [(s * 3.0 + x, 0.55 * (x / 1.35) ** 2 - 0.15) for x in np.linspace(-1.5, 1.5, 8)], 0.3, 0.26, 0.1)
        for x in (1.45, 0.75):
            stroke(face, f, [(s * (3.0 + x), 0.55 * (x / 1.35) ** 2 - 0.2), (s * (3.0 + x * 1.32), 0.55 * (x / 1.35) ** 2 - 0.85)], 0.16, 0.24, 0.1)
        decal(cheek, f, oval(s * 4.6, -2.1, 1.25, 0.8, 10), 0.1, 0.3, 0.06)
    decal(face, f, oval(0.1, -2.5, 0.62, 0.72, 10), 0.14, 0.3)
    # snoring: three Zs on their way up
    for d, s in (((-0.4, 0.4, -1), 0.6), ((-0.62, 0.68, -1), 0.8), ((-0.52, 1.05, -0.9), 1.0)):
        p = C + Vector(d).normalized() * (R + 0.9)
        with at(look(p, (d[0] * 0.5, 0.1, -1))):
            for q in ([(-1, 1), (1, 1), (1, 0.55), (-1, 0.55)], [(0.3, 0.6), (1, 0.6), (-0.3, -0.6), (-1, -0.6)], [(-1, -0.55), (1, -0.55), (1, -1), (-1, -1)]):
                hull(white, [(-x * s, y * s, z) for x, y in q for z in (-0.2, 0.2)])
    # clouds drifting round it
    for d, s, k in (((0.95, 0.75, -0.75), 1.2, 0), ((-1, 0.62, -0.55), 1.05, 1), ((-0.35, -0.72, -0.95), 1.1, 2), ((0.8, -0.35, 0.8), 1.15, 3), ((-0.6, 0.0, 1.0), 1.0, 4)):
        d = Vector(d).normalized()
        side = d.cross(Vector((0, 1, 0))).normalized()
        p = C + d * (R + 1.35)
        for x, r in ((-1.45, 0.75), (0, 1.12), (1.4, 0.8)):
            q = p + side * x * s - d * (x * x * 0.08)
            ball(white, tuple(q), r * s, 1 if x else 2, (1.1, 0.72, 1.1))


@model("Galaxy's Edge", (24, 36, 24), 4500)
def cosmic_tree(m):
    """A tree whose three trunks wind round each other; every crown is a slowly turning galaxy."""
    leaf1 = m.part("GlowLeaves", N_PINK, "Neon")
    leaf2 = m.part("GlowLeavesBlue", N_CYAN, "Neon")
    fruit = m.part("GlowStars", N_GOLD, "Neon")
    bark = m.part("Trunk", (150, 98, 214), collide=True, fidelity="Default", smooth=45)
    bark2 = m.part("TrunkLight", (206, 160, 250), smooth=45)
    crown = m.part("Leaves", (92, 54, 186), smooth=35)
    crowns = [(Vector((-0.4, 31.4, -0.6)), 6.7, 0.0, 9, 0), (Vector((-6.0, 23.2, -4.4)), 6.0, 2.1, -13, 0), (Vector((6.0, 25.6, -3.0)), 5.8, 4.2, 14, 0), (Vector((-0.6, 24.6, 6.6)), 5.6, 5.4, 6, 180)]
    for k, (c, R, ph, tl, turn) in enumerate(crowns):
        pts = []
        for i in range(9):  # the braid
            y = -1 + i * 2.2
            a = ph + y * 0.27
            r = 1.75 - 0.045 * y + (2.4 * (1 - (y + 1) / 3.4) if y < 2.4 else 0)
            pts.append((math.cos(a) * r, y, math.sin(a) * r, 1.75 - y * 0.038))
        e = Vector(pts[-1][:3])
        d = c - e
        pts += [(e.x + d.x * 0.3 + math.cos(a + 1.2) * 0.8, e.y + d.y * 0.32, e.z + d.z * 0.3 + math.sin(a + 1.2) * 0.8, 0.92), (c.x - d.x * 0.14, c.y - 2.6, c.z - d.z * 0.14, 0.72), (c.x, c.y + 0.1, c.z, 0.6)]
        if k == 3:  # the fourth one is only a branch
            pts = [(-0.2, 15.0, 0.4, 0.8), (-0.4, 18.5, 2.8, 0.8), (c.x, c.y - 2.8, c.z - 0.6, 0.66), (c.x, c.y, c.z, 0.55)]
        q = spline(pts, 20 if k < 3 else 6)
        (bark if k != 1 else bark2).tube([p[:3] for p in q], [p[3] for p in q], segs=7)
        # roots
        for da in (-0.55, 0.45) if k < 3 else ():
            a = ph + da - 0.27
            (bark if k != 1 else bark2).tube([(math.cos(a) * 2.6, 1.8, math.sin(a) * 2.6), (math.cos(a) * 4.6, 0.7, math.sin(a) * 4.6), (math.cos(a + 0.2) * 7.0, -0.5, math.sin(a + 0.2) * 7.0)], [1.15, 0.8, 0.22], segs=6)
        # crown: a dark cushion with a glowing spiral on it
        M = look(c, (0, 0, -1), (0, 1, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Y") @ Matrix.Rotation(math.radians(-24), 4, "X") @ Matrix.Rotation(math.radians(-tl), 4, "Z")
        with at(M):
            n = 14
            wob = [(1.04 if j % 2 else 0.88) + 0.05 * math.sin(3 * TAU * j / n + ph) for j in range(n)]
            lm.loft(crown, [[(math.cos(TAU * j / n) * R * w * wob[j], y, math.sin(TAU * j / n) * R * w * wob[j]) for j in range(n)] for w, y in ((0.3, -2.3), (0.78, -1.9), (1.0, -0.6), (0.92, 0.6), (0.52, 1.5), (0.1, 1.8))])
            for arm, part in ((0, leaf1), (1, leaf2)):
                for i in range(7):  # clusters of leaves: big in the middle of the arm, spilling over the rim at its end
                    t = i / 6
                    r = R * (0.26 + 0.76 * t)
                    a = ph * 1.7 + arm * PI + t * 3.1
                    y = 1.95 - 2.6 * (r / R) ** 2.4
                    s = R * (0.2 * math.sin(PI * (0.24 + 0.6 * t)) + 0.05)
                    with at(mat((math.cos(a) * r, y + 0.1, math.sin(a) * r), yaw=-math.degrees(a) + 90)):
                        lathe(part, [(s * 0.95, -s * 0.45), (s * 0.95, s * 0.3), (s * 0.4, s * 0.85)], 6, sq=0.9)
            galaxy((leaf2, leaf1), Matrix.Translation((0, -2.25, 0)), R * 0.8, 0.55, 5, 0.13, 0.05, 2, math.degrees(ph), 0.3)
            ball(fruit, (0, 1.8, 0), R * 0.17, 2, (1, 0.7, 1))
        # star fruit on strings
        for j in range(2):
            a = ph + 1.1 + j * 2.6
            top = M @ Vector((math.cos(a) * R * 0.72, -1.4, math.sin(a) * R * 0.72))
            l = (2.6, 4.2, 3.3)[(j + k) % 3]
            bark2.tube([top, top + Vector((0.1, -l, 0))], 0.09, segs=3)
            star(fruit, tuple(top + Vector((0.1, -l - 0.9, 0))), 1.25, th=0.5, roll=j * 15)
    for k in range(4):
        a = 90 * k + 12
        rock(crown, pol(a, U(4.2, 7.2), 0.0), U(0.8, 1.5), (1.2, 0.8, 1), 9)


@model("Galaxy's Edge", (18, 24, 18), 2200)
def galaxy_fountain(m):
    """A stone fountain that pours star light, with a little galaxy turning above it."""
    water = m.part("GlowStars", N_CYAN, "Neon")
    pink = m.part("GlowGalaxy", N_PINK, "Neon")
    gold_ = m.part("GlowCore", N_GOLD, "Neon")
    stone = m.part("Stone", STONE, collide=True, fidelity="Default")
    dark = m.part("StoneDark", STONE_D)
    gold = m.part("Gold", GOLD)
    n = 16
    petal = lambda r, y: [(math.cos(TAU * k / n) * r * (1.05 if k % 2 == 0 else 0.93), y, math.sin(TAU * k / n) * r * (1.05 if k % 2 == 0 else 0.93)) for k in range(n)]
    lm.loft(dark, [petal(8.7, -1), petal(8.7, 0.7), petal(7.8, 1.0)])
    lm.loft(stone, [petal(7.6, 0.6), petal(8.2, 1.9), petal(8.6, 3.3), petal(7.7, 3.4), petal(7.2, 2.2)])
    lathe(water, [(7.35, 2.0), (7.35, 2.62), (0.2, 2.9)], n)
    for k in range(8):
        with at(mat(pol(45 * k + 22.5, 7.95, 1.9), yaw=-(45 * k + 22.5) - 90)):
            star(gold, (0, 0, -0.1), 0.85, th=0.35)
    # three curling arms carry the upper bowl
    lathe(dark, [(2.6, 1.8), (2.2, 3.4), (1.2, 4.2), (0.95, 11)], 8)
    for k in range(3):
        p = spline([(*pol(120 * k, 3.3, 2.3),), (*pol(120 * k + 45, 2.5, 5.4),), (*pol(120 * k + 100, 1.7, 8.6),), (*pol(120 * k + 150, 2.6, 11.6),)], 7)
        stone.tube(p, [1.15, 0.95, 0.78, 0.66, 0.62, 0.68, 0.8], segs=6)
    lathe(stone, [(1.6, 10.6), (3.4, 11.4), (5.0, 12.9), (5.3, 13.6), (4.6, 13.7), (4.2, 13.0)], n)
    torus(gold, (0, 12.7, 0), 4.95, 0.34, n=n, m=3)
    lathe(water, [(4.35, 12.9), (4.3, 13.45), (0.2, 13.8)], n)
    # falling light
    for k in range(7):
        a = 360 * k / 7 + 13
        t = math.radians(a)
        path = [pol(a, r, y) for r, y in ((4.3, 13.5), (5.4, 13.95), (6.0, 12.6), (6.35, 8.0), (6.5, 2.6))]
        sweep(water, path, [(0.8, 0.12), (0.85, 0.22), (0.72, 0.26), (0.42, 0.24), (0.75, 0.3)], (-math.sin(t), 0, math.cos(t)), 4)
        star(gold_ if k % 2 else pink, pol(a + 24, 7.0, 4.4 + (k * 2.7) % 6.5), 0.72, th=0.32, roll=k * 17)
        ball(water, pol(a, 6.5, 2.75), 0.85, 1, (1, 0.5, 1))
    # the galaxy
    water.tube([(0, 13.4, 0), (0, 16, 0), (0, 18.6, 0)], [1.3, 0.5, 0.2], segs=6)
    M = Matrix.Translation((0, 19.7, 0)) @ Matrix.Rotation(math.radians(-27), 4, "X") @ Matrix.Rotation(math.radians(-12), 4, "Z")
    galaxy((pink, water), M, 6.6, 0.6, 9, 0.13, 0.1, 2, 30)
    galaxy((water, pink), M, 4.6, 0.5, 6, 0.1, 0.1, 2, 125)
    with at(M):
        ball(gold_, (0, 0, 0), 1.55, 2, (1, 0.72, 1))
        for k in range(6):
            star(gold_, pol(60 * k + 10, 5.6 + (k % 2) * 0.9, 0.5), 0.5, th=0.22, facing=(0, 0.4, -1))


@model("Galaxy's Edge", (12, 20, 12), 2200)
def star_crystal(m):
    """A fallen star that turned into crystal where it struck, its longest ray still pointing home."""
    glow = m.part("GlowCrystal", N_CYAN, "Neon")
    deep = m.part("GlowDeep", N_BLUE, "Neon")
    pink = m.part("GlowTips", N_PINK, "Neon")
    pale = m.part("Crystal", (190, 226, 255))
    rock_ = m.part("Rock", STONE_D, collide=True, fidelity="Default")
    C = Vector((0, 8.0, 0))
    tones = (pale, glow, deep)
    dirs = [((-0.12, 1, 0.06), 11.6, 1.55), ((0.72, 0.55, -0.35), 6.6, 1.2), ((-0.8, 0.42, -0.25), 6.8, 1.2), ((0.1, 0.38, -1), 6.0, 1.2), ((0.05, 0.4, 1), 6.2, 1.2), ((0.95, -0.12, 0.25), 6.0, 1.15), ((-0.9, -0.2, 0.42), 6.1, 1.15),
            ((0.45, -0.3, -0.85), 5.6, 1.1), ((-0.55, -0.25, -0.8), 5.7, 1.1), ((0.55, 0.75, 0.6), 5.8, 1.05), ((-0.5, 0.8, 0.55), 5.9, 1.05), ((0.42, -0.35, 0.85), 5.6, 1.1), ((-0.4, 0.85, -0.6), 5.4, 1.0), ((0.4, 0.95, -0.55), 5.6, 1.0),
            ((0.3, -1, 0.1), 8.4, 1.6), ((-0.35, -1, -0.15), 8.4, 1.5)]
    for d, l, r in dirs:
        d = Vector(d).normalized()
        n = 4 if r < 1.5 else 5
        ph = U(0, 1)
        a, b, c = C + d * 1.2, C + d * l * 0.42, C + d * l
        hull(tones, ring(a, r * 0.95, n, 0, d, ph) + ring(b, r, n, 0, d, ph) + [c])
        q = C + d * l * 0.72
        hull(pink, ring(q, r * 0.54, n, 0, d, ph) + [C + d * (l + 0.25)] + ring(q - d * 0.35, r * 0.62, n, 0, d, ph))
    ball(pink, tuple(C), 1.9, 2)
    for k in range(9):  # the crater it made
        a = 40 * k + U(-9, 9)
        p = Vector(pol(a, U(3.4, 4.6)))
        shard(rock_, p + Vector((0, -1, 0)), p * 1.34 + Vector((0, U(1.6, 3.4), 0)), U(1.1, 1.6), 5)
    for k in range(5):
        a = 72 * k + 20
        p = Vector(pol(a, 2.8))
        hull(tones, ring(p + Vector((0, -0.5, 0)), 0.75, 4, 0.1) + ring(p * 1.2 + Vector((0, 1.7, 0)), 0.7, 4, 0.1) + [p * 1.55 + Vector((0, U(3.0, 4.6), 0))])


@model("Galaxy's Edge", (26, 16, 14), 4500)
def comet_rock(m):
    """A comet that landed badly: surprised crater face, frozen tail still streaming behind it."""
    glow = m.part("GlowTail", N_CYAN, "Neon")
    pink = m.part("GlowTailPink", N_PINK, "Neon")
    deep = m.part("GlowTailDeep", N_BLUE, "Neon")
    ice = m.part("Ice", (206, 236, 255))
    rock_ = m.part("Rock", (156, 132, 212), collide=True, fidelity="Default")
    dark = m.part("Crater", (62, 44, 112))
    C = Vector((-6.4, 5.3, -0.4))
    # the lump: a noisy ball with flat facets
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=3, radius=1.0)
    mp = {}
    for v in t.verts:
        d = v.co.normalized()
        r = 5.7 * (1 + 0.07 * math.sin(d.x * 5 + 1) * math.cos(d.y * 4) + 0.06 * math.sin(d.z * 7 + d.x * 3) + U(-0.018, 0.018))
        mp[v] = rock_.vv(C + Vector((d.x * r * 1.02, max(d.y * r, -C.y - 1), d.z * r)))
    rock_._closed([rock_.f([mp[v] for v in f.verts]) for f in t.faces])
    t.free()
    f = ball_map(tuple(C), 5.75, (-0.42, 0.12, -1))
    # face: two crater eyes looking at each other, an O of a mouth
    for x, y, r, px in ((-1.75, 1.0, 1.28, 0.3), (1.65, 1.25, 1.5, -0.25)):
        stroke(ice, f, oval(x, y, r, r * 1.05, 12), 0.36, 0.5, 0.4, closed=True)
        decal(dark, f, oval(x, y, r * 0.86, r * 0.9, 12), 0.2, 0.4, 0.0)
        decal(ice, f, oval(x + px, y - 0.1, r * 0.52, r * 0.56, 10), 0.4, 0.3, 0.1)
        decal(dark, f, oval(x + px * 1.5, y - 0.15, r * 0.24, r * 0.3, 8), 0.6, 0.3)
    stroke(ice, f, oval(0.1, -1.9, 0.95, 1.05, 10), 0.3, 0.42, 0.4, closed=True)
    decal(dark, f, oval(0.1, -1.9, 0.8, 0.9, 10), 0.24, 0.4)
    for d, r in (((-1, 0.7, 0.4), 1.2), ((-0.75, -0.15, 0.9), 1.5), ((-0.3, 1, -0.1), 1.0), ((-1, -0.35, -0.2), 0.95)):
        g = ball_map(tuple(C), 5.75, d)
        stroke(rock_, g, oval(0, 0, r, r, 10), 0.32, 0.42, 0.4, closed=True)
        decal(dark, g, oval(0, 0, r * 0.84, r * 0.84, 10), 0.16, 0.4)
    # the frozen tail: long flames of ice streaming up and back (+X)
    tones = (ice, glow, deep)
    for y, z, l, r, up, sw, q in ((2.6, 0.0, 23, 2.0, 8.0, 0.4, 0), (0.6, -3.0, 19, 1.6, 4.6, -1.6, 0), (0.4, 2.9, 20, 1.6, 5.4, 2.2, 0), (4.4, -1.7, 17.5, 1.5, 9.6, -1.4, 1), (4.2, 2.0, 18.5, 1.45, 9.8, 2.6, 1), (-1.9, -2.0, 16, 1.4, 1.6, -3.4, 1), (-1.6, 2.6, 16.5, 1.4, 2.4, 3.8, 1),
                                  (5.6, 0.2, 13, 1.3, 9.0, 0.6, 0), (-2.6, 0.4, 17, 1.4, 2.6, 0.6, 0)):
        l, up = l * 0.79, up * 0.8
        path = [Vector((-2.8 + l * u, C.y + y + up * u ** 1.6, C.z + z + sw * u)) for u in (0.0, 0.2, 0.42, 0.66, 0.86, 1.0)]
        rad = [r * 0.95, r * 1.08, r * 0.9, r * 0.6, r * 0.3, 0.03]
        for i in range(5):
            d = path[i + 1] - path[i]
            tone = tones if i < 3 else ((pink, glow) if q else (glow, deep))
            if i >= 3 and q:
                tone = (pink, pink)
            hull(tone, ring(path[i], rad[i], 4, 0, d, 0.5, 0.75) + ring(path[i + 1] + d * 0.06, rad[i + 1] * 1.03, 4, 0, d, 0.5, 0.75))
    for k in range(9):  # collar of ice where the rock froze
        a = TAU * k / 9
        d = Vector((0.5, math.cos(a), math.sin(a)))
        p = C + d.normalized() * 5.1
        if p.y < 0.6:
            continue
        shard(ice, p - d * 0.6, p + Vector((3.2, math.cos(a) * 1.8, math.sin(a) * 1.8)), 1.0, 4)
    for a, r in ((200, 6.6), (235, 6.2), (285, 6.0), (330, 5.2), (120, 6.2), (75, 6.0), (160, 6.4)):
        p = Vector(pol(a, r)) + Vector((C.x, 0, C.z))
        shard(ice if a % 2 else rock_, p + Vector((0, -1, 0)), p + (p - Vector((C.x, 0, C.z))) * 0.16 + Vector((0, U(1.4, 2.6), 0)), U(0.8, 1.2), 5)


SIGNS = {  # constellations: points, and which of them are joined
    "fish": ([(-0.95, 0.55), (-0.95, -0.5), (-0.4, 0.0), (0.2, 0.5), (0.95, 0.05), (0.25, -0.5)], [(0, 2), (1, 2), (2, 3), (3, 4), (4, 5), (5, 2)]),
    "crab": ([(-0.95, 0.85), (-0.6, 0.2), (0.6, 0.2), (0.95, 0.85), (0.4, -0.5), (-0.4, -0.5), (-0.9, -0.85), (0.9, -0.85)], [(0, 1), (1, 2), (2, 3), (2, 4), (4, 5), (5, 1), (5, 6), (4, 7)]),
    "squid": ([(0, 0.95), (-0.55, 0.3), (0.55, 0.3), (-0.75, -0.85), (0, -0.55), (0.75, -0.85)], [(0, 1), (0, 2), (1, 2), (1, 3), (1, 4), (2, 4), (2, 5)]),
    "ray": ([(0, 0.7), (-0.95, 0.1), (0, -0.3), (0.95, 0.1), (0.15, -0.95)], [(0, 1), (1, 2), (2, 3), (3, 0), (2, 4)]),
    "whale": ([(-0.95, 0.8), (-0.6, 0.35), (-0.2, 0.9), (-0.25, -0.25), (0.5, 0.35), (0.95, -0.2), (0.4, -0.7)], [(0, 1), (2, 1), (1, 3), (3, 4), (4, 5), (5, 6), (6, 3)]),
}


def constellation(line, dot, fmap, name, s, w=0.13, r=0.26, lift=0.2):
    pts, joins = SIGNS[name]
    for a, b in joins:
        stroke(line, fmap, [(pts[a][0] * s, pts[a][1] * s), (pts[b][0] * s, pts[b][1] * s)], w, lift, 0.1)
    for k, (x, y) in enumerate(pts):
        o = [(x * s + math.cos(PI / 2 + PI * j / 4) * r * (1.5 if j % 2 == 0 else 0.6), y * s + math.sin(PI / 2 + PI * j / 4) * r * (1.5 if j % 2 == 0 else 0.6)) for j in range(8)]
        decal(dot, fmap, o, lift + 0.1, 0.05, 0.08, skirt=False)


@model("Galaxy's Edge", (8, 30, 8), 4500)
def zodiac_pillar(m):
    """A pillar of turning stone drums, one star sign on every side, a caged star on top."""
    line = m.part("GlowSigns", N_CYAN, "Neon")
    star_ = m.part("GlowStar", N_PINK, "Neon")
    stone = m.part("Stone", STONE, collide=True, fidelity="Default")
    dark = m.part("StoneDark", STONE_D)
    gold = m.part("Gold", GOLD)
    for r0, r1, y0, y1, part in ((4.95, 4.8, -1, 1.0, dark), (4.5, 4.1, 1.0, 2.6, stone)):
        lathe(part, [(r0, y0), (r1, y1)], 8, phase=PI / 8)
    y = 2.6
    names = list(SIGNS)
    for i, (h, w, yaw) in enumerate(((5.6, 6.3, 8), (5.2, 5.7, -14), (4.8, 5.1, 22), (4.4, 4.5, -5))):
        with at(mat((0, y, 0), yaw=yaw)):
            lathe(gold, [(w * 0.62, 0), (w * 0.66, 0.2), (w * 0.62, 0.5)], 8, phase=PI / 8)
            b = 0.55
            rings = []
            for inset, yy in ((0.35, 0.45), (0, 0.85), (0, h - 0.4), (0.35, h)):
                q = w / 2 - inset
                rings.append([(q - b, yy, -q), (q, yy, -q + b), (q, yy, q - b), (q - b, yy, q), (-q + b, yy, q), (-q, yy, q - b), (-q, yy, -q + b), (-q + b, yy, -q)])
            lm.loft(stone, rings)
            for k in range(4):
                M = Matrix.Rotation(PI / 2 * k, 4, "Y") @ Matrix.Translation((0, h / 2 + 0.22, -w / 2))
                f = flat_map(M)
                q = w / 2 - 0.62
                decal(dark, f, [(-q, -h / 2 + 0.95), (q, -h / 2 + 0.95), (q, h / 2 - 0.95), (-q, h / 2 - 0.95)], 0.07, 0.1)
                constellation(line, star_ if (i + k) % 2 else line, f, names[(i * 2 + k) % 5], min(q, h / 2 - 0.95) * 0.84, 0.13, 0.25, 0.2)
        y += h
    # caged star
    lathe(gold, [(2.6, y), (2.9, y + 0.3), (1.2, y + 0.9), (0.5, y + 1.7)], 8)
    c = (0, y + 4.1, 0)
    star(star_, c, 1.9, 0.85, 0.75, 5)
    star(star_, c, 1.9, 0.85, 0.75, 5, facing=(-1, 0, 0))
    for ax, r in (((1, 0, 0.35), 2.9), ((-0.3, 0.75, 0.6), 3.0), ((0.35, 0.8, -0.55), 2.75)):
        torus(gold, c, r, 0.17, ax, 18, 4)
    for k, a in enumerate((25, 145, 262)):
        ball((line, star_, stone)[k], pol(a, 2.95, y + 4.1 + (k - 1) * 0.9), 0.42, 2)


@model("Galaxy's Edge", (24, 0.6, 24), 2200)
def star_patch(m):
    """A hole in the sea floor full of night, with the Great Star Whale drawn in it."""
    dots = m.part("GlowDots", N_CYAN, "Neon")
    lines = m.part("GlowLines", N_BLUE, "Neon")
    pink = m.part("GlowRim", N_PINK, "Neon")
    void = m.part("Void", (10, 6, 40))
    fl = lambda x, y: (Vector((x, 0, y)), Vector((0, 1, 0)))
    edge = lambda t: 11.4 * (1 + 0.05 * math.sin(3 * t + 0.4) + 0.035 * math.sin(5 * t + 1.1))
    T = np.linspace(0, TAU, 32, False)
    decal(void, fl, [(math.cos(t) * edge(t), math.sin(t) * edge(t)) for t in T], 0.1, 0.4, 0.02)
    # the edge crumbles away: a broken glowing rim
    for k in range(32):
        if k % 8 in (3, 7):
            continue
        a, b = T[k], T[k] + TAU / 32
        stroke(pink, fl, [(math.cos(t) * edge(t) * 0.995, math.sin(t) * edge(t) * 0.995) for t in (a, b)], 0.3, 0.3, 0.1)
    # +x = its nose, far side (+z) = its back
    P = [(8.2, 0.2), (6.4, 3.6), (2.4, 4.9), (-1.8, 3.6), (-5.0, 1.0), (-7.4, 3.2), (-9.4, 4.9), (-7.9, -0.6), (-2.4, -2.6), (2.6, -4.2), (6.4, -2.6), (1.6, -1.6), (-0.9, -6.6), (3.6, -3.9)]
    J = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 4), (4, 8), (8, 9), (9, 10), (10, 0), (11, 12), (12, 8)]
    for a, b in J:
        stroke(lines, fl, [P[a], P[b]], 0.24, 0.34, 0.0)
    for k, (x, y) in enumerate(P):
        if k == 13:
            continue
        r = (1.15, 0.8, 0.95)[k % 3]
        star(dots, (x, 0.36, y), r, r * 0.42, 0.22, 4, facing=(0, 1, 0), roll=k * 13)
    decal(dots, fl, oval(5.4, 0.9, 0.55, 0.55, 8), 0.4, 0.1, 0.1)
    stroke(lines, fl, [(7.6, -1.2), (6.0, -1.5), (4.6, -0.9)], 0.2, 0.34, 0.0)
    for x, y in ((2.0, 8.2), (-3.6, 7.6), (6.9, 6.7), (-8.6, -4.2), (-5.2, -7.2), (4.4, -8.3), (8.7, -4.9), (0.4, 1.4), (-10.0, 1.4), (0.8, -9.6), (3.0, 1.9)):
        star(pink if (x * 7) % 2 < 1 else dots, (x, 0.3, y), 0.5, 0.2, 0.18, 4, facing=(0, 1, 0), roll=x * 40)


# ---------------------------------------------------------------------------------------------
# THE SKY OVER THE BEACH (seen from far away, scaled up in the game: big calm shapes only)
# ---------------------------------------------------------------------------------------------
@model("Sky", (100, 70, 100), 3000)
def sky_planet(m):
    """A huge friendly gas giant with a broad ring; its storms make a sleepy smiling face."""
    a = m.part("BandPeach", (255, 178, 142), smooth=60)
    b = m.part("BandRose", (246, 122, 160), smooth=60)
    c = m.part("BandCream", (255, 226, 190), smooth=60)
    d = m.part("BandPlum", (156, 84, 196), smooth=60)
    r1 = m.part("RingLight", (255, 214, 200))
    r2 = m.part("RingRose", (214, 128, 226))
    C, R = (0, 34, 0), 34
    T = Matrix.Translation(C) @ Matrix.Rotation(math.radians(20), 4, "X") @ Matrix.Rotation(math.radians(14), 4, "Z")
    globe([d, b, a, c, a, b, c, b, d], (0, 0, 0), R, [-62, -42, -24, -6, 12, 27, 42, 60], 36, 10, 3.6, 1.0, T)
    f = ball_map(C, R, (0, -0.10, -1), (-0.16, 1, 0))
    for s in (-1, 1):
        stroke(d, f, [(s * 11.5 + x, 1.5 + 3.2 * (x / 5.4) ** 2) for x in np.linspace(-5.4, 5.4, 8)], 1.35, 0.9, 1.2, taper=True)
        decal(b, f, oval(s * 18.0, -7.5, 4.2, 2.6, 12), 0.35, 1.2, 0.2)
    stroke(d, f, [(x, -9.5 + 2.8 * (x / 6.5) ** 2) for x in np.linspace(-6.5, 6.5, 8)], 1.15, 0.9, 1.2, taper=True)
    with at(T):
        disc_ring(r1, (0, 0, 0), 38.5, 43.6, 0.9, 48)
        disc_ring(r2, (0, 0, 0), 44.4, 50, 0.9, 48)


def cut_ball(skin, inner, c, r, planes, sub=3, move=(0, 0, 0), seed=0):
    """piece of a ball left after cutting it with planes [(point, normal pointing away from the piece)]"""
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=sub, radius=r)
    cuts = []
    for p, n in planes:
        n = Vector(n).normalized()
        g = t.verts[:] + t.edges[:] + t.faces[:]
        res = bmesh.ops.bisect_plane(t, geom=g, dist=1e-4, plane_co=Vector(p), plane_no=n, clear_outer=True)
        ed = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid]
        fill = bmesh.ops.edgeloop_fill(t, edges=ed)["faces"] if len(ed) > 2 else []
        cuts += fill
    keep = set(f for f in cuts if f.is_valid)
    off = Vector(c) + Vector(move)
    mid = sum((v.co for v in t.verts), Vector()) / max(1, len(t.verts))
    for part, fs in ((skin, [f for f in t.faces if f not in keep and f.calc_center_median().length > r * 0.8]), (inner, [f for f in t.faces if f in keep or f.calc_center_median().length <= r * 0.8])):
        P, F, ix = [], [], {}
        for f in fs:
            for v in f.verts:
                if v not in ix:
                    ix[v] = len(P)
                    P.append(v.co.copy())
            F.append(tuple(ix[v] for v in f.verts))
        if F:
            with at(Matrix.Translation(off)):
                mesh(part, P, [q for f in F for q in ([f] if len(f) < 5 else [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)])], lambda q: q - mid)
    t.free()


@model("Sky", (30, 30, 30), 1500)
def sky_moon(m):
    """A cracked moon: a bite of it has come loose and hangs in pieces round its glowing heart."""
    core = m.part("GlowCore", N_CYAN, "Neon")
    skin = m.part("Moon", (222, 210, 246), smooth=30)
    inner = m.part("Inside", (112, 78, 184))
    crater = m.part("Crater", (178, 160, 222), smooth=60)
    C, R = (-0.6, 13.4, 0), 12.6
    n1 = Vector((0.78, 0.55, -0.32)).normalized()
    a, b = Vector((0.1, 0.55, 0.85)), Vector((0.55, -0.85, 0.1))
    cut_ball(skin, inner, C, R, [(n1 * R * 0.30, n1)], 3)
    top = n1 * R * 0.36
    pieces = [([(top, -n1), (n1 * R * 0.5, a), (n1 * R * 0.5, b)], (2.0, 1.6, -1.8)), ([(top, -n1), (n1 * R * 0.5 + a * 0.02, -a), (n1 * R * 0.5, b)], (1.6, 2.4, 1.9)), ([(top, -n1), (n1 * R * 0.5, -b)], (3.2, -0.4, -0.6))]
    for planes, mv in pieces:
        cut_ball(skin, inner, C, R, planes, 2, mv)
    ball(core, tuple(Vector(C) + n1 * R * 0.12), R * 0.5, 2)
    for d, r in (((-0.55, 0.35, -1), 3.0), ((-0.05, -0.45, -1), 2.2), ((-0.95, -0.35, -0.55), 2.5), ((-0.75, 0.85, -0.35), 1.7), ((-0.9, 0.2, 0.7), 3.0), ((0.0, -0.3, 1), 2.4), ((-0.35, -0.95, -0.35), 1.8)):
        f = ball_map(C, R * 0.99, d)
        stroke(skin, f, oval(0, 0, r, r, 9), 0.55, 0.55, 0.4, closed=True)
        decal(crater, f, oval(0, 0, r * 0.88, r * 0.88, 9), 0.16, 0.5, r * r * 0.05)
    for p, r in (((13.3, 21.5, -5.5), 1.5), ((14.2, 13.2, -6.2), 1.1), ((8.6, 26.6, 0.8), 1.2), ((14.0, 9.0, 1.2), 0.8)):
        rock(skin, p, r, n=9)


# ---------------------------------------------------------------------------------------------
# build, export, pictures
# ---------------------------------------------------------------------------------------------
ZONES = {"Starship Graveyard": {"tag": "StarshipGraveyard", "floor": (84, 74, 112), "water": (44, 30, 96), "sun": (0.95, 0.94, 1.0), "sky": (0.72, 0.68, 1.0)},
         "Galaxy's Edge": {"tag": "GalaxysEdge", "floor": (34, 24, 66), "water": (18, 8, 54), "sun": (0.9, 0.92, 1.0), "sky": (0.7, 0.66, 1.0)},
         "Sky": {"tag": "Sky", "floor": None, "water": (70, 48, 128), "sun": (1.0, 0.95, 0.9), "sky": (0.8, 0.7, 1.0)}}


def build(names):
    bm.clear_scene()
    out = []
    for name, zone, size, limit, fn in BUILD:
        if names and name not in names:
            continue
        rng.seed(zlib.crc32(name.encode()))
        m = bm.Model(name, " ".join(fn.__doc__.split()))
        fn(m)
        m.parts = [p for p in m.parts if len(p.bm.verts)]
        empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs, parts = [1e9] * 3, [-1e9] * 3, {}
        for p in m.parts:
            for v in p.bm.verts:
                v.co.z = max(v.co.z, -1.0)  # nothing goes deeper than 1 stud into the floor
        for p in m.parts:
            smooth = p.extra.pop("smooth", False)
            obj = p.finish(empty)
            me = obj.data
            w = bmesh.new()
            w.from_mesh(me)
            flat_ = [f for f in w.faces if f.calc_area() < 1e-6]
            bmesh.ops.delete(w, geom=flat_, context="FACES")
            bmesh.ops.triangulate(w, faces=[f for f in w.faces if len(f.verts) > 4])
            w.to_mesh(me)
            w.free()
            if smooth:
                me.shade_smooth()
                me.set_sharp_from_angle(angle=math.radians(smooth if smooth is not True else 50))
            for v in me.vertices:
                q = bm.B2R(v.co)
                mins = [min(a, b) for a, b in zip(mins, q)]
                maxs = [max(a, b) for a, b in zip(maxs, q)]
            paint(obj, p)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency, "collide": p.collide,
                               "fidelity": p.fidelity, "smooth": bool(smooth), "tris": sum(len(q.vertices) - 2 for q in me.polygons)}
        tris = sum(v["tris"] for v in parts.values())
        sz = [maxs[0] - mins[0], maxs[1] - max(0, mins[1]), maxs[2] - mins[2]]
        off = [round(100 * (a / b - 1)) for a, b in zip(sz, size)]
        warn = "  !! " + " ".join(w for w, bad in (("TRIS", tris > limit), ("PARTS", len(parts) > 7), ("SIZE", max(map(abs, off[:1] + off[2:] + ([off[1]] if size[1] > 2 else []))) > 15)) if bad)
        print(f"{name}: {sz[0]:.1f} x {sz[1]:.1f} x {sz[2]:.1f} (off {off} %), y from {mins[1]:.2f}, x {mins[0]:.1f}..{maxs[0]:.1f}, z {mins[2]:.1f}..{maxs[2]:.1f}, {tris}/{limit} tris, {len(parts)} parts",
              {k: v["tris"] for k, v in parts.items()}, warn if len(warn) > 5 else "")
        out.append({"name": name, "zone": zone, "note": m.note, "empty": empty, "min": mins, "max": maxs, "parts": parts, "tris": tris, "limit": limit})
    return out


CLEAR = {"StarFreighter": (18, 18), "EngineRing": (22, 22), "StarGate": (24, 24)}


def check_clear(items):
    """the openings you sail through: no triangle may reach into the box (width x height, from the floor up)"""
    from mathutils.bvhtree import BVHTree
    for it in items:
        if it["name"] not in CLEAR:
            continue
        w, h = CLEAR[it["name"]]
        V, F = [], []
        for ch in it["empty"].children:
            b = len(V)
            V += [Vector(bm.B2R(v.co)) for v in ch.data.vertices]
            F += [[b + i for i in p.vertices] for p in ch.data.polygons]
        t = BVHTree.FromPolygons(V, F)
        bad = []
        for i in range(37):
            for j in range(37):
                x, y = lerp(-w / 2, w / 2, i / 36), lerp(0.05, h, j / 36)
                hit = t.ray_cast(Vector((x, y, -60)), Vector((0, 0, 1)))
                if hit[0]:
                    bad.append((round(x, 1), round(y, 1)))
        lowest = max([y for x, y in bad if y < h / 2], default=0)
        print("CLEAR", it["name"], f"{w} x {h}:", "free" if not bad else f"{len(bad)} of 1369 rays blocked; floor clutter up to y {lowest}, others {[b for b in bad if b[1] >= h / 2][:6]}")


def paint(obj, p):
    """preview look of a part: neon lit the way the game draws it, metal, see-through"""
    mt = obj.data.materials[0]
    n = mt.node_tree.nodes["Principled BSDF"]
    lin = tuple(bm.srgb_to_lin(c) for c in p.color) + (1.0,)
    n.inputs["Base Color"].default_value = lin
    if p.material == "Neon":
        n.inputs["Base Color"].default_value = (0, 0, 0, 1)
        n.inputs["Emission Color"].default_value = lin
        n.inputs["Emission Strength"].default_value = 1.0
    if p.transparency:
        n.inputs["Alpha"].default_value = 1 - p.transparency
        n.inputs["Roughness"].default_value = 0.2


def export(items):
    man = {"version": 1, "models": {}}
    for it in items:
        man["models"][it["name"]] = {"bboxMin": [round(v, 4) for v in it["min"]], "bboxMax": [round(v, 4) for v in it["max"]], "parts": it["parts"],
                                     "id": it["name"], "note": it["note"], "zone": it["zone"], "tris": it["tris"]}
    with open(os.path.join(ROOT, "models", KIT + "_manifest.json"), "w", newline="\n") as fh:
        json.dump(man, fh, indent=1)
    path = os.path.join(ROOT, "models", KIT + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", path, os.path.getsize(path) // 1024, "KB,", len(items), "models,", sum(i["tris"] for i in items), "triangles")


class Studio:
    def __init__(self, zone, samples):
        z = ZONES[zone]
        sc = self.sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 3
        sc.cycles.transparent_max_bounces = 8
        sc.view_settings.view_transform = "Raw"
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_depth = "16"
        w = bpy.data.worlds.new("W")
        w.use_nodes = True
        nt = w.node_tree
        bg = nt.nodes["Background"]
        water = tuple(bm.srgb_to_lin(c) for c in z["water"]) + (1,)
        # the camera sees the zone's water, the models get a soft light of the same mood
        lp, mix, sky = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBackground")
        sky.inputs[0].default_value = (*z["sky"], 1)
        sky.inputs[1].default_value = 0.62
        bg.inputs[0].default_value = water
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(sky.outputs[0], mix.inputs[1])
        nt.links.new(bg.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["World Output"].inputs["Surface"])
        sc.world = w
        self.cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        self.cam.data.clip_end = 4000
        sc.collection.objects.link(self.cam)
        sc.camera = self.cam
        self.sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        self.sun.data.energy, self.sun.data.angle, self.sun.data.color = 2.9, 0.1, z["sun"]
        sc.collection.objects.link(self.sun)
        self.extra = [self.cam, self.sun]
        if z["floor"]:
            me = bpy.data.meshes.new("Floor")
            me.from_pydata([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)], [], [(0, 1, 2, 3)])
            self.floor = bpy.data.objects.new("Floor", me)
            me.materials.append(self.mat("Floor", z["floor"]))
            sc.collection.objects.link(self.floor)
            self.extra.append(self.floor)
        self.people = []

    def mat(self, name, color):
        m = bpy.data.materials.new("PV_" + name)
        m.use_nodes = True
        n = m.node_tree.nodes["Principled BSDF"]
        n.inputs["Base Color"].default_value = tuple(bm.srgb_to_lin(c) for c in color) + (1,)
        n.inputs["Roughness"].default_value = 0.9
        return m

    def person(self, x, z):
        """5 studs tall, as big as a player"""
        me = bpy.data.meshes.new("Person")
        V, F = [], []
        for (cx, cy, sx, sy, sz) in ((0, 1.0, 2, 2, 1), (0, 3.0, 2, 2, 1), (-1.5, 3.0, 0.98, 2, 1), (1.5, 3.0, 0.98, 2, 1), (0, 4.5, 1.2, 1.1, 1.1)):
            b = len(V)
            V += [tuple(bm.R2B(x + cx + a * sx / 2, cy + q * sy / 2, z + c * sz / 2)) for a in (-1, 1) for q in (-1, 1) for c in (-1, 1)]
            F += [[b + i for i in f] for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
        me.from_pydata(V, [], F)
        o = bpy.data.objects.new("Person", me)
        me.materials.append(bpy.data.materials.get("PV_Person") or self.mat("Person", (214, 214, 222)))
        self.sc.collection.objects.link(o)
        self.extra.append(o)
        self.people.append(o)

    def shoot(self, frm, to, lens, path, w, h):
        s, cam = self.sc, self.cam
        cam.location = bm.R2B(*frm)
        d = bm.R2B(*to) - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        flat_ = Vector((d.x, d.y, 0)).normalized()
        side = Vector((-flat_.y, flat_.x, 0))
        self.sun.rotation_euler = (-flat_ * 0.9 + side * 0.75 + Vector((0, 0, 1.25))).to_track_quat("Z", "Y").to_euler()
        s.render.resolution_x, s.render.resolution_y = w, h
        tmp = os.path.splitext(path)[0] + "_tmp.exr"
        s.render.filepath = tmp
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        develop(tmp, path)
        os.remove(tmp)
        print("PICTURE", path, f"{time.time() - t0:.0f}s")

    def close(self):
        for o in self.extra:
            bpy.data.objects.remove(o, do_unlink=True)


def develop(src, dst):
    """linear picture -> png, with neon drawn 1.6x and the soft bloom the game puts round it"""
    im = bpy.data.images.load(src)
    w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, -1)[:, :, :3]
    bpy.data.images.remove(im)
    hot = np.where((a.max(2) > 0.72)[..., None] & ((a.min(2) < 0.45)[..., None]), a, 0)
    hot = np.minimum(hot, 1.4)
    glow = np.zeros_like(a)
    for r in (max(2, w // 260), max(4, w // 90), max(8, w // 36)):
        g = hot
        for _ in range(2):
            for ax in (0, 1):
                k = 2 * r + 1
                pad = [(0, 0)] * 3
                pad[ax] = (r + 1, r)
                c = np.cumsum(np.pad(g, pad, mode="edge"), axis=ax, dtype=np.float64)
                g = ((np.take(c, range(k, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - k), ax)) / k).astype(np.float32)
        glow += g / 3
    a = np.clip(a + glow * 0.5, 0, 1)
    s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    out = bpy.data.images.new("out", w, h)
    px = np.ones((h, w, 4), np.float32)
    px[:, :, :3] = s
    out.colorspace_settings.name = "Non-Color"
    out.pixels = px.ravel()
    out.file_format = "PNG"
    out.filepath_raw = dst
    out.save()
    bpy.data.images.remove(out)


def show(items, only):
    names = {i["name"] for i in only}
    for it in items:
        for ch in it["empty"].children:
            ch.hide_render = it["name"] not in names


VIEW = {"f": (-0.42, 0.2, -1.0), "s": (-1.0, 0.16, -0.18), "b": (0.5, 0.3, 1.0), "t": (-0.3, 1.1, -0.9), "n": (0.0, 0.05, -1.0), "r": (0.8, 0.12, -0.8), "u": (-0.2, -0.3, -1.0)}


def quick(items):
    out = arg("out")
    os.makedirs(out, exist_ok=True)
    W, H = (int(v) for v in arg("size", "760x620").split("x"))
    for zone in ZONES:
        mine = [i for i in items if i["zone"] == zone]
        if not mine:
            continue
        st = Studio(zone, int(arg("samples", "12")))
        for it in mine:
            show(items, [it])
            it["empty"].location = (0, 0, 0)
            sz = [b - a for a, b in zip(it["min"], it["max"])]
            c = [(a + b) / 2 for a, b in zip(it["min"], it["max"])]
            if zone != "Sky":
                st.person(it["max"][0] + 2.5, it["min"][2] + 1)
            for v in arg("views", "f"):
                d = Vector(VIEW[v]).normalized()
                r = max(max(sz[0], sz[2]) * 0.56, sz[1] * 0.56 * W / H) / math.tan(math.atan(18 / 50))
                r += max(sz[2], sz[0]) * 0.25
                frm = Vector((c[0], max(c[1], 1), c[2])) + d * r
                if zone != "Sky":
                    frm.y = max(frm.y, 1.2)
                st.shoot(frm, (c[0], max(sz[1] * 0.47, 0.3), c[2]), 50, os.path.join(out, f"{it['name']}_{v}.png"), W, H)
            for p in st.people:
                p.hide_render = True
        st.close()


SHEETS = {"Starship Graveyard": [("StarFreighter",), ("CrashedSaucer", "EngineRing"), ("RobotHead", "AlienPods", "AntennaPlant"), ("EscapePod", "PowerCells", "GooPool")],
          "Galaxy's Edge": [("StarGate", "CosmicTree"), ("RingPlanet", "LivingPlanet", "CometRock"), ("GalaxyFountain", "StarCrystal", "ZodiacPillar"), ("StarPatch",)],
          "Sky": [("SkyPlanet", "SkyMoon")]}
FLOATS = {"RingPlanet": 5, "LivingPlanet": 5}
SCENES = {"Starship Graveyard": {"place": [("StarFreighter", 4, 0, 34, 6), ("CrashedSaucer", -38, 0, 6, -14), ("EngineRing", 46, 0, 0, -28), ("RobotHead", 16, 0, -12, -10), ("AlienPods", -13, 0, -20, 0),
                                           ("AntennaPlant", 31, 0, -20, 0), ("AntennaPlant", -22, 0, 26, 70), ("GooPool", 1, 0, -27, 0), ("EscapePod", 23, 0, -34, 20), ("PowerCells", -26, 0, -28, 0)],
                                 "person": (7, -14), "cam": ((-6, 15, -92), (3, 13, 0), 32)},
          "Galaxy's Edge": {"place": [("StarGate", 0, 0, 0, 0), ("CosmicTree", -36, 0, 4, 20), ("CosmicTree", 52, 0, 46, 140), ("RingPlanet", 36, 24, 34, 0), ("LivingPlanet", -30, 27, 34, 10), ("GalaxyFountain", 26, 0, -14, 0),
                                      ("StarCrystal", -20, 0, -22, 0), ("CometRock", 38, 0, -4, -20), ("ZodiacPillar", -27, 0, -10, 10), ("ZodiacPillar", 24, 0, 4, 0), ("StarPatch", 1, 0, -26, 0)],
                            "person": (0, -8), "cam": ((-8, 14, -88), (2, 18, 0), 30)}}


def sheets(items):
    prev = os.path.join(ROOT, "previews")
    for zone, z in ZONES.items():
        mine = {i["name"]: i for i in items if i["zone"] == zone}
        st = Studio(zone, 14)
        for k, names in enumerate(SHEETS[zone]):
            group = [mine[n] for n in names]
            show(items, group)
            gap = 6.0
            w = sum(i["max"][0] - i["min"][0] for i in group) + gap * (len(group) - 1)
            x = w / 2
            for it in group:  # the camera looks along +Z, so +X is on the left of the picture
                wi = it["max"][0] - it["min"][0]
                it["empty"].location = bm.R2B(x - wi - it["min"][0], FLOATS.get(it["name"], 0), 0)
                x -= wi + gap
            h = max(i["max"][1] + FLOATS.get(i["name"], 0) for i in group)
            for p in st.people:
                p.hide_render = True
            if zone != "Sky":
                st.person(-w / 2 - 3.0, -2)
            W, H = 1800, 900
            r = max((w + 9) * 0.5, h * 0.62 * W / H) / (18 / 40)
            low = 1.0 if h > 2 else 3.2
            st.shoot((-r * 0.14, h * 0.42 + r * 0.16 * low, -r), (-1.5 if zone != "Sky" else 0, h * 0.44, 0), 40, os.path.join(prev, f"{KIT}_{z['tag']}{k + 1 if zone != 'Sky' else ''}.png"), W, H)
        for p in st.people:
            p.hide_render = True
        if zone in SCENES:  # one scene of the zone, the way a player meets it
            show(items, list(mine.values()))
            for it in mine.values():
                it["empty"].location = bm.R2B(0, -500, 0)
            extra = []
            for name, x, y, z_, yaw in SCENES[zone]["place"]:
                e = bpy.data.objects.new("PV", None)
                bpy.context.scene.collection.objects.link(e)
                for ch in mine[name]["empty"].children:
                    c = ch.copy()
                    bpy.context.scene.collection.objects.link(c)
                    c.parent = e
                    extra.append(c)
                e.location = bm.R2B(x, y, z_)
                e.rotation_euler = (0, 0, math.radians(yaw))
                extra.append(e)
            st.person(*SCENES[zone]["person"])
            st.shoot(*SCENES[zone]["cam"], os.path.join(prev, f"{KIT}_{z['tag']}_Scene.png"), 1800, 990)
            for o in extra:
                bpy.data.objects.remove(o, do_unlink=True)
        st.close()
    x, last = 0, None
    for it in items:  # a tidy row per zone for the .blend
        if it["zone"] != last:
            x, last = 0, it["zone"]
        it["empty"].location = bm.R2B(x - it["min"][0], 0, 90 * list(ZONES).index(it["zone"]))
        x += it["max"][0] - it["min"][0] + 6
    show(items, items)


def main():
    t0 = time.time()
    only = arg("only")
    items = build(only.split(",") if only else None)
    check_clear(items)
    if QUICK:
        if arg("out"):
            quick(items)
        return
    bad = [i["name"] for i in items if i["tris"] > i["limit"] or len(i["parts"]) > 7]
    if bad:
        raise SystemExit("over the limit: " + ", ".join(bad))
    export(items)
    sheets(items)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, KIT + ".blend"))
    print("SAVED", KIT, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
