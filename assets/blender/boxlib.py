# boxlib: the shared toolkit for box-mobs (blocky creatures: cuboids with pixel-art skins that turn
# at their joints). A family script (mobs_sharks.py ...) describes its creatures; run() then writes
#   assets/models/Mobs_<Family>.glb      every creature of the family (one upload), meshes "<Template>__<Box>"
#   assets/models/Mobs_<Family>.json     manifest: where every box must sit (used by the Studio import)
#   src/shared/MobClips/<ClipSet>.luau   the clips, keyed in Blender and sampled back out
#   src/shared/MobKit/<Family>.luau      species -> template, clips, size, eyes (for eyelids), glowing boxes
#   assets/previews/mobs/<Family>_*.png  line-up and one pose strip per clip set
#   assets/blender/Mobs_<Family>.blend
#
#   blender --background --factory-startup --python mobs_<family>.py [-- quick] [only=<Template>,...]
#     quick = previews only (no GLB / Luau / .blend); only= limits which creatures are drawn
#
# SPACE: Roblox terms everywhere. -Z = front, +Y = up, +X = the creature's right side as seen from above
# with the front pointing away from you. 1 unit = 1 stud. The pivot (0,0,0) is on the floor under the belly.
# PIXELS: PX pixels per stud on every box, so all creatures share one pixel size.
#
# FACES are painted in creature terms, never mirrored in your head:
#   left / right : column 0 = the FRONT, row 0 = the top      (both sides painted alike)
#   top / bottom : column 0 = the -X side, row 0 = the FRONT
#   front / back : column 0 = the -X side, row 0 = the top
import bpy, bmesh, json, math, os, random, sys, zlib
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJECT = os.path.dirname(ROOT)
PREV = os.path.join(ROOT, "previews", "mobs")
TILES = os.path.join(PREV, "_tiles")
PX = 3
FPS = 30
TAU = math.tau
FACES = ("top", "bottom", "front", "back", "left", "right")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

M = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox -> Blender
MI = M.inverted()


def R2B(x, y, z):
    return M @ Vector((x, y, z))


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ------------------------------------------------------------------------------- colour helpers
def mul(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def mix(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))


# ------------------------------------------------------------------------------- motion helpers
def s(t, ph=0.0):
    """sine of t turns (t = 0..1 through a loop), shifted by ph radians"""
    return math.sin(TAU * t + ph)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_in(t):
    t = max(0.0, min(1.0, t))
    return t * t * t


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def back_out(t, over=1.7):
    """shoots past the target, then settles: good for snaps and pops"""
    t = max(0.0, min(1.0, t)) - 1
    return 1 + (over + 1) * t ** 3 + over * t ** 2


def add(*poses):
    """adds poses (dicts box -> (rx, ry, rz)) together, for layering motion"""
    out = {}
    for p in poses:
        for k, v in p.items():
            o = out.get(k, (0, 0, 0))
            out[k] = (o[0] + v[0], o[1] + v[1], o[2] + v[2])
    return out


def scale(pose, f):
    return {k: tuple(x * f for x in v) for k, v in pose.items()}


def blend(a, b, t):
    """a, b = (pose, root); t = 0..1"""
    pose = {}
    for k in set(a[0]) | set(b[0]):
        pa, pb = a[0].get(k, (0, 0, 0)), b[0].get(k, (0, 0, 0))
        pose[k] = tuple(pa[i] + (pb[i] - pa[i]) * t for i in range(3))
    return pose, tuple(a[1][i] + (b[1][i] - a[1][i]) * t for i in range(6))


def keys(t, *steps):
    """Key poses: steps = (time 0..1, (pose, root), easing into it). Holds the ends."""
    prev = steps[0]
    if t <= prev[0]:
        return prev[1]
    for st in steps[1:]:
        if t <= st[0]:
            k = (t - prev[0]) / max(1e-6, st[0] - prev[0])
            e = st[2] if len(st) > 2 else smooth
            return blend(prev[1], st[1], e(k))
        prev = st
    return prev[1]


def swish(t, chain, amp, lag=0.9, grow=1.0, axis=1, ph=0.0):
    """A wave travelling down a chain of boxes, e.g. body -> tail. The last box swings by about `amp`,
    earlier ones less (grow = how much the swing builds up). lag = radians behind the previous box."""
    n = len(chain)
    out = {}
    for i, box in enumerate(chain):
        a = amp * ((i + 1) / n) ** grow * s(t, ph - lag * (i + 1))
        v = [0.0, 0.0, 0.0]
        v[axis] = a
        out[box] = tuple(v)
    return out


# ------------------------------------------------------------------------------- the model description
class Box:
    """One cuboid. joint = where it turns (creature space), at = the box centre at rest (creature space).
    mask = rows of text that cut the box to a pixel silhouette ('.' = empty, '#' = painted by paint(),
    any other letter = that palette colour via the creature's `key`). A masked box is flat:
      plane "side"  : column 0 = front, row 0 = top      (fins, tails, whole flat fish)
      plane "top"   : column 0 = -X,    row 0 = front    (pectoral fins, ray wings)
      plane "front" : column 0 = -X,    row 0 = top      (crests, crab claws seen head-on)
    and its size comes from the mask (PX pixels a stud); `thick` is the thin axis.
    glow = (r, g, b): neon in the game. glass = (r, g, b, transparency)."""

    def __init__(self, name, joint, at, size=None, parent=None, mask=None, plane="side", thick=0.5, glow=None, glass=None, light=0):
        self.name, self.joint, self.at, self.parent = name, joint, at, parent
        self.mask, self.plane, self.glow, self.glass, self.light = mask, plane, glow, glass, light
        if mask:
            w, h = len(mask[0]), len(mask)
            assert all(len(r) == w for r in mask), f"{name}: mask rows differ in length {[len(r) for r in mask]}"
            a, b = w / PX, h / PX
            size = {"side": (thick, b, a), "top": (a, thick, b), "front": (a, b, thick)}[plane]
        self.size = tuple(float(v) for v in size)
        self.offset = tuple(at[k] - joint[k] for k in range(3))

    def dims(self, face):
        w, h, d = (max(1, round(v * PX)) for v in self.size)
        return {"top": (w, d), "bottom": (w, d), "front": (w, h), "back": (w, h), "left": (d, h), "right": (d, h)}[face]

    def tight(self):
        """centre and size of what is really there (a mask may have empty edges): where the mesh part sits"""
        if not self.mask:
            return list(self.at), list(self.size)
        W, H = len(self.mask[0]), len(self.mask)
        cells = [(i, j) for j in range(H) for i in range(W) if self.mask[j][i] != "."]
        i0, i1 = min(c[0] for c in cells), max(c[0] for c in cells) + 1
        j0, j1 = min(c[1] for c in cells), max(c[1] for c in cells) + 1
        a, b = ((i0 + i1) / 2 - W / 2) / PX, ((j0 + j1) / 2 - H / 2) / PX
        w, h = (i1 - i0) / PX, (j1 - j0) / PX
        x, y, z = self.at
        if self.plane == "side":
            return [x, y - b, z + a], [self.size[0], h, w]
        if self.plane == "top":
            return [x + a, y, z + b], [w, self.size[1], h]
        return [x + a, y - b, z], [w, h, self.size[2]]

    def mask_faces(self):
        return {"side": ("left", "right"), "top": ("top", "bottom"), "front": ("front", "back")}[self.plane]


def flip(mask):
    """mirror a mask left to right (for the other fin of a pair)"""
    return [r[::-1] for r in mask]


def pair(name, joint, at, mask=None, **kw):
    """A left/right pair: give the +X one ("R"); the -X one ("L") is mirrored. Returns [L, R]."""
    mirrored = flip(mask) if mask and kw.get("plane", "side") != "side" else mask
    l = Box(name + "L", (-joint[0], joint[1], joint[2]), (-at[0], at[1], at[2]), mask=mirrored, **kw)
    r = Box(name + "R", joint, at, mask=mask, **kw)
    return [l, r]


class Eye:
    """An eye painted on a box: face "side" (both sides), "front" or "top" (mirrored pair), or one of
    "left"/"right". (i, j) = its top-left pixel in face terms, w x h pixels. The game lays an eyelid
    over it for sleeping, blinking and the red chase glare, so keep it on a flat, unmasked face."""

    def __init__(self, box, i, j, w=2, h=2, face="side", white=(255, 255, 255), pupil=(18, 18, 24), shine=(255, 255, 255), pupil_at=None, ring=None):
        self.box, self.i, self.j, self.w, self.h, self.face = box, i, j, w, h, face
        self.white, self.pupil, self.shine, self.pupil_at = white, pupil, shine, pupil_at
        self.ring = ring  # colour of a one-pixel outline: use it on busy skins so the eye stands out


class Mob:
    """species = the name in Mobs.luau. template = CamelCase name. studs = longest side in the game.
    paint(c, box, P) paints one face: c = Canvas, box = box name, P = palette dict.
    key = {letter: palette name} for mask letters and c.art()."""

    def __init__(self, species, template, boxes, palette, paint, clips, studs, eyes=(), key=None):
        self.species, self.template, self.boxes, self.P, self.paint = species, template, boxes, palette, paint
        self.clips, self.studs, self.eyes, self.key = clips, studs, list(eyes), key or {}
        names = [b.name for b in boxes]
        assert len(set(names)) == len(names), f"{species}: box names repeat"
        roots = [b.name for b in boxes if b.parent is None]
        assert len(roots) == 1, f"{species}: needs exactly one root box, has {roots}"
        for b in boxes:
            assert b.parent is None or b.parent in names, f"{species}: {b.name} hangs off unknown box {b.parent}"

    def box(self, name):
        return next(b for b in self.boxes if b.name == name)

    def bounds(self):
        lo = [min(b.at[k] - b.size[k] / 2 for b in self.boxes) for k in range(3)]
        hi = [max(b.at[k] + b.size[k] / 2 for b in self.boxes) for k in range(3)]
        return lo, hi

    def length(self):
        lo, hi = self.bounds()
        return max(hi[k] - lo[k] for k in range(3))


class ClipSet:
    """name -> file name. clips = [(name, "cycle"|"once", seconds, fn(t 0..1) -> (pose, root))].
    The game needs: Swim, Chase, Idle, Sleep (cycles), Attack and Wake (once). hit = {"Attack": seconds}.
    pose = {box: (rx, ry, rz)} turns at the joints (CFrame.Angles); root = (x, y, z, rx, ry, rz) of the root box.
    Creatures sharing a ClipSet may differ in boxes, sizes and joints. The FIRST one listed must have every box
    the clips pose; the others may lack boxes named in `optional`. Extra boxes just ride on their parent."""

    def __init__(self, name, clips, hit, optional=()):
        self.name, self.clips, self.hit, self.optional = name, clips, hit, set(optional)
        have = {c[0] for c in clips}
        missing = {"Swim", "Chase", "Idle", "Sleep", "Attack", "Wake"} - have
        assert not missing, f"{name}: missing clips {missing}"


# ------------------------------------------------------------------------------- painting
class Canvas:
    """One face of one box. c.w, c.h, c.face, c.side (left/right?), c.rnd (seeded random)."""

    def __init__(self, face, w, h, rnd, P, key):
        self.face, self.w, self.h, self.rnd, self.P, self.key = face, w, h, rnd, P, key
        self.side = face in ("left", "right")
        self.px = [[(128, 128, 128)] * w for _ in range(h)]
        self.bright = set()  # pixels kept exactly as painted (no shading): eyes, teeth, glows

    def fill(self, c):
        self.px = [[c] * self.w for _ in range(self.h)]

    def put(self, i, j, c, bright=False):
        """negative i / j count from the far edge"""
        i = i + self.w if i < 0 else i
        j = j + self.h if j < 0 else j
        if 0 <= i < self.w and 0 <= j < self.h:
            self.px[j][i] = c
            if bright:
                self.bright.add((i, j))
            else:
                self.bright.discard((i, j))

    def get(self, i, j):
        return self.px[j][i]

    def rect(self, i, j, w, h, c, bright=False):
        for b in range(j, j + h):
            for a in range(i, i + w):
                if 0 <= a < self.w and 0 <= b < self.h:
                    self.put(a, b, c, bright)

    def row(self, j, c):
        for i in range(self.w):
            self.put(i, j, c)

    def col(self, i, c):
        for j in range(self.h):
            self.put(i, j, c)

    def countershade(self, top, belly, at=0.6, ragged=True):
        """dark back, light belly, a ragged pixel seam between (side, front and back faces);
        on the top face it is all back, on the bottom all belly"""
        if self.face == "top":
            return self.fill(top)
        if self.face == "bottom":
            return self.fill(belly)
        sp = max(1, min(self.h - 1, round(self.h * at)))
        for j in range(self.h):
            self.row(j, top if j < sp else belly)
        if ragged:
            for i in range(self.w):
                if self.rnd.random() < 0.45:
                    self.put(i, sp, mix(top, belly, 0.35))
                if self.rnd.random() < 0.3:
                    self.put(i, sp - 1, mix(top, belly, 0.4))

    def gradient(self, a, b, vertical=True):
        """dithered blend from a (top / front) to b"""
        n = (self.h if vertical else self.w) - 1
        for j in range(self.h):
            for i in range(self.w):
                k = (j if vertical else i) / max(1, n)
                k += ((i + j) % 2 - 0.5) * 0.18
                self.put(i, j, mix(a, b, max(0, min(1, round(k * 4) / 4))))

    def speckle(self, c, chance, clump=0.0):
        for j in range(self.h):
            for i in range(self.w):
                if self.rnd.random() < chance:
                    self.put(i, j, c)
                    if self.rnd.random() < clump:
                        self.put(min(self.w - 1, i + 1), j, c)

    def spots(self, c, n, size=2, edge=None):
        for _ in range(n):
            i, j = self.rnd.randrange(self.w), self.rnd.randrange(self.h)
            if edge:
                self.rect(i - 1, j, size + 2, size, edge)
                self.rect(i, j - 1, size, size + 2, edge)
            self.rect(i, j, size, size, c)

    def stripes(self, c, every, width=1, start=0, vertical=True, wobble=False, j0=0, j1=None):
        j1 = self.h if j1 is None else j1
        for j in range(j0, j1) if vertical else range(self.h):
            for i in range(self.w):
                k = (i if vertical else j) - start
                if wobble:
                    k += (j // 2) % 2 if vertical else (i // 2) % 2
                if k % every < width and k >= 0:
                    self.put(i, j, c)

    def teeth(self, j, c, every=2, start=0, length=1, down=True, gum=None):
        """a row of teeth at row j (bright, so they read from far away)"""
        for i in range(self.w):
            if gum:
                self.put(i, j, gum)
            if (i - start) % every == 0:
                for k in range(length):
                    self.put(i, j + (k if down else -k), c, True)

    def border(self, c):
        for i in range(self.w):
            self.put(i, 0, c)
            self.put(i, self.h - 1, c)
        for j in range(self.h):
            self.put(0, j, c)
            self.put(self.w - 1, j, c)

    def art(self, rows, i, j, bright=False):
        """stamp pixel art; letters are palette keys, '.' is skipped"""
        for b, r in enumerate(rows):
            for a, ch in enumerate(r):
                if ch != "." and i + a < self.w and j + b < self.h:
                    self.put(i + a, j + b, self.P[self.key.get(ch, ch)], bright)

    def finish(self):
        """baked light: brighter on top, darker below, soft shade towards the lower edge, slight noise"""
        k = {"top": 1.1, "bottom": 0.8, "front": 1.0, "back": 0.9, "left": 0.95, "right": 0.95}[self.face]
        for j in range(self.h):
            for i in range(self.w):
                if (i, j) in self.bright:
                    continue
                f = k * self.rnd.uniform(0.955, 1.045)
                if self.face not in ("top", "bottom") and self.h >= 4:
                    if j == self.h - 1:
                        f *= 0.86
                    elif j == 0:
                        f *= 1.06
                self.px[j][i] = mul(self.px[j][i], f)


def paint_mob(mob):
    """paints every face, packs them into one atlas per creature -> (grid, {(box, face): (x, y, w, h)})"""
    tiles = []
    for b in mob.boxes:
        for f in FACES:
            if b.mask and f not in b.mask_faces():
                continue
            w, h = b.dims(f)
            if b.mask:
                w, h = len(b.mask[0]), len(b.mask)
            rnd = random.Random(zlib.crc32(f"{mob.template}/{b.name}/{f}".encode()))
            c = Canvas(f, w, h, rnd, mob.P, mob.key)
            solid = b.glow or (b.glass and b.glass[:3])
            if solid:
                c.fill(tuple(solid))
                c.bright = {(i, j) for i in range(w) for j in range(h)}
            else:
                mob.paint(c, b.name, mob.P)
                if b.mask:
                    for j, r in enumerate(b.mask):
                        for i, ch in enumerate(r):
                            if ch not in ".#":
                                c.put(i, j, mob.P[mob.key.get(ch, ch)])
            for e in mob.eyes:
                if e.box != b.name:
                    continue
                spots = []
                if e.face == "side" and c.side or e.face == f:
                    spots.append((e.i, False))
                    if e.face in ("front", "top"):
                        spots.append((w - e.i - e.w, True))
                for x, mirrored in spots:
                    if e.ring:
                        c.rect(x - 1, e.j - 1, e.w + 2, e.h + 2, e.ring)
                    c.rect(x, e.j, e.w, e.h, e.white, True)
                    pi, pj = e.pupil_at or (0, e.h // 2 if e.h > 2 else 0)
                    pw, ph = max(1, e.w // 2), max(1, (e.h + 1) // 2 if e.h > 2 else e.h)
                    pi = e.w - pw - pi if mirrored else pi
                    c.rect(x + pi, min(e.j + pj, e.j + e.h - ph), pw, ph, e.pupil, True)
                    if e.shine and e.w * e.h >= 6:
                        c.put(x + pi, min(e.j + pj, e.j + e.h - ph), e.shine, True)
            c.finish()
            tiles.append((b.name, f, w, h, c.px))
    # shelf packing, tallest first, into a power-of-two square
    order = sorted(tiles, key=lambda t: (-t[3], -t[2]))
    side = 32
    while True:
        x = y = shelf = 0
        rects, ok = {}, True
        for name, f, w, h, px in order:
            if x + w > side:
                x, y, shelf = 0, y + shelf, 0
            if w > side or y + h > side:
                ok = False
                break
            rects[(name, f)] = (x, y, w, h)
            x += w
            shelf = max(shelf, h)
        if ok:
            break
        side *= 2
    assert side <= 256, f"{mob.template}: the skin needs {side}px; use fewer or smaller boxes"
    grid = [[(0, 0, 0)] * side for _ in range(side)]
    for name, f, w, h, px in tiles:
        x, y, _, _ = rects[(name, f)]
        for j in range(h):
            grid[y + j][x:x + w] = px[j]
    return grid, rects, side


def make_image(name, grid, side):
    import numpy as np
    k = max(1, 1024 // side) if side > 64 else 512 // side
    a = np.array(grid, dtype=np.float32) / 255.0
    a = np.repeat(np.repeat(a, k, axis=0), k, axis=1)[::-1]
    rgba = np.ones((side * k, side * k, 4), dtype=np.float32)
    rgba[:, :, :3] = a
    img = bpy.data.images.new(name, side * k, side * k, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def make_material(name, img):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.9
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


# ------------------------------------------------------------------------------- geometry
NORMAL = {"top": (0, 1, 0), "bottom": (0, -1, 0), "front": (0, 0, -1), "back": (0, 0, 1), "left": (-1, 0, 0), "right": (1, 0, 0)}


def face_point(b, face, u, v):
    """creature-space offset from the joint of the point (u, v) on a face; u, v = 0..1 along columns, rows"""
    ox, oy, oz = b.offset
    hx, hy, hz = (k / 2 for k in b.size)
    if face in ("left", "right"):
        return (ox + (hx if face == "right" else -hx), oy + hy - 2 * hy * v, oz - hz + 2 * hz * u)
    if face in ("top", "bottom"):
        return (ox - hx + 2 * hx * u, oy + (hy if face == "top" else -hy), oz - hz + 2 * hz * v)
    return (ox - hx + 2 * hx * u, oy + hy - 2 * hy * v, oz + (hz if face == "back" else -hz))


def box_mesh(name, b, rects, side):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")

    def quad(pts, uvs, normal):
        vs = [bm.verts.new(R2B(*p)) for p in pts]
        n = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if n.dot(R2B(*normal)) < 0:
            vs, uvs = vs[::-1], uvs[::-1]
        fc = bm.faces.new(vs)
        for loop, (x, y) in zip(fc.loops, uvs):
            loop[uvl].uv = (x / side, 1 - y / side)

    inset = 0.02  # keeps texture filtering from pulling in the neighbouring tile
    if not b.mask:
        for f in FACES:
            x, y, w, h = rects[(b.name, f)]
            cs = ((0, 0), (1, 0), (1, 1), (0, 1))
            quad([face_point(b, f, u, v) for u, v in cs],
                 [(x + inset + (w - 2 * inset) * u, y + inset + (h - 2 * inset) * v) for u, v in cs], NORMAL[f])
    else:
        W, H = len(b.mask[0]), len(b.mask)
        on = lambda i, j: 0 <= i < W and 0 <= j < H and b.mask[j][i] != "."
        fa, fb = b.mask_faces()
        for f in (fa, fb):
            x, y, _, _ = rects[(b.name, f)]
            for j in range(H):
                i = 0
                while i < W:
                    if not on(i, j):
                        i += 1
                        continue
                    k = i
                    while on(k, j):
                        k += 1
                    cs = ((i, j), (k, j), (k, j + 1), (i, j + 1))
                    quad([face_point(b, f, a / W, c / H) for a, c in cs],
                         [(x + min(max(a, i + inset), k - inset), y + min(max(c, j + inset), j + 1 - inset)) for a, c in cs], NORMAL[f])
                    i = k
        x, y, _, _ = rects[(b.name, fa)]
        du = Vector(face_point(b, fa, 1, 0)) - Vector(face_point(b, fa, 0, 0))
        dv = Vector(face_point(b, fa, 0, 1)) - Vector(face_point(b, fa, 0, 0))
        for j in range(H):
            for i in range(W):
                if not on(i, j):
                    continue
                for (di, dj, p, q, nv) in ((-1, 0, (i, j), (i, j + 1), -du), (1, 0, (i + 1, j), (i + 1, j + 1), du),
                                           (0, -1, (i, j), (i + 1, j), -dv), (0, 1, (i, j + 1), (i + 1, j + 1), dv)):
                    if on(i + di, j + dj):
                        continue
                    pts = [face_point(b, fa, p[0] / W, p[1] / H), face_point(b, fa, q[0] / W, q[1] / H),
                           face_point(b, fb, q[0] / W, q[1] / H), face_point(b, fb, p[0] / W, p[1] / H)]
                    a0, b0 = x + i + 0.2, y + j + 0.2
                    quad(pts, [(a0, b0), (a0 + 0.6, b0), (a0 + 0.6, b0 + 0.6), (a0, b0 + 0.6)], tuple(nv))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def build_mob(mob):
    grid, rects, side = paint_mob(mob)
    mat = make_material("M_" + mob.template, make_image("T_" + mob.template, grid, side))
    empty = bpy.data.objects.new(mob.template, None)
    bpy.context.scene.collection.objects.link(empty)
    objs = {}
    for b in mob.boxes:
        me = box_mesh(f"{mob.template}__{b.name}", b, rects, side)
        me.materials.append(mat)
        o = bpy.data.objects.new(f"{mob.template}__{b.name}", me)
        bpy.context.scene.collection.objects.link(o)
        o.rotation_mode = "QUATERNION"
        objs[b.name] = o
    for b in mob.boxes:
        o = objs[b.name]
        if b.parent:
            pj = mob.box(b.parent).joint
            o.parent = objs[b.parent]
            o.location = R2B(*(b.joint[k] - pj[k] for k in range(3)))
        else:
            o.parent = empty
            o.location = R2B(*b.joint)
    return empty, objs


# ------------------------------------------------------------------------------- animation
def rot_quat(r):
    R = Euler(tuple(r), "ZYX").to_matrix()  # = CFrame.Angles(x, y, z)
    return (M @ R @ MI).to_quaternion()


def set_pose(mob, objs, pose, root):
    for b in mob.boxes:
        o = objs[b.name]
        if b.parent is None:
            o.location = R2B(*b.joint) + R2B(*root[:3])
            o.rotation_quaternion = rot_quat(root[3:])
        else:
            o.rotation_quaternion = rot_quat(pose.get(b.name, (0, 0, 0)))


def key_clips(cs, mob, objs, owner):
    """keys every clip on this creature's Blender objects, one after another on the timeline"""
    sc = bpy.context.scene
    sc.render.fps = FPS
    names = {b.name for b in mob.boxes}
    frame, ranges = 1, {}
    for name, kind, secs, fn in cs.clips:
        n = max(2, round(secs * FPS))
        count = n if kind == "cycle" else n + 1
        ranges[name] = (frame, count, secs, kind)
        sc.timeline_markers.new(f"{cs.name}.{name}", frame=frame)
        for f in range(count):
            pose, root = fn(f / n)
            unknown = set(pose) - names - (set() if owner else cs.optional)
            assert not unknown, f"{cs.name}.{name}: poses boxes that {mob.template} doesn't have: {unknown}"
            set_pose(mob, objs, pose, root)
            for b in mob.boxes:
                o = objs[b.name]
                if b.parent is None:
                    o.keyframe_insert("location", frame=frame + f)
                o.keyframe_insert("rotation_quaternion", frame=frame + f)
        if kind == "cycle":  # loops must close: the step over the seam no bigger than the biggest inside
            a, z, y = fn(0.0), fn(1.0), fn(1 - 1 / n)
            gap = max([abs(a[1][k] - z[1][k]) for k in range(6)] + [abs(a[0].get(q, (0, 0, 0))[k] - z[0].get(q, (0, 0, 0))[k]) for q in a[0] for k in range(3)])
            assert gap < 0.02, f"{cs.name}.{name}: the loop jumps by {gap:.3f} at its end"
        frame += count + 4
    sc.frame_start, sc.frame_end = 1, max(sc.frame_end if sc.frame_end != 250 else 1, frame)
    return ranges


def sample_clips(mob, objs, ranges):
    sc = bpy.context.scene
    out = {}
    for name, (start, count, secs, kind) in ranges.items():
        # slow loops need fewer points (the game blends between them)
        step = 1 if kind == "once" or secs < 1.0 else 2 if secs < 2.4 else 3
        while kind == "cycle" and count % step:
            step -= 1
        bones, root = {b.name: [] for b in mob.boxes if b.parent}, []
        idx = list(range(0, count, step))
        for f in idx:
            sc.frame_set(start + f)
            for b in mob.boxes:
                o = objs[b.name]
                e = (MI @ o.rotation_quaternion.to_matrix() @ M).to_euler("ZYX")
                if b.parent is None:
                    mv = MI @ (o.location - R2B(*b.joint))
                    root += [mv.x, mv.y, mv.z, e.x, e.y, e.z]
                else:
                    bones[b.name] += [e.x, e.y, e.z]
        out[name] = {"kind": kind, "seconds": secs, "frames": len(idx), "fps": FPS / step, "root": root, "bones": bones}
    return out


def num(v):
    t = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def fmt(vals):
    return "{ " + ", ".join(num(v) for v in vals) + " }"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(text)
    print("WROTE", os.path.relpath(path, PROJECT), len(text) // 1024, "KB")


def write_clips(cs, mob, clips, script):
    L = [f"-- Written by assets/blender/{script} (keyed in Blender, sampled back out): don't edit by hand.",
         "-- Read by client/BoxMob.luau (the rigs are in Shared.MobKit). Bones: turns at the joints, three numbers a",
         "-- frame (just three = it holds still); boxes that never turn are left out. Root: move + turn.",
         "return {", f"\tFps = {FPS},"]
    for group, kind in (("Cycles", "cycle"), ("Once", "once")):
        L.append(f"\t{group} = {{")
        for name, c in clips.items():
            if c["kind"] != kind:
                continue
            hit = f", Hit = {num(cs.hit[name])}" if name in cs.hit else ""
            L.append(f"\t\t{name} = {{")
            L.append(f"\t\t\tSeconds = {num(c['seconds'])}, Frames = {c['frames']}, Fps = {num(c['fps'])}{hit},")
            L.append(f"\t\t\tRoot = {fmt(c['root'])},")
            L.append("\t\t\tBones = {")
            for bone, v in c["bones"].items():
                spread = max(max(v[k::3]) - min(v[k::3]) for k in range(3))
                if spread < 0.004:
                    v = v[:3]
                    if max(abs(q) for q in v) < 0.004:
                        continue
                L.append(f"\t\t\t\t{bone} = {fmt(v)},")
            L += ["\t\t\t},", "\t\t},"]
        L.append("\t},")
    L.append("}")
    write(os.path.join(PROJECT, "src", "shared", "MobClips", cs.name + ".luau"), "\n".join(L) + "\n")


def eye_rects(mob):
    """each eye as a thin block lying on its face: centre and size in creature space, plus the skin around it"""
    out = []
    for e in mob.eyes:
        b = mob.box(e.box)
        assert not b.mask, f"{mob.species}: an eye sits on the cut-out box {b.name}"
        faces = ("left", "right") if e.face == "side" else (e.face,)
        for f in faces:
            w, h = b.dims(f)
            assert e.i + e.w <= w and e.j + e.h <= h, f"{mob.species}: the eye on {b.name}/{f} hangs over the edge ({w}x{h} pixels)"
            cols = [e.i] + ([w - e.i - e.w] if e.face in ("front", "top") else [])
            for i in cols:
                a = Vector(face_point(b, f, i / w, e.j / h)) + Vector(b.joint)
                z = Vector(face_point(b, f, (i + e.w) / w, (e.j + e.h) / h)) + Vector(b.joint)
                skin = getattr(e, "skin", None) or mob.P.get("lid") or mob.P.get("top") or mob.P.get("skin")
                assert skin, f"{mob.species}: palette needs 'lid' (the eyelid colour)"
                out.append({"box": b.name, "face": f, "at": tuple((a + z) / 2), "size": tuple(abs(z[k] - a[k]) for k in range(3)), "skin": skin})
    return out


def write_kit(family, mobs, script):
    L = [f"-- Written by assets/blender/{script}: don't edit by hand. Guardians with a Blender box-mob model.",
         "-- template = ReplicatedStorage.MobModels.<name>, clips = Shared.MobClips.<name>, length = the template's",
         "-- longest side, studs = its longest side in the game, eyes = where the eyelids go (model space, unscaled),",
         "-- rig = each box's joint at rest and its parent, glow = neon boxes (colour, light range), glass = see-through ones.",
         "return {"]
    for m in mobs:
        L.append(f'\t["{m.species}"] = {{')
        L.append(f'\t\ttemplate = "{m.template}", clips = "{m.clips.name}", length = {num(m.length())}, studs = {num(m.studs)},')
        L.append("\t\trig = {")
        for b in m.boxes:
            par = f', Parent = "{b.parent}"' if b.parent else ""
            L.append(f"\t\t\t{b.name} = {{ Joint = {fmt(b.joint)}{par} }},")
        L.append("\t\t},")
        L.append("\t\teyes = {")
        for e in eye_rects(m):
            L.append(f'\t\t\t{{ box = "{e["box"]}", face = "{e["face"]}", at = {fmt(e["at"])}, size = {fmt(e["size"])}, skin = {fmt(e["skin"])} }},')
        L.append("\t\t},")
        glow = [b for b in m.boxes if b.glow]
        glass = [b for b in m.boxes if b.glass]
        if glow:
            L.append("\t\tglow = { " + ", ".join(f"{b.name} = {fmt(tuple(b.glow) + (b.light,))}" for b in glow) + " },")
        if glass:
            L.append("\t\tglass = { " + ", ".join(f"{b.name} = {fmt(b.glass)}" for b in glass) + " },")
        L.append("\t},")
    L.append("}")
    write(os.path.join(PROJECT, "src", "shared", "MobKit", family + ".luau"), "\n".join(L) + "\n")


# ------------------------------------------------------------------------------- previews
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light, sh.color_type = "FLAT", "TEXTURE"  # the skins carry their own light, like in the game
    sh.show_shadows = sh.show_object_outline = False
    sh.show_cavity = True
    sh.cavity_type = "SCREEN"
    sc.display.render_aa = "8"
    w = bpy.data.worlds.new("Sea")
    w.color = tuple(lin(v) for v in (92, 172, 214))
    sc.world = w
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def frame_camera(cam, objs, aspect, view, pad=1.12, frames=None):
    """view = direction the camera looks FROM, in creature space. Fits the creature as posed (in every
    frame listed)."""
    sc = bpy.context.scene
    pts = []
    for f in frames or [sc.frame_current]:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        for o in objs.values():
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    d = R2B(*view).normalized()
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    rot = cam.rotation_euler.to_matrix()
    right, up = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
    r = [p.dot(right) for p in pts]
    u = [p.dot(up) for p in pts]
    c = right * ((min(r) + max(r)) / 2) + up * ((min(u) + max(u)) / 2)
    cam.location = c + d * 200
    cam.data.clip_end = 1000
    cam.data.ortho_scale = max((max(r) - min(r)), (max(u) - min(u)) * aspect) * pad


VIEW = (-0.85, 0.5, -1.0)  # from the front left, a little above


def shot(path, w, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def show_only(built, template):
    for t, (e, objs) in built.items():
        for o in objs.values():
            o.hide_render = t != template


def run(family, mobs, script):
    """Builds, checks, exports and draws a whole family. mobs = [Mob]; each ClipSet is sampled from
    the first creature that uses it."""
    quick = "quick" in ARGS
    only = next((a[5:].split(",") for a in ARGS if a.startswith("only=")), None)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    os.makedirs(TILES, exist_ok=True)
    owner = {}
    for m in mobs:
        owner.setdefault(m.clips.name, m)
        eye_rects(m)
    drawn = [m for m in mobs if not only or m.template in only]
    built = {m.template: build_mob(m) for m in (drawn if quick else mobs)}
    for m in mobs:
        if m.template in built:
            tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in built[m.template][1].values())
            print(f"MOB {m.species}: {len(m.boxes)} boxes, {tris} triangles, {m.length():.1f} long -> {m.studs} studs")
            assert len(m.boxes) <= 34, f"{m.species}: {len(m.boxes)} boxes is too many (max 34)"
            assert tris <= 5000, f"{m.species}: {tris} triangles is too many (max 5000)"

    if not quick:
        bpy.ops.object.select_all(action="DESELECT")
        for e, objs in built.values():
            for o in [e] + list(objs.values()):
                o.select_set(True)
        path = os.path.join(ROOT, "models", f"Mobs_{family}.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, use_selection=True, export_animations=False)
        man = {m.template: {"species": m.species, "boxes": {b.name: {"at": b.tight()[0], "size": b.tight()[1]} for b in m.boxes}} for m in mobs}
        write(os.path.join(ROOT, "models", f"Mobs_{family}.json"), json.dumps(man, indent=1))
        write_kit(family, mobs, script)

    # clips: keyed on every creature drawn, sampled from the owner
    ranges = {}
    for cs_name, o in owner.items():
        users = [m for m in mobs if m.clips.name == cs_name and m.template in built]
        for m in users:
            ranges[m.template] = key_clips(m.clips, m, built[m.template][1], m is o)
        if not quick:
            write_clips(o.clips, o, sample_clips(o, built[o.template][1], ranges[o.template]), script)

    cam = setup_render()
    sc = bpy.context.scene
    jobs = {"family": family, "lineup": [], "poses": {}}
    for m in drawn:
        show_only(built, m.template)
        start, count, _, _ = ranges[m.template]["Swim"]
        sc.frame_set(start + count // 5)
        frame_camera(cam, built[m.template][1], 4 / 3, VIEW)
        f = os.path.join(TILES, f"{family}_{m.template}.png")
        shot(f, 640, 480)
        jobs["lineup"].append([m.species, f])
    moments = [("Swim", (0.0, 0.25, 0.5, 0.75)), ("Chase", (0.0, 0.25, 0.5, 0.75)), ("Attack", (0.2, 0.4, 0.5, 0.75)),
               ("Sleep", (0.0, 0.5)), ("Wake", (0.45, 0.75))]
    seen = set()
    for m in drawn:
        if m.clips.name in seen:
            continue
        seen.add(m.clips.name)
        show_only(built, m.template)
        frame_camera(cam, built[m.template][1], 4 / 3, VIEW, 1.05,
                     [ranges[m.template][c][0] + int(q * (ranges[m.template][c][1] - 1)) for c, fr in moments for q in fr])
        row = []
        for clip, fr in moments:
            start, count, _, _ = ranges[m.template][clip]
            for q in fr:
                sc.frame_set(start + int(q * (count - 1)))
                f = os.path.join(TILES, f"{family}_{m.clips.name}_{clip}_{int(q * 100)}.png")
                shot(f, 400, 300)
                row.append([f"{clip} {int(q * 100)}%", f])
        jobs["poses"][m.clips.name] = [m.species, row]
    with open(os.path.join(TILES, f"{family}.json"), "w") as fh:
        json.dump(jobs, fh)
    if not quick:
        for o in bpy.data.objects:
            o.hide_render = False
        x = 0
        for m in mobs:
            built[m.template][0].location = R2B(x, 0, 0)
            x -= m.length() * 1.2
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f"Mobs_{family}.blend"), compress=True)
    print("DONE", family)
